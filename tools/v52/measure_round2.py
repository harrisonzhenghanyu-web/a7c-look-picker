# -*- coding: utf-8 -*-
"""Measure round2_v52r2 (1 off + 17 tuned looks) and compare directly against round1_base."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image, ExifTags, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import measure_round1 as M1
import chart_measure as CM

R2_DIR = ROOT / "shots" / "round2_v52r2"
R1_JSON = ROOT / "reports" / "round1_measured.json"
OUT_JSON = ROOT / "reports" / "round2_measured.json"
OUT_MD = ROOT / "reports" / "round2_compare.md"
PREVIEW_DIR = Path(r"C:\Users\z\.gemini\antigravity\brain\6c47b77c-0f93-437c-b601-815d0e245155\scratch\preview")

# Mapping: (r2_idx, base_slot_str, id, name)
MAP_R2 = [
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
    # base slot 11 (fuji-acros) was omitted from 17-slot test bundle
    (11, "12", "ricoh-gr-pos",  "GR 正片"),
    (12, "13", "ricoh-gr-neg",  "GR 负片"),
    (13, "14", "leica-m9",      "徕卡 M9"),
    (14, "15", "portra-400",    "Portra400"),
    (15, "16", "gold-200",      "Gold200"),
    (16, "17", "kodak-2383",    "2383"),
    (17, "18", "cinestill-800t","800T"),
]


def read_exif(p: Path):
    im = Image.open(p)
    exif = im.getexif()
    ifd = exif.get_ifd(0x8769)
    return {
        "ExposureTime": str(ifd.get(33434)),
        "FNumber": str(ifd.get(33437)),
        "ISO": str(ifd.get(34855)),
        "WB": str(ifd.get(41987)),
    }


def detect_centers_r2(im: Image.Image) -> tuple[list[tuple[float, float]], int, int]:
    ox, oy = 3130, 2100
    crop = im.crop((ox, oy, ox + 820, oy + 580)).convert("RGB")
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

    left_rows = [(a + 40, b + 40) for a, b in find_runs([bright_frac_row(y, 70, 360) for y in range(40, ch - 20)])[-4:]]
    right_rows = [(a + 40, b + 40) for a, b in find_runs([bright_frac_row(y, 420, 710) for y in range(40, ch - 20)])[-4:]]
    r0_cols = [(a + 10, b + 10) for a, b in find_runs([bright_frac_col(x, left_rows[0][0] + 15, left_rows[0][1] - 15) for x in range(10, 790)])[:6]]
    r2_cols = [(a + 10, b + 10) for a, b in find_runs([bright_frac_col(x, left_rows[2][0] + 15, left_rows[2][1] - 15) for x in range(10, 790)])[:6]]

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
    r2_files = sorted(R2_DIR.glob("*.JPG"))
    assert len(r2_files) == 18, len(r2_files)

    print("R2[0] EXIF:", read_exif(r2_files[0]))
    im0 = Image.open(r2_files[0]).convert("RGB")
    centers, ox, oy = detect_centers_r2(im0)

    # Save alignment check image
    crop = im0.crop((ox, oy, ox + 820, oy + 580))
    d = ImageDraw.Draw(crop)
    for cx, cy in centers:
        x, y = cx - ox, cy - oy
        d.rectangle((x - 20, y - 20, x + 20, y + 20), outline=(0, 255, 0), width=3)
    crop.save(PREVIEW_DIR / "aligned_r2_00.jpg", quality=92)

    r1_data = json.loads(R1_JSON.read_text(encoding="utf-8"))
    base = r1_data["base"]
    ref_b = base["00"]["stats"]

    r2_patches = [M1.sample_patches(f, centers) for f in r2_files]
    ref_r2_p = r2_patches[0]
    ref_r2 = M1.stats_vs_ref(ref_r2_p, ref_r2_p)

    de_off = sum(CM.de2000(M1.rgb_to_lab(base["00"]["patches"][i]), M1.rgb_to_lab(ref_r2_p[i])) for i in range(24)) / 24.0
    print(f"Control check (off vs off): dE2000 = {de_off:.2f}")
    print()

    header = f"{'Slot':<4s} {'Name':<10s} | {'dE(b,r2)':>8s} | {'ΔM (b→r2)':<14s} | {'ΔK (b→r2)':<13s} | {'Δ(R-B) (b→r2)':<14s} | {'Δ(G-avg) (b→r2)':<15s} | {'Sat (b→r2)':<13s}"
    print(header)
    print("-" * len(header))

    out_data = {"de_off_vs_off": round(de_off, 2), "r2": {}, "diff": {}}
    md_rows = []
    for r2_i, b_slot, lid, name in MAP_R2:
        p2 = r2_patches[r2_i]
        s2 = M1.stats_vs_ref(p2, ref_r2_p)
        sb = base[b_slot]["stats"]
        pb = base[b_slot]["patches"]
        de_br = sum(CM.de2000(M1.rgb_to_lab(pb[i]), M1.rgb_to_lab(p2[i])) for i in range(24)) / 24.0

        bm, rm = sb["m_L"] - ref_b["m_L"], s2["m_L"] - ref_r2["m_L"]
        bk, rk = sb["k_L"] - ref_b["k_L"], s2["k_L"] - ref_r2["k_L"]
        brb, rrb = sb["n6_rb"] - ref_b["n6_rb"], s2["n6_rb"] - ref_r2["n6_rb"]
        bg, rg = sb["n6_gd"] - ref_b["n6_gd"], s2["n6_gd"] - ref_r2["n6_gd"]
        bs, rs = sb["sat_ratio"], s2["sat_ratio"]

        out_data["r2"][b_slot] = {"id": lid, "name": name, "file": r2_files[r2_i].name, "patches": [[round(v, 2) for v in p] for p in p2], "stats": s2}
        out_data["diff"][b_slot] = {"de_base_vs_r2": round(de_br, 2), "dM": [round(bm, 1), round(rm, 1)], "dK": [round(bk, 1), round(rk, 1)], "dRB": [round(brb, 1), round(rrb, 1)], "dG": [round(bg, 1), round(rg, 1)], "sat": [round(bs, 2), round(rs, 2)]}

        s_line = f"{b_slot:<4s} {name:<10s} | {de_br:8.2f} | {bm:+5.1f} → {rm:+5.1f} | {bk:+4.1f} → {rk:+4.1f} | {brb:+5.1f} → {rrb:+5.1f} | {bg:+5.1f} → {rg:+5.1f} | {bs:4.2f} → {rs:4.2f}"
        print(s_line)
        md_rows.append(
            f"| {b_slot} | {name} | `{de_br:.2f}` | `{bm:+.1f}` → `{rm:+.1f}` | `{bk:+.1f}` → `{rk:+.1f}` | `{brb:+.1f}` → `{rrb:+.1f}` | `{bg:+.1f}` → `{rg:+.1f}` | `{bs:.2f}×` → `{rs:.2f}×` |"
        )

    OUT_JSON.write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        "# V5.2 Round 2 真机 A/B 量化对比报告（原版 vs V5.2-r2）",
        "",
        f"- **基准校验（原片 vs 原片）**：`ΔE2000 = {de_off:.2f}`",
        "- **说明**：所有 `Δ` 值均已分别减去各自组内的原片 `00`，直接反映滤镜本身施加的变化。",
        "- **生效确认**：查看 `ΔE(b, r2)` 列（大于 `1.5` 即肉眼明显可见的真实改动）。",
        "",
        "| 槽 | 滤镜 | ΔE(原版,r2) | ΔM 中灰亮度 | ΔK 黑位 | Δ(R-B) 暖/冷 | Δ(G-avg) 绿/品 | 饱和倍率 |",
        "| --- | --- | ---: | --- | --- | --- | --- | --- |",
        *md_rows,
        "",
    ]
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"\nSaved {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
