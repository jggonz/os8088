#!/usr/bin/env python3
"""xmastreeqa_rf_sel2.py - MANUAL PROBE - not a gate. Final pass: the
selector's DIRECT frames with the window half off the screen, and with a
window over part of it, on the 4.77 MHz VGA XT.

1. The app window is dragged down so its lower part is off the screen;
   Right x2 on the space selector: no pixel outside the window's on-screen
   rectangle may change (a direct draw must stay inside its visible region).
2. (A window OVER the cards cannot have the input on this window manager:
   a click on the app raises it first and keys go to the front window -
   xmastreeqa_rf_sel.py records that.)"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-sel2.json")
rep = F.rep

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    w = ui.window("Christmas Tree Decorator")
    D.mo.drag(200, w.y + 8, 200, w.y + 248, settle=3)   # the title bar 240 px down: the lower half off the screen
    guest(m, 3); D.drain(180)
    w = ui.window("Christmas Tree Decorator")
    rep["win_after_move"] = (w.x, w.y, w.w, w.h)
    vis = np.zeros((480, 640), dtype=bool)
    vis[w.y:min(480, w.y + w.h), w.x:min(640, w.x + w.w)] = True
    if w.y + w.h <= 480:
        print("the window did not go off the screen: %s" % (rep["win_after_move"],), flush=True)
    for i in range(2):
        m.pause(); a = F.fb(m); m.run()
        F.key(D, "half off screen Right #%d" % (i + 1), "ArrowRight")
        m.pause(); b = F.fb(m); m.run()
        d = (a != b).any(-1)
        d[440:480, 585:640] = False                  # the parked pointer
        out = int((d & ~vis).sum())
        rep.setdefault("outside_px", []).append(out)
        print("half off screen Right #%d: pixels changed OUTSIDE the window: %d" % (i + 1, out), flush=True)
    D.shot("vga-rf-sel-half-off-screen", box=(0, 0, 640, 480), evidence=True)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
