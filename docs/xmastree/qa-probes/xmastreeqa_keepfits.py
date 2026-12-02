#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_keepfits.py - qa3-12 (round B) through the plain "Keep what fits"
path, one drive, 720 KB set (MartyPC VGA XT, os8088_xt_vga_720b).

    python3 docs/xmastree/qa-probes/xmastreeqa_keepfits.py

New Scene (Kyiv, Classic Fir) from the program disk; a gift on the floor;
Change Space > Lviv (room 2, XMROOM1 on the Rooms disk): the insert-disk
dialog; the Rooms disk in; Retry; the "Move to a new room?" question; Keep
what fits; the room loads. Then 30 guest seconds in the editor with the
Rooms disk still in: NO program-disk prompt may open (qa3-12). Then the same
with Change Tree > a tree that is on the program disk only... (720: every
tree is on the program disk, so Change Tree > Noble Fir with the Rooms disk
in is the tree-load case: the program disk is asked for ONCE, for the load,
and after it no second prompt).
"""
import os
import sys
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_ASK, D_DISK, A, TX, open_app)

OUT = os.path.join(CAP, "keepfits-720")


def watch(q, secs, log, what):
    """every guest second: any dialog? record it"""
    seen = []
    for _ in range(int(secs)):
        d = q.word("_xu_dlg")
        if d:
            rec = {"what": what, "dlg": d, "scr": q.word("_xu_scr"),
                   "dq": [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)], "npwhat": q.word("_xu_npwhat")}
            seen.append(rec)
            log.append(rec)
            return seen
        guest(q.m, 1)
    return seen


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {"log": []}
    syms = symbols()
    prog = copy_img(os.path.join(BUILD, "xmastree720.img"), "keepfits-prog")
    rooms = copy_img(os.path.join(BUILD, "xmastree720b.img"), "keepfits-rooms")
    try:
        with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=prog, machine="os8088_xt_vga_720b",
                         quick=True) as ui:
            m = ui.m
            q = QA(ui, open_app(ui), syms, Mouse(marty=m), [])
            try:
                q.wait_scr(S_WELCOME, "Welcome", 120)
                M.until(m, lambda _: q.find(A["NEW"]) is not None, "New", guest=60)
                q.click(A["NEW"])
                q.wait_scr(S_SPACE, "space")
                q.pick(1)
                q.wait_scr(S_TREE, "tree")
                q.pick(1)
                q.settle_dlg(150)
                guest(m, 4)
                cell, gift = q.gift_cell()
                q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
                fx, fy = q.floor()
                q.mo.to(fx, fy)
                guest(m, 1)
                q.mo.click(fx, fy)
                guest(m, 4)
                q.press("Escape")
                st = q.note("a gift placed")
                res["items"] = st["items"]
                # the room on the Rooms disk
                ui.menu_pick("Decorate", "Change Space...")
                q.wait_scr(S_SPACE, "space selector", 60)
                q.pick(2)
                q.wait_dlg(D_DISK, "the insert-disk dialog", 90)
                res["dialog"] = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                m.mount(1, rooms)
                guest(m, 3)
                q.answer(0, settle=2)           # Retry
                q.wait_dlg(D_ASK, "the Move to a new room? question", 90)
                res["question"] = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                q.shot(os.path.join(OUT, "question.png"), q.dlg_rect())
                q.answer(0, settle=2)           # Keep what fits
                M.until(m, lambda _: q.word("_xu_dlg") != D_NONE or (
                    q.word("_xu_scr") == S_EDIT and q.w("_xu_pend") == 0 and q.w("_xt_loading") == 0),
                    "the room or a dialog", guest=150)
                st = q.note("after Keep what fits")
                res["room_loaded"] = {"room": st["room"], "base": st["base_room"], "items": st["items"],
                                      "dlg": st["dlg"]}
                seen = watch(q, 30, res["log"], "30 s in the editor after the room load")
                q.shot(os.path.join(OUT, "editor-after-room.png"))
                res["stray_after_room"] = seen
                # the tree: every 720 tree is on the program disk - the load asks for it, once
                if q.word("_xu_dlg"):
                    q.answer(1, settle=2)
                ui.menu_pick("Decorate", "Change Tree...")
                q.wait_scr(S_TREE, "tree selector", 60)
                prompts = []
                for _ in range(60):             # the pictures prompt first (program disk out)
                    if q.word("_xu_dlg") == D_DISK:
                        prompts.append(("tree selector", [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)],
                                        q.word("_xu_npwhat")))
                        m.mount(1, prog)
                        guest(m, 3)
                        q.answer(0, settle=2)
                        break
                    if q.find(A["CARD"]) is not None and q.word("_xu_dlg") == D_NONE and len(prompts) == 0:
                        guest(m, 2)
                        if q.word("_xu_dlg") == D_NONE:
                            break
                    guest(m, 1)
                guest(m, 6)
                q.pick(2)
                for _ in range(120):
                    d = q.word("_xu_dlg")
                    if d == D_ASK:
                        prompts.append(("question", [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)], None))
                        q.answer(0, settle=2)
                        continue
                    if d == D_DISK:
                        prompts.append(("tree load", [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)],
                                        q.word("_xu_npwhat")))
                        m.mount(1, prog)
                        guest(m, 3)
                        q.answer(0, settle=2)
                        continue
                    if q.word("_xu_scr") == S_EDIT and q.w("_xu_pend") == 0 and q.w("_xt_loading") == 0:
                        break
                    guest(m, 1.5)
                st = q.note("after the tree")
                res["tree"] = {"tree": st["tree"], "tree_id": st["tree_id"], "prompts": prompts}
                res["stray_after_tree"] = watch(q, 30, res["log"], "30 s in the editor after the tree load")
                q.shot(os.path.join(OUT, "editor-after-tree.png"))
            except BaseException:
                res["error"] = traceback.format_exc()
                print(res["error"], flush=True)
    finally:
        dump(os.path.join(OUT, "report.json"), res)
    print({k: v for k, v in res.items() if k != "log"})


if __name__ == "__main__":
    main()
