# 已知问题台账

本仓库的 issue 登记以这个文件为准（GitHub Issues 标签页为空，全部条目在这里维护）。每条都有编号，可以直接拿来当 GitHub issue 的标题。

**状态含义**：`OPEN` 未解决 / `UNVERIFIED` 已实现但未在实机验证 / `DESIGN` 设计使然，不会修 / `CLOSED` 已证伪或已解决。



***

## P0・阻断级：会让人装不上，或装坏

### A7C-000 仓库原本不自带开机钩子：新机装完不会自启 `FIXED（v2.2.1 收口）`

**现象**：在从未装过 A6400 Extra-Menu / ZV-E10-Custom-LUT 那套的机身上跑完 `install.py`，当下可用（浮层能长按唤出、点选生效），但**冷启动后长按 MENU 无反应**，`/setting/zvc/` 里文件都在、`look-touch.log` 也还是旧的。

**原因**：`install.py` 的「挂开机自启」只做 `cp zvc-boot.sh → .bak` + `chmod 755`，**从不写入任何东西让它在开机时被执行**。真正调用 `/setting/zvc/zvc-boot.sh` 的是上游钩子：`/etc/ld.so.preload` 一行 → `/etc/a6400-autoexec.so`（由机身 `/usr/lib/libAK8975.so` 用上游 `tools/build_autoexec_hook.py` 改出，部署时 `--install-hook`）。作者本人的机身早年装过 film runtime，所以这套插件一直「搭在别人的钩子上」。

`boot/zvc-boot-original.sh` 末行是 `/tmp/zvc_sel0.elf`，即为该钩子体系留下的原脚本备份。

**修复（v2.0 起）**

- 实机读出钩子本体并入仓库：`boot/hook/a6400-autoexec.so`（45,428 B，sha256 `f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7`）+ `boot/hook/ld.so.preload`（单行模板）→ 干净机身装一次即永久自启。
- `tools/install_hook_fileonly.py`：读备份 → 写 `.so` → 写/追加 preload → 逐字节读回校验，不一致即停。
- `tools/remove_hook_fileonly.py`：还原/清空 preload，钩子不再加载（可逆，回到原厂开机）。
- `tools/check_hook.py`：只读体检，逐条读 preload / hook / zvc-boot.sh / disable_hook 并给结论。
- `install.py` 增加 `check_boot_hook()` 前置检查，缺失时明确警告「重启后不自启」；README 增「开机钩子：仓库自带」章节与 `boot/hook/README.md`。

**实机证据**：`/etc/ld.so.preload` = 单行 `/etc/a6400-autoexec.so`（23 B）；`/etc/a6400-autoexec.so` 与 `/tmp/a6400-autoexec.so` sha256 完全相同 → `/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一 inode（删 `/tmp` 那份会连带删掉钩子）；原厂 `/usr/lib/libAK8975.so` 同为 45,428 B、sha256 `286e6848…`，即钩子为其改字节副本。

**验证记录（2026-12-01，α7C FW 2.00 实机）**

- 只读探测：`docs/evidence/hook-probe-20261201.log`
- 安装器两条写路径：写 `.so` 45,428 B → 读回 sha256 一致；写 `.preload` 1 行 → 读回一致（`docs/evidence/hook-install-20261201.log`）
- **冷启动复验通过**：拔 USB → 拔电池 10 s → 开机等 30 s–1 min → 半按快门 → 轻触屏幕 → 长按 MENU 2 s，浮层正常唤出，`钩子 → zvc-boot.sh → loader → 浮层` 全链完整

**仍未验**：在**确实没有钩子**的干净机身上从零走一遍（本机原本就有上游钩子，只能验证"重写/校验"路径，无法验证"首次创建"路径）。

**v2.2.1 补记（2026-12-01）：上面这条"仍未验"被社区实测证伪了一半**

干净 ILCE-7C（FW 2.00）实测：装上 `f2fd27f7…` 那份钩子后，冷启动 500 秒内 `/setting/zvc/autoexec.log` **零记录**；插 USB 约 2 秒后立刻出现 `autoexec uptime=511.78 / 511.79`，10 秒内 `INSTALLED`；`pidof bsa_server=694`（蓝牙开着，排除蓝牙关）。结论：钩子里的路径写死 `/tmp/autoexec.sh`，而会 exec 的进程全都启动在 `/etc` 已挂载、`/tmp` 未挂载的窗口里，`access` 失败即静默 `return`，整轮开机再无新进程可挂 → 干净机身第一轮永远等不到，只有插 USB 新起的进程能"撞"出来。

**v2.2.1 修复**

- `boot/hook/a6400-autoexec.so`：`/tmp/autoexec.sh` → `/etc/autoexec.sh`，16 字节等长替换，尺寸仍 45,428 B，sha256 `160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883`（与社区独立补丁逐字节相同，交叉验证）；原版留档 `boot/hook/upstream/a6400-autoexec.so`（`f2fd27f7…`，不装）。
- **补齐原本完全缺失的一环**：`boot/autoexec.sh` → `/etc/autoexec.sh`（钩子 exec 的入口，等 `/setting` 就绪 ≤30 s 后拉起 `zvc-boot.sh`）。此前 `install.py` 的 8 文件清单与 `dist/` 都没有它，干净机身装完其实缺这一环。
- `tools/patch_boot_hook.py`：幂等再生成，断言尺寸/唯一命中/目标哈希，不符拒写。
- `install.py` 第 2 步「装开机钩子三件套」：旧版自动识别替换、第三方钩子拒覆盖（`--force-hook`）、备份到机身 `/setting/zvc/hook-backup/`、逐字节读回。
- `zvc-boot-a7c-look.sh`：film-runtime 等待加 20 秒观察窗，干净机身不再空等 240 秒。
- 社区另一条路（`a7c-boot-poll.c` 轮询版钩子）未采纳：本版走"改路径 + 补入口"，改动更小、可回滚。

**遗留**：本作者机身仍是"替换旧钩子"路径，干净机身首次创建路径的最终结论以社区实测为准，本仓库暂无独立复现记录。

### A7C-001 只装浮层 = 遥控器，画面不变

**状态** `CLOSED`（v0.1.1 修）

现象：浮层能出、行能高亮、点下去界面有反应，颜色纹丝不动。

原因：`a7c-look-ui2.so` 只负责画 UI 并把槽号 `write(0x7E5D)` 发给内核模块。**没有成像侧模块时，这些写入没有接收者。**

处置：v0.1.1 起 `vendor/` 自带 `zvc_fl4.ko` + `zvc_all_sel1.elf`，`install.py` 一并上传。README 里补了「三层结构」表。

> 这条是本项目 ** 已被外部 AI 误判为「文件漏传」** 的直接原因，措辞已同步修正。

### A7C-002 机身已有别的 loader 时 `install` 必然失败

**状态** `OPEN`（有可用规避，未做成自动识别）

`install` 要求 hook 处是**原厂 12 字节**。只要之前装过 A6400 film runtime 那套，那里已经是 stub，`install` 永远报 `code_bytes` 不符。

规避：先用**那个 loader 自己的** `a6400-remove-persist.req` 摘掉（`op=2` 要求代码区字节与请求 payload 恰好相等，用错 payload 摘不掉），再装本项目的。开机脚本已固定 `remove → install` 顺序。

缺口：`install.py` 目前只能**事后**根据 `hook_readback` 失败给出提示，做不到事前探测「装的到底是谁的 loader」。

### A7C-003 `remove` 与 `install` 塞进同一次脚本连做 → 上传超时

**状态** `DESIGN`

`remove` 的冻结 / 恢复耗时实测 12 ms / 33.8 s / 74 s 不等，其间 USB 是死的，紧随的写操作必然超时。

约束：必须分两次调用（两次进程）。`install.py` 只做 install、不做 remove，天然守住了这条。

### A7C-004 机型或固件不符时，轻则 `-22`，重则写坏 UI 进程

**状态** `DESIGN`（硬约束）

`code / state / hook / dlopen / dlsym` 五个地址硬编码为 `0x0f07b708 / 0x0406a920 / 0x06632a88 / 0x04019bb1 / 0x04019c49`，全部来自 **ILCE-7C FW 2.00 /&#x20;**`39119_05.2021111501`。

`install.py` 已加前置拦截：`/proc/version` 不含 `3.0.27_nl-rt106` 直接中止；`check` 阶段三个地址任一不命中即中止。

### A7C-005 没有救砖通道

**状态** `DESIGN`

本机身没有公开的恢复模式，写到 `im.elf` 里的东西一旦把 UI 进程搞死，只能断电重启（靠 RAM-only 特性自愈）。**如果是开机自启写坏了，普通重启救不回来。**

由此：`install.py` 默认挂自启，但 `--no-autostart` 保留「只装 RAM 版」这条路给不愿承担风险的人。

### A7C-006 开机自启有极小概率整机冻死

**状态** `OPEN`

现象：LCD 全僵，无响应；断电重启恢复。

成因：`remove` 的冻结 / 恢复撞上开机负载，`resume` 没回来。本机实测 **1 次**。

可选缓解（尚未实现）：把 loader 交换推迟到 `uptime ≥ 90 s`；交换前先 `check`，已经是本项目 loader 就跳过。

用户决定：**不实现**（原话「不用改咯了」），因此本条长期保持 OPEN，靠文档告知。

### A7C-007 `install.py` 只在 dry-run 与判据层面验证过，未实机跑完

**状态** `UNVERIFIED`

已验：`--dry-run` 列出的 8 个文件与大小全部正确；`check` / `install` 的成功判据取自 `docs/05-verified.md` 的实机日志（`code_bytes=416`、`hook_readback=1`）。

未验：`install.py` 自身端到端（上传 → 自检 → 安装 → 挂自启）尚未在真机上跑过一次。

影响：首次使用者实际上是第一个实机验证者。出问题时按 `docs/06` 对照判据定位。

### A7C-008 用户侧 `0xC0000142` 崩溃

**状态** `CLOSED`（非本仓库缺陷）

朋友那台机器上 `python --version` 都跑不起来，任何脚本都活不过启动。这是 Windows 上 Python 与 VC++ 运行时损坏，跟相机、跟本仓库都无关。

处置建议：重装 Python（勾选 Add to PATH）+ 安装 VC++ 2015-2022 x64 运行库。

### A7C-009 macOS 上装不上：会话时序 / 干净机身目录 / 非 ASCII 命令三连坑 `FIXED（v2.3）`

**状态** `FIXED`（2026-12-05，macOS 实机全程验证）

**现象**：在 macOS（Apple Silicon，libusb 1.0.30）上按 README 走，连续撞三堵墙——

1. root 之外完全连不上相机：MSC 接口被 `AppleUSBMassStorageClass` 占用，`claim`/`detach_kernel_driver` 均 `Access denied (insufficient permissions)`；
2. 提权后走到第 1 步就死：第一条 `cam.put` 报 `Senser file control error 130`——干净机身**没有 `/setting/zvc` 目录**，FileControl WRITE 直接拒绝；
3. `install.py --status` 崩 `UnicodeEncodeError: 'ascii' codec can't encode character '\u7a7a'`——`do_status` 里 6 处 `cam.sh` 的中文回退串过不了终端通道的 ASCII 编码（**任何平台都会崩**，与 macOS 无关）。

修好前两坑后又在第 3 步（`check`）撞上 `GUARD_FAIL reason=probe_hook`——那不是本条的锅，见 A7C-015。

**原因**：

1. macOS 无 Zadig 等价物，raw USB 访问只能提权（zv-e10-toolkit 文档同款做法：`osascript` 管理员弹窗 + `launchctl asuser`）；
2. `upload_all` 直接开写 `/setting/zvc/…`，从不建目录。作者机身与社区验证机都带着 film runtime 时代的 `/setting/zvc`，所以这个坑在 Windows 上从未暴露；
3. `zve10_common.frame(...).encode("ascii")` 是硬编码 ASCII，shell 命令串里一个非 ASCII 字符就炸。`do_status` 的 `echo '(空)'`、`'hook: 在'` 等 6 处全部踩线；
4. 顺带：`a7c_lookctl.py` 的 `open()` 把设备绑定后**在 `senserShellCommand` 返回之后**才用句柄——PMCA 在 `complete()` 回调返回后即发 StopSenser，macOS 上相机立刻退出 service mode，第一条命令就 `No such device`。Windows 上此路径侥幸可用。

**修复（v2.3）**：

- `install.py`：`upload_all` 先 `busybox mkdir -p /setting/zvc` 并校验（顺带探测 `/tmp_bt`）；`do_status` 的 6 处 shell 回退串全部 ASCII 化（打印标签仍是中文）；
- `tools/a7c_lookctl.py`：senser 会话改由后台线程持有（`complete()` 回调里等 `close()` 放行），`close()` 才让 StopSenser 收尾——全部 `sh()/put()/get()` 都发生在会话存活期内。这是 zv-e10-toolkit 在 macOS 上验证过的同款模式；
- 新增 `scripts/run-macos-admin.sh`：非 root 时自动弹一次管理员密码窗以 root 重跑自身，内置 toolkit/venv 探测。

**验证记录（2026-12-05，ILCE-7C FW 2.00 实机，macOS）**：`docs/evidence/macos-install-20261205.log`——干净机身基线 → 8 文件 + 钩子三件套全部读回一致 → 冷启动后开机日志 `INSTALLED code_readback=1 hook_readback=1 state_readback=1` / `swap done uptime=45.85` → `/tmp_bt/a7c-look-ui2.so` 三段映射在 `im.elf` maps 中。卸载验证：`docs/evidence/macos-uninstall-20261205.log`。

**仍未验**：Intel Mac；`run-macos-admin.sh` 的默认 `../zv-e10-toolkit` 相对布局（实测用的是显式 `A7C_TOOLKIT_HOST`）。



***

## P1・功能限制：不是 bug，是这套东西怎么工作的

### A7C-010 RAM-only，重启即失效

**状态** `DESIGN`

注入只发生在内存里，固件镜像零改动。冷启动即清空 —— 这既是安全网，也是「每次开机都得重来」的来源。挂自启就是为了消掉这一半。

### A7C-011 换 `.so` 必须冷启动

**状态** `DESIGN`

同一路径的 `.so` 不会被二次 `dlopen` 重载，旧实例会一直留在 `im.elf` 里直到重启。

绕法：改 `LOOK_MODULE_PATH` 换新文件名并重编 payload + req。

### A7C-012 开机后必须轻触屏幕一次

**状态** `DESIGN`

payload 只挂在 `libObj` 的 `dlopen` 桩上，开机后得先发生一次 `dlopen` 才挂得上模块。轻触屏幕会触发（原生换 UI 资源时调 `dlopen`）。之后浮层常驻。

### A7C-013 USB 插着看不到颜色变化

**状态** `DESIGN`

service mode 下实时取景被挂起，LUT 采样不跑。**点选是生效的，只是预览不刷新。** 拔线即见。

### A7C-014 仅支持 α7C FW 2.00 单一配置

**状态** `OPEN`（能力边界）

没有验证第二台机身、第二个固件版本、也没有 ZV-E10 之外的映射。要做就得重做地址与 payload 长度，属于新工程而非 bug 修复。

### A7C-015 guard 的 check/install 有「冷启动时间窗」：高 uptime 机身必报 probe_hook

**状态** `OPEN`（设计约束，已有可靠出口）

**现象**：相机连续开机超过约 30 分钟后，`check` / `install` 阶段 guard 报 `GUARD_FAIL reason=probe_hook rx=06015000-0736b000`、`END result=-12`。`hook=06632a88` 明明落在正确的 `r-xp /usr/lib/libObj.so` 区域里，FREEZE/RESUME 也全部正常。

**原因**：guard 的前验要求 `hook` 处是**原厂 12 字节的 dlopen 桩**。相机运行一段时间后，这块桩字节会被运行时（惰性绑定/桩改写）动过，字节比对不再通过，guard 按 design 拒绝继续——这是防呆，不是故障。冷启动后约 1 分钟内字节是原厂状态，guard 全链通过（实测开机 45.85 s 即 `INSTALLED ... readback=1` 全绿）。

**出口**（不需要改代码）：**拔电池 10 s 真断电冷启动，让开机脚本自动装**。`zvc-boot.sh` 在开机 ~37–46 s 完成摘旧装新，天然落在时间窗内。手动在高 uptime 机身上反复重试 `install.py` 没有意义。

**待办**：guard 侧可以考虑把「原厂字节」前验放宽为「hook 处是我们的分支 OR 原厂字节」，让高 uptime 机身上的手动 remove→install 也能跑；涉及 vendor 产物重编，暂不动。



***

## P2・工程与维护

### A7C-020 心跳依赖偷来的 vtable，索尼改 UI 就会崩

**状态** `OPEN`（已加固到「失败即退出」）

通过 `vtable[32] == onAnimate` 校验后才接管；不等则返回 `-6` 放弃。硬塞进去会在索尼下一次换 UI 时崩。任何固件更新后都要重新核这个偏移。

### A7C-021 18 档映射是推断结果，未逐档与实拍一一核对

**状态** `UNVERIFIED`

依据：19 张同机位连拍（`DateTimeOriginal` 已被剥离），靠相邻帧色差连续性（12.0 vs 随机 19.4）+ 饱和 / 高光 / 黑位排序定出的对应关系（u13 饱和 97 = Velvia、u09 黑位最深 = ClassicChrome、u18 最平 = GR\_Negative、u11 高光最黄 = NostalgicNeg）。判定为 u01–u18 → 槽 1–18，u19 = 槽 0。

缺口：没有一次「指定槽位 → 单拍一张 → 目视确认」的闭环。若顺序有误，重排成本很低（改拼接脚本的标签数组即可）。

### A7C-022 相机 shell 缺一堆常规命令

**状态** `DESIGN`

没有 `xxd sha256sum tail tr printf df head du stat file ps wc`；有 `dd ls grep sed cat cp mount insmod sync cmp echo chmod sleep rm pidof` + `busybox`。

副作用：`busybox dd` 不支持 `conv=notrunc`；看文件尾部只能用 `dd if=f bs=1 skip=440 count=1000`；哈希只能回 host 算。

### A7C-023 构建：`--build-id=none` 写成裸选项会静默出错

**状态** `DESIGN`

必须是 `-Wl,--build-id=none`。写成裸的，ld 当未知选项放过，`.text` 里多 20 字节 note，payload 与 req 里的 `len` 对不上。另：`-Werror` 下未使用的 `C_GOLD` / `C_CLEAR` 会直接编译失败。

### A7C-024 GitHub 网页上传会压平目录；`.gitignore` 容易漏

**状态** `OPEN`（流程问题）

网页「Add files via upload」在某些路径下会把子目录拍平（`webkitRelativePath` 为空），文件全落到根目录，`vendor/`、`docs/` 结构就没了。

规则：**只拖整个文件夹**，不要拖零散文件；上传后必须确认根目录同时有 `install.py`、`vendor/`、`src/ dist/ boot/ tools/ docs/`。`.gitignore` 是点开头文件，拖拽时可能不被选中，需单独 `Create new file`。

### A7C-025 仓库无法从本机推送（凭据通道不可用）

**状态** `OPEN`（环境问题）

本机 `git` 无可用凭据：GCM GUI 报 `fatal: User cancelled dialog`，GCM CLI `github login` 崩 `-532462766`，`GIT_TERMINAL_PROMPT=0` 直接 `could not read Username`。因此所有改动只能经网页上传落地。**这不是仓库缺陷，是发版流程的已知短板。**

### A7C-026 「朋友安装包」里的二进制未与机身 `/setting/zvc` 现状逐字节核对

**状态** `UNVERIFIED`

`SHA256SUMS.txt` 里的值是**构建产物**的哈希，不是从用户相机上回读的。要真正确认「装上去的和验证过的是同一份」，需要在 USB 连机时回读比对。



***

## P3・授权与合规

### A7C-030 `vendor/` 三件均为第三方产物

**状态** `OPEN`（需持续守住）



* `zvc_fl4.ko`、`zvc_all_sel1.elf`：移植 / 实现自 [dino2048/ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)（**MIT**），`NOTICE` 已含完整 MIT 声明，并明确本仓库随包分发该移植件。

* `a7c-look-guard.elf`：与 [PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu) 发布包同名文件**逐字节相同**（**PolyForm Noncommercial 1.0.0**），`NOTICE` 保留了 `Required Notice`。

待办：把第三方二进制公开进仓库这件事，尚未与 dino2048 沟通（用户明确「暂不回复」）。若上游提出异议，路径是把 `vendor/` 改为「安装时从上游下载」。

### A7C-031 全项目非商业

**状态** `DESIGN`

受上游一传染，本仓库整体按 PolyForm Noncommercial 1.0.0 发布：不得售卖、不得商用。想商用只能各自去找上游作者谈。



***

## CLOSED・已证伪的路（留档，避免有人重走）

### A7C-040 改 Sony 原生「我的菜单设置」插第 7 行

**状态** `CLOSED`

`viewUnified2.so` v14 → v21 共 21 个版本全部无效：插第 7 行不显示（页容量在布局阶段算死）、改 `st_value` / 调索引顺序后第 1 行仍是「添加项目」、改 `string_simplifiedchinese_f.uxc`（sha256 `be210e72…032cf2`）里 6 个标签零效果。

更根本：**菜单页不显示实时取景**，在菜单里选 look 本身看不到颜色。这条路从一开始不成立，浮层是唯一解。



***

## 提新 issue 需要的最小信息

贴到 GitHub Issues 或直接发我，请带这四项，否则大概率只能回一句「复现不了」：



1. `/proc/version` 全文 + 机身型号 + 固件版本号（如 `39119_05.2021111501`）

2. `python install.py --status` 的输出

3. 卡在哪一步：上传 / `check` / `install` / 激活（拔线 + 轻触 + 长按 MENU）

4. 若是「点了没反应」：`python tools/a7c_lookctl.py dbg` 里 `[4]` 的值（`-22` / `0` / 其它）