#!/usr/bin/env python3
"""a7c-look-picker 一键安装。

    python install.py                 # 完整安装（RAM + 开机自启）
    python install.py --no-autostart  # 只装 RAM 版，重启即失效
    python install.py --dry-run       # 只打印计划，不连相机
    python install.py --status        # 只读体检，什么都不改

前置：Python 3.9+、Sony PMCA 工具链（zve10_senser.py / zve10_common.py）、
libusb 驱动、相机已插 USB。工具链目录用环境变量 A7C_TOOLKIT_HOST 指定。

本脚本只做四件事：传文件 → 只读自检 → 装 loader → 挂自启。
它不编译、不下载、不改固件镜像。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEST = "/setting/zvc"
RAM = "/tmp_bt"

# 相机侧要落地的文件：仓库路径 -> 相机路径
FILES = [
    ("vendor/zvc_fl4.ko", f"{DEST}/zvc_fl4.ko"),
    ("vendor/zvc_all_sel1.elf", f"{DEST}/zvc_all_sel1.elf"),
    ("vendor/a7c-look-guard.elf", f"{DEST}/a7c-look-guard.elf"),
    ("dist/a7c-look-ui2.so", f"{DEST}/a7c-look-ui2.so"),
    ("dist/req-check.req", f"{DEST}/a7c-look-check.req"),
    ("dist/req-install.req", f"{DEST}/a7c-look-install.req"),
    ("dist/req-remove.req", f"{DEST}/a7c-look-remove.req"),
    ("boot/zvc-boot-a7c-look.sh", f"{DEST}/zvc-boot.sh"),
]

EXPECT_KERNEL = "3.0.27_nl-rt106"
EXPECT_ADDR = {"code": "0f07b708", "state": "0406a920", "hook": "06632a88"}


def line(msg: str = ""):
    print(msg, flush=True)


def step(n: int, total: int, title: str):
    line(f"\n[{n}/{total}] {title}")


def load_toolkit():
    """延迟导入：--dry-run 时不需要相机和工具链。"""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import a7c_lookctl as lc  # noqa: N813
    except ModuleNotFoundError as e:
        line(f"✗ 找不到 {e.name}。")
        line("  需要 Sony PMCA 工具链（zve10_senser.py / zve10_common.py）。")
        line("  设 A7C_TOOLKIT_HOST 指向它在磁盘上的目录后重试，例如：")
        line('  PowerShell:  $env:A7C_TOOLKIT_HOST="C:\\path\\to\\zv-e10-toolkit"')
        line("  bash:        export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit")
        raise SystemExit(2)
    return lc


def preflight_files():
    missing = [src for src, _ in FILES if not (ROOT / src).exists()]
    if missing:
        line("✗ 仓库文件不全，缺：")
        for m in missing:
            line(f"   {m}")
        line("  请确认下载的是完整仓库（不是只拿了部分文件）。")
        raise SystemExit(2)
    line(f"✓ 本地文件齐全（{len(FILES)} 个）")


def preflight_camera(lc):
    import zve10_senser  # noqa: F401  由 lc 的模块级导入已经验证过，这里只做存在性确认

    cam = lc.Camera().open()

    kernel = cam.sh("cat /proc/version")
    if EXPECT_KERNEL not in kernel:
        line(f"✗ 内核不是 {EXPECT_KERNEL}：{kernel.strip()[:120]}")
        line("  这套东西的地址是硬编码的，机型/固件不对就别装。")
        cam.close()
        raise SystemExit(2)

    pid = cam.sh("pidof im.elf").strip()
    line(f"✓ 内核匹配；im.elf pid = {pid or '未找到'}")

    uptime = cam.sh("cat /proc/uptime").split()[0]
    line(f"✓ 相机已连接，uptime {uptime}s")
    return cam, pid


def upload_all(cam):
    for src, dst in FILES:
        cam.put(ROOT / src, dst)
        line(f"  ↑ {src}  →  {dst}")
    cam.sh(f"chmod 755 {DEST}/zvc_fl4.ko {DEST}/zvc_all_sel1.elf "
           f"{DEST}/a7c-look-guard.elf {DEST}/a7c-look-ui2.so {DEST}/zvc-boot.sh")
    cam.sh("sync")
    line("✓ 已写入 /setting/zvc 并同步")


def run_req(cam, req_name: str) -> str:
    cam.sh(f"cp -f {DEST}/{req_name} {RAM}/a6400-ui-load.req")
    cam.sh(f"chmod 755 {DEST}/a7c-look-guard.elf")
    return cam.sh(f"{DEST}/a7c-look-guard.elf", timeout=300)


def do_check(cam) -> str:
    out = run_req(cam, "a7c-look-check.req")
    line("  " + out.replace("\n", "\n  "))
    m = re.search(r"code_bytes=(\d+)", out)
    if not m:
        line("✗ 自检没有返回 code_bytes，链路不通。")
        raise SystemExit(3)
    if m.group(1) != "416":
        line(f"✗ code_bytes={m.group(1)}，期望 416 —— payload 与 req 不匹配，别继续。")
        raise SystemExit(3)
    for k, v in EXPECT_ADDR.items():
        if v not in out:
            line(f"✗ 硬编码地址不符（找不到 {k}=0x{v}）。固件版本不对，停。")
            raise SystemExit(3)
    line("✓ 自检通过：code_bytes=416，三个地址全部对上")
    return out


def do_install(cam) -> str:
    out = run_req(cam, "a7c-look-install.req")
    line("  " + out.replace("\n", "\n  "))
    if "INSTALLED" not in out or "hook_readback=1" not in out:
        line("✗ 安装没有成功。")
        if "hook" in out and "0f" not in out:
            line("  常见原因：机身里已经装了 film runtime 的 loader。")
            line("  先把它的 loader 摘掉（用 film 自己的 a6400-remove-persist.req），再重跑本脚本；")
            line("  或者直接冷启动一次，开机脚本会自动先摘后装。")
        raise SystemExit(4)
    line("✓ loader 已装入 im.elf（RAM only）")
    return out


def do_autostart(cam):
    has_bak = cam.sh(f"test -f {DEST}/zvc-boot.sh.bak && echo yes || echo no").strip()
    if has_bak != "yes":
        cam.sh(f"cp -f {DEST}/zvc-boot.sh {DEST}/zvc-boot.sh.bak")
        line("  ✓ 已备份原厂开机脚本 → zvc-boot.sh.bak")
    else:
        line("  · 已存在 zvc-boot.sh.bak，不再覆盖（保留最早的原厂备份）")
    cam.sh(f"chmod 755 {DEST}/zvc-boot.sh")
    cam.sh("sync")
    line("✓ 开机自启已挂上（每次开机自动：insmod 模块 → 装 18 档目录 → 摘旧 loader → 装本 loader）")


def do_status(cam):
    line(cam.sh("cat /proc/version").strip()[:120])
    line(f"im.elf pid: {cam.sh('pidof im.elf').strip()}")
    line("\n/setting/zvc:")
    line(cam.sh(f"ls -l {DEST} | grep -E 'a7c|zvc' || echo '(空)'"))
    pid = cam.sh("pidof im.elf").strip() or "162"
    maps = cam.sh(f"cat /proc/{pid}/maps | grep -i a7c-look-ui2.so")
    line("\n模块是否在内存里：")
    line(maps.strip() if maps.strip() else "  (不在) —— 开机后需要轻触屏幕一次")


def main() -> int:
    ap = argparse.ArgumentParser(description="a7c-look-picker 一键安装")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不连相机")
    ap.add_argument("--no-autostart", action="store_true", help="不挂开机自启")
    ap.add_argument("--status", action="store_true", help="只读体检，不做改动")
    a = ap.parse_args()

    line("α7C LOOK Picker · 一键安装")
    line("=" * 46)

    if a.dry_run:
        line("\n将要写入相机 /setting/zvc 的文件：")
        for src, dst in FILES:
            ok = "✓" if (ROOT / src).exists() else "✗"
            size = (ROOT / src).stat().st_size if (ROOT / src).exists() else 0
            line(f"  {ok} {src:<34} {size:>7} B  →  {dst}")
        line("\n然后依次：check（只读自检）→ install（装 loader）", )
        line(f"最后：{'跳过' if a.no_autostart else '备份原厂脚本并挂开机自启'}")
        line("\n--dry-run 结束，没有连接相机。")
        return 0

    preflight_files()
    lc = load_toolkit()
    cam, pid = preflight_camera(lc)

    try:
        if a.status:
            do_status(cam)
            return 0

        if pid != "162":
            line(f"! im.elf pid 是 {pid}，文档里验证过的是 162。地址是按进程基址算的，")
            line("  pid 不同通常没问题，但若下面自检的地址对不上就立刻停。")

        step(1, 3, "写入相机 /setting/zvc")
        upload_all(cam)

        step(2, 3, "只读自检")
        do_check(cam)

        step(3, 3, "装入 im.elf（RAM only）")
        do_install(cam)

        if not a.no_autostart:
            line("\n[+] 开机自启")
            do_autostart(cam)

    finally:
        cam.close()

    line("\n" + "=" * 46)
    line("装完了。接下来三步，顺序不能反：")
    line("  1) 拔掉 USB（否则实时取景被挂起，看不到颜色变化）")
    line("  2) 轻触屏幕一次（模块只挂在 dlopen 钩子上，得有个 dlopen 事件）")
    line("  3) 长按 MENU 2 秒 → 浮层出来 → 点一行 → 画面立刻变")
    line("\n回退：浮层里长按 MENU 点「關閉 Look（回原廠）」；冷启动即可清空 RAM。")
    line("风险：没有救砖通道。详见 README。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        line("\n已中断。")
        raise SystemExit(130)
