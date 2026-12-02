#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_newscenes.py - qa3 (round A, qa2-08): ten New Scenes across the
360 KB colour set, one drive, counting the disk prompts.

    python3 docs/xmastree/qa-probes/xmastreeqa_newscenes.py

MartyPC VGA XT (os8088_xt_vga), the system disk in A:, the program disk in B:.
Each scene: New Scene (Don't save), Choose Your Space, Choose Your Tree; every
insert-disk prompt is answered by putting in the disk it names and Retry.
The disks: program = XMSTART (Kyiv; trees 1, 5, 8, 16) and the pictures;
360b = XMROOM1 (rooms 2-8) + XMMONO; 360c = XMBASE (colour trees, Kyiv) +
XMROOM2 (rooms 9-16).

Checks per scene: the scene that opens is the one chosen; the prompts are
exactly one per disk that is needed and not in the drive (the program disk
for the selector's pictures when a content disk is in; then the room's disk;
then the tree's), none for the disk already in, none twice, none after the
scene has opened.
"""
import os
import re
import sys
import time
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_ASK, D_DISK, A, TX, open_app)

OUT = os.path.join(CAP, "newscenes-360")
DISKS = {"prog": "xmastree360.img", "b": "xmastree360b.img", "c": "xmastree360c.img"}
PACK_DISK = {"XMSTART.XPK": "prog", "XMROOM1.XPK": "b", "XMMONO.XPK": "b", "XMBASE.XPK": "c", "XMROOM2.XPK": "c"}
STARTER_TREES = (1, 5, 8, 16)
COMBOS = [(1, 1), (2, 3), (12, 7), (1, 5), (5, 16), (16, 10), (3, 1), (9, 2), (7, 12), (14, 14)]


def room_disk(r):
    return "prog" if r == 1 else "b" if r <= 8 else "c"


def tree_disk(t):
    return "prog" if t in STARTER_TREES else "c"


def expected(cur, room, tree):
    """the prompts a one-drive player should see, in order.

    The selectors need the program disk for their pictures, so it is in the
    drive when the tree is picked, and the starter content on it (Kyiv;
    trees 1, 5, 8, 16 in XMSTART.XPK) is read then at no cost: only the
    CONTENT disks the room and the tree need are asked for after that, each
    once, room first. (Round A/B's model asked for the program disk again
    after a content disk for a starter tree; the game rightly does not.)"""
    out = []
    if cur != "prog":
        out.append("prog")                      # the selectors' pictures
    for d in (room_disk(room), tree_disk(tree)):
        if d != "prog" and d not in out:
            out.append(d)
    return out

class Run:
    def __init__(self):
        os.makedirs(OUT, exist_ok=True)
        self.paths = {k: copy_img(os.path.join(BUILD, v), "newscenes-" + k) for k, v in DISKS.items()}
        self.cur = "prog"
        self.log = []
        self.scenes = []

    def swap(self, q, d):
        q.m.mount(1, self.paths[d])
        guest(q.m, 3)
        self.cur = d

    def serve(self, q, prompts, until, secs=240, settle=6):
        """answer prompts until `until()` holds with no dialog for `settle` s"""
        m = q.m
        quiet = 0.0
        t0 = time.time()
        g = 0.0
        while g < secs:
            dlg = q.word("_xu_dlg")
            if dlg == D_DISK:
                dq = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                if dq[0] == TX[0x1118]:
                    want = "prog"
                else:
                    mm = re.search(r"\((XM\w+\.XPK)\)", dq[1])
                    want = PACK_DISK.get(mm[1]) if mm else None
                rec = {"in_drive": self.cur, "asks": want, "dq": dq, "scr": q.word("_xu_scr"),
                       "npwhat": q.word("_xu_npwhat") if dq[0] == TX[0x1118] else None}
                prompts.append(rec)
                print("    prompt: in %s, asks %s %r (scr %d)" % (self.cur, want, dq, rec["scr"]), flush=True)
                if len(prompts) > 8 or want is None:
                    raise SystemExit("prompt loop: %r" % prompts)
                q.shot(os.path.join(OUT, "s%02d-prompt%d.png" % (len(self.scenes) + 1, len(prompts))), q.dlg_rect())
                if want != self.cur:
                    self.swap(q, want)
                q.answer(0, settle=2)           # Retry
                quiet = 0.0
                continue
            if dlg == D_ASK:
                dq = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                prompts.append({"question": dq})
                q.answer(0, settle=2)
                quiet = 0.0
                continue
            if dlg == D_NONE and until():
                if quiet >= settle:
                    return True
            else:
                quiet = 0.0 if dlg != D_NONE else quiet
            guest(m, 1.5)
            quiet += 1.5
            g += 1.5
        return False

    def scene(self, q, ui, k, room, tree):
        m = q.m
        start_disk = self.cur
        prompts = []
        exp = expected(start_disk, room, tree)
        print("scene %d: room %d tree %d, %s in the drive, expect prompts %s" % (k, room, tree, start_disk, exp),
              flush=True)
        if q.word("_xu_scr") == S_WELCOME:
            q.click(A["NEW"])
        else:
            q.menu("File", "New Scene...")
            for _ in range(20):
                if q.word("_xu_dlg") == D_ASK or q.word("_xu_scr") == S_SPACE:
                    break
                guest(m, 1)
            if q.word("_xu_dlg") == D_ASK:
                q.answer(1, settle=2)           # Don't save
        q.wait_scr(S_SPACE, "space selector", 60)
        guest(m, 3)
        self.serve(q, prompts, lambda: q.word("_xu_scr") == S_SPACE and q.find(A["CARD"]) is not None, settle=3)
        q.pick(room)
        q.wait_scr(S_TREE, "tree selector", 90)
        guest(m, 3)
        self.serve(q, prompts, lambda: q.word("_xu_scr") == S_TREE and q.find(A["CARD"]) is not None, settle=3)
        q.pick(tree)
        n_before_open = None

        def opened():
            return q.word("_xu_scr") == S_EDIT and q.w("_xu_pend") == 0 and q.w("_xt_loading") == 0

        ok = self.serve(q, prompts, opened, secs=300, settle=8)
        st = q.note("scene %d opened" % k)
        q.shot(os.path.join(OUT, "s%02d-room%02d-tree%02d.png" % (k, room, tree)))
        asks = [p["asks"] for p in prompts if "asks" in p]
        dup = len(asks) != len(set(asks))
        in_drive = [p for p in prompts if p.get("asks") and p["asks"] == p["in_drive"]]
        after_open = [p for p in prompts if p.get("scr") == S_EDIT]
        good = ok and st["room"] == room and st["tree"] == tree and st["base_room"] == room and \
            st["tree_id"] == tree and asks == exp and not dup and not in_drive
        rec = {"scene": k, "room": room, "tree": tree, "start_disk": start_disk, "expected": exp, "asked": asks,
               "prompts": prompts, "opened": ok, "state": {x: st[x] for x in ("room", "tree", "base_room",
                                                                             "tree_id", "msg")},
               "duplicate": dup, "asked_for_disk_in_drive": in_drive, "prompts_in_editor": after_open,
               "pass": good}
        self.scenes.append(rec)
        print("scene %-2d room %2d tree %2d  %s  expected %s asked %s%s%s" % (
            k, room, tree, "PASS" if good else "FAIL", exp, asks, " DUP" if dup else "",
            " IN-EDITOR %d" % len(after_open) if after_open else ""), flush=True)
        return rec

    def main(self):
        syms = symbols()
        t0 = time.time()
        err = None
        try:
            with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=self.paths["prog"], machine="os8088_xt_vga",
                             quick=True) as ui:
                win = open_app(ui)
                q = QA(ui, win, syms, Mouse(marty=ui.m), self.log)
                q.wait_scr(S_WELCOME, "Welcome", 120)
                M.until(ui.m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
                try:
                    for k, (room, tree) in enumerate(COMBOS, 1):
                        self.scene(q, ui, k, room, tree)
                        dump(os.path.join(OUT, "report.json"), {"scenes": self.scenes})
                except BaseException as e:
                    err = traceback.format_exc()
                    print(err, flush=True)
                    try:
                        q.shot(os.path.join(OUT, "zz-error.png"))
                        q.note("at the error")
                    except Exception:
                        pass
        finally:
            dump(os.path.join(OUT, "report.json"), {"scenes": self.scenes, "error": err,
                                                    "host_s": round(time.time() - t0)})
        n = sum(1 for s in self.scenes if s["pass"])
        print("%d of %d scenes PASS; prompts %d (expected %d)" % (
            n, len(self.scenes), sum(len(s["asked"]) for s in self.scenes),
            sum(len(s["expected"]) for s in self.scenes)))


if __name__ == "__main__":
    Run().main()
