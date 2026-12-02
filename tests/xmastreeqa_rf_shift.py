#!/usr/bin/env python3
"""xmastreeqa_rf_shift.py - MANUAL PROBE - not a gate. Final pass: since
qa2-16 the 8-px step uses the Shift state REMEMBERED from before the arrow
(sampled each tick while no arrow is down). How long must Shift be down
before the arrow for the 8-px step? MartyPC 83-key XT, the keyboard cursor
in the room (London + Classic Fir, Room tab, Tab, Enter on the Gift box):
Shift make, wait H guest s, an arrow tap, 0.3 s, Shift break; H from 0.02
to 0.30 s, Left and Right alternately, three times each."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-shift.json")
rep = {"rows": []}
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.click(A_TAB, 1); D.key("Tab"); D.key("Enter")
    cur = lambda: (D.word("_xu_kx"), D.word("_xu_ky"))  # noqa: E731
    for h in (0.02, 0.05, 0.08, 0.11, 0.15, 0.20, 0.30):
        res = []
        for k in range(3):
            key = "ArrowLeft" if k % 2 == 0 else "ArrowRight"
            a = cur()
            m.key("ShiftLeft", down=True, up=False); guest(m, h)
            m.key(key); guest(m, 0.3)
            m.key("ShiftLeft", down=False, up=True); guest(m, 0.3); D.drain()
            b = cur()
            res.append(abs(b[0] - a[0]))
        rep["rows"].append(dict(hold_s=h, steps=res))
        print("Shift held %.2f s before the arrow: steps %s" % (h, res), flush=True)
json.dump(rep, open(OUT, "w"), indent=1)
