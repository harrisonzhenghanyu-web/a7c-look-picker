# -*- coding: utf-8 -*-
"""Measure ColorChecker 24 for star_base (8), gloam_base (16), and riye_base (13)."""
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

spec = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

PACK_CONFIG = [
    ("star",  "星星推荐-8款.bin", "star_base"),
    ("gloam", "GLOAM.bin",      "gloam_base"),
    ("riye",  "日夜胶卷.bin",    "riye_base"),
]

OUT_JSON = ROOT / "reports" / "three_packs_base.json"
OUT_MD = ROOT / "reports" / "three_packs_base_diagnosis.md"


def main():
    all_data = {}
    md = ["# 三大滤镜包原版真机色卡实测诊断（5500K 标准光）", ""]

    for key, bin_name, shot_dir in PACK_CONFIG:
        info = P.inspect_bundle((ROOT / "inputs" / bin_name).read_bytes())
        files = sorted((ROOT / "shots" / shot_dir).glob("*.JPG"))
        assert len(files) == info["count"] + 1, (key, len(files), info["count"])

        im0 = Image.open(files[0]).convert("RGB")
        centers, _ox, _oy = MW.detect_centers_wb(im0)
        patches = [M1.sample_patches(f, centers, half=15) for f in files]
        ref = M1.stats_vs_ref(patches[0], patches[0])

        print(f"=== {bin_name} ({info['count']} looks)  off: W/M/K={ref['w_L']:.1f}/{ref['m_L']:.1f}/{ref['k_L']:.1f} R-B={ref['n6_rb']:+.1f} G={ref['n6_gd']:+.1f} ===")
        md.append(f"## {bin_name}（{info['count']} 档）")
        md.append("")
        md.append(f"> 原片基准：W/M/K `L* = {ref['w_L']:.1f}/{ref['m_L']:.1f}/{ref['k_L']:.1f}`，`N6 R-B = {ref['n6_rb']:+.1f}`，`G-avg = {ref['n6_gd']:+.1f}`。")
        md.append("")
        md.append("| 槽 | 滤镜 | ΔW | ΔM | ΔK | Δ(R-B) | Δ(G-avg) | 饱和 | 问题标记 |")
        md.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")

        entries = []
        for i, lk in enumerate(info["looks"], 1):
            s = M1.stats_vs_ref(patches[i], patches[0])
            dw = s["w_L"] - ref["w_L"]
            dm = s["m_L"] - ref["m_L"]
            dk = s["k_L"] - ref["k_L"]
            drb = s["n6_rb"] - ref["n6_rb"]
            dg = s["n6_gd"] - ref["n6_gd"]
            sat = s["sat_ratio"]
            m = lk["matrix"]
            bw = (m[0:3] == m[3:6] == m[6:9])

            flags = []
            if bw:
                flags.append("黑白")
            else:
                if abs(dm) >= 6:
                    flags.append("中灰亮" if dm > 0 else "中灰暗")
                if dk >= 4:
                    flags.append("抬黑")
                elif dk <= -5:
                    flags.append("死黑")
                if dw <= -5:
                    flags.append("高光闷")
                if abs(drb) >= 14:
                    flags.append("偏暖" if drb > 0 else "偏冷")
                if abs(dg) >= 7:
                    flags.append("偏绿" if dg > 0 else "偏品")
                if sat <= 0.78:
                    flags.append("欠饱和")
                elif sat >= 1.12:
                    flags.append("过饱和")
            fstr = "、".join(flags) if flags else "均衡"
            print(f"  {i:02d} {lk['name']:<20s} dW={dw:+5.1f} dM={dm:+5.1f} dK={dk:+5.1f} dRB={drb:+6.1f} dG={dg:+5.1f} sat={sat:.2f} | {fstr}")
            md.append(f"| {i:02d} | {lk['name']} | {dw:+.1f} | {dm:+.1f} | {dk:+.1f} | {drb:+.1f} | {dg:+.1f} | {sat:.2f}× | {fstr} |")
            entries.append({
                "slot": i, "id": lk["id"], "name": lk["name"], "bw": bw,
                "dw": round(dw, 2), "dm": round(dm, 2), "dk": round(dk, 2),
                "drb": round(drb, 2), "dg": round(dg, 2), "sat": round(sat, 3),
            })

        all_data[key] = {"bin": bin_name, "ref": ref, "looks": entries}
        md.append("")
        print()

    OUT_JSON.write_text(json.dumps(all_data, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"Saved {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
