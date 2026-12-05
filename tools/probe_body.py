"""Read-only health check of the A7C body over FileControl (0xff01).

Touches nothing: it only reads files that already exist and prints their
size + digest, so we know what the body looks like before we write.

    python tools/probe_body.py
"""
from __future__ import annotations

import hashlib
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

# (remote path, what it tells us, print text?)
PROBE = [
    ("/version.txt", "body firmware tag", True),
    ("/setting/zvc/zvc-boot.sh", "current boot script", True),
    ("/setting/zvc/zvc-boot.sh.bak", "backup of the pre-existing boot script", True),
    ("/setting/zvc/load.log", "last loader run", True),
    ("/setting/zvc/zvc-boot.log", "last boot log", True),
    ("/setting/zvc/a7c-look-boot.log", "last overlay/guard log", True),
    ("/setting/zvc/look-manifest.txt", "look manifest", True),
    ("/setting/zvc/active", "active package pointer", True),
    ("/setting/zvc/look-strength.txt", "strength memory", True),
    ("/setting/zvc/look-package.bin", "current package", False),
    ("/setting/zvc/a7c-look-v3.so", "V3 overlay", False),
    ("/setting/zvc/a7c-look-ui2.so", "V2 overlay", False),
    ("/setting/zvc/zvc_v3_loader", "V3 loader", False),
    ("/setting/zvc/zvc_fl4.ko", "kernel module", False),
    ("/etc/ld.so.preload", "hook list", True),
    ("/etc/a6400-autoexec.so", "boot hook so", False),
    ("/etc/autoexec.sh", "hook entry script", True),
    ("/tmp/disable_hook", "kill switch (must NOT exist)", False),
]


def complete(camera):
    for path, what, as_text in PROBE:
        buf = BytesIO()
        try:
            camera.readFile(path, buf)
        except Exception as exc:  # noqa: BLE001
            print(f"-  {path:<34} {what}: 读不到 ({type(exc).__name__})")
            continue
        data = buf.getvalue()
        print(f"+  {path:<34} {len(data):>8} B  md5={hashlib.md5(data).hexdigest()[:12]}  {what}")
        if as_text:
            text = data.decode("utf-8", "replace")
            for line in text.splitlines()[:20]:
                print("      | " + line)
    # try to read a directory: some firmwares answer with a listing
    for d in ("/setting/zvc", "/setting"):
        try:
            buf = BytesIO()
            camera.readFile(d, buf)
            blob = buf.getvalue()
            print(f"?  dir {d}: {len(blob)} B -> {blob[:200]!r}")
        except Exception as exc:  # noqa: BLE001
            print(f"?  dir {d}: 读不到 ({type(exc).__name__})")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)
