#!/usr/bin/env python3
"""The same table at another step rate, measured against the 140 Hz model.

    python3 rate_study.py 140 105 70        (writes nothing; prints)

Every time is in seconds or milliseconds and every speed in units a SECOND,
so the columns compare. ffsim.build_constants(rate) does the scaling; this
file only measures."""
import copy
import math
import sys

import checks
import ffsim
from ffsim import ST_PLAY


def shoot(S0, key, D, hold, secs, rate):
    S = copy.deepcopy(S0)
    evs = []
    first = None
    v0 = 0.0
    climb = None
    for t in range(D + int(secs * rate)):
        S.step(key if D <= t < D + hold else 0)
        if t == D + int(round(0.086 * rate)):
            v0 = math.hypot(S.vx, S.vy) / 256.0 * rate
        if climb is None and t > D and S.line(S.y) < 100:
            climb = (t - D) / float(rate)
        for e in S.ev:
            evs.append(e >> 8)
            if first is None and t >= D and (e >> 8) in checks.FIRST and (e >> 8) != ffsim.EV_SLING:
                first = checks.first_name(e)
        if S.state != ST_PLAY:
            break
    return first, evs, v0, climb


def windows(rate, K):
    out = {}
    best = (0.0, None)
    for i, shots in ((0, ("ramp", "right orbit", "hole")), (1, ("left orbit", "hole")), (2, ("HORIZON",))):
        ok, S0, _ = checks.cradle(i, int(4 * rate), K)
        key = S0.FL[i]["key"]
        rows = {s: "" for s in shots}
        for D in range(int(0.25 * rate), int(1.15 * rate)):
            first, evs, v0, climb = shoot(S0, key, D, int(0.29 * rate), 5, rate)
            if i == 0 and v0 > best[0] and climb:
                best = (v0, climb)
            f = first or ""
            made = dict(ramp=f == "ramp" and ffsim.EV_RAMP_DONE in evs,
                        hole=f == "hole",
                        HORIZON=f.startswith("HORIZON"))
            made["right orbit"] = made["left orbit"] = f.endswith("orbit lane") and ffsim.EV_ORBIT_DONE in evs
            for s in shots:
                rows[s] += "#" if made[s] else "."
        for s in shots:
            run = max(len(r) for r in rows[s].split(".")) if "#" in rows[s] else 0
            out[("left", "right", "upper")[i] + " " + s] = (run * 1000.0 / rate, rows[s].count("#") * 1000.0 / rate)
    return out, best


def roll(rate, K):
    return [t * 140.0 / rate for t in checks.roll_times(K)]


def taps(rate, K):
    """Lines risen on the first flight, by tap length and where the ball is (the (l) grid, in time)."""
    ok, S0, _ = checks.cradle(0, int(4 * rate), K)
    out = {}
    for u_want in (4, 8, 12, 24):
        S1 = copy.deepcopy(S0)
        for t in range(3 * rate):
            S1.step(0)
            if checks.flipper_uv(S1, 0, False)[0] >= u_want:
                break
        for ms in (60, 100, 150):
            S = copy.deepcopy(S1)
            T = int(round(ms * rate / 1000.0))
            y0 = top = S.line(S.y)
            for t in range(3 * rate):
                S.step(1 if t < T else 0)
                top = min(top, S.line(S.y))
                if S.state != ST_PLAY or (t > rate // 12 and S.vy > 0 and S.line(S.y) >= y0 - 4):
                    break
                if any((e >> 8) in checks.FIRST and (e >> 8) != ffsim.EV_SLING for e in S.ev):
                    break
            out[(ms, u_want)] = y0 - top
    return out


def main():
    rates = [int(a) for a in sys.argv[1:] if a.isdigit()] or [140, 105, 70]
    games = 12
    for rate in rates:
        K = ffsim.build_constants(rate)
        for a in sys.argv[1:]:
            if "=" in a:
                k, v = a.split("=")
                K[k] = int(v)
        print("== %d steps a second (%d a 35 fps frame); top speed %.1f units a step" % (rate, rate // 35, K["VMAX"] / 256.0))
        R = checks.autoplay(games, K=K, max_steps=rate * 600)
        h = R["hard"]
        print("   autoplay %d games, %.0f minutes: STUCK %d TUNNEL %d ESCAPE %d; pinched-and-put-back steps %d" % (
            games, h["steps"] / rate / 60.0, h["stuck"], h["tunnel"], h["escape"], h["reverts"]))
        w, best = windows(rate, K)
        print("   hardest flip from a cradle: %.0f units a second, 450 lines up in %.2f s" % best)
        print("   roll down a resting / held flipper: %.2f / %.2f s" % tuple(roll(rate, K)))
        print("   catch and hold: %d of %d" % checks.catch_basics(K))
        print("   windows, ms (longest run; all flips that make it): " +
              "; ".join("%s %.0f (%.0f)" % (k, a, b) for k, (a, b) in w.items()))
        g = taps(rate, K)
        print("   taps, lines risen:  " + "  ".join("%d ms@u%d: %d" % (ms, u, g[(ms, u)]) for (ms, u) in sorted(g)))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
