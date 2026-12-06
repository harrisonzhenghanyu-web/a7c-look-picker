#!/usr/bin/env python3
"""Verdict on the bottom three buttons from a recorded touch trace.

The bottom row (上页 / 下页 / 收起) is the only part of the panel that
could not be pressed on the body so far: V3.3 drew it at y 444..478 and
the body never reports a touch below y 441, so every press on those keys
was swallowed before the panel could see it. V3.5 draws the two page
bars at y 376..402 and 404..430, and the V3.5 retest confirmed all
three keys. V3.6 keeps that pager and moves the strength controls onto
a toolbar over the live view.

This tool turns the trace of the retest into one verdict, so a single
plug-in session answers the question instead of a photo.

    python tools/check_bottom_buttons.py                    # the saved trace
    python tools/check_bottom_buttons.py backup/touch-log-latest.txt
    python tools/check_bottom_buttons.py --body              # pull + judge
    python tools/check_bottom_buttons.py --selftest

The trace is written by the overlay (src/look_ui.c): one line per touch
event, and one "attach looks=N" line whenever the panel attaches. Each
boot appends its own segment, so the last segment is the newest session
- the retest. Only that segment is judged; the older ones are printed
for context.

Two readings of the same session:

  recorded  the zone the running code decided (the "z=" field). This is
            what the user actually got: a recorded PREV means the 上页
            key was reachable in that session.
  replayed  the zone the current geometry in src/look_menu.h would
            decide for the same press. The hit rules are shared with
            tools/replay_touch.py, so both tools see one geometry.

If the two disagree, the session did not run the current geometry and
the verdict is inconclusive - a trace from an older build cannot answer
the question. A trace that predates V3.4 is reported as such instead of
being judged against a layout it never ran.

The verdict is deliberately strict:

  PASS           all three buttons were hit at least once in the newest
                 session, that session ran the current geometry, no press
                 was reported below y 441 (the body does not report
                 there - a press there would mean the old root cause was
                 wrong), and the button target does not take the
                 strength track above it.
  INCONCLUSIVE   the newest session did not run the current geometry.
  FAIL           one of the three keys was never hit, or one of the two
                 body facts is violated.

Every line of the verdict says which number it is based on, so a FAIL can
be acted on without reading the raw trace again.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from replay_touch import hit, read_defines  # noqa: E402

ZONE = {0: "NONE", 1: "ROW", 2: "PREV", 3: "NEXT", 4: "TRACK",
        5: "MINUS", 6: "PLUS", 7: "TOGGLE", 8: "CLOSE"}
BOTTOM = (2, 3, 8)          # PREV / NEXT / CLOSE
BOTTOM_NAME = {2: "上页", 3: "下页", 8: "收起"}

# The body facts this tool checks against (see docs/04-verified.md 7.14.5).
TOUCH_MAX_Y = 441
# The slider lives over the live view in V3.6 (x 420..520, y 384..414)
# and is read from the geometry, not from a constant here: a press on
# it must be the slider, never one of the pager bars.
# The lowest x the body has ever reported. Below that the panel is
# untested, so a hit there would be a surprise, not a failure.
LOWEST_X_SEEN = 37
# A session that ran another build disagrees with the current geometry.
#
# The disagreement that matters is a press that landed on one control and
# is now on a DIFFERENT control ("sharp"). A press that was swallowed -
# the first one after the panel opens, which the body drops - reads as
# "no control" on both sides and is only noise: it says nothing about
# which build ran.
#
# The old builds disagree sharply on 43-52% of their presses (measured on
# the three recorded sessions), while a session of the current build
# disagrees on none. The threshold is therefore low and absolute: two
# presses landing on different controls are already proof of another
# build, one is not enough to throw a session away.
SHARP_LIMIT = 2


def parse(path: Path) -> list[list[str]]:
    """Split the trace into boot sessions (one per "attach looks=" line)."""
    sessions: list[list[str]] = []
    current: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("attach ") and current:
            sessions.append(current)
            current = []
        current.append(line)
    if current:
        sessions.append(current)
    return [s for s in sessions if any(" z0=" in l for l in s)]


def presses(session: list[str]) -> list[dict]:
    """The press events (state 5) of one session, with their zone."""
    out = []
    for line in session:
        if " z0=" not in line or not line.startswith("s=5 "):
            continue
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        try:
            out.append({"x": int(d["x"]), "y": int(d["y"]),
                        "z": int(d["z"]), "sel": int(d.get("sel", 0)),
                        "str": int(d.get("str", 0))})
        except (KeyError, ValueError):
            continue
    return out


def histogram(ps: list[dict]) -> dict[int, int]:
    hist: dict[int, int] = {}
    for p in ps:
        hist[p["z"]] = hist.get(p["z"], 0) + 1
    return hist


def verdict(session: list[str], g: dict) -> tuple[str, list[str]]:
    """Judge one session. Returns (state, lines of the report)."""
    ps = presses(session)
    lines: list[str] = []
    lines.append("presses in this session: %d" % len(ps))
    if not ps:
        return "INCONCLUSIVE", lines + ["  no press events in this session"]

    lines.append("  x %d..%d, y %d..%d"
                 % (min(p["x"] for p in ps), max(p["x"] for p in ps),
                    min(p["y"] for p in ps), max(p["y"] for p in ps)))
    lines.append("  zone histogram (as recorded by the running code): %s"
                 % ", ".join("%s=%d" % (ZONE.get(z, z), n)
                             for z, n in sorted(histogram(ps).items())))

    # the same presses under the current geometry
    for p in ps:
        p["now"] = hit(g, p["x"], p["y"])
    mismatch = [p for p in ps if p["now"] != ZONE.get(p["z"], "")]
    sharp = [p for p in ps
             if ZONE.get(p["z"], "") != "NONE" and p["now"] != ZONE.get(p["z"], "")]
    lines.append("  presses whose zone changes under the current "
                 "geometry: %d of %d" % (len(mismatch), len(ps)))
    lines.append("  of those, %d landed on one control and are now on a "
                 "different one" % len(sharp))

    # 1. the three buttons, as the running code saw them
    missed = []
    for z in BOTTOM:
        got = [p for p in ps if p["z"] == z]
        if got:
            lines.append("  %s: %d hit(s), first at (%d,%d)"
                         % (BOTTOM_NAME[z], len(got), got[0]["x"], got[0]["y"]))
        else:
            lines.append("  %s: 0 hits  <-- the button was never reached"
                         % BOTTOM_NAME[z])
            missed.append(BOTTOM_NAME[z])

    # a session of another build cannot answer the question: the zones it
    # recorded come from a layout that is not the one on disk now
    if len(sharp) >= SHARP_LIMIT:
        return "INCONCLUSIVE", lines + [
            "  this session ran another build (%d presses landed on one "
            "control and are now on a different one), so it cannot answer "
            "the question about the bottom row" % len(sharp),
            "  reboot the body onto the current build and repeat the test"]

    ok = not missed

    # 2. the body must still not report below the touchable area
    below = [p for p in ps if p["y"] > TOUCH_MAX_Y]
    if below:
        lines.append("  %d press(es) reported below y %d (max y %d) "
                     "<-- the body does report there, so the old root "
                     "cause was wrong" % (len(below), TOUCH_MAX_Y,
                                          max(p["y"] for p in below)))
        ok = False
    else:
        lines.append("  no press below y %d, as expected" % TOUCH_MAX_Y)

    # 3. the button target must not steal the track
    stolen = [p for p in ps
              if g["TRACK_X0"] <= p["x"] < g["TRACK_X1"]
              and g["TRACK_Y0"] <= p["y"] < g["TRACK_Y1"]
              and p["now"] in BOTTOM]
    if stolen:
        lines.append("  %d press(es) on the track (x %d..%d, y %d..%d) would be "
                     "taken by a bottom button  <-- the hit zone reaches "
                     "too far" % (len(stolen), g["TRACK_X0"], g["TRACK_X1"],
                                  g["TRACK_Y0"], g["TRACK_Y1"]))
        ok = False
    else:
        lines.append("  the track over the live view is not taken by a "
                     "bottom button")

    # 4. information: the untested left edge
    left = [p for p in ps if p["x"] < LOWEST_X_SEEN]
    if left:
        lines.append("  left edge: %d press(es) below x %d were reported "
                     "(the lowest x ever seen), so the glass answers there"
                     % (len(left), LOWEST_X_SEEN))
    else:
        lines.append("  left edge: no press below x %d was reported. If you "
                     "pressed the left edge of the screen and nothing came "
                     "back, that strip is dead - the 上页 key would then be "
                     "unreachable on its left half." % LOWEST_X_SEEN)
    lines.append("  lowest x in this session: %d"
                 % min(p["x"] for p in ps))

    # 5. information: presses in the button band that hit nothing
    band = [p for p in ps if p["y"] >= g["PREV_Y0"] and p["now"] == "NONE"]
    if band:
        lines.append("  note: %d press(es) in the pager band hit nothing "
                     "(the gap before the close button)" % len(band))

    return ("PASS" if ok else "FAIL"), lines


def selftest() -> int:
    """Synthetic traces: one that passes, one that fails, one stale."""
    g = read_defines(ROOT / "src" / "look_menu.h")

    good = ["attach looks=18"]
    for x, y, z in ((36, 390, 2), (100, 417, 3), (180, 390, 8),
                    (450, 390, 4), (36, 120, 1)):
        good.append("s=5 x=%d y=%d z0=0 z=%d sel=1 str=10 n=18" % (x, y, z))
    state, lines = verdict(good, g)
    print("synthetic PASS case: %s" % state)
    for l in lines:
        print("   ", l)
    if state != "PASS":
        print("selftest FAILED: the good trace must pass")
        return 1

    bad = ["attach looks=18"]
    for x, y, z in ((36, 390, 2), (100, 417, 3), (36, 120, 1)):
        bad.append("s=5 x=%d y=%d z0=0 z=%d sel=1 str=10 n=18" % (x, y, z))
    state, _ = verdict(bad, g)
    print("synthetic FAIL case: %s" % state)
    if state != "FAIL":
        print("selftest FAILED: a trace without a 收起 hit must not pass")
        return 1

    # a trace from the old build: the zones do not match the current
    # geometry, so it must not be judged as a failure of the new one
    stale = ["attach looks=18"]
    for x, y, z in ((36, 414, 2), (168, 370, 8), (110, 349, 0),
                    (100, 410, 3), (36, 120, 1)):
        stale.append("s=5 x=%d y=%d z0=0 z=%d sel=1 str=10 n=18" % (x, y, z))
    state, lines = verdict(stale, g)
    print("synthetic stale-build case: %s" % state)
    for l in lines:
        print("   ", l)
    if state != "INCONCLUSIVE":
        print("selftest FAILED: a trace of an older build must be "
              "inconclusive, not a verdict")
        return 1

    # a session of the current build in which the first press was
    # swallowed (the body drops it, so it reads as "no control"): that
    # must not be mistaken for another build
    swallowed = ["attach looks=18"]
    for x, y, z in ((36, 390, 2), (100, 417, 3), (180, 390, 8),
                    (450, 390, 4), (36, 120, 1)):
        swallowed.append("s=5 x=%d y=%d z0=0 z=%d sel=1 str=10 n=18"
                         % (x, y, z))
    swallowed.append("s=5 x=36 y=114 z0=0 z=0 sel=1 str=10 n=18")
    state, lines = verdict(swallowed, g)
    print("synthetic swallowed-press case: %s" % state)
    if state != "PASS":
        print("selftest FAILED: a swallowed press must not make the session "
              "look like another build")
        return 1

    print("selftest OK")
    return 0


def pull_from_body() -> Path | None:
    """Read the trace off the body and save it next to the other copies.

    The body leaves USB as soon as the service session ends, so this has
    to be the only thing that touches the camera in a session: pull,
    save, and judge - all in one go.
    """
    from io import BytesIO
    out = ROOT / "backup"
    out.mkdir(parents=True, exist_ok=True)
    keep = out / "touch-log-latest.txt"
    box: dict = {}

    def complete(camera):
        buf = BytesIO()
        try:
            camera.readFile("/setting/zvc/v3/touch.log", buf)
        except Exception as exc:  # noqa: BLE001
            box["error"] = "%s: %s" % (type(exc).__name__, exc)
            return
        keep.write_bytes(buf.getvalue())
        box["ok"] = True

    try:
        import deploy_tolerant as dt
        dt.install_tolerant()
        from pmca.commands.usb import senserShellCommand
        senserShellCommand(driverName="libusb", complete=complete)
    except Exception as exc:  # noqa: BLE001
        print("camera session failed: %s: %s" % (type(exc).__name__, exc))
        return None

    if not box.get("ok"):
        print("cannot read the trace: %s" % box.get("error", "unknown"))
        return None
    print("pulled %d B -> %s" % (keep.stat().st_size, keep))
    return keep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace", nargs="?",
                    default=str(ROOT / "backup" / "touch-log-latest.txt"),
                    help="touch trace to judge")
    ap.add_argument("--selftest", action="store_true",
                    help="check the tool itself with synthetic traces")
    ap.add_argument("--body", action="store_true",
                    help="pull the trace off the body first, then judge it "
                         "(one camera session: the body leaves USB when the "
                         "session ends, so pull and judge in one go)")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    path = Path(args.trace)
    if args.body:
        path = pull_from_body()
        if path is None:
            return 2
    if not path.exists():
        print("no trace at %s" % path)
        return 2

    g = read_defines(ROOT / "src" / "look_menu.h")
    sessions = parse(path)
    if not sessions:
        print("no session with touch events in %s" % path)
        return 2

    print("geometry : %s" % (ROOT / "src" / "look_menu.h"))
    print("           上页 y %d..%d, 下页 y %d..%d, 收起 x %d..%d"
          % (g["PREV_Y0"], g["PREV_Y1"], g["NEXT_Y0"], g["NEXT_Y1"],
             g["CLOSE_X0"], g["CLOSE_X1"]))
    print("trace    : %s" % path)
    print("sessions : %d (the last one is judged)" % len(sessions))
    for i, s in enumerate(sessions):
        print("  session %d: %d presses" % (i, len(presses(s))))

    print("")
    print("=== newest session ===")
    state, lines = verdict(sessions[-1], g)
    for l in lines:
        print("   ", l)

    print("")
    print("VERDICT: %s" % state)
    if state == "FAIL":
        print("the bottom row is still not fully usable - see the lines "
              "marked <-- above")
    elif state == "INCONCLUSIVE":
        print("this trace cannot answer the question - see the lines above")
    return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}[state]


if __name__ == "__main__":
    sys.exit(main())
