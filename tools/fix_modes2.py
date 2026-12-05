"""Second mode pass: the files FileControl created from scratch.

The first pass showed that a file written over an existing one keeps its old
mode, while a file created new lands as "---x-----x" (0111). The boot script
and the guard survived because they already existed; the package and the
active pointer did not.

Root ignores the permission bits, so the loader (which runs from the boot
script, as root) can read the package either way. But 0111 on the package
means nobody else can read it, and the overlay writes its state files into
/setting/zvc, so the modes are set explicitly here instead of relying on
whoever created the file.

Also creates /setting/zvc/v3/ for the overlay's touch trace, which the
overlay does not create itself.

    python tools/fix_modes2.py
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

# Data files: readable by everyone, writable by their owner. The loader reads
# the package and the active pointer; the overlay reads the manifest and
# writes the strength file.
DATA_FILES = [
    DEST + "/look-package.bin",
    DEST + "/active",
    DEST + "/a7c-look-v3.so",
    DEST + "/a7c-look-check.req",
    DEST + "/a7c-look-install.req",
    DEST + "/a7c-look-remove.req",
    DEST + "/zvc_fl4.ko",
]

EXE_FILES = [
    DEST + "/zvc-boot.sh",
    DEST + "/zvc_v3_loader",
    DEST + "/a7c-look-guard.elf",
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
        sh("ls0", "ls -l %s/look-package.bin %s/active %s/zvc_fl4.ko" % (DEST, DEST, DEST))
        state["before"] = True

        for path in DATA_FILES:
            sh("chmod", "chmod 644 %s" % path)
        for path in EXE_FILES:
            sh("chmod", "chmod 755 %s" % path)

        print("=== create the overlay trace directory ===")
        sh("mkdir", "mkdir -p %s/v3" % DEST)
        sh("chmod", "chmod 755 %s/v3" % DEST)
        sh("sync", "sync")

        print("=== after ===")
        sh("ls1", "ls -l %s/look-package.bin %s/active %s/zvc_fl4.ko %s/a7c-look-v3.so" % (DEST, DEST, DEST, DEST))
        sh("ls2", "ls -ld %s/v3" % DEST)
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
