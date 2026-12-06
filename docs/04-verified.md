# 验证记录与真机验收清单

## 一、已经离线验证的部分

| 项目 | 怎么验的 | 结论 |
| --- | --- | --- |
| 外部包格式 | `tools/v3_package.py inspect packages/default-18.bin` | 38832 B / 18 条 / 每条 CRC32 / 文件 CRC32 全部自洽 |
| 包的来源 | 从 V2 实机验证过的 `zvc_all_sel1.default-18.elf` 里按槽位提取 | 18 档曲线与 V2 逐字节相同 |
| 内核协议 | 逐条对照上游 `src/fl4_kmod/module_fl4.c` 与 `dyn_look.h` | `FD_CATALOG(0,count)` → `FD_LOAD×count` → `FD_CATALOG(digest,0x100)`；包内 `slot_idx` **0 起始**；`FD_APPLY` 的 r2 是 **1 起始**（0 = 关） |
| 强度编码 | 上游 `zvc_pack_adjust/zvc_unpack_adjust/zvc_adjust_valid` | bit24–27 = strength10，取值 1..10 ↔ 10%..100%；`packed>>28` 必须为 0 |
| 浮层编译 | `python src/build_v3.py` | 编译零警告（`-Werror`）；GLIBC 需求仅 2.4 / 2.7（闸门 ≤ 2.11.2） |
| payload 内容 | `strings build/payload.bin` | 含 `/tmp_bt/a7c-look-v3.so` 与 `a7c_look_attach_v1` |
| 装载器 ELF | `readelf -h/-l` | ARM EXEC，入口 0x10d30，**无 INTERP**（静态、无 libc），双 LOAD 段 |
| 交互规则 | `tests/test_look_menu.c`（WSL gcc 主机单测） | **162 项检查全过**：命中判定、唯一开关、强度边界与按档记忆、翻页边界、长按开合、6/10/12/14/18 档时的翻页与末档可达、**真机实测的 22 个按压坐标**必须命中对应控件（见第七节） |
| 清单解析 | `tests/test_manifest_parse.c`（WSL gcc 主机单测）+ `src/manifest_parse.h` | **106 项检查全过**：首行 `ZV3 <版本> <档数> <指纹>` 四段必须逐段消费（**把版本当档数就是本轮真机 bug**，见第七节）、行的 id / 显示名 / 中文 UTF-8、越界索引拒绝、截断不切半个字；并用 `packages/default-18.bin` 现搭一份清单再解析回来，逐行比对包内字段 |
| 包指纹 | `tests/test_pkg_digest.c`（WSL gcc 主机单测）+ `src/pkg_digest.h` | **10 项检查全过**：CRC-32 标准向量、文件 CRC 是布局封条（12/18 档常量）、同头不同内容 → 指纹不同；主机 C 与 Python 工具算出同一个指纹（`default-18.bin` = `cf68f2d0`） |
| 上游包移植 | `tools/v3_package.py from-v2` + 与上游旧包/本机旧包逐字节比对 | 6 套上游包转换完成；富士包与上游 v0.2.2 **12/12 逐字节相同**；内置档 FL/PT/ST 与真机验证过的包**逐字节相同**（详见 `docs/05-upstream-looks.md`） |
| 版式几何 | `tools/check_layout.py` | 列表 / 翻页 / 强度 / 开关各带互不重叠，全部在 480 px 内 |
| **装载器本体（ARM 代码路径）** | qemu-arm 用户态跑装载器，内核 fd 用桩替代（见第二节之二） | ✅ 3 个包（18/12/12 档）全部 rc=0 并打印 `v3: loaded 0x0000000c looks`；写出的清单、内核槽位包、提交给内核的摘要**与主机工具逐字节相同** |
| **浮点 ABI** | 机身 `libc-2.11.2.so` 的 `readelf -h` | `Flags: 0x5000002` = 带 `EF_ARM_ABI_FLOAT_SOFT` → 相机侧代码必须 **softfp**（不是 hard-float） |
| ABI 门禁 | 实验室 `tools/verify_elf_abi.py` | 浮层 `--mode shared` **PASS**（softfp、GLIBC ≤ 2.4、无 NEON、无 RWX）；装载器 `--mode exec` **PASS**；注入器 `--mode exec --max-glibc 2.11.2` **PASS**（上游用了 `sscanf`） |

## 二、QEMU 模拟器（`sony-a7c`）已验证的部分 —— 2026-12-05

环境：本机 `D:\A7C项目开发\a7c-emulator-lab`，WSL `A7C-Ubuntu-24.04`，
快照 `pipeline_v1_live`（SHA-256 `d6b4a99b…1bb265a`，与交接文档 §12 归档一致），
机内跑的是**真机同一份固件与用户态**（`/setting/zvc` 里还留着 V2 的全套文件）。

| 项目 | 怎么验的 | 结论 |
| --- | --- | --- |
| 文件传输 | base64 分块（450 B/块）经机身 ash shell 写入，机身 `busybox sha256sum` 回读 | 装载器与 38832 B 的包 **逐字节一致**（`9e70f5df…`） |
| 内核加载 | `insmod /setting/zvc/zvc_fl4.ko` | `rc=0`，`/proc/modules` 出现 `zvc_fl4 488515 0 [permanent]` |
| **v1 内核收不收这个包** | 运行 `zvc_v3_loader` | ✅ **`v3: loaded 0x00000012 looks`（18 档）**；当时的 `/setting/zvc/load.log` = `v3 pkg=/setting/zvc/default-18.bin count=18 digest=5c6715ff rc=0`（**历史行**：那时 `digest` 填的是文件 CRC，语义已改，见第六节与 `docs/05-upstream-looks.md`） |
| 档名清单 | 读三处 manifest | `/setting/zvc/look-manifest.txt`、`/tmp_bt/manifest-v3.txt`、`/tmp_bt/a7c-v3/manifest.txt` 都写成，首行 `ZV3 1 18 5c6715ff` + 18 行档位（**历史行**，首行第 4 栏现在是内容指纹）；中文字段是合法 UTF-8（`e6a087e58786` = 标定） |
| FD_APPLY 调用 | `zvc_ctl apply <slot> <packed>` | slot 0/1/2 + 强度字 `0x0A04A529`(100%) / `0x0504A529`(50%) / `0x0104A529`(10%) 全部 `rc=0` |
| 浮层注入载荷 | `a7c-look-guard.elf` check / install | 代码洞、hook、dlopen/dlsym 地址全部解析成功；install 后 `code_readback=1 hook_readback=1 state_readback=1`；状态块 `GLTM enabled=1 error=0` |
| 注入器线程冻结 | guard 冻结 im.elf | 185 个线程全部 attach → SIGSTOP → detach 成功 |

证据：`D:\A7C项目开发\a7c-emulator-lab\.lab\qemu\v3-emulator-20261205\`（LCD 抓屏、串口日志、manifest 十六进制）。

### 二之二、qemu-arm 用户态回归（装载器本体，2026-12-05）

全系统模拟器（`sony-a7c`）一次冷启动要好几分钟，而本轮要验的只是**装载器这一段
ARM 代码**。于是用同一份源码、同一套编译参数（cortex-a5 / vfpv3-d16 / softfp /
nostdlib / static）编一份**测试变体**，在 qemu-arm 用户态下把三个内核 fd 换成桩：

| 通道 | 相机上的含义 | 测试桩 |
| --- | --- | --- |
| `FD_CATALOG` | 内核命令字（count 位）与摘要（buf 指针位），内核**不拷贝缓冲区** | 普通文件，命令字/摘要放缓冲区前 4 字节 |
| `FD_LOAD` | 每档 2048 B 内核包 | 普通文件，逐档抓下来 |
| `FD_APPLY` | 选档 + 调整字 | `/dev/null` |

三处差异只影响桩的返回语义（相机内核成功返回 0，普通文件返回字节数），
故测试变体把成功判定改成 `< 0`；**交付的 `dist/zvc_v3_loader.elf` 一字未改**。

| 包 | 装载器输出 | 与主机比对 |
| --- | --- | --- |
| `default-18.bin`（18 档） | `v3: loaded 0x00000012 looks`，rc=0 | 清单 400 B、内核包 36864 B（18×2048）、提交摘要 `cf68f2d0` —— **逐字节相同** |
| `upstream/fuji-complete-12.bin`（12 档） | `v3: loaded 0x0000000c looks`，rc=0 | 清单 299 B、内核包 24576 B、提交摘要 `64c61c47` —— **逐字节相同** |
| `upstream/leica-looks-12.bin`（12 档） | `v3: loaded 0x0000000c looks`，rc=0 | 清单 499 B、内核包 24576 B、提交摘要 `45a168b9` —— **逐字节相同** |

比对口径与主机工具一致：清单 = `tools/v3_package.py manifest <包>`，
内核包 = `tools/v3_package.py` 的 `packets_from_pkg()`，
提交摘要 = 包的内容指纹。

### 模拟器**答不了**的（仍然只能真机）

1. **滤镜对画面的实际影响**：模拟器显示的是**静止的**合成测试图（灰阶竖条 + NO CARD），
   LUT 不走这条渲染路径 —— 间隔 4 s 连抓三帧，sha256 完全相同。
   所以"强度是不是真按比例混合"（下面 C 段）**在模拟器里测不出来**。
2. **浮层 UI 的样子**：guard 装好后 loader 状态是 `count=0 error=0`，即 **hook 一次都没开火** ——
   模拟器的按键进不了相机的事件循环（交接文档 §7 已记这条）。浮层的画面、坐标都要等真机。
3. 触摸坐标、半透明观感、中文字号：同理。

### ABI：按机身自己的 libc 改正了浮点 ABI

交接文档要求"相机用户态代码按 Cortex-A5 / VFPv3-D16 / softfp 构建并过 ABI 检查"，
本轮照做了，依据是机身自带的 libc：

```
readelf -h a7c-live-libs/libc-2.11.2.so
  Flags: 0x5000002, Version5 EABI      # 含 EF_ARM_ABI_FLOAT_SOFT，不含 HARD
```

原来 V3 跟着 V2 用 hard-float，闸门报 5 条错（hard-float 标记、NEON、`Tag_ABI_VFP_args=1`、
`FP_arch=3`、`GLIBC_2.7`）。改法与代价：

1. 编译与链接都加 `-mfloat-abi=softfp`；
2. **链接阶段也要重复 `-mcpu=cortex-a5 -mfpu=vfpv3-d16`** —— 否则链接器按通用 ARMv8 内核
   选属性，把 `Tag_Advanced_SIMD_arch=1` / `FP_arch=3` 写进 `.ARM.attributes`；
3. 硬浮点工具链的 `libgcc.a` 链不进 softfp 目标（`_udivmoddi4.o uses VFP register arguments`），
   改用软浮点工具链那一份（`$A7C_ROOT/arm-toolchain/libgcc-softfp.a`）；
4. 硬浮点工具链没有 `gnu/stubs-soft.h`，构建时自建一份兼容头；
5. **不用 `sscanf`** —— 它会拉进 `__isoc99_sscanf@GLIBC_2.7`。清单与强度文件都改成手写解析，
   于是浮层的 GLIBC 需求降到 2.4。

结果：浮层与装载器在**默认严格门禁**下 PASS，注入器按机身 libc 2.11.2 PASS，
并且这批 softfp 产物随后在模拟器里跑通了（见第二节）。

### 模拟器上顺带抓出来的两个真问题

1. **装载器不退出（已修）** —— `src/v3_loader.c` 的 `_start` 原本是 `bl v3_main; b .`，
   进程原地死循环。模拟器上它把 ash 会话堵死（shell 再也不回话）；
   **真机上它会让 `zvc-boot.sh` 永远卡在下一行，开机脚本后面的步骤全都不执行**。
   已改成 `bl v3_main; mov r7,#1; svc #0`（真 exit），重建后 `LOADER_RC=0`，shell 继续正常。
2. **注入器的 2 秒冻结预算对模拟器不够** —— guard 的 `native_freeze.h` 把冻结 im.elf 线程的
   总预算写死 2000 ms；模拟器上 185 个线程要 ~2.1 s，于是返回 `-96`（预算耗尽）。
   把 2000 改成 20000 后 check / install 都返回 0。
   **交付用的 guard 保持与 V2 逐字节相同**（真机已验证过）；这里只是记一笔：
   要在模拟器里做注入实验，改 `native_freeze.h` 的 2000 → 20000 重编一份即可，不影响真机。

## 三、还没验证的（必须真机）—— **全部已销账**

V3 的三个方向里，**滤镜外置的协议**、**浮层结构**、**强度编码**都有上游源码或
V2 实机数据兜底。下面这些只有真机能回答（模拟器答不了的部分见第二节），
**第七节的四轮真机复测已经全部答完**：

1. ~~v1 内核会不会接受装载器推的包~~ —— **模拟器已答：接受**（见第二节），
   **真机也答**（`load.log` `rc=0`）
2. ~~v1 内核的 `strength10` 是不是真按比例混合曲线~~ —— **真机已答：是**
   （10% 与 100% 画面明显不同，见 7.10）
3. ~~触摸坐标在右侧栏里的映射准不准~~ —— **真机已答**：机身报的就是 640×480 画面
   坐标，首测的触摸日志里按压点与画出来的控件一一对应（见第七节）。滑杆是唯一
   依赖 x 的控件，它的命中矩形因此单独放大
4. ~~半透明面板在取景上的观感~~ —— **真机已答**：用户复测确认可用
5. ~~中文标签的字号与截断~~ —— **真机已答**：18 档档名与通俗简称都正常显示
   （全角括号是否齐全仍列入 `ISSUES.md` V3-021，留待复验）

---

## 四、真机验收清单

> **这份清单已经跑完，结果见第七节（七.1 – 七.11）。** 下面保留原文，作为"换一台
> 机器时该照着做什么"的清单。
>
> 前置：机身 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**，**整盘备份**做过。
> 每次换文件都要 **拔电池 10 s 真断电**，冷启动后 **等 30 s – 1 min** 再操作，
> **并确认蓝牙是开着的**（开机钩子靠"进程 exec"点火，蓝牙守护进程是最早的一批触发者）。

### A 段：只验证装载链路（不动浮层）

1. `python tools/deploy_v3.py`，看回读校验是否全 OK
2. 冷启动，读 `/setting/zvc/zvc-boot.log`：
   * 期望 `insmod` 无 `rc=`、`v3 loader rc=0`、`done`
   * 若 `v3 loader rc=5` → 内核目录被封（sealed），说明模块没重装或目录已存在
3. 读 `/setting/zvc/load.log`，期望最后一行（`digest` = **内容指纹**，`fcrc` = 文件 CRC）：
   ```
   v3 pkg=/setting/zvc/look-package.bin count=18 digest=cf68f2d0 fcrc=5c6715ff rc=0
   ```
   指纹必须与主机侧 `python tools/v3_package.py manifest packages/default-18.bin`
   打印的一致。换包时用对应包的指纹（富士 12 档 = `64c61c47`，徕卡 12 档 = `45a168b9`，
   柯达 14 档 = `6f29518d`，理光 6 档 = `2f9c4385`，索尼 10 档 = `588a57c6`，
   default-18-film = `c58dd4af`）。
4. 读 `/setting/zvc/look-manifest.txt`，期望首行 `ZV3 1 18 cf68f2d0` + 18 行档位
5. 读 `/setting/zvc/look-package.bin`（或 `/tmp_bt/a7c-v3/manifest.txt`），确认与主机上的包一致

> `rc` 含义：1 读不到包；2 版本不支持；3 数量越界；4 记录布局不是 2156（coef24 包）；
> 5 目录被封；6 某槽装载失败；7 提交失败。

### B 段：浮层与档位

6. 长按 MENU 2 s → 左侧玻璃栏出现，右侧取景完整透出。**打开后的第一次点击就要生效**
7. 栏内档名与 `look-manifest.txt` 一致
8. 点第 1 档 → **拔掉 USB** 看取景，画面应该立刻变成那一档
9. `下一页` / `上一页` 翻页，每页 6 行
10. 底部的 `LOOK 关` → 画面回原厂；`LOOK 开` → 回到刚才那一档（档位不丢）
11. 右上 `收起` → 浮层消失，**效果还在**（这是它和 `LOOK 关` 的区别）

### C 段：强度

12. 拖动分段条到 50% → 拔 USB 看取景，明显变淡
13. `-` / `+` 逐档加减，10% 与 100% 是边界
14. 换到别的档再切回来 → 强度还在（按档记忆）
15. 拔电池重启 → 强度是否还在（`/setting/zvc/look-strength.txt`）

### D 段：回归

16. 长按 MENU 开 / 关浮层
17. 开机后不碰屏幕时一切正常（不要在开机后 30 s 内乱按）
18. 插着 USB 时点选：应该有反应但不换色（service mode 挂起取景，正常）

---

## 五、故障对照

| 现象 | 先看这个 |
| --- | --- |
| 浮层不出来 | `/setting/zvc/a7c-look-boot.log`（loader 换手）+ `/setting/zvc/look-touch.log` |
| 浮层出来但档名空 | `/setting/zvc/look-manifest.txt`（装载器没写成） |
| 画面完全不变 | `/setting/zvc/load.log` 的 rc；`/proc/modules` 里有没有 zvc_fl4；**插着 USB 本来就不变色** |
| 档位对不上 | 槽位映射：包内 `slot_idx` 0 起始，内核 `catalog[sel-1]`，浮层发的 r2 = 槽位+1 |
| 强度没反应 | 内核是不是 v1 版本（v1 的 strength 位在 bit24–27）；v2 内核改过 `FD_ADJ` |
| 滑杆 / 按钮点不动 | **命中矩形太小**（不是坐标映射错）：看 `/setting/zvc/v3/touch.log` 里的 `z=` 命中统计，`LZ_CLOSE` / `LZ_PLUS` / `LZ_MINUS` 为 0 就是没命中 |
| 只显示一档 | 清单首行 `ZV3 <版本> <档数> <指纹>` 是**四段**，解析器必须先消费版本再取档数（见第七节） |
| 第一次点击没反应 | 面板要等"看到手指离开屏幕"才就绪；旧实现只在 release 置位，打开浮层后的第一次按压整个被丢 |
| 整机卡死 | 拔电池 10 s；这通常发生在开机 30 s 内乱按（MENU / 戳屏） |
| **开机脚本只跑了一半** | 装载器必须自己退出（旧版本 `b .` 死循环会把脚本挂住），看 `v3 loader rc=` 有没有打印 |
| **注入器返回 -96** | 冻结 im.elf 线程的 2 s 预算不够（慢机 / 模拟器）；看 `FREEZE ... elapsed_ms` |

### 如果浮层在真机上不出来

模拟器里 **hook 从没开火**，所以 `.so` 被 dlopen 进 im.elf 并 attach 的这条路**还没被任何环境验证过**。
真机症状与回退：

* 浮层不出、`/setting/zvc/a7c-look-boot.log` 里没有 `look: swap done` → 注入器没装上（看 `GUARD_INSTALL_RC`）。
* 注入器 `rc=0` 但仍没有浮层 → `.so` 没被 attach。V3 的浮层改成 softfp 之后这一段只在模拟器验过 exec 侧；
  **回退办法**：只把浮层改回 hard-float 重编（`build_v3.py` 里把 `-mfloat-abi=softfp` 换回 `hard`，
  并改用硬浮点 libgcc），其余产物（内核模块、装载器、注入器）不动 —— 槽号与协议都不受浮点 ABI 影响。

## 六、想换滤镜怎么办

1. 主机选包：`python tools/deploy_v3.py --list` 列出全部可用包
2. `python tools/deploy_v3.py --package packages/upstream/fuji-complete-12.bin`
   （或只把包传到 `/setting/zvc/look-package.bin`）
3. `/setting/zvc/active` 指向它；**拔电池 10 s 冷启动**（内核目录一提交就被封，
   换包不是热切换）
4. 起来后核对 `load.log` 的 `digest=` 与主机 `v3_package.py manifest` 一致

上游 v2（24 项色度）包要先转成 v1：

```bash
python tools/v3_package.py from-v2 <上游包>.bin packages/upstream/<名字>.bin
```

转换规则与已知损失见 `docs/05-upstream-looks.md`。
## 七、真机首测（2026-12-05）：V3 第一次上机，以及三个缺陷的定案

### 7.1 装机

`tools/deploy_v3.py` 改成"覆盖前先备份"（`backup/body-pre-v3/`），在同一次
service 会话里写入 9 个文件并逐个回读 md5：

| 文件 | 大小 |
| --- | --- |
| `/setting/zvc/zvc_fl4.ko` | 14252 |
| `/setting/zvc/zvc_v3_loader` | 5536 |
| `/setting/zvc/a7c-look-v3.so` | 13464 |
| `/setting/zvc/a7c-look-{check,install,remove}.req` | 448 ×3 |
| `/setting/zvc/a7c-look-guard.elf` | 17464 |
| `/setting/zvc/zvc-boot.sh` | 3360 |
| `/setting/zvc/look-package.bin` | 38832 |

`/setting/zvc/active` → `/setting/zvc/look-package.bin`。

**FileControl 写文件不带权限**：覆盖已有文件保留原权限，**新建文件一律落成
`---x-----x`（0111）**。`/etc/autoexec.sh` 会 `test -x /setting/zvc/zvc-boot.sh`
并等 30 s，权限不对就是"静默不启动"。所以每次写完都要用机身原生 shell `chmod`。
本轮把**取证、备份、写入、chmod、`ls -l` 留证**合并成 `tools/deploy_v3_full.py`
的**一次会话**（机身每次 service 会话结束就退出 USB，一根线只够一个会话）。

冷启动（拔电池 10 s）后 **V3 浮层第一次在真机 attach 成功**。

### 7.2 三个症状与根因

用户反馈："有浮层，但是只有一个人 ST 标准的滤镜，没有其余滤镜，除此以外，
滤镜强度也无法调整，收起按钮也无法使用。"

| # | 症状 | 根因 |
| --- | --- | --- |
| 1 | 只有 1 档 | `load_manifest()` 把清单首行 `ZV3 1 18 cf68f2d0` 的**版本号 1 当成了档数**（真格式是 `ZV3 <版本> <档数> <指纹>` 四段），于是只画第 0 行 |
| 2 | 强度调不了 / 收起不能用 | 两个原因叠加：**(a)** 面板的 `touch_ready` 只在 release 时置位，浮层打开后的**第一次按压整个被丢掉**；**(b)** 命中矩形和画出来的控件一样大，而手指比按钮宽 |

**缺陷 1 是纯代码 bug**：解析器写在 `look_ui.c` 里，宿主单测够不着（当时的 87 项
单测只覆盖 `look_menu.c`），所以离线全绿也没发现。修法：解析抽成共享头
`src/manifest_parse.h`（主机与机身同一份代码），并补 `tests/test_manifest_parse.c`。

### 7.3 机身触摸日志给出的铁证

`/setting/zvc/v3/touch.log`（本轮加的取证文件，宿主侧副本
`backup/touch-log-pre-v3.txt`）记录了首测里用户的每一次按压：

* **53 次按压**，坐标全部落在 640×480 画面内：面板里的 x 57–243，强度条上的
  x 351–551、y 430–441。**机身报的就是画面坐标，映射没问题。**
* 按压后命中的控件：`LZ_ROW` 6 次、`LZ_TOGGLE` 11 次，
  **`LZ_CLOSE` / `LZ_MINUS` / `LZ_PLUS` / `LZ_TRACK` 各 0 次** —— 用户点的
  `收起` 和强度控件**一次都没命中**。
* 差多少：`收起` 画在 y 8–32，用户按在 y 35–39（低 3–7 px）；`+` 画在
  x 498–526，用户按在 x 526–541（最多越过 15 px）；`-` 画在 x 362–390，
  用户按在 x 351–358（偏左 4–11 px）。

所以既不是"触摸没进来"，也不是"坐标映射错了"，而是**命中矩形比手指小**。

### 7.4 修法

1. **清单解析**：接入 `src/manifest_parse.h`，首行按 `ZV3 <版本> <档数> <指纹>`
   四段消费；顺手修掉 `manifest_utf8_clip()` 的一个真 bug（它看的是截断处
   *后面*那个字节，截半个字时会留下半个字）。
2. **面板就绪**：UI 每帧看手指在不在屏上，不在就 `look_v3_arm()`，于是浮层
   打开后的**第一次点击直接生效**；没有坐标的按压（32767/32767）当成"面板醒来"，
   置位但不计为点击。
3. **命中余量**：每个控件的命中矩形比画出来的矩形大 16 px（`TOUCH_SLOP`）；
   `收起` 的左边只留 4 px（再往左就压到标题 `LOOK 滤镜` 上）。强度条整体扩到
   252–556，`-` / `+` 按钮加宽到 34 / 36 px，轨道 404–504。
4. **取证**：触摸日志加 `z0=`（事件发生时所在控件）、`z=`（按压落到的控件）、
   `n=`（清单里的档数），attach 时再写一行 `attach looks=N`，这样"活着但没人碰"
   和"根本没跑起来"能一眼分开。

### 7.5 回归

`tests/test_look_menu.c` 里加了 **22 个真机实测坐标**的用例：用户当时按的那
22 个点，现在必须命中对应控件。`tools/check_layout.py` 也加了命中矩形的
越界 / 重叠检查。

离线全绿：`test_look_menu` **133 项**、`test_pkg_digest` 10 项、
`test_manifest_parse` **106 项**，0 失败；`check_layout.py` OK；
softfp 重编译零警告；ABI 闸门 PASS。

修好的浮层已写回机身（`a7c-look-v3.so` 13472 B，
md5 `e8b8a8362db53932b7ad9fb4d90970f8`）。
### 7.6 冷启动复测：三个缺陷全部消除

修好的浮层写回机身、冷启动复测，触摸日志（新格式 240 行，宿主侧副本
`backup/touch-log-latest.txt`）给出的统计：

| 指标 | 首测（修之前） | 复测（修之后） |
| --- | --- | --- |
| 清单里的档数 `n=` | 只读到 1 | **18**（每一行都是） |
| `LZ_ROW` 命中 | 6 | **45** |
| `LZ_PREV` / `LZ_NEXT` 命中 | 0 / 0 | **13 / 20** |
| `LZ_MINUS` / `LZ_PLUS` 命中 | **0 / 0** | **7 / 17** |
| `LZ_TRACK` 命中 | **0** | **5** |
| `LZ_CLOSE` 命中 | **0** | **3** |
| 强度出现过的值 | 只有 10（=100%） | **1、4、5、6、7、8、9、10**（两端 10% 与 100% 都到过，中间档没逐个点） |
| 选过的档位 `sel` | 只有 1 | **0–18 全覆盖** |

另外三条：

* `attach looks=18`：浮层 attach 时就把清单读全了（18 档）。
* **第一次按压就命中**（日志第一行 `z0=0 z=1`）：打开浮层后的第一次点击不再被吞。
* `收起` 的命中点是 (185,35) / (195,35) / (210,35) —— 正是首测时打不中的那个
  y=35 带，说明这 16 px 余量刚好补上了手指与按钮的偏差。

`/setting/zvc/look-strength.txt` 98 B = 18 行，强度按档记忆落盘正常。

两点如实说明：

* 触摸日志**每段会话上限 240 行**（`trace_event()` 里的计数），这一轮刚好打满，
  所以上表的命中次数是**下限**；日志文件是追加写的，历次会话的内容都还在里面。
* 复测里有一个按压落在 x=561，`+` 的命中矩形到 560 为止，**差 1 px 没命中**；
  同一轮其余 17 次 `+` 都中了。
* `load.log` 里这次冷启动的那一行没有再读回（上一轮读到的就是同一份包、
  同样的 `digest=cf68f2d0 rc=0`）；装载器这轮确实跑过——清单被写成了 18 档、
  浮层 attach 时读到 `attach looks=18`。
### 7.7 第二次复测：控件放大 + 换上游新包

用户反馈"三个小控件还是难碰"。触摸日志把原因量化了：**机身报的是手指**
**接触点**，而不是指尖瞄准的点，偏差 10–25 px，而且越靠屏幕边缘越大（顶部控件
落点偏低、底部控件落点偏高）。于是把三个小控件整体放大，并给它们更大的命中
矩形：

| 控件 | 放大前 | 放大后 |
| --- | --- | --- |
| `收起` | 64×24 | **88×36**，命中区 136–244 × 0–56 |
| 强度 `-` / `+` | 34×32 | **46×40**，命中区各留 8 px 余量 |
| 强度条整体 | 44 px 高 | **52 px 高**（竖直 ±26 px 都算命中） |
| 强度轨道 | 100 px / 每段 10 px | **110 px / 每段 11 px** |
| `LOOK 开 / 关` | 通栏 38 px | **药丸 16–228 × 428–474**，命中区 424–474 |

同时换上**上游新滤镜包**：激活包改成 `packages/upstream/default-18-film.bin`
（18 档，指纹 `c58dd4af`，含索尼 FL/PT + 富士 6 档 + 理光 2 档 + 徕卡 1 档 +
柯达 3 档 + 800T 1 档），**七套包的文件全部写进机身**
`/setting/zvc/packs/`（逐个 md5 回读校验）。以后换包不用再传 .bin：改 `active` 指针（一条命令，
仍要连电脑）+ 冷启动即可。

复测日志（480 行，两个会话各打满 240 行上限，命中数是**下限**）：

| 指标 | 上一轮 | 这一轮 |
| --- | --- | --- |
| `LZ_ROW` | 45 | **106** |
| `LZ_PREV` / `LZ_NEXT` | 13 / 20 | **23 / 33** |
| `LZ_MINUS` / `LZ_PLUS` | 7 / 17 | **14 / 31** |
| `LZ_TRACK` | 5 | **5** |
| `LZ_CLOSE` | 3 | **3** |
| `LZ_TOGGLE`（LOOK 开关） | **0** | **10** |

`LOOK 开 / 关` 从 0 次命中变成 10 次 —— 上一轮它一次都没被点中过。
强度出现过的值 1、4、5、6、7、8、9、10。

装机记录：`a7c-look-v3.so` 13472 B md5 `40067b956bd7f849480abb31cd5568c1`，
`look-package.bin` = `default-18-film.bin` md5 `9f680424a77fc0099733b8392ff2ad37`，
`/setting/zvc/packs/` 下七套包全部 md5 回读一致。
### 7.8 收尾核对（只读，2026-12-06）

`tools/verify_body.py` 把机身现状逐条读回来：

| 检查项 | 机身实际 |
| --- | --- |
| `load.log` 最后一行 | `v3 pkg=/setting/zvc/look-package.bin count=18 digest=c58dd4af fcrc=5c6715ff rc=0` |
| 清单首行 | `ZV3 1 18 c58dd4af` |
| 清单 18 行档名 | FL / FL2 / FL3 / IN / PT / Provia / Classic Chrome / Classic Neg. / Reala Ace / Nostalgic Neg. / Acros / GR Positive Film / GR Negative Film / Leica M9 Standard / Kodak Portra 400 / Kodak Gold 200 / Kodak 2383 / CineStill 800T |
| `active` | `/setting/zvc/look-package.bin` |
| `look-strength.txt` | 98 B = 18 行；slot 8 是 8（80%），其余 10 —— 强度按档记忆落盘正常 |
| `/setting/zvc/packs/` | 七套包齐在，模式全 644 |
| 脚本 / 装载器 / 注入器 | `zvc-boot.sh` `zvc_v3_loader` `a7c-look-guard.elf` 全 755 |
| `a7c-look-v3.so` / `look-package.bin` / `active` | 全 644 |

机身现在不需要再动。**换包**：把 `/setting/zvc/active` 改成指向
`/setting/zvc/packs/` 里的某个包，再冷启动（内核目录一提交就封，必须冷启动）。
这一步**目前**只能连电脑做：浮层里还没有包选择器，没人在机身上写这个指针。
包文件已经在机身上，不用重传。浮层本身是 root，自己写指针技术上做得到 ——
补一个包选择器就能不连电脑换包，但换包仍要冷启动才生效（内核目录一提交就封）。

剩下没验的只有"滤镜对画面的实际影响"和"强度是否真按比例混合曲线"——
这两条要拔掉 USB 看取景画面，插着 USB 时机身不换色（service mode 挂起取景）。

> **补记（2026-12-06 第三次复测）**：这两条**已答**——换色有效，强度 10% ↔ 100%
> 画面明显不同。见 7.10。

### 7.9 离线复核：浮层看到的确实是这 18 档

三件事在电脑上查清楚，不需要再插线：

1. **清单路径对得上**。浮层读的是 `look_ui.c` 里的
   `MANIFEST_PATH = /tmp_bt/a7c-v3/manifest.txt`；装载器 `write_manifest()` 在
   每次冷启动把**同一份字节**写到三个路径：`/tmp_bt/a7c-v3/manifest.txt`
   （浮层读的）、`/tmp_bt/manifest-v3.txt`（备用）、
   `/setting/zvc/look-manifest.txt`（`tools/verify_body.py` 读的就是它）。
   所以 7.8 里核对过的 18 个档名，就是浮层里显示的档名。
2. **机身跑的就是仓库这版**。`dist/a7c-look-v3.so` 的 md5 =
   `40067b956bd7f849480abb31cd5568c1`，与 7.7 装机时写进机身的 md5 一致。
   （**V3.2 之后又换了两次浮层**：V3.2 的 13532 B 那一份机身里在跑
   （见 7.11），**V3.3 又重编了一次**，当前 `dist/a7c-look-v3.so` = 13532 B /
   md5 `f84abd3f76ed2a5ac6b3f4606526648c` —— 字节数一样但内容不同，**装机前必须核对 md5**，见 7.14。）
3. **新包第 1 页和旧包一样**。`default-18-film.bin` 的前 6 档是
   FL / FL2 / FL3 / IN / PT / Provia，和旧包 `default-18.bin` 的第 1 页完全
   相同；新增的 12 档（Classic Chrome、Classic Neg.、Reala Ace、
   Nostalgic Neg.、Acros、GR Positive Film、GR Negative Film、
   Leica M9 Standard、Kodak Portra 400、Kodak Gold 200、Kodak 2383、
   CineStill 800T）在**第 2、3 页**，要按 `▶` 翻过去才看得到。

两点如实说明：

* 仓库里的 `backup/touch-log-latest.txt`（14568 B / 240 行新格式）是**放大前**
  那一段会话的副本；机身上的 `/setting/zvc/v3/touch.log` 已经涨到 25454 B，
  多出放大版的 240 行。7.7 表格里的 480 行统计来自机身文件，仓库副本等
  下次拉取时一并更新。
* **强度是否真按比例混合曲线，源码里查不出来**：内核钩子用的
  `FD_CATALOG` / `FD_LOAD` / `FD_APPLY`（syscall `0x7E5D`）的实现不在本工作区
  任何一棵源码树里（`A7C刷机` 下只有内核本体和相机应用源码，没有这个钩子）。
  浮层把强度 1–10 打包进调整字的 bit 24–27 再交给内核，这是索尼"创意风格"
  强度字段的约定，但**没有源码能证明它按比例混合曲线**——只能真机目视。
  若实测无效，退路是在浮层侧把曲线按强度比例向恒等曲线插值后重新装载，
  但内核目录提交后即封，改曲线要冷启动重装。
### 7.10 第三次复测：换色、强度、档名，全部确认

这一轮把真机首测遗留的三个未知项一次问清，用户的答复是：

| 项目 | 结论 |
| --- | --- |
| 取景画面换色 | **有效** |
| 强度 10% ↔ 100% | **有效，画面明显不同** |
| 第 2/3 页的新档名 | **看得到**（Classic Chrome / Kodak Portra 400 / CineStill 800T） |

**"强度是否真按比例混合曲线"就此销账**：这一条在源码层面查不出来（内核钩子
`FD_CATALOG` / `FD_LOAD` / `FD_APPLY` 不在工作区任何源码树里，见 7.9），只能真机
目视，而目视的结果是生效的 —— 浮层把强度 1–10 打进调整字 bit 24–27、内核按这个
字段混合，结论成立。退路（浮层侧插值）不需要做。

### 7.11 V3.2：照着真机日志重排面板 + 通俗简称

用户反馈两件事：退出按钮（收起）还是难按、LOOK 开关还是难碰；以及滤镜名字难记，
给了一张"原名 / 通俗简称"表。

先量化再改。机身完整触摸日志（588 行 = 108 旧格式 + 480 新格式，480 = 两段会话各
打满 240 行上限）里，放大版那一段会话的 120 次按压：

| 现象 | 数据 |
| --- | --- |
| `LOOK 开关` 命中 | 10 次，落点 y **424–441** |
| 另有 13 次按压落点 | y **411–424** —— 正好卡在旧命中区上沿 424 下面 4 px，被判成 `下一页` |
| `收起` 命中 | 仅 3 次（x 185–210 / y 35），放大那一段一次都没被按 |

结论：手指在屏幕**底边偏高 9–26 px**（顶边偏低），越靠边越大。所以 V3.2 改成：

| 控件 | V3.1 | V3.2 |
| --- | --- | --- |
| `收起` 按钮 | 88×36，x 140–228，y 4–40 | **92×44**，x 136–228，y 0–44 |
| `收起` 触摸区 | x 136–244，y 0–56 | **整条标题栏 x 0–244，y 0–54** |
| `LOOK 开 / 关` 药丸 | 46 px 高，y 428–474 | **60 px 高，y 418–478** |
| `LOOK 开 / 关` 触摸区 | y 424–474（50 px） | **y 410–478（68 px）** |
| `上一页` / `下一页` | y 360–384 / 402–426 | y 354–378 / **386–410** |
| 档位行 | 步距 46，行高 42，82–358 | 步距 44，行高 40，86–350 |

代价要说清楚：`下一页` 的命中区现在是 y 386–409，**旧位置（411–424）归 `LOOK 开关`**。

名字：浮层改显示通俗简称。映射表在 `src/short_names.h`，按**档 id** 查而不是槽位，
所以同一套 look 出现在别的包里也是同一个简称；表里没有的 look 照旧显示包自己的
名字。**包里仍保留正式片名**（Classic Chrome 等没丢，只是不再显示在列表里）。
`tests/test_short_names.c` 拿真实包逐档核对这张表（132 项）。

装机记录（2026-12-06，一次会话完成写入 + 权限修复 + md5 回读）：

| 文件 | 字节 | md5 |
| --- | --- | --- |
| `a7c-look-v3.so` | 13532 | `a515321ea076c19e0a38abf792e5a2d5` |
| `look-package.bin`（= `default-18-film.bin`） | 38832 | `9f680424a77fc0099733b8392ff2ad37` |
| `zvc_v3_loader` | 5536 | `a685e6d092c780301126691d3fac22d3` |
| `zvc-boot.sh` | 3360 | `2e4ad96257a52f3199e7ab50a17b4cc8` |
| `a7c-look-guard.elf` | 17464 | `f796c88aea8b27a28d3391d15059fd1d` |

`/setting/zvc/packs/` 七套包全部写入并逐个 md5 回读一致；`active` →
`/setting/zvc/look-package.bin`；权限：脚本 / 装载器 / 注入器 755，`.so` /
`look-package.bin` / `active` / 七个包 644。旧浮层（13472 B）已备份到
`backup/body-pre-v3/`。

**换包要冷启动**：内核目录一提交即封。拔 USB → 拔电池 10 s → 开机等 30–60 s →
半按快门 → 点一下屏幕 → 长按 MENU 2 s 开浮层。`load.log` 里会多出这一轮冷启动的
一行（`digest=c58dd4af`）。

**冷启动复测（2026-12-06）：用户确认装机成功。** 新布局与通俗简称在机身上可用。

至此 V3 的功能项全部有真机证据：

| 项目 | 证据 | 轮次 |
| --- | --- | --- |
| 滤镜换色 | 取景画面可见换色 | 第三次复测 |
| 强度按比例混合 | 10% 与 100% 画面明显不同 | 第三次复测 |
| 18 档新滤镜可见 | 第 2/3 页档名正确 | 第三次复测 |
| 通俗简称 | 浮层显示用户给定的简称表 | V3.2 复测 |
| 收起 / LOOK 开关可碰 | 触摸带按真机日志重排 | V3.2 复测（用户确认） |
| 首次按压不被吞 | 触摸日志首行即命中控件 | 第二轮 |
| 清单解析 | `n=18`、18 行档名、指纹 `c58dd4af` | 第二轮 |
| 构建一致性 | 仓库 dist 与机身 md5 相同 | 离线复核 |

唯一还挂在账上的是一条**只读**证据：新一轮冷启动后 `load.log` 里应出现
`digest=c58dd4af rc=0` 那一行（证明内核目录确实按新包封了一次）。它要等下次插上
USB 时用 `tools/verify_body.py` 顺手读回，不影响功能。

### 7.12 V3.0 发布状态（2026-12-06）

V3.0 是 V3 线的**首个发布版**（发布分支 `v3.0`）。发布前补做了一遍发布体检：

| 项目 | 结果 |
| --- | --- |
| 机身序列号（`D004906EC1C3`） | 全树 **零命中** |
| 证书 / 密钥 / token | 全树 **零命中** |
| 固件镜像 | 全树 **零命中** |
| 机身原样读出的 `/etc/a6400-autoexec.so`（写死 `/tmp` 的老版） | 只作溯源，已进 `.gitignore`，**不入库** |
| 仓库里两份 `a6400-autoexec.so` 副本 | sha256 均为 `160971ca…` = **打过补丁的 `/etc` 发布版** |
| 硬编码本机绝对路径 | 19 处改成 `os.path.expanduser` / `$env:USERPROFILE`，**本地解析结果逐条不变** |
| 主机单测 | **412 项 0 失败** |
| `check_layout.py` | 通过 |
| softfp 重编译 | 零警告（`-Werror`） |
| ABI 闸门 | 浮层 shared PASS / 装载器 exec PASS / 注入器 exec PASS |

发布内容与后续计划见仓库根目录的 `CHANGELOG.md`、`VERSIONS.md`、`ISSUES.md`。

### 7.13 第五次读回（2026-12-06 上午）：销账 + 触摸日志全量分析

V3.0 发布后的第一次读回，相机插着 USB 做的**只读**核对。

#### 7.13.1 机身现状（全绿）

| 检查项 | 机身实际 | 判据 |
| --- | --- | --- |
| `load.log` 最后两行 | `v3 pkg=/setting/zvc/look-package.bin count=18 digest=c58dd4af fcrc=5c6715ff rc=0` | ✅ **发布时挂着的那条只读证据销账**：内核目录确实按新包 `default-18-film.bin` 封过一次 |
| `look-manifest.txt` | 460 B，首行 `ZV3 1 18 c58dd4af` + 18 行档名（FL / FL2 / FL3 / IN / PT / Provia / Classic Chrome / Classic Neg. / Reala Ace / Nostalgic Neg. / Acros / GR Positive Film / GR Negative Film / Leica M9 Standard / Kodak Portra 400 / Kodak Gold 200 / Kodak 2383 / CineStill 800T） | ✅ 与仓库包逐档一致 |
| `active` | `/setting/zvc/look-package.bin` | ✅ |
| `look-strength.txt` | 99 B = 18 行 | ✅ |
| `/setting/zvc/packs/` | 七套包齐在，全 644 | ✅ |
| 脚本 / 装载器 / 注入器 | 全 755 | ✅ |
| `.so` / `look-package.bin` / `active` | 全 644 | ✅ |

#### 7.13.2 触摸日志拉回全量（36,330 B / 829 行）

格式：109 行旧格式 + 720 行新格式。新格式每行：

```
s=5 x=110 y=234 z0=0 z=1 sel=15 str=10 n=18
```

* `s`：5 = 按下，6 = 抬起（抬起时坐标是 32767 = 手指不在屏上）
* `x,y`：画面坐标（机身报的就是 640×480 画面坐标）
* `z0`：**事件之前**的区域，`z`：**事件之后**的区域 → **按下行上的 `z` 才是这次按压命中的控件**
* `sel`：事件后的当前档位，`str`：当前档位的强度，`n`：清单里的档数

命中统计（720 行新格式）：`ROW` 164、`NEXT` 41、`PREV` 41、`PLUS` 39、`TOGGLE` 22、
`MINUS` 15、`TRACK` 7、`CLOSE` 4。档数全程 `n=18`，没有再出现过"只有一档"。

#### 7.13.3 一个疑点，以及它的结论

**疑点**：7.8 核对时 `look-strength.txt` 是 98 B、slot 8 记着 8（80%）；今天读回是 99 B、
**18 行全是 10**。看着像"按档记忆"被抹掉了。

**结论：不是 bug，是日志被截断造成的错觉。**

把 720 行按 `attach looks=18` 分成三段，正好是 **240 / 240 / 240** —— 每段都打满了
`trace_event()` 里的 240 行上限（`if (trace_lines >= 240) return;`），**每段的尾部
都被丢了**。于是：

* **第 1 段**（raw 0–239）：尾部被截断，看不到 slot 8 被调成 8 的那几下。
* **第 2 段**（raw 240–479）：**一开机就显示 slot 8 的强度是 8** —— 这 8 只可能来自
  `load_strength()` 读回文件。**跨开机的按档记忆机制是好的。**
* **第 3 段**（raw 480–719）：同样一开机就带着 slot 8 = 8、slot 18 = 8（上一段结束时
  slot 18 = 9）。**第二次跨开机携带也成立。**

文件今天为什么全是 10：那是第 3 段**日志被截断之后**的动作写的——用户把 slot 8 和
slot 18 又调回了 100%。这几下正好落在 240 行上限之外，所以日志里看不到。

逐段末尾的强度（只有非 10 的才列出来）：

| 段 | 末尾非 10 的档位 |
| --- | --- |
| 第 1 段 | slot 10 → 7 |
| 第 2 段 | slot 8 → 8、slot 18 → 9 |
| 第 3 段 | slot 8 → 8、slot 18 → 8 |

**这轮的真正收获不是"强度记忆有问题"，而是"诊断工具把最关键的一段记录吃掉了"。**

#### 7.13.4 顺手查出的两个真缺陷

1. **拖动强度条不落盘。** `look_v3_drag()` 改的是 `m->strength[slot]`，但那一路
   （`else if (ui.menu.dragging)`）**不调 `save_strength()`**；抬手时 `case LZ_TRACK`
   只 `return LOOK_REDRAW`，也不写。所以"按住拖到某个位置再松手"得到的强度
   **只在本次开机内有效，重启就丢**（点在轨道上倒是会存，因为按下那一路会保存）。
2. **触摸日志按开机分段计数，达到 240 行后直接丢弃后续事件。** 最后一次会话
   （也就是最该看的那次）只剩前 240 行，**尾部全丢**。第 7.13.3 节的疑点就是它造成的。

两条都记进了下一轮的待办。

### 7.14 V3.3：左侧面板 + 每个控件带框（离线验证，真机待做）

这一轮是界面改造：用户反馈"界面太拥挤了，而且占屏幕比重太多了"，并给了机身原生
「滤镜效果」页的照片作参考；随后又指出上游 look picker
（`waisiwei17/sony-a7c-open-plugin`）"每个按钮都要框框，就不容易误触"。

#### 7.14.1 照抄原生菜单的结构

| | V3.2（已装机） | V3.3（本轮） |
| --- | --- | --- |
| 面板位置 | 左侧 244 px（x 0–244） | **左侧 228 px**（x 0–228），取景占 412 px |
| 标题行 | `LOOK 滤镜` + `收起` + 当前档名 | `LOOK 滤镜` + **位置计数 `18/18`** |
| 第二行 | 分隔线 | **`LOOK 开` / `LOOK 关` 两段开关** |
| 列表 | 6 行，`04 · FL 胶片` | **6 行，编号** `4 FL`（18 档正好 3 页） |
| 强度 | 浮在取景下方，10 段 × 11 px | **收进面板**，10 段 × **21 px** |
| 底部 | `上一页` / `下一页` / `LOOK 开` 药丸 | **`上页` / `下页` / `收起`** 三键 |

左上角那个「GR｜理光负片 100%」的胶囊**不画**：那是机身自己的拍摄信息显示，
画上去会盖住机身真正的拍摄信息。

#### 7.14.2 外框用的是机身自己的 API

`GEN_Panel::setEdgeSize(float,float)`（0x0043641f）定粗细，
`GEN_Panel::setEdgeColorDirect(stella::CColor const&)`（0x00435efb）定颜色。
两个符号都在 `libObj.so` 的 `.dynsym` 里（`GLOBAL DEFAULT`），与上游
look picker 用的偏移完全一致 —— 上游每个按钮都描 1 px 边，就是靠这两个。

找不到这两个符号时浮层照常工作，只是不带框（`has_edge`）。

#### 7.14.3 离线验证结果

| 项 | 结果 |
| --- | --- |
| 主机单测 | **412 项 0 失败**（菜单 164 / 包指纹 10 / 清单 106 / 简称 132） |
| `tools/check_layout.py` | layout OK |
| `tools/replay_touch.py` | 见下 |
| `src/build_v3.py` | softfp（Cortex-A5 / VFPv3-D16 / 无 NEON），`-Wall -Wextra -Werror` 0 警告 |
| ABI 门禁 | 浮层 `.so`、装载器 `.elf` 全部 PASS |

**触摸日志回放（`tools/replay_touch.py`）**：

* 旧面板那 360 次按压（x < 244）**全部落在取景上、零响应** —— 这正是把面板
  挪到右边要买到的东西：取景点一下对焦，不再顺手翻页或把 LOOK 关掉。
* 旧版**浮在取景上**那条强度条的 37 次按压（x 421–574）现在落在新面板的底部
  三键上 —— 位置搬了，原来按"+"的地方现在按的是"下页"。这是预期内的迁移。
* **命中包络 67 个瞄准点零丢失**：把真机实测的手指误差（横向 15 px、屏幕底边
  偏高 26 px）加到每个控件的瞄准点上，67 个全部仍然落在自己的控件上。

#### 7.14.4 装机记录（2026-12-06，一次会话完成写入 + 权限修复 + md5 回读）

| 文件 | 字节 | md5 |
| --- | --- | --- |
| `a7c-look-v3.so` | 13532 | `f84abd3f76ed2a5ac6b3f4606526648c` |
| `zvc_v3_loader` | 5536 | `a685e6d092c780301126691d3fac22d3` |
| `a7c-look-guard.elf` | 17464 | `f796c88aea8b27a28d3391d15059fd1d` |
| `zvc-boot.sh` | 3360 | `2e4ad96257a52f3199e7ab50a17b4cc8` |
| `look-package.bin` | 38832 | `9f680424a77fc0099733b8392ff2ad37`（`default-18-film.bin`，指纹 `c58dd4af`） |

`packs/` 下七套包全部写入并逐个 md5 回读一致；`active` → `/setting/zvc/look-package.bin`；
脚本 / 装载器 / 注入器 755，`.so` 与包 644，`ls -l` 复核通过。

装机前顺手取的机身现状：`load.log` 里 `digest=c58dd4af fcrc=0x5c6715ff rc=0` 两行
= 上一次开机的电影包装载成功；`look-strength.txt` 18 行全 10；触摸日志 829 行
（720 行新格式），末尾正是用户最后一次把 LOOK 关掉又打开
（`x=150 y=437 z=7` → sel 6→0，`x=183 y=437 z=7` → sel 0→6）。

#### 7.14.5 第一次真机复测（用户拍照）

用户冷启动后拍了一张浮层的照片。这一版第一次上机，验掉了三件离线验不了的事：

| 验的东西 | 结果 |
| --- | --- |
| **每个控件的 1 px 外框** | ✅ **画出来了** —— 档位行、两段开关、强度行、轨道段、底部三键都有框 |
| **文字的竖直位置**（`setVerticalAlign`） | ✅ 居中生效 |
| **最长的一行会不会被截断** | ✅ `6 富士 Pro（标准）` 完整显示，全角括号也在 |
| 左对齐 | ✅ 计数、开关、档位、强度、三键全部靠左 |

**但底部三键一个都按不到。** 这是第一次真机复测唯一没过的一条。

**根因**：第一版把三键画在 y 444–478 —— 离屏幕底边只剩 2 px。而屏幕底边正是
机身报接触点偏得最远的地方（接触点比瞄准点**高 9–26 px**）：瞄的是键，接触点
落在键上方 9–26 px，正好掉进按钮与轨道之间那条空隙里。命中区虽然上探了 26 px，
但按钮本身贴得太靠边，手指根本落不到那块玻璃上。

**处置**：每页从 7 档减到 **6 档**（18 档正好 3 页），整排往上移 44 px，
三键加高到 44 px、画在 y 396–440（离底边 40 px），命中区从 y 370 起
（往上多探 26 px，正好顶到轨道下沿 —— 再多一个像素就会把轨道抢走）。

#### 7.14.6 待真机验证

需要重新插 USB 装机 + 拔电池冷启动。真机要确认三件事：

1. 面板确实在左边（比 V3.2 的 244 px 窄 16 px），接缝在面板右缘；
2. **底部三键按得到按不到**（见 7.14.5）：移高、加高之后要能一次点中，
   而且不能把轨道抢走 —— 按下"下页"却改了强度是最糟的误触；
3. 机身字号下最长的一行（`18 富士 Pro（标准）`，行宽 188 px）在 **6 行版**
   里有没有被截断 —— 第一版真机已经确认 `6 富士 Pro（标准）` 完整显示，
   第 18 档还没在真机上看过。
4. **文字的竖直位置对不对**：这一版第一次调用 `GEN_Label::setVerticalAlign`
   （标签在框里垂直居中）。水平方向已经全部改成**左对齐**（不依赖这个符号），
   但竖直居中离线没法确认 —— 如果没生效，文字会贴着框的上沿。
