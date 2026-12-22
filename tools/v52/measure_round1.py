# -*- coding: utf-8 -*-
"""Measure all 38 ColorChecker shots (round1_base vs round1_v52r1) and compare."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import chart_measure as CM

BASE_DIR = ROOT / "shots" / "round1_base"
R1_DIR = ROOT / "shots" / "round1_v52r1"
OUT_JSON = ROOT / "reports" / "round1_measured.json"

SLOTS = [
    ("00", "off",           "原片(关)"),
    ("01", "zv1m2-fl",      "FL"),
    ("02", "sony-fl2w",     "FL2"),
    ("03", "sony-fl3w",     "FL3"),
    ("04", "zv1m2-in",      "IN"),
    ("05", "zv1m2-pt",      "PT"),
    ("06", "fuji-provia",   "富士 Pro"),
    ("07", "fuji-cc",       "富士 CC"),
    ("08", "fuji-nc",       "富士 NC"),
    ("09", "fuji-reala",    "富士 RA"),
    ("10", "fuji-nn",       "富士 NN"),
    ("11", "fuji-acros",    "富士 AC"),
    ("12", "ricoh-gr-pos",  "GR 正片"),
    ("13", "ricoh-gr-neg",  "GR 负片"),
    ("14", "leica-m9",      "徕卡 M9"),
    ("15", "portra-400",    "Portra400"),
    ("16", "gold-200",      "Gold200"),
    ("17", "kodak-2383",    "2383"),
    ("18", "cinestill-800t","800T"),
]

# Reuse exact corner detection from scratch script
def detect_centers(im: Image.Image) -> list[tuple[float, float]]:
    ox, oy = 2520, 2130
    crop = im.crop((ox, oy, 3320, 2670)).convert("RGB")
    px = crop.load()
    ch = crop.size[1]

    def bright_frac_row(y, x0=70, x1=700):
        c = 0
        for x in range(x0, x1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / (x1 - x0)

    def bright_frac_col(x, y0=80, y1=480):
        c = 0
        for y in range(y0, y1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / (y1 - y0)

    def find_runs(vals, thr=0.45, min_len=55):
        runs = []
        in_r = False
        st = 0
        for i, v in enumerate(vals):
            if v >= thr and not in_r:
                in_r = True
                st = i
            elif v < thr and in_r:
                in_r = False
                if i - st >= min_len:
                    runs.append((st, i - 1))
        if in_r and len(vals) - st >= min_len:
            runs.append((st, len(vals) - 1))
        return runs

    left_rows = [(a + 50, b + 50) for a, b in find_runs([bright_frac_row(y, 70, 360) for y in range(50, ch - 20)])[-4:]]
    right_rows = [(a + 50, b + 50) for a, b in find_runs([bright_frac_row(y, 420, 710) for y in range(50, ch - 20)])[-4:]]
    r0_cols = [(a + 20, b + 20) for a, b in find_runs([bright_frac_col(x, left_rows[0][0] + 15, left_rows[0][1] - 15) for x in range(20, 760)])[:6]]
    r2_cols = [(a + 20, b + 20) for a, b in find_runs([bright_frac_col(x, left_rows[2][0] + 15, left_rows[2][1] - 15) for x in range(20, 760)])[:6]]

    centers = []
    for r in range(4):
        yl = 0.5 * (left_rows[r][0] + left_rows[r][1])
        yr = 0.5 * (right_rows[r][0] + right_rows[r][1])
        for c in range(6):
            x0 = 0.5 * (r0_cols[c][0] + r0_cols[c][1])
            x2 = 0.5 * (r2_cols[c][0] + r2_cols[c][1])
            x = x0 + (x2 - x0) * (r / 2.0)
            y = yl + (yr - yl) * ((c + 0.5) / 6.0)
            centers.append((ox + x, oy + y))
    return centers


def sample_patches(img_path: Path, centers: list[tuple[float, float]], half: int = 20):
    im = Image.open(img_path).convert("RGB")
    px = im.load()
    patches = []
    for cx, cy in centers:
        x0, x1 = int(cx) - half, int(cx) + half
        y0, y1 = int(cy) - half, int(cy) + half
        rs = gs = bs = n = 0
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                r, g, b = px[x, y]
                rs += r; gs += g; bs += b; n += 1
        patches.append((rs / n, gs / n, bs / n))
    return patches


def rgb_to_lab(rgb):
    return CM.xyz_to_lab(*CM.rgb_to_xyz(*rgb))


def stats_vs_ref(patches, ref_patches):
    labs = [rgb_to_lab(p) for p in patches]
    rlabs = [rgb_to_lab(p) for p in ref_patches]
    # Neutral row: patches 18..23 (white, N8, N6, N4, N3, black)
    w_L = labs[18][0]
    m_L = labs[20][0]
    k_L = labs[23][0]
    # Neutral 6 (patch 20) tint
    n6 = patches[20]
    n6_rb = n6[0] - n6[2]
    n6_gd = n6[1] - 0.5 * (n6[0] + n6[2])
    # Color patches 0..17 sat ratio & mean dE2000
    sat_ratios = []
    de_all = [CM.de2000(labs[i], rlabs[i]) for i in range(24)]
    for i in range(18):
        cr = math.hypot(rlabs[i][1], rlabs[i][2])
        co = math.hypot(labs[i][1], labs[i][2])
        if cr > 8.0:
            sat_ratios.append(co / cr)
    sat_ratio = sum(sat_ratios) / len(sat_ratios) if sat_ratios else 0.0
    # Light skin (patch 1) delta Lab
    skin_dL = labs[1][0] - rlabs[1][0]
    skin_da = labs[1][1] - rlabs[1][1]
    skin_db = labs[1][2] - rlabs[1][2]
    return {
        "de_mean": sum(de_all) / 24.0,
        "w_L": w_L,
        "m_L": m_L,
        "k_L": k_L,
        "n6_rgb": [round(x, 1) for x in n6],
        "n6_rb": n6_rb,
        "n6_gd": n6_gd,
        "sat_ratio": sat_ratio,
        "skin_dLab": [round(skin_dL, 1), round(skin_da, 1), round(skin_db, 1)],
    }


def main():
    base_files = sorted(BASE_DIR.glob("*.JPG"))
    r1_files = sorted(R1_DIR.glob("*.JPG"))
    assert len(base_files) == 19 and len(r1_files) == 19, (len(base_files), len(r1_files))

    c_base = detect_centers(Image.open(base_files[0]))
    c_r1 = detect_centers(Image.open(r1_files[0]))

    data = {"base": {}, "r1": {}, "compare": {}}
    base_patches = [sample_patches(f, c_base) for f in base_files]
    r1_patches = [sample_patches(f, c_r1) for f in r1_files]

    ref_b = base_patches[0]
    ref_r = r1_patches[0]

    print(f"{'Slot':<4s} {'Name':<10s} | {'Base: W/M/K L*':<14s} {'N6 R-B/G':<11s} {'Sat':>5s} | {'V5.2r1: W/M/K':<14s} {'N6 R-B/G':<11s} {'Sat':>5s} | {'dE(b,r1)':>8s}")
    print("-" * 108)
    for idx, (slot, lid, name) in enumerate(SLOTS):
        pb = base_patches[idx]
        pr = r1_patches[idx]
        sb = stats_vs_ref(pb, ref_b)
        sr = stats_vs_ref(pr, ref_r)
        de_br = sum(CM.de2000(rgb_to_lab(pb[i]), rgb_to_lab(pr[i])) for i in range(24)) / 24.0
        data["base"][slot] = {"id": lid, "name": name, "file": base_files[idx].name, "patches": [[round(v, 2) for v in p] for p in pb], "stats": sb}
        data["r1"][slot] = {"id": lid, "name": name, "file": r1_files[idx].name, "patches": [[round(v, 2) for v in p] for p in pr], "stats": sr}
        data["compare"][slot] = {"id": lid, "name": name, "de_base_vs_r1": round(de_br, 2)}

        bwmk = f"{sb['w_L']:4.1f}/{sb['m_L']:4.1f}/{sb['k_L']:3.1f}"
        bn6 = f"{sb['n6_rb']:+5.1f}/{sb['n6_gd']:+4.1f}"
        rwmk = f"{sr['w_L']:4.1f}/{sr['m_L']:4.1f}/{sr['k_L']:3.1f}"
        rn6 = f"{sr['n6_rb']:+5.1f}/{sr['n6_gd']:+4.1f}"
        print(f"{slot:<4s} {name:<10s} | {bwmk:<14s} {bn6:<11s} {sb['sat_ratio']:5.2f} | {rwmk:<14s} {rn6:<11s} {sr['sat_ratio']:5.2f} | {de_br:8.2f}")

    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved full measurements to {OUT_JSON}")


if __name__ == "__main__":
    main()
