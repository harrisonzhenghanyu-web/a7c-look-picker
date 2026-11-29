# CHANGELOG

## v0.1.1 — 2026-11-30

让「下载仓库 → 一条命令装完」成立：把此前刻意排除的安装件全部收进仓库。

**新增**

- `vendor/`：`zvc_fl4.ko`（α7C 成像侧内核模块，移植自 dino2048，MIT）、`zvc_all_sel1.elf`（18 档曲线加载器）、`a7c-look-guard.elf`（RAM loader 注入器，与 A6400 Extra-Menu 发布包逐字节相同）、`vendor/README.md`（来源、授权、哈希）。
- `install.py`：一键安装。传 8 个文件 → `check` 只读自检（`code_bytes=416` + 三个硬编码地址）→ `install`（`hook_readback=1`）→ 备份原厂脚本并挂自启。任一判据不符即中止。支持 `--dry-run` / `--status` / `--no-autostart`。
- `.gitignore`（此前线上仓库缺此文件）。

**变更**

- `NOTICE`：改写上游二、上游一的措辞——原本写「本倉庫不含該模組」，现明确 `vendor/zvc_fl4.ko` 即为该移植件、依 MIT 转授；guard 注明随 `vendor/` 分发且未修改。
- `README`：安装段从「三件事」改为一条命令，补三层结构表与完整性校验；`发到 GitHub` 段替换为「校验下载完整性」。
- `docs/02`、`docs/03`：产物位置由「去上游拿」改为本仓库 `vendor/`，并补一键安装入口。

## v0.1.0 — 2026-11-29

首个可用版本，ILCE-7C / FW 2.00 实机验证。

**新增**

- 原生浮层 LOOK 选择器：长按 MENU 2000 ms 唤出，4 页 × 5 行共 18 档，末页带「關閉 Look（回原廠）」。
- 底部三颗按钮：`Look 開/關`、`關閉`（只关浮层）、`下頁`。
- 点行 → `svc #0` 直接下发 `FD_APPLY(0x7E5D)`，`r1 = NEUTRAL`、`r2 = 槽号`，即时生效。
- 心跳用 Sony 原生 `onAnimate`（vtable[34]），15 ms 限速。
- 开机自启脚本：等 film runtime `phase=daemon` → 用它的 payload 摘掉它的 loader → 装我们的。
- `tools/a7c_lookctl.py`：status / upload / check / install / remove / dbg / pull / shell。
- `dist/`：本版可部署产物 + sha256，与仓库源码构建结果逐字节一致（已验证复现）。

**已知问题**

- 换 `.so` 必须冷启动；同路径二次 `dlopen` 不重载。
- 开机后必须轻触屏幕一次，模块才会挂载（payload 只挂在 `dlopen` 桩上）。
- 开机交换阶段有低概率把整机 UI 冻住（`remove` 的 resume 耗时 12 ms–74 s 波动）。实测出现过 1 次，断电恢复。
- 插着 USB（service mode）看不到颜色变化，必须拔线。
- 无救砖通道。

**走过的死路（不进仓库，只留结论）**

- `viewUnified2.so` 原生菜单 v14 → v21 共 21 版：插行、换 `st_value`、改索引、改 `.uxc` 字符串标签，全部无效果；且菜单页不显示实时取景，方向本身不成立。
- 第一版 `FD_APPLY` 用 `syscall(SYS_write, 0x7E5D, &req, 12)` 指针传参，被内核静默丢弃（`-22`），画面不动。
