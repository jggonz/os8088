#!/usr/bin/env python3
"""t_regulus_encmod - Regulus Run's ENCOUNTERS as ASSEMBLED in NAV (apps/
regulus/rrenc.inc in build/rrnav.bin) equal their reference, tools/rrenc.py,
on an 8086 emulated by unicorn (REGULUS-SPEC 23, waves E1-E3 and E5; the row
`regulus-enc-exact`).

Host only, no MartyPC: the built module's own code called by label off its
listing (t_regulus_intel's harness), on galaxies NEW RUN makes through NAV's
SELFTEST door (DH 1, then DH 2 a node's system):

  * THE POOL (E3, 23.14.3): ne_pool rolls the sets out of NAV's copy of
    REGULUS.ENC's directory, writes the head and the read list, and - the
    spine's RRSV_ENCRD played here off build/rrgen/regulus.enc - builds the
    pool table: THE RUN'S RAM is rrenc.ram_load's image byte for byte, at
    the least machine's budget and at one for the CORE set alone; a head of
    the same seed is not rolled again; THE POOL's run-time cap (23.19.11)
    with the guest's ES_PROOM doctored to 100 records, ram_load's at that
    cap (red arms: the model at 255, .take's sign test a no-op);
  * ne_entry - the WHERE YOU HAVE BEEN bit, the roll, the pick - equals
    rrenc.poi_entry at every POI of every node of SEEDS galaxies, with no
    bits, with a pattern of bits, and arrived THROUGH;
  * THE FIRE (ne_check, an arrival): at every place whose entry has a
    record - the place's bit set, the segment's recording LOST, the live
    state (NE) the record's (node, V0, V1, state TALK or SHIP), a ship's
    spawn record pending with the record's faction and profile (CIVIL,
    CIVIL + FIGHTS, the parley's HOLD); a second tick at the same place
    nothing; LEAVING AND COMING BACK (HERE away and back) nothing; a place
    with no record nothing at all;
  * (23.18.7, AMENDED) THE GUARANTEED MEETING: NEW RUN's RRRN_PGUAR is
    rrgal.pg_roll's; ne_lane's ne_pg (the pilot drawn, its place) equals
    rrenc.pg_lane - RRRN_PGUAR and RRRN_PGSEL - at every node of SEEDS
    galaxies, pending there, one lane off, none and used, with nobody / the
    encounter pilots / everybody met; where an encounter is placed,
    ne_entry at every POI is poi_entry's with it (ne_pgat); red arms:
    ne_pgat never answering, the model forcing the arrival gate;
  * THE STANDING (23.16.2): with six different standings poked into the
    run's RRRN_STAND, every fire's rewards are rrenc.fire_values' nudge;
    ne_rep's old neutral body and its faction off by one each go red, and
    so does ne_scale's zero test widened back to the one-sided nudge;
  * HOSTILITY (23.16.2.1): with a standing in every band poked into the run
    and the lanes crossed non-zero, every HOLD fire's spawn profile,
    NE_TRIG's HAILED and NE_HOST are rrenc.fire_spawn's (mild never,
    moderate by the dice, barred always - each band counted); red arms: the
    model doctored a band at a time, and the guest's dice made a no-op;
  * THE SHORT INTERCEPT: ne_arm at a departure arms only a SHORT record's
    destination - at a BEACON only when rrenc.short_kept says (23.4.3.1,
    2026-12-16: else the arrival fires it, the beacon held; red arms the
    model arming every one, BCN_SALT doctored); ne_stand does not fire outside the stand-off and fires
    inside it (the bit, the ship) - and (RR_SIMVER 83, 17.8.5) not before
    the jump's first decision tick, rrenc.stand_fires (red arms: the
    model's rule before 83, the guest's jump_min test a no-op); an abort's
    drop-out disarms;
  * THE CHUNK (23.14.4): every fire leaves NE_CHK = rrenc.chunk_at's
    descriptor of the record's chunk in THE RUN'S RAM;
  * THE BASE (E5, 23.15.2): the head's RRE_HBASE the place behind the sets,
    the base unpacked there (the spine's read, played here as rr_encrd does
    it), the pool table behind it - all inside the image compared above;
  * RED ARMS, watched go red: ROLL_SALT doctored in the image must part
    ne_entry from the model; the bit's test in ne_entry made a no-op must
    let a place been to fire again; ENC_SALT doctored must part THE RUN'S
    RAM from ram_load's; NAV's room for the base doctored away, and the read
    not unpacking the base, each part THE RUN'S RAM from ram_load's.

    python3 tests/unit/t_regulus_encmod.py [--seeds N]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import t_regulus_intel as I                                 # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402
from unicorn.x86_const import (UC_X86_REG_DX, UC_X86_REG_BX, UC_X86_REG_AX, UC_X86_REG_CX,  # noqa: E402
                               UC_X86_REG_DI, UC_X86_REG_ES, UC_X86_REG_EFLAGS)

K = I.K
RUN, SYS, NAV = K["RRST_RUN"], K["RRST_SYS"], K["RRST_NAV"]
VMAP = RUN + K["RRRN_VMAP"]
REC_FLAGS = K["RRST_REC"] + K["RRSR_FLAGS"]
SEEDS = 5
NE = NAV + 134                  # (rrnavq.inc: NVB_SIZE 133, even)
NE_STATE, NE_REC, NE_POI, NE_TRIG, NE_LAST, NE_NODE, NE_V0, NE_V1 = (NE + k for k in (0, 1, 2, 3, 4, 5, 6, 8))
NE_CHK = NE + 16
RAMSEG = 0x8000                 # THE RUN'S RAM (RRSV_RUNRAM's ES), the harness's
R_OPS_TAKEFUEL = 0x2B             # rrtalk.OPS["takefuel"]'s code (asserted in tlk_ops' run)
RAW = open(os88build.at("build/rrgen/regulus.enc"), "rb").read()
NES_NONE, NES_ARMED, NES_TALK, NES_SHIP = 0, 1, 2, 3


def gen(name):
    """an equate of the build's generated includes"""
    out = {}
    for f in ("rrnav.inc", "rrtopic.inc", "rrsimeq.inc"):
        for ln in open(os88build.at("build/rrgen/" + f)):
            m = re.match(r"(\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)\b", ln)
            if m:
                out[m.group(1)] = int(m.group(2), 16) if m.group(2).startswith("0x") else int(m.group(2))
    return out[name] if name else out


V = gen(None)


def least():
    """RRSV_RUNRAM's BX, the build's (rrlayout.inc's RR_RUNRAM_LEAST)"""
    for ln in open(os88build.at("build/rrgen/rrlayout.inc")):
        m = re.match(r"RR_RUNRAM_LEAST equ (\d+)", ln)
        if m:
            return int(m.group(1))
    raise SystemExit("t_regulus_encmod: no RR_RUNRAM_LEAST")


def spine(m, ram_bytes):
    """the spine's two services NAV asks for its pool, played at the stub's
    entry (before its int 80h): RRSV_RUNRAM - ES:DI THE RUN'S RAM's head, CX
    and BX `ram_bytes` - and RRSV_ENCRD, each list row's set copied out of the
    built pack, the head's state RRES_READ. Every other service: AX 0"""
    m.reads = 0
    m.nobase = getattr(m, "nobase", False)

    def hook(uc, addr, size, ud):
        ah = uc.reg_read(UC_X86_REG_AX) >> 8
        fl = uc.reg_read(UC_X86_REG_EFLAGS) & ~1
        if ah == K["RRSV_RUNRAM"]:
            uc.reg_write(UC_X86_REG_ES, RAMSEG)
            uc.reg_write(UC_X86_REG_DI, 16)
            uc.reg_write(UC_X86_REG_CX, ram_bytes)
            uc.reg_write(UC_X86_REG_BX, ram_bytes)
            uc.reg_write(UC_X86_REG_DX, I.MSEGSEG)     # (23.20: THE MISSION SEGMENT)
            uc.mem_write(RAMSEG << 4, b"RX")
        elif ah == K["RRSV_ENCRD"]:
            m.reads += 1
            es, di = uc.reg_read(UC_X86_REG_ES), uc.reg_read(UC_X86_REG_DI)
            n = uc.reg_read(UC_X86_REG_CX)
            base = es << 4
            for k in range(n):
                at, ln, off = struct.unpack("<HHI", bytes(uc.mem_read(base + di + 16 + 8 * k, 8)))
                if at & 1:              # (23.20: a mission row, THE MISSION SEGMENT's)
                    uc.mem_write((I.MSEGSEG << 4) + (at & ~1), RAW[off:off + ln])
                else:
                    uc.mem_write(base + at, RAW[off:off + ln])
            # THE BASE (23.15.2), as rr_encrd: the first row's set's one chunk
            # unpacked at the head's RRE_HBASE place (0: none)
            bat = struct.unpack("<H", bytes(uc.mem_read(base + di + K["RRE_HBASE"], 2)))[0]
            if bat and not m.nobase:
                s0 = struct.unpack("<H", bytes(uc.mem_read(base + di + 16, 2)))[0]
                pl, rl = struct.unpack("<HH", bytes(uc.mem_read(base + s0 + 8, 4)))
                try:                    # (a red arm's first row is not the base
                    uc.mem_write(base + bat, E.unlzb(bytes(uc.mem_read(base + s0 + 12, pl)), rl))
                except ValueError:      # set: the spine writes garbage, the
                    pass                # image parts all the same)
            uc.mem_write(base + di + K["RRE_HSTATE"], bytes([K["RRES_READ"]]))
        uc.reg_write(UC_X86_REG_EFLAGS, fl)
    m.mu.hook_add(UC_HOOK_CODE, hook, begin=I.SPINE << 4, end=I.SPINE << 4)


OPSEG = 0x9000                  # the talk cases' op bytes (a talk's, MODELS' in the game)


def simeq(name):
    for ln in open(os88build.at("build/rrgen/rrsim.inc")):
        mm = re.match(r"%s equ (\d+)" % name, ln)
        if mm:
            return int(mm.group(1))
    raise SystemExit("t_regulus_encmod: no %s" % name)


def tlk_call(t, lab, ops, ax=0, bx=0):
    """STN's `lab` with ES:SI at `ops` (a talk's op bytes), DS ours -> (DX, CF)"""
    from unicorn.x86_const import (UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_CS, UC_X86_REG_DS,
                                   UC_X86_REG_SI, UC_X86_REG_IP, UC_X86_REG_DX, UC_X86_REG_FLAGS)
    mu = t.mu
    mu.mem_write(OPSEG << 4, bytes(ops) + bytes(8))
    mu.reg_write(UC_X86_REG_SS, I.STK)
    mu.reg_write(UC_X86_REG_SP, I.RET - 2)
    mu.mem_write((I.STK << 4) + I.RET - 2, struct.pack("<H", I.RET))
    for r, v in ((UC_X86_REG_CS, I.MOD), (UC_X86_REG_DS, I.MOD), (UC_X86_REG_ES, OPSEG),
                 (UC_X86_REG_SI, 0), (UC_X86_REG_AX, ax), (UC_X86_REG_BX, bx),
                 (UC_X86_REG_FLAGS, 2)):
        mu.reg_write(r, v)
    mu.reg_write(UC_X86_REG_IP, t.L[lab])
    mu.emu_start((I.MOD << 4) + t.L[lab], (I.MOD << 4) + I.RET, count=5000000)
    return mu.reg_read(UC_X86_REG_DX), mu.reg_read(UC_X86_REG_FLAGS) & 1


def tlk_ops(t):
    """(23.16.1, 23.16.3) the talks' new reach, against rrtalk's reference: a
    resource's amount $0 / $1 resolved (st_tdx) - a give of a trade good the
    record's scaled value - and SUBSPACE fuel's IFFUEL, TAKEFUEL, GIVEFUEL ->
    [bad]"""
    import rrtalk as R
    bad = []
    tv = I.equ_at(os88build.at("build/rrstn.lst"), "st_tv0")
    nav, run = K["RRST_NAV"], K["RRST_RUN"]
    sf, sc = nav + simeq("FNV_SFUEL"), nav + simeq("FNV_SCAP")
    shf = run + K["RRRN_SHIP"] + K["RRSH_SFUEL"]
    rec = K["RRST_REC"] + K["RRSR_FLAGS"]
    t.mu.mem_write((I.MOD << 4) + tv, struct.pack("<HH", 1234, 77))
    for w, want in ((R.V_V0, 1234), (R.V_V1, 77), (5, 5), (0x8003, 0x8003)):
        dx, _ = tlk_call(t, "st_tdx", [R.OPS["give"][0], 3] + list(struct.pack("<H", w)))
        if dx != want:
            bad.append("st_tdx: amount %04X read %d, want %d" % (w, dx, want))
    for s0, cap in ((0, 40), (12, 40), (38, 40), (250, 255)):
        for n in (0, 1, 5, 30, 200):
            for op in ("givefuel", "takefuel", "iffuel"):
                t.poke(sf, [s0])
                t.poke(sc, [cap])
                t.poke(shf, [0x5A])
                t.poke(rec, [0])
                c = R.ctx_new(sfuel=s0, scap=cap)
                if op == "iffuel":
                    _, cf = tlk_call(t, "st_tcond", [], ax=R.OPS[op][0], bx=n)
                    if (not cf) != R.cond(c, op, [n]):
                        bad.append("IFFUEL %d with %d: guest %s" % (n, s0, not cf))
                    continue
                tlk_call(t, "st_tact", [R.OPS[op][0], n, 0, 0])
                R.act(c, op, [n])
                g = t.st(sf, 1)[0]
                if g != c["sfuel"] or t.st(shf, 1)[0] != g or not t.st(rec, 1)[0] & K["RRSRF_LOST"]:
                    bad.append("%s %d at %d of %d: tank %d record %d, want %d and LOST" % (
                        op.upper(), n, s0, cap, g, t.st(shf, 1)[0], c["sfuel"]))
    return bad


def ram(m, n):
    return bytes(m.mu.mem_read((RAMSEG << 4) + 16, n))


POOLS = {}
KNOWN = [0]                     # (23.18) the pilots known: STATE's RRST_NMET at NEW RUN
CAP = [E.POOL_MAX]              # (23.19.5) THE POOL's cap the model rolls with (a doctored
                                # guest's ES_PROOM another)
SFL = {s["id"]: s["flags"] for s in E.pack_read(RAW)["sets"]}  # a set's flags (its card)
MEETF = [0, 0]                  # (23.18) meeting fires seen: [flown by the pilot, quiet]


def pool_of(gs, g, ram_bytes=None):
    """the run's pool as rrenc.ram_load leaves it (the least machine's), the
    pilots KNOWN[0] known"""
    k = (gs, ram_bytes, KNOWN[0], CAP[0])
    if k not in POOLS:
        POOLS[k] = E.ram_load(gs, g, RAW, ram_bytes or least(), KNOWN[0], CAP[0])
    return POOLS[k]


def verb_of(m, sy, i):
    """(28.12.7, C1) a planet with a verb - a GAS GIANT or a SETTLED planet
    (rrship.place_verb_sys off the RUN block and RRST_SYS as NAV holds them)"""
    import rrship
    return rrship.place_verb_sys(m.st(RUN, 1024), bytes(sy), i)


def entry(m, bl, al):
    m.mu.reg_write(UC_X86_REG_BX, bl)
    ax, cf = m.near("ne_entry", ax=al, ds_state=True)
    return None if cf else ax & 0xFF


def run_up(m, gs, nd):
    """NEW RUN on gs (the pilots KNOWN[0] known: rg_newrun's RRST_NMET),
    then node nd's system in RRST_SYS and the run there"""
    m.poke(K["RRST_NMET"], [KNOWN[0]])
    m.verb(K["RRV_SELFTEST"], gs, 1 << 8)
    m.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
    m.poke(RUN + K["RRRN_NODE"], [nd])
    m.poke(VMAP, bytes(64))
    m.poke(RUN + K["RRRN_FLAGS"], [m.st(RUN + K["RRRN_FLAGS"], 1)[0] | 1])
    sy = m.st(SYS, 512)
    import rrship                   # (fa_stamp's market key, as an arrival
    m.poke(RUN + K["RRRN_MKEY"] + 2 * nd, struct.pack("<H", rrship.market_key(bytes(sy))))  # leaves it:
    return sy, [sy[16 + 16 * i:32 + 16 * i] for i in range(sy[3])]   # 28.12.2's yards)


def entries(m, seeds):
    bad, n, hits = [], 0, 0
    for gs in seeds:
        g = G.galaxy(gs)
        pool = pool_of(gs, g)["pool"]
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for vis in (0, 0x9249 ^ (gs & 0xFFFF)):
                m.poke(VMAP + 2 * nd, struct.pack("<H", vis))
                for i, p in enumerate(pois):
                    for thru in (0, 1):
                        got = entry(m, i, thru)
                        want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, vis, bool(thru),
                                           pois=pois, verb=verb_of(m, sy, i))
                        n += 1
                        hits += want is not None
                        if got != want:
                            bad.append("seed %04X node %d POI %d (kind %d) bits %04X through %d: "
                                       "guest %r rrenc %r" % (gs, nd, i, p[5], vis, thru, got, want))
                            return bad, n, hits
    return bad, n, hits


def pguars(m, seeds, model=None):
    """(23.18.7, AMENDED) THE GUARANTEED MEETING on the guest: NEW RUN's
    RRRN_PGUAR is rrgal.pg_roll's; then at every node, a lane's ARRIVAL
    (ne_lane, HERE the node's first gate) with RRRN_PGUAR pending at the
    node's own distance, one lane off, none (0) and used, and RRRN_PMEET
    nobody, the encounter pilots, everybody: RRRN_PGUAR and RRRN_PGSEL after
    are rrenc.pg_lane's - nothing fired for it at the gate - and where an
    encounter was placed, ne_entry at every POI of the node is
    rrenc.poi_entry with the guarantee (ne_pgat: the meeting's ARRIVE at its
    POI alone) -> (bad, asks, encounters placed, missions placed)"""
    model = model or E.pg_lane
    bad, n, enc, msn = [], 0, 0, 0
    pg_at, sel_at = RUN + K["RRRN_PGUAR"], RUN + K["RRRN_PGSEL"]
    for gs in seeds:
        g = G.galaxy(gs)
        to = G.hops(g, g["regulus"])
        pool = pool_of(gs, g)["pool"]
        run_up(m, gs, g["home"])
        if m.st(pg_at, 1)[0] != G.pg_roll(gs, g):
            bad.append("seed %04X: NEW RUN's RRRN_PGUAR %d, rrgal.pg_roll %d" % (
                gs, m.st(pg_at, 1)[0], G.pg_roll(gs, g)))
            return bad, n, enc, msn
        for nd in range(len(g["nodes"])):
            if nd == g["regulus"]:
                continue
            sy, pois = run_up(m, gs, nd)
            gates = [i for i, p in enumerate(pois) if p[5] == N.K_GATE]
            if not gates:
                continue
            for pg in (to[nd], to[nd] + 1, 0, G.PG_USED | nd):
                for pmeet in (0, 0x0E, 0x3E):
                    m.poke(pg_at, [pg, 0])
                    m.poke(RUN + K["RRRN_PMEET"], [pmeet])
                    m.poke(VMAP + 2 * nd, b"\0\0")
                    m.poke(NE, bytes(22))
                    m.poke(NAV + V["NVB_HERE"], [gates[0]])
                    m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                    m.near("ne_lane", ds_state=True)
                    want = model(pg, 0, gs, nd, to[nd], pool, pmeet, bytes(sy), gates[0])
                    got = tuple(m.st(pg_at, 2))
                    n += 1
                    where = "seed %04X node %d (%d from REGULUS) PGUAR %02X PMEET %02X" % (
                        gs, nd, to[nd], pg, pmeet)
                    if got != want:
                        bad.append("%s: RRRN_PGUAR, PGSEL %02X %02X after, rrenc.pg_lane %02X %02X"
                                   % (where, got[0], got[1], want[0], want[1]))
                        return bad, n, enc, msn
                    if want[0] == pg or not want[1]:
                        continue
                    if want[0] & G.PG_BOARD:
                        msn += 1
                        continue
                    enc += 1
                    m.poke(VMAP + 2 * nd, b"\0\0")
                    for i, p in enumerate(pois):
                        if i == gates[0]:
                            continue
                        w = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0, pois=pois,
                                        verb=verb_of(m, sy, i), pg=(want[0], want[1], pmeet))
                        gi = entry(m, i, 0)
                        if gi != w:
                            bad.append("%s POI %d: ne_entry %r, rrenc.poi_entry with the guarantee %r"
                                       % (where, i, gi, w))
                            return bad, n, enc, msn
    return bad, n, enc, msn


NUDGED = [0]                    # rewards fires() saw a standing move
BANDS = {}                      # (23.16.2.1) HOLD fires by band: [held, hostile]
NE_HOST = NE + 37


def fires(m, seeds, standing=None, stand=bytes(6), jumps=0):
    """every place with an entry, arrived at: the fire; again, nothing. The
    values NE carries are rrenc.fire_values' (23.16): scaled by the node's
    tier, a reward nudged by the run's STANDING - `stand`, poked into
    RRRN_STAND (24.10) for ne_rep to read; `standing` the MODEL's (default:
    `stand`'s own, signed). A HOLD's spawn is rrenc.fire_spawn's (23.16.2.1:
    turned HOSTILE by a negative standing - a FIGHT's profile, NET_HAILED,
    NE_HOST 1), the dice keyed by RRRN_JUMPS = `jumps`"""
    if standing is None:
        standing = lambda f: struct.unpack("<b", stand[f - 1:f])[0]    # noqa: E731
    bad, n, ships, talks, nothing = [], 0, 0, 0, 0
    NUDGED[0] = 0
    BANDS.clear()
    for gs in seeds:
        g = G.galaxy(gs)
        rl = pool_of(gs, g)
        pool = rl["pool"]
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            m.poke(RUN + K["RRRN_STAND"], bytes(stand))
            m.poke(RUN + K["RRRN_JUMPS"], struct.pack("<H", jumps))
            for i, p in enumerate(pois):
                want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0, pois=pois,
                                   verb=verb_of(m, sy, i))
                m.poke(VMAP + 2 * nd, b"\0\0")
                m.poke(NE, bytes(22))
                m.poke(NE_LAST, [0xFF])
                m.poke(NAV + V["NVB_HERE"], [i])
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                m.poke(REC_FLAGS, [0])
                m.near("ne_check", ds_state=True)
                vis = struct.unpack("<H", m.st(VMAP + 2 * nd, 2))[0]
                ne = m.st(NE, 16)
                sp = m.st(NAV + V["NVB_SPAWN"], 11)
                where = "seed %04X node %d POI %d" % (gs, nd, i)
                if want is None:
                    nothing += 1
                    if ne[0] or vis or sp[0]:
                        bad.append("%s: no record, but NE %s bits %04X spawn %d" % (where, ne[:4].hex(), vis, sp[0]))
                        return bad, n, ships, talks, nothing
                    continue
                r = pool[want]
                n += 1
                st = NES_SHIP if r["spawn"] else NES_TALK
                kind, host = E.fire_spawn(r, sy[14], standing, gs, nd, i, jumps)
                exp = [st, want, i, r["trig"] | r["flags"] | (0x80 if host else 0), i, r["node"]]
                vw = E.fire_values(r, sy[13], sy[14], standing)
                NUDGED[0] += vw != E.fire_values(r, sy[13], sy[14])
                if r["spawn"] == E.SP_HOLD:
                    f = r["sfac"] or sy[14]
                    b = BANDS.setdefault(E.host_band(standing(f) if 1 <= f <= 6 else 0), [0, 0])
                    b[host] += 1
                if list(ne[:6]) != exp or struct.unpack("<HH", ne[6:10]) != vw:
                    bad.append("%s: NE %s, want %r v %d %d" % (where, ne[:10].hex(), exp, vw[0], vw[1]))
                    return bad, n, ships, talks, nothing
                if m.st(NE_HOST, 1)[0] != host:
                    bad.append("%s: NE_HOST %d, want %d" % (where, m.st(NE_HOST, 1)[0], host))
                    return bad, n, ships, talks, nothing
                so = r["soff"] & ~1             # (23.20: a mission set's chunk is THE
                rs = rl["mimage"][so:] if r["soff"] & 1 else rl["image"][so - 16:]  # MISSION
                c = E.chunk_at(rs, r["chunk"])  # SEGMENT's - packed's bit 15)
                chk = struct.unpack("<3H", m.st(NE_CHK, 6))
                wc = (so + c[0], c[1] | (E.ECHKM if r["soff"] & 1 else 0), c[2])
                if chk != wc:
                    bad.append("%s: NE_CHK %r, want %r" % (where, chk, wc))
                    return bad, n, ships, talks, nothing
                if not (vis >> i) & 1 or not m.st(REC_FLAGS, 1)[0] & K["RRSRF_LOST"]:
                    bad.append("%s: the fire left the bit (%04X) or the recording" % (where, vis))
                    return bad, n, ships, talks, nothing
                if r.get("pilot"):          # (23.18) THE MEETING: its pilot flies it;
                    card = E.meet_card(SFL[r["set"]])   # met already, the fire is
                    if sp[V["FSPAWN_PILOT"]] != E.card_pilot(card):     # nothing
                        bad.append("%s: the meeting's pilot %d, want %d" % (
                            where, sp[V["FSPAWN_PILOT"]], E.card_pilot(card)))
                        return bad, n, ships, talks, nothing
                    MEETF[0] += 1
                    m.poke(RUN + K["RRRN_PMEET"], [1 << card])
                    m.poke(VMAP + 2 * nd, b"\0\0")
                    m.poke(NE, bytes(22))
                    m.poke(NE_LAST, [0xFF])
                    m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                    m.near("ne_check", ds_state=True)
                    q = (m.st(NE_STATE, 1)[0], m.st(NAV + V["NVB_SPAWN"], 1)[0],
                         struct.unpack("<H", m.st(VMAP + 2 * nd, 2))[0] >> i & 1)
                    m.poke(RUN + K["RRRN_PMEET"], [0])
                    if q != (0, 0, 1) or not E.fire_quiet(r["spawn"] | E.ERS_PILOT,
                                                          SFL[r["set"]], 1 << card):
                        bad.append("%s: a met pilot's meeting fired (state, spawn, bit) %r" % (where, q))
                        return bad, n, ships, talks, nothing
                    MEETF[1] += 1
                if r["spawn"]:
                    ships += 1
                    prof = {E.SP_CIVIL: V["FSPAWN_CIVIL"] | 2,
                            E.SP_CIVFIGHT: V["FSPAWN_CIVIL"] | V["FSPAWN_FIGHTS"],
                            E.SP_HOLD: V["FSPAWN_PARLEY"], E.SP_FIGHT: 0}[kind]
                    fac = sp[3] & ((1 << V["FSPAWN_TSH"]) - 1)
                    if sp[0] != 1 or sp[2] != prof or fac != (r["sfac"] or sy[14] & 15):
                        bad.append("%s: the spawn record %s (profile %02X faction %d), want profile "
                                   "%02X faction %d" % (where, sp.hex(), sp[2], fac, prof, r["sfac"]))
                        return bad, n, ships, talks, nothing
                else:
                    talks += 1
                    if sp[0]:
                        bad.append("%s: a ship spawned for a record with none" % where)
                        return bad, n, ships, talks, nothing
                # the same tick again, then away and BACK: nothing
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                m.poke(NE_STATE, [0])
                for here in (i, 0xFF, i):
                    m.poke(NAV + V["NVB_HERE"], [here])
                    m.near("ne_check", ds_state=True)
                if m.st(NE_STATE, 1)[0] or m.st(NAV + V["NVB_SPAWN"], 1)[0]:
                    bad.append("%s: coming back fired again" % where)
                    return bad, n, ships, talks, nothing
    return bad, n, ships, talks, nothing


NE_HDIR, NE_HOLD = NE + 30, NE + 36


def helds(m, seeds, red=False):
    """THE HELD PLACE (23.4.3, built): every place whose entry has a SHIP
    record, arrived at with its local object placed (the POI's kind, its
    model as nv_lmdl draws it, L and a range): the fire is rrenc.held's -
    a PROP's place HELD (NE_HOLD its POI + 1, NE_HDIR the nose, FS_WX's
    third column, the local object gone: kind, model, L, bump, range 0);
    R3D's own (the station model poked in its place) nothing held, the
    object as it was. Then THE SHIP GONE (no enemy, no spawn pending): the
    local object placed as an arrival with no line places it - the POI's
    kind and model, L (0, 0, ARRIVE_HU) dead ahead, range LRANGE0 - and
    NE_HOLD 0. -> (bad, held, kept)"""
    import rrnav as N
    fs = {k: simeq(k) for k in ("FS_flags", "FS_WX", "FS_lkind", "FS_lmodel", "FS_L",
                                "FS_lbump", "FS_lrange")}
    nose = struct.pack("<9h", 100, 200, 3000, 400, 500, -6000, 700, 800, 9000)
    want_dir = struct.unpack("<3h", nose[4:6] + nose[10:12] + nose[16:18])
    bad, nh, nk = [], 0, 0
    for gs in seeds:
        g = G.galaxy(gs)
        pool = pool_of(gs, g)["pool"]
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for i, p in enumerate(pois):
                want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0, pois=pois,
                                   verb=verb_of(m, sy, i))
                if want is None or not pool[want]["spawn"] or N.KIND_CLASS[p[5]] != N.CL_LOCAL:
                    continue
                where = "seed %04X node %d POI %d (kind %d)" % (gs, nd, i, p[5])
                for mdl in (N.local_model(p[8]), 3):
                    m.poke(VMAP + 2 * nd, b"\0\0")
                    m.poke(NE, bytes(38))
                    m.poke(NE_LAST, [0xFF])
                    m.poke(NAV + V["NVB_HERE"], [i])
                    m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                    m.poke(fs["FS_WX"], nose)
                    obj = bytes([p[5], mdl]) + bytes(range(1, 10)) + b"\x33\x00\x34\x12"
                    m.poke(fs["FS_lkind"], obj)
                    m.near("ne_check", ds_state=True)
                    h = E.held_fire(pool[want]["spawn"], i, i, p[5], mdl)
                    hold = m.st(NE_HOLD, 1)[0]
                    hdir = struct.unpack("<3h", m.st(NE_HDIR, 6))
                    lo = m.st(fs["FS_lkind"], 15)
                    if h:
                        nh += 1
                        if hold != i + 1 or hdir != want_dir or any(lo):
                            bad.append("%s model %d: HELD as NE_HOLD %d dir %r object %s"
                                       % (where, mdl, hold, hdir, lo.hex()))
                            return bad, nh, nk
                    else:
                        nk += 1
                        if hold or lo != obj:
                            bad.append("%s model %d: not held, yet NE_HOLD %d object %s"
                                       % (where, mdl, hold, lo.hex()))
                            return bad, nh, nk
                        continue
                    # THE SHIP GONE: the place given back
                    m.poke(fs["FS_flags"], [m.st(fs["FS_flags"], 1)[0] & ~2 & 0xFF])
                    m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                    m.poke(NE_STATE, [NES_SHIP])
                    if red:
                        m.poke(NE_HOLD, [0])
                    m.near("ne_check", ds_state=True)
                    lo = m.st(fs["FS_lkind"], 15)
                    exp = bytes([p[5], N.local_model(p[8])]) + bytes(7) + \
                        struct.pack("<H", V["NV_ARRIVE_HU"])
                    if m.st(NE_HOLD, 1)[0] or lo[:11] != exp or \
                            struct.unpack("<H", lo[13:15])[0] != V["NV_LRANGE0"]:
                        bad.append("%s: released as NE_HOLD %d object %s, want %s.. range %d"
                                   % (where, m.st(NE_HOLD, 1)[0], lo.hex(), exp.hex(),
                                      V["NV_LRANGE0"]))
                        return bad, nh, nk
    return bad, nh, nk


def shorts(m, seeds, kept=None):
    """a SHORT destination: armed at the departure - at a BEACON only when
    rrenc.short_kept says (23.4.3.1; else the arrival fires it) - fired
    inside its stand-off. `kept` the model's rule (a red arm's). -> (bad,
    armed, a beacon's SHORT not armed)"""
    kept = kept or E.short_kept
    bad, n, nb = [], 0, 0
    for gs in seeds:
        g = G.galaxy(gs)
        pool = pool_of(gs, g)["pool"]
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for i, p in enumerate(pois):
                want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0, pois=pois,
                                   verb=verb_of(m, sy, i))
                m.poke(VMAP + 2 * nd, b"\0\0")
                m.poke(NE, bytes(22))
                m.poke(NAV + V["NVB_DEST"], [i])
                m.near("ne_arm", ds_state=True)
                armed = m.st(NE_STATE, 1)[0] == NES_ARMED
                short = want is not None and pool[want]["trig"] == E.TRIG_SHORT
                if short and not kept(gs, nd, i, p):
                    short = False               # (23.4.3.1: met as an arrival, held)
                    nb += 1
                if armed != short:
                    bad.append("seed %04X node %d POI %d (kind %d): armed %d, a SHORT armed there %d"
                               % (gs, nd, i, p[5], armed, short))
                    return bad, n, nb
                if not short:
                    continue
                stand = pool[want]["stand"] * E.STAND_UNIT
                ps = (4000, -3000, 0)
                m.poke(NAV + V["NVB_PS"], struct.pack("<3h", *ps))
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                # (RR_SIMVER 83, 17.8.5) the jump's ticks: jn a hop's to a
                # crossing's by the POI, jt from jump_min - 1 inside the
                # stand-off (the model says whether it fires: stand_fires)
                jn = N.JT_MIN + (i * 37 + nd * 11) % (N.JT_MAX - N.JT_MIN + 1)
                tm = N.jump_min(jn)
                m.poke(NAV + V["NVB_JN"], struct.pack("<H", jn))
                m.poke(NAV + V["NVB_JT"], struct.pack("<H", tm + 20))
                m.poke(NAV + V["NVB_P"], struct.pack("<3h", ps[0] - stand - 40, ps[1], 0))
                _, cf = m.near("ne_stand", ds_state=True)
                if cf or m.st(NE_STATE, 1)[0] != NES_ARMED:
                    bad.append("seed %04X node %d POI %d: fired outside the stand-off" % (gs, nd, i))
                    return bad, n, nb
                m.poke(NAV + V["NVB_P"], struct.pack("<3h", ps[0] - stand + 8, ps[1], 0))
                for jt in (1, tm - 1):          # inside, before jump_min
                    m.poke(NAV + V["NVB_JT"], struct.pack("<H", jt))
                    _, cf = m.near("ne_stand", ds_state=True)
                    want_f = E.stand_fires(jt, jn, (stand - 8) ** 2, pool[want]["stand"])
                    if bool(cf) != want_f or (not cf and m.st(NE_STATE, 1)[0] != NES_ARMED):
                        bad.append("seed %04X node %d POI %d: inside the stand-off at tick %d of "
                                   "%d (jump_min %d): fired %d, the model %d"
                                   % (gs, nd, i, jt, jn, tm, bool(cf), want_f))
                        return bad, n, nb
                    if cf:
                        break
                if not cf:
                    m.poke(NAV + V["NVB_JT"], struct.pack("<H", tm))
                    _, cf = m.near("ne_stand", ds_state=True)
                vis = struct.unpack("<H", m.st(VMAP + 2 * nd, 2))[0]
                # (E6, 23.17) a SHORT with no ship (EVMINES, EVSPILL: the talk at
                # once, out in the open): the TALK state, no spawn
                ship = pool[want]["spawn"] & 7
                if not cf or m.st(NE_STATE, 1)[0] != (NES_SHIP if ship else NES_TALK) or \
                        (vis >> i) & 1 != E.fire_sets_bit(False) or \
                        m.st(NAV + V["NVB_SPAWN"], 1)[0] != (1 if ship else 0):
                    bad.append("seed %04X node %d POI %d: inside the stand-off: CF %d NE %d bits %04X"
                               % (gs, nd, i, cf, m.st(NE_STATE, 1)[0], vis))
                    return bad, n, nb
                n += 1
    return bad, n, nb


def images(m, seeds, ram_bytes, knowns=(0,)):
    """THE RUN'S RAM after an arrival's ne_entry, against ram_load -> bad.
    (23.18) Each of `knowns` the pilots known at NEW RUN in turn, the run's
    RAM NOT cleared between them: a head of the same seed and other pilots
    known is rolled again (EH_KNOWN)"""
    bad = []
    for gs in seeds:
        g = G.galaxy(gs)
        m.mu.mem_write(RAMSEG << 4, bytes(16 + ram_bytes))
        for kn in knowns:               # (the head kept, the rest cleared: a set's
            KNOWN[0] = kn               # odd byte's pad is the RAM's, not the roll's)
            m.mu.mem_write((RAMSEG << 4) + 32, bytes(ram_bytes))
            try:
                bad += image1(m, gs, g, ram_bytes)
            finally:
                KNOWN[0] = 0
    return bad


def image1(m, gs, g, ram_bytes):
    bad = []
    if True:
        sy, pois = run_up(m, gs, 1)
        reads = m.reads
        entry(m, 0, 0)
        want = pool_of(gs, g, ram_bytes)["image"]
        got = ram(m, len(want))
        if got != want:
            k = next(j for j in range(len(want)) if got[j] != want[j])
            bad.append("seed %04X: THE RUN'S RAM parts from ram_load at byte %d (%s / %s)"
                       % (gs, 16 + k, got[k:k + 8].hex(), want[k:k + 8].hex()))
        entry(m, 1, 0)
        if m.reads != reads + 1:
            bad.append("seed %04X: %d reads for one seed's head" % (gs, m.reads - reads))
    return bad


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    seeds = I.seedlist(nseeds)
    lst = least()
    m = I.Mod("rrnav")
    spine(m, lst)
    m.verb(K["RRV_INIT"])
    bad = images(m, seeds, lst)
    check(not bad, "THE POOL: ne_pool's roll, read list and pool table are rrenc.ram_load's image "
          "byte for byte over %d galaxies at the least machine's %d bytes; one read a seed"
          % (len(seeds), lst), "REGULUS-SPEC 23.14.3: " + "; ".join(bad))
    # RED ARM (23.20): ne_aseg's bit test made 0 (`test al, 1` -> `test al,
    # 0`: THE MISSION SEGMENT never chosen) - the pool table, built off the
    # mission sets' heads, parts from ram_load's
    red_a = I.Mod("rrnav", patch=(("ne_aseg", 1, b"\x00"),))
    spine(red_a, lst)
    red_a.verb(K["RRV_INIT"])
    check(images(red_a, seeds[:2], lst), "RED ARM: NAV's ne_aseg never choosing THE MISSION "
          "SEGMENT parts THE RUN'S RAM from ram_load", "if not, the segment bit is checked "
          "by nothing")
    # (23.18) THE MEETINGS' ROLL: the pilots known at NEW RUN (RRST_NMET ->
    # RRRN_PKNOWN) leave their meeting sets out, MEET_MAX the cap - the
    # guest's image ram_load's with each known set, one after another on
    # the same seed (EH_KNOWN: no stale head)
    KN = (1, 1 | 1 << 2 | 1 << 3, 0x3F, 1 | 1 << 1 | 1 << 5, 0)
    nm = [sum(1 for i in pool_of(gs, G.galaxy(gs), lst)["order"] if E.meet_card(SFL[
        E.pack_read(RAW)["sets"][i]["id"]])) for gs in seeds]
    bad = images(m, seeds, lst, KN)
    check(not bad and max(nm) == E.MEET_MAX, "THE MEETINGS: the roll with the pilots known %s, in "
          "turn on each seed, is ram_load's image byte for byte (the cap %d binding: %r meetings "
          "with nobody known)" % (["%02X" % k for k in KN], E.MEET_MAX, nm),
          "REGULUS-SPEC 23.18: " + "; ".join(bad))
    dd = E.pack_dir(RAW)[1]
    small = E.RAM_HEAD + E.enc_stage(dd) + dd[0]["charge"] + dd[1]["charge"]
    ms = I.Mod("rrnav")
    spine(ms, small)
    ms.verb(K["RRV_INIT"])
    bad = images(ms, seeds[:2], small)
    check(not bad and pool_of(seeds[0], G.galaxy(seeds[0]), small)["order"] == [0, 1],
          "...and at a budget for THE BASE and the CORE set alone (%d bytes): those alone, as "
          "ram_load" % small,
          "REGULUS-SPEC 23.14.3: " + "; ".join(bad))
    bad, n, hits = entries(m, seeds)
    check(not bad and hits > 20, "ne_entry equals rrenc.poi_entry at %d asks (%d with a record) "
          "over %d galaxies' every POI - bits clear and set, through and not" % (n, hits, len(seeds)),
          "REGULUS-SPEC 23.5: " + "; ".join(bad))
    bad, n, ships, talks, none_ = fires(m, seeds)
    check(not bad and MEETF[0] and MEETF[0] == MEETF[1], "THE MEETINGS' FIRE (23.18): %d meeting "
          "records fired flown by their own pilot (ERS_PILOT: ENC_PILOTK + the card), and fired "
          "again with the pilot met (RRRN_PMEET) as nothing - the place resolved, no ship, no talk"
          % MEETF[0], "REGULUS-SPEC 23.18: " + "; ".join(bad))
    check(not bad and ships and talks, "THE FIRE: %d places fire (%d ships, %d talks at once) - the "
          "bit, LOST, NE, the chunk (NE_CHK) and the spawn record the record's; again, and away and "
          "back, nothing; %d places with no record untouched" % (n, ships, talks, none_),
          "REGULUS-SPEC 23.5.5, 23.14.4: " + "; ".join(bad))
    # (23.18.7, AMENDED) THE GUARANTEED MEETING: NEW RUN's D, ne_lane's ne_pg
    # and ne_entry's ne_pgat are rrgal.pg_roll's, rrenc.pg_lane's and
    # poi_entry's. RED ARMS: ne_pgat made `stc; ret` (the placed encounter
    # never waits), and a model forcing the encounter on the arrival gate
    bad, n, pe, pm = pguars(m, seeds)
    check(not bad and pe and pm, "THE GUARANTEED MEETING (23.18.7 AMENDED): NEW RUN's RRRN_PGUAR is "
          "rrgal.pg_roll's, ne_lane's ne_pg is rrenc.pg_lane's at %d arrivals (%d encounters placed - "
          "ne_entry at every POI then poi_entry's with it - %d missions on a board) over %d galaxies"
          % (n, pe, pm, len(seeds)), "REGULUS-SPEC 23.18.7: " + "; ".join(bad))
    nowait = I.Mod("rrnav", patch=(("ne_pgat", 0, b"\xF9\xC3"),))
    spine(nowait, lst)
    nowait.verb(K["RRV_INIT"])
    check(pguars(nowait, seeds[:2])[0], "RED ARM: ne_pgat never answering parts ne_entry from "
          "poi_entry with the guarantee", "if not, the placed encounter is checked by nothing")

    def at_gate(pg, sel, gs_, node, dist, pool, pmeet, rec, here):
        p2, s2 = E.pg_lane(pg, sel, gs_, node, dist, pool, pmeet, rec, here)
        return (p2, (s2 & 7) | here << 3) if p2 != pg and s2 and not p2 & G.PG_BOARD else (p2, s2)
    check(pguars(m, seeds[:2], at_gate)[0], "RED ARM: a model forcing the encounter on the gate "
          "arrived through parts from the guest", "if not, the place is checked by nothing")
    # (23.16.2) THE VALUES: the tier's scale is in every fire above (the
    # run's standing 0); a reward NUDGED by the run's STANDING - ne_rep
    # reading RRRN_STAND (24.10) - as fire_values says, with every faction's
    # byte a different value, positive and negative (a negative one moves
    # nothing). RED ARMS: ne_rep's old NEUTRAL body (xor al, al; ret) and
    # its `dec al` made a no-op (faction F reading F + 1's byte) each part
    # the guest from the model
    STAND = struct.pack("<6b", 15, -16, 7, -1, 12, 3)
    rw = sum(1 for r in pool_of(seeds[0], G.galaxy(seeds[0]))["pool"] if r["rew"])
    bad = fires(m, seeds[:3], stand=STAND)[0]
    check(not bad and NUDGED[0], "THE STANDING (ne_rep reads RRRN_STAND): %d fired rewards nudged "
          "by the run's standing with their faction exactly as rrenc.fire_values does (%d "
          "loaded records carry a reward)" % (NUDGED[0], rw),
          "REGULUS-SPEC 23.16.2: " + "; ".join(bad))
    off = m.L["ne_rep"]
    k = m.img.find(b"\xFE\xC8", off, off + 8)
    neutral = I.Mod("rrnav", patch=(("ne_rep", 0, b"\x30\xC0\xC3"),))
    spine(neutral, lst)
    neutral.verb(K["RRV_INIT"])
    check(fires(neutral, seeds[:3], stand=STAND)[0], "RED ARM: ne_rep NEUTRAL again (xor al, al) "
          "parts the guest from a model with the run's standing",
          "if not, the standing's read is checked by nothing")
    if check(k > 0, "ne_rep's dec al (FE C8)", "no off-by-one arm"):
        off1 = I.Mod("rrnav", patch=(("ne_rep", k - off, b"\x90\x90"),))
        spine(off1, lst)
        off1.verb(K["RRV_INIT"])
        check(fires(off1, seeds[:3], stand=STAND)[0], "RED ARM: ne_rep's faction off by one "
              "(dec al a no-op) parts the guest from the model",
              "if not, WHICH faction's byte is read is checked by nothing")
    # RED ARM (23.16.2, the shrink): ne_scale's zero test widened back to the
    # one-sided rule (or bl, bl; jz .ok -> jle .ok: 74 -> 7E) - a negative
    # standing nudging nothing - parts the guest from fire_values
    off = m.L["ne_scale"]
    k = m.img.find(b"\x08\xDB\x74", off, off + 40)
    if k < 0:
        k = m.img.find(b"\x0A\xDB\x74", off, off + 40)
    if check(k > 0, "ne_scale tests the standing for 0 (or bl, bl; jz)", "no shrink arm"):
        one = I.Mod("rrnav", patch=(("ne_scale", k - off + 2, b"\x7E"),))
        spine(one, lst)
        one.verb(K["RRV_INIT"])
        check(fires(one, seeds[:3], stand=STAND)[0], "RED ARM: a negative standing shrinking "
              "nothing (the one-sided nudge) parts the guest from rrenc.fire_values",
              "if not, the shrink is checked by nothing")
    # (23.16.2.1) HOSTILITY: a standing in every band poked into the run, the
    # lanes crossed non-zero; every HOLD fire's spawn is rrenc.fire_spawn's -
    # two passes so that every faction meets more than one band
    HOSTS = (struct.pack("<6b", -4, -5, -6, -7, -8, -16), struct.pack("<6b", -6, -8, -3, -5, -7, -4))
    tally = {}

    def hostility(mod, seeds_, model=None):
        save = E.hostile
        if model:
            E.hostile = model
        try:
            out = []
            for j, st in enumerate(HOSTS):
                b = fires(mod, seeds_, stand=st, jumps=0x0123 + 0x0431 * j)[0]
                out += b
                for key, v in BANDS.items():
                    t = tally.setdefault(key, [0, 0])
                    t[0] += v[0]
                    t[1] += v[1]
            return out
        finally:
            E.hostile = save
    bad = hostility(m, seeds[:4])
    seen = dict(tally)
    check(not bad and seen.get("mild", [0, 0])[0] and seen.get("moderate", [0, 0])[0]
          and seen.get("moderate", [0, 0])[1] and seen.get("barred", [0, 0])[1]
          and not seen.get("mild", [0, 0])[1] and not seen.get("barred", [0, 0])[0],
          "HOSTILITY (23.16.2.1): every HOLD fire's spawn, NE_TRIG's HAILED and NE_HOST are "
          "rrenc.fire_spawn's - mild %r, moderate %r, barred %r (held, hostile)"
          % (seen.get("mild"), seen.get("moderate"), seen.get("barred")),
          "REGULUS-SPEC 23.16.2.1: " + "; ".join(bad) + " bands %r" % seen)
    # RED ARMS: the MODEL doctored a band at a time must part from the guest
    # (so the check above sees each band), and the guest's dice made a no-op
    h0 = E.hostile

    def mild_moved(gs, nd, poi, j, s_):         # -4 rolls as -5 does
        return h0(gs, nd, poi, j, s_ - 1 if s_ == E.HOST_MILD else s_)

    def mod_certain(gs, nd, poi, j, s_):        # the moderate band without dice
        return s_ < E.HOST_MILD

    def bar_rolls(gs, nd, poi, j, s_):          # the bar a roll, as -7
        return h0(gs, nd, poi, j, max(s_, E.REP_BAR + 1))
    for what, fn in (("the MILD band rolling at -4", mild_moved),
                     ("the MODERATE band without its dice", mod_certain),
                     ("the BARRED band rolling", bar_rolls)):
        check(hostility(m, seeds[:4], fn), "RED ARM: a model with %s parts from the guest" % what,
              "if not, that band is checked by nothing")
    off = m.L["ne_fire"]
    k = m.img.find(b"\x38\xD4", off, off + 400)       # cmp ah, dl: the dice
    if check(k > 0, "ne_fire compares the dice with t (cmp ah, dl)", "no dice arm"):
        nod = I.Mod("rrnav", patch=(("ne_fire", k - off + 4, b"\x00"),))  # (pop ax; jae +0)
        spine(nod, lst)
        nod.verb(K["RRV_INIT"])
        check(hostility(nod, seeds[:4]), "RED ARM: the guest's dice made a no-op (every "
              "moderate HOLD hostile) parts it from rrenc.fire_spawn",
              "if not, the roll is checked by nothing")
    # RED ARM: the tier's scale blinded (add bx, 4: 83 C3 04 -> 83 C3 00 and
    # every value x tier / 4) parts the fire from fire_values
    off = m.L["ne_scale"]
    k = m.img.find(b"\x83\xC3\x04", off, off + 16)
    if check(k > 0, "ne_scale adds 4 to the tier (83 C3 04)", "no red arm"):
        red = I.Mod("rrnav", patch=(("ne_scale", k - off + 2, b"\x00"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(fires(red, seeds[:2])[0], "RED ARM: the tier's scale doctored parts the fire's "
              "values from rrenc.fire_values", "if not, the scaling is checked by nothing")
    # (23.16.1, 23.16.3) the talks: $0 / $1 a good's amount, SUBSPACE fuel's ops
    t = I.Mod("rrstn")
    bad = tlk_ops(t)
    check(not bad, "STN: a resource's $0 / $1 resolved (st_tdx), IFFUEL / TAKEFUEL / GIVEFUEL "
          "on the subspace tank and the ship record, LOST - as rrtalk's reference",
          "REGULUS-SPEC 23.16: " + "; ".join(bad[:4]))
    at = t.L["st_tdx"]
    k = t.img.find(b"\xE8", at, at + 8)            # st_tdx's `call st_tval`
    red = I.Mod("rrstn", patch=(("st_tdx", k - at, b"\x90\x90\x90"),))
    check(tlk_ops(red), "RED ARM: st_tdx not resolving $0 / $1 parts STN from rrtalk",
          "if not, the amounts are checked by nothing")
    # (the size pass: st_tact dispatches by st_tacts, an entry an op from
    # RRTO_TAKECR - TAKEFUEL's entry pointed at TAKECR's routine)
    k = 2 * (R_OPS_TAKEFUEL - 0x20)           # (rrtalk.OPS["takecr"], st_tacts' first)
    j = t.img.find(b"\xFF\xA5", t.L["st_tact"], t.L["st_tact"] + 40)   # jmp [st_tacts + di - 40h]
    tb = (struct.unpack_from("<H", t.img, j + 2)[0] + 0x40) & 0xFFFF if j > 0 else 0
    red = I.Mod("rrstn", patch=(("st_tact", tb + k - t.L["st_tact"], t.img[tb:tb + 2]),))
    check(j > 0 and tlk_ops(red), "RED ARM: TAKEFUEL undispatched parts STN from rrtalk",
          "if not, the subspace ops are checked by nothing")
    bad, nh, nk = helds(m, seeds)
    check(not bad and nh and nk, "23.4.3 THE HELD PLACE: %d ship fires at a PROP place held (no "
          "local object, NE_HOLD, the nose), %d beside R3D's own model not; the ship gone, the "
          "place's object ARRIVE_HU dead ahead - rrenc.held_fire" % (nh, nk),
          "REGULUS-SPEC 23.4.3: " + "; ".join(bad))
    check(helds(m, seeds, red=True)[0], "RED ARM: a hold forgotten before the ship goes leaves "
          "the place with no object", "if not, the release is checked by nothing")
    pat = bytes([0x80, 0x3E]) + struct.pack("<H", simeq("FS_lmodel")) + b"\x05"
    k = m.img.find(pat, m.L["ne_fire"], m.L["ne_scale"])
    if check(k > 0, "ne_fire's prop test (cmp byte [FS_lmodel], RRMDL_OWN) is in rrnav.bin",
             "no red arm"):
        red = I.Mod("rrnav", patch=(("ne_fire", k - m.L["ne_fire"] + 4, b"\xFF"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(helds(red, seeds[:2])[0], "RED ARM: a module that holds nothing parts from "
              "rrenc.held_fire", "if not, the hold is checked by nothing")
    bad, n, nb = shorts(m, seeds)
    check(not bad and n and nb, "THE SHORT INTERCEPT: armed at %d SHORT destinations and no "
          "other - %d beacons' SHORTs left to the arrival (rrenc.short_kept, 23.4.3.1) - not "
          "fired outside the stand-off, fired inside it (the bit, the ship)" % (n, nb),
          "REGULUS-SPEC 23.4.3: " + "; ".join(bad))
    # RED ARMS (23.4.3.1): the model told every SHORT is armed (the guest
    # leaves a beacon's to the arrival); BCN_SALT doctored in the guest
    # (mov bx, 6B1Eh: BB 1E 6B) parts it from the model's stream
    check(shorts(m, seeds, kept=lambda *a: True)[0], "RED ARM: a model arming every beacon's "
          "SHORT parts from ne_arm", "if not, the beacon rule is checked by nothing")
    # RED ARMS (RR_SIMVER 83, 17.8.5): the model's rule before 83 (a
    # stand-off fires at once, MIN_RULE off) parts from ne_stand; and the
    # guest's `ja .no` after `cmp ax, [NV + NVB_JT]` made a no-op (77 00 ->
    # 90 90: the stand-off alone) parts from the model
    N.MIN_RULE = False
    try:
        check(shorts(m, seeds[:1])[0], "RED ARM: the model's stand-off before 83 (at once) "
              "parts from ne_stand", "if not, 17.8.5's minimum is checked by nothing")
    finally:
        N.MIN_RULE = True
    pat = bytes([0x3B, 0x06]) + struct.pack("<H", NAV + V["NVB_JT"]) + bytes([0x77])
    at = [i for i in range(m.L["ne_stand"], m.L["ne_stand"] + 24) if m.img.startswith(pat, i)]
    if check(len(at) == 1, "ne_stand's jump_min test (cmp ax, [NVB_JT]; ja .no) is in rrnav.bin",
             "no red arm (%r)" % at):
        red = I.Mod("rrnav", patch=(("ne_stand", at[0] - m.L["ne_stand"] + 4, b"\x90\x90"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(shorts(red, seeds[:1])[0], "RED ARM: a ne_stand blind to jump_min parts from "
              "rrenc.stand_fires", "if not, the guest's minimum is checked by nothing")
    img = m.img
    pat = bytes([0xBB]) + struct.pack("<H", E.BCN_SALT)
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    if check(len(at) == 1 and m.L["ne_arm"] < at[0] < m.L["ne_mfind"],
             "ne_arm's `mov bx, BCN_SALT` is in rrnav.bin once", "no red arm (%r)" % at):
        red = I.Mod("rrnav", patch=(("ne_arm", at[0] - m.L["ne_arm"] + 1, b"\x1F"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(shorts(red, seeds)[0], "RED ARM: BCN_SALT doctored parts ne_arm from "
              "rrenc.short_kept", "if not, the beacon's stream is checked by nothing")
    # RED ARM 1: ROLL_SALT doctored (mov bx, 3A5Dh: BB 5D 3A - ne_strm's salt)
    pat = bytes([0xBB, 0x5D, 0x3A])
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    if check(len(at) == 1, "ne_entry's `mov bx, ROLL_SALT` is in rrnav.bin once", "no red arm (%d)" % len(at)):
        red = I.Mod("rrnav", patch=(("ne_entry", at[0] - m.L["ne_entry"] + 1, b"\x5E"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(entries(red, seeds[:2])[0], "RED ARM: ROLL_SALT doctored parts ne_entry from "
              "rrenc", "if not, the roll is checked by nothing")
    # RED ARM 2: the bit's test after ne_vbit made a no-op. ne_entry opens
    # `mov [NE_THRU], al` (3) `mov [NE_I], bl` (4) `call ne_vbit` (3), then
    # the far `jnz .no0`, assembled `jz +3 / jmp .no0`: the jz a `jmp short`.
    off = m.L["ne_entry"]
    code = img[off:off + 24]
    k = 10
    if check(code[7] == 0xE8 and code[k:k + 3] == b"\x74\x03\xE9",
             "ne_entry tests the bit (jz +3 / jmp .no0) right after ne_vbit", "no red arm",
             got=code[:16].hex()):
        red = I.Mod("rrnav", patch=(("ne_entry", k, b"\xEB"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(entries(red, seeds[:2])[0], "RED ARM: a place been to rolls again without the "
              "bit's test", "if not, the resolution is checked by nothing")
    # RED ARM 3: the CORE pass blinded (mov ah, [cs:si + ND_FL]; test ah,
    # SF_CORE: 2E 8A 64 07 F6 C4 01, its 1 a 0 - 23.18 read the flags once)
    # - CORE drawn among the others, the order the draw's: THE RUN'S RAM
    # parts from ram_load's
    pat = bytes([0x2E, 0x8A, 0x64, 7, 0xF6, 0xC4, 0x01])   # (ND_FL 11 -> 7: the size pass's 8-byte row)
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    if check(len(at) == 1, "ne_pool's SF_CORE test is in rrnav.bin once", "no red arm (%d)" % len(at)):
        red = I.Mod("rrnav", patch=(("ne_pool", at[0] - m.L["ne_pool"] + 6, b"\x00"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(images(red, seeds, lst), "RED ARM: the CORE sets not loaded first parts THE RUN'S "
              "RAM from ram_load", "if not, the sets' roll is checked by nothing")
    # RED ARMS (23.18): .take's count-down of the picks, `dec byte [es:di +
    # ES_NMEET]` before .tk's `mov bl, [es:di + ES_NORD]` (26 FE 4D 03 26), made
    # nothing (the cap lifted: every locked meeting forced); .wt's `xor ah,
    # al` after `dec ah` (FE CC 30 C4) made nothing (the picks not FORCED:
    # the meetings drawn among the rest, 23.18.3); and the known test's `jnz
    # .cn` after `test al, [RN + RRRN_PKNOWN]` never taken - each parts THE
    # RUN'S RAM from ram_load's
    for what, pat, k, to in (("the cap lifted", bytes([0x26, 0xFE, 0x4D, 0x03, 0x26]), 0,
                              b"\x90" * 4),
                             ("the picks not forced", bytes([0xFE, 0xCC, 0x30, 0xC4]), 2,
                              b"\x90" * 2),
                             ("the pilots known ignored",
                              bytes([0x84, 0x06]) + struct.pack("<H", RUN + K["RRRN_PKNOWN"]) + b"\x75",
                              4, b"\x70")):
        at = [i for i in range(m.L["ne_pool"], m.L["ne_dirp"]) if img.startswith(pat, i)]
        if check(len(at) == 1, "ne_pool's %s mark is in rrnav.bin once" % what, "no red arm (%d)"
                 % len(at)):
            red = I.Mod("rrnav", patch=(("ne_pool", at[0] - m.L["ne_pool"] + k, to),))
            spine(red, lst)
            red.verb(K["RRV_INIT"])
            check(images(red, seeds, lst, KN), "RED ARM: %s parts THE RUN'S RAM from ram_load"
                  % what, "if not, the meetings' roll is checked by nothing")
    # (23.19.5, 2026-12-11) THE POOL's cap is the RUN's: no shipped roll
    # reaches 255 records, so the guest's room (`mov word [es:di +
    # ES_PLEFT], ES_PROOM`: 26 C7 45 08, 6 x 255 + ENC_BASE) is doctored to
    # a cap of PCAP records, which the least machine's rolls pass - and THE
    # RUN'S RAM is ram_load's at that cap, byte for byte (the sets skipped
    # whole, the rest drawn on). RED ARMS: the same guest against the model
    # at 255 (the cap binds), and .take's `js .tx` after `add bx, [es:di +
    # ES_PLEFT]` (26 03 5D 08 78) made a no-op (the room never refuses)
    PCAP = 160                          # (24.14.6: the mission region's 112 rows and THE
                                        # BASE under it, 100 no longer held them)
    room = E.pool_room(E.pack_dir(RAW)[1])      # (23.20: the mission region's rows off it)
    pat = bytes([0x26, 0xC7, 0x45, 0x08]) + struct.pack("<H", room)
    at = [i for i in range(m.L["ne_pool"], m.L["ne_dirp"]) if img.startswith(pat, i)]
    jat = [i for i in range(m.L["ne_pool"], m.L["ne_dirp"])
           if img.startswith(bytes([0x26, 0x03, 0x5D, 0x08, 0x78]), i)]
    if check(len(at) == 1 and len(jat) == 1, "ne_pool's ES_PROOM (%d) and .take's sign test are "
             "in rrnav.bin once" % room, "no red arm (%d, %d)" % (len(at), len(jat))):
        doc = ("ne_pool", at[0] - m.L["ne_pool"] + 4, struct.pack("<H", E.pool_room(E.pack_dir(RAW)[1], PCAP)))
        capd = I.Mod("rrnav", patch=(doc,))
        spine(capd, lst)
        capd.verb(K["RRV_INIT"])
        CAP[0] = PCAP
        try:
            bad = images(capd, seeds, lst, (0, 0x3F))
            sizes = [len(pool_of(gs, G.galaxy(gs), lst)["pool"]) for gs in seeds]
            skipped = sum(pool_of(gs, G.galaxy(gs), lst)["order"] != E.ram_load(
                gs, G.galaxy(gs), RAW, lst)["order"] for gs in seeds)
            check(not bad and max(sizes) <= PCAP and skipped,
                  "THE POOL's CAP: a guest doctored to %d records rolls ram_load's image at that "
                  "cap byte for byte (pools %r, %d of %d rolls another set list than at 255)"
                  % (PCAP, sizes, skipped, len(seeds)), "REGULUS-SPEC 23.19.5: " + "; ".join(bad))
            CAP[0] = E.POOL_MAX
            check(images(capd, seeds, lst), "RED ARM: the doctored cap parts THE RUN'S RAM from "
                  "the model's at 255", "if not, the cap is checked by nothing")
            CAP[0] = PCAP
            red = I.Mod("rrnav", patch=(doc, ("ne_pool", jat[0] - m.L["ne_pool"] + 5, b"\x00")))
            spine(red, lst)
            red.verb(K["RRV_INIT"])
            check(images(red, seeds, lst), "RED ARM: .take's room test a no-op parts THE RUN'S "
                  "RAM from ram_load's at the cap", "if not, the room test is checked by nothing")
        finally:
            CAP[0] = E.POOL_MAX
    # RED ARM 4 (E5, THE BASE, 23.15.2): NAV's room for the base doctored away
    # (add dx, ENC_BASE: 81 C2 00 10, its 4096 a 0) - the pool table lands on
    # the base: THE RUN'S RAM parts from ram_load's
    pat = bytes([0x81, 0xC2, 0x00, 0x10])
    at = [i for i in range(m.L["ne_pool"], m.L["ne_dirp"]) if img.startswith(pat, i)]
    if check(len(at) == 1, "ne_pool's `add dx, ENC_BASE` is in rrnav.bin once", "no red arm (%d)"
             % len(at)):
        red = I.Mod("rrnav", patch=(("ne_pool", at[0] - m.L["ne_pool"] + 3, b"\x00"),))
        spine(red, lst)
        red.verb(K["RRV_INIT"])
        check(images(red, seeds[:2], lst), "RED ARM: no room left for THE BASE parts THE RUN'S "
              "RAM from ram_load", "if not, the base's place is checked by nothing")
    # ...and the base's BYTES are in what images() compares: the spine's read
    # not unpacking it parts the image too
    red = I.Mod("rrnav")
    red.nobase = True
    spine(red, lst)
    red.verb(K["RRV_INIT"])
    check(images(red, seeds[:2], lst), "RED ARM: THE BASE not unpacked by the read parts THE "
          "RUN'S RAM from ram_load", "if not, the base's bytes are checked by nothing")
    done("t_regulus_encmod")


if __name__ == "__main__":
    main()
