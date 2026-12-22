# -*- coding: utf-8 -*-
"""Build 内置优化V5.bin (V5.2.1 final, 18 slots).

Applies the 4 cross-lighting consensus micro-tweaks found from indoor + 3200K + 5500K
ColorChecker 24 measurements on top of V5.2-r3:
  - 05 zv1m2-pt     : g_mul 0.958 -> 0.978  (fixes consistent magenta tint across all 3 lights)
  - 07 fuji-cc      : g_mul 0.950 -> 0.960  (fixes mild magenta tint across all 3 lights)
  - 09 fuji-reala   : g_mul 0.972 -> 0.992  (fixes consistent magenta tint across all 3 lights)
  - 13 ricoh-gr-neg : g_mul 1.010 -> 0.990  (fixes consistent green tint across all 3 lights)

All other 14 looks remain bit-identical to V5.2-r3.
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

spec_r3 = importlib.util.spec_from_file_location("r3", str(ROOT / "tools" / "build_v52_r3.py"))
R3 = importlib.util.module_from_spec(spec_r3)
spec_r3.loader.exec_module(R3)

SRC = ROOT / "baseline" / "我们的混合-18款.bin"
DST = ROOT / "packs" / "内置优化V5.bin"
MERGED_ZVC = ROOT / "merged_v1.0.1_V5.2" / "v0.3-sd-boot" / "sd_card_files" / "ZVC"


def tune_final(lk: dict) -> tuple[dict, str]:
    lid = lk["id"]
    n, note = R3.tune_r3(lk)
    n["revision"] = 5

    if lid == "zv1m2-pt":
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=1.00, g_mul=0.978, b_mul=1.00, sat_boost=0.94)
        note = "三光共性微调：g_mul 0.958→0.978（修正全光源轻微偏品）"
    elif lid == "fuji-cc":
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=1.02, g_mul=0.960, b_mul=1.01, sat_boost=1.07)
        note = "三光共性微调：g_mul 0.950→0.960（修正全光源轻偏品）"
    elif lid == "fuji-reala":
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.972, g_mul=0.992, b_mul=1.012)
        note = "三光共性微调：g_mul 0.972→0.992（修正全光源偏品）"
    elif lid == "ricoh-gr-neg":
        n["matrix"] = R2.adjust_matrix_rgb(lk["matrix"], r_mul=0.96, g_mul=0.990, b_mul=1.04, sat_boost=1.09)
        note = "三光共性微调：g_mul 1.010→0.990（修正全光源偏绿）"
    else:
        note = "锁定 V5.2-r3 验收值"
    return n, note


def main() -> int:
    info = P.inspect_bundle(SRC.read_bytes())
    looks = []
    for i, lk in enumerate(info["looks"], 1):
        nlk, note = tune_final(lk)
        looks.append(nlk)
        print(f"  {i:02d} {lk['id']:<18s} {lk['name']:<14s} | {note}")

    blob = P.pack_bundle(looks)
    DST.write_bytes(blob)
    ver = P.inspect_bundle(DST.read_bytes())
    sha = hashlib.sha256(blob).hexdigest()[:12]
    print(f"\nWrote {DST} ({len(blob)} B, count={ver['count']}, sha256={sha}, crc32={ver['file_crc32']:#010x})")

    # Sync into merged v1.0.1 package (replace old V5.2 file name cleanly)
    if MERGED_ZVC.is_dir():
        old = MERGED_ZVC / "我们的混合-18款-V5.2.bin"
        if old.exists():
            old.unlink()
        dst_m = MERGED_ZVC / "内置优化V5.bin"
        dst_m.write_bytes(blob)
        # Refresh MANIFEST.sha256
        merged = MERGED_ZVC.parent.parent
        files = (
            sorted((merged / "payloads" / "boot_shell").iterdir())
            + sorted((merged / "sd_card_files" / "mods").iterdir())
            + sorted((merged / "sd_card_files" / "ZVC").glob("*.bin"))
        )
        lines = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(merged).as_posix()}" for f in files if f.is_file()]
        (merged / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"Synced to {dst_m} and refreshed MANIFEST.sha256 ({len(lines)} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
