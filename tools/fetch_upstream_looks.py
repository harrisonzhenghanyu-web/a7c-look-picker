#!/usr/bin/env python3
"""Fetch the upstream look bundles and convert them for the v1 kernel.

The upstream project (dino2048/ZV-E10-Custom-LUT) publishes six look packs.
Since v0.3.0 they use the 24-coefficient dynamic chroma layout (record 2204 B),
which the v1 kernel of this camera does not accept, so every pack has to be
converted (see docs/05-upstream-looks.md).

This script downloads the release assets, verifies their SHA-256, converts them
with the same code path as tools/v3_package.py from-v2 and writes the result
into packages/upstream/.

    python tools/fetch_upstream_looks.py              # all packs
    python tools/fetch_upstream_looks.py --list       # show what would be fetched
    python tools/fetch_upstream_looks.py fuji-complete-12

The converted files are not tracked in git: the licence of the upstream data
has to be settled first (see packages/upstream/README.md).
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

BASE = "https://raw.githubusercontent.com/dino2048/ZV-E10-Custom-LUT"
CACHE = ROOT / "build" / "upstream-cache"
OUT = ROOT / "packages" / "upstream"

# name -> (tag, upstream file, sha256 of the upstream file)
PACKS = {
    "default-18-film": ("v0.3.2", "default-18-film.bin",
        "80a8a900103628f909f3206705f19f08e30fc0ffe60d72c73f86a409b8a994a8"),
    "fuji-complete-12": ("v0.3.2", "fuji-complete-12.bin",
        "d394e4b344ccf773d706650f0b0923cb301d87ae08686d576184ca2bdab009b3"),
    "kodak-film-14": ("v0.3.2", "kodak-film-14.bin",
        "b33330e34d6149fd636ab13f1f855940bcc0728ba101fae21e40537c83029019"),
    "leica-looks-12": ("v0.3.2", "leica-looks-12.bin",
        "d73eeb747c25c8c538154c4e453461fb6e94e3a26ca2f166531ec4c834c0fc86"),
    "ricoh-gr3-6": ("v0.3.2", "ricoh-gr3-6.bin",
        "cf291a7caec93055de8f4bbb6e00c41ab1f1cf6761e3e975a82c2e4a119712f6"),
    "sony-complete-10": ("v0.3.2", "sony-complete-10.bin",
        "df716fa78374062e089a077ddee01f2643f9018ec3556adf2f10cb0474278d03"),
    # the previous generation of the Fuji pack, kept for comparison
    "fuji-complete-12-v030": ("v0.3.0", "fuji-complete-12.bin",
        "940754cea843900095180fed2f623d1bf29532bdc653d21e7289ed4a4c54053a"),
    # the v1 packs of the v0.2.2 release: already in the v1 layout, no conversion
    "default-18-v022": ("v0.2.2", "default-18.bin",
        "abf3ed6a4b7782c868f46ff52cedcae5fd1e7b3ec52614d0a990158c29f96c3a"),
    "fuji-rfcex-12-v022": ("v0.2.2", "fuji-rfcex-12.bin",
        "8a71838f68fc9b69922213906e0de8635283a6bfd343b1a372fb67ee8efe92e3"),
}


def download(tag: str, name: str, sha: str) -> bytes:
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / f"{tag}_{name}"
    if cached.exists():
        data = cached.read_bytes()
        if hashlib.sha256(data).hexdigest() == sha:
            return data
    url = f"{BASE}/{tag}/looks/bundles/{name}"
    print(f"  downloading {url}")
    with urllib.request.urlopen(url, timeout=60) as resp:
        data = resp.read()
    got = hashlib.sha256(data).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256 mismatch for {name}: expected {sha}, got {got}")
    cached.write_bytes(data)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("packs", nargs="*", help="pack names to fetch (default: all)")
    ap.add_argument("--list", action="store_true", help="list the packs and exit")
    args = ap.parse_args()

    if args.list:
        for name, (tag, fname, sha) in PACKS.items():
            print(f"  {name:<24} {tag:<8} {fname:<26} sha256 {sha[:16]}...")
        return 0

    names = args.packs or list(PACKS)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        if name not in PACKS:
            print("unknown pack:", name, file=sys.stderr)
            return 2
        tag, fname, sha = PACKS[name]
        data = download(tag, fname, sha)
        version, count, rec_size = __import__("struct").unpack_from("<III", data, 8)
        target = OUT / f"{name}.bin"
        if version == 1:
            target.write_bytes(data)
            info = vpkg.parse_pkg(data)
            print(f"{target.name}: upstream v1, copied as is "
                  f"({count} looks, fingerprint 0x{info['fingerprint']:08x})")
            continue
        if rec_size != vpkg.REC_V2_SIZE:
            print(f"{name}: unexpected record size {rec_size}", file=sys.stderr)
            return 3
        records = []
        for rec in vpkg.parse_v2_bundle(data)["records"]:
            out, how, dropped = vpkg.v2_record_to_v1(rec)
            records.append(out)
        pkg = vpkg.build_pkg(records)
        target.write_bytes(pkg)
        info = vpkg.parse_pkg(pkg)
        print(f"{target.name}: upstream v2 -> v1 ({count} looks, "
              f"fingerprint 0x{info['fingerprint']:08x})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
