#!/usr/bin/env python3
"""xmastreeqa_ra_hidden.py - qa2-14 / XT_R_HIDDEN on the VGA XT: a wall item
whose whole box lies behind the tree's canopy is refused with "The tree would
hide that."; one whose box sticks out past the canopy is placed.

London + Classic Fir. The wreath is 56 x 48, pivot centre. A wall point is
chosen where all five test points of the rule (the box's corners and centre,
xt_item_hidden) are canopy cells of the tree (the tree's 4-px canopy grid read
from the guest), and a second one where the box's left half is off the tree."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-hidden.json")
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy()
    gw, gh, cells = D.canopy()
    cs = set(cells)
    grid = D.surface()
    dw, dh = 56, 48

    def canopy(lx, ly):
        return ((lx - tx) // 4, (ly - ty) // 4) in cs

    def hidden(x, y):
        x1, y1, x2, y2 = x - 28, y - 24, x - 28 + dw - 1, y - 24 + dh - 1
        return all(canopy(a, b) for a, b in ((x1, y1), (x2, y1), (x1, y2), (x2, y2), ((x1 + x2) // 2, (y1 + y2) // 2)))

    wall_hidden, wall_part = [], []
    for cy in range(0, 42):
        for cx in range(0, 56):
            if grid[cy][cx] != 1:
                continue
            x, y = cx * 8 + 4, cy * 8 + 4
            if hidden(x, y):
                wall_hidden.append((x, y))
            elif canopy(x, y) and not canopy(x - 28, y):
                wall_part.append((x, y))
    rep["candidates"] = dict(hidden=len(wall_hidden), partly=len(wall_part))
    print(rep["candidates"], flush=True)
    if wall_hidden:
        x, y = wall_hidden[len(wall_hidden) // 2]
        it, pv, msg = place(D, 25, x, y, expect=False, label="wreath wholly behind the canopy")
        rep["hidden"] = dict(at=(x, y), msg=msg, preview=pv)
        check("qa2-14: refused with 'The tree would hide that.'", msg == "The tree would hide that.", msg)
        D.mo.to(*D.disp(x, y)); guest(m, 0.8)
        D.shot("vga-ra-hidden-refusal", box=(0, 38, 640, 416), evidence=True)
    else:
        check("a wall point wholly behind the canopy exists for a wreath", False, rep["candidates"])
    if wall_part:
        x, y = wall_part[len(wall_part) // 2]
        it, pv, msg = place(D, 25, x, y, label="wreath partly behind the tree")
        rep["partly"] = dict(at=(x, y), msg=msg)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
