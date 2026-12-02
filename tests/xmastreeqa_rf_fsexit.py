#!/usr/bin/env python3
"""xmastreeqa_rf_fsexit.py - final pass: leaving Celebrate and native full
screen must leave the WINDOW whole - every pixel of it equal to the same window repainted
whole (raised over another window). MartyPC VGA XT, London + Classic Fir, a
gift placed. The radio is paused
(Space) so its meter is still. For Celebrate/Esc, F/Esc and Alt+Enter twice
(in that order, as xmastreeqa_window.py does them): wait until idle and 3 more
guest s, capture; raise the B: Disk window over the app and raise the app
again (a whole repaint), wait, capture; the two must match inside the
window (the pointer parked on the dock). Waits are for an EMPTY queue
(D.drain(strict=True)); after each exit the time to an empty queue and the
time after which the action-bar and status rows stop changing are printed.
QA1_SCENE=window gives xmastreeqa_window.py's scene (four items, Lights
Steady); QA1_LIGHTS=0/1 drops or adds the Steady click; QA1_REPS rounds."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_fx import grab, changed  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-fsexit.json")


EV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "xmastree", "evidence")


def settle(D, secs=3):
    D.mo.to(620, 470)
    D.drain(180, strict=True)          # a picture compare waits for an EMPTY queue
    guest(D.m, secs)
    D.drain(180, strict=True)


def follow_exit(D, limit=12.0):
    """after the exit key: every 0.1 guest s, the action bar and status rows
    (y 374..454) until the queue is empty; returns (seconds to an empty
    queue, seconds after which those rows no longer changed)"""
    m = D.m
    t, crops = 0.0, []
    while t < limit:
        guest(m, 0.1); t += 0.1
        crops.append((round(t, 1), grab(D)[374:454].copy()))
        if D.idle(strict=True):
            break
    last = crops[-1][1]
    stale_until = 0.0
    for tt, c in crops:
        if (c != last).any():
            stale_until = tt
    return round(t, 1), stale_until


REPS = int(os.environ.get("QA1_REPS", "3"))
SETTLE = float(os.environ.get("QA1_SETTLE", "2"))


def chrome(D):
    return dict(lr=[D.words("_xt_lr", 4, i * 4) for i in range(5)],
                celeb=[(w["x"], w["y"], w["w"], w["h"]) for w in D.widgets() if w["a"] == A_CELEB])


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    if os.environ.get("QA1_SCENE") == "window":   # xmastreeqa_window.py's scene
        tx, ty = D.tree_xy(); tm = D.tree_meta()
        gw, gh, cells = D.canopy()
        mid = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))
        place(D, 1, tx + mid[0][0] * 4 + 2, ty + mid[0][1] * 4 + 1)
        place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2)
        place(D, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2)
        grid = D.surface()
        fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(36, 54) if grid[cy][cx] == 2]
        place(D, 21, *fl[0])
        D.key("Escape")
        D.click(A_TAB, 2)
        if os.environ.get("QA1_LIGHTS", "1") == "1":
            D.click(A_LIGHTS, 1)
    else:
        place(D, 20, 330, 300); D.key("Escape")
        D.click(A_TAB, 2)
        if os.environ.get("QA1_LIGHTS") == "1":
            D.click(A_LIGHTS, 1)
    D.key("Space")                              # pause the radio: its meter stays still
    settle(D)
    rep["chrome_settled"] = chrome(D)
    print("settled", rep["chrome_settled"], flush=True)
    for rnd in range(REPS):
        for how in ("Celebrate then Esc", "F then Esc", "Alt+Enter twice"):
            if how.startswith("Celebrate"):
                D.click(A_CELEB, settle=2); D.wait_scr(S_CELEB, "Celebrate"); settle(D, SETTLE); D.key("Escape")
            elif how == "F then Esc":
                D.key("KeyF"); settle(D, SETTLE); D.mo.to(620, 470); D.m.key("Escape")
            else:
                D.chord("AltLeft", "Enter"); settle(D, SETTLE); D.mo.to(620, 470)
                D.m.key("AltLeft", down=True, up=False); guest(m, 0.25); D.m.key("Enter")
                D.m.key("AltLeft", down=False, up=True)
            t_empty, t_stale = follow_exit(D)
            rep.setdefault("exit_times", []).append(dict(round=rnd + 1, how=how, queue_empty_s=t_empty,
                                                         chrome_rows_final_after_s=t_stale))
            print("round %d %-20s queue empty %.1f s after the exit key; action bar/status rows final after %.1f s"
                  % (rnd + 1, how, t_empty, t_stale), flush=True)
            settle(D, SETTLE)
            w = ui.window("Christmas Tree Decorator")
            a = grab(D)
            ch = chrome(D)
            tag = "exit-" + {"Celebrate then Esc": "celebrate", "F then Esc": "fs-esc", "Alt+Enter twice": "fs-altenter"}[how]
            ui.raise_window(ui.window("Disk")); guest(m, 2)
            ui.raise_window(ui.window("Christmas Tree Decorator"))
            settle(D)
            b = grab(D)
            y0, y1 = w.y + 18, min(480, w.y + w.h)
            d = changed(a[y0:y1, w.x:w.x + w.w], b[y0:y1, w.x:w.x + w.w])
            d[-40:, -60:] = False
            ys, xs = np.nonzero(d)
            bb = (int(xs.min()) + w.x, int(ys.min()) + y0, int(xs.max()) + w.x, int(ys.max()) + y0) if len(xs) else None
            if d.sum() and not rep.get("shot_" + tag):
                from PIL import Image
                Image.fromarray(np.concatenate([a, b], axis=1)).save(
                    os.path.join(EV, "vga-rf-%s-stale-vs-repainted.png" % tag))
                rep["shot_" + tag] = True
            rep.setdefault("exits", []).append(dict(round=rnd + 1, how=how, px=int(d.sum()), bbox=bb,
                                                    win=(w.x, w.y, w.w, w.h), chrome_after_exit=ch))
            print("round %d %-20s stale px %6d bbox %s  lr %s celeb %s" % (rnd + 1, how, int(d.sum()), bb, ch["lr"][3:], ch["celeb"]), flush=True)
            check("round %d %s: the window after leaving equals it repainted whole" % (rnd + 1, how), d.sum() == 0, (int(d.sum()), bb))
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
