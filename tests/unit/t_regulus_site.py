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
  * INTEL'S REMAKE (21.15.5's in_resolve, called by label as
    t_regulus_intel calls it): HERE's record, with its sites shown and one
    SPENT, comes back byte for byte after other nodes are generated -
    si_keep and si_back put the sites back in their order and places;
  * A CIVIL SHIP KILLED (22.15.8): si_tick with EV_E_DEAD, edisp civil or
    not and every faction, over standings either side of the floor -
    RRRN_STAND, RRRN_CIVF, LOST and NAV's line equal rrsite.civil_kill;
    the standing's write and its floor doctored must part it;
  * the INSTRUCTIONS an entry runs (mean, worst), printed;
  * RED ARMS: si_w (the kinds' weights) doctored in the image must DIFFER
    from the reference; in_resolve's `call si_back` made NOPs must lose
    HERE's sites - the row can fail.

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
import t_regulus_intel as I                                 # noqa: E402
import os88build                                            # noqa: E402
import rrsim as SIM                                         # noqa: E402
import rrnav as N                                           # noqa: E402
import rrship as R                                          # noqa: E402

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
    # (24.4.5) MISSION SITES: two KNOWN, NAMED by their models (rrsite.msn_name),
    # and one released while HERE held it (SPENT: the first entry FREES it)
    import rrmsn
    md = rrmsn.SITE_MODELS
    for nd, mdl, st in ((3, md[gseed % 8], S.ST_KNOWN), (4, md[(gseed >> 3) % 8], S.ST_KNOWN),
                        (5, md[(gseed >> 6) % 8], S.ST_SPENT)):
        S.add(run, nd, S.K_MSN, 3, 0, (gseed * 331 + nd) & 0xFF00 | mdl, state=st)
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


def remake(mod, seeds, bad, held=None):
    """in_resolve with HERE's sites shown (every generated one KNOWN, two
    run-time ones, the last shown SPENT) and three nodes pending: HERE's
    record back byte for byte -> the systems compared"""
    import random
    rnd, n = random.Random(22), 0
    held = [0] if held is None else held
    for gs in seeds:
        g = G.galaxy(gs)
        mod.verb(K["RRV_SELFTEST"], gs, 1 << 8)
        here = g["home"]
        blk = bytearray(mod.st(RUN, KEPT))
        for k in range(len(S.gen_sites(blk, here))):
            S.state_put(blk, here, k, S.ST_KNOWN)
        for kind in (S.K_FUEL, S.K_SALVAGE):
            S.add(blk, here, kind, 2, 0, rnd.randrange(65536))
        base = G.system_bytes(G.generate(G.node_context(g, here)))
        rec, blk2, _ = S.enter(bytes(blk), base, here)
        rec = bytearray(rec)
        if rec[3] > base[3]:
            rec[16 + 16 * (rec[3] - 1) + 9] |= S.SITEF_SPENT
        # (24.4.5) a MISSION SITE released while HERE holds it (ms_sfree): its
        # POI SPENT where the player may still be, its record HELD - back too
        blk2 = bytearray(blk2)
        sid = S.add(blk2, here, S.K_MSN, 2, 0, rnd.randrange(256) << 8 | 21)
        if sid is not None and rec[3] < 16:
            seed = struct.unpack_from("<H", blk2, G.run_at("run_sites") + S.GEN_BYTES
                                      + (sid & 7) * S.RT_BYTES + 4)[0]
            r2 = S.append(rec, S.K_MSN, sid, 2, seed)
            if r2 is not None:
                rec = bytearray(r2)
                rec[16 + 16 * (rec[3] - 1) + 9] |= S.SITEF_SPENT
                blk2[G.run_at("run_sites") + S.GEN_BYTES + (sid & 7) * S.RT_BYTES + 1] = \
                    S.K_MSN | S.ST_SPENT << 6
                held[0] += 1
        blk2 = bytes(blk2)
        mod.poke(RUN, blk2)
        mod.poke(SYS, bytes(rec) + bytes(512 - len(rec)))
        pend = sorted(rnd.sample([i for i in range(len(g["nodes"])) if i != here], 3))
        intel = [0] * 32
        for i in pend:
            intel[i] = 0x81
        mod.poke(RUN + K["RRRN_INTEL"], bytes(intel))
        mod.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [K["RRSNF_RUN"] | K["RRSNF_SYS"]])
        mod.poke(K["RRST_NPRIV"], b"NP\0\0\0\0\0\0\0\0")
        mod.mu.mem_write((I.SCENE << 4) + K["RRSL"] + K["RRSL_INTEL"], b"\1")
        mod.near("in_resolve", ds_state=True)
        got = mod.st(SYS, 512)
        if got[:len(rec)] != bytes(rec) or any(got[len(rec):S.rec_len(bytearray(got))]):
            k = next((j for j in range(len(rec)) if got[j] != rec[j]), len(rec))
            bad.append("seed %04X: HERE's record after in_resolve differs at byte %d "
                       "(%d POIs, want %d)" % (gs, k, got[3], rec[3]))
            return n
        n += 1
    return n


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
    # THE ARRIVAL at a FIGHT site, at a TRAFFIC or CONTACT one (its CIVIL
    # ship, 22.15.5: the spawn record byte for byte), and at a talking one
    fbad, fn, tn, cn = arrivals(nav, V, seeds[:3])
    check(not fbad and fn and tn and cn, "THE ARRIVAL: %d FIGHT sites spawn their hostiles and "
          "are SPENT; %d TRAFFIC and CONTACT sites VISITED with their CIVIL ship's spawn record "
          "equal rrsite.arrive's (rrnav.civil_spawn) byte for byte, no INTERCEPTED; %d others "
          "VISITED, nothing spawned" % (fn, cn, tn), "REGULUS-SPEC 22.10, 22.15.5: " + "; ".join(fbad))
    # THE CIVIL FACT (22.15.4): SF_PROV at a run's tick start
    pbad, pn = provocations(nav, V, seeds[0])
    check(not pbad and pn, "THE CIVIL FACT: SF_PROV with each faction in edisp (0..9) - "
          "RRRN_CIVF, the flags and the segment's LOST equal rrsite.provoked (%d cases)" % pn,
          "REGULUS-SPEC 22.15.4: " + "; ".join(pbad))
    pat = bytes([0x08, 0x06]) + struct.pack("<H", RUN + K["RRRN_CIVF"])     # or [RUN+CIVF], al
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    # (22.15.8: the provocation's first, the civil KILL's second)
    if check(len(at) == 2, "si_tick's `or [RN + RRRN_CIVF], al` is in rrnav.bin twice",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0]:at[0] + 4] = b"\x90" * 4
        rn = T.Nav(bytes(red))
        rn.call(K["RRV_INIT"])
        rb, _ = provocations(rn, V, seeds[0])
        check(rb, "RED ARM: the fact not written parts THE CIVIL FACT", "if not, it is checked by nothing")
    # A CIVIL SHIP KILLED (22.15.8, the owner, 2026-12-11): the kill's tick
    kbad, kn, kmoved = civil_kills(nav, V, seeds[0])
    check(not kbad and kn and kmoved, "A CIVIL KILL: EV_E_DEAD with SPAWN_CIVIL or not, each "
          "faction (0..9) and standing - RRRN_STAND, RRRN_CIVF, the segment's LOST and NAV's line "
          "(RRSL_LOSS) equal rrsite.civil_kill (%d cases, %d with the standing moved)" % (kn, kmoved),
          "REGULUS-SPEC 22.15.8: " + "; ".join(kbad))
    nl0 = I.labels(os88build.at("build/rrnav.lst"))
    for what, pat, sub in (
            ("the standing never written",
             bytes([0x88, 0x87]) + struct.pack("<H", RUN + K["RRRN_STAND"]), b"\x90" * 4),
            ("no floor (a kill that bars the stations)",
             bytes([0x3C, S.CIVK_FLOOR & 0xFF, 0x7D]), b"\x3C\x80\x7D")):
        at = [i for i in range(nl0["si_tick"], len(img)) if img.startswith(pat, i)][:1]
        if check(at, "si_tick's civil kill has %r's site" % what, "no red arm"):
            red = bytearray(img)
            red[at[0]:at[0] + len(sub)] = sub
            rn = T.Nav(bytes(red))
            rn.call(K["RRV_INIT"])
            rb, _n, _m = civil_kills(rn, V, seeds[0])
            check(rb, "RED ARM: %s parts A CIVIL KILL" % what, "if not, it is checked by nothing")
    # WHERE YOU HAVE BEEN (17.12.1.4): the marks at a run's tick
    vb, vn, va = visits(nav, V, seeds[0])
    check(not vb and vn and 10 < va < vn, "WHERE YOU HAVE BEEN: %d ticks - run_vmap equals "
          "rrsite.visited (rrnav.visit_tick): HERE's bit set in the run's node's word, none in "
          "open space, every other node's word kept (%d ticks at another node)" % (vn, va),
          "REGULUS-SPEC 17.12.1.4: " + "; ".join(vb))
    print("t_regulus_site: WHERE YOU HAVE BEEN: %d ticks, %d of them at another node" % (vn, va))
    lb = leave_return(nav, V, seeds[0])
    check(not lb, "WHERE YOU HAVE BEEN PER SYSTEM (RR_ABI 130): a place been at, the system left "
          "by a lane and another's place been at, and back - the first system's mark still "
          "there and only its own; and the same after the run is SAVED and CONTINUEd "
          "(rrship.slot_bytes, load_slot)", "REGULUS-SPEC 17.12.1.4: " + "; ".join(lb))
    keep = R.RUN_SAVED                  # RED ARM: the saved part as it was (586)
    R.RUN_SAVED = G.run_at("run_vmap")
    try:
        lr = leave_return(nav, V, seeds[0])
    finally:
        R.RUN_SAVED = keep
    check(any("CONTINUE" in q for q in lr), "RED ARM: a saved part that ends before run_vmap "
          "(586, RR_ABI 129's) loses the marks at CONTINUE", "if not, the save is checked by nothing")
    vm = RUN + K["RRRN_VMAP"]
    nl = I.labels(os88build.at("build/rrnav.lst"))
    t0 = nl["si_tick"]                  # (only si_tick's: the ENCOUNTERS read the
    t1 = min(o for o in nl.values() if o > t0)  # same words, REGULUS-SPEC 23)
    for what, pat, ln, sub in (
            ("the bit not set", bytes([0x09, 0x87]) + struct.pack("<H", vm), 4, b"\x90" * 4),
            ("the node not the word's index (node 0's word, a word a run)",
             bytes([0x8A, 0x1E]) + struct.pack("<H", RUN + K["RRRN_NODE"]), 4, b"\x30\xDB\x90\x90")):
        at = [i for i in range(t0, t1) if img.startswith(pat, i)]
        if check(len(at) == 1, "si_tick's marks: %s is where the red arm looks" % what,
                 "no red arm (%d)" % len(at)):
            red = bytearray(img)
            red[at[0]:at[0] + ln] = sub
            rn = T.Nav(bytes(red))
            rn.call(K["RRV_INIT"])
            check(visits(rn, V, seeds[0])[0] and leave_return(rn, V, seeds[0]),
                  "RED ARM: %s parts WHERE YOU HAVE BEEN, and the return's mark" % what,
                  "if not, the marks are checked by nothing")
    at = img.find(N.civil_bytes())
    if check(at > 0 and img.count(N.civil_bytes()) == 1, "nv_civil is in rrnav.bin once",
             "no red arm"):
        red = bytearray(img)
        red[at], red[at + 1] = red[at + 1], red[at]
        red[at + 4], red[at + 5] = red[at + 5], red[at + 4]
        rn = T.Nav(bytes(red))
        rn.call(K["RRV_INIT"])
        rb = arrivals(rn, V, seeds[:3])[0]
        check(rb, "RED ARM: nv_civil's hulls swapped parts THE ARRIVAL", "if not, the civil "
              "ship's hull is checked by nothing")
        if rb:
            print("t_regulus_site: red arm (nv_civil): %s" % rb[0])
    ins.sort()
    mean = sum(n for n, _, _ in ins) // max(1, len(ins))
    print("t_regulus_site: instructions an ENTRY (si_enter: the node's sites made and "
          "appended): mean %d over %d nodes, worst %d (seed %04X node %d)"
          % (mean, shown, ins[-1][0], ins[-1][1], ins[-1][2]))
    print("t_regulus_site: instructions a TICK with HERE unchanged (si_tick through the "
          "door, the door's own included): worst %d over %d" % (max(idle or [0]), len(idle)))
    rest(nav, img, V, seeds, shown, dn, t0)


def provocations(nav, V, gs):
    """si_tick with SF_PROV and each faction in edisp -> ([what differs], n)"""
    bad, n = [], 0
    nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
    blk = bytearray(peek(nav, RUN, KEPT))
    fo, eo = SIM.offs_of("flags"), SIM.offs_of("edisp")
    for f in range(10):
        for civf in (0, 0x21):
            run = bytearray(blk)
            run[G.run_at("run_civf")] = civf
            nav.poke(RUN, run)
            here = peek(nav, NAVB + V["NVB_HERE"], 1)[0]
            nav.poke(SHERE, [here])
            nav.poke(REC_FLAGS, [0])
            flags = SIM.SF_SYS | SIM.SF_PROV | (SIM.SF_ENEMY if f & 1 else 0)
            nav.poke(fo, [flags])
            nav.poke(eo, [f | SIM.SPAWN_CIVIL])
            nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
            want, wf, rec = S.provoked(bytes(run), flags, f | SIM.SPAWN_CIVIL)
            want = S.visited(want, here)        # (17.12.1.4: the same tick's marks)
            got = peek(nav, RUN, KEPT)
            gf = peek(nav, fo, 1)[0]
            lost = peek(nav, REC_FLAGS, 1)[0] & K["RRSRF_LOST"]
            if got != want[:KEPT] or gf != wf or not lost:
                bad.append("faction %d, CIVF %02X: CIVF %02X (want %02X), flags %02X (want %02X), "
                           "LOST %d" % (f, civf, got[G.run_at("run_civf")],
                                        want[G.run_at("run_civf")], gf, wf, bool(lost)))
                return bad, n
            n += 1
    return bad, n


def civil_kills(nav, V, gs):
    """si_tick with EV_E_DEAD (or not), edisp civil (or not) and each
    faction, over standings either side of the floor -> ([what differs],
    cases, cases with the standing moved)"""
    bad, n, moved = [], 0, 0
    nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
    blk = bytearray(peek(nav, RUN, KEPT))
    fo, eo, vo = SIM.offs_of("flags"), SIM.offs_of("edisp"), SIM.offs_of("events")
    so = G.run_at("run_msn") + 70
    check(so == K["RRRN_STAND"], "rrsite.civil_kill's standing is not RRRN_STAND")
    loss = (I.SCENE << 4) + K["RRSL"] + K["RRSL_LOSS"]
    for f in range(10):
        for st in (-16, -15, -14, -9, -8, -7, -6, -5, 0, 15):
            for ev, civ in ((SIM.EV_E_DEAD, SIM.SPAWN_CIVIL), (0, SIM.SPAWN_CIVIL),
                            (SIM.EV_E_DEAD, 0), (SIM.EV_E_DEAD | SIM.EV_BUMP, SIM.SPAWN_CIVIL | SIM.SPAWN_FIGHTS)):
                run = bytearray(blk)
                run[G.run_at("run_civf")] = 0x10
                for k in range(6):
                    run[so + k] = (st + k * 3 - 8 if k != (f - 1) else st) & 0xFF
                nav.poke(RUN, run)
                here = peek(nav, NAVB + V["NVB_HERE"], 1)[0]
                nav.poke(SHERE, [here])
                nav.poke(REC_FLAGS, [0])
                nav.poke(fo, [SIM.SF_SYS | (SIM.SF_ENEMY if f & 1 else 0)])
                nav.poke(eo, [f | civ])
                nav.poke(vo, list(struct.pack("<H", ev)))
                nav.mu.mem_write(loss, b"\0")
                nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
                want, seen, said = S.civil_kill(bytes(run), ev, f | civ)
                want = S.visited(want, here)
                got = peek(nav, RUN, KEPT)
                lost = bool(peek(nav, REC_FLAGS, 1)[0] & K["RRSRF_LOST"])
                note = bytes(nav.mu.mem_read(loss, 20)).split(b"\0")[0].decode("latin-1")
                wnote = S.CIVK_NOTE if said else ""
                if got != want[:KEPT] or lost != seen or note != wnote:
                    bad.append("faction %d, standing %d, events %04X, edisp %02X: STAND %s (want %s), "
                               "CIVF %02X (want %02X), LOST %d (want %d), the line %r (want %r)"
                               % (f, st, ev, f | civ, got[so:so + 6].hex(), want[so:so + 6].hex(),
                                  got[G.run_at("run_civf")], want[G.run_at("run_civf")],
                                  lost, seen, note, wnote))
                    return bad, n, moved
                n += 1
                moved += said
    return bad, n, moved


def _vtick(nav, V, run, here):
    """one si_tick at the block `run` with HERE `here` (unchanged since the
    last: no arrival) -> the RUN block's kept part after it"""
    nav.poke(RUN, run)
    nav.poke(NAVB + V["NVB_HERE"], [here])
    nav.poke(SHERE, [here])
    nav.poke(REC_FLAGS, [0])
    nav.poke(SIM.offs_of("flags"), [SIM.SF_SYS])
    nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
    return bytes(peek(nav, RUN, KEPT))


def visits(nav, V, gs):
    """(17.12.1.4, RR_ABI 130) WHERE YOU HAVE BEEN: si_tick with HERE
    unchanged, the block's run_node this node or another, every node's
    word of run_vmap random, HERE a POI or open space -> ([what differs],
    ticks, ticks at another node)"""
    import random
    rnd = random.Random(gs)
    bad, n, other = [], 0, 0
    nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
    blk = bytes(peek(nav, RUN, KEPT))
    node = blk[K["RRRN_NODE"]]
    vo = G.run_at("run_vmap")
    for _ in range(80):
        run = bytearray(blk)
        nd = rnd.choice([node, node, (node + 1 + rnd.randrange(31)) & 31])
        run[K["RRRN_NODE"]] = nd
        run[vo:vo + 64] = bytes(rnd.getrandbits(8) for _ in range(64))
        here = rnd.choice(list(range(16)) + [0xFF])
        got = _vtick(nav, V, run, here)
        want = S.visited(bytes(run), here)
        if got != want[:KEPT]:
            bad.append("node %d, HERE %d: run_vmap %s (want %s)" % (
                nd, here, got[vo:vo + 64].hex(), want[vo:vo + 64].hex()))
            return bad, n, other
        n += 1
        other += nd != node
    return bad, n, other


def leave_return(nav, V, gs):
    """(17.12.1.4, RR_ABI 130) a system's place been at, the system left
    (run_node another: a lane's arrival), a place there been at, and back
    (run_node the first again, open space): the first node's word has the
    first place's bit alone, the second's the second's; then the block
    SAVED in a slot record and CONTINUEd from it (rrship.slot_bytes,
    load_slot), the marks are the same and rrnav.map_mark a dot -> [what
    differs]"""
    nav.call(K["RRV_SELFTEST"], gs, 1 << 8)
    blk = bytearray(peek(nav, RUN, KEPT))
    a = blk[K["RRRN_NODE"]]
    b = (a + 7) & 31
    vo = G.run_at("run_vmap")
    blk[vo:vo + 64] = bytes(64)
    pa, pb = 3, 5
    run = _vtick(nav, V, bytes(blk), pa)            # at A's POI 3
    run = bytearray(run)
    run[K["RRRN_FROM"]], run[K["RRRN_NODE"]] = a, b # a lane to B
    run = bytearray(_vtick(nav, V, bytes(run), pb))  # at B's POI 5
    run[K["RRRN_FROM"]], run[K["RRRN_NODE"]] = b, a # and back to A
    run = _vtick(nav, V, bytes(run), 0xFF)          # (open space: no bit)
    wa, wb = S.vmap_word(run, a), S.vmap_word(run, b)
    if (wa, wb) != (1 << pa, 1 << pb):
        return ["back at node %d: its word %04X, node %d's %04X (want %04X, %04X)"
                % (a, wa, b, wb, 1 << pa, 1 << pb)]
    if N.map_mark(pa, 0xFF, wa) != N.VIS_DOT or N.map_mark(pb, 0xFF, wa) == N.VIS_DOT:
        return ["back at node %d: map_mark not the dot at POI %d alone" % (a, pa)]
    sv = bytearray(R.new_run(0, 0, 0x2A17)[1])     # (a pilot's LIVE run, whose
    sv[K["RRRN_NODE"]] = a                          # record the fence keeps,
    sv[vo:vo + 64] = run[vo:vo + 64]                # carrying NAV's marks)
    rec = R.slot_bytes(2, R.SS_LIVE, R.meta_new(), run=bytes(sv))
    why, got = R.load_slot(rec, 2)
    if why != R.SW_OK:
        return ["the saved record refused (%s)" % why]
    cr = bytes(got["run"]) + bytes(KEPT - len(got["run"]))
    if (S.vmap_word(cr, a), S.vmap_word(cr, b)) != (1 << pa, 1 << pb):
        return ["after SAVE and CONTINUE: node %d's word %04X, node %d's %04X (want %04X, %04X)"
                % (a, S.vmap_word(cr, a), b, S.vmap_word(cr, b), 1 << pa, 1 << pb)]
    return []


def arrivals(nav, V, seeds):
    """the arrival at every site of the first nodes -> ([bad], fights,
    talking, civil)"""
    fbad, fn, tn, cn = [], 0, 0, 0
    so = SIM.offs_of("seed")
    for gs in seeds:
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
                nav.poke(so, struct.pack("<H", (gs * 7 + p * 977 + i * 31) & 0xFFFF))
                nav.call(K["RRV_SELFTEST"], 0, 5 << 8)
                st = S.state_get(bytearray(peek(nav, RUN, KEPT)), i, sid)
                spawn = peek(nav, NAVB + V["NVB_SPAWN"], 11)
                flag = peek(nav, SYS + 16 + 16 * p + 9, 1)[0]
                seed = struct.unpack("<H", peek(nav, so, 2))[0]
                if kind == S.K_FIGHT:
                    ok = st == S.ST_SPENT and spawn[0] == 1 and flag & S.SITEF_SPENT \
                        and spawn[3] & 31 == (poi[10] or rec[14]) & 15
                    fn += 1
                elif kind in (S.K_CIVILIAN, S.K_DISCUSSION):
                    _r, _u, want = S.arrive(run2, rec, i, p, seed)
                    ok = st == S.ST_VISITED and spawn == want and not flag & S.SITEF_SPENT
                    cn += 1
                else:
                    ok = st == S.ST_VISITED and spawn[0] == 0 and not flag & S.SITEF_SPENT
                    tn += 1
                if not ok:
                    fbad.append("seed %04X node %d POI %d kind %d: state %d spawn %s flag %02X"
                                % (gs, i, p, kind, st, spawn.hex(), flag))
                    break
            if fbad:
                break
    return fbad, fn, tn, cn


def rest(nav, img, V, seeds, shown, dn, t0):
    # INTEL'S REMAKE: HERE's sites across in_resolve
    nav2 = I.Mod("rrnav")
    nav2.verb(K["RRV_INIT"])
    rbad, held = [], [0]
    nr = remake(nav2, seeds, rbad, held)
    check(not rbad and nr and held[0], "INTEL'S REMAKE: %d homes with their sites shown (one "
          "SPENT; %d a released MISSION SITE HELD, the owner's '+NPW[???') come back byte for "
          "byte from in_resolve (si_keep, si_back)" % (nr, held[0]),
          "REGULUS-SPEC 22.9, 21.15.5, 24.4.5: " + "; ".join(rbad))
    nl = I.labels(os88build.at("build/rrnav.lst"))
    tgt = nl["si_back"]
    j = next(i for i in range(nl["in_resolve"], nl["in_resolve"] + 400)
             if img[i] == 0xE8 and (i + 3 + struct.unpack_from("<h", img, i + 1)[0]) & 0xFFFF == tgt)
    red = I.Mod("rrnav", patch=[("in_resolve", j - nl["in_resolve"], b"\x90\x90\x90")])
    red.verb(K["RRV_INIT"])
    rbad = []
    remake(red, seeds[:3], rbad)
    check(bool(rbad), "RED ARM: in_resolve without si_back loses HERE's sites",
          "the remake is not tested - the row cannot fail")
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
    # RED ARM (24.4.5): si_enter frees no HELD mission site - the block differs
    at = img.find(bytes([0x3C, S.K_MSN | S.ST_SPENT << 6]))
    if check(at > 0 and img.count(bytes([0x3C, S.K_MSN | S.ST_SPENT << 6])) == 1,
             "si_enter's held-site test is in rrnav.bin once", "the red arm would patch nothing"):
        red = bytearray(img)
        red[at + 1] = 0xFF
        rn = T.Nav(bytes(red))
        rn.call(K["RRV_INIT"])
        rb = []
        entry_pass(rn, seeds[0], [], rb)
        check(rb, "RED ARM: si_enter keeps a HELD mission site, the block DIFFERS",
              "the entry's free is not tested")
    print("t_regulus_site: %d galaxies, %d entries, %d discoveries in %.0f s"
          % (len(seeds), shown, dn, time.time() - t0))
    done("t_regulus_site")


if __name__ == "__main__":
    main()
