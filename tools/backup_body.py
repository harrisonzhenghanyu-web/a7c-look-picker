"""Pull the body's current /setting/zvc and hook files to the PC before we
overwrite anything.

Nothing is written to the body: this is a read-only snapshot of the files the
V3 deployment is about to replace, so a rollback is always possible.

    python tools/backup_body.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

from pmca.commands.usb import senserShellCommand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "backup" / "body-pre-v3"

# Everything the V3 deployment touches, plus the hook chain and the V2 files
# that V3 does not replace (we keep them so V2 can be restored).
FILES = [
    "/setting/zvc/zvc-boot.sh",
    "/setting/zvc/zvc_fl4.ko",
    "/setting/zvc/a7c-look-ui2.so",
    "/setting/zvc/a7c-look-guard.elf",
    "/setting/zvc/a7c-look-install.req",
    "/setting/zvc/a7c-look-check.req",
    "/setting/zvc/a7c-look-remove.req",
    "/setting/zvc/zvc_all_sel1.elf",
    "/setting/zvc/zvc-boot.log",
    "/setting/zvc/a7c-look-boot.log",
    "/etc/ld.so.preload",
    "/etc/a6400-autoexec.so",
    "/etc/autoexec.sh",
    "/version.txt",
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}

    def complete(camera):
        for remote in FILES:
            buf = BytesIO()
            try:
                camera.readFile(remote, buf)
            except Exception as exc:  # noqa: BLE001
                print(f"-  {remote:<40} 读不到 ({type(exc).__name__})")
                continue
            data = buf.getvalue()
            name = remote.strip("/").replace("/", "__")
            (OUT / name).write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            manifest[remote] = {"file": name, "size": len(data), "sha256": digest}
            print(f"+  {remote:<40} {len(data):>8} B  sha256 {digest[:16]}")

    senserShellCommand(driverName="libusb", complete=complete)
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nsaved {len(manifest)} files to {OUT}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print("EXCEPTION:", type(exc).__name__, exc)
        raise SystemExit(1)
