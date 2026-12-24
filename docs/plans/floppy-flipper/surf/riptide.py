#!/usr/bin/env python3
"""RIPTIDE (docs/plans/FLOPPY-FLIPPER-SURF.md, section 8): the currents are the table, and you can move them.

    python3 riptide.py [outdir]        # writes riptide.json, .png, -story.png, -whole.png

HOW THE RIVER IS NUMBERED. A stream is a line on the table (STREAMS). Its pixels are of two kinds. THREADS lie
along it, in lanes; a thread's pixel is numbered by how far down the stream it is, so ten colours turning carry a
bright head and a tail along every lane at once, the middle lanes faster than those by the banks. The rest is
BODY, numbered in lengths of the stream, one colour each: by day a length is bright or slack as the river runs
there or not; after dark it is a lamp, and it is the ball that lights it. Every branch has its own ten threads,
so a sandbar that moves writes colours and no pixels.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import surfkit as S  # noqa: E402

K, E, C, TK = S.K, S.E, S.C, S.T
TAU, ASP = math.pi * 2, 1.2
rc = lambda n, t: E.rc(n, t)                                                     # noqa: E731
T = lambda p: (float(p[0]), float(p[1]) * ASP)                                   # noqa: E731
INK = (0.03, 0.03, 0.07)

COMMON = [("black", [(0, 0, 0)]),
          ("wall", [(22, 32, 52), (74, 92, 116), (136, 156, 172), (204, 218, 222), (255, 255, 250)]),
          ("sand", [(110, 72, 48), (164, 116, 72), (208, 162, 104), (236, 200, 138), (250, 228, 178), (255, 246, 218)]),
          ("water", [(2, 28, 78), (2, 58, 120), (4, 92, 150), (8, 126, 172), (24, 160, 184), (72, 196, 196), (142, 228, 212)]),
          ("green", [(8, 36, 28), (14, 76, 40), (30, 126, 46), (84, 178, 50), (166, 220, 74), (226, 248, 146)]),
          ("wood", [(44, 24, 22), (92, 52, 36), (148, 94, 56), (198, 146, 92), (234, 198, 144)]),
          ("red", [(112, 16, 30), (206, 36, 42), (255, 112, 84)]),
          ("yel", [(238, 156, 28), (255, 222, 92)]),
          ("skin", [(104, 52, 38), (170, 96, 62), (222, 150, 100)]),
          ("pink", [(216, 84, 118), (255, 170, 170)]),
          ("navy", [(36, 36, 98), (94, 88, 180)]),
          ("rock", [(46, 42, 54), (92, 84, 92), (142, 132, 128), (192, 182, 166)])]
TOP = [("coral", [(84, 24, 70), (150, 44, 92), (222, 92, 86), (255, 164, 110)]),
       ("sea", [(0, 22, 84), (4, 52, 132), (10, 92, 170), (40, 140, 200)]),
       ("sail", [(150, 60, 24), (232, 110, 34), (255, 176, 70), (196, 178, 160), (244, 232, 208)]),
       ("hull", [(28, 92, 108), (60, 158, 160), (150, 220, 210)])]
LOW = [("tan", [(74, 34, 30), (132, 70, 48), (190, 114, 74), (238, 172, 122), (255, 212, 170)]),
       ("suit", [(58, 16, 84), (118, 34, 132), (190, 74, 180)]),
       ("ring", [(150, 20, 36), (228, 44, 48), (255, 128, 108), (196, 196, 214)]),
       ("lip", [(196, 22, 60), (255, 236, 120)]),
       ("deep", [(2, 14, 52), (2, 34, 84)])]

STREAMS = dict(
    inn=[(50, -14), (54, 26), (60, 66), (74, 104), (87, 132), (96, 150)],
    a0=[(82, 124), (76, 144), (60, 162), (44, 184), (42, 214), (58, 240), (96, 262), (150, 284)],
    a1=[(84, 124), (98, 135), (122, 139), (160, 141), (206, 146), (250, 160), (272, 194), (264, 236), (228, 264), (188, 280), (150, 284)],
    b0=[(150, 284), (116, 300), (74, 306), (42, 326), (34, 364), (38, 410), (44, 450), (62, 480), (102, 497), (158, 503)],
    b1=[(150, 284), (196, 292), (238, 312), (262, 346), (268, 396), (266, 440), (264, 462)],
    c0=[(264, 462), (242, 478), (204, 491), (158, 503)],
    c1=[(264, 462), (278, 490), (285, 528), (288, 580), (286, 660)])
BARS = [("barA0", (50, 172), 25, -22), ("barA1", (120, 140), 22, 78), ("barB0", (84, 306), 22, 92), ("barB1", (208, 300), 24, 108),
        ("barC0", (222, 487), 17, 74), ("barC1", (283, 482), 25, 4)]              # each bar's two places; the letter's stream n is shut at n
WIDTH = dict(inn=20, a0=17, a1=17, b0=17, b1=18, c0=15, c1=21)
PARTS = dict(inn=3, a0=4, a1=7, b0=7, b1=4, c0=2, c1=5)                          # lengths: a lamp each after dark
NT = 10                                                                         # steps of a thread
LEFT = [(-30, -30), (20, -30), (27, 8), (27, 42), (19, 80), (13, 118), (17, 150), (11, 190), (9, 226), (15, 258), (11, 300), (7, 340),
        (12, 380), (9, 420), (11, 460), (8, 490), (22, 506), (60, 522), (92, 538), (84, 572), (70, 604), (74, 660), (-30, 660)]
RIGHT = [(168, 46), (163, 84), (176, 110), (218, 121), (266, 118), (296, 128), (306, 162), (301, 210), (296, 252), (306, 300), (301, 342),
         (298, 370), (307, 400), (303, 440), (312, 480), (314, 540), (309, 590), (314, 660), (350, 660), (350, 40), (300, 40), (230, 42)]
ISLE = [(164, 184), (182, 173), (212, 172), (236, 184), (242, 206), (232, 230), (206, 240), (176, 236), (156, 220), (154, 200)]
KEY = [(98, 335), (128, 338), (146, 356), (151, 384), (166, 397), (204, 398), (236, 404), (241, 436), (234, 466), (160, 473), (90, 467),
       (77, 440), (72, 406), (60, 382), (64, 350)]


# ------------------------------------------------------------------------------------- small tools --
def spline(pts, n=10, closed=False):
    p = [np.array(q, float) for q in pts]
    p = [p[-1]] + p + p[:2] if closed else [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out if closed else out + [tuple(p[-2])]


def up2(a):
    """A world-resolution field at master resolution, smooth."""
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((a.shape[1] * 2, a.shape[0] * 2), Image.BILINEAR))


def shift(d, dx, dy):
    """A field moved right and down by master pixels: a shape's shadow."""
    p = np.pad(d, ((max(dy, 0), max(-dy, 0)), (max(dx, 0), max(-dx, 0))), mode="edge")
    return p[max(-dy, 0):, max(-dx, 0):][:d.shape[0], :d.shape[1]]


def lit(d):
    gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
    return (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)


def thing(t, sl, d, ramp, v=0.62, round_=4.0, tex=0, shade=0.36, line=1.0, cast=(5, 7), dark=0.5, soft=3.0, cover=True, col=None):
    """A solid thing: a crisp shadow down and to the right, a dark line, and light from the upper left on its edges."""
    if cast:
        t.paint(sl, dark * np.clip(0.5 - shift(d, *cast) / soft, 0, 1), (0.01, 0.05, 0.12))
    if line:
        t.paint(sl, E.aa(d - line), INK, cover=cover)
    k = np.clip(1 + d / round_, 0, 1)
    val = v + shade * lit(d) * k + tex
    t.paint(sl, E.aa(d), rc(ramp, np.clip(val, 0, 1)) if col is None else np.clip(np.asarray(col) * (1 + (val - v))[..., None], 0, 1), cover=cover)


def rot(X, Y, c, deg):
    a = math.radians(deg)
    x, y = X - c[0], Y - c[1] * ASP
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


# ------------------------------------------------------------------------------------ the lagoon --
def lagoon(t):
    """Fields the whole table is painted from: how deep in the land, and which stream is nearest."""
    X, Y = E.XW, E.YW
    wx = X + (S.fnoise(X, Y, 26, 3) - 0.5) * 11
    wy = Y + (S.fnoise(X, Y, 26, 9) - 0.5) * 11
    t.shapes = [spline(LEFT[1:-1], 6), spline(RIGHT[:-4], 6) + RIGHT[-4:], spline(ISLE, 6, True), spline(KEY, 6, True)]
    t.shapes[0] = [LEFT[0]] + t.shapes[0] + [LEFT[-1]]
    land = np.full(X.shape, 1e3, np.float32)
    for p in t.shapes:
        land = np.minimum(land, E.sd_poly(wx, wy, [T(q) for q in p]))
    t.land = land                                                               # < 0 on land, world resolution
    t.landm = up2(land)
    t.near = np.full(X.shape, 1e3, np.float32)
    t.st = {}
    wx = X + (S.noise(X, Y, 30, 21) - 0.5) * 7
    wy = Y + (S.noise(X, Y, 30, 22) - 0.5) * 7
    for n, pts in STREAMS.items():
        d, s, side = E.pline_stn(wx, wy, [T(q) for q in spline(pts, 6)])
        t.st[n] = (d / WIDTH[n], s, d * side)
        t.near = np.minimum(t.near, d / WIDTH[n])


def paint_water(t):
    X, Y = E.XM, E.YM
    n1, n2 = S.fnoise(X, Y, 60, 5), S.fnoise(X, Y, 15, 6)
    d = t.landm
    shallow = np.clip(1 - d / 30, 0, 1)
    v = 0.42 + 0.30 * shallow ** 1.5 + 0.20 * (n1 - 0.5) + 0.05 * (n2 - 0.5)
    weed = E.smooth(0.60, 0.66, S.fnoise(X, Y, 34, 31)) * (d > 16)
    v -= 0.09 * weed * (0.6 + 0.8 * S.noise(X, Y, 4, 33))
    q, s_, _ = t.st["c1"]
    v -= up2(0.26 * E.smooth(1.9, 0.9, q) * E.smooth(20, 60, s_))                   # the rip is deep, and dark to either side
    rgb = rc("water", np.clip(v, 0.05, 1))
    k = E.smooth(9, 1, d)[..., None] * 0.55                                       # the bottom shows through at the edge
    rgb = rgb * (1 - k) + rc("sand", 0.62 + 0.2 * (n2 - 0.5)) * k
    t.rgb[:] = rgb
    t.rgb[:] *= (1 - 0.42 * np.clip(0.5 - shift(d, 7, 9) / 5, 0, 1) * (d > 0))[..., None]  # the shore's shadow on the water


def paint_sand(t):
    X, Y = E.XM, E.YM
    d = t.landm
    a = E.aa(d)
    n1, n2 = S.fnoise(X, Y, 44, 41), S.fnoise(X, Y, 9, 42)
    v = 0.70 + 0.34 * (n1 - 0.5) + 0.10 * (n2 - 0.5) + 0.13 * (S.ripple(X, Y, 6.5, 43) - 0.3) * E.smooth(0.45, 0.6, n1)
    v += 0.05 * (S.hash2(np.floor(X), np.floor(Y / 1.2), 5) - 0.5)
    v -= 0.34 * E.smooth(-9, -5, d + (n2 - 0.5) * 7)                               # wet where the water has been
    v += 0.30 * E.smooth(1.5, 0, np.abs(d + 8.0 + (n2 - 0.5) * 7))                 # and the line it left
    t.paint(E.FULL, a, rc("sand", np.clip(v, 0.12, 1)), cover=True)


def stones(t, line, seed, r=(3.6, 7.6), keep=lambda x, y: True, step=0.95, ramp="rock"):
    """A shore wall of round stones, each its own size: what the ball knocks on."""
    rng = np.random.default_rng(seed)
    P = np.array([T(q) for q in line])
    seg = np.hypot(*(P[1:] - P[:-1]).T)
    at, tot, s, todo = np.concatenate([[0], np.cumsum(seg)]), seg.sum(), 0.0, []
    while s < tot:
        q = rng.uniform(3.2, 5.6) if rng.random() < 0.62 else rng.uniform(6.5, 9.0) if rng.random() < 0.8 else rng.uniform(9.5, 12)
        s += q * step
        x, y = np.interp(s, at, P[:, 0]), np.interp(s, at, P[:, 1])
        if keep(x, y / ASP):
            todo.append((x + rng.uniform(-1, 1), y + rng.uniform(-1, 1), q, rng.uniform(0.75, 0.95), rng.uniform(0, 180), rng.random()))
        s += q * step
    for x, y, q, f, a, h in sorted(todo, key=lambda k: k[1]):
        sl = E.bwin([(x, y / ASP)], q + 12)
        XX, YY = E.XM[sl], E.YM[sl]
        u, w = rot(XX, YY, (x, y / ASP), a)
        d = E.sd_ell(u, w, (0, 0), q, q * f) + (S.noise(XX, YY, 5, int(h * 99)) - 0.5) * 1.6
        tex = 0.16 * (S.noise(XX, YY, 2.6, int(h * 77)) - 0.5) - 0.02 * (YY - y)
        rp = ramp if h < 0.72 else "wall" if h < 0.86 else "sand"
        thing(t, sl, d, rp, 0.56 + 0.16 * (h - 0.5), q * 0.9, tex, 0.44, 1.0, (4, 5), 0.5)


# ----------------------------------------------------------------------------------- things ashore --
def reef(t):
    """Coral along the top from the pass to the right side, and the open sea beyond it, breaking on it."""
    t.reefline = lambda x: 29 + 11 * E.smooth(168, 128, np.asarray(x, np.float32)) + 3 * np.sin(x / 17.0) + 2 * np.sin(x / 7.3 + 1)       # its outer edge, in lines
    X, Y = E.XM, E.YM
    sl = E.mwin(0, 0, 320, 48)
    out = (t.reefline(X[sl]) * ASP - Y[sl] + 8 * (S.noise(X[sl], Y[sl], 14, 2) - 0.5)) * E.smooth(60, 96, X[sl] + 10 * S.noise(X[sl], Y[sl], 12, 4))
    v = np.clip(1.0 - out / 38 + 0.2 * (S.fnoise(X[sl], Y[sl], 20, 8) - 0.5), 0, 1)
    t.paint(sl, E.smooth(-2, 5, out), rc("sea", v))
    rng = np.random.default_rng(5)
    heads = []
    for k in range(84):
        x = rng.uniform(86, 324)
        y = t.reefline(x) + rng.uniform(1, 10 if x > 166 else 13)
        heads.append((y, x, rng.uniform(4.5, 10.5), k))
    for y, x, r, k in sorted(heads):
        sl = E.bwin([(x, y)], r + 10)
        X, Y = E.XM[sl], E.YM[sl]
        c = T((x, y))
        a = np.arctan2(Y - c[1], X - c[0])
        d = np.hypot(X - c[0], (Y - c[1]) * 1.1) - r * (1 + 0.10 * np.sin(a * rng.integers(5, 9) + k))
        d1, d2 = S.cells(X, Y, 3.4, k)
        tex = [0.55 * np.clip(d2 - d1, 0, 0.6) - 0.16, 0.22 * np.cos(a * 11 + 3 * np.hypot(X - c[0], Y - c[1]) / r), 0.5 * (np.clip(1 - d1 * 2.2, 0, 1)) - 0.12][k % 3]
        thing(t, sl, d, ["coral", "yel", "pink", "coral", "coral", "navy"][k % 6], [0.52, 0.30, 0.45, 0.62, 0.44, 0.55][k % 6], r * 0.8, tex, 0.46, 1.0, (4, 6), 0.45)


def palm(t, c, r, n=9, seed=0, lean=0.0, trunk=None):
    """A palm from above: its shadow, its trunk leaning in, and the crown."""
    rng = np.random.default_rng(seed)
    fr = [(TAU * (k + rng.uniform(-0.22, 0.22)) / n + lean, r * rng.uniform(0.82, 1.08), rng.uniform(-0.012, 0.012)) for k in range(n)]
    sl = E.bwin([c], r * 1.15 + 16)
    X, Y = E.XM[sl], E.YM[sl]

    def leaf(a, L, b, dx=0, dy=0):
        x, y = X - T(c)[0] - dx, Y - T(c)[1] - dy
        u, v = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        v = v - b * u * u
        q = np.clip(u / L, 0, 1)
        w = 7.2 * (r / 30) ** 0.6 * np.sin(math.pi * np.clip(q, 0.02, 1) ** 0.62) + 0.4
        comb = np.mod(u - np.abs(v) * 0.9, 3.4) / 3.4
        d = np.maximum(np.abs(v) - w * (0.72 + 0.42 * comb), np.maximum(-u, u - L))
        return d, u, v, q, comb
    sh = np.full(X.shape, 99.0, np.float32)
    for a, L, b in fr:
        sh = np.minimum(sh, leaf(a, L, b, 9, 13)[0])
    if trunk:
        s2 = E.bwin([c, trunk], 14)
        X2, Y2 = E.XM[s2], E.YM[s2]
        P = [T(q) for q in spline([trunk, ((c[0] + trunk[0]) / 2 + 3, (c[1] + trunk[1]) / 2 - 2), c], 6)]
        d, s_ = E.pline_st(X2, Y2, P)
        thing(t, s2, d - 2.8, "wood", 0.62, 2.4, -0.24 * (np.mod(s_, 4.4) < 1.2), 0.4, 1.0, (8, 10), 0.4)
    t.paint(sl, 0.46 * E.aa(sh), (0.02, 0.10, 0.18))
    order = sorted(range(n), key=lambda k: math.sin(fr[k][0]) + 0.3 * (k % 2))
    for k in order:
        a, L, b = fr[k]
        d, u, v, q, comb = leaf(a, L, b)
        t.paint(sl, E.aa(d - 0.9), (0.02, 0.09, 0.08), cover=True)
        side = v * (math.cos(a) * -0.83 - math.sin(a) * -0.55)                      # which half of the leaf faces the sun
        val = 0.46 + 0.26 * np.sign(side) * -1 + 0.14 * (comb - 0.5) + 0.22 * math.cos(a + 2.2) * -0.6 - 0.24 * np.clip(0.3 - q, 0, 1) * 2
        val = np.where(np.abs(v) < 0.6, 0.86, val)
        t.paint(sl, E.aa(d), rc("green", np.clip(val, 0.05, 1)), cover=True)
    for k in range(4):
        a = k * 1.7 + seed
        p = (c[0] + 3.6 * math.cos(a), c[1] + 3.0 * math.sin(a))
        s3 = E.bwin([p], 6)
        d = np.hypot(E.XM[s3] - p[0], E.YM[s3] - p[1] * ASP) - 2.7
        thing(t, s3, d, "wood", 0.42, 2.5, 0, 0.55, 0.8, None)


def planks(X, Y, w, seed, along="x"):
    a, b = (X, Y) if along == "x" else (Y, X)
    j = np.floor(b / w)
    f = b / w - j
    v = 0.60 + 0.16 * (S.hash2(j, j * 0, seed) - 0.5) + 0.16 * (S.noise(a, b * 7, 16, seed + 1) - 0.5) + 0.05 * (S.noise(a, b * 5, 5, seed + 2) - 0.5)
    return np.where(f < 0.14, 0.12, np.where(f < 0.30, v + 0.14, v))


def jetty(t):
    """Planks out from the left shore, and at its end the pin a paddle turns on."""
    for y in (246, 276):
        s2 = E.bwin([(30, y)], 12)
        d = np.hypot(E.XM[s2] - 30, E.YM[s2] - y * ASP) - 3.6
        thing(t, s2, d, "wood", 0.5, 3, 0, 0.5, 1, (8, 12), 0.5)
    sl = E.mwin(0, 236, 52, 294)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, -9, 247 * ASP, 34 + 2 * np.sin(np.floor(Y / 6) * 5.1), 275 * ASP)
    thing(t, sl, d, "wood", 0.6, 1.2, planks(X, Y, 6, 3) - 0.6, 0.3, 1.0, (8, 12), 0.55)
    for k in range(5):
        for x in (4, 27):
            s3 = E.bwin([(x, 249.6 + k * 5)], 3)
            t.paint(s3, E.aa(np.hypot(E.XM[s3] - x, E.YM[s3] - (249.6 + k * 5) * ASP) - 0.8), rc("wood", 0.05))
    # somebody's hat and somebody's book, left on it
    s4 = E.bwin([(13, 262)], 20)
    X, Y = E.XM[s4], E.YM[s4]
    q = np.hypot(X - 13, (Y - 262 * ASP) * 1.04)
    a = np.arctan2(Y - 262 * ASP, X - 13)
    thing(t, s4, q - 11, "yel", 0.55, 4, 0.22 * np.cos(q * 3.1) + 0.08 * np.cos(a * 18), 0.4, 1, (3, 4), 0.5)
    thing(t, s4, q - 5.6, "yel", 0.72, 5, 0.15 * np.cos(q * 3.1), 0.7, 0.7, (2, 3), 0.4)
    t.paint(s4, E.aa(np.abs(q - 6.0) - 0.9), rc("red", 0.5))


def hut(t):
    """The hut on the south islet: thatch, a door the ball goes in at, and a window that is lit after dark."""
    cx, cy = 104.0, 347.0
    sl = E.bwin([(cx, cy + 10)], 54)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - cx, Y - cy * ASP
    wall = E.sd_box(X, Y, cx - 25, (cy + 2) * ASP, cx + 25, (cy + 39) * ASP)
    thing(t, sl, wall, "wood", 0.66, 1.5, 0.12 * np.cos(X * TAU / 4.2) + 0.1 * (S.noise(X * 4, Y, 9, 6) - 0.5) - 0.34 * E.smooth(12, 0, y - 24), 0.2, 1.0, (10, 13), 0.5)
    door = np.minimum(E.sd_box(X, Y, cx - 10, (cy + 25) * ASP, cx + 10, (cy + 41) * ASP), np.hypot(x, y - 25 * ASP) - 10)
    t.paint(sl, E.aa(door - 2.2), rc("wood", 0.12), cover=True)
    t.paint(sl, E.aa(np.abs(door - 1.4) - 0.9), rc("yel", 0.8), cover=True)
    t.paint(sl, E.aa(door), (0.05, 0.02, 0.06), cover=True)
    for sx in (-17.0, 17.0):
        w = E.sd_box(X, Y, cx + sx - 3.6, (cy + 26) * ASP, cx + sx + 3.6, (cy + 33) * ASP)
        t.paint(sl, E.aa(w - 1.4), rc("wood", 0.10), cover=True)
        m = E.wwin(cx + sx - 3, cy + 26, cx + sx + 3, cy + 33)
        t.lit.append((m, np.ones(t.lab[m].shape, bool), 0))
    # the roof: a cone of thatch, in three skirts, ragged at the hem
    for k, (rx, ry, oy) in enumerate(((33, 21, 6), (24, 16, -3), (14, 10.5, -11))):
        a = np.arctan2((y - oy) / ry, x / rx)
        rag = 0.05 * np.sin(a * 31 + k) + 0.05 * (S.hash2(np.floor(a * 14), a * 0, k) - 0.5)
        q = np.hypot(x / rx, (y - oy) / ry)
        d = (q - 1 - rag) * ry
        straw = 0.30 * (S.noise(a * 60, q * 3, 1.6, k) - 0.5) + 0.12 * np.sin(a * 44)
        thing(t, sl, d, "yel" if k == 9 else "sand", 0.62 - 0.24 * np.cos(a - 0.98) - 0.10 * q, 3, straw, 0.22, 1.0, (4, 7), 0.55)
    thing(t, sl, np.hypot(x, y + 16) - 3.2, "wood", 0.6, 3, 0, 0.6, 1, None)


def sail(t):
    """A catamaran drawn up on the beach; its sail is the first display."""
    sl = E.mwin(154, 22, 320, 126)
    X, Y = E.XM[sl], E.YM[sl]
    for y0, y1 in ((112, 112), (102, 101)):
        A, B = T((178, y0)), T((308, y1))
        s, q = E.pline_st(X, Y, [A, B])[1], (Y - (A[1] + (B[1] - A[1]) * (X - A[0]) / (B[0] - A[0])))
        f = (X - A[0]) / (B[0] - A[0])
        w = 7.0 * np.sqrt(np.clip(np.minimum(f * 5.0, 1) * np.clip((1 - f) * 14 + 0.3, 0, 1), 0, 1))
        d = np.maximum(np.abs(q) - w, np.maximum(A[0] - X, X - B[0]))
        thing(t, sl, d, "wall", 0.80, 5, -0.04 * q, 0.4, 1, (6, 9), 0.5)
        t.paint(sl, E.aa(np.maximum(np.abs(q - 1.6) - 1.5, d + 1.5)), rc("hull", 0.5))
    cloth = E.sd_poly(X, Y, [T(p) for p in spline([(164, 100), (166, 60), (170, 34), (230, 31), (290, 33), (316, 38), (312, 70), (314, 98), (240, 101)], 4, True)])
    u = (X * 0.42 + Y) / 13.0
    band = np.floor(u) % 3
    f = u - np.floor(u)
    fold = 0.10 * np.sin(X / 9.0 + Y / 31.0) + 0.05 * (S.noise(X, Y, 8, 44) - 0.5)
    v = np.where(band == 0, 0.30, np.where(band == 1, 0.52, 0.97)) + fold - 0.08 * (f < 0.08)
    thing(t, sl, cloth, "sail", 0.6, 3, np.clip(v, 0.02, 1) - 0.6, 0.22, 1.1, (6, 9), 0.5)
    mast = np.minimum(E.sd_seg(X, Y, T((167, 30)), T((161, 118))) - 2.0, E.sd_seg(X, Y, T((163, 99)), T((316, 97))) - 1.8)
    thing(t, sl, mast, "wall", 0.72, 2, 0, 0.5, 1.0, (3, 5), 0.5)
    bez = E.sd_box(X, Y, 173, 41.5 * ASP, 307, 94.5 * ASP)
    t.paint(sl, E.aa(bez - 1.0), INK, cover=True)
    t.paint(sl, E.aa(bez), rc("wood", 0.72 + 0.2 * lit(bez)), cover=True)
    t.paint(sl, E.aa(bez + 1.6), (0.03, 0.02, 0.02), cover=True)
    for x in range(180, 306, 21):                                                 # lashed on
        for y in (41.3, 94.7):
            s3 = E.bwin([(x, y)], 4)
            d = E.sd_seg(E.XM[s3], E.YM[s3], T((x - 1, y - 1.4)), T((x + 1, y + 1.4))) - 0.9
            thing(t, s3, d, "sand", 0.9, 1, 0, 0.3, 0.7, None)


def canoe(t):
    """The outrigger at its mooring: a bumper."""
    c, deg = (124, 78), -58
    sl = E.bwin([c], 48)
    X, Y = E.XM[sl], E.YM[sl]
    u, v = rot(X, Y, c, deg)
    w = 7.4 * np.sqrt(np.clip(1 - (u / 33.0) ** 2, 0, 1))
    hull = np.maximum(np.abs(v) - w, np.abs(u) - 33)
    ama = np.maximum(np.abs(v - 18) - 2.6 * np.sqrt(np.clip(1 - (u / 22.0) ** 2, 0, 1)), np.abs(u) - 22)
    thing(t, sl, ama, "sail", 0.42, 2.4, 0, 0.5, 1, (8, 11), 0.42)
    thing(t, sl, hull, "red", 0.55, 4, 0, 0.6, 1.1, (8, 11), 0.5)
    ins = np.maximum(np.abs(v) - w + 2.4, np.abs(u) - 25)
    t.paint(sl, E.aa(ins), rc("wood", np.clip(0.32 + 0.05 * v + 0.12 * (np.mod(u, 6) < 1), 0, 1)), cover=True)
    for a in (-13, 13):
        d = np.maximum(np.abs(u - a - 0.02 * v * v * np.sign(a)) - 1.5, np.maximum(-6 - v, v - 20))
        thing(t, sl, d, "wood", 0.78, 1.5, 0, 0.4, 0.8, (3, 5), 0.4)
    for a in (-19, 0, 19):
        thing(t, sl, np.maximum(np.abs(u - a) - 2.0, np.abs(v) - w * 0.8), "wood", 0.7, 1.2, 0, 0.4, 0.7, None)
    s2 = E.bwin([(124, 78)], 14)
    q = np.hypot(E.XM[s2] - 124, E.YM[s2] - 78 * ASP)
    t.paint(s2, E.aa(q - 7.2), INK, cover=True)
    t.paint(s2, E.aa(q - 6.4), rc("yel", 0.9), cover=True)
    m = E.wwin(116, 71, 132, 85)
    qq = np.hypot(E.XW[m] - 124, E.YW[m] - 78 * ASP)
    t.lit.append((m, qq < 4.6, 1))


def tower(t):
    """The lifeguard's tower from above: a deck of planks, a rail, his board of scores, his things."""
    sl = E.mwin(70, 396, 252, 480)
    X, Y = E.XM[sl], E.YM[sl]
    for x in (90, 228):
        for y in (408, 466):
            s2 = E.bwin([(x, y)], 12)
            thing(t, s2, np.hypot(E.XM[s2] - x, E.YM[s2] - y * ASP) - 4.4, "wood", 0.45, 3, 0, 0.5, 1, (12, 18), 0.4)
    d = E.sd_box(X, Y, 85, 402 * ASP, 236, 469 * ASP)
    thing(t, sl, d, "wood", 0.62, 1.4, planks(X, Y, 6.4, 13) - 0.62, 0.3, 1.1, (10, 15), 0.55)
    rail = np.abs(d + 2.4) - 1.6
    thing(t, sl, rail, "wall", 0.86, 1.6, 0, 0.34, 0.8, (3, 4), 0.45)
    bez = E.sd_box(X, Y, 92, 409 * ASP, 228, 463 * ASP)
    thing(t, sl, bez - 0.6, "red", 0.52, 1.8, 0, 0.7, 1.0, (4, 6), 0.55)
    t.paint(sl, E.aa(bez + 2.6), (0.03, 0.02, 0.02), cover=True)
    # a ring buoy on one corner of the rail and a torpedo float on the other
    s3 = E.bwin([(234, 403)], 16)
    X, Y = E.XM[s3], E.YM[s3]
    q, a = np.hypot(X - 234, Y - 403 * ASP), np.arctan2(Y - 403 * ASP, X - 234)
    d = np.abs(q - 7.4) - 3.3
    red = (np.mod(a / TAU * 4 + 0.13, 1) < 0.36)
    thing(t, s3, d, "wall", 0.88, 3, 0, 0.4, 1, (4, 6), 0.5)
    t.paint(s3, E.aa(d) * red, rc("red", np.clip(0.55 + 0.5 * lit(d), 0, 1)))


def logs(t):
    """Driftwood: the guide down to her left fin, and the long log that parts the pool from the rip."""
    for pts, r0, r1, sd in (([(8, 488), (34, 506), (68, 517), (101, 531)], 6.0, 4.4, 3), ([(214, 532), (232, 522), (258, 503)], 4.4, 6.4, 5)):
        P = [T(p) for p in spline(pts, 8)]
        sl = E.bwin(pts, 18)
        X, Y = E.XM[sl], E.YM[sl]
        d, s, side = E.pline_stn(X, Y, P)
        tot = s.max()
        r = r0 + (r1 - r0) * s / tot + 0.9 * (S.noise(s, side * 0, 13, sd) - 0.5) * 2
        g = side * d / r
        tex = 0.26 * (S.noise(s / 6, g * 6 + 9, 1.0, sd + 1) - 0.5) - 0.16 * g * g - 0.22 * (S.noise(s / 5, g * 4, 0.9, sd + 2) > 0.80)
        thing(t, sl, d - r, "rock", 0.86, 5, tex * 1.1, 0.34, 1.1, (7, 10), 0.55)
        t.paint(sl, E.aa(d - r + 1.5) * E.smooth(0.55, 0.75, S.noise(s / 9, g * 3, 1.0, sd + 5)) * 0.5, rc("sand", np.clip(0.7 + tex, 0, 1)))
        for f, l, a in (((0.30, 9, -1), (0.62, 8, 1)) if sd == 3 else ()):                              # stubs of branches
            k = int(f * (len(P) - 1))
            q, n = P[k], (P[k + 1][0] - P[k][0], P[k + 1][1] - P[k][1])
            m = math.hypot(*n)
            tip = (q[0] + n[0] / m * 5 + a * n[1] / m * l, q[1] + n[1] / m * 5 - a * n[0] / m * l)
            if a > 0:
                continue
            d2 = E.sd_seg(X, Y, q, tip) - 1.9
            thing(t, sl, d2, "rock", 0.88, 2, 0, 0.4, 1, (4, 6), 0.4)


def marker(t, c, which):
    """A sandbar's marker: a painted float the ball knocks. Its lamp is lit when that bar wants hitting."""
    s = E.bwin([c], 14)
    X, Y = E.XM[s], E.YM[s]
    q = np.hypot(X - c[0], Y - c[1] * ASP)
    a = np.arctan2(Y - c[1] * ASP, X - c[0])
    thing(t, s, q - 8.6, "wall", 0.86, 4, 0, 0.34, 1.1, (6, 9), 0.5)
    t.paint(s, E.aa(np.abs(q - 7.0) - 1.6) * (np.mod(a / TAU * 6, 1) < 0.5), rc("red", np.clip(0.5 + 0.2 * lit(q), 0, 1)))
    t.paint(s, E.aa(q - 5.2), INK)
    m = E.wwin(c[0] - 6, c[1] - 6, c[0] + 7, c[1] + 6)
    qq = np.hypot(E.XW[m] - c[0], E.YW[m] - c[1] * ASP)
    t.lit.append((m, qq < 4.4, which))


def beach_end(t):
    """Mabel's end of the beach: her surfboard (the table's name is on it), her towel, her sandals, her flask."""
    c, deg = (36, 580), 84
    sl = E.bwin([c], 66)
    X, Y = E.XM[sl], E.YM[sl]
    u, v = rot(X, Y, c, deg)
    w = 13.5 * np.sqrt(np.clip(1 - np.abs((u + 4) / 55.0) ** 2.6, 0, 1))
    d = np.maximum(np.abs(v) - w, np.abs(u + 2) - 54)
    val = 0.93 - 0.02 * v
    thing(t, sl, d, "wall", 0.9, 4, val - 0.9, 0.3, 1.1, (6, 9), 0.5)
    t.paint(sl, E.aa(np.maximum(np.abs(np.abs(v) - 9.2) - 1.1, d + 1.8)), rc("red", 0.55), cover=True)
    t.paint(sl, E.aa(np.maximum(np.abs(np.abs(v) - 6.9) - 0.6, d + 1.8)), rc("yel", 0.3), cover=True)


def disc_at(t, c, r, ramp, v=0.7, tex=0, cast=(4, 6), rnd=4):
    s2 = E.bwin([c], r + 12)
    q = np.hypot(E.XM[s2] - c[0], E.YM[s2] - c[1] * ASP)
    thing(t, s2, q - r, ramp, v, rnd, tex, 0.5, 1.0, cast, 0.5)
    return s2, q


ICONS = dict(turtle="0010100/0111110/1111111/1111111/0111110/0010100/0000000", monkey="0111110/1111111/1010101/0111110/0100010/0111110/0011100",
             hut="0001000/0011100/0111110/1111111/0111110/0110110/0110110", canoe="0000001/1000011/1111110/0111100/0010010/0011111/0000000")


def small_things(t):
    """The floats of her swimming lane under the tower; four painted stones for the four rounds; what else she brought."""
    P = [T(p) for p in spline([(90, 468), (124, 477), (160, 479), (200, 477), (238, 467)], 8)]
    sl = E.bwin([(88, 462), (240, 484)], 12)
    d, st = E.pline_st(E.XM[sl], E.YM[sl], P)
    thing(t, sl, d - 1.1, "sand", 0.75, 1, 0.2 * (np.mod(st, 3) < 1.2), 0.2, 0.9, (4, 6), 0.45)
    t.zone, t.floats = "low", []
    for k in range(8):
        i = int((k + 0.5) / 8 * (len(P) - 1))
        c = (P[i][0], P[i][1] / ASP)
        disc_at(t, c, 6.2, "wall" if k % 2 else "red", 0.8 if k % 2 else 0.6)
        m = E.wwin(c[0] - 5, c[1] - 5, c[0] + 6, c[1] + 5)
        t.floats.append((m, np.hypot(E.XW[m] - c[0], E.YW[m] - c[1] * ASP) < 3.6, k))
    for k, (n, m) in enumerate(ICONS.items()):
        c = (66 - k * 0.8, 553 + 21.5 * k)
        s2, q = disc_at(t, c, 10.6, "rock", 0.18)
        t.paint(s2, E.aa(np.abs(q - 8.6) - 0.8), rc("rock", 1.0))
        bits = np.array([[ch == "1" for ch in r] for r in m.split("/")], bool)
        x0, y0 = int(c[0]) - 3, int(c[1]) - 3
        w = (slice(y0, y0 + 7), slice(x0, x0 + 7))
        t.floats.append((w, bits, 8 + k))
    t.zone = None
    # sandals, a bucket, a crab's tracks
    for x, y, a in ((10, 536, -66), (13, 550, -50)):
        s2 = E.bwin([(x, y)], 14)
        u, v = rot(E.XM[s2], E.YM[s2], (x, y), a)
        thing(t, s2, E.sd_ell(u, v + 0.02 * u * u, (0, 0), 9, 4.2), "yel", 0.8, 3, 0, 0.4, 1, (3, 4), 0.45)
        t.paint(s2, E.aa(np.minimum(E.sd_seg(u, v, (4, 0), (-1, 3.4)), E.sd_seg(u, v, (4, 0), (-1, -3.4))) - 0.9), rc("red", 0.5))
    s2, q = disc_at(t, (17, 628), 10, "red", 0.62, 0, (7, 10))
    t.paint(s2, E.aa(q - 7.8), rc("red", 0.1), cover=True)
    t.paint(s2, E.aa(q - 6.6), rc("sand", 0.6 + 0.3 * S.noise(E.XM[s2], E.YM[s2], 3, 4)), cover=True)
    for x, y, r, a, rp in ((130, 392, 6, 0.3, "red"), (72, 392, 5, 1.0, "yel"), (4, 40, 6, 0.6, "red"), (3, 150, 5, 0.1, "yel"), (314, 160, 6, 0.9, "red"), (312, 452, 5, 0.4, "yel"), (4, 440, 5.5, 0.2, "red"), (212, 212, 4.5, 0.5, "red")):
        s2 = E.bwin([(x, y)], r + 8)
        u, v = E.XM[s2] - x, E.YM[s2] - y * ASP
        q, w = np.hypot(u, v), np.arctan2(v, u) + a
        k = np.abs(np.mod(w / TAU * 5, 1) - 0.5) * 2
        thing(t, s2, q - r * (0.34 + 0.75 * k ** 1.5), rp, 0.7, 3, 0.2 * (S.noise(u + 40, v + 40, 1.4, 5) - 0.5), 0.4, 0.9, (3, 4), 0.45)
    # and on the far shore a red flag, for those who can read one
    sl = E.bwin([(302, 534)], 34)
    X, Y = E.XM[sl], E.YM[sl]
    pole = E.sd_seg(X, Y, T((307, 556)), T((307, 518))) - 1.5
    thing(t, sl, pole, "wall", 0.8, 1.5, 0, 0.5, 1, (9, 12), 0.5)
    f = np.clip((306 - X) / 24, 0, 1)
    yy = Y - 519 * ASP - 2.0 * np.sin(f * 5.0)
    flag = np.maximum(np.maximum(X - 305.5, 282 - X + 0.5 * np.abs(yy - 7)), np.abs(yy - 7) - 7.2)
    thing(t, sl, flag, "red", 0.55, 2, 0.22 * np.cos(f * 7.5), 0.3, 1, (9, 12), 0.5)


def letters(t, s, c, deg, size, col, edge=None, font=None):
    """Lettering at any angle, at master resolution, with a dark edge."""
    m = E.text_mask(s, font or E.F5).astype(np.float32)
    h, w = m.shape
    sl = E.bwin([c], max(h, w) * size * 0.6 + 4)
    X, Y = E.XM[sl], E.YM[sl]
    u, v = rot(X, Y, c, deg)
    i, j = np.floor(u / size + w / 2).astype(int), np.floor(v / size + h / 2).astype(int)
    ok = (i >= 0) & (i < w) & (j >= 0) & (j < h)
    a = np.where(ok, m[np.clip(j, 0, h - 1), np.clip(i, 0, w - 1)], 0)
    if edge is not None:
        b = np.maximum.reduce([shift(a, x, y) for x in (-1, 0, 1, 2) for y in (-1, 0, 1, 2)])
        t.paint(sl, b, edge)
    t.paint(sl, a, col)

# ================================================================================== the figures ==
def rgb8(*c):
    return np.array(c, np.float32) / 255


def fig(X, Y, parts):
    """A cartoon from distance fields, back to front: (d, colour, {line, round, k, clip}). Lit from the upper left,
    a warm shade at the lower right, a dark line round each part. Returns (rgb, alpha) for a sprite."""
    out, al = np.zeros(X.shape + (3,), np.float32), np.zeros(X.shape, np.float32)
    for q in parts:
        d, c = q[0], q[1]
        o = q[2] if len(q) > 2 else {}
        line, rd, k = o.get("line", 1.15), o.get("round", 5.0), o.get("k", 0.36)
        if "clip" in o:
            d = np.maximum(d, o["clip"])
        if line:
            a = E.aa(d - line)[..., None]
            out = out * (1 - a) + np.array(o.get("ink", INK), np.float32) * a
            al = np.maximum(al, a[..., 0])
        v = lit(d) * np.clip(1 + d / rd, 0, 1) if k else np.zeros(X.shape)
        col = np.asarray(c, np.float32) * (1 + k * v[..., None]) + 0.10 * np.clip(v, 0, 1)[..., None] * (k > 0)
        col = col * (1 - np.clip(-v, 0, 1)[..., None] * np.array((0.0, 0.10, 0.05)) * (k > 0))
        a = E.aa(d)[..., None] * o.get("a", 1.0)
        out = out * (1 - a) + np.clip(col, 0, 1) * a
        al = np.maximum(al, a[..., 0])
    return out, al


def seg(X, Y, a, b, r0, r1=None):
    """A limb: a round-ended bar that tapers."""
    r1 = r0 if r1 is None else r1
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(vx * vx + vy * vy, 1e-6), 0, 1)
    return np.hypot(X - a[0] - f * vx, Y - a[1] - f * vy) - (r0 + (r1 - r0) * f)


def ell(X, Y, c, a, b, deg=0):
    if deg:
        r = math.radians(deg)
        x, y = X - c[0], Y - c[1]
        return E.sd_ell(x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r), (0, 0), a, b)
    return E.sd_ell(X, Y, c, a, b)


TAN, TAN2, TAN3 = rgb8(190, 114, 74), rgb8(132, 70, 48), rgb8(238, 172, 122)
MX, MY = 158.0, 690.0                                                             # between her eyes, true units
WHITE, PINK, YEL, RED, NAVY = rgb8(250, 250, 244), rgb8(236, 110, 140), rgb8(255, 216, 84), rgb8(214, 40, 46), rgb8(30, 30, 84)


def fin(X, Y, c, tip):
    """An enormous green swim fin: a heel, a pocket with a strap, three ribs, a blade that spreads and splits at the end."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s = (X - c[0]) * ux + (Y - c[1]) * uy
    q = -(X - c[0]) * uy + (Y - c[1]) * ux
    f = np.clip(s / L, 0, 1)
    half = 6.0 + 7.2 * E.smooth(0.22, 0.95, f)
    end = L + 2.5 + 1.6 * np.cos(q / half * math.pi * 2.0) - 0.05 * q * q
    d = np.maximum(np.abs(q) - half, np.maximum(-s - 4, s - end))
    d = np.where(s < 1, np.hypot(s - 1, q) - 6.6, d)
    up = -np.sign(uy * 0.2 + ux) * q / half                                         # + on the side toward the light
    v = 0.55 + 0.13 * up 
    ribs = (np.abs(np.abs(q) - half * 0.50) < 0.9) & (s > L * 0.30) | (np.abs(q) < 0.9) & (s > L * 0.42)
    v = np.where(ribs, 0.84, v)
    v = np.where(np.abs(np.abs(q) - half * 0.50 - 1.5) < 0.6, np.where(s > L * 0.3, 0.32, v), v)
    v = np.where((np.abs(q) > half - 1.7) & (s > 6), 0.72 + 0.16 * up, v)
    rgb = rc("green", np.clip(v, 0, 1))
    pocket = np.hypot((s - 6) / 1.7, q) - 6.0
    rgb = np.where((np.abs(pocket) < 0.7)[..., None] & (s > 6)[..., None], rc("green", 0.15), rgb)
    strap = np.abs(s - 5.5 + 0.08 * q * q) < 1.7
    rgb = np.where(strap[..., None], rc("yel", 0.9), rgb)
    hole = np.hypot((s + 0.8) / 1.05, q) - 4.6
    rgb = np.where((hole < 1.0)[..., None], rc("green", 0.1), rgb)
    rgb = np.where((hole < 0)[..., None], np.array(rgb8(214, 138, 92)) * (1 - 0.03 * (q + s))[..., None], rgb)
    return d, np.clip(rgb, 0, 1)


def paddle(X, Y, c, tip):
    """A canoe paddle, for the two on the shores."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s, q = (X - c[0]) * ux + (Y - c[1]) * uy, -(X - c[0]) * uy + (Y - c[1]) * ux
    half = np.where(s < L * 0.42, 3.4, 3.4 + 4.4 * E.smooth(0.42, 0.66, s / L))
    d = np.maximum(np.abs(q) - half, np.maximum(-s, s - L - 3 + 0.12 * q * q))
    d = np.minimum(d, np.hypot(s, q) - 6.2)
    v = 0.74 - 0.05 * q * np.sign(ux) + 0.10 * np.sin(q * 2.1 + s * 0.1)
    rgb = rc("wood", np.clip(v, 0, 1))
    band = (s > L * 0.72) & (s < L * 0.86)
    rgb = np.where(band[..., None], rc("red", 0.55 - 0.03 * q), rgb)
    rgb = np.where(((np.abs(s - L * 0.72) < 0.9) | (np.abs(s - L * 0.86) < 0.9))[..., None], rc("wall", 1.0), rgb)
    rgb = np.where((np.hypot(s, q) < 5.4)[..., None], rc("rock", 0.8 - 0.06 * (q + s)), rgb)
    rgb = np.where((np.hypot(s, q) < 2.2)[..., None], rc("rock", 0.1), rgb)
    return d, np.clip(rgb, 0, 1)


def mabel_plate(t):
    """What of her never changes: the ring, her costume, an arm behind her head, and two long brown legs, bent over the
    ring at the knee, that go up to feet in fins."""
    sl = E.mwin(66, 520, 256, 640)
    X, Y = E.XM[sl], E.YM[sl]
    c = (158.0, 738.0)
    ro, ri = ell(X, Y, c, 74, 39), ell(X, Y, (158, 733), 41, 18)
    t.paint(sl, 0.55 * np.clip(0.5 - shift(ro, 16, 22) / 5, 0, 1), (0, 0.06, 0.16))
    ring = np.maximum(ro, -ri)
    a = np.arctan2((Y - 736) * 1.9, X - 158)
    q = np.clip((ro / np.minimum(ro + ri * -1, -0.01)), 0, 1)                      # 0 at its outer edge, 1 at its inner
    white = np.mod(a / TAU * 8 + 0.02, 1) < 0.42
    top = np.exp(-((q - 0.42) / 0.16) ** 2)
    v = 0.60 + 0.34 * lit(ro) * np.clip(1 + ro / 14, 0, 1) + 0.10 * top
    t.paint(sl, E.aa(ring - 1.2), INK, cover=True)
    t.paint(sl, E.aa(ring), np.where(white[..., None], rc("wall", np.clip(v + 0.32, 0.4, 1)), rc("red", np.clip(v - 0.08, 0, 1))), cover=True)
    t.paint(sl, E.aa(ring + 1) * E.smooth(0.55, 0.95, top) * (np.abs(np.mod(a + 2.4, TAU) - math.pi) < 1.6) * 0.75, (1, 0.97, 0.95), cover=True)
    t.paint(sl, E.aa(np.abs(np.abs(q - 0.12)) * 14 - 0.5) * E.aa(ring + 1) * 0.35, (0.35, 0.02, 0.05), cover=True)  # its seam
    t.paint(sl, E.aa(ri), rc("deep", np.clip((Y - 720) / 24, 0, 1)), cover=True)
    suit, frill = rgb8(134, 42, 146), rgb8(232, 130, 220)
    neck = 727.0 + 0.030 * (X - 158) ** 2 * -1 + 6
    parts = [(np.minimum(seg(X, Y, (141, 725), (172, 726), 7), seg(X, Y, (158, 728), (158, 770), 17, 20)), TAN),
             (np.abs(Y - 713 - 0.02 * (X - 158) ** 2) - 0.4, TAN2, dict(line=0, k=0, clip=np.abs(X - 158) - 8)),
             (np.maximum(seg(X, Y, (158, 734), (158, 772), 17.4, 21), neck - Y), suit),
             (seg(X, Y, (146, 719), (149, 734), 2.2), suit), (seg(X, Y, (170, 719), (167, 734), 2.2), suit)]
    for k in range(9):                                                             # a ruffle along the top of it
        x = 158 + (k - 4) * 4.0
        parts.append((ell(X, Y, (x, 735.5 - 0.030 * (x - 158) ** 2), 2.9, 4.2), frill if k % 2 else rgb8(255, 226, 246), dict(line=0.8, round=3)))
    for kx, ky in ((146, 748), (170, 748), (152, 756), (164, 757), (158, 749), (142, 758), (175, 758)):
        parts.append((np.hypot(X - kx, Y - ky) - 1.5, frill, dict(line=0, k=0)))
    # the arm behind her head
    parts += [(np.minimum(seg(X, Y, (141, 725), (126, 706), 5.2, 4.2), seg(X, Y, (126, 706), (142, 692), 4.0, 3.2)), TAN)]
    rgb, al = fig(X, Y, parts)
    t.paint(sl, al, rgb, cover=True)
    for sg in (-1, 1):
        hip, knee, ank = (158 + sg * 12, 757), (158 + sg * 59, 717), (158 + sg * 48, 641)
        S_ = -1 if sg < 0 else 1
        thigh, shin = seg(X, Y, hip, knee, 9.6, 7.4), np.minimum(seg(X, Y, knee, (knee[0] - S_ * 2, 690), 7.4, 6.4), seg(X, Y, (knee[0] - S_ * 2, 690), ank, 6.4, 4.4))
        calf = seg(X, Y, (knee[0] + S_ * 1.6, 706), (knee[0] - S_ * 1.5, 678), 6.6, 4.0)
        shin = np.minimum(shin, calf)
        t.paint(sl, 0.45 * E.aa(shift(np.minimum(thigh, shin), 9, 12)), (0.03, 0.02, 0.10))
        parts = [(thigh, TAN, dict(round=7, k=0.45)),
                 (np.maximum(seg(X, Y, hip, knee, 10.8, 8.8), np.abs(X - 158) - 21 - 0.5 * (Y - 748)), suit),
                 (shin, TAN, dict(round=6, k=0.45)),
                 (ell(X, Y, (knee[0], knee[1] - 1), 5.0, 5.4), rgb8(226, 154, 106), dict(line=0, k=0.5)),
                 (np.abs(ell(X, Y, (knee[0], knee[1] - 0.6), 5.6, 6.2)) - 0.5, TAN2, dict(line=0, k=0, clip=np.maximum(knee[1] + 1.4 - Y, np.abs(X - knee[0]) - 4.4))),
                 (np.abs(ell(X, Y, (knee[0], knee[1] - 0.6), 5.6, 6.2)) - 0.4, TAN2, dict(line=0, k=0, clip=np.maximum(Y - knee[1] + 4.0, np.abs(X - knee[0]) - 3.6))),
                 (seg(X, Y, (knee[0] - S_ * 1 - 1.6, 700), (ank[0] - 1.6, ank[1] + 14), 1.0, 0.7), TAN3, dict(line=0, k=0)),      # the shin of a swimmer
                 (seg(X, Y, (hip[0] + sg * 18, hip[1] - 19), (knee[0] - sg * 7, knee[1] + 2), 1.1), TAN3, dict(line=0, k=0))]
        rgb, al = fig(X, Y, parts)
        t.paint(sl, al, rgb, cover=True)


def daisy(X, Y, c, r, col, eye):
    a = np.arctan2(Y - c[1], X - c[0])
    q = np.hypot(X - c[0], Y - c[1])
    return [(q - r * (0.80 + 0.20 * np.cos(5 * a + c[0])), col, dict(line=0.75, round=3, k=0.3, ink=(0.25, 0.04, 0.16))), (q - r * 0.36, eye, dict(line=0, k=0))]


def mabel_head(X, Y, mood, dx=0, dy=0):
    """mood: "serene", "point", "grin", "look", "ow"."""
    x0, y0 = MX + dx, MY + dy
    P = lambda *q: [(x0 + a, y0 + b) for a, b in q]                                # noqa: E731
    parts = [(np.minimum(ell(X, Y, (x0, y0 + 3), 17.4, 18.5), ell(X, Y, (x0, y0 + 13), 11, 9.0)), TAN, dict(round=9, k=0.40))]
    # lines of seventy-five summers, and her cheeks
    for sg in (-1, 1):
        parts += [(ell(X, Y, (x0 + sg * 10.2, y0 + 9.0), 4.2, 3.4), rgb8(226, 122, 92), dict(line=0, k=0.2)),
                  (np.abs(ell(X, Y, (x0 + sg * 6.0, y0 + 12.5), 4.6, 6.4)) - 0.42, TAN2, dict(line=0, k=0, clip=np.maximum(-sg * (X - x0) + 7.2, np.abs(Y - y0 - 11.5) - 4.0)))]
        for hx_, hy_, r in ((17.0, 1.0, 2.6), (18.0, 4.6, 2.2), (16.6, 7.6, 1.8)):   # and white curls that got out
            parts += [(np.hypot(X - x0 - sg * hx_, Y - y0 - hy_) - r, rgb8(236, 240, 244), dict(line=0.8, round=2.5, k=0.4))]
    parts += [(np.maximum(np.abs(Y - y0 - 20.0 - 0.02 * (X - x0) ** 2) - 0.4, np.abs(X - x0) - 5), TAN2, dict(line=0, k=0))]
    # the cap: rubber, and a garden on it
    cap = np.maximum(ell(X, Y, (x0, y0 - 7), 20.6, 17.0), Y - (y0 - 6.5) - 0.012 * (X - x0) ** 2 * -1 - 2.0)
    parts += [(cap, rgb8(232, 92, 128), dict(round=8)),
              (np.maximum(np.abs(Y - (y0 - 5.6) + 0.012 * (X - x0) ** 2) - 1.5, np.abs(X - x0) - 19.6), rgb8(255, 176, 180), dict(line=0.9, k=0.2))]
    for a, b, r, k in ((-14, -9, 4.6, 0), (15, -10, 4.6, 1), (0, -10, 4.9, 2), (-8, -14.5, 5.2, 1), (8, -14.5, 5.2, 0), (-16, -16, 4.3, 2), (17, -17, 4.2, 2),
                       (0, -19.5, 5.2, 0), (-10, -21.5, 4.6, 2), (10, -21.5, 4.6, 1), (0, -25.5, 4.0, 1)):
        parts += daisy(X, Y, (x0 + a, y0 + b), r, [WHITE, YEL, rgb8(255, 132, 100)][k], [YEL, RED, YEL][k])
    # nose
    parts += [(ell(X, Y, (x0 + 0.3, y0 + 7.0), 3.0, 2.9), rgb8(232, 156, 108), dict(line=0, k=0.5, round=3)),
              (np.maximum(np.abs(np.hypot(X - x0 - 0.3, Y - y0 - 6.4) - 3.4) - 0.5, y0 + 7.4 - Y), TAN2, dict(line=0, k=0))]
    lens = [E.sd_poly(X, Y, P((sg * 2.6, -2.8), (sg * 12.0, -5.4), (sg * 20.5, -9.6), (sg * 18.0, -0.6), (sg * 13.5, 4.6), (sg * 6.0, 4.4), (sg * 2.8, 1.2))) for sg in (-1, 1)]
    up = 0
    if mood == "look":
        up = -13.0
    fr = [(shift(q, 0, int(up / E.DY)) if up else q) for q in lens]
    if mood in ("look", "ow"):
        for sg in (-1, 1):
            e = (x0 + sg * 7.4, y0 + 0.6)
            if mood == "look":
                parts += [(ell(X, Y, e, 5.6, 5.4), WHITE, dict(line=1.0, k=0.12)),
                          (np.hypot(X - e[0] - 0.4 - 0 * sg, Y - e[1] - 0.6) - 3.1, rgb8(34, 140, 60), dict(line=0.5, k=0)),
                          (np.hypot(X - e[0] - 0.4, Y - e[1] - 0.6) - 1.7, INK, dict(line=0, k=0)),
                          (np.hypot(X - e[0] + 1.1, Y - e[1] + 1.2) - 1.0, WHITE, dict(line=0, k=0)),
                          (np.maximum(np.abs(ell(X, Y, (e[0], e[1] + 0.6), 7.0, 8.4)) - 0.8, Y - e[1] + 5.0), rgb8(236, 232, 224), dict(line=0.6, k=0))]
            else:
                parts += [(np.minimum(seg(X, Y, (e[0] - 4 * sg, e[1] - 3), (e[0] + 1.5 * sg, e[1]), 0.8), seg(X, Y, (e[0] - 4 * sg, e[1] + 3), (e[0] + 1.5 * sg, e[1]), 0.8)), INK, dict(line=0, k=0))]
    if mood != "ow":
        parts += [(np.minimum(*fr) - 1.7, rgb8(255, 255, 248), dict(line=1.1, k=0.0, round=3))]
        parts += [(seg(X, Y, (x0 - 3.5, y0 + up - 1.8), (x0 + 3.5, y0 + up - 1.8), 1.0), rgb8(255, 255, 248), dict(line=0.8, k=0))]
        for q, sg in zip(fr, (-1, 1)):
            parts += [(q, rgb8(26, 22, 66), dict(line=0.4, k=0)),
                      (np.maximum(q + 0.8, (Y - y0 - up) + 0.35 * (X - x0 - sg * 10) + 1.4), rgb8(90, 90, 180), dict(line=0, k=0)),
                      (seg(X, Y, (x0 + sg * 10 - 3.2, y0 + up + 0.4), (x0 + sg * 10 - 0.4, y0 + up - 3.2), 0.75), WHITE, dict(line=0, k=0))]
    my = y0 + 14.0
    LIP = rgb8(200, 24, 62)
    if mood == "serene":
        parts += [(np.maximum(np.abs(ell(X, Y, (x0, my - 4.2), 7.6, 5.0)) - 1.25, my - 2.6 - Y), LIP, dict(line=0.5, k=0, ink=(0.32, 0.05, 0.10)))]
    elif mood == "point":
        parts += [(ell(X, Y, (x0 + 0.5, my + 0.6), 5.0, 3.8), LIP, dict(line=0.6, k=0)), (ell(X, Y, (x0 + 0.5, my + 0.8), 3.4, 2.4), rgb8(70, 8, 24), dict(line=0, k=0)),
                  (np.maximum(ell(X, Y, (x0 + 0.5, my + 0.8), 3.4, 2.4), Y - my + 0.3), WHITE, dict(line=0, k=0))]
    elif mood == "grin":
        m = np.maximum(ell(X, Y, (x0, my - 2.6), 9.4, 7.2), my - 2.4 - Y)
        parts += [(m - 1.0, LIP, dict(line=0.7, k=0)), (m + 0.4, WHITE, dict(line=0, k=0)), (np.maximum(m + 0.4, my + 1.6 - Y), rgb8(110, 14, 34), dict(line=0, k=0))]
    elif mood == "look":
        parts += [(ell(X, Y, (x0, my + 0.4), 3.6, 4.2), LIP, dict(line=0.6, k=0)), (ell(X, Y, (x0, my + 0.6), 2.0, 2.6), rgb8(70, 8, 24), dict(line=0, k=0))]
    else:
        parts += [(np.abs(Y - my - 1.2 * np.sin((X - x0) * 0.9)) - 0.9, LIP, dict(line=0.4, k=0, clip=np.abs(X - x0) - 6.5))]
    return parts


def cup(X, Y, c, deg=0):
    """A cup of tea, on its saucer."""
    x, y = c
    tea = ell(X, Y, (x, y - 4.4), 5.6, 1.7)
    return [(ell(X, Y, (x, y + 4.4), 11.0, 3.0), WHITE, dict(line=1.0, k=0.25)), (np.abs(ell(X, Y, (x, y + 4.0), 7.6, 1.8)) - 0.4, rgb8(60, 120, 190), dict(line=0, k=0)),
            (np.abs(ell(X, Y, (x + 7.6, y - 0.8), 3.4, 3.0)) - 0.9, WHITE, dict(line=0.8, k=0.2)),
            (np.maximum(ell(X, Y, (x, y - 4.6), 7.0, 9.0), y - 4.6 - Y), WHITE, dict(line=1.0, k=0.3, round=4)),
            (np.maximum(np.abs(Y - y + 0.4) - 1.0, ell(X, Y, (x, y - 4.6), 7.0, 9.0)), RED, dict(line=0, k=0.2)),
            (ell(X, Y, (x, y - 4.6), 7.0, 2.6), WHITE, dict(line=0.8, k=0)), (tea, rgb8(148, 78, 30), dict(line=0, k=0))]


def mabel(X, Y, mood):
    """The part of her that changes: head, right arm, and where the tea is."""
    parts = []
    hand = lambda x, y: ell(X, Y, (x, y), 4.2, 4.0)                                # noqa: E731
    if mood in ("serene", "look"):
        parts += cup(X, Y, (157, 748))
        parts += [(np.minimum(seg(X, Y, (175, 725), (190, 744), 5.2, 4.2), seg(X, Y, (190, 744), (172, 751), 4.0, 3.2)), TAN),
                  (np.minimum.reduce([hand(170, 752), seg(X, Y, (169, 750), (162, 752), 1.6), seg(X, Y, (169, 753), (162, 755.4), 1.6)]), TAN, dict(line=0.9)),
                  (seg(X, Y, (177, 747), (179, 752.6), 1.2), YEL, dict(line=0.7))]
    if mood == "point":
        parts += cup(X, Y, (157, 750))
        parts += [(np.minimum(seg(X, Y, (175, 725), (198, 716), 5.2, 4.4), seg(X, Y, (198, 716), (229, 711), 4.4, 3.2)), TAN),
                  (np.minimum.reduce([hand(233, 710), seg(X, Y, (235, 708), (249, 704.6), 2.1, 1.7), seg(X, Y, (231, 707), (233, 700.5), 1.7)]), TAN, dict(line=1.0)),
                  (np.abs(Y - 712 - 0.2 * (X - 236)) - 0.35, TAN2, dict(line=0, k=0, clip=np.abs(X - 235) - 2.6)),
                  (seg(X, Y, (223.5, 708.5), (224.5, 715), 1.3), YEL, dict(line=0.8))]
    if mood in ("grin", "ow"):
        parts += cup(X, Y, (157, 750 if mood == "grin" else 746))
        parts += [(np.minimum(seg(X, Y, (175, 725), (194, 726), 5.2, 4.4), seg(X, Y, (194, 726), (197, 703), 4.2, 3.2)), TAN),
                  (np.minimum.reduce([ell(X, Y, (197.5, 695), 6.2, 5.6), seg(X, Y, (194.5, 691), (193, 679.5), 2.5, 2.1)]), TAN, dict(line=1.0)),
                  (np.minimum.reduce([np.abs(Y - 692.6) - 0.4, np.abs(Y - 696.4) - 0.4]), TAN2, dict(line=0, k=0, clip=np.maximum(197 - X, X - 203.0))),
                  (seg(X, Y, (193.0, 706), (201, 706), 1.3), YEL, dict(line=0.8))]
    return fig(X, Y, parts + mabel_head(X, Y, mood))


def turtle(X, Y, c, deg, beat):
    """She rides the stream round and round; what is in it goes by her timetable."""
    a = math.radians(deg)
    x, y = X - c[0], Y - c[1]
    u, v = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    G, G2, SH = rgb8(120, 190, 70), rgb8(196, 226, 110), rgb8(150, 96, 52)
    parts = []
    for sg in (-1, 1):
        w = 0.5 if beat else -0.35
        parts += [(seg(u, v, (8, sg * 9), (8 + 12 * w - 4, sg * 23), 4.6, 2.4), G, dict(round=3)), (seg(u, v, (-12, sg * 7), (-19 - 3 * w, sg * 12), 3.2, 2.0), G, dict(round=3))]
    parts += [(ell(u, v, (20, 0), 6.4, 5.0), G, dict(round=4)), (np.minimum(np.hypot(u - 22, v - 3) - 1.1, np.hypot(u - 22, v + 3) - 1.1), INK, dict(line=0, k=0)),
              (ell(u, v, (0, 0), 16.5, 13.4), rgb8(226, 190, 110), dict(round=5)), (ell(u, v, (-0.5, 0), 14.0, 11.0), SH, dict(line=0.5, round=8, k=0.5))]
    d1, d2 = S.cells(u + 60, v + 60, 7.4, 3, 0.35)
    parts += [((d2 - d1) * 5 - 0.75, rgb8(70, 38, 30), dict(line=0, k=0, clip=ell(u, v, (-0.5, 0), 13.6, 10.6))), (np.hypot(u - 1, v) - 0.1, G2, dict(line=0, k=0))]
    return fig(X, Y, parts)


def monkey(X, Y, c, pose):
    """He throws the ball back. 0 sits with a coconut, 1 throws, 2 laughs."""
    F, F2, SK = rgb8(158, 100, 58), rgb8(100, 56, 38), rgb8(246, 200, 144)
    x, y = c
    P = [(np.abs(np.hypot(X - x - 15, Y - y - 8) - 7.0) - 1.5, F2, dict(clip=(X - x - 15) * 0.7 - (Y - y - 8) - 4)),
         (ell(X, Y, (x, y + 12), 10.4, 12.0), F, dict(round=7)), (ell(X, Y, (x, y + 14), 6.0, 8.0), SK, dict(line=0, k=0.2)),
         (seg(X, Y, (x - 6, y + 21), (x - 14, y + 23), 3.6, 3.0), F), (seg(X, Y, (x + 6, y + 21), (x + 14, y + 23), 3.6, 3.0), F)]
    if pose == 0:
        P += [(np.hypot(X - x, Y - y - 14) - 5.6, rgb8(110, 62, 40), dict(round=4, k=0.5)), (seg(X, Y, (x - 9, y + 6), (x - 5, y + 15), 3.0, 2.6), F), (seg(X, Y, (x + 9, y + 6), (x + 5, y + 15), 3.0, 2.6), F)]
    elif pose == 1:
        P += [(seg(X, Y, (x - 9, y + 6), (x - 18, y - 8), 3.2, 2.7), F), (np.hypot(X - x + 19, Y - y + 11) - 3.4, SK, dict(round=3)), (seg(X, Y, (x + 9, y + 6), (x + 17, y + 12), 3.0, 2.6), F)]
    else:
        P += [(seg(X, Y, (x - 9, y + 6), (x - 3, y + 14), 3.0, 2.6), F), (seg(X, Y, (x + 9, y + 6), (x + 3, y + 14), 3.0, 2.6), F)]
    for sg in (-1, 1):
        P += [(np.hypot(X - x - sg * 12.5, Y - y + 5) - 4.6, F, dict(round=3)), (np.hypot(X - x - sg * 12.8, Y - y + 5) - 2.5, SK, dict(line=0, k=0))]
    P += [(ell(X, Y, (x, y - 6), 12.0, 11.4), F, dict(round=7)), (np.minimum.reduce([ell(X, Y, (x - 4, y - 6.4), 5.2, 5.6), ell(X, Y, (x + 4, y - 6.4), 5.2, 5.6), ell(X, Y, (x, y), 7.8, 5.4)]), SK, dict(line=0, k=0.25, round=4))]
    for sg in (-1, 1):
        if pose == 2:
            P += [(np.maximum(np.abs(np.hypot(X - x - sg * 4, Y - y + 5) - 2.4) - 0.7, Y - y + 5), INK, dict(line=0, k=0))]
        else:
            P += [(np.hypot(X - x - sg * 4 , Y - y + 6.6) - 2.5, WHITE, dict(line=0.5, k=0)), (np.hypot(X - x - sg * 4 + 0.9 * (pose == 1) , Y - y + 6.2) - 1.4, INK, dict(line=0, k=0))]
    P += [(np.minimum(np.hypot(X - x + 1.3, Y - y + 1.4), np.hypot(X - x - 1.3, Y - y + 1.4)) - 0.7, F2, dict(line=0, k=0))]
    if pose:
        P += [(np.maximum(ell(X, Y, (x, y + 0.6), 5.6, 4.2), y + 0.8 - Y), rgb8(120, 16, 30), dict(line=0.5, k=0)), (np.maximum(ell(X, Y, (x, y + 0.6), 5.0, 3.6), np.maximum(y + 0.8 - Y, Y - y - 2.2)), WHITE, dict(line=0, k=0))]
    else:
        P += [(np.maximum(np.abs(ell(X, Y, (x, y - 0.8), 5.0, 3.4)) - 0.5, y + 0.8 - Y), F2, dict(line=0, k=0))]
    P += [(np.minimum(seg(X, Y, (x - 2, y - 17), (x - 4, y - 21), 1.4, 0.6), seg(X, Y, (x + 1, y - 17), (x + 2, y - 22), 1.4, 0.6)), F2, dict(line=0.6))]
    return fig(X, Y, P)


def pelican(X, Y, c, pose):
    """Mabel's rival, on his post. 0 looks down his beak, 1 gapes, 2 has just swallowed something round."""
    x, y = c
    W_, G, B, O = rgb8(236, 236, 230), rgb8(150, 160, 172), rgb8(252, 176, 52), rgb8(236, 130, 50)
    P = [(seg(X, Y, (x + 2, y + 24), (x + 2, y + 62), 6.4), rgb8(140, 90, 56), dict(round=5, k=0.5)), (ell(X, Y, (x + 2, y + 24), 6.6, 2.6), rgb8(206, 158, 104), dict(k=0)),
         (seg(X, Y, (x - 1, y + 14), (x - 2, y + 23), 1.6), O), (seg(X, Y, (x + 6, y + 14), (x + 6, y + 23), 1.6), O),
         (seg(X, Y, (x + 16, y + 8), (x + 25, y + 16), 5.0, 2.2), G),
         (ell(X, Y, (x + 5, y + 4), 17.0, 13.6, 18), W_, dict(round=10, k=0.42)),
         (ell(X, Y, (x + 9, y + 3), 13.5, 8.6, 26), rgb8(196, 200, 206), dict(round=6, k=0.4, line=0.8))]
    for k in range(4):
        P += [(seg(X, Y, (x + 5 + k * 3.0, y + 6 + k * 1.1), (x + 15 + k * 2.8, y + 11 + k * 1.7), 2.0, 1.4), [NAVY, rgb8(80, 84, 120)][k % 2], dict(line=0.6, round=2))]
    hx, hy = x - 9, y - 23
    neck = [T_ for T_ in ((x - 3, y - 1), (x - 11, y - 8), (x - 10, y - 17), (hx, hy))]
    P += [(E.sd_pline(X, Y, spline(neck, 5)) - 5.0, W_, dict(round=5, k=0.4))]
    if pose == 0:
        P += [(E.sd_poly(X, Y, spline([(hx - 3, hy + 1), (hx - 36, hy + 21), (hx - 24, hy + 24), (hx - 8, hy + 13), (hx + 1, hy + 6)], 4, True)), O, dict(round=5, k=0.4)),
              (E.sd_poly(X, Y, [(hx - 2, hy - 3), (hx - 39, hy + 21), (hx - 37, hy + 24), (hx, hy + 4)]), B, dict(round=3, k=0.3))]
    elif pose == 1:
        P += [(E.sd_poly(X, Y, spline([(hx - 1, hy + 2), (hx - 38, hy + 10), (hx - 30, hy + 28), (hx - 12, hy + 26), (hx + 2, hy + 8)], 5, True)), O, dict(round=6, k=0.4)),
              (E.sd_poly(X, Y, [(hx, hy + 2), (hx - 36, hy + 11), (hx - 10, hy + 9)]), rgb8(120, 20, 34), dict(line=0.6, k=0)),
              (E.sd_poly(X, Y, [(hx - 2, hy - 4), (hx - 38, hy - 20), (hx - 39, hy - 16), (hx - 1, hy + 3)]), B, dict(round=3, k=0.3))]
    else:
        P += [(E.sd_poly(X, Y, spline([(hx - 2, hy + 2), (hx - 34, hy + 13), (hx - 30, hy + 33), (hx - 14, hy + 35), (hx - 2, hy + 24), (hx + 3, hy + 8)], 6, True)), O, dict(round=8, k=0.45)),
              (E.sd_poly(X, Y, [(hx - 2, hy - 3), (hx - 39, hy + 9), (hx - 38, hy + 13), (hx, hy + 4)]), B, dict(round=3, k=0.3))]
    P += [(np.hypot(X - hx, Y - hy) - 6.4, W_, dict(round=5, k=0.35)), (np.minimum(seg(X, Y, (hx + 3, hy - 4), (hx + 9, hy - 8), 1.5, 0.7), seg(X, Y, (hx + 4, hy - 2), (hx + 11, hy - 3), 1.5, 0.7)), W_, dict(line=0.8)),
          (np.hypot(X - hx + 1.4, Y - hy + 0.6) - 2.9, rgb8(255, 236, 140), dict(line=0.7, k=0)), (np.hypot(X - hx + 2.2, Y - hy + (0.6 if pose != 2 else -0.4)) - 1.4, INK, dict(line=0, k=0))]
    if pose == 0:
        P += [(seg(X, Y, (hx - 6, hy - 3.6), (hx + 1.6, hy - 3.0), 0.9), INK, dict(line=0, k=0))]
    return fig(X, Y, P)


def bar(X, Y, c, L, deg, seed):
    """A sandbar: a hump of pale sand across a stream, wet at its edge, foam round it."""
    a = math.radians(deg)
    x, y = X - c[0], Y - c[1] * ASP
    u, v = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    v = v - 0.006 * u * u
    wob = (S.noise(X, Y, 11, seed) - 0.5) * 6
    d = E.sd_ell(u, v, (0, 0), L, 11.5) + wob
    foam = d - 4.0 + 2.4 * S.lace(X, Y, 6, seed)
    k = np.clip(-d / 11, 0, 1)
    val = 0.26 + 0.52 * E.smooth(0.10, 0.34, k) + 0.12 * E.smooth(0.5, 0.95, k) + 0.24 * lit(d) * (1 - k) + 0.24 * (S.ripple(X, Y * 1.0, 4.6, seed) - 0.35) + 0.14 * (S.noise(X, Y, 3, seed) - 0.5)
    rgb = np.where((d < 0)[..., None], rc("sand", np.clip(val, 0.1, 1)), np.where((d < 1.4)[..., None], rc("sand", 0.12), rc("wall", 1.0)))
    al = np.maximum(E.aa(d - 1.4), E.aa(foam))
    sh = E.aa(shift(d, 6, 9)) * (al < 0.5)
    rgb = np.where((sh > 0.5)[..., None], rc("water", 0.10), rgb)
    return rgb, np.maximum(al, sh)


# -------------------------------------------------------------------------- the moving water's numbers --
def river(t):
    """Threads and body for every stream; then the net of light and the slack lengths between them; then the swash."""
    X, Y = E.XW, E.YW
    full = (slice(0, 640), slice(0, 320))
    free = (t.cover_w() < 0.5) & (t.lab == 0) & (t.land > 1.5)
    b = S.bayer(X.shape)
    grain = S.hash2(X, Y, 3)
    names = list(STREAMS)
    rel = np.stack([t.st[n][0] for n in names])
    q, s, _ = t.st["inn"]
    rel[0] += 0.9 * E.smooth(s.max() - 30, s.max(), s) - 0.12                      # it goes on a little past the fork, to a point
    own = (rel + 0.55 * np.stack([S.noise(X, Y, 7, 50 + k) for k in range(len(names))])).argmin(0)
    t.part = {}
    dark = [(3, 8, 30)] * 64
    for k, n in enumerate(names):
        q, s, side = t.st[n]
        wob = (S.noise(s, side * 0 + k * 40, 34, 60 + k) - 0.5) * 7 + (S.noise(X, Y, 18, 61) - 0.5) * 5
        lane = (side + wob) / 4.6
        li = np.floor(lane)
        u = lane - li - 0.5
        in_ = free & (own == k) & (q < 1.0 + (b - 0.5) * 0.30)
        per = 74 - 22 * np.clip(np.abs(li) * 4.6 / WIDTH[n], 0, 1)
        phase = s / per + S.hash2(li, li * 0 + k, 71) + 0.30 * np.abs(u) + 0.04 * (grain - 0.5)
        thin = 0.30 - 0.10 * np.clip(q, 0, 1) + 0.12 * (S.noise(s, li * 31, 26, 72 + k) - 0.5)
        th = in_ & (np.abs(u) < thin)
        z = t.zone = {"inn": "top", "c0": "low", "c1": "low"}.get(n)
        i = t.run(n, NT, [dark[:NT]] * NT, 72)
        # the threads grow toward the way it goes: a pixel's place is 0 where the head has just arrived
        t.label(full, th, i + np.floor(phase * NT).astype(int) % NT)
        m = PARTS[n]
        tot = s[in_].max()
        seg = np.clip(np.floor(s / tot * m + (S.noise(X, Y, 9, 73) - 0.5) * 0.7 + (grain - 0.5) * 0.35), 0, m - 1).astype(int)
        i = t.run(n + "-body", m, [dark[:m]] * 8, 120)
        netin = in_ & ~th & (S.caustic(X, Y, 14, 2, 2.6) + (b - 0.5) * 0.3 > 0.88)
        body = in_ & ~th & ~netin & (q + 0.55 * (S.noise(s * 0.5, side * 3, 4, 74) - 0.5) + (b - 0.5) * 0.35 < 0.92)
        t.label(full, body, i + seg)
        t.part[n] = m
    # where four streams meet there is always one coming and one going: three steps of thread and a body, always on
    t.zone = None
    jx, jy = 150.0, 287.0 * ASP
    rr = np.hypot((X - jx - 5) / 19, (Y - jy) / 17) + 0.5 * (S.noise(X, Y, 8, 75) - 0.5) + (b - 0.5) * 0.25
    mj = (t.cover_w() < 0.5) & (rr < 1)
    u = (np.hypot(X - jx - 27, (Y - jy) * 1.25) + 5 * S.noise(X, Y, 14, 76)) / 4.6
    i = t.run("meet", 4, [dark[:4]] * 3, 150)
    ph = np.floor(((Y - jy) / 44 + S.hash2(np.floor(u), u * 0, 77)) * 3).astype(int) % 3
    t.label(full, mj, np.where(np.abs(u - np.floor(u) - 0.5) < 0.20, i + 1 + ph, i))
    t.zone = None
    free &= t.lab == 0
    # rings that go out from HER ring
    ro = E.sd_ell(X, Y, (158, 738), 74, 39)
    t.zone = "low"
    i = t.run("rings", 7, [dark[:7]] * 14, 110)
    m = free & (ro > 1) & (ro < 25 + 8 * S.noise(X, Y, 9, 95)) & (S.noise(X, Y, 5, 96) + (b - 0.5) * 0.2 > 0.22 + ro / 62)
    t.label(full, m, i + np.floor((ro + 2 * S.noise(X, Y, 12, 97)) / 13 * 7).astype(int) % 7)
    t.zone = None
    free &= t.lab == 0
    # the open sea: three lines of swell on their way to the reef, and what they do when they get there
    out = (t.reefline(X) * ASP - Y) + 8 * (S.noise(X, Y, 14, 2) - 0.5)
    bend = 5 * np.sin(X / 31.0) + 9 * S.noise(X, Y, 44, 91)
    white = np.clip(1 - out / 26, 0, 1)
    lev = np.clip(0.9 * E.smooth(0.62, 0.95, white + 0.6 * (S.noise(X, Y, 8, 95) - 0.5)) + 0.75 * S.lace(X, Y * 1.3, 10, 92, 0.30) * E.smooth(-0.1, 0.55, white), 0, 1)
    sea = (out > -7) & (X > 66 + 22 * S.noise(X, Y, 12, 93)) & (Y < 60)
    t.sea = t.zone = "top"
    i = t.run("surf", 30, [dark[:30]] * 10, 85)
    over = (out > -13) & (X > 86 + 10 * (S.noise(X, Y, 9, 99) - 0.5)) & (Y < 62) & (t.lab == 0) & (Y < 42 * ASP) & (out + 9 * (S.noise(X, Y, 11, 94) - 0.5) + 5 * (S.noise(X, Y, 5, 98) - 0.5) > -4.5) & (out < 5)
    over &= ~t.dry
    lev = np.where(over, 1.0, lev)
    t.label(full, (free & sea) | over, i + (np.floor((Y + bend) / 24 * 10 + (b - 0.5) * 0.8).astype(int) % 10) * 3 + np.clip(np.floor(lev * 2 + 0.5 + (b - 0.5) * 0.8), 0, 2).astype(int))
    t.zone = None
    free &= t.lab == 0
    # the net of light in the slack water, and the lengths of slack that a wake can light
    net = S.caustic(X, Y, 14, 2, 2.6)
    ph = (0.55 * X + 0.8 * Y) / 64 + 1.3 * S.noise(X, Y, 46, 81)
    i = t.run("net", 12, [dark[:12]] * 12, 105)
    t.label(full, free & (net + (b - 0.5) * 0.3 > 0.52), i + np.floor(ph * 12 + b).astype(int) % 12)
    free &= t.lab == 0
    glint = S.ripple(X, Y, 5.5, 82, 7) + (b - 0.5) * 0.4
    pools = dict(top=[(128, 60), (112, 104), (190, 158)], mid=[(110, 214), (128, 250), (250, 280), (186, 330), (200, 374)], low=[(130, 488), (196, 520), (130, 556), (232, 580)])
    for z, pts in pools.items():
        t.zone = None if z == "mid" else z
        i = t.run("slack-" + z, len(pts), [dark[:len(pts)]] * 8, 120)
        y0, y1 = dict(top=(0, 200), mid=(200, 424), low=(424, 640))[z]
        dd = np.stack([np.hypot(X - p[0], Y - p[1] * ASP) for p in pts]) + (S.noise(X, Y, 14, 83) - 0.5) * 24
        m = free & (glint > 0.64) & (Y >= y0 * ASP) & (Y < y1 * ASP) & (t.land > 8)
        t.label(full, m, i + dd.argmin(0))
        t.part["slack-" + z] = len(pts)
    t.zone = None
    # the swash: foam that runs up the edge and drains off it
    edge = (t.cover_w() < 0.5) & (t.lab == 0) & (t.land > -1) & (t.land < 11)
    ph = t.land / 12 + 0.9 * S.noise(X, Y, 50, 84)
    i = t.run("swash", 8, [dark[:8]] * 16, 95)
    t.label(full, edge & (S.lace(X, Y, 7, 85, 0.62) + (b - 0.5) * 0.4 > 0.45), i + np.floor(ph * 8).astype(int) % 8)


# ------------------------------------------------------------------------------------------ moods --
MOODS = dict(
    morning=dict(on=(46, 194, 212), head=(255, 255, 255), tail=(170, 248, 240), off=(14, 138, 176), net=(38, 158, 186), spark=(196, 250, 240), slack=(20, 140, 178), foam=(255, 255, 255),
                 rip=(2, 46, 112), swell=[(0, 40, 116), (6, 96, 176), (60, 176, 214), (255, 255, 255)]),
    afternoon=dict(on=(112, 208, 176), head=(255, 252, 214), tail=(214, 240, 188), off=(30, 128, 140), net=(70, 154, 148), spark=(255, 240, 176), slack=(44, 134, 142), foam=(255, 246, 214),
                   rip=(10, 74, 112), swell=[(4, 48, 100), (22, 104, 146), (120, 186, 170), (255, 246, 210)]),
    sundown=dict(on=(190, 104, 184), head=(255, 232, 178), tail=(255, 164, 156), off=(84, 52, 138), net=(112, 66, 150), spark=(255, 184, 124), slack=(94, 56, 144), foam=(255, 206, 186),
                 rip=(44, 22, 96), swell=[(40, 18, 92), (98, 44, 132), (232, 108, 120), (255, 222, 170)]),
    dark=dict(on=(5, 11, 40), head=(12, 24, 66), tail=(8, 17, 52), off=(5, 11, 40), net=(9, 18, 54), spark=(30, 48, 104), slack=(7, 14, 46), foam=(58, 78, 132),
              rip=(3, 6, 28), swell=[(3, 7, 32), (8, 18, 58), (26, 44, 98), (120, 146, 200)]))


def mood_of(c, mood, water=False, green=False):
    """What one painted colour becomes as the sun crosses."""
    r, g, b = [float(v) for v in c]
    L = (0.30 * r + 0.59 * g + 0.11 * b) / 255
    if mood == "morning":
        return (r, g, b)
    if mood == "afternoon":
        return (min(255, r * 1.05 + 8), g * 0.94 + 2, b * 0.76)
    if mood == "sundown":
        t_ = K.grad([(12, 6, 40), (74, 28, 102), (204, 84, 110), (255, 178, 118), (255, 240, 200)], L ** 0.95)
        k = 0.80 if water else 0.22 if green else 0.50
        return tuple(t_[i] * k + (min(r * 1.02, 255), g * 0.74, b * 0.84)[i] * (1 - k) for i in range(3))
    t_ = K.grad([(0, 2, 14), (12, 20, 56), (34, 50, 104), (76, 102, 164), (150, 178, 226)], L ** 1.25)
    if water:
        return K.lerp((2, 4, 20), (10, 22, 62), L)
    return tuple(min(255, t_[i] * 0.78 + (r, g, b)[i] * 0.24) for i in range(3))


def art_for(t, mood):
    top = [mood_of(c, mood, E.GROUP[i] in ("water", "sea"), E.GROUP[i] == "green") for i, c in enumerate(E.TABLE)]
    low = []
    for n, cols in LOW:
        low += [mood_of(c, mood, n == "deep") for c in cols]
    return dict(art=top + [(0, 0, 0)] * (64 - len(top)), art_low=low + [(0, 0, 0)] * (16 - len(low)))


GLOW = [(5, 11, 40), (8, 34, 110), (10, 84, 214), (40, 168, 255), (190, 244, 255)]


def threads(m, on, n=NT, deep=False, wake=0.0):
    """Ten colours in ten steps: the head of the light, and its tail."""
    fr = []
    for f in range(n):
        row = []
        for k in range(n):
            p = (f / n - (k + 0.5) / n) % 1
            g = math.exp(-p * 4.2)
            base = K.lerp(m["on"] if not deep else m["rip"], m["tail"], 0.10)
            c = K.lerp(base, m["tail"], min(1, g * (1.6 if not deep else 0.9)))
            c = K.lerp(c, m["head"], max(0, 1 - p / 0.24))
            if not on:
                c = K.lerp(m["off"], m["net"], 0.35 * g)
            row.append(c)
        fr.append(row)
    return fr


def waterset(t, mood, on, wake=None):
    """Every moving colour, for one mood and one course of the river. wake: {run: [light 0..1 a length]}, after dark."""
    m = dict(MOODS[mood])
    m.setdefault("rip", (4, 70, 138))
    runs = {}
    for n in STREAMS:
        live = n in on
        if n == "c1":                                                             # the rip always pulls; with its bar gone, harder
            runs[n] = (threads(m if live else dict(m, head=K.lerp(m["rip"], m["head"], 0.62)), True, deep=True), 48 if live else 66)
        else:
            runs[n] = (threads(m, live), 72)
        c = m["on"] if live else m["off"]
        if n == "c1":
            c = m["rip"]
        runs[n + "-body"] = ([[c] * t.part[n]] * 8, 120)
    for n, w in [q for q in (wake or {}).items() if q[0] != "meet"]:                                            # the light goes on down the stream after the ball
        c = len(w)
        runs[n + "-body" if n in STREAMS else n] = ([[K.grad(GLOW, 1.0 * v * (0.88 + 0.14 * math.cos(TAU * (f / 8 - k * 0.30)))) for k, v in enumerate(w)] for f in range(8)], 120)
        if n in STREAMS:
            g = max(w)
            runs[n] = ([[K.grad(GLOW, g * (0.30 + 0.70 * math.exp(-((f / NT - (k + 0.5) / NT) % 1) * 3.4))) for k in range(NT)] for f in range(NT)], 72)
    fr = []
    for f in range(12):
        fr.append([K.lerp(m["net"], m["spark"], max(0, 1 - ((f / 12 - (k + 0.5) / 12) % 1) / 0.35) ** 1.3) for k in range(12)])
    runs["net"] = (fr, 105)
    tj = [[K.lerp(m["on"], m["tail"], 0.1)] + [[m["head"], m["tail"], K.lerp(m["on"], m["tail"], 0.25)][(f - k) % 3] for k in range(3)] for f in range(3)]
    if mood == "dark":
        g = (wake or {}).get("meet", [0])[0]
        tj = [[K.grad(GLOW, g * 0.6)] + [K.grad(GLOW, g * [1, 0.7, 0.45][(f - k) % 3]) for k in range(3)] for f in range(3)]
    runs["meet"] = (tj, 150)
    for z in ("top", "mid", "low"):
        if "slack-" + z in runs:
            continue
        c = t.part["slack-" + z]
        runs["slack-" + z] = ([[K.lerp(m["slack"], m["net"], 0.5 + 0.5 * math.sin(TAU * (f / 8 + k * 0.37))) for k in range(c)] for f in range(8)], 120)
    runs["rings"] = ([[K.lerp(m["slack"], m["spark"], max(0, 1 - ((f / 14 - (k + 0.5) / 7) % 1) / 0.4) ** 1.2) for k in range(7)] for f in range(14)], 110)
    fr = []
    for f in range(10):
        row = []
        for k in range(10):
            p = (f / 10 - (k + 0.5) / 10) % 1
            for v in range(3):
                c = K.lerp(m["swell"][0], m["swell"][1], [0.35, 0.7, 1.0][v])
                c = K.lerp(c, m["swell"][2], [0.5, 0.8, 1.0][v] * max(0, 1 - p / 0.45))
                c = K.lerp(c, m["swell"][3], max([0, 0.04, 0.34][v], 1 - p / [0.14, 0.34, 0.95][v]) * [0.75, 1, 1][v])
                row.append(c)
        fr.append(row)
    runs["surf"] = (fr, 85)
    fr = []
    for f in range(16):
        w = 0.5 + 0.5 * math.cos(TAU * f / 16)
        fr.append([K.lerp(m["net"], m["foam"], max(0, 1 - abs(((k + 0.5) / 8 - w * 0.9 + 0.5) % 1 - 0.5) / 0.26)) for k in range(8)])
    runs["swash"] = (fr, 95)
    return runs


# ------------------------------------------------------------------------------------- the displays --
def dots_of(fn, w=24, h=24, box=(0, 0, 44, 44), gain=1.0):
    """A figure as dots: drawn, then read off as 0..15."""
    X, Y = np.meshgrid(box[0] + (np.arange(w * 3) + 0.5) / 3 * (box[2] - box[0]) / w, box[1] + (np.arange(h * 3) + 0.5) / 3 * (box[3] - box[1]) / h)
    dy, dx = E.DY, E.DX
    E.DY, E.DX = (box[3] - box[1]) / h / 3, (box[2] - box[0]) / w / 3
    try:
        rgb, a = fn(X.astype(np.float32), Y.astype(np.float32))
    finally:
        E.DY, E.DX = dy, dx
    L = (rgb @ np.array([0.45, 0.45, 0.10], np.float32) * a).reshape(h, 3, w, 3).mean((1, 3))
    return np.clip(np.round(np.clip(L, 0, 1) ** 0.8 * 15 * gain), 0, 15).astype(np.uint8)


def words(d, x, y, s_, v=15, font=None, sy=1, centre=False):
    m = E.scale_mask(E.text_mask(s_, font or E.F5), 1, sy)
    x = x - m.shape[1] // 2 if centre else x
    q = d[y:y + m.shape[0], max(0, x):x + m.shape[1]]
    q[m[:q.shape[0], :q.shape[1]]] = v
    return d


def displays(t):
    def wave(y0, amp, ph, v=9):
        d = K.dots()
        for x in range(64):
            y = y0 + amp * math.sin(x / 5.0 + ph)
            for k in range(24):
                if k >= y:
                    d[k, x] = max(1, int(v - (k - y) * 1.6)) if k - y > 1 else 13
        return d
    head = lambda m: dots_of(lambda X, Y: fig(X, Y, mabel_head(X, Y, m)), 24, 24, (136, 668, 180, 712), 1.25)      # noqa: E731
    a = []
    d = words(wave(18.5, 1.6, 0), 32, 2, "RIPTIDE", 15, sy=2, centre=True)
    a.append(d)
    d = K.dots()
    d[:, 0:28] = dots_of(lambda X, Y: turtle(X, Y, (24, 24), 0, 0), 28, 24, (-1, 0, 53, 48), 1.3)
    a.append(words(words(d, 29, 3, "FOLLOW", 15, E.F5), 32, 14, "HER", 10))
    d = K.dots()
    d[:, 0:26] = dots_of(lambda X, Y: pelican(X, Y, (45, 40), 1), 26, 24, (-6, 0, 58, 58), 1.1)
    a.append(words(words(d, 30, 3, "A BAR", 10), 30, 14, "MOVED", 15))
    d = K.dots()
    d[:, 0:24] = head("point")
    d[17:19, 28:52] = 15
    for k in range(5):
        d[13 + k, 48 + k:51 + k] = 15
        d[22 - k, 48 + k:51 + k] = 15
    a.append(words(d, 26, 2, "ACROSS", 15))
    d = K.dots()
    for y in range(24):
        for x in range(30):                                                       # a breaker, curling
            o, i = math.hypot(x - 15, (y - 12.5) * 1.05), math.hypot(x - 18.5, (y - 13) * 1.05)
            body = (o < 11 and i > 7.2 and (x < 25 or y < 9)) or (x < 13 and y > 21 - x * 1.05)
            if body:
                d[y, x] = 15 if o > 9.2 and y < 12 and x > 5 else 6 + (x + y * 2) % 7 // 5 * 4
            if y > 19:
                d[y, x] = 15 if y == 20 + (x // 3 + y) % 2 and x > 12 else 7
            if (x, y) in ((27, 11), (24, 14), (28, 15), (26, 17), (29, 8)):
                d[y, x] = 13
    a.append(words(words(d, 34, 3, "THE", 10), 34, 14, "REEF", 15))
    d = K.dots()
    d[:, 0:24] = head("look")
    a.append(words(words(d, 27, 3, "LIGHT", 15), 27, 14, "IT UP", 10))
    t.display(176, 44, a, 900)

    def score(n, l, r, bar=0):
        d = words(K.dots(), 32, 2, n, 15, centre=True, font=E.F5)
        d[11, 2:62] = 5
        words(d, 2, 15, l, 13, E.F3)                                               # her end of the table shows the last ten rows
        words(d, 62 - E.text_mask(r, E.F3).shape[1], 15, r, 13, E.F3)
        for k in range(16):
            d[21:23, 1 + k * 4:3 + k * 4] = 15 if k < bar else 3
        return d
    b = [score("1,250,000", "BALL 1", "MILE 5", 5), score("1,310,000", "BALL 1", "MILE 6", 6), score("1,360,000", "BAR 2", "WEST", 6), score("1,402,000", "NUDGE", "ACROSS", 7),
         score("1,475,000", "BALL 2", "REEF", 7), score("2,088,000", "YOUR WAKE", "60:88", 11)]
    t.display(96, 412, b, 900)


# ------------------------------------------------------------------------------------ things that fly --
def splash(X, Y, c, r=17):
    """Water thrown up by the ball."""
    x, y = X - c[0], Y - c[1] * ASP
    q, a = np.hypot(x, y * 1.25), np.arctan2(y, x)
    parts = []
    ring = np.abs(q - r * 0.62) - 2.2 - 1.6 * np.cos(a * 7)
    rgb = np.zeros(X.shape + (3,), np.float32) + rc("wall", 1.0)
    d = ring
    for k in range(9):
        w = TAU * k / 9 + 0.3
        p, l = (math.cos(w), math.sin(w) * 0.85), r * (0.9 + 0.35 * ((k * 5) % 3) / 2)
        d = np.minimum(d, seg(x, y, (p[0] * r * 0.5, p[1] * r * 0.5), (p[0] * l, p[1] * l), 2.3, 0.9))
        d = np.minimum(d, np.hypot(x - p[0] * (l + 4), y - p[1] * (l + 4)) - 1.4)
    rgb[d > -0.9] = rc("water", 0.92)
    return rgb, E.aa(d)


def bang(X, Y, c, r=15):
    """The flash of a thing well hit."""
    x, y = X - c[0], Y - c[1] * ASP
    q, a = np.hypot(x, y), np.arctan2(y, x)
    k = np.abs(np.mod(a / TAU * 8 + 0.25, 1) - 0.5) * 2
    d = q - r * (0.52 + 0.55 * k ** 1.6)
    rgb = np.where((d < -5)[..., None], rc("wall", 1.0), np.where((d < -2)[..., None], rc("yel", 1.0), rc("yel", 0.0)))
    return np.where((d < 0)[..., None], rgb, rc("red", 0.5)), E.aa(d - 1.1)


class Riptide(S.Surf):
    def index(self, gain=0.42):
        return super().index(gain)

    def whole(self, idx, path, scenes=None, sx=1, sec=0.4):
        """As the kit's, but the sandbars lie where each scene's river says they do."""
        keep, ims = self.cast, []
        for s in scenes:
            on = self.courses[s]
            self.cast = [c for c in keep if not c.startswith("bar")] + ["barA" + "10"["a1" in on], "barB" + "10"["b1" in on], "barC" + "10"["c1" in on]]
            super().whole(idx, path, [s], sx, sec)
            ims.append(Image.open(path).convert("RGB"))
        self.cast = keep
        o = Image.new("RGB", (sum(i.width + 6 for i in ims) - 6, ims[0].height))
        for k, i in enumerate(ims):
            o.paste(i, (k * (i.width + 6), 0))
        o.save(path)


def main(out):
    t = Riptide("riptide", COMMON, TOP, LOW, height=640)
    t.title = "RIPTIDE"
    t.lit = []
    lagoon(t)
    paint_water(t)
    reef(t)
    paint_sand(t)
    for k, p in enumerate(t.shapes):
        stones(t, p + ([p[0]] if k > 1 else []), 10 + k, keep=lambda x, y, k=k: -4 < x < 324 and -4 < y < 644 and not (k == 1 and y < 44))
    canoe(t)
    wet = t.rgb.copy()
    sail(t)
    t.dry = (np.abs(t.rgb - wet).max(-1) > 0.01).reshape(640, 2, 320, 2).any((1, 3))
    jetty(t)
    hut(t)
    tower(t)
    logs(t)
    beach_end(t)
    letters(t, "RIPTIDE", (36, 580), 84, 2.0, rc("navy", 0.3))
    small_things(t)
    for k, c in enumerate(((86, 160), (150, 312), (247, 499))):
        marker(t, c, 2 + k)
    palm(t, (171, 190), 29, 9, 4, trunk=(184, 204))
    palm(t, (228, 222), 25, 8, 7, 0.3, trunk=(214, 226))
    palm(t, (300, 268), 30, 9, 11, trunk=(318, 262))
    palm(t, (8, 330), 28, 9, 12, trunk=(-6, 344))
    palm(t, (316, 606), 29, 8, 14, trunk=(330, 612))
    mabel_plate(t)
    t.flush_walls()
    DAY = [(44, 30, 60), (255, 214, 90), (255, 90, 60), (255, 90, 60), (255, 90, 60)]
    DIM = [(44, 30, 60), (150, 90, 20), (120, 30, 34), (120, 30, 34), (120, 30, 34)]
    lights = t.run("lights", 5, [[DAY[k] if k < 2 or f % 3 == k - 2 else DIM[k] for k in range(5)] for f in range(6)], 260, "lamp")
    for m, q, i in t.lit:
        t.label(m, q, lights + i)
    t.zone = "low"
    ON = [(255, 240, 120)] * 8 + [(150, 255, 90), (255, 176, 70), (255, 240, 130), (255, 100, 70)]
    OFF = [(214, 214, 206) if k % 2 else (150, 24, 34) for k in range(8)] + [(150, 142, 136)] * 4
    lap = [[(OFF, ON)[(k < 5 or k == 5 and f % 2 == 0) if k < 8 else (k - 8 == f // 2 % 4)][k] for k in range(12)] for f in range(8)]
    i = t.run("mile", 12, lap, 280, "lamp")
    for m, q, k in t.floats:
        t.lab[m][q] = i + k
    t.zone = None
    river(t)
    # the steam off her tea
    t.zone = "low"

    def steam(X, Y, k):
        f = k / 8
        a = np.zeros(X.shape, np.float32)
        for j in range(2):
            h = (740 - Y) / 24
            x = 154 + j * 6 + 2.6 * np.sin(h * 6 + TAU * (f + j * 0.5)) * (0.3 + h)
            a = np.maximum(a, E.aa(np.abs(X - x) - 0.8) * np.clip(1.15 - h - 0.0, 0, 1) * (h > 0) * (np.mod(h * 1.5 - f + j * 0.4, 1) < 0.6))
        return rc("wall", np.full(X.shape, 0.95)), a
    t.animate("steam", E.mwin(146, 594, 170, 617), steam, 8, 6, 120, over=True)
    t.zone = None
    # a few yellow fish in the slack corner under the canoe
    t.zone = "top"

    def fish(X, Y, k):
        d, eye = np.full(X.shape, 99.0, np.float32), np.full(X.shape, 99.0, np.float32)
        for j in range(3):
            w = TAU * (j + k / 9) / 3
            x, y = 134 + 23 * math.cos(w), (110 + 8.5 * math.sin(w)) * ASP
            a = math.atan2(8.5 * ASP * math.cos(w), -23 * math.sin(w))
            u, v = (X - x) * math.cos(a) + (Y - y) * math.sin(a), -(X - x) * math.sin(a) + (Y - y) * math.cos(a)
            d = np.minimum(d, np.minimum(E.sd_ell(u, v, (0, 0), 4.6, 2.3), np.maximum(np.maximum(-u - 7.5, u + 3), np.abs(v) - 0.4 + 0.55 * (u + 3.4))))
            eye = np.minimum(eye, np.hypot(u - 2.6, v) - 0.7)
        rgb = np.where((eye < 0)[..., None], np.array(INK, np.float32), np.where((d > -0.8)[..., None], rc("yel", 0.0), rc("yel", 1.0)))
        return np.where((d < 0)[..., None], rgb, rc("water", 0.0)), np.maximum(E.aa(d), 0.8 * E.aa(d - 0.9))
    t.animate("fish", E.mwin(100, 96, 168, 124), fish, 9, 14, 105, over=True, free=t.cover_w() < 0.5)
    t.zone = None
    displays(t)
    t.compile()

    # -- the river's courses and the sun's --
    night = dict(lights=([[(255, 206, 96), (255, 214, 90), DAY[2] if f % 3 == 0 else DIM[2], DAY[3] if f % 3 == 1 else DIM[3], DAY[4] if f % 3 == 2 else DIM[4]] for f in range(6)], 260))
    st, t.courses = t.runs["steam"], {}

    def look(sid, label, note, mood, on, wake=None, extra=None):
        t.courses[sid] = on.split() or ["a1", "b0"]
        extra = dict(extra or {}, steam=([[mood_of(c, mood) for c in row] for row in st["frames"]], st["ms"]),
                     fish=([[mood_of(c, mood, mood == "dark") for c in row] for row in t.runs["fish"]["frames"]], 105))
        t.scene(sid, label, note, dict(waterset(t, mood, on.split(), wake), **(extra or {})), **art_for(t, mood))
    look("morning", "Morning", "The river runs round the north islet and west of the hut.", "morning", "inn a1 b0")
    look("moved", "Morning, bar moved", "The middle bar has shifted: the river runs down the east side.", "morning", "inn a1 b1 c0")
    look("rip", "Morning, rip open", "The last bar has shifted: everything goes to the rip.", "morning", "inn a1 b1 c1")
    look("afternoon", "Afternoon", "", "afternoon", "inn a0 b1 c0")
    look("sundown", "Sundown", "", "sundown", "inn a1 b0", extra=night)
    dk = dict(night, mile=([[K.lerp((6, 8, 30), c, 0.8 if c in ON else 0.22) for c in row] for row in lap], 280))
    look("dark", "After dark", "Nothing shows but the lamps.", "dark", "", extra=dk)
    look("wake", "After dark, the wake", "Each length of water the ball has been through glows, and the glow goes on down the stream.", "dark", "", extra=dk,
         wake={"inn": [0.08, 0.12, 0.18], "a1": [0.24, 0.30, 0.38, 0.48, 0.60, 0.76, 0.92], "a0": [0.12, 0.0, 0, 0.16], "b0": [0.62, 0.42, 0.28, 0.18, 0.10, 0.05, 0], "b1": [0.30, 0.08, 0, 0],
               "meet": [0.8], "slack-mid": [0.12, 0.46, 0.38, 0.14, 0], "slack-top": [0.05, 0.10, 0.16]})
    for n, r in t.scenes[0]["runs"].items():
        t.runs[n]["frames"], t.runs[n]["ms"] = r["frames"], r["ms"]
    W3, W0 = [(255, 255, 255)], None
    t.event("splash", "Splash", {"swash": ([W3 * 8, [(190, 246, 244)] * 8, W3 * 8, [(120, 220, 224)] * 8], 70), "rings": ([W3 * 7 if f % 2 == 0 else [(90, 200, 214)] * 7 for f in range(6)], 60)})
    t.event("bar", "A bar shifts", {"lights": ([[DAY[0], DAY[1]] + [(255, 255, 230) if f % 2 == 0 else (255, 60, 40)] * 3 for f in range(10)], 70)})
    t.event("canoe", "The canoe", {"lights": ([[DAY[0], (255, 255, 255) if f % 2 == 0 else (255, 140, 30)] + DIM[2:] for f in range(8)], 60)})
    t.event("mile", "A length swum", {"mile": ([[ON[k] if (f - k) % 4 < 2 or k > 7 else OFF[k] for k in range(12)] for f in range(16)], 60)})

    # -- the players --
    t.flippers = [dict(key="left", piv=(110, 530), len=44, rest=24, up=-28, r0=6, r1=6, draw=fin),
                  dict(key="right", piv=(206, 530), len=44, rest=156, up=208, r0=6, r1=6, draw=fin),
                  dict(key="left2", piv=(36, 262), len=44, rest=24, up=-26, r0=6, r1=6, draw=paddle),
                  dict(key="right2", piv=(288, 370), len=44, rest=156, up=206, r0=6, r1=6, draw=paddle)]
    for m in ("serene", "point", "grin", "look", "ow"):
        t.sprite("mabel-" + m, E.mwin(118, 536, 256, 640), lambda X, Y, m=m: mabel(X, Y, m), 0.25, "low")
    for k in range(3):
        t.sprite("monkey%d" % k, E.mwin(170, 170, 232, 236), lambda X, Y, k=k: monkey(X, Y, (200, 203 * ASP), k), 0.25)
        t.sprite("pelican%d" % k, E.mwin(128, 304, 244, 408), lambda X, Y, k=k: pelican(X, Y, (199, 352 * ASP), k), 0.25)
    for dg in (0, 25, 60, 90, 130, 160, 200):
        for b in (0, 1):
            t.sprite("turtle%d%s" % (dg, "ab"[b]), E.mwin(130, 180, 190, 230), lambda X, Y, dg=dg, b=b: turtle(X, Y, (160, 205 * ASP), dg, b), 0.25)
    for n, c, L, dg in BARS:
        t.sprite(n, E.bwin([c], L + 14), lambda X, Y, c=c, L=L, dg=dg: bar(X, Y, c, L, dg, len(n)), 0.4)
    t.sprite("splash", E.mwin(130, 180, 190, 230), lambda X, Y: splash(X, Y, (160, 205)), 0)
    t.sprite("bang", E.mwin(140, 190, 180, 220), lambda X, Y: bang(X, Y, (160, 205)), 0)
    t.cast = ["mabel-serene", "monkey0", "pelican0", "barA0", "barB1", "barC1"]
    t.scene_cast = {q: ["mabel-serene", "monkey0", "pelican0", "barA" + "10"["a1" in on], "barB" + "10"["b1" in on],
                        "barC" + "10"["c1" in on]] for q, on in t.courses.items()}
    at = lambda x, y: (x - 160, y - 205)                                          # noqa: E731

    t.panel("Mabel, floating", "Mabel swims a mile before breakfast. Then she floats. Her fins are your flippers; the dark water beside her is the way out.", 440, scene="morning",
            ball=[(52, 470, 0), (92, 494, 0.45), (136, 502, 0.8), (150, 488, 0.95), (196, 452, 1.4), (150, 440, 1.8)], sec=0.74, trail=3, up=("left",))
    t.panel("The water has roads", "No rails here. Bright water is going somewhere, and a ball in it goes too: round the islet, after the turtle.", 118, scene="morning", led=1,
            ball=[(80, 120, 0), (118, 138, 0.35), (160, 141, 0.7), (206, 146, 1.05), (248, 160, 1.4), (270, 194, 1.8), (262, 236, 2.2), (228, 262, 2.6)], sec=1.28, trail=4, cast=[("turtle90a", *at(272, 212))])
    t.panel("Move a bar", "Three sandbars lie where the streams part. Hit a bar's marker, and the bar lets go and crosses to the other side.", 236, scene="morning", event="bar", led=2,
            ball=[(72, 268, 0), (140, 306, 0.5), (118, 318, 0.8), (96, 306, 1.1), (58, 318, 1.5), (40, 340, 1.8)], sec=0.56, trail=4, up=("left2",),
            cast=[("barB1", 0, 0, 0, 0.5), ("splash", *at(206, 292), 0.5, 0.9), ("splash", *at(198, 312), 0.5, 0.9), ("barB1", -24, -6, 0.5, 0.7), ("bang", *at(148, 311), 0.5, 0.8), ("barB1", -76, -8, 0.7, 0.9), ("barB0", 0, 0, 0.9, 1.8)], hide=("barB1",))
    t.panel("Move the river", "Now the whole river swings to the other side, and stays there. The next ball goes where the water goes.", 236, scene="moved", led=2,
            ball=[(228, 262, 0), (188, 280, 0.35), (196, 292, 0.5), (238, 312, 0.95), (261, 346, 1.35), (268, 396, 1.8), (266, 436, 2.2)], sec=1.2, trail=4, cast=[("barB0", 0, 0), ("pelican0", 0, 0)], hide=("barB1",))
    t.panel("The rip", "You cannot flip out of the rip, and it pulls. Never swim against it: nudge across it, twice, and you slide off.", 440, scene="rip", led=3,
            ball=[(266, 448, 0), (280, 492, 0.4), (287, 536, 0.75), (284, 560, 0.95), (262, 566, 1.15), (240, 566, 1.4), (228, 552, 1.8)], sec=1.24, trail=4,
            cast=[("mabel-point", 0, 0), ("barC0", 0, 0)], hide=("mabel-serene", "barC1"))
    t.panel("The reef", "The sea breaks on the coral and comes in by the one pass. The canoe kicks; the sail tells you what the water is up to.", 0, scene="afternoon", event="canoe", led=4,
            ball=[(52, 0, 0), (56, 36, 0.4), (76, 70, 0.7), (104, 82, 0.9), (84, 104, 1.2), (66, 152, 1.7)], sec=0.92, trail=3, cast=[("bang", *at(113, 82)), ("barA1", 0, 0)], hide=("barA0",))
    t.panel("Sundown", "The sun crosses the table as you play. When it goes, she wants a proper look.", 440, scene="sundown", led=5,
            ball=[(52, 470, 0), (92, 494, 0.45), (136, 502, 0.8), (160, 496, 1.0), (206, 470, 1.5)], sec=0.9, trail=2, cast=[("mabel-look", 0, 0)], hide=("mabel-serene",))
    t.panel("Only your wake", "After dark the streams cannot be seen. Your ball leaves blue light, and it drifts with the current: play, and the river draws itself.", 183, scene="wake", led=5,
            ball=[(206, 146, 0), (250, 160, 0.4), (272, 194, 0.8), (262, 238, 1.2), (226, 266, 1.6), (186, 281, 1.9), (150, 286, 2.2), (112, 302, 2.6)], sec=1.75, trail=3, cast=[("monkey1", 0, 0)], hide=("monkey0",))
    t.view("The reef", 0)
    t.view("The upper lagoon", 118)
    t.view("The narrows", 236)
    t.view("Mabel", 440)
    t.ball([(50, 0, 0), (56, 40, 0.5), (74, 104, 1.2), (118, 138, 1.8), (206, 146, 2.8), (270, 194, 3.7), (228, 264, 4.6), (150, 286, 5.4), (74, 306, 6.2), (36, 364, 7.0), (46, 450, 7.9), (102, 497, 8.6),
            (140, 510, 9.0), (168, 420, 9.3), (156, 322, 9.8), (176, 380, 10.2), (150, 500, 11.0), (128, 520, 11.3), (150, 300, 12.0), (238, 312, 12.8), (268, 396, 13.7), (262, 462, 14.3), (286, 528, 15.0),
            (286, 556, 15.3), (244, 566, 15.8), (222, 530, 16.4), (190, 440, 17.0)])
    t.flips = [(9.0, "left"), (11.2, "left"), (16.4, "right")]
    idx = t.save(out)
    t.storyboard(idx, os.path.join(out, "riptide-story.png"))
    t.whole(idx, os.path.join(out, "riptide-whole.png"), ("morning", "afternoon", "sundown", "wake"))
    return t, idx


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    main(out)
