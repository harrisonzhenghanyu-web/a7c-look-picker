"""One-shot diagnostic + deploy for v1.1, tolerant of desynchronised replies.

Previous failures: ``setTerminalEnable`` exchanges a ProductInfo packet whose
reply did not match the request's sequence/function, which permanently kills
the channel. Two likely causes are (a) stale frames left in the endpoint by an
aborted session and (b) the reply header being read with the wrong framing.

This script:
  1. replaces the senser reader with a tolerant variant that logs every
     mismatch and keeps reading instead of dying,
  2. drains the terminal endpoint before enabling it,
  3. retries the enable up to 3 times,
  4. proves the shell with ``echo``,
  5. only then backs up the on-body module, uploads the new one, and checks md5.

Every received frame header is hexdumped, so one USB session yields the answer.
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
from io import BytesIO
from pathlib import Path

HOST = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host")
VENDOR = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\vendor\Sony-PMCA-RE")
os.environ.setdefault("A7C_TOOLKIT_HOST", HOST)
for _p in (HOST, VENDOR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import zve10_senser  # noqa: E402
from zve10_senser import LengthDelimitedSenserDevice  # noqa: E402

FRAMES: list[str] = []


class TolerantSenserDevice(LengthDelimitedSenserDevice):
    """Same framing, but a mismatched reply is logged and skipped."""

    MAX_SKIP = 12
    DEADLINE_S = 20.0

    def _exchange(self, pFunc, data, oData):
        while data != b"":
            header = self.SenserPacketHeader.pack(
                size=len(data), pFunc=pFunc, sequence=self._sequence,
                version=0, miconType=0, offsetType=0, response=0)
            self.driver.write(header + data[:self.SenserMaxSize])
            data = data[self.SenserMaxSize:]

        out = BytesIO() if oData is None else oData
        min_size = 0 if self.driver.getId()[1] == 0x0336 else self.SenserMinSize
        deadline = time.monotonic() + self.DEADLINE_S
        skipped = 0
        while True:
            padding = max(min_size - self.SenserPacketHeader.size, 0)
            want = self.SenserPacketHeader.size + padding
            head = b""
            while len(head) < want:
                if time.monotonic() > deadline:
                    raise RuntimeError("Senser reply timeout (skipped %d frames)" % skipped)
                more = self._read_nonempty(want - len(head))
                head += more
            raw = head[:self.SenserPacketHeader.size]
            FRAMES.append("pFunc=%#x seq=%d head=%s" % (pFunc, self._sequence, raw.hex(" ")))
            reply = self.SenserPacketHeader.unpack(raw)
            if reply.sequence != self._sequence or reply.pFunc != pFunc:
                skipped += 1
                if skipped > self.MAX_SKIP:
                    raise RuntimeError("no matching Senser reply after %d frames" % skipped)
                continue
            out.write(head[self.SenserPacketHeader.size:])
            done = padding
            data_len = min(reply.size, self.SenserMaxSize)
            chunk = self.SenserChunkSize - min_size
            while done < data_len:
                take = min(data_len - done, chunk)
                out.write(self._read_all(take))
                done += take
                chunk = self.SenserChunkSize
            if reply.size <= self.SenserMaxSize:
                break
        self._sequence += 1
        return reply.response, out.getvalue() if oData is None else None


def install_tolerant() -> None:
    from pmca.commands import usb as pmca_usb
    pmca_usb.SonySenserDevice = TolerantSenserDevice
    # Camera.open() calls zve10_senser.install(), which would swap the class back
    zve10_senser.install = lambda *a, **k: False


ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "build" / "a7c-look-ui2.so"
DEST = "/setting/zvc"
NAME = "a7c-look-ui2.so"


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def drain_dev(dev, seconds: float = 2.0, quiet_after: int = 2) -> bytes:
    """Read the terminal endpoint until it has been silent for a while."""
    buf = bytearray()
    deadline = time.monotonic() + seconds
    quiet = 0
    while time.monotonic() < deadline and quiet < quiet_after:
        chunk = dev.readTerminal()
        if chunk:
            buf.extend(chunk)
            quiet = 0
        else:
            quiet += 1
    return bytes(buf)


def main() -> int:
    print("framing:", zve10_senser.choice(), "-> tolerant reader installed")
    install_tolerant()
    import a7c_lookctl as lc

    c = lc.Camera().open()
    cam, dev = c._camera, c._camera.dev
    print("dev:", type(dev).__name__, "camera:", type(cam).__name__)
    try:
        print("getId:", dev.driver.getId())
    except Exception as e:  # noqa: BLE001
        print("getId err:", e)

    pre = drain_dev(dev, 2.0)
    print("pre-drain:", len(pre), repr(pre[:120]))
    print("frames so far:", FRAMES[-6:])

    enabled = False
    for attempt in range(1, 4):
        try:
            cam.setTerminalEnable(True)
            enabled = True
            print("enable attempt %d: ok" % attempt)
            break
        except Exception as e:  # noqa: BLE001
            print("enable attempt %d failed: %s: %s" % (attempt, type(e).__name__, e))
            print("  frames:", FRAMES[-8:])
            pre = drain_dev(dev, 1.0)
            if pre:
                print("  drained:", len(pre), repr(pre[:120]))
            time.sleep(0.6)

    if not enabled:
        print("FAIL: product-info terminal change rejected; trying the adjust-control switch alone")
        for block, code, data, label in (
            (0x601, 0x1f, b"\x02", "adjust senser term mode = 2"),
            (0, 0x00f1, b"\x01", "product info term change = 1"),
        ):
            try:
                cam._sendAdjustControlPacket(block, code, data) if block else cam._sendProductInfoPacket(block, code, data)
                print("  %s -> accepted" % label)
                enabled = True
                break
            except Exception as e:  # noqa: BLE001
                print("  %s -> %s: %s" % (label, type(e).__name__, e))
                print("  frames:", FRAMES[-4:])

    if not enabled:
        print("FAIL: terminal never enabled")
        return 2

    time.sleep(1.0)
    post = drain_dev(dev, 1.0)
    if post:
        print("post-enable output:", repr(post[:200]))

    # prove the shell before touching any file
    ok = False
    for attempt in range(1, 4):
        try:
            up = c.sh("cat /proc/uptime", timeout=45)
            print("uptime:", up)
            ok = True
            break
        except Exception as e:  # noqa: BLE001
            print("shell attempt %d failed: %s" % (attempt, e))
            try:
                cam.setTerminalEnable(True)
            except Exception as e2:  # noqa: BLE001
                print("  re-enable failed:", e2)
            time.sleep(2.0)
    if not ok:
        print("FAIL: shell never answered")
        print("frames:", FRAMES[-12:])
        return 3

    data = LOCAL.read_bytes()
    print("local:", NAME, len(data), md5(data))
    c.sh("test -f %s/%s.v10 || cp -f %s/%s %s/%s.v10" % (DEST, NAME, DEST, NAME, DEST, NAME))
    print(c.sh("ls -l %s/%s*" % (DEST, NAME)))
    c.put(LOCAL, "%s/%s" % (DEST, NAME))
    c.sh("sync")
    remote = c.sh("md5sum %s/%s" % (DEST, NAME)).split()
    print("remote md5:", remote[0] if remote else "?")
    if not remote or remote[0] != md5(data):
        print("FAIL: md5 mismatch")
        return 4
    print(c.sh("ls -l %s/%s" % (DEST, NAME)))
    print("OK: deployed -- power-cycle the body to load it")
    return 0


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 1
    except Exception as exc:  # noqa: BLE001
        print("EXCEPTION:", type(exc).__name__, exc)
        rc = 9
    finally:
        print("\nreceived frames (%d):" % len(FRAMES))
        for f in FRAMES[-20:]:
            print(" ", f)
    raise SystemExit(rc)
