# α7C LOOK Picker V3.0 —— 安装指引

给 **Sony ILCE-7C（α7C）** 装机内 LOOK 滤镜选择器：**长按 MENU 2 秒**唤出浮层，
点一行即时换 look，可调强度，开机自启。不碰机身固件。

> 只想让 AI 替你装？把 [`INSTALL-WITH-AI.md`](INSTALL-WITH-AI.md) 里那段提示词
> 整块复制给你能跑命令的 AI（豆包电脑版 / Claude Code / Cursor / Codex 之类），
> 它会带你从环境自检一路做到冷启动复验。

---

## ⚠️ 0. 装之前：请把相机蓝牙打开（重要）

**装完以后每次冷启动前，先确认机身蓝牙是开着的。**

| | |
| --- | --- |
| 相机菜单 | `MENU` → `网络` → `蓝牙功能` → **开** |
| 开机后确认 | 取景/菜单界面上蓝牙图标是亮的 |

### 为什么必须开

开机钩子 `a6400-autoexec.so` 是一个 `ld.so` 预加载件：它的构造函数要等到
**有进程被 exec** 才会被调用，然后去 exec `/etc/autoexec.sh`，再拉起
`/setting/zvc/zvc-boot.sh`——整条开机自启链的起点是"某个进程 exec 了一次"。

α7C 开机早期会 exec 的进程里，**蓝牙守护进程 `bsa_server` 是最早的一批**。
蓝牙关着 → 这个触发点就没了 → 钩子可能整轮开机都等不到点火 → **开机不自启**。

症状长这样：`/setting/zvc/` 里文件都在，`.so` 也装上了，但**冷启动后长按 MENU
没反应**；插一次 USB 反而"撞"出来了（插线会新起进程，正好把钩子触发掉）。
这与 V2 的 A7C-000 是同一类现象。

### 说清楚一点，别误会

A7C-000（干净机身开机不自启）的**真正根因不是蓝牙**——社区实测记录里
`pidof bsa_server=694`，**蓝牙当时是开着的**；根因是钩子里的路径写死
`/tmp/autoexec.sh`，而 `/etc` 比 `/tmp` 先挂载，`access` 失败就静默返回。
v2.2.1 已把钩子改成 `/etc/autoexec.sh`（`/etc` 与 `/tmp` 共用
`/dev/nflasha10` 同一个 inode），这条路已经修好。

**蓝牙这条是预防性要求**：保证开机早期一定有一个可挂的进程，让钩子第一轮就被
触发。开着蓝牙没有任何副作用，代价只是开机时多起一个进程。

---

## 1. 适用范围

| 项目 | 要求 |
| --- | --- |
| 机身 | **Sony ILCE-7C（α7C）** |
| 固件 | **2.00**，版本串 `39119_05.2021111501` |
| 电脑 | Windows 10 / 11（脚本是 Python；Linux / macOS 也可，但驱动那步要换做法） |
| Python | 3.9 或更新 |

**地址是硬编码的。** 固件不是 2.00 一律不要装，也不要升级官方固件。

---

## 2. 前置条件（只做一次）

### 2.1 Python 与 PMCA 工具链

装机脚本靠 [zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) 的
`zve10_senser.py` / `zve10_common.py` 和相机通信。克隆它，然后告诉脚本去哪找：

```powershell
$env:A7C_TOOLKIT_HOST="$env:USERPROFILE\a7c-work\zv-e10-toolkit-main\linux\host"
```

```bash
export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit/linux/host
```

没设的话，脚本会用默认路径 `~/a7c-work/zv-e10-toolkit-main/linux/host`。

### 2.2 相机 USB 驱动（Windows）

用 [Zadig](https://zadig.akeo.ie/) 给相机的 USB 设备装 **libusb0** 驱动。
装不上就用 Zadig 手动选那个 Sony 设备。

### 2.3 Python 依赖

```powershell
pip install pyusb
```

### 2.4 整盘备份（强烈建议）

**救砖通道不在本仓库里，但已经有了。** 作者的免拆机教程：
[A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。
本仓库没有独立验证过它，动手之前请先读完那篇笔记。
另外，动手之前先做一次整机备份（本仓库 `tools/backup_body.py` 可以把
`/setting/zvc` 整个拉回电脑）。

---

## 3. 取仓库

```powershell
git clone -b v3.0 https://github.com/harrisonzhenghanyu-web/a7c-look-picker.git
cd a7c-look-picker
git log -1 --oneline
```

> 仓库默认分支已经指向 `v3.0`，上面的 `-b v3.0` 是保险。
> 克隆后 `git log -1` 确认在 v3.0 线上（当前内容是 **V3.6**）。

---

## 4. 装开机钩子（三件套）

干净机身（从没装过 A6400 Extra-Menu / film runtime）**必须**先装这一段，
否则装完当下能用、一断电就没了。

```powershell
python tools\install_hook_fileonly.py
python tools\check_hook.py
```

`check_hook.py` 要给三样东西：

| 检查项 | 期望 |
| --- | --- |
| `/etc/ld.so.preload` | 含一行 `/etc/a6400-autoexec.so`（原有行保留，不覆盖） |
| `/etc/a6400-autoexec.so` | 在，且是 **`/etc` 版**：sha256 `160971ca…`（45428 B） |
| `/etc/autoexec.sh` | 在（钩子 exec 的入口） |

> 钩子如果显示是 `/tmp` 版（sha256 `f2fd27f7…`），那是上游原版，**在干净机身上
> 永远不会被触发**。跑 `python tools\patch_boot_hook.py` 重新生成 `/etc` 版，
> 再跑一次 `install_hook_fileonly.py`。

**两条不要做的事**：

* **不要 `rm /tmp/a6400-autoexec.so`**——它和 `/etc/a6400-autoexec.so` 是同一个
  inode，删了等于把开机自启杀掉。
* **不要 `rm /etc/autoexec.sh`**——删了钩子就 exec 不到东西，开机不再自启。

停用请用 `python tools\remove_hook_fileonly.py`（清空 preload，可逆）。

---

## 5. 装 V3 本体

```powershell
python tools\deploy_v3_full.py --package packages\upstream\default-18-film.bin
```

**一次会话**做完全部事：读上一轮的取证 → 备份将被覆盖的机身文件 → 写入 →
逐个 md5 回读 → `chmod` 修权限 → `ls -l` 留证。

期望输出：

| 项 | 期望 |
| --- | --- |
| `camera version:` | 含 `39119_05.2021111501`（不含就**拒绝装**，脚本自己会退出） |
| 每个文件的写入行 | `OK`（`DIFF` 或 `WRITE FAILED` 一律停下） |
| `active` | 指向 `/setting/zvc/look-package.bin` |
| `ls -l` | 脚本 / 装载器 / 注入器 **755**，`.so` / 包 / `active` **644** |

> **相机每次 service 会话结束就退出 USB。** 第 4 步和第 5 步是两次会话，
> 中间要重新插一次 USB 线。

### 写进去的文件

| 机身路径 | 仓库来源 | 说明 |
| --- | --- | --- |
| `/setting/zvc/zvc_fl4.ko` | `vendor/zvc_fl4.ko` | 内核模块（v1，V2 实机验证过的那个） |
| `/setting/zvc/zvc_v3_loader` | `dist/zvc_v3_loader.elf` | 机内运行时装载器：读包 → 校验 → 推进内核目录 |
| `/setting/zvc/a7c-look-v3.so` | `dist/a7c-look-v3.so` | 浮层本身（左侧玻璃栏） |
| `/setting/zvc/a7c-look-{check,install,remove}.req` | `dist/req-*.req` | 注入器请求 |
| `/setting/zvc/a7c-look-guard.elf` | `dist/a7c-look-guard.elf` | 注入器 |
| `/setting/zvc/zvc-boot.sh` | `boot/zvc-boot-v3.sh` | 开机脚本 |
| `/setting/zvc/look-package.bin` | `packages/upstream/default-18-film.bin` | 激活的滤镜包（18 档） |
| `/setting/zvc/packs/*.bin` | `packages/` + `packages/upstream/` | **七套包全装**，以后换包不用再传 |
| `/setting/zvc/active` | — | 一行：装载器该读哪个包 |

---

## 6. 冷启动验证

拔掉 USB → **拔电池 10 秒** → 装回开机 → 然后：

1. **开机后什么都别碰，等 30 秒 – 1 分钟。**
   相机开机约 37 秒才轮到 boot 脚本换 loader、装载浮层。这段时间按 MENU 或猛戳
   屏幕有把整机卡死的风险（历史上发生过一次）。
2. **半按快门**一次（激活触摸面板，固件行为）。
3. **轻触屏幕**一次（这一步是点火，浮层模块在 loader 的 `dlopen` 上挂载）。
4. **长按 MENU 2 秒** —— 左侧玻璃栏应该出来。
5. 点一档 → **拔掉 USB** 看取景，**画面应该立刻换色**
   （插着 USB 时相机在 service mode，取景被挂起，本来就不变色）。
6. 长按 MENU 2 秒收起浮层，**效果还在**（`收起` 只关界面，不关 look）；
   底部的 `LOOK 关` 才是关效果，且**档位不丢**，再按 `LOOK 开` 立刻回来。

### 装完自查

```powershell
python tools\verify_body.py
```

期望：

* `load.log` 最后一行 `... count=18 digest=c58dd4af ... rc=0`
* `look-manifest.txt` 首行 `ZV3 1 18 c58dd4af` + 18 行档名
* `active` → `/setting/zvc/look-package.bin`
* `look-strength.txt` 18 行（每档一个强度）
* `/setting/zvc/packs/` 七套包齐在，模式全 644

---

## 7. 换滤镜包

**七套包已经在机身上了**（`/setting/zvc/packs/`），不用重传。

1. 把 `/setting/zvc/active` 改成指向目标包，例如：
   ```
   /setting/zvc/packs/fuji-complete-12.bin
   ```
2. **拔电池 10 秒冷启动**（内核目录一提交就被封，换包**不是**热切换）。
3. 起来后 `load.log` 里会多一行，`digest=` 换成新包的指纹。

> 这一步目前**只能连电脑做**——浮层里还没有包选择器。包文件已经在机身上，
> 改一个指针 + 冷启动就行。

主机侧对照指纹：

```powershell
python tools\v3_package.py manifest packages\upstream\fuji-complete-12.bin
```

---

## 8. 卸载 / 回滚

| 想做什么 | 命令 |
| --- | --- |
| 只关开机自启（可逆） | `python tools\remove_hook_fileonly.py` → 清空 `/etc/ld.so.preload` |
| 把 V2 装回去 | 切到 `v2.0` 分支按那边的 README 装 |
| 恢复原厂开机行为 | `remove_hook_fileonly.py` + 拔电池冷启动一次 |

**不要**用 `rm` 去删 `/etc/a6400-autoexec.so` 或 `/etc/autoexec.sh`（见第 4 步）。

---

## 9. 故障对照

| 现象 | 先查这个 |
| --- | --- |
| **冷启动后长按 MENU 没反应** | ① **蓝牙是不是开着**；② `tools\check_hook.py` 三件套齐不齐；③ 是不是只等了几秒就按了（要等 30–60 s） |
| 浮层出来但只有一档 | `look-manifest.txt` 首行是不是 `ZV3 1 18 <指纹>`（**四段**：版本 / 档数 / 指纹） |
| 画面完全不变 | ① **插着 USB 时本来就不变色**（service mode 挂起取景），拔线再看；② `load.log` 的 `rc=`；③ `/proc/modules` 里有没有 `zvc_fl4` |
| 档位对不上 | 槽位映射：包内 `slot_idx` **0 起始**，内核 `catalog[sel-1]`，浮层发的 r2 = 槽位 **+1** |
| 按钮点不动 | **命中矩形比手指小**：看 `/setting/zvc/v3/touch.log` 的 `z=` 命中统计 |
| 整机卡死 / 黑屏 | 拔电池 10 秒重来，不要连按按键 |
| 脚本报 `REFUSING` | 机身固件不是 2.00 / `39119_05.2021111501`，**停下来，不要强装** |
| 连不上相机 | 拔插 USB 重试 → 检查 Zadig 的 libusb0 是否绑在相机上 → 拔电池冷启动再来 |

---

## 10. 校验下载完整性

仓库里 `dist/` 与 `packages/` 的产物有固定哈希，下载后可以核对：

| 文件 | 字节 | sha256（前 16 位） | md5 |
| --- | --- | --- | --- |
| `dist/a7c-look-v3.so` | 13532 | `34d32881f8069b0b` | `30ed23533224204fab754bad499c327e` |
| `dist/zvc_v3_loader.elf` | 5536 | `eaabe5da4e73a544` | `a685e6d092c780301126691d3fac22d3` |
| `dist/a7c-look-guard.elf` | 17464 | `4d7551fd78628c8e` | `f796c88aea8b27a28d3391d15059fd1d` |
| `dist/req-install.req` | 448 | `5bac94b70233c575` | `8335d838dfaf1db9ba6f8591d84f5030` |
| `dist/req-check.req` | 448 | `13cb14f6b5980b80` | `6bc7955a34a8ea75586640a7100317be` |
| `dist/req-remove.req` | 448 | `88dbd43489336965` | `a9158252484e2512bd181f26ccf4920c` |
| `dist/payload.bin` | 416 | `711ed5f5a33a0b87` | `19525e73b0fccb883616d45c2b64418e` |
| `vendor/zvc_fl4.ko` | 14252 | `cc8bc5de7c0db6a6` | `47955c2aa55bbf4fe9afa04c2661013f` |
| `boot/hook/a6400-autoexec.so` | 45428 | `160971cac5b4a12c` | `c72f7d5b122109c0985675d35deb7bfe` |
| `packages/upstream/default-18-film.bin` | 38832 | `f96ededd6fc2d022` | `9f680424a77fc0099733b8392ff2ad37` |
| `packages/default-18.bin` | 38832 | `9e70f5df021f9f1c` | `363a7e562444facf6531d928d0604552` |

核对：

```powershell
Get-FileHash dist\a7c-look-v3.so -Algorithm SHA256
```

---

## 11. 风险，请先读完这一段

* **救砖通道不在本仓库里，但已经有了。** 作者的免拆机教程：
  [A7C 救砖免拆机教程（小红书）](https://xhslink.cn/o/381FbKLmyik)。
  本仓库没有独立验证过它，动手之前请先读完那篇笔记。
* **只验证过 ILCE-7C / FW 2.00。** 地址硬编码，换固件必死。
* 视觉上"卡死"的现象出现过一次（开机 30 秒内乱按 MENU / 戳屏幕）。拔电池重来。
* 浮层改的是**运行内存**：冻结 `im.elf` 全部线程 → 往代码洞写 payload →
  改写 `libObj` 的 `dlopen` 桩的跳转目标。不改固件镜像、不改开机 ELF，
  冷启动即恢复原状（除了 `/setting/zvc` 和 `/etc` 里那几个文件）。
* 换 `.so` 或换滤镜包**必须冷启动**（拔电池 10 秒真断电），只拨电源开关不复位 SoC。

---

## 12. 许可

整仓 **PolyForm Noncommercial 1.0.0，禁止商用**。上游归属与 `NOTICE` 见
[`NOTICE`](NOTICE)。Sony、α7C、ILCE-7C 是 Sony Corporation 的商标。
