#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_xtfeel.py - qa1: what a player FEELS on the 4.77 MHz VGA XT.

Guest seconds (MartyPC's cycle counter) from an input to (a) its first
visible state change and (b) the package going idle (render queue empty,
nothing loading). Not the runtime lane's formal stopwatch - a player's
stopwatch: press, wait, see.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-xtfeel.json")
rep = {}


def cyc(m):
    return int(m.status()["cycles"])


def timed(D, name, act, changed=None, limit=120):
    """act may be a (pre, act) pair: pre (the pointer's travel) is not timed"""
    m = D.m
    if isinstance(act, tuple):
        act[0]()
        guest(m, 0.3)
        act = act[1]
    c0 = cyc(m)
    act()
    c_in = cyc(m)
    first = None
    while True:
        c = cyc(m)
        t = (c - c0) / M.GUEST_HZ
        if first is None and changed is not None and changed():
            first = t
        if D.idle() and (changed is None or first is not None):
            break
        if t > limit:
            break
    idle = (cyc(m) - c0) / M.GUEST_HZ
    rep[name] = dict(first_s=None if first is None else round(first, 2), idle_s=round(idle, 2),
                     input_s=round((c_in - c0) / M.GUEST_HZ, 2))
    print("%-40s input %.2f  first %s  idle %.2f s" % (name, rep[name]["input_s"], rep[name]["first_s"], idle), flush=True)
    guest(m, 0.5)


def press(D, key):
    return lambda: D.ui.press(key, done=False)


def click(D, a, n=None):
    """(move the pointer onto the widget, then click it): only the click is timed"""
    def pt():
        w = D.find(a, n)
        return w["x"] + w["w"] // 2, w["y"] + w["h"] // 2
    return (lambda: D.mo.to(*pt()), lambda: D.mo.click(*pt()))


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        timed(D, "New Scene -> space selector drawn", click(D, A_NEW), lambda: D.scr() == S_SPACE)
        timed(D, "space PgDn (page 2)", press(D, "PageDown"), lambda: D.word("_xu_spage") == 1)
        timed(D, "space PgUp (page 1)", press(D, "PageUp"), lambda: D.word("_xu_spage") == 0)
        timed(D, "space Right (select next card)", press(D, "ArrowRight"), lambda: D.word("_xu_selroom") == 2)
        timed(D, "space Left", press(D, "ArrowLeft"), lambda: D.word("_xu_selroom") == 1)
        D.click(A_CARD, 3)                     # London: it has a fireplace
        timed(D, "Use This Space -> tree selector", click(D, A_USE), lambda: D.scr() == S_TREE)
        timed(D, "Use This Tree -> editor ready (load)", click(D, A_USE), lambda: D.scr() == S_EDIT, limit=180)
        timed(D, "tab Tree -> Room", click(D, A_TAB, 1), lambda: D.word("_xu_tab") == 1)
        timed(D, "tab Room -> Tree", click(D, A_TAB, 0), lambda: D.word("_xu_tab") == 0)
        timed(D, "pick Bauble cell", click(D, A_CELL, 0), lambda: D.tool() == 1)
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        c = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))[0]
        x, y = D.disp(tx + c[0] * 4 + 2, ty + c[1] * 4 + 1)
        timed(D, "move pointer onto the tree (preview)", lambda: D.mo.to(x, y), lambda: D.preview()["on"] == 1)
        n0 = D.scene()["n"]
        timed(D, "click: place a bauble", lambda: D.mo.click(x, y), lambda: D.scene()["n"] == n0 + 1)
        c2 = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 3))[0]
        x2, y2 = D.disp(tx + c2[0] * 4 + 2, ty + c2[1] * 4 + 1)
        timed(D, "click: place a 2nd bauble", (lambda: D.mo.to(x2, y2), lambda: D.mo.click(x2, y2)),
              lambda: D.scene()["n"] == n0 + 2)
        D.key("Escape")
        D.chord("ControlLeft", "KeyZ")
        D.click(A_CELL, 0)
        timed(D, "Esc: drop the tool", press(D, "Escape"), lambda: D.tool() == 0)
        it = D.scene()["items"][0]
        px_, py_ = item_centre(D, it)
        timed(D, "click an item: select it", (lambda: D.mo.to(px_, py_), lambda: D.mo.click(px_, py_)),
              lambda: D.word("_xt_sel") >= 0)
        timed(D, "Right arrow: nudge 1 px", press(D, "ArrowRight"),
              lambda: D.scene()["items"][0]["x"] == it["x"] + 1)
        timed(D, "Del: remove it", press(D, "Delete"), lambda: D.scene()["n"] == n0)
        D.chord("ControlLeft", "KeyZ")
        D.key("Escape")
        timed(D, "Undo button", click(D, A_UNDO), lambda: D.scene()["n"] == n0)
        D.click(A_TAB, 1)
        timed(D, "Fire on", click(D, A_FIRE), lambda: D.scene()["fire"] == 1)
        timed(D, "Fire off", click(D, A_FIRE), lambda: D.scene()["fire"] == 0)
        timed(D, "Snow on", click(D, A_SNOW), lambda: D.scene()["snow"] == 1)
        guest(m, 5)
        timed(D, "Snow off", click(D, A_SNOW), lambda: D.scene()["snow"] == 0)
        timed(D, "Save dialog opens", click(D, A_SAVE), lambda: D.dlg() == D_SAVE)
        timed(D, "Save dialog Cancel", click(D, A_CANCEL), lambda: D.dlg() == D_NONE)
        timed(D, "Celebrate!", click(D, A_CELEB), lambda: D.scr() == S_CELEB)
        timed(D, "Esc back to the editor", press(D, "Escape"), lambda: D.scr() == S_EDIT)
        timed(D, "F: full screen", press(D, "KeyF"), lambda: D.word("_xt_full") == 1)
        timed(D, "Esc: back to the window", press(D, "Escape"), lambda: D.word("_xt_full") == 0)
        timed(D, "Help (F1)", press(D, "F1"), lambda: D.dlg() == D_HELP)
        timed(D, "Help closed (Esc)", press(D, "Escape"), lambda: D.dlg() == D_NONE)
        # idle: does an unchanged scene draw? (rows composed in 10 s)
        rows0 = D.word("_xt_pf_rows")
        guest(m, 10)
        rep["idle_10s_rows_composed"] = (D.word("_xt_pf_rows") - rows0) & 0xFFFF
        print("idle 10 s: rows composed", rep["idle_10s_rows_composed"])
    json.dump(rep, open(OUT, "w"), indent=1)


if __name__ == "__main__":
    main()
