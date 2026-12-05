"""Deploy the V3 look picker to the camera in one FileControl session.

Why FileControl and not a terminal: the service terminal handshake
(ProductInfo 0x00f1) never succeeds on this host, but the file channel
(FileControl 0xff01) carries the bulk pipe fine. The V2 project already
proved this path, so V3 reuses it verbatim.

What it does, in one session:
    1. read /version.txt and refuse to touch anything that is not
       ILCE-7C FW 2.00 (39119_05.2021111501)
    2. pull the files it is about to replace into backup/body-pre-v3/ first
    3. write every V3 file into /setting/zvc
    4. write the chosen look package to /setting/zvc/look-package.bin
    5. write /setting/zvc/active (the package the loader should load)
    6. read everything back and compare md5

Which pack goes in is a choice: --list shows the available packs and
--package picks one. The pack always lands on look-package.bin, so the boot
script and the active pointer do not change when you switch.

The camera drops the USB session when it ends, so everything happens in one
go. After this: unplug USB, pull the battery for 10 s, power on, wait 30 s to
1 min, half press the shutter, tap the screen, then hold MENU for 2 s.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

HOST = os.environ.get(
    "A7C_TOOLKIT_HOST", os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host"))
if HOST not in sys.path:
    sys.path.insert(0, HOST)

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

DEST = "/setting/zvc"
VERSION = "39119_05.2021111501"
ACTIVE = DEST + "/active"
PACKAGE_REMOTE = DEST + "/look-package.bin"
DEFAULT_PACKAGE = "packages/default-18.bin"

BASE_FILES = [
    ("vendor/zvc_fl4.ko", DEST + "/zvc_fl4.ko"),
    ("dist/zvc_v3_loader.elf", DEST + "/zvc_v3_loader"),
    ("dist/a7c-look-v3.so", DEST + "/a7c-look-v3.so"),
    ("dist/req-check.req", DEST + "/a7c-look-check.req"),
    ("dist/req-install.req", DEST + "/a7c-look-install.req"),
    ("dist/req-remove.req", DEST + "/a7c-look-remove.req"),
    ("dist/a7c-look-guard.elf", DEST + "/a7c-look-guard.elf"),
    ("boot/zvc-boot-v3.sh", DEST + "/zvc-boot.sh"),
]

SELECTED = DEFAULT_PACKAGE

# Files this deployment overwrites. They are pulled to the PC first so a
# rollback is always possible without another body backup.
BACKUP_TARGETS = [
    DEST + "/zvc-boot.sh",
    DEST + "/zvc_fl4.ko",
    DEST + "/a7c-look-ui2.so",
    DEST + "/a7c-look-guard.elf",
    DEST + "/a7c-look-install.req",
    DEST + "/a7c-look-check.req",
    DEST + "/a7c-look-remove.req",
]


def files_for(package: str):
    """Every file of one deployment.

    The package always lands on look-package.bin, whatever pack is chosen, so
    the boot script and the active pointer stay the same.
    """
    return BASE_FILES + [(package, PACKAGE_REMOTE)]


def list_packages() -> int:
    print("可用的滤镜包（用 --package 选一个）：")
    for path in sorted((ROOT / "packages").rglob("*.bin")):
        rel = path.relative_to(ROOT).as_posix()
        try:
            info = vpkg.parse_pkg(path.read_bytes())
        except Exception as exc:  # noqa: BLE001
            print("  %-40s 无法解析: %s" % (rel, exc))
            continue
        print("  %-40s %2d 档  file_crc=0x%08x  fingerprint=0x%08x"
              % (rel, info["count"], info["digest"], info["fingerprint"]))
    return 0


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
              "(%s); the addresses are hard coded." % VERSION)
        return

    # --- pull what we are about to overwrite, before we touch anything -----
    backup_dir = ROOT / "backup" / "body-pre-v3"
    backup_dir.mkdir(parents=True, exist_ok=True)
    print("")
    print("step 1: pull the files we are about to replace")
    for remote in BACKUP_TARGETS:
        buf = BytesIO()
        try:
            camera.readFile(remote, buf)
        except Exception:  # noqa: BLE001
            print("  -  %-40s (not on the body)" % remote)
            continue
        data = buf.getvalue()
        name = remote.strip("/").replace("/", "__")
        (backup_dir / name).write_bytes(data)
        print("  +  %-40s %8d B -> backup/body-pre-v3/%s" % (remote, len(data), name))

    ok = True
    print("")
    print("step 2: write the V3 files")
    for src, dst in files_for(SELECTED):
        local = ROOT / src
        if not local.exists():
            print("MISSING local file:", src)
            ok = False
            continue
        new = local.read_bytes()
        try:
            camera.writeFile(dst, new)
        except Exception as exc:  # noqa: BLE001
            print("WRITE FAILED %s: %s" % (dst, exc))
            ok = False
            continue
        buf = BytesIO()
        try:
            camera.readFile(dst, buf)
            back = buf.getvalue()
        except Exception as exc:  # noqa: BLE001
            print("READBACK FAILED %s: %s" % (dst, exc))
            ok = False
            continue
        same = md5(back) == md5(new)
        print("  %s %-40s %7d B  %s" % ("OK  " if same else "DIFF", dst, len(new), md5(new)))
        if not same:
            ok = False

    print("")
    print("step 3: write the active pointer")
    try:
        camera.writeFile(ACTIVE, (PACKAGE_REMOTE + "\n").encode("utf-8"))
        buf = BytesIO()
        camera.readFile(ACTIVE, buf)
        print("  active ->", buf.getvalue().decode("utf-8", "replace").strip())
    except Exception as exc:  # noqa: BLE001
        print("writing the active pointer failed:", exc)
        ok = False

    print("")
    print("RESULT:", "all files written and verified" if ok else "PROBLEMS, see above")
    print("Next: unplug USB, pull the battery for 10 s, power on, wait 30 s to")
    print("1 min, half press the shutter, tap the screen, hold MENU for 2 s.")
    print("The kernel seals the catalogue at boot: swapping the pack needs a")
    print("cold boot, not a reboot.")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", default=DEFAULT_PACKAGE,
                    help="look package to deploy (default: %(default)s)")
    ap.add_argument("--list", action="store_true",
                    help="list the available look packages and exit")
    args = ap.parse_args()

    if args.list:
        return list_packages()

    global SELECTED
    SELECTED = args.package
    pkg = ROOT / SELECTED
    if not pkg.exists():
        print("package not found:", pkg)
        return 2
    data = pkg.read_bytes()
    info = vpkg.parse_pkg(data)
    print("package: %s  looks=%d  file_crc=0x%08x  fingerprint=0x%08x"
          % (SELECTED, info["count"], info["digest"], info["fingerprint"]))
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
