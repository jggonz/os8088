#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. qa1 repro: a second New Scene from the editor on the 640 KB VGA XT.

Welcome -> New Scene -> Kyiv -> Classic Fir -> editor; then File > New Scene
-> Lviv -> Noble Fir. Dumps the package's heap claims before and after, and
whatever dialog appears."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa1_lib import *
sys.path.insert(0, os.path.join(ROOT, "tests", "xmrt"))
from xmperf import heap, ours
from xmastreeqa_tour import choose


def claims(ui, h0):
    h = heap(ui)
    rs = h.runs()
    print("   free runs KB:", [round(p / 64.0, 1) for b, p in rs], "total", round(sum(p for b, p in rs) / 64.0, 1),
          "| after shedding purgeable:", round(sum(p for b, p in h.runs(drop_purgeable=True)) / 64.0, 1))
    c = ours(h0, h)
    return c, sum(x["bytes"] for x in c)


def free_kb(ui):
    h = heap(ui)
    return getattr(h, "free", None)


with session(launch=False) as (ui, D):
    h0 = heap(ui)
    print("heap before launch: free fields", [a for a in dir(h0) if not a.startswith("_")])
    D.win = ui.open("XMASTREE.O88")
    D.wait_scr(S_WELCOME, "welcome"); D.drain()
    print("welcome claims", claims(ui, h0))
    D.click(A_NEW); D.wait_scr(S_SPACE, "space")
    print("space selector claims", claims(ui, h0))
    choose(D, 1, S_TREE)
    print("tree selector claims", claims(ui, h0))
    choose(D, 1, S_EDIT)
    D.drain(120)
    print("editor R01/T01 claims", claims(ui, h0))
    ui.menu_pick("File", "New Scene...")
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    print("space selector (2nd) claims", claims(ui, h0))
    choose(D, 2, S_TREE)
    print("tree selector (2nd) claims", claims(ui, h0))
    D.click(A_CARD, 1); D.click(A_CARD, 1, settle=0.5)
    guest(D.m, 20)
    print("scr", D.scr(), "dlg", D.dlg(), "q", D.question(), "msg", D.msg(), "xp_err", D.word("_xp_err"))
    print("after Use claims", claims(ui, h0))
    D.shot("newscene-mem", box=(0, 38, 640, 416))
    # after the refusal: is the old scene intact, and do the other routes work?
    D.click(A_ANS, 0, settle=2)
    print("after OK: scr", D.scr(), "dlg", D.dlg(), "scene", {k: v for k, v in D.scene().items() if k != "items"})
    D.shot("newscene-mem-after-ok", box=(0, 38, 640, 416))
    if D.scr() != S_EDIT:
        D.key("Escape"); D.key("Escape")
    print("now: scr", D.scr(), "dlg", D.dlg())
