# 架构

## 一、整条链

```
┌───────────────────────────────────────────────────────────────┐
│ 内核空间                                                       │
│   zvc_fl4.ko（v1，14252 B，V2 实机验证过的那个）                 │
│     · 在 α7C 取景/JPEG 管线里插采样点                          │
│     · 认 FD_SEL / FD_MASK / FD_STAT / FD_APPLY / FD_LOAD /     │
│       FD_CATALOG                                                │
│     · 自己不认识任何 look 名：目录必须由用户态灌               │
├───────────────────────────────────────────────────────────────┤
│ 用户态，开机一次性                                              │
│   zvc_v3_loader（5412 B，静态 ARM，无 libc）                    │
│     · 读 /setting/zvc/active → 外部 ZVLOOK01 包                │
│     · 校验 magic/版本/数量/每条 CRC32/数值范围                 │
│     · FD_CATALOG(0,count) → FD_LOAD×count → FD_CATALOG(digest) │
│     · 写 /setting/zvc/look-manifest.txt 给浮层                 │
├───────────────────────────────────────────────────────────────┤
│ im.elf（相机 UI 主进程）                                        │
│   ┌ RAM loader（416 B，写进代码洞，挂在 libObj 的 dlopen 桩）  │
│   │   · 首次 dlopen 时：dlopen("/tmp_bt/a7c-look-v3.so")        │
│   │     → dlsym("a7c_look_attach_v1") → attach(system, tid)     │
│   └──────────────────────┬──────────────────────────────────────┘
│   ┌──────────────────────▼──────────────────────────────────────┐
│   │ a7c-look-v3.so（13532 B）                                   │
│   │   · 用 Sony 自己的 ux::wgtsys widget 建两层 Layer           │
│   │   · 左侧玻璃栏：编号档位列表 + LOOK 开/关分段开关          │
│   │   · 每个控件带 1 px 外框（机身原生 setEdgeSize）           │
│   │   · 强度轨道整条面板宽，收在面板内                        │
│   │   · MENU 键：InfraInput::GetEventStatus 只读询问           │
│   │   · 心跳：偷 WidgetBase 的 onAnimate 槽位（vtable[34]）      │
│   │   · 点档 → svc #0 / r0=0x7E5D, r1=packed, r2=槽号+1        │
│   └─────────────────────────────────────────────────────────────┘
└───────────────────────────────────────────────────────────────┘
```

## 二、V3 相对 V2 改了三处

### 1. 目录不再由生成器烤进 ELF

V2：`tools/build_look_elf.py` 把 18 条曲线拼成 blob，连同一段"下 syscall"的代码
生成一个静态 ELF，开机时跑它。

V3：**内核协议没变**（装载器用的就是同一套 `FD_CATALOG/FD_LOAD`），
变的是"曲线从哪来"：从 ELF 的 blob 变成外部的 ZVLOOK01 包。

好处：换 look 不再需要重新生成 ELF；包可以按内容哈希命名、可以并存、以后可以从 SD 卡读。

### 2. 档名不再编译进浮层

V2：`look_menu.c` 里一张 `look_names[18]` 静态表。

V3：浮层读 `look-manifest.txt`（装载器写的）。包的每条记录自带 `id` 与 `name`，
所以"换滤镜"和"换档名"是同一件事：换包。

### 3. 浮层重做成大面板，强度条挪出面板

V2：左栏 152 px 竖条，7 行/页，通栏翻页键在左下角，列表越界处画"关闭 Look"。
V3：244 px 玻璃栏，6 行/页，行高 42 px（手指好按），唯一的 `LOOK 开/关` 在底部，
强度条浮在取景下方。命中分面板与强度条两块，取景区的点击不响应任何控件。

V3.3：面板在**左侧** 228 px（x 0–228），照抄机身原生「滤镜效果」页的结构
（标题带位置计数 → `LOOK 开/关` 两段开关 → 编号列表 → 底部三键），强度轨道收进
面板并占满整条宽度（每段 21 px，旧版只有 11 px），**每个控件带 1 px 外框**。
命中只剩面板一块，取景区的点击不响应任何控件。

## 三、注入的五个事实（未变）

ILCE-7C FW 2.00 实测，全部硬编码在 `dist/req-*.req`：

| 名字 | 地址 | 含义 |
| --- | --- | --- |
| `code` | `0x0f07b708` | dlopen 桩第一条指令，payload 写在这 |
| `state` | `0x0406a920` | loader 状态字（magic `0x4d544c47`） |
| `hook` | `0x06632a88` | 要改写的跳转目标 |
| `dlopen` | `0x04019bb1` | 原厂 dlopen |
| `dlsym` | `0x04019c49` | 原厂 dlsym |

流程：找 `im.elf` → 冻结全部 190 个线程（770–950 ms）→ 校验 `code` 处是原厂字节 →
写 416 B payload → 改 `hook` → 读回校验 → 恢复线程（18–28 ms，实测波动到 74 s）。

## 四、内核协议（逐条对着上游源码核过）

```
FD_SEL      0x7E57   读当前 sel
FD_MASK     0x7E58   生效掩码
FD_STAT     0x7E59   状态
FD_ADJ      0x7E5A   调整字（v2 内核改成了 r2 编码，v3 不用）
FD_TONE     0x7E5B   影调参数
FD_LOAD     0x7E5C   灌一槽（要 CAP_SYS_ADMIN）
FD_APPLY    0x7E5D   应用：r1 = 调整字（值，不是指针），r2 = 槽号
FD_CATALOG  0x7E5E   目录（要 CAP_SYS_ADMIN）
```

**FD_APPLY 的寄存器陷阱**（V2 踩得最狠的一次，这次原样保留）：

```c
register uint32_t r0 __asm__("r0") = 0x7E5Du;      /* FD_APPLY */
register uint32_t r1 __asm__("r1") = packed;        /* 打包的调整字 */
register uint32_t r2 __asm__("r2") = slot;          /* 槽号，0 = 关 */
register uint32_t r7 __asm__("r7") = 4u;            /* __NR_write */
__asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
```

内核把 `buf` 当**值**用，不 dereference。传指针会被拒（`packed>>28 != 0` → `-22`，无日志）。

**槽号的两套编号**（最容易搞错的地方）：

| 在哪里 | 编号 |
| --- | --- |
| 包里的 `slot_idx` | **0 起始**（catalog[0] 是第一档） |
| `FD_APPLY` 的 r2 | **1 起始**（0 = 关闭，1 = catalog[0]） |

**装载顺序**：

```
FD_CATALOG(0, count)        开始暂存 count 个槽
FD_LOAD(&packet, 2048) × count   slot_idx = 0..count-1，一个都不能少
FD_CATALOG(digest, 0x100)   提交
```

内核要求 `staging_slots == (1<<count)-1`，少灌一个槽就提交失败。

## 五、调整字（强度在内的全部字段）

```
bit 0-4    contrast   0..18 → -9..+9
bit 5-9    saturation 同上
bit 10-14  highlights 同上
bit 15-19  shadows    同上
bit 20-23  fade       0..9
bit 24-27  strength10 1..10  → 10%..100%
bit 28-31  必须为 0
```

V3 只动 strength10，其余保持中性（9/9/9/9/0/10）。


## 六、guard 的安装时间窗（install 只在 hook 处仍是原厂字节时才成功）

`vendor/a7c-look-guard.elf` 与上游 A6400-Extra-Menu 的发布件**逐字节相同**。
它的 `probe_hook()` 有两条分支：

* **op==1（install）**：要求 hook 地址上仍是**原厂 12 字节**；
* **op==2 / op==3（check / remove）**：接受**已装好的 12 字节跳转桩**。

而 install 成功后，hook 地址上的原厂字节被 `poke(addr_hook, branch, 12)` 换成了
跳转桩。于是：

> **同一轮开机里，第二次 install 必然被拒** —— 报
> `GUARD_FAIL reason=probe_hook` / `END result=-12`。

这不是缺陷，是 guard 的安全设计：**它只肯在"这个位置还没被人动过"的时候写**。
两个正规出口：

1. **先 remove 再 install** —— remove 会把原厂字节 `poke` 回去；
2. **拔电池冷启动**，让开机脚本自己收口（开机脚本本来就是先摘旧 loader、再装新的）。

实测：冷启动后开机脚本在约 45 s 内完成 `INSTALLED`。高 uptime 的机身直接手动
install 一定失败，**别手动重试**。
