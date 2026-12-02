#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_rb_chrome.py - round B, for ui2's round C: time from a click
that places an item until the window has finished redrawing, on the 4.77 MHz
VGA XT, measured paused (see xmastreeqa_rb_feedback.py for the clock).

Every placement here goes into an EMPTY room (Ctrl+Z after each), so each one
is the "first item" case: the toolbar's Undo / Clear Room turn on and the
status line changes, as well as the room. Bauble on the Classic Fir x3, gift
on the floor x3. The radio (panel, lower right) updates on its own clock; the
panel's last change is reported but the chrome figure is the toolbar and the
status bar."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rb-chrome.json")

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    guest(m, 3)
    tx, ty = D.tree_xy()
    gw, gh, cells = D.canopy()
    spots = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh * 0.6))
    for i, c in enumerate([spots[0], spots[40], spots[80]]):
        if D.tool() != 1:
            D.pick(1)
        x, y = D.disp(tx + c[0] * 4 + 2, ty + c[1] * 4 + 2)
        r = F.click(D, "first bauble #%d" % (i + 1), x, y)
        r["n"] = D.scene()["n"]
        D.chord("ControlLeft", "KeyZ"); D.drain(180)
    for i, fx in enumerate((60, 330, 390)):
        if D.tool() != 20:
            D.pick(20)
        x, y = D.disp(fx, 300)
        r = F.click(D, "first gift #%d" % (i + 1), x, y)
        r["n"] = D.scene()["n"]
        D.chord("ControlLeft", "KeyZ"); D.drain(180)
    # the NEXT item: the room already holds one (Undo / Clear Room already on)
    if D.tool() != 20:
        D.pick(20)
    x, y = D.disp(100, 300)
    F.click(D, "seed gift (not counted)", x, y)
    for i, fx in enumerate((200, 330, 390)):
        x, y = D.disp(fx, 300)
        r = F.click(D, "next gift #%d" % (i + 1), x, y)
        r["n"] = D.scene()["n"]
    if D.tool() != 1:
        D.pick(1)
    for i, c in enumerate([spots[10], spots[50], spots[90]]):
        x, y = D.disp(tx + c[0] * 4 + 2, ty + c[1] * 4 + 2)
        r = F.click(D, "next bauble #%d" % (i + 1), x, y)
        r["n"] = D.scene()["n"]
json.dump(F.rep, open(OUT, "w"), indent=1, default=str)
for r in F.rep["runs"]:
    tb = [r["last"][k] for k in ("toolbar", "status") if r["last"][k] is not None]
    print("%-18s n=%s first %s  room-done %s  toolbar %s  status %s  panel %s  pkgDONE %s" % (
        r["name"], r.get("n"), r["first_ms"], r["last"]["room"], r["last"]["toolbar"], r["last"]["status"],
        r["last"]["panel"], r["pkg_done_ms"]))
