"""Deploy v1.1 without the service terminal.

The terminal handshake (ProductInfo 0x00f1) is what keeps failing on this host,
but the file channel is a different function code (FileControl 0xff01) and the
bulk pipe has already carried 516-byte packets fine. So: authenticate, then use
writeFile/readFile directly.

Safety: the module currently on the body is read back and kept in
backups/ before anything is written, so a bad write can be undone over the same
channel (service mode lives in the firmware, not the UI that we replace).
"""
import os
import hashlib
import sys
import time
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "fileonly.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
BACKUP = Path(__file__).resolve().parent.parent / "backups"
BACKUP.mkdir(parents=True, exist_ok=True)
_fh = open(LOG, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

LOCAL = Path(sys.argv[1]) if len(sys.argv) > 1 else dt.LOCAL
REMOTE = sys.argv[2] if len(sys.argv) > 2 else "/setting/zvc/a7c-look-ui2.so"
OLD = BACKUP / (Path(REMOTE).name + ".before-" + time.strftime("%Y%m%d-%H%M%S"))


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def complete(camera):
    dev = camera.dev
    log("camera:", type(camera).__name__, "dev:", type(dev).__name__)

    log("step 1: read /version.txt over FileControl")
    t0 = time.monotonic()
    try:
        v = camera.readFile("/version.txt")
        log("  ->", repr(v[:48]), "%.2fs" % (time.monotonic() - t0))
    except Exception as e:  # noqa: BLE001
        log("  FAILED:", type(e).__name__, e, "%.2fs" % (time.monotonic() - t0))
        return

    log("step 2: read the module now on the body")
    try:
        buf = BytesIO()
        camera.readFile(REMOTE, buf)
        old = buf.getvalue()
        OLD.write_bytes(old)
        log("  got %d bytes md5=%s -> %s" % (len(old), md5(old), OLD))
    except Exception as e:  # noqa: BLE001
        log("  FAILED:", type(e).__name__, e)
        return

    new = LOCAL.read_bytes()
    log("step 3: write", LOCAL.name, len(new), md5(new))
    try:
        camera.writeFile(REMOTE, new)
        log("  writeFile returned")
    except Exception as e:  # noqa: BLE001
        log("  FAILED:", type(e).__name__, e)
        return

    log("step 4: read back and compare")
    try:
        buf = BytesIO()
        camera.readFile(REMOTE, buf)
        back = buf.getvalue()
        log("  got %d bytes md5=%s" % (len(back), md5(back)))
        log("  " + ("MATCH" if md5(back) == md5(new) else "MISMATCH"))
    except Exception as e:  # noqa: BLE001
        log("  verify FAILED:", type(e).__name__, e)


def main():
    log("opening service session (no terminal enable)")
    senserShellCommand(driverName="libusb", complete=complete)


try:
    main()
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    log("done")
    _fh.close()
