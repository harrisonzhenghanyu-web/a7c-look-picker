#!/usr/bin/env python3
"""Render the V3 overlay mock-up on a captured frame.

Geometry comes from src/look_menu.h, palette from src/look_ui.c, look names
from the real package (packages/default-18.bin), so the picture cannot drift
away from the code.

This is a mock-up, not a screen capture: it approximates the camera's alpha
blending and font metrics. Text size and spacing on the body are still to be
checked on the camera itself.

Usage:
    python tools/render_ui_mock.py [background.png] [-o outdir]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_defines(path: Path) -> dict:
    """Read object-like #defines and evaluate integer expressions.

    Some macros are derived from others, e.g.
        #define INNER_X0 (RAIL_X0 + RAIL_PAD)
    so the values are resolved by a fixpoint loop instead of a plain regex.
    """
    raw = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.split("/*")[0].split("//")[0]
        m = re.match(r"\s*#define\s+(\w+)\s+(.+?)\s*$", line)
        if not m:
            continue
        name, expr = m.group(1), m.group(2)
        if not re.fullmatch(r"[\s0-9a-zA-Z_+\-*/()]+", expr):
            continue
        raw[name] = expr
    env: dict = {}
    pending = dict(raw)
    for _ in range(32):
        if not pending:
            break
        progressed = False
        for name in list(pending):
            try:
                env[name] = int(eval(pending[name], {"__builtins__": {}}, env))
            except Exception:
                continue
            del pending[name]
            progressed = True
        if not progressed:
            break
    if pending:
        raise SystemExit(f"unresolved macros: {sorted(pending)}")
    return env


def read_palette(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    out = {}
    for m in re.finditer(r"C_(\w+)\[4\]\s*=\s*\{([^}]*)\}", text):
        vals = [int(v) for v in re.findall(r"\d+", m.group(2))]
        if len(vals) == 4:
            out[m.group(1)] = tuple(vals)
    return out


def read_looks(package: Path) -> list:
    """ZVLOOK01 v1: 20 B header, records of id[32] + name[64]."""
    data = package.read_bytes()
    if data[:8] != b"ZVLOOK01":
        raise SystemExit(f"{package} is not a ZVLOOK01 package")
    count = int.from_bytes(data[12:16], "little")
    stride = int.from_bytes(data[16:20], "little")
    looks = []
    for i in range(count):
        rec = data[20 + i * stride: 20 + (i + 1) * stride]
        ident = rec[0:32].split(b"\0", 1)[0].decode("utf-8", "replace")
        name = rec[32:96].split(b"\0", 1)[0].decode("utf-8", "replace")
        looks.append((ident, name))
    return looks


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    outdir = ROOT / "build" / "ui-mock"
    for i, a in enumerate(sys.argv):
        if a == "-o" and i + 1 < len(sys.argv):
            outdir = Path(sys.argv[i + 1])
    bg_path = Path(args[0]) if args else None
    if bg_path is None:
        for cand in (ROOT / "build" / "lcd.png", ROOT / "build" / "liveview.png"):
            if cand.is_file():
                bg_path = cand
                break
    if bg_path is None or not bg_path.is_file():
        raise SystemExit("need a background frame: python tools/render_ui_mock.py <frame.png>")

    from PIL import Image, ImageDraw, ImageFont

    d = read_defines(ROOT / "src" / "look_menu.h")
    pal = read_palette(ROOT / "src" / "look_ui.c")
    looks = read_looks(ROOT / "packages" / "default-18.bin")
    outdir.mkdir(parents=True, exist_ok=True)

    font_path = None
    for cand in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc",
                 "C:/Windows/Fonts/segoeui.ttf"):
        if Path(cand).is_file():
            font_path = cand
            break
    if font_path is None:
        raise SystemExit("no CJK font found")
    F = lambda size: ImageFont.truetype(font_path, size)
    f_title, f_body, f_small = F(21), F(20), F(16)

    def blend(base, box, rgba):
        """Alpha-blend a solid colour into a box, keeping the translucency."""
        r, g, b, a = rgba
        if a <= 0:
            return
        x0, y0, x1, y1 = box
        region = base.crop((x0, y0, x1, y1)).convert("RGBA")
        ov = Image.new("RGBA", region.size, (r, g, b, a))
        # alpha_composite() keeps the region's own alpha, paste() puts it back
        # at the right place (Image.alpha_composite(dest, src) would need the
        # same size and would otherwise land in the top-left corner).
        base.paste(Image.alpha_composite(region, ov), (x0, y0))

    def text(base, xy, txt, font, rgba):
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).text(xy, txt, font=font, fill=rgba)
        base.alpha_composite(layer)

    WHITE = (255, 255, 255, 255)
    DIM = (255, 255, 255, 190)

    def render(page=0, sel=1, strength=10, look_on=True, name="mock", annotate=False):
        img = Image.open(bg_path).convert("RGB")
        if img.size != (640, 480):
            img = img.resize((640, 480))
        img = img.convert("RGBA")

        RAIL_X0, RAIL_X1 = d["RAIL_X0"], d["RAIL_X1"]
        INNER_X0, INNER_X1 = d["INNER_X0"], d["INNER_X1"]
        rows = d["LOOK_ROWS"]
        top = page * rows
        accent = pal["ACCENT"][:3] + (255,)

        # rail (translucent dark glass) + 1 px left edge
        blend(img, (RAIL_X0, 0, RAIL_X1, 480), pal["RAIL"])
        blend(img, (RAIL_X0, 0, RAIL_X0 + 1, 480), pal["RAIL_EDGE"])
        for dy in ("DIV1_Y", "DIV2_Y", "DIV3_Y"):
            blend(img, (INNER_X0, d[dy], INNER_X1, d[dy] + 1), pal["DIV"])

        # header + close
        text(img, (INNER_X0, d["TITLE_Y0"] + 1), "LOOK 滤镜", f_title, WHITE)
        blend(img, (d["CLOSE_X0"], d["CLOSE_Y0"], d["CLOSE_X1"], d["CLOSE_Y1"]), pal["BTN"])
        text(img, (d["CLOSE_X0"] + 10, d["CLOSE_Y0"] + 2), "收起", f_body, WHITE)

        # current selection line
        if look_on and sel > 0:
            cur = f"{sel:02d} · {looks[sel - 1][1]}"
        else:
            cur = "LOOK 已关闭"
        text(img, (INNER_X0, d["CUR_Y0"] + 2), cur, f_title, accent if look_on and sel > 0 else WHITE)

        # list: selection background + orange accent bar follow the pick
        sel_row = -1
        if sel > 0 and top <= sel - 1 < top + rows:
            sel_row = sel - 1 - top
        for row in range(rows):
            index = top + row
            y = d["LIST_Y0"] + row * d["ROW_STEP"]
            if index >= len(looks):
                continue
            if row == sel_row:
                blend(img, (d["ROW_X0"], y, d["ROW_X1"], y + d["ROW_H"]), pal["ROW_SEL"])
                blend(img, (d["ROW_X0"], y, d["ROW_X0"] + d["ACCENT_W"], y + d["ROW_H"]),
                      pal["ACCENT"])
            text(img, (d["ROW_TEXT_X"], y + 4), looks[index][1], f_body, WHITE)

        # paging
        blend(img, (RAIL_X0, d["PREV_Y0"], RAIL_X1, d["PREV_Y1"]), pal["BTN"])
        text(img, (INNER_X0, d["PREV_Y0"] + 2), "上一页", f_body, WHITE)
        blend(img, (RAIL_X0, d["NEXT_Y0"], RAIL_X1, d["NEXT_Y1"]), pal["BTN"])
        text(img, (INNER_X0, d["NEXT_Y0"] + 2), "下一页", f_body, WHITE)

        # strength: label, value, minus/plus, 10 segments
        text(img, (INNER_X0, d["STR_LBL_Y0"]), "强度", f_body, WHITE)
        text(img, (INNER_X1 - 56, d["STR_LBL_Y0"]), f"{strength * 10}%", f_body, accent)
        blend(img, (400, d["TRACK_Y0"] + 2, 432, d["TRACK_Y0"] + 24), pal["BTN"])
        text(img, (410, d["TRACK_Y0"] + 1), "-", f_body, WHITE)
        blend(img, (588, d["TRACK_Y0"] + 2, 620, d["TRACK_Y0"] + 24), pal["BTN"])
        text(img, (598, d["TRACK_Y0"] + 1), "+", f_body, WHITE)
        seg_w = (d["TRACK_X1"] - d["TRACK_X0"]) // d["TRACK_SEGS"]
        for i in range(d["TRACK_SEGS"]):
            x = d["TRACK_X0"] + i * seg_w
            col = pal["SEG"] if (i + 1) <= strength else pal["SEG_OFF"]
            blend(img, (x, d["TRACK_Y0"] + 8, x + seg_w - 2, d["TRACK_Y0"] + 8 + d["SEG_H"]), col)

        # the single LOOK switch
        blend(img, (RAIL_X0, d["TOGGLE_Y0"], RAIL_X1, d["TOGGLE_Y1"]),
              pal["TOGGLE_ON"] if look_on else pal["TOGGLE_OFF"])
        text(img, (INNER_X0, d["TOGGLE_Y0"] + 4), "LOOK 开" if look_on else "LOOK 关",
             f_title, accent if look_on else WHITE)
        text(img, (INNER_X0, d["HINT_Y0"]), "长按 MENU 收起", f_small, DIM)

        if annotate:
            draw = ImageDraw.Draw(img)
            cyan = (0, 226, 232, 255)

            def box(x0, y0, x1, y1, label):
                draw.rectangle([x0, y0, x1, y1], outline=cyan, width=1)
                draw.text((x0 + 2, max(0, y0 - 15)), label, font=f_small, fill=cyan)

            box(0, 0, RAIL_X0 - 2, 479, "取景区 62%")
            box(RAIL_X0, 0, RAIL_X1 - 1, 479, "浮层 38%")
            box(INNER_X0, d["TITLE_Y0"], d["CLOSE_X0"] - 6, d["TITLE_Y1"], "标题")
            box(d["CLOSE_X0"], d["CLOSE_Y0"], d["CLOSE_X1"], d["CLOSE_Y1"], "收起")
            box(INNER_X0, d["CUR_Y0"], INNER_X1, d["CUR_Y1"], "当前项")
            box(d["ROW_X0"], d["LIST_Y0"], d["ROW_X1"],
                d["LIST_Y0"] + (rows - 1) * d["ROW_STEP"] + d["ROW_H"], "列表 6 行")
            box(RAIL_X0, d["PREV_Y0"], RAIL_X1, d["PREV_Y1"], "上一页")
            box(RAIL_X0, d["NEXT_Y0"], RAIL_X1, d["NEXT_Y1"], "下一页")
            box(INNER_X0, d["STR_LBL_Y0"], INNER_X1, d["STR_LBL_Y1"], "强度标签/数值")
            box(396, d["TRACK_Y0"], 436, d["TRACK_Y1"], "-")
            box(d["TRACK_X0"], d["TRACK_Y0"] + 6, d["TRACK_X1"], d["TRACK_Y0"] + 20, "滑杆 10 段")
            box(584, d["TRACK_Y0"], 624, d["TRACK_Y1"], "+")
            box(RAIL_X0, d["TOGGLE_Y0"], RAIL_X1, d["TOGGLE_Y1"], "LOOK 开关")
            box(INNER_X0, d["HINT_Y0"], INNER_X1, d["HINT_Y1"], "提示")

        out = outdir / f"ui-mock-{name}.png"
        img.convert("RGB").save(out)
        print(out)
        return out

    render(page=0, sel=1, strength=10, look_on=True, name="01-open-100")
    render(page=0, sel=1, strength=5, look_on=True, name="02-strength-50")
    render(page=0, sel=1, strength=1, look_on=True, name="03-strength-10")
    render(page=1, sel=13, strength=10, look_on=True, name="04-page2")
    render(page=2, sel=18, strength=10, look_on=True, name="05-page3")
    render(page=0, sel=0, strength=10, look_on=False, name="06-look-off")
    render(page=0, sel=4, strength=10, look_on=True, name="07-layout", annotate=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
