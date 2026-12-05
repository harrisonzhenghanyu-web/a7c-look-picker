# 安装

一条命令是默认路径；下面还留着逐条手动版，用来排错或只装 RAM 版。

> 全程不改固件镜像。所有落盘的东西只占 `/setting/zvc/`（机身 NAND 的 20 MB 分区，`/dev/nflasha2`），**跟 SD 卡无关**——换卡、拔卡、格式化 SD 卡都不影响。

## 0. 一键装

```bash
export A7C_TOOLKIT_HOST=/path/to/toolkit/host    # Windows: $env:A7C_TOOLKIT_HOST="C:\path\to\toolkit\host"
python install.py                                # 传 8 个文件 + 装钩子三件套 → check → install → 挂自启
```

`install.py` 会从 `vendor/` 和 `dist/` 自己取文件，不依赖任何外部下载。它把下面第 1、2 节做的事合成一条，并且每一步都检查输出判据，对不上就中止。常用开关：

| 开关 | 作用 |
| --- | --- |
| `--dry-run` | 只列文件与目标路径，不连相机 |
| `--status` | 只读体检（内核版本、`im.elf` pid、已装文件、钩子三件套、上次自启日志） |
| `--no-autostart` | 只做第 1 节，不写钩子、不碰 `zvc-boot.sh` |
| `--force-hook` | 机身里是**不认识的第三方**钩子时才用；默认拒绝覆盖 |

## 0.1 进 service mode

相机 USB 插上，默认是 USB 大容量存储（`054C:0CA8`）。跑 `tools/a7c_lookctl.py` 或任何 PMCA 控制台时它会自动切到 service mode（`054C:0336`），此时相机 LCD 会显示「USB 模式」之类，实时取景被挂起。

**所以装完东西一定要拔线**，否则点 look 看不到画面变化（见 README）。

相机 shell 里很多常规命令没有：**没有** `xxd sha256sum tail tr printf df head du stat file ps wc`。有 `dd ls grep sed cat cp mount insmod sync cmp echo chmod sleep rm pidof`，外加 `busybox`。写脚本时按这个来。

## 0.2 macOS（Apple Silicon / Intel 均实测路径一致）

macOS 上有三件事和 Windows 不同，其余流程完全一样：

**1. 提权。** 相机以 MSC 模式插上后，接口被 `AppleUSBMassStorageClass` 内核驱动占用，普通用户 `claim`/`detach` 直接 `Access denied (insufficient permissions)`；**以 root 运行才能抢过来**。仓库自带一条命令的入口（弹一次管理员密码窗，照 zv-e10-toolkit `scripts/lib.sh` 的做法经 `launchctl asuser` 以 root 重跑自身）：

```bash
brew install libusb
git clone https://github.com/dino2048/zv-e10-toolkit /path/to/zv-e10-toolkit
sh /path/to/zv-e10-toolkit/linux/scripts/setup.sh      # 建 .venv、装依赖、拉 Sony-PMCA-RE
export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit/linux/host

scripts/run-macos-admin.sh --status    # 只读体检
scripts/run-macos-admin.sh             # 完整安装
```

（`run-macos-admin.sh` 默认找本仓库旁边的 `../zv-e10-toolkit`，也可用 `A7C_TOOLKIT_HOST` 指定。）

**2. 会话时序。** PMCA 的 `senserShellCommand` 在 `complete()` 回调返回后会发 StopSenser，相机随即退出 service mode。老版 `a7c_lookctl.py` 绑定完设备就返回、事后再用句柄——Windows 上侥幸能用，macOS 上第一条命令就是 `No such device (it may have been disconnected)`。v2.3 起会话由后台线程持有，`close()` 才收尾。

**3. 冷启动时间窗。** guard 的 `check`/`install` 只在**冷启动后约 1 分钟内**能通过（`hook` 处必须是原厂 12 字节；相机跑久了 dlopen 桩会被运行时改写，guard 按 design 拒绝）。在高 uptime 机身上手动 `install.py` 会报 `GUARD_FAIL reason=probe_hook`——**这不是坏了**：拔电池冷启动一次，开机脚本在 ~45 s 自动完成 `CHECK → INSTALLED → swap done`（见 [`evidence/macos-install-20261205.log`](evidence/macos-install-20261205.log)）。

另外两个 macOS 上的节奏问题（同样不影响正确性）：

- **每场 senser 会话结束相机都会掉线重枚举**（StopSenser、大删文件后都会），等 ~20 s 它自己回到 `054C:0D29` 再跑下一场；
- 宿主进程可能悬死在死句柄上（libusb 在 darwin 上的已知怪癖）：杀掉重跑即可，`install.py` 与卸载脚本的步骤都是幂等的。

卸载也走同一条提权路（FileControl 没有删除能力，用相机 shell 的 `busybox rm`；顺序 preload → autoexec.sh → hook `.so` → `/setting/zvc`，见 [`evidence/macos-uninstall-20261205.log`](evidence/macos-uninstall-20261205.log)）。

## 1. 手动装一次（RAM only，重启即失效）

```bash
export A7C_TOOLKIT_HOST=/path/to/toolkit/host
python tools/a7c_lookctl.py upload --guard vendor/a7c-look-guard.elf
python tools/a7c_lookctl.py check          # 只读自检，应该看到 CHECK ... code_bytes=416
python tools/a7c_lookctl.py install
```

（`upload` 会从 `dist/` 上 so 与三个 req，`--guard` 再上注入器；`vendor/` 的 `.ko` / `sel1.elf` 和开机脚本不在这条命令里，用 `install.py` 或相机 shell 的 `cp` 落地。）

`install` 成功的关键输出：

```
GUARD_ADDRS op=1 pid=162 code=0f07b708(1) state=0406a920(1) hook=06632a88 ...
CHECK op=1 pid=162 entry=0f07b709 ... code_bytes=416 owned_zero_padding=1 pc_clear=1
INSTALLED selection=0 capacity=24 code_readback=1 hook_readback=1
FREEZE threads=190 attached=190 resumed=190 result=0 elapsed_ms=1063
```

装完之后：**拔掉 USB** → 轻触屏幕一次（触发 `dlopen`，模块挂上）→ 长按 MENU 2 秒出浮层。

验证模块确实在内存里：

```bash
python tools/a7c_lookctl.py status      # maps 里应出现 /tmp_bt/a7c-look-ui2.so 的 r-xp 段
python tools/a7c_lookctl.py dbg         # 点几下屏幕，touches 会涨，ok 会涨，write_rc 必须是 0
```

## 2. 挂开机自启

把 `boot/zvc-boot-a7c-look.sh` 放到相机 `/setting/zvc/zvc-boot.sh`。**先备份原脚本**：

```bash
# 相机 shell
cp /setting/zvc/zvc-boot.sh /setting/zvc/zvc-boot.sh.bak
cp /setting/zvc/zvc-boot.sh.new /setting/zvc/zvc-boot.sh     # 上传的新版
sync
```

或者直接走工具：

```bash
python tools/a7c_lookctl.py shell "cp -f /setting/zvc/zvc-boot.sh /setting/zvc/zvc-boot.sh.bak"
# 然后把新脚本上传到 /setting/zvc/zvc-boot.sh（writeFile 覆盖），再
python tools/a7c_lookctl.py shell "chmod 755 /setting/zvc/zvc-boot.sh; sync"
```

新脚本尾部那个后台子壳会做三件事，顺序不能变：

1. 等 `/tmp_bt/a6400-film-runtime.lock/manifest` 出现 `phase=daemon`（最多 240 s）——让 film 那套先把自己的 loader 装好。**干净机身没有 film runtime：给 20 s 观察窗，还没 marker 就直接接管，不再空等**（v2.2.1 起）。
2. 用 **film 自己的** `a6400-remove-persist.req` 把它摘掉（`install` 要求 `hook` 处是原厂 12 字节，不摘就永远装不上）；
3. 装我们的 loader。

### 2.1 钩子三件套（不装 = 重启即失效）

`install.py` 第 2 步会写：

| 机身路径 | 仓库来源 | 说明 |
| --- | --- | --- |
| `/etc/a6400-autoexec.so` | `boot/hook/a6400-autoexec.so` | 45,428 B，sha256 `160971ca…`；**入口路径是 `/etc/autoexec.sh`**（不是 `/tmp`，见 A7C-000） |
| `/etc/autoexec.sh` | `boot/autoexec.sh` | 钩子 exec 的入口；等 `/setting` 就绪（≤30 s）后拉起 `zvc-boot.sh` |
| `/etc/ld.so.preload` | `boot/hook/ld.so.preload` | 与机身原有行**合并**，不覆盖 |

旧版钩子（`f2fd27f7…`，写死 `/tmp`）会被自动识别并替换；第三方钩子默认拒装。写前备份到机身 `/setting/zvc/hook-backup/`，写后逐字节读回，不一致立即停。

日志写在 `/setting/zvc/a7c-look-boot.log`。正常应当是：

```
look: removing film loader
REMOVED hook=06632a88 code_restored=1 state_restored=1
look: installing picker loader
INSTALLED code_readback=1 hook_readback=1
look: swap done uptime=...
```

冷启动验收完整日志见 [`evidence/a7c-look-boot.log`](evidence/a7c-look-boot.log)。

## 3. 换版本 / 换模块

- **模块路径固定在 `/tmp_bt/a7c-look-ui2.so`**。同一个路径的 `.so` 不会被二次 `dlopen` 重载，**换代码必须冷启动**，或改成新文件名 + 新 payload（构建时改 `LOOK_MODULE_PATH` 环境变量，重编 payload 与 req）。
- `remove` 要求「代码区字节恰好等于请求里的 payload」，所以卸哪个版本就要用哪个版本的 req。

## 4. 回退

按影响从小到大：

| 手法 | 效果 |
| --- | --- |
| 长按 MENU → `關閉 Look（回原廠）` | 只把 sel 归 0，模块还在内存里 |
| 冷启动（拔电池 10 s） | RAM 侧全部清空，回到纯原厂行为；落盘文件还在但不生效（loader 只在开机脚本里装） |
| `touch /tmp/disable_hook` | 开机脚本子壳直接退出；`/tmp` 是 vfat 持久分区，这个开关**跨重启有效** |
| 换回 `zvc-boot.sh.bak` | 自启这一层彻底恢复原状 |
| 清空 `/etc/ld.so.preload`（`tools/remove_hook_fileonly.py`） | 钩子不再被加载，回到原厂开机；**可逆**，`.so` 与 `/etc/autoexec.sh` 都还在 |
| 删 `/setting/zvc/` 下 `a7c-look-*` 五个文件 | 清掉所有痕迹（`sync` 之后生效） |

⚠️ 清理时**不要** `rm /tmp/a6400-autoexec.so`（与 `/etc/a6400-autoexec.so` 同 inode，会一起删掉），也不要删 `/etc/autoexec.sh`（钩子会 exec 不到东西）。

**没有的是「救砖」**：如果写坏了 `im.elf` 或别的地方，α7C 没有已验证的 eMMC 恢复路径。这也是本仓库反复强调「只在 RAM 里动」的原因。

## 5. `remove` 的两个暴脾气（务必知道）

1. `remove` 之后 **USB 必定断线**（`libusb0-dll:err [_usb_reap_async] timeout` / `GenericUsbException` 都属正常），相机本身没事，等 10 秒以上重连再继续。
2. 恢复（resume）耗时不稳定：实测 12 ms / 33.8 s / 74 s 都见过。所以 **`remove` 和 `install` 要分两次调用**，不要塞进同一个脚本连做——连做的那次大概率在上传 install req 时就超时了。开机脚本里的 remove 也因此可能把整机 UI 冻住几十秒（见 README 的风险段）。
