#!/usr/bin/env python3
"""xmastreeqa_rf_page.py - qa1-20 gate: a selector page turn on the 4.77 MHz
VGA XT (paused clock, as xmastreeqa_rb_feedback.py). New Scene, then Right x9
on the space selector, each a timed tap (the 8th turns to page 2), then
PgDn (nothing to do on page 2) and PgUp (back to page 1). Per key: the
selected card, the page label, the first changed pixel and the last.
Checks: a page turn's first pixel <= 300 ms; ordinary moves <= 100 ms. Then
the second-key rule: on the last card of page 1, Right and, 0.3 guest s
later (before the pictures are read), Right again: the second key is
dropped - the selection ends on page 2's FIRST card."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa
from xmastreeqa_place import check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-page.json")


def where(D):
    L = D.labels()
    return ([w["label"] for w in L if w["a"] == A_CARD and w["f"] & F_ON],
            [w["label"] for w in L if w["label"].startswith("Page")])


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    seq = ["ArrowRight"] * 9 + ["PageDown", "PageUp"]
    for i, k in enumerate(seq):
        before = where(D)
        r = F.key(D, "%s #%d" % (k, i + 1), k, limit=8.0)
        after = where(D)
        print("   -> selected %s, %s" % after, flush=True)
        run = F.rep["runs"][-1]
        first = run["steps"][0][0] if run["steps"] else None
        turned = before[1] != after[1]
        if turned:
            check("%s #%d turns the page; first pixel <= 300 ms" % (k, i + 1), first is not None and first <= 300,
                  (first, before, after))
        elif before[0] != after[0]:
            check("%s #%d moves the selection; first pixel <= 100 ms" % (k, i + 1), first is not None and first <= 100,
                  (first, before, after))
    # the second-key rule: back to page 1's last card, then Right, Right 0.3 s apart
    for _ in range(8):
        if where(D)[0] == ["Stockholm"]:
            break
        D.key("ArrowRight")
    rep["second_key_start"] = where(D)
    D.mo.to(620, 470); D.drain()
    m.key("ArrowRight"); guest(m, 0.3); m.key("ArrowRight")
    guest(m, 1.0); D.drain(120)
    rep["second_key_end"] = where(D)
    print("second key: from %s to %s" % (rep["second_key_start"], rep["second_key_end"]), flush=True)
    check("a second Right during the page read is dropped (ends on New York, page 2's first card)",
          rep["second_key_end"][0] == ["New York"] and rep["second_key_end"][1] == ["Page 2 of 2"], rep["second_key_end"])
    D.shot("vga-rf-page-turned", box=(0, 0, 640, 480), evidence=True)
rep["runs"] = F.rep["runs"]
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
