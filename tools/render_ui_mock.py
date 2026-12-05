#!/usr/bin/env python3
"""Render the V3.1 overlay mock-up on a captured frame.

Geometry comes from src/look_menu.h, palette from src/look_ui.c, look names
from the real package (packages/default-18.bin), so the picture cannot drift
away from the code.

Fidelity notes (the camera constrains these, the mock honours them):
  * GEN_Label has exactly one font id and one colour on this body, so every
    label is drawn in the same size and the same colour. Hierarchy comes
    from the background plates, the orange bar and the position - never from
    a different size or colour. See docs/03-ui-spec.md, section four.
  * The mock approximates the alpha blending and the font metrics; both
    still have to be confirmed on the body itself.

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
    if bg_path is None or not bg_path.is_file():
        raise SystemExit("need a background frame: python tools/render_ui_mock.py <frame.png>")

    from PIL import Image, ImageDraw, ImageFont

    d = read_defines(ROOT / "src" / "look_menu.h")
    pal = read_palette(ROOT / "src" / "look_ui.c")
    looks = read_looks(package)
    outdir.mkdir(parents=True, exist_ok=True)

    font_path = None
    for cand in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc",
                 "C:/Windows/Fonts/segoeui.ttf"):
        if Path(cand).is_file():
            font_path = cand
            break
    if font_path is None:
        raise SystemExit("no CJK font found")
    # One font id on the body -> one size for every label.
    F = ImageFont.truetype(font_path, 20)
    f_small = ImageFont.truetype(font_path, 16)   # annotation only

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

    LABEL = (255, 255, 255, 255)   # the single label colour of this body

    def render(page=0, sel=1, last=1, strength=10, look_on=True, name="mock",
               annotate=False, background=None):
        img = Image.open(background or bg_path).convert("RGB")
        if img.size != (640, 480):
            img = img.resize((640, 480))
        img = img.convert("RGBA")

        RAIL_X0, RAIL_X1 = d["RAIL_X0"], d["RAIL_X1"]
        INNER_X0, INNER_X1 = d["INNER_X0"], d["INNER_X1"]
        rows = d["LOOK_ROWS"]
        top = page * rows
        row_dy = (d["ROW_H"] - 24) // 2

        # panel (translucent dark glass) + 1 px seam
        blend(img, (RAIL_X0, 0, RAIL_X1, 480), pal["RAIL"])
        blend(img, (d["EDGE_X"], 0, d["EDGE_X"] + 1, 480), pal["RAIL_EDGE"])
        for dy in ("DIV1_Y", "PAGER_DIV_Y", "DIV2_Y"):
            blend(img, (INNER_X0, d[dy], INNER_X1, d[dy] + 1), pal["DIV"])

        # header + close
        text(img, (INNER_X0, d["TITLE_Y0"] + 1), "LOOK 滤镜", F, LABEL)
        blend(img, (d["CLOSE_X0"], d["CLOSE_Y0"], d["CLOSE_X1"], d["CLOSE_Y1"]), pal["BTN"])
        text(img, (d["CLOSE_X0"] + 10, d["CLOSE_Y0"] + 2), "收起", F, LABEL)

        # current line: the last pick stays visible even when LOOK is off
        selected_index = sel if sel > 0 else last
        if selected_index > 0:
            cur = f"{selected_index:02d} · {looks[selected_index - 1][1]}"
        else:
            cur = "LOOK 已关闭"
        text(img, (INNER_X0, d["CUR_Y0"] + 2), cur, F, LABEL)

        # list: selection plate + orange bar follow the pick
        sel_row = -1
        if selected_index > 0 and top <= selected_index - 1 < top + rows:
            sel_row = selected_index - 1 - top
        for row in range(rows):
            index = top + row
            y = d["LIST_Y0"] + row * d["ROW_STEP"]
            if index >= len(looks):
                continue
            if row == sel_row:
                blend(img, (d["ROW_X0"], y, d["ROW_X1"], y + d["ROW_H"]), pal["ROW_SEL"])
                blend(img, (d["ROW_X0"], y, d["ROW_X0"] + d["ACCENT_W"], y + d["ROW_H"]),
                      pal["ACCENT"])
            text(img, (d["ROW_TEXT_X"], y + row_dy), looks[index][1], F, LABEL)

        # paging: a package that fits on one page has no pager at all
        if len(looks) > rows:
            blend(img, (RAIL_X0, d["PREV_Y0"], RAIL_X1, d["PREV_Y1"]), pal["BTN"])
            text(img, (INNER_X0, d["PREV_Y0"] + 2), "上一页", F, LABEL)
            blend(img, (RAIL_X0, d["NEXT_Y0"], RAIL_X1, d["NEXT_Y1"]), pal["BTN"])
            text(img, (INNER_X0, d["NEXT_Y0"] + 2), "下一页", F, LABEL)

        # strength: a floating bar over the live view, outside the panel
        blend(img, (d["STR_BAR_X0"], d["STR_BAR_Y0"], d["STR_BAR_X1"], d["STR_BAR_Y1"]),
              pal["RAIL"])
        text(img, (d["STR_LBL_X"], d["STR_BAR_Y0"] + 10), "强度", F, LABEL)
        text(img, (d["STR_VAL_X"], d["STR_BAR_Y0"] + 10), f"{strength * 10}%", F, LABEL)
        blend(img, (d["MINUS_X0"], d["TRACK_Y0"], d["MINUS_X1"], d["TRACK_Y1"]), pal["BTN"])
        text(img, (d["MINUS_X0"] + 4, d["TRACK_Y0"] + 4), "-", F, LABEL)
        blend(img, (d["PLUS_X0"], d["TRACK_Y0"], d["PLUS_X1"], d["TRACK_Y1"]), pal["BTN"])
        text(img, (d["PLUS_X0"] + 4, d["TRACK_Y0"] + 4), "+", F, LABEL)
        seg_w = (d["TRACK_X1"] - d["TRACK_X0"]) // d["TRACK_SEGS"]
        for i in range(d["TRACK_SEGS"]):
            x = d["TRACK_X0"] + i * seg_w
            col = pal["SEG"] if (i + 1) <= strength else pal["SEG_OFF"]
            blend(img, (x, d["TRACK_Y0"] + 11, x + seg_w - 2, d["TRACK_Y0"] + 11 + d["SEG_H"]),
                  col)

        # the single LOOK switch
        blend(img, (RAIL_X0, d["TOGGLE_Y0"], RAIL_X1, d["TOGGLE_Y1"]),
              pal["TOGGLE_ON"] if look_on else pal["TOGGLE_OFF"])
        text(img, (INNER_X0, d["TOGGLE_Y0"] + 6), "LOOK 开" if look_on else "LOOK 关",
             F, LABEL)

        if annotate:
            # Call-out boxes with the label in the live view, so nothing is
            # written on top of the overlay itself.
            draw = ImageDraw.Draw(img)
            cyan = (0, 226, 232, 255)
            chip_bg = (0, 20, 24, 210)
            columns = (636, 520, 404)
            taken = {c: [] for c in columns}

            def place_chip(x_right, y_want, label, leader_to=None):
                for col in (x_right,) + tuple(c for c in columns if c != x_right):
                    used = taken[col]
                    for dy in (0, -19, 19, -38, 38, -57, 57, -76, 76, -95, 95):
                        y = y_want + dy
                        if y < 2 or y > 466:
                            continue
                        if any(abs(y - t) < 18 for t in used):
                            continue
                        used.append(y)
                        w = draw.textlength(label, font=f_small)
                        x = col - w
                        draw.rectangle([x - 3, y - 1, col + 3, y + 17],
                                       fill=chip_bg, outline=cyan)
                        draw.text((x, y), label, font=f_small, fill=cyan)
                        if leader_to is not None:
                            draw.line([x - 3, y + 8, leader_to, y + 8], fill=cyan)
                        return

            def box(x0, y0, x1, y1, label, x_right=636, chip_y=None):
                draw.rectangle([x0, y0, x1, y1], outline=cyan, width=1)
                y = chip_y if chip_y is not None else (y0 + y1) // 2 - 8
                place_chip(x_right, y, label, leader_to=x1)

            draw.line([RAIL_X1, 0, RAIL_X1, 479], fill=cyan, width=1)
            box(INNER_X0, d["TITLE_Y0"], d["CLOSE_X0"] - 6, d["TITLE_Y1"], "标题")
            box(d["CLOSE_X0"], d["CLOSE_Y0"], d["CLOSE_X1"], d["CLOSE_Y1"], "收起")
            box(INNER_X0, d["CUR_Y0"], INNER_X1, d["CUR_Y1"], "当前项")
            box(d["ROW_X0"], d["LIST_Y0"], d["ROW_X1"],
                d["LIST_Y0"] + (rows - 1) * d["ROW_STEP"] + d["ROW_H"],
                f"列表 {rows} 行 × {d['ROW_H']} px")
            # the bottom group sits in the column next to the panel, the
            # strength bar owns the bottom of the live view
            if len(looks) > rows:
                box(RAIL_X0, d["PREV_Y0"], RAIL_X1, d["PREV_Y1"], "上一页")
                box(RAIL_X0, d["NEXT_Y0"], RAIL_X1, d["NEXT_Y1"], "下一页")
            box(RAIL_X0, d["TOGGLE_Y0"], RAIL_X1, d["TOGGLE_Y1"], "LOOK 开关")
            box(d["STR_BAR_X0"], d["STR_BAR_Y0"], d["STR_BAR_X1"], d["STR_BAR_Y1"],
                "强度条（浮在取景上）", x_right=636, chip_y=406)
            place_chip(404, 120, "面板 38% = 244 px")
            place_chip(404, 142, "取景区 62% = 396 px")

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
    # The page scenes only exist when the package really has that many looks.
    if pages >= 2:
        pick = rows + 1
        render(page=1, sel=pick, last=pick, strength=10, look_on=True, name="04-page2")
    if pages >= 3:
        pick = 2 * rows + 1
        render(page=2, sel=pick, last=pick, strength=10, look_on=True, name="05-page3")
    render(page=0, sel=0, last=1, strength=10, look_on=False, name="06-look-off")
    pick = min(4, len(looks))
    render(page=0, sel=pick, last=pick, strength=10, look_on=True, name="07-layout", annotate=True)
    render(page=0, sel=1, last=1, strength=10, look_on=True, name="08-bright-scene",
           background=bright)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
