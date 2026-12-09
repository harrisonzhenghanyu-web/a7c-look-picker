#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Can the body reach the SD card with ordinary POSIX paths?

The package format doc says the card is not a normal Linux path and that
reading it may need the libInfraFsys bridge.  That is a record to verify, not
a verdict, so this probe just asks the body over its native shell: what is
mounted, what is under /media, and whether a directory listing works.

    python tools/probe_sdcard.py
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

COMMANDS = [
    ("mounts", "cat /proc/mounts"),
    ("root", "ls -l /"),
    ("media", "ls -l /media"),
    ("media-sdcard", "ls -l /media/sdcard"),
    ("removable", "ls -l /removable"),
    ("removable-SD", "ls -l /removable/SD"),
    ("storage", "ls -l /storage"),
    ("card-ZVC", "ls -l /media/sdcard/ZVC"),
    ("card-root", "ls /media/sdcard | head -30"),
    ("partitions", "cat /proc/partitions"),
    ("dev-mmc", "ls -l /dev/mmc* 2>&1"),
    ("dev-sd", "ls -l /dev/sd* 2>&1"),
    ("mnt", "ls -l /mnt 2>&1"),
    ("data", "ls -l /data 2>&1"),
    ("mmcblk", "cat /sys/block/mmcblk0/size 2>&1"),
]


def complete(camera):
    dev = camera.dev
    try:
        dev.driver.backend.dev.default_timeout = 30000
    except AttributeError:
        pass
    camera.setTerminalEnable(True)
    time.sleep(1.0)
    common.drain(dev, 0.7)
    for name, text in COMMANDS:
        try:
            out = common.command(dev, name, text, 40)
        except Exception as exc:  # noqa: BLE001
            print("  --- %-34s EXC %s: %s" % (text, type(exc).__name__, exc))
            continue
        print("  --- %s (rc=%s)" % (text, out.get("exit_code")))
        for line in out.get("output", "").strip().splitlines()[:30]:
            print("      " + line)
    try:
        camera.setTerminalEnable(False)
    except Exception:  # noqa: BLE001
        pass


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    print("EXCEPTION:", type(exc).__name__, exc)
