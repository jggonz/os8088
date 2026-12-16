#!/usr/bin/env python3
"""t_regulus_jbox - Regulus Run's JUMP TARGET holds still (docs/REGULUS-SPEC.md
17.8.6; the owner, 2026-12-16: "When jumping, the square jump target is
jittering all around the screen again").

Host only, off tools/rrnav.py (NAV's nv_jmdir is held equal to
rrnav.jump_mark_dir frame by frame by t_regulus_navmod, which compares every
frame's marker list with rrnav.nav_packet, and on the guest by regulusnav's
jump packets): every JUMP TICK of

  * a jump from REGULUS' start (LASTPORT) to each of its other POIs,
    under a generator seed the reference says ARRIVES (every jump in REGULUS
    crosses a zone, 18.26.1) - the stations, the beacon, the wreck and the
    gate among them, whose jumps end ON them;
  * the jumps of the shipped generated-system recordings (gen-*.rrc,
    pjump-*.rrc, played by rrnav.play_system),

on each adapter's view (Hercules, CGA, the planar card), puts the
destination's mark where rrnav.nav_packet's jump row puts it (the frame's
direction table the TRUE skies from P, as the guest's round robin keeps
them). THE JITTER is the largest move of that mark between two consecutive
ticks with the player's attitude unchanged (pixels, the larger of x and y),
and the DRIFT the farthest it gets from where the jump showed it when the
nose last moved:

  * the jitter is at most JIT_MAX (1) and the drift DRIFT_MAX (1) pixel, on
    every jump - the mark holds still while the nose does;
  * RED ARM (rrnav.MARK_LINE off: the mark at the true direction from P,
    the rule before 17.8.6): the same jumps show a jitter of at least
    RED_JIT pixels - the metric sees what the owner saw (the true direction
    off a P rounded to the su, against a range falling to nothing at a
    station, dances over the jump's last ticks).
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rrnav as N                                           # noqa: E402
import rrsim as S                                           # noqa: E402

SY = N.REGULUS
IN_TAB, IN_NAV, IN_JUMP = 0x0400, 0x1000, 0x2000
FMTS = (1, 2, 4)                # Hercules, CGA, the planar card (RRG_FMT)
JIT_MAX, DRIFT_MAX = 1, 1
RED_JIT = 8
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("t_regulus_jbox: FAIL %s" % msg)
    return cond


def tables(sy, P):
    """The frame's direction table as the guest keeps it: (d, t) a POI from
    P, None for one that is HERE."""
    out = []
    for p in sy["pois"]:
        s = N.body_sky(p, P)
        out.append(None if s is None else (s[0], s[2]))
    return out


class Track(object):
    """One jump's destination mark, a tick at a time, on every adapter."""

    def __init__(self, what):
        self.what = what
        self.last = {}          # fmt -> (W, (x, y))
        self.first = {}
        self.jit = {f: 0 for f in FMTS}
        self.drift = {f: 0 for f in FMTS}
        self.n = 0

    def see(self, st, sy):
        nv = N.NavView(st.nav)
        W = [list(st.WX), list(st.WY), list(st.WZ)]
        tabs = tables(sy, nv.P)
        self.n += 1
        for f in FMTS:
            out = N.nav_packet(st, sy, N.guest_geom(f), "jump", tabs)
            mk = [m for m in out["marks"] if m[5] == nv.dest + 1]
            if not mk:
                self.last.pop(f, None)
                continue
            xy = (mk[0][0], mk[0][1])
            prev = self.last.get(f)
            if prev is not None and prev[0] == W:
                d = max(abs(xy[0] - prev[1][0]), abs(xy[1] - prev[1][1]))
                self.jit[f] = max(self.jit[f], d)
            if f not in self.first or self.first[f][0] != W:
                self.first[f] = (W, xy)     # (the nose moved: from here)
            else:
                x0, y0 = self.first[f][1]
                self.drift[f] = max(self.drift[f], max(abs(xy[0] - x0), abs(xy[1] - y0)))
            self.last[f] = (W, xy)

    def worst(self):
        return max(self.jit.values()), max(self.drift.values())


def find_seed(st0):
    """A generator seed under which the jump to the selection ARRIVES."""
    for sd in range(1, 4000):
        st = S.unpack_start(S.pack_start(st0))
        st.seed = sd
        N.spine_step(st, SY, IN_JUMP, 1)
        for _ in range(800):
            N.spine_step(st, SY, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_DROP:
                if nv.here != 0xFF:
                    return sd
                break
    return None


def regulus_jumps():
    out = []
    for target in range(len(SY["pois"])):
        st = N.new_flight(SY, seed=5)
        if N.NavView(st.nav).here == target:
            continue
        N.spine_step(st, SY, 0, 2)
        N.spine_step(st, SY, IN_NAV, 1)
        N.spine_step(st, SY, 0, 2)
        for _ in range(2 * len(SY["pois"])):
            if N.NavView(st.nav).sel == target:
                break
            N.spine_step(st, SY, IN_TAB, 1)
            N.spine_step(st, SY, 0, 1)
        if not check(N.NavView(st.nav).sel == target, "Tab never reached %s" % SY["pois"][target]["name"]):
            continue
        sd = find_seed(st)
        if not check(sd is not None, "no seed arrives at %s" % SY["pois"][target]["name"]):
            continue
        st.seed = sd
        tr = Track("REGULUS: LASTPORT to %s" % SY["pois"][target]["name"])
        N.spine_step(st, SY, IN_JUMP, 1)
        for _ in range(900):
            N.spine_step(st, SY, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_SPOOL:
                continue
            if nv.mode != N.NM_JUMP:
                break
            tr.see(st, SY)
        out.append(tr)
    return out


def recorded_jumps():
    out = []
    orig = N.nav_tick
    box = {}

    def nt(st, sy, inp):
        r = orig(st, sy, inp)
        nv = N.NavView(st.nav)
        if nv.mode == N.NM_JUMP:
            if box.get("tr") is None:
                box["tr"] = Track("%s: the jump at tick %d to POI %d" % (box["name"], st.tick, nv.dest))
                out.append(box["tr"])
            box["tr"].see(st, sy)
        else:
            box["tr"] = None
        return r
    N.nav_tick = nt
    try:
        files = sorted(glob.glob(os.path.join(ROOT, "tests", "regulus", "gen-*.rrc"))
                       + glob.glob(os.path.join(ROOT, "tests", "regulus", "pjump-*.rrc")))
        for fn in files:
            box["name"], box["tr"] = os.path.basename(fn), None
            ok, msg, _ = N.play_system(open(fn, "rb").read())
            check(ok, "%s does not replay: %s" % (box["name"], msg))
    finally:
        N.nav_tick = orig
    return out


def measure():
    js = regulus_jumps() + recorded_jumps()
    return js, max(j.worst()[0] for j in js), max(j.worst()[1] for j in js)


def main():
    js, jit, drift = measure()
    check(len(js) >= 9 and sum(j.n for j in js) > 1500,
          "too few jumps measured (%d, %d ticks)" % (len(js), sum(j.n for j in js)))
    for j in js:
        a, b = j.worst()
        if a > JIT_MAX or b > DRIFT_MAX:
            check(False, "%s: the mark jitters %d px, drifts %d px (at most %d, %d)"
                  % (j.what, a, b, JIT_MAX, DRIFT_MAX))
    print("t_regulus_jbox: %d jumps, %d ticks on 3 adapters: jitter %d px, drift %d px"
          % (len(js), sum(j.n for j in js), jit, drift))
    # RED ARM: the rule before 17.8.6
    N.MARK_LINE = False
    try:
        rjs, rjit, rdrift = measure()
    finally:
        N.MARK_LINE = True
    worst = max(rjs, key=lambda j: j.worst()[0])
    print("t_regulus_jbox: RED ARM (MARK_LINE off): jitter %d px, drift %d px (worst: %s)"
          % (rjit, rdrift, worst.what))
    check(rjit >= RED_JIT, "RED ARM: the true direction's mark jitters only %d px (want >= %d) - "
          "the metric no longer sees the fault" % (rjit, RED_JIT))
    if FAILS:
        print("t_regulus_jbox: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("t_regulus_jbox: ok")


if __name__ == "__main__":
    main()
