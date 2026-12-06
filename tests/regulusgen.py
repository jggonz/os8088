#!/usr/bin/env python3
"""regulusgen - Regulus Run's GENERATED SYSTEM by keys, on the emulated 5150
with CGA and Hercules and the XT with VGA, the game on its own clock
(REGULUS-SPEC 18.10, 18.3, docs/REGULUS-SPEC.md; the row `regulus-gen-setup`).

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

`use` is the row `regulus-gen-replay` (REGULUS-SPEC 18.9, 18.11): SYS 1234
flown and USED on CGA and VGA - the hail and the dock, deep scans, each
panel equal to `rrgal.py panel`; the map's J (an EVT_SELECT), F9's
recording replayed on the host; a fight and its music (see use()).

    python3 tests/regulusgen.py use [cga] [vga]

`map` is the row `regulus-gal-map` (REGULUS-SPEC 18.19, Wave G5): NEW RUN
2A17 by keys, G's GALAXY MAP and its steps against rrgal.gmap_step, the
gate's CHOOSING form by the offer and by the ring, Esc and GO (the block's
lane, an EVT_LANE in the ring, the note), and G outside a run refused.

    python3 tests/regulusgen.py map [cga] [herc] [vga]

`lane` is the row `regulus-lane` (REGULUS-SPEC 18.20, Wave G6): NEW RUN
2A17h by keys, then THREE LANES through the door (the host writes
RRSL_LANE, the destination + 1, into the link - G5's form is to come):
each a tunnel, the mode row LANE, and an arrival at the destination's gate
with RRST_SYS that node's record byte for byte (made in slices over the
lane), the RUN block moved, NAV in a drop-out then AREA at the gate named
for the system left; after each, F9 - FLIGHT0n.RRC replayed on the host by
rrnav.play_system, its EVT_SYSREC parts the arrived record and the replay's
NAV where the guest's is. LANESHOTS=dir keeps the tunnel's frames (a gif's).

    python3 tests/regulusgen.py lane [cga] [herc] [vga]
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


def gen_cycles(m, p, nav_seg, go, label="rg_gen"):
    """Breakpoints at rg_gen (or `label`: rg_newrun) and at its return in
    nv_reinit (NAV's slot, `nav_seg`), `go()` run; every generation until NAV
    ticks in AREA -> [cycles, ...]"""
    at = label_off("build/rrnav.lst", label)
    ret = [o for o in lst_offs("build/rrnav.lst", r"call %s\b" % label)][-1] + 3   # (nv_reinit's:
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


# =============================================================================
# THE GENERATED SYSTEM IN USE (the row `regulus-gen-replay`, REGULUS-SPEC
# 18.9, 18.11): its panels' text, the map's J, F9's recording, a fight
# =============================================================================

LIVE = (9, 10)                  # rrtext RANGE, DANGER: worked out live


def panel(m, p):
    """SCENE's panel record -> (situation, title, [(key, value)], paragraph,
    [option labels])"""
    seg = p.block()["segs"]["SCENE"]
    b = bytes(m.read((seg << 4) + K["RRSP"], K["RRSP_TEXT"] + K["RRSP_MAXTEXT"]))
    sit = b[K["RRSP_SIT"]]
    n = struct.unpack_from("<H", b, K["RRSP_LEN"])[0]
    t = b[K["RRSP_TEXT"]:K["RRSP_TEXT"] + n] + b"\0\0"
    k = t.index(0)
    title = t[:k].decode()
    k += 1
    fields = []
    while t[k]:
        z = t.index(0, k + 1)
        fields.append((t[k], t[k + 1:z].decode()))
        k = z + 1
    z = t.index(0, k + 1)
    para = t[k + 1:z].decode()
    k = z + 1
    opts = []
    while k < len(t) and t[k]:
        z = t.index(0, k + 1)
        opts.append(t[k + 1:z].decode())
        k = z + 2
    return sit, title, fields, para, opts


def want_panel(sy, i, hail=False):
    t, f, para = G.parse_entry(G.expand(sy, i, hail=hail))
    return t, f, para, (G.hail_text(sy, i)[2] if hail else [])


def panel_is(m, p, tag, sy, i, hail, what):
    sit, t, f, para, opts = panel(m, p)
    wt, wf, wp, wo = want_panel(sy, i, hail)
    gf = [kv for kv in f if kv[0] not in LIVE]
    live = [kv[0] for kv in f if kv[0] in LIVE]
    ok = check(t == wt and gf == wf and para == wp and opts == wo
               and live == ([] if hail else list(LIVE)),
               "%s: %s of %s: the guest's panel %r %r %r %r (live %r) is not "
               "`rrgal.py panel`'s %r %r %r %r" % (tag, what, sy["pois"][i]["name"],
                                                    t, gf, para, opts, live, wt, wf, wp, wo))
    if ok:
        print("regulusgen: %s: %s of %s = rrgal: %s | %s | %s...%s" % (
            tag, what, sy["pois"][i]["name"], t, "; ".join("%d %s" % kv for kv in gf),
            para[:40], " | " + " / ".join(opts) if opts else ""), flush=True)
    return ok


def use(tag, machine, seed=0x1234):
    """SYS `seed` flown and USED, by keys: the station's hail (C) and its
    DOCK; N, Tab round every POI, S on up to four kinds (a deep scan each:
    the text is rrgal's); the map (M), Down, J - the jump recorded as an
    EVT_SELECT; F9, FLIGHT00.RRC off B: replayed on the host (no generator
    needed, and the generator checked); then an interception and a fight
    between the gate and a planet (regulusnavkeys' fight leg on this
    system); Esc out, every slot empty."""
    sy = G.generate(G.context(seed))
    hi = home(seed)[0]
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
        a = NK.snd_ctl(m, p)
        if m.read(a + K["RRSNC_BE"], 1)[0] == K["RRSNB_SPK"]:
            M.heap_read(m, lambda mm: mm.write(NK.snd_ctl(mm, p) + K["RRSNC_FLAGS"],
                                               bytes([K["RRSNCF_SPKMUS"]])), "SPKMUS")
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        for _ in range(2):
            NK.key(p, "ArrowRight", "the area choice")
        if seed != 0x1234:
            for c in "%04X" % seed:
                NK.key(p, ("Digit" + c) if c.isdigit() else ("Key" + c), "a hex digit")
        NK.key(p, "Enter", "SETUP -> fly SYS %04X" % seed)
        if fly(m, p, tag, seed, None) is None:
            return
        # THE HAIL (C) and the DOCK
        box = {}

        def hailed(mm):
            sg = p.block()["segs"]["SCENE"]
            box["t"] = bytes(mm.read((sg << 4) + K["RRSI"] + K["RRSI_NOTET"], K["RRSI_NOTEN"]))
            return b"C:ANSWER" in box["t"]
        try:
            M.until(m, hailed, "the home station's hail", guest=8.0)
        except M.MartyError:
            pass
        name = sy["pois"][hi]["name"].encode()
        check(b"C:ANSWER" in box.get("t", b"") and name in box["t"],
              "%s: no hail from %s on the message line: %r" % (tag, name, box.get("t")))
        NK.key(p, "KeyC", "C: answer the hail")
        p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the viewfinder", 20.0)
        p.wait_ticks(20)
        panel_is(m, p, tag, sy, hi, True, "the HAIL")
        if os.environ.get("RFSHOTS"):
            p.wait_ticks(90)            # (the teletype, 3 characters a frame)
        RF.shot(m, tag, "u1-hail")
        for _ in range(3):
            NK.key(p, "Enter", "Enter: REQUEST DOCKING")
            try:
                p.wait(lambda d: d["mode"] == K["RRMO_DOCK"], "DOCK", 6.0)
                break
            except M.MartyError:
                pass
        check(p.block()["mode"] == K["RRMO_DOCK"], "%s: REQUEST DOCKING gave mode %d, "
              "not DOCK" % (tag, p.block()["mode"]))
        p.wait_ticks(10)
        RF.shot(m, tag, "u2-dock")
        NK.key(p, "Escape", "Esc: leave the dock")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM again", 20.0)
        # N, Tab round, S on up to four kinds
        nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N: the overlay")
        kinds, seen = set(), []
        for _ in range(len(sy["pois"]) + 2):
            sel = nv.sel
            if (sel != 0xFF and sel != hi and len(kinds) < 4
                    and sy["pois"][sel]["kind"] not in kinds):
                kinds.add(sy["pois"][sel]["kind"])
                NK.key(p, "KeyS", "S: a deep scan")
                try:
                    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the deep scan", 10.0)
                    p.wait_ticks(10)
                    panel_is(m, p, tag, sy, sel, False, "the deep SCAN")
                    RF.shot(m, tag, "u3-scan-%s" % sy["pois"][sel]["name"].lower().replace(" ", ""))
                except M.MartyError:
                    check(False, "%s: S on %s opened no viewfinder" % (tag, sy["pois"][sel]["name"]))
                NK.key(p, "Escape", "Esc: the scan down")
                p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
                nv = NK.nav_now(m, p)
                if not nv.flags & N.NVF_OVERLAY:
                    nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N again")
            b = nv.sel
            nv = NK.hold(m, p, "Tab", lambda v, b=b: v.sel != b, "Tab to step on")
            seen.append(nv.sel)
        check(len(set(seen)) >= len(sy["pois"]) - 1 and len(kinds) >= 3,
              "%s: Tab round %s reached %d of %d POIs, %d kinds scanned"
              % (tag, sy["pois"][0]["name"], len(set(seen)), len(sy["pois"]), len(kinds)))
        RF.shot(m, tag, "u4-overlay")
        at = gen_map_jump(m, p, tag, sy)
        keep = NK.SY, NK.DEST           # regulusnavkeys' fight, here: the
        NK.SY = sy                      # gate and this system's first planet
        NK.DEST = next(i for i, q in enumerate(sy["pois"]) if q["kind"] == N.K_PLANET)
        try:
            NK.fight_music(m, p, tag, at)
        finally:
            NK.SY, NK.DEST = keep
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


def gen_map_jump(m, p, tag, sy):
    """M, Down to a POI that is neither the selection nor here, J (Enter on
    VGA), the jump to its end; F9; FLIGHT00.RRC replayed by
    rrnav.play_system - from the record it carries, regenerated and checked
    by rrgal (18.11) - with the map's choice an EVT_SELECT and the replay's
    NAV where the guest's is; the same file with its record doctored is
    refused. -> where NAV is"""
    import subprocess
    import tempfile
    npoi = len(sy["pois"])
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    nv = NK.nav_now(m, p)
    sel = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    downs = 1 if (sel + 1) % npoi != nv.here else 2
    pick = (sel + downs) % npoi
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    for _ in range(downs):
        NK.key(p, "ArrowDown", "Down: the map's choice")
    p.wait_ticks(4)
    RF.shot(m, tag, "u5-map")
    eng = "KeyJ" if tag == "cga" else "Enter"
    NK.key(p, eng, "%s: engage from the map" % eng)
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight", 20.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
            "the map's J to spool", guest=10.0)
    nv = NK.nav_now(m, p)
    check(nv.dest == pick, "%s: the map's J: NAV bound for %d, not the map's choice %d"
          % (tag, nv.dest, pick))
    box = {}

    def done(mm):
        box["nv"] = NK.nav_now(mm, p)
        return box["nv"].mode == N.NM_AREA
    M.until(m, done, "the map's jump to end", guest=120.0)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
    RF.shot(m, tag, "u6-arrived")
    NK.key(p, "F9", "F9: save")
    p.wait_ticks(120)
    d = p.block()
    check(d["err"] == 0, "%s: F9: RRE %d" % (tag, d["err"]))
    with tempfile.TemporaryDirectory() as td:
        img, rrc = os.path.join(td, "b.img"), os.path.join(td, "f.rrc")
        m.pause()
        try:
            m.flush(1, path=img)
        finally:
            m.run()
        r = subprocess.run(["mcopy", "-o", "-i", img, "::FLIGHT00.RRC", rrc],
                           env=dict(os.environ, MTOOLS_SKIP_CHECK="1"),
                           capture_output=True, text=True)
        if not check(r.returncode == 0, "%s: F9 wrote no FLIGHT00.RRC on B: (%s)"
                     % (tag, r.stderr.strip())):
            return box["nv"].here
        data = open(rrc, "rb").read()
    if os.environ.get("RGKEEP"):
        open(os.path.join(os.environ["RGKEEP"], "%s-flight00.rrc" % tag), "wb").write(data)
    h = S.parse_rrc(data)
    evs = []
    try:
        ok, msg, fin = N.play_system(data, events=evs)
    except AssertionError as e:
        ok, msg, fin = False, "rrnav parted: %s" % e, None
    sel_ev = [e for e in evs if e[1] == S.EVT_SELECT]
    check(bytes(h["sysrec"]) == want_record(sy["seed"]),
          "%s: F9's recording carries a record that is not rrgal's for %04X"
          % (tag, sy["seed"]))
    check(ok and sel_ev and sel_ev[-1][2] == bytes([pick]) and fin
          and N.NavView(fin.nav).here == box["nv"].here,
          "%s: F9's flight in %s (%d ticks, %d bytes) replayed by rrnav.play_system: "
          "%s, events %r, here %s (want the map's choice %d as an EVT_SELECT, and "
          "NAV where the guest's is, %d)" % (tag, sy["pois"][0]["name"], h["ticks"],
                                            len(data), msg, evs, fin and N.NavView(fin.nav).here,
                                            pick, box["nv"].here))
    rec = bytearray(h["sysrec"])        # the generator is CHECKED, never
    rec[16 + 6] ^= 1                    # trusted: a doctored record refused
    hd = bytearray(data[:h["head"]])
    hd[h["head"] - len(rec):h["head"]] = rec
    struct.pack_into("<H", hd, 28, S.crc16(bytes(rec)))
    try:
        okr, msgr, _ = N.play_system(bytes(hd) + bytes(h["stream"]))
    except AssertionError as e:
        okr, msgr = False, str(e)
    check(not okr and "GENVER" in msgr, "%s: the recording with its record "
          "doctored was not refused by the host's regeneration: %s" % (tag, msgr))
    print("regulusgen: %s: the map's %s to %d recorded as an EVT_SELECT; F9's "
          "FLIGHT00.RRC (%d ticks, %d bytes, %s's record) replays on the host: %s"
          % (tag, "J" if eng == "KeyJ" else "Enter", pick, h["ticks"], len(data),
             sy["pois"][0]["name"], msg), flush=True)
    return box["nv"].here


USE = (("cga", "os8088_5150_cga_gla"), ("vga", "os8088_xt_vga"))


# =============================================================================
# NEW RUN (the row `regulus-run-new`, REGULUS-SPEC 18.17, Wave G4): the
# title's N, the galaxy's seed, Enter - a run at the galaxy's home node
# =============================================================================

RSEED = 0xC0DE
RTYPED = ("KeyC", "Digit0", "KeyD", "KeyE")


def fly_run(m, p, tag, gseed, cyc):
    """After NEW RUN's Enter on `gseed`: the run's start against
    rrgal.new_run -> NAV's slot segment, or None when there is no flight."""
    d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"])
               and d["bracket"], "the run to start", 40.0)
    if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: NEW RUN's Enter on %04X gave "
                 "mode %d, not SYSTEM" % (tag, gseed, d["mode"])):
        return None
    p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
    p.wait_ticks(4)
    st, nv, d, raw = NK.whole(m, p)
    g, wb, wr = G.new_run(gseed)
    run = K["RRST_RUN"]
    blk = raw[run:run + len(wb)]
    got = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
    k = next((i for i in range(len(wb)) if blk[i] != wb[i]), None)
    check(k is None, "%s: the RUN block after NEW RUN %04X differs from rrgal.new_run "
          "at byte %s (guest %s, rrgal %s)" % (tag, gseed, k,
                                               blk[k:k + 8].hex() if k is not None else "",
                                               wb[k:k + 8].hex() if k is not None else ""))
    k = next((i for i in range(len(wr)) if got[i] != wr[i]), None)
    check(k is None and not any(got[len(wr):]), "%s: RRST_SYS after NEW RUN %04X "
          "differs from the home node's record at byte %s" % (tag, gseed, k))
    sy = G.generate(G.node_context(g, g["home"]))
    hi = next(i for i, q in enumerate(sy["pois"]) if not N.is_body(q))
    scen = raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]]
    sseed = struct.unpack_from("<H", raw, K["RRST_SCEN"] + K["RRSN_SYSSEED"])[0]
    node = raw[run + K["RRRN_NODE"]]
    check(scen & K["RRSNF_RUN"] and scen & K["RRSNF_SYS"] and sseed == gseed
          and node == g["home"] and nv.here == hi and nv.mode == N.NM_AREA
          and st.lkind == N.K_STATION and not st.flags & S.SF_ENEMY,
          "%s: the run's start: scenario %02X seed %04X, run_node %d, NAV here %d "
          "mode %d, the local object kind %d, flags %02X (want RUN|SYS, %04X, node "
          "%d, the home station %d, AREA, a station, no enemy)"
          % (tag, scen, sseed, node, nv.here, nv.mode, st.lkind, st.flags, gseed,
             g["home"], hi))
    RF.shot(m, tag, "r2-run-%04x" % gseed)
    if cyc is not None:
        check(len(cyc) == 1, "%s: the way in made the run %d times (want once: "
              "INIT; the first TICK finds it made, rg_runok)" % (tag, len(cyc)))
        print("regulusgen: %s: NEW RUN %04X (%d nodes, %d attempts; home %s) made at "
              "the door in %s cycles (%s ms of a 4.77 MHz 8088)"
              % (tag, gseed, len(g["nodes"]), g["tries"], g["nodes"][g["home"]]["name"],
                 ", ".join(str(c) for c in cyc),
                 ", ".join("%.1f" % (c * 1000.0 / HZ) for c in cyc)), flush=True)
    print("regulusgen: %s: NEW RUN %04X: the block and %s's record byte for byte, "
          "node %d" % (tag, gseed, g["nodes"][g["home"]]["name"], node), flush=True)
    return p.block()["slots"]["M2"][0]


# =============================================================================
# THE LANE (the row `regulus-lane`, REGULUS-SPEC 18.20, Wave G6)
# =============================================================================

def f9_replay(m, p, tag, nn, want_rec, nv_now):
    """F9; FLIGHT<nn>.RRC off B: replayed by rrnav.play_system -> its events"""
    import subprocess
    import tempfile
    NK.key(p, "F9", "F9: save")
    p.wait_ticks(120)
    d = p.block()
    check(d["err"] == 0, "%s: F9: RRE %d" % (tag, d["err"]))
    with tempfile.TemporaryDirectory() as td:
        img, rrc = os.path.join(td, "b.img"), os.path.join(td, "f.rrc")
        m.pause()
        try:
            m.flush(1, path=img)
        finally:
            m.run()
        r = subprocess.run(["mcopy", "-o", "-i", img, "::FLIGHT%02d.RRC" % nn, rrc],
                           env=dict(os.environ, MTOOLS_SKIP_CHECK="1"),
                           capture_output=True, text=True)
        if not check(r.returncode == 0, "%s: F9 wrote no FLIGHT%02d.RRC (%s)"
                     % (tag, nn, r.stderr.strip())):
            return None
        data = open(rrc, "rb").read()
    if os.environ.get("RGKEEP"):
        open(os.path.join(os.environ["RGKEEP"], "%s-lane%d.rrc" % (tag, nn)), "wb").write(data)
    h = S.parse_rrc(data)
    evs = []
    try:
        ok, msg, fin = N.play_system(data, events=evs)
    except AssertionError as e:
        ok, msg, fin = False, "rrnav parted: %s" % e, None
    parts = b"".join(e[2][1:] for e in evs if e[1] == S.EVT_SYSREC)
    lanes = [e for e in evs if e[1] == S.EVT_LANE]
    fnv = N.NavView(fin.nav) if fin else None
    check(ok and parts == want_rec and fnv and fnv.here == nv_now.here and fnv.mode == nv_now.mode,
          "%s: FLIGHT%02d.RRC (%d ticks, %d bytes, events %r) replayed by "
          "rrnav.play_system: %s; its EVT_SYSREC %s the arrived record; the replay's NAV "
          "here %s mode %s, the guest's %d %d" % (
              tag, nn, h["ticks"], len(data), [(t, i, len(b)) for t, i, b in evs], msg,
              "IS" if parts == want_rec else "is NOT", fnv and fnv.here, fnv and fnv.mode,
              nv_now.here, nv_now.mode))
    print("regulusgen: %s: FLIGHT%02d.RRC: %d ticks, %d bytes, %d EVT_LANE, %d EVT_SYSREC "
          "parts; replayed: %s" % (tag, nn, h["ticks"], len(data), len(lanes),
                                   sum(1 for e in evs if e[1] == S.EVT_SYSREC), msg), flush=True)
    return evs


def lane_one(tag, machine):
    gseed = 0x2A17
    shots = os.environ.get("LANESHOTS")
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
        NK.key(p, "KeyN", "TITLE -> NEW RUN")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        if fly_run(m, p, tag, gseed, None) is None:
            return
        g = G.galaxy(gseed)
        node, seen = g["home"], {g["home"]}
        run = K["RRST_RUN"]
        sn = NK.songs()
        snm = lambda v: NK.songs.inv.get(v, v)          # noqa: E731
        if m.read(NK.snd_ctl(m, p) + K["RRSNC_BE"], 1)[0] == K["RRSNB_SPK"]:
            M.heap_read(m, lambda mm: mm.write(NK.snd_ctl(mm, p) + K["RRSNC_FLAGS"],
                                               bytes([K["RRSNCF_SPKMUS"]])), "SPKMUS")

        def song_is(want, what, guest=20.0):            # (the speaker sounds
            box = {}                                    # the mode's music
                                                        # under SPKMUS, so the
            def ok(mm):                                 # song is there to read)
                box["s"] = NK.song_now(mm, p)
                return box["s"] == want
            try:
                M.until(m, ok, what, guest=guest, poll=0.05)
            except M.MartyError:
                pass
            return box.get("s")
        for k in range(3):
            p.wait_ticks(40)
            nb = g["nodes"][node]["nb"]
            to = next((j for j in nb if j not in seen), nb[0])
            ln = G.lane_len(g, node, to)
            scene = p.block()["segs"]["SCENE"]
            m.write(m.lin(scene, K["RRSL"] + K["RRSL_LANE"]), bytes([to + 1]))
            p.wait(lambda d: d["mode"] == K["RRMO_LANE"], "the lane", 10.0)
            got = song_is(sn["lane"], "the lane's song", guest=3.0)
            check(got == sn["lane"] and p.block()["mode"] == K["RRMO_LANE"],
                  "%s: lane %d: in the lane SND plays %s, not lane (REGULUS-SPEC "
                  "18.20)" % (tag, k + 1, snm(got)))
            RF.shot(m, tag, "l%d-lane" % (k + 1))
            nfr = 0
            if shots and k == 0:
                os.makedirs(shots, exist_ok=True)
                m.pause()                   # (two displayed frames a capture,
                try:                        # guest time stopped while it is taken)
                    while p.block()["mode"] == K["RRMO_LANE"] and nfr < 400:
                        wd, ht, data = m.fbuf(0)
                        M.write_png_rgb(os.path.join(shots, "%s-lane-%03d.png" % (tag, nfr)),
                                        wd, ht, data)
                        nfr += 1
                        m.advance(frames=2)
                finally:
                    m.run()
            got = song_is(sn["arrive"], "the arrival's sting", guest=12.0)
            d = p.block()
            check(got == sn["arrive"] and d["mode"] == K["RRMO_SYSTEM"],
                  "%s: lane %d: at its end SND plays %s in mode %d, not the arrive "
                  "sting in SYSTEM (REGULUS-SPEC 18.20)" % (tag, k + 1, snm(got),
                                                            d["mode"]))
            got = song_is(sn["system"], "the system's song after the sting", guest=8.0)
            check(got == sn["system"], "%s: lane %d: after the arrive sting SND plays "
                  "%s, not system" % (tag, k + 1, snm(got)))
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival", 40.0)
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out's end",
                    guest=20.0)
            st, nv, d, raw = NK.whole(m, p)
            want = G.system_bytes(G.generate(G.node_context(g, to)))
            got = bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + len(want)])
            kk = next((i for i in range(len(want)) if got[i] != want[i]), None)
            check(kk is None, "%s: lane %d (%s -> %s): RRST_SYS differs from the node's record "
                  "at byte %s" % (tag, k + 1, g["nodes"][node]["name"], g["nodes"][to]["name"], kk))
            gname = ("<" + g["nodes"][node]["name"])[:8]
            sy = G.generate(G.node_context(g, to))
            here = sy["pois"][nv.here]["name"] if nv.here != 0xFF else None
            jm = struct.unpack_from("<H", raw, run + K["RRRN_JUMPS"])[0]
            vis = struct.unpack_from("<L", raw, run + K["RRRN_VISITED"])[0]
            check(here == (">" + g["nodes"][node]["name"])[:8] and raw[run + K["RRRN_NODE"]] == to
                  and raw[run + K["RRRN_FROM"]] == node and jm == k + 1 and vis >> to & 1
                  and not nv.flags & N.NVF_OVERLAY,
                  "%s: lane %d arrived: here %r (want the gate %r), run node %d from %d, "
                  "jumps %d, visited %08X, overlay %d"
                  % (tag, k + 1, here, (">" + g["nodes"][node]["name"])[:8],
                     raw[run + K["RRRN_NODE"]], raw[run + K["RRRN_FROM"]], jm, vis,
                     nv.flags & N.NVF_OVERLAY))
            del gname
            RF.shot(m, tag, "l%d-arrived" % (k + 1))
            print("regulusgen: %s: lane %d: %s -> %s, length %d (%d ticks)%s; at the gate %s, "
                  "the record byte for byte" % (tag, k + 1, g["nodes"][node]["name"],
                                                g["nodes"][to]["name"], ln, N.lane_ticks(ln),
                                                ", %d frames kept" % nfr if nfr else "", here),
                  flush=True)
            p.wait_ticks(300)                   # (past the 256th tick a LOST segment
            f9_replay(m, p, tag, k, want, NK.nav_now(m, p))     # waits for)
            seen.add(to)
            node = to
        # combat at an interception, in the system the last lane made
        # (REGULUS-SPEC 14.3, 18.22.2): regulusnavkeys' fight, from the gate
        keep = NK.SY, NK.DEST
        NK.SY = sy
        NK.DEST = next(i for i, q in enumerate(sy["pois"]) if q["kind"] == N.K_PLANET)
        try:
            NK.fight_music(m, p, tag, NK.nav_now(m, p).here)
        finally:
            NK.SY, NK.DEST = keep


def shift_f10(m, p, what):
    m.key("ShiftLeft", down=True, up=False)
    try:
        NK.key(p, "F10", what)
    finally:
        m.key("ShiftLeft", down=False, up=True)


def run_one(tag, machine):
    rs_shl = bss_off("build/rrshl.lst", r"mov word \[sh_rseed\], 2A17h")
    cfg_shl = bss_off("build/rrshl.lst", r"mov word \[sh_ent\], 0200h")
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
        NK.key(p, "KeyN", "TITLE -> NEW RUN")
        p.wait_ticks(2)
        sd0 = struct.unpack("<H", shl_read(m, p, rs_shl, 2))[0]
        pg = shl_read(m, p, cfg_shl + 1, 1)[0]
        check(p.block()["mode"] == K["RRMO_TITLE"] and pg == 2 and sd0 == 0x2A17,
              "%s: N on the title: mode %d, page %d, seed %04X (want TITLE's page 2, "
              "2A17h - 18.17)" % (tag, p.block()["mode"], pg, sd0))
        RF.shot(m, tag, "r0-newrun")
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        nav_seg = fly_run(m, p, tag, 0x2A17, None)
        if nav_seg is None:
            return
        # the debugger's key (18.17 amends 6.2, 16): plain F10 is SAVE NOW's,
        # dropped until G7; Shift+F10 brings DBG in and takes it out
        NK.key(p, "F10", "plain F10")
        p.wait_ticks(6)
        check(p.block()["slots"]["X1"][1] == 0, "%s: plain F10 loaded %r into X1 (it "
              "is reserved for SAVE NOW)" % (tag, p.block()["slots"]["X1"]))
        shift_f10(m, p, "Shift+F10: the debugger in")
        try:
            p.wait(lambda d: d["slots"]["X1"][1] == K["RRM_DBG"], "DBG in X1", 10.0)
        except M.MartyError as e:
            check(False, "%s: Shift+F10: %s" % (tag, e))
        RF.shot(m, tag, "r3-dbg")
        shift_f10(m, p, "Shift+F10: the debugger out")
        try:
            p.wait(lambda d: d["slots"]["X1"][1] == 0, "X1 empty", 10.0)
        except M.MartyError as e:
            check(False, "%s: Shift+F10 again: %s" % (tag, e))
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        p.wait_ticks(2)
        pg = shl_read(m, p, cfg_shl + 1, 1)[0]
        check(pg == 0, "%s: the title after a run shows page %d (want 0)" % (tag, pg))
        NK.key(p, "KeyN", "TITLE -> NEW RUN")
        for k in RTYPED:
            NK.key(p, k, "a hex digit")
        p.wait_ticks(2)
        sd1 = struct.unpack("<H", shl_read(m, p, rs_shl, 2))[0]
        check(sd1 == RSEED, "%s: typed C 0 D E on NEW RUN: the seed is %04X" % (tag, sd1))
        RF.shot(m, tag, "r1-newrun-typed")
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"), "rg_newrun")
        if fly_run(m, p, tag, RSEED, cyc) is None:
            return
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


# =============================================================================
# THE GALAXY MAP (the row `regulus-gal-map`, REGULUS-SPEC 18.19, Wave G5): G
# in a run, the arrows, M and G, and a gate's CHOOSING form: Enter publishes
# the choice (the block's lane, an EVT_LANE in the ring, the note)
# =============================================================================

def scr_read(m, p, off, n):
    def rd(mm):
        seg, mid = p.block()["slots"]["M3"]
        if mid != K["RRM_SCR"]:
            return None
        return bytes(mm.read((seg << 4) + off, n))
    return M.heap_read(m, rd, "SCR's bss")


def scr_cells():
    L = "build/rrscr.lst"
    return dict(gal=bss_off(L, r"mov \[nv_gal\], ah"), sel=bss_off(L, r"mov \[nv_gsel\], al"),
                cho=bss_off(L, r"mov byte \[nv_gcho\], 1"))


def gmap_now(m, p, c):
    """-> (mode, nv_gal, nv_gcho, nv_gsel)"""
    return (p.block()["mode"], scr_read(m, p, c["gal"], 1)[0], scr_read(m, p, c["cho"], 1)[0],
            scr_read(m, p, c["sel"], 1)[0])


def gmap_key(m, p, c, name, what, mode):
    NK.key(p, name, what)
    p.wait(lambda d: d["mode"] == mode, what, 10.0)
    p.wait_ticks(3)
    return gmap_now(m, p, c)


def state_poke(m, p, off, b):
    m.pause()
    try:
        m.write((p.block()["segs"]["STATE"] << 4) + off, bytes(b))
    finally:
        m.run()


def note(m, p):
    seg = p.block()["segs"]["SCENE"]
    return bytes(m.read((seg << 4) + K["RRSI"] + K["RRSI_NOTET"], K["RRSI_NOTEN"]))


GM_ARROWS = (("ArrowRight", "right"), ("ArrowRight", "right"), ("ArrowRight", "right"),
             ("ArrowUp", "up"), ("ArrowDown", "down"), ("ArrowLeft", "left"), ("Tab", "tab"),
             ("ArrowRight", "right"))


def map_one(tag, machine):
    c = scr_cells()
    g = G.galaxy(0x2A17)
    at = g["home"]
    sy = G.generate(G.node_context(g, at))
    gi = next(i for i, q in enumerate(sy["pois"]) if q["kind"] == N.K_GATE)
    MAP, SYSM, DOCK = K["RRMO_MAP"], K["RRMO_SYSTEM"], K["RRMO_DOCK"]
    nf = len(FAILS)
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
        NK.key(p, "KeyN", "TITLE -> NEW RUN")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        if fly_run(m, p, tag, 0x2A17, None) is None:
            return
        # LOOKING: G, the arrows (gmap_step over every node), M, G, Esc
        md, gal, cho, sel = gmap_key(m, p, c, "KeyG", "G: the galaxy map", MAP)
        check(md == MAP and gal == 1 and cho == 0 and sel == at,
              "%s: G in a run: mode %d, nv_gal %d, nv_gcho %d, selection %d (want MAP, 1, 0, "
              "here %d - 18.19)" % (tag, md, gal, cho, sel, at))
        RF.shot(m, tag, "g1-galaxy")
        want = at
        for k, kn in GM_ARROWS:
            want = G.gmap_step(g, at, want, kn, False)
            md, gal, cho, sel = gmap_key(m, p, c, k, kn + " on the map", MAP)
            check(sel == want, "%s: %s on the galaxy map: selection %d, gmap_step %d"
                  % (tag, kn, sel, want))
        RF.shot(m, tag, "g2-galaxy-sel")
        md, gal, cho, sel = gmap_key(m, p, c, "KeyM", "M: the system map", MAP)
        check(gal == 0, "%s: M on the galaxy map: nv_gal %d (want the system map)" % (tag, gal))
        RF.shot(m, tag, "g3-system-map")
        md, gal, cho, sel = gmap_key(m, p, c, "KeyG", "G: the galaxy map again", MAP)
        check(gal == 1 and sel == at, "%s: G on the system map: nv_gal %d, selection %d"
              % (tag, gal, sel))
        md, gal, cho, sel = gmap_key(m, p, c, "KeyG", "G: back to flight", SYSM)
        check(md == SYSM, "%s: G on the galaxy map: mode %d (want SYSTEM)" % (tag, md))
        # TO THE GATE: the system map's J, then L poked near (the offer). The
        # home's dangers are stood down first (RRST_SYS's record with every
        # danger 0, a poke): an interception's draw falls on whatever tick the
        # keys land, and this row is about the map, not the fight
        import copy
        calm = copy.deepcopy(sy)
        calm["danger"] = 0
        for z in calm["zones"]:
            z["danger"] = 0
        cb = G.system_bytes(calm)
        state_poke(m, p, K["RRST_SYS"], cb)
        M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
                == N.NM_AREA, "the drive to charge", guest=20.0)
        nv = NK.nav_now(m, p)
        s0 = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
        NK.key(p, "KeyM", "M: the system map")
        p.wait(lambda d: d["mode"] == MAP, "the map", 20.0)
        p.wait_ticks(4)
        for _ in range((gi - s0) % len(sy["pois"])):
            NK.key(p, "ArrowDown", "Down: toward the gate")
        p.wait_ticks(4)
        NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage to the gate")
        p.wait(lambda d: d["mode"] in (SYSM, K["RRMO_JUMP"]), "back to flight", 20.0)
        M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
                "the map's J to spool", guest=10.0)
        check(NK.nav_now(m, p).dest == gi, "%s: the system map's J: NAV bound for %d, not "
              "the gate %d" % (tag, NK.nav_now(m, p).dest, gi))
        box = {}

        def there(mm):
            box["nv"] = NK.nav_now(mm, p)
            return box["nv"].mode == N.NM_AREA and box["nv"].here == gi
        try:
            M.until(m, there, "the jump to the gate", guest=120.0)
        except M.MartyError:
            RF.shot(m, tag, "gx-nojump")
            raise M.MartyError("the jump to the gate %d: NAV mode %d here %d dest %d flags %02X"
                               % (gi, box["nv"].mode, box["nv"].here, box["nv"].dest,
                                  box["nv"].flags))
        p.wait(lambda d: d["mode"] == SYSM, "SYSTEM at the gate", 20.0)
        p.wait_ticks(10)

        def slow(mm):
            def rd(m2):
                seg = p.block()["segs"]["STATE"]
                return struct.unpack("<h", bytes(m2.read((seg << 4) + S.offs_of("pspeed"), 2)))[0]
            return abs(M.heap_read(mm, rd, "pspeed")) < 256
        m.key("KeyZ", down=True, up=False)      # Z held: the throttle down (an offer
        try:                                    # wants under DOCK_SPEED)
            M.until(m, slow, "the ship slowed", guest=30.0, poll=0.05)
        finally:
            m.key("KeyZ", down=False, up=True)
        p.wait_ticks(4)
        pos = (40, -20, 450)
        lr = S.rlen(*pos)
        st, nv, d, raw = NK.whole(m, p)
        lb = struct.unpack_from("<H", raw, S.offs_of("L") + 9)[0]
        state_poke(m, p, S.offs_of("L"), struct.pack("<BhBhBhHH", 0, pos[0], 0, pos[1], 0,
                                                    pos[2], lb, lr))
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).flags & N.NVF_OFFER, "the gate's offer",
                    guest=6.0)
        except M.MartyError:
            st, nv, d, raw = NK.whole(m, p)
            RF.shot(m, tag, "gx-nooffer")
            raise M.MartyError("no offer at the gate: NAV flags %02X here %d mode %d, lkind %d "
                               "lrange %d pspeed %d L %r" % (nv.flags, nv.here, nv.mode, st.lkind,
                                                            st.lrange, st.pspeed, st.L))
        # CHOOSING: the offer's Enter
        m.key("Enter", down=True, up=False)     # HELD: NAV samples the key map
        try:                                    # once a frame (a tap can miss it)
            p.wait(lambda d: d["mode"] == DOCK, "the choosing form", 6.0)
        finally:
            m.key("Enter", down=False, up=True)
        p.wait_ticks(4)
        md, gal, cho, sel = gmap_now(m, p, c)
        w0 = G.gmap_start(g, at, True, sy["pois"][gi]["name"])
        check(md == DOCK and cho == 1 and sel == w0,
              "%s: the gate's Enter: mode %d, nv_gcho %d, selection %d (want DOCK, the "
              "choosing form, gmap_start %d: the node %s leads to)"
              % (tag, md, cho, sel, w0, sy["pois"][gi]["name"]))
        RF.shot(m, tag, "g4-choosing")
        want = sel
        for k, kn in GM_ARROWS:
            want = G.gmap_step(g, at, want, kn, True)
            md, gal, cho, sel = gmap_key(m, p, c, k, kn + " choosing", DOCK)
            check(sel == want and want in g["nodes"][at]["nb"], "%s: %s choosing: selection "
                  "%d, gmap_step %d (a neighbour of %d)" % (tag, kn, sel, want, at))
        RF.shot(m, tag, "g5-choosing-sel")
        # ESC STAYS: SYSTEM, no choice published
        md, gal, cho, sel = gmap_key(m, p, c, "Escape", "Esc: stay", SYSM)
        p.wait_ticks(4)
        check(md == SYSM and NK.nav_now(m, p).lane == 0xFF and scr_link(m, p) == 0,
              "%s: Esc on the choosing form: mode %d, lane %d (want SYSTEM, none)"
              % (tag, md, NK.nav_now(m, p).lane))
        # THE RING: the gate FACES ALONG ITS BEARING (RR_SIMVER 19, 18.22):
        # NAV's lfc, lfs are rrnav.local_facing's; W turned so that facing's
        # way through is the nose, L 900 hu ahead and 140 OFF the axis
        # (inside the turned aperture only - the unturned test bumps there:
        # regulusprops' turned pass), A held: the aperture's EV2_GATE opens
        # the choosing form
        import rrnavbench as NB
        st, nv, d, raw = NK.whole(m, p)
        fw = N.local_facing(sy["pois"][gi], True)
        check((st.lfc, st.lfs) == fw and fw != (0, 0),
              "%s: at the gate %s NAV's facing (lfc, lfs) is (%d, %d), not its bearing's %r "
              "(18.22)" % (tag, sy["pois"][gi]["name"], st.lfc, st.lfs, fw))
        GW, GL = NB.gate_w(*fw), NB.GATE_LT
        m.pause()
        try:
            sa = p.block()["segs"]["STATE"] << 4
            m.write(sa + S.offs_of("WX"), struct.pack("<9h", *(GW[0] + GW[1] + GW[2])))
            m.write(sa + S.offs_of("L"), struct.pack("<BhBhBh", 0, GL[0], 0, GL[1], 0, GL[2]))
            m.write(sa + S.offs_of("L") + 11, struct.pack("<H", S.rlen(*GL)))
        finally:
            m.run()
        m.key("KeyA", down=True, up=False)
        try:
            p.wait(lambda d: d["mode"] == DOCK, "the ring's choosing form", 30.0)
        finally:
            m.key("KeyA", down=False, up=True)
        p.wait_ticks(4)
        md, gal, cho, sel = gmap_now(m, p, c)
        check(md == DOCK and cho == 1 and sel == w0,
              "%s: through the ring: mode %d, nv_gcho %d, selection %d (want DOCK, the "
              "choosing form, %d)" % (tag, md, cho, sel, w0))
        RF.shot(m, tag, "g5b-ring")
        want = sel
        for k, kn in GM_ARROWS[:1]:
            want = G.gmap_step(g, at, want, kn, True)
            md, gal, cho, sel = gmap_key(m, p, c, k, kn + " choosing", DOCK)
            check(sel == want, "%s: %s after the ring: selection %d, gmap_step %d"
                  % (tag, kn, sel, want))
        n0 = struct.unpack_from("<H", NK.whole(m, p)[3], K["RRST_REC"] + K["RRSR_N"])[0]
        NK.key(p, "Enter", "Enter: GO")
        # GO FLIES THE LANE (G6, 18.20): the link taken by NAV's next tick,
        # the block's lane and llen, EVT_LANE (0, 80h | llen, node) in the
        # ring, the mode row LANE; then the arrival at the chosen node
        LANE = K["RRMO_LANE"]
        p.wait(lambda d: d["mode"] == LANE, "the lane after GO", 10.0)
        st, nv, d, raw = NK.whole(m, p)
        rec = K["RRST_REC"]
        n1 = struct.unpack_from("<H", raw, rec + K["RRSR_N"])[0]
        evs = [bytes(raw[rec + K["RRSR_DATA"] + 3 * i:rec + K["RRSR_DATA"] + 3 * i + 3])
               for i in range(n0, n1)]
        link = scr_link(m, p)
        ln = G.lane_len(g, at, want)
        check(nv.lane == want and nv.llen == ln and nv.mode == N.NM_LANE
              and bytes([0, 0x80 | ln, want]) in evs and link == 0,
              "%s: GO on %d: NAV mode %d, the block's lane %d llen %d, the ring's new records "
              "%r, the link %d (want NM_LANE, lane %d, llen %d, a record (0, 80h | %d, %d), "
              "the link taken)" % (tag, want, nv.mode, nv.lane, nv.llen, evs, link, want, ln,
                                   ln, want))
        RF.shot(m, tag, "g6-go-lane")
        p.wait(lambda d: d["mode"] == SYSM, "the arrival", 40.0)
        M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out's end",
                guest=20.0)
        st, nv, d, raw = NK.whole(m, p)
        run = K["RRST_RUN"]
        jm = struct.unpack_from("<H", raw, run + K["RRRN_JUMPS"])[0]
        vis = struct.unpack_from("<L", raw, run + K["RRRN_VISITED"])[0]
        check(raw[run + K["RRRN_NODE"]] == want and raw[run + K["RRRN_FROM"]] == at
              and jm == 1 and vis >> want & 1 and vis >> at & 1 and nv.lane == 0xFF,
              "%s: arrived at %d: the RUN block's node %d from %d, jumps %d, visited %08X, "
              "lane %d (want node %d from %d, 1 jump, both visited, lane FFh)"
              % (tag, want, raw[run + K["RRRN_NODE"]], raw[run + K["RRRN_FROM"]], jm, vis,
                 nv.lane, want, at))
        # THE MAP AFTER: G opens on the new node (here), the old one visited
        md, gal, cho, sel = gmap_key(m, p, c, "KeyG", "G after the lane", MAP)
        check(md == MAP and gal == 1 and sel == want,
              "%s: G after the lane: mode %d, nv_gal %d, selection %d (want MAP, the new "
              "here %d)" % (tag, md, gal, sel, want))
        RF.shot(m, tag, "g7-map-after")
        md, gal, cho, sel = gmap_key(m, p, c, "KeyG", "G: back to flight", SYSM)
        if len(FAILS) == nf:
            print("regulusgen: %s: the galaxy map by G (%d steps equal gmap_step), the gate %s's "
                  "choosing form at %d, GO on %d: the lane (EVT_LANE, length %d), the arrival, "
                  "the RUN block, the map's here" % (
                      tag, len(GM_ARROWS), sy["pois"][gi]["name"], w0, want, ln), flush=True)
        # OUTSIDE A RUN: SETUP's SYS 1234, G refused with NO GALAXY CHART
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        for _ in range(2):
            NK.key(p, "ArrowRight", "the area choice")
        NK.key(p, "Enter", "SETUP -> fly SYS 1234")
        p.wait(lambda d: d["mode"] == SYSM and d["slots"]["M2"][1] == K["RRM_NAV"],
               "SYS 1234's flight", 40.0)
        p.wait_ticks(10)
        NK.key(p, "KeyG", "G outside a run")
        try:
            M.until(m, lambda mm: b"NO GALAXY CHART" in note(mm, p), "the refusal", guest=4.0)
        except M.MartyError:
            pass
        check(p.block()["mode"] == SYSM and b"NO GALAXY CHART" in note(m, p),
              "%s: G in SETUP's SYS flight: mode %d, the note %r (want SYSTEM and NO "
              "GALAXY CHART)" % (tag, p.block()["mode"], note(m, p)))
        RF.shot(m, tag, "g7-nochart")
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


def scr_link(m, p):
    seg = p.block()["segs"]["SCENE"]
    return m.read((seg << 4) + K["RRSL"] + K["RRSL_LANE"], 1)[0]


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    args = sys.argv[1:]
    if args and args[0] == "run":       # the row regulus-run-new
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    run_one(tag, machine)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: run ok (%s)" % ", ".join(only))
        return
    if args and args[0] == "lane":      # the row regulus-lane
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    lane_one(tag, machine)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: lane ok (%s)" % ", ".join(only))
        return
    if args and args[0] == "map":       # the row regulus-gal-map
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    map_one(tag, machine)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: map ok (%s)" % ", ".join(only))
        return
    if args and args[0] == "use":       # the row regulus-gen-replay
        only = args[1:] or [t for t, _ in USE]
        for tag, machine in USE:
            if tag in only:
                try:
                    use(tag, machine)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: use ok (%s)" % ", ".join(only))
        return
    only = args or [t for t, _ in MACHINES]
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
