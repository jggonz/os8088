#!/usr/bin/env python3
"""xmastreeqa_shift.py - MANUAL PROBE - not a gate (xmastreeqa_ra_keys.py gates
the keyboard table). qa1-09: Shift+arrow on the 83-key XT keyboard.

London + Classic Fir; the Room tab, Tab to the palette, Enter on the Gift box
(the keyboard cursor appears in the room). Then Left, Shift+Left, Shift+Up,
Right, Up, each reported as the cursor's (x, y). Key path: the
Shift make code, 0.25 guest s (4+ ticks), the arrow's make and break (the
MartyPC 83-key keyboard: the keypad arrow scan codes), then Shift's break. NumLock is off (the BIOS default)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa1_lib import *  # noqa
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
        if sh:                          # Shift held 0.25 guest s (4+ ticks) BEFORE the arrow
            m = D.m
            m.key("ShiftLeft", down=True, up=False)
            guest(m, 0.25)
            m.pause(); fl = bytes(m.read(0x417, 1))[0]; m.run()
            m.key(name)
            guest(m, 0.3)
            m.key("ShiftLeft", down=False, up=True)
            guest(m, 0.3)
            D.drain()
            print("   BIOS shift flags 0040:0017 while Shift was down: %02X (NumLock %s)" % (fl, "on" if fl & 0x20 else "off"))
        else:
            D.key(name)
        x1, y1 = D.word("_xu_kx"), D.word("_xu_ky")
        print("%s%-10s (%d,%d) -> (%d,%d)  moved %d,%d" % ("Shift+" if sh else "", name, x0, y0, x1, y1, x1 - x0, y1 - y0))
