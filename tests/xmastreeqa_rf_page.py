#!/usr/bin/env python3
"""xmastreeqa_rf_page.py - qa1-20 gate: a selector page turn on the 4.77 MHz
VGA XT (paused clock, as xmastreeqa_rb_feedback.py). New Scene, then Right x9
on the space selector, each a timed tap (the 8th turns to page 2), then
PgDn (nothing to do on page 2) and PgUp (back to page 1). Per key: the
selected card, the page label, the first changed pixel and the last.
Checks: a page turn's first pixel <= 300 ms; ordinary moves <= 100 ms. Then
the second-key rule, RECORDED (not a check - at 0d8b10ed2 it is the known
limit): on the last card of page 1, Right (a page turn) and, 0.3 guest s
later (during the read), PgUp: dropped, or queued and acting after the read. Right-then-Right is
recorded (a card move, not a page turn)."""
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
    # the second-key rule (DECISIONS 2026-12-02, qa1-20): a second PAGE-TURN key
    # while the page's read is pending is dropped. Right from page 1's last
    # card turns the page; 0.3 guest s later (the read runs ~2 s) PgUp.
    def to_stockholm():
        for _ in range(10):
            if where(D)[0] == ["Stockholm"]:
                return
            D.key("PageUp" if where(D)[1] == ["Page 2 of 2"] else "ArrowRight")

    for second in ("PageUp", "ArrowRight"):
        to_stockholm()
        start = where(D)
        D.mo.to(620, 470); D.drain()
        m.key("ArrowRight"); guest(m, 0.3); m.key(second)
        guest(m, 1.0); D.drain(120)
        end = where(D)
        rep["second_key_" + second] = (start, end)
        print("Right then %s 0.3 s later: from %s to %s" % (second, start, end), flush=True)
    # RECORDED, not gated: at 0d8b10ed2 the PgUp is queued by the kernel and acts
    # after the read (the merge note's known limit), against the ruling's "dropped"
    dropped = rep["second_key_PageUp"][1] == (["New York"], ["Page 2 of 2"])
    rep["second_page_key_dropped"] = dropped
    print("RECORDED second page-turn key during the read: %s" % ("dropped" if dropped else "queued (acts after the read)"),
          flush=True)
    # a card move (Right) during the read is not a page turn: recorded only (the
    # merge note: a key pressed during the read is queued by the kernel and acts after it)
    D.shot("vga-rf-page-turned", box=(0, 0, 640, 480), evidence=True)
rep["runs"] = F.rep["runs"]
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
