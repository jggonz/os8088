#!/usr/bin/env python3
"""regulusfuel - Regulus Run's FUEL (the fuel wave F1; REGULUS-SPEC 13.3.2,
17.8.1, 18.20.1, 19.18) on the emulated 5150 with CGA, a lone Hercules and
an XT's VGA, a real run from NEW RUN in galaxy 0005 (whose home has a
neighbour stocking no jump fuel - GENVER 7, REGULUS-SPEC 21.10):

  0. NEW RUN 0005 (typed on the seed page, debug mode) starts DOCKED with
     the jump tank EMPTY (REGULUS-SPEC 27.5) and the subspace tank full: the
     record's RRSH_JFUEL / RRSH_SFUEL 0 and the WREN's 40, NAV's block the
     same, its capacities (4 units, 40), NVF_FUEL, the home node;
  1. LEAVE: the cockpit's fuel instruments are NAV's (RRSX_JFUEL, JCAP,
     SFUEL, FUELF = rrnav.fuel_inst): 0 pips of 4 and JLOW, the bar full;
  2. A SUBSPACE JUMP by the system map's J (the dangers calmed): the tank
     at the arrival is the full one less rrship.sub_cost of the line;
  3. PAST THE TANK (F2, 17.8.2): the tank poked one short, the map's J to a
     far non-station - it STARTS (the note SUB FUEL TOO LOW, the jump under
     way), the instruments' SLOW with the target selected before the J; the roll forced to the GAS CLOUD (its odds
     poked, roll_force: the events themselves are regulusfevt's) so the run
     goes on - since RR_SIMVER 53 a drop-out in open space and its talk,
     whose answer (Enter through it) fills the tank;
  4. A STATION ON 1 UNIT: the map's J to a STATION - it runs dry on the
     way, the roll (forced: the GAS CLOUD) drops out and its talk fills the
     tank; the J again reaches the station, the tank full less the jump;
  5. REFUEL: the jump tank poked to 1, the STATION (the mailbox) on that
     station, REFUEL: the record's subspace tank full and its jump tank 1 +
     the station's stock (1-2 units, at most the tank) where it stocks
     (rrship.station_jstock; the home's first station, this one, stocks
     none since 27.6.1) - LEAVE puts the record's tanks into NAV's
     block (EVT_REFIT's twelve bytes);
  6. NO JUMP FUEL: the jump tank poked to 0 and a gate's choice in the link
     (RRSL_LANE): no lane, the note NO JUMP FUEL;
  7. A LANE with the least lane out of the far node to spare, to a
     neighbour with no jump fuel for sale: the lane's cost (27.3) spent at
     its entry, the arrival NOT stranded (27.7's (F) false);
  8. STRANDED BY THE STOCK (19.18.10, 27.7): HOME stocks jump fuel (at its
     stations past the first, the start station selling none: 27.6.1), but
     every stocking station there is poked SOLD OUT in the run's station
     records and every POI of home BEEN AT (RRRN_VMAP's word: (P) clear);
     the lane home on exactly its cost, spent at its entry, and at the
     arrival NAV stamps the record (each station's byte 15 the units sold,
     the head's byte 2 the facts) and sets NVF_STRAND - SHL ends the run:
     RESULT, STRANDED, the slot written STRANDED (state 6).

RFSHOTS=dir keeps the glass (the gauges falling, the refusals, the map's
costs, the galaxy map's route fuel, the STRANDED page).

    python3 tests/regulusfuel.py [--only cga|herc|vga]

RED (by hand, run once on CGA while this was written): NAV's lane refusal's
`jae .go` (after the lane's `sub`) made a `jmp` - step 6 takes the lane (the
tank wraps to 251), step 7's lane spends nothing and its arrival strands
nobody: three FAILs. The stranded test's own red arm is t_regulus_lanemod's
(every station stocking).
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
import regulusdock as RD                                    # noqa: E402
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
GSEED = 0x0005
NVO = S.nvb()


def check(cond, msg):
    print(("regulusfuel:   ok   " if cond else "regulusfuel: FAIL ") + msg, flush=True)
    if not cond:
        FAILS.append(msg)
    return cond


def shot(m, tag, name):
    RG.RF.shot(m, tag, name)


def nv_poke(m, p, field, v):
    RG.state_poke(m, p, K["RRST_NAV"] + NVO[field], bytes([v]))


def roll_force(m, p, drift=None, gas=None, tanker=None):
    """THE ROLL's odds (F2, REGULUS-SPEC 17.8.2) poked in NAV's image - the
    table nv_fdrift: DRIFT by density (four), the GAS CLOUD's, the TANKER's
    at tier 0 - so a row reaches the event it is about whatever the draw.
    None keeps a value. -> the table as it was"""
    off = RG.label_off("build/rrnav.lst", "nv_fdrift")
    seg = p.block()["slots"]["M2"][0]
    m.pause()
    try:
        old = bytes(m.read((seg << 4) + off, 6))
        new = bytearray(old)
        if drift is not None:
            new[0:4] = bytes([drift] * 4)
        if gas is not None:
            new[4] = gas
        if tanker is not None:
            new[5] = tanker
        m.write((seg << 4) + off, bytes(new))
    finally:
        m.run()
    return old


def fuelx(m, p):
    """RRSX_JFUEL, JCAP, SFUEL, FUELF as the last frame left them"""
    return tuple(m.read((p.block()["segs"]["SCENE"] << 4) + K["RRSX"] + K["RRSX_JFUEL"], 4))


def map_jump_go(m, p, tag, sy, gi, notes=None):
    """The system map's J to POI gi: back in flight, the tick taken (no
    wait for an arrival) -> the NAV block a few ticks on. `notes`, a list:
    every message line read from the J on, the map's close included - on
    CGA the map takes ~190 ticks to close and a 3 s note (NOTE_T) posted at
    the J has expired behind it before the flight view is back"""
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    nv = NK.nav_now(m, p)
    s0 = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    NK.key(p, "KeyM", "M: the system map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    for _ in range((gi - s0) % len(sy["pois"])):
        NK.key(p, "ArrowDown", "Down: toward %d" % gi)
    p.wait_ticks(4)
    shot(m, tag, "map-to-%d" % gi)
    NK.key(p, "KeyJ", "J: engage")
    if notes is None:
        p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight",
               20.0)
    else:
        def back(mm):
            notes.append(RG.note(mm, p))
            return p.block()["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"])
        M.until(m, back, "back to flight", guest=20.0)
    p.wait_ticks(3)
    return NK.nav_now(m, p)


def sdry_site():
    """nv_sdry's THE DRAW returned: the instruction after its `call nv_draw`
    (rrnav.lst), AL the draw"""
    L = open(os88build.at("build/rrnav.lst")).read().split("\n")
    k = next(i for i, ln in enumerate(L) if re.search(r"\snv_sdry:", ln))
    k = next(i for i in range(k, len(L)) if re.search(r"call\s+nv_draw", L[i]))
    for ln in L[k + 1:k + 8]:
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", ln)
        if mm:
            return int(mm.group(1), 16)
    raise SystemExit("regulusfuel: nv_sdry's draw is not in rrnav.lst")


DRAWS = []


def arm_roll(m, p):
    """THE ROLL made certain: roll_force's table (drift 0, gas 255) leaves
    the GAS CLOUD every draw but 255, which is DISTRESS - and the draw is the
    sim seed's, so WHICH draw a run makes moves with every key's guest tick
    (a loaded box's run is another run: the VGA leg once drew 255). A
    breakpoint on the draw's return turns a 255 into 254; gas_talk takes it.
    Armed BEFORE the J: the tank can run dry while the row still reads notes"""
    m.breakpoints([{"type": "execseg", "seg": p.block()["slots"]["M2"][0],
                    "off": sdry_site()}])


def gas_talk(m, p, tag, what):
    """(RR_SIMVER 53, 17.8.2) The GAS CLOUD's drop-out: its talk (mode HOLD)
    answered - Enter through it - and the tank filled -> NAV's block. The
    roll's draw held off 255 at arm_roll's breakpoint, which is disarmed
    here whatever happens"""
    try:
        M.until(m, lambda mm: mm.stopped() or p.block()["mode"] == K["RRMO_HOLD"],
                "the dry roll or the GAS talk (%s)" % what, guest=60.0)
        if m.stopped():
            r = m.regs()
            DRAWS.append(r["ax"] & 0xFF)
            if r["ax"] & 0xFF == 0xFF:
                m.setreg("ax", (r["ax"] & 0xFF00) | 0xFE)
            m.breakpoints([])
            m.run()
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the GAS talk (%s)" % what, 60.0)
    except M.MartyError:
        m.breakpoints([])
        if m.stopped():
            m.run()
        check(False, "%s: %s: no GAS talk (mode %d)" % (tag, what, p.block()["mode"]))
        return NK.nav_now(m, p)
    p.wait_ticks(20)
    for _ in range(8):
        if p.block()["mode"] != K["RRMO_HOLD"]:
            break
        NK.key(p, "Enter", "Enter: the GAS talk")
        p.wait_ticks(20)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the GAS talk", 20.0)
        M.until(m, lambda mm: NK.nav_now(mm, p).fstate == N.FE_NONE, "the tank filled",
                guest=5.0)
    except M.MartyError:
        pass
    p.wait_ticks(4)
    return NK.nav_now(m, p)


def new_run_typed(m, p, SH, tag):
    RG.title_new(m, p, SH, tag, "before NEW RUN")
    RG.nr_pages(m, p, "NEW RUN (the first choice)")
    p.wait_ticks(2)
    for k in ["Digit" + c if c.isdigit() else "Key" + c for c in "%04X" % GSEED]:
        NK.key(p, k, "the seed's digit %s" % k)
    p.wait_ticks(2)
    NK.key(p, "Enter", "NEW RUN %04X -> fly" % GSEED)
    return RG.fly_run(m, p, tag, GSEED, None, True) is not None


def one(tag, machine):
    SP, SH = RG._maps()
    nf = len(FAILS)
    lst = RH.Lst()
    sel = lst.bss("st_sel")
    g = G.galaxy(GSEED)
    home = g["home"]
    sy = G.generate(G.node_context(g, home))
    pois = sy["pois"]
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        # 0. NEW RUN 0003, docked, full tanks
        if not new_run_typed(m, p, SH, tag):
            return
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        rb = RG.run_block(m, p)
        sh = R.run_ship(rb)
        nv = NK.nav_now(m, p)
        jt, stk = R.jtank_of(R.WREN), R.stank_of(R.WREN)
        j0 = R.FUEL['jstart']           # (27.5) the jump tank EMPTY
        check((sh["jfuel"], sh["sfuel"]) == (j0, stk) and (nv.jfuel, nv.sfuel, nv.jcap, nv.scap)
              == (j0, stk, jt, stk) and nv.flags & N.NVF_FUEL and nv.hnode == home,
              "%s: NEW RUN %04X: the record's tanks %d/%d and NAV's %d/%d of %d/%d, flags %02X, "
              "home %d (want %d/%d of the WREN's %d/%d, NVF_FUEL, %d)"
              % (tag, GSEED, sh["jfuel"], sh["sfuel"], nv.jfuel, nv.sfuel, nv.jcap, nv.scap,
                 nv.flags, nv.hnode, j0, stk, jt, stk, home))
        shot(m, tag, "f0-docked-empty")
        # 1. LEAVE: the instruments are NAV's
        RG.intro_past(m, p)             # (the tutorial and the talk first: H7)
        RD.leave(m, p, tag, "the docked start")
        p.wait_ticks(20)
        st, nv, d, raw = NK.whole(m, p)
        st.nav = bytearray(raw[K["RRST_NAV"]:K["RRST_NAV"] + NVO["SIZE"]])
        check(fuelx(m, p) == N.fuel_inst(st, sy) == (j0, jt, 255, K["RRFU_JLOW"]),
              "%s: launched: the fuel instruments %r (rrnav.fuel_inst %r; want %d of %d units, "
              "the bar full, JLOW)" % (tag, fuelx(m, p), N.fuel_inst(st, sy), j0, jt))
        shot(m, tag, "f1-launched")
        # 2. a subspace jump spends
        RG.calm(m, p, sy)
        here = nv.here
        P = N.ppos(pois[here])
        cost = lambda i: R.sub_cost(N.stop_point(sy, P, i)[1])     # noqa: E731
        cands = [i for i, q in enumerate(pois) if i != here and q["kind"] != N.K_STATION
                 and not N.is_body(q) and cost(i) <= stk]
        far = max(cands, key=cost) if cands else None
        if check(far is not None, "%s: a local non-station POI in reach" % tag):
            c = cost(far)
            nv = map_jump_go(m, p, tag, sy, far)
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA
                    and NK.nav_now(mm, p).here == far, "the jump to %d" % far, guest=60.0)
            p.wait_ticks(10)
            nv = NK.nav_now(m, p)
            check(nv.sfuel == stk - c and nv.jfuel == j0,
                  "%s: the jump to %s (%d su): the subspace tank %d (want %d - sub_cost %d = %d)"
                  % (tag, pois[far]["name"], N.stop_point(sy, P, far)[1], nv.sfuel, stk, c,
                     stk - c))
            shot(m, tag, "f2-jumped-spent")
            here, P = far, N.ppos(pois[far])
        # 3. PAST THE TANK: the jump starts (F2); the roll forced to the GAS
        # CLOUD (tier 0 at home: drift 0, gas 255 - every draw but 255, and
        # arm_roll's breakpoint holds the draw off 255)
        roll_force(m, p, drift=0, gas=255)
        tgt = max((i for i, q in enumerate(pois) if i != here and q["kind"] != N.K_STATION),
                  key=lambda i: R.sub_cost(N.stop_point(sy, P, i)[1]))
        short = R.sub_cost(N.stop_point(sy, P, tgt)[1]) - 1     # (one short: the bar
        nv_poke(m, p, "SFUEL", short)                           # still long enough to see)
        NK.key(p, "KeyG", "G: the galaxy map (the route's fuel)")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the galaxy map", 20.0)
            p.wait_ticks(4)
            NK.key(p, "ArrowRight", "a node")
            p.wait_ticks(4)
            shot(m, tag, "f3-galaxy-map")
            NK.key(p, "KeyG", "G: back")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        except M.MartyError:
            check(False, "%s: the galaxy map" % tag)
        # RRFU_SLOW is an AREA instrument (nv_fuel: the tank short of the
        # SELECTED place, in an AREA), so it is read with the target selected
        # and BEFORE the J - under F2 the J then spools, and SPOOL shows none.
        nv_poke(m, p, "SEL", tgt)
        # RRFU_SLOW is the FRAME's, and the cell is a FRAME's scratch: FLT's
        # FRAME (W1) writes FULL tanks and no LOW state into RRSX_SFUEL/FUELF
        # every frame and NAV's (M2) puts the real ones over them before VID's
        # HUD reads them (rr_msystem's row order). A look taken between the two
        # reads 00 on a frame that publishes SLOW - which is what one read
        # after the wait used to do, on VGA - so the instruments are the ones
        # the wait SAW: a game that never publishes SLOW still reads 00
        seen = []

        def slow(mm):
            fx = fuelx(mm, p)
            if fx[3] & 2:
                seen.append(fx)
            return bool(seen)
        try:
            M.until(m, slow, "SLOW", guest=2.0)
        except M.MartyError:
            pass
        fx = seen[0] if seen else fuelx(m, p)
        check(fx[3] & 2, "%s: %s selected on a tank one short: FUELF %02X (want RRFU_SLOW)"
              % (tag, pois[tgt]["name"], fx[3]))
        nts = []
        arm_roll(m, p)
        nv = map_jump_go(m, p, tag, sy, tgt, nts)

        def told(mm):
            nts.append(RG.note(mm, p))
            return any(b"SUB FUEL TOO LOW" in n for n in nts)
        try:
            M.until(m, told, "SUB FUEL TOO LOW", guest=3.0)
        except M.MartyError:
            pass
        said = any(b"SUB FUEL TOO LOW" in n for n in nts)
        # (asserted on every adapter since RR_SIMVER 52's tree: a timed note
        # the flying mode's clear cut off - the map's close, the spool's end -
        # is said again, 17.8.2; on CGA it was only reported, seen on one run
        # and gone behind the map on the next)
        check(nv.mode in (N.NM_SPOOL, N.NM_JUMP) and said,
              "%s: J to %s on a tank one short (it costs %d): NAV mode %d, the notes %r "
              "(want SPOOL or JUMP: started, SUB FUEL TOO LOW)"
              % (tag, pois[tgt]["name"], R.sub_cost(N.stop_point(sy, P, tgt)[1]), nv.mode,
                 list(dict.fromkeys(n.rstrip(b"\0") for n in nts))))
        shot(m, tag, "f3-sub-fuel-too-low")
        nv = gas_talk(m, p, tag, "the jump past the tank")
        check(nv.here == 0xFF and nv.sfuel == nv.scap,
              "%s: the jump past the tank: here %d, the tank %d (want open space 0FFh, %d: dry "
              "on the way, the GAS CLOUD's drop-out, its talk's answer filled it)"
              % (tag, nv.here, nv.sfuel, nv.scap))
        shot(m, tag, "f3-gas-filled")
        here = 0xFF
        # 4. to a station on one unit: dry on the way, the GAS CLOUD again
        stn = next(i for i, q in enumerate(pois) if q["kind"] == N.K_STATION and i != here)
        nv_poke(m, p, "SFUEL", 1)
        arm_roll(m, p)
        nv = map_jump_go(m, p, tag, sy, stn)
        nv = gas_talk(m, p, tag, "the jump to the station")
        check(nv.here == 0xFF and nv.sfuel == nv.scap,
              "%s: J to the station %s on a tank of 1: here %d, the tank %d (want open space "
              "0FFh, %d: dry on the way, the roll's GAS CLOUD and its talk)"
              % (tag, pois[stn]["name"], nv.here, nv.sfuel, nv.scap))
        shot(m, tag, "f4-gas-talk-filled")
        nv = map_jump_go(m, p, tag, sy, stn)
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA
                    and NK.nav_now(mm, p).here == stn, "the jump to the station", guest=60.0)
        except M.MartyError:
            pass
        p.wait_ticks(10)
        nv = NK.nav_now(m, p)
        check(nv.here == stn and 0 < nv.sfuel < nv.scap,
              "%s: J to the station %s on the GAS CLOUD's tank: here %d, the tank %d (want %d, "
              "spent from %d)" % (tag, pois[stn]["name"], nv.here, nv.sfuel, stn, nv.scap))
        shot(m, tag, "f4-station")
        # 5. REFUEL at that station
        nv_poke(m, p, "JFUEL", 1)
        p.wait_ticks(2)
        sc = p.block()["segs"]["SCENE"] << 4
        m.write(sc + K["RRSL"] + K["RRSL_STN"], bytes([stn + 1]))
        m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
        p.command("mode", K["RRMO_STATION"])
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "STATION (the mailbox)", 20.0)
        p.wait_ticks(6)
        seg = p.block()["slots"]["M4"][0]
        while m.read((seg << 4) + sel, 1)[0] < R.M_REFUEL:
            RD.stn_key(p, "ArrowDown", "to REFUEL")
        while m.read((seg << 4) + sel, 1)[0] > R.M_REFUEL:
            RD.stn_key(p, "ArrowUp", "to REFUEL")
        shot(m, tag, "f5-station-menu")
        RD.stn_key(p, "Enter", "REFUEL: its page (19.18.10)")
        shot(m, tag, "f5-refuel-page")
        RD.stn_key(p, "Enter", "buy what it filled")
        p.wait_ticks(4)
        shot(m, tag, "f5-refueled")
        RD.stn_key(p, "Escape", "the menu")
        rb = RG.run_block(m, p)
        sh = R.run_ship(rb)
        q = pois[stn]
        first = next(i for i, x in enumerate(pois) if x["kind"] == N.K_STATION)
        kw = dict(home=stn == first, fodds=sy.get("fuel", 0), first=stn == first,
                  hother=stn != first)              # (the home's: 27.6.1)
        stocks = R.station_jstock(sy["seed"], stn, sy.get("tier", 0), q["model"], q["faction"], **kw)
        jw = 1
        if stocks:                                  # (its stock, 19.18.10, 27.5)
            jw = min(jt, 1 + R.station_jamt(sy["seed"], stn, sy.get("tier", 0), q["model"],
                                            q["faction"], **kw))
        check(sh["sfuel"] == stk and sh["jfuel"] == jw,
              "%s: REFUEL at %s (%s): the record's tanks %d/%d (want %d/%d)"
              % (tag, q["name"], "stocks jump fuel" if stocks else "SUB ONLY", sh["jfuel"],
                 sh["sfuel"], jw, stk))
        RD.leave(m, p, tag, "after REFUEL")
        p.wait_ticks(4)
        nv = NK.nav_now(m, p)
        check((nv.jfuel, nv.sfuel) == (sh["jfuel"], sh["sfuel"]),
              "%s: LEAVE after REFUEL: NAV's tanks %d/%d (want the record's %d/%d)"
              % (tag, nv.jfuel, nv.sfuel, sh["jfuel"], sh["sfuel"]))
        shot(m, tag, "f5-launched-refueled")
        # 6. NO JUMP FUEL
        nb = g["nodes"][home]["nb"]
        to = next((j for j in nb if not R.sys_stocks(G.system_bytes(G.generate(
            G.node_context(g, j))), False)), nb[0])
        nv_poke(m, p, "JFUEL", 0)
        p.wait_ticks(2)
        sc = p.block()["segs"]["SCENE"] << 4
        m.write(sc + K["RRSL"] + K["RRSL_LANE"], bytes([to + 1]))
        p.wait_ticks(6)
        nv = NK.nav_now(m, p)
        nt = RG.note(m, p)
        check(nv.mode == N.NM_AREA and nv.llen == 0 and nv.jfuel == 0 and b"NO JUMP FUEL" in nt,
              "%s: a lane on an empty jump tank: NAV mode %d, llen %d, the tank %d, the note %r "
              "(want AREA, none, 0, NO JUMP FUEL)" % (tag, nv.mode, nv.llen, nv.jfuel, nt))
        p.wait_ticks(3)
        shot(m, tag, "f6-no-jump-fuel")
        # 7. A LANE WITH A LANE TO SPARE: the jump tank poked to the lane's
        # cost and the far node's least lane, the lane to that neighbour (no
        # jump fuel for sale there): not stranded
        lc, cm = G.cost_ab(g, home, to), G.cmin(g, to)
        nv_poke(m, p, "JFUEL", lc + cm)
        p.wait_ticks(2)
        m.write(sc + K["RRSL"] + K["RRSL_LANE"], bytes([to + 1]))
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_LANE"], "the lane", 10.0)
        except M.MartyError:
            pass
        nv = NK.nav_now(m, p)
        check(nv.mode == N.NM_LANE and nv.jfuel == cm,
              "%s: a lane on %d: NAV mode %d, the jump tank %d (want LANE, %d: its cost %d "
              "spent at the entry)" % (tag, lc + cm, nv.mode, nv.jfuel, cm, lc))
        shot(m, tag, "f7-lane-out")
        M.until(m, lambda mm: NK.nav_now(mm, p).mode not in (N.NM_LANE,), "the arrival", guest=60.0)
        p.wait_ticks(30)
        nv = NK.nav_now(m, p)
        check(not nv.flags & N.NVF_STRAND and p.block()["mode"] != K["RRMO_RESULT"],
              "%s: the arrival at %s with a lane in the tank: NAV flags %02X (want no STRAND)"
              % (tag, g["nodes"][to]["name"], nv.flags))
        # 8. STRANDED BY THE STOCK (19.18.10, RR_SIMVER 37): HOME stocks jump
        # fuel, but every stocking station there is SOLD OUT in the run's
        # station records - the last lane back home strands the run, and the
        # arrival's record carries the lanes sold (byte 15, NAV's stamp)
        hs = G.system_bytes(G.generate(G.node_context(g, home)))
        hp = G.parse_record(hs)["pois"]
        hfirst = next(i for i, x in enumerate(hp) if x["kind"] == N.K_STATION)
        tb = RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_STNS"], R.STNREC_BYTES)
        sold = {}
        for i, x in enumerate(hp):
            if x["kind"] == N.K_STATION:
                a = R.station_jamt(struct.unpack_from("<H", hs, 10)[0], i, hs[13], x["model"],
                                   x["faction"], i == hfirst, hs[15], i == hfirst, i != hfirst)
                if a:
                    tb = R.stnrec_put(tb, home, i, sold=a)
                    sold[i] = a
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_STNS"], tb)
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_VMAP"] + 2 * home, b"\xff\xff")   # (27.7 (P))
        check(bool(sold) and R.sys_stocks(hs, True) and not R.sys_stocks(R.record_sold(hs, tb, home), True),
              "%s: home stocks jump fuel %r, and is sold out by the records" % (tag, sold))
        nv_poke(m, p, "JFUEL", G.cost_ab(g, to, home))      # (the lane home's cost, exactly)
        M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode == N.NM_AREA,
                "the drive to charge", guest=60.0)
        m.write(sc + K["RRSL"] + K["RRSL_LANE"], bytes([home + 1]))
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_LANE"], "the lane home", 10.0)
        except M.MartyError:
            pass
        nv = NK.nav_now(m, p)
        check(nv.mode == N.NM_LANE and nv.jfuel == 0,
              "%s: the last lane: NAV mode %d, the jump tank %d (want LANE, 0: spent at the "
              "entry)" % (tag, nv.mode, nv.jfuel))
        shot(m, tag, "f8-last-lane")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT: STRANDED", 60.0)
        except M.MartyError:
            pass
        p.wait_ticks(60)
        d = p.block()
        nv = NK.nav_now(m, p)
        why, rec = RG.rrec(p)
        name = g["nodes"][home]["name"]
        stt = rec[K["RRRS_STATE"]]
        sysn = RG.state_read(m, p, K["RRST_SYS"], 512)
        st15 = {i: sysn[16 + 16 * i + 15] for i in sold}
        check(d["mode"] == K["RRMO_RESULT"] and nv.flags & N.NVF_STRAND and stt == R.SS_STRANDED
              and st15 == sold,
              "%s: the arrival home, its stations sold out: mode %d, NAV flags %02X, the slot's "
              "state %d, the record's lanes sold %r (want RESULT, NVF_STRAND, STRANDED %d, %r)"
              % (tag, d["mode"], nv.flags, stt, st15, R.SS_STRANDED, sold))
        shot(m, tag, "f9-stranded-sold-out")
    if len(FAILS) == nf:
        print("regulusfuel: %s: an empty jump tank at NEW RUN, NAV's instruments, a jump spent, a jump "
              "past the tank started, dry on the way, REFUEL and its launch, NO JUMP FUEL, "
              "STRANDED" % tag,
              flush=True)


def main():
    need(RG.RF.SYSIMG, RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in RG.MACHINES:
        if only and tag != only:
            continue
        one(tag, machine)
    print("regulusfuel: the dry roll's draws at arm_roll's breakpoint %r (255 made 254)" % DRAWS)
    if FAILS:
        print("regulusfuel: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusfuel: ok")


if __name__ == "__main__":
    main()
