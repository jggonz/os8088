#!/usr/bin/env python3
"""xmastreeqa_rf_sel.py - MANUAL PROBE - not a gate. Final pass: the
selector highlight (frames drawn DIRECT) on the 4.77 MHz VGA XT, timed with
the paused guest clock (xmastreeqa_rb_feedback.py): Right x3 on the space
selector; again after Settings (File > Settings..., Done) has closed over it;
again after Help (F1, Esc); then with the B: Disk window raised over the
cards - a click on a card the Disk window does not cover - recording which
window is in front before and after, whether the selection moved, and how
many pixels inside the Disk window's frame changed while it stayed in front
(a direct draw must clip to the visible region: expected 0)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-sel.json")
rep = F.rep


def sel(D):
    return [w["n"] for w in D.widgets() if w["a"] == A_CARD and w["f"] & F_ON]


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    for i in range(3):
        F.key(D, "plain Right #%d" % (i + 1), "ArrowRight")
    ui.menu_pick("File", "Settings...")
    D.wait_dlg(D_SET, "Settings"); D.drain()
    D.click(A_OK); D.wait_dlg(D_NONE, "closed"); D.drain()
    for i in range(3):
        F.key(D, "after Settings Right #%d" % (i + 1), "ArrowRight")
    D.key("F1"); D.wait_dlg(D_HELP, "Help", 60); D.drain()
    D.key("Escape"); D.wait_dlg(D_NONE, "Help closed", 60); D.drain()
    for i in range(3):
        F.key(D, "after Help Right #%d" % (i + 1), "ArrowRight")
    # another window over the cards
    disk = ui.window("Disk")
    ui.raise_window(disk); guest(m, 2); D.drain()
    front0 = ui.front().title
    disk = ui.window("Disk")
    dx, dy, dw, dh = disk.x, disk.y, disk.w, disk.h
    rep["disk_rect"] = (dx, dy, dw, dh)
    cards = [w for w in D.widgets() if w["a"] == A_CARD]
    free = [w for w in cards if w["x"] > dx + dw or w["y"] > dy + dh or w["x"] + w["w"] < dx or w["y"] + w["h"] < dy]
    before_sel = sel(D)
    tgt = [w for w in free if w["n"] not in before_sel]
    rep["over"] = dict(front_before=front0, sel_before=before_sel, free_cards=[w["n"] for w in free])
    if tgt:
        t = tgt[0]
        m.pause(); img0 = F.fb(m); m.run()
        r = F.click(D, "Disk window over: click card %d" % t["n"], t["x"] + t["w"] // 2, t["y"] + t["h"] // 2)
        guest(m, 1.0); D.drain()
        m.pause(); img1 = F.fb(m); m.run()
        front1 = ui.front().title
        inside = (img0[dy:dy + dh, dx:dx + dw] != img1[dy:dy + dh, dx:dx + dw]).any(-1).sum()
        rep["over"].update(front_after=front1, sel_after=sel(D), disk_px_changed=int(inside))
        D.shot("vga-rf-sel-under-window", box=(0, 20, 640, 440), evidence=True)
    print("OVER", rep["over"], flush=True)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
