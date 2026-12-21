#!/usr/bin/env python3
"""reguluswatch - Regulus Run's WATCHDOG by a real run (the row
`regulus-watchdog`; REGULUS-SPEC 19.10.10, 2026-12-16) on the emulated 5150's
lone Hercules, its CGA and the XT's VGA (VP's mode 0Dh).

The owner's rare hard freeze (19.10.9) holds one note and draws nothing: the
foreground has stopped while IRQ0 runs. The spine's rate hook now watches for
it and, 3 s on, paints breadcrumbs into the screen's top left corner. This row:

  A. DOES NOT FIRE where the foreground stops or slows by design, every
     read of the debug block refusing a fired watchdog (rrprobe's
     WatchdogFired): a NEW RUN (the galaxy made), PAUSE held 6 s (P and a
     key), SAVE NOW (F10: a disk write behind HUSH), the HOLD opened and
     closed (I) - and through the rows that read Regulus through rrprobe
     (a fired watchdog fails every one of them);
  B. FIRES on a stop: `jmp $` poked over SCR's sc_frame in a system flight -
     within 2.5-4.5 s of the guest's clock, once; the breadcrumbs say SCR's
     FRAME (slot M3, verb 5) INSIDE its call, the mode SYSTEM; row 0 of the
     paint, read back out of the card's memory against the glyphs in TABLES,
     is `WD05 0705 ...` with them; and the raw stack words (rows 1-4) hold
     the stopped code's IP and CS at the kernel's IRQ0 frame (words 13 and
     14: sc_frame, slot M3's segment) - the decode tools/rrwatch.py makes.
     A PNG of the glass is left at build/reguluswatch-<adapter>.png.

  C. (19.10.10.1; the owner's THIRD freeze painted nothing in 60 s) on the
     CGA, from a fork of B's starting machine: the same stop INSIDE a disk
     transfer's window (the count poked to rr_hush's 8000h) fires `WT...` in
     19.5-22 s, the breadcrumbs and the IRQ0 frame as B's; and
  D. the rate hook SILENCED (rr_hookon 0: the frame loop idles in fsx_wait
     with no period ever counted - the freeze's own shape, music held,
     nothing drawn) fires `WH...` from the FRAME LOOP in 2.5-4.5 s, the
     last verb one that had returned. Before 19.10.10.1 neither painted.

RED ARM (`python3 tests/reguluswatch.py red`): the watchdog latched before
the stop (RRDB_WDOG 1: a watchdog that cannot fire) - B must fail.

    python3 tests/reguluswatch.py [herc|cga|vga ...] [red]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import os88build                                            # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
# tag: machine, card base, banks, card bytes a row, bytes a glyph row
MACHINES = (("herc", "os8088_5150_herc_gla", 0xB0000, 4, 90, 1),
            ("cga", "os8088_5150_cga_gla", 0xB8000, 2, 80, 2),
            ("vga", "os8088_xt_vga", 0xA0000, 1, 40, 1))
FAILS = []
RG.FAILS = FAILS
TICK_HZ = 1193182.0 / 65536


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("reguluswatch: FAIL: " + msg, flush=True)
    return cond


def lst_label(lst, name):
    L = open(os88build.at("build/" + lst), errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(name), ln):
            for l2 in L[i:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(name)


def lst_bss(lst, name):
    """a bss label's offset: an instruction of build/<lst> that addresses it
    (nasm prints a relocated operand as [lo hi])"""
    pat = re.compile(r"^\s*\d+ [0-9A-F]{8} [0-9A-F]*\[([0-9A-F]{4})\][0-9A-F]*\s.*\[%s\]"
                     % re.escape(name))
    for ln in open(os88build.at("build/" + lst), errors="replace"):
        mm = pat.match(ln)
        if mm:
            h = mm.group(1)
            return int(h[2:4] + h[0:2], 16)
    raise KeyError(name)


def dbg(m, p):
    return bytes(m.read((p.block()["spine"] << 4) + K["RR_DBG_OFF"], K["RRDB_SIZE"]))


def read_text(m, p, base, banks, stride, gb, rows=5, cols=35):
    """the paint, read back: each cell's eight card lines matched against the
    glyphs TABLES holds -> rows of text ('?' for a cell no glyph matches)"""
    tab = bytes(m.read((p.block()["segs"]["TABLES"] << 4) + K["RR_GLYPH_OFF"],
                       K["RR_GLYPH_BYTES"]))
    gl = {tab[i * 8:i * 8 + 8]: chr(32 + i) for i in range(64)}
    gl[bytes(8)] = " "
    vram = bytes(m.read(base, 0x8000))
    out = []
    for r in range(rows):
        s = ""
        for c in range(cols):
            g = bytearray()
            for ln in range(8):
                y = r * 8 + ln
                o = (y % banks) * 0x2000 + (y // banks) * stride + (c + 2) * gb
                if gb == 1:
                    g.append(vram[o])
                else:                               # 2bpp: a pixel lit = 11
                    w = (vram[o] << 8) | vram[o + 1]
                    v = 0
                    for b in range(8):
                        v = (v << 1) | (1 if (w >> (14 - 2 * b)) & 3 else 0)
                    g.append(v)
            s += gl.get(bytes(g), "?")
        out.append(s)
    return out


def armed_flows(m, p, tag):
    """A. the watchdog armed through the flows that stop frames by design"""
    p.wait_ticks(8)
    RG.calm(m, p, None)
    m.key(rrprobe.keyname(K["RRKY_PAUSE_2"]))               # P: PAUSE
    p.wait(lambda d: d["paused"], "PAUSE", 10.0)
    f0 = p.block()["frames"]
    try:
        M.until(m, lambda mm: False, "the pause held", guest=6.0)
    except M.MartyError:
        pass
    p.block()                                               # (raises if fired)
    m.key("Space")                                          # any key resumes
    p.wait(lambda d: not d["paused"], "resumed", 10.0)
    print("reguluswatch: %s: PAUSE held %.1f s (%d frames): no fire" % (
        tag, 6.0, p.block()["frames"] - f0), flush=True)
    wdc = lambda mm: struct.unpack_from("<H", dbg(mm, p), K["RRDB_WDC"])[0]  # noqa: E731
    hush = (p.block()["spine"] << 4) + lst_label("regulus.lst", "rr_hush")
    for tries in range(2):              # (a hail's C:ANSWER line - the run's
        m.bp_exec(hush)                 # meeting - takes no SAVE NOW: F10
        m.key(rrprobe.keyname(K["RRKY_SAVE"]))   # again once it has gone)
        st = m.wait_stop(guest=4.0)     # (HUSH: the write begins - a breakpoint,
        m.bp_exec()                     # since an in-place write's window can
        if st == "breakpoint":          # be shorter than a poll)
            m.advance(cycles=4000)
            w0 = wdc(m)
            m.run()
            check(w0 == 0x8000, "%s: F10's HUSH left the count %04Xh (want 8000h)"
                  % (tag, w0))
            break
        m.run()
        if tries:
            check(False, "%s: F10 began no disk write (no HUSH): the save flow went "
                  "unexercised (the line %r)" % (tag, RG.note(m, p)))
        else:
            try:
                M.until(m, lambda mm: b"ANSWER" not in RG.note(mm, p), "the hail gone",
                        guest=20.0, poll=0.05)
            except M.MartyError:
                pass
    try:
        M.until(m, lambda mm: False, "the save", guest=8.0)
    except M.MartyError:
        pass
    p.block()
    print("reguluswatch: %s: SAVE NOW (a disk write behind HUSH; the line %r): no fire"
          % (tag, RG.note(m, p)), flush=True)
    m.key("KeyI")
    p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 15.0)
    p.wait_ticks(20)
    m.key("KeyI")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 15.0)
    print("reguluswatch: %s: the HOLD opened and closed: no fire" % tag, flush=True)
    # (THE RETURN DOOR is outside the bracket: rr_hookon is 0 there, so the
    # hook counts nothing by construction - REGULUS-SPEC 19.10.10)


# kind: (the mark, the seconds it fires in, a guest budget)
KINDS = {"D": ("D", 2.5, 4.5, 6.0), "T": ("T", 19.5, 22.0, 25.0),
         "H": ("H", 2.5, 4.5, 6.0)}


def stop(m, p, tag, base, banks, stride, gb, red, kind="D"):
    """B. jmp $ over SCR's sc_frame: the watchdog fires, once, and says so;
    C. (kind T) the same inside a disk transfer's window; D. (kind H) the
    rate hook silenced: the frame loop's idle waits fire it"""
    mark, lo, hi, budget = KINDS[kind]
    tag = "%s %s" % (tag, mark)
    seg = p.block()["slots"]["M3"][0]
    off = lst_label("rrscr.lst", "sc_frame")
    p.wd_ok = True
    m.pause()
    try:
        sp = p.block()["spine"] << 4
        if red:
            m.write(sp + K["RR_DBG_OFF"] + K["RRDB_WDOG"], b"\x01")
        tk = m.sym("ticks")
        t0 = struct.unpack("<H", bytes(m.read(tk, 2)))[0]
        if kind == "H":
            m.write(sp + lst_bss("regulus.lst", "rr_hookon"), b"\x00")
        else:
            m.write((seg << 4) + off, b"\xEB\xFE")          # jmp $
    finally:
        m.run()
    if kind == "T":                     # stopped inside SCR's FRAME first, then
        inside = K["RRS_M3"] | (K["RRV_M_FRAME"] << 8)   # the transfer's window
        M.until(m, lambda mm: struct.unpack_from("<H", dbg(mm, p), K["RRDB_WBC"])[0]
                == inside, "the stop inside SCR's FRAME", guest=2.0, poll=0.002)
        m.pause()
        try:
            m.write(sp + K["RR_DBG_OFF"] + K["RRDB_WDC"], b"\x00\x80")
            t0 = struct.unpack("<H", bytes(m.read(tk, 2)))[0]
        finally:
            m.run()
    if red:
        try:
            M.until(m, lambda mm: False, "", guest=6.0)
        except M.MartyError:
            pass
        txt = read_text(m, p, base, banks, stride, gb)
        return check(txt[0].startswith("WD"), "%s: RED: nothing painted - row 0 %r"
                     % (tag, txt[0]))
    try:
        M.until(m, lambda mm: dbg(mm, p)[K["RRDB_WDOG"]] == 1, "the watchdog",
                guest=budget, poll=0.02)
    except M.MartyError:
        return check(False, "%s: the foreground stopped and the watchdog did not fire "
                     "in %.0f guest s" % (tag, budget))
    t1 = struct.unpack("<H", bytes(m.read(m.sym("ticks"), 2)))[0]
    secs = ((t1 - t0) & 0xFFFF) / TICK_HZ
    ok = check(lo <= secs <= hi, "%s: fired %.2f s after the stop (want %.1f-%.1f)"
               % (tag, secs, lo, hi))
    b = dbg(m, p)
    wbc = struct.unpack_from("<H", b, K["RRDB_WBC"])[0]
    mode = b[K["RRDB_MODE"]]
    if kind == "H":
        ok &= check(wbc & 0x80, "%s: the breadcrumb %04Xh (want a verb that had "
                    "returned: the frame loop idles)" % (tag, wbc))
    else:
        ok &= check(wbc == K["RRS_M3"] | (K["RRV_M_FRAME"] << 8),
                    "%s: the breadcrumb %04Xh (want SCR's FRAME, inside: %04Xh)"
                    % (tag, wbc, K["RRS_M3"] | (K["RRV_M_FRAME"] << 8)))
    txt = read_text(m, p, base, banks, stride, gb)
    want0 = "W%s%02X %02X%02X %02X" % (mark, mode, wbc & 0xFF, wbc >> 8, b[K["RRDB_WSV"]])
    ok &= check(txt[0].startswith(want0), "%s: row 0 reads %r (want %r...)"
                % (tag, txt[0], want0))
    if kind == "H":
        print("reguluswatch: %s: fired %.2f s after the hook fell silent; %s" % (
            tag, secs, txt[0].rstrip()), flush=True)
        return ok
    words = []
    for r in txt[1:5]:
        for w in r.split():
            try:
                words.append(int(w, 16))
            except ValueError:
                words.append(None)
    ok &= check(len(words) == 28 and words[13] == off and words[14] == seg,
                "%s: the stack rows' IRQ0 frame: IP %r CS %r (want sc_frame %04Xh in "
                "M3's %04Xh); rows %r" % (tag, words[13:14], words[14:15], off, seg, txt[1:]))
    png = os88build.at("build/reguluswatch-%s.png" % tag.replace(" ", "-"))
    w, h, data = m.fbuf()
    M.write_png_rgb(png, w, h, data)
    try:
        M.until(m, lambda mm: False, "", guest=2.0)
    except M.MartyError:
        pass
    ok &= check(dbg(m, p)[K["RRDB_WDOG"]] == 1 and read_text(m, p, base, banks, stride, gb)[0]
                == txt[0], "%s: the paint did not stay (fired twice?)" % tag)
    print("reguluswatch: %s: fired %.2f s after the stop; %s; %s" % (
        tag, secs, txt[0].rstrip(), png), flush=True)
    for r in txt[1:]:
        print("    " + r, flush=True)
    return ok


def one(tag, machine, base, banks, stride, gb, red):
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)
        RG.nr_pages(m, p, "TITLE: NEW RUN")
        p.wait_ticks(2)
        m.key("Enter")
        if RG.fly_run(m, p, tag, 0x2A17, None) is None:
            return check(False, "%s: the flight" % tag)
        if not red:
            armed_flows(m, p, tag)
        p.wait_ticks(8)
        if red or tag != "cga":
            return stop(m, p, tag, base, banks, stride, gb, red)
        ok = True                       # C and D: forks of B's starting machine
        with M.Forks(m) as fk:
            for kind in ("D", "T", "H"):
                with fk.restore() as r:
                    q = rrprobe.Probe(r, w)
                    ok &= stop(r, q, tag, base, banks, stride, gb, red, kind)
        return ok


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    try:
        sw = open(os88build.at("build/rrgen/rrwatchsw.inc")).read()
    except OSError:
        sw = ""
    if "RR_WATCH 1" not in sw:          # (the runner skips it first: needs rrwatch)
        print("reguluswatch: SKIP - this tree's Regulus is built WITHOUT the watchdog "
              "(RRWATCH=0, REGULUS-SPEC 19.10.10)")
        return
    args = sys.argv[1:]
    red = "red" in args
    want = [a for a in args if a != "red"] or (["herc"] if red else [t for t, *_ in MACHINES])
    for tag, machine, base, banks, stride, gb in MACHINES:
        if tag in want:
            try:
                one(tag, machine, base, banks, stride, gb, red)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if red:
        if FAILS:
            print("reguluswatch: RED ARM OK - a watchdog that cannot fire is seen (%d)"
                  % len(FAILS))
            return
        print("reguluswatch: RED ARM FAILED - a latched watchdog went unseen")
        sys.exit(1)
    if FAILS:
        print("reguluswatch: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("reguluswatch: OK")


if __name__ == "__main__":
    main()
