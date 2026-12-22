# -*- coding: utf-8 -*-
"""Measure ColorChecker 24 across wb_3200k and wb_5500k to quantify
cross-WB color drift under static coef[8] (no coef24 dynamic chroma)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import measure_round1 as M1
import chart_measure as CM

DIR_3200 = ROOT / "shots" / "wb_3200k"
DIR_5500 = ROOT / "shots" / "wb_5500k"
OUT_MD = ROOT / "reports" / "wb_cross_report.md"
OUT_JSON = ROOT / "reports" / "wb_cross_measured.json"
PREVIEW_DIR = Path(r"C:\Users\z\.gemini\antigravity\brain\6c47b77c-0f93-437c-b601-815d0e245155\scratch\preview")

SLOTS = M1.SLOTS  # 00 off + 01..18


def detect_centers_wb(im: Image.Image) -> tuple[list[tuple[float, float]], int, int]:
    # Chart sits roughly x in [2530..3400], y in [2040..2600] in 6000x4000
    ox, oy = 2500, 2000
    crop = im.crop((ox, oy, ox + 960, oy + 640)).convert("RGB")
    px = crop.load()
    cw, ch = crop.size

    def bright_frac_row(y, x0=80, x1=860):
        c = 0
        for x in range(x0, x1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / (x1 - x0)

    def bright_frac_col(x, y0=80, y1=540):
        c = 0
        for y in range(y0, y1):
            r, g, b = px[x, y]
            if max(r, g, b) > 55:
                c += 1
        return c / (y1 - y0)

    # Note: white protein tub sits behind the chart! So distinguish chart patches
    # by checking low-brightness black grid borders / dark chart frame.
    # Actually inside x=[80..880], y=[60..580], the chart is a crisp rectangle of 4 rows x 6 cols.
    # Find the horizontal dark strip of the chart top border: low brightness (<50) across ~700 px.
    def sat_or_dark_row(y):
        # Row inside colored patches (rows 0-2) has high saturation or dark grid lines
        c = 0
        for x in range(60, 900):
            r, g, b = px[x, y]
            if (max(r, g, b) - min(r, g, b)) > 45:
                c += 1
        return c

    # Locate chart bbox using high-saturation pixels
    y_sat = [y for y in range(ch) if sat_or_dark_row(y) > 150]
    y_top, y_bot = min(y_sat), max(y_sat)

    def sat_col(x):
        c = 0
        for y in range(y_top, y_bot + 1):
            r, g, b = px[x, y]
            if (max(r, g, b) - min(r, g, b)) > 45:
                c += 1
        return c

    x_sat = [x for x in range(cw) if sat_col(x) > 80]
    x_l, x_r = min(x_sat), max(x_sat)

    # Rows 0..2 span y_top..y_bot; row 3 (neutral) adds 1/3 of that height.
    row_pitch = (y_bot - y_top) / 3.0
    col_pitch = (x_r - x_l) / 6.0

    # Refine each patch center inside the black grid dividers
    centers = []
    for r in range(4):
        for c in range(6):
            cx = ox + x_l + (c + 0.5) * col_pitch
            cy = oy + y_top + (r + 0.5) * row_pitch
            centers.append((cx, cy))
    return centers, ox, oy


def main():
    f32 = sorted(DIR_3200.glob("*.JPG"))
    f55 = sorted(DIR_5500.glob("*.JPG"))
    assert len(f32) == 19 and len(f55) == 19, (len(f32), len(f55))

    im0 = Image.open(f32[0]).convert("RGB")
    centers, ox, oy = detect_centers_wb(im0)

    # Alignment check image
    crop = im0.crop((ox, oy, ox + 960, oy + 640))
    d = ImageDraw.Draw(crop)
    for cx, cy in centers:
        x, y = cx - ox, cy - oy
        d.rectangle((x - 16, y - 16, x + 16, y + 16), outline=(0, 255, 0), width=3)
    crop.save(PREVIEW_DIR / "aligned_wb3200.jpg", quality=92)

    p32_all = [M1.sample_patches(f, centers, half=15) for f in f32]
    p55_all = [M1.sample_patches(f, centers, half=15) for f in f55]

    ref32 = M1.stats_vs_ref(p32_all[0], p32_all[0])
    ref55 = M1.stats_vs_ref(p55_all[0], p55_all[0])

    print(f"Control 00 (3200K off): W/M/K={ref32['w_L']:.1f}/{ref32['m_L']:.1f}/{ref32['k_L']:.1f}  N6 R-B={ref32['n6_rb']:+.1f} G={ref32['n6_gd']:+.1f}")
    print(f"Control 00 (5500K off): W/M/K={ref55['w_L']:.1f}/{ref55['m_L']:.1f}/{ref55['k_L']:.1f}  N6 R-B={ref55['n6_rb']:+.1f} G={ref55['n6_gd']:+.1f}")
    de_off = sum(CM.de2000(M1.rgb_to_lab(p32_all[0][i]), M1.rgb_to_lab(p55_all[0][i])) for i in range(24)) / 24.0
    print(f"Off-vs-Off dE2000(3200K, 5500K) = {de_off:.2f}")
    print()

    hdr = f"{'Slot':<4s} {'Name':<10s} | {'dE(32,55)':>9s} | {'Δ(R-B) 32→55':<14s} | {'Δ(G-avg) 32→55':<15s} | {'Sat 32→55':<12s} | {'ΔM 32→55':<12s}"
    print(hdr)
    print("-" * len(hdr))
    rows = []
    out = {"ref32": ref32, "ref55": ref55, "de_off": round(de_off, 2), "looks": {}}
    for idx, (slot, lid, name) in enumerate(SLOTS):
        s32 = M1.stats_vs_ref(p32_all[idx], p32_all[0])
        s55 = M1.stats_vs_ref(p55_all[idx], p55_all[0])
        de = sum(CM.de2000(M1.rgb_to_lab(p32_all[idx][i]), M1.rgb_to_lab(p55_all[idx][i])) for i in range(24)) / 24.0

        rb32 = s32["n6_rb"] - ref32["n6_rb"]
        rb55 = s55["n6_rb"] - ref55["n6_rb"]
        g32 = s32["n6_gd"] - ref32["n6_gd"]
        g55 = s55["n6_gd"] - ref55["n6_gd"]
        m32 = s32["m_L"] - ref32["m_L"]
        m55 = s55["m_L"] - ref55["m_L"]

        # Drift magnitude (how much the look's OWN delta changed across WB)
        drift_rb = rb55 - rb32
        drift_g = g55 - g32

        out["looks"][slot] = {
            "id": lid, "name": name,
            "de_32_vs_55": round(de, 2),
            "rb": [round(rb32, 1), round(rb55, 1)],
            "g": [round(g32, 1), round(g55, 1)],
            "sat": [round(s32["sat_ratio"], 2), round(s55["sat_ratio"], 2)],
            "m": [round(m32, 1), round(m55, 1)],
            "drift_rb": round(drift_rb, 1),
            "drift_g": round(drift_g, 1),
        }

        print(f"{slot:<4s} {name:<10s} | {de:9.2f} | {rb32:+5.1f} → {rb55:+5.1f} | {g32:+5.1f} → {g55:+5.1f} | {s32['sat_ratio']:4.2f} → {s55['sat_ratio']:4.2f} | {m32:+4.1f} → {m55:+4.1f}")
        rows.append(
            f"| {slot} | {name} | `{de:.2f}` | `{rb32:+.1f}` → `{rb55:+.1f}` (`{drift_rb:+.1f}`) | `{g32:+.1f}` → `{g55:+.1f}` (`{drift_g:+.1f}`) | `{s32['sat_ratio']:.2f}×` → `{s55['sat_ratio']:.2f}×` | `{m32:+.1f}` → `{m55:+.1f}` |"
        )

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        "# V5.2 跨白平衡 / 跨色温稳定性测试报告（3200K vs 5500K）",
        "",
        f"- **3200K 原片基准**：白/中/黑 `L* = {ref32['w_L']:.1f}/{ref32['m_L']:.1f}/{ref32['k_L']:.1f}`，`N6 R-B = {ref32['n6_rb']:+.1f}`，`G-avg = {ref32['n6_gd']:+.1f}`",
        f"- **5500K 原片基准**：白/中/黑 `L* = {ref55['w_L']:.1f}/{ref55['m_L']:.1f}/{ref55['k_L']:.1f}`，`N6 R-B = {ref55['n6_rb']:+.1f}`，`G-avg = {ref55['n6_gd']:+.1f}`",
        f"- **原片-vs-原片色差**：`ΔE2000(3200K, 5500K) = {de_off:.2f}`",
        "",
        "| 槽 | 滤镜 | ΔE(32,55) | Δ(R-B) 暖/冷 (32→55, 漂移) | Δ(G-avg) 绿/品 (32→55, 漂移) | 饱和 (32→55) | ΔM 中灰 (32→55) |",
        "| --- | --- | ---: | --- | --- | --- | --- |",
        *rows,
        "",
    ]
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"\nSaved {OUT_MD} and {OUT_JSON}")


if __name__ == "__main__":
    main()
