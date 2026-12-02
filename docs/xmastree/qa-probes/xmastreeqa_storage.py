#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_storage.py - qa3: XMASTREE saves against real FAT12 faults.

    python3 docs/xmastree/qa-probes/xmastreeqa_storage.py [--case NAME ...]

Modelled on tests/boratype_storage_target.py: every case is a PRIVATE
1.44 MB software disk built by os88disk from the shipped 1.44 MB plan
(XMASTREE.O88, HELP.TXT, every XPK, XMASCGA.O88) with SYSTEM/APPDATA made
faulty on the host; MartyPC's VGA XT (os8088_xt_vga_144) runs the program
from B:, the case is driven from the package's own widget table, and B: is
flushed and read back on the host with os88flush.Volume.

The good slot image is the one the program itself wrote in the 720 KB split
run (qa3-captures/split-720/flushed-prog.img: XMAS2A.XMS, Lviv + Classic
Fir, two gifts) with its generation and name rewritten and its checksum
recomputed.

  missing-folder   no SYSTEM/APPDATA: Save refused with the folder message
  ab               A gen 5 + B gen 4 valid: slot 1 lists A's name; Save
                   writes B as gen 6 and leaves A byte for byte
  full-disk        A gen 5 valid, no B, no free cluster: Save refused (disk
                   full); A byte for byte; the scene unsaved, still in memory
  read-only-files  A gen 5 + B gen 4, both read-only: Save refused; both kept
  truncated        A cut to 20 bytes, no B: slot 1 shows Damaged
  bitflip          A gen 6 with a flipped byte, B gen 5 valid: slot 1 lists
                   B and Load opens B's scene
  newer            A version 2 (checksum right): slot 1 "Saved by a newer
                   version"; Load refused with the newer-version message
  second           two windows: the second says read-only and its Save is
                   refused with the reason; the first saves
"""
import argparse
import os
import struct
import subprocess
import sys
import tempfile
import time
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, dump, CAP, BUILD, ROOT,  # noqa: E402
                            S_EDIT, S_WELCOME, D_NONE, D_ASK, D_SAVE, D_LOAD, A, open_app)
from os88flush import Flush, Volume  # noqa: E402
from os88fat import Fat12  # noqa: E402

CASES = ("missing-folder", "ab", "full-disk", "read-only-files", "truncated", "bitflip", "newer", "second")
SRC = os.path.join(CAP, "split-720", "flushed-prog.img")


def fl16(b):
    a = c = 0
    for v in b:
        a = (a + v) % 255
        c = (c + a) % 255
    return (c << 8) | a


def scene(gen, name, version=1):
    good = Volume(open(SRC, "rb").read(), SRC).read("SYSTEM/APPDATA/XMAS2A.XMS")
    d = bytearray(good)
    struct.pack_into("<H", d, 4, version)
    struct.pack_into("<H", d, 8, gen)
    nm = name.encode()[:15]
    d[14:30] = nm + bytes(16 - len(nm))
    struct.pack_into("<H", d, len(d) - 2, fl16(d[:-2]))
    return bytes(d)


def fixture(work, case):
    folder = os.path.join(work, case)
    os.makedirs(folder)
    files = [os.path.join(BUILD, "xmastree.o88"), os.path.join(ROOT, "apps/xmastree/HELP.TXT")]
    files += [os.path.join(BUILD, "xmastree", f) for f in
              ("XMBASE.XPK", "XMROOM1.XPK", "XMROOM2.XPK", "XMMONO.XPK", "XMCGA.XPK")]
    files += [os.path.join(BUILD, "xmascga.o88")]
    slots = {}
    if case in ("ab", "read-only-files"):
        slots = {"XMAS1A.XMS": scene(5, "Disk A5"), "XMAS1B.XMS": scene(4, "Disk B4")}
    elif case == "full-disk":
        slots = {"XMAS1A.XMS": scene(5, "Disk A5")}
    elif case == "truncated":
        slots = {"XMAS1A.XMS": scene(5, "Disk A5")[:20]}
    elif case == "bitflip":
        a = bytearray(scene(6, "Disk A6"))
        a[20] ^= 0x10
        slots = {"XMAS1A.XMS": bytes(a), "XMAS1B.XMS": scene(5, "Disk B5")}
    elif case == "newer":
        slots = {"XMAS1A.XMS": scene(5, "Disk A5 v2", version=2)}
    args = []
    for n, data in slots.items():
        p = os.path.join(folder, n)
        open(p, "wb").write(data)
        args.append("SYSTEM/APPDATA:" + p)
    img = os.path.join(CAP, "storage", case + ".img")
    os.makedirs(os.path.dirname(img), exist_ok=True)
    cmd = [sys.executable, os.path.join(ROOT, "tools/os88disk.py"), "-o", img, "--size", "1440"] + files + args
    if case != "missing-folder":
        cmd += ["--folder", "SYSTEM/APPDATA"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    if case == "read-only-files":
        raw = bytearray(open(img, "rb").read())
        for n in slots:
            nm = Fat12.raw11(n)
            assert raw.count(nm) == 1
            raw[raw.index(nm) + 11] |= 1
        open(img, "wb").write(raw)
    elif case == "full-disk":
        fat = Fat12(img)
        filler = os.path.join(folder, "FILLER.BIN")
        open(filler, "wb").write(bytes(len(fat.free_clusters()) * fat.spc * fat.bps))
        fat.add(filler, "FILLER.BIN")
        assert not fat.free_clusters()
        fat.save()
    return img, slots


class Case:
    def __init__(self, case, syms, out):
        self.case, self.S, self.out = case, syms, out
        self.log, self.res = [], {"case": case}

    def check(self, key, ok, why):
        self.res[key] = {"pass": bool(ok), "why": why}
        print("  %-26s %s  %s" % (key, "PASS" if ok else "FAIL", why), flush=True)

    def shot(self, q, name, dialog=True):
        crop = q.dlg_rect() if dialog and q.word("_xu_dlg") else None
        return q.shot(os.path.join(self.out, "%s-%s.png" % (self.case, name)), crop)

    def to_editor(self, q):
        q.wait_scr(S_WELCOME, "Welcome", 120)
        M.until(q.m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
        q.click(A["NEW"])
        q.wait_scr(1, "space selector")
        q.pick(2)
        q.wait_scr(2, "tree selector")
        q.pick(1)
        q.settle_dlg(150)
        cell, gift = q.gift_cell()
        guest(q.m, 2)
        q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        fx, fy = q.floor()
        q.mo.to(fx, fy)
        guest(q.m, 1)
        q.mo.click(fx, fy)
        guest(q.m, 4)
        q.press("Escape")
        guest(q.m, 2)
        return q.note("editor, a gift placed")

    def save(self, q, slot=0):
        q.press("F2")
        q.wait_dlg(D_SAVE, "Save dialog", 40)
        guest(q.m, 2)
        self.shot(q, "save-dialog")
        q.click(A["SLOT"], slot, settle=1)
        q.click(A["OK"], settle=3)
        for _ in range(30):
            if q.word("_xu_dlg") != D_SAVE:
                break
            guest(q.m, 1)
        guest(q.m, 2)
        if q.word("_xu_dlg") == D_ASK and q.cstr("_xu_dq", 0).startswith("That slot holds"):
            q.note("replace question")
            self.shot(q, "replace-question")
            q.answer(0, settle=3)               # Replace
        guest(q.m, 6)
        return q.note("after Save")

    def load_dialog(self, q):
        if q.word("_xu_scr") == S_WELCOME or q.word("_xu_nw") == 0:
            q.wait_scr(S_WELCOME, "Welcome", 120)
            M.until(q.m, lambda _: q.find(A["LOAD"]) is not None, "Load Scene", guest=60)
            q.click(A["LOAD"], settle=2)
        else:
            q.press("F3")
        q.wait_dlg(D_LOAD, "Load dialog", 40)
        guest(q.m, 4)
        st = q.note("Load dialog")
        self.shot(q, "load-dialog")
        sts = list(M.pkg_read(q.m, q.win, q.S["_xt_dir_st"], 4))
        names = [q.cstr("_xt_dir_name", i * 16, 16) for i in range(4)]
        return sts, names

    def flushed(self, q):
        p = os.path.join(self.out, self.case + "-flushed.img")
        Flush(marty=q.m).save(1, p)
        v = Volume(open(p, "rb").read(), p)
        out = {}
        for e in v.walk():
            if e.path.startswith("SYSTEM/APPDATA/") and not e.is_dir:
                out[e.path.split("/")[-1]] = v.read(e.path)
        return out

    def run(self, img, slots):
        with os88ui.boot(os.path.join(BUILD, "os8088.img"), apps=img, machine="os8088_xt_vga_144",
                         quick=True) as ui:
            win = open_app(ui)
            q = QA(ui, win, self.S, Mouse(marty=ui.m), self.log)
            try:
                getattr(self, "c_" + self.case.replace("-", "_"))(q, ui, slots)
            except BaseException as e:
                self.res["error"] = repr(e)
                self.res["traceback"] = traceback.format_exc()
                print(traceback.format_exc(), flush=True)
                try:
                    self.shot(q, "zz-error", dialog=False)
                    q.note("at the error")
                except Exception:
                    pass
        self.res["log"] = self.log
        return self.res

    def refused(self, q, slots, words, keep_names):
        st = self.to_editor(q)
        rev = st["rev"]
        st = self.save(q)
        self.shot(q, "refused")
        self.check("refused_with_reason", st["dlg"] == D_ASK and st["dq"][1] == words,
                   "dlg %d %r" % (st["dlg"], st["dq"]))
        self.check("scene_kept_unsaved", st["rev"] == rev and st["saved"] != st["rev"] and st["items"] >= 1
                   and st["room"] == 2, "rev %d saved %d items %d room %d" % (
                       st["rev"], st["saved"], st["items"], st["room"]))
        if st["dlg"]:
            q.answer(0, settle=2)
        # still editing in memory
        q.press("KeyZ") if False else None
        st2 = q.note("after the message")
        self.check("play_continues", st2["scr"] == S_EDIT and st2["dlg"] == D_NONE, "scr %d dlg %d" % (
            st2["scr"], st2["dlg"]))
        files = self.flushed(q)
        for n in keep_names:
            self.check("kept_" + n, files.get(n) == slots.get(n), "%s %s" % (
                n, "byte for byte" if files.get(n) == slots.get(n) else "CHANGED/MISSING: %r" % (files.get(n),)))
        new = sorted(set(files) - set(slots))
        self.check("nothing_new_written", not [n for n in new if n.startswith("XMAS1")], "new files %s" % new)

    def c_missing_folder(self, q, ui, slots):
        self.refused(q, slots, "this disk has no SYSTEM\\APPDATA folder.", [])

    def c_full_disk(self, q, ui, slots):
        self.refused(q, slots, "the disk is full.", ["XMAS1A.XMS"])

    def c_read_only_files(self, q, ui, slots):
        self.refused(q, slots, "the disk is write-protected.", ["XMAS1A.XMS", "XMAS1B.XMS"])

    def c_ab(self, q, ui, slots):
        sts, names = self.load_dialog(q)
        self.check("slot1_lists_newest", sts[0] == 1 and names[0] == "Disk A5", "st %s names %s" % (sts, names))
        q.click(A["CANCEL"], settle=2)
        self.to_editor(q)
        st = self.save(q)
        self.shot(q, "saved", dialog=False)
        files = self.flushed(q)
        b = files.get("XMAS1B.XMS", b"")
        gen_b = struct.unpack_from("<H", b, 8)[0] if len(b) > 10 else None
        self.check("saved", st["saved"] == st["rev"] and st["dlg"] == D_NONE, "msg %r rev %d saved %d" % (
            st["msg"], st["rev"], st["saved"]))
        self.check("wrote_older_B_gen6", gen_b == 6, "B gen %s, %d bytes" % (gen_b, len(b)))
        self.check("A_untouched", files.get("XMAS1A.XMS") == slots["XMAS1A.XMS"], "A byte for byte")

    def c_truncated(self, q, ui, slots):
        sts, names = self.load_dialog(q)
        self.check("slot1_damaged", sts[0] == 2, "st %s names %s (0 empty 1 used 2 damaged 3 newer)" % (
            sts, names))
        q.click(A["CANCEL"], settle=2)

    def c_bitflip(self, q, ui, slots):
        sts, names = self.load_dialog(q)
        self.check("slot1_falls_back_to_B", sts[0] == 1 and names[0] == "Disk B5", "st %s names %s" % (sts, names))
        if sts[0] == 1:
            q.click(A["SLOT"], 0, settle=2)
            if q.word("_xu_dlg") == D_LOAD:         # a click selects; OK opens
                q.click(A["OK"], settle=3)
            q.settle_dlg(150)
            guest(q.m, 8)
            st = q.note("loaded slot 1")
            self.shot(q, "loaded", dialog=False)
            self.check("load_opens_B", st["scr"] == S_EDIT and st["room"] == 2 and st["items"] == 2 and
                       q.cstr("_xt_name", 0, 16) == "Disk B5", "room %d items %d name %r" % (
                           st["room"], st["items"], q.cstr("_xt_name", 0, 16)))

    def c_newer(self, q, ui, slots):
        sts, names = self.load_dialog(q)
        self.check("slot1_newer", sts[0] == 3, "st %s names %s" % (sts, names))
        q.click(A["SLOT"], 0, settle=1)
        q.click(A["OK"], settle=3)
        guest(q.m, 4)
        st = q.note("tried to load")
        self.shot(q, "newer-load")
        self.check("load_refused_newer", st["dlg"] == D_ASK and "newer" in st["dq"][1] or st["dlg"] == D_LOAD,
                   "dlg %d %r msg %r" % (st["dlg"], st["dq"], st["msg"]))

    def c_second(self, q, ui, slots):
        st1 = self.to_editor(q)
        # a second instance from the Disk window
        dw = ui.window("Disk")
        ui.raise_window(dw)
        guest(q.m, 2)
        try:
            w2 = ui.open("XMASTREE.O88", limit=120, win=dw)
        except Exception as e:
            toast = None
            try:
                toast = ui.toast()
            except Exception as e2:
                toast = "unreadable: %r" % e2
            q.shot(os.path.join(self.out, "second-refused.png"))
            free = None
            try:
                import heapmap
                hm = M.heap_read(ui.m, lambda _: heapmap.Map(ui.m, {n: ui._S(n) for n in (
                    "mem_base", "mem_top", "spl_live", "mem_tab")}))
                free = sum(c.para * 16 for c in hm.claims if getattr(c, "free", False))
            except Exception as e3:
                free = "unread: %r" % e3
            self.check("second_instance_starts", False, "the second copy refused to start: toast %r; %s" % (
                toast, str(e).splitlines()[-1][:200]))
            self.res["second_refusal"] = {"toast": toast, "free": free}
            return
        q2 = QA(ui, w2, self.S, q.mo, self.log)
        q2.wait_scr(S_WELCOME, "the second's Welcome", 150)
        guest(q.m, 3)
        r2 = q2.note("second instance")
        self.shot(q2, "second-welcome", dialog=False)
        self.check("second_is_readonly", r2["ro"] == 1, "xt_readonly %d msg %r" % (r2["ro"], r2["msg"]))
        st = self.to_editor(q2)
        st = self.save(q2)
        self.shot(q2, "second-save")
        self.check("second_save_refused", st["dlg"] == D_ASK and "another Christmas Tree window" in st["dq"][1]
                   and st["saved"] != st["rev"], "dlg %d %r" % (st["dlg"], st["dq"]))
        if st["dlg"]:
            q2.answer(0, settle=2)
        ui.close(w2, limit=120)
        guest(q.m, 3)
        for _ in range(3):
            if not any(x for x in ui.windows() if "Decorator" in str(x)):
                break
            if q2.word("_xu_dlg") == D_ASK:     # the unsaved question: Don't save
                q2.answer(1, settle=2)
            guest(q.m, 2)
        ui.raise_window(q.win)
        guest(q.m, 2)
        st = self.save(q)
        self.check("first_saves", st["saved"] == st["rev"] and st["dlg"] == D_NONE, "msg %r rev %d saved %d" % (
            st["msg"], st["rev"], st["saved"]))
        files = self.flushed(q)
        self.check("first_save_on_disk", "XMAS1A.XMS" in files, "files %s" % sorted(files))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", action="append", choices=CASES)
    a = ap.parse_args()
    out = os.path.join(CAP, "storage")
    os.makedirs(out, exist_ok=True)
    syms = symbols()
    allres = []
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="xmqa-storage-") as work:
        for case in a.case or CASES:
            print("== case", case, flush=True)
            img, slots = fixture(work, case)
            res = Case(case, syms, out).run(img, slots)
            allres.append(res)
            dump(os.path.join(out, "report.json"), allres)
    print("host %.0f s" % (time.time() - t0))
    for r in allres:
        bad = [k for k, v in r.items() if isinstance(v, dict) and v.get("pass") is False]
        print("%-16s %s %s" % (r["case"], "FAIL " + str(bad) if bad or "error" in r else "PASS",
                               r.get("error", "")))


if __name__ == "__main__":
    main()
