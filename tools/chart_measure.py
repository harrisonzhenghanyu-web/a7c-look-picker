#!/usr/bin/env python3
"""Measure a colour chart shot per look.

The ruler of the tuning loop: read the shots of one session (one look per
slot, plus a LOOK-off reference), pull the chart patches out of each frame
and turn them into numbers that can be compared:

  * dE76 and dE2000 of every patch against the LOOK-off reference
  * the neutral (grey) patches: per-channel gain and tint of the look
  * the colour patches: saturation ratio and hue shift

A systematic tint that is the same for every look that carries a 3D LUT is
the signature of a mis-read grid; a tint that differs per look is the look
doing its job.

    python tools/chart_measure.py --dir build/ab-shoot/round1
        --reference build/ab-shoot/round1/00-look-off.jpg
        --chart build/ab-shoot/chart.json --out build/ab-shoot/measure1

The chart file is either a regular grid

    {"cols": 4, "rows": 6, "x0": 120, "y0": 180, "x1": 1500, "y1": 900,
     "gap": 12, "neutral": [18, 19, 20]}

or explicit patches

    {"patches": [{"name": "dark1", "x": 120, "y": 180, "w": 330, "h": 100}]}

With --auto the grid is found in the picture itself (the patch borders show
up as peaks in the difference profile), and the ColorChecker reference values
are used to check that the patches were picked up in the right order.

--contact-sheet writes one PNG with every look's chart side by side: that is
the picture to look at when tuning by eye.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # noqa: BLE001
    print("this tool needs Pillow: run it with the emulator-lab venv python",
          file=sys.stderr)
    raise

WP = (0.95047, 1.00000, 1.08883)

# ColorChecker Classic 24, sRGB reference values (the printed chart).
COLORCHECKER = [
    ("dark skin", (115, 82, 68)), ("light skin", (194, 150, 130)),
    ("blue sky", (98, 122, 157)), ("foliage", (87, 108, 67)),
    ("blue flower", (133, 128, 177)), ("bluish green", (103, 189, 170)),
    ("orange", (214, 126, 44)), ("purplish blue", (80, 91, 166)),
    ("moderate red", (193, 90, 99)), ("purple", (94, 60, 108)),
    ("yellow green", (157, 188, 64)), ("orange yellow", (224, 163, 46)),
    ("blue", (56, 61, 150)), ("green", (70, 148, 73)),
    ("red", (175, 54, 60)), ("yellow", (231, 199, 31)),
    ("magenta", (187, 86, 149)), ("cyan", (8, 133, 161)),
    ("white", (243, 243, 242)), ("neutral 8", (200, 200, 200)),
    ("neutral 6", (160, 160, 160)), ("neutral 4", (122, 122, 121)),
    ("neutral 3", (85, 85, 85)), ("black", (52, 52, 52)),
]
NEUTRAL_REF = [18, 19, 20, 21, 22, 23]


def srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb_to_xyz(r, g, b):
    r, g, b = srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b)
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    return x, y, z


def xyz_to_lab(x, y, z):
    def f(t):
        if t > 216.0 / 24389.0:
            return t ** (1.0 / 3.0)
        return (841.0 / 108.0) * t + 4.0 / 29.0
    fx, fy, fz = f(x / WP[0]), f(y / WP[1]), f(z / WP[2])
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def de76(lab1, lab2):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab1, lab2)))


def de2000(lab1, lab2):
    """CIEDE2000 colour difference."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    kL = kC = kH = 1.0
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cbar = (C1 + C2) / 2.0
    G = 0.5 * (1 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25.0 ** 7))) if Cbar > 0 else 0.5
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360.0 if (a1p or b1) else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360.0 if (a2p or b2) else 0.0
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) / 2.0)
    Lbar = (L1 + L2) / 2.0
    Cbarp = (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbarp = (h1p + h2p) / 2.0
    elif h1p + h2p < 360:
        hbarp = (h1p + h2p + 360) / 2.0
    else:
        hbarp = (h1p + h2p - 360) / 2.0
    T = (1 - 0.17 * math.cos(math.radians(hbarp - 30))
         + 0.24 * math.cos(math.radians(2 * hbarp))
         + 0.32 * math.cos(math.radians(3 * hbarp + 6))
         - 0.20 * math.cos(math.radians(4 * hbarp - 63)))
    dTheta = 30 * math.exp(-((hbarp - 275) / 25.0) ** 2)
    RC = 2 * math.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25.0 ** 7)) if Cbarp > 0 else 0.0
    SL = 1 + (0.015 * (Lbar - 50) ** 2) / math.sqrt(20 + (Lbar - 50) ** 2)
    SC = 1 + 0.045 * Cbarp
    SH = 1 + 0.015 * Cbarp * T
    RT = -math.sin(math.radians(2 * dTheta)) * RC
    return math.sqrt((dLp / (kL * SL)) ** 2 + (dCp / (kC * SC)) ** 2
                     + (dHp / (kH * SH)) ** 2
                     + RT * (dCp / (kC * SC)) * (dHp / (kH * SH)))


# ------------------------------------------------------------- geometry ---

def _profile(img, axis):
    """Sum of absolute differences between neighbouring lines."""
    small = img.convert("L")
    w, h = small.size
    if w > 2000:
        small = small.resize((2000, max(1, int(h * 2000 / w))))
    w, h = small.size
    px = small.load()
    if axis == "x":
        prof = []
        for x in range(1, w):
            s = 0
            for y in range(0, h, 2):
                s += abs(px[x, y] - px[x - 1, y])
            prof.append(s)
        return prof, w, h
    prof = []
    for y in range(1, h):
        s = 0
        for x in range(0, w, 2):
            s += abs(px[x, y] - px[x, y - 1])
        prof.append(s)
    return prof, w, h


def _peaks(prof, k):
    """The k strongest, well separated peaks of a profile."""
    n = len(prof)
    if n == 0:
        return []
    mean = sum(prof) / n
    order = sorted(range(n), key=lambda i: prof[i], reverse=True)
    chosen = []
    for i in order:
        if prof[i] <= mean:
            break
        if all(abs(i - j) > n / 40.0 for j in chosen):
            chosen.append(i)
        if len(chosen) == k:
            break
    return sorted(chosen)


def detect_grid(img, cols=6, rows=4):
    """Find the patch grid in the picture (patch borders are edges).

    Both the outer border of the chart and the gaps between the patches
    are edges, so ask for one more boundary than there are gaps and let
    the caller work out which ones to use.
    """
    px_profile, w, h = _profile(img, "x")
    py_profile, _, _ = _profile(img, "y")
    # the profile index i corresponds to the boundary between i-1 and i
    xs = [p + 1 for p in _peaks(px_profile, cols + 1)]
    ys = [p + 1 for p in _peaks(py_profile, rows + 1)]
    return {"cols": cols, "rows": rows,
            "x0": 0, "y0": 0, "x1": img.size[0], "y1": img.size[1],
            "detected_x": xs, "detected_y": ys,
            "profile_w": w, "profile_h": h}


def build_patches(spec, inset=0.06, size=None):
    """Patch rectangles; inset skips the white gap between the patches.

    Coordinates are fractions of the picture when they are all <= 1.0, so
    one chart file works for every frame size.
    """
    if "patches" in spec:
        return spec["patches"], spec.get("neutral", [])
    cols, rows = spec["cols"], spec["rows"]
    x0, y0, x1, y1 = spec["x0"], spec["y0"], spec["x1"], spec["y1"]
    if size and x1 <= 1.0 and y1 <= 1.0:
        w, h = size
        x0, y0, x1, y1 = x0 * w, y0 * h, x1 * w, y1 * h
    # the detected edges win over the declared box: they are the real
    # patch borders, and they also work when the chart does not fill the
    # frame (a long lens rarely fills it)
    inset = spec.get("inset", inset)
    dx, dy = spec.get("detected_x"), spec.get("detected_y")
    if dx and len(dx) == cols + 1 and dy and len(dy) == rows + 1:
        x0, x1 = dx[0], dx[-1]
        y0, y1 = dy[0], dy[-1]
        xs = dx
        ys = dy
    else:
        xs = None
        ys = None
    gap = spec.get("gap", 0)
    pw = (x1 - x0 - gap * (cols - 1)) / cols
    ph = (y1 - y0 - gap * (rows - 1)) / rows
    out = []
    for r in range(rows):
        for c in range(cols):
            if xs:
                px_ = xs[c]
                pw = xs[c + 1] - xs[c]
            else:
                px_ = x0 + c * (pw + gap)
            if ys:
                py_ = ys[r]
                ph = ys[r + 1] - ys[r]
            else:
                py_ = y0 + r * (ph + gap)
            ix, iy = pw * inset, ph * inset
            out.append({"name": "%02d-%s" % (r * cols + c + 1,
                                             COLORCHECKER[r * cols + c][0]
                                             if len(COLORCHECKER) == cols * rows
                                             else "p%02d" % (r * cols + c + 1)),
                        "x": int(round(px_ + ix)), "y": int(round(py_ + iy)),
                        "w": int(round(pw - 2 * ix)), "h": int(round(ph - 2 * iy))})
    return out, spec.get("neutral", [])


def patch_stats(img, rect):
    """Mean sRGB of the patch."""
    x, y, w, h = rect["x"], rect["y"], rect["w"], rect["h"]
    crop = img.crop((x, y, x + w, y + h))
    px = list(crop.getdata())
    if not px:
        return (0.0, 0.0, 0.0)
    n = len(px)
    return (sum(p[0] for p in px) / n, sum(p[1] for p in px) / n,
            sum(p[2] for p in px) / n)


def hue_of(lab):
    return math.degrees(math.atan2(lab[2], lab[1])) % 360.0


def check_identity(measured, patches):
    """Sanity check: are the patches the right ones, in the right order?

    The grey patches must come out in descending luminance, and every patch
    must keep the hue of its ColorChecker reference.  A grid that was picked
    up off by a cell breaks both.
    """
    problems = []
    greys = [(i, measured[i]) for i in NEUTRAL_REF if i < len(measured)]
    lums = [sum(rgb) / 3.0 for _, rgb in greys]
    for (i1, _), (i2, _) in zip(greys, greys[1:]):
        if sum(measured[i2]) / 3.0 >= sum(measured[i1]) / 3.0:
            problems.append("patch %d is not darker than patch %d"
                            % (i2 + 1, i1 + 1))
    hue_bad = 0
    for i, (name, ref) in enumerate(COLORCHECKER):
        if i >= len(measured):
            break
        r, g, b = measured[i]
        ref_lab = xyz_to_lab(*rgb_to_xyz(*ref))
        if math.hypot(ref_lab[1], ref_lab[2]) < 3.0:
            # a neutral patch has no hue of its own, its angle is noise
            continue
        got_lab = xyz_to_lab(*rgb_to_xyz(r, g, b))
        d = (hue_of(got_lab) - hue_of(ref_lab) + 180) % 360 - 180
        if abs(d) > 25:
            hue_bad += 1
    if hue_bad > 3:
        problems.append("%d patches are off by more than 25 degrees of hue - "
                        "the grid is probably not where it should be" % hue_bad)
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, help="folder with the session shots")
    ap.add_argument("--reference", required=True, help="LOOK-off shot (baseline)")
    ap.add_argument("--chart", help="chart geometry json")
    ap.add_argument("--auto", action="store_true",
                    help="find the 4x6 grid in the picture itself")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--ext", default=".jpg")
    ap.add_argument("--contact-sheet", action="store_true",
                    help="also write one PNG with every look's chart")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    ref_img = Image.open(args.reference).convert("RGB")
    if args.auto:
        spec = detect_grid(ref_img)
        print("auto grid: %d cols x %d rows, detected column edges %s, row edges %s"
              % (spec["cols"], spec["rows"], spec["detected_x"], spec["detected_y"]))
    else:
        if not args.chart:
            ap.error("give --chart or --auto")
        spec = json.loads(Path(args.chart).read_text(encoding="utf-8"))
    patches, neutral = build_patches(spec, size=ref_img.size)
    neutral = set(neutral) or set(NEUTRAL_REF)

    ref = []
    for p in patches:
        r, g, b = patch_stats(ref_img, p)
        ref.append({"rgb": (r, g, b), "lab": xyz_to_lab(*rgb_to_xyz(r, g, b))})
    problems = check_identity([r["rgb"] for r in ref], patches)
    if problems:
        print("PATCH IDENTITY WARNINGS:")
        for p in problems:
            print("  -", p)
    else:
        print("patch identity: OK (grey order and hues fit a ColorChecker 24)")

    shots = sorted(Path(args.dir).glob("*" + args.ext))
    rows = []
    per_look = []
    crops = []
    for path in shots:
        stem = path.stem
        digits = ""
        for ch in stem:
            if ch.isdigit():
                digits += ch
            else:
                break
        slot = digits
        label = stem[len(digits):].lstrip("_- ")
        img = Image.open(path).convert("RGB")
        de76s, de00s = [], []
        gains, sats, hues = [], [], []
        for i, p in enumerate(patches):
            r, g, b = patch_stats(img, p)
            lab = xyz_to_lab(*rgb_to_xyz(r, g, b))
            d76 = de76(lab, ref[i]["lab"])
            d00 = de2000(lab, ref[i]["lab"])
            de76s.append(d76)
            de00s.append(d00)
            if i in neutral:
                for k in range(3):
                    base = ref[i]["rgb"][k]
                    gains.append((r, g, b)[k] / base if base > 1 else 1.0)
            else:
                c1 = math.hypot(lab[1], lab[2])
                c0 = math.hypot(ref[i]["lab"][1], ref[i]["lab"][2])
                if c0 > 3:
                    sats.append(c1 / c0)
                    h1, h0 = hue_of(lab), hue_of(ref[i]["lab"])
                    hues.append((h1 - h0 + 180) % 360 - 180)
            rows.append({"slot": slot, "label": label, "patch": p["name"],
                         "r": round(r, 1), "g": round(g, 1), "b": round(b, 1),
                         "L": round(lab[0], 2), "a": round(lab[1], 2),
                         "bb": round(lab[2], 2),
                         "de76": round(d76, 2), "de2000": round(d00, 2)})
        summary = {"slot": slot, "label": label, "file": path.name,
                   "de76_mean": sum(de76s) / len(de76s), "de76_max": max(de76s),
                   "de00_mean": sum(de00s) / len(de00s),
                   "de00_p95": sorted(de00s)[int(len(de00s) * 0.95) - 1]}
        if gains:
            summary["neutral_R"] = sum(gains[0::3]) / len(gains[0::3])
            summary["neutral_G"] = sum(gains[1::3]) / len(gains[1::3])
            summary["neutral_B"] = sum(gains[2::3]) / len(gains[2::3])
        if sats:
            summary["sat_ratio"] = sum(sats) / len(sats)
            summary["hue_shift_deg"] = sum(hues) / len(hues)
        per_look.append(summary)
        crops.append((slot, label, img.crop((patches[0]["x"] - 20, patches[0]["y"] - 20,
                                             patches[-1]["x"] + patches[-1]["w"] + 20,
                                             patches[-1]["y"] + patches[-1]["h"] + 20))))

    if rows:
        with (out / "patches.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    nan = float("nan")
    lines = ["# 色版测量", "",
             "reference: %s   patches: %d" % (Path(args.reference).name, len(patches)),
             "",
             "| 槽 | 档 | dE00 均值 | dE00 P95 | dE76 均值 | 中性 R | 中性 G | "
             "中性 B | 饱和比 | 色相偏移 |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for s in per_look:
        lines.append(
            "| %s | %s | %.2f | %.2f | %.2f | %.4f | %.4f | %.4f | %.3f | %+.1f |" % (
                s["slot"], s["label"], s["de00_mean"], s["de00_p95"], s["de76_mean"],
                s.get("neutral_R", nan), s.get("neutral_G", nan), s.get("neutral_B", nan),
                s.get("sat_ratio", nan), s.get("hue_shift_deg", nan)))
    (out / "measurements.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print()
    print("\n".join(lines))

    if args.contact_sheet and crops:
        cols = 4
        tw = 480
        th = int(tw * crops[0][2].size[1] / crops[0][2].size[0])
        rows_n = (len(crops) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows_n * th), (18, 18, 18))
        for i, (slot, label, crop) in enumerate(crops):
            c = crop.resize((tw, th))
            sheet.paste(c, ((i % cols) * tw, (i // cols) * th))
        sheet.save(out / "contact-sheet.png")
        print()
        print("wrote", out / "contact-sheet.png")

    print()
    print("wrote", out / "measurements.md", "and", out / "patches.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
