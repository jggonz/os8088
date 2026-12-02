#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_rb_nudge.py - round B: after a keyboard placement and a nudge of
the selected gift, does the package go idle? (ra_keys at ad1ba7432 waited 60
guest s for idle after the first nudge.) London + Classic Fir; Room tab, Tab,
Enter on the Gift box; the cursor walked left for 2 s (as ra_keys); Enter
places; Esc; click selects; Right nudges. Then the queue, lock, loading and
selection are sampled each guest second for 20 s, with captures."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rb-nudge.json")


def st(D):
    return dict(qn=D.word("_xt_qn"), locked=D.word("_xu_locked"), loading=D.word("_xt_loading"),
                sel=D.word("_xt_sel"), fx=D.u8("_xt_fx"), dlg=D.dlg(), scr=D.scr(), msg=D.msg(),
                n=D.scene()["n"], kcur=D.word("_xu_kcur"))


def sample(D, tag, secs=20):
    out = []
    for i in range(secs):
        guest(D.m, 1.0)
        s = st(D); s["t"] = i + 1
        out.append(s)
        print(tag, s, flush=True)
        if D.idle():
            break
    rep.setdefault("samples", {})[tag] = out
    return out


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.click(A_TAB, 1)
    D.key("Tab")
    D.key("Enter")
    m.key("ArrowLeft", down=True, up=False); guest(m, 6.0); m.key("ArrowLeft", down=False, up=True)
    guest(m, 0.5); D.drain()
    m.key("ArrowRight", down=True, up=False); guest(m, 2.0); m.key("ArrowRight", down=False, up=True)
    guest(m, 0.5); D.drain()
    print("cursor", D.word("_xu_kx"), D.word("_xu_ky"), flush=True)
    D.key("Enter")
    sample(D, "after Enter (place)", 10)
    D.key("Escape")
    sample(D, "after Esc", 10)
    it = D.scene()["items"][-1]
    print("item", it, flush=True)
    D.click_at(*item_centre(D, it))
    sample(D, "after click (select)", 10)
    m.key("ArrowRight"); guest(m, 0.3)
    s = sample(D, "after Right (nudge)", 20)
    D.shot("vga-rb-nudge-after", box=(0, 38, 640, 416), evidence=False)
    check("the package goes idle within 20 guest s of a nudge", D.idle(), s[-1])
    if not D.idle():
        guest(m, 30)
        s2 = st(D); print("after 50 s", s2, flush=True); rep["after_50"] = s2
        D.shot("vga-rb-nudge-after50", box=(0, 38, 640, 416), evidence=False)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
print("%d checks, %d failed" % (len(rep["checks"]), len([c for c in rep["checks"] if not c[1]])))
