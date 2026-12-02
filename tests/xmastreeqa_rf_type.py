#!/usr/bin/env python3
"""xmastreeqa_rf_type.py - MANUAL PROBE - not a gate. Final pass, qa1-14 /
qa1-17: with Fire, Snow and Twinkle on at High on the 4.77 MHz VGA XT, the
Save dialog's name field: the time from a letter's make code to its first
pixel, with the paused guest clock (xmastreeqa_rb_feedback.py). Target
<= 150 ms a letter; and every letter must arrive. Types PINESNOW; the
echo is the first change in the name field's row."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place  # noqa
from xmastreeqa_fx import set_quality  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-type%s.json" % os.environ.get("QA1_TAG", ""))
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy(); tm = D.tree_meta()
    place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="light string")
    D.key("Escape")
    set_quality(D, 3)
    D.click(A_TAB, 1); D.click(A_FIRE); D.click(A_SNOW)
    D.click(A_TAB, 2); D.click(A_LIGHTS, 2)
    guest(m, 3)
    D.click(A_SAVE); D.wait_dlg(D_SAVE, "Save", 60); guest(m, 1)
    nm0 = bytes(D.b("_xu_name", 16)).split(b"\0")[0]
    for _ in range(len(nm0)):
        m.key("Backspace"); guest(m, 0.2)
    echo = []
    for ch in "PINESNOW":
        r = F.key(D, "letter %s (snow+fire+twinkle, High)" % ch, "Key" + ch)
        run = F.rep["runs"][-1]
        # the echo: the first change inside the name field's row (y 270..300, left of the panel)
        e = [st[0] for st in run["steps"] if st[2] >= 270 and st[4] <= 300 and st[3] < 448]
        echo.append((ch, e[0] if e else None))
        print("   echo of %s at %s ms" % (ch, e[0] if e else None), flush=True)
    F.rep["echo_ms"] = echo
    nm = bytes(D.b("_xu_name", 16)).split(b"\0")[0]
    F.rep["name"] = nm
    print("name", nm, flush=True)
    D.click(A_CANCEL)
json.dump(F.rep, open(OUT, "w"), indent=1, default=str)
