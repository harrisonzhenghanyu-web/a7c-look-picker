# 交接报告：色彩校对工作（新窗口用）

> 本文件是**自包含**的交接件：新窗口只读这一份 + 仓库，就能开工，不需要翻旧对话。
> 生成时间：2026-12-07。仓库当前提交 `910c7fc`。

---

## 〇、一分钟速览

| 项 | 值 |
| --- | --- |
| 项目 | Sony **ILCE-7C（α7C）/ FW 2.00 / `39119_05.2021111501`** 的机内 LOOK 选择器 |
| 仓库 | `D:/A7C项目开发/a7c-look-v3`（GitHub `harrisonzhenghanyu-web/a7c-look-picker`） |
| 默认分支 | `v3.0`（与 `main` 同内容，都指向 `910c7fc`） |
| 当前版本 | **V3.6**，已装机并真机验证通过 |
| 机身产物 | `dist/a7c-look-v3.so` 13532 B，md5 `30ed23533224204fab754bad499c327e` |
| 旧仓库 | `D:/A7C项目开发/a7c-look-picker`（V2，**只读参考**，不要编辑/reset/clean） |
| 实验室 | `D:/A7C项目开发/a7c-emulator-lab`（ABI 工具、QEMU） |
| 待做 | **色彩校对**（见第三节）；另有拖拽路径的真机证据待补（见第六节） |

---

## 一、现在到哪一步了（V3.6，真机已验证）

V3.6 的全部内容：**强度控件从面板下缘搬到取景区下方的浮层工具条**，
`−` 放在 **x 350–396**（屏幕中部，V3.2 命中 15 次的位置），并修掉了
「按住滑条超过一帧时强度被拽到 10% 下限」的 bug。

真机硬证据（`backup/touch-log-latest.txt`，最后一段 91 次按压，
`tools/check_bottom_buttons.py --body` 判定 **PASS**）：

| 控件 | V3.4 | V3.5 | **V3.6** |
| --- | --- | --- | --- |
| `−` | 0 | 1 | **27** |
| `+` | 3 | 14 | **20** |
| `上页` | 0 | 2 | **9** |
| `下页` | 6 | 6 | **10** |
| `收起` | 3 | 1 | **3** |

* `−` 的 27 次落点散布 **x 326…391（65 px）**，全部命中零丢失，强度每次恰好降一档；
* 3 次 **x = 37** 的按压被正常处理 → **屏幕左边缘是活的**（V3-034 结项）；
* 闸门：主机单测 **504 项 0 失败**、版式检查 OK、触摸回放 133 个瞄准 0 丢失、softfp 编译 + ABI PASS。

细节见 `docs/04-verified.md` 第 7.14–7.16 节、`ISSUES.md`。

---

## 二、硬事实与红线（**不许"优化"掉**）

1. **机型/固件唯一**：ILCE-7C / FW 2.00 / `39119_05.2021111501`。地址硬编码，
   **不要建议用户升 2.03**。
2. **浮点 ABI 必须 softfp**：机身 libc 带 `EF_ARM_ABI_FLOAT_SOFT`
   （`readelf -h` = `0x5000002`）。链接阶段也要重复 `-mcpu/-mfpu`，
   否则 `.ARM.attributes` 会带上 NEON / FP_arch=3。硬浮点工具链的 `libgcc.a`
   链不进 softfp 目标，要用 `$A7C_ROOT/arm-toolchain/libgcc-softfp.a`。
3. **别用 `sscanf`**：会拉进 `__isoc99_sscanf@GLIBC_2.7`，超过机身 libc 2.4 的门禁。
   自己写解析（`parse_dec` / `parse_hex`）。
4. **相机用户态按 ARM Cortex-A5 / VFPv3-D16 / softfp / 无 NEON 构建**，且必须过
   `verify_elf_abi.py`。ABI 门禁失败就停，**不要改期望值强行通过**。
5. **地址/哈希/预期字节对不上就停**，不要改期望值让它"通过"。
6. **不得把机身镜像 / 证书 / eMMC dump 上传到公共仓库**。
7. **不得把 GPL-3.0 代码混编进来**：上游 `dino2048/ZV-E10-Custom-LUT` 的**项目代码**
   是 GPL-3.0；仓库里的 `.bin` 是**数据**，运行时由 `zvc_v3_loader` 独立读入，
   `NOTICE` 已声明归属。滤镜数据里含 Glass Works 的 CC BY 4.0 作品，署名要求见 `NOTICE`。
8. **整仓 PolyForm Noncommercial 1.0.0，禁止商用**。
9. 换 `.so` 或换滤镜包**必须冷启动**（拔电池 10 s 真断电），只拨电源开关不复位 SoC。
10. 开机后约 37 s 才轮到开机脚本换 loader；**冷启动后等 30 s–1 min 再操作**，
    早按 MENU / 猛戳屏幕会把整机冻死（发生过一次）。
11. 触摸面板首次响应要**半按快门**激活；开机后要**轻触屏幕一次**再长按 MENU 2 s。
12. **每次冷启动前确认机身蓝牙是开着的**（开机钩子靠"有进程被 exec"点火，
    `bsa_server` 是最早的一批触发者）。V2 的 A7C-000 根因**不是**蓝牙，
    是钩子路径写死 `/tmp`（v2.2.1 已改 `/etc`）—— 蓝牙这条是预防性要求。
13. 插着 USB 时相机在 service mode，取景被挂起，**看不到颜色变化**（点选是生效的）。
    **看颜色必须拔掉 USB**。
14. `setTerminalEnable`（ProductInfo 0x00f1）在本机永远失败；
    **一律走 FileControl（0xff01）**。
15. 救砖通道**不在本仓库里**：作者的免拆机教程
    [A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。
    本仓库没有独立验证过它，动手前先读完那篇笔记。

---

## 三、色彩校对：数据在哪、链路是什么、已知缺陷在哪

### 3.1 色彩数据落点（每档 2156 B 记录）

包记录（ZVLOOK01 v1，详见 `docs/02-package-format.md`）：

| 偏移 | 字段 | 说明 |
| --- | --- | --- |
| 112 | `matrix` | int16[9]，3×3 色彩矩阵，±4096 |
| 132 | `coef` | int16[8]，前 4 个 −256..255，后 4 个 0..255（**静态色度**） |
| 148 | `gamma96` | u32[96]，10-bit，**必须单调不减** |
| 532 | `grid405` | u32[405]，每格只用低 21 位（3×7 bit） |
| 2152 | `rec_crc32` | IEEE CRC32 over rec[0:2152] |

灌进内核时换成 2048 B 的 `ZvcLookSlotPacket`（**填充位位置不同，必须逐字段搬**，
`tools/v3_package.py` 的 `record_to_packet()` / `packet_to_record()` 干这件事）：

| 内核包 | 内容 | 包记录 |
| --- | --- | --- |
| [0:4] | `slot_idx`（**0 起始**） | — |
| [4:8] | `grid_enabled` | [100] flags bit0 |
| [8:26] | `matrix` | [112:130] |
| [26:42] | `coef` | [132:148] |
| [42:44] | pad = 0 | [130:132] |
| [44:428] | `gamma96` | [148:532] |
| [428:2048] | `grid1620` | [532:2152] |

### 3.2 链路

```
上游 LUT/包（ZVLOOK01 v1/v2）
   └─ tools/v3_package.py from-v2 / from-bundle / from-elf  ──▶  我们的包（2156 B 记录）
        └─ tools/deploy_v3_full.py ──▶  机身 /setting/zvc/look-package.bin
             └─ 开机：zvc_v3_loader 读 active → 校验 → FD_CATALOG(0,count)
                      → FD_LOAD(&packet, 2048) × count（slot_idx 0..count-1，一个都不能少）
                      → FD_CATALOG(digest, 0x100) 提交
             └─ 浮层：FD_APPLY(packed, slot+1) 选档
```

**`FD_APPLY` 的调整字**（`src/look_ui.c` 的 `pack_adjust()`）：

```
bit 0-4   对比    = 9（中性）
bit 5-9   饱和    = 9（中性）
bit 10-14 高光    = 9（中性）
bit 15-19 阴影    = 9（中性）
bit 20-23 褪色    = 0
bit 24-27 强度    = strength10（1..10 ↔ 10%..100%）  ← 只有这一项在动
bit 28-31 必须为 0
```

即：**V3 里色彩只由 LUT 决定，四个调整轴恒为中性**，强度是一个独立的百分比旋钮。
做色彩校对时，除比 LUT 本身，还要把**强度固定在 100%（strength10 = 10）**，
否则看到的是"低强度 + LUT"的混合结果。

### 3.3 已知会影响颜色的事实（逐条都要在结论里体现）

1. **动态色度丢失（V3-031，移植的唯一无法消除的损失）**
   上游 v0.3.x 的 `coef24[8:24]` 是两组**动态修正**（随白平衡/光照/参数变化），
   v1 内核没有槽位，转换时**一律丢弃**。丢弃幅度（各包内 max |Δ|）：
   `sony-complete-10` 123（FL2）、`default-18-film` 123（FL2）/77（FL）、
   `fuji-complete-12`/`kodak-film-14`/`leica-looks-12`/`ricoh-gr3-6` 69、
   黑白档 0。
   **后果**：换白平衡、换光源、调参数时，色彩响应**不会**像上游 v0.3.x 那样跟随，
   个别档在不同白平衡下的偏差会比上游明显。**校对时必须固定白平衡与光源**，
   否则会把这个损失误判成"转换误差"。

2. **上游自己重训过几档（不是转换误差）**
   内置档 IN / NT / SH / FL2 / FL3 在上游 v0.3.x 被重新拟合（矩阵与 Gamma 都变了），
   换用 v0.3.2 包后这几档的画面与旧包**本来就不同**。
   已被上游自己的数据逐字节背书的两条分支：
   * 保留分支：FL / PT / ST 转换后与真机验证过的 `packages/default-18.bin` 完全一致；
   * 重训分支：富士包转换后与上游 v0.2.2 `fuji-rfcex-12-v022.bin` 的
     coef8 / matrix / gamma96 / grid **12/12 逐字节相同**。

3. **文件级 CRC32 是"布局封条"，不是内容身份**
   同一头（magic/版本/档数/记录长度）的包，**文件 CRC 必然相同**
   （12 档一律 `0xf53dfec8`，18 档一律 `0x5c6715ff`，与曲线无关）。
   目录身份用**内容指纹**：
   `CRC32( 文件头 20 B || 每条记录载荷 2152 B )`，主机与机身同一份源码
   `src/pkg_digest.h`。**别拿文件 CRC 当包身份**，也别拿它判断"包有没有换"。

4. **每档强度是记忆的，而且上一轮复测把它调下去了**
   `/setting/zvc/look-strength.txt` 按槽记忆；V3.6 复测时用户把某档按到 10%。
   **开始校对前先把每档强度归位 100%**（在浮层里按 `+`，或改那个文件后冷启动），
   否则同一档两次拍出来的颜色会不同。

5. **机身 JPEG 自己的色彩处理**
   相机自身的 Picture Profile / 白平衡 / 降噪 / 高光色调会叠加在 LUT 之上。
   做观感比对必须**锁死**拍摄设置（同一 Picture Profile、同一白平衡、同一曝光、
   同一镜头与光圈、同一 ISO），并优先用 **RAW** 而非 JPEG 取数据。

### 3.4 两条可选路径（建议先定这个）

| 路径 | 做什么 | 需要什么 | 可离线？ |
| --- | --- | --- | --- |
| **A 数值层校对** | 逐档比对 `matrix` / `coef` / `gamma96` / `grid405`：我们的包 vs 上游对应包 vs V2 真机验证过的包 | 上游发布件（`tools/fetch_upstream_looks.py` 按 tag 下载 + SHA-256 校验）、`tools/v3_package.py` | ✅ 全离线 |
| **B 观感层校对** | 同场景逐档实拍，与参考渲染/基准样张比颜色 | 相机（拔 USB 拍）、同场景基准、参考渲染 | ❌ 需真机 |

**已有的基线**：
* `docs/images/demo-family.jpg` —— 18 档全家福，**同一机位、同一场景、拔掉 USB 后逐档实拍**（V2 时期用同一套曲线拍的，V3 只搬了曲线没改数据）；
* `docs/images/demo-cat-nc.jpg` —— 用 NC 滤镜拍的猫。

**V2 原始曲线**（只读参考）：`D:/A7C项目开发/a7c-look-picker/vendor/zvc_all_sel1.default-18.elf`，
可用 `tools/v3_package.py from-elf` 重新提包做交叉比对。

### 3.5 仓库里七套包（校对时的对象）

| 包 | 档数 | 内容指纹 | 说明 |
| --- | --- | --- | --- |
| `packages/default-18.bin` | 18 | `0xcf68f2d0` | 从 V2 真机验证过的 ELF 提取，与 V2 逐字节相同 |
| `packages/upstream/default-18-film.bin` | 18 | `0xc58dd4af` | **默认激活**：索尼 FL/PT + 富士 6 + 理光 2 + 徕卡 1 + 柯达 3 + 800T |
| `packages/upstream/fuji-complete-12.bin` | 12 | `0x64c61c47` | 富士全套 |
| `packages/upstream/kodak-film-14.bin` | 14 | `0x6f29518d` | 柯达全套 |
| `packages/upstream/leica-looks-12.bin` | 12 | `0x45a168b9` | 徕卡全套 |
| `packages/upstream/sony-complete-10.bin` | 10 | `0x588a57c6` | 索尼全套 |
| `packages/upstream/ricoh-gr3-6.bin` | 6 | `0x2f9c4385` | 理光 GR III 全套（单页，不画翻页区） |

装载器日志 `/setting/zvc/load.log` 每开机追加一行：
`v3 pkg=... count=12 digest=64c61c47 fcrc=f53dfec8 rc=0`
—— `digest` 是内容指纹，`fcrc` 是布局封条，**两个别搞混**。

---

## 四、命令清单

### 4.1 环境变量（每次开新终端都要设）

```
$env:A6400_REPO="C:/Users/z/Documents/ChatGPT/A7C刷机/source-archive/A6400-Extra-Menu-main"
$env:A7C_ROOT="C:/Users/z/Documents/ChatGPT/A7C刷机"
$env:A7C_TOOLKIT_HOST="$env:USERPROFILE/a7c-work/zv-e10-toolkit-main/linux/host"
```

### 4.2 构建 + 闸门

```
# 编译全部产物（softfp）
& "C:/Users/z/Documents/ChatGPT/A7C刷机/python-runtime/python.exe" "D:/A7C项目开发/a7c-look-v3/src/build_v3.py"

# ABI 门禁
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-emulator-lab/tools/verify_elf_abi.py" --mode shared "D:/A7C项目开发/a7c-look-v3/dist/a7c-look-v3.so"

# 主机单测（504 项）
wsl -d A7C-Ubuntu-24.04 -- bash /mnt/d/Minimax/_scratch/run_tests.sh

# 版式几何 / 触摸回放 / 底部取证自检 / 离线 mock
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/check_layout.py"
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/replay_touch.py"
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/check_bottom_buttons.py" --selftest
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/render_ui_mock.py"
```

### 4.3 包工具（校对主力）

```
# 看包结构 + CRC + 内容指纹
python tools/v3_package.py inspect packages/default-18.bin
# 看装载器会写出什么清单（首行含指纹）
python tools/v3_package.py manifest packages/default-18.bin
# 上游 v2（24 项色度）→ 本机 v1（8 项）
python tools/v3_package.py from-v2 <上游 v2 .bin> packages/upstream/<名字>.bin
# 取上游发布件（按 tag 下载 + 校验 SHA-256）
python tools/fetch_upstream_looks.py
```

### 4.4 装机 / 取证（**一根线只够一个会话，机身每次会话结束就退出 USB**）

```
# 装机：一次会话完成取证 → 备份 → 写入 → 逐个 md5 回读 → chmod → ls -l
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/deploy_v3_full.py" --package packages/upstream/default-18-film.bin

# 只读核对机身现状
python tools/verify_body.py

# 拉触摸日志 + 出结论（一次会话）
& "D:/A7C项目开发/a7c-emulator-lab/.venv/Scripts/python.exe" "D:/A7C项目开发/a7c-look-v3/tools/check_bottom_buttons.py" --body
```

**装机后机身自检**：`/setting/zvc/a7c-look-v3.so` 的 md5 必须是
`30ed23533224204fab754bad499c327e`；权限 755（可执行件）/ 644（数据件）。

### 4.5 git（**两处硬规矩**）

* **提交消息必须走文件**：`git commit -F <文件>`（PowerShell 里中文 + 引号会被拆坏）；
* **推送必须带代理**：`-c http.proxy=http://127.0.0.1:7897`（本机代理）；
* 本机**没有** `gh` CLI，**没有** git credential helper —— GitHub 网页上的操作只能手动点。

```
git -C "D:/A7C项目开发/a7c-look-v3" add -A
git -C "D:/A7C项目开发/a7c-look-v3" -c user.name=Harrison -c user.email=harrisonzhenghanyu-web@users.noreply.github.com commit -F "<消息文件>"
git -C "D:/A7C项目开发/a7c-look-v3" -c http.proxy=http://127.0.0.1:7897 push origin main
git -C "D:/A7C项目开发/a7c-look-v3" -c http.proxy=http://127.0.0.1:7897 push origin main:refs/heads/v3.0
```

---

## 五、坑（都踩过了）

* **PowerShell 5.1**：没有 `&&` / `||`；用 `$env:VAR`、`Get-ChildItem`、`Select-String`；
  单引号字面量 + 正则。
* **复杂 python / shell 一律写脚本文件再执行**：`python -c "..."` 里带中文、引号、循环
  会被 PowerShell 拆坏。**脚本文件里的 Windows 路径用正斜杠**（`D:/A7C项目开发/...`），
  反斜杠加 `\u` 转义会被 `unicode_escape` 误解码。
* **PowerShell `Get-Content` 读 UTF-8 中文会乱码** → 用 Python 读中文文档。
* **`tools.read` 返回可能被截断**（一次 30231 字符 / 805 行）→ 改文档前用
  Python 复核磁盘真实字节。
* **行尾**：`src/look_ui.c` 是 **CRLF**，其余源文件与文档是 **LF** —— 别顺手改坏。
* **删除文件**必须走 `C:/Users/z/.minimax/bin/mavis-trash-e0dc61530d9c.cmd`，
  不要直接 `rm`。
* **`Set-Location` 之后写/删文件会被本地硬安全策略拦截** → 一律用 `git -C`。
* **USB 会话**：相机每次 service 会话结束就退出 USB，**一次插线只够一个会话**；
  所以取证、装机、判定必须在**同一次会话**里做完（工具已经这么设计了）。
* **产物版本只能按 md5 认**：`a7c-look-v3.so` 三版都是 13532 B，内容不同。

---

## 六、待办清单

| # | 事项 | 状态 |
| --- | --- | --- |
| 1 | **色彩校对**（本窗口的目标） | 待开工，见第三节 |
| 2 | 拖拽路径的真机证据 | 缺口：V3.6 复测里滑条一次都没被碰（TRACK 命中 0），`look_v3_drag()` 的越界修复目前**只有单测覆盖**。让用户按住滑条横拖两下，再插一次线跑 `check_bottom_buttons.py --body` |
| 3 | 机身内的包选择器（不连电脑换包） | 未开始（内核目录提交后即被封，需 hot-bank 分支） |
| 4 | SD 卡导入 | 未开始（协议已就位，需核验 `libInfraFsys.so` 桥接 ABI） |
| 5 | 转盘 / 方向键导航 | 未做（键码没取） |

---

## 七、验收判据的既有约定（沿用，不要另起炉灶）

* **取证判据用"尖锐分歧"**（控件 → 控件），阈值 `SHARP_LIMIT = 2`；
  总分歧比例不可用 —— 面板刚开时第一次按压会被整个吞掉，那是噪音。
* **几何改动必须过"手指误差包络"**：同一个键的落点散布可达 65 px（实测），
  屏幕底部还会偏高 9–26 px；每个控件的命中区要按这个包络设计。
  `tools/replay_touch.py` 会逐个瞄准点核对。
* **行距 44 px 是硬约束**（119 次真机行按压落点相对行内偏移 0..42 px）。
* **机身只有一个字体 id / 一种颜色**，层次只能靠**底色 + 竖条 + 位置**做，
  所有标签一律**左对齐**。
* 几何唯一真相是 `src/look_menu.h`；版式检查 `tools/check_layout.py` 会拦住
  重叠、越界、越出可触摸区（`TOUCH_MAX_Y = 441`，机身在 y 441 以下**不报触摸**）。

---

## 八、文件地图

```
D:/A7C项目开发/
├─ a7c-look-v3/          ← 主仓库（改这个）
│   ├─ src/look_menu.h       几何唯一真相 + 状态机接口
│   ├─ src/look_menu.c       交互状态机（纯逻辑，主机可单测）
│   ├─ src/look_ui.c         浮层绘制（面板 + 工具条）
│   ├─ src/v3_loader.c       机内运行时装载器（外部包 → 内核目录）
│   ├─ src/manifest_parse.h  清单解析（主机与机身同一份源码）
│   ├─ src/pkg_digest.h      包内容指纹（主机与机身同一份源码）
│   ├─ src/short_names.h     通俗简称表
│   ├─ src/build_v3.py       构建全部产物
│   ├─ tools/v3_package.py   包工具（inspect/manifest/from-v2/from-elf/from-bundle）
│   ├─ tools/fetch_upstream_looks.py  取上游发布件（校验 SHA-256）
│   ├─ tools/deploy_v3_full.py         一次 service 会话写完 + 权限修复 + 回读
│   ├─ tools/check_layout.py           版式几何自检
│   ├─ tools/replay_touch.py           触摸日志回放 + 手指误差包络
│   ├─ tools/check_bottom_buttons.py   底部三键取证（PASS/FAIL/INCONCLUSIVE）
│   ├─ tools/render_ui_mock.py         离线渲染界面图
│   ├─ tools/verify_body.py            只读核对机身现状
│   ├─ packages/default-18.bin + packages/upstream/*.bin   七套包
│   ├─ vendor/zvc_fl4.ko    V2 实机验证过的 v1 内核（14252 B）
│   ├─ boot/                开机链 + 钩子三件套
│   ├─ docs/01-architecture.md  三层结构与数据流
│   ├─ docs/02-package-format.md 包格式与色彩数据落点
│   ├─ docs/03-ui-spec.md       UI 规格（几何、命中规则、颜色）
│   ├─ docs/04-verified.md     验证记录（离线 / 模拟器 / 真机）
│   ├─ docs/05-upstream-looks.md 上游移植、转换规则、已知损失
│   └─ docs/images/            界面图 + 18 档全家福样张
├─ a7c-look-picker/      ← V2，**只读参考**（vendor/zvc_all_sel1.default-18.elf）
└─ a7c-emulator-lab/     ← ABI 工具、QEMU
```

---

## 九、新窗口开场白（直接复制这一段过去）

```
接手 α7C LOOK Picker 的**色彩校对**工作。

先读交接件：D:/A7C项目开发/a7c-look-v3/docs/06-color-proofing-handover.md
（自包含，含现状、硬事实、色彩链路、命令清单、坑）。
再读仓库里的：docs/02-package-format.md、docs/05-upstream-looks.md、
docs/04-verified.md（第 7.14–7.16 节）、ISSUES.md。

仓库：D:/A7C项目开发/a7c-look-v3，默认分支 v3.0（= main），当前提交 910c7fc。
V3.6 已装机并真机验证通过（机身 md5 30ed23533224204fab754bad499c327e）。

开工前请先跟我确认三件事：
1. 走**数值层校对**（A，全离线，比对包内色彩字段与上游/旧包）还是
   **观感层校对**（B，需真机逐档实拍），还是两条都走；
2. 校对对象是当前激活的 default-18-film（18 档），还是七套包里的其它几套；
3. 观感比对的拍摄条件怎么锁（Picture Profile / 白平衡 / ISO / 曝光），以及
   机身每档强度是否要先归位 100%（上一轮复测把某档按到了 10%）。

约束照交接件第二节的红线执行，不要改 ABI 期望值、不要混编 GPL 代码、
不要把机身镜像/证书传到公共仓库。
```
