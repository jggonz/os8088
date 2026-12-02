#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_feedback.py - qa1: time to FIRST VISIBLE feedback on the 4.77 MHz
VGA XT (brief 10: "near 100 ms"), separately from the full repaint.

For each input the key's make code is sent alone and the guest is advanced in
20 ms steps (MartyPC cycles); at each step the framebuffer is grabbed. "seen"
is the first step at which any pixel of the window changed; "done" is when
the package is idle again. The pointer is parked on the dock."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_fx import grab, changed  # noqa

rep = {}
STEP = 0.02


def measure(D, name, key, limit=12.0, mod=None):
    m = D.m
    D.mo.to(620, 470)
    D.drain()
    guest(m, 0.5)
    base = grab(D)
    if mod:
        m.key(mod, down=True, up=False)
        guest(m, 0.12)
    m.key(key)                  # a tap: make and break (a held key would repeat)
    if mod:
        m.key(mod, down=False, up=True)
    t, seen = 0.0, None
    while t < limit:
        guest(m, STEP)
        t += STEP
        if seen is None and changed(grab(D)[20:454], base[20:454]).any():
            seen = round(t, 2)
        if seen is not None and D.idle():
            break
    rep[name] = dict(seen_s=seen, done_s=round(t, 2))
    print("%-36s first visible %s s, idle at %.2f s" % (name, seen, t), flush=True)


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    measure(D, "Welcome Tab (focus moves)", "Tab")
    for _ in range(6):
        if D.focus()[0] == A_NEW:
            break
        D.key("Tab", 0.2)
    measure(D, "Welcome Enter -> space selector", "Enter", limit=20)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    measure(D, "space Right (selection moves)", "ArrowRight")
    measure(D, "space PgDn (page 2)", "PageDown")
    measure(D, "space PgUp (page 1)", "PageUp")
    D.key("ArrowRight", 0.2); D.key("ArrowRight", 0.2)     # London
    measure(D, "Enter -> tree selector", "Enter", limit=20)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    measure(D, "tree Right", "ArrowRight")
    D.key("ArrowLeft", 0.2)
    measure(D, "Enter -> editor (load)", "Enter", limit=40)
    D.wait_scr(S_EDIT, "editor", 120); D.drain(180)
    measure(D, "editor Tab (focus moves)", "Tab")
    D.click(A_CELL, 0)                                   # Bauble picked, the focus on its cell
    D.key("Enter")                                       # Enter on the cell: the cursor goes to the tree
    rep["cursor"] = (D.word("_xu_kcur"), D.word("_xu_kx"), D.word("_xu_ky"))
    measure(D, "cursor Right 1 px (preview follows)", "ArrowRight")
    measure(D, "cursor Down 1 px", "ArrowDown")
    measure(D, "Enter: place at the cursor", "Enter")
    measure(D, "Esc: drop the tool", "Escape")
    measure(D, "Ctrl+Z (undo the bauble)", "KeyZ", mod="ControlLeft")
    measure(D, "F1 Help", "F1", limit=20)
    measure(D, "Esc closes Help", "Escape", limit=20)
    measure(D, "F full screen", "KeyF", limit=20)
    measure(D, "Esc back to the window", "Escape", limit=20)
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-feedback.json"), "w"), indent=1)
