#!/usr/bin/env python3
"""xmastreeqa_ra_type9.py - qa1-14 at fix round A: with Snow AND Twinkle at
High on the 4.77 MHz VGA XT, clear the Save dialog's name with Backspace and
type "Pine Snow" at a typist's pace (5 keys per guest second, no waiting for
echo); every key must arrive, and the name must be complete 1 s after the
last key."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_fx import set_quality  # noqa

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 8, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy()
    place(D, 15, tx + 40, ty + 50); D.key("Escape")
    set_quality(D, 3)
    D.click(A_TAB, 1); D.click(A_SNOW)
    D.click(A_TAB, 2); D.click(A_LIGHTS, 2)
    guest(m, 3)
    D.click(A_SAVE); D.wait_dlg(D_SAVE, "Save", 60)
    guest(m, 0.5)
    nm0 = bytes(D.b("_xu_name", 16)).split(b"\0")[0]
    for _ in range(len(nm0)):
        m.key("Backspace"); guest(m, 0.2)
    for ch in "Pine Snow":
        m.type_text(ch); guest(m, 0.2)
    guest(m, 1.0)
    nm = bytes(D.b("_xu_name", 16)).split(b"\0")[0]
    rep["type9"] = dict(before=nm0, after=nm, fx=D.scene()["fx"], quality=D.word("_xt_quality"))
    check("qa1-14: 'Pine Snow' typed at 5 keys/s with snow + twinkle at High arrives whole", nm == b"Pine Snow", rep["type9"])
    D.shot("vga-ra-type9", box=(0, 38, 640, 416), evidence=True)
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-type9.json"), "w"), indent=1, default=str)
print("%d checks, %d failed" % (len(rep["checks"]), len([c for c in rep["checks"] if not c[1]])))
