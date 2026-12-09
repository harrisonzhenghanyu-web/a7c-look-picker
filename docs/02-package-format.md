# 滤镜包格式与机身文件布局

## 一、ZVLOOK01 v1（外部滤镜包）

包就是上游 `ZV-E10-Custom-LUT` 用的 `ZVLOOK01` v1 格式——**没有另造格式**，
这样上游的包、参考项目的包、我们自己从 V2 ELF 提取的包，是同一种东西。

### 文件头（20 字节，小端）

| 偏移 | 字段 | 值 |
| --- | --- | --- |
| 0 | magic | `"ZVLOOK01"`（8 字节） |
| 8 | version | u32 = 1 |
| 12 | count | u32 = 1..18 |
| 16 | rec_size | u32 = 2156 |

### 记录（2156 字节 × count）

| 偏移 | 字段 | 说明 |
| --- | --- | --- |
| 0 | id | 32 字节 UTF-8，NUL 补齐，稳定标识 |
| 32 | name | 64 字节 UTF-8，NUL 补齐，机内显示名 |
| 96 | revision | u32 |
| 100 | flags | u32，bit0 = 有 grid（其余位必须为 0） |
| 104 | reserved | u32 = 0 |
| 108 | reserved | u32 = 0xA00 |
| 112 | matrix | int16[9]，3×3 色彩矩阵，±4096 |
| 130 | pad | 2 字节，必须为 0 |
| 132 | coef | int16[8]，前 4 个 −256..255，后 4 个 0..255 |
| 148 | gamma96 | u32[96]，10-bit，必须单调不减 |
| 532 | grid405 | u32[405]，每格三个 7 bit 通道，分别在 **bit 0-6 / 8-14 / 16-22**（掩码 `0x007F7F7F`：bit 7、15 及 23 以上不用，三通道并非连续） |
| 2152 | rec_crc32 | u32，IEEE CRC32 over rec[0:2152] |

### 文件尾

| 偏移 | 字段 |
| --- | --- |
| len-4 | file_crc32，IEEE CRC32 over 整个文件（除最后 4 字节） |

> ⚠️ **file_crc32 是"布局封条"，不是内容指纹。** 每条记录尾部都带自己的 CRC32 字段，
> 而"把消息自己的 CRC 追加在消息后面"会让消息在运行中的 CRC 里自相抵消，
> 于是文件级 CRC 只剩头部的贡献：**同一档数的包，文件 CRC 必然相同**
> （12 档一律 `0xf53dfec8`，18 档一律 `0x5c6715ff`，与曲线无关）。
> 实测与原理见 [`docs/05-upstream-looks.md`](05-upstream-looks.md) 第六节。
>
> 所以**目录身份用内容指纹**：
>
> ```
> fingerprint = CRC32( 文件头 20 B || 每条记录的载荷 2152 B（不含记录自身 CRC 字段) )
> ```
>
> 主机与机身算同一份源码（`src/pkg_digest.h`），单测见 `tests/test_pkg_digest.c`。

### 和内核包（2048 B）的换算

包记录与内核包的**填充位位置不同**，必须逐字段搬，不能整段 memcpy：

| 内核包 | 内容 | 包记录 |
| --- | --- | --- |
| [0:4] | slot_idx（**0 起始**） | — |
| [4:8] | grid_enabled | [100] flags bit0 |
| [8:26] | matrix | [112:130] |
| [26:42] | coef | [132:148] |
| [42:44] | pad = 0 | [130:132] |
| [44:428] | gamma96 | [148:532] |
| [428:2048] | grid1620 | [532:2152] |

`tools/v3_package.py` 里 `record_to_packet()` / `packet_to_record()` 就是干这件事。

### v2 / coef24 的包

上游从 v0.3.0 起把默认包换成 `default-18-film`，记录长度变成 2204（尾部多 48 字节
`coef24`），**v1 内核不收**（内核会回 `-93`）。V3 只认 2156 的记录，
`tools/v3_package.py` 遇到 2204 会明确报错而不是悄悄降级。

**要收上游 v2 包，必须先转换**：

```bash
python tools/v3_package.py from-v2 <上游 .bin> packages/upstream/<名字>.bin
```

转换规则（两条分支都有上游自己的数据逐字节背书）、验证数据与已知损失
（丢掉两组动态色度修正）见 [`docs/05-upstream-looks.md`](05-upstream-looks.md)。

## 二、清单（装载器 → 浮层）

装载器加载成功后写两份：

* `/tmp_bt/a7c-v3/manifest.txt`（内存盘，冷启动清空）
* `/setting/zvc/look-manifest.txt`（闪存，主机可回读）

格式：

```
ZV3 1 <count> <digest8>
0 <id> <name>
1 <id> <name>
...
```

行里的 `<index>` 是 0 起始的槽下标，`id` 与 `name` 来自包记录。
浮层按这个顺序显示，档名**不再编译进 .so**。

`<digest8>` 是**内容指纹**（8 位十六进制），不是文件 CRC —— 见上文"布局封条"。
主机侧用 `python tools/v3_package.py manifest <包>` 打印的就是这一行，
机身写出的必须与它逐字一致。

## 三、机身文件布局

```
/setting/zvc/
  zvc_fl4.ko            内核模块（v1，V2 实机验证过的那个）
  zvc_v3_loader         运行时装载器（静态 ARM，无 libc）
  a7c-look-v3.so        浮层（冷启动时复制到 /tmp_bt）
  a7c-look-check.req    guard 请求：只读自检
  a7c-look-install.req  guard 请求：装载 loader
  a7c-look-remove.req   guard 请求：卸载 loader
  look-package.bin      外部滤镜包（ZVLOOK01）← 想换滤镜就换这个
  active                一行：装载器该读哪个包
  zvc-boot.sh           开机链
  look-manifest.txt     装载器写的清单
  look-strength.txt     按档强度记忆（浮层写）
  load.log              装载器日志（每次开机追加一行）
  look-touch.log        触摸轨迹诊断（上限 240 行）
  zvc-boot.log          开机链日志
  a7c-look-boot.log     loader 换手日志
```

**为什么是扁平结构**：装机走 FileControl（服务终端握手在本机永远失败），
这条通道不能建目录。扁平结构 + 一个 `active` 指针文件就够用了；
真要目录，开机脚本（以 root 跑）自己 mkdir 即可。

`active` 的内容示例：

```
/setting/zvc/look-package.bin
```

## 四、SD 卡导入（下一步）

协议已经就位，装载器读的是"一个路径"，所以卡上的包和闪存上的包没有区别：

```
/setting/zvc/active  →  /media/sdcard/ZVC/my-pack.bin
```

要做的事：

1. 读卡（不能假设普通 Linux 路径能读到卡：需要核验 `libInfraFsys.so` 桥接 ABI、
   只读访问、8.3 短名、FAT32/exFAT、大文件选项）
2. 扫目录、列出候选包
3. 选一个 → 跑装载器（校验 + 灌目录 + 写清单）

**已知的拦路虎**（来自参考项目的实测记录，不是猜测）：
内核目录一旦提交就被封（`catalog_count || catalog_empty` → `-16`），
运行中换包需要内核的 hot-bank 机制（`ZVC_CATALOG_HOT_*`），
而那套机制的 v1 内核分支没有验证过。所以第一阶段的换包靠**冷启动**。

## 五、主机侧工具

```bash
# 检查一个包
python tools/v3_package.py inspect packages/default-18.bin

# 看装载器会写出什么清单
python tools/v3_package.py manifest packages/default-18.bin

# 从 V2 那个生成 ELF 里提取曲线做成包
python tools/v3_package.py from-elf <zvc_all_sel1.default-18.elf> out.bin \
    --names packages/names-default-18.tsv

# 把上游 ZVLOOK01 v1 包重新包装（改档名等）
python tools/v3_package.py from-bundle <upstream>.bin out.bin

# 把上游 ZVLOOK01 v2（24 项色度）包转成本机 v1 内核认的格式
python tools/v3_package.py from-v2 <upstream-v2>.bin packages/upstream/<名字>.bin

# 列出可装的包 / 指定装哪个包
python tools/deploy_v3.py --list
python tools/deploy_v3.py --package packages/upstream/fuji-complete-12.bin
```
