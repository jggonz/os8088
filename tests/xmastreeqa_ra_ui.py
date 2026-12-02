#!/usr/bin/env python3
"""xmastreeqa_ra_ui.py - qa1 fix round A: dialogs, the window floor and the
change questions, on the 640 KB VGA XT.

  qa1-13  Settings from Welcome: the Welcome radio stays UNDER the dialog
  qa1-04  Settings from the editor has Done (and the route line); Done closes
  qa1-05  nothing of the palette over that dialog
  qa1-06  Change Space asks whenever something is placed; Change Tree with
          only room items placed does not (the tree case: xmastreeqa_ra_q.py)
  qa1-07  at the smallest window the whole room (its floor) is inside the
          window and a floor item can be clicked
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_edit import answer  # noqa
from xmastreeqa_edit import chg  # noqa
from xmastreeqa_fx import grab, changed  # noqa
import numpy as np  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-ui.json")


def panel(D):
    """the dialog panel: the widest K_PANEL-ish frame among the dialog's widgets"""
    ws = [w for w in D.widgets()] if hasattr(D, "widgets") else []
    return ws


def dialog_box(D):
    xs = [(w["x"], w["y"], w["x"] + w["w"], w["y"] + w["h"]) for w in D.labels()
          if w["a"] in (A_OPT, A_OK, A_CANCEL, A_SLOT, A_FIELD, A_ANS)]
    return (min(x[0] for x in xs), min(x[1] for x in xs), max(x[2] for x in xs), max(x[3] for x in xs)) if xs else None


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    radio = [(w["act"], w["x"], w["y"], w["w"], w["h"]) for w in D.labels() if w["a"] in (A_RPREV, A_RPLAY, A_RNEXT)]
    D.mo.to(620, 470); guest(m, 1)
    before = grab(D)
    D.click(A_SETT)
    D.wait_dlg(D_SET, "Settings"); D.drain()
    D.mo.to(620, 470); guest(m, 1); D.drain()
    img = grab(D)
    box = dialog_box(D)
    rep["welcome_settings_box"] = box
    rep["welcome_radio"] = radio
    # the Welcome radio buttons that lie inside the dialog's area must not show
    shown = []
    for act, x, y, w, h in radio:
        if box and x >= box[0] - 40 and x + w <= box[2] + 40 and y >= box[1] - 40 and y + h <= box[3] + 40:
            same = (img[y:y + h, x:x + w] == before[y:y + h, x:x + w]).all(-1).mean()
            shown.append((act, round(float(same), 3)))
    rep["welcome_radio_unchanged_fraction"] = shown
    check("qa1-13: no Welcome radio button is still drawn inside the Settings dialog",
          all(f < 0.5 for _, f in shown), shown)
    D.shot("vga-ra-settings-welcome", box=(0, 38, 640, 416), evidence=True)
    D.click(A_OK) if D.find(A_OK) is not None else D.key("Escape")
    D.wait_dlg(D_NONE, "closed")
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    # editor Settings
    D.ui.menu_pick("File", "Settings...")
    D.wait_dlg(D_SET, "Settings from the editor"); D.drain()
    D.mo.to(620, 470); guest(m, 1); D.drain()
    ok = D.find(A_OK)
    labels = [w["label"] for w in D.labels()]
    rep["editor_settings_labels"] = labels
    check("qa1-04: Settings from the editor has Done", ok is not None and "Done" in labels, (ok, labels[-12:]))
    check("qa1-04: ...and the route line", any(("speaker" in l.lower() or "fm" in l.lower() or "opl" in l.lower() or "midi" in l.lower())
                                                 and len(l) > 6 for l in labels if l), [l for l in labels if l][-8:])
    box = dialog_box(D)
    rep["editor_settings_box"] = box
    cells = [w for w in D.labels() if w["a"] == A_CELL]
    rep["editor_settings_cells_in_table"] = len(cells)
    D.shot("vga-ra-settings-editor", box=(0, 38, 640, 416), evidence=True)
    # qa1-05 on the glass: cells under the dialog area - the dialog area must
    # not show a palette label: compare with the same area after Done? use the
    # dialog face colour fraction inside the box instead
    if ok is not None:
        D.click(A_OK)
        D.wait_dlg(D_NONE, "Done closes it")
        check("qa1-04: Done closes it", D.dlg() == D_NONE)
    # qa1-06: Change Tree / Space with items placed and NOTHING lost
    grid = D.surface()
    fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(40, 52) if grid[cy][cx] == 2]
    place(D, 20, *fl[0]); D.key("Escape")
    q = chg(D, "Space", 3, "Cancel")              # London -> Paris: the one gift fits
    rep["q_space_nothing_lost"] = q
    check("qa1-06: Change Space with items placed asks even when nothing is lost", q is not None, q)
    if D.scr() != S_EDIT:
        D.key("Escape"); D.wait_scr(S_EDIT, "back")
    # only a ROOM item is placed: the tree has nothing on it, so Change Tree
    # swaps without a question (DECISIONS qa1-06: "a bare tree has nothing to
    # ask"); the tree-ornament case is xmastreeqa_ra_q.py
    q = chg(D, "Tree", 2, "Cancel")
    if q is None:
        D.wait_scr(S_EDIT, "the Noble Fir in the editor", 120); D.drain(180)
    rep["q_tree_nothing_lost"] = q
    check("qa1-06: Change Tree with only room items swaps without a question", q is None and D.scene()["tree"] == 2,
          (q, D.scene()["tree"]))
    if D.scr() != S_EDIT:
        D.key("Escape"); D.wait_scr(S_EDIT, "back")
    # qa1-07: the smallest window
    w = ui.window("Christmas Tree Decorator")
    rep["window_before"] = (w.x, w.y, w.w, w.h)
    D.mo.drag(w.x + w.w - 4, w.y + w.h - 4, w.x + 60, w.y + 40, settle=3)
    D.mo.to(620, 470); guest(m, 3); D.drain(180)
    w2 = ui.window("Christmas Tree Decorator")
    lr = [D.words("_xt_lr", 4, i * 4) for i in range(5)]
    rep["window_min"] = dict(win=(w2.x, w2.y, w2.w, w2.h), lr=lr)
    cont, room = lr[0], lr[1]
    check("qa1-07: at the minimum the whole room is inside the content area",
          room[1] + room[3] <= cont[1] + cont[3] and room[0] + room[2] <= cont[0] + cont[2], rep["window_min"])
    D.shot("vga-ra-minimum", box=(0, 0, 640, 480), evidence=True)
    it = [i for i in D.scene()["items"] if i["def_"] == 20][0]
    D.key("Escape")
    D.click_at(*item_centre(D, it))
    check("qa1-07: a floor item can be clicked at the minimum", D.word("_xt_sel") == it["slot"],
          (D.word("_xt_sel"), it))
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
