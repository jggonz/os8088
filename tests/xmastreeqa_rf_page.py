#!/usr/bin/env python3
"""xmastreeqa_rf_page.py - MANUAL PROBE - not a gate. Final pass: the
selector across a PAGE boundary on the 4.77 MHz VGA XT (paused-clock, as
xmastreeqa_rb_feedback.py). New Scene, then Right x9 on the space selector,
each a timed tap; the selection, the page label and the time to the first
changed pixel and to the last are recorded per key. Then PgDn and PgUp."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-page.json")
with session() as (ui, D):
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    seq = ["ArrowRight"] * 9 + ["PageDown", "PageUp"]
    for i, k in enumerate(seq):
        r = F.key(D, "%s #%d" % (k, i + 1), k, limit=6.0)
        L = D.labels()
        print("   -> selected %s, %s" % ([w["label"] for w in L if w["a"] == A_CARD and w["f"] & F_ON],
                                       [w["label"] for w in L if w["label"].startswith("Page")]), flush=True)
json.dump(F.rep, open(OUT, "w"), indent=1, default=str)
