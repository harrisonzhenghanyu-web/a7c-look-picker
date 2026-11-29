# 构建

## 依赖

| 东西 | 说明 |
| --- | --- |
| **A6400 Extra-Menu** 源码 | `git clone https://github.com/PCIEARIA/A6400-Extra-Menu`，只要它的 `camera/` 目录。loader 注入器、payload 骨架、trampoline、链接脚本、冻结机制都在里面 |
| **ARM 工具链** | `arm-none-linux-gnueabihf-*`，需自带 `libgcc.a`。本机用的是 `arm-none-linux-gnueabihf-gcc.exe`（Windows 版） |
| **α7C 固件里的 libc / libdl** | `libc-2.11.2.so`、`libdl-2.11.2.so`，从固件镜像里取；用于链接期提供符号，不进相机 |
| Python 3.8+ | 只用于构建脚本本身 |

没有 NEON：`/proc/cpuinfo` 报 `CPU part 0xc05`（Cortex-A5），`Features: vfpv3 vfpv3d16 tls`。所以固定 `-mcpu=cortex-a5 -mfpu=vfpv3-d16 -mfloat-abi=hard`，`-Os`。

## 跑起来

```bash
export A6400_REPO=/path/to/A6400-Extra-Menu
export A7C_ROOT=/path/to/workdir          # 里面要有 arm-toolchain/ 和 a7c-live-libs/
python src/build_look_ui.py
```

工具链路径是靠 `A7C_ROOT/arm-toolchain` 递归找 `arm-none-linux-gnueabihf-gcc.exe` 得到的；Linux 上把它改成不带 `.exe` 即可（脚本里的 `rglob` 名写死了 `*.exe`，改一行就行）。

## 四步各干了什么

1. **`a7c-look-ui2.so`** — `look_menu.c` + `look_ui.c`，`-mthumb -fPIC` 编成 `.o`，`-nostdlib -shared -Wl,--no-undefined,--gc-sections` 链上 `libdl / libc / libgcc.a`。
   链接完必须过一道 **readelf 闸门**：解析 `Name: GLIBC_x.y`，任何版本 > `2.11.2` 就直接中止。相机上少一个符号就是「进程起来就崩」，而且看不出原因——这道闸门比事后调试便宜得多。
2. **`payload.bin`（416 B）** — 把上游的 `native_ui_load_payload.c` 读进来，把入口符号名从 `a6400_ui_attach_v1` 换成 `a7c_look_attach_v1`，把模块路径编译进去，再按 `native_ui_payload.ld` 链成裸 `.text`，`objcopy -O binary -j .text`。
   `-Wl,--build-id=none` 别忘了——不是 `--build-id=none`（那个会被当成未知选项静默过掉，然后 `.text` 里多出 20 字节的 note）。
   上限 2296 字节（代码洞大小）；当前 416。
3. **`req-{check,install,remove}.req`（各 448 B）** — `tools/make_request.py` 生成：
   `struct.pack('<8I', 0x4d544852, 1, op, len, 0, fnv1a, 1184, 0) + payload`
   `op`：0 = 只读自检，1 = 装，2 = 卸。`fnv1a` 是 payload 的 FNV-1a 32 位校验和。倒数第二个 `1184` 是个固定字段（上游 loader 侧按它校验请求体），**照抄不要改**；guard 日志里那个 `capacity=24` 是运行期状态字里的槽位上限，两回事。
4. **`a7c-look-guard.elf`（17,468 B）** — `native_start.S` + `native_ui_load_guard.c`，`-marm -fPIE`，`-nostdlib -pie -z now --dynamic-linker=/lib/ld-linux.so.3`。这是相机上直接执行的注入器，每次跑完就退出。

## 产物与哈希（本仓库 `dist/` 里就是这一次的构建）

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `a7c-look-ui2.so` | 9,304 | `fe9a1dda24ba56d54435b246a30fbbddee8aebd1cb88cbc339fb6d1811a639c7` |
| `payload.bin` | 416 | `4f6d1149170cad8e15d7ade4d1658622af2e396c492861c02edd746661e26fa3` |
| `a7c-look-guard.elf` | 17,468 | `32437212723e892abbeb5e04fca09b8dee4c0da10f1eeaa94143057fff30adf4` |

guard 的哈希与 A6400 Extra-Menu 发布包里同名文件逐字节一致——因为源码是他们的，我们只是原样重编了一遍。

`dist/` 只放我们自己构建的产物；guard 二进制与 `zvc_fl4.ko`、`zvc_all_sel1.elf` 放在 `vendor/`（来源与授权见 `vendor/README.md` 与根 `NOTICE`），由 `install.py` 直接上传，用户无需另行下载。

自己重编 guard：

```bash
python src/build_look_ui.py guard     # 产物 build/a7c-look-guard.elf
```

## 校验产物

```bash
python tools/verify_dist.py            # 默认看 dist/
```

它做的是「结构自洽」检查，不需要工具链：

```
req-check.req      op=check   len=416  capacity=1184  fnv=366d2498  OK
req-install.req    op=install len=416  capacity=1184  fnv=366d2498  OK
req-remove.req     op=remove  len=416  capacity=1184  fnv=366d2498  OK

shared payload: 416 bytes
  contains /tmp_bt/a7c-look-ui2.so    True
  contains a7c_look_attach_v1         True
```

`contains` 这两行很关键：`native_ui_payload.ld` 会把 `.rodata` 并进 `.text`，所以模块路径和入口符号名确实躺在 payload 里。如果构建时漏了 `-wl` 那套链接参数，这两个字符串就会落在别的段里、`objcopy -j .text` 拿不到，payload 变小，guard 会报 `code_bytes` 不符。

## 打包踩过的坑

- `-Wl,--build-id=none` 写成 `--build-id=none` → ld 不报错，`.text` 里多 20 字节 note，payload 长度与 req 里记录的 `len` 对不上，guard 报 `code_bytes` 不符。
- `-Werror` 下未使用的常量（`C_GOLD`、`C_CLEAR`）直接编不过。
- `native_ui_load_payload_a7c.c` 是**生成物**：构建脚本每次从上游源码替换符号名生成到 `build/`。`src/` 里那份是本次部署的快照，仅作对照，改动请改上游 + 本脚本。
