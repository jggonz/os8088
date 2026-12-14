#!/usr/bin/env python3
"""t_regulus_tradeg - THE PRICE ENGINE on the guest (REGULUS-SPEC 28.14,
wave C1): SCR's rrtrade.inc in the ASSEMBLED rrscr.bin under unicorn's 8086
equals tools/rrship.py's here_trade / here_market / here_deal / here_sale
(the row `t_regulus_tradeg`).

For galaxies 1..N (default 12), every node HERE in turn (NEW RUN's block,
the cache, random trade records - live, stale, recovering, full), the
system record at RRST_SYS: tr_here + tr_mkt for each of its stations (and a
POI that is no station) at a random price level - every good's role, stock
left, units it takes, net, ask and bid - then a random deal (tr_xdeal: the
records byte for byte, a full table's oldest dropped) and a sale
(tr_xsale: the credits, the units). The other nodes STAMPED as NAV's
fa_stamp leaves them (the key, the kinds, run_mnear, run_mplan), a quarter
of them not (an unstamped backward neighbour makes nothing, 28.18.5). RED
ARMS: a PRODUCES ask of 69, the back room's odds, the DEMANDS draws off, a
producer's pick salt, the backward neighbours unread (28.18), a NEEDED bid
of 149 and every station beside a settlement (28.17) must each FAIL.

    python3 tests/unit/t_regulus_tradeg.py [--seeds N]
"""
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import t_regulus_intel as TI                                # noqa: E402
import rrship as R                                          # noqa: E402
import rrgal as G                                           # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX,  # noqa: E402
                               UC_X86_REG_DI)

K = TI.K
N = 12
if "--seeds" in sys.argv:
    N = int(sys.argv[sys.argv.index("--seeds") + 1])
RUN, SYS = K["RRST_RUN"], K["RRST_SYS"]
TA = RUN + K["RRRN_TRADE"]


def rand_trade(rnd, node, sts, jumps):
    """random trade records: some of this node's stations and goods (live,
    a stamp some lanes back), some of other nodes', some free; a full
    table now and then"""
    tbl = bytearray(4 * R.TRADE["tr_n"])
    n = R.TRADE["tr_n"] if rnd.random() < 0.2 else rnd.randint(0, R.TRADE["tr_n"])
    for k in range(n):
        if rnd.random() < 0.15:
            continue
        nd = node if sts and rnd.random() < 0.7 else rnd.randint(0, 31)
        poi = rnd.choice(sts) if sts and nd == node else rnd.randint(0, 15)
        tbl[4 * k] = R.TRF_LIVE | nd
        tbl[4 * k + 1] = poi << 4 | rnd.randint(0, 12)
        struct.pack_into("<b", tbl, 4 * k + 2, rnd.randint(-40, 30))
        tbl[4 * k + 3] = (jumps - rnd.choice((0, 0, 1, 2, 5, 40))) & 0xFF
    return bytes(tbl)


def bss(scr, name):
    """a bss equate's offset (tr_out: the byte past tr_q)"""
    lst = TI.os88build.at("build/rrscr.lst")
    if name == "tr_out":
        return TI.equ_at(lst, "tr_q") + 1
    return TI.equ_at(lst, name)


def guest_mkt(scr, poi, lvl):
    scr.mu.mem_write((TI.MOD << 4) + bss(scr, "tr_lvl"), struct.pack("<H", lvl))
    scr.near("tr_here")
    scr.near("tr_mkt", ax=poi)
    o = bss(scr, "tr_out")
    raw = bytes(scr.mu.mem_read((TI.MOD << 4) + o, 13 * 8))
    out = {}
    for gi, it in enumerate(R.TRADE_GOODS):
        r, st, cl, e, ask, bid = struct.unpack_from("<BBBbHH", raw, 8 * gi)
        out[it] = dict(role=r, stock=st, capleft=cl, net=e, ask=ask, bid=bid)
    return out


def want_mkt(run, sysb, poi, lvl):
    m = R.here_market(run, sysb, poi, lvl)
    tbl, j = R.trade_tbl(run), R.run_jumps(run)
    t = R.here_trade(run, sysb)
    out = {}
    for it, d in m.items():
        s = next((x for x in t["stations"] if x["poi"] == poi), None)
        e = 0
        if s is not None and s["market"] and d["role"]:
            e = R.trade_get(tbl, t["node"], poi, it, j, R.TRADE["restock"].get(d["role"], 0))
        out[it] = dict(role=d["role"], stock=d["stock"], capleft=d["capleft"] if d["role"] else 0,
                       net=e, ask=d["ask"], bid=d["bid"])
    return out


def rand_hold(rnd):
    """a random hold: contraband (often), trade goods, empties; and a ship
    record's class and utilities (a PRIESTHOLE fitted now and then)"""
    h = []
    for c in range(R.CELLS):
        x = rnd.random()
        if x < 0.25:
            h.append((rnd.choice(R.CONTRA_ITEMS), rnd.randint(1, 10)))
        elif x < 0.4:
            h.append((rnd.choice(R.TRADE_GOODS[:9]), rnd.randint(1, 10)))
        else:
            h.append((0, 0))
    cls = rnd.randrange(R.CLASS_N)
    u = [rnd.choice((0, 0, R.U_PRIESTHOLE, 3)), rnd.choice((0, R.U_PRIESTHOLE, R.U_EMPTY))]
    return h, cls, u


def put_ship(b, h, cls, u):
    a = G.run_at("run_hold")
    for c, (i, n) in enumerate(h):
        b[a + 2 * c], b[a + 2 * c + 1] = i, n
    s = G.run_at("run_ship")
    b[s + K["RRSH_CLASS"]] = cls
    b[s + K["RRSH_UTIL"]], b[s + K["RRSH_UTIL"] + 1] = u


def check_find(scr, run, sysb, rnd, h, cls, u, bad):
    """THE FIND (tr_hcell, tr_cfind) for every faction against
    rrship.hidden_of and contra_find at HERE's law"""
    t = R.here_trade(run, sysb)
    hc = R.hidden_of(cls, u)
    for fac in rnd.sample(range(7), 2):
        scr.near("tr_here")
        ghc, _ = scr.near("tr_hcell")
        ghc &= 0xFF
        scr.near("tr_cfind", ax=fac | ghc << 8)
        o = (TI.MOD << 4) + bss(scr, "tr_cfc")
        cm, cu, cf = struct.unpack("<IHH", bytes(scr.mu.mem_read(o, 8)))
        cells, units, fine = R.contra_find(h, cls, u, fac, t["law"])
        got = (None if ghc == 0xFF else ghc, sorted(k for k in range(32) if cm >> k & 1), cu, cf)
        want = (hc, cells, units, fine)
        if got != want and len(bad) < 4:
            bad.append("the find, faction %d law %d: %r, rrship %r" % (fac, t["law"], got, want))


def check_surface(scr, run, sysb, sy, rnd, bad, cnt):
    """sf_settled at every POI against rrship.settled; at a settled one the
    surface market (tr_mkt POI | 80h) against here_surface, a deal and a
    sale"""
    t = R.here_trade(run, sysb)
    tt = dict(t, sy=dict(sy, seed=t["sy"]["seed"]))
    for i in range(len(sy["pois"])):
        mu = scr.mu
        mu.reg_write(UC_X86_REG_BX, i)
        scr.near_keepregs("sf_settled", 0)
        from unicorn.x86_const import UC_X86_REG_FLAGS
        gs_ = bool(mu.reg_read(UC_X86_REG_FLAGS) & 1)
        ws = R.settled(tt, i)
        if gs_ != ws and len(bad) < 4:
            bad.append("settled POI %d: %r, rrship %r" % (i, gs_, ws))
        if not ws:
            continue
        cnt[0] += 1
        lvl = t["level"]
        got = guest_mkt(scr, i | 0x80, lvl)
        w = R.here_surface(run, sysb, i, lvl, t)
        tbl, j = R.trade_tbl(run), R.run_jumps(run)
        want = {it: dict(role=d["role"], stock=d["stock"], capleft=d["capleft"], ask=d["ask"], bid=d["bid"],
                         net=R.trade_get(tbl, t["node"], i, it, j, R.SURF["restock"]) if d["role"] else 0)
                for it, d in w.items()}
        if got != want and len(bad) < 4:
            bad.append("surface POI %d: %r" % (i, [(it, got[it], want[it]) for it in want
                                                   if got[it] != want[it]][:2]))
            continue
        for it, d in w.items():
            if not d["role"]:
                continue
            gi = R.TRADE_GOODS.index(it)
            q = rnd.choice((1, 3)) if d["role"] == R.R_T else -rnd.choice((1, 4))
            scr.near_regs("tr_xdeal", ax=(i | 0x80) | gi << 8, cx=q & 0xFFFF)
            wrun = R.surface_deal(run, sysb, i, it, q, t)
            if scr.st(TA, 64) != R.trade_tbl(wrun) and len(bad) < 4:
                bad.append("surface deal POI %d %s %+d" % (i, it, q))
            scr.poke(RUN, wrun)
            run = wrun
            if d["role"] == R.R_T:
                u = rnd.randint(1, 8)
                ax, cl = scr.near_regs("tr_xsale", ax=(i | 0x80) | gi << 8, cx=u, bx=lvl)
                wcr, wq = R.surface_sale(run, sysb, i, it, u, lvl, t)
                if (ax, cl & 0xFF) != (wcr, wq) and len(bad) < 4:
                    bad.append("surface sale POI %d %s x%d: %d %d, rrship %d %d" % (i, it, u, ax, cl & 0xFF,
                                                                                    wcr, wq))
    return run


def run_seeds(scr, seeds, rnd, quiet=False, deals=True, extra=None):
    bad, n, roles = [], 0, [0] * 6
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        syss = [G.generate(G.node_context(g, i)) for i in range(len(g["nodes"]))]
        sysbs = [G.system_bytes(x) for x in syss]
        for node in range(len(g["nodes"])):
            sy = syss[node]
            sysb = sysbs[node]
            sts = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_STATION][:3]
            b = bytearray(blk)
            b[6] = node
            jumps = rnd.randint(0, 600)
            struct.pack_into("<H", b, 16, jumps)
            a = G.run_at("run_trade")
            planets = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_PLANET]
            b[a:a + 64] = rand_trade(rnd, node, sts + planets, jumps)
            h, cls, u = rand_hold(rnd)
            put_ship(b, h, cls, u)
            for j in range(len(g["nodes"])):    # (fa_stamp's: HERE always, the
                if j != node and rnd.random() < 0.25:   # rest mostly - an unstamped
                    continue                    # backward neighbour makes nothing, 28.18.5)
                struct.pack_into("<H", b, G.run_at("run_mkey") + 2 * j, R.market_key(sysbs[j]))
                b[G.run_at("run_mkind") + j] = R.market_kinds(sysbs[j])
                b[G.run_at("run_mnear") + j] = R.market_near(sysbs[j])     # (28.17.5, 28.18.4)
                b[G.run_at("run_mplan") + j] = R.market_plan(sysbs[j])     # (28.18.4)
            b[G.run_at("run_perks")] = (1 << R.PK_HAG) if node & 1 else 0  # (15.10.3) HAGGLER
            run = bytes(b)
            scr.poke(RUN, run)
            scr.poke(SYS, bytes(sysb).ljust(512, b"\0"))
            if extra is not None:
                check_find(scr, run, sysb, rnd, h, cls, u, extra[0])
                run = check_surface(scr, run, sysb, sy, rnd, extra[0], extra[1])
                scr.poke(RUN, run)
            for poi in sts + [0]:
                lvl = rnd.choice((100, 104, 116, 130, 87, 141))
                got, want = guest_mkt(scr, poi, lvl), want_mkt(run, sysb, poi, lvl)
                n += 1
                for it in R.TRADE_GOODS:
                    roles[want[it]["role"]] += 1
                if got != want:
                    d = [(it, got[it], want[it]) for it in R.TRADE_GOODS if got[it] != want[it]]
                    if len(bad) < 4:
                        bad.append("%04X node %d POI %d level %d: %r" % (gs, node, poi, lvl, d[:2]))
                    continue
                if not deals or poi not in sts or not any(w["role"] for w in want.values()):
                    continue
                gi = rnd.randint(0, 12)                 # A DEAL: the records
                it = R.TRADE_GOODS[gi]
                if not want[it]["role"]:
                    continue
                q = rnd.choice((1, 2, 5, -1, -3, -10))
                mu = scr.mu
                for r_, v in ((UC_X86_REG_CX, q & 0xFFFF),):
                    mu.reg_write(r_, v)
                scr.near_regs("tr_xdeal", ax=poi | gi << 8, cx=q & 0xFFFF)
                gtbl = scr.st(TA, 64)
                wrun = R.here_deal(run, sysb, poi, it, q)
                wtbl = R.trade_tbl(wrun)
                if gtbl != wtbl and len(bad) < 4:
                    bad.append("%04X node %d POI %d deal %s %+d: records %s, rrship %s"
                               % (gs, node, poi, it, q, gtbl.hex(), wtbl.hex()))
                scr.poke(RUN, wrun)
                run = wrun
                u = rnd.randint(1, 12)                  # A SALE
                ax, cl = scr.near_regs("tr_xsale", ax=poi | gi << 8, cx=u, bx=lvl)
                wcr, wq = R.here_sale(run, sysb, poi, lvl, it, u)
                if (ax, cl & 0xFF) != (wcr, wq) and len(bad) < 4:
                    bad.append("%04X node %d POI %d sale %d %s: %d CR %d units, rrship %d %d"
                               % (gs, node, poi, u, it, ax, cl & 0xFF, wcr, wq))
    return bad, n, roles


def near_regs(self, lab, ax=0, bx=0, cx=0):
    mu = self.mu
    for r_, v in ((UC_X86_REG_BX, bx), (UC_X86_REG_CX, cx)):
        mu.reg_write(r_, v)
    self.near_keepregs(lab, ax)
    return mu.reg_read(UC_X86_REG_AX), mu.reg_read(UC_X86_REG_CX)


def near_keepregs(self, lab, ax):
    from unicorn.x86_const import (UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_CS, UC_X86_REG_DS,
                                   UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_FLAGS)
    mu = self.mu
    mu.reg_write(UC_X86_REG_SS, TI.STK)
    mu.reg_write(UC_X86_REG_SP, TI.RET - 2)
    mu.mem_write((TI.STK << 4) + TI.RET - 2, struct.pack("<H", TI.RET))
    # (size pass) a routine SCR far-calls in NAV (sf_settled, rrnavx.inc's
    # state rows) runs in NAV's image, near, as its row calls it
    cs, at = (TI.MOD, self.L[lab]) if lab in self.L else (TI.NAVSEG, self.NL[lab])
    for r_, v in ((UC_X86_REG_CS, cs), (UC_X86_REG_DS, TI.MOD), (UC_X86_REG_ES, TI.STATE),
                  (UC_X86_REG_AX, ax), (UC_X86_REG_FLAGS, 2)):
        mu.reg_write(r_, v)
    mu.reg_write(UC_X86_REG_IP, at)
    mu.emu_start((cs << 4) + at, (cs << 4) + TI.RET, count=50000000)


TI.Mod.near_regs = near_regs
TI.Mod.near_keepregs = near_keepregs


def main():
    rnd = random.Random(0xC1)
    scr = TI.Mod("rrscr")
    xb, xn = [], [0]
    bad, n, roles = run_seeds(scr, range(1, N + 1), rnd, extra=(xb, xn))
    check(not bad, "the engine's market, deals and sales equal rrship.here_market / here_deal / "
          "here_sale at %d stations of galaxies 1-%d" % (n, N), got=bad)
    check(not xb and xn[0] > 20, "(28.11.5, 28.12, C1) the find equals rrship.contra_find (the hidden "
          "cell spared), sf_settled rrship.settled at every POI, and %d surface markets "
          "here_surface, surface_deal and surface_sale" % xn[0], got=xb)
    check(all(roles[r] for r in range(6)), "every role met (NONE P R T D N: %r)" % roles)
    lst = scr.L
    img = open(TI.os88build.at("build/rrscr.bin"), "rb").read()
    mn = bytes([0x26, 0x8A, 0x87]) + struct.pack("<H", RUN + K["RRRN_MNEAR"])
    mnoff = img.index(mn, lst["tr_tail"]) - lst["tr_tail"]
    # (28.19) the THIRD want: the second `cmp byte [tr_dd], imm8` in
    # tr_mpick is TR_DD3's - made 255, no node wants three
    k1 = img.index(bytes([0x80, 0x3E]), lst["tr_mpick"])     # cmp byte [tr_dd], TR_DD2
    k3 = img.index(img[k1:k1 + 4], k1 + 1) + 4 - lst["tr_mpick"]
    check(img[lst["tr_mpick"] + k3] == R.dd_at(3) and R.TRADE["node_d"] == 3,
          "(28.19) tr_mpick's third-want threshold is TR_DD3 %d (node_d 3)" % R.dd_at(3))
    three = sum(1 for g in range(1, N + 1) for t in R.gal_trade(g)["nodes"] if len(t["demands"]) == 3)
    check(three > 20, "(28.19) nodes that want THREE goods are met (%d in galaxies 1-%d)" % (three, N))
    for what, lab, off, b in (("(28.19) no third want", "tr_mpick", k3, bytes([255])),
                              ("a PRODUCES ask of 69", "tr_ask", 1, bytes([69])),
                              ("the back room's salt", "tr_brf", 5, bytes([0x80])),
                              ("the DEMANDS draws off", "tr_ndraw", 0, b"\xc3"),
                              ("(28.18.1) a producer's pick salt", "tr_mkh", 1, bytes([0x4C])),
                              ("(28.18.4) the backward neighbours unread", "tr_back", 0, b"\xc3\x90\x90"),
                              ("(28.17.4) a NEEDED bid of 149", "tr_bid", 5, bytes([149])),
                              ("(15.10.3) HAGGLER ignored", "tr_hag", 0, b"\xc3"),
                              ("(28.17.5) every station beside a settlement", "tr_tail", mnoff,
                               b"\xb0\x07\x90\x90\x90")):
        red = TI.Mod("rrscr", patch=[(lab, off, b)])
        rb, _, _ = run_seeds(red, range(1, 4), random.Random(5), deals=False)
        check(rb, "red arm (%s) FAILS" % what, why="a check that passes with its rule broken tests nothing")
    for what, lab, off, b in (("the fine's % at POLICED 30", "tr_fine", 2, bytes([30])),
                              ("the hidden cell not skipped", "tr_hcell", 0, b"\xb0\xff\xc3"),
                              ("a surface stock of 9", "tr_surf", 0, None),
                              ("a settled WORLD's odds 250", "sf_settled", 0, None)):
        nav = lab == "sf_settled"           # (NAV's: SCR far-calls it, rrnavx.inc)
        if b is None:                       # (an immediate's byte in the code)
            img = open(TI.os88build.at("build/rrnav.bin" if nav else "build/rrscr.bin"), "rb").read()
            lo = (scr.NL if nav else scr.L)[lab]
            pat = {"tr_surf": bytes([0x04, R.SURF["stock"]]),            # add al, TR_SFST
                   "sf_settled": bytes([0xB5, R.SURF["settle_odds"][1]])}[lab]   # mov ch, SF_ODDW
            k = img.index(pat, lo)
            b = pat[:1] + bytes([pat[1] + 1 if lab == "tr_surf" else 250])
            off = k - lo
        if nav:
            red = TI.Mod("rrscr", navpatch=[(lab, off, b)])
        else:
            red = TI.Mod("rrscr", patch=[(lab, off, b)])
        xb2, xn2 = [], [0]
        run_seeds(red, range(1, 3), random.Random(5), deals=False, extra=(xb2, xn2))
        check(xb2, "red arm (%s) FAILS" % what, why="a check that passes with its rule broken tests nothing")
    done("t_regulus_tradeg")


if __name__ == "__main__":
    main()
