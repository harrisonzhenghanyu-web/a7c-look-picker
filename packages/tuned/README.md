# packages/tuned —— 我们调校出来的滤镜包（派生件）

本目录的 `.bin` 是**逐档调校后的成品**，2026-12-08 ~ 12-09 产出。
它们全部派生自 [`packages/upstream/default-18-film.bin`](../upstream/default-18-film.bin)
（上游 v0.3.2 转 v1），每一档的 `matrix` / `coef` / `gamma96` / `grid405`
按实拍测量重新拟合过。

调校过程与逐档实测记录属**内部资料，不随本仓分发**；本目录只保留可复现所需的
部分——包之间的派生关系、逐个哈希、旋钮表。

## 一、这些包是什么关系

`film-r2.bin` 是**基线**（18 档，未调色），后面每一版都是它加旋钮出来的：

```
packages/upstream/default-18-film.bin   （上游 v0.3.2 → v1）
  └─ film-r1.bin        0x361cda70   第一轮基线（已装过）
  └─ film-r2.bin        0x8fab949e   第二轮基线 ← 后三轮的共同基底
       ├─ pair-a.bin        0x9e180dbc   场次 A：A/B 对照
       ├─ pair-b.bin        0x0dc6579f   场次 B
       ├─ pair-b2.bin       0x4642675d   场次 B'（改版）
       ├─ probe-c.bin       0x1ede8bae   场次 C 探针（18 槽）
       ├─ r4-candidate.bin  0x38710d62   第四轮候选（16 档 + 2 个校准槽）
       │    └─ r5-probe.bin     0xed05c7e1  探针场次（12 槽）
       │         └─ r5-final.bin    0xb4d47b1e  第五轮（18 档）
       │              └─ r6-final.bin   0x46a3ce78  **第六轮 · 当前装在机身上**
       └─ film-rollback.bin 0x5b74f328   第一轮的回滚点
```

**当前机身激活的是 `r6-final.bin`**
（`/setting/zvc/look-package.bin`，md5 `db57a1be1631bea48df5a0d838b76f16`，
18 槽强度 100%，面板显示中文短名）。
机身 `packs/` 里同时留着 `r5-final` / `r4-candidate` / `r5-probe` / `film-r1` / `film-r2` 等回滚点。

## 二、哈希

| 文件 | 档数 | fingerprint | md5 | sha256 |
| --- | ---: | --- | --- | --- |
| `r6-final.bin` | 18 | `0x46a3ce78` | `db57a1be1631bea48df5a0d838b76f16` | `ac33e7a5135d34ad9a295f086fc465af1633d11507ce75efd2e0d3d841de3f15` |
| `r5-final.bin` | 18 | `0xb4d47b1e` | `35908e0d36b91660eb93cb66eb3895d0` | `827a7cdf467f7b64036fc28bb4e56e39b3a9434e99b797f872c1378b712c9587` |
| `r4-candidate.bin` | 18 | `0x38710d62` | `4a6072eba148afbcc69b254a8d4bd5df` | `67b657a49c7e3396db654b2ca6f71e95f47d94b3a8804da0c111387be2da6ca5` |
| `r5-probe.bin` | 12 | `0xed05c7e1` | `46633e0aaac83e26eb514cdb78242a6a` | `c2686e4c59c479675f94819b9e90553ddba207d750fe19f1b4bba3ad8c6d98f9` |
| `probe-c.bin` | 18 | `0x1ede8bae` | `4fa5ac8c033344462727930974342f2b` | `91d89cd817724f1f79c867874fb42cbeff5e91df706abcc1ac9021b02af62089` |
| `pair-a.bin` | 18 | `0x9e180dbc` | `394999dc537d2fe88e35f2ed615e708e` | `e470b18cfe0e2b954df76126d3d13d98884e8e6daac361fb3e227b81f0becb62` |
| `pair-b.bin` | 18 | `0x0dc6579f` | `88598cc36cb44377d375e755365f8c4e` | `36282e73a21b025d19e79dcdab1f11769b1f3fc1d88bc3c962eb5559fa73e938` |
| `pair-b2.bin` | 18 | `0x4642675d` | `dd20034fb5c218fc72f86bb2fe00cda1` | `2387910c89a555e4101d979655e854926995d20263ab34347b5cd20918aa3c22` |
| `film-r2.bin` | 18 | `0x8fab949e` | `f79ad91ccca7f21a37c4f01518445058` | `dbc867f3e1e205911830be9a151f69c4d636d9993c6c99700cbb8a1908f715be` |
| `film-r1.bin` | 18 | `0x361cda70` | `1d4f615ca14542301ee03cf94fe8d1ef` | `08972be0aa6961d423718365791f8b9504e79ae9a456ed8a36ea9aa232dfe517` |
| `film-rollback.bin` | 18 | `0x5b74f328` | `60b5ba3890fd8c3b70b5d74b6a2e2379` | `118ee2c2c88e1ed478cd25325d4fc54065bab15584f5ee1b6c60a7d2880513e7` |

> **文件级 CRC32 不是内容指纹**（同一档数的包必然相同：18 档一律 `0x5c6715ff`，
> 12 档一律 `0xf53dfec8`）。包的身份一律用**内容指纹**（fingerprint）那一列。
> 原因见 [`docs/02-package-format.md`](../../docs/02-package-format.md)。

## 三、可以复现

`tables/` 里是每一版的旋钮表，路径已改成仓库内相对路径，**从新克隆即可重建**：

```powershell
python tools/make_adjusted_pack.py packages/tuned/tables/adjust-r6.json out-r6.bin
python tools/make_adjusted_pack.py packages/tuned/tables/adjust-r5.json out-r5.bin
python tools/make_adjusted_pack.py packages/tuned/tables/adjust-r4.json out-r4.bin
```

重建结果与本目录里的 `.bin` **逐字节一致**（已验证）。
`tables/r6-expected.json` 是第六轮的目标值表（每档的目标饱和度与预期），
场次 E 的实测就是拿它做的回归比对。

## 四、授权

本目录的 `.bin` 是**数据**，是上游发布件经转换与重新拟合后的派生件，
**没有**与本仓任何二进制链接或混编，运行时由 `zvc_v3_loader` 作为独立数据文件读入。

* 上游项目代码为 GPL-3.0；本目录的 `.bin` 不是 GPL-3.0 源码。
* 滤镜数据各自的条款（柯达 13 款与 CineStill 800T 改编自 GlassMeter，**CC BY 4.0** 需署名
  *Film looks by Glass Works, used under CC BY 4.0*；Kodak 2383 以 Luttie Kodak 2383 Print
  为拟合参考；Leica M9 以 Erlla 的 Sony A7 IV 滤镜库为拟合参考；理光 GR III 与徕卡 M8 /
  D-Lux 7 以 Adobe Camera Matching 配置文件为拟合参考）见
  [`packages/upstream/README.md`](../upstream/README.md) 与根目录 [`NOTICE`](../../NOTICE)。
* 本仓自身为 **PolyForm Noncommercial 1.0.0，禁止商用**。
* 重新拟合只改数值不改来源，**没有引入新的第三方素材**。

## 五、装机

```powershell
python tools/deploy_v3_full.py --package packages/tuned/r6-final.bin --reset-strength
```

换包必须**拔电池 10 s 冷启动**（内核目录提交后即被封，热切换不行）。
细节见 [`docs/04-verified.md`](../../docs/04-verified.md) 与 `AI-BRIEF.md`。
