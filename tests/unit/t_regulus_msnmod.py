#!/usr/bin/env python3
"""t_regulus_msnmod - Regulus Run's MISSIONS as ASSEMBLED (apps/regulus/
rrmsnc.inc in build/rrstn.bin and build/rrnav.bin) equal their reference,
tools/rrmsn.py, on an 8086 emulated by unicorn (REGULUS-SPEC 24, wave M2;
the row `regulus-msn-exact`).

Host only, no MartyPC: the built modules' own code called by label off
their listings (t_regulus_intel's harness), on galaxies rrgal.new_run makes
poked into STATE's RUN block, and THE RUN'S RAM rrenc.ram_load's image of
the shipped pack behind the spine's RRSV_RUNRAM:

  * ms_scale is rrmsn.scale (the one tier rule, 24.8) at every tier;
  * ms_offer (STN's talk) is rrmsn.Run.offer for every shipped header from every
    node of SEEDS galaxies on random draws: step 1's node, BACKWARD, the
    ordinal, the pay and the scaled V1 - or no place;
  * ms_accept then ms_adv through every step (STN's `mission` and `mstep`)
    write the log's 10-byte entry as Run.accept and Run.advance do, the
    lanes included;
  * ms_end (every ending) frees the slot, SWEEPS the slot's crates out of
    the hold, counts DONE and says FAILED / LAPSED in the link's RRSL_LOSS;
  * NAV's ne_mlane (a lane crossed, through MSCALL) is Run.depart then
    Run.arrive: IN-SYSTEM FAILED, the counted lanes down, LAPSED at 0;
  * STN's `canmsn N` (st_tcanm) and `mission N` (st_tmsn) - the Nth
    header of NE_REC's set on the talk's draw - are Run.cond and Run.act:
    the greys, the log entry, the talk's mission;
  * NAV's ne_mgone advances a FIRED GONE step with no draw (its successor
    `here`/`giver`) as Run.ship_gone does; and (25.8) in slot 6, every
    pilot's END MISSION, a KILL step not won is placed AGAIN at its body
    (its WHERE YOU HAVE BEEN bit cleared), won the next body - red: the
    slot test doctored;
  * (24.4.5) MISSION SITES: the site table's run-time records and the
    link's RRSL_SITE after every step as Run.site_make / site_release; a
    release SPENDS HERE's live SK_MSN POI and says LOST; no offer when the
    table is full; NAV's ne_mfind fires a SITE step at its record's own live
    POI only, and ne_entry looks past the WHERE YOU HAVE BEEN bit while the
    record is KNOWN, not once it is VISITED;
  * STN's BOARD (st_bget, st_tbrd) is Run.board on random stations - and
    (23.19.9) on THE POOL with its two passes reversed, every mission
    header at pool index 128 or past it, so the board's whole-byte index
    is proved (before 23.19.9's amendment it offered other records in
    their place: header 131 read as 3);
  * (23.19.10) THE CONTENT VERSION: NAV's ne_pkey is Run.content_fence
    on random logs, holds and keys - another pack's key (or 0, a save
    from before RR_ABI 159) ends every slot ABANDONED, clears
    RRMG_EGIVEN, writes ENC_PKEY and says MISSION LOG RESET when a
    player's slot was in use; this pack's key moves nothing;
  * (24.4.4, 2026-12-11) NAV's ne_mhere - every run tick - resolves a step
    placed IN THIS SYSTEM at once by 24.4.4's rule (the ordinal mod the
    unvisited POIs of its classes; none ANY), leaves another node's alone
    and keeps NE_MPEND;
  * (24.4.1.4) STN's `mstep done` refunds MS_BACKJF units of jump fuel
    when the mission ends DEEPER than it was given (rrmsn.back_refund),
    to the tank's capacity, nothing otherwise - red: the units doctored;
  * (24.6 DOCK, 2026-12-13) STN's st_mdock is Run.dock_talk: a desk talk
    shows ONCE a visit (its step FIRED; NOT YET's `dock` back to the menu)
    and again at a FRESH dock ([st_mfr], st_tdock's) - red: the FIRED test
    gone (the owner's endless desk), the fresh mark never spent;
  * (24.11.1, 2026-12-13) `mstep open` (st_tmstep 0FEh) is Run.act's: the
    step unFIRED, no talk-end FAILED, and NAV's ne_entry fires the pickup
    again at its POI - red: the FIRED bit left set;
  * RED ARMS: BACK_P's compare, ms_lanes' slack, the board's group,
    ms_snew's salt, ms_sfree's spend, ms_offer's refusal, ne_mfind's id and
    ne_entry's VISITED test and ne_mhere's call doctored in the image must
    part the guest from the model.

    python3 tests/unit/t_regulus_msnmod.py [--seeds N]
  * (23.18.7, AMENDED) THE GUARANTEED MEETING's board arm: `boards` with
    RRRN_PGUAR, RRRN_PGSEL and RRRN_PMEET random - RRRN_PGSEL's station's
    last row the meeting mission of its card (rrmsn.Run.pg_header) -
    st_bget's = Run.board's; red arm: st_bgr made `stc; ret`.
"""
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as M                                           # noqa: E402
import rrnav as NV                                          # noqa: E402
import t_regulus_intel as I                                 # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CX, UC_X86_REG_DI,  # noqa: E402
                               UC_X86_REG_SI, UC_X86_REG_DX,
                               UC_X86_REG_EFLAGS, UC_X86_REG_ES)

K = I.K
RUN = K["RRST_RUN"]
MLOG = RUN + K["RRRN_MLOG"]
HOLD = RUN + K["RRRN_HOLD"]
RAMSEG = 0x8000
SITES = RUN + K["RRRN_SITES"]
SITES_N = 80
SYS = K["RRST_SYS"]
SHOW = (I.SCENE << 4) + K["RRSL"] + K["RRSL_SITE"]
LOSTF = K["RRST_REC"] + K["RRSR_FLAGS"]
VMAP_ = RUN + K["RRRN_VMAP"]
import rrsim                                                # noqa: E402
HERE_ = K["RRST_NAV"] + rrsim.nvb()["HERE"]  # (24.4.4.2) NAV's HERE, FNV_HERE
RAW = open(os88build.at("build/rrgen/regulus.enc"), "rb").read()


def least():
    import t_regulus_encmod as T
    return T.least()


def mod(name, patch=None, navpatch=None):
    """a module in unicorn, RRSV_RUNRAM answering THE RUN'S RAM at RAMSEG:16
    (navpatch: a red arm in the NAV laid beside STN, whose ms_end, ms_sfree
    and ms_sfind STN far-calls since the size pass)"""
    m = I.Mod(name, patch, navpatch)

    def hook(uc, addr, size, ud):
        if uc.reg_read(UC_X86_REG_AX) >> 8 == K["RRSV_RUNRAM"]:
            uc.reg_write(UC_X86_REG_ES, RAMSEG)
            uc.reg_write(UC_X86_REG_DI, 16)
            uc.reg_write(UC_X86_REG_DX, I.MSEGSEG)     # (23.20: THE MISSION SEGMENT)
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
    m.mu.hook_add(UC_HOOK_CODE, hook, begin=I.SPINE << 4, end=I.SPINE << 4)
    return m


def setup(m, gs, open_facs=False, back=False):
    """NEW RUN on gs into STATE, THE RUN'S RAM loaded -> (galaxy, model Run).
    open_facs: every MISSIONS header's MD_FACS 0 in the guest's RAM and the
    model's pool alike - the shipped content gives each faction ONE mission,
    so a board is never more than a row and its groups go untested. back:
    (23.19.9's bound) THE POOL's two passes the other way round - every
    other record first, then the MISSION records - in the guest's pool
    table and the model's pool alike, so mission headers sit at pool index
    128 and past it, as more missions will put them"""
    g, blk, _ = G.new_run(gs)
    m.poke(RUN, blk)
    m.poke(MLOG, bytes(M.MSN_BYTES))
    m.poke(HERE_, [0xFF])               # (24.4.4.2) NAV's HERE: open space (the
    #                                     model's Run.at None); `atpoi` sets one
    ld = E.ram_load(gs, g, RAW, least())
    img = bytearray(ld["image"])
    mimg = bytearray(ld["mimage"])      # (23.20: THE MISSION SEGMENT's image)
    if back:
        pt = struct.unpack_from("<H", img, 10)[0] - E.RAM_BASE      # (the head's
        nw = ([k for k, r in enumerate(ld["pool"]) if not E.msn_rec(r)]   # pool
              + [k for k, r in enumerate(ld["pool"]) if E.msn_rec(r)])    # table)
        rows = [bytes(img[pt + E.POOL_ROW * k:pt + E.POOL_ROW * (k + 1)]) for k in nw]
        img[pt:pt + E.POOL_ROW * len(nw)] = b"".join(rows)
        ld = dict(ld, pool=[ld["pool"][k] for k in nw])
    pool = [dict(set=r["set"], raw=E.record_bytes(r), sraw=r["sraw"]) for r in ld["pool"]]
    moved = False                       # (and one CROSS-SYSTEM header made
    for pi, r in enumerate(ld["pool"]):  # IN-SYSTEM: two in each group)
        if not open_facs or r["trig"] != E.TRIG_MISSION:
            continue
        raw = bytes(pool[pi]["raw"])
        h = M.read_header(raw)
        want = dict(h, facs=0)
        if not moved and h["scope"] == M.SC_CROSS:
            want["scope"], moved = 0, True
        if want == h:
            continue
        raw = bytearray(raw)
        raw[4], raw[8] = want["facs"], want["scope"]    # (24.2: MD_FACS, MD_SCOPE)
        raw = bytes(raw)
        if M.read_header(raw) != want:
            raise AssertionError("24.2's header moved: MD_FACS / MD_SCOPE")
        tgt, o = (mimg, r["roff"] - 1) if r["roff"] & 1 else (img, r["roff"] - E.RAM_BASE)
        assert tgt[o:o + len(raw)] == pool[pi]["raw"]
        tgt[o:o + len(raw)] = raw
        pool[pi]["raw"] = bytes(raw)
    m.mu.mem_write((RAMSEG << 4) + E.RAM_BASE, bytes(img))
    m.mu.mem_write(I.MSEGSEG << 4, bytes(mimg))
    for sd in E.SETS:                                   # (24.2.2: the names, in
        if not sd.get("msns"):                          # order, of every set
            continue                                    # with missions)
        hs = [pi for pi, r in enumerate(ld["pool"])
              if r["set"] == sd["id"] and r["trig"] == E.TRIG_MISSION]
        for ms, pi in zip(sd["msns"], hs):
            pool[pi]["name"] = ms["name"]
    sites = bytearray(blk[K["RRRN_SITES"]:K["RRRN_SITES"] + SITES_N])
    m.poke(SYS + 3, [0])                # (HERE's record empty: no POI to spend)
    run = M.Run(g, gs, pool, sites=sites)
    run.roffs = [r["roff"] for r in ld["pool"]]     # (where each record is in RAM)
    return g, run


def as_gone(m, run, pi, s):
    """(24.6.1) header `pi`'s step `s`, a KILL step, made GONE in the guest's
    RAM and the model's pool alike: no shipped step is GONE any more (a fight
    must be won), and ne_mgone's GONE arm is still the guest's to prove
    (23.20: the step its header's record + 16 x s, in its header's segment)"""
    raw = bytearray(run.pool[pi]["sraw"][s - 1])
    raw[5] = raw[5] & ~M.MF_KILL | M.MF_GONE                # (MS_FLAGS, 24.2.1)
    if M.read_step(bytes(raw))["mflags"] & (M.MF_KILL | M.MF_GONE) != M.MF_GONE:
        raise AssertionError("24.2.1's step moved: MS_FLAGS")
    sr = list(run.pool[pi]["sraw"])
    sr[s - 1] = bytes(raw)
    run.pool[pi]["sraw"] = tuple(sr)
    ro = run.roffs[pi]
    m.mu.mem_write(((I.MSEGSEG << 4) + ro - 1 if ro & 1 else (RAMSEG << 4) + ro) + 16 * s,
                   bytes(raw))


def _addr(m, lab):
    """a label, or an `equ` into the bss chain read off an instruction that
    names it in the listing (the bracketed word, bytes in memory order)"""
    if lab in m.L:
        return m.L[lab]
    import re
    for ln in open(os88build.at("build/rrstn.lst")):
        if re.search(r"\[%s\]" % lab, ln):
            w = re.search(r"\[([0-9A-F]{4})\]", ln)
            if w:
                m.L[lab] = int(w.group(1)[2:] + w.group(1)[:2], 16)
                return m.L[lab]
    raise KeyError(lab)


def put(m, lab, b):
    m.mu.mem_write((I.MOD << 4) + _addr(m, lab), bytes(b))


def got_offer(m):
    tn, bk, od = m.mine("ms_otn", 3)
    pay, v1 = struct.unpack("<HH", m.mine("ms_opay", 4))
    return dict(tnode=tn, back=bool(bk), ord=od, pay=pay, v1=v1)


def offer(m, run, gs, pi, node, w):
    """the guest's ms_offer of header pi given at node on draw word w"""
    put(m, "ms_org", [node])
    m.poke(RUN + K["RRRN_NODE"], [node])
    run.here = node                         # (24.4.4: HERE and its bits, ms_res's)
    run.vis = struct.unpack("<H", m.st(VMAP_ + 2 * node, 2))[0]
    _, cf = m.near("ms_offer", ax=pi, dx=M.in_hash(gs, w))
    return None if cf else got_offer(m)


def offers(m, seeds, rnd):
    import rrship as RS_
    bad, n, nback = [], 0, 0
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        for node in range(len(g["nodes"])):
            tier = g["nodes"][node]["tier"]
            run.con = bool(node & 1)            # (15.10.3) CONTRACTOR: half the nodes
            m.poke(RUN + K["RRRN_PERKS"], [(1 << RS_.PK_CON) if run.con else 0])
            for pi in run.headers():
                w = rnd.randrange(65536)
                want = run.offer(pi, node, 0, w, tier)
                got = offer(m, run, gs, pi, node, w)
                n += 1
                if want is not None:
                    want = {k: want[k] for k in ("tnode", "back", "ord", "pay", "v1")}
                    nback += want["back"]
                if got != want:
                    bad.append("%04X node %d header %d w %04X: guest %r rrmsn %r"
                               % (gs, node, pi, w, got, want))
                    if len(bad) > 3:
                        return bad, n, nback
    return bad, n, nback


def chains(m, seeds, rnd, spend=False):
    """accept every placeable header into the lowest free slot, then every
    step in turn - the log entry after each, the guest's against the model's;
    the SITE TABLE's run-time records and RRSL_SITE too (24.4.5: a MISSION
    SITE made and released); spend: HERE's record holds a live SK_MSN POI for
    every record, whose release SPENDS it and says LOST"""
    bad, n, nsite, nspent = [], 0, 0, 0
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        for node in rnd.sample(range(len(g["nodes"])), min(6, len(g["nodes"]))):
            tier = g["nodes"][node]["tier"]
            for pi in run.headers():
                if M.free_slot(run.m) is None:
                    run.m[:] = M.new_block()
                    m.poke(MLOG, bytes(M.MSN_BYTES))
                    run.sites[32:] = bytes(48)
                    m.poke(SITES + 32, bytes(48))
                if spend:                       # HERE's record: a live MISSION SITE POI
                    run.rec = bytearray(m.st(SYS, 16 + 16 * 12))    # for every record, a
                    run.rec[3] = 11                                 # SPENT one, a wreck
                    for i in range(11):                             # with a run-time id
                        o = 16 + 16 * i
                        run.rec[o + 5], run.rec[o + 9] = 6, M.rrsite().K_MSN
                        run.rec[o + 11] = 0x80 | (i & 7)
                    run.rec[16 + 16 * 8 + 9] |= 0x80
                    run.rec[16 + 16 * 9 + 9] = 6
                    m.poke(SYS, bytes(run.rec))
                    run.lost = False
                    m.poke(LOSTF, [0])
                w = rnd.randrange(65536)
                o = run.offer(pi, node, 0, w, tier)
                if o is None:
                    continue
                offer(m, run, gs, pi, node, w)
                k = M.free_slot(run.m)
                run.show = False                # (RRSIQ_SHOW is NAV's to clear, as
                m.mu.mem_write(SHOW, b"\0")    # at every step: not the last header's)
                run.accept(o, node, 0xFF)
                put(m, "ms_gpoi", [0xFF])
                m.near("ms_accept", ax=k)
                for s in range(1, run.header(pi)["steps"] + 1):
                    if s > 1:
                        run.show = False
                        m.mu.mem_write(SHOW, b"\0")
                        run.advance(k, s)
                        m.mu.reg_write(UC_X86_REG_CX, s)
                        m.near("ms_adv", ax=k)
                    n += 1
                    nsite += bool(run.m[k * M.ML_SIZE + M.ML_STATE] & M.MLS_SITE)
                    a, b = m.st(MLOG, M.MSN_BYTES), bytes(run.m)
                    gs_, ws_ = m.st(SITES, SITES_N), bytes(run.sites)
                    gsh = m.mu.mem_read(SHOW, 1)[0] == K["RRSIQ_SHOW"]
                    if gs_ != ws_ or gsh != run.show:
                        bad.append("%04X node %d header %d step %d: the site table guest %s "
                                   "rrmsn %s, SHOW %d / %d" % (gs, node, pi, s, gs_[32:].hex(),
                                                               ws_[32:].hex(), gsh, run.show))
                        return bad, n, nsite, nspent
                    if spend:
                        gl = bool(m.st(LOSTF, 1)[0] & K["RRSRF_LOST"])
                        if m.st(SYS, len(run.rec)) != bytes(run.rec) or gl != run.lost:
                            bad.append("%04X header %d step %d: HERE's record guest %s rrmsn %s, "
                                       "LOST %d / %d" % (gs, pi, s, m.st(SYS, len(run.rec)).hex(),
                                                         run.rec.hex(), gl, run.lost))
                            return bad, n, nsite, nspent
                        nspent += run.lost
                    if a != b:
                        e = k * M.ML_SIZE
                        bad.append("%04X node %d header %d step %d slot %d: guest %s rrmsn %s" % (
                            gs, node, pi, s, k, a[e:e + 10].hex(), b[e:e + 10].hex()))
                        return bad, n, nsite, nspent
    return bad, n, nsite, nspent


def endings(m, gs):
    bad = []
    g, run = setup(m, gs)
    m.near("ms_ram")
    scene = (I.SCENE << 4) + K["RRSL"]
    for how, ah in ((M.DONE, 0), (M.FAILED, 1), (M.LAPSED, 2), (M.CANCELLED, 3)):
        for k in (0, 3, 6):
            run.m[:] = bytes(range(1, 81))
            run.m[M.O_MDONE] = 7
            m.poke(MLOG, bytes(run.m))
            hold = [(M.I_MSN0 + k, 1), (5, 3), (M.I_MSN0 + k, 1), (M.I_MSN0 + (k + 1) % 7, 1)]
            hold += [(0, 0)] * (32 - len(hold))
            m.poke(HOLD, b"".join(bytes(c) for c in hold))
            m.mu.mem_write(scene, bytes(K["RRSL_SIZE"]))
            ctx = dict(hold=list(hold))
            run.said = []
            run.end(k, how, ctx)
            m.near("ms_end", ax=ah << 8 | k)
            gh = m.st(HOLD, 64)
            wh = b"".join(bytes(c) for c in ctx["hold"])
            said = bytes(m.mu.mem_read(scene + K["RRSL_LOSS"], 20)).split(b"\0")[0].decode()
            pst = m.mu.mem_read(scene + K["RRSL_PSTAT"], 1)[0]
            if (m.st(MLOG, 80) != bytes(run.m) or gh != wh or said != "".join(run.said) or pst != 2
                    or m.st(SITES, SITES_N) != bytes(run.sites)):
                bad.append("%s slot %d: log %s, hold %s, said %r / %r, PSTAT %d" % (
                    how, k, m.st(MLOG, 80) == bytes(run.m), gh == wh, said, run.said, pst))
    return bad


def lanes(nav, seeds, rnd):
    bad, n = [], 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        for _ in range(20):
            blk = M.new_block()
            for k in range(M.LOG_N):
                if rnd.random() < 0.6:
                    b = k * M.ML_SIZE
                    blk[b] = 3
                    blk[b + M.ML_LANES] = rnd.choice((M.ML_INSYS, M.ML_NOLIM, 1, 2, 5, 253))
            run.m[:] = blk
            nav.poke(MLOG, bytes(blk))
            run.depart()
            run.arrive()
            nav.near("ne_mlane", ds_state=True)
            n += 1
            if nav.st(MLOG, 80) != bytes(run.m):
                bad.append("%04X: guest %s rrmsn %s" % (gs, nav.st(MLOG, 80)[:70].hex(),
                                                        bytes(run.m)[:70].hex()))
                return bad, n
    return bad, n


NE = K["RRST_NAV"] + 134


def talks(m, seeds, rnd):
    """STN's `canmsn N` (st_tcanm: LOG FULL, NO PLACE FOR IT, ALREADY TAKEN)
    and `mission N` (st_tmsn) - N the Nth header of the set the talk's
    encounter came from (NE_REC's), on 24.4.3's talk draw - against
    Run.cond and Run.act"""
    import rrtalk as T
    from unicorn.x86_const import UC_X86_REG_BX
    bad, n, taken = [], 0, 0
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        sid = next(sd["id"] for sd in E.MSN_GROUPS       # (23.19.9: a MIXED group's
                   if any(r["set"] == sd["id"] and r["raw"][0] & 7 not in (4, 5)  # encounter -
                          for r in run.pool))           # 23.20: its GIVER, in THE MISSION REGION)
        enc = next(i for i, r in enumerate(run.pool) if r["set"] == sid and r["raw"][0] & 7 != 4
                   and r["raw"][0] & 7 != 5)
        m.poke(NE + 1, [enc])                                       # NE_REC
        nh = sum(1 for pi in run.headers() if run.pool[pi]["set"] == sid)
        for _ in range(24):
            node = rnd.randrange(len(g["nodes"]))
            jumps = rnd.randrange(300)
            m.poke(RUN + K["RRRN_NODE"], [node])
            m.poke(RUN + K["RRRN_JUMPS"], struct.pack("<H", jumps))
            nn = rnd.randrange(1, nh + 2)
            c = dict(set=sid, here=node, jumps=jumps, poi=0xFF)
            want = run.cond(c, "canmsn", [nn])
            why = None if want else c["msn_why"]
            m.mu.reg_write(UC_X86_REG_BX, nn)
            _, cf = m.near("st_tcanm")
            got = None if not cf else T.REASONS[m.mine("st_tmwhy", 1)[0]]
            n += 1
            if got != why:
                bad.append("%04X node %d N %d: guest %r rrmsn %r" % (gs, node, nn, got, why))
                return bad, n, taken
            if want:
                run.act(c, "mission", [nn])
                m.mu.reg_write(UC_X86_REG_BX, nn)
                m.near("st_tmsn")
                taken += 1
                if m.st(MLOG, 80) != bytes(run.m) or m.mine("st_tmk", 1)[0] != run.talk_slot:
                    bad.append("%04X node %d mission %d: guest %s rrmsn %s" % (
                        gs, node, nn, m.st(MLOG, 70).hex(), bytes(run.m)[:70].hex()))
                    return bad, n, taken
    return bad, n, taken


def backdone(m, seeds, rnd):
    """(24.4.1.4) STN's `mstep done` (st_tmstep, BL 0): a mission whose
    step node (ML_TNODE) is DEEPER than its giver's (ML_GNODE) refunds
    MS_BACKJF units into the jump tank (to its capacity) before ms_end - as
    rrmsn's `mstep` 0 (back_refund); not deeper, nothing"""
    import re
    from unicorn.x86_const import UC_X86_REG_BX
    eq_ = {}
    for ln in open(os88build.at("build/rrgen/rrsimeq.inc")):
        x = re.match(r"(FNV_JFUEL|FNV_JCAP)\s+equ\s+(\d+)", ln)
        if x:
            eq_[x.group(1)] = int(x.group(2))
    JF, JC = K["RRST_NAV"] + eq_["FNV_JFUEL"], K["RRST_NAV"] + eq_["FNV_JCAP"]
    bad, n, nb = [], 0, 0
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        d = M.depth(g)
        for _ in range(24):
            k = rnd.randrange(M.LOG_N - 1)
            gn, tn = rnd.randrange(len(g["nodes"])), rnd.randrange(len(g["nodes"]))
            jf, cap = rnd.randrange(0, 7), rnd.randrange(3, 9)
            run.m[:] = bytes(M.MSN_BYTES)
            b = k * M.ML_SIZE
            run.m[b:b + M.ML_SIZE] = bytes([1, 0, 1, gn, 0xFF, tn, 0xFF, M.ML_NOLIM, 0, 0])
            m.poke(MLOG, bytes(run.m))
            m.poke(JF, [min(jf, cap)])
            m.poke(JC, [cap])
            put(m, "st_tmk", [k])
            run.talk_slot = k
            c = dict(jfuel=min(jf, cap), jcap=cap, hold=[], here=gn)
            run.act(c, "mstep", [0])
            m.mu.reg_write(UC_X86_REG_BX, 0)
            m.near("st_tmstep")
            got = m.st(JF, 1)[0]
            n += 1
            nb += d[tn] > d[gn]
            if got != c["jfuel"] or m.st(MLOG, 80) != bytes(run.m):
                bad.append("%04X slot %d giver %d (depth %d) step node %d (depth %d), tank %d/%d: "
                           "guest %d, rrmsn %d" % (gs, k, gn, d[gn], tn, d[tn], jf, cap, got, c["jfuel"]))
                return bad, n, nb
    return bad, n, nb


ncap_ = [0]


npg_ = [0]                      # (23.18.7) boards showing the guaranteed meeting's row


def boards(m, seeds, rnd):
    """(24.9, M4) STN's BOARD: st_bget's offers and labels are Run.board's and
    board_row's for random stations (the node, the POI, the faction, DRY,
    the jumps, the standing, some headers already in the log); `board N`
    (st_tbrd) makes the pending offer ({0}, {1}, the OFFER talk's node,
    NAV's chunk descriptor written and saved); `mission 0` (st_tmsn) takes
    it into the log as Run.act, the giver's station the POI; the talk's end
    (st_tmend) puts NAV's descriptor back"""
    from unicorn.x86_const import UC_X86_REG_BX
    global nd_
    bad, n, nb, taken, n3, nhi = [], 0, 0, 0, 0, 0
    nd_ = 0
    ncap_[0] = 0
    echk = RUN - K["RRST_RUN"] + K["RRST_NAV"] + K["RRNV_ECHK"]
    for lab in ("st_tv0", "st_tv1", "st_tspk", "st_tsid", "st_sfac", "st_svc"):
        _addr(m, lab)
    for gs, op, bk in [(gs, op, bk) for gs in seeds for op in (False, True)
                       for bk in (False, True)]:
        g, run = setup(m, gs, op, bk)
        m.near("ms_ram")
        hs = [pi for pi in run.headers() if run.header(pi)['givers'] & M.G_STATION]
        for _ in range(40):
            run.m[:] = bytes(M.MSN_BYTES)
            for k in range(rnd.randrange(3)):          # some already taken
                if hs:
                    h_ = rnd.choice(hs)
                    run.m[k * M.ML_SIZE + M.ML_SET] = run.pool[h_]["set"]
                    run.m[k * M.ML_SIZE + M.ML_HDR] = h_
            for f in range(6):
                run.m[M.O_STAND + f] = rnd.randrange(-16, 16) & 255
            m.poke(MLOG, bytes(run.m))
            node = rnd.randrange(len(g["nodes"]))
            poi, sfac, dry = rnd.randrange(12), rnd.randrange(7), rnd.random() < 0.4
            jumps = rnd.randrange(400)
            # (24.9.4) HERE's system record in STATE, so THE SYSTEM'S CAP
            # (st_bquota, rrmsn.board_quota) reads its stations: most boards
            # at one of them, some at a POI that is none
            sy_ = G.generate(G.node_context(g, node))
            rec_ = bytearray(G.system_bytes(sy_))
            m.poke(SYS, bytes(rec_))
            run.rec, run.here = rec_, node
            st_ = [i for i, p_ in enumerate(sy_["pois"]) if p_["kind"] == NV.K_STATION]
            if st_ and rnd.random() < 0.8:
                poi = rnd.choice(st_)
            if M.board_quota(gs, node, rec_, poi) < M.BOARD_ROWS:
                ncap_[0] += 1
            # (24.9.1) THE TAKEN ROWS: some other stations' records, most
            # boards this station's own, random nibbles
            stations(m, run, rnd, node, poi)
            # (23.18.7, AMENDED) THE GUARANTEED MEETING's board arm: most
            # boards with it HERE (C0h | node) at this station, some at
            # another station or node, pending or an encounter's; the card
            # a meeting's (or any); the pilots met nobody, the encounter
            # ones, one mission's, all
            both = G.PG_USED | G.PG_BOARD
            run.pguar = rnd.choice((both | node, both | node, both | ((node + 1) & 31),
                                    G.PG_USED | node, 3, 0))
            run.pgsel = rnd.choice((4, 5, 4, 5, rnd.randrange(8))) | \
                (poi if rnd.random() < 0.8 else rnd.randrange(16)) << 3
            run.pmeet = rnd.choice((0, 0x0E, 0x10, 0x20, 0x3E))
            m.poke(RUN + K["RRRN_PGUAR"], [run.pguar, run.pgsel])
            m.poke(RUN + K["RRRN_PMEET"], [run.pmeet])
            gu = run.pg_header(node, poi)
            m.poke(RUN + K["RRRN_NODE"], [node])
            m.poke(RUN + K["RRRN_JUMPS"], struct.pack("<H", jumps))
            put(m, "st_tsid", [poi])
            put(m, "st_sfac", [sfac])
            put(m, "st_svc", [K["RRSS_JFUEL"] if dry else 0])
            put(m, "st_tspk", [K["RRTS_STN"]])
            put(m, "st_bok", [0, 0xFF])
            m.near("st_bget")
            c = dict(set=3, here=node, jumps=jumps, poi=poi, sfac=sfac, dry=dry)
            want = run.board_of(c)
            nn = m.mine("st_bn", 1)[0]
            got = []
            for r in range(nn):
                b = m.mine("st_bo", 24)[8 * r:8 * r + 8]
                pay, v1 = struct.unpack("<HH", b[1:5])
                got.append(dict(hdr=b[0], pay=pay, v1=v1, tnode=b[5], back=bool(b[6]), ord=b[7]))
            rows = [m.mine("st_brow", 72)[24 * r:24 * r + 24].split(b"\0")[0].decode("latin-1")
                    for r in range(nn)]
            wk = [{k: o[k] for k in ("hdr", "pay", "v1", "tnode", "back", "ord")} for o in want]
            # (24.9.2) {D1}..{D3}: where each offer goes, before it is taken
            dest = []
            for r in range(3):
                m.mu.reg_write(UC_X86_REG_DI, 0x1234)  # (st_texp's cell: kept)
                m.near("st_ttok", ax=__import__("rrtalk").T_D1 + r)
                if m.mu.reg_read(UC_X86_REG_DI) != 0x1234:
                    bad.append("{D%d}: st_ttok moved DI (st_texp's cell)" % (r + 1))
                    return bad, n, nb, taken, nhi
                si = m.mu.reg_read(UC_X86_REG_SI)
                dest.append(bytes(m.mu.mem_read((I.MOD << 4) + si, 24)).split(b"\0")[0]
                            .decode("latin-1"))
            wd = c["board_dest"] + ["-"] * (3 - len(want))
            nd_ += len(want) - sum(o["tnode"] == node for o in want)
            if dest != wd:
                bad.append("%04X node %d jumps %d: {D1}..{D3} guest %r rrmsn %r"
                           % (gs, node, jumps, dest, wd))
                return bad, n, nb, taken, nhi
            n += 1
            nb += len(want)
            n3 += len(want) == 3
            npg_[0] += gu is not None and any(o["hdr"] == gu for o in want)
            nhi += sum(o["hdr"] >= 128 for o in want)
            if got != wk or rows != c["board_rows"]:
                bad.append("%04X node %d poi %d fac %d dry %d jumps %d: guest %r %r rrmsn %r %r"
                           % (gs, node, poi, sfac, dry, jumps, got, rows, wk, c["board_rows"]))
                return bad, n, nb, taken, nhi
            if not want:
                continue
            nn = rnd.randrange(1, len(want) + 1)
            m.poke(echk, b"\x11\x22\x33\x44\x55\x66")
            run.act(c, "board", [nn])
            m.mu.reg_write(UC_X86_REG_BX, nn)
            m.near("st_tbrd")
            hdr = run.header(want[nn - 1]["hdr"])
            v0, v1 = struct.unpack("<HH", m.mine("st_tv0", 2) + m.mine("st_tv1", 2))
            if (m.mine("st_bk", 1)[0] != nn - 1 or [v0, v1] != c["v"]
                    or m.mine("st_tgoto", 1)[0] != hdr["node"]
                    or not m.mine("st_tspk", 1)[0] & K["RRTS_ENC"]
                    or m.st(echk, 6) == b"\x11\x22\x33\x44\x55\x66"):
                bad.append("%04X board %d: st_bk %d, V %d %d (%r), goto %d (%d), the chunk %s"
                           % (gs, nn, m.mine("st_bk", 1)[0], v0, v1, c["v"],
                              m.mine("st_tgoto", 1)[0], hdr["node"], m.st(echk, 6).hex()))
                return bad, n, nb, taken, nhi
            if run.cond(c, "canmsn", [0]):
                run.act(c, "mission", [0])
                m.mu.reg_write(UC_X86_REG_BX, 0)
                m.near("st_tmsn")
                taken += 1
                if m.st(MLOG, 80) != bytes(run.m) or stn_bad(m, run):
                    bad.append("%04X mission 0: guest %s rrmsn %s, %s" % (
                        gs, m.st(MLOG, 70).hex(), bytes(run.m)[:70].hex(), stn_bad(m, run)))
                    return bad, n, nb, taken, nhi
            put(m, "st_tmst", [1])
            m.near("st_tmend")
            if m.st(echk, 6) != b"\x11\x22\x33\x44\x55\x66":
                bad.append("%04X: the talk's end left NAV's chunk %s" % (gs, m.st(echk, 6).hex()))
                return bad, n, nb, taken, nhi
    if not n3:                                  # (the groups need a full board)
        bad.append("no board of three rows: the groups went untested")
    if not nd_:                                 # (24.9.2: a destination elsewhere)
        bad.append("no offer to another system: {Dn}'s name and jumps went untested")
    if not ncap_[0]:                            # (24.9.4: a station under the cap)
        bad.append("no board under THE SYSTEM'S CAP: the cap went untested")
    if not nhi:                                 # (23.19.9: a full byte's index)
        bad.append("no offer of a header at pool index 128 or past it: the board's "
                   "index byte went untested")
    return bad, n, nb, taken, nhi


def deskonce(m, seeds, rnd, n=150):
    """(24.6 DOCK, the owner 2026-12-13: PRICE OF SALT's desk replayed for
    ever - NOT YET's `dock` re-entered the dock, and the dock opened the step's
    talk again) STN's st_mdock is rrmsn.Run.dock_talk over random logs, nodes,
    POIs and FIRED bits, at a FRESH dock ([st_mfr] MLS_FIRED, st_tdock's) and
    not: the first RESOLVED DOCK step here, NOT FIRED unless the dock is fresh
    - marked FIRED, RRSL_MSN its slot + 1, [st_mfr] cleared; none, CF=0 and
    nothing moved -> (bad, cases, opened, skipped as FIRED)"""
    bad, cases, nop, nsk = [], 0, 0, 0
    msn_at = (I.SCENE << 4) + K["RRSL"] + K["RRSL_MSN"]
    m.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"]])
    put(m, "st_tnk", [0])
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        hs = [pi for pi in run.headers() if run.header(pi)["steps"] >= 1]
        docks = [(pi, s) for pi in hs for s in range(1, run.header(pi)["steps"] + 1)
                 if run.step(pi, s)["kind"] == M.MS_DOCK]
        others = [(pi, s) for pi in hs for s in range(1, run.header(pi)["steps"] + 1)
                  if run.step(pi, s)["kind"] != M.MS_DOCK]
        for _ in range(n):
            run.m[:] = bytes(M.MSN_BYTES)
            node, poi = rnd.randrange(len(g["nodes"])), rnd.randrange(8)
            for k in rnd.sample(range(M.LOG_N), rnd.randrange(1, 4)):
                pi, st = rnd.choice(docks if rnd.random() < 0.7 else others)
                b = k * M.ML_SIZE
                run.m[b + M.ML_SET] = run.pool[pi]["set"]
                run.m[b + M.ML_HDR] = pi
                run.m[b + M.ML_STATE] = st | (M.MLS_RES if rnd.random() < 0.85 else 0) \
                    | (M.MLS_FIRED if rnd.random() < 0.5 else 0)
                run.m[b + M.ML_TNODE] = node if rnd.random() < 0.8 else (node + 1) % len(g["nodes"])
                run.m[b + M.ML_TPOI] = rnd.choice((0xFF, poi, poi, (poi + 3) % 8))
            fresh = rnd.random() < 0.3
            m.poke(MLOG, bytes(run.m))
            m.poke(RUN + K["RRRN_NODE"], [node])
            put(m, "st_spoi", [poi])
            put(m, "st_mfr", [M.MLS_FIRED if fresh else 0])
            m.mu.mem_write(msn_at, b"\0")
            nsk += not fresh and any(
                M.active(run.m, k) and M.entry(run.m, k)["state"] & M.MLS_FIRED
                and M.entry(run.m, k)["state"] & M.MLS_RES
                and M.entry(run.m, k)["tnode"] == node and M.entry(run.m, k)["tpoi"] in (0xFF, poi)
                and run.step(M.entry(run.m, k)["hdr"], M.entry(run.m, k)["step"])["kind"] == M.MS_DOCK
                for k in range(M.LOG_N))
            want = run.dock_talk(node, poi, fresh)
            _, cf = m.near("st_mdock")
            got = (bool(cf), m.st(MLOG, len(run.m)), bytes(m.mu.mem_read(msn_at, 1))[0],
                   m.mine("st_mfr", 1)[0] if "st_mfr" in m.L else
                   m.mu.mem_read((I.MOD << 4) + _addr(m, "st_mfr"), 1)[0])
            exp = (want is not None, bytes(run.m), 0 if want is None else want + 1,
                   0 if want is not None or not fresh else M.MLS_FIRED)
            if got != exp:
                bad.append("%04X node %d poi %d fresh %d: guest (CF, RRSL_MSN, st_mfr) %r "
                           "rrmsn %r, the log %s (rrmsn %s)"
                           % (gs, node, poi, fresh, (got[0],) + got[2:], (exp[0],) + exp[2:],
                              got[1][:40].hex(), exp[1][:40].hex()))
                return bad, cases, nop, nsk
            cases += 1
            nop += want is not None
    return bad, cases, nop, nsk


def leaveopen(tlk, nav, seeds):
    """(24.11.1, the owner 2026-12-13: "You can't make room before you
    choose") NO ROOM, LEAVE IT's `mstep open`: a MISSION SITE step FIRED at
    its live SK_MSN POI asks nothing of NAV's ne_entry (the pickup spent);
    STN's st_tmstep with 0FEh is Run.act's - the same step and place, FIRED
    clear, an mstep taken so st_tmend fails nothing (Run.talk_end) - and
    that log, back in NAV, fires the step again at the same POI when the
    ship comes back -> (bad, cases)"""
    from unicorn.x86_const import UC_X86_REG_BX
    S = M.rrsite()
    bad, n = [], 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(tlk, gs)
        setup(nav, gs)
        tlk.near("ms_ram")
        pi = next(pi for pi in run.headers() if run.step(pi, 1)["mflags"] & M.MF_SITE)
        nd = g["home"]
        nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
        nav.poke(RUN + K["RRRN_NODE"], [nd])
        rec = bytearray(S.append(nav.st(SYS, 512), S.K_MSN, 0x82, g["nodes"][nd]["faction"], 0x1236))
        poi = rec[3] - 1
        nav.poke(SYS, bytes(rec))
        nav.poke(SITES + 32 + 2 * S.RT_BYTES, bytes([nd, S.K_MSN | S.ST_VISITED << 6,
                                                     g["nodes"][nd]["faction"], 0, 0, 0]))
        nav.poke(VMAP_ + 2 * nd, struct.pack("<H", 1 << poi))      # (BEEN AT, as it was)
        blk = M.new_block()
        blk[M.ML_SET], blk[M.ML_HDR] = run.pool[pi]["set"], pi
        blk[M.ML_STATE] = 1 | M.MLS_SITE | M.MLS_RES | M.MLS_FIRED
        blk[M.ML_TNODE], blk[M.ML_TPOI], blk[M.ML_GNODE] = nd, 2, nd
        struct.pack_into("<H", blk, M.O_PKEY, enc_pkey())

        def arrive(log):
            nav.poke(MLOG, log)
            nav.poke(NE + 38, [0x77])                               # NE_MPEND
            nav.mu.reg_write(UC_X86_REG_BX, poi)
            nav.near("ne_entry", ax=0, ds_state=True)
            return nav.st(NE + 38, 1)[0]
        if arrive(bytes(blk)) != 0xFF:
            bad.append("%04X: a FIRED step fired again" % gs)
            return bad, n
        tlk.poke(MLOG, bytes(blk))
        put(tlk, "st_tmk", [0])
        put(tlk, "st_tmst", [0])
        tlk.mu.reg_write(UC_X86_REG_BX, 0xFE)
        tlk.near("st_tmstep")
        run.m[:] = bytes(blk)
        run.talk_slot = 0
        c = dict(here=nd)
        run.act(c, "mstep", [0xFE])
        tlk.near("st_tmend")
        run.talk_end(c)
        log = tlk.st(MLOG, len(blk))
        n += 1
        if log != bytes(run.m) or not M.active(run.m, 0):
            bad.append("%04X: mstep open - guest %s rrmsn %s" % (gs, log[:12].hex(),
                                                                bytes(run.m)[:12].hex()))
            return bad, n
        if arrive(log) != 0:
            bad.append("%04X: the step left open does not fire again at POI %d (NE_MPEND %02X)"
                       % (gs, poi, nav.st(NE + 38, 1)[0]))
            return bad, n
    return bad, n


def surfmenu(m):
    """(24.9.3; the owner 2026-12-12: "planets shouldn't have news or
    missions") STN's MISSIONS row (st_ent) live in a run at a station and
    GREYED at a settlement's SURFACE MARKET (st_surf) and the tanker, as
    rrship.stn_entry with surface_rec's `surface` -> bad"""
    import rrship as RS
    bad = []
    m.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"]])
    for surf, tnk in ((0, 0), (1, 0), (0, 1)):
        put(m, "st_surf", [surf])
        put(m, "st_tnk", [tnk])
        m.near("st_ent", ax=RS.M_MISSIONS)
        ok = m.mine("st_eok", 1)[0] if "st_eok" in m.L else \
            m.mu.mem_read((I.MOD << 4) + _addr(m, "st_eok"), 1)[0]
        want = RS.stn_entry(dict(run=True, ship=RS.ship_fresh(RS.WREN), credits=0),
                            dict(svc=0, surface=bool(surf), tanker=bool(tnk)), RS.M_MISSIONS)[0]
        if bool(ok) != want:
            bad.append("surface %d tanker %d: MISSIONS %s, rrship %s" % (surf, tnk, ok, want))
    return bad


STNS = RUN + K["RRRN_STNS"]
BMASK = RUN + K["RRRN_BMASK"]


def stations(m, run, rnd, node, poi, full=False):
    """(24.9.1) the run's station records and their TAKEN ROWS, random, into
    the guest and the model alike: some other places' records (full: all
    36, so a new record ROTATES one out), most often this station's own,
    every nibble random (bits 0-2)"""
    import rrship as RS
    tbl = bytes(RS.STNREC_BYTES)
    for _ in range(RS.STNREC_N if full else rnd.randrange(5)):
        n_, p_ = rnd.randrange(32), rnd.randrange(16)
        if full and (n_, p_) == (node, poi):
            continue
        tbl = RS.stnrec_put(tbl, n_, p_, sold=rnd.randrange(3))
    if not full and rnd.random() < 0.7:
        tbl = RS.stnrec_put(tbl, node, poi)
    bm = bytearray(rnd.randrange(8) | rnd.randrange(8) << 4 for _ in range(RS.BMASK_BYTES))
    run.stns, run.bmask = tbl, bm
    m.poke(STNS, tbl)
    m.poke(BMASK, bytes(bm))


def stn_bad(m, run):
    """the guest's station records and taken rows against the model's: '' or
    what differs"""
    t, b = m.st(STNS, 72), m.st(BMASK, 18)
    if t != bytes(run.stns) or b != bytes(run.bmask):
        return "records %s / %s, taken rows %s / %s" % (t.hex(), bytes(run.stns).hex(),
                                                        b.hex(), bytes(run.bmask).hex())
    return ""


def owner_case(draw, take, rnd, node, poi, poi2, j0):
    """(24.9.1, the owner 2026-12-12: "If a station rolls up 3 missions, then
    they take 1 and do it - when they come back it should have 2, not 3 like
    before, and for sure not let them repeat the same mission over and over.
    I don't want 'one mission per system' though.") draw(poi, jumps) -> the
    board's headers; take(poi, jumps, n) takes offer n and ends it DONE at
    once. A board of three: each offer taken and done in turn, coming back a
    random number of lanes later each time - the board is the first one
    less what was taken, in its order, never a taken one again, till none
    is left; another station of the system, drawn in the same visit and
    after, offers its own board unchanged -> what is wrong, or None"""
    b0 = draw(poi, j0)
    other = draw(poi2, j0)
    left, j = list(b0), j0
    while left:
        k = rnd.randrange(len(left))
        gone = left.pop(k)
        take(poi, j, k + 1)
        o1 = draw(poi2, j)
        if o1 != other:
            return ("node %d: header %d taken at POI %d, POI %d's board %r in the same visit, "
                    "%r before - a system lock" % (node, gone, poi, poi2, o1, other))
        j += rnd.randrange(1, 40)
        b1 = draw(poi, j)
        if b1 != left:
            return ("node %d POI %d: board %r, header %d taken and done, back %d lanes later: "
                    "%r, wanted %r" % (node, poi, b0, gone, j - j0, b1, left))
        if draw(poi2, j) != other:
            return "node %d: POI %d's board moved when POI %d's was taken" % (node, poi2, poi)
    return None


def farm(m, seeds, rnd, model=None):
    """(24.9.1; the owner's correction, 2026-12-12) A BOARD ROLLED ONCE: at a
    station of a three-offer board, owner_case - every offer taken and done
    in turn - on the GUEST (st_bget, st_tbrd, st_tmsn, ms_end; each board
    also Run.board's and the records and taken rows rrmsn's), or (model) on
    a model alone (its red arms: the old draw keyed by RRRN_JUMPS, the old
    system lock). Then, on the guest, a take at a station with no record
    and all 36 in use - NAV's sr_make ROTATES the oldest out, its taken-rows
    nibble with it, the nibbles after moved down (rrship.stnrec_put's masks).
    -> bad, three-offer boards worked through, rotations"""
    from unicorn.x86_const import UC_X86_REG_BX
    bad, n, nrot = [], 0, 0
    for lab in ("st_tv0", "st_tv1", "st_tspk", "st_tsid", "st_sfac", "st_svc"):
        _addr(m, lab)
    for gs in seeds:
        g, run = setup(m, gs, True)
        if model is not None:
            run = model(run)
        m.near("ms_ram")
        for _ in range(12):
            run.m[:] = bytes(M.MSN_BYTES)
            m.poke(MLOG, bytes(run.m))
            node = rnd.randrange(len(g["nodes"]))
            poi = rnd.randrange(12)
            poi2 = (poi + 1 + rnd.randrange(11)) % 12
            run.stns, run.bmask = bytes(72), bytearray(18)
            m.poke(STNS, bytes(72))
            m.poke(BMASK, bytes(18))
            why = []

            def board(p, j):
                c = dict(set=3, here=node, jumps=j, poi=p, sfac=0, dry=False)
                if model is not None:
                    return c, run.board_of(c)
                m.poke(RUN + K["RRRN_NODE"], [node])
                m.poke(RUN + K["RRRN_JUMPS"], struct.pack("<H", j))
                put(m, "st_tsid", [p])
                put(m, "st_sfac", [0])
                put(m, "st_svc", [0])
                put(m, "st_tspk", [K["RRTS_STN"]])
                put(m, "st_bok", [0, 0xFF])
                m.near("st_bget")
                want = run.board_of(c)
                got = [m.mine("st_bo", 24)[8 * r] for r in range(m.mine("st_bn", 1)[0])]
                if got != [o["hdr"] for o in want] and not why:
                    why.append("%04X node %d POI %d jumps %d: st_bget %r, Run.board %r"
                               % (gs, node, p, j, got, [o["hdr"] for o in want]))
                return c, want

            def draw(p, j):
                return [o["hdr"] for o in board(p, j)[1]]

            def take(p, j, nn):
                c, want = board(p, j)
                run.act(c, "board", [nn])
                if model is None:
                    m.mu.reg_write(UC_X86_REG_BX, nn)
                    m.near("st_tbrd")
                if not run.cond(c, "canmsn", [0]):
                    why.append("%04X: canmsn 0 refused (%s)" % (gs, c.get("msn_why")))
                    return
                run.act(c, "mission", [0])
                slot = run.talk_slot
                run.end(slot, M.DONE)               # (done at once, no lane)
                if model is None:
                    m.mu.reg_write(UC_X86_REG_BX, 0)
                    m.near("st_tmsn")
                    m.near("ms_end", ax=slot)       # (AH 0: MSX_DONE)
                    if (m.st(MLOG, 80) != bytes(run.m) or stn_bad(m, run)) and not why:
                        why.append("%04X: taken and DONE: the log %s / %s, %s" % (
                            gs, m.st(MLOG, 70).hex(), bytes(run.m)[:70].hex(), stn_bad(m, run)))
            j0 = rnd.randrange(400)
            if len(draw(poi, j0)) < 3 or not draw(poi2, j0):
                continue
            w = owner_case(draw, take, rnd, node, poi, poi2, j0)
            if why or w:
                bad.append("%04X %s" % (gs, why[0] if why else w))
                return bad, n, nrot
            n += 1
            if model is not None:
                continue
            # (19.18.10's rotation) all 36 records in use, a take at a
            # station with none: the oldest with nothing sold dropped, its
            # nibble with it
            stations(m, run, rnd, node, poi, full=True)
            run.m[:] = bytes(M.MSN_BYTES)
            m.poke(MLOG, bytes(run.m))
            b = draw(poi, j0)
            if b:
                take(poi, j0, 1 + rnd.randrange(len(b)))
                nrot += 1
                if why:
                    bad.append("%04X rotation: %s" % (gs, why[0]))
                    return bad, n, nrot
    return bad, n, nrot


class OldJumps:
    """RED: the board keyed by RRRN_JUMPS (24.9's draw before the owner's
    correction), the taken rows as now"""
    def __init__(self, run):
        self.__dict__["r"] = run

    def __getattr__(self, a):
        return getattr(self.r, a)

    def __setattr__(self, a, v):
        setattr(self.r, a, v)

    def board_of(self, c):
        keep = M.w_board
        M.w_board = lambda n_, p_, r: ((n_ << 8 | p_) ^ (c["jumps"] << 3) ^ r) & 0xFFFF
        try:
            return self.r.board_of(c)
        finally:
            M.w_board = keep


class OldLock(OldJumps):
    """RED: 24.9.1 as first built - one board mission a system a visit
    (RRRN_BTAKE), the draw keyed by RRRN_JUMPS, no taken rows"""
    def __init__(self, run):
        super().__init__(run)
        self.__dict__["lock"] = None

    def board_of(self, c):
        self.r.bmask[:] = bytes(len(self.r.bmask))
        if self.lock == c["jumps"] + 1:
            c["board"] = []
            return []
        return OldJumps.board_of(self, c)

    def act(self, c, name, vals):
        self.r.act(c, name, vals)
        if name == "mission" and vals[0] == 0:
            self.__dict__["lock"] = c["jumps"] + 1

    def cond(self, c, name, vals):
        return self.r.cond(c, name, vals)


def twotargets(m, nav, seeds, rnd):
    """(24.4.4.1; the owner 2026-12-12: "Took two in-system missions at the
    same station and both were targeting the same POI") in-system missions
    accepted one after another at HERE's node into the log (STN's ms_accept:
    ms_put, ms_res with ms_tkn) - each entry against the model's, which
    resolves each step past the POIs the others already target; then NAV's
    ne_mhere on an unresolved one beside them (ne_tkn) against
    rrmsn.resolve with rrmsn.taken -> bad, accepts, distinct-target gains"""
    bad, n, gain = [], 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(m, gs)
        setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        m.near("ms_ram")
        for nd in rnd.sample(range(len(g["nodes"])), min(6, len(g["nodes"]))):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
            rec = bytearray(nav.st(SYS, 512))
            m.poke(SYS, bytes(rec))
            nav.poke(RUN + K["RRRN_NODE"], [nd])
            m.poke(RUN + K["RRRN_NODE"], [nd])
            vis = rnd.randrange(65536) & rnd.randrange(65536)
            m.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
            run.rec, run.here, run.vis = rec, nd, vis
            run.m[:] = M.new_block()
            m.poke(MLOG, bytes(run.m))
            run.sites[32:] = bytes(48)
            m.poke(SITES + 32, bytes(48))
            hs = [pi for pi in run.headers() if not run.step(pi, 1)["mflags"] & M.MF_SITE
                  and run.step(pi, 1)["kind"] != M.MS_DOCK]
            rnd.shuffle(hs)
            tg = []
            for pi in hs:
                if M.free_slot(run.m) is None or M.free_slot(run.m) >= 4:
                    break                       # (two slots left: NAV's below)
                w = rnd.randrange(65536)
                o = run.offer(pi, nd, 0, w, g["nodes"][nd]["tier"])
                if o is None or o["tnode"] != nd:
                    continue
                offer(m, run, gs, pi, nd, w)
                k = M.free_slot(run.m)
                run.accept(o, nd, 0xFF)
                put(m, "ms_gpoi", [0xFF])
                m.near("ms_accept", ax=k)
                n += 1
                if m.st(MLOG, M.MSN_BYTES) != bytes(run.m):
                    bad.append("%04X node %d header %d slot %d: guest %s rrmsn %s" % (
                        gs, nd, pi, k, m.st(MLOG, 70).hex(), bytes(run.m)[:70].hex()))
                    return bad, n, gain
                e = M.entry(run.m, k)
                st = run.step(pi, 1)
                plain = M.resolve(o["ord"], st["places"], M.poi_classes(rec), vis)
                gain += e["tpoi"] != plain and plain in tg
                tg.append(e["tpoi"])
            # NAV: one more, unresolved, beside them
            k = M.free_slot(run.m)
            if k is None or not tg:
                continue
            j = next(kk for kk in range(M.PLAYER_N) if M.active(run.m, kk))
            b, bj = k * M.ML_SIZE, j * M.ML_SIZE
            run.m[b:b + M.ML_SIZE] = run.m[bj:bj + M.ML_SIZE]
            run.m[b + M.ML_STATE] &= ~(M.MLS_RES | M.MLS_ANY | M.MLS_SITE) & 0xFF
            st = run.step(run.m[b + M.ML_HDR], run.m[b + M.ML_STATE] & M.MLS_STEP)
            tk = M.taken(run.m, nd, k)          # (an ordinal the old rule sends to a
            hit = [o_ for o_ in range(16)       # POI another entry targets)
                   if tk >> (M.resolve(o_, st["places"], M.poi_classes(rec), vis) or 0) & 1]
            run.m[b + M.ML_TPOI] = hit[0] if hit else rnd.randrange(16)
            struct.pack_into("<H", run.m, M.O_PKEY, enc_pkey())
            nav.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
            nav.poke(SYS, bytes(rec))
            nav.poke(MLOG, bytes(run.m))
            want = bytearray(run.m)
            st = run.step(want[b + M.ML_HDR], want[b + M.ML_STATE] & M.MLS_STEP)
            want[b + M.ML_TPOI] = M.resolve(want[b + M.ML_TPOI], st["places"], M.poi_classes(rec),
                                            vis, M.taken(want, nd, k))
            want[b + M.ML_STATE] |= M.MLS_RES
            nav.near("ne_mhere", ds_state=True)
            if nav.st(MLOG, len(want)) != bytes(want):
                bad.append("%04X node %d: NAV's ne_mhere beside %r: guest %s want %s" % (
                    gs, nd, tg, nav.st(MLOG, 70).hex(), bytes(want)[:70].hex()))
                return bad, n, gain
            gain += bool(hit) and want[b + M.ML_TPOI] not in tg
    return bad, n, gain


def atpoi(m, nav, seeds, rnd):
    """(24.4.4.2; the owner 2026-12-20: "sometimes it will pick the same spot
    I'm already at ... one mission picked the same planet 3 times in a row")
    a step placed at HERE's node while the player is AT one of its POIs (NAV's
    HERE, FNV_HERE): STN's ms_accept (ms_res, ms_tkn) and NAV's ne_mhere
    (ne_mres, ne_tkn) each resolve it past that POI, against the model
    (Run.at, rrmsn.taken's `at`) - on ordinals the old rule sends to HERE's
    own POI. -> bad, placements, sent away from HERE (each one the old rule
    put on the player)"""
    bad, n, away = [], 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(m, gs)
        setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        m.near("ms_ram")
        for nd in rnd.sample(range(len(g["nodes"])), min(6, len(g["nodes"]))):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
            rec = bytearray(nav.st(SYS, 512))
            if rec[3] < 2:
                continue
            m.poke(SYS, bytes(rec))
            nav.poke(RUN + K["RRRN_NODE"], [nd])
            m.poke(RUN + K["RRRN_NODE"], [nd])
            vis = rnd.randrange(65536) & rnd.randrange(65536)
            m.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
            cls = M.poi_classes(rec)
            hs = [pi for pi in run.headers() if not run.step(pi, 1)["mflags"] & M.MF_SITE
                  and run.step(pi, 1)["kind"] != M.MS_DOCK]
            rnd.shuffle(hs)
            for pi in hs[:8]:
                st = run.step(pi, 1)
                o = None
                for _ in range(64):             # (an ordinal the old rule sends
                    w = rnd.randrange(65536)    # to some POI: the player put AT it)
                    o = run.offer(pi, nd, 0, w, g["nodes"][nd]["tier"])
                    if o is not None and o["tnode"] == nd:
                        break
                    o = None
                if o is None:
                    continue
                here = M.resolve(o["ord"], st["places"], cls, vis)
                m.poke(HERE_, [here])
                nav.poke(HERE_, [here])
                run.rec, run.here, run.vis, run.at = rec, nd, vis, here
                run.m[:] = M.new_block()
                m.poke(MLOG, bytes(run.m))
                run.sites[32:] = bytes(48)
                m.poke(SITES + 32, bytes(48))
                offer(m, run, gs, pi, nd, w)
                k = M.free_slot(run.m)
                run.accept(o, nd, 0xFF)
                put(m, "ms_gpoi", [0xFF])
                m.near("ms_accept", ax=k)
                n += 1
                e = M.entry(run.m, k)
                if m.st(MLOG, M.MSN_BYTES) != bytes(run.m) or e["tpoi"] == here:
                    bad.append("%04X node %d header %d HERE %d: STN guest %s rrmsn %s" % (
                        gs, nd, pi, here, m.st(MLOG, 20).hex(), bytes(run.m)[:20].hex()))
                    return bad, n, away
                away += 1
                # NAV: the same step unresolved, its ordinal the old rule's HERE
                b = k * M.ML_SIZE
                run.m[b + M.ML_STATE] &= ~(M.MLS_RES | M.MLS_ANY | M.MLS_SITE) & 0xFF
                run.m[b + M.ML_TPOI] = o["ord"]
                struct.pack_into("<H", run.m, M.O_PKEY, enc_pkey())
                nav.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
                nav.poke(SYS, bytes(rec))
                nav.poke(MLOG, bytes(run.m))
                want = bytearray(run.m)
                want[b + M.ML_TPOI] = M.resolve(o["ord"], st["places"], cls, vis,
                                                M.taken(want, nd, k, here))
                want[b + M.ML_STATE] |= M.MLS_RES
                nav.near("ne_mhere", ds_state=True)
                n += 1
                if nav.st(MLOG, len(want)) != bytes(want) or want[b + M.ML_TPOI] == here:
                    bad.append("%04X node %d header %d HERE %d: NAV's ne_mhere guest %s want %s"
                               % (gs, nd, pi, here, nav.st(MLOG, 20).hex(), bytes(want)[:20].hex()))
                    return bad, n, away
                away += 1
        run.at = None
    return bad, n, away


def audit(m, nav, seeds):
    """(24.4.5; the owner's report 2026-12-12: THE AUDIT TRAIL at STEP 3 OF
    4 read "GO TO TELIS ... HERE", no `!`, no new site) an IN-SYSTEM chain
    SITE -> MEETS -> SITE -> DOCK taken at HERE's node, step 1's site
    appended to HERE's record (as NAV's .show does) - then steps 2 and 3 put
    by STN's ms_adv, against the model: step 1's site HELD (HERE has its
    POI), step 3 a NEW site on a free record; and with HERE's record FULL
    (16 POIs: a generated BEACON and the held one fill the room 22.3 keeps)
    step 3 no site - its POI could never be appended - but a plain ordinal
    RESOLVED to a real POI (the `!`). -> bad, normal cases, full cases"""
    import rrsite as SI
    bad, n, nf = [], 0, 0
    for gs in seeds:
        g, run = setup(m, gs)
        setup(nav, gs)
        pis = [pi for pi in run.headers() if run.pool[pi].get("name") == "THE AUDIT TRAIL"]
        if not pis:
            continue
        pi = pis[0]
        m.near("ms_ram")
        for nd in range(len(g["nodes"])):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
            rec0 = bytearray(nav.st(SYS, 512))
            for full in (False, True):
                rec = bytearray(rec0)
                run.rec, run.here, run.vis = rec, nd, 0
                m.poke(SYS, bytes(rec))
                m.poke(RUN + K["RRRN_NODE"], [nd])
                m.poke(VMAP_ + 2 * nd, bytes(2))
                run.m[:] = M.new_block()
                m.poke(MLOG, bytes(run.m))
                run.sites[32:] = bytes(48)
                m.poke(SITES + 32, bytes(48))
                o = run.offer(pi, nd, 0, 1234, g["nodes"][nd]["tier"])
                if o is None or o["tnode"] != nd:
                    break
                offer(m, run, gs, pi, nd, 1234)
                k = M.free_slot(run.m)
                run.accept(o, nd, 0xFF)
                put(m, "ms_gpoi", [0xFF])
                m.near("ms_accept", ax=k)
                e = M.entry(run.m, k)
                r = e["tpoi"] & 7
                a = SI.GEN_BYTES + r * SI.RT_BYTES
                _n, _ks, fac, _p, seed = struct.unpack_from("<BBBBH", run.sites, a)
                rec = bytearray(SI.append(bytes(rec), SI.K_MSN, SI.SITE_RUNTIME | r, fac, seed))
                if full:                # (the room filled: POI 1 again to 16)
                    while rec[3] < 16:
                        o_ = 16 + 16 * rec[3]
                        rec[o_:o_ + 16] = rec[32:48]
                        rec[3] += 1
                run.rec = rec
                m.poke(SYS, bytes(rec))
                for st in (2, 3):
                    run.advance(k, st)
                    m.mu.reg_write(UC_X86_REG_CX, st)
                    m.near("ms_adv", ax=k)
                got, want = m.st(MLOG + k * M.ML_SIZE, M.ML_SIZE), bytes(run.m[k * M.ML_SIZE:(k + 1) * M.ML_SIZE])
                sg, sw = m.st(SITES, SITES_N), bytes(run.sites)
                e3 = M.entry(run.m, k)
                ok = (e3["state"] & M.MLS_RES and bool(e3["state"] & M.MLS_SITE) != full
                      and (not full or e3["tpoi"] < rec[3]))
                if got != want or sg != sw or not ok:
                    bad.append("%04X node %d full %d: step 3 guest %s rrmsn %s, sites guest %s "
                               "rrmsn %s" % (gs, nd, full, got.hex(), want.hex(), sg[32:].hex(),
                                             sw[32:].hex()))
                    return bad, n, nf
                n += not full
                nf += full
            if n >= 6:
                break
    return bad, n, nf


def insystem(m, nav, seeds, rnd, red=False):
    """(24.4.4, 24.9, 24.11; the owner, 2026-12-11: "instead of 'it's near
    <system>' can it say 'it's near <poi>'?") IN-SYSTEM {PLACE}: real systems
    (NAV's generator) in HERE's record on random WHERE YOU HAVE BEEN bits,
    random stations' boards - `board N` (st_tbrd) names step 1's place as
    Run.offer_place (an in-system step its POI, resolved NOW by ms_res; a
    DOCK the giver's station; another node's the node), `mission 0`
    (st_tmsn) writes the step RESOLVED to that same POI (the log Run.act's)
    and names it again (st_tmpl), so the offer and the log agree by
    construction - and NAV's ne_mhere then finds nothing to do. -> bad,
    named, POIs named"""
    from unicorn.x86_const import UC_X86_REG_BX
    bad, n, np_, ns = [], 0, 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for lab in ("st_tv0", "st_tsid", "st_sfac", "st_svc", "st_tspk"):
        _addr(m, lab)
    for gs in seeds:
        g, run = setup(m, gs, True)
        setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        m.near("ms_ram")
        for nd in rnd.sample(range(len(g["nodes"])), min(8, len(g["nodes"]))):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
            rec = nav.st(SYS, 512)
            m.poke(SYS, rec)
            run.rec, run.here = bytearray(rec), nd
            for _ in range(8):
                vis = rnd.randrange(65536) & rnd.randrange(65536)
                run.vis = vis
                m.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
                run.m[:] = M.new_block()
                m.poke(MLOG, bytes(run.m))
                run.stns, run.bmask = bytes(72), bytearray(18)   # (24.9.1: none taken)
                m.poke(STNS, bytes(72))
                m.poke(BMASK, bytes(18))
                run.sites[32:] = bytes(48)          # (24.4.5: a record for a SITE)
                m.poke(SITES + 32, bytes(48))
                poi, sfac, jumps = rnd.randrange(rec[3]), rnd.randrange(7), rnd.randrange(400)
                m.poke(RUN + K["RRRN_NODE"], [nd])
                m.poke(RUN + K["RRRN_JUMPS"], struct.pack("<H", jumps))
                put(m, "st_tsid", [poi])
                put(m, "st_sfac", [sfac])
                put(m, "st_svc", [0])
                put(m, "st_tspk", [K["RRTS_STN"]])
                put(m, "st_bok", [0, 0xFF])
                m.near("st_bget")
                c = dict(set=3, here=nd, jumps=jumps, poi=poi, sfac=sfac, dry=False)
                b = run.board_of(c)
                if not b:
                    continue
                ins = [i for i, o in enumerate(b) if o["tnode"] == nd]
                nn = 1 + (rnd.choice(ins) if ins else rnd.randrange(len(b)))
                run.act(c, "board", [nn])
                m.mu.reg_write(UC_X86_REG_BX, nn)
                m.near("st_tbrd")
                said = m.mine("in_place", 9).split(b"\0")[0].decode("latin-1")
                n += 1
                np_ += c["place"] != g["nodes"][b[nn - 1]["tnode"]]["name"]
                if said != c["place"]:
                    bad.append("%04X node %d board %d (header %d to node %d) visited %04X: "
                               "{PLACE} %r, rrmsn %r" % (gs, nd, nn, b[nn - 1]["hdr"],
                                                         b[nn - 1]["tnode"], vis, said, c["place"]))
                    return bad, n, np_, ns
                if red or not run.cond(c, "canmsn", [0]):
                    continue
                offered = c["place"]
                run.act(c, "mission", [0])
                m.mu.reg_write(UC_X86_REG_BX, 0)
                m.near("st_tmsn")
                said = m.mine("in_place", 9).split(b"\0")[0].decode("latin-1")
                log = m.st(MLOG, M.MSN_BYTES)
                nm = bytearray(run.m)
                struct.pack_into("<H", nm, M.O_PKEY, enc_pkey())    # (23.19.10)
                nav.poke(MLOG, bytes(nm))
                nav.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
                nav.poke(RUN + K["RRRN_NODE"], [nd])
                nav.poke(SYS, rec)
                nav.near("ne_mhere", ds_state=True)
                k0 = M.entry(run.m, 0)          # (a MISSION SITE's {PLACE}: its
                site = k0["state"] & M.MLS_SITE     # ANCHOR, offered and taken alike -
                if site:                            # 2026-12-12)
                    ns += 1
                    S = M.rrsite()
                    sd = struct.unpack_from("<H", run.sites, S.GEN_BYTES + (k0["tpoi"] & 7)
                                            * S.RT_BYTES + 4)[0]
                    if said != M.poi_name(rec, S.anchor_of(rec, S.K_MSN, sd)):
                        bad.append("%04X node %d: a MISSION SITE's {PLACE} %r, not its anchor"
                                   % (gs, nd, said))
                        return bad, n, np_, ns
                if log != bytes(run.m) or said != c["place"] or said != offered \
                        or nav.st(MLOG, len(nm)) != bytes(nm):
                    bad.append("%04X node %d mission 0: {PLACE} %r (offered %r, rrmsn %r), log "
                               "guest %s rrmsn %s, after ne_mhere %s" % (
                                   gs, nd, said, offered, c["place"], log[:20].hex(),
                                   bytes(run.m)[:20].hex(), nav.st(MLOG, 20).hex()))
                    return bad, n, np_, ns
    return bad, n, np_, ns


def gone(nav, seeds, rnd):
    """a FIRED KILL or GONE step's ship gone (NAV's ne_mgone): killed and
    not, against Run.ship_gone"""
    bad, n = [], 0
    for gs, gone_arm in [(x, False) for x in seeds] + [(seeds[0], True)]:
        g, run = setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        for pi in run.headers():
            h = run.header(pi)
            for s in range(1, h["steps"] + 1):
                if not run.step(pi, s)["mflags"] & (M.MF_KILL | M.MF_GONE):
                    continue
                if gone_arm:                    # (the second pass: KILL as GONE)
                    as_gone(nav, run, pi, s)
                for killed in (False, True):
                    node = rnd.randrange(len(g["nodes"]))
                    o = run.offer(pi, node, 0, rnd.randrange(65536), g["nodes"][node]["tier"])
                    if o is None:
                        continue
                    run.m[:] = M.new_block()
                    k = run.accept(o, node, 0xFF)
                    if s > 1:
                        run.advance(k, s)
                    run.m[k * M.ML_SIZE + M.ML_STATE] |= M.MLS_FIRED
                    nav.poke(MLOG, bytes(run.m))
                    nav.poke(RUN + K["RRRN_KILLS"], struct.pack("<H", 40 + killed))
                    nav.poke(NE + 28, struct.pack("<H", 40))            # NE_KILLS
                    nav.poke(NE, [3])                                   # NES_SHIP
                    nav.poke(NE + 27, [k])                              # NE_MSN
                    run.ship_gone(k, killed)
                    nav.near("ne_mgone", ds_state=True)
                    n += 1
                    if nav.st(MLOG, 80) != bytes(run.m) or nav.st(NE, 1)[0] or nav.st(NE + 27, 1)[0] != 255:
                        bad.append("%04X header %d step %d killed %d: guest %s rrmsn %s" % (
                            gs, pi, s, killed, nav.st(MLOG, 10).hex(), bytes(run.m)[:10].hex()))
                        return bad, n
    return bad, n


def enc_pkey():
    """(23.19.10) the build's ENC_PKEY, off rrencdir.inc"""
    import re
    for ln in open(os88build.at("build/rrgen/rrencdir.inc")):
        x = re.match(r"ENC_PKEY\s+equ\s+0([0-9A-F]{4})h", ln)
        if x:
            return int(x.group(1), 16)
    raise AssertionError("no ENC_PKEY in rrencdir.inc")


def fence(nav, seeds, rnd):
    """(23.19.10) NAV's ne_pkey against Run.content_fence -> (bad, fired,
    held): random logs (slot 6 among them), crates in the hold, MLOG's
    flags, and the key this pack's, 0 or another"""
    bad, fired, held = [], 0, 0
    pk = enc_pkey()
    scene = (I.SCENE << 4) + K["RRSL"]
    if (K["RRRN_PKEY"] - K["RRRN_MLOG"], K["RRRN_MFLAGS"] - K["RRRN_MLOG"],
            K["RRMG_EGIVEN"]) != (M.O_PKEY, M.O_MFLAGS, M.MG_EGIVEN) or pk == 0:
        return ["rrabi.inc's RRRN_PKEY / RRRN_MFLAGS / RRMG_EGIVEN are not rrmsn's, or "
                "ENC_PKEY is 0"], 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        for it in range(28):        # (the first four fixed: slot 6 alone - no
            #                            word said - an empty log, every slot,
            #                            slot 0; then random)
            blk = bytearray(rnd.randrange(256) for _ in range(M.MSN_BYTES))
            use = (0x40, 0, 0x7F, 0x01)[it] if it < 4 else None
            for k in range(M.LOG_N):
                b = k * M.ML_SIZE
                if (use is not None and not use >> k & 1) or (use is None and rnd.random() < 0.5):
                    blk[b:b + M.ML_SIZE] = bytes(M.ML_SIZE)
                else:
                    blk[b] = blk[b] or 1
                    blk[b + M.ML_STATE] &= ~M.MLS_SITE & 255     # (24.4.5's rows hold
                    #                                                SITE steps)
            key = rnd.choice((pk, 0, rnd.randrange(65536))) if it >= 4 else it & 1 and pk ^ 1
            struct.pack_into("<H", blk, M.O_PKEY, key)
            hold = [(rnd.choice((M.I_MSN0 + rnd.randrange(M.LOG_N), 5, 0)), rnd.randrange(1, 4))
                    for _ in range(32)]
            run.m[:] = blk
            run.said = []
            ctx = dict(hold=list(hold))
            nav.poke(MLOG, bytes(blk))
            nav.poke(HOLD, b"".join(bytes(c) for c in hold))
            nav.mu.mem_write(scene, bytes(K["RRSL_SIZE"]))
            f = run.content_fence(pk, ctx)
            nav.near("ne_pkey", ds_state=True)
            fired += f
            held += not f
            said = bytes(nav.mu.mem_read(scene + K["RRSL_LOSS"], 20)).split(b"\0")[0].decode()
            wh = b"".join(bytes(c) for c in ctx["hold"])
            if nav.st(MLOG, 80) != bytes(run.m) or nav.st(HOLD, 64) != wh \
                    or said != "".join(run.said):
                bad.append("%04X key %04X: log %s, hold %s, said %r / %r" % (
                    gs, key, nav.st(MLOG, 80) == bytes(run.m), nav.st(HOLD, 64) == wh, said,
                    run.said))
                return bad, fired, held
    return bad, fired, held


def endgone(nav, seeds):
    """(25.8) THE END MISSION'S FIGHT MUST BE WON: slot 6's FIRED KILL step
    gone - NAV's ne_mgone, through ms_adv and ms_put's FIXED arm (NAV's too
    since 25.8) - not won, the SAME step placed again (open, resolved at its
    body, that body's WHERE YOU HAVE BEEN bit cleared so it fires again);
    won, the next step at ITS body: as Run.ship_gone, every pilot's set ->
    bad, the cases"""
    import rrship as RS
    bad, n = [], 0
    b6 = M.END_SLOT * M.ML_SIZE
    for gs in seeds:
        for card in range(len(E.PILOT_SETS)):
            g, blk, _ = G.new_run(gs)
            nav.poke(RUN, blk)
            ld = E.ram_load(gs, g, RAW, least(), RS.run_known(dict(bg_unlocked=0x3F), card))
            nav.mu.mem_write((RAMSEG << 4) + E.RAM_BASE, bytes(ld["image"]))
            pool = [dict(set=r["set"], raw=E.record_bytes(r), sraw=r["sraw"]) for r in ld["pool"]]
            run = M.Run(g, gs, pool)
            nav.poke(NE + 22, struct.pack("<H", RAMSEG))           # NE_ESEG
            nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
            pi, reg = E.PEND_HDR, g["regulus"]
            if pool[pi]["set"] != E.PEND0 + card:
                bad.append("%04X card %d: pool index %d is set %d" % (gs, card, pi, pool[pi]["set"]))
                return bad, n
            for s_ in range(2, run.header(pi)["steps"] + 1):
                if not run.step(pi, s_)["mflags"] & M.MF_KILL:
                    continue
                for killed in (False, True):
                    run.m[:] = M.new_block()
                    run.m[b6:b6 + M.ML_SIZE] = bytes([E.PEND0 + card, pi, 1 | M.MLS_ANY, reg,
                                                      0xFF, reg, 0, M.ML_NOLIM, 0, 0])
                    run.advance(M.END_SLOT, s_)
                    run.m[b6 + M.ML_STATE] |= M.MLS_FIRED
                    nav.poke(MLOG, bytes(run.m))
                    vm = RUN + K["RRRN_VMAP"] + 2 * reg
                    nav.poke(vm, b"\xff\xff")
                    nav.poke(RUN + K["RRRN_KILLS"], struct.pack("<H", 40 + killed))
                    nav.poke(NE + 28, struct.pack("<H", 40))            # NE_KILLS
                    nav.poke(NE, [3])                                   # NES_SHIP
                    nav.poke(NE + 27, [M.END_SLOT])                     # NE_MSN
                    run.ship_gone(M.END_SLOT, killed)
                    nav.near("ne_mgone", ds_state=True)
                    n += 1
                    e = M.entry(run.m, M.END_SLOT)
                    got = struct.unpack("<H", nav.st(vm, 2))[0]
                    if nav.st(MLOG, 80) != bytes(run.m) or not M.active(run.m, M.END_SLOT) \
                            or e["step"] != s_ + killed or got != 0xFFFF & ~(1 << e["tpoi"]):
                        bad.append("%04X card %d step %d killed %d: guest %s VMAP %04X, rrmsn %s"
                                   % (gs, card, s_, killed, nav.st(MLOG + b6, 10).hex(), got,
                                      bytes(run.m)[b6:b6 + 10].hex()))
                        return bad, n
    return bad, n


def fulls(m, seeds):
    """(24.4.5) a header whose step 1 is a MISSION SITE, offered with every
    run-time site record taken: NO PLACE FOR IT, as Run.offer -> bad, the
    offers that would have been made with a record free"""
    bad, n = [], 0
    for gs in seeds:
        g, run = setup(m, gs)
        m.near("ms_ram")
        for node in range(len(g["nodes"])):
            for pi in run.headers():
                if not run.step(pi, 1)["mflags"] & M.MF_SITE:
                    continue
                tier = g["nodes"][node]["tier"]
                for full in (False, True):
                    for r in range(8):
                        run.sites[32 + 6 * r + 1] = 0x4C if full else 0
                    m.poke(SITES, bytes(run.sites))
                    want = run.offer(pi, node, 0, 999, tier)
                    got = offer(m, run, gs, pi, node, 999)
                    n += want is not None
                    if (got is None) != (want is None):
                        bad.append("%04X node %d header %d full %d: guest %r rrmsn %r"
                                   % (gs, node, pi, full, got, want))
                        return bad, n
    return bad, n


def msnav(nav, seeds):
    """(24.4.5) NAV at a MISSION SITE: a step whose place is run-time record
    2 fires at the SK_MSN POI with the id 82h and nowhere else - not the
    record's own POI SPENT, not another record's, not a body; its WHERE YOU
    HAVE BEEN bit is no answer (2026-12-11, 24.4.4: a set bit asks the log
    alone - an index another site held, a step resolved to a visited POI).
    -> bad, asks"""
    from unicorn.x86_const import UC_X86_REG_BX
    S = M.rrsite()
    bad, n = [], 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        pi = next(pi for pi in run.headers() if run.step(pi, 1)["mflags"] & M.MF_SITE)
        nd = g["home"]
        nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
        nav.poke(RUN + K["RRRN_NODE"], [nd])
        rec = nav.st(SYS, 512)
        fac = g["nodes"][nd]["faction"]
        live, other = [], []
        for sid, spent in ((0x82, False), (0x83, False), (0x82, True)):
            r2 = S.append(rec, S.K_MSN, sid, fac, 0x1234 + sid)
            if r2 is None:
                break
            rec = bytearray(r2)
            i = rec[3] - 1
            if spent:
                rec[16 + 16 * i + 9] |= S.SITEF_SPENT
            else:
                (live if sid == 0x82 else other).append(i)
        if len(live) != 1:
            bad.append("%04X: no room for the sites at node %d" % (gs, nd))
            continue
        nav.poke(SYS, bytes(rec))
        blk = M.new_block()
        blk[M.ML_SET], blk[M.ML_HDR] = 3, pi
        blk[M.ML_STATE] = 1 | M.MLS_SITE | M.MLS_RES
        blk[M.ML_TNODE], blk[M.ML_TPOI], blk[M.ML_GNODE] = nd, 2, nd
        struct.pack_into("<H", blk, M.O_PKEY, enc_pkey())     # (23.19.10: this
        nav.poke(MLOG, bytes(blk))                              # pack's log)
        for st, vb in ((S.ST_KNOWN, False), (S.ST_KNOWN, True), (S.ST_VISITED, True)):
            nav.poke(SITES + 32 + 2 * S.RT_BYTES, bytes([nd, S.K_MSN | st << 6, fac, 0, 0, 0]))
            for i in range(rec[3]):
                nav.poke(VMAP_ + 2 * nd, struct.pack("<H", (1 << i) if vb else 0))
                nav.poke(NE + 38, [0x77])                           # NE_MPEND
                nav.mu.reg_write(UC_X86_REG_BX, i)
                nav.near("ne_entry", ax=0, ds_state=True)
                got = nav.st(NE + 38, 1)[0]
                w = 0 if i in live else 0xFF            # (2026-12-11: the log is
                                                        # asked whatever the bit)
                n += 1
                if got != w:
                    bad.append("%04X POI %d (site byte %02X id %02X) state %d bit %d: NE_MPEND "
                               "%02X, want %02X" % (gs, i, rec[16 + 16 * i + 9],
                                                    rec[16 + 16 * i + 11], st, vb, got, w))
                    return bad, n
    return bad, n


def mhere(nav, seeds, rnd):
    """(24.4.4, 2026-12-11) A STEP HERE RESOLVED AT ONCE: missions taken at
    HERE's node (Run.offer + Run.accept, and the next step of each placed
    there too) whose step lands IN THIS SYSTEM, on random WHERE YOU HAVE
    BEEN bits - NAV's ne_mhere (every run tick, ne_check) resolves each by
    24.4.4's rule (the ordinal mod the system's unvisited POIs of the step's
    classes; none: ANY), leaves another node's and a resolved one alone, and
    keeps NE_MPEND (an armed step's slot). -> bad, resolved, any"""
    bad, n, na = [], 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        for nd in rnd.sample(range(len(g["nodes"])), 6):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
            nav.poke(RUN + K["RRRN_NODE"], [nd])
            rec = nav.st(SYS, 512)
            for pi in run.headers():
                o = run.offer(pi, nd, 0, rnd.randrange(65536), g["nodes"][nd]["tier"])
                if o is None or o["tnode"] != nd:
                    continue
                run.m[:] = M.new_block()
                k = run.accept(o, nd, 0xFF)
                if not isinstance(k, int):
                    continue
                b = k * M.ML_SIZE
                st = run.step(pi, run.m[b + M.ML_STATE] & M.MLS_STEP)
                other = rnd.randrange(len(g["nodes"]))      # (a step elsewhere:
                if other != nd:                             # left unresolved)
                    j = ((k + 1) % M.LOG_N) * M.ML_SIZE
                    run.m[j:j + M.ML_SIZE] = run.m[b:b + M.ML_SIZE]
                    run.m[j + M.ML_TNODE] = other
                    run.m[j + M.ML_STATE] &= ~(M.MLS_RES | M.MLS_ANY) & 0xFF
                struct.pack_into("<H", run.m, M.O_PKEY, enc_pkey())
                vis = rnd.randrange(65536) & rnd.randrange(65536)
                nav.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
                nav.poke(MLOG, bytes(run.m))
                nav.poke(NE + 38, [0x55])                           # NE_MPEND
                want = bytearray(run.m)
                if not want[b + M.ML_STATE] & (M.MLS_RES | M.MLS_ANY):
                    cls = [E.place_class(rec[16 + 16 * i:32 + 16 * i]) for i in range(rec[3])]
                    cand = [i for i in range(rec[3]) if not vis >> i & 1
                            and st["places"] >> cls[i] & 1]
                    want[b + M.ML_TPOI] = M.resolve(want[b + M.ML_TPOI], st["places"], cls, vis)
                    want[b + M.ML_STATE] |= M.MLS_RES   # (24.4.4's tiers: never ANY)
                    n += 1
                    na += not cand                      # (resolved past the first tier)
                nav.near("ne_mhere", ds_state=True)
                got = nav.st(MLOG, len(want))
                if got != bytes(want) or nav.st(NE + 38, 1)[0] != 0x55:
                    bad.append("%04X node %d header %d visited %04X: guest %s want %s NE_MPEND "
                               "%02X" % (gs, nd, pi, vis, got[:2 * M.ML_SIZE * 7].hex(),
                                         bytes(want).hex(), nav.st(NE + 38, 1)[0]))
                    return bad, n, na
    return bad, n, na


def stranded(nav, seeds):
    """(24.4.4, 2026-12-11) NO STEP STRANDS - the owner's EXIT INTERVIEW: every
    shipped step that is not a DOCK, a SITE or FIXED, placed at the home node
    with EVERY POI visited (and with none): NAV's ne_mhere resolves it to
    rrmsn.resolve's POI (a visited one of its classes, else any), RESOLVED
    and never ANY - and ne_entry ASKED AT THAT VISITED POI answers the step
    (NE_MPEND its slot): a place that was flown already still fires it. A
    SAVE's ANY entry (MF_ANY, a full table's SITE) is resolved the same way.
    -> bad, steps"""
    bad, n = [], 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    from unicorn.x86_const import UC_X86_REG_BX
    for gs in seeds:
        g, run = setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        nd = g["home"]
        nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
        nav.poke(RUN + K["RRRN_NODE"], [nd])
        rec = nav.st(SYS, 512)
        cls = [E.place_class(rec[16 + 16 * i:32 + 16 * i]) for i in range(rec[3])]
        for pi in run.headers():
            for s_ in range(1, run.header(pi)["steps"] + 1):
                st = run.step(pi, s_)
                if st["kind"] == M.MS_DOCK or st["mflags"] & (M.MF_SITE | M.MF_FIXED):
                    continue
                for vis, legacy in ((0xFFFF, 0), (0, 0), (0xFFFF, M.MLS_ANY),
                                    (0x5555, M.MLS_SITE | M.MLS_ANY)):
                    ordn = (pi * 7 + s_) & 15       # (legacy: a save's ANY - MF_ANY
                    blk = M.new_block()             # or a full table's SITE - before
                    blk[M.ML_SET], blk[M.ML_HDR] = run.pool[pi]["set"], pi    # 2026-12-11)
                    blk[M.ML_STATE] = s_ | legacy
                    blk[M.ML_TNODE], blk[M.ML_TPOI], blk[M.ML_GNODE] = nd, ordn, nd
                    struct.pack_into("<H", blk, M.O_PKEY, enc_pkey())
                    nav.poke(MLOG, bytes(blk))
                    nav.poke(VMAP_ + 2 * nd, struct.pack("<H", vis))
                    nav.near("ne_mhere", ds_state=True)
                    want = M.resolve(ordn, st["places"], cls, vis)
                    e = nav.st(MLOG, M.ML_SIZE)
                    nav.poke(NE + 38, [0x77])                       # NE_MPEND
                    nav.mu.reg_write(UC_X86_REG_BX, want)
                    nav.near("ne_entry", ax=0, ds_state=True)
                    n += 1
                    if e[M.ML_STATE] != s_ | M.MLS_RES or e[M.ML_TPOI] != want \
                            or nav.st(NE + 38, 1)[0] != 0:
                        bad.append("%04X header %d step %d (classes %03X) visited %04X: the entry "
                                   "%s, NE_MPEND %02X (want RESOLVED at POI %d, asked there: "
                                   "slot 0)" % (gs, pi, s_, st["places"], vis, e.hex(),
                                                nav.st(NE + 38, 1)[0], want))
                        return bad, n
    return bad, n


def shortstep(nav, seeds):
    """(23.5.5, 2026-12-11) A SHORT STEP'S FIRE IS NOT BEING THERE: a log
    entry's step resolved to POI i of HERE's system, its kind a SHORT (MS_KIND
    1..127, the stand-off x 64 su) - NAV's ne_arm arms it at the departure to
    i, ne_stand fires it inside the stand-off (FIRED, NE_MSN the slot) and the
    place's WHERE YOU HAVE BEEN bit stays as rrenc.fire_sets_bit says for a
    STEP: clear - the owner's "an interdiction on the way somewhere is not
    'got to that somewhere'". -> bad, fires"""
    import t_regulus_encmod as T
    V, NAV = T.V, K["RRST_NAV"]
    bad, n = [], 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        nav.poke(NE + 22, struct.pack("<H", RAMSEG))               # NE_ESEG
        nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))  # (23.20) NE_MSEG
        nd = g["home"]
        nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
        nav.poke(RUN + K["RRRN_NODE"], [nd])
        nav.poke(RUN + K["RRRN_FLAGS"], [nav.st(RUN + K["RRRN_FLAGS"], 1)[0] | 1])
        npoi = nav.st(SYS, 4)[3]
        for pi in run.headers():
            for s_ in range(1, run.header(pi)["steps"] + 1):
                st = run.step(pi, s_)
                if not 1 <= st["kind"] <= 127:
                    continue
                i = (pi + s_) % npoi
                blk = M.new_block()
                blk[M.ML_SET], blk[M.ML_HDR] = run.pool[pi]["set"], pi
                blk[M.ML_STATE] = s_ | M.MLS_RES
                blk[M.ML_TNODE], blk[M.ML_TPOI], blk[M.ML_GNODE] = nd, i, nd
                struct.pack_into("<H", blk, M.O_PKEY, enc_pkey())
                nav.poke(MLOG, bytes(blk))
                nav.poke(VMAP_ + 2 * nd, b"\0\0")
                nav.poke(NE, bytes(22))
                nav.poke(NE + 38, [0xFF])                           # NE_MPEND
                nav.poke(NAV + V["NVB_DEST"], [i])
                nav.poke(NAV + V["NVB_SPAWN"], bytes(11))
                nav.near("ne_arm", ds_state=True)
                if nav.st(NE, 1)[0] != T.NES_ARMED:
                    bad.append("%04X header %d step %d (SHORT %d) at POI %d: not armed (NE %d)"
                               % (gs, pi, s_, st["kind"], i, nav.st(NE, 1)[0]))
                    return bad, n
                ps = (4000, -3000, 0)
                nav.poke(NAV + V["NVB_PS"], struct.pack("<3h", *ps))
                nav.poke(NAV + V["NVB_P"], struct.pack("<3h", ps[0] - st["kind"] * E.STAND_UNIT
                                                       + 8, ps[1], 0))
                # (RR_SIMVER 83, 17.8.5) inside the stand-off one tick before
                # the jump's first decision tick: not yet (rrenc.stand_fires);
                # at it, FIRED
                jn = NV.JT_MIN + (i * 37 + nd * 11) % (NV.JT_MAX - NV.JT_MIN + 1)
                nav.poke(NAV + V["NVB_JN"], struct.pack("<H", jn))
                nav.poke(NAV + V["NVB_JT"], struct.pack("<H", NV.jump_min(jn) - 1))
                _, cf = nav.near("ne_stand", ds_state=True)
                if cf or nav.st(NE, 1)[0] != T.NES_ARMED:
                    bad.append("%04X header %d step %d (SHORT %d) at POI %d: fired before "
                               "jump_min (%d of %d)" % (gs, pi, s_, st["kind"], i,
                                                         NV.jump_min(jn) - 1, jn))
                    return bad, n
                nav.poke(NAV + V["NVB_JT"], struct.pack("<H", NV.jump_min(jn)))
                _, cf = nav.near("ne_stand", ds_state=True)
                vis = struct.unpack("<H", nav.st(VMAP_ + 2 * nd, 2))[0]
                n += 1
                if not cf or not nav.st(MLOG, 3)[2] & M.MLS_FIRED or nav.st(NE + 27, 1)[0] != 0 \
                        or (vis >> i) & 1 != E.fire_sets_bit(True):
                    bad.append("%04X header %d step %d (SHORT %d) at POI %d: fired %d, the entry %s, "
                               "NE_MSN %d, the bits %04X (want FIRED, slot 0, the bit %d)"
                               % (gs, pi, s_, st["kind"], i, cf, nav.st(MLOG, 10).hex(),
                                  nav.st(NE + 27, 1)[0], vis, E.fire_sets_bit(True)))
                    return bad, n
    return bad, n


def arrivestep(nav, seeds, limit=None):
    """(23.5.5.1, 2026-12-14) AN ARRIVE STEP NEVER USES UP ITS PLACE'S
    ENCOUNTER - the owner: "go to that spot before you do its encounter,
    then go back again, its marked '.' and thus, no encounter". A log
    entry's ARRIVE step (MS_KIND 0, not a SITE's) resolved to POI i of
    HERE's system: the ARRIVAL at i (ne_check) fires the STEP (FIRED,
    NE_MSN its slot); si_tick (the selftest's door 5) then leaves i's WHERE
    YOU HAVE BEEN bit CLEAR when a pool record WAITS there (rrenc.poi_entry
    not None: rrenc.arrival_sets_bit(True, True)) - and the ship away (HERE
    open space) and back, the arrival fires that record, the encounter the
    step pre-empted, and only now is the bit set. (2026-12-15, the owner:
    mission-only places never got their '.') NOTHING WAITING - no record
    can roll there, or the roll misses - the step's own arrival sets the
    bit (arrival_sets_bit(True, False)), and the second arrival fires
    nothing. -> bad, steps, steps where a record waited, steps where none
    did. `limit`: stop once both kinds have that many"""
    import t_regulus_encmod as T
    NAV = K["RRST_NAV"]
    HEREB = NAV + T.V["NVB_HERE"]
    bad, n, ne, nn = [], 0, 0, 0
    nav.poke(K["RRST_NPRIV"] + 22, struct.pack("<H", I.MOD))       # NP_OWN
    for gs in seeds:
        g, run = setup(nav, gs)
        nd = g["home"]
        nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
        nav.poke(RUN + K["RRRN_NODE"], [nd])
        nav.poke(RUN + K["RRRN_FLAGS"], [nav.st(RUN + K["RRRN_FLAGS"], 1)[0] | 1])
        import rrship
        sy = nav.st(SYS, 512)
        nav.poke(RUN + K["RRRN_MKEY"] + 2 * nd, struct.pack("<H", rrship.market_key(bytes(sy))))
        npoi = sy[3]
        pois = [sy[16 + 16 * i:32 + 16 * i] for i in range(npoi)]
        pool = E.ram_load(gs, g, RAW, least())["pool"]
        for pi in run.headers():
            for s_ in range(1, run.header(pi)["steps"] + 1):
                st = run.step(pi, s_)
                if st["kind"] != M.MS_ARRIVE or st["mflags"] & M.MF_SITE:
                    continue
                i = (pi + s_) % npoi
                if pois[i][5] == NV.K_GATE:          # (the kind byte: a gate's
                    continue                        # arrival is a lane's)
                blk = M.new_block()
                blk[M.ML_SET], blk[M.ML_HDR] = run.pool[pi]["set"], pi
                blk[M.ML_STATE] = s_ | M.MLS_RES
                blk[M.ML_TNODE], blk[M.ML_TPOI], blk[M.ML_GNODE] = nd, i, nd
                struct.pack_into("<H", blk, M.O_PKEY, enc_pkey())
                nav.poke(MLOG, bytes(blk))
                nav.poke(VMAP_ + 2 * nd, b"\0\0")
                nav.poke(NE, bytes(44))
                nav.poke(NE + 22, struct.pack("<H", RAMSEG))           # NE_ESEG
                nav.poke(NE + 40, struct.pack("<H", I.MSEGSEG))        # NE_MSEG
                nav.poke(NE + 38, [0xFF])                               # NE_MPEND
                nav.poke(NE + 4, [0xFF])                                # NE_LAST
                nav.poke(NAV + T.V["NVB_SPAWN"], bytes(11))
                nav.poke(HEREB, [i])
                want = E.poi_entry(gs, nd, i, pois[i], sy[14], sy[13], pool, 0, pois=pois,
                                   verb=T.verb_of(nav, sy, i))
                wait = want is not None
                if limit and (ne if wait else nn) >= limit:
                    continue
                nav.near("ne_check", ds_state=True)
                fired = nav.st(MLOG, 3)[2] & M.MLS_FIRED and nav.st(NE + 27, 1)[0] == 0
                nav.verb(K["RRV_SELFTEST"], 0, 5 << 8)                 # si_tick
                nav.verb(K["RRV_SELFTEST"], 0, 5 << 8)                 # (every tick)
                vis = struct.unpack("<H", nav.st(VMAP_ + 2 * nd, 2))[0]
                n += 1
                bit = E.arrival_sets_bit(True, wait)
                if not fired or (vis >> i) & 1 != bit:
                    bad.append("%04X header %d step %d (ARRIVE) at POI %d, record %s waiting: fired "
                               "%d, the entry %s, the bits %04X (want FIRED, slot 0, the bit %d)"
                               % (gs, pi, s_, i, want, bool(fired), nav.st(MLOG, 10).hex(), vis, bit))
                    return bad, n, ne, nn
                # away (open space) and back: the place's encounter, if one waits
                nav.poke(NE, bytes(4))                                  # (the step's over)
                nav.poke(NAV + T.V["NVB_SPAWN"], bytes(11))
                nav.poke(HEREB, [0xFF])
                nav.near("ne_check", ds_state=True)
                nav.verb(K["RRV_SELFTEST"], 0, 5 << 8)
                nav.poke(NE, bytes(4))
                nav.poke(NAV + T.V["NVB_SPAWN"], bytes(11))
                nav.poke(HEREB, [i])
                nav.near("ne_check", ds_state=True)
                got = nav.st(NE, 2)
                nav.verb(K["RRV_SELFTEST"], 0, 5 << 8)
                vis = struct.unpack("<H", nav.st(VMAP_ + 2 * nd, 2))[0]
                if (not wait and got[0]) or (wait and (not got[0] or got[1] != want)) \
                        or not (vis >> i) & 1:
                    bad.append("%04X header %d step %d at POI %d, the second arrival: NE %s, want "
                               "record %s; the bits %04X (want set)" % (gs, pi, s_, i, got.hex(), want, vis))
                    return bad, n, ne, nn
                if wait:
                    ne += 1
                else:
                    nn += 1
                if limit and ne >= limit and nn >= limit:
                    return bad, n, ne, nn
    return bad, n, ne, nn


def main():
    nseeds = 4
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    t0 = time.time()
    seeds = I.seedlist(nseeds)
    check(K["RRRN_MLOG"] == G.run_at("run_msn") and K["RRSL_MSN"] > 0,
          "RRRN_MLOG is rrgal's run_msn", "REGULUS-SPEC 24.3")
    tlk = mod("rrstn")
    bad = []
    for t in range(8):
        for v in (0, 1, 3, 100, 333, 4000, 30000, 65535):
            tlk.mu.reg_write(UC_X86_REG_CX, t)
            ax, _ = tlk.near("ms_scale", ax=v)
            if ax != M.scale(v, t):
                bad.append("scale(%d, %d): %d / %d" % (v, t, ax, M.scale(v, t)))
    check(not bad, "ms_scale is rrmsn.scale at every tier", "24.8: " + "; ".join(bad))
    bad, n, nb = offers(tlk, seeds, random.Random(24))
    check(not bad and nb, "%d offers over %d galaxies (%d BACKWARD): ms_offer is Run.offer - the "
          "node, BACKWARD, the ordinal, the pay, V1" % (n, len(seeds), nb), "24.4, 24.8: " + "; ".join(bad))
    bad, n, ns, _ = chains(tlk, seeds, random.Random(241))
    check(not bad and n and ns, "%d steps placed (%d at a MISSION SITE): ms_accept and ms_adv "
          "write the log and the site table as Run.accept and Run.advance" % (n, ns),
          "24.3, 24.4, 24.4.5: " + "; ".join(bad))
    bad, n, ns, nsp = chains(tlk, seeds[:2], random.Random(242), spend=True)
    check(not bad and nsp, "%d steps, %d spent: a released MISSION SITE's live POI in HERE's "
          "record SPENT, the recording LOST, as Run.site_release" % (n, nsp),
          "24.4.5: " + "; ".join(bad))
    bad, n, nt = talks(tlk, seeds, random.Random(2411))
    check(not bad and nt, "%d canmsn, %d missions taken: STN's st_tcanm and st_tmsn are Run.cond "
          "and Run.act (the greys, the talk's draw, the log)" % (n, nt), "24.11: " + "; ".join(bad))
    # RED ARM (23.20): ms_seg's bit test made 0 (`test al, 1` -> `test al, 0`:
    # every record read out of the home) - the offers part from Run.offer
    red_s = mod("rrstn", patch=[("ms_seg", 5, b"\x00")])
    bad_s, _n, _nb = offers(red_s, seeds[:2], random.Random(24))
    check(bad_s, "RED ARM: STN's ms_seg reading every record out of the home parts its offers "
          "from Run.offer (23.20: THE MISSION SEGMENT)", "if not, the segment bit is checked "
          "by nothing")
    bad, n, nb = backdone(tlk, seeds, random.Random(2441))
    check(not bad and nb and nb < n, "%d missions DONE (%d deeper than given): STN's st_tmstep "
          "refunds MS_BACKJF units of jump fuel to the tank's capacity exactly as rrmsn's mstep "
          "(back_refund)" % (n, nb), "24.4.1.4: " + "; ".join(bad))
    L0 = I.labels(os88build.at("build/rrstn.lst"))
    i0 = open(os88build.at("build/rrstn.bin"), "rb").read()
    j0 = i0.index(b"\xB8" + struct.pack("<H", M.BACK_JF), L0["st_tmstep"])    # mov ax, MS_BACKJF
    redb = mod("rrstn", patch=[("st_tmstep", j0 + 1 - L0["st_tmstep"], b"\x00")])
    check(bool(backdone(redb, seeds[:2], random.Random(2441))[0]), "RED ARM: st_tmstep's refund "
          "doctored to 0 units parts the guest from rrmsn", "24.4.1.4")
    npg_[0] = 0
    bad, n, nb, nt, nhi = boards(tlk, seeds, random.Random(249))
    check(not bad and npg_[0], "THE GUARANTEED MEETING's board arm (23.18.7 AMENDED): %d boards "
          "show the meeting mission on RRRN_PGSEL's station's last row, every board st_bget's = "
          "Run.board's with RRRN_PGUAR, RRRN_PGSEL and RRRN_PMEET random" % npg_[0],
          "23.18.7: " + "; ".join(bad))
    check(not bad and nb and nt, "%d boards, %d offers (%d of a header at pool index 128 or "
          "past it, the pool's passes reversed: 23.19.9), %d taken: STN's st_bget is Run.board "
          "(the rows, the labels), st_tbrd the pending offer and NAV's chunk, mission 0 the log, "
          "st_tmend the chunk back; {D1}..{D3} where each goes before it is taken (24.9.2: "
          "%d to another system, their names and jumps)" % (n, nb, nhi, nt, nd_),
          "24.9: " + "; ".join(bad))
    L1 = I.labels(os88build.at("build/rrstn.lst"))
    i1 = open(os88build.at("build/rrstn.bin"), "rb").read()
    j = i1.index(bytes([0x26, 0x3A, 0x1E]) + struct.pack("<H", RUN + K["RRRN_NODE"] - K["RRST_RUN"]
                                                        + K["RRST_RUN"]), L1["st_ttok"])
    red = mod("rrstn", patch=[("st_ttok", j + 5 - L1["st_ttok"], b"\x90\x90")])
    check(bool(boards(red, seeds[:2], random.Random(249))[0]), "RED ARM: {Dn} names an "
          "in-system offer's system (0 JUMPS) - the destination is not tested", "24.9.2")
    bad, n = fulls(tlk, seeds)
    check(not bad and n, "%d MISSION SITE offers: none with the site table full (NO PLACE FOR "
          "IT), as Run.offer" % n, "24.4.5: " + "; ".join(bad))
    bad = endings(tlk, seeds[0])
    check(not bad, "ms_end: the slot freed, its crates swept, DONE counted, FAILED and LAPSED said",
          "24.7: " + "; ".join(bad))
    nav = mod("rrnav")
    nav.verb(K["RRV_INIT"])
    bad, n = lanes(nav, seeds, random.Random(247))
    check(not bad, "%d crossings: NAV's ne_mlane is Run.depart + Run.arrive" % n,
          "24.7: " + "; ".join(bad))
    bad, n = gone(nav, seeds, random.Random(246))
    check(not bad and n, "%d ships gone: NAV's ne_mgone is Run.ship_gone (KILL killed and not, "
          "GONE - every shipped step KILL since 24.6.1, so each made GONE too), NES_NONE and "
          "NE_MSN cleared" % n, "24.6: " + "; ".join(bad))
    bad, nf, nh = fence(nav, seeds[:2], random.Random(2319))
    check(not bad and nf and nh, "%d logs of another pack fenced (every slot ABANDONED, slot 6 "
          "given again, MISSION LOG RESET said for a player's), %d of this pack left alone: "
          "NAV's ne_pkey is Run.content_fence" % (nf, nh), "23.19.10: " + "; ".join(bad))
    bad, n = endgone(nav, seeds[:2])
    check(not bad and n, "%d END MISSION fights over: NAV's ne_mgone in slot 6 is Run.ship_gone - "
          "not won, the step again at its body, its VISITED bit clear; won, the next body "
          "(25.8)" % n, "25.8: " + "; ".join(bad))
    bad, n = leaveopen(tlk, nav, seeds)
    check(not bad and n, "%d steps left OPEN (`mstep open`): st_tmstep is Run.act, st_tmend fails "
          "nothing, and NAV fires the pickup again when the ship comes back" % n,
          "24.11.1: " + "; ".join(bad))
    img0 = open(os88build.at("build/rrstn.bin"), "rb").read()
    L0 = I.labels(os88build.at("build/rrstn.lst"))
    j = img0.index(b"\x26\x80\x67", L0["st_tmstep"])     # and byte [es:bx + ML_STATE], ~FIRED
    redo = mod("rrstn", patch=[("st_tmstep", j - L0["st_tmstep"], b"\x90" * 5)])
    check(bool(leaveopen(redo, nav, seeds[:2])[0]), "RED ARM: `mstep open` that leaves the step "
          "FIRED - the talk fails nothing, but the pickup never fires again", "24.11.1")
    bad, n = msnav(nav, seeds)
    check(not bad and n, "%d arrivals: NAV's ne_mfind fires a MISSION SITE step at its own live "
          "SK_MSN POI only, ne_entry past the bit while it is KNOWN" % n,
          "24.4.5: " + "; ".join(bad))
    bad, n, na = mhere(nav, seeds, random.Random(2444))
    check(not bad and n and na, "%d in-system steps resolved at once (%d past the first tier - "
          "none of its classes unvisited): NAV's ne_mhere resolves a step at HERE's node by "
          "24.4.4's rule (rrmsn.resolve) - another node's left alone, NE_MPEND kept"
          % (n, na), "24.4.4: " + "; ".join(bad))
    bad, n = stranded(nav, seeds)
    check(not bad and n, "%d steps with every POI visited, and with none: NAV resolves each to "
          "rrmsn.resolve's POI (24.4.4's tiers) and ne_entry asked there answers it - no step "
          "strands" % n, "24.4.4: " + "; ".join(bad))
    bad, n, npl, nsi = insystem(tlk, nav, seeds, random.Random(2499))
    check(not bad and npl >= 20 and nsi >= 5, "%d boards in real systems (%d named a POI): `board "
          "N` names an in-system step's POI (ms_res, the accept's bits), `mission 0` writes it "
          "RESOLVED there and names it again, ne_mhere then idle - Run.offer_place / entry_place; "
          "%d MISSION SITES offered and taken name the same ANCHOR (ms_sanc, rrsite.anchor_of)" % (n, npl, nsi),
          "24.4.4, 24.9: " + "; ".join(bad))
    bad, n, ng = twotargets(tlk, nav, seeds, random.Random(2511))
    check(not bad and n >= 20 and ng, "%d in-system missions accepted side by side: each step's "
          "place past the POIs the others target (%d where the old rule would have shared "
          "one), NAV's ne_mhere the same (24.4.4.1: ms_tkn, ne_tkn, rrmsn.taken)" % (n, ng),
          "24.4.4.1: " + "; ".join(bad))
    bad, n, na = atpoi(tlk, nav, seeds, random.Random(2620))
    check(not bad and n >= 20 and na == n, "%d steps placed at HERE's node with the player AT "
          "the POI the old rule chose: %d resolved past it - STN's ms_res and NAV's ne_mhere "
          "(24.4.4.2: ms_tkn, ne_tkn with NAV's HERE; Run.at, rrmsn.taken's at)" % (n, na),
          "24.4.4.2: " + "; ".join(bad))
    Lh = I.labels(os88build.at("build/rrstn.lst"))
    ih = open(os88build.at("build/rrstn.bin"), "rb").read()
    jh = ih.index(b"\x80\xF9\x10", Lh["ms_tkn"])             # cmp cl, 16
    redh = mod("rrstn", patch=[("ms_tkn", jh + 3 - Lh["ms_tkn"], b"\xEB")])  # jae -> jmp
    check(bool(atpoi(redh, nav, seeds[:2], random.Random(2620))[0]), "RED ARM: STN's ms_tkn "
          "without HERE's bit - a step placed where the player stands goes there again",
          "24.4.4.2")
    Ln = I.labels(os88build.at("build/rrnav.lst"))
    inv = open(os88build.at("build/rrnav.bin"), "rb").read()
    jn = inv.index(b"\x80\xF9\x10", Ln["ne_tkn"])            # cmp cl, 16
    redn = mod("rrnav", patch=[("ne_tkn", jn + 3 - Ln["ne_tkn"], b"\xEB")])
    redn.verb(K["RRV_INIT"])
    check(bool(atpoi(tlk, redn, seeds[:2], random.Random(2620))[0]), "RED ARM: NAV's ne_tkn "
          "without HERE's bit - ne_mhere resolves the step to where the player stands",
          "24.4.4.2")
    Lr = I.labels(os88build.at("build/rrstn.lst"))
    ir = open(os88build.at("build/rrstn.bin"), "rb").read()
    jr = ir.index(b"\xB6\x07", Lr["ms_res"])                  # mov dh, 7
    redr = mod("rrstn", patch=[("ms_res", jr + 1 - Lr["ms_res"], b"\x03")])
    check(bool(twotargets(redr, nav, seeds, random.Random(2511))[0]), "RED ARM: ms_res's tiers "
          "from 3 (no target avoided) - two missions share a POI again", "24.4.4.1")
    NLr = I.labels(os88build.at("build/rrnav.lst"))
    inr = open(os88build.at("build/rrnav.bin"), "rb").read()
    jn = inr.index(b"\xB6\x07", NLr["ne_mres"])
    redn = mod("rrnav", patch=[("ne_mres", jn + 1 - NLr["ne_mres"], b"\x03")])
    redn.poke(RUN, nav.st(RUN, K["RRRN_SIZE"]))
    check(bool(twotargets(tlk, redn, seeds, random.Random(2511))[0]), "RED ARM: ne_mres's tiers "
          "from 3 - NAV's resolution shares a POI again", "24.4.4.1")
    bad, n, nf = audit(tlk, nav, seeds + [0xC0DE, 77, 1234, 0xBEEF])
    check(not bad and n and nf, "THE AUDIT TRAIL in-system (24.4.5): %d chains whose step 3 "
          "is a NEW site beside step 1's HELD one, %d with HERE's record full whose step 3 is "
          "a resolved ordinal, not a site no POI can show - STN's ms_put as the model"
          % (n, nf), "24.4.5: " + "; ".join(bad))
    Lp = I.labels(os88build.at("build/rrstn.lst"))
    ip = open(os88build.at("build/rrstn.bin"), "rb").read()
    j = ip.index(bytes([0x26, 0x80, 0x3E]) + struct.pack("<H", SYS + 3) + bytes([M._N().MAX_POI]),
                 Lp["ms_put"])
    red = mod("rrstn", patch=[("ms_put", j + 6 - Lp["ms_put"], b"\x90\x90")])
    check(bool(audit(red, nav, seeds + [0xC0DE, 77, 1234, 0xBEEF])[0]), "RED ARM: ms_put makes "
          "a site on a full HERE (the owner's GO TO TELIS: no POI, no `!`)", "24.4.5")
    bad = surfmenu(tlk)
    check(not bad, "STN's MISSIONS row: live at a station, GREYED at a SURFACE MARKET and the "
          "tanker - rrship.stn_entry (24.9.3)", "24.9.3: " + "; ".join(bad))
    Ls = I.labels(os88build.at("build/rrstn.lst"))
    isb = open(os88build.at("build/rrstn.bin"), "rb").read()
    # (size pass 3: st_ent's CMP BYTE [st_surf], 0 is CALL st_surf0 - its JNE
    # the first after a call to it)
    js = next(j for j in range(Ls["st_ent"], len(isb) - 4) if isb[j] == 0xE8
              and (j + 3 + struct.unpack_from("<h", isb, j + 1)[0]) & 0xFFFF == Ls["st_surf0"]
              and isb[j + 3] == 0x75)
    redm = mod("rrstn", patch=[("st_ent", js + 3 - Ls["st_ent"], b"\x90\x90")])
    check(bool(surfmenu(redm)), "RED ARM: st_ent's surface test NOPped - a planet's MISSIONS "
          "row live again (the owner's 'planets are giving missions')", "24.9.3")
    bad, n, nrot = farm(tlk, seeds, random.Random(2512))
    check(not bad and n >= 6 and nrot, "%d three-offer boards worked through (the owner's case: "
          "take one, do it, come back lanes later - the other two, never the done one again; "
          "another station of the system keeps its own board), %d takes rotating a station run "
          "record out with its taken rows: st_bget, st_tmsn and NAV's sr_make are Run.board "
          "and rrship.board_take" % (n, nrot), "24.9.1: " + "; ".join(bad))
    for red_, why_ in ((OldJumps, "the old draw keyed by RRRN_JUMPS - coming back lanes later, "
                        "a different board"),
                       (OldLock, "the old system lock (RRRN_BTAKE) - another station of the "
                        "system offers nothing")):
        check(bool(farm(tlk, seeds[:2], random.Random(2512), model=red_)[0]),
              "RED ARM: %s - owner_case refuses it" % why_, "24.9.1")
    # (24.6 DOCK, 2026-12-13) A DESK TALK SHOWS ONCE A VISIT
    bad, n, nop, nsk = deskonce(tlk, seeds, random.Random(2513))
    check(not bad and nop >= 50 and nsk >= 50, "%d docks (%d desk talks opened, %d with the "
          "step's talk already shown this visit): st_mdock is Run.dock_talk - NOT YET's `dock` "
          "comes back to the menu, a fresh dock shows the talk again" % (n, nop, nsk),
          "24.6: " + "; ".join(bad))
    img0 = open(os88build.at("build/rrstn.bin"), "rb").read()
    L0 = I.labels(os88build.at("build/rrstn.lst"))
    j = img0.index(b"\x80\xF4\x60", L0["st_mdock"])      # xor ah, MLS_RES | MLS_FIRED
    red = mod("rrstn", patch=[("st_mdock", j - L0["st_mdock"], b"\xB4\x20\x90")])  # mov ah, RES
    check(bool(deskonce(red, seeds[:2], random.Random(2513))[0]), "RED ARM: st_mdock blind to "
          "FIRED (the shipped loop: NOT YET replays the desk talk for ever) parts the guest "
          "from rrmsn", "24.6")
    j = img0.index(b"\xC6\x06", L0["st_mdock"])           # mov byte [st_mfr], 0
    red = mod("rrstn", patch=[("st_mdock", j - L0["st_mdock"], b"\x90" * 5)])
    check(bool(deskonce(red, seeds[:2], random.Random(2513))[0]), "RED ARM: a fresh dock's "
          "[st_mfr] never spent - its desk talk would replay all visit", "24.6")
    j = img0.index(b"\x26\x08\x05", L0["st_tmsn"])        # or [es:di], al
    red = mod("rrstn", patch=[("st_tmsn", j - L0["st_tmsn"], b"\x90\x90\x90")])
    check(bool(farm(red, seeds, random.Random(2512))[0]), "RED ARM: st_tmsn never marks the "
          "row TAKEN - the board comes back with 3 and the done mission again (the owner's "
          "report)", "24.9.1")
    j = img0.index(b"\xF6\xC4\x01\x75", L0["st_bget"])    # test ah, 1; jnz .nx
    red = mod("rrstn", patch=[("st_bget", j + 3 - L0["st_bget"], b"\x90\x90")])
    check(bool(farm(red, seeds, random.Random(2512))[0]), "RED ARM: st_bget ignores the "
          "TAKEN ROWS - the done mission offered again", "24.9.1")
    NL0 = I.labels(os88build.at("build/rrnav.lst"))
    nimg = open(os88build.at("build/rrnav.bin"), "rb").read()
    j = nimg.index(b"\x88\x87" + struct.pack("<H", RUN + K["RRRN_BMASK"]), NL0["sr_make"])
    red = mod("rrstn", navpatch=[("sr_make", j - NL0["sr_make"], b"\x90" * 4)])
    check(bool(farm(red, seeds, random.Random(2512))[0]), "RED ARM: NAV's sr_make drops a "
          "record but not its taken-rows nibble - the rows stay on the wrong stations", "24.9.1")
    j = img0.index(bytes([0x26, 0x3A, 0x26]), L0["st_tpl"])     # cmp ah, [es:RRRN_NODE]
    red = mod("rrstn", patch=[("st_tpl", j + 5 - L0["st_tpl"], b"\xEB")])  # jne -> jmp
    rb = insystem(red, nav, seeds[:1], random.Random(2499), red=True)[0]
    check(bool(rb), "RED ARM: st_tpl names the node always (the old {PLACE}), the boards differ",
          "24.9")
    j = img0.index(bytes([0xB0, 0xFF, 0x75]), L0["st_tmpl"])   # mov al, 0FFh; jne st_tpl
    red = mod("rrstn", patch=[("st_tmpl", j + 2 - L0["st_tmpl"], b"\xEB")])  # -> jmp: the node
    rb = insystem(red, nav, seeds, random.Random(2499))[0]
    check(bool(rb), "RED ARM: st_tmpl names a MISSION SITE's node (the owner's 'at ALRIS'), "
          "the taken missions differ", "24.9, 24.11")
    j = img0.index(b"\x92\xE8", L0["st_tbrd"]) + 1           # xchg ax, dx; call ms_sanc
    red = mod("rrstn", patch=[("st_tbrd", j - L0["st_tbrd"], b"\xB0\xFF\x90")])  # al = none
    rb = insystem(red, nav, seeds, random.Random(2499))[0]
    check(bool(rb), "RED ARM: `board N` names a MISSION SITE's node before the accept (no "
          "anchor found ahead of time), the offer and the taken mission differ", "24.9, 24.11")
    bad, n = shortstep(nav, seeds)
    check(not bad and n, "%d SHORT steps fired at their stand-off: NAV's ne_fire sets no WHERE YOU "
          "HAVE BEEN bit for a STEP (rrenc.fire_sets_bit) - the place stays unvisited, its `!` "
          "no `.`" % n, "23.5.5, 17.12.1.4: " + "; ".join(bad))
    bad, n, ne, nn = arrivestep(nav, seeds)
    check(not bad and n and ne and nn, "%d ARRIVE steps fired on an arrival: at %d places with a "
          "record waiting NAV's si_tick withholds the place's WHERE YOU HAVE BEEN bit (NE_KEEP, "
          "rrenc.arrival_sets_bit) and the next arrival fires the encounter the step pre-empted; "
          "at %d with none (a miss, nothing to roll) the step's arrival sets it"
          % (n, ne, nn), "23.5.5.1: " + "; ".join(bad))
    # RED ARM (23.5.5.1): si_tick's withhold made never (`je .kp` -> 2 NOPs) - the
    # step's arrival sets the bit, the encounter is used up
    LNV = I.labels(os88build.at("build/rrnav.lst"))
    nimg2 = open(os88build.at("build/rrnav.bin"), "rb").read()
    jk = nimg2.index(b"\xA0" + struct.pack("<H", K["RRST_NAV"] + 134 + 42), LNV["si_tick"]) + 6
    assert nimg2[jk] == 0x74                    # (mov al, [NE_KEEP]; dec ax; cmp al, cl; je .kp)
    redk = mod("rrnav", patch=[("si_tick", jk - LNV["si_tick"], b"\x90\x90")])
    redk.verb(K["RRV_INIT"])
    check(bool(arrivestep(redk, seeds[:2], limit=3)[0]), "RED ARM: si_tick setting the bit at a "
          "step's arrival uses up the place's encounter", "23.5.5.1")
    # RED ARM (23.5.5.1, 2026-12-15): ne_entry's NOTHING WAITS arm (.no: call ne_mfind;
    # jnc .h) sent to .hit instead - NE_KEEP whenever a step fires, the 2026-12-14 rule:
    # a place where nothing waits never gets its '.'
    jn = nimg2.index(b"\x07\xF9\xC3", LNV["ne_entry"]) - 2             # jnc .h; pop es; stc; ret
    assert nimg2[jn] == 0x73 and nimg2[jn - 3] == 0xE8
    jh = nimg2.index(b"\x50\xA0" + struct.pack("<H", K["RRST_NAV"] + 134 + 12), LNV["ne_entry"])
    assert jh < jn                                                      # (.hit: push ax; mov al, [NE_I])
    redn = mod("rrnav", patch=[("ne_entry", jn + 1 - LNV["ne_entry"], bytes([(jh - (jn + 2)) & 0xFF]))])
    redn.verb(K["RRV_INIT"])
    check(bool(arrivestep(redn, seeds[:2], limit=3)[0]), "RED ARM: NE_KEEP at every step's fire "
          "leaves a place where nothing waits without its '.'", "23.5.5.1 (2026-12-15)")
    # RED ARMS
    L = I.labels(os88build.at("build/rrstn.lst"))
    img = open(os88build.at("build/rrstn.bin"), "rb").read()
    j = img.index(bytes([0x80, 0x3E]), L["ms_place"])      # cmp byte [ms_h + 1], MS_BACKP
    while img[j + 4] != M.BACK_P:
        j = img.index(bytes([0x80, 0x3E]), j + 1)
    red = mod("rrstn", patch=[("ms_place", j + 4 - L["ms_place"], bytes([200]))])
    rb, _, _ = offers(red, seeds[:2], random.Random(24))
    check(bool(rb), "RED ARM: BACK_P doctored to 200, the offers differ",
          "the backward draw is not tested - the row cannot fail")
    j = img.index(bytes([0x3C, M.BACK_MAX, 0x77]), L["ms_cand"])     # cmp al, MS_BACKMAX
    red = mod("rrstn", patch=[("ms_cand", j + 1 - L["ms_cand"], bytes([3]))])
    rb, _, _ = offers(red, seeds[:2], random.Random(24))
    check(bool(rb), "RED ARM: MS_BACKMAX doctored to 3 (24.4.1.3: any depth back), the offers "
          "differ", "the one-lane-back rule is not tested - the row cannot fail")
    j = img.index(bytes([0x02, 0x26]), L["ms_lanes"])       # add ah, [ms_hdr + MD_LIMIT]
    red = mod("rrstn", patch=[("ms_lanes", j - L["ms_lanes"], bytes([0x2A]))])
    rb, _, _, _ = chains(red, seeds[:2], random.Random(241))
    check(bool(rb), "RED ARM: ms_lanes subtracts the slack, the log differs",
          "the lanes are not tested - the row cannot fail")
    # (24.9.4) THE SYSTEM'S CAP's red arms: the cap, the rotation's salt
    j = img.index(bytes([0xB8, M.BOARD_CAP, 0x00]), L["st_bquota"])     # mov ax, MS_BCAP
    red = mod("rrstn", patch=[("st_bquota", j + 1 - L["st_bquota"], bytes([M.BOARD_CAP + 2]))])
    rb = boards(red, seeds[:2], random.Random(249))[0]
    check(bool(rb), "RED ARM: MS_BCAP doctored to %d, the boards differ" % (M.BOARD_CAP + 2),
          "24.9.4: the cap is not tested - the row cannot fail")
    j = img.index(bytes([0xB0, M.CAP_SALT]), L["st_bquota"])            # mov al, MS_CAPSALT
    red = mod("rrstn", patch=[("st_bquota", j + 1 - L["st_bquota"], bytes([M.CAP_SALT ^ 0x5A]))])
    rb = boards(red, seeds[:2], random.Random(249))[0]
    check(bool(rb), "RED ARM: the cap's rotation salt doctored, the boards differ",
          "24.9.4: the rotation is not tested - the row cannot fail")
    # (23.18.7) st_bgr made `stc; ret` (the guaranteed meeting never takes
    # the row): the boards differ from Run.board's
    red = mod("rrstn", patch=[("st_bgr", 0, b"\xF9\xC3")])
    rb = boards(red, seeds[:2], random.Random(249))[0]
    check(bool(rb), "RED ARM: the guaranteed meeting's row never taken (st_bgr stc), the boards "
          "differ", "23.18.7: the board's arm is not tested - the row cannot fail")
    j = img.index(bytes([0xB4, 0x80]), L["st_bget"])     # mov ah, 80h (the group)
    red = mod("rrstn", patch=[("st_bget", j + 1 - L["st_bget"], bytes([0x00]))])
    rb = boards(red, seeds[:2], random.Random(249))[0]
    check(bool(rb), "RED ARM: the board's rows 1-2 drawn from the IN-SYSTEM group, the boards differ",
          "the board's groups are not tested - the row cannot fail")
    # (24.4.5) the MISSION SITES' red arms
    j = img.index(bytes([0x80, 0xF4, M.MSITE_SALT >> 8]), L["ms_snew"])   # xor ah, MS_SSALT >> 8
    red = mod("rrstn", patch=[("ms_snew", j + 2 - L["ms_snew"], bytes([0x41]))])
    rb = chains(red, seeds[:2], random.Random(241))[0]
    check(bool(rb), "RED ARM: ms_snew's salt doctored, the site table differs",
          "the MISSION SITE's seed is not tested - the row cannot fail")
    # (ms_sfree is NAV's since the size pass: STN far-calls it, rrnavx.inc)
    NL = I.labels(os88build.at("build/rrnav.lst"))
    nimg = open(os88build.at("build/rrnav.bin"), "rb").read()
    j = nimg.index(bytes([0x26, 0x80, 0x0C, 0x80]), NL["ms_sfree"])      # or byte [es:si], SIF_SPENT
    red = mod("rrstn", navpatch=[("ms_sfree", j + 3 - NL["ms_sfree"], bytes([0]))])
    rb = chains(red, seeds[:2], random.Random(242), spend=True)[0]
    check(bool(rb), "RED ARM: ms_sfree spends nothing, HERE's record differs",
          "the release's spend is not tested - the row cannot fail")
    j = nimg.index(bytes([0x26, 0xC6, 0x85]), j) + 5    # mov byte [es:MS_RT + 1 + di], (HELD)
    S_ = M.rrsite()
    check(nimg[j] == S_.K_MSN | S_.ST_SPENT << 6, "ms_sfree's HELD write found")
    red = mod("rrstn", navpatch=[("ms_sfree", j - NL["ms_sfree"], bytes([0]))])
    rb = chains(red, seeds[:2], random.Random(242), spend=True)[0]
    check(bool(rb), "RED ARM: ms_sfree frees a site HERE still holds (the owner's '+NPW[???'), "
          "the site table differs", "24.4.5")
    j = img.index(bytes([0xE8]), L["ms_offer"])
    while struct.unpack("<h", img[j + 1:j + 3])[0] + j + 3 != L["ms_sfind"]:
        j = img.index(bytes([0xE8]), j + 1)                 # call ms_sfind; jc .x
    red = mod("rrstn", patch=[("ms_offer", j + 3 - L["ms_offer"], b"\x90\x90")])
    rb = fulls(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ms_offer's full-table refusal made a no-op, the offers differ",
          "NO PLACE FOR IT is not tested - the row cannot fail")
    LN = I.labels(os88build.at("build/rrnav.lst"))
    nimg = open(os88build.at("build/rrnav.bin"), "rb").read()
    j = nimg.index(bytes([0x34, 0x80]), LN["ne_mfind"])     # xor al, SI_RT
    red = mod("rrnav", patch=[("ne_mfind", j + 1 - LN["ne_mfind"], bytes([0x81]))])
    red.verb(K["RRV_INIT"])
    rb = msnav(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ne_mfind's site id doctored, the arrivals differ",
          "the MISSION SITE's POI is not tested - the row cannot fail")
    # .vis: push es; mov es, [NE_ESEG] - falling into .no: call ne_mfind; jnc .h; pop es;
    # .no0: stc; ret (23.5.5.1, 2026-12-15) - the push and the mov made `jmp short .no0`
    j = nimg.index(b"\x07\xF9\xC3", LN["ne_entry"]) - 5             # (the call)
    assert struct.unpack("<h", nimg[j + 1:j + 3])[0] + j + 3 == LN["ne_mfind"] \
        and nimg[j - 5:j - 3] == b"\x06\x8E"
    red = mod("rrnav", patch=[("ne_entry", j - 5 - LN["ne_entry"], b"\xEB\x09\x90\x90\x90")])
    red.verb(K["RRV_INIT"])
    rb = msnav(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ne_entry's BEEN HERE arm answers no step, the arrivals differ",
          "the visited POI's log ask is not tested - the row cannot fail")
    rb = stranded(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ...and a step resolved to a visited POI never fires",
          "a stranded step is not tested - the row cannot fail")
    j = nimg.index(bytes([0xFE, 0xCE, 0x79]), LN["ne_mres"])  # dec dh; jns .t
    red = mod("rrnav", patch=[("ne_mres", j - LN["ne_mres"], b"\xB6\xFF")])  # mov dh, 0FFh
    red.verb(K["RRV_INIT"])
    rb = stranded(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ne_mres's tiers cut to the first, a step with every POI visited "
          "strands", "the tiers are not tested - the row cannot fail")
    j = nimg.index(bytes([0x80, 0xFB, K["ML_PLAYER"]]), LN["ne_mgone"])  # cmp bl, ML_PLAYER
    red = mod("rrnav", patch=[("ne_mgone", j + 2 - LN["ne_mgone"], bytes([M.LOG_N]))])
    red.verb(K["RRV_INIT"])
    rb = endgone(red, seeds[:1])[0]
    check(bool(rb), "RED ARM: ne_mgone's slot-6 test doctored, a lost END MISSION fight FAILS "
          "and the log differs", "25.8's retry is not tested - the row cannot fail")
    j = nimg.index(bytes([0xE8]), LN["ne_mhere"])
    while struct.unpack("<h", nimg[j + 1:j + 3])[0] + j + 3 != LN["ne_mfind"]:
        j = nimg.index(bytes([0xE8]), j + 1)                # call ne_mfind
    red = mod("rrnav", patch=[("ne_mhere", j - LN["ne_mhere"], b"\x90\x90\x90")])
    red.verb(K["RRV_INIT"])
    rb = mhere(red, seeds[:2], random.Random(2444))[0]
    check(bool(rb), "RED ARM: ne_mhere resolves nothing, the log differs",
          "the in-system resolution is not tested - the row cannot fail")
    j = nimg.index(bytes([0xEB, 0x07, 0x58, 0x50]), LN["ne_fire"])   # jmp short .l (a STEP)
    red = mod("rrnav", patch=[("ne_fire", j - LN["ne_fire"], b"\x90\x90")])
    red.verb(K["RRV_INIT"])
    rb = shortstep(red, seeds[:2])[0]
    check(bool(rb), "RED ARM: ne_fire sets a STEP's bit, a SHORT step's stand-off marks its "
          "place BEEN AT", "23.5.5's step rule is not tested - the row cannot fail")
    print("t_regulus_msnmod: %d galaxies in %.1f s" % (len(seeds), time.time() - t0))
    done("regulus-msn-exact")


if __name__ == "__main__":
    main()
