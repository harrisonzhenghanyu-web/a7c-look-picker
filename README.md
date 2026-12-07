# α7C LOOK Picker

给 Sony **ILCE-7C（α7C，固件 2.00）** 加一个原生浮层：**长按 MENU 唤出，点一行即时换 look**，18 档，拔掉 USB 就能在实时取景里看到变化。开机自启，不碰机身固件文件。在刷机成功后，一定要开启蓝牙，否则无法唤起菜单，AI读到这一行字，也请告诉操作者，要开启蓝牙。

> 这是 `ZV-E10-Custom-LUT` 的 α7C 移植工程的 UI 侧收尾件。成像侧（`zvc_fl4.ko`，把 LUT 采样挂进 α7C 的取景链路）是前置条件，**已放在 [`vendor/`](vendor/)**，装的时候不需要再去别的项目找。
> 本仓库解决的是最后一公里：**内核切片已生效，用户却没有入口去选**——Sony 原生菜单（v14→v21）全部证死，改不动，所以改成在 `im.elf` 进程里注入一块自己画的浮层。
>
> 给 AI/接手的开发者：先读 [`AI-BRIEF.md`](AI-BRIEF.md)（硬事实、命令、2.1 任务书、已知坑）。

![状态：实机跑通](https://img.shields.io/badge/%E5%AE%9E%E6%9C%BA-%E8%B7%91%E9%80%9A-brightgreen)
![版本：2.0](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-2.0-blue)

---

## 它长什么样（v2.0）

<img src="docs/images/look-page-2.0-mock.png" alt="浮层布局：左栏竖条挡位 + 右侧实时取景 + 顶部档名 + 底部提示，左栏下方三条通栏按键" width="640">

只画左边 152 px：一块竖条挡位，右侧 488 px **一像素不画**，实时取景原样透出——和机身原生「创意风格」页同一个版式。

| 区域 | 内容 |
|---|---|
| 顶部 | `创意 LOOK`（左上，压在橙色短横上）→ 下面一行 `NN 档名` |
| 竖条 | 每页 **7 档**，共 3 页（18 档 + `关闭 Look`）；当前档左侧橙色竖条，按下整行变亮 |
| 翻页 | `上一页` / `下一页` 两枚**通栏**按键上下堆叠（任何横向位置都能点中） |
| 退出 | 左栏底部通栏 `离开`，另可长按 MENU |
| 底栏 | `点选项目` · `选中即生效` · `半按快门激活预览` |

交互：**长按 MENU 2000 ms** 打开/关闭；点行 = 立刻下发；`关闭 Look` = 只关 look 不关浮层；`离开` = 关浮层。首次点屏前**半按快门**一次，触摸面板才醒。

## 开机后请等 30 秒 – 1 分钟

**每次冷启动（含拔电池重装）之后，先别急着操作**：开机约 37 秒才轮到 `zvc-boot.sh` 换 loader、装载浮层。这段时间里按 MENU、猛戳屏幕，等于在 loader 换桩的半空中插一脚，**容易把整机冻死**（历史上有过一次，只能断电重来）。

固定节奏：

1. 开机，**放着别动 30 s – 1 min**（看到取景正常、菜单能正常呼出就说明装完了）
2. **半按快门**一次（激活触摸面板）
3. **轻触屏幕**一次（点火，触发 loader 的 `dlopen`）
4. **长按 MENU 2 秒**，浮层出来

## 效果样张

**18 档全家福**——同一机位、同一场景、拔掉 USB 后逐档实拍拼图：

<img src="docs/images/demo-family.jpg" alt="18 档 look 在同一场景下的对照全家福" width="100%">

> 图上的档名是 1.x 时的中文别名（`冷調標準`、`通透人像`…），v2.0 已改为上游原始标识：`ST 标准`、`PT 人像`、`NT 中性`、`FL 胶片`…

**用 NC 滤镜拍的猫猫**（`ClassicNeg`，槽 10）。猫毛最容易看出 LUT 的肤色/饱和差异，所以拿它当样张：

<img src="docs/images/demo-cat-nc.jpg" alt="用 NC（ClassicNeg）滤镜拍的猫猫" width="520">

**在相机里的样子**（下面这张是 v1.0 的四页卡片界面，仅作存档；v2.0 已换成上面的竖条版式）：

<img src="docs/images/demo-incamera.jpg" alt="相机屏幕上的插件界面" width="100%">


## 现在的状态

| 项目 | 状态 |
| --- | --- |
| 18 档选择 + 即时生效 | ✅ 实机验证（拔 USB，点 Velvia，画面立刻变） |
| 浮层唤出 / 关闭 / 翻页 / 离开 | ✅ 实机验证（v2.0 三枚通栏按键全部可点） |
| 左侧竖条 + 右侧实时取景透出 | ✅ 实机验证（v2.0 版式） |
| 开机自启（自动摘旧 loader → 装本 loader） | ✅ 冷启动验证，日志见 [`docs/evidence/a7c-look-boot.log`](docs/evidence/a7c-look-boot.log) |
| 自带开机钩子（干净机身也能永久自启） | ✅ `install.py` 写 `/etc` 三件套（钩子 + `autoexec.sh` + preload 一行），逐字节读回校验；社区在干净 ILCE-7C 上冷启动复验通过（见 A7C-000） |
| 换 `.so` 需要冷启动 | ⚠️ 已知限制（旧实例不会热卸载；且必须拔电池真断电） |
| 冷启动后要等 30 s–1 min | ⚠️ **必须先等插件装载完**再操作，早按容易整机冻死 |
| 开机后必须轻触一次屏幕 | ⚠️ 已知限制（loader 只挂在 `dlopen` 钩子上） |
| 触摸面板首次响应 | ⚠️ 需**半按快门**激活一次（固件行为，非本插件问题） |
| 转盘/方向键导航 | ❌ 未做（键码未取，见 CHANGELOG「未做」） |
| 救砖通道 | ❌ **没有**。α7C 没有已验证的 eMMC 恢复路径 |

## 风险，请先读完这一段

这套东西**直接改活内存**：冻结 `im.elf` 全部线程 → 往代码洞写 416 字节 payload → 改写 `libObj` 的 `dlopen` 桩的跳转目标。它不改 `viewUnified2.so`、不改固件镜像、不改开机 ELF，冷启动即恢复原状（除了我们放在 `/setting/zvc` 的几个文件）。

但是：

- **没有任何已核实的救砖通道。** α7C 的 eMMC 没有像 A6400 那样验证过的恢复流程。写坏了大概率只能返厂。
- 视觉上是「卡死」的现象确实出现过一次：开机时冻结 190 个线程、`resume` 没按时回来，整机 UI 僵住，断电重来才恢复。概率低，但存在。
- 只在 **ILCE-7C / FW 2.00 / `39119_05.2021111501`** 上验证过。地址是硬编码的，换固件版本必死。

能接受这些，再往下看。

## 安装（一条命令）

> 不想自己敲命令？把 [`INSTALL-WITH-AI.md`](INSTALL-WITH-AI.md) 里那段提示词整块复制给你的 AI（豆包电脑版 / Claude Code 这类能跑命令的），它会带你从环境自检一路做到“断电复验”，需要你动手的步骤它会逐步指给你。

仓库里**已经带齐所有需要的二进制**（浮层、注入器、内核模块、目录加载器、开机脚本），不需要再去别的项目里捞文件。

**0. 前置**（只做一次）

- Python 3.9+，以及 Sony PMCA 工具链（`zve10_senser.py` / `zve10_common.py`，见 [zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit)），把它的目录告诉脚本：
  ```bash
  export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit     # Windows: $env:A7C_TOOLKIT_HOST="C:\path\to\zv-e10-toolkit"
  ```
- Windows 还需要给相机装 **libusb** 驱动（Zadig，选 `libusb0`）。
- **macOS**：`brew install libusb` + 跑一次 toolkit 的 `linux/scripts/setup.sh`，然后一条命令 `scripts/run-macos-admin.sh`（自动弹管理员密码窗以 root 运行；细节与踩坑见 [docs/03-install.md](docs/03-install.md) 的「0.2 macOS」小节，实机全程记录见 [docs/evidence/macos-install-20261205.log](docs/evidence/macos-install-20261205.log)）。
- 机身必须是 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**。地址是硬编码的，别的固件别装。

## 开机钩子：仓库自带，装一次永久生效

浮层不是只活在内存里——`/setting/zvc/` 里的文件在闪存上，重启不会消失。每次开机把它们重新注入 `im.elf` 的那一步，靠的是开机钩子：

```
/etc/ld.so.preload                  一行：/etc/a6400-autoexec.so
        └→ /etc/a6400-autoexec.so   ← 仓库里的 boot/hook/a6400-autoexec.so（45,428 B）
                └→ exec /etc/autoexec.sh   ← 仓库里的 boot/autoexec.sh
                        └→ /setting/zvc/zvc-boot.sh
                                └→ insmod zvc_fl4.ko → 装 18 档目录 → 摘旧 loader → 装本 loader
```

**三件套都由 `install.py` 一次写完**，不需要再跑别的脚本，也不需要去 A6400 / film runtime 那边装钩子：

```bash
python install.py                       # 传文件 + 装钩子 + 自检 + 装 loader + 挂自启
python install.py --status              # 只读体检：三件套在不在、上次开机有没有 swap done
python install.py --no-autostart        # 只装 RAM 版（重启即失效）
```

### 为什么钩子里写的是 `/etc/autoexec.sh` 而不是 `/tmp/autoexec.sh`（A7C-000）

早期发布的钩子把入口路径写死在 `/tmp/autoexec.sh`。干净机身实测：

- 冷启动 500 秒内 `/setting/zvc/autoexec.log` **零记录** —— 钩子的构造器根本没被调用；
- 插上 USB 约 2 秒后，日志里立刻出现两条 `autoexec uptime=511.78 / 511.79`。

原因是挂载顺序：会 exec 的进程（蓝牙子进程、`im.elf`）全都启动在 `/etc` 挂载之后、`/tmp` 挂载之前，钩子 `access("/tmp/autoexec.sh")` 失败就直接静默 `return`，之后整轮开机再没有新进程 exec，永远等不到第二次机会。插 USB 会新起一个进程，才把它"撞"出来。

`/etc` 与 `/tmp` 在 α7C 上共用 `/dev/nflasha10` 同一个 inode，但 `/etc` 先挂载——所以把钩子里的 16 字节路径改成 `/etc/autoexec.sh`（`/tmp/autoexec.sh` 与 `/etc/autoexec.sh` 同为 16 字符，等长替换，代码零改动），再把入口脚本放到 `/etc/autoexec.sh`，干净机身就能第一轮开机自启。

| 文件 | 大小 | sha256 |
|---|---|---|
| `boot/hook/upstream/a6400-autoexec.so`（原版，写死 `/tmp`，仅作溯源） | 45,428 B | `f2fd27f7…c00fc7` |
| `boot/hook/a6400-autoexec.so`（**发布版**，`/etc` 路径） | 45,428 B | `160971ca…cf2883` |
| `boot/autoexec.sh`（落到 `/etc/autoexec.sh`） | 1.2 KB | 每次看 `git log` 最新提交 |
| `boot/hook/ld.so.preload`（单行模板，安装时与机身原有行合并） | 23 B | — |

两个哈希值不是猜的：`160971ca…` 与社区在干净机身上独立做出的补丁版**逐字节相同**，`python tools/patch_boot_hook.py` 会断言这一点（不匹配就拒绝写盘）。

装钩子前后的差别：

| 机身状态 | 装本插件后 |
|---|---|
| 已有钩子（装过 A6400 Extra-Menu / ZV-E10-Custom-LUT） | 冷启动即自启；`install.py` 会保留它原有的 `/etc/ld.so.preload` 其他行 |
| 干净机身（没有任何钩子） | `install.py` 直接写三件套，拔电池冷启动即自启（社区已复验） |
| 机身里是**旧版**钩子（sha256 `f2fd27f7…`） | 自动识别并替换成 `/etc` 版，替换前先备份到 `/setting/zvc/hook-backup/` |
| 机身里是**别的**第三方钩子 | 默认拒绝覆盖，报 `--force-hook` 后才会替换（先备份） |

四条硬注意事项（实机验证过）：

1. **`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一个 inode**：`/etc/a6400-autoexec.so` 与 `/tmp/a6400-autoexec.so` 是同一个文件，**绝不要 `rm /tmp/a6400-autoexec.so`**，会把钩子删掉。
2. **`/etc/autoexec.sh` 不在这个同 inode 里**（它是普通文件），但它一旦被删，钩子就 exec 不到东西 → 开机不再自启。清理时别顺手删它。
3. **停用请改 preload，不要删 .so**：清空 `/etc/ld.so.preload` 即回到原厂开机，可逆。
4. **写坏 `/etc` 普通重启救不回来**：安装器因此强制先备份到机身 `/setting/zvc/hook-backup/`，写完逐字节读回比对，不一致立刻停。详见 [`boot/hook/README.md`](boot/hook/README.md)。

### 干净机身上那个 240 秒空等

`zvc-boot.sh` 原来无条件等 `a6400-film-runtime.lock/manifest` 出现 `phase=daemon`，最多 240 秒——干净机身上 film runtime 根本不存在，就是纯空等（实测改到 5 秒才装得上）。现在给了 20 秒观察窗：20 秒内看不到 film runtime 的 marker，就直接接管，不再空等；装了 film runtime 的机身行为不变（照旧等满 240 秒）。

**1. 装**

相机插 USB，然后：

```bash
python install.py
```

它按顺序做五步，每步都会打印判据：

| 步骤 | 做什么 | 判据 |
| --- | --- | --- |
| 1 | 传 8 个文件到 `/setting/zvc` | 8/8 落地并 `chmod 755` |
| 2 | 装开机钩子三件套 | 钩子 sha256 读回等于 `160971ca…cf2883`；`/etc/autoexec.sh` 读回一致；preload 含目标行 |
| 3 | `check`：只读自检，不写任何东西 | `code_bytes=416` + 三个硬编码地址全部命中 |
| 4 | `install`：把 416 B payload 写进 `im.elf` 代码洞 | `INSTALLED ... code_readback=1 hook_readback=1` |
| 5 | 备份 `/setting/zvc/zvc-boot.sh` → 放好新版 | 生成 `zvc-boot.sh.bak` |

任何一步判据不符，脚本会**当场停下并说明原因**，不会带着半装状态继续。

分步用法：

```bash
python install.py --dry-run       # 只列文件、不连相机
python install.py --status        # 只读体检（版本/pid/已装文件/钩子三件套/上次自启日志）
python install.py --no-autostart  # 只装 RAM 版，重启即失效
```

**1b. 单独装开机钩子（可选）**

`install.py` 默认已经装好了。只想补钩子、不动 loader 时：

```bash
python tools/install_hook_fileonly.py   # 备份 → 写 .so + autoexec.sh → 合并 preload → 读回校验
python tools/check_hook.py              # 只读体检：钩子在不在、重启会不会自启
python tools/patch_boot_hook.py         # 从原版字节重新生成 /etc 路径的钩子（幂等）
python tools/remove_hook_fileonly.py    # 回原厂开机行为（清空 preload，可逆）
```

**2. 激活**

装完拔掉 USB → 冷启动 → **等 30 秒–1 分钟**（别在这段时间按 MENU/戳屏幕）→ 半按快门 → 轻触屏幕一次 → 长按 MENU 2 秒。为什么必须等，见前文「开机后请等 30 秒 – 1 分钟」。

## 为什么必须轻触一次

payload 不是常驻线程，它挂在 `im.elf` 里 `libObj` 的 `dlopen` 桩上——只有发生一次 `dlopen` 调用时才会跑起来，跑起来那次才把 `.so` 装进去并 attach 到原生 UI 线程上。开机后轻触屏幕正好会触发一次 `dlopen`（原生代码在换 UI 资源），所以这一次触摸就是「点火」。之后浮层常驻，直到下次冷启动。

## 为什么插着 USB 看不到颜色变化

USB 连着时相机处于 service mode，实时取景被挂起，LUT 采样根本不跑。**点选是生效的，但预览不刷新。** 拔线之后镜头画面恢复，你点的 look 立刻显出来。

## 18 档槽位

档名按上游原始标识显示（代号 + 中文），见 `docs/04-kernel-protocol.md` 槽位表。

| 槽 | 名称 | 上游槽名 | | 槽 | 名称 | 上游槽名 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ST 标准 | zv1m2-st | | 10 | ClassicNeg | ClassicNeg |
| 2 | PT 人像 | zv1m2-pt | | 11 | NostalgicNeg | NostalgicNeg |
| 3 | NT 中性 | zv1m2-nt | | 12 | Astia | Astia |
| 4 | FL 胶片 | zv1m2-fl | | 13 | Velvia | Velvia |
| 5 | FL2 | sony-fl2 | | 14 | ProNegHi | ProNegHi |
| 6 | FL3 | sony-fl3 | | 15 | ProNegStd | ProNegStd |
| 7 | IN 即刻 | zv1m2-in | | 16 | Provia | Provia |
| 8 | SH 高调 | zv1m2-sh | | 17 | GR_Positive | GR_Positive |
| 9 | ClassicChrome | ClassicChrome | | 18 | GR_Negative | GR_Negative |

`槽 0` = 关闭 look，回到原厂成像。

## 目录

```
├─ install.py  一键安装（传文件 → 装钩子 → 自检 → 装 loader → 挂自启）
├─ src/        浮层与逻辑源码、payload 源码、构建脚本
├─ boot/       zvc-boot.sh（含 loader 交换子壳）、autoexec.sh、hook/（钩子与补丁工具）、原厂脚本备份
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

## 已知问题

全部 issue 登记在 [`ISSUES.md`](ISSUES.md)（编号 `A7C-0xx`，可直接当 GitHub issue 标题）。装不上、点了没反应、开机卡死，先查那里；定位手法在 [`docs/06-troubleshooting.md`](docs/06-troubleshooting.md)。

按严重度：**P0** 阻断（装不上/装坏）· **P1** 设计限制（RAM-only、需轻触、拔线才见）· **P2** 工程维护 · **P3** 授权。

最需要提前知道的四条：**没有救砖通道（A7C-005）**、开机自启有过一次整机冻死（A7C-006）、`install.py` 尚未在本作者机身上实机端到端验证（A7C-007）、干净的 V2.00 机身第一次装必须拔电池冷启动才算真正落地。钩子相关的 A7C-000 已在本版关闭（见上文「开机钩子」）。

## 校验下载完整性

```
cc8bc5de7c0db6a613d11c8b2556f6ad621f3a865814607bc5153db853649963  vendor/zvc_fl4.ko
44cf951401996c313be43f75b3a5bf2eab92df3d52857ad8b0bcbfe3bb09ca74  vendor/zvc_all_sel1.elf
32437212723e892abbeb5e04fca09b8dee4c0da10f1eeaa94143057fff30adf4  vendor/a7c-look-guard.elf
d3e047ef44203a19d83d5b2a3ca2f48e048a20e136ef587efdd5d94ccfa11d93  dist/a7c-look-ui2.so
4f6d1149170cad8e15d7ade4d1658622af2e396c492861c02edd746661e26fa3  dist/payload.bin
160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883  boot/hook/a6400-autoexec.so
```

`python tools/verify_dist.py` 会自己核 `dist/`；`python install.py --dry-run` 会列出全部 8 个待装文件 + 钩子三件套的大小。

⚠️ GitHub 网页「Add files via upload」会**压平目录**——请用 `git clone`、或下载 ZIP 解压，不要在网页上逐个拖文件。仓库根目录应该同时有 `install.py`、`README.md` 和 `src/ dist/ vendor/ boot/ tools/ docs/` 这几个目录。


## 许可与致谢

本仓库按 **PolyForm Noncommercial 1.0.0** 发布——因为它建立在下面这些上游之上，许可证会传染：

- **[PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)**（PolyForm Noncommercial 1.0.0）— RAM loader 的注入器、payload 骨架、trampoline、链接脚本、冻结/恢复机制全部来自这里。`libObj` 的 `dlopen` 桩思路也是他们的。**没有它这套东西做不出来。**
  > Required Notice: Copyright 2026 A6400 Extra-Menu contributors.
- **[dino2048/ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)**（MIT）— 内核侧 LUT 采样模块与 `FD_*` 控制协议、`zvc_pack_adjust` 的位布局、18 档目录，全部来自这里。
- **[ivica00/sony-a6400-research](https://github.com/ivica00/sony-a6400-research)**（MIT）— 部分研究元件。

`NOTICE` 里保留了完整声明。**不要把本仓库的产物用于任何商业用途。**

## English

A native on-camera LOOK picker overlay for the Sony **ILCE-7C (FW 2.00)**. Long-press MENU for 2 s to summon a 152 px strip on the left listing 18 looks (7 per page, 3 pages) with prev/next/exit keys; tapping a row immediately pushes the slot to `zvc_fl4_a7c.ko`. The overlay files live in `/setting/zvc` on internal flash and are re-injected into `im.elf` from RAM at every boot, so nothing in the firmware image is modified and a firmware reflash or factory reset wipes the install. Requires the ported kernel module and the RAM loader injector from [A6400 Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu). No verified brick-recovery path exists for this body: use at your own risk.
