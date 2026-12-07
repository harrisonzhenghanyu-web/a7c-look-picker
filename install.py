#!/usr/bin/env python3
"""a7c-look-picker 一键安装。

    python install.py                 # 完整安装（RAM + 开机钩子 + 自启）
    python install.py --no-autostart  # 只装 RAM 版，重启即失效
    python install.py --dry-run       # 只打印计划，不连相机
    python install.py --status        # 只读体检，什么都不改

前置：Python 3.9+、Sony PMCA 工具链（zve10_senser.py / zve10_common.py）、
libusb 驱动、相机已插 USB。工具链目录用环境变量 A7C_TOOLKIT_HOST 指定。

本脚本只做五件事：传文件 → 装开机钩子 → 只读自检 → 装 loader → 挂自启。
它不编译、不下载、不改固件镜像。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import tempfile
import time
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

# 开机钩子三件套：/etc 是早期挂载的分区，钩子和入口必须在这里
HOOK_LOCAL = "boot/hook/a6400-autoexec.so"
HOOK_REMOTE = "/etc/a6400-autoexec.so"
AUTOEXEC_LOCAL = "boot/autoexec.sh"
AUTOEXEC_REMOTE = "/etc/autoexec.sh"
PRELOAD_REMOTE = "/etc/ld.so.preload"
PRELOAD_LINE = "/etc/a6400-autoexec.so"
HOOK_BACKUP_DIR = f"{DEST}/hook-backup"

# 补丁版（路径 /etc/autoexec.sh）；原版写死 /tmp，干净机身必然扑空（A7C-000）
HOOK_SHA = "160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883"
HOOK_SHA_ORIG = "f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7"
HOOK_SIZE = 45428

EXPECT_KERNEL = "3.0.27_nl-rt106"
EXPECT_ADDR = {"code": "0f07b708", "state": "0406a920", "hook": "06632a88"}


def line(msg: str = ""):
    print(msg, flush=True)


def step(n: int, total: int, title: str):
    line(f"\n[{n}/{total}] {title}")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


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
        line("  仓库地址：https://github.com/dino2048/zv-e10-toolkit")
        raise SystemExit(2)
    return lc


def check_hook_bytes() -> None:
    """钩子字节自检：必须是对 /etc 版改好的那份，长度一个字节都不许变。"""
    p = ROOT / HOOK_LOCAL
    if not p.exists():
        line(f"✗ 缺 {HOOK_LOCAL}")
        line("  跑一次 python tools/patch_boot_hook.py 从原版字节重新生成")
        raise SystemExit(2)
    b = p.read_bytes()
    if len(b) != HOOK_SIZE:
        line(f"✗ {HOOK_LOCAL} 是 {len(b)} B，应为 {HOOK_SIZE} B（等长替换，尺寸不许变）")
        raise SystemExit(2)
    got = sha(b)
    if got == HOOK_SHA_ORIG:
        line("✗ 仓库里这份钩子还是写死 /tmp 的原版，干净机身会扑空（A7C-000）")
        line("  跑一次 python tools/patch_boot_hook.py 重新生成")
        raise SystemExit(2)
    if got != HOOK_SHA:
        line(f"✗ 钩子 sha256 {got[:16]}… 不是预期值 {HOOK_SHA[:16]}…")
        line("  跑一次 python tools/patch_boot_hook.py 重新生成")
        raise SystemExit(2)
    line(f"✓ 钩子字节正确（{HOOK_SIZE} B，sha256 {got[:12]}…，路径为 /etc/autoexec.sh）")


def preflight_files():
    missing = [src for src, _ in FILES if not (ROOT / src).exists()]
    if not (ROOT / AUTOEXEC_LOCAL).exists():
        missing.append(AUTOEXEC_LOCAL)
    if missing:
        line("✗ 仓库文件不全，缺：")
        for m in missing:
            line(f"   {m}")
        line("  请确认下载的是完整仓库（不是只拿了部分文件）。")
        raise SystemExit(2)
    line(f"✓ 本地文件齐全（{len(FILES) + 3} 个）")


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


def _cam_read(cam, remote: str, tmpdir: Path):
    """读机身文件；不存在返回 None。"""
    dst = tmpdir / ("read_" + remote.strip("/").replace("/", "_"))
    try:
        cam.get(remote, dst)
    except Exception:  # noqa: BLE001  文件不存在时 PMCA 抛异常
        return None
    return dst.read_bytes()


def ensure_boot_hook(cam, force: bool = False) -> bool:
    """装开机钩子：/etc/a6400-autoexec.so + /etc/autoexec.sh + preload 一行。

    链路：ld.so 读 /etc/ld.so.preload -> 加载钩子 -> 构造器 exec /etc/autoexec.sh
          -> 你的 /setting/zvc/zvc-boot.sh

    与老版本的区别：钩子里的路径从 /tmp 改成 /etc。干净机身上会 exec 的进程
    全都跑在 /etc 挂载之后、/tmp 挂载之前，写 /tmp 必然扑空（A7C-000）。
    """
    hook_new = (ROOT / HOOK_LOCAL).read_bytes()
    autoexec_new = (ROOT / AUTOEXEC_LOCAL).read_bytes()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    tmpdir = Path(tempfile.mkdtemp(prefix="a7c-hook-"))

    cam.sh(f"/bin/busybox mkdir -p {HOOK_BACKUP_DIR}")
    line(f"  备份目录：{HOOK_BACKUP_DIR}（机身内，写坏 /etc 时用得上）")

    old_hook = _cam_read(cam, HOOK_REMOTE, tmpdir)
    if old_hook is None:
        line(f"  {HOOK_REMOTE}: 不存在 → 这台是干净机身，钩子随本脚本第一次写入")
    else:
        old_sha = sha(old_hook)
        local_bak = tmpdir / f"a6400-autoexec.so.before-{stamp}"
        local_bak.write_bytes(old_hook)
        cam.put(local_bak, f"{HOOK_BACKUP_DIR}/a6400-autoexec.so.before-{stamp}")
        line(f"  {HOOK_REMOTE}: 已有 {len(old_hook)} B sha256 {old_sha[:12]}… → 已备份")
        if old_sha == HOOK_SHA:
            line("    是补丁版（/etc/autoexec.sh），仍然重写一遍做通路校验")
        elif old_sha == HOOK_SHA_ORIG:
            line("    是写死 /tmp 的原版 → 正是它导致干净机身不自启，现在替换")
        elif not force:
            line("    ✗ 这是不认识的第三方钩子，不敢覆盖（可能你还在用别的插件）")
            line("      确认要替换：重跑并加 --force-hook")
            line(f"      原字节已存在 {HOOK_BACKUP_DIR}/a6400-autoexec.so.before-{stamp}")
            return False

    line("  → 写 /etc/a6400-autoexec.so")
    cam.put(ROOT / HOOK_LOCAL, HOOK_REMOTE)
    cam.sh(f"chmod 755 {HOOK_REMOTE}")
    back = _cam_read(cam, HOOK_REMOTE, tmpdir)
    if back is None or sha(back) != HOOK_SHA:
        line("  ✗ 钩子读回不一致！停在这里，别冷启动。")
        line(f"     机身内备份：{HOOK_BACKUP_DIR}/a6400-autoexec.so.before-{stamp}")
        line("     回滚办法见 README「装坏了怎么办」")
        return False
    line(f"    ✓ 读回 {len(back)} B，sha256 一致")

    line("  → 写 /etc/autoexec.sh（钩子 exec 的入口）")
    cam.put(ROOT / AUTOEXEC_LOCAL, AUTOEXEC_REMOTE)
    cam.sh(f"chmod 755 {AUTOEXEC_REMOTE}")
    back = _cam_read(cam, AUTOEXEC_REMOTE, tmpdir)
    if back is None or sha(back) != sha(autoexec_new):
        line("  ✗ /etc/autoexec.sh 读回不一致！")
        return False
    line(f"    ✓ 读回 {len(back)} B，sha256 一致")

    line("  → 合并 /etc/ld.so.preload（保留机身原有行）")
    old_preload = _cam_read(cam, PRELOAD_REMOTE, tmpdir)
    if old_preload is None:
        lines_pre = []
        line("    原来没有这个文件，新建")
    else:
        pb = tmpdir / f"ld.so.preload.before-{stamp}"
        pb.write_bytes(old_preload)
        cam.put(pb, f"{HOOK_BACKUP_DIR}/ld.so.preload.before-{stamp}")
        lines_pre = [ln.strip() for ln in old_preload.decode("utf-8", "replace").splitlines() if ln.strip()]
        line(f"    原有 {len(lines_pre)} 行 → 已备份")
    if PRELOAD_LINE in lines_pre:
        line("    已有目标行，仍然重写一遍做通路校验")
    else:
        lines_pre.append(PRELOAD_LINE)
    new_preload = ("\n".join(lines_pre) + "\n").encode("utf-8")
    pl_local = tmpdir / "ld.so.preload.new"
    pl_local.write_bytes(new_preload)
    cam.put(pl_local, PRELOAD_REMOTE)
    cam.sh("sync")
    back = _cam_read(cam, PRELOAD_REMOTE, tmpdir)
    if back is None or PRELOAD_LINE.encode() not in back:
        line("  ✗ preload 读回不含目标行！")
        return False
    line(f"    ✓ 读回 {len(back)} B，含 {PRELOAD_LINE}")
    return True


def upload_all(cam):
    # 干净机身没有 /setting/zvc（FileControl WRITE 会报 error 130）；先建目录。
    cam.sh(f"/bin/busybox mkdir -p {DEST}")
    if cam.sh(f"test -d {DEST} && echo dir-ok || echo dir-missing").strip() != "dir-ok":
        line(f"✗ 无法创建 {DEST}（/setting 只读或 shell 不可用）")
        raise SystemExit(6)
    line(f"✓ {DEST} 目录就绪")
    if cam.sh(f"test -d {RAM} && echo yes || echo no").strip() != "yes":
        line(f"  ! {RAM} 不存在，创建之（req 暂存用）")
        cam.sh(f"/bin/busybox mkdir -p {RAM}")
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
    line("✓ /setting/zvc/zvc-boot.sh 已就位并 chmod 755")


def do_status(cam):
    line(cam.sh("cat /proc/version").strip()[:120])
    line(f"im.elf pid: {cam.sh('pidof im.elf').strip()}")
    line("\n/setting/zvc:")
    line(cam.sh(f"ls -l {DEST} | grep -E 'a7c|zvc' || echo '(empty)'"))
    line("\n开机钩子:")
    line("  " + cam.sh(f"test -f {HOOK_REMOTE} && echo 'hook: yes' || echo 'hook: no'").replace("\n", " "))
    line("  " + cam.sh(f"test -f {AUTOEXEC_REMOTE} && echo 'autoexec.sh: yes' || echo 'autoexec.sh: no'").replace("\n", " "))
    line("  preload: " + (cam.sh(f"cat {PRELOAD_REMOTE} 2>/dev/null || echo '(none)'").strip().replace("\n", " | ") or "(空)"))
    line("  " + cam.sh(f"ls -l {HOOK_REMOTE} 2>/dev/null || echo '(no hook file)'").strip())
    line("\n上次开机自启的证据（/setting/zvc/a7c-look-boot.log 尾部）:")
    line(cam.sh(f"/bin/busybox tail -n 6 {DEST}/a7c-look-boot.log 2>/dev/null || echo '(no log yet)'"))
    pid = cam.sh("pidof im.elf").strip() or "162"
    maps = cam.sh(f"cat /proc/{pid}/maps | grep -i a7c-look-ui2.so")
    line("\n模块是否在内存里：")
    line(maps.strip() if maps.strip() else "  (不在) —— 开机后需要轻触屏幕一次")


def main() -> int:
    ap = argparse.ArgumentParser(description="a7c-look-picker 一键安装")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不连相机")
    ap.add_argument("--no-autostart", action="store_true", help="不装开机钩子、不挂自启")
    ap.add_argument("--status", action="store_true", help="只读体检，不做改动")
    ap.add_argument("--force-hook", action="store_true", help="覆盖不认识的第三方开机钩子")
    a = ap.parse_args()

    line("α7C LOOK Picker · 一键安装")
    line("=" * 46)

    if a.dry_run:
        line("\n将要写入相机 /setting/zvc 的文件：")
        for src, dst in FILES:
            ok = "✓" if (ROOT / src).exists() else "✗"
            size = (ROOT / src).stat().st_size if (ROOT / src).exists() else 0
            line(f"  {ok} {src:<34} {size:>7} B  →  {dst}")
        line("\n开机钩子（让重启后还在）：")
        for src, dst in ((HOOK_LOCAL, HOOK_REMOTE), (AUTOEXEC_LOCAL, AUTOEXEC_REMOTE)):
            ok = "✓" if (ROOT / src).exists() else "✗"
            size = (ROOT / src).stat().st_size if (ROOT / src).exists() else 0
            line(f"  {ok} {src:<34} {size:>7} B  →  {dst}")
        line(f"  ✓ {PRELOAD_REMOTE:<34} {'合并追加':>7}     →  {PRELOAD_LINE}")
        line("\n然后依次：check（只读自检）→ install（装 loader）",
             )
        line(f"最后：{'跳过' if a.no_autostart else '备份原厂脚本并挂开机自启'}")
        line("\n--dry-run 结束，没有连接相机。")
        return 0

    preflight_files()
    check_hook_bytes()
    lc = load_toolkit()
    cam, pid = preflight_camera(lc)

    try:
        if a.status:
            do_status(cam)
            return 0

        if pid != "162":
            line(f"! im.elf pid 是 {pid}，文档里验证过的是 162。地址是按进程基址算的，")
            line("  pid 不同通常没问题，但若下面自检的地址对不上就立刻停。")

        step(1, 4, "写入相机 /setting/zvc")
        upload_all(cam)

        if not a.no_autostart:
            step(2, 4, "装开机钩子（干净机身也能永久自启）")
            if not ensure_boot_hook(cam, force=a.force_hook):
                line("\n✗ 开机钩子没装成。现在停下：RAM 版也没装，机身除了 /setting 里的文件没有改动。")
                line("  排查见 README「开机钩子」一节，或先只装 RAM 版：python install.py --no-autostart")
                return 5
            line("✓ 钩子链完整：preload → /etc/a6400-autoexec.so → /etc/autoexec.sh → zvc-boot.sh")
        else:
            line("\n[跳过开机钩子] 重启后不会自启，长按 MENU 前需手动跑 /setting/zvc/zvc-boot.sh")

        step(3, 4, "只读自检")
        do_check(cam)

        step(4, 4, "装入 im.elf（RAM only）")
        do_install(cam)

        if not a.no_autostart:
            line("\n[+] 挂开机自启")
            do_autostart(cam)

    finally:
        cam.close()

    line("\n" + "=" * 46)
    if a.no_autostart:
        line("装完了（RAM only）。轻触屏幕一次 → 长按 MENU 2 秒。重启即失效。")
    else:
        line("装完了。接下来四步，顺序不能反：")
        line("  1) 拔掉 USB（否则实时取景被挂起，看不到颜色变化）")
        line("  2) 拔电池 10 秒再装回（钩子只在真断电冷启动时第一轮跑）")
        line("  3) 等 30 秒–1 分钟，别按键别戳屏（loader 约 37 秒才换完）")
        line("  4) 半按快门 → 轻触屏幕一次 → 长按 MENU 2 秒 → 浮层出来")
        line("\n验证自启成功：重跑 python install.py --status，看 a7c-look-boot.log 尾部有没有 swap done")
    line("\n回退：浮层里长按 MENU 点「關閉 Look（回原廠）」；冷启动即可清空 RAM。")
    line("      要彻底停用钩子：清空 /etc/ld.so.preload（不要删 .so，见 README）")
    line("风险：没有救砖通道。详见 README。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        line("\n已中断。")
        raise SystemExit(130)
