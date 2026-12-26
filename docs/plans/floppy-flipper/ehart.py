#!/usr/bin/env python3
"""Event Horizon's first concept art, computed: the table plate and its reductions.

A PLANNING file, not an asset pipeline. It paints the table from the positions
in ehlayout.py with numpy and Pillow alone - no image service, fixed seeds, the
same bytes every run - so the picture and the layout cannot disagree:

    python3 docs/plans/floppy-flipper/ehart.py                  # glass: every file below
    python3 docs/plans/floppy-flipper/ehart.py --layout edge    # art/eh-vga-edge.png only
    python3 docs/plans/floppy-flipper/ehart.py --scratch DIR    # also dump the master and crops
    python3 docs/plans/floppy-flipper/ehart.py --cga 1h         # cyan/magenta/white instead of
                                                                # the default cyan/red/white

HOW THE PICTURE IS MADE
  master   640 x 1200 RGB, twice the VGA table, the same 1.2-tall pixel. Shapes
           are signed-distance fields in TRUE units (x in world pixels, y in
           world lines * 1.2), so a circle is round on the glass.
  VGA      the master halved to 320 x 600 and matched to the 64 TABLE colours
           (hand-made ramps, one per material) with a narrow ordered dither:
           flat bands, patterned only where two bands meet. Lamp, cycle and
           display pixels are not matched at all - they are LABELS, painted at
           world resolution with a palette index of their own.
  CGA      per pixel: the material of its table colour picks a pinned colour
           run and pattern, its luminance picks the level (the plan, 9.4).
  Hercules 640 x 936 from the master (1.56 lines a world line keeps round
           things round on a 720x348 tube), ordered dither by luminance with
           the walls forced to solid white inside a black line.
  On both small cards three things are AUTHORED, never dithered: a lamp is two
  flat poses (a HORIZON target a flat card with a solid letter), a display dot's
  shade is a fixed dot pattern or a dot size, and text meant to be read is
  solid ink in a black surround. The deck's stencilled labels are left off.

THE DISPLAYS' DOT GRID is a layout parameter, 64 x 24 by default (ehlayout: display_dots,
dot_lines, dot_gap; ehlayout.check holds a glass display to 8-pixel x):
    python3 docs/plans/floppy-flipper/ehart.py --dots 64x24     # art/eh-views-64x24.png
    ... --dots 64x32 --dot-lines 1 [--dot-gap 1]                # wide dots, or a dark line a row

THE PALETTE (the plan, 9.2)
    0-63   table art            64-79  the ball (not used here)
   80-95   display shades       96-    lamps, two each (core, halo), then the
                                        six colour cycles; art/PALETTE.md lists
                                        what this run allocated.
  A lamp's pixels carry that lamp's two indices and nothing else does, so the
  game lights it by writing two colours. A cycle's pixels are laid so that
  ROTATING its run of colours moves the thing: the disk's index is the phase
  along a three-armed spiral, a chase's is its position along the string.

FILES (under art/, glass layout unless named)
  eh-vga.png        320x600 indexed, lamps in an attract state, cycles at phase 0,
                    flippers and moon drawn in (they are sprites in the game)
  eh-cga-plate.png, eh-herc-plate.png   the two reductions of that plate (no sprites, blank
                    displays): what an engine scrolls under its own flipper, moon and ball sprites
  eh-vga-plate.png  the same without sprites and with blank displays: the plate
  eh-cover-vga.png, eh-cover-cga.png, eh-cover-herc.png, eh-cover.json   THE COVER LAYER: a bit a pixel
                    of each plate, set where a ball ON THE FLOOR is drawn UNDER what is painted there -
                    the ramp's rails, hoops and wires (Canvas.over, cover_layers(); sim/ffcover.py
                    trims, checks and writes it, at the end of this run)
  eh-vga-true.png   eh-vga.png as a 4:3 tube shows it (x3 by x3.6)
  eh-views.png      the camera framings side by side at true aspect
  eh-display-options.png   the lower display under five dot grids, with a ball for scale
  eh-views-64x24.png       the framings with 64x24 displays (16 lines a display given back)
  eh-cga.png, eh-cga-views.png, eh-herc.png, eh-herc-views.png   the reductions
  eh-cycle.gif      the HOLE framing with the palette cycles running
  eh-vga-edge.png   the edge layout's 320x600
  PALETTE.md        the allocation and the compressed sizes, written by this run
"""
import argparse
import copy
import math
import os
import sys
import zlib

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ehlayout import ASPECT, H, LAYOUTS, VIEW, W, check  # noqa: E402

S = 2                                   # master pixels per world pixel
MW, MH = W * S, H * S
DX, DY = 1.0 / S, ASPECT / S            # a master pixel, in true units
SEED = 8088

# ---------------------------------------------------------------- palette --
# The 64 table colours, as ramps: one material each, dark to light. The CGA
# reduction is pinned per ramp (CGA_RUNS below), so a colour's material is its
# ramp and nothing has to be guessed from hue.
RAMPS = [
    ("black",  [(0, 0, 0)]),
    ("space",  [(3, 3, 14), (7, 7, 26), (12, 11, 40), (20, 16, 58), (32, 24, 80), (48, 36, 106)]),
    ("teal",   [(4, 22, 34), (6, 38, 54), (10, 58, 74), (22, 86, 98), (46, 122, 130)]),
    ("magenta", [(26, 8, 38), (46, 12, 58), (72, 20, 82), (104, 34, 106), (144, 60, 138)]),
    ("hull",   [(9, 12, 22), (14, 19, 32), (20, 27, 44), (27, 36, 56), (36, 47, 71),
                (47, 60, 88), (60, 76, 106), (78, 96, 128)]),
    ("wall",   [(34, 42, 62), (66, 80, 108), (100, 116, 148), (136, 152, 184),
                (172, 188, 216), (210, 222, 242), (255, 255, 255)]),
    ("warm",   [(36, 6, 4), (78, 16, 4), (128, 36, 4), (186, 70, 8), (232, 118, 16),
                (255, 180, 52), (255, 236, 150)]),
    ("red",    [(60, 8, 16), (118, 16, 28), (184, 30, 40), (244, 70, 62)]),
    ("cyan",   [(0, 56, 80), (0, 104, 136), (36, 168, 200), (136, 230, 255)]),
    ("violet", [(38, 22, 84), (68, 42, 140), (108, 72, 200), (166, 134, 255)]),
    ("brass",  [(56, 42, 12), (108, 82, 24), (168, 132, 44), (230, 198, 96)]),
    ("grey",   [(38, 38, 42), (84, 84, 90), (136, 136, 142), (192, 192, 196)]),
    ("green",  [(10, 70, 40), (40, 150, 80)]),
]


def dac(c):
    """Snap an 8-bit colour to what a VGA DAC's six bits a gun can show."""
    return tuple(int(round(round(v / 255.0 * 63) * 255 / 63.0)) for v in c)


TABLE = []                              # index -> rgb
GROUP = []                              # index -> ramp name
R = {}                                  # ramp name -> float array (n, 3), 0..1
RAMP0 = {}                              # ramp name -> its first index
for _n, _cols in RAMPS:
    _cols = [dac(c) for c in _cols]
    RAMP0[_n] = len(TABLE)
    R[_n] = np.array(_cols, np.float32) / 255.0
    for _c in _cols:
        TABLE.append(_c)
        GROUP.append(_n)
N_TABLE = len(TABLE)
assert N_TABLE <= 64, N_TABLE
BALL0, LED0, LAMP0 = 64, 80, 96


def rc(name, t):
    """A ramp's colour at t in 0..1 (array or number), linear between its entries."""
    r = R[name]
    t = np.clip(np.asarray(t, np.float32), 0, 1) * (len(r) - 1)
    i = np.minimum(t.astype(np.int32), len(r) - 2) if len(r) > 1 else np.zeros_like(t, np.int32)
    f = (t - i)[..., None]
    return r[i] * (1 - f) + r[np.minimum(i + 1, len(r) - 1)] * f


def col(name, i):
    return R[name][i]


def tidx(name, i):
    return RAMP0[name] + i


# ------------------------------------------------------------------ grids --
GX = ((np.arange(MW) + 0.5) / S).astype(np.float32)
GY = ((np.arange(MH) + 0.5) / S * ASPECT).astype(np.float32)
XM, YM = np.meshgrid(GX, GY)                                    # master, true units
XW, YW = np.meshgrid((np.arange(W) + 0.5).astype(np.float32),
                     ((np.arange(H) + 0.5) * ASPECT).astype(np.float32))
FULL = (slice(0, MH), slice(0, MW))
BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16
BAYER8 = np.zeros((8, 8), np.float32)
for _y in range(8):
    for _x in range(8):
        _v = 0
        for _b in range(3):
            _xb, _yb = (_x >> _b) & 1, (_y >> _b) & 1
            _v |= ((_xb ^ _yb) << (2 * (2 - _b) + 1)) | (_yb << (2 * (2 - _b)))
        BAYER8[_y, _x] = (_v + 0.5) / 64


def T(p):
    """A layout point (world pixels, world lines) in true units."""
    return (float(p[0]), float(p[1]) * ASPECT)


def mwin(x0, y0, x1, y1):
    """A master window for a world rectangle (y in lines), on even pixels."""
    i0, i1 = max(0, int(math.floor(x0)) * S), min(MW, int(math.ceil(x1)) * S)
    j0, j1 = max(0, int(math.floor(y0)) * S), min(MH, int(math.ceil(y1)) * S)
    return (slice(j0, max(j0, j1)), slice(i0, max(i0, i1)))


def wwin(x0, y0, x1, y1):
    i0, i1 = max(0, int(math.floor(x0))), min(W, int(math.ceil(x1)))
    j0, j1 = max(0, int(math.floor(y0))), min(H, int(math.ceil(y1)))
    return (slice(j0, max(j0, j1)), slice(i0, max(i0, i1)))


def bwin(pts, pad, grid="m"):
    """The window round some layout points, padded by `pad` true units."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    f = mwin if grid == "m" else wwin
    return f(min(xs) - pad, min(ys) - pad / ASPECT, max(xs) + pad, max(ys) + pad / ASPECT)


def aa(d):
    """Coverage of a master pixel by the inside (d < 0) of a distance field."""
    return np.clip(0.5 - d / 0.55, 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ----------------------------------------------- distance fields (true) ---
def sd_circle(X, Y, c, r):
    return np.hypot(X - c[0], Y - c[1]) - r


def sd_seg(X, Y, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1)
    return np.hypot(X - (a[0] + t * vx), Y - (a[1] + t * vy))


def sd_pline(X, Y, pts):
    d = sd_seg(X, Y, pts[0], pts[1])
    for a, b in zip(pts[1:], pts[2:]):
        d = np.minimum(d, sd_seg(X, Y, a, b))
    return d


def pline_st(X, Y, pts):
    """Distance to a polyline, and the arc length of the nearest point on it."""
    best = np.full(X.shape, 1e9, np.float32)
    s = np.zeros(X.shape, np.float32)
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        vx, vy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(vx, vy)
        t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(ln * ln, 1e-9), 0, 1)
        d = np.hypot(X - (a[0] + t * vx), Y - (a[1] + t * vy))
        m = d < best
        best = np.where(m, d, best)
        s = np.where(m, acc + t * ln, s)
        acc += ln
    return best, s


def sd_box(X, Y, x0, y0, x1, y1):
    qx = np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2
    qy = np.abs(Y - (y0 + y1) / 2) - (y1 - y0) / 2
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)


def sd_poly(X, Y, pts):
    d = sd_pline(X, Y, list(pts) + [pts[0]])
    inside = np.zeros(X.shape, bool)
    for a, b in zip(pts, list(pts[1:]) + [pts[0]]):
        if a[1] == b[1]:
            continue
        c = ((a[1] > Y) != (b[1] > Y)) & (X < (b[0] - a[0]) * (Y - a[1]) / (b[1] - a[1]) + a[0])
        inside ^= c
    return np.where(inside, -d, d)


# A slingshot's starburst: its core's radius, its rays' reach (true units), and how far inside the
# triangle's outline a starburst pixel must lie. The rubber band is painted from 2 outside the outline
# to 0.6 inside it, with a dark line under its inner edge; STAR_CLEAR keeps a pixel of the plastic's
# floor between that band and the nearest pixel of the starburst (props.py asserts it on the plate).
STAR_CORE, STAR_RAY, STAR_CLEAR = 3.2, 7.5, 2.9


def sling_star(tri):
    """Where a slingshot's starburst sits: the triangle's INCENTRE, in true units - the point
    farthest from all three bands. (It sat on the centroid, 7.1 from the long face with rays 9
    long, so its rays lay over the rubber.)"""
    p = [T(q) for q in tri]
    w = [math.hypot(p[(i + 1) % 3][0] - p[(i + 2) % 3][0], p[(i + 1) % 3][1] - p[(i + 2) % 3][1]) for i in range(3)]
    return (sum(w[i] * p[i][0] for i in range(3)) / sum(w), sum(w[i] * p[i][1] for i in range(3)) / sum(w))


def star_mask(X, Y, tri, core=STAR_CORE, ray=0.75, reach=STAR_RAY):
    """The starburst's pixels on a grid of true coordinates, and each one's distance from its centre."""
    gcx, gcy = sling_star(tri)
    rr = np.hypot(X - gcx, Y - gcy)
    off = np.abs(np.mod(np.arctan2(Y - gcy, X - gcx) + math.pi / 8, math.pi / 4) - math.pi / 8) * rr
    m = ((rr < core) | ((off < ray) & (rr < reach))) & (sd_poly(X, Y, [T(q) for q in tri]) < -STAR_CLEAR)
    return m, rr


def sd_ell(X, Y, c, a, b):
    """An ellipse's distance field, to first order: exact at the edge."""
    px, py = (X - c[0]) / a, (Y - c[1]) / b
    f = np.sqrt(px * px + py * py) + 1e-6
    g = np.sqrt((px / a) ** 2 + (py / b) ** 2) / f + 1e-9
    return (f - 1) / g


# ------------------------------------------- shapes the collision shares --
# sim/ehcollide.py builds the collision layer from these SAME functions, so
# that the picture and what the ball bounces off cannot drift apart.
def fillet(pts, radius, n=6):
    """Round a true-space polyline's corners (a quadratic curve through each,
    `radius` at most, less where a leg is short). Returns the points and, for
    each corner of `pts`, the index of the rounded corner's middle point."""
    out = [pts[0]]
    mids = [0]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        ux, uy = a[0] - b[0], a[1] - b[1]
        vx, vy = c[0] - b[0], c[1] - b[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        half = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy))) / 2
        if half > math.radians(88):
            mids.append(len(out))
            out.append(b)
            continue
        t = min(radius / math.tan(half), 0.45 * lu, 0.45 * lv)
        p0 = (b[0] + ux * t, b[1] + uy * t)
        p1 = (b[0] + vx * t, b[1] + vy * t)
        mids.append(len(out) + n // 2)
        for k in range(n + 1):
            q = k / n
            out.append(((1 - q) ** 2 * p0[0] + 2 * q * (1 - q) * b[0] + q * q * p1[0],
                        (1 - q) ** 2 * p0[1] + 2 * q * (1 - q) * b[1] + q * q * p1[1]))
    mids.append(len(out))
    out.append(pts[-1])
    return out, mids


def ramp_line(L):
    """The ramp's centre line, true units, corners rounded: (solid, wire)."""
    pts = [T(p) for p in L["ramp"]]
    rad = L.get("ramp_fillet", 0)
    if not rad:
        return pts[:L["ramp_wire"] + 1], pts[L["ramp_wire"]:]
    fp, mids = fillet(pts, rad)
    k = mids[L["ramp_wire"]]
    return fp[:k + 1], fp[k:]


def ramp_mouth(L):
    """The mouth's frame: its point, the unit vector up the ramp, the unit
    vector across it (toward the right-hand rail), and (left, right, the left
    guide's length, the right guide's length)."""
    solid, _ = ramp_line(L)
    e0 = solid[0]
    ln = math.hypot(solid[1][0] - e0[0], solid[1][1] - e0[1])
    d = ((solid[1][0] - e0[0]) / ln, (solid[1][1] - e0[1]) / ln)
    m = tuple(L.get("ramp_mouth", (0.0, 0.0, 0.0)))
    return e0, d, (-d[1], d[0]), (m if len(m) == 4 else m + (m[2],))


def pline_stn(X, Y, pts):
    """pline_st with a side: the distance to a polyline, the arc length of the
    nearest point on it, and +1 or -1 - which side of it (X, Y) lies on, +1 the
    right-hand side of someone walking it from its first point (y is DOWN)."""
    best = np.full(X.shape, 1e9, np.float32)
    s = np.zeros(X.shape, np.float32)
    side = np.ones(X.shape, np.float32)
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        vx, vy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(vx, vy)
        t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(ln * ln, 1e-9), 0, 1)
        d = np.hypot(X - (a[0] + t * vx), Y - (a[1] + t * vy))
        m = d < best
        best = np.where(m, d, best)
        s = np.where(m, acc + t * ln, s)
        side = np.where(m, np.where(-(X - a[0]) * vy + (Y - a[1]) * vx >= 0, 1.0, -1.0), side)
        acc += ln
    return best, s, side


PLUNGER_TRAVEL = 16                      # lines the plunger's cap is drawn back at a full pull (sim/props.py)
RAMP_BACK = 60.0                         # the ramp's frame runs this far out of the mouth, along the first leg


def ramp_frame(L, X, Y):
    """THE RAMP'S OWN COORDINATES over its solid part: s, how far along its
    centre line from the mouth (negative before the mouth, on the first leg's
    line), and t, how far off that line (+ toward the right-hand rail). The
    mouth's funnel is laid out in these, so a guide follows the ramp round
    its bends and ends ON the rail it turns into."""
    solid, _ = ramp_line(L)
    e0, d, _, _ = ramp_mouth(L)
    back = (e0[0] - d[0] * RAMP_BACK, e0[1] - d[1] * RAMP_BACK)
    dist, s, side = pline_stn(X, Y, [back] + list(solid))
    return s - RAMP_BACK, dist * side


def mouth_open(L, s, t):
    """How much of its flare a funnel guide still has at s, on t's side: 1 at
    the mouth (and before it), 0 from that guide's length on."""
    _, _, _, (m_l, m_r, len_l, len_r) = ramp_mouth(L)
    ln = np.where(t >= 0, len_r, len_l)
    p_l, p_r = L.get("ramp_flare", (1.0, 1.0))
    return np.where(ln > 0, np.clip((ln - s) / np.maximum(ln, 1e-6), 0, 1) ** np.where(t >= 0, p_r, p_l), 0.0)


RAIL_RUN = 30.0                          # a rail's line runs this far out of the mouth, beside the first leg
RAMP_LIFT = 16.0                         # a rail's first units from the mouth stand ON THE DECK (the cover layer)
RAMP_LAND = 16.0                         # ... and so do the wire's last units, where it sets the ball down
RAIL_MERGE = 16.0                        # two bends of a rail's line closer than this are one bend
RAIL_DENT_T = 5.0                        # the most a bend that points AWAY from the channel is rounded by


def _meet(p, q, a, b):
    """Where the line through p and q meets the line through a and b (q if they are parallel)."""
    ux, uy, vx, vy = q[0] - p[0], q[1] - p[1], b[0] - a[0], b[1] - a[1]
    den = ux * vy - uy * vx
    if abs(den) < 1e-6 * (math.hypot(ux, uy) * math.hypot(vx, vy) + 1e-9):
        return q
    k = ((a[0] - p[0]) * vy - (a[1] - p[1]) * vx) / den
    return (p[0] + ux * k, p[1] + uy * k)


def _turn(a, b, c):
    """The turn at b on the way a -> b -> c: its sine (+ to the RIGHT on the screen, y being down)."""
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]
    return (ux * vy - uy * vx) / (math.hypot(ux, uy) * math.hypot(vx, vy) + 1e-12)


def ramp_rail_lines(L):
    """THE MOUTH'S TWO RAILS AS CURVES: (left, right, s_hand), or None for a ramp
    with no funnel. Each is ONE smooth line of true points, from RAIL_RUN units
    out of the mouth (beside the first leg), by the mouth's post, up the funnel
    guide and on along the ramp's own rail to a little past s_hand - the place,
    half way along the first straight leg after both guides have closed, where
    the ramp's rails are simply its centre line moved rw to each side again.

    A rail's line starts as the polygon the layout asks for - on each leg of the
    ramp a straight piece that stands off the centre line by rw + the flare still
    open there, each piece run on to meet the next - and is then made a curve:
      1  two bends closer than RAIL_MERGE that turn the same way become one;
      2  a bend that points INTO the channel between bends that turn the other
         way is taken out (the right-hand rail leaned in over the ramp's first
         bend and jogged back out where its guide closed: a wiggle);
      3  every bend left is rounded, a parabola over 0.45 of the shorter leg
         beside it (RAIL_DENT_T at most where the bend points away from the
         channel, so that rounding it cannot pinch the channel).
    The bend at the mouth's post stays a corner: the post stands on it.

    (Until the sixth pass a rail was a level line of ramp_frame's t, and that
    frame is the NEAREST point of the centre line: inside each bend of the ramp
    it jumps, so the left rail stepped sideways there as well as turning.)"""
    m_l, m_r, len_l, len_r = ramp_mouth(L)[3]
    if max(len_l, len_r) <= 0:
        return None
    rw = float(L.get("ramp_w", 9.2))
    pts = [T(p) for p in L["ramp"][:L["ramp_wire"] + 1]]
    legs, acc = [], 0.0
    for a, b in zip(pts, pts[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        legs.append((a, ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln), acc, ln))
        acc += ln
    jh = next((j for j, lg in enumerate(legs) if lg[2] >= max(len_l, len_r)), len(legs) - 1)
    s_hand = legs[jh][2] + legs[jh][3] / 2
    s_end = min(s_hand + 12.0, legs[jh][2] + legs[jh][3] - 2.0)
    out = []
    for sg, m, glen in ((-1.0, m_l, len_l), (1.0, m_r, len_r)):
        def at(j, s_):
            a, u, s0, _ = legs[j]
            h = rw + (m + 8.8 - rw) * (min(1.0, max(0.0, (glen - s_) / glen)) if glen > 0 else 0.0)
            return (a[0] + u[0] * (s_ - s0) - u[1] * sg * h, a[1] + u[1] * (s_ - s0) + u[0] * sg * h)

        post = at(0, 0.0)
        u0 = legs[0][1]
        pieces = [((post[0] - u0[0] * RAIL_RUN, post[1] - u0[1] * RAIL_RUN), post)]
        for j in range(jh + 1):
            s0, s1 = legs[j][2], (s_end if j == jh else legs[j][2] + legs[j][3])
            cuts = [s0] + ([glen] if s0 < glen < s1 else []) + [s1]
            pieces += [(at(j, a_), at(j, b_)) for a_, b_ in zip(cuts, cuts[1:])]
        v = [pieces[0][0]] + [_meet(p[0], p[1], q[0], q[1]) for p, q in zip(pieces, pieces[1:])] + [pieces[-1][1]]
        v[1] = post                                      # (index 1 is the post, and stays a corner)
        i = 2
        while i + 1 < len(v) - 1:                        # 1: two close bends the same way are one
            if math.hypot(v[i + 1][0] - v[i][0], v[i + 1][1] - v[i][1]) < RAIL_MERGE and \
                    _turn(v[i - 1], v[i], v[i + 1]) * _turn(v[i], v[i + 1], v[i + 2]) > 0:
                v[i:i + 2] = [_meet(v[i - 1], v[i], v[i + 1], v[i + 2])]
            else:
                i += 1
        i = 2
        while i < len(v) - 1:                            # 2: no wiggle, and no bend of under half a degree
            tn = _turn(v[i - 1], v[i], v[i + 1])
            prev = _turn(v[i - 2], v[i - 1], v[i]) if i > 2 else 0.0
            nxt = _turn(v[i], v[i + 1], v[i + 2]) if i + 2 < len(v) else 0.0
            if abs(tn) < 0.0087 or (tn * sg > 0 and tn * prev <= 0 and tn * nxt <= 0 and (prev or nxt)):
                del v[i]
                i = 2
            else:
                i += 1
        line = [v[0], v[1]]
        for i in range(2, len(v) - 1):                   # 3: round what is left
            a, b, c = v[i - 1], v[i], v[i + 1]
            la, lc = math.hypot(a[0] - b[0], a[1] - b[1]), math.hypot(c[0] - b[0], c[1] - b[1])
            t = 0.45 * min(la, lc)
            if _turn(a, b, c) * sg < 0:
                t = min(t, RAIL_DENT_T)
            p0 = (b[0] + (a[0] - b[0]) * t / la, b[1] + (a[1] - b[1]) * t / la)
            p1 = (b[0] + (c[0] - b[0]) * t / lc, b[1] + (c[1] - b[1]) * t / lc)
            n = max(4, int(t))
            for k in range(n + 1):
                q = k / n
                line.append(((1 - q) ** 2 * p0[0] + 2 * q * (1 - q) * b[0] + q * q * p1[0],
                             (1 - q) ** 2 * p0[1] + 2 * q * (1 - q) * b[1] + q * q * p1[1]))
        line.append(v[-1])
        out.append(line)
    return out[0], out[1], s_hand


def ramp_between(L, X, Y):
    """How far (X, Y) is INSIDE the mouth's two rails: its distance to the nearer
    rail's line (ramp_rail_lines), + between them and - outside. Also s_hand:
    it holds for the ramp's s under s_hand only. None for a ramp with no funnel."""
    lines = ramp_rail_lines(L)
    if lines is None:
        return None
    left, right, s_hand = lines
    d_l, _, side_l = pline_stn(X, Y, left)
    d_r, _, side_r = pline_stn(X, Y, right)
    return np.minimum(d_l * side_l, -d_r * side_r), s_hand


RAMP_ARROW = (17.2, 2.1)              # the ramp's lit arrow: true units BEFORE the mouth's line (post to post, where the
                                      # sill lies) along the first leg, and to the LEFT of the mouth's centre line


def ramp_arrow(L, way=False):
    """Where the ramp's arrow lamp is (world pixels, lines), or with `way` the
    way it points (true units): along the ramp's first leg, into the mouth.

    It stands on THE MOUTH'S CENTRE LINE - the line along the first leg through
    the point half way between the mouth's two posts - but for RAMP_ARROW's
    second figure. (The funnel is wider on the left, `ramp_mouth`, so that
    point is not on the ramp's axis: on the glass it is 7 units left of it.)

    The 2.1 units (two pixels) it is off that line are what two neighbours
    leave it on the CGA and the Hercules, where a lamp is a rectangle put down
    whole; sim/props.py asserts both:
      the upper flipper, raised, paints from x 226. A Hercules lamp is whole
        bytes, eight of its pixels: an arrow that reached x 224 would have its
        last byte under the flipper's tip. So it ends at x 223;
      the last mode lamp's box begins at line 362 - on the Hercules at row
        564, which is the foot of line 361 - and an arrow that reached it
        would be in that lamp's strip, lit and put out with it. So it ends at
        line 360.
    On the line itself the first wants it 23.1 or more before the mouth and the
    second 16.5 or less. (It was 19 to the left of the AXIS, 12 off this line,
    before the mouth's left half: props.py's rule was then a box round the
    flipper with the BALL's radius in it, which began at x 216.)"""
    e0, d, across, (m_l, m_r, len_l, len_r) = ramp_mouth(L)
    if way:
        return d
    rw = float(L.get("ramp_w", 9.2))
    post_l = m_l + 8.8 if len_l > 0 else rw              # how far off the axis each post stands (ramp_rail_lines, at s = 0)
    post_r = m_r + 8.8 if len_r > 0 else rw
    back, left = RAMP_ARROW
    k = (post_r - post_l) / 2.0 - left                   # across the axis, + toward the right-hand rail
    return (e0[0] - d[0] * back + across[0] * k, (e0[1] - d[1] * back + across[1] * k) / ASPECT)


def ramp_lift(L, s):
    """THE COVER LAYER'S TWO ENDS. A ball on the floor passes UNDER the ramp's rails, hoops and
    wires (Canvas.over) - but not where the ramp meets the deck: 1 where a rail's stroke at s
    (the ramp's own frame, ramp_frame) is off the deck, 0 where it stands on it.

    Both figures are a ball's width, and are what the MODEL needs. A ball changes level in the
    mouth's region (ehcollide's RAMP_IN, s from -5 to 7: it goes up there, and a ball that
    rolls back comes down there), its frame reaches 8 units ahead of its centre and a rail is
    1 wide: 7 + 8 + 1 is RAMP_LIFT. At the wire's other end the model sets the ball down when
    its centre is within 3 units of the wire's last point (fftable's end_y), and a ball that
    comes off the wire fast is drawn with a blur frame whose tail reaches 12 units back up the
    wire: 3 + 12 + 0.6 is RAMP_LAND. So a ball that is changing level cannot lie on a covering
    pixel, and the change is never seen as the ball jumping under or over a rail: the sill,
    the two posts, each rail's first 16 units and the wire's last 16 are drawn UNDER the ball
    whatever its level. (sim/web_check.js counts it; with the layer run to both ends every
    ball the wire sets down was drawn under the wire's end for a frame or two.) A ramp with
    no funnel starts at a brass lip: the same rule."""
    return (s >= RAMP_LIFT).astype(np.float32)


def ramp_rails(L, X, Y):
    """The solid ramp's two rails, each flared into its funnel guide at the
    mouth: ONE line a side from the mouth's post to the wire. Returns
    (s, t, half, lat, span, rail): the ramp's frame; `half`, where a rail's
    centre stands off the centre line by the layout's figures (the polygon
    ramp_rail_lines starts from); lat, the distance to the nearer rail's line,
    negative between the rails - through the mouth that line is
    ramp_rail_lines' curve, above it the centre line moved rw aside; span,
    positive inside the ramp's length (from 5 units before the mouth to the
    wire); and the rails' distance field (radius 1)."""
    solid, _ = ramp_line(L)
    rw = float(L.get("ramp_w", 9.2))
    _, _, _, (m_l, m_r, len_l, len_r) = ramp_mouth(L)
    s, t = ramp_frame(L, X, Y)
    half = rw + (np.where(t >= 0, m_r, m_l) + 8.8 - rw) * mouth_open(L, s, t)
    a, b = solid[-1], solid[-2]
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    h1 = ((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1])) / ln
    span = np.minimum(s + 5.0, h1)
    lat = np.abs(t) - rw
    between = ramp_between(L, X, Y)
    if between is not None:
        lat = np.where(s < between[1], -between[0], lat)
    return s, t, half, lat, span, np.maximum(np.abs(lat) - 1.0, -span)


def foot_arc(L, side, n=16):
    """The bend at an orbit lane's foot, world units (side 0 left, 1 right):
    the lane's OUTER wall from line `top` down, a one-way wire on a circle of
    radius `r` whose centre is level with `top`, swept `sweep` degrees inward."""
    f = L.get("orbit_feet")
    if not f:
        return None
    pfx0, _, pfx1, _ = L["playfield"]
    pts = []
    for k in range(n + 1):
        a = math.radians(f["sweep"]) * k / n
        dx, dy = f["r"] * (1 - math.cos(a)), f["r"] * math.sin(a)
        pts.append(((pfx0 + dx) if side == 0 else (pfx1 - dx), f["top"] + dy / ASPECT))
    return pts


def orbit_guide(L, side, n=10):
    """An orbit lane's inner guide (0 left, 1 right), world units, radius 2:
    straight down to the lane's foot, then round the same centre as the outer
    wall's bend (foot_arc) for `orbit_inner` degrees. It stops well short of
    the outer wall's sweep, so the mouth is open toward the far flipper."""
    o = L["orbits"][side]
    sgn = 1 if side == 0 else -1
    gx = (o[2] + 2) if side == 0 else (o[0] - 2)
    f, sw = L.get("orbit_feet"), L.get("orbit_inner")
    if not f or not sw:
        return [(gx, o[1] + 3), (gx, o[3] - 3)]
    pfx0, _, pfx1, _ = L["playfield"]
    r = f["r"] - abs(gx - (pfx0 if side == 0 else pfx1))
    pts = [(gx, o[1] + 3)]
    for k in range(n + 1):
        a = math.radians(sw) * k / n
        pts.append((gx + sgn * r * (1 - math.cos(a)), f["top"] + r * math.sin(a) / ASPECT))
    return pts


def orbit_mouth(L, side, past=7.0):
    """Where an orbit lane's bend lets out: a point on the lane's centre line
    `past` degrees beyond the outer wall's end (world units), and the unit
    vector UP the lane there (square units)."""
    f = L["orbit_feet"]
    o = L["orbits"][side]
    sgn = 1 if side == 0 else -1
    pfx0, _, pfx1, _ = L["playfield"]
    x0 = pfx0 if side == 0 else pfx1
    rc = f["r"] - abs((o[0] + o[2]) / 2.0 - x0)
    a = math.radians(f["sweep"] + past)
    return ((x0 + sgn * (f["r"] - rc * math.cos(a)), f["top"] + rc * math.sin(a) / ASPECT),
            (-sgn * math.sin(a), -math.cos(a)))


def gate_arc(L, n=24):
    """The plunger lane's gate wire: the mirror of the left arch, from where it
    parts from the right arch down to the lane's divider. World units."""
    pfx0, pfy0, pfx1, _ = L["playfield"]
    pl = L["plunger"]
    disp = L["displays"].values()
    arch_top = pfy0 + (6 if any(r[3] <= pfy0 for r in disp) else 0)
    cx = (pfx0 + pfx1) / 2.0
    pts = []
    for k in range(n + 1):
        t = math.radians(56 + 34.0 * k / n)
        pts.append((cx + (pfx1 - cx) * math.sin(t), arch_top + 43.0 - 43.0 * math.cos(t)))
    pts.append((pfx1, pl[1]))
    return pts


def divider(L, side):
    """The inlane guide on one side (0 left, 1 right): top, bend, and the end
    of its lower leg, which runs TANGENT onto the flipper's hub (radius 6.6)
    so that a ball rolls from guide to flipper. World units; radius 1.5."""
    sgn = 1 if side == 0 else -1
    tri = L["slings"][side]
    piv = L["flippers"][side][0]
    dvx = tri[0][0] - 23 * sgn
    p0, p1 = (dvx, tri[0][1] - 14), (dvx, tri[1][1] + 14)
    t1, hub = T(p1), T(piv)
    end = (hub[0] - 7 * sgn, hub[1] - 4.0)
    for _ in range(4):
        ux, uy = end[0] - t1[0], end[1] - t1[1]
        ln = math.hypot(ux, uy)
        nx, ny = uy / ln * sgn, -ux / ln * sgn                   # the leg's upper normal
        end = (hub[0] + (6.6 - 1.5) * nx, hub[1] + (6.6 - 1.5) * ny)
    return p0, p1, (end[0], end[1] / ASPECT)


# ------------------------------------------------------------------ fonts --
F3 = {  # 3 x 5
    "A": "010/101/111/101/101", "B": "110/101/110/101/110", "C": "011/100/100/100/011",
    "D": "110/101/101/101/110", "E": "111/100/110/100/111", "F": "111/100/110/100/100",
    "G": "011/100/101/101/011", "H": "101/101/111/101/101", "I": "111/010/010/010/111",
    "J": "001/001/001/101/010", "K": "101/101/110/101/101", "L": "100/100/100/100/111",
    "M": "101/111/111/101/101", "N": "110/101/101/101/101", "O": "111/101/101/101/111",
    "P": "110/101/110/100/100", "Q": "010/101/101/110/011", "R": "110/101/110/101/101",
    "S": "011/100/010/001/110", "T": "111/010/010/010/010", "U": "101/101/101/101/111",
    "V": "101/101/101/101/010", "W": "101/101/111/111/101", "X": "101/101/010/101/101",
    "Y": "101/101/010/010/010", "Z": "111/001/010/100/111",
    "0": "010/101/101/101/010", "1": "010/110/010/010/111", "2": "110/001/010/100/111",
    "3": "110/001/010/001/110", "4": "101/101/111/001/001", "5": "111/100/110/001/110",
    "6": "011/100/110/101/010", "7": "111/001/010/010/010", "8": "010/101/010/101/010",
    "9": "010/101/011/001/110", "-": "000/000/111/000/000", ".": "000/000/000/000/010",
    " ": "000/000/000/000/000", ":": "000/010/000/010/000", ">": "100/010/001/010/100",
}
F5 = {  # 5 x 7
    "A": "01110/10001/10001/11111/10001/10001/10001", "B": "11110/10001/10001/11110/10001/10001/11110",
    "C": "01110/10001/10000/10000/10000/10001/01110", "E": "11111/10000/10000/11110/10000/10000/11111",
    "F": "11111/10000/10000/11110/10000/10000/10000", "H": "10001/10001/10001/11111/10001/10001/10001",
    "I": "01110/00100/00100/00100/00100/00100/01110", "K": "10001/10010/10100/11000/10100/10010/10001",
    "L": "10000/10000/10000/10000/10000/10000/11111", "N": "10001/11001/10101/10011/10001/10001/10001",
    "O": "01110/10001/10001/10001/10001/10001/01110", "P": "11110/10001/10001/11110/10000/10000/10000",
    "R": "11110/10001/10001/11110/10100/10010/10001", "S": "01111/10000/10000/01110/00001/00001/11110",
    "T": "11111/00100/00100/00100/00100/00100/00100", "V": "10001/10001/10001/10001/10001/01010/00100",
    "W": "10001/10001/10001/10101/10101/11011/10001", "D": "11110/10001/10001/10001/10001/10001/11110",
    "G": "01110/10001/10000/10111/10001/10001/01111", "M": "10001/11011/10101/10101/10001/10001/10001",
    "U": "10001/10001/10001/10001/10001/10001/01110", "Y": "10001/10001/01010/00100/00100/00100/00100",
    "X": "10001/10001/01010/00100/01010/10001/10001", "Z": "11111/00001/00010/00100/01000/10000/11111",
    "0": "01110/10001/10011/10101/11001/10001/01110", "1": "00100/01100/00100/00100/00100/00100/01110",
    "2": "01110/10001/00001/00010/00100/01000/11111", "3": "11110/00001/00001/01110/00001/00001/11110",
    "4": "00010/00110/01010/10010/11111/00010/00010", "5": "11111/10000/11110/00001/00001/10001/01110",
    "6": "00110/01000/10000/11110/10001/10001/01110", "7": "11111/00001/00010/00100/01000/01000/01000",
    "8": "01110/10001/10001/01110/10001/10001/01110", "9": "01110/10001/10001/01111/00001/00010/01100",
    ",": "00/00/00/00/00/01/10", " ": "000/000/000/000/000/000/000", "-": "0000/0000/0000/1111/0000/0000/0000",
}


def text_mask(s, font=F3, gap=1):
    rows = len(next(iter(font.values())).split("/"))
    cols = []
    for ch in s:
        g = font[ch].split("/")
        cols.append(np.array([[c == "1" for c in r] for r in g], bool))
        cols.append(np.zeros((rows, gap), bool))
    return np.concatenate(cols[:-1], axis=1)


def scale_mask(m, sx, sy):
    return np.repeat(np.repeat(m, sy, 0), sx, 1)


# ------------------------------------------------------------------ noise --
def fbm(rng, base, octaves=5, pers=0.5, shape=(MH, MW)):
    """Value noise summed over octaves; `base` is the largest feature, true units."""
    h, w = shape
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cell = base / 2 ** o
        gw, gh = max(2, int(w * DX / cell) + 2), max(2, int(h * DY / cell) + 2)
        g = rng.random((gh, gw)).astype(np.float32)
        out += np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC)) * amp
        tot += amp
        amp *= pers
    return out / tot


def sample(tex, u, v):
    """Bilinear lookup of a master-sized field at master pixel coordinates."""
    h, w = tex.shape
    u = np.clip(u, 0, w - 1.001)
    v = np.clip(v, 0, h - 1.001)
    x0, y0 = u.astype(np.int32), v.astype(np.int32)
    fx, fy = u - x0, v - y0
    return (tex[y0, x0] * (1 - fx) * (1 - fy) + tex[y0, x0 + 1] * fx * (1 - fy)
            + tex[y0 + 1, x0] * (1 - fx) * fy + tex[y0 + 1, x0 + 1] * fx * fy)


# ----------------------------------------------------------------- canvas --
class Canvas:
    def __init__(self):
        self.rgb = np.zeros((MH, MW, 3), np.float32)
        self.cover = np.zeros((MH, MW), np.float32)     # opaque things above the floor
        # THE COVER LAYER (cover_layers(), sim/ffcover.py): how much of each master pixel is, at
        # the end, a stroke that a ball ON THE FLOOR passes UNDER - the ramp's rails where they
        # are off the deck, its hoops and its wires. A stroke painted with over= puts its own
        # coverage here; every stroke painted after it takes its share away again. `no_over`
        # paints the same table WITHOUT those strokes (and with every other map unchanged):
        # sim/ffcover.py compares the two to check the layer against the plate.
        self.over = np.zeros((MH, MW), np.float32)
        self.any_over = False
        self.no_over = False
        self.wall = np.zeros((MH, MW), np.float32)      # what the ball bounces off
        self.keyed = np.zeros((MH, MW), np.float32)     # strokes the FOUR-COLOUR card draws solid white in a black
                                                        # line, as the Hercules draws every wall (cga_keyed)
        self.lab = np.zeros((H, W), np.uint8)           # lamp / cycle / display index, or 0
        self.walls = []                                 # deferred metal jobs
        self.lamps = []                                 # dicts, in index order
        self.pal = {}                                   # index -> rgb 0..255 (labels)
        self.next_lamp = LAMP0
        self.cycles = {}                                # name -> (first index, length)
        self.turn = {}                                  # name -> +1 or -1
        # For the CGA and Hercules reductions only. INK is text that must be read
        # there: it is drawn solid (1 white, 2 black, 3 cyan, 4 red/magenta), never
        # dithered. ALT is text those cards drop: where the picture shows index
        # alt_from, they see alt_to (the plate under the lettering) instead.
        self.ink = np.zeros((H, W), np.uint8)
        self.alt_from = np.full((H, W), -1, np.int16)
        self.alt_to = np.full((H, W), -1, np.int16)

    def paint(self, sl, a, c, cover=False, wall=False, over=None):
        """`over`: this stroke stands above the floor where a ball on the floor can be, and the
        ball passes UNDER it - True for the whole stroke, or the share of it (0..1 a master
        pixel) that does."""
        a = np.clip(a, 0, 1)
        v = self.rgb[sl]
        if over is None:
            v += (np.asarray(c, np.float32) - v) * a[..., None]
            if self.any_over:
                self.over[sl] *= 1 - a
        else:
            o = a if over is True else a * np.clip(over, 0, 1)
            v += (np.asarray(c, np.float32) - v) * ((a - o) if self.no_over else a)[..., None]
            np.maximum(self.over[sl] * (1 - a), o, out=self.over[sl])
            self.any_over = True
        if cover:
            np.maximum(self.cover[sl], a, out=self.cover[sl])
        if wall:
            np.maximum(self.wall[sl], a, out=self.wall[sl])

    def stamp(self, x, y, mask, c, a=1.0, cover=False):
        """A world-resolution bitmap, its top left at world (x, y)."""
        h, w = mask.shape
        x0, y0 = max(0, -x), max(0, -y)
        x1, y1 = min(w, W - x), min(h, H - y)
        if x1 <= x0 or y1 <= y0:
            return
        m = scale_mask(mask[y0:y1, x0:x1], S, S).astype(np.float32) * a
        sl = (slice((y + y0) * S, (y + y1) * S), slice((x + x0) * S, (x + x1) * S))
        self.paint(sl, m, c, cover=cover)

    def text(self, x, y, s, c, font=F3, a=1.0, centre=False, sx=1, sy=1):
        m = scale_mask(text_mask(s, font), sx, sy)
        if centre:
            x -= m.shape[1] // 2
        self.stamp(int(round(x)), int(round(y)), m, c, a)

    def read_text(self, x, y, s, c, ink=1, font=F3, centre=False, sx=1, sy=1):
        """Text a player reads: the VGA colour `c`, and solid `ink` in a black
        surround on the four-colour and one-bit cards."""
        m = scale_mask(text_mask(s, font), sx, sy)
        if centre:
            x -= m.shape[1] // 2
        x, y = int(round(x)), int(round(y))
        self.stamp(x, y, m, c)
        big = np.zeros((m.shape[0] + 2, m.shape[1] + 2), bool)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                big[dy:dy + m.shape[0], dx:dx + m.shape[1]] |= m
        y0, x0 = max(0, y - 1), max(0, x - 1)
        v = self.ink[y0:y - 1 + big.shape[0], x0:x - 1 + big.shape[1]]
        b = big[y0 - (y - 1):, x0 - (x - 1):][:v.shape[0], :v.shape[1]]
        v[b & (v == 0)] = 2
        v = self.ink[y:y + m.shape[0], x:x + m.shape[1]]
        v[m[:v.shape[0], :v.shape[1]]] = ink

    def px(self, x, y, c, a=1.0):
        if 0 <= x < W and 0 <= y < H:
            v = self.rgb[y * S:y * S + S, x * S:x * S + S]
            v += (np.asarray(c, np.float32) - v) * a

    # -- metal, deferred so that every wall's shadow lies under every wall --
    def metal(self, sl, d, ramp="wall", bevel=1.5, top=0.60, wall=True, ao=0.55, lo=0.08, hi=1.0,
              outline=True):
        self.walls.append((sl, d.astype(np.float32), ramp, bevel, top, wall, ao, lo, hi, outline))

    def flush_walls(self):
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if ao:
                self.paint(sl, ao * np.clip(1 - d / 3.2, 0, 1) * (d > 0), (0, 0, 0.02))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if outline:
                self.paint(sl, aa(d - 0.75), (0, 0, 0.03))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            gy, gx = np.gradient(d, DY, DX)
            n = np.hypot(gx, gy) + 1e-6
            lit = -(gx * 0.55 + gy * 0.83) / n                  # light from the upper left
            k = smooth(0, bevel, -d)
            t = top * k + (0.52 + 0.48 * lit) * (1 - k)
            self.paint(sl, aa(d), rc(ramp, lo + (hi - lo) * t), cover=True, wall=wall)
        self.walls = []

    # -- labels ------------------------------------------------------------
    def cover_w(self):
        return self.cover.reshape(H, S, W, S).mean((1, 3))

    def lamp(self, name, group, sl, d, on, lit, off=None, halo=1.6, halo_on=None, halo_off=None,
             free=None, hole=None, bezel=1.3, kind="insert"):
        """Two indices: `core` where d < 0, `halo` in a ring of `halo` true units -
        the lens and its rim. Outside them a static `bezel`, lit from the upper
        left, makes the pair an insert set in the deck."""
        on = np.array(on, np.float32)
        off = on * 0.20 + np.array((6, 6, 10), np.float32) if off is None else np.array(off, np.float32)
        halo_on = on * 0.62 if halo_on is None else np.array(halo_on, np.float32)
        halo_off = np.array((10, 11, 20), np.float32) if halo_off is None else np.array(halo_off, np.float32)
        i = self.next_lamp
        self.next_lamp += 2
        core, ring = d < 0, (d >= 0) & (d < halo)
        if bezel:
            bz = (d >= halo) & (d < halo + bezel)
            if free is not None:
                bz &= free[sl]
            gy, gx = np.gradient(d.astype(np.float32), ASPECT, 1.0)
            up_left = (gx * 0.55 + gy * 0.83) < 0
            self.stamp(sl[1].start, sl[0].start, bz & up_left, col("wall", 2))
            self.stamp(sl[1].start, sl[0].start, bz & ~up_left, col("hull", 0))
        if hole is not None:
            core &= ~hole
        if free is not None:
            core &= free[sl]
            ring &= free[sl]
        v = self.lab[sl]
        v[ring] = i + 1
        v[core] = i
        self.pal[i] = on if lit else off
        self.pal[i + 1] = halo_on if lit else halo_off
        self.lamps.append(dict(name=name, group=group, core=i, halo=i + 1, lit=lit,
                               on=on, off=off, halo_on=halo_on, halo_off=halo_off,
                               pixels=int(core.sum() + ring.sum()), kind=kind))
        return i

    def cycle(self, name, colours, turn=1):
        """A run of colours; `turn` is the way the game rotates it (+1 toward higher indices)."""
        i = max([LAMP0 + 2 * 44] + [a + n for a, n in self.cycles.values()])
        self.cycles[name] = (i, len(colours))
        self.turn[name] = turn
        for k, c in enumerate(colours):
            self.pal[i + k] = np.array(c, np.float32)
        return i


def wave(stops, n, power=1.0, phase=0.0):
    """n colours round one period of a cosine through gradient `stops` (0 dark .. 1 bright)."""
    out = []
    for i in range(n):
        b = (0.5 + 0.5 * math.cos(2 * math.pi * (i / n + phase))) ** power
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if b <= p1 or p1 == stops[-1][0]:
                f = 0 if p1 == p0 else min(1, max(0, (b - p0) / (p1 - p0)))
                out.append(tuple(c0[k] + (c1[k] - c0[k]) * f for k in range(3)))
                break
    return out


# -------------------------------------------------------- the deck plates --
def deck(rng, shades, weights, rich=True, ramp="hull", alts=None):
    """Hull plating at world resolution: a random subdivision into plates, each
    a flat palette colour, with a seam, a lit inner edge, rivets and fittings -
    vents, hatches, grilles, pipe runs, caution strips, status lights, stencils.
    `alts` collects the stencils (window, mask, shown index, plate index) so the
    CGA and Hercules reductions can leave them off."""
    hull = R[ramp]
    img = np.zeros((H, W, 3), np.float32)
    leaves = []

    def split(x0, y0, x1, y1, dep):
        w, h = x1 - x0, (y1 - y0) * ASPECT
        small = w <= 46 and h <= 46
        if dep >= 8 or (small and (rng.random() < 0.5 or (w <= 26 and h <= 26))) or w < 14 or h < 14:
            leaves.append((x0, y0, x1, y1))
            return
        if w >= h:
            c = x0 + int(round(w * rng.uniform(0.35, 0.65) / 2)) * 2
            split(x0, y0, c, y1, dep + 1)
            split(c, y0, x1, y1, dep + 1)
        else:
            c = y0 + int(round((y1 - y0) * rng.uniform(0.35, 0.65) / 2)) * 2
            split(x0, y0, x1, c, dep + 1)
            split(x0, c, x1, y1, dep + 1)

    def stencil(x, y, m, s, scale=1, lift=2):
        m = scale_mask(m, scale, scale)
        v = img[y:y + m.shape[0], x:x + m.shape[1]]
        m = m[:v.shape[0], :v.shape[1]]
        v[m] = hull[s + lift]
        if alts is not None:
            alts.append((x, y, m, tidx(ramp, s + lift), tidx(ramp, s)))

    split(0, 0, W, H, 0)
    for x0, y0, x1, y1 in leaves:
        k = rng.choice(len(shades), p=weights)
        s = shades[k]
        img[y0:y1, x0:x1] = hull[s]
        img[y0, x0:x1] = hull[0]
        img[y0:y1, x0] = hull[0]
        if y1 - y0 > 3 and x1 - x0 > 3:
            img[y0 + 1, x0 + 1:x1] = hull[s + 1]
            img[y0 + 1:y1, x0 + 1] = hull[s + 1]
        w, h = x1 - x0, y1 - y0
        if w >= 12 and h >= 10:
            for rx, ry in ((x0 + 3, y0 + 3), (x1 - 3, y0 + 3), (x0 + 3, y1 - 3), (x1 - 3, y1 - 3)):
                img[ry, rx] = hull[s + 2]
                img[ry + 1, rx] = hull[0]
        if not rich:
            continue
        u = rng.random()
        if u < 0.13 and w >= 20 and h >= 14:              # a vent
            vx0, vx1 = x0 + 6, x1 - 6
            for j in range(y0 + 5, min(y1 - 5, y0 + 15), 2):
                img[j, vx0:vx1] = hull[0]
                img[j + 1, vx0:vx1] = hull[s + 2]
        elif u < 0.25 and w >= 22 and h >= 16:            # a hatch
            hx0, hy0, hx1, hy1 = x0 + 6, y0 + 5, x1 - 6, y1 - 5
            img[hy0, hx0 + 1:hx1 - 1] = hull[s + 2]
            img[hy1 - 1, hx0 + 1:hx1 - 1] = hull[0]
            img[hy0 + 1:hy1 - 1, hx0] = hull[s + 2]
            img[hy0 + 1:hy1 - 1, hx1 - 1] = hull[0]
            img[(hy0 + hy1) // 2, hx1 - 4:hx1 - 2] = R["brass"][1]
        elif u < 0.35 and w >= 18 and h >= 12:            # a stencil
            word = ["A-%02d" % rng.integers(1, 99), "EVA", "H2O", "PWR", "N2", "KEEP",
                    "%03d" % rng.integers(100, 999), "LOX", "DECK %d" % rng.integers(1, 9)][rng.integers(0, 9)]
            m = text_mask(word)
            if m.shape[1] + 8 <= w:
                stencil(x0 + 5, y1 - 9, m, s)
        elif u < 0.42 and w >= 16 and h >= 12:            # a pair of status lights
            img[y0 + 5, x0 + 5:x0 + 7] = R["cyan"][1]
            img[y0 + 5, x0 + 9:x0 + 11] = R["red"][1]
        elif u < 0.52 and w >= 18 and h >= 12:            # a grille
            gx0, gx1, gy0, gy1 = x0 + 5, x1 - 5, y0 + 4, y1 - 4
            img[gy0:gy1:2, gx0:gx1:2] = hull[0]
            img[gy0 + 1:gy1:2, gx0 + 1:gx1:2] = hull[s + 1]
        elif u < 0.66 and w >= 24 and h >= 10:            # a pipe run along the plate's head
            py_ = y0 + 3
            img[py_, x0 + 2:x1 - 2] = hull[s + 2]
            img[py_ + 1, x0 + 2:x1 - 2] = hull[s + 1]
            img[py_ + 2, x0 + 2:x1 - 2] = hull[0]
            for jx in range(x0 + 6, x1 - 6, 12):
                img[py_ - 1:py_ + 3, jx:jx + 2] = R["brass"][1]
                img[py_ + 2, jx:jx + 2] = R["brass"][0]
        elif u < 0.76 and h >= 26 and w >= 12:            # a pipe run down the plate's side
            px_ = x1 - 5
            img[y0 + 2:y1 - 2, px_] = hull[s + 2]
            img[y0 + 2:y1 - 2, px_ + 1] = hull[s + 1]
            img[y0 + 2:y1 - 2, px_ + 2] = hull[0]
            for jy in range(y0 + 6, y1 - 6, 10):
                img[jy:jy + 2, px_ - 1:px_ + 3] = R["brass"][1]
        elif u < 0.82 and w >= 20 and h >= 12:            # a caution strip along the foot
            yy, xx = np.mgrid[y1 - 5:y1 - 2, x0 + 3:x1 - 3]
            img[y1 - 5:y1 - 2, x0 + 3:x1 - 3] = np.where(((xx + yy) % 6 < 3)[..., None], R["brass"][1], hull[0])
        elif u < 0.88 and w >= 22 and h >= 22:            # a plate number, painted large
            m = text_mask("%d" % rng.integers(1, 10), F5)
            stencil(x0 + (w - 10) // 2, y0 + (h - 14) // 2, m, s, 2, lift=1)
    return img


def up(a):
    return np.repeat(np.repeat(a, S, 0), S, 1)


# --------------------------------------------------------- the dot scenes --
def led_scene(which, rows=32, squat=False):
    """A rows x 64 dot canvas of shades 0..15, as a display would hold it.
    Text is laid out for the grid: 32, 24 or 16 text rows. `squat` dots (two
    pixels by ONE line, so wider than tall) take a font twice as tall in dots -
    a step of one column every two rows is then a true diagonal - and the
    pictures use the extra rows."""
    v = 2 if squat else 1
    ru = rows // v                                        # rows, counted in text rows
    c = np.zeros((rows, 64), np.float32)

    def put(x, y, m, s_=15):
        m = np.repeat(m, v, 0)
        h, w = m.shape
        y *= v
        c[y:y + h, x:x + w] = np.where(m, s_, c[y:y + h, x:x + w])

    yy, xx = np.mgrid[0:rows, 0:64].astype(np.float32)
    yu = (yy + 0.5) / v - 0.5                             # a fine row's place in text rows
    if which == 0:                                        # the scanner: the title and the hole
        m = text_mask("EVENT HORIZON")
        put((64 - m.shape[1]) // 2, 1 if ru > 16 else 0, m)
        cy_, ry_ = {32: (19.5, 8.0), 24: (15.0, 6.2), 16: (10.8, 4.3)}[ru]
        ex, ey = (xx - 31.5) / 25.0, (yu - cy_) / ry_
        r = np.hypot(ex, ey)
        disk = np.clip(1.25 - r, 0, 1) * (r > 0.30) * (0.55 + 0.45 * np.cos(np.arctan2(ey, ex) * 2 + r * 9))
        c[:] = np.maximum(c, np.round(15 * np.clip(disk, 0, 1) * (yu > (7 if ru > 16 else 5.6))))
        hole = np.hypot((xx - 31.5) / 6.0, (yu - cy_) / (ry_ * 0.62))
        c[hole < 1.0] = 0
        c[(hole >= 1.0) & (hole < 1.24)] = 15
        if ru > 16:
            for x in (2, 3, 60, 61):
                c[11 * v:(ru - 3) * v:2, x] = 6
            c[(ru - 2) * v, 2:62:3] = 4
    else:                                                 # the helm: the score, the ball, a timer
        ys, yr, yt, yb = {32: (3, 13, 17, (25, 29)), 24: (2, 10, 12, (19, 22)), 16: (0, None, 8, (14, 16))}[ru]
        parts = [text_mask(ch, F5) for ch in "1,250,000"]
        x = (64 - (sum(p.shape[1] + 1 for p in parts) - 1)) // 2
        for p in parts:
            put(x, ys, p)
            x += p.shape[1] + 1
        if yr is not None:
            c[yr * v:yr * v + 1, 2:62] = 5
        put(2, yt, text_mask("BALL 1"), 12)
        m = text_mask("LOCK 0")
        put(62 - m.shape[1], yt, m, 12)
        for i in range(60):                               # a mode timer, shaded
            c[int(yb[0] * v):int(yb[1] * v), 2 + i] = max(2, round(15 * (1 - i / 60.0) ** 0.8)) if i < 44 else 1
    g = np.zeros_like(c)                                  # a little glow round lit dots
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        g = np.maximum(g, np.roll(np.roll(c, dy, 0), dx, 1))
    return np.maximum(c, np.floor(g * 0.22)).astype(np.uint8)


LED_PAL = [dac((18 + (255 - 18) * (i / 15.0) ** 0.9, 6 + (176 - 6) * (i / 15.0) ** 1.25,
                0 + 44 * (i / 15.0) ** 2.2)) for i in range(16)]


# ======================================================================= scene
def build(L, no_over=False):
    """Paint the plate for one layout. Returns the Canvas (no sprites). `no_over`: the same
    table without the strokes of the cover layer (Canvas.over) - a check's, never a plate."""
    rng = np.random.default_rng(SEED)
    cv = Canvas()
    cv.no_over = no_over
    glass = L["dot"] == 2 and any(r[1] > L["playfield"][1] for r in L["displays"].values())
    pfx0, pfy0, pfx1, pfy1 = L["playfield"]
    pl = L["plunger"]
    cx = (pfx0 + pfx1) / 2.0
    disp = sorted(L["displays"].values(), key=lambda r: r[1])
    arch_top = pfy0 + (6 if any(r[3] <= pfy0 for r in disp) else 0)
    b_l = 43.0
    b_r = pl[1] - arch_top
    hc = T(L["hole"])
    hx, hy = L["hole"]
    Rv = L["moon_orbit_r"] + 10.0                         # the viewport's glass
    Rring = Rv + 10.0                                     # its frame's outer edge
    by = sum(b[1] for b in L["bumpers"]) / 3.0
    o_l, o_r = L["orbits"]
    sl_l, sl_r = L["slings"]
    ay = L["apron"][1]
    WORM_R = L["wormhole_r"] + 11.0                       # the vortex round a scoop

    # ------------------------------------------------------------ 1. space
    n1, n2, n3, n4 = fbm(rng, 90, 6), fbm(rng, 70, 5), fbm(rng, 60, 5), fbm(rng, 40, 4)
    r_h = np.hypot(XM - hc[0], YM - hc[1])
    # the lens: inside the viewport the nebula is read from where its light
    # came from - pushed out from the hole and dragged round it
    vw = mwin(hx - Rring, hy - Rring / ASPECT, hx + Rring, hy + Rring / ASPECT)
    Xv, Yv, rv = XM[vw], YM[vw], r_h[vw]
    thE = 33.0
    k = np.clip(1 - (thE * thE) / np.maximum(rv * rv, thE * thE * 0.6), -0.7, 1)
    fade = smooth(Rv + 6, Rv - 12, rv)
    k = 1 + (k - 1) * fade
    ang = 26.0 * fade / np.maximum(rv, 18.0) ** 1.0 * (40.0 / np.maximum(rv, 18.0))
    ca, sa = np.cos(ang), np.sin(ang)
    dxv, dyv = (Xv - hc[0]) * k, (Yv - hc[1]) * k
    su = (hc[0] + dxv * ca - dyv * sa) / DX - 0.5
    sv = (hc[1] + dxv * sa + dyv * ca) / DY - 0.5
    fields = []
    for n in (n1, n2, n3, n4):
        n = n.copy()
        n[vw] = sample(n, su, sv)
        fields.append(n)
    n1, n2, n3, n4 = fields
    d_clu = sd_ell(XM, YM, (148.0, by * ASPECT), 90.0, 45.0)
    gain = 0.50 + 0.50 * smooth(30, -30, d_clu) + 0.30 * smooth(Rv, 30, r_h)
    base = np.clip((n1 - 0.30) * 1.9, 0, 1) ** 1.3 * gain
    rgb = rc("space", 0.04 + 0.92 * base)
    mg = smooth(0.50, 0.72, n2) * (0.35 + 0.65 * gain)
    rgb += (rc("magenta", 0.15 + 0.85 * np.clip(n1 * 1.2 - 0.1, 0, 1) * gain) - rgb) * (mg * 0.92)[..., None]
    tl = smooth(0.54, 0.76, n3) * (0.30 + 0.60 * gain)
    rgb += (rc("teal", 0.15 + 0.85 * np.clip(n4 * 1.3 - 0.15, 0, 1)) - rgb) * (tl * 0.85)[..., None]
    rgb *= (1 - 0.75 * smooth(0.60, 0.80, n4) * smooth(0.5, 0.3, n2))[..., None]        # dust lanes
    glow = np.exp(-np.maximum(r_h - L["disk_r"], 0) / 9.0) * (r_h < Rv + 2)
    rgb += (rc("warm", 0.05 + 0.45 * glow) - rgb) * (0.75 * glow)[..., None]
    cv.rgb[:] = rgb

    # static stars: whole world pixels, exact palette colours
    star_cols = [col("space", 5), col("wall", 2), col("wall", 4), col("wall", 6), col("cyan", 3),
                 col("warm", 6), col("violet", 3), col("wall", 3)]
    star_p = [0.30, 0.22, 0.14, 0.08, 0.07, 0.06, 0.05, 0.08]
    for _ in range(2600):
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        c = star_cols[rng.choice(len(star_cols), p=star_p)]
        if math.hypot(x - hc[0], y * ASPECT - hc[1]) < Rv:
            continue                                      # the viewport's stars are lensed, below
        cv.px(x, y, c)
        if rng.random() < 0.05:                           # a bright one, with arms
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cv.px(x + ddx, y + ddy, c, 0.45)
    # lensed stars: each source star's image, stretched round the hole
    lens_cols = [col("space", 5), col("wall", 2), col("wall", 4), col("wall", 6), col("cyan", 2)]
    for _ in range(230):
        beta = 3 + 90 * math.sqrt(rng.random())
        phi = rng.uniform(0, 2 * math.pi)
        th = (beta + math.sqrt(beta * beta + 4 * thE * thE)) / 2
        if not L["disk_r"] - 4 < th < Rv - 1.5:
            continue
        half = min(1.1, 0.50 * (th / beta) / th)
        c = lens_cols[rng.choice(5, p=[0.36, 0.30, 0.18, 0.08, 0.08])]
        if half * th > 2.5:
            c = lens_cols[rng.choice(2)]
        n = max(1, int(2 * half * th / 0.45))
        for a in np.linspace(phi - half, phi + half, n):
            cv.px(int(hc[0] + th * math.cos(a)), int((hc[1] + th * math.sin(a)) / ASPECT), c)

    # a ringed giant low in the cluster bay: floor art, kept dim
    pc_ = (148.0 + 62, by * ASPECT + 14)
    ps = bwin([(pc_[0], pc_[1] / ASPECT)], 30)
    Xp, Yp = XM[ps] - pc_[0], YM[ps] - pc_[1]
    rp = np.hypot(Xp, Yp)
    lit_p = np.clip(0.62 - 0.050 * Xp - 0.040 * Yp, 0.0, 1.0) * smooth(11.5, 6.0, rp) ** 0.5
    bands = 0.82 + 0.18 * np.sin((Yp + 0.25 * Xp) * 1.5)
    ring_d = np.hypot((Xp * 0.94 + Yp * 0.34) / 19.0, (-Xp * 0.34 + Yp * 0.94) / 4.6)
    behind = (-Xp * 0.34 + Yp * 0.94) < 0
    ringa = aa((np.abs(ring_d - 0.86) - 0.13) * 6.0)
    cv.paint(ps, ringa * behind * 0.8, col("teal", 3))
    cv.paint(ps, aa(rp - 11.0), rc("teal", 0.04 + 0.92 * lit_p * bands))
    cv.paint(ps, ringa * ~behind * 0.9, col("teal", 4))

    # the well's grid: rings that crowd toward the hole, spokes it drags round
    th_h = np.arctan2(Yv - hc[1], Xv - hc[0])
    gridc = col("teal", 2)
    for i, rr in enumerate((44, 49, 55, L["well_r"], 70.5)):
        if rr == L["well_r"]:
            dash = (np.mod(th_h * rr / 5.0, 1.0) < 0.62)
            cv.paint(vw, aa(np.abs(rv - rr) - 0.55) * dash * 0.95, col("cyan", 1))
        else:
            cv.paint(vw, aa(np.abs(rv - rr) - 0.35) * (0.62 - 0.07 * i), gridc)
    spoke = np.mod(th_h + 1.15 * (40.0 / np.maximum(rv, 30)) ** 2 + math.pi / 24, math.pi / 12) - math.pi / 24
    cv.paint(vw, aa(np.abs(spoke) * rv - 0.33) * (rv > L["disk_r"]) * (rv < Rv - 1) *
             (0.55 - 0.3 * smooth(45, Rv, rv)), gridc)
    # the moon's track: a brass dotted arc
    a0, a1 = [math.radians(a) for a in L["moon_arc"]]
    on_arc = (np.mod(th_h - a0, 2 * math.pi) < (a1 - a0))
    dots = np.mod(th_h * L["moon_orbit_r"] / 4.0, 1.0) < 0.5
    cv.paint(vw, aa(np.abs(rv - L["moon_orbit_r"]) - 0.5) * on_arc * dots, col("brass", 1))

    # -------------------------------------------------------------- 2. hull
    d_view = r_h - Rv
    d_bay = np.minimum(d_view, d_clu)
    # a skylight: a crescent of sky under the arch, over the top lanes
    e1 = sd_ell(XM, YM, (cx, (arch_top + b_l) * ASPECT), 112.0, (b_l - 7.5) * ASPECT)
    e2 = sd_ell(XM, YM, (cx, (arch_top + b_l + 6) * ASPECT), 120.0, (b_l - 13.0) * ASPECT)
    d_bay = np.minimum(d_bay, np.maximum(np.maximum(e1, -e2), YM - (arch_top + b_l - 6) * ASPECT) + 1.0)
    side_bays = []
    if glass:                                             # open bays beside the scanner
        D = disp[0]
        bt, bb = L["ramp"][L["ramp_wire"]][1] + 8, int(hy - Rring / ASPECT) - 3
        side_bays = [(pfx0 + 34, bt, D[0] - 13, bb), (D[2] + 13, bt, pfx1 - 30, bb)]
        for bx0, by0, bx1, by1 in side_bays:
            d_bay = np.minimum(d_bay, sd_box(XM, YM, bx0 + 4, by0 * ASPECT + 4, bx1 - 4, by1 * ASPECT - 4) - 4)
    alts = []
    deck_img = deck(rng, [2, 3, 1], [0.50, 0.32, 0.18], alts=alts)
    a_hull = 1 - aa(d_bay)
    cv.paint(FULL, a_hull, up(deck_img))
    space_vis = (1 - a_hull)
    spill = np.exp(-np.maximum(r_h - Rring, 0) / 16.0) * a_hull * (r_h > Rring - 1)
    cv.rgb += (col("warm", 2) - cv.rgb) * (0.22 * spill)[..., None]
    # the bays' lips: a lit edge on the deck, a shadow on the space side
    cv.paint(FULL, aa(np.abs(d_bay - 1.0) - 0.55), col("hull", 5))
    cv.paint(FULL, aa(np.abs(d_bay + 0.9) - 0.9) * 0.8, (0, 0, 0.02))
    # the viewport's frame: a machined ring with a degree scale
    ring = aa(np.maximum(r_h - Rring, Rv + 1.6 - r_h))
    th_f = np.arctan2(YM - hc[1], XM - hc[0])
    cv.paint(FULL, ring, col("hull", 4))
    cv.paint(FULL, aa(np.abs(r_h - Rring) - 0.55), col("hull", 0))
    cv.paint(FULL, aa(np.abs(r_h - (Rring - 1.5)) - 0.4) * ring, col("hull", 6))
    tick = np.abs(np.mod(th_f + math.pi / 60, math.pi / 30) - math.pi / 60) * r_h
    big = np.abs(np.mod(th_f + math.pi / 12, math.pi / 6) - math.pi / 12) * r_h
    cv.paint(FULL, aa(tick - 0.35) * (r_h > Rv + 2.2) * (r_h < Rv + 4.6), col("brass", 1))
    cv.paint(FULL, aa(big - 0.5) * (r_h > Rv + 2.2) * (r_h < Rv + 7.0), col("brass", 2))

    cv.paint(FULL, aa(np.abs(r_h - (Rv + 1.0)) - 0.75), rc("warm", 0.42))      # the disk's light on the lip
    # four struts tie the frame to the hull
    for a_ in (135, 225, 315):                             # the fourth corner is the ramp's mouth
        t_ = math.radians(a_)
        p0_ = (hc[0] + (Rring + 0.5) * math.cos(t_), hc[1] + (Rring + 0.5) * math.sin(t_))
        p1_ = (hc[0] + (Rring + 22) * math.cos(t_), hc[1] + (Rring + 22) * math.sin(t_))
        ss = bwin([(p0_[0], p0_[1] / ASPECT), (p1_[0], p1_[1] / ASPECT)], 9)
        Xs, Ys = XM[ss], YM[ss]
        s_ = (Xs - p0_[0]) * math.cos(t_) + (Ys - p0_[1]) * math.sin(t_)
        w_ = -(Xs - p0_[0]) * math.sin(t_) + (Ys - p0_[1]) * math.cos(t_)
        on = a_hull[ss] * (s_ > 0) * (s_ < 22)
        cv.paint(ss, aa(np.abs(w_) - 5.6) * on, col("hull", 0))
        cv.paint(ss, aa(np.abs(w_) - 4.6) * on, col("hull", 4))
        cv.paint(ss, aa(np.abs(np.abs(w_) - 3.0) - 0.45) * on, col("hull", 6))
        cv.paint(ss, aa(np.abs(np.mod(s_, 8.0) - 4.0) - 0.5) * (np.abs(w_) < 2.4) * on, col("hull", 2))
        cv.paint(ss, aa(np.abs(s_ - 20.5) - 1.6) * (np.abs(w_) < 6.6) * a_hull[ss], col("brass", 1))
    # trusses and conduits across the side bays
    def truss(a, b, wid, c0, c1):
        a, b = T(a), T(b)
        sl = bwin([(a[0], a[1] / ASPECT), (b[0], b[1] / ASPECT)], wid + 3)
        X, Y = XM[sl], YM[sl]
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        s = (X - a[0]) * ux + (Y - a[1]) * uy
        t = -(X - a[0]) * uy + (Y - a[1]) * ux
        inside = (s > 0) & (s < ln)
        zig = np.abs(np.mod(s / wid, 2.0) - 1.0) * wid - wid / 2          # a zigzag, -wid/2..wid/2
        diag = np.abs(t - zig) * 0.72
        cv.paint(sl, aa(np.abs(np.abs(t) - wid / 2) - 1.9) * inside * 0.7, (0, 0, 0.02))
        cv.paint(sl, aa(diag - 0.45) * inside * (np.abs(t) < wid / 2), c0)
        cv.paint(sl, aa(np.abs(np.abs(t) - wid / 2) - 0.8) * inside, c1)

    for bx0, by0, bx1, by1 in side_bays:
        ym = (by0 + by1) / 2
        truss((bx0 - 2, ym - 16), (bx1 + 2, ym - 16), 9, col("hull", 5), col("hull", 7))
        truss((bx0 - 2, ym + 20), (bx1 + 2, ym + 20), 9, col("hull", 5), col("hull", 7))
        pipe = sd_seg(XM, YM, T((bx0 - 2, ym + 2)), T((bx1 + 2, ym + 2))) - 1.6
        cv.paint(FULL, aa(pipe - 0.8), (0, 0, 0.02))
        cv.paint(FULL, aa(pipe), rc("brass", 0.55 - 0.25 * (YM - ym * ASPECT - 2.4) / 1.6))

    # the well's contours carry on across the deck, faintly: the whole table is in its field
    cont = np.abs(np.mod(r_h - Rring + 7.0, 14.0) - 7.0)
    cv.paint(FULL, aa(cont - 0.4) * a_hull * (r_h > Rring + 8) * 0.42, col("teal", 1))

    # ------------------------------------------------------ 3. floor markings
    # lane floors: a darker strip, so a lane reads as a lane before its walls do
    def lane_floor(x0, y0, x1, y1, c=None):
        sl = mwin(x0, y0, x1, y1)
        cv.paint(sl, np.ones(cv.rgb[sl].shape[:2], np.float32), col("hull", 0) if c is None else c)

    for o in L["orbits"]:
        lane_floor(o[0], o[1], o[2], o[3])
    lane_floor(pl[0], pl[1], pl[2], pl[3], col("hull", 0))
    for lx, ly in L["top_lanes"]:
        lane_floor(lx - 12, ly - 12, lx + 12, ly + 12)
    in_l = (sl_l[0][0] - 20, sl_l[0][1] - 14, sl_l[0][0], sl_l[1][1] + 6)
    out_l = (pfx0, sl_l[0][1] - 14, sl_l[0][0] - 24, sl_l[1][1] + 30)
    for x0, y0, x1, y1 in (in_l, out_l):
        lane_floor(x0, y0, x1, y1)
        lane_floor(2 * cx - x1, y0, 2 * cx - x0, y1)
    # hazard stripes at the foot of each outlane
    for x0, x1 in ((out_l[0], out_l[2]), (2 * cx - out_l[2], 2 * cx - out_l[0])):
        sl = wwin(x0, out_l[3] - 9, x1, out_l[3] - 2)
        st = (np.mod(XW[sl] + YW[sl], 6) < 3)
        cv.stamp(sl[1].start, sl[0].start, st, col("brass", 1))
        cv.stamp(sl[1].start, sl[0].start, ~st, col("hull", 0))

    # the time-dilation zone: a chronometer inlaid in the deck, centred on the hole
    z = L["slow_zone"]
    zs = mwin(z[0], z[1], z[2], z[3])
    Xz, Yz = XM[zs], YM[zs]
    rz = np.hypot(Xz - hc[0], Yz - hc[1])
    tz = np.arctan2(Yz - hc[1], Xz - hc[0])
    zin = aa(sd_box(Xz, Yz, z[0] + 2, z[1] * ASPECT + 2, z[2] - 2, z[3] * ASPECT - 2))
    out_ring = rz > Rring + 3
    for rr in np.arange(Rring + 14, 240, 14):
        cv.paint(zs, aa(np.abs(rz - rr) - 0.4) * zin * out_ring * 0.75, col("teal", 1))
    tk = np.abs(np.mod(tz + math.pi / 72, math.pi / 36) - math.pi / 72) * rz
    cv.paint(zs, aa(tk - 0.4) * zin * out_ring * (np.mod(rz - Rring, 14) < 4) * 0.85, col("teal", 2))
    fr = np.abs(sd_box(Xz, Yz, z[0] + 2, z[1] * ASPECT + 2, z[2] - 2, z[3] * ASPECT - 2))
    corner = ((np.abs(Xz - z[0]) < 14) | (np.abs(Xz - z[2]) < 14)) & \
             ((np.abs(Yz - z[1] * ASPECT) < 12) | (np.abs(Yz - z[3] * ASPECT) < 12))
    cv.paint(zs, aa(fr - 0.5) * corner * out_ring, col("cyan", 1))
    # the table's name, inlaid large across the zone
    ty = z[3] - 40
    for i, word in enumerate(("EVENT", "HORIZON")):
        m = scale_mask(text_mask(word, F5), 2, 2)
        cv.stamp(int(cx - m.shape[1] // 2) + 1, ty + 16 * i + 1, m, col("hull", 0))
        cv.read_text(cx, ty + 16 * i, word, col("teal", 3), ink=3, font=F5, centre=True, sx=2, sy=2)
    cv.read_text(cx, z[3] - 7, "TIME DILATION ZONE", col("teal", 2), ink=3, centre=True)

    if not glass:                                         # the station's mark, where glass has the helm
        ec = T((cx, (sl_l[0][1] + sl_l[1][1]) / 2.0 - 4))
        es = bwin([(ec[0], ec[1] / ASPECT)], 34)
        Xe, Ye = XM[es] - ec[0], YM[es] - ec[1]
        for k_, (ang_, c_) in enumerate(((0.0, col("teal", 3)), (math.pi / 3, col("teal", 2)),
                                         (2 * math.pi / 3, col("teal", 2)))):
            xr = Xe * math.cos(ang_) + Ye * math.sin(ang_)
            yr = -Xe * math.sin(ang_) + Ye * math.cos(ang_)
            cv.paint(es, aa(np.abs(np.hypot(xr / 30.0, yr / 11.0) - 1.0) * 14.0 - 0.6), c_)
        cv.paint(es, aa(np.hypot(Xe, Ye) - 5.0), col("warm", 3))
        cv.paint(es, aa(np.hypot(Xe, Ye) - 3.2), (0, 0, 0))

    # ------------------------------------------------- 4. walls and fittings
    # the outside: everything that is not playfield, plunger lane or drain
    yl, yr = (arch_top + b_l) * ASPECT, (arch_top + b_r) * ASPECT
    bot = (H + 40) * ASPECT
    left = np.minimum(sd_box(XM, YM, pfx0, yl, cx + 40, bot),
                      np.maximum(sd_ell(XM, YM, (cx, yl), cx - pfx0, b_l * ASPECT), XM - (cx + 40)))
    right = np.minimum(sd_box(XM, YM, cx - 40, yr, pfx1, bot),
                       np.maximum(np.maximum(sd_ell(XM, YM, (cx, yr), pl[2] - cx, b_r * ASPECT),
                                             (cx - 40) - XM), YM - yr))
    d_main = np.minimum(left, right)
    if glass:
        wl = [T(p) for p in ((pfx0 - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30))]
        wr = [(2 * cx - x, y) for x, y in wl]
        d_apron = np.minimum(sd_poly(XM, YM, wl), sd_poly(XM, YM, wr))
    else:
        d_apron = ay * ASPECT - YM
    d_main = np.maximum(d_main, -d_apron)
    # a caution band on the floor along the apron: the last thing under the flippers
    hz = aa(np.maximum(d_apron - 7.5, 2.0 - d_apron)) * (XM > pfx0) * (XM < pfx1) * (YM > (ay - 30) * ASPECT)
    cv.paint(FULL, hz, np.where((np.mod(XM + YM, 7.0) < 3.5)[..., None], col("brass", 1), col("hull", 0)))
    cv.paint(FULL, aa(np.abs(d_apron - 8.2) - 0.4) * (XM > pfx0) * (XM < pfx1) * (YM > (ay - 30) * ASPECT),
             col("brass", 2))
    d_in = np.minimum(d_main, sd_box(XM, YM, pl[0], yr - 4, pl[2], pl[3] * ASPECT))
    d_out = -d_in
    ext = deck(np.random.default_rng(SEED + 1), [0, 0, 1], [0.5, 0.2, 0.3], rich=True, ramp="wall", alts=alts)
    ext[(np.arange(H)[:, None] + np.arange(W)[None]) % 2 == 0] *= 0.86      # a woven tooth: not floor
    for x_, y_, m_, a_from, a_to in alts:                 # lettering the small cards leave off
        cv.alt_from[y_:y_ + m_.shape[0], x_:x_ + m_.shape[1]][m_] = a_from
        cv.alt_to[y_:y_ + m_.shape[0], x_:x_ + m_.shape[1]][m_] = a_to
    ext = up(ext)
    cv.paint(FULL, aa(d_out), ext, cover=True)
    # the hull outside the rail: a flange with a bolt circle, and a running light in each top corner
    cv.paint(FULL, aa(np.abs(d_out + 7.0) - 0.45) * aa(d_out + 5.5), col("hull", 0))
    cv.paint(FULL, aa(np.abs(d_out + 8.0) - 0.45) * aa(d_out + 5.5), col("wall", 2))
    dw_ = d_out.reshape(H, S, W, S).mean((1, 3))
    bolt = (np.abs(dw_ + 11.0) < 0.75) & ((np.arange(W)[None] % 9 == 4) | (np.arange(H)[:, None] % 8 == 4))
    cv.stamp(0, 0, bolt, col("wall", 4))
    cv.stamp(0, 1, bolt, col("hull", 0))
    for lx_, ly_ in ((pfx0 + 13, arch_top + 9), (pl[2] - 12, arch_top + 10)):
        ls_ = bwin([(lx_, ly_)], 10)
        rl_ = np.hypot(XM[ls_] - lx_, YM[ls_] - ly_ * ASPECT)
        cv.paint(ls_, aa(rl_ - 6.2), col("hull", 0))
        cv.paint(ls_, aa(np.abs(rl_ - 5.0) - 0.7), col("wall", 4))
        cv.paint(ls_, aa(rl_ - 3.4), rc("cyan", 0.95 - 0.22 * rl_))
    band = np.maximum(d_out, -(d_out + 4.2))
    cv.metal(FULL, band, ao=0.6)
    if glass:
        for nx0, nw in ((pfx0 + 7, 61), (pfx1 - 65, 58)):   # two name plates, clear of the fittings
            cv.stamp(int(nx0), H - 12, np.ones((10, nw), bool), col("hull", 0))
            cv.stamp(int(nx0) + 1, H - 11, np.ones((8, nw - 2), bool), col("wall", 0))
        cv.read_text(pfx0 + 10, H - 9, "FLOPPY FLIPPER", col("wall", 3))
        cv.read_text(int(pfx1 - 10 - text_mask("EVENT HORIZON").shape[1]), H - 9, "EVENT HORIZON", col("wall", 3))
    if glass:                                             # the drain between the apron's wedges
        ds = mwin(125, ay - 4, 175, H)
        g = smooth(ay - 6, ay + 10, YM[ds] / ASPECT)
        cv.paint(ds, g, (0, 0, 0))

    def capsule(a, b, r, **kw):
        a, b = T(a), T(b)
        sl = bwin([(a[0], a[1] / ASPECT), (b[0], b[1] / ASPECT)], r + 5)
        cv.metal(sl, sd_seg(XM[sl], YM[sl], a, b) - r, **kw)

    def post(p, r=3.0):
        sl = bwin([p], r + 5)
        cv.metal(sl, sd_circle(XM[sl], YM[sl], T(p), r), top=0.95, bevel=2.2)

    # the orbit lanes' inner guides
    for side in (0, 1):
        og = orbit_guide(L, side)
        sl = bwin(og, 8)
        cv.metal(sl, sd_pline(XM[sl], YM[sl], [T(p) for p in og]) - 2.0)
        post((og[0][0], og[0][1] - 1), 3.0)
        post((og[-1][0], og[-1][1] + 1), 3.0)
    # the top lanes' guides
    lanes = L["top_lanes"]
    step = lanes[1][0] - lanes[0][0]
    for i in range(len(lanes) + 1):
        gx = lanes[0][0] - step / 2 + i * step
        ly = lanes[0][1]
        capsule((gx, ly - 6), (gx, ly + 6), 6.0, top=0.42, bevel=2.4)
    # the plunger lane's gate
    capsule(((pfx1 + pl[0]) / 2.0, pl[1] + 2), ((pfx1 + pl[0]) / 2.0, pl[1] + 3), (pl[0] - pfx1) / 2.0)
    # slingshots: a rubber band round three posts, a plastic over them
    sling_faces = []
    for tri in (sl_l, sl_r):
        sl = bwin(tri, 8)
        d = sd_poly(XM[sl], YM[sl], [T(p) for p in tri]) - 2.0
        cv.metal(sl, d, top=0.95, bevel=1.3)
        sling_faces.append((sl, d, tri))
    for tri in (sl_l, sl_r):
        for p in tri:
            post(p, 2.7)
    # inlane guides and the dividers between inlane and outlane
    fmid = ((L["flippers"][0][0][0] + L["flippers"][1][0][0]) / 2.0, L["flippers"][0][1][1])
    for side in (0, 1):
        p0, p1, p2 = divider(L, side)
        sl = bwin([p0, p1, p2], 8)
        cv.metal(sl, sd_pline(XM[sl], YM[sl], [T(p0), T(p1), T(p2)]) - 1.5)
        post(p0, 2.0)
    # a one-way wire scoop at the foot of each orbit lane
    for side in (0, 1):
        arc = foot_arc(L, side)
        if arc:
            sl = bwin(arc, 6)
            cv.metal(sl, sd_pline(XM[sl], YM[sl], [T(p) for p in arc]) - 1.0, top=0.85, bevel=0.9, ao=0.45)
            post(arc[0], 2.0)
            post(arc[-1], 1.6)
    # the third flipper's feed: a wall the right-hand stand-ups hang on; the lane is behind it
    fw0, fw1 = L["feed_wall"]
    capsule(fw0, fw1, 1.6)
    post(fw0, 2.6)
    # the kickback: a small sprung chevron at the foot of the left outlane
    kx, ky = L["kickback"]
    sl = bwin([(kx - 7, ky - 3), (kx + 7, ky + 5)], 5)
    cv.metal(sl, sd_pline(XM[sl], YM[sl], [T((kx - 6, ky + 3)), T((kx, ky - 1)), T((kx + 6, ky + 3))]) - 1.3,
             top=0.8)
    # spinners: a plate across each orbit's mouth
    for sx, sy in L["spinners"]:
        capsule((sx - 8, sy), (sx + 8, sy), 1.1, top=0.9, ao=0.4)
    # stand-up targets: a bracket; the face in front of it is the target's lamp
    standups = []
    for x, y in L["standups"]:
        p, f = T((x, y)), T(fmid)
        ln = math.hypot(f[0] - p[0], f[1] - p[1])
        nx, ny = (f[0] - p[0]) / ln, (f[1] - p[1]) / ln
        if y < hy + 60:                                   # the pair by the hole face it squarely
            nx, ny = (-1.0 if x > hx else 1.0), 0.0
        tx, ty = -ny, nx
        a = (p[0] - 2.2 * nx - 5 * tx, p[1] - 2.2 * ny - 5 * ty)
        b = (p[0] - 2.2 * nx + 5 * tx, p[1] - 2.2 * ny + 5 * ty)
        sl = bwin([(x, y)], 12)
        cv.metal(sl, sd_seg(XM[sl], YM[sl], a, b) - 1.7, top=0.35, bevel=1.2)
        standups.append(((p[0] + 1.3 * nx - 5 * tx, p[1] + 1.3 * ny - 5 * ty),
                         (p[0] + 1.3 * nx + 5 * tx, p[1] + 1.3 * ny + 5 * ty)))
    # bumpers: a bright skirt; the body inside it is cycle and lamp
    for b in L["bumpers"]:
        sl = bwin([b], L["bumper_r"] + 6)
        r = np.hypot(XM[sl] - T(b)[0], YM[sl] - T(b)[1])
        cv.metal(sl, np.abs(r - (L["bumper_r"] - 0.7)) - 0.85, top=0.9, bevel=1.0, ao=0.6)
    # wormholes: a scoop with a horseshoe behind it
    scoops = []
    for name, wp in L["wormholes"].items():
        w_, f = T(wp), T(fmid)
        ln = math.hypot(w_[0] - f[0], w_[1] - f[1])
        nx, ny = (w_[0] - f[0]) / ln, (w_[1] - f[1]) / ln
        sl = bwin([wp], 20)
        X, Y = XM[sl], YM[sl]
        r = np.hypot(X - w_[0], Y - w_[1])
        back = (X - w_[0]) * nx + (Y - w_[1]) * ny
        d = np.maximum(np.abs(r - (L["wormhole_r"] + 2.4)) - 1.2, -(back - 6.0))
        cv.metal(sl, d, top=0.8, ao=0.3)
        np.maximum(cv.keyed[sl], aa(d), out=cv.keyed[sl])     # the guard behind the mouth: bright metal on VGA, and in
        scoops.append((name, wp, (nx, ny)))                   # the CGA's dither it was lost in the spiral round it
    # the plunger's cap: 14 pixels wide about the lane's centre line, so that cap, rod and spring
    # all lie in the 16 pixels from x = pl[0] + 4 (300 to 316: four bytes on every card), which is
    # all that the plunger's poses redraw (sim/props.py)
    pcx = (pl[0] + pl[2]) / 2.0
    sl = mwin(pl[0], pl[3] - 44, pl[2], pl[3] - 30)
    cv.metal(sl, sd_box(XM[sl], YM[sl], pcx - 5.5, (pl[3] - 40) * ASPECT, pcx + 5.5, (pl[3] - 36) * ASPECT) - 1.0,
             top=0.85, ao=0.4)

    cv.flush_walls()

    # ------------------------------------------- 5. things over the metal --
    for sl, d, tri in sling_faces:                        # the slings' plastics
        X, Y = XM[sl], YM[sl]
        a = aa(d + 2.6)
        gcx, gcy = sling_star(tri)
        rr = np.hypot(X - gcx, Y - gcy)
        cv.paint(sl, a, rc("red", 0.62 - 0.035 * rr), cover=True)
        cv.wall[sl] *= 1 - a                              # only the rubber is wall
        cv.paint(sl, aa(np.abs(d + 2.6) - 0.45) * (d < -1.5), col("red", 0))
        ray = np.abs(np.mod(np.arctan2(Y - gcy, X - gcx) + math.pi / 8, math.pi / 4) - math.pi / 8) * rr
        inb = sd_poly(X, Y, [T(p) for p in tri]) < -STAR_CLEAR      # nothing of the starburst near the band
        cv.paint(sl, a * aa(ray - 0.5) * (rr > 3.5) * (rr < STAR_RAY) * inb, col("warm", 5))
        cv.paint(sl, a * aa(rr - 3.0), col("warm", 6))
    for b in L["bumpers"]:                                # the bumpers' dark bodies
        sl = bwin([b], L["bumper_r"] + 2)
        r = np.hypot(XM[sl] - T(b)[0], YM[sl] - T(b)[1])
        cv.paint(sl, aa(r - (L["bumper_r"] - 1.5)), col("red", 0), cover=True)
    for name, wp, n in scoops:                            # the scoops' mouths, in a dark dial
        sl = bwin([wp], WORM_R + 4)
        r = np.hypot(XM[sl] - T(wp)[0], YM[sl] - T(wp)[1])
        dial = aa(r - WORM_R) * (cv.cover[sl] < 0.5)
        cv.paint(sl, dial, col("space", 0))
        cv.paint(sl, aa(np.abs(r - WORM_R) - 0.7) * (cv.cover[sl] < 0.5), col("cyan", 1))
        cv.paint(sl, aa(r - L["wormhole_r"] - 0.4), col("cyan", 2), cover=True)
        cv.paint(sl, aa(r - L["wormhole_r"] + 1.2), (0, 0, 0), cover=True)
    for sx, sy in L["spinners"]:                          # the spinners' flags
        cv.stamp(int(sx) - 2, int(sy) - 1, np.ones((2, 4), bool), col("red", 3), cover=True)
    # the plunger: rod, spring, lane marks
    for j in range(int(pl[1]) + 30, int(pl[3]) - 70, 26):
        m = np.array([[c == "1" for c in r] for r in ("0001000", "0011100", "0110110", "1100011")])
        cv.stamp(int(pcx) - 3, j, m, col("hull", 3))
    rod = mwin(pcx - 1, pl[3] - 36, pcx + 1, pl[3])
    cv.paint(rod, np.ones(cv.rgb[rod].shape[:2], np.float32), col("brass", 2))
    for j in range(int(pl[3]) - 34, int(pl[3]) - 1, 3):
        cv.stamp(int(pcx) - 5, j, np.ones((1, 10), bool), col("wall", 3))
        cv.stamp(int(pcx) - 5, j + 1, np.ones((1, 10), bool), col("wall", 1))
    # the pull's notches: a brass mark each side of the lane where the cap's top edge stands as
    # the pull goes from one notch to the next (PLUNGER_TRAVEL lines of pull, four notches)
    for k_ in (1, 2, 3):
        j = int(pl[3]) - 41 + 1 + k_ * PLUNGER_TRAVEL // 4
        cv.stamp(int(pl[0]) + 1, j, np.ones((1, 2), bool), col("brass", 3))
        cv.stamp(int(pl[2]) - 2, j, np.ones((1, 2), bool), col("brass", 3))
    # the one-way gate at the top of the plunger lane
    if L.get("gate_arc"):                                 # a sprung wire along the mirror of the left arch
        ga = gate_arc(L)
        gs = bwin(ga, 5)
        gd = sd_pline(XM[gs], YM[gs], [T(p) for p in ga]) - 0.6
    else:
        gs = mwin(pfx1 - 2, pl[1] - 16, pl[2] + 2, pl[1] + 6)
        gd = sd_seg(XM[gs], YM[gs], T((pfx1 + 3, pl[1] + 1)), T((pl[2] - 2, pl[1] - 10))) - 0.6
    cv.paint(gs, aa(gd - 0.7) * 0.8, (0, 0, 0.02))
    cv.paint(gs, aa(gd), col("brass", 3), cover=True)
    # the black hole itself: the shadow, and the ring of light round it
    hs = bwin([L["hole"]], L["hole_r"] + 6)
    rr = np.hypot(XM[hs] - hc[0], YM[hs] - hc[1])
    cv.paint(hs, aa(rr - (L["hole_r"] + 2.0)), (0, 0, 0))
    hw_ = bwin([L["hole"]], L["hole_r"] + 5, "w")
    rw_ = np.hypot(XW[hw_] - hc[0], YW[hw_] - hc[1])
    cv.stamp(hw_[1].start, hw_[0].start, (rw_ >= L["hole_r"] + 1.9) & (rw_ < L["hole_r"] + 3.3), col("warm", 6))
    cv.stamp(hw_[1].start, hw_[0].start, rw_ < L["hole_r"] + 1.9, (0, 0, 0))

    # the HORIZON bank's ground: one flat colour, so the targets can be palette poses
    dr = L["drops"]
    strip = wwin(dr[0][0] - 4, dr[0][1] - 4, dr[0][0] + 7, dr[-1][1] + 9 + 4)
    cv.stamp(strip[1].start, strip[0].start, np.ones((strip[0].stop - strip[0].start,
                                                      strip[1].stop - strip[1].start), bool), col("hull", 1))

    # ------------------------------------------------ 5b. the displays' frames
    # (before the ramp: a frame is set into the floor, and the ramp and its shadow pass OVER
    # whatever they reach. The upper display stands between the ramp's two legs, clear of both)
    for i, (x0, y0, x1, y1) in enumerate(disp):
        fw = 4 if glass else 3
        sl = mwin(x0 - fw - 1, y0 - fw - 1, x1 + fw + 1, y1 + fw + 1)
        X, Y = XM[sl], YM[sl]
        d = sd_box(X, Y, x0 - fw + 1, (y0 - fw + 1.5) * ASPECT, x1 + fw - 1, (y1 + fw - 1.5) * ASPECT) - 1.0
        gy_, gx_ = np.gradient(d, DY, DX)
        lit = -(gx_ * 0.55 + gy_ * 0.83) / (np.hypot(gx_, gy_) + 1e-6)
        cv.paint(sl, aa(d - 0.8), (0, 0, 0.02))
        cv.paint(sl, aa(d), rc("brass", 0.55 + 0.4 * lit * smooth(2.2, 0.2, -d)), cover=True)
        inner = sd_box(X, Y, x0 - 1, (y0 - 1) * ASPECT, x1 + 1, (y1 + 1) * ASPECT)
        cv.paint(sl, aa(inner), (0, 0, 0), cover=True)
        for sx_, sy_ in ((x0 - fw + 1, y0 - fw + 1), (x1 + fw - 3, y0 - fw + 1), (x0 - fw + 1, y1 + fw - 3),
                         (x1 + fw - 3, y1 + fw - 3)):
            cv.stamp(int(sx_), int(sy_), np.ones((2, 2), bool), col("brass", 0))

    # ------------------------------------------------------------ 6. the ramp
    solid, wire = ramp_line(L)
    rw = float(L.get("ramp_w", 9.2))                     # rail centre to the ramp's centre line
    rs = bwin(L["ramp"], 30)
    X, Y = XM[rs], YM[rs]

    def cut(p, q):                                        # > 0 on q's side of a line across p
        ln = math.hypot(q[0] - p[0], q[1] - p[1])
        return ((X - p[0]) * (q[0] - p[0]) + (Y - p[1]) * (q[1] - p[1])) / ln

    d_s, s_s = pline_st(X, Y, solid)
    # THE MOUTH IS THE RAMP'S OWN RAILS, FLARED (ramp_rails): each rail runs on down past the
    # ramp's last bend and opens to its funnel guide, so there is ONE violet line a side from
    # the mouth's post to the wire rail, and the bed and its bars run down between them to the
    # sill. (The funnel was a second, straight pair of rods laid beside the ramp's rails, with a
    # post where each stopped: 7 pixels off the rails at their upper ends, over the orbit lane.)
    e0, md, mp_, (m_l, m_r, len_l, len_r) = ramp_mouth(L)
    m_len = max(len_l, len_r)
    s_r, t_r, half, lat, span, rail = ramp_rails(L, X, Y)
    bed = np.maximum(lat + 0.8, -span)
    # the ramp RISES from the deck: its shadow falls on the floor beside it, further off the
    # higher it is. The bed is the ramp's own colour all the way down - thinner toward the
    # mouth, where it is a clear apron and what lies under it still shows - and a dither of
    # the bed's colour is laid over the apron at world resolution, so the reduction to 64
    # colours cannot wash it back into the deck
    rise = np.clip(s_r / max(m_len, 1.0), 0.0, 1.0) if m_len else np.ones(X.shape, np.float32)
    shx, shy = int(round(3.0 / DX)), int(round(4.0 / DY))
    shadow = np.roll(np.roll(aa(bed) * (0.25 + 0.75 * rise), shy, 0), shx, 1) * (1 - aa(bed))
    cv.paint(rs, shadow * 0.55, (0, 0, 0.02))
    cv.paint(rs, aa(bed) * (0.30 + 0.20 * rise), col("violet", 0))
    if m_len:
        wx_, wy_ = np.floor(X / 1.0).astype(np.int32), np.floor(Y / ASPECT).astype(np.int32)
        weave = ((wx_ + wy_) % 2 == 0) & ((wy_ % 2 == 0) | (rise > 0.45))
        cv.paint(rs, aa(bed + 0.6) * weave * (rise < 0.999) * (0.46 + 0.30 * rise), col("violet", 1))
    cv.paint(rs, aa(rail - 1.2) * 0.55, (0, 0, 0.03))
    gy_r, gx_r = np.gradient(lat, DY, DX)                 # (out of the channel, square to the rail)
    # (THE COVER LAYER, Canvas.over: a ball on the floor passes under a rail from where the rail has
    # left the deck - ramp_lift(). The sill, the posts and each rail's first units stand ON the deck)
    cv.paint(rs, aa(rail), rc("violet", 0.72 + 0.28 * np.clip(-lat / 1.0, -1, 1) * np.sign(gx_r * 0.55 + gy_r * 0.83)),
             cover=True, over=ramp_lift(L, s_r))
    if m_len:
        # the sill: a lip of the ramp's own violet across the whole mouth, from guide to guide, a
        # line of shadow under it - where the ball leaves the deck (not steel: steel is a wall on
        # this table). A post ends each guide there, and nowhere else: up the ramp a guide simply
        # IS the rail
        wide = np.where(t_r >= 0, m_r, m_l) + 8.8
        sill = np.maximum(np.abs(s_r + 3.0) - 1.2, np.abs(t_r) - wide)
        cv.paint(rs, np.roll(aa(sill), int(round(2.0 / DY)), 0) * 0.55, (0, 0, 0.02))
        cv.paint(rs, aa(sill - 0.6), (0, 0, 0.03))
        cv.paint(rs, aa(sill), rc("violet", 0.86 - 0.22 * np.clip((s_r + 3.0) / 1.2, -1, 1)), cover=True)
        for sg_, hw in ((1, m_r + 8.8), (-1, m_l + 8.8)):
            pp, pr = (e0[0] + sg_ * mp_[0] * hw - md[0] * 3.0, e0[1] + sg_ * mp_[1] * hw - md[1] * 3.0), 2.6
            dp = np.hypot(X - pp[0], Y - pp[1]) - pr
            cv.paint(rs, np.roll(np.roll(aa(dp), shy, 0), shx, 1) * 0.5, (0, 0, 0.02))
            cv.paint(rs, aa(dp - 0.8), (0, 0, 0.03))
            cv.paint(rs, aa(dp), rc("violet", 0.92 - 0.30 * np.clip((X - pp[0] + Y - pp[1]) / (2 * pr), -1, 1)), cover=True)
    else:
        mouth = np.maximum(np.abs(s_r) - 1.3, d_s - (rw + 1.0))
        cv.paint(rs, aa(mouth - 0.7), (0, 0, 0.03))
        cv.paint(rs, aa(mouth), col("brass", 3), cover=True)
    d_w, s_w = pline_st(X, Y, wire)
    g0, g1 = cut(wire[0], wire[1]), cut(wire[-1], wire[-2])
    inw = np.minimum(g0, g1 + 2)
    wires = np.maximum(np.abs(d_w - 3.8) - 0.6, -inw)
    hoop = np.maximum(np.abs(np.mod(s_w + 9, 30.0) - 1.0) - 0.6, d_w - 4.4)
    hoop = np.maximum(hoop, -inw)
    cv.paint(rs, aa(np.minimum(wires, hoop) - 0.8) * 0.7, (0, 0, 0.03))
    land = (g1 >= RAMP_LAND).astype(np.float32)           # (the cover layer: the wire's last units are on the deck)
    cv.paint(rs, aa(hoop), col("violet", 2), cover=True, over=land)
    cv.paint(rs, aa(wires), col("violet", 3), cover=True, over=land)

    # --------------------------------------------------- 8. labels: cycles --
    free = cv.cover_w() < 0.35
    spv = space_vis.reshape(H, S, W, S).mean((1, 3))
    lab = cv.lab
    # the accretion disk: the index is the phase along a three-armed spiral
    D0 = cv.cycle("accretion disk", wave([(0, (58, 8, 6)), (0.30, (150, 40, 8)), (0.66, (240, 126, 20)),
                                           (1, (255, 238, 156))], 16, 1.35), turn=-1)
    ds_ = bwin([L["hole"]], L["disk_r"] + 2, "w")
    X, Y = XW[ds_], YW[ds_]
    r = np.hypot(X - hc[0], Y - hc[1])
    th = np.arctan2(Y - hc[1], X - hc[0])
    nz = n4.reshape(H, S, W, S).mean((1, 3))[ds_]
    by4 = BAYER4[(np.arange(ds_[0].start, ds_[0].stop) % 4)[:, None], (np.arange(ds_[1].start, ds_[1].stop) % 4)[None]]
    ph = 3 * th / (2 * math.pi) + 1.75 * np.log(np.maximum(r, 1) / 8.0) + 0.9 * (nz - 0.5)
    idx = (np.floor(ph * 16).astype(np.int32) % 16).astype(np.uint8)
    r_in, r_out = L["hole_r"] + 3.3, float(L["disk_r"])
    keep = (r > r_in) & (r < r_out) & ((1 - smooth(0.62 * r_out, r_out, r) ** 1.1) > by4)
    hot = (r > r_in) & (smooth(r_in + 7.5, r_in, r) * 0.9 > np.roll(by4, 2, 1))
    lab[ds_][keep & ~hot] = D0 + idx[keep & ~hot]
    cv.stamp(ds_[1].start, ds_[0].start, hot, col("warm", 6))
    # bumpers: a gradient that winds out of each one
    B0 = cv.cycle("bumper gradient", wave([(0, (132, 14, 22)), (0.5, (250, 120, 24)), (1, (255, 244, 150))], 8, 1.0))
    for i, b in enumerate(L["bumpers"]):
        sl = bwin([b], L["bumper_r"] + 4, "w")
        X, Y = XW[sl], YW[sl]
        r = np.hypot(X - T(b)[0], Y - T(b)[1])
        th = np.arctan2(Y - T(b)[1], X - T(b)[0])
        f = 0.5 * (r - 6.2) / 5.2 + th / (2 * math.pi) + i / 3.0
        m = (r >= 6.2) & (r < L["bumper_r"] - 1.5)
        lab[sl][m] = B0 + (np.floor(f * 8).astype(np.int32) % 8)[m]
    # wormholes: a two-armed spiral round each mouth, both from one run
    W0 = cv.cycle("wormhole pulse", wave([(0, (4, 14, 40)), (0.5, (58, 40, 168)), (1, (136, 255, 242))], 8, 1.7),
                  turn=-1)
    for name, wp, n in scoops:
        sl = bwin([wp], WORM_R + 2, "w")
        X, Y = XW[sl], YW[sl]
        r = np.hypot(X - T(wp)[0], Y - T(wp)[1])
        th = np.arctan2(Y - T(wp)[1], X - T(wp)[0])
        f = (r - L["wormhole_r"]) / 13.0 + th / math.pi  # two arms, wide enough to read as arms
        m = (r >= L["wormhole_r"] + 0.6) & (r < WORM_R - 1.2) & free[sl]
        lab[sl][m] = W0 + (np.floor(f * 8).astype(np.int32) % 8)[m]
    # the orbit chase: chevrons up each lane, lights over the arch
    C0 = cv.cycle("orbit chase", [(0, 14, 24)] * 4 + [(0, 28, 44), (10, 70, 96), (40, 150, 190), (130, 232, 255)])
    chev = np.array([[c == "1" for c in r_] for r_ in ("000010000", "000111000", "001101100", "011000110",
                                                       "110000011")])
    n_ch = 0
    for o in L["orbits"]:
        ocx = int((o[0] + o[2]) / 2) - 4
        for i, y in enumerate(range(int(o[3]) - 16, int(o[1]) + 4, -10)):
            v = lab[y:y + 5, ocx:ocx + 9]
            v[chev & free[y:y + 5, ocx:ocx + 9]] = C0 + i % 8
            n_ch = max(n_ch, i + 1)
    for sgn in (-1, 1):                                   # along the arch, both ways to the apex
        a_, b_ = (cx - pfx0 - 6, b_l - 5.0) if sgn < 0 else (pl[2] - cx - 6, b_r - 5.0)
        ycen = arch_top + (b_l if sgn < 0 else b_r)
        for i in range(60):
            t = math.radians(4 + i * (5.2 if sgn < 0 else 4.4))
            if t > math.radians(86):
                break
            x, y = int(cx + sgn * a_ * math.cos(t)), int(ycen - b_ * math.sin(t))
            if 0 <= x < W - 1 and 0 <= y < H - 1 and free[y:y + 2, x:x + 2].all():
                lab[y:y + 2, x:x + 2] = C0 + (n_ch + i) % 8
    # the ramp's energy: bars across the bed, beads down the wire
    R0 = cv.cycle("ramp flow", [(40, 28, 96)] * 4 + [(52, 40, 124), (80, 76, 188), (124, 156, 240),
                                                     (176, 230, 255)])
    rsw = bwin(L["ramp"], 12, "w")
    X, Y = XW[rsw], YW[rsw]
    d1, s1 = pline_st(X, Y, solid)
    ok = (np.minimum(((X - solid[0][0]) * (solid[1][0] - solid[0][0]) + (Y - solid[0][1]) * (solid[1][1] - solid[0][1])),
                     ((X - solid[-1][0]) * (solid[-2][0] - solid[-1][0]) + (Y - solid[-1][1]) * (solid[-2][1] - solid[-1][1])))
          > 0)
    m = ok & (d1 < 5.0) & (np.mod(s1, 6.0) < 2.5)
    lab[rsw][m] = R0 + (np.floor(s1 / 6.0).astype(np.int32) % 8)[m]
    d2, s2 = pline_st(X, Y, wire)
    okw = ((X - wire[0][0]) * (wire[1][0] - wire[0][0]) + (Y - wire[0][1]) * (wire[1][1] - wire[0][1])) > 0
    m = okw & (d2 < 1.1) & (np.mod(s2, 6.0) < 2.6) & (s2 < s2.max() - 4)
    off = int(s_s.max() / 6.0) + 1
    lab[rsw][m] = R0 + ((np.floor(s2 / 6.0).astype(np.int32) + off) % 8)[m]
    # twinkling stars, in what space still shows
    T0 = cv.cycle("starfield twinkle", [tuple(40 + (v * np.array((215, 222, 255)) * 0.84)) for v in
                                        (1.0, 0.50, 0.22, 0.42, 0.78, 0.30, 0.12, 0.60)])
    okst = (spv > 0.9) & free & (lab == 0)
    okst &= (np.hypot(XW - hc[0], YW - hc[1]) > L["disk_r"] + 3)
    ys, xs = np.nonzero(okst)
    pick = rng.choice(len(ys), size=min(150, len(ys)), replace=False)
    for k_, j in enumerate(pick):
        y, x = int(ys[j]), int(xs[j])
        lab[y, x] = T0 + k_ % 8
        if k_ % 6 == 0:
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + ddy, x + ddx
                if 0 <= yy < H and 0 <= xx < W and okst[yy, xx] and lab[yy, xx] == 0:
                    lab[yy, xx] = T0 + (k_ + 2) % 8

    # ------------------------------------- 8b. the lower table's lights --
    # Nothing here adds a colour: every pixel takes an index of a cycle that is already turning.
    okl = free & (lab == 0)

    def dot(x, y, c, n=2):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W - n and 0 <= y < H - n and okl[y:y + n, x:x + n].all():
            lab[y:y + n, x:x + n] = c
            return True
        return False

    for side in (0, 1):                                   # running lights inside each inlane guide
        sg_ = 1 if side == 0 else -1
        pts_ = divider(L, side)
        i_ = 0
        for a_, b_ in zip(pts_[:-1], pts_[1:]):
            ln_ = math.hypot(b_[0] - a_[0], (b_[1] - a_[1]) * ASPECT)
            for k_ in range(int(ln_ // 6) + 1):
                t_ = k_ * 6 / max(ln_, 1e-6)
                if dot(a_[0] + (b_[0] - a_[0]) * t_ + sg_ * 5, a_[1] + (b_[1] - a_[1]) * t_ - 3, C0 + i_ % 8):
                    i_ += 1
    for sg_ in (1, -1):                                   # ... along the apron's caution band, toward the drain
        for k_ in range(20):
            x_ = pfx0 + 4 + k_ * 6
            y_ = ay - 22 + (x_ - (pfx0 - 12)) * 24.0 / (125 - (pfx0 - 12)) + 4
            dot(x_ if sg_ > 0 else 2 * cx - x_ - 2, y_, C0 + k_ % 8)
    for k_ in range(14):                                  # ... and up the plunger lane
        dot((pl[0] + pl[2]) / 2.0 - 1, pl[3] - 40 - k_ * 10, C0 + k_ % 8)
    for tri in (sl_l, sl_r):                              # the slingshots' starbursts burn on the bumpers' gradient
        m_, rr_ = star_mask(XW, YW, tri)                  # at the incentre, clear of the rubber (sling_star)
        m_ &= lab == 0
        lab[m_] = B0 + (7 - np.floor(rr_[m_] * 0.9).astype(np.int32)) % 8
    rl = np.random.RandomState(11)                        # the station's status lights: the twinkle
    yl_, xl_ = np.nonzero(okl & (lab == 0) & (YW > 452 * ASPECT) & (YW < 588 * ASPECT) &
                          ~((XW > 84) & (XW < 220) & (YW > 444 * ASPECT) & (YW < 500 * ASPECT)))
    for k_, j in enumerate(rl.choice(len(yl_), size=min(34, len(yl_)), replace=False)):
        y_, x_ = int(yl_[j]), int(xl_[j])
        lab[y_, x_] = T0 + k_ % 8
        if x_ + 1 < W and okl[y_, x_ + 1] and lab[y_, x_ + 1] == 0:
            lab[y_, x_ + 1] = T0 + k_ % 8

    # ---------------------------------------------------- 9. labels: lamps --
    def circ(name, group, p, r, on, lit, **k):
        sl = bwin([p], r + 3, "w")
        return cv.lamp(name, group, sl, sd_circle(XW[sl], YW[sl], T(p), r), on, lit, free=free, **k)

    def rbox(name, group, p, hw, hh, on, lit, rad=1.5, word=None, **k):
        sl = wwin(p[0] - hw - 3, p[1] - hh - 3, p[0] + hw + 3, p[1] + hh + 3)
        d = sd_box(XW[sl], YW[sl], p[0] - hw + rad, (p[1] - hh) * ASPECT + rad, p[0] + hw - rad,
                   (p[1] + hh) * ASPECT - rad) - rad
        hole = None
        if word:
            tm = text_mask(word)
            hole = np.zeros(d.shape, bool)
            ox = int(round(p[0] - tm.shape[1] / 2.0)) - sl[1].start
            oy = int(round(p[1] - 2.5)) - sl[0].start
            hole[oy:oy + 5, ox:ox + tm.shape[1]] = tm
            cv.stamp(sl[1].start, sl[0].start, hole, (0, 0, 0.02))
            cv.ink[sl][hole] = 2 if lit else 4            # dark on a lit insert, coloured on a dark one
        return cv.lamp(name, group, sl, d, on, lit, free=free, hole=hole, **k)

    def hexa(name, group, p, r, on, lit, **k):
        sl = bwin([p], r + 4, "w")
        ax, ay_ = np.abs(XW[sl] - p[0]), np.abs(YW[sl] - p[1] * ASPECT)
        return cv.lamp(name, group, sl, np.maximum(ax * 0.866 + ay_ * 0.5, ay_) - r, on, lit, free=free, **k)

    def diamond(name, group, p, r, on, lit, **k):
        sl = bwin([p], r + 4, "w")
        d = (np.abs(XW[sl] - p[0]) + np.abs(YW[sl] - p[1] * ASPECT)) * 0.7071 - r
        return cv.lamp(name, group, sl, d, on, lit, free=free, **k)

    def arrow(name, group, p, u, ln, wd, on, lit, **k):
        c = T(p)
        un = math.hypot(u[0], u[1])
        ux, uy = u[0] / un, u[1] / un
        pts_ = [(c[0] + ux * ln / 2, c[1] + uy * ln / 2),
                (c[0] - ux * ln / 2 - uy * wd / 2, c[1] - uy * ln / 2 + ux * wd / 2),
                (c[0] - ux * ln / 6, c[1] - uy * ln / 6),
                (c[0] - ux * ln / 2 + uy * wd / 2, c[1] - uy * ln / 2 - ux * wd / 2)]
        sl = bwin([p], max(ln, wd) / 2 + 3, "w")
        return cv.lamp(name, group, sl, sd_poly(XW[sl], YW[sl], pts_), on, lit, free=free, **k)

    CY, VI, GR, RD, AM, WH, MG, YE, TE = ((120, 236, 255), (190, 150, 255), (110, 255, 150), (255, 84, 64),
                                          (255, 184, 48), (240, 244, 255), (255, 110, 220), (255, 232, 96),
                                          (70, 238, 214))
    for i, (lx, ly) in enumerate(lanes):
        rbox("top lane %d" % (i + 1), "top lanes", (lx, ly), 4, 6, CY, i == 1, rad=2.0)
    for i, b in enumerate(L["bumpers"]):
        sl = bwin([b], L["bumper_r"] + 5, "w")
        r = np.hypot(XW[sl] - T(b)[0], YW[sl] - T(b)[1])
        d = np.where(r < 5.4, r - 5.4, np.where((r >= L["bumper_r"] + 0.7) & (r < L["bumper_r"] + 2.6), 0.5, 9.0))
        cv.lamp("bumper %d flash" % (i + 1), "bumper flashes", sl, d, (255, 250, 220), i != 1, off=(150, 120, 70),
                halo=1.0, halo_on=(255, 190, 90), halo_off=(40, 6, 12), free=None, bezel=0, kind="bumper")
    for i, ((x, y), ch) in enumerate(zip(dr, L["drop_word"])):
        sl = wwin(x - 4, y, x + 4, y + 9)
        face = np.ones((sl[0].stop - sl[0].start, sl[1].stop - sl[1].start), bool)
        tm = np.zeros_like(face)
        g = text_mask(ch, F5)
        tm[1:8, 2:2 + g.shape[1]] = g
        j = cv.next_lamp
        cv.next_lamp += 2
        lab[sl][face] = j
        lab[sl][tm] = j + 1
        up_ = True
        cv.pal[j], cv.pal[j + 1] = np.array(YE, np.float32), np.array((70, 44, 0), np.float32)
        cv.lamps.append(dict(name="HORIZON %d (%s)" % (i + 1, ch), group="HORIZON drop targets", core=j, halo=j + 1,
                             lit=up_, on=np.array(YE, np.float32), off=R["hull"][1] * 255,
                             halo_on=np.array((70, 44, 0), np.float32), halo_off=R["hull"][3] * 255,
                             pixels=int(face.sum()), pose=True, kind="pose"))
    for i, (a, b) in enumerate(standups):
        sl = bwin([L["standups"][i]], 12, "w")
        cv.lamp("stand-up %d" % (i + 1), "stand-up lamps", sl, sd_seg(XW[sl], YW[sl], a, b) - 1.5, GR, i in (0, 3),
                free=free, halo=1.3, bezel=0, kind="target")
    for i, o in enumerate(L["orbits"]):
        if L.get("orbit_feet"):                               # at the bend's mouth, pointing up the lane
            mp, md = orbit_mouth(L, i)
        else:
            mp, md = ((o[0] + o[2]) / 2.0, o[3] + 22), (0, -1)
        arrow(("left", "right")[i] + " orbit arrow", "orbit, ramp and spinner arrows", mp, md,
              13, 12, CY, i == 0)
    arrow("ramp arrow", "orbit, ramp and spinner arrows", ramp_arrow(L), ramp_arrow(L, True), 14, 12, VI, True)
    for i, (sx, sy) in enumerate(L["spinners"]):
        sgn = 1 if i == 0 else -1
        circ(("left", "right")[i] + " spinner lamp", "orbit, ramp and spinner arrows", (sx, sy + 7),
             3.0, WH, i == 1, halo=1.2)
    for i, a in enumerate((118, 90, 62)):
        t = math.radians(a)
        diamond("lock %d" % (i + 1), "lock lamps", (hx + (Rv + 5.6) * math.cos(t), hy + (Rv + 5.6) * math.sin(t) / ASPECT),
                3.0, RD, i == 0, halo=1.2, bezel=1.1)
    for i, (name, wp, n) in enumerate(scoops):
        p = (wp[0] - n[0] * (WORM_R + 8), wp[1] - n[1] * (WORM_R + 8) / ASPECT)
        arrow("wormhole %s lamp" % name, "wormhole lamps", p, n, 11, 11, TE, i == 0)
    modes = [("TIME", "time dilation", (96, 170, 255)), ("GRAV", "gravity shift", VI), ("DARK", "lights out", WH),
             ("HAWK", "hawking radiation", AM), ("SPAG", "spaghettification", MG)]
    for i, (word, name, c) in enumerate(modes):
        t = math.radians(126 - 18 * i)
        p = (hx + (Rring + 12) * math.cos(t), hy + (Rring + 12) * math.sin(t) / ASPECT)
        hexa("mode: " + name, "mode lamps", p, 5.2, c, i in (0, 3))
        cv.read_text(p[0], p[1] + 9, word, col("hull", 6), centre=True)
    lady = (disp[-1][3] + 12) if glass else sl_l[2][1] - 2
    for i in range(5):
        rbox("bonus %dX" % (i + 2), "bonus ladder", (cx - 40 + 20 * i, lady), 7, 4.5, AM, i < 2, word="%dX" % (i + 2))
    inx = sl_l[0][0] - 10
    outx = (pfx0 + sl_l[0][0] - 24) / 2.0
    lny = sl_l[0][1] + 20
    circ("left inlane", "inlane, outlane, kickback, shoot-again, jackpot", (inx, lny), 4.6, CY, True)
    circ("right inlane", "inlane, outlane, kickback, shoot-again, jackpot", (2 * cx - inx, lny), 4.6, CY, False)
    circ("left outlane", "inlane, outlane, kickback, shoot-again, jackpot", (outx, lny + 8), 4.2, RD, False)
    circ("right outlane", "inlane, outlane, kickback, shoot-again, jackpot", (2 * cx - outx, lny + 8), 4.2, RD, True)
    rbox("kickback", "inlane, outlane, kickback, shoot-again, jackpot", (outx, lny - 14), 5, 5, GR, True, rad=2.0)
    circ("shoot again", "inlane, outlane, kickback, shoot-again, jackpot", (cx, fmid[1] + 17), 5.0, YE, True)       # below the flippers' sweep (it lay in both their boxes)
    t = math.radians(270)
    rbox("jackpot", "inlane, outlane, kickback, shoot-again, jackpot",
         (hx, hy + (Rv + 5.6) * math.sin(t) / ASPECT), 9, 3.2, MG, True, rad=2.0)

    # ------------------------------------------------- 10. the display dots --
    cv.leds = []
    cols_, rows_ = L["display_dots"]
    dl, dg = L["dot_lines"], L["dot_gap"]
    for i, (x0, y0, x1, y1) in enumerate(disp):
        dots = led_scene(min(i, 1), rows_, squat=(dl == 1 and dg == 0))
        px_ = np.repeat(np.repeat(dots, dl + dg, 0), L["dot"], 1)
        lit_ = np.repeat((np.arange((dl + dg) * rows_) % (dl + dg) < dl)[:, None], x1 - x0, 1)
        cv.leds.append(((x0, y0, x1, y1), px_, lit_, dots))
        lab[y0:y1, x0:x1] = LED0
    cv.geo = dict(hc=hc, Rv=Rv, fmid=fmid)
    return cv


# -------------------------------------------------------------- sprites --
def sprites(L, rgb, lab):
    """Flippers at rest and the moon: sprites in the game, drawn in for the previews."""
    alpha = np.zeros((MH, MW), np.float32)

    def paint(sl, a, c):
        a = np.clip(a, 0, 1)
        v = rgb[sl]
        v += (np.asarray(c, np.float32) - v) * a[..., None]
        np.maximum(alpha[sl], a, out=alpha[sl])

    for piv, tip in L["flippers"] + [L["upper_flipper"]]:
        a, b = T(piv), T(tip)
        sl = bwin([piv, tip], 11)
        X, Y = XM[sl], YM[sl]
        vx, vy = b[0] - a[0], b[1] - a[1]
        t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
        fl = min(1.0, math.hypot(vx, vy) / 42.0) ** 0.5
        d = np.hypot(X - (a[0] + t * vx), Y - (a[1] + t * vy)) - (6.6 - 3.2 * t) * fl
        gy, gx = np.gradient(d, DY, DX)
        lit = -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)
        paint(sl, aa(d - 1.0), (0, 0, 0.02))
        paint(sl, aa(d), col("red", 3) * (0.8 + 0.2 * lit[..., None]))
        k = smooth(0, 2.0, -(d + 1.7))
        paint(sl, aa(d + 1.7), rc("wall", 0.72 * k + (0.55 + 0.45 * lit) * (1 - k) + 0.12))
        paint(sl, aa(np.hypot(X - a[0], Y - a[1]) - 2.0), col("wall", 1))
        paint(sl, aa(np.hypot(X - a[0], Y - a[1]) - 1.0), col("wall", 5))
    hc = T(L["hole"])
    t = math.radians(250)
    mc = (hc[0] + L["moon_orbit_r"] * math.cos(t), hc[1] + L["moon_orbit_r"] * math.sin(t))
    mr = L["moon_r"]
    sl = bwin([(mc[0], mc[1] / ASPECT)], mr + 4)
    X, Y = XM[sl], YM[sl]
    r = np.hypot(X - mc[0], Y - mc[1])
    nx, ny = (X - mc[0]) / mr, (Y - mc[1]) / mr
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    lam = np.clip(-0.50 * nx - 0.62 * ny + 0.60 * nz, 0, 1)
    paint(sl, aa(r - mr - 1.0), (0, 0, 0.02))
    shade = 0.12 + 0.95 * lam
    for cxo, cyo, cr in ((-2.5, -1.5, 2.2), (2.2, 2.6, 1.7), (1.5, -3.4, 1.2), (-3.4, 3.2, 1.1)):
        cd = np.hypot(X - mc[0] - cxo, Y - mc[1] - cyo)
        shade = shade - 0.22 * (cd < cr) + 0.16 * ((cd >= cr) & (cd < cr + 0.8) & (X - mc[0] - cxo > 0))
    paint(sl, aa(r - mr), rc("grey", shade))
    cover = alpha.reshape(H, S, W, S).mean((1, 3)) > 0.4
    lab[cover] = 0
    return alpha


# ----------------------------------------------------- VGA: the 64 colours --
def oklab(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((np.maximum(rgb, 0) + 0.055) / 1.055) ** 2.4)
    l_ = np.cbrt(0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2])
    m_ = np.cbrt(0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2])
    s_ = np.cbrt(0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2])
    return np.stack([0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
                     1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
                     0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_], -1).astype(np.float32)


PAL_LAB = oklab(np.array(TABLE, np.float32) / 255.0)


def nearest(lab):
    out = np.zeros(lab.shape[0], np.int32)
    for i in range(0, lab.shape[0], 32768):
        d = ((lab[i:i + 32768, None, :] - PAL_LAB[None]) ** 2).sum(-1)
        out[i:i + 32768] = d.argmin(1)
    return out


def quantise(small, gain=1.0):
    """Match a 320x600 RGB picture to the table colours. `gain` 0 is flat bands;
    1 dithers only the quarter of each step next to a band edge; larger widens it."""
    h, w = small.shape[:2]
    lab = oklab(small.reshape(-1, 3))
    c1 = nearest(lab)
    if gain <= 0:
        return c1.reshape(h, w).astype(np.uint8)
    e = lab - PAL_LAB[c1]
    c2 = nearest(lab + gain * e)
    v = PAL_LAB[c2] - PAL_LAB[c1]
    q = (e * v).sum(-1) / np.maximum((v * v).sum(-1), 1e-9)
    q0 = 0.5 / (1 + gain)
    f = np.clip((q - q0) / (0.5 - q0), 0, 1) * 0.5
    thr = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w].reshape(-1)
    return np.where((c2 != c1) & (f > thr), c2, c1).reshape(h, w).astype(np.uint8)


def reduce2(a):
    return a.reshape(H, S, W, S, -1).mean((1, 3))


def palette(cv, phase=0, lit=None):
    """The 256 colours as 8-bit triples. `phase` turns every cycle; `lit` overrides lamps."""
    pal = np.zeros((256, 3), np.float32)
    pal[:N_TABLE] = TABLE
    for i in range(16):
        v = 40 + 215 * (i / 15.0)
        pal[BALL0 + i] = (v, v, v)
        pal[LED0 + i] = LED_PAL[i]
    for i, c in cv.pal.items():
        pal[i] = c
    if lit is not None:
        for lm in cv.lamps:
            on = lit(lm)
            pal[lm["core"]] = lm["on"] if on else lm["off"]
            pal[lm["halo"]] = lm["halo_on"] if on else lm["halo_off"]
    for name, (a, n) in cv.cycles.items():
        step = phase // 2 if name == "starfield twinkle" else phase
        pal[a:a + n] = np.roll(pal[a:a + n].copy(), step * cv.turn[name], axis=0)
    return np.array([dac(c) for c in pal], np.uint8)


def finish(L, cv, pal, with_sprites, with_leds, gain=1.0):
    """Master RGB (lamps baked in) and the 320x600 index picture."""
    rgb, lab = cv.rgb.copy(), cv.lab.copy()
    for (x0, y0, x1, y1), dots, lit_, _ in cv.leds:          # a dark line between dot rows is plain black
        lab[y0:y1, x0:x1] = np.where(lit_, LED0 + (dots if with_leds else 0), 0)
    u = up(lab)
    m = u > 0
    rgb[m] = pal[u[m]] / 255.0
    if with_sprites:
        cv.sprite = sprites(L, rgb, lab)
    idx = quantise(reduce2(rgb), gain)
    idx[lab > 0] = lab[lab > 0]
    return rgb, idx


# --------------------------------------------------------------- CGA ------
# Each material's pinned run of CGA colours (0 black, 1 cyan, 2 magenta or
# red, 3 white), the slice of the run its ramp is spread over, and its
# pattern. A colour's LEVEL is its place along its material's ramp, so the
# darkest deck plate and the darkest nebula do not land on one speckle.
CGA_RUNS = {
    "black":   ((0,), 0.0, 0.0, "b"),
    "space":   ((0, 1), 0.0, 0.34, "b"),
    "teal":    ((0, 1), 0.06, 1.00, "b"),
    "magenta": ((0, 2), 0.06, 0.80, "b"),
    "hull":    ((0, 1), 0.0, 0.75, "g"),
    "wall":    ((0, 1, 3), 0.42, 1.0, "b"),
    "warm":    ((0, 2, 3), 0.0, 1.0, "b"),
    "red":     ((0, 2), 0.25, 1.0, "b"),
    "cyan":    ((0, 1, 3), 0.15, 0.9, "b"),
    "violet":  ((0, 2, 3), 0.15, 1.0, "b"),
    "brass":   ((0, 2, 3), 0.15, 0.9, "l"),
    "grey":    ((0, 1, 3), 0.0, 1.0, "b"),
    "green":   ((0, 1, 3), 0.25, 0.75, "b"),
}
CGA_PALS = {"1h": [(0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)],
            "2h": [(0, 0, 0), (85, 255, 255), (255, 85, 85), (255, 255, 255)]}


def lum(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def ramp_pos(name, y):
    """Where a luminance sits along a material's ramp, 0..1."""
    l_ = lum(R[name])
    if len(l_) == 1:
        return np.zeros_like(np.asarray(y, np.float32))
    return np.interp(y, l_, np.linspace(0, 1, len(l_))).astype(np.float32)


def label_groups(cv):
    """A material for every lamp and cycle index, for the reductions."""
    g = {}
    for lm in cv.lamps:
        c = lm["on"]
        name = "warm" if c[0] > c[2] + 40 else ("violet" if c[0] > c[1] else "cyan")
        g[lm["core"]] = g[lm["halo"]] = name
    for name, (a, n) in cv.cycles.items():
        mat = {"accretion disk": "warm", "bumper gradient": "warm", "wormhole pulse": "cyan",
               "orbit chase": "cyan", "ramp flow": "violet", "starfield twinkle": "grey"}[name]
        for i in range(n):
            g[a + i] = mat
    for i in range(16):
        g[LED0 + i] = "warm"
    return g


CGA_INK = {1: 3, 2: 0, 3: 1, 4: 2}        # Canvas.ink -> a CGA colour
LED_CLASS = np.array([0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 5, 5, 5, 5])


def rim(m):
    """The pixels of a mask that have a neighbour (left, right, above, below) outside it."""
    inner = m.copy()
    inner[1:] &= m[:-1]
    inner[:-1] &= m[1:]
    inner[:, 1:] &= m[:, :-1]
    inner[:, :-1] &= m[:, 1:]
    inner[0] = inner[-1] = False
    inner[:, 0] = inner[:, -1] = False
    return m & ~inner


def lamp_hue(cv):
    """Each lamp's CGA colour: 1 cyan for the cool ones, 2 red/magenta for the rest."""
    lg = label_groups(cv)
    return {lm["core"]: (1 if lg[lm["core"]] == "cyan" else 2) for lm in cv.lamps}


def cga_keyed(cv):
    """What the four-colour card draws solid white, and that with the black line
    round it (Canvas.keyed): a stroke whose metal the dither gives the same
    cyan-and-white as what lies behind it. -> (the strokes, strokes and line)."""
    key = cv.keyed.reshape(H, S, W, S).mean((1, 3)) >= 0.5
    line = key.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        line |= np.roll(np.roll(key, dy, 0), dx, 1)
    return key, line


def cga(cv, pal, idx, leds=True):
    """320x600 in four colours from the index picture: the material of an index
    picks the run and the pattern, its level along the ramp picks the mix.
    Three things are AUTHORED instead, because a dither would spoil them:
      lamps   two flat poses - lit is a white lens in a ring of the lamp's
              colour, unlit a black lens in a checkered ring; a HORIZON target
              standing (lit) is a flat white card with a solid black letter,
              fallen (unlit) an empty black slot in a line of that colour
      dots    a display dot's shade picks one of six fixed dot patterns
      text    anything meant to be read is solid ink in a black surround, and
              the deck's stencils are left off.
    And the strokes of Canvas.keyed (the guard behind each wormhole's mouth)
    are solid white in a black line, as the Hercules draws every wall."""
    lg = label_groups(cv)
    names = list(CGA_RUNS)
    gid, lev = np.zeros(256, np.int32), np.zeros(256, np.float32)
    for i in range(256):
        name = GROUP[i] if i < N_TABLE else lg.get(i, "black")
        gid[i] = names.index(name)
        y = lum(pal[i].astype(np.float32) / 255.0)
        lev[i] = ramp_pos(name, y) if i < N_TABLE else y ** 0.8
    src = np.where((cv.alt_to >= 0) & (idx == cv.alt_from), cv.alt_to, idx).astype(np.uint8)
    out = np.zeros(idx.shape, np.uint8)
    b4 = np.tile(BAYER4, (H // 4, W // 4))
    yy, xx = np.mgrid[0:H, 0:W]
    pa = ((xx % 4 == 0) & (yy % 4 == 0)) | ((xx % 4 == 2) & (yy % 4 == 2))
    pb = ((xx % 4 == 2) & (yy % 4 == 0)) | ((xx % 4 == 0) & (yy % 4 == 2))
    grid = np.where(pa, 0.10, np.where(pb, 0.26, np.where((xx + yy) % 2 == 0, 0.52, 0.84))).astype(np.float32)
    lines = (np.where(yy % 2 == 0, 0.25, 0.75) * 0.6 + b4 * 0.4).astype(np.float32)
    pats = {"b": b4, "g": grid, "l": lines}
    for k, name in enumerate(names):
        run, lo, hi, pat = CGA_RUNS[name]
        m = gid[src] == k
        if not m.any() or len(run) == 1:
            continue
        v = np.clip(lo + (hi - lo) * lev[src], 0, 1) * (len(run) - 1)
        i0 = np.minimum(v.astype(np.int32), len(run) - 2)
        f = v - i0
        run_a = np.array(run, np.uint8)
        pick = run_a[np.minimum(i0 + (f > pats[pat]), len(run) - 1)]
        out[m] = pick[m]
    key, line = cga_keyed(cv)                             # the wormholes' guards: solid white in a black line
    out[line] = 0
    out[key] = 3
    check = (xx + yy) % 2 == 0
    hue = lamp_hue(cv)
    for lm in cv.lamps:
        c, h_, h = idx == lm["core"], idx == lm["halo"], hue[lm["core"]]
        if lm["kind"] == "pose":                          # a HORIZON target: STANDING (lit) a flat white card with
            if lm["lit"]:                                 # its letter solid black; FALLEN (unlit) the empty slot it
                out[c], out[h_] = 3, 0                    # left - black, in a line of the lamps' colour, no letter
            else:
                out[c | h_] = 0
                out[rim(c | h_)] = h
        elif lm["lit"]:
            out[c], out[h_] = 3, h
        else:
            out[c] = np.where(check, h, 0)[c] if lm["kind"] in ("target", "bumper") else 0
            out[h_] = np.where(check, h, 0)[h_]
    for (x0, y0, x1, y1), px_, lit_, _ in cv.leds:
        if not leds:                                      # a plate: every dot off
            px_ = np.zeros_like(px_)
        cls = LED_CLASS[px_]
        dw, pitch = (x1 - x0) // px_.shape[1] or 1, 1
        ly, lx = np.mgrid[0:y1 - y0, 0:x1 - x0]
        ch = (lx + ly) % 2 == 0
        first = (lx % 2 == 0) & (ly % 2 == 0)
        v = np.select([cls == 0, cls == 1, cls == 2, cls == 3, cls == 4],
                      [0, np.where(first, 2, 0), np.where(ch, 2, 0), 2, np.where(ch, 3, 2)], 3)
        v = np.where(lit_, v, 0)
        on = (idx[y0:y1, x0:x1] >= LED0) & (idx[y0:y1, x0:x1] < LED0 + 16) | ~lit_
        out[y0:y1, x0:x1] = np.where(on, v, out[y0:y1, x0:x1])
    for k, c in CGA_INK.items():
        out[cv.ink == k] = c
    return out


# ---------------------------------------------------------- Hercules ------
HERC_LINES = 936                        # 600 world lines * 1.56
# material -> the share of lit dots at the bottom and top of its ramp, and a gamma
HERC_TONE = {"black": (0, 0, 1), "space": (0.0, 0.30, 1.2), "teal": (0.02, 0.55, 1.0),
             "magenta": (0.02, 0.50, 1.0), "hull": (0.0, 0.62, 1.2), "wall": (0.30, 1.0, 1.0),
             "warm": (0.0, 1.0, 1.35), "red": (0.10, 0.75, 1.0), "cyan": (0.15, 1.0, 1.0),
             "violet": (0.20, 1.0, 1.0), "brass": (0.20, 0.90, 1.0), "grey": (0.08, 1.0, 1.0),
             "green": (0.20, 0.85, 1.0)}


def herc_rs(a):
    """A master-resolution map on the Hercules grid (the mean of what each Hercules pixel covers)."""
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((MW, HERC_LINES), Image.BOX))


def herc_big(a):
    """A world-resolution map on the Hercules grid (each Hercules pixel takes the world pixel it starts in)."""
    rows = np.minimum((np.arange(HERC_LINES) * H / HERC_LINES).astype(np.int32), H - 1)
    return a[rows][:, np.arange(MW) // S]


def herc_walls(cv, sprite=None):
    """What the Hercules draws solid white, and that with the black line round it."""
    wall = herc_rs(cv.wall if sprite is None else np.maximum(cv.wall, sprite)) > 0.5      # sprites are solid too
    ring = wall.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (0, 2), (0, -2), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        ring |= np.roll(np.roll(wall, dy, 0), dx, 1)
    return wall, ring


COVER_T = 0.5                           # a pixel is the cover layer's when over half of it is


def cover_layers(cv):
    """THE COVER LAYER, a bit a pixel of each card's own plate: what a ball on the floor passes
    UNDER (Canvas.over: the ramp's rails where they are off the deck, its hoops, its wires).
    Returns dict(vga, cga, herc) of bool arrays - 600 x 320 twice, 936 x 640 - the footprint
    on each card AFTER ITS REDUCTION, and before any trimming (sim/ffcover.py trims it to what
    a ball can reach, checks it against the plates and writes art/eh-cover-*.png).

    A pixel is in it when more than half of it (COVER_T) is one of those strokes at the end of
    the painting - nothing later painted over it - and no later stage of that card's reduction
    writes it: not a label (a lamp, a cycle, a display dot), not ink, on the Hercules not a
    wall or the black line round one, and on the CGA not a keyed stroke or its line (cga_keyed). On the CGA and the Hercules that is the stroke's whole
    FOOTPRINT, the dots it leaves dark as well as the ones it lights: a ball is cut by the
    rail, not speckled by it."""
    vga = (cv.over.reshape(H, S, W, S).mean((1, 3)) >= COVER_T) & (cv.lab == 0)
    cga = vga & (cv.ink == 0) & ~cga_keyed(cv)[1]
    wall, ring = herc_walls(cv)
    herc = (herc_rs(cv.over) >= COVER_T) & (herc_big(cv.lab) == 0) & (herc_big(cv.ink) == 0) & ~ring
    return dict(vga=vga, cga=cga, herc=herc)


def hercules(cv, rgb, idx, sprite=None, leds=True):
    """640 x 936, one bit, from the master: each pixel's material (its nearest
    table colour's ramp) sets a tone range, its luminance the level in it, and
    an 8x8 ordered dither does the rest. Walls are solid white in a black line.
    Lamps, display dots and text are authored as on CGA: a lit lamp is a solid
    lens in a black ring, an unlit one a ring; a dot's brightness is its size;
    text is solid in a black surround, and the deck's stencils are left off."""
    rs, big = herc_rs, herc_big

    drop = (cv.alt_to >= 0) & (idx == cv.alt_from)
    if drop.any():
        rgb = rgb.copy()
        u = up(drop)
        rgb[u] = (np.array(TABLE, np.float32) / 255.0)[up(np.maximum(cv.alt_to, 0))[u]]
    small = np.stack([rs(rgb[..., k]) for k in range(3)], -1)
    y = lum(small)
    near = nearest(oklab(small.reshape(-1, 3))).reshape(y.shape)
    names = list(HERC_TONE)
    g = np.array([names.index(n) for n in GROUP])[near]
    dens = np.zeros(y.shape, np.float32)
    for k, name in enumerate(names):
        lo, hi, gam = HERC_TONE[name]
        m = g == k
        if m.any():
            dens[m] = lo + (hi - lo) * ramp_pos(name, y[m]) ** gam
    thr = np.tile(BAYER8, (HERC_LINES // 8 + 1, MW // 8))[:HERC_LINES]
    bit = dens > thr * 0.94 + 0.03
    wall, ring = herc_walls(cv, sprite)
    bit[ring & ~wall] = False
    bit[wall] = True
    ih = big(idx)
    hy_, hx_ = np.mgrid[0:HERC_LINES, 0:MW]
    check = (hx_ // 2 + hy_ // 2) % 2 == 0
    for lm in cv.lamps:
        c, h_ = ih == lm["core"], ih == lm["halo"]
        if lm["kind"] == "pose":                          # a HORIZON target: standing a white card, a black letter;
            if lm["lit"]:                                 # fallen the empty slot, black inside a DOTTED line (a
                bit[c], bit[h_] = True, False             # solid one made a fallen target a standing O at a glance)
            else:
                ys_, xs_ = np.nonzero(c | h_)
                if len(ys_):
                    ya, yb, xa, xb = ys_.min(), ys_.max(), xs_.min(), xs_.max()
                    bit[c | h_] = False
                    dash = np.arange(xa, xb + 1) // 2 % 2 == 0          # two dots on, two off, round the card's box
                    bit[ya, xa:xb + 1] = bit[yb, xa:xb + 1] = dash
                    dash = (np.arange(ya, yb + 1) - ya) // 2 % 2 == 0
                    bit[ya:yb + 1, xa] = bit[ya:yb + 1, xa + 1] = bit[ya:yb + 1, xb - 1] = bit[ya:yb + 1, xb] = dash
        elif lm["lit"]:
            bit[c], bit[h_] = True, False
        else:
            bit[c] = check[c] if lm["kind"] in ("target", "bumper") else False
            bit[h_] = True
    for (x0, y0, x1, y1), px_, lit_, dots in cv.leds:      # brightness is dot size
        if not leds:                                      # a plate: every dot off
            dots = np.zeros_like(dots)
        nr, nc = dots.shape
        pitch = (y1 - y0) / float(nr)
        share = lit_[:, 0].mean()
        wy = (hy_ + 0.5) * H / HERC_LINES - y0
        wx = (hx_ + 0.5) / S - x0
        inside = (wy >= 0) & (wy < y1 - y0) & (wx >= 0) & (wx < x1 - x0)
        r_ = np.clip((wy / pitch).astype(np.int32), 0, nr - 1)
        c_ = np.clip((wx / ((x1 - x0) / float(nc))).astype(np.int32), 0, nc - 1)
        yn = (wy / pitch - r_) / share
        xn = wx / ((x1 - x0) / float(nc)) - c_
        size = np.sqrt(dots[r_, c_] / 15.0) * 1.2 * (dots[r_, c_] >= 4)   # the glow is too faint to print
        v = (np.maximum(np.abs(xn - 0.5), np.abs(yn - 0.5)) < 0.5 * size) & (yn < 1.0)
        on = inside & (((ih >= LED0) & (ih < LED0 + 16)) | (yn >= 1.0))
        bit = np.where(on, v, bit)
    ink = big(cv.ink)
    bit[(ink == 1) | (ink == 3) | (ink == 4)] = True
    bit[ink == 2] = False
    return bit


# ----------------------------------------------------------- the files ----
def true_rows(h, sy):
    return (np.arange(int(round(h * sy))) / sy).astype(np.int32)


def scale_true(a, sx, sy):
    return np.repeat(a[true_rows(a.shape[0], sy)], sx, 1)


def save_p(path, idx, pal, bits=None):
    im = Image.fromarray(idx, "P")
    im.putpalette([int(v) for v in np.asarray(pal).reshape(-1)])
    im.save(path, optimize=True, **({"bits": bits} if bits else {}))
    return os.path.getsize(path)


def label_strip(words, widths, hgt, ink, paper, scale=2):
    """A strip of captions in the 5x7 font, as an index picture."""
    out = np.full((hgt, sum(widths)), paper, np.uint8)
    x = 0
    for wd, w_ in zip(words, widths):
        m = scale_mask(text_mask(wd, F5), scale, scale)
        ox = x + (w_ - m.shape[1]) // 2
        oy = (hgt - m.shape[0]) // 2
        out[oy:oy + m.shape[0], ox:ox + m.shape[1]][m] = ink
        x += w_
    return out


def sheet(idx, framings, sx, sy, ink, paper, view=VIEW, pad=8, cols=None, cap=""):
    """Each framing's window at true aspect, side by side, captioned."""
    tiles, words = [], []
    for name, y0 in framings:
        y0 = min(y0, idx.shape[0] - view)
        tiles.append(scale_true(idx[y0:y0 + view], sx, sy))
        words.append("%s %d-%d" % (name, y0, y0 + view) + cap)
    cols = cols or len(tiles)
    th, tw = tiles[0].shape
    rows = []
    for r0 in range(0, len(tiles), cols):
        row_t = tiles[r0:r0 + cols]
        row_w = words[r0:r0 + cols]
        line = np.full((th, (tw + pad) * cols + pad), paper, np.uint8)
        for i, t in enumerate(row_t):
            line[:, pad + i * (tw + pad):pad + i * (tw + pad) + tw] = t
        capl = label_strip(row_w + [""] * (cols - len(row_w)), [tw + pad] * cols, 22, ink, paper)
        capl = np.concatenate([np.full((22, pad), paper, np.uint8), capl], 1)
        rows += [capl, line, np.full((pad, line.shape[1]), paper, np.uint8)]
    return np.concatenate(rows, 0)


def zsize(a):
    return len(zlib.compress(np.ascontiguousarray(a).tobytes(), 9))


def pack_bits(a, bits):
    """Pack an index picture at `bits` a pixel, as a card's memory would hold it."""
    a = a.astype(np.uint8)
    n = 8 // bits
    out = np.zeros((a.shape[0], a.shape[1] // n), np.uint8)
    for k in range(n):
        out |= a[:, k::n] << (8 - bits * (k + 1))
    return out


def variant(L, dots, dot_lines=2, dot_gap=0):
    """A layout with another dot grid. The displays keep their x and change
    height: the upper one stays centred between the ramp and the hole's frame,
    the lower one keeps its top edge, so the lines it gives up open in front of
    the flippers, where the player is looking."""
    V = copy.deepcopy(L)
    h = dots[1] * (dot_lines + dot_gap)
    tag = "" if (dot_lines, dot_gap) == (2, 0) else "-%dlit%ddark" % (dot_lines, dot_gap)
    V.update(name="%s-%dx%d%s" % (L["name"], dots[0], dots[1], tag), display_dots=tuple(dots),
             dot_lines=dot_lines, dot_gap=dot_gap)
    for i, (k, (x0, y0, x1, y1)) in enumerate(sorted(L["displays"].items(), key=lambda kv: kv[1][1])):
        top = y0 + ((y1 - y0 - h) // 2 if i == 0 else 0)
        V["displays"][k] = (x0, top, x1, top + h)
    check(V)
    return V


OPTIONS = [  # letter, dots, lit lines, dark lines, two caption lines
    ("A", (64, 32), 2, 0, "A  64X32 DOTS  DOT 2 PX X 2 LINES", "128X64 PX  64 LINES OF TABLE"),
    ("B", (64, 24), 2, 0, "B  64X24 DOTS  DOT 2 PX X 2 LINES", "128X48 PX  48 LINES OF TABLE"),
    ("C", (64, 16), 2, 0, "C  64X16 DOTS  DOT 2 PX X 2 LINES", "128X32 PX  32 LINES OF TABLE"),
    ("D", (64, 32), 1, 0, "D  64X32 DOTS  DOT 2 PX X 1 LINE", "128X32 PX  32 LINES OF TABLE"),
    ("E", (64, 32), 1, 1, "E  64X32 DOTS  1 LINE LIT 1 DARK", "128X64 PX  64 LINES OF TABLE"),
]


def ball_disc(idx, bx, by):
    """A plain 16-pixel ball for scale, in the ball's own colours (64-79)."""
    sl = wwin(bx - 9, by - 8, bx + 9, by + 8)
    nx, ny = (XW[sl] - bx) / 8.0, (YW[sl] - by * ASPECT) / 8.0
    r = np.hypot(nx, ny)
    lam = np.clip(-0.45 * nx - 0.55 * ny + 0.70 * np.sqrt(np.clip(1 - r * r, 0, 1)), 0, 1)
    v = idx[sl]
    v[r < 1.0] = (BALL0 + np.round(3 + 12 * lam ** 0.8)).astype(np.uint8)[r < 1.0]
    v[(r >= 0.86) & (r < 1.0)] = 0


def options_sheet(path, L, renders, pal, ink):
    """The lower display under each option, at true aspect, with a ball beside
    it and one on the glass."""
    x0, x1, y0, y1 = 56, 248, 436, 572
    tiles = []
    for (letter, dots, dl, dg, cap1, cap2), (V, idx) in zip(OPTIONS, renders):
        idx = idx.copy()
        dx0, dy0, dx1, dy1 = sorted(V["displays"].values(), key=lambda r: r[1])[-1]
        ball_disc(idx, dx1 + 17, dy0 + 7)
        ball_disc(idx, dx1 - 20, dy1 - 9)
        t = scale_true(idx[y0:y1, x0:x1], 3, 3.6)
        caps = np.concatenate([label_strip([c], [t.shape[1]], 20, ink, 0) for c in (cap1, cap2)], 0)
        tiles.append(np.concatenate([caps, np.zeros((4, t.shape[1]), np.uint8), t], 0))
        tiles.append(np.zeros((tiles[-1].shape[0], 10), np.uint8))
    out = np.concatenate(tiles[:-1], 1)
    out = np.pad(out, 8)
    return save_p(path, out, pal)


def main():
    ap = argparse.ArgumentParser(description="Event Horizon's concept art.")
    ap.add_argument("--dots", help="another dot grid for the displays, as COLSxROWS (e.g. 64x24): "
                                   "writes art/eh-views-<grid>.png and nothing else")
    ap.add_argument("--dot-lines", type=int, default=2, help="with --dots: lit lines a dot row")
    ap.add_argument("--dot-gap", type=int, default=0, help="with --dots: dark lines under each dot row")
    ap.add_argument("--layout", choices=sorted(LAYOUTS), default="glass")
    ap.add_argument("--cga", choices=sorted(CGA_PALS), default="2h", help="the CGA palette of the reduction")
    ap.add_argument("--scratch", help="a directory for the master and review crops (never the repository)")
    a = ap.parse_args()
    L = LAYOUTS[a.layout]
    art = os.path.join(HERE, "art")
    os.makedirs(art, exist_ok=True)
    white = TABLE.index(dac((255, 255, 255)))
    if a.dots:
        V = variant(L, tuple(int(v) for v in a.dots.lower().split("x")), a.dot_lines, a.dot_gap)
        cv = build(V)
        pal = palette(cv)
        _, idx = finish(V, cv, pal, True, True)
        name = "eh-views-%s.png" % V["name"].split("-", 1)[1]
        print(name, save_p(os.path.join(art, name), sheet(idx, V["framings"], 2, 2.4, white, 0), pal), "bytes")
        return
    cv = build(L)
    pal = palette(cv)
    rgb, idx = finish(L, cv, pal, True, True)
    used = sorted(set(np.unique(idx).tolist()))
    n_tab = len([i for i in used if i < 64])
    print("layout %s: %d table colours used of 64 (%d defined), %d lamps, cycles %s" %
          (a.layout, n_tab, N_TABLE, len(cv.lamps), {k: v for k, v in cv.cycles.items()}))
    if a.scratch:
        os.makedirs(a.scratch, exist_ok=True)
        Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(
            os.path.join(a.scratch, "master-%s.png" % a.layout))
        for name, y0 in L["framings"]:
            save_p(os.path.join(a.scratch, "view-%s-%s.png" % (a.layout, name)),
                   scale_true(idx[y0:y0 + VIEW], 3, 3.6), pal)
    if a.layout != "glass":
        n = save_p(os.path.join(art, "eh-vga-%s.png" % a.layout), idx, pal)
        _, plate = finish(L, cv, pal, False, False)
        print("eh-vga-%s.png %d bytes; plate zlib-9 %d bytes" % (a.layout, n, zsize(plate)))
        return
    sizes = {}
    sizes["eh-vga.png"] = save_p(os.path.join(art, "eh-vga.png"), idx, pal)
    _, plate = finish(L, cv, pal, False, False)
    sizes["eh-vga-plate.png"] = save_p(os.path.join(art, "eh-vga-plate.png"), plate, pal)
    _, plate0 = finish(L, cv, pal, False, False, gain=0.0)
    _, plate3 = finish(L, cv, pal, False, False, gain=4.0)
    sizes["eh-vga-true.png"] = save_p(os.path.join(art, "eh-vga-true.png"), scale_true(idx, 3, 3.6), pal)
    sizes["eh-views.png"] = save_p(os.path.join(art, "eh-views.png"), sheet(idx, L["framings"], 2, 2.4, white, 0), pal)
    # CGA
    cpal = np.zeros((256, 3), np.uint8)
    cpal[:4] = CGA_PALS[a.cga]
    c_idx = cga(cv, pal, idx)
    # THE PLATES SHOW EVERY LAMP OFF (and every display dot off): an engine lights what the state says
    lit_keep = [lm["lit"] for lm in cv.lamps]
    for lm in cv.lamps:
        lm["lit"] = False
    c_plate = cga(cv, palette(cv, lit=lambda lm_: False), plate, leds=False)
    sizes["eh-cga.png"] = save_p(os.path.join(art, "eh-cga.png"), c_idx, cpal[:4], bits=2)
    sizes["eh-cga-plate.png"] = save_p(os.path.join(art, "eh-cga-plate.png"), c_plate, cpal[:4], bits=2)
    sizes["eh-cga-views.png"] = save_p(os.path.join(art, "eh-cga-views.png"),
                                       sheet(c_idx, L["framings"], 2, 2.4, 3, 0), cpal[:4], bits=2)
    # Hercules
    rgb_p, _ = finish(L, cv, pal, False, False)
    hb_plate = hercules(cv, rgb_p, plate, leds=False).astype(np.uint8)
    for lm, k_ in zip(cv.lamps, lit_keep):
        lm["lit"] = k_
    hb = hercules(cv, rgb, idx, cv.sprite).astype(np.uint8)
    hpal = np.array([(0, 0, 0), (255, 255, 255)], np.uint8)
    sizes["eh-herc.png"] = save_p(os.path.join(art, "eh-herc.png"), hb, hpal, bits=1)
    sizes["eh-herc-plate.png"] = save_p(os.path.join(art, "eh-herc-plate.png"), hb_plate, hpal, bits=1)
    # THE COVER LAYER, a bit a pixel of each plate just written: what a ball on the floor is drawn under
    # (sim/ffcover.py - it trims the layer to where a ball can be, and checks it against these plates)
    sys.path.insert(0, os.path.join(HERE, "sim"))
    import ffcover
    sizes.update(ffcover.write(L, cv))
    hfr = [(n, int(round(y0 * HERC_LINES / H))) for n, y0 in L["framings"]]
    sizes["eh-herc-views.png"] = save_p(os.path.join(art, "eh-herc-views.png"),
                                        sheet(hb, hfr, 2, 3, 1, 0, view=348, cols=2), hpal, bits=1)
    # the cycles, running
    sizes["eh-cycle.gif"] = cycle_gif(os.path.join(art, "eh-cycle.gif"), L, cv, idx)
    sizes["eh-cycle-base.gif"] = cycle_gif(os.path.join(art, "eh-cycle-base.gif"), L, cv, idx, "BASE")
    # the display options: the same table under each dot grid
    renders, opt_figs = [], []
    for letter, dots, dl, dg, _, _ in OPTIONS:
        if (tuple(dots), dl, dg) == (tuple(L["display_dots"]), L["dot_lines"], L["dot_gap"]):
            renders.append((L, idx))                      # the layout's own grid
            opt_figs.append(zsize(plate))
            continue
        V = variant(L, dots, dl, dg)
        cvv = build(V)
        renders.append((V, finish(V, cvv, pal, True, True)[1]))
        opt_figs.append(zsize(finish(V, cvv, pal, False, False)[1]))
    sizes["eh-display-options.png"] = options_sheet(os.path.join(art, "eh-display-options.png"), L, renders, pal, white)
    sizes["eh-views-64x24.png"] = save_p(os.path.join(art, "eh-views-64x24.png"),
                                         sheet(renders[1][1], L["framings"], 2, 2.4, white, 0), pal)
    figs = dict(
        vga=zsize(plate), vga_flat=zsize(plate0), vga_wide=zsize(plate3), vga_preview=zsize(idx),
        cga=zsize(pack_bits(c_plate, 2)), herc=zsize(np.packbits(hb_plate.astype(bool), axis=1)),
        raw_vga=plate.size, raw_cga=plate.size // 4, raw_herc=MW * HERC_LINES // 8, options=opt_figs)
    write_palette_md(os.path.join(art, "PALETTE.md"), a, cv, pal, (np.unique(plate), np.unique(idx)), figs, sizes)
    for k, v in sizes.items():
        print("%-20s %8d bytes" % (k, v))
    print(figs)


def cycle_gif(path, L, cv, idx, framing="HOLE"):
    """One framing with every cycle turning: one palette step a frame."""
    y0 = dict(L["framings"])[framing]
    view = scale_true(idx[y0:y0 + VIEW], 2, 2.4)
    frames = [palette(cv, phase=t)[view] for t in range(16)]
    cols = np.unique(np.concatenate([f.reshape(-1, 3) for f in frames]), axis=0)
    assert len(cols) <= 255, len(cols)
    key = {tuple(c): i for i, c in enumerate(cols.tolist())}
    gp = np.zeros((256, 3), np.uint8)
    gp[:len(cols)] = cols
    ims = []
    for f in frames:
        code = (f[..., 0].astype(np.int32) << 16) | (f[..., 1].astype(np.int32) << 8) | f[..., 2]
        lut = {(c[0] << 16) | (c[1] << 8) | c[2]: i for c, i in key.items()}
        u, inv = np.unique(code, return_inverse=True)
        im = Image.fromarray(np.array([lut[int(v)] for v in u], np.uint8)[inv].reshape(code.shape), "P")
        im.putpalette([int(v) for v in gp.reshape(-1)])
        ims.append(im)
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=80, loop=0, optimize=False, disposal=1)
    return os.path.getsize(path)


def write_palette_md(path, a, cv, pal, used, figs, sizes):
    n_tab, n_prev = [len([i for i in u if i < 64]) for u in used]
    lamp_last = cv.next_lamp - 1
    cyc_n = sum(n for _, n in cv.cycles.values())
    o = []
    o.append("# Event Horizon - the palette this concept art uses\n")
    o.append("Written by `ehart.py`; do not edit by hand. Layout: **%s**. CGA palette: **%s**.\n" %
             (a.layout, {"1h": "palette 1, high intensity (black, light cyan, light magenta, white)",
                         "2h": "the mode-5 palette, high intensity (black, light cyan, light red, white)"}[a.cga]))
    o.append("## Ranges\n")
    o.append("| indices | use | used here |\n|---|---|---|")
    o.append("| 0-63 | table art | %d colours defined; **%d used** by the plate, %d with the flipper and moon "
             "sprites drawn in |" % (N_TABLE, n_tab, n_prev))
    o.append("| 64-79 | the ball | none (reserved) |")
    o.append("| 80-95 | display shades, off to full | 16 |")
    o.append("| %d-%d | lamps, two each: core, halo | %d lamps, %d colours |" %
             (LAMP0, lamp_last, len(cv.lamps), 2 * len(cv.lamps)))
    for name, (i, n) in sorted(cv.cycles.items(), key=lambda kv: kv[1][0]):
        o.append("| %d-%d | cycle: %s | %d |" % (i, i + n - 1, name, n))
    top = max(i + n for i, n in cv.cycles.values())
    o.append("| %d-255 | spare | %d |" % (top, 256 - top))
    o.append("\n**%d of the 160 lamp-and-cycle colours are allocated** (%d lamp + %d cycle).\n" %
             (2 * len(cv.lamps) + cyc_n, 2 * len(cv.lamps), cyc_n))
    o.append("### What turns in the lower table (the BASE framing)\n")
    o.append("Nothing there has a colour of its own: each takes the indices of a cycle that is already "
             "turning, so it costs no palette write at run time.\n")
    o.append("| what | cycle it rides |\n|---|---|")
    o.append("| running lights inside both inlane guides | orbit chase |")
    o.append("| running lights along the apron's two edges, toward the drain | orbit chase |")
    o.append("| lights up the plunger lane | orbit chase |")
    o.append("| the two slingshots' starbursts (core and rays) | bumper gradient |")
    o.append("| 34 status lights on the deck plates round the flippers | starfield twinkle |\n")
    o.append("## Table colours (0-%d)\n" % (N_TABLE - 1))
    o.append("| indices | material | colours | CGA run | pattern |\n|---|---|---|---|---|")
    i = 0
    cname = "KCMW" if a.cga == "1h" else "KCRW"
    for name, cols in RAMPS:
        run, lo, hi, pat = CGA_RUNS[name]
        o.append("| %d-%d | %s | %s | %s, levels %.2f-%.2f | %s |" % (
            i, i + len(cols) - 1, name, " ".join("%02X%02X%02X" % dac(c) for c in cols),
            "-".join(cname[r_] for r_ in run), lo, hi, {"b": "4x4 ordered", "g": "dot grid", "l": "lines"}[pat]))
        i += len(cols)
    o.append("\n## Lamps\n")
    o.append("`core` is the insert, `halo` the ring round it; a HORIZON target is a palette pose "
             "(`core` the card's face, `halo` its letter).\n")
    o.append("| core | halo | lamp | group | pixels | in this picture |\n|---|---|---|---|---|---|")
    for lm in cv.lamps:
        o.append("| %d | %d | %s | %s | %d | %s |" % (lm["core"], lm["halo"], lm["name"], lm["group"], lm["pixels"],
                                                    ("up" if lm.get("pose") else "lit") if lm["lit"] else "off"))
    o.append("\n## Cycles\n")
    o.append("| run | cycle | turn | how its pixels are indexed |\n|---|---|---|---|")
    how = {"accretion disk": "phase along a three-armed log spiral, plus a little noise; thinned by an ordered "
                             "dither toward the rim, with static hot pixels toward the hole",
           "bumper gradient": "a one-armed spiral inside each bumper's skirt, the three offset by a third of a turn",
           "wormhole pulse": "a two-armed spiral round each scoop, dithered out at its edge",
           "orbit chase": "chevron number up each orbit lane, continued by lights along the arch",
           "ramp flow": "bar number along the ramp's bed, continued by beads down the wire rail",
           "starfield twinkle": "star number mod 8; stepped at half the rate of the others"}
    for name, (i, n) in sorted(cv.cycles.items(), key=lambda kv: kv[1][0]):
        o.append("| %d-%d | %s | %s | %s |" % (i, i + n - 1, name,
                                               "up" if cv.turn[name] > 0 else "down", how[name]))
    o.append("\n`turn` is the way the game rotates the run: `up` moves each colour to the next higher index, "
             "which carries a chase up its lane; `down` makes the disk and the wormholes wind inward.")
    o.append("\n## Size on disk\n")
    o.append("zlib level 9 over the raw picture as the card holds it, for the PLATE (no sprites, displays blank).\n")
    o.append("| picture | raw bytes | zlib-9 |\n|---|---|---|")
    o.append("| VGA 320x600, one byte a pixel, as shipped here (narrow dither) | %d | **%d** |" % (figs["raw_vga"], figs["vga"]))
    o.append("| VGA, no dither at all (flat bands) | %d | %d |" % (figs["raw_vga"], figs["vga_flat"]))
    o.append("| VGA, wide ordered dither | %d | %d |" % (figs["raw_vga"], figs["vga_wide"]))
    o.append("| VGA preview (with sprites and display content) | %d | %d |" % (figs["raw_vga"], figs["vga_preview"]))
    o.append("| CGA 320x600, two bits a pixel | %d | **%d** |" % (figs["raw_cga"], figs["cga"]))
    o.append("| Hercules 640x936, one bit a pixel | %d | **%d** |" % (figs["raw_herc"], figs["herc"]))
    o.append("\n## The display's dot grid\n")
    o.append("`display_dots`, `dot_lines` and `dot_gap` in ehlayout.py; `--dots 64x24` renders the table with "
             "another. A glass display's x0 and width are multiples of 8 (ehlayout.check). Here: %s.\n" %
             ", ".join("%s at x %d-%d, y %d-%d" % ((k,) + (r[0], r[2], r[1], r[3]))
                       for k, r in LAYOUTS[a.layout]["displays"].items()))
    o.append("| option | lines of table a display takes | plate zlib-9 |\n|---|---|---|")
    for (letter, dots, dl, dg, c1, c2), z in zip(OPTIONS, figs["options"]):
        o.append("| %s: %dx%d dots, %d lit + %d dark lines a row%s | %d | %d |" % (
            letter, dots[0], dots[1], dl, dg,
            " (the default)" if (tuple(dots), dl, dg) == (tuple(LAYOUTS[a.layout]["display_dots"]), 2, 0) else "",
            dots[1] * (dl + dg), z))
    o.append("\n## Files\n")
    o.append("| file | bytes |\n|---|---|")
    for k, v in sizes.items():
        o.append("| %s | %d |" % (k, v))
    with open(path, "w") as f:
        f.write("\n".join(o) + "\n")


if __name__ == "__main__":
    main()
