#!/usr/bin/env python3
"""t_regulus_gal - Regulus Run's SYSTEM GENERATOR reference, tools/rrgal.py,
is the specification NAV's `rrgen` is held to (docs/REGULUS-SPEC.md 18;
docs/plans/completed/REGULUS-GALAXY-PLAN.md 11.1).

Host only, and the FAST configuration of the reference's own proofs: the
full `rrgal.py --selfcheck` (200 seeds, 64 galaxies) is minutes; this row
runs 16 seeds and 8 galaxies (about 9 s) and adds what the selfcheck cannot
say about itself:

  * `rrgal.py --selfcheck --seeds 16 --galaxies 8` passes all 8 groups
    (KESTREL's record unchanged at GENVER 0; determinism; rrnav's proofs on
    every generated system; cost and size; panel text; the galaxy; the
    owner's decisions as numbers; the RUN block);
  * `rrgal.py emit SEED` - the bytes the guest's RRST_SYS is diffed against
    (regulus-gen-exact) - IS `system_bytes(generate(...))`, and its head
    carries 18.3's bytes: GENVER 1, the seed, tier 1, faction 0, rule set 0;
  * the generator is a function of the seed: two seeds of a pair differ,
    one seed twice is one record;
  * THE REGULUS SYSTEM (18.26): every Regulus node of 256 galaxies is the
    body round its lanes' gates, first attempt; no other system has the
    DYSON; SETUP's name is the record's star name (red arm: a body station
    moved inside the sphere's stand is refused by `check`);
  * RED ARMS: the tunnel bent to twice the nesting limit (LANE_BEND 512)
    FAILS `lane_nested`, and a name that repeats a pair (VEVEVOS) fails
    `name_ok` - so both checks can fail.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrgal as G                                           # noqa: E402

TOOL = os.path.join(ROOT, "tools", "rrgal.py")


def selfcheck():
    r = subprocess.run([sys.executable, TOOL, "--selfcheck", "--seeds", "16", "--galaxies", "8"],
                       cwd=ROOT, capture_output=True, text=True, timeout=600)
    m = re.search(r"rrgal selfcheck: (\d+) groups passed", r.stdout)
    check(r.returncode == 0 and m and int(m.group(1)) >= 8,
          "rrgal.py --selfcheck (16 seeds, 8 galaxies) passes all 8 groups",
          "REGULUS-SPEC 18: the reference the guest's generator is diffed against "
          "has moved under its own proofs",
          got="rc %d: %s%s" % (r.returncode, r.stdout[-400:], r.stderr[-800:]),
          want="rc 0, 8 groups")


def emit():
    r = subprocess.run([sys.executable, TOOL, "emit", "0x1234"], cwd=ROOT,
                       capture_output=True, text=True, timeout=60)
    got = bytes.fromhex("".join(l[6:] for l in r.stdout.splitlines() if not l.startswith(";")))
    want = G.system_bytes(G.generate(G.context(0x1234)))
    eq(got, want, "`rrgal.py emit 0x1234` is the generated record byte for byte",
       "REGULUS-SPEC 18.3: regulus-gen-exact diffs the guest against emit's output")
    eq(list(want[9:16]), [G.GENVER, 0x34, 0x12, 0, 1, 0, 0],
       "the head: GENVER, dw seed, the name's POI, tier 1, faction 0, rule set 0",
       "REGULUS-SPEC 18.3: what a recording and the host's replay identify it by")


def determinism():
    a = G.system_bytes(G.generate(G.context(0x0BAD)))
    b = G.system_bytes(G.generate(G.context(0x0BAD)))
    c = G.system_bytes(G.generate(G.context(0x0BAE)))
    check(a == b and a != c, "one seed is one record; the next seed another",
          "REGULUS-SPEC 18.4: the system is a pure function of the seed")


def red_arms():
    keep = G.LANE_OPTIONS["W1c"]
    G.LANE_OPTIONS["W1c"] = (keep[0], 512)
    try:
        bad, slack = G.lane_nested("W1c", "cga", 64)
    finally:
        G.LANE_OPTIONS["W1c"] = keep
    check(bad > 0, "RED ARM: the tunnel at twice the nesting limit is refused "
          "(%d frames, slack %d)" % (bad, slack),
          "a lane_nested that passes everything proves nothing about the owner's 'inside'")
    check(not G.name_ok("VEVEVOS", (), 8) and G.name_ok("ZADOR", (), 8),
          "RED ARM: name_ok refuses VEVEVOS and takes ZADOR",
          "REGULUS-SPEC 18.6's name rules")
    # G-S7 (18.23): the gates at their lanes' bearings - and a context whose
    # bearings are MIRRORED (the map's y not turned up) is caught
    g = G.galaxy(0x2A17)
    check(not G.check_placement(g), "G-S7: galaxy 2A17's gates at their lanes' bearings",
          G.check_placement(g))
    real = G.node_context

    def mirrored(gg, i):
        c = real(gg, i)
        c["gates"] = sorted(((-b) & 1023, n) for b, n in c["gates"])
        return c
    G.node_context = mirrored
    try:
        why = G.check_placement(g)
    finally:
        G.node_context = real
    check(why, "RED ARM: gates placed at MIRRORED bearings fail check_placement (%s)" % why,
          "a placement check that passes everything proves nothing about G-S7")
    # 18.25: A GATE LEADS TO ITS OWN SYSTEM - over 64 galaxies every gate of
    # every node leads to a distinct neighbour, all of them, and the far
    # system has the gate a lane arrives at, leading back
    bad, nodes = [], 0
    for gs in range(64):
        gx = G.galaxy((gs * 7919 + 3) & 0xFFFF)
        nodes += len(gx["nodes"])
        w = G.check_gate_lanes(gx)
        if w:
            bad.append("%04X: %s" % (gs * 7919 + 3, w))
    check(not bad, "18.25: 64 galaxies, %d nodes: each gate leads to its own neighbour, every "
          "lane has its gate, and the far system the gate back" % nodes, "; ".join(bad[:3]))

    def short(gg, i):           # the home's last lane with no gate
        c = real(gg, i)
        if i == gg["home"] and len(c["gates"]) > 1:
            c["gates"] = c["gates"][:-1]
        return c
    G.node_context = short
    try:
        why = G.check_gate_lanes(g)
    finally:
        G.node_context = real
    check(why, "RED ARM: a home with a lane and no gate for it fails check_gate_lanes (%s)"
          % why, "a gate check that passes everything proves nothing about 18.25")


def regulus():
    """THE REGULUS SYSTEM (REGULUS-SPEC 18.26): over 256 galaxies every
    Regulus node's record is the AUTHORED BODY round its lanes' gates, first
    attempt, inside the record; no other node and no standalone system has
    the DYSON; SETUP's REGULUS is the body with LANEGATE; and SETUP's name
    for a seed is the record's star name, for every seed tried."""
    import rrnav as N
    body = [(p["name"], p["kind"], p["x"], p["y"], p["z"], p.get("form", 0))
            for p in N.REGULUS_BODY["pois"]]
    bad, size, dys = [], 0, 0
    for gs in range(256):
        sd = (gs * 2654435761 >> 9) & 0xFFFF
        g = G.galaxy(sd)
        for i in range(len(g["nodes"])):
            sy = G.generate(G.node_context(g, i))
            isdy = sy["pois"][0].get("form", 0) == N.FORM_DYSON
            if i != g["regulus"]:
                dys += isdy
                continue
            got = [(p["name"], p["kind"], p["x"], p["y"], p["z"], p.get("form", 0))
                   for p in sy["pois"][:N.REG_N]]
            gates = sy["pois"][N.REG_N:]
            deg = sum(1 for e in g["lanes"] if i in e[:2]) if "lanes" in g else len(gates)
            size = max(size, len(G.system_bytes(sy)))
            if (got != body or sy["tries"] != 1 or len(gates) != deg or not gates
                    or any(p["kind"] != N.K_GATE or not p["name"].startswith(">") for p in gates)
                    or sy["pois"][N.REG_KEYSTONE]["name"] != "KEYSTONE"
                    or sy["pois"][N.REG_FINAL]["name"] != "REGULUS" or G.check(sy)):
                bad.append("%04X" % sd)
    check(not bad and dys == 0 and size <= 512, "18.26.1: 256 galaxies' Regulus nodes are the "
          "body round their lanes' gates (one a lane, '>' and the far node), first attempt, "
          "%d bytes at most; no other node has the DYSON" % size,
          "bad %s, other DYSONs %d" % (bad[:4], dys))
    r = N.REGULUS
    check([p["name"] for p in r["pois"][:N.REG_N]] == [b[0] for b in body]
          and r["pois"][N.REG_N]["name"] == "LANEGATE" and r["tier"] == 7 and r["faction"] == 5
          and r["seed"] == N.REG_SEED, "18.26.5: SETUP's REGULUS is the body, LANEGATE, tier 7, "
          "THE ORG, seed %04X" % N.REG_SEED, "rrgal.regulus_context")
    sdys = sum(1 for sd in range(0, 65536, 97)
               if G.generate(G.context(sd))["pois"][0].get("form", 0) == N.FORM_DYSON)
    miss = [sd for sd in range(0, 65536, 61) if G.setup_name(sd) != G.generate(G.context(sd))["name"]]
    check(not sdys and not miss and G.setup_name(0x1234) == "KATAKOS",
          "18.26.5: no standalone system has the DYSON, and SETUP's name is the record's star "
          "name for %d seeds (1234h KATAKOS)" % len(range(0, 65536, 61)),
          "DYSON %d, names differ at %s" % (sdys, miss[:4]))
    # RED ARM: KEYSTONE moved onto the star's stand is refused by check
    keep = N.REGULUS_BODY["pois"][N.REG_KEYSTONE]
    moved = dict(keep, parent=None, x=200, y=0)
    N.REGULUS_BODY["pois"][N.REG_KEYSTONE] = moved
    try:
        why = G.check(G.attempt(G.Stream(N.REG_SEED), G.regulus_context()))
    except Exception as e:      # (an attempt's own signature may differ)
        why = "raised %s" % e
    finally:
        N.REGULUS_BODY["pois"][N.REG_KEYSTONE] = keep
    check(why, "RED ARM: a body station inside the sphere's stand fails check (%s)" % why,
          "the body's layout is not proved by check, only assumed")

    # SHL assembles rrname.inc with RG_SETUP - no 'X' fallback - because
    # no SETUP seed needs one: every one of the 65,536 is named within
    # NAME_TRIES (red: one try a name, and seeds fall back)
    def fallbacks():
        hexd = set("0123456789ABCDEF")
        return [s for s in range(0x10000) for nm in [G.setup_name(s)]
                if len(nm) == 5 and nm[0] == "X" and set(nm[1:]) <= hexd]
    eq(fallbacks(), [], "every SETUP seed's name is made within NAME_TRIES "
       "(SHL's RG_SETUP)")
    keep_t = G.NAME_TRIES
    G.NAME_TRIES = 1
    try:
        n1 = len(fallbacks())
    finally:
        G.NAME_TRIES = keep_t
    check(n1 > 0, "RED ARM: one try a name, %d SETUP seeds fall back" % n1,
          "the fallback check cannot fail")

    # A recording flown at SETUP's REGULUS replays and its record is
    # REGENERATED by the Regulus context (play_generated), and a doctored
    # record in that file is refused.
    data, _ = G.record_session(N.REG_SEED, ticks=600, ctx=G.regulus_context())
    ok, msg, _ = G.play_generated(data)
    check(ok, "a REGULUS recording replays and its record regenerates",
          "a REGULUS recording: %s" % msg)
    h = G.S.parse_rrc(data)
    rec = bytes(h['sysrec'])
    at = bytes(data).find(rec)
    bad = bytearray(data)
    bad[at + 6] ^= 1                    # the record's danger byte
    try:
        ok2, msg2, _ = G.play_generated(bytes(bad))
    except Exception as e:              # (a checksummed file may refuse first)
        ok2, msg2 = False, "raised %s" % e
    check(not ok2, "RED ARM: a doctored REGULUS record is refused (%s)" % msg2,
          "a doctored REGULUS record replayed")


if __name__ == "__main__":
    selfcheck()
    emit()
    determinism()
    red_arms()
    regulus()
    done("t_regulus_gal")
