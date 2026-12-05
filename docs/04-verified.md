# 验证记录与真机验收清单

## 一、已经离线验证的部分

| 项目 | 怎么验的 | 结论 |
| --- | --- | --- |
| 外部包格式 | `tools/v3_package.py inspect packages/default-18.bin` | 38832 B / 18 条 / 每条 CRC32 / 文件 CRC32 全部自洽 |
| 包的来源 | 从 V2 实机验证过的 `zvc_all_sel1.default-18.elf` 里按槽位提取 | 18 档曲线与 V2 逐字节相同 |
| 内核协议 | 逐条对照上游 `src/fl4_kmod/module_fl4.c` 与 `dyn_look.h` | `FD_CATALOG(0,count)` → `FD_LOAD×count` → `FD_CATALOG(digest,0x100)`；包内 `slot_idx` **0 起始**；`FD_APPLY` 的 r2 是 **1 起始**（0 = 关） |
| 强度编码 | 上游 `zvc_pack_adjust/zvc_unpack_adjust/zvc_adjust_valid` | bit24–27 = strength10，取值 1..10 ↔ 10%..100%；`packed>>28` 必须为 0 |
| 浮层编译 | `python src/build_v3.py` | 编译零警告（`-Werror`）；GLIBC 需求仅 2.4 / 2.7（闸门 ≤ 2.11.2） |
| payload 内容 | `strings build/payload.bin` | 含 `/tmp_bt/a7c-look-v3.so` 与 `a7c_look_attach_v1` |
| 装载器 ELF | `readelf -h/-l` | ARM EXEC，入口 0x10d30，**无 INTERP**（静态、无 libc），双 LOAD 段 |
| 交互规则 | `tests/test_look_menu.c`（WSL gcc 主机单测） | **58 项检查全过**：命中判定、唯一开关、强度边界与按档记忆、翻页边界、长按开合 |
| 版式几何 | `tools/check_layout.py` | 列表 / 翻页 / 强度 / 开关各带互不重叠，全部在 480 px 内 |

## 二、还没验证的（必须真机）

V3 的三个方向里，**滤镜外置的协议**、**浮层结构**、**强度编码**都有上游源码或 V2 实机数据兜底，
但下面这些只有真机能回答：

1. v1 内核（14252 B）会不会接受装载器推的包 —— V2.3 的失败就栽在这一步
2. v1 内核的 `strength10` 是不是真按比例混合曲线
3. 触摸坐标在右侧栏里的映射准不准（滑杆是唯一依赖 x 的控件）
4. 半透明面板在取景上的观感
5. 中文标签的字号与截断

---

## 三、真机验收清单

> 前置：机身 **ILCE-7C / FW 2.00 / `39119_05.2021111501`**，**整盘备份**做过。
> 每次换文件都要 **拔电池 10 s 真断电**，冷启动后 **等 30 s – 1 min** 再操作。

### A 段：只验证装载链路（不动浮层）

1. `python tools/deploy_v3.py`，看回读校验是否全 OK
2. 冷启动，读 `/setting/zvc/zvc-boot.log`：
   * 期望 `insmod` 无 `rc=`、`v3 loader rc=0`、`done`
   * 若 `v3 loader rc=5` → 内核目录被封（sealed），说明模块没重装或目录已存在
3. 读 `/setting/zvc/load.log`，期望最后一行：
   ```
   v3 pkg=/setting/zvc/look-package.bin count=18 digest=5c6715ff rc=0
   ```
4. 读 `/setting/zvc/look-manifest.txt`，期望首行 `ZV3 1 18 5c6715ff` + 18 行档位
5. 读 `/setting/zvc/look-package.bin`（或 `/tmp_bt/a7c-v3/manifest.txt`），确认与主机上的包一致

> `rc` 含义：1 读不到包；2 版本不支持；3 数量越界；4 记录布局不是 2156（coef24 包）；
> 5 目录被封；6 某槽装载失败；7 提交失败。

### B 段：浮层与档位

6. 长按 MENU 2 s → 右侧玻璃栏出现，左侧取景完整透出
7. 栏内档名与 `look-manifest.txt` 一致
8. 点第 1 档 → **拔掉 USB** 看取景，画面应该立刻变成那一档
9. `下一页` / `上一页` 翻页，每页 6 行
10. 底部的 `LOOK 关` → 画面回原厂；`LOOK 开` → 回到刚才那一档（档位不丢）
11. 右上 `收起` → 浮层消失，**效果还在**（这是它和 `LOOK 关` 的区别）

### C 段：强度

12. 拖动分段条到 50% → 拔 USB 看取景，明显变淡
13. `-` / `+` 逐档加减，10% 与 100% 是边界
14. 换到别的档再切回来 → 强度还在（按档记忆）
15. 拔电池重启 → 强度是否还在（`/setting/zvc/look-strength.txt`）

### D 段：回归

16. 长按 MENU 开 / 关浮层
17. 开机后不碰屏幕时一切正常（不要在开机后 30 s 内乱按）
18. 插着 USB 时点选：应该有反应但不换色（service mode 挂起取景，正常）

---

## 四、故障对照

| 现象 | 先看这个 |
| --- | --- |
| 浮层不出来 | `/setting/zvc/a7c-look-boot.log`（loader 换手）+ `/setting/zvc/look-touch.log` |
| 浮层出来但档名空 | `/setting/zvc/look-manifest.txt`（装载器没写成） |
| 画面完全不变 | `/setting/zvc/load.log` 的 rc；`/proc/modules` 里有没有 zvc_fl4；**插着 USB 本来就不变色** |
| 档位对不上 | 槽位映射：包内 `slot_idx` 0 起始，内核 `catalog[sel-1]`，浮层发的 r2 = 槽位+1 |
| 强度没反应 | 内核是不是 v1 版本（v1 的 strength 位在 bit24–27）；v2 内核改过 `FD_ADJ` |
| 滑杆位置不准 | 触摸 x 映射；滑杆是唯一依赖 x 的控件，其余控件只看 y |
| 整机卡死 | 拔电池 10 s；这通常发生在开机 30 s 内乱按（MENU / 戳屏） |

## 五、想换滤镜怎么办

1. 主机改包：`python tools/v3_package.py from-bundle <上游包>.bin packages/my.bin`
   （上游包必须是 ZVLOOK01 **v1**；v2/coef24 的包这版内核不收）
2. `python tools/deploy_v3.py`（或只把 `my.bin` 传到 `/setting/zvc/look-package.bin`）
3. `/setting/zvc/active` 指向它；冷启动
