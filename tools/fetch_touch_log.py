"""Read the whole V3 touch trace off the body and summarise it.

    python tools/fetch_touch_log.py
"""
from __future__ import annotations

import os
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "backup"
PATH_ON_BODY = "/setting/zvc/v3/touch.log"

ZONE = {0: "NONE", 1: "ROW", 2: "PREV", 3: "NEXT", 4: "TRACK", 5: "MINUS",
        6: "PLUS", 7: "TOGGLE", 8: "CLOSE"}


def complete(camera):
    buf = BytesIO()
    try:
        camera.readFile(PATH_ON_BODY, buf)
    except Exception as exc:  # noqa: BLE001
        print("cannot read the trace:", exc)
        return
    data = buf.getvalue()
    OUT.mkdir(parents=True, exist_ok=True)
    keep = OUT / "touch-log-latest.txt"
    keep.write_bytes(data)
    print("%s: %d B -> %s" % (PATH_ON_BODY, len(data), keep))

    lines = data.decode("utf-8", "replace").splitlines()
    new_style = [l for l in lines if " z0=" in l]
    old_style = [l for l in lines if " z0=" not in l]
    print("lines: %d (old format %d, new format %d)"
          % (len(lines), len(old_style), len(new_style)))

    hist = {}
    for l in new_style:
        parts = dict(kv.split("=", 1) for kv in l.split() if "=" in kv)
        if "z" in parts:
            z = int(parts["z"])
            hist[ZONE.get(z, str(z))] = hist.get(ZONE.get(z, str(z)), 0) + 1
    print("hit zones (new format):", hist)

    strengths = {}
    for l in new_style:
        parts = dict(kv.split("=", 1) for kv in l.split() if "=" in kv)
        if "str" in parts:
            strengths[parts["str"]] = strengths.get(parts["str"], 0) + 1
    print("strength values seen:", strengths)

    counts = {}
    for l in new_style:
        parts = dict(kv.split("=", 1) for kv in l.split() if "=" in kv)
        if "n" in parts:
            counts[parts["n"]] = counts.get(parts["n"], 0) + 1
    print("manifest look count seen:", counts)

    print("--- last 40 lines of the new format ---")
    for l in new_style[-40:]:
        print("   " + l)


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)