# vendor/ — 安装必需的预编译件

这三个文件**不是**本仓库的浮层代码，但是装完能真正看到画面变化的前提。放在这里是为了让人拿到仓库就能一条命令装完，不用再去翻别的项目。

| 文件 | 大小 | 作用 | 来源 / 授权 |
| --- | --- | --- | --- |
| `zvc_fl4.ko` | 14,252 B | 成像侧内核模块：把 LUT 采样挂进 α7C 取景链路 | 移植自 [ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT)（dino2048，**MIT**）。本仓库版本为 ILCE-7C FW 2.00 适配 |
| `zvc_all_sel1.elf` | 40,960 B | 开机时用 `FD_LOAD` 把 18 档曲线逐档写进模块、再 `FD_CATALOG` 提交目录 | 按上游 MIT 的 `FD_*` 协议语义实现，α7C 版 |
| `a7c-look-guard.elf` | 17,468 B | RAM loader 注入器，在相机上直接执行的短命进程 | 与 [A6400 Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu) 发布包同名文件**逐字节相同**（PolyForm Noncommercial 1.0.0，其 Required Notice 见根目录 `NOTICE`） |

## 为什么要单独放一层

`dist/` 里的 `a7c-look-ui2.so` 是**浮层**——它只负责画 UI、把选中的槽号通过 `write(0x7E5D, ...)` 发给内核模块。
没有上面的 `.ko`，浮层就是个遥控器：点 Velvia 界面会响应，画面纹丝不动。这是最容易踩的坑。

## 校验

```
cc8bc5de7c0db6a613d11c8b2556f6ad621f3a865814607bc5153db853649963  zvc_fl4.ko
44cf951401996c313be43f75b3a5bf2eab92df3d52857ad8b0bcbfe3bb09ca74  zvc_all_sel1.elf
32437212723e892abbeb5e04fca09b8dee4c0da10f1eeaa94143057fff30adf4  a7c-look-guard.elf
```

`install.py --dry-run` 会列出这些文件与大小，不会连相机。

## 注意

- `zvc_fl4.ko` 只在 **ILCE-7C / FW 2.00 / `39119_05.2021111501`** 上验证过，别往别的机身或固件上装。
- 三个文件均**非商业使用**：`.ko` 与 `.elf` 受上游 MIT 约束（保留版权声明），guard 受 PolyForm Noncommercial 约束。商用请联系各自上游作者。
- 如果上游将来发了新版本，请以他们的发布包为准，本目录只是为「一条命令装完」做的快照。
