# packages/upstream —— 上游滤镜包（派生件）

本目录的 `.bin` 是从 <https://github.com/dino2048/ZV-E10-Custom-LUT> 的
`looks/bundles/*.bin`（v0.3.0 / v0.3.2）转换而来的**数据文件**：
上游的 24 项动态色度格式（v2，记录 2204 B）→ 本机内核认识的 8 项静态色度格式
（v1，记录 2156 B）。转换规则、验证数据与已知损失见
[`docs/05-upstream-looks.md`](../../docs/05-upstream-looks.md)。

## 授权

* 上游**项目代码**为 **GPL-3.0**；上游自述「项目代码采用 GPL-3.0，第三方滤镜数据适用各自的条款」。
* 本目录的 `.bin` 是数据，不是 GPL-3.0 源码；它们**没有**与本仓任何二进制链接或混编，
  运行时由 `zvc_v3_loader` 作为独立数据文件读入。
* 数据条款（据上游 `looks/README.md`）：
  * 柯达 13 款与 CineStill 800T 改编自 GlassMeter by Glass Works（**CC BY 4.0**，需署名）；
  * Kodak 2383 以 Luttie Kodak 2383 Print 为拟合参考；
  * Leica M9 Standard / M9 Embedded / M10-R Standard 的拟合参考来自 Erlla 的 Sony A7 IV 滤镜库；
  * 理光 GR III 6 款与徕卡 M8 / D-Lux 7 以 Adobe Camera Matching 配置文件为拟合参考。
* 本仓自身为 PolyForm Noncommercial 1.0.0，**未并入任何 GPL-3.0 源码**；
  `vendor/zvc_fl4.ko` 源自上游早期 MIT 分支，按原 NOTICE 分发。

## 现状

**这些 `.bin` 目前未纳入版本控制**，等授权归属（是否入库、以何种许可标注）确定后再定。
需要的文件可以用上游发布件重新生成：

```
python tools/v3_package.py from-v2 <上游 .bin> packages/upstream/<名字>.bin
```
