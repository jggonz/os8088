#!/usr/bin/env python3
"""Record a trace for the JavaScript port to reproduce.

    python3 docs/plans/floppy-flipper/sim/make_trace.py [steps]   # writes sim/trace.json
    node docs/plans/floppy-flipper/sim/trace_check.js              # replays it in ffsim.js

The input script is a whole game played by checks.py's autoplayer, with
nudges thrown in, so the trace crosses every part of the model: plunges,
flips, the ramp level, the hole, wormholes, drop targets, drains, game over.
trace.json holds the constants, the engine's tables, one input byte a step,
ffsim.py's snapshot after every step (18 integers) and its events - and, in
`also`, short traces with constants of their own for a branch the game does
not reach (record_rattle). It is a scratch file (about 2MB): sim/.gitignore
leaves it out.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import checks  # noqa: E402
import ffsim  # noqa: E402


def record(steps=40000, seed=98):
    # (seed 98: its game is over inside 60,000 steps with 35 kinds of event - a ball SAVED and the
    # ball it serves lost, a lock, the kickback, modes begun and ended, a skill shot, the three top
    # lanes completed - and at step 17,366 a step that finds no way out and is thrown back, the
    # head-on hit of move(). Of the first thousand seeds it is the only one with all of that; none
    # has more kinds. Seed 15, the last one, lost its save and its modes when the plunger's speeds
    # were found again on 2026-12-22: a trace's game is another game whenever PL_V moves)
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


def record_rattle(v=1188, steps=1300):
    """A second, short trace: A LAUNCH THAT RATTLES, at a speed the plunger had
    until 2026-12-22. The ball goes down the right top lane, back up it and on
    into the middle one - the lane the first serve's skill shot wants - inside
    the skill shot's five seconds. THE FIRST LANE SETTLES THE SKILL SHOT, so
    there is no EV_SKILL: a port that still pays a ball that rattles on into
    the wanted lane differs here. (The game above cannot show it: no launch of
    PL_V goes into a second lane first. If the walls move and this speed stops
    rattling, the assertion below says so: look for another in checks.py
    --plunger's candidates.)"""
    K = ffsim.build_constants(140)
    K["PL_V"] = [v] * 16
    S = checks.new_sim(K=K)
    inputs = [0] * 80 + [ffsim.K_PLUNGE] * 5 + [0] * (steps - 85)
    snaps, events, lanes, launch = [], [], [], None
    for t, k in enumerate(inputs):
        S.step(k)
        if t == 0:
            want = S.skill_lane
        snaps.extend(S.snapshot())
        events.append(list(S.ev))
        for e in S.ev:
            if e >> 8 == ffsim.EV_LAUNCH:
                launch = t
            elif e >> 8 == ffsim.EV_TOPLANE and launch is not None and t - launch < K["SKILL_T"]:
                lanes.append(e & 255)
            assert e >> 8 != ffsim.EV_SKILL, "a skill shot for a ball that went into another lane first"
    assert lanes and lanes[0] != want and want in lanes, ("this launch no longer rattles into the wanted lane", v, lanes, want)
    return dict(name="a launch at %d that goes into top lanes %s with lane %d wanted: no skill shot" % (
        v, " ".join(str(a + 1) for a in lanes), want + 1), K=K, inputs=inputs, snapshots=snaps, events=events)


# (rate, seed, what it must meet): between them every argument of EV_FINALE
FINALES = [(140, 6, (4, 6, 7, 8)), (140, 21, (4, 5, 8)), (120, 17, (4, 5, 7, 8)), (100, 10, (4, 5, 6, 7, 8))]


def record_finale(rate, seed, need):
    """THE SINGULARITY, staged and played to the serve: a game's first steps, then
    `put` - the third lock's step next, in the middle of a mode - and the
    autoplayer's keys. `need`: the EV_FINALE arguments this one must meet."""
    K = ffsim.build_constants(rate)
    S = checks.new_sim(K=K)
    A = checks.Auto(S, seed=seed)
    inputs, snaps, events, put, met = [], [], [], None, set()
    while put is None or S.fin or len(inputs) < put["at"] + 2:
        if len(inputs) == 5 * rate:
            was = dict(S.__dict__)
            checks.stage_finale(S, mode=2, mode_t=900, save_t=300, hole_lit=1, drops=0x41)
            put = dict(at=len(inputs), state={k: v for k, v in S.__dict__.items() if isinstance(v, (int, list)) and v != was[k]})
            put["state"].update(fside=[0, 0, 0])
        k = A.keys()
        S.step(k)
        inputs.append(k)
        snaps.extend(S.snapshot())
        events.append(list(S.ev))
        met |= {e & 255 for e in S.ev if e >> 8 == ffsim.EV_FINALE}
        assert len(inputs) < 300 * rate
    assert set(need) <= met, ("the finale of seed %d no longer meets" % seed, sorted(set(need) - met))
    return dict(name="the Singularity at %d steps a second, seed %d: EV_FINALE %s" % (
        rate, seed, " ".join(str(a) for a in sorted(met))), K=K, inputs=inputs, snapshots=snaps, events=events, put=put)


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
    S, inputs, snaps, events = record(steps)
    out = dict(K=S.K, TAB=ffsim.tables(), inputs=inputs, snapshots=snaps, events=events, fields=len(S.snapshot()),
               also=[record_rattle()] + [record_finale(*f) for f in FINALES])
    path = os.path.join(HERE, "trace.json")
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    kinds = sorted({ffsim.EV_NAMES[e >> 8][3:] for ev in events for e in ev})
    print("trace.json: %d steps, %d events of %d kinds (%s), final score %d, state %d" % (
        len(inputs), sum(len(e) for e in events), len(kinds), " ".join(kinds), S.score, S.state))
    for a in out["also"]:
        print("       and: %d steps, %s" % (len(a["inputs"]), a["name"]))


if __name__ == "__main__":
    main()
