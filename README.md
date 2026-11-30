# α7C LOOK Picker

给 Sony **ILCE-7C（α7C，固件 2.00）** 加一个原生浮层：**长按 MENU 唤出，点一行即时换 look**，18 档，拔掉 USB 就能在实时取景里看到变化。开机自启，不碰机身固件文件。

> 这是 `ZV-E10-Custom-LUT` 的 α7C 移植工程的 UI 侧收尾件。成像侧（`zvc_fl4.ko`，把 LUT 采样挂进 α7C 的取景链路）是前置条件，**已放在 [`vendor/`](vendor/)**，装的时候不需要再去别的项目找。
> 本仓库解决的是最后一公里：**内核切片已生效，用户却没有入口去选**——Sony 原生菜单（v14→v21）全部证死，改不动，所以改成在 `im.elf` 进程里注入一块自己画的浮层。

![状态：实机跑通](https://img.shields.io/badge/%E5%AE%9E%E6%9C%BA-%E8%B7%91%E9%80%9A-brightgreen)

---

## 它长什么样

<img src="docs/images/ui-layout.svg" alt="浮层布局：640×480 深色卡片，四页每页 5 档，底部三颗按钮" width="640">

浮层是全屏 640×480、深色半透明卡片，四页：

| 页 | 内容 |
| --- | --- |
| 1–3 | 每页 5 档 look（`01 冷調標準` … `15 ProNegStd`） |
| 4 | `16 Provia` `17 GR_Positive` `18 GR_Negative` + **`關閉 Look（回原廠）`** |
| 底部 | `Look 開/關` · `關閉` · `下頁` |

标题栏实时显示 `LOOK 2/4 | 当前 look 名 | 槽 7`。被选中的行左侧有一条橙色竖条，按下时整行变橙。

交互：**长按 MENU 2000 ms** 打开/关闭（浮层开着时再长按就是关）；点行 = 立刻下发；`關閉` = 只关浮层不换 look。

<img width="3312" height="2144" alt="17da1cb9439a7cefafad931c9971e36f" src="https://github.com/user-attachments/assets/1ee8333a-519a-45a3-b09c-d82d9d482ec5" />
全家福长这样

在相机里的状态是这样
<img width="2275" height="1280" alt="61a9cb8c1c61cd6947e15294cd64beab" src="https://github.com/user-attachments/assets/185e9504-f52f-4611-8bdc-2495871726bf" />

<img width="1280" height="1920" alt="33b89baa86d8bc5e36782581279b6771" src="https://github.com/user-attachments/assets/136cafb2-7216-40a7-8c9b-5990cb532847" />
用NC滤镜拍的猫猫


## 现在的状态

| 项目 | 状态 |
| --- | --- |
| 18 档选择 + 即时生效 | ✅ 实机验证（拔 USB，点 Velvia，画面立刻变） |
| 浮层唤出 / 关闭 / 翻页 / 开关 | ✅ 实机验证 |
| 开机自启（自动摘旧 loader → 装本 loader） | ✅ 冷启动验证，日志见 [`docs/evidence/a7c-look-boot.log`](docs/evidence/a7c-look-boot.log) |
| 换 `.so` 需要冷启动 | ⚠️ 已知限制（旧实例不会热卸载） |
| 开机后必须轻触一次屏幕 | ⚠️ 已知限制（loader 只挂在 `dlopen` 钩子上） |
| 在插件成功安装上之后，如果电池取出，再次安装回，开机需等待30秒，等待插件加载，否则容易死机 |
| 救砖通道 | ❌ **没有**。α7C 没有已验证的 eMMC 恢复路径 |

## 风险，请先读完这一段

这套东西**直接改活内存**：冻结 `im.elf` 全部线程 → 往代码洞写 416 字节 payload → 改写 `libObj` 的 `dlopen` 桩的跳转目标。它不改 `viewUnified2.so`、不改固件镜像、不改开机 ELF，冷启动即恢复原状（除了我们放在 `/setting/zvc` 的几个文件）。

但是：

- **没有任何已核实的救砖通道。** α7C 的 eMMC 没有像 A6400 那样验证过的恢复流程。写坏了大概率只能返厂。
- 视觉上是「卡死」的现象确实出现过一次：开机时冻结 190 个线程、`resume` 没按时回来，整机 UI 僵住，断电重来才恢复。概率低，但存在。
- 只在 **ILCE-7C / FW 2.00 / `39119_05.2021111501`** 上验证过。地址是硬编码的，换固件版本必死。

能接受这些，再往下看。

## 安装（一条命令）

仓库里**已经带齐所有需要的二进制**（浮层、注入器、内核模块、目录加载器、开机脚本），不需要再去别的项目里捞文件。

**0. 前置**（只做一次）

- Python 3.9+，以及 Sony PMCA 工具链（`zve10_senser.py` / `zve10_common.py`，见 [zv-e10-toolkit](https://github.com/diegobermudez/zv-e10-toolkit)），把它的目录告诉脚本：
  ```bash
  export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit     # Windows: $env:A7C_TOOLKIT_HOST="C:\path\to\zv-e10-toolkit"
  ```
- Windows 还需要给相机装 **libusb** 驱动（Zadig，选 `libusb0`）。
- 机身必须是 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**。地址是硬编码的，别的固件别装。

**1. 装**

相机插 USB，然后：

```bash
python install.py
```

它按顺序做四件事，每步都会打印判据：

| 步骤 | 做什么 | 通过判据 |
| --- | --- | --- |
| 1 | 把 8 个文件写进 `/setting/zvc` 并 `sync` | 每个文件都显示 `↑` |
| 2 | `check`：只读自检，不写任何东西 | `code_bytes=416` + 三个硬编码地址全部命中 |
| 3 | `install`：把 416 B payload 写进 `im.elf` 代码洞 | `INSTALLED ... code_readback=1 hook_readback=1` |
| 4 | 备份原厂脚本 → 挂开机自启 | 生成 `zvc-boot.sh.bak` |

任何一步判据不符，脚本会**当场停下并说明原因**，不会带着半装状态继续。

分步用法：

```bash
python install.py --dry-run       # 只列文件、不连相机
python install.py --status        # 只读体检（版本/pid/已装文件/模块是否在内存）
python install.py --no-autostart  # 只装 RAM 版，重启即失效
```

**2. 激活**

装完拔掉 USB → **轻触屏幕一次** → 长按 MENU 2 秒。

## 为什么必须轻触一次

payload 不是常驻线程，它挂在 `im.elf` 里 `libObj` 的 `dlopen` 桩上——只有发生一次 `dlopen` 调用时才会跑起来，跑起来那次才把 `.so` 装进去并 attach 到原生 UI 线程上。开机后轻触屏幕正好会触发一次 `dlopen`（原生代码在换 UI 资源），所以这一次触摸就是「点火」。之后浮层常驻，直到下次冷启动。

## 为什么插着 USB 看不到颜色变化

USB 连着时相机处于 service mode，实时取景被挂起，LUT 采样根本不跑。**点选是生效的，但预览不刷新。** 拔线之后镜头画面恢复，你点的 look 立刻显出来。

## 18 档槽位

| 槽 | 名称 | 上游槽名 | | 槽 | 名称 | 上游槽名 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 冷調標準 | zv1m2-st | | 10 | ClassicNeg | ClassicNeg |
| 2 | 通透人像 | zv1m2-pt | | 11 | NostalgicNeg | NostalgicNeg |
| 3 | 中性負片 | zv1m2-nt | | 12 | Astia | Astia |
| 4 | 膠片暖調 | zv1m2-fl | | 13 | **Velvia** | Velvia |
| 5 | 電影清冷 | sony-fl2 | | 14 | ProNegHi | ProNegHi |
| 6 | 電影暖調(預設) | sony-fl3 | | 15 | ProNegStd | ProNegStd |
| 7 | zv1m2-in | zv1m2-in | | 16 | Provia | Provia |
| 8 | zv1m2-sh | zv1m2-sh | | 17 | GR_Positive | GR_Positive |
| 9 | ClassicChrome | ClassicChrome | | 18 | GR_Negative | GR_Negative |

`槽 0` = 关闭 look，回到原厂成像。

## 目录

```
├─ install.py  一键安装（传文件 → 自检 → 装 loader → 挂自启）
├─ src/        浮层与逻辑源码、payload 源码、构建脚本
├─ boot/       zvc-boot.sh（含 loader 交换子壳）、原厂脚本备份
├─ tools/      相机侧控制 CLI、req 生成器、产物校验
├─ dist/       可直接部署的产物 + 哈希
├─ vendor/     安装必需的预编译件：zvc_fl4.ko、zvc_all_sel1.elf、a7c-look-guard.elf
└─ docs/       架构、构建、安装、内核协议、验收记录、踩坑、UI 规格
```

**三层结构**（少一层都不出画）：

| 层 | 文件 | 负责什么 |
| --- | --- | --- |
| ① 成像 | `vendor/zvc_fl4.ko` + `vendor/zvc_all_sel1.elf` | 真的把 LUT 挂进取景链路、写 18 档曲线 |
| ② 浮层 | `dist/a7c-look-ui2.so` | 画卡片、把选中的槽号 `write(0x7E5D, journal)` |
| ③ 注入 | `vendor/a7c-look-guard.elf` | 把 ② 塞进 `im.elf` 的 `dlopen` 桩 |

只有 ② 的话，浮层就是个遥控器——界面会响应，画面纹丝不动。

读源码建议顺序：`src/look_menu.c`（纯逻辑，无相机依赖）→ `src/look_ui.c`（Sony widget 浮层）→ `src/native_ui_load_payload_a7c.c`（一次性 loader）→ `boot/zvc-boot-a7c-look.sh`（开机时序）。

## 校验下载完整性

```
cc8bc5de7c0db6a613d11c8b2556f6ad621f3a865814607bc5153db853649963  vendor/zvc_fl4.ko
44cf951401996c313be43f75b3a5bf2eab92df3d52857ad8b0bcbfe3bb09ca74  vendor/zvc_all_sel1.elf
32437212723e892abbeb5e04fca09b8dee4c0da10f1eeaa94143057fff30adf4  vendor/a7c-look-guard.elf
fe9a1dda24ba56d54435b246a30fbbddee8aebd1cb88cbc339fb6d1811a639c7  dist/a7c-look-ui2.so
4f6d1149170cad8e15d7ade4d1658622af2e396c492861c02edd746661e26fa3  dist/payload.bin
```

`python tools/verify_dist.py` 会自己核 `dist/`；`python install.py --dry-run` 会列出全部 8 个待装文件的大小。

⚠️ GitHub 网页「Add files via upload」会**压平目录**——请用 `git clone`、或下载 ZIP 解压，不要在网页上逐个拖文件。仓库根目录应该同时有 `install.py`、`README.md` 和 `src/ dist/ vendor/ boot/ tools/ docs/` 这几个目录。


## 许可与致谢

本仓库按 **PolyForm Noncommercial 1.0.0** 发布——因为它建立在下面这些上游之上，许可证会传染：

- **[PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)**（PolyForm Noncommercial 1.0.0）— RAM loader 的注入器、payload 骨架、trampoline、链接脚本、冻结/恢复机制全部来自这里。`libObj` 的 `dlopen` 桩思路也是他们的。**没有它这套东西做不出来。**
  > Required Notice: Copyright 2026 A6400 Extra-Menu contributors.
- **[dino2048/ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)**（MIT）— 内核侧 LUT 采样模块与 `FD_*` 控制协议、`zvc_pack_adjust` 的位布局、18 档目录，全部来自这里。
- **[ivica00/sony-a6400-research](https://github.com/ivica00/sony-a6400-research)**（MIT）— 部分研究元件。

`NOTICE` 里保留了完整声明。**不要把本仓库的产物用于任何商业用途。**

## English

A native on-camera LOOK picker overlay for the Sony **ILCE-7C (FW 2.00)**. Long-press MENU for 2 s to summon a 640×480 dark card listing 18 looks; tapping a row immediately pushes the slot to `zvc_fl4_a7c.ko`. Runs from RAM only — nothing in the firmware image is modified, and a cold boot wipes it. Requires the ported kernel module and the RAM loader injector from [A6400 Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu). No verified brick-recovery path exists for this body: use at your own risk.
