#!/usr/bin/env python3
"""t_regulus_gal - Regulus Run's SYSTEM GENERATOR reference, tools/rrgal.py,
is the specification NAV's `rrgen` is held to (docs/REGULUS-SPEC.md 18;
docs/plans/REGULUS-GALAXY-PLAN.md 11.1).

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


if __name__ == "__main__":
    selfcheck()
    emit()
    determinism()
    red_arms()
    done("t_regulus_gal")
