# α7C LOOK Picker — V3.6

给 Sony **ILCE-7C（α7C，固件 2.00 / `39119_05.2021111501`）** 做的机内 LOOK（电影滤镜）选择器。

**长按 MENU 2 秒**唤出浮层，点一行即时换 look，可以调强度，开机自启。不碰机身固件。

![状态：实机跑通](https://img.shields.io/badge/%E5%AE%9E%E6%9C%BA-%E8%B7%91%E9%80%9A-brightgreen)
![版本：3.6](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-3.6-blue)
![机型：ILCE-7C](https://img.shields.io/badge/%E6%9C%BA%E5%9E%8B-ILCE--7C-lightgrey)
![固件：2.00](https://img.shields.io/badge/%E5%9B%BA%E4%BB%B6-2.00-lightgrey)
![许可：非商用](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF-PolyForm%20Noncommercial-orange)

> **装之前先看 [INSTALL.md](INSTALL.md)**，尤其第 0 节：
> **装完每次冷启动前，请确认相机蓝牙是开着的**（原因见那里）。

![浮层：左侧面板 + 屏幕下方的强度工具条](docs/images/ui-v3.6-panel.png)

*上面是**离线渲染的界面示意图**（几何与配色直接从 `src/look_menu.h` /
`src/look_ui.c` 解析出来，不是手画的），不是真机截图——机身上所有标签同一字号、
同一字色，层次靠底色、外框和位置做。*

*这一版（V3.6）**已经在真机上跑通**：触摸日志（91 次按压）里 `−` 命中 **27 次**、
落点散布 65 px 而**零丢失**，强度每次恰好降一档；`上页 / 下页 / 收起` 也都命中。
完整记录见 [`docs/04-verified.md`](docs/04-verified.md) 第 7.16 节。*

---

## V3.6 做了什么

### 1. 滤镜外置：换滤镜不用重编译

V2 的 18 档曲线烤在一个生成好的 `zvc_all_sel1.elf` 里。换一个 look = 重新生成
ELF + 传到机身 + 冷启动，档名还是**编译进 `.so`** 的。

V3 把曲线从程序里拆出来：

```
主机                              机身（/setting/zvc）
────────────────────────       ─────────────────────────────────────────
packages/default-18.bin  ──▶   look-package.bin   ← 外部滤镜包（ZVLOOK01）
                                active              ← 一行：装载器该读哪个包
                                zvc_v3_loader       ← 机内运行时装载器（新增）
                                look-manifest.txt   ← 装载器写给浮层的清单
```

`zvc_v3_loader` 是这次新增的关键件：开机时读 `active` 指向的包，校验
（magic / 版本 / 数量 / 每条 CRC32 / 数值范围），再用**和 V2 那个 ELF 完全相同的
内核协议**把槽位推进内核模块，最后写一份清单给浮层。浮层从此不再硬编码任何档名。

换滤镜的代价因此变成：**换掉一个 `.bin`（或把 `active` 指到另一个）+ 冷启动**。
仓库里**带了七套包**（18 档默认包 + 上游 6 套），装机时全部传到机身的
`/setting/zvc/packs/`，以后换包不用再连电脑传文件。

### 2. UI 重做：左侧面板 + 屏幕下方的强度工具条

V2 的浮层是左边一条 152 px 竖条，列表画满 7 行，**所有超出真实档数的行都写着
"关闭 Look"**——这就是"三个关闭 LOOK"的来源。

**V3.6 的浮层**（本轮改造）：

* 面板在**左侧 228 px**（x 0–228），取景占右边 412 px
* 所有文字一律**左对齐**：计数跟在标题后面（x 108），不贴在面板右边；
  开关、强度读数、三键的文字都从各自框的左边起（`LABEL_PAD` 8 px）
* 信息结构照抄机身原生「滤镜效果」页：标题行带**位置计数**（`18/18`）→
  标题下是 **`LOOK 开` / `LOOK 关` 两段开关** → **编号列表**（`1 标准`）→
  底部**三键**（`上页` / `下页` / `收起`）
* **每个控件都带 1 px 外框**（机身原生 `GEN_Panel::setEdgeSize` +
  `setEdgeColorDirect`）：框就是命中目标的边界，一眼看出按钮到哪为止，
  不容易误触——这是上游 look picker 每个按钮都有的画法
* 档位行 40 px、步距 44 px（手指实测的硬约束），每页 **6 行**
  （18 档正好 3 页）
* 底部三键改成**通栏、上下叠放**：`上页` y 376–402、`下页` y 404–430，
  都是 x 4–156 的整行，`收起` 在右下角纵跨两行。手指偏右十几到三十 px
  仍然落在同一根条上——按哪一根由**行**决定，不由列决定
* **强度控件浮在取景区下方**（工具条 x 342–590，y 368–430）：
  `−` 在 **x 350–396**（屏幕中部，V3.2 命中 15 次的位置）、10 段滑条
  x 420–520、`+` 在 x 534–580。面板里只留一条 `强度 N%` **读数**
* **`−` / `+` 的命中区比盒子宽一倍**（`−` 的命中区是 x 326–420，
  盒子只有 x 350–396）：真机实测同一个键的落点能散布 **65 px**，
  命中区窄一点就整片漏掉
* 行与行之间那 4 px 的缝**也算命中带**：带框以后那条缝在画面上看得见，
  按上去没反应才是最糟的误触

<img src="docs/images/ui-v3.6-layout.png" alt="V3.6 版式示意：左侧面板、每个控件带框、屏幕下方的强度工具条" width="480">

<img src="docs/images/ui-v3.6-strength.png" alt="V3.6：强度 50% 时的浮层（工具条上的滑条点亮一半）" width="480">

### 3. 强度：10% – 100%，按档记忆

内核调整字的 bit 24–27 就是 `strength10`（1..10 ↔ 10%..100%），V2 一直把它固定在
10（=100%）。V3 让它可调：

* 拖动分段条，或点 `-` / `+` 逐档加减
* **按档记忆**：每个 look 各存一个强度，切回来还是原来的值
* 抬手时写 `/setting/zvc/look-strength.txt`（不逐帧写闪存）

### 4. 通俗简称

列表里显示的是片名的通俗简称（`src/short_names.h`，**按档 id 查**而不是槽位，
所以同一套 look 出现在别的包里也是同一个简称）：富士 Pro（标准）/ 富士 CC /
富士 NC / 富士 RA / 富士 NN / 富士 AC（黑白）/ GR 正片 / GR 负片 / 徕卡 M9 /
柯达 Portra400 / 柯达 Gold200 / 柯达 2383 / 800T……包里仍保留正式片名。

---

## 安装

👉 **完整指引看 [INSTALL.md](INSTALL.md)**（含前置条件、哈希校验、换包、卸载、
故障对照）。

👉 **想让 AI 替你装？** 把 [INSTALL-WITH-AI.md](INSTALL-WITH-AI.md) 里那段提示词
整块复制给能跑命令的 AI。

### ⚠️ 蓝牙必须开

**装完以后，每次冷启动之前，先确认机身蓝牙是开着的**
（`MENU` → `网络` → `蓝牙功能` → 开）。

开机钩子是一个 `ld.so` 预加载件：它的构造函数要等到**有进程被 exec** 才会跑，
然后去执行 `/etc/autoexec.sh` 拉起开机脚本。α7C 开机早期会 exec 的进程里，
**蓝牙守护进程 `bsa_server` 是最早的一批**。蓝牙关着 → 这个触发点没了 →
钩子可能整轮开机都等不到 → **开机不自启**（症状：文件都装了，冷启动后长按 MENU
没反应；插一次 USB 反而会"撞"出来）。

> 说清楚：A7C-000（干净机身不自启）的真正根因**不是蓝牙**——社区实测记录里
> `pidof bsa_server=694`，蓝牙当时开着；根因是钩子路径写死 `/tmp`，v2.2.1 已改成
> `/etc`。蓝牙这条是**预防性要求**，保证开机早期一定有可挂的进程。

### 三分钟速览

```powershell
git clone -b v3.0 https://github.com/harrisonzhenghanyu-web/a7c-look-picker.git
cd a7c-look-picker

$env:A7C_TOOLKIT_HOST="$env:USERPROFILE\a7c-work\zv-e10-toolkit-main\linux\host"
pip install pyusb

# ① 开机钩子三件套（干净机身必须先装）
python tools\install_hook_fileonly.py
python tools\check_hook.py

# ② V3 本体（拔插一次 USB 再做）
python tools\deploy_v3_full.py --package packages\upstream\default-18-film.bin

# ③ 冷启动：拔 USB → 拔电池 10 s → 装回开机 → 确认蓝牙开着 → 等 30–60 s
#    → 半按快门 → 轻触屏幕 → 长按 MENU 2 s
```

---

## 现在的状态

| 项目 | 状态 |
| --- | --- |
| 外部包 → 内核目录的装载链路 | ✅ **真机验证**（`load.log`：`count=18 digest=c58dd4af rc=0`） |
| 浮层 UI（V3.0 左侧玻璃栏 / 翻页 / 收起 / LOOK 开关） | ✅ **真机验证**（触摸日志 + 用户复测确认） |
| 浮层 UI（V3.3–V3.6 左侧面板 / 带框控件 / 左对齐 / 分段开关 / 通栏翻页条 / 屏幕下方强度工具条） | ✅ **真机验证**（触摸日志 91 次按压：`−` 命中 27 次、`上页` 9 次、`下页` 10 次、`收起` 3 次，见 `docs/04-verified.md` §7.14–7.16） |
| 18 档滤镜换色 | ✅ **真机验证**（拔 USB 看取景，颜色变化可见） |
| 强度按比例混合（10% ↔ 100%） | ✅ **真机验证**（两档画面明显不同） |
| 通俗简称显示 | ✅ **真机验证** |
| 开机自启（钩子三件套） | ✅ 装机 + 冷启动复测通过（v2.2.1 起的 `/etc` 版钩子） |
| 换滤镜包 | ✅ 七套包已在机身，改 `active` + 冷启动即可（**仍需连电脑**，见 INSTALL.md §7） |
| 主机侧单测 | ✅ **504 项 0 失败**（菜单 256 / 包指纹 10 / 清单 106 / 简称 132） |
| 版式几何自检 | ✅ `tools/check_layout.py` 通过 |
| ABI 门禁 | ✅ 浮层 / 装载器 / 注入器全部 PASS（softfp，无 NEON） |
| SD 卡导入 | ⏮ 未开始（协议已就位，见 `docs/02-package-format.md`） |
| 机身内包选择器（不连电脑换包） | ⏮ 未开始 |
| 转盘 / 方向键导航 | ❌ 未做（键码未取） |
| 救砖通道 | ✅ **有了**：作者的免拆机教程 [A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。本仓库不自带恢复流程，动手前先读完全文 |

---

## 效果样张

**18 档全家福**——同一机位、同一场景、拔掉 USB 后逐档实拍：

<img src="docs/images/demo-family.jpg" alt="18 档 look 在同一场景下的对照全家福" width="100%">

**用 NC（Classic Neg.）滤镜拍的猫**——猫毛最容易看出 LUT 的肤色 / 饱和差异：

<img src="docs/images/demo-cat-nc.jpg" alt="用 NC 滤镜拍的猫猫" width="520">

> 样张是 V2 时期用同一套曲线拍的（V3 的滤镜数据没有变），V3 只是把曲线搬到了
> 外部包里。

---

## 文档

| 文件 | 内容 |
| --- | --- |
| [INSTALL.md](INSTALL.md) | **安装指引**（含蓝牙必开、哈希校验、换包、卸载、故障对照） |
| [INSTALL-WITH-AI.md](INSTALL-WITH-AI.md) | 让 AI 替你装的提示词 |
| [AI-BRIEF.md](AI-BRIEF.md) | 给接手开发者 / AI 的硬事实与命令 |
| [CHANGELOG.md](CHANGELOG.md) | V3 线发布内容与迭代记录（V3.0 / V3.3–V3.6） |
| [VERSIONS.md](VERSIONS.md) | 分支 ↔ 版本 ↔ 内容对照 |
| [ISSUES.md](ISSUES.md) | 已知问题与限制 |
| [docs/01-architecture.md](docs/01-architecture.md) | 三层结构与数据流 |
| [docs/02-package-format.md](docs/02-package-format.md) | ZVLOOK01 包格式 |
| [docs/03-ui-spec.md](docs/03-ui-spec.md) | UI 规格（几何、命中规则、颜色） |
| [docs/04-verified.md](docs/04-verified.md) | **验证记录**（离线 / 模拟器 / 真机三段） |
| [docs/05-upstream-looks.md](docs/05-upstream-looks.md) | 上游滤镜包移植与转换规则 |
| [docs/06-color-proofing-handover.md](docs/06-color-proofing-handover.md) | **色彩校对交接件**（色彩数据落点、内核链路、已知损失、命令清单与坑） |
| [NOTICE](NOTICE) | 授权与上游归属 |

**V2 的代码与文档在 `v2.0` 分支**。本仓库默认分支已指向 `v3.0`，
`main` 与 `v3.0` 内容相同（都是 V3.6）。V3 不保留 V2 的浮层代码线。

---

## 目录

```
src/         look_menu.h/.c     交互状态机（纯逻辑，主机可单测）
             look_ui.c          浮层绘制（左侧面板、编号档位、带框控件、屏幕下方强度工具条）
             manifest_parse.h   清单解析（主机与机身同一份源码）
             short_names.h      通俗简称表
             pkg_digest.h       包内容指纹
             v3_loader.c        机内运行时装载器（外部包 → 内核目录）
             build_v3.py        构建全部产物
tools/       deploy_v3_full.py  一次 service 会话写完 + 权限修复 + 回读校验
             install_hook_fileonly.py  开机钩子三件套
             check_hook.py      钩子只读体检
             verify_body.py     只读核对机身现状
             v3_package.py      ZVLOOK01 包工具（检查 / 提取 / 打包 / 转换）
             check_layout.py    版式几何自检
tests/       test_look_menu.c / test_pkg_digest.c / test_manifest_parse.c /
             test_short_names.c   共 504 项主机单测
packages/    default-18.bin     从 V2 实机验证数据提取的 18 档包
             upstream/          上游 ZV-E10-Custom-LUT 的 6 套包（转换而来）
vendor/      zvc_fl4.ko         V2 实机验证过的内核（v1，14252 B）
             a7c-look-guard.elf 注入器
boot/        zvc-boot-v3.sh     开机链：装内核 → 装包 → 换 loader
             hook/              开机钩子三件套
             autoexec.sh        钩子 exec 的入口
dist/        已构建产物（可直接装机，不必自己编译）
docs/        架构 / 包格式 / UI 规格 / 验证记录 / 上游移植
```

---

## 构建（想自己改）

需要 ARM 工具链（`arm-none-linux-gnueabihf`）、α7C 固件里的 libc 2.11.2，以及
[A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu) 的 `camera/` 目录。

**浮点 ABI 必须是 softfp**：机身自带的 `libc-2.11.2.so` 带 `EF_ARM_ABI_FLOAT_SOFT`
（`readelf -h` → `Flags: 0x5000002`），所以相机侧代码按 `-mfloat-abi=softfp` 编。
硬浮点工具链自带的 `libgcc.a` 是按 VFP 传参编的，链不进 softfp 目标，要换成软浮点
那一份：

```bash
cp /usr/lib/gcc-cross/arm-linux-gnueabi/13/libgcc.a "$A7C_ROOT/arm-toolchain/libgcc-softfp.a"
```

（也可以用环境变量 `A7C_SOFTFP_LIBGCC` 指到别的路径。）

```bash
export A6400_REPO=/path/to/A6400-Extra-Menu
export A7C_ROOT=/path/to/A7C刷机        # 里面有 arm-toolchain/ 和 a7c-live-libs/
python src/build_v3.py
```

产物（`build/` 与 `dist/`）：

| 文件 | 字节 | 说明 |
| --- | --- | --- |
| `a7c-look-v3.so` | 13532 | 浮层（softfp，GLIBC 需求 ≤ 2.4） |
| `payload.bin` | 416 | RAM loader 桩，`dlopen("/tmp_bt/a7c-look-v3.so")` |
| `a7c-look-guard.elf` | 17464 | 注入器（上游源码按 softfp 重编） |
| `zvc_v3_loader.elf` | 5536 | **新增**：机内运行时装载器（无 libc、无解释器，softfp） |
| `req-{check,install,remove}.req` | 448 | guard 请求 |

## 自检

```bash
python tools/v3_package.py inspect packages/default-18.bin   # 包结构 + CRC
python tools/v3_package.py manifest packages/default-18.bin   # 装载器会写的清单
python tools/check_layout.py                                  # 版式几何不重叠
gcc -std=c11 -Wall -Wextra -Werror -o /tmp/t tests/test_look_menu.c src/look_menu.c && /tmp/t
gcc -std=c11 -Wall -Wextra -Werror -o /tmp/d tests/test_pkg_digest.c && /tmp/d packages/default-18.bin
```

---

## 风险，请先读完这一段

* **救砖通道不在本仓库里，但已经有了。** 作者的免拆机教程：
  [A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。
  本仓库没有独立验证过它，动手之前请先读完那篇笔记。
* **只在 ILCE-7C / FW 2.00 / `39119_05.2021111501` 上验证过。** 地址硬编码，
  换固件必死。**不要升 2.03。**
* 换 `.so` 或换滤镜包**必须冷启动**（拔电池 10 秒真断电），只拨电源开关不复位 SoC。
* 开机后约 37 秒才轮到开机脚本换 loader；**冷启动后等 30 秒 – 1 分钟再操作**，
  早按 MENU / 猛戳屏幕有把整机冻死的风险（发生过一次）。
* 触摸面板首次响应要**半按快门**激活；浮层只在 loader 的 `dlopen` 上挂载，
  所以开机后要**轻触屏幕一次**再长按 MENU。
* 插着 USB 时相机在 service mode，取景被挂起，**看不到颜色变化**（点选是生效的）。

能接受这些，再往下看。

---

## 许可

整仓 **PolyForm Noncommercial 1.0.0，禁止商用**（见 [LICENSE](LICENSE) 与
[NOTICE](NOTICE)）。上游归属：PCIEARIA/A6400-Extra-Menu（注入器机制）、
dino2048/ZV-E10-Custom-LUT（内核协议与滤镜数据，MIT）、
ivica00/sony-a6400-research。滤镜数据里含 Glass Works 的 CC BY 4.0 作品，
署名要求见 NOTICE。

Sony、α7C、ILCE-7C 是 Sony Corporation 的商标。本项目与 Sony 无关，
未获其授权或认可。修改相机存储内容可能导致设备无法使用且无官方恢复途径。
