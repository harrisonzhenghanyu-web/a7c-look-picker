#!/usr/bin/env python3
"""Extract the original 18-look preset from upstream LookPicker.mod v2.3.1
into a standard ZVLOOK01 bundle: 旧版内置包.bin.
"""
from __future__ import annotations

import hashlib
import importlib.util
import struct
import zlib
from pathlib import Path

MOD_ORIG = Path(r"d:\A7C项目开发\V5.2\merged_v1.0.1_V5.2\v0.3-sd-boot\sd_card_files\mods\LookPicker.mod")
OUT_BIN = Path(r"d:\A7C项目开发\V5.3\packs\旧版内置包.bin")
NAMES_OFF = 24756
NAME_STRIDE = 24
PKTS_OFF = 25888
PKT_BYTES = 2048
SLOT_COUNT = 18

IDS = [
    "orig-sony-st",
    "orig-sony-pt",
    "orig-sony-nt",
    "orig-sony-fl",
    "orig-sony-fl2",
    "orig-sony-fl3",
    "orig-sony-in",
    "orig-sony-sh",
    "orig-fuji-cc",
    "orig-fuji-nc",
    "orig-fuji-nn",
    "orig-fuji-astia",
    "orig-fuji-velvia",
    "orig-fuji-pronh",
    "orig-fuji-prons",
    "orig-fuji-provia",
    "orig-gr-pos",
    "orig-gr-neg",
]


def enc_z(s: str, n: int) -> bytes:
    b = s.encode("utf-8")[: n - 1]
    return b.ljust(n, b"\x00")


def main() -> int:
    mod = MOD_ORIG.read_bytes()
    out = bytearray()
    out.extend(struct.pack("<8sIII", b"ZVLOOK01", 1, SLOT_COUNT, 2156))

    print("=== Extracting original 18 looks from upstream LookPicker.mod v2.3.1 ===")
    for i in range(SLOT_COUNT):
        name_raw = mod[NAMES_OFF + i * NAME_STRIDE : NAMES_OFF + (i + 1) * NAME_STRIDE]
        name = name_raw.split(b"\x00")[0].decode("utf-8", errors="replace")
        pkt = mod[PKTS_OFF + i * PKT_BYTES : PKTS_OFF + (i + 1) * PKT_BYTES]
        si = struct.unpack_from("<I", pkt, 0)[0]
        if si != i:
            raise SystemExit(f"slot_idx mismatch at {i}: got {si}")

        rec = bytearray(2156)
        rec[0:32] = enc_z(IDS[i], 32)
        rec[32:64] = enc_z(name, 32)
        struct.pack_into("<I", rec, 96, 1)  # revision >= 1
        rec[100:104] = pkt[4:8]       # has_grid
        struct.pack_into("<I", rec, 108, 2560)
        rec[112:130] = pkt[8:26]      # matrix[9]
        rec[132:148] = pkt[26:42]     # chroma[8]
        rec[148:2152] = pkt[44:2048]  # gamma[96] + grid[405]
        rcrc = zlib.crc32(rec[:2152]) & 0xFFFFFFFF
        struct.pack_into("<I", rec, 2152, rcrc)
        out.extend(rec)

        hg = struct.unpack_from("<I", rec, 100)[0]
        g48 = struct.unpack_from("<I", rec, 148 + 48 * 4)[0]
        print(f"  {i+1:02d} {IDS[i]:<18s} {name:<18s} grid={hg} g48={g48:3d}")

    fcrc = zlib.crc32(out) & 0xFFFFFFFF
    out.extend(struct.pack("<I", fcrc))

    OUT_BIN.parent.mkdir(parents=True, exist_ok=True)
    OUT_BIN.write_bytes(out)

    # Verify with official inspect_bundle
    spec = importlib.util.spec_from_file_location(
        "pack", r"d:\A7C项目开发\V5.2\tools\a7c_pack_lut_bundle.py"
    )
    P = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P)
    info = P.inspect_bundle(bytes(out))

    sha = hashlib.sha256(out).hexdigest()
    print(f"\nWrote {OUT_BIN}")
    print(f"  size={len(out)} B  count={info['count']}  file_crc={hex(fcrc)}  sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
