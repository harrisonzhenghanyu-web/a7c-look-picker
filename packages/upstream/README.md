# packages/upstream —— 上游滤镜包（派生件）

本目录的 `.bin` 是从 <https://github.com/dino2048/ZV-E10-Custom-LUT> 的
`looks/bundles/*.bin`（**v0.3.2** 发布件）转换而来的**数据文件**：
上游的 24 项动态色度格式（v2，记录 2204 B）→ 本机内核认识的 8 项静态色度格式
（v1，记录 2156 B）。转换规则、逐字节验证数据与已知损失（丢掉两组动态色度修正）见
[`docs/05-upstream-looks.md`](../../docs/05-upstream-looks.md)。

## 出处与哈希

| 本仓文件 | 上游发布件 | 档数 | 上游 SHA-256 | 本仓 SHA-256（转换后） |
| --- | --- | --- | --- | --- |
| `default-18-film.bin` | `v0.3.2` · `looks/bundles/default-18-film.bin` | 18 | `80a8a900103628f909f3206705f19f08e30fc0ffe60d72c73f86a409b8a994a8` | `f96ededd6fc2d022f001b3d9285a537c62089aa9e0e4f147601ea8c30c57f016` |
| `fuji-complete-12.bin` | `v0.3.2` · `looks/bundles/fuji-complete-12.bin` | 12 | `d394e4b344ccf773d706650f0b0923cb301d87ae08686d576184ca2bdab009b3` | `aea11c73fc5b6d1c4e303d29f83c6db45206c50ff3f9a45fdc9860e3b4bdb7ee` |
| `kodak-film-14.bin` | `v0.3.2` · `looks/bundles/kodak-film-14.bin` | 14 | `b33330e34d6149fd636ab13f1f855940bcc0728ba101fae21e40537c83029019` | `48228867a0b875ae7aaa90e8d3857e0dfe99234a6d7a997a6ca2aa5f9c254692` |
| `leica-looks-12.bin` | `v0.3.2` · `looks/bundles/leica-looks-12.bin` | 12 | `d73eeb747c25c8c538154c4e453461fb6e94e3a26ca2f166531ec4c834c0fc86` | `138d6b676248da3f53997fcfad4f865f9aca6914f2ac576329ca908a7f299b32` |
| `ricoh-gr3-6.bin` | `v0.3.2` · `looks/bundles/ricoh-gr3-6.bin` | 6 | `cf291a7caec93055de8f4bbb6e00c41ab1f1cf6761e3e975a82c2e4a119712f6` | `630eb3deb861b3c79a59c14a363d63859fdd82ea19d137a0138d7cf674a9204a` |
| `sony-complete-10.bin` | `v0.3.2` · `looks/bundles/sony-complete-10.bin` | 10 | `df716fa78374062e089a077ddee01f2643f9018ec3556adf2f10cb0474278d03` | `a1191d20613c9a433ff8c6806c145773b96772255c5a18bf44474a4ed475416d` |

上游发布件的 SHA-256 也记在 `tools/fetch_upstream_looks.py` 里，脚本按 tag 取件后逐个核对。

## 授权

* 上游**项目代码**为 **GPL-3.0**；上游自述「项目代码采用 GPL-3.0，第三方滤镜数据适用各自的条款」。
* 本目录的 `.bin` 是**数据**，不是 GPL-3.0 源码；它们**没有**与本仓任何二进制链接或混编，
  运行时由 `zvc_v3_loader` 作为独立数据文件读入。
* 滤镜数据各自的条款（据上游 `looks/README.md`）：
  * 柯达 13 款与 CineStill 800T 改编自 GlassMeter by Glass Works
    （<https://glass-works.ai/>），**CC BY 4.0**，需署名：
    *Film looks by Glass Works, used under CC BY 4.0*；
  * Kodak 2383 以 Luttie Kodak 2383 Print 为拟合参考（<https://luttie.app/luts/kodak-2383>）；
  * Leica M9 Standard / M9 Embedded / M10-R Standard 的拟合参考来自 Erlla 的
    Sony A7 IV 滤镜库（<https://github.com/Erlla/sony-a7m4-custom-firmware>）；
  * 理光 GR III 6 款与徕卡 M8 / D-Lux 7 以 Adobe Camera Matching 配置文件为拟合参考。
* 本仓自身为 PolyForm Noncommercial 1.0.0，**未并入任何 GPL-3.0 源码**；
  `vendor/zvc_fl4.ko` 源自上游早期的 MIT 分支，按根目录 `NOTICE` 分发。

## 现状

**这 6 个 `.bin` 已纳入本仓版本控制**（授权归属已定：作为独立数据文件随仓分发，
出处与条款如上，另见根目录 `NOTICE`）。

需要从上游发布件重新生成时用一条命令：

```
python tools/fetch_upstream_looks.py            # 全部 9 个包（含两代富士包与 v0.2.2 的 v1 包）
python tools/fetch_upstream_looks.py --list     # 只看清单与 SHA-256
python tools/fetch_upstream_looks.py fuji-complete-12
```

脚本按发布 tag 取件、逐个核对 SHA-256，再用与 `tools/v3_package.py from-v2` 相同的
代码转换（已验证：拉回来的包与本目录里的包指纹一致，例如富士 12 档 = `64c61c47`）。
