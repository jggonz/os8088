#!/usr/bin/env python3
"""A line that says it is in the middle is, on every table (FLIPPER-SPEC 106). Host only.

    python3 tests/flipper/ffmid.py

The rule is tools/ffdmd.py's middle(). Held to it here: the engine's rows (ffabi.inc), every line of Event Horizon's
words at every length its figures can have, and every page of 640K and ESCAPEMENT as tools/ffpages.py packs and draws
it: as many dots free on one side as on the other but for one, and a page with a score has the frame's rows. A table
that is added is added to TABLES. What the guest draws is held to the same drawing by the displays' rows.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
import ffdmd               # noqa: E402
import ffpages             # noqa: E402
import fftable as T        # noqa: E402

PLAN = ROOT / "docs/plans/floppy-flipper"
TABLES = {"640K": PLAN / "k640/clips/kscenes.json", "ESCAPEMENT": PLAN / "esc/clips/escenes.json"}
bad = []


def sides(rows):
    xs = [x for r in rows for x, v in enumerate(r) if v]
    return min(xs), 63 - max(xs)


def main():
    for n, w in (("YSCORE", ffdmd.Y_SCORE), ("YTOP", ffdmd.Y_TOP), ("YRULE", ffdmd.Y_RULE), ("YA", ffdmd.Y_A), ("YB", ffdmd.Y_B), ("YBAR", ffdmd.Y_CLOCK)):
        if T.A["FFW_" + n] != w:
            bad.append("ffabi.inc's FFW_%s is %d, the frame's %d" % (n, T.A["FFW_" + n], w))
    n = 0
    for pitch, most in ((4, 16), (6, 10)):
        for k in range(1, most + 1):                      # (letters that fill their cells: a glyph's own gaps are not the line's)
            x = ffpages.place(k, pitch == 6, "center", None)
            n += 1
            if x % 2 or abs(x - (64 - x - (pitch * k - 1))) > 1:
                bad.append("%d letters of %d dots begin at %d" % (k, pitch, x))
    # the engine's lines: H is a whole cell wide in both sizes
    for k in range(1, 17):
        for big in (False, True):
            if big and k > 9:                             # (ten, from 10,000,000 up, are known: a dot and a half)
                continue
            d = ffdmd.page("H" * k if big else "", "" if big else "H" * k)
            y = ffdmd.Y_SCORE if big else ffdmd.Y_A
            l, r = sides(d[y:y + (7 if big else 5)])
            n += 1
            if abs(l - r) > 1:
                bad.append("the engine's line of %d%s: %d and %d" % (k, " big" if big else "", l, r))
    for a, b in T.OBJECTIVES + [q for _, ls, _ in T.MESSAGES.values() for q in ls] + [T.WARNING]:
        for s in (a, b):
            n += 1
            if s and T.text_line(s)[:1] == b" ":
                bad.append("%r: the table file places it" % s)
    pages = 0
    for name, path in TABLES.items():
        for p in json.loads(path.read_text())["pages"]:
            pages += 1
            t = [e for e in p["elements"] if e["op"] == "text"]
            box = [e for e in p["elements"] if e["op"] == "box" and (e["w"], e["h"]) == (60, 1)]
            head = [e for e in t if e["font"] == "5x7" and re.fullmatch(r"{(SCORE|TOTAL)}", e["s"])]
            if head and box:
                n += 1
                rows = {e["y"] for e in t if e["font"] == "3x5"} - {ffdmd.Y_B + 1, 18}      # (HEAT, beside its bar; a picture's second line)
                bars = {e["y"] for e in p["elements"] if e["op"] == "bar" and e["h"] == 1}
                if head[0]["y"] != ffdmd.Y_SCORE or box[0]["y"] != ffdmd.Y_RULE or rows - {ffdmd.Y_A, ffdmd.Y_B} or bars - {ffdmd.Y_CLOCK}:
                    bad.append("%s's page %s: score %d, rule %d, words %s, bar %s" % (name, p["name"], head[0]["y"], box[0]["y"], sorted(rows), sorted(bars)))
            for e in t:                                    # (a line by hand that could say it is in the middle)
                if e.get("align") == "center" and e["x"] is not None:
                    bad.append("%s's page %s places %r at %d itself" % (name, p["name"], e["s"], e["x"]))
    ffpages.selfcheck()
    print("ffmid: %d lines and frames, %d pages of %s: %s" % (n, pages, " and ".join(TABLES), "every one in the middle" if not bad else "%d WRONG" % len(bad)))
    for b in bad:
        print("  " + b)
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
