# Sony α7C (ILCE-7C) V5.3 发布说明

> **基于分支**：`v5.2`（上游 `waisiwei17/sony-a7c-open-plugin` `v1.0.1` 加固底座）
> **目标机型**：Sony α7C 一代（`ILCE-7C`），唯一锁定原厂固件 **`Ver. 2.00`**（`/version.txt == 39119_05.2021111501`）
> **许可证**：PolyForm Noncommercial License 1.0.0（严禁任何商业用途）

---

## 一、V5.3 更新内容（已全部通过真机验收）

### 1. 新增独立插件 `SoftFormat.mod`（软格式化，v7）
- **文件**：`release/v0.3-sd-boot/sd_card_files/mods/SoftFormat.mod`（`4,252 B`，SHA-256: `5582d4bb5380fb5b747eacc2d5a6de9d56844b720d8afda629b55290dc0b08ac`）
- **解决痛点**：在相机原厂格式化中会连同 `mods/` 与 `ZVC/` 一起清空。
- **核心功能**：
  - 挂在 `MENU` 第 7 页 `Mods` → **`软格式化`**（`AUTO_ON`，零 Hook、零 libc、零绝对重定位）。
  - **一键清理**照片 + 视频 + 索引目录：`DCIM`、`PRIVATE`、`MP_ROOT`、`AVF_INFO`、`CROP`。
  - **严格白名单保护（大小写不敏感）**：永久保留 **`mods`**、**`ZVC`**、**`SOUNDS`**、**`A7C_OFF`**、**`A7C_OFF.TXT`**。
  - 清理完成后**自动收起菜单**回到取景界面，并在顶部居中弹出 **3.5 秒橙框双行中文提示**：
    - `软格式化完成  已删 X 项`
    - `拍摄一张图片后即可完成清理`
- **源码与构建**：`src/mods/soft_format/soft_format.c`、`src/mods/soft_format/build_soft_format.py`

### 2. `LookPicker.mod` 默认内置包升级为 `内置优化V5`（18 款）
- **文件**：`release/v0.3-sd-boot/sd_card_files/mods/LookPicker.mod`（`62,988 B`，SHA-256: `c0c76dfd92d6a28cd0ff6964d0ba53c54e58270c77398385e186bb102891d964`）
- 将经过 ColorChecker 24 三光闭环定稿的 **`内置优化V5.bin`（18 款）** 原地烤入上游 `v1.0.1` 的 `LookPicker.mod v2.3.1` 数据表，**根治冷启动时默认 `CC / NC` 偏亮发白**。
- 零代码改动，100% 保留上游 `LOOK_LOG.TSV` 日志与无限次热切 `/ZVC/` 特性。
- **烤包工具**：`tools/bake_builtin_lookpicker.py`

### 3. 新增 `旧版内置包.bin` 并移除 `/ZVC/内置优化V5.bin`
- 从原版上游 `LookPicker.mod v2.3.1` 提取的 18 款标准 `ZVLOOK01` 包：
  - `release/v0.3-sd-boot/sd_card_files/ZVC/旧版内置包.bin`（`38,832 B`，SHA-256: `09029ad30e4b8ec57dbdc5e4731ad389f977617cfe122f724097b652c7c66696`）
- 因 `内置优化V5` 已直接成为 `LookPicker.mod` 的默认内置包，SD 卡 `/ZVC/` 移除重复的 `内置优化V5.bin`（外置包总数维持 **11 个 / 116 款**，≤ 12 上限，余 1 空槽）。
- **提取工具**：`tools/extract_orig_builtin_pack.py`

---

## 二、从 V5.2 升级方式（免连 USB、免重刷底座）

机身底座（`boot_shell` 6 件套）与 `V5.2` 完全一致，只需用读卡器更新 SD 卡：
1. 将 `release/v0.3-sd-boot/sd_card_files/mods/SoftFormat.mod` 拷入 `SD:/mods/`；
2. 将 `release/v0.3-sd-boot/sd_card_files/mods/LookPicker.mod` 覆盖拷入 `SD:/mods/`；
3. （可选）将 `旧版内置包.bin` 拷入 `SD:/ZVC/`，并删除重复的 `SD:/ZVC/内置优化V5.bin`；
4. 插回相机并**拔电池静置 30 秒冷启动**。
