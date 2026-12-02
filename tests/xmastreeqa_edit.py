#!/usr/bin/env python3
"""xmastreeqa_edit.py - qa1: undo/redo, Clear Room, changing the tree and the
room, the 128-item limit and a second instance, on the 640 KB VGA XT.

London (R04) with the Classic Fir (T01).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-edit.json")


def items(D):
    return sorted((i["def_"], i["var"], i["x"], i["y"], i["attach"]) for i in D.scene()["items"])


def ask(D):
    try:
        D.wait_dlg(D_ASK, "a question", 30)
    except Exception:
        D.shot("fail-ask-%d" % D.word("_xt_rev"), box=(0, 38, 640, 416))
        print("NO QUESTION: scr", D.scr(), "dlg", D.dlg(), "msg", D.msg(), "q", D.question(),
              "scene", {k: v for k, v in D.scene().items() if k != "items"}, flush=True)
        raise
    D.drain()
    q = D.question()
    ans = [(w["n"], w["label"], w["f"]) for w in D.labels() if w["a"] == A_ANS]
    return q, ans


def answer(D, label):
    for w in D.labels():
        if w["a"] == A_ANS and w["label"].lower().startswith(label.lower()):
            D.click(A_ANS, w["n"], settle=1.5)
            return w
    raise SystemExit("no answer %r in %s" % (label, [w["label"] for w in D.labels() if w["a"] == A_ANS]))


def change(D, what, card, page=0):
    D.drain()
    try:
        D.ui.menu_pick("Decorate", "Change %s..." % what)
    except Exception:                       # a busy guest (fire at High) can miss the drop: once more
        D.mo.to(620, 470)
        guest(D.m, 2)
        D.drain()
        D.ui.menu_pick("Decorate", "Change %s..." % what)
    D.wait(lambda: D.find(A_CARD) is not None, "the selector", 60)
    D.drain()
    while D.word("_xu_spage") < page:
        D.click(A_PNEXT)
    D.click(A_CARD, card)
    D.click(A_CARD, card, settle=0.5)


def chg(D, what, id_, ans):
    """Decorate > Change <what>... -> card id_ (1-based, any page) -> answer
    the question if one comes; returns the question's lines (None if none)"""
    from xmastreeqa_tour import goto_page
    D.drain()
    D.ui.menu_pick("Decorate", "Change %s..." % what)
    D.wait(lambda: D.find(A_CARD) is not None, "the selector", 60)
    D.drain()
    goto_page(D, (id_ - 1) // 8)
    scr = D.scr()
    D.click(A_CARD, (id_ - 1) % 8, settle=0.8)
    guest(D.m, 1)
    if D.scr() == scr and D.dlg() == D_NONE and D.find(A_CARD, (id_ - 1) % 8) is not None:
        D.click(A_CARD, (id_ - 1) % 8, settle=0.5)   # the first click selected it: the second uses it
    guest(D.m, 3)
    q = None
    if D.dlg() == D_ASK:
        q = D.question()
        answer(D, ans)
    if not ans.lower().startswith("cancel"):
        D.wait_scr(S_EDIT, "editor", 180)
        D.drain(180)
    return q


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        D.click(A_NEW, settle=1.5)
        choose(D, 4, S_TREE)
        choose(D, 1, S_EDIT)
        D.drain(180)
        rm, tm = D.room_meta(), D.tree_meta()
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        spots = sorted(cells, key=lambda c: (c[1] * 7 + c[0] * 13) % 101)
        grid = D.surface()
        floor = [(cx * 8 + 4, cy * 8 + 4) for cy in range(30, 42) for cx in range(2, 54)
                 if grid[cy][cx] == 2 and not (tx - 20 <= cx * 8 <= tx + tm["w"] + 20)]
        # ---- 22 placements: tree ornaments and floor gifts alternately
        k = 0
        for i in range(22):
            if i % 2 == 0:
                s = spots[i * 3]
                place(D, 1 + (i // 2) % 9, tx + s[0] * 4 + 2, ty + s[1] * 4 + 1, label="tree item %d" % i)
            else:
                f = floor[(i * 17) % len(floor)]
                place(D, 20 + (i // 2) % 4, f[0], f[1], label="floor item %d" % i)
        D.key("Escape")
        n22 = D.scene()["n"]
        hc, hn = D.word("_xt_hc"), D.word("_xt_hn")
        check("22 placements stored", n22 == 22, n22)
        check("history holds them (applied %d, stored %d)" % (hc, hn), hc == hn and hc >= 22, (hc, hn))
        snap22 = items(D)
        undo = D.find(A_UNDO)
        check("Undo is enabled", undo and not undo["f"] & F_DIS, undo)
        for j in range(20):
            D.chord("ControlLeft", "KeyZ", settle=0.3)
        n2 = D.scene()["n"]
        check("20 x Ctrl+Z undoes 20 placements", n2 == n22 - 20, (n22, n2, D.msg()))
        for j in range(5):
            D.chord("ControlLeft", "KeyY", settle=0.3)
        n7 = D.scene()["n"]
        check("5 x Ctrl+Y redoes 5", n7 == n2 + 5, n7)
        check("redo still available", D.word("_xt_hn") - D.word("_xt_hc") == 15, (D.word("_xt_hc"), D.word("_xt_hn")))
        f = floor[3]
        place(D, 30, f[0], f[1], label="a new edit after undo")
        D.key("Escape")
        check("a new edit discards the redo tail", D.word("_xt_hn") == D.word("_xt_hc"), (D.word("_xt_hc"), D.word("_xt_hn")))
        D.chord("ControlLeft", "KeyY")
        check("Ctrl+Y now does nothing", D.scene()["n"] == n7 + 1, (D.scene()["n"], D.msg()))
        # menus mirror the state
        # ---- Clear Room: Cancel, then Clear, then Undo
        D.click(A_TAB, 1)
        D.click(A_SNOW)
        before = items(D)
        fx_before = D.scene()["fx"]
        D.click(A_CLEAR)
        q, ans = ask(D)
        rep["clear_q"] = [q, ans]
        D.shot("vga-clear-confirm", box=(0, 38, 640, 416), evidence=True)
        answer(D, "Cancel")
        check("Clear Room > Cancel changes nothing", items(D) == before and D.scene()["fx"] == fx_before, D.msg())
        D.click(A_CLEAR)
        ask(D)
        answer(D, "Clear")
        sc = D.scene()
        check("Clear Room clears decorations and effects, keeps room and tree",
              sc["n"] == 0 and sc["fx"] == 0 and sc["room"] == 4 and sc["tree"] == 1, {k: sc[k] for k in ("n", "fx", "room", "tree")})
        guest(m, 2)
        D.drain()
        D.shot("clear-after", box="room")
        D.click(A_UNDO)
        sc = D.scene()
        check("Undo brings every item and the snow back", items(D) == before and sc["fx"] == fx_before,
              (len(items(D)), len(before), sc["fx"], fx_before))
        D.click(A_SNOW)
        # ---- Change Tree: Cancel / Remap / Remove. The question is only asked
        # when a remap would lose something (xu_sel_use), so fill every drape
        # path of the Classic Fir (the Little Pine has fewer) and both toppers
        for k2 in range(tm["ndrape"]):
            place(D, 13 + (k2 % 2), tx + tm["w"] // 2, ty + 40 + k2 * (tm["h"] - 80) // max(1, tm["ndrape"]),
                  label="garland %d of %d" % (k2 + 1, tm["ndrape"]))
        for k2 in range(tm["ntop"]):
            place(D, 10, tx + tm["tops"][k2][0], ty + tm["tops"][k2][1] + 2, label="topper %d" % (k2 + 1))
        hx, hy, hw, hh = rm["heat"]
        mant = [s_ for s_ in rm["shelves"] if s_[0] <= hx <= s_[1]] or rm["shelves"]
        place(D, 26, (mant[0][0] + mant[0][1]) // 2, mant[0][2] + 2, label="stocking on the mantel")
        D.key("Escape")
        before = items(D)
        ntree = sum(1 for i in D.scene()["items"] if i["attach"] & 15 >= 4)
        change(D, "Tree", 7)                       # Little Pine (T08): a small tree
        q, ans = ask(D)
        rep["tree_q"] = [q, ans]
        print("tree question", q, ans)
        D.shot("vga-change-tree-q", box=(0, 38, 640, 416), evidence=True)
        answer(D, "Cancel")
        D.drain()
        sc = D.scene()
        check("Change Tree > Cancel leaves everything untouched", items(D) == before and sc["tree"] == 1,
              (sc["tree"], len(items(D))))
        rep["tree_cancel_screen"] = D.scr()
        if D.scr() == S_TREE:                       # Cancel leaves the tree selector up: Back
            D.key("Escape")
            D.wait_scr(S_EDIT, "Back to the editor")
        check("...and Back returns to the editor unchanged", D.scr() == S_EDIT and items(D) == before, D.scr())
        change(D, "Tree", 7)
        q, ans = ask(D)
        answer(D, "Remap")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        sc = D.scene()
        kept = sum(1 for i in sc["items"] if i["attach"] & 15 >= 4)
        import re
        nums = [int(x) for x in re.findall(r"\d+", " ".join(q))]
        check("Remap onto the Little Pine", sc["tree"] == 8, sc["tree"])
        check("the prompt's count matches what Remap removed", (ntree - kept) in nums or (ntree - kept == 0 and not nums),
              "tree items %d -> %d; prompt %s" % (ntree, kept, q))
        gw2, gh2, cells2 = D.canopy()
        float_ = [i for i in sc["items"] if i["attach"] & 15 == 4 and (i["x"] // 4, i["y"] // 4) not in cells2]
        check("no remapped ornament floats off the new canopy", not float_, float_)
        D.shot("remap-little-pine", box="room")
        D.click(A_UNDO)
        D.drain(180)
        check("Undo of the tree change restores the Classic Fir and its items", D.scene()["tree"] == 1 and items(D) == before,
              (D.scene()["tree"], len(items(D)), len(before)))
        change(D, "Tree", 7)
        ask(D)
        answer(D, "Remove")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        sc = D.scene()
        check("Remove tree decorations: tree items gone, room items kept",
              sc["tree"] == 8 and all(i["attach"] & 15 < 4 for i in sc["items"]) and
              len(sc["items"]) == len(before) - ntree, (sc["tree"], len(sc["items"]), len(before), ntree))
        # the small tree: toppers in their small form
        tm8 = D.tree_meta()
        tx8, ty8 = D.tree_xy()
        it, pv, msg = place(D, 10, tx8 + tm8["tops"][0][0], ty8 + tm8["tops"][0][1] + 2, label="star on the Little Pine")
        rep["little_pine_topper"] = dict(item=it, small_flag=tm8["flags"] & 1)
        D.key("Escape")
        D.shot("vga-small-topper", box=(tx8 - 10, 38 + ty8 - 50, tm8["w"] + 20, 100), zoom=3, evidence=True)
        # ---- Change Space: Cancel / Keep what fits / Start bare
        before = items(D)
        change(D, "Space", 0)                      # Kyiv
        q, ans = ask(D)
        rep["room_q"] = [q, ans]
        print("room question", q, ans)
        answer(D, "Cancel")
        D.drain()
        if D.scr() == S_SPACE:
            D.key("Escape")
            D.wait_scr(S_EDIT, "Back to the editor")
        check("Change Space > Cancel leaves everything untouched", items(D) == before and D.scene()["room"] == 4)
        change(D, "Space", 0)
        ask(D)
        answer(D, "Keep")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        sc = D.scene()
        check("Keep what fits: now in Kyiv, tree items transferred", sc["room"] == 1 and
              sum(1 for i in sc["items"] if i["attach"] & 15 >= 4) == sum(1 for i in before if i[4] & 15 >= 4),
              (sc["room"], len(sc["items"])))
        grid1 = D.surface()
        floaters = [i for i in sc["items"] if i["attach"] & 15 == 2 and grid1[min(41, i["y"] // 8)][i["x"] // 8] != 2]
        check("no transferred floor item floats off the new floor", not floaters, floaters)
        D.shot("keep-what-fits-kyiv", box="room")
        change(D, "Space", 3)                      # back to London: nothing is lost, so no question
        guest(m, 3)
        rep["room_back_asked"] = D.dlg() == D_ASK
        if D.dlg() == D_ASK:
            answer(D, "Start bare")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        sc = D.scene()
        check("Change Space -> London (everything fits) offers Start bare", rep["room_back_asked"],
              {k: sc[k] for k in ("room", "tree", "n", "fx")})
        D.chord("ControlLeft", "KeyZ")
        D.drain(180)
        check("Undo of a room change returns to Kyiv with the items", D.scene()["room"] == 1, D.scene()["room"])
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
