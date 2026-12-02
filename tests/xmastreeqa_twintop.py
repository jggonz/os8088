#!/usr/bin/env python3
"""xmastreeqa_twintop.py - qa1: the Twin-Top Fir's two topper anchors (a
topper on each, a third refused) and a small-form topper on the Tabletop Tree."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 14, S_EDIT); D.drain(180)
    tm = D.tree_meta(); tx, ty = D.tree_xy()
    rep["twin_meta"] = dict(ntop=tm.get("ntop"), tops=tm["tops"], flags=tm["flags"])
    check("Twin-Top Fir has two topper anchors", tm.get("ntop") == 2, rep["twin_meta"])
    for k, d_ in ((0, 10), (1, 11)):
        it, pv, msg = place(D, d_, tx + tm["tops"][k][0], ty + tm["tops"][k][1] + 2, label="topper on anchor %d" % k)
        check("topper %d snapped to its anchor" % k, it is not None and (it["x"], it["y"]) == tuple(tm["tops"][k][:2]),
              (it, tm["tops"][k]))
    it, pv, msg = place(D, 12, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2, expect=False, label="third topper")
    rep["third_topper_msg"] = msg
    D.key("Escape")
    D.mo.to(620, 470); guest(m, 2); D.drain()
    t0x, t0y = D.disp(tx + min(t[0] for t in tm["tops"][:2]), ty)
    D.shot("vga-twin-top", box=(t0x - 60, t0y - 10, 160, 100), zoom=3, evidence=True)
    D.chord("ControlLeft", "KeyQ")
    guest(m, 3)
    if D.dlg() == D_ASK:
        for w in D.labels():
            if w["a"] == A_ANS and w["label"].lower().startswith(("don", "discard", "quit")):
                D.click(A_ANS, w["n"], settle=1.5)
                break
    M.until(m, lambda _: "Christmas Tree Decorator" not in ui.titles(), "closed", guest=60)
    guest(m, 1)
    D.win = ui.open("XMASTREE.O88")
    D2 = D
    D2.wait_scr(S_WELCOME, "w2"); D2.drain()
    D2.click(A_NEW, settle=1.5)
    choose(D2, 4, S_TREE); choose(D2, 16, S_EDIT); D2.drain(180)
    tm = D2.tree_meta(); tx, ty = D2.tree_xy()
    rep["tabletop_meta"] = dict(ntop=tm.get("ntop"), tops=tm["tops"], flags=tm["flags"], h=tm["h"])
    it, pv, msg = place(D2, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2, label="star on the Tabletop Tree")
    rep["tabletop_star"] = it
    D2.key("Escape")
    D2.mo.to(620, 470); guest(m, 2); D2.drain()
    x0, y0 = D2.disp(tx + tm["tops"][0][0], ty + tm["tops"][0][1])
    D2.shot("vga-tabletop-topper", box=(x0 - 50, y0 - 30, 100, 80), zoom=3, evidence=True)
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-twintop.json"), "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
