#!/usr/bin/env python3
"""Bake an 18-slot ZVLOOK01 .bin pack directly into LookPicker.mod v2.3.1.

Preserves ALL upstream v1.0.1 / LookPicker v2.3.1 code, hooks, RLC1 relocs,
and LOOK_LOG.TSV features while replacing:
  - Embedded zvc_look_names[18][24]   at file offset 24756 (0x60b4)
  - Embedded zvc_look_packets[18][2048] at file offset 25888 (0x6520)
  - SMOD v2 header code FNV-1a checksum at file offset 48 (0x30)
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

MOD_IN = Path(r"d:\A7C项目开发\V5.2\merged_v1.0.1_V5.2\v0.3-sd-boot\sd_card_files\mods\LookPicker.mod")
BIN_IN = Path(r"d:\A7C项目开发\V5.2\merged_v1.0.1_V5.2\v0.3-sd-boot\sd_card_files\ZVC\内置优化V5.bin")
MOD_OUT = Path(r"d:\A7C项目开发\V5.3\build\look_picker\LookPicker.mod")

NAMES_OFF = 24756
NAME_STRIDE = 24
PKTS_OFF = 25888
PKT_BYTES = 2048
SLOT_COUNT = 18
HDR_END = 68 + 40  # SMOD v2 header (68) + 1 hook record (40)


def fnv1a_32(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def enc_utf8_trunc(text: str, cap: int) -> bytes:
    out = bytearray()
    for ch in text:
        b = ch.encode("utf-8")
        if len(out) + len(b) > cap:
            break
        out += b
    return bytes(out).ljust(cap + 1, b"\x00")


def build_pkt(rec: bytes, slot_idx: int) -> bytes:
    # Verified against src/mods/look_picker/zvc_sd.h: zvc_bundle_build_pkt()
    pkt = bytearray(PKT_BYTES)
    struct.pack_into("<I", pkt, 0, slot_idx)
    pkt[4:8] = rec[100:104]       # has_grid
    pkt[8:26] = rec[112:130]      # matrix[9]
    pkt[26:42] = rec[132:148]     # chroma[8]
    pkt[42:44] = b"\x00\x00"
    pkt[44:2048] = rec[148:2152]  # gamma[96] + grid[405]
    return bytes(pkt)


def main() -> int:
    mod = bytearray(MOD_IN.read_bytes())
    bundle = BIN_IN.read_bytes()

    magic, ver, flags, name, code_size, old_fnv, bss_size, on_off, off_off, hook_count = struct.unpack_from(
        "<III32sIIIIII", mod, 0
    )
    if magic != 0x444F4D53 or ver != 2 or hook_count != 1:
        raise SystemExit(f"Unexpected LookPicker.mod header: magic={hex(magic)} ver={ver} hooks={hook_count}")
    actual_old_fnv = fnv1a_32(bytes(mod[HDR_END : HDR_END + code_size]))
    if actual_old_fnv != old_fnv:
        raise SystemExit(f"Source LookPicker.mod FNV mismatch: {hex(actual_old_fnv)} != {hex(old_fnv)}")
    if PKTS_OFF + SLOT_COUNT * PKT_BYTES != HDR_END + code_size:
        raise SystemExit("PKTS_OFF does not end at code_end!")

    if bundle[:8] != b"ZVLOOK01":
        raise SystemExit(f"Invalid ZVLOOK01 magic: {bundle[:8]!r}")
    cnt = struct.unpack_from("<I", bundle, 12)[0]
    if cnt != SLOT_COUNT or len(bundle) != 20 + SLOT_COUNT * 2156 + 4:
        raise SystemExit(f"Unexpected bundle count/size: cnt={cnt}, len={len(bundle)}")

    # Double-check existing slot_idx sequence in LookPicker.mod before patching
    for i in range(SLOT_COUNT):
        cur_idx = struct.unpack_from("<I", mod, PKTS_OFF + i * PKT_BYTES)[0]
        if cur_idx != i:
            raise SystemExit(f"Unexpected existing slot_idx at slot {i}: {cur_idx}")

    # Replace names table and packets table
    new_names = bytearray()
    new_pkts = bytearray()
    print("=== Baking 18 looks from 内置优化V5.bin into LookPicker.mod v2.3.1 ===")
    for i in range(SLOT_COUNT):
        rec = bundle[20 + i * 2156 : 20 + (i + 1) * 2156]
        disp = rec[32:64].split(b"\x00")[0].decode("utf-8", errors="replace")
        has_grid = struct.unpack_from("<I", rec, 100)[0]
        g48 = struct.unpack_from("<I", rec, 148 + 48 * 4)[0]
        m = struct.unpack_from("<9h", rec, 112)
        rs = (m[0] + m[1] + m[2], m[3] + m[4] + m[5], m[6] + m[7] + m[8])
        print(f"  {i+1:02d} {disp:<16s} grid={has_grid} g48={g48:3d} rowSums={rs}")
        new_names.extend(enc_utf8_trunc(disp, NAME_STRIDE - 1))
        new_pkts.extend(build_pkt(rec, i))

    mod[NAMES_OFF : NAMES_OFF + SLOT_COUNT * NAME_STRIDE] = new_names
    mod[PKTS_OFF : PKTS_OFF + SLOT_COUNT * PKT_BYTES] = new_pkts

    # Update SMOD v2 code FNV-1a checksum (offset 48)
    new_fnv = fnv1a_32(bytes(mod[HDR_END : HDR_END + code_size]))
    struct.pack_into("<I", mod, 48, new_fnv)

    MOD_OUT.parent.mkdir(parents=True, exist_ok=True)
    MOD_OUT.write_bytes(mod)
    sha = hashlib.sha256(mod).hexdigest()
    print(f"\nWrote {MOD_OUT}")
    print(f"  size={len(mod)} B  old_fnv={hex(old_fnv)}  new_fnv={hex(new_fnv)}")
    print(f"  sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
