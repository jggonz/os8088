#!/usr/bin/env python3
"""MANUAL PROBE - not a gate.

xmastreeqa_adapt - QA 2's adapter/kernel session for Christmas Tree
Decorator (XMASTREE.O88), driven from the INSTALLED disk set.

    python3 docs/xmastree/qa-probes/xmastreeqa_adapt.py --env cga  [--out DIR] [--steps ...]
    python3 docs/xmastree/qa-probes/xmastreeqa_adapt.py --env herc|ega|vga|vesa800|vesa1024|mega

One complete short session per environment, every step confirmed against the
package's own state (xu_scr, xu_dlg, xt_nitems, xt_pt_reason) and every
position read from its widget table (xu_w*) - never remembered coordinates:

  launch     the Disk window opens B:XMASTREE.O88 (heap snapshot first)
  welcome    Welcome
  spaces     New Scene -> space selector page 1, page 2 (thumbnails)
  trees      a room chosen -> tree selector page 1, page 2
  editor     a tree chosen -> the editor, bare (insert-disk prompts answered
             by swapping the disk that holds the named pack, shot first)
  place      a bauble on the tree and a wreath on the wall by KEYS (the
             placement cursor walked until xt_pt_reason is OK), a gift on
             the floor by MOUSE (logical -> display through xt_rowinv)
  effects    snow on/off, fire on/off where the room has a heat source
  fullscr    F: native full screen, shot, F back
  save       Save dialog, slot 1, Enter
  quit       Ctrl+Q / File > Quit, the unsaved prompt answered; heap after
             compared with the heap before

QA lane (qa2). Soak-tier shape, not registered: it is the QA pass's own
instrument. Shots go to DIR (default build/xmqa2/<env>).
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests"),
                os.path.join(ROOT, "tests", "xmrt"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import heapmap  # noqa: E402
from xmdrive import symbols  # noqa: E402

# xt_ui.h
S_WELCOME, S_SPACE, S_TREE, S_EDIT, S_CELEB = 0, 1, 2, 3, 4
D_NONE, D_SAVE, D_LOAD, D_SET, D_HELP, D_ASK, D_DISK = range(7)
A = dict(NEW=1, CONT=2, LOAD=3, SETT=4, HELP=5, QUIT=6, CARD=7, PPREV=8, PNEXT=9,
         BACK=10, USE=11, RPREV=12, RPLAY=13, RNEXT=14, TAB=15, CELL=16, PALPREV=17,
         PALNEXT=18, SWATCH=19, FIRE=20, SNOW=21, LIGHTS=22, UNDO=23, REDO=24,
         CLEAR=25, SAVE=26, CELEB=27, ROOM=28, SLOT=29, FIELD=30, OK=31, CANCEL=32,
         ANS=33, HPREV=34, HNEXT=35, HPAGE=36, OPT=37, PAGE=38, RETRY=39, DELETE=40)
ANAME = {v: k for k, v in A.items()}
F_DIS, F_ON = 1, 2
TAB_TREE, TAB_ROOM, TAB_LIGHTS, TAB_MORE = 0, 1, 2, 3
LR_ROOM = 1
LAYS = {0: "FULL", 1: "MID", 2: "COMPACT"}
PACKS = ("XMBASE.XPK", "XMROOM1.XPK", "XMROOM2.XPK", "XMMONO.XPK", "XMCGA.XPK", "XMSTART.XPK")
DEC_BAUBLE, DEC_WREATH, DEC_GIFT = 1, 25, 20
REASON = {0: "OK", 1: "NOOP", 2: "FULL", 3: "UNIQUE", 4: "NODEF", 5: "NOWALL", 6: "NOSHELF",
          7: "NOFLOOR", 8: "NOTREE", 9: "STAND", 10: "NOANCHOR", 11: "NOPATH", 12: "FAR",
          13: "SURFACE", 14: "EDGE", 15: "NOVARIANT"}

# which disk of each set holds a file (tools/os88xmdisk.py table)
SET360 = {"prog": "xmastree360.img", "XMSTART.XPK": "xmastree360.img",
          "XMMONO.XPK": "xmastree360b.img", "XMROOM1.XPK": "xmastree360b.img",
          "XMBASE.XPK": "xmastree360c.img", "XMROOM2.XPK": "xmastree360c.img",
          "XMCGA.XPK": "xmastree360d.img"}
SET720 = {"prog": "xmastree720.img", "XMBASE.XPK": "xmastree720.img",
          "XMMONO.XPK": "xmastree720.img", "XMROOM1.XPK": "xmastree720b.img",
          "XMROOM2.XPK": "xmastree720b.img", "XMCGA.XPK": "xmastree720b.img"}
SET144 = {"prog": "xmastree.img"}

ENVS = {
    "cga": dict(emu="marty", machine="os8088_5150_cga_gla", image="os8088-360.img", set=SET360,
                room=2, tree=2, want=(640, 200, 1)),
    "herc": dict(emu="marty", machine="os8088_5150_herc_gla", image="os8088-360.img", set=SET360,
                 room=4, tree=10, want=(720, 348, 1)),
    "herc86": dict(emu="86box", machine="os8088_5150_herc_gla", image="os8088-360.img", set=SET360,
                   room=4, tree=10, want=(720, 348, 1)),
    "ega": dict(emu="86box", machine="xt_ega_640k", image="os8088-360.img", set=SET360,
                room=4, tree=6, want=(640, 350, 4)),
    "vga": dict(emu="qemu", machine="os8088_xt_vga", image="os8088.img", set=SET144,
                room=4, tree=11, want=(640, 480, 4)),
    "xtvga": dict(emu="marty", machine="os8088_xt_vga_144", image="os8088.img", set=SET144,
                  room=1, tree=1, want=(640, 480, 4)),
    "herc720": dict(emu="marty", machine="os8088_5150_herc_mpu_720_gla", image="os8088-720.img", set=SET720,
                    room=1, tree=1, want=(720, 348, 1)),
    "qcga": dict(emu="qemu", machine="os8088_xt_vga", image="os8088.img", set=SET144, knob="VIDEO=cga",
                 room=1, tree=1, want=(640, 200, 1)),
    "qherc": dict(emu="qemu", machine="os8088_xt_vga", image="os8088.img", set=SET144, knob="VIDEO=herc",
                  room=1, tree=1, want=(720, 348, 1)),
    "mega": dict(emu="86box", machine="os8088_xt_vga", image="mega.img", set=SET144, mega=True,
                 room=4, tree=3, want=(640, 480, 4)),
    "vesa800": dict(emu="qemu", machine="os8088_xt_vga", image="vesa8.img", set=SET144,
                    room=13, tree=14, want=(800, 600, 8)),
    "vesa1024": dict(emu="qemu", machine="os8088_xt_vga", image="vesa.img", set=SET144,
                     room=16, tree=7, want=(1024, 768, 16)),
}


class Sess:
    def __init__(self, ui, syms, out, dset, disks):
        self.ui, self.m, self.S, self.out = ui, ui.m, syms, out
        self.dset, self.disks = dset, disks     # name -> private copy path
        self.inB = disks.get(dset["prog"])
        self.win = None
        self.log = []
        self.res = {}
        self.steps = []

    # ---- guest reads -------------------------------------------------------
    def rd(self, name, n, off=0):
        return M.pkg_read(self.m, self.win, self.S[name] + off, n)

    def words(self, name, n=1, off=0):
        return list(struct.unpack("<%dh" % n, self.rd(name, 2 * n, off * 2)))

    def word(self, name):
        return self.words(name)[0]

    def byte(self, name, off=0):
        return self.rd(name, 1, off)[0]

    def widgets(self):
        nw = self.word("_xu_nw")
        if not 0 < nw <= 96:                    # XU_WMAX: a screen and its dialog (fd4d6fdde)
            return []
        x, y = self.words("_xu_wx", nw), self.words("_xu_wy", nw)
        w, h = self.words("_xu_ww", nw), self.words("_xu_wh", nw)
        k, a = self.rd("_xu_wk", nw), self.rd("_xu_wa", nw)
        n, f = self.rd("_xu_wn", nw), self.rd("_xu_wf", nw)
        return [dict(i=i, x=x[i], y=y[i], w=w[i], h=h[i], k=k[i], a=a[i], n=n[i], f=f[i])
                for i in range(nw)]

    def find(self, action, n=None):
        ws = self.widgets()
        if self.word("_xu_dlg") and "_xu_dlg0" in self.S:      # the open dialog's widgets first
            d0 = self.word("_xu_dlg0")
            ws = ws[d0:] + ws[:d0]
        for wd in ws:
            if wd["a"] == action and (n is None or wd["n"] == n):
                return wd
        return None

    def state(self):
        st = {"scr": self.word("_xu_scr"), "dlg": self.word("_xu_dlg"),
              "fa": ANAME.get(self.word("_xu_fa"), self.word("_xu_fa")), "fn": self.word("_xu_fn"),
              "items": self.byte("_xt_nitems"), "room": self.byte("_xt_room"),
              "tree": self.byte("_xt_tree"), "lay": LAYS.get(self.word("_xt_lay")),
              "rows": self.word("_xt_rows"), "bpp": self.word("_xt_bpp"),
              "lr": [self.words("_xt_lr", 4, i * 4) for i in range(5)]}
        return st

    def say(self, msg):
        line = "%7.1f %s" % (time.monotonic() - T0, msg)
        print(line, flush=True)
        self.log.append(line)

    # ---- time ---------------------------------------------------------------
    def g(self, secs):
        M.guest_sleep(self.m, secs)

    def until(self, cond, what, secs=60.0):
        t = 0.0
        while t < secs:
            try:
                if cond():
                    return t
                if (getattr(self, "decline_pics", False) and self.word("_xu_dlg") == D_DISK
                        and self.word("_xu_dcode") == 99 and self.word("_xu_npwhat") == -2
                        and self.find(A["ANS"], 1) is not None):
                    self.res.setdefault("pictures_declined", []).append(what)
                    self.click(A["ANS"], 1, settle=1.0)
            except M.MartyError:
                pass
            self.g(0.25)
            t += 0.25
        self.shot("FAIL-" + what.replace(" ", "_")[:40])
        raise SystemExit("qa2: FAIL - %s not within %.0f guest seconds; state %s"
                         % (what, secs, self.state()))

    def settle(self, what="the screen", secs=90.0):
        """the dirty queue empty and no load running, twice in a row"""
        def idle():
            return self.word("_xt_qn") == 0 and self.word("_xt_loading") == 0
        self.until(lambda: idle() and (self.g(0.4) or idle()), what + " settled", secs)

    # ---- input --------------------------------------------------------------
    def key(self, name, n=1):
        for _ in range(n):
            self.ui.press(name, done=False)
            self.g(0.08)

    def ctrl(self, name):
        self.m.key("ControlLeft", up=False)
        self.ui.press(name, done=False)
        self.m.key("ControlLeft", down=False)

    def click_at(self, x, y, settle=0.6):
        self.ui.mo.to(x, y)
        self.g(0.2)
        self.ui.mo.click(x, y)
        self.g(settle)

    def click(self, action, n=None, settle=0.6):
        wd = self.find(action, n)
        if wd is None:
            raise SystemExit("qa2: no widget %s n=%s on screen %d dlg %d: %s" % (
                ANAME.get(action), n, self.word("_xu_scr"), self.word("_xu_dlg"),
                [(ANAME.get(w["a"]), w["n"]) for w in self.widgets()]))
        self.click_at(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, settle)
        return wd

    # ---- evidence -----------------------------------------------------------
    def shot(self, name):
        try:
            w, h, data = self.m.fbuf()
            path = os.path.join(self.out, name + ".png")
            M.write_png_rgb(path, w, h, data)
            self.say("shot %s (%dx%d)" % (name, w, h))
        except Exception as e:     # a picture is evidence, not the run
            self.say("shot %s FAILED: %s" % (name, e))

    # ---- disks --------------------------------------------------------------
    def swap_to(self, img):
        """flush the disk now in B: back to its private copy, insert `img`"""
        if self.inB == img:
            return
        if self.dset is SET144:
            raise SystemExit("qa2: the 1.44 MB set asked for a disk swap")
        self.m.pause()
        self.m.flush(1, self.inB)
        self.m.mount(1, img)
        self.m.run()
        self.say("swapped B: %s -> %s" % (os.path.basename(self.inB), os.path.basename(img)))
        self.inB = img
        self.swaps = getattr(self, "swaps", 0) + 1
        self.g(2.5)                    # no change line: the motor must stop first

    def answer_disk(self, tries=4):
        """an insert-disk dialog: shoot it, insert the disk holding its pack,
        Retry. Returns the packs asked for."""
        asked = []
        for _ in range(tries):
            if self.word("_xu_dlg") != D_DISK:
                return asked
            if self.word("_xu_dcode") == 99:            # XU_DC_PROG: the program disk (qa2-01's fix)
                name = "PROGRAM"
                npw = self.word("_xu_npwhat")
                self.res.setdefault("prog_prompts", []).append(
                    {"npwhat": npw, "what": {-2: "pictures", -1: "load"}.get(npw, "save slot %d" % npw),
                     "scr": self.word("_xu_scr"), "inB": os.path.basename(self.inB)})
                self.say("program-disk prompt: %s" % self.res["prog_prompts"][-1])
            else:
                pk = self.word("_xp_err_pack")
                name = PACKS[pk] if 0 <= pk < len(PACKS) else "?%d" % pk
            asked.append(name)
            self.settle("the insert-disk dialog")
            self.shot("disk-prompt-%d-%s" % (len(asked), name.split(".")[0]))
            self.say("insert-disk dialog asks for %s (xp_err=%d)" % (name, self.word("_xp_err")))
            want = self.disks.get(self.dset["prog"] if name == "PROGRAM" else self.dset.get(name, ""))
            if want is None:
                raise SystemExit("qa2: the dialog asks for %s, which no disk of this set holds" % name)
            if want == self.inB:
                self.say("  ...but that disk IS in B: - a wrong prompt")
                self.res.setdefault("defects", []).append("disk prompt for %s while it is in B:" % name)
            self.swap_to(want)
            if self.word("_xu_dlg") != D_DISK or self.find(A["ANS"], 0) is None:
                self.say("  ...the prompt closed by itself while the disk went in")
                self.res.setdefault("prompt_closed_itself", []).append(name)
                continue
            self.click(A["ANS"], 0, settle=1.0)
            self.until(lambda: self.word("_xt_loading") == 0, "the retried load", 120)
            self.g(1.0)
        return asked


def heap(ui):
    try:
        return _heap(ui)
    except Exception as e:          # kern_mega's table may not read this way
        print("heap read failed: %s" % e)
        return None


def _heap(ui):
    return M.heap_read(ui.m, lambda _: heapmap.Map(
        ui.m, {n: ui._S(n) for n in ("mem_base", "mem_top", "spl_live", "mem_tab")}))


def ours(before, after):
    if before is None or after is None:
        return "unreadable"
    old = set((c.seg, c.para, c.own) for c in before.claims)
    gone = [(c.para, c.own) for c in before.claims
            if (c.seg, c.para, c.own) not in set((d.seg, d.para, d.own) for d in after.claims)]
    out = []
    for c in after.claims:
        if (c.seg, c.para, c.own) in old:
            continue
        if (c.para, c.own) in gone:             # the same block, compacted to a new segment
            gone.remove((c.para, c.own))
            continue
        out.append({"seg": "%04X" % c.seg, "bytes": c.para * 16, "movable": not c.pinned,
                    "owner": heapmap.owner(c.own)})
    return out


def display(ui):
    return {"kind": ui._byte("vid_kind") if ui._has("vid_kind") else None,
            "w": ui._word("vid_w"), "h": ui._word("vid_h"),
            "bpp": ui._byte("vid_bpp") if ui._has("vid_bpp") else None}


# ---- the steps ---------------------------------------------------------------
def pick_card(s, cid):
    """page to the card's page, click it (select), click it again (use)"""
    s.until(lambda: any(w["a"] == A["CARD"] for w in s.widgets()), "the selector's cards", 120)
    per = len([w for w in s.widgets() if w["a"] == A["CARD"]])
    page = (cid - 1) // per
    for _ in range(6):
        cur = s.word("_xu_spage")
        if cur == page:
            break
        s.click(A["PNEXT"] if page > cur else A["PPREV"])
        s.until(lambda: s.word("_xu_spage") != cur, "selector page %d" % page)
        s.settle("the selector page")
    n = (cid - 1) % per
    scr = s.word("_xu_scr")
    sel = "_xu_selroom" if scr == S_SPACE else "_xu_seltree"
    if s.word(sel) != cid:
        s.click(A["CARD"], n)
        s.until(lambda: s.word(sel) == cid, "card %d selected" % cid)
    s.settle("the card")
    s.shot("%s-chosen" % ("space" if scr == S_SPACE else "tree"))
    s.click(A["USE"])


def selector_pages(s, tag):
    if "thumbs" in s.steps:                      # every page, then back to the first
        s.settle(tag + " page 1", 120)
        npg = 1
        while True:
            s.shot("%s-all-p%d" % (tag, npg))
            nx = s.find(A["PNEXT"])
            if nx is None or nx["f"] & F_DIS or npg >= 8:
                break
            cur = s.word("_xu_spage")
            s.click(A["PNEXT"])
            s.until(lambda: s.word("_xu_spage") != cur, tag + " next page")
            s.settle(tag + " page", 120)
            npg += 1
        while s.word("_xu_spage") != 0:
            cur = s.word("_xu_spage")
            s.click(A["PPREV"])
            s.until(lambda: s.word("_xu_spage") != cur, tag + " previous page")
        s.settle(tag + " page 1", 120)
    s.settle(tag + " page 1", 120)
    s.shot("%s-p1" % tag)
    s.res[tag + "_p1_widgets"] = len(s.widgets())
    s.click(A["PNEXT"])
    s.until(lambda: s.word("_xu_spage") == 1, tag + " page 2")
    s.settle(tag + " page 2", 120)
    s.shot("%s-p2" % tag)
    s.click(A["PPREV"])
    s.until(lambda: s.word("_xu_spage") == 0, tag + " page 1 again")


def focus_cell(s, idx):
    """Tab to the palette, arrows to cell idx (keyboard only)"""
    def foc():
        return s.word("_xu_fa"), s.word("_xu_fn")

    def press_wait(k):
        was = foc()
        s.key(k)
        for _ in range(10):
            if foc() != was:
                return
            s.g(0.12)

    for _ in range(14):
        if foc()[0] == A["CELL"]:
            break
        press_wait("Tab")
    else:
        raise SystemExit("qa2: Tab never reached the palette: %s" % s.state())
    tgt = s.find(A["CELL"], idx)
    for _ in range(12):
        fa, fn = foc()
        if fa == A["CELL"] and fn == idx:
            return
        cur = s.find(fa, fn)
        if cur is None:
            break
        if cur["y"] < tgt["y"]:
            press_wait("ArrowDown")
        elif cur["y"] > tgt["y"]:
            press_wait("ArrowUp")
        elif cur["x"] < tgt["x"]:
            press_wait("ArrowRight")
        else:
            press_wait("ArrowLeft")
    nw = s.word("_xu_nw")
    wg = s.rd("_xu_wg", nw)
    s.shot("FAIL-focus")
    raise SystemExit("qa2: arrows never reached cell %d (at %d) state %s tool %d kcur %d widgets %s" % (
        idx, s.word("_xu_fn"), s.state(), s.word("_xu_tool"), s.word("_xu_kcur"),
        [(ANAME.get(w["a"]), w["n"], w["f"], wg[w["i"]], w["x"], w["y"]) for w in s.widgets()]))


def palette_index(s, tab, defid):
    """switch to `tab` (mouse on the tab widget), find defid in xu_pal,
    paging the palette until it shows; returns its cell index on the page"""
    if s.word("_xu_tab") != tab:
        s.click(A["TAB"], tab)
        s.until(lambda: s.word("_xu_tab") == tab, "tab %d" % tab)
    s.settle("the palette")
    for _ in range(4):
        cpp, page, npal = s.word("_xu_cpp"), s.word("_xu_ppage"), s.word("_xu_npal")
        pal = s.words("_xu_pal", max(npal, 1))
        if defid in pal:
            at = pal.index(defid)
            if at // cpp == page:
                return at % cpp
            s.click(A["PALNEXT"] if at // cpp > page else A["PALPREV"])
            s.settle("the palette page")
            continue
        raise SystemExit("qa2: def %d is not on tab %d: %s" % (defid, tab, pal))
    raise SystemExit("qa2: could not page to def %d" % defid)


def walk_valid(s, moves, what, pre=()):
    """press `pre` (shifted), then keys from `moves` until the preview's
    reason is OK"""
    for k in pre:
        s.m.key("ShiftLeft", up=False)
        s.g(0.1)                      # a person's Shift leads the arrow (qa2-16's sampled Shift)
        s.ui.press(k, done=False)
        s.m.key("ShiftLeft", down=False)
        s.g(0.1)
    s.g(0.4)
    r = s.byte("_xt_pt_reason")
    for k in moves:
        if r == 0:
            break
        s.m.key("ShiftLeft", up=False)
        s.g(0.1)
        s.ui.press(k, done=False)
        s.m.key("ShiftLeft", down=False)
        s.g(0.15)
        r = s.byte("_xt_pt_reason")
    s.say("%s: cursor %d,%d reason %s" % (what, s.word("_xu_kx"), s.word("_xu_ky"), REASON.get(r, r)))
    return r == 0


def place_by_keys(s, tab, defid, moves, what, pre=()):
    idx = palette_index(s, tab, defid)
    focus_cell(s, idx)
    s.key("Enter")                    # pick: straight to the room, cursor on
    s.until(lambda: s.word("_xu_tool") == defid, what + " picked")
    s.g(0.5)
    k0 = (s.word("_xu_kx"), s.word("_xu_ky"))
    s.key("ArrowUp")
    s.g(0.4)
    k1 = (s.word("_xu_kx"), s.word("_xu_ky"))
    s.m.key("ShiftLeft", up=False)
    s.g(0.3)                          # Shift held well before and after the arrow
    s.ui.press("ArrowUp", done=False)
    s.g(0.3)
    s.m.key("ShiftLeft", down=False)
    s.g(0.4)
    k2 = (s.word("_xu_kx"), s.word("_xu_ky"))
    s.say("%s: cursor %s, Up -> %s, Shift+Up -> %s" % (what, k0, k1, k2))
    s.res.setdefault("arrow_probe", []).append([k0, k1, k2])
    ok = walk_valid(s, moves, what, pre)
    n0 = s.byte("_xt_nitems")
    s.key("Enter")
    s.settle(what + " placed")
    placed = s.byte("_xt_nitems") - n0
    s.say("%s by keys: %s (items %d)" % (what, "PLACED" if placed == 1 else "NOT placed", n0 + placed))
    s.shot("placed-" + what.split()[0])
    s.key("Escape")                   # drop the tool
    s.g(0.3)
    return placed == 1 and ok


def place_by_mouse(s, tab, defid, lx, ly, what):
    idx = palette_index(s, tab, defid)
    cell = s.find(A["CELL"], idx)
    s.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2)
    s.until(lambda: s.word("_xu_tool") == defid, what + " picked by mouse")
    rx, ry, rw, rh = s.state()["lr"][LR_ROOM]
    inv = s.words("_xt_rowinv", 1, ly)[0]
    dx, dy = rx + lx, ry + inv
    s.ui.mo.to(dx, dy)
    s.g(0.6)
    s.say("%s: mouse at display %d,%d (logical %d,%d), reason %s" % (
        what, dx, dy, lx, ly, REASON.get(s.byte("_xt_pt_reason"))))
    n0 = s.byte("_xt_nitems")
    s.ui.mo.click(dx, dy)
    s.settle(what + " placed")
    placed = s.byte("_xt_nitems") - n0
    s.say("%s by mouse: %s" % (what, "PLACED" if placed == 1 else "NOT placed"))
    s.shot("placed-" + what.split()[0])
    s.key("Escape")
    return placed == 1


def place_wall_mouse(s, defid, avoid_x, what):
    """pick by mouse, sweep the pointer over a coarse grid of the upper room
    (skipping the tree's column) until the preview says OK, click there"""
    idx = palette_index(s, TAB_ROOM, defid)
    cell = s.find(A["CELL"], idx)
    s.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2)
    s.until(lambda: s.word("_xu_tool") == defid, what + " picked by mouse")
    rx, ry, rw, rh = s.state()["lr"][LR_ROOM]
    pts = [(x, y) for y in (110, 80, 140, 60, 170) for x in (60, 400, 110, 350, 160, 300, 30, 420)
           if abs(x - avoid_x) > 80]
    for lx, ly in pts:
        dx, dy = rx + lx, ry + s.words("_xt_rowinv", 1, ly)[0]
        s.ui.mo.to(dx, dy)
        s.g(0.35)
        if s.byte("_xt_pt_reason") == 0:
            break
    else:
        s.say("%s: no valid wall point on the grid" % what)
        s.key("Escape")
        return False
    s.say("%s: valid at logical %d,%d (display %d,%d)" % (what, lx, ly, dx, dy))
    n0 = s.byte("_xt_nitems")
    s.ui.mo.click(dx, dy)
    s.settle(what + " placed")
    placed = s.byte("_xt_nitems") - n0
    s.say("%s by mouse: %s" % (what, "PLACED" if placed == 1 else "NOT placed"))
    s.shot("placed-" + what.split()[0])
    s.key("Escape")
    return placed == 1


def hidden_check(s):
    """qa2-14: a wreath (wall item) wholly behind the canopy is refused, XT_R_HIDDEN (26)"""
    idx = palette_index(s, TAB_ROOM, DEC_WREATH)
    cell = s.find(A["CELL"], idx)
    s.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2)
    s.until(lambda: s.word("_xu_tool") == DEC_WREATH, "the wreath picked")
    rx, ry, rw, rh = s.state()["lr"][LR_ROOM]
    seen = {}
    for ly in range(60, 260, 10):
        for lx in range(40, 440, 10):
            s.ui.mo.to(rx + lx, ry + s.words("_xt_rowinv", 1, ly)[0])
            s.g(0.12)
            r = s.byte("_xt_pt_reason")
            seen[r] = seen.get(r, 0) + 1
            if r == 26:
                s.shot("hidden-preview")
                n0 = s.byte("_xt_nitems")
                s.ui.mo.click(*s.ui.mo.where())
                s.g(1.0)
                s.settle("after the refused click")
                s.res["hidden"] = {"at_logical": [lx, ly], "placed": s.byte("_xt_nitems") - n0, "reasons_seen": seen}
                s.say("wreath behind the canopy: %s" % s.res["hidden"])
                s.shot("hidden-refused")
                s.key("Escape")
                return
    s.res["hidden"] = {"never": True, "reasons_seen": seen}
    s.say("no point gave XT_R_HIDDEN: %s" % seen)
    s.key("Escape")


def candle_check(s):
    """the candles' flame on this display: frames 0.15 s apart, the pixels that change"""
    ok = place_by_mouse(s, TAB_ROOM, 29, 300, 300, "candles on the floor")
    s.res["candle_placed"] = ok
    s.settle("after the candles", 60)
    frames = []
    for i in range(10):
        w, h, data = s.m.fbuf()
        frames.append((w, h, bytes(data)))
        M.write_png_rgb(os.path.join(s.out, "candle-%02d.png" % i), w, h, data)
        s.g(0.15)
    w, h = frames[0][0], frames[0][1]
    changed = []
    for i in range(1, len(frames)):
        a, b = frames[i - 1][2], frames[i][2]
        px = [(k // 3) for k in range(0, len(a), 3) if a[k:k + 3] != b[k:k + 3]]
        changed.append(len(px))
        if px:
            xs = [p % w for p in px]; ys = [p // w for p in px]
            s.res.setdefault("candle_bbox", []).append([min(xs), min(ys), max(xs), max(ys)])
    s.res["candle_changed_px"] = changed
    s.say("candle frames: pixels changed per step %s, boxes %s" % (changed, s.res.get("candle_bbox", [])[:4]))


def toggle(s, action, what):
    wd = s.find(action)
    if wd is None and s.find(A["TAB"], TAB_MORE) is not None:
        s.click(A["TAB"], TAB_MORE)
        s.settle("the More tab")
        wd = s.find(action)
    if wd is None and s.find(A["TAB"], TAB_ROOM) is not None:     # FULL / MID: effects on the Room tab
        s.click(A["TAB"], TAB_ROOM)
        s.settle("the Room tab")
        wd = s.find(action)
    if wd is None:
        s.say("%s: no control on this layout" % what)
        return "absent"
    if wd["f"] & F_DIS:
        s.say("%s: control DISABLED (greyed)" % what)
        return "disabled"
    fx0 = s.byte("_xt_fx")
    s.click(action, settle=1.5)
    s.g(2.0)                    # an effect never lets the queue drain
    fx1 = s.byte("_xt_fx")
    s.say("%s: xt_fx %02X -> %02X" % (what, fx0, fx1))
    return "%02X->%02X" % (fx0, fx1)


def shiftprobe(s):
    """qa2-02 / qa1-09, DECISIONS batch 5: Shift held >= 2 ticks, then the
    arrow make code; (a) NumLock off, (b) NumLock on. BIOS flags at 0040:0017
    are read while Shift is down so the key path is stated, not assumed."""
    idx = palette_index(s, TAB_TREE, DEC_BAUBLE)
    focus_cell(s, idx)
    s.key("Enter")
    s.until(lambda: s.word("_xu_tool") == DEC_BAUBLE, "bauble picked")
    s.g(0.5)
    rows = []

    def cur():
        return (s.word("_xu_kx"), s.word("_xu_ky"))

    def flags():
        return s.m.read(0x417, 1)[0]

    def one(label, keyname, shift):
        k0 = cur()
        if shift:
            s.m.key("ShiftLeft", up=False)
            s.g(0.25)                         # >= 2 guest ticks (55 ms each)
        f = flags()
        s.m.key(keyname)
        s.g(0.25)
        if shift:
            s.m.key("ShiftLeft", down=False)
        s.g(0.4)
        k1 = cur()
        r = {"probe": label, "key": keyname, "shift": shift, "bios_flags": "%02X" % f,
             "numlock": bool(f & 0x20), "shift_down": bool(f & 0x03),
             "from": k0, "to": k1, "dy": k1[1] - k0[1]}
        rows.append(r)
        s.say("shiftprobe %s" % r)

    for nl in (False, True):
        tag = "b NumLock on" if nl else "a NumLock off"
        if nl:
            s.m.key("NumLock")
            s.g(0.4)
        one(tag + ": Up", "ArrowUp", False)
        one(tag + ": Shift+Up", "ArrowUp", True)
        one(tag + ": Down", "ArrowDown", False)
        one(tag + ": Shift+Down", "ArrowDown", True)
        if nl:
            s.m.key("NumLock")
            s.g(0.4)
    s.res["shiftprobe"] = rows
    s.key("Escape")
    s.g(1)


def shiftgap(s):
    """the remembered Shift (qa2-16's fix samples Shift once per timer tick while
    no arrow is down): Shift down, a gap, then Up; the step seen, per gap (ms).
    Three tries per gap - the tick phase differs each time."""
    idx = palette_index(s, TAB_TREE, DEC_BAUBLE)
    focus_cell(s, idx)
    s.key("Enter")
    s.until(lambda: s.word("_xu_tool") == DEC_BAUBLE, "bauble picked")
    s.g(0.5)
    rows = []
    for gap in (0, 20, 40, 60, 80, 120, 250):
        got = []
        for _ in range(3):
            y0 = s.word("_xu_ky")
            s.m.key("ShiftLeft", up=False)
            if gap:
                s.g(gap / 1000.0)
            s.m.key("ArrowUp")
            s.g(0.25)
            s.m.key("ShiftLeft", down=False)
            s.g(0.4)
            got.append(y0 - s.word("_xu_ky"))
            s.m.key("ArrowDown")                # back down 1 px so the cursor stays on the room
            s.g(0.3)
        rows.append([gap, got])
        s.say("shift gap %d ms: steps %s" % (gap, got))
    s.res["shiftgap"] = rows
    s.key("Escape")


def resolve_dialogs(s, tag, secs=180):
    """after a change: decline the selector-pictures prompt (keeps the content disk in),
    answer a pack prompt with its disk, Remap / Keep what fits on a question"""
    t = 0
    while t < secs:
        d = s.word("_xu_dlg")
        if d == D_DISK:
            if s.word("_xu_dcode") == 99 and s.word("_xu_npwhat") == -2:
                s.res.setdefault("pictures_declined", []).append(tag)
                s.click(A["ANS"], 1, settle=1.0)
            else:
                s.answer_disk()
        elif d == D_ASK:
            s.click(A["ANS"], 0, settle=1.0)
        elif s.word("_xt_loading") == 0 and s.word("_xu_pend") == 0 and s.word("_xu_scr") == S_EDIT:
            return
        s.g(0.5)
        t += 0.5
    raise SystemExit("qa2: %s never settled (dlg %d)" % (tag, s.word("_xu_dlg")))


def change_to(s, kind, i):
    item, scr = ("Change Space...", S_SPACE) if kind == "room" else ("Change Tree...", S_TREE)
    if s.byte("_xt_room" if kind == "room" else "_xt_tree") == i:
        return
    s.ui.menu_pick("Decorate", item)
    s.until(lambda: s.word("_xu_scr") == scr or s.word("_xu_dlg") == D_DISK, "the %s selector" % kind)
    s.until(lambda: s.word("_xu_scr") == scr and s.word("_xu_dlg") != D_DISK, "the %s selector" % kind)
    s.settle("the selector", 120)
    pick_card(s, i)
    s.g(1)
    resolve_dialogs(s, "%s %d" % (kind, i))
    s.until(lambda: s.byte("_xt_room" if kind == "room" else "_xt_tree") == i, "%s %d" % (kind, i), 180)
    s.settle("%s %d" % (kind, i), 180)


def mono(s, rooms, trees):
    """qa2-05 / qa2-09 on the glass: a bauble on Classic Fir, then each busy room
    through the weak trees (Remap carries the bauble along)"""
    s.decline_pics = True
    change_to(s, "room", rooms[0])
    change_to(s, "tree", 1)
    s.shot("mono-before-bauble")
    place_by_keys(s, TAB_TREE, DEC_BAUBLE, ["ArrowUp", "ArrowUp"], "bauble on Classic Fir")
    s.key("Escape")
    s.settle("after the bauble")
    for r in rooms:
        change_to(s, "room", r)
        for t in trees:
            change_to(s, "tree", t)
            s.shot("mono-R%02d-T%02d" % (r, t))
            s.res.setdefault("mono", []).append([r, t, s.byte("_xt_nitems")])


def orn6(s):
    """qa2-05 round B: the six small tree ornaments on the scene's tree (Classic
    Fir by --tree 1), spread over the canopy; one shot before, one after"""
    s.settle("the editor before the ornaments")
    s.shot("orn-before")
    spots = (["ArrowUp"] * 2, ["ArrowLeft"] * 3, ["ArrowRight"] * 3,
             ["ArrowDown"] * 2 + ["ArrowLeft"] * 2, ["ArrowDown"] * 2 + ["ArrowRight"] * 2, ["ArrowDown"] * 4)
    names = ("bauble", "cane", "cookie", "flake", "bow", "bell")
    got = []
    for d, pre, nm in zip(range(1, 7), spots, names):
        ok = place_by_keys(s, TAB_TREE, d, ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight"] * 3,
                           nm + " on the tree", pre)
        got.append([nm, ok])
        s.settle("after the " + nm)
    s.res["orn6"] = got
    s.shot("orn-after")
    items = []
    for i in range(int(s.byte("_xt_nitems"))):
        b = s.rd("_xt_item", 8, i * 8)
        items.append([b[0], b[2] | (b[3] << 8), b[4] | (b[5] << 8)])
    s.res["orn6_items"] = items
    s.say("ornaments: %s items %s" % (got, items))


def pics15(s):
    """qa2-15: with a content disk in B:, Change Space... still asks for the
    program disk for the pictures (the wanted prompt); Cancel, Esc"""
    s.res["pics15_inB"] = os.path.basename(s.inB)
    s.ui.menu_pick("Decorate", "Change Space...")
    asked = None
    for _ in range(60):
        s.g(0.25)
        if s.word("_xu_dlg") == D_DISK and s.word("_xu_dcode") == 99:
            asked = s.word("_xu_npwhat")
            break
        if s.word("_xu_scr") == S_SPACE and s.word("_xt_qn") == 0 and s.word("_xt_loading") == 0:
            break
    s.res["pics15_change_space_prompt"] = asked
    s.shot("pics15-change-space")
    s.say("Change Space with %s in B: program-disk prompt npwhat=%s" % (s.res["pics15_inB"], asked))
    if asked is not None:
        s.click(A["ANS"], 1, settle=1.0)        # Cancel: the cards bare
        s.settle("the bare selector")
        s.shot("pics15-after-cancel")
    s.key("Escape")
    s.until(lambda: s.word("_xu_scr") == S_EDIT, "the editor after Change Space")
    s.settle("the editor")


def handoff_step(s, mode="plain"):
    """qa2-17 / qa2-22 on the 360 KB set: the hand-off with a scene - XMASTREE's
    Decorate > Colour CGA Screen with a content disk in, XMASCGA's editor, F back
    with a content disk in. Every prompt and swap counted per direction.
    mode plain: answer every prompt. cc: Cancel the window's first art prompt on
    the way back, then Continue. cn: Cancel it, then New Scene (Kyiv, Classic Fir)."""
    import xmascga4
    import xmastreeqa_cga4 as C4
    csym = xmascga4.symbols()
    place_by_keys(s, TAB_TREE, DEC_BAUBLE, ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight"] * 3,
                  "bauble for the hand-off", ["ArrowUp"])
    place_by_keys(s, TAB_TREE, 6, ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight"] * 3,
                  "bell for the hand-off", ["ArrowDown", "ArrowDown"])
    s.settle("before the hand-off")
    h = s.res.setdefault("handoff", {"mode": mode})
    h["items_before"] = s.byte("_xt_nitems")
    h["items_before_list"] = items_of(s)
    h["inB_before"] = os.path.basename(s.inB)
    s.swaps = 0
    s.shot("ho-before")
    s.ui.menu_pick("Decorate", "Colour CGA Screen")
    out_prompts = []
    for i in range(240):
        s.g(0.5)
        if any("colour" in t for t in s.ui.titles()):
            break
        try:
            if s.word("_xu_dlg") == D_DISK:
                s.settle("the out prompt")
                s.shot("ho-out-prompt-%d" % len(out_prompts))
                out_prompts.append({"dcode": s.word("_xu_dcode"), "npwhat": s.word("_xu_npwhat"),
                                    "inB": os.path.basename(s.inB)})
                s.answer_disk(tries=1)
            elif s.word("_xu_dlg") == D_ASK:
                s.shot("ho-out-ask")
                out_prompts.append({"ask": True, "inB": os.path.basename(s.inB)})
                s.say("hand-off out: an ASK/NOTE dialog with %s in B:" % os.path.basename(s.inB))
                s.click(A["ANS"], 0, settle=1.0)
                s.swap_to(s.disks[s.dset["prog"]])
                s.ui.menu_pick("Decorate", "Colour CGA Screen")
        except M.MartyError:
            pass
    h["out_window_prompts"] = out_prompts
    sw_w = s.swaps
    cw = s.ui.wait_window("Tree Decorator: colour", limit=60)
    c = C4.C(s.ui, csym, s.out, s.dset, s.disks)
    c.win, c.inB, c.res = cw, s.inB, h
    c.until(lambda: c.word("_xc_vseg") == -0x4800, "XMASCGA's bracket", 120)
    for _ in range(240):
        c.g(0.5)
        if c.word("_xc_ask") == 7:
            c.disk_prompt("handoff-in")
        if c.word("_xc_screen") == C4.S_EDIT and c.word("_xc_ask") == 0:
            break
    c.drained("XMASCGA's editor", 120)
    h["cga_screen"] = c.word("_xc_screen")
    h["cga_items"] = c.word("_xt_nitems") & 0xFF
    h["cga_unsaved"] = c.word("_xt_rev") != c.word("_xt_saved_rev")
    h["swaps_out"] = sw_w + c.swaps
    h["inB_in_cga"] = os.path.basename(c.inB)
    c.shot("ho-in-cga")
    s.say("hand-off out: %s" % {k: v for k, v in h.items() if k not in ("prompts", "items_before_list")})
    # back: F with the content disk (360d) still in
    c.swaps = 0
    back = []
    c.key("KeyF")
    for _ in range(40):
        c.g(0.25)
        if not any("colour" in t for t in s.ui.titles()):
            break
        if c.word("_xc_ask") == 7:
            c.drained("the back prompt")
            pp = M.pkg_read(c.m, c.win, csym["_xc_ask_l1"], 2)
            l1 = M.pkg_read(c.m, c.win, pp[0] | (pp[1] << 8), 64).split(b"\0")[0].decode("latin-1")
            back.append(["ask", os.path.basename(c.inB), l1])
            c.shot("ho-back-cga-prompt")
            s.say("hand-off back: F with %s in B: asks %r" % (os.path.basename(c.inB), l1))
            c.swap_to(s.disks[s.dset["prog"]])
            c.key("Enter")                           # Retry with the REAL program disk in
            break
        p = M.pkg_read(c.m, c.win, csym["_xc_msg"], 2)
        p = p[0] | (p[1] << 8)
        m = M.pkg_read(c.m, c.win, p, 48).split(b"\0")[0].decode("latin-1") if p else ""
        if m:
            back.append(["status", os.path.basename(c.inB), m])
            c.shot("ho-back-cga-status")
            s.say("hand-off back: F with %s in B: status %r" % (os.path.basename(c.inB), m))
            break
    for _ in range(240):
        c.g(0.5)
        if not any("colour" in t for t in s.ui.titles()):
            break
    h["back_cga"] = back
    s.inB = c.inB
    s.swaps = c.swaps
    ww = s.ui.wait_window("Christmas Tree Decorator", limit=120)
    s.win = ww
    asked_back = []
    cancelled = False
    for _ in range(480):
        s.g(0.5)
        try:
            if s.word("_xu_dlg") == D_DISK:
                pk = s.word("_xp_err_pack")
                name = "PROGRAM" if s.word("_xu_dcode") == 99 else (PACKS[pk] if 0 <= pk < len(PACKS) else "?")
                s.say("back: %s prompt on screen %d (pend %d) with %s in B:" % (
                    name, s.word("_xu_scr"), s.word("_xu_pend"), os.path.basename(s.inB)))
                if mode in ("cc", "cn") and not cancelled and name != "PROGRAM":
                    s.settle("the art prompt")
                    s.shot("ho-back-art-prompt")
                    asked_back.append(name + " (Cancelled)")
                    s.click(A["ANS"], 1, settle=1.0)
                    s.settle("after Cancel", 120)
                    cancelled = True
                    cont = s.find(A["CONT"])
                    h["after_cancel"] = {"scr": s.word("_xu_scr"), "room": s.byte("_xt_room"),
                                         "held_seg": s.word("_xt_sw_seg") & 0xFFFF,
                                         "continue_live": bool(cont and not cont["f"] & F_DIS)}
                    s.shot("ho-back-after-cancel")
                    s.say("back: Cancel -> %s" % h["after_cancel"])
                    break
                asked_back += s.answer_disk(tries=1)
            if s.word("_xu_scr") == S_EDIT and s.byte("_xt_nitems") >= 1 and s.word("_xu_dlg") != D_DISK \
                    and s.word("_xt_loading") == 0 and s.word("_xt_qn") == 0:
                break
        except M.MartyError:
            pass
    h["back_window_prompts"] = asked_back
    if mode == "cc" and cancelled:
        s.click(A["CONT"])
        for _ in range(480):
            s.g(0.5)
            if s.word("_xu_dlg") == D_DISK:
                h.setdefault("continue_prompts", []).extend(s.answer_disk(tries=1))
            if s.word("_xu_scr") == S_EDIT and s.byte("_xt_nitems") >= 1 and s.word("_xu_dlg") != D_DISK \
                    and s.word("_xt_loading") == 0 and s.word("_xt_qn") == 0:
                break
    if mode == "cn" and cancelled:
        s.decline_pics = True
        s.click(A["NEW"])
        s.until(lambda: s.word("_xu_scr") == S_SPACE and s.word("_xu_dlg") != D_DISK, "the space selector")
        s.settle("spaces", 120)
        pick_card(s, 1)
        s.until(lambda: s.word("_xu_scr") in (S_TREE, S_EDIT) or s.word("_xu_dlg") == D_DISK, "the tree selector")
        s.answer_disk()
        s.until(lambda: s.word("_xu_scr") == S_TREE, "the tree selector")
        s.settle("trees", 120)
        pick_card(s, 1)
        s.until(lambda: s.word("_xu_scr") == S_EDIT or s.word("_xu_dlg") == D_DISK, "the editor", 180)
        h["new_prompts"] = s.answer_disk()
        s.until(lambda: s.word("_xu_scr") == S_EDIT and s.byte("_xt_tree") == 1, "the new editor", 180)
        s.settle("the new scene", 180)
        h["new_scene"] = {"room": s.byte("_xt_room"), "tree": s.byte("_xt_tree"), "items": s.byte("_xt_nitems"),
                          "held_seg": s.word("_xt_sw_seg") & 0xFFFF}
        s.shot("ho-new-scene")
        s.say("back: New Scene after Cancel -> %s" % h["new_scene"])
        s.ui.menu_pick("File", "Quit") if False else None
        return
    s.settle("the window again", 180)
    h["swaps_back"] = s.swaps
    h["window_scr"] = s.word("_xu_scr")
    h["window_items"] = s.byte("_xt_nitems")
    h["window_items_list"] = items_of(s)
    h["window_room_tree"] = [s.byte("_xt_room"), s.byte("_xt_tree")]
    h["window_unsaved"] = s.word("_xt_rev") != s.word("_xt_saved_rev")
    h["held_seg_after"] = s.word("_xt_sw_seg") & 0xFFFF
    h["items_intact"] = h["window_items_list"] == h["items_before_list"]
    s.shot("ho-back-in-window")
    s.say("hand-off back: %s" % {k: v for k, v in h.items() if k not in ("prompts",)})


def items_of(s):
    out = []
    for i in range(int(s.byte("_xt_nitems"))):
        b = s.rd("_xt_item", 8, i * 8)
        out.append([b[0], b[1], b[2] | (b[3] << 8), b[4] | (b[5] << 8)])
    return out


def fxgate(s, secs=12.0):
    """qa1-17 (DECISIONS final pass) on a FAST machine, run after "high" (Snow +
    Fire at High): sample every 0.1 guest s the effects phase and the package's
    own composed-row counters (xt_pf_rows all rows, xt_pf_rrows room rows). Per
    effects step: the rows composed, and how many of them were chrome (outside
    the room). A whole-window repaint composes the window's full height with
    chrome; a snow/fire step should compose room rows only. The control: one
    Settings open/close (a known whole-window repaint) measured the same way."""
    cont = s.state()["lr"][0]
    room = s.state()["lr"][1]

    def rd():
        return s.word("_xt_fx_phase"), s.word("_xt_pf_rows") & 0xFFFF, s.word("_xt_pf_rrows") & 0xFFFF
    s.ui.mo.to(s.ui._word("vid_w") - 8, s.ui._word("vid_h") - 8)   # the pointer off the room
    s.g(2)
    samples = [rd()]
    for _ in range(int(secs * 10)):
        s.g(0.1)
        samples.append(rd())
    steps, per = 0, []
    acc_rows = acc_room = 0
    for (p0, r0, rr0), (p1, r1, rr1) in zip(samples, samples[1:]):
        acc_rows += (r1 - r0) & 0xFFFF
        acc_room += (rr1 - rr0) & 0xFFFF
        if p1 != p0:
            steps += 1
            per.append([acc_rows, acc_rows - acc_room])
            acc_rows = acc_room = 0
    whole = sum(1 for a, ch in per if a >= cont[3] and ch > room[3] // 4)
    p0, r0, rr0 = rd()
    s.ui.menu_pick("File", "Settings...")
    s.until(lambda: s.word("_xu_dlg") == D_SET, "the Settings dialog (control)")
    s.settle("Settings (control)")
    s.click(A["OK"], 0, settle=1.0)
    s.until(lambda: s.word("_xu_dlg") == D_NONE, "Settings closed (control)")
    s.settle("after Settings (control)", 60)
    p1, r1, rr1 = rd()
    ctl = [(r1 - r0) & 0xFFFF, ((r1 - r0) - (rr1 - rr0)) & 0xFFFF]
    mx = max(per, key=lambda x: x[0]) if per else [0, 0]
    s.res["fxgate"] = {"window_rows": cont[3], "room_rows": room[3], "steps": steps,
                       "rows_per_step_max": mx[0], "chrome_rows_at_max": mx[1],
                       "rows_per_step_median": sorted(a for a, _ in per)[len(per) // 2] if per else 0,
                       "whole_window_steps": whole, "control_settings_rows": ctl[0],
                       "control_settings_chrome_rows": ctl[1], "per_step": per[:40]}
    s.say("fxgate: %s" % {k: v for k, v in s.res["fxgate"].items() if k != "per_step"})


def selcheck(s, kind, target, answer_pics):
    """the last head's selectors (qa1-20: the page row first, the pictures from
    the wake): open with the content disk in (the pictures prompt - answered with
    the program disk, or Cancelled), arrows within the page, a page turn each
    way, the pick. Every shot after the queue is empty."""
    item, scr = ("Change Space...", S_SPACE) if kind == "room" else ("Change Tree...", S_TREE)
    sel = "_xu_selroom" if kind == "room" else "_xu_seltree"
    r = s.res.setdefault("sel_" + kind, {"inB_at_open": os.path.basename(s.inB)})
    s.decline_pics = False
    s.ui.menu_pick("Decorate", item)
    s.until(lambda: s.word("_xu_scr") == scr or s.word("_xu_dlg") == D_DISK, "the %s selector" % kind)
    asked = None
    for _ in range(40):
        if s.word("_xu_dlg") == D_DISK:
            asked = [s.word("_xu_dcode"), s.word("_xu_npwhat")]
            break
        if s.word("_xu_scr") == scr and s.word("_xt_qn") == 0 and s.word("_xu_pend") == 0:
            break
        s.g(0.25)
    r["pictures_prompt"] = asked
    if asked:
        s.settle("the pictures prompt")
        s.shot("sel-%s-pictures-prompt" % kind)
        if answer_pics:
            r["pictures_answer"] = "program disk + Retry"
            s.answer_disk(tries=1)
        else:
            r["pictures_answer"] = "Cancel"
            s.click(A["ANS"], 1, settle=1.0)
    s.until(lambda: s.word("_xu_scr") == scr and s.word("_xu_dlg") == 0, "the %s selector up" % kind)
    s.settle("the selector", 120)
    s.shot("sel-%s-open" % kind)
    r["open"] = {"page": s.word("_xu_spage"), "sel": s.word(sel)}
    moves = []
    for k in ("ArrowRight", "ArrowRight", "ArrowDown", "ArrowLeft"):
        a = (s.word(sel), s.state()["fa"], s.state()["fn"])
        s.key(k)
        s.settle("after " + k)
        b = (s.word(sel), s.state()["fa"], s.state()["fn"])
        moves.append([k, a, b])
    s.shot("sel-%s-after-arrows" % kind)
    r["arrows"] = moves
    pages = []
    for k in ("PageDown", "PageUp"):
        p0 = s.word("_xu_spage")
        s.key(k)
        s.g(0.5)
        s.settle("after " + k, 120)
        pages.append([k, p0, s.word("_xu_spage"), s.word("_xu_dlg")])
        s.shot("sel-%s-%s" % (kind, k))
    r["pages"] = pages
    if not any(p1 != p0 for _, p0, p1, _d in pages):    # the keys did not turn: the buttons
        for btn in ("PNEXT", "PPREV"):
            p0 = s.word("_xu_spage")
            s.click(A[btn])
            s.g(0.5)
            s.settle("after " + btn, 120)
            pages.append([btn, p0, s.word("_xu_spage"), s.word("_xu_dlg")])
            s.shot("sel-%s-%s" % (kind, btn))
    pick_card(s, target)
    for _ in range(480):
        s.g(0.5)
        if s.word("_xu_dlg") == D_DISK:
            r.setdefault("pick_prompts", []).extend(s.answer_disk(tries=1))
        if s.word("_xu_dlg") == D_ASK:
            s.click(A["ANS"], 0, settle=1.0)          # Remap / Keep what fits: the first answer
        if s.word("_xu_scr") == S_EDIT and s.byte("_xt_room" if kind == "room" else "_xt_tree") == target \
                and s.word("_xu_dlg") == 0 and s.word("_xt_loading") == 0 and s.word("_xt_qn") == 0:
            break
    s.settle("the picked %s" % kind, 180)
    r["picked"] = s.byte("_xt_room" if kind == "room" else "_xt_tree")
    r["items"] = s.byte("_xt_nitems")
    s.shot("sel-%s-picked" % kind)
    s.say("selector %s: %s" % (kind, r))


def pagecheck(s, kinds):
    """qa2-23: with the current room / tree at #N, the selector opens on N's page
    with N framed and focused; an arrow and a page turn from there. kinds is
    [("room", [5, 9, 16]), ("tree", [...])]. The scene is moved to N through
    the selector itself (change_to), pictures declined."""
    s.decline_pics = True
    cpp = 8 if s.state()["lay"] == "FULL" else 4
    out = s.res.setdefault("pagecheck", {"layout": s.state()["lay"], "cpp": cpp, "rows": []})
    for kind, ns in kinds:
        item, scr = ("Change Space...", S_SPACE) if kind == "room" else ("Change Tree...", S_TREE)
        sel = "_xu_selroom" if kind == "room" else "_xu_seltree"
        for n in ns:
            change_to(s, kind, n)
            s.ui.menu_pick("Decorate", item)
            s.until(lambda: s.word("_xu_scr") == scr and s.word("_xu_dlg") != D_DISK, "the %s selector" % kind)
            s.settle("the selector at %s %d" % (kind, n), 120)
            st = s.state()
            framed = [w["n"] for w in s.widgets() if w["a"] == A["CARD"] and w["f"] & F_ON]
            row = {"kind": kind, "n": n, "page": s.word("_xu_spage"), "want_page": (n - 1) // cpp,
                   "focus": [st["fa"], st["fn"]], "want_focus": (n - 1) % cpp, "framed_card": framed,
                   "sel": s.word(sel)}
            s.shot("pc-%s-%02d-open" % (kind, n))
            s.key("ArrowRight" if n < 16 else "ArrowLeft")
            s.settle("after the arrow")
            row["after_arrow"] = {"sel": s.word(sel), "page": s.word("_xu_spage"), "focus": s.state()["fn"]}
            p0 = s.word("_xu_spage")
            s.key("PageUp" if p0 > 0 else "PageDown")
            s.g(0.5)
            s.settle("after the page turn", 120)
            row["after_page"] = {"sel": s.word(sel), "page": s.word("_xu_spage"), "from": p0}
            s.shot("pc-%s-%02d-turned" % (kind, n))
            row["ok"] = (row["page"] == row["want_page"] and row["focus"] == ["CARD", row["want_focus"]]
                         and framed == [row["want_focus"]] and row["sel"] == n)
            out["rows"].append(row)
            s.say("pagecheck %s" % row)
            s.click(A["BACK"])
            s.until(lambda: s.word("_xu_scr") == S_EDIT, "the editor again")
            s.settle("the editor", 120)


def focusenter(s):
    """after Cancel on the selector's pictures prompt: where is the keyboard
    focus, and what does Enter do? (Change Tree..., the current tree #6)"""
    r = s.res.setdefault("focusenter", {"inB": os.path.basename(s.inB), "tree": s.byte("_xt_tree")})
    s.ui.menu_pick("Decorate", "Change Tree...")
    s.until(lambda: s.word("_xu_scr") == S_TREE, "the tree selector")
    for _ in range(40):                         # the pictures prompt comes from the wake (qa1-20)
        if s.word("_xu_dlg") == D_DISK:
            break
        s.g(0.25)
    r["prompt"] = s.word("_xu_dlg") == D_DISK
    if r["prompt"]:
        s.settle("the prompt")
        s.key("Escape")                         # Cancel from the keyboard
        s.g(1)
        if s.word("_xu_dlg") == D_DISK:
            r["escape_closed_it"] = False
            s.click(A["ANS"], 1, settle=1.0)
        else:
            r["escape_closed_it"] = True
    s.until(lambda: s.word("_xu_scr") == S_TREE and s.word("_xu_dlg") == 0, "the tree selector")
    s.settle("the tree selector", 120)
    st = s.state()
    framed = [w["n"] for w in s.widgets() if w["a"] == A["CARD"] and w["f"] & F_ON]
    r["before_enter"] = {"focus": [st["fa"], st["fn"]], "framed": framed, "seltree": s.word("_xu_seltree"),
                         "page": s.word("_xu_spage")}
    s.shot("fe-before-enter")
    s.key("Enter")
    s.g(1)
    s.settle("after Enter", 120)
    st = s.state()
    r["after_enter"] = {"scr": s.word("_xu_scr"), "focus": [st["fa"], st["fn"]], "seltree": s.word("_xu_seltree"),
                        "tree": s.byte("_xt_tree"), "dlg": s.word("_xu_dlg")}
    s.shot("fe-after-enter")
    s.say("focusenter %s" % r)
    if s.word("_xu_scr") == S_TREE:
        s.click(A["BACK"])
    for _ in range(240):
        s.g(0.5)
        if s.word("_xu_dlg") == D_DISK:
            s.answer_disk(tries=1)
        if s.word("_xu_scr") == S_EDIT and s.word("_xu_dlg") == 0 and s.word("_xt_loading") == 0:
            break


def tour(s, cfg):
    """every room, then every tree, at full size: Decorate > Change ..."""
    for kind, item, scr, n in (("room", "Change Space...", S_SPACE, 16), ("tree", "Change Tree...", S_TREE, 16)):
        for i in range(1, n + 1):
            if (kind == "room" and s.byte("_xt_room") == i) or (kind == "tree" and s.byte("_xt_tree") == i):
                s.shot("tour-%s-%02d" % (kind, i))
                continue
            s.ui.menu_pick("Decorate", item)
            s.until(lambda: s.word("_xu_scr") == scr, "the %s selector" % kind)
            s.settle("the selector", 120)
            if i in (1, 5, 9, 13) and kind == "room":
                pass
            pick_card(s, i)
            s.g(1)
            if s.word("_xu_dlg") == D_ASK:
                s.click(A["ANS"], 0, settle=1)
            s.until(lambda: s.word("_xu_scr") == S_EDIT and
                    s.byte("_xt_room" if kind == "room" else "_xt_tree") == i, "%s %d" % (kind, i), 180)
            s.settle("%s %d" % (kind, i), 180)
            s.shot("tour-%s-%02d" % (kind, i))


def session(args, cfg, out):
    syms = symbols()
    want = ["_xt_qn", "_xt_loading", "_xu_scr", "_xt_rowinv", "_xp_err_pack"]
    miss = [n for n in want if n not in syms]
    if miss:
        raise SystemExit("qa2: symbols missing from the map: %s" % miss)
    dset = cfg["set"]
    disks = {}
    for img in sorted(set(dset.values())):
        dst = os.path.join(out, img)
        shutil.copyfile(os.path.join(ROOT, "build", img), dst)
        disks[img] = dst
    image = os.path.join(ROOT, "build", cfg["image"])
    if cfg.get("knob"):
        import os88build
        t = os88build.tree(cfg["knob"], targets=("os8088.img",)).apply()
        image = t.img("os8088.img")
    with os88ui.boot(image, apps=disks[dset["prog"]], machine=cfg["machine"], quick=True) as ui:
        s = Sess(ui, syms, out, dset, disks)
        s.res["display"] = display(ui)
        s.say("display %s" % s.res["display"])
        ui.open_drive("B")
        h0 = heap(ui)
        if cfg.get("mega"):
            try:
                s.res["protected_mode"] = bool(ui.m.protected())
            except Exception as e:
                s.res["protected_mode"] = "unknown: %s" % e
            s.say("kern_mega: protected mode %s" % s.res["protected_mode"])
        s.win = ui.open("XMASTREE.O88")
        s.until(lambda: s.word("_xu_ready") == 1, "the Welcome screen", 120)
        s.answer_disk()
        s.settle("Welcome", 120)
        s.res["welcome_state"] = s.state()
        s.say("welcome %s" % s.res["welcome_state"])
        s.shot("welcome")
        steps = args.steps.split(",")
        s.steps = steps
        if "help" in steps:
            s.click(A["HELP"], settle=1.0)
            s.settle("help")
            s.shot("help")
            s.key("Escape")
            s.settle("help closed")
        s.click(A["NEW"])
        s.until(lambda: s.word("_xu_scr") == S_SPACE, "the space selector")
        selector_pages(s, "spaces")
        pick_card(s, cfg["room"])
        s.until(lambda: s.word("_xu_scr") in (S_TREE, S_EDIT) or s.word("_xu_dlg") == D_DISK,
                "the tree selector")
        s.answer_disk()
        s.until(lambda: s.word("_xu_scr") == S_TREE, "the tree selector")
        selector_pages(s, "trees")
        pick_card(s, cfg["tree"])
        s.until(lambda: s.word("_xu_scr") == S_EDIT or s.word("_xu_dlg") == D_DISK, "the editor", 180)
        s.res["disk_prompts"] = s.answer_disk()
        s.until(lambda: s.word("_xu_scr") == S_EDIT and s.byte("_xt_tree") == cfg["tree"],
                "the editor with the tree", 180)
        s.settle("the editor", 180)
        s.res["editor_state"] = st = s.state()
        s.say("editor %s" % st)
        s.shot("editor-bare")
        if "shiftprobe" in steps:
            shiftprobe(s)
        if "shiftgap" in steps:
            shiftgap(s)
        if "hidden" in steps:
            hidden_check(s)
        if "candle" in steps:
            candle_check(s)
        for hm in ("handoff", "handoffcc", "handoffcn"):
            if hm in steps:
                handoff_step(s, {"handoff": "plain", "handoffcc": "cc", "handoffcn": "cn"}[hm])
        if "focusenter" in steps:
            focusenter(s)
        if "pagecheck" in steps:
            pagecheck(s, [("room", [int(x) for x in args.rooms.split(",")]),
                          ("tree", [int(x) for x in args.trees.split(",")])])
        if "selcheck" in steps:
            selcheck(s, "room", 16, True)
            selcheck(s, "tree", 9, False)
        if "orn6" in steps:
            orn6(s)
        if "pics15" in steps:
            pics15(s)
        if "mono" in steps:
            mono(s, [int(x) for x in args.rooms.split(",")], [int(x) for x in args.trees.split(",")])
        if "tour" in steps:
            tour(s, cfg)
        if "place" in steps:
            ok_t = place_by_keys(s, TAB_TREE, DEC_BAUBLE,
                                 ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowDown", "ArrowRight",
                                  "ArrowRight", "ArrowUp", "ArrowUp", "ArrowUp"], "bauble on the tree")
            ok_w = place_wall_mouse(s, DEC_WREATH, s.word("_xu_kx"), "wreath on the wall")
            ok_f = place_by_mouse(s, TAB_ROOM, DEC_GIFT, 300, 300, "gift on the floor")
            s.res["placed"] = {"tree": ok_t, "wall": ok_w, "floor": ok_f, "items": s.byte("_xt_nitems")}
            s.shot("editor-decorated")
        if "effects" in steps:
            s.res["quality"] = s.word("_xt_quality")
            s.res["quality_eff"] = s.word("_xt_qeff") if "_xt_qeff" in s.S else None
            s.say("effects quality tier %d" % s.res["quality"])
            s.res["snow_on"] = toggle(s, A["SNOW"], "snow on")
            s.g(3)
            if "_xt_snow_n" in s.S:
                s.res["snow_dots"] = s.word("_xt_snow_n")
                s.say("snow: %d dots live, tier %s" % (s.res["snow_dots"], s.res.get("quality_eff")))
            s.shot("snow-on")
            s.res["fire_on"] = toggle(s, A["FIRE"], "fire on")
            s.g(2)
            s.shot("fire-on")
            s.res["snow_off"] = toggle(s, A["SNOW"], "snow off")
            if s.res["fire_on"] not in ("absent", "disabled"):
                s.res["fire_off"] = toggle(s, A["FIRE"], "fire off")
            s.settle("effects off", 120)
            s.shot("effects-off")
        if "high" in steps:                      # Settings > Effect quality: High (A_OPT 5*8+3)
            s.ui.menu_pick("File", "Settings...")
            s.until(lambda: s.word("_xu_dlg") == D_SET, "the Settings dialog")
            s.until(lambda: s.find(A["OPT"], 5 * 8 + 3) is not None, "the Settings rows", 60)
            s.settle("Settings")
            s.shot("settings-before-high")
            s.click(A["OPT"], 5 * 8 + 3, settle=1.0)
            s.shot("settings-high")
            s.res["high_quality"] = s.word("_xt_quality")
            s.click(A["OK"], 0, settle=1.0)
            s.until(lambda: s.word("_xu_dlg") == D_NONE, "Settings closed")
            s.settle("after Settings", 60)
            s.res["high_snow"] = toggle(s, A["SNOW"], "snow on at High")
            s.g(4)
            s.res["high_snow_dots"] = s.word("_xt_snow_n")
            s.res["high_qeff"] = s.word("_xt_qeff") if "_xt_qeff" in s.S else None
            s.say("High: quality %d, effective %s, %d snow dots" % (
                s.res["high_quality"], s.res["high_qeff"], s.res["high_snow_dots"]))
            s.shot("high-snow")
            s.res["high_fire"] = toggle(s, A["FIRE"], "fire on at High")
            s.g(2)
            s.shot("high-fire-snow")
            s.g(0.5)
            s.shot("high-fire-snow-2")
        if "fxgate" in steps:                    # qa1-17 on a fast machine: rows composed per effects step
            fxgate(s)
        if "blitpath" in steps:                  # the band core's commit: bx_nop 0 = BLITP, 1 = BLIT4 fallback
            seen = {}
            if s.find(A["SNOW"]) is not None:
                s.click(A["SNOW"])
            for i in range(60):
                np_, nop = s.byte("bx_np"), s.byte("bx_nop")
                seen[(np_, nop)] = seen.get((np_, nop), 0) + 1
                s.g(0.1)
            s.res["blitpath"] = {"np=%d nop=%d" % k: v for k, v in seen.items()}
            s.say("blit path samples (bx_np, bx_nop): %s" % s.res["blitpath"])
            if s.find(A["SNOW"]) is not None:
                s.click(A["SNOW"])
            s.settle("after the blit sample", 120)
        if "fullscr" in steps:
            s.key("KeyF")
            s.g(2)
            s.settle("full screen", 180)
            s.res["full_state"] = s.state()
            s.say("full screen %s" % s.res["full_state"])
            s.shot("fullscreen")
            s.key("KeyF")
            s.g(2)
            s.settle("windowed again", 180)
        if "swapback" in steps:
            s.swap_to(disks[dset["prog"]])
        if "save" in steps:
            if s.find(A["SAVE"]) is None:
                s.click(A["TAB"], TAB_MORE)
                s.settle("the More tab")
            s.click(A["SAVE"], settle=1.0)
            s.until(lambda: s.word("_xu_dlg") == D_SAVE, "the save dialog")
            s.settle("the save dialog")
            s.shot("save-dialog")
            s.key("Enter")
            s.g(3)
            s.res["save_prompts"] = s.answer_disk()
            s.settle("after save", 120)
            s.res["after_save"] = {"dlg": s.word("_xu_dlg"), "slot": s.byte("_xt_cur_slot"),
                                   "rev": s.word("_xt_rev"), "saved_rev": s.word("_xt_saved_rev")}
            s.say("after save %s" % s.res["after_save"])
            s.shot("after-save")
            if s.word("_xu_dlg") != D_NONE:
                s.key("Escape")
                s.settle("dialog closed")
        if "quit" in steps:
            s.ctrl("KeyQ")
            s.g(2)
            if s.word("_xu_dlg") == D_ASK:
                s.shot("quit-ask")
                s.click(A["ANS"], 1, settle=1)     # Don't save
            ui.m.run()
            t = 0
            while t < 40 and any(w for w in ui.windows() if "Christmas" in str(getattr(w, "title", ""))):
                M.guest_sleep(ui.m, 0.5)
                t += 0.5
            waited = 0
            while True:
                M.guest_sleep(ui.m, 3)
                waited += 3
                h1 = heap(ui)
                left = ours(h0, h1)
                if not left or waited >= 30:
                    break
            s.res["claims_wait_s"] = waited
            s.res["claims_left_after_quit"] = left
            s.say("claims left after quit (%d guest s): %s" % (waited, left))
            w, h, data = ui.m.fbuf()
            M.write_png_rgb(os.path.join(out, "desktop-after-quit.png"), w, h, data)
        if "relaunch" in steps:                 # Welcome again: is Continue live, is a hand-off held?
            if s.inB != disks[dset["prog"]]:
                s.swap_to(disks[dset["prog"]])
                ui.open_drive("B")
                ui.menu_pick("Nav", "Refresh")
                M.guest_sleep(ui.m, 3)
            else:
                ui.open_drive("B")
            s.win = ui.open("XMASTREE.O88")
            s.until(lambda: s.word("_xu_ready") == 1, "the Welcome screen again", 120)
            s.decline_pics = True
            for _ in range(60):
                s.g(0.5)
                if s.word("_xu_dlg") == D_DISK:
                    s.res.setdefault("relaunch_prompts", []).extend(s.answer_disk(tries=1))
                if s.word("_xu_dlg") == 0 and s.word("_xt_qn") == 0 and s.word("_xt_loading") == 0:
                    break
            s.settle("Welcome again", 120)
            cont = s.find(A["CONT"])
            s.res["relaunch"] = {"continue_live": bool(cont and not cont["f"] & F_DIS),
                                 "held_seg": s.word("_xt_sw_seg") & 0xFFFF}
            s.shot("relaunch-welcome")
            s.say("relaunch: %s" % s.res["relaunch"])
            s.ctrl("KeyQ")
            s.g(4)
        if cfg["emu"] == "marty":
            ui.m.pause()
            ui.m.flush(1, s.inB)
            ui.m.run()
            import os88flush
            s.res["appdata"] = {}
            for img, path in disks.items():
                v = os88flush.Volume(open(path, "rb").read(), img)
                try:
                    names = v.names("SYSTEM/APPDATA")
                except Exception as e:
                    names = "unreadable: %s" % e
                s.res["appdata"][img] = names
                vr = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88disk.py"), "--verify", path],
                                    capture_output=True, text=True)
                verify = (vr.stdout + vr.stderr).strip().splitlines()[-1:] or ["ok"]
                same = open(path, "rb").read() == open(os.path.join(ROOT, "build", img), "rb").read()
                s.res.setdefault("disk_check", {})[img] = {"verify_rc": vr.returncode, "verify": verify[0],
                                                          "identical_to_build": same}
                s.say("%s SYSTEM/APPDATA: %s | verify rc %d %s | identical to build: %s" % (
                    img, names, vr.returncode, verify[0][:80], same))
        s.res["log"] = s.log
        return s.res


T0 = time.monotonic()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True, choices=sorted(ENVS))
    ap.add_argument("--out")
    ap.add_argument("--room", type=int)
    ap.add_argument("--tree", type=int)
    ap.add_argument("--rooms", default="16,1,13")
    ap.add_argument("--trees", default="1,7,8,9,16")
    ap.add_argument("--steps", default="place,effects,fullscr,save,quit")
    a = ap.parse_args()
    cfg = dict(ENVS[a.env])
    if a.room:
        cfg["room"] = a.room
    if a.tree:
        cfg["tree"] = a.tree
    os.environ["OS88_EMU"] = "" if cfg["emu"] == "marty" else cfg["emu"]
    if cfg.get("mega"):
        os.environ["OS88_MEGA"] = "1"
        os.environ["OS88_MEGA_EMU"] = "86box"
    out = os.path.abspath(a.out or os.path.join(ROOT, "build", "xmqa2", a.env))
    os.makedirs(out, exist_ok=True)
    os.chdir(ROOT)
    res = {"env": a.env, "cfg": {k: v for k, v in cfg.items() if k != "set"}}
    try:
        res.update(session(a, cfg, out))
        res["status"] = "COMPLETED"
    finally:
        with open(os.path.join(out, "result.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "log"}, indent=1, default=str))


if __name__ == "__main__":
    main()
