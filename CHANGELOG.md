# CHANGELOG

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
