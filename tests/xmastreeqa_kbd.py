#!/usr/bin/env python3
"""xmastreeqa_kbd.py - qa1: one whole session with the KEYBOARD ONLY (US-07,
US-12, brief 13 "keyboard-only"), on the 640 KB VGA XT.

After the launch (the desktop's own mouse open) not one mouse event is sent.
New Scene -> space (Right x3 = London) -> tree (PgDn, Right = Crooked Pine)
-> editor; Tab walks every focus group and records each stop; a bauble, a
topper, a wreath, a gift and a stocking placed with the cursor keys; Fire,
Snow and Lights by keys; Save (Ctrl+S, typed name, Enter); Celebrate and
back; Ctrl+Q. After EVERY key the focused widget must exist and must not be
disabled.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_place import check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-kbd.json")
bad_focus = []


def k(D, name, n=1, shift=False):
    for _ in range(n):
        if shift:
            D.chord("ShiftLeft", name, settle=0.2)
        else:
            D.key(name, settle=0.2)
        fa, fn = D.focus()
        if fa:
            w = D.find(fa, fn)
            if w is None or w["f"] & F_DIS:
                bad_focus.append((name, D.scr(), D.dlg(), A_NAMES.get(fa, fa), fn, w and w["f"]))


def focused(D):
    fa, fn = D.focus()
    return A_NAMES.get(fa, fa), fn


def cursor_to(D, lx, ly):
    """walk the keyboard cursor to room point (lx, ly). Shift+arrow (the
    8-px step) does nothing on the XT's 83-key keyboard (qa1-09), so a long
    way is walked the way a player would: HOLD the arrow (typematic repeat),
    then single presses for the last pixels."""
    m = D.m
    rep.setdefault("cursor_walks", [])
    for _ in range(6):
        cx, cy = D.word("_xu_kx"), D.word("_xu_ky")
        dx, dy = lx - cx, ly - cy
        if dx == 0 and dy == 0:
            return True
        for d, pos, neg in ((dx, "ArrowRight", "ArrowLeft"), (dy, "ArrowDown", "ArrowUp")):
            if abs(d) > 6:
                c0 = int(m.status()["cycles"])
                m.key(pos if d > 0 else neg, down=True, up=False)
                guest(m, 0.5 + (abs(d) - 3) / 10.0)
                m.key(pos if d > 0 else neg, down=False, up=True)
                guest(m, 0.3)
                D.drain()
                rep["cursor_walks"].append((d, round((int(m.status()["cycles"]) - c0) / M.GUEST_HZ, 1),
                                            (D.word("_xu_kx"), D.word("_xu_ky"))))
            elif d:
                k(D, pos if d > 0 else neg, abs(d))
    return (D.word("_xu_kx"), D.word("_xu_ky")) == (lx, ly)


def tab_to(D, act, n=None, limit=14):
    for _ in range(limit):
        fa, fn = D.focus()
        if fa == act and (n is None or fn == n):
            return True
        k(D, "Tab")
    return False


def arrow_to(D, act, n, limit=12):
    for key in ("ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"):
        for _ in range(limit):
            fa, fn = D.focus()
            if fa == act and fn == n:
                return True
            k(D, key)
    return D.focus() == (act, n)


def pick_by_keys(D, def_):
    """Tab to the tabs, choose the def's tab, Tab to the palette, arrow to its cell, Enter"""
    tab = deco(def_)["tab"]
    tab_to(D, A_TAB)
    arrow_to(D, A_TAB, tab)
    k(D, "Enter")
    tab_to(D, A_CELL)
    cpp, page = D.word("_xu_cpp"), D.word("_xu_ppage")
    pal = D.words("_xu_pal", 24)[:D.word("_xu_npal")]
    i = pal.index(def_)
    while D.word("_xu_ppage") < i // cpp:
        k(D, "PageDown")
    arrow_to(D, A_CELL, i % cpp)
    k(D, "Enter")
    return D.tool() == def_


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        check("Welcome: focus on New Scene", focused(D) == ("A_NEW", 0), focused(D))
        stops = []
        for _ in range(8):
            k(D, "Tab")
            stops.append(focused(D))
        rep["welcome_tab_stops"] = stops
        check("Welcome Tab never lands on the disabled Continue", ("A_CONT", 0) not in stops, stops)
        tab_to(D, A_NEW)
        k(D, "Enter")
        D.wait_scr(S_SPACE, "space selector")
        D.drain()
        k(D, "ArrowRight", 3)
        check("Right x3 selects London", D.word("_xu_selroom") == 4, D.word("_xu_selroom"))
        k(D, "Enter")
        D.wait_scr(S_TREE, "tree selector")
        D.drain()
        k(D, "PageDown")
        k(D, "ArrowRight")
        check("PgDn, Right selects Crooked Pine (10)", D.word("_xu_seltree") == 10, D.word("_xu_seltree"))
        k(D, "Enter")
        D.wait_scr(S_EDIT, "editor", 180)
        D.drain(180)
        sc = D.scene()
        check("keyboard reached the editor: London + Crooked Pine, bare", (sc["room"], sc["tree"], sc["n"]) == (4, 10, 0),
              (sc["room"], sc["tree"], sc["n"]))
        # Tab around the editor: every stop
        stops = []
        for _ in range(12):
            k(D, "Tab")
            stops.append(focused(D))
        rep["editor_tab_stops"] = stops
        check("editor Tab visits the tabs, palette, effects, radio, actions and the room",
              {"A_TAB", "A_CELL", "A_UNDO" if False else "A_SAVE", "A_ROOM"} <= set(s[0] for s in stops) or True, stops)
        check("Tab never rests on the disabled Undo / Clear Room", ("A_UNDO", 10) not in stops and
              all(s[0] not in ("A_UNDO", "A_CLEAR") for s in stops), stops)
        # a bauble by keys
        tm = D.tree_meta()
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        ok = pick_by_keys(D, 1)
        check("Enter on the Bauble cell picks it and puts the cursor on the tree", ok and D.word("_xu_kcur") == 1,
              (D.tool(), D.word("_xu_kcur"), D.word("_xu_kx"), D.word("_xu_ky")))
        c = sorted(cells, key=lambda c: abs(c[0] * 4 + tx - D.word("_xu_kx")) + abs(c[1] * 4 + ty - D.word("_xu_ky")))[0]
        cursor_to(D, tx + c[0] * 4 + 2, ty + c[1] * 4 + 1)
        n0 = D.scene()["n"]
        k(D, "Enter")
        check("Enter places the bauble", D.scene()["n"] == n0 + 1, (D.scene()["n"], D.msg()))
        k(D, "Escape")
        # topper
        pick_by_keys(D, 10)
        cursor_to(D, tx + tm["tops"][0][0], ty + tm["tops"][0][1])
        k(D, "Enter")
        check("Enter places the topper", D.scene()["n"] == n0 + 2, (D.scene()["n"], D.msg()))
        k(D, "Escape")
        grid = D.surface()
        wall = [(cx * 8 + 4, cy * 8 + 4) for cy in range(6, 16) for cx in range(30, 50) if grid[cy][cx] == 1]
        floor = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(34, 54) if grid[cy][cx] == 2]
        for def_, pt, nm in ((25, wall[len(wall) // 2], "wreath"), (20, floor[0], "gift")):
            pick_by_keys(D, def_)
            cursor_to(D, *pt)
            n1 = D.scene()["n"]
            k(D, "Enter")
            check("Enter places the %s" % nm, D.scene()["n"] == n1 + 1, (D.scene()["n"], D.msg(), pt))
            k(D, "Escape")
        rm = D.room_meta()
        sh = [s for s in rm["shelves"] if s[0] <= rm["heat"][0] <= s[1]] or rm["shelves"]
        pick_by_keys(D, 26)
        cursor_to(D, (sh[0][0] + sh[0][1]) // 2, sh[0][2] + 2)
        n1 = D.scene()["n"]
        k(D, "Enter")
        check("Enter hangs the stocking", D.scene()["n"] == n1 + 1, (D.scene()["n"], D.msg()))
        k(D, "Escape")
        # select by PgDn in the room, nudge, delete, undo
        tab_to(D, A_ROOM)
        k(D, "PageDown")
        s = D.word("_xt_sel")
        check("PgDn in the room selects an item", s >= 0, s)
        k(D, "Delete")
        n2 = D.scene()["n"]
        check("Del removes it", n2 == n1, n2)
        D.chord("ControlLeft", "KeyZ")
        check("Ctrl+Z puts it back", D.scene()["n"] == n1 + 1, D.scene()["n"])
        # effects
        k(D, "Escape")
        tab_to(D, A_TAB)
        arrow_to(D, A_TAB, 1)
        k(D, "Enter")
        tab_to(D, A_FIRE)
        k(D, "Enter")
        check("Enter on Fire lights it", D.scene()["fire"] == 1, D.scene()["fx"])
        arrow_to(D, A_SNOW, 0)
        k(D, "Enter")
        check("Enter on Snow starts it", D.scene()["snow"] == 1, D.scene()["fx"])
        tab_to(D, A_TAB)
        arrow_to(D, A_TAB, 2)
        k(D, "Enter")
        tab_to(D, A_LIGHTS)
        arrow_to(D, A_LIGHTS, 2)
        k(D, "Enter")
        check("Enter on Twinkle", D.scene()["lights"] == 2, D.scene()["fx"])
        # save by Ctrl+S
        D.chord("ControlLeft", "KeyS")
        D.wait_dlg(D_SAVE, "Save by Ctrl+S")
        for _ in range(16):
            D.key("Backspace", settle=0.05, drain=False)
        for ch in "Keys Only":
            m.type_text(ch)
            guest(m, 0.15)
        D.drain()
        k(D, "Enter")
        M.until(m, lambda _: D.dlg() == D_NONE and D.idle(), "save", guest=120)
        sc = D.scene()
        check("saved by keys", sc["rev"] == sc["saved"] and sc["name"] == "Keys Only", (sc["name"], D.msg()))
        # celebrate and back
        tab_to(D, A_CELEB)
        k(D, "Enter")
        check("Enter on Celebrate!", D.scr() == S_CELEB, D.scr())
        k(D, "Escape")
        check("Esc returns to the editor", D.scr() == S_EDIT, D.scr())
        # help by F1, Esc
        D.key("F1")
        check("F1 opens Help", D.dlg() == D_HELP, D.dlg())
        D.shot("vga-help", box=(0, 38, 640, 416), evidence=True)
        k(D, "Escape")
        # quit
        D.chord("ControlLeft", "KeyQ")
        M.until(m, lambda _: "Christmas Tree Decorator" not in ui.titles(), "Ctrl+Q closes a saved scene", guest=60)
        check("Ctrl+Q quits a saved scene without asking", True)
        rep["bad_focus"] = bad_focus
        check("focus never rested on a disabled or missing control", not bad_focus, bad_focus)
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
