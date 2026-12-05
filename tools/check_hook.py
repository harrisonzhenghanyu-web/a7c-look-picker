"""Check whether this body actually has a boot hook that runs /setting/zvc/zvc-boot.sh.

链路（v2.0.1 起由 install.py 一次装好，不用再借 A6400/film 的钩子）：

    /etc/ld.so.preload -> /etc/a6400-autoexec.so -> exec /etc/autoexec.sh
                            -> /setting/zvc/zvc-boot.sh

关键判据不是"钩子在不在"，而是"钩子里写的入口路径是不是 /etc/autoexec.sh"。
写死 /tmp/autoexec.sh 的那版在干净机身上必然扑空（A7C-000），本脚本会把
这种情况单独指出来。

Reads only. FileControl (0xff01) — no service terminal needed.

    python tools/check_hook.py
"""
import os
import hashlib
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = Path(__file__).resolve().parent.parent / "logs" / "check_hook.log"
_fh = open(OUT, "w", encoding="utf-8")

SHA_ETC = "160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883"
SHA_TMP = "f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7"


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

# Files that matter for autostart on this body
PROBE = [
    ("/version.txt", "body firmware tag"),
    ("/setting/zvc/zvc-boot.sh", "our boot script (picks 18 looks + swaps loader)"),
    ("/setting/zvc/zvc-boot.sh.bak", "backup of the pre-existing boot script"),
    ("/etc/ld.so.preload", "loader hook list (this is what makes it run at boot)"),
    ("/etc/a6400-autoexec.so", "boot hook shared object"),
    ("/etc/autoexec.sh", "entry script the hook exec's (must be here, not in /tmp)"),
    ("/tmp/disable_hook", "kill switch (must NOT exist)"),
]


def read_bytes(camera, path):
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def complete(camera):
    results = {}
    for path, what in PROBE:
        try:
            data = read_bytes(camera, path)
        except Exception as exc:  # noqa: BLE001
            log(f"?  {path:<34} 读不到（{type(exc).__name__}）")
            results[path] = None
            continue
        results[path] = data
        if path.endswith(".sh") or path == "/etc/ld.so.preload":
            text = data.decode("utf-8", "replace")
            log(f"✓  {path:<34} {len(data)} B")
            for line in text.splitlines()[:12]:
                log(f"      | {line}")
        elif path.endswith(".txt"):
            log(f"✓  {path:<34} {data.decode('utf-8', 'replace').strip()}")
        else:
            log(f"✓  {path:<34} {len(data)} B")

    log("")
    preload = results.get("/etc/ld.so.preload")
    hook = results.get("/etc/a6400-autoexec.so")
    entry = results.get("/etc/autoexec.sh")
    boot = results.get("/setting/zvc/zvc-boot.sh")
    disabled = results.get("/tmp/disable_hook") is not None

    has_preload = bool(preload) and (
        b"autoexec" in preload or b"ld.so" in preload or len(preload.strip()) > 0
    )
    has_hook = hook is not None and len(hook) > 0
    hook_sha = hashlib.sha256(hook).hexdigest() if has_hook else ""
    has_entry = entry is not None and len(entry) > 0

    log("结论：")
    log(f"  zvc-boot.sh        : {'有' if boot else '没有（尚未安装本插件）'}")
    log(f"  /etc/ld.so.preload : {'有，会预加载 autoexec' if has_preload else '没有 / 为空'}")
    if not has_hook:
        log("  钩子 .so           : 没有")
    elif hook_sha == SHA_ETC:
        log(f"  钩子 .so           : 有，补丁版（入口 /etc/autoexec.sh，sha256 {hook_sha[:12]}…）")
    elif hook_sha == SHA_TMP:
        log(f"  钩子 .so           : 有，但**是写死 /tmp 的原版**（sha256 {hook_sha[:12]}…）")
        log("                       → 干净机身上开机 500 秒也不会被调用，插 USB 才撞得出来（A7C-000）")
        log("                       → python tools/patch_boot_hook.py 后重跑 tools/install_hook_fileonly.py")
    else:
        log(f"  钩子 .so           : 有，第三方版本（sha256 {hook_sha[:12]}…，不是本仓库发的）")
    log(f"  /etc/autoexec.sh   : {'有' if has_entry else '没有 —— 钩子 exec 不到东西，开机不会自启'}")
    log(f"  /tmp/disable_hook  : {'存在 → 本次开机不会自启' if disabled else '不存在（正常）'}")
    log("")
    if boot and has_preload and has_hook and has_entry and hook_sha == SHA_ETC and not disabled:
        log("  → 三件套齐全且是 /etc 版，冷启动会自启（记得等 30 s–1 min 再操作）")
    elif boot and has_hook and hook_sha == SHA_TMP:
        log("  → 钩子是 /tmp 版：干净机身上不会自启。跑 python tools/install_hook_fileonly.py 换成 /etc 版。")
    elif boot and not (has_preload and has_hook and has_entry):
        log("  → 插件文件在，但钩子链不完整：重启后不会自启。")
        log("     跑一次 python tools/install_hook_fileonly.py 补齐三件套。")
    else:
        log("  → 信息不足，按上面每行自行判断。")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
