"""Put the previous module back over the FileControl channel.

Uses backups/a7c-look-ui2.so.v10-from-body, the copy read back from the body
before v1.1 was written. Same terminal-free path as the deploy, so it works
even if the new UI misbehaves -- service mode lives in the firmware, not in the
UI module.
"""
import os
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

LOG = Path(__file__).resolve().parent.parent / "logs" / "restore.log"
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

REMOTE = "/setting/zvc/a7c-look-ui2.so"
OLD = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    __file__).resolve().parent.parent / "backups" / "a7c-look-ui2.so.v10-from-body"


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def complete(camera):
    old = OLD.read_bytes()
    log("restoring %d bytes md5=%s" % (len(old), md5(old)))
    camera.writeFile(REMOTE, old)
    log("writeFile returned")
    data = camera.readFile(REMOTE)
    log("readback %d bytes md5=%s" % (len(data), md5(data)))
    log("MATCH" if md5(data) == md5(old) else "MISMATCH")


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
