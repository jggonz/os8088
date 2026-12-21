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
  3. F2, F3, F4 (F1-F3 until REGULUS-SPEC 19.12.2), each by a key in the flight, each read back as the
     option record (RRO_GEN bumped, the byte flipped, RRO_DIRTY) and as its
     EFFECT: F2 the packet's RRSF_ILACE, F3 the packet's dust count (16 ->
     12), F4 (RRO_NOFACE) both wells the DARK PANEL - every pixel
     rrface.blank_pixels', black and a dotted bezel - on every page;
  4. PERSISTENCE: Esc out of the bracket, the window closed, the game
     opened again from the same disk: the record is what F2-F4 left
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

  6. THE CONTACT (13.5.1, RR_ABI 22), a separate boot on each adapter AND
     the VGA (mode 0Dh), the game BY KEYS (SETUP's SYSTEM row at REGULUS):
     at LASTPORT the TGT well's name is the STATION'S - "LASTPORT", out of
     the block (RRSX_LNAME, NAV's) - and the strip "REGULUS - LASTPORT", on
     every page; with the gunship in contact there the strip, once REDRAWN
     (no RRSIF_LOCAL), is the system alone, centred - it read KESKESKESK
     (vid_fstrip's centring copied a short text forwards over itself) - and
     at the star REGULUS the same; a gunship spawned
     200 m ahead (the spawn record, what NAV writes at an interception),
     pinned and its hull at 1, killed by the player's own fire (Space
     held): a debris field is born, and the STATION still wins (RRSIF_LOCAL,
     RANGE the station's). N, Tab to the star REGULUS, J: at the planet (no local
     object) a second kill - THE FIELD is the contact: RRSIF_FIELD, RANGE
     thing 0's, RNG's text that range, the name DEBRIS, every page; a turn
     moves the scanner's dot (the same place on every page), and astern
     from the field RNG counts UP with its range. The instruments are read
     as VID's own caches (each page's set, vid_ic / vid_ic2: the characters
     on the card and the dot's place), at a frame's end.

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
import rrsim as S                                           # noqa: E402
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
    `mov byte [name], imm` assembles its address as [LLHH] - and so does an
    indexed `[name + di]` (VID's vid_ast, RR_ABI 101: only indexed)."""
    for ln in open(os88build.at(path), errors="replace"):
        mm = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{2})([0-9A-F]{2})\]"
                      r"[0-9A-F]*\s+.*\[%s(?:\]| \+ [a-z]{2}\])" % re.escape(name), ln)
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
    """SETUP by key, then RRMB_MODE FLIGHT stepped frame by frame: -> HUD
    passes in FLIGHT until vid_fill is 0."""
    key(p, "ArrowDown")                 # QUICK SKIRMISH (19.7.1: the front screen's second choice)
    key(p, "Enter", K["RRMO_SETUP"])
    fend = frame_end()
    vf = lst_var(vidlst, "vid_fill")
    # a SKIRMISH by the mailbox, not waited for (the passes are counted from
    # the first FLIGHT frame): SETUP's Enter flies the SYSTEM row since
    # REGULUS-SPEC 18.26.5, and the fight areas are not its values any more
    # - SETUP's own skirmish poked first: a CORSAIR against a gunship (its
    # defaults), a seed, RRSNF_SET | RRSNF_NEW, the default area
    b = p.block()
    mb = (b["spine"] << 4) + K["RR_DBG_OFF"]
    m.write((b["segs"]["STATE"] << 4) + K["RRST_SCEN"],
            struct.pack("<BBHBB", S.player_class("CORSAIR"), S.SHIP_NAMES.index("gunship"),
                        0x2A17, K["RRSNF_SET"] | K["RRSNF_NEW"], S.FA_DEFAULT))
    m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", K["RRMO_FLIGHT"], 0))
    m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_MODE"]]))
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


def lst_call(path, target):
    """The offset of the `call <target>` in a listing (E8 rel16): `call` is
    a macro (os88api.inc), so the bytes are on a line after the source's."""
    L = open(os88build.at(path), errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"\bcall %s\s*(;|$)" % re.escape(target), ln):
            for l2 in L[i:i + 40]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) E8", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(target)


OWN_BOUND = {"cga": 1, "herc": 2}       # frames: every page's SHD / HUL true


def own_fight(m, p, tag, adapter, vidlst, npg, frames=300, least=4):
    """THE OWN WELL (13.3, 2026-12-18): the host steps the fight on (the
    gunship firing at the player sitting still) and after every frame each
    page's cache of OWN's SHD and HUL (RPC_D of RP_OWN and RP_OWN + 2) is
    held to the length the block's shield and hull make - every page true
    within OWN_BOUND frames of a change - until `least` changes (at most
    `frames` frames: the gunship's fire comes in bursts) Then the RED ARM in the same boot:
    VID's `call vid_own` NOPed in its segment, and the same bound must FAIL
    (the round robin alone, a lap of the layout's instruments) - else the
    bound is checked by nothing. -> (changes, worst) of each leg."""
    _, inst, _ = RP.build(adapter)
    lens = [inst[RP.RP_OWN]["len"], inst[RP.RP_OWN + 2]["len"]]
    sets = [lst_imm(vidlst, "vid_ic")] + ([lst_imm(vidlst, "vid_ic2")] if npg > 1 else [])
    callat = lst_call(vidlst, "vid_own")
    r = p.command("host", 1)
    check(r[0] == 0, "%s: RRMB_HOST answered %04X" % (tag, r[0]))
    b = p.block()
    spine, scene, state = b["spine"], b["segs"]["SCENE"], b["segs"]["STATE"]
    vseg = b["slots"]["V"][0]
    mb = (spine << 4) + K["RR_DBG_OFF"]
    ph_at = (state << 4) + S.offs_of("phull")
    so = 0
    for nm, kind, *n in S.STAT:         # (the stat block's hull_max)
        if nm == "hull_max":
            break
        so += (S._size(kind) if isinstance(kind, list) else S.SIZES[kind]) * (n[0] if n else 1)
    hmax = struct.unpack("<H", bytes(m.read((state << 4) + S.offs_of("pstat") + so, 2)))[0]
    orig = bytes(m.read((vseg << 4) + callat, 3))
    check(orig[0] == 0xE8, "%s: VID's `call vid_own` at %04X reads %s" % (tag, callat, orig.hex()))

    def want(v, mx, ln):
        return 0 if mx <= 0 or v <= 0 else min(v, mx) * ln // mx

    def leg():
        runs = [[0] * npg for _ in range(2)]
        worst, changes, last = 0, 0, None
        for _ in range(frames):
            if changes >= least and max(max(r) for r in runs) == 0:
                break
            m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", 0, 2))
            m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
            m.run()
            M.until(m, lambda mm: mm.stopped(), "rr_mailbox", guest=30.0)
            sh, shm, hu, hum = struct.unpack("<hhhh", bytes(m.read((scene << 4) + K["RRSI"] + 12, 8)))
            w = (want(sh, shm, lens[0]), want(hu, hum, lens[1]))
            if last is not None:
                changes += sum(a != b_ for a, b_ in zip(w, last))
            last = w
            for pg in range(npg):
                c = bytes(m.read((vseg << 4) + sets[pg], (RP.RP_OWN + 3) * RP_CACHE))
                for j, k in enumerate((RP.RP_OWN, RP.RP_OWN + 2)):
                    d = struct.unpack_from("<H", c, k * RP_CACHE + RPC_D)[0]
                    runs[j][pg] = runs[j][pg] + 1 if d != w[j] else 0
                    worst = max(worst, runs[j][pg])
            hp = struct.unpack("<H", bytes(m.read(ph_at, 2)))[0]
            if hp < hmax // 4:          # (kept alive; the hull still moves)
                m.write(ph_at, struct.pack("<H", hmax))
        return changes, worst

    m.breakpoints([{"type": "execseg", "seg": spine,
                    "off": lst_label("build/regulus.lst", "rr_mailbox")}])
    try:
        M.until(m, lambda mm: mm.stopped(), "rr_mailbox", guest=30.0)
        ok = leg()
        m.write((vseg << 4) + callat, b"\x90\x90\x90")
        red = leg()
        m.write((vseg << 4) + callat, orig)
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()
    bound = OWN_BOUND[adapter]
    check(ok[0] >= least, "%s: the OWN well: %d frames of the gunship's fire moved SHD / HUL's "
          "length %d times - a fight that tests nothing" % (tag, frames, ok[0]))
    check(ok[1] <= bound, "%s: the OWN well: SHD / HUL true on every page within %d frames "
          "of a change - worst %d (vid_own, 13.3)" % (tag, bound, ok[1]))
    check(red[0] >= least and red[1] > bound, "%s: RED ARM: `call vid_own` NOPed, the bound of %d "
          "frames must fail - %d changes, worst %d frames behind" % (tag, bound, red[0], red[1]))
    p.wait(lambda d: not d["cmd"], "the last step answered", 20.0)
    p.command("host", 0)
    return ok, red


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
        # F2, F3, F4 (F1-F3 until REGULUS-SPEC 19.12.2: F1 is HELP)
        a, b_, o = fkey(p, "F2", K["RRO_ILACE"], "F2")
        fl = scene_byte(m, p, K["RRSC_FLAGS"])
        check(b_ == 1 - a and o[K["RRO_DIRTY"]] and
              bool(fl & K["RRSF_ILACE"]) == bool(b_),
              "%s: F2: RRO_ILACE %d -> %d (dirty %d), the packet's RRSF_ILACE %d"
              % (tag, a, b_, o[K["RRO_DIRTY"]], bool(fl & K["RRSF_ILACE"])))
        ilace = b_
        a, b_, o = fkey(p, "F3", K["RRO_DUST"], "F3")
        nd = scene_byte(m, p, K["RRSC_NDUST"])
        check(b_ == 1 - a and nd == (12 if b_ else 16),
              "%s: F3: RRO_DUST %d -> %d, the packet's dust %d" % (tag, a, b_, nd))
        dust = b_
        a, b_, o = fkey(p, "F4", K["RRO_NOFACE"], "F4")
        p.wait_ticks(10)
        dark = [lay.wells_dark(card, pg) for pg in range(npg)]
        check(a == 0 and b_ == 1 and all(n == 0 for n in dark),
              "%s: F4: RRO_NOFACE %d -> %d, the wells' pixels not the dark "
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
        a, b_, o = fkey(p, "F4", K["RRO_NOFACE"], "F4 again")
        p.wait_ticks(20)
        faces = [lay.wells_dark(card, pg) for pg in range(npg)]
        check(b_ == 0 and all(n > 20 for n in faces),
              "%s: F4 again: RRO_NOFACE %d, the faces back (%s pixels off the dark panel by page)"
              % (tag, b_, faces))
        hit_at, lit = lamp_fight(m, p, tag, lay, card)
        own, red = own_fight(m, p, tag, adapter, vidlst, npg)
        print("reguluscockpit: %s: readout complete in %d pass(es); F2/F3/F4 "
              "applied, kept by REGULUS.CFG and applied again; the HIT lamp "
              "lit at the first hit (frame %s), pages %s; the OWN well: %d "
              "changes, every page true within %d frame(s) (red arm: %d changes, "
              "%d behind)" % (tag, passes or -1, hit_at, lit, own[0], own[1],
                              red[0], red[1]), flush=True)
        out(ui, m, p)


# --- 6. THE CONTACT: the local object's name, the debris field (13.5.1) ------
CONTACT = (("cga", "os8088_5150_cga_gla", "cga", "build/rrvidc.lst", 1),
           ("herc", "os8088_5150_herc_gla", "herc", "build/rrvid.lst", 2),
           ("vga", "os8088_xt_vga", "p16", "build/rrvp.lst", 2))
RP_CACHE, RPC_D, RPC_TEXT = 32, 4, 10   # (rrvidhud.inc's cache: 13.3)


def lst_imm(path, name):
    """A bss address off `mov <reg16>, name` (B8+r [LLHH])."""
    for ln in open(os88build.at(path), errors="replace"):
        mm = re.match(r"\s*\d+ [0-9A-F]{8} B[89A-F]\[([0-9A-F]{2})([0-9A-F]{2})\]"
                      r"\s+.*mov \w+, %s\b" % re.escape(name), ln)
        if mm:
            return int(mm.group(2) + mm.group(1), 16)
    raise KeyError(name)


def km_text(r):
    """VID's TS_RANGE characters for a RANGE in hu (vid_ktext, vid_format)."""
    if r < 20000:
        v = r // 20
        return "%d.%02dKM" % (v // 100, v % 100)
    v = r // 200
    t = "%02d.%dKM" % (v // 10, v % 10)
    return (" " + t[1:]) if t[0] == "0" else t


class Cockpit(object):
    """VID's instrument caches, each page's set (vid_ic and, on a two-page
    mode, vid_ic2), and the block, read at a frame's end."""
    def __init__(self, m, p, adapter, vidlst, npg):
        _, inst, _ = RP.build(adapter)
        txt = (RP.IT_TEXT, RP.IT_STEXT)
        self.i_name = next(n for n, i in enumerate(inst)
                           if i["type"] in txt and i["src"] == RP.TS_NAME)
        self.i_rng = next(n for n, i in enumerate(inst)
                          if i["type"] in txt and i["src"] == RP.TS_RANGE)
        self.i_scan = next(n for n, i in enumerate(inst) if i["type"] == RP.IT_SCAN)
        self.i_sys = next(n for n, i in enumerate(inst)
                          if i["type"] in txt and i["src"] == RP.TS_SYS)
        self.i_msg = next(n for n, i in enumerate(inst)
                          if i["type"] in txt and i["src"] == RP.TS_MSG)
        self.sets = [lst_imm(vidlst, "vid_ic")] + (
            [lst_imm(vidlst, "vid_ic2")] if npg > 1 else [])
        self.m, self.p = m, p

    def read(self, frames=2):
        m, p = self.m, self.p
        m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": frame_end()}])
        try:
            for _ in range(frames):
                if m.stopped():
                    m.run()
                M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            d = p.block()
            vseg = d["slots"]["V"][0] << 4
            raw = bytes(m.read(d["segs"]["STATE"] << 4, S.STATE_SIZE))
            si = bytes(m.read((d["segs"]["SCENE"] << 4) + K["RRSI"], K["RRSI_SIZE"]))
            pages = []
            for base in self.sets:
                def c(n, off, ln):
                    return bytes(m.read(vseg + base + n * RP_CACHE + off, ln))
                pages.append(dict(
                    name=c(self.i_name, RPC_TEXT, 8).decode("latin-1"),
                    rng=c(self.i_rng, RPC_TEXT, 6).decode("latin-1"),
                    sys=c(self.i_sys, RPC_TEXT, RP.TEXTLEN[RP.TS_SYS]).decode("latin-1"),
                    msg=c(self.i_msg, RPC_TEXT, RP.TEXTLEN[RP.TS_MSG]).decode("latin-1"),
                    dot=struct.unpack("<HH", c(self.i_scan, RPC_D, 4))))
        finally:
            m.breakpoints([])
            m.run()
        st = S.unpack_into(S.Rec(S.STATE), S.STATE, raw)
        return (st, si[K["RRSI_FLAGS"]],
                struct.unpack_from("<H", si, K["RRSI_RANGE"])[0], pages)


def settle_read(ck, ok, tries=40):
    """Frame ends until ok(st, flags, range, pages) - the round robin gets
    to every instrument within N / 3 passes - -> the last reading."""
    for _ in range(tries):
        r = ck.read(3)
        if ok(*r):
            return r
    return r


def stop(m, p):
    """S held to a stop (the thrust latch stops it at 0, 12.9), so a range
    stands still and RNG's text can be compared with it."""
    stl = p.block()["segs"]["STATE"] << 4

    def speed(mm):
        return struct.unpack("<h", bytes(mm.read(stl + S.offs_of("pspeed"), 2)))[0]
    m.pause()
    v = speed(m)
    m.run()
    if v == 0:                      # (stopped already: a held key would go on)
        return
    k = "KeyS" if v > 0 else "KeyW"
    m.key(k, down=True, up=False)
    try:
        M.until(m, lambda mm: speed(mm) == 0, "a stop (from %d)" % v, guest=20.0)
    finally:
        m.key(k, down=False, up=True)
    p.wait_ticks(3)


def kill_ahead(m, p, tag, where, before=None):
    """A gunship 200 m dead ahead (the spawn record, NAV's way in at an
    interception), pinned - AI frozen, still, shield 0, hull 1 - and killed
    by the player's own fire (Space held) -> a debris field was born.
    before(): called with it pinned, before the fire (scan_fight)."""
    stl = p.block()["segs"]["STATE"] << 4
    o = K["RRST_NAV"] + S.nvb()["SPAWN"]
    M.heap_read(m, lambda mm: mm.write(
        stl + o, struct.pack(S.SPAWN_FMT, 1, 1, 0, 0, 0, 0, 400, S.PILOT_KRAG)),
        "the spawn record")
    M.until(m, lambda mm: mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
            "the spawn taken", guest=10.0)

    def pin(mm):
        fl = mm.read(stl + S.offs_of("flags"), 1)[0]
        mm.write(stl + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
        mm.write(stl + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
        mm.write(stl + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
        mm.write(stl + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
    M.heap_read(m, pin, "the enemy pinned")
    if before:
        before()
    m.key("Space", down=True, up=False)
    try:
        M.until(m, lambda mm: mm.read(stl + S.offs_of("thing"), 1)[0] == S.TK_FIELD
                and not mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                "the kill (%s): a field and the encounter over" % where, guest=30.0)
    except M.MartyError:
        pass
    finally:
        m.key("Space", down=False, up=True)
    th = m.read(stl + S.offs_of("thing"), 1)[0]
    return check(th == S.TK_FIELD, "%s: %s: the pinned gunship (hull 1) under the "
                 "player's fire and no debris field (thing 0 kind %d)" % (tag, where, th))


def pod_first(m, p, tag, ck, where):
    """A kill whose field rolled CARGO leaves a pod (19.10.1), and since
    RR_ABI 95 the pod is the contact before the station and the field
    (13.5.1): then the TGT well reads POD on every page - and the pod is
    taken away (a poke: it is thing 1, the last) so the field's and the
    station's checks below stand as they were."""
    stl = p.block()["segs"]["STATE"] << 4
    raw = bytes(m.read(stl + S.offs_of("thing"), S.TH_N * S._size(S.THING)))
    sz = S._size(S.THING)
    pods = [n for n in range(S.TH_N) if raw[n * sz] == S.TK_POD]
    if not pods:
        return
    st, fl, rng, pg = settle_read(ck, lambda st, fl, rng, pg: all(
        q["name"] == "POD     " for q in pg))
    check(fl & K["RRSIF_POD"] and all(q["name"] == "POD     " for q in pg),
          "%s: %s: the kill's pod is the contact: flags %02X (want POD), TGT %r" % (
              tag, where, fl, [q["name"] for q in pg]))
    n = pods[0]
    M.heap_read(m, lambda mm: mm.write(stl + S.offs_of("thing") + n * sz, bytes(sz)),
                "the pod taken away")
    p.wait_ticks(3)


def scan_fight(m, p, tag, adapter, npg, ck):
    """THE S RULE IN A FIGHT (REGULUS-SPEC 17.12; the owner: "first S if the
    smaller panel is autodrawn... second S if the first S brings up the
    smaller scan"), the gunship pinned in contact: the FIRST S opens the
    COMPACT scan - the lower console's RIGHT block alone (rrpanel.form_box),
    the enemy's hull, shield and weapons - and leaves SPD, NRG and PWR live;
    the SECOND S the FULL scan (mode PANEL) with the compact one standing; S
    closes it - SYSTEM, the compact scan the panel again, NO MODE SET (the
    geometry's generation as it was) and on every page, six frame ends, the
    right block as the compact scan drew it (the Hercules' PWR was replayed
    over it by the follower page, 2026-12-07); Esc puts it away.

    THE LOCK AND THE MISSILE WITH IT UP (17.12.2, 13.3.5; Q3, the owner
    2026-12-08: B3): with the compact scan open, the player's own lock lost
    (the alt's rounds 0) and taken again, and an enemy missile put in a free
    bolt slot 15 km out and then taken away - the scan STAYS (RRSI_CONS 1,
    SCAN_FIGHT, CONSOLE) through both, the message line reads MSL! MISSILE
    ON YOU on every page while the warning stands and what it read before
    once it is gone; and a HIT (an enemy bolt put 60 hu ahead) - the scan
    stays (the owner, 2026-12-08: no threat closes it). Red arms: the
    first rule (any threat closes it) fails at the lock, B3's (only a hit
    closes it) at the hit."""
    import regulusnavkeys as NK
    import rrtext as TX
    sl = p.block()["segs"]["SCENE"] << 4
    M.until(m, lambda mm: NK.nav_now(mm, p).flags & NK.N.NVF_CONTACT, "the contact",
            guest=10.0)
    p.wait_ticks(30)                    # (your own lock, if it comes, stands:
    card = Card(m, adapter) if adapter != "p16" else None      # not a NEW threat)
    bx, by, bw, bh = RP.form_box("herc" if adapter == "herc" else "lo")
    g0 = NK.geom_gen(m, p)
    key(p, "KeyX")
    M.until(m, lambda mm: NK.panel(mm, p)[0] == 1, "the compact scan", guest=10.0)
    p.wait_ticks(6)
    c = NK.panel(m, p)
    txt = bytes(m.read(sl + K["RRSP"] + K["RRSP_TEXT"], K["RRSP_MAXTEXT"]))
    keys = set()
    i = txt.index(b"\0") + 1
    while txt[i]:
        keys.add(txt[i])
        i = txt.index(b"\0", i) + 1
    check(c[:3] == (1, K["RRPS_SCAN_FIGHT"], K["RRPF_CONSOLE"])
          and {TX.FIELDS.index(f) + 1 for f in ("hull", "shield", "weapons")} <= keys,
          "%s: the first S in contact: (cons, situation, form) %r, the entry's keys %r - "
          "want the COMPACT scan (1, SCAN_FIGHT, CONSOLE) with HULL, SHIELD and WEAPONS"
          % (tag, c[:3], sorted(keys)))
    shot = os.environ.get("RFSHOTS")
    form = [card.pixels(pg, bx, by, bw, bh) for pg in range(npg)] if card else None
    threat_leg(m, p, tag, ck, shot)
    if card:                            # (WARN and LOCK lie under the form:
        ck.read(2)                      # neither may be drawn over it -
        bad = [pg for pg in range(npg)  # the round robin drew MSL! there)
               if card.pixels(pg, bx, by, bw, bh) != form[pg]]
        check(not bad, "%s: the compact scan's block differs after the lock and the "
              "missile on page(s) %r - an instrument under it drawn over it" % (tag, bad))
    key(p, "KeyX")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the full scan (PANEL)", 20.0)
    p.wait_ticks(10)
    c = NK.panel(m, p)
    check(c[0] == 1, "%s: the second S opened the full scan and took the compact one "
          "down (RRSI_CONS %d)" % (tag, c[0]))
    key(p, "KeyX")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the full scan", 20.0)
    bad = []
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": frame_end()}])
    try:
        for k in range(6):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            if card:
                for pg in range(npg):
                    if card.pixels(pg, bx, by, bw, bh) != form[pg]:
                        bad.append((k, pg))
    finally:
        m.breakpoints([])
        m.run()
    g1 = NK.geom_gen(m, p)
    c = NK.panel(m, p)
    if shot:
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(shot, "%s-scan-fight-back.png" % tag), wd, ht, data)
    check(g1 == g0, "%s: the full scan's return in a fight was a MODE SET (generation "
          "%d -> %d)" % (tag, g0, g1))
    check(c[:3] == (1, K["RRPS_SCAN_FIGHT"], K["RRPF_CONSOLE"]),
          "%s: after the full scan (cons, situation, form) %r: want the compact scan "
          "back (1, SCAN_FIGHT, CONSOLE)" % (tag, c[:3]))
    check(not bad, "%s: the right block differs from the compact scan as drawn at "
          "(frame end, page) %r - an instrument drawn over it" % (tag, bad))
    key(p, "Escape")
    M.until(m, lambda mm: NK.panel(mm, p)[0] == 0, "Esc: the compact scan away", guest=10.0)
    if shot:                            # (the right block back: TARGET, its
        p.wait_ticks(20)                # TIER and RANGE redrawn - 13.5.1)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(shot, "%s-cockpit-fight.png" % tag), wd, ht, data)
    print("reguluscockpit: %s: S in a fight - the compact scan (the right block), S: "
          "the full scan over it, S: back with no mode set, the block untouched on "
          "%d page(s), Esc: away" % (tag, npg), flush=True)


def threat_leg(m, p, tag, ck, shot):
    """scan_fight's LOCK and MISSILE with the compact scan up (B3)."""
    stl = p.block()["segs"]["STATE"] << 4
    sl = p.block()["segs"]["SCENE"] << 4
    pa = stl + S.offs_of("pammo") + 1

    def sx(off):
        return m.read(sl + K["RRSX"] + off, 1)[0]

    def up(what):
        c = NKpanel(m, p)
        return check(c[:3] == (1, K["RRPS_SCAN_FIGHT"], K["RRPF_CONSOLE"]),
                     "%s: %s with the compact scan up: (cons, situation, form) %r - "
                     "the scan must STAY (17.12.2: no threat - a lock, a missile, a hit - closes it "
                     "any more)" % (tag, what, c[:3]))
    rounds = m.read(pa, 1)[0]
    if not check(rounds and sx(K["RRSX_LOCK"]) == 2,
                 "%s: no lock to lose before the threat leg (alt rounds %d, RRSX_LOCK "
                 "%d)" % (tag, rounds, sx(K["RRSX_LOCK"]))):
        return
    # YOUR OWN LOCK: lost (no alt rounds: player_seek's plock 0), then taken
    # again with the scan up - the old rule's NEW threat (PLOCK 0 -> not 0)
    M.heap_read(m, lambda mm: mm.write(pa, bytes([0])), "the alt's rounds")
    M.until(m, lambda mm: mm.read(sl + K["RRSX"] + K["RRSX_PLOCK"], 1)[0] == 0,
            "the lock lost", guest=10.0)
    p.wait_ticks(4)
    M.heap_read(m, lambda mm: mm.write(pa, bytes([rounds])), "the alt's rounds back")
    M.until(m, lambda mm: mm.read(sl + K["RRSX"] + K["RRSX_LOCK"], 1)[0] == 2,
            "the lock taken again", guest=10.0)
    p.wait_ticks(4)
    if not up("your own lock taken"):
        return
    # THE MISSILE: an enemy missile in a free slot, 15 km out on the axis
    # behind you (no hit for hundreds of ticks), then its life 0
    st, _, _, pg = ck.read(2)
    msg0 = [q["msg"] for q in pg]
    slot = next((n for n in range(S.MAX_BOLTS) if not st.bolt[n].life), None)
    if not check(slot is not None, "%s: no free bolt slot for the missile" % tag):
        return
    bo = stl + S.offs_of("bolt") + slot * S._size(S.BOLT)
    rec = (bytes(6) + struct.pack("<i", -30000 * 256)[:3]        # pos (p24 x 3)
           + struct.pack("<3hBBBH", 0, 0, 0, 200, S.FK_ENEMY | S.FK_MSL, 1, 0))
    assert len(rec) == S._size(S.BOLT)
    M.heap_read(m, lambda mm: mm.write(bo, rec), "the missile")
    want = "MSL! MISSILE ON YOU".center(RP.TEXTLEN[RP.TS_MSG])
    st, fl, rng, pg = settle_read(ck, lambda st, fl, rng, pg: all(
        q["msg"] == want for q in pg), tries=12)
    if shot:
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(shot, "%s-scan-fight-missile.png" % tag), wd, ht, data)
    check(sx(K["RRSX_WARN"]) & K["RRSXW_MSL"] and all(q["msg"] == want for q in pg),
          "%s: an enemy missile with the scan up: RRSX_WARN %02X, the message line "
          "%r by page (want %r on every page, 13.3.5)" % (
              tag, sx(K["RRSX_WARN"]), [q["msg"] for q in pg], want))
    if not up("an enemy missile"):
        return
    M.heap_read(m, lambda mm: mm.write(bo + 15, bytes([0])), "the missile gone")
    st, fl, rng, pg = settle_read(ck, lambda st, fl, rng, pg: [q["msg"] for q in pg]
                                  == msg0, tries=12)
    check(not sx(K["RRSX_WARN"]) & K["RRSXW_MSL"] and [q["msg"] for q in pg] == msg0,
          "%s: the missile gone: RRSX_WARN %02X, the message line %r by page (want "
          "what it read before, %r)" % (tag, sx(K["RRSX_WARN"]),
                                         [q["msg"] for q in pg], msg0))
    if not up("the missile gone"):
        return
    # A HIT (the owner, 2026-12-08: a hit closes it no longer either): an
    # enemy bolt 60 hu ahead, coming at you - the cockpit's flash. (2026-12-19)
    # 4 points, not 1: an enemy's hit is scaled by its tier (rrsim tier_hit,
    # 26/64 at tier 0), so 1 point did 0 most of the time - the carry
    # deciding - and left only the flash to see, two frames long, which a
    # poll can step over (the row's 1-in-4 "the hit did not happen", the
    # bolt spent at z = 20 every time). 4 x 26 >> 6 is a point at every tier:
    # the shield (or the hull) moves and stays moved
    ps = stl + S.offs_of("pshield")
    ph = stl + S.offs_of("phull")
    sh0 = bytes(m.read(ps, 2)) + bytes(m.read(ph, 2))
    rec = (bytes(6) + struct.pack("<i", 60 * 256)[:3]
           + struct.pack("<3hBBBH", 0, 0, -20 * 256, 40, S.FK_ENEMY, 4, 0))
    M.heap_read(m, lambda mm: mm.write(bo, rec), "the enemy's bolt")
    M.until(m, lambda mm: mm.read(sl + K["RRSX"] + K["RRSX_PFLASH"], 1)[0]
            or bytes(mm.read(ps, 2)) + bytes(mm.read(ph, 2)) != sh0,
            "the hit", guest=10.0)
    p.wait_ticks(8)
    if up("a hit"):
        print("reguluscockpit: %s: the compact scan stood through your lock, an "
              "enemy missile and a hit; the message line read %r and then %r again"
              % (tag, want.strip(), msg0[0].strip()), flush=True)


def NKpanel(m, p):
    import regulusnavkeys as NK
    return NK.panel(m, p)


def contact_leg(tag, machine, adapter, vidlst, npg):
    import regulusnavkeys as NK
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        p = launch(ui, m)
        key(p, "ArrowDown")             # QUICK SKIRMISH (19.7.1: the front screen's second choice)
        key(p, "Enter", K["RRMO_SETUP"])
        key(p, "ArrowDown")
        key(p, "ArrowDown")
        # (SETUP's Enter is a skirmish, REGULUS-SPEC 18.26.5: the station
        # flight poked)
        NK.station_flight(m, p)
        p.wait_ticks(4)
        NK.calm(m, p)                   # (the leg to the star REGULUS wants open space)
        p.wait_ticks(16)
        stop(m, p)
        ck = Cockpit(m, p, adapter, vidlst, npg)
        stn = NK.SY["pois"][NK.START]["name"].ljust(8)
        st, fl, rng, pg = settle_read(ck, lambda st, fl, rng, pg: all(
            q["name"] == stn and " - " in q["sys"] for q in pg))
        check(st.lkind and fl & K["RRSIF_LOCAL"] and all(q["name"] == stn for q in pg),
              "%s: at LASTPORT the TGT well reads %r by page (want %r), flags %02X "
              "(want LOCAL), the local object kind %d" % (
                  tag, [q["name"] for q in pg], stn, fl, st.lkind))
        sysnm = pg[0]["sys"].split(" - ")[0].strip()
        check(all(q["sys"].strip() == "%s - %s" % (sysnm, stn.strip()) for q in pg),
              "%s: at LASTPORT the strip reads %r by page (want '%s - %s')" % (
                  tag, [q["sys"] for q in pg], sysnm, stn.strip()))
        n = RP.TEXTLEN[RP.TS_SYS]
        alone = (" " * ((n - len(sysnm)) // 2) + sysnm).ljust(n)   # (vid_fstrip's centring)

        def both():
            # THE STRIP WITH A STATION AND AN ENEMY (the scan agent's find:
            # the strip read KESKESKESK). With an enemy in contact there is
            # no RRSIF_LOCAL - RRSX_LNAME is the place's name under it alone
            # (13.1.1) - so the strip is the SYSTEM alone, centred: a short
            # text whose centred place lay after where vid_fstrip built it,
            # copied forwards over itself. WAITED FOR until the strip is no
            # longer the station's (the round robin redraws it within N / 3
            # passes a page): read at once, the cache still held "REGULUS -
            # LASTPORT" from before the spawn and the check could not fail
            want = alone
            _, fl, _, pg = settle_read(ck, lambda st, fl, rng, pg: not fl & K["RRSIF_LOCAL"]
                                       and all("- " not in q["sys"] for q in pg))
            check(not fl & K["RRSIF_LOCAL"] and all(q["sys"] == want for q in pg),
                  "%s: an enemy in contact at LASTPORT (flags %02X): the strip reads %r by "
                  "page (want the system alone, centred: %r)" % (
                      tag, fl, [q["sys"] for q in pg], want))
            scan_fight(m, p, tag, adapter, npg, ck)
        if kill_ahead(m, p, tag, "at LASTPORT", both):
            pod_first(m, p, tag, ck, "at LASTPORT")
            st, fl, rng, pg = settle_read(ck, lambda st, fl, rng, pg: all(
                q["name"] == stn and q["rng"] == km_text(rng) for q in pg))
            check(fl & K["RRSIF_LOCAL"] and not fl & K["RRSIF_FIELD"]
                  and rng == st.lrange and st.thing[0].tkind == S.TK_FIELD
                  and all(q["name"] == stn and q["rng"] == km_text(rng) for q in pg),
                  "%s: a field beside the station: flags %02X (want LOCAL, not FIELD), "
                  "RANGE %d (the station's %d), TGT %r, RNG %r by page - the station "
                  "must win (13.5.1's order)" % (tag, fl, rng, st.lrange,
                                                 [q["name"] for q in pg],
                                                 [q["rng"] for q in pg]))
        # to the star REGULUS: a planet, no local object
        nv = NK.hold(m, p, "KeyN", lambda v: v.flags & NK.N.NVF_OVERLAY, "N")
        for _ in range(len(NK.SY["pois"]) + 2):
            if nv.sel == NK.DEST:
                break
            b = nv.sel
            nv = NK.hold(m, p, "Tab", lambda v, b=b: v.sel != b, "Tab")
        M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0, "the drive", guest=30.0)
        NK.hold(m, p, "KeyJ", lambda v: v.mode in (NK.N.NM_SPOOL, NK.N.NM_JUMP), "J")
        box = {}

        def there(mm):
            box["nv"] = NK.nav_now(mm, p)
            box["f"] = mm.read((p.block()["segs"]["STATE"] << 4) + S.offs_of("flags"), 1)[0]
            return box["f"] & S.SF_ENEMY or (box["nv"].mode == NK.N.NM_AREA
                                             and box["nv"].here == NK.DEST)
        M.until(m, there, "the arrival at the star REGULUS", guest=150.0)
        if not check(not box["f"] & S.SF_ENEMY, "%s: the jump to the star REGULUS was "
                     "intercepted - the field's leg wants open space" % tag):
            return
        p.wait_ticks(10)
        stop(m, p)
        if not kill_ahead(m, p, tag, "at the star REGULUS"):
            return
        pod_first(m, p, tag, ck, "at the star REGULUS")

        def want(st, fl, rng, pg):
            return all(q["name"] == "DEBRIS  " and q["rng"] == km_text(rng) for q in pg)
        st, fl, rng1, pg = settle_read(ck, lambda *r: want(*r) and all(
            q["sys"] == alone for q in r[3]))
        t0 = st.thing[0]
        check(not st.lkind and fl & K["RRSIF_NOTGT"] and fl & K["RRSIF_FIELD"]
              and not fl & K["RRSIF_LOCAL"] and rng1 == t0.trange
              and want(st, fl, rng1, pg),
              "%s: THE FIELD the contact: flags %02X (want NOTGT|FIELD), RANGE %d "
              "(thing 0's %d), TGT %r, RNG %r by page (want 'DEBRIS', %r)" % (
                  tag, fl, rng1, t0.trange, [q["name"] for q in pg],
                  [q["rng"] for q in pg], km_text(rng1)))
        check(all(q["sys"] == alone for q in pg),
              "%s: at the star REGULUS (no local object) the strip reads %r by page (want the "
              "system alone, centred: %r)" % (tag, [q["sys"] for q in pg], alone))
        dot0 = pg[0]["dot"]
        m.key("ArrowRight", down=True, up=False)    # a turn: the dot moves
        p.wait_ticks(8)
        m.key("ArrowRight", down=False, up=True)
        st, fl, _, pg = settle_read(ck, lambda st, fl, rng, pg: all(
            q["dot"] == pg[0]["dot"] and q["dot"] != dot0 for q in pg))
        check(fl & K["RRSIF_FIELD"]
              and all(q["dot"] != dot0 and q["dot"] == pg[0]["dot"] for q in pg),
              "%s: a turn and the scanner's dot by page %r (was %r): it must "
              "move, to one place on every page" % (tag, [q["dot"] for q in pg], dot0))
        m.key("KeyS", down=True, up=False)      # astern, away from the field
        p.wait_ticks(40)
        m.key("KeyS", down=False, up=True)
        m.key("KeyW", down=True, up=False)      # ...and back to a stop
        p.wait_ticks(30)
        m.key("KeyW", down=False, up=True)
        st, fl, rng2, pg = settle_read(ck, lambda st, fl, rng, pg: st.pspeed == 0
                                       and want(st, fl, rng, pg))
        check(fl & K["RRSIF_FIELD"] and rng2 == st.thing[0].trange and rng2 > rng1
              and want(st, fl, rng2, pg),
              "%s: astern from the field RANGE %d -> %d (thing 0's %d, speed %d), "
              "RNG %r by page (want %r): RNG must count UP with the field's range"
              % (tag, rng1, rng2, st.thing[0].trange, st.pspeed,
                 [q["rng"] for q in pg], km_text(rng2)))
        print("reguluscockpit: %s: the contact - LASTPORT named in the TGT well and "
              "winning over a field; at the star REGULUS the field (DEBRIS, RNG %s -> %s), "
              "the dot moving, on %d page(s)" % (tag, km_text(rng1), km_text(rng2),
                                                 len(pg)), flush=True)

def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS] + ["contact-vga"]
    for a in ADAPTERS:
        if a[0] in only:
            try:
                one(*a)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (a[0], e))
    for a in CONTACT:
        if a[0] in only or "contact-" + a[0] in only:
            try:
                contact_leg(*a)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "contact %s: %s" % (a[0], e))
    if FAILS:
        print("reguluscockpit: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("reguluscockpit: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
