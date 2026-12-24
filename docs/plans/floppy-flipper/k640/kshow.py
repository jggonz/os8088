#!/usr/bin/env python3
"""640K's ATTRACT SHOW as data: its lamps' groups (ATTRACT.md; FLIPPER-SPEC 64.1, 64.7).

    python3 docs/plans/floppy-flipper/k640/kshow.py          # print it

The kinds, the search for the phases and the bytes are ../sim/ffattract.py's, which
Event Horizon's come from. A lamp's number is the table's own (apps/flipper/ffk640a.inc
FFKL_*); from 64 (FFKA_CHIP) it is a chip of the memory board. The cards' level lamps are in
no group: the leg sets them, with the look (apps/flipper/ffk640t.inc).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sim"))
import ffattract as A                                          # noqa: E402

INC = (HERE.parents[3] / "apps/flipper/ffk640a.inc").read_text()
L = {m[1]: int(m[2]) for m in re.finditer(r"^FFKL_(\w+)\s+equ\s+(\d+)", INC, re.M)}
CHIP, PAGES = 64, 5                                            # ffk640t.inc: FFKA_CHIP, ffka_pages


def rise(n):
    """Up one by one, down from the top: a thermometer."""
    up = [(1 << k) - 1 for k in range(n + 1)]
    return up + up[-2:0:-1]


def turned(steps, k):
    return steps[k:] + steps[:k]


def run(name, n):
    return [L[name] + i for i in range(n)]


def groups():
    out = [("WANT", 4, run("WANT", 5), A.masks("bounce", 5), "one light sweeps the five slots and back"),
           ("OP", 4, run("OP", 5), A.masks("fill", 5), "NOP up to HLT, then out: a program running")]
    for r in range(3):                                         # (the rows a third of a turn apart)
        out.append(("CHIPS %d" % r, 4, [CHIP + 8 * r + i for i in range(8)], turned(A.masks("fill", 8), (-5 * r) % 16),
                    "a row counts up as a memory test does, then empties"))
    out += [("PROG", 8, run("PROG", 5), A.masks("chase", 5), "one lit, going down the list"),
            ("PARTS", 8, run("PARTS", 9), A.masks("fill", 9), "fill, then empty"),
            ("HEAT", 8, run("HEAT", 7), rise(7), "climbs, then falls"),
            ("DRIVE", 8, [L["DRIVE"], L["DRIVEIN"]], A.masks("blink", 2), "a drive that reads"),
            ("REST", 16, [L["SIGN"], L["EXTRA"], L["SAVE"], L["BOOT"]], A.masks("chase", 4), "the sign, extra, save and boot take turns")]
    gs = [dict(name=n, period=p, phase=0, lamps=ls, steps=st, why=w) for n, p, ls, st, w in out]
    A.choose_phases(gs)
    # paid (first set, as attract begins) the cheapest first: lamps changed an image
    for rank, g in enumerate(sorted(gs, key=lambda g: (sum(A.changes(g["steps"])) / len(g["steps"]) / g["period"], len(g["lamps"])))):
        g["pay"] = rank + 1
    want = set(range(L["WANT"], L["FAN"])) | set(range(CHIP, CHIP + 24))
    assert sorted(x for g in gs for x in g["lamps"]) == sorted(want), "a lamp in no group, or in two"
    return gs


def chunk():
    """FFC_ATTRACT: the show, then the count of its pages, which are the table's own (FFAP_OWN)."""
    return A.compile_chunk(groups()) + bytes([0x80 | PAGES])


if __name__ == "__main__":
    gs = groups()
    tl = A.timeline(gs, 16 * 9 * 5 * 4)
    print("%d groups, %d bytes; lamps changed on one image: at most %d, %.2f on average" % (
        len(gs), len(chunk()), max(map(len, tl)), sum(map(len, tl)) / len(tl)))
    for g in sorted(gs, key=lambda g: g["pay"]):
        print("  pay %2d  %-8s period %2d phase %2d  %2d steps  lamps %d to %d: %s" % (
            g["pay"], g["name"], g["period"], g["phase"], len(g["steps"]), min(g["lamps"]), max(g["lamps"]), g["why"]))
