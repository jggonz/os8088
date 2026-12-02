#!/usr/bin/env python3
"""xmastreeqa_rf_shift2.py - MANUAL PROBE - not a gate. Final pass: a Shift
pressed while the previous key's repaint is still running. A selected gift
(London + Classic Fir, placed by Enter at the cursor, Esc, clicked): Right
(a 1-px nudge), then after a gap G guest s Shift down, 0.10 s, Left tap,
0.3 s, Shift up; the Left step is read from the scene (8 expected). G from
0.05 to 0.8 s, three times each; the package's queue length is read at the
moment Shift goes down."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-shift2.json")
rep = {"rows": []}
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.click(A_TAB, 1); D.key("Tab"); D.key("Enter")
    for _ in range(6):
        D.key("ArrowDown", 0.15)
    D.key("Enter"); D.drain(); D.key("Escape"); D.drain()
    it = D.scene()["items"][-1]
    D.click_at(*item_centre(D, it)); D.drain()
    D.mo.to(600, 460); guest(m, 0.5); D.drain()
    xs = lambda: [i for i in D.scene()["items"] if i["slot"] == it["slot"]][0]["x"]  # noqa: E731
    for g in (0.05, 0.15, 0.3, 0.5, 0.8):
        res = []
        for _ in range(3):
            D.drain(); guest(m, 0.5)
            m.key("ArrowRight"); guest(m, g)
            qn = D.word("_xt_qn")
            a = xs()
            m.key("ShiftLeft", down=True, up=False); guest(m, 0.10)
            m.key("ArrowLeft"); guest(m, 0.3)
            m.key("ShiftLeft", down=False, up=True); guest(m, 0.3); D.drain()
            res.append((a - xs(), qn))
        rep["rows"].append(dict(gap_s=g, step_and_qn=res))
        print("gap %.2f s after a Right nudge, Shift held 0.10 s: Left steps (step, qn at Shift) %s" % (g, res), flush=True)
json.dump(rep, open(OUT, "w"), indent=1)
