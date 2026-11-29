# 验收记录

只记实测，不写推测。全部在 ILCE-7C / FW 2.00（`39119_05.2021111501`）上完成。

## 一、开机自启（冷启动 → 自动交换 loader）

原始日志：[`evidence/a7c-look-boot.log`](evidence/a7c-look-boot.log)（3,090 B，从相机 `/setting/zvc/` 原样拉回）。

```
GUARD_ADDRS op=2 pid=162 code=0f07b708(1) state=0406a920(1) hook=06632a88 dlopen=04019bb1 dlsym=04019c49
LOADER_STATUS enabled=1 count=0 inflight=0 error=0 module=00000000 attach=0 native=0
REMOVED hook=06632a88 code_restored=1 state_restored=1
FREEZE threads=190 attached=190 resumed=190 result=0 elapsed_ms=1061
PHASE freeze_ms=945 preflight_ms=95 write_ms=3 verify_ms=0 resume_ms=18 total_ms=1061
END result=0 op=2 errno=0
look: installing picker loader
CHECK op=1 pid=162 entry=0f07b709 hook=06632a88 state=0406a920 dlopen=04019bb1 dlsym=04019c49 code_bytes=416 owned_zero_padding=1 pc_clear=1
INSTALLED selection=0 capacity=24 code_readback=1 hook_readback=1 state_readback=1
END result=0 op=1 errno=0
look: swap done uptime=37.70 86.67
```

读法：

- `LOADER_STATUS module=00000000 attach=0` —— film 那套的 loader 装上了但**没有加载任何模块**，所以交换之后它不会抢先。
- `REMOVED code_restored=1 state_restored=1` —— 摘干净了，hook 处回到原厂字节。
- `CHECK code_bytes=416` —— 我们这版 payload 的字节数与 req 里记录的一致。
- `INSTALLED ..._readback=1` ×3 —— 写进去的都读回来对上了。

## 二、浮层挂载与点击

冷启动后：

```bash
cat /proc/162/maps | grep a7c-look
04048000-0404a000 r-xp 00000000 00:0c 1040  /tmp_bt/a7c-look-ui2.so
0404a000-0404b000 r--p 00001000 00:0c 1040  /tmp_bt/a7c-look-ui2.so
0404b000-0404c000 rw-p 00002000 00:0c 1040  /tmp_bt/a7c-look-ui2.so
```

调试字（`base + 0x3550`，32 字节，`<8i`）某次实测：

```
(0, 62, 7, 3, 0, 8680, 8, 0)
 ↑  ↑   ↑  ↑  ↑   ↑    ↑  ↑
 |  |   |  |  |   |    |  └ 失败次数 0
 |  |   |  |  |   |    └──── 成功下发 8 次
 |  |   |  |  |   └───────── tick 8680 次（约 130 s 内，15 ms 限速）
 |  |   |  |  └──────────── 最近 write 的返回值 0 = 内核接受
 |  |   |  └─────────────── 最近下发的槽号 3（中性負片）
 |  |   └────────────────── 高亮行 +1：7
 |  └───────────────────── 触摸事件 62 次
 └──────────────────────── 保留
```

字段定义在 `src/look_ui.c:56` 的 `a7c_look_dbg_v1[8]`，写入点分别在 tick 的触摸分支（`[1][2][3][6][7]`）、`lay_slot()`（`[4]`）和 tick 自增（`[5]`）。

## 三、look 真的改了成像（目视）

- 拔掉 USB（回到实时取景）→ 长按 MENU 出浮层 → 点第 13 行 `Velvia` → **画面当场变**，不再需要任何确认步骤。
- 回到 `關閉 Look（回原廠）` → 画面回到索尼原厂色彩。
- 中途有一版是把 `buf` 当指针传的，`[4]` 一直是 `-22`，画面怎么点都不动——修正成寄存器传参后 `[4]` 变 0，同时也第一次看到了颜色变化。这条对照是本项目最硬的证据：**`[4]` 从 -22 变 0 与画面变化同步发生**。

## 四、出过一次「卡死」

某次冷启动后，相机 LCD 完全僵住、不响应任何按键。成因是开机脚本里的 `remove` 在冻结 190 个线程时 `resume` 没回来（该步耗时历史值 12 ms / 33.8 s / 74 s）。断电重启后同一流程正常完成。

所以：这套东西的**开机自启有低概率把整机 UI 冻住到需要拔电池**。不想承担就把 `remove` 那步从开机流程里去掉（代价是换 loader 要手动），或者干脆只用「手动 RAM 装」这一条路。

## 五、怎么自己复现这些检查

| 检查 | 命令 |
| --- | --- |
| 开机交换有没有跑 | `cat /setting/zvc/a7c-look-boot.log` |
| 模块在不在内存 | `cat /proc/162/maps \| grep a7c-look`（pid 用 `pidof im.elf` 取） |
| 点击有没有到内核 | `tools/a7c_lookctl.py dbg`（看 `[4]` 是否为 0） |
| 目录装上没有 | 槽号 > 0 时 `[4]` 若为 -22，说明 `catalog_count` 为 0，跑 `zvc_all_sel1.elf` |
| 18 档全在 | 浮层翻到第 4 页，能列出 16/17/18 |
