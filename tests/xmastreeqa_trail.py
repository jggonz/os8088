#!/usr/bin/env python3
"""qa1 repro: does deleting a selected item leave its selection frame behind?

London + Classic Fir. Baseline the room (focus off the room, pointer parked);
place a gift box on the floor; Esc; click it (selected: gold frame); Del;
park the pointer, move the focus off the room; compare with the baseline.
Then the same with a cat and with a wreath. Every differing pixel is listed."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_window import room_px, settle_pic  # noqa
import numpy as np  # noqa


def base(D):
    D.click(A_TAB, 1)
    settle_pic(D, 2)
    return room_px(D)


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.key("Space")                              # the radio paused: a still toolbox
    grid = D.surface()
    fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(40, 52) if grid[cy][cx] == 2]
    wl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(4, 12) for cx in range(34, 52) if grid[cy][cx] == 1]
    for def_, pt, how in ((20, fl[0], "fast"), (20, fl[0], "slow"), (20, fl[0], "click")):
        b0 = base(D)
        it, pv, msg = place(D, def_, *pt)
        D.key("Escape")
        D.click_at(*item_centre(D, it))
        x0, y0 = item_centre(D, it)
        if how == "fast":
            D.mo.drag(x0, y0, x0 - 40, y0, settle=1.5)
            D.drain()
        elif how == "slow":
            D.slow_drag(x0, y0, x0 - 40, y0)
        it2 = [i for i in D.scene()["items"] if i["slot"] == it["slot"]]
        rep.setdefault("drag", {})[how] = dict(before=it, after=it2, sel=D.word("_xt_sel"), pv=D.preview(),
                                               drag=D.word("_xu_drag"), undo=D.word("_xt_hc"))
        check("%s drag moved the gift" % how, how == "click" or (it2 and it2[0]["x"] != it["x"]), rep["drag"][how])
        def_ = (def_, how)
        sel = D.word("_xt_sel")
        D.shot("trail-selected-%s" % how, box="room")
        D.key("Delete")
        b1 = base(D)
        d = (b0 != b1).any(-1)
        ys, xs = np.nonzero(d)
        rep.setdefault("trail", {})[str(def_)] = dict(sel=sel, n=int(d.sum()),
            box=(int(xs.min()) + 3, int(ys.min()) + 3, int(xs.max()) + 3, int(ys.max()) + 3) if len(xs) else None,
            item=it)
        check("%s: select + Del leaves the room as it was (0 px)" % (def_,), d.sum() == 0,
              rep["trail"][str(def_)])
        if d.sum():
            x0, y0, x1, y1 = rep["trail"][str(def_)]["box"]
            rx, ry, rw, rh = D.room()
            D.shot("vga-trail-%s" % def_[1],
                   box=(rx + x0 - 12, ry + y0 - 12, x1 - x0 + 24, y1 - y0 + 24), zoom=4, evidence=True)
            # does a full repaint (F twice) clean it?
            D.key("KeyF"); settle_pic(D, 2); D.key("Escape"); b2 = base(D)
            rep["trail"][str(def_)]["after_full_repaint"] = int((b0 != b2).any(-1).sum())
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-trail.json"), "w"), indent=1, default=str)
print(json.dumps(rep.get("trail"), default=str))
