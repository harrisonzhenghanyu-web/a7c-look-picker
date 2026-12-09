#!/usr/bin/env python3
"""Apply colour adjustments to a look package.

The knob of the tuning loop.  Takes the pack that is on the camera and a
table of per-look adjustments, and writes a new package with the four
colour fields changed:

  gain_r / gain_g / gain_b   scale one row of the 3x3 matrix
                             (the row sum of a neutral look is 1024, so this
                             is a channel gain in percent)
  sat                    scale the off-diagonal terms of the matrix,
                             which is the saturation of the look
  gamma_exponent             reshape the 96 point tone curve:
                             y' = 1023 * (y/1023) ** exponent
  gamma_contrast             pivot contrast on the same curve
  grid_perm                  permute the R/G/B channels inside every one of
                             the 405 grid cells ("rgb" = no change, "bgr" =
                             swap red and blue, "grb" = rotate).
                             A grid that the camera reads in the wrong
                             channel order shows up as a systematic tint on
                             the neutral patches; this knob tests that.
  fields_from                take matrix / coef / gamma96 / grid405 from the
                             same look in another package, i.e. roll a look
                             back to another curve generation:

                                 "sony-fl2": {"fields_from": {
                                   "package": "packages/default-18.bin",
                                   "id": "sony-fl2"}}
  grid_sat                   scale the chroma of every grid cell around its
                             own luma (1.0 = no change).  The grid decides
                             the saturation of a look, the matrix only the
                             tint of the neutrals, so this is the knob that
                             moves saturation for the looks that carry one.
  luma_fix                  after a sat change, put the row sums of the
                             matrix back, so the look keeps its brightness.
  coef_mix / coef_from       blend the eight static chroma coefficients
                             toward the ones of the same look in another
                             package:

                                 "zv1m2-in": {"coef_mix": 0.6,
                                   "coef_from": {"package": "packages/default-18.bin",
                                                 "id": "zv1m2-in"}}

The adjustment file:

    {
      "base": "packages/upstream/default-18-film.bin",
      "out":  "build/tune/tuned-01.bin",
      "adjust": {
        "fuji-cc":   {"gain_r": 1.02, "gain_b": 0.98},
        "kodak-2383": {"gamma_exponent": 1.04},
        "fuji-nc":    {"grid_perm": "bgr"}
      }
    }

Looks are looked up by id first and by display name second.

    python tools/tune_pack.py --adjust build/tune/adjust-01.json
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import v3_package as vpkg  # noqa: E402

PERMS = {
    "rgb": (0, 1, 2),
    "rbg": (0, 2, 1),
    "grb": (1, 0, 2),
    "gbr": (1, 2, 0),
    "brg": (2, 0, 1),
    "bgr": (2, 1, 0),
}


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def apply_matrix(matrix, gains, sat=1.0):
    """Scale the rows (channel gains) and the off-diagonal terms (saturation)."""
    out = list(matrix)
    for row in range(3):
        f = gains[row]
        for col in range(3):
            v = matrix[row * 3 + col]
            if f != 1.0:
                v = v * f
            if sat != 1.0 and row != col:
                v = v * sat
            out[row * 3 + col] = int(clamp(round(v), -4096, 4096))
    return out


def apply_gamma(gamma, exponent=1.0, contrast=1.0, pivot=512):
    out = []
    for y in gamma:
        v = y
        if exponent != 1.0:
            v = 1023.0 * (v / 1023.0) ** exponent
        if contrast != 1.0:
            v = (v - pivot) * contrast + pivot
        out.append(int(clamp(round(v), 0, 1023)))
    # the kernel wants a monotonic curve; a monotonic transform keeps it
    for i in range(1, len(out)):
        if out[i] < out[i - 1]:
            out[i] = out[i - 1]
    return out


def apply_grid(grid, perm):
    """Permute the three 7-bit channels inside every grid cell.

    A cell packs one 7-bit channel per byte, at bit offsets 0, 8 and 16
    (the mask is 0x007F7F7F, so bits 7, 15 and 23..31 are unused).  The
    channels are not contiguous: the gap bits are what a wrong offset
    would land on.
    """
    order = PERMS[perm]
    out = []
    for v in grid:
        ch = [v & 0x7f, (v >> 8) & 0x7f, (v >> 16) & 0x7f]
        out.append(ch[order[0]] | (ch[order[1]] << 8) | (ch[order[2]] << 16))
    return out


def apply_grid_sat(grid, k, luma=(0.299, 0.587, 0.114)):
    """Scale the chroma of every grid cell around its own luma.

    The 405 cell grid is the colour body of a look: for the 13 looks that
    carry one it decides the saturation, and the matrix only decides the
    tint of the neutrals.  Scaling the chroma inside the grid is therefore
    the knob that moves a look's saturation; k = 1 leaves it alone.
    """
    out = []
    for v in grid:
        ch = [v & 0x7f, (v >> 8) & 0x7f, (v >> 16) & 0x7f]
        l = luma[0] * ch[0] + luma[1] * ch[1] + luma[2] * ch[2]
        n = [max(0, min(127, int(round(l + k * (c - l))))) for c in ch]
        out.append(n[0] | (n[1] << 8) | (n[2] << 16))
    return out


def source_fields(spec):
    """The four colour fields of a look in another package.

    Used to roll a look back to a curve generation that was already
    verified on the camera (fields_from), instead of nudging it with the
    knobs below.
    """
    path = ROOT / spec["package"]
    data = path.read_bytes()
    info = vpkg.parse_pkg(data)
    want_id = spec.get("id")
    want_name = spec.get("name")
    for rec_info in info["records"]:
        if (want_id and rec_info["id"] == want_id) or \
           (want_name and rec_info["name"].lower() == want_name.lower()):
            off = vpkg.HDR_SIZE + (rec_info["slot"] - 1) * vpkg.REC_SIZE
            rec = data[off: off + vpkg.REC_SIZE]
            return (list(struct.unpack_from("<9h", rec, 112)),
                    list(struct.unpack_from("<8h", rec, 132)),
                    list(struct.unpack_from("<96I", rec, 148)),
                    list(struct.unpack_from("<405I", rec, 532)))
    raise SystemExit("fields_from: no look %r in %s" % (want_id or want_name, path))


def rewrite(rec, adj):
    """Return (new record bytes, description) for one look."""
    matrix = list(struct.unpack_from("<9h", rec, 112))
    coef = list(struct.unpack_from("<8h", rec, 132))
    gamma = list(struct.unpack_from("<96I", rec, 148))
    grid = list(struct.unpack_from("<405I", rec, 532))
    notes = []

    src = adj.get("fields_from")
    if src:
        matrix, coef, gamma, grid = source_fields(src)
        notes.append("fields from %s [%s]" % (src.get("package"),
                                               src.get("id") or src.get("name")))

    gains = [adj.get("gain_r", 1.0), adj.get("gain_g", 1.0), adj.get("gain_b", 1.0)]
    sat = adj.get("sat", 1.0)
    if any(g != 1.0 for g in gains) or sat != 1.0:
        orig_sums = [sum(matrix[r * 3:r * 3 + 3]) for r in range(3)]
        matrix = apply_matrix(matrix, gains, sat)
        notes.append("matrix gain " + "/".join("%.4f" % g for g in gains)
                    + " sat %.4f" % sat)
        if adj.get("luma_fix"):
            # scaling the off-diagonal terms changes the row sums, and with
            # them the brightness of the look; put the sums back
            for r in range(3):
                s = sum(matrix[r * 3:r * 3 + 3])
                if s:
                    k = orig_sums[r] / float(s)
                    matrix[r * 3:r * 3 + 3] = [int(round(v * k))
                                              for v in matrix[r * 3:r * 3 + 3]]
            notes.append("row sums kept at " + "/".join(str(s) for s in orig_sums))
    exponent = adj.get("gamma_exponent", 1.0)
    contrast = adj.get("gamma_contrast", 1.0)
    if exponent != 1.0 or contrast != 1.0:
        gamma = apply_gamma(gamma, exponent, contrast)
        notes.append("gamma exponent %.4f contrast %.4f" % (exponent, contrast))
    perm = adj.get("grid_perm")
    if perm:
        if perm not in PERMS:
            raise SystemExit("unknown grid_perm: " + perm)
        grid = apply_grid(grid, perm)
        notes.append("grid channels -> " + perm)
    gsat = adj.get("grid_sat")
    if gsat is not None and gsat != 1.0:
        if not (0.0 < float(gsat) < 1.5):
            # the chroma map collapses the luma direction at k = 1.5, and a
            # grid that folds over itself stops being a usable LUT
            raise SystemExit("grid_sat must stay between 0 and 1.5")
        grid = apply_grid_sat(grid, float(gsat))
        notes.append("grid chroma x%.4f" % gsat)
    mix = adj.get("coef_mix")
    if mix:
        src2 = adj.get("coef_from")
        if not src2:
            raise SystemExit("coef_mix needs coef_from")
        other = source_fields(src2)[1]
        coef = [int(round(c + float(mix) * (o - c)))
                for c, o in zip(coef, other)]
        notes.append("coef mix %.2f toward %s" % (mix, src2.get("id") or src2.get("name")))

    body = (rec[:112] + struct.pack("<9h", *matrix) + rec[130:132]
            + struct.pack("<8h", *coef) + struct.pack("<96I", *gamma)
            + struct.pack("<405I", *grid))
    if len(body) != vpkg.REC_SIZE - 4:
        raise SystemExit("record body has the wrong length")
    out = body + struct.pack("<I", vpkg._rec_crc(body))
    vpkg._check_ranges(out, "adjusted record")
    return out, notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--adjust", required=True, help="adjustment json")
    args = ap.parse_args()

    spec = json.loads(Path(args.adjust).read_text(encoding="utf-8"))
    base_path = ROOT / spec.get("base", "packages/upstream/default-18-film.bin")
    out_path = ROOT / spec.get("out", "build/tune/tuned.bin")
    adjustments = spec.get("adjust", {})

    data = base_path.read_bytes()
    info = vpkg.parse_pkg(data)
    records = []
    used = set()
    print("base  %s  %d looks  fp 0x%08x" % (base_path, info["count"],
                                              info["fingerprint"]))
    print()
    print("%-22s %-18s %s" % ("look", "id", "change"))
    for rec_info in info["records"]:
        off = vpkg.HDR_SIZE + (rec_info["slot"] - 1) * vpkg.REC_SIZE
        rec = data[off: off + vpkg.REC_SIZE]
        key = rec_info["id"]
        adj = adjustments.get(key)
        if adj is None:
            for k, v in adjustments.items():
                if k.lower() == rec_info["name"].lower():
                    adj = v
                    key = k
                    break
        if adj is None:
            records.append(rec)
            continue
        used.add(key)
        new, notes = rewrite(rec, adj)
        records.append(new)
        print("%-22s %-18s %s" % (rec_info["name"], rec_info["id"],
                                   "; ".join(notes) if notes else "no change"))
    missing = [k for k in adjustments if k not in used]
    if missing:
        print()
        print("WARNING: these adjustments matched no look: " + ", ".join(missing))

    pkg = vpkg.build_pkg(records)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pkg)
    new_info = vpkg.parse_pkg(pkg)
    print()
    print("wrote %s  %d B  looks=%d  fp=0x%08x  filecrc=0x%08x"
          % (out_path, len(pkg), new_info["count"], new_info["fingerprint"],
             new_info["digest"]))
    print("manifest head: ZV3 1 %d %08x" % (new_info["count"], new_info["fingerprint"]))
    print()
    print("next: deploy it, cold boot, shoot the chart, measure, adjust again.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
