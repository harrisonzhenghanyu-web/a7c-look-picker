#!/usr/bin/env python3
"""Static layout check for the V3 panel.

The interaction rules are only safe if every drawn control and its hit zone
agree, and if nothing overlaps. That is hard to eyeball, so this parses the
geometry straight out of src/look_menu.h and asserts the invariants.

The panel sits on the left; the strength bar floats over the live view, so
the two are checked as separate areas.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HEADER = Path(__file__).resolve().parent.parent / "src" / "look_menu.h"


def parse_defines(text: str) -> dict:
    out = {}
    for m in re.finditer(r"#define\s+(\w+)\s+(\([^)]*\)|[-0-9]+)", text):
        name, raw = m.group(1), m.group(2)
        if raw.startswith("("):
            expr = raw[1:-1]
            try:
                out[name] = eval(expr, {}, dict(out))
                continue
            except Exception:
                continue
        try:
            out[name] = int(raw)
        except ValueError:
            continue
    return out


def main() -> int:
    d = parse_defines(HEADER.read_text(encoding="utf-8"))
    need = ["RAIL_X0", "RAIL_X1", "INNER_X0", "INNER_X1", "EDGE_X", "LIST_Y0",
            "ROW_STEP", "ROW_H", "PREV_Y0", "PREV_Y1", "PAGER_DIV_Y",
            "NEXT_Y0", "NEXT_Y1",
            "TOGGLE_Y0", "TOGGLE_Y1", "MINUS_X0", "MINUS_X1", "PLUS_X0",
            "PLUS_X1", "TRACK_X0", "TRACK_X1", "TRACK_Y0", "TRACK_Y1",
            "TRACK_SEGS", "SEG_H", "STR_BAR_X0", "STR_BAR_X1", "STR_BAR_Y0",
            "STR_BAR_Y1", "LOOK_ROWS", "LOOK_MAX", "CLOSE_X0", "CLOSE_X1",
            "CLOSE_Y0", "CLOSE_Y1", "CLOSE_TEXT_X", "CLOSE_TEXT_W",
            "CLOSE_HIT_X0", "CLOSE_HIT_X1", "CLOSE_HIT_Y0", "CLOSE_HIT_Y1",
            "TITLE_W", "CUR_Y0", "MINUS_HIT_X0", "MINUS_HIT_X1", "TRACK_HIT_X0",
            "TRACK_HIT_X1", "PLUS_HIT_X0", "PLUS_HIT_X1",
            "TOGGLE_X0", "TOGGLE_X1", "TOGGLE_HIT_Y0", "TOGGLE_HIT_Y1",
            "NEXT_HIT_Y1", "ROW_X0", "ROW_X1"]
    missing = [n for n in need if n not in d]
    if missing:
        print("missing defines:", missing)
        return 2

    errors = []

    # the panel
    if d["RAIL_X0"] != 0:
        errors.append(f"the panel starts at {d['RAIL_X0']}, not at the frame edge")
    if d["RAIL_X1"] > 640 * 0.40:
        errors.append(f"the panel covers {d['RAIL_X1'] * 100 // 640}% of the frame")
    if d["INNER_X0"] <= d["RAIL_X0"] or d["INNER_X1"] >= d["RAIL_X1"]:
        errors.append("panel padding is inverted")
    if d["EDGE_X"] != d["RAIL_X1"] - 1:
        errors.append("the seam must sit on the panel edge")

    bands = [
        ("close", d["CLOSE_Y0"], d["CLOSE_Y1"]),
        ("list", d["LIST_Y0"], d["LIST_Y0"] + d["LOOK_ROWS"] * d["ROW_STEP"]),
        ("prev", d["PREV_Y0"], d["PREV_Y1"]),
        ("next", d["NEXT_Y0"], d["NEXT_Y1"]),
        ("toggle", d["TOGGLE_Y0"], d["TOGGLE_Y1"]),
    ]
    for i in range(len(bands) - 1):
        name_a, a0, a1 = bands[i]
        name_b, b0, b1 = bands[i + 1]
        if a1 > b0:
            errors.append(f"{name_a} ({a0}-{a1}) overlaps {name_b} ({b0}-{b1})")
    for name, y0, y1 in bands:
        if y1 > 480:
            errors.append(f"{name} runs past the bottom of the frame ({y1} > 480)")
        if y0 < 0:
            errors.append(f"{name} starts above the frame")

    list_end = d["LIST_Y0"] + d["LOOK_ROWS"] * d["ROW_STEP"]
    if d["PREV_Y0"] < list_end:
        errors.append("the pager overlaps the list")
    if d["PREV_Y0"] - list_end > 12:
        errors.append("the pager drifts away from the list")
    if d["ROW_STEP"] - d["ROW_H"] < 2:
        errors.append("row height leaves no gap between rows")
    if d["ROW_H"] < 40:
        errors.append(f"rows are {d['ROW_H']} px tall, too small for a finger")
    if d["NEXT_Y0"] - d["PREV_Y1"] < 8:
        errors.append("the two pager buttons need a visible gap between them")
    if abs(d["PAGER_DIV_Y"] * 2 - (d["PREV_Y1"] + d["NEXT_Y0"])) > 1:
        errors.append("the pager separator must sit in the middle of the gap")
    if d["CLOSE_X1"] > d["INNER_X1"] or d["CLOSE_X0"] < d["INNER_X0"]:
        errors.append("the close button leaves the padded area")
    if (d["CLOSE_TEXT_X"] < d["CLOSE_X0"] or
            d["CLOSE_TEXT_X"] + d["CLOSE_TEXT_W"] > d["CLOSE_X1"]):
        errors.append("the close label does not fit into the close button")
    if d["CLOSE_HIT_X1"] > d["RAIL_X1"] or d["CLOSE_HIT_X0"] < d["RAIL_X0"]:
        errors.append("the close target leaves the panel")
    if d["CLOSE_X0"] < d["INNER_X0"] + d["TITLE_W"]:
        errors.append("the close button overlaps the title")
    if d["CLOSE_HIT_Y1"] > d["CUR_Y0"]:
        errors.append("the close target reaches the current selection line")
    if d["CLOSE_HIT_Y0"] > d["CLOSE_Y0"] or d["CLOSE_HIT_Y1"] < d["CLOSE_Y1"]:
        errors.append("the close target does not cover the close button")
    if d["CLOSE_HIT_Y1"] > 480:
        errors.append("the close target runs past the bottom of the frame")
    if d["ROW_X0"] < d["RAIL_X0"] or d["ROW_X1"] > d["RAIL_X1"]:
        errors.append("the row background leaves the panel")
    if d["ROW_X1"] - d["ROW_X0"] < 180:
        errors.append("the row plate is too narrow for the look names")

    # the floating strength bar
    if d["STR_BAR_X0"] < d["RAIL_X1"]:
        errors.append("the strength bar overlaps the panel")
    if d["STR_BAR_X1"] > 640 or d["STR_BAR_Y1"] > 480:
        errors.append("the strength bar runs past the frame")
    if d["TRACK_X0"] <= d["MINUS_X1"] or d["TRACK_X1"] >= d["PLUS_X0"]:
        errors.append("the slider track overlaps the minus/plus buttons")
    if (d["TRACK_X1"] - d["TRACK_X0"]) % d["TRACK_SEGS"]:
        errors.append("the track is not divisible into equal segments")
    if d["TRACK_X0"] - d["MINUS_X1"] != d["PLUS_X0"] - d["TRACK_X1"]:
        errors.append("minus and plus margins are not symmetric")
    if d["MINUS_X1"] - d["MINUS_X0"] < 24 or d["PLUS_X1"] - d["PLUS_X0"] < 24:
        errors.append("the minus/plus buttons are too small for a finger")
    if d["TRACK_Y0"] < d["STR_BAR_Y0"] or d["TRACK_Y1"] > d["STR_BAR_Y1"]:
        errors.append("the track leaves the strength bar")
    if d["MINUS_X0"] < d["STR_BAR_X0"] or d["PLUS_X1"] > d["STR_BAR_X1"]:
        errors.append("a strength button leaves the bar")
    if d["MINUS_HIT_X1"] > d["TRACK_HIT_X0"] or d["TRACK_HIT_X1"] > d["PLUS_HIT_X0"]:
        errors.append("two strength targets overlap")
    if d["MINUS_HIT_X0"] < d["STR_BAR_X0"] or d["PLUS_HIT_X1"] > 640:
        errors.append("a strength target leaves the frame")

    # the LOOK switch: a pill of its own, and the pager must not steal
    # its lower edge
    if d["TOGGLE_X0"] < d["INNER_X0"] or d["TOGGLE_X1"] > d["INNER_X1"]:
        errors.append("the LOOK switch leaves the padded area")
    if d["TOGGLE_HIT_Y0"] < d["NEXT_Y1"] - 2 or d["TOGGLE_HIT_Y1"] > 480:
        errors.append("the LOOK switch target is out of place")
    if d["NEXT_HIT_Y1"] > d["TOGGLE_HIT_Y0"]:
        errors.append("the pager and the LOOK switch fight over the same pixels")
    if d["TOGGLE_Y1"] - d["TOGGLE_Y0"] < 40:
        errors.append("the LOOK switch is too small for a finger")
    # the finger lands up to 30 px above the spot it was aimed at, so the
    # target has to be much taller than the drawn switch
    if d["TOGGLE_HIT_Y1"] - d["TOGGLE_HIT_Y0"] < 60:
        errors.append("the LOOK switch target is too thin for the finger error")
    if d["CLOSE_X1"] - d["CLOSE_X0"] < 80 or d["CLOSE_Y1"] - d["CLOSE_Y0"] < 32:
        errors.append("the close button is too small for a finger")
    if d["STR_BAR_Y1"] - d["STR_BAR_Y0"] < 48:
        errors.append("the strength bar is too thin for a finger")

    if errors:
        print("layout problems:")
        for e in errors:
            print("  -", e)
        return 1

    print("layout OK")
    print(f"  panel       x {d['RAIL_X0']}..{d['RAIL_X1']} "
          f"({d['RAIL_X1'] * 100 // 640}% of the frame)")
    print(f"  rows        {d['LOOK_ROWS']} visible, {d['ROW_H']} px tall, "
          f"step {d['ROW_STEP']} px, list {d['LIST_Y0']}.."
          f"{d['LIST_Y0'] + d['LOOK_ROWS'] * d['ROW_STEP']}")
    print(f"  pager       {d['PREV_Y0']}..{d['PREV_Y1']} / {d['NEXT_Y0']}..{d['NEXT_Y1']} "
          f"(gap {d['NEXT_Y0'] - d['PREV_Y1']} px, separator at {d['PAGER_DIV_Y']})")
    print(f"  toggle      {d['TOGGLE_Y0']}..{d['TOGGLE_Y1']}")
    print(f"  strength    bar {d['STR_BAR_X0']}..{d['STR_BAR_X1']} "
          f"x {d['STR_BAR_Y0']}..{d['STR_BAR_Y1']}, track {d['TRACK_X0']}..{d['TRACK_X1']} "
          f"({d['TRACK_SEGS']} segments of {(d['TRACK_X1'] - d['TRACK_X0']) // d['TRACK_SEGS']} px)")
    pages = (d["LOOK_MAX"] + d["LOOK_ROWS"] - 1) // d["LOOK_ROWS"]
    print(f"  max looks   {d['LOOK_MAX']} ({pages} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
