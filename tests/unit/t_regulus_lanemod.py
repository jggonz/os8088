#!/usr/bin/env python3
"""t_regulus_lanemod - Regulus Run's LANE (REGULUS-SPEC 18.20, Wave G6) as
ASSEMBLED in NAV (apps/regulus/rrlane.inc in a private tree's rrnav.bin)
equals the reference - rrnav.nav_tick's NM_LANE and lane_arrive, rrgal's
Run and lane_packet - tick for tick and frame for frame, on an 8086
emulated by unicorn (the row `regulus-lane-exact`).

t_regulus_navmod's harness (NAV alone, FLT's tick rrsim.tick on both
sides), on a RUN: INIT with RRSNF_RUN and galaxy 2A17h, then the reference's
rrgal.Run of the same seed. Three lanes, `gap` ticks of flight between:

  * A GATE'S CHOICE: RRSL_LANE (the destination + 1, as G5's choosing
    form writes it) poked into the link before a tick; the reference takes
    rrgal.Run.lane (EVT_LANE). The third lane goes back to the node the
    gate `here` names (rrgal.gate_node). A choice poked while a lane is
    flown is taken and does nothing (no abort, 18.20);
  * every tick: the word out, the mode row asked for and both blocks (the
    simulation's and NAV's) BYTE FOR BYTE; every frame: in a lane the
    tunnel's packet (no object, no backdrop, RRSC_MOVE and the dust, the
    marker list) against rrnav.nav_packet(..., 'lane'), elsewhere the
    SYSTEM packet as navmod compares it;
  * at each arrival RRST_SYS equals the destination's record (the
    generator ran in SLICES over the lane: each lane tick's instructions,
    the tick the record was made, printed), the RUN block's node, from,
    jumps and visited bit moved, and FLT's ring holds EVT_LANE and
    EVT_SYSREC as 18.20 encodes them;
  * per adapter: Hercules, CGA and the planar card (RRG_FMT 1, 2, 4);
  * Before the first lane, a choice of the current node and of a node
    that is no neighbour: refused by rrgal.Run.lane and by NAV (18.23.3).
  * RED ARMS: rg_lbend (the bend) doctored must part a FRAME; the lane's
    shortest transit (218 ticks: `mov cx, NV_LANE_T0`) doctored must part a TICK;
    NAV's neighbour compare made `cmp al, al` must part a TICK.
  * THE BLACK BOX ACROSS A LANE (18.25.4): rrgal.check_segments - a second
    lane cut at every offset of its 256-tick cut, F9 at every phase, each
    save replayed; red: the old cut (in fl_rec) fails it at the entry's and
    the arrival's ticks. FLT as assembled begins the fresh segment at its
    tick's END (fl_fresh) and not in fl_rec; red: the call a NOP.

    python3 tests/unit/t_regulus_lanemod.py
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrsim as S                                           # noqa: E402
import rrtables as T                                        # noqa: E402
import rrship as SH                                         # noqa: E402
import t_regulus_navmod as M                                # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402

K = dict(M.K)
K["FEVT_SYSREC"] = S.EVT_SYSREC
STATE, SCENE = M.STATE, M.SCENE
GSEED = 0x2A17
GAP = 150
ADS = {"herc": 1, "cga": 2, "planar16": 4}


class Host(M.Host):
    def __init__(self, img, adapter):
        a = T.ADAPTERS[adapter]
        M.GEO.setdefault(adapter, (ADS[adapter], a["w"], a["h"], a["w"], a["h"]))
        M.Host.__init__(self, img, adapter)
        self.n = 0
        self.mu.hook_add(UC_HOOK_CODE, self._cnt)   # (from the start: unicorn
        #                                             does not instrument a block
        #                                             it translated before a hook)

    def _cnt(self, uc, addr, size, ud):
        self.n += 1


class Part(Exception):
    pass


def lane_frame(h, ref, g):
    sc = h.scene()
    sc[K["RRSC_FLAGS"]] = K["RRSF_EXT"]
    h.mu.mem_write(SCENE << 4, bytes(sc))
    h.n = 0
    h.call(K["RRV_M_FRAME"], 0, 0)
    n = h.n
    sc = h.scene()
    exp = N.nav_packet(ref, None, g, "lane")
    X = K["RRSNX"]
    got = [list(struct.unpack_from("<hhBBBB", sc, X + 8 + 8 * k)) for k in range(sc[X])]
    bad = []
    if got != exp["marks"]:
        bad.append("markers %r, rrgal %r" % (got, exp["marks"]))
    if not sc[K["RRSC_FLAGS"]] & K["RRSF_NAVX"] or sc[X + 1]:
        bad.append("flags %02X, streak %d" % (sc[K["RRSC_FLAGS"]], sc[X + 1]))
    mv = struct.unpack_from("<H", sc, K["RRSC_MOVE"])[0]
    if (mv, sc[K["RRSC_NDUST"]], sc[K["RRSC_NOBJ"]], sc[K["RRSC_BD"]]) != (G.LANE_MOVE, G.LANE_NDUST, 0, 0):
        bad.append("move %d dust %d objects %d backdrop %d" % (mv, sc[K["RRSC_NDUST"]],
                                                              sc[K["RRSC_NOBJ"]], sc[K["RRSC_BD"]]))
    return bad, n, len(got)


def session(img, adapter, stats, gap=GAP, gseed=GSEED, jfuel=None, track=False, vfull=False,
            credits=0, owed=False, lode=False):
    """Three lanes; -> None or (tick, what differed). `jfuel`: the run's
    jump tank at the start (F1, 27.3: a lane dearer than it refused NO JUMP
    FUEL; one taken strands or not at the arrival - 27.7). `vfull`: every
    node's BEEN-AT word full (RRRN_VMAP, both sides: (P) clear), `credits`
    the bank (both sides: (A)). The tank is the CROWNS level 4's (27.5:
    three lanes' fuel). `track` (RR_SIMVER 56, 20.16.1): A TRACKER on the
    hull at the start - the odds byte's bit 7 and the RUN block's
    RRTX_TRACK - both gone at the first arrival. INIT's NEW RUN leaves its
    SET-UP owed (RRRNF_FRESH); here there is no SHL, so the harness does
    what SHL's first frame (sh_nset) and STN's LEAVE do before a run flies -
    FRESH cleared, the DOCK byte 0 - or NAV's FRAME would empty every packet
    (nv_dkhide, REGULUS-SPEC 23.19.13), which rrnav.nav_packet does not
    model: that is the station screen's moment, never a flown frame. `owed`
    (a RED ARM): the set-up left owed, nv_dkhide's empty view - which must
    part a FRAME at once. `lode` (RR_SIMVER 85, 12.7.11.2): the CORSAIR's ALT a
    LODESTONE with its rack EMPTY, both sides - each lane's entry gives it a
    round back (rrnav.lode_jump), stats["lode"] the guest's rack after each"""
    h = Host(img, adapter)
    b = h.state()
    b[K["RRST_SCEN"] + K["RRSN_FLAGS"]] = (K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"]
                                           | K["RRSNF_RUN"])
    struct.pack_into("<H", b, K["RRST_SCEN"] + K["RRSN_SYSSEED"], gseed)
    h.set_state(b)
    h.call(K["RRV_INIT"])
    h.call(K["RRV_M_TICK"], 0)
    r = G.Run(gseed, seed=1, jfuel=jfuel, level=4)
    if track:
        N.NavView(r.st.nav).odds |= N.ODDS_TRACK
    if lode:                            # (RR_SIMVER 85) LODESTONE fitted, empty
        S.set_stat(r.st.pstat, S.player_stat("corsair.x.lod"))
        r.st.pammo = [r.st.pstat.w[0].ammo, 0]
    M.put_sim(h, r.st)
    b = h.state()
    b[K["RRST_SCEN"] + K["RRSN_FLAGS"]] = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"]
    vo, co = SH.run3_at("run_vmap"), SH.run3_at("run_credits")
    if vfull:                           # (27.7 (P)) every POI of every node BEEN AT
        for blk, at in ((b, K["RRST_RUN"]), (r.blk, 0)):
            blk[at + vo:at + vo + 64] = b"\xff" * 64
    for blk, at in ((b, K["RRST_RUN"]), (r.blk, 0)):    # (27.7 (A)) the bank
        struct.pack_into("<I", blk, at + co, credits)
    if track:
        b[K["RRST_RUN"] + K["RRRN_TALKX"]] |= K["RRTX_TRACK"]
    if not owed:                        # (sh_nset, STN's LEAVE: 23.19.13)
        b[K["RRST_RUN"] + K["RRRN_FLAGS"]] &= ~K["RRRNF_FRESH"] & 0xFF
        b[K["RRST_RUN"] + K["RRRN_DOCK"]] = 0
    h.set_state(b)
    SYO, RUN = K["RRST_SYS"], K["RRST_RUN"]
    rec0 = G.system_bytes(r.sy)
    if bytes(h.state()[SYO:SYO + len(rec0)]) != rec0:
        return 0, "the home system's record is not rrgal's"
    g = N.guest_geom(ADS[adapter])
    box = {"tick": 0, "sys": rec0}
    lanes = []
    FA = RUN + K["RRRN_FACTS"]
    STN = RUN + K["RRRN_STNS"]

    def facts_check(tick, st, node, rec):
        # (21.14) fa_stamp's facts of `node` against rrship.node_facts of its record
        tbl = bytes(st[FA:FA + SH.FACTS_BYTES])
        want = SH.node_facts(rec, bytes(st[STN:STN + SH.STNREC_BYTES]), node, node == r.g["home"])
        if SH.facts_get(tbl, node) != want:
            raise Part(tick, "the FACTS of node %d: guest %r rrship %r" % (node, SH.facts_get(tbl, node), want))
        stats["facts"] = stats.get("facts", 0) + 1
        stats.setdefault("factset", set()).add(want)

    def step(inp, poke=None):
        tick = box["tick"]
        if poke:
            poke()
        h.inp, h.reqs = None, []
        nv = N.NavView(r.st.nav)
        inlane = nv.mode == N.NM_LANE or (nv.mode == N.NM_AREA and nv.llen)
        h.n = 0
        sy0 = r.sy
        h.call(K["RRV_M_TICK"], inp)
        nti = h.n
        w = h.inp if h.inp is not None else inp
        gst = M.get_sim(h)
        out, ev = r.step(inp)
        if w != out:
            raise Part(tick, "NAV flies FLT by %04X, rrnav %04X" % (w, out))
        if (ev.mode is not None) != bool(h.reqs) or (h.reqs and h.reqs[0] != ev.mode):
            raise Part(tick, "mode rows asked %r, rrnav %r" % (h.reqs, ev.mode))
        S.tick(gst, w)
        dd = M.first_diff(M.want(gst), M.want(r.st))
        if dd is not None:
            nvg, nvr = N.NavView(gst.nav), N.NavView(r.st.nav)
            raise Part(tick, "the blocks differ at %d (NAV from %d): guest %s rrnav %s; mode %d/%d"
                       % (dd, S.STATE_SIZE, M.want(gst)[dd:dd + 6].hex(),
                          M.want(r.st)[dd:dd + 6].hex(), nvg.mode, nvr.mode))
        M.put_sim(h, gst)
        box["tick"] += 1
        if ev.event:
            stats[ev.event[0]] = stats.get(ev.event[0], 0) + 1
        if lode and ev.event and ev.event[0] == "lane":     # (12.7.11.2)
            stats.setdefault("lode", []).append(gst.pammo[1])
        if ev.refuse == N.RF_NOJFUEL:
            stats["nojfuel"] = stats.get("nojfuel", 0) + 1
        if ev.strand:
            stats["strand"] = stats.get("strand", 0) + 1
        st = h.state()
        if ev.event and ev.event[0] == "lane":
            lanes.append({"ticks": [], "made": None, "frames": [], "marks": 0})
        if inlane and lanes:
            L = lanes[-1]
            L["ticks"].append(nti)
            if L["made"] is None and st[RUN + K["RRRN_LANE"] + K["RRLN_GEN"]] == 2:
                L["made"] = len(L["ticks"])
        if ev.event and ev.event[0] == "lanearrive":
            want = G.system_bytes(r.sy)
            if bytes(st[SYO:SYO + len(want)]) != want:
                k = M.first_diff(bytes(st[SYO:SYO + len(want)]), want)
                raise Part(tick, "the arrival's RRST_SYS byte %d: guest %s rrgal %s"
                           % (k, bytes(st[SYO + k:SYO + k + 8]).hex(), want[k:k + 8].hex()))
            fr, to = r.lanes[-1][0], r.lanes[-1][1]
            facts_check(tick, st, to, want)             # (21.14) arrived in
            facts_check(tick, st, fr, box["sys"])       # ...and the node left keeps its own
            box["sys"] = want
            if track and st[RUN + K["RRRN_TALKX"]] & K["RRTX_TRACK"]:
                raise Part(tick, "the TRACKER still on the RUN block after an arrival")
            if track:
                stats["untracked"] = stats.get("untracked", 0) + 1
            jm = struct.unpack_from("<H", st, RUN + K["RRRN_JUMPS"])[0]
            vis = struct.unpack_from("<L", st, RUN + K["RRRN_VISITED"])[0]
            if (st[RUN + K["RRRN_NODE"]], st[RUN + K["RRRN_FROM"]]) != (to, fr) \
                    or jm != len(r.lanes) or not vis >> to & 1:
                raise Part(tick, "the RUN block: node %d from %d jumps %d visited %08X, "
                           "want %d %d %d" % (st[RUN + K["RRRN_NODE"]], st[RUN + K["RRRN_FROM"]],
                                              jm, vis, to, fr, len(r.lanes)))
        if sy0 is not r.sy:
            pass
        # the frame
        for rq in h.reqs:
            if rq in (K["RRMO_SYSTEM"], K["RRMO_JUMP"], K["RRMO_LANE"]):
                h.mode = rq
        if h.mode == K["RRMO_LANE"]:
            bad, nf, nm = lane_frame(h, r.st, g)
            lanes[-1]["frames"].append(nf)
            lanes[-1]["marks"] += nm
            stats["lane frames"] = stats.get("lane frames", 0) + 1
        else:
            M.SY = r.sy                         # (navmod's frame reads its SY)
            bad = M.frame(h, r.st, g, stats)
        if bad:
            raise Part(box["tick"], "FRAME (mode %d): %s" % (h.mode, "; ".join(bad)))

    def door(node):
        def p():
            sc = h.scene()
            sc[K["RRSL"] + K["RRSL_LANE"]] = node + 1
            h.mu.mem_write(SCENE << 4, bytes(sc))
        return p

    def fly(n):
        for t in range(n):
            step(0x0008 if t < 20 else 0x0040 if t < 30 else 0)

    def through(node, poke, midpoke=None):
        assert r.lane(node)
        step(0, poke)
        n = 0
        while N.NavView(r.st.nav).mode == N.NM_LANE:
            if n == 50 and midpoke:     # a choice in the lane: taken, ignored
                step(0, midpoke)
                sc = h.scene()
                if sc[K["RRSL"] + K["RRSL_LANE"]]:
                    raise Part(box["tick"], "a choice in the lane was not taken")
                stats["ignored"] = stats.get("ignored", 0) + 1
            else:
                step(0)
            n += 1
            if n > 400:
                raise Part(box["tick"], "no arrival")

    def refused(node):                  # (18.23.3) here, or no neighbour:
        if r.lane(node):                # rrgal refuses it, and the guest -
            raise Part(box["tick"], "rrgal took a lane to %d" % node)
        step(0, door(node))             # else the blocks part at this tick
        if h.scene()[K["RRSL"] + K["RRSL_LANE"]]:
            raise Part(box["tick"], "a refused choice (%d) was not taken" % node)
        stats["refused"] = stats.get("refused", 0) + 1

    try:
        seen = {r.node}
        for k in range(2):
            fly(gap)
            if k == 0:
                nb = r.g["nodes"][r.node]["nb"]
                refused(r.node)
                refused(next(j for j in range(len(r.g["nodes"]))
                             if j != r.node and j not in nb))
            nb = r.g["nodes"][r.node]["nb"]
            to = next((j for j in nb if j not in seen), nb[0])
            through(to, door(to), door(nb[-1]) if k == 1 else None)
            seen.add(to)
        fly(gap)                    # back through the gate arrived at
        nv = N.NavView(r.st.nav)
        if nv.mode != N.NM_AREA or nv.here == 0xFF:
            raise Part(box["tick"], "after the arrival: mode %d here %d" % (nv.mode, nv.here))
        to = G.gate_node(r.g, r.node, r.sy["pois"][nv.here]["name"])
        if to is None:
            raise Part(box["tick"], "here (%d) names no node" % nv.here)
        through(to, door(to))
        stats["back"] = stats.get("back", 0) + 1
        fly(40)
    except Part as e:
        return e.args, lanes, h
    return None, lanes, h


def spread(img, gseeds):
    """THE COROUTINE over every node of `gseeds`' galaxies: NAV in NM_LANE
    (jn 218, the shortest lane; stopped before its arrival), the node in
    lane byte, TICKs until RRLN_GEN is 2 ->
    ([what differs], [(slices, worst tick's instructions, total, gseed,
    node)]). RRST_SYS must then be the node's system, byte for byte."""
    h = Host(img, "cga")
    nvo = K["RRST_NAV"]
    nb = S.nvb()
    bad, out = [], []
    for gs in gseeds:
        h.call(K["RRV_SELFTEST"], gs, 1 << 8)          # NEW RUN: the block
        g = G.galaxy(gs)
        for i in range(len(g["nodes"])):
            st = h.state()
            st[nvo + nb["MODE"]] = N.NM_LANE
            struct.pack_into("<HH", st, nvo + nb["JT"], 0, G.LANE_T0)
            st[nvo + nb["LANE"]] = i
            st[K["RRST_RUN"] + K["RRRN_LANE"] + K["RRLN_GEN"]] = 0
            st[K["RRST_SCEN"] + K["RRSN_FLAGS"]] = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"]
            h.set_state(st)
            ticks = []
            while h.state()[K["RRST_RUN"] + K["RRRN_LANE"] + K["RRLN_GEN"]] != 2 and len(ticks) < G.LANE_T0:
                h.n = 0
                h.call(K["RRV_M_TICK"], 0)
                ticks.append(h.n)
            sy = bytes(h.state()[K["RRST_SYS"]:K["RRST_SYS"] + 512])
            w = G.system_bytes(G.generate(G.node_context(g, i)))
            if sy[:len(w)] != w:
                k = M.first_diff(sy[:len(w)], w)
                bad.append("galaxy %04X node %d: byte %d" % (gs, i, k))
            out.append((len(ticks), max(ticks), sum(ticks), gs, i))
    return bad, out


def ring(h):
    st = h.state()
    R = K["RRST_REC"]
    n = struct.unpack_from("<H", st, R + K["RRSR_N"])[0]
    return [(st[R + K["RRSR_DATA"] + 3 * i], struct.unpack_from("<H", st, R + K["RRSR_DATA"] + 3 * i + 1)[0])
            for i in range(n)]


# --- THE BLACK BOX ACROSS A LANE (REGULUS-SPEC 18.25.4) ------------------------
def flt_cut(flimg, SF):
    """FLT as assembled: the FRESH SEGMENT begins at the END of a tick (fl_tick's
    .ck, the sim's tick a multiple of 256, the ring FULL) - RRST_RSTART the
    block as it stands, the ring empty, NCK 0, T0 that tick, the flags MID -
    and NOT in fl_rec at a tick's start (FULL: nothing recorded, nothing cut).
    -> [what differs]"""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_DX)
    MOD, ST, STK, RET = 0x1000, 0x3000, 0x7000, 0xFFF0
    R = K["RRST_REC"]
    bad = []
    for tick, flags in ((0x200, 3), (0x201, 3), (0x200, 0), (0x300, 1)):
        for where in ("ck", "rec"):
            mu = Uc(UC_ARCH_X86, UC_MODE_16)
            mu.mem_map(0, 1 << 20)
            mu.mem_write(MOD << 4, flimg)
            mu.mem_write((MOD << 4) + RET, b"\x90")
            ctx = SF["rr_ctx"]
            mu.mem_write((MOD << 4) + ctx, struct.pack("<HH", ST, ST))
            blk = bytes((i * 7 + 3) & 255 for i in range(S.START_SIZE))
            blk = struct.pack("<H", tick) + blk[2:]
            mu.mem_write(ST << 4, blk)
            ring = struct.pack("<HHHHB", 5, 77, 1, 0x100, flags)
            mu.mem_write((ST << 4) + R + K["RRSR_N"], ring[0:2])
            mu.mem_write((ST << 4) + R + K["RRSR_TICKS"], ring[2:4])
            mu.mem_write((ST << 4) + R + K["RRSR_NCK"], ring[4:6])
            mu.mem_write((ST << 4) + R + K["RRSR_T0"], ring[6:8])
            mu.mem_write((ST << 4) + R + K["RRSR_FLAGS"], bytes([flags]))
            before = bytes(mu.mem_read(ST << 4, 0x2000))
            mu.reg_write(UC_X86_REG_SS, STK)
            if where == "ck":           # (jmp fl_ok: a FAR return)
                mu.reg_write(UC_X86_REG_SP, 0xFF00 - 4)
                mu.mem_write((STK << 4) + 0xFF00 - 4, struct.pack("<HH", RET, MOD))
                at, ds, es = SF["fl_tick.ck"], ST, MOD
            else:
                mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
                mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
                at, ds, es = SF["fl_rec"], ST, MOD
                mu.reg_write(UC_X86_REG_DX, 0x0040)
            mu.reg_write(UC_X86_REG_CS, MOD)
            mu.reg_write(UC_X86_REG_DS, ds)
            mu.reg_write(UC_X86_REG_ES, es)
            mu.emu_start((MOD << 4) + at, (MOD << 4) + RET, count=200000)
            after = bytes(mu.mem_read(ST << 4, 0x2000))
            rd = lambda f, n=2: after[R + K[f]:R + K[f] + n]        # noqa: E731
            cut = where == "ck" and flags & 1 and tick % 256 == 0
            if cut:
                ok = (after[K["RRST_RSTART"]:K["RRST_RSTART"] + S.START_SIZE]
                      == before[:S.START_SIZE]
                      and rd("RRSR_N") == rd("RRSR_TICKS") == rd("RRSR_NCK") == b"\0\0"
                      and rd("RRSR_T0") == struct.pack("<H", tick)
                      and rd("RRSR_FLAGS", 1)[0] == K["RRSRF_MID"])
            else:
                ok = (after[K["RRST_RSTART"]:K["RRST_RSTART"] + S.START_SIZE]
                      == before[K["RRST_RSTART"]:K["RRST_RSTART"] + S.START_SIZE]
                      and rd("RRSR_T0") == struct.pack("<H", 0x100))
            if not ok:
                bad.append("%s at tick %03X, flags %d: %s" % (
                    "fl_tick's end" if where == "ck" else "fl_rec", tick, flags,
                    "no fresh segment as the tick ended" if cut else "a fresh segment"))
    return bad


def blackbox():
    """rrgal.check_segments: a second lane entered at every offset of the 256-tick
    cut and F9 at every phase, each save replayed -> (bad, saves); and the rule
    before 18.25.4 at the two offsets that broke it (the entry's tick, the
    arrival's) -> its failures (the red arm: the sweep sees them)"""
    bad, n = G.check_segments('end')
    old, _ = G.check_segments('start', offsets=(0, 224))     # (NOMAR's lane: 224)
    return bad, n, old


def main():
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    t0 = time.time()
    stats = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    allanes = {}
    for ad in ADS:
        r, lanes, h = session(img, ad, stats)
        check(r is None, "%s: three lanes of galaxy %04X (a gate's choice each, the third "
              "back the way it came, a choice in a lane ignored) in unicorn equal rrnav/rrgal, blocks and packets" % (ad, GSEED),
              "REGULUS-SPEC 18.20: parted at tick %s: %s" % r if r else "")
        allanes[ad] = lanes
        if r is None:
            rg = ring(h)
            lz = [v for hold, v in rg if hold == 0 and v & 0x80]
            sr = [v for hold, v in rg if hold == 0 and v == K["FEVT_SYSREC"]]
            fl = h.state()[K["RRST_REC"] + K["RRSR_FLAGS"]]
            g_ = G.galaxy(GSEED)            # (RR_SIMVER 66, 27.3.1) the node byte's
            want = [(0x80 | ln) | (to | G.cost_ab(g_, fr, to) << 5) << 8    # bits 5-6 the cost
                    for fr, to, ln in [(g_["home"], 2, 19), (2, 6, 43)]]
            check(lz == want and len(sr) == 1
                  and fl & (K["RRSRF_FULL"] | K["RRSRF_LOST"]) == K["RRSRF_FULL"] | K["RRSRF_LOST"],
                  "%s: FLT's ring (no FLT here: one segment) holds the first lane's EVT_LANE "
                  "and EVT_SYSREC, the second's EVT_LANE (%s), then FULL | LOST - a second "
                  "lane in a segment" % (ad, ", ".join("%04X" % v for v in lz)),
                  "REGULUS-SPEC 18.20's ring entries and RRSRF_LOST (flags %02X)" % fl)
    # RED ARM (23.19.13): the set-up left OWED (RRRNF_FRESH, no SHL to clear
    # it) - nv_dkhide empties the view's packet, so the first frame parts,
    # and what NAV left is the empty view: no object, no backdrop, no dust,
    # no line, no mark, no field, no NAV extension. (The sessions above
    # compare flown frames only because the harness clears it as sh_nset.)
    r, _, hd = session(img, "cga", {"system frames": 0, "jump frames": 0, "markers": 0,
                                    "backdrops": 0}, owed=True)
    sc = hd.scene()
    empty = (sc[K["RRSC_NOBJ"]], sc[K["RRSC_BD"] + K["RRSB_KIND"]], sc[K["RRSC_NDUST"]],
             sc[K["RRSC_NLINE"]], sc[K["RRSC_NMARK"]], sc[K["RRSC_NFIELD"]],
             sc[K["RRSC_FLAGS"]] & K["RRSF_NAVX"])
    check(r is not None and r[0] <= 1 and r[1].startswith("FRAME") and not any(empty),
          "RED ARM: a run whose set-up is owed (RRRNF_FRESH) flies an EMPTY view - "
          "nv_dkhide - and parts a FRAME at once (%r)" % (empty,),
          "REGULUS-SPEC 23.19.13: %r" % (r,))
    check(stats.get("lane", 0) == 9 and stats.get("lanearrive", 0) == 9
          and stats.get("back", 0) == 3 and stats.get("ignored", 0) == 3
          and stats.get("refused", 0) == 6,
          "the sessions took nine lanes and nine arrivals, three back the way they came, "
          "three choices in a lane ignored, six to here or a non-neighbour refused (%r)"
          % {k: v for k, v in stats.items() if k in ("lane", "lanearrive", "back", "ignored",
                                                      "refused")})
    # FUEL (F1, 27.3, 27.7): a run with its first lane's jump fuel (its
    # lane_cost), every POI BEEN AT, the bank empty or full by turns - the
    # lane spent at its entry, the STRANDED test at the arrival (nv_sfacts:
    # the least lane out, the stations' stock and price, NAV's), the next
    # lane refused NO JUMP FUEL - over galaxies until both a stranding and a
    # stocked arrival are met
    fst, seen = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}, set()
    strand_gs = stock_gs = None
    jfs = {}
    for gs in range(1, 60):
        before = fst.get("strand", 0)
        g1 = G.galaxy(gs)
        jf1 = G.cost_ab(g1, g1["home"], g1["nodes"][g1["home"]]["nb"][0])
        r, _, _ = session(img, "cga", fst, gap=40, gseed=gs, jfuel=jf1, vfull=True,
                          credits=(gs & 1) * 5000)
        if r is not None:
            check(False, "fuel: galaxy %04X with one lane's jump fuel equals rrnav/rrgal"
                  % gs, "REGULUS-SPEC 18.20.1: parted at tick %s: %s" % r)
            break
        if fst.get("strand", 0) > before:
            seen.add("strand")
            strand_gs = gs if strand_gs is None else strand_gs
        else:
            seen.add("stocked")
            stock_gs = gs if stock_gs is None else stock_gs
        jfs[gs] = jf1
        if seen == {"strand", "stocked"} and gs >= 6:
            break
    check(seen == {"strand", "stocked"} and fst.get("nojfuel", 0) > 0,
          "fuel: galaxies 1..%d with the first lane's jump fuel equal rrnav/rrgal tick for tick - "
          "the lane spent, %d STRANDED arrivals and some not, %d lanes refused NO JUMP "
          "FUEL" % (gs, fst.get("strand", 0), fst.get("nojfuel", 0)),
          "a fuel session that never met both outcomes compared less than it says (%r)" % seen)
    pat = bytes([0xD2, 0xE8, 0x38, 0xE0, 0x73])  # nv_strand's (A): shr al, cl / cmp al, ah / jae .x
    at = [i for i in range(len(img) - 5) if img[i:i + 5] == pat]
    if check(len(at) == 1 and stock_gs is not None, "nv_strand's (A) test is in rrnav.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 4:at[0] + 6] = b"\x90\x90"     # fuel for sale never saves the run
        r, _, _ = session(bytes(red), "cga", dict(fst), gap=40, gseed=stock_gs, jfuel=jfs[stock_gs],
                          vfull=True, credits=(stock_gs & 1) * 5000)
        check(r is not None, "RED ARM: (A) off parts the galaxy %04X that fuel for sale saved "
              "from rrnav" % stock_gs, "if not, the stranded test compares nothing")
    # (RR_SIMVER 56, 20.16.1) A TRACKER clears on leaving the system: the
    # odds byte's bit 7 (the blocks compared byte for byte) and RRTX_TRACK
    tst = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    r, _, _ = session(img, "cga", tst, gap=40, track=True)
    check(r is None and tst.get("untracked", 0) == 3,
          "a tracker on the hull: the arrivals clear it, odds and RUN block alike, as rrnav",
          "REGULUS-SPEC 20.16.1: %r" % (r,))
    trk = bytes([0x80, 0x26]) + struct.pack("<H", K["RRST_NAV"] + S.nvb()["ODDS"]) + bytes([0x7F])
    at = img.find(trk)
    if check(at > 0 and img.count(trk) == 1, "nv_larrive's tracker clear is in rrnav.bin once",
             "no red arm"):
        red = bytearray(img)
        red[at + 4] = 0xFF                      # the bit kept
        r, _, _ = session(bytes(red), "cga", dict(tst), gap=40, track=True)
        check(r is not None, "RED ARM: an arrival keeping the tracker parts from rrnav",
              "if not, the tracker's clear is untested")
    # the generation's spread and the frame's cost
    for ad, lanes in allanes.items():
        for i, L in enumerate(lanes):
            tk = L["ticks"]
            if not tk:
                continue
            print("t_regulus_lanemod: %-8s lane %d: %d ticks, the record made at tick %s; "
                  "instructions a lane tick: worst %d, median %d; a lane frame: worst %d, "
                  "%d markers" % (ad, i + 1, len(tk), L["made"], max(tk), sorted(tk)[len(tk) // 2],
                                  max(L["frames"] or [0]), L["marks"]))
    ok = all(L["made"] is not None and L["made"] < len(L["ticks"]) * 3 // 4
             for lanes in allanes.values() for L in lanes)
    check(ok, "every destination's record was made within the first three quarters of "
          "its lane (no stall at the arrival)", "NV_GSLICE is too small")
    # THE COROUTINE over every node of eight galaxies (the hard ones too)
    gs = [0x2A17, 0xC0DE, 0, 0xFFFF, 57, 4884, 8553, 106]
    bad, sp = spread(img, gs)
    sp.sort()
    check(not bad, "the coroutine: every node of %d galaxies (%d systems) made in slices over "
          "lane ticks equals rrgal's record" % (len(gs), len(sp)), "; ".join(bad[:4]))
    worst = max(sp, key=lambda e: e[1])
    check(sp[-1][0] <= G.LANE_T0 * 3 // 4,
          "the slowest system is made in %d lane ticks (galaxy %04X node %d), inside three "
          "quarters of the shortest lane (%d)" % (sp[-1][0], sp[-1][3], sp[-1][4], G.LANE_T0),
          "NV_GSLICE / NV_GSLICE2 are too small")
    print("t_regulus_lanemod: the spread over %d systems: slices median %d, most %d; the worst "
          "tick %d instructions (galaxy %04X node %d); a whole system %d..%d instructions"
          % (len(sp), sp[len(sp) // 2][0], sp[-1][0], worst[1], worst[3], worst[4],
             min(e[2] for e in sp), max(e[2] for e in sp)))
    # (21.14) THE FACTS: every arrival's and every departure's stamp equals
    # rrship.node_facts (session's facts_check); red: REARM's odds made 0
    # - the three-lane sessions' and the fuel sessions' (GALVER 5, 27.3.1:
    # galaxy 2A17's own nodes now give two kinds of facts, not three)
    fs = stats.get("factset", set()) | fst.get("factset", set())
    nf = stats.get("facts", 0) + fst.get("facts", 0)
    check(nf >= 12 and len(fs) >= 3,
          "the FACTS of %d stamps (the node arrived in, and the node left keeping its own) equal rrship.node_facts: %s"
          % (nf, sorted(fs)), "REGULUS-SPEC 21.14")
    odds = bytes(SH.STN_NUM["odds_" + k] for k in ("repair", "rearm", "outfit", "market"))
    at = img.find(odds + SH.YARD_WORD)
    if check(at > 0, "fa_odds and fa_s_yards are in rrnav.bin", "no red arm"):
        red = bytearray(img)
        red[at + 1] = 0                         # REARM never offered
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FACTS" in r[1], "RED ARM: fa_stamp with REARM's odds 0 parts the FACTS",
              "if not, the facts compare nothing (%r)" % (r,))
        if r:
            print("t_regulus_lanemod: red arm (facts): tick %d: %s" % (r[0], r[1][:90]))
    # LODESTONE'S ROUND BACK A JUMP (RR_SIMVER 85, REGULUS-SPEC 12.7.11.2):
    # the three lanes with the ALT a LODESTONE, its rack empty - the guest's
    # rack 1, 2, 3 after each entry, the blocks equal rrnav's every tick;
    # RED ARM: rrnav without the rule (LODE_RULE) parts a TICK at the first lane
    ls = dict(stats)
    r, _, _ = session(img, "cga", ls, gap=40, lode=True)
    check(r is None and ls.get("lode") == [1, 2, 3],
          "LODESTONE (an empty rack) takes a round back at each of three lanes' entry, "
          "the guest's rack 1, 2, 3 (%r), the blocks rrnav.lode_jump's" % ls.get("lode"),
          "REGULUS-SPEC 12.7.11.2: %s" % (r,))
    N.LODE_RULE = False
    try:
        r, _, _ = session(img, "cga", dict(stats), gap=40, lode=True)
    finally:
        N.LODE_RULE = True
    check(r is not None and "FRAME" not in r[1] and "differ" in r[1],
          "RED ARM: rrnav without LODESTONE's rule parts the blocks at a lane's entry",
          "if not, the rule is checked by nothing")
    if r:
        print("t_regulus_lanemod: red arm (lodestone): tick %d: %s" % (r[0], r[1][:90]))
    # RED ARMS
    bend = b"".join(struct.pack("<HH", *G.lane_bend(T.ADAPTERS[a])) for a in ("herc", "cga", "planar16"))
    at = img.find(bend)
    if check(at > 0 and img.count(bend) == 1, "rg_lbend is in rrnav.bin once", "no red arm"):
        red = bytearray(img)
        red[at + 4] += 3                        # CGA's ax
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FRAME" in r[1], "RED ARM: a doctored bend parts a FRAME",
              "if not, the frames compare nothing")
        if r:
            print("t_regulus_lanemod: red arm (bend): tick %d: %s" % (r[0], r[1][:90]))
    pat = bytes([0xB9, G.LANE_T0, 0])           # mov cx, NV_LANE_T0
    at = [i for i in range(len(img) - 3) if img[i:i + 3] == pat]
    if check(len(at) == 1, "the lane's shortest transit (mov cx, %d) is in rrnav.bin once" % G.LANE_T0,
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 1] = G.LANE_T0 - 1
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FRAME" not in r[1], "RED ARM: a lane a tick short parts a TICK",
              "if not, the ticks compare nothing")
        if r:
            print("t_regulus_lanemod: red arm (transit): tick %d: %s" % (r[0], r[1][:90]))
    pat = bytes([0x3A, 0x44, 0x04])             # cmp al, [si + 4]: the neighbour
    at = [i for i in range(len(img) - 3) if img[i:i + 3] == pat]
    if check(len(at) == 1, "NAV's neighbour compare (cmp al, [si + 4]) is in rrnav.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0]:at[0] + 3] = bytes([0x3A, 0xC0, 0x90])    # cmp al, al; nop
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FRAME" not in r[1],
              "RED ARM: NAV taking any node (18.23.3) parts a TICK at the refused poke",
              "if not, the refusal is checked by nothing")
        if r:
            print("t_regulus_lanemod: red arm (refusal): tick %d: %s" % (r[0], r[1][:90]))
    pat = bytes([0x83, 0xF8, G.LANE_SQ - 1, 0x73, 0x03, 0xE9])  # cmp ax, 6; jb .nx (jnb +3; jmp)
    at = [i for i in range(len(img) - 6) if img[i:i + 6] == pat]
    if check(len(at) == 1, "nv_flane's ENTRANCE (cmp ax, LANE_SQ - 1; jb) is in rrnav.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 3] = 0xEB                   # always over the jmp: drawn
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FRAME" in r[1],
              "RED ARM: squares before the entrance (18.25.5) drawn part a FRAME",
              "if not, the entrance is checked by nothing")
        if r:
            print("t_regulus_lanemod: red arm (entrance): tick %d: %s" % (r[0], r[1][:90]))
    pat = bytes([0xD3, 0xEA, 0x39, 0xD0, 0x72])  # shr dx, cl; cmp ax, dx; jae .nx
    at = [i for i in range(len(img) - 5) if img[i:i + 5] == pat]
    if check(len(at) == 1, "nv_flane's MOUTH (cmp ax, dx; jae .nx) is in rrnav.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 4] = 0xEB                   # jb over the jmp -> always over it
        r, _, _ = session(bytes(red), "cga", dict(stats), gap=40)
        check(r is not None and "FRAME" in r[1],
              "RED ARM: squares born past the mouth (18.25.2) part a FRAME",
              "if not, the mouth is checked by nothing")
        if r:
            print("t_regulus_lanemod: red arm (mouth): tick %d: %s" % (r[0], r[1][:90]))
    # THE BLACK BOX ACROSS A LANE (18.25.4): the reference's sweep, FLT's cut
    bb, nsv, old = blackbox()
    check(not bb, "the black box across a lane (rrgal.check_segments): a second lane "
          "entered at every offset of the 256-tick cut, F9 in its generation, mid-lane, "
          "on the arrival tick, just after and 300 ticks on - all %d saves replay to the "
          "state the guest saved on" % nsv, "REGULUS-SPEC 18.25.4: %r" % bb[:4])
    check(len(old) > 0 and any("ARRIVAL with no EVT_SYSREC" in w for _, _, w in old),
          "RED ARM: the cut where it was (fl_rec, after NAV's tick) breaks %d saves at the "
          "lane's entry and arrival ticks - the sweep sees the AttributeError regulus-lane "
          "met" % len(old), "if not, the sweep compares nothing")
    import os88build
    import t_regulus_save as TS
    tf = os88build.tree(targets=("regulus.o88",))
    flimg = open(os.path.join(tf.dir, "rrflt.bin"), "rb").read()
    SF = TS.mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus",
                                              os.path.join(tf.dir, "rrgen")], flimg)
    fb = flt_cut(flimg, SF)
    check(not fb, "FLT as assembled begins a fresh segment at the END of the tick that "
          "left the sim's tick a multiple of 256 (fl_tick's fl_fresh) and fl_rec cuts "
          "nothing (16 cases)", "REGULUS-SPEC 18.25.4: %r" % fb[:4])
    at = SF["fl_tick.ckf"] - 3
    if check(flimg[at] == 0xE8, "fl_tick's `call fl_fresh` is where the map says", "no red arm"):
        red = bytearray(flimg)
        red[at:at + 3] = b"\x90\x90\x90"
        check(bool(flt_cut(bytes(red), SF)), "RED ARM: fl_tick's call fl_fresh a NOP "
              "fails it", "if not, the cut is checked by nothing")
    print("t_regulus_lanemod: the black box: %d saves across a lane replayed; the old cut "
          "broke %d" % (nsv, len(old)))
    print("t_regulus_lanemod: %.0f s" % (time.time() - t0))
    done("t_regulus_lanemod")


if __name__ == "__main__":
    main()
