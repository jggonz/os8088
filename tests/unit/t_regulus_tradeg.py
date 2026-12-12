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
(tr_xsale: the credits, the units). RED ARMS: a PRODUCES ask of 69, the
back room's odds, the node economy off must each FAIL.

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


def run_seeds(scr, seeds, rnd, quiet=False, deals=True):
    bad, n, roles = [], 0, [0] * 5
    for gs in seeds:
        g, blk, _ = G.new_run(gs)
        for node in range(len(g["nodes"])):
            sy = G.generate(G.node_context(g, node))
            sysb = G.system_bytes(sy)
            sts = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_STATION][:3]
            b = bytearray(blk)
            b[6] = node
            jumps = rnd.randint(0, 600)
            struct.pack_into("<H", b, 16, jumps)
            a = G.run_at("run_trade")
            b[a:a + 64] = rand_trade(rnd, node, sts, jumps)
            run = bytes(b)
            scr.poke(RUN, run)
            scr.poke(SYS, bytes(sysb).ljust(512, b"\0"))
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
    for r_, v in ((UC_X86_REG_CS, TI.MOD), (UC_X86_REG_DS, TI.MOD), (UC_X86_REG_ES, TI.STATE),
                  (UC_X86_REG_AX, ax), (UC_X86_REG_FLAGS, 2)):
        mu.reg_write(r_, v)
    mu.reg_write(UC_X86_REG_IP, self.L[lab])
    mu.emu_start((TI.MOD << 4) + self.L[lab], (TI.MOD << 4) + TI.RET, count=50000000)


TI.Mod.near_regs = near_regs
TI.Mod.near_keepregs = near_keepregs


def main():
    rnd = random.Random(0xC1)
    scr = TI.Mod("rrscr")
    bad, n, roles = run_seeds(scr, range(1, N + 1), rnd)
    check(not bad, "the engine's market, deals and sales equal rrship.here_market / here_deal / "
          "here_sale at %d stations of galaxies 1-%d" % (n, N), got=bad)
    check(all(roles[r] for r in range(5)), "every role met (NONE P R T D: %r)" % roles)
    lst = scr.L
    for what, lab, off, b in (("a PRODUCES ask of 69", "tr_ask", 1, bytes([69])),
                              ("the back room's salt", "tr_brf", 5, bytes([0x80])),
                              ("the node economy off", "tr_econ", 0, b"\x31\xdb\xc3")):
        red = TI.Mod("rrscr", patch=[(lab, off, b)])
        rb, _, _ = run_seeds(red, range(1, 4), random.Random(5), deals=False)
        check(rb, "red arm (%s) FAILS" % what, why="a check that passes with its rule broken tests nothing")
    done("t_regulus_tradeg")


if __name__ == "__main__":
    main()
