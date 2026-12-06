#!/usr/bin/env python3
"""Render the V3.3 overlay mock-up on a captured frame.

Geometry comes from src/look_menu.h, palette from src/look_ui.c, look names
from the short name table (src/short_names.h) and the real package
(packages/default-18.bin), so the picture cannot drift away from the code.

Fidelity notes (the camera constrains these, the mock honours them):
  * GEN_Label has exactly one font id and one colour on this body, so every
    label is drawn in the same size and the same colour. Hierarchy comes
    from the background plates, the frames, the orange bar and the position
    - never from a different size or colour. See docs/03-ui-spec.md.
  * Every control is drawn with a 1 px edge, the way GEN_Panel draws it
    when setEdgeSize() and setEdgeColorDirect() are used. The frames are
    what make a target visible.
  * The mock approximates the alpha blending and the font metrics; both
    still have to be confirmed on the body itself. The scenes are rendered
    a second time with a 22 px font, so the worst case of a bigger body
    font is visible before the module is flashed.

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
        #define ROW_TEXT_X (ROW_X0 + ACCENT_W + 10)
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


def read_short_names(path: Path) -> dict:
    """The short name table of src/short_names.h: {"id", "name"} pairs."""
    text = path.read_text(encoding="utf-8", errors="replace")
    out = {}
    for m in re.finditer(r'\{\"([^\"]+)\",\s*\"([^\"]+)\"\}', text):
        out[m.group(1)] = m.group(2)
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


def make_bright_frame(path: Path) -> Path:
    """Synthetic bright scene, so the translucency of the panel can be judged
    against something lighter than the grey test pattern."""
    from PIL import Image
    img = Image.new("RGB", (640, 480))
    px = img.load()
    for y in range(480):
        t = y / 479.0
        for x in range(640):
            u = x / 639.0
            r = int(255 * (0.35 + 0.55 * t))
            g = int(255 * (0.62 - 0.18 * t + 0.10 * u))
            b = int(255 * (0.95 - 0.55 * t))
            px[x, y] = (min(r, 255), min(g, 255), min(b, 255))
    img.save(path)
    return path


def make_scene_frame(path: Path) -> Path:
    """A quiet scene for the mock, so the panel is read on its own."""
    from PIL import Image
    img = Image.new("RGB", (640, 480))
    px = img.load()
    for y in range(480):
        for x in range(640):
            u = x / 639.0
            v = y / 479.0
            g = int(40 + 90 * v + 30 * u)
            px[x, y] = (int(g * 0.92), int(g * 0.96), int(g))
    img.save(path)
    return path


def main() -> int:
    argv = sys.argv[1:]
    outdir = ROOT / "build" / "ui-mock"
    package = ROOT / "packages" / "default-18.bin"
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "-o" and i + 1 < len(argv):
            outdir = Path(argv[i + 1])
            i += 2
            continue
        if a == "--package" and i + 1 < len(argv):
            package = Path(argv[i + 1])
            i += 2
            continue
        if not a.startswith("-"):
            args.append(a)
        i += 1
    bg_path = Path(args[0]) if args else None
    if bg_path is None:
        for cand in (ROOT / "build" / "lcd.png", ROOT / "build" / "liveview.png"):
            if cand.is_file():
                bg_path = cand
                break

    from PIL import Image, ImageDraw, ImageFont

    d = read_defines(ROOT / "src" / "look_menu.h")
    pal = read_palette(ROOT / "src" / "look_ui.c")
    shorts = read_short_names(ROOT / "src" / "short_names.h")
    looks = read_looks(package)
    outdir.mkdir(parents=True, exist_ok=True)
    if bg_path is None or not bg_path.is_file():
        bg_path = make_scene_frame(outdir / "bg-scene.png")

    font_path = None
    for cand in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc",
                 "C:/Windows/Fonts/segoeui.ttf"):
        if Path(cand).is_file():
            font_path = cand
            break
    if font_path is None:
        raise SystemExit("no CJK font found")

    # One font id on the body -> one size for every label.
    FONTS = {px: ImageFont.truetype(font_path, px) for px in (16, 18, 20, 22, 24)}
    f_small = FONTS[16]

    def blend(base, box, rgba):
        """Alpha-blend a solid colour into a box, keeping the translucency."""
        r, g, b, a = rgba
        if a <= 0:
            return
        x0, y0, x1, y1 = box
        if x1 <= x0 or y1 <= y0:
            return
        region = base.crop((x0, y0, x1, y1)).convert("RGBA")
        ov = Image.new("RGBA", region.size, (r, g, b, a))
        base.paste(Image.alpha_composite(region, ov), (x0, y0))

    def frame(base, box, rgba, width=1):
        """The 1 px edge GEN_Panel draws around a box."""
        x0, y0, x1, y1 = box
        blend(base, (x0, y0, x1, y0 + width), rgba)
        blend(base, (x0, y1 - width, x1, y1), rgba)
        blend(base, (x0, y0, x0 + width, y1), rgba)
        blend(base, (x1 - width, y0, x1, y1), rgba)

    def text(base, xy, txt, font, rgba=(255, 255, 255, 255)):
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).text(xy, txt, font=font, fill=rgba)
        base.alpha_composite(layer)

    def text_w(draw, txt, font):
        return int(draw.textlength(txt, font=font))

    def render(page=0, sel=1, last=1, strength=10, look_on=True, name="mock",
               font_px=20, annotate=False, background=None):
        img = Image.open(background or bg_path).convert("RGB")
        if img.size != (640, 480):
            img = img.resize((640, 480))
        img = img.convert("RGBA")
        draw = ImageDraw.Draw(img)
        F = FONTS[font_px]

        RAIL_X0, RAIL_X1 = d["RAIL_X0"], d["RAIL_X1"]
        INNER_X0, INNER_X1 = d["INNER_X0"], d["INNER_X1"]
        rows = d["LOOK_ROWS"]
        top = page * rows
        row_dy = (d["ROW_H"] - 24) // 2
        current = sel if sel > 0 else last

        # the panel (translucent dark glass) and the seam to the live view
        blend(img, (RAIL_X0, 0, RAIL_X1, 480), pal["RAIL"])
        blend(img, (d["EDGE_X"], 0, d["EDGE_X"] + 1, 480), pal["RAIL_EDGE"])

        # title row: the name on the left, the position on the right
        text(img, (INNER_X0, d["TITLE_Y0"] + 1), "LOOK 滤镜", F)
        counter = f"{current}/{len(looks)}" if current > 0 else f"--/{len(looks)}"
        text(img, (d["COUNTER_X0"], d["TITLE_Y0"] + 1), counter, F)

        # the two-way switch
        for x0, x1, label, active in (
                (d["SEG_ON_X0"], d["SEG_ON_X1"], "LOOK 开", look_on),
                (d["SEG_OFF_X0"], d["SEG_OFF_X1"], "LOOK 关", not look_on)):
            box = (x0, d["SEG_Y0"], x1, d["SEG_Y1"])
            blend(img, box, pal["SEG_ON"] if active else pal["BOX"])
            frame(img, box, pal["SEG_ON_EDGE"] if active else pal["BOX_EDGE"])
            text(img, (x0 + d["LABEL_PAD"], d["SEG_Y0"] + 2), label, F)

        # the list: every look in its own box, numbered like the native menu
        for row in range(rows):
            index = top + row
            if index >= len(looks):
                continue
            y = d["LIST_Y0"] + row * d["ROW_STEP"]
            picked = (current > 0 and current - 1 == index)
            box = (d["ROW_X0"], y, d["ROW_X1"], y + d["ROW_H"])
            blend(img, box, pal["ROW_PICK"] if picked else pal["ROW_IDLE"])
            frame(img, box, pal["ROW_PICK_EDGE"] if picked else pal["ROW_EDGE"])
            blend(img, (d["ROW_X0"] + 1, y + 1, d["ROW_X0"] + 1 + d["ACCENT_W"],
                        y + d["ROW_H"] - 1),
                  pal["ACCENT"] if picked else pal["ACCENT_DIM"])
            name_txt = shorts.get(looks[index][0], looks[index][1])
            text(img, (d["ROW_TEXT_X"], y + row_dy), f"{index + 1} {name_txt}", F)

        # the strength value stays in the panel: it is a readout
        box = (d["STR_LBL_X"], d["STR_ROW_Y0"], d["STR_LBL_X"] + d["STR_LBL_W"],
               d["STR_ROW_Y1"])
        blend(img, box, pal["STR"])
        frame(img, box, pal["STR_EDGE"])
        label = f"强度 {strength * 10}%"
        text(img, (d["STR_LBL_X"] + d["LABEL_PAD"], d["STR_ROW_Y0"] + 3), label, F)

        # the strength toolbar, floating over the live view at the lower
        # middle of the screen: the minus, the slider and the plus
        box = (d["TBR_X0"], d["TBR_Y0"], d["TBR_X1"], d["TBR_Y1"])
        blend(img, box, pal["TBR"])
        frame(img, box, pal["TBR_EDGE"])
        for x0, x1, glyph in ((d["TBR_MINUS_X0"], d["TBR_MINUS_X1"], "-"),
                              (d["TBR_PLUS_X0"], d["TBR_PLUS_X1"], "+")):
            box = (x0, d["TBR_BTN_Y0"], x1, d["TBR_BTN_Y1"])
            blend(img, box, pal["BOX"])
            frame(img, box, pal["BOX_EDGE"])
            text(img, (x0 + d["TBR_GLYPH_PAD"],
                       d["TBR_BTN_Y0"] + (d["TBR_BTN_Y1"] - d["TBR_BTN_Y0"] - 24) // 2),
                 glyph, F)

        # the track: ten little boxes, so the steps are visible
        span = d["TRACK_X1"] - d["TRACK_X0"]
        for i in range(d["TRACK_SEGS"]):
            x0 = d["TRACK_X0"] + (i * span) // d["TRACK_SEGS"]
            x1 = d["TRACK_X0"] + ((i + 1) * span) // d["TRACK_SEGS"]
            box = (x0 + 1, d["TRACK_Y0"], x1 - 1, d["TRACK_Y1"])
            lit = (i + 1) <= strength
            blend(img, box, pal["TRACK_ON"] if lit else pal["TRACK_OFF"])
            frame(img, box, pal["TRACK_ON_EDGE"] if lit else pal["TRACK_OFF_EDGE"])

        # the pager at the bottom: two bars, one above the other, and
        # the close button in the column on the right
        multi = len(looks) > rows
        for x0, x1, y0, y1, label, live in (
                (d["PREV_X0"], d["PREV_X1"], d["PREV_Y0"], d["PREV_Y1"], "上页", multi),
                (d["NEXT_X0"], d["NEXT_X1"], d["NEXT_Y0"], d["NEXT_Y1"], "下页", multi),
                (d["CLOSE_X0"], d["CLOSE_X1"], d["CLOSE_Y0"], d["CLOSE_Y1"], "收起", True)):
            box = (x0, y0, x1, y1)
            blend(img, box, pal["BOX"] if live else pal["BOX_DIM"])
            frame(img, box, pal["BOX_EDGE"] if live else pal["BOX_DIM_EDGE"])
            text(img, (x0 + d["LABEL_PAD"], y0 + (y1 - y0 - 24) // 2), label, F)

        if annotate:
            # Call-out boxes with the label in the live view, so nothing is
            # written on top of the overlay itself. The positions are
            # fixed: an automatic layout puts two chips on top of each
            # other as soon as the panel moves.
            cyan = (0, 226, 232, 255)
            chip_bg = (0, 20, 24, 210)
            # the chips live in the live view, on the side the panel is not
            live_x = 636 if RAIL_X0 == 0 else 400

            def chip(x_right, y, label):
                w = text_w(draw, label, f_small)
                x = x_right - w
                draw.rectangle([x - 3, y - 1, x_right + 3, y + 17],
                               fill=chip_bg, outline=cyan)
                draw.text((x, y), label, font=f_small, fill=cyan)
                return x - 3, y + 8

            def box(x0, y0, x1, y1, label, x_right=None, chip_y=None):
                if x_right is None:
                    x_right = live_x
                draw.rectangle([x0, y0, x1, y1], outline=cyan, width=1)
                if chip_y is None:
                    chip_y = (y0 + y1) // 2 - 8
                cx, cy = chip(x_right, chip_y, label)
                draw.line([cx, cy, x1, cy], fill=cyan, width=1)

            box(INNER_X0, d["TITLE_Y0"], INNER_X0 + 110, d["TITLE_Y1"], "标题",
                chip_y=6)
            box(d["COUNTER_X0"], d["TITLE_Y0"], d["COUNTER_X0"] + d["COUNTER_W"],
                d["TITLE_Y1"], "位置计数", x_right=live_x - 150, chip_y=6)
            box(d["SEG_ON_X0"], d["SEG_Y0"], d["SEG_ON_X1"], d["SEG_Y1"], "LOOK 开",
                chip_y=40)
            box(d["SEG_OFF_X0"], d["SEG_Y0"], d["SEG_OFF_X1"], d["SEG_Y1"], "LOOK 关",
                x_right=live_x - 150, chip_y=40)
            box(d["ROW_X0"], d["LIST_Y0"], d["ROW_X1"],
                d["LIST_Y0"] + (rows - 1) * d["ROW_STEP"] + d["ROW_H"],
                f"列表 {rows} 行 × {d['ROW_H']} px", chip_y=190)
            box(d["STR_LBL_X"], d["STR_ROW_Y0"],
                d["STR_LBL_X"] + d["STR_LBL_W"], d["STR_ROW_Y1"],
                "强度读数", x_right=live_x - 150, chip_y=336)
            box(d["TBR_X0"], d["TBR_Y0"], d["TBR_X1"], d["TBR_Y1"],
                "强度工具条", x_right=live_x, chip_y=300)
            box(d["TBR_MINUS_X0"], d["TBR_BTN_Y0"], d["TBR_MINUS_X1"],
                d["TBR_BTN_Y1"], "减号", x_right=live_x - 120, chip_y=444)
            box(d["PREV_X0"], d["PREV_Y0"], d["CLOSE_X1"], d["NEXT_Y1"],
                "翻页条 + 收起", x_right=live_x - 150, chip_y=412)
            live = RAIL_X0 if RAIL_X0 else 640 - RAIL_X1
            chip(live_x, 150, f"面板 {RAIL_X1 - RAIL_X0} px")
            chip(live_x, 172, f"取景区 {live} px")

        out = outdir / f"ui-mock-{name}.png"
        img.convert("RGB").save(out)
        print(out)
        return out

    bright = make_bright_frame(outdir / "bg-bright.png")

    rows = d["LOOK_ROWS"]
    pages = (len(looks) + rows - 1) // rows
    render(page=0, sel=1, last=1, strength=10, look_on=True, name="01-open-100")
    render(page=0, sel=1, last=1, strength=5, look_on=True, name="02-strength-50")
    render(page=0, sel=1, last=1, strength=1, look_on=True, name="03-strength-10")
    if pages >= 2:
        pick = rows + 1
        render(page=1, sel=pick, last=pick, strength=10, look_on=True, name="04-page2")
    if pages >= 3:
        pick = 2 * rows + 1
        render(page=2, sel=pick, last=pick, strength=10, look_on=True, name="05-page3")
    render(page=0, sel=0, last=1, strength=10, look_on=False, name="06-look-off")
    pick = min(4, len(looks))
    render(page=0, sel=pick, last=pick, strength=10, look_on=True, name="07-layout",
           annotate=True)
    render(page=0, sel=1, last=1, strength=10, look_on=True, name="08-bright-scene",
           background=bright)
    # The body font may be a little bigger than the mock font: the worst
    # case has to be readable as well.
    render(page=0, sel=pick, last=pick, strength=5, look_on=True, name="09-font22",
           font_px=22)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
