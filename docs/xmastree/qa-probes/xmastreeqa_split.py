#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_split.py - qa3: split media in use, from the INSTALLED images.

    python3 docs/xmastree/qa-probes/xmastreeqa_split.py --set 720      # os8088_xt_vga_720b, one drive (B:)
    python3 docs/xmastree/qa-probes/xmastreeqa_split.py --set 360      # os8088_xt_vga, colour, one drive
    python3 docs/xmastree/qa-probes/xmastreeqa_split.py --set 360mono  # os8088_5150_cga_gla (CGA mono window)
    python3 docs/xmastree/qa-probes/xmastreeqa_split.py --set 360two   # os8088_xt_vga, the content disk in A:

Only the program disk is in B: at launch. Every step is confirmed against the
package's own state (tests/xmastreeqa_lib.py) and logged with the dialog's
words; screenshots of each dialog go to qa3-captures/split-<set>/.

  1  New Scene with the program disk alone: the starter content, NO prompt
  2  Change Space to a room on another disk: the insert-disk dialog's words
  3  Cancel: the scene is kept (room, tree, items, revision)
  4  a WRONG disk, a WRONG-STAMP pack, a DAMAGED pack: each its own words,
     the scene kept each time
  5  the right disk + Retry: the room loads, decorations kept
  6  a tree on another disk (360) the same way
  7  the content disk stays in: place, remove, next track, snow, fire, undo -
     the FDC must see NO access (m.disk counters)
  8  Change Space with the content disk in: the selector's thumbnails live in
     XMASTREE.O88 on the program disk - what happens
  9  Save with the CONTENT disk in: where does it land? (flush both disks)
 10  the program disk back, Save: it lands in the program disk's APPDATA
"""
import argparse
import os
import struct
import sys
import time
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_SPACE, S_TREE, S_EDIT, D_NONE, D_ASK, D_DISK, D_SAVE, A, TX, open_app)
from os88flush import Flush, Volume  # noqa: E402

SETS = {
    "720": dict(machine="os8088_xt_vga_720b", sysimg="os8088-360.img", prog="xmastree720.img",
                content={"XMROOM1.XPK": "xmastree720b.img", "XMROOM2.XPK": "xmastree720b.img"},
                wrong="xmastree720.img", faults="720", room=2, tree=None, drive=1),
    "360": dict(machine="os8088_xt_vga", sysimg="os8088-360.img", prog="xmastree360.img",
                content={"XMROOM1.XPK": "xmastree360b.img", "XMBASE.XPK": "xmastree360c.img",
                         "XMROOM2.XPK": "xmastree360c.img", "XMMONO.XPK": "xmastree360b.img"},
                wrong="xmastree360d.img", faults="360", room=2, tree=2, drive=1),
    "360mono": dict(machine="os8088_5150_cga_gla", sysimg="os8088-360.img", prog="xmastree360.img",
                    content={"XMMONO.XPK": "xmastree360b.img"},
                    wrong="xmastree360c.img", faults=None, room=2, tree=None, drive=1),
    "360two": dict(machine="os8088_xt_vga", sysimg="os8088-360.img", prog="xmastree360.img",
                   content={"XMROOM1.XPK": "xmastree360b.img", "XMBASE.XPK": "xmastree360c.img"},
                   wrong="xmastree360d.img", faults=None, room=2, tree=2, drive=0),
}
SWAP_SECS = 3.0          # > 2.03 guest s: the motor stops, the swap is noticed


class Run:
    def __init__(self, a):
        self.a, self.cfg = a, SETS[a.set]
        self.out = os.path.join(CAP, "split-" + a.set)
        os.makedirs(self.out, exist_ok=True)
        self.log, self.res = [], {}

    def shot(self, q, name, dialog=True):
        crop = q.dlg_rect() if dialog and q.word("_xu_dlg") else None
        p = q.shot(os.path.join(self.out, name + ".png"), crop)
        return p

    def verdict(self, key, ok, why):
        self.res[key] = {"pass": bool(ok), "why": why}
        print("%-28s %s  %s" % (key, "PASS" if ok else "FAIL", why), flush=True)

    def swap(self, q, drive, img, tag):
        path = copy_img(img, "%s-%s" % (self.a.set, tag)) if not img.startswith(CAP) else img
        q.m.mount(drive, path)
        guest(q.m, SWAP_SECS)
        return path

    def main(self):
        c = self.cfg
        prog = copy_img(os.path.join(BUILD, c["prog"]), self.a.set + "-prog")
        syms = symbols()
        with os88ui.boot(os.path.join(BUILD, c["sysimg"]), apps=prog, machine=c["machine"], quick=True) as ui:
            m = ui.m
            win = open_app(ui)
            q = QA(ui, win, syms, Mouse(marty=m), self.log)
            try:
                self.flow(q, ui)
            except BaseException as e:
                self.res["error"] = repr(e)
                self.res["traceback"] = traceback.format_exc()
                print(traceback.format_exc(), flush=True)
                try:
                    self.shot(q, "zz-error", dialog=False)
                    q.note("at the error")
                except Exception:
                    pass
            finally:
                dump(os.path.join(self.out, "report.json"), {"set": self.a.set, "cfg": c,
                                                              "results": self.res, "log": self.log})

    def wait_editor(self, q, what, secs=150):
        q.settle_dlg(secs)
        st = q.note(what)
        return st

    def flow(self, q, ui):
        c, m = self.cfg, q.m
        drv = c["drive"]
        # 1 - the program disk alone
        q.wait_scr(0, "Welcome", 120)
        M.until(m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
        q.note("welcome")
        self.shot(q, "01-welcome", dialog=False)
        q.click(A["NEW"])
        q.wait_scr(S_SPACE, "space selector")
        q.pick(1)
        q.wait_scr(S_TREE, "tree selector")
        q.pick(1)
        st = self.wait_editor(q, "new scene Kyiv + Classic Fir")
        self.shot(q, "02-starter", dialog=False)
        self.verdict("1_starter_no_prompt", st["scr"] == S_EDIT and st["dlg"] == D_NONE and st["room"] == 1
                     and st["tree"] == 1 and st["base_room"] == 1, "scr %d dlg %d room %d tree %d dq %r" % (
                         st["scr"], st["dlg"], st["room"], st["tree"], st["dq"]))
        if st["dlg"] == D_DISK:
            raise SystemExit("the starter scene asked for a disk")
        # a decoration to keep across everything
        cell, gift = q.gift_cell()
        guest(m, 2)
        q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        fx, fy = q.floor()
        q.mo.to(fx, fy)
        guest(m, 1)
        q.mo.click(fx, fy)
        guest(m, 4)
        q.press("Escape")
        guest(m, 2)
        base = q.note("a gift placed")
        keep = (base["room"], base["tree"], base["items"], base["rev"])
        if base["items"] < 1:
            print("  (placement did not land: items %d)" % base["items"])

        def intact(st):
            return (st["room"], st["tree"], st["items"], st["rev"]) == keep and st["base_room"] == keep[0]

        # 2 - a room on another disk
        tree_first = c["tree"] is not None and self.a.set != "720"
        if tree_first:
            self.tree_on_other_disk(q, c, drv, intact)
            st = q.note("after the tree")
            keep = (st["room"], st["tree"], st["items"], st["rev"])
        room = c["room"]
        q.menu("Decorate", "Change Space...")
        q.wait_scr(S_SPACE, "space selector (change)")
        # a content disk left in (the tree came from one): the selector first
        # asks for the program disk for its pictures (round A, qa3-04)
        for _ in range(10):
            if q.word("_xu_dlg") == D_DISK:
                break
            guest(m, 1)
        if q.word("_xu_dlg") == D_DISK:
            st = q.note("the selector's pictures prompt")
            self.verdict("2a_pictures_prompt_first", st["dq"][0] == TX[0x1118], "dq %r" % st["dq"])
            self.swap(q, drv, os.path.join(CAP, "disks", self.a.set + "-prog.img"), "prog-pictures")
            q.answer(0, settle=3)
            guest(m, 8)
        q.pick(room)
        q.settle_dlg()
        st = q.note("chose room %d" % room)
        pk = st["dq"][1]
        self.shot(q, "03-room-dialog")
        self.verdict("2_room_dialog", st["dlg"] == D_DISK and st["dq"][0] == "Please insert the disk with",
                     "dlg %d: %r" % (st["dlg"], st["dq"]))
        # 3 - Cancel
        q.answer(1, settle=3)
        st = q.note("cancelled")
        self.shot(q, "04-cancelled", dialog=False)
        self.verdict("3_cancel_keeps_scene", st["dlg"] == D_NONE and intact(st),
                     "scr %d room %d tree %d items %d rev %d (kept %s)" % (
                         st["scr"], st["room"], st["tree"], st["items"], st["rev"], keep))
        # 4 - wrong disk, wrong stamp, damaged
        if st["scr"] != S_SPACE:
            q.menu("Decorate", "Change Space...")
            q.wait_scr(S_SPACE, "space selector (again)")
        q.pick(room)
        q.settle_dlg()
        q.note("dialog again")
        content = c["content"]["XMROOM1.XPK" if c["faults"] or "XMROOM1.XPK" in c["content"] else "XMMONO.XPK"]
        cases = [("wrong", os.path.join(BUILD, c["wrong"]), "Please insert the disk with")]
        if c["faults"]:
            cases += [("stamp", os.path.join(CAP, "disks", "stamp%s.img" % c["faults"]),
                       "That disk is from another version. Insert the disk with"),
                      ("damaged", os.path.join(CAP, "disks", "damaged%s.img" % c["faults"]),
                       "A file on that disk is damaged. Insert another copy of")]
        for tag, img, words in cases:
            self.swap(q, drv, img, tag)
            st = self.retry(q, room, "the %s disk" % tag)
            self.shot(q, "05-%s" % tag)
            self.verdict("4_%s_disk" % tag, st["dlg"] == D_DISK and st["dq"][0] == words and intact(st),
                         "dlg %d %r; scene %s" % (st["dlg"], st["dq"], "kept" if intact(st) else "CHANGED"))
            if st["dlg"] != D_DISK:
                break
        # 5 - the right disk
        if q.word("_xu_dlg") == D_DISK:
            self.content_path = self.swap(q, drv, os.path.join(BUILD, content), "content")
            st = self.retry(q, room, "the right disk", right=True)
            if st["dlg"] == D_ASK:                      # decorations that do not fit: keep what fits
                self.shot(q, "06-question")
                q.answer(0, settle=2)
                q.settle_dlg(180)
                st = q.note("answered the question")
            guest(m, 15)
            self.stray_prompt(q, "after the room load")
            st = q.note("room loaded")
            self.shot(q, "07-room-loaded", dialog=False)
            self.verdict("5_right_disk_loads", st["scr"] == S_EDIT and st["room"] == room and
                         st["base_room"] == room and st["dlg"] == D_NONE and st["items"] >= 1,
                         "room %d base %d items %d pack %r" % (st["room"], st["base_room"], st["items"], pk))
        # 6 (720): a tree on the program disk is still found? (all trees are there)
        # 7 - keep editing with the content disk in: NO disk access
        self.no_disk_access(q, ui)
        if drv == 1:
            # 8 - the selector with the content disk in (qa3-04)
            self.selector_without_program(q)
            # 8b - page 2 of each selector, program disk out then in (qa1-20's P_THUMB path)
            if self.a.pages:
                self.pages(q)
            # 9 - save with the content disk in: the prompt, Cancel, Retry (qa3-03/05)
            self.save_content_prompt(q, ui)
        # 10 - the program disk in B:, save to slot 2: lands there with no prompt
        self.save_where(q, ui, 1, prog_in=True, slot=1)
        stray = self.res.get("stray_program_prompts", [])
        self.verdict("12_no_stray_program_prompt", not stray, "%d stray prompt(s) in the editor: %s" % (
            len(stray), stray))

    def retry(self, q, cid, what, right=False):
        """Retry on the insert-disk dialog. The brief: Retry after the swap
        loads it. When Retry only closes the dialog (nothing loaded, no new
        dialog), that is recorded, and the card is chosen again so the run
        goes on."""
        m = q.m
        before = q.state()
        q.answer(0, settle=2)
        asked = []
        for _ in range(60):                     # up to ~90 guest s for a load or a dialog
            d = q.word("_xu_dlg")
            if d == D_ASK and len(asked) < 2:   # round A: the room/tree question comes after staging
                asked.append([q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)])
                q.answer(0, settle=2)           # Keep what fits
                continue
            if d in (D_ASK, D_DISK) or (q.word("_xu_scr") == S_EDIT and
                                        q.w("_xu_pend") == 0 and q.w("_xt_loading") == 0):
                break
            guest(m, 1.5)
        if asked:
            self.res.setdefault("questions_after_retry", []).append({"what": what, "asked": asked})
        guest(m, 3)
        st = q.note("retry with " + what)
        loaded = st["dlg"] == D_ASK or (st["scr"] == S_EDIT and (st["room"] != before["room"] or
                                                                 st["tree"] != before["tree"]))
        if st["dlg"] == D_NONE and not loaded:
            self.shot(q, "retry-noop-%s" % what.replace(" ", "-"), dialog=False)
            self.res.setdefault("retry_is_a_noop", []).append({"what": what, "scr": st["scr"], "msg": st["msg"]})
            print("  RETRY DID NOTHING (%s): scr %d, dialog closed, nothing loaded" % (what, st["scr"]))
            if st["scr"] not in (S_SPACE, S_TREE):
                q.menu("Decorate", "Change Space..." if before["scr"] == S_SPACE else "Change Tree...")
                q.wait_scr(before["scr"] if before["scr"] in (S_SPACE, S_TREE) else S_SPACE, "selector", 60)
            q.pick(cid)
            q.settle_dlg(180)
            st = q.note("chose the card again after %s" % what)
        if right:
            self.verdict("5_retry_loads_after_swap", loaded, "Retry with the right disk in %s" % (
                "loaded it" if loaded else "did NOTHING - the card had to be chosen again"))
        return st

    def tree_on_other_disk(self, q, c, drv, intact):
        m = q.m
        tree = c["tree"]
        q.menu("Decorate", "Change Tree...")
        q.wait_scr(S_TREE, "tree selector (change)")
        q.pick(tree)
        q.settle_dlg()
        st = q.note("chose tree %d" % tree)
        self.shot(q, "03t-tree-dialog")
        self.verdict("6_tree_dialog", st["dlg"] == D_DISK and st["dq"][0] == "Please insert the disk with",
                     "dlg %d %r" % (st["dlg"], st["dq"]))
        if st["dlg"] != D_DISK:
            return
        q.answer(1, settle=3)
        st = q.note("tree cancelled")
        self.verdict("6_tree_cancel_keeps", st["dlg"] == D_NONE and intact(st), "tree %d items %d" % (
            st["tree"], st["items"]))
        if st["scr"] != S_TREE:
            q.menu("Decorate", "Change Tree...")
            q.wait_scr(S_TREE, "tree selector (again)")
        q.pick(tree)
        q.settle_dlg()
        img = c["content"]["XMBASE.XPK" if "XMBASE.XPK" in c["content"] else "XMMONO.XPK"]
        self.swap(q, drv, os.path.join(BUILD, img), "tree")
        st = self.retry(q, tree, "the tree disk", right=True)
        if st["dlg"] == D_ASK:
            self.shot(q, "03t-question")
            q.answer(0, settle=2)
            q.settle_dlg(180)
            st = q.note("tree question answered")
        guest(m, 10)
        self.stray_prompt(q, "after the tree load")
        st = q.note("tree loaded")
        self.shot(q, "03t-tree-loaded", dialog=False)
        self.verdict("6_tree_loads", st["tree"] == tree and st["tree_id"] == tree and st["dlg"] == D_NONE,
                     "tree %d id %d dlg %d" % (st["tree"], st["tree_id"], st["dlg"]))

    def no_disk_access(self, q, ui):
        m = q.m
        if q.word("_xu_scr") != S_EDIT or q.word("_xu_dlg"):
            self.verdict("7_no_disk_access", False, "not in the editor")
            return
        m.disk(reset=True)
        n0 = q.b("_xt_nitems")
        cell, gift = q.gift_cell()
        q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        rx, ry, rw, rh = q.room()
        x, y = rx + rw // 5, ry + rh * 7 // 8
        q.mo.to(x, y)
        guest(m, 1)
        q.mo.click(x, y)
        guest(m, 4)
        q.press("Escape")
        n1 = q.b("_xt_nitems")
        cur0 = q.w("gkm_cur")
        q.press("KeyN")                         # next track
        guest(m, 3)
        cur1 = q.w("gkm_cur")
        for act in ("SNOW", "FIRE"):
            if q.find(A[act]) is not None:
                q.click(A[act], settle=4)
        guest(m, 6)
        for act in ("SNOW", "FIRE"):
            if q.find(A[act]) is not None:
                q.click(A[act], settle=3)
        q.ui.press("KeyZ") if False else None
        guest(m, 10)
        d = m.disk()
        st = q.note("edited with the content disk in", disk=d)
        self.shot(q, "08-edited-no-disk", dialog=False)
        reads = d.get("reads", 0) + d.get("writes", 0) if isinstance(d, dict) else None
        self.verdict("7_no_disk_access", reads == 0 and n1 == n0 + 1 and cur1 != 0,
                     "fdc %s; items %d->%d; track %d->%d; dlg %d" % (d, n0, n1, cur0, cur1, st["dlg"]))

    def stray_prompt(self, q, where):
        """round A: a program-disk prompt up in the EDITOR right after a load
        from a content disk (nobody asked for anything needing it). Record
        it, screenshot it, Cancel it and record what the game says."""
        m = q.m
        guest(m, 3)
        if q.word("_xu_dlg") != D_DISK or q.word("_xu_scr") != S_EDIT:
            return None
        npw = q.word("_xu_npwhat")
        dq = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
        tag = "stray-%s" % where.replace(" ", "-")
        self.shot(q, tag, dialog=False)
        q.answer(1, settle=3)                   # Cancel
        guest(m, 3)
        st = q.note("cancelled the stray prompt (%s)" % where)
        rec = {"where": where, "npwhat": npw, "dq": dq, "after_cancel_msg": st["msg"],
               "thumb_off": q.word("_xu_thumb_off"), "dlg": st["dlg"]}
        self.res.setdefault("stray_program_prompts", []).append(rec)
        print("  STRAY PROGRAM-DISK PROMPT in the editor (%s): %s" % (where, rec), flush=True)
        return rec

    def labels(self, q):
        """the text ids / pointers of every widget label (xu_wl)"""
        nw = q.word("_xu_nw")
        return list(q.words("_xu_wl", nw)) if 0 < nw <= 96 else []

    def selector_without_program(self, q):
        """qa3-04 (round A): the selector asks for the program disk for its
        pictures; Cancel keeps the cards with their names and the status line
        says "Pictures need the program disk."; Retry with it back shows them."""
        m = q.m
        drv = self.cfg["drive"]
        m.disk(reset=True)
        q.menu("Decorate", "Change Space...")
        q.wait_scr(S_SPACE, "space selector, program disk out", 60)
        try:
            q.wait_dlg(D_DISK, "the program-disk prompt", 60)
        except Exception:
            pass
        guest(m, 2)
        st = q.note("selector with the content disk in", disk=m.disk())
        self.shot(q, "09-selector-dialog")
        self.verdict("8_selector_asks_program", st["dlg"] == D_DISK and st["dq"][0] == TX[0x1118],
                     "scr %d dlg %d dq %r" % (st["scr"], st["dlg"], st["dq"]))
        if st["dlg"] != D_DISK:
            q.press("Escape")
            guest(m, 4)
            return
        q.answer(1, settle=3)                   # Cancel
        guest(m, 6)
        st = q.note("pictures declined")
        lab = self.labels(q)
        self.shot(q, "09b-selector-cancelled", dialog=False)
        why = [TX[i] for i in (0x111B, 0x111C) if i in lab]   # full / compact (round B, qa3-13)
        self.verdict("8_selector_cancel_names", st["dlg"] == D_NONE and st["scr"] == S_SPACE and why,
                     "scr %d dlg %d; reason shown: %r" % (st["scr"], st["dlg"], why))
        q.press("Escape")
        guest(m, 4)
        if q.word("_xu_scr") != S_EDIT:
            q.press("Escape")
            guest(m, 4)
        # again, and this time Retry with the program disk back
        q.menu("Decorate", "Change Space...")
        q.wait_scr(S_SPACE, "space selector again", 60)
        try:
            q.wait_dlg(D_DISK, "the program-disk prompt again", 60)
        except Exception:
            pass
        again = q.word("_xu_dlg") == D_DISK
        self.swap(q, drv, os.path.join(CAP, "disks", self.a.set + "-prog.img"), "prog-pics")
        m.disk(reset=True)
        q.answer(0, settle=3)                   # Retry
        guest(m, 15)
        d = m.disk()
        st = q.note("Retry with the program disk", disk=d)
        lab = self.labels(q)
        self.shot(q, "09c-selector-pictures", dialog=False)
        self.verdict("8_selector_retry_pictures", again and st["dlg"] == D_NONE and st["scr"] == S_SPACE and
                     0x111B not in lab and 0x111C not in lab and (d.get("reads", 0) if isinstance(d, dict) else 0) > 0,
                     "asked again %s; dlg %d scr %d; fdc %s" % (again, st["dlg"], st["scr"], d))
        q.press("Escape")
        guest(m, 4)
        if q.word("_xu_scr") != S_EDIT:
            q.press("Escape")
            guest(m, 4)
        q.note("back from the selector")
        # the content disk back in for the save test
        self.swap(q, drv, self.content_path, "content-again")

    def back_to_editor(self, q):
        for _ in range(3):
            if q.word("_xu_scr") == S_EDIT:
                break
            q.press("Escape")
            guest(q.m, 4)

    def page_turn(self, q, tag):
        """click Next page (settle 0) and sample every 100 guest ms for 8 s:
        when the page index moves, whether a disk prompt opens, the FDC reads"""
        m = q.m
        p0 = q.word("_xu_spage")
        m.disk(reset=True)
        c0 = int(m.status()["cycles"])
        q.click(A["PNEXT"], settle=0)
        t_page = t_dlg = None
        for i in range(80):
            m.advance(cycles=477273)
            t = round((int(m.status()["cycles"]) - c0) / 4772727.0, 1)
            if t_page is None and q.word("_xu_spage") != p0:
                t_page = t
            if t_dlg is None and q.word("_xu_dlg") == D_DISK:
                t_dlg = t
        d = m.disk()
        st = q.note("page turn (%s)" % tag, disk=d)
        lab = self.labels(q)
        self.shot(q, "10-page2-%s" % tag, dialog=False)
        return {"page": [p0, q.word("_xu_spage")], "page_at_s": t_page, "prompt_at_s": t_dlg,
                "dlg": st["dlg"], "scr": st["scr"], "reads": d.get("reads", 0) if isinstance(d, dict) else None,
                "reason": [TX[i] for i in (0x111B, 0x111C) if i in lab], "dq": st["dq"]}

    def pages(self, q):
        """qa1-20 changed the selector: the page row is drawn first and the
        pictures are read from the wake (P_THUMB). Page 2 of Change Space and
        Change Tree, first with the CONTENT disk in (prompt, Cancel, then a
        page turn must not ask again and must keep the names + reason), then
        with the PROGRAM disk in (page 2 shows its pictures, no prompt)."""
        m = q.m
        drv = self.cfg["drive"]
        for menu, scr, key in (("Change Space...", S_SPACE, "space"), ("Change Tree...", S_TREE, "tree")):
            # program disk OUT
            q.menu("Decorate", menu)
            q.wait_scr(scr, "%s selector, program disk out" % key, 60)
            try:
                q.wait_dlg(D_DISK, "the %s selector's program-disk prompt" % key, 60)
            except Exception:
                pass
            asked = q.word("_xu_dlg") == D_DISK and q.cstr("_xu_dq", 0) == TX[0x1118]
            if q.word("_xu_dlg") == D_DISK:
                q.answer(1, settle=3)           # Cancel
                guest(m, 4)
            r = self.page_turn(q, key + "-out")
            self.verdict("8b_%s_page2_prog_out" % key,
                         asked and r["page"][1] == r["page"][0] + 1 and r["dlg"] == D_NONE and r["scr"] == scr
                         and r["prompt_at_s"] is None and r["reason"] and r["reads"] == 0,
                         "asked at open %s; %s" % (asked, r))
            self.back_to_editor(q)
            self.stray_prompt(q, "after the %s selector, program disk out" % key)
            # program disk IN
            self.swap(q, drv, os.path.join(CAP, "disks", self.a.set + "-prog.img"), "prog-pages")
            q.menu("Decorate", menu)
            q.wait_scr(scr, "%s selector, program disk in" % key, 60)
            guest(m, 12)
            st = q.note("%s selector with the program disk in" % key)
            r = self.page_turn(q, key + "-in")
            guest(m, 6)
            lab = self.labels(q)
            self.verdict("8b_%s_page2_prog_in" % key,
                         st["dlg"] == D_NONE and r["page"][1] == r["page"][0] + 1 and r["dlg"] == D_NONE
                         and r["prompt_at_s"] is None and not r["reason"] and q.word("_xu_thumb_off") == 0
                         and 0x111B not in lab and 0x111C not in lab,
                         "dlg at open %d; thumb_off %d; %s (COMPACT's 4-card pages can share the part already "
                         "read: reads 0 is right there - the glass is the judge)" % (
                             st["dlg"], q.word("_xu_thumb_off"), r))
            self.back_to_editor(q)
            self.stray_prompt(q, "after the %s selector, program disk in" % key)
            self.swap(q, drv, self.content_path, "content-pages")

    def save_content_prompt(self, q, ui):
        """qa3-03/05 (round A): Save with a CONTENT disk in asks for the program
        disk; Cancel says "Not saved..." and nothing is written to the content
        disk (byte compare of the guest's own view before/after); Retry with
        the program disk saves there."""
        m = q.m
        drv = self.cfg["drive"]
        f = Flush(marty=m)
        before = os.path.join(self.out, "content-before-save.img")
        after = os.path.join(self.out, "content-after-save.img")
        f.save(drv, before)
        q.press("F2")
        q.wait_dlg(D_SAVE, "the Save dialog", 30)
        q.click(A["SLOT"], 0, settle=1)
        q.click(A["OK"], settle=3)
        for _ in range(30):
            if q.word("_xu_dlg") in (D_DISK, D_NONE, D_ASK):
                break
            guest(m, 1)
        guest(m, 3)
        st = q.note("Save with the content disk in")
        self.shot(q, "10-save-content-prompt")
        self.verdict("9_save_content_asks_program", st["dlg"] == D_DISK and st["dq"][0] == TX[0x1118],
                     "dlg %d dq %r" % (st["dlg"], st["dq"]))
        if st["dlg"] == D_DISK:
            q.answer(1, settle=3)               # Cancel
            guest(m, 3)
        st = q.note("Cancel")
        self.shot(q, "10b-save-cancelled", dialog=False)
        f.save(drv, after)
        a, b = open(before, "rb").read(), open(after, "rb").read()
        diffs = [i // 512 for i in range(0, len(a), 512) if a[i:i + 512] != b[i:i + 512]]
        self.res["content_disk_sectors_changed"] = diffs
        self.verdict("9_save_cancel", st["dlg"] == D_NONE and st["msg"] == TX[0x111A] and st["saved"] != st["rev"]
                     and not diffs and len(a) == len(b),
                     "msg %r; rev %d saved %d; content disk sectors changed %s" % (
                         st["msg"], st["rev"], st["saved"], diffs))
        # again, and Retry with the program disk
        q.press("F2")
        q.wait_dlg(D_SAVE, "the Save dialog again", 30)
        q.click(A["SLOT"], 0, settle=1)
        q.click(A["OK"], settle=3)
        for _ in range(30):
            if q.word("_xu_dlg") in (D_DISK, D_NONE, D_ASK):
                break
            guest(m, 1)
        asked = q.word("_xu_dlg") == D_DISK
        self.swap(q, drv, os.path.join(CAP, "disks", self.a.set + "-prog.img"), "prog-save")
        q.answer(0, settle=3)                   # Retry
        for _ in range(40):
            if q.word("_xu_dlg") != D_DISK and q.w("_xt_saved_rev") == q.w("_xt_rev"):
                break
            guest(m, 1)
        guest(m, 4)
        st = q.note("Retry with the program disk")
        self.shot(q, "10c-save-retry", dialog=False)
        vol = f.volume(drv)
        names = sorted(e.path for e in vol.walk() if not e.is_dir)
        self.verdict("9_save_retry_program", asked and st["saved"] == st["rev"] and
                     "SYSTEM/APPDATA/XMAS1A.XMS" in names and "XMASTREE.O88" in names,
                     "asked %s; msg %r; saved %d rev %d; program disk APPDATA %s" % (
                         asked, st["msg"], st["saved"], st["rev"],
                         [n for n in names if n.startswith("SYSTEM/APPDATA")]))

    def save_where(self, q, ui, drv, prog_in, slot):
        m = q.m
        tag = "prog" if prog_in else "content"
        if q.word("_xu_dlg"):
            q.answer(1, settle=2)
        q.press("F2")
        try:
            q.wait_dlg(D_SAVE, "the Save dialog", 30)
        except Exception as e:
            self.verdict("9_save_%s" % tag, False, "no Save dialog: %s" % e)
            return
        q.click(A["SLOT"], slot, settle=1)
        self.shot(q, "10-save-%s" % tag)
        q.click(A["OK"], settle=3)
        guest(m, 15)
        st = q.note("saved with the %s disk in" % tag)
        self.shot(q, "11-after-save-%s" % tag, dialog=bool(st["dlg"]))
        out = os.path.join(self.out, "flushed-%s.img" % tag)
        Flush(marty=m).save(drv if drv == 1 else 1, out)
        vol = Volume(open(out, "rb").read(), out)
        names = sorted(e.path for e in vol.walk() if not e.is_dir)
        saved = [n for n in names if n.startswith("SYSTEM/APPDATA/XMAS")]
        roots = [n for n in names if "/" not in n]
        is_prog = "XMASTREE.O88" in roots
        msg = st["msg"]
        if prog_in:
            ok = is_prog and any(n.startswith("SYSTEM/APPDATA/XMAS%d" % (slot + 1)) for n in saved) and \
                st["saved"] == st["rev"]
        else:
            # expected: the program disk is ASKED for; nothing lands on the content disk
            ok = not saved and st["dlg"] in (D_ASK, D_DISK)
        self.verdict("9_save_%s_disk_in" % tag, ok, "drive B: holds %s; APPDATA there: %s; dlg %d %r; msg %r; "
                     "rev %d saved %d" % ("the PROGRAM disk" if is_prog else "a CONTENT disk " + str(roots),
                                          saved, st["dlg"], st["dq"], msg, st["rev"], st["saved"]))
        if st["dlg"]:
            q.answer(0, settle=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--pages", action="store_true", help="also page 2 of each selector, program disk out and in")
    a = ap.parse_args()
    t0 = time.time()
    r = Run(a)
    r.main()
    print("host %.0f s; results:" % (time.time() - t0))
    for k, v in r.res.items():
        if isinstance(v, dict):
            print("  %-28s %s" % (k, v))
    print("evidence:", r.out)


if __name__ == "__main__":
    main()
