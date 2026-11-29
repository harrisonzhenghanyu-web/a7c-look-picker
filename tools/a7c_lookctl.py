#!/usr/bin/env python3
"""Camera-side control for the a7c-look picker.

Talks to the body over USB in Sony *service mode* through the PMCA console
toolkit, runs shell commands, and does file transfer with its own chunked
protocol. Nothing here touches the firmware image.

Prereqs
    zve10_senser / zve10_common importable (Sony PMCA toolchain, e.g.
    https://github.com/.../zv-e10-toolkit), and the camera on USB.

Usage
    python a7c_lookctl.py status
    python a7c_lookctl.py upload  --guard path/to/a7c-look-guard.elf
    python a7c_lookctl.py check
    python a7c_lookctl.py install
    python a7c_lookctl.py remove  --film-req path/to/a6400-remove-persist.req
    python a7c_lookctl.py dbg
    python a7c_lookctl.py pull    --out pull/
    python a7c_lookctl.py shell "cat /proc/uptime"

Env
    A7C_TOOLKIT_HOST   dir containing zve10_senser.py / zve10_common.py
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
DEST = "/setting/zvc"
RAM = "/tmp_bt"
REQUEST = RAM + "/a6400-ui-load.req"

HOST = os.environ.get("A7C_TOOLKIT_HOST", "")
if HOST:
    sys.path.insert(0, HOST)
import zve10_senser  # noqa: E402
import zve10_common as common  # noqa: E402


class Camera:
    def __init__(self):
        self.dev = None
        self.n = 0

    def open(self):
        zve10_senser.install()
        from pmca.commands.usb import senserShellCommand
        senserShellCommand(driverName="libusb", complete=self._bind)
        if self.dev is None:
            raise SystemExit("camera not found (USB plugged in? service mode?)")
        self.setterminal(True)
        time.sleep(1.0)
        common.drain(self.dev, 0.7)
        return self

    def _bind(self, camera):
        self.dev = camera.dev
        self._camera = camera

    def setterminal(self, on: bool):
        try:
            self._camera.setTerminalEnable(on)
        except Exception:
            pass

    def sh(self, cmd: str, timeout: int = 120) -> str:
        self.n += 1
        out = common.command(self.dev, "op%d" % self.n, cmd, timeout)
        return (out.get("output") or "").strip()

    def put(self, local: Path, dest: str):
        self._camera.writeFile(dest, Path(local).read_bytes())

    def get(self, remote: str, local: Path):
        local.parent.mkdir(parents=True, exist_ok=True)
        with open(local, "wb") as fh:
            self._camera.readFile(remote, fh)

    def close(self):
        self.setterminal(False)


def status(c: Camera):
    print("uptime:", c.sh("cat /proc/uptime"))
    print("\nboot log:\n" + c.sh("cat %s/zvc-boot.log 2>&1" % DEST)[-1200:])
    print("\npicker log:\n" + c.sh("cat %s/a7c-look-boot.log 2>&1" % DEST)[-1200:])
    pid = c.sh("pidof im.elf")
    print("\nim.elf pid:", pid)
    print("\nmaps:\n" + c.sh("cat /proc/%s/maps | grep -i a7c-look" % (pid or "162")))
    print("\nram:\n" + c.sh("ls -l %s | grep -i a7c" % RAM))


def upload(c: Camera, guard: Path | None):
    mapping = {
        "a7c-look-ui2.so": "a7c-look-ui2.so",
        "req-check.req": "a7c-look-check.req",
        "req-install.req": "a7c-look-install.req",
        "req-remove.req": "a7c-look-remove.req",
    }
    for src, dst in mapping.items():
        c.put(DIST / src, "%s/%s" % (DEST, dst))
        print("uploaded", src, "->", dst)
    if guard:
        c.put(guard, DEST + "/a7c-look-guard.elf")
        print("uploaded", guard.name, "-> a7c-look-guard.elf")
    c.sh("chmod 755 %s/a7c-look-ui2.so %s/a7c-look-guard.elf; ls -l %s | grep a7c" % (DEST, DEST, DEST))
    c.sh("sync")


def _run_req(c: Camera, req: str):
    c.sh("cp -f %s %s; chmod 755 %s/a7c-look-guard.elf" % (req, REQUEST, DEST))
    print(c.sh("%s/a7c-look-guard.elf" % DEST, timeout=300))


def install(c: Camera):
    _run_req(c, DEST + "/a7c-look-install.req")


def check(c: Camera):
    _run_req(c, DEST + "/a7c-look-check.req")


def remove(c: Camera, film_req: Path | None):
    if film_req:
        c.put(film_req, RAM + "/a6400-remove-persist.req")
        req = RAM + "/a6400-remove-persist.req"
    else:
        req = DEST + "/a7c-look-remove.req"
    _run_req(c, req)


def dbg(c: Camera, out: Path):
    pid = c.sh("pidof im.elf") or "162"
    maps = c.sh("cat /proc/%s/maps | grep -i a7c-look-ui2.so" % pid)
    base = None
    for line in maps.splitlines():
        m = re.match(r"^([0-9a-f]+)-[0-9a-f]+\s+r-xp", line)
        if m:
            base = int(m.group(1), 16)
            break
    if base is None:
        print("module not in memory yet -- touch the screen once after boot")
        return
    c.sh("rm -f %s/dbg.bin; dd if=/proc/%s/mem of=%s/dbg.bin bs=1 skip=%d count=32"
         % (RAM, pid, RAM, base + 0x3550))
    c.get(RAM + "/dbg.bin", out)
    words = struct.unpack("<8i", out.read_bytes()[:32])
    print("base=%#x  dbg=%s" % (base, words))
    print("  touches=%d highlight_row=%d sel=%d write_rc=%d ticks=%d ok=%d fail=%d"
          % (words[1], words[2], words[3], words[4], words[5], words[6], words[7]))


def pull(c: Camera, out: Path):
    for remote, name, size in (
        (DEST + "/zvc-boot.sh", "zvc-boot.sh", 1600),
        (DEST + "/a7c-look-boot.log", "a7c-look-boot.log", 8192),
        (DEST + "/zvc-boot.log", "zvc-boot.log", 8192),
    ):
        c.sh("rm -f %s/%s.dump; dd if=%s of=%s/%s.dump bs=1 count=%d 2>&1"
             % (RAM, name, remote, RAM, name, size))
        c.get("%s/%s.dump" % (RAM, name), out / name)
        print("pulled", name, (out / name).stat().st_size)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["status", "upload", "install", "check",
                                        "remove", "dbg", "pull", "shell"])
    ap.add_argument("arg", nargs="*")
    ap.add_argument("--guard", type=Path)
    ap.add_argument("--film-req", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "pull")
    a = ap.parse_args()

    c = Camera().open()
    try:
        if a.command == "status":
            status(c)
        elif a.command == "upload":
            upload(c, a.guard)
        elif a.command == "install":
            install(c)
        elif a.command == "check":
            check(c)
        elif a.command == "remove":
            remove(c, a.film_req)
        elif a.command == "dbg":
            dbg(c, a.out / "dbg.bin")
        elif a.command == "pull":
            pull(c, a.out)
        elif a.command == "shell":
            print(c.sh(" ".join(a.arg)))
    finally:
        c.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
