#!/usr/bin/env python3
"""Make a probe package: every chosen look twice, original and transformed.

One camera session answers one question.  The grid channel order probe packs
nine grid-bearing looks twice - once as shipped, once with the R and B
channels of the 3D LUT swapped - so the overlay shows both next to each
other and the chart says which one tints the neutral patches.

    python tools/make_probe_pack.py --base packages/upstream/default-18-film.bin \
        --looks fuji-cc,fuji-nc,fuji-nn,fuji-provia,ricoh-gr-pos,ricoh-gr-neg \
                kodak-portra-400,kodak-2383,leica-m9-standard \
        --transform grid_bgr --out build/probe/grid-order.bin

The original keeps its id (the overlay shows the short name); the transformed
copy gets an id suffix and a name suffix, so the two are told apart on
screen.
"""
from __future__ import annotations

import argparse
import importlib.util
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "tune_pack", ROOT / "tools" / "tune_pack.py")
tune = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tune)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--looks", required=True, help="comma separated look ids")
    ap.add_argument("--transform", required=True,
                    help="grid_bgr | grid_grb | grid_rgb (identity)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="（换序）")
    ap.add_argument("--id-suffix", default="-probe")
    args = ap.parse_args()

    grid_from = None
    transform = {}
    if not args.transform.startswith("grid_from:"):
        transform = {"grid_bgr": {"grid_perm": "bgr"},
                     "grid_grb": {"grid_perm": "grb"},
                     "grid_rgb": {}}[args.transform]
    if args.transform.startswith("grid_from:"):
        # grid_from:<package>:<look id>  - take the 3D LUT from another pack
        rest = args.transform.split(":")
        if len(rest) != 3:
            raise SystemExit("grid_from needs <package>:<look id>")
        src_path = ROOT / rest[1]
        src_ids = [x.strip() for x in rest[2].split(",") if x.strip()]
        src_data = src_path.read_bytes()
        src_info = vpkg.parse_pkg(src_data)
        src_grids = []
        for src_id in src_ids:
            for rec_info in src_info["records"]:
                if rec_info["id"] == src_id:
                    off = vpkg.HDR_SIZE + (rec_info["slot"] - 1) * vpkg.REC_SIZE
                    src_rec = src_data[off: off + vpkg.REC_SIZE]
                    src_grids.append(struct.unpack_from("<405I", src_rec, 532))
                    break
            else:
                raise SystemExit("look id not found in " + str(src_path) + ": " + src_id)
        print("grids taken from %s: %s" % (rest[1], ", ".join(src_ids)))

    data = (ROOT / args.base).read_bytes()
    info = vpkg.parse_pkg(data)
    by_id = {}
    for rec_info in info["records"]:
        off = vpkg.HDR_SIZE + (rec_info["slot"] - 1) * vpkg.REC_SIZE
        by_id[rec_info["id"]] = (rec_info, data[off: off + vpkg.REC_SIZE])

    wanted = [x.strip() for x in args.looks.split(",") if x.strip()]
    missing = [x for x in wanted if x not in by_id]
    if missing:
        raise SystemExit("unknown look id(s): " + ", ".join(missing))
    slots = len(wanted) * 2
    if slots > vpkg.MAX_SLOTS:
        raise SystemExit("%d slots > the %d the kernel accepts"
                         % (slots, vpkg.MAX_SLOTS))

    records = []
    slot_index = 0
    print("%-20s %-22s %s" % ("look", "id", "variant"))
    for lid in wanted:
        rec_info, rec = by_id[lid]
        records.append(rec)
        print("%-20s %-22s %s" % (rec_info["name"], lid, "original"))
        if src_grids:
            body = rec[:532] + struct.pack("<405I", *src_grids[slot_index])
            new = body + struct.pack("<I", vpkg._rec_crc(body))
            vpkg._check_ranges(new, "probe record")
            notes = ["grid replaced from another pack"]
        else:
            new, notes = tune.rewrite(rec, transform)
        new_id = lid + args.id_suffix
        name = rec_info["name"] + args.label
        body = (new_id.encode("utf-8").ljust(32, b"\0")
                + name.encode("utf-8").ljust(64, b"\0")
                + new[96:vpkg.REC_SIZE - 4])
        out = body + struct.pack("<I", vpkg._rec_crc(body))
        vpkg._check_ranges(out, "probe record")
        records.append(out)
        slot_index += 1
        print("%-20s %-22s %s  (%s)" % (rec_info["name"], new_id, "transformed",
                                        "; ".join(notes)))

    pkg = vpkg.build_pkg(records)
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pkg)
    new_info = vpkg.parse_pkg(pkg)
    print()
    print("wrote %s  %d B  looks=%d  fp=0x%08x"
          % (out_path, len(pkg), new_info["count"], new_info["fingerprint"]))
    print("manifest head: ZV3 1 %d %08x"
          % (new_info["count"], new_info["fingerprint"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
