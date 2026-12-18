#!/usr/bin/env python3
"""rrbackdrops.py - Regulus Run: PROTOTYPES of new BACKDROP kinds (host only).

    python3 tools/rrbackdrops.py sheets [--out DIR]   contact sheets (PNG)
    python3 tools/rrbackdrops.py costs                 the predicted cost table
    python3 tools/rrbackdrops.py calib                 the cost model's calibration
    python3 tools/rrbackdrops.py --selfcheck

docs/plans/completed/REGULUS-BACKDROPS.md is the pick list this tool feeds. NOTHING the
game builds reads this file: it imports tools/rrrender.py's compose target,
palette, dithers, disc N-gons, planet halves, polygon() and line() and draws
CANDIDATE kinds with them, so a picture here is what R3D's existing cores
could put on the glass at the real view sizes (rrtables.ADAPTERS). The
candidates are not in rrrender.BD_KINDS and nothing here changes RR_ABI.

THE TEMPLATE MODEL (how a candidate would be drawn in R3D)
----------------------------------------------------------
Every candidate is ONE interpreter over a per-kind op list - the record is
today's RRSC_BD unchanged (REGULUS-SPEC 17.9: kinds 4..15 "drawn from the
same blob list"): blob 0's direction and radius place and scale it (R = the
blob's tangent radius, rx/ry its pixels), RRSB_NIGHTX/Y is its ORIENTATION
(a planet-like kind: the night side, away from the light, as today; any
other kind: its "up" on the screen, made by NAV the way the night vector is)
and the inks are the op list's own (blob 1..5's ink bytes may override them
per instance: an ice field against a rock field). A template coordinate (a,
b) is in 1/64 of R (a signed byte), a to the orientation's right, b along
it; the screen point is
    x16 = cx * 16 + (a A + b B) >> k,    row = cy + (a C + b D) >> k
with A..D = the orientation times rx, ry made ONCE a frame (four MULs) -
so a vertex is four 8-bit IMULs and the adds (~450 cycles, Cv_T below).

The ops (op byte: kind, and a FULL/FAST mask - the RRO_FACET option, which
this plan proposes becomes "FAST BACKDROPS" for every kind that opts in):
    POLY  ink, n, n x (a, b)          a convex polygon (counter-clockwise)
    ELL   ink, a, b, ra, rb, rot      a rotated ellipse's N-gon (N by its
                                      larger radius in rows, DISC_N; FAST:
                                      DISC_NRY_FACET's), centrally symmetric:
                                      half its vertices made, half mirrored
    HELL  ink, a, b, ra, rb, rot      the half of that ellipse on its +b
                                      side and its chord (convex)
    BAND  ink, a, b, ra, rb, rot, t0, t1, w   an annulus' arc t0..t1 as
                                      quads (the ring's front half)
    DISC  ink, a, b, r                rrrender.disc_verts at that point
                                      (circle in the sky: rx r, ry r)
    PLAN  ink, nink, a, b, r          rrrender's planet halves there, turned
                                      to the orientation (the light)
    CLIP  ink, a, b, r, b0, b1        the disc's part between two chords
                                      across the orientation (a band)
    LINE  ink, a0, b0, a1, b1         rrrender.line (the ink's DOT colour)
    DOT   ink, a, b                   one pixel (the DOT colour)
Drawn in order, later over earlier (COMPOSE is off-screen: overdraw costs
cycles, never a visible flash).

THE COST MODEL (a PREDICTION, not a measurement) - see `calib`
-------------------------------------------------------------
    cycles = 1000 edges + 960 polygons + Cv_T template vertices
             + Cv_D disc vertices + Crow[ad] rows + Cbyte[ad] bytes
             + 65 line pixels + 550 line pieces
the unit costs REGULUS-SPEC 6.5 quotes (an edge ~950-1,000, the polygon
~960, a beam pixel 55-70, a piece's box ~550), with Crow and Cbyte FITTED
per adapter so that today's PLANET (tangent 520, the bench's) and NEBULA
(the bench's four blobs) reproduce 6.5's measured backdrop raster in the
WORST TENTH (the frames with the whole body in view: what this tool draws).
The sun has no measured raster of its own; it is reported as a check.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrrender as R   # noqa: E402
import rrtables as T   # noqa: E402

OUT = "/home/user/os8088/build/regulus-proto/backdrops"
ADS = ("planar16", "cga", "herc")
AD_NAME = {"planar16": "VGA/EGA 16", "cga": "CGA", "herc": "Hercules"}

# 6.5's backdrop raster, thousands of cycles, MEAN / WORST 10% ("after")
MEASURED = {
    "herc": {"planet": (32.6, 91.8), "nebula": (49.3, 153.0)},
    "cga": {"planet": (25.3, 65.4), "nebula": (41.2, 108.0)},
    "planar16": {"planet": (24.7, 69.5), "nebula": (39.5, 108.0)},
}
C_EDGE, C_POLY, C_VT, C_VD, C_LPX, C_PIECE, C_BYTE = 1000, 960, 450, 150, 65, 550, 35
TYP, BIG = 520, 1024            # the combat cap and the destination ceiling (rrnav T_*)


def I(m, s):
    return T.ink(T.MAT[m], s)


NIGHT = T.ink(T.MAT["night"], 5)   # a candidate planet's night half: steel1 (navy,
                                    # a cyan dither on CGA, 25% on Hercules) - today's
                                    # planets use night 1, black: their disc vanishes


# =====================================================================
# The counting compose target
# =====================================================================

class CFrame(R.Frame):
    def __init__(self, g):
        super().__init__(g)
        self.n = dict(bodies=0, polys=0, edges=0, rows=0, bytes=0, vt=0, vd=0, lpx=0, pieces=0)

    def span(self, row, x0, x1, ink):
        if 0 <= row < self.h:
            a, b = max(x0, 0), min(x1, self.w)
            if a < b:
                self.n["bytes"] += (b - 1) // self.ppb - a // self.ppb + 1
        super().span(row, x0, x1, ink)


def cost(n, ad, k=None):
    k = k or COEF[ad]
    return _fixed(n) + k[0] * n["rows"] + k[1] * n["bodies"]


def _poly(fr, pts, ink):
    """pts: [(x, y)] screen pixels (floats ok) -> rrrender.polygon, wound
    counter-clockwise, long edges split (an edge's |dx| under 256 px and
    under RECIP_MAX rows: R3D would split them the same way); counted."""
    q = [(int(round(x * 16)), int(round(y))) for x, y in pts]
    d = []
    for p in q:                               # drop repeats
        if not d or d[-1] != p:
            d.append(p)
    if len(d) > 1 and d[0] == d[-1]:
        d.pop()
    if len(d) < 3:
        return
    area = sum(d[i][0] * d[(i + 1) % len(d)][1] - d[(i + 1) % len(d)][0] * d[i][1] for i in range(len(d)))
    if area == 0:
        return
    if area > 0:
        d.reverse()
    out = []
    for i, (x, y) in enumerate(d):
        nx, ny = d[(i + 1) % len(d)]
        out.append((x, x << 4, y))
        k = max(abs(nx - x) // (240 * 16), abs(ny - y) // 240)
        for j in range(1, k + 1):
            xx = x + (nx - x) * j // (k + 1)
            yy = y + (ny - y) * j // (k + 1)
            out.append((xx, xx << 4, yy))
    ytop = min(p[2] for p in out)
    ybot = max(p[2] for p in out)
    rows = max(0, min(ybot, fr.h) - max(ytop, 0))
    if rows == 0 or min(p[0] for p in out) >= fr.w * 16 or max(p[0] for p in out) < 0:
        return                                  # off the view: culled by its box
    fr.n["polys"] += 1
    fr.n["edges"] += len(out)
    fr.n["rows"] += rows
    R.polygon(fr, out, ink)


# =====================================================================
# The interpreter: a candidate's ops in its local frame
# =====================================================================

class Ctx:
    def __init__(self, fr, t, theta=0.0, fast=False, night=None, cx=None, cy=None):
        g = fr.g
        self.fr, self.fast = fr, fast
        self.rx = t * g["fx16"] / 65536.0       # pixels a unit R, across and down
        self.ry = t * g["fy16"] / 65536.0
        self.cx = g["w"] // 2 if cx is None else cx
        self.cy = g["h"] // 2 if cy is None else cy
        self.th = theta
        self.c, self.s = math.cos(theta), math.sin(theta)
        # the light (planet kinds): the night vector, s.7, turned with the prop
        if night is None:
            night = (57, 95)
        nx, ny = night
        self.night = (int(round(nx * self.c - ny * self.s)), int(round(nx * self.s + ny * self.c)))

    def xy(self, a, b, count=True):
        """local (a, b), units of R, 1/64-quantised -> screen (x, y)."""
        a, b = round(a * 64) / 64.0, round(b * 64) / 64.0
        if count:
            self.fr.n["vt"] += 1
        u = a * self.c - b * self.s
        v = a * self.s + b * self.c
        return self.cx + u * self.rx, self.cy + v * self.ry

    # -- ops --
    def poly(self, ink, pts):
        _poly(self.fr, [self.xy(a, b) for a, b in pts], ink)

    def _ell_pts(self, a, b, ra, rb, rot, t0=0.0, t1=2 * math.pi, n=None, half=False):
        if n is None:
            rows = max(ra, rb) * self.ry
            n = T.DISC_N(int(rows), self.fast)
        pts = []
        steps = n // 2 if half else n
        for k in range(steps + (1 if half else 0)):
            t = t0 + (t1 - t0) * k / steps if half else 2 * math.pi * k / n
            la, lb = ra * math.cos(t), rb * math.sin(t)
            cr, sr = math.cos(rot), math.sin(rot)
            pts.append((a + la * cr - lb * sr, b + la * sr + lb * cr))
        return pts

    def ell(self, ink, a, b, ra, rb, rot=0.0):
        pts = self._ell_pts(a, b, ra, rb, rot)
        sc = [self.xy(p[0], p[1], count=False) for p in pts]
        self.fr.n["vt"] += (len(pts) + 1) // 2           # half made, half mirrored
        _poly(self.fr, sc, ink)

    def hell(self, ink, a, b, ra, rb, rot=0.0):
        """the +b half of the ellipse (its chord through the centre)"""
        pts = self._ell_pts(a, b, ra, rb, rot, 0.0, math.pi, half=True)
        sc = [self.xy(p[0], p[1], count=False) for p in pts]
        self.fr.n["vt"] += (len(pts) + 1) // 2
        _poly(self.fr, sc, ink)

    def band(self, ink, a, b, ra, rb, rot, t0, t1, w, nq):
        """an annulus' arc t0..t1 (radians, +b is the near side) as nq quads,
        outer radii (ra, rb), inner (ra - w, rb - w rb/ra)"""
        ia, ib = ra - w, rb - w * rb / ra
        cr, sr = math.cos(rot), math.sin(rot)

        def P(r1, r2, t):
            la, lb = r1 * math.cos(t), r2 * math.sin(t)
            return (a + la * cr - lb * sr, b + la * sr + lb * cr)
        for k in range(nq):
            u0 = t0 + (t1 - t0) * k / nq
            u1 = t0 + (t1 - t0) * (k + 1) / nq
            self.poly(ink, [P(ra, rb, u0), P(ra, rb, u1), P(ia, ib, u1), P(ia, ib, u0)])

    def disc(self, ink, a, b, r):
        x, y = self.xy(a, b)
        rx, ry = int(r * self.rx), int(r * self.ry)
        if rx < 1 or ry < 1:
            self.dot(ink, a, b)
            return
        n, v = R.disc_verts(int(round(x)), int(round(y)), rx, ry, facet=self.fast)
        self.fr.n["vd"] += n
        self._count_raw(v)
        R.polygon(self.fr, v, ink)

    def _count_raw(self, v):
        ytop = min(p[2] for p in v)
        ybot = max(p[2] for p in v)
        rows = max(0, min(ybot, self.fr.h) - max(ytop, 0))
        if rows:
            self.fr.n["polys"] += 1
            self.fr.n["edges"] += len(v)
            self.fr.n["rows"] += rows

    def plan(self, lit, dark, a, b, r):
        """rrrender's planet halves at (a, b), radius r, turned to the light"""
        x, y = self.xy(a, b)
        rx, ry = int(r * self.rx), int(r * self.ry)
        if rx < 1 or ry < 1:
            return
        dg = (int(round(x)), int(round(y)), rx, ry)
        n = T.DISC_N(ry)
        ks, dd = R.planet_turn(n, self.night[0], self.night[1])
        pq = R.planet_quarter(rx, ry, n, dd)
        v = R.planet_verts(dg, n, pq)
        self.fr.n["vd"] += n + n // 2              # a turned quarter: twice the MULs
        q = n // 4
        c = (dg[0] * 16, dg[0] * 256, dg[1])
        h1 = [v[(ks - q + j) % n] for j in range(2 * q + 1)] + [c]
        h2 = [v[(ks + q + j) % n] for j in range(2 * q + 1)] + [c]
        for h, ink in ((h1, lit), (h2, dark)):
            self._count_raw(h)
            R.polygon(self.fr, h, ink)

    def clip(self, ink, a, b, r, b0, b1, n=16, lit=False):
        """the disc (a, b, r)'s part between the chords b = b0 and b = b1 of
        the local frame (a gas giant's band): the circle's vertices between
        them and the chord ends - template data, a table of chords. lit: cut
        again at the terminator (the night vector's half-plane through the
        centre, local units - the night turns with the prop), so a band never
        crosses into the night half: a Sutherland-Hodgman pass, a handful of
        IMULs a band a frame (counted as template vertices)"""
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            pts.append((a + r * math.cos(t), b + r * math.sin(t)))
        nx, ny = 57, 95                       # the night, local (Ctx turns both)
        planes = [lambda p: p[1] - b - b0, lambda p: b + b1 - p[1]]
        if lit:
            planes.append(lambda p: -((p[0] - a) * nx + (p[1] - b) * ny))
        for f in planes:
            out = []
            for i in range(len(pts)):
                p, q = pts[i], pts[(i + 1) % len(pts)]
                fp, fq = f(p), f(q)
                if fp >= 0:
                    out.append(p)
                if (fp >= 0) != (fq >= 0):
                    t = fp / (fp - fq)
                    out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            pts = out
            if len(pts) < 3:
                return
        if lit:
            self.fr.n["vt"] += 2
        self.poly(ink, pts)

    def line(self, ink, a0, b0, a1, b1):
        x0, y0 = self.xy(a0, b0)
        x1, y1 = self.xy(a1, b1)
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        n = max(abs(x1 - x0), abs(y1 - y0)) + 1
        self.fr.n["lpx"] += n
        self.fr.n["pieces"] += max(1, -(-n // 16))
        R.line(self.fr, x0, y0, x1, y1, ink)

    def dot(self, ink, a, b):
        x, y = self.xy(a, b)
        self.fr.n["lpx"] += 1
        self.fr.dot(int(round(x)), int(round(y)), ink, record=False)


# =====================================================================
# The candidates. Each: draw(ctx) using ctx.fast for its FAST variant.
# Coordinates in units of the prop's R (its blob 0 tangent radius).
# =====================================================================

def k_ringed(c):
    """RINGED GIANT: the ring's back as a flat ellipse (and its hole), the
    planet over it, the ring's near arc over the planet."""
    tilt = -0.30
    ring, hole = I("dust", 4), I("night", 0)
    c.ell(ring, 0, 0, 1.0, 0.30, tilt)
    if not c.fast:
        c.ell(hole, 0, 0, 0.74, 0.20, tilt)
    c.plan(I("glow", 1), NIGHT, 0, 0, 0.50)
    if c.fast:
        c.band(ring, 0, 0, 1.0, 0.30, tilt, 0.95, math.pi - 0.95, 0.26, 1)
    else:
        c.band(ring, 0, 0, 1.0, 0.30, tilt, 0.70, math.pi - 0.70, 0.26, 3)


def k_storm(c):
    """STORM GIANT: a banded gas giant - the planet's halves, dark bands as
    chord slabs cut at the terminator, a storm eye on the lit side."""
    c.plan(I("glow", 2), NIGHT, 0, 0, 1.0)
    band = I("red", 0)
    slabs = [(-0.10, 0.10)] if c.fast else [(-0.64, -0.46), (-0.10, 0.10), (0.40, 0.54)]
    for b0, b1 in slabs:
        c.clip(band, 0, 0, 1.0, b0, b1, lit=True)
    c.ell(I("red", 3), -0.42, -0.26, 0.24, 0.13)
    if not c.fast:
        c.ell(I("night", 0), -0.44, -0.27, 0.11, 0.06)


def k_moons(c):
    """MOON SYSTEM: a planet and two moons, every body half lit by the one
    light (the same night vector)."""
    c.plan(I("red", 3), NIGHT, -0.22, 0.12, 0.70)
    if c.fast:
        c.disc(I("dust", 5), 0.72, -0.52, 0.20)
    else:
        c.plan(I("dust", 5), NIGHT, 0.72, -0.52, 0.20)
        c.plan(I("steel", 6), NIGHT, 0.70, 0.66, 0.13)


def k_binary(c):
    """BINARY STAR: a big yellow star and a red dwarf feeding it a stream of
    gas; the big star's flare."""
    if not c.fast:
        c.poly(I("red", 0), [(0.52, 0.20), (0.62, 0.48), (-0.30, 0.22), (-0.26, -0.06)])
    c.disc(I("sun", 5), -0.40, -0.10, 0.52)
    c.disc(I("red", 3), 0.66, 0.40, 0.26)
    c.line(I("sun", 7), -0.40 - 0.95, -0.10, -0.40 + 0.95, -0.10)
    c.line(I("sun", 7), -0.40, -1.0, -0.40, 0.80)


def k_pulsar(c):
    """PULSAR: a white point in a cyan halo, two beams out of its poles."""
    if not c.fast:
        c.poly(I("beam", 2), [(0.04, 0.0), (0.0, -0.04), (-0.22, -1.0), (0.22, -1.0)])
        c.poly(I("beam", 2), [(-0.04, 0.0), (0.0, 0.04), (0.22, 1.0), (-0.22, 1.0)])
        c.disc(I("glass", 3), 0, 0, 0.22)
    else:
        c.line(T.INK_TRACER, 0, -0.10, -0.08, -1.0)
        c.line(T.INK_TRACER, 0, -0.10, 0.08, -1.0)
        c.line(T.INK_TRACER, 0, 0.10, 0.08, 1.0)
        c.line(T.INK_TRACER, 0, 0.10, -0.08, 1.0)
    c.disc(I("beam", 7), 0, 0, 0.09)


def k_blackhole(c):
    """BLACK HOLE: the accretion disc's back, a bright photon ring, the black
    shadow, the disc's near half across it."""
    acc = I("glow", 1)
    c.ell(acc, 0, 0, 1.0, 0.26, -0.18)
    if not c.fast:
        c.ell(I("glow", 3), 0, 0, 0.62, 0.15, -0.18)
    c.disc(I("sun", 7), 0, 0, 0.40)
    c.disc(I("night", 0), 0, 0, 0.32)
    c.band(acc, 0, 0, 1.0, 0.26, -0.18, 0.55, math.pi - 0.55, 0.40, 1 if c.fast else 3)


def k_comet(c):
    """COMET: head toward the sun, a straight blue ion tail and a curved
    grey dust tail away from it (the orientation is the tail's way)."""
    hx = -0.78
    if c.fast:
        c.poly(I("dust", 3), [(hx, -0.06), (hx, 0.06), (0.95, 0.34), (0.95, 0.10)])
        c.line(T.INK_TRACER, hx, 0, 1.0, -0.06)
    else:
        c.poly(I("dust", 2), [(hx, -0.10), (hx + 0.02, 0.10), (0.20, 0.30), (0.25, 0.02)])
        c.poly(I("dust", 2), [(0.25, 0.02), (0.20, 0.30), (0.92, 0.62), (1.0, 0.22)])
        c.poly(I("beam", 2), [(hx, -0.03), (hx, 0.03), (1.0, -0.02), (1.0, -0.10)])
        c.disc(I("glass", 3), hx, 0, 0.20)
    c.disc(I("beam", 7), hx, 0, 0.10)


def k_galaxy(c):
    """SPIRAL GALAXY: a tilted dim halo, two arms, a bright core."""
    tilt = 0.45
    c.ell(I("violet", 1), 0, 0, 1.0, 0.42, tilt)
    cr, sr = math.cos(tilt), math.sin(tilt)

    def S(r, t):                                 # a point on the tilted spiral
        a, b = r * math.cos(t), 0.42 * r * math.sin(t)
        return (a * cr - b * sr, a * sr + b * cr)
    arm = I("violet", 4)
    for off in (0.0, math.pi):
        pts = [S(0.18 + 0.22 * k, off + 0.9 * k) for k in range(4)]
        if c.fast:
            for p, q in zip(pts, pts[1:]):
                c.line(I("violet", 7), p[0], p[1], q[0], q[1])
        else:
            for k in range(3):
                p, q = pts[k], pts[k + 1]
                w = 0.07 - 0.015 * k
                dx, dy = q[0] - p[0], q[1] - p[1]
                L = math.hypot(dx, dy) or 1
                nx, ny = -dy / L * w, dx / L * w
                c.poly(arm, [(p[0] + nx, p[1] + ny), (q[0] + nx * .6, q[1] + ny * .6),
                             (q[0] - nx * .6, q[1] - ny * .6), (p[0] - nx, p[1] - ny)])
    c.ell(I("dust", 6), 0, 0, 0.24, 0.12, tilt)


ROCKS = [  # (a, b, size, ink shade, pentagon jitter seed)
    (-0.62, -0.20, 0.17, 4, 1), (-0.18, -0.42, 0.12, 2, 2), (0.30, -0.30, 0.20, 5, 3),
    (0.74, -0.06, 0.13, 3, 4), (-0.30, 0.18, 0.22, 5, 5), (0.20, 0.30, 0.14, 2, 6),
    (0.62, 0.42, 0.10, 4, 7), (-0.80, 0.36, 0.09, 3, 8), (0.02, -0.02, 0.08, 6, 9)]


def k_rocks(c):
    """ROCK FIELD: a patch of tumbling rocks (an ice field: inks glass)."""
    rocks = [ROCKS[i] for i in ((0, 2, 4, 5) if c.fast else (0, 1, 2, 3, 4, 5, 6))]
    for a, b, s, sh, seed in rocks:
        n = 4 if c.fast else 5
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n + seed * 0.7
            r = s * (0.75 + 0.25 * ((seed * 37 + k * 11) % 7) / 6)
            pts.append((a + r * math.cos(t), b + r * math.sin(t)))
        c.poly(I("dust", sh), pts)
    if not c.fast:
        for a, b in ((-0.5, -0.5), (0.5, 0.1), (-0.05, 0.5), (0.9, 0.2), (-0.9, -0.05), (0.42, -0.62),
                     (-0.80, 0.36), (0.02, -0.02)):
            c.dot(I("dust", 4), a, b)


def k_shattered(c):
    """SHATTERED PLANET: wedges of a planet drifting apart round its glowing
    core, shaded by the light; debris."""
    n = 16
    wedges = [(0, 5, 0.16), (5, 9, 0.22), (9, 13, 0.14), (13, 16, 0.20)]
    if c.fast:
        wedges = [(0, 6, 0.16), (6, 11, 0.20), (11, 16, 0.18)]
    lang = math.atan2(-c.night[1], -c.night[0]) - c.th     # the light, local
    c.disc(I("glow", 5), 0, 0, 0.30)
    for k0, k1, d in wedges:
        mid = 2 * math.pi * (k0 + k1) / 2 / n
        ox, oy = d * math.cos(mid), d * math.sin(mid)
        lit = math.cos(mid - lang)
        sh = I("steel", 6) if lit > 0.4 else I("steel", 3) if lit > -0.3 else I("night", 4)
        pts = [(ox, oy)] + [(ox + 0.78 * math.cos(2 * math.pi * k / n), oy + 0.78 * math.sin(2 * math.pi * k / n))
                            for k in range(k0, k1 + 1)]
        c.poly(sh, pts)
    if not c.fast:
        for a, b in ((1.0, 0.1), (-0.15, 1.0), (-1.0, -0.3), (0.4, -0.98), (0.98, -0.5), (-0.7, 0.8)):
            c.dot(I("dust", 5), a, b)


def k_remnant(c):
    """SUPERNOVA REMNANT: a lopsided shell (a disc and its offset black
    hole), filaments, the neutron star."""
    c.disc(I("red", 1), 0, 0, 1.0)
    c.disc(I("night", 0), 0.12, 0.06, 0.74)
    if not c.fast:
        c.line(I("red", 5), -0.70, -0.55, -0.25, -0.15)
        c.line(I("red", 5), 0.55, -0.70, 0.30, -0.25)
        c.line(I("glow", 1), 0.45, 0.68, 0.15, 0.30)
        c.line(I("glow", 1), -0.82, 0.30, -0.40, 0.10)
    c.dot(I("beam", 7), 0.06, 0.02)
    c.dot(I("beam", 7), 0.07, 0.02)


def k_hulk(c):
    """DERELICT HULK: a broken-backed capital ship drifting, a few windows
    still lit."""
    hull, top = I("steel", 2), I("hull", 4)
    c.poly(hull, [(-1.0, -0.12), (-1.0, 0.16), (0.10, 0.18), (0.24, 0.02), (0.14, -0.12)])
    c.poly(I("dark", 4), [(-0.62, -0.12), (-0.58, -0.32), (-0.36, -0.32), (-0.30, -0.12)])
    c.poly(hull, [(0.34, 0.04), (0.30, 0.20), (0.98, 0.40), (1.04, 0.30)])
    if not c.fast:
        c.poly(top, [(-1.0, -0.12), (0.14, -0.12), (0.18, -0.06), (-1.0, -0.06)])
        c.poly(I("dark", 2), [(-1.12, -0.18), (-1.12, 0.22), (-0.96, 0.20), (-0.96, -0.16)])
        for a in (-0.80, -0.62, -0.30, 0.55, 0.78):
            c.dot(I("glow", 6), a, 0.06 if a < 0 else 0.24 + (a - 0.5) * 0.25)


# block letters on a 3 x 5 grid: rectangles (x0, y0, x1, y1) in cells
FONT = {
    "E": [(0, 0, 1, 5), (1, 0, 3, 1), (1, 2, 2.5, 3), (1, 4, 3, 5)],
    "A": [(0, 0, 3, 1), (0, 1, 1, 5), (2, 1, 3, 5), (1, 2, 2, 3)],
    "T": [(0, 0, 3, 1), (1, 1, 2, 5)],
}


def k_billboard(c):
    """ORBITAL BILLBOARD: a faction's neon sign hung in space - EAT."""
    c.line(I("hull", 3), -0.55, 0.42, -0.20, 1.0)
    c.line(I("hull", 3), 0.55, 0.42, 0.20, 1.0)
    neon = I("red", 3)              # the frame: neon TUBES, lines (a filled panel and
    for e in (1.0,):                                    # a black inset were 2 x its rows)
        h0, h1 = -0.48, 0.44
        c.line(neon, -e, h0, e, h0)
        c.line(neon, e, h0, e, h1)
        c.line(neon, e, h1, -e, h1)
        c.line(neon, -e, h1, -e, h0)
    cell, x0, y0 = 0.13, -0.80, -0.30
    for i, ch in enumerate("EAT"):
        bx = x0 + i * 4 * cell + (0.05 if i else 0)
        for a0, b0, a1, b1 in FONT[ch]:
            p = (bx + a0 * cell, y0 + b0 * cell, bx + a1 * cell, y0 + b1 * cell)
            if c.fast:              # FAST: a stroke a rectangle (a line down its middle)
                if (p[2] - p[0]) >= (p[3] - p[1]):
                    m = (p[1] + p[3]) / 2
                    c.line(I("glow", 7), p[0], m, p[2], m)
                else:
                    m = (p[0] + p[2]) / 2
                    c.line(I("glow", 7), m, p[1], m, p[3])
            else:
                c.poly(I("glow", 7), [(p[0], p[1]), (p[0], p[3]), (p[2], p[3]), (p[2], p[1])])
    c.dot(I("red", 6), -0.20, 1.0)
    c.dot(I("red", 6), 0.20, 1.0)


def k_grin(c):
    """GRIN PLANET: a corporate smiley strip-mined into a yellow world."""
    c.plan(I("glow", 2), NIGHT, 0, 0, 1.0)
    feat = I("night", 0)
    if c.fast:
        c.poly(feat, [(-0.42, -0.42), (-0.42, -0.14), (-0.24, -0.14), (-0.24, -0.42)])
        c.poly(feat, [(0.24, -0.42), (0.24, -0.14), (0.42, -0.14), (0.42, -0.42)])
    else:
        c.ell(feat, -0.33, -0.28, 0.11, 0.17)
        c.ell(feat, 0.33, -0.28, 0.11, 0.17)
    c.hell(feat, 0, 0.12, 0.58, 0.44)
    if not c.fast:
        c.hell(I("glow", 2), 0, 0.12, 0.46, 0.26)


def k_dyson(c):
    """BUDGET DYSON SPHERE: a sun two-fifths wrapped in mismatched plates,
    scaffolding sticking out into nothing, one plate drifting off."""
    c.disc(I("sun", 5), 0, 0, 0.55)
    plates = [[(-0.58, -0.10), (-0.54, 0.22), (-0.26, 0.24), (-0.28, -0.08)],
              [(-0.50, -0.42), (-0.60, -0.12), (-0.28, -0.10), (-0.20, -0.40)],
              [(-0.16, -0.60), (-0.46, -0.44), (-0.18, -0.40), (0.10, -0.56)],
              [(-0.50, 0.28), (-0.38, 0.52), (-0.10, 0.54), (-0.22, 0.26)]]
    inks = [I("steel", 3), I("dark", 4), I("steel", 5), I("dark", 3)]
    for p, ink in list(zip(plates, inks))[:2 if c.fast else 4]:
        c.poly(ink, p)
    strut = I("hull", 4)
    c.line(strut, 0.10, -0.56, 0.78, -0.92)
    c.line(strut, -0.10, 0.54, 0.40, 1.0)
    if not c.fast:
        c.line(strut, 0.78, -0.92, 0.98, -0.62)     # the crane's jib
        c.line(strut, 0.98, -0.62, 0.98, -0.46)     # its hook
        c.poly(I("steel", 4), [(0.74, 0.40), (0.70, 0.60), (0.92, 0.66), (0.96, 0.46)])


# (key, name, draw, typical extent tangent, large, one-line look)
CANDS = [
    ("ringed", "RINGED GIANT", k_ringed, 700, 1024, "an orange giant behind and through a tilted grey ring"),
    ("storm", "STORM GIANT", k_storm, 520, 1024, "a yellow giant with magenta bands and a dark storm eye, half lit"),
    ("moons", "MOON SYSTEM", k_moons, 620, 1024, "a green world and two small moons, all lit from one side"),
    ("binary", "BINARY STAR", k_binary, 420, 760, "a yellow star and a red dwarf feeding it a gas stream, one flare"),
    ("pulsar", "PULSAR", k_pulsar, 520, 1024, "a white point in a cyan halo, two lighthouse beams"),
    ("blackhole", "BLACK HOLE", k_blackhole, 620, 1024, "a black shadow ringed white, an orange accretion disc across it"),
    ("comet", "COMET", k_comet, 620, 1024, "a bright head, a straight blue ion tail and a broad grey dust tail"),
    ("galaxy", "SPIRAL GALAXY", k_galaxy, 620, 1024, "a tilted violet spiral, two arms and a white core"),
    ("rocks", "ROCK FIELD", k_rocks, 620, 1024, "a patch of grey tumbling rocks on the sky"),
    ("shattered", "SHATTERED PLANET", k_shattered, 600, 1024, "planet wedges drifting apart round a glowing core"),
    ("remnant", "SUPERNOVA SHELL", k_remnant, 520, 1024, "a lopsided red shell round a dark hole, filaments, a point"),
    ("hulk", "DERELICT HULK", k_hulk, 620, 1024, "a broken-backed capital ship silhouette, windows still lit"),
    ("billboard", "ORBITAL BILLBOARD", k_billboard, 560, 1024, "a magenta neon sign in orbit that says EAT"),
    ("grin", "GRIN PLANET", k_grin, 520, 1024, "a yellow world with a corporate smiley strip-mined into it"),
    ("dyson", "BUDGET DYSON", k_dyson, 600, 1024, "a sun half-wrapped in mismatched plates, scaffold to nowhere"),
]
CAND = {k[0]: k for k in CANDS}


def render(key, ad, t=None, fast=False, theta=0.0, night=None):
    g = T.ADAPTERS[ad]
    fr = CFrame(g)
    _, _, fn, typ, _, _ = CAND[key]
    fr.n["bodies"] = 1                          # one direction projected, one box
    fn(Ctx(fr, t or typ, theta, fast, night))
    return fr


# =====================================================================
# Today's kinds (for scale and calibration): the bench's own records
# =====================================================================

def existing(kind, ad, t=None):
    g = T.ADAPTERS[ad]
    fr = CFrame(g)
    if kind == "sun":
        bd = {"kind": "sun", "dir": [0, 0, 16384], "radius": t or 170, "mat": "sun", "shade": 6}
    elif kind == "planet":
        bd = {"kind": "planet", "dir": [0, 0, 16384], "radius": t or 520, "mat": "steel", "shade": 5,
              "night": [57, 95], "nightmat": "night", "nightshade": 1}
    else:
        import rrsim
        W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]
        bd, _ = rrsim.area_packet(7, W)          # "4 NEBS": the bench's nebula ahead
    # count through the same rules as the candidates
    orig_poly = R.polygon

    def counting(f, pts, ink):
        ytop = min(p[2] for p in pts)
        ybot = max(p[2] for p in pts)
        rows = max(0, min(ybot, f.h) - max(ytop, 0))
        if rows:
            f.n["polys"] += 1
            f.n["edges"] += len(pts)
            f.n["rows"] += rows
            f.n["vd"] += len(pts)
        orig_poly(f, pts, ink)
    R.polygon = counting
    fr.n["bodies"] = len(bd["blobs"][:6]) if kind == "nebula" else 1
    try:
        R.draw_backdrop(fr, bd, g)
        if kind == "sun":
            dg = R.disc_geom(bd, g)
            n = 4 * dg[2] + 4 * dg[3]
            fr.n["lpx"] += n
            fr.n["pieces"] += -(-n // 16)
    finally:
        R.polygon = orig_poly
    return fr


# =====================================================================
# Calibration: Crow, Cbyte per adapter from the planet and the nebula
# =====================================================================

def _fixed(n):
    return (C_EDGE * n["edges"] + C_POLY * n["polys"] + C_VT * n["vt"] + C_VD * n["vd"]
            + C_BYTE * n["bytes"] + C_LPX * n["lpx"] + C_PIECE * n["pieces"])


def calibrate(verbose=False):
    """Two unknowns an adapter, Crow (a row) and Cbody (a separately PLACED
    body: its direction projected, its box, its set-up - the planet has one,
    the bench nebula four), solved so that the planet and the nebula meet
    6.5's worst-10% raster exactly."""
    coef = {}
    for ad in ADS:
        p, nb = existing("planet", ad).n, existing("nebula", ad).n
        yp = MEASURED[ad]["planet"][1] * 1000 - _fixed(p)
        yn = MEASURED[ad]["nebula"][1] * 1000 - _fixed(nb)
        det = p["rows"] * nb["bodies"] - nb["rows"] * p["bodies"]
        crow = (yp * nb["bodies"] - yn * p["bodies"]) / det
        cbody = (p["rows"] * yn - nb["rows"] * yp) / det
        coef[ad] = (crow, cbody)
        if verbose:
            print("%-9s planet %s\n          nebula %s" % (ad, p, nb))
            print("          -> Crow %.0f cycles a row, Cbody %.0f a placed body" % (crow, cbody))
    return coef


COEF = calibrate()


def costs_table():
    """-> {key: {ad: (full_typ, fast_typ, full_big, fast_big)}} in k-cycles"""
    out = {}
    for key, _, _, typ, big, _ in CANDS:
        out[key] = {}
        for ad in ADS:
            v = []
            for t in (typ, big):
                for fast in (False, True):
                    v.append(cost(render(key, ad, t, fast).n, ad) / 1000.0)
            out[key][ad] = (v[0], v[1], v[2], v[3])
    return out


def print_costs():
    ref = {}
    print("predicted backdrop raster, thousands of cycles, the whole body in view")
    print("(calibrated to REGULUS-SPEC 6.5's WORST-10%% column; x%.2f for a bench mean)"
          % MEAN_FACTOR)
    print("%-18s" % "today" + "".join("%26s" % AD_NAME[a] for a in ADS))
    for k, t in (("sun", 170), ("sun", 300), ("planet", 520), ("planet", 1024), ("nebula", None)):
        row = []
        for ad in ADS:
            c = cost(existing(k, ad, t).n, ad) / 1000.0
            ref[(k, ad, t)] = c
            m = MEASURED[ad].get(k)
            row.append("%7.1f%s" % (c, (" (meas %5.1f)" % m[1]) if m and t in (None, 520) else " " * 13))
        print("%-18s" % ("%s %s" % (k, t or "bench")) + "".join("%26s" % r for r in row))
    print()
    print("%-18s" % "candidate" + "".join("%26s" % ("%s full/fast typ | big" % a[:4]) for a in ADS))
    tab = costs_table()
    for key, name, _, typ, big, _ in CANDS:
        cells = []
        for ad in ADS:
            v = tab[key][ad]
            neb = ref[("nebula", ad, None)]
            flag = "!" if v[0] > neb else " "
            cells.append("%5.0f/%-5.0f|%5.0f/%-5.0f%s" % (v[0], v[1], v[2], v[3], flag))
        print("%-18s" % name + "".join("%26s" % c for c in cells))
    print("\n! = FULL at its typical size costs more than today's nebula on that adapter")
    return tab, ref


MEAN_FACTOR = round(sum(MEASURED[a][k][0] / MEASURED[a][k][1] for a in ADS for k in ("planet", "nebula")) / 6, 2)


# =====================================================================
# Contact sheets (PIL for compositing and labels)
# =====================================================================

CELL = {"herc": (288, 176, 2, 3), "cga": (160, 112, 4, 5), "planar16": (160, 112, 4, 5)}


def frame_img(fr, crop=None, scale=None):
    from PIL import Image
    g = fr.g
    cw, ch, sx, sy = CELL[g["name"]]
    if scale:
        sx, sy = scale
    if crop is None:
        crop = ((fr.w - cw) // 2, (fr.h - ch) // 2, cw, ch)
    x0, y0, w, h = crop
    im = Image.new("RGB", (w, h), (40, 40, 48))
    px = im.load()
    for y in range(h):
        for x in range(w):
            X, Y = x0 + x, y0 + y
            if 0 <= X < fr.w and 0 <= Y < fr.h:
                px[x, y] = fr.rgb(X, Y)
            # outside the view: the sheet's grey
    return im.resize((w * sx, h * sy), Image.NEAREST)


def _grid(cells, cols, labels, title, out):
    from PIL import Image, ImageDraw
    gap, lab = 8, 16
    W = max(c.size[0] for c in cells)
    H = max(c.size[1] for c in cells)
    rows = -(-len(cells) // cols)
    sheet = Image.new("RGB", (gap + cols * (W + gap), 28 + rows * (H + lab + gap) + gap), (24, 24, 30))
    d = ImageDraw.Draw(sheet)
    d.text((gap, 8), title, fill=(255, 255, 255))
    for i, (im, l) in enumerate(zip(cells, labels)):
        x = gap + (i % cols) * (W + gap)
        y = 28 + (i // cols) * (H + lab + gap)
        d.text((x, y + 2), l, fill=(230, 230, 160))
        sheet.paste(im, (x, y + lab))
    sheet.save(out)
    print("wrote", out)


def stars(fr, seed=7, n=26):
    """a few dust stars outside the middle (dust is never plotted in the
    backdrop's box; these are context only, not counted)"""
    s = seed
    for _ in range(n):
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        x = s % fr.w
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        y = s % fr.h
        if abs(x - fr.w // 2) > fr.w * 0.42 or abs(y - fr.h // 2) > fr.h * 0.42:
            fr.dot(x, y, I("dust", 6), record=False)


def sheets(out):
    os.makedirs(out, exist_ok=True)
    tab, ref = print_costs()
    # one sheet a candidate: rows the adapters; columns planet (scale),
    # typical FULL, FAST, FULL rolled 40 degrees, large FULL, FAST
    for key, name, _, typ, big, look in CANDS:
        cells, labels = [], []
        for ad in ADS:
            cols = [(existing("planet", ad), "today's planet 520 (%s)" % AD_NAME[ad])]
            for t, fast, th, lab in ((typ, False, 0.0, "FULL %d" % typ), (typ, True, 0.0, "FAST %d" % typ),
                                     (typ, False, 0.7, "FULL %d rolled 40" % typ),
                                     (big, False, 0.0, "FULL %d" % big), (big, True, 0.0, "FAST %d" % big)):
                fr = render(key, ad, t, fast, th)
                k = cost(fr.n, ad) / 1000.0
                cols.append((fr, "%s  ~%.0fk" % (lab, k)))
            for fr, l in cols:
                stars(fr)
                cells.append(frame_img(fr))
                labels.append(l)
        # the cells of one adapter share a size; rows differ: pad per row
        _grid(_pad(cells, 6), 6, labels,
              "%s - %s   (cost: predicted raster, k cycles, whole body in view)" % (name, look),
              os.path.join(out, "cand_%s.png" % key))
    # overview per adapter: today's three, then every candidate FULL and FAST
    for ad in ADS:
        cells, labels = [], []
        for k, t, l in (("sun", 170, "today: SUN 170"), ("planet", 520, "today: PLANET 520"),
                        ("nebula", None, "today: NEBULA (bench)")):
            fr = existing(k, ad, t)
            cells.append(frame_img(fr))
            labels.append("%s ~%.0fk" % (l, cost(fr.n, ad) / 1000.0))
        cells.append(frame_img(existing("sun", ad, 300)))
        labels.append("today: SUN 300 (destination)")
        for key, name, _, typ, big, _ in CANDS:
            for fast in (False, True):
                fr = render(key, ad, typ, fast)
                cells.append(frame_img(fr))
                labels.append("%s %s ~%.0fk" % (name, "FAST" if fast else "FULL", cost(fr.n, ad) / 1000.0))
        _grid(cells, 6, labels, "Regulus backdrop candidates - %s, typical size, FULL and FAST" % AD_NAME[ad],
              os.path.join(out, "overview_%s.png" % ad))
        # the real frame: four candidates in the whole view (scale against the view)
        cells, labels = [], []
        for key in ("ringed", "blackhole", "comet", "billboard"):
            fr = render(key, ad)
            stars(fr, n=60)
            cw, ch, sx, sy = CELL[ad]
            cells.append(frame_img(fr, (0, 0, fr.w, fr.h), (2, 3) if ad == "herc" else (4, 5)))
            labels.append("%s in the whole view" % CAND[key][1])
        _grid(cells, 2, labels, "%s: the whole view (%dx%d), typical size" % (AD_NAME[ad], T.ADAPTERS[ad]["w"],
                                                                             T.ADAPTERS[ad]["h"]),
              os.path.join(out, "view_%s.png" % ad))


def _pad(cells, cols):
    from PIL import Image
    out = []
    for r in range(0, len(cells), cols):
        row = cells[r:r + cols]
        h = max(c.size[1] for c in row)
        w = max(c.size[0] for c in row)
        for c in row:
            if c.size != (w, h):
                n = Image.new("RGB", (w, h), (24, 24, 30))
                n.paste(c, (0, 0))
                c = n
            out.append(c)
    return out


def selfcheck():
    # every candidate draws something on every adapter, FULL and FAST, at
    # both sizes and rolled, deterministically; FAST never costs more
    for key, name, _, typ, big, _ in CANDS:
        for ad in ADS:
            for t in (typ, big):
                for th in (0.0, 0.7, 2.5):
                    a = render(key, ad, t, False, th)
                    b = render(key, ad, t, False, th)
                    assert a.buf == b.buf, key
                    assert R.bbox(a) is not None, (key, ad, t)
                    f = render(key, ad, t, True, th)
                    assert R.bbox(f) is not None, (key, ad, t, "fast")
                    assert cost(f.n, ad) <= cost(a.n, ad) * 1.001, (key, ad, t, th)
    for ad in ADS:
        for k in ("planet", "nebula"):
            c = cost(existing(k, ad).n, ad) / 1000.0
            assert abs(c - MEASURED[ad][k][1]) < 0.5, (ad, k, c)
        assert 200 < COEF[ad][0] < 900 and COEF[ad][1] > 0, (ad, COEF[ad])
    print("rrbackdrops selfcheck: OK (%d candidates x %d adapters)" % (len(CANDS), len(ADS)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=("sheets", "costs", "calib"))
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    elif a.cmd == "calib":
        calibrate(True)
    elif a.cmd == "costs":
        print_costs()
    elif a.cmd == "sheets":
        sheets(a.out)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
