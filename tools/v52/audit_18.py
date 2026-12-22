# -*- coding: utf-8 -*-
"""Audit the preset 18-look bundles in V5.2/baseline/."""
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pack", str(ROOT / "tools" / "a7c_pack_lut_bundle.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def summarize(path: Path):
    raw = path.read_bytes()
    info = P.inspect_bundle(raw)
    sha = hashlib.sha256(raw).hexdigest()[:12]
    print(f"=== {path.name} ({len(raw)}B, sha={sha}, count={info['count']}) ===")
    print(f"{'#':>2s} {'id':<20s} {'name':<14s} {'rowSums':<17s} {'coef':<32s} {'g0/48/95':<14s} {'grid':<7s}")
    for i, lk in enumerate(info["looks"], 1):
        m = lk["matrix"]
        rs = [m[0] + m[1] + m[2], m[3] + m[4] + m[5], m[6] + m[7] + m[8]]
        nz = sum(1 for w in lk["grid405"] if w != 0)
        g = lk["gamma96"]
        gstr = f"{g[0]:3d}/{g[48]:3d}/{g[95]:4d}"
        cstr = str(lk["coef"])
        print(f"{i:02d} {lk['id']:<20s} {lk['name']:<14s} {str(rs):<17s} {cstr:<32s} {gstr:<14s} {int(lk['grid_enabled'])}:{nz}")
    print()


def main():
    for name in ("default-18.bin", "r6-final.bin", "我们的混合-18款.bin"):
        p = ROOT / "baseline" / name
        if p.exists():
            summarize(p)


if __name__ == "__main__":
    main()
