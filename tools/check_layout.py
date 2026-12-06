#!/usr/bin/env python3
"""Static layout check for the V3.3 panel.

The interaction rules are only safe if every drawn control and its hit zone
agree, and if nothing overlaps. That is hard to eyeball, so this parses the
geometry straight out of src/look_menu.h and asserts the invariants.

The panel sits on the right, the way the camera's own menu does, and every
control is drawn in a box with a 1 px edge. The checks below are the ones
the body taught us: the 44 px row step, the 26 px the finger loses at the
bottom of the screen, the 15 px it loses next to a button.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HEADER = Path(__file__).resolve().parent.parent / "src" / "look_menu.h"

FRAME_W = 640
FRAME_H = 480
# The finger loses this much next to a button, and this much towards the
# bottom of the screen. Both were measured on the body.
SLOP_X = 16
SLOP_Y_BOTTOM = 26
# The step the finger can hit: 119 row presses of a real session landed
# 0..42 px inside the band.
ROW_STEP_MIN = 44


def parse_defines(text: str) -> dict:
    """Object-like #defines, with the derived ones resolved.

    A macro may be a nested expression, e.g.
        #define BTN_W ((INNER_X1 - INNER_X0 - 2 * BTN_GAP) / 3)
    so the expression is evaluated in a fixpoint loop instead of with a
    pattern that stops at the first closing bracket.
    """
    raw = {}
    for line in text.splitlines():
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


def main() -> int:
    d = parse_defines(HEADER.read_text(encoding="utf-8"))
    need = ["RAIL_X0", "RAIL_X1", "INNER_X0", "INNER_X1", "EDGE_X", "BOX_EDGE",
            "TITLE_Y0", "TITLE_Y1", "TITLE_W", "COUNTER_W", "COUNTER_X0",
            "SEG_Y0", "SEG_Y1", "SEG_GAP", "SEG_W",
            "SEG_ON_X0", "SEG_ON_X1", "SEG_OFF_X0", "SEG_OFF_X1",
            "LIST_Y0", "ROW_STEP", "ROW_H", "ROW_X0", "ROW_X1", "ACCENT_W",
            "ROW_TEXT_X", "ROW_TEXT_W",
            "STR_ROW_Y0", "STR_ROW_Y1", "MINUS_X0", "MINUS_X1",
            "STR_LBL_X", "STR_LBL_W", "PLUS_X0", "PLUS_X1",
            "TRACK_Y0", "TRACK_Y1", "TRACK_X0", "TRACK_X1", "TRACK_SEGS", "SEG_H",
            "BTN_Y0", "BTN_Y1", "BTN_GAP", "BTN_W",
            "BTN_PREV_X0", "BTN_PREV_X1", "BTN_NEXT_X0", "BTN_NEXT_X1",
            "BTN_CLOSE_X0", "BTN_CLOSE_X1", "BTN_HIT_Y0", "BTN_HIT_Y1",
            "MINUS_HIT_X0", "MINUS_HIT_X1", "PLUS_HIT_X0", "PLUS_HIT_X1",
            "TOUCH_SLOP", "LOOK_ROWS", "LOOK_MAX", "TOUCH_MAX_Y"]
    missing = [n for n in need if n not in d]
    if missing:
        print("missing defines:", missing)
        return 2

    errors = []

    # the panel: it stands on one edge of the frame, the live view on the
    # other. Which edge does not matter to the rules below.
    if d["RAIL_X0"] != 0 and d["RAIL_X1"] != FRAME_W:
        errors.append("the panel has to stand on one edge of the frame")
    if (d["RAIL_X1"] - d["RAIL_X0"]) * 100 // FRAME_W > 40:
        errors.append(f"the panel covers {(d['RAIL_X1'] - d['RAIL_X0']) * 100 // FRAME_W}% "
                      "of the frame")
    if d["INNER_X0"] <= d["RAIL_X0"] or d["INNER_X1"] >= d["RAIL_X1"]:
        errors.append("panel padding is inverted")
    if d["RAIL_X0"] == 0:
        if d["EDGE_X"] != d["RAIL_X1"] - 1:
            errors.append("the seam must sit on the panel edge that faces the live view")
    elif d["EDGE_X"] != d["RAIL_X0"]:
        errors.append("the seam must sit on the panel edge that faces the live view")
    if d["BOX_EDGE"] != 1:
        errors.append(f"the frame is {d['BOX_EDGE']} px, it has to be 1 px")

    # the bands, from the top of the frame down
    list_end = d["LIST_Y0"] + d["LOOK_ROWS"] * d["ROW_STEP"]
    bands = [
        ("title", d["TITLE_Y0"], d["TITLE_Y1"]),
        ("switch", d["SEG_Y0"], d["SEG_Y1"]),
        ("list", d["LIST_Y0"], list_end),
        ("strength", d["STR_ROW_Y0"], d["STR_ROW_Y1"]),
        ("track", d["TRACK_Y0"], d["TRACK_Y1"]),
        ("buttons", d["BTN_Y0"], d["BTN_Y1"]),
    ]
    for i in range(len(bands) - 1):
        name_a, a0, a1 = bands[i]
        name_b, b0, b1 = bands[i + 1]
        if a1 > b0:
            errors.append(f"{name_a} ({a0}-{a1}) overlaps {name_b} ({b0}-{b1})")
    for name, y0, y1 in bands:
        if y1 > FRAME_H:
            errors.append(f"{name} runs past the bottom of the frame ({y1} > {FRAME_H})")
        if y0 < 0:
            errors.append(f"{name} starts above the frame")

    # the list
    if d["ROW_STEP"] < ROW_STEP_MIN:
        errors.append(f"the row step is {d['ROW_STEP']} px, the finger needs {ROW_STEP_MIN}")
    if d["ROW_H"] < 40:
        errors.append(f"rows are {d['ROW_H']} px tall, too small for a finger")
    if d["ROW_STEP"] - d["ROW_H"] < 2:
        errors.append("row height leaves no gap between the frames of two rows")
    if d["ROW_X0"] < d["RAIL_X0"] or d["ROW_X1"] > d["RAIL_X1"]:
        errors.append("the row box leaves the panel")
    if d["ROW_TEXT_X"] < d["ROW_X0"] + d["ACCENT_W"]:
        errors.append("the name of a look runs into its accent bar")
    if d["ROW_TEXT_X"] + d["ROW_TEXT_W"] > d["ROW_X1"]:
        errors.append("the name of a look does not fit into its row")
    if d["ROW_TEXT_W"] < 150:
        errors.append("the row plate is too narrow for the look names")

    # the title row
    if d["COUNTER_X0"] < d["INNER_X0"] + d["TITLE_W"]:
        errors.append("the position counter overlaps the title")
    if d["COUNTER_X0"] + d["COUNTER_W"] > d["INNER_X1"]:
        errors.append("the position counter leaves the padded area")
    if d["COUNTER_W"] < 50:
        errors.append("the position counter is too narrow for 18/18")

    # the two-way switch
    if d["SEG_ON_X0"] != d["INNER_X0"] or d["SEG_OFF_X1"] != d["INNER_X1"]:
        errors.append("the switch does not fill the padded area")
    if d["SEG_ON_X1"] > d["SEG_OFF_X0"]:
        errors.append("the two segments of the switch overlap")
    if d["SEG_W"] < 60:
        errors.append("a segment of the switch is too narrow for its label")
    if d["SEG_Y1"] - d["SEG_Y0"] < 24:
        errors.append("the switch is too small for a finger")

    # the strength row
    if d["MINUS_X1"] - d["MINUS_X0"] < 24 or d["PLUS_X1"] - d["PLUS_X0"] < 24:
        errors.append("the minus/plus buttons are too small for a finger")
    if d["MINUS_HIT_X1"] > d["STR_LBL_X"]:
        errors.append("the minus target reaches into the strength label")
    if d["STR_LBL_X"] + d["STR_LBL_W"] > d["PLUS_HIT_X0"]:
        errors.append("the plus target reaches into the strength label")
    if d["STR_LBL_W"] < 80:
        errors.append("the strength label has no room for 强度 100%")
    if d["MINUS_HIT_X0"] < d["RAIL_X0"] or d["PLUS_HIT_X1"] > d["RAIL_X1"]:
        errors.append("a strength target leaves the panel")

    # the track
    if d["TRACK_X0"] != d["INNER_X0"] or d["TRACK_X1"] != d["INNER_X1"]:
        errors.append("the track does not fill the padded area")
    if d["TRACK_Y1"] > d["BTN_HIT_Y0"]:
        errors.append("the track reaches into the buttons")
    seg_w = (d["TRACK_X1"] - d["TRACK_X0"]) / d["TRACK_SEGS"]
    if seg_w < SLOP_X + 2:
        errors.append(f"a step of the track is {seg_w:.1f} px, narrower than the "
                      "finger error")

    # the buttons at the bottom
    if d["BTN_PREV_X0"] != d["INNER_X0"] or d["BTN_CLOSE_X1"] != d["INNER_X1"]:
        errors.append("the three buttons do not fill the padded area")
    if d["BTN_W"] < 56:
        errors.append(f"a button is {d['BTN_W']} px wide, too narrow for 收起")
    if d["BTN_GAP"] < 6:
        errors.append("the buttons need a visible gap between them")
    if d["BTN_HIT_Y1"] < d["BTN_Y1"] or d["BTN_HIT_Y1"] > FRAME_H:
        errors.append("the button target has to cover the buttons")
    if d["BTN_HIT_Y0"] < d["TRACK_Y1"]:
        errors.append("the button target reaches into the track")
    if d["BTN_HIT_Y0"] > d["BTN_Y0"] - SLOP_Y_BOTTOM:
        errors.append(f"the button target reaches only {d['BTN_Y0'] - d['BTN_HIT_Y0']} px "
                      f"above the buttons, the finger loses {SLOP_Y_BOTTOM} px")
    if d["BTN_Y1"] - d["BTN_Y0"] < 40:
        errors.append("the buttons are too small for a finger")
    if FRAME_H - d["BTN_Y1"] < 30:
        errors.append(f"the buttons are only {FRAME_H - d['BTN_Y1']} px above the "
                      "bottom of the screen, where the finger is least reliable")
    # the bottom strip of this screen does not report touches at all
    if d["BTN_Y1"] > d["TOUCH_MAX_Y"]:
        errors.append(f"the buttons reach y {d['BTN_Y1']}, but the body stops "
                      f"reporting touches at y {d['TOUCH_MAX_Y']}: they would be "
                      "unreachable")
    for name, y0, y1 in bands:
        if y1 > d["TOUCH_MAX_Y"]:
            errors.append(f"the {name} reaches y {y1}, below the touchable area "
                          f"(y {d['TOUCH_MAX_Y']})")

    if errors:
        print("layout problems:")
        for e in errors:
            print("  -", e)
        return 1

    print("layout OK")
    live = (d["RAIL_X0"] if d["RAIL_X0"] else FRAME_W - d["RAIL_X1"])
    print(f"  panel       x {d['RAIL_X0']}..{d['RAIL_X1']} "
          f"({(d['RAIL_X1'] - d['RAIL_X0']) * 100 // FRAME_W}% of the frame), "
          f"live view {live} px")
    print(f"  title       {d['TITLE_Y0']}..{d['TITLE_Y1']}, "
          f"counter at {d['COUNTER_X0']}..{d['COUNTER_X0'] + d['COUNTER_W']}")
    print(f"  switch      {d['SEG_Y0']}..{d['SEG_Y1']}, "
          f"{d['SEG_W']} px per segment")
    print(f"  rows        {d['LOOK_ROWS']} visible, {d['ROW_H']} px tall, "
          f"step {d['ROW_STEP']} px, list {d['LIST_Y0']}..{list_end}")
    print(f"  strength    row {d['STR_ROW_Y0']}..{d['STR_ROW_Y1']}, "
          f"track {d['TRACK_X0']}..{d['TRACK_X1']} ({d['TRACK_SEGS']} steps of "
          f"{seg_w:.1f} px)")
    print(f"  buttons     {d['BTN_Y0']}..{d['BTN_Y1']}, "
          f"target {d['BTN_HIT_Y0']}..{d['BTN_HIT_Y1']} "
          f"({d['BTN_Y0'] - d['BTN_HIT_Y0']} px above the buttons)")
    pages = (d["LOOK_MAX"] + d["LOOK_ROWS"] - 1) // d["LOOK_ROWS"]
    print(f"  max looks   {d['LOOK_MAX']} ({pages} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
