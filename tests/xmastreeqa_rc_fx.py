#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_rc_fx.py - round C smoke: fire, snow and twinkling lights still
animate after a dialog closes (the wake loop, the priority order and the
music hold changed). MartyPC VGA XT, London + Classic Fir, a light string on
the tree; quality High; Fire on, Snow on, Lights Twinkle. The room is
grabbed every 0.25 guest s for 3 s and the changed pixels counted in three
places: the heat opening (fire), the window glass (snow), the tree box off
the glass (the bulbs). Then for each dialog - Settings (Done), Save
(Cancel), Help (F1 / Esc) - the same 3 s after it closes."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_fx import grab, changed, glass_mask, set_quality  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rc-fx.json")

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    rm = D.room_meta()
    rx, ry, rw, rh = D.room()
    tx, ty = D.tree_xy()
    tm = D.tree_meta()
    place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="light string")
    D.key("Escape")
    set_quality(D, 3)
    D.click(A_TAB, 1); D.click(A_FIRE); D.click(A_SNOW)
    D.click(A_TAB, 2); D.click(A_LIGHTS, 2)
    D.mo.to(620, 470); guest(m, 2)
    hx, hy, hw, hh = rm["heat"]
    heat = np.zeros((rh, rw), dtype=bool); heat[hy:hy + hh, hx:hx + hw] = True
    glass = glass_mask(D, rm)[:rh, :rw]
    tree = np.zeros((rh, rw), dtype=bool); tree[ty:ty + tm["h"], tx:tx + tm["w"]] = True
    tree &= ~glass & ~heat
    rep["fx"] = D.scene()["fx"]

    def measure(tag):
        fr = []
        for _ in range(12):
            guest(m, 0.25)
            fr.append(grab(D)[ry:ry + rh, rx:rx + rw])
        ch = np.zeros((rh, rw), dtype=bool)
        for a, b in zip(fr, fr[1:]):
            ch |= changed(a, b)
        r = dict(fire=int((ch & heat).sum()), snow=int((ch & glass).sum()), lights=int((ch & tree).sum()),
                 fx=D.scene()["fx"], dlg=D.dlg())
        rep.setdefault("windows", {})[tag] = r
        print("%-28s %s" % (tag, r), flush=True)
        return r

    b = measure("before any dialog")
    check("all three animate before any dialog", b["fire"] > 0 and b["snow"] > 0 and b["lights"] > 0, b)

    def after(tag, open_, close):
        open_()
        guest(m, 2)
        r_in = measure(tag + " (open)")
        close()
        D.wait_dlg(D_NONE, tag + " closed", 60)
        D.mo.to(620, 470)
        r = measure(tag + " (after)")
        check("%s: fire, snow and lights animate again after it closes" % tag,
              r["fire"] > 0 and r["snow"] > 0 and r["lights"] > 0, r)
        return r

    def open_settings():
        D.ui.menu_pick("File", "Settings...")
        D.wait_dlg(D_SET, "Settings")

    after("Settings", open_settings, lambda: D.click(A_OK))

    def open_save():
        D.click(A_SAVE); D.wait_dlg(D_SAVE, "Save", 60)

    after("Save", open_save, lambda: D.click(A_CANCEL))

    def open_help():
        D.key("F1"); D.wait_dlg(D_HELP, "Help", 60)

    after("Help", open_help, lambda: D.key("Escape"))
    D.shot("vga-rc-fx-after-dialogs", box=(0, 38, 640, 416), evidence=True)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
