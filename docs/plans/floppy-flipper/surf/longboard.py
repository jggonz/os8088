#!/usr/bin/env python3
"""LONGBOARD: the table is a surfboard, afloat, with no side walls (a PLANNING picture; ARTISTS.md has the rules).

Read build() first. The sea and the deck share ONE phase (swell()), so a swell is one bar of light that
crosses the water and the wood together. The deck's plain wood is itself a run: whatever is painted on it,
and every shadow, is ordinary art, and what is left of the wood after all the painting carries the light.
Biscuit is drawn by two functions: dog_top() from above, dog_face() looking up at us. Local units are true units.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import surfkit as S  # noqa: E402

K, E, C, T, TAU = S.K, S.E, S.C, S.T, S.TAU
rc, aa = E.rc, E.aa
A = 1.2

COMMON = [("black", [(0, 0, 0), (36, 18, 16)]),
          ("wall", [(34, 42, 62), (84, 98, 124), (146, 162, 184), (206, 218, 228), (255, 255, 255)]),
          ("wood", [(66, 28, 14), (112, 54, 22), (156, 84, 32), (194, 116, 46), (226, 156, 74), (246, 194, 112)]),
          ("fur", [(112, 78, 52), (164, 122, 80), (208, 168, 112), (240, 208, 154), (255, 240, 206)]),
          ("fin", [(140, 34, 6), (214, 74, 8), (255, 126, 14), (255, 190, 70)]),
          ("red", [(92, 10, 24), (150, 20, 32), (206, 38, 38), (246, 104, 84)]),
          ("sea", [(4, 26, 56), (6, 60, 100), (10, 104, 146), (44, 164, 190), (150, 230, 228)]),
          ("green", [(16, 62, 46), (44, 122, 66), (128, 190, 78), (206, 236, 130)]),
          ("yellow", [(212, 140, 10), (255, 206, 30), (255, 240, 130)]),
          ("pink", [(196, 60, 92), (250, 140, 150)]),
          ("brass", [(96, 60, 14), (176, 122, 30), (240, 200, 92)]),
          ("night", [(28, 30, 78), (60, 66, 132)])]
TOP = [("tiki", [(48, 26, 20), (94, 52, 34), (142, 88, 52), (186, 130, 84), (224, 178, 124)]),
       ("wax", [(222, 176, 128), (244, 214, 170), (252, 236, 206)]),
       ("tin", [(20, 118, 120), (60, 184, 170), (170, 236, 206)]),
       ("hib", [(148, 18, 84), (226, 52, 124), (255, 150, 186)])]
LOW = [("neo", [(14, 20, 40), (30, 44, 78), (62, 84, 128)]),
       ("inlay", [(70, 34, 22), (120, 66, 34), (206, 146, 78), (250, 220, 160)]),
       ("duck", [(196, 120, 0), (255, 200, 20), (255, 236, 120)]),
       ("mint", [(18, 96, 96), (62, 170, 152), (170, 230, 200)])]

SWELL = 138.0                                                         # true units from crest to crest


# ================================================================== small tools ==
def turned(X, Y, c, ang, s=1.0):
    """Local coordinates of a thing at c (true), turned clockwise by ang degrees: x to its right, y to its tail."""
    a = math.radians(ang)
    x, y = (X - c[0]) / s, (Y - c[1]) / s
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def rot(p, ang, o=(0, 0)):
    a = math.radians(ang)
    x, y = p[0] - o[0], p[1] - o[1]
    return (o[0] + x * math.cos(a) - y * math.sin(a), o[1] + x * math.sin(a) + y * math.cos(a))


def taper(x, y, a, b, ra, rb):
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((x - a[0]) * vx + (y - a[1]) * vy) / max(1e-6, vx * vx + vy * vy), 0, 1)
    return np.hypot(x - a[0] - f * vx, y - a[1] - f * vy) - (ra + (rb - ra) * f)


def rbox(x, y, x0, y0, x1, y1, r):
    return E.sd_box(x, y, x0 + r, y0 + r, x1 - r, y1 - r) - r


def ell(x, y, c, a, b):
    return E.sd_ell(x, y, c, a, b)


def shag(x, y, d, c, n=22, amp=2.2, seed=0, flow=None):
    """A distance field with a shaggy edge: n pointed tufts round the centre c."""
    th = np.arctan2(y - c[1], x - c[0]) / TAU * n + 0.35 * np.sin(np.arctan2(y - c[1], x - c[0]) * 3 + seed)
    i = np.floor(th)
    f = th - i
    h = 0.45 + 0.75 * S.hash2(np.mod(i, n), i * 0, seed)
    return d - amp * h * (1 - np.abs(f * 2 - 1.15) * 1.05)


def furry(x, y, base, seed=0, ang=0.0, amp=0.42, cell=3.0):
    """Fur: strokes lying along ang (degrees from straight down)."""
    a = math.radians(ang)
    u, v = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    n = S.noise(u, v * 0.32, cell, seed) * 0.65 + S.noise(u + 40, v * 0.4, cell * 0.5, seed + 3) * 0.35
    return rc("fur", np.clip(base + amp * (n - 0.5) * 1.8, 0, 1))


def shine(d, k=1.0):
    gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
    n = np.hypot(gx, gy) + 1e-6
    return (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * k


def fin_shape(x, y, a, b, w0=4.2, w1=8.0, ramp="fin", socket=True, hole=False):
    """A swim fin from heel a to the end of its blade b: (d, rgb). It spreads, has ribs and a swallow tail."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s = (x - a[0]) * ux + (y - a[1]) * uy
    q = -(x - a[0]) * uy + (y - a[1]) * ux
    f = np.clip(s / L, 0, 1)
    half = w0 + (w1 - w0) * E.smooth(0.22, 0.95, f)
    d = np.maximum(np.abs(q) - half, s - L + 0.32 * (w1 - np.abs(q)) * (np.abs(q) < w1))
    d = np.where(s < 0, np.hypot(s, q) - w0, d)
    lit = np.clip(0.64 - 0.30 * q / half * (1 if ux * C.LIGHT[1] - uy * C.LIGHT[0] > 0 else -1), 0, 1)
    v = np.where(f > 0.36, lit, 0.52)
    rib = (np.abs(np.abs(q) - half * 0.46) < 0.75) & (f > 0.40)
    v = np.where(rib, 0.24, v)
    v = np.where((np.abs(np.abs(q) - half * 0.46 + 1.4) < 0.6) & (f > 0.44), np.minimum(1, v + 0.25), v)
    v = np.where((np.abs(f - 0.36) * L < 0.8), 0.12, v)
    rgb = rc(ramp, v)
    if hole:
        rgb = np.where((np.hypot(s / 1.2, q) < w0 * 0.62)[..., None], hole, rgb)
    return d, rgb


INK = (0.13, 0.065, 0.06)


def toon(t, win, parts, sh=(4, 6), a=0.62, cover=True, outline=1.2, ink=INK):
    """Paint a cartoon object of the plate, with a crisp sun shadow to its lower right."""
    X, Y = E.XM[win], E.YM[win]
    rgb, al = S.ink(parts, X, Y, outline, ink)
    if sh:
        d = parts[0][0]
        for q in parts[1:]:
            d = np.minimum(d, q[0])
        dx, dy = int(sh[0] / E.DX), int(sh[1] / E.DY)
        m = np.pad(d, ((dy, 0), (dx, 0)), constant_values=99)[:d.shape[0], :d.shape[1]]
        shadow(t, win, np.where(m < 0, 1.0, 0) * (1 - al))
    t.paint(win, al, rgb, cover=cover)


def shadow(t, win, m, k=0.46):
    """Hard sun: a shadow is the same wood, darker and redder. Only on the board."""
    a = m * (t.board[win] < 0)
    v = t.rgb[win]
    v += (v * np.array((k * 1.04, k * 0.92, k * 0.94), np.float32) - v) * a[..., None]


def swell(X, Y):
    """The one phase that sea and deck share."""
    return (Y + 0.50 * (X - 160) + 9 * np.sin(X / 47.0 + 1) + 5 * np.sin(Y / 31.0)) / SWELL


# ================================================================== the board ==
HALF = [(24, 0), (25, 15), (29, 29), (37, 44), (50, 59), (68, 72), (92, 83), (124, 92), (164, 99), (210, 104), (270, 107),
        (330, 108), (390, 105), (450, 99), (506, 90), (552, 80), (586, 70), (600, 64), (606, 57), (608, 46), (608, 0)]


def half(y):
    p = np.array(HALF[:-1], float)
    return np.interp(y, p[:, 0], p[:, 1])


def outline():
    side = [(160 + w, y) for y, w in HALF]
    pts = [T.E.T(p) for p in side]
    out = []
    P = [E.T((160 - HALF[1][1], HALF[1][0]))] + pts + [E.T((160 - 46, 608))]
    for i in range(1, len(P) - 2):
        a, b, c, d = (np.array(q) for q in P[i - 1:i + 3])
        for f in np.linspace(0, 1, 4)[:-1]:
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    out.append(pts[-1])
    return out + [(320 - x, y) for x, y in out[-2:0:-1]]


def paint_board(t):
    X, Y = E.XM, E.YM
    p = outline()
    # far from the edge a cheap field will do
    d = E.sd_poly(X[::2, ::2], Y[::2, ::2], p)
    d = np.repeat(np.repeat(d, 2, 0), 2, 1)
    near = np.abs(d) < 5
    r = np.where(near.any(1))[0]
    for y0 in range(r[0], r[-1] + 1, 64):
        s = slice(y0, min(y0 + 64, r[-1] + 1))
        m = near[s]
        if m.any():
            yy = Y[s][m]
            q = [a for a in range(len(p)) if min(p[a][1], p[(a + 1) % len(p)][1]) - 14 < yy.max() and max(p[a][1], p[(a + 1) % len(p)][1]) + 14 > yy.min()]
            xx = X[s][m]
            e = np.full(xx.shape, 99.0, np.float32)
            for a in q:
                e = np.minimum(e, E.sd_seg(xx, yy, p[a], p[(a + 1) % len(p)]))
            v = d[s]
            v[m] = np.where(v[m] < 0, -e, e)
    t.board = d.astype(np.float32)
    # the sea's plain colour under everything (the water run goes over it)
    t.rgb[:] = rc("sea", 0.5)
    # balsa: long grain, planks glued side by side, a knot here and there
    u = X - 160 + 5 * (S.noise(X, Y, 90, 1) - 0.5)
    plank = np.floor((u + 0.5) / 17.5)
    pv = S.hash2(plank, plank * 0, 4) - 0.5
    g = 0.60 * S.noise(u * 1.0 + 50 * pv, Y / 26.0, 2.4, 5) + 0.40 * S.noise(u + 90, Y / 60.0, 5.0, 6)
    fine = S.noise(u + 11 * pv, Y / 14.0, 1.3, 7)
    grain = np.clip(0.52 + 0.9 * (g - 0.5) + 0.40 * pv + 0.25 * (fine - 0.5) - 0.0009 * (X - 160), 0, 1)
    for kx, ky, kr in ((105, 226, 6), (212, 262, 5), (122, 470, 6), (216, 498, 5), (96, 370, 5)):
        q = np.hypot((X - kx) / 1.0, (Y - ky * A) / 2.6)
        grain = np.where(q < kr * 1.7, np.clip(grain * 0.5 + 0.42 * (0.5 + 0.5 * np.cos(q * 2.3)), 0, 1), grain)
    glue = np.abs(u - (plank * 17.5 + 0.0)) < 0.45
    t.grain, t.mat = grain, np.ones(X.shape, np.uint8)                # 1 wood, 2 red, 0 stays art
    wood = rc("wood", 0.58 + 0.27 * grain)
    wood = np.where(glue[..., None], rc("wood", 0.44), wood)
    t.mat[glue] = 0
    t.paint(E.FULL, aa(d), wood)
    # the paint job: a red stripe either side that follows the outline, between cream pinlines
    s = -d
    inner = s - (17 + 3 * np.clip((Y - 100) / 300, 0, 1))
    tail = E.smooth(40 * A, 74 * A, Y) * (1 - E.smooth(570 * A, 590 * A, Y))
    for x0, w, c, m in ((0, 2.0, ("fur", 1.0), 0), (2.0, 8.0, None, 2), (10.0, 1.6, ("fur", 1.0), 0), (14.6, 1.0, ("red", 0.34), 0)):
        q = np.maximum(x0 - inner, inner - x0 - w)
        k = aa(q) * (s > 8) * (tail > 0.5)
        t.paint(E.FULL, k, rc("red", 0.62) if c is None else rc(*c))
        t.mat[k > 0.5] = m
    # the stringer: a dark spline of wood let in from nose to tail
    q = np.abs(X - 160) - 1.7
    k = aa(q) * (s > 7)
    t.paint(E.FULL, k, rc("wood", np.clip(0.10 + 0.22 * (X < 159.4) + 0.12 * (fine - 0.5), 0, 1)))
    t.mat[k > 0.3] = 0
    t.wood0 = t.rgb.copy()
    # the rail: rounded over, lit on the left, dark under the right; a pinline inside it
    lit = shine(d)
    v = np.where(s < 6.5, 0.62 + 0.36 * lit * E.smooth(6.5, 1.0, s) - 0.20 * E.smooth(3.0, 0.2, s) * (lit < 0.2), 0)
    k = aa(d) * (s < 6.5)
    t.paint(E.FULL, k, rc("wood", np.clip(v, 0.05, 1)))
    t.paint(E.FULL, aa(np.abs(s - 7.2) - 0.75) * aa(d), rc("red", 0.30))
    gl = aa(np.abs(s - 2.7) - 0.8) * (lit > 0.35)                      # wet varnish catches the sun along the edge
    t.paint(E.FULL, gl, (1, 0.98, 0.9))


# ================================================================== water ==
NP, NL = 10, 5                                                        # level 4 is spray: plain water, until she is on a wave
DP, DM = 8, 3


def frames_of(fn, nph, nlev, frames, way=1):
    """The colours of a run of nph x nlev, frames of them. fn(p, j, f): p how far BEHIND a crest (0..1), j the level."""
    return [[tuple(np.clip(fn((way * f / frames - (k + 0.5) / nph) * way % 1.0, j, f / frames), 0, 255)) for k in range(nph) for j in range(nlev)]
            for f in range(frames)]


def bump(p, c, w):
    d = abs((p - c + 0.5) % 1 - 0.5)
    return math.exp(-(d / w) ** 2)


SEA = {"calm": [(4, 62, 108), (6, 112, 160), (26, 166, 194), (128, 226, 226)],
       "swell": [(2, 46, 88), (4, 92, 140), (12, 148, 178), (104, 214, 216)],
       "ride": [(2, 74, 104), (6, 132, 158), (44, 196, 196), (236, 255, 250)],
       "evening": [(26, 18, 70), (56, 38, 110), (132, 70, 138), (250, 154, 112)]}


def sea_calm(p, j, f, mood="calm"):
    if j == 4:
        return K.lerp(sea_calm(p, 1, f, mood), sea_calm(p, 2, f, mood), 0.45)
    c = SEA[mood][j]
    hi = (255, 255, 255) if mood != "evening" else (255, 226, 150)
    q = p * 2 % 1
    c = K.lerp(c, SEA[mood][min(3, j + 1)], 0.62 * bump(q, 0.10, 0.13) * (j > 0))
    c = K.lerp(c, SEA[mood][max(0, j - 1)], 0.65 * bump(q, 0.62, 0.20))
    return K.lerp(c, hi, bump(q, 0.04, 0.10) * (0, 0.04, 0.30, 1.0)[j])


def sea_swell(p, j, f):
    if j == 4:
        return K.lerp(sea_swell(p, 1, f), sea_swell(p, 2, f), 0.45)
    c = SEA["swell"][j]
    c = K.lerp(c, SEA["swell"][max(0, j - 1)], 0.85 * bump(p, 0.60, 0.17))
    c = K.lerp(c, (96, 226, 214), (0.42, 0.62, 0.72, 0.6)[j] * bump(p, 0.10, 0.15))
    return K.lerp(c, (255, 255, 255), bump(p, 0.02, 0.055) * (0.25, 0.5, 0.9, 1.0)[j])


def sea_big(p, j, f):
    """Evening, and the biggest swell of the day: violet hills with the sun going down in their tops."""
    if j == 4:
        return K.lerp(sea_big(p, 1, f), sea_big(p, 2, f), 0.45)
    c = SEA["evening"][j]
    c = K.lerp(c, SEA["evening"][max(0, j - 1)], 0.8 * bump(p, 0.60, 0.17))
    c = K.lerp(c, (255, 128, 92), (0.45, 0.62, 0.70, 0.5)[j] * bump(p, 0.10, 0.14))
    return K.lerp(c, (255, 236, 166), bump(p, 0.02, 0.06) * (0.20, 0.5, 0.9, 1.0)[j])


def sea_ride(p, j, f):
    if j == 4:
        q = p * 2 % 1
        return K.lerp((74, 206, 206), (255, 255, 255), min(1, 0.30 + 1.1 * bump(q, 0.2, 0.26)))
    c = SEA["ride"][j]
    q = p * 3 % 1
    c = K.lerp(c, SEA["ride"][min(3, j + 1)], 0.55 * bump(q, 0.15, 0.20) * (j > 0))
    return K.lerp(c, SEA["ride"][max(0, j - 1)], (0.6, 0.6, 0.55, 0.9)[j] * bump(q, 0.62, 0.22))


def deck_fn(mood):
    base = {"calm": [(200, 122, 48), (236, 172, 90), (206, 38, 38)], "swell": [(178, 102, 40), (214, 148, 74), (178, 28, 34)],
            "ride": [(208, 130, 54), (244, 182, 98), (216, 42, 40)], "evening": [(156, 72, 54), (208, 112, 66), (146, 22, 52)]}[mood]
    top = {"calm": [(252, 208, 130), (255, 238, 184), (255, 132, 104)], "swell": [(252, 220, 150), (255, 248, 214), (255, 150, 120)],
           "ride": [(255, 220, 140), (255, 246, 200), (255, 136, 108)], "evening": [(250, 158, 88), (255, 212, 130), (250, 104, 84)]}[mood]

    def fn(p, j, f):
        if mood == "calm":                                # the gloss slides to and fro as she rocks
            q = (p + f + 0.22 * math.sin(TAU * f)) % 1
            a = 0.85 * bump(q, 0.30, 0.055) + 0.35 * bump(q, 0.46, 0.04)
        elif mood in ("swell", "evening"):
            a = bump(p, 0.05, 0.11)
            if p > 0.4:
                return K.lerp(base[j], (90, 44, 40), 0.36 * bump(p, 0.60, 0.17))
        else:
            a = 0.8 * bump(p * 2 % 1, 0.1, 0.10)
        return K.lerp(base[j], top[j], a)
    return fn


def wash_fn(mood):
    """Foam along the rails, running aft: level 0 thin, 1 thick."""
    lo, mid = {"calm": ((14, 126, 168), (120, 218, 222)), "swell": ((10, 104, 150), (110, 206, 214)), "ride": ((110, 220, 214), (225, 252, 248)),
               "evening": ((78, 50, 120), (236, 140, 120))}[mood]
    hi = (255, 232, 170) if mood == "evening" else (255, 255, 255)

    def fn(p, j, f):
        a = bump(p, 0.12, 0.16)
        return K.lerp(K.lerp(lo, mid, 0.25 + 0.5 * j + (0.25 * a)), hi, a * (0.75 + 0.25 * j))
    return fn


def paint_water(t):
    sl = E.wwin(0, 0, 320, 640)
    X, Y = E.XW[sl], E.YW[sl]
    d = t.board[::2, ::2]
    t.dw = d
    sea = d > 0.3
    # its own texture: a net of light drawn out along the board's way, long glints, deep patches
    wx, wy = X + 7 * (S.noise(X, Y, 19, 15) - 0.5) + 5 * np.sin(Y / 11.0 + X / 40.0), Y + 9 * (S.noise(X, Y, 21, 16) - 0.5)
    net = S.caustic(wx, wy * 0.80, 21, 2, 2.4) * np.clip(S.noise(X, Y * 0.7, 21, 17) * 2.6 - 0.35, 0.10, 1)
    cre = np.clip(np.cos(TAU * (wy + 4 * np.sin(wx / 7.0)) / 11.5) * 3.2 - 2.0, 0, 1) * np.clip(S.noise(X, Y * 1.6, 9, 18) * 3.6 - 1.7, 0, 1)
    dash = np.clip((S.noise(X, Y / 7.0, 4.0, 11) - 0.70) * 5, 0, 1) * np.clip(S.noise(X, Y, 26, 12) * 2.2 - 0.6, 0, 1)
    deep = S.fnoise(X, Y, 46, 13)
    lev = 0.30 + 0.36 * net + 0.52 * (deep - 0.5) + 0.40 * dash + 0.42 * cre
    lev = np.where(net > 0.72, np.maximum(lev, 0.62 + 1.3 * (net - 0.72)), lev)
    # she lies in her own shadow: the water is darker under the rail, and to the right and astern of her
    e = np.pad(d, ((11, 0), (13, 0)), mode="edge")[:640, :320]
    lev = np.where(e < 0, 0.10 + 0.16 * net, lev)
    lev = np.where(d < 3.2, np.minimum(lev, 0.12), lev)
    ph = swell(X, Y) + 0.05 * (S.noise(X, Y, 13, 14) - 0.5)
    fr = frames_of(sea_calm, NP, NL, 24)
    i = t.run("sea", NP * NL, fr, 100)
    b = S.bayer(X.shape, sl) - 0.5
    p = np.floor(ph * NP + 0.8 * b).astype(int) % NP
    q = np.clip(np.floor(lev * 3 + 0.5 + 0.8 * b), 0, 3).astype(int)
    sheet = S.noise(X + 0.42 * Y * np.sign(X - 160) * -1, Y / 5.0, 5.0, 24) * 0.8 + 0.35 * S.noise(X, Y, 3.0, 25)
    reach = 24 + 16 * S.noise(X, Y, 24, 26)
    sp = (sheet + 0.62 * np.clip(1 - d / reach, 0, 1) > 0.94) & (d < reach * 1.1)
    drops = (S.cells(X, Y / 1.6, 9.0, 27, 0.9)[0] < 0.17) & (d < 46) & (d > 14)
    lines = (S.noise(X, Y / 13.0, 2.6, 28) > 0.80) & (S.noise(X, Y, 30, 29) > 0.42) & (d > 10)
    q[(sp | drops | lines)] = 4
    free = sea & (t.cover_w() < 0.5) & (t.lab == 0)
    t.label(sl, free, i + p * NL + q)
    # foam along the rails
    lace = S.lace(X, Y * 0.7, 8, 21, 0.62)
    side = np.abs(X - 160) / 108
    wide = 5.0 + 5.0 * S.noise(X, Y, 34, 22) + 7 * E.smooth(500 * A, 100 * A, Y) * 0.5
    m = free & (d > 0.8) & (d < wide) & (lace * (1.25 - d / wide) > 0.42)
    lev = ((d < wide * 0.45) & (lace > 0.6)).astype(int)
    i = t.run("wash", 16, frames_of(wash_fn("calm"), 8, 2, 8), 90)
    ph2 = (Y + 0.6 * d + 6 * S.noise(X, Y, 15, 23)) / 58
    t.label(sl, m, i + (np.floor(ph2 * 8 + 0.6 * b).astype(int) % 8) * 2 + lev)
    # the bow wave: the nose shoulders the sea aside, and it goes off in two arms
    t.zone = "top"
    yy = Y / A
    arm = d - (3 + np.clip(yy - 22, 0, 200) * 0.30)
    w = 5 + np.clip(yy - 10, 0, 200) * 0.09
    f1 = np.clip(1 - np.abs(arm) / w, 0, 1)
    f2 = np.clip(1 - d / 13, 0, 1) * E.smooth(150, 40, yy)
    k = np.maximum(f1 * E.smooth(190, 60, yy) * (0.45 + 0.95 * S.noise(X, Y, 13, 34)), f2)
    lc = S.lace(X, Y, 7.5, 31, 0.7)
    m = free & (yy < 199) & (yy > 8) & (d > 0.8) & (lc * 0.75 + k > 0.92) & (k > 0.05)
    lev = np.clip(np.floor(k * 1.7 + lc * 0.9 + b * 0.6), 0, 2).astype(int)

    i = t.run("bow", 30, frames_of(bow_fn("calm"), 10, 3, 10), 80)
    ph3 = (d * 1.0 + Y * 0.55 + 8 * S.noise(X, Y, 18, 32)) / 50
    t.label(sl, m, i + (np.floor(ph3 * 10 + 0.6 * b).astype(int) % 10) * 3 + lev)
    # the wake: what the square tail leaves behind
    t.zone = "low"
    ax = np.abs(X - 160)
    r = 44 + np.clip(yy - 606, 0, 40) * 0.7
    k = np.clip(1.15 - ax / r, 0, 1) * (yy > 604) + np.clip(1 - np.abs(ax - (58 + (yy - 560) * 0.62)) / (5 + 0.12 * np.clip(yy - 560, 0, 90)), 0, 1) * (yy > 566)
    m = free & (yy > 566) & (d > 0.8) & (lc * 0.8 + k > 0.86) & (k > 0.04)
    lev = np.clip(np.floor(k * 1.6 + lc * 0.9 + b * 0.6), 0, 2).astype(int)
    i = t.run("wake", 30, frames_of(bow_fn("calm"), 10, 3, 10), 70)
    ph4 = (Y + 7 * np.sin(X / 9.0) + 10 * S.noise(X, Y, 14, 33)) / 44
    t.label(sl, m, i + (np.floor(ph4 * 10 + 0.6 * b).astype(int) % 10) * 3 + lev)
    t.zone = None


def bow_fn(mood):
    cols = {"calm": [(20, 150, 186), (128, 222, 226), (236, 252, 252)], "swell": [(14, 126, 166), (112, 208, 214), (226, 248, 248)],
            "ride": [(90, 214, 206), (200, 248, 240), (255, 255, 255)], "evening": [(104, 60, 134), (226, 130, 126), (255, 214, 160)]}[mood]
    hi = (255, 248, 214) if mood == "evening" else (255, 255, 255)

    def fn(p, j, f):
        return K.lerp(K.lerp(cols[j], cols[max(0, j - 1)], 0.7 * bump(p, 0.6, 0.2)), hi, bump(p, 0.08, 0.13) * (0.45, 0.8, 1.0)[j])
    return fn


def paint_deck_light(t):
    """What is left of the plain wood carries the light."""
    sl = E.wwin(0, 0, 320, 640)
    X, Y = E.XW[sl], E.YW[sl]
    ch = np.abs(t.rgb - t.wood0).max(-1).reshape(640, 2, 320, 2).max((1, 3)) > 0.03
    mat = t.mat[::2, ::2]
    b = S.bayer(X.shape, sl) - 0.5
    g = t.grain.reshape(640, 2, 320, 2).mean((1, 3))
    lev = np.where(mat == 2, 2, (g + 0.42 * b > 0.50).astype(int))
    m = (t.dw < -8.2) & ~ch & (mat > 0) & (t.cover_w() < 0.3) & (t.lab == 0)
    i = t.run("deck", DP * DM, frames_of(deck_fn("calm"), DP, DM, 24), 130)
    p = np.floor(swell(X, Y) * DP + 0.95 * b).astype(int) % DP
    t.label(sl, m, i + p * DM + lev)


# ================================================================== what is lashed to the deck ==
FEET = [(-9.5, 37), (-18, 36.8), (-25, 39.4), (-31, 44), (-35.6, 50)]


def nose(t):
    """Two footprints in wax, and the toes are lamps."""
    win = E.mwin(110, 26, 210, 98)
    X, Y = E.XM[win], E.YM[win]
    t.zone = "top"
    ns = t.lamprun("toes", 10, (255, 196, 70), (142, 74, 40), [[1.0 if k <= f else 0.0 for k in range(10)] for f in range(10)] + [[1.0] * 10, [0.2] * 10] * 2, 150)
    nl = t.lamprun("nails", 10, (255, 255, 236), (200, 44, 60), [[1.0 if k <= f else 0.0 for k in range(10)] for f in range(10)] + [[1.0] * 10, [0.2] * 10] * 2, 150)
    t.zone = None
    for sg in (-1, 1):
        x = (X - 160) * -sg if sg == 1 else X - 160                    # draw the left foot, twice
        x = np.where(True, (X - 160) * (1 if sg < 0 else -1), 0)
        y = Y
        ball = ell(x, y, (-21, 59 * A), 14.6, 10.5)
        arch = taper(x, y, (-22.5, 62 * A), (-20.5, 82 * A), 10.6, 8.0)
        heel = ell(x, y, (-18.8, 84.5 * A), 9.4, 9.0)
        bite = ell(x, y, (-7.4, 74 * A), 6.6, 9)
        sole = np.maximum(np.minimum(np.minimum(ball, arch), heel), -bite)
        n = S.noise(X, Y, 3.2, 41) + 0.4 * S.noise(X, Y, 1.4, 42)
        t.paint(win, aa(sole - 1.0) * 0.55, rc("wood", 0.30))
        t.paint(win, aa(sole), rc("wax", np.clip(0.30 + 0.55 * n, 0, 1)))
        wl = E.wwin(110, 26, 210, 98)
        xw, yw = (E.XW[wl] - 160) * (1 if sg < 0 else -1), E.YW[wl]
        for k, (fx, fy) in enumerate(FEET):
            r = (6.4, 4.8, 4.5, 4.2, 4.0)[k]
            tilt = (-4, -8, -16, -26, -36)[k]
            u, v = turned(x, y, (fx, fy * A), tilt)
            q = ell(u, v, (0, 0), r * 0.84, r * 1.06)
            t.paint(win, aa(q - 1.6), rc("wood", 0.10))
            uw, vw = turned(xw, yw, (fx, fy * A), tilt)
            q = ell(uw, vw, (0, 0), r * 0.84, r * 1.06)
            j = (4 - k) if sg < 0 else (5 + k)
            t.label(wl, q < 0.2, ns + j)
            t.label(wl, ell(uw, vw, (0, -r * 0.45), r * 0.52, r * 0.46) < 0.1, nl + j)


def brass_plate(t):
    """Display 1, let into the deck: the maker's plate."""
    x0, y0 = 96, 100
    win = E.mwin(80, 90, 240, 162)
    X, Y = E.XM[win], E.YM[win]
    d = rbox(X, Y, 86.5, 94 * A, 233.5, 154.5 * A, 7)
    toon(t, win, [(d, rc("brass", np.clip(0.62 + 0.16 * np.sin(Y * 2.4 + S.noise(X, Y, 9, 3) * 3) + 0.003 * (160 - X), 0, 1)))], (2.5, 3.5))
    q = np.abs(rbox(X, Y, 90, 97 * A, 230, 151.5 * A, 4)) - 0.6
    t.paint(win, aa(q), rc("brass", 0.05), cover=True)
    t.paint(win, aa(E.sd_box(X, Y, 94.5, 98.8 * A, 225.5, 149.2 * A)), (0.03, 0.02, 0.01), cover=True)
    for x, y in ((90.8, 98), (229.2, 98), (90.8, 150.4), (229.2, 150.4)):
        t.screw((x, y), 2.4, "brass", 0.6, cover=True)


def tiki(t):
    """A mug with a face, and too much in it. Bash it and it slops."""
    cx, cy = 128.0, 206 * A
    win = E.mwin(94, 160, 170, 246)
    X, Y = E.XM[win], E.YM[win]
    x, y = X - cx, Y - cy
    body = np.maximum(np.abs(x) - (19.0 - 0.055 * (y + 8)) - 1.4 * np.cos(y / 5.2), np.maximum(-y - 26, 0 * y - 99))
    body = np.maximum(body, np.where(y > 22, ell(x, y, (0, 22), 18.5, 8.5), -99))
    body = np.minimum(body, ell(x, y, (0, -26), 20.5, 9))
    grain = 0.10 * np.sin(y * 1.7 + 2 * S.noise(x, y, 6, 50)) + 0.28 * (S.noise(x, y / 4, 2.4, 51) - 0.5)
    col = rc("green", np.clip(0.62 - 0.018 * x + grain, 0, 1))
    parts = [(body, col)]
    ear = [taper(x, y, (sg * 18.5, -10), (sg * 21.5, 5), 3.4, 4.6) for sg in (-1, 1)]
    for d in ear:
        parts.insert(0, (d, rc("green", 0.40)))
    toon(t, win, parts, (12, 15))
    P = lambda d, c: t.paint(win, aa(d), c, cover=True)                                     # noqa: E731
    # brow band
    band = np.maximum(np.abs(y + 15.5 - 0.02 * x * x) - 3.2, body + 0.5)
    P(band - 0.7, (0.10, 0.04, 0.03))
    P(band, rc("green", np.clip(0.86 - 0.02 * x - 0.5 * (np.abs(np.mod(x, 7) - 3.5) < 0.8), 0, 1)))
    brow = np.minimum(taper(x, y, (-15, -5.5), (-3.5, -9.0 + 4), 2.6, 3.2), taper(x, y, (15, -5.5), (3.5, -5.0), 2.6, 3.2))
    P(brow - 0.9, (0.10, 0.04, 0.03))
    P(brow, rc("green", 0.88))
    for sg in (-1, 1):
        P(ell(x, y, (sg * 9.0, 2.2), 6.6, 5.0), (0.08, 0.03, 0.03))
    nosed = np.minimum(taper(x, y, (0, -4), (0, 7), 2.4, 4.2), np.minimum(ell(x, y, (-4.4, 8), 3.2, 2.6), ell(x, y, (4.4, 8), 3.2, 2.6)))
    P(nosed - 0.9, (0.10, 0.04, 0.03))
    P(nosed, rc("green", np.clip(0.86 - 0.05 * x, 0, 1)))
    mouth = rbox(x, y, -14, 13.0, 14, 24.0, 4.8)
    P(mouth - 1.4, rc("green", 0.92))
    P(mouth, (0.16, 0.03, 0.04))
    teeth = np.maximum(mouth + 1.2, np.maximum(np.abs(np.mod(x + 14, 5.6) - 2.8) - 2.2, np.abs(np.abs(y - 18.5) - 2.9) - 2.1))
    P(teeth, rc("fur", 0.98))
    w2 = E.wwin(94, 160, 170, 246)
    xw, yw = E.XW[w2] - cx, E.YW[w2] - cy
    i = t.lamprun("tiki", 1, (255, 150, 20), (120, 30, 20), [[1.0], [1.0], [0.35], [1.0], [0.1], [0.1]], 260)
    for sg in (-1, 1):
        t.label(w2, ell(xw, yw, (sg * 9.0, 2.6), 4.6, 3.2) < 0, i)
        t.label(w2, ell(xw, yw, (sg * 9.0 + 0.6, 2.8), 1.5, 1.9) < 0, 1)
    t.zone = "top"
    # the drink: a tilted pool that goes round in the mug
    rim = ell(x, y, (0, -26), 20.5, 9)
    P(rim, rc("green", np.clip(0.9 - 0.02 * x + 0.02 * (y + 26), 0, 1)))
    P(ell(x, y, (0, -25.8), 17.2, 6.6), (0.10, 0.04, 0.03))
    dr = ell(x, y, (0, -25.0), 16.2, 5.6)
    c = np.zeros(X.shape + (3,), np.float32) + np.array((1.0, 0.45, 0.30))

    def slop(X_, Y_, k):
        a = TAU * k / 8
        w = 0.5 + 0.5 * np.sin((x * math.cos(a) + (y + 25) * 2.6 * math.sin(a)) / 5.0 - a)
        return K_ramp([(0.86, 0.10, 0.26), (1.0, 0.36, 0.26), (1.0, 0.66, 0.30), (1.0, 0.92, 0.66)], w), aa(dr)
    t.uncover(win, dr < 0)
    t.animate("slop", win, slop, 8, 8, 110)
    t.zone = None
    # a straw, and a paper umbrella
    st = np.minimum(E.sd_seg(x, y, (6, -26), (13, -44)), E.sd_seg(x, y, (13, -44), (20, -45))) - 1.5
    P(st - 0.9, INK)
    P(st, np.where((np.mod(y + x, 5) < 2.5)[..., None], rc("red", 0.7), rc("wall", 1.0)))
    ux, uy = turned(x, y, (-10, -38), -24)
    um = np.maximum(ell(ux, uy, (0, 0), 13.5, 9.5), 0 * ux - 99)
    th = np.arctan2(uy / 0.7, ux)
    P(E.sd_seg(x, y, (-9, -36), (-4, -25)) - 0.9, rc("green", 0.3))
    P(um - 1.0, INK)
    seg = np.floor(th / TAU * 10)
    P(um, np.where((np.mod(seg, 2) < 1)[..., None], rc("hib", 0.66), rc("wax", 1.0)) * (0.86 + 0.16 * (ux < 0))[..., None] * (1 - 0.25 * (np.abs(np.mod(th / TAU * 10, 1) - 0.0) < 0.08))[..., None])
    P(np.hypot(ux, uy) - 1.4, rc("yellow", 0.6))


def K_ramp(stops, v):
    r = np.array(stops, np.float32)
    q = np.clip(v, 0, 1) * (len(r) - 1)
    i = np.minimum(q.astype(int), len(r) - 2)
    return r[i] + (r[i + 1] - r[i]) * (q - i)[..., None]


def tins(t):
    """Surf wax, three tins of it, leaning on one another: stand-ups, a letter each."""
    for k, ch in enumerate("WAX"):
        cx, cy = 194 + k * 15.5, (173 + k * 5.2) * A
        win = E.mwin(cx - 16, cy / A - 16, cx + 24, cy / A + 24)
        x, y = turned(E.XM[win], E.YM[win], (cx, cy), 18, 1.22)
        side = rbox(x, y, -5.4, -5.0, 5.4, 11.0, 1.2)
        top = rbox(x, y, -5.4, -9.0, 5.4, -3.4, 1.6)
        rp = ("tin", "hib", "yellow")[k]
        toon(t, win, [(side, rc(rp, 0.62)), (top, rc("wall", 0.92))], (7, 8))
        m = E.text_mask(ch, E.F5)
        t.stamp(int(round(cx - 3.2)), int(round(cy / A - 0.4)), m, (0.10, 0.04, 0.06), cover=True)


def wax_patches(t):
    """Rubbed on for grip, in beads: a ball slows there."""
    for cx, cy, a, b, s in ((92, 186, 15, 22, 61), (212, 262, 21, 17, 64)):
        win = E.mwin(cx - a - 6, cy - b, cx + a + 6, cy + b)
        X, Y = E.XM[win], E.YM[win]
        d = ell(X, Y, (cx, cy * A), a, b) + 9 * (S.noise(X, Y, 9, s) - 0.5)
        d1, _ = S.cells(X, Y, 3.6, s, 0.6)
        r = 0.42 * np.clip(-d / 7, 0, 1) ** 0.5
        up, _ = S.cells(X + 0.7, Y + 0.7, 3.6, s, 0.6)
        t.paint(win, (up < r) * (d1 >= r) * 0.9, rc("wood", 0.42))
        t.paint(win, (d1 < r) * 0.95, np.where((d1 < 0.22)[..., None], rc("fur", 1.0), rc("fur", 0.72)))


def crab(t, c, sg, ramp, name):
    """He holds the rail with one claw and his odd fin with everything else. sg: +1 he is on the left rail."""
    cx, cy = c[0], c[1] * A
    win = E.mwin(max(0, cx - 34), c[1] - 27, min(320, cx + 34), c[1] + 27)
    X, Y = E.XM[win], E.YM[win]
    x, y = (X - cx) * sg, Y - cy
    leg = 99
    for k in range(3):
        for s2, q in ((-1, 0), (1, 0)):
            a = (-5 + k * 5.0, 5)
            m = (a[0] - 13 + k * 1.5 if s2 < 0 else a[0] + 8, 12 + k * 3)
            e = (m[0] - 4 if s2 < 0 else m[0] + 4, m[1] + 8)
            if s2 < 0 or k == 2:
                leg = np.minimum(leg, np.minimum(taper(x, y, a, m, 2.4, 1.9), taper(x, y, m, e, 1.9, 0.9)))
    armb = np.minimum(taper(x, y, (-10, -4), (-19, -10), 2.8, 2.6), taper(x, y, (9, -4), (17, -11), 2.8, 2.6))

    def claw(p, ang, s):
        u, v = turned(x, y, p, ang, s)
        q = ell(u, v, (0, -5), 6.4, 8.2)
        return np.maximum(q, -np.maximum(np.abs(u + 0.6) - (1.9 + 0.38 * (-v - 5)), v + 5.5)) * s
    c1, c2 = claw((-20, -13), -24, 1.05), claw((18, -14), 22, 0.95)
    shell = ell(x, y, (0, 1), 16, 11.5)
    bumps = S.noise(X, Y, 3, 71)
    red = lambda v: rc("red", np.clip(v, 0, 1))                                              # noqa: E731
    stalks = np.minimum(E.sd_seg(x, y, (-5, -7), (-6.5, -15)), E.sd_seg(x, y, (5, -7), (6.5, -15))) - 1.6
    parts = [(leg, red(0.5)), (armb, red(0.55)), (c1, red(0.78)), (c2, red(0.78)), (stalks, red(0.7)),
             (shell, red(0.74 + 0.25 * (bumps - 0.5) - 0.016 * (y + 4)))]
    toon(t, win, parts, (4, 6))
    P = lambda d, q: t.paint(win, aa(d), q, cover=True)                                     # noqa: E731
    for ex in (-6.8, 6.8):
        P(np.hypot(x - ex, y + 17) - 5.4, INK)
        P(np.hypot(x - ex, y + 17) - 4.5, rc("wall", 1.0))
        P(np.hypot(x - ex - 1.3, y + 15.8) - 2.2, INK)
        P(np.hypot(x - ex - 0.6 * sg, y + 17.2) - 0.8, rc("wall", 1.0))
    P(np.maximum(np.abs(np.hypot(x - 0.5, y - 0.5) - 5.2) - 0.8, 2.6 - y), INK)
    for px, py in ((-9, -2), (9.5, -1), (-10, 4), (10.5, 4)):
        P(np.hypot(x - px, y - py) - 1.1, red(1.0))


def stringer(t):
    """The spline stands proud amidships, three lengths of it with two gaps: the way through."""
    for y0, y1 in ((246, 286), (314, 348), (376, 391)):
        win = E.mwin(146, y0 - 6, 188, y1 + 14)
        X, Y = E.XM[win], E.YM[win]
        m, h = (y0 + y1) / 2 * A, (y1 - y0) / 2 * A
        w = 6.2 * np.clip(1 - np.abs((Y - m) / h) ** 3.2, 0, 1) ** 0.62
        d = np.where(np.abs(Y - m) < h, np.abs(X - 160) - w, 9)
        q = X - 160
        v = np.select([np.abs(q) < 1.1, np.abs(q) < 2.8], [0.04, 0.98], 0.20) + 0.16 * (S.noise(X, Y / 14, 1.3, 81) - 0.5) - 0.02 * q
        toon(t, win, [(d, rc("wood", np.clip(v, 0, 1)))], (7, 8))


def coolbox(t):
    """Ice, bottles, somebody's lunch; the lid stands open and the ball goes in."""
    cx, cy = 86.0, 322 * A
    win = E.mwin(46, 280, 134, 362)
    x, y = turned(E.XM[win], E.YM[win], (cx, cy), -6)
    X, Y = E.XM[win], E.YM[win]
    lid = rbox(x, y, -25, -37, 23, -15, 5)
    lidt = rbox(x, y, -21, -34, 19, -18, 3)
    box = rbox(x, y, -26, -16, 24, 27, 6)
    front = rbox(x, y, -26, 9, 24, 30, 6)
    toon(t, win, [(lid, rc("red", 0.66)), (lidt, rc("wall", 0.72)), (box, rc("wall", 0.95)), (front, rc("red", np.clip(0.72 - 0.012 * x, 0, 1)))], (9, 11))
    P = lambda d, q, a=1.0: t.paint(win, aa(d) * a, q, cover=True)                          # noqa: E731
    band = np.maximum(np.abs(y - 17) - 1.6, front + 1)
    P(band, rc("wall", 1.0))
    inn = rbox(x, y, -21, -12, 19, 9.5, 4)
    P(inn - 1.2, rc("wall", 0.32))
    P(inn, rc("sea", 0.30))
    n = S.cells(X, Y, 7.0, 83)
    ice = rc("sea", np.clip(1.05 - 0.75 * n[0] + 0.2 * (n[1] - n[0]), 0, 1))
    ice = np.where((n[1] - n[0] < 0.12)[..., None], rc("sea", 0.55), ice)
    P(np.maximum(inn + 1, -y - 9), ice)
    for bx, by, an, rp, cap in ((-14, -1, -16, "green", "yellow"), (-5.5, -3, 6, "wood", "red"), (12, -2, 24, "green", "yellow")):
        u, v = turned(x, y, (bx, by), an)
        b = np.minimum(rbox(u, v, -3.6, -4, 3.6, 9, 2), rbox(u, v, -1.5, -12, 1.5, -3, 0.8))
        b = np.maximum(b, y - 8.5)
        P(b - 0.9, INK)
        P(b, rc(rp, np.clip(0.52 - 0.12 * u, 0, 1)))
        P(np.maximum(np.abs(u + 1.6) - 0.6, np.maximum(b + 0.8, 0 * u - 9)), rc("wall", 1.0))
        P(rbox(u, v, -2.1, -13.5, 2.1, -10.6, 0.6), rc(cap, 0.8))
    P(rbox(x, y, -9, 20.2, 7, 28.0, 2) - 0.8, INK)
    P(rbox(x, y, -9, 20.2, 7, 28.0, 2), rc("wall", 1.0))
    for hx in (-16, 14):
        P(rbox(x, y, hx - 2.6, 6, hx + 2.6, 13.5, 1.2) - 0.7, INK)
        P(rbox(x, y, hx - 2.6, 6, hx + 2.6, 13.5, 1.2), rc("brass", 0.95))
    t.stamp(int(cx - 5.5), int(cy / A + 17.6), E.text_mask("ICE"), rc("red", 0.45), cover=True)
    # the gull who has seen the lunch


def gull(t, c):
    cx, cy = c[0], c[1] * A
    win = E.mwin(cx - 24, c[1] - 24, cx + 26, c[1] + 24)
    x, y = E.XM[win] - cx, E.YM[win] - cy
    tail = E.sd_poly(x, y, [(-10, 6), (-21, 11), (-19, 15), (-8, 12)])
    body = ell(*turned(x, y, (-3, 5), -20), (0, 0), 13, 9)
    wing = np.maximum(ell(*turned(x, y, (-6, 5), -16), (0, 0), 13, 6.4), -99)
    neck = taper(x, y, (4, 1), (7, -9), 6.5, 5.2)
    head = np.hypot(x - 7.5, y + 11) - 6.6
    beak = E.sd_poly(x, y, [(12.5, -13), (23, -9.0), (21.5, -6.6), (12.5, -7.6)]) - 0.5
    legs = np.minimum(E.sd_seg(x, y, (-3, 12), (-3, 19)), E.sd_seg(x, y, (3, 12), (3.5, 19))) - 1.0
    feet = np.minimum(E.sd_seg(x, y, (-4, 19), (1, 19.5)), E.sd_seg(x, y, (2.5, 19), (7.5, 19.5))) - 1.0
    wt = rc("wall", 1.0)
    toon(t, win, [(legs, rc("fin", 0.7)), (feet, rc("fin", 0.7)), (tail, rc("wall", 0.2)), (neck, wt), (body, wt), (head, wt), (wing, rc("wall", 0.55)), (beak, rc("yellow", 0.6))], (7, 9))
    P = lambda d, q: t.paint(win, aa(d), q, cover=True)                                     # noqa: E731
    P(np.hypot(x - 9.6, y + 12.4) - 2.5, rc("yellow", 1.0))
    P(np.hypot(x - 10.4, y + 12.0) - 1.3, INK)
    P(np.maximum(np.abs(y + 15.2 - 0.32 * (x - 9)) - 0.8, np.abs(x - 9.8) - 3.6), INK)
    P(np.hypot(x - 21.0, y + 7.8) - 0.9, rc("red", 0.7))
    P(np.maximum(wing + 1.5, 4.0 - (y - 0.25 * x)), rc("wall", 0.36))


def gramophone(t):
    """Wound up and playing. The horn swallows a ball, turns it round once in the case, and blows it out."""
    cx, cy = 236.0, 344 * A
    win = E.mwin(176, 270, 282, 392)
    X, Y = E.XM[win], E.YM[win]
    x, y = turned(X, Y, (cx, cy), 7)
    P = lambda d, q, a=1.0: t.paint(win, aa(d) * a, q, cover=True)                          # noqa: E731
    case = rbox(x, y, -23, -20, 21, 20, 3.5)
    front = rbox(x, y, -23, 15, 21, 27, 3)
    crank = np.minimum(E.sd_seg(x, y, (-22, 21), (-31, 21)), E.sd_seg(x, y, (-31, 21), (-31, 28))) - 1.5
    toon(t, win, [(crank, rc("brass", 0.8)), (E.sd_seg(x, y, (-31, 28), (-31, 32)) - 2.6, rc("red", 0.6)),
                  (case, rc("wood", np.clip(0.42 + 0.3 * (S.noise(x / 6, y, 1.8, 91) - 0.5), 0, 1))), (front, rc("wood", 0.26))], (10, 12))
    P(rbox(x, y, -19.5, -16.5, 17.5, 14.5, 2), rc("red", 0.22))
    q = np.hypot(x + 1, y + 1)
    P(q - 14.8, (0.05, 0.03, 0.04))
    P(q - 4.4, rc("red", 0.8))
    P(q - 1.1, rc("wall", 1.0))
    wl = E.wwin(176, 270, 282, 392)
    xw, yw = turned(E.XW[wl], E.YW[wl], (cx, cy), 7)
    qw, th = np.hypot(xw + 1, yw + 1), np.arctan2(yw + 1, xw + 1)
    i = t.run("record", 4, [[K.lerp((26, 18, 26), (150, 140, 150), max(0, 1 - ((k - f / 2) % 4) / 1.4)) for k in range(4)] for f in range(8)], 90)
    m = (qw < 13.6) & (qw > 5.2) & (np.mod(np.floor(qw), 3) < 2)
    t.reclab = (wl, m, i + (np.floor(th / TAU * 8 + 0.35 * np.sin(qw)).astype(int) % 4))
    P(rbox(x, y, -10, 18.2, 8, 24, 1.5), rc("brass", 0.9))
    P(np.minimum(np.abs(x + 1) - 0.6, 9) + 0 * y + 99 * (np.abs(y - 21) > 2.2), rc("brass", 0.1))
    # the horn comes over the case, its mouth to the ball
    neck = [(12, -12), (17, -28), (6, -40), (-8, -42)]
    q, s = E.pline_st(x, y, neck)
    nd = q - (2.0 + 0.10 * s)
    hx, hy = -21.0, -40.0
    u, v = turned(x, y, (hx, hy), 14)
    th = np.arctan2(v * 1.05, u)
    r = np.hypot(u, v * 1.05)
    pet = 1.6 * np.abs(np.cos(th * 5.0))
    bell = r - (20.5 + pet)
    toon(t, win, [(nd, rc("brass", np.clip(0.62 + 0.02 * s, 0, 1))), (bell, rc("brass", np.clip(0.62 - 0.03 * u - 0.016 * v, 0.1, 1)))], (9, 12))
    P(r - (17.8 + pet), rc("red", 0.30))
    fl = np.clip(0.30 + 0.030 * u + 0.036 * v + 0.42 * (r / 19) ** 2 - 0.30 * (np.abs(np.sin(th * 5.0)) < 0.16), 0, 1)
    P(r - (16.8 + pet), rc("red", fl))
    P(r - 7.6, rc("red", 0.02))
    P(r - 6.2, (0.05, 0.01, 0.03))
    P(np.maximum(np.abs(r - 19.6 - pet) - 0.6, u + v), rc("yellow", 1.0))


def radio(t):
    """Display 2: a portable, let into the deck and lashed: a ball rolls over it as over any display."""
    win = E.mwin(66, 376, 254, 480)
    X, Y = E.XM[win], E.YM[win]
    y0 = 392
    hand = np.abs(rbox(X, Y, 116, 382 * A, 204, 404 * A, 7)) - 2.2
    body = rbox(X, Y, 80, y0 * A, 240, 463 * A, 9)
    toon(t, win, [(hand, rc("brass", 0.8)), (body, rc("sea", np.clip(0.66 + 0.10 * (Y < 398 * A) - 0.0012 * (X - 160), 0, 1)))], (3, 4))
    P = lambda d, q, a=1.0: t.paint(win, aa(d) * a, q, cover=True)                          # noqa: E731
    P(np.abs(rbox(X, Y, 83.5, (y0 + 3) * A, 236.5, 460 * A, 6)) - 0.7, rc("wall", 1.0))
    P(rbox(X, Y, 91.5, 398.6 * A, 228.5, 453.6 * A, 4) - 0.8, INK)
    P(rbox(X, Y, 91.5, 398.6 * A, 228.5, 453.6 * A, 4), rc("wall", 0.72))
    P(E.sd_box(X, Y, 94.6, 401 * A, 225.4, 451.0 * A), (0.03, 0.02, 0.01))
    # the tuning strip under the glass
    P(rbox(X, Y, 118, 455.0 * A, 202, 460 * A, 2), rc("fur", 1.0))
    P(np.maximum(np.abs(np.mod(X - 122, 6) - 3) - 0.6, np.abs(Y - 457.0 * A) - 1.5 + 99 * ((X < 122) | (X > 198))), INK)
    P(np.maximum(np.abs(X - 171) - 0.8, np.abs(Y - 457.5 * A) - 3), rc("red", 0.8))
    for kx in (105, 215):
        for r, c in ((5.4, INK), (4.6, rc("wall", 0.85)), (2.2, rc("wall", 0.4))):
            P(np.hypot(X - kx, Y - 457.4 * A) - r, c)
    t.zone = "low"                                                     # the glow behind the dial keeps time with the tune
    wl = E.wwin(122, 454, 200, 462)
    i = t.run("dial", 8, [[K.lerp((255, 214, 120), (255, 90, 50), 1.0 if k < 3.5 + 3.2 * math.sin(TAU * f / 12) + 1.2 * math.sin(TAU * f / 4) else 0.0) for k in range(8)] for f in range(12)], 110)
    x = E.XW[wl] - 122
    t.label(wl, (np.abs(E.YW[wl] - 457.5 * A) < 2.0) & (np.mod(x, 9.5) < 7.5), i + np.clip(x / 9.5, 0, 7).astype(int))
    t.zone = None
    for sx in (74, 246):                                               # lashings
        for yy in (410, 444):
            r = taper(X, Y, (sx, yy * A), (86 if sx < 160 else 234, (yy - 2) * A), 1.6, 1.6)
            P(r - 0.9, INK)
            P(r, rc("fur", np.clip(0.8 + 0.4 * np.sin((X + Y) * 2.2), 0, 1)))
        for yy in (410, 444):
            cl = rbox(X, Y, sx - 3.2, yy * A - 5, sx + 3.2, yy * A + 5, 1.6)
            P(cl - 0.9, INK)
            P(cl, rc("brass", 0.85))


def emblem(t):
    """An inlay of other woods: sun, wave, and the board's name."""
    cx, cy = 160, 500 * A
    win = E.mwin(cx - 34, 470, cx + 34, 530)
    X, Y = E.XM[win], E.YM[win]
    x, y = X - cx, Y - cy
    r = np.hypot(x, y)
    P = lambda d, q, a=1.0: t.paint(win, aa(d) * a, q)                                      # noqa: E731
    P(r - 30, rc("inlay", 0.02))
    P(r - 28.6, rc("inlay", 1.0))
    P(r - 27.2, rc("inlay", 0.02))
    th = np.arctan2(y - 2, x - 5)
    ray = np.mod(th / TAU * 22, 1) < 0.5
    P(r - 26.2, np.where(ray[..., None], rc("inlay", 0.95), rc("inlay", 0.68)))
    P(np.maximum(np.hypot(x - 5, y - 2) - 11.4, r - 26.2), rc("red", 0.40))
    P(np.maximum(np.hypot(x - 5, y - 2) - 10.2, r - 26.2), rc("red", 0.72))
    t.zone = "low"
    wl = E.wwin(cx - 34, 470, cx + 34, 530)
    xw, yw = E.XW[wl] - cx, E.YW[wl] - cy
    rw = np.hypot(xw, yw)
    i = t.run("rays", 4, [[K.lerp((196, 134, 70), (255, 228, 168), bump(k / 4, f / 8, 0.22)) for k in range(4)] for f in range(8)], 160)
    a = np.arctan2(yw - 2, xw - 5) / TAU * 11
    sea = 6 + 4.2 * np.sin(xw / 6.5) - yw
    t.label(wl, (rw < 25.8) & (sea > 1.8) & (np.hypot(xw + 13, yw - 1) > 14.6) & (np.hypot(xw - 5, yw - 2) > 11.8), i + (np.floor(a * 4).astype(int) % 4))
    i = t.run("inlay", 12, [[K.lerp(((24, 122, 158), (14, 66, 112))[j], ((214, 250, 244), (60, 164, 190))[j], bump(k / 6, f / 12, 0.16)) for k in range(6) for j in range(2)] for f in range(12)], 110)
    for off, j in ((0, 0), (7, 1)):
        w = 6 + off + 4.2 * np.sin(xw / 6.5 + (off > 0) * 1.7) - yw
        nx = 6 + 7 + off + 4.2 * np.sin(xw / 6.5 + (1.7 if off == 0 else 3.4)) - yw
        t.label(wl, (rw < 25.8) & (w < -0.4) & (nx > 1.4), i + (np.floor(xw / 30 * 6 + yw / 9).astype(int) % 6) * 2 + j)
    t.zone = None
    for k, (off, rp, v) in enumerate(((0, "sea", 0.55), (7, "sea", 0.30), (14, "sea", 0.12))):
        w = 6 + off + 4.2 * np.sin(x / 6.5 + k * 1.7) - y
        P(np.maximum(w - 1.2, r - 26.2), rc("inlay", 1.0))
        P(np.maximum(w, r - 26.2), rc(rp, v))
    # the one that is about to break
    curl = np.maximum(ell(x, y, (-13, 1), 13, 13), -ell(x, y, (-6.5, 1.0), 9.0, 9.5))
    curl = np.maximum(np.maximum(curl, r - 26.2), y - 9)
    P(curl - 1.0, rc("inlay", 1.0))
    P(curl, rc("sea", 0.45))


def lettering(t):
    """A ribbon let in across the stringer, so that the name can be read."""
    win = E.mwin(112, 526, 208, 562)
    X, Y = E.XM[win], E.YM[win]
    d = rbox(X, Y, 129, 533.5 * A, 191, 556.5 * A, 2)
    for sg in (-1, 1):
        e = E.sd_poly(X, Y, [(160 + sg * 26, 537 * A), (160 + sg * 39, 537 * A), (160 + sg * 34.5, 547.5 * A), (160 + sg * 39, 558 * A), (160 + sg * 26, 558 * A)])
        t.paint(win, aa(e - 1.0), rc("inlay", 0.0))
        t.paint(win, aa(e), rc("red", 0.42))
    t.paint(win, aa(d - 1.1), rc("inlay", 0.0))
    t.paint(win, aa(d), rc("fur", 1.0))
    s = "LONGBOARD"
    m = E.scale_mask(E.text_mask(s, E.F5), 1, 1)
    x = 160 - m.shape[1] // 2
    y = 537
    t.stamp(x, y, m, rc("red", 0.45))
    m = E.text_mask("9 FOOT 6", E.F5)
    t.stamp(160 - m.shape[1] // 2, y + 10, m, rc("inlay", 0.10))


def paw(x, y, c, ang, s=1.0):
    u, v = turned(x, y, c, ang, s)
    d = ell(u, v, (0, 2.2), 4.4, 3.6)
    for px, py, r in ((-5.0, -1.6, 1.9), (-1.9, -4.4, 2.1), (1.9, -4.4, 2.1), (5.0, -1.6, 1.9)):
        d = np.minimum(d, np.hypot(u - px, v - py) - r)
    return d * s


PAWS = [(108, 484, -30), (96, 506, -20), (106, 528, -12), (212, 484, 30), (224, 506, 20), (214, 528, 12)]


def lamps(t):
    """Wet paw prints, going to the rail he comes in by: a fetch lights one."""
    t.zone = "low"
    i = t.lamprun("paws", 6, (176, 250, 240), (104, 60, 42), [[1.0 if (k % 3) in (f % 5, f % 5 - 1) and f % 5 < 4 else 0.0 for k in range(6)] for f in range(5)], 180)
    for k, (x, y, a) in enumerate(PAWS):
        win, wl = E.mwin(x - 12, y - 12, x + 12, y + 12), E.wwin(x - 12, y - 12, x + 12, y + 12)
        t.paint(win, aa(paw(E.XM[win], E.YM[win], (x, y * A), a, 1.25) - 1.1), rc("inlay", 0.05))
        t.label(wl, paw(E.XW[wl], E.YW[wl], (x, y * A), a, 1.25) < 0.1, i + k)
    t.zone = None


def rope(t, pts, r=2.0):
    P0 = [E.T(p) for p in pts]
    win = E.bwin(pts, 14)
    X, Y = E.XM[win], E.YM[win]
    q, s = E.pline_st(X, Y, P0)
    side = np.where((X - P0[0][0]) > 0, 1, 1)
    v = 0.62 + 0.36 * np.sin(TAU * (s / 4.4 + 0.3 * (X - Y) / 6 * side))
    toon(t, win, [(q - r, rc("fur", np.clip(v, 0, 1)))], (4, 5))


def cleat(t, c, ang):
    win = E.bwin([c], 14)
    x, y = turned(E.XM[win], E.YM[win], E.T(c), ang)
    horn = np.minimum(taper(x, y, (0, 0), (0, -9), 3.0, 1.8), taper(x, y, (0, 0), (0, 9), 3.0, 1.8))
    base = rbox(x, y, -4, -4, 4, 4, 2)
    toon(t, win, [(base, rc("wall", 0.5)), (horn, rc("wall", 0.8))], (4, 5))


def leash(t):
    """From the tail to the duck, loose on the water."""
    pts = [(205, 604), (214, 611), (226, 606), (236, 612), (246, 614)]
    P0 = E.fillet([E.T(p) for p in pts], 9)[0]
    win = E.bwin(pts, 8)
    X, Y = E.XM[win], E.YM[win]
    q, s = E.pline_st(X, Y, P0)
    t.paint(win, aa(q - 2.0), INK, cover=True)
    t.paint(win, aa(q - 1.2), rc("fin", np.where(np.mod(s, 6) < 3, 0.95, 0.55)), cover=True)


def strap(t):
    """What holds the fins: a broad band over the tail, buckled down each side."""
    win = E.mwin(82, 566, 238, 612)
    X, Y = E.XM[win], E.YM[win]
    yc = 586 * A
    d = np.maximum(np.abs(Y - yc) - 6.2, t.board[win] + 1.5)
    n = 0.45 + 0.14 * (np.mod(X + Y, 3) < 1.0) + 0.02 * (yc - Y)
    toon(t, win, [(d, rc("neo", np.clip(n, 0, 1)))], (2, 4), cover=False)
    P = lambda q, c: t.paint(win, aa(q), c)                                                 # noqa: E731
    for o in (-4.6, 4.6):
        P(np.maximum(np.maximum(np.abs(Y - yc - o) - 0.5, d + 0.5), np.mod(X, 4) - 2.4), rc("fin", 0.7))
    P(np.abs(rbox(X, Y, 152, yc - 8.5, 168, yc + 8.5, 2)) - 1.5, INK)
    P(np.abs(rbox(X, Y, 152, yc - 8.5, 168, yc + 8.5, 2)) - 0.9, rc("brass", 0.95))
    P(rbox(X, Y, 158.6, yc - 7, 161.0, yc + 7, 1), rc("wall", 0.9))


# ================================================================== Biscuit ==
SPOT = 0.16                                                             # his ears, and the patch over one eye


def under(rgb, k=0.42):
    """Seen through water."""
    return np.asarray(rgb) * (1 - k) + np.array((0.04, 0.40, 0.56), np.float32) * k


def foamy(X, Y, m, seed=5, cell=5.0, cut=0.5):
    """(rgb, alpha): lace where the soft mask m says."""
    lc = S.lace(X, Y, cell, seed, 0.7)
    a = (lc * 0.7 + m > 0.95) & (m > 0.02)
    rgb = np.where((m + 0.4 * lc > 0.95)[..., None], rc("wall", 1.0), rc("sea", 1.0))
    return rgb, a.astype(np.float32)


def over(a, b):
    """b over a, both (rgb, alpha)."""
    k = np.clip(b[1], 0, 1)[..., None]
    return a[0] * (1 - k) + b[0] * k, np.maximum(a[1], b[1])


def dog_top(X, Y, c, ang=0, turn=0, step=0, ears="out", look=(0, -1), mouth=0.0, wag=1, wake=1.0, s=1.0, lids=0.0, reach=False, brow=0):
    """Biscuit swimming, from above and a little behind. c: his shoulders (world x, line). ang: the way he goes, 0 up the
    table, + clockwise. turn: his head on his neck. step 0 or 1: which fins are forward."""
    c = E.T(c)
    x, y = turned(X, Y, c, ang, s)
    H = lambda p: rot(p, turn, (0, -10))                                                    # noqa: E731
    hx, hy = turned(x, y, (0, -10), turn)
    hy = hy - 10 + 0.0                                                  # the head's own frame, its origin still the shoulders
    # what he leaves behind him
    r = np.zeros(X.shape, np.float32)
    for sg in (-1, 1):
        q, l_ = E.pline_st(x, y, [(sg * 9, -22), (sg * 17, 4), (sg * 25, 40), (sg * 30, 66)])
        r = np.maximum(r, np.clip(1.15 - q / (2.5 + 0.055 * l_), 0, 1) * np.clip(1.2 - l_ / 95, 0, 1))
    r = np.maximum(r, np.clip(1 - np.abs(ell(x, y, (0, 12), 16, 30)) / 3.5, 0, 1) * 0.8)
    r = np.maximum(r, np.clip(1.1 - np.abs(x) / 9, 0, 1) * (y > 38) * np.clip(1.4 - (y - 30) / 36, 0, 1))
    out = foamy(X, Y, r * wake, 5)
    f = 1 if step else -1
    P = []
    # hind legs, under water
    for sg in (-1, 1):
        k = sg * f
        hip, foot = (sg * 9, 26), (sg * 14, 37 + 4 * k)
        end = (sg * (20 - 2 * k), 61 + 6 * k)
        P.append((taper(x, y, hip, foot, 5.5, 3.6), under(rc("fur", 0.45), 0.35)))
        d, col = fin_shape(x, y, foot, end, 4.4, 10.5)
        P.append((d, under(col, 0.10)))
    # tail: a plume, always going
    tp = [(0, 32), (wag * 4, 41), (wag * 12, 48), (wag * 18, 45)]
    q, l_ = E.pline_st(x, y, tp)
    td = q - np.interp(l_, [0, 8, 20, 30], [3.0, 5.4, 5.6, 1.5]) - 1.4 * (S.noise(x, y, 2.6, 7) - 0.5) * 2
    P.append((td, furry(x, y, 0.72 + 0.008 * l_, 8, -50 * wag)))
    # front legs
    for sg in (-1, 1):
        k = -sg * f
        sh = (sg * 11, -4)
        if reach:
            paw_, end = (sg * 15, -22), (sg * 19, -44)
        else:
            paw_ = (sg * (19 + 1.0 * k), -11 - 7 * k)
            end = (sg * 31, -41)
            if k < 0:
                paw_, end = (sg * 20, 3), (sg * 29, 25)
        P.append((taper(x, y, sh, paw_, 6.0, 4.2), furry(x, y, 0.50, 9)))
        P.append(fin_shape(x, y, paw_, end, 5.0, 11.5))
    body = np.minimum(np.minimum(ell(x, y, (0, 4), 16.5, 15), ell(x, y, (0, 27), 13.5, 11.5)), taper(x, y, (0, 6), (0, 26), 14, 11.5))
    body = shag(x, y, body, (0, 14), 26, 2.6, 3)
    coat = furry(x, y, 0.70 - 0.010 * x - 0.10 * (np.abs(x) < 1.6), 11, 0, 0.55)
    sad = ell(x, y, (3.5, 17), 9.5, 12) + 3.0 * (S.noise(x, y, 4, 13) - 0.5)
    coat = np.where((sad < 0)[..., None], furry(x, y, 0.26, 25, 0, 0.45), coat)
    wet = body + 2.2 + 2.6 * (S.noise(x, y, 5, 14) - 0.5)               # below here he is in the water
    coat = np.where((wet > 0)[..., None], coat * np.array((0.62, 0.66, 0.74), np.float32), coat)
    P.append((body, coat))
    # neck, and the bandana knotted on it
    P.append((shag(x, y, taper(x, y, (0, -6), H((0, -20)), 11, 10.5), (0, -13), 18, 1.6, 5), furry(x, y, 0.66, 12)))
    ban = np.maximum(np.abs(np.hypot(x, (y + 24)) - 16.5) - 3.0, -(y + 14))
    P.append((np.minimum(np.maximum(ban, np.abs(x) - 12.5), E.sd_poly(x, y, [(-8, -8.5), (8, -8.5), (0, 5)]) - 0.8), rc("red", 0.70 - 0.010 * x)))
    rgb, al = S.ink(P, X, Y, 1.25 * s, INK)
    out = over(out, (rgb, al))
    dots = (np.hypot(np.mod(x + 2.5, 5) - 2.5, np.mod(y + 0.5, 5) - 2.5) < 1.0) & (P[-1][0] < -1.2)
    out = (np.where(dots[..., None], rc("wall", 1.0), out[0]), out[1])
    return over(out, dog_head(X, Y, hx, hy, ears, look, mouth, lids, s, brow))


def dog_head(X, Y, x, y, ears, look, mouth, lids, s=1.0, brow=0):
    """From above: a broad flat head, a blunt whiskery muzzle ahead of it, a nose at the end. y: 0 at the shoulders, -24 his poll."""
    P = []
    for sg in (-1, 1):
        a = (sg * 10.5, -27)
        if ears == "back":
            m, e, w = (sg * 17.5, -20), (sg * 17.5, -3), (5.0, 6.0)
        elif ears == "up":
            m, e, w = (sg * 20, -34), (sg * 29, -32), (4.8, 6.0)
        else:
            m, e, w = (sg * 19.5, -28), (sg * 23, -15), (5.0, 6.8)
        d = np.minimum(taper(x, y, a, m, 4.4, w[0]), taper(x, y, m, e, w[0], w[1]))
        P.append((shag(x, y, d, e, 12, 1.5, 21 + sg), furry(x, y, SPOT, 22, 0, 0.35)))
    if mouth:
        P.append((ell(x, y, (0, -44), 8.6, 7.5), rc("red", 0.08)))
        P.append((taper(x, y, (3, -44), (8.5, -52 - 2 * mouth), 3.4, 3.8), rc("pink", np.where(np.abs(x - 3 + 0.6 * (y + 44)) < 0.7, 0.2, 0.95))))
    skull = shag(x, y, ell(x, y, (0, -25.5), 15.6, 13.4), (0, -24), 22, 1.6, 24)
    patch = np.where((ell(x, y, (9.0, -28), 7.6, 8.5) < 0)[..., None], furry(x, y, 0.30, 25), furry(x, y, 0.86 - 0.006 * x, 26, 0, 0.30))
    P.append((skull, patch))
    jowl = np.minimum(ell(x, y, (-4.8, -39.5), 6.4, 6.0), ell(x, y, (4.8, -39.5), 6.4, 6.0))
    jowl = np.minimum(jowl, taper(x, y, (0, -34), (0, -41.5), 7.6, 5.0))
    P.append((shag(x, y, jowl, (0, -38), 16, 0.9, 28), furry(x, y, 0.99, 27, 0, 0.16)))
    nose = ell(x, y, (0, -45.6), 5.0, 3.6)
    P.append((nose, (0.10, 0.06, 0.08)))
    rgb, al = S.ink(P, X, Y, 1.2 * s, INK)

    def put(d, c, k=1.0):
        a = aa(d * s)[..., None] * k
        return rgb * (1 - a) + np.asarray(c, np.float32) * a
    rgb = put(ell(x, y, (-1.5, -46.8), 1.6, 0.9), (1, 1, 1))
    rgb = put(np.maximum(np.abs(x) - 0.6, np.abs(y + 39.6) - 2.6), rc("fur", 0.25))
    for wx, wy in ((-7.6, -40.5), (-6.6, -37.4), (7.6, -40.5), (6.6, -37.4)):
        rgb = put(np.hypot(x - wx, y - wy) - 0.65, rc("fur", 0.2))
    for sg in (-1, 1):
        ex, ey = sg * 7.0, -29.6
        rgb = put(ell(x, y, (ex, ey), 5.2, 5.4), INK)
        rgb = put(ell(x, y, (ex, ey), 4.3, 4.5), (1, 1, 1))
        rgb = put(np.hypot(x - ex - look[0] * 1.6, y - ey - look[1] * 1.6) - 2.8, (0.13, 0.06, 0.04))
        rgb = put(np.hypot(x - ex - look[0] * 1.6 + 1.0, y - ey - look[1] * 1.6 + 1.0) - 0.95, (1, 1, 1))
        if brow:                                                       # he means it
            rgb = put(np.maximum(ell(x, y, (ex, ey), 5.2, 5.4), -(y - ey) + 1.6 + 0.35 * sg * (x - ex)), rc("fur", 0.72 if sg < 0 else 0.25))
        br = taper(x, y, (ex - sg * 2.6, ey + (4.2 if brow else 7.8)), (ex + sg * 3.4, ey + (6.4 if brow else 6.0)), 1.9, 1.3)
        rgb = put(br, rc("fur", 0.36) if sg < 0 else rc("fur", 0.9))
    return rgb, al


def dog_face(X, Y, c, mood="grin", s=1.0, tip=0, step=0):
    """Biscuit looking up at us, treading water or sitting. moods: grin, tired, bliss."""
    c = E.T(c)
    x, y = turned(X, Y, c, tip, s)
    f = 1 if step else -1
    P, out = [], (np.zeros(X.shape + (3,), np.float32), np.zeros(X.shape, np.float32))
    sit = mood == "bliss"
    if mood == "grin":
        r = np.clip(1.1 - np.abs(ell(x, y, (0, 20), 28, 20)) / 5, 0, 1)
        r = np.maximum(r, np.clip(1 - np.abs(ell(x, y, (0, 24), 37, 28)) / 3, 0, 1) * 0.55)
        out = foamy(X, Y, r, 6)
    if mood == "grin":                                                 # up on end in the water, all four going
        for sg in (-1, 1):
            k = sg * f
            P.append(fin_shape(x, y, (sg * 8, 40), (sg * (16 + 2 * k), 66 + 3 * k), 4.6, 11))
        P[-1] = (P[-1][0], under(P[-1][1], 0.22))
        P[-2] = (P[-2][0], under(P[-2][1], 0.22))
        P.append((shag(x, y, ell(x, y, (0, 27), 14.5, 17), (0, 27), 26, 2.0, 31), under(furry(x, y, 0.72, 32), 0.12)))
        for sg in (-1, 1):
            k = sg * f
            pw, e = (sg * 25, 17 - 3 * k), (sg * (41 + k), -3 - 8 * k)
            P.append((taper(x, y, (sg * 11, 17), pw, 6.0, 4.4), furry(x, y, 0.74, 33)))
            P.append(fin_shape(x, y, pw, e, 5.2, 12))
        P.append((np.maximum(ell(x, y, (0, 11), 17, 9), 6 - y), rc("red", 0.70 - 0.008 * x)))
        P.append((E.sd_poly(x, y, [(-11, 16), (11, 16), (-2, 31)]) - 1, rc("red", 0.66 - 0.008 * x)))
    if mood == "race":                                                 # flat out, coming down the side toward us
        r = np.zeros(X.shape, np.float32)
        for sg in (-1, 1):
            q, l_ = E.pline_st(x, y, [(sg * 16, 16), (sg * 25, -8), (sg * 33, -50)])
            r = np.maximum(r, np.clip(1.25 - q / (3.0 + 0.06 * l_), 0, 1) * np.clip(1.3 - l_ / 75, 0, 1))
        r = np.maximum(r, np.clip(1.2 - np.abs(x) / 11, 0, 1) * (y < -30) * np.clip(1.5 + (y + 28) / 30, 0, 1))
        out = foamy(X, Y, r, 6, 4.5)
        q, l_ = E.pline_st(x, y, [(0, -30), (4 * f, -40), (13 * f, -45), (18 * f, -40)])
        P.append((q - np.interp(l_, [0, 8, 20, 28], [3.0, 5.4, 5.4, 1.5]) - 1.4 * (S.noise(x, y, 2.6, 7) - 0.5) * 2, furry(x, y, 0.72 + 0.008 * l_, 8)))
        for sg in (-1, 1):
            if sg == f:
                P.append(fin_shape(x, y, (sg * 11, -30), (sg * 24, -47), 4.6, 9.5))
        body = shag(x, y, taper(x, y, (0, -24), (0, -4), 12.5, 15.5), (0, -14), 24, 2.4, 31)
        P.append((body, np.where((ell(x, y, (3, -24), 8, 8) < 0)[..., None], furry(x, y, 0.26, 25), furry(x, y, 0.60, 32, 0, 0.5))))
        for sg in (-1, 1):
            pw, e = ((sg * 18, 15), (sg * 27, 41)) if sg == f else ((sg * 23, 0), (sg * 38, -18))
            P.append((taper(x, y, (sg * 12, 2), pw, 6.4, 5.0), furry(x, y, 0.55, 33)))
            P.append(fin_shape(x, y, pw, e, 5.2, 12))
        P.append((np.maximum(ell(x, y, (0, 11), 17.5, 9), 5 - y), rc("red", 0.70 - 0.008 * x)))
    if sit:
        q, l_ = E.pline_st(x, y, [(8, 44), (22, 46), (33, 38), (34, 27)])
        P.append((q - np.interp(l_, [0, 14, 30, 42], [3.0, 5.0, 6.6, 1.5]) - 1.6 * (S.noise(x, y, 2.6, 7) - 0.5) * 2, furry(x, y, 0.70 + 0.004 * l_, 8)))
        for sg in (-1, 1):
            P.append((ell(x, y, (sg * 13, 40), 9.5, 11), furry(x, y, 0.55, 34)))
            P.append(fin_shape(x, y, (sg * 17, 49), (sg * 40, 59), 5.0, 11.5))
        P.append((shag(x, y, ell(x, y, (0, 29), 15.5, 21), (0, 27), 28, 2.2, 31), furry(x, y, 0.86 - 0.10 * (np.abs(x) > 9), 32, 0, 0.5)))
        for sg in (-1, 1):
            P.append((taper(x, y, (sg * 8, 30), (sg * 8.5, 50), 5.2, 4.6), furry(x, y, 0.80, 33)))
            P.append(fin_shape(x, y, (sg * 8.5, 51), (sg * 14, 77), 5.0, 10.5))
        P.append((np.maximum(ell(x, y, (0, 12), 17, 9), 5 - y), rc("red", 0.70 - 0.008 * x)))
        P.append((E.sd_poly(x, y, [(-11, 17), (11, 17), (1, 31)]) - 1, rc("red", 0.66 - 0.008 * x)))
    if mood == "tired":                                                # chin on the rail, fins hung over it
        r = np.clip(1.1 - np.abs(ell(x, y, (-8, 6), 27, 22)) / 5, 0, 1)
        out = foamy(X, Y, r, 6)
        P.append((shag(x, y, ell(x, y, (-10, 12), 13, 16), (-10, 12), 22, 2, 31), under(furry(x, y, 0.6, 32), 0.45)))
        for sg in (-1, 1):
            P.append((taper(x, y, (sg * 10, -8), (sg * 20, 4), 6, 5), furry(x, y, 0.6, 33)))
            P.append(fin_shape(x, y, (sg * 20, 5), (sg * 27, 31), 5.2, 11.5))
    # ears
    for sg in (-1, 1):
        a = (sg * 12, -9)
        if mood == "grin":
            m, e, w = (sg * 21, -13), (sg * 26, -1), (5.0, 6.6)
        elif mood == "race":
            m, e, w = (sg * 20, -18 - 2 * f * sg), (sg * 28, -30 - 3 * f * sg), (5.0, 6.2)
        elif sit:
            m, e, w = ((22, -15), (34, -13), (5.0, 6.0)) if sg > 0 else ((-20, -17), (-29, -22), (5.0, 5.4))
        else:
            m, e, w = (sg * 17.5, -2), (sg * 19.5, 11), (4.8, 6.0)
        d = np.minimum(taper(x, y, a, m, 4.6, w[0]), taper(x, y, m, e, w[0], w[1]))
        P.append((shag(x, y, d, e, 13, 1.6, 21 + sg), furry(x, y, SPOT, 22, 0, 0.36)))
    skull = shag(x, y, ell(x, y, (0, -2), 18, 15.5), (0, -2), 24, 1.7, 24)
    patch = np.where((ell(x, y, (9, -5), 8.5, 9) < 0)[..., None], furry(x, y, 0.30, 25), furry(x, y, 0.88 - 0.006 * x, 26, 0, 0.28))
    P.append((skull, patch))
    # an open, laughing mouth under a big soft muzzle
    if mood != "tired":
        P.append((np.maximum(ell(x, y, (0, 9), 9.8, 11.5), 6 - y), rc("red", 0.06)))
        k = 1.15 if mood == "race" else 0.27                            # it streams out to one side at speed
        tg = taper(x, y, (1.5, 13), (1.5 + k * 10, 23 if k < 1 else 21), 4.0, 4.6)
        P.append((tg, rc("pink", np.where(np.abs(x - 1.5 - k * (y - 13)) < 0.7 + 0.4 * (k > 1), 0.2, 0.95))))
    else:
        P.append((taper(x, y, (2, 13), (5, 27), 3.6, 4.2), rc("pink", np.where(np.abs(x - 2 - 0.21 * (y - 13)) < 0.7, 0.2, 0.95))))
    muz = np.minimum(ell(x, y, (-5.2, 6.5), 7.2, 6.2), ell(x, y, (5.2, 6.5), 7.2, 6.2))
    P.append((np.minimum(muz, ell(x, y, (0, 3), 6, 7)), furry(x, y, 1.0, 27, 0, 0.12)))
    P.append((ell(x, y, (0, 1.6), 4.8, 3.5), (0.10, 0.06, 0.08)))
    rgb, al = S.ink(P, X, Y, 1.25 * s, INK)

    def put(d, q, k=1.0):
        a = aa(d * s)[..., None] * k
        return rgb * (1 - a) + np.asarray(q, np.float32) * a
    rgb = put(ell(x, y, (-1.4, 0.4), 1.5, 0.9), (1, 1, 1))
    rgb = put(np.maximum(np.abs(x) - 0.6, np.abs(y - 7.6) - 3.0), INK)
    for wx, wy in ((-8, 7), (-5.5, 9), (8, 7), (5.5, 9)):
        rgb = put(np.hypot(x - wx, y - wy) - 0.65, rc("fur", 0.2))
    for sg in (-1, 1):
        ex, ey = sg * 7.6, -5.4
        if sit:                                                        # ^ ^
            q = np.minimum(E.sd_seg(x, y, (ex - 4, ey + 1.6), (ex, ey - 2.4)), E.sd_seg(x, y, (ex, ey - 2.4), (ex + 4, ey + 1.6))) - 1.15
            rgb = put(q, INK)
        else:
            rgb = put(ell(x, y, (ex, ey), 4.9, 5.4), INK)
            rgb = put(ell(x, y, (ex, ey), 4.0, 4.5), (1, 1, 1))
            up = {"tired": 0, "race": 1.2}.get(mood, -0.8)
            rgb = put(np.hypot(x - ex + sg * 0.6, y - ey - 0.4 - up) - 3.0, (0.16, 0.07, 0.04))
            rgb = put(np.hypot(x - ex + sg * 0.6 + 1.1, y - ey + 0.9 - up) - 1.1, (1, 1, 1))
            if mood == "tired":
                rgb = put(np.maximum(ell(x, y, (ex, ey), 4.9, 5.4), y - ey + 0.5 - 0.42 * sg * (x - ex)), rc("fur", 0.55 if sg < 0 else 0.25))
                rgb = put(np.maximum(np.abs(y - ey + 0.3 - 0.42 * sg * (x - ex)) - 0.7, np.abs(x - ex) - 4.6), INK)
        if mood == "race":                                             # he means it
            rgb = put(np.maximum(ell(x, y, (ex, ey), 4.9, 5.4), y - ey + 2.2 + 0.40 * sg * (x - ex)), rc("fur", 0.75 if sg < 0 else 0.25))
        b0, b1 = ((ex - sg * 3.6, ey - 3.6), (ex + sg * 4.0, ey - 7.2)) if mood == "race" else \
            ((ex - sg * 3.0, ey - 7.8), (ex + sg * 3.2, ey - 7.0)) if mood != "tired" else ((ex - sg * 3.4, ey - 10.0), (ex + sg * 3.8, ey - 5.6))
        rgb = put(taper(x, y, b0, b1, 1.7, 1.3), rc("fur", 1.0 if sg > 0 else 0.42))
    return over(out, (rgb, al))


# ================================================================== the others in the water ==
def grey(X, Y, c, ang=0, s=1.0):
    """The grey fin, and as much of what is under it as you would like to see."""
    c = E.T(c)
    x, y = turned(X, Y, c, ang, s)
    r = np.zeros(X.shape, np.float32)
    for sg in (-1, 1):
        q, l_ = E.pline_st(x, y, [(1, 8), (sg * 13, 22), (sg * 25, 58)])
        r = np.maximum(r, np.clip(1.2 - q / (1.8 + 0.12 * l_), 0, 1) * np.clip(1.15 - l_ / 50, 0, 1) * (0.15 + 1.2 * S.noise(x, y, 5, 3)))
    body = np.minimum(ell(x, y, (0, 4), 11.5, 40), E.sd_poly(x, y, [(0, 34), (13, 52), (1, 47), (-13, 52)]))
    body = np.minimum(body, np.minimum(E.sd_poly(x, y, [(8, -8), (25, 8), (9, 6)]), E.sd_poly(x, y, [(-8, -8), (-25, 8), (-9, 6)])))
    b = S.bayer((X.shape[0] // 2, X.shape[1] // 2))
    b = np.repeat(np.repeat(b, 2, 0), 2, 1)
    dark = (body < 0) & (b < np.where(body < -4, 0.85, 0.5))
    out = (np.broadcast_to(rc("sea", 0.14), X.shape + (3,)), dark.astype(np.float32))
    out = over(out, foamy(X, Y, r, 7, 4.5))
    # it stands up out of the water toward us, and leans
    fin = E.sd_poly(x, y, [(-11, 16), (-9.5, 4), (-4.5, -12), (3.0, -24), (10.5, -31), (12.0, -29.5), (8.6, -17), (8.2, -4), (11.0, 8), (14, 16)]) - 0.8
    v = np.clip(0.56 - 0.030 * x + 0.16 * (S.noise(x, y / 3, 2.5, 5) - 0.5) - 0.012 * (y + 5), 0.05, 1)
    v = np.where((np.abs(y - 1 + 0.5 * x) < 0.8) & (np.abs(x + 1) < 4), 0.15, v)
    rgb, al = S.ink([(fin, rc("wall", v))], X, Y, 1.3, (0.03, 0.06, 0.12))
    nick = E.sd_poly(x, y, [(14, -12), (6.0, -9), (14, -5)])
    al = np.where(nick < 0, 0, al)
    out = over(out, (rgb, al))
    f = np.clip(1.5 - np.abs(y - 17 - 0.012 * (x - 1) ** 2) / 3.6, 0, 1) * np.clip(1.8 - np.abs(x - 1) / 13, 0, 1) * (0.35 + 1.1 * S.noise(x, y, 4.5, 6))
    return over(out, foamy(X, Y, f, 8, 4))


def dolphin(X, Y, c, ang=0, up=0, s=1.0):
    c = E.T(c)
    x, y = turned(X, Y, c, ang, s)
    q, l_ = E.pline_st(x, y, [(3.5, -30), (4.5, -14), (1, 8), (-6 - 3 * up, 28)])
    body = q - np.interp(l_, [0, 5, 22, 38, 60], [3.0, 7.0, 10.0, 8.0, 2.4])
    beak = taper(x, y, (3, -30), (0.5, -41), 3.6, 2.0)
    fl = E.sd_poly(x, y, [(-6 - 3 * up, 25), (6 - 3 * up, 38 - 3 * up), (-7 - 3 * up, 33), (-20 - 3 * up, 36 + 3 * up)]) - 0.8
    pec = np.minimum(E.sd_poly(x, y, [(11, -16), (24, -5), (11, -6)]), E.sd_poly(x, y, [(-3, -15), (-16, -4), (-4, -5)])) - 0.6
    r = np.clip(1.1 - np.abs(body) / 4.5, 0, 1) * (y > -14)
    out = foamy(X, Y, np.clip(r, 0, 1), 9, 4.5)
    sheen = 0.50 - 0.030 * x + 0.26 * np.clip(1 - np.abs(x + 1.5 + 0.1 * np.abs(y)) / 2.2, 0, 1)
    col = rc("sea", np.clip(sheen + 0.10, 0.2, 0.92)) * 0.45 + rc("wall", np.clip(sheen + 0.20, 0, 1)) * 0.55
    dors = E.sd_poly(x, y, [(-1.6, -4), (1.4, -10), (6.0, 2), (0.4, 4)]) - 0.5
    rgb, al = S.ink([(fl, rc("wall", 0.40)), (pec, rc("wall", 0.40)), (beak, rc("wall", 0.66)), (body, col), (dors, rc("wall", 0.24))], X, Y, 1.2, (0.02, 0.09, 0.18))
    for sg in (-1, 1):
        a = aa(np.hypot(x - 3.2 - sg * 5.4, y + 25) - 1.3)[..., None]
        rgb = rgb * (1 - a) + np.array((0.01, 0.03, 0.08)) * a
    a = aa(np.hypot(x - 4, y + 19) - 1.0)[..., None]
    rgb = rgb * (1 - a) + np.array((0.01, 0.05, 0.12)) * a
    return over(out, (rgb, al))


def turtle(X, Y, c, ang=0, step=0, s=1.0):
    c = E.T(c)
    x, y = turned(X, Y, c, ang, s)
    k = 1 if step else -1
    fr = [taper(x, y, (sg * 9, -9), (sg * (23 + 1 * k), -12 + 9 * k), 4.4, 3.0) for sg in (-1, 1)]
    bk = [taper(x, y, (sg * 8, 13), (sg * 14, 22 - 2 * k), 3.6, 2.6) for sg in (-1, 1)]
    head = ell(x, y, (0, -22), 5.4, 7)
    shell = np.minimum(ell(x, y, (0, 0), 15.5, 17.5), E.sd_poly(x, y, [(-9, 12), (9, 12), (0, 21)]) - 1)
    d1, d2 = S.cells(x + 100, y + 100.5, 9.5, 3, 0.25)
    pl = rc("green", np.clip(0.46 - 0.018 * x - 0.012 * y + 0.12 * (0.5 - d1), 0, 1))
    pl = np.where((d2 - d1 < 0.16)[..., None], rc("green", 0.98), pl)
    pl = np.where((shell > -2.8)[..., None], rc("green", 0.24), pl)
    skin = np.where((S.cells(x, y, 4, 4)[0] < 0.42)[..., None], rc("green", 0.42), rc("green", 0.92))
    out = foamy(X, Y, np.clip(1 - np.abs(shell - 2) / 3, 0, 1) * 0.6, 10, 4.5)
    rgb, al = S.ink([(q, skin) for q in fr + bk] + [(head, skin), (shell, pl)], X, Y, 1.2, (0.02, 0.10, 0.12))
    for sg in (-1, 1):
        a = aa(np.hypot(x - sg * 3.4, y + 24) - 1.3)[..., None]
        rgb = rgb * (1 - a) + np.array((0.02, 0.05, 0.05)) * a
    return over(out, (rgb, al))


def duck(X, Y, c, tip=0):
    """A rubber duck on the leash."""
    c = E.T(c)
    x, y = turned(X, Y, c, tip)
    r = np.clip(1.15 - np.abs(ell(x, y, (0, 5), 15, 9.5)) / 3.0, 0, 1)
    out = foamy(X, Y, r, 11, 4.5)
    body = np.minimum(ell(x, y, (1, 4), 13, 8.6), E.sd_poly(x, y, [(9, 1), (17, -5), (14, 5)]) - 1.2)
    head = np.hypot(x + 5, y + 7) - 7.4
    beak = np.minimum(ell(x, y, (-13, -6), 4.4, 2.3), 99)
    wing = ell(x, y, (4, 3), 6.4, 4.2)
    rgb, al = S.ink([(beak, rc("fin", 0.62)), (body, rc("yellow", 0.62 - 0.012 * x)), (wing, rc("yellow", 0.44)), (head, rc("yellow", 0.72))], X, Y, 1.2, INK)
    for d, q in ((np.hypot(x + 7.4, y + 8.6) - 2.2, (0.05, 0.03, 0.05)), (np.hypot(x + 8.0, y + 9.4) - 0.8, (1, 1, 1))):
        a = aa(d)[..., None]
        rgb = rgb * (1 - a) + np.array(q) * a
    return over(out, (rgb, al))


def flyfish(X, Y, c, ang, s=1.0, flap=0):
    c = E.T(c)
    x, y = turned(X, Y, c, ang, s)
    body = taper(x, y, (0, -11), (0, 11), 3.6, 1.4)
    w = 14 if not flap else 11
    wing = np.minimum(E.sd_poly(x, y, [(2, -6), (w, -5 + 4 * flap), (w - 4, 3 + 3 * flap), (2, 1)]), E.sd_poly(x, y, [(-2, -6), (-w, -5 + 4 * flap), (-w + 4, 3 + 3 * flap), (-2, 1)])) - 0.4
    tail = E.sd_poly(x, y, [(0, 9), (5, 17), (0, 14), (-5, 16)]) - 0.3
    wg = np.where((np.mod(np.abs(x) + y * 0.4, 3.2) < 0.9)[..., None], rc("sea", 0.55), rc("sea", 1.0))
    rgb, al = S.ink([(wing, wg), (tail, rc("sea", 0.5)), (body, rc("wall", np.clip(0.72 - 0.10 * x, 0.1, 1)))], X, Y, 1.0, (0.02, 0.09, 0.18))
    a = aa(np.hypot(x - 1.8, y + 10.5) - 0.8)[..., None]
    return rgb * (1 - a) + np.array((0.02, 0.04, 0.08)) * a, al


def splash(X, Y, c, k, s=1.0):
    """Three moments of a ball going in."""
    c = E.T(c)
    x, y = (X - c[0]) / s, (Y - c[1]) / s
    R = (8, 16, 24)[k]
    ring = np.clip(1.25 - np.abs(np.hypot(x, y * 1.25) - R) / (4.5, 4.5, 3.0)[k], 0, 1)
    out = foamy(X, Y, np.maximum(ring, np.clip(1.4 - np.hypot(x, y * 1.2) / (13, 14, 9)[k], 0, 1)), 12 + k, 4.5)
    P = []
    for j in range(9):
        a = TAU * j / 9 + 0.3
        h = 0.7 + 0.5 * S.hash2(np.float64(j), 0.0, k)
        r0, r1 = R * 0.75, R * 0.8 + (12, 17, 13)[k] * h
        p, q = (r0 * math.cos(a), r0 * math.sin(a) * 0.75), (r1 * math.cos(a), r1 * math.sin(a) * 0.75 - (9, 13, 6)[k] * h)
        if k < 2:
            P.append((taper(x, y, p, q, 3.4, 1.0), rc("wall", 1.0)))
        P.append((np.hypot(x - q[0] * 1.18, y - q[1] * 1.22) - 1.7, rc("wall", 1.0)))
    rgb, al = S.ink(P, X, Y, 1.0, (0.05, 0.45, 0.60))
    return over(out, (rgb, al))


def crab_fin(ramp):
    def draw(X, Y, c, tip):
        d, rgb = fin_shape(X, Y, c, tip, 5.0, 9.0, ramp)
        h = np.hypot(X - c[0], Y - c[1])
        rgb = np.where((h < 3.6)[..., None], rc("red", 0.72), rgb)
        return d, np.where(((h >= 3.6) & (h < 4.6))[..., None], np.array(INK), rgb)
    return draw


def big_fin(X, Y, c, tip):
    """Biscuit's spare pair."""
    d, rgb = fin_shape(X, Y, c, tip, 6.2, 11.0, "fin")
    h = np.hypot(X - c[0], Y - c[1])
    rgb = np.where((h < 4.4)[..., None], rc("night", 0.0), rgb)
    rgb = np.where((h < 2.6)[..., None], rc("brass", 0.95), rgb)
    return d, np.where((h < 1.1)[..., None], np.array(INK), rgb)


FX = {"L": 106, "R": 214, "Y": 584}


# ================================================================== the table ==
class Board(S.Surf):
    def uncover(self, win, m):
        self.cover[win][m] = 0


def sprites(t):
    def add(name, c, box, fn):
        t.sprite(name, E.mwin(c[0] - box[0], c[1] - box[1], c[0] + box[2], c[1] + box[3]), fn)
    M = (160, 300)                                                      # everything is painted here, and put where it is wanted
    t.home = M
    big = (52, 66, 52, 66)
    for k in (0, 1):
        add("surf%d" % k, M, big, lambda X, Y, k=k: dog_top(X, Y, M, -4, -20, k, ears="back", mouth=1, look=(-0.5, -0.8), wag=1 - 2 * k))
        add("nose%d" % k, M, big, lambda X, Y, k=k: dog_top(X, Y, M, 58, 14, k, ears="up", look=(0, -1), wag=1 - 2 * k, reach=True))
        add("noseL%d" % k, M, big, lambda X, Y, k=k: dog_top(X, Y, M, -58, -14, k, ears="up", look=(0, -1), wag=1 - 2 * k, reach=True))
        add("front%d" % k, M, big, lambda X, Y, k=k: dog_face(X, Y, M, "race", 1.0, 5 - 8 * k, k))
        add("grin%d" % k, M, big, lambda X, Y, k=k: dog_face(X, Y, M, "grin", 1.0, -6 + 4 * k, k))
        add("grey%d" % k, M, big, lambda X, Y, k=k: grey(X, Y, M, -4 + 8 * k))
        add("dolphin%d" % k, M, big, lambda X, Y, k=k: dolphin(X, Y, M, -6 + 6 * k, 1 - 2 * k))
        add("turtle%d" % k, M, (34, 34, 34, 34), lambda X, Y, k=k: turtle(X, Y, M, 20, k))
        add("duck%d" % k, M, (24, 20, 24, 20), lambda X, Y, k=k: duck(X, Y, M, -8 + 14 * k))
        add("fish%d" % k, M, (24, 24, 24, 24), lambda X, Y, k=k: flyfish(X, Y, M, 32, 1.0, k))
    add("tired", M, big, lambda X, Y: dog_face(X, Y, M, "tired", 1.0, -14))
    add("ride", M, big, lambda X, Y: dog_face(X, Y, M, "bliss", 1.0, 0))
    for k in range(3):
        add("splash%d" % k, M, (44, 40, 44, 40), lambda X, Y, k=k: splash(X, Y, M, k))
    for k in (0, 1):                                                   # at his ease, and looking across the deck
        add("padL%d" % k, M, big, lambda X, Y, k=k: dog_top(X, Y, M, 0, 24, k, look=(0.5, -0.8), wag=1 - 2 * k))
        add("padR%d" % k, M, big, lambda X, Y, k=k: dog_top(X, Y, M, 0, -24, k, look=(-0.5, -0.8), wag=1 - 2 * k))


def dots_art():
    def d():
        return K.dots()

    def big(s, y=2, v=15, q=None):
        q = d() if q is None else q
        return K.dot_text(q, 33, y, s, v, E.F5, True)

    def small(q, s, y, v=9):
        return K.dot_text(q, 33, y, s, v, E.F3, True)

    def wave(q, y, ph, v=11):
        x = np.arange(64)
        h = y + 2.2 * np.sin(x / 5.0 + ph) + 1.0 * np.sin(x / 2.3 - ph)
        for r in range(24):
            q[r] = np.maximum(q[r], np.where(r == np.round(h), v, np.where(r > h, 3, 0)))
        return q
    DOG = ["..11............11..", ".1331..........1331.", ".13331111111111331..", "..133333333333331...", "...1322333332231....", "...1322333332231....",
           "...1333311133331....", "...1333311133331....", "....13333133331.....", ".....113222311......", ".......12221........", "........111........."]

    def dog(q, x, y):
        for r, row in enumerate(DOG):
            for c, ch in enumerate(row):
                if ch != ".":
                    q[y + r, x + c] = {"1": 4, "2": 15, "3": 9}[ch]
        return q
    one, two = [], []
    q = big("LONGBOARD", 3)
    one.append(wave(q, 16, 0))
    q = K.dot_text(d(), 3, 2, "OVER", 15, E.F5)
    q = K.dot_text(q, 3, 12, "THE SIDE", 11, E.F3)
    one.append(wave(q, 20, 1))
    q = dog(d(), 1, 6)
    q = K.dot_text(q, 26, 4, "FETCH", 15, E.F5)
    one.append(K.dot_text(q, 30, 15, "X3", 10, E.F5))
    q = dog(d(), 1, 6)
    q = K.dot_text(q, 28, 3, "GOOD", 15, E.F5)
    one.append(K.dot_text(q, 32, 13, "BOY", 15, E.F5))
    q = big("LEAN", 3)
    for k in range(5):
        q[14:20, 6 + k * 4] = 4 + 2 * k
        q[14:20, 57 - k * 4] = 4
    one.append(q)
    q = big("RIDE 18", 3)
    one.append(wave(q, 15, 2, 15))
    q = big("HANG TEN", 2)
    q = small(q, "+500.000".replace("+", ""), 12, 12)
    q[20:22, 4:60] = 5
    q[20:22, 4:50] = 15
    one.append(q)
    q = big("BIG", 2)
    one.append(big("SUNDAY", 12, 15, q))

    def score(s, a, b, bar=None):
        q = big(s, 2)
        q = K.dot_text(q, 3, 12, a, 9, E.F3)
        q = K.dot_text(q, 62 - E.text_mask(b).shape[1], 12, b, 9, E.F3)
        for k in range(10):
            q[19:22, 3 + 6 * k:7 + 6 * k] = 14 if k < (bar or 0) else 3
        return q
    two = [score("1,250,000", "BALL 1", "FETCH 2", 3), score("1,262,500", "BALL 1", "SPLASH", 3), score("1,262,500", "BALL 1", "FETCH 3", 5), score("1,412,500", "BALL 1", "FETCH 3", 6),
           score("1,440,000", "SWELL", "LEAN", 7), score("1,615,000", "RIDE", "18", 9), score("2,115,000", "RIDE", "TOES 10", 10), score("4,808,800", "WAVE 4", "OF 6", 7)]
    return one, two


def build():
    t = Board("longboard", COMMON, TOP, LOW)
    t.title = "LONGBOARD"
    paint_board(t)
    wax_patches(t)
    lettering(t)
    emblem(t)
    strap(t)
    leash(t)
    nose(t)
    brass_plate(t)
    tins(t)
    tiki(t)
    stringer(t)
    coolbox(t)
    gull(t, (74, 286))
    gramophone(t)
    radio(t)
    for sg in (-1, 1):
        a, b = (160 + sg * 78, 522), (160 + sg * 58, 574)
        rope(t, [a, (160 + sg * 71, 552), b])
        cleat(t, a, sg * 12)
    crab(t, (54, 236), 1, "green", "left")
    crab(t, (266, 214), -1, "yellow", "right")
    lamps(t)
    one, two = dots_art()
    t.display(96, 100, one)
    t.display(96, 402, two)
    t.flush_walls()
    paint_water(t)
    sl, m, v = t.reclab
    t.lab[sl][m & (t.lab[sl] == 0) & (np.abs(t.rgb[sl[0].start * 2:sl[0].stop * 2:2, sl[1].start * 2:sl[1].stop * 2:2].sum(-1)) < 0.35)] = 0
    ok = m & (t.rgb[sl[0].start * 2:sl[0].stop * 2:2, sl[1].start * 2:sl[1].stop * 2:2].sum(-1) < 0.25)
    t.label(sl, ok, v)
    paint_deck_light(t)
    t.compile()
    t.flippers = [dict(key="left", piv=(FX["L"], FX["Y"]), len=44, rest=27, up=-28, r0=6, r1=6, draw=big_fin),
                  dict(key="right", piv=(FX["R"], FX["Y"]), len=44, rest=153, up=208, r0=6, r1=6, draw=big_fin),
                  dict(key="left2", piv=(72, 238), len=38, rest=30, up=-26, r0=6, r1=6, draw=crab_fin("green")),
                  dict(key="right2", piv=(248, 216), len=38, rest=150, up=206, r0=6, r1=6, draw=crab_fin("yellow"))]
    sprites(t)
    programme(t)
    story(t)
    return t


def mood_art(mood):
    """The 80 art colours in another light."""
    def f(c):
        c = np.array(c, float)
        l_ = c.mean()
        if mood == "swell":
            return c * np.array((0.86, 0.92, 1.0))
        if mood == "ride":
            return np.minimum(255, c * np.array((1.04, 1.05, 1.02)) + np.array((2, 4, 4)))
        if mood == "evening":                                          # a low sun: gold on what is light, violet in the shadows
            u = min(1.0, l_ / 190.0)
            q = c * (np.array((0.70, 0.50, 0.80)) * (1 - u) + np.array((1.0, 0.80, 0.62)) * u) + np.array((18, 4, 34)) * (1 - u)
            if c[2] > c[0] + 20:                                       # blues go to violet
                q = np.array((c[2] * 0.46 + c[0] * 0.40, c[1] * 0.46, c[2] * 0.66 + 14))
            return np.minimum(q, 255)
        return c
    com = [f(c) for _, q in COMMON for c in q]
    com += [(0, 0, 0)] * (48 - len(com))
    top = [f(c) for _, q in TOP for c in q]
    return com + top + [(0, 0, 0)] * (16 - len(top)), [f(c) for _, q in LOW for c in q]


def programme(t):
    seaf = dict(calm=sea_calm, swell=sea_swell, ride=sea_ride, evening=sea_big)
    notes = dict(calm=("Flat calm", "She rocks. The gloss slides across the deck and back."),
                 swell=("Swell", "One bar of light goes under: water, wood, water. The deck tips after it."),
                 ride=("On the wave", "You have caught it. Everything goes by three times as fast."),
                 evening=("Evening", "Big Sunday: six waves, and Biscuit on the nose."))
    for m in ("calm", "swell", "ride", "evening"):
        art, low = mood_art(m)
        way, n, ms = {"calm": (1, 24, 100), "swell": (-1, 24, 80), "ride": (1, 12, 50), "evening": (-1, 24, 80)}[m]
        runs = dict(sea=(frames_of(seaf[m], NP, NL, n, way), ms),
                    deck=(frames_of(deck_fn(m), DP, DM, 24, way), {"swell": 80, "evening": 80, "ride": 60}.get(m, 130)),
                    wash=(frames_of(wash_fn(m), 8, 2, 8), 45 if m == "ride" else 90),
                    bow=(frames_of(bow_fn(m), 10, 3, 10), 45 if m == "ride" else 80),
                    wake=(frames_of(bow_fn(m), 10, 3, 10), 40 if m == "ride" else 70))
        if m == "evening":
            for r in ("toes", "nails"):
                runs[r] = ([t.runs[r]["frames"][10], t.runs[r]["frames"][10], t.runs[r]["frames"][11]], 240)
        t.scene(m, *notes[m], runs=runs, art=None if m == "calm" else art, art_low=None if m == "calm" else low)
    white = lambda r, k: [K.lerp(c, (255, 255, 255), k) for c in t.runs[r]["frames"][0]]     # noqa: E731
    t.event("splash", "Over the side", dict(wash=([white("wash", k) for k in (0.9, 0.7, 0.5, 0.3, 0.15)], 70)), "Every bit of foam on the rails goes white at once.")
    t.event("shake", "He shakes himself", dict(deck=([white("deck", k) for k in (0.55, 0.1, 0.5, 0.1, 0.4, 0.1, 0.2)], 60),
                                               paws=([[(255, 255, 255)] * 6, [(90, 246, 255)] * 6] * 5, 70)), "Three fetches without a miss: everything on deck lights.")
    t.event("ten", "Ten toes over", dict(toes=([[(255, 255, 255)] * 10, [(255, 90, 60)] * 10, [(255, 220, 60)] * 10] * 4, 70),
                                         nails=([[(255, 60, 90)] * 10, [(255, 255, 255)] * 10] * 6, 70)), "The toes of both feet, and the crowd.")


def moving(name, path, T_, dt=0.24, frames=(0, 1), bob=0.0):
    """Cast entries for a thing with two poses that goes along path [(x, line, seconds)] in a loop of T_ seconds."""
    out, k, t0 = [], 0, 0.0
    while t0 < T_ - 1e-6:
        u = t0 + dt / 2
        a, b = path[0], path[-1]
        for p, q in zip(path, path[1:]):
            if p[2] <= u <= q[2]:
                a, b = p, q
        f = 0 if b[2] == a[2] else min(1, max(0, (u - a[2]) / (b[2] - a[2])))
        x, y = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f + bob * math.sin(TAU * u / T_)
        n = name + (str(frames[k % len(frames)]) if frames else "")
        out.append((n, x - 160, y - 300, round(t0, 3), round(min(T_, t0 + dt), 3)))
        k, t0 = k + 1, t0 + dt
    return out


def still(name, x, y):
    return (name, x - 160, y - 300)


def story(t):
    t.cast = [still("dolphin0", 292, 128), still("dolphin1", 306, 70), still("turtle0", 24, 344), still("duck0", 252, 612), still("fish0", 60, 30), still("fish1", 34, 52), still("fish0", 86, 14)]
    dol = lambda T_, y=128: moving("dolphin", [(292, y, 0), (290, y - 8, T_ / 2), (292, y, T_)], T_, 0.4) + moving("dolphin", [(306, y - 58, 0), (308, y - 48, T_ / 2), (306, y - 58, T_)], T_, 0.4, (1, 0))  # noqa: E731
    duk = lambda T_: moving("duck", [(252, 612, 0), (248, 609, T_ / 2), (252, 612, T_)], T_, 0.4)                                                                                                          # noqa: E731
    tur = lambda T_, y0=344, y1=352: moving("turtle", [(24, y0, 0), (24, y1, T_)], T_, 0.5)                                                                                                                # noqa: E731
    ALL = ["dolphin0", "dolphin1", "turtle0", "duck0", "fish0", "fish1"]
    P = t.panel
    P("Nine foot six", "Your table is a surfboard, afloat. The flippers are swim fins strapped to its tail. Biscuit wears four more.", 440, "calm",
      ball=[(186, 556, 0), (170, 470, 0.8), (128, 474, 1.3), (118, 540, 1.9), (124, 574, 2.1), (150, 520, 2.5), (186, 556, 3.0)], sec=2.0,
      cast=moving("grin", [(39, 534, 0), (39, 534, 3.0)], 3.0, 0.3, bob=2) + duk(3.0), hide=ALL, led=0)
    P("Over the side", "There are no side walls. Hit the rail hard and the ball is in the sea. Biscuit has seen it.", 290, "calm", event="splash",
      ball=[(140, 480, 0), (236, 398, 0.55), (276, 376, 0.8), (292, 384, 1.0), (294, 410, 2.6)], sec=1.02,
      cast=[("splash0", 292 - 160, 86, 0.95, 1.1), ("splash1", 292 - 160, 87, 1.1, 1.3), ("splash2", 292 - 160, 89, 1.3, 1.6)] + tur(2.6, 316, 320) + moving("padL", [(29, 428, 0), (29, 424, 2.6)], 2.6, 0.3), hide=ALL, led=1, trail=3)
    P("Fetch!", "It is a race. He must reach it before it drops astern, and before the grey fin does.", 384, "calm",
      ball=[(287, 490, 0), (284, 497, 1.2), (286, 503, 2.4)], sec=0.7, cast=moving("front", [(286, 428, 0), (286, 444, 2.4)], 2.4, 0.2) + moving("grey", [(282, 560, 0), (286, 546, 2.4)], 2.4, 0.4) + tur(2.4, 520, 524), hide=ALL, led=2)
    P("Good boy", "He noses it back on, at the rail he comes in by. That is a throw you can aim.", 150, "calm",
      ball=[(252, 266, 0), (246, 264, 0.7), (156, 214, 1.2), (198, 262, 1.7), (222, 238, 2.0), (176, 176, 2.4)], sec=0.5, cast=moving("noseL", [(303, 282, 0), (299, 280, 2.4)], 2.4, 0.3), hide=ALL, led=3)
    P("The deck tips", "A swell goes under: a bar of light in the water, then in the wood. The ball rolls the other way.", 232, "swell",
      ball=[(128, 300, 0), (140, 298, 0.5), (182, 302, 1.0), (191, 336, 1.4), (188, 361, 1.8), (130, 362, 2.4), (127, 330, 2.9)], sec=0.95, trail=3, cast=[still("tired", 35, 384)], hide=ALL, led=4)
    P("You've caught it", "Paddle fast enough and you are on the wave. For twenty seconds the ball rolls toward the nose.", 130, "ride",
      ball=[(196, 330, 0), (156, 300, 0.35), (103, 238, 0.85), (90, 176, 1.25), (84, 130, 1.6)], sec=1.2, cast=moving("surf", [(292, 300, 0), (292, 292, 1.6)], 1.6, 0.16), hide=ALL, led=5, trail=3, up=("left2",))
    P("Hang ten", "Ten toes over the nose, one at a time. A ball that rolls off the tip goes round under it, and back on.", 0, "ride",
      ball=[(84, 90, 0), (102, 44, 0.4), (130, 20, 0.7), (160, 12, 0.9), (192, 20, 1.1), (220, 46, 1.5), (236, 90, 2.0)], sec=0.8, cast=moving("grin", [(40, 40, 0), (40, 40, 2.0)], 2.0, 0.25, bob=2) + dol(2.0), hide=ALL, hold={}, led=6, trail=2)
    P("Big Sunday", "Six waves, one after another, and Biscuit rides on the nose.", 0, "evening",
      ball=[(78, 130, 0), (86, 82, 0.5), (106, 38, 0.9), (128, 14, 1.2), (160, 4, 1.45), (194, 14, 1.7), (218, 42, 2.0), (234, 86, 2.4), (242, 130, 3.0)], sec=2.08, trail=2, cast=dol(3.0) + [still("ride", 160, 31)], hide=ALL, hold=dict(toes=0, nails=0), led=7)
    for n, y in (("The nose", 0), ("Crabs and tiki", 130), ("Amidships", 240), ("The tail", 440)):
        t.view(n, y)
    t.ball([(150, 574, 0), (196, 430, 0.8), (194, 330, 1.2), (198, 262, 1.6), (222, 238, 1.9), (196, 214, 2.2), (166, 168, 2.6), (92, 176, 3.1), (103, 240, 3.6), (134, 296, 4.1), (182, 302, 4.6), (190, 380, 5.1),
            (250, 398, 5.6), (284, 410, 5.9), (288, 440, 7.2), (262, 424, 7.8), (196, 474, 8.4), (178, 570, 9.1), (134, 380, 9.8), (130, 290, 10.2), (108, 246, 10.6), (90, 176, 11.0), (80, 110, 11.4), (104, 44, 11.9), (160, 12, 12.4),
            (218, 46, 13.0), (240, 120, 13.6), (242, 166, 14.0), (204, 230, 14.6), (198, 280, 15.0), (190, 372, 15.6), (240, 480, 16.4), (180, 566, 17.2), (160, 604, 17.6), (160, 630, 18.0)])
    t.flips = [(0.0, "left"), (1.9, "right2"), (3.6, "left2"), (9.1, "right"), (10.6, "left2"), (17.2, "right")]


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    t = build()
    idx = t.save(out)
    t.storyboard(idx, os.path.join(out, t.name + "-story.png"))
    t.whole(idx, os.path.join(out, t.name + "-whole.png"))
    if len(sys.argv) > 1:
        import pickle
        t.reclab = None
        t.framings(idx, os.path.join(out, "fr.png"), sec=0.3)
        np.save(os.path.join(out, "idx.npy"), idx)
