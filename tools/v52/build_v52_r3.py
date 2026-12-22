# -*- coding: utf-8 -*-
"""Build V5.2-r3 (final polish) from real round1_base -> round2_v52r2 measurements.

Outputs BOTH:
  - packs/V52-r3-17slot.bin        (17 slots, bypasses 18-slot dedup for verification)
  - packs/我们的混合-18款-V5.2.bin  (full 18 slots with untouched pure B&W fuji-acros restored)
"""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec_p = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec_p)
spec_p.loader.exec_module(P)

spec_r2 = importlib.util.spec_from_file_location("r2", str(ROOT / "tools" / "build_v52_r2.py"))
R2 = importlib.util.module_from_spec(spec_r2)
spec_r2.loader.exec_module(R2)

SRC = ROOT / "baseline" / "我们的混合-18款.bin"
DST_17 = ROOT / "packs" / "V52-r3-17slot.bin"
DST_18 = ROOT / "packs" / "我们的混合-18款-V5.2.bin"
REPORT = ROOT / "reports" / "r3_changelog.md"


def tune_r3(lk: dict) -> tuple[dict, str]:
    lid = lk["id"]
    if lid == "fuji-acros":
        n = dict(lk)
        n["matrix"] = list(lk["matrix"])
        n["coef"] = list(lk["coef"])
        n["gamma96"] = list(lk["gamma96"])
        n["grid405"] = list(lk["grid405"])
        return n, "纯黑白原样保留（零偏色）"

    # Start from exact r2 logic for every unchanged slot, override only the polished slots
    n = {
        "schema": lk["schema"],
        "id": lid,
        "name": lk["name"],
        "revision": 4,
        "matrix": list(lk["matrix"]),
        "coef": list(lk["coef"]),
        "gamma96": list(lk["gamma96"]),
        "grid_enabled": bool(lk["grid_enabled"]),
        "grid405": list(lk["grid405"]),
    }

    if lid == "zv1m2-fl":
        # r2: ΔM=+5.0 ΔK=-7.6 Δ(G-avg)=+1.0 -> lift shadow slightly back from -7.6
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=1.00, g_mul=0.95, b_mul=1.01)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], shadow_lift=0.025, mid_pow=1.18, hi_drop=0.03)
        note = "r3 收口：从 r2(ΔK=-7.6) 轻抬黑位并微松 mid_pow(1.22→1.18)"
    elif lid == "sony-fl2w":
        # r2: ΔM=+4.7 ΔK=-5.0 Sat=1.04x -> ease lift_drop slightly so black sits around -2
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=0.99, b_mul=0.99, sat_boost=1.06)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], mid_pow=1.24, lift_drop=0.024)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=1.16, sat_hi=162)
        note = "r3 收口：从 r2(ΔK=-5.0) 轻放黑位(lift_drop 0.045→0.024)，饱和略收(1.04→~1.00×)"
    elif lid == "sony-fl3w":
        # r2: ΔM=+3.9 ΔK=-5.0 Sat=1.06x
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=0.99, b_mul=0.98, sat_boost=1.06)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], mid_pow=1.23, lift_drop=0.030)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=1.18, sat_hi=162)
        note = "r3 收口：从 r2(ΔK=-5.0) 轻放黑位(lift_drop 0.055→0.030)，饱和略收(1.06→~1.01×)"
    elif lid == "zv1m2-pt":
        # r2 overshot G: +15.4 -> -14.5 with g_mul=0.92; exact zero is g_mul=0.96!
        # Also r2: ΔM=-5.7 ΔK=+3.1 Sat=0.99x
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=1.00, g_mul=0.958, b_mul=1.00, sat_boost=0.94)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], shadow_lift=0.018, mid_pow=0.72, stock_mix=0.25)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=0.74, sat_lo=85, sat_hi=150)
        note = "r3 关键收口：线性修正 PT 绿/品(g_mul 0.92→0.958 预计归零)，回落黑位抬升(+3.1→~0)"
    elif lid == "fuji-reala":
        # r2 overshot G: -3.0 -> +10.4 with r=0.96 b=1.02; pull g_mul down to 0.972
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.972, g_mul=0.972, b_mul=1.012)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=1.08, sat_hi=145)
        note = "r3 关键收口：压回 r2 出现的轻微偏绿(+10.4→~0)"
    elif lid == "ricoh-gr-pos":
        # r2: ΔM=-1.3 ΔK=-2.1 Δ(G-avg)=+5.9 Sat=0.93x -> tiny g_mul trim
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=0.985, b_mul=1.01, sat_boost=1.09)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], shadow_lift=0.032, mid_pow=0.88)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=1.28, sat_hi=150)
        note = "r3 微收：轻压灰阶轻微偏绿(+5.9→~+2)"
    elif lid == "kodak-gold-200":
        # r2: ΔM=+3.1 ΔK=-6.9 Δ(R-B)=+7.7 Sat=1.01x -> lift shadow back from -6.9
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.96, g_mul=1.00, b_mul=1.03, sat_boost=1.04)
        n["gamma96"] = R2.adjust_gamma(lk["gamma96"], shadow_lift=0.025, mid_pow=1.15, lift_drop=0.0)
        n["coef"] = R2.adjust_coef_sat(lk["coef"], sat_mul=1.10, sat_hi=135)
        note = "r3 收口：从 r2(ΔK=-6.9) 轻抬黑位并微松 mid_pow(1.20→1.15)"
    else:
        n, note = R2.tune(lk)
        n["revision"] = 4
        note = "沿用 r2（实测已落位健康区间）— " + note

    return n, note


def main() -> int:
    info = P.inspect_bundle(SRC.read_bytes())
    looks_18 = []
    looks_17 = []
    rows = []
    for i, lk in enumerate(info["looks"], 1):
        nlk, note = tune_r3(lk)
        looks_18.append(nlk)
        if lk["id"] != "fuji-acros":
            looks_17.append(nlk)
        rows.append(f"| {i:02d} | `{lk['id']}` | {lk['name']} | {note} |")

    b17 = P.pack_bundle(looks_17)
    b18 = P.pack_bundle(looks_18)
    DST_17.write_bytes(b17)
    DST_18.write_bytes(b18)

    v17 = P.inspect_bundle(DST_17.read_bytes())
    v18 = P.inspect_bundle(DST_18.read_bytes())
    s17 = hashlib.sha256(b17).hexdigest()[:12]
    s18 = hashlib.sha256(b18).hexdigest()[:12]

    md = [
        "# V5.2-r3 最终收口变更单",
        "",
        f"- **17 槽复测包**：`packs/{DST_17.name}`（`{len(b17)} B`，SHA-256 `{s17}`，CRC32 `{v17['file_crc32']:#010x}`）",
        f"- **18 槽正式定稿包**：`packs/{DST_18.name}`（`{len(b18)} B`，SHA-256 `{s18}`，CRC32 `{v18['file_crc32']:#010x}`，已恢复第 11 槽纯黑白 `富士 AC`）",
        "",
        "| 槽 | ID | 名称 | 说明 |",
        "| --- | --- | --- | --- |",
        *rows,
        "",
        "## 使用提示",
        "- 如果你目前相机里装的是 `V52-r2-17slot.bin`（17 槽），直接换成 **`我们的混合-18款-V5.2.bin`（18 槽）** 槽数 `17 → 18` 不同，**会直接触发强制重载**，无需再绕道！",
        "- 之前装过原版 18 槽的机身，也可以先切一下 `17 槽`（或任意其他槽数包）再切回 `我们的混合-18款-V5.2.bin`。",
        "",
    ]
    REPORT.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {DST_17} ({len(b17)} B, count={v17['count']}, sha256={s17})")
    print(f"Wrote {DST_18} ({len(b18)} B, count={v18['count']}, sha256={s18})")
    print(f"Wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
