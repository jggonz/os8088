#!/usr/bin/env python3
"""t_regulus_intel - Regulus Run's INTEL (REGULUS-SPEC 21.15 in
docs/REGULUS-SPEC.md) as ASSEMBLED equals its reference, on an 8086
emulated by unicorn (the row `regulus-intel`).

Host only, no MartyPC: the built modules' own code, called by label off
their listings (build/rrstn.lst, rrscr.lst, rrnav.lst), on galaxies made by
rrgal.new_run and poked into STATE's RUN block:

  * STN's in_pick (rrintel.inc: `learn`/`canlearn`'s place) equals
    rrgal.intel_pick for every WHERE (route, near 1..4, faction 1..6,
    goal, here, fuel) and KINDS (stats, prices, both) at random places,
    visited sets and intel bytes - the node or none, and the DRAW;
  * STN's in_grant equals rrgal.intel_grant: the intel byte, IN_PEND and
    the link's RRSL_INTEL; {PLACE} the node's name;
  * NAV's fa_stamp writes rrship.market_key for every node of the galaxy
    (door 2's system, then the stamp);
  * NAV's fa_stamp writes rrship.market_kinds, market_near and (28.18.4)
    market_plan beside the key;
  * SCR's in_market equals rrship.key_trade and role_prices, and the
    economy it leaves (PRODUCES, DEMANDS, NEEDED: the INTEL page's MAKES,
    WANTS and NEEDS, 28.18.6), for every keyed node;
  * NAV's in_resolve: the pending nodes stamped (their keys) - and their
    unstamped backward neighbours (28.18.5, fa_back) - IN_PEND and
    the link cleared, HERE's record (with its stamped byte 15s) restored
    byte for byte, the derived tables invalidated;
  * (25.2.1) NAV's fa_chart, ISKRA's map: the systems one lane on told
    (IN_STATS | IN_PRICES, IN_PEND and in_due where unstamped) equals
    rrship.chart_ahead for every card, random places, visited sets, intel
    bytes and stamped keys - and nothing for the other five cards;
  * (21.15.7) SCR's nv_news: the first hail's TF_NEWS is
    rrtalk.station_news (about one station in three), the other flags kept;
  * RED ARMS: the draw's LCG constant, a good's value, the key's POI,
    the resolution's restore, nv_news's rate and fa_chart's card and key
    test, each doctored in the
    image, must differ.

    python3 tests/unit/t_regulus_intel.py [--seeds N]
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
import rrship as R                                          # noqa: E402
import rrtalk as T                                          # noqa: E402
import rrprobe                                              # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS,  # noqa: E402
                               UC_X86_REG_DX, UC_X86_REG_ES, UC_X86_REG_FLAGS,
                               UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, SPINE, STK = 0x1000, 0x3000, 0x5000, 0x6000, 0x7000
NAVSEG = 0x9000                         # (NAV beside SCR: rrnavx.link)
SCRSEG = 0xA000                         # (SCR beside STN: its row 4, in_sent)
MSEGSEG = 0xC000                        # (REGULUS-SPEC 23.20) THE MISSION SEGMENT, the harnesses'
RET = 0xFFF0
RUN = K["RRST_RUN"]
SYS = K["RRST_SYS"]
KEPT = G.run_at(G.RUN_KEPT)
SEEDS = 6
NPRIV = K["RRST_NPRIV"]                 # rrnavq.inc: NP = RRST_NPRIV, NP_TAG 0, NP_BTAG 8


def labels(lst):
    """name -> offset, every label in a listing"""
    out = {}
    L = open(lst).read().split("\n")
    for k, ln in enumerate(L):
        m = re.search(r"\s([a-z_][a-z_0-9]*):(\s|$)", ln)
        if not m or ";" in ln[:m.start()] or "'" in ln[:m.start()]:
            continue
        for j in range(k, min(k + 8, len(L))):
            a = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[j])
            if a:
                out.setdefault(m.group(1), int(a.group(1), 16))
                break
    return out


def equ_at(lst, name):
    """a bss equate's offset, off an instruction that names it alone: the
    bracketed address in its bytes (`mov byte [st_tleft], 0`: C606[1FB5]00)"""
    for ln in open(lst):
        if re.search(r"\[%s\]" % re.escape(name), ln.split(";")[0]):
            m = re.search(r"\[([0-9A-F]{4})\]", ln)
            if m:
                return int(m.group(1)[2:] + m.group(1)[:2], 16)
    raise SystemExit("t_regulus_intel: no [%s] in %s" % (name, lst))


class Mod(object):
    """a module's image in unicorn: near calls by label, DS = ours or STATE"""
    def __init__(self, name, patch=None, navpatch=None):
        img = bytearray(open(os88build.at("build/%s.bin" % name), "rb").read())
        self.L = labels(os88build.at("build/%s.lst" % name))
        if name == "rrstn":
            self.L["st_tleft"] = equ_at(os88build.at("build/rrstn.lst"), "st_tleft")
        for lab, delta, b in (patch or ()):
            img[self.L[lab] + delta:self.L[lab] + delta + len(b)] = b
        self.img = bytes(img)
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, bytes(img) + bytes(bss + 64))
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        self.verbs = [struct.unpack_from("<H", img, K["RRH_VERBS"] + 2 * v)[0]
                      for v in range(img[K["RRH_NVERBS"]])]
        c = (MOD << 4) + ctx
        mu.mem_write(c, struct.pack("<HHHHHHHH", STATE, SCENE, 0, 0, 0, 0, SPINE, SPINE))
        g = bytearray(K["RRG_SIZE"])
        g[K["RRG_MODE"]], g[K["RRG_FMT"]] = 4, 2
        for n, v in (("RRG_VW", 256), ("RRG_VH", 128), ("RRG_FX", 256), ("RRG_FY", 213),
                     ("RRG_SH", 200), ("RRG_SW", 320)):
            struct.pack_into("<H", g, K[n], v)
        mu.mem_write(c + K["RRC_GEOM"], bytes(g))
        if name == "rrscr":     # NAV beside it: SCR far-calls NAV's exports (17.21.1)
            import rrnavx
            b = os.path.dirname(os88build.at("build/rrnav.bin"))
            nav = bytearray(open(os.path.join(b, "rrnav.bin"), "rb").read())
            self.NL = labels(os.path.join(b, "rrnav.lst"))
            for lab, delta, pb in (navpatch or ()):   # (a red arm in NAV's half)
                nav[self.NL[lab] + delta:self.NL[lab] + delta + len(pb)] = pb
            rrnavx.link(mu.mem_write, bytes(img), MOD, NAVSEG, b,
                        os88build.at("build/rrscr.lst"), bytes(nav))
        if name == "rrstn":     # NAV beside it: STN far-calls NAV's sr_find, sr_make,
            import rrnavx       # in_hash and ms_end (rrnavx.inc's state and peer rows)
            b = os.path.dirname(os88build.at("build/rrnav.bin"))
            nav = bytearray(open(os.path.join(b, "rrnav.bin"), "rb").read())
            self.NL = labels(os.path.join(b, "rrnav.lst"))
            for lab, delta, pb in (navpatch or ()):   # (a red arm in NAV's half)
                nav[self.NL[lab] + delta:self.NL[lab] + delta + len(pb)] = pb
            rrnavx.link(mu.mem_write, bytes(img), MOD, NAVSEG, b, nav=bytes(nav), peer=True,
                        navctx=struct.pack("<HHHHHHHH", STATE, SCENE, 0, 0, 0, 0, SPINE, SPINE))
            scr = open(os.path.join(b, "rrscr.bin"), "rb").read()    # ...and SCR: STN
            sb = struct.unpack_from("<H", scr, K["RRH_BSS"])[0]      # far-calls its in_sent
            mu.mem_write(SCRSEG << 4, scr + bytes(sb + 64))          # (rrtrade.inc's row 4)
            jt = struct.unpack_from("<H", scr, K["RRH_VERBS"] + 2 * K["RRV_SCR_XJT"])[0]
            mu.mem_write(c + K["RRC_LSCR"], struct.pack("<HHH", jt, SCRSEG, SCRSEG))
        mu.mem_write(SPINE << 4, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))
        mu.mem_write((SPINE << 4) + 0x10, bytes([0x90]))
        mu.hook_add(UC_HOOK_INTR, lambda uc, n, ud: uc.reg_write(UC_X86_REG_AX, 0))

    def near(self, lab, ax=0, dx=0, ds_state=False):
        """-> (AX, CF)"""
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, RET - 2)
        mu.mem_write((STK << 4) + RET - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE if ds_state else MOD),
                     (UC_X86_REG_ES, MOD if ds_state else STATE),
                     (UC_X86_REG_AX, ax), (UC_X86_REG_DX, dx), (UC_X86_REG_FLAGS, 2)):
            mu.reg_write(r, v)
        off = self.L[lab]
        mu.reg_write(UC_X86_REG_IP, off)
        mu.emu_start((MOD << 4) + off, (MOD << 4) + RET, count=50000000)
        return mu.reg_read(UC_X86_REG_AX), mu.reg_read(UC_X86_REG_FLAGS) & 1

    def near_keep(self, lab):
        """a near call with the registers as they stand (DS ours, ES STATE)"""
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, RET - 2)
        mu.mem_write((STK << 4) + RET - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, STATE)):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + self.L[lab], (MOD << 4) + RET, count=50000000)

    def verb(self, v, ax=0, dx=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 4)
        mu.mem_write((STK << 4) + 0xFFF0 - 4, struct.pack("<HH", 0x10, SPINE))
        for r, val in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0),
                       (UC_X86_REG_AX, ax), (UC_X86_REG_DX, dx),
                       (UC_X86_REG_IP, self.verbs[v])):
            mu.reg_write(r, val)
        mu.emu_start((MOD << 4) + self.verbs[v], (SPINE << 4) + 0x10, count=50000000)

    def st(self, off, n):
        return bytes(self.mu.mem_read((STATE << 4) + off, n))

    def poke(self, off, b):
        self.mu.mem_write((STATE << 4) + off, bytes(b))

    def mine(self, lab, n):
        return bytes(self.mu.mem_read((MOD << 4) + self.L[lab], n))

    def poke_mine(self, lab, b):
        self.mu.mem_write((MOD << 4) + self.L[lab], bytes(b))


def seedlist(n):
    out = [0x2A17, 0xC0DE, 0x0001]
    s = 7
    while len(out) < n:
        out.append((s * 2654435761 >> 9) & 0xFFFF)
        s += 1
    return out


def put_run(m, blk, here, visited, intel):
    m.poke(RUN, blk)
    m.poke(RUN + K["RRRN_NODE"], [here])
    v = 0
    for n in visited:
        v |= 1 << n
    m.poke(RUN + K["RRRN_VISITED"], struct.pack("<I", v))
    m.poke(RUN + K["RRRN_INTEL"], bytes(intel))


WHERES = ["route", "goal", "here", "fuel"] + ["near %d" % k for k in (1, 2, 3, 4)] + \
    ["faction %s" % f for f in G.IN_FACWORDS]


def picks(stn, seeds, rnd):
    """STN's in_pick and in_grant against rrgal's -> (bad, cases)"""
    bad, n = [], 0
    scene = (SCENE << 4) + K["RRSL"] + K["RRSL_INTEL"]
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        nn = len(g["nodes"])
        for _ in range(12):
            here = rnd.randrange(nn)
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.2}
            intel = [rnd.choice((0, 0, 0, 1, 2, 3)) for _ in range(32)]
            for w in WHERES:
                where = G.intel_where(w)
                for kinds in (1, 2, 3):
                    put_run(stn, blk, here, visited, intel)
                    ax, cf = stn.near("in_pick", ax=kinds << 8 | where)
                    want = G.intel_pick(g, gs, here, where, kinds, visited, list(intel))
                    got = None if cf else ax & 0xFF
                    n += 1
                    if got != want:
                        bad.append("%04X here %d %s kinds %d: guest %s rrgal %s"
                                   % (gs, here, w, kinds, got, want))
                    put_run(stn, blk, here, visited, intel)     # THE WORD SAID
                    stn.mu.mem_write((MOD << 4) + stn.L["st_tleft"], b"\0")
                    from unicorn.x86_const import UC_X86_REG_BX
                    stn.mu.reg_write(UC_X86_REG_BX, where << 8 | kinds)
                    stn.near_keep("st_tlearn")
                    said = stn.mine("st_s_tlrn", 21).split(b"\0")[0].decode()
                    ws = T.NOTHING if want is None else next(
                        w for b, w in T.INTEL_SAID if kinds & b) + g["nodes"][want]["name"]
                    if said != ws[:20] or not stn.mine("st_tleft", 1)[0] & 4:
                        bad.append("%04X %s kinds %d: said %r, rrtalk %r" % (gs, w, kinds, said, ws))
                    if want is None or len(bad) > 3:
                        continue
                    put_run(stn, blk, here, visited, intel)
                    stn.mu.mem_write(scene, b"\0")      # THE GRANT
                    stn.near("in_grant", ax=kinds << 8 | want)
                    wi = list(intel)
                    pend = G.intel_grant(want, kinds, here, visited, wi)
                    gi = list(stn.st(RUN + K["RRRN_INTEL"], 32))
                    link = stn.mu.mem_read(scene, 1)[0]
                    place = stn.mine("in_place", 9).split(b"\0")[0].decode()
                    if gi != wi or link != int(pend) or place != g["nodes"][want]["name"][:8]:
                        bad.append("%04X grant %d kinds %d: intel %s / %s, link %d / %d, %r" % (
                            gs, want, kinds, gi[want], wi[want], link, pend, place))
            if len(bad) > 3:
                return bad, n
    return bad, n


def node_sys(g, i):
    return G.system_bytes(G.generate(G.node_context(g, i)))


KEYS_NEAR = [0, 0]       # (28.17.5, 28.18.4) nodes with a keyed station beside a settlement,
                         # with a settled planet


def keys(nav, seeds):
    """NAV's fa_stamp's market key against rrship.market_key -> (bad, nodes,
    {seed: (g, blk, keys)})"""
    bad, n, out = [], 0, {}
    near = KEYS_NEAR
    for gs in seeds:
        nav.verb(K["RRV_SELFTEST"], gs, 1 << 8)          # NEW RUN: the block
        g, blk, _ = G.new_run(gs)
        ks = []
        for i in range(len(g["nodes"])):
            nav.verb(K["RRV_SELFTEST"], 0, (2 << 8) | i)
            nav.near("fa_stamp", ax=i, ds_state=True)
            got = struct.unpack("<H", nav.st(RUN + K["RRRN_MKEY"] + 2 * i, 2))[0]
            sb = node_sys(g, i)
            want = R.market_key(sb)
            ks.append(want)
            n += 1
            if got != want and len(bad) < 4:
                bad.append("%04X node %d: key guest %04X rrship %04X" % (gs, i, got, want))
            gk, wk = nav.st(RUN + K["RRRN_MKIND"] + i, 1)[0], R.market_kinds(sb)  # (28.6, C1)
            if gk != wk and len(bad) < 4:
                bad.append("%04X node %d: kinds guest %02X rrship %02X" % (gs, i, gk, wk))
            gn, wn = nav.st(RUN + K["RRRN_MNEAR"] + i, 1)[0], R.market_near(sb)  # (28.17.5)
            near[0] += bool(wn)
            if gn != wn and len(bad) < 4:
                bad.append("%04X node %d: beside a settlement guest %02X rrship %02X" % (gs, i, gn, wn))
            gp, wp = nav.st(RUN + K["RRRN_MPLAN"] + i, 1)[0], R.market_plan(sb)  # (28.18.4)
            near[1] += bool(wp)
            if gp != wp and len(bad) < 4:
                bad.append("%04X node %d: the settled planets' goods guest %02X rrship %02X" % (gs, i, gp, wp))
        out[gs] = (g, blk, ks)
    return bad, n, out


def markets(scr, made):
    """SCR's in_market (the engine's tr_kprices) against rrship.key_trade and
    role_prices (28.7, C2: BY ROLE), and the economy it leaves - PRODUCES,
    DEMANDS, NEEDED (tr_prod, tr_dem, tr_ndd: the INTEL page's MAKES, WANTS
    and NEEDS, 28.18.6) - with random KINDS, run_mnear and run_mplan bytes
    and a random quarter of the keys withheld (an unstamped neighbour)"""
    bad, n = [], 0
    NG = len(R.TRADE_GOODS)
    rnd = random.Random(287)
    lst = os88build.at("build/rrscr.lst")
    eq = {nm: equ_at(lst, nm) for nm in ("tr_prod", "tr_dem", "tr_ndd")}
    gi = {it: j for j, it in enumerate(R.TRADE_GOODS)}
    for gs, (g, blk, ks) in made.items():
        scr.poke(RUN, blk)
        for i, k in enumerate(ks):
            scr.poke(RUN + K["RRRN_MKEY"] + 2 * i, struct.pack("<H", k if rnd.random() < 0.75 else 0))
        scr.poke(RUN + K["RRRN_MKIND"], bytes(rnd.randrange(64) for _ in range(32)))
        scr.poke(RUN + K["RRRN_MNEAR"], bytes(rnd.randrange(64) for _ in range(32)))   # (28.17.5, 28.18.4)
        scr.poke(RUN + K["RRRN_MPLAN"], bytes(rnd.randrange(128) for _ in range(32)))  # (28.18.4)
        run = scr.st(RUN, K["RRRN_SIZE"])
        for i, k in enumerate(ks):
            ax, cf = scr.near("in_market", ax=i)
            t = R.key_trade(run, i)
            if cf:
                got = None
            elif not scr.mine("in_mkt", 1)[0]:
                got = {}
            else:
                a = struct.unpack("<%dH" % NG, scr.mine("in_ask", 2 * NG))
                b = struct.unpack("<%dH" % NG, scr.mine("in_bid", 2 * NG))
                got = {it: (a[j] or None, b[j] or None) for j, it in enumerate(R.TRADE_GOODS)}
            n += 1
            if t is None:
                wantv = None
            elif not any(st["market"] for st in t["stations"]):
                wantv = {}
            else:
                wantv = R.role_prices(t)
            if i == g["regulus"] and got and wantv:     # (18.26.1: REGULUS's authored
                continue                                # stations - key_trade's own note)
            if got != wantv:
                bad.append("%04X node %d key %04X: guest %r rrship %r" % (gs, i, k, got, wantv))
                continue
            if not got:
                continue
            ge = {nm: struct.unpack("<H", bytes(scr.mu.mem_read((MOD << 4) + o, 2)))[0] for nm, o in eq.items()}
            we = {nm: sum(1 << gi[it] for it in t[f]) for nm, f in (("tr_prod", "produces"),
                                                                   ("tr_dem", "demands"), ("tr_ndd", "needed"))}
            if ge != we:
                bad.append("%04X node %d: the economy guest %r rrship %r" % (gs, i, ge, we))
            if len(bad) > 3:
                return bad, n
    return bad, n


cnt_back = [0]          # (28.18.5) backward neighbours in_resolve owed too


def resolve(nav, made, rnd):
    """NAV's in_resolve -> bad - the pending nodes (told STATS) stamped, and
    (28.18.5, fa_back) their unstamped backward neighbours with them"""
    bad = []
    scene = (SCENE << 4) + K["RRSL"] + K["RRSL_INTEL"]
    for gs, (g, blk, ks) in list(made.items())[:3]:
        nav.verb(K["RRV_SELFTEST"], gs, 1 << 8)          # NEW RUN: home's system
        here = g["home"]
        sy0 = bytearray(nav.st(SYS, 512))
        for p in range(sy0[3]):                         # (a station's sold lanes:
            if sy0[16 + 16 * p + 5] == 4:               # byte 15, stamped after)
                sy0[16 + 16 * p + 15] = 1 + p
        nav.poke(SYS, sy0)
        pend = sorted(rnd.sample([i for i in range(len(g["nodes"])) if i != here], 3))
        intel = [0] * 32
        for i in pend:
            intel[i] = 0x81
        nav.poke(RUN + K["RRRN_INTEL"], bytes(intel))
        nav.poke(RUN + K["RRRN_MKEY"], bytes(64))
        nav.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"] | K["RRSNF_SYS"]])
        nav.poke(NPRIV, b"NP\0\0\0\0\0\0\0\0")
        nav.mu.mem_write(scene, b"\1")
        run0 = bytearray(nav.st(RUN, K["RRRN_SIZE"]))
        nav.near("in_resolve", ds_state=True)
        gi = list(nav.st(RUN + K["RRRN_INTEL"], 32))
        gk = struct.unpack("<32H", nav.st(RUN + K["RRRN_MKEY"], 64))
        sy = nav.st(SYS, 512)
        want = set(pend)                # (28.18.5) a granted node's backward
        todo = list(pend)               # neighbours, unstamped, stamped too
        while todo:                     # (only a node told of owes them: a
            j = todo.pop()              # neighbour owed has IN_PEND alone)
            struct.pack_into("<H", run0, K["RRRN_MKEY"] + 2 * j, ks[j])
            for b in (R.back_pend(bytes(run0), j) if j in pend else ()):
                if b not in want:
                    want.add(b)
                    todo.append(b)
        why = []
        if any(gi[i] != (1 if i in pend else 0) for i in want):
            why.append("IN_PEND not cleared")
        if any(gk[i] != ks[i] for i in want) or any(gk[i] for i in range(32) if i not in want):
            why.append("keys %r, want %r" % ([hex(gk[i]) for i in sorted(want)],
                                             [hex(ks[i]) for i in sorted(want)]))
        cnt_back[0] += len(want) - len(pend)
        if sy != bytes(sy0):
            k = next(j for j in range(512) if sy[j] != sy0[j])
            why.append("HERE's record not restored (byte %d)" % k)
        if nav.st(NPRIV, 2) != b"\0\0" or nav.mu.mem_read(scene, 1)[0]:
            why.append("the tables or the link not cleared")
        if why:
            bad.append("%04X: %s" % (gs, "; ".join(why)))
    return bad


CHART_HITS = [0, 0]      # (25.2.1) nodes charted, of them left owed (IN_PEND)


def chart(nav, seeds, rnd, n=60):
    """(REGULUS-SPEC 25.2.1) NAV's fa_chart equals rrship.chart_ahead: the
    run's intel bytes and NAV's in_due after it -> the mismatches"""
    bad = []
    img = nav.img
    j = img.index(b"\x26\xC6\x06", nav.L["fa_chart"])        # mov byte [es:in_due], 1
    due = (MOD << 4) + struct.unpack_from("<H", img, j + 3)[0]
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        nn = len(g["nodes"])
        for _ in range(n):
            here = rnd.randrange(nn)
            bg = rnd.choice((R.CHART_BG,) * 3 + tuple(range(R.PILOT_N)))
            visited = {here} | {i for i in range(nn) if rnd.random() < 0.3}
            intel = [rnd.choice((0, 0, 0, 1, 2, 3)) for _ in range(32)]
            put_run(nav, blk, here, visited, intel)
            nav.poke(RUN + K["RRRN_BG"], [bg])
            nav.poke(RUN + K["RRRN_MKEY"], struct.pack("<32H", *[
                (R.MK_VALID if rnd.random() < 0.3 else 0) | rnd.getrandbits(12) for _ in range(32)]))
            nav.mu.mem_write(due, b"\0")
            run0 = nav.st(RUN, K["RRRN_SIZE"])
            nav.near("fa_chart", ax=here, ds_state=True)
            want, owed = R.chart_ahead(run0, here)
            ia = K["RRRN_INTEL"]
            gi, wi = list(nav.st(RUN + ia, 32)), list(want[ia:ia + 32])
            gd = nav.mu.mem_read(due, 1)[0]
            if bg == R.CHART_BG:
                CHART_HITS[0] += sum(1 for k in range(32) if wi[k] != intel[k])
                CHART_HITS[1] += sum(1 for k in range(32) if wi[k] & G.IN_PEND)
            if gi != wi or gd != int(owed):
                bad.append("%04X here %d card %d: intel %s due %d, rrship %s due %d" % (
                    gs, here, bg, [hex(gi[k]) for k in g["nodes"][here]["nb"]], gd,
                    [hex(wi[k]) for k in g["nodes"][here]["nb"]], owed))
            if len(bad) > 3:
                return bad
    return bad


def news(scr, rnd, n=3000):
    """(REGULUS-SPEC 21.15.7) SCR's nv_news equals rrtalk.station_news: the
    run's TF_NEWS set exactly when the station at POI BL of the system whose
    seed is RRST_SYS's word 10 has news, every other talk flag kept; DX the
    seed after, BX kept -> the mismatches"""
    from unicorn.x86_const import UC_X86_REG_BX
    tf = RUN + K["RRRN_TFLAGS"]
    bad, hit = [], 0
    for _ in range(n):
        seed, poi, fl = rnd.getrandbits(16), rnd.randrange(16), rnd.getrandbits(16)
        scr.poke(SYS + 10, struct.pack("<H", seed))
        scr.poke(tf, struct.pack("<H", fl))
        scr.mu.reg_write(UC_X86_REG_BX, poi)
        scr.near("nv_news")
        got = struct.unpack("<H", scr.st(tf, 2))[0]
        w = T.station_news(seed, poi)
        hit += w
        want = fl & ~(1 << T.TF_NEWS) | (w << T.TF_NEWS)
        if got != want or scr.mu.reg_read(UC_X86_REG_DX) != seed or scr.mu.reg_read(UC_X86_REG_BX) != poi:
            bad.append("seed %04X poi %d: flags %04X, want %04X" % (seed, poi, got, want))
    if not 0.25 * n < hit < 0.42 * n:
        bad.append("%d of %d stations had news (about one in three)" % (hit, n))
    return bad[:4]


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    t0 = time.time()
    seeds = seedlist(nseeds)
    rnd = random.Random(2115)
    check(K["RRRN_INTEL"] == G.run_at("run_intel") and K["RRRN_MKEY"] == G.run_at("run_mkey")
          and K["RRIN_PEND"] == G.IN_PEND and K["RRMK_VALID"] == R.MK_VALID,
          "RRRN_INTEL, RRRN_MKEY, RRIN_*, RRMK_VALID are rrgal's and rrship's",
          "REGULUS-SPEC 21.15.2")
    stn = Mod("rrstn")
    bad, n = picks(stn, seeds, rnd)
    check(not bad, "%d galaxies, %d cases: STN's in_pick and in_grant equal rrgal.intel_pick, "
          "intel_grant (every WHERE, every KINDS)" % (len(seeds), n), "21.15.3: " + "; ".join(bad))
    nav = Mod("rrnav")
    nav.verb(K["RRV_INIT"])
    bad, n, made = keys(nav, seeds)
    check(not bad, "%d nodes: NAV's fa_stamp writes rrship.market_key, market_kinds, market_near and "
          "market_plan (%d with a station beside a settlement, %d with a settled planet)"
          % (n, KEYS_NEAR[0], KEYS_NEAR[1]), "21.15.4, 28.17.5, 28.18.4: " + "; ".join(bad))
    check(KEYS_NEAR[0] > 0 and KEYS_NEAR[1] > 0, "(28.17.5, 28.18.4) some keyed station orbits a settled "
          "planet; some node has one", got=KEYS_NEAR)
    scr = Mod("rrscr")
    bad, n = markets(scr, made)
    check(not bad, "%d keyed nodes: SCR's in_market and its economy (PRODUCES, DEMANDS, NEEDED) equal "
          "rrship.key_trade and role_prices (28.7, 28.18)" % n, "21.15.4, 28.18.6: " + "; ".join(bad))
    bad = news(scr, random.Random(2157))
    check(not bad, "SCR's nv_news: the first hail's TF_NEWS is rrtalk.station_news (about one "
          "station in three), the other flags kept", "21.15.7: " + "; ".join(bad))
    sl0 = labels(os88build.at("build/rrscr.lst"))
    simg = open(os88build.at("build/rrscr.bin"), "rb").read()
    j = simg.index(bytes([0x80, 0xFC, T.NEWS_RATE]), sl0["nv_news"])    # cmp ah, RRTK_NEWSRATE
    red = Mod("rrscr", patch=[("nv_news", j + 2 - sl0["nv_news"], bytes([0xAA]))])
    check(bool(news(red, random.Random(2157), 400)), "RED ARM: nv_news's rate doctored (85 -> 170), "
          "the flags differ", "the news roll is not tested - the row cannot fail")
    bad = resolve(nav, made, rnd)
    check(not bad and cnt_back[0] > 0, "NAV's in_resolve: pending nodes stamped, and their backward "
          "neighbours (%d, 28.18.5's fa_back), IN_PEND and the link cleared, HERE's record restored, the "
          "tables invalidated" % cnt_back[0], "21.15.5: " + "; ".join(bad))
    bad = chart(nav, seeds, random.Random(2516))
    check(not bad and CHART_HITS[0] > 0 and CHART_HITS[1] > 0, "(25.2.1) NAV's fa_chart, ISKRA's map: the "
          "systems one lane on told (%d nodes, %d of them owed a generation) exactly as rrship.chart_ahead, and "
          "nothing for the other cards" % tuple(CHART_HITS), "25.2.1: " + "; ".join(bad))
    nimg0 = open(os88build.at("build/rrnav.bin"), "rb").read()
    nl0 = labels(os88build.at("build/rrnav.lst"))
    j = nimg0.index(bytes([0x80, 0x3E]), nl0["fa_chart"]) + 4      # cmp byte [RRRN_BG], FA_CHART
    red = Mod("rrnav", patch=[("fa_chart", j - nl0["fa_chart"], bytes([R.CHART_BG - 1]))])
    check(bool(chart(red, seeds[:2], random.Random(2516), 20)), "RED ARM: fa_chart's card doctored "
          "(TALIA's), the charts differ", "ISKRA's map is not tested - the row cannot fail")
    j = nimg0.index(bytes([0xF6, 0x87]), nl0["fa_chart"])          # test byte [RRRN_MKEY + 1 + bx], 80h
    red = Mod("rrnav", patch=[("fa_chart", j + 4 - nl0["fa_chart"], bytes([0]))])
    check(bool(chart(red, seeds[:2], random.Random(2516), 20)), "RED ARM: fa_chart's stamped-key test "
          "doctored (never stamped), the owed generations differ",
          "the chart's IN_PEND is not tested - the row cannot fail")
    # RED ARMS: each doctored in the image, the comparison must fail
    # (the LCG step is in_hash's, rrhops.inc since the missions' M2 - shared
    # with them; STN far-calls NAV's since the size pass, rrnavx.inc's peer
    # row, so the red arm doctors NAV's)
    lst = labels(os88build.at("build/rrnav.lst"))
    img = open(os88build.at("build/rrnav.bin"), "rb").read()
    i = img.index(struct.pack("<H", 13849), lst["in_hash"])
    red = Mod("rrstn", navpatch=[("in_hash", i - lst["in_hash"], struct.pack("<H", 13851))])
    rb, _ = picks(red, seeds[:2], random.Random(2115))
    check(bool(rb), "RED ARM: in_draw's LCG constant doctored, the picks differ",
          "the draw is not tested - the row cannot fail")
    sl = labels(os88build.at("build/rrscr.lst"))
    red = Mod("rrscr", patch=[("tr_tlvl", 0, bytes([101, 105]))])
    rb, _ = markets(red, dict(list(made.items())[:3]))
    check(bool(rb), "RED ARM: the engine's levels of tiers 0-1 doctored (tr_tlvl), the markets differ",
          "the prices are not tested - the row cannot fail")
    nl = labels(os88build.at("build/rrnav.lst"))
    nimg = open(os88build.at("build/rrnav.bin"), "rb").read()
    j = nimg.index(b"\xD3\xE0", nl["fa_kput"])         # shl ax, cl: the POI's nibble
    red = Mod("rrnav", patch=[("fa_kput", j - nl["fa_kput"], b"\x90\x90")])
    red.verb(K["RRV_INIT"])
    rb, _, _ = keys(red, seeds[:1])
    check(bool(rb), "RED ARM: fa_kput's shift gone, the keys differ",
          "the market key is not tested - the row cannot fail")
    j = nimg.index(b"\x88\x44\x0F", nl["in_resolve"])  # mov [si + 15], al: the restore
    red = Mod("rrnav", patch=[("in_resolve", j - nl["in_resolve"], b"\x90\x90\x90")])
    red.verb(K["RRV_INIT"])
    rb = resolve(red, made, random.Random(2115))
    check(bool(rb), "RED ARM: in_resolve's restore of byte 15 gone, HERE's record differs",
          "the restore is not tested - the row cannot fail")
    j = nimg.index(struct.pack("<H", (R.MK_SALT * 40503) & 0xFFFF), nl["fa_plan"])   # (28.18.4) the pick's salt
    red = Mod("rrnav", patch=[("fa_plan", j - nl["fa_plan"], struct.pack("<H", (R.MK_SALT * 40503 + 1) & 0xFFFF))])
    red.verb(K["RRV_INIT"])
    rb, _, _ = keys(red, seeds[:2])
    check(bool(rb), "RED ARM: fa_plan's pick salted otherwise, the settled planets' goods differ",
          "run_mplan is not tested - the row cannot fail")
    red = Mod("rrnav", patch=[("fa_back", 0, b"\xc3")])      # (28.18.5) fa_back gone
    red.verb(K["RRV_INIT"])
    cnt_back[0] = 0
    rb = resolve(red, made, random.Random(2115))
    check(bool(rb), "RED ARM: fa_back gone, the told nodes' backward neighbours are not stamped",
          "28.18.5's resolution is not tested - the row cannot fail")
    print("t_regulus_intel: %d galaxies in %.1f s" % (len(seeds), time.time() - t0))
    done("regulus-intel")


if __name__ == "__main__":
    main()
