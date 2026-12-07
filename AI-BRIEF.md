# 给 AI 的交接说明（α7C LOOK Picker V3）

> 写给下一个接手这个仓库的 AI。读完这一份应该能直接动手，不用再问背景。
> 人类版说明见 `README.md`，协议见 `docs/`，验收清单见 `docs/04-verified.md`。

## 一、这是什么

给 **Sony ILCE-7C（α7C，FW 2.00，`39119_05.2021111501`）** 做的机内 LOOK 选择器。
长按 MENU 2 秒唤出浮层，点一行换 look，可调强度。

V3 是第三代，V2 已放弃（V2 仓库在同级的 `a7c-look-picker`，只读参考）。

V3 相对 V2 的三处改动：

| | V2 | V3 |
| --- | --- | --- |
| 滤镜在哪 | 烤在生成好的 `zvc_all_sel1.elf` 里 | 外部 ZVLOOK01 包 + 机内运行时装载器 |
| 档名在哪 | 编译进 `look_menu.c` 的静态表 | 装载器写的清单，浮层运行时读 |
| 浮层 | 左侧 152 px 竖条，7 行/页，三个"关闭 LOOK" | **左侧 228 px 带框面板**，6 行/页（行高 40 / 步距 44），唯一 LOOK 开关，通栏翻页条，强度控件浮在取景下方的工具条上 |

## 二、硬事实（不许"优化"掉）

- **机型/固件唯一**：ILCE-7C / FW 2.00 / `39119_05.2021111501`。五个地址硬编码。
  **不要建议用户升 2.03。**
- **救砖通道不在本仓库里，但已经有了** —— 作者的免拆机教程：
  [A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。
  本仓库没有独立验证过它；动手前先读完那篇笔记。
- **用 v1 内核**（`vendor/zvc_fl4.ko`，14252 B，V2 实机验证过的那个）。
  **不要用 V2.3 那套 v2 内核**（coef24 / 2096 B 包）——它在真机上失败过。
- 换 `.so` 或换滤镜包必须**拔电池 10 s 真断电**，只拨电源开关不复位 SoC。
- 开机后约 37 s 才轮到 boot 脚本换 loader；**冷启动后等 30 s–1 min 再操作**，
  早按 MENU / 猛戳屏幕会把整机冻死（发生过一次）。
- 触摸面板首次响应需**半按快门**激活；loader 只在 `dlopen` 时点火，
  所以开机后要**轻触屏幕一次**，再长按 MENU 2 s。
- **每次冷启动前确认机身蓝牙是开着的。** 开机钩子靠"有进程被 exec"点火，
  蓝牙守护进程 `bsa_server` 是开机早期最早的一批触发者；蓝牙关着 → 钩子可能
  整轮开机都等不到 → 开机不自启（症状：长按 MENU 没反应，插 USB 反而撞出来）。
  注意 V2 的 A7C-000 根因**不是**蓝牙（社区实测 `pidof bsa_server=694`，蓝牙是
  开着的，根因是钩子路径写死 `/tmp`，v2.2.1 已改 `/etc`）；蓝牙这条是预防性要求。
- 插着 USB 时相机在 service mode，取景被挂起，**看不到颜色变化**（点选是生效的）。
- `setTerminalEnable`（ProductInfo 0x00f1）**不稳**：能用，但回复帧偶尔对不上、
  会把通道打死（`tools/deploy_tolerant.py` 是容错版，装机工具导入时已装上）。
  **主力一律走 FileControl（0xff01）**，装机工具已经这么写了；终端通道只在
  FileControl 拒绝时兜底，别主动去用。
- **干净机身没有 `/setting/zvc`**：FileControl 不能建目录，写入会被拒
  （`Senser file control error 130`）。装机工具在第一次写入失败后会用终端通道
  补建目录并重试一次；仍然失败就是真的装不上，看 `docs/06-troubleshooting.md`。
- **macOS 装机**：用 `scripts/run-macos-admin.sh`（自动弹一次管理员密码窗提权），
  其余流程与 Windows 完全一样。
- **浮点 ABI 用 softfp**：机身 libc 带 `EF_ARM_ABI_FLOAT_SOFT`（`readelf -h` = `0x5000002`），
  hard-float 是错的 ABI。链接阶段也必须重复 `-mcpu/-mfpu`，否则 `.ARM.attributes` 会带上
  NEON / FP_arch=3。硬浮点工具链的 `libgcc.a` 链不进 softfp 目标，要用软浮点那一份
  （`$A7C_ROOT/arm-toolchain/libgcc-softfp.a`）。
- **别用 `sscanf`**：它会拉进 `__isoc99_sscanf@GLIBC_2.7`，超过机身 libc 2.4 的门禁。
  自己写解析（`parse_dec` / `parse_hex`）。上游 guard 里有两处 sscanf（解析 maps），
  那是上游代码，闸门给它 `--max-glibc 2.11.2` 就过。
- **包的文件级 CRC32 不是内容指纹，是"布局封条"**：每条记录尾部自带 CRC，
  消息自己的 CRC 追加在消息后面会自相抵消，于是**同一档数的包文件 CRC 必然相同**
  （12 档一律 `0xf53dfec8`，18 档一律 `0x5c6715ff`）。内核目录身份、`load.log`、
  manifest 首行一律用**内容指纹**（`src/pkg_digest.h`，主机与机身同一份源码）。
  别拿文件 CRC 当包身份。
- **上游 v0.3.x 的包是 24 项动态色度（记录 2204 B），本机 v1 内核不收**。
  用 `tools/v3_package.py from-v2` 转；转换规则与丢失的动态色度修正见
  `docs/05-upstream-looks.md`。

## 三、内核协议（最容易搞错的部分）

包里的 `slot_idx` 是 **0 起始**；`FD_APPLY` 的 r2 是 **1 起始**（0 = 关闭）。
这两套编号搞混 = 档位整体错位一位。

```
FD_CATALOG(0, count)            开始暂存
FD_LOAD(&packet, 2048) × count slot_idx = 0..count-1，一个都不能少
FD_CATALOG(digest, 0x100)       提交
FD_APPLY(packed, slot+1)        选档（0 = 关）
```

- `FD_APPLY` 的 **r1 是值不是指针**；传指针会被内核静默拒掉（`packed>>28 != 0` → `-22`）。
- 调整字：bit0-4 对比 / 5-9 饱和 / 10-14 高光 / 15-19 阴影 / 20-23 褪色 / **24-27 强度 1..10**，
  bit28-31 必须为 0。
- 提交前必须把 count 个槽**全部**灌满，否则提交失败。

## 四、常用命令

```powershell
$env:A6400_REPO="$env:USERPROFILE\Documents\ChatGPT\A7C刷机\source-archive\A6400-Extra-Menu-main"
$env:A7C_ROOT="$env:USERPROFILE\Documents\ChatGPT\A7C刷机"
$env:A7C_TOOLKIT_HOST="$env:USERPROFILE\a7c-work\zv-e10-toolkit-main\linux\host"
cd D:\A7C项目开发\a7c-look-v3
```

| 目的 | 命令 |
| --- | --- |
| 编译全部产物 | `python src\build_v3.py` |
| 检查滤镜包 | `python tools\v3_package.py inspect packages\default-18.bin` |
| 上游 v2 包转 v1 | `python tools\v3_package.py from-v2 <上游包>.bin packages\upstream\<名字>.bin` |
| 选包装机 | `python tools\deploy_v3.py --list` / `--package packages\upstream\fuji-complete-12.bin` |
| 生成包（从 V2 ELF 提取） | `python tools\v3_package.py from-elf <elf> out.bin --names packages\names-default-18.tsv` |
| 版式几何自检 | `python tools\check_layout.py` |
| 状态机单测 | `gcc -std=c11 -Wall -Wextra -Werror -o /tmp/t tests/test_look_menu.c src/look_menu.c && /tmp/t`（WSL 里能跑） |
| 装机（写文件 + 权限 + 回读，一个会话） | `python tools\deploy_v3_full.py --package packages\upstream\default-18-film.bin` |
| 只读核对机身现状 | `python tools\verify_body.py` |
| 装/停开机钩子 | `python tools\install_hook_fileonly.py` / `remove_hook_fileonly.py` |
| 钩子体检 | `python tools\check_hook.py` |
| 读机上任意文件 | `python tools\read_one.py /setting/zvc/load.log` |

**流程铁律**：写完立刻读回校验 → 拔 USB + 拔电池 10 s → 开机等 30 s–1 min →
半按快门 → 轻触屏幕 → 长按 MENU 2 s 验证。**开机前确认蓝牙是开着的。**

## 五、现在的状态

**已完成（离线）**：目录拆分、装载器、浮层、强度、单开关、构建链、包工具、
几何自检、**504 项主机单测**（菜单 256 / 包指纹 10 / 清单 106 / 简称 132，0 失败）、
6 套上游滤镜包移植（已入库 `packages/upstream/`）、文档。

**已在 QEMU 模拟器验证**（2026-12-05，详见 `docs/04-verified.md` 第二节）：
v1 内核**接受** ZVLOOK01 包（`v3: loaded 0x00000012 looks`，load.log rc=0）、
manifest 三处写成且中文档名是合法 UTF-8、`FD_APPLY` 各档各强度调用全部 rc=0、
注入载荷装进 im.elf 并回读一致（`code_readback=1 hook_readback=1 state_readback=1`）。
模拟器**答不了**：滤镜对画面的实际影响、浮层 UI 与触摸坐标
（它的按键进不了相机事件循环，hook 一次都没开火）。

**已在真机验证**（2026-12-05/06，四轮复测，详见 `docs/04-verified.md` 第七节）：
装载链路（`load.log` `count=18 digest=c58dd4af rc=0`）、浮层 attach 与 18 档清单、
换色有效、强度 10%↔100% 画面明显不同、第 2/3 页新档名可见、通俗简称、
`收起`/`LOOK 开关` 可碰、开机自启。**V3 的功能项全部有真机证据。**

**没做（按优先级）**：

1. **SD 卡导入**：协议就位，缺读卡桥接（`libInfraFsys.so` ABI 要自己核验）。
2. **机身内包选择器**：七套包已在机身，但改 `active` 指针还得连电脑。
3. **转盘/方向键导航**、**字号层次**（`GEN_Label` 的颜色是资源 id，只有一档）。
4. **多包并存/热切换**：现在 `active` 指一个包，换包靠冷启动（内核目录提交后即被封）。
   想做热切换需要内核的 hot-bank 分支（`ZVC_CATALOG_HOT_*`），v1 内核没验证过。
5. **上游包的授权归属**：6 套派生 `.bin` **已入库** `packages/upstream/`，逐档来源与
   SHA-256 见该目录 README.md；`.bin` 是数据不是 GPL-3.0 代码，`NOTICE` 已声明。

## 六、已知坑速查

1. 触摸面板的**首触**要被吞掉：抬起分支必须**无条件**置 `touch_ready`，
   否则整个界面"完全点不动"。
2. 命中分两块：面板（x 0–244）里的行/翻页/开关**只看 y**，别用矩形；
   V1.x 死过一次（x≈85–112 落在右半边）。强度条（x 252–532）是唯一依赖 x 的控件，
   因为它是连续量。**取景区（其余 x）不响应任何控件**——只看 y 的话，
   "在取景里点一下对焦"会顺手把 LOOK 关掉。
3. `GEN_Label` 必须先写属性块（`+0x2b4` 的 6 个 u32），否则字体指针是空的，
   `setTextDirect` 直接崩。
4. 心跳靠偷 vtable：必须校验原 `vtable[32]` 还是 `onAnimate`，否则放弃（返回 -6）。
5. tick 里限速 15 ms，190 线程的相机扛不住更密的重绘。
6. 写 `/proc/*` 经 FileControl 一律 0 字节；判断状态读 `/setting/zvc/*.log`。
7. 每次 FileControl 会话结束设备会掉，**必须重新拔插 USB**。
8. 字符必须是 UTF-8 源文件 + 简体中文；`strlen` 判断别踩中文宽度。
9. **装载器必须自己退出**：`_start` 里写 `b .` 是死循环，会把开机脚本和交互 shell 一起挂死
   （模拟器上实测：shell 再也不回话）。必须 `mov r7,#1; svc #0`。

## 七、许可

见 `NOTICE`。整仓 **禁止商用**（PolyForm Noncommercial 1.0.0）。
