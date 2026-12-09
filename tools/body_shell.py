#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Run shell commands on the body over its native terminal channel.

The toolkit can read files, but the boot log and the mount table are
easier to pull as plain text.  Every command goes to the body's own
busybox shell, so this works in service mode the same way
probe_sdcard.py does.

    python tools/body_shell.py "cat /setting/zvc/zvc-boot.log" "ls -l /media"

The body's shell eats the quotes and has no tail/timeout/grep -E, so send
one plain command per call and do not quote a regex that holds a pipe.
'''
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

HOST = os.environ.get(
    "A7C_TOOLKIT_HOST", os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host"))
VENDOR = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\vendor\Sony-PMCA-RE")
for _p in (HOST, VENDOR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

import zve10_common as common  # noqa: E402
from pmca.commands.usb import senserShellCommand  # noqa: E402

COMMANDS = sys.argv[1:] or ["cat /setting/zvc/zvc-boot.log"]


def complete(camera):
    dev = camera.dev
    try:
        dev.driver.backend.dev.default_timeout = 30000
    except AttributeError:
        pass
    camera.setTerminalEnable(True)
    time.sleep(1.0)
    common.drain(dev, 0.7)
    for text in COMMANDS:
        try:
            out = common.command(dev, "shell", text, 60)
        except Exception as exc:  # noqa: BLE001
            print("  --- %s EXC %s: %s" % (text, type(exc).__name__, exc))
            continue
        print("  --- %s (rc=%s)" % (text, out.get("exit_code")))
        for line in out.get("output", "").splitlines():
            print("      " + line)
    try:
        camera.setTerminalEnable(False)
    except Exception:  # noqa: BLE001
        pass


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)
