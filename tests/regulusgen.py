#!/usr/bin/env python3
"""regulusgen - Regulus Run's GENERATED SYSTEM by keys, on the emulated 5150
with CGA and Hercules and the XT with VGA, the game on its own clock
(REGULUS-SPEC 18.10, 18.3, docs/REGULUS-SPEC.md; the row `regulus-gen-setup`).

For each machine: boot, open B:/REGULUS.O88, and from then on only keys -

  1. Enter at the window (the door, TITLE), Enter (SETUP), Down, Down (the
     SYSTEM row), Right: the row on the generated system (value 1, after
     REGULUS: 18.26.5), SHL's seed 1234h (18.10's start, read out of SHL's
     bss);
  2. R: a new seed (off the tick counter: not 1234h); then 1 F 8 D typed
     (lower case, as a key press makes them): the seed 1F8Dh, a digit
     shifted in a press - 1F8Dh is one of tier 1's (SETUP's context)
     deepest refusal seeds under GENVER 9, five attempts, so the guest's generation runs its
     costliest path here;
  3. Enter: mode SYSTEM, NAV in M2; RRST_SYS read at a frame's end is
     `rrgal.py emit 1F8D` byte for byte, and the flight is SETUP's SKIRMISH
     (REGULUS-SPEC 18.26.5, 2026-12-11): RRSNF_SKIRM, NAV in open space
     (here FFh) at `rrnav.skirm_place` of the scenario's seed, no local
     object, the ENEMY row's ship present (FSF_SYS | FSF_SKIRM | FSF_ENEMY);
     `use`, `forms` and `map` poke the station flight instead
     (regulusnavkeys.station_flight: the home station, no enemy);
  4. the GENERATION'S CYCLES at the door: MartyPC's cycle counter at NAV's
     rg_gen and at its return, every time it runs on the way in (INIT; the
     first TICK finds the record made and does not make it again) - printed
     in cycles and ms of a 4.77 MHz 8088 - for 1F8Dh and for 1234h typed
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

`map` is the row `regulus-gal-map` (REGULUS-SPEC 18.19, Wave G5; 18.25.1):
NEW RUN 2A17 by keys, G's GALAXY MAP and its steps against rrgal.gmap_step
(Enter on it starts nothing), the gate's page by the offer
(rrgal.gate_dock_text), its RING the gate's own lane at once (the block's
lane, an EVT_LANE in the ring), the arrival at the gate behind, straight
on staying, turned round home - on the first adapter every gate of VATIS
out and back - and G outside a run refused.

    python3 tests/regulusgen.py map [cga] [herc] [vga]

`lane` is the row `regulus-lane` (REGULUS-SPEC 18.20, Wave G6): NEW RUN
2A17h by keys, then THREE LANES through the door (the host writes
RRSL_LANE, the destination + 1, into the link - G5's form is to come):
each a tunnel, the mode row LANE, and an arrival at the destination's gate
with RRST_SYS that node's record byte for byte (made in slices over the
lane; its known SITES appended by the entry, REGULUS-SPEC 22.9, and the
run's site table rrsite.enter's), the RUN block moved, NAV in a drop-out then AREA at the gate named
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
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
MACHINES = (("cga", "os8088_5150_cga_gla"), ("herc", "os8088_5150_herc_gla"),
            ("vga", "os8088_xt_vga"))
SEED = 0x1F8D           # (GENVER 9: tier 1's five-attempt seed, t_regulus_genmod)
TYPED = ("Digit1", "KeyF", "Digit8", "KeyD")
FAILS = []
NK.FAILS = FAILS                # (regulusnavkeys' checks - the fight's music in
                                # `use` and `lane` - count as this row's: they
                                # printed FAIL and were not counted before)
HZ = 4772727.0



def enc_pkey():
    """(REGULUS-SPEC 23.19.10) the build's ENC_PKEY, off rrencdir.inc"""
    for ln in open(os.path.join(ROOT, "build", "rrgen", "rrencdir.inc")):
        x = re.match(r"ENC_PKEY\s+equ\s+0([0-9A-F]{4})h", ln)
        if x:
            return int(x.group(1), 16)
    raise AssertionError("no ENC_PKEY in rrencdir.inc")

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


def gen_cycles(m, p, nav_seg, go, label="rg_gen", order=None):
    """Breakpoints at rg_gen (or `label`: rg_newrun, rg_cont) and at its
    return in nv_reinit (NAV's slot, `nav_seg`), `go()` run; every generation
    until NAV ticks in AREA -> [cycles, ...]. With `order` (a list), a third
    at the spine's rr_video - the mode set and VID's cockpit - and `order`
    gets "gen" and "video" in the order they were reached (18.17: the
    generation first, the page still up)"""
    at = label_off("build/rrnav.lst", label)
    if label == "rg_gen":               # (nv_reinit's: `call bx`, rg_gen or
        ret = [o for o in lst_offs("build/rrnav.lst", r"call bx\b")][-1] + 2   # rg_genr,
    else:                               # 18.26.5)
        ret = [o for o in lst_offs("build/rrnav.lst", r"call %s\b" % label)][-1] + 3   # (nv_reinit's:
                                        # the first is SELFTEST's door)
    out = []
    if os.environ.get("RGDEBUG"):
        print("regulusgen: bps at %04X:%04X and :%04X" % (nav_seg, at, ret), flush=True)
    bps = [{"type": "execseg", "seg": nav_seg, "off": at},
           {"type": "execseg", "seg": nav_seg, "off": ret}]
    if order is not None:
        vseg, voff = p.block()["spine"], _maps()[0]["rr_video"]
        bps.append({"type": "execseg", "seg": vseg, "off": voff})
    m.breakpoints(bps)
    try:
        go()
        t0 = None
        for _ in range(8):
            try:
                M.until(m, lambda mm: mm.stopped(), "a generation", guest=6.0)
            except M.MartyError:
                break
            cy = int(m.status()["cycles"])
            if order is not None:
                r = m.regs()
                if (r["cs"], r["ip"]) == (vseg, voff):
                    order.append("video")
                    m.run()
                    continue
                if t0 is None:
                    order.append("gen")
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


def leave_q(p, what="the flight: LEAVE?"):
    """A RUN's Esc asks LEAVE? Y/N with the flight PAUSED (REGULUS-SPEC
    19.12.2): pressed, and the pause waited for (on the FRAMES - a paused
    flight's tick counter stands still)"""
    NK.key(p, "Escape", what)
    return p.wait(lambda d: d["paused"] or d["mode"] in (K["RRMO_TITLE"], K["RRMO_SETUP"]),
                  "LEAVE? (paused)", 20.0)


def to_title(p):
    """Out of a RUN's flight: Esc asks LEAVE?, a second Esc saves the run and
    goes to the TITLE (REGULUS-SPEC 18.22, 19.12.2); a flight that is not a
    run's goes to SETUP at once, and a second Esc to the title."""
    d = leave_q(p, "the flight -> LEAVE? or SETUP")
    if d["paused"] and d["mode"] not in (K["RRMO_TITLE"], K["RRMO_SETUP"]):
        NK.key(p, "Escape", "LEAVE? a second Esc: yes -> TITLE")
    d = p.wait(lambda d: d["mode"] in (K["RRMO_TITLE"], K["RRMO_SETUP"]), "TITLE", 20.0)
    if d["mode"] == K["RRMO_SETUP"]:
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)


def fly(m, p, tag, seed, cyc, skirm=False):
    """After SETUP's Enter on SYS `seed` (`skirm`: REGULUS-SPEC 18.26.5's
    SKIRMISH - the player in open space at rrnav.skirm_place of the
    scenario's seed, the ENEMY row's ship present, FSF_SKIRM) or the station
    flight NK.station_flight poked (at the home station, no enemy): the
    flight's start checked against rrgal -> NAV's slot segment, or None when
    there is no flight."""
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
    if skirm:
        fseed = struct.unpack_from("<H", raw, K["RRST_SCEN"] + K["RRSN_SEED"])[0]
        want_p = list(N.skirm_place(sy, fseed))
        check(scen & K["RRSNF_GEN"] and scen & K["RRSNF_SYS"] and scen & K["RRSNF_SKIRM"]
              and sseed == seed and nv.here == 0xFF and list(nv.P) == want_p
              and st.flags & (S.SF_SYS | S.SF_SKIRM | S.SF_ENEMY) == S.SF_SYS | S.SF_SKIRM
              | S.SF_ENEMY and not st.flags & S.SF_CIVIL and not st.lkind,
              "%s: the generated system's SKIRMISH: scenario %02X seed %04X, NAV here %d "
              "P %r, flags %02X, the local object kind %d (want GEN|SYS|SKIRM, %04X, "
              "open space FFh at rrnav.skirm_place %r, SYS|SKIRM|ENEMY, none - "
              "REGULUS-SPEC 18.26.5)" % (tag, scen, sseed, nv.here, list(nv.P), st.flags,
                                        st.lkind, seed, want_p))
        RF.shot(m, tag, "g2-skirm-%04x" % seed)
    else:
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
    ar_shl = bss_off("build/rrshl.lst", r"mov \[sh_ar\], ax ")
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
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        NK.key(p, "ArrowRight", "the SYSTEM row: the generated system")
        p.wait_ticks(2)
        ar = shl_read(m, p, ar_shl, 1)[0]
        sd0 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(ar == 1 and sd0 == 0x1234,
              "%s: SETUP's SYSTEM row after Right from REGULUS: value %d, "
              "seed %04X (want the generated system, 1, and 1234h - 18.26.5)"
              % (tag, ar, sd0))
        RF.shot(m, tag, "g0-setup-sys")
        # the first flight: 1234h as SETUP starts it (KATAKOS since GENVER 9)
        NK.key(p, "Enter", "SETUP -> fly SYS 1234")     # (a skirmish: 18.26.5)
        nav_seg = fly(m, p, tag, 0x1234, None, skirm=True)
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
        check(sd2 == SEED, "%s: typed 1 F 8 D after R (%04X): the seed is %04X, "
              "not 1F8D" % (tag, sd1, sd2))
        RF.shot(m, tag, "g1-setup-typed")
        # the second: 1F8Dh, its generation's cycles measured (NAV's slot is
        # where the first flight loaded it)
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"))
        if fly(m, p, tag, SEED, cyc, skirm=True) is None:
            return
        to_setup(p)
        # the third: 1234h typed back (a typical seed's generation measured)
        for k in ("Digit1", "Digit2", "Digit3", "Digit4"):
            NK.key(p, k, "a hex digit")
        p.wait_ticks(2)
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"))
        if fly(m, p, tag, 0x1234, cyc, skirm=True) is None:
            return
        to_setup(p)
        for k in TYPED:
            NK.key(p, k, "a hex digit")
        p.wait_ticks(3)
        ar = shl_read(m, p, ar_shl, 1)[0]
        sd3 = struct.unpack("<H", shl_read(m, p, rng_shl, 2))[0]
        check(ar == 1 and sd3 == SEED, "%s: back in SETUP the row "
              "is %d, the seed %04X (want the generated system and 1F8D kept)" % (tag, ar, sd3))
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
    t, f, para = G.parse_entry(G.entry_for(sy, i, hail=hail))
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
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        NK.key(p, "ArrowRight", "the SYSTEM row: the generated system")
        if seed != 0x1234:
            for c in "%04X" % seed:
                NK.key(p, ("Digit" + c) if c.isdigit() else ("Key" + c), "a hex digit")
        NK.station_flight(m, p, seed)   # (SETUP's Enter is a skirmish: 18.26.5)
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
                NK.key(p, "KeyX", "X: a deep scan")
                try:
                    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the deep scan", 10.0)
                    p.wait_ticks(10)
                    # S scans the selection AS IT STANDS when S is taken
                    # (17.12.2). Untabbed, the selection is NAV's rule (the
                    # POI nearest the nose, re-chosen every tick), and the
                    # ship still drifts off the dock it left: between the
                    # read above and the S it can move on (KAVEDUS ->
                    # MARILIS, seen 2026-12-07). The viewfinder stops NAV's
                    # tick (mode PANEL), so the selection read now is the
                    # one S scanned - the panel is held to THAT.
                    now = NK.nav_now(m, p).sel
                    if now != sel and check(now != 0xFF, "%s: S opened a deep "
                                            "scan with no selection" % tag):
                        print("regulusgen: %s: the selection moved to %s before S "
                              "(NAV's nose rule)" % (tag, sy["pois"][now]["name"]))
                        sel = now
                        kinds.add(sy["pois"][sel]["kind"])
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


# THE FORMS (REGULUS-SPEC 17.1.1, GENVER 5; the row `regulus-forms`): SYS
# 10DEh, tier 1 - its star RITIS a BLACK HOLE, the planet SADOR a MOON
# SYSTEM, the comet THE TAIL (rrgal at GENVER 9; asserted below, so a moved
# table says so here). It was 10A0h, whose star is a PULSAR: since 21.10
# (GENVER 6) a pulsar's system JAMS every scan (nv_jammed, RF_SCANJAM), so
# S there opens no panel at all and the row timed out on its first form -
# the seed moved, not the check, and an unjammed system is now asserted
# below too - and the jam itself, by a poked PULSAR byte, after the forms'
# scans. Then 10C2h, until rrgal's draws moved again (2026-12-09, by
# GENVER 9 at the latest) and left its star formless: the seed moved again.
FORMSEED = 0x10DE


def forms_one(tag, machine, seed=FORMSEED):
    """SYS `seed` by keys: the record byte for byte (every POI's byte 15, its
    FORM, the generator's 18.4.1 step 10b); S on every POI with a form - the panel's
    KIND the form's (NAV's KIND code, list 7) and the rest rrgal's; then the
    map's jump to the first planet with a form, and the destination's disc
    drawn as its TEMPLATE: RRSC_BD's kind the form, RRSB_VARIANT 0."""
    sy = G.generate(G.context(seed))
    forms = [i for i, q in enumerate(sy["pois"]) if q.get("form")]
    fk = [sy["pois"][i]["kind"] for i in forms]
    if not check(N.K_SUN in fk and N.K_PLANET in fk, "%s: SYS %04X has forms %r: want a "
                 "star's and a planet's (rrgal moved: pick another FORMSEED)" % (tag, seed, forms)):
        return
    if not check(not G.scans_jammed(sy), "%s: SYS %04X's star is a PULSAR: its scans are "
                 "JAMMED (21.10; pick another FORMSEED)" % (tag, seed)):
        return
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
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        NK.key(p, "ArrowRight", "the SYSTEM row: the generated system")
        for c in "%04X" % seed:
            NK.key(p, ("Digit" + c) if c.isdigit() else ("Key" + c), "a hex digit")
        NK.station_flight(m, p, seed)   # (SETUP's Enter is a skirmish: 18.26.5)
        if fly(m, p, tag, seed, None) is None:
            return
        RF.shot(m, tag, "f0-home")
        M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
                == N.NM_AREA, "the drive to charge", guest=20.0)
        npoi = len(sy["pois"])
        nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N: the overlay")
        for i in forms:
            for _ in range(npoi + 2):
                if nv.sel == i:
                    break
                b = nv.sel
                nv = NK.hold(m, p, "Tab", lambda v, b=b: v.sel != b, "Tab to step on")
            if not check(nv.sel == i, "%s: Tab never reached %s" % (tag, sy["pois"][i]["name"])):
                continue
            NK.key(p, "KeyX", "X: a deep scan")
            p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the deep scan", 10.0)
            p.wait_ticks(10)
            now = NK.nav_now(m, p).sel
            if check(now == i, "%s: S scanned %d, not the form %d" % (tag, now, i)):
                if panel_is(m, p, tag, sy, i, False, "the FORM's scan"):
                    want = G.KIND_WORDS[G.kind_word(sy["pois"][i])]
                    check(any(v == want for _, v in panel(m, p)[2]),
                          "%s: %s's panel has no KIND %s" % (tag, sy["pois"][i]["name"], want))
            RF.shot(m, tag, "f1-scan-%d" % i)
            NK.key(p, "Escape", "Esc: the scan down")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
            nv = NK.nav_now(m, p)
            if not nv.flags & N.NVF_OVERLAY:
                nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N again")
        # THE JAM (21.10), the guest's half: the star's form byte made a
        # PULSAR's for a moment (nv_jammed reads only RRST_SYS POI 0's byte
        # 15), X on the same selection must open NO panel and post the
        # refusal SCAN JAMMED: PULSAR - then the byte back. (rrgal's half,
        # scans_jammed against nv_jammed, is t_regulus_galmap's.)
        jb = K["RRST_SYS"] + 16 + 15
        st0 = p.block()["segs"]["STATE"]
        b15 = m.read((st0 << 4) + jb, 1)[0]
        state_poke(m, p, jb, [(b15 & 0xF0) | K["RRBD_PULSAR"]])
        try:
            NK.key(p, "KeyX", "X under a pulsar: refused")
            jam = b"SCAN JAMMED"
            try:
                M.until(m, lambda mm: jam in note(mm, p), "the jam's note", guest=4.0)
            except M.MartyError:
                pass
            p.wait_ticks(6)
            check(jam in note(m, p) and p.block()["mode"] == K["RRMO_SYSTEM"],
                  "%s: X in a PULSAR's system: mode %d, note %r (want SYSTEM, no panel, "
                  "and SCAN JAMMED: PULSAR - 21.10)" % (tag, p.block()["mode"], note(m, p)))
        finally:
            state_poke(m, p, jb, [b15])
        if p.block()["mode"] == K["RRMO_PANEL"]:
            NK.key(p, "Escape", "Esc: a scan the jam let through")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        nv = NK.nav_now(m, p)
        if not nv.flags & N.NVF_OVERLAY:
            nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N again")
        # the map's jump to the first planet with a form: its disc a TEMPLATE.
        # CALM first (a poke: every danger 0). The jump DEPOT -> ROGAR crossed
        # 10C2h's zones of danger 48 and 12 (the seed before 10DEh), and each decision point draws
        # from FS_seed, which every tick before the J has stepped - so whether
        # it is INTERCEPTED depends on the tick the keys land on. It was, 1
        # run in 5 on VGA (2026-12-08: NAV AREA in open space, here FFh, jt
        # 128/219, the note INTERCEPTED, RRSC_BD's kind 0 for the 120 s): the
        # game right and this row not about interceptions (regulusnavkeys'
        # is). The record's byte-for-byte check was made above.
        calm(m, p, sy)
        dest = next(i for i in forms if sy["pois"][i]["kind"] == N.K_PLANET)
        form = sy["pois"][dest]["form"]
        nv = NK.nav_now(m, p)
        here = nv.here
        sel = nv.sel if nv.sel != 0xFF else (here if here != 0xFF else 0)
        # the map lists EVERY POI, here's too (nv_kmap's Down: the next
        # index, wrapping); this counted round here, which 10A0h's walk never
        # crossed and 10C2h's does (HALLOW -> ROGAR passes DEPOT)
        downs = (dest - sel) % npoi
        NK.key(p, "KeyM", "M: the map")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
        p.wait_ticks(4)
        for _ in range(downs):
            NK.key(p, "ArrowDown", "Down: the map's choice")
        p.wait_ticks(4)
        NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage from the map")
        p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight", 20.0)
        M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
                "the map's J to spool", guest=10.0)
        check(NK.nav_now(m, p).dest == dest, "%s: the map's J bound for %d, not the form %d"
              % (tag, NK.nav_now(m, p).dest, dest))
        sc = p.block()["segs"]["SCENE"]
        box = {}

        def drawn(mm):
            b = bytes(mm.read((sc << 4) + K["RRSC_BD"], 8))
            box["b"] = b
            return b[K["RRSB_KIND"]] == form
        try:
            M.until(m, drawn, "the destination's disc a %s" % G.KIND_WORDS[(form & 15) + G.KIND_FORM0], guest=120.0)
        except M.MartyError:
            pass
        b = box.get("b", b"\0" * 8)
        if b[K["RRSB_KIND"]] != form:
            nv, d = NK.nav_now(m, p), p.block()
            print("regulusgen: %s: (the jump's state: mode %d, paused %r, ticks %r; NAV mode %d "
                  "flags %02X dest %d here %d jt %d/%d; note %r)"
                  % (tag, d["mode"], d.get("paused"), d.get("ticks"), nv.mode, nv.flags, nv.dest,
                     nv.here, nv.jt, nv.jn, note(m, p)), flush=True)
        if check(b[K["RRSB_KIND"]] == form and b[K["RRSB_VARIANT"]] == 0
                 and (b[K["RRSB_NIGHTX"]], b[K["RRSB_NIGHTY"]]) != (0, 0),
                 "%s: the jump to %s drew RRSC_BD %s (want kind %d, variant 0, a night)"
                 % (tag, sy["pois"][dest]["name"], b.hex(), form)):
            print("regulusgen: %s: the jump to %s drew its form %d (%s), night %d,%d"
                  % (tag, sy["pois"][dest]["name"], form, G.KIND_WORDS[(form & 15) + G.KIND_FORM0],
                     struct.unpack("b", b[K["RRSB_NIGHTX"]:K["RRSB_NIGHTX"] + 1])[0],
                     struct.unpack("b", b[K["RRSB_NIGHTY"]:K["RRSB_NIGHTY"] + 1])[0]), flush=True)
        # THE DEFAULT BY PROCESSOR (5.3, 2026-12-08): MartyPC is an 8088
        # (OSAPI_CPU_INFO's CPU_8086) and the game disk has no REGULUS.CFG,
        # so the door made FAST BACKDROPS ON - the record's byte. THE SUBJECT
        # FULL (11.7.2, the owner's "zoom in as full"): the jump's DESTINATION
        # is drawn FULL all the same, no enemy present - the packet's
        # RRSF_FACET CLEAR while its form is the backdrop. (Polled: NAV writes
        # the head with the option's flag and clears it a few instructions
        # later, so one read can land between the two)
        o = p.spine_read(K["RR_OPT_OFF"], K["RRO_SIZE"])

        def zoom(mm):
            h_ = bytes(mm.read((sc << 4), 1)) + bytes(mm.read((sc << 4) + K["RRSC_BD"], 1))
            box["fl"] = h_[0]
            return h_[1] == form and not h_[0] & K["RRSF_FACET"]
        try:
            M.until(m, zoom, "the destination FULL", guest=10.0)
        except M.MartyError:
            pass
        fl = box.get("fl", 0xFF)
        check(o[K["RRO_FACET"]] == 1 and o[K["RRO_DEFS"]] == 0 and not fl & K["RRSF_FACET"],
              "%s: an 8088 with no options file: RRO_FACET %d (want 1), RRO_DEFS %d; the "
              "jump's destination drawn FULL: the packet's RRSF_FACET %s (want clear: "
              "11.7.2; flags %02X, mode %d)" % (tag, o[K["RRO_FACET"]], o[K["RRO_DEFS"]],
                                               bool(fl & K["RRSF_FACET"]), fl, p.block()["mode"]))
        # ...and INTERLACE ON on every adapter (5.3, the same day's later
        # default): the record's byte and the packet's RRSF_ILACE
        check(o[K["RRO_ILACE"]] == 1 and fl & K["RRSF_ILACE"],
              "%s: an 8088 with no options file: RRO_ILACE %d (want 1), the packet's "
              "RRSF_ILACE %s - INTERLACE is the 8088-class default on every adapter (5.3)"
              % (tag, o[K["RRO_ILACE"]], bool(fl & K["RRSF_ILACE"])))
        p.wait_ticks(6)
        RF.shot(m, tag, "f2-jump-%d" % dest)
        M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the jump to end", guest=120.0)
        p.wait_ticks(10)
        RF.shot(m, tag, "f3-arrived-%d" % dest)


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


def nr_pages(m, p, what, cls=0):
    """NEW RUN by keys (REGULUS-SPEC 15.10): DEBUG mode on (RRO_DEBUG poked
    into the spine's options, so the hub keeps SHL's seed - 2A17 from its
    INIT, or the last typed - and debug mode takes any class), Enter on the
    title's NEW RUN: SHIPS with the cursor on the slot's class (a fresh
    slot's WREN), `cls` Downs (the cursor is the run's class), Tab to PILOT,
    Tab to the HUB (a fresh slot's walk skips UPGRADES and PERKS: nothing
    affordable, no perk owned - and a slot whose META can afford one, as a
    KILLED run's purse can, is Tabbed on past it: rrnewrun.walk_next, SHL's
    sh_npg read until NP_HUB), the cursor on START RUN: the caller's Enter
    starts the run"""
    sp = p.block()["spine"]
    M.heap_read(m, lambda mm: mm.write((sp << 4) + K["RR_OPT_OFF"] + K["RRO_DEBUG"], b"\x01"),
                "RRO_DEBUG")
    NK.key(p, "Enter", what)
    for _ in range(cls):
        NK.key(p, "ArrowDown", "NEW RUN: the next class")
    NK.key(p, "Tab", "NEW RUN: SHIPS -> PILOT")
    NK.key(p, "Tab", "NEW RUN: PILOT -> the walk's next page")
    _, sh = _maps()
    for _ in range(2):                  # (UPGRADES, PERKS: the walk stops on
        p.wait_ticks(2)                 # a page with something affordable)
        if shl_read(m, p, sh["sh_npg"], 1)[0] == 4:     # (NP_HUB)
            break
        NK.key(p, "Tab", "NEW RUN: on to the hub")
    p.wait_ticks(2)
    pg = shl_read(m, p, sh["sh_npg"], 1)[0]
    check(pg == 4, "%s: NEW RUN's walk: page %d after Tabs (want the HUB, 4)" % (what, pg))


def intro_past(m, p):
    """THE ARRIVAL'S PAGES (REGULUS-SPEC 19.13.1, Wave H7): a NEW RUN's first
    station opens the tutorial (a slot's first run) and the backstory talk
    over the station screen; Esc skips each (the RUN block's run_intro 1 ->
    2 -> 0). -> the presses it took"""
    n = 0
    while run_block(m, p)[G.run_at("run_intro")] and n < 3:
        NK.key(p, "Escape", "past the arrival's pages (run_intro %d)"
               % run_block(m, p)[G.run_at("run_intro")])
        p.wait_ticks(4)
        n += 1
    return n


def run_tank(m, p, level=4):
    """(REGULUS-SPEC 27.5) A run starts with the jump tank EMPTY and these
    rows are about lanes, not fuel (regulus-fuel is): docked, before the
    first flight, the CROWNS level `level` (run_perks[3]) and the tank full
    at it - the record's RRSH_JFUEL, NAV's block and the segment's start
    state's copy alike (sh_nset's places), so the black box's start holds
    it and no lane of the run is refused for fuel"""
    m.pause()
    try:
        sa = p.block()["segs"]["STATE"] << 4
        run, o = sa + K["RRST_RUN"], S.nvb()
        cls = m.read(sa + K["RRST_SCEN"] + K["RRSN_PLAYER"], 1)[0] & 7
        cap = R.jtank_of(cls, level)
        m.write(run + R.run3_at("run_perks") + 3, bytes([level]))
        m.write(run + R.run3_at("run_ship") + K["RRSH_JFUEL"], bytes([cap]))
        for nv in (sa + K["RRST_NAV"], sa + K["RRST_RSTART"] + K["RRST_NAV"]):
            m.write(nv + o["JFUEL"], bytes([cap]))
            m.write(nv + o["JCAP"], bytes([cap]))
    finally:
        m.run()


def undock(m, p, tag):
    """NEW RUN starts DOCKED (RR_ABI 72): once its set-up is made, the
    STATION screen - Esc LEAVEs (the launch, the save on the way out: the
    run's FIRST, RR_ABI 104); back in SYSTEM with that save's note gone"""
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
    except M.MartyError:
        pass
    if not check(p.block()["mode"] == K["RRMO_STATION"], "%s: NEW RUN: mode %d after its "
                 "set-up (want STATION: a run starts docked)" % (tag, p.block()["mode"])):
        return
    p.wait_ticks(4)
    intro_past(m, p)
    run_tank(m, p)
    NK.key(p, "Escape", "LEAVE the home station")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
    try:
        M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "LEAVE's save", guest=8.0)
        M.until(m, lambda mm: link(mm, p, "RRSL_NHOLD") == 0, "the note to go", guest=8.0)
    except M.MartyError:
        pass


def fly_run(m, p, tag, gseed, cyc, docked=False, cls=0):
    """After NEW RUN's Enter on `gseed`: the run's start against
    rrgal.new_run -> NAV's slot segment, or None when there is no flight.
    The run starts DOCKED (RR_ABI 72): unless `docked`, its STATION is left
    (undock) before the answer. `cls`: the class taken (a locked one in
    debug mode: the run's RUNF_DEBUG)."""
    d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"], K["RRMO_STATION"])
               and d["bracket"], "the run to start", 40.0)
    if not check(d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_STATION"]), "%s: NEW RUN's Enter "
                 "on %04X gave mode %d, not SYSTEM (or, its save made, STATION: RR_ABI 72)"
                 % (tag, gseed, d["mode"])):
        return None
    p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
    p.wait_ticks(4)
    st, nv, d, raw = NK.whole(m, p)
    g, wb, wr = G.new_run(gseed, R.run_known(R.meta_new(), 0))  # (23.18,
    run = K["RRST_RUN"]                 # 25.4: RRRN_PKNOWN - VANCE's, fresh META)
    blk = bytearray(raw[run:run + len(wb)])
    c = G.run_at("run_clock")           # (the run's clock runs from the first
    blk[c:c + 4] = wb[c:c + 4]          # frame flown: REGULUS-SPEC 18.22)
    sh = G.run_at("run_ship")           # (the ship record: NEW RUN's save writes
    if blk[sh] == 1:                    # it in the run's first frames, 19.7 - SET,
        check(blk[sh + 1] == cls,       # the starter class, or the one taken)
              "%s: NEW RUN's ship record class %d (want %d)" % (tag, blk[sh + 1], cls))
        blk[sh:sh + R.SHIP_SIZE] = wb[sh:sh + R.SHIP_SIZE]
        fd = G.run_at("run_flags") + 1  # (and DOCKED at home's first station,
        check(blk[fd] == R.first_station(raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]) + 1,  # RR_ABI
              "%s: NEW RUN's save: the run's DOCK %d (want the first station + 1)"  # 66)
              % (tag, blk[fd]))
        blk[fd] = wb[fd]
        fl = G.run_at("run_flags")      # (a locked class: RUNF_DEBUG, 19.7; the
        check(bool(blk[fl] & R.RUNF_DEBUG) == bool(cls)     # set-up made, RR_ABI 104:
              and blk[fl] & (G.RUNF_FRESH | G.RUNF_SAVE) == G.RUNF_SAVE,  # its first
              "%s: NEW RUN's run_flags %02X (want RUNF_DEBUG %s, SAVE owed, FRESH "  # save owed)
              "done)" % (tag, blk[fl], bool(cls)))
        blk[fl] = wb[fl]
        pl = G.run_at("run_place")      # (and the PLACE, sh_ship's: the home
        hs = R.first_station(raw[K["RRST_SYS"]:K["RRST_SYS"] + 512])    # station)
        check(blk[pl] == hs, "%s: NEW RUN's run_place HERE %d (want the home station %d)"
              % (tag, blk[pl], hs))
        blk[pl:pl + 8] = wb[pl:pl + 8]
        _g, nb, _r = R.new_run(cls, 0, gseed, R.meta_new())  # (and the pilot's
        for f, n in (("run_bg", 1), ("run_credits", 4), ("run_intro", 1),   # fields:
                     ("run_hold", 2 * R.CELLS)):                            # 15.10)
            at = R.run3_at(f)
            if blk[at:at + n] != nb[at:at + n] and f != "run_intro":
                check(False, "%s: NEW RUN's %s %s (rrship.new_run %s)"
                      % (tag, f, blk[at:at + n][:8].hex(), nb[at:at + n][:8].hex()))
            blk[at:at + n] = wb[at:at + n]
    m6 = G.run_at("run_msn")            # (REGULUS-SPEC 25.4) THE END MISSION,
    e6 = bytearray(blk)                 # given in a run frame once the galaxy is
    e6[m6:m6 + 80] = wb[m6:m6 + 80]     # made (rrship.end_given) - or no frame yet
    R.end_given(e6)
    pk = struct.unpack_from("<H", blk, m6 + 78)[0]  # (23.19.10) THE CONTENT
    check(pk in (0, enc_pkey()), "%s: NEW RUN's content version %04X (want 0 or the "
          "build's ENC_PKEY %04X)" % (tag, pk, enc_pkey()))     # VERSION: NAV's
    wb = bytearray(wb)                  # ne_pkey writes it at the pool's first read
    for b in (wb, e6):
        struct.pack_into("<H", b, m6 + 78, pk)
    check(blk[m6:m6 + 80] in (wb[m6:m6 + 80], e6[m6:m6 + 80]),
          "%s: NEW RUN's log %s (want rrship.end_given's %s)"
          % (tag, blk[m6 + 60:m6 + 77].hex(), e6[m6 + 60:m6 + 77].hex()))
    blk[m6:m6 + 80] = wb[m6:m6 + 80]
    got = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
    at, n = G.run_at("run_stns"), R.STNREC_BYTES    # (the DOCKED START: once the
    if blk[at] & R.RRFS_LIVE or d["mode"] == K["RRMO_STATION"]:  # home station's
        dk = R.docked_start(bytes(blk), got)        # screen has opened, it is
        check(blk[at:at + n] == dk[at:at + n],      # GREETED - REGULUS-SPEC 20.7)
              "%s: the docked start's station records %s (rrship.docked_start %s)"
              % (tag, blk[at:at + 8].hex(), dk[at:at + 8].hex()))
        blk[at:at + n] = wb[at:at + n]
    # (17.12.1.4) WHERE YOU HAVE BEEN: a tick at the start's place has set
    # its bit in this node's word (rrsite.visited) - or no tick has run yet
    import rrsite
    vo = G.run_at("run_vmap")
    vw = rrsite.visited(bytes(wb), R.first_station(got))[vo:vo + 64]
    check(blk[vo:vo + 64] in (wb[vo:vo + 64], vw),
          "%s: NEW RUN's marks %s (want %s: the start's place been at, or zero: no tick yet)"
          % (tag, blk[vo:vo + 64].hex(), vw.hex()))
    blk[vo:vo + 64] = wb[vo:vo + 64]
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
    if not docked:
        undock(m, p, tag)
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
    except (AttributeError, StopIteration) as e:   # (lane_arrive: REGULUS-SPEC 18.25.4)
        ok, msg, fin = False, ("the replay ARRIVED with no EVT_SYSREC before it, or in a "
                               "record with no gate back: the segment does not hold the "
                               "record its arrival needs - a fresh segment begun on the "
                               "lane's entry or arrival tick (18.25.4; %s: %s)"
                               % (type(e).__name__, e)), None
    parts = b"".join(e[2][1:] for e in evs if e[1] == S.EVT_SYSREC)
    if len(parts) > 2 and len(want_rec) > 2:    # (REGULUS-SPEC 27.7) the event's
        parts = parts[:2] + want_rec[2:3] + parts[3:]   # head byte 2 is the arrival's
    lanes = [e for e in evs if e[1] == S.EVT_LANE]      # STRANDING facts, not the record's
    fnv = N.NavView(fin.nav) if fin else None
    hs = bytes(h["sysrec"] or b"")      # (a segment begun AFTER the arrival - the
    if not parts and hs[:len(want_rec)] == want_rec and not any(hs[len(want_rec):]):
        parts = want_rec                # ring's next tick-256 start - carries the
                                        # arrived record as its HEAD's, 18.20)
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


LANE_HUD = {1: 1, 2: 2}         # frames, by pages, to TARGET and RANGE right
                                # on every page (vid_contact, 13.3): 1 on all
                                # three with it; VGA took 4 without it


def lane_hud(m, p, tag, machine):
    """A lane's START on the glass (G7's follow-ups): from its first frame,
    VID's caches - each page's - say TARGET ------- and RANGE ------- within
    LANE_HUD frames (the round robin aimed at them when the contact moved),
    not N / 3 passes a page later with the system's last target named"""
    import reguluscockpit as RC
    _, ad, vlst, npg = next(c for c in RC.CONTACT if c[1] == machine)[1:]
    ck = RC.Cockpit(m, p, ad, vlst, npg)
    n, pages = None, []
    for _ in range(40):
        st, fl, rg, pages = ck.read(1)
        if n is None:
            if p.block()["mode"] != K["RRMO_LANE"]:
                continue
            n = 0
        n += 1
        if all(pg["name"].startswith("-------") and pg["rng"].startswith("-------"[:6])
               for pg in pages):
            break
    check(n is not None and n <= LANE_HUD[npg],
          "%s: a lane's start: TARGET and RANGE on every page after %s frames (want <= %d: "
          "%r)" % (tag, n, LANE_HUD[npg], [(pg["name"], pg["rng"]) for pg in pages]))
    print("regulusgen: %s: a lane's start: TARGET and RANGE right on %d page(s) after %d "
          "frame(s)" % (tag, npg, n or -1), flush=True)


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
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        if fly_run(m, p, tag, gseed, None) is None:
            return
        g, sblk, _r = G.new_run(gseed)  # (sblk: the host's RUN block - its SITE
        node, seen = g["home"], {g["home"]}     # table, which each arrival's
        run = K["RRST_RUN"]                     # entry moves: REGULUS-SPEC 22.9)
        sat = G.run_at("run_sites")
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
            # THE TANK IS REAL (F1, 27.3, 27.5): a run starts with the jump
            # tank EMPTY and a lane costs 1-3 units - this row is about
            # lanes, so the tank is topped up before each (jump_ok); an
            # arrival with a POI unvisited is never stranded (27.7) -
            # regulus-fuel is the stranding's row.
            to = next((j for j in nb if j not in seen), nb[0])
            jump_ok(m, p)
            ln = G.lane_len(g, node, to)
            scene = p.block()["segs"]["SCENE"]
            m.write(m.lin(scene, K["RRSL"] + K["RRSL_LANE"]), bytes([to + 1]))
            if k == 0:
                lane_hud(m, p, tag, machine)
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
                        # host: a capture cadence - two emulated frames between shots, nothing waits on it
                        m.advance(frames=2)
                finally:
                    m.run()
            if not nfr:                     # THE LANE'S SONG TO ITS END (6 to 9 s,
                box = {}                    # 18.25.2): `lane` still, 24 ticks out

                def late(mm):
                    box["nv"] = NK.nav_now(mm, p)
                    return box["nv"].mode != N.NM_LANE or box["nv"].jt + 24 >= box["nv"].jn
                M.until(m, late, "the lane's last second", guest=12.0, poll=0.05)
                nv = box["nv"]
                got = NK.song_now(m, p)
                check(nv.mode == N.NM_LANE and got == sn["lane"],
                      "%s: lane %d: at tick %d of %d SND plays %s, NAV mode %d (want `lane` "
                      "to the lane's end, 18.25.2)" % (tag, k + 1, nv.jt, nv.jn, snm(got),
                                                        nv.mode))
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
            # the node's record as the ENTRY leaves it (RR_ABI 114, REGULUS-SPEC
            # 22.9): generated, then its loud sites KNOWN and every known one
            # appended - rrgal.Run.lane's, against the host's own site table
            want, sblk, _anc = G.site_enter(sblk, G.system_bytes(G.generate(
                G.node_context(g, to))), to)
            got = bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + len(want)])
            kk = next((i for i in range(len(want)) if got[i] != want[i]), None)
            check(kk is None, "%s: lane %d (%s -> %s): RRST_SYS differs from the node's record "
                  "at byte %s" % (tag, k + 1, g["nodes"][node]["name"], g["nodes"][to]["name"], kk))
            gs = bytes(raw[run + sat:run + sat + 80])
            hs = bytes(sblk[sat:sat + 80])
            check(gs == hs, "%s: lane %d: the run's SITE TABLE %s (rrsite.enter's %s)"
                  % (tag, k + 1, gs.hex(), hs.hex()))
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
        # (REGULUS-SPEC 14.3, 18.23.2): regulusnavkeys' fight, from the gate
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
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)")
        p.wait_ticks(2)
        sd0 = struct.unpack("<H", shl_read(m, p, rs_shl, 2))[0]
        pg = shl_read(m, p, cfg_shl + 1, 1)[0]
        check(p.block()["mode"] == K["RRMO_TITLE"] and pg == 2 and sd0 == 0x2A17,
              "%s: N on the title: mode %d, page %d, seed %04X (want TITLE's page 2, "
              "2A17h - 18.17)" % (tag, p.block()["mode"], pg, sd0))
        RF.shot(m, tag, "r0-newrun")
        # NEW RUN's Enter, and from the mode set's own draw frame by frame:
        # nobody in the TGT well, no COMM (REGULUS-SPEC 12.8.1: it was KRAG)
        tgt_quiet(m, p, tag, "NEW RUN's first frames", go=lambda: m.key("Enter"),
                  mode=K["RRMO_SYSTEM"])
        nav_seg = fly_run(m, p, tag, 0x2A17, None)
        if nav_seg is None:
            return
        intercept_together(m, p, tag, "an interceptor at the home station")
        # the debugger's key (18.17 amends 6.2, 16; 18.22): plain F10 SAVES
        # THE RUN, it never loads the debugger; Shift+F10 brings DBG in and
        # takes it out
        NK.key(p, "F10", "plain F10")
        p.wait_ticks(6)
        check(p.block()["slots"]["X1"][1] == 0, "%s: plain F10 loaded %r into X1 (it "
              "is the run's save, 18.22)" % (tag, p.block()["slots"]["X1"]))
        shift_f10(m, p, "Shift+F10: the debugger in")
        if not DEBUG:                   # THE RELEASE PACKAGE HAS NO DBG (the
            p.wait_ticks(6)             # owner, 2026-12-07; REGULUS-SPEC 16):
            b = p.block()               # the key is nothing - no load, no error
            check(b["slots"]["X1"][1] == 0 and b["err"] == 0 and b["bracket"],
                  "%s: Shift+F10 in the release package: X1 %r, RRDB_ERR %d "
                  "(want nothing loaded, no error)" % (tag, b["slots"]["X1"],
                                                      b["err"]))
        else:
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
        to_title(p)
        p.wait_ticks(2)
        pg = shl_read(m, p, cfg_shl + 1, 1)[0]
        check(pg == 0, "%s: the title after a run shows page %d (want 0)" % (tag, pg))
        NK.key(p, "Digit2", "SLOT 2 (slot 1 holds the run just saved: CONTINUE)")
        # NEW RUN WITH THE COMPOSER READ INSIDE THE BRACKET (REGULUS-SPEC
        # 13.2.1, 18.22): this run is a KITE (locked: debug mode takes it), so
        # its cockpit wants the composer - whose home is forgotten here
        # (RRMB_EVICT RRM_CK: since RR_ABI 87 it stays home, so the miss is
        # the test's; a run's RAM, 13.2.2, is the player's way to it) -
        # rr_ckpose READS it there, under LOADING..., and takes NO return
        # door (until 2026-12-10 it left by one: the desktop between the
        # brackets; kern_mega's real-mode bracket still does, regulusmega
        # 10b). The run must still dock with its set-up made (RUNF_FRESH in
        # the RUN block) and its first save owed. Red: rr_ckpose's
        # `call rr_sinrm` made `stc` - one door more
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)", cls=1)
        r = p.command("evict", K["RRM_CK"])
        check(r[0] == 0, "%s: RRMB_EVICT RRM_CK (the composer's home) answered "
              "%04X" % (tag, r[0]))
        doors0 = p.cache()["doors"]
        for k in RTYPED:
            NK.key(p, k, "a hex digit")
        p.wait_ticks(2)
        sd1 = struct.unpack("<H", shl_read(m, p, rs_shl, 2))[0]
        check(sd1 == RSEED, "%s: typed C 0 D E on NEW RUN: the seed is %04X" % (tag, sd1))
        RF.shot(m, tag, "r1-newrun-typed")
        order = []
        cyc = gen_cycles(m, p, nav_seg, lambda: m.key("Enter"), "rg_newrun", order)
        check(order[:2] == ["gen", "video"], "%s: a second NEW RUN (NAV resident): %r - "
              "want the galaxy made BEFORE the cockpit's mode set (18.17: M2 emptied, NAV's "
              "INIT makes it, the page and GENERATING... on the glass)" % (tag, order))
        fl = G.run_at("run_flags")      # (RR_ABI 104: the set-up is the RUN
        try:                            # block's RUNF_FRESH, so a door loses it not)
            p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_STATION"],
                   "NEW RUN docked, the composer read in the bracket", 60.0)
        except M.MartyError:
            pass
        d = p.block()
        rf = run_block(m, p)[fl]
        check(p.cache(d)["doors"] == doors0 and d["mode"] == K["RRMO_STATION"]
              and rf & (G.RUNF_FRESH | G.RUNF_SAVE) == G.RUNF_SAVE,
              "%s: NEW RUN as KITE, the composer's home forgotten: read INSIDE the "
              "bracket, NO return door (doors %d -> %d), the run's set-up made and "
              "docked (mode %d, run_flags %02X: want FRESH done, its first save owed)"
              % (tag, doors0, p.cache(d)["doors"], d["mode"], rf))
        if fly_run(m, p, tag, RSEED, cyc, cls=1) is None:
            return
        to_title(p)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


# =============================================================================
# THE GALAXY MAP (the row `regulus-gal-map`, REGULUS-SPEC 18.19, Wave G5): G
# in a run, the arrows, M and G - and since 18.25.1 a gate's RING, which
# enters its own lane (the block's lane, an EVT_LANE in the ring)
# =============================================================================

def held(m, p, name, bit, what):
    """`name` HELD until the frame loop's input word carries `bit` (the
    loop samples the key map ONCE a frame, so a tap shorter than a frame can
    miss it), then let go AT ONCE: a key held on across the mode change it
    asks for outlives the keyboard's typematic delay when frames are slow
    (a gate's), and its repeats then reach the new mode's screen - a repeated
    Enter closes the dock page it opened (nv_kdock arms after one key-free
    frame), which is how this row failed on the merged perspective ring"""
    off = bss_off("build/regulus.lst", r"mov \[rr_inp\], ax")

    def inp(mm):
        base = p._rcopy()
        b = (mm.read(base + off, 2) if base is not None
             else M.pkg_read(mm, p.win, off, 2))
        return struct.unpack("<H", bytes(b))[0]
    m.key(name, down=True, up=False)
    try:
        M.until(m, lambda mm: inp(mm) & bit, what + " in the input word", guest=6.0,
                poll=0.01)
    finally:
        m.key(name, down=False, up=True)


def scr_read(m, p, off, n):
    def rd(mm):
        seg, mid = p.block()["slots"]["M3"]
        if mid != K["RRM_SCR"]:
            return None
        return bytes(mm.read((seg << 4) + off, n))
    return M.heap_read(m, rd, "SCR's bss")


def scr_cells():
    L = "build/rrscr.lst"
    return dict(gal=bss_off(L, r"mov \[nv_gal\], ah"), sel=bss_off(L, r"mov \[nv_gsel\], al"))


def gmap_now(m, p, c):
    """-> (mode, nv_gal, nv_gsel)"""
    return (p.block()["mode"], scr_read(m, p, c["gal"], 1)[0], scr_read(m, p, c["sel"], 1)[0])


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


VIDLST = {"cga": "build/rrvidc.lst", "herc": "build/rrvid.lst", "vga": "build/rrvp.lst"}


def comms_quiet(m, p, tag, what, ticks=48):
    """NO TAUNT AT A SYSTEM'S DOOR (REGULUS-SPEC 18.25.3): from an entry -
    NEW RUN's start, CONTINUE's, a lane's arrival, an in-system jump's - for
    `ticks` ticks VID speaks no COMM line (vid_cspk 0: no portrait speaks; the
    message line is the note's - NAV's, the station's hail - or nothing)
    while no enemy is there. A START used to be spoken a tick in, for 2.5 s,
    at an empty system; a line with an interceptor there (none was drawn on
    these seeds) is the fight's own and passes.

    Since RR_ABI 43 it is tgt_quiet's frame-by-frame watch as well: the TGT
    well empty on every page and no enemy fields, each frame (12.8.1)."""
    tgt_quiet(m, p, tag, what, frames=max(8, ticks // 3))
    import reguluscockpit as RC
    lst = VIDLST[tag]
    cspk, ctxt = RC.lst_var(lst, "vid_cspk"), RC.lst_imm(lst, "vid_ctxt")
    said = None
    for _ in range(ticks):
        def rd(mm):
            v = p.block()["slots"]["V"][0] << 4
            return mm.read(v + cspk, 1)[0], bytes(mm.read(v + ctxt, 20)).split(b"\0")[0]
        sp, tx = M.heap_read(m, rd, "VID's comm")
        if sp:
            st, nv, d, raw = NK.whole(m, p)
            if st.flags & S.SF_ENEMY:
                print("regulusgen: %s: %s: an enemy there, its line %r" % (tag, what, tx),
                      flush=True)
                return True
            said = tx.decode("latin-1")
            break
        p.wait_ticks(1)
    return check(said is None, "%s: %s: VID spoke the COMM line %r with no enemy there "
                 "(want none at a system's door: the note is NAV's - a hail - or nothing, "
                 "REGULUS-SPEC 18.25.3)" % (tag, what, said))


# =============================================================================
# THE TGT WELL FRAME BY FRAME (REGULUS-SPEC 12.8.1, 13.5.2; RR_ABI 43): a
# flight is set up as what it is, so from the FIRST frame of an entry - the
# mode set's own draw included - nobody is in the TGT well until an enemy
# ARRIVES (an interception's spawn), and then the pilot, the class and the
# START line come on the same frame and the pilot and the class leave
# together. It used to be KRAG at a NEW RUN's mode set (the instrument block
# nobody had written read as "an enemy there", 13.5.2) and a START line at a
# run begun after a Skirmish (the setup's COMM serial reset read as a COMM).
# =============================================================================
TGT_ADP = {"cga": "cga", "herc": "herc", "vga": "p16"}
VID_ADPN = {"herc": 0, "cga": 1, "vga": 2}


def frame_start():
    """The frame loop's first instruction after the ticks are owed (`call
    rr_input`): a stop there after a mode change sees the mode set's draw
    before any tick of the new mode."""
    L = open(os88build.at("build/regulus.lst")).read().split("\n")
    k = next(n for n, ln in enumerate(L) if re.search(r"call rr_input\s+; the keys, ONCE", ln))
    while not re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[k]):
        k += 1
    return int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)


class Well(object):
    """The TGT well as the cockpit shows it: VID's own state (who it drew,
    the asset in the well, the COMM line up) and the card's pixels - every
    page on CGA and Hercules (card memory against rrface's blank), the glass
    on VGA (mode 0Dh's planes are behind the card: its rendered frame,
    which over consecutive frames is each page in turn)."""

    def __init__(self, m, p, tag):
        import reguluscockpit as RC
        self.m, self.p, self.tag, self.RC = m, p, tag, RC
        lst = VIDLST[tag]
        self.ptg, self.ast = RC.lst_var(lst, "vid_ptg"), RC.lst_var(lst, "vid_ast")
        self.cspk, self.ccode = RC.lst_var(lst, "vid_cspk"), RC.lst_var(lst, "vid_ccode")
        self.tgt = RC.lst_var(lst, "vid_tgt")
        self.lay = RC.Layout(tag) if tag != "vga" else None
        import rrface as RF_
        a = RF_.ADP[TGT_ADP[tag]]
        self.at = a["at"][1]
        self.size = RF_.SIZE[a["grid"]]

    def read(self, glass=True):
        """At a breakpoint -> dict of the well's facts"""
        m, d = self.m, self.p.block()
        v = d["slots"]["V"][0] << 4
        sc = d["segs"]["SCENE"] << 4
        tb = d["segs"]["TABLES"] << 4
        st = d["segs"]["STATE"] << 4
        blankp = struct.unpack("<H", bytes(m.read(tb + K["RRA_BLANKP"] + 2 * VID_ADPN[self.tag], 2)))[0]
        ptg = m.read(v + self.ptg, 1)[0]
        ast = struct.unpack("<H", bytes(m.read(v + self.ast + 2, 2)))[0]
        pid = ptg if ptg <= K["RRPL_N"] else K["RRPL_KRAG"]     # THE PILOT STORE
        face = struct.unpack("<H", bytes(m.read(                # (21.8): the
            tb + K["RRF_OFF"] + K["RRF_DIR"] + 2 * pid, 2)))[0]  # pilot's own RFA
        r = dict(mode=d["mode"], frames=d["frames"],
                 ptg=ptg, blank=ast == blankp, face=ast == face,
                 cspk=m.read(v + self.cspk, 1)[0], ccode=m.read(v + self.ccode, 1)[0],
                 vtgt=m.read(v + self.tgt, 1)[0],
                 tpilot=m.read(sc + K["RRSX"] + K["RRSX_TPILOT"], 1)[0],
                 siflags=m.read(sc + K["RRSI"] + K["RRSI_FLAGS"], 1)[0],
                 model=m.read(sc + K["RRSI"] + K["RRSI_MODEL"], 1)[0],
                 enemy=bool(m.read(st + S.offs_of("flags"), 1)[0] & S.SF_ENEMY),
                 fights=struct.unpack("<H", bytes(m.read(st + K["RRST_FIGHTS"], 2)))[0])
        r["dark"] = self.dark() if glass else True
        return r

    def dark(self):
        """-> True when every page's TGT well shows nobody"""
        if self.lay is not None:
            card = self.RC.Card(self.m, self.tag)
            x, y, w, h = self.lay.wells[1]
            for pg in range(len(card.pages)):
                px = card.pixels(pg, x, y, w, h)
                if any(px[r][c] != self.lay.well_px(c, r) for r in range(h) for c in range(w)):
                    return False
            return True
        wd, ht, data = self.m.fbuf(0)       # VGA: the glass, no lit ink in the well
        sx, sy = wd / 320.0, ht / 200.0
        (x, y), (w, h) = self.at, self.size
        for r in range(int(y * sy) + 2, int((y + h) * sy) - 2):
            for c in range(int(x * sx) + 2, int((x + w) * sx) - 2):
                o = 3 * (r * wd + c)
                if max(data[o], data[o + 1], data[o + 2]) >= 0x90:
                    return False
        return True


def _stops(m, p, offs, n, go=None):
    """Breakpoints at the spine's `offs`; `go()` run; -> a generator of n
    stops (the machine held at each: run() between)"""
    sp = p.block()["spine"]
    m.breakpoints([{"type": "execseg", "seg": sp, "off": o} for o in offs])
    try:
        if go is not None:
            go()
        for _ in range(n):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "a frame stop", guest=30.0)
            yield m.regs()["ip"]
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()


def tgt_quiet(m, p, tag, what, go=None, mode=None, frames=24):
    """From the first frame (with `go`, the key that enters: every stop from
    the first one in `mode`, the mode set's draw included) for `frames`
    frames: nobody in the TGT well on any page, no enemy fields (the block's
    NOTGT once a frame has written it, VID's vid_tgt 0), no COMM line, no
    enemy in STATE - until an interception (none comes in these windows:
    one that did ends the watch, its own frame checked by intercept_*)."""
    w = Well(m, p, tag)
    fs, fe = frame_start(), NK.fend()
    seen, bad, n = 0, [], 0
    for ip in _stops(m, p, (fs, fe), 4 * frames + 400, go):
        d = p.block()
        if mode is not None and d["mode"] != mode and not seen:
            continue
        # (VGA's glass is the last FINISHED frame: at the mode set's stop it
        # may still be the title's, so VID's own state stands for it there)
        r = w.read(glass=not (tag == "vga" and ip == fs and not seen))
        seen += 1
        if r["enemy"]:
            print("regulusgen: %s: %s: an interception at frame %d: the watch ends" % (
                tag, what, r["frames"]), flush=True)
            break
        live = r["siflags"] & K["RRSIF_LIVE"]
        ok = (r["ptg"] == 0 and r["blank"] and r["face"] and r["dark"] and r["cspk"] == 0
              and r["tpilot"] == 0 and r["vtgt"] == 0
              and (not live or r["siflags"] & K["RRSIF_NOTGT"]))
        if not ok:
            bad.append((r["frames"], "start" if ip == fs else "end", r))
            if len(bad) > 3:
                break
        if ip == fe:
            n += 1
            if n >= frames:
                break
    check(seen and not bad, "%s: %s: the TGT well from the first frame (%d stops): %s "
          "(want nobody - VID's vid_ptg 0, the blank portrait on every page, no COMM line, "
          "RRSX_TPILOT 0, NOTGT - REGULUS-SPEC 12.8.1, 13.5.2)" % (tag, what, seen, bad[:2]))
    print("regulusgen: %s: %s: %d frames from the first, the TGT well empty and the comms "
          "quiet" % (tag, what, n), flush=True)


def intercept_together(m, p, tag, what):
    """AN ARRIVAL: a gunship's spawn record (NAV's way in at an interception)
    written; frame by frame - the first frame whose packet names a pilot
    has the portrait in the well, the class (RRSI_MODEL, no NOTGT, VID's
    vid_tgt) and the START line (vid_ccode 0) on it, together; then the
    enemy pinned and killed by the player's fire, and the frame its pilot
    leaves is the frame the well goes dark and the fields with it (the
    SYSTEM flight dissolves the encounter, 12.8)"""
    w = Well(m, p, tag)
    fe = NK.fend()
    stl = p.block()["segs"]["STATE"] << 4
    o = K["RRST_NAV"] + S.nvb()["SPAWN"]
    model = S.ENEMY_SHIPS["gunship"]["model"] if "model" in S.ENEMY_SHIPS["gunship"] else None

    def spawn():
        m.pause()
        try:
            m.write(stl + o, struct.pack(S.SPAWN_FMT, 1, 1, 0, 0, 0, 0, 400, S.PILOT_KRAG))
        finally:
            m.run()
    # The PACKET and VID: on a two-page mode (a lone Hercules) a FOLLOWER
    # frame replays the leader's copy (13.3), so the cockpit may take the
    # packet's news one frame late - but all of it on one frame, never
    # piecemeal: the pilot, the class and the START line, then on leaving
    # the well dark and the fields gone
    def watch(go, cond, n, hold=None):
        rows = []
        if hold:
            m.key(hold, down=True, up=False)
        try:
            for _ in _stops(m, p, (fe,), n, go):
                rows.append(w.read(glass=tag != "vga"))
                if cond(rows[-1]):
                    break
        finally:
            if hold:
                m.key(hold, down=False, up=True)
        return rows

    rows = watch(spawn, lambda r: r["ptg"], 40)
    pk = next((i for i, r in enumerate(rows) if r["tpilot"]), None)
    vd = next((i for i, r in enumerate(rows) if r["ptg"]), None)
    if not check(pk is not None and vd is not None, "%s: %s: no frame named a pilot after "
                 "the spawn (%r)" % (tag, what, rows[-2:])):
        return
    came, before = rows[vd], rows[vd - 1] if vd else None
    check(rows[pk]["tpilot"] == S.PILOT_KRAG and not rows[pk]["siflags"] & K["RRSIF_NOTGT"]
          and (model is None or rows[pk]["model"] == model),
          "%s: %s: the packet's arrival frame %d: %r (want the pilot %d and the class "
          "together)" % (tag, what, rows[pk]["frames"], rows[pk], S.PILOT_KRAG))
    check(vd - pk in (0, 1) and came["ptg"] == S.PILOT_KRAG and not came["blank"]
          and came["face"] and (tag == "vga" or not came["dark"]) and came["vtgt"] == 1
          and came["cspk"] and came["ccode"] == 0
          and (before is None or (before["vtgt"] == 0 and before["cspk"] == 0
                                  and before["blank"])),
          "%s: %s: the cockpit's arrival frame %d (%d after the packet's): %r, the frame "
          "before %r (want TOGETHER on one frame - the pilot's portrait, the class (vid_tgt "
          "1), the START line - and none of them the frame before)"
          % (tag, what, came["frames"], vd - pk, came, before))
    print("regulusgen: %s: %s: the interceptor arrived - the packet on frame %d, the cockpit's "
          "portrait, class and START line together on frame %d" % (
              tag, what, rows[pk]["frames"], came["frames"]), flush=True)

    def pin(mm):
        fl = mm.read(stl + S.offs_of("flags"), 1)[0]
        mm.write(stl + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
        mm.write(stl + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
        mm.write(stl + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
        mm.write(stl + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
    M.heap_read(m, pin, "the enemy pinned")
    rows = [came] + watch(None, lambda r: not r["ptg"], 400, hold="Space")
    pk = next((i for i, r in enumerate(rows) if not r["tpilot"]), None)
    vd = next((i for i, r in enumerate(rows) if not r["ptg"]), None)
    if not check(pk is not None and vd is not None, "%s: %s: the pinned interceptor never "
                 "left (%r)" % (tag, what, rows[-1])):
        return
    went, before = rows[vd], rows[vd - 1]
    check(rows[pk]["siflags"] & K["RRSIF_NOTGT"] and not rows[pk]["enemy"]
          and vd - pk in (0, 1) and went["blank"] and went["dark"] and went["vtgt"] == 0
          and before["vtgt"] == 1 and not before["blank"],
          "%s: %s: the frame %d its pilot left the cockpit (%d after the packet): %r, the "
          "frame before %r (want the well dark and the fields gone on one frame, together)"
          % (tag, what, went["frames"], vd - pk, went, before))
    print("regulusgen: %s: %s: it left - the packet on frame %d, the well dark and the fields "
          "gone together on frame %d" % (tag, what, rows[pk]["frames"], went["frames"]), flush=True)


GM_ARROWS = (("ArrowRight", "right"), ("ArrowRight", "right"), ("ArrowRight", "right"),
             ("ArrowUp", "up"), ("ArrowDown", "down"), ("ArrowLeft", "left"), ("Tab", "tab"),
             ("ArrowRight", "right"))


def calm(m, p, sy):
    """RRST_SYS's record with every danger 0, a poke: an interception's draw
    falls on whatever tick the keys land, and this row is about the gates.
    The record is the one the guest HOLDS (rrgal.parse_record, its exact
    inverse), not `sy` re-made: since the SITES (RR_ABI 114, REGULUS-SPEC
    22.9) the entry appends the known sites, and a poke of the generator's
    record would take them out again"""
    del sy
    raw = NK.whole(m, p)[3]
    c = G.parse_record(bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]))
    c["danger"] = 0
    for z in c["zones"]:
        z["danger"] = 0
    state_poke(m, p, K["RRST_SYS"], G.system_bytes(c))
    # the ENCOUNTERS are a RUN's alone (ne_check: no 'RN' block, no ALIVE
    # run, no pool and no entry) - a Skirmish's SYSTEM flight (the forms')
    # never builds a pool, so there is nothing to silence and the wait for
    # a READY head would only time out
    if raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]] & K["RRSNF_RUN"]:
        enc_weights(m, p, 0)


def enc_weights(m, p, w):
    """(REGULUS-SPEC 23, E1-E3) every shipped ENCOUNTER record's weight - in
    the run's POOL since E3 (23.14.3): THE RUN'S RAM at the spine's
    [rr_ckds], its head's pool table, ER_WEIGHT (byte 6) of each 16-byte
    record - set to `w` (an int: every record the pool holds; a list, a
    record in the pool's order from its first, every record past it 0; or
    a DICT {talk: weight}, each pool record named by its set's id and its
    place in the set - rrenc's SETS - and every other record 0, whatever
    the pool's order: the groups' order is the roll's, REGULUS-SPEC 23.19): 0 is no encounter anywhere (the
    pick finds no weight), so a row about something else meets no arrival
    event and no SHORT intercept at the places it flies to. NAV builds the
    pool at a run's first tick, so this waits for the head to be READY. The
    run's RAM is the run's: a dock's NAV swap keeps the poke, a re-cut (the
    window moved to another display) or a NEW RUN loses it.
    -> the weights as they were"""
    ck = bss_off("build/regulus.lst", r"\[rr_ckds\]")
    for _ in range(60):
        m.pause()
        try:
            seg = struct.unpack("<H", p.spine_read(ck, 2))[0]
            base = seg << 4
            hd = bytes(m.read(base + 16, 16))
            if hd[:2] == b"EN" and hd[6] == K["RRES_READY"]:
                np_, pt = struct.unpack_from("<HH", hd, 8)
                # (an int: EVERY record of the pool - the fifty of 23.17, not
                # only E1-E2's seven; a list: its records from the pool's
                # first and EVERY record past it 0; a dict: by talk, so a leg
                # about one record meets no other wherever the roll put it)
                ws = list(w) + [0] * (np_ - len(w)) if isinstance(w, (list, tuple)) \
                    else [w] * np_ if not isinstance(w, dict) else []
                recs = [struct.unpack("<H", bytes(m.read(base + pt + 6 * i, 2)))[0]
                        for i in range(np_)]
                # (23.20: a word's bit 0 THE MISSION SEGMENT, the home's
                # paragraph + RRE_ESEG / 16 on kern_big)
                at = lambda x: base + (E.ESEG + x - 1 if x & 1 else x)   # noqa: E731
                for i, r in enumerate(recs if isinstance(w, dict) else ()):
                    so = struct.unpack("<H", bytes(m.read(base + pt + 6 * i + 2, 2)))[0]
                    sd = [x for x in E.SETS if x["id"] == m.read(at(so) + 1, 1)[0]]
                    k = ((r & ~1) - (so & ~1) - 8) // 16
                    ws.append(w.get(sd[0]["recs"][k]["talk"], 0)
                              if sd and k < len(sd[0]["recs"]) else 0)
                old = [m.read(at(r) + 6, 1)[0] for r in recs]
                for i, r in enumerate(recs):
                    m.write(at(r) + 6, bytes([ws[i]]))
                return old
        finally:
            m.run()
        p.wait_ticks(2)
    raise SystemExit("regulusgen: THE RUN'S RAM holds no READY pool (REGULUS-SPEC 23.14.3)")


def fuel_full(m, sa):
    """(F1, RR_SIMVER 35) a run's TANKS full (the guest paused, STATE at the
    linear `sa`): a WREN's hold four units of jump fuel (27.5) and forty of
    subspace, and the rows that are not about fuel fly more - so no lane
    and no jump of theirs is refused for it (regulusfuel is fuel's row)"""
    nvo, o = sa + K["RRST_NAV"], S.nvb()
    if m.read(nvo + o["FLAGS"], 1)[0] & N.NVF_FUEL:
        m.write(nvo + o["JFUEL"], m.read(nvo + o["JCAP"], 2))   # (jcap, scap: both)


def map_jump(m, p, tag, sy, gi):
    """The system map's J to POI gi, flown until NAV is in AREA there"""
    SYSM, MAP = K["RRMO_SYSTEM"], K["RRMO_MAP"]
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    m.pause()
    try:
        fuel_full(m, p.block()["segs"]["STATE"] << 4)
    finally:
        m.run()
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


def through(m, p, tag, g, at, sy, gi, jumps, what):
    """THROUGH THE RING of the gate gi HERE (18.25: a gate leads to its own
    system): the facing checked (rrnav.local_facing, 18.23), W turned so the
    ring's way through is the nose and L 900 hu ahead, 140 OFF its axis
    (inside the turned aperture only), A held - the lane to the gate's own
    node with no form: the block's lane and llen, EVT_LANE (0, 80h | llen,
    node) in the ring, the link taken; the arrival there at the gate for the
    lane flown (named for `at`), BEHIND (L's z < 0), the RUN block moved.
    -> (the node arrived at, its system, the arrival gate) or None"""
    import rrnavbench as NB
    LANE, SYSM = K["RRMO_LANE"], K["RRMO_SYSTEM"]
    want = G.gate_node(g, at, sy["pois"][gi]["name"])
    st, nv, d, raw = NK.whole(m, p)
    fw = N.local_facing(sy["pois"][gi], True)
    check(nv.here == gi and (st.lfc, st.lfs) == fw and fw != (0, 0),
          "%s: %s: at the gate %s NAV here %d, its facing (%d, %d), not its bearing's %r "
          "(18.23)" % (tag, what, sy["pois"][gi]["name"], nv.here, st.lfc, st.lfs, fw))
    rec = K["RRST_REC"]
    n0 = struct.unpack_from("<H", raw, rec + K["RRSR_N"])[0]
    t00 = struct.unpack_from("<H", raw, rec + K["RRSR_T0"])[0]
    full0 = raw[rec + K["RRSR_FLAGS"]] & K["RRSRF_FULL"]
    GW, GL = NB.gate_w(*fw), NB.GATE_LT
    m.pause()
    try:
        sa = p.block()["segs"]["STATE"] << 4
        m.write(sa + S.offs_of("WX"), struct.pack("<9h", *(GW[0] + GW[1] + GW[2])))
        m.write(sa + S.offs_of("L"), struct.pack("<BhBhBh", 0, GL[0], 0, GL[1], 0, GL[2]))
        m.write(sa + S.offs_of("L") + 11, struct.pack("<H", S.rlen(*GL)))
        fuel_full(m, sa)
    finally:
        m.run()
    d0, c0 = p.block(), int(m.status().get("cycles", 0))
    m.key("KeyW", down=True, up=False)
    try:
        p.wait(lambda d: d["mode"] == LANE, "the lane through the ring", 30.0)
    finally:
        m.key("KeyW", down=False, up=True)
    c1, d1 = int(m.status().get("cycles", 0)), p.block()
    gs = (c1 - c0) / M.GUEST_HZ         # (the passage's own clock: a frame
    print("regulusgen: %s: %s: the passage %.2f guest s, %d ticks (%.1f a second; the clock's "
          "36.4 while no frame passes RR_TICKCAP's 4), %d frames" % (   # dearer than four
              tag, what, gs, d1["ticks"] - d0["ticks"],                 # ticks slows the
              (d1["ticks"] - d0["ticks"]) / max(gs, 0.01),              # game, 6.2)
              d1["frames"] - d0["frames"]), flush=True)
    st, nv, d, raw = NK.whole(m, p)
    n1 = struct.unpack_from("<H", raw, rec + K["RRSR_N"])[0]
    t01 = struct.unpack_from("<H", raw, rec + K["RRSR_T0"])[0]
    if t01 != t00:                  # (a fresh segment began between the two
        n0 = 0                      # reads - at a 256th tick: 18.25.4)
    evs = [bytes(raw[rec + K["RRSR_DATA"] + 3 * i:rec + K["RRSR_DATA"] + 3 * i + 3])
           for i in range(n0, n1)]
    ln = G.lane_len(g, at, want)
    # the ring takes no record while it is FULL (a second lane's LOST, cut
    # at the next 256th tick): the record then is the next segment's start
    # - and a fresh segment begun AFTER the entry starts in the lane, so its
    # ring has no EVT_LANE: the entry is in its start state (18.25.4)
    m0 = raw[K["RRST_RSTART"] + S.RRST_NAV + S.nvb()["MODE"]]
    lc = G.cost_ab(g, at, want)     # (RR_SIMVER 66, 27.3.1) the lane's jump fuel:
    rok = (bytes([0, 0x80 | ln, want | lc << 5]) in evs     # the node byte's bits 5-6
           or (t01 == t00 and full0) or (t01 != t00 and m0 == N.NM_LANE))
    check(nv.lane == want and nv.llen == ln and nv.lcost == lc and nv.mode == N.NM_LANE
          and rok and scr_link(m, p) == 0,
          "%s: %s: through %s's ring: NAV mode %d, lane %d llen %d lcost %d, the ring's new records "
          "%r, the link %d (want NM_LANE to its own node %d, llen %d, lcost %d, a record (0, 80h | %d, "
          "%d | %d << 5), the link taken)" % (tag, what, sy["pois"][gi]["name"], nv.mode, nv.lane,
                                               nv.llen, nv.lcost, evs, scr_link(m, p), want, ln, lc,
                                               ln, want, lc))
    RF.shot(m, tag, "g-%s-lane" % what)
    p.wait(lambda d: d["mode"] == SYSM, "the arrival", 40.0)
    comms_quiet(m, p, tag, "%s: the lane's arrival" % what)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out's end",
            guest=20.0)
    st, nv, d, raw = NK.whole(m, p)
    run = K["RRST_RUN"]
    nsy = G.generate(G.node_context(g, want))
    # the record as the ENTRY leaves it (RR_ABI 114, REGULUS-SPEC 22.9): the
    # node's loud sites KNOWN and every known one appended, against the
    # host's own site table (g["sblk"], map_one's) - rrgal.Run.lane's
    wr, g["sblk"], _anc = G.site_enter(g["sblk"], G.system_bytes(nsy), want)
    sat = G.run_at("run_sites")
    check(bytes(raw[K["RRST_RUN"] + sat:K["RRST_RUN"] + sat + 80])
          == bytes(g["sblk"][sat:sat + 80]),
          "%s: %s: arrived: the run's SITE TABLE %s (rrsite.enter's %s)"
          % (tag, what, bytes(raw[K["RRST_RUN"] + sat:K["RRST_RUN"] + sat + 80]).hex(),
             bytes(g["sblk"][sat:sat + 80]).hex()))
    back = ">" + g["nodes"][at]["name"]
    here = nsy["pois"][nv.here]["name"] if nv.here != 0xFF else None
    jm = struct.unpack_from("<H", raw, run + K["RRRN_JUMPS"])[0]
    check(raw[K["RRST_SYS"]:K["RRST_SYS"] + len(wr)] == wr and raw[run + K["RRRN_NODE"]] == want
          and raw[run + K["RRRN_FROM"]] == at and jm == jumps and here == back[:8]
          and st.L[2] < 0 and nv.lane == 0xFF,
          "%s: %s: arrived: the record %s, run node %d from %d, jumps %d, here %r, L %r, lane "
          "%d (want %s's record, node %d from %d, %d jumps, the gate %r BEHIND, lane FFh)"
          % (tag, what, "equal" if raw[K["RRST_SYS"]:K["RRST_SYS"] + len(wr)] == wr
             else "DIFFERS", raw[run + K["RRRN_NODE"]], raw[run + K["RRRN_FROM"]], jm, here,
             st.L, nv.lane, g["nodes"][want]["name"], want, at, jumps, back[:8]))
    RF.shot(m, tag, "g-%s-arrived" % what)
    print("regulusgen: %s: %s: through %s's ring, the lane to %s (length %d), arrived at %s "
          "behind" % (tag, what, sy["pois"][gi]["name"], g["nodes"][want]["name"], ln, here),
          flush=True)
    calm(m, p, nsy)
    return want, nsy, nv.here


def map_one(tag, machine, full=False):
    c = scr_cells()
    g, sblk, _r = G.new_run(0x2A17)
    g["sblk"] = bytearray(sblk)         # (the host's RUN block: its SITE table,
    at = g["home"]                      # which each entry moves - `through`)
    sy = G.generate(G.node_context(g, at))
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
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        if fly_run(m, p, tag, 0x2A17, None) is None:
            return
        comms_quiet(m, p, tag, "NEW RUN's start")
        # THE MAP, for planning: G, the arrows (gmap_step over every node), M,
        # G, Esc - and nothing on it starts a jump (18.25)
        md, gal, sel = gmap_key(m, p, c, "KeyG", "G: the galaxy map", MAP)
        check(md == MAP and gal == 1 and sel == at,
              "%s: G in a run: mode %d, nv_gal %d, selection %d (want MAP, 1, here %d - 18.19)"
              % (tag, md, gal, sel, at))
        RF.shot(m, tag, "g1-galaxy")
        want = at
        for k, kn in GM_ARROWS:
            want = G.gmap_step(g, at, want, kn)
            md, gal, sel = gmap_key(m, p, c, k, kn + " on the map", MAP)
            check(sel == want, "%s: %s on the galaxy map: selection %d, gmap_step %d"
                  % (tag, kn, sel, want))
        RF.shot(m, tag, "g2-galaxy-sel")
        NK.key(p, "Enter", "Enter on the galaxy map")
        p.wait_ticks(6)
        check(p.block()["mode"] == MAP and scr_link(m, p) == 0 and NK.nav_now(m, p).lane == 0xFF,
              "%s: Enter on the galaxy map: mode %d, the link %d, lane %d (want MAP, nothing "
              "asked: the map starts no jump, 18.25)" % (tag, p.block()["mode"], scr_link(m, p),
                                                         NK.nav_now(m, p).lane))
        md, gal, sel = gmap_key(m, p, c, "KeyM", "M: the system map", MAP)
        check(gal == 0, "%s: M on the galaxy map: nv_gal %d (want the system map)" % (tag, gal))
        RF.shot(m, tag, "g3-system-map")
        md, gal, sel = gmap_key(m, p, c, "KeyG", "G: the galaxy map again", MAP)
        check(gal == 1 and sel == at, "%s: G on the system map: nv_gal %d, selection %d"
              % (tag, gal, sel))
        md, gal, sel = gmap_key(m, p, c, "KeyG", "G: back to flight", SYSM)
        check(md == SYSM, "%s: G on the galaxy map: mode %d (want SYSTEM)" % (tag, md))
        # TO THE GATE TO VATIS (the home's lane toward a node of three lanes):
        # the system map's J, then L poked near (the offer)
        calm(m, p, sy)
        vat = next(j for j in g["nodes"][at]["nb"] if len(g["nodes"][j]["nb"]) >= 3)
        gi = next(i for i, q in enumerate(sy["pois"]) if q["kind"] == N.K_GATE
                  and G.gate_node(g, at, q["name"]) == vat)
        map_jump(m, p, tag, sy, gi)
        comms_quiet(m, p, tag, "the in-system jump's arrival")

        def slow(mm):
            def rd(m2):
                seg = p.block()["segs"]["STATE"]
                return struct.unpack("<h", bytes(m2.read((seg << 4) + S.offs_of("pspeed"), 2)))[0]
            return abs(M.heap_read(mm, rd, "pspeed")) < 256
        m.key("KeyS", down=True, up=False)      # S held: the throttle down (an offer
        try:                                    # wants under DOCK_SPEED)
            M.until(m, slow, "the ship slowed", guest=30.0, poll=0.05)
        finally:
            m.key("KeyS", down=False, up=True)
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
        # THE OFFER'S ENTER: the dock page says where the gate goes and that
        # you fly through it (rrgal.gate_dock_text); Enter leaves, no lane
        held(m, p, "Enter", K["RRIN_ACT"], "Enter: the gate's offer")
        p.wait(lambda d: d["mode"] == DOCK, "the gate's dock page", 6.0)
        p.wait_ticks(6)
        seg = p.block()["segs"]["SCENE"]
        e = bytes(m.read((seg << 4) + K["RRSP"] + K["RRSP_TEXT"], 192)).split(b"\0")
        k = 1
        while e[k]:
            k += 1
        page = e[k + 1].decode("latin-1")
        nv0 = NK.nav_now(m, p)          # (F1: a run's page says the lane's fuel)
        wtxt = G.gate_dock_text(g, at, sy["pois"][gi]["name"],
                                nv0.jfuel if nv0.flags & N.NVF_FUEL else None)
        check(p.block()["mode"] == DOCK and page == wtxt,
              "%s: the gate's Enter: mode %d, the page %r (want DOCK, %r)"
              % (tag, p.block()["mode"], page, wtxt))
        RF.shot(m, tag, "g4-gate-page")
        NK.key(p, "Escape", "Esc: leave the page")
        p.wait(lambda d: d["mode"] == SYSM, "SYSTEM after the page", 10.0)
        p.wait_ticks(4)
        check(NK.nav_now(m, p).lane == 0xFF and scr_link(m, p) == 0,
              "%s: Esc on the gate's page: lane %d, the link %d (want none: the ring is the "
              "way in)" % (tag, NK.nav_now(m, p).lane, scr_link(m, p)))
        # THROUGH THE RING: the lane to VATIS at once, no form
        jumps = 1
        to, vsy, vgate = through(m, p, tag, g, at, sy, gi, jumps, "home-ring")
        # STRAIGHT ON from the arrival gate does not re-enter it
        m.key("KeyW", down=True, up=False)
        try:
            p.wait_ticks(80)
        finally:
            m.key("KeyW", down=False, up=True)
        st, nv, d, raw = NK.whole(m, p)
        check(d["mode"] == SYSM and nv.mode == N.NM_AREA and nv.lane == 0xFF
              and raw[K["RRST_RUN"] + K["RRRN_NODE"]] == to and st.L[2] < 0,
              "%s: straight on from the arrival gate: mode %d, NAV %d, lane %d, node %d, L %r "
              "(want SYSTEM, AREA, no lane, still %d, the gate still behind)"
              % (tag, d["mode"], nv.mode, nv.lane, raw[K["RRST_RUN"] + K["RRRN_NODE"]], st.L, to))
        # THE MAP AFTER: G opens on the new node (here), the old one visited
        md, gal, sel = gmap_key(m, p, c, "KeyG", "G after the lane", MAP)
        check(md == MAP and gal == 1 and sel == to,
              "%s: G after the lane: mode %d, nv_gal %d, selection %d (want MAP, the new "
              "here %d)" % (tag, md, gal, sel, to))
        RF.shot(m, tag, "g7-map-after")
        md, gal, sel = gmap_key(m, p, c, "KeyG", "G: back to flight", SYSM)
        # TURNED ROUND, back through the gate the lane arrived at: home
        jumps += 1
        through(m, p, tag, g, to, vsy, vgate, jumps, "back-home")
        if full:
            # EVERY GATE OF A NODE OF THREE LANES leads to its own, distinct
            # neighbour, and each far gate back: home's ring to VATIS again,
            # then each of VATIS's other gates, out and back
            hsy = sy
            hg = NK.nav_now(m, p).here
            jumps += 1
            to, vsy, vg = through(m, p, tag, g, at, hsy, hg, jumps, "to-%d" % vat)
            seen = {at}
            for j in g["nodes"][vat]["nb"]:
                if j == at:
                    continue
                gj = next(i for i, q in enumerate(vsy["pois"]) if q["kind"] == N.K_GATE
                          and G.gate_node(g, vat, q["name"]) == j)
                map_jump(m, p, tag, vsy, gj)
                jumps += 1
                far, fsy, fg = through(m, p, tag, g, vat, vsy, gj, jumps, "%d-to-%d" % (vat, j))
                seen.add(far)
                jumps += 1
                through(m, p, tag, g, j, fsy, fg, jumps, "%d-back-to-%d" % (j, vat))
            check(seen == set(g["nodes"][vat]["nb"]),
                  "%s: VATIS's gates led to %r, its lanes go to %r" % (
                      tag, sorted(seen), g["nodes"][vat]["nb"]))
        if len(FAILS) == nf:
            print("regulusgen: %s: the galaxy map by G (%d steps equal gmap_step, Enter starts "
                  "nothing), the gate %s's page, its ring the lane to %s, straight on stays, "
                  "turned round home%s" % (
                      tag, len(GM_ARROWS), sy["pois"][gi]["name"], g["nodes"][vat]["name"],
                      "; every gate of %s out and back" % g["nodes"][vat]["name"] if full else ""),
                  flush=True)
        # OUTSIDE A RUN: SETUP's SYS 1234, G SILENT (REGULUS-SPEC 17.6.1:
        # NO GALAXY CHART retired - no note, no tone, no map)
        to_title(p)
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        NK.key(p, "ArrowRight", "the SYSTEM row: the generated system")
        NK.station_flight(m, p, 0x1234)     # (SETUP's Enter is a skirmish: 18.26.5)
        # (after a RUN this flight's cockpit, another class's, reclaims the
        # composer's home from THE RUN'S RAM - read inside the bracket since
        # 2026-12-10, REGULUS-SPEC 13.2.2; on kern_mega's real-mode bracket
        # by the RETURN DOOR, whose tick count restarts from 0 - wait_ticks
        # counts on across it)
        p.wait_ticks(10)
        p.wait(lambda d: d["mode"] == SYSM and d["bracket"], "SYS 1234's flight, in its "
               "bracket", 20.0)
        def nser(mm):
            seg = p.block()["segs"]["SCENE"]
            return mm.read((seg << 4) + K["RRSI"] + K["RRSI_NOTE"], 1)[0]
        ser0 = nser(m)
        NK.key(p, "KeyG", "G outside a run")
        p.wait_ticks(40)
        # (a station's HAIL may land in these 40 ticks on its own clock -
        # `<NAME> C:ANSWER`, 17.13 - which is no note of G's: only a note that
        # is not a hail fails, so the row no longer races the station)
        nt = note(m, p)
        hail = b"C:ANSWER" in bytes(nt)
        check(p.block()["mode"] == SYSM and (nser(m) == ser0 or hail),
              "%s: G in SETUP's SYS flight: mode %d, the note's serial %02X -> %02X, %r "
              "(want SYSTEM and no note but a station's hail: 17.6.1)" % (
                  tag, p.block()["mode"], ser0, nser(m), nt))
        RF.shot(m, tag, "g7-nochart")
        to_setup(p)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))


# =============================================================================
# THE RUN SAVE (the row `regulus-run-save`, REGULUS-SPEC 18.22, Wave G7): the
# title's RUN row, F10 and Esc's saves against rrgal.save_bytes and the file
# off the guest's disk, the window closed and opened again (the load, timed),
# CONTINUE against rrgal.continue_run, death (KILLED, META, RESULT's lines),
# the REGULUS stub (WON), and - on the first machine - a doctored file
# REFUSED, on a scratch copy of B:
# =============================================================================

COSTS = []


_MAPS = []


def _maps():
    """{label: offset} of the spine and of SHL as built (t_regulus_save's
    `mapped`: the image re-assembled with a [map], held equal to build/'s) -
    made once a process"""
    if not _MAPS:
        _MAPS.append(_maps_make())
    return _MAPS[0]


def _maps_make():
    sys.path.insert(0, os.path.join(HERE, "unit"))
    import t_regulus_save as TS
    sp = TS.mapped("apps/regulus/regulus.asm", ["apps", "apps/regulus", "drivers/sound",
                                                os88build.at("build/rrgen")],
                   open(os88build.at("build/regulus.bin"), "rb").read())
    sh = TS.mapped("apps/regulus/rrshl.asm", ["apps", "apps/regulus", os88build.at("build/rrgen")],
                   open(os88build.at("build/rrshl.bin"), "rb").read())
    return sp, sh


def sav(p):
    """-> (the folder's why, the nine slots' RRSW_*, CUR - the slot whose
    record is held, 0 none - and that ONE 1,024-byte record) out of the
    spine's save directory (REGULUS-SPEC 19.7.4: one file a slot, read on
    demand)"""
    d = p.spine_read(K["RR_RUN_OFF"], K["RRSAV_SIZE"])
    at = struct.unpack_from("<H", d, K["RRSAV_IMG"])[0]
    return (d[K["RRSAV_WHY"]], list(d[K["RRSAV_SW"]:K["RRSAV_SW"] + R.SLOTS]),
            d[K["RRSAV_CUR"]], p.spine_read(at, R.SL_SIZE))


def selected(p):
    return p.spine_read(K["RR_OPT_OFF"] + K["RRO_SLOT"], 1)[0] + 1


def rrec(p, n=None):
    """-> (the slot's RRSW_*, its R.SL_SIZE bytes - the held record when the
    slot is CUR, else zero): the SELECTED slot's by default"""
    n = selected(p) if n is None else n
    _fw, sw, cur, rec = sav(p)
    return sw[n - 1], rec if cur == n else bytes(R.SL_SIZE)


def disk_slots(back):
    """{n: bytes} - the slot FILES in SYSTEM\\APPDATA of a flushed image (19.7.4)"""
    from arcimport import fat_cat
    out = {}
    for n in range(1, R.SLOTS + 1):
        b = fat_cat(back, "SYSTEM/APPDATA/" + R.slot_file(n))
        if b is not None:
            out[n] = b
    return out


def new_meta(cls=0):
    """META as NEW RUN writes a new pilot's (rrship.new_slot)"""
    m = R.meta_new()
    m.update(mflags=R.MF_TUTOR, last_class=cls, last_bg=0)
    return m


def save_want(blk, meta, n=1):
    """RRRQ_SAVE's record of slot n from a v3 block (the cache made)"""
    flags = struct.unpack_from("<H", blk, G.run_at("run_flags"))[0]
    st = (R.SS_LIVE if flags & G.RUNF_ALIVE else R.SS_WON if flags & G.RUNF_REGULUS
          else R.SS_KILLED)
    return R.slot_bytes(n, st, meta, blk, R.node_name(blk))


def ended(blk, meta, how, n=1):
    """A death's or REGULUS's record: the block as it was ALIVE, ended by
    rrship.run_end -> (the record, its META)"""
    alive = bytearray(blk)
    struct.pack_into("<H", alive, G.run_at("run_flags"), G.RUNF_ALIVE)
    r = dict(slot=n, state=R.SS_LIVE, name=R.node_name(blk), meta=meta,
             run=bytes(alive[:R.RUN_SAVED]))
    rec = R.run_end(r, how)
    return rec, R.load_slot(rec, n)[1]["meta"]


def shl_str(m, p, off, n=48):
    return shl_read(m, p, off, n).split(b"\0")[0].decode("latin-1")


def run_block(m, p):
    seg = p.block()["segs"]["STATE"]
    return bytes(m.read((seg << 4) + K["RRST_RUN"], G.run_at(G.RUN_KEPT)))


def at_clock(blk, rec):
    """`blk` with the record's run_clock: the clock runs on after a save"""
    b = bytearray(blk)
    c = G.run_at("run_clock")
    b[c:c + 4] = rec[R.SL_RUN + c:R.SL_RUN + c + 4]
    return bytes(b)


def box_is(m, p, SH, tag, what):
    """The front screen's LICENCE CARD (SHL's sh_box and its colour slots,
    REGULUS-SPEC 15.9) against rrtitle.licence_lines of the selected slot as
    the spine holds it"""
    import rrtitle as TT
    n = selected(p)
    fw, sw = sav(p)[:2]
    rec = rrec(p, n)[1]
    w, r = R.load_slot(rec, n) if sw[n - 1] == R.SW_OK else (sw[n - 1], None)
    lines = TT.licence_lines(n, w, r, fw)[0]
    want = [[(c if isinstance(c, int) else ord(c), a) for c, a in ln] for ln in lines]
    raw = shl_read(m, p, SH["sh_box"], 128)
    got = [[(raw[k * 16 + j], raw[64 + k * 16 + j]) for j in range(TT.LIC_W)] for k in range(4)]
    txt = lambda L: ["".join(chr(c) if c >= 32 else "@" for c, _a in ln).rstrip() for ln in L]  # noqa: E731
    return check(got == want and sw[n - 1] == w, "%s: %s: the LICENCE CARD %r, rrtitle "
                 "%r (the spine's why %d, rrship's %d)" % (tag, what, txt(got), txt(want), sw[n - 1], w))


def title_new(m, p, SH, tag, what):
    """the first choice is NEW RUN (no live run in the slot: H-S4)"""
    live = shl_read(m, p, SH["sh_tlive"], 1)[0]
    return check(live == 0, "%s: %s: the slot's first choice is CONTINUE (want NEW RUN)"
                 % (tag, what))


def timed(m, seg, at, back, go, what):
    """A breakpoint at `at` in `seg`; `go()`; once it stops there, one at
    `back` (armed only then: the spine's service return is every service's)
    -> (cycles, the FDC's counts) between them, or None"""
    m.breakpoints([{"type": "execseg", "seg": seg, "off": at}])
    out = None
    try:
        go()
        M.until(m, lambda mm: mm.stopped(), what + " to start", guest=30.0)
        m.disk(reset=True)
        c0 = int(m.status()["cycles"])
        m.breakpoints([{"type": "execseg", "seg": seg, "off": back}])
        m.run()
        M.until(m, lambda mm: mm.stopped(), what + " to end", guest=30.0)
        out = (int(m.status()["cycles"]) - c0, m.disk())
    except M.MartyError as e:
        check(False, "%s: %s" % (what, e))
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()
    return out


def cost(tag, what, r):
    if r is None:
        return
    cy, dk = r
    COSTS.append((tag, what, cy, dk))
    print("regulusgen: %s: %s: %d cycles = %.0f ms of a 4.77 MHz 8088; the FDC: %s"
          % (tag, what, cy, cy * 1000.0 / HZ,
             ", ".join("%s %s" % kv for kv in sorted(dk.items())
                       if not isinstance(kv[1], (list, dict)))), flush=True)


def after_call(lst, pat):
    """The return address of the call a listing line `pat` makes - the
    spine's `call` is a macro (os88api.inc), so the first line after it
    with an address is the instruction, and the return is past its bytes."""
    L = open(os88build.at(lst)).read().split("\n")
    for k, ln in enumerate(L):
        if re.search(pat, ln):
            for j in range(k, k + 12):
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F\[\]()]+)", L[j])
                if mm:                  # ([1234] is a relocated word: its bytes)
                    hexb = re.sub(r"[^0-9A-F]", "", mm.group(2))
                    return int(mm.group(1), 16) + len(hexb) // 2
    raise SystemExit("regulusgen: %r is not in %s" % (pat, lst))


def door(ui, m, w):
    p = rrprobe.Probe(m, w)
    ui.still()
    ui.press("Enter", done=False)
    p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
    p.wait_ticks(9)
    p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
    return p


def lane_go(m, p, to):
    """Into the lane to node `to` (the choosing form's GO, as regulus-lane
    gives it: the link's RRSL_LANE) - a run's jump tank topped up to the
    dearest lane first (REGULUS-SPEC 27.5: a run starts EMPTY, and these
    rows are not about fuel - regulus-fuel is)"""
    p.wait_ticks(40)
    jump_ok(m, p)
    scene = p.block()["segs"]["SCENE"]
    m.write(m.lin(scene, K["RRSL"] + K["RRSL_LANE"]), bytes([to + 1]))
    p.wait(lambda d: d["mode"] == K["RRMO_LANE"], "the lane", 10.0)


def fly_lane(m, p, tag, g, frm, f10=False, to=None):
    """A lane from `frm` to `to` (its first neighbour by default), flown to
    the arrival's end; with `f10`, F10 in the lane is refused (SAVE AFTER
    THE LANE, the record unwritten) -> the node arrived at, or None"""
    to = g["nodes"][frm]["nb"][0] if to is None else to
    lane_go(m, p, to)
    if f10:
        before = rrec(p)
        NK.key(p, "F10", "F10 in the lane")
        p.wait_ticks(4)
        check(b"SAVE AFTER THE LANE" in note(m, p) and rrec(p) == before,
              "%s: F10 in a lane: the note %r, the record %s (want SAVE AFTER THE LANE, "
              "nothing written)" % (tag, note(m, p), "unchanged" if rrec(p) == before
                                     else "CHANGED"))
        RF.shot(m, tag, "s1a-lane-f10")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival", 40.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out's end",
            guest=20.0)
    b = run_block(m, p)
    ok = check(b[G.run_at("run_node")] == to and b[G.run_at("run_from")] == frm,
               "%s: the lane %d -> %d arrived at run_node %d from %d"
               % (tag, frm, to, b[G.run_at("run_node")], b[G.run_at("run_from")]))
    return to if ok else None


def map_jump_to(m, p, tag, target):
    """The system map's jump to POI `target` by keys - M, Down to it, J
    (Enter off CGA), the jump to its end (reguluspod's jump_to). The Down
    count wraps on the record the guest HOLDS (its known sites appended,
    RR_ABI 114), not the generator's"""
    raw = NK.whole(m, p)[3]
    npoi = len(G.parse_record(bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]))["pois"])
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    nv = NK.nav_now(m, p)
    sel = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    for _ in range((target - sel) % npoi):
        NK.key(p, "ArrowDown", "Down: the map's choice")
    p.wait_ticks(4)
    NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage from the map")
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight", 20.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
            "J to spool", guest=10.0)
    check(NK.nav_now(m, p).dest == target, "%s: the map's J bound for %d, not %d"
          % (tag, NK.nav_now(m, p).dest, target))


def lane_path(g, a, b):
    """The fewest lanes from node a to node b -> [a, ..., b]"""
    par, q = {a: None}, [a]
    while q:
        u = q.pop(0)
        for v in g["nodes"][u]["nb"]:
            if v not in par:
                par[v] = u
                q.append(v)
    path = [b]
    while par[path[-1]] is not None:
        path.append(par[path[-1]])
    return path[::-1]


def fly_to(m, p, tag, g, dest):
    """Home to `dest` by REAL lanes (the gate's choice in the link, as
    regulus-lane gives it; NAV flies each lane and its arrival), the hull
    kept up between them; the last lane only entered (its arrival is the
    caller's: REGULUS goes to RESULT) -> the path, or None"""
    path = lane_path(g, g["home"], dest)
    o = S.offs_of
    hull = state_read(m, p, o("phull"), 2)
    for a, b in zip(path, path[1:-1]):
        tanks_full(m, p)
        if fly_lane(m, p, tag, g, a, to=b) is None:
            return None
        state_poke(m, p, o("phull"), hull)
    tanks_full(m, p)
    lane_go(m, p, path[-1])
    return path


def jump_ok(m, p):
    """(27.5) A run's jump tank at least the dearest lane's 3 units (its
    capacity when it holds fewer), the guest paused for the poke"""
    m.pause()
    try:
        nvo, o = (p.block()["segs"]["STATE"] << 4) + K["RRST_NAV"], S.nvb()
        if m.read(nvo + o["FLAGS"], 1)[0] & N.NVF_FUEL and m.read(nvo + o["JFUEL"], 1)[0] < 3:
            m.write(nvo + o["JFUEL"], m.read(nvo + o["JCAP"], 1))
    finally:
        m.run()


def tanks_full(m, p):
    """fuel_full on the running guest: a lane costs 1-3 units at its entry
    (27.3) and a WREN's tank holds four, so a path of more lanes is refused
    NO JUMP FUEL - fly_to is not about fuel (regulus-fuel is)"""
    m.pause()
    try:
        fuel_full(m, p.block()["segs"]["STATE"] << 4)
    finally:
        m.run()


def link(m, p, name):
    seg = p.block()["segs"]["SCENE"]
    return m.read((seg << 4) + K["RRSL"] + K[name], 1)[0]


def map_f10(m, p, tag, meta):
    """F10 on the system MAP (18.22, RR_ABI 31): SCR's link RRSL_SAVE and a
    SYSTEM frame's save - RUN SAVED, the record save_bytes; then the save
    note HOLDS the message line (RRSL_NHOLD) against a hail raised under it
    (SCR's nv_hdue moved to 18 ticks on), and NAV's hail line comes back
    when the note's time is up"""
    L = "build/rrscr.lst"
    hk, hsaid = bss_off(L, r"mov \[nv_hk\], bx"), bss_off(L, r"mov byte \[nv_hsaid\], 1")
    hdue, now = bss_off(L, r"mov \[nv_hdue\], ax"), bss_off(L, r"mov \[nv_now\], dx")
    # (RR_ABI 72: the run starts DOCKED and its LEAVE launches from the station
    # it arrived at - HERE does not change, so SCR holds no arrival's hail.
    # The hold is about a save note over A hail: SCR's last HERE forgotten,
    # its next frame takes the station's hail as an arrival's. And since the
    # conversation wave (RR_SIMVER 38, REGULUS-SPEC 20.7) a GREETED station
    # raises no hail at all, and the docked start greets home: the hold's case
    # is now an UNGREETED station's hail, so the run's station records are
    # cleared - home not yet greeted, as a station first arrived at - and put
    # back once the hold is proved, so dock_f10's C is the viewfinder's)
    stns = state_read(m, p, K["RRST_RUN"] + G.run_at("run_stns"), R.STNREC_BYTES)
    m.pause()
    try:
        m.write((p.block()["segs"]["STATE"] << 4) + K["RRST_RUN"] + G.run_at("run_stns"),
                bytes(R.STNREC_BYTES))
        m.write((p.block()["slots"]["M3"][0] << 4)
                + bss_off(L, r"mov \[nv_lhere\], al"), b"\xFE")
    finally:
        m.run()
    try:
        M.until(m, lambda mm: struct.unpack("<H", bytes(mm.read(
            (p.block()["slots"]["M3"][0] << 4) + hk, 2)))[0] != 0,
            "the station's hail", guest=10.0)
    except M.MartyError:
        pass
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 10.0)
    p.wait_ticks(3)
    NK.key(p, "F10", "F10 on the map: the run saved IN PLACE (REGULUS-SPEC 19.12.2)")
    try:
        M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "RUN SAVED", guest=8.0)
    except M.MartyError:
        pass
    why, rec = rrec(p)
    want = save_want(at_clock(run_block(m, p), rec), meta)
    check(b"RUN SAVED" in note(m, p) and why == R.SW_OK and rec == want,
          "%s: F10 on the map: the note %r, the record (why %d) %s save_bytes" % (
              tag, note(m, p), why, "equal to" if rec == want else "NOT"))
    check(link(m, p, "RRSL_SAVE") == 0 and link(m, p, "RRSL_NHOLD") == 1,
          "%s: F10 on the map: the link's SAVE %d NHOLD %d (want 0, 1: taken, the line "
          "held)" % (tag, link(m, p, "RRSL_SAVE"), link(m, p, "RRSL_NHOLD")))
    check(p.block()["mode"] == K["RRMO_MAP"], "%s: F10 on the map: still the map (mode %d; "
          "it went back to SYSTEM to save until 19.12.2)" % (tag, p.block()["mode"]))
    NK.key(p, "KeyM", "M: back from the map")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the map", 10.0)
    m.pause()
    try:
        seg, mid = p.block()["slots"]["M3"]
        base = seg << 4
        k = struct.unpack("<H", bytes(m.read(base + hk, 2)))[0]
        t = struct.unpack("<H", bytes(m.read(base + now, 2)))[0]
        m.write(base + hsaid, b"\0")
        m.write(base + hdue, struct.pack("<H", (t + 18) & 0xFFFF))
    finally:
        m.run()
    check(mid == K["RRM_SCR"] and k != 0, "%s: no hail held at the station (SCR %d, nv_hk "
          "%04X): the hold is not tried" % (tag, mid, k))
    raised, kept, n = False, True, b""
    for _ in range(60):                 # (read paused: the three of one frame)
        p.wait_ticks(1)
        m.pause()
        try:
            h, r, nt = link(m, p, "RRSL_NHOLD"), link(m, p, "RRSL_HSAID"), note(m, p)
        finally:
            m.run()
        if not h:
            break
        raised |= r == 1
        if b"RUN SAVED" not in nt:
            kept, n = False, nt
    check(raised and kept, "%s: the save note under a hail: the hail %s, the note %s (%r) - "
          "want RUN SAVED held while RRSL_NHOLD is (18.22)" % (
              tag, "raised" if raised else "NOT raised", "kept" if kept else "REPLACED", n))
    RF.shot(m, tag, "s5b-map-f10-held")
    try:
        M.until(m, lambda mm: link(mm, p, "RRSL_NHOLD") == 0, "the hold's end", guest=10.0)
        M.until(m, lambda mm: b"C:ANSWER" in note(mm, p), "the hail's line", guest=3.0)
    except M.MartyError:
        pass
    check(b"C:ANSWER" in note(m, p), "%s: the hold's end: the note %r (want the hail's "
          "<NAME> C:ANSWER back)" % (tag, note(m, p)))
    state_poke(m, p, K["RRST_RUN"] + G.run_at("run_stns"), stns)   # (greeted again)


def rehail_dock(m, p, tag):
    """C at a GREETED station IN A RUN, then REQUEST DOCKING -> STATION.
    Since RR_ABI 98 (REGULUS-SPEC 21.3, 20.7) C there is no longer the
    viewfinder's hail (mode PANEL; that is a Skirmish's now) but the
    station's FACTION's RE-HAIL: mode HOLD, STN's talk at node
    START(<its STN talk>, "REHAIL"), whose first choice is REQUEST DOCKING
    (`dock`: mode STATION). Enter finishes the typing, the next takes the
    choice. Checks the talk block (the speaker a station, the node the
    re-hail of the station's own faction) on the way."""
    import rrfac as F
    import rrtalk as TK
    NK.key(p, "KeyC", "C: the greeted station's re-hail")
    p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the re-hail (HOLD)", 20.0)
    p.wait_ticks(6)
    tb = state_read(m, p, K["RRST_TALK"], 4)
    poi = tb[K["RRTB_SID"]]
    sy = state_read(m, p, K["RRST_SYS"], 16 + 16 * (poi + 1))
    fac = sy[16 + 16 * poi + 10]
    want = TK.START(F.talk_tables()[0][fac if fac < F.F_N else 0], "REHAIL")
    check(tb[K["RRTB_SPK"]] == K["RRTS_STN"] and tb[K["RRTB_NODE"]] == want,
          "%s: C at a greeted station: the talk's speaker %d, node %d (want a station's, "
          "its faction's REHAIL %d)" % (tag, tb[K["RRTB_SPK"]], tb[K["RRTB_NODE"]], want))
    for _ in range(3):
        NK.key(p, "Enter", "Enter: the text out, then REQUEST DOCKING")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "STATION", 6.0)
            break
        except M.MartyError:
            pass


def hail_dock(m, p, tag):
    """C at a station NOT YET GREETED this run, then its opener's REQUEST
    CLEARANCE, CLEARED's DOCK -> STATION. A run greets a station (its node
    and POI, RRRN_STNS) at its first docking, so the first C there is the
    station's HAIL (REGULUS-SPEC 20.7, 21.3): its faction's STN talk at
    HAIL<1 + (mix(sysseed, poi + 1) >> 8) mod 3> - SCR's nv_tkstn - and not
    rehail_dock's REHAIL. A mission's step at a system the run never docked
    in (24.4.1.1's forward routes: m3's claim in the rival's system) is
    this case. Checks the talk block on the way."""
    import rrfac as F
    import rrtalk as TK
    NK.key(p, "KeyC", "C: the station's hail")
    p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the hail (HOLD)", 20.0)
    p.wait_ticks(6)
    tb = state_read(m, p, K["RRST_TALK"], 4)
    poi = tb[K["RRTB_SID"]]
    sy = state_read(m, p, K["RRST_SYS"], 16 + 16 * (poi + 1))
    fac = sy[16 + 16 * poi + 10]
    name = F.talk_tables()[0][fac if fac < F.F_N else 0]
    v = (G.mix(struct.unpack("<H", sy[10:12])[0], poi + 1) >> 8) % F.HAILS
    want = TK.START(name, "HAIL%d" % (v + 1))
    check(tb[K["RRTB_SPK"]] == K["RRTS_STN"] and tb[K["RRTB_NODE"]] == want,
          "%s: C at an ungreeted station: the talk's speaker %d, node %d (want a station's, "
          "its faction's HAIL%d %d)" % (tag, tb[K["RRTB_SPK"]], tb[K["RRTB_NODE"]], v + 1, want))
    for _ in range(6):
        NK.key(p, "Enter", "Enter: the text out, REQUEST CLEARANCE, DOCK")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "STATION", 6.0)
            break
        except M.MartyError:
            pass


def dock_f10(m, p, tag, meta):
    """The DOCK in a run (RR_ABI 72, 17.10; was 18.22's F10 in the placeholder
    dock): C at the greeted station - its faction's RE-HAIL since RR_ABI 98
    (rehail_dock; the viewfinder's hail before), REQUEST DOCKING - the
    STATION screen; Esc LEAVEs - SYSTEM, RUN SAVED (the save on the way
    out), the record save_bytes"""
    rehail_dock(m, p, tag)
    if not check(p.block()["mode"] == K["RRMO_STATION"], "%s: REQUEST DOCKING gave mode "
                 "%d, not STATION" % (tag, p.block()["mode"])):
        return
    p.wait_ticks(10)
    before = rrec(p)[1]
    NK.key(p, "Escape", "LEAVE the station")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 10.0)
    try:
        M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "RUN SAVED", guest=8.0)
    except M.MartyError:
        pass
    why, rec = rrec(p)
    want = save_want(at_clock(run_block(m, p), rec), meta)
    check(b"RUN SAVED" in note(m, p) and why == R.SW_OK and rec == want and rec != before,
          "%s: LEAVE at the station: the note %r, the record (why %d) %s save_bytes, %s" % (
              tag, note(m, p), why, "equal to" if rec == want else "NOT",
              "written" if rec != before else "NOT WRITTEN AGAIN"))
    RF.shot(m, tag, "s5c-dock-leave")


SHIP_POKE = dict(phull=77, pammo=(0, 1), pflare=1)      # a worn fighter (18.22)


def state_read(m, p, off, n):
    return bytes(m.read((p.block()["segs"]["STATE"] << 4) + off, n))


def ship_now(m, p):
    """(class, hull, the mounts' rounds, flares) of FLT's block"""
    sim = state_read(m, p, 0, S.STATE_SIZE)
    cls = state_read(m, p, K["RRST_SCEN"] + K["RRSN_PLAYER"], 1)[0]
    o = S.offs_of
    return (cls, struct.unpack_from("<H", sim, o("phull"))[0],
            tuple(sim[o("pammo"):o("pammo") + 2]), sim[o("pflare")])


def _ship_want(cls):
    """The worn ship as FLT keeps it: the hull and the flares as poked, each
    rack the RACKS' REFILL's (REGULUS-SPEC 12.7.11, rrsim.reload) - a SYSTEM
    flight with no enemy tops a short rack up from the record's reserve at
    the end of the next tick, so the poked (0, 1) is (0, 2) before the lane
    (WREN: rack 2, reserve 6). The flares have no reserve."""
    f = R.ship_fresh(cls)
    am = tuple(min(f["ammo"][n], a + f["rsv"][n]) if f["ammo"][n] else a
               for n, a in enumerate(SHIP_POKE["pammo"]))
    return (cls, SHIP_POKE["phull"], am, SHIP_POKE["pflare"])


SHIP_WANT = _ship_want(S.player_class("WREN"))   # (H1: a NEW RUN flies the starter, the one class a new pilot owns)


def save_one(tag, machine, fence=False):
    SP, SH = _maps()
    nf = len(FAILS)
    lst = "build/regulus.lst"
    svc_back = after_call(lst, r"call \[rr_svtab \+ bx\]")
    load_back = after_call(lst, r"call rr_rload\b")
    meta = new_meta()
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = door(ui, m, w)
        # 1. NO SAVE: slot 1 EMPTY, its first choice NEW RUN (19.7.4: the
        # folder listed, no slot file in it)
        fw, sw = sav(p)[:2]
        check(fw == K["RRRW_OK"] and sw == [R.SW_EMPTY] * R.SLOTS,
              "%s: a fresh disk: the folder's why %d, the slots %r (want OK, nine EMPTY)"
              % (tag, fw, sw))
        box_is(m, p, SH, tag, "a fresh disk")
        RF.shot(m, tag, "s0-title-nosave")
        title_new(m, p, SH, tag, "no save")
        # 2. NEW RUN 2A17 - NO write at its start (RR_ABI 104, 18.22.1: the
        # slot EMPTY while the run sits docked); LEAVE's launch writes it LIVE
        # (the session's first write: the whole file) - one LANE flown (G6:
        # node, from, jumps and visited move at the arrival) - F10 inside it
        # refused - and 2 kills poked; then F10
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17")
        if fly_run(m, p, tag, 0x2A17, None, docked=True) is None:
            return
        g = G.galaxy(0x2A17)
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(4)
        intro_past(m, p)
        fw, sw = sav(p)[:2]
        check(fw == K["RRRW_OK"] and sw == [R.SW_EMPTY] * R.SLOTS
              and p.block()["mode"] == K["RRMO_STATION"],
              "%s: NEW RUN docked at home: the folder's why %d, the slots %r, mode %d (want "
              "NOTHING written yet - RR_ABI 104: the launch's save is the first)"
              % (tag, fw, sw, p.block()["mode"]))
        spine = p.block()["spine"]
        r = timed(m, spine, SP["rr_rwrite"], svc_back,
                  lambda: m.key("Escape"), "LEAVE's write")
        cost(tag, "LEAVE's save, NEW RUN's first (slot 1's file made: the whole file)", r)
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        try:
            M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "LEAVE's save", guest=8.0)
            M.until(m, lambda mm: link(mm, p, "RRSL_NHOLD") == 0, "the note to go", guest=8.0)
        except M.MartyError:
            pass
        why, rec = rrec(p)
        wy, rc = R.load_slot(rec, 1)
        hs = R.first_station(bytes(G.new_run(0x2A17)[2]))
        rb = rc["run"] if wy == R.SW_OK else bytes(R.RUN_SAVED)
        check(why == R.SW_OK and wy == R.SW_OK and rc["state"] == R.SS_LIVE
              and rc["meta"] == meta and rb[G.run_at("run_flags") + 1] == 0
              and not rb[G.run_at("run_flags")] & (G.RUNF_SAVE | G.RUNF_FRESH)
              and G.run_place(rb)[0] == hs,
              "%s: LEAVE: slot 1 (why %d, rrship %d) is not NEW RUN's LIVE record in flight "
              "at the home station %d (META %r, DOCK %d, flags %02X, place %r)"
              % (tag, why, wy, hs, rc and rc.get("meta"), rb[G.run_at("run_flags") + 1],
                 rb[G.run_at("run_flags")], G.run_place(rb)))
        # the SHIP (18.22): worn before the lane, so the lane must carry it
        # and the save and CONTINUE give it back
        o = S.offs_of
        state_poke(m, p, o("phull"), struct.pack("<H", SHIP_POKE["phull"]))
        state_poke(m, p, o("pammo"), bytes(SHIP_POKE["pammo"]))
        state_poke(m, p, o("pflare"), bytes([SHIP_POKE["pflare"]]))
        to = fly_lane(m, p, tag, g, g["home"], f10=True)
        if to is None:
            return
        check(ship_now(m, p) == SHIP_WANT, "%s: the ship after the lane %r (want %r: a lane "
              "carries FLT's ship)" % (tag, ship_now(m, p), SHIP_WANT))
        state_poke(m, p, K["RRST_RUN"] + G.run_at("run_kills"), struct.pack("<H", 2))
        p.wait_ticks(200)                # (the arrival's COMMS lines gone: on
                                         # Hercules they cover the note)
        spine = p.block()["spine"]
        r = timed(m, spine, SP["rr_rwrite"], svc_back,
                  lambda: m.key("F10"), "F10's write")
        cost(tag, "F10's save (a later one: the cluster in place)", r)
        try:
            M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "RUN SAVED", guest=6.0)
        except M.MartyError:
            pass
        check(b"RUN SAVED" in note(m, p), "%s: F10: the note %r (want RUN SAVED)"
              % (tag, note(m, p)))
        f0 = p.block()["frames"]        # (the note on the glass: two frames drawn)
        p.wait(lambda d: d["frames"] >= f0 + 2, "two frames", 6.0)
        RF.shot(m, tag, "s1-saved")
        why, rec = rrec(p)
        want = save_want(at_clock(run_block(m, p), rec), meta)
        check(why == R.SW_OK and rec == want, "%s: F10: the record (why %d) is not "
              "rrship.slot_bytes of the block (first difference at %s)" % (
                  tag, why, next((i for i in range(len(want)) if rec[i] != want[i]), None)))
        sh = rec[R.SL_RUN + G.run_at("run_ship"):R.SL_RUN + G.run_at("run_ship") + 16]
        check(sh[0] == 1 and (sh[1], struct.unpack_from("<H", sh, 2)[0], tuple(sh[8:10]),
                              sh[10]) == SHIP_WANT,
              "%s: F10: the record's SHIP %s (want SET, %r: rrgal.ship_record)"
              % (tag, sh.hex(), SHIP_WANT))
        # 3. Esc: LEAVE? (19.12.2), Esc again: SAVING RUN, the save, the
        # title - CONTINUE live
        check(leave_q(p)["paused"], "%s: Esc in a run's flight asked LEAVE? (paused)" % tag)
        r = timed(m, spine, SP["rr_rwrite"], svc_back,
                  lambda: m.key("Escape"), "Esc's write")
        cost(tag, "Esc's save (in place: the cluster)", r)
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        p.wait_ticks(3)
        why, rec = rrec(p)
        wy, rc = R.load_slot(rec, 1)
        check(why == R.SW_OK and wy == R.SW_OK and rc["state"] == R.SS_LIVE,
              "%s: Esc: the slot why %d, rrship reads it %d (want a LIVE run)" % (tag, why, wy))
        box_is(m, p, SH, tag, "after Esc")
        RF.shot(m, tag, "s2-title-live")
        # 4. out of the bracket: the file on B: is the record
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        import tempfile
        from arcimport import fat_cat
        with tempfile.TemporaryDirectory() as td:
            back = os.path.join(td, "b.img")
            m.pause()
            m.flush(1, back)
            m.run()
            disk = fat_cat(back, "SYSTEM/APPDATA/REGULUS1.SAV")
            check(disk == rec and disk_slots(back) == {1: rec}
                  and fat_cat(back, "SYSTEM/APPDATA/REGULUS.SAV") is None,
                  "%s: SYSTEM\\APPDATA\\REGULUS1.SAV on B: (%s bytes) is not the spine's "
                  "record, or another slot file is there (19.7.4)" % (
                      tag, None if disk is None else len(disk)))
            check(fat_cat(back, "SYSTEM/APPDATA/REGULUS.RUN") is None,
                  "%s: a REGULUS.RUN was written (19.7: nothing reads or writes it)" % tag)
            if fence and disk is not None:
                doctored(tag, machine, back, disk)
        # 5. the window closed and opened again: the LOAD, timed
        seg = p.block()["spine"]
        ui.close(w)
        ui.still()
        r = timed(m, seg, SP["rr_rload"], load_back,
                  lambda: ui.open("REGULUS.O88", expect=None), "the load")
        cost(tag, "the load (the window opened)", r)
        w = ui.wait_window(rrprobe.TITLE)
        p = door(ui, m, w)
        why, rec2 = rrec(p)
        check(why == R.SW_OK and rec2 == rec, "%s: opened again: the slot why %d, %s the "
              "file" % (tag, why, "equal to" if rec2 == rec else "NOT"))
        box_is(m, p, SH, tag, "opened again")
        # 6. CONTINUE: the same galaxy, node, station and SHIP - SETUP's YOU
        # row made a GUNSHIP first, so the class must come from the record
        m.pause()
        try:
            seg, _mid = p.block()["slots"]["M1"]
            m.write((seg << 4) + SH["sh_pl"], b"\x01")
        finally:
            m.run()
        # CONTINUE's Enter and its first frames, the mode set's draw included:
        # nobody in the TGT well (12.8.1: it was KRAG on a fresh door)
        tgt_quiet(m, p, tag, "CONTINUE's first frames", go=lambda: m.key("Enter"),
                  mode=K["RRMO_SYSTEM"], frames=12)
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1] == K["RRM_NAV"],
               "CONTINUE's flight", 40.0)
        p.wait_ticks(4)
        st, nv, d, raw = NK.whole(m, p)
        if wy == R.SW_OK:
            gg, wb, wr = G.continue_run(rc)
            blk = raw[K["RRST_RUN"]:K["RRST_RUN"] + len(wb)]
            blk = at_clock(blk, save_want(wb, meta))
            k = next((i for i in range(len(wb)) if blk[i] != wb[i]), None)
            check(k is None, "%s: CONTINUE: the block differs from rrgal.continue_run at %s"
                  % (tag, k))
            sy = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
            check(sy[:len(wr)] == wr and not any(sy[len(wr):]),
                  "%s: CONTINUE: RRST_SYS is not the saved node's system" % tag)
            node = wb[G.run_at("run_node")]
            sx = G.generate(G.node_context(gg, node))
            hi, _P = G.continue_place(wb, sx)       # (RR_ABI 104, 18.22.1: WHERE
            hk = sx["pois"][hi]["kind"] if hi is not None else 0    # it was saved -
            check(hi is not None and nv.here == hi and st.lkind == hk   # the lane's
                  and hk == N.K_GATE and nv.mode == N.NM_AREA,          # far gate -
                  "%s: CONTINUE: NAV here %d mode %d, the local object %d (want node %d's "  # never
                  "POI %s where it was saved, a GATE, AREA - not the first station)"    # the
                  % (tag, nv.here, nv.mode, st.lkind, node, hi))   # first station)
            check(node == to and node != g["home"],
                  "%s: CONTINUE at node %d (want %d, the lane's far end)" % (tag, node, to))
            cls = G.ship_class(wb, S.player_class("CORSAIR"))   # (a CLASS: 23)
            fresh = S.pack(S.new_system(cls))
            app = G.ship_apply(G.ship_derive(fresh, wb, cls), wb, cls)  # (RR_ABI 72:
            got = raw[:S.STATE_SIZE]                    # the derived ship, its load)
            pst = S.offs_of("pstat")
            ok = all(got[S.offs_of(f):S.offs_of(f) + n] == app[S.offs_of(f):S.offs_of(f) + n]
                     for f, n in (("phull", 2), ("pammo", 2), ("pflare", 1)))
            check(ok and ship_now(m, p) == SHIP_WANT and got[pst:pst + S.STAT_SIZE]
                  == app[pst:pst + S.STAT_SIZE],
                  "%s: CONTINUE: the ship %r (want %r, the derived ship - rrgal.ship_derive, ship_apply - "
                  "though SETUP's YOU row is a gunship)" % (tag, ship_now(m, p), SHIP_WANT))
        RF.shot(m, tag, "s3-continued")
        comms_quiet(m, p, tag, "CONTINUE")
        # 6b. Esc INSIDE a lane: saved as the node it left (the lane is not
        # crossed until the arrival, 18.22), the title; C back to that node
        jump_ok(m, p)                   # (27.5: the tank topped up first)
        b0 = bytearray(run_block(m, p))
        nv0 = NK.nav_now(m, p)
        lane_go(m, p, g["nodes"][to]["nb"][0])
        leave_q(p, "Esc in the lane: LEAVE?")
        NK.key(p, "Escape", "LEAVE? Esc: yes")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE from the lane", 20.0)
        p.wait_ticks(3)
        why, rec = rrec(p)
        wy, rc = R.load_slot(rec, 1)
        if nv0.flags & N.NVF_FUEL:      # (F1, 27.3: the lane's cost is
            sa = G.run_at("run_ship")   # charged at its ENTRY, and the save
            sh = R.ship_unpack(bytes(b0[sa:sa + R.SHIP_SIZE]))   # takes the
            sh["jfuel"] = nv0.jfuel - G.cost_ab(g, to, g["nodes"][to]["nb"][0])  # tanks as
            sh["sfuel"] = nv0.sfuel                              # NAV has them)
            b0[sa:sa + R.SHIP_SIZE] = R.ship_pack(sh)
        check(wy == R.SW_OK and rc["run"][G.run_at("run_node")] == to
              and rc["run"][:G.run_at("run_clock")] == b0[:G.run_at("run_clock")]
              and rc["run"][G.run_at("run_kills"):] == b0[G.run_at("run_kills"):G.run_at(G.RUN_SAVED)],
              "%s: Esc in a lane: the record (why %d) is not the run as it left node %d"
              % (tag, wy, to))
        order = []                      # (NAV resident: the TICK made it
        gen_cycles(m, p, p.block()["slots"]["M2"][0],  # before the fix)
                   lambda: m.key("Enter"), "rg_cont", order)
        check(order[:2] == ["gen", "video"], "%s: CONTINUE with NAV resident: %r - want "
              "the galaxy made BEFORE the cockpit's mode set (18.22)" % (tag, order))
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1] == K["RRM_NAV"],
               "CONTINUE's flight", 40.0)
        p.wait_ticks(4)
        st, nv, d, raw = NK.whole(m, p)
        if wy == R.SW_OK:
            gg, wb, wr = G.continue_run(rc)
            blk = at_clock(raw[K["RRST_RUN"]:K["RRST_RUN"] + len(wb)], save_want(wb, meta))
            sy = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
            check(blk == wb and sy[:len(wr)] == wr and wb[G.run_at("run_node")] == to,
                  "%s: CONTINUE after a lane's Esc: the block or RRST_SYS is not "
                  "continue_run's at node %d" % (tag, to))
        # 7. death: KILLED, META, RESULT's lines, CONTINUE greyed
        state_poke(m, p, S.offs_of("phull"), b"\0\0")
        p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT after the death", 30.0)
        p.wait_ticks(4)
        why, rec = rrec(p)
        dead = run_block(m, p)
        want, meta = ended(dead, meta, R.SS_KILLED)
        check(dead[:R.RUN_SAVED] == want[R.SL_RUN:R.SL_RUN + R.RUN_SAVED],
              "%s: death: the block is not run_end's" % tag)
        check(why == R.SW_OK and rec == want and rec[6] == R.SS_KILLED,
              "%s: death: the record (why %d, state %d) is not rrship.run_end's - META "
              "%r" % (tag, why, rec[6], meta))
        l1, l2 = shl_str(m, p, SH["sh_rl1"]), shl_str(m, p, SH["sh_rl2"])
        w1, w2 = G.result_lines(dead, meta["last"])
        check((l1, l2) == (w1, w2), "%s: RESULT's lines %r / %r, rrgal %r / %r"
              % (tag, l1, l2, w1, w2))
        RF.shot(m, tag, "s4-result-killed")
        NK.key(p, "Enter", "RESULT -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        p.wait_ticks(3)
        box_is(m, p, SH, tag, "after the death (LAST RUN: KILLED)")
        RF.shot(m, tag, "s5-title-killed")
        title_new(m, p, SH, tag, "after the death")
        # 8. REGULUS: the stub's end, WON
        nr_pages(m, p, "TITLE: NEW RUN (an empty slot's first choice)")
        p.wait_ticks(2)
        NK.key(p, "Enter", "NEW RUN 2A17 -> fly")
        if fly_run(m, p, tag, 0x2A17, None) is None:
            return
        try:                            # (NEW RUN's first save - LEAVE's since
            M.until(m, lambda mm: b"RUN SAVED" in note(mm, p), "NEW RUN's save",
                    guest=8.0)          # RR_ABI 104 - and its note's hold gone:
            M.until(m, lambda mm: link(mm, p, "RRSL_NHOLD") == 0,  # so the map's RUN
                    "NEW RUN's note to go", guest=8.0)  # SAVED is its own, not that one)
        except M.MartyError:
            pass
        meta = R.load_slot(rrec(p)[1], 1)[1]["meta"] if rrec(p)[0] == R.SW_OK else meta
        map_f10(m, p, tag, meta)
        dock_f10(m, p, tag, meta)
        s6 = K["RRST_RUN"] + K["RRRN_MLOG"] + K["ML_PLAYER"] * K["ML_SIZE"]
        state_poke(m, p, s6, bytes(1))  # (REGULUS-SPEC 25.4: the END MISSION DONE -
        state_poke(m, p, K["RRST_RUN"] + K["RRRN_MFLAGS"], bytes([K["RRMG_EGIVEN"]]))
        path = fly_to(m, p, tag, g, g["regulus"])   # this row is about the save, so no
        if path is None:                # gate talk at the entry and the sphere the end)
            return
        # the node's entry is not the end (REGULUS-SPEC 18.26.4, GENVER 9):
        # the run flies the Regulus system like any other until NAV is in
        # AREA at REGULUS, the sphere (RG_FINAL, 25.8) - so the arrival, CALM (the jump from
        # the gate crosses the system's zones, and this row is about the
        # save, not interceptions or encounters), and the map's J there
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival at REGULUS", 40.0)
        M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out's end",
                guest=20.0)
        check(run_block(m, p)[G.run_at("run_node")] == g["regulus"]
              and p.block()["mode"] == K["RRMO_SYSTEM"],
              "%s: the entry at REGULUS ended the run (mode %d): the end is at the sphere "
              "(18.26.4)" % (tag, p.block()["mode"]))
        calm(m, p, None)
        map_jump_to(m, p, tag, N.REG_FINAL)
        p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT at the sphere", 120.0)
        p.wait_ticks(4)
        why, rec = rrec(p)
        won = run_block(m, p)
        want, meta = ended(won, meta, R.SS_WON)
        check(won[G.run_at("run_node")] == g["regulus"]
              and won[G.run_at("run_from")] == path[-2]
              and struct.unpack_from("<H", won, G.run_at("run_jumps"))[0] == len(path) - 1,
              "%s: REGULUS by %d lanes %r: the block's node %d from %d jumps %d" % (
                  tag, len(path) - 1, path, won[G.run_at("run_node")],
                  won[G.run_at("run_from")],
                  struct.unpack_from("<H", won, G.run_at("run_jumps"))[0]))
        check(why == R.SW_OK and rec == want and rec[6] == R.SS_WON
              and meta["runs"] == 2 and meta["deaths"] == 1 and meta["wins"] == 1,
              "%s: REGULUS: the record (state %d) is not rrship.run_end's (WON) - META %r"
              % (tag, rec[6], meta))
        RF.shot(m, tag, "s6-result-regulus")
        NK.key(p, "Enter", "RESULT -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        p.wait_ticks(3)
        box_is(m, p, SH, tag, "after REGULUS (LAST RUN: REGULUS)")
        title_new(m, p, SH, tag, "after REGULUS")
        NK.key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))
    if len(FAILS) == nf:
        print("regulusgen: %s: the run save in slot 1 - EMPTY, NEW RUN's, F10's and Esc's "
              "records equal rrship's and the file, the load, CONTINUE equal continue_run, "
              "KILLED's and REGULUS's records and META" % tag, flush=True)


def doctored(tag, machine, img, good):
    """THE FENCE on the guest: REGULUS1.SAV with one META byte changed (the
    sum not made good) on a SCRATCH copy of B: -> slot 1 read at the launch
    (the selection) and SLOT DAMAGED, zero in memory, NEW RUN its first
    choice"""
    from os88fat import Fat12
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        bad = os.path.join(td, "bad.img")
        shutil.copy(img, bad)
        v = Fat12(bad)
        data = bytes(v.img)
        at = data.find(good)
        if not check(at > 0 and data.count(good) == 1, "%s: the fence: the file's bytes are "
                     "not once on the scratch image" % tag):
            return
        v.img[at + R.SL_META] ^= 0x40
        v.save()
        _, SH = _maps()
        check(R.load_file(bytes(v.img[at:at + R.SL_SIZE]), 1)[0] == R.SW_BAD,
              "%s: the fence: rrship does not refuse the doctored slot" % tag)
        with os88ui.boot(RF.SYSIMG, apps=bad, machine=machine, quick=True,
                         verbose=False) as ui:
            m = ui.m
            ui.open_drive("B")
            ui.still()
            w = ui.open("REGULUS.O88")
            p = door(ui, m, w)
            why, rec = rrec(p, 1)
            check(why == R.SW_BAD and not any(rec), "%s: the fence: a doctored slot gave why "
                  "%d (want BAD, the record zero)" % (tag, why))
            box_is(m, p, SH, tag, "a doctored slot (SLOT DAMAGED)")
            RF.shot(m, tag, "s7-title-refused")
            title_new(m, p, SH, tag, "a doctored slot")
            NK.key(p, "Escape", "out")
            p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)


# =============================================================================
# THE SAVE SLOTS (the row `regulus-slots`, REGULUS-SPEC 19.7, Wave H1): the
# front screen by keys - nine slots, NEW RUN in one, another independent of
# it, the selection kept across sessions, CONTINUE, ABANDON paid as a death,
# a delete after its confirmation, a doctored slot refused alone
# =============================================================================

def slot_key(m, p, SH, tag, n, rest=None):
    """`n` typed on the title: the slot SELECTED with no disk call (19.7.4: a
    key reads nothing - the box says SLOT n and SAVED for a file not read)
    and its box drawn. `rest` (SP, the cost's label): the slot is a FILE and
    is RESTED on - its file read once, SH_TREST after the key, timed (the
    breakpoint armed BEFORE the key: the rest is 0.33 s of the guest's) -
    and then its record is CUR and the box its details"""
    if rest is not None:
        SP, what = rest
        check(sav(p)[1][n - 1] == K["RRSW_FILE"], "%s: slot %d is not a FILE not read "
              "before the rest (%d)" % (tag, n, sav(p)[1][n - 1]))
        seg = p.block()["spine"]
        back = after_call("build/regulus.lst", r"call \[rr_svtab \+ bx\]")
        m.disk(reset=True)
        m.breakpoints([{"type": "execseg", "seg": seg, "off": SP["rr_sload"]}])
        r = None
        try:
            NK.key(p, "Digit%d" % n, "SLOT %d" % n)
            M.until(m, lambda mm: mm.stopped(), "the rest's read to start", guest=30.0)
            dk = m.disk()
            check(not dk.get("reads") and not dk.get("writes"),
                  "%s: selecting slot %d touched the disk before its rest: %r (19.7.4)"
                  % (tag, n, {k: v for k, v in dk.items() if not isinstance(v, (list, dict))}))
            m.disk(reset=True)
            c0 = int(m.status()["cycles"])
            m.breakpoints([{"type": "execseg", "seg": seg, "off": back}])
            m.run()
            M.until(m, lambda mm: mm.stopped(), "the rest's read to end", guest=30.0)
            r = (int(m.status()["cycles"]) - c0, m.disk())
        except M.MartyError as e:
            check(False, "%s: the rest's read: %s" % (tag, e))
        finally:
            m.breakpoints([])
            if m.stopped():
                m.run()
        cost(tag, what, r)
        p.wait_ticks(3)
        check(selected(p) == n, "%s: %d on the title selected slot %d" % (tag, n, selected(p)))
        check(rrec(p, n)[0] == R.SW_OK and sav(p)[2] == n,
              "%s: slot %d rested on: why %d, CUR %d (want its record read, OK)"
              % (tag, n, rrec(p, n)[0], sav(p)[2]))
        box_is(m, p, SH, tag, "slot %d rested on (read)" % n)
        return
    m.disk(reset=True)
    NK.key(p, "Digit%d" % n, "SLOT %d" % n)
    p.wait_ticks(3)
    dk = m.disk()
    check(selected(p) == n, "%s: %d on the title selected slot %d" % (tag, n, selected(p)))
    check(not dk.get("reads") and not dk.get("writes"),
          "%s: selecting slot %d touched the disk: %r (19.7.4: no disk read per key)"
          % (tag, n, {k: v for k, v in dk.items() if not isinstance(v, (list, dict))}))
    box_is(m, p, SH, tag, "slot %d selected" % n)


def seed_set(m, p, SH, gseed, tag="seed"):
    """NEW RUN's galaxy seed: SHL's sh_rseed (2A17h from its INIT), which
    DEBUG mode's NEW RUN keeps as it is (nr_pages turns DEBUG on; 18.17 -
    the seed a player types there, sh_hexkey's) - written `gseed` when it
    is another, read back. A row whose premise is a galaxy's content picks
    its seed from the model (tests/regulusseed.py) and NEW RUN takes it
    here"""
    if struct.unpack("<H", shl_read(m, p, SH["sh_rseed"], 2))[0] == gseed:
        return

    def wr(mm):
        seg, mid = p.block()["slots"]["M1"]
        if mid != K["RRM_SHL"]:
            return None
        mm.write((seg << 4) + SH["sh_rseed"], struct.pack("<H", gseed))
        return True
    M.heap_read(m, wr, "SHL's sh_rseed")
    got = struct.unpack("<H", shl_read(m, p, SH["sh_rseed"], 2))[0]
    check(got == gseed, "%s: NEW RUN's seed written %04X, read back %04X" % (tag, gseed, got))


def new_run_here(m, p, SH, tag, gseed=0x2A17, timed_as=None, docked=False):
    """NEW RUN in the selected (empty) slot by keys: Enter on the first choice,
    Enter on the seed page; the run's flight -> True. Since RR_ABI 104
    (REGULUS-SPEC 18.22.1) NEW RUN writes NOTHING at its start - the run sits
    docked with its first save owed (RUNF_SAVE) and LEAVE's launch writes the
    slot. `docked`: left docked, the slot NOT yet written (checked); else
    undocked, the selected slot's record a LIVE run of `gseed`. `timed_as`
    (the spine's map, the cost's label): that first write - LEAVE's - timed"""
    title_new(m, p, SH, tag, "before NEW RUN")
    seed_set(m, p, SH, gseed, tag)
    nr_pages(m, p, "NEW RUN (the first choice)")
    p.wait_ticks(2)
    n = selected(p)
    before = rrec(p, n)
    NK.key(p, "Enter", "NEW RUN %04X -> fly" % gseed)
    if fly_run(m, p, tag, gseed, None, docked or timed_as is not None) is None:
        return False
    if docked:
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        rf = run_block(m, p)
        gs = struct.unpack_from("<H", rf, G.run_at("run_gseed"))[0]
        return check(rrec(p, n) == before and gs == gseed
                     and rf[G.run_at("run_flags")] & G.RUNF_SAVE,
                     "%s: NEW RUN docked: slot %d %s, the block's galaxy %04X, flags %02X "
                     "(want the slot untouched - its first save is the launch's - %04X, "
                     "RUNF_SAVE owed)" % (tag, n, "untouched" if rrec(p, n) == before
                                          else "WRITTEN", gs, rf[G.run_at("run_flags")],
                                          gseed))
    if timed_as is not None:
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(4)
        intro_past(m, p)
        lst = "build/regulus.lst"
        r = timed(m, p.block()["spine"], timed_as[0]["rr_rwrite"],
                  after_call(lst, r"call \[rr_svtab \+ bx\]"),
                  lambda: m.key("Escape"), "LEAVE's write (NEW RUN's first)")
        cost(tag, timed_as[1], r)
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
    # undocked, LEAVE's save has come and gone (undock waited it out) and the
    # line is the home station's hail, so the NOTE is not what says the save
    # was made (19.7.1: "the save is made and the record and file written
    # whether it is seen or not"). The RECORD is: the selected slot LIVE,
    # this galaxy's run
    try:
        M.until(m, lambda mm: rrec(p)[0] == R.SW_OK, "NEW RUN's record", guest=8.0)
    except M.MartyError:
        pass
    why, rec = rrec(p)
    wy, rc = R.load_slot(rec, selected(p)) if why == R.SW_OK else (why, None)
    gs = struct.unpack_from("<H", rc["run"], G.run_at("run_gseed"))[0] if rc else None
    return check(wy == R.SW_OK and rc["state"] == R.SS_LIVE and gs == gseed,
                 "%s: NEW RUN's save: slot %d why %d, rrship reads it %d, galaxy %s "
                 "(want a LIVE run of %04X)" % (tag, selected(p), why, wy,
                                                 "%04X" % gs if gs is not None else None,
                                                 gseed))


def hint_is(m, p, SH, tag, want, what):
    got = shl_str(m, p, SH["sh_tm"], 44) if shl_read(m, p, SH["sh_tmsg"], 1)[0] else ""
    return check(got == want, "%s: %s: the hint row %r (want %r)" % (tag, what, got, want))


def slots_one(tag, machine, fence=False):
    SP, SH = _maps()
    nf = len(FAILS)
    lst = "build/regulus.lst"
    svc_back = after_call(lst, r"call \[rr_svtab \+ bx\]")
    load_back = after_call(lst, r"call rr_rload\b")
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = door(ui, m, w)
        # 1. a fresh disk: nine EMPTY slots (no slot file), slot 1 selected,
        # nothing held
        fw, sw, cur, rec = sav(p)
        check(fw == K["RRRW_OK"] and sw == [R.SW_EMPTY] * R.SLOTS and cur == 0
              and selected(p) == 1, "%s: a fresh disk: the folder %d, the slots %r, CUR %d, "
              "slot %d (want OK, nine EMPTY, none, slot 1)" % (tag, fw, sw, cur, selected(p)))
        box_is(m, p, SH, tag, "a fresh disk")
        RF.shot(m, tag, "h1-0-fresh")
        # 2. D on an empty slot: SLOT 3 IS EMPTY; 3: slot 3, no disk
        slot_key(m, p, SH, tag, 3)
        NK.key(p, "KeyD", "D on an empty slot")
        p.wait_ticks(3)
        hint_is(m, p, SH, tag, "SLOT 3 IS EMPTY", "D on an empty slot")
        RF.shot(m, tag, "h1-1-empty3")
        # 3. NEW RUN in slot 3 (its file made: the whole record); the save
        # F10 makes, in place; Esc's, to the title: slot 3 LIVE
        if not new_run_here(m, p, SH, tag, timed_as=(SP, "NEW RUN's save in slot 3 (its "
                                                    "file made: OSAPI_FILE_WRITE)")):
            return
        meta = new_meta()
        p.wait_ticks(150)
        r = timed(m, p.block()["spine"], SP["rr_rwrite"], svc_back,
                  lambda: m.key("F10"), "F10's write")
        cost(tag, "F10's save in slot 3 (a later one: its cluster in place)", r)
        p.wait_ticks(20)
        why, rec = rrec(p, 3)
        want = save_want(at_clock(run_block(m, p), rec), meta, 3)
        check(why == R.SW_OK and rec == want, "%s: slot 3 after F10 is not rrship.slot_bytes "
              "of the block (why %d)" % (tag, why))
        to_title(p)
        p.wait_ticks(3)
        why, rec3 = rrec(p, 3)
        fw, sw, cur, _ = sav(p)
        check(why == R.SW_OK and cur == 3 and R.load_slot(rec3, 3)[1]["state"] == R.SS_LIVE
              and [k for k in range(9) if sw[k] != R.SW_EMPTY] == [2],
              "%s: Esc: slot 3 LIVE (CUR %d) and the other eight EMPTY (the slots %r)"
              % (tag, cur, sw))
        box_is(m, p, SH, tag, "slot 3 LIVE")
        RF.shot(m, tag, "h1-2-live3")
        # 4. slot 5: NEW RUN there too - slot 3 a FILE now (its record given
        # up: one record held), its file untouched (checked on the disk, 5)
        slot_key(m, p, SH, tag, 5)
        RF.shot(m, tag, "h1-3-empty5")
        if not new_run_here(m, p, SH, tag, gseed=0x2A17):
            return
        p.wait_ticks(60)
        to_title(p)
        p.wait_ticks(3)
        fw, sw, cur, rec5 = sav(p)
        check(sw[2] == K["RRSW_FILE"] and sw[4] == R.SW_OK and cur == 5
              and R.load_slot(rec5, 5)[0] == R.SW_OK,
              "%s: slot 5's run: slot 3 %d, slot 5 %d, CUR %d (want slot 3 a FILE, slot 5 "
              "its run held)" % (tag, sw[2], sw[4], cur))
        # 5. quit and launch again: the FILES are the records, the LOAD timed
        # (one directory pass, then slot 5's file: the selection, REGULUS.CFG's
        # RRO_SLOT), slot 5 held, slot 3 a FILE
        spine = p.block()["spine"]
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        ui.still()                      # (REGULUS.CFG is written after the bracket)
        import tempfile
        from arcimport import fat_cat
        with tempfile.TemporaryDirectory() as td:
            back = os.path.join(td, "b.img")
            m.pause()
            m.flush(1, back)
            m.run()
            files = disk_slots(back)
            cfg = fat_cat(back, "SYSTEM/APPDATA/REGULUS.CFG")
            check(files == {3: rec3, 5: rec5}
                  and fat_cat(back, "SYSTEM/APPDATA/REGULUS.SAV") is None,
                  "%s: the slot files on B: %r are not slot 3's and slot 5's records "
                  "(19.7.4)" % (tag, dict((n, len(b)) for n, b in files.items())))
            check(cfg is not None and cfg[4 + K["RRO_SLOT"]] == 4,
                  "%s: REGULUS.CFG's RRO_SLOT %r (want 4: slot 5)" % (tag, cfg and cfg[4:]))
            if fence and files.get(5) is not None:
                slots_doctored(tag, machine, back, files[5], rec3)
        ui.close(w)
        ui.still()
        r = timed(m, spine, SP["rr_rload"], load_back,
                  lambda: ui.open("REGULUS.O88", expect=None), "the load")
        cost(tag, "the load (the window opened: the listing, slot 5's file)", r)
        w = ui.wait_window(rrprobe.TITLE)
        p = door(ui, m, w)
        fw, sw, cur, rec = sav(p)
        check(fw == K["RRRW_OK"] and selected(p) == 5 and cur == 5 and rec == rec5
              and sw[2] == K["RRSW_FILE"] and sw[4] == R.SW_OK
              and [k for k in range(9) if sw[k] != R.SW_EMPTY] == [2, 4],
              "%s: launched again: the folder %d, slots %r, CUR %d, slot %d selected (want "
              "slot 5's record held, slot 3 a FILE)" % (tag, fw, sw, cur, selected(p)))
        box_is(m, p, SH, tag, "launched again, slot 5")
        RF.shot(m, tag, "h1-3b-launched5")
        # 6. slot 3: rested on - its file read, timed - then CONTINUE; slot 5
        # a FILE again
        slot_key(m, p, SH, tag, 3, rest=(SP, "the rest's read of slot 3 (one slot file)"))
        RF.shot(m, tag, "h1-3c-rested3")
        check(sav(p)[1][4] == K["RRSW_FILE"], "%s: slot 5 not a FILE once slot 3 is read"
              % tag)
        # ...and ENTER BEFORE THE REST on slot 5: read, the box shown, nothing
        # done; the next Enter acts (back to 3 the same way: CONTINUE)
        NK.key(p, "Digit5", "SLOT 5")
        NK.key(p, "Enter", "Enter on slot 5 not read: its read")
        p.wait_ticks(3)
        check(p.block()["mode"] == K["RRMO_TITLE"] and sav(p)[2] == 5,
              "%s: Enter on a slot not read: mode %d, CUR %d (want TITLE, slot 5 read)"
              % (tag, p.block()["mode"], sav(p)[2]))
        box_is(m, p, SH, tag, "Enter on slot 5 not read (read, nothing done)")
        NK.key(p, "Digit3", "SLOT 3")
        NK.key(p, "Enter", "Enter on slot 3 not read: its read")
        p.wait_ticks(3)
        check(rrec(p, 3) == (R.SW_OK, rec3), "%s: slot 3 read again is not its record" % tag)
        NK.key(p, "Enter", "CONTINUE (a live slot's first choice)")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1] == K["RRM_NAV"],
               "CONTINUE's flight", 40.0)
        p.wait_ticks(4)
        st, nv, d, raw = NK.whole(m, p)
        rc = R.load_slot(rec3, 3)[1]
        gg, wb, wr = G.continue_run(rc)
        blk = at_clock(raw[K["RRST_RUN"]:K["RRST_RUN"] + len(wb)], rec3)
        k = next((i for i in range(len(wb)) if blk[i] != wb[i]), None)
        check(k is None, "%s: CONTINUE slot 3: the block differs from continue_run at %s"
              % (tag, k))
        RF.shot(m, tag, "h1-4-continued3")
        to_title(p)
        p.wait_ticks(3)
        # 7. ABANDON RUN: Right, Enter - the question - Y: ABANDONED, paid
        # as a death (CROWNS), NEW RUN the first choice again
        before = rrec(p, 3)[1]
        NK.key(p, "ArrowRight", "ABANDON RUN")
        p.wait_ticks(2)
        RF.shot(m, tag, "h1-5-abandon-choice")
        NK.key(p, "Enter", "ABANDON RUN: the question")
        p.wait_ticks(3)
        nm = R.load_slot(before, 3)[1]["name"].rstrip(b"\0").decode("latin-1")
        hint_is(m, p, SH, tag, "ABANDON THE RUN AT %s?  Y/N" % nm, "ABANDON's question")
        RF.shot(m, tag, "h1-6-abandon-q")
        NK.key(p, "KeyY", "Y: abandoned")
        p.wait_ticks(10)
        why, rec = rrec(p, 3)
        want = R.run_end(R.load_slot(before, 3)[1], R.SS_ABANDONED)
        mm = R.load_slot(want, 3)[1]["meta"]
        check(why == R.SW_OK and rec == want and mm["abandons"] == 1 and mm["pts"] > 0,
              "%s: ABANDON: slot 3 (why %d) is not rrship.run_end's ABANDONED" % (tag, why))
        hint_is(m, p, SH, tag, "RUN ABANDONED  CROWNS +%d" % mm["last"], "ABANDON's answer")
        box_is(m, p, SH, tag, "after ABANDON (LAST RUN: ABANDONED, CROWNS)")
        title_new(m, p, SH, tag, "after ABANDON")
        RF.shot(m, tag, "h1-7-abandoned")
        check(sav(p)[1][4] == K["RRSW_FILE"], "%s: ABANDON in slot 3 moved slot 5" % tag)
        # 8. D: the question, a key that is not Y keeps; D, Y deletes the
        # FILE (OSAPI_FILE_DELETE)
        NK.key(p, "KeyD", "D: delete?")
        p.wait_ticks(3)
        hint_is(m, p, SH, tag, "DELETE SLOT 3?  Y DELETES  N KEEPS", "D's question")
        RF.shot(m, tag, "h1-8-delete-q")
        NK.key(p, "KeyK", "K: kept")
        p.wait_ticks(3)
        check(rrec(p, 3) == (R.SW_OK, rec), "%s: a key not Y deleted slot 3" % tag)
        NK.key(p, "KeyD", "D again")
        p.wait_ticks(3)
        r = timed(m, p.block()["spine"], SP["rr_sdel"], svc_back,
                  lambda: m.key("KeyY"), "the delete")
        cost(tag, "D, Y: slot 3's file deleted", r)
        p.wait_ticks(4)
        fw, sw, cur, rec = sav(p)
        check(sw[2] == R.SW_EMPTY and cur == 0 and not any(rec),
              "%s: D, Y: slot 3 why %d, CUR %d (want EMPTY, nothing held, zero)"
              % (tag, sw[2], cur))
        hint_is(m, p, SH, tag, "SLOT 3 DELETED", "the delete's answer")
        box_is(m, p, SH, tag, "slot 3 deleted (EMPTY)")
        RF.shot(m, tag, "h1-9-deleted")
        check(sw[4] == K["RRSW_FILE"], "%s: the delete of slot 3 moved slot 5" % tag)
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        ui.still()
        with tempfile.TemporaryDirectory() as td:
            back = os.path.join(td, "b.img")
            m.pause()
            m.flush(1, back)
            m.run()
            files = disk_slots(back)
            check(sorted(files) == [5] and files[5] == rec5,
                  "%s: after D, Y the slot files on B: are %r (want slot 5's alone: "
                  "REGULUS3.SAV deleted)" % (tag, sorted(files)))
    if len(FAILS) == nf:
        print("regulusgen: %s: the save slots - nine EMPTY, NEW RUN in slots 3 and 5 "
              "independent, their FILES and the selection kept across a launch, a slot "
              "read on the rest and on Enter, CONTINUE, ABANDON paid, D and Y deleting "
              "the file" % tag, flush=True)


def slots_doctored(tag, machine, img, good, rec3):
    """THE FENCE, a file alone: REGULUS5.SAV (slot 5, the selection) with one
    byte of its RUN part changed, the sum not made good, on a SCRATCH copy of
    B: -> slot 5 read at the launch and SLOT DAMAGED, slot 3 a FILE that a
    rest reads and CONTINUEs; then REGULUS5.SAV deleted on the host (as the
    desktop's file manager would) -> slot 5 EMPTY, the selection the
    listing's first slot file, 3, read at the launch"""
    import shutil
    import subprocess
    import tempfile
    SP, SH = _maps()
    with tempfile.TemporaryDirectory() as td:
        bad = os.path.join(td, "bad.img")
        shutil.copy(img, bad)
        b5 = bytearray(good)
        b5[R.SL_RUN + G.run_at("run_kills")] ^= 0x01
        f5 = os.path.join(td, "REGULUS5.SAV")
        open(f5, "wb").write(bytes(b5))
        subprocess.run(["mcopy", "-o", "-i", bad, f5, "::SYSTEM/APPDATA/REGULUS5.SAV"],
                       check=True, capture_output=True)
        check(R.load_file(bytes(b5), 5)[0] == R.SW_BAD,
              "%s: the fence: rrship reads the doctored file" % tag)
        with os88ui.boot(RF.SYSIMG, apps=bad, machine=machine, quick=True,
                         verbose=False) as ui:
            m = ui.m
            ui.open_drive("B")
            ui.still()
            w = ui.open("REGULUS.O88")
            p = door(ui, m, w)
            fw, sw, cur, im = sav(p)
            check(fw == K["RRRW_OK"] and selected(p) == 5 and sw[4] == R.SW_BAD
                  and sw[2] == K["RRSW_FILE"] and cur == 0 and not any(im),
                  "%s: the fence: slots %r, CUR %d (want slot 5 BAD and zeroed, slot 3 a "
                  "FILE)" % (tag, sw, cur))
            box_is(m, p, SH, tag, "a doctored slot 5 (SLOT DAMAGED)")
            title_new(m, p, SH, tag, "a doctored slot")
            RF.shot(m, tag, "h1-10-damaged5")
            slot_key(m, p, SH, tag, 3, rest=(SP, "the rest's read of slot 3 beside a "
                                                 "damaged slot 5"))
            check(shl_read(m, p, SH["sh_tlive"], 1)[0] == 1,
                  "%s: slot 3 beside a doctored slot 5 does not offer CONTINUE" % tag)
            NK.key(p, "Escape", "out")
            p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        gone = os.path.join(td, "gone.img")
        shutil.copy(img, gone)
        subprocess.run(["mdel", "-i", gone, "::SYSTEM/APPDATA/REGULUS5.SAV"],
                       check=True, capture_output=True)
        with os88ui.boot(RF.SYSIMG, apps=gone, machine=machine, quick=True,
                         verbose=False) as ui:
            m = ui.m
            ui.open_drive("B")
            ui.still()
            w = ui.open("REGULUS.O88")
            p = door(ui, m, w)
            fw, sw, cur, im = sav(p)
            check(fw == K["RRRW_OK"] and selected(p) == 3 and cur == 3 and im == rec3
                  and [k for k in range(9) if sw[k] != R.SW_EMPTY] == [2],
                  "%s: REGULUS5.SAV deleted off the desktop: slots %r, slot %d selected, CUR "
                  "%d (want slot 5 EMPTY, slot 3 - the listing's first - read)"
                  % (tag, sw, selected(p), cur))
            box_is(m, p, SH, tag, "slot 5's file deleted by hand: slot 3 selected")
            RF.shot(m, tag, "h1-11-file5-gone")
            NK.key(p, "Escape", "out")
            p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)


def scr_link(m, p):
    seg = p.block()["segs"]["SCENE"]
    return m.read((seg << 4) + K["RRSL"] + K["RRSL_LANE"], 1)[0]


DEBUG = False


def main():
    global DEBUG
    args = sys.argv[1:]
    if "--debug" in args:               # THE DEBUG PACKAGE (make RRDEBUG=1,
        args.remove("--debug")          # REGULUS-SPEC 16): Shift+F10 loads DBG
        DEBUG = True
        rrprobe.debug_package()
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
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
    if args and args[0] == "save":      # the row regulus-run-save
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    save_one(tag, machine, fence=(tag == only[0]))
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: save ok (%s)" % ", ".join(only))
        return
    if args and args[0] == "slots":     # the row regulus-slots (19.7, H1)
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    slots_one(tag, machine, fence=(tag == only[0]
                                                   and not os.environ.get("RRNOFENCE")))
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: slots ok (%s)" % ", ".join(only))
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
        full = [t for t, _ in MACHINES if t in only][:1]    # (every gate of a
        for tag, machine in MACHINES:                         # node of three
            if tag in only:                                   # lanes: the first)
                try:
                    map_one(tag, machine, full=tag in full)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    import traceback    # (which step: the row walks many)
                    traceback.print_exc()
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: map ok (%s)" % ", ".join(only))
        return
    if args and args[0] == "forms":     # the row regulus-forms (17.1.1)
        only = args[1:] or [t for t, _ in MACHINES]
        for tag, machine in MACHINES:
            if tag in only:
                try:
                    forms_one(tag, machine)
                except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                    check(False, "%s: %s" % (tag, e))
        if FAILS:
            print("regulusgen: %d FAILED" % len(FAILS))
            sys.exit(1)
        print("regulusgen: forms ok (%s)" % ", ".join(only))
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
