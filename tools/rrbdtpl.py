#!/usr/bin/env python3
"""rrbdtpl.py - Regulus Run: the TEMPLATE BACKDROP kinds (REGULUS-SPEC 11.7).

    python3 tools/rrbdtpl.py --selfcheck
    python3 tools/rrbdtpl.py --list            every kind: ops, bytes, extent

THE ONE SOURCE OF TRUTH for the template kinds - the eleven the owner picked
from docs/plans/completed/REGULUS-BACKDROPS.md (2026-12-08) and the dark JUMP GATE behind
the STRANDED ending (2026-12-09, REGULUS-SPEC 18.22.2): their OP LISTS are authored
here, compiled here to bytes, and BOTH readers take those bytes -
tools/rrrender.py's interpreter (draw_template, normative for the pixels)
and R3D's (rr3d.asm r3_tpl, through rrtables.py --emit's rr_bdt* tables).
Nothing else holds a copy, so the guest and the host cannot drift.

An op list is drawn in the TEMPLATE FRAME: a point (a, b) is a signed byte
in 1/64 of the backdrop's radius R (blob 0's tangent, rx / ry its pixels),
`a` across and `b` ALONG the record's orientation RRSB_NIGHTX/Y - for a
planet-like kind the night side, away from the light (so a PLAN op's lit
half faces -b); for every kind the axis the producer turns with the view.
Every point, and every disc's centre plus its radius, lies inside the unit
circle (|(a, b)| <= 64): every edge is then under 2R <= 254 pixels, inside
rrtables' DX16_MAX and RECIP_MAX, and the whole template inside the disc's
box (rrrender.backdrop_box).

The bytes (TPL_*): an op byte - its kind in bits 0-3, TPL_FULL (10h) and/or
TPL_FAST (20h): drawn when the packet's RRSF_FACET picks that variant -
then its operands; 0 ends the list:
    POLY  ink, n, n x (a, b)      a convex polygon, counter-clockwise on the
                                  glass (rrrender.polygon), n <= TPL_MAXV
    DISC  ink, a, b, r            a disc at (a, b), radius r/64 R: its N-gon
                                  (disc_verts; FAST: the facet limits)
    PLAN  lit, night, a, b, r     a planet's two halves there, turned to the
                                  record's night (draw_planet, no phase)
    LINE  ink, a0, b0, a1, b1     a line in the ink's DOT colour (a DOT is a
                                  line of one point), never interlaced
The kinds are RRBD_* 4..15 (rrabi.inc; 15 the JUMP GATE, RR_ABI 133); a kind may have VARIANTS (the
derelict's three hulks), picked by RRSB_VARIANT.

AUTHORING. The kinds below are written as the prototype drew them
(tools/rrbackdrops.py), in its SCREEN frame at its reference night (57, 95)
- x right, y down, units of R - and compiled: turned into the template
frame by that night's angle (so at night (57, 95) a kind looks exactly as
its prototype did), scaled into the unit circle (the kind's `ext`: its
drawn tangent is the prototype's times ext, so it keeps its size on the
glass), quantised to 1/64 and wound counter-clockwise.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T   # noqa: E402

TPL_POLY, TPL_DISC, TPL_PLAN, TPL_LINE = 1, 2, 3, 4
TPL_FULL, TPL_FAST = 0x10, 0x20
TPL_MAXV = 16          # a POLY's corners at most (R3D's r3_dvb holds 17)
# THE FAST BUDGET (REGULUS-SPEC 11.7.1): a FAST list's polygons (a POLY or
# a DISC one, a PLAN two), its template points (a POLY's corners, a DISC's
# centre, a LINE's two ends) and its lines, at most. R3D pays about 9k
# cycles a polygon and 0.8k a point every frame the kind is in view, so
# these, not the pixels, are what holds a FAST kind under the fast nebula
FAST_MAXPOLY, FAST_MAXPTS, FAST_MAXLINE = 4, 16, 2


def fast_load(b):
    """a template's FAST list: (polygons, points, lines)"""
    o = [x for x in ops(b) if x[1] & TPL_FAST]
    polys = sum(2 if x[0] == TPL_PLAN else (0 if x[0] == TPL_LINE else 1) for x in o)
    pts = sum(len(x[3]) if x[0] in (TPL_POLY, TPL_LINE) else 1 for x in o)
    return polys, pts, sum(1 for x in o if x[0] == TPL_LINE)
TPL_UNIT = 64          # a template unit: 1/64 of R
NIGHT0 = (57, 95)      # the prototype's reference night

# the kinds, RRBD_* (rrabi.inc: RRBD_TPL0 .. RRBD_TPLMAX)
KINDS = ["ringed", "moons", "binary", "pulsar", "blackhole", "shattered",
         "galaxy", "comet", "rocks", "derelict", "dyson", "gate"]
KIND_FIRST = 4
KIND_ID = {k: KIND_FIRST + i for i, k in enumerate(KINDS)}
KIND_NAMES = {"ringed": "RINGED GIANT", "moons": "MOON SYSTEM", "binary": "BINARY STAR",
              "pulsar": "PULSAR", "blackhole": "BLACK HOLE", "shattered": "SHATTERED PLANET",
              "galaxy": "SPIRAL GALAXY", "comet": "COMET", "rocks": "ROCK FIELD",
              "derelict": "DERELICT", "dyson": "DYSON SWARM",
              "gate": "JUMP GATE"}


def I(m, s):
    return T.ink(T.MAT[m], s)


NIGHT = I("night", 5)       # a template planet's night half: steel1 (navy;
                            # a cyan dither on CGA, 25% on Hercules)


class B:
    """An authoring builder: ops in the prototype's screen frame (floats)."""

    def __init__(self):
        self.ops = []

    def poly(self, ink, pts, m="B"):
        self.ops.append(("poly", m, ink, [tuple(p) for p in pts]))

    def ell(self, ink, a, b, ra, rb, rot=0.0, n=16, m="B"):
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            la, lb = ra * math.cos(t), rb * math.sin(t)
            pts.append((a + la * cr - lb * sr, b + la * sr + lb * cr))
        self.poly(ink, pts, m)

    def band(self, ink, a, b, ra, rb, rot, t0, t1, w, nq, m="B", gap=0.0):
        """an annulus' arc t0..t1 (radians; +b the near side) as nq quads,
        each `gap` radians short of its neighbours (plates)"""
        ia, ib = ra - w, rb - w * rb / ra
        cr, sr = math.cos(rot), math.sin(rot)

        def P(r1, r2, t):
            la, lb = r1 * math.cos(t), r2 * math.sin(t)
            return (a + la * cr - lb * sr, b + la * sr + lb * cr)
        for k in range(nq):
            u0 = t0 + (t1 - t0) * k / nq + gap / 2
            u1 = t0 + (t1 - t0) * (k + 1) / nq - gap / 2
            self.poly(ink, [P(ra, rb, u0), P(ra, rb, u1), P(ia, ib, u1), P(ia, ib, u0)], m)

    def disc(self, ink, a, b, r, m="B"):
        self.ops.append(("disc", m, ink, (a, b), r))

    def plan(self, lit, dark, a, b, r, m="B"):
        self.ops.append(("plan", m, (lit, dark), (a, b), r))

    def halves(self, lit, dark, a, b, r, n=4, m="S", rb=None):
        """FAST's planet: PLAN's two halves as two POLYs of n + 1 corners
        each (an arc of n edges and the diameter), the night half toward
        NIGHT0 - a PLAN is a full N-gon turned to the light; these are
        fixed in the template frame, which turns to the night itself
        (REGULUS-SPEC 11.7.1)."""
        rb = r if rb is None else rb
        tn = math.atan2(NIGHT0[1], NIGHT0[0])
        for ink, t0 in ((lit, tn + math.pi / 2), (dark, tn - math.pi / 2)):
            self.poly(ink, [(a + r * math.cos(t0 + math.pi * k / n),
                             b + rb * math.sin(t0 + math.pi * k / n)) for k in range(n + 1)], m)

    def line(self, ink, a0, b0, a1, b1, m="B"):
        self.ops.append(("line", m, ink, [(a0, b0), (a1, b1)]))

    def dot(self, ink, a, b, m="B"):
        self.line(ink, a, b, a, b, m)


# =====================================================================
# The kinds (the owner's pick; the prototype's drawings, straight-toned)
# =====================================================================

def k_ringed(c):
    """RINGED GIANT: the ring's back as a flat ellipse and its hole, the
    planet over it, the ring's near arc over the planet."""
    tilt = -0.30
    ring, hole = I("dust", 4), I("night", 0)
    c.ell(ring, 0, 0, 1.0, 0.30, tilt, 16, "F")
    c.ell(hole, 0, 0, 0.74, 0.20, tilt, 12, "F")
    c.plan(I("glow", 1), NIGHT, 0, 0, 0.50, "F")
    c.band(ring, 0, 0, 1.0, 0.30, tilt, 0.70, math.pi - 0.70, 0.26, 3, "F")
    # FAST (REGULUS-SPEC 11.7.1): the planet one lit hexagon, the ring one
    # flat diamond across it, in front - no back, no hole, no night half -
    # and both at three quarters of FULL's size: at full size the two
    # polygons were 46k a frame on Hercules against the nebula's 41k
    c.ell(I("glow", 1), 0, 0, 0.35, 0.35, 0, 6, "S")
    c.ell(ring, 0, 0, 0.75, 0.15, tilt, 4, "S")


def k_moons(c):
    """MOON SYSTEM: a planet and two moons, every body half lit by the one
    light (the same night)."""
    c.plan(I("red", 3), NIGHT, -0.22, 0.12, 0.70, "F")
    c.halves(I("red", 3), NIGHT, -0.22, 0.12, 0.64, 3)
    c.disc(I("dust", 5), 0.72, -0.52, 0.20, "S")
    c.plan(I("dust", 5), NIGHT, 0.72, -0.52, 0.20, "F")
    c.plan(I("steel", 6), NIGHT, 0.70, 0.66, 0.13, "F")


def k_binary(c):
    """BINARY STAR: a yellow star and a red dwarf feeding it a stream of
    gas; the big star's flare."""
    c.poly(I("red", 0), [(0.52, 0.20), (0.62, 0.48), (-0.30, 0.22), (-0.26, -0.06)], "F")
    c.disc(I("sun", 5), -0.40, -0.10, 0.52)
    c.disc(I("red", 3), 0.66, 0.40, 0.26)
    c.line(I("sun", 7), -0.40 - 0.95, -0.10, -0.40 + 0.95, -0.10)
    c.line(I("sun", 7), -0.40, -1.0, -0.40, 0.80)


def k_pulsar(c):
    """PULSAR: a white point in a cyan halo, two beams out of its poles."""
    c.poly(I("beam", 2), [(0.04, 0.0), (0.0, -0.04), (-0.22, -1.0), (0.22, -1.0)], "F")
    c.poly(I("beam", 2), [(-0.04, 0.0), (0.0, 0.04), (0.22, 1.0), (-0.22, 1.0)], "F")
    c.disc(I("glass", 3), 0, 0, 0.22, "F")
    for a0, b0, a1, b1 in ((0, -0.10, 0.0, -1.0), (0, 0.10, 0.0, 1.0)):
        c.line(T.INK_TRACER, a0, b0, a1, b1, "S")
    c.disc(I("beam", 7), 0, 0, 0.09)


def k_blackhole(c):
    """BLACK HOLE: the accretion disc's back, a bright photon ring, the black
    shadow, the disc's near half across it."""
    acc = I("glow", 1)
    c.ell(acc, 0, 0, 1.0, 0.26, -0.18, 16, "F")
    c.ell(I("glow", 3), 0, 0, 0.62, 0.15, -0.18, 12, "F")
    c.disc(I("sun", 7), 0, 0, 0.40, "F")
    c.disc(I("night", 0), 0, 0, 0.32, "F")
    c.band(acc, 0, 0, 1.0, 0.26, -0.18, 0.55, math.pi - 0.55, 0.40, 3, "F")
    # FAST (11.7.1): the disc one flat diamond, the photon ring a white
    # hexagon and the shadow a black one inside it - no near half
    c.ell(acc, 0, 0, 0.92, 0.20, -0.18, 4, "S")
    c.ell(I("sun", 7), 0, 0, 0.34, 0.34, 0, 6, "S")
    c.ell(I("night", 0), 0, 0, 0.27, 0.27, 0, 6, "S")


def k_shattered(c):
    """SHATTERED PLANET: wedges of a planet drifting apart round its glowing
    core, shaded by the light (from -b: the inks are fixed in the frame)."""
    n = 16
    lang = math.atan2(-NIGHT0[1], -NIGHT0[0])          # the light, the screen frame
    c.disc(I("glow", 5), 0, 0, 0.30)
    for wedges, m in (([(0, 5, 0.16), (5, 9, 0.22), (9, 13, 0.14), (13, 16, 0.20)], "F"),
                      ([(1, 5, 0.18), (9, 13, 0.20)], "S")):
        for k0, k1, d in wedges:
            mid = 2 * math.pi * (k0 + k1) / 2 / n
            ox, oy = d * math.cos(mid), d * math.sin(mid)
            lit = math.cos(mid - lang)
            sh = I("steel", 6) if lit > 0.4 else I("steel", 3) if lit > -0.3 else I("night", 4)
            pts = [(ox, oy)] + [(ox + 0.78 * math.cos(2 * math.pi * k / n),
                                 oy + 0.78 * math.sin(2 * math.pi * k / n)) for k in range(k0, k1 + 1)]
            c.poly(sh, pts, m)
    for a, b in ((1.0, 0.1), (-0.15, 1.0), (-1.0, -0.3), (0.4, -0.98), (0.98, -0.5), (-0.7, 0.8)):
        c.dot(I("dust", 5), a, b, "F")


def k_galaxy(c):
    """SPIRAL GALAXY: a tilted dim halo, two arms, a bright core."""
    tilt = 0.45
    c.ell(I("violet", 1), 0, 0, 1.0, 0.42, tilt, 16, "F")
    c.ell(I("violet", 1), 0, 0, 0.90, 0.38, tilt, 6, "S")
    cr, sr = math.cos(tilt), math.sin(tilt)

    def S(r, t):
        a, b = r * math.cos(t), 0.42 * r * math.sin(t)
        return (a * cr - b * sr, a * sr + b * cr)
    arm = I("violet", 4)
    for off in (0.0, math.pi):
        pts = [S(0.18 + 0.22 * k, off + 0.9 * k) for k in range(4)]
        pass
        for k in range(3):
            p, q = pts[k], pts[k + 1]
            w = 0.07 - 0.015 * k
            dx, dy = q[0] - p[0], q[1] - p[1]
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * w, dx / L * w
            c.poly(arm, [(p[0] + nx, p[1] + ny), (q[0] + nx * .6, q[1] + ny * .6),
                         (q[0] - nx * .6, q[1] - ny * .6), (p[0] - nx, p[1] - ny)], "F")
    c.ell(I("dust", 6), 0, 0, 0.24, 0.12, tilt, 12, "F")
    c.ell(I("dust", 6), 0, 0, 0.26, 0.13, tilt, 4, "S")


def k_comet(c):
    """COMET: the head toward the sun, a straight ion tail and a broad dust
    tail away from it - authored with the tail along +x, which compile()
    turns onto the NIGHT (away from the light): the tail is a bearing."""
    hx = -0.78
    c.poly(I("dust", 3), [(hx, -0.06), (hx, 0.06), (0.95, 0.34), (0.95, 0.10)], "S")
    c.line(T.INK_TRACER, hx, 0, 1.0, -0.06, "S")
    c.poly(I("dust", 2), [(hx, -0.10), (hx + 0.02, 0.10), (0.20, 0.30), (0.25, 0.02)], "F")
    c.poly(I("dust", 2), [(0.25, 0.02), (0.20, 0.30), (0.92, 0.62), (1.0, 0.22)], "F")
    c.poly(I("beam", 2), [(hx, -0.03), (hx, 0.03), (1.0, -0.02), (1.0, -0.10)], "F")
    c.disc(I("glass", 3), hx, 0, 0.20, "F")
    c.disc(I("beam", 7), hx, 0, 0.10)


ROCKS = [  # (a, b, size, ink shade, pentagon jitter seed)
    (-0.62, -0.20, 0.17, 4, 1), (-0.18, -0.42, 0.12, 2, 2), (0.30, -0.30, 0.20, 5, 3),
    (0.74, -0.06, 0.13, 3, 4), (-0.30, 0.18, 0.22, 5, 5), (0.20, 0.30, 0.14, 2, 6),
    (0.62, 0.42, 0.10, 4, 7), (-0.80, 0.36, 0.09, 3, 8), (0.02, -0.02, 0.08, 6, 9)]


def k_rocks(c):
    """ROCK FIELD: a patch of tumbling grey rocks."""
    for sel, n, m in (((0, 1, 2, 3, 4, 5, 6), 5, "F"), ((0, 2, 4, 5), 4, "S")):
        for i in sel:
            a, b, s, sh, seed = ROCKS[i]
            pts = []
            for k in range(n):
                t = 2 * math.pi * k / n + seed * 0.7
                r = s * (0.75 + 0.25 * ((seed * 37 + k * 11) % 7) / 6)
                pts.append((a + r * math.cos(t), b + r * math.sin(t)))
            c.poly(I("dust", sh), pts, m)
    for a, b in ((-0.5, -0.5), (0.5, 0.1), (-0.05, 0.5), (0.9, 0.2), (-0.9, -0.05), (0.42, -0.62),
                 (-0.80, 0.36), (0.02, -0.02)):
        c.dot(I("dust", 4), a, b, "F")


def k_derelict0(c):
    """DERELICT, the warship: a broken-backed capital ship drifting, a few
    windows still lit."""
    hull, top = I("steel", 2), I("hull", 4)
    c.poly(hull, [(-1.0, -0.12), (-1.0, 0.16), (0.10, 0.18), (0.24, 0.02), (0.14, -0.12)])
    c.poly(I("dark", 4), [(-0.62, -0.12), (-0.58, -0.32), (-0.36, -0.32), (-0.30, -0.12)], "F")
    c.poly(hull, [(0.34, 0.04), (0.30, 0.20), (0.98, 0.40), (1.04, 0.30)])
    c.poly(top, [(-1.0, -0.12), (0.14, -0.12), (0.18, -0.06), (-1.0, -0.06)], "F")
    c.poly(I("dark", 2), [(-1.12, -0.18), (-1.12, 0.22), (-0.96, 0.20), (-0.96, -0.16)], "F")
    for a in (-0.80, -0.62, -0.30, 0.55, 0.78):
        c.dot(I("glow", 6), a, 0.06 if a < 0 else 0.24 + (a - 0.5) * 0.25, "F")


def k_derelict1(c):
    """DERELICT, the freighter: a long spine gutted of its containers - two
    left, one torn loose - the cab dark, the bare ribs where the rest were."""
    c.poly(I("steel", 3), [(-0.96, -0.04), (-0.96, 0.04), (0.74, 0.04), (0.74, -0.04)])
    c.poly(I("hull", 3), [(0.70, -0.16), (0.70, 0.16), (1.00, 0.10), (1.00, -0.08)], "F")
    c.poly(I("dark", 4), [(-1.08, -0.14), (-1.08, 0.14), (-0.94, 0.12), (-0.94, -0.12)], "F")
    c.poly(I("red", 1), [(-0.86, -0.20), (-0.86, 0.20), (-0.56, 0.20), (-0.56, -0.20)])
    c.poly(I("dust", 2), [(0.18, -0.20), (0.18, 0.20), (0.48, 0.20), (0.48, -0.20)], "F")
    c.poly(I("red", 2), [(0.30, 0.34), (0.24, 0.62), (0.52, 0.70), (0.58, 0.42)])
    for x in (-0.44, -0.30, -0.16, -0.02, 0.60):
        c.line(I("hull", 2), x, -0.18, x, 0.18, "F")
    c.dot(I("glow", 6), 0.86, -0.02, "F")


def k_derelict2(c):
    """DERELICT, the station: a section of a dead habitat ring - an arc of
    its rim, a gap where it broke, the spokes to a split hub, a piece of
    the rim drifting away."""
    rim, rot = I("steel", 4), 0.20
    c.band(rim, 0, 0, 1.0, 0.50, rot, 3.40, 5.30, 0.22, 3, "F", gap=0.04)
    c.band(rim, 0, 0, 1.0, 0.50, rot, 0.30, 2.70, 0.22, 4, "F", gap=0.04)
    c.band(rim, 0, 0, 1.0, 0.50, rot, 3.40, 5.30, 0.22, 2, "S")
    c.band(rim, 0, 0, 1.0, 0.50, rot, 0.30, 2.70, 0.22, 2, "S")
    c.ell(I("dark", 4), 0, 0, 0.16, 0.10, rot, 8, "F")
    cr, sr = math.cos(rot), math.sin(rot)
    for t in (1.0, 2.2, 4.3):
        la, lb = 0.78 * math.cos(t), 0.39 * math.sin(t)
        c.line(I("hull", 2), 0, 0, la * cr - lb * sr, la * sr + lb * cr, "F")
    c.poly(I("steel", 2), [(0.66, -0.60), (0.58, -0.48), (0.86, -0.36), (0.92, -0.50)], "F")
    c.dot(I("glow", 6), -0.52, 0.30, "F")


def k_dyson(c):
    """DYSON SWARM: a star inside a tilted ring of collector plates - the
    ring's far half behind the star, its near half over it; the gaps between
    plates let the star through. REGULUS's own: the generator never places
    it (REGULUS-SPEC 18.4)."""
    tilt = -0.25
    c.band(I("steel", 3), 0, 0, 1.0, 0.50, tilt, math.pi + 0.15, 2 * math.pi - 0.15, 0.26, 6, "F", gap=0.08)
    c.disc(I("sun", 6), 0, 0, 0.42)
    c.band(I("steel", 5), 0, 0, 1.0, 0.50, tilt, 0.15, math.pi - 0.15, 0.28, 6, "F", gap=0.08)
    c.band(I("steel", 5), 0, 0, 1.0, 0.50, tilt, 0.20, math.pi - 0.20, 0.28, 2, "S", gap=0.12)
    c.line(I("hull", 4), -0.98, -0.02, 0.98, 0.02, "F")


def k_gate(c):
    """JUMP GATE, DARK: a lane gate's ring seen from in front of it, a little
    tilted, its plates parted where the emitters sit, the throat EMPTY - no
    field, the stars through it - and four dim red lamps on the rim. The
    STRANDED ending's (REGULUS-SPEC 18.22.2): never generated, a picture
    behind the ship and nothing else; the owner: "an image really"."""
    tilt = 0.20
    c.band(I("steel", 4), 0, 0, 1.0, 0.86, tilt, 0.12, 2 * math.pi + 0.12, 0.17, 8, "F", gap=0.10)
    c.band(I("steel", 4), 0, 0, 1.0, 0.86, tilt, 0.12, 2 * math.pi + 0.12, 0.17, 4, "S", gap=0.16)
    cr, sr = math.cos(tilt), math.sin(tilt)
    for t in (0.12, 0.12 + math.pi / 2, 0.12 + math.pi, 0.12 + 3 * math.pi / 2):
        la, lb = 0.915 * math.cos(t), 0.79 * math.sin(t)
        c.dot(I("red", 3), la * cr - lb * sr, la * sr + lb * cr, "F")


# (kind, [variant drawers], the prototype's typical tangent, comet-style axis)
AUTHORED = {
    "ringed": ([k_ringed], 700, False),
    "moons": ([k_moons], 620, False),
    "binary": ([k_binary], 420, False),
    "pulsar": ([k_pulsar], 520, False),
    "blackhole": ([k_blackhole], 620, False),
    "shattered": ([k_shattered], 600, False),
    "galaxy": ([k_galaxy], 620, False),
    "comet": ([k_comet], 620, True),
    "rocks": ([k_rocks], 620, False),
    "derelict": ([k_derelict0, k_derelict1, k_derelict2], 620, False),
    "dyson": ([k_dyson], 600, False),
    "gate": ([k_gate], 620, False),
}


# =====================================================================
# Compile: the screen frame -> the template frame, quantised, wound
# =====================================================================

def _turn(along_x):
    """-> f(x, y) -> (a, b): the prototype's screen frame at NIGHT0 into the
    template frame (b along the night); along_x: +x onto +b instead (the
    comet's tail is a bearing away from the light)."""
    if along_x:
        return lambda x, y: (-y, x)
    L = math.hypot(*NIGHT0)
    s0, c0 = NIGHT0[0] / L, NIGHT0[1] / L
    return lambda x, y: (x * c0 - y * s0, x * s0 + y * c0)


def _extent(ops):
    e = 0.0
    for op in ops:
        if op[0] in ("poly", "line"):
            e = max([e] + [math.hypot(*p) for p in op[3]])
        else:
            e = max(e, math.hypot(*op[3]) + op[4])
    return e


def _q(v):
    return int(round(v * TPL_UNIT))


def _wind(pts):
    """drop repeats; wind counter-clockwise ON THE GLASS (y down: the signed
    area negative, rrbackdrops' _poly); None when degenerate"""
    d = []
    for p in pts:
        if not d or d[-1] != p:
            d.append(p)
    if len(d) > 1 and d[0] == d[-1]:
        d.pop()
    if len(d) < 3:
        return None
    area = sum(d[i][0] * d[(i + 1) % len(d)][1] - d[(i + 1) % len(d)][0] * d[i][1] for i in range(len(d)))
    if area == 0:
        return None
    if area > 0:
        d.reverse()
    return d


def _turned(fn, along_x):
    b = B()
    fn(b)
    tr = _turn(along_x)
    ops = []
    for op in b.ops:
        if op[0] in ("poly", "line"):
            ops.append(op[:3] + ([tr(*p) for p in op[3]],))
        else:
            ops.append(op[:3] + (tr(*op[3]), op[4]))
    return ops


def compile_variant(fn, along_x, ext=None):
    """-> (bytes, ext): ext the scale into the unit circle (a kind's
    variants share their largest)"""
    ops = _turned(fn, along_x)
    if ext is None:
        ext = max(1.0, _extent(ops) * 64 / 63)      # (a margin for the rounding)
    out = bytearray()
    for op in ops:
        kind, m, ink = op[0], op[1], op[2]
        mask = {"B": TPL_FULL | TPL_FAST, "F": TPL_FULL, "S": TPL_FAST}[m]
        if kind == "poly":
            pts = _wind([(_q(a / ext), _q(b_ / ext)) for a, b_ in op[3]])
            if pts is None:
                continue
            assert len(pts) <= TPL_MAXV, (fn.__name__, len(pts))
            out += bytes([TPL_POLY | mask, ink, len(pts)])
            for a, b_ in pts:
                out += bytes([a & 255, b_ & 255])
        elif kind == "line":
            (a0, b0), (a1, b1) = [(_q(a / ext), _q(b_ / ext)) for a, b_ in op[3]]
            out += bytes([TPL_LINE | mask, ink, a0 & 255, b0 & 255, a1 & 255, b1 & 255])
        else:
            a, b_ = _q(op[3][0] / ext), _q(op[3][1] / ext)
            r = _q(op[4] / ext)
            if kind == "disc":
                out += bytes([TPL_DISC | mask, ink, a & 255, b_ & 255, r])
            else:
                out += bytes([TPL_PLAN | mask, ink[0], ink[1], a & 255, b_ & 255, r])
    out.append(0)
    return bytes(out), ext


def _build():
    tpl, base, ext, t_typ = [], {}, {}, {}
    for k in KINDS:
        fns, t, along = AUTHORED[k]
        base[k] = (len(tpl), len(fns))
        ext[k] = max(max(1.0, _extent(_turned(fn, along)) * 64 / 63) for fn in fns)
        for fn in fns:
            tpl.append(compile_variant(fn, along, ext[k])[0])
        t_typ[k] = int(round(t * ext[k]))
    return tpl, base, ext, t_typ


TEMPLATES, BASE, EXT, T_TYP = _build()


def template(kind_id, variant=0):
    """RRBD_* id and RRSB_VARIANT -> the op list's bytes (R3D's rule: a
    variant past the kind's count is its last)."""
    k = KINDS[kind_id - KIND_FIRST]
    b, n = BASE[k]
    return TEMPLATES[b + min(variant, n - 1)]


def ops(data):
    """Decode an op list: [(op, mask, operands...)] with signed points."""
    def s8(v):
        return v - 256 if v > 127 else v
    out, i = [], 0
    while data[i]:
        op, mask = data[i] & 15, data[i] & 0xF0
        if op == TPL_POLY:
            n = data[i + 2]
            pts = [(s8(data[i + 3 + 2 * j]), s8(data[i + 4 + 2 * j])) for j in range(n)]
            out.append((op, mask, data[i + 1], pts))
            i += 3 + 2 * n
        elif op == TPL_DISC:
            out.append((op, mask, data[i + 1], (s8(data[i + 2]), s8(data[i + 3])), data[i + 4]))
            i += 5
        elif op == TPL_PLAN:
            out.append((op, mask, (data[i + 1], data[i + 2]), (s8(data[i + 3]), s8(data[i + 4])),
                        data[i + 5]))
            i += 6
        elif op == TPL_LINE:
            out.append((op, mask, data[i + 1], [(s8(data[i + 2]), s8(data[i + 3])),
                                                (s8(data[i + 4]), s8(data[i + 5]))]))
            i += 6
        else:
            raise ValueError("op %d" % op)
    return out


def emit_lines():
    """rrtables.inc's part: rr_bdtv (a kind's first template and count) and
    rr_bdtp (each template's op list)."""
    L = ["RR_TPL_POLY     equ %d" % TPL_POLY, "RR_TPL_DISC     equ %d" % TPL_DISC,
         "RR_TPL_PLAN     equ %d" % TPL_PLAN, "RR_TPL_LINE     equ %d" % TPL_LINE,
         "RR_TPL_FULL     equ 0x%02X" % TPL_FULL, "RR_TPL_FAST     equ 0x%02X" % TPL_FAST,
         "RR_TPL_MAXV     equ %d" % TPL_MAXV, "RR_TPL_K0       equ %d" % KIND_FIRST,
         "RR_TPL_KMAX     equ %d" % (KIND_FIRST + len(KINDS) - 1), "",
         "rr_bdtv:                        ; by kind - 4: db first template, count"]
    for k in KINDS:
        L.append("    db %d, %d                    ; %s" % (BASE[k][0], BASE[k][1], k))
    L.append("rr_bdtp:")
    for i in range(len(TEMPLATES)):
        L.append("    dw rr_bdt%d" % i)
    for i, b in enumerate(TEMPLATES):
        L.append("rr_bdt%d:" % i)
        for j in range(0, len(b), 16):
            L.append("    db " + ", ".join("%d" % v for v in b[j:j + 16]))
    return L


def data_bytes():
    return 2 * len(KINDS) + 2 * len(TEMPLATES) + sum(len(b) for b in TEMPLATES)


def selfcheck():
    for i, b in enumerate(TEMPLATES):
        for o in ops(b):
            op, mask = o[0], o[1]
            assert mask & (TPL_FULL | TPL_FAST), (i, o)
            if op in (TPL_POLY, TPL_LINE):
                for a, b_ in o[3]:
                    assert a * a + b_ * b_ <= TPL_UNIT * TPL_UNIT, (i, o)
                if op == TPL_POLY:
                    assert 3 <= len(o[3]) <= TPL_MAXV
            else:
                a, b_ = o[3]
                assert math.hypot(a, b_) + o[4] <= TPL_UNIT + 0.5, (i, o)
                assert 1 <= o[4] <= TPL_UNIT
        fp, fn, fl = fast_load(b)
        assert fp <= FAST_MAXPOLY and fn <= FAST_MAXPTS and fl <= FAST_MAXLINE, \
            ("over the FAST budget", i, fp, fn, fl)
    assert len(KINDS) == 12 and KIND_FIRST + len(KINDS) - 1 <= 15     # RRBD_SPHERE_MAX
    print("rrbdtpl: selfcheck ok - %d kinds, %d templates, %d bytes of data"
          % (len(KINDS), len(TEMPLATES), data_bytes()))


def listing():
    for k in KINDS:
        b, n = BASE[k]
        for v in range(n):
            o = ops(TEMPLATES[b + v])
            nf = sum(1 for x in o if x[1] & TPL_FULL)
            ns = sum(1 for x in o if x[1] & TPL_FAST)
            print("%-10s v%d id %2d  %3d bytes  ops full %2d fast %2d  ext %.2f  t_typ %d"
                  % (k, v, KIND_ID[k], len(TEMPLATES[b + v]), nf, ns, EXT[k], T_TYP[k]))
    print("data: %d bytes" % data_bytes())


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        selfcheck()
    else:
        listing()
