#!/usr/bin/env python3
"""xmastreeqa_ra_place.py - qa1 fix round A: placement rows on the 640 KB VGA XT.

  qa1-12  a star on T08 (Little Pine) and T16 (Tabletop Tree) is the SMALL
          form; on T01 the big one; Change Tree T01 -> T16 re-looks the star.
  qa1-08  a star aimed 4 px ABOVE the tip is accepted and snaps.
  qa1-03  a second topper on a ONE-topper tree: the wording.
  qa2-14  a wall item wholly behind the tree: "The tree would hide that."
Sprite size is measured ON THE GLASS: the pixels that change in the room
when the star is placed (frame grabbed before / after, pointer parked)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_edit import change, answer  # noqa
from xmastreeqa_fx import grab, changed  # noqa
import numpy as np  # noqa

from xmastreeqa_tour import goto_page  # noqa


def chg(D, what, id_, ans):
    """Decorate > Change <what>... -> card id_ (1-based, any page) -> answer"""
    D.drain()
    D.ui.menu_pick("Decorate", "Change %s..." % what)
    D.wait(lambda: D.find(A_CARD) is not None, "the selector", 60)
    D.drain()
    goto_page(D, (id_ - 1) // 8)
    D.click(A_CARD, (id_ - 1) % 8, settle=0.8)
    D.click(A_CARD, (id_ - 1) % 8, settle=0.5)
    guest(D.m, 3)
    q = None
    if D.dlg() == D_ASK:
        q = D.question()
        answer(D, ans)
    D.wait_scr(S_EDIT, "editor", 180)
    D.drain(180)
    return q


OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-place.json")


def still(D):
    D.mo.to(620, 470)
    guest(D.m, 1)
    D.drain()
    D.click(A_TAB, 0) if False else None
    return grab(D)


def star_on(D, label, tree_id, above=2):
    tx, ty = D.tree_xy(); tm = D.tree_meta()
    D.pick(10)
    D.key("Escape") if False else None
    b0 = still(D)
    it, pv, msg = place(D, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + above, label=label)
    D.key("Escape")
    b1 = still(D)
    rx, ry, rw, rh = D.room()
    d = changed(b0[ry + 3:ry + rh - 3, rx + 3:rx + rw - 3], b1[ry + 3:ry + rh - 3, rx + 3:rx + rw - 3])
    ys, xs = np.nonzero(d)
    box = (int(xs.min()) + 3, int(ys.min()) + 3, int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)) if len(xs) else None
    rep.setdefault("stars", {})[label] = dict(tree=tree_id, item=it, msg=msg, changed_box=box, tree_h=tm["h"], tflags=tm["flags"])
    print(label, rep["stars"][label], flush=True)
    if box:
        D.shot("vga-ra-star-%s" % label.replace(" ", "-"), box=(rx + box[0] - 20, ry + box[1] - 10, box[2] + 40, box[3] + 40), zoom=3, evidence=True)
    return it, box


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 8, S_EDIT); D.drain(180)
    it, box = star_on(D, "T08", 8)
    check("qa1-12: the star on the Little Pine is the small form (<= 26 px tall on the glass)",
          box is not None and box[3] <= 28 and box[2] <= 28, box)
    # T16 via Change Tree from T08 (the star comes along: re-looked)
    rep["t08_t16_q"] = chg(D, "Tree", 16, "Remap")
    sc = D.scene()
    rep["after_change_t16"] = [i for i in sc["items"] if i["def_"] == 10]
    D.chord("ControlLeft", "KeyZ") if False else None
    # measure the star now present on T16 by removing it and diffing
    st = [i for i in sc["items"] if i["def_"] == 10]
    if st:
        b1 = still(D)
        D.click_at(*item_centre(D, st[0])); D.key("Delete")
        b0 = still(D)
        rx, ry, rw, rh = D.room()
        d = changed(b0[ry + 3:ry + rh - 3, rx + 3:rx + rw - 3], b1[ry + 3:ry + rh - 3, rx + 3:rx + rw - 3])
        ys, xs = np.nonzero(d)
        box16c = (int(xs.min()) + 3, int(ys.min()) + 3, int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)) if len(xs) else None
        rep["t16_after_change_box"] = box16c
        check("qa1-12: after Change Tree T08 -> T16 the star is still the small form", box16c and box16c[3] <= 28, box16c)
    it, box = star_on(D, "T16", 16)
    check("qa1-12: the star on the Tabletop Tree is the small form", box is not None and box[3] <= 28 and box[2] <= 28, box)
    # a second topper on a one-topper tree (T16 ntop?)
    tm = D.tree_meta(); tx, ty = D.tree_xy()
    rep["t16_ntop"] = tm["ntop"]
    it2, pv, msg = place(D, 11, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2, expect=False, label="second topper on T16")
    rep["one_topper_msg"] = msg
    check("qa1-03: a second topper on a one-topper tree says so (not 'Both')", "both" not in msg.lower() and msg != "", msg)
    D.key("Escape")
    # Classic Fir: the big star, aimed 4 px ABOVE the tip (qa1-08)
    rep["t16_t01_q"] = chg(D, "Tree", 1, "Remove")
    it, box = star_on(D, "T01 4px above the tip", 1, above=-4)
    check("qa1-08: a star 4 px above the Classic Fir's tip is accepted and snaps",
          it is not None and (it["x"], it["y"]) == tuple(D.tree_meta()["tops"][0][:2]), (it, rep["stars"]["T01 4px above the tip"]["msg"]))
    check("qa1-12: on T01 it is the big form (> 30 px tall)", box is not None and box[3] > 30, box)
    # qa2-14 / XT_R_HIDDEN: a wreath wholly behind the tree
    tx, ty = D.tree_xy(); tm = D.tree_meta()
    grid = D.surface()
    tsrc = src("T", 1)
    cand = []
    for cy in range(0, 42):
        for cx in range(0, 56):
            if grid[cy][cx] != 1:
                continue
            lx, ly = cx * 8 + 4, cy * 8 + 4
            # well inside the tree's opaque pixels (a wreath is ~ 32 px)
            ok = True
            for dx in (-14, 0, 14):
                for dy in (-14, 0, 14):
                    px, py = lx + dx - tx, ly + dy - ty
                    if not (0 <= px < tsrc.shape[1] and 0 <= py < tsrc.shape[0]) or tsrc[py][px] == 13:
                        ok = False
            if ok:
                cand.append((lx, ly))
    rep["hidden_candidates"] = len(cand)
    if cand:
        lx, ly = cand[len(cand) // 2]
        it, pv, msg = place(D, 25, lx, ly, expect=False, label="wreath wholly behind the tree")
        rep["hidden_msg"] = msg
        check("qa2-14: the refusal reads 'The tree would hide that.'", msg == "The tree would hide that.", msg)
        D.shot("vga-ra-hidden-refusal", box=(0, 38, 640, 416), evidence=True)
    else:
        check("a wall point wholly behind the Classic Fir was found", False, "none")
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
