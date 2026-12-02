#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_typeprobe.py - qa1-14: how long the Save dialog takes two typed letters on the 4.77 MHz VGA XT with effects off, Snow on, and Snow + Twinkle (quality High). London + Little Pine with a light string."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa1_lib import *
from xmastreeqa_tour import choose
from xmastreeqa_place import place
from xmastreeqa_fx import set_quality
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 8, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy(); tm = D.tree_meta()
    place(D, 15, tx + 40, ty + 50); D.key("Escape")
    set_quality(D, 3)
    for label, setup in (("still", None), ("snow", "snow"), ("snow+twinkle", "tw")):
        if setup == "snow":
            D.click(A_TAB, 1); D.click(A_SNOW)
        if setup == "tw":
            D.click(A_TAB, 2); D.click(A_LIGHTS, 2)
        D.click(A_SAVE); D.wait_dlg(D_SAVE, "save")
        guest(m, 1)
        m.pause(); r = m.read(0x41a, 4); m.run()
        c0 = int(m.status()["cycles"])
        m.type_text("Ab")
        t = None
        for i in range(120):
            guest(m, 0.5)
            nm = bytes(D.b("_xu_name", 16)).split(b"\0")[0]
            if nm.endswith(b"Ab"):
                t = (int(m.status()["cycles"]) - c0) / M.GUEST_HZ; break
        m.pause(); r2 = m.read(0x41a, 4); m.run()
        print(label, "took", t, "name", nm, "ring before", list(r), "after", list(r2), "qn", D.word("_xt_qn"), "dlg", D.dlg(), flush=True)
        D.key("Escape")
        D.wait_dlg(D_NONE, "closed")
