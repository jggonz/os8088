#!/usr/bin/env python3
"""Floppy Flipper: A TICKED BOX OF THE OPTIONS CAN BE TAKEN OFF AGAIN.

Suite row flipper-boxes-cga (soak). os88ui.inc turns a box's state with an XOR of 1, so
the state must be 0 or 1; the page kept Fine scroll as its bit in the record, 2, and Five
balls and The arrows flip as 16 and 128, and a click made a 3 of the 2: still on. The
shipped engine, MartyPC: the page is opened with every box ticked, and each is clicked
off with the mouse, and on again; then the same by its key.

    python3 tests/flipper/ffbox.py [cga|herc|vga ...]
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import ffe1                # noqa: E402
import ffhs                # noqa: E402
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402

A = ffe1.T.A
BOXES = (("ffw_cball", "KeyB", A["FFS_RATE2"]), ("ffw_cfine", "KeyF", A["FFS_FINE"]),
         ("ffw_cball5", "KeyG", A["FFYO_BALL5"]), ("ffw_ckeys", "KeyK", A["FFYO_KEYS2"]))


def run(card):
    every = sum(b for _, _, b in BOXES)
    img = ffhs.disk(card, "EVENTHZN", every & ~A["FFS_FINE"])
    with os88ui.boot("build/os8088-360.img", apps=str(img), machine=ffe1.MACHINE[card], quick=True) as ui:
        r = ffhs.Run(ui, card, "EVENTHZN")
        g, m, sh = r.g, r.m, ffe1.syms("ffshell")
        kept = lambda: m.read(g.at("ff_sh") + A["FFSB_CFG"] + A["FFY_SET"], 1)[0]     # noqa: E731
        at = lambda n: m.lin(g.word(g.at("ff_wds")), 0) + sh[n]                       # noqa: E731
        m.run(); m.key("KeyO")
        for _ in range(10):
            M.guest_sleep(m, 1)
            if m.read(at("ffw_page"), 1)[0]:
                break
        print("==== %s: the options, every box ticked" % card)
        for how in ("clicked", "by its key"):
            for name, key, bit in BOXES:
                if card == "vga" and name == "ffw_cfine":           # (greyed there)
                    continue
                got = [kept()]
                for _ in range(2):
                    if how == "clicked":
                        x, y = struct.unpack("<2H", m.read(at(name), 4))
                        ui.mo.click(x + 6, y + 6)
                    else:
                        m.key(key)
                    M.guest_sleep(m, 1.5)
                    got.append(kept())
                r.say("%s %s: off, and on again" % (name[4:], how), [bool(v & bit) for v in got] == [True, False, True]
                      and all(v & ~bit == got[0] & ~bit for v in got), got)
        print("  %s: %s" % (card, "right" if not r.bad else "WRONG, %d" % r.bad))
        return not r.bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["cga"])
    ok = True
    for card in ap.parse_args().cards:
        ok = run(card) and ok
    sys.exit(0 if ok else 1)
