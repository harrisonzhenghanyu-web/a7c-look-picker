"""Disable / restore the boot hook (inverse of install_hook_fileonly.py).

Two modes:

    python tools/remove_hook_fileonly.py
        rewrite /etc/ld.so.preload from backups/hook/ld.so.preload.before-*
        (or blank it) -> the hook stays on disk but is never loaded again,
        which is how you go back to a stock-booting body.

    python tools/remove_hook_fileonly.py --list
        show the backups available

Why not just delete /etc/a6400-autoexec.so: FileControl has no unlink here, and
/etc and /tmp share one inode on this body, so a stray `rm /tmp/a6400-autoexec.so`
would delete the installed hook too. Blanking the preload is reversible and
cannot leave a half-installed hook behind.
"""
import os
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
BACKUP = ROOT / "backups" / "hook"
LOG = ROOT / "logs" / "remove_hook.log"
LOG.parent.mkdir(parents=True, exist_ok=True)

if "--list" in sys.argv:
    for p in sorted(BACKUP.glob("ld.so.preload.before-*")):
        print(f"{p.name}  {p.stat().st_size} B")
    raise SystemExit(0)

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

PRELOAD_REMOTE = "/etc/ld.so.preload"
PRELOAD_LINE = "/etc/a6400-autoexec.so"
_fh = open(LOG, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


def read(camera, path):
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def complete(camera):
    try:
        cur = read(camera, PRELOAD_REMOTE).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        log(f"/etc/ld.so.preload 读不到（{type(exc).__name__}），无需处理")
        return

    lines = [ln for ln in cur.splitlines() if ln.strip()]
    log("当前 preload：")
    for ln in lines:
        log(f"  | {ln}")

    kept = [ln for ln in lines if PRELOAD_LINE not in ln and "autoexec" not in ln]
    new = ("\n".join(kept) + "\n").encode("utf-8") if kept else b""
    camera.writeFile(PRELOAD_REMOTE, new)
    back = read(camera, PRELOAD_REMOTE).decode("utf-8", "replace")
    log("写回后：")
    for ln in back.splitlines():
        log(f"  | {ln}")
    log("✓ 钩子已停用（文件仍在 /etc，但开机不再加载）")
    log("  想彻底干净：把 dist 里的 hook 删掉需要终端 rm；或留着不管，它不会被加载。")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
