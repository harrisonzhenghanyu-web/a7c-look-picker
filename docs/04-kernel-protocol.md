# 内核协议：`zvc_fl4_a7c.ko`

这份文档只写「用户态怎么跟模块说话」，源码在 [ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT) 的 `fl4_kmod/`。α7C 侧的模块是它的移植版（`control()` 在 `module_fl4.c:334–390`）。

## 一、七个 ioctl

模块不用 `ioctl(fd, cmd, ptr)` 那套，而是把 **FD 编号直接当 `cmd`**，靠 `control()` 里的 `switch` 分派：

| 常量 | 值 | 语义 |
| --- | --- | --- |
| `FD_SEL` | `0x7E57` | 读当前 sel（槽号） |
| `FD_MASK` | `0x7E58` | 读/写生效掩码 |
| `FD_STAT` | `0x7E59` | 读状态 |
| `FD_ADJ` | `0x7E5A` | 设「打包的调整字」 |
| `FD_TONE` | `0x7E5B` | 设影调参数 |
| `FD_LOAD` | `0x7E5C` | 装一档 look 的曲线数据，**要 `CAP_SYS_ADMIN`** |
| `FD_APPLY` | `0x7E5D` | **应用：调整字 + 槽号** |
| `FD_CATALOG` | `0x7E5E` | 提交整数目录，**要 `CAP_SYS_ADMIN`** |

`CAP_SYS_ADMIN` 的门是自己判的（`fn_capable(21)`）。相机 shell 是 root，所以 `zvc_all_sel1.elf` 能过；普通用户态进程过不了。

## 二、`FD_APPLY` 的寄存器陷阱（本项目踩得最狠的一次）

`control()` 里写的是：

```c
packed = (uint32_t)(uintptr_t)buf;   /* 即 r1 */
count  = (uint32_t)count;            /* 即 r2 = 槽号 */
case ZVC_FD_APPLY:
    if (packed >> 28 || count > catalog_count) return -22;
```

**它把 `buf` 当值用，不 dereference。** 也就是说你写的不是「一个结构体缓冲区」，而是「把两个整数塞进系统调用的第 2、3 个参数寄存器」。

所以这样写是错的：

```c
uint32_t req[3] = {0x7E5D, NEUTRAL, slot};
syscall(SYS_write, 0x7E5D, req, 12);    /* r1 = 栈上指针 → 高位非零 → packed>>28 != 0 → -22 */
```

返回 `-22`（`EINVAL`），而且**没有任何日志**，画面就是不动。正确写法是直接布寄存器：

```c
register uint32_t r0 __asm__("r0") = 0x7E5Du;      /* FD_APPLY */
register uint32_t r1 __asm__("r1") = NEUTRAL;     /* 打包的调整字 */
register uint32_t r2 __asm__("r2") = slot;        /* 槽号，0 = 关 */
register uint32_t r7 __asm__("r7") = 4u;          /* __NR_write */
__asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
```

`svc` 之后 `r0` 就是返回值：`0` = 内核接受，`-22` = 被丢。浮层把 `r0` 抄进调试字 `[4]`，所以现场能直接看出是不是被丢。

这个坑的教训：**a7C 的模块里，`write` 的 `buf` 参数是值不是指针。** 早期 `analyzers/build_sel_elf.py` 里那段汇编就是蓝本。

## 三、调整字 `NEUTRAL`

```c
#define NEUTRAL (9u | (9u << 5) | (9u << 10) | (9u << 15) | (0u << 20) | (10u << 24))
```

即 `zvc_pack_adjust(contrast=0, saturation=0, highlight=0, shadow=0, fade=0, strength10=10)` 的结果。字段依次占 5/5/5/5/4/8 位。

- 全 0 = 不动索尼原本的成像，只让 look 曲线起作用的「中性」组合。
- `strength10` 必须落在 **1..10**（`zvc_adjust_valid` 卡这个），所以低位那 8 位给 10，不是 0。
- `packed >> 28` 必须为 0 —— 这也是为什么指针传参会被拒。

## 四、目录为什么必须由用户态灌

模块**没有任何文件读取逻辑**。18 档 look 的曲线数据不在 `.ko` 里，是开机时由 `zvc_all_sel1.elf` 用 `FD_LOAD` 一档一档写进去、再 `FD_CATALOG` 提交整数目录的。

后果：

- 模块 attach 时如果 `catalog_count == 0`，**它不会自己去灌**，你选任何槽都会 `-22`。
- 所以 `zvc-boot.sh` 第 9 行必须跑 `zvc_all_sel1.elf`（它同时把 sel 设成 1），第 12 行跑 `zvc_sel0.elf` 把 sel 归 0 关掉。
- `capacity=24` 是 loader 状态字里的槽位上限；模块实际可见槽是 `ZVC_VISIBLE_LOOKS=18`。

## 五、槽位表

`slot N` 对应浮层列表第 `N-1` 项：

```
1 zv1m2-st     2 zv1m2-pt     3 zv1m2-nt     4 zv1m2-fl
5 sony-fl2     6 sony-fl3     7 zv1m2-in     8 zv1m2-sh
9 ClassicChrome   10 ClassicNeg   11 NostalgicNeg   12 Astia
13 Velvia         14 ProNegHi     15 ProNegStd     16 Provia
17 GR_Positive    18 GR_Negative
0 = 关闭
```

槽名和序号是**上游给的**，浮层只负责显示中文别名（`冷調標準`、`通透人像`……）和把点击映射回槽号。

## 六、为什么插着 USB 看不到效果

service mode 下实时取景挂起，模块的采样点不跑，所以 `FD_APPLY` 虽然返回 0、内部状态也变了，但没有一帧画面经过它。**拔线**之后取景恢复，立刻显出来。这不是 bug，验证时必须拔线。

## 七、独立验证 look 是否真的生效

不依赖浮层，直接用现成 ELF：

```bash
# 装目录 + sel 1（模块要能过 CAP_SYS_ADMIN）
/setting/zvc/zvc_all_sel1.elf
# 单档，例如 13 = Velvia / 0 = 关
/tmp/zvc_sel13.elf      # 由 host 上传的 build_sel_elf.py 产物
```

如果 `zvc_all_sel1.elf` 之后浮层选档仍然 `-22`，说明目录没装上（`catalog_count` 还是 0），不是浮层的问题。
