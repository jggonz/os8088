#!/usr/bin/env python3
"""t_regulus_jgrow - Regulus Run's jump destination GROWS, it does not pop
(docs/REGULUS-SPEC.md 17.8.7; the owner, 2026-12-20: "when I am in an 'area'
near a planet and jump to that planet it 'pops' bigger in the view").

An area draws a body that is not its pinned one under the AREA ceiling (a
planet 520, a sun 170) and a jump draws its destination under the NEAR one
(1,024, 300), so a large destination roughly doubled on the jump's first
frame. rrnav.jump_tan blends it over the jump's first JRAMP ticks.

Host only, off tools/rrnav.py (NAV's nv_jramp is held equal to
rrnav.nav_packet's jump row frame by frame by t_regulus_navmod). Every jump
from REGULUS' start (LASTPORT) to each of its other POIs, and from the
first station of six generated systems (SSEEDS: each orbits a planet, the
owner's case) to each of theirs - on each adapter's view:
the destination's DRAWN TANGENT, read out of the backdrop the packet carries,
on the spool's last frame (the area's, rrnav.nav_packet's system row, when
its pick is the destination) and on every jump tick. THE STEP is the largest
growth from one frame to the next, in 1/256 of the smaller:

  * the step is at most STEP_MAX on every jump, and the drawn tangent never
    falls;
  * RED ARM (rrnav.jump_tan the identity: the rule before 17.8.7): some jump
    from a generated system's station shows a step of at least RED_STEP - the pop the owner saw.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import rrnav as N                                           # noqa: E402
import t_regulus_jbox as J                                  # noqa: E402

SY = N.REGULUS
FMTS = J.FMTS
STEP_MAX = 48           # 1/256: a planet approached late in a long jump grows 37 a tick by
#   itself (GEN 9, COURT to CYMAZEN, blended or not), the blend at most a few
SSEEDS = (2, 3, 5, 8, 9, 11)   # (gen_systems: each starts at a station by a planet)
RED_STEP = 128          # half as large again in one frame
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("t_regulus_jgrow: FAIL %s" % msg)
    return cond


def drawn_t(out):
    """The backdrop's drawn tangent (bd_fields' blob 0), or None."""
    bd = out.get("bd")
    if not bd or bd[0][0] == 3 or 8 not in bd:   # none, or a nebula (one size)
        return None
    return struct.unpack_from("<H", bd[8], 6)[0]


class Grow(object):
    def __init__(self, what):
        self.what = what
        self.last = {}
        self.step = 0
        self.fell = 0
        self.n = 0

    def area(self, st, sy):
        """A spool frame: the area's drawing of the destination, when it is
        the area's pick (the nose is on it at the spool's end)."""
        nv = N.NavView(st.nav)
        it = N.nav_pick(st, sy)
        tabs = J.tables(sy, nv.P)
        for f in FMTS:
            self.last.pop(f, None)
            if it is None or it["i"] != nv.dest:
                continue
            t = drawn_t(N.nav_packet(st, sy, N.guest_geom(f), "system", tabs))
            if t is not None:
                self.last[f] = t

    def jump(self, st, sy):
        nv = N.NavView(st.nav)
        tabs = J.tables(sy, nv.P)
        self.n += 1
        for f in FMTS:
            t = drawn_t(N.nav_packet(st, sy, N.guest_geom(f), "jump", tabs))
            prev = self.last.get(f)
            if t is None:
                self.last.pop(f, None)
                continue
            if prev is not None:
                if t < prev:
                    self.fell = max(self.fell, prev - t)
                else:
                    self.step = max(self.step, ((t - prev) << 8) // max(prev, 1))
            self.last[f] = t


def find_seed(st0, sy):
    """t_regulus_jbox.find_seed for any system: a generator seed under which
    the jump to the selection ARRIVES."""
    for sd in range(1, 4000):
        st = N.S.unpack_start(N.S.pack_start(st0))
        st.seed = sd
        N.spine_step(st, sy, J.IN_JUMP, 1)
        for _ in range(800):
            N.spine_step(st, sy, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_DROP:
                if nv.here != 0xFF:
                    return sd
                break
    return None


def gen_systems():
    """Generated systems (rrgal.generate, SSEEDS) whose first station
    orbits a planet: the owner's case, a planet at the area's 520 from
    there and the near 1,024 from the jump."""
    import rrgal as G
    return [("GEN %d" % ss, G.generate(G.context(ss))) for ss in SSEEDS]


def jumps(sy=SY, label="REGULUS"):
    out = []
    for target in range(len(sy["pois"])):
        st = N.new_flight(sy, seed=5)
        if N.NavView(st.nav).here == target:
            continue
        N.spine_step(st, sy, 0, 2)
        N.spine_step(st, sy, J.IN_NAV, 1)
        N.spine_step(st, sy, 0, 2)
        for _ in range(2 * len(sy["pois"])):
            if N.NavView(st.nav).sel == target:
                break
            N.spine_step(st, sy, J.IN_TAB, 1)
            N.spine_step(st, sy, 0, 1)
        if not check(N.NavView(st.nav).sel == target, "Tab never reached %s" % sy["pois"][target]["name"]):
            continue
        sd = find_seed(st, sy)
        if not check(sd is not None, "no seed arrives at %s" % sy["pois"][target]["name"]):
            continue
        st.seed = sd
        g = Grow("%s: %s to %s" % (label, sy["pois"][N.NavView(st.nav).here]["name"], sy["pois"][target]["name"]))
        N.spine_step(st, sy, J.IN_JUMP, 1)
        for _ in range(900):
            N.spine_step(st, sy, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_SPOOL:
                g.area(st, sy)
                continue
            if nv.mode != N.NM_JUMP:
                break
            g.jump(st, sy)
        out.append(g)
    return out


def main():
    js = jumps()
    for lab, sy in gen_systems():
        js += jumps(sy, lab)
    check(len(js) >= 40 and sum(j.n for j in js) > 8000,
          "too few jumps measured (%d, %d ticks)" % (len(js), sum(j.n for j in js)))
    for j in js:
        if j.step > STEP_MAX or j.fell:
            check(False, "%s: the destination grows %d/256 in a frame (at most %d), falls %d"
                  % (j.what, j.step, STEP_MAX, j.fell))
    worst = max(js, key=lambda j: j.step)
    print("t_regulus_jgrow: %d jumps, %d ticks on 3 adapters: worst step %d/256 (%s)"
          % (len(js), sum(j.n for j in js), worst.step, worst.what))
    # RED ARM: the rule before 17.8.7
    orig = N.jump_tan
    N.jump_tan = lambda nv, i, t: t
    try:
        rjs = jumps()
        for lab, sy in gen_systems():
            rjs += jumps(sy, lab)
    finally:
        N.jump_tan = orig
    rw = max(rjs, key=lambda j: j.step)
    print("t_regulus_jgrow: RED ARM (no blend): worst step %d/256 (%s)" % (rw.step, rw.what))
    check(rw.step >= RED_STEP, "RED ARM: the unblended jump grows only %d/256 in a frame (want >= %d)"
          " - the metric no longer sees the pop" % (rw.step, RED_STEP))
    if FAILS:
        print("t_regulus_jgrow: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("t_regulus_jgrow: ok")


if __name__ == "__main__":
    main()
