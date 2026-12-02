#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_reverify.py - qa1: re-verify qa1-01 (a second and later New
Scene from the editor refused for memory) on the 640 KB VGA XT, plus Change
Space / Change Tree to the biggest packs, in ONE instance.

Eight New Scenes in a row from the editor, each to a different room and tree
(both pages of each selector), one of them from a decorated, unsaved scene
(answered Don't save). Each must land in the editor with the chosen room and
tree, bare, with no DISK / memory dialog; the package's claims are logged."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
sys.path.insert(0, os.path.join(ROOT, "tests", "xmrt"))
from xmperf import heap, ours  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_edit import change, answer  # noqa

PAIRS = [(1, 1), (2, 2), (12, 14), (6, 9), (16, 16), (9, 3), (4, 11), (13, 7)]


def kb(ui, h0):
    c = ours(h0, heap(ui))
    return len(c), round(sum(x["bytes"] for x in c) / 1024.0, 1)


with session(launch=False) as (ui, D):
    m = D.m
    h0 = heap(ui)
    D.win = ui.open("XMASTREE.O88")
    D.wait_scr(S_WELCOME, "welcome"); D.drain()
    D.click(A_NEW, settle=1.5)
    rep["steps"] = []
    for k, (r, t) in enumerate(PAIRS):
        if k:
            if k == 3:                                 # a decorated, unsaved scene first
                tx, ty = D.tree_xy(); tm = D.tree_meta()
                place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="lights before New Scene")
                D.key("Escape")
            ui.menu_pick("File", "New Scene...")
            guest(m, 2)
            if D.dlg() == D_ASK:
                rep["unsaved_q"] = D.question()
                answer(D, "Don")
            D.wait(lambda: D.find(A_CARD) is not None, "space cards", 60)
            D.drain()
        try:
            choose(D, r, S_TREE)
            choose(D, t, S_EDIT)
            D.drain(180)
        except Exception as e:
            rep.setdefault("errors", []).append(str(e)[:300])
        guest(m, 2)
        sc = D.scene()
        st = dict(pair=(r, t), scr=D.scr(), dlg=D.dlg(), room=sc["room"], tree=sc["tree"], n=sc["n"],
                  msg=D.msg(), xp_err=D.word("_xp_err") if "_xp_err" in D.S else None, claims=kb(ui, h0))
        rep["steps"].append(st)
        print(st, flush=True)
        ok = st["scr"] == S_EDIT and st["dlg"] == D_NONE and (sc["room"], sc["tree"]) == (r, t) and sc["n"] == 0
        check("New Scene #%d -> %s + %s lands in the editor, bare, no refusal" % (k + 1, ROOMS[r - 1], TREES[t - 1]), ok, st)
        if not ok:
            D.shot("reverify-fail-%d" % (k + 1), box=(0, 38, 640, 416))
            if D.dlg() != D_NONE:
                D.key("Escape")
            break
    # Change Space / Change Tree to big ones in the same instance
    if all(c[1] for c in rep["checks"]):
        for what, card, page in (("Space", 0, 1), ("Tree", 0, 1)):
            change(D, what, card, page)
            guest(m, 3)
            if D.dlg() == D_ASK:
                answer(D, "Remap" if what == "Tree" else "Keep")
            D.wait_scr(S_EDIT, "editor", 180)
            D.drain(180)
            sc = D.scene()
            st = dict(change=what, dlg=D.dlg(), room=sc["room"], tree=sc["tree"], msg=D.msg(), claims=kb(ui, h0))
            rep["steps"].append(st)
            check("Change %s to page 2's first card in the same instance" % what,
                  D.dlg() == D_NONE and ((what == "Space" and sc["room"] == 9) or (what == "Tree" and sc["tree"] == 9)), st)
    D.chord("ControlLeft", "KeyQ")
    guest(m, 3)
    if D.dlg() == D_ASK:
        answer(D, "Don")
    M.until(m, lambda _: "Christmas Tree Decorator" not in ui.titles(), "closed", guest=60)
    guest(m, 1)
    left = [c for c in ours(h0, heap(ui)) if c["owner"] != "FB10"]
    check("Quit gives back every claim", not left, left)
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-reverify.json"), "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
