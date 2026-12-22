# -*- coding: utf-8 -*-
"""Measure round3_final (1 off + 17 V5.2-r3 looks) and verify against round1_base and round2_v52r2."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import measure_round1 as M1
import chart_measure as CM

R3_DIR = ROOT / "shots" / "round3_final"
R1_JSON = ROOT / "reports" / "round1_measured.json"
R2_JSON = ROOT / "reports" / "round2_measured.json"
OUT_MD = ROOT / "reports" / "round3_final_report.md"
PREVIEW_DIR = Path(r"C:\Users\z\.gemini\antigravity\brain\6c47b77c-0f93-437c-b601-815d0e245155\scratch\preview")

MAP_R3 = [
    (0,  "00", "off",           "原片(关)"),
    (1,  "01", "zv1m2-fl",      "FL"),
    (2,  "02", "sony-fl2w",     "FL2"),
    (3,  "03", "sony-fl3w",     "FL3"),
    (4,  "04", "zv1m2-in",      "IN"),
    (5,  "05", "zv1m2-pt",      "PT"),
    (6,  "06", "fuji-provia",   "富士 Pro"),
    (7,  "07", "fuji-cc",       "富士 CC"),
    (8,  "08", "fuji-nc",       "富士 NC"),
    (9,  "09", "fuji-reala",    "富士 RA"),
    (10, "10", "fuji-nn",       "富士 NN"),
    (11, "12", "ricoh-gr-pos",  "GR 正片"),
    (12, "13", "ricoh-gr-neg",  "GR 负片"),
    (13, "14", "leica-m9",      "徕卡 M9"),
    (14, "15", "portra-400",    "Portra400"),
    (15, "16", "gold-200",      "Gold200"),
    (16, "17", "kodak-2383",    "2383"),
    (17, "18", "cinestill-800t","800T"),
]


def find_chart_origin(im: Image.Image) -> tuple[int, int]:
    """Coarse scan in the bottom-half band to locate the chart left-top corner."""
    small = im.resize((600, 400))
    px = small.load()
    # The chart has a crisp dark border & high variance/saturation cluster in y in [200..280]
    best_score = -1
    best_xy = (310, 210)
    for gy in range(195, 255, 2):
        for gx in range(180, 480, 2):
            # Look for dark frame pixels on left edge (gx) + colorful pixels inside (gx+10..gx+70, gy+10..gy+45)
            sat_cnt = 0
            dark_l = 0
            for y in range(gy + 8, gy + 48, 2):
                r, g, b = px[gx, y]
                if max(r, g, b) < 40:
                    dark_l += 1
                for x in range(gx + 8, gx + 70, 3):
                    r, g, b = px[x, y]
                    if max(r, g, b) > 70 and (max(r, g, b) - min(r, g, b)) > 55:
                        sat_cnt += 1
            score = sat_cnt + dark_l * 3
            if score > best_score:
                best_score = score
                best_xy = (gx, gy)
    ox = max(0, best_xy[0] * 10 - 30)
    oy = max(0, best_xy[1] * 10 - 30)
    return ox, oy


def detect_centers_auto(im: Image.Image) -> tuple[list[tuple[float, float]], int, int]:
    ox, oy = 3110, 2100
    crop = im.crop((ox, oy, ox + 840, oy + 600)).convert("RGB")
    px = crop.load()
    cw, ch = crop.size

    def bright_frac_row(y, x0=70, x1=min(700, cw - 40)):
        c = 0
        for x in range(x0, x1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / max(1, (x1 - x0))

    def bright_frac_col(x, y0=80, y1=min(480, ch - 40)):
        c = 0
        for y in range(y0, y1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / max(1, (y1 - y0))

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

    left_rows = [(a + 30, b + 30) for a, b in find_runs([bright_frac_row(y, 70, 360) for y in range(30, ch - 10)])[-4:]]
    right_rows = [(a + 30, b + 30) for a, b in find_runs([bright_frac_row(y, 400, min(720, cw - 20)) for y in range(30, ch - 10)])[-4:]]
    r0_cols = [(a + 10, b + 10) for a, b in find_runs([bright_frac_col(x, left_rows[0][0] + 15, left_rows[0][1] - 15) for x in range(10, cw - 10)])[:6]]
    r2_cols = [(a + 10, b + 10) for a, b in find_runs([bright_frac_col(x, left_rows[2][0] + 15, left_rows[2][1] - 15) for x in range(10, cw - 10)])[:6]]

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
    return centers, ox, oy


def main():
    r3_files = sorted(R3_DIR.glob("*.JPG"))
    assert len(r3_files) == 18, len(r3_files)

    im0 = Image.open(r3_files[0]).convert("RGB")
    centers, ox, oy = detect_centers_auto(im0)
    print(f"Detected R3 chart origin=({ox},{oy})")

    crop = im0.crop((ox, oy, min(im0.size[0], ox + 840), min(im0.size[1], oy + 600)))
    d = ImageDraw.Draw(crop)
    for cx, cy in centers:
        x, y = cx - ox, cy - oy
        d.rectangle((x - 20, y - 20, x + 20, y + 20), outline=(0, 255, 0), width=3)
    crop.save(PREVIEW_DIR / "aligned_r3_00.jpg", quality=92)

    r1_data = json.loads(R1_JSON.read_text(encoding="utf-8"))
    r2_data = json.loads(R2_JSON.read_text(encoding="utf-8"))
    base = r1_data["base"]
    ref_b = base["00"]["stats"]

    r3_patches = [M1.sample_patches(f, centers) for f in r3_files]
    ref_r3_p = r3_patches[0]
    ref_r3 = M1.stats_vs_ref(ref_r3_p, ref_r3_p)
    de_off = sum(CM.de2000(M1.rgb_to_lab(base["00"]["patches"][i]), M1.rgb_to_lab(ref_r3_p[i])) for i in range(24)) / 24.0
    print(f"Control check (base off vs r3 off): dE2000 = {de_off:.2f}")
    print()

    hdr = f"{'Slot':<4s} {'Name':<10s} | {'dE(b,r3)':>8s} {'dE(r2,r3)':>9s} | {'ΔM (b→r2→r3)':<20s} | {'ΔK (b→r2→r3)':<19s} | {'Δ(G-avg) (b→r2→r3)':<20s} | {'Sat (b→r3)':<11s}"
    print(hdr)
    print("-" * len(hdr))
    rows = []
    for r3_i, b_slot, lid, name in MAP_R3:
        p3 = r3_patches[r3_i]
        s3 = M1.stats_vs_ref(p3, ref_r3_p)
        sb = base[b_slot]["stats"]
        pb = base[b_slot]["patches"]
        de_b3 = sum(CM.de2000(M1.rgb_to_lab(pb[i]), M1.rgb_to_lab(p3[i])) for i in range(24)) / 24.0
        if b_slot in r2_data["r2"]:
            p2 = r2_data["r2"][b_slot]["patches"]
            de_23 = sum(CM.de2000(M1.rgb_to_lab(p2[i]), M1.rgb_to_lab(p3[i])) for i in range(24)) / 24.0
            dm2 = r2_data["diff"][b_slot]["dM"][1]
            dk2 = r2_data["diff"][b_slot]["dK"][1]
            dg2 = r2_data["diff"][b_slot]["dG"][1]
        else:
            de_23 = de_off
            dm2 = dk2 = dg2 = 0.0

        bm = sb["m_L"] - ref_b["m_L"]
        rm = s3["m_L"] - ref_r3["m_L"]
        bk = sb["k_L"] - ref_b["k_L"]
        rk = s3["k_L"] - ref_r3["k_L"]
        bg = sb["n6_gd"] - ref_b["n6_gd"]
        rg = s3["n6_gd"] - ref_r3["n6_gd"]
        bs, rs = sb["sat_ratio"], s3["sat_ratio"]

        print(f"{b_slot:<4s} {name:<10s} | {de_b3:8.2f} {de_23:9.2f} | {bm:+5.1f}→{dm2:+5.1f}→{rm:+5.1f} | {bk:+4.1f}→{dk2:+4.1f}→{rk:+4.1f} | {bg:+5.1f}→{dg2:+5.1f}→{rg:+5.1f} | {bs:4.2f}→{rs:4.2f}")
        rows.append(
            f"| {b_slot} | {name} | `{de_b3:.2f}` | `{de_23:.2f}` | `{bm:+.1f}`→`{dm2:+.1f}`→`{rm:+.1f}` | `{bk:+.1f}`→`{dk2:+.1f}`→`{rk:+.1f}` | `{bg:+.1f}`→`{dg2:+.1f}`→`{rg:+.1f}` | `{bs:.2f}×`→`{rs:.2f}×` |"
        )

    md = [
        "# V5.2 Round 3 终版三方量化验收报告（原版 → r2 → r3）",
        "",
        f"- **基准一致性（原版原片 vs r3 原片）**：`ΔE2000 = {de_off:.2f}`",
        "- **结论**：若关键收口槽位 `05 PT` / `09 富士 RA` / `01 FL` / `16 Gold200` 均已落位健康区间，即可直接锁定 **`我们的混合-18款-V5.2.bin`** 为正式定稿版！",
        "",
        "| 槽 | 滤镜 | ΔE(原,r3) | ΔE(r2,r3) | ΔM 中灰 (原→r2→r3) | ΔK 黑位 (原→r2→r3) | Δ(G-avg) 绿/品 (原→r2→r3) | 饱和 (原→r3) |",
        "| --- | --- | ---: | ---: | --- | --- | --- | --- |",
        *rows,
        "",
    ]
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"\nSaved {OUT_MD}")


if __name__ == "__main__":
    main()
