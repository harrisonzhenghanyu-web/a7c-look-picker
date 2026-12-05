# α7C LOOK Picker — V3

给 Sony **ILCE-7C（α7C，固件 2.00 / `39119_05.2021111501`）** 做的机内 LOOK（电影滤镜）选择器。

**长按 MENU 2 秒**唤出浮层，点一行即时换 look，可调强度。开机自启，不碰机身固件。

> 这是 `a7c-look-picker`（V2）的第三代。V2 的浮层在**左侧**竖条里，滤镜曲线**编译进一个 ELF**，
> 浮层只有左下角一个"离开"。V3 把这三件事都换掉：滤镜外置成可替换的数据包、浮层重做成左侧玻璃栏、
> 强度变成一等公民。
>
> **V2 已经放弃**：本仓库不保留 V2 的浮层代码线，也不再维护 V2 的安装链路。
> V2 的仓库保留在 `a7c-look-picker`（只读参考）。

---

## V3 做了什么

### 1. 滤镜外置：改一个文件就能换滤镜

V2 的 18 档曲线烤在 `zvc_all_sel1.elf` 里。换一个 look = 重新生成 ELF + 传到机身 + 冷启动，
而且 UI 里的档名是**编译进 .so 的**（换档名也要重编）。

V3 把曲线从程序里拆出来：

```
主机                          机身（/setting/zvc）
──────────────────────       ─────────────────────────────────────
packages/default-18.bin  ──▶ look-package.bin   ← 外部滤镜包（ZVLOOK01）
                              active              ← 一行：装载器该读哪个包
                              zvc_v3_loader       ← 机内运行时装载器（新增）
                              look-manifest.txt   ← 装载器写给浮层的清单
```

`zvc_v3_loader` 是这次新增的关键件：开机时读 `active` 指向的包，校验（magic / 版本 / 数量 /
每条 CRC32 / 数值范围），再用**和 V2 那个 ELF 完全相同的内核协议**把槽位推进内核模块，
最后写一份清单给浮层。浮层从此不再硬编码任何档名——档名来自清单。

换滤镜的代价因此变成：**换掉一个 .bin 文件（或把 active 指到另一个 .bin）+ 冷启动**。
SD 卡导入是同一套协议的下一步（把包放到卡里，让装载器从卡上读）。

### 2. UI 重做：左侧玻璃栏，只有一个 LOOK 开关

V2 的浮层在左边一条 152 px 的竖条里，右边整块留给取景；列表画满 7 行，
**所有超出真实档数的行都写着"关闭 Look"**——这就是你看到的三个"关闭 LOOK"。
根因是 `strip_text()` 对所有 `index >= LOOK_COUNT` 都返回"关闭 Look"，而绘制永远画满 7 行。

V3 的浮层：

* 面板在**左侧 244 px**（x 0–244），右侧 62% 取景一像素不画
* 档位行加高到 **42 px**（原来 32 px），手指好按
* 强度条从面板里挪出来，浮在取景下方，不再挤面板的竖向空间
* 面板是半透明深色玻璃，档位行只有选中项有底色 + 4 px 橙色竖条
* 顶部：标题、当前档名、`收起`（只关浮层，不关 look）
* 中部：6 行档位（最多 18 档 → 3 页）+ `上一页` / `下一页` 通栏键
* 下部：强度（10 段条 + 百分比 + `-` / `+`）
* 底部：**唯一**一个 `LOOK 开 / LOOK 关` 开关——关闭只停效果，档位保留，一键回来

### 3. 强度：10%–100%

内核的调整字第 24–27 位就是 `strength10`（1..10 ↔ 10%..100%），V2 一直把它固定在 10（100%）。
V3 让它可调：

* 拖动分段条，或点 `-` / `+` 逐档加减
* **按档记忆**：每个 look 各存一个强度，切换回来还是原来的值
* 抬手时写 `/setting/zvc/look-strength.txt`（不逐帧写闪存）

---

## 目录

```
src/         look_menu.h/.c  交互状态机（纯逻辑，可在主机上单测）
             look_ui.c       浮层（左侧玻璃栏、档位、浮在取景上的强度条）
             v3_loader.c     机内运行时装载器（外部包 → 内核目录）
             pkg_digest.h    包指纹（主机与机身同一份源码）
             build_v3.py     构建全部产物
tools/       v3_package.py   ZVLOOK01 包工具（检查 / 从 ELF 提取 / 打包 / v2→v1 转换）
             check_layout.py 版式几何自检
             deploy_v3.py    一个 FileControl 会话写完所有文件并回读校验（--package 选包）
             deploy_tolerant.py 等  ← V2 沿用的装机工具
tests/       test_look_menu.c 状态机主机单测（87 项）
             test_pkg_digest.c 包指纹主机单测（10 项）
packages/    default-18.bin  从 V2 实机验证数据提取的 18 档包
             names-default-18.tsv
             upstream/        上游 ZV-E10-Custom-LUT 的 6 套包（转换而来，见 packages/upstream/README.md）
vendor/      zvc_fl4.ko      **V2 实机验证过的内核**（v1，14252 B）
             a7c-look-guard.elf  注入器（与 V2 逐字节相同）
boot/        zvc-boot-v3.sh  开机链：装内核 → 装载包 → 换 loader
             hook/           开机钩子三件套（与 V2 相同）
docs/        架构 / 包格式 / UI 规格 / 验证记录 / 上游滤镜移植
```

---

## 构建

需要 ARM 工具链（`arm-none-linux-gnueabihf`）、α7C 固件里的 libc 2.11.2、以及
[A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu) 的 `camera/` 目录
（注入器和 payload 骨架来自那里）。

**浮点 ABI 必须是 softfp**：机身自带的 `libc-2.11.2.so` 带 `EF_ARM_ABI_FLOAT_SOFT`
（`readelf -h` → `Flags: 0x5000002`），所以相机侧代码按 `-mfloat-abi=softfp` 编。
硬浮点工具链自带的 `libgcc.a` 是按 VFP 传参编的，链不进 softfp 目标，要换成软浮点那一份：

```bash
cp /usr/lib/gcc-cross/arm-linux-gnueabi/13/libgcc.a "$A7C_ROOT/arm-toolchain/libgcc-softfp.a"
```

（也可以用环境变量 `A7C_SOFTFP_LIBGCC` 指到别的路径。）

```bash
export A6400_REPO=/path/to/A6400-Extra-Menu
export A7C_ROOT=/path/to/A7C刷机        # 里面有 arm-toolchain/ 和 a7c-live-libs/
python src/build_v3.py
```

ABI 门禁用实验室的 `tools/verify_elf_abi.py`（零依赖）：

```bash
python tools/verify_elf_abi.py --mode shared dist/a7c-look-v3.so
python tools/verify_elf_abi.py --mode exec   dist/zvc_v3_loader.elf
python tools/verify_elf_abi.py --mode exec --max-glibc 2.11.2 dist/a7c-look-guard.elf
```

产物（`build/` 与 `dist/`）：

| 文件 | 字节 | 说明 |
| --- | --- | --- |
| `a7c-look-v3.so` | 13464 | 浮层（softfp，GLIBC 需求 ≤ 2.4） |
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

## 装机

机身必须是 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**。地址是硬编码的，别升 2.03。

```bash
python tools/deploy_v3.py     # 一个 FileControl 会话写完 + 回读校验
```

然后：**拔电池 10 s 真断电** → 开机 → **等 30 s – 1 min** → 半按快门 → 轻触屏幕一次 →
长按 MENU 2 s。

开机钩子（`/etc/ld.so.preload` → `/etc/a6400-autoexec.so` → `/etc/autoexec.sh`）
用 `tools/install_hook_fileonly.py` 装，`tools/check_hook.py` 体检，
`tools/remove_hook_fileonly.py` 撤回。

---

## 现在的状态

| 项目 | 状态 |
| --- | --- |
| 外部包 → 内核目录的装载链路 | ✅ 离线验证（协议逐条对照上游内核源码） |
| 浮层 UI 代码 | ✅ 离线编译通过（GLIBC 闸门通过） |
| 交互状态机 | ✅ 主机单测 87 项全过 |
| 上游滤镜包移植 | ✅ 6 套上游包已转成 v1（富士包与上游旧包 12/12 逐字节相同） |
| 包身份指纹 | ✅ 主机/机身同一份源码，单测 10 项全过 |
| 版式几何 | ✅ 自检无重叠 |
| 装载器 ELF 结构 | ✅ 静态 ARM EXEC，无解释器，双 LOAD 段 |
| **真机：包能否被内核接受** | ⏳ **未验证**（第一优先级） |
| **真机：强度是否真的生效** | ⏳ **未验证** |
| **真机：滑杆坐标是否准** | ⏳ **未验证** |
| **真机：浮层观感** | ⏳ **未验证** |
| SD 卡导入 | ⏮ 未开始（协议已就位，见 `docs/02-package-format.md`） |

## 风险

和 V2 一样：**没有已核实的救砖通道**。装载器只写 `/setting/zvc/` 下的普通文件，
不改固件分区，但写坏 `/etc` 之类的仍然只能返厂。换 `.so` 必须冷启动（拔电池真断电）。
内核用的是 **V2 实机验证过的 v1 版本**，没有用 V2.3 那套没验证过的 v2 内核（coef24 / 2096 B 包）。
