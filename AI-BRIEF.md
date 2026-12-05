# 给 AI 的交接说明（α7C LOOK Picker）

> 这份文件是写给**下一个接手这个仓库的 AI**看的。读完这一份，你应该能直接动手，不需要再问用户背景。
> 人类版说明见 `README.md`；踩坑台账见 `ISSUES.md`；版本与路线见 `VERSIONS.md`；实测偏差见 `docs/look-cast.md`。

---

## 一、这是什么

给 Sony **ILCE-7C（α7C，固件 2.00，版本串 `39119_05.2021111501`）** 做的 LOOK 插件：长按 MENU 唤出一个浮层，左栏 18 档 LUT 曲线任选，点一下即时生效，右侧实时取景原样透出。

四层结构，少一层都不出画：

| 层 | 文件 | 职责 |
|---|---|---|
| ① 成像 | `vendor/zvc_fl4.ko`（14,252 B）+ `vendor/zvc_all_sel1.elf` | 把 LUT 采样挂进取景链路、开机灌 18 档曲线 |
| ② 浮层 | `dist/a7c-look-ui2.so` / `build/a7c-look-ui2.so` | 画左栏、把槽号与调整字写进内核 |
| ③ 注入 | `vendor/a7c-look-guard.elf`（17,468 B） | 把 ② 塞进 `im.elf` 的 `dlopen` 桩（改的是 RAM，不改固件镜像） |
| ④ 开机 | `boot/hook/a6400-autoexec.so`（`/etc` 版 `160971ca…`）+ `boot/autoexec.sh` + `/etc/ld.so.preload` | 钩子 exec `/etc/autoexec.sh` → 拉起 `/setting/zvc/zvc-boot.sh` → 把 ③ 装进去。**钩子里路径写死 `/etc/autoexec.sh`，不是 `/tmp`**（v2.2.1 改，见 A7C-000） |

---

## 二、硬事实（不许"优化"掉）

- **机型/固件唯一**：ILCE-7C / FW 2.00 / `39119_05.2021111501`。代码里地址全是硬编码，换固件必死。**不要建议用户升级官方 2.03。**
- **没有救砖通道**：写坏 `/etc` 或 `/setting` 里的东西，普通重启救不回来。任何写动作前必须先读回备份。
- 浮层状态在 `/tmp_bt`（内存盘），持久件在 `/setting/zvc`（闪存）。**换 `.so` 或换曲线都必须拔电池 10 s 真断电**，只拨电源开关不复位 SoC。
- 开机后约 37 s 才轮到 boot 脚本换 loader；**冷启动后要等 30 s–1 min 再操作**，早按 MENU / 猛戳屏幕会把整机冻死（发生过一次）。
- 触摸面板首次响应需**半按快门**激活；loader 只在 `dlopen` 时点火，所以开机后要**轻触屏幕一次**，再长按 MENU 2 s。
- `/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一 inode：`/etc/a6400-autoexec.so` ≡ `/tmp/a6400-autoexec.so`。**绝不要 `rm /tmp/a6400-autoexec.so`。** 停用钩子请清空 `/etc/ld.so.preload`（`tools/remove_hook_fileonly.py`）。`/etc/autoexec.sh` 是普通文件、**不在这个同 inode 里**，删了同样是关掉自启。
- 插着 USB 时相机处于 service mode，取景被挂起，**看不到颜色变化**；点选是生效的，拔线才显。
- `setTerminalEnable`（ProductInfo 17 B 包）在本机永远失败，**不要再用终端/服务 shell 路线**，一律走 FileControl。
- **macOS（v2.3 起）**：装/卸/体检一律 `scripts/run-macos-admin.sh [--status]`，以 root 运行（一次管理员密码弹窗；普通用户抢不到 MSC 接口）。三条节奏：每场 senser 会话结束相机掉线、等 ~20 s 再跑下一场；进程悬死在死句柄上就杀掉重跑（脚本幂等）；guard 只在**冷启动后 ~1 min** 装得上（A7C-015），高 uptime 报 `probe_hook` 就拔电池冷启动让开机脚本收口，别手动重试。

---

## 三、环境与常用命令

```powershell
$env:A6400_REPO="C:\Users\z\Documents\ChatGPT\A7C刷机\source-archive\A6400-Extra-Menu-main"
$env:A7C_ROOT="C:\Users\z\Documents\ChatGPT\A7C刷机"
$env:A7C_TOOLKIT_HOST="C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\host"
cd C:\Users\z\Doubao\chats\2026-11-27\new-chat\a7c-look-picker
```

| 目的 | 命令 |
|---|---|
| 编译浮层 | `python src\build_look_ui.py`（产出 `build/a7c-look-ui2.so`） |
| 部署 `.so` | `python tools\deploy_fileonly.py`（备份→写→md5 读回 MATCH） |
| 回滚 `.so` | `python tools\restore_fileonly.py backups\<文件>` |
| 读机上任意文件 | `python tools\read_one.py /setting/zvc/look-adj.log`（全文落 `logs/read_file.log`） |
| 装/停开机钩子 | `python tools\install_hook_fileonly.py` / `remove_hook_fileonly.py`（`install.py` 默认已装三件套） |
| 重生成钩子字节 | `python tools\patch_boot_hook.py`（`/tmp`→`/etc` 等长替换，断言 45,428 B 与 `160971ca…`） |
| 体检钩子 | `python tools\check_hook.py` |
| 判是否真冷启动 | `python tools\inspect_files.py`（比 `/setting/zvc` 与 `/tmp_bt` 的 md5 + boot 日志末尾） |
| 看 18 档实拍偏差 | `python tools\analyze_look_cast.py`（→ `docs/look-cast.md` / `.json`） |
| macOS 装/体检/卸载 | `scripts/run-macos-admin.sh [--status]`（自动提权；前提见 `docs/03-install.md` 0.2） |

Python 解释器用 `C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\.venv\Scripts\python.exe`（3.13，含 pyelftools / capstone / keystone / PIL）。

**流程铁律**：写完立刻读回校验 → 让用户拔 USB + 拔电池 10 s → 开机等 30 s–1 min → 半按快门 → 轻触屏幕 → 长按 MENU 2 s 验证。

---

## 四、当前状态

### 4.1 v2.0（已定版、已发布到 `v2.0` 分支 + tag）

- 浮层 `build/a7c-look-ui2.so`：9,364 B，sha256 `d3e047ef44203a19d83d5b2a3ca2f48e048a20e136ef587efdd5d94ccfa11d93`，md5 `8cfa59b3430629c65e2c95a7e05c3540`（机上读回一致）。
- 版面：屏幕 640×480；左栏 `STRIP_X1=152`、`STRIP_Y0=8`、`STRIP_STEP=42`、`STRIP_CELL_H=38`；每页 7 行、共 3 页（15 档 + `关闭 Look`）；通栏「上一页 `y 302–344`」「下一页 `y 348–390`」「离开 `y 396–474`」，命中只看 y；标题「创意 LOOK」在 `y 8`、橙横线 `y 40`、分割线 `y 76`、档名 `y 50`；底栏三块提示 `x 172/302/448`、`y 450`。
- 档名按上游原始标识：`ST 标准` `PT 人像` `NT 中性` `FL 胶片` `FL2` `FL3` `IN 即刻` `SH 高调` `ClassicChrome` `ClassicNeg` `NostalgicNeg` `Astia` `Velvia` `ProNegHi` `ProNegStd` `Provia` `GR_Positive` `GR_Negative`。
- 开机钩子随仓库自带（`boot/hook/` + `boot/autoexec.sh`），A7C-000 于 v2.2.1 收口：钩子路径 `/tmp/autoexec.sh` → `/etc/autoexec.sh`（16 字节等长替换，sha256 `160971ca…`，与社区补丁逐字节相同），并补齐原本缺失的 `/etc/autoexec.sh`。零钩子机身结论来自社区实测，本机只验过"替换旧钩子"路径。
- 诊断日志：`/setting/zvc/look-touch.log`（`s= x= y= v= t= b= p=`，上限 240 行）。

### 4.2 v2.1（**代码已在工作树写完，尚未提交、尚未实机验证**）

- 模块：`build/a7c-look-ui2.so` **13,472 B**，sha256 `a5ff564a5164b13c7327278a89ef6cd92ed40f5131595329850dee6bd5b6c781`（`dist/` 里仍是 2.0 那份，同步前先确认）。
- 入口：选档页**第 3 页多一行「调参 >」**（占掉原来重复的「关闭 Look」空行），点进去就是当前档的调参页。
- 调参页 6 行：对比 / 饱和 / 高光 / 阴影 / 褪色 / 强度；**左半屏减、右半屏加**；按住 420 ms 后每 110 ms 连发；`返回`（`y 302–344`）、`复位`（`y 348–390`）。
- 范围：对比·饱和·高光·阴影 −9…+9；褪色 0…9；强度 1…10（与内核 `zvc_adjust_valid` 一致）。
- 每次 ±1 立刻 `FD_APPLY`，画面同步变，不重刷、不冷启动。
- 落盘：抬手或复位时向 `/setting/zvc/look-adj.log` 追加 `slot=N c= s= h= sh= f= st= w=XXXXXXXX`，上限 300 行。
- 18 档默认值仍是 `NEUTRAL`（等于 v2.0 观感），所以调参页是"从已知画面起步"。
- **这三个文件还没提交**：`src/look_ui.c`（26.7 KB）、`src/look_menu.c/.h`、`tools/analyze_look_cast.py`、`tools/mock_tune_page.py`、`docs/look-cast.md/.json`、`docs/images/look-tune-2.1-mock.png`。

---

## 五、2.1 的活怎么往下干（A 路线：只调 FD_ADJ，不重做曲线）

**方向已定，不要改成 B**：曲线 `zvc_all_sel1.elf` 一个字都不动，只调「应用参数」打包字；用机内调参页现场调，调完回读日志，再把值烧成默认表。

### 5.1 接口与位布局

`FD_APPLY`（`0x7E5D`）= 把调整字与槽号直接塞进寄存器，**`r1` 是值不是指针**：

```c
register uint32_t r0 __asm__("r0") = 0x7E5Du;
register uint32_t r1 __asm__("r1") = packed;
register uint32_t r2 __asm__("r2") = slot;   /* 0 = 关 */
register uint32_t r7 __asm__("r7") = 4u;     /* __NR_write */
__asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
```

`zvc_pack_adjust(contrast, saturation, highlight, shadow, fade, strength10)`：

| 字段 | 位宽 | 范围 |
|---|---|---|
| contrast | 5 | 0–31 |
| saturation | 5 | 0–31 |
| highlight | 5 | 0–31 |
| shadow | 5 | 0–31 |
| fade | 4 | 0–15 |
| strength10 | 8 | **必须 1–10**（`zvc_adjust_valid` 卡这个） |

中性值 `NEUTRAL = 9 | 9<<5 | 9<<10 | 9<<15 | 0<<20 | 10<<24`；**`packed >> 28` 必须为 0**，否则内核返回 `-22` 且无任何日志。`FD_LOAD=0x7E5C`、`FD_CATALOG=0x7E5E` 需 `CAP_SYS_ADMIN`。

### 5.2 剩下的三步

1. **实机验证调参页**（这是 2.1 唯一的缺口）：部署 → 拔电池 10 s → 开机等 30 s–1 min → 半按快门 → 轻触屏幕 → 长按 MENU → 第 3 页「调参 >」。要确认四件事：6 行都能按（左减右加）、连发正常、`FD_APPLY` 真的改了画面（拔 USB 看）、`/setting/zvc/look-adj.log` 有行落下。
2. **回读并烧默认**：`python tools\read_one.py /setting/zvc/look-adj.log` → 取每档最后一行 → 写进 `src/look_ui.c` 的 `adj_table`（18 档 × 6 字段）作为初值 → 重编译 → 部署 → 冷启动复验「新默认自动生效、不用再进调参页」。
3. **收口文档**：`CHANGELOG` 记 v2.1 的每条改动前后参数、`VERSIONS.md` 补实机验证结论、`ISSUES.md` 关掉或新开相关条目、`README` 补一节「调参页怎么用」、打 tag `v2.1` 并推送。

### 5.3 验收标准

- 6 个字段都能按，`−9…+9 / 0…9 / 1…10` 到边界不越界（越界会被内核静默丢弃）
- 每次 ±1 取景画面立刻变化（拔 USB 状态）
- `look-adj.log` 能还原出「某档最终参数」
- 冷启动后新默认值自动生效
- 长按 MENU、`上一页/下一页`、`离开` 全部不回归

### 5.4 不要做的事

- 不要重做 18 档曲线（`zvc_all_sel1.elf`），那是 3.x 的事
- 不要动 `vendor/` 三个二进制、`boot/hook/`、`install.py` 的既有逻辑
- 不要按分析结果直接写死一套数值（内核参数非线性：`fade` 每 1 抬 `18/1023` 黑位，`low = contrast − shadows` 走抛物线，`strength` 是整条曲线的混合比例）——没有实机响应就只能算猜测
- 不要在拖动/连点时高频下发 `FD_APPLY`
- 不要新增 x 轴分割的按钮（v1.x 就死在这上面：按 `x≈85–112` 落在右半边，判定全错）
- 不要把「离开」「上一页/下一页」改成非通栏布局

---

## 六、已知坑速查

1. `touch_ready`：抬起分支必须**无条件**置 1，否则首触被丢弃 → 表现「完全点不动」。
2. 按钮命中：v2.0 起一律**只看 y 的竖直分带**，别再用矩形。
3. `place()` 的 label 需要显式居中坐标，否则文字会跑到按钮外。
4. 写 `/proc/*` 经 FileControl 一律 0 字节；判断状态请读 `/setting/zvc/*.log`。
5. 每次 FileControl 会话结束，设备会掉，**必须重新拔插 USB** 才能再连。
6. GitHub 推送在本机时通时断（`github.com:443`）；被拒时先 `git fetch`，远端 `main` 有一套网页上传留下的嵌套副本，`v2.0` 才是干净线。
7. 字符必须是 UTF-8 源文件 + 简体中文；`strlen` 判断别踩中文宽度。

---

## 七、许可

`a6400-autoexec.so`、`a7c-look-guard.elf` 源自 [PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)（PolyForm Noncommercial 1.0.0），18 档曲线与协议源自 [dino2048/ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)（MIT）。

> Required Notice: Copyright 2026 A6400 Extra-Menu contributors.

**整仓禁止商用**，详见 `NOTICE`。
