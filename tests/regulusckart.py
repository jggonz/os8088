#!/usr/bin/env python3
"""regulusckart - Regulus Run's per-ship COCKPITS composed at run entry
(REGULUS-SPEC 13.2.1, 13.2), on the emulated 5150's CGA, a lone
Hercules and the XT's VGA (mode 0Dh). One boot an adapter:

  1. EVERY SHIP: the scenario's class (RRSN_PLAYER) set, the mode FLIGHT by
     the mailbox, so the spine's rr_ckpose has the run-entry composer
     (slot M4) draw and encode the ship on the card: the ART BUFFER (MODELS
     at RR_ARTB_OFF) holds the key (80h | format << 3 | class) and the
     stream BYTE FOR BYTE tools/rrpanel.py's own (build/rrgen/rrck-*.bin);
     and the card, outside the view and every instrument, label and
     portrait, is rrpanel's picture of that ship pixel for pixel (page 0;
     page 1 too on the Hercules). A screenshot of each goes to
     $RRCK_SHOTS when it is set.
  2. A MODE CHANGE AWAY AND BACK (TITLE, FLIGHT) with the same ship: no
     composer call (the key held), the same cockpit on the card.
  3. THE ARMOUR GAUGES: each well's ARM gauge holds RRSX_PARM / RRSX_EARM x
     its rows / ARMOUR_MAX rows of its fill (VID's caches: the display key).
  4. THE ROUTING: P held a frame - RRSX_ROUTE moves, and the field's cells
     on the card show the new word INVERSE within ONE frame of that (VID's
     urgent pass), every page within two.
  5. FPS: F7 on - the readout in its cells;
     off - the metal under it back, pixel for pixel what was there before;
     each within FPS_TICKS of the press, page 0 polled (the time printed).
  6. THE STRIP: credits 12,450 and 12,500,000 ("CR 12.5M"), the hold's
     cells, as VID's caches read them.
  7. THE FUEL INSTRUMENTS (REGULUS-SPEC 13.3.2, RR_ABI 50), every ship:
     FLT's FRAME writes FULL tanks of the class's planned capacity
     (RRSX_JFUEL = RRSX_JCAP = rrship.jtank_of: the jump tank in UNITS,
     REGULUS-SPEC 27.5/27.13, a pip a unit; RRSX_SFUEL 255, no LOW state),
     and the card inside the JMP pips' cells and the SUB bar is rrpanel's
     picture of them - that many filled pips, none past the capacity, a
     full bar.

  8. THE UTILITY LAMPS (REGULUS-SPEC 13.3.4, RR_ABI 79): MANTLE and
     PORTCULLIS poked into the block's `putil` (the jammer ON), then MANTLE
     cooling: at every frame's end VID's caches of the two lamps hold the
     cells RRSX_UTIL names (rrpanel.util_cells: the label, INVERSE when
     LIT) within two frames of each change (URGENT; four on two pages), the
     JAM lamp seen LIT.

`RRCK_BREAK=lamp` writes one letter of VID's lamp labels wrong (step 8's
red arm). `RRCK_BREAK=1` writes one byte of the art buffer wrong before step 1's
compare on the first ship (the red arm); `RRCK_BREAK=fuel` writes one unit
less into FLT's capacity table for every ship (step 7's: the cells and the
card both go red).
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
import rrpanel as RP                                        # noqa: E402
import rrprobe                                              # noqa: E402
import rrship                                               # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402
from reguluscockpit import lst_var, frame_end               # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
# (tag, machine, rrpanel adapter, VID's listing, format, card pages)
ADAPTERS = (("cga", "os8088_5150_cga_gla", "cga", "build/rrvidc.lst", 1, (0xB8000,)),
            ("herc", "os8088_5150_herc_gla", "herc", "build/rrvid.lst", 0, (0xB0000, 0xB8000)),
            ("vga", "os8088_xt_vga", "p16", "build/rrvp.lst", 2, (0, 4)))
FAILS = []
# (13.2.1) F7's readout up, and the metal back, on page 0 within this many
# ticks: VID's round robin goes round when the flag turns. It waited for the
# frame-rate window's next NEW value (73 ticks a window, two when the rate
# held) until 2026-12-08 - 30 to 150 ticks, and the row red one run in five
FPS_TICKS = 20
FPS_LATE = 25
SHOTS = os.environ.get("RRCK_SHOTS")


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusckart: FAIL %s" % msg, flush=True)
    return cond


def card_rows(m, adapter, page):
    """The card's rows as rrpanel's card_rows lays them (p16: plane 0..3)."""
    A = RP.ADAPTERS[adapter]
    if adapter == "p16":
        pl = m.planes(page * 8000, 8000)
        return [[pl[p][y * 40:y * 40 + 40] for y in range(200)] for p in range(4)]
    base = (0xB0000, 0xB8000)[page] if adapter == "herc" else 0xB8000
    bsh = 2 if adapter == "herc" else 1
    raw = bytes(m.read(base, 0x8000 if adapter == "herc" else 0x4000))
    return [raw[(y & ((1 << bsh) - 1)) * 0x2000 + (y >> bsh) * A["stride"]:][:A["stride"]]
            for y in range(A["h"])]


def covered(adapter, inst, labels):
    """[row] -> set of card bytes VID draws over (instruments, labels, the
    portraits, the view): left out of the art's compare."""
    A = RP.ADAPTERS[adapter]
    ppb = 8 if adapter in ("herc", "p16") else 4
    cov = [set() for _ in range(A["h"])]

    def box(x, y, w, h):
        for yy in range(max(0, y), min(A["h"], y + h)):
            cov[yy].update(range(x // ppb, (x + w - 1) // ppb + 1))
    vx, vy, vw, vh = A["view"]
    box(vx, vy, vw, vh)
    big = 8 if adapter == "herc" else 4
    for i in inst:
        t = i["type"]
        if t == RP.IT_HBAR:
            box(i["x"], i["y"], i["len"], i["h"])
        elif t == RP.IT_VBAR:
            box(i["x"], i["y"], i["w"] * (8 if adapter == "herc" else 4), i["len"])
        elif t in (RP.IT_TEXT, RP.IT_STEXT):
            n = RP.textlen(A["layout"], i["src"])
            if t == RP.IT_STEXT:
                box(i["x"], i["y"], 4 * n, 6)
            else:
                box(i["x"], i["y"], 8 * n, 8)
        elif t == RP.IT_SCAN:
            sbx, sby, sbw, sbh = RP.scan_box(adapter, i)
            box(sbx * ppb, sby, sbw * ppb, sbh)
    for x, y, _c, text in labels:
        box(x, y, 8 * len(text) + 8, 8)
    for px, py in RP.PORTRAIT_AT[A["layout"]]:
        box(px - big, py - 2, 48 + 2 * big if adapter == "herc" else 32, 52 if adapter == "herc" else 36)
    return cov


def lst_label(path, name):
    """A label's offset in a module's listing (`name:` on its line)."""
    for ln in open(os88build.at(path), errors="replace"):
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]+-?\s+(?:<\d+>\s+)?%s:" % re.escape(name), ln)
        if mm:
            return int(mm.group(1), 16)
    raise KeyError(name)


def fuel(m, p, tag, adapter, ship, inst, c, pages):
    """7. THE FUEL INSTRUMENTS: the cells FLT wrote, then the card."""
    k = RP.SHIPS.index(ship)
    cap = rrship.jtank_of(k)       # units (27.13: a pip a unit)
    if os.environ.get("RRCK_BREAK") == "fuel":
        flt = p.block()["slots"]["W1"][0]
        at = (flt << 4) + lst_label("build/rrflt.lst", "fl_jcap") + k
        m.write(at, bytes([cap - 1]))
        p.wait_ticks(20)
    sc = p.block()["segs"]["SCENE"]
    jf, jc, sf, ff = m.read((sc << 4) + K["RRSX"] + K["RRSX_JFUEL"], 4)
    check((jf, jc, sf, ff) == (cap, cap, 255, 0),
          "%s %s: RRSX's fuel cells %r (want FULL: %d units of %d, subspace 255, no LOW)"
          % (tag, ship, (jf, jc, sf, ff), cap, cap))
    want = [i for i in inst if (i["type"] in (RP.IT_TEXT, RP.IT_STEXT) and i["src"] == RP.TS_JUMP)
            or (i["type"] == RP.IT_HBAR and i["src"] == RP.SRC["subspace"])]
    assert len(want) == 2
    s = dict(RP.SAMPLE, jump=(cap, cap), subspace=(255, 255))
    if adapter == "p16":
        lr = RP.logical_rows(c)
        RP.instrument_values(adapter, want, s, lr, RP.font())
        host = RP.planes_of(lr)
    else:
        host = RP.card_rows(adapter, c)
        RP.instrument_values(adapter, want, s, host, RP.font())
    base = covered(adapter, [], [])         # (the view and the portraits: not these)
    cov = [c_ - b_ for c_, b_ in zip(covered(adapter, want, []), base)]
    m.pause()
    try:
        for pg in (pages if adapter == "p16" else range(len(pages))):
            gotc = card_rows(m, adapter, pg)
            if adapter == "p16":
                bad = sum(1 for p_ in range(4) for y in range(200) for x in cov[y]
                          if gotc[p_][y][x] != host[p_][y][x])
            else:
                bad = sum(1 for y in range(len(host)) for x in cov[y] if gotc[y][x] != host[y][x])
            check(bad == 0, "%s %s: page %d: %d card bytes of the JMP pips and the SUB bar differ "
                  "from rrpanel's picture of %d of %d units and a full tank" % (tag, ship, pg, bad,
                                                                             cap, cap))
    finally:
        m.run()
    print("regulusckart: %s %s: the fuel - %d pips of %d, the SUB bar full" % (tag, ship, cap, cap),
          flush=True)


def lamps(m, p, tag, adapter, vidlst):
    """8. THE UTILITY LAMPS: VID's cells against RRSX_UTIL, frame by frame."""
    c, inst, labels = RP.build(adapter, "corsair")
    idx = [next(k for k, i in enumerate(inst) if i["type"] in (RP.IT_TEXT, RP.IT_STEXT)
                and i["src"] == s_) for s_ in (RP.TS_UTIL0, RP.TS_UTIL1)]
    icb = lst_var(vidlst, "vid_icb")
    off = {n: o for o, n, k in S._walk(S.STATE)}
    b = p.block()
    st, sc, v = b["segs"]["STATE"], b["segs"]["SCENE"], b["slots"]["V"][0]
    if os.environ.get("RRCK_BREAK") == "lamp":
        m.write((v << 4) + lst_label(vidlst, "vid_s_ulamp"), b"X")
    fend = frame_end()
    steps = ((S.UK_MANTLE | S.UK_PORTCULLIS << 4, 0, S.UT_ON), (None, 100, None))
    lags, lit, prev = [], False, None
    m.breakpoints([{"type": "execseg", "seg": b["spine"], "off": fend}])
    try:
        for putil, t0, t1 in steps:
            lag = None
            for f in range(40):
                if m.stopped():
                    m.run()
                M.until(m, lambda mm: mm.stopped(), "the frame's end", guest=20.0)
                if f == 0:
                    if putil is not None:
                        m.write((st << 4) + off["putil"], bytes([putil]))
                        m.write((st << 4) + off["penergy"], struct.pack("<H", 300))
                    m.write((st << 4) + off["utim[0]"], bytes([t0]))
                    if t1 is not None:
                        m.write((st << 4) + off["utim[1]"], bytes([t1]))
                    continue
                u = m.read((sc << 4) + K["RRSX"] + K["RRSX_UTIL"], 1)[0]
                base = struct.unpack("<H", bytes(m.read((v << 4) + icb, 2)))[0]
                cells = [list(m.read((v << 4) + base + k * 32 + 10, 3)) for k in idx]
                want = [RP.util_cells(u & 15), RP.util_cells(u >> 4)]
                wantp = want if prev is None else [RP.util_cells(prev & 15), RP.util_cells(prev >> 4)]
                prev = u
                ok = cells == want or cells == wantp     # (two pages: one frame behind)
                if ok and lag is None and want[0] == RP.util_cells(
                        S.RRUL_MNT if putil is not None else 0):
                    lag = f
                if lag is not None and f > lag + 1:
                    check(ok, "%s: frame %d: the lamps' cells %r, RRSX_UTIL %02X wants %r"
                          % (tag, f, cells, u, want))
                    lit |= bool(u >> 4 & S.RRUL_LIT and cells[1][0] & 0x80)
            lags.append(lag)
    finally:
        m.breakpoints([])
        m.run()
    most = 2 if adapter == "cga" else 4     # (two lamps, one redraw a pass; two
    check(all(x is not None and x <= most for x in lags), "%s: the lamps on the card %s "   # pages:
          "frames after the block moved (%d at most)" % (tag, lags, most))   # a follower)
    check(lit, "%s: the JAM lamp was never seen LIT (inverse)" % tag)
    print("regulusckart: %s: the utility lamps in %s frames, JAM lit %s" % (tag, lags, lit),
          flush=True)


def one(tag, machine, adapter, vidlst, fmt, pages):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True, verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)
        b = p.block()
        st = b["segs"]["STATE"]
        first = True
        for ship in RP.SHIPS:
            m.pause()
            m.write((st << 4) + K["RRST_SCEN"],
                    struct.pack("<BBHBB", RP.SHIPS.index(ship), 1, 7, K["RRSNF_SET"], 0))
            m.write((st << 4) + K["RRST_RUN"] + K["RRRN_CREDITS"], struct.pack("<I", 12450))
            m.write((st << 4) + K["RRST_RUN"] + K["RRRN_HOLD"], bytes([1, 3, 2, 1, 5, 2]))
            m.run()
            p.command("mode", K["RRMO_FLIGHT"])
            p.wait(lambda d: d["mode"] == K["RRMO_FLIGHT"] and d["bracket"], "FLIGHT", 90.0)
            p.wait_ticks(20)
            models = p.block()["segs"]["MODELS"]
            want = open(os88build.at("build/rrgen/rrck-%s-%s.bin" % (adapter, ship)), "rb").read()
            m.pause()
            if first and os.environ.get("RRCK_BREAK", "") not in ("", "fuel", "lamp"):
                bb = m.read((models << 4) + K["RR_ARTB_OFF"] + 40, 1)[0]
                m.write((models << 4) + K["RR_ARTB_OFF"] + 40, bytes([bb ^ 1]))
            key = m.read((models << 4) + K["RR_ARTB_OFF"], 1)[0]
            got = bytes(m.read((models << 4) + K["RR_ARTB_OFF"] + 2, len(want)))
            m.run()
            check(key == 0x80 | fmt << 3 | RP.SHIPS.index(ship),
                  "%s %s: the art buffer's key %02X" % (tag, ship, key))
            check(got == want, "%s %s: the guest's stream is not rrpanel's (%d bytes, first "
                  "difference at %s)" % (tag, ship, len(want),
                                         next((i for i in range(len(want)) if got[i] != want[i]), None)))
            first = False
            c, inst, labels = RP.build(adapter, ship)
            host = RP.card_rows(adapter, c)
            cov = covered(adapter, inst, labels)
            m.pause()
            try:
                for pg in (pages if adapter == "p16" else range(len(pages))):
                    if adapter == "p16":
                        gotc = card_rows(m, adapter, pg)
                        bad = sum(1 for p_ in range(4) for y in range(200) for x in range(40)
                                  if x not in cov[y] and gotc[p_][y][x] != host[p_][y][x])
                    else:
                        gotc = card_rows(m, adapter, pg)
                        bad = sum(1 for y in range(len(host)) for x in range(len(host[y]))
                                  if x not in cov[y] and gotc[y][x] != host[y][x])
                    check(bad == 0, "%s %s: page %d: %d card bytes of the art differ from "
                          "rrpanel's picture" % (tag, ship, pg, bad))
            finally:
                m.run()
            fuel(m, p, tag, adapter, ship, inst, c, pages)
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                fw, fh, fd = m.fbuf(None)
                M.write_png_rgb(os.path.join(SHOTS, "built-%s-%s.png" % (tag, ship)), fw, fh, fd)
            print("regulusckart: %s %s: stream %d bytes, the card's art held" % (tag, ship, len(want)),
                  flush=True)
            p.command("mode", K["RRMO_TITLE"])
            p.wait(lambda d: d["mode"] == K["RRMO_TITLE"] and d["bracket"], "TITLE", 60.0)
        # 2. away and back with the same ship: the key held, no compose
        p.command("mode", K["RRMO_FLIGHT"])
        p.wait(lambda d: d["mode"] == K["RRMO_FLIGHT"] and d["bracket"], "FLIGHT", 60.0)
        p.wait_ticks(20)
        m.pause()
        key = m.read((models << 4) + K["RR_ARTB_OFF"], 1)[0]
        m.run()
        check(key == 0x80 | fmt << 3 | 7, "%s: back to FLIGHT, the key %02X" % (tag, key))
        # 5. FPS on and off: the metal back
        A = RP.ADAPTERS[adapter]
        fx, fy = RP.FPS_AT[A["layout"]]

        def strip():
            m.pause()
            try:
                if adapter == "p16":
                    pl = m.planes(fy * 40, 6 * 40)
                    return [pl[q][y * 40 + fx // 8:y * 40 + fx // 8 + 2] for q in range(4)
                            for y in range(6)]
                base = 0xB8000 if adapter == "cga" else 0xB0000
                bsh, stride, ppb = (1, 80, 4) if adapter == "cga" else (2, 90, 8)
                return [bytes(m.read(base + ((fy + y) & ((1 << bsh) - 1)) * 0x2000
                                     + ((fy + y) >> bsh) * stride + fx // ppb, 4)) for y in range(8)]
            finally:
                m.run()
        def f7(done):
            """F7 pressed: the ticks until done(strip) on page 0 (polled
            every 2 ticks, FPS_TICKS at most) -> (ticks or None, the strip).
            Pressed FPS_LATE ticks into a frame-rate window (VID's vid_ft0
            just moved), when the window's own round has gone round: a game
            that waits for the window's next value is red here every time"""
            v = p.block()["slots"]["V"][0]
            ft0 = lst_var(vidlst, "vid_ft0")

            def win():
                m.pause()
                try:
                    return bytes(m.read((v << 4) + ft0, 2))
                finally:
                    m.run()
            w0 = win()
            for _ in range(100):
                p.wait_ticks(1)
                if win() != w0:
                    break
            p.wait_ticks(FPS_LATE)
            m.key("F7", up=False)
            p.wait_ticks(3)
            m.key("F7", down=False)
            for t in range(2, FPS_TICKS + 1, 2):
                p.wait_ticks(2)
                got = strip()
                if done(got):
                    return t, got
            return None, got
        before = strip()
        t_on, on = f7(lambda s: s != before)
        check(p.block()["flags"] & K["RRDF_FPS"] and t_on is not None,
              "%s: F7: RRDF_FPS on and the readout drawn in %s ticks (want <= %d)"
              % (tag, t_on, FPS_TICKS))
        t_off, off = f7(lambda s: s == before)
        check(not p.block()["flags"] & K["RRDF_FPS"] and t_off is not None,
              "%s: F7 again: the metal under FPS put back in %s ticks (want <= %d)"
              % (tag, t_off, FPS_TICKS))
        # 4. THE ROUTING: P, then frames until VID's cache shows the word
        vt = lst_var(vidlst, "vid_ukey")
        fend = frame_end()
        sc = p.block()["segs"]["SCENE"]
        # the press as SHL hands it to FLT: one in the link (RRSL_ROUTE) - the
        # row is about VID's answer, not the keyboard's
        frames = None
        r0 = None
        m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend}])
        try:
            for f in range(80):
                if m.stopped():
                    m.run()
                M.until(m, lambda mm: mm.stopped(), "the frame's end", guest=20.0)
                if f == 1:
                    m.write((sc << 4) + K["RRSL"] + K["RRSL_ROUTE"], b"\x01")
                route = m.read((sc << 4) + K["RRSX"] + K["RRSX_ROUTE"], 1)[0]
                if r0 is None:
                    r0 = route
                v = p.block()["slots"]["V"][0]
                shown = m.read((v << 4) + vt + 4, 1)[0]
                if route != r0 and frames is None:
                    frames = 0
                if frames is not None:
                    if shown == route:
                        break
                    frames += 1
        finally:
            m.breakpoints([])
            m.run()
        check(frames is not None and frames <= 1, "%s: the routing on the card %s frames after "
              "RRSX_ROUTE moved (one at most)" % (tag, frames))
        print("regulusckart: %s: FPS on in %s ticks, off in %s, the routing in %s frames"
              % (tag, t_on, t_off, frames))
        lamps(m, p, tag, adapter, vidlst)       # 8. (A4, RR_ABI 79)
        if SHOTS:
            fw, fh, fd = m.fbuf(None)
            M.write_png_rgb(os.path.join(SHOTS, "lamps-%s.png" % tag), fw, fh, fd)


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
        print("regulusckart: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusckart: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
