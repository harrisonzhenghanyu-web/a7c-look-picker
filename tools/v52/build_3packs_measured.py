# -*- coding: utf-8 -*-
"""Data-driven rebuild of 星星推荐-8款-V5.2.bin, GLOAM-V5.2.bin, 日夜胶卷-V5.2.bin
directly from the real 5500K ColorChecker 24 measurements in reports/three_packs_base.json."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

spec_r2 = importlib.util.spec_from_file_location("r2", str(ROOT / "tools" / "build_v52_r2.py"))
R2 = importlib.util.module_from_spec(spec_r2)
spec_r2.loader.exec_module(R2)

MEAS = json.loads((ROOT / "reports" / "three_packs_base.json").read_text(encoding="utf-8"))
INPUTS = ROOT / "inputs"
PACKS = ROOT / "packs"
REPORT = ROOT / "reports" / "three_packs_v52_changelog.md"


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def tune_from_measurement(lk: dict, m: dict) -> tuple[dict, str]:
    bw = m["bw"]
    dm = m["dm"]
    dk = m["dk"]
    dw = m["dw"]
    sat = m["sat"]

    new = {
        "schema": lk["schema"],
        "id": lk["id"],
        "name": lk["name"],
        "revision": 3,
        "matrix": list(lk["matrix"]),
        "coef": list(lk["coef"]),
        "gamma96": list(lk["gamma96"]),
        "grid_enabled": bool(lk["grid_enabled"]),
        "grid405": list(lk["grid405"]),
    }

    notes = []

    if bw:
        new["coef"] = [0, 0, 0, 0, 0, 0, 0, 0]
        new["grid_enabled"] = False
        new["grid405"] = [0] * 405
        # Fix black crush on GRD HI-BW (dK=-14.5) and midtone brightness slightly
        shadow_lift = clamp((-dk - 2.0) * 0.0055, 0.0, 0.075) if dk < -4 else 0.0
        mid_pow = clamp(1.0 + (dm - 2.0) * 0.024, 0.85, 1.35) if abs(dm) > 3 else 1.0
        new["gamma96"] = R2.adjust_gamma(lk["gamma96"], shadow_lift=shadow_lift, mid_pow=mid_pow)
        notes.append("纯黑白去彩斑(coef/grid归零)")
        if shadow_lift > 0:
            notes.append(f"拉起死黑(dK={dk:+.1f})")
        if abs(mid_pow - 1.0) > 0.01:
            notes.append(f"中灰回正(dM={dm:+.1f})")
        return new, "、".join(notes)

    # 1. Gamma correction directly from measured dK, dM, dW
    lift_drop = clamp((dk - 0.5) * 0.0075, 0.0, 0.11) if dk > 2.5 else 0.0
    shadow_lift = clamp((-dk - 2.0) * 0.0045, 0.0, 0.055) if dk < -4.0 else 0.0
    mid_pow = 1.0
    if dm > 3.0:
        mid_pow = clamp(1.0 + (dm - 1.8) * 0.028, 1.0, 1.48)
    elif dm < -3.0:
        mid_pow = clamp(1.0 + (dm + 1.5) * 0.032, 0.70, 1.0)

    g = R2.adjust_gamma(lk["gamma96"], shadow_lift=shadow_lift, mid_pow=mid_pow, lift_drop=lift_drop)
    if dw < -3.0:
        # Stretch white point smoothly upward for dull highlights (e.g. V250D dW=-9.3)
        g0 = g[0]
        g95 = g[95]
        boost = clamp((-dw - 1.0) * 0.014, 0.0, 0.14)
        tgt95 = min(1022.0, g95 + (1022.0 - g95) * min(0.9, boost * 7.0))
        if tgt95 > g95:
            span = max(1.0, float(g95 - g0))
            out_g = []
            prev = 0
            for v in g:
                u = clamp((v - g0) / span, 0.0, 1.0)
                iv = int(round(clamp(g0 + u * (tgt95 - g0), prev, 1023.0)))
                out_g.append(iv)
                prev = iv
            g = out_g
            notes.append(f"提亮高光(dW={dw:+.1f})")
    new["gamma96"] = g
    if lift_drop > 0:
        notes.append(f"去雾压黑(dK={dk:+.1f})")
    if shadow_lift > 0:
        notes.append(f"解救死黑(dK={dk:+.1f})")
    if abs(mid_pow - 1.0) > 0.02:
        notes.append(f"中灰回正(dM={dm:+.1f})")

    # 2. Saturation compensation via both coef[4:8] and row-sum-preserving matrix sat_boost
    sat_boost = 1.0
    coef_sat = 128
    if sat < 0.86:
        # Compensate gently toward ~0.92x (don't over-boost intentional subtle film looks)
        ratio = clamp(0.92 / max(0.35, sat), 1.0, 1.75)
        coef_sat = int(clamp(round(128.0 * (ratio ** 0.72)), 128, 208))
        sat_boost = clamp(1.0 + (ratio - 1.0) * 0.24, 1.0, 1.16)
        notes.append(f"补饱和({sat:.2f}×→~0.92×)")
    elif sat > 1.08:
        ratio = clamp(0.98 / sat, 0.65, 1.0)
        coef_sat = int(clamp(round(128.0 * ratio), 82, 128))
        sat_boost = clamp(1.0 - (1.0 - ratio) * 0.25, 0.90, 1.0)
        notes.append(f"收过饱和({sat:.2f}×→~0.98×)")

    new["coef"] = [-32, -32, -32, -32, coef_sat, coef_sat, coef_sat, coef_sat]
    if abs(sat_boost - 1.0) > 0.005:
        new["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], sat_boost=sat_boost)

    if not notes:
        notes.append("对齐中性coef(原基线均衡)")
    return new, "、".join(notes)


def main() -> int:
    configs = [
        ("star",  "星星推荐-8款.bin", "星星推荐-8款-V5.2.bin"),
        ("gloam", "GLOAM.bin",      "GLOAM-V5.2.bin"),
        ("riye",  "日夜胶卷.bin",    "日夜胶卷-V5.2.bin"),
    ]
    md = ["# 三大滤镜包（星星推荐 / GLOAM / 日夜胶卷）V5.2 实测驱动优化单", ""]
    for key, in_name, out_name in configs:
        info = P.inspect_bundle((INPUTS / in_name).read_bytes())
        m_list = MEAS[key]["looks"]
        new_looks = []
        md += [f"## {out_name}（{info['count']} 槽，基于 5500K 实拍色卡数据）", "", "| 槽 | 滤镜 | 原实测 dW/dM/dK | 原饱和 | 优化动作 |", "| --- | --- | --- | ---: | --- |"]
        for i, lk in enumerate(info["looks"]):
            m = m_list[i]
            nlk, note = tune_from_measurement(lk, m)
            new_looks.append(nlk)
            md.append(f"| {i+1:02d} | {lk['name']} | `{m['dw']:+.1f}/{m['dm']:+.1f}/{m['dk']:+.1f}` | `{m['sat']:.2f}×` | {note} |")

        blob = P.pack_bundle(new_looks)
        dst = PACKS / out_name
        dst.write_bytes(blob)
        ver = P.inspect_bundle(dst.read_bytes())
        sha = hashlib.sha256(blob).hexdigest()[:12]
        print(f"Wrote {dst} ({len(blob)} B, count={ver['count']}, sha256={sha}, crc32={ver['file_crc32']:#010x})")
        md += ["", f"- 严格校验 PASS：`{len(blob)} B`，SHA-256 `{sha}`，CRC32 `{ver['file_crc32']:#010x}`", ""]

    REPORT.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
