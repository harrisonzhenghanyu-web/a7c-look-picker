# -*- coding: utf-8 -*-
"""Measure star_v52 (8), gloam_v52 (16), riye_v52 (13) and compare against base measurements."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import measure_round1 as M1
import measure_wb_cross as MW
import chart_measure as CM

spec = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

BASE = json.loads((ROOT / "reports" / "three_packs_base.json").read_text(encoding="utf-8"))
OUT_MD = ROOT / "reports" / "three_packs_v52_verify.md"

CONFIGS = [
    ("star",  "星星推荐-8款.bin", "star_base",  "star_v52"),
    ("gloam", "GLOAM.bin",      "gloam_base", "gloam_v52"),
    ("riye",  "日夜胶卷.bin",    "riye_base",  "riye_v52"),
]


def main():
    md = ["# 三大滤镜包（星星推荐 / GLOAM / 日夜胶卷）V5.2 真机量化验收报告", ""]
    for key, bin_name, b_dir, v_dir in CONFIGS:
        info = P.inspect_bundle((ROOT / "inputs" / bin_name).read_bytes())
        b_files = sorted((ROOT / "shots" / b_dir).glob("*.JPG"))
        v_files = sorted((ROOT / "shots" / v_dir).glob("*.JPG"))
        assert len(b_files) == info["count"] + 1 and len(v_files) == info["count"] + 1

        c_b, _, _ = MW.detect_centers_wb(Image.open(b_files[0]).convert("RGB"))
        c_v, _, _ = MW.detect_centers_wb(Image.open(v_files[0]).convert("RGB"))

        pb_all = [M1.sample_patches(f, c_b, half=15) for f in b_files]
        pv_all = [M1.sample_patches(f, c_v, half=15) for f in v_files]

        ref_v = M1.stats_vs_ref(pv_all[0], pv_all[0])
        de_off = sum(CM.de2000(M1.rgb_to_lab(pb_all[0][i]), M1.rgb_to_lab(pv_all[0][i])) for i in range(24)) / 24.0

        print(f"=== {bin_name} ({info['count']} looks)  off-vs-off dE={de_off:.2f} ===")
        hdr = f"  {'#':>2s} {'Name':<18s} | {'dE':>5s} | {'dM (b→v)':<13s} | {'dK (b→v)':<13s} | {'dW (b→v)':<13s} | {'Sat (b→v)':<12s}"
        print(hdr)
        md += [
            f"## {bin_name}（{info['count']} 档，原片对照误差 `ΔE = {de_off:.2f}`）",
            "",
            "| 槽 | 滤镜 | ΔE(原,V5.2) | ΔM 中灰 (原→新) | ΔK 黑位 (原→新) | ΔW 白点 (原→新) | 饱和 (原→新) |",
            "| --- | --- | ---: | --- | --- | --- | --- |",
        ]

        for i, lk in enumerate(info["looks"], 1):
            bm = BASE[key]["looks"][i - 1]
            sv = M1.stats_vs_ref(pv_all[i], pv_all[0])
            de = sum(CM.de2000(M1.rgb_to_lab(pb_all[i][j]), M1.rgb_to_lab(pv_all[i][j])) for j in range(24)) / 24.0

            dwv = sv["w_L"] - ref_v["w_L"]
            dmv = sv["m_L"] - ref_v["m_L"]
            dkv = sv["k_L"] - ref_v["k_L"]
            satv = sv["sat_ratio"]

            print(f"  {i:02d} {lk['name']:<18s} | {de:5.2f} | {bm['dm']:+5.1f}→{dmv:+5.1f} | {bm['dk']:+5.1f}→{dkv:+5.1f} | {bm['dw']:+5.1f}→{dwv:+5.1f} | {bm['sat']:4.2f}→{satv:4.2f}")
            md.append(
                f"| {i:02d} | {lk['name']} | `{de:.2f}` | `{bm['dm']:+.1f}`→`{dmv:+.1f}` | `{bm['dk']:+.1f}`→`{dkv:+.1f}` | `{bm['dw']:+.1f}`→`{dwv:+.1f}` | `{bm['sat']:.2f}×`→`{satv:.2f}×` |"
            )

        md.append("")
        print()

    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"Saved {OUT_MD}")


if __name__ == "__main__":
    main()
