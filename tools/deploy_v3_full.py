"""One camera session, the whole deployment.

The body leaves USB as soon as the service session ends, so everything that
has to happen on the camera happens in this one go:

    1. read the evidence of the last session (touch trace, manifest, loader
       log) and copy the touch trace to the PC
    2. pull the files that are about to be replaced into backup/body-pre-v3/
    3. write the V3 files and read every one of them back (md5)
    4. write the active package pointer
    5. check the file modes with the native shell and fix them if needed

FileControl (0xff01) carries the bytes but no mode: a file it creates
lands without the execute bit. The boot script waits for "test -x", so a
non-executable one means the picker never starts. Overwriting an existing
file keeps its mode, so the modes only have to be repaired when a file is
new.

    python tools/deploy_v3_full.py --package packages/default-18.bin
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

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

DEST = "/setting/zvc"
VERSION = "39119_05.2021111501"
ACTIVE = DEST + "/active"
PACKAGE_REMOTE = DEST + "/look-package.bin"
DEFAULT_PACKAGE = "packages/default-18.bin"
# Every pack also goes onto the body, so a later switch needs nothing but
# a new pointer and a cold boot. The kernel seals the catalogue at boot,
# so only one pack can be live at a time.
PACKS_DIR = DEST + "/packs"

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

BACKUP_TARGETS = [
    DEST + "/zvc-boot.sh",
    DEST + "/zvc_fl4.ko",
    DEST + "/a7c-look-ui2.so",
    DEST + "/a7c-look-guard.elf",
    DEST + "/a7c-look-install.req",
    DEST + "/a7c-look-check.req",
    DEST + "/a7c-look-remove.req",
    DEST + "/a7c-look-v3.so",
]

# What the last session left behind. The touch trace is the evidence for
# the touch problems, so it is copied to the PC before anything is written.
EVIDENCE = [
    ("/setting/zvc/v3/touch.log", "touch trace of the last session", True),
    ("/setting/zvc/look-manifest.txt", "manifest", True),
    ("/setting/zvc/load.log", "loader log", True),
    ("/setting/zvc/look-strength.txt", "strength memory", True),
]

NEED_X = [
    DEST + "/zvc-boot.sh",
    DEST + "/zvc_v3_loader",
    DEST + "/a7c-look-guard.elf",
]

NEED_644 = [
    DEST + "/a7c-look-v3.so",
    DEST + "/look-package.bin",
    DEST + "/active",
    DEST + "/look-strength.txt",
]

# The overlay remembers the strength of every slot in this file, so a slot
# left at 10 % by an earlier test would show a different picture than the
# one the package carries.  --reset-strength writes every slot back to 100 %
# (LOOK_STR_MAX = 10) in the same session.
STRENGTH_REMOTE = DEST + "/look-strength.txt"
LOOK_MAX = 18
LOOK_STR_MAX = 10



EXTRA_PACKS = []

class _ExtraPack(argparse.Action):
    """Keep an extra pack in the packs folder of the body as well."""

    def __call__(self, parser, namespace, values, option_string=None):
        EXTRA_PACKS.append(str(Path(values).resolve()))


def all_packages():
    """Every pack we ship, newest first: the active one and the upstream
    """
    packs = [ROOT / "packages" / "default-18.bin"]
    upstream = ROOT / "packages" / "upstream"
    if upstream.is_dir():
        packs += sorted(upstream.glob("*.bin"))
    packs += [Path(p) for p in EXTRA_PACKS]
    return packs


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


ZONE_NAMES = {0: "NONE", 1: "ROW", 2: "PREV", 3: "NEXT", 4: "TRACK",
              5: "MINUS", 6: "PLUS", 7: "TOGGLE", 8: "CLOSE"}


def summarise_touch(data: bytes) -> None:
    """Zone histogram of the trace: which controls the finger actually hit."""
    lines = data.decode("utf-8", "replace").splitlines()
    new = [l for l in lines if " z0=" in l]
    hist = {}
    strengths = {}
    counts = {}
    for line in new:
        parts = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        if "z" in parts:
            name = ZONE_NAMES.get(int(parts["z"]), parts["z"])
            hist[name] = hist.get(name, 0) + 1
        if "str" in parts:
            strengths[parts["str"]] = strengths.get(parts["str"], 0) + 1
        if "n" in parts:
            counts[parts["n"]] = counts.get(parts["n"], 0) + 1
    print("     lines: %d total, %d in the current format" % (len(lines), len(new)))
    print("     hits:", hist)
    print("     strength values:", sorted(strengths.items(), key=lambda kv: int(kv[0])))
    print("     manifest look count:", counts)


def read_remote(camera, path):
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def ensure_dest_dir(camera) -> bool:
    """Create DEST on the body through the native shell.  Best-effort.

    FileControl (0xff01) cannot create a directory: on a body without
    /setting/zvc every write is refused with "Senser file control error
    130".  The native shell can create it.  We only get here after a write
    has already failed, so a body that already has the directory never
    goes near the terminal channel at all.
    """
    print("  --- %s is missing; creating it with the native shell" % DEST)
    try:
        dev = camera.dev
        camera.setTerminalEnable(True)
        time.sleep(0.6)
        common.drain(dev, 0.4)
        try:
            out = common.command(dev, "mkdir",
                                 "/bin/busybox mkdir -p %s" % DEST, 45)
            print("  --- mkdir rc=%s" % out.get("exit_code"))
            return out.get("exit_code") == 0
        finally:
            try:
                camera.setTerminalEnable(False)
            except Exception:  # noqa: BLE001
                pass
    except Exception as exc:  # noqa: BLE001
        print("  --- the native shell is not usable: %s" % (type(exc).__name__,))
    return False


def write_to_body(camera, dst, data, dir_state) -> None:
    """writeFile, with one mkdir-and-retry for a clean body.

    dir_state is a one-element list holding the outcome of the first mkdir
    attempt: None = not tried yet, True = the directory is there now,
    False = do not try again.
    """
    try:
        camera.writeFile(dst, data)
        return
    except Exception as exc:  # noqa: BLE001
        first = exc
    if dir_state[0] is None:
        dir_state[0] = ensure_dest_dir(camera)
        if dir_state[0]:
            try:
                camera.writeFile(dst, data)
                print("     (created %s first, then wrote the file)" % DEST)
                return
            except Exception as exc:  # noqa: BLE001
                first = exc
    raise first


def complete(camera):
    ok = True

    # --- 0. refuse to touch a body we do not know ---------------------
    version = read_remote(camera, "/version.txt").decode("utf-8", "replace")
    print("camera version:", version.strip()[:80])
    if VERSION not in version:
        print("REFUSING: this build is only for ILCE-7C FW 2.00 (%s)" % VERSION)
        return

    # --- 1. the evidence of the last session --------------------------
    print("")
    print("step 1: read the evidence of the last session")
    evidence_dir = ROOT / "backup"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for path, what, as_text in EVIDENCE:
        try:
            data = read_remote(camera, path)
        except Exception as exc:  # noqa: BLE001
            print("  -  %-38s 读不到 (%s)" % (path, type(exc).__name__))
            continue
        print("  +  %-38s %6d B  %s" % (path, len(data), what))
        if path.endswith("touch.log"):
            keep = evidence_dir / "touch-log-pre-v3.txt"
            keep.write_bytes(data)
            print("     -> %s" % keep)
            summarise_touch(data)
        if as_text:
            text = data.decode("utf-8", "replace")
            for line in text.splitlines()[-25:]:
                print("        | " + line)

    # --- 2. back up what we are about to replace ----------------------
    backup_dir = ROOT / "backup" / "body-pre-v3"
    backup_dir.mkdir(parents=True, exist_ok=True)
    print("")
    print("step 2: pull the files we are about to replace")
    for remote in BACKUP_TARGETS:
        try:
            data = read_remote(camera, remote)
        except Exception:  # noqa: BLE001
            print("  -  %-38s (not on the body)" % remote)
            continue
        name = remote.strip("/").replace("/", "__")
        (backup_dir / name).write_bytes(data)
        print("  +  %-38s %7d B -> backup/body-pre-v3/%s" % (remote, len(data), name))

    # --- 3. write ------------------------------------------------------
    package = SELECTED
    packs = all_packages()
    files = BASE_FILES + [(package, PACKAGE_REMOTE)]
    files += [(str(p.relative_to(ROOT)).replace("\\", "/"),
               PACKS_DIR + "/" + p.name) for p in packs]
    print("")
    print("step 3: write the V3 files")
    dir_state = [None]   # None = mkdir not tried yet, True = it exists now
    for src, dst in files:
        local = ROOT / src
        if not local.exists():
            print("  MISSING local file:", src)
            ok = False
            continue
        new = local.read_bytes()
        try:
            write_to_body(camera, dst, new, dir_state)
        except Exception as exc:  # noqa: BLE001
            # The packs directory may not exist on the body yet: FileControl
            # cannot create a directory and the mkdir needs the native shell.
            # Fall back to the flat directory so a pack always lands.
            if PACKS_DIR in dst:
                fallback = dst.replace(PACKS_DIR + "/", DEST + "/")
                try:
                    write_to_body(camera, fallback, new, dir_state)
                except Exception as exc2:  # noqa: BLE001
                    print("  WRITE FAILED %s (%s) and %s (%s)"
                          % (dst, exc, fallback, exc2))
                    ok = False
                    continue
                dst = fallback
                print("  (%s does not exist -> wrote to %s)" % (PACKS_DIR, dst))
            else:
                print("  WRITE FAILED %s: %s" % (dst, exc))
                ok = False
                continue
        try:
            back = read_remote(camera, dst)
        except Exception as exc:  # noqa: BLE001
            print("  READBACK FAILED %s: %s" % (dst, exc))
            ok = False
            continue
        same = md5(back) == md5(new)
        print("  %s %-38s %7d B  %s" % ("OK  " if same else "DIFF", dst,
                                       len(new), md5(new)))
        if not same:
            ok = False

    print("")
    print("step 4: write the active pointer")
    try:
        camera.writeFile(ACTIVE, (PACKAGE_REMOTE + "\n").encode("utf-8"))
        print("  active ->", read_remote(camera, ACTIVE).decode("utf-8", "replace").strip())
    except Exception as exc:  # noqa: BLE001
        print("  writing the active pointer failed:", exc)
        ok = False

    # --- 4b: put every slot back to 100 % ------------------------------
    # The overlay remembers the strength of every slot, so a slot left at
    # 10 % by an earlier test would show a picture the package does not
    # carry.  Writing the memory here keeps the reset in the same session.
    if RESET_STRENGTH:
        print("")
        print("step 4b: reset the strength memory to 100 %")
        nl = chr(10)
        want = ["%d %d" % (slot, LOOK_STR_MAX) for slot in range(1, LOOK_MAX + 1)]
        text = nl.join(want) + nl

        def read_strength():
            try:
                raw = read_remote(camera, STRENGTH_REMOTE).decode("utf-8", "replace")
            except Exception as exc:  # noqa: BLE001
                return None, "%s: %s" % (type(exc).__name__, exc)
            return [l.strip() for l in raw.splitlines() if l.strip()], None

        def write_strength_shell():
            # FileControl refused this file once on the body, so the native
            # shell is the fallback: it can write the file the way the
            # overlay does.
            dev = camera.dev
            camera.setTerminalEnable(True)
            time.sleep(0.6)
            common.drain(dev, 0.4)
            try:
                body = " ".join("'%s'" % line for line in want)
                out = common.command(dev, "strength",
                                     "printf '%%s\n' %s > %s"
                                     % (body, STRENGTH_REMOTE), 45)
                print("  --- shell write (rc=%s)" % out["exit_code"])
                return True
            finally:
                try:
                    camera.setTerminalEnable(False)
                except Exception:  # noqa: BLE001
                    pass

        got, err = read_strength()
        if got == want:
            print("  OK   already %d slots, all at %d %%"
                  % (len(want), LOOK_STR_MAX * 10))
        else:
            try:
                camera.writeFile(STRENGTH_REMOTE, text.encode("utf-8"))
                print("  wrote the file with FileControl")
            except Exception as exc:  # noqa: BLE001
                print("  the FileControl write failed (%s: %s); trying the "
                      "native shell" % (type(exc).__name__, exc))
                try:
                    write_strength_shell()
                except Exception as exc2:  # noqa: BLE001
                    print("  the shell write failed: %s: %s"
                          % (type(exc2).__name__, exc2))
            got, err = read_strength()
            if got == want:
                print("  OK   %d slots, all at %d %%"
                      % (len(got), LOOK_STR_MAX * 10))
            else:
                print("  DIFF  the strength memory is not at %d %%: %s"
                      % (LOOK_STR_MAX * 10, got if got is not None else err))
                ok = False

    # --- 5. the modes --------------------------------------------------
    print("")
    print("step 5: check and repair the file modes")
    try:
        dev = camera.dev
        try:
            dev.driver.backend.dev.default_timeout = 30000
        except AttributeError:
            pass
        camera.setTerminalEnable(True)
        time.sleep(1.0)
        common.drain(dev, 0.7)

        def sh(name, text, timeout=45):
            out = common.command(dev, name, text, timeout)
            print("  --- %s (rc=%s)" % (text, out["exit_code"]))
            for line in out["output"].strip().splitlines():
                print("      " + line)
            return out

        sh("ls", "ls -l %s/zvc-boot.sh %s/zvc_v3_loader %s/a7c-look-guard.elf %s/a7c-look-v3.so %s/look-package.bin"
           % (DEST, DEST, DEST, DEST, DEST))
        for path in NEED_X:
            sh("chmod", "chmod 755 %s" % path)
        for path in NEED_644:
            sh("chmod", "chmod 644 %s" % path)
        for p in all_packages():
            sh("chmod-pack", "chmod 644 %s/%s" % (PACKS_DIR, p.name))
        sh("mkdir", "mkdir -p %s %s/v3" % (PACKS_DIR, DEST))
        sh("sync", "sync")
        sh("ls2", "ls -l %s/zvc-boot.sh %s/zvc_v3_loader %s/a7c-look-guard.elf %s/a7c-look-v3.so %s/look-package.bin"
           % (DEST, DEST, DEST, DEST, DEST))
        try:
            camera.setTerminalEnable(False)
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        print("  the native shell did not answer: %s: %s" % (type(exc).__name__, exc))
        print("  the files are written; run tools/fix_modes.py in a later session")

    print("")
    print("RESULT:", "all files written and verified" if ok else "PROBLEMS, see above")
    print("Next: unplug USB, pull the battery for 10 s, power on, wait 30 s to")
    print("1 min, half press the shutter, tap the screen, then hold MENU for 2 s.")
    print("The kernel seals the catalogue at boot: swapping the pack needs a")
    print("cold boot, not a reboot.")


SELECTED = DEFAULT_PACKAGE
RESET_STRENGTH = False


def main() -> int:
    global SELECTED, RESET_STRENGTH
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", default=DEFAULT_PACKAGE,
                    help="look package to deploy (default: %(default)s)")
    ap.add_argument("--extra-pack", action=_ExtraPack, metavar="PATH",
                    help="keep this pack in the packs folder of the body too")
    ap.add_argument("--reset-strength", action="store_true",
                    help="write every slot back to 100 % strength")
    args = ap.parse_args()
    RESET_STRENGTH = args.reset_strength
    SELECTED = args.package
    pkg = ROOT / SELECTED
    if not pkg.exists():
        print("package not found:", pkg)
        return 2
    info = vpkg.parse_pkg(pkg.read_bytes())
    print("package: %s  looks=%d  file_crc=0x%08x  fingerprint=0x%08x"
          % (SELECTED, info["count"], info["digest"], info["fingerprint"]))
    print("opening service session")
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