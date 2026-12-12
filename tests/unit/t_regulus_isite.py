#!/usr/bin/env python3
"""t_regulus_isite - Regulus Run's INTEL x SITES join (REGULUS-SPEC 22.14
in docs/REGULUS-SPEC.md) as ASSEMBLED equals its reference, on an 8086
emulated by unicorn (the row `regulus-intel-sites`).

Host only, no MartyPC: t_regulus_intel's harness - the built modules' own
code called by label off their listings - on galaxies made by rrgal.new_run,
their sites' states mixed and run-time records added:

  * NAV's si_dig (NEW RUN, SELFTEST door 1) writes rrsite.digest into
    RRRN_SDIG, every node's generated kinds;
  * STN's st_tlearn with SITE and SITES (alone and with STATS / PRICES), for
    every WHERE: the node (rrgal.intel_pick with rrsite.hidden), the intel
    bytes, the site table (rrsite.learn_kinds), the foot's words
    (rrsite.said or the chart's word) and the link's RRSL_SITE at HERE;
  * STN's st_tsite (a talk's `site KIND WHERE [known]`): the node with ROOM
    (rrtalk.site_node), the record rrsite.add makes (holder, seed), the
    words when known;
  * SCR's INTEL page (nv_ginfo's .ipl, every nv_gln caught): lines 1 to 3
    equal rrgal.intel_lines(run=...) - line 3 rrsite.known_words;
  * SCR's in_bcn (S on a BEACON): rrgal.beacon_read - the intel bytes, the
    link, NAV's line `CHART: NAME`; a second read, a site's beacon and a
    run-less system change nothing;
  * NAV's si_tick with RRSIQ_SHOW: every KNOWN / VISITED site of HERE not in
    the record appended in id order (rrsite.append), the segment LOST;
  * RED ARMS, each doctored in the image, must differ: si_dig's shift, the
    learn's HIGH VALUE threshold, the new site's seed, line 3's VISITED,
    the beacon's WHERE, the show's id range.

    python3 tests/unit/t_regulus_isite.py [--seeds N]
"""
import os
import random
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrgal as G                                           # noqa: E402
import rrship as R                                           # noqa: E402
import rrsite as S                                          # noqa: E402
import rrtalk as T                                          # noqa: E402
import t_regulus_intel as I                                 # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_IP,
                               UC_X86_REG_SP, UC_X86_REG_SS)

K = I.K
MOD, STATE, SCENE, STK, RET = I.MOD, I.STATE, I.SCENE, I.STK, I.RET
RUN = K["RRST_RUN"]
SYS = K["RRST_SYS"]
RSIZE = K["RRRN_SIZE"]
TAB = RUN + K["RRRN_SITES"]
SDIG = G.run_at("run_sdig")
LSITE = K["RRSL"] + K["RRSL_SITE"]
LINTEL = K["RRSL"] + K["RRSL_INTEL"]
LLOSS = K["RRSL"] + K["RRSL_LOSS"]
SHERE = RUN + K["RRRN_LANE"] + K["RRLN_SHERE"]
REC_FLAGS = K["RRST_REC"] + K["RRSR_FLAGS"]
SEEDS = 6
WHERES = I.WHERES


def lst(name):
    return os88build.at("build/%s.lst" % name)


def imm_at(name, sym):
    """an equate's value off the instruction `mov di, <sym>` (BF[xxxx])"""
    for ln in open(lst(name)):
        if re.search(r"mov di, %s\s*(;|$)" % re.escape(sym), ln):
            m = re.search(r"BF\[([0-9A-F]{4})\]", ln)
            if m:
                return int(m.group(1)[2:] + m.group(1)[:2], 16)
    raise SystemExit("t_regulus_isite: no `mov di, %s` in %s" % (sym, name))


def local_at(name, glob, loc):
    """a local label's offset: the first `.loc:` after `glob:`"""
    L = open(lst(name)).read().split("\n")
    k = next(i for i, ln in enumerate(L) if re.search(r"\s%s:(\s|$)" % glob, ln))
    k = next(i for i in range(k, len(L)) if re.search(r"\s\.%s:(\s|$)" % loc, L[i]))
    for j in range(k, k + 8):
        a = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[j])
        if a:
            return int(a.group(1), 16)
    raise SystemExit("t_regulus_isite: no %s.%s" % (glob, loc))


def find(name, lab, pat, span=600):
    """the offset of `pat` inside routine `lab` of a module's image"""
    img = open(os88build.at("build/%s.bin" % name), "rb").read()
    at = I.labels(lst(name))[lab]
    j = img.find(pat, at, at + span)
    if j < 0:
        raise SystemExit("t_regulus_isite: %s not in %s" % (pat.hex(), lab))
    return lab, j - at


def call(m, off, regs=(), ds_state=False):
    """a near call to offset `off` with registers; DS ours, ES STATE"""
    mu = m.mu
    mu.reg_write(UC_X86_REG_SS, STK)
    mu.reg_write(UC_X86_REG_SP, RET - 2)
    mu.mem_write((STK << 4) + RET - 2, struct.pack("<H", RET))
    for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE if ds_state else MOD),
                 (UC_X86_REG_ES, MOD if ds_state else STATE)) + tuple(regs):
        mu.reg_write(r, v)
    mu.reg_write(UC_X86_REG_IP, off)
    mu.emu_start((MOD << 4) + off, (MOD << 4) + RET, count=50000000)


def scene(m, off, n):
    return bytes(m.mu.mem_read((SCENE << 4) + off, n))


def sput(m, off, b):
    m.mu.mem_write((SCENE << 4) + off, bytes(b))


def mixed(blk, g, rnd):
    """the block, RUN-sized: every node's generated sites' states mixed, a
    few run-time records, and the digest NAV would have written"""
    run = bytearray(blk) + bytearray(RSIZE - len(blk))
    nn = len(g["nodes"])
    for i in range(nn):
        o = G.run_at("run_sites") + i
        run[o] = 0
        for k in range(len(S.gen_sites(run, i))):
            run[o] |= rnd.choice((0, 0, 0, 1, 2, 3)) << (2 * k)
    for _ in range(rnd.randrange(0, 7)):
        nd, kind = rnd.randrange(nn), rnd.randrange(1, S.NGEN + 1)
        S.add(run, nd, kind, S.site_faction(run, nd, kind), 0, rnd.randrange(65536),
              rnd.choice((S.ST_HIDDEN, S.ST_HIDDEN, S.ST_KNOWN, S.ST_VISITED)))
    struct.pack_into("<32H", run, SDIG, *S.digest(run))
    return run


def put(m, run, here, visited, intel):
    I.put_run(m, run, here, visited, intel)
    sput(m, LSITE, b"\0\0")
    sput(m, LINTEL, b"\0")


# ------------------------------------------------------------------ NAV
def digests(nav, seeds):
    bad = []
    for gs in seeds:
        nav.verb(K["RRV_SELFTEST"], gs, 1 << 8)
        g, blk, _ = G.new_run(gs)
        got = list(struct.unpack("<32H", nav.st(RUN + SDIG, 64)))
        want = S.digest(bytearray(blk) + bytearray(RSIZE - len(blk)))
        if got != want:
            k = next(i for i in range(32) if got[i] != want[i])
            bad.append("%04X node %d: digest guest %04X rrsite %04X" % (gs, k, got[k], want[k]))
    return bad


def rec_ids(rec):
    return {S.rec_poi(rec, p)[11] for p in range(rec[3]) if S.is_site(S.rec_poi(rec, p))}


def shows(nav, seeds, rnd):
    """si_tick with RRSIQ_SHOW at the home -> (bad, sites appended)"""
    bad, n = [], 0
    hv = I.labels(lst("rrnav"))
    for gs in seeds:
        nav.verb(K["RRV_SELFTEST"], gs, 1 << 8)
        g = G.galaxy(gs)
        h = g["home"]
        run = bytearray(nav.st(RUN, RSIZE))
        rec = nav.st(SYS, 512)
        rec = rec[:S.rec_len(bytearray(rec))]
        for s in S.list_sites(run, h):
            if s[2] == S.ST_HIDDEN and rnd.random() < 0.8:
                S.state_put(run, h, s[0], rnd.choice((S.ST_KNOWN, S.ST_VISITED)))
        have = {s[1] for s in S.list_sites(run, h)}
        for kind in rnd.sample([k for k in S.KINDS if k not in have], 2):
            S.add(run, h, kind, S.site_faction(run, h, kind), 0, rnd.randrange(65536),
                  rnd.choice((S.ST_KNOWN, S.ST_HIDDEN)))
        nav.poke(RUN, run)
        nav.poke(REC_FLAGS, [0])
        here = nav.st(K["RRST_NAV"] + NVB_HERE, 1)
        nav.poke(SHERE, here)
        sput(nav, LSITE, struct.pack("<H", K["RRSIQ_SHOW"]))
        nav.verb(K["RRV_SELFTEST"], 0, 5 << 8)
        want = rec
        for s in S.list_sites(run, h):
            if s[2] in (S.ST_KNOWN, S.ST_VISITED) and s[0] not in rec_ids(want):
                w2 = S.append(want, s[1], s[0], s[3], s[4])
                if w2 is not None:
                    want = w2
        got = nav.st(SYS, 512)
        grew = want[3] - rec[3]
        n += grew
        lost = nav.st(REC_FLAGS, 1)[0] & K["RRSRF_LOST"]
        if got[:len(want)] != want or bool(lost) != bool(grew) or scene(nav, LSITE, 2) != b"\0\0":
            k = next((j for j in range(len(want)) if got[j] != want[j]), len(want))
            bad.append("%04X home %d: the record byte %d guest %s rrsite %s (LOST %d, %d shown)"
                       % (gs, h, k, got[k:k + 8].hex(), want[k:k + 8].hex(), bool(lost), grew))
        del hv
        hv = None
    return bad, n


# ------------------------------------------------------------------ STN
def learns(stn, seeds, rnd):
    """st_tlearn with SITE / SITES against rrgal + rrsite -> (bad, cases, learned)"""
    bad, n, got_any = [], 0, 0
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        nn = len(g["nodes"])
        for _ in range(6):
            run = mixed(blk, g, rnd)
            here = rnd.randrange(nn)
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.2}
            intel = [rnd.choice((0, 0, 1, 2, 3, 4)) for _ in range(32)]
            for w in WHERES:
                where = G.intel_where(w)
                for kinds in (4, 12, 5, 6, 13):
                    put(stn, run, here, visited, intel)
                    stn.mu.mem_write((MOD << 4) + stn.L["st_tleft"], b"\0")
                    stn.mu.reg_write(UC_X86_REG_BX, where << 8 | kinds)
                    stn.near_keep("st_tlearn")
                    rr, ri = bytearray(run), list(intel)
                    want = G.intel_pick(g, gs, here, where, kinds, visited, ri,
                                        lambda x: S.hidden(rr, x))
                    learned = []
                    if want is None:
                        ws = T.NOTHING
                    else:
                        G.intel_grant(want, kinds, here, visited, ri)
                        learned = S.learn_kinds(rr, want, kinds & G.IN_ALLS)
                        nm = g["nodes"][want]["name"]
                        ws = (next(w_ for b, w_ in T.INTEL_SAID if kinds & b) + nm
                              if kinds & 3 else S.said(nm[:8], learned))
                    n += 1
                    got_any += len(learned)
                    said = stn.mine("st_s_tlrn", 21).split(b"\0")[0].decode()
                    gi = list(stn.st(RUN + K["RRRN_INTEL"], 32))
                    gt = stn.st(TAB, S.TABLE_BYTES)
                    wt = bytes(rr[G.run_at("run_sites"):G.run_at("run_sites") + S.TABLE_BYTES])
                    link = scene(stn, LSITE, 2) == struct.pack("<H", K["RRSIQ_SHOW"])
                    wl = bool(learned) and want == here
                    if said != ws[:20] or gi != ri[:32] or gt != wt or link != wl:
                        bad.append("%04X here %d %s kinds %d: node %s; said %r / %r; intel %s; "
                                   "table %s; link %d / %d" % (
                                       gs, here, w, kinds, want, said, ws[:20], gi == ri[:32],
                                       gt == wt, link, wl))
                    if len(bad) > 3:
                        return bad, n, got_any
    return bad, n, got_any


def sites(stn, seeds, rnd):
    """st_tsite: `site KIND WHERE [known]` -> (bad, cases, made)"""
    bad, n, made = [], 0, 0
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        nn = len(g["nodes"])
        for _ in range(4):
            run = mixed(blk, g, rnd)
            here = rnd.randrange(nn)
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.2}
            intel = [rnd.choice((0, 1, 2, 3)) for _ in range(32)]
            for w in WHERES:
                where = G.intel_where(w)
                kind = rnd.randrange(1, S.NGEN + 1)
                known = rnd.choice((0, 0x80))
                put(stn, run, here, visited, intel)
                stn.mu.mem_write((MOD << 4) + stn.L["st_s_tlrn"], b"\0")
                stn.mu.reg_write(UC_X86_REG_BX, where << 8 | kind | known)
                stn.near_keep("st_tsite")
                rr = bytearray(run)
                nd = G.intel_pick(g, gs, here, where, G.IN_ROOM, visited, list(intel),
                                  lambda x: S.room(rr, x, kind))
                ws = ""
                if nd is not None:
                    S.add(rr, nd, kind, S.site_faction(rr, nd, kind), 0, S.site_seed(gs, nd, kind),
                          S.ST_KNOWN if known else S.ST_HIDDEN)
                    made += 1
                    if known:
                        ws = S.said(g["nodes"][nd]["name"][:8], [(0, kind)])
                n += 1
                said = stn.mine("st_s_tlrn", 21).split(b"\0")[0].decode()
                gt = stn.st(TAB, S.TABLE_BYTES)
                wt = bytes(rr[G.run_at("run_sites"):G.run_at("run_sites") + S.TABLE_BYTES])
                link = scene(stn, LSITE, 2) == struct.pack("<H", K["RRSIQ_SHOW"])
                wl = nd is not None and bool(known) and nd == here
                if said != ws or gt != wt or link != wl:
                    bad.append("%04X here %d %s kind %d%s: node %s; said %r / %r; table %s / %s; "
                               "link %d / %d" % (gs, here, w, kind, " known" if known else "", nd,
                                                 said, ws, gt[32:].hex(), wt[32:].hex(), link, wl))
                if len(bad) > 3:
                    return bad, n, made
    return bad, n, made


# ------------------------------------------------------------------ SCR
class Lines(object):
    """SCR with nv_gln caught: each line's words, then nv_gl0 (no drawing)"""
    def __init__(self, patch=()):
        L = I.labels(lst("rrscr"))
        rel = L["nv_gl0"] - (L["nv_gln"] + 3)
        self.m = I.Mod("rrscr", patch=[("nv_gln", 0, b"\xE9" + struct.pack("<h", rel))]
                       + list(patch))
        self.tb = imm_at("rrscr", "nv_gtb")
        self.sel = I.equ_at(lst("rrscr"), "nv_gsel")
        self.at = I.equ_at(lst("rrscr"), "nv_gat")
        self.ipl = local_at("rrscr", "nv_ginfo", "ipl")
        self.got = {}
        self.m.mu.hook_add(UC_HOOK_CODE, self._ln, begin=(MOD << 4) + L["nv_gln"],
                           end=(MOD << 4) + L["nv_gln"])

    def _ln(self, uc, addr, size, ud):
        ln = uc.reg_read(UC_X86_REG_AX) & 0xFF
        b = bytes(uc.mem_read((MOD << 4) + self.tb, 64)).split(b"\0")[0]
        self.got[ln] = bytes(c & 0x7F for c in b).decode("latin-1")

    def lines(self, sel, here):
        self.got = {}
        self.m.mu.mem_write((MOD << 4) + self.sel, bytes([sel, here]))
        assert self.at == self.sel + 1
        call(self.m, self.ipl)
        return [self.got.get(i, "?").rstrip() for i in (1, 2, 3)]


def pages(sc, made, rnd):
    """the INTEL page's lines against rrgal.intel_lines -> (bad, cases, sites said)"""
    bad, n, said = [], 0, 0
    for gs, (g, blk, ks) in made.items():
        nn = len(g["nodes"])
        sbs = [I.node_sys(g, i) for i in range(nn)]
        for _ in range(3):
            run = bytearray(mixed(blk, g, rnd))
            for i, k in enumerate(ks):          # (every node STAMPED, as NAV's
                struct.pack_into("<H", run, G.run_at("run_mkey") + 2 * i, k)    # fa_stamp
                run[G.run_at("run_mkind") + i] = R.market_kinds(sbs[i])         # leaves it:
                run[G.run_at("run_mnear") + i] = R.market_near(sbs[i])          # 28.18.4)
                run[G.run_at("run_mplan") + i] = R.market_plan(sbs[i])
            run = bytes(run)
            here = rnd.randrange(nn)
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.25}
            intel = [rnd.choice((0, 0, 1, 2, 3)) for _ in range(32)]
            put(sc.m, run, here, visited, intel)
            for sel in range(nn):
                got = sc.lines(sel, here)
                want = [x.rstrip() for x in G.intel_lines(g, gs, visited, here, sel, intel,
                                                         ks, run=run)]
                n += 1
                said += "NONE KNOWN" not in want[2]
                if got != want:
                    bad.append("%04X node %d: guest %r rrgal %r" % (gs, sel, got, want))
                    if len(bad) > 3:
                        return bad, n, said
    return bad, n, said


def beacons(scr, seeds, rnd):
    """in_bcn against rrgal.beacon_read -> (bad, charted)"""
    bad, charted = [], 0
    off = scr.L["in_bcn"]
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        nn = len(g["nodes"])
        for t in range(10):
            here = rnd.randrange(nn)
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.3}
            intel = [rnd.choice((0, 0, 0, 1, 2, 3, 0x40)) for _ in range(32)]
            put(scr, blk, here, visited, intel)
            scr.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"]])
            p = rnd.randrange(4)
            site = t % 5 == 4                   # (a site's beacon: its own)
            scr.poke(SYS + 16 + 16 * p + 5, [7])
            scr.poke(SYS + 16 + 16 * p + 9, [3 if site else 0])
            sput(scr, LLOSS, bytes(20))
            call(scr, off, ((UC_X86_REG_BX, p << 8),))
            wi = list(intel)
            nd, pend = (None, False) if site else G.beacon_read(g, gs, here, visited, wi)
            charted += nd is not None
            gi = list(scr.st(RUN + K["RRRN_INTEL"], 32))
            line = scene(scr, LLOSS, 20).split(b"\0")[0].decode()
            wline = "CHART: " + g["nodes"][nd]["name"][:8] if nd is not None else ""
            link = scene(scr, LINTEL, 1)[0]
            if gi != wi[:32] or line != wline or link != int(pend):
                bad.append("%04X here %d POI %d%s: node %s; intel %s; line %r / %r; link %d / %d"
                           % (gs, here, p, " (a site's)" if site else "", nd, gi == wi[:32],
                              line, wline, link, pend))
            before = scr.st(RUN, RSIZE)         # read again: nothing
            sput(scr, LLOSS, bytes(20))
            call(scr, off, ((UC_X86_REG_BX, p << 8),))
            if scr.st(RUN, RSIZE) != before or scene(scr, LLOSS, 1) != b"\0":
                bad.append("%04X here %d: a second read changed something" % (gs, here))
            scr.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [0])
            scr.poke(RUN + K["RRRN_INTEL"], bytes(32))
            call(scr, off, ((UC_X86_REG_BX, p << 8),))
            if scr.st(RUN + K["RRRN_INTEL"], 32) != bytes(32):
                bad.append("%04X: a system out of a run was charted" % gs)
            if len(bad) > 3:
                return bad, charted
    return bad, charted


def takes(name="rrscr", patch=()):
    """(RR_ABI 116, REGULUS-SPEC 22.16.2) SCR's nv_sitet at HERE a site of each
    kind, a generated id and a run-time one: a talking kind's talk opened;
    TRAFFIC, CONTACT, DISTRESS SPENT at the open (rrsite.take_spent); FUEL
    DUMP, STASH, STORES not - TF_TAKEN cleared - and SPENT at the next frame
    only with TF_TAKEN set (cleared again); a HERE change forgets the note.
    -> ([what differs], cases)"""
    bad, n = [], 0
    nav = I.Mod("rrnav")
    nav.verb(K["RRV_INIT"])
    nav.verb(K["RRV_SELFTEST"], 0x2A17, 1 << 8)
    blk = bytearray(nav.st(RUN, G.run_at(G.RUN_KEPT)))
    node, p, q = 4, 9, 3
    tf = RUN + K["RRRN_TFLAGS"] + 1
    for kind in range(1, S.NKIND + 1):
        for sid in (1, S.SITE_RUNTIME | 2):
            run = bytearray(blk)
            run[K["RRRN_NODE"]] = node
            for k in range(S.RT_N):         # (the run-time record: node's, VISITED)
                run[G.run_at("run_sites") + S.GEN_BYTES + k * S.RT_BYTES + 1] = 0
            if sid & S.SITE_RUNTIME:
                a = G.run_at("run_sites") + S.GEN_BYTES + (sid & 0x7F) * S.RT_BYTES
                run[a], run[a + 1] = node, kind | S.ST_VISITED << 6
            else:
                S.state_put(run, node, sid, S.ST_VISITED)
            rec = bytearray(16 + 16 * 12)
            rec[3] = 12
            o = 16 + 16 * p
            rec[o + 5], rec[o + 9], rec[o + 11] = S.KINDS[kind][3], kind, sid
            m = I.Mod(name, patch=patch)
            m.poke(RUN, run)
            m.poke(SYS, rec)
            m.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"]])
            m.poke(K["RRST_NAV"] + NVB_HERE, [p])
            m.poke(tf, [0x80])
            m.near("nv_sitet")
            opened = m.st(K["RRST_PGREQ"], 1)[0] == 2
            talks = kind in S.TALK_OF
            take = kind in (S.K_FUEL, S.K_STASH, S.K_DEPOT)
            srec, srun = S.take_spent(bytes(run), bytes(rec), node, p)
            got = m.st(RUN, len(run)), m.st(SYS, len(rec))
            n += 1
            if take:
                want = (bytes(run[:tf - RUN]) + b"\0" + bytes(run[tf - RUN + 1:]), bytes(rec))
            elif talks:
                want = (srun[:tf - RUN] + b"\x80" + srun[tf - RUN + 1:], srec)
            else:
                want = (bytes(run[:tf - RUN]) + b"\x80" + bytes(run[tf - RUN + 1:]), bytes(rec))
            if opened != talks or got != want:
                bad.append("kind %d id %02X: at the open: talk %s, run %s, record %s" % (
                    kind, sid, opened, got[0] == want[0], got[1] == want[1]))
                continue
            if not take:
                continue
            m.poke(tf, [0x80])              # the taking choice made
            m.near("nv_sitet")
            got = m.st(RUN, len(run)), m.st(SYS, len(rec))
            want = (srun[:tf - RUN] + b"\0" + srun[tf - RUN + 1:], srec)
            lost = m.st(REC_FLAGS, 1)[0] & K["RRSRF_LOST"]
            if got != want or not lost:
                bad.append("kind %d id %02X: TF_TAKEN set: run %s, record %s, LOST %d" % (
                    kind, sid, got[0] == want[0], got[1] == want[1], bool(lost)))
            m = I.Mod(name, patch=patch)       # LEAVE IT, then away: forgotten
            m.poke(RUN, run)
            m.poke(SYS, rec)
            m.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"]])
            m.poke(K["RRST_NAV"] + NVB_HERE, [p])
            m.near("nv_sitet")
            m.poke(K["RRST_NAV"] + NVB_HERE, [q])
            m.near("nv_sitet")
            m.poke(tf, [0x80])
            m.near("nv_sitet")
            if m.st(SYS + o + 9, 1)[0] & S.SITEF_SPENT:
                bad.append("kind %d id %02X: the note kept past a HERE change" % (kind, sid))
    return bad, n


def nvb_here():
    for ln in open(os88build.at("build/rrgen/rrnav.inc")):
        m = re.match(r"NVB_HERE\s+equ\s+(\d+)", ln)
        if m:
            return int(m.group(1))
    raise SystemExit("t_regulus_isite: no NVB_HERE")


NVB_HERE = None


def main():
    global NVB_HERE
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    t0 = time.time()
    NVB_HERE = nvb_here()
    seeds = I.seedlist(nseeds)
    check(K["RRRN_SDIG"] == SDIG and K["RRIN_ROOM"] == G.IN_ROOM
          and K["RRIN_BEACON"] == G.IN_BEACON and K["RRRN_SIZE"] == G.run_layout(3)[1],
          "RRRN_SDIG, RRIN_ROOM, RRIN_BEACON and the RUN block's size are rrgal's",
          "REGULUS-SPEC 22.14: rrabi.inc and rrgal.py disagree")
    nav = I.Mod("rrnav")
    nav.verb(K["RRV_INIT"])
    bad = digests(nav, seeds)
    check(not bad, "%d galaxies: NAV's si_dig writes rrsite.digest (RRRN_SDIG)" % len(seeds),
          "22.14: " + "; ".join(bad))
    bad, n = shows(nav, seeds, random.Random(2214))
    check(not bad and n >= len(seeds), "RRSIQ_SHOW: %d sites of HERE appended in id order "
          "(rrsite.append), the segment LOST when any" % n, "22.8, 22.14: " + "; ".join(bad))
    stn = I.Mod("rrstn")
    bad, n, k = learns(stn, seeds, random.Random(2214))
    check(not bad and k, "%d cases (%d sites learned): STN's st_tlearn with SITE / SITES equals "
          "rrgal.intel_pick (rrsite.hidden), intel_grant, rrsite.learn_kinds and said, and the "
          "link at HERE" % (n, k), "21.15.3, 22.14: " + "; ".join(bad))
    bad, n, k = sites(stn, seeds, random.Random(2214))
    check(not bad and k, "%d cases (%d sites made): STN's st_tsite equals rrtalk.site_node and "
          "rrsite.add (holder, seed, state), said when known" % (n, k), "22.14: " + "; ".join(bad))
    _, _, made = I.keys(nav, seeds[:3])
    sc = Lines()
    bad, n, k = pages(sc, made, random.Random(2214))
    check(not bad and k, "%d INTEL pages (%d with sites known): SCR's lines 1 to 3 equal "
          "rrgal.intel_lines (line 3 rrsite.known_words)" % (n, k),
          "21.15.6, 22.14: " + "; ".join(bad))
    scr = I.Mod("rrscr")
    bad, k = beacons(scr, seeds, random.Random(2214))
    check(not bad and k, "BEACONS: %d charted - SCR's in_bcn equals rrgal.beacon_read, NAV's "
          "line CHART: NAME; once a node, never a site's, never out of a run" % k,
          "21.15.9, 22.14: " + "; ".join(bad))
    bad, n = takes()
    check(not bad and n, "TAKEN (22.16.2): SCR's nv_sitet at %d sites - a talk kind's talk "
          "opened, TRAFFIC / CONTACT / DISTRESS SPENT at the open, FUEL DUMP / STASH / STORES "
          "only when the talk set TF_TAKEN (rrsite.take_spent), the note forgotten at a HERE "
          "change" % n, "22.16: " + "; ".join(bad))
    lab, j = find("rrscr", "nv_sitet", b"\x80\xFB" + bytes([S.K_FUEL]))   # cmp bl, SI_FUEL
    red = [(lab, j + 2, bytes([S.K_RICH + 1]))]
    check(bool(takes(patch=red)[0]), "RED ARM: no kind deferred (the take kinds SPENT at the "
          "open), the takes differ", "the deferral is not tested - the row cannot fail")
    # RED ARMS: each doctored in the image, the comparison must fail
    red = I.Mod("rrnav", patch=[find("rrnav", "si_dig", b"\xB1\x04") + (b"\xB1\x03",)])
    red.verb(K["RRV_INIT"])
    check(bool(digests(red, seeds[:2])), "RED ARM: si_dig's shift 3, the digest differs",
          "the digest is not tested - the row cannot fail")
    lab, j = find("rrstn", "in_slearn", b"\x80\xFC" + bytes([S.HV_FIRST]))
    red = I.Mod("rrstn", patch=[(lab, j + 2, b"\x0F")])
    check(bool(learns(red, seeds, random.Random(2214))[0]),
          "RED ARM: the learn's HIGH VALUE threshold past every kind, the learns differ",
          "the one-site rule is not tested - the row cannot fail")
    lab, j = find("rrstn", "in_snew", b"\x88\xDC")         # mov ah, bl: the seed's node
    red = I.Mod("rrstn", patch=[(lab, j, b"\x88\xFC")])
    check(bool(sites(red, seeds, random.Random(2214))[0]),
          "RED ARM: the new site's seed without its node, the records differ",
          "the seed is not tested - the row cannot fail")
    ipl = local_at("rrscr", "nv_ginfo", "ip3")
    img = open(os88build.at("build/rrscr.bin"), "rb").read()
    j = img.find(b"\x80\xFA\x01", ipl, ipl + 80)         # cmp dl, 1: VISITED counted
    sl = I.labels(lst("rrscr"))
    red = Lines(patch=[("nv_ginfo", j - sl["nv_ginfo"] + 2, b"\x00")])
    check(bool(pages(red, dict(list(made.items())[:2]), random.Random(2214))[0]),
          "RED ARM: line 3 without the VISITED sites, the pages differ",
          "line 3 is not tested - the row cannot fail")
    lab, j = find("rrscr", "in_bcn", bytes([0xB3, G.IN_NEAR << 5 | 1]))
    red = I.Mod("rrscr", patch=[(lab, j + 1, bytes([G.IN_NEAR << 5 | 2]))])
    check(bool(beacons(red, seeds, random.Random(2214))[0]),
          "RED ARM: the beacon's draw on WHERE near 2, the charts differ",
          "the beacon's draw is not tested - the row cannot fail")
    lab, j = find("rrnav", "si_tick", b"\x80\xFC" + bytes([0x80 + S.RT_N]))
    red = I.Mod("rrnav", patch=[(lab, j + 2, b"\x01")])
    red.verb(K["RRV_INIT"])
    check(bool(shows(red, seeds, random.Random(2214))[0]),
          "RED ARM: the show trying id 0 alone, the records differ",
          "the show is not tested - the row cannot fail")
    print("t_regulus_isite: %d galaxies in %.1f s" % (len(seeds), time.time() - t0))
    done("regulus-intel-sites")


if __name__ == "__main__":
    main()
