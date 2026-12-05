#!/usr/bin/env python3
"""ZVLOOK01 package tool for a7c-look-v3 (external look packages).

V3 moves the look catalogue out of the ELF and into standalone package files.
A package IS a ZVLOOK01 v1 bundle (the upstream wire format), so the same file
can be produced on the host and consumed by the on-camera runtime loader.

  file header (20 B)
      0  magic "ZVLOOK01"        8  version u32 = 1
     12  count   u32 = 1..18      16  rec_size u32 = 2156

  record (2156 B) x count
      0  id            32 B  UTF-8, NUL padded
     32  name          64 B  UTF-8, NUL padded
     96  revision      u32
    100  flags         u32   bit0 = grid present
    104  reserved      u32 = 0
    108  reserved      u32 = 0xA00
    112  matrix       int16[9]
    130  pad          2 B (must be zero)
    132  coef         int16[8]
    148  gamma96      u32[96]  10-bit, monotonic
    532  grid405      u32[405]  7-bit signed Y/Cb/Cr residual grid
   2152  rec_crc32    u32       IEEE CRC32 over rec[0:2152]

  file trailer (4 B)
      file_crc32 = IEEE CRC32 over everything before it

The file CRC is a layout seal, not a content digest: every record ends with
its own CRC32 and that cancels the record out of the running CRC, so the
file CRC only depends on the header (all 12-look v1 packs share 0xf53dfec8,
all 18-look v1 packs share 0x5c6715ff).  Use pkg_fingerprint() for identity.

The kernel packet (2048 B) is the same payload with a different header and a
different pad position, so the two are converted field by field:

  packet                        record
  [0:4]   slot_idx (0-based)  -
  [4:8]   grid_enabled       record[100]
  [8:26]  matrix             record[112:130]
  [26:42] coef               record[132:148]
  [42:44] pad (zero)         record[130:132]
  [44:428] gamma96           record[148:532]
  [428:2048] grid1620        record[532:2152]

Subcommands:
  inspect    <pkg>                    validate and print a package
  from-elf   <zvc_all_sel1.elf> <out> extract the embedded packets into a package
  from-bundle <upstream.bin> <out>    re-wrap an upstream ZVLOOK01 v1 bundle
  from-v2     <upstream.bin> <out>    convert an upstream coef24 (v2) bundle to v1
  manifest   <pkg>                    print the manifest the camera loader writes

The upstream moved to a 24-coefficient layout (record 2204 B, "v2") in
v0.3.0. The v1 kernel only understands the 8-coefficient record (2156 B), so
those bundles have to be converted first: see v2_record_to_v1().
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

MAGIC = b"ZVLOOK01"
VERSION = 1
HDR_SIZE = 20
REC_SIZE = 2156
REC_V2_SIZE = 2204
# The upstream encodes the static chroma of a 24-coefficient look as
# base = effective - REFERENCE_T, so the inverse is effective = base + T.
# T is the upstream's own archived reference offset.
REFERENCE_T = (-32, -32, -32, -32, 128, 128, 128, 128)
TRAILER = 4
MAX_SLOTS = 18
GRID_MASK = 0x007F7F7F
PACKET_SIZE = 2048


class PkgError(Exception):
    pass


def _rec_crc(rec: bytes) -> int:
    return zlib.crc32(rec[: REC_SIZE - 4]) & 0xFFFFFFFF


def _crc32_update(crc: int, data: bytes) -> int:
    """Raw CRC-32 register update, same convention as src/pkg_digest.h."""
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc & 0xFFFFFFFF


def pkg_fingerprint(data: bytes) -> int:
    """Content fingerprint of a v1 package.

    The file CRC32 stored in the trailer is a layout seal, not a content
    digest: every record ends with its own CRC32 field, and appending the
    CRC of a message to that message cancels the message out of the running
    CRC.  The file CRC therefore only depends on the header, and two packs
    with the same number of looks always share it even when every curve
    differs.  The fingerprint hashes the header plus every record payload
    instead, so it changes whenever the looks change.  The camera loader
    computes the same value from the same header (src/pkg_digest.h) and uses
    it as the identity of the loaded catalogue.
    """
    version, count, rec_size = struct.unpack_from("<III", data, 8)
    if rec_size != REC_SIZE or not 1 <= count <= MAX_SLOTS:
        raise PkgError("not a v1 package")
    raw = _crc32_update(0xFFFFFFFF, data[:HDR_SIZE])
    for i in range(count):
        off = HDR_SIZE + i * REC_SIZE
        raw = _crc32_update(raw, data[off:off + REC_SIZE - 4])
    return raw ^ 0xFFFFFFFF


def record_to_packet(rec: bytes, slot_idx: int, grid_enabled: bool) -> bytes:
    pkt = bytearray(PACKET_SIZE)
    struct.pack_into("<II", pkt, 0, slot_idx, 1 if grid_enabled else 0)
    pkt[8:26] = rec[112:130]
    pkt[26:42] = rec[132:148]
    pkt[42:44] = b"\0\0"
    pkt[44:428] = rec[148:532]
    pkt[428:2048] = rec[532:2152]
    return bytes(pkt)


def packet_to_record(ident: str, name: str, pkt: bytes, revision: int = 1) -> bytes:
    idb = ident.encode("utf-8")
    nb = name.encode("utf-8")
    if not 1 <= len(idb) <= 31:
        raise PkgError(f"id {ident!r} must be 1..31 UTF-8 bytes")
    if not 1 <= len(nb) <= 63:
        raise PkgError(f"name {name!r} must be 1..63 UTF-8 bytes")
    body = (idb.ljust(32, b"\0") + nb.ljust(64, b"\0")
            + struct.pack("<IIII", revision,
                          1 if struct.unpack_from("<I", pkt, 4)[0] & 1 else 0,
                          0, 0xA00)
            + pkt[8:26] + b"\0\0" + pkt[26:42] + pkt[44:428] + pkt[428:2048])
    assert len(body) == REC_SIZE - 4, len(body)
    return body + struct.pack("<I", _rec_crc(body))


def _check_ranges(rec: bytes, where: str) -> None:
    matrix = struct.unpack_from("<9h", rec, 112)
    coef = struct.unpack_from("<8h", rec, 132)
    gamma = struct.unpack_from("<96I", rec, 148)
    grid = struct.unpack_from("<405I", rec, 532)
    if not all(-4096 <= v <= 4096 for v in matrix):
        raise PkgError(f"{where}: matrix out of range {matrix}")
    for i, v in enumerate(coef):
        lo, hi = (-256, 255) if i < 4 else (0, 255)
        if not lo <= v <= hi:
            raise PkgError(f"{where}: coef[{i}]={v} out of [{lo},{hi}]")
    if any(v > 1023 for v in gamma):
        raise PkgError(f"{where}: gamma96 above 1023")
    if any(gamma[i] < gamma[i - 1] for i in range(1, 96)):
        raise PkgError(f"{where}: gamma96 not monotonic")
    if any(w & ~GRID_MASK for w in grid):
        raise PkgError(f"{where}: grid405 has bits outside 0x{GRID_MASK:06x}")
    if rec[130:132] != b"\0\0":
        raise PkgError(f"{where}: matrix padding is not zero")
    ident = rec[0:32].split(b"\0", 1)[0]
    name = rec[32:96].split(b"\0", 1)[0]
    if not ident:
        raise PkgError(f"{where}: empty look id")
    for raw, label in ((ident, "id"), (name, "name")):
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            raise PkgError(f"{where}: {label} is not valid UTF-8")


def parse_pkg(data: bytes):
    if len(data) < HDR_SIZE + REC_SIZE + TRAILER:
        raise PkgError(f"file too short ({len(data)} B)")
    if data[:8] != MAGIC:
        raise PkgError(f"bad magic {data[:8]!r}")
    version, count, rec_size = struct.unpack_from("<III", data, 8)
    if version != VERSION:
        raise PkgError(f"unsupported version {version}")
    if not 1 <= count <= MAX_SLOTS:
        raise PkgError(f"count {count} out of range 1..{MAX_SLOTS}")
    if rec_size == REC_V2_SIZE:
        raise PkgError("bundle uses the coef24 (v2) record layout; the v1 kernel "
                      "only accepts 2048-byte slots")
    if rec_size != REC_SIZE:
        raise PkgError(f"unexpected record size {rec_size}")
    want = HDR_SIZE + count * REC_SIZE + TRAILER
    if len(data) != want:
        raise PkgError(f"size mismatch: file {len(data)} B, expected {want} B")
    stored, = struct.unpack_from("<I", data, len(data) - 4)
    calc = zlib.crc32(data[: len(data) - 4]) & 0xFFFFFFFF
    if stored != calc:
        raise PkgError(f"file CRC32 mismatch: stored {stored:#010x}, calc {calc:#010x}")
    records, seen = [], set()
    for i in range(count):
        off = HDR_SIZE + i * REC_SIZE
        rec = data[off: off + REC_SIZE]
        stored_rec, = struct.unpack_from("<I", rec, REC_SIZE - 4)
        calc_rec = _rec_crc(rec)
        if stored_rec != calc_rec:
            raise PkgError(f"slot {i + 1}: record CRC32 mismatch "
                           f"(stored {stored_rec:#010x}, calc {calc_rec:#010x})")
        _check_ranges(rec, f"slot {i + 1}")
        ident = rec[0:32].split(b"\0", 1)[0].decode("utf-8")
        name = rec[32:96].split(b"\0", 1)[0].decode("utf-8")
        if ident in seen:
            raise PkgError(f"slot {i + 1}: duplicate id {ident!r}")
        seen.add(ident)
        records.append({
            "slot": i + 1,
            "id": ident,
            "name": name,
            "revision": struct.unpack_from("<I", rec, 96)[0],
            "grid_enabled": bool(struct.unpack_from("<I", rec, 100)[0]),
        })
    return {"version": version, "count": count, "rec_size": rec_size,
            "digest": calc, "fingerprint": pkg_fingerprint(data),
            "records": records}


def build_pkg(records: list[bytes]) -> bytes:
    if not 1 <= len(records) <= MAX_SLOTS:
        raise PkgError(f"package must hold 1..{MAX_SLOTS} looks")
    body = struct.pack("<8sIII", MAGIC, VERSION, len(records), REC_SIZE)
    body += b"".join(records)
    return body + struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)


def packets_from_pkg(data: bytes) -> list[bytes]:
    info = parse_pkg(data)
    out = []
    for rec in info["records"]:
        off = HDR_SIZE + (rec["slot"] - 1) * REC_SIZE
        out.append(record_to_packet(data[off: off + REC_SIZE],
                                    rec["slot"] - 1, rec["grid_enabled"]))
    return out


def packets_from_elf(elf: bytes) -> list[bytes]:
    """Recover the packet blob embedded in a generated zvc_all_sel1.elf.

    The generator places the blob at a 0x1000-aligned file offset and numbers
    slot_idx from 0 (the kernel indexes catalog[sel-1]).
    """
    for off in range(0x1000, len(elf) - PACKET_SIZE + 1, 0x1000):
        slot, flags = struct.unpack_from("<II", elf, off)
        if slot != 0 or flags not in (0, 1):
            continue
        n = (len(elf) - off) // PACKET_SIZE
        if not 1 <= n <= MAX_SLOTS:
            continue
        packets, ok = [], True
        for i in range(n):
            p = elf[off + i * PACKET_SIZE: off + (i + 1) * PACKET_SIZE]
            s, f = struct.unpack_from("<II", p, 0)
            if s != i or f not in (0, 1):
                ok = False
                break
            packets.append(p)
        if ok:
            return packets
    raise PkgError("no packet blob found in the ELF")


def read_names(path: str) -> dict:
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        out[int(parts[0])] = (parts[1], parts[2] if len(parts) > 2 else parts[1])
    return out


def parse_v2_bundle(data: bytes):
    """Parse an upstream coef24 (v2) bundle.

    The v2 layout is the v1 layout plus a 48-byte tail per record holding 24
    chroma coefficients (8 static plus two dynamic corrections). The v1
    kernel only understands the 8-coefficient slot, so a v2 bundle has to be
    converted before it can be loaded.
    """
    if len(data) < HDR_SIZE + REC_V2_SIZE + TRAILER:
        raise PkgError(f"file too short ({len(data)} B)")
    if data[:8] != MAGIC:
        raise PkgError(f"bad magic {data[:8]!r}")
    version, count, rec_size = struct.unpack_from("<III", data, 8)
    if version != 2:
        raise PkgError(f"expected a v2 bundle, got version {version}")
    if not 1 <= count <= MAX_SLOTS:
        raise PkgError(f"count {count} out of range 1..{MAX_SLOTS}")
    if rec_size != REC_V2_SIZE:
        raise PkgError(f"unexpected record size {rec_size}")
    want = HDR_SIZE + count * rec_size + TRAILER
    if len(data) != want:
        raise PkgError(f"size mismatch: file {len(data)} B, expected {want} B")
    stored, = struct.unpack_from("<I", data, len(data) - 4)
    calc = zlib.crc32(data[: len(data) - 4]) & 0xFFFFFFFF
    if stored != calc:
        raise PkgError(f"file CRC32 mismatch: stored {stored:#010x}, calc {calc:#010x}")
    records = []
    for i in range(count):
        off = HDR_SIZE + i * rec_size
        rec = data[off: off + rec_size]
        stored_rec, = struct.unpack_from("<I", rec, REC_V2_SIZE - 4)
        calc_rec = zlib.crc32(rec[: REC_V2_SIZE - 4]) & 0xFFFFFFFF
        if stored_rec != calc_rec:
            raise PkgError(f"slot {i + 1}: record CRC32 mismatch "
                           f"(stored {stored_rec:#010x}, calc {calc_rec:#010x})")
        records.append(rec)
    return {"count": count, "records": records, "digest": calc}


def v2_record_to_v1(rec: bytes):
    """Convert one 2204-byte v2 record into a 2156-byte v1 record.

    The static chroma comes from the record's own legacy coefficient field
    when the upstream still filled it in (the built-in looks of the default
    packs); otherwise it is recovered from the 24-coefficient base with the
    upstream's own encoding. The two dynamic corrections are dropped: they
    need the coef24 kernel, and the v1 kernel has nowhere to put them.

    Returns (record, how, dropped_delta) where how says where the static
    coefficients came from and dropped_delta is the largest dynamic
    correction that was left out.
    """
    if len(rec) != REC_V2_SIZE:
        raise PkgError("not a v2 record")
    ident = rec[0:32]
    name = rec[32:96]
    revision, flags = struct.unpack_from("<II", rec, 96)
    adjust = rec[104:112]          # contrast..strength10 + 2 pad bytes
    matrix = rec[112:130]
    legacy = struct.unpack_from("<8h", rec, 132)
    gamma = rec[148:532]
    grid = rec[532:2152]
    base24 = struct.unpack_from("<24h", rec, 2152)
    if any(legacy):
        coef, how = legacy, "legacy"
    else:
        coef = tuple(base24[i] + REFERENCE_T[i] for i in range(8))
        how = "base24+T"
    body = (ident + name + struct.pack("<II", revision, flags & 1) + adjust
            + matrix + b"\0\0" + struct.pack("<8h", *coef) + gamma + grid)
    if len(body) != REC_SIZE - 4:
        raise PkgError("converted record has the wrong length")
    out = body + struct.pack("<I", _rec_crc(body))
    _check_ranges(out, "converted record")
    dropped = max((abs(v) for v in base24[8:]), default=0)
    return out, how, dropped


def cmd_inspect(args) -> int:
    data = Path(args.pkg).read_bytes()
    info = parse_pkg(data)
    print(f"ZVLOOK01 v{info['version']} count={info['count']} "
          f"rec_size={info['rec_size']} file_crc32=0x{info['digest']:08x} "
          f"fingerprint=0x{info['fingerprint']:08x}")
    for rec in info["records"]:
        print(f"  {rec['slot']:2d}  id={rec['id']:<18} grid={int(rec['grid_enabled'])} "
              f"name={rec['name']}")
    return 0


def cmd_from_elf(args) -> int:
    packets = packets_from_elf(Path(args.elf).read_bytes())
    names = read_names(args.names) if args.names else {}
    records = []
    for i, pkt in enumerate(packets):
        slot = i + 1
        ident, name = names.get(slot, (f"slot{slot:02d}", f"slot{slot:02d}"))
        records.append(packet_to_record(ident, name, pkt))
    out = build_pkg(records)
    Path(args.out).write_bytes(out)
    print(f"{args.out}: {len(out)} B, {len(records)} looks, "
          f"crc32=0x{zlib.crc32(out[:-4]) & 0xFFFFFFFF:08x}")
    for rec in parse_pkg(out)["records"]:
        print(f"  {rec['slot']:2d}  {rec['id']:<18} {rec['name']}")
    return 0


def cmd_from_bundle(args) -> int:
    data = Path(args.bundle).read_bytes()
    info = parse_pkg(data)
    records = []
    for rec in info["records"]:
        off = HDR_SIZE + (rec["slot"] - 1) * REC_SIZE
        records.append(data[off: off + REC_SIZE])
    out = build_pkg(records)
    Path(args.out).write_bytes(out)
    print(f"{args.out}: {len(out)} B, {info['count']} looks")
    return 0


def cmd_from_v2(args) -> int:
    data = Path(args.bundle).read_bytes()
    info = parse_v2_bundle(data)
    records = []
    print(f"source: {args.bundle} (v2 coef24, {info['count']} looks)")
    for i, rec in enumerate(info["records"]):
        out, how, dropped = v2_record_to_v1(rec)
        ident = out[0:32].split(b"\0", 1)[0].decode("utf-8")
        name = out[32:96].split(b"\0", 1)[0].decode("utf-8")
        print(f"  {i + 1:2d}  {ident:<24} {name:<24} coef={how:<9} "
              f"dropped dynamic max|d|={dropped}")
        records.append(out)
    pkg = build_pkg(records)
    Path(args.out).write_bytes(pkg)
    print(f"{args.out}: {len(pkg)} B, {len(records)} looks, "
          f"file_crc32=0x{zlib.crc32(pkg[:-4]) & 0xFFFFFFFF:08x} "
          f"fingerprint=0x{pkg_fingerprint(pkg):08x}")
    return 0


def cmd_manifest(args) -> int:
    data = Path(args.pkg).read_bytes()
    info = parse_pkg(data)
    print(f"ZV3 1 {info['count']} {info['fingerprint']:08x}")
    for rec in info["records"]:
        print(f"{rec['slot'] - 1} {rec['id']} {rec['name']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("inspect", cmd_inspect), ("manifest", cmd_manifest)):
        p = sub.add_parser(name)
        p.add_argument("pkg")
        p.set_defaults(func=fn)
    p = sub.add_parser("from-elf")
    p.add_argument("elf")
    p.add_argument("out")
    p.add_argument("--names")
    p.set_defaults(func=cmd_from_elf)
    p = sub.add_parser("from-bundle")
    p.add_argument("bundle")
    p.add_argument("out")
    p.set_defaults(func=cmd_from_bundle)
    p = sub.add_parser("from-v2")
    p.add_argument("bundle")
    p.add_argument("out")
    p.set_defaults(func=cmd_from_v2)
    args = ap.parse_args()
    try:
        return args.func(args)
    except PkgError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
