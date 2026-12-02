#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_rc_fxdiag.py - round C: do fire / snow / twinkle animate in the
editor, and after Settings closes? Samples every 0.5 guest s: the room pixels
changed since the previous sample, and the package's queue, loading, effect
and music-hold state. London + Classic Fir + a light string; High; Fire,
Snow, Twinkle on; the pointer on the dock. 20 s, then Settings open 4 s,
Done, 20 s."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_fx import grab, changed, set_quality  # noqa

Q = int(os.environ.get("QA1_Q", "3"))      # 1 Low (Auto on the 8088), 2 Normal, 3 High
OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rc-fxdiag-q%d.json" % Q)

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    rx, ry, rw, rh = D.room()
    tx, ty = D.tree_xy(); tm = D.tree_meta()
    place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="light string")
    D.key("Escape")
    set_quality(D, Q)
    D.click(A_TAB, 1); D.click(A_FIRE); D.click(A_SNOW)
    D.click(A_TAB, 2); D.click(A_LIGHTS, 2)
    D.mo.to(620, 470)
    rep["fx"] = D.scene()["fx"]

    def run(tag, secs):
        prev = grab(D)[ry:ry + rh, rx:rx + rw]
        out = []
        for i in range(int(secs * 2)):
            guest(m, 0.5)
            cur = grab(D)[ry:ry + rh, rx:rx + rw]
            s = dict(t=(i + 1) * 0.5, px=int(changed(prev, cur).sum()), qn=D.word("_xt_qn"),
                     loading=D.word("_xt_loading"), quiet=D.word("_xt_fx_quiet"), fx=D.u8("_xt_fx"),
                     held=D.word("_xt_mus_held"), wait=D.word("_xt_mus_wait"), dlg=D.dlg(),
                     snow_n=D.word("_xt_snow_n"))
            prev = cur
            out.append(s)
        rep.setdefault("runs", {})[tag] = out
        moving = sum(1 for s in out if s["px"] > 0)
        print("%-24s samples with change %d/%d  px %s" % (tag, moving, len(out), [s["px"] for s in out]), flush=True)
        print("   state first/last", {k: out[0][k] for k in ("qn", "loading", "quiet", "fx", "held", "wait", "snow_n")},
              {k: out[-1][k] for k in ("qn", "loading", "quiet", "fx", "held", "wait", "snow_n")}, flush=True)
        return moving

    a = run("editor, effects on", 20)
    check("the effects animate in the editor (changes in >= half the 0.5 s samples)", a >= 20, a)
    D.ui.menu_pick("File", "Settings..."); D.wait_dlg(D_SET, "Settings")
    run("Settings open", 4)
    D.click(A_OK); D.wait_dlg(D_NONE, "closed")
    D.mo.to(620, 470)
    b = run("after Settings closed", 20)
    check("the effects animate after Settings closes", b >= 20, b)
    D.shot("vga-rc-fx-after-settings-q%d" % Q, box=(0, 38, 640, 416), evidence=True)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
print("%d checks, %d failed" % (len(rep["checks"]), len([c for c in rep["checks"] if not c[1]])))
