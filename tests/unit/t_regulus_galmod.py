#!/usr/bin/env python3
"""t_regulus_galmod - Regulus Run's GALAXY GENERATOR and NEW RUN as ASSEMBLED
in NAV (apps/regulus/rrgalg.inc in a private tree's rrnav.bin) equal the
reference, `rrgal.new_run` and `rrgal.node_context`, BYTE FOR BYTE, on an
8086 emulated by unicorn (REGULUS-SPEC 18.17 in docs/REGULUS-SPEC.md, the
row `regulus-gal-exact`).

Host only, no MartyPC: t_regulus_genmod's harness, through NAV's SELFTEST
door with 18.17's selector in DH (1 NEW RUN, AX the galaxy seed; 2 a node's
system, DL the node, of the galaxy in the block):

  * RRRN_* in rrabi.inc are rrgal.run_layout's offsets, and the block fits;
  * SEEDS galaxy seeds (a hashed spread, 2A17h, C0DEh, 0, FFFFh) and the
    reference's hard ones (a refusal by DEGREE, one by HOPS, three
    attempts): the RUN block's [0, RUN_KEPT) and RRST_SYS's home record
    equal `new_run`'s, and RRRN_LCOST (27.3.1: every lane's cost) equals
    `lcost_bytes` - and every node's system (door 2) equals
    `system_bytes(generate(node_context(g, i)))`, the bytes past it zero;
  * the candidate BANDS (18.17): the band's capacity lowered from 128 to 5
    in the image (the one `cmp bl, G_NCMAX`), so every galaxy halves its
    band again and again - the result must not move;
  * INIT with RRSNF_RUN | RRSNF_SYS | RRSNF_NEW and the galaxy seed, then
    one TICK: the block and RRST_SYS are the run's both times, and the TICK
    does not generate the galaxy twice (rg_runok: its instructions are a
    fraction of INIT's);
  * the INSTRUCTIONS a NEW RUN runs (mean, worst), printed;
  * RED ARM: rg_tdelta (the node roll's tier deltas, 21.1) doctored in the image must
    DIFFER from the reference - the row can fail.

    python3 tests/unit/t_regulus_galmod.py [--seeds N]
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
import t_regulus_genmod as T                                # noqa: E402

K = T.K
SYS = K["RRST_SYS"]
RUN = K["RRST_RUN"]
KEPT = G.run_at(G.RUN_KEPT)
SEEDS = 16
# found by rrgal.galaxy over every seed from 0: the first four refused by a
# node's DEGREE, the first four by HOPS (home to REGULUS under 7), the first
# four that take three attempts
HARD = [57, 670, 4629, 4806, 8, 13, 106, 107, 623, 1651, 2533, 5342]   # (GALVER 3)


def seedlist(n):
    out = [0x2A17, 0xC0DE, 0, 0xFFFF]
    s = 0
    while len(out) < n:
        out.append((s * 2654435761 >> 9) & 0xFFFF)
        s += 1
    return out


def newrun(nav, gseed):
    """-> (block [0, KEPT), RRST_SYS 512, instructions)"""
    n = nav.call(K["RRV_SELFTEST"], gseed, 1 << 8)
    m = nav.mu
    return (bytes(m.mem_read((T.STATE << 4) + RUN, KEPT)),
            bytes(m.mem_read((T.STATE << 4) + SYS, 512)), n)


def compare(nav, gseed, nodes=True):
    """-> (what differs, or None; instructions of the NEW RUN)"""
    blk, sy, n = newrun(nav, gseed)
    g, wb, wr = G.new_run(gseed)
    if blk != wb:
        k = next(i for i in range(KEPT) if blk[i] != wb[i])
        return "seed %04X: the block's byte %d guest %s rrgal %s" % (
            gseed, k, blk[k:k + 8].hex(), wb[k:k + 8].hex()), n
    if sy[:len(wr)] != wr or any(sy[len(wr):]):
        k = next((i for i in range(len(wr)) if sy[i] != wr[i]), len(wr))
        return "seed %04X: the home system's byte %d guest %s rrgal %s" % (
            gseed, k, sy[k:k + 8].hex(), wr[k:k + 8].hex()), n
    # (GALVER 5, REGULUS-SPEC 27.3.1) every lane's cost, g_lcost's RRRN_LCOST
    lc = bytes(nav.mu.mem_read((T.STATE << 4) + RUN + K["RRRN_LCOST"], 32))
    if lc != G.lcost_bytes(g):
        return "seed %04X: RRRN_LCOST guest %s rrgal %s" % (gseed, lc.hex(), G.lcost_bytes(g).hex()), n
    if nodes:
        for i in range(len(g["nodes"])):
            nav.call(K["RRV_SELFTEST"], 0, (2 << 8) | i)
            sy = bytes(nav.mu.mem_read((T.STATE << 4) + SYS, 512))
            w = G.system_bytes(G.generate(G.node_context(g, i)))
            if sy[:len(w)] != w or any(sy[len(w):]):
                k = next((j for j in range(len(w)) if sy[j] != w[j]), len(w))
                return "seed %04X node %d: byte %d guest %s rrgal %s" % (
                    gseed, i, k, sy[k:k + 8].hex(), w[k:k + 8].hex()), n
    return None, n


def run(img, seeds, nodes=True):
    nav = T.Nav(img)
    nav.call(K["RRV_INIT"])
    bad, ins = [], []
    for s in seeds:
        why, n = compare(nav, s, nodes)
        ins.append((n, s))
        if why:
            bad.append(why)
            if len(bad) >= 3:
                break
    return bad, ins


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    t0 = time.time()
    # the block's fields: rrabi.inc's RRRN_* against rrgal.run_layout
    lay, size = G.run_layout()
    miss = []
    for name, at, n, why in lay:
        sym = "RRRN_" + name[4:].upper()
        if sym in K and K[sym] != at:
            miss.append("%s %d, rrgal %d" % (sym, K[sym], at))
    for sym in ("RRRN_GAL", "RRRN_NODES", "RRRN_NAMES", "RRRN_LANE", "RRRN_WORK"):
        if sym not in K:
            miss.append(sym + " missing")
    check(not miss and K["RRRN_SIZE"] == size and RUN + size <= K["RRST_PRIV"],
          "RRRN_* are rrgal.run_layout's offsets; the block (%d bytes) ends at or before "
          "RRST_PRIV" % size, "REGULUS-SPEC 18.17: " + "; ".join(miss))
    # every seed: the block, the home system, every node's system
    seeds = seedlist(nseeds)
    bad, ins = run(img, seeds)
    nn = sum(len(G.galaxy(s)["nodes"]) for s in seeds)
    check(not bad, "%d galaxy seeds: NAV's RUN block [0, %d) and home record equal "
          "rrgal.new_run, and all %d nodes' systems equal node_context's" % (len(seeds), KEPT, nn),
          "REGULUS-SPEC 18.17: " + "; ".join(bad))
    why = dict()
    for s in HARD:
        st = {}
        g = G.galaxy(s, st)
        for w in st.get("gwhy", {}):
            why[w] = why.get(w, 0) + 1
        why["tries%d" % g["tries"]] = why.get("tries%d" % g["tries"], 0) + 1
    hb, hins = run(img, HARD)
    check(not hb and why.get("degree") and why.get("short") and why.get("tries3"),
          "the refusal path: %d seeds refused by degree, by hops, and three attempts, "
          "equal the reference (%r)" % (len(HARD), sorted(why.items())), "; ".join(hb))
    # the candidate bands: capacity 128 -> 5 in the image, the same galaxies
    pat = bytes([0x80, 0xFB, 0x80])                    # cmp bl, 128 (G_NCMAX)
    at = [i for i in range(len(img) - 3) if img[i:i + 3] == pat]
    if check(len(at) == 1, "the band's capacity compare is in rrnav.bin once",
             "the band arm would patch nothing"):
        b5 = bytearray(img)
        b5[at[0] + 2] = 5
        bb, bins = run(bytes(b5), [0x2A17, 57, 4884, 8], nodes=False)
        check(not bb, "the candidate BANDS at a capacity of 5 (halved again and again): "
              "the same blocks (%d instructions a run, not %d)"
              % (sum(n for n, _ in bins) // len(bins), sum(n for n, _ in ins[:4]) // 4),
              "; ".join(bb))
    # the door's path: INIT, then one TICK, with RRSNF_RUN
    nav = T.Nav(img)
    sc = K["RRST_SCEN"]
    fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"] | K["RRSNF_RUN"]
    nav.poke(sc + K["RRSN_FLAGS"], [fl])
    nav.poke(sc + K["RRSN_SYSSEED"], struct.pack("<H", 0x2A17))
    ni = nav.call(K["RRV_INIT"])
    a = bytes(nav.mu.mem_read((T.STATE << 4) + RUN, KEPT))
    sa = bytes(nav.mu.mem_read((T.STATE << 4) + SYS, 512))
    nt = nav.call(K["RRV_M_TICK"], 0)
    b = bytes(nav.mu.mem_read((T.STATE << 4) + RUN, KEPT))
    sb = bytes(nav.mu.mem_read((T.STATE << 4) + SYS, 512))
    g, wb, wr = G.new_run(0x2A17)
    check(a == wb and b == wb and sa[:len(wr)] == wr and sb[:len(wr)] == wr,
          "INIT and the first TICK with RRSNF_RUN: the block and RRST_SYS are galaxy "
          "2A17's run (home node %d, %s)" % (g["home"], g["nodes"][g["home"]]["name"]),
          "REGULUS-SPEC 18.17's NEW RUN, step 3")
    check(nt * 4 < ni, "the TICK after INIT does not generate the galaxy again "
          "(rg_runok: %d instructions, INIT %d)" % (nt, ni), "REGULUS-SPEC 18.17 step 4")
    # cost
    alln = sorted(ins + hins)
    mean = sum(n for n, _ in ins) // len(ins)
    print("t_regulus_galmod: instructions a NEW RUN (galaxy, fields, home system): mean %d "
          "over %d seeds, worst %d (seed %04X, of the hard ones too)"
          % (mean, len(ins), alln[-1][0], alln[-1][1]))
    # RED ARM: the node roll's tier deltas doctored (REGULUS-SPEC 21.1)
    row = bytes(d & 0xFF for d in G.TIER_DELTA) + bytes(f & 0xFF for f in G.FUEL_FAC)
    at = img.find(row)
    if check(at > 0 and img.count(row) == 1, "rg_tdelta is in rrnav.bin once",
             "the red arm would patch nothing"):
        red = bytearray(img)
        for k in range(5, 11):
            red[at + k] = 2
        rb, _ = run(bytes(red), seeds[:4], nodes=False)
        check(rb, "RED ARM: a doctored tier delta table DIFFERS from the reference",
              "if not, this row compares nothing")
        if rb:
            print("t_regulus_galmod: red arm: %s" % rb[0])
    # RED ARM (27.3.1): rg_lcodds' DETOUR rows made the hop tree's - the
    # lanes' costs (RRRN_LCOST, and the repair's flags after them) must part
    lrow = bytes(c for row in G.LCOST_ODDS for pair in row for c in pair)
    at = img.find(lrow)
    if check(at > 0 and img.count(lrow) == 1, "rg_lcodds is in rrnav.bin once",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[at + 18:at + 36] = lrow[:18]
        rb, _ = run(bytes(red), seeds[:4], nodes=False)
        check(rb, "RED ARM: rg_lcodds' detour rows the hop tree's DIFFER from the reference",
              "if not, RRRN_LCOST is compared with nothing")
        if rb:
            print("t_regulus_galmod: red arm (lane odds): %s" % rb[0])
    # (21.14) THE HOME'S FACTS: the block compared above holds them (fa_stamp
    # at NEW RUN against rrship.node_facts) - what they covered
    import rrship as SH
    fa = G.run_at("run_facts")
    seen = set()
    for s_ in seeds:
        g_, wb_, _ = G.new_run(s_)
        f_ = SH.facts_get(wb_[fa:fa + SH.FACTS_BYTES], g_["home"])
        seen.add(("fuel", (f_[0] >> 2) & 3))
        seen |= {("haz", k) for k in range(4) if f_[1] >> k & 1}
        seen.add(("st", f_[0] & 3))
    check(("haz", 0) in seen and ("haz", 3) in seen and len([x for x in seen if x[0] == "st"]) >= 2,
          "the home's FACTS (21.14) in the compared blocks: %s" % sorted(seen),
          "the seeds exercise too little of fa_stamp")
    # (a home's first station offers everything, so the services' draws are
    # red-armed where they decide: t_regulus_lanemod's arrivals)
    print("t_regulus_galmod: %d galaxies and %d node systems compared in %.0f s"
          % (len(seeds) + len(HARD), nn, time.time() - t0))
    done("t_regulus_galmod")


if __name__ == "__main__":
    main()
