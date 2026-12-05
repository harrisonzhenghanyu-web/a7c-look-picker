# 踩坑清单

按「你会先撞上哪个」排序。

## 1. 点了没反应，但一切看起来都正常

现象：浮层正常出、行也高亮，画面就是不变。

先看调试字 `[4]`：

```bash
python tools/a7c_lookctl.py dbg
```

- `[4] = -22` → **`buf` 被当指针传了**。`FD_APPLY` 读的是寄存器（`r1` = 打包字，`r2` = 槽号），不是内存缓冲区。指针高位非零 → `packed >> 28 != 0` → 内核静默丢弃。用 `src/look_ui.c` 里那段 `svc #0` 内联汇编写。
- `[4] = -22` 且槽号 > 0 → 也可能是 `catalog_count == 0`（目录没灌）。跑一次 `/setting/zvc/zvc_all_sel1.elf`。
- `[4] = 0` 但画面不变 → **USB 还插着**。service mode 下取景被挂起，采样不跑。拔线。

## 2. `install` 报 `code_bytes` 不符 / 装不上

`install` 要求 hook 处是**原厂 12 字节**。只要之前装过别的 loader（比如 A6400 film 那套），那里已经是 stub，install 永远失败。

解法：先用**那个 loader 自己的** req 把它摘掉（`op=2` 要求「代码区字节恰好等于请求里的 payload」，用错 payload 就摘不掉），再装我们的。开机脚本里 `remove → install` 的固定顺序就是这个原因。

## 3. `remove` 之后 USB 断线

正常现象。`libusb0-dll:err [_usb_reap_async] timeout error`、`GenericUsbException`、`Senser file control error 130` 都会出现。**相机没事**，等 10 s 以上重连即可（必要时拔电池 10 s 再开机，开机别碰 MENU）。

## 4. `remove` 和 `install` 塞进同一个脚本连做 → 上传超时

`remove` 的恢复耗时 12 ms ~ 74 s 不等。在这期间 USB 是死的，紧接着的 `writeFile` 必然超时。**分成两次跑。**

## 5. 换了 `.so` 但行为没变

同一路径的 `.so` 不会被二次 `dlopen` 重载。要么**冷启动**，要么换新文件名 + 新 payload（构建时设 `LOOK_MODULE_PATH`，重编 payload 和 req）。旧的实例会一直留在 `im.elf` 里直到重启。

## 6. 开机后长按 MENU 没反应

payload 只挂在 `libObj` 的 `dlopen` 桩上，**开机后必须先发生一次 `dlopen`** 才会挂模块。轻触屏幕一次（原生换 UI 资源时会调 `dlopen`）即可。之后浮层常驻。

## 7. 开机时整机卡死（LCD 全僵）

`remove` 的冻结/恢复撞上开机负载，`resume` 没回来。本机实测出现过一次，断电重启恢复。可选缓解：把交换推迟到 `uptime ≥ 90 s`，并在 `remove` 前先 `check` 一次、已经是我们的 loader 就跳过。**不想承担这个概率，就别挂开机自启，只用「手动 RAM 装」。**

## 8. 相机 shell 里一堆命令不存在

没有 `xxd sha256sum tail tr printf df head du stat file ps wc`。有 `dd ls grep sed cat cp mount insmod sync cmp echo chmod sleep rm pidof` 和 `busybox`。

- 看文件尾部：`dd if=f bs=1 skip=440 count=1000`（`tail` 不存在）
- 算哈希：回 host 算，别在相机上算
- `busybox dd` **不支持 `conv=notrunc`**

## 9. 构建：`--build-id=none` 写错位置

必须是 `-Wl,--build-id=none`。写成裸 `--build-id=none` 时 ld 当未知选项放过，`.text` 里多 20 字节 note，payload 与 req 里 `len` 对不上。

另外 `-Werror` 下未使用的常量（`C_GOLD`、`C_CLEAR`）会让编译直接失败。

## 10. 别再去改 Sony 原生菜单了

已经证死的路（`viewUnified2.so` v14 → v21，共 21 个版本）：

- 往「我的菜单设置」页插第 7 行 → 不显示（页容量在布局阶段算死）
- 改 `st_value` / 调索引顺序 → 第 1 行还是「添加项目」
- 改 `/usr/share/app/string_simplifiedchinese_f.uxc`（sha256 `be210e72…032cf2`）里的 6 个标签 → 零效果

而且**菜单页不显示实时取景**，在菜单里选 look 本身就看不到颜色。这条路从一开始就不成立，浮层是唯一解。

## 11. 换固件版本 = 必崩

`code / state / hook / dlopen / dlsym` 五个地址是硬编码的（`0x0f07b708 / 0x0406a920 / 0x06632a88 / 0x04019bb1 / 0x04019c49`），来自 FW 2.00。别的版本上跑，轻则 `-22`，重则把 UI 进程写坏。**不要在没有备份和恢复手段的机器上试。**

## 12. 浮层里文字是空的 / 一 attach 就崩

`GEN_Label` 构造完必须往对象 `+0x2b4` 写 6 个 u32 属性（字体 id、颜色、对齐…），否则 `+0x1f4` 的字体指针为空，`setTextDirect` 直接崩。`make()` 里那段 `attributes[6]` 不能省。

另一个：偷 vtable 做心跳时必须校验 `vtable[32] == onAnimate`，不等就直接放弃（返回 -6）。硬塞进去会在索尼下一次换 UI 时崩。

## 13. macOS：`Access denied (insufficient permissions)`，根本连不上相机

MSC 接口被 macOS 内核驱动占着，普通用户拿不到。**以 root 跑**（`scripts/run-macos-admin.sh`，会弹一次管理员密码窗）。Windows 的等价物是 Zadig 装 libusb0 驱动。

## 14. `Senser file control error 130` = 路径不存在

130 就是这台机身的「No such file or directory」：读不存在的文件、往不存在的目录写，都是它。最常见的是干净机身没有 `/setting/zvc` 直接开写——v2.3 起 `install.py` 第 1 步会先 `busybox mkdir -p`。读探针（`/etc/ld.so.conf` 之类）报 130 属正常，不是故障。

## 15. `GUARD_FAIL reason=probe_hook`：相机 uptime 太高

guard 要求 `hook` 处（`06632a88`，落在 `06015000-0736b000 r-xp /usr/lib/libObj.so`）是**原厂 12 字节**。相机跑久了这块 dlopen 桩会被运行时改写，探测对不上就拒绝继续——**只有冷启动后约 1 分钟内能手动装**。别反复重试：直接拔电池 10 s 冷启动，开机脚本在 ~45 s 自动完成安装（日志见 `docs/evidence/macos-install-20261205.log`）。

## 16. macOS：每场会话结束相机掉线 / 宿主进程悬死

正常现象：StopSenser、大删文件之后相机都会退出 service mode 重新枚举，期间 `No such device` / `GenericUsbException` 都会出现。**等 ~20 s** 相机回到 `054C:0D29` 再跑下一场。宿主进程悬死在死句柄上时（libusb 的 darwin 怪癖）直接杀掉重跑——脚本是幂等的，删过的文件再删一遍没有副作用。
