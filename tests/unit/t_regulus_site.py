#!/usr/bin/env python3
"""t_regulus_site - Regulus Run's SITES as ASSEMBLED in NAV (apps/regulus/
rrsite.inc in a private tree's rrnav.bin) equal the reference, tools/
rrsite.py, BYTE FOR BYTE, on an 8086 emulated by unicorn (REGULUS-SPEC 22 in
docs/REGULUS-SPEC.md, the row `regulus-site-exact`).

Host only, no MartyPC: t_regulus_genmod's harness, through NAV's SELFTEST
door (DH 1 NEW RUN; 2 a node's system; 4 a node's SITES into RRST_SYS,
si_enter; 5 si_tick):

  * rrsite.py's own selfcheck (the table, the append, the discovery);
  * NEW RUN: the RUN block's [0, RUN_KEPT) - the site table in it - and the
    home record WITH its sites equal `rrgal.new_run`'s;
  * THE ENTRY at every node of SEEDS galaxies, its generated sites' states
    mixed (HIDDEN, KNOWN, VISITED, SPENT by a hash) and run-time records
    added: RRST_SYS after si_enter equals `rrsite.enter`'s record, the run
    block's states equal its, and RRLN_SANCH holds its anchors;
  * THE DISCOVERY: HERE an anchor, si_tick - the record equals
    `rrsite.found`'s, the site KNOWN, the segment's recording LOST; a tick
    with HERE unchanged changes nothing;
  * THE ARRIVAL at a FIGHT site: the spawn record pending, the site SPENT
    (the table's state and the POI's flag); at a talking one VISITED;
  * the INSTRUCTIONS an entry runs (mean, worst), printed;
  * RED ARM: si_w (the kinds' weights) doctored in the image must DIFFER from
    the reference - the row can fail.

    python3 tests/unit/t_regulus_site.py [--seeds N]
"""
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrgal as G                                           # noqa: E402
import rrsite as S                                          # noqa: E402
import t_regulus_genmod as T                                # noqa: E402

K = T.K
SYS = K["RRST_SYS"]
RUN = K["RRST_RUN"]
NAVB = K["RRST_NAV"]
KEPT = G.run_at(G.RUN_KEPT)
SITES = K["RRRN_SITES"]
SANCH = RUN + K["RRRN_LANE"] + K["RRLN_SANCH"]
SHERE = RUN + K["RRRN_LANE"] + K["RRLN_SHERE"]
REC_FLAGS = K["RRST_REC"] + K["RRSR_FLAGS"]
SEEDS = 6


def nvb(tree):
    """NVB_* out of the tree's rrnav.inc (rrnav.py's NAV block)"""
    out = {}
    for ln in open(os.path.join(tree, "rrgen", "rrnav.inc")):
        m = re.match(r"(NVB_\w+)\s+equ\s+(\d+)", ln)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def peek(nav, off, n):
    return bytes(nav.mu.mem_read((T.STATE << 4) + off, n))


def states_for(gseed, node, n):
    """a node's sites' states, mixed by a hash (the row's own, not the game's)"""
    h = (gseed * 31 + node * 7) & 0xFF
    return [(h >> (2 * k)) & 3 for k in range(n)]


def entry_pass(nav, gseed, ins, bad):
    """NEW RUN on gseed, then every node's ENTRY with mixed states -> the
    nodes and their anchors met"""
    nav.call(K["RRV_SELFTEST"], gseed, 1 << 8)
    blk = bytearray(peek(nav, RUN, KEPT))
    g, wb, wr = G.new_run(gseed)
    if bytes(blk) != wb:
        k = next(i for i in range(KEPT) if blk[i] != wb[i])
        bad.append("seed %04X: NEW RUN's block byte %d guest %s rrgal %s"
                   % (gseed, k, blk[k:k + 8].hex(), wb[k:k + 8].hex()))
        return []
    sy = peek(nav, SYS, 512)
    if sy[:len(wr)] != wr:
        k = next(i for i in range(len(wr)) if sy[i] != wr[i])
        bad.append("seed %04X: the home record byte %d guest %s rrgal %s"
                   % (gseed, k, sy[k:k + 8].hex(), wr[k:k + 8].hex()))
        return []
    run = bytearray(blk)
    # run-time records: three, on nodes 1, 2 and the home (kinds 8, 10, 3)
    for nd, kind in ((1, S.K_FUEL), (2, S.K_DEPOT), (g["home"], S.K_FIGHT)):
        S.add(run, nd, kind, 3, 0, (gseed * 977 + nd) & 0xFFFF)
    met = []
    for i in range(len(g["nodes"])):
        gen = S.gen_sites(run, i)
        o = G.run_at("run_sites") + i
        run[o] = 0
        for k, st in enumerate(states_for(gseed, i, len(gen))):
            run[o] |= st << (2 * k)
        nav.poke(RUN, run)
        nav.call(K["RRV_SELFTEST"], 0, (2 << 8) | i)
        base = G.system_bytes(G.generate(G.node_context(g, i)))
        n = nav.call(K["RRV_SELFTEST"], 0, (4 << 8) | i)
        ins.append((n, gseed, i))
        got = peek(nav, SYS, 512)
        want, run2, anc = S.enter(bytes(run), base, i)
        if got[:len(want)] != want or any(got[len(want):S.rec_len(bytearray(got))]):
            k = next((j for j in range(len(want)) if got[j] != want[j]), len(want))
            bad.append("seed %04X node %d: the entry's record byte %d guest %s rrsite %s"
                       % (gseed, i, k, got[k:k + 8].hex(), want[k:k + 8].hex()))
            return met
        gb = peek(nav, RUN, KEPT)
        if gb != run2:
            k = next(j for j in range(KEPT) if gb[j] != run2[j])
            bad.append("seed %04X node %d: the block's byte %d after the entry" % (gseed, i, k))
            return met
        sa = peek(nav, SANCH, 6)
        wa = [0xFF] * 6
        for sid, a in anc:
            wa[2 * sid], wa[2 * sid + 1] = sid, a
        if list(sa) != wa:
            bad.append("seed %04X node %d: RRLN_SANCH %s, rrsite %s" % (gseed, i, sa.hex(), bytes(wa).hex()))
            return met
        run = bytearray(run2)
        if anc:
            met.append((i, bytes(run), want, anc))
    return met


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    V = nvb(t.dir)
    t0 = time.time()
    check(S.selfcheck(), "rrsite.py's selfcheck: the table, the append, the discovery",
          "REGULUS-SPEC 22: the reference is wrong before the guest is compared")
    seeds = [0x2A17, 0xC0DE, 0x1234, 0, 0xFFFF, 0x0BEE][:max(1, nseeds)]
    s = 7
    while len(seeds) < nseeds:
        seeds.append((s * 2654435761 >> 9) & 0xFFFF)
        s += 1
    nav = T.Nav(img)
    nav.call(K["RRV_INIT"])
    bad, ins, found = [], [], []
    nn = 0
    for gs in seeds:
        found += [(gs,) + m for m in entry_pass(nav, gs, ins, bad)]
        nn += len(G.galaxy(gs)["nodes"])
        if bad:
            break
    check(not bad, "%d galaxies: NEW RUN's block and home record, and the ENTRY at all %d "
          "nodes (states mixed, run-time records added): RRST_SYS, the site table and "
          "RRLN_SANCH equal rrsite.enter" % (len(seeds), nn), "REGULUS-SPEC 22.9: " + "; ".join(bad))
    shown = sum(1 for _ in ins)
    # THE DISCOVERY at an anchor: si_tick (door 5)
    dbad, dn, idle = [], 0, []
    for gs, i, run, rec, anc in found[:40]:
        g = G.galaxy(gs)
        sid, a = anc[0]
        nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
        nav.poke(RUN, run)
        nav.poke(RUN + K["RRRN_NODE"], [i])
        nav.poke(SYS, rec + bytes(512 - len(rec)))
        sa = [0xFF] * 6
        for s_, a_ in anc:
            sa[2 * s_], sa[2 * s_ + 1] = s_, a_
        nav.poke(SANCH, sa)
        nav.poke(SHERE, [0xFE])
        nav.poke(NAVB + V["NVB_HERE"], [a])
        nav.poke(REC_FLAGS, [0])
        nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
        got = peek(nav, SYS, 512)
        want, run2, ids = S.found(run, rec, i, a, anc)
        # (the arrival at the anchor itself: a body, so no site there)
        so = G.run_at("run_sites")      # (the site table: the door's own path moves the flags)
        gb = peek(nav, RUN + so, S.TABLE_BYTES)
        if got[:len(want)] != want or gb != run2[so:so + S.TABLE_BYTES] or not ids:
            dbad.append("seed %04X node %d: found at POI %d differs (ids %r)" % (gs, i, a, ids))
            break
        if not peek(nav, REC_FLAGS, 1)[0] & K["RRSRF_LOST"]:
            dbad.append("seed %04X node %d: a discovery left the segment's recording" % (gs, i))
            break
        before = peek(nav, SYS, 512)
        idle.append(nav.call(K["RRV_SELFTEST"], 0, 5 << 8))
        if peek(nav, SYS, 512) != before:
            dbad.append("seed %04X node %d: a second tick at the same HERE moved the record" % (gs, i))
            break
        dn += 1
    check(not dbad and dn >= 10, "THE DISCOVERY: %d hidden sites found at their anchors - the "
          "record equals rrsite.found, the site KNOWN, the segment LOST; HERE unchanged, nothing"
          % dn, "REGULUS-SPEC 22.9: " + "; ".join(dbad))
    # THE ARRIVAL at a FIGHT site, and at a talking one
    fbad, fn, tn = [], 0, 0
    for gs in seeds[:3]:
        g = G.galaxy(gs)
        nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
        blk = bytearray(peek(nav, RUN, KEPT))
        for i in range(len(g["nodes"])):
            gen = S.gen_sites(blk, i)
            if not gen:
                continue
            for k in range(len(gen)):
                S.state_put(blk, i, k, S.ST_KNOWN)
            base = G.system_bytes(G.generate(G.node_context(g, i)))
            rec, run2, _ = S.enter(bytes(blk), base, i)
            for p in range(base[3], rec[3]):
                poi = S.rec_poi(rec, p)
                kind, sid = poi[9] & 15, poi[11]
                nav.poke(RUN, run2)
                nav.poke(RUN + K["RRRN_NODE"], [i])
                nav.poke(SYS, rec + bytes(512 - len(rec)))
                nav.poke(SHERE, [0xFE])
                nav.poke(SANCH, [0xFF] * 6)
                nav.poke(NAVB + V["NVB_HERE"], [p])
                nav.poke(NAVB + V["NVB_SPAWN"], [0])
                nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
                st = S.state_get(bytearray(peek(nav, RUN, KEPT)), i, sid)
                spawn = peek(nav, NAVB + V["NVB_SPAWN"], 11)
                flag = peek(nav, SYS + 16 + 16 * p + 9, 1)[0]
                if kind == S.K_FIGHT:
                    ok = st == S.ST_SPENT and spawn[0] == 1 and flag & S.SITEF_SPENT \
                        and spawn[3] & 31 == (poi[10] or rec[14]) & 15
                    fn += 1
                else:
                    ok = st == S.ST_VISITED and spawn[0] == 0 and not flag & S.SITEF_SPENT
                    tn += 1
                if not ok:
                    fbad.append("seed %04X node %d POI %d kind %d: state %d spawn %s flag %02X"
                                % (gs, i, p, kind, st, spawn.hex(), flag))
                    break
            if fbad:
                break
    check(not fbad and fn and tn, "THE ARRIVAL: %d FIGHT sites spawn their hostiles and are SPENT; "
          "%d others VISITED, nothing spawned" % (fn, tn), "REGULUS-SPEC 22.10: " + "; ".join(fbad))
    ins.sort()
    mean = sum(n for n, _, _ in ins) // max(1, len(ins))
    print("t_regulus_site: instructions an ENTRY (si_enter: the node's sites made and "
          "appended): mean %d over %d nodes, worst %d (seed %04X node %d)"
          % (mean, shown, ins[-1][0], ins[-1][1], ins[-1][2]))
    print("t_regulus_site: instructions a TICK with HERE unchanged (si_tick through the "
          "door, the door's own included): worst %d over %d" % (max(idle or [0]), len(idle)))
    # RED ARM: the kinds' weights doctored
    row = bytes(S.SITE_W[0])
    at = img.find(row)
    if check(at > 0 and img.count(row) == 1, "si_w is in rrnav.bin once",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[at], red[at + 2] = red[at + 2], red[at]
        rn = T.Nav(bytes(red))
        rn.call(K["RRV_INIT"])
        rb = []
        for gs in seeds[:3]:
            entry_pass(rn, gs, [], rb)
            if rb:
                break
        check(rb, "RED ARM: doctored kind weights DIFFER from the reference",
              "if not, this row compares nothing")
        if rb:
            print("t_regulus_site: red arm: %s" % rb[0])
    print("t_regulus_site: %d galaxies, %d entries, %d discoveries in %.0f s"
          % (len(seeds), shown, dn, time.time() - t0))
    done("t_regulus_site")


if __name__ == "__main__":
    main()
