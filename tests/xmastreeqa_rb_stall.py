#!/usr/bin/env python3
"""xmastreeqa_rb_stall.py - round B (ad1ba7432): a nudge of the selected item
by the keyboard leaves one rect in the render queue that is never drawn
(xmastreeqa_ra_keys.py waited 60 guest s for idle, twice: after a Right and
after a Shift+Left nudge). MartyPC VGA XT.

London + Classic Fir, Room tab, Tab, Enter on the Gift box, Enter places it at
the cursor, Esc, a click selects it. Then 24 nudges alternating Right and
Shift+Left (Shift held 0.25 guest s first, as ra_keys), each followed by up
to 5 guest s for the queue to empty. At a stall: the queue and the input
state are read, the glass is captured, the machine runs 15 more guest s (still
stalled?), then ONE 1-px pointer move is made and the glass captured again -
the difference is what the stall left stale on the screen. The radio is
paused first: at the final pass its meter changing between the captures was
the only "stale" box (456..487, 350..365), not a nudge.""" 
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import check, rep  # noqa
from xmastreeqa_fx import grab  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rb-stall.json")


def state(D):
    qn = D.word("_xt_qn")
    q = D.words("_xt_q", 4 * max(qn, 1))
    return dict(qn=qn, q=[q[i * 4:i * 4 + 4] for i in range(qn)], kicked=D.word("_xt_kicked"),
                aside=D.word("_xt_aside"), ascan=D.word("_xu_ascan"), aheld=D.u8("_xu_aheld"),
                adx=D.word("_xu_adx"), ady=D.word("_xu_ady"), one=D.word("_xt_one"),
                mus_wait=D.word("_xt_mus_wait"), locked=D.word("_xu_locked"), shf=D.u8("_xu_shf"),
                sel=D.word("_xt_sel"), kcur=D.word("_xu_kcur"), msg=D.msg())


def press(D, name, shift):
    m = D.m
    if shift:
        m.key("ShiftLeft", down=True, up=False); guest(m, 0.25)
    m.key(name); guest(m, 0.3)
    if shift:
        m.key("ShiftLeft", down=False, up=True); guest(m, 0.2)


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.key("Space")             # pause the radio (as xmastreeqa_window.py): its meter would
    D.drain()                  # change between the two captures and read as "stale" (final pass)
    print("after Space:", D.msg(), D.focus(), flush=True)
    D.click(A_TAB, 1); D.key("Tab"); D.key("Enter")
    for _ in range(6):
        D.key("ArrowDown", 0.15)
    D.key("Enter"); D.drain()
    D.key("Escape"); D.drain()
    it = D.scene()["items"][-1]
    D.click_at(*item_centre(D, it)); D.drain()
    D.mo.to(600, 460); guest(m, 0.5); D.drain()
    rep["item0"] = it
    stalls = []
    for i in range(24):
        name, sh = ("ArrowRight", False) if i % 2 == 0 else ("ArrowLeft", True)
        press(D, name, sh)
        t = 0.0
        while t < 5.0 and not D.idle():
            guest(m, 0.25); t += 0.25
        x = [j for j in D.scene()["items"] if j["slot"] == it["slot"]][0]["x"]
        print("nudge %2d %-10s shift=%d x=%d idle after %.2f s%s" % (
            i + 1, name, sh, x, t, "" if D.idle() else "  STALL"), flush=True)
        if not D.idle():
            s = state(D); s["nudge"] = i + 1; s["key"] = name; s["shift"] = sh
            print("  state", s, flush=True)
            a = grab(D)
            guest(m, 15.0)
            s["still_after_15s"] = not D.idle(); s["qn_after_15s"] = D.word("_xt_qn")
            a2 = grab(D)
            if len(stalls) == 0:
                D.shot("vga-rb-stall-before-kick", box=(0, 38, 640, 416), evidence=True)
            D.mo.to(601, 460); guest(m, 0.5); D.drain()
            b = grab(D)
            d = (a2 != b).any(-1)
            d[440:480, 585:625] = False             # the pointer itself (moved 1 px on purpose)
            ys, xs = np.nonzero(d)
            s["stale_bbox"] = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None
            s["stale_px"] = int(d.sum())
            s["changed_during_15s"] = int((a != a2).any(-1).sum())
            if len(stalls) == 0:
                D.shot("vga-rb-stall-after-kick", box=(0, 38, 640, 416), evidence=True)
            print("  after", {k: s[k] for k in ("still_after_15s", "qn_after_15s", "stale_bbox", "stale_px",
                                                  "changed_during_15s")}, flush=True)
            stalls.append(s)
            D.mo.to(600, 460); guest(m, 0.5); D.drain()
    rep["stalls"] = stalls
    stale = [x for x in stalls if x["stale_px"] > 0]
    check("no nudge is left undrawn on the glass (24 nudges; a later 1-px pointer move changes nothing but the pointer)",
          not stale, [(x["nudge"], x["stale_px"], x["stale_bbox"]) for x in stale])
json.dump(rep, open(OUT, "w"), indent=1, default=str)
print("%d not-idle flags in 24 nudges, %d with stale pixels" % (len(rep["stalls"]), len([x for x in rep["stalls"] if x["stale_px"]])))
print("%d checks, %d failed" % (len(rep["checks"]), len([c for c in rep["checks"] if not c[1]])))
