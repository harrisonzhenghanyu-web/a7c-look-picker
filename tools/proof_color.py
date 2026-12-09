#!/usr/bin/env python3
"""Colour proofing helpers for the V3 look packages.

Three sub-commands:

  audit  <pkg>...            invariant + fingerprint report for one or more packs
  diff   <pkgA> <pkgB>       field-level comparison of two packs, look by look
  trace  <pkg> [pkgB]        per-look numeric signature (the path-B reference table)

The comparison is done on the four colour fields of a record, because those
are the only ones the v1 kernel consumes:

  matrix   int16[9]   3x3 colour matrix          record offset 112
  coef     int16[8]   static chroma coefficients record offset 132
  gamma96  u32[96]    10-bit tone curve          record offset 148
  grid405  u32[405]    5x9x9 colour grid          record offset 532

Identifiers, names and revision are metadata; they are reported separately so
that a name change never hides a curve change.

    python tools/proof_color.py audit packages/upstream/default-18-film.bin
    python tools/proof_color.py diff packages/default-18.bin build/proof/converted/default-18-film.bin
    python tools/proof_color.py trace packages/upstream/default-18-film.bin
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

GRID_SHAPE = (5, 9, 9)          # 405 cells
GRID_CELLS = GRID_SHAPE[0] * GRID_SHAPE[1] * GRID_SHAPE[2]


def load_looks(path: str) -> dict:
    """Read a v1 package and return its looks with the colour fields unpacked."""
    data = Path(path).read_bytes()
    info = vpkg.parse_pkg(data)          # raises on any CRC / range violation
    looks = []
    for rec_info in info["records"]:
        off = vpkg.HDR_SIZE + (rec_info["slot"] - 1) * vpkg.REC_SIZE
        rec = data[off: off + vpkg.REC_SIZE]
        matrix = struct.unpack_from("<9h", rec, 112)
        coef = struct.unpack_from("<8h", rec, 132)
        gamma = struct.unpack_from("<96I", rec, 148)
        grid = struct.unpack_from("<405I", rec, 532)
        looks.append({
            "slot": rec_info["slot"],
            "id": rec_info["id"],
            "name": rec_info["name"],
            "rec": rec,
            "grid_enabled": rec_info["grid_enabled"],
            "matrix": matrix,
            "coef": coef,
            "gamma": gamma,
            "grid": grid,
        })
    return {"path": path, "info": info, "looks": looks}


def grid3(flat: tuple) -> list:
    """Reshape the flat 405-cell grid into 5x9x9."""
    out = []
    k = 0
    for _ in range(GRID_SHAPE[0]):
        rows = []
        for _ in range(GRID_SHAPE[1]):
            row = list(flat[k:k + GRID_SHAPE[2]])
            k += GRID_SHAPE[2]
            rows.append(row)
        out.append(rows)
    return out


def max_abs(a: tuple, b: tuple) -> int:
    return max(abs(x - y) for x, y in zip(a, b))


def gamma_stats(gamma: tuple) -> dict:
    """Neutral descriptors of a 96-point 10-bit tone curve."""
    return {
        "first": gamma[0],
        "last": gamma[-1],
        "slope_lo": gamma[48] - gamma[0],
        "slope_hi": gamma[95] - gamma[48],
        "mid": gamma[48],
    }


def matrix_stats(matrix: tuple) -> dict:
    """Row gains and determinant - neutral, no colour-science assumptions."""
    r0, r1, r2 = matrix[0:3], matrix[3:6], matrix[6:9]
    det = (r0[0] * (r1[1] * r2[2] - r1[2] * r2[1])
           - r0[1] * (r1[0] * r2[2] - r1[2] * r2[0])
           + r0[2] * (r1[0] * r2[1] - r1[1] * r2[0]))
    return {
        "gain_r": r0[0] + r0[1] + r0[2],
        "gain_g": r1[0] + r1[1] + r1[2],
        "gain_b": r2[0] + r2[1] + r2[2],
        "det": det,
    }


def fmt_field(same: bool, mx: int) -> str:
    """One comparison cell: 'same', or the largest absolute delta."""
    return "same" if same else f"max{mx}"


def compare_look(a: dict, b: dict) -> dict:
    """Field-level comparison of two looks."""
    m_same = a["matrix"] == b["matrix"]
    c_same = a["coef"] == b["coef"]
    g_same = a["gamma"] == b["gamma"]
    gr_same = a["grid"] == b["grid"]
    grid_diffs = [i for i in range(GRID_CELLS) if a["grid"][i] != b["grid"][i]]
    return {
        "matrix_same": m_same,
        "matrix_max": max_abs(a["matrix"], b["matrix"]),
        "coef_same": c_same,
        "coef_max": max_abs(a["coef"], b["coef"]),
        "gamma_same": g_same,
        "gamma_max": max_abs(a["gamma"], b["gamma"]),
        "grid_same": gr_same,
        "grid_diff_cells": len(grid_diffs),
        "grid_max": max_abs(a["grid"], b["grid"]),
        "colour_same": m_same and c_same and g_same and gr_same,
    }


def cmd_audit(args) -> int:
    rc = 0
    for path in args.packages:
        try:
            pkg = load_looks(path)
        except vpkg.PkgError as exc:
            print(f"{path}: FAIL - {exc}")
            rc = 1
            continue
        info = pkg["info"]
        print(f"{path}")
        print(f"  looks        {info['count']}   rec_size {info['rec_size']}")
        print(f"  fingerprint  0x{info['fingerprint']:08x}   "
              f"(content identity)")
        print(f"  file crc32   0x{info['digest']:08x}   (layout seal, "
              f"same for every pack of this size)")
        # invariants that parse_pkg already enforced, reported explicitly
        bad = 0
        for look in pkg["looks"]:
            gm = look["gamma"]
            if any(gm[i] < gm[i - 1] for i in range(1, 96)):
                print(f"  {look['id']}: gamma96 NOT monotonic")
                bad += 1
            if any(v & ~vpkg.GRID_MASK for v in look["grid"]):
                print(f"  {look['id']}: grid bits outside mask")
                bad += 1
        print(f"  invariants   {'OK' if bad == 0 else f'{bad} FAILURES'} "
              f"(gamma96 monotonic, grid bits, coef/matrix ranges, CRCs)")
        print()
    return rc


def norm_name(s: str) -> str:
    """Display names differ between packages (\"Classic Chrome\" vs\n    \"ClassicChrome\"), so a normalised name is the fallback key."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def cmd_diff(args) -> int:
    a = load_looks(args.pkg_a)
    b = load_looks(args.pkg_b)
    by_id_b = {l["id"]: l for l in b["looks"]}
    by_name_b = {norm_name(l["name"]): l for l in b["looks"]}
    print(f"A  {a['path']}  ({a['info']['count']} looks, fp 0x{a['info']['fingerprint']:08x})")
    print(f"B  {b['path']}  ({b['info']['count']} looks, fp 0x{b['info']['fingerprint']:08x})")
    print()
    print(f"{'look':<24} {'slot':>4} {'matrix':>8} {'coef':>6} "
          f"{'gamma':>7} {'grid':>12}  verdict")
    same_colour = 0
    missing = 0
    for look in a["looks"]:
        other = by_id_b.get(look["id"]) or by_name_b.get(norm_name(look["name"]))
        if other is None:
            missing += 1
            print(f"{look['id']:<24} {look['slot']:>4} {'-':>8} {'-':>6} "
                  f"{'-':>7} {'-':>12}  only in A")
            continue
        c = compare_look(look, other)
        if c["colour_same"]:
            same_colour += 1
            verdict = "identical"
        else:
            parts = []
            if not c["matrix_same"]:
                parts.append("matrix")
            if not c["coef_same"]:
                parts.append("coef")
            if not c["gamma_same"]:
                parts.append("gamma")
            if not c["grid_same"]:
                parts.append("grid")
            verdict = "differs: " + "+".join(parts)
        grid_cell = f"{c['grid_diff_cells']}/{GRID_CELLS}" if not c["grid_same"] else "-"
        print(f"{look['id']:<24} {look['slot']:>4} "
              f"{fmt_field(c['matrix_same'], c['matrix_max']):>8} "
              f"{fmt_field(c['coef_same'], c['coef_max']):>6} "
              f"{fmt_field(c['gamma_same'], c['gamma_max']):>7} "
              f"{grid_cell:>12}  {verdict}")
    # looks only in B
    ids_a = {l["id"] for l in a["looks"]}
    names_a = {norm_name(l["name"]) for l in a["looks"]}
    for look in b["looks"]:
        if look["id"] not in ids_a and norm_name(look["name"]) not in names_a:
            missing += 1
            print(f"{look['id']:<24} {'-':>4} {'-':>8} {'-':>6} {'-':>7} "
                  f"{'-':>12}  only in B")
    print()
    print(f"colour-identical looks: {same_colour}/{len(a['looks'])}"
          + (f"   looks unmatched: {missing}" if missing else ""))
    return 0


def cmd_trace(args) -> int:
    pkg = load_looks(args.pkg)
    other = load_looks(args.pkg_b) if args.pkg_b else None
    by_id = {l["id"]: l for l in other["looks"]} if other else {}
    print(f"# {pkg['path']}  fp 0x{pkg['info']['fingerprint']:08x}")
    print(f"# columns: slot id | matrix gains R,G,B (sum of row) | det | "
          f"coef[0:8] | gamma96 first/last/mid")
    for look in pkg["looks"]:
        ms = matrix_stats(look["matrix"])
        gs = gamma_stats(look["gamma"])
        line = (f"{look['slot']:>2} {look['id']:<22} "
                f"gain=({ms['gain_r']:>6},{ms['gain_g']:>6},{ms['gain_b']:>6}) "
                f"det={ms['det']:>10} "
                f"coef={','.join(str(c) for c in look['coef'])} "
                f"gamma={gs['first']},{gs['last']},{gs['mid']}")
        if other:
            o = by_id.get(look["id"])
            if o is None:
                line += "  [only in A]"
            else:
                c = compare_look(look, o)
                if not c["colour_same"]:
                    line += (f"  [vs B: matrix_max={c['matrix_max']} "
                             f"coef_max={c['coef_max']} gamma_max={c['gamma_max']} "
                             f"grid_cells={c['grid_diff_cells']}]")
                else:
                    line += "  [vs B: colour identical]"
        print(line)
    return 0


REFERENCE_T = (-32, -32, -32, -32, 128, 128, 128, 128)


def v2_expectations(rec: bytes) -> dict:
    """What a v2 (coef24) record must become once it is in v1 form.

    Written out here from the format rules instead of calling the converter,
    so that checking a converted package is an independent derivation and not
    the converter agreeing with itself.
    """
    legacy = struct.unpack_from("<8h", rec, 132)
    base24 = struct.unpack_from("<24h", rec, 2152)
    if any(legacy):
        coef, how = legacy, "legacy"
    else:
        coef = tuple(base24[i] + REFERENCE_T[i] for i in range(8))
        how = "base24+T"
    return {
        "matrix": rec[112:130],
        "coef": coef,
        "gamma": rec[148:532],
        "grid": rec[532:2152],
        "adjust": rec[104:112],
        "revision": struct.unpack_from("<I", rec, 96)[0],
        "flags": struct.unpack_from("<I", rec, 100)[0] & 1,
        "how": how,
        "dropped": max((abs(v) for v in base24[8:]), default=0),
        "base24": base24,
    }


def cmd_verify(args) -> int:
    """Check a converted v1 package against the upstream v2 bundle it came from."""
    raw = Path(args.upstream).read_bytes()
    v2 = vpkg.parse_v2_bundle(raw)          # raises on any CRC problem
    ours = load_looks(args.pkg)
    by_id = {l["id"]: l for l in ours["looks"]}
    print(f"ours      {args.pkg}")
    print(f"          {len(ours['looks'])} looks, fingerprint 0x{ours['info']['fingerprint']:08x}")
    print(f"upstream  {args.upstream}")
    print(f"          {v2['count']} looks, v2 bundle, file crc 0x{v2['digest']:08x}")
    print()
    print(f"{'look':<22} {'coef source':<12} {'matrix':<8} {'coef':<6} {'gamma':<7} "
          f"{'grid':<8} {'adjust':<8} dropped")
    bad = 0
    unmatched = 0
    worst = 0
    for i, rec in enumerate(v2["records"]):
        ident = rec[0:32].split(b"\0", 1)[0].decode("utf-8", "replace")
        exp = v2_expectations(rec)
        mine = by_id.get(ident)
        if mine is None:
            unmatched += 1
            print(f"{ident:<22} -- not in our package --")
            continue
        checks = {
            "matrix": (mine["matrix"] == struct.unpack("<9h", exp["matrix"])),
            "coef": (mine["coef"] == exp["coef"]),
            "gamma": (mine["gamma"] == struct.unpack("<96I", exp["gamma"])),
            "grid": (mine["grid"] == struct.unpack("<405I", exp["grid"])),
        }
        checks["adjust"] = (mine["rec"][104:112] == exp["adjust"])
        checks["flags"] = (struct.unpack_from("<I", mine["rec"], 100)[0] & 1 == exp["flags"])
        if not all(checks.values()):
            bad += 1
        worst = max(worst, exp["dropped"])
        mark = lambda ok: "ok" if ok else "DIFF"
        print(f"{ident:<22} {exp['how']:<12} {mark(checks['matrix']):<8} "
              f"{mark(checks['coef']):<6} {mark(checks['gamma']):<7} "
              f"{mark(checks['grid']):<8} {mark(checks['adjust']):<8} {exp['dropped']}")
    print()
    print(f"looks checked: {v2['count'] - unmatched}   mismatching: {bad}   "
          f"unmatched: {unmatched}")
    print(f"largest dropped dynamic-chroma correction in this pack: {worst}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="invariant + fingerprint report")
    p_audit.add_argument("packages", nargs="+")
    p_audit.set_defaults(func=cmd_audit)

    p_diff = sub.add_parser("diff", help="field-level comparison of two packs")
    p_diff.add_argument("pkg_a")
    p_diff.add_argument("pkg_b")
    p_diff.set_defaults(func=cmd_diff)

    p_trace = sub.add_parser("trace", help="per-look numeric signature")
    p_trace.add_argument("pkg")
    p_trace.add_argument("pkg_b", nargs="?")
    p_trace.set_defaults(func=cmd_trace)

    p_ver = sub.add_parser("verify",
                           help="check a converted v1 pack against its upstream v2 bundle")
    p_ver.add_argument("pkg")
    p_ver.add_argument("upstream")
    p_ver.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
