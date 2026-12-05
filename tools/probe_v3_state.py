"""Read the V3 runtime state off the body (read-only).

    python tools/probe_v3_state.py
"""
from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

TARGETS = [
    ("/setting/zvc/load.log", "loader result"),
    ("/setting/zvc/look-manifest.txt", "manifest (persistent copy)"),
    ("/tmp_bt/a7c-v3/manifest.txt", "manifest (runtime copy)"),
    ("/setting/zvc/v3/touch.log", "touch trace"),
    ("/setting/zvc/look-strength.txt", "strength memory"),
]


def complete(camera):
    for path, what in TARGETS:
        buf = BytesIO()
        try:
            camera.readFile(path, buf)
        except Exception as exc:  # noqa: BLE001
            print("=== %s -> 读不到 (%s)" % (path, type(exc).__name__))
            continue
        data = buf.getvalue()
        text = data.decode("utf-8", "replace")
        print("=== %s (%d B) %s" % (path, len(data), what))
        lines = text.splitlines()
        if len(lines) > 30:
            lines = lines[:30] + ["... (%d more lines)" % (len(text.splitlines()) - 30)]
        for line in lines:
            print("   " + line)
        print("")

    for path, what in (("/setting/zvc/a7c-look-boot.log", "overlay boot log"),
                       ("/setting/zvc/zvc-boot.log", "boot log")):
        buf = BytesIO()
        try:
            camera.readFile(path, buf)
        except Exception as exc:  # noqa: BLE001
            print("=== %s -> 读不到 (%s)" % (path, type(exc).__name__))
            continue
        text = buf.getvalue().decode("utf-8", "replace")
        print("=== %s (%d B) %s [tail]" % (path, len(text), what))
        for line in text.splitlines()[-25:]:
            print("   " + line)
        print("")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)
