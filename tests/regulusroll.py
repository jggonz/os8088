#!/usr/bin/env python3
"""regulusroll - A ROLLED TALK on the glass (REGULUS-SPEC 20.14, 20.15; the
talk-rolls plan's wave R5, the row `regulus-roll`): a real NEW RUN on the
emulated 5150 with CGA, a lone Hercules (1bpp) and an XT's VGA. LEAVE, the
zones calmed (RG.calm: no interception, every encounter's weight 0). Its
seed is CHOSEN (choose(), tests/regulusseed.py): the first from 2A17 whose
roll loads EVMINES' group (REGULUS-SPEC 23.19) and whose home holds a
place EVMINES forced is the entry of AND whose SHORT is armed there
(rrenc.short_kept, 23.4.3.1: at a beacon only when its own stream keeps
it, else the ARRIVAL fires it, the beacon held - 2A18's POI 7 is one of
those) - `the beacon` below (`--pick-only` prints it).

  1. PARFED, converted in R1: RRRN_JUMPS FORCED to the lanes-crossed count
     whose draw rrtalk.roll says picks CONTEST IT's SECOND outcome, UPHELD
     (56 of 256, the FEDS' standing under 2: the `ifrep` mod off). A FEDS
     patrol spawned holding (SPAWN_PARLEY, rrnav.pilot_for), C: its FINE
     node typed equal to rrtalk.page; Esc (CONTEST IT, the last choice):
     every put of the next node laid on a canvas - the node st_tnode names
     is rrtalk.play's with the run's seed, HERE, the forced JUMPS and the
     standing, the page equal to rrtalk.page of it, and EVERY CELL WRITTEN
     ONCE (no erase-then-letter, CLAUDE.md's rule 2); its one choice: the
     outcome LEAVE (UPHELD's CLOSE CHANNEL), not APPEAL's FIGHT.
  2. EVMINES (R2's minefield, a SHORT at a gate, belt, wreck or beacon):
     JUMPS forced to the count whose draw picks THREAD THE FIELD's SCRAPED
     (`hurt 10`), EVMINES alone weighted in the pool and the beacon's bit
     cleared; the map's J to the beacon drops out short, the talk AT ONCE;
     Enter on THREAD THE FIELD: the node rrtalk.play's (SCRAPED), typed
     equal to rrtalk.page, every cell once, the foot `HULL -10%`
     (rrtalk.hurt's word); ONWARD: SYSTEM, and the hull FLT flies - what
     the HUD draws, the sim's phull - equal to rrsim.apply_hurt(HURT_HULL,
     10) of the hull before the choice (never the last point).

The red arms: JUMPS forced to the count that picks the OTHER outcome while
the row still expects UPHELD and SCRAPED. ROLLRED=1: PARFED's APPEAL - the
node, the page and the outcome (FIGHT) FAIL, and the row stops there (a
fight follows); ROLLRED=2: EVMINES' THREADED - the node, the page, the foot
and the hull FAIL.
ROLLSHOTS=dir keeps the glass; ROLLPUTS=1 prints every put.

    python3 tests/regulusroll.py [--only cga|herc|vga]
"""
import copy
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(HERE, "unit"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusarrival as RA                                 # noqa: E402
import regulusenc as RE                                     # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushailarr as HA                                 # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RSD                                   # noqa: E402
import rrenc as E                                           # noqa: E402
import rrnav as NV                                          # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
import rrship as RS                                         # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
GSEED = 0x2A17                              # (choose(): the model's pick)
FEDS = 4                                    # rrfac: THE FEDS (PARFED)
BEACON = 7                                  # (choose(): a home place EVMINES forced hits -
                                            # a gate, belt, wreck or beacon; 2A17's was 7)
TALK = K["RRST_TALK"]
JUMPS = K["RRST_RUN"] + K["RRRN_JUMPS"]
STAND = K["RRST_RUN"] + K["RRRN_STAND"]
O_LEAVE, O_FIGHT = 3, 2                     # the talk block's outcome byte
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusroll: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("ROLLSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


class Rep:
    """rrtalk's `ifrep` (a mission-model condition, 24.11) against the
    guest's own standing bytes - rrtalk.cond answers True with no model"""
    def __init__(self, stand):
        self.stand = stand

    def cond(self, c, name, vals):
        assert name == "ifrep", name
        s = self.stand[vals[0] - 1]
        want = vals[1] - 256 if vals[1] & 0x80 else vals[1]
        return (s - 256 if s & 0x80 else s) >= want


def mines_nodes():
    """EVMINES' chunk, as REGULUS.ENC packs it: {chunk node id: node}, and
    the talk's ids - a chunk numbers its own nodes from 0 (rrenc.chunk_ids)"""
    sd = next(s for s in E.SETS if any(r["talk"] == "EVMINES" for r in s["recs"]))
    ch = next(c for c in E.chunk_talks(E.set_talks(sd)) if any(t["name"] == "EVMINES" for t in c))
    ids = E.chunk_ids(ch)
    nodes = {ids[(t["name"], nd["name"])]: TK.read_node(TK.node_bytes(t, nd, ids), 0)
             for t in ch for nd in t["nodes"]}
    return nodes, {nd: i for (t, nd), i in ids.items() if t == "EVMINES"}


def outcome(start, key, nodes, ctx):
    """rrtalk.play's node after `key` from `start` (None: the talk ended)"""
    c = copy.deepcopy(dict(ctx, msn=None))
    c["msn"] = ctx.get("msn")
    c, tr = TK.play(start, [key], c, nodes=nodes)
    tr = [t for t in tr if t[0] in ("node", "end")]
    return (tr[-1][1] if tr[-1][0] == "node" else None), c


def jumps_for(start, key, nodes, ctx, want, avoid):
    """the first lanes-crossed count (from 1) whose draw takes `key` to node
    `want`, and the first to any other (`avoid`, for the red arm)"""
    hit = miss = None
    for j in range(1, 4096):
        n, _ = outcome(start, key, nodes, dict(ctx, jumps=j))
        if n == want and hit is None:
            hit = j
        if n == avoid and miss is None:
            miss = j
        if hit is not None and miss is not None:
            return hit, miss
    raise SystemExit("regulusroll: no JUMPS reaches both outcomes (the premise moved)")


def typed1(m, p, lst, press, cells, nrows):
    """RA.typed, every put COUNTED per cell (REGULUS-SPEC 20.4, "drawn once,
    then typed"): the node's PAPER - the all-blank puts before the first
    put with a glyph in the text rows - and then the TYPING, the title, the
    revealed runs and the choices. -> (the canvas, the puts, the cells the
    paper wrote twice and the cells the typing wrote twice {(row, col): n})"""
    seg = p.block()["slots"]["M4"][0]
    tb = RA.tl().bss("st_tb")
    canvas = [[" "] * cells for _ in range(nrows)]
    paper, typing = {}, {}
    n = idle = 0
    typed = False
    m.breakpoints([{"type": "execseg", "seg": seg, "off": RA.tl().label("st_tput")}])
    press()
    while True:
        try:
            M.until(m, lambda mm: mm.stopped(), "a put", guest=1.5)
        except M.MartyError:
            idle += 1
            if RA.stn(m, p, lst, "st_tdone")[0] or idle > 4:
                break
            continue
        idle = 0
        r = m.regs()
        x, y, k = r["ax"] // 8, r["bx"] // 8, r["cx"]
        text = bytes(m.read((seg << 4) + tb, k)).decode("latin-1")
        if os.environ.get("ROLLPUTS"):
            print("put", x, y, k, repr(text))
        if y >= TK.TOP and text.strip():
            typed = True
        if y < nrows:
            tally = typing if (typed or y < TK.TOP) else paper
            for i, ch in enumerate(text):
                if x + i < cells:
                    canvas[y][x + i] = ch
                    tally[(y, x + i)] = tally.get((y, x + i), 0) + 1
        n += 1
        m.run()
    m.breakpoints([])
    m.run()
    if RA.ledger_up(m, p, lst):         # (REGULUS-SPEC 20.17: THE LEDGER first -
        RA.LEDGERS.append(canvas)       # THREAD THE FIELD's takefuel; passed,
        return typed1(m, p, lst, lambda: m.key("Enter"), cells, nrows)  # the node)
    return (canvas, n, {c: t for c, t in paper.items() if t > 1},
            {c: t for c, t in typing.items() if t > 1})


def page_is(tag, rows, nd, form, ctx, what):
    want, side, _l, _chs = TK.page(nd, form, ctx)
    if side is not None:                    # (the speaker's box is no text)
        x0, x1 = TK.box_cells(form, side)
        for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
            rows[r][x0:x1] = [" "] * (x1 - x0)
    got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    ok = True
    for r, w in enumerate(want):
        ok &= check(got.get(r, "") == w, "%s: %s: row %d %r (rrtalk %r)"
                    % (tag, what, r, got.get(r, ""), w))
    return ok


def once(tag, twice, what):
    """each cell once as the node's paper and once typed (20.4)"""
    pt, tt = twice
    return check(not pt and not tt, "%s: %s: cells the paper wrote twice %r, the typing %r "
                 "(want none: 20.4's each cell once)" % (tag, what, sorted(pt.items())[:6],
                                                        sorted(tt.items())[:6]))


def ctx_of(m, p, lst, **kw):
    rb = RG.run_block(m, p)
    return TK.ctx_new(gseed=GSEED, here=rb[K["RRRN_NODE"]],
                      jumps=struct.unpack_from("<H", rb, K["RRRN_JUMPS"])[0],
                      kills=struct.unpack_from("<H", rb, K["RRRN_KILLS"])[0],
                      ship=RS.ship_unpack(rb[RS.run3_at("run_ship"):RS.run3_at("run_ship")
                                             + RS.SHIP_SIZE]),
                      msn=Rep(RG.state_read(m, p, STAND, 8)), **kw)


def leg_parfed(m, p, lst, tag, form, cells, nrows, red):
    nodes = TK.topic_nodes("PARLEY")
    start = TK.START("PARFED")
    up, ap = TK.START("PARFED", "UPHELD"), TK.START("PARFED", "APPEAL")
    ctx = ctx_of(m, p, lst)
    j, jr = jumps_for(start, "esc", nodes, ctx, up, ap)
    RG.state_poke(m, p, JUMPS, struct.pack("<H", jr if red else j))
    ctx = ctx_of(m, p, lst)                 # (as the guest holds it now)
    if red:
        ctx["jumps"] = j                    # (the row's expectation unmoved)
    rec = struct.pack(S.SPAWN_FMT, 1, 2, S.ENEMY_SHIPS["raider"]["profile"] | NV.parley(FEDS, 2),
                      FEDS, *NV.intercept_spawn(0x37), NV.pilot_for(FEDS, 0))
    RG.state_poke(m, p, K["RRST_NAV"] + S.nvb()["SPAWN"], rec)
    p.wait_ticks(150)                       # (the contact, the hail 1 s after it)
    rows, _n, *twice = typed1(m, p, lst, lambda: m.key("KeyC"), cells, nrows)
    if not check(p.block()["mode"] == K["RRMO_HOLD"] and RA.stn(m, p, lst, "st_tnode")[0] == start,
                 "%s: C on the FEDS' hail: mode %d, node %d (want HOLD, PARFED's FINE %d)"
                 % (tag, p.block()["mode"], RA.stn(m, p, lst, "st_tnode")[0], start)):
        return
    name = RA.stn(m, p, lst, "st_tname", 10).split(b"\0")[0].decode("latin-1")
    v0 = struct.unpack("<H", RA.stn(m, p, lst, "st_tv0", 2))[0]
    ctx.update(name=name, v=[v0, 0])
    page_is(tag, rows, nodes[start], form, ctx, "PARFED's FINE")
    once(tag, twice, "PARFED's FINE")
    shot(m, tag, "r0-fine")
    want, c1 = outcome(start, "esc", nodes, ctx)
    check(want == up, "%s: rrtalk.play at JUMPS %d: node %r (the premise: UPHELD %d)"
          % (tag, ctx["jumps"], want, up))
    rows, n, *twice = typed1(m, p, lst, lambda: m.key("Escape"), cells, nrows)
    got = RA.stn(m, p, lst, "st_tnode")[0]
    print("regulusroll: %s: PARFED's CONTEST IT at HERE %d JUMPS %d: node %d (rrtalk %d), "
          "%d puts" % (tag, ctx["here"], struct.unpack("<H", RG.state_read(m, p, JUMPS, 2))[0],
                       got, want, n), flush=True)
    check(got == want, "%s: CONTEST IT: the outcome node %d (rrtalk.roll's %d, UPHELD)"
          % (tag, got, want))
    page_is(tag, rows, nodes[want], form, c1, "CONTEST IT's outcome (UPHELD)")
    once(tag, twice, "CONTEST IT's outcome")
    shot(m, tag, "r1-upheld")
    NK.key(p, "Enter", "Enter: the outcome's one choice")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the parley", 20.0)
    check(RG.state_read(m, p, TALK + 3, 1)[0] == O_LEAVE,
          "%s: UPHELD's CLOSE CHANNEL: the outcome %d (want LEAVE %d, not APPEAL's FIGHT)"
          % (tag, RG.state_read(m, p, TALK + 3, 1)[0], O_LEAVE))
    p.wait_ticks(200)                       # (the patrol turns, spools, jumps)


def leg_mines(m, p, lst, tag, form, cells, nrows, red):
    nodes, ids = mines_nodes()
    start, scr, thr = ids["FIELD"], ids["SCRAPED"], ids["THREADED"]
    ctx = ctx_of(m, p, lst, docked=False)
    j, jr = jumps_for(start, 1, nodes, ctx, scr, thr)
    RG.state_poke(m, p, JUMPS, struct.pack("<H", jr if red else j))
    k = next((i for i, r in enumerate(RE.POOL) if r["talk"] == "EVMINES"), None)
    if not check(k is not None, "%s: EVMINES is not in seed %04X's pool" % (tag, GSEED)):
        return
    home = RG.run_block(m, p)[K["RRRN_NODE"]]
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    RG.enc_weights(m, p, [0] * k + [RE.POOL[k]["weight"]])
    RE.vclear(m, p, home, BEACON)
    HA.jump1(m, p, tag, BEACON, npoi)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "EVMINES' talk", 10.0)
    except M.MartyError:
        pass
    node, spk, _, _v = RE.talk_block(m, p)
    if not check(p.block()["mode"] == K["RRMO_HOLD"] and node == start
                 and NK.nav_now(m, p).here != BEACON,
                 "%s: the J to the beacon: mode %d, node %d, HERE %d (want HOLD, EVMINES' FIELD "
                 "%d, SHORT of %d)" % (tag, p.block()["mode"], node, NK.nav_now(m, p).here,
                                       start, BEACON)):
        return
    rows, _n, *_tw = typed1(m, p, lst, lambda: None, cells, nrows)      # (its typing out)
    shot(m, tag, "r2-field")
    ctx = ctx_of(m, p, lst, docked=False, sfuel=99)
    if red:
        ctx["jumps"] = j
    want, c1 = outcome(start, 1, nodes, ctx)
    check(want == scr, "%s: rrtalk.play at JUMPS %d: node %r (the premise: SCRAPED %d)"
          % (tag, ctx["jumps"], want, scr))
    sa = p.block()["segs"]["STATE"] << 4
    m.pause()
    try:
        st = S.unpack_into(S.Rec(S.STATE), S.STATE, bytes(m.read(sa, S.STATE_SIZE)))
    finally:
        m.run()
    h0 = st.phull
    S.apply_hurt(st, S.HURT_HULL, c1["hurt"][0])
    rows, n, *twice = typed1(m, p, lst, lambda: m.key("Enter"), cells, nrows)
    got = RA.stn(m, p, lst, "st_tnode")[0]
    foot = RA.stn(m, p, lst, "st_cfoot", 20).decode("latin-1").strip()
    print("regulusroll: %s: EVMINES' THREAD THE FIELD at HERE %d JUMPS %d: node %d (rrtalk %d), "
          "%d puts, the foot %r" % (tag, ctx["here"],
                                    struct.unpack("<H", RG.state_read(m, p, JUMPS, 2))[0],
                                    got, want, n, foot), flush=True)
    check(got == want, "%s: THREAD THE FIELD: the outcome node %d (rrtalk.roll's %d, SCRAPED)"
          % (tag, got, want))
    page_is(tag, rows, nodes[want], form, c1, "THREAD THE FIELD's outcome (SCRAPED)")
    once(tag, twice, "THREAD THE FIELD's outcome")
    check(foot == c1["said"], "%s: SCRAPED's foot %r (rrtalk %r)" % (tag, foot, c1["said"]))
    shot(m, tag, "r3-scraped")
    NK.key(p, "Enter", "Enter: ONWARD")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the minefield", 20.0)
    p.wait_ticks(8)                         # (FLT takes the link's hurt, 12.12)
    hull = struct.unpack("<H", RG.state_read(m, p, S.offs_of("phull"), 2))[0]
    check(hull == st.phull and hull < h0,
          "%s: the hull after the minefield %d (rrsim.apply_hurt: %d less 10%% of %d = %d)"
          % (tag, hull, h0, st.pstat.hull_max, st.phull))
    shot(m, tag, "r4-hull")


def choose():
    """the seed (REGULUS-SPEC 23.19: the pool is the roll's): the first from
    2A17 whose roll loads EVMINES' group and whose home system has a place
    EVMINES FORCED is the entry of (regulusseed.Seed.forced) - its class,
    the place's arrival roll hit - and whose SHORT is ARMED there
    (rrenc.short_kept, 23.4.3.1: a beacon's that its stream does not keep
    fires ON ARRIVAL, the beacon held, so the J would not drop out) - set
    as RE's GSEED too (RE.premise's pool)"""
    global GSEED, BEACON

    def need(s):
        return s.rolls("EVMINES") and [i for i in s.forced("EVMINES")
                                       if E.short_kept(s.gs, s.home, i, s.pois[i])]
    sd, at = RSD.pick(need, "regulus-roll")
    GSEED = RE.GSEED = sd.gs
    RE.SEED[:] = [sd]
    BEACON = at[0]
    print("regulusroll: seed %04X: EVMINES forced at the home POI %d (kind %d)"
          % (GSEED, BEACON, sd.kind(BEACON)), flush=True)
    return sd


def one(tag, machine, form, lst, red):
    SP, SH = RG._maps()
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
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
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)
        leg_parfed(m, p, lst, tag, form, cells, nrows, red == "1")
        if red == "1":                      # (APPEAL's WEAPONS FREE: a fight,
            return                          # no flight to the beacon after it)
        leg_mines(m, p, lst, tag, form, cells, nrows, red == "2")
        print("regulusroll: %s: PARFED's roll and EVMINES' hurt seen" % tag, flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    red = os.environ.get("ROLLRED", "")
    choose()
    RE.premise("roll")                      # (the pool, as the guest holds it)
    if RSD.pick_only():
        sys.exit(1 if RE.FAILS else 0)
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst, red)
    fails = FAILS + HA.FAILS + RE.FAILS
    if fails:
        print("regulusroll: %d FAILED" % len(fails))
        sys.exit(1)
    print("regulusroll: OK")


if __name__ == "__main__":
    main()
