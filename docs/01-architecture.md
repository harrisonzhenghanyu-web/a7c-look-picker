# 架构：从内核切片到一块浮层

## 一、整条链

```
┌───────────────────────────────────────────────────────────────┐
│ 内核空间                                                       │
│   zvc_fl4_a7c.ko                                               │
│     · 在 α7C 的取景/JPEG 管线里插一个采样点                    │
│     · 认 6 条 ioctl：FD_SEL / MASK / STAT / ADJ / TONE / LOAD  │
│     · FD_APPLY (0x7E5D) 取「打包的调整字 + 槽号」             │
│     · 自己不知道任何 look 名；目录必须由用户态灌进来            │
├───────────────────────────────────────────────────────────────┤
│ 用户态，一次性的                                                │
│   zvc_all_sel1.elf（开机脚本第 9 行跑）                        │
│     · 需要 CAP_SYS_ADMIN，才能走 FD_LOAD / FD_CATALOG          │
│     · 把 18 档目录写进模块，并 sel=1                          │
│   zvc_sel0.elf（第 12 行）                                     │
│     · 把 sel 归 0，关掉 look                                  │
├───────────────────────────────────────────────────────────────┤
│ im.elf（相机 UI 主进程，pid 162）                              │
│   ┌ RAM loader（416 B，写进代码洞，挂在 libObj 的 dlopen 桩）  │
│   │   · 每次 dlopen 调用都会进来                                │
│   │   · 第一次进来时：dlopen("/tmp_bt/a7c-look-ui2.so")         │
│   │     → dlsym("a7c_look_attach_v1") → attach(system, tid)     │
│   └──────────────────────┬──────────────────────────────────────┘
│                          │ 一次 attach，之后常驻
│   ┌──────────────────────▼──────────────────────────────────────┐
│   │ a7c-look-ui2.so（9,304 B）                                  │
│   │   · 用 Sony 自己的 ux::wgtsys widget 建两层 Layer           │
│   │   · MENU 键：InfraInput::GetEventStatus 只读询问             │
│   │   · 触摸：WidgetSystem::getMouseState / getMousePos...       │
│   │   · 心跳：偷 WidgetBase 的 onAnimate 槽位（vtable[34]）      │
│   │   · 点行 → svc #0 / r0=0x7E5D, r1=NEUTRAL, r2=槽号          │
│   └─────────────────────────────────────────────────────────────┘
└───────────────────────────────────────────────────────────────┘
```

## 二、为什么不用原生菜单

试过 21 个版本（v14 → v21）去改 `/usr/lib/viewUnified2.so` 里的原生菜单项：

- 往「我的菜单设置」页插第 7 行 → 不显示（页容量在布局阶段就算死了）
- 换 `st_value`、改索引顺序 → 第 1 行还是「添加项目」
- 改 `/usr/share/app/string_simplifiedchinese_f.uxc` 里的 6 个标签 → 完全无效果（UI 不读那份字符串）

更根本的：**菜单页不显示实时取景**。用户在菜单里根本看不到颜色变化，「在菜单里选 look」这件事本身就不成立。所以改成浮层。

## 三、注入的五个事实

在 ILCE-7C FW 2.00（`39119_05.2021111501`）上实测得到，全部硬编码在 `dist/req-*.req` 里：

| 名字 | 地址 | 含义 |
| --- | --- | --- |
| `code` | `0x0f07b708` | dlopen 桩的第一条指令，payload 写在这 |
| `state` | `0x0406a920` | loader 状态字（magic `0x4d544c47`） |
| `hook` | `0x06632a88` | 要改写的跳转目标地址（桩里的 `ldr pc, [pc, #x]` 的落点） |
| `dlopen` | `0x04019bb1` | 原厂 `dlopen`，payload 用它装模块 |
| `dlsym` | `0x04019c49` | 原厂 `dlsym`，payload 用它取入口符号 |

流程（`a7c-look-guard.elf`，17,468 B）：

1. 找到 `im.elf`，把**全部 190 个线程**逐个 `PTRACE_ATTACH` 冻住。光这一步 freeze 耗时约 770–950 ms。
2. 读 `code` 处 12 字节，确认是原厂字节（否则拒绝装，这是防呆）。
3. 把 416 B payload 写进代码洞，改 `hook` 指向它，写状态字。
4. 读回校验，全线程 `PTRACE_DETACH` 恢复。resume 通常 18–28 ms，**但实测波动到 12 ms–74 s，最长那次直接把整机 UI 冻住**。
5. 退出。

guard 是**一次性**的，不常驻。payload 才是常驻（在 `im.elf` 的地址空间里）。

## 四、payload 为什么挂在 dlopen 上

payload（416 B，`src/native_ui_load_payload_a7c.c`）没有线程、没有定时器，它唯一的机会是：**替换掉 `libObj` 里 `dlopen` 桩**，使得下一次任何代码调 `dlopen` 时先跳进它。

它只做一次事，用 CAS 独占（`enabled: 1→0`）：

```
dlopen("/tmp_bt/a7c-look-ui2.so", RTLD_NOW)
dlsym(handle, "a7c_look_attach_v1")
attach(system, 当前 tid)      // system 指针从被 hook 的原函数参数里拿
```

**成功了就不再干任何事**，后续 `dlopen` 全部原样转发给被 trampoline 保存的原函数。所以：

- 开机后必须**至少一次** `dlopen` 才会挂载。轻触屏幕（原生换 UI 资源）就是最省事的那一次。
- 同一个路径的 `.so` 再次 `dlopen` 不会重载——**换模块必须冷启动**。

## 五、浮层怎么把自己挂进 Sony 的 UI

`src/look_ui.c` 全程 `dlsym(RTLD_DEFAULT, ...)` 取 Sony 的 C++ 符号，没有链接期依赖：

| 用途 | 符号 |
| --- | --- |
| 造 widget | `_ZN2ux6wgtsys6WidgetC1Ev` |
| 面板 / 文字 | `_ZN9GEN_PanelC1Ev` / `_ZN9GEN_LabelC1Ev` |
| 建 Layer | `_ZN2ux6wgtsys12WidgetSystem11createLayerERKNS_4core2IDE` |
| 定位 / 尺寸 | `setLocalPos` / `GEN_Panel::setSize` / `GEN_Label::setSize` |
| 文字 / 颜色 | `GEN_Label::setTextDirect` / `GEN_Panel::setColorDirect` |
| 触摸 | `WidgetSystem::getMousePosInFramebuffer` / `getMouseState` |
| MENU 键 | `InfraInput::GetEventStatus(int,int,_InfraInputEvent*)`，事件 id `0x150100f0` |

三个实现细节，都是踩出来的：

1. **label 必须先手写属性块**。`GEN_Label` 构造完必须往对象 `+0x2b4` 写 6 个 u32（字体 id、颜色、对齐…），否则 `+0x1f4` 的字体指针是空的，`setTextDirect` 直接崩。代码里那 6 个字面量就是从原厂 label 里抄的。
2. **心跳靠偷 vtable**。新建一个空 `WidgetBase`，取它的 vtable，把索引 34（`onAnimate`）换成自己的 `tick`，再放进一个 `setClear(0)` 的 Layer，`setAnimate(1)`。这样 Sony 的动画泵每帧调我们一次。**必须校验原 vtable[32] 还是 `onAnimate`**，否则说明 ABI 变了，直接放弃（返回 -6）。
3. **限速 15 ms**。tick 里 `now - last_tick < 15` 就返回，否则 190 线程的相机扛不住。

## 六、开机时序（为什么脚本里要先 remove 再 install）

`boot/a7c-look-boot.sh` 尾部有个后台子壳：

```
test -e /tmp/disable_hook && exit 0        # 全局急停开关
cp 三件套 → /tmp_bt                        # /tmp_bt 是 4 MB tmpfs，冷启动清空
轮询 /tmp_bt/a6400-film-runtime.lock/manifest 出现 phase=daemon（最多 240 s）
sleep 2
if 有 /tmp_bt/a6400-remove-persist.req:
    用 film 自己的 payload 把它的 loader 摘掉    # 必须先摘，否则 hook 处不是原厂字节
install 我们的 payload
```

顺序不能反。原因：

- 我们的 guard 的 `install` 会校验 `hook` 处是原厂 12 字节；film 的 loader 先装上去之后，那里已经是 stub，install 永远失败。
- `remove` 要求「代码区字节恰好等于请求里的 payload」，所以摘 film 的 loader 必须用 **film 自己的** `a6400-remove-persist.req`。
- 所以：**先等 film 的 runtime 装完自己（phase=daemon），再用它的 payload 摘掉它，再装我们的。**
- 实测 film 那套在开机时并不会真的 `dlopen` 自己的模块（`LOADER_STATUS module=0`），所以交换之后它不会抢先。

`/tmp/disable_hook` 存在时子壳直接退出，但 film 那套的 guard 安装也会被它自己的检查挡掉——这是全局回退阀。

## 七、冷启动后的实测（`docs/evidence/a7c-look-boot.log`）

```
look: swap done uptime=37.70 86.67
look: removing film loader
REMOVED hook=06632a88 code_restored=1 state_restored=1
FREEZE threads=190 attached=190 resumed=190 result=0 elapsed_ms=1061
look: installing picker loader
CHECK op=1 entry=0f07b709 ... code_bytes=416 pc_clear=1
INSTALLED selection=0 capacity=24 code_readback=1 hook_readback=1
look: swap done uptime=...
```

`capacity=24` 是 loader 状态字里给的槽位上限（模块内部 `ZVC_VISIBLE_LOOKS=18`，多出来的槽是留白）。
