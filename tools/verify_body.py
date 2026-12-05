"""Verify what the body actually holds after a deployment.

Read-only: the manifest, the loader log, the active pointer and the file
modes of everything we installed.

    python tools/verify_body.py
"""
from __future__ import annotations

import os
import sys
import time
from io import BytesIO
from pathlib import Path

HOST = os.environ.get(
    "A7C_TOOLKIT_HOST", os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host"))
VENDOR = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\vendor\Sony-PMCA-RE")
for _p in (HOST, VENDOR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

import zve10_common as common  # noqa: E402
from pmca.commands.usb import senserShellCommand  # noqa: E402

DEST = "/setting/zvc"

TEXT = [
    "/setting/zvc/load.log",
    "/setting/zvc/look-manifest.txt",
    "/setting/zvc/active",
    "/setting/zvc/look-strength.txt",
]


def complete(camera):
    for path in TEXT:
        buf = BytesIO()
        try:
            camera.readFile(path, buf)
        except Exception as exc:  # noqa: BLE001
            print("=== %s -> 读不到 (%s)" % (path, type(exc).__name__))
            continue
        text = buf.getvalue().decode("utf-8", "replace")
        print("=== %s (%d B)" % (path, len(text)))
        for line in text.splitlines()[-25:]:
            print("   " + line)
        print("")

    try:
        dev = camera.dev
        try:
            dev.driver.backend.dev.default_timeout = 30000
        except AttributeError:
            pass
        camera.setTerminalEnable(True)
        time.sleep(1.0)
        common.drain(dev, 0.7)
        ls_main = ("ls -l %s/zvc-boot.sh %s/zvc_v3_loader %s/a7c-look-guard.elf"
                   " %s/a7c-look-v3.so %s/look-package.bin %s/active"
                   % (DEST, DEST, DEST, DEST, DEST, DEST))
        for name, text in (("ls-packs", "ls -l %s/packs" % DEST),
                           ("ls-main", ls_main),
                           ("ls-v3", "ls -l %s/v3" % DEST)):
            out = common.command(dev, name, text, 45)
            print("--- %s (rc=%s)" % (text, out["exit_code"]))
            for line in out["output"].strip().splitlines():
                print("    " + line)
        try:
            camera.setTerminalEnable(False)
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        print("the native shell did not answer: %s: %s" % (type(exc).__name__, exc))


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)