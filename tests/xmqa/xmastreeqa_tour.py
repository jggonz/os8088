#!/usr/bin/env python3
"""xmastreeqa_tour.py - qa1: Welcome, both selectors, and every room and tree.

MartyPC VGA XT (os8088_xt_vga_144), the installed 1.44 MB distribution
(build/xmastree.img) in B:.

  1. Welcome: its buttons and their disabled states.
  2. Space and tree selectors: both pages, every card's label against the
     catalog, every thumbnail matched pixel-for-pixel against the committed
     thumbs/ sources (which one it is, not only that something drew), page
     arrows' disabled states, the selection kept across pages, keys
     (arrows, PgUp/PgDn, Enter, Esc).
  3. 16 New Scenes: room i with tree i. Each must start BARE (no items, fire,
     snow and lights off, revision 0); the room picture is matched against
     all 16 room sources outside the tree, the tree against all 16 tree
     sources at the room's anchors; the tree must not cover the heat opening.

Writes qa1-tour.json under $XMQA_CAPTURES/qa1 (default build/xmqa-captures/qa1) and the shots.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa1_lib import *  # noqa
sys.path.insert(0, os.path.join(ROOT, "tests", "xmrt"))
from xmperf import heap, ours  # noqa

OUT = qa1_out("qa1-tour.json")
rep = {"checks": [], "rooms": {}, "cards": {}}


def check(name, ok, detail=""):
    rep["checks"].append([name, bool(ok), detail])
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail), flush=True)


def cards(D):
    out = []
    for wd in D.labels():
        if wd["a"] == A_CARD:
            out.append(wd)
    return out


def flag(D, act, n=0):
    wd = D.find(act, n)
    return None if wd is None else wd["f"]


def goto_page(D, page):
    for _ in range(4):
        sp = D.word("_xu_spage")
        if sp == page:
            return
        D.click(A_PNEXT if sp < page else A_PPREV, settle=1.0)
    raise SystemExit("could not reach page %d" % page)


def choose(D, id_, after):
    D.wait(lambda: D.find(A_CARD) is not None, "the selector's cards", 60)
    D.drain()
    goto_page(D, (id_ - 1) // 8)
    cur = D.word("_xu_selroom" if D.scr() == S_SPACE else "_xu_seltree")
    if cur != id_:
        D.click(A_CARD, (id_ - 1) % 8, settle=0.8)
    D.click(A_CARD, (id_ - 1) % 8, settle=0.5)
    try:
        D.wait_scr(after, "the screen after the selector", 120)
    except Exception:
        D.shot("fail-choose-%d" % id_)
        print("STUCK: scr", D.scr(), "dlg", D.dlg(), "msg", D.msg(), "q", D.question(),
              "sel", D.word("_xu_selroom"), D.word("_xu_seltree"), "page", D.word("_xu_spage"),
              "widgets", [(w["act"], w["n"], w["f"], w["label"]) for w in D.labels() if w["a"]])
        raise


def selector_pages(D, kind, names):
    """both pages of the selector now open; kind 'R' or 'T'"""
    tag = "space" if kind == "R" else "tree"
    goto_page(D, 0)
    D.drain(120)
    for page in (0, 1):
        goto_page(D, page)
        D.drain(120)
        guest(D.m, 2)
        cs = cards(D)
        labels = [c["label"] for c in cs]
        want = names[page * 8:page * 8 + 8]
        check("%s p%d card labels" % (tag, page + 1), labels == want, labels)
        check("%s p%d prev arrow %s" % (tag, page + 1, "disabled" if page == 0 else "enabled"),
              bool(flag(D, A_PPREV) & F_DIS) == (page == 0), flag(D, A_PPREV))
        check("%s p%d next arrow %s" % (tag, page + 1, "disabled" if page == 1 else "enabled"),
              bool(flag(D, A_PNEXT) & F_DIS) == (page == 1), flag(D, A_PNEXT))
        w, h, px = D.frame()
        D.shot("vga-%s-p%d" % (tag, page + 1), box=(0, 38, 640, 416), evidence=True)
        for c in cs:
            idx = to_index(w, h, px, (c["x"], c["y"], c["w"], c["h"]))
            got = find_thumb(idx, kind)
            id_ = page * 8 + c["n"] + 1
            rep["cards"]["%s%02d" % (kind, id_)] = [c["label"], got]
            check("%s card %s%02d thumbnail is its own" % (tag, kind, id_), got[0] == id_ and got[1] > 0.97,
                  "best=%s score=%s runner-up=%s" % got)
        st = D.status()
        print("  status:", st, " text bars:", [x["label"] for x in D.labels() if x["kind"] == "TEXTBAR"])


def main():
    t0 = time.time()
    with session(launch=False) as (ui, D):
        m = D.m
        h0 = heap(ui)
        D.win = ui.open("XMASTREE.O88")
        D.wait_scr(S_WELCOME, "the Welcome screen")
        M.until(m, lambda _: D.find(A_NEW) is not None, "New Scene", guest=60)
        D.drain(60)
        guest(m, 2)
        wl = {x["act"]: (x["label"], x["f"]) for x in D.labels() if x["kind"] in ("BTN", "IBTN")}
        rep["welcome"] = wl
        print("welcome", wl)
        for a in ("A_NEW", "A_CONT", "A_LOAD", "A_SETT", "A_HELP", "A_QUIT"):
            check("welcome has %s" % a, a in wl, wl.get(a))
        check("Continue disabled with no saved scene", wl.get("A_CONT", ("", 0))[1] & F_DIS, wl.get("A_CONT"))
        check("Welcome focus on New Scene", D.focus() == (A_NEW, 0), D.focus())
        D.shot("vga-welcome", box=(0, 38, 640, 416), evidence=True)

        # ---- space selector ----
        D.key("Enter", 2)                            # focus is on New Scene
        D.wait_scr(S_SPACE, "the space selector (Enter on New Scene)")
        check("Enter on Welcome opens the space selector", True)
        selector_pages(D, "R", ROOMS)
        # selection kept across pages
        goto_page(D, 1)
        D.click(A_CARD, 6, settle=1.0)               # Rome
        check("click selects Rome (15)", D.word("_xu_selroom") == 15, D.word("_xu_selroom"))
        status_rome = D.msg()
        check("status names the room label", "Courtyard" in status_rome, status_rome)
        D.click(A_PPREV, settle=1.0)
        on0 = [c["n"] for c in cards(D) if c["f"] & F_ON]
        check("page 1: no card shown selected while Rome is", on0 == [] and D.word("_xu_selroom") == 15, on0)
        D.click(A_PNEXT, settle=1.0)
        on1 = [c["n"] for c in cards(D) if c["f"] & F_ON]
        check("back on page 2 Rome is still selected", on1 == [6], on1)
        # keys
        D.key("ArrowLeft")
        check("Left moves the selection to Barcelona/Tokyo (14)", D.word("_xu_selroom") == 14, D.word("_xu_selroom"))
        D.key("ArrowUp")
        check("Up moves it a row (10)", D.word("_xu_selroom") == 10, D.word("_xu_selroom"))
        D.key("ArrowLeft")
        D.key("ArrowLeft")                           # 8: across the page boundary
        check("Left at a page's first card pages back (8, page 1)",
              D.word("_xu_selroom") == 8 and D.word("_xu_spage") == 0,
              (D.word("_xu_selroom"), D.word("_xu_spage")))
        D.key("PageDown")
        check("PgDn pages forward", D.word("_xu_spage") == 1, (D.word("_xu_selroom"), D.word("_xu_spage")))
        D.key("PageUp")
        check("PgUp pages back", D.word("_xu_spage") == 0, (D.word("_xu_selroom"), D.word("_xu_spage")))
        fa = D.focus()
        check("focus is on a card", fa[0] == A_CARD, fa)
        D.key("Escape", 2)
        check("Esc from the space selector returns to Welcome", D.scr() == S_WELCOME, D.scr())
        D.click(A_NEW, settle=2)
        D.wait_scr(S_SPACE, "space selector again")
        check("the selection survived Esc and re-entry", D.word("_xu_selroom") in (8,), D.word("_xu_selroom"))
        # Use This Space with Kyiv
        goto_page(D, 0)
        D.click(A_CARD, 0, settle=1.0)
        D.click(A_USE, settle=2)
        D.wait_scr(S_TREE, "the tree selector (Use This Space)")
        check("Use This Space opens the tree selector", True)
        selector_pages(D, "T", TREES)
        goto_page(D, 0)
        D.key("Escape", 2)
        check("Esc from the tree selector goes back to the space selector", D.scr() == S_SPACE, D.scr())
        D.key("Escape", 2)
        check("Esc again reaches Welcome", D.scr() == S_WELCOME, D.scr())

        # ---- 16 rooms x 16 trees, each a New Scene ----
        for i in range(1, 17):
            # a fresh instance per scene: a second New Scene in one instance
            # is refused for memory on this machine (qa1-01); quitting and
            # relaunching also checks that close gives every claim back
            ui.menu_pick("File", "Quit  Ctrl+Q")
            M.until(m, lambda _: "Christmas Tree Decorator" not in ui.titles(),
                    "the window to close", guest=30)
            guest(m, 1)
            left = ours(h0, heap(ui))
            check("close #%d gives back every claim" % i, not [c for c in left if c["owner"] != "FB10"], left)
            D.win = ui.open("XMASTREE.O88")
            D.wait_scr(S_WELCOME, "welcome", 60)
            M.until(m, lambda _: D.find(A_NEW) is not None, "New Scene", guest=60)
            D.drain()
            D.click(A_NEW, settle=1.5)
            D.wait_scr(S_SPACE, "space selector", 60)
            choose(D, i, S_TREE)
            choose(D, i, S_EDIT)
            D.drain(180)
            guest(m, 2)
            sc = D.scene()
            rm, tm = D.room_meta(), D.tree_meta()
            bare = sc["n"] == 0 and sc["fx"] == 0 and sc["rev"] == 0 and sc["saved"] == 0
            check("R%02d/T%02d scene starts bare" % (i, i), bare and sc["room"] == i and sc["tree"] == i,
                  {k: sc[k] for k in ("room", "tree", "anchor", "fx", "n", "rev", "saved", "name")})
            w, h, px = D.frame()
            rx, ry, rw, rh = D.room()
            D.shot("room-R%02d-T%02d" % (i, i), box=(rx, ry, rw, rh))
            idx = to_index(w, h, px, (rx, ry, rw, rh))
            ident = identify(idx, i, i, rm["anchors"])
            r_ok = ident["room"][0] == i and ident["room"][1] > 0.97
            t_ok = ident["tree"][0] == i and ident["tree"][3] > 0.97
            check("R%02d room art is its own" % i, r_ok, ident["room"])
            check("T%02d tree art is its own" % i, t_ok, ident["tree"])
            hx, hy, hw, hh = rm["heat"]
            cover = None
            if rm["flags"] & 1 and hw > 0:
                import numpy as np
                t, tx, ty, _ = ident["tree"]
                s = src("T", t)
                lay = np.zeros((336, 448), dtype=bool)
                lay[ty:ty + s.shape[0], tx:tx + s.shape[1]] = s != 13
                cover = int(lay[hy:hy + hh, hx:hx + hw].sum())
                check("R%02d tree does not cover the heat opening" % i, cover == 0,
                      "heat=%s tree at %s covers %d px" % (rm["heat"], (tx, ty), cover))
            fire = D.find(A_FIRE)
            rep["rooms"]["R%02d" % i] = dict(scene=sc, meta=rm, tmeta=tm, ident=ident, heat_cover=cover,
                                              fire_widget=fire and fire["f"], fire_label=fire and D.msg())
            print("   room meta", rm, "tree meta", tm, flush=True)
        rep["elapsed_host_s"] = round(time.time() - t0)
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
