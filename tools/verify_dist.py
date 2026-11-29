#!/usr/bin/env python3
"""Verify the request files in dist/ against their payload.

Each .req is:
    <8I>  magic=0x4d544852, version=1, op, payload_len, 0, fnv1a, capacity, 0
    then payload_len bytes of ARM payload

Checks
    · magic / version
    · payload length matches the header and is 4-byte aligned, <= 2296
    · FNV-1a 32 matches
    · the module path and the entry symbol really are inside the payload
      (rodata is folded into .text by native_ui_payload.ld)
    · all three reqs carry the identical payload

Usage: python tools/verify_dist.py [dist/]
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

MAGIC = 0x4d544852
OPS = {0: "check", 1: "install", 2: "remove"}
MAX_PAYLOAD = 2296


def fnv1a(data: bytes) -> int:
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def main(argv) -> int:
    dist = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "dist"
    reqs = sorted(dist.glob("*.req"))
    if not reqs:
        print("no .req files in", dist)
        return 1

    payloads = {}
    bad = 0
    for req in reqs:
        raw = req.read_bytes()
        hdr = struct.unpack("<8I", raw[:32])
        magic, version, op, length, reserved, checksum, capacity, pad = hdr
        body = raw[32:]
        name = OPS.get(op, "op%d" % op)
        ok = True
        if magic != MAGIC:
            print("%-18s BAD magic %#x" % (req.name, magic)); ok = False
        if version != 1:
            print("%-18s BAD version %d" % (req.name, version)); ok = False
        if length != len(body):
            print("%-18s BAD len hdr=%d body=%d" % (req.name, length, len(body))); ok = False
        if length % 4 or length > MAX_PAYLOAD:
            print("%-18s BAD payload size %d" % (req.name, length)); ok = False
        if checksum != fnv1a(body):
            print("%-18s BAD checksum %08x != %08x" % (req.name, checksum, fnv1a(body))); ok = False
        payloads.setdefault(body, []).append(req.name)
        print("%-18s op=%-7s len=%-5d capacity=%-4d fnv=%08x %s"
              % (req.name, name, length, capacity, checksum, "OK" if ok else "FAIL"))
        bad += 0 if ok else 1

    if len(payloads) > 1:
        print("FAIL: reqs do not share one payload:", [v for v in payloads.values()])
        bad += 1
    else:
        body = next(iter(payloads))
        print("\nshared payload: %d bytes" % len(body))
        for needle in (b"/tmp_bt/a7c-look-ui2.so", b"a7c_look_attach_v1"):
            print("  contains %-26s %s" % (needle.decode(), needle in body))

    print("\nresult:", "OK" if bad == 0 else "%d problem(s)" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
