<!-- V5.2-BANNER-START -->

> ## V5.3 · 新增「软格式化」插件 + `内置优化V5` 烤入默认内置包 + `旧版内置包.bin`
>
> 完整说明见 [`RELEASE_V5.3.md`](RELEASE_V5.3.md)。本分支基于 `v5.2`（上游 `v1.0.1` 加固底座）新增：
> 1. **`SoftFormat.mod`（软格式化，v7）**：挂在 `Mods` 第 7 页，一键清理 `DCIM` / `PRIVATE` / `MP_ROOT` / `AVF_INFO` / `CROP`，严格保护 `mods` / `ZVC` / `SOUNDS` / `A7C_OFF`；完成后自动关菜单并弹出 3.5 秒橙框双行中文提示。
> 2. **`LookPicker.mod` 默认内置包升级**：将 `内置优化V5.bin`（18 款）原地烤入 `LookPicker.mod v2.3.1`，根治冷启动 `CC / NC` 偏亮发白，100% 保留上游 `LOOK_LOG.TSV` 与无限热切特性。
> 3. **新增 `旧版内置包.bin`（18 款）**：提取自原版 `LookPicker.mod v2.3.1`，并从 `/ZVC/` 移除重复的 `内置优化V5.bin`（卡面维持 11 包 / 116 款）。
>
> ---
>
> ## V5.2 · 上游 `v1.0.1` 稳定性融合 + 真机色卡三光闭环调色 + 背屏 60fps
>
> 本分支基于上游 [waisiwei17/sony-a7c-open-plugin](https://github.com/waisiwei17/sony-a7c-open-plugin) **`v1.0.1`**（快照 `8f047b5`）融合构建，在最新加固底座之上合入了真机 **ColorChecker 24 三光闭环优化** 的 **`内置优化V5.bin`**（18 款）与 **`星星推荐-8款-V5.2.bin`**（8 款），并保留本地 **`FocusBracket.mod`**（对焦包围）。
>
> | 项目 | 说明 |
> | --- | --- |
> | **底座全栈加固（上游 `v1.0.1`）** | 升级 MIT `zvc_fl4.ko`（`16,484 B`，`@jbera123`）：**彻底根治连续热切 `/ZVC/` 包 8 次 / `-28` 报错限制**，并完成 Auto HDR/DRO 零栈加固 |
> | **7 个核心中文 `.mod`** | `MenuTouchFull v3.5.4`、`LookPicker v2.3.1`、`AspectCrop v1.1`、`ShutterSound v2.2`、`ScreenCal v2.3.0`、**新增 `RearLcd60fps v2.2`** + 本地 **`FocusBracket.mod`** |
> | **V5.2 色彩闭环优化** | 基于同一台 α7C FW `2.00` 的 ColorChecker 24 实拍（室内光 + `3200K` + `5500K` 三光交叉验证），修复暗部死黑、抬黑发灰与偏色问题 |
> | **SD 卡 `/ZVC/` 滤镜库** | 公开仓随附 9 包 / 87 款（含 `内置优化V5` 18 款、`星星推荐-8款-V5.2` 8 款及 7 个品牌包；机身外置包上限 **12 个**） |
>
> ### ⬆️ 固件版本要求（唯一锁定）
> **必须**是 Sony α7C 一代（`ILCE-7C`）原厂固件 **`Ver. 2.00`**（`/version.txt == 39119_05.2021111501`）。版本不符时部署器会 fail-closed 自动中止。
>
> - **低于 2.00 的机器请先升级**：[Sony α7C 固件 2.00 升级包（百度网盘）](https://pan.baidu.com/s/1I6t8eXwyQftyazpzprS-Pw?pwd=8888) · 提取码：`8888`（**仅限低于 2.00 的机器使用**，已经是 2.00 的不要重复刷写；升级前请备份个人设置，过程中切勿断电或拔卡）
> - **应急救砖通道**：[A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)（动手前建议先通读一遍；也可在 SD 卡根目录建空文件 `A7C_OFF` 临时跳过全部插件）
>
> ⚠️ 本项目为个人研究 / 非商业开源项目，遵循 **PolyForm Noncommercial License 1.0.0**，**严禁任何商业用途**。

<!-- V5.2-BANNER-END -->

# Sony α7C (ILCE-7C) Open Plugin · V5.2

## 一、V5.2 更新亮点

### 1. 融合上游 `v1.0.1` 加固底座
- **`zvc_fl4.ko`（`16,484 B`，MIT）**：两代 Grid Bank + `vfree` 延后回收，连续热切自定义 `/ZVC/*.bin` 滤镜包不再受 8 次限制；同步合入 Auto HDR/DRO 零栈加固。
- **引导 6 件套（`73,392 B`）**：`a7c_preload.so`、`a7c_bootd.elf`、`core.bin`、`mlv2.req`、`mlv2_guard`、`zvc_fl4.ko` 全套同步上游 `v1.0.1`。
- **核心 `.mod` 升级（共 7 个）**：
  - `LookPicker.mod` v2.3.1（实时创意滤镜 + `SD:/ZVC/LOOK_LOG.TSV` 日志 + 无限次热切）
  - `RearLcd60fps.mod` v2.2（**新增**：待机背屏真 59.94 fps / 50.00 fps 即时开关）
  - `AspectCrop.mod` v1.1、`ShutterSound.mod` v2.2、`ScreenCal.mod` v2.3.0、`MenuTouchFull.mod` v3.5.4
  - `FocusBracket.mod`（本地保留：对焦包围浮层）

### 2. 真机 ColorChecker 24 闭环色彩优化
基于同一台 α7C（`M 档` 固定曝光、固定手动白平衡、`PP = 关`、`ST 全 0`、`DRO = 关`、强度 `100%`）完成多轮实拍量化校对：

- **`内置优化V5.bin`（18 款）**：
  - 经过 `round1 → round2 → round3` 三轮色卡闭环，再叠加 `3200K` / `5500K` 补光灯跨白平衡验证，微调 `05 PT`、`07 富士 CC`、`09 富士 RA`、`13 GR 负片` 4 档全光源共性小偏色；
  - 中灰偏移 `ΔM` 从 `-14.7 ～ +12.2` 收敛至 `-4.2 ～ +6.3`；
  - 黑位偏移 `ΔK` 从 `-7.3 ～ +6.3` 收敛至 `-4.7 ～ +1.5`；
  - 绿/品色偏 `Δ(G-avg)` 从 `-10.4 ～ +15.4` 收敛至 `-4.3 ～ +4.3`；
  - 饱和度倍率从 `0.70× ～ 1.18×` 收敛至 `0.87× ～ 1.01×`。
- **`星星推荐-8款-V5.2.bin`（8 款）**：
  - 修复 `.cube` 打包遗留的 `coef=[0,0,0,0,128,128,128,128]`、中灰暴亮与欠饱和问题（如 `富士NC2/NC3` 饱和 `0.58/0.61× → 0.79/0.81×`、`青橙` `0.61× → 0.83×`、`柯达蓝白` `0.67× → 0.91×`、`阿泰勒709` `0.76× → 0.89×`）。

#### 实拍前后对比图
- **18 档优化前后全家福**：`docs/assets/V5.2_18档优化前后全家福对比.jpg`
- **富士 CC / NC 高清 2×2 对比**：`docs/assets/CC_NC_优化前后对比.jpg`
- **完整实测数据报告**：`docs/V5.2-色彩优化与跨白平衡报告.md`

---

## 二、快速安装与升级

> [!IMPORTANT]
> 因为 `V5.2` 同时升级了机身侧 **`boot_shell` 6 件套（尤其是 `zvc_fl4.ko`）**，从旧版升级时**需要原地覆盖重跑一次 USB 安装**（无需卸载，保留 Zadig 驱动和已有照片/音效）。

1. **前置设置（必做，尤其是蓝牙！）**：
   - `MENU → 网络 → 蓝牙设置 → 蓝牙功能 = 开`、**飞行模式 = 关**
     - ⚠️ `/tmp_bt`（1 MiB 内存盘）由原厂蓝牙服务按需挂载；**蓝牙未开启时 `/tmp_bt` 不存在**，部署器会直接中止，且日常使用期间也需保持蓝牙开启！
   - `MENU → 设置 → USB 连接 = 大容量存储器`
2. **刷新机身引导（USB 连接电脑）**：
   ```bash
   python -B deploy_a7c_sd_boot.py --mode check-only --usb-backend auto
   python -B deploy_a7c_sd_boot.py --mode install --confirm-install --usb-backend auto
   ```
3. **更新 SD 卡内容（读卡器）**：
   - 将 `sd_card_files/mods/` 下 7 个 `.mod` 覆盖拷入卡根 `/mods/`；
   - 将 `sd_card_files/ZVC/` 下滤镜包拷入卡根 `/ZVC/`（注意总数 **≤ 12 个**）。
4. **冷启动验收**：
   - 拔掉 USB 线 → 关机 → **拔电池静置 ≥ 30 秒** → 装回电池开机 → 等待约 30 秒后按 `MENU` 进入第 7 页 **`★ (Mods)`**。

---

## 三、已知限制与技术边界
- **动态色度边界**：当前 α7C 内核 `zvc_fl4.ko`（`ZVC_ENABLE_DYNAMIC_CHROMA=0`）为 **8 项静态 `coef[8]`**，不兼容上游 ZV-E10 v0.3.x 的 24 项动态 `coef24`（`2204 B` 记录会被内核拒绝）。换用极端暖光/偏色光源时，`05 PT`、`12 GR 正片`、`02 FL2` 仍有一定跨色温漂移（详见实测报告）。
- **空间效果边界**：4 级硬件色彩管线仅做逐像素色彩与明暗影调映射，不包含胶片颗粒、高光柔光光晕、暗角或锐化。
- **外置包上限**：SD 卡 `/ZVC/` 最多识别 **12 个 `.bin`**，超限会被静默丢弃；单包 **1–18 档**。
- **未再分发素材**：个人自有或授权不明的第三方 `.cube` / 预设包不随公开仓库分发。

---

## 四、致谢与开源许可

本项目遵循 **[PolyForm Noncommercial License 1.0.0](LICENSE)**（**严禁任何商业用途，任何引用/移植/转载必须保留本仓库与上游出处署名**）。

- **[`waisiwei17/sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin)**（`v1.0.1` / `8f047b5`，PolyForm NC 1.0.0）— 底座、引导链、部署工具与 core `.mod`
- **`jerry`（[@jbera123](https://github.com/jbera123)）**（MIT）— `zvc_fl4.ko` 两代 Grid Bank 延后回收修复（根治 Issue #2）与 Auto HDR/DRO 加固
- **[`ivica00/bionz-x-research`](https://github.com/ivica00/bionz-x-research)**（MIT / `qemu-a7c` GPL-2.0）— SMOD v2 / `mlv2` 与 `MenuTouchFull`
- **[`dino2048/ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT)**（GPL-3.0；早期 MIT 分支衍生 `zvc_fl4.ko`）— 实时色彩管线协议
- **[`ma1co/Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE)** / **[`dino2048/zv-e10-toolkit`](https://github.com/dino2048/zv-e10-toolkit)**（MIT）— USB Service Mode 通信层
- **[`niubima948-ctrl/CardPick`](https://github.com/niubima948-ctrl/CardPick)** / **[`reproducepark`](https://github.com/reproducepark)** — 社区生态工具与实验插件

> **免责声明**：Sony / α7C / ILCE-7C 为 Sony Corporation 注册商标。本项目与索尼公司无关，刷机与使用风险自负。
