# 开机钩子（boot hook）

这里放的是**已真实开机生效过**的钩子本体，用来让干净机身也能"装一次、永久自启"。

## 链路

```
/etc/ld.so.preload                 一行：/etc/a6400-autoexec.so
        │
        └─ /etc/a6400-autoexec.so   ← 本目录的 a6400-autoexec.so（/etc 路径版）
                │  （由机身自带的 /usr/lib/libAK8975.so 改字节得来，尺寸不变）
                └─ exec /etc/autoexec.sh   ← 仓库 boot/autoexec.sh
                        └─ /setting/zvc/zvc-boot.sh
                                └─ insmod zvc_fl4.ko → 装 18 档目录 → 摘旧 loader → 装本 loader
```

## 文件

| 文件 | 来源 | 大小 | sha256 |
|---|---|---|---|
| `a6400-autoexec.so` | **发布版**：原版字节 + 16 字节等长替换（`/tmp/autoexec.sh` → `/etc/autoexec.sh`） | 45,428 B | `160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883` |
| `upstream/a6400-autoexec.so` | 从实机 `/etc/a6400-autoexec.so` 原样读出（**写死 `/tmp`，仅作溯源**，不要装） | 45,428 B | `f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7` |
| `ld.so.preload` | 单行模板（安装时与机身原有行合并，不覆盖） | 23 B | — |

对照：机身原厂 `/usr/lib/libAK8975.so` 同为 45,428 B，sha256 `286e6848…`——钩子就是它的改字节副本，尺寸不变。

### 为什么改成 `/etc`

干净机身实测：冷启动 500 秒内 `autoexec.log` 零记录，插 USB 约 2 秒才冒出两条 `uptime=511.78/511.79`。原因是会 exec 的进程都跑在 `/etc` 挂载之后、`/tmp` 挂载之前，钩子 `access("/tmp/autoexec.sh")` 失败就静默 `return`，之后整轮开机没有新进程可挂，永远等不到第二次机会。`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一 inode 但挂载顺序不同，所以路径改成 `/etc` 即可，代码零改动。

## 装 / 停 / 复现

```bash
python tools/install_hook_fileonly.py   # 装钩子三件套：备份 → 写 .so + autoexec.sh → 合并 preload → 读回校验
python tools/check_hook.py              # 只读体检：三件套齐不齐、钩子是 /etc 版还是 /tmp 版
python tools/patch_boot_hook.py         # 从 upstream 原版字节重新生成发布版（幂等，会断言哈希）
python tools/remove_hook_fileonly.py    # 回原厂开机行为（清空 preload，可逆）
```

> V3 没有顶层 `install.py`（那是 V2 的）。V3 的装机是**两段式**：
> 先 `tools/install_hook_fileonly.py` 装钩子，再 `tools/deploy_v3_full.py`
> 写 V3 本体——**相机每次 service 会话结束就退出 USB，两步之间要重新插一次线**。
> 完整流程见仓库根目录的 `INSTALL.md`。

## 蓝牙要开着

钩子的构造函数要等到**有进程被 exec** 才会被调用。α7C 开机早期会 exec 的进程里，
**蓝牙守护进程 `bsa_server` 是最早的一批**。蓝牙关着 → 这个触发点没了 →
钩子可能整轮开机都等不到 → **开机不自启**（长按 MENU 没反应，插一次 USB 反而
"撞"出来）。

**装完每次冷启动前，确认机身蓝牙是开着的**（`MENU` → `网络` → `蓝牙功能` → 开）。

> 别误会：A7C-000（干净机身不自启）的真正根因**不是**蓝牙——社区实测记录里
> `pidof bsa_server=694`，蓝牙当时是开着的；根因是钩子路径写死 `/tmp`，
> 而 `/etc` 比 `/tmp` 先挂载。v2.2.1 起改成 `/etc/autoexec.sh` 之后这条路已经修好。
> 蓝牙这条是**预防性要求**：保证开机早期一定有一个可挂的进程。

## 四条硬注意事项

1. **`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一个 inode**（实机已验证：两个路径读出的 sha256 完全相同）。**绝不要 `rm /tmp/a6400-autoexec.so`**，那会把 `/etc/a6400-autoexec.so` 一起删掉。
2. **`/etc/autoexec.sh` 是普通文件，不在这个同 inode 里**；删了它 = 钩子 exec 不到东西 = 开机不再自启。清理时别顺手删。
3. **停用请改 preload，不要删 .so**：清空 `/etc/ld.so.preload` 即可回到原厂开机行为，且可逆。
4. **写坏 `/etc` 属于普通重启救不回来**。所以安装器强制先把机身原文件备份到 `/setting/zvc/hook-backup/`（同时留一份到仓库 `backups/hook/`），写入后逐字节读回比对，不一致就立即停止。

## 许可

`a6400-autoexec.so` 源自 [PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)（PolyForm Noncommercial 1.0.0），经其 `tools/build_autoexec_hook.py` 从机身 `libAK8975.so` 生成。

> Required Notice: Copyright 2026 A6400 Extra-Menu contributors.

**禁止商用**，详见仓库根 `NOTICE`。
