#!/usr/bin/env python3
"""Replay a recorded touch trace against the panel geometry, and check the
finger error envelope of every control.

The body tells us where the finger *touches*, not where it was aimed at, and
the error grows towards the screen edges. Every geometry change therefore has
to be checked against the real presses instead of against a drawing.

Two checks:

  1. The recorded trace (backup/touch-log-latest.txt) is replayed against
     the geometry in src/look_menu.h. The panel sits on the right now, so
     every press of the old session - all of them were made on the left,
     where the panel used to be, or on the strength bar that used to float
     over the live view - has to land on the live view and change nothing.
     A press that still reaches a control is a mis-touch waiting to happen.

  2. The error envelope of every control is checked: the finger lands up to
     15 px next to the spot it was aimed at, and at the bottom of the screen
     up to 26 px above it. Every aim has to survive that.

    python tools/replay_touch.py                    # the shipped geometry
    python tools/replay_touch.py --header build/cand.h

The hit rules are the ones in src/look_menu.c (look_v3_touch). Only the
press half matters for the geometry: the release half acts on the zone the
press found, and the zone of a press is a pure function of (x, y).
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ZONE_CODE = {"NONE": 0, "ROW": 1, "PREV": 2, "NEXT": 3, "TRACK": 4,
             "MINUS": 5, "PLUS": 6, "TOGGLE": 7, "CLOSE": 8}
CODE_NAME = {v: k for k, v in ZONE_CODE.items()}

# The finger error measured on the body: next to a button the contact lands
# up to 15 px past its edge, and at the bottom edge of the screen up to 26 px
# above the spot it was aimed at.
SLOP_X = 15
SLOP_Y_BOTTOM = 26


def read_defines(path: Path) -> dict:
    """Object-like #defines, with the derived ones resolved (same as the
    mock renderer does, so both tools see one geometry)."""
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
        raise SystemExit("unresolved macros: %s" % sorted(pending))
    return env


def read_presses(trace: Path) -> list:
    """Pair the DOWN events with their UP event and take the zone the press
    found (z0= on the UP line)."""
    lines = trace.read_text(encoding="utf-8", errors="replace").splitlines()
    presses = []
    pending = None
    for line in lines:
        if " z0=" not in line:
            continue
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        try:
            state = int(d["s"])
            x = int(d["x"])
            y = int(d["y"])
            z0 = int(d["z0"])
        except (KeyError, ValueError):
            continue
        if state == 5 and x < 32767 and y < 32767:
            pending = (x, y)
        elif state == 6 and pending is not None:
            presses.append((pending[0], pending[1], z0))
            pending = None
    return presses


def hit(g: dict, x: int, y: int) -> str:
    """The press half of look_v3_touch (src/look_menu.c)."""
    # The strength toolbar floats over the live view, outside the panel,
    # so it is tested before the panel.
    if g["TBR_Y0"] <= y < g["TBR_Y1"] and g["TBR_HIT_X0"] <= x < g["TBR_HIT_X1"]:
        if g["MINUS_HIT_X0"] <= x < g["MINUS_HIT_X1"]:
            return "MINUS"
        if g["PLUS_HIT_X0"] <= x < g["PLUS_HIT_X1"]:
            return "PLUS"
        if g["TRACK_X0"] <= x < g["TRACK_X1"]:
            return "TRACK"
        return "NONE"
    if not (g["RAIL_X0"] <= x < g["RAIL_X1"]):
        return "NONE"
    if g["PREV_Y0"] <= y < g["NEXT_Y1"]:
        if g["CLOSE_X0"] <= x < g["CLOSE_X1"]:
            return "CLOSE"
        if y >= g["NEXT_Y0"]:
            if g["NEXT_X0"] <= x < g["NEXT_X1"]:
                return "NEXT"
            return "NONE"
        if g["PREV_X0"] <= x < g["PREV_X1"]:
            return "PREV"
        return "NONE"
    if g["STR_ROW_Y0"] <= y < g["STR_ROW_Y1"]:
        # the value in the panel is a readout now: it answers nothing
        return "NONE"
    if g["SEG_Y0"] <= y < g["SEG_Y1"]:
        return "TOGGLE"
    if g["LIST_Y0"] <= y < g["LIST_Y0"] + g["LOOK_ROWS"] * g["ROW_STEP"]:
        return "ROW"
    return "NONE"


def envelope_checks(g: dict) -> list:
    """Every aim of every control, with the finger error on top.

    Returns a list of (what, x, y, expected zone).
    """
    out = []
    # the rows: the band is 44 px and the contact lands anywhere in it
    for row in range(g["LOOK_ROWS"]):
        y = g["LIST_Y0"] + row * g["ROW_STEP"]
        for dy in (0, g["ROW_STEP"] - 1):
            for dx in (-SLOP_X, 0, SLOP_X):
                out.append(("row %d" % row, g["ROW_TEXT_X"] + dx, y + dy, "ROW"))
    # the two-way switch: 15 px next to the aim stays on the switch
    for dx in (-SLOP_X, 0, SLOP_X):
        out.append(("LOOK 开", g["SEG_ON_X0"] + 20 + dx, g["SEG_Y0"] + 8, "TOGGLE"))
        out.append(("LOOK 关", g["SEG_OFF_X0"] + 20 + dx, g["SEG_Y0"] + 8, "TOGGLE"))
    # The strength toolbar over the live view: the minus and the plus
    # are 46 px wide, the size that worked in V3.2, and the slider takes
    # the space between them.
    out.append(("minus", g["TBR_MINUS_X0"] + 8, g["TBR_BTN_Y0"] + 6, "MINUS"))
    out.append(("minus", g["MINUS_HIT_X1"] - 1, g["TBR_BTN_Y0"] + 6, "MINUS"))
    out.append(("minus", g["MINUS_HIT_X0"], g["TBR_BTN_Y0"] + 6, "MINUS"))
    out.append(("plus", g["PLUS_HIT_X0"], g["TBR_BTN_Y0"] + 6, "PLUS"))
    out.append(("plus", g["TBR_PLUS_X1"] - 8, g["TBR_BTN_Y0"] + 6, "PLUS"))
    out.append(("plus", g["PLUS_HIT_X1"] - 1, g["TBR_BTN_Y0"] + 6, "PLUS"))
    # the slider: the aim can be anywhere on it
    for frac in (0.02, 0.5, 0.98):
        x = g["TRACK_X0"] + int((g["TRACK_X1"] - g["TRACK_X0"]) * frac)
        out.append(("track", x, g["TRACK_Y0"] + 4, "TRACK"))
    # The aim the user really has on the minus: the glyph in the middle
    # of its box, the contact scattering 40 px around it, and the body
    # reporting up to 26 px above it.
    gx = g["TBR_MINUS_X0"] + g["TBR_GLYPH_PAD"] + 4
    gy = (g["TBR_BTN_Y0"] + g["TBR_BTN_Y1"]) // 2
    for dx in range(-40, 41, 4):
        out.append(("minus aim", gx + dx, gy, "MINUS"))
    for dy in range(-26, 27, 2):
        out.append(("minus aim", gx, gy + dy, "MINUS"))
    # the pager: two bars, one above the other, and the close button in
    # the column on the right
    for x0, x1, y0, y1, what in (
            (g["PREV_X0"], g["PREV_X1"], g["PREV_Y0"], g["PREV_Y1"], "上页"),
            (g["NEXT_X0"], g["NEXT_X1"], g["NEXT_Y0"], g["NEXT_Y1"], "下页")):
        zone = {"上页": "PREV", "下页": "NEXT"}[what]
        mid = (x0 + x1) // 2
        out.append((what, mid, y0 + 4, zone))
        out.append((what, mid, y1 - 1, zone))
        for dx in (-SLOP_X, SLOP_X):
            out.append((what, mid + dx, y0 + 4, zone))
    # The close button spans both pager rows.
    mid = (g["CLOSE_X0"] + g["CLOSE_X1"]) // 2
    out.append(("收起", mid, g["CLOSE_Y0"] + 4, "CLOSE"))
    out.append(("收起", mid, g["CLOSE_Y1"] - 1, "CLOSE"))
    for dx in (-SLOP_X, SLOP_X):
        out.append(("收起", mid + dx, g["CLOSE_Y0"] + 4, "CLOSE"))
    # The aim the user really has: the contact for the page buttons landed
    # between x 80 and x 117. Both bars have to take that aim - side by
    # side, a contact 30 px to the right of the text of the upper button
    # landed on the lower one, which is what the last session recorded.
    for x in range(80, 121, 4):
        out.append(("上页 habitual aim", x, g["PREV_Y0"] + 13, "PREV"))
        out.append(("下页 habitual aim", x, g["NEXT_Y0"] + 13, "NEXT"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--header", default=str(ROOT / "src" / "look_menu.h"),
                    help="geometry header to test (default: src/look_menu.h)")
    ap.add_argument("--trace", default=str(ROOT / "backup" / "touch-log-latest.txt"),
                    help="recorded touch trace")
    ap.add_argument("--show", type=int, default=40,
                    help="how many mismatching presses to print")
    args = ap.parse_args()

    g = read_defines(Path(args.header))
    presses = read_presses(Path(args.trace))
    if not presses:
        raise SystemExit("no presses in the trace")

    print("geometry : %s" % args.header)
    print("trace    : %s (%d presses)" % (args.trace, len(presses)))
    print("panel    : x %d..%d  (%d px, %d%% of the 640 px frame)"
          % (g["RAIL_X0"], g["RAIL_X1"], g["RAIL_X1"] - g["RAIL_X0"],
             100 * (g["RAIL_X1"] - g["RAIL_X0"]) // 640))
    print("live view: %d px"
          % (g["RAIL_X0"] if g["RAIL_X0"] else 640 - g["RAIL_X1"]))
    print("rows     : %d per page, step %d, height %d, list %d..%d"
          % (g["LOOK_ROWS"], g["ROW_STEP"], g["ROW_H"], g["LIST_Y0"],
             g["LIST_Y0"] + g["LOOK_ROWS"] * g["ROW_STEP"]))

    # 1. the recorded presses
    #
    # The panel stands on the left again (0..228) and the old session was
    # made with a panel on the left as well (0..244), so most of its
    # presses land on the panel again - but on a different control,
    # because the layout changed. Two things have to hold:
    #
    #   * a press that was on the live view stays on the live view: the
    #     panel must not grow over the scene;
    #   * the presses that land on a control are listed, because the
    #     place the finger learned is not the place the finger has to go
    #     any more.
    old_panel_x1 = 244          # the V3.2 panel was 244 px wide on the left
    inside = []
    leaked = []
    toolbar = []
    for x, y, z0 in presses:
        got = hit(g, x, y)
        if got == "NONE":
            continue
        if got in ("MINUS", "PLUS", "TRACK"):
            # The strength toolbar floats over the live view on purpose:
            # a press there is meant to reach it, not to stay in the
            # scene.
            toolbar.append((x, y, CODE_NAME.get(z0, "?"), got))
            continue
        if x >= old_panel_x1:
            leaked.append((x, y, CODE_NAME.get(z0, "?"), got))
        else:
            inside.append((x, y, CODE_NAME.get(z0, "?"), got))
    print("presses on the live view that now reach a panel control: %d" % len(leaked))
    for x, y, want, got in leaked[:args.show]:
        print("    (%3d,%3d)  was %-6s -> now %-6s" % (x, y, want, got))
    print("presses on the panel: %d of %d" % (len(inside), len(presses)))
    for x, y, want, got in inside[:8]:
        print("    (%3d,%3d)  was %-6s -> now %-6s" % (x, y, want, got))
    print("presses that now reach the toolbar over the live view: %d" % len(toolbar))
    for x, y, want, got in toolbar[:8]:
        print("    (%3d,%3d)  was %-6s -> now %-6s" % (x, y, want, got))

    # 2. the error envelope of every control
    bad = []
    for what, x, y, want in envelope_checks(g):
        got = hit(g, x, y)
        if got != want:
            bad.append((what, x, y, want, got))
    print("envelope : %d aims, %d lost" % (len(envelope_checks(g)), len(bad)))
    for what, x, y, want, got in bad[:args.show]:
        print("    %-8s (%3d,%3d)  wanted %-6s -> got %s" % (what, x, y, want, got))
    if len(bad) > args.show:
        print("    ... %d more" % (len(bad) - args.show))

    if leaked or bad:
        return 1
    print("OK: the live view reaches no panel control, every aim lands on "
          "its control")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
