# CHANGELOG

## v2.3 — 2026-12-05（macOS 安装支持 · A7C-009）

**为什么做**

在 macOS（Apple Silicon、libusb 1.0.30、Homebrew）上从零走安装：普通用户连不上相机（MSC 接口被内核驱动占用）、提权后第一条 `writeFile` 报 `Senser file control error 130`（干净机身没有 `/setting/zvc`）、`--status` 崩 `UnicodeEncodeError`（`do_status` 的中文回退串过不了终端 ASCII 编码，任何平台都炸）。修完之后又在 `check` 撞上高 uptime 的 `GUARD_FAIL reason=probe_hook`（A7C-015，时间窗问题非本仓库缺陷）。收口路径：拔电池冷启动，开机脚本 45.85 s 自动 `INSTALLED`，全链在 macOS 实机验证通过。

**变更**

- **`tools/a7c_lookctl.py`**：senser 会话改由后台线程持有——`senserShellCommand` 的 `complete()` 回调里阻塞等 `close()` 放行，StopSenser 收尾发生在全部 `sh()/put()/get()` 之后。旧版「绑定即返回、事后再用句柄」在 Windows 上侥幸可用，macOS 上相机一退出 service mode 句柄就死（第一条命令 `No such device`）。这也是 zv-e10-toolkit 在 macOS 上验证过的同款会话模式。线程异常会带回 `open()` 报 `camera not found or session failed (...)`。
- **`install.py`**：`upload_all` 第一步 `busybox mkdir -p /setting/zvc` 并校验（干净机身 FileControl WRITE 会报 error 130 = 目录不存在），顺带探测 `/tmp_bt`；`do_status` 的 6 处 shell 回退串 ASCII 化（`echo '(空)'` → `'(empty)'` 等），打印标签保持中文。
- **新增 `scripts/run-macos-admin.sh`**：macOS 一条命令的提权入口。非 root 时弹一次管理员密码窗，经 `launchctl asuser` 以 root 重跑自身（照 zv-e10-toolkit `scripts/lib.sh` 的验证过的做法）；默认探测 `../zv-e10-toolkit` 与其 `.venv`，也可用 `A7C_TOOLKIT_HOST` 覆盖。
- **文档**：`docs/03-install.md` 新增「0.2 macOS」小节（前置 / 提权 / 会话时序 / 冷启动窗口 / 掉线节奏）；`docs/06-troubleshooting.md` 新增 13–16 条；`ISSUES.md` 新增 A7C-009（P0，FIXED）与 A7C-015（P1，时间窗约束）；AI-BRIEF / README / VERSIONS 同步口径。
- **实测存档**：`docs/evidence/macos-install-20261205.log`（干净机身基线 → 三坑现场 → 冷启动后 `INSTALLED ... swap done uptime=45.85` → maps 三段映射）、`docs/evidence/macos-uninstall-20261205.log`（卸载前后校验全 `No such file`）。

**未做**

- guard 的「原厂 12 字节」前验没有放宽（A7C-015 待办），高 uptime 机身仍只能走冷启动自动装。
- Intel Mac 未实测；`run-macos-admin.sh` 的默认相对布局（`../zv-e10-toolkit`）未走默认路径实测（实测用的是显式 `A7C_TOOLKIT_HOST`）。

## v2.2.1 — 2026-12-01（开机自启收口 · A7C-000）

**为什么做**

社区在**从未装过 A6400 Extra-Menu / film runtime 的干净 ILCE-7C** 上装 v2.0：冷启动 500 秒内 `/setting/zvc/autoexec.log` 零记录，插 USB 约 2 秒后突然冒出两条 `autoexec uptime=511.78/511.79`。根因是钩子里写死 `/tmp/autoexec.sh`——会 exec 的进程（蓝牙子进程、`im.elf`）都跑在 `/etc` 挂载之后、`/tmp` 挂载之前，`access` 失败静默 `return`，整轮开机再没有新进程可挂。

**变更**

- **钩子**：`/tmp/autoexec.sh` → `/etc/autoexec.sh`，16 字节等长替换（`/tmp/autoexec.sh` 与 `/etc/autoexec.sh` 同长），代码零改动；`boot/hook/a6400-autoexec.so` 45,428 B，sha256 `160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883`（与社区独立补丁逐字节相同）；原版留档 `boot/hook/upstream/a6400-autoexec.so`（`f2fd27f7…`）。
- **新增 `/etc/autoexec.sh`**：仓库 `boot/autoexec.sh`，等 `/setting` 就绪（≤30 s）后 `exec` 到 `zvc-boot.sh`。这是原来缺的一环——仓库此前根本没有这个文件。
- **工具**：新增 `tools/patch_boot_hook.py`（幂等再生成，断言尺寸/唯一命中/目标哈希）；`install.py` 新增「装开机钩子三件套」步（旧版自动识别替换、第三方钩子拒覆盖需 `--force-hook`、机身备份 `/setting/zvc/hook-backup/`、逐字节读回）；`check_hook.py` 增加 `/etc/autoexec.sh` 项与 `/tmp` 版识别。
- **计时**：`zvc-boot-a7c-look.sh` 的 film-runtime `phase=daemon` 等待加 20 秒观察窗，干净机身不再空等 240 秒（实测空等期间装不上）；装了 film runtime 的机身照旧等满。
- **文档**：README / `boot/hook/README.md` / `INSTALL-WITH-AI.md` / VERSIONS 全部改为三件套口径；顺带修掉 PMCA 工具链仓库链接（`diegobermudez` → `dino2048`，原链接 404）。

**未做**

- 未在本作者机身复验（这台已装旧钩子，属"替换"路径）；干净机身结论来自社区实测 + 本机 `--status` 逻辑校验。
- 没有给 community 的"轮询版钩子"（`a7c-boot-poll.c`）单一实现，本版走"改路径 + 补入口"两条最小改动。

## v2.2 — 2026-12-01（跟进上游 default-18-film）

**为什么做**

上游把默认包从 `default-18` 换成了 `default-18-film`，18 款里 9 留 / 2 改名 / 7 移出 / 7 新增，并顺带重训了 FL2、FL3 的曲线。这一版把新清单搬进机身；2.1 的调参页按决定搁置，源码回退到 v2.0。

**变更**

- **清单**：槽 1–18 改为 `FL` `FL2` `FL3` `IN` `PT` `Provia` `Classic Chrome` `Classic Neg.` `Reala Ace` `Nostalgic Neg.` `Acros` `GR Positive Film` `GR Negative Film` `Leica M9 Standard` `Kodak Portra 400` `Kodak Gold 200` `Kodak 2383` `CineStill 800T`；移出 `ST` `NT` `SH` `Astia` `Velvia` `ProNegHi` `ProNegStd`。
- **数据**：新增 `tools/build_look_elf.py`，直接吃上游 bundle（v1/v2 都认），转成内核要的 2048 包并产出 `zvc_all_sel1.elf`；对旧包重建逐字节复现原文件。
- **档名**：改为短标识 + 中文注，最宽 65 px（可用 118 px），`▸` 换 ASCII 的老问题不受影响。
- **回归**：`src/look_menu.c` / `look_menu.h` / `look_ui.c` 回退到 tag `v2.0`，2.1 调参页源码留在 `looks-v2/ui-2.1-backup`。

**产物**

- `vendor/zvc_all_sel1.elf` 40,960 B，sha256 `52db63944b87dd61a1b87a9ad405d62c1f6f9235626f002a9b52dbe688b6e6c4`
- `dist/a7c-look-ui2.so` 9,364 B，sha256 `94f1feb7a135e0e93917ee55bddeb26978c2403893c0d60619c1d10d0803b418`
- `vendor/zvc_all_sel1.default-18.elf`（旧包归档，`44cf9514…`）
- `docs/09-upstream-diff.md`（逐槽对照与格式差异）、`docs/images/look-page-2.2-p{1,2,3}.png`

**未做**

- 没换内核：上游 v2 的 `coef24` 只有新内核读得懂，新内核多一个 `FL24` 钩子点，牵出十几个内部指针要逐个验，留到 2.3。
- 本轮 FL2/FL3 的色度部分因此还是中性系数，只有曲线与矩阵跟上。

## v2.1 — 2026-12-01（色彩拟合 A 路线）· 已搁置

**为什么做**

「修现有 18 档偏色」原先没有依据。先用 19 张同机位连拍（`u01–u18`→槽 1–18，`u19`→槽 0 原厂基准）做 CIELab 实测，得出两个结论：色相不是主因（18 档平均 |Δa,Δb| 仅 2.8），影调才是——`SH 高调` 黑位 +49.7/255、反差 0.71，`IN 即刻` 黑位 +23.9，`FL 胶片` 整体 +9.1 亮。因为 `FD_ADJ` 没有色相通道，这个结论直接决定了 A 路线可行、B 暂不必做。

**变更**

- **新增调参页**：选档页第 3 页多一行「调参 >」（占用原来重复的「关闭 Look」空行）；点进去是当前档的 6 行参数——对比 / 饱和 / 高光 / 阴影 / 褪色 / 强度。
- **命中方式**：每行左半屏减、右半屏加（`x < 76` 为减），只看 y 判行，不要求瞄准；按住 420 ms 后每 110 ms 连发，避免 −9…+9 需要点十几次。
- **即时生效**：每次 ±1 立刻 `write(0x7E5D, packed, slot)`，取景画面同步变化，不需要重刷 `.so`、不需要冷启动。
- **参数落盘**：抬手/复位时向 `/setting/zvc/look-adj.log` 追加 `slot=N c= s= h= sh= f= st= w=%08X`，上限 300 行；用 `tools/read_one.py` 拉回即可，不必拍屏幕。
- **空行清理**：第 3 页原先有两个多余的「关闭 Look」（索引 19/20 被当成关闭项），现在只保留真正的关闭项，其余留空。
- **底栏提示**：第二块改为「先选档再调参」，说明入口的前置条件。

**产物**

- `build/a7c-look-ui2.so` 13,472 B，sha256 `a5ff564a5164b13c7327278a89ef6cd92ed40f5131595329850dee6bd5b6c781`
- `tools/analyze_look_cast.py` → `docs/look-cast.md` / `docs/look-cast.json`（18 档 × 9 指标）
- `tools/mock_tune_page.py` → `docs/images/look-tune-2.1-mock.png`、`docs/images/look-picker-p3-2.1-mock.png`
- `payload.bin` 与 `a7c-look-guard.elf` 逐字节不变（loader 不换）
- `dist/` 仍为 2.0 发布版，本版为开发件

**未做 / 待实机**

- 实机未验（编写时相机未连接）：调参页命中、连发、日志落盘三处需要在真机上过一遍。
- 18 档默认仍为中性；把实测偏差换算成的建议值只写进了 `docs/look-cast.md` 作为假设，未烧进代码。
- 色相偏差若仍不满意，只能走 B（重做 `zvc_all_sel1.elf`）。


## v2.0 — 2026-12-01（已实机验证，发布版）

浮层完成版：分页、通栏按键、原始档名、全简体文案。实机四轮迭代后定版。

**变更**

- **分页**：每页 7 行、共 3 页（19 项＝18 档 + 关闭）；`look_menu_top()` 按页对齐，`look_menu_page_count()` 返回 3。
- **翻页键**：初版为左右并排（`prev 4..76` / `next 76..148`, `y 364..400`），实测「上一页」不可点——日志显示按压坐标 `x≈85–112, y≈347–353` 全落在右半边。改为**左栏通栏上下堆叠**：`上一页 y 302–344`、`下一页 y 348–390`，命中判定只看 y（`y >= BTN_NEXT_Y0-2` → 下一页，等），横向任意位置均可。
- **离开键**：左栏底部通栏 `y 396–474`，颜色用选中态，点击调 `look_menu_close()`；MENU 长按仍可退出。
- **档名改原始标识**：`ST 标准` / `PT 人像` / `NT 中性` / `FL 胶片` / `FL2` / `FL3` / `IN 即刻` / `SH 高调` / `ClassicChrome` / `ClassicNeg` / `NostalgicNeg` / `Astia` / `Velvia` / `ProNegHi` / `ProNegStd` / `Provia` / `GR_Positive` / `GR_Negative`（与 `docs/04-kernel-protocol.md` 槽位表一一对应）。
- **排版**：标题「创意 LOOK」左对齐上移（`y 8`）、橙色短横压其下（`y 40`）、分割线 `y 76`、档名 `y 50`；底栏三条提示改为等距三块（`x 172 / 302 / 448`）。
- **文案全简体**（此前混有繁体）。
- **触摸日志**保留：`/setting/zvc/look-touch.log`，每行 `s= x= y= v= t= b= p=`，上限 240 行——正是靠它定位了翻页键错位。

**修掉的三个实测 bug**

1. `touch_ready` 永不置位（v1.2/v1.2b 把抬起无条件置位包进了 `if (touching)`）→ 所有点按被 `if (!m->touch_ready) return 0;` 丢弃，表现为「无法选中，无法触摸」。
2. 翻页键热区与实际按压坐标错位（见上）。
3. 底栏文字挤压、标题层级颠倒。

**产物**

- `build/a7c-look-ui2.so` 9,364 B，sha256 `d3e047ef44203a19d83d5b2a3ca2f48e048a20e136ef587efdd5d94ccfa11d93`，md5 `8cfa59b3430629c65e2c95a7e05c3540`（机上读回一致）。
- `dist/` 同步为 2.0 产物；`payload.bin` / `a7c-look-guard.elf` 与 1.x 逐字节不变（loader 未改）。

**实机验证（2026-12-01）**

- 部署：`tools/deploy_fileonly.py`（FileControl 直写 + md5 读回）。每次换件后须**拔 USB、拔电池 10 s 冷启动**；开机先**半按快门**激活触摸屏，再长按 MENU 2 s。
- 结果：三键全部可点、翻页正确、离开即关浮层、档名与底栏排版符合设计。

**未做**

- 转盘/方向键导航：键码未取（`InfraInput::GetPhyKeyStatus` 可做打点版探测）。
- 标题仍为白色（`GEN_Label` 颜色属性 id 未确认）。
- 滑动翻页（拖动条）：需要拖动中不下发 `lay_slot`，留待 3.0 一并处理。

**文档补充（同日）**

- 新增「开机后请等 30 秒 – 1 分钟」章节：冷启动后约 37 s 才换 loader、装载浮层，这段时间按 MENU / 戳屏幕容易整机冻死；固定节奏改为「等够 → 半按快门 → 轻触一次 → 长按 MENU」。
- 效果样张回归：`docs/images/demo-family.jpg`（18 档全家福）、`demo-cat-nc.jpg`（用 NC/ClassicNeg 拍的猫）、`demo-incamera.jpg`（v1.0 旧版卡片界面，仅存档），来源为原 README 的 GitHub 附件。

**开机钩子入库（同日，修复 A7C-000）**

- 仓库原本只替换 `/setting/zvc/zvc-boot.sh`，**不自带开机钩子**；干净机身装完重启即失效（另一位用户实测踩到）。链路：`/etc/ld.so.preload` → `/etc/a6400-autoexec.so`（上游 A6400 Extra-Menu 由 `libAK8975.so` 改出）→ 开机执行 `zvc-boot.sh`。
- 实机读出并入库：`boot/hook/a6400-autoexec.so`（45,428 B，sha256 `f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7`）、`boot/hook/ld.so.preload`、`boot/hook/README.md`。
- 新增工具：`tools/install_hook_fileonly.py`（备份 → 写 `.so` → 写/追加 preload → 逐字节读回校验，不一致即停）、`tools/remove_hook_fileonly.py`（清空/还原 preload，可逆）、`tools/check_hook.py`（只读体检）、`tools/probe_hook.py`（抓钩子当模板）。
- `install.py` 增加 `check_boot_hook()` 前置检查；README 增「开机钩子：仓库自带，装一次永久生效」与「1b. 装开机钩子」步骤。
- 实机验证：写 `.so`、写 `.preload` 两条路径读回一致；拔电池冷启动后浮层正常唤出。证据见 `docs/evidence/hook-probe-20261201.log`、`docs/evidence/hook-install-20261201.log`。
- 硬注意事项：`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一 inode（`/etc/a6400-autoexec.so` ≡ `/tmp/a6400-autoexec.so`），**切勿 `rm /tmp/a6400-autoexec.so`**；停用请清空 preload。

## v1.1 — 2026-11-30（已实机验证）

把浮层从「4×5 卡片」改成对标机身「创意风格」页的竖条布局，让右侧整片留空给实时取景。

**变更**

- `src/look_ui.c`：`draw()` 重排——只绘制左侧 152 px 竖条 + 右侧细分割线 + 底部提示条，**不再铺全屏底**（原先是 alpha 148 的全屏矩形），右侧 488 px 一像素不画，取景原样透出。
- 档位由「4 页 × 5 行」改为「单条可滚动竖条」：`look_menu_top()` 让窗口跟随当前选中项（9 行窗口，共 19 项＝18 档 + 關閉）。
- 屏上文字改「創意 LOOK」标题 + 橙色短横 + 当前档名；底栏三条提示。
- 触控由「按行号」改为按线性档位（`look_menu_index_at` / `look_menu_pick`），支持在竖条内拖动跟随。

**产物**

- `build/a7c-look-ui2.so` 9,308 B，sha256 `0898523d056a3f4b…`，md5 `2701e6b672e014751657bfa240598bd4`；`payload.bin` / `a7c-look-guard.elf` 与 v1.0 逐字节不变（loader 未改）。
- 版式预览：`docs/images/look-page-2.0-mock.png`，渲染脚本 `tools/mock_look_page.py`。

**实机验证（2026-11-30 晚）**

- 部署方式：`tools/deploy_fileonly.py` —— 认证后用 `FileControl 0xff01` 直读直写，**不依赖服务终端**。机上旧件先读回存 `backups/a7c-look-ui2.so.v10-from-body`（9,304 B，md5 `ad81946e…`），再写新件并读回比对（MATCH）。回滚用 `tools/restore_fileonly.py`。
- 生效条件：必须**拔电池 10 s** 真正断电重启。仅拨电源开关 OFF/ON 时 SoC 未复位（插着 USB 更不会断电），`/tmp_bt/a7c-look-ui2.so` 仍是上一份旧副本，长按 MENU 唤起的就是旧界面。断电重启后 boot 脚本才重新 `cp`，界面即更新。
- 结果：左侧竖条 8 行可见、选中行橙色标条、右侧取景实时透出、顶部「創意 LOOK」+ 两位档号档名、底栏三提示，与设计一致。

**未做**

- 方向键/转盘导航：α7C 的 dpad 事件码尚未取得（`viewUnified2.so` 菜单代码里不出现键码，键处理在公共输入层），需要真机探测后再接。
- 标题文字仍为白色：`GEN_Label` 的颜色属性 id 未确认，橙色只体现在短横与选中条上。

## v0.1.2 — 2026-11-30

把全项目的已知问题收成一本台账。

**新增**

- `ISSUES.md`：23 条，分 P0 阻断（A7C-001~008）/ P1 设计限制（010~014）/ P2 工程维护（020~026）/ P3 授权（030~031），另留 CLOSED 段记录已证伪的原生菜单路线（040）。每条含现象、成因、处置与状态（`OPEN` / `UNVERIFIED` / `DESIGN` / `CLOSED`）。附「提新 issue 的最小信息」四项。
- README 增「已知问题」段，指向该台账。

**变更**

- 明确记录 `install.py` 状态为 `UNVERIFIED`：只做过 `--dry-run` 与判据核对，尚未实机端到端跑过。

## v0.1.1 — 2026-11-30

让「下载仓库 → 一条命令装完」成立：把此前刻意排除的安装件全部收进仓库。

**新增**

- `vendor/`：`zvc_fl4.ko`（α7C 成像侧内核模块，移植自 dino2048，MIT）、`zvc_all_sel1.elf`（18 档曲线加载器）、`a7c-look-guard.elf`（RAM loader 注入器，与 A6400 Extra-Menu 发布包逐字节相同）、`vendor/README.md`（来源、授权、哈希）。
- `install.py`：一键安装。传 8 个文件 → `check` 只读自检（`code_bytes=416` + 三个硬编码地址）→ `install`（`hook_readback=1`）→ 备份原厂脚本并挂自启。任一判据不符即中止。支持 `--dry-run` / `--status` / `--no-autostart`。
- `.gitignore`（此前线上仓库缺此文件）。

**变更**

- `NOTICE`：改写上游二、上游一的措辞——原本写「本倉庫不含該模組」，现明确 `vendor/zvc_fl4.ko` 即为该移植件、依 MIT 转授；guard 注明随 `vendor/` 分发且未修改。
- `README`：安装段从「三件事」改为一条命令，补三层结构表与完整性校验；`发到 GitHub` 段替换为「校验下载完整性」。
- `docs/02`、`docs/03`：产物位置由「去上游拿」改为本仓库 `vendor/`，并补一键安装入口。

## v0.1.0 — 2026-11-29

首个可用版本，ILCE-7C / FW 2.00 实机验证。

**新增**

- 原生浮层 LOOK 选择器：长按 MENU 2000 ms 唤出，4 页 × 5 行共 18 档，末页带「關閉 Look（回原廠）」。
- 底部三颗按钮：`Look 開/關`、`關閉`（只关浮层）、`下頁`。
- 点行 → `svc #0` 直接下发 `FD_APPLY(0x7E5D)`，`r1 = NEUTRAL`、`r2 = 槽号`，即时生效。
- 心跳用 Sony 原生 `onAnimate`（vtable[34]），15 ms 限速。
- 开机自启脚本：等 film runtime `phase=daemon` → 用它的 payload 摘掉它的 loader → 装我们的。
- `tools/a7c_lookctl.py`：status / upload / check / install / remove / dbg / pull / shell。
- `dist/`：本版可部署产物 + sha256，与仓库源码构建结果逐字节一致（已验证复现）。

**已知问题**

- 换 `.so` 必须冷启动；同路径二次 `dlopen` 不重载。
- 开机后必须轻触屏幕一次，模块才会挂载（payload 只挂在 `dlopen` 桩上）。
- 开机交换阶段有低概率把整机 UI 冻住（`remove` 的 resume 耗时 12 ms–74 s 波动）。实测出现过 1 次，断电恢复。
- 插着 USB（service mode）看不到颜色变化，必须拔线。
- 无救砖通道。

**走过的死路（不进仓库，只留结论）**

- `viewUnified2.so` 原生菜单 v14 → v21 共 21 版：插行、换 `st_value`、改索引、改 `.uxc` 字符串标签，全部无效果；且菜单页不显示实时取景，方向本身不成立。
- 第一版 `FD_APPLY` 用 `syscall(SYS_write, 0x7E5D, &req, 12)` 指针传参，被内核静默丢弃（`-22`），画面不动。
