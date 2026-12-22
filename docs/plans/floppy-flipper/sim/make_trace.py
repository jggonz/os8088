#!/usr/bin/env python3
"""Record a trace for the JavaScript port to reproduce.

    python3 docs/plans/floppy-flipper/sim/make_trace.py [steps]   # writes sim/trace.json
    node docs/plans/floppy-flipper/sim/trace_check.js              # replays it in ffsim.js

The input script is a whole game played by checks.py's autoplayer, with
nudges thrown in, so the trace crosses every part of the model: plunges,
flips, the ramp level, the hole, wormholes, drop targets, drains, game over.
trace.json holds the constants, the engine's tables, one input byte a step,
ffsim.py's snapshot after every step (16 integers) and its events. It is a
scratch file (about 2MB): sim/.gitignore leaves it out.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import checks  # noqa: E402
import ffsim  # noqa: E402


def record(steps=40000, seed=15):
    # (seed 15: it plays through 60,000 steps with 33 kinds of event - a ball SAVED and the ball it
    # serves lost, a lock, the kickback, modes begun and ended - and at step 9,522 a step that finds
    # no way out and is thrown back, the head-on hit of move(). Seed 11's game had no save in it;
    # seed 7's, the first, is over at step 10,688 now)
    S = checks.new_sim()
    A = checks.Auto(S, seed=seed)
    inputs, snaps, events = [], [], []
    r = 12345
    for t in range(steps):
        k = A.keys()
        r = (r * 1103515245 + 12345) & 0x7FFFFFFF
        if (r >> 8) % 5000 == 0:                          # a nudge now and then
            k |= (ffsim.K_NL, ffsim.K_NR, ffsim.K_NU)[(r >> 20) % 3]
        S.step(k)
        inputs.append(k)
        snaps.extend(S.snapshot())
        events.append(list(S.ev))
    return S, inputs, snaps, events


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
    S, inputs, snaps, events = record(steps)
    out = dict(K=S.K, TAB=ffsim.tables(), inputs=inputs, snapshots=snaps, events=events, fields=len(S.snapshot()))
    path = os.path.join(HERE, "trace.json")
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    kinds = sorted({ffsim.EV_NAMES[e >> 8][3:] for ev in events for e in ev})
    print("trace.json: %d steps, %d events of %d kinds (%s), final score %d, state %d" % (
        len(inputs), sum(len(e) for e in events), len(kinds), " ".join(kinds), S.score, S.state))


if __name__ == "__main__":
    main()
