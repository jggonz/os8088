#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_gallery.py - qa1: the concept-comparison gallery shots the other
scripts do not take: Settings (effects + music) from the Welcome screen, and a
whole decorated room (London + Classic Fir: baubles, garlands, lights, star,
gifts, skirt, stocking, candles, wreath, cat, rug; fire on, lights Steady) in
the window and in Celebrate."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_SETT)
    D.wait_dlg(D_SET, "Settings"); D.drain()
    D.mo.to(620, 470); guest(m, 1)
    D.shot("vga-settings", box=(0, 38, 640, 416), evidence=True)
    rep["settings_labels"] = [w["label"] for w in D.labels()]
    D.click(A_OK) if D.find(A_OK) is not None else D.key("Escape")
    D.wait_dlg(D_NONE, "closed")
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    tx, ty = D.tree_xy(); tm = D.tree_meta(); gw, gh, cells = D.canopy()
    # garlands on the drape paths, then a light string
    for k, yy in enumerate((0.3, 0.5, 0.7)):
        place(D, 13 if k % 2 == 0 else 14, tx + tm["w"] // 2, ty + int(tm["h"] * yy), label="garland %d" % k)
    place(D, 15, tx + tm["w"] // 2, ty + int(tm["h"] * 0.6), label="lights")
    place(D, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2)
    # ornaments spread over the canopy, cycling defs and colours
    import random
    rnd = random.Random(8088)
    spots = rnd.sample(sorted(cells), min(len(cells), 60))
    defs = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    n = 0
    for c in spots:
        if n >= 16:
            break
        it, pv, msg = place(D, defs[n % len(defs)], tx + c[0] * 4 + 2, ty + c[1] * 4 + 1, expect=False if False else True,
                            var=n % 4)
        n += 1 if it else 0
    D.key("Escape")
    grid = D.surface(); rm = D.room_meta()
    place(D, 32, tx + tm["pivx"], ty + tm["pivy"])            # skirt snaps to the base
    fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(2, 54) if grid[cy][cx] == 2 and 48 <= cx * 8 <= 400]
    for d_, i in ((20, 0.35), (21, 0.42), (22, 0.48), (23, 0.55), (31, 0.1), (24, 0.12)):
        place(D, d_, *fl[int(len(fl) * i)], var=1)
    sh = [s for s in rm["shelves"] if s[0] <= rm["heat"][0] <= s[1]] or rm["shelves"]
    place(D, 26, sh[0][0] + 12, sh[0][2] + 2)
    place(D, 29, sh[0][1] - 14, sh[0][2])
    wl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(4, 12) for cx in range(30, 52) if grid[cy][cx] == 1]
    place(D, 25, *wl[len(wl) // 2])
    D.key("Escape")
    D.click(A_TAB, 1); D.click(A_FIRE)
    D.click(A_TAB, 2); D.click(A_LIGHTS, 1)
    D.mo.to(620, 470); guest(m, 3); D.drain()
    rep["decorated_n"] = D.scene()["n"]
    D.shot("vga-decorated-full", box=(0, 38, 640, 416), evidence=True)
    D.click(A_CELEB, settle=2); D.wait_scr(S_CELEB, "Celebrate")
    D.mo.to(620, 470); guest(m, 3)
    D.shot("vga-celebrate-decorated", box=(0, 38, 640, 416), evidence=True)
    D.key("Escape")
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-gallery.json"), "w"), indent=1, default=str)
print("decorated", rep.get("decorated_n"), "settings", rep.get("settings_labels"))
