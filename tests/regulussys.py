#!/usr/bin/env python3
"""regulussys - THE REGULUS SYSTEM on the emulated 5150 with CGA and
Hercules and the XT with VGA, the game on its own clock (REGULUS-SPEC 18.26,
docs/plans/REGULUS-SYSTEM-PLAN.md 7; the row `regulus-system`).

For each machine: boot, open B:/REGULUS.O88, and from then on keys - with
one poke where named -

  1. SETUP (the title's QUICK SKIRMISH), Down, Down: the SYSTEM row is on
     a FIGHT AREA by default (SHL's sh_ar FA_DEFAULT, 2026-12-11); Right:
     REGULUS; Right: the GENERATED system, its
     name SHL's rg_name made for seed 1234h - `rrgal.setup_name`, KATAKOS,
     read out of SHL's bss - and Right again is the first fight area (the
     row's seven values: rrsim's FA_NPUBLIC areas, REGULUS, the generated
     one - 18.26.5); Left, Left back to REGULUS;
  2. Enter on REGULUS: mode SYSTEM, RRST_SYS is `rrnav.REGULUS` byte for
     byte (the authored body round LANEGATE, seed 5247h, tier 7, THE ORG),
     NAV at LASTPORT (the first local POI), the local object a station;
  3. the overlay on, Tab to the star, X: the deep scan is REGULUS' AUTHORED
     row (`scantext.txt`, not a template) with RANGE and DANGER live;
  4. every danger poked 0 (an interception is not this row's), the map's J
     to the star: during the jump and at the arrival RRSC_BD's kind is the
     DYSON (RRBD_DYSON, variant 0) - the sphere drawn as designed, FULL at
     the arrival (RRSF_FACET clear) - shots at the jump's start (FAR), half
     way (MID) and on arrival (NEAR);
  5. THE ENDING AT THE FINAL PLACE (18.26.4, 25.8): Esc to the title, NEW
     RUN 2A17h by keys (debug mode), out of the home station - then the
     RUN block's node poked to the galaxy's REGULUS: for 60 ticks the run
     is NOT over (it ended at its first frame before this work); NAV's HERE
     poked the sphere's (0, RG_FINAL) in AREA with the END MISSION
     standing: not over (25.4); slot 6 freed and HERE poked KEYSTONE's (3):
     not over - KEYSTONE is a waypoint now, the RED ARM of 25.8; HERE the
     sphere's again: RESULT, SHL's sh_rend 2 (REGULUS, the run won).

RED without the work: the SETUP row's values are not the fight areas,
REGULUS and the generated system with a fight the default (1); INIT with RRSNF_GEN clear copies KESTREL (2); a GENVER-0
star with no DYSON (2, 4); the run ends at the first frame (5).
RFSHOTS=dir keeps the glass (the sphere far, mid and near; SETUP on both
values).

    python3 tests/regulussys.py [cga] [herc] [vga]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
import rrtext                                               # noqa: E402

K = rrprobe.K
MACHINES = RG.MACHINES
FAILS = []
RG.FAILS = NK.FAILS = FAILS


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulussys: FAIL %s" % msg, flush=True)
    return cond


def say(tag, msg):
    print("regulussys: %s: %s" % (tag, msg), flush=True)


def authored(name):
    e = next(e for e in rrtext.load() if e["type"] == "scan" and e["name"] == name)
    return G.parse_entry(rrtext.entry(e))


def setup_row(m, p, tag, ar_shl, nm_shl):
    """1: SETUP's SYSTEM row: the five fight areas, REGULUS, the generated
    system - a FIGHT (the area FA_DEFAULT) by default (18.26.5, 2026-12-11)"""
    NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")
    NK.key(p, "Enter", "TITLE -> SETUP")
    p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
    NK.key(p, "ArrowDown", "the ENEMY row")
    NK.key(p, "ArrowDown", "the SYSTEM row")
    p.wait_ticks(2)
    ar = [RG.shl_read(m, p, ar_shl, 1)[0]]
    RF.shot(m, tag, "s0-setup-fight")
    NK.key(p, "ArrowRight", "the SYSTEM row: REGULUS")
    p.wait_ticks(2)
    ar.append(RG.shl_read(m, p, ar_shl, 1)[0])
    RF.shot(m, tag, "s0-setup-regulus")
    NK.key(p, "ArrowRight", "the SYSTEM row: the generated one")
    p.wait_ticks(3)
    ar.append(RG.shl_read(m, p, ar_shl, 1)[0])
    nm = RG.shl_read(m, p, nm_shl, 16).split(b"\0")[0].decode("ascii", "replace")
    RF.shot(m, tag, "s1-setup-generated")
    for k in ("ArrowRight", "ArrowLeft", "ArrowLeft"):     # round and back to REGULUS
        NK.key(p, k, "the SYSTEM row: " + k)
        p.wait_ticks(2)
        ar.append(RG.shl_read(m, p, ar_shl, 1)[0])
    want = G.setup_name(0x1234)
    fd, n = S.FA_DEFAULT, S.FA_NPUBLIC
    check(tuple(ar) == (fd, n, n + 1, 0, n + 1, n) and nm == want,
          "%s: SETUP's SYSTEM row: values %r by default, Right x3, Left x2 (want "
          "%r: the fight areas 0-%d, a fight by default, REGULUS, the generated "
          "system, round), the generated one named %r (want %r, rrgal.setup_name(1234h))"
          % (tag, tuple(ar), (fd, n, n + 1, 0, n + 1, n), n - 1, nm, want))
    say(tag, "SETUP: a fight by default, then REGULUS, then %s (seed 1234h), and round" % nm)


def fly_regulus(m, p, tag):
    """2: Enter on REGULUS"""
    NK.key(p, "Enter", "SETUP -> fly REGULUS")
    d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"])
               and d["bracket"], "the flight to start", 40.0)
    if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: Enter on REGULUS gave mode %d, not "
                 "SYSTEM" % (tag, d["mode"])):
        return None
    p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
    p.wait_ticks(4)
    st, nv, d, raw = NK.whole(m, p)
    got = raw[K["RRST_SYS"]:K["RRST_SYS"] + 512]
    want = G.system_bytes(N.REGULUS)
    k = next((i for i in range(len(want)) if got[i] != want[i]), None)
    check(k is None and not any(got[len(want):]),
          "%s: RRST_SYS after Enter on REGULUS differs from rrnav.REGULUS at byte %s "
          "(guest %s, rrgal %s)" % (tag, k, got[k:k + 8].hex() if k is not None else "",
                                    want[k:k + 8].hex() if k is not None else ""))
    scen = raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]]
    lp = next(i for i, q in enumerate(N.REGULUS["pois"]) if q["name"] == "LASTPORT")
    check(scen & K["RRSNF_SYS"] and not scen & K["RRSNF_GEN"] and nv.here == lp
          and nv.mode == N.NM_AREA and st.lkind == N.K_STATION,
          "%s: REGULUS' start: scenario %02X, NAV here %d mode %d, the local object %d "
          "(want SYS without GEN, LASTPORT %d, AREA, a station)"
          % (tag, scen, nv.here, nv.mode, st.lkind, lp))
    RF.shot(m, tag, "r0-lastport")
    say(tag, "REGULUS flown: %d POIs, %d bytes, rrnav.REGULUS byte for byte, at LASTPORT"
        % (len(N.REGULUS["pois"]), len(want)))
    return st


def scan_star(m, p, tag):
    """3: the star's deep scan, authored"""
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    nv = NK.hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY, "N: the overlay")
    for _ in range(len(N.REGULUS["pois"]) + 2):
        if nv.sel == 0:
            break
        b = nv.sel
        nv = NK.hold(m, p, "Tab", lambda v, b=b: v.sel != b, "Tab to step on")
    if not check(nv.sel == 0, "%s: Tab never reached the star" % tag):
        return
    NK.key(p, "KeyX", "X: the star's deep scan")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the deep scan", 10.0)
    p.wait_ticks(10)
    sit, t, f, para, opts = RG.panel(m, p)
    wt, wf, wp = authored("REGULUS")
    gf = [kv for kv in f if kv[0] not in RG.LIVE]
    live = [kv[0] for kv in f if kv[0] in RG.LIVE]
    ok = check(t == wt and gf == wf and para == wp and live == list(RG.LIVE),
          "%s: the star's scan %r %r %r (live %r) is not its AUTHORED row %r %r %r "
          "(REGULUS-SPEC 18.26.3)" % (tag, t, gf, para, live, wt, wf, wp))
    RF.shot(m, tag, "r1-scan-regulus")
    if ok:
        say(tag, "the star's scan is the authored row: %s | %s..." % (t, para[:48]))
    NK.key(p, "Escape", "Esc: the scan down")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)


def to_the_sphere(m, p, tag):
    """4: the map's J to the star - the DYSON drawn FAR, MID, NEAR"""
    NK.calm(m, p)                       # (a Skirmish: no run, no encounter pool)
    nv = NK.nav_now(m, p)
    npoi = len(N.REGULUS["pois"])
    sel = nv.sel if nv.sel != 0xFF else nv.here
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    for _ in range((0 - sel) % npoi):
        NK.key(p, "ArrowDown", "Down: the map's choice")
    p.wait_ticks(4)
    NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage from the map")
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight", 20.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
            "the map's J to spool", guest=10.0)
    check(NK.nav_now(m, p).dest == 0, "%s: the map's J bound for %d, not the star"
          % (tag, NK.nav_now(m, p).dest))
    sc = p.block()["segs"]["SCENE"]
    box = {}

    def drawn(mm):
        b = bytes(mm.read((sc << 4) + K["RRSC_BD"], 8))
        box["b"] = b
        return b[K["RRSB_KIND"]] == K["RRBD_DYSON"]
    try:
        M.until(m, drawn, "the sphere as the destination's backdrop", guest=60.0)
    except M.MartyError:
        pass
    b = box.get("b", b"\0" * 8)
    check(b[K["RRSB_KIND"]] == K["RRBD_DYSON"] and b[K["RRSB_VARIANT"]] == 0,
          "%s: the jump to the star drew RRSC_BD %s (want kind RRBD_DYSON %d, variant 0)"
          % (tag, b.hex(), K["RRBD_DYSON"]))
    RF.shot(m, tag, "r2-sphere-far")
    try:
        M.until(m, lambda mm: (NK.nav_now(mm, p).mode == N.NM_JUMP
                               and NK.nav_now(mm, p).jt * 2 >= NK.nav_now(mm, p).jn),
                "half the jump", guest=60.0)
        RF.shot(m, tag, "r3-sphere-mid")
    except M.MartyError:
        pass
    M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the jump to end", guest=120.0)
    p.wait_ticks(10)

    def full(mm):
        h_ = bytes(mm.read((sc << 4), 1)) + bytes(mm.read((sc << 4) + K["RRSC_BD"], 8))
        box["h"] = h_
        return h_[1 + K["RRSB_KIND"]] == K["RRBD_DYSON"] and not h_[0] & K["RRSF_FACET"]
    try:
        M.until(m, full, "the sphere FULL at the star", guest=10.0)
    except M.MartyError:
        pass
    h_ = box.get("h", b"\xff" + b"\0" * 8)
    nv = NK.nav_now(m, p)
    check(nv.here == 0 and h_[1 + K["RRSB_KIND"]] == K["RRBD_DYSON"]
          and not h_[0] & K["RRSF_FACET"],
          "%s: at the star: NAV here %d, RRSC_BD %s, the packet's flags %02X (want here 0, "
          "the DYSON, RRSF_FACET clear: FULL)" % (tag, nv.here, h_[1:].hex(), h_[0]))
    RF.shot(m, tag, "r4-sphere-near")
    say(tag, "the map's J to the star: the DYSON from the jump's start to the arrival, "
        "FULL there")


def the_end(m, p, tag, rend_shl):
    """5: a run's ending at REGULUS, the sphere - its END MISSION done (25.4,
    25.8); KEYSTONE no end"""
    RG.to_title(p)
    NK.key(p, "ArrowUp", "TITLE: from QUICK SKIRMISH up to NEW RUN")
    RG.nr_pages(m, p, "TITLE: NEW RUN")
    p.wait_ticks(2)
    NK.key(p, "Enter", "NEW RUN -> fly")
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_STATION"])
           and d["bracket"], "the run to start", 40.0)
    RG.undock(m, p, tag)                # (a run starts DOCKED, once set up)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the run flying", 30.0)
    p.wait_ticks(4)
    blk = RG.run_block(m, p)
    gal = K["RRRN_GAL"]
    reg = blk[gal + 2]
    check(blk[gal] and blk[K["RRRN_NODE"]] != reg, "%s: the run's galaxy: %d nodes, "
          "node %d, REGULUS %d" % (tag, blk[gal], blk[K["RRRN_NODE"]], reg))
    RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_NODE"], [reg])
    p.wait_ticks(60)
    d = p.block()
    rend0 = RG.shl_read(m, p, rend_shl, 1)[0]
    check(d["mode"] == K["RRMO_SYSTEM"] and rend0 == 0, "%s: at the REGULUS node away "
          "from the sphere the run ended (mode %d, sh_rend %d): the end is at the FINAL "
          "PLACE, 18.26.4" % (tag, d["mode"], rend0))
    # (REGULUS-SPEC 25.4) THE END MISSION: given into slot 6 on the run's
    # first frames (VANCE's, card 0) - and while it stands, the sphere is no end
    s6 = K["RRRN_MLOG"] + K["ML_PLAYER"] * K["ML_SIZE"]
    blk = RG.run_block(m, p)
    check(blk[s6] == K["RRE_PEND0"] and blk[s6 + 1] == K["RRE_PENDH"]
          and blk[K["RRRN_MFLAGS"]] & K["RRMG_EGIVEN"] and blk[s6 + 5] == reg,
          "%s: slot 6 %s, MFLAGS %02X: VANCE's END MISSION given (set %d, header %d, to "
          "REGULUS %d)" % (tag, blk[s6:s6 + 10].hex(), blk[K["RRRN_MFLAGS"]], K["RRE_PEND0"],
                           K["RRE_PENDH"], reg))
    o = S.nvb()
    RG.state_poke(m, p, K["RRST_NAV"] + o["HERE"], [N.REG_FINAL])
    p.wait_ticks(60)
    check(p.block()["mode"] == K["RRMO_SYSTEM"] and RG.shl_read(m, p, rend_shl, 1)[0] == 0,
          "%s: at the sphere with the END MISSION standing the run ended (mode %d): the "
          "win is the mission done (25.4)" % (tag, p.block()["mode"]))
    # (25.8) RED ARM: the mission done, KEYSTONE is a waypoint - no end there.
    # HERE leaves the sphere BEFORE slot 6 is freed: each poke is its own
    # pause/run, and the guest flies frames between the two - with the
    # mission done while HERE still named the sphere, that window WAS the
    # win (sh_rend 2), and VGA's frame timing landed one in it every run.
    RG.state_poke(m, p, K["RRST_NAV"] + o["HERE"], [N.REG_KEYSTONE])
    RG.state_poke(m, p, K["RRST_RUN"] + s6, [0])    # (its last step's `mstep done`)
    p.wait_ticks(60)
    check(p.block()["mode"] == K["RRMO_SYSTEM"] and RG.shl_read(m, p, rend_shl, 1)[0] == 0,
          "%s: at KEYSTONE (%d) with the END MISSION done the run ended (mode %d): the end "
          "is the sphere, not KEYSTONE (25.8)" % (tag, N.REG_KEYSTONE, p.block()["mode"]))
    RG.state_poke(m, p, K["RRST_NAV"] + o["HERE"], [N.REG_FINAL])
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT: REGULUS", 20.0)
    except M.MartyError:
        pass
    rend = RG.shl_read(m, p, rend_shl, 1)[0]
    check(p.block()["mode"] == K["RRMO_RESULT"] and rend == 2,
          "%s: NAV at the sphere (%d) in AREA at the REGULUS node: mode %d, sh_rend %d (want "
          "RESULT, 2: REGULUS, the run won)" % (tag, N.REG_FINAL, p.block()["mode"], rend))
    RF.shot(m, tag, "r5-result-regulus")
    if rend0 == 0 and rend == 2:
        say(tag, "the run's end: not at the node's entry, not at KEYSTONE, at the sphere - "
            "RESULT REGULUS")


def one(tag, machine):
    ar_shl = RG.bss_off("build/rrshl.lst", r"mov byte \[sh_ar\], FA_DEFAULT")
    nm_shl = RG.bss_off("build/rrshl.lst", r"mov \[RG_SEED\], ax") - 16    # (SV RG_NM, 16
    rend_shl = RG.bss_off("build/rrshl.lst", r"mov byte \[sh_rend\], 2")  # just before it)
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
        setup_row(m, p, tag, ar_shl, nm_shl)
        if fly_regulus(m, p, tag) is None:
            return
        scan_star(m, p, tag)
        to_the_sphere(m, p, tag)
        the_end(m, p, tag, rend_shl)


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("-")]
    for tag, machine in MACHINES:
        if want and tag not in want:
            continue
        try:
            one(tag, machine)
        except (M.MartyError, RF.Fail if hasattr(RF, "Fail") else M.MartyError) as e:
            check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulussys: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulussys: OK")


if __name__ == "__main__":
    main()
