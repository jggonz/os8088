#!/usr/bin/env python3
"""xmastreeqa_ra_q.py - qa1-06 at fix round A: Change Tree with ONE ornament on
the tree that remaps without loss must still ask (Remap / Remove / Cancel);
Remove then takes the ornament off; Undo restores it."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_edit import chg  # noqa

with session() as (ui, D):
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy()
    gw, gh, cells = D.canopy()
    c = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))[0]
    place(D, 1, tx + c[0] * 4 + 2, ty + c[1] * 4 + 1)
    D.key("Escape")
    q = chg(D, "Tree", 2, "Cancel")
    rep["q_tree_cancel"] = q
    check("qa1-06: Change Tree with one ornament that fits asks", q is not None, q)
    if D.scr() != S_EDIT:
        D.key("Escape"); D.wait_scr(S_EDIT, "back")
    check("...Cancel leaves the Classic Fir and the ornament", D.scene()["tree"] == 1 and D.scene()["n"] == 1,
          {k: D.scene()[k] for k in ("tree", "n")})
    q = chg(D, "Tree", 2, "Remove")
    sc = D.scene()
    check("qa1-06: Remove gives the Noble Fir bare (the explicit reset)", sc["tree"] == 2 and sc["n"] == 0, (q, sc["tree"], sc["n"]))
    D.chord("ControlLeft", "KeyZ"); D.drain(180)
    sc = D.scene()
    check("Undo restores the Classic Fir and the ornament", sc["tree"] == 1 and sc["n"] == 1, (sc["tree"], sc["n"]))
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-q.json"), "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
