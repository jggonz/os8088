#!/usr/bin/env python3
"""xmastreeqa_shift.py - qa1-09: Shift+arrow on the 83-key XT keyboard.

London + Classic Fir; the Room tab, Tab to the palette, Enter on the Gift box
(the keyboard cursor appears in the room). Then Left, Shift+Left, Shift+Up,
Right, Up, each reported as the cursor's (x, y). Key path (QA.chord): the
Shift make code, ~0.1 guest s (2 ticks), the arrow's make and break, then
Shift's break. NumLock is off (the BIOS default)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

with session() as (ui, D):
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.click(A_TAB, 1)
    D.key("Tab")
    D.key("Enter")
    print("tool", D.tool(), "cursor", D.word("_xu_kcur"), D.word("_xu_kx"), D.word("_xu_ky"), "focus", D.focus())
    for name, sh in (("ArrowLeft", False), ("ArrowLeft", True), ("ArrowUp", True), ("ArrowRight", False), ("ArrowUp", False)):
        x0, y0 = D.word("_xu_kx"), D.word("_xu_ky")
        if sh:
            D.chord("ShiftLeft", name, settle=0.3)
        else:
            D.key(name)
        x1, y1 = D.word("_xu_kx"), D.word("_xu_ky")
        print("%s%-10s (%d,%d) -> (%d,%d)  moved %d,%d" % ("Shift+" if sh else "", name, x0, y0, x1, y1, x1 - x0, y1 - y0))
