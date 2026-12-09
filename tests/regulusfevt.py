#!/usr/bin/env python3
"""regulusfevt - Regulus Run's OUT OF SUBSPACE FUEL EVENTS (the fuel wave
F2; REGULUS-SPEC 17.8.2) on the emulated 5150 with CGA, a lone Hercules and
an XT's VGA, each played end to end in a real run from NEW RUN 0005 (typed
on the seed page, debug mode). A J on an EMPTY subspace tank starts and runs
dry on its first tick: the roll is made there, on NAV's draw. Each leg
pokes THE ROLL's odds (nv_fdrift in NAV's image: DRIFT by density, the GAS
CLOUD's, the TANKER's - regulusfuel.roll_force) so it reaches the event it
is about whatever the draw; the odds themselves are rrship.FUEL's and
t_regulus_navmod holds the guest's roll equal to rrnav's:

  1. THE GAS CLOUD: the jump goes on to its place, the tank FULL, the note
     GAS CLOUD-TANK FULL;
  2. DISTRESS -> THE TANKER: a drop-out in open space (here 0FFh), the note
     SUB FUEL EMPTY, the offer ENTER:LIGHT BEACON; Enter lights it (BEACON
     LIT, fstate TANKER); ten seconds on THE TANKER ARRIVES (the local
     object K_TANKER, the freighter prop); near it (the object poked 300 hu
     ahead) the offer ENTER:DOCK TANKER and Enter's DOCK opens STN on THE
     TANKER (RRSL_STN 0FFh): its subspace unit 3x the station's, REFUEL
     fills the record's tank and takes 3x the credits; Esc LEAVEs - no
     launch, the ship still in open space, NAV's tank the record's;
  3. DISTRESS -> THE PIRATE: the beacon lit with the tanker's odds 0 - the
     pirate's spawn (SF_ENEMY, fstate PIRATE); pinned at hull 1 and killed
     by the player's fire: the note FUEL RECOVERED, 10-20 units in the tank;
  4. DRIFT -> ADRIFT: the drop-out, fstate ADRIFT and NVF_STRAND; SHL ends
     the run - RESULT, the head ADRIFT, the first line LOST IN SUBSPACE
     (rrgal.result_lines(adrift=True)), the slot written ADRIFT (7) as
     rrship.run_end(SS_ADRIFT) writes it.

RFSHOTS=dir keeps the glass of every event. RFRED=1 is the red arm: NAV's
nv_sdry made `clc; ret` in the guest (no roll: the jump flies on dry) - GAS and
every tanker check FAIL and the guest then stops, so the pirate and DRIFT
legs are never reached (watched on CGA when this was written).

    python3 tests/regulusfevt.py [--only cga|herc|vga]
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
import regulusdock as RD                                    # noqa: E402
import regulusfuel as RFU                                   # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
FAILS = []
RFU.FAILS = FAILS
GSEED = RFU.GSEED
NVO = S.nvb()


def check(cond, msg):
    print(("regulusfevt:   ok   " if cond else "regulusfevt: FAIL ") + msg, flush=True)
    if not cond:
        FAILS.append(msg)
    return cond


def shot(m, tag, name):
    RG.RF.shot(m, tag, name)


def stl(p):
    return p.block()["segs"]["STATE"] << 4


def note_wait(m, p, text, what, guest=20.0):
    """The message line's text holding `text` (a note or an offer) -> it was"""
    try:
        M.until(m, lambda mm: text in RG.note(mm, p), what, guest=guest)
    except M.MartyError:
        pass
    return text in RG.note(m, p)


def hold_until(m, p, name, pred, what, guest=10.0):
    """A HELD key (NAV takes a rising edge once a tick: a tap can fall
    between two samples) until pred(m) holds, then released -> it held"""
    m.key(name, down=True, up=False)
    try:
        M.until(m, pred, what, guest=guest, poll=0.05)
        ok = True
    except M.MartyError:
        ok = False
    finally:
        m.key(name, down=False, up=True)
    p.wait_ticks(3)
    return ok


def dry_jump(m, p, tag, sy, what):
    """The subspace tank poked EMPTY, the map's J to the farthest place from
    where the ship is -> the POI chosen. The jump's first tick is dry."""
    nv = NK.nav_now(m, p)
    pois = sy["pois"]
    if nv.here != 0xFF:
        P = N.ppos(pois[nv.here])
    else:
        P = nv.P
    far = max((i for i in range(len(pois)) if i != nv.here),
              key=lambda i: N.stop_point(sy, P, i)[1])
    RFU.nv_poke(m, p, "SFUEL", 0)
    RFU.map_jump_go(m, p, tag, sy, far)
    return far


def red_arm(m, p):
    """RFRED: nv_sdry's first bytes `clc; ret` in NAV's image"""
    off = RG.label_off("build/rrnav.lst", "nv_sdry")
    seg = p.block()["slots"]["M2"][0]
    m.pause()
    try:
        m.write((seg << 4) + off, b"\xf8\xc3")
    finally:
        m.run()


def one(tag, machine):
    SP, SH = RG._maps()
    nf = len(FAILS)
    g = G.galaxy(GSEED)
    home = g["home"]
    sy = G.generate(G.node_context(g, home))
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RFU.new_run_typed(m, p, SH, tag):
            return
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        RG.intro_past(m, p)
        RD.leave(m, p, tag, "the docked start")
        p.wait_ticks(20)
        RG.calm(m, p, sy)
        p.wait_ticks(4)
        if os.environ.get("RFRED"):
            red_arm(m, p)
        tier = RG.state_read(m, p, K["RRST_SYS"] + 13, 1)[0]
        # 1. THE GAS CLOUD
        RFU.roll_force(m, p, drift=0, gas=255)
        far = dry_jump(m, p, tag, sy, "the GAS CLOUD")
        gas = note_wait(m, p, b"GAS CLOUD-TANK FULL", "the note GAS CLOUD", guest=10.0)
        shot(m, tag, "e1-gas-cloud")
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA
                    and NK.nav_now(mm, p).here == far, "the jump on", guest=60.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        nv = NK.nav_now(m, p)
        check(nv.here == far and nv.sfuel == nv.scap and nv.fstate == N.FE_NONE,
              "%s: GAS CLOUD: here %d, the tank %d of %d, fstate %d (want %d - the jump on -, "
              "full, none); the note GAS CLOUD-TANK FULL seen: %s"
              % (tag, nv.here, nv.sfuel, nv.scap, nv.fstate, far, gas))
        shot(m, tag, "e1-gas-arrived")
        # 2. DISTRESS -> THE TANKER
        RFU.roll_force(m, p, drift=0, gas=0, tanker=255)
        dry_jump(m, p, tag, sy, "DISTRESS")
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out",
                    guest=30.0)
        except M.MartyError:
            pass
        offer = note_wait(m, p, b"ENTER:LIGHT BEACON", "the beacon's offer")
        nv = NK.nav_now(m, p)
        check(offer and nv.here == 0xFF and nv.fstate == N.FE_BEACON and nv.sfuel == 0,
              "%s: DISTRESS: here %d, fstate %d, the tank %d, the line %r (want open space "
              "0FFh, BEACON, 0, ENTER:LIGHT BEACON)" % (tag, nv.here, nv.fstate, nv.sfuel,
                                                        RG.note(m, p)))
        shot(m, tag, "e2-distress-beacon")
        hold_until(m, p, "Enter", lambda mm: NK.nav_now(mm, p).fstate != N.FE_BEACON,
                   "Enter: the beacon lit")
        lit = b"BEACON LIT" in RG.note(m, p)
        nv = NK.nav_now(m, p)
        check(nv.fstate == N.FE_TANKER and nv.ftime > 0,
              "%s: the beacon lit: fstate %d, ftime %d (want TANKER, counting); the note "
              "BEACON LIT: %s" % (tag, nv.fstate, nv.ftime, lit))
        shot(m, tag, "e2-beacon-lit")
        arr = note_wait(m, p, b"TANKER ARRIVED", "the tanker", guest=20.0)
        st, nv, d, raw = NK.whole(m, p)
        check(arr and nv.fstate == N.FE_TANKED and st.lkind == N.K_TANKER
              and st.lmodel == R.FUEL["tanker_mdl"],
              "%s: the tanker: the note %s, fstate %d, the local object kind %d model %d "
              "(want TANKER ARRIVED, TANKED, %d, %d)" % (tag, arr, nv.fstate, st.lkind,
                                                         st.lmodel, N.K_TANKER,
                                                         R.FUEL["tanker_mdl"]))
        shot(m, tag, "e2-tanker-arrived")

        def near(mm):           # (the dock's rule: near and slow - put there)
            a = stl(p)
            mm.write(a + S.offs_of("L"), bytes(9))
            mm.write(a + S.offs_of("L") + 7, struct.pack("<h", N.DOCK_HU // 2))
            mm.write(a + S.offs_of("pspeed"), b"\0\0")
        M.heap_read(m, near, "the tanker near")
        dk = note_wait(m, p, b"ENTER:DOCK TANKER", "the dock offer", guest=5.0)
        check(dk, "%s: near the tanker: the line %r (want ENTER:DOCK TANKER)"
              % (tag, RG.note(m, p)))
        shot(m, tag, "e2-dock-offer")
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_credits"), struct.pack("<I", 1000))
        hold_until(m, p, "Enter", lambda mm: RD.link(mm, p, "RRSL_STN") == K["RRSL_TANKER"],
                   "Enter: DOCK at the tanker")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1]
                   == K["RRM_STN"], "STATION on the tanker", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(8)
        stn_ok = p.block()["mode"] == K["RRMO_STATION"]
        lk = RD.link(m, p, "RRSL_STN")
        seg = p.block()["slots"]["M4"][0]
        lst = RH.Lst()
        usf = struct.unpack("<H", bytes(m.read((seg << 4) + lst.bss("st_usf"), 2)))[0]
        rec = R.station_rec(sy["seed"], R.NO_POI, tier, tanker=True)
        want_u = R.price(rec, R.STN_NUM["sfuel"]) * R.FUEL["tanker_x"]
        check(stn_ok and lk == K["RRSL_TANKER"] and usf == want_u,
              "%s: DOCK: mode STATION %s, the link's RRSL_STN %02X, the subspace unit %d "
              "(want STATION, 0FFh, %d: 3x the station's)" % (tag, stn_ok, lk, usf, want_u))
        shot(m, tag, "e2-tanker-station")
        sel = lst.bss("st_sel")
        for _ in range(8):
            if m.read((seg << 4) + sel, 1)[0] == R.M_REFUEL:
                break
            RD.stn_key(p, "ArrowDown", "to REFUEL")
        RD.stn_key(p, "Enter", "REFUEL: its page")
        shot(m, tag, "e2-tanker-refuel")
        RD.stn_key(p, "Enter", "buy what it filled")
        p.wait_ticks(4)
        rb = RG.run_block(m, p)
        sh = R.run_ship(rb)
        cr = struct.unpack_from("<I", rb, R.run3_at("run_credits"))[0]
        check(sh["sfuel"] > 0 and cr == 1000 - sh["sfuel"] * usf,
              "%s: REFUEL at the tanker: the record's tank %d, credits %d (want more than 0, "
              "1000 less %d x %d)" % (tag, sh["sfuel"], cr, sh["sfuel"], usf))
        shot(m, tag, "e2-tanker-refueled")
        RD.stn_key(p, "Escape", "the menu")
        NK.key(p, "Escape", "LEAVE the tanker")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        nv = NK.nav_now(m, p)
        check(p.block()["mode"] == K["RRMO_SYSTEM"] and nv.here == 0xFF
              and nv.sfuel == sh["sfuel"] and RD.link(m, p, "RRSL_STN") == 0,
              "%s: LEAVE the tanker: mode %d, here %d, NAV's tank %d, the link's STN %d (want "
              "SYSTEM, open space 0FFh - no launch -, the record's %d, 0)"
              % (tag, p.block()["mode"], nv.here, nv.sfuel, RD.link(m, p, "RRSL_STN"),
                 sh["sfuel"]))
        shot(m, tag, "e2-tanker-left")
        # 3. DISTRESS -> THE PIRATE
        RFU.roll_force(m, p, drift=0, gas=0, tanker=0)
        dry_jump(m, p, tag, sy, "DISTRESS again")
        note_wait(m, p, b"ENTER:LIGHT BEACON", "the beacon's offer", guest=30.0)
        hold_until(m, p, "Enter", lambda mm: NK.nav_now(mm, p).fstate != N.FE_BEACON,
                   "Enter: the beacon lit")
        try:
            M.until(m, lambda mm: mm.read(stl(p) + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                    "the pirate's spawn taken", guest=10.0)
        except M.MartyError:
            pass
        nv = NK.nav_now(m, p)
        a = stl(p)
        check(nv.fstate == N.FE_PIRATE and m.read(a + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
              "%s: the beacon lit, the tanker's odds 0: fstate %d, flags %02X (want PIRATE, "
              "SF_ENEMY)" % (tag, nv.fstate, m.read(a + S.offs_of("flags"), 1)[0]))
        shot(m, tag, "e3-pirate")

        def pin(mm):
            fl = mm.read(a + S.offs_of("flags"), 1)[0]
            mm.write(a + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
            mm.write(a + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
            mm.write(a + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
            mm.write(a + S.offs_of("P"), b"".join(b"\0" + struct.pack("<h", v)
                                                    for v in (0, 0, 900)))  # (450 m ahead)
            mm.write(a + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
            mm.write(a + S.offs_of("pspeed"), struct.pack("<h", 0))
        M.heap_read(m, pin, "the pirate pinned")
        m.key("Space", down=True, up=False)

        def killed(mm):
            if b"FUEL RECOVERED" in RG.note(mm, p) or NK.nav_now(mm, p).fstate != N.FE_PIRATE:
                return True
            if mm.read(a + S.offs_of("flags"), 1)[0] & S.SF_ENEMY:
                pin(mm)                 # (held where the fire meets it)
            return False
        try:
            M.until(m, killed, "the kill's fuel", guest=30.0)
        except M.MartyError:
            pass
        finally:
            m.key("Space", down=False, up=True)
        nv = NK.nav_now(m, p)
        F = R.FUEL
        check(b"FUEL RECOVERED" in RG.note(m, p) and nv.fstate == N.FE_NONE
              and F["pfuel"] <= nv.sfuel <= F["pfuel"] + F["pfuel_n"] - 1,
              "%s: the pirate killed: the note %r, fstate %d, the tank %d (want FUEL RECOVERED, "
              "none, %d to %d)" % (tag, RG.note(m, p), nv.fstate, nv.sfuel, F["pfuel"],
                                   F["pfuel"] + F["pfuel_n"] - 1))
        shot(m, tag, "e3-pirate-killed")
        # 4. DRIFT -> ADRIFT.  The pin's SF_FROZEN is the test's, not the game's: let
        # it go, so the wreck's own clock can end the encounter (on Hercules a
        # frozen wreck held SF_ENEMY past fifteen guest seconds).
        def unpin(mm):
            fl = mm.read(a + S.offs_of("flags"), 1)[0]
            mm.write(a + S.offs_of("flags"), bytes([fl & ~S.SF_FROZEN & 0xFF]))
        M.heap_read(m, unpin, "the pin released")
        try:
            M.until(m, lambda mm: not mm.read(stl(p) + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                    "the encounter over", guest=30.0)
        except M.MartyError:
            fl = m.read(a + S.offs_of("flags"), 1)[0]
            check(False, "%s: the encounter over: flags %02X thirty guest seconds after the "
                  "kill (want SF_ENEMY clear)" % (tag, fl))
            raise
        RFU.roll_force(m, p, drift=255 - R.FUEL["drift_tier"] * min(tier, S.TIER_MAX), gas=0)
        dry_jump(m, p, tag, sy, "DRIFT")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT: ADRIFT", 40.0)
        except M.MartyError:
            pass
        p.wait_ticks(30)
        nv = NK.nav_now(m, p)
        why, rec = RG.rrec(p)
        dead = RG.run_block(m, p)
        meta = R.load_slot(rec, RG.selected(p))[1]["meta"] if why == R.SW_OK else {"last": 0}
        l1 = RG.shl_str(m, p, SH["sh_rl1"])
        w1, _ = G.result_lines(dead, meta["last"], adrift=True)
        fl = struct.unpack_from("<H", dead, G.run_at("run_flags"))[0]
        check(p.block()["mode"] == K["RRMO_RESULT"] and nv.fstate == N.FE_ADRIFT
              and nv.flags & N.NVF_STRAND and rec[K["RRRS_STATE"]] == R.SS_ADRIFT
              and fl & R.RUNF_ADRIFT and l1 == w1,
              "%s: DRIFT: mode %d, fstate %d, NAV flags %02X, the slot's state %d, the run's "
              "flags %04X, RESULT's first line %r (want RESULT, ADRIFT, NVF_STRAND, %d, "
              "RUNF_ADRIFT, %r)" % (tag, p.block()["mode"], nv.fstate, nv.flags,
                                    rec[K["RRRS_STATE"]], fl, l1, R.SS_ADRIFT, w1))
        shot(m, tag, "e4-adrift-result")
        NK.key(p, "Enter", "RESULT -> TITLE")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
            p.wait_ticks(6)
        except M.MartyError:
            pass
        shot(m, tag, "e4-adrift-title")
    if len(FAILS) == nf:
        print("regulusfevt: %s: the GAS CLOUD, DISTRESS and the TANKER docked and refuelled, "
              "the PIRATE killed for its fuel, DRIFT ending the run ADRIFT" % tag, flush=True)


def main():
    need(RG.RF.SYSIMG, RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in RG.MACHINES:
        if only and tag != only:
            continue
        one(tag, machine)
    if FAILS:
        print("regulusfevt: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusfevt: ok")


if __name__ == "__main__":
    main()
