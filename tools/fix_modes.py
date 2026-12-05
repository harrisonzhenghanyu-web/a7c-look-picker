"""Set the executable bit on the files the V3 deployment wrote.

FileControl (0xff01) writes bytes but does not carry a mode, so a file
written that way can land without the execute bit. That matters here:

  * /etc/autoexec.sh waits for "test -x /setting/zvc/zvc-boot.sh" and gives
    up after 30 s, so a non-executable boot script means the picker never
    starts at all -- a silent no-op, not an error.
  * the boot script itself chmods the loader and the staged overlay, but it
    cannot chmod itself.

The native service shell on this body does work (the stage0 preflight proved
it), so the fix is a plain chmod there. Read-only first: ls -l before and
after, so the state is recorded either way.

    python tools/fix_modes.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

HOST = os.environ.get(
    "A7C_TOOLKIT_HOST", os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host"))
VENDOR = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\vendor\Sony-PMCA-RE")
for _p in (HOST, VENDOR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import zve10_common as common  # noqa: E402
import zve10_senser  # noqa: E402

zve10_senser.install()

from pmca.commands.usb import senserShellCommand  # noqa: E402

DEST = "/setting/zvc"

# The boot script has to be executable: /etc/autoexec.sh waits for it with
# "test -x". The loader and the guard are chmodded by the boot script at
# boot, but doing it now means the very first boot already has them right.
NEED_X = [
    DEST + "/zvc-boot.sh",
    DEST + "/zvc_v3_loader",
    DEST + "/a7c-look-guard.elf",
]

# The overlay is dlopen()ed, not executed: 644 is correct for it.
NEED_644 = [
    DEST + "/a7c-look-v3.so",
]


def main() -> int:
    state = {}

    def complete(camera):
        dev = camera.dev
        try:
            dev.driver.backend.dev.default_timeout = 30000
        except AttributeError:
            pass
        try:
            camera.setTerminalEnable(True)
        except Exception as exc:  # noqa: BLE001
            print("terminal enable failed:", type(exc).__name__, exc)
            return
        time.sleep(1.0)
        common.drain(dev, 0.7)

        def sh(name, text, timeout=45):
            out = common.command(dev, name, text, timeout)
            print("--- %s (rc=%s)" % (text, out["exit_code"]))
            for line in out["output"].strip().splitlines():
                print("    " + line)
            return out

        print("=== before ===")
        sh("ls", "ls -l %s/zvc-boot.sh %s/zvc_v3_loader %s/a7c-look-guard.elf %s/a7c-look-v3.so" % (DEST, DEST, DEST, DEST))
        state["before"] = True

        for path in NEED_X:
            sh("chmod", "chmod 755 %s" % path)
        for path in NEED_644:
            sh("chmod", "chmod 644 %s" % path)
        sh("sync", "sync")

        print("=== after ===")
        sh("ls2", "ls -l %s/zvc-boot.sh %s/zvc_v3_loader %s/a7c-look-guard.elf %s/a7c-look-v3.so" % (DEST, DEST, DEST, DEST))
        try:
            camera.setTerminalEnable(False)
        except Exception:  # noqa: BLE001
            pass

    senserShellCommand(driverName="libusb", complete=complete)
    if not state:
        print("FAILED: the terminal never answered")
        return 1
    print("done")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print("EXCEPTION:", type(exc).__name__, exc)
        raise SystemExit(1)
