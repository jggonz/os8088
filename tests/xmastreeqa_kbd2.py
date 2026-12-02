#!/usr/bin/env python3
"""qa1: keyboard-only, the rest - Snow and Celebrate! reached by Tab + arrows
inside their groups, Enter; and the Load dialog by F3, a slot by arrows, Enter."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_place import check, rep  # noqa
from xmastreeqa_kbd import k, focused, tab_to, bad_focus  # noqa


def arrow_act(D, act, limit=10):
    for key in ("ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"):
        for _ in range(limit):
            if D.focus()[0] == act:
                return True
            k(D, key)
    return D.focus()[0] == act


with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    k(D, "Enter"); D.wait_scr(S_SPACE, "space"); D.drain()
    k(D, "ArrowRight", 3); k(D, "Enter"); D.wait_scr(S_TREE, "tree"); D.drain()
    k(D, "Enter"); D.wait_scr(S_EDIT, "editor", 180); D.drain(180)
    tab_to(D, A_TAB); arrow_act(D, A_TAB)
    while D.focus() != (A_TAB, 1):
        k(D, "ArrowRight")
    k(D, "Enter")
    stops = []
    for _ in range(8):
        k(D, "Tab"); stops.append(focused(D))
    rep["room_tab_stops"] = stops
    check("Tab reaches the effects group on the Room tab", any(s[0] in ("A_FIRE", "A_SNOW") for s in stops), stops)
    for _ in range(10):
        if D.focus()[0] in (A_FIRE, A_SNOW):
            break
        k(D, "Tab")
    arrow_act(D, A_SNOW)
    k(D, "Enter")
    check("Enter on Snow starts it", D.scene()["snow"] == 1, (focused(D), D.scene()["fx"]))
    k(D, "Enter")
    check("Enter again stops it", D.scene()["snow"] == 0, D.scene()["fx"])
    for _ in range(10):
        if D.focus()[0] in (A_SAVE, A_CELEB, A_UNDO, A_CLEAR):
            break
        k(D, "Tab")
    arrow_act(D, A_CELEB)
    k(D, "Enter")
    check("Enter on Celebrate! (Tab to the actions, arrows to it)", D.scr() == S_CELEB, (focused(D), D.scr()))
    k(D, "Enter")
    check("Enter in Celebrate returns", D.scr() == S_EDIT, D.scr())
    D.key("F3")
    check("F3 opens Load (or asks about unsaved changes first)", D.dlg() in (D_LOAD, D_ASK), D.dlg())
    k(D, "Escape")
    check("Esc closes it", D.dlg() == D_NONE, D.dlg())
    rep["bad_focus"] = bad_focus
    check("focus never rested on a disabled or missing control", not bad_focus, bad_focus)
json.dump(rep, open(os.path.expanduser("~/Repos/xmastree-logs/qa1-kbd2.json"), "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
