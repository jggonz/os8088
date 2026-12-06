#!/usr/bin/env python3
"""reguluscockpit - Regulus Run's COCKPIT and its OPTIONS on the emulated
5150, CGA and a lone Hercules (docs/REGULUS-SPEC.md 5.3, 5.4, 13.1-13.5,
15.7).

For each adapter, one boot:

  1. THE READOUT COMPLETE: the door, SETUP by keys, then Enter with a
     breakpoint at the frame loop's end - every frame from the first in
     FLIGHT until VID's `vid_fill` (the pages still owed their FIRST PASS,
     13.3 step 0) is 0, read out of VID's own bss at the address its
     listing gives. Within 1 HUD pass on the CGA and 2 on the Hercules (a
     page each) - the spec's "now 1, 2 and 2";
  2. THE PORTRAITS: with RRO_NOFACE 0 the OWN and TGT wells (rrface's
     places, 24x28 / 48x44) hold a face - pixels the dark panel has not;
  3. F1, F2, F3, each by a key in the flight, each read back as the
     option record (RRO_GEN bumped, the byte flipped, RRO_DIRTY) and as its
     EFFECT: F1 the packet's RRSF_ILACE, F2 the packet's dust count (16 ->
     12), F3 (RRO_NOFACE) both wells the DARK PANEL - every pixel
     rrface.blank_pixels', black and a dotted bezel - on every page;
  4. PERSISTENCE: Esc out of the bracket, the window closed, the game
     opened again from the same disk: the record is what F1-F3 left
     (RRO_DEFS 0 - read from REGULUS.CFG - not dirty), and the next flight
     applies it: the packet's flags and dust, the wells dark from its
     first frames;
  5. F3 again: the faces back. THE HIT LAMP: the host takes the
     simulation (RRMB_HOST) and steps it two ticks a frame (a breakpoint
     at rr_mailbox, after every FRAME) with the player sitting still in
     front of the gunship: before the first hit the lamp (the OWN side's
     IT_HBAR of RP_DV in rrpanel's layout) is dark on every page; at the
     first frame whose RRSX_PFLASH is set it is LIT - every pixel the
     layout's `lampon` pattern - on a page, and on every page within two
     frames.

Pixels are read out of CARD MEMORY (CGA B800h, two banks; Hercules B000h
and B800h, four banks a page) at rectangles taken from tools/rrpanel.py's
own layout - the subject here IS what the cockpit drew, so pixels are the
assertion, but never at a remembered coordinate.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import rrface as RF_                                        # noqa: E402
import rrpanel as RP                                        # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
# (tag, machine, rrpanel adapter, VID's listing, passes the readout may take)
ADAPTERS = (("cga", "os8088_5150_cga_gla", "cga", "build/rrvidc.lst", 1),
            ("herc", "os8088_5150_herc_gla", "herc", "build/rrvid.lst", 2))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("reguluscockpit: FAIL %s" % msg, flush=True)
    return cond


# --- the listings ------------------------------------------------------------
def lst_label(path, label):
    L = open(os88build.at(path), errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(label), ln):
            for l2 in L[i:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(label)


def lst_var(path, name):
    """A bss variable's offset off an instruction that names it:
    `mov byte [name], imm` assembles its address as [LLHH]."""
    for ln in open(os88build.at(path), errors="replace"):
        mm = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{2})([0-9A-F]{2})\]"
                      r"[0-9A-F]*\s+.*\[%s\]" % re.escape(name), ln)
        if mm:
            return int(mm.group(2) + mm.group(1), 16)
    raise KeyError(name)


def frame_end():
    L = open(os88build.at("build/regulus.lst")).read().split("\n")
    k = next(n for n, ln in enumerate(L)
             if "call rr_mailbox" in ln and "between frames" in ln)
    while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", L[k]):
        k -= 1
    return int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)


# --- card memory -------------------------------------------------------------
class Card(object):
    def __init__(self, m, adapter):
        self.m, self.ad = m, adapter
        self.pages = (0xB0000, 0xB8000) if adapter == "herc" else (0xB8000,)

    def pixels(self, page, x, y, w, h):
        """[[pixel]] of the rectangle, out of card memory."""
        out = []
        base = self.pages[page]
        held = self.m.stopped()         # (at a breakpoint: left stopped)
        if not held:
            self.m.pause()
        try:
            for r in range(y, y + h):
                if self.ad == "herc":
                    a = base + (r & 3) * 0x2000 + (r >> 2) * 90 + (x >> 3)
                    n = ((x + w - 1) >> 3) - (x >> 3) + 1
                    b = bytes(self.m.read(a, n))
                    out.append([(b[(c >> 3) - (x >> 3)] >> (7 - (c & 7))) & 1
                                for c in range(x, x + w)])
                else:
                    a = base + (r & 1) * 0x2000 + (r >> 1) * 80 + (x >> 2)
                    n = ((x + w - 1) >> 2) - (x >> 2) + 1
                    b = bytes(self.m.read(a, n))
                    out.append([(b[(c >> 2) - (x >> 2)] >> (6 - 2 * (c & 3))) & 3
                                for c in range(x, x + w)])
        finally:
            if not held:
                self.m.run()
        return out


def pat_pixel(adapter, pat, x, y):
    """The pixel a bar pattern (rrpanel PATS, card bytes by row & 3) puts at
    (x, y)."""
    b = RP.PATS[adapter][pat][y & 3]
    if adapter == "herc":
        return (b >> (7 - (x & 7))) & 1
    return (b >> (6 - 2 * (x & 3))) & 3


class Layout(object):
    def __init__(self, adapter):
        _, inst, _ = RP.build(adapter)
        lamp = [i for i in inst if i["src"] == RP.SRC["hit"]]
        if len(lamp) != 1:
            raise SystemExit("reguluscockpit: rrpanel's %s layout has %d HIT "
                             "lamps" % (adapter, len(lamp)))
        self.lamp = lamp[0]
        # the wells: rrface's places and size (rrpanel's PORTRAIT_AT), and
        # the DARK PANEL the portraits OFF put there (rrface.blank_pixels)
        A = RF_.ADP[adapter]
        fw, fh = RF_.SIZE[A["grid"]]
        self.wells = [(px, py, fw, fh) for px, py in A["at"]]
        blank = RF_.blank_pixels(adapter)
        self.well_px = lambda c, r: blank[r][c]
        self.ad = adapter

    def lamp_state(self, card, page):
        """'lit', 'dark' or 'mixed' for the lamp on that page."""
        L = self.lamp
        px = card.pixels(page, L["x"], L["y"], L["len"], L["h"])
        on = all(px[r][c] == pat_pixel(self.ad, "lampon", L["x"] + c, L["y"] + r)
                 for r in range(L["h"]) for c in range(L["len"]))
        off = all(px[r][c] == pat_pixel(self.ad, "lampoff", L["x"] + c, L["y"] + r)
                  for r in range(L["h"]) for c in range(L["len"]))
        return "lit" if on else "dark" if off else "mixed"

    def wells_dark(self, card, page):
        """-> pixels differing from the dark panel, both wells."""
        n = 0
        for x, y, w, h in self.wells:
            px = card.pixels(page, x, y, w, h)
            n += sum(1 for r in range(h) for c in range(w)
                     if px[r][c] != self.well_px(c, r))
        return n


# --- the game ----------------------------------------------------------------
def opts(p):
    return p.spine_read(K["RR_OPT_OFF"], K["RRO_SIZE"])


def scene_byte(m, p, off):
    def rd(mm):
        return mm.read((p.block()["segs"]["SCENE"] << 4) + off, 1)[0]
    return M.heap_read(m, rd, "SCENE")


def key(p, name, mode=None):
    M.key_taken(p.m, name, ui=False, tail=0.1, what="Regulus to take %s" % name)
    if mode is not None:
        p.wait(lambda d: d["mode"] == mode and d["bracket"], name, guest=20.0)


def launch(ui, m):
    w = ui.open("REGULUS.O88")
    p = rrprobe.Probe(m, w)
    ui.press("Enter", done=False)
    p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
    p.wait_ticks(9)
    return p


def to_flight(m, p, tag, vidlst, most):
    """SETUP by key, then Enter stepped frame by frame: -> HUD passes in
    FLIGHT until vid_fill is 0."""
    key(p, "Enter", K["RRMO_SETUP"])
    fend = frame_end()
    vf = lst_var(vidlst, "vid_fill")
    m.key("Enter")
    passes, f0, fills = None, None, []
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend}])
    try:
        for _ in range(400):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            d = p.block()
            if d["mode"] != K["RRMO_FLIGHT"]:
                continue
            fill = m.read((d["slots"]["V"][0] << 4) + vf, 1)[0]
            if f0 is None:
                f0 = d["frames"] - 1        # (this frame was the first pass)
            fills.append(fill)
            if fill == 0:
                passes = d["frames"] - f0
                break
    finally:
        m.breakpoints([])
        m.run()
    check(passes is not None and 1 <= passes <= most,
          "%s: the readout complete (vid_fill 0) after %s HUD passes in FLIGHT, "
          "the spec's at most %d (vid_fill by pass %s)" % (tag, passes, most, fills))
    p.wait(lambda d: d["slots"]["W1"][1] == K["RRM_FLT"], "FLT", 10.0)
    return passes


def fkey(p, name, off, what):
    o0 = opts(p)
    key(p, name)
    p.wait(lambda d: opts(p)[K["RRO_GEN"]] != o0[K["RRO_GEN"]], what, guest=10.0)
    f1 = p.block()["frames"]
    p.wait(lambda d: d["frames"] >= f1 + 3, "three frames on", guest=10.0)
    o1 = opts(p)
    return o0[off], o1[off], o1


def lamp_fight(m, p, tag, lay, card):
    """The host steps the fight; -> (frames before the first hit, the frame
    the lamp was first seen lit on every page)."""
    r = p.command("host", 1)
    check(r[0] == 0, "%s: RRMB_HOST answered %04X" % (tag, r[0]))
    b = p.block()
    spine, scene = b["spine"], b["segs"]["SCENE"]
    mb = (spine << 4) + K["RR_DBG_OFF"]
    npg = len(card.pages)
    before = [lay.lamp_state(card, pg) for pg in range(npg)]
    check(all(s == "dark" for s in before), "%s: the HIT lamp before any hit: "
          "%s - not dark" % (tag, before))
    m.breakpoints([{"type": "execseg", "seg": spine,
                    "off": lst_label("build/regulus.lst", "rr_mailbox")}])
    hit_at, lit = None, [False] * npg
    f = 0
    try:
        while f < 600:
            m.run()
            M.until(m, lambda mm: mm.stopped(), "rr_mailbox", guest=30.0)
            pflash = m.read((scene << 4) + K["RRSX"] + K["RRSX_PFLASH"], 1)[0]
            if hit_at is None and pflash:
                hit_at = f
            if hit_at is not None:
                for pg in range(npg):
                    if lay.lamp_state(card, pg) == "lit":
                        lit[pg] = True
                if all(lit) or f > hit_at + 2:
                    break
            m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", 0, 2))
            m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
            f += 1
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()
    check(hit_at is not None, "%s: %d frames of the gunship's fire and the "
          "player was never hit (RRSX_PFLASH stayed 0)" % (tag, f))
    check(hit_at is None or all(lit), "%s: the HIT lamp after the hit at frame "
          "%s: lit on pages %s within two frames" % (tag, hit_at, lit))
    p.wait(lambda d: not d["cmd"], "the last step answered", 20.0)
    p.command("host", 0)
    return hit_at, lit


def out(ui, m, p):
    key(p, "Escape", K["RRMO_SETUP"])
    key(p, "Escape", K["RRMO_TITLE"])
    M.key_taken(m, "Escape", ui=False, what="Regulus to take Escape")
    p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
    M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
            "the kernel to close the FSX bracket", guest=20.0)
    ui.still()
    ui.close(ui.window("Regulus Run"))
    ui.still()


def one(tag, machine, adapter, vidlst, most):
    lay = Layout(adapter)
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        card = Card(m, adapter)
        npg = len(card.pages)
        ui.open_drive("B")
        ui.still()
        p = launch(ui, m)
        o = opts(p)
        check(o[K["RRO_NOFACE"]] == 0, "%s: the portraits are on by default "
              "(RRO_NOFACE %d)" % (tag, o[K["RRO_NOFACE"]]))
        passes = to_flight(m, p, tag, vidlst, most)
        p.wait_ticks(20)
        faces = [lay.wells_dark(card, pg) for pg in range(npg)]
        most = sum(w * h for _, _, w, h in lay.wells) // 10
        print("reguluscockpit: %s: the portraits ON: %s pixels by page off "
              "the dark panel (a face is more than %d)" % (tag, faces, most),
              flush=True)
        check(all(n > most for n in faces), "%s: the portraits ON: the wells "
              "differ from the dark panel in %s pixels by page - no face drawn "
              "(a tenth of the wells, %d, is the floor: the cockpit with NO "
              "portrait drawn differs in 84 on the CGA, its bezel's art) - the "
              "CONTROL for F3's dark wells" % (tag, faces, most))
        # F1, F2, F3
        a, b_, o = fkey(p, "F1", K["RRO_ILACE"], "F1")
        fl = scene_byte(m, p, K["RRSC_FLAGS"])
        check(b_ == 1 - a and o[K["RRO_DIRTY"]] and
              bool(fl & K["RRSF_ILACE"]) == bool(b_),
              "%s: F1: RRO_ILACE %d -> %d (dirty %d), the packet's RRSF_ILACE %d"
              % (tag, a, b_, o[K["RRO_DIRTY"]], bool(fl & K["RRSF_ILACE"])))
        ilace = b_
        a, b_, o = fkey(p, "F2", K["RRO_DUST"], "F2")
        nd = scene_byte(m, p, K["RRSC_NDUST"])
        check(b_ == 1 - a and nd == (12 if b_ else 16),
              "%s: F2: RRO_DUST %d -> %d, the packet's dust %d" % (tag, a, b_, nd))
        dust = b_
        a, b_, o = fkey(p, "F3", K["RRO_NOFACE"], "F3")
        p.wait_ticks(10)
        dark = [lay.wells_dark(card, pg) for pg in range(npg)]
        check(a == 0 and b_ == 1 and all(n == 0 for n in dark),
              "%s: F3: RRO_NOFACE %d -> %d, the wells' pixels not the dark "
              "panel's by page: %s" % (tag, a, b_, dark))
        want = (ilace, dust, 1)
        # the record survives the window
        out(ui, m, p)
        p = launch(ui, m)
        o = opts(p)
        got = (o[K["RRO_ILACE"]], o[K["RRO_DUST"]], o[K["RRO_NOFACE"]])
        check(got == want and o[K["RRO_DEFS"]] == 0 and o[K["RRO_DIRTY"]] == 0,
              "%s: reopened: (interlace, dust, no faces) %r, want %r; RRO_DEFS "
              "%d, RRO_DIRTY %d (REGULUS.CFG read, nothing changed since)"
              % (tag, got, want, o[K["RRO_DEFS"]], o[K["RRO_DIRTY"]]))
        to_flight(m, p, tag, vidlst, most)
        p.wait_ticks(10)
        fl = scene_byte(m, p, K["RRSC_FLAGS"])
        nd = scene_byte(m, p, K["RRSC_NDUST"])
        dark = [lay.wells_dark(card, pg) for pg in range(npg)]
        check(bool(fl & K["RRSF_ILACE"]) == bool(ilace) and
              nd == (12 if dust else 16) and all(n == 0 for n in dark),
              "%s: the next flight applies the record: RRSF_ILACE %d (want %d), "
              "dust %d, the wells' stray pixels %s" % (
                  tag, bool(fl & K["RRSF_ILACE"]), ilace, nd, dark))
        a, b_, o = fkey(p, "F3", K["RRO_NOFACE"], "F3 again")
        p.wait_ticks(20)
        faces = [lay.wells_dark(card, pg) for pg in range(npg)]
        check(b_ == 0 and all(n > 20 for n in faces),
              "%s: F3 again: RRO_NOFACE %d, the faces back (%s pixels off the dark panel by page)"
              % (tag, b_, faces))
        hit_at, lit = lamp_fight(m, p, tag, lay, card)
        print("reguluscockpit: %s: readout complete in %d pass(es); F1/F2/F3 "
              "applied, kept by REGULUS.CFG and applied again; the HIT lamp "
              "lit at the first hit (frame %s), pages %s" % (
                  tag, passes or -1, hit_at, lit), flush=True)
        out(ui, m, p)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
    for a in ADAPTERS:
        if a[0] in only:
            try:
                one(*a)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (a[0], e))
    if FAILS:
        print("reguluscockpit: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("reguluscockpit: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
