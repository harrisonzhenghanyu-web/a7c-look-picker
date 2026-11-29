# α7C LOOK Picker

给 Sony **ILCE-7C（α7C，固件 2.00）** 加一个原生浮层：**长按 MENU 唤出，点一行即时换 look**，18 档，拔掉 USB 就能在实时取景里看到变化。开机自启，不碰机身固件文件。

> 这是 `ZV-E10-Custom-LUT` 的 α7C 移植工程的 UI 侧收尾件。成像侧（`zvc_fl4_a7c.ko`，把 LUT 采样挂进 α7C 的取景链路）是前置条件，不在本仓库内。
> 本仓库解决的是最后一公里：**内核切片已生效，用户却没有入口去选**——Sony 原生菜单（v14→v21）全部证死，改不动，所以改成在 `im.elf` 进程里注入一块自己画的浮层。

![状态：实机跑通](https://img.shields.io/badge/%E5%AE%9E%E6%9C%BA-%E8%B7%91%E9%80%9A-brightgreen)

---

## 它长什么样

<img src="docs/images/ui-layout.svg" alt="浮层布局：640×480 深色卡片，四页每页 5 档，底部三颗按钮" width="640">
<img width="1280" height="1920" alt="6b507e7b029715d12a57303aa69b4a1e" src="https://github.com/user-attachments/assets/8c510ca2-97ca-4a86-a533-00b8bfe2b50c" />
nc滤镜拍的 直出

<img width="2275" height="1280" alt="61a9cb8c1c61cd6947e15294cd64beab" src="https://github.com/user-attachments/assets/31df7c28-a3f9-484a-97df-ff548260c4ed" />
拍照界面长这样


<img width="3312" height="2144" alt="image" src="https://github.com/user-attachments/assets/9a5a3110-15c6-4491-ae80-bd57f2431b9c" />
18个滤镜对比

浮层是全屏 640×480、深色半透明卡片，四页：

| 页 | 内容 |
| --- | --- |
| 1–3 | 每页 5 档 look（`01 冷調標準` … `15 ProNegStd`） |
| 4 | `16 Provia` `17 GR_Positive` `18 GR_Negative` + **`關閉 Look（回原廠）`** |
| 底部 | `Look 開/關` · `關閉` · `下頁` |

标题栏实时显示 `LOOK 2/4 | 当前 look 名 | 槽 7`。被选中的行左侧有一条橙色竖条，按下时整行变橙。

交互：**长按 MENU 2000 ms** 打开/关闭（浮层开着时再长按就是关）；点行 = 立刻下发；`關閉` = 只关浮层不换 look。

## 现在的状态

| 项目 | 状态 |
| --- | --- |
| 18 档选择 + 即时生效 | ✅ 实机验证（拔 USB，点 Velvia，画面立刻变） |
| 浮层唤出 / 关闭 / 翻页 / 开关 | ✅ 实机验证 |
| 开机自启（自动摘旧 loader → 装本 loader） | ✅ 冷启动验证，日志见 [`docs/evidence/a7c-look-boot.log`](docs/evidence/a7c-look-boot.log) |
| 换 `.so` 需要冷启动 | ⚠️ 已知限制（旧实例不会热卸载） |
| 开机后必须轻触一次屏幕 | ⚠️ 已知限制（loader 只挂在 `dlopen` 钩子上） |
| 救砖通道 | ❌ **没有**。α7C 没有已验证的 eMMC 恢复路径 |

## 风险，请先读完这一段

这套东西**直接改活内存**：冻结 `im.elf` 全部线程 → 往代码洞写 416 字节 payload → 改写 `libObj` 的 `dlopen` 桩的跳转目标。它不改 `viewUnified2.so`、不改固件镜像、不改开机 ELF，冷启动即恢复原状（除了我们放在 `/setting/zvc` 的几个文件）。

但是：

- **没有任何已核实的救砖通道。** α7C 的 eMMC 没有像 A6400 那样验证过的恢复流程。写坏了大概率只能返厂。
- 视觉上是「卡死」的现象确实出现过一次：开机时冻结 190 个线程、`resume` 没按时回来，整机 UI 僵住，断电重来才恢复。概率低，但存在。
- 只在 **ILCE-7C / FW 2.00 / `39119_05.2021111501`** 上验证过。地址是硬编码的，换固件版本必死。

能接受这些，再往下看。

## 快速开始

三件事，按顺序做。详细步骤在 [`docs/03-install.md`](docs/03-install.md)。

**1. 准备相机侧文件**（放到 `/setting/zvc/`，这是机身 NAND 的 20 MB 分区，跟 SD 卡无关）

```
dist/a7c-look-ui2.so        # 我们的浮层 + 逻辑
dist/req-install.req        # payload 416 B + 元数据
dist/req-check.req          # 只读自检
dist/req-remove.req         # 卸载
a7c-look-guard.elf          # 注入器：与 A6400 Extra-Menu 发布包里的同名文件逐字节一致，直接用他们的
```

**2. 装上 loader**

相机插 USB（service mode，`054C:0336`），用 [`tools/a7c_lookctl.py`](tools/a7c_lookctl.py)：

```bash
python tools/a7c_lookctl.py upload          # 传到 /setting/zvc/
python tools/a7c_lookctl.py install         # 手动装一次，验证链路
```

**3. 开机自启**

把 `boot/a7c-look-boot.sh` 作为 `/setting/zvc/zvc-boot.sh`（先备份原脚本）：

```bash
# 相机 shell 里
cp /setting/zvc/zvc-boot.sh /setting/zvc/zvc-boot.sh.bak
cp /setting/zvc/zvc-boot.sh.new /setting/zvc/zvc-boot.sh   # 已上传的新版
sync
```

然后断电重启，**开机后轻触屏幕一次**，长按 MENU 2 秒。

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
├─ src/        浮层与逻辑源码、payload 源码、构建脚本
├─ boot/       zvc-boot.sh（含 loader 交换子壳）、原厂脚本备份
├─ tools/      相机侧控制 CLI、req 生成器、产物校验
├─ dist/       可直接部署的产物 + 哈希
└─ docs/       架构、构建、安装、内核协议、验收记录、踩坑、UI 规格
```

读源码建议顺序：`src/look_menu.c`（纯逻辑，无相机依赖）→ `src/look_ui.c`（Sony widget 浮层）→ `src/native_ui_load_payload_a7c.c`（一次性 loader）→ `boot/zvc-boot-a7c-look.sh`（开机时序）。

## 发到 GitHub

仓库已经整理好，`git init` 之后推上去即可：

```bash
cd a7c-look-picker
git init -b main
git add .
git commit -m "a7c-look-picker: native LOOK overlay for ILCE-7C FW 2.00"
git remote add origin git@github.com:<you>/a7c-look-picker.git
git push -u origin main
```


## 许可与致谢

本仓库按 **PolyForm Noncommercial 1.0.0** 发布——因为它建立在下面这些上游之上，许可证会传染：

- **[PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)**（PolyForm Noncommercial 1.0.0）— RAM loader 的注入器、payload 骨架、trampoline、链接脚本、冻结/恢复机制全部来自这里。`libObj` 的 `dlopen` 桩思路也是他们的。**没有它这套东西做不出来。**
  > Required Notice: Copyright 2026 A6400 Extra-Menu contributors.
- **[dino2048/ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)**（MIT）— 内核侧 LUT 采样模块与 `FD_*` 控制协议、`zvc_pack_adjust` 的位布局、18 档目录，全部来自这里。
- **[ivica00/sony-a6400-research](https://github.com/ivica00/sony-a6400-research)**（MIT）— 部分研究元件。

`NOTICE` 里保留了完整声明。**不要把本仓库的产物用于任何商业用途。**

## English

A native on-camera LOOK picker overlay for the Sony **ILCE-7C (FW 2.00)**. Long-press MENU for 2 s to summon a 640×480 dark card listing 18 looks; tapping a row immediately pushes the slot to `zvc_fl4_a7c.ko`. Runs from RAM only — nothing in the firmware image is modified, and a cold boot wipes it. Requires the ported kernel module and the RAM loader injector from [A6400 Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu). No verified brick-recovery path exists for this body: use at your own risk.
