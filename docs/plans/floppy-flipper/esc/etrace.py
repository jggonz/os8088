#!/usr/bin/env python3
"""Record traces of esim.py for esim.js to reproduce (../k640/ktrace.py is the pattern).

    python3 docs/plans/floppy-flipper/esc/etrace.py            # writes escapement-etrace.json in the machine's temporary
                                                               # directory (it is 25MB and nobody's to keep)
    node docs/plans/floppy-flipper/esc/etrace.js               # replays it in esim.js; exit 1 at the first difference
    python3 docs/plans/floppy-flipper/esc/etrace.py --find     # after a wall has moved: seeds that cross every event

60,000 steps at 140 a second and 20,000 each at 120 and at 100: scripted games one after another, shaken and tilted
now and then, a new game begun once one is over. The second and third begin every game on a LATER NIGHT , where
the signals slip and the swing is short: a script seldom comes there by itself. Every step's whole snapshot and its events
are compared. A fourth, of 1,000 steps, begins with a ball lodged between a cup and the board, for the push that frees it
(LODGED). The recorder REFUSES traces that do not between them cross every event there is, and both ways the owl passes over a job that cannot be gone on with.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import echecks  # noqa: E402  (it puts ../sim on the path)
import esim  # noqa: E402
import ffsim  # noqa: E402

PATH = os.path.join(tempfile.gettempdir(), "escapement-etrace.json")
RUNS = ((60000, 140, 1, 68), (20000, 120, 3, 10), (20000, 100, 5, 61))      # steps, rate, the night a game begins on, seed
LODGED = (141, 171)
PASSED = ("(she asks past the music)", "(she asks past the mice)")


def begin(S, night, put=None):
    S.reset()
    S.night = night
    esim.nightfall(S)
    if put:
        S.loose(put[0] * 256 + 128, put[1] * 307, 0, 0)


def record(steps, rate, night, seed, keep=True, put=None):
    S = echecks.new_sim(rate)
    begin(S, night, put)
    A = echecks.Clumsy(S, seed, .1)
    keys, snaps, events, kinds = [], [], [], set()
    r = seed * 7919 + 12345
    for n in range(steps):
        if S.state == esim.ST_OVER and S.fp == [0, 0, 0, 0]:
            begin(S, night)                               # (both sides do this by the same test)
        k = A.keys()
        r = (r * 1103515245 + 12345) & 0x7FFFFFFF
        if (r >> 8) % 2600 == 0:
            k |= (esim.K_NL, esim.K_NR, esim.K_NU)[(r >> 20) % 3]
        elif (n // 60) % 300 == 299 and n % 10 < 5:       # and once in a while somebody loses their temper
            k |= esim.K_NL if n % 20 < 10 else esim.K_NR
        ask, night_ = S.ask, S.night
        S.step(k)
        ev = {e >> 8 for e in S.ev}
        kinds |= ev
        if S.ask != ask and S.night == night_ and not ev & {esim.EV_JOB, esim.EV_HEAD, esim.EV_MISSED}:
            kinds.add(PASSED[0] if esim.EV_GRAB in ev else PASSED[1])     # she asks past the music, or the mice (ROUND7.md, 6.1)
        if S.still == S.K["STILL_T"] - 1:
            kinds.add(0)                                  # (0: the push)
        if keep:
            keys.append(k)
            snaps.extend(S.snapshot())
            events.append(list(S.ev))
    return S, keys, snaps, events, kinds


def missing(kinds):
    return [n for c, n in esim.EV_NAMES.items() if c not in kinds] + [k for k in PASSED if k not in kinds]


def find(job):
    return job, missing(record(*job, keep=False)[4])


def main():
    if "--find" in sys.argv:
        jobs = [(st, ra, ni, s) for st, ra, ni, _ in RUNS for s in range(1, 121 if st == 60000 else 201)]
        got = echecks.spread(find, jobs)
        by = [sorted(((set(m), j[3]) for j, m in got if j[1] == ra), key=lambda v: len(v[0]))[:40] for _, ra, _, _ in RUNS]
        best = sorted((len(a & b & c), i, j, k, sorted(a & b & c)) for a, i in by[0] for b, j in by[1] for c, k in by[2])[:5]
        for n, i, j, k, m in best:
            print("seeds %d, %d, %d: not crossed: %s" % (i, j, k, " ".join(m) or "none"))
        return 0
    out = dict(TAB=ffsim.tables(), fields=esim.FIELDS, traces=[])
    seen = set()
    for steps, rate, night, seed, put in [r + (None,) for r in RUNS] + [(1000, 140, 1, 1, LODGED)]:
        S, keys, snaps, events, kinds = record(steps, rate, night, seed, put=put)
        seen |= kinds
        assert len(S.snapshot()) == len(esim.FIELDS)
        out["traces"].append(dict(rate=rate, night=night, put=put, K=S.K, keys=keys, snaps=snaps, events=events))
        print("%d steps at %d a second, games from night %d: %d events of %d kinds" % (steps, rate, night, sum(map(len, events)), sum(k in esim.EV_NAMES for k in kinds)))
    if 0 not in seen:
        print("FAILED: the lodged ball was not lodged")
        return 1
    if missing(seen):
        print("FAILED: the traces must cross every event: not %s; look for seeds with --find" % " ".join(missing(seen)))
        return 1
    print("between them every one of the %d kinds of event" % len(esim.EV))
    with open(PATH, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
