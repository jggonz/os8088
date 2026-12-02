#!/usr/bin/env python3
"""xmastreeqa_rf_focus.py - final pass: Tab must never rest on a control that
is not in the widget table. kbd.py saw focus (A_LIGHTS, 0) with no such
widget once. London + Classic Fir, the Lights tab chosen by keys, Twinkle by
Enter, then 30 Tabs: at every stop the focus is looked up in the table, and
the A_LIGHTS widgets are listed when it is missing. MartyPC VGA XT."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_place import check, rep  # noqa
from xmastreeqa_kbd import k, tab_to, arrow_to  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-focus.json")
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    k(D, "Enter"); D.wait_scr(S_SPACE, "space"); D.drain()
    k(D, "ArrowRight", 3); k(D, "Enter"); D.wait_scr(S_TREE, "tree"); D.drain()
    k(D, "Enter"); D.wait_scr(S_EDIT, "editor", 180); D.drain(180)
    tab_to(D, A_TAB); arrow_to(D, A_TAB, 2); k(D, "Enter")
    tab_to(D, A_LIGHTS); arrow_to(D, A_LIGHTS, 2); k(D, "Enter")
    rep["lights_widgets"] = [(w["n"], w["x"], w["y"], w["w"], w["h"], w["f"]) for w in D.widgets() if w["a"] == A_LIGHTS]
    print("A_LIGHTS widgets", rep["lights_widgets"], flush=True)
    missing = []
    for i in range(30):
        D.key("Tab", settle=0.3)
        fa, fn = D.focus()
        w = D.find(fa, fn) if fa else True
        row = (i + 1, A_NAMES.get(fa, fa), fn, w is not None)
        if w is None:
            row += ([(x["n"], x["f"]) for x in D.widgets() if x["a"] == fa],)
            missing.append(row)
        print("Tab %2d -> %s %s found=%s" % row[:4] + ("  table: %s" % (row[4],) if len(row) > 4 else ""), flush=True)
    check("every Tab stop is a control in the widget table", not missing, missing)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
