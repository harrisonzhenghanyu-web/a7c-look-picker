# 版本与路线

α7C 插件（展示名；仓库代号 `a7c-look-picker`）。底座固定 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**，不随官方 2.03 走。

---

## v2.3 — 2026-12-05（macOS 安装支持，A7C-009 关闭）

不动成像、浮层与开机链路，只让「一条命令装好」在 macOS 上也成立。

| 项 | 内容 |
|---|---|
| 会话 | `tools/a7c_lookctl.py`：senser 会话由后台线程持有至 `close()`，StopSenser 收尾移到最后；macOS 上句柄不再先于脚本死亡 |
| 干净机身 | `install.py`：`upload_all` 先 `busybox mkdir -p /setting/zvc`（FileControl WRITE 对不存在目录报 error 130），顺带探测 `/tmp_bt` |
| 编码 | `install.py --status` 的 6 处中文回退串 ASCII 化，修掉任何平台都会炸的 `UnicodeEncodeError` |
| 提权入口 | 新增 `scripts/run-macos-admin.sh`：一次管理员弹窗，`launchctl asuser` 以 root 重跑自身，内置 toolkit/venv 探测 |
| 时间窗 | 确认 guard 的 `check/install` 只在冷启动后 ~1 min 内可用（A7C-015 登记），出口 = 拔电池冷启动让开机脚本自动装（实测 45.85 s `swap done`） |
| 存档 | `docs/evidence/macos-install-20261205.log`、`macos-uninstall-20261205.log`（安装/卸载全程实机输出） |

---

## v2.2.1 — 2026-12-01（开机自启收口，A7C-000 关闭）

只动"装一次、永久自启"这条链路，不碰成像与浮层。

| 项 | 内容 |
|---|---|
| 钩子路径 | `boot/hook/a6400-autoexec.so` 由 `/tmp/autoexec.sh` 等长替换为 `/etc/autoexec.sh`（16 字节，尺寸仍 45,428 B）→ sha256 `160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883`，与社区独立补丁版逐字节相同 |
| 原版留档 | `boot/hook/upstream/a6400-autoexec.so`（`f2fd27f7…`，仅溯源，不装） |
| 新增入口 | `boot/autoexec.sh` → 机身 `/etc/autoexec.sh`：等 `/setting` 就绪（≤30 s）后拉起 `zvc-boot.sh` |
| 幂等生成 | `tools/patch_boot_hook.py` 从 upstream 字节重算，断言尺寸 / 唯一命中 / 目标哈希，不符拒绝写盘 |
| 安装器 | `install.py` 增加第 2 步「装开机钩子三件套」，含旧版识别、第三方钩子拒覆盖（`--force-hook`）、机身备份到 `/setting/zvc/hook-backup/`、逐字节读回 |
| 开机脚本 | `zvc-boot-a7c-look.sh` 的 film-runtime 等待加 20 秒观察窗：干净机身不再空等 240 秒，装了 film runtime 的机身行为不变 |
| 体检 | `tools/check_hook.py` 增加 `/etc/autoexec.sh` 项，并区分 `/etc` 版与 `/tmp` 版钩子 |

---

## v1.0 — 2026-11-30（当前，已实机跑通）

| 项 | 内容 |
|---|---|
| 入口 | 自绘浮层，**长按 MENU 2000 ms** 唤出/关闭 |
| 装载 | `/etc/autoexec.sh` → `/setting/zvc/zvc-boot.sh` → `a7c-look-guard.elf` 写 `im.elf` 代码洞，改 `libObj` 的 `dlopen` 桩跳转 |
| 点火条件 | 开机后**必须轻触屏幕一次**（只有发生 `dlopen` 才执行 payload） |
| 界面归属 | 自成一套 640×480 深色卡片（4 页 × 5 行，18 档 + 关闭项 + 底部三键） |
| 成像层 | `zvc_fl4.ko`（14,252 B，5 个钩子点）＋ `zvc_all_sel1.elf`（18 档曲线） |
| 已知限制 | 换 `.so` 需冷启动；换 loader 时冻结 190 线程有低概率冻机；插 USB 看不到变色；无救砖通道 |

---

## v2.0 — 2026-12-01（当前，已实机验证）

浮层完成版。版式对齐机身原生「创意风格」页：左侧竖条挡位 + 右侧实时取景 + 顶部档名 + 底部提示，全程触屏操作。

| 项 | 内容 |
|---|---|
| 模块 | `a7c-look-ui2.so` 9,364 B，sha256 `d3e047ef44203a19d83d5b2a3ca2f48e048a20e136ef587efdd5d94ccfa11d93` |
| 入口 | 长按 MENU 2000 ms 唤出/关闭；**另可点左下「离开」** |
| 版面 | 左栏 152 px 竖条：每页 **7 行**、共 3 页（18 档 + 关闭）；右侧 488 px 一像素不画，取景原样透出 |
| 定位 | 顶部左「创意 LOOK」+ 橙色短横，其下 `NN 档名`；底栏三点提示（点选项目 / 选中即生效 / 半按快门激活预览） |
| 翻页 | 「上一页」「下一页」为左栏**通栏上下堆叠**按钮（`y 302–344` / `348–390`），任何横向位置均可命中 |
| 离开 | 左栏底部通栏按钮（`y 396–474`），独立于 MENU 长按 |
| 档名 | 按上游原始标识显示：`ST 标准` `PT 人像` `NT 中性` `FL 胶片` `FL2` `FL3` `IN 即刻` `SH 高调` `ClassicChrome` … `GR_Negative` |
| 触摸 | 首次需**半按快门**激活触摸屏；之后点选即时生效 |
| 文案 | 全部简体 |
| 诊断 | 触摸轨迹写 `/setting/zvc/look-touch.log`（`s/x/y/v/t/b/p`，上限 240 行） |
| 成像层 | 不变：`zvc_fl4_a7c.ko` 14,252 B + `zvc_all_sel1.elf` 18 档曲线 |
| 装载 | 不变：`autoexec.sh` → `zvc-boot.sh` → `a7c-look-guard.elf` 写 `im.elf` 代码洞 |
| 开机钩子 | **随仓库自带三件套**：`boot/hook/a6400-autoexec.so`（45,428 B，`/etc` 路径版 `160971ca…`）+ `boot/autoexec.sh` → `/etc/autoexec.sh` + `/etc/ld.so.preload` 一行；`install.py` 一次写全（备份→写入→读回校验） |
| 部署 | `tools/deploy_fileonly.py`（FileControl 免终端，写入后 md5 读回校验） |

### 已修掉的三个实测问题

1. v1.2 拖动版「完全点不动」：抬起分支被包进 `if (touching)`，`touch_ready` 永不置位 → 一切点按被忽略。
2. 翻页键按不动：热区与实际可点区域错位（按 `x≈85–112, y≈347` 落在旧的右半边）→ 改为通栏堆叠，只看 y。
3. 底栏文字挤在一起 / 标题与橙线顺序不对 → 标题上移压线，提示等距分三块。

---

## v3.0 — 规划中（目标：真·菜单内嵌，免触屏、免长按）

对标 `dino2048/ZV-E10-Custom-LUT`（ZV-E10 一代 2.02/2.03）的形态：**主菜单里多一个入口**，进去就是列表 + 实时预览 + 七项微调，全程方向键操作。

| 项 | v1.0 | v2.0 |
|---|---|---|
| 入口 | 长按 MENU 唤出自绘浮层 | **原生菜单内的标签/页面**，进菜单即见 |
| 装载通道 | `autoexec.sh` → `zvc-boot.sh` → guard 写代码洞 | **`/etc/ld.so.preload` → 预加载入口 `.so`**，主界面启动时拉起 `boot.elf` |
| 点火 | 需要轻触屏幕一次 | **不需要**，UI 起来时同步注入 |
| 界面 | 自绘卡片，像素级命中框 | 克隆原生控件：`tab` / `page` / `row` / `option` 节点 + 拷原生 vtable |
| 操作 | 触屏点行 | 方向键选择、`OK`/半按快门保存、`MENU` 取消 |
| 成像层 | `zvc_fl4.ko` | **不变**（同一套 5 钩子） |
| 档位包 | `zvc_all_sel1.elf` 18 档 | 沿用；可后置做 SD 卡多包 |

### 为什么不是重走 v14→v21 的死路

v14–v21 是在 `viewUnified2.so` 里**改既有菜单**：插行、改 `st_value`、改索引、改 `.uxc` 字符串标签，21 版全部无效果，且菜单页不显示实时取景，方向本身不成立。

dino 那套是**另一条路**：不改既有控件，而是新建 `tab/page/row/option` 节点，把节点挂进原生树（钩 `setRoot` 与 `PAS_MenuListTab::openLevel2Popup`）。读源码后确认：**菜单钩子与 cave 全在 `viewUnified2.so`**（`CAVE_OFFSET=0xA6EA30`、`HOOK_SET_ROOT=0x861EE8`、`HOOK_ENTER=0x86292C`），`libObj.so` 只是成像站点 `IMG_SITE_OFF=0x85EDDE`——"注入点在 libObj"是早期误记。所以 2.0 的关键不是"再试一次插行"，而是"新造一棵子树"。

α7C 侧对应的三件事已在离线钉死，见 `docs/08-native-menu-feasibility.md`：`setRoot 0x7FA2E0`（钩 `0x7FA2F0` 的 4 B `bl`，零复放）、`openLevel2Popup 0x7FACDC`（备用）、cave `0x9E2EC0`（12,000 B 零区，v15 已实测可执行）。

### 必须先在离线核对的四件事

1. **菜单结构**：α7C 2.00 是旧式菜单（`MENU → 相机设置1 → 创意风格`，Style Box 1–6），有没有可以挂"第 7 个标签"的层级？如果没有，2.0 退化成「在创意风格页里加一页/一行」。
2. **注入点**：✅ 已核对（`docs/08-native-menu-feasibility.md`）——钩子与 cave 都在 `viewUnified2.so`，符号表可用（4,110 个函数符号）。
3. **实时预览**：菜单页能不能稳定叠一层取景。ZV-E10 可以，α7C 未验证 —— **这条决定 2.0 成立与否**。
4. **与 film 那套的共存**：走 preload 入口后，是否还需要"先摘 film loader"这一步；两套 UI 钩子会不会抢同一棵 widget 树。

### v2.0 验收标准

- 冷启动后不触屏、不按 MENU，进主菜单即可看到入口
- 面板内同时可见实时取景、18 档列表、七项微调，能保存能取消
- 拔 USB 预览正常；与 PP、原厂创意风格的互斥规则生效
- 回退 = 删 `/etc/ld.so.preload` 那一行 + 冷启动，即回原厂

---

## 遗留（1.0 已记录，暂不修）

- `install.py` 备份顺序反了：先覆盖 `zvc-boot.sh` 再 `cp` 成 `.bak`，`.bak` 存的是我们自己的脚本；原厂 449 B 未保存
- `--no-autostart` 不生效：`upload_all()` 照样上传 boot 脚本，开机照样执行

---

*1.0 = 能用的浮层；2.0 = 长得像原生机。成像层两版共用。*
