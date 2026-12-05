#!/usr/bin/env python3
"""Deploy the V3 look picker to the camera in one FileControl session.

Why FileControl and not a terminal: the service terminal handshake
(ProductInfo 0x00f1) never succeeds on this host, but the file channel
(FileControl 0xff01) carries the bulk pipe fine. The V2 project already
proved this path, so V3 reuses it verbatim.

What it does, in one session:
    1. read /version.txt and refuse to touch anything that is not
       ILCE-7C FW 2.00 (39119_05.2021111501)
    2. write every V3 file into /setting/zvc
    3. write /setting/zvc/active (the package the loader should load)
    4. read everything back and compare md5

The camera drops the USB session when it ends, so everything happens in one
go. After this: unplug USB, pull the battery for 10 s, power on, wait 30 s to
1 min, half press the shutter, tap the screen, then hold MENU for 2 s.
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

HOST = os.environ.get(
    "A7C_TOOLKIT_HOST", r"C:\Users\z\a7c-work\zv-e10-toolkit-main\linux\host")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

DEST = "/setting/zvc"
VERSION = "39119_05.2021111501"
ACTIVE = f"{DEST}/active"

FILES = [
    ("vendor/zvc_fl4.ko", f"{DEST}/zvc_fl4.ko"),
    ("dist/zvc_v3_loader.elf", f"{DEST}/zvc_v3_loader"),
    ("dist/a7c-look-v3.so", f"{DEST}/a7c-look-v3.so"),
    ("dist/req-check.req", f"{DEST}/a7c-look-check.req"),
    ("dist/req-install.req", f"{DEST}/a7c-look-install.req"),
    ("dist/req-remove.req", f"{DEST}/a7c-look-remove.req"),
    ("dist/a7c-look-guard.elf", f"{DEST}/a7c-look-guard.elf"),
    ("packages/default-18.bin", f"{DEST}/look-package.bin"),
    ("boot/zvc-boot-v3.sh", f"{DEST}/zvc-boot.sh"),
]


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def complete(camera) -> None:
    try:
        version = camera.readFile("/version.txt")
    except Exception as exc:  # noqa: BLE001
        print("cannot read /version.txt:", exc)
        return
    text = version.decode("utf-8", "replace")
    print("camera version:", text.strip()[:80])
    if VERSION not in text:
        print("REFUSING: this build is only for ILCE-7C FW 2.00 "
              f"({VERSION}); the addresses are hard coded.")
        return

    ok = True
    for src, dst in FILES:
        local = ROOT / src
        if not local.exists():
            print("MISSING local file:", src)
            ok = False
            continue
        new = local.read_bytes()
        try:
            camera.writeFile(dst, new)
        except Exception as exc:  # noqa: BLE001
            print(f"WRITE FAILED {dst}: {exc}")
            ok = False
            continue
        buf = BytesIO()
        try:
            camera.readFile(dst, buf)
            back = buf.getvalue()
        except Exception as exc:  # noqa: BLE001
            print(f"READBACK FAILED {dst}: {exc}")
            ok = False
            continue
        same = md5(back) == md5(new)
        print(f"  {'OK  ' if same else 'DIFF'} {dst:<40} {len(new):>7} B  {md5(new)}")
        if not same:
            ok = False

    package = f"{DEST}/look-package.bin"
    try:
        camera.writeFile(ACTIVE, (package + "\n").encode("utf-8"))
        buf = BytesIO()
        camera.readFile(ACTIVE, buf)
        print("  active ->", buf.getvalue().decode("utf-8", "replace").strip())
    except Exception as exc:  # noqa: BLE001
        print("writing the active pointer failed:", exc)
        ok = False

    print("RESULT:", "all files written and verified" if ok else "PROBLEMS, see above")
    print("Next: unplug USB, pull the battery for 10 s, power on, wait 30 s to")
    print("1 min, half press the shutter, tap the screen, hold MENU for 2 s.")


def main() -> int:
    print("opening service session (no terminal enable)")
    senserShellCommand(driverName="libusb", complete=complete)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print("EXCEPTION:", type(exc).__name__, exc)
        raise SystemExit(1)
