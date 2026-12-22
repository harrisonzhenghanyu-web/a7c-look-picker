# -*- coding: utf-8 -*-
"""Build V5.2-r2 (17 slots, excluding already-perfect B&W Acros so slot count != 18
and the camera is guaranteed to reload the pack instead of hitting the 18-slot dedup bug).

Every adjustment is directly driven by round1_base real ColorChecker 24 measurements.
"""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

SRC = ROOT / "baseline" / "我们的混合-18款.bin"
DST = ROOT / "packs" / "V52-r2-17slot.bin"
REPORT = ROOT / "reports" / "r2_changelog.md"
STOCK_G = list(P.STOCK_GAMMA96)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def row_sums(m: list[int]) -> list[int]:
    return [sum(m[0:3]), sum(m[3:6]), sum(m[6:9])]


def adjust_matrix_rgb(m: list[int], r_mul=1.0, g_mul=1.0, b_mul=1.0, sat_boost=1.0) -> list[int]:
    """Scale each row for tint/gain correction and optionally boost off-diagonal chroma separation."""
    out = []
    muls = (r_mul, g_mul, b_mul)
    for r in range(3):
        row = list(m[r * 3 : r * 3 + 3])
        s = sum(row)
        mean = s / 3.0
        # Chroma boost around equal-weight mean preserves row sum (neutral gray balance!)
        boosted = [row[c] * sat_boost + mean * (1.0 - sat_boost) for c in range(3)]
        scaled = [int(round(clamp(v * muls[r], -4096, 4096))) for v in boosted]
        out.extend(scaled)
    return out


def adjust_gamma(g: list[int], shadow_lift=0.0, mid_pow=1.0, hi_drop=0.0, lift_drop=0.0, stock_mix=0.0) -> list[int]:
    """Shape gamma96 smoothly while guaranteeing strict non-decreasing uint10."""
    out = []
    prev = 0
    for i, v in enumerate(g):
        t = i / 95.0
        x = v / 1023.0
        # Lower shadow lift (for black lift like FL2/FL3)
        if lift_drop > 0.0:
            x -= lift_drop * ((1.0 - t) ** 2.6)
        # Raise crushed blacks (for dark shadows like CC/NC/GR/2383/800T/PT)
        if shadow_lift > 0.0:
            x += shadow_lift * ((1.0 - t) ** 2.2) * (1.0 - 0.3 * t)
        # Gentle highlight pull (for FL +7.9)
        if hi_drop > 0.0:
            x -= hi_drop * (t ** 1.8)
        x = clamp(x, 0.0, 1.0)
        if mid_pow != 1.0:
            x = x ** mid_pow
        if stock_mix > 0.0:
            sx = STOCK_G[i] / 1023.0
            x = x * (1.0 - stock_mix) + sx * stock_mix
        iv = int(round(clamp(x * 1023.0, prev, 1023.0)))
        out.append(iv)
        prev = iv
    return out


def adjust_coef_sat(coef: list[int], sat_mul=1.0, sat_lo=0, sat_hi=220, hue_pull=0.0) -> list[int]:
    out = list(coef)
    for i in range(4):
        out[i] = int(clamp(round(out[i] * (1.0 - hue_pull)), -256, 255))
    for i in range(4, 8):
        out[i] = int(clamp(round(out[i] * sat_mul), sat_lo, sat_hi))
    return out


def tune(lk: dict) -> tuple[dict, str]:
    lid = lk["id"]
    n = {
        "schema": lk["schema"],
        "id": lid,
        "name": lk["name"],
        "revision": 3,
        "matrix": list(lk["matrix"]),
        "coef": list(lk["coef"]),
        "gamma96": list(lk["gamma96"]),
        "grid_enabled": bool(lk["grid_enabled"]),
        "grid405": list(lk["grid405"]),
    }

    # Based directly on round1_base real ColorChecker measurements (relative to shot 00):
    if lid == "zv1m2-fl":
        # ΔW=+7.9 ΔM=+12.2 Δ(G-avg)=+7.6
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=1.00, g_mul=0.95, b_mul=1.01)
        n["gamma96"] = adjust_gamma(lk["gamma96"], mid_pow=1.22, hi_drop=0.03)
        note = "压回中灰偏亮(ΔM=+12.2)、高光(+7.9)并去灰阶绿偏(+7.6)"
    elif lid == "sony-fl2w":
        # ΔM=+11.5 ΔK=+4.7 Sat=0.80x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=0.99, b_mul=0.99, sat_boost=1.06)
        n["gamma96"] = adjust_gamma(lk["gamma96"], mid_pow=1.25, lift_drop=0.045)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.18, sat_hi=165)
        note = "压回中灰(+11.5)、收黑位抬灰(+4.7)、补饱和(0.80→~0.94×)"
    elif lid == "sony-fl3w":
        # ΔM=+10.6 ΔK=+6.3 Sat=0.79x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=0.99, b_mul=0.98, sat_boost=1.06)
        n["gamma96"] = adjust_gamma(lk["gamma96"], mid_pow=1.24, lift_drop=0.055)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.20, sat_hi=165)
        note = "压回中灰(+10.6)、收黑位抬灰(+6.3)、补饱和(0.79→~0.94×)"
    elif lid == "zv1m2-in":
        # Already balanced (ΔM=+4.1 ΔK=+2.7 Sat=0.90x), tiny polish
        n["gamma96"] = adjust_gamma(lk["gamma96"], mid_pow=1.06, lift_drop=0.015)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.06, sat_hi=150)
        note = "原基线已均衡，仅轻微收紧中灰/黑位"
    elif lid == "zv1m2-pt":
        # WORST slot: ΔM=-14.7 ΔK=-7.1 Δ(G-avg)=+15.4 Sat=1.18x Skin ΔL=-16.2 Δa=+11.3
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=1.00, g_mul=0.92, b_mul=1.00, sat_boost=0.94)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.04, mid_pow=0.74, stock_mix=0.25)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=0.74, sat_lo=85, sat_hi=150)
        note = "大幅提亮中灰(-14.7)、解救死黑(-7.1)、去绿偏(+15.4)、降过饱和(1.18→~0.98×)"
    elif lid == "fuji-provia":
        # Very balanced already; slight polish for Δ(R-B)=+9.0 / Δ(G-avg)=-5.5
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.98, g_mul=1.01, b_mul=1.00)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.05, sat_hi=155)
        note = "原基线均衡，微调灰阶偏暖红(+9.0/-5.5)"
    elif lid == "fuji-cc":
        # ΔK=-7.2 Δ(G-avg)=+8.6 Sat=0.76x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=1.02, g_mul=0.95, b_mul=1.01, sat_boost=1.07)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.032, mid_pow=0.90)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.22, sat_hi=145)
        note = "解救死黑(-7.2)、去灰阶绿偏(+8.6)、补饱和(0.76→~0.92×)"
    elif lid == "fuji-nc":
        # ΔK=-6.2 Δ(R-B)=+20.3 Δ(G-avg)=-7.8 Sat=0.79x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.95, g_mul=1.02, b_mul=1.04, sat_boost=1.05)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.028, mid_pow=0.96)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.18, sat_hi=135, hue_pull=0.12)
        note = "解救死黑(-6.2)、收敛偏暖品(+20.3/-7.8)、补饱和(0.79→~0.92×)"
    elif lid == "fuji-reala":
        # Balanced, slight skin red Δa=+11.5 and warm +10.8
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.96, g_mul=1.00, b_mul=1.02)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.08, sat_hi=145)
        note = "温和回落肤色偏红(Δa=+11.5)与微暖灰阶"
    elif lid == "fuji-nn":
        # Strong warm/magenta shift Δ(R-B)=+25.6 Δ(G-avg)=-10.4
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.94, g_mul=1.03, b_mul=1.06)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.08, sat_hi=135, hue_pull=0.14)
        note = "收敛过强的暖品偏色(+25.6/-10.4)，保留琥珀氛围"
    elif lid == "ricoh-gr-pos":
        # ΔK=-7.3 ΔM=-5.5 Sat=0.72x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.97, g_mul=1.00, b_mul=1.01, sat_boost=1.09)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.032, mid_pow=0.88)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.28, sat_hi=150)
        note = "补饱和(0.72→~0.95×)、解救死黑(-7.3)与偏暗中灰(-5.5)"
    elif lid == "ricoh-gr-neg":
        # ΔK=-5.8 Δ(R-B)=+18.3 Sat=0.70x (lowest sat in pack!)
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.96, g_mul=1.01, b_mul=1.04, sat_boost=1.09)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.028, mid_pow=0.95)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.26, sat_hi=145, hue_pull=0.10)
        note = "大幅补饱和(0.70→~0.88×)、解救死黑(-5.8)、轻收偏暖(+18.3)"
    elif lid == "leica-m9-standard":
        # ΔK=-5.5 Δ(R-B)=+12.1 skin Δa=-8.0
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.99, g_mul=0.97, b_mul=1.02, sat_boost=1.05)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.028, mid_pow=0.96)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.12, sat_hi=135)
        note = "解救死黑(-5.5)、去轻微绿偏、微补饱和(0.85→~0.94×)"
    elif lid == "kodak-portra-400":
        # Sat=0.71x (very flat!)
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.98, g_mul=0.99, b_mul=1.01, sat_boost=1.09)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.015, mid_pow=0.94)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.26, sat_hi=140)
        note = "大幅补饱和(0.71→~0.90×)、微提中灰(-3.1)"
    elif lid == "kodak-gold-200":
        # ΔM=+9.3 Δ(R-B)=+18.3
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.96, g_mul=1.00, b_mul=1.03, sat_boost=1.04)
        n["gamma96"] = adjust_gamma(lk["gamma96"], mid_pow=1.20, lift_drop=0.02)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.10, sat_hi=135)
        note = "压回中灰偏亮(+9.3)、温和收敛过暖灰阶(+18.3)"
    elif lid == "kodak-2383":
        # ΔK=-7.3 Sat=0.84x
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=0.98, g_mul=1.00, b_mul=1.02, sat_boost=1.05)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.032, mid_pow=0.98)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.16, sat_hi=130)
        note = "解救死黑(-7.3)、微补饱和(0.84→~0.95×)"
    elif lid == "cinestill-800t":
        # Δ(R-B)=-21.4 (extreme cold) Sat=0.74x ΔK=-6.1
        n["matrix"] = adjust_matrix_rgb(lk["matrix"], r_mul=1.06, g_mul=1.00, b_mul=0.93, sat_boost=1.08)
        n["gamma96"] = adjust_gamma(lk["gamma96"], shadow_lift=0.028, mid_pow=0.96)
        n["coef"] = adjust_coef_sat(lk["coef"], sat_mul=1.24, sat_hi=135)
        note = "温和收敛极端冷蓝(-21.4)、补饱和(0.74→~0.92×)、解救死黑(-6.1)"
    else:
        note = "未改动"

    return n, note


def main() -> int:
    info = P.inspect_bundle(SRC.read_bytes())
    new_looks = []
    rows = []
    slot_out = 0
    for lk in info["looks"]:
        if lk["id"] == "fuji-acros":
            # Exclude already-perfect pure B&W from the test bundle so count=17 != 18
            continue
        slot_out += 1
        nlk, note = tune(lk)
        new_looks.append(nlk)
        rows.append(
            f"| {slot_out:02d} | `{lk['id']}` | {lk['name']} | `{row_sums(lk['matrix'])}` → `{row_sums(nlk['matrix'])}` | `{lk['gamma96'][0]}/{lk['gamma96'][48]}` → `{nlk['gamma96'][0]}/{nlk['gamma96'][48]}` | {note} |"
        )

    assert len(new_looks) == 17
    out_bytes = P.pack_bundle(new_looks)
    DST.write_bytes(out_bytes)
    ver = P.inspect_bundle(DST.read_bytes())
    sha = hashlib.sha256(out_bytes).hexdigest()[:12]

    md = [
        "# V5.2-r2 真机数据驱动调优包（17 槽，强制绕开 18 槽去重）",
        "",
        f"- **文件**：`packs/{DST.name}`（`{len(out_bytes)} B`，`count=17`，SHA-256 `{sha}`，CRC32 `{ver['file_crc32']:#010x}`）",
        "- **为什么是 17 槽？** 暂时移除了已经零偏色完全正常的 `11 富士 AC（黑白）`，使槽位数 `17 ≠ 18`，**100% 强制相机 `[导入]` 页重载本包**，彻底规避 `18 槽` 去重陷阱！定稿时再把 `富士 AC` 放回第 11 槽。",
        "- **调优依据**：`reports/round1_diagnosis.md` 的 ColorChecker 24 真机实测值。",
        "",
        "| 槽 | ID | 名称 | matrix 行和 (旧 → 新) | gamma g0/g48 (旧 → 新) | 针对性修正 |",
        "| --- | --- | --- | --- | --- | --- |",
        *rows,
        "",
        "## 复测提示",
        "1. 将 `V52-r2-17slot.bin` 拷到 SD 卡 `/ZVC/`，在相机 `[导入]` 页选中导入（会看到槽数变成 **17**，即确认加载成功！）；",
        "2. 保持与 round1 相同的色卡与拍摄设定，拍完 **17 张**（可再加 1 张原片关）放入 `d:\\A7C项目开发\\V5.2\\shots\\round2_v52r2\\`；",
        "3. 我们直接与 `round1_base` 逐色块量化对比，检验每一档的改善幅度，并据此收口定稿！",
        "",
    ]
    REPORT.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {DST} ({len(out_bytes)} B, count={ver['count']}, sha256={sha}, crc32={ver['file_crc32']:#010x})")
    print(f"Wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
