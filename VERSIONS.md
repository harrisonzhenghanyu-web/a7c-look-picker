# VERSIONS

## 分支 ↔ 版本对照

| 分支 | 版本 | 内容 | 状态 |
| --- | --- | --- | --- |
| `v3.0` | **V3.0** | 滤镜外置成外部包 + 左侧玻璃栏浮层 + 强度可调 + 通俗简称 | ✅ 当前发布版 |
| `main` | V3.0 | 与 `v3.0` 同一份内容（仓库首页） | ✅ 同步 |
| `v2.0` | V2.2.1 | 左侧竖条浮层，18 档烤在 ELF 里，强度固定 100% | 🟡 保留，不再维护 |
| `web-upload-v2` | — | 最早的网页上传版内容（只有静态页面，没有源码） | 🗄 仅存档 |

> **默认分支**：请在仓库 Settings → Branches 里把它指向 `v3.0`（或 `main`，
> 两者内容相同）。

---

## V3.0（`v3.0` 分支）

**发布日期**：2026-12-06
**适用机型**：Sony ILCE-7C（α7C），固件 **2.00**，版本串 `39119_05.2021111501`
**许可**：PolyForm Noncommercial 1.0.0（禁止商用）

### 装机产物

| 文件 | 字节 | md5 |
| --- | --- | --- |
| `dist/a7c-look-v3.so` | 13532 | `fe95a94a1e77f395e70d71aef1f0de26` |
| `dist/zvc_v3_loader.elf` | 5536 | `a685e6d092c780301126691d3fac22d3` |
| `dist/a7c-look-guard.elf` | 17464 | `f796c88aea8b27a28d3391d15059fd1d` |
| `dist/payload.bin` | 416 | `19525e73b0fccb883616d45c2b64418e` |
| `dist/req-check.req` | 448 | `6bc7955a34a8ea75586640a7100317be` |
| `dist/req-install.req` | 448 | `8335d838dfaf1db9ba6f8591d84f5030` |
| `dist/req-remove.req` | 448 | `a9158252484e2512bd181f26ccf4920c` |
| `vendor/zvc_fl4.ko` | 14252 | `47955c2aa55bbf4fe9afa04c2661013f` |
| `boot/hook/a6400-autoexec.so` | 45428 | `c72f7d5b122109c0985675d35deb7bfe`（sha256 `160971ca…`） |

### 滤镜包（七套，全部随仓库分发）

| 包 | 档数 | 指纹 | 说明 |
| --- | --- | --- | --- |
| `packages/default-18.bin` | 18 | `cf68f2d0` | 从 V2 实机验证过的 ELF 提取，与 V2 逐字节相同 |
| `packages/upstream/default-18-film.bin` | 18 | `c58dd4af` | **默认激活**：索尼 FL/PT + 富士 6 + 理光 2 + 徕卡 1 + 柯达 3 + 800T |
| `packages/upstream/fuji-complete-12.bin` | 12 | `64c61c47` | 富士全套 |
| `packages/upstream/leica-looks-12.bin` | 12 | `45a168b9` | 徕卡全套 |
| `packages/upstream/kodak-film-14.bin` | 14 | `6f29518d` | 柯达全套 |
| `packages/upstream/sony-complete-10.bin` | 10 | `588a57c6` | 索尼全套 |
| `packages/upstream/ricoh-gr3-6.bin` | 6 | `2f9c4385` | 理光 GR III 全套（单页，不画翻页区） |

> 指纹是**内容指纹**（`src/pkg_digest.h`，主机与机身同一份源码），不是文件 CRC。
> 文件 CRC 是"布局封条"，同一档数的包文件 CRC 必然相同（12 档一律
> `0xf53dfec8`，18 档一律 `0x5c6715ff`）——**别拿它当包身份**。

### 主机侧验证

| 项目 | 结果 |
| --- | --- |
| 单元测试 | **410 项 0 失败**（`test_look_menu` 162 / `test_pkg_digest` 10 / `test_manifest_parse` 106 / `test_short_names` 132） |
| `tools/check_layout.py` | 通过（命中矩形不越界、不重叠） |
| softfp 重编译 | 零警告（`-Werror`） |
| ABI 闸门 | 浮层 `--mode shared` PASS（GLIBC ≤ 2.4，无 NEON，无 RWX）；装载器 `--mode exec` PASS；注入器 `--mode exec --max-glibc 2.11.2` PASS |
| QEMU 模拟器 | 装载器接受三个包（18/12/12 档）全部 rc=0，清单与内核包与主机工具逐字节相同 |

### 真机验证

见 [`docs/04-verified.md`](docs/04-verified.md) 第七节（四轮复测的完整记录）。

---

## V2.2.1（`v2.0` 分支）

**发布日期**：2026-12-01
**一句话**：开机自启收口（A7C-000），仓库自带钩子三件套。

与 V3 的关键差别：

| | V2.2.1 | V3.0 |
| --- | --- | --- |
| 滤镜在哪 | 烤在生成好的 `zvc_all_sel1.elf` 里 | 外部 ZVLOOK01 包 + 机内运行时装载器 |
| 档名在哪 | 编译进 `look_menu.c` 的静态表 | 装载器写的清单，浮层运行时读 |
| 浮层 | 左侧 152 px 竖条，7 行/页，三个"关闭 LOOK" | 左侧 244 px 玻璃栏，6 行/页，唯一 LOOK 开关，强度条浮在取景上 |
| 强度 | 固定 100% | 10%–100%，按档记忆 |
| 换滤镜 | 重新生成 ELF + 传 + 冷启动 | 换一个 `.bin` + 冷启动 |
| 装机 | `install.py` 一条命令 | `tools/deploy_v3_full.py` + `tools/install_hook_fileonly.py`（两段式） |

---

## 版本号怎么读

V3 线上内部按批次记作 **V3.0 / V3.1 / V3.2**（功能 → 控件放大 → 面板重排 +
简称），首次对外发布时合为 **V3.0**，分支名 `v3.0`。后续发布继续在 `v3.0`
分支上累积，并按 `v3.1`、`v3.2` 开新分支。
