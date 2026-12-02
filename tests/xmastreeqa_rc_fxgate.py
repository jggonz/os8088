#!/usr/bin/env python3
"""xmastreeqa_rc_fxgate.py - MANUAL PROBE - not a gate. Round C (qa1-17): the effects run in bursts (~2 s moving,
~3.5 s still, xmastreeqa_rc_fxdiag.py). Which gate of xt_fx_tick holds them?
Same scene as rc_fxdiag (London, Classic Fir, a light string, High, Fire +
Snow + Twinkle). Samples every 0.1 guest s for 12 s, the machine PAUSED at
each read: the effect phase and tick counter, the render queue (count and
rows), fx_quiet, the music hold, and the room pixels changed since the
previous sample."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, rep  # noqa
from xmastreeqa_fx import changed, set_quality  # noqa
import numpy as np

Q = int(os.environ.get("QA1_Q", "3"))                    # 1 Low, 2 Normal, 3 High
FX = os.environ.get("QA1_FX", "fire,snow,twinkle").split(",")
TAG = os.environ.get("QA1_TAG", "")
OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rc-fxgate%s.json" % TAG)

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
    D.click(A_TAB, 1)
    if "fire" in FX: D.click(A_FIRE)
    if "snow" in FX: D.click(A_SNOW)
    D.click(A_TAB, 2)
    if "twinkle" in FX: D.click(A_LIGHTS, 2)
    D.mo.to(620, 470); guest(m, 3)
    m.pause()
    w, h, px = m.fbuf()
    prev = np.frombuffer(px, dtype=np.uint8).reshape(h, w, 3)[ry:ry + rh, rx:rx + rw].copy()
    out = []
    for i in range(120):
        m.advance(cycles=int(M.GUEST_HZ * 0.1))
        w, h, px = m.fbuf()
        cur = np.frombuffer(px, dtype=np.uint8).reshape(h, w, 3)[ry:ry + rh, rx:rx + rw].copy()
        qn = D.word("_xt_qn")
        q = D.words("_xt_q", 4 * max(qn, 1))
        rows = sum(q[j * 4 + 3] - q[j * 4 + 1] + 1 for j in range(qn))
        s = dict(t=round((i + 1) * 0.1, 1), px=int(changed(prev, cur).sum()), phase=D.word("_xt_fx_phase"),
                 ticks=D.word("_xt_fx_ticks"), qn=qn, rows=rows, quiet=D.word("_xt_fx_quiet"),
                 held=D.word("_xt_mus_held"), due=D.word("_xt_mus_due"), kicked=D.word("_xt_kicked"),
                 q=[q[j * 4:j * 4 + 4] for j in range(min(qn, 6))])
        prev = cur
        out.append(s)
    m.run()
    rep["samples"] = out
    full = sum(1 for a, b in zip(out, out[1:]) if b["rows"] >= 800 and a["rows"] < 800)
    steps = out[-1]["phase"] - out[0]["phase"]
    big = sum(1 for s_ in out if s_["rows"] > 200)
    run_, still = 0, 0
    for s_ in out:
        run_ = run_ + 1 if s_["px"] == 0 else 0
        still = max(still, run_)
    rep["summary"] = dict(q=Q, fx=FX, effect_steps_12s=steps, full_repaints_12s=full, samples_queue_over_200_rows=big,
                          longest_still_s=round(still * 0.1, 1), samples_with_change=sum(1 for s_ in out if s_["px"]))
    print("SUMMARY", rep["summary"], flush=True)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
