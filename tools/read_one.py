"""Print one file from the body verbatim (FileControl only)."""
import os
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = Path(__file__).resolve().parent.parent / "logs" / "read_file.log"
_fh = open(OUT, "w", encoding="utf-8")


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

TARGET = sys.argv[1] if len(sys.argv) > 1 else "/setting/zvc/zvc-boot.sh"


def complete(camera):
    buf = BytesIO()
    camera.readFile(TARGET, buf)
    log(buf.getvalue().decode("utf-8", "replace"))


try:
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    _fh.close()
