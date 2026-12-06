#!/usr/bin/env python3
"""regulusgen - Regulus Run's GENERATED SYSTEM by keys, on the emulated 5150
with CGA and Hercules and the XT with VGA, the game on its own clock
(docs/REGULUS-SPEC.md 18.10, 18.3; the row `regulus-gen-setup`).

For each machine: boot, open B:/REGULUS.O88, and from then on only keys -

  1. Enter at the window (the door, TITLE), Enter (SETUP), Down, Down (the
     AREA row), Right, Right: the row on SYS, SHL's seed 1234h (18.10's
     start, read out of SHL's bss);
  2. R: a new seed (off the tick counter: not 1234h); then F 2 F 4 typed
     (lower case, as a key press makes them): the seed F2F4h, a digit
     shifted in a press - F2F4h is tier 1's (SETUP's context) deepest
     refusal seed, five attempts, so the guest's generation runs its
     costliest path here;
  3. Enter: mode SYSTEM, NAV in M2; RRST_SYS read at a frame's end is
     `rrgal.py emit F2F4` byte for byte, NAV here = the home station (the
     first local POI), the local object a station, no enemy;
  4. the GENERATION'S CYCLES at the door: MartyPC's cycle counter at NAV's
     rg_gen and at its return, every time it runs on the way in (INIT; the
     first TICK finds the record made and does not make it again) - printed
     in cycles and ms of a 4.77 MHz 8088 - for F2F4h and for 1234h typed
     back (the first flight, 1234h as SETUP starts it, loads NAV and so
     tells the row NAV's segment; Esc back to SETUP keeps the row and the
     seed, 18.10).

Every assertion reads guest state (the debug block, SHL's bss, STATE at a
frame's end), never a pixel of the game. RFSHOTS=dir keeps the glass.

    python3 tests/regulusgen.py [cga] [herc] [vga]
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
import regulusflight as RF                                  # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
MACHINES = (("cga", "os8088_5150_cga_gla"), ("herc", "os8088_5150_herc_gla"),
            ("vga", "os8088_xt_vga"))
SEED = 0xF2F4
TYPED = ("KeyF", "Digit2", "KeyF", "Digit4")
FAILS = []
HZ = 4772727.0


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusgen: FAIL %s" % msg, flush=True)
    return cond


def lst_off(lst, pat):
    """The offset of the first listing line matching `pat` (a module's
    listing: the offset is in its segment)."""
    for ln in open(os88build.at(lst)):
        if re.search(pat, ln):
            m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", ln)
            if m:
                return int(m.group(1), 16)
    raise SystemExit("regulusgen: %r is not in %s" % (pat, lst))


def lst_offs(lst, pat):
    for ln in open(os88build.at(lst)):
        if re.search(pat, ln):
            m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", ln)
            if m:
                yield int(m.group(1), 16)


def label_off(lst, name):
    """A label's offset: the first line with an address at or after it."""
    L = open(os88build.at(lst)).read().split("\n")
    for k, ln in enumerate(L):
        if re.search(r"\s%s:" % name, ln):
            for j in range(k, k + 8):
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[j])
                if m:
                    return int(m.group(1), 16)
    raise SystemExit("regulusgen: no label %s in %s" % (name, lst))


def bss_off(lst, pat):
    """The bss offset a listing line `pat` names in brackets ([D222] is
    22D2h, the operand's little-endian bytes)."""
    for ln in open(os88build.at(lst)):
        if re.search(pat, ln):
            m = re.search(r"\[([0-9A-F]{2})([0-9A-F]{2})\]", ln)
            if m:
                return int(m.group(2) + m.group(1), 16)
    raise SystemExit("regulusgen: %r is not in %s" % (pat, lst))


def shl_read(m, p, off, n):
    def rd(mm):
        seg, mid = p.block()["slots"]["M1"]
        if mid != K["RRM_SHL"]:
            return None
        return bytes(mm.read((seg << 4) + off, n))
    return M.heap_read(m, rd, "SHL's bss")


def want_record(seed):
    return G.system_bytes(G.generate(G.context(seed)))


def home(seed):
    sy = G.generate(G.context(seed))
    return next(i for i, q in enumerate(sy["pois"]) if not N.is_body(q)), sy


def gen_cycles(m, p, nav_seg, go):
    """Breakpoints at rg_gen and at its return in nv_reinit (NAV's slot,
    `nav_seg`), `go()` run; every generation until NAV ticks in AREA ->
    [cycles, ...]"""
    at = label_off("build/rrnav.lst", "rg_gen")
    ret = [o for o in lst_offs("build/rrnav.lst", r"call rg_gen\s*$")][-1] + 3   # (nv_reinit's:
                                        # the first is SELFTEST's door)
    out = []
    if os.environ.get("RGDEBUG"):
        print("regulusgen: bps at %04X:%04X and :%04X" % (nav_seg, at, ret), flush=True)
    m.breakpoints([{"type": "execseg", "seg": nav_seg, "off": at},
                   {"type": "execseg", "seg": nav_seg, "off": ret}])
    try:
        go()
        t0 = None
        for _ in range(8):
            try:
                M.until(m, lambda mm: mm.stopped(), "a generation", guest=6.0)
            except M.MartyError:
                break
            cy = int(m.status()["cycles"])
            if t0 is None:
                t0 = cy
            else:
                out.append(cy - t0)
                t0 = None
            m.run()
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()
    return out


def to_setup(p):
    for k in range(3):
        NK.key(p, "Escape", "SYSTEM -> SETUP")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 8.0)
            return
        except M.MartyError:
            if k == 2:
                raise


def fly(m, p, tag, seed, cyc):
    """After SETUP's Enter on SYS `seed`: the flight's start checked against
    rrgal -> NAV's slot segment, or None when there is no flight."""
    d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"])
               and d["bracket"], "the flight to start", 40.0)
    if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: Enter on SYS %04X gave mode "
                 "%d, not SYSTEM" % (tag, seed, d["mode"])):
        return None
    p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
    p.wait_ticks(4)
    st, nv, d, raw = NK.whole(m, p)
    got = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
    want = want_record(seed)
    hi, sy = home(seed)
    k = next((i for i in range(len(want)) if got[i] != want[i]), None)
    scen = raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]]
    sseed = struct.unpack_from("<H", raw, K["RRST_SCEN"] + K["RRSN_SYSSEED"])[0]
    check(k is None and not any(got[len(want):]),
          "%s: RRST_SYS after SYS %04X differs from rrgal emit at byte %s "
          "(guest %s, rrgal %s)" % (tag, seed, k, got[k:k + 8].hex() if k is not None
                                    else "", want[k:k + 8].hex() if k is not None else ""))
    check(scen & K["RRSNF_GEN"] and scen & K["RRSNF_SYS"] and sseed == seed
          and nv.here == hi and nv.mode == N.NM_AREA
          and st.lkind == N.K_STATION and not st.flags & S.SF_ENEMY,
          "%s: the generated flight's start: scenario %02X seed %04X, NAV here %d "
          "mode %d, the local object kind %d, flags %02X (want GEN|SYS, %04X, "
          "the home station %d (%s), AREA, a station, no enemy)"
          % (tag, scen, sseed, nv.here, nv.mode, st.lkind, st.flags, seed, hi,
             sy["pois"][hi]["name"]))
    RF.shot(m, tag, "g2-home-%04x" % seed)
    if cyc is not None:
        check(len(cyc) == 1, "%s: the way in generated %d times (want once: "
              "INIT; the first TICK finds the record made)" % (tag, len(cyc)))
        print("regulusgen: %s: SYS %04X (%s, %d POIs, %d bytes) generated at the "
              "door in %s cycles (%s ms of a 4.77 MHz 8088)"
              % (tag, seed, sy["pois"][0]["name"], len(sy["pois"]), len(want),
                 ", ".join(str(c) for c in cyc),
                 ", ".join("%.1f" % (c * 1000.0 / HZ) for c in cyc)), flush=True)
    print("regulusgen: %s: SYS %04X: %s's record byte for byte, at %s"
          % (tag, seed, sy["pois"][0]["name"], sy["pois"][hi]["name"]), flush=True)
    if os.environ.get("RGDEBUG"):
        print("regulusgen: slots %r" % (p.block()["slots"],), flush=True)
    return p.block()["slots"]["M2"][0]


def one(tag, machine):
    rng_shl = bss_off("build/rrshl.lst", r"mov word \[sh_gseed\], 1234h")
    ar_shl = bss_off("build/rrshl.lst", r"mov byte \[sh_ar\], FA_DEFAULT")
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
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        for _ in range(2):
            NK.key(p, "ArrowRight", "the area choice")
        p.wait_ticks(2)
        ar = shl_read(m, p, ar_shl, 1)[0]
        sd0 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(ar == S.FA_NPUBLIC + 1 and sd0 == 0x1234,
              "%s: SETUP's AREA row after Right x2 from the default: value %d, "
              "seed %04X (want SYS, %d, and 1234h - 18.10)"
              % (tag, ar, sd0, S.FA_NPUBLIC + 1))
        RF.shot(m, tag, "g0-setup-sys")
        # the first flight: 1234h as SETUP starts it (TERUS, 18.3's example)
        NK.key(p, "Enter", "SETUP -> fly SYS 1234")
        nav_seg = fly(m, p, tag, 0x1234, None)
        if nav_seg is None:
            return
        to_setup(p)
        NK.key(p, "KeyR", "R: roll a seed")
        p.wait_ticks(2)
        sd1 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(sd1 != 0x1234, "%s: R left the seed %04X" % (tag, sd1))
        for k in TYPED:
            NK.key(p, k, "a hex digit")
        p.wait_ticks(2)
        sd2 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(sd2 == SEED, "%s: typed F 2 F 4 after R (%04X): the seed is %04X, "
              "not F2F4" % (tag, sd1, sd2))
        RF.shot(m, tag, "g1-setup-typed")
        # the second: F2F4h, its generation's cycles measured (NAV's slot is
        # where the first flight loaded it)
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"))
        if fly(m, p, tag, SEED, cyc) is None:
            return
        to_setup(p)
        # the third: 1234h typed back (a typical seed's generation measured)
        for k in ("Digit1", "Digit2", "Digit3", "Digit4"):
            NK.key(p, k, "a hex digit")
        p.wait_ticks(2)
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"))
        if fly(m, p, tag, 0x1234, cyc) is None:
            return
        to_setup(p)
        for k in TYPED:
            NK.key(p, k, "a hex digit")
        p.wait_ticks(3)
        ar = shl_read(m, p, ar_shl, 1)[0]
        sd3 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(ar == S.FA_NPUBLIC + 1 and sd3 == SEED, "%s: back in SETUP the row "
              "is %d, the seed %04X (want SYS and F2F4 kept)" % (tag, ar, sd3))
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    only = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in only:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusgen: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusgen: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
