#!/usr/bin/env python3
"""Record traces of ksim.py for ksim.js to reproduce (../sim/make_trace.py is the pattern).

    python3 docs/plans/floppy-flipper/k640/ktrace.py     # writes ktrace.json (a scratch file, not tracked)
    node docs/plans/floppy-flipper/k640/ktrace.js        # replays it in ksim.js; exit 1 at the first difference

Two of 60,000 steps at 140 a second - scripted games one after another, nudged and tilted now and then, a new
game begun once one is over - and 20,000 each at 120 and at 100. Every step's 28 snapshot integers and its
events are compared. The recorder REFUSES a trace that does not cross every event of DESIGN section 6.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kchecks  # noqa: E402  (it puts ../sim on the path)
import ksim  # noqa: E402
import ffsim  # noqa: E402

SEEDS = (49, 110)                 # `--find` names pairs that between them cross every event


def record(steps, seed, rate=140, keep=True):
    S = kchecks.new_sim(rate)
    A = kchecks.Auto(S, seed)
    keys, snaps, events, kinds = [], [], [], set()
    r = seed * 7919 + 12345
    n = 0
    while len(keys) < steps if keep else n < steps:
        if S.state == ksim.ST_OVER and S.fp == [0, 0, 0, 0]:
            S.reset()                                     # (both sides do this by the same test)
        k = A.keys()
        r = (r * 1103515245 + 12345) & 0x7FFFFFFF
        if (r >> 8) % 2600 == 0:
            k |= (ksim.K_NL, ksim.K_NR, ksim.K_NU)[(r >> 20) % 3]
        elif (n // 60) % 300 == 299 and n % 10 < 5:       # and once in a while somebody loses their temper
            k |= ksim.K_NL if n % 20 < 10 else ksim.K_NR
        S.step(k)
        n += 1
        kinds |= {e >> 8 for e in S.ev}
        if S.state == ksim.ST_FREEZE:
            kinds.add("clip %d" % S.clip)
        if keep:
            keys.append(k)
            snaps.extend(S.snapshot())
            events.append(list(S.ev))
    return S, keys, snaps, events, kinds


def missing(kinds):
    return [n for c, n in ksim.EV_NAMES.items() if c not in kinds]


def find(seed):
    return seed, missing(record(60000, seed, keep=False)[4])


def main():
    if "--find" in sys.argv:
        got = {seed: set(m) for seed, m in kchecks.spread(find, range(1, 801))}
        best = sorted(got, key=lambda k: len(got[k]))[:60]
        for n, a, b in sorted((len(got[a] & got[b]), a, b) for a in best for b in best if a < b)[:6]:
            print("seeds %d and %d: not crossed by either: %s" % (a, b, " ".join(got[a] & got[b]) or "none"))
        return 0
    out = dict(TAB=ffsim.tables(), traces=[])
    seen = set()
    for steps, seed, rate in ((60000, SEEDS[0], 140), (60000, SEEDS[1], 140), (20000, SEEDS[0], 120), (20000, SEEDS[1], 100)):
        S, keys, snaps, events, kinds = record(steps, seed, rate)
        seen |= kinds
        out["traces"].append(dict(rate=rate, K=S.K, keys=keys, snaps=snaps, events=events, fields=len(S.snapshot())))
        print("%d steps at %d a second: %d events of %d kinds" % (
            steps, rate, sum(map(len, events)), sum(1 for k in kinds if isinstance(k, int))))
    if missing(seen):
        print("FAILED: the traces must cross every event of DESIGN section 6: %s; look for seeds with --find" % missing(seen))
        return 1
    with open(os.path.join(HERE, "ktrace.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
