# 上游滤镜移植（ZV-E10-Custom-LUT → A7C V3）

本文记录把上游 `dino2048/ZV-E10-Custom-LUT` 的预置滤镜包移植到本机
（ILCE-7C / FW 2.00）的过程、转换规则、验证数据与**已知损失**。
换包的操作步骤见第七节；授权边界见第八节。

## 一、来源

| 项 | 值 |
| --- | --- |
| 上游仓库 | <https://github.com/dino2048/ZV-E10-Custom-LUT> |
| 上游许可 | 项目代码 **GPL-3.0**；上游自述「第三方滤镜数据适用各自的条款」 |
| 目标机型 | 上游是 **ZV-E10（固件 2.02/2.03）**；本项目是 **ILCE-7C / FW 2.00** |
| 取用文件 | 上游发布件 `looks/bundles/*.bin`（v0.3.0 与 v0.3.2 两代） |
| 取用日期 | 2026-12-05 |

上游发布件（下载件 SHA-256）：

| 文件 | 字节 | 版本 / 档数 / 记录长度 | SHA-256 |
| --- | --- | --- | --- |
| `default-18-v022.bin` | 38832 | v1 / 18 档 / rec 2156 | `abf3ed6a4b7782c868f46ff52cedcae5fd1e7b3ec52614d0a990158c29f96c3a` |
| `fuji-rfcex-12-v022.bin` | 25896 | v1 / 12 档 / rec 2156 | `8a71838f68fc9b69922213906e0de8635283a6bfd343b1a372fb67ee8efe92e3` |
| `fuji-complete-12-v030.bin` | 26472 | v2 / 12 档 / rec 2204 | `940754cea843900095180fed2f623d1bf29532bdc653d21e7289ed4a4c54053a` |
| `fuji-complete-12-v032.bin` | 26472 | v2 / 12 档 / rec 2204 | `d394e4b344ccf773d706650f0b0923cb301d87ae08686d576184ca2bdab009b3` |
| `default-18-film-v032.bin` | 39696 | v2 / 18 档 / rec 2204 | `80a8a900103628f909f3206705f19f08e30fc0ffe60d72c73f86a409b8a994a8` |
| `sony-complete-10-v032.bin` | 22064 | v2 / 10 档 / rec 2204 | `df716fa78374062e089a077ddee01f2643f9018ec3556adf2f10cb0474278d03` |
| `kodak-film-14-v032.bin` | 30880 | v2 / 14 档 / rec 2204 | `b33330e34d6149fd636ab13f1f855940bcc0728ba101fae21e40537c83029019` |
| `leica-looks-12-v032.bin` | 26472 | v2 / 12 档 / rec 2204 | `d73eeb747c25c8c538154c4e453461fb6e94e3a26ca2f166531ec4c834c0fc86` |
| `ricoh-gr3-6-v032.bin` | 13248 | v2 / 6 档 / rec 2204 | `cf291a7caec93055de8f4bbb6e00c41ab1f1cf6761e3e975a82c2e4a119712f6` |

**更早的三代发布件**（2026-12-07 补取，用于追查曲线血统；`v0.2.1` 的两个 bundle 与
`v0.2.2` 逐字节相同，所以只列一次）：

| 文件 | 字节 | 版本 / 档数 / 记录长度 | SHA-256 |
| --- | --- | --- | --- |
| `v0.1.0/looks/bundles/default-18.bin` | 38832 | v1 / 18 档 / rec 2156 | `10324993f97fbacf9772739eb8afb8ac84bbd7f244bb5510ac8b588d3d13484f` |
| `v0.2.0/looks/bundles/default-18.bin` | 38832 | v1 / 18 档 / rec 2156 | `e42771174752d1acb55c61444ac401e6d3a00a2b8d710c8ac1c2df604f3bec17` |
| `v0.2.0/looks/bundles/fuji-rfcex-12.bin` | 25896 | v1 / 12 档 / rec 2156 | `a1fed119a85e26b14bdfd1204a9c828d5ee3e4b6c465b4c6fb2c1c54cc5132cf` |

## 二、为什么不能直接用

| | 本机 v1 内核 | 上游 v0.3.x |
| --- | --- | --- |
| 记录长度 | 2156 B | 2204 B |
| 静态色度 | 8 项 `coef[8]` | 24 项 `coef24`（8 基础 + 2 组动态修正） |
| 内核路径 | `zvc_fl4.ko`（`ZVC_ENABLE_DYNAMIC_CHROMA=0`） | v2 路径（需要另一套内核） |

上游从 v0.3.0 起改用 24 项动态色度，**与 v0.2.x 及更早的 8 项包互不通用**
（上游 README 原话）。本机内核只吃 2048 B 槽位（`ZvcLookSlotPacket`），
2204 B 的包连记录长度都对不上，**必须转换后才能灌进内核**。

## 三、转换规则

上游的编码在 `tools/zve10_look_schema.py`：

* `REFERENCE_T = [-32]*4 + [128]*4`
* `static_coef24(effective) = [effective[i] - T[i]] + [0]*16`，逆运算即
  **`effective = base24 + REFERENCE_T`**
* `pack_recipe_entry(version=2)` 会把记录里的旧 8 项 `coef` 字段写成 16 个 0

于是 v2 记录还原成 v1 的 8 项静态色度有两个来源：

1. **记录自带非零旧 `coef8` 字段**（内置档 FL/FL2/FL3/IN/PT/ST/NT/VV/VV2/SH）
   → 直接采用该字段。它是上游自己留在记录里的 v1 系数。
2. **旧 `coef8` 字段全零**（v0.3.x 重新拟合的档）
   → `coef8 = base24[0:8] + REFERENCE_T`

两条分支的其余字段（矩阵、96 点 Gamma、5×9×9 网格、调整默认值）原样保留，
记录 CRC 与文件 CRC 全部重算。

转换器：`tools/v3_package.py from-v2 <上游包> <输出>`

一键取件（按发布 tag 下载 + 校验 SHA-256 + 转换）：

```
python tools/fetch_upstream_looks.py            # 全部包
python tools/fetch_upstream_looks.py --list     # 只看清单
```

## 四、转换结果怎么验的

上游自己的数据同时提供了两个方向的交叉验证：

| 验证 | 基准 | 结果 |
| --- | --- | --- |
| 富士包（重训分支） | 上游 v0.2.2 `fuji-rfcex-12-v022.bin` | 转换后 **coef8 / matrix / gamma96 / grid 12/12 逐字节相同**（仅档名字段不同：`Classic Chrome` vs `ClassicChrome`） |
| 内置档 FL / PT / ST（保留分支） | 本机真机验证过的 `packages/default-18.bin`（这 8 档索尼内置档与上游 v0.1.0 / v0.2.0 / v0.2.2 的 `default-18` 四个字段组逐字节相同，见下节） | 转换后 **coef8 逐字节相同**，matrix / gamma96 / grid / adjust 也全部相同 |
| 内置档 IN / NT / SH / FL2 / FL3 | 同上 | **不同**：上游在 v0.3.x 重新拟合过这几档（矩阵与 Gamma 都变了），换用 v0.3.2 包后这几档的画面与旧包不同 —— 这是上游的改动，不是转换误差 |
| 富士包 v0.3.0 → v0.3.2 | 同包旧版 | 12 档里 8 档被重训（矩阵/Gamma/网格都变），另 4 档因配方重训而不同 |

也就是说：**保留分支已被上游自己的内置档逐字节证实**（FL/PT/ST 三档转换后与
真机验证过的包完全一样），**重训分支已被上游的旧版富士包逐字节证实**。

> ⚠️ **订正（2026-12-07）**：本节早先把 `packages/default-18.bin` 整包称作
> 「与上游 v0.2.2 `default-18` 逐字节相同」——**这句话对 8 档富士不成立**。
> 逐字段复算后的事实是：那 8 档的 matrix / coef / gamma96 与上游 v0.2.2 相同，
> 但 **grid405 用的是上游 v0.2.0 那一代**。详见下一节。

### 四之二、网格血统：上游在 v0.2.0 → v0.2.1 之间换过 8 档富士的 3D LUT

**逐字段复算的结果**（字段组：matrix / coef / gamma96 / grid405）：

| 我们的包 | 档 | 逐字节相同的上游世代 |
| --- | --- | --- |
| `packages/default-18.bin`（V2 真机验证过） | ST / PT / NT / FL / FL2 / FL3 / IN / SH | v0.1.0、v0.2.0、v0.2.2 的 `default-18`（上游从未改过这 8 档） |
| 同上 | 富士 CC / NC / NN / Astia / Velvia / ProNegHi / ProNegStd / Provia | **v0.2.0** 的 `default-18` 与 `fuji-rfcex-12`（v0.2.2 起只有前三组相同，grid 全变） |
| 同上 | GR 正片 / GR 负片 | v0.2.2 的 `GR_Positive` / `GR_Negative` |
| `packages/upstream/default-18-film.bin`（机身当前激活） | 全部 18 档 | v0.3.2 `default-18-film`（上游 v0.3.2 原件逐字段一致） |

**网格差异的量级与性质**（以 8 档富士为例）：

* 逐格 7 bit 通道平均 \|Δ\| ≈ **30**（满量程 127），最大 127；
* 不是量化误差、**不是轴序置换**（点阵形状 5×9×9 / 9×9×5 / 9×5×9 × 尺寸相容的轴映射 × 通道换序，12 种组合全部不匹配）、
  **也不是混档**（与任何上游 look 的网格最多只有 8/405 格相同）；
* 结论：是**另一套 3D LUT**。

**后果，以及一个至今没有真机证据的未验证项**：

* 机身现在跑的是上游 **v0.2.1+ 的新网格**；真机验证过的参考（`packages/default-18.bin`
  与 `docs/images/demo-family.jpg` 全家福）用的是 **v0.2.0 的旧网格**。
* 机身这 18 档里，**只有 3 档能做成单变量 A/B**：**富士 CC / 富士 NC / 富士 NN** ——
  它们的 matrix / coef / gamma96 与旧包**完全相同**，**只有 grid405 不同**。
  装两个包、拍同一张色版，差值就是 3D LUT 单独贡献的颜色变化。
  两个包都已经在机身 `packs/` 里（`default-18.bin` 与 `default-18-film.bin`），
  换包 = 改指针 + 冷启动。
* 其余 15 档没有单变量对照：机身里就是上游 v0.3.2 的数据；FL2 / FL3 / IN 相对旧包
  连 matrix / coef / gamma 都改了（上游重训）。
* ✅ **「上游的 3D LUT 在 α7C 内核上是否正确」—— 2026-12-07 已有真机证据**：
  18 档逐档实拍色版后，把**包内 matrix 三行的和**（决定中性灰的冷暖方向）与
  **实拍中性灰方向**对齐：**12 个 matrix 非中性的档里 10 个主导偏色通道一致**，
  其余 2 个的三通道差 ≤2%（测量噪声内），**没有任何一档与包内数据方向相反**；
  偏置幅度被 gamma96 压缩到约一半（CineStill 800T：矩阵 +35.4% → 实测 +15.9%）。
  若内核读反了网格通道序，所有带网格的档会朝同一方向偏色 —— 实测逐档不同，
  所以**通道序与应用方式正确**。剩下的只是新网格与旧网格哪个更合口味的**保真度**问题。
  逐档数字与第一轮调整表属内部校对记录，不随本仓分发。

复算方法（主机侧，全离线）：

```
python tools/proof_color.py verify packages/upstream/default-18-film.bin <上游 v0.3.2 原件>
python tools/proof_color.py diff   packages/default-18.bin packages/upstream/default-18-film.bin
```

## 五、丢掉了什么：两组动态色度

v2 记录的 `coef24[8:24]` 是两组**动态修正**（随白平衡 / 光照 / 参数变化而偏移的
色度响应）。v1 内核没有这 24 项的槽位，**这两组修正无法移植**，本次转换一律丢弃。

被丢弃的修正幅度（各包内 `max |Δ|`）：

| 包 | 最大幅度 | 说明 |
| --- | --- | --- |
| `sony-complete-10` | 123（FL2） | 内置档改用动态色度最多 |
| `default-18-film` | 123（FL2）／77（FL） | 同上 |
| `fuji-complete-12` / `kodak-film-14` / `leica-looks-12` / `ricoh-gr3-6` | 69 | 自训彩色档统一用原厂 Standard 的两组修正 |
| 黑白档（Acros / Tri-X / T-Max / Monotone 等） | 0 | 本身不带动态修正 |

**后果**：转换后的包只有静态基色度。换白平衡、换光源或调参数时，色彩响应
不会像上游 v0.3.x 那样跟随变化，个别档在不同白平衡下的偏差会比上游明显。
这是本次移植**唯一无法消除的损失**，也是「上游的包不能直接给 8 项内核用」的根因。

## 六、文件级 CRC 的真相（换包时别踩这个坑）

ZVLOOK01 文件尾部的 CRC32 **不是内容指纹，是布局封条**。

原因：每条记录尾部都带自己的 CRC32 字段，而「把消息自己的 CRC 追加在消息后面」
会让消息在运行中的 CRC 里自相抵消，于是整个文件体的 CRC 只剩头部的贡献 ——
**同一个头（magic / 版本 / 档数 / 记录长度）的包，文件 CRC 必然相同**。

实测（sha256 互不相同的包，文件 CRC 相同）：

| 档数 | 文件 CRC32 | 说明 |
| --- | --- | --- |
| 12 档 v1 | `0xf53dfec8` | 上游 v0.2.2 富士包、我们转的富士包、我们转的徕卡包**内容完全不同**，CRC 相同 |
| 18 档 v1 | `0x5c6715ff` | 我们的 `default-18.bin`、上游 v0.2.2 同名包、我们转的 `default-18-film.bin` 三者同 CRC |
| 6 / 10 / 14 档 v1 | `0xf8632846` / `0x6ac5fd22` / `0x92196c02` | 随档数变化，与内容无关 |

旁证：`crc32(整个文件含尾部)` 对所有包恒为 `0x2144df1c`，正是 CRC 自抵消的经典残留值。

**影响**：内核把 `FD_CATALOG` 的 digest 记作「当前目录的身份」，装载器也把它写进
`load.log` 与 manifest。若沿用文件 CRC，换包之后 `load.log` 无法区分同档数的两个包，
`ZVC_CATALOG_MATCH` 也会误判。

**处置**：文件 CRC 仍按格式原样校验（存值必须等于算值，记录级 CRC 也照查），
但**目录身份令牌改用内容指纹**：

```
fingerprint = CRC32( 文件头 20 B  || 每条记录的载荷 2152 B（不含记录自身 CRC 字段) )
```

主机与机身算的是同一份源码（`src/pkg_digest.h`），并有单测钉住
（`tests/test_pkg_digest.c`：10 项检查，含 CRC 标准向量与「同头不同内容」的回归）。

| 包 | 档数 | 文件 CRC（布局封条） | 内容指纹（目录身份） |
| --- | --- | --- | --- |
| `packages/default-18.bin` | 18 | `0x5c6715ff` | `0xcf68f2d0` |
| `packages/upstream/default-18-film.bin` | 18 | `0x5c6715ff` | `0xc58dd4af` |
| `packages/upstream/fuji-complete-12.bin` | 12 | `0xf53dfec8` | `0x64c61c47` |
| `packages/upstream/kodak-film-14.bin` | 14 | `0x92196c02` | `0x6f29518d` |
| `packages/upstream/leica-looks-12.bin` | 12 | `0xf53dfec8` | `0x45a168b9` |
| `packages/upstream/ricoh-gr3-6.bin` | 6 | `0xf8632846` | `0x2f9c4385` |
| `packages/upstream/sony-complete-10.bin` | 10 | `0x6ac5fd22` | `0x588a57c6` |

## 七、怎么换包

1. 主机选包：`python tools/deploy_v3.py --list` 列出全部可用包，
   `--package packages/upstream/fuji-complete-12.bin` 指定其中一个。
   不带参数时用 `packages/default-18.bin`。
2. 包一律传到机身 `/setting/zvc/look-package.bin`，`/setting/zvc/active` 指向它；
   启动脚本与指针因此不需要改。
3. **必须冷启动**（拔电池 10 s）。内核的目录在提交后就被封
   （`catalog_control` 里 `catalog_count || catalog_empty` 直接返回 `-16`），
   换包不是热切换 —— 上游那套 SD 卡热导入是 ZV-E10 的原生菜单功能，本机没有。
4. 起来后看 `/setting/zvc/load.log` 最后一行：
   ```
   v3 pkg=/setting/zvc/look-package.bin count=12 digest=64c61c47 fcrc=f53dfec8 rc=0
   ```
   `digest` 是内容指纹，`fcrc` 是文件 CRC（布局封条）。主机侧预期的指纹用
   `python tools/v3_package.py manifest <包>` 打印，两边必须一致。
5. 档名清单在 `/setting/zvc/look-manifest.txt`，首行 `ZV3 1 <档数> <指纹>`。

各包内容：

| 包 | 档数 | 档名 |
| --- | --- | --- |
| `default-18.bin` | 18 | ST 标准、PT 人像、NT 中性、FL 胶片、FL2、FL3、IN 即刻、SH 高调、ClassicChrome、ClassicNeg、NostalgicNeg、Astia、Velvia、ProNegHi、ProNegStd、Provia、GR 正片、GR 负片 |
| `default-18-film.bin` | 18 | FL、FL2、FL3、IN、PT、Provia、Classic Chrome、Classic Neg.、Reala Ace、Nostalgic Neg.、Acros、GR Positive Film、GR Negative Film、Leica M9 Standard、Kodak Portra 400、Kodak Gold 200、Kodak 2383、CineStill 800T |
| `fuji-complete-12.bin` | 12 | Classic Chrome、Classic Neg.、Nostalgic Neg.、Astia、Velvia、PRO Neg. Hi、PRO Neg. Std、Provia、Reala Ace、Eterna、Eterna Bleach Bypass、Acros |
| `kodak-film-14.bin` | 14 | Kodak Portra 160、Kodak Portra 400、Kodak Portra 800、Kodak Gold 200、Kodak Ektar 100、Kodak UltraMax 400、Kodak ColorPlus 200、Kodak Ektachrome E100、Kodak 2383、Kodak Tri-X 400、Kodak T-Max 100、Kodak T-Max 400、Kodak T-Max P3200、Kodak Double-X |
| `leica-looks-12.bin` | 12 | Leica M9 Standard、Leica M9 Embedded、Leica M10-R Standard、Leica M8 Standard、D-Lux 7 Standard、D-Lux 7 Natural、D-Lux 7 Portrait、D-Lux 7 Vivid、D-Lux 7 Scenery、D-Lux 7 Monochrome、D-Lux 7 Monochrome HC、D-Lux 7 Monochrome HC+ |
| `ricoh-gr3-6.bin` | 6 | GR Positive Film、GR Negative Film、GR Standard、GR Vivid、GR Monotone、GR Soft Monotone |
| `sony-complete-10.bin` | 10 | ZV-1 II ST、PT、NT、VV、VV2、FL、IN、SH、FL2、FL3 |

### 浮层上显示的通俗简称

包里存的是**正式片名**（Classic Chrome、Kodak Portra 400），浮层显示的是
**通俗简称**（富士 CC、柯达 Portra400）——正式名不好记。映射表在
`src/short_names.h`，按**档 id** 查（不是按槽位），所以同一套 look 出现在别的包里
也用同一个简称；表里没有的 look 就显示包自己的名字。`tests/test_short_names.c`
会拿真实包逐档核对这张表。

| 包里的正式名 | 浮层显示 | id |
| --- | --- | --- |
| FL | FL | `zv1m2-fl` |
| FL2 | FL2 | `sony-fl2` |
| FL3 | FL3 | `sony-fl3` |
| IN | IN | `zv1m2-in` |
| PT | PT | `zv1m2-pt` |
| Provia | 富士 Pro（标准） | `fuji-provia` |
| Classic Chrome | 富士 CC | `fuji-cc` |
| Classic Neg. | 富士 NC | `fuji-nc` |
| Reala Ace | 富士 RA | `fuji-reala` |
| Nostalgic Neg. | 富士 NN | `fuji-nn` |
| Acros | 富士 AC（黑白） | `fuji-acros` |
| GR Positive Film | GR 正片 | `ricoh-gr-pos` |
| GR Negative Film | GR 负片 | `ricoh-gr-neg` |
| Leica M9 Standard | 徕卡 M9 | `leica-m9-standard` |
| Kodak Portra 400 | 柯达 Portra400 | `kodak-portra-400` |
| Kodak Gold 200 | 柯达 Gold200 | `kodak-gold-200` |
| Kodak 2383 | 柯达 2383 | `kodak-2383` |
| CineStill 800T | CineStill 800T | `cinestill-800t` |

## 八、授权边界

* 上游**项目代码**是 GPL-3.0；上游明确「项目代码采用 GPL-3.0，第三方滤镜数据适用各自的条款」。
* 本目录的 `.bin` 是**数据文件**，不是 GPL-3.0 源码，也没有与本仓任何二进制链接或混编；
  运行时由 `zvc_v3_loader` 作为独立数据文件读入。
* 数据条款（据上游 `looks/README.md`）：
  * 柯达 13 款与 CineStill 800T 改编自 GlassMeter by Glass Works（**CC BY 4.0**，需署名）；
  * Kodak 2383 以 Luttie Kodak 2383 Print 为拟合参考；
  * Leica M9 Standard / M9 Embedded / M10-R Standard 的拟合参考来自 Erlla 的 Sony A7 IV 滤镜库；
  * 理光 GR III 6 款与徕卡 M8 / D-Lux 7 以 Adobe Camera Matching 配置文件为拟合参考。
* 本仓自身是 PolyForm Noncommercial 1.0.0，**没有**并入任何 GPL-3.0 源码；
  `vendor/zvc_fl4.ko` 来自上游早期的 MIT 分支，按原 NOTICE 分发。
* **当前状态：这 6 套 `.bin` 已纳入本仓版本控制**，作为独立数据文件随仓分发；
  逐档的来源、上游发布件与转换件的 SHA-256 见 `packages/upstream/README.md`，
  根目录 `NOTICE` 也有对应声明。上游发布件可用
  `tools/fetch_upstream_looks.py` 一条命令重新拉取并校验。

## 九、验证状态

| 项目 | 状态 |
| --- | --- |
| 6 套上游包转成 v1 并通过逐条范围校验 | ✅ 离线（`v3_package.py from-v2`） |
| 与上游旧包 / 本机旧包逐字节交叉验证 | ✅ 离线（第四节） |
| 内容指纹主机↔机身一致 | ✅ 同一份源码 + `tests/test_pkg_digest.c` 单测 |
| 装载器在 ARM 上跑通并写出 manifest | ✅ qemu-arm 用户态：3 个包 rc=0，清单 / 内核槽位包 / 提交摘要与主机工具**逐字节相同**（见 `docs/04-verified.md` 第二节之二） |
| **滤镜在真机上的实际画面** | ❌ 只能真机：模拟器显示的是静止合成测试图，LUT 不走那条渲染路径 |
| **换白平衡 / 换光源下的表现** | ❌ 只能真机，且预期与上游 v0.3.x 有差（第五节的动态色度损失） |
