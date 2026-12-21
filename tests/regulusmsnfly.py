#!/usr/bin/env python3
"""regulusmsnfly - two MISSIONS FLOWN END TO END (REGULUS-SPEC 24.4, 24.6,
24.7; the missions plan's M2/M4 "a whole chain FLOWN" - the row
`regulus-mission-flown`) on the emulated 5150's CGA, a lone Hercules and the XT's VGA
(--only cga|herc|vga: one). A real NEW RUN docked at its home station (the
seed regulusmission.choose's, fly=True: 2A17's NOMAR when written), every
log byte, credit and hold cell held to tools/rrmsn.py's Run (and rrtalk.play
with it as the mission model) at each step:

  1. THE SPARE PUMP (m1, GORSE, an in-system DELIVER: one ARRIVE step). The
     station's faction byte written GORSE CO.'s (as regulus-mission does:
     NEW RUN's home is MERIDIAN's, and m1 is GORSE's), re-docked, MISSIONS:
     the board Run.board's, {B1} THE SPARE PUMP, TAKE THE JOB - the log's
     slot 0 Run.act's, the crate aboard; ON MY WAY.
  2. WANTED: 1 PIRATE (m3, THE FEDS, a cross-system HUNT: a SHORT at the
     rival's nearest node, KILL, then a DOCK at a station THERE - 24.4.1.1,
     forward only). The faction byte
     written THE FEDS' and NOMAR's tier 2 in the run's node table (m3 wants
     a tier 2-7 FEDS station; 2A17 has none near home) - the board
     Run.board's with that tier, {B1} WANTED, I'LL FILE IT: slot 1.
  3. m1 FLOWN: LEAVE, the zones calmed; the step's planet PREDICTED by
     24.4.4 (the ordinal as taken mod the planets unvisited at the first
     SYSTEM tick after the take - NAV's ne_mhere resolves an in-system step
     there, 2026-12-11 - and held RESOLVED before any jump); the map's J there: the
     step FIRES on the arrival - GORSE's survey crew, its talk MG1CREW at
     once (the step's node, a pilot speaking); HERE'S YOUR PUMP, BREATHE
     EASY: the log (slot 0 freed, DONE 1, GORSE +1), the credits (+ the
     pay) and the hold (the crate swept) rrtalk.play's with the Run.
  4. m3 FLOWN: two REAL lanes to RIDUS (the rival SCALLYWAGS' nearest; the
     model departs and arrives with them); the step's place resolved on the
     arrival; the J there drops out SHORT: a SCALLYWAGS fighter, MG3TAUNT
     at once; YOU'RE UNDER ARREST: the fight. The pirate pinned at hull 1
     ahead (a poke of the harness's, as regulus-salvage's kill) and SHOT
     DOWN by the player's fire: the step moves to the DOCK (Run.ship_gone,
     killed), placed `here`. The map's J to a station of that system, C,
     REQUEST DOCKING: MG3CLAIM opens before the menu; CLAIM THE BOUNTY: the log
     (slot 1 freed, DONE 2, FEDS +1, SCALLYWAGS -1) and the credits (+ the
     pay) Run's; REQUEST DOCKING: the station menu.

THE BUG IT FOUND (fixed beside it): a step's record carries EF_ATONCE (24.2:
"the talk opens at the fire") and SCR's ne_scr honoured it only for a fire
with NO ship - MG1CREW's crew and MG3TAUNT's pirate raised a hail (or, a
CIVIL ship, nothing on the line) and waited for C. With ne_scr's `NET_ATONCE`
test removed, step 3 FAILS (mode SYSTEM, no talk at the planet).

Red arms (MSNFLYRED=): `place` - m1's J goes to ANOTHER planet: no step
fires there (FAILS); `fail` - WHAT PUMP? taken where HERE'S YOUR PUMP is
expected: the log, standing and credits FAIL; `nokill` - m3's pirate left
alive and the system left by a lane: the mission FAILED, not at its DOCK
(FAILS). MSNFLYSHOTS=dir keeps the glass.

    python3 tests/regulusmsnfly.py [--only cga|herc|vga]
"""
import copy
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusarrival as RA                                 # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushailarr as HA                                 # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusmission as RMI                                # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RSD                                   # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
import rrsim as S                                           # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
GSEED = 0x2A17                              # (RMI.choose(fly=True): the model's pick)
GORSE, FEDS = 2, 4
MLOG = K["RRST_RUN"] + K["RRRN_MLOG"]
HOLD = K["RRST_RUN"] + K["RRRN_HOLD"]
CRED = K["RRST_RUN"] + K["RRRN_CREDITS"]
KILLS = K["RRST_RUN"] + K["RRRN_KILLS"]
NODES = K["RRST_RUN"] + K["RRRN_NODES"]
TIER = 2                                    # NOMAR's, staged for m3's giver
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusmsnfly: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("MSNFLYSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def chunk_nodes(talk):
    """the mixed group's chunk holding `talk` (23.19.9), as REGULUS.ENC packs
    it -> ({chunk node id: node}, {node name: id} of the talk)"""
    ch = next(c for sd in E.SETS if sd["flags"] & E.SF_MREG    # (23.20: its MISSION part)
              for c in E.chunk_talks(E.set_talks(sd))
              if any(t["name"] == talk for t in c))
    ids = E.chunk_ids(ch)
    nodes = {ids[(t["name"], nd["name"])]: TK.read_node(TK.node_bytes(t, nd, ids), 0)
             for t in ch for nd in t["nodes"]}
    return nodes, {nd: i for (t, nd), i in ids.items() if t == talk}


def mlog(m, p):
    return bytes(RG.state_read(m, p, MLOG, MS.MSN_BYTES))


def credits(m, p):
    return struct.unpack("<I", RG.state_read(m, p, CRED, 4))[0]


def hold(m, p):
    return RS.hold_of(RG.state_read(m, p, HOLD, 2 * RS.CELLS))


def log_is(m, p, run, tag, what):
    got = mlog(m, p)
    return check(got == bytes(run.m), "%s: %s: the log block\n   guest %s\n   rrmsn %s"
                 % (tag, what, got.hex(), bytes(run.m).hex()))


def take(m, p, lst, tag, form, run, cells, nrows, sel, name, shotn):
    """the station's MISSIONS: the board Run.board's (RMI.open_board), {B1}
    the offer `name`, its first choice (the take), ON MY WAY -> the slot"""
    board, c, _echk = RMI.open_board(m, p, lst, tag, form, run, cells, nrows, sel, shotn)
    bi = RMI.offer_at(m, p, board, RMI_NAMES[name])
    if not check(bi is not None, "%s: the board %r (want %s on it)" % (tag, c["board_rows"], name)):
        return None
    run.act(c, "board", [bi + 1])
    run.last_ord = board[bi]["ord"]         # (the ordinal as offered, 24.4.3)
    RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)      # {B1}: the offer
    rows, _n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)   # the take
    k = MS.free_slot(run.m)
    run.act(c, "mission", [0])
    st1 = run.step(RMI_NAMES[name], 1)
    if name == "THE SPARE PUMP":           # (`give MCARGO 1`: the crate)
        run.give_cargo(c, 1)
    log_is(m, p, run, tag, "%s taken (slot %d)" % (name, k))
    shot(m, tag, shotn + "-taken")
    NK.key(p, "Enter", "Enter: ON MY WAY")
    p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu again", 20.0)
    p.wait_ticks(6)
    print("regulusmsnfly: %s: %s taken off the board: slot %d, pay %d, its step at node %d "
          "(kind %d)" % (tag, name, k, board[bi]["pay"], board[bi]["tnode"], st1["kind"]), flush=True)
    return k


def leave(m, p):
    NK.key(p, "Escape", "LEAVE")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
    p.wait_ticks(40)


def sysrec(m, p):
    raw = NK.whole(m, p)[3]
    return bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + 512])


def vmap(m, p, node):
    return struct.unpack("<H", bytes(RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_VMAP"]
                                                   + 2 * node, 2)))[0]


def predict(m, p, step, ordinal, node, vis=None, run=None, skip=None):
    """24.4.4: rrmsn.resolve - the ordinal mod the system's POIs of the step's
    classes whose WHERE YOU HAVE BEEN bit is clear, then of a wider tier
    (ne_mres) -> (that POI, the first tier's candidates).
    The bits are those AT THE ASK: `vis` the node's word as it stood then
    (None: as it stands now). A lane arrival asks (ne_lane -> ne_entry)
    BEFORE si_tick sets the arrived-through gate's bit, so that gate is
    still a candidate there - read the word before the lane, not after"""
    sy = sysrec(m, p)
    if vis is None:
        vis = vmap(m, p, node)
    classes = [E.place_class(sy[16 + 16 * i:32 + 16 * i]) for i in range(sy[3])]
    cands = [i for i in range(sy[3]) if not vis >> i & 1 and step["places"] >> classes[i] & 1]
    # (24.4.4.1-2) THE TARGETS TAKEN, as STN's ms_tkn and NAV's ne_tkn build
    # them: other live entries' resolved places on this node (slot `skip` the
    # step's own) and NAV's HERE, where the player stands - rrmsn.taken. The
    # player has not moved between the ask and this read (a lane arrival
    # holds at its gate, an accept at the station)
    tkn = MS.taken(run.m, node, skip, NK.nav_now(m, p).here) if run is not None else 0
    return MS.resolve(ordinal, step["places"], classes, vis, tkn), cands  # (the tiers:
                                                    # rrmsn.resolve, 2026-12-11)


def talk_open(m, p, what, guest=20.0):
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], what, guest)
    except M.MartyError:
        pass
    return p.block()["mode"] == K["RRMO_HOLD"]


def tblock(m, p):
    b = bytes(RG.state_read(m, p, K["RRST_TALK"], 8))
    return b[K["RRTB_NODE"]], b[K["RRTB_SPK"]]


def play_ctx(m, p, lst, run, k):
    """the talk's context as the guest holds it, the Run its mission model
    with slot k the talk's"""
    run.talk_slot = k
    rb = RG.run_block(m, p)
    v = list(struct.unpack("<HH", RA.stn(m, p, lst, "st_tv0", 4)))
    return TK.ctx_new(credits=credits(m, p), hold=list(hold(m, p)), v=v, msn=run,
                      here=rb[K["RRRN_NODE"]], gseed=GSEED, docked=False)


def finish(m, p, lst, tag, cells, nrows, keys, what, mode):
    """the talk's text out, then each key in turn (Enter takes the selected
    choice, Down moves it), until the mode"""
    RA.typed(m, p, lst, lambda: None, cells, nrows)
    for i, k in enumerate(keys):
        if p.block()["mode"] == mode:
            break
        if k == "Enter" and i < len(keys) - 1:
            RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        else:
            NK.key(p, k, what)
            p.wait_ticks(2)
            RA.past_ledger(m, p, lst)       # (REGULUS-SPEC 20.17)
    p.wait(lambda d: d["mode"] == mode, what, 20.0)
    p.wait_ticks(20)


def fly_m1(m, p, lst, tag, run, k, cells, nrows, red, placed):
    pi = RMI_NAMES["THE SPARE PUMP"]
    st = run.step(pi, 1)
    here = RG.run_block(m, p)[K["RRRN_NODE"]]
    ordinal, vis = placed                   # (the ordinal as offered, the bits at
    poi, cands = predict(m, p, st, ordinal, here, vis, run, k)  # the accept: STN's ms_res)
    if not check(poi is not None, "%s: m1: no unvisited planet here (%r)" % (tag, cands)):
        return
    lg = mlog(m, p)                         # (24.4.4, 2026-12-11: resolved AT ONCE -
    check(lg[k * MS.ML_SIZE + MS.ML_TPOI] == poi           # STN's ms_res at the
          and lg[k * MS.ML_SIZE + MS.ML_STATE] & MS.MLS_RES,  # accept; ne_mhere idle
          "%s: m1's place resolved %d (state %02X; 24.4.4 predicts %d: the ordinal %d of %r, "
          "resolved before any jump)" % (tag, lg[k * MS.ML_SIZE + MS.ML_TPOI],
                                         lg[k * MS.ML_SIZE + MS.ML_STATE], poi, ordinal, cands))
    go = poi
    if red == "place":
        go = next((c for c in cands if c != poi), None)
        if go is None:                      # (one planet: any other place)
            go = next(i for i in range(sysrec(m, p)[3]) if i != poi and not vmap(m, p, here) >> i & 1)
    print("regulusmsnfly: %s: m1's step: ordinal %d of planets %r -> POI %d; the J to %d"
          % (tag, ordinal, cands, poi, go), flush=True)
    npoi = sysrec(m, p)[3]
    HA.jump1(m, p, tag, go, npoi)
    opened = talk_open(m, p, "MG1CREW at once")
    node, spk = tblock(m, p)
    shot(m, tag, "f1-crew")
    if not check(opened and node == st["node"] and spk & K["RRTS_PILOT"]
                 and NK.nav_now(m, p).here == poi,
                 "%s: arriving at POI %d: mode %d, the talk's node %d speaker %02X, HERE %d "
                 "(want HOLD, MG1CREW's %d, a pilot, the step's POI %d)"
                 % (tag, go, p.block()["mode"], node, spk, NK.nav_now(m, p).here, st["node"], poi)):
        return
    check(mlog(m, p)[k * MS.ML_SIZE + MS.ML_STATE] & MS.MLS_FIRED, "%s: m1's entry FIRED" % tag)
    nodes, _ids = chunk_nodes("MG1CREW")
    lg0 = mlog(m, p)
    run.m[:] = lg0                          # (FIRED and resolved: the guest's, checked)
    ctx = play_ctx(m, p, lst, run, k)
    cr0 = ctx["credits"]
    c, tr = TK.play(st["node"], [1, 1], ctx, nodes=nodes)
    keys = ["Enter", "Enter"]
    if red == "fail":
        keys = ["ArrowDown", "ArrowDown", "Enter", "Enter"]     # WHAT PUMP?
    finish(m, p, lst, tag, cells, nrows, keys, "SYSTEM after MG1CREW", K["RRMO_SYSTEM"])
    shot(m, tag, "f2-paid")
    log_is(m, p, run, tag, "m1 DONE (HERE'S YOUR PUMP, BREATHE EASY)")
    check(credits(m, p) == c["credits"] and c["credits"] > cr0,
          "%s: m1's pay: credits %d (rrtalk %d, from %d)" % (tag, credits(m, p), c["credits"], cr0))
    check(hold(m, p) == TK._cells(c) and MS.I_MSN0 + k not in [i for i, _n in hold(m, p)],
          "%s: m1's crate: the hold %r (rrtalk %r)"
          % (tag, [x for x in hold(m, p) if x[0]], [x for x in TK._cells(c) if x[0]]))
    print("regulusmsnfly: %s: m1 FLOWN: the pump delivered at POI %d, slot %d freed, credits "
          "%d -> %d, %s" % (tag, poi, k, cr0, credits(m, p), tr), flush=True)


def lanes(m, p, tag, g, path, run):
    """real lanes along `path` (RG.fly_lane), the model departing and
    arriving with each, the new system calmed"""
    for a, b in zip(path, path[1:]):
        RG.tanks_full(m, p)
        run.depart()
        if RG.fly_lane(m, p, tag, g, a, to=b) is None:
            return False
        run.arrive()
        p.wait_ticks(20)
        RG.calm(m, p, None)
    return True


def pin_kill(m, p, tag):
    """the pirate pinned 900 hu dead ahead at hull 1, shields 0, frozen (the
    harness's poke, as regulus-salvage's kill: the fight is not the
    subject); Space held until the enemy is gone -> RRRN_KILLS moved"""
    stl = p.block()["segs"]["STATE"] << 4
    k0 = struct.unpack("<H", RG.state_read(m, p, KILLS, 2))[0]

    def pin(mm):
        fl = mm.read(stl + S.offs_of("flags"), 1)[0]
        mm.write(stl + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
        mm.write(stl + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
        mm.write(stl + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
        mm.write(stl + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
        mm.write(stl + S.offs_of("P"), bytes(6) + struct.pack("<i", 900)[:3])
        mm.write(stl + S.offs_of("pspeed"), struct.pack("<h", 0))
    M.heap_read(m, pin, "the pirate pinned")
    m.key("Space", down=True, up=False)
    try:
        M.until(m, lambda mm: not mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                "the pirate shot down", guest=30.0)
    except M.MartyError:
        pass
    finally:
        m.key("Space", down=False, up=True)
    p.wait_ticks(20)
    return struct.unpack("<H", RG.state_read(m, p, KILLS, 2))[0] - k0


def fly_m3(m, p, lst, tag, g, run, k, cells, nrows, red):
    pi = RMI_NAMES["WANTED: 1 PIRATE"]
    st = run.step(pi, 1)
    home = g["home"]
    tnode = run.m[k * MS.ML_SIZE + MS.ML_TNODE]
    path = RG.lane_path(g, home, tnode)
    print("regulusmsnfly: %s: m3's step at node %d (%s): the lanes %r"
          % (tag, tnode, g["nodes"][tnode]["name"], path), flush=True)
    vis0 = vmap(m, p, tnode)                # (24.4.4: the bits AT THE ASK - the
    if not lanes(m, p, tag, g, path, run):  # gate arrived through is marked
        return                              # after it, so read them before)
    b = k * MS.ML_SIZE                      # (24.4.4: NAV resolves the place at
    poi, cands = predict(m, p, st, run.m[b + MS.ML_TPOI], tnode, vis0, run, k)  # the arrival's
    if poi is None:                                                 # ask; rrmsn has
        run.m[b + MS.ML_STATE] |= MS.MLS_ANY                        # no resolution)
    else:
        run.m[b + MS.ML_TPOI] = poi
        run.m[b + MS.ML_STATE] |= MS.MLS_RES
    print("regulusmsnfly: %s: m3's place: the ordinal of %r -> POI %s" % (tag, cands, poi),
          flush=True)
    log_is(m, p, run, tag, "m3 at the rival's node (%d lanes arrived), its place resolved"
           % (len(path) - 1))
    e = mlog(m, p)[k * MS.ML_SIZE:(k + 1) * MS.ML_SIZE]
    if not talk_open(m, p, "MG3TAUNT", 2.0):
        check(e[MS.ML_STATE] & MS.MLS_RES, "%s: m3's place not resolved on the arrival "
              "(state %02X)" % (tag, e[MS.ML_STATE]))
        HA.jump1(m, p, tag, e[MS.ML_TPOI], sysrec(m, p)[3])
    opened = talk_open(m, p, "MG3TAUNT at once")
    node, spk = tblock(m, p)
    shot(m, tag, "f3-taunt")
    if not check(opened and node == st["node"] and spk & K["RRTS_PILOT"]
                 and NK.nav_now(m, p).here != e[MS.ML_TPOI],
                 "%s: the J to POI %d: mode %d, node %d speaker %02X, HERE %d (want HOLD, "
                 "MG3TAUNT's %d, a pilot, SHORT of it)" % (tag, e[MS.ML_TPOI], p.block()["mode"],
                                                          node, spk, NK.nav_now(m, p).here,
                                                          st["node"])):
        return
    run.m[:] = mlog(m, p)                   # (FIRED: the guest's)
    nodes, _ids = chunk_nodes("MG3TAUNT")
    c, tr = TK.play(st["node"], [1], play_ctx(m, p, lst, run, k), nodes=nodes)
    check(tr[-1] == ("end", "fight"), "%s: rrtalk: YOU'RE UNDER ARREST %r (want the fight)" % (tag, tr))
    finish(m, p, lst, tag, cells, nrows, ["Enter"], "the fight", K["RRMO_SYSTEM"])
    check(RG.state_read(m, p, K["RRST_TALK"] + 3, 1)[0] == 2, "%s: MG3TAUNT: the outcome FIGHT" % tag)
    log_is(m, p, run, tag, "m3 after the taunt (a KILL step waits for its ship)")
    if red == "nokill":
        run.ship_gone(k, True)              # (the row's expectation unmoved)
        back = RG.lane_path(g, tnode, home)
        lanes(m, p, tag, g, back[:2], MS.Run(g, GSEED, run.pool, bytearray(run.m)))
        log_is(m, p, run, tag, "m3 with its pirate alive and the system left")
        return
    killed = pin_kill(m, p, tag)
    shot(m, tag, "f4-killed")
    run.ship_gone(k, True)
    check(killed == 1, "%s: the pirate shot down: RRRN_KILLS + %d (want 1)" % (tag, killed))
    log_is(m, p, run, tag, "m3's pirate KILLED: the step a DOCK at a station of its node")
    sy = sysrec(m, p)                       # (24.4.1.1: claimed where it was killed -
    spoi = next(i for i in range(sy[3])     # the step's TPOI 0FFh, any station there)
                if E.place_class(sy[16 + 16 * i:32 + 16 * i]) == E.N.K_STATION - 1)
    HA.jump1(m, p, tag, spoi, sy[3])
    claim = run.step(pi, 2)["node"]
    RG.hail_dock(m, p, tag)                 # (a system never docked in: no greeting)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] != 1
               and RA.stn(m, p, lst, "st_tnode")[0] == claim, "MG3CLAIM", 20.0)
    except M.MartyError:
        pass
    RA.typed(m, p, lst, lambda: None, cells, nrows)
    shot(m, tag, "f5-claim")
    if not check(RA.stn(m, p, lst, "st_scr")[0] != 1 and RA.stn(m, p, lst, "st_tnode")[0] == claim,
                 "%s: docking there: st_scr %d, node %d (want MG3CLAIM's %d before the menu)"
                 % (tag, RA.stn(m, p, lst, "st_scr")[0], RA.stn(m, p, lst, "st_tnode")[0], claim)):
        return
    run.m[:] = mlog(m, p)                   # (FIRED by st_mdock: the guest's)
    nodes, _ids = chunk_nodes("MG3CLAIM")
    ctx = play_ctx(m, p, lst, run, k)
    cr0 = ctx["credits"]
    c, tr = TK.play(claim, [1], ctx, nodes=nodes)
    RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
    shot(m, tag, "f6-paid")
    log_is(m, p, run, tag, "m3 DONE (CLAIM THE BOUNTY)")
    check(credits(m, p) == c["credits"] and c["credits"] > cr0,
          "%s: m3's bounty: credits %d (rrtalk %d, from %d)" % (tag, credits(m, p), c["credits"], cr0))
    NK.key(p, "Enter", "Enter: REQUEST DOCKING")
    try:
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu", 20.0)
    except M.MartyError:
        pass
    check(p.block()["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] == 1,
          "%s: REQUEST DOCKING: mode %d, st_scr %d (want the menu)"
          % (tag, p.block()["mode"], RA.stn(m, p, lst, "st_scr")[0]))
    print("regulusmsnfly: %s: m3 FLOWN: the pirate killed at node %d, claimed there, credits "
          "%d -> %d" % (tag, tnode, cr0, credits(m, p)), flush=True)


RMI_NAMES = {}


def one(tag, machine, form, lst, red):
    SP, SH = RG._maps()
    g = G.galaxy(GSEED)
    run, names = RMI.model(g)
    RMI_NAMES.update(names)
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
    sel = lst.bss("st_sel")
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        here = RG.run_block(m, p)[K["RRRN_NODE"]]
        spoi = RG.run_block(m, p)[G.run_at("run_flags") + 1] - 1
        leave(m, p)
        # 1. m1 off GORSE's board
        RG.state_poke(m, p, K["RRST_SYS"] + 16 + 16 * spoi + 10, bytes([GORSE]))
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "docked at GORSE's", 30.0)
        p.wait_ticks(6)
        vis_t = vmap(m, p, here)            # (24.4.4, 2026-12-11: STN resolves an
        k1 = take(m, p, lst, tag, form, run, cells, nrows, sel, "THE SPARE PUMP", "t1")
        placed = None                       # in-system step AT THE ACCEPT - the
        if k1 is not None:                  # ordinal as offered, the bits docked)
            placed = (run.last_ord, vis_t)
        leave(m, p)
        # 2. m3 off THE FEDS' board, NOMAR a tier-2 node
        RG.state_poke(m, p, K["RRST_SYS"] + 16 + 16 * spoi + 10, bytes([FEDS]))
        nb = RG.state_read(m, p, NODES + 8 * here + 2, 1)[0]
        RG.state_poke(m, p, NODES + 8 * here + 2, bytes([(nb & 0xF0) | TIER]))
        g["nodes"][here]["tier"] = TIER
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "docked at the FEDS'", 30.0)
        p.wait_ticks(6)
        k3 = take(m, p, lst, tag, form, run, cells, nrows, sel, "WANTED: 1 PIRATE", "t3")
        leave(m, p)
        RG.calm(m, p, None)                 # (no interception, no other encounter:
        if k1 is not None:                  # a step asks the log first, 24.6)
            fly_m1(m, p, lst, tag, run, k1, cells, nrows, red, placed)
        if k3 is not None and red != "place":
            fly_m3(m, p, lst, tag, g, run, k3, cells, nrows, red)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    red = os.environ.get("MSNFLYRED", "")
    global GSEED
    GSEED = RMI.choose(fly=True, tier=TIER).gs
    if RSD.pick_only():
        sys.exit(0)
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst, red)
    fails = FAILS + RMI.FAILS + HA.FAILS + RG.FAILS
    if fails:
        print("regulusmsnfly: %d FAILED" % len(fails))
        sys.exit(1)
    print("regulusmsnfly: OK")


if __name__ == "__main__":
    main()
