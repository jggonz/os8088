#!/usr/bin/env python3
"""xmsplit.py - qa2-08's acceptance: on the 360 KB set a colour room and a
tree on DIFFERENT disks load, with at most one prompt per missing disk; a
Cancel at either prompt leaves a consistent scene; ten such changes in a
row leak no memory (DECISIONS, the load flow).

The 360 KB set: the program disk (XMASTREE.O88, XMSTART.XPK = Kyiv and the
Classic Fir), 360b (XMROOM1 = rooms 2-8, XMMONO), 360c (XMBASE = the colour
trees and Kyiv, XMROOM2 = rooms 9-16). Every colour room 2-8 with a tree
2-16 needs b AND c (the harness uses the selectors' first pages: 2-8). The harness answers each insert-disk dialog by mounting
the disk that holds the pack the dialog names (xp_err_pack), waits out the
motor (an XT has no change line), and presses Retry; it records every
prompt, so a pack asked for twice in one change is a failure.

The row `xmastreesplit` (tests/suite.py) runs all of it: ten changes, the
three Cancel cases, qa3-02 and qa1-06; any FAIL line fails it. --negative
answers every prompt with the program disk, so the same pack is asked for
again and the row must go red.

    python3 tests/xmrt/xmsplit.py [--machine os8088_xt_vga] [--n 10]
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88build  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmdrive import Drive, symbols, out_path, guest, need, S_SPACE, S_TREE, S_EDIT, A_NEW  # noqa: E402
from xmperf import heap, ours  # noqa: E402

A_ANS = 33
XU_D_DISK = 6
DISK_OF_PACK = {0: "c", 1: "b", 2: "c", 3: "b", 4: "d", 5: "a"}
PACKS = ["XMBASE", "XMROOM1", "XMROOM2", "XMMONO", "XMCGA", "XMSTART"]
SET = (("a", "xmastree360.img"), ("b", "xmastree360b.img"),
       ("c", "xmastree360c.img"), ("d", "xmastree360d.img"))
NEGATIVE = False
WANTS = tuple("build/" + nm for _, nm in SET) + ("build/xmastree.bin", "build/os8088-360.img")


class Set:
    def __init__(self, tmp):
        self.m, self.path, self.inb = None, {}, "a"
        for k, nm in SET:                     # private copies: the guest writes saves
            src = os.path.join(ROOT, os88build.at("build/" + nm))
            self.path[k] = os.path.join(tmp, nm)
            shutil.copy(src, self.path[k])

    def put(self, k):
        if k == self.inb:
            return
        self.m.mount(1, self.path[k])
        self.inb = k
        guest(self.m, 3)                       # the motor stops: os8088 sees the swap


def state(D):
    return {"scr": D.scr(), "dlg": D.word("_xu_dlg"), "xp_err": D.word("_xp_err"),
            "pack": D.word("_xp_err_pack"), "room": D.bytes_("_xt_room", 1)[0],
            "tree": D.bytes_("_xt_tree", 1)[0], "base_room": D.word("_xt_base_room"),
            "base": D.word("_xt_base") & 0xFFFF, "tree_id": D.word("_xt_tree_id"),
            "tree_seg": D.word("_xt_tree_seg") & 0xFFFF, "items": D.bytes_("_xt_nitems", 1)[0],
            "loading": D.word("_xt_loading")}


def quiet(D, m, secs=60):
    """no load running, no wake owed"""
    M.until(m, lambda _: D.word("_xt_loading") == 0, "the load to finish", guest=secs)
    guest(m, 4)


def answer(D, m, S, log, cancel_at=None, limit=6):
    """answer insert-disk dialogs until none is up; cancel_at = the prompt
    number (1-based) to Cancel instead of mounting and retrying"""
    n = 0
    while True:
        quiet(D, m, 120)
        st = state(D)
        if st["dlg"] != XU_D_DISK:
            return n
        n += 1
        pk = st["pack"]
        log.append({"prompt": n, "pack": PACKS[pk] if 0 <= pk < 6 else "PROGRAM" if pk == -1 else pk,
                    "xp_err": st["xp_err"],
                    "disk_in": S.inb, "scr": st["scr"]})
        print("   prompt %d: %s (xp_err %d), disk %s in" % (n, log[-1]["pack"], st["xp_err"], S.inb))
        if n > limit:
            raise SystemExit("more than %d prompts: a ping-pong" % limit)
        if cancel_at == n:
            D.click(A_ANS, 1, settle=0)
            guest(D.m, 1)
            quiet(D, m, 120)
            return n
        S.put("a" if NEGATIVE else DISK_OF_PACK.get(pk, "a"))   # --negative: the wrong disk
        D.click(A_ANS, 0, settle=0)
        guest(D.m, 1)


def pictures(D, m, S):
    """the selector's own operation: its pictures come from the program disk
    (qa2-15: held only while a selector is on show), so a selector opened with
    a content disk in asks for disk a first. Answered here and kept apart from
    the load's prompts - it is a separate operation, not a second prompt of
    the load. Returns its prompts (pack -1 = the program disk)."""
    sel = []
    answer(D, m, S, sel)
    return sel


def change(D, m, S, ui, room, tree, cancel_at=None):
    log = []
    if D.scr() != 0:                           # the editor, or a selector a Cancel left up
        ui.menu_pick("File", "New Scene...")
    else:
        D.click(A_NEW)
    D.wait_scr(S_SPACE, "the space selector")
    guest(m, 4)
    change.sel = pictures(D, m, S)
    D.choose(room, S_TREE)
    guest(m, 3)
    cur = D.word("_xu_seltree")
    if cur != tree:
        D.click(7, tree - 1)
    D.click(7, tree - 1, settle=0)
    guest(D.m, 1)             # use it: the start runs from the wake
    n = answer(D, m, S, log, cancel_at)
    guest(m, 8)
    return n, log


def package(D, m, w, h0, ui):
    seg = "%04X" % M.pkg_seg(m, w)
    return sorted(c["bytes"] for c in ours(h0, heap(ui)) if c["owner"] == seg or c["seg"] == seg)


def consistent(st):
    """the scene names what the runtime shows, nothing pending (a Cancel that
    changed nothing leaves the selector it was asked from)"""
    return (st["dlg"] == 0 and st["scr"] in (S_SPACE, S_TREE, S_EDIT) and st["base_room"] == st["room"]
            and st["tree_id"] == st["tree"] and st["base"] != 0 and st["tree_seg"] != 0)


def editor_change(D, m, S, ui, what, card, log, cancel_at=None, disk=None):
    """Decorate > Change Space/Tree from the editor, card `card` (page 1);
    `disk` goes back in after the selector's pictures were read"""
    if D.scr() != S_EDIT:
        ui.press("Escape")
        guest(m, 2)
    ui.menu_pick("Decorate", what)
    D.wait_scr(S_SPACE if what.startswith("Change Space") else S_TREE, "the selector")
    guest(m, 4)
    pictures(D, m, S)
    if disk:
        S.put(disk)
    sel = "_xu_selroom" if D.scr() == S_SPACE else "_xu_seltree"
    if D.word(sel) != card:
        D.click(7, card - 1)
    D.click(7, card - 1, settle=0)
    guest(D.m, 1)
    return answer(D, m, S, log, cancel_at)


def edit_cases(D, m, S, ui, rep, fails):
    """qa3-02: Retry after a selector opened in the editor asked for a disk
    loads it; qa1-06: a tree carrying a decoration always asks"""
    from xmdrive import A_CELL  # noqa: F401
    # make sure we are in the editor on a scene with a colour tree from c
    S.put("a")
    log = []
    editor_change(D, m, S, ui, "Change Tree...", 6, log)   # T06 lives on c only
    guest(m, 6)
    st = state(D)
    ok = st["tree"] == 6 and consistent(st) and st["scr"] == S_EDIT and \
        [p["pack"] for p in log] == ["XMBASE"]
    rep["qa3_02"] = dict(prompts=log, state=st, ok=ok)
    print("qa3-02 Change Tree -> T06, disk a in, Retry with c:", "OK" if ok else "FAIL",
          "tree", st["tree"], "prompts", [p["pack"] for p in log])
    if not ok:
        fails.append(rep["qa3_02"])
    # qa1-06: one gift on the floor (a ROOM item), then Change Space to room
    # 3 (XMROOM1, on b - put in first): when the gift fits there nothing was
    # asked before the ruling; now a room carrying an item always asks
    cell, gift = D.gift_cell()
    D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
    fx, fy = D.floor()
    D.click_at(fx, fy, 3)
    n_items = D.bytes_("_xt_nitems", 1)[0]
    D.m.key("Escape")                          # drop the tool
    guest(m, 2)
    log = []
    room0 = state(D)["room"]
    S.put("b")
    editor_change(D, m, S, ui, "Change Space...", 3 if room0 != 3 else 4, log, disk="b")  # b is in: no prompt
    quiet(D, m)
    asked = D.word("_xu_dlg") == 5 and D.word("_xu_qkind") == 3     # Q_ROOM
    rep["qa1_06"] = dict(items=n_items, asked=asked, dlg=D.word("_xu_dlg"), q=D.word("_xu_qkind"))
    if asked:
        D.click(A_ANS, 2, settle=0)
        guest(D.m, 2)            # Cancel: nothing changes
    st = state(D)
    ok = n_items >= 1 and asked and st["room"] == room0 and st["items"] == n_items and not log
    rep["qa1_06"].update(state=st, ok=ok)
    print("qa1-06 a gift placed (items %d), Change Space asks:" % n_items, "OK" if ok else "FAIL",
          "dlg", rep["qa1_06"]["dlg"], "q", rep["qa1_06"]["q"], "room after Cancel %d (was %d)" % (st["room"], room0),
          "items %d" % st["items"], "prompts", [p["pack"] for p in log])
    if not ok:
        fails.append(rep["qa1_06"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--no-cancels", action="store_true")
    ap.add_argument("--no-edit", action="store_true")
    ap.add_argument("--negative", action="store_true",
                    help="answer every prompt with the program disk: one prompt per disk breaks, must FAIL")
    ap.add_argument("--out", default=out_path("xmsplit.json"))
    a = ap.parse_args()
    global NEGATIVE
    NEGATIVE = a.negative
    os.chdir(ROOT)
    need(*WANTS)
    syms = symbols()
    rep = {"machine": a.machine, "changes": [], "cancels": []}
    fails = []
    tmp = tempfile.mkdtemp(prefix="xmsplit")
    try:
        S = Set(tmp)
        with os88ui.boot("build/os8088-360.img", apps=S.path["a"], machine=a.machine, quick=True) as ui:
            m = ui.m
            S.m = m
            ui.open_drive("B")
            h0 = heap(ui)
            w = ui.open("XMASTREE.O88")
            D = Drive(ui, w, syms, Mouse(marty=m))
            D.wait_scr(0, "the Welcome screen")
            M.until(m, lambda _: D.find(A_NEW) is not None, "the New Scene button", guest=60)
            # the first scene: London (2, disk b) + Snowy Fir (tree 2, disk c)
            pairs = [(2 + k % 7, 2 + (k * 3 + 1) % 7) for k in range(a.n)]   # page 1 of each selector
            seen = {}
            for k, (room, tree) in enumerate(pairs):
                n, log = change(D, m, S, ui, room, tree)
                st = state(D)
                pk = package(D, m, w, h0, ui)
                asked = [p["pack"] for p in log]
                ok = consistent(st) and st["room"] == room and st["tree"] == tree \
                    and len(asked) == len(set(DISK_OF_PACK[PACKS.index(p)] for p in asked)) \
                    and len(asked) <= 2
                seen.setdefault((room, tree), pk)
                leak = pk != seen[(room, tree)]
                rec = dict(step=k + 1, room=room, tree=tree, prompts=log, selector_prompts=change.sel,
                           state=st, package=pk, ok=ok, leak=leak)
                rep["changes"].append(rec)
                print("change %d room %d tree %d:" % (k + 1, room, tree), "OK" if ok and not leak else "FAIL",
                      "prompts", asked, "(the selector's pictures: %d)" % len(change.sel), "package", pk)
                if not ok or leak:
                    fails.append(rec)
            if not pairs:                      # a scene to cancel from: Kyiv + Classic Fir (the starter)
                change(D, m, S, ui, 1, 1)
            # Cancel: (room, tree, at which prompt, what the scene must be after).
            # The program disk in: XMSTART holds R01 and T01 T05 T08 T16, so
            #   3+6  both missing -> one prompt (rooms), Cancel: nothing changed
            #   3+5  the tree is reachable and goes first -> the rooms prompt,
            #        Cancel: the new tree with the old room ("The space was not changed.")
            #   5+6  Retry the rooms prompt, Cancel the trees one: the new room
            #        with the old tree ("The tree was not changed.")
            for room, tree, at in (() if a.no_cancels else ((3, 6, 1), (3, 5, 1), (5, 6, 2))):
                S.put("a")
                was = state(D)
                n, log = change(D, m, S, ui, room, tree, cancel_at=at)
                guest(m, 6)
                answer(D, m, S, log)           # the art put back may ask for its own disk
                st = state(D)
                want = {(3, 6): (was["room"], was["tree"]), (3, 5): (was["room"], 5),
                        (5, 6): (5, was["tree"])}[(room, tree)]
                ok = consistent(st) and st["items"] == 0 and (st["room"], st["tree"]) == want
                rec = dict(cancel_at=at, room=room, tree=tree, prompts=log, before=was, state=st,
                           want=list(want), ok=ok)
                rep["cancels"].append(rec)
                print("cancel at prompt %d (room %d tree %d):" % (at, room, tree), "OK" if ok else "FAIL",
                      "scene room %d tree %d, want %s" % (st["room"], st["tree"], want), "prompts",
                      [p["pack"] for p in log])
                if not ok:
                    fails.append(rec)
            if not a.no_edit:
                edit_cases(D, m, S, ui, rep, fails)
            m.pause()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep["fails"] = len(fails)
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print("xmsplit: %d changes, %d cancels, fails %d:" % (len(rep["changes"]), len(rep["cancels"]), len(fails)),
          "FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
