#!/usr/bin/env python3
"""OVERWOUND: wind it too far (docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md, sections 11 and 11.2).

    python3 docs/plans/floppy-flipper/clockwork/tower/overwound.py [--look DIR]

A PLANNING file. 320 x 640, painted from layouts.json, judged a 200-line screen at a time.

THE PICTURE. An iron floor over a pit of wheels. Where a train has to be seen the floor is cut away round it
(trench()), so the drive can be followed: the mill turns the mainspring's barrel, the barrel turns the train up to
the clock's rim, and small wheels off the same train go under the owl and the music box. At line 436 or so the
floor ends, and that broken edge is where the palette splits.

HOW IT IS DONE, beside towerkit:
  t.dim      a map of shadow: rails, walls and wheels darken moving things on the floor as well as still ones;
  works      every wheel of the great train is ONE group, module 2.625, four frames a tooth, four teeth an arm;
  grade()    a scene is one function of a colour, given to the art and to every run alike, so no material that has
             borrowed another's colour shows it; only the sky and the city are recoloured by hand.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import towerkit as T  # noqa: E402

C, K, E, TAU, ASP = T.C, T.K, T.E, T.TAU, T.E.ASPECT
rc, L = E.rc, T.layout("overwound")
SEED, M, SUB = 8088, 2.625, 4                                       # the great train: its module, its frames a tooth
W, H = 320, 640

COMMON = [
    ("black", [(0, 0, 0)]),
    ("coal", [(7, 7, 9), (13, 14, 16), (21, 23, 25), (31, 34, 36), (43, 47, 49), (58, 63, 65), (78, 84, 85)]),
    ("gun", [(20, 34, 40), (38, 58, 64), (66, 92, 96), (106, 134, 134), (158, 182, 176)]),
    ("copper", [(26, 7, 8), (58, 17, 12), (102, 34, 18), (154, 58, 26), (206, 92, 44), (242, 142, 82), (255, 200, 150)]),
    ("brass", [(28, 17, 8), (60, 38, 12), (102, 66, 18), (148, 101, 28), (194, 141, 44), (230, 184, 78), (250, 222, 136), (255, 247, 212)]),
    ("wall", [(30, 40, 50), (86, 102, 112), (142, 160, 166), (192, 206, 206), (230, 240, 236), (255, 255, 252)]),
    ("fire", [(78, 14, 4), (160, 42, 6), (234, 98, 14), (255, 170, 54), (255, 234, 156)]),
    ("wine", [(30, 6, 14), (66, 12, 22), (112, 24, 32), (164, 48, 46), (214, 96, 80)]),
    ("verd", [(8, 40, 42), (20, 80, 78), (62, 136, 122), (146, 204, 178)]),
]
TOP = [
    ("sky", [(8, 30, 48), (12, 54, 72), (22, 84, 98), (42, 118, 124), (80, 154, 148), (134, 190, 168), (194, 222, 182), (244, 246, 208)]),
    ("city", [(8, 18, 32), (16, 38, 54), (34, 66, 80)]),
    ("oak", [(19, 12, 12), (36, 22, 17), (58, 35, 23), (88, 55, 33), (126, 84, 50)]),
]
LOW = [
    ("deep", [(2, 3, 6), (5, 8, 13), (10, 15, 21), (16, 24, 32), (26, 38, 46)]),
    ("plate", [(15, 13, 16), (25, 22, 25), (39, 34, 36), (57, 49, 48), (82, 70, 64), (114, 97, 84)]),
    ("ember", [(22, 5, 3), (48, 10, 5), (88, 22, 7), (136, 48, 12), (194, 88, 22)]),
]

CLOCK, R_GLASS, R_SEC0, R_SEC1 = (88, 92), 38.5, 41.5, 57.0
SPRING = (103, 313)                                                  # the mainspring's barrel
MILL = ((114, 404), (202, 404))
CHAN = (145, 171)                                                   # the flight: the way up from the mill


class Table(T.Tower):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.dim = np.ones((E.MH, E.MW), np.float32)
        self.over_m = np.zeros((E.MH, E.MW), bool)
        self.n1, self.n2, self.n3 = (E.fbm(np.random.default_rng(SEED + k), b, o) for k, (b, o) in enumerate(((60, 5), (20, 4), (6, 3))))
        self.skymask = None
        self.proud = np.zeros((H, W), bool)                         # solid wheels: nothing that lies deeper may claim a pixel of theirs

    def shadow_of(self, sl, d, by=(2.5, 4.0), soft=5.0, a=0.6):
        """Darken whatever lies on the floor under a thing whose field is d."""
        dx, dy = int(round(by[0] / E.DX)), int(round(by[1] / E.DY))
        s = slide(d, dx, dy)
        self.dim[sl] *= 1 - a * np.clip(0.5 - s / soft, 0, 1)

    def animate(self, group, win, fn, frames, n=16, ms=60, kind="cycle", free=None, over=False, lit=True, proud=False):
        if not proud and not over:
            free = ~self.proud if free is None else free & ~self.proud
        if lit and not over:
            f0, dim = fn, self.dim[win][..., None]
            fn = lambda X, Y, k: (lambda q: (np.asarray(q[0]) * dim, q[1]))(f0(X, Y, k))                # noqa: E731
        super().animate(group, win, fn, frames, n, ms, kind, free, over)

    def index(self, gain=0.8):
        """Glass is matched to the sky's colours only, so that a scene can change the sky and nothing else."""
        idx = super().index(gain)
        if self.skymask is not None:
            keep, small = E.PAL_LAB, E.reduce2(self.rgb)
            use = [k for nm in ("sky", "city") for k in range(E.RAMP0[nm], E.RAMP0[nm] + len(E.R[nm]))] + [0]
            E.PAL_LAB = E.oklab(np.array([E.TABLE[k] for k in use], np.float32) / 255.0)
            m = self.skymask & (self.lab == 0)
            idx[m] = np.array(use, np.uint8)[E.quantise(small, gain)][m]
            E.PAL_LAB = keep
        return idx


# =============================================================== small tools
def norm(f):
    gy, gx = np.gradient(f, E.DY, E.DX)
    return f / np.maximum(np.hypot(gx, gy), 0.012)


def slide(d, dx, dy):
    p = np.pad(d, ((dy, 0), (dx, 0)), mode="edge")
    return p[:d.shape[0], :d.shape[1]]


def lines(pts):
    return [E.T(p) for p in pts]


def grid(sl):
    return E.XM[sl], E.YM[sl]


def rv(t, c, r=1.3, ramp="gun", a=1.0, cover=False, hi=0.75):
    """A rivet: a lit dome with a dark foot."""
    sl = E.bwin([c], r + 3)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
    t.paint(sl, np.clip(0.6 + r + 0.6 - np.hypot(X - 0.4, Y - 0.6), 0, 1) * 0.7 * a, (0.01, 0.01, 0.02), cover=cover)
    t.paint(sl, np.clip(0.5 + r - np.hypot(X, Y), 0, 1) * a, rc(ramp, np.clip(hi - 0.42 * (X * 0.55 + Y * 0.83) / r, 0, 1)), cover=cover)


def spline(pts, n=10):
    p = [np.array(q, float) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out + [tuple(p[-2])]


def polar(sl, c):
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
    return X, Y, np.hypot(X, Y), np.arctan2(Y, X)


def ring_lit(th, a=0.5, b=0.45):
    """Light on the upper left of anything round."""
    return a - b * (np.cos(th) * 0.55 + np.sin(th) * 0.83)


# ==================================================================== floors
def split(rng, x0, y0, x1, y1, out, big=(64, 44)):
    w, h = x1 - x0, y1 - y0
    if w <= big[0] and h <= big[1] and (w * h < 1500 or rng.random() < 0.6):
        out.append((x0, y0, x1, y1))
    elif w * 1.0 > h * 1.3 and w > 28:
        c = int(x0 + w * rng.uniform(0.36, 0.64))
        split(rng, x0, y0, c, y1, out, big), split(rng, c, y0, x1, y1, out, big)
    elif h > 24:
        c = int(y0 + h * rng.uniform(0.36, 0.64))
        split(rng, x0, y0, x1, c, out, big), split(rng, x0, c, x1, y1, out, big)
    else:
        out.append((x0, y0, x1, y1))


def iron_floor(t):
    """Riveted plates of coal-black iron, some chequered, some slotted, worn to gunmetal where the ball runs."""
    rng = np.random.default_rng(SEED)
    P = []
    split(rng, 0, 148, 320, 452, P)
    for x0, y0, x1, y1 in P:
        sl = E.mwin(x0, y0, x1, y1)
        X, Y = grid(sl)
        kind = rng.choice(["flat", "flat", "tread", "slots", "flat", "perf"])
        v = np.full(X.shape, 0.36 + rng.uniform(-0.07, 0.07), np.float32) + 0.34 * (t.n1[sl] - 0.5) + 0.12 * (t.n3[sl] - 0.5)
        ex, ey = np.minimum(X - x0, x1 - X), np.minimum(Y - y0 * ASP, y1 * ASP - Y)
        e = np.minimum(ex, ey)
        if kind == "tread":
            u, w = (X + Y) / 7.0, (X - Y) / 7.0
            a, b = np.abs(u % 1 - 0.5), np.abs(w % 1 - 0.5)
            odd = (np.floor(u) + np.floor(w)) % 2 == 0
            bar = np.where(odd, np.maximum(a * 1.0, b * 2.6), np.maximum(a * 2.6, b * 1.0)) < 0.38
            v = v + np.where(bar & (e > 5), 0.13, -0.02)
        elif kind == "slots":
            m = (np.abs((X - x0) % 6 - 3) < 1.0) & (e > 7)
            v = np.where(m, 0.03, v) + 0.12 * ((np.abs((X - x0) % 6 - 4.4) < 0.5) & (e > 7))
        elif kind == "perf":
            q = np.hypot((X - x0) % 6 - 3, (Y - y0 * ASP) % 6 - 3)
            v = np.where((q < 1.3) & (e > 6), 0.03, v)
            v = v + 0.10 * ((np.abs(q - 1.8) < 0.5) & ((Y - y0 * ASP) % 6 > 3) & (e > 6))
        v = np.where(e < 0.7, 0.02, v)
        v = v + 0.17 * ((np.minimum(X - x0, Y - y0 * ASP) < 1.5) & (e >= 0.7)) - 0.10 * ((np.minimum(x1 - X, y1 * ASP - Y) < 1.6))
        t.paint(sl, np.ones(X.shape), rc("coal", np.clip(v, 0, 0.92)))
        for px in (x0 + 4, x1 - 4):
            for py in (y0 + 3.4, y1 - 3.4):
                rv(t, (px, py), 1.1, "gun", 0.75, hi=0.5)


def boards(t):
    """The roof room's floor: oak nearly black with age, laid across, and the iron that holds it."""
    sl = E.mwin(0, 0, 320, 160)
    X, Y = grid(sl)
    pw = 11.0
    i = np.floor(Y / pw)
    r = np.mod(np.sin(i * 12.9898) * 43758.5453, 1.0)
    e = np.mod(Y, pw)
    g = 0.30 * (E.sample(t.n1, np.mod(X * 0.20 + r * 200, 300) * 2, np.mod(Y * 2.0 + r * 99, 700) / E.DY) - 0.5)
    g += 0.10 * np.sin(Y * 1.7 + 6 * E.sample(t.n2, np.mod(X * 0.12 + r * 90, 300) * 2, np.mod(Y, 700) / E.DY))
    v = 0.36 + g + 0.12 * (r - 0.5)
    v = np.where(e < 0.8, 0.0, np.where(e < 1.7, v + 0.12, v))
    end = np.mod(X + r * 210, 96 + 40 * r)
    v = np.where(end < 0.9, 0.02, v)
    v = np.where((np.hypot(end - 4, e - 3.5) < 0.9) | (np.hypot(end - 4, e - 8) < 0.9), 0.05, v)
    t.paint(sl, np.ones(X.shape), rc("oak", np.clip(v, 0, 0.8)))


def timber(t, a, b, w, v=0.5, straps=()):
    """A squared oak beam, flush in the floor, with iron straps across it (fractions of its length)."""
    A, B = E.T(a), E.T(b)
    sl = E.bwin([a, b], w + 6)
    X, Y = grid(sl)
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    ux, uy = (B[0] - A[0]) / ln, (B[1] - A[1]) / ln
    s, q = (X - A[0]) * ux + (Y - A[1]) * uy, -(X - A[0]) * uy + (Y - A[1]) * ux
    d = np.maximum(np.abs(q) - w / 2, np.maximum(-s, s - ln))
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(slide(d, 3, 4), 0) / 4, 0, 1), (0, 0, 0.01))
    g = E.sample(t.n1, np.mod(s * 0.22 + a[1], 300) * 2, np.mod(q * 2.6 + a[0] * 3 + 300, 700) / E.DY) - 0.5
    up = q if ux * 0.83 - uy * 0.55 > 0 else -q
    val = v + 0.42 * g + 0.22 * E.smooth(-w / 2 + 1.8, -w / 2, up) - 0.24 * E.smooth(w / 2 - 2.2, w / 2, up)
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.01))
    t.paint(sl, E.aa(d), rc("oak", np.clip(val, 0, 1)))
    for f in straps:
        ds = np.maximum(np.abs(s - f * ln) - 3.6, np.abs(q) - w / 2 - 0.8)
        t.paint(sl, E.aa(ds - 0.8), (0, 0, 0.01))
        t.paint(sl, E.aa(ds), C.shade(ds, 1.2, "gun", 0.32))
        for k in (-1, 1):
            c = (A[0] + ux * f * ln - uy * k * w * 0.28, A[1] + uy * f * ln + ux * k * w * 0.28)
            rv(t, (c[0], c[1] / ASP), 1.3, "gun", hi=0.7)


def trench(t, sl, d, trim="brass", tone=0.42, deep=0.0):
    """Cut the floor away where d < 0: a dark pit with a thin metal edge, its near wall in shadow, its far wall lit."""
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)          # + where the edge faces the light
    t.paint(sl, E.aa(d - 2.6), (0.01, 0.01, 0.02))
    t.paint(sl, E.aa(d - 1.9), rc(trim, np.clip(tone + 0.22 * lit, 0, 1)))
    t.paint(sl, E.aa(d), rc("coal", 0.02 + 0.10 * np.clip(1 + d / 9, 0, 1) * np.clip(-lit, 0, 1) + deep))
    s = slide(d, 6, 8)
    t.dim[sl] = np.where(d < 0, t.dim[sl] * (1 - 0.62 * np.clip(0.5 + s / 9, 0, 1)), t.dim[sl])


def still(t, gears, light):
    """Wheels far down that do not turn: ordinary art."""
    for g in gears:
        sl = E.bwin([g.c], g.tip + 2)
        X, Y = grid(sl)
        rgb, a = g.draw(X, Y, 0.3)
        t.paint(sl, a, rgb * light)


# ================================================================= the wheels
def spokes(g):
    if g.N % 4 == 0 and g.N >= 12:
        g.spokes = g.N // 4
    g.rim, g.hub = max(2.4, g.r * 0.17), max(2.8, g.r * 0.25)
    return g


def gang(t, group, gears, light=0.8, n=14, ms=60, frames=16, free=None):
    """Kit wheels, all in one group: `light` is how far down they lie."""
    for g in gears:
        def fn(X, Y, k, g=g):
            rgb, a = g.draw(X, Y, k / SUB)
            return rgb * light, a
        t.animate(group, g.win(), fn, frames, n, ms, free=free)


def bold(g, sub, glow):
    """A great wheel standing proud: brass teeth, a polished rim, six heavy arms, a boss. An arm's light depends on
    nothing but where in its own spacing a pixel is, so one colour a step turns every arm of both wheels exactly."""
    c = E.T(g.c)
    i1, hr, per = g.root - g.rim, g.hub, g.N // g.spokes

    def fn(X, Y, k):
        x, y = X - c[0], Y - c[1]
        r, th = np.hypot(x, y), np.arctan2(y, x)
        d = g.field(X, Y, k / sub)
        gy, gx = np.gradient(d, E.DY, E.DX)
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
        kb = E.smooth(0, 1.7, -d)
        rgb = rc("brass", np.clip(0.80 * kb + (0.55 + 0.45 * lit) * (1 - kb), 0.06, 1))
        q = (r - i1) / (g.rim - 1.6)                                                    # across the rim, 0 inside to 1 outside
        sheen = 0.50 + 0.22 * np.cos(2 * (th + 0.98)) + 0.30 * ring_lit(th, 0, 1) * np.where(q > 0.5, 1, -0.8)
        sheen = np.where(np.abs(q - 0.5) < 0.07, 0.10, sheen)
        rgb = np.where((r < g.root - 1.6)[..., None], rc("wall", np.clip(sheen, 0.06, 1)), rgb)
        rgb = np.where((np.abs(r - g.root + 1.6) < 0.5)[..., None], 0.03, rgb)
        n = per * sub                                                          # the arm, in steps of its spacing
        u = np.floor((((th - g.off) * g.way * g.spokes / TAU) % 1.0) * n)
        s = (u - k) % n
        wide = 5                                                               # steps that are metal, the light side first
        arm = np.array([rc("gun", v) for v in (0.98, 0.74, 0.58, 0.44, 0.22)] + [np.array(glow)] * (n - wide), np.float32)
        if g.way < 0:
            arm[:wide] = arm[:wide][::-1]
        rgb = np.where((r < i1)[..., None], arm[s.astype(int)], rgb)
        rgb = np.where((np.abs(r - i1) < 0.6)[..., None], 0.02, rgb)
        b = np.clip(0.58 - 0.45 * (x * 0.55 + y * 0.83) / hr, 0, 1)
        b = np.where(np.abs(r - hr * 0.62) < 0.6, 0.10, np.where(r < hr * 0.62, 0.95 - b * 0.55, b))
        rgb = np.where((r < hr + 0.8)[..., None], 0.02, rgb)
        rgb = np.where((r < hr)[..., None], rc("brass", b), rgb)
        rgb = np.where((r < hr * 0.2)[..., None], 0.03, rgb)
        a = E.aa(d)[..., None]
        return np.where((r < g.root - 1)[..., None], rgb, rgb * a + 0.015 * (1 - a)), np.where(r < g.root, 1.0, E.aa(d - 0.9))
    return fn


def cog(g, face="copper"):
    """A small solid wheel: thick brass teeth, a polished steel band, a polished copper face, a boss.
    Only the teeth move, so six or eight colours turn it."""
    c, R = E.T(g.c), g.tip

    def fn(X, Y, k):
        x, y = X - c[0], Y - c[1]
        r, th = np.hypot(x, y), np.arctan2(y, x)
        d = g.field(X, Y, k / SUB)
        gy, gx = np.gradient(d, E.DY, E.DX)
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
        kb = E.smooth(0, 1.5, -d)
        rgb = rc("brass", np.clip(0.80 * kb + (0.62 + 0.16 * lit) * (1 - kb), 0.06, 1))
        b0, b1 = g.root - 3.6, g.root - 1.3
        band = 0.60 + 0.32 * ring_lit(th, 0, 1) + 0.14 * np.cos(2 * (th + 0.98))
        rgb = np.where((r < b1)[..., None], rc("wall", np.clip(band, 0.05, 1)), rgb)
        rgb = np.where((np.abs(r - b1) < 0.45)[..., None], 0.03, rgb)
        fc = 0.54 + 0.22 * np.cos(2 * (th + 0.98)) - 0.020 * (x * 0.55 + y * 0.83)
        fc = np.where(np.abs(r - R * 0.42) < 0.6, 0.16, fc)
        rgb = np.where((r < b0)[..., None], rc(face, np.clip(fc, 0.05, 1)), rgb)
        rgb = np.where((np.abs(r - b0) < 0.45)[..., None], 0.03, rgb)
        hr = R * 0.24
        b = np.clip(0.62 - 0.45 * (x * 0.55 + y * 0.83) / hr, 0, 1)
        rgb = np.where((r < hr + 0.7)[..., None], 0.02, rgb)
        rgb = np.where((r < hr)[..., None], rc("brass", b), rgb)
        rgb = np.where((r < 1.0)[..., None], 0.03, rgb)
        a_ = E.aa(d)[..., None]
        return rgb * a_ + 0.03 * (1 - a_), np.where(r < g.root, 1.0, E.aa(d - 0.9))
    return fn


def small(t, group, L_c, frames=16, n=16, ms=60, face="copper"):
    g = T.Gear((L_c["x"], L_c["y"]), 12, L_c["r"] / 6.95, way=1 if L_c["spin"] > 0 else -1)
    t.animate(group, g.win(), cog(g, face), frames, n, ms, lit=False, proud=True)


def solid(t, group, L_c, N, frames=12, n=16, ms=80, glow=(0.02, 0.02, 0.03)):
    """A layout disc as a wheel: its teeth end exactly at the disc's radius."""
    m = L_c["r"] / (N / 2 + 0.95)
    g = T.Gear((L_c["x"], L_c["y"]), N, m, way=1 if L_c["spin"] > 0 else -1)
    g.spokes, g.rim, g.hub = N // 4, L_c["r"] * 0.20, L_c["r"] * 0.25
    t.animate(group, g.win(), bold(g, frames // 4, glow), frames, n, ms, lit=False, proud=True)
    return g


def disc_of(n):
    return next(c for c in L["circles"] if c["n"] == n)


def between(a, b, N, side=1, **kw):
    """A wheel of N teeth that meshes with a and (its place, not its phase) with b."""
    A, B = E.T(a.c), E.T(b.c)
    ra, rb = (a.N + N) * M / 2 + 0.25, (b.N + N) * M / 2 + 0.25
    dx, dy = B[0] - A[0], B[1] - A[1]
    d = math.hypot(dx, dy)
    f = (ra * ra - rb * rb + d * d) / (2 * d)
    h = math.sqrt(max(0.0, ra * ra - f * f))
    x, y = f * dx / d - side * h * dy / d, f * dy / d + side * h * dx / d
    return a.drive(N, math.degrees(math.atan2(y, x)), **kw)


# ================================================================= the clock
def sky_rgb(X, Y):
    """The evening over the town, in units from the clock's middle: cold green going to straw at the roofs."""
    h = np.clip((Y + 38) / 50, 0, 1)
    v = 0.14 + 0.80 * h ** 1.2 + 0.22 * np.exp(-np.hypot(X - 13, Y - 8) / 13.0)
    for x, y, a, b in ((-14, -20, 22, 2.6), (15, -11, 24, 2.2), (-20, -3, 18, 1.8), (8, -28, 16, 1.8)):
        u = (X - x) / a
        q = (Y - y - 1.0 * np.sin(X * 0.21 + y)) / (b * np.sqrt(np.clip(1 - u * u, 0.02, 1)))
        v = v + 0.15 * np.clip(1.4 - np.abs(q) * np.where(q > 0, 1.6, 0.8), 0, 1) * (np.abs(u) < 1)
    return rc("sky", np.clip(v, 0, 1))


def city_h(x, kind):
    h = np.zeros(x.shape, np.float32)

    def box(c, w, top):
        np.maximum(h, np.where(np.abs(x - c) < w / 2, top, 0), out=h)

    def gable(c, w, e, r):
        np.maximum(h, np.where(np.abs(x - c) < w / 2, e + (r - e) * (1 - np.abs(x - c) / (w / 2)), 0), out=h)
    if kind == 0:
        for c, w, top in ((-34, 8, 17), (-26, 7, 20), (-17, 8, 18), (-8, 6, 21), (0, 8, 18), (9, 6, 20), (29, 7, 19), (36, 8, 17)):
            box(c, w, top)
        np.maximum(h, np.where(np.abs(x - 19) < 7, 20 + 1.05 * np.sqrt(np.clip(49 - (x - 19) ** 2, 0, None)), 0), out=h)     # the dome
        box(19, 2.4, 30), gable(19, 1.8, 30, 37)
        gable(-21, 4.4, 24, 37), gable(-4, 3.4, 22, 31)
    elif kind == 1:
        for c, w, e, r in ((-35, 10, 8, 14), (-24, 11, 10, 15), (-13, 9, 8, 14), (-3, 10, 9, 14), (8, 9, 8, 13), (28, 11, 9, 14), (38, 10, 8, 13)):
            gable(c, w, e, r), box(c + w * 0.27, 1.6, r)
        for c, top in ((-30, 27), (13, 25), (31, 24)):
            box(c, 2.2, top), box(c, 3.0, 11)
    else:
        for c, w, e, r in ((-38, 14, 1, 7), (-23, 13, 2, 7.5), (-9, 12, 1, 6.5), (5, 13, 2, 8), (19, 13, 1, 6), (33, 14, 2, 7)):
            gable(c, w, e, r), box(c - w * 0.25, 1.5, r + 1)
    return h


def clock(t):
    c = CLOCK
    sl = E.bwin([c], 72)
    X, Y, r, th = polar(sl, c)
    t.paint(sl, E.aa(r - 67.5), (0.01, 0.01, 0.02))                                        # the pit its rim turns in
    t.paint(sl, E.aa(np.abs(r - 67.9) - 0.9), rc("brass", ring_lit(th, 0.40, -0.22)))
    # the glass: sky, and the town under it
    glass = r < R_GLASS
    col = sky_rgb(X, Y)
    base = 29.0
    for k, (v, haze) in enumerate(((1.0, 0.45), (0.72, 0.18), (0.10, 0.0))):
        hgt = city_h(X, k)
        inside = np.clip((hgt - (base + (0, 3, 9)[k] - Y)) * 0.9 + 0.5, 0, 1)[..., None]
        cc = rc("city", np.full(X.shape, v)) * (1 - haze) + rc("sky", np.full(X.shape, 0.55)) * haze
        col = col * (1 - inside) + cc * inside
    col = np.where((Y > base + 9)[..., None], rc("city", np.full(X.shape, 0.05)), col)
    for k, (x, y) in enumerate(((-29, 14), (-26, 19), (-16, 17), (-13, 21), (-6, 15), (-2, 20), (3, 16), (7, 22), (10, 18), (16, 13), (20, 17), (22, 21), (26, 16), (31, 20), (-20, 25), (-9, 27), (4, 28), (13, 26), (18, 29), (-3, 31))):
        col = np.where(((np.abs(X - x) < 0.6) & (np.abs(Y - y) < 0.8))[..., None], E.col("sky", 7 if k % 3 else 6), col)
    gl = 0.16 * np.clip(1 - np.abs((X + Y * 0.9 + 27)) / 5, 0, 1) + 0.10 * np.clip(1 - np.abs((X + Y * 0.9 + 14)) / 2.2, 0, 1)
    col = col + gl[..., None] * np.array((0.6, 0.9, 0.85)) * (Y < 10)[..., None]              # the lamp in the glass
    col = col * (1 - 0.5 * np.clip(1 - (R_GLASS - r) / 4.0, 0, 1) * np.clip(0.5 - (X + Y) / 40, 0, 1))[..., None]
    t.paint(sl, glass * 1.0, col)
    for k in range(12):                                                                       # fine bars, only near the rim
        a = k * TAU / 12 + TAU / 24
        d = np.maximum(np.abs(-X * math.sin(a) + Y * math.cos(a)) - 0.45, np.maximum(32.5 - r, -(X * math.cos(a) + Y * math.sin(a))))
        t.paint(sl, E.aa(d) * glass, rc("city", 0.3))
    t.paint(sl, E.aa(np.abs(r - 32.6) - 0.4) * 0.8, rc("city", 0.4))
    # the enamel ring: twelve panes let into iron, a numeral in each
    t.paint(sl, E.aa(np.maximum(R_GLASS - r, r - 60.5)), rc("coal", 0.30))
    for rr, w, sg in ((R_GLASS + 1.2, 1.5, -1), (58.9, 2.0, 1)):
        t.paint(sl, E.aa(np.abs(r - rr) - w - 0.6), (0.01, 0.01, 0.02))
        prof = np.clip((r - rr) / w, -1, 1)
        t.paint(sl, E.aa(np.abs(r - rr) - w), rc("brass", np.clip(0.62 + 0.34 * ring_lit(th, 0, 1) * np.where(prof > 0, 1, -0.6) + 0.12 * (1 - np.abs(prof)), 0, 1)))
    for k in range(24):
        if k % 2:
            a = k * TAU / 24
            rv(t, (c[0] + 58.9 * math.cos(a), c[1] + 58.9 * math.sin(a) / ASP), 1.0, "wall", hi=0.9)


NUMS = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


def sectors(t, I):
    """Each numeral's pane is one lamp: pale enamel with the numeral black on it, or lit from behind."""
    free = t.cover_w() < 0.5
    sl = E.bwin([CLOCK], 60, "w")
    x, y = E.XW[sl] - CLOCK[0], E.YW[sl] - CLOCK[1] * ASP
    r, th = np.hypot(x, y), np.degrees(np.arctan2(x, -y)) % 360
    k = np.round(th / 30).astype(int) % 12
    off = np.abs((th - k * 30 + 180) % 360 - 180) * math.pi / 180 * r
    half = 15 * math.pi / 180 * r
    pane = (r > R_SEC0 + 0.6) & (r < R_SEC1 - 0.7) & (half - off > 1.1)
    rim = (r > R_SEC0 - 0.2) & (r < R_SEC1 + 0.2) & ~pane
    v = t.rgb[(slice(sl[0].start * 2, sl[0].stop * 2), slice(sl[1].start * 2, sl[1].stop * 2))]
    m2 = E.scale_mask(rim, 2, 2)
    v[m2] = E.col("coal", 1)
    blank = np.zeros((E.MH, E.MW, 3), np.float32)
    keep, t.rgb = t.rgb, blank
    for n, s in enumerate(NUMS):
        a = math.radians(30 * n)
        h = 12.6 if len(s) < 3 or s in ("XII", "III") else 11.6
        t.roman((CLOCK[0] + 49.4 * math.sin(a), CLOCK[1] - 49.4 * math.cos(a) / ASP), s, h, ramp="wall", v=1.0, angle=30 * n, bold=1.5 if len(s) < 3 else 1.25 if h > 12 else 0.9)
    t.rgb = keep
    ink = blank.reshape(H, 2, W, 2, 3).mean((1, 3, 4))[sl]
    num = pane & (ink > 0.46)
    v[E.scale_mask(num, 2, 2)] = 0.0
    v[E.scale_mask(pane & ~num, 2, 2)] = E.rc("gun", 0.75)
    # a little light of its own along the upper left edge of each pane, always there
    lamp = pane & ~num & free[sl]
    t.label(sl, lamp, I["nums"] + k)


def hour_hand(t, I):
    """Twelve poses, two colours each: the sky it hides, in two shades, or the hand. Narrow at the hub and broad far
    out, so that no two poses want the same pixels."""
    small = E.reduce2(t.rgb)
    sl = E.bwin([CLOCK], 34, "w")
    x, y = E.XW[sl] - CLOCK[0], E.YW[sl] - CLOCK[1] * ASP
    taken = np.zeros(x.shape, bool)
    off, thr = [], np.tile(E.BAYER4, (161, 81))[sl]
    lab = np.full(x.shape, -1)
    for k in range(12):
        a = math.radians(30 * k)
        s, q = x * math.sin(a) - y * math.cos(a), x * math.cos(a) + y * math.sin(a)
        w = np.interp(s, [6, 8, 13, 17, 21, 25, 31.5], [1.9, 1.9, 2.0, 2.9, 5.6, 5.0, 0.0])
        m = (s > 6) & (s < 32) & (np.abs(q) < w) & ~taken & ~((np.abs(x) < 1.0) & (y < 0))
        taken |= m
        px = small[sl][m]
        v = E.oklab(px)[..., 0]
        o = np.argsort(v)
        lo, hi = px[o[:max(1, len(o) // 3)]].mean(0), px[o[-max(1, len(o) // 3):]].mean(0)
        f = ((px - lo) @ (hi - lo)) / max(1e-6, float((hi - lo) @ (hi - lo)))
        lab[m] = 2 * k + (f > 0.25 + 0.5 * thr[m])
        off += [tuple(255 * lo), tuple(255 * hi)]
    on = [(255, 122, 26), (255, 146, 44)]
    fr = [[on[c % 2] if c // 2 == p else off[c] for c in range(24)] for p in range(12)]
    I["hand"] = t.run("hand", 24, fr, 700, "state")
    m = lab >= 0
    t.lab[sl][m] = I["hand"] + lab[m]


def minute_hand(t):
    # the minute hand stands at twelve, thin; and the boss they share
    sl = E.bwin([CLOCK], 40)
    X, Y, r, th = polar(sl, CLOCK)
    s = -Y
    d = np.where((s > -10) & (s < 36.5), np.abs(X) - np.interp(s, [-10, -9, -4, 0, 30, 36.5], [1.6, 2.0, 0.8, 1.0, 1.0, 0.2]), 9)
    t.paint(sl, E.aa(d - 0.5), rc("city", 0.0))


def hub(t):
    sl = E.bwin([CLOCK], 10)
    X, Y, r, th = polar(sl, CLOCK)
    t.paint(sl, E.aa(r - 6.8), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(r - 6.0), rc("brass", np.clip(0.62 - 0.40 * (X * 0.55 + Y * 0.83) / 6, 0, 1)), cover=True)
    t.paint(sl, E.aa(np.abs(r - 3.2) - 0.45), (0.05, 0.03, 0.01))
    t.paint(sl, E.aa(r - 1.5), rc("wall", 0.9))


# =============================================================== the cuckoo
def landing(t):
    """A black slot in the boards with a brass lip: where the bird will stand, and where to hit it."""
    sl = E.mwin(250, 98, 290, 140)
    X, Y = grid(sl)
    d = np.minimum(np.hypot(X - 268, Y - 118 * ASP) - 11.5, E.sd_box(X, Y, 268, 118 * ASP - 6.5, 290, 118 * ASP + 6.5) - 1.5)
    t.paint(sl, E.aa(d - 2.2), (0.01, 0.01, 0.01))
    t.paint(sl, E.aa(d - 1.4), rc("brass", 0.42))
    t.paint(sl, E.aa(d), rc("coal", 0.06))


def cuckoo_house(t):
    """A little chalet on the right wall: shingles, a carved gable, a dark doorway on the side the bird comes out of."""
    pts = [(286, 100), (313, 96), (313, 140), (286, 134)]
    sl = E.mwin(280, 84, 320, 150)
    X, Y = grid(sl)
    d = E.sd_poly(X, Y, lines(pts))
    t.shadow_of(sl, d, a=0.6)
    t.paint(sl, E.aa(d - 1), rc("oak", 0.55 + 0.25 * np.sin(X * 1.6) * 0.3 - 0.010 * (Y - 140)), cover=True)
    for k in range(9):                                                                     # upright boards
        x = 288.5 + 3.0 * k
        t.paint(sl, (np.abs(X - x) < 0.35) * (d < -1) * 1.0, rc("oak", 0.12))
    # the roof: three courses of verdigris shingles
    for k, yy in enumerate((134.5, 129.0, 123.5)):
        dr = np.maximum(np.abs(Y - yy + (X - 299) * 0.17) - 3.6, 285.5 - X)
        dr = np.maximum(dr, d - 1.0)
        u = (X + 2.4 * (k % 2)) / 4.8
        vv = 0.62 - 0.35 * ((u % 1) < 0.16) - 0.14 * (Y - yy + (X - 299) * 0.17 + 3) / 6
        t.paint(sl, E.aa(dr), rc("verd", np.clip(vv, 0, 1)), cover=True)
        t.paint(sl, (np.abs(Y - yy + (X - 299) * 0.17 - 3.4) < 0.5) * (d < 0) * 1.0, (0.01, 0.02, 0.02))
    # the doorway, brass-lipped, and a heart cut above it
    dr = E.sd_box(X, Y, 288, 139, 299, 154) - 2.0
    t.paint(sl, E.aa(dr - 1.5), rc("brass", np.clip(0.7 - (X - 292) * 0.02 - (Y - 142) * 0.02, 0, 1)), cover=True)
    t.paint(sl, E.aa(dr), (0.02, 0.015, 0.02), cover=True)
    for y in (142, 151):
        rv(t, (305.5, y / ASP), 1.7, "brass", cover=True)
    t.paint(sl, E.aa(E.sd_box(X, Y, 302.5, 144, 308.5, 149.5) - 0.3), rc("fire", 0.62), cover=True)       # a lit window
    t.paint(sl, ((np.abs(X - 305.5) < 0.5) | (np.abs(Y - 146.8) < 0.5)) * (E.sd_box(X, Y, 302, 143.5, 309, 150) < 0) * 1.0, rc("oak", 0.1))
    # its weights hang below: fir cones on chains, flat against the wall's foot
    for x, y in ((296, 163), (304, 171)):
        s2 = E.mwin(x - 6, 141, x + 6, y + 14)
        P, Q = grid(s2)
        t.paint(s2, (np.abs(P - x) < 0.8) * (np.sin(Q * 2.2) > -0.4) * (Q < y * ASP - 6), rc("brass", 0.45))
        dc = np.hypot((P - x) * (1.5 + 0.05 * (Q - y * ASP)), (Q - y * ASP) * 0.72) - 6.2
        vv = 0.50 - 0.045 * ((P - x) * 0.55 + (Q - y * ASP) * 0.4) - 0.22 * (((P - x + Q) % 3.4 < 0.8) | ((P - x - Q) % 3.4 < 0.8))
        t.paint(s2, E.aa(dc - 0.9), (0, 0, 0.01))
        t.paint(s2, E.aa(dc), rc("copper", np.clip(vv, 0, 1)))


SEEN = (0, 0, 1, 2, 2, 3, 3, 3)                                          # the poses that stand longest count for more in the fit


def cuckoo_bird(t, n):
    """0 the doors shut, 1 ajar, 2 half out, 3 right out, beak open, on the layout's disc (268, 118)."""
    def fn(X, Y, k):
        k = SEEN[k]
        rgb = np.zeros(X.shape + (3,), np.float32)
        al = np.zeros(X.shape, np.float32)

        def put(d, c, edge=0.8):
            nonlocal rgb, al
            a0 = (E.aa(d - edge) if edge else E.aa(d))[..., None]
            rgb = rgb * (1 - a0) + 0.015 * a0
            a1 = E.aa(d)[..., None]
            rgb = rgb * (1 - a1) + np.asarray(c, np.float32) * a1
            np.maximum(al, a0[..., 0], out=al)
        cy = 118 * ASP
        if k == 0:                                                                          # two leaves in the doorway
            for s in (-1, 1):
                d = E.sd_box(X, Y, 288, cy + 5 + (s - 1) * 4.6 - 0.6, 299, cy + 5 + (s + 1) * 4.6 - 0.6 - 9.2 * 0 - 0.7) - 0.2
                put(d, rc("copper", 0.58), 0.6)
            put(np.hypot(X - 297, Y - cy - 4) - 0.9, rc("brass", 0.9), 0)
            return rgb, al
        gap = 6.0
        for s in (-1, 1):                                                                   # the leaves, swung out against the wall
            y0, y1 = sorted((cy + s * 5.6, cy + s * (6.6 + gap)))
            put(E.sd_box(X, Y, 283.6, y0, 288.4, y1) - 0.4, rc("copper", 0.58))
        if k == 1:                                                                          # an eye in the dark of the door
            put(np.hypot(X - 291.0, Y - cy - 0.5) - 1.7, rc("fire", 0.8), 0)
            return rgb, al
        hx = 267.5 if k == 3 else 288.0
        x, y = X - hx, Y - cy
        if k == 3:                                                                          # the lazy-tongs that push it, a tail
            for j in range(3):
                x0, x1 = 288 - 4.6 * j, 288 - 4.6 * (j + 1)
                for s in (-1, 1):
                    put(E.sd_seg(X, Y, (x0, cy + 3.2 * s + 1), (x1, cy - 3.2 * s + 1)) - 0.7, rc("brass", 0.95), 0)
            put(E.sd_poly(X, Y, [(hx + 3, cy - 2.5), (hx + 11.5, cy - 5.0), (hx + 11.0, cy + 0.5), (hx + 4, cy + 4)]), rc("verd", 0.40))
            body = np.hypot((x - 0.5) * 0.82, y - 1.2) - 6.4
            put(body, rc("verd", 0.75))
            put(np.maximum(body + 0.7, x * 0.45 - y + 2.6), rc("brass", 0.95), 0)
            put(E.sd_poly(X, Y, [(hx - 0.5, cy - 0.5), (hx + 7.5, cy - 1.2), (hx + 2.0, cy + 3.6)]), rc("verd", 0.40), 0)
        head = np.hypot(x + 4.6, y + 4.0) - 4.7
        put(head, rc("verd", 0.75 if k == 3 else 1.0))
        for s in (-1, 1):
            q = E.sd_poly(X, Y, [(hx - 8.4, cy - 4.2 + 1.9 * s), (hx - (14.2 if k == 3 else 12.8), cy - 4.0 + (4.0 if k == 3 else 0.9) * s), (hx - 8.0, cy - 4.0 - 0.2 * s)])
            put(q - 0.35, rc("fire", 0.66) if k == 3 else rc("verd", 1.0), 0.4)
        put(np.hypot(x + 5.4, y + 4.9) - 1.5, (0.01, 0.01, 0.01), 0)
        return rgb, al
    t.animate("cuckoo", E.mwin(244, 100, 302, 136), fn, 8, n, 160, "state", over=True, lit=False)
    x, y = E.XW, E.YW / ASP                                             # small bright things again, so that the fit cannot overlook them
    for part, times in (((x > 252) & (x < 260) & (y > 110) & (y < 119), 16), ((x > 258) & (x < 276) & (y > 109) & (y < 126), 2), ((x > 273) & (x < 285) & (y > 110) & (y < 119), 10)):
        for _ in range(times):
            t.animate("cuckoo", E.mwin(250, 106, 288, 124), fn, 8, n, 160, "state", free=part, over=True, lit=False)


# ================================================================== the owl
def feather(t, base, tip, w, ramp, v0, v1, bend=0.0, cover=True, point=False):
    """One small plate: base and tip (x, line), a quill, engraved barbs, a lit edge."""
    B, P = E.T(base), E.T(tip)
    ln = math.hypot(P[0] - B[0], P[1] - B[1])
    u = ((P[0] - B[0]) / ln, (P[1] - B[1]) / ln)
    sl = E.bwin([base, tip], w * 0.75 + abs(bend) + 4)
    X, Y = grid(sl)
    s = ((X - B[0]) * u[0] + (Y - B[1]) * u[1]) / ln
    q = -(X - B[0]) * u[1] + (Y - B[1]) * u[0] + bend * np.sin(math.pi * np.clip(s, 0, 1))
    k = np.clip((s - 0.45) / 0.55, 0, 1.6)
    prof = (1 - np.clip(k, 0, 1) ** 1.3) if point else np.sqrt(np.clip(1 - k ** 2, 0, 1))
    hw = np.maximum(w / 2 * prof * (0.55 + 0.45 * E.smooth(0, 0.4, s)), 0.01)
    d = norm(np.maximum(np.abs(q) - hw, np.maximum(-s, s - 1) * ln))
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    val = v0 + (v1 - v0) * np.clip(s, 0, 1) + 0.07 * np.sin(TAU * (s * ln - np.abs(q)) / 3.0)
    val = np.where(np.abs(q) < 0.45, val + 0.2, val)
    kb = E.smooth(0, 1.3, -d)
    val = val * kb + (0.45 + 0.5 * lit) * (1 - kb) * (0.6 + 0.4 * np.clip(s, 0, 1))
    t.paint(sl, 0.55 * np.clip(1 - slide(d, 2, 3) / 3, 0, 1), (0.01, 0.005, 0.01))
    t.paint(sl, E.aa(d - 0.7) * 0.95, (0.015, 0.008, 0.012), cover=cover)
    t.paint(sl, E.aa(d), rc(ramp, np.clip(val, 0.02, 1)), cover=cover)


OX, OY = 31.0, 264 * ASP                                                # the middle of her face
EYE_DX, EYE_R = 10.9, 10.0
NICHE = [(8, 230), (40, 242), (46, 268), (42, 314), (8, 338)]
RUN_IN, RUN_OUT = 229.0, 343.0                                          # where the rail goes in behind her, and where it comes out


def owl_floor(t):
    """Round her niche, a fan of long feathers let into the iron: brass wire and verdigris, flat."""
    sl = E.mwin(0, 206, 92, 376)
    X, Y = grid(sl)
    c = (8.0, 288 * ASP)
    x, y = X - c[0], Y - c[1]
    r, th = np.hypot(x, y * 0.86), np.degrees(np.arctan2(y, x))
    step = 11.5
    u = (th / step + 0.5) % 1.0 - 0.5
    end = 72 - 7 * (np.abs(u) * 2) ** 2.4 - 6 * np.abs(np.sin(np.radians(th)))
    on = (r < end) & (np.abs(th) < 78)
    v = 0.40 - 0.30 * np.sign(u) * 0.4 + 0.10 * np.sin(TAU * (r - np.abs(u) * 16) / 5.0) - 0.4 * (r / 72 - 0.6)
    t.paint(sl, on * 0.62, rc("verd", np.clip(v * 0.55, 0, 1)))
    line = on & ((np.abs(np.abs(u) - 0.5) * np.radians(step) * r < 0.5) | (np.abs(u) * np.radians(step) * r < 0.35) | (np.abs(r - end) < 0.8))
    t.paint(sl, line * 0.75, rc("brass", 0.36))


def at(dx, dy):
    """A place on her, true units from the middle of her face, as (x, line)."""
    return (OX + dx, (OY + dy) / ASP)


def owl(t, gear):
    """She fills the niche and stands over its wall, whole. Her floor side follows the wall to within a dozen pixels and
    carries a brass rim light; what overhangs the floor is `overhead`, so a ball that stops at the wall is under her edge."""
    sl = E.mwin(0, 214, 76, 374)
    X, Y = grid(sl)
    niche = lines([(-6, 224)] + NICHE + [(-6, 348)])
    dn = E.sd_poly(X, Y, niche)
    glow = np.exp(-np.hypot(X - 30, Y - 396) / 30)
    halo = np.exp(-np.hypot(X - 31, Y - 292) / 22)
    t.paint(sl, E.aa(dn), rc("wine", np.clip(0.10 + 0.60 * glow + 0.30 * halo + 0.05 * np.sin(X * 1.5), 0, 1)), cover=True)
    w = E.sd_pline(X, Y, lines(NICHE)) - 2.0                                  # the wall, where she leaves any of it to be seen
    t.paint(sl, E.aa(w - 1.0), (0.01, 0.01, 0.015), cover=True)
    t.paint(sl, E.aa(w), C.shade(w, 1.8, "wall", 0.84), cover=True)
    under, t.cover[sl] = t.cover[sl].copy(), 0                                # from here on the cover is HER outline
    x, y = X - OX, Y - OY
    # ---- the leg that works the claw, down past the wall to its hub
    P = lines([(33, 320), (33, 338), (28.5, 357)])
    d, s, side = E.pline_stn(X, Y, P)
    leg = d - 3.1
    band = (s / 4.4) % 1.0
    t.paint(sl, E.aa(leg - 0.9), (0.015, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(leg), rc("brass", np.clip(0.62 - 0.10 * (X - 30) - 0.40 * (band < 0.2), 0.08, 1)), cover=True)
    for a0, a1 in ((-118, -158), (-78, -28), (-52, 6)):
        q = [(28.5, 357 * ASP)] + [(22 + 9.0 * math.cos(math.radians(a0 + (a1 - a0) * f)), 368 * ASP + 9.0 * math.sin(math.radians(a0 + (a1 - a0) * f))) for f in (0, 0.5, 1)]
        d, s, side = E.pline_stn(X, Y, q)
        toe = d - np.interp(s, [0, 8, 20], [2.3, 2.0, 0.8])
        t.paint(sl, E.aa(toe - 0.8), (0.01, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(toe), np.where((s > 11)[..., None], rc("wall", 0.80), rc("brass", 0.72)), cover=True)
    # ---- the wings: the left folded on the niche's side, the right spread a little over the floor
    for k, (b, p, w, ramp) in enumerate((((41, 290), (45, 344), 11, "copper"), ((43, 287), (50, 337), 11, "brass"), ((44, 284), (54, 327), 11, "copper"),
                                         ((45, 281), (57, 315), 11, "brass"), ((46, 278), (58, 302), 11, "copper"))):
        feather(t, b, p, w, ramp, 0.20, 0.62, bend=-3)
    for k, (b, p, w, ramp) in enumerate((((19, 291), (13, 338), 11, "copper"), ((17, 288), (7, 331), 11, "brass"), ((15, 285), (3, 321), 11, "copper"), ((15, 281), (2, 307), 10, "brass"))):
        feather(t, b, p, w, ramp, 0.18, 0.55, bend=2)
    # ---- the breast, scale over scale
    bx, by = X - 30.0, Y - 307 * ASP
    egg = norm(np.hypot(bx / (16.8 - 0.05 * by), by / 28.5) - 1)
    ph_, pw = 5.8, 6.6
    row = np.floor((by + 60) / ph_)
    fy = (by + 60) % ph_
    fx = (bx + 66 + pw / 2 * (row % 2)) % pw - pw / 2
    scal = fy - 2.0 - 3.2 * (1 - (fx / (pw / 2)) ** 2)
    vv = 0.72 - 0.013 * (bx * 0.75 + by * 0.35) + 0.16 * E.smooth(-3.4, -0.6, scal) - 0.12 * np.abs(fx) / 3.3
    vv = np.where(np.abs(scal) < 0.65, 0.10, vv)
    vv = np.where((np.abs(fx) < 0.45) & (scal > 0.6), vv - 0.22, vv)
    t.paint(sl, 0.6 * np.clip(1 - slide(egg, 3, 4) / 4, 0, 1), (0.01, 0.005, 0.01))
    t.paint(sl, E.aa(egg - 1.0), (0.015, 0.008, 0.01), cover=True)
    t.paint(sl, E.aa(egg), rc("brass", np.clip(vv * E.smooth(0.4, -7, egg) + 0.13, 0, 1)), cover=True)
    # ---- the porthole in it
    gx, gy = X - gear.c[0], Y - gear.c[1] * ASP
    q, th = np.hypot(gx, gy), np.arctan2(gy, gx)
    t.paint(sl, E.aa(q - 11.6), (0.015, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(np.abs(q - 9.5) - 1.6), rc("wall", np.clip(ring_lit(th, 0.50, 0.46) * np.where(np.abs(q - 9.5) < 0.5, 0.7, 1), 0, 1)), cover=True)
    for k in range(6):
        a = TAU * k / 6 + 0.3
        rv(t, (gear.c[0] + 9.5 * math.cos(a), gear.c[1] + 9.5 * math.sin(a) / ASP), 0.8, "gun", cover=True)
    t.paint(sl, E.aa(q - 7.9), rc("fire", np.clip(0.10 + 0.05 * gy, 0, 0.35)) * 0.8)
    t.cover[sl][q < 7.7] = 0
    # ---- the head: a ruff of plates, two tufts, a dark skull
    for k in range(27):
        a = math.radians(-32 + 244 * k / 26)
        c_, s_ = math.cos(a), math.sin(a)
        lean = 0.10 * (1 if c_ < 0 else -1)
        feather(t, at(22 * c_, 20 * s_ + 1), at(((31.0 if c_ > 0 else 32.5) + 1.3 * (k % 2)) * math.cos(a + lean), 29.5 * math.sin(a + lean) + 1), 8.2, "copper" if k % 2 else "brass", 0.14, 0.56 if k % 2 else 0.50)
    for s in (-1, 1):
        for (x0, y0), (x1, y1), w, ramp, v1, b in (((22, -14), (29, -37), 11, "copper", 0.50, 2.0), ((15, -19), (20, -43), 11, "copper", 0.58, 2.0), ((19, -16), (26, -46), 10.5, "brass", 0.80, 2.4)):
            tip = at(s * x1, y1)
            feather(t, at(s * x0, y0), tip, w, ramp, 0.22, v1, bend=b * s, point=True)
    skull = norm((np.abs(x) / 24.5) ** 2.4 + (np.abs(y + 1.5) / 23.0) ** 2.2 - 1)
    t.paint(sl, 0.6 * np.clip(1 - slide(skull, 3, 5) / 4, 0, 1), (0.01, 0.005, 0.01))
    t.paint(sl, E.aa(skull - 0.9), (0.015, 0.008, 0.012), cover=True)
    crown = (y + 34) % 5.0
    cx_ = (x + 60 + 2.7 * (np.floor((y + 34) / 5.0) % 2)) % 5.4 - 2.7
    v = 0.44 - 0.011 * (x + y) + 0.10 * (crown > 3.2) - 0.36 * (np.abs(crown - 1.7 - 2.6 * (1 - (cx_ / 2.7) ** 2)) < 0.6)
    t.paint(sl, E.aa(skull), rc("copper", np.clip(v, 0.05, 1)), cover=True)
    # ---- the face: a dish of fine feathers round each eye, pale at the lens and dark at its rim
    for s in (-1, 1):
        ex = x - s * EYE_DX
        r, a = np.hypot(ex, y), np.arctan2(y, ex)
        dish = np.maximum(np.maximum(r - 16.6, -s * x + 0.1), skull + 1.0)
        n = 30
        w = (a * n / TAU) % 1.0
        v = 0.86 - 0.055 * (r - 11.5) - 0.46 * (w < 0.26) * E.smooth(11.4, 13.4, r) - 0.012 * (ex * 0.55 + y * 0.83)
        v = np.where(r > 15.4, 0.90 - 0.026 * (ex * 0.55 + y * 0.83), v)
        t.paint(sl, E.aa(dish - 0.8), (0.015, 0.008, 0.01), cover=True)
        t.paint(sl, E.aa(dish), rc("brass", np.clip(v, 0.05, 1)), cover=True)
        t.paint(sl, E.aa(np.abs(r - 10.7) - 1.35), (0.02, 0.008, 0.008), cover=True)
        t.paint(sl, E.aa(np.abs(r - 11.0) - 0.75), rc("wall", np.clip(ring_lit(a, 0.52, 0.48), 0, 1)), cover=True)
    # ---- the brows: heavy, three plates deep, falling to the beak
    for s in (-1, 1):
        for P, ramp, v in (([(1.0, -12.5), (9, -17.5), (19, -23.5), (27.5, -29.0), (25, -20.5), (17, -15.0), (8, -10.0), (1.4, -5.5)], "copper", 0.52),
                           ([(0.6, -9.5), (8, -14.0), (18, -19.0), (28.0, -23.5), (23, -15.2), (15.5, -11.6), (7, -7.0), (1.2, -2.0)], "brass", 0.86)):
            d = E.sd_poly(X, Y, [(OX + s * px, OY + py) for px, py in P]) - 0.4
            t.paint(sl, 0.55 * np.clip(1 - slide(d, 2, 4) / 3, 0, 1) * (r < 99), (0.01, 0.005, 0.01))
            t.paint(sl, E.aa(d - 0.9), (0.015, 0.008, 0.01), cover=True)
            ln = (x * s * 0.90 - y * 0.45)
            vv = v - (0.12 if s > 0 else 0) - 0.26 * ((ln % 6.4) < 0.9) + 0.05 * ((ln % 6.4) > 4.8)
            t.paint(sl, E.aa(d), C.shade(d, 1.4, ramp, vv), cover=True)
    # ---- the beak: hooked, two facets and a ridge, over a brass cere
    P = spline([(-4.6, -1.0), (0, -6.0), (4.6, -1.0), (4.9, 5.0), (3.0, 11.5), (0.8, 17.5), (-1.6, 12.0), (-4.2, 5.5), (-4.6, -1.0)], 6)
    d = E.sd_poly(X, Y, [(OX + px, OY + py) for px, py in P[:-1]])
    t.paint(sl, 0.65 * np.clip(1 - slide(d, 3, 5) / 4, 0, 1), (0.01, 0.005, 0.01))
    t.paint(sl, E.aa(d - 1.0), (0.01, 0.01, 0.015), cover=True)
    ridge = x - 0.9 * np.clip((y - 4) / 13, 0, 1)
    v = np.where(ridge < 0, 0.90, 0.46) - 0.016 * (y - 4)
    col = rc("wall", np.clip(np.where(np.abs(ridge) < 0.55, 1.0, v), 0.1, 1))
    cere = y < 1.6 - 0.05 * x * x
    col = np.where(cere[..., None], rc("brass", np.clip(v + 0.05, 0, 1)), col)
    col = np.where((np.abs(y - 1.6 + 0.05 * x * x) < 0.5)[..., None], 0.03, col)
    t.paint(sl, E.aa(d), col, cover=True)
    # ---- the other foot, on the wall itself: her perch
    for j in (-1, 0, 1):
        a, b = (26.5 + j * 1.9, 319 * ASP), (26.0 + j * 3.3, 328.0 * ASP - j * 1.6)
        d = E.sd_seg(X, Y, a, b) - 1.35
        t.paint(sl, E.aa(d - 0.8), (0.01, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(d), rc("brass", np.clip(0.80 - 0.05 * (Y - 383), 0.25, 1)), cover=True)
    # ---- her outline: a brass light all down the side she shows the floor
    me = (t.cover[sl] > 0.5) | (np.hypot(X - gear.c[0], Y - gear.c[1] * ASP) < 9)
    right = np.zeros_like(me)
    right[:, :-3] = me[:, 3:]
    low = np.zeros_like(me)
    low[:-2] = me[2:]
    rim = me & (~right | (~low & (X > 40))) & (X > 34) & (Y < 340 * ASP)
    t.rgb[sl][rim] = rc("brass", np.clip(0.86 - 0.12 * (Y / ASP - 230) / 110, 0, 1))[rim]
    tunnels(t)
    me |= t.cover[sl] > 0.5
    t.over_m[sl] |= me & (X > 8) & ((dn > 2.0) | (Y > 338 * ASP)) & (Y < 357 * ASP)
    np.maximum(t.cover[sl], under, out=t.cover[sl])
    t.cover[sl][np.hypot(X - gear.c[0], Y - gear.c[1] * ASP) < 7.7] = 0


def owl_shadow(t):
    """What she throws on the floor, moving wheels and all."""
    sl = E.mwin(0, 214, 90, 372)
    X, Y = grid(sl)
    d = np.minimum(np.hypot((X - 31) * 1.0, Y - 263 * ASP) - 28, E.sd_poly(X, Y, lines([(40, 270), (56, 296), (56, 318), (47, 342), (36, 330)])) - 2)
    t.shadow_of(sl, d, by=(5.0, 7.0), soft=7.0, a=0.68)



def tunnels(t):
    """The rail goes in behind her under one iron arch and comes out from under another."""
    for y0, up in ((RUN_IN, 1), (RUN_OUT, -1)):
        sl = E.bwin([(18, y0)], 18)
        X, Y = grid(sl)
        x, y = X - 18, (Y - y0 * ASP) * up
        d = np.maximum(np.hypot(x, np.maximum(-y - 1.0, 0) * 1.6) - 11.4, np.abs(y) - 4.6)
        t.paint(sl, E.aa(d - 1), (0.01, 0.01, 0.012), cover=True)
        v = 0.70 - 0.018 * x - 0.3 * (np.abs((np.arctan2(x, y + 14) * 9) % 1.0 - 0.5) > 0.42)
        t.paint(sl, E.aa(d), rc("gun", np.clip(v, 0, 1)), cover=True)
        t.paint(sl, E.aa(np.maximum(np.abs(d + 0.9) - 0.6, -9)), rc("gun", 0.98), cover=True)
        t.paint(sl, E.aa(np.maximum(np.abs(x) - 7.6, np.maximum(-y - 5, y + 1.2 - 0.02 * x * x))), (0.0, 0.0, 0.005), cover=True)


# where she looks (in units of how far the eye turns) and how far the upper lid is down (-1 clear, 0 to the middle), a pose
GAZE = [(0, 0, 9), (0, 0.1, 0.10), (0, 0.10, -0.62), (0.62, -0.80, -2), (1.05, 0.04, -2), (0.42, 0.92, -0.12)]
LOOK = (0, 1, 2, 2, 3, 3, 4, 4, 5, 5)                                     # the looks count twice in the fit, the blink once


def owl_eyes(t, n):
    """The whole iris travels: an amber disc in a dark ball, so that where it is NOT tells as much as where it is."""
    def fn(X, Y, k):
        k = LOOK[k]
        rgb = np.zeros(X.shape + (3,), np.float32)
        al = np.zeros(X.shape, np.float32)
        gx, gy, lid = GAZE[k]
        for s in (-1, 1):
            x, y = X - OX - s * EYE_DX, Y - OY
            r = np.hypot(x, y)
            m = r < EYE_R
            q = np.hypot(x - gx * 3.7, y - gy * 3.7)
            c = np.broadcast_to(np.array((0.075, 0.016, 0.02), np.float32), X.shape + (3,))
            iris = np.where(q < 5.6, 0.86, 0.62)
            c = np.where((q < 7.4)[..., None], rc("fire", iris), c)
            c = np.where((q < 3.9)[..., None], 0.012, c)
            if lid > -1.5:
                e = y - (lid * EYE_R if lid < 5 else 6.2 - 0.05 * x * x) - (0.24 * -s * x if 0 > lid else 0)
                c = np.where((e < 0)[..., None], rc("copper", 0.60), c)
                c = np.where((np.abs(e) < 0.8)[..., None], 0.02, c)
                if lid > 5:
                    c = np.where((e > 0.8)[..., None], rc("copper", 0.42), c)
            if k > 1:                                                                         # a lamp in the glass, which stays where it is
                c = np.where((np.hypot(x + 4.6, y + 3.0) < 1.25)[..., None], 1.0, c)
            rgb = np.where(m[..., None], c, rgb)
            al = np.where(m, 1.0, al)
        return rgb, al
    t.animate("owl", E.mwin(8, 250, 56, 278), fn, len(LOOK), n, 700, "state", over=True, lit=False)


# ============================================================ the music box
BOX0, BU, BV = E.T((194, 294)), (72.0, 25.2), (10.0, -56.4)
BLU, BLV = math.hypot(*BU), math.hypot(*BV)


def box_xy(X, Y):
    """Along the box (0..76) and up it (0..57) in true units."""
    x, y = X - BOX0[0], Y - BOX0[1]
    det = BU[0] * BV[1] - BU[1] * BV[0]
    return (x * BV[1] - y * BV[0]) / det * BLU, (BU[0] * y - BU[1] * x) / det * BLV


def box_at(a, b):
    """The other way: (x, line)."""
    return (BOX0[0] + BU[0] * a / BLU + BV[0] * b / BLV, (BOX0[1] + BU[1] * a / BLU + BV[1] * b / BLV) / ASP)


BAR = (11.0, 64.0, 35.2, 8.6)                                        # the barrel: from, to, its middle, its radius


def music_box(t):
    sl = E.mwin(188, 242, 282, 322)
    X, Y = grid(sl)
    a, b = box_xy(X, Y)
    pts = [(276, 268), (204, 248), (194, 294), (266, 316)]
    d = E.sd_poly(X, Y, lines(pts))
    s_ = slide(d, 8, 12)
    t.paint(sl, 0.72 * np.clip(0.5 - s_ / 8, 0, 1), (0.0, 0.0, 0.01))
    ins = d < 1
    g = E.sample(t.n1, np.mod(a * 0.35, 300) * 2, np.mod(b * 2.4 + 200, 700) / E.DY) - 0.5
    t.paint(sl, ins * 1.0, rc("wine", np.clip(0.42 + 0.5 * g + 0.004 * (57 - b), 0, 1)))                       # red lacquer
    # the open lid, seen steeply: its lining, and a painted sun and moon
    lid = (b > 46.5)
    t.paint(sl, (ins & lid) * 1.0, rc("wine", np.clip(0.62 + 0.10 * np.sin(a * 0.9) * 0.4 + 0.02 * (b - 50), 0, 1)))
    t.paint(sl, (ins & (np.abs(b - 46.6) < 1.2)) * 1.0, rc("brass", np.where(b > 46.6, 0.75, 0.30)))
    t.paint(sl, (ins & lid & (E.sd_box(a, b, 6, 49.2, 70, 54.8) > -0.2) & (E.sd_box(a, b, 6, 49.2, 70, 54.8) < 0.7)) * 1.0, rc("brass", 0.62))
    pan = E.sd_box(a, b, 7.5, 49.6, 68.5, 54.6)
    t.paint(sl, E.aa(pan) * ins, rc("verd", 0.18))
    vine = np.abs(b - 52.1 - 1.3 * np.sin((a - 7.5) * TAU / 12.2)) - 0.5
    t.paint(sl, E.aa(np.maximum(vine, pan + 0.4)) * ins, rc("brass", 0.72))
    for k in range(5):
        t.paint(sl, E.aa(np.hypot(a - 10.5 - 13.7 * k, b - 52.1) - 1.7) * ins, rc("brass", 0.95))
    # the well the works stand in
    well = E.sd_box(a, b, 4.5, 11.5, 71.5, 44.5) - 1.0
    gy, gx = np.gradient(well, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    t.paint(sl, E.aa(well - 1.5), rc("brass", np.clip(0.52 - 0.35 * lit, 0, 1)))
    t.paint(sl, E.aa(well), rc("coal", np.clip(0.12 + 0.10 * (b < 22), 0, 1)))
    # the bedplate, engine-turned
    bed = E.sd_box(a, b, 6, 12.5, 70, 24)
    t.paint(sl, E.aa(bed), rc("gun", np.clip(0.52 + C.perlage(a, b, 5.0) * 1.6, 0, 1)))
    # the comb: a steel bar screwed down, and its teeth, longest at the left for the low notes
    comb = E.sd_box(a, b, BAR[0] + 1, 13.5, BAR[1] - 1, 18.2)
    t.paint(sl, E.aa(slide(comb, 2, 3) - 0.6) * 0.7, (0, 0, 0.01))
    pitch = 2.65
    n = int((BAR[1] - BAR[0] - 3) / pitch)
    for k in range(n):
        c0 = BAR[0] + 2.8 + k * pitch
        dt = np.maximum(np.abs(a - c0) - 0.88, np.maximum(16 - b, b - 27.6))
        t.paint(sl, E.aa(dt - 0.45), (0.01, 0.01, 0.02), cover=True)
        t.paint(sl, E.aa(dt), rc("wall", np.clip(0.50 + 0.030 * (b - 16) + 0.16 * ((a - c0) < 0), 0, 1)), cover=True)
    t.paint(sl, E.aa(comb - 0.7), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(comb), C.shade(comb, 1.2, "wall", 0.62 - 0.02 * (a - 37) * 0.3), cover=True)
    for k in range(4):
        rv(t, box_at(BAR[0] + 6 + 13.7 * k, 15.7), 1.4, "brass", cover=True)
    # the front: an inlaid brass line, and the plate the three lamps sit in
    fr = E.sd_box(a, b, 4.5, 3.0, 71.5, 8.6) - 0.5
    t.paint(sl, E.aa(np.abs(fr) - 0.45) * ins, rc("brass", 0.66))
    # the barrel's two cheeks, and the pillar of the fan
    for a0 in (BAR[0] - 3.0, BAR[1] + 3.0):
        ck = E.sd_box(a, b, a0 - 1.8, BAR[2] - 7, a0 + 1.8, BAR[2] + 7.5) - 0.8
        t.paint(sl, E.aa(ck - 0.8), (0.01, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(ck), C.shade(ck, 1.4, "brass", 0.70), cover=True)
        rv(t, box_at(a0, BAR[2]), 1.4, "wall", cover=True)


def barrel(t, n):
    """The pinned barrel, rolling toward the comb. Eight frames bring one row of pins to where the next one was."""
    rng = np.random.default_rng(3)
    a0, a1, bc, R = BAR
    per, pitch = 7.2, 2.65
    cols = int((a1 - a0 - 3) / pitch)
    at = rng.permutation(np.repeat(np.arange(8), 4))[:cols] / 8.0

    def fn(X, Y, k):
        a, b = box_xy(X, Y)
        q = np.clip((b - bc) / R, -1, 1)
        s = np.arcsin(q) * R                                                    # along the skin; + is away from the comb
        v = 0.62 + 0.34 * np.sin(np.arcsin(q) * 0.9 + 0.35) - 0.5 * np.clip(np.abs(q) - 0.72, 0, 1)
        i = np.clip(np.floor((a - a0 - 1.5) / pitch), 0, cols - 1).astype(int)
        da = (a - a0 - 1.5) - (i + 0.5) * pitch
        row = np.floor((s + 40 + k * per / 8) / per - at[i])
        ds = ((s + 40 + k * per / 8) / per - at[i] - row - 0.5) * per
        rgb = rc("copper", np.clip(v * 0.80, 0, 1))
        sh = np.maximum(np.abs(da + 0.2) - 1.0, np.abs(ds + 1.0) - 1.1) < 0
        pin = np.maximum(np.abs(da) - 0.85, np.abs(ds) - 0.95) < 0
        rgb = np.where(sh[..., None], rgb * 0.35, rgb)
        rgb = np.where(pin[..., None], rc("brass", np.clip(v + 0.32, 0, 1)), rgb)
        d = np.maximum(np.abs(b - bc) - R, np.maximum(a0 - a, a - a1))
        rgb = np.where((np.minimum(a - a0, a1 - a) < 1.2)[..., None], rc("brass", np.clip(v, 0, 1)), rgb)
        return rgb, np.maximum(E.aa(d), 0.9 * E.aa(d - 0.9))
    t.animate("barrel", E.mwin(196, 250, 272, 306), fn, 8, n, 90, lit=False)


# ===================================================== the mainspring, the mill
def spring_field(X, Y):
    c = E.T(SPRING)
    x, y = X - c[0], Y - c[1]
    r, th = np.hypot(x, y), np.arctan2(y, x)
    r0, gap, turns = 8.0, 6.7, 3.0
    # the spiral's own angle, counted from the arbor outward; the nearest coil to this pixel
    u = (th / TAU) % 1.0
    j = np.clip(np.round((r - r0) / gap - u), 0, turns - 1)
    rr = r0 + gap * (j + u)
    pos = (j + u) / turns                                                       # 0 at the arbor, 1 at the wall
    return r, th, r - rr, pos


def mainspring(t, I, art=True):
    c = SPRING
    if art:
        sl = E.bwin([c], 46)
        X, Y = grid(sl)
        r, th, dr, pos = spring_field(X, Y)
        t.paint(sl, E.aa(r - 32.6), (0.012, 0.014, 0.02))
        t.paint(sl, E.aa(np.abs(r - 31.4) - 1.5), rc("brass", np.clip(ring_lit(th, 0.42, 0.40), 0, 1)))
        t.paint(sl, E.aa(np.abs(r - 31.4) - 2.0) * (np.abs(np.abs(r - 31.4) - 1.7) < 0.4), (0.01, 0.01, 0.01))
        t.paint(sl, E.aa(np.abs(dr) - 2.9), (0.005, 0.005, 0.01))
        s2 = E.bwin([c], 9)                                                         # the arbor: a brass boss with a square for the key
        X, Y = grid(s2)
        x, y = X - c[0], Y - c[1] * ASP
        q = np.hypot(x, y)
        t.paint(s2, E.aa(q - 6.6), (0.01, 0.01, 0.01), cover=True)
        t.paint(s2, E.aa(q - 5.9), rc("brass", np.clip(0.66 - 0.055 * (x * 0.55 + y * 0.83), 0, 1)), cover=True)
        sq = np.maximum(np.abs(x * 0.8 + y * 0.6), np.abs(-x * 0.6 + y * 0.8)) - 2.3
        t.paint(s2, E.aa(sq - 0.6), rc("brass", 0.15))
        t.paint(s2, E.aa(sq), (0.01, 0.01, 0.01))
        return
    sl = E.bwin([c], 34, "w")
    X, Y = E.XW[sl], E.YW[sl]
    r, th, dr, pos = spring_field(X, Y)
    on = (np.abs(dr) < 2.15) & (r < 30.0) & (r > 6.8) & (pos < 1.0)
    k = np.clip((pos * 12).astype(int), 0, 11)
    gap = np.abs(pos * 12 - np.round(pos * 12)) / 12 * 3 * TAU * r < 0.55                # a hair of dark between one turn and the next
    lab = on & ~gap & (t.lab[sl] == 0) & (t.cover_w()[sl] < 0.5)
    t.label(sl, lab, I["wind"] + k)


def furnace(t):
    """Under the mill: a grate, and the fire that drives everything. Its light is on all that stands near."""
    sl = E.mwin(40, 330, 280, 470)
    X, Y = grid(sl)
    q = np.hypot((X - 158) * 0.8, (Y - 408 * ASP))
    g = np.clip(1 - q / 120, 0, 1) ** 2.0
    v = t.rgb[sl]
    v += g[..., None] * np.array((0.70, 0.21, 0.04)) * (0.22 + 2.8 * v.mean(-1, keepdims=True))
    # the pit between and under the wheels
    d = E.sd_box(X, Y, 138, 372 * ASP, 178, 434 * ASP) - 6
    trench(t, sl, d, "gun", 0.5)
    hot = np.exp(-np.hypot((X - 158) / 16, (Y - 410 * ASP) / 30) ** 2)
    t.paint(sl, E.aa(d) * 1.0, rc("fire", np.clip(0.95 * hot - 0.12, 0, 0.72)) * np.clip(hot * 2.2, 0, 1)[..., None])
    for k in range(9):
        y = (380 + 7 * k) * ASP
        t.paint(sl, (np.abs(Y - y) < 1.5) * (d < -1), rc("coal", 0.12))
        t.paint(sl, (np.abs(Y - y + 1.4) < 0.45) * (d < -1), rc("fire", np.clip(0.25 + 0.5 * hot, 0, 1)))


def flight(t, sl_only=False):
    """The way up: a polished track in the floor between two brass lines, from the mill to the catch."""
    x0, x1 = CHAN
    sl = E.mwin(x0 - 6, 186, x1 + 6, 374)
    X, Y = grid(sl)
    d = np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2
    v = 0.20 + 0.20 * (t.n1[sl] - 0.5) + 0.10 * np.cos((X - 158) / 13 * 1.6) + 0.05 * (t.n3[sl] - 0.5)
    v = np.where((Y % 16.0) < 0.9, 0.05, np.where((Y % 16.0) < 1.8, v + 0.12, v))
    t.paint(sl, E.aa(d - 3.0), (0.01, 0.01, 0.015))
    t.paint(sl, E.aa(d), rc("coal", np.clip(v, 0, 1)))
    t.paint(sl, E.aa(np.abs(d - 1.4) - 0.8), rc("brass", 0.50 - 0.10 * np.sign(X - 158)))


def chevrons(t, I):
    """Arrows up the flight, and the sparks in the nip: six colours that run upward."""
    free = t.cover_w() < 0.5
    sl = E.wwin(140, 184, 178, 374)
    x, y = np.abs(E.XW[sl] - 158), E.YW[sl]
    u = y - x * 0.75
    p = 12.0
    j = np.floor(u / p)
    m = (u % p < 3.4) & (x < 9.5) & (y < 353 * ASP) & (y > 193 * ASP)
    m &= free[sl] & (t.lab[sl] == 0)
    n = t.runs["shaft"]["n"]
    t.label(sl, m, I["shaft"] + (j % n).astype(int))
    sl = E.wwin(136, 372, 180, 440)                                 # the slots of the grate glow by turns, upward
    X, Y = np.abs(E.XW[sl] - 158), E.YW[sl]
    j = np.floor((Y - 376.5 * ASP) / (7 * ASP))
    f = (Y - 376.5 * ASP) % (7 * ASP)
    wide = 5.0 + 9.5 * np.abs(Y - 405 * ASP) / 34                      # narrow where the wheels meet
    m = (f > 2.4) & (f < 6.4) & (X < wide - 0.8) & (j >= 0) & (j < 8) & free[sl] & (t.lab[sl] == 0) & ~t.proud[sl]
    t.label(sl, m, I["shaft"] + (j % n).astype(int))


# ================================================================== the rail
GAUGE = 6.6
D1, D2 = L["displays"]
D1BOX = (D1[0] - 6, D1[1] - 5, D1[0] + 134, D1[1] + 53)


def rail_line(name):
    pts = next(r for r in L["rails"] if r["id"] == name)["pts"]
    p, _ = E.fillet([E.T(q) for q in pts], 11, 7)
    return p


def rail_field(X, Y, P):
    d, s, side = E.pline_stn(X, Y, P)
    wires = np.abs(d - GAUGE) - 1.15
    ties = np.maximum(np.abs((s + 4) % 8 - 4) - 0.75, d - GAUGE)
    return d, s, side, wires, ties


def in_box(X, Y, b):
    return (X > b[0]) & (X < b[2]) & (Y > b[1] * ASP) & (Y < b[3] * ASP)


def rail_shadow(t):
    for name in ("left", "right"):
        P = rail_line(name)
        X, Y = E.XM, E.YM
        d, s, side, w, ties = rail_field(X, Y, P)
        f = np.minimum(w, ties + 0.1)
        m = slide(f, 11, 15)
        t.dim *= 1 - 0.52 * np.clip(0.6 - m / 2.4, 0, 1)


def rails(t):
    X, Y = E.XM, E.YM
    skip = in_box(X, Y, D1BOX) | ((X < 40) & (Y > RUN_IN * ASP) & (Y < RUN_OUT * ASP))
    ends = np.zeros(X.shape, bool)
    for name in ("right", "left"):
        P = rail_line(name)
        d, s, side, wires, ties = rail_field(X, Y, P)
        ln = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(P, P[1:]))
        live = ~skip & (s > 5) & (s < ln - 0.5)
        ends |= (d < 14) & ((s < 21) | (s > ln - 21))
        t.paint(E.FULL, E.aa(ties - 0.7) * live, (0.01, 0.01, 0.015), cover=True)
        t.paint(E.FULL, E.aa(ties) * live, rc("copper", np.clip(0.52 - 0.02 * side * d, 0, 1)), cover=True)
        cl = np.maximum(np.abs((s - 14) % 44 - 22) - 1.9, d - GAUGE - 2.6)                                  # a clamp and its two bolts
        t.paint(E.FULL, E.aa(cl - 0.8) * live, (0.01, 0.01, 0.015), cover=True)
        t.paint(E.FULL, E.aa(cl) * live, rc("gun", np.clip(0.80 - 0.35 * (np.abs(d) < GAUGE - 1), 0, 1)), cover=True)
        t.paint(E.FULL, E.aa(wires - 0.9) * live, (0.01, 0.008, 0.01), cover=True)
        gy, gx = np.gradient(wires, E.DY, E.DX)
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
        v = np.clip(0.80 + 0.26 * lit * np.clip(1 + wires * 0.2, 0, 1), 0, 1)
        t.paint(E.FULL, E.aa(wires) * live, rc("brass", v), cover=True)
        t.over_m |= ((wires < 0.4) | (ties < 0.2) | (cl < 0.2)) & live
    # the catch: the two wires flare out into a horn over the head of the flight
    for s in (-1, 1):
        q = spline([(158 + s * 6.4, 171), (158 + s * 7.4, 176.5), (158 + s * 11.5, 181), (158 + s * 18.5, 184.5)], 8)
        sl = E.bwin(q, 6)
        A, B = grid(sl)
        d = E.sd_pline(A, B, lines(q)) - 1.7
        t.paint(sl, E.aa(d - 0.9), (0.01, 0.008, 0.01), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.6, "brass", 0.92), cover=True)
        t.over_m[sl] |= d < 0.4
        e = (158 + s * 18.5, 184.5)
        rv(t, e, 2.8, "brass", cover=True, hi=0.9)
    t.ends = ends | ((np.abs(X - 158) < 24) & (np.abs(Y - 172 * ASP) < 18 * ASP))


def portals(t):
    """Where the rail goes under the display's housing, and where it comes out."""
    for c, a in (((265.0, 188.5), 70), ((302.0, 243.5), 80)):
        sl = E.bwin([c], 16)
        X, Y = grid(sl)
        x, y = X - c[0], Y - c[1] * ASP
        up = 1 if a == 70 else -1
        d = np.maximum(np.abs(x) - 9.0, np.abs(y) - 3.6)
        t.paint(sl, E.aa(d - 1), (0.01, 0.01, 0.012), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.6, "brass", 0.66), cover=True)
        t.paint(sl, E.aa(np.maximum(np.abs(x) - 5.6, np.abs(y + up * 2.0) - 2.4)), (0.01, 0.01, 0.012), cover=True)
        for s in (-1, 1):
            rv(t, (c[0] + s * 7.4, c[1] + up * 0.8), 1.1, "wall", cover=True)


def trapdoors(t, I):
    """A hatch in the rail: brass bars across it, or a black hole between two burning marks."""
    for r in L["rails"]:
        for q in r["traps"]:
            P = rail_line(r["id"])
            sl = E.bwin([(q["x"], q["y"])], 22, "w")
            X, Y = E.XW[sl], E.YW[sl]
            c = E.T((q["x"], q["y"]))
            d0, s0, _ = E.pline_stn(np.array([[c[0]]]), np.array([[c[1]]]), P)
            d, s, side = E.pline_stn(X, Y, P)
            ds = np.abs(s - s0[0, 0])
            ms = (slice(sl[0].start * 2, sl[0].stop * 2), slice(sl[1].start * 2, sl[1].stop * 2))
            Xm, Ym = grid(ms)
            dm, sm, sdm = E.pline_stn(Xm, Ym, P)
            fr = np.maximum(dm - 10.2, np.abs(sm - s0[0, 0]) - 12.6)
            t.paint(ms, E.aa(fr - 0.9), (0.01, 0.01, 0.012), cover=True)
            t.paint(ms, E.aa(fr), C.shade(fr, 1.4, "gun", 0.62), cover=True)
            t.paint(ms, E.aa(np.maximum(dm - 7.0, np.abs(sm - s0[0, 0]) - 9.4)), (0.0, 0.0, 0.0), cover=True)
            for a in (-1, 1):
                t.paint(ms, E.aa(np.hypot(np.abs(dm) - 8.6, sm - s0[0, 0] - a * 10.8) - 0.9), rc("wall", 0.8))
            t.over_m[ms] |= fr < 0.4
            i = I["trap" + q["id"]]
            hatch = (d < 6.4) & (ds < 8.8)
            slot = (np.abs((s - s0[0, 0]) % 3.6 - 1.8) < 0.62) & (d < 4.8)
            t.label(sl, hatch & ~slot, i)
            t.label(sl, (d > 7.4) & (d < 9.6) & (ds < 8.4), i + 1)


def points(t, I):
    """The blade at the fork and the lever over it: lit whichever way it is set."""
    f = 158, 171.5
    for k, end in enumerate(((150.4, 156.5), (165.6, 156.5))):
        sl = E.wwin(140, 150, 176, 178)
        X, Y = E.XW[sl], E.YW[sl]
        d = E.sd_seg(X, Y, E.T(f), E.T(end)) - 2.0
        other = E.sd_seg(X, Y, E.T(f), E.T(((165.6, 156.5), (150.4, 156.5))[k])) - 2.0
        t.label(sl, (d < 0) & (other > 0), I["points"] + k)
    # the lever's box, in the crotch of the fork
    c = (158, 141)
    sl = E.bwin([c], 15)
    X, Y, r, th = polar(sl, c)
    t.paint(sl, E.aa(r - 11.4), (0.01, 0.01, 0.012), cover=True)
    t.paint(sl, E.aa(r - 10.4), rc("brass", np.clip(ring_lit(th, 0.55, 0.40), 0, 1)), cover=True)
    t.paint(sl, E.aa(r - 8.4), (0.02, 0.02, 0.03), cover=True)
    sl = E.bwin([c], 12, "w")
    X, Y = E.XW[sl] - c[0], E.YW[sl] - c[1] * ASP
    for k, s in enumerate((-1, 1)):
        x = X * s
        a = (x > 0.9) & (np.abs(Y) < (8.2 - x) * 0.92) & (x < 8)
        t.label(sl, a, I["points"] + k)


# ============================================================ glass and lamps
def housing(t, x, y, ramp="gun", trim="brass"):
    """A display's frame: iron, a brass lip, four screws; and a lamp-black glass."""
    sl = E.mwin(x - 9, y - 8, x + 137, y + 57)
    X, Y = grid(sl)
    d = E.sd_box(X, Y, x - 4, (y - 3.4) * ASP, x + 132, (y + 51.4) * ASP) - 1.4
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 5, 8) / 6, 0, 1), (0, 0, 0.01))
    t.paint(sl, E.aa(d - 1.0), (0.01, 0.01, 0.015), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.5, ramp, 0.42), cover=True)
    q = E.sd_box(X, Y, x - 1.6, (y - 1.4) * ASP, x + 129.6, (y + 49.4) * ASP)
    t.paint(sl, E.aa(q), rc(trim, np.where(np.minimum(X - x, Y - y * ASP) < 0.5, 0.36, 0.80)), cover=True)
    t.paint(sl, E.aa(E.sd_box(X, Y, x - 0.5, (y - 0.5) * ASP, x + 128.5, (y + 48.5) * ASP)), (0.03, 0.015, 0.0), cover=True)


def wish_eye(t, p, i):
    """An owl's eye let into the floor: an almond of amber with a slit in it."""
    sl = E.bwin([p], 14)
    X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1] * ASP
    d = np.maximum(np.hypot(X, Y + 7.5) - 12.2, np.hypot(X, Y - 7.5) - 12.2)
    t.paint(sl, E.aa(d - 2.8), (0.01, 0.01, 0.015))
    gy, gx = np.gradient(d, E.DY, E.DX)
    t.paint(sl, E.aa(d - 2.0), rc("brass", np.clip(0.55 + 0.45 * (gx * C.LIGHT[0] + gy * C.LIGHT[1]), 0, 1)))
    t.paint(sl, E.aa(d - 0.3), (0.02, 0.01, 0.0))
    sl = E.bwin([p], 14, "w")
    X, Y = E.XW[sl] - p[0], E.YW[sl] - p[1] * ASP
    d = np.maximum(np.hypot(X, Y + 7.5) - 12.2, np.hypot(X, Y - 7.5) - 12.2)
    slit = np.abs(X) < 1.3 * (1 - (Y / 5.5) ** 2) + 0.35
    t.label(sl, (d < -0.4) & ~slit, i)


def note_lamp(t, p, i):
    sl = E.bwin([p], 7)
    X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1] * ASP
    r = np.hypot(X, Y)
    t.paint(sl, E.aa(r - 4.6), (0.01, 0.005, 0.01), cover=True)
    t.paint(sl, E.aa(r - 4.0), rc("brass", np.clip(0.62 - 0.10 * (X * 0.55 + Y * 0.83), 0, 1)), cover=True)
    sl = E.bwin([p], 7, "w")
    t.label(sl, np.hypot(E.XW[sl] - p[0], E.YW[sl] - p[1] * ASP) < 2.9, i)


def back_lamp(t, p, i):
    """A turn-back in hand: an arrow going round the wrong way."""
    sl = E.bwin([p], 11)
    X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1] * ASP
    r = np.hypot(X, Y)
    t.paint(sl, E.aa(r - 8.8), (0.005, 0.005, 0.01), cover=True)
    t.paint(sl, E.aa(r - 8.0), rc("gun", np.clip(0.55 - 0.05 * (X * 0.55 + Y * 0.83), 0, 1)), cover=True)
    t.paint(sl, E.aa(r - 6.8), (0.01, 0.015, 0.02), cover=True)
    sl = E.bwin([p], 11, "w")
    X, Y = E.XW[sl] - p[0], E.YW[sl] - p[1] * ASP
    r, th = np.hypot(X, Y), np.degrees(np.arctan2(Y, X)) % 360                          # 270 is the top
    arc = (np.abs(r - 4.0) < 1.15) & ~((th > 200) & (th < 262))
    head = (X > -4.4 - 0.4) & (X < 0.6) & (np.abs(Y + 4.0) < (X + 4.8) * 0.8)
    t.label(sl, arc | head, i)


def keys(t, I):
    """Six winding keys in the walls, each a lit plate and an arrow let into the floor before it."""
    n = 0
    for w in L["walls"]:
        if w["id"] != "key":
            continue
        (x, y0), (_, y1) = w["a"], w["b"]
        s = 1 if x > 160 else -1
        sl = E.mwin(x - 10, y0 - 5, x + 10, y1 + 5)
        X, Y = grid(sl)
        d = np.minimum(E.sd_seg(X, Y, E.T(w["a"]), E.T(w["b"])) - w["r"],                 # wide, back into the masonry, to show past the rail
                       E.sd_box(X, Y, *sorted((x, x + s * 8.0))[:1], y0 * ASP - 3.4, *sorted((x, x + s * 8.0))[1:], y1 * ASP + 3.4))
        t.paint(sl, E.aa(d - 0.9), (0.01, 0.008, 0.01), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.5, "brass", 0.70), cover=True)
        ws = E.wwin(x - 10, y0 - 5, x + 10, y1 + 5)
        t.label(ws, (np.abs(E.XW[ws] - x - s * 4.6) < 2.6) & (np.abs(E.YW[ws] - (y0 + y1) / 2 * ASP) < (y1 - y0) / 2 * ASP - 0.4) & (t.over_w[ws] < 0.5), I["keys"] + n)
        ax = x - s * 25
        m2 = E.bwin([(ax, (y0 + y1) / 2)], 12)
        A, B = E.XM[m2] - ax, E.YM[m2] - (y0 + y1) / 2 * ASP
        tri = E.sd_poly(A * s, B, [(-5, -5.4), (5.5, 0), (-5, 5.4), (-2.4, 0)])
        t.paint(m2, E.aa(tri - 1.9) * 0.95, (0.01, 0.01, 0.012))
        t.paint(m2, E.aa(np.abs(tri - 0.8) - 0.55), rc("brass", 0.42))
        ws = E.bwin([(ax, (y0 + y1) / 2)], 12, "w")
        A, B = E.XW[ws] - ax, E.YW[ws] - (y0 + y1) / 2 * ASP
        tri = E.sd_poly(A * s, B, [(-5, -5.4), (5.5, 0), (-5, 5.4), (-2.4, 0)])
        t.label(ws, (tri < 0) & (t.cover_w()[ws] < 0.5), I["keys"] + n)
        n += 1


# ================================================================= the foot
LEDGE = [(0, 431), (30, 431), (44, 440), (92, 444), (128, 443), (138, 437), (178, 437), (188, 443), (224, 444), (268, 440), (286, 430), (320, 430)]


def ledge(Y, X):
    """True units below the broken edge of the iron floor (negative on it)."""
    xs, ys = zip(*LEDGE)
    return Y - np.interp(X, xs, ys) * ASP


def lip(t):
    """That edge: a rolled iron lip with bolts, and its shadow on the wheels below."""
    sl = E.mwin(0, 420, 320, 466)
    X, Y = grid(sl)
    d = norm(ledge(Y, X))
    t.dim[sl] *= np.where(d > 0, 1 - 0.72 * np.clip(1 - d / 15, 0, 1), 1)
    t.paint(sl, E.aa(np.abs(d + 1.5) - 2.6), (0.01, 0.01, 0.015), cover=True)
    t.paint(sl, E.aa(np.abs(d + 1.5) - 1.9), rc("gun", np.clip(0.62 - 0.22 * (d + 1.5), 0, 1)), cover=True)
    for (x0, y0), (x1, y1) in zip(LEDGE, LEDGE[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 13))
        for k in range(n):
            f = (k + 0.5) / n
            rv(t, (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - 5.0), 1.2, "gun", hi=0.75)


APRON = [(-2, 466), (8, 470), (18, 506), (44, 548), (113, 590.6), (118, 604), (122, 642), (-2, 642)]


def apron(t):
    """Left of the slope: a corner of the works' iron casing, with the gauge no one heeds."""
    sl = E.mwin(0, 460, 128, 640)
    X, Y = grid(sl)
    d = E.sd_poly(X, Y, lines(APRON))
    n = t.n1[sl]
    v = 0.42 + 0.5 * (n - 0.5) + 0.12 * (t.n3[sl] - 0.5) - 0.0008 * (Y - 600)
    v = np.where((np.abs((X * 0.55 + Y) % 46) < 0.9), 0.05, v)
    v = np.where((np.abs((X * 0.55 + Y) % 46 - 1.5) < 0.6), v + 0.14, v)
    t.paint(sl, E.aa(d - 1), (0.01, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(d), rc("plate", np.clip(v, 0, 1)), cover=True)
    in_ = np.abs(d + 9.5) - 0.5
    t.paint(sl, E.aa(in_) * (d < 0) * (X > 5) * (Y < 630 * ASP), rc("plate", 0.1))
    for k in range(9):
        f = k / 8
        p = (13 + f * 82, 512 + f * 78 + 9 * math.sin(f * 2.6))
        rv(t, p, 1.5, "plate", hi=1.0)
    for k, (x, y, w_) in enumerate(((12, 530, "12"), (12, 537, "X 12"), (12, 548, "144"))):          # someone's sum, in chalk
        t.text(x, y, w_, rc("wall", 0.72), E.F3, 0.55)
    t.paint(sl, ((np.abs(Y - 544.8 * ASP) < 0.6) & (X > 11) & (X < 28)) * 0.5, rc("wall", 0.7))
    u = (np.abs(d + 5.0) < 2.6) & (X > 24) & (Y > 520 * ASP) & (Y < 592 * ASP)                    # a warning along the slope
    t.paint(sl, u * 0.95, np.where((((X + Y * 0.45) % 9) < 4.5)[..., None], rc("fire", 0.36), rc("coal", 0.05)))
    # the gauge
    c = (31, 578)
    sl = E.bwin([c], 22)
    X, Y, r, th = polar(sl, c)
    t.paint(sl, 0.6 * np.clip(1 - (np.hypot(X - 2.5, Y - 4) - 18) / 5, 0, 1), (0, 0, 0))
    t.paint(sl, E.aa(r - 18.6), (0.01, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(r - 17.6), rc("brass", np.clip(ring_lit(th, 0.55, 0.42) - 0.35 * (np.abs(r - 15.6) < 0.7), 0, 1)), cover=True)
    t.paint(sl, E.aa(r - 14.2), rc("brass", np.clip(0.93 - 0.02 * r + 0.004 * (X + Y) * -1, 0, 1)), cover=True)
    deg = (np.degrees(th) - 135) % 360
    t.paint(sl, (np.abs(r - 11.6) < 1.6) * (deg > 200) * (deg < 270) * 1.0, rc("fire", 0.45))
    tick = np.abs((deg / 22.5 + 0.5) % 1 - 0.5) * math.radians(22.5) * r < 0.6
    t.paint(sl, (tick & (r > 9.6) & (r < 13) & (deg <= 271)) * 1.0, (0.05, 0.03, 0.02))
    a = math.radians(135 + 236)
    s, q = X * math.cos(a) + Y * math.sin(a), np.abs(-X * math.sin(a) + Y * math.cos(a))
    t.paint(sl, E.aa(np.where((s > -4) & (s < 11.5), q - np.interp(s, [-4, 11.5], [1.5, 0.3]), 9)), (0.04, 0.02, 0.02))
    t.paint(sl, E.aa(r - 2.2), rc("copper", 0.5))
    # the plate with the name on it
    x0, y0, w, h = 40, 609, 66, 20
    sl = E.mwin(x0 - 6, y0 - 6, x0 + w + 6, y0 + h + 6)
    X, Y = grid(sl)
    d = E.sd_box(X, Y, x0, y0 * ASP, x0 + w, (y0 + h) * ASP) - 1
    t.paint(sl, E.aa(d - 1), (0.01, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.6, "brass", 0.42 + 0.05 * np.sin(Y * 3)), cover=True)
    t.text(x0 + w // 2 + 1, y0 + 4, "OVERWOUND", rc("brass", 0.05), E.F5, centre=True, sy=2)
    t.text(x0 + w // 2, y0 + 3, "OVERWOUND", rc("brass", 1.0), E.F5, centre=True, sy=2)
    for x in (x0 + 2.5, x0 + w - 2.5):
        for y in (y0 + 2.5, y0 + h - 2.5):
            rv(t, (x, y), 1.0, "wall")


def drain(t):
    """Between the flippers the wheels stop, and there is only the shaft."""
    sl = E.mwin(96, 590, 224, 640)
    X, Y = grid(sl)
    d = norm(np.hypot((X - 160) / 41, (Y - 660 * ASP) / 47) - 1)
    ph = np.arctan2(Y - 660 * ASP, X - 160)
    t.paint(sl, E.aa(d - 5.0), (0.005, 0.006, 0.01), cover=True)
    t.paint(sl, E.aa(np.abs(d - 2.4) - 2.0), rc("plate", np.clip(0.55 + 0.38 * np.sin(ph - 0.9) * -1, 0, 1)), cover=True)
    t.paint(sl, E.aa(d), rc("deep", np.clip(0.55 + d / 26, 0, 1)), cover=True)
    for k in range(1, 5):
        t.paint(sl, (np.abs(d + 5.5 * k) < 0.7) * 1.0, rc("deep", np.clip(0.9 - 0.2 * k, 0, 1)))
    for k in range(9):
        a = -math.pi * (0.13 + 0.74 * k / 8)
        rv(t, (160 + 43.6 * math.cos(a), 660 + 49.6 * math.sin(a) / ASP), 1.4, "plate", cover=True, hi=1.0)


def shaft_rings(t, I):
    """Down in it, a glimmer that goes round and sinks."""
    sl = E.wwin(100, 600, 220, 640)
    d = norm(np.hypot((E.XM - 160) / 41, (E.YM - 660 * ASP) / 47) - 1)[::2, ::2][sl]
    for k in range(4):
        t.label(sl, (np.abs(d + 5.5 + 5.0 * k) < 0.75) & (t.lab[sl] == 0), I["shaftlow"] + k)


def blueprint(t):
    """Pinned to the boards by the door: what it was meant to be."""
    c = (284, 52)
    sl = E.bwin([c], 44)
    X, Y = grid(sl)
    a = 0.11
    x, y = (X - c[0]) * math.cos(a) + (Y - c[1] * ASP) * math.sin(a), -(X - c[0]) * math.sin(a) + (Y - c[1] * ASP) * math.cos(a)
    d = E.sd_box(x, y, -18.5, -33, 18.5, 33)
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 3, 5) / 4, 0, 1), (0, 0, 0))
    t.paint(sl, E.aa(d), rc("sky", np.clip(0.20 + 0.10 * (t.n1[sl] - 0.5) - 0.0012 * y + 0.05 * ((np.abs(x) % 9.0) < 0.5), 0, 1)))
    ink = lambda f, v=0.80: t.paint(sl, E.aa(f) * (d < -1), rc("sky", v))                                  # noqa: E731
    ink(np.abs(d + 2.6) - 0.45, 0.62)
    r_, th = np.hypot(x, y + 11), np.arctan2(y + 11, x)
    ink(np.abs(r_ - 11.5 - 1.1 * np.sign(np.sin(th * 14))) - 0.5)
    ink(np.abs(r_ - 3.2) - 0.5)
    ink(np.maximum(np.abs(np.sin(th * 3)) * r_ - 0.6, np.maximum(3.2 - r_, r_ - 9.5)), 0.6)
    ink(np.maximum(np.abs(np.hypot(x - 5, y - 14) - 5.0) - 0.5, -99), 0.8)
    ink(np.maximum(np.abs(x + 7) - 0.45, np.abs(y - 13) - 9), 0.6)
    for k in range(4):
        ink(np.maximum(np.abs(y - 6 - 4.6 * k) - 0.45, np.abs(x + 9.5) - 4.5 + k), 0.55)
    ink(np.maximum(np.abs(y - 25.5) - 0.7, np.abs(x) - 12), 0.75)
    for px, py in ((-16, -31), (16, -31), (-16, 31)):
        p = (c[0] + px * math.cos(a) - py * math.sin(a), c[1] + (px * math.sin(a) + py * math.cos(a)) / ASP)
        rv(t, p, 1.5, "brass", hi=1.0)


def pawl(t, I):
    """The catch that stands up between the flippers when it is overwound."""
    c = E.T((160, 622))
    sl = E.wwin(144, 612, 178, 634)
    X, Y = E.XW[sl] - c[0], E.YW[sl] - c[1]
    r = np.hypot(X, Y)
    slot = E.sd_box(X, Y, -11, -2.2, 11, 2.2) - 1.5
    ms = (slice(sl[0].start * 2, sl[0].stop * 2), slice(sl[1].start * 2, sl[1].stop * 2))
    A, B = E.XM[ms] - c[0], E.YM[ms] - c[1]
    t.paint(ms, E.aa(E.sd_box(A, B, -11, -2.2, 11, 2.2) - 3.4), rc("plate", 0.62), cover=True)
    t.paint(ms, E.aa(E.sd_box(A, B, -11, -2.2, 11, 2.2) - 2.2), (0.0, 0.0, 0.0), cover=True)
    head = r < 4.4
    t.label(sl, (slot < 0) & (np.abs(Y) < 1.9) & ~head & (np.abs(X) < 9.6), I["pawl"])           # lying in its slot
    t.label(sl, head, I["pawl"] + 1)
    t.label(sl, head & (np.hypot(X + 1.2, Y + 1.5) < 1.7), I["pawl"] + 2)
    t.label(sl, (r >= 4.4) & (r < 5.8), I["pawl"] + 3)


# ================================================================ the walls
def walls(t):
    X, Y = E.XM, E.YM
    groups = {}
    for w in L["walls"]:
        if w["id"] == "key":
            continue
        a, b = w["a"], w["b"]
        box = 190 < a[0] < 280 and 240 < a[1] < 320
        nook = a[0] > 284 and b[0] > 284 and 90 < a[1] < 141
        ramp = "brass" if w["r"] == 1.5 or box or nook else "wall"
        groups.setdefault((ramp, w["r"], box), []).append((a, b))
    for (ramp, r, box), segs in groups.items():
        d = np.full(X.shape, 99.0, np.float32)
        for a, b in segs:
            sl = E.bwin([a, b], 12)
            d[sl] = np.minimum(d[sl], E.sd_seg(X[sl], Y[sl], E.T(a), E.T(b)) - r)
        t.dim *= 1 - 0.55 * np.clip(0.7 - slide(d, 4, 6) / 5, 0, 1) * (slide(d, 4, 6) < 20)
        t.wall_jobs.append((d, ramp, r))


def outside(t):
    """Beyond the side walls: the tower's stone, and a strip of iron."""
    for x0, x1 in ((0, 7), (313, 320)):
        sl = E.mwin(x0, 0, x1, 640)
        X, Y = grid(sl)
        row = np.floor(Y / 14.0)
        v = 0.40 + 0.35 * (np.mod(np.sin(row * 12.9 + x0) * 4375.5, 1) - 0.5) + 0.3 * (t.n2[sl] - 0.5)
        v = np.where(Y % 14 < 1.0, 0.04, np.where(Y % 14 < 2.0, v + 0.14, v))
        t.paint(sl, np.ones(X.shape), rc("coal", np.clip(v, 0, 1)), cover=True)
    sl = E.mwin(0, 0, 320, 48)
    X, Y = grid(sl)
    d = -E.sd_poly(X, Y, lines([(8, 60), (8, 40), (22, 18), (46, 8), (288, 8), (306, 20), (312, 44), (312, 60)]))
    d = np.where(Y > 47 * ASP, 9, d)
    v = 0.34 + 0.4 * (t.n1[sl] - 0.5) + 0.16 * (((X + Y * 0.5) % 24) < 1.2) * -1
    t.paint(sl, E.aa(d - 0.5) * (Y < 47 * ASP), rc("coal", np.clip(v, 0, 1)), cover=True)


# ================================================================== scenes
def lum(c):
    return (0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0


def grade(stops, keep, gain=1.0, sat=1.0, power=0.75, warm=0.0, above=0.25):
    """A mood: every colour goes part of the way to a gradient by its own brightness. warm: how much of an
    orange or a yellow is let off, and `above` how strong an orange it must be."""
    def f(c):
        c = tuple(min(255.0, max(0.0, v)) for v in c)
        y = lum(c)
        g = K.grad(stops, min(1, y ** power * 1.02))
        w = warm * min(1.0, max(0.0, (c[0] - c[2]) / (max(c) + 12.0) - above) * 0.45 / (1 - above) * 4) * min(1.0, y * 3.2)
        s_ = sat + (1 - sat) * min(1.0, w * 1.3)
        c2 = tuple(255 * y + (v - 255 * y) * s_ for v in c)
        k = min(1.0, keep + w)
        return tuple(min(255, max(0, gain * (k * c2[i] + (1 - k) * g[i]))) for i in range(3))
    return f


MOODS = {
    "king": grade([(2, 1, 3), (20, 3, 5), (62, 8, 7), (128, 24, 8), (204, 66, 16), (250, 146, 58), (255, 230, 176)], 0.22, 0.92, 1.1, 0.86),
    "green": grade([(3, 9, 16), (7, 30, 40), (14, 66, 72), (38, 118, 106), (98, 178, 144), (180, 230, 190), (242, 255, 238)], 0.10, 1.0, 0.9),
    "back": grade([(12, 10, 24), (28, 26, 48), (54, 52, 82), (92, 92, 126), (144, 146, 176), (204, 206, 224), (250, 250, 255)], 0.06, 1.0, 0.25, warm=0.85, above=0.42),
    "overwound": grade([(14, 4, 24), (52, 8, 46), (128, 16, 44), (222, 62, 14), (255, 146, 24), (255, 222, 104), (255, 255, 232)], 0.30, 1.12, 1.25, 0.62),
}
SKIES = {
    "king": ([(20, 4, 16), (44, 8, 22), (84, 16, 24), (136, 32, 22), (194, 62, 24), (236, 110, 36), (255, 170, 72), (255, 226, 150)], [(8, 2, 8), (22, 6, 14), (52, 12, 20)]),
    "green": ([(6, 12, 40), (10, 24, 62), (18, 42, 88), (34, 68, 114), (62, 104, 142), (108, 150, 172), (170, 204, 206), (232, 246, 232)], [(4, 8, 24), (10, 22, 46), (24, 48, 78)]),
    "back": ([(34, 22, 66), (54, 40, 96), (82, 66, 126), (116, 98, 154), (152, 138, 180), (188, 180, 206), (220, 216, 230), (248, 246, 252)], [(20, 14, 42), (40, 32, 70), (74, 64, 108)]),
    "overwound": ([(30, 4, 52), (68, 8, 76), (124, 14, 84), (186, 30, 72), (238, 74, 44), (255, 140, 30), (255, 208, 52), (240, 255, 140)], [(16, 2, 26), (36, 6, 42), (78, 14, 60)]),
}


def mooded(t, sid):
    f = MOODS[sid]
    sky, city = SKIES[sid]
    art = [f(c) for c in E.TABLE[:48]] + list(sky) + list(city) + [f(c) for c in TOP[2][1]]
    return f, art, [f(c) for c in t.low_art]


def through_glass(frames, art):
    """The hand's colours: where they are the sky, they follow the sky."""
    F = np.array(frames, np.float32)
    names = [48 + k for k in range(11)]
    keep = [E.RAMP0["fire"] + k for k in range(5)] + [0]
    use = names + keep
    old = E.oklab(np.array(E.TABLE, np.float32)[use] / 255.0)
    new = np.array([art[k] for k in names] + [E.TABLE[k] for k in keep], np.float32)
    q = E.oklab(F.reshape(-1, 3) / 255.0)
    w = 1.0 / (((q[:, None] - old[None]) ** 2).sum(-1) + 2e-5) ** 2
    return [[tuple(c) for c in f] for f in ((w @ new) / w.sum(1, keepdims=True)).reshape(F.shape)]


def scenes(t):
    """Colour only: the page itself runs every cycle backwards while time turns back, and at double speed when overwound."""
    t.scene("work", "The workshop", "The spring is slack. Shoot the mill, the keys and the spinner to wind it.")
    notes = dict(king=("Mountain King", "The box plays In the Hall of the Mountain King: the fire is drawn up, and everything pays double."),
                 green=("Greensleeves", "The box plays Greensleeves: the furnace is banked, and moonlight comes in at the clock."),
                 back=("Turning back", "Time runs backwards. Every wheel turns the other way and the ball comes up out of the drain."),
                 overwound=("Overwound!", "Twelve turns: everything runs at double speed until the spring lets go."))
    for sid, (label, note) in notes.items():
        f, art, low = mooded(t, sid)
        runs = {}
        for n, r in t.runs.items():
            if r["kind"] == "lamp":
                continue
            fr = r["frames"] if n not in ("hand",) else through_glass(r["frames"], art)
            if n != "hand" and n not in ("points", "trapbox", "trapclaw", "pawl", "owl"):
                fr = [[f(c) for c in p] for p in fr]
            elif n == "owl":
                g = MOODS[sid]
                fr = [[tuple(0.80 * a + 0.20 * b for a, b in zip(c, g(c))) for c in p] for p in fr]
            if sid == "green" and n == "shaft":
                fr = [[tuple(0.62 * v for v in c) for c in p] for p in fr]
            runs[n] = (fr, r["ms"] * {"king": 0.8, "green": 1.25}.get(sid, 1))
        t.scene(sid, label, note, runs=runs, art=art, art_low=low)


def events(t):
    sh = t.runs["shaft"]
    n = sh["n"]
    hot = [(255, 252, 226), (255, 214, 110), (255, 140, 34), (170, 56, 10)]
    fr = []
    for f in range(18):                                               # a run of white fire up the flight, three times and dying
        amp = max(0.0, 1 - f / 17)
        fr.append([K.lerp(sh["frames"][f % n][k], hot[min(3, (k + f) % n)], amp * float((k + f) % n < 4)) for k in range(n)])
    w = t.runs["wind"]
    turn = [[K.lerp(w["off"][k], (255, 250, 220) if abs(f - k) < 2 else w["on"][k], float(k <= f)) for k in range(12)] for f in range(14)]
    t.event("throw", "The mill throws", dict(shaft=(fr, 45), wind=(turn, 58)), "The wheels have it, and it goes up the flight as hard as you have wound them.")
    ck = t.runs["cuckoo"]["frames"]
    t.event("cuckoo", "The cuckoo", dict(cuckoo=([ck[k] for k in (0, 1, 2, 3, 3, 3, 3, 2, 3, 3, 3, 3, 2, 1, 0)], 150)), "Three wishes granted. Hit it before it goes in and a turn back is yours.")
    q = t.runs["wish"]
    t.event("wishes", "Three wishes", dict(wish=([[K.lerp(q["off"][k], (255, 236, 150), 1.0 if f % 3 == k else 0.0) for k in range(3)] for f in range(15)], 90)),
            "The clock, the box and the mill: she has had all she looked at.")


# ================================================================= flippers
def bat(X, Y, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    d = np.hypot(X - a[0] - f * vx, Y - a[1] - f * vy) - (6.6 - 3.0 * f)
    rgb = C.shade(d + 1.6, 1.3, "wall", 0.80)
    rgb = np.where((d > -1.7)[..., None], rc("fire", 0.62), rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 3.4)[..., None], rc("brass", np.clip(0.7 - 0.1 * ((X - a[0]) * 0.55 + (Y - a[1]) * 0.83), 0, 1)), rgb)
    return d, np.where((h < 1.3)[..., None], 0.02, rgb)


def talon(X, Y, a, b):
    """The owl's own toe: brass bands, and a steel claw that hooks over at the end."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(vx, vy)
    vx, vy = vx / ln, vy / ln
    s, q = (X - a[0]) * vx + (Y - a[1]) * vy, -(X - a[0]) * vy + (Y - a[1]) * vx
    f = np.clip(s / ln, 0, 1)
    g = np.clip((f - 0.55) / 0.45, 0, 1)
    half = np.where(f < 0.55, 6.3 - 1.0 * f / 0.55 + 0.5 * np.abs(np.sin(math.pi * (s - 6) / 5.0)), 5.0 * (1 - g ** 1.6) + 2.4 * g ** 1.6)
    mid = 1.2 * g ** 2
    d = np.maximum(np.abs(q - mid) - half, np.maximum(-s, s - ln - 2.6))
    d = np.minimum(d, np.hypot(X - a[0], Y - a[1]) - 6.9)
    v = 0.60 - 0.42 * (q - mid) / np.maximum(half, 1)
    band = ((s - 6) / 5.0) % 1.0
    rgb = np.where((band < 0.18)[..., None], rc("brass", 0.12), rc("brass", np.clip(v + 0.12 * band, 0.1, 1)))
    rgb = np.where((f > 0.55)[..., None], rc("wall", np.clip(v + 0.12, 0.2, 1)), rgb)
    rgb = np.where((np.abs(f - 0.55) * ln < 0.7)[..., None], 0.02, rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 6.2)[..., None], rc("brass", np.clip(0.64 - 0.07 * ((X - a[0]) * 0.55 + (Y - a[1]) * 0.83), 0, 1)), rgb)
    rgb = np.where((np.abs(h - 3.6) < 0.6)[..., None], rc("brass", 0.1), rgb)
    return d, np.where((h < 1.6)[..., None], rc("wall", 0.95), rgb)


# =================================================================== dot art
F3 = dict(E.F3, **{"'": "010/010/000/000/000", "!": "010/010/010/000/010", ",": "000/000/000/010/100"})


def dot_frames():
    one = []
    for k in range(2):
        d = K.dots()
        K.dot_text(d, 32, 3, "SHE WANTS", 8, F3, centre=True)
        K.dot_text(d, 32, 12, "THE MILL", 15 if k == 0 else 9, F3, centre=True)
        one.append(d)
    two = []
    for k in range(4):
        d = K.dots()
        K.dot_text(d, 32, 2, "1,204,500", 15, E.F5, centre=True)
        d[11, 2:62] = 5
        K.dot_text(d, 2, 14, "BALL 2", 10, F3)
        K.dot_text(d, 42, 14, "TB 1", 10, F3)
        d[21:23, 2:62] = 3
        d[21:23, 2:2 + 35 + 5 * (k % 2)] = 12
        two.append(d)
    return one, two


# ===================================================================== build
def train():
    """The great train: mill, mainspring, clock; and what goes under the owl and the box. All module 2.625."""
    g = {}
    g["mill"] = T.Gear(MILL[0], 24, M, way=-1, off=0.1)
    g["mill2"] = T.Gear(MILL[1], 24, M, way=1, off=0.1)
    sp0 = T.Gear(SPRING, 28, M)
    a = between(g["mill"], sp0, 14, 1, ramp="copper")
    A, S = E.T(a.c), E.T(SPRING)
    sp = a.drive(28, math.degrees(math.atan2(S[1] - A[1], S[0] - A[0])), ramp="brass")
    g["idle"], g["spring"] = a, sp
    g["t1"] = spokes(sp.drive(24, -115, ramp="gun"))
    rim0 = T.Gear(CLOCK, 48, M)
    g3 = rim0.drive(20, 95)
    g["t2"] = spokes(between(g["t1"], g3, 24, 1, ramp="copper"))
    A, S = E.T(g["t2"].c), E.T(g3.c)
    g["t3"] = spokes(g["t2"].drive(20, math.degrees(math.atan2(S[1] - A[1], S[0] - A[0])), ramp="brass"))
    A, S = E.T(g["t3"].c), E.T(CLOCK)
    g["rim"] = g["t3"].drive(48, math.degrees(math.atan2(S[1] - A[1], S[0] - A[0])), ramp="brass")
    g["rim"].inner = 60.4
    g["p1"] = g["rim"].drive(12, -50, ramp="copper")
    g["p2"] = g["rim"].drive(12, 139, ramp="copper")
    g["o1"] = sp.drive(12, 196, ramp="copper")                              # to the owl
    g["b1"] = spokes(g["mill2"].drive(16, -48, ramp="brass"))                  # to the box
    g["b2"] = g["b1"].drive(12, -112, ramp="copper")
    g["owl"] = T.Gear((30, 307), 8, 1.62, ramp="brass", way=1, hub=1.8, rim=1)
    return g


def build():
    t = Table("overwound", COMMON, TOP, LOW, led=[(24, 8, 2), (255, 150, 44)])
    t.title = "OVERWOUND"
    t.wall_jobs = []
    X, Y = E.XM, E.YM
    # ---- colours the game drives
    I = {}
    amber = (255, 188, 66)
    I["wish"] = t.lamprun("wish", 3, amber, (58, 34, 14), [[float(k == f) for k in range(3)] for f in (0, 0, 0, 1, 1, 1, 2, 2, 2)], 240)
    I["songs"] = t.lamprun("songs", 3, [(255, 196, 84), (255, 104, 40), (120, 230, 180)], [(56, 26, 16), (56, 20, 16), (36, 34, 30)], ms=700)
    I["back"] = t.lamprun("back", 3, (124, 232, 220), (18, 46, 50), [[1, 0, 0]] * 3 + [[1, 1, 0]] * 3 + [[1, 1, 1]] * 3, 300)
    I["keys"] = t.lamprun("keys", 6, (255, 176, 60), (66, 32, 12), [[float(k == f % 6) for k in range(6)] for f in range(6)], 260)
    hot = [K.grad([(196, 60, 18), (240, 106, 22), (255, 166, 50), (255, 224, 130), (255, 250, 214)], k / 11) for k in range(12)]
    cold = [K.lerp((38, 50, 58), (52, 68, 74), k / 11) for k in range(12)]
    I["wind"] = t.lamprun("wind", 12, hot, cold, [[float(k < min(f, 12)) for k in range(12)] for f in list(range(3, 13)) + [12] * 3 + [9, 6, 4]], 260)
    n = 4
    ember = [(32, 15, 11), (88, 30, 8), (184, 70, 14), (255, 158, 52)]
    I["shaft"] = t.run("shaft", n, [[ember[(k + f) % n] for k in range(n)] for f in range(n)], 130)
    dark = (26, 20, 18)
    I["points"] = t.run("points", 2, [[(255, 178, 62), dark], [dark, (255, 178, 62)]], 900, "state")
    for w in ("box", "claw"):
        I["trap" + w] = t.run("trap" + w, 2, [[(150, 104, 34), (74, 26, 12)], [(4, 4, 6), (255, 110, 22)]], 900, "state")
    t.zone = "top"
    I["nums"] = t.lamprun("nums", 12, (255, 176, 58), (112, 136, 134), [[float(k <= f) for k in range(12)] for f in (2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8)], 350)
    t.zone = "low"
    I["pawl"] = t.run("pawl", 4, [[(150, 120, 90), (34, 28, 28), (44, 36, 34), (20, 17, 18)], [(12, 10, 12), (255, 150, 44), (255, 244, 200), (120, 38, 8)]], 900, "state")
    sink = [(26, 38, 46), (14, 21, 28), (8, 12, 17), (4, 6, 10)]
    I["shaftlow"] = t.run("shaftlow", 4, [[sink[(k - f) % 4] for k in range(4)] for f in range(4)], 220)
    t.zone = None
    # ---- floors
    t.rgb[:] = 0.01
    boards(t)
    iron_floor(t)
    G = train()
    timber(t, (8, 152), (312, 152), 13, 0.52, (0.02, 0.30, 0.68, 0.98))
    timber(t, (158, 8), (158, 150), 11, 0.50, (0.12, 0.62))
    timber(t, (6, 60), (40, 6), 10, 0.46, (0.5,))
    timber(t, (6, 118), (44, 152), 10, 0.46, (0.4,))
    blueprint(t)
    # ---- the roof's well
    well = E.mwin(156, 10, 290, 158)
    wx, wy = grid(well)
    dw = E.sd_box(wx, wy, 174, 28 * ASP, 250, 134 * ASP) - 9
    trench(t, well, dw, "gun", 0.55)
    for a, b in (((186, 54), (163, 47)), ((238, 80), (261, 76)), ((188, 116), (163, 124))):       # iron cocks that carry the wheels
        sl = E.bwin([a, b], 12)
        dc = E.sd_seg(*grid(sl), E.T(a), E.T(b)) - 5.0
        t.paint(sl, 0.7 * np.clip(1 - slide(dc, 5, 8) / 5, 0, 1), (0, 0, 0.0))
        t.paint(sl, E.aa(dc - 0.8), (0.01, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(dc), C.shade(dc, 1.6, "gun", 0.36), cover=True)
        rv(t, (b[0] + (a[0] - b[0]) * 0.10, b[1] + (a[1] - b[1]) * 0.10), 2.2, "brass", cover=True)
    landing(t)
    # ---- the great train's cuttings
    clock(t)
    minute_hand(t)
    cut = [("idle", 3), ("spring", 3.2), ("t1", 3.2), ("t2", 3.2), ("t3", 3.2), ("o1", 3), ("p1", 2.6), ("p2", 2.6), ("b1", 3), ("b2", 3)]
    d = np.full(X.shape, 99.0, np.float32)
    for k, pad in cut:
        d = np.minimum(d, np.hypot(X - G[k].c[0], Y - G[k].c[1] * ASP) - G[k].tip - pad)
    d = np.maximum(d, 67.6 - np.hypot(X - CLOCK[0], Y - CLOCK[1] * ASP))
    trench(t, E.FULL, d)
    clock_edge = np.hypot(X - CLOCK[0], Y - CLOCK[1] * ASP) < 66
    # ---- holes that grow toward the foot, still wheels in them
    rng = np.random.default_rng(5)
    holes = [((40, 402), 21), ((66, 428), 17), ((262, 412), 23), ((284, 372), 12), ((30, 372), 0.1), ((255, 436), 17), ((92, 442), 13), ((224, 442), 13)]
    dh = np.full(X.shape, 99.0, np.float32)
    for c, r in holes:
        dh = np.minimum(dh, np.hypot(X - c[0], Y - c[1] * ASP) - r)
    trench(t, E.FULL, dh, "gun", 0.5)
    reg = lambda x, y: any(math.hypot(x - c[0], (y - c[1]) * ASP) < r + 3 for c, r in holes if r > 1)               # noqa: E731
    for m, sizes, light, ramps, s in ((2.0, [8, 10, 12, 16], 0.22, ["gun", "copper"], 11), (2.3, [8, 12, 16], 0.40, ["brass", "copper", "gun"], 12)):
        for g in T.pack(reg, s, m, sizes, want=60):
            g.ramp = ramps[int(rng.integers(len(ramps)))]
            spokes(g)
            sl = E.bwin([g.c], g.tip + 2)
            rgb, a = g.draw(*grid(sl), 0.3)
            t.paint(sl, a * E.aa(dh[sl] + 0.5), rgb * light)
    furnace(t)
    flight(t)
    owl_floor(t)
    mainspring(t, I)
    # ---- the foot: nothing but wheels
    below = ledge(Y, X) > 0
    t.rgb[below] = 0.012
    # ---- shadows, on everything so far and everything that turns under them
    walls(t)
    rail_shadow(t)
    owl_shadow(t)
    for c in L["circles"]:
        if c["spin"]:
            sl = E.bwin([(c["x"], c["y"])], c["r"] + 14)
            q = np.hypot(X[sl] - c["x"], Y[sl] - c["y"] * ASP) - c["r"]
            t.shadow_of(sl, q, by=(4.0, 6.5), soft=6.0, a=0.62)
    t.rgb *= t.dim[..., None]
    music_box(t)
    for c in L["circles"]:
        if c["spin"]:
            t.proud |= np.hypot(E.XW - c["x"], E.YW - c["y"] * ASP) < c["r"] + 0.7
    # ---- what turns: proud things first, for the first to claim a pixel keeps it
    owl_eyes(t, 24)
    for k in (3, 4):
        solid(t, "mill", disc_of(k), 24, frames=12, n=16, ms=80, glow=(0.085, 0.022, 0.012))
    barrel(t, 7)
    gang(t, "works", [G["owl"]], 1.0, 12)
    gang(t, "works", [G[k] for k in ("p1", "p2", "t3", "t2", "t1", "o1", "b1", "b2", "idle")], 0.74, 12)
    sp = G["spring"]
    sp.inner = 33.4
    gang(t, "works", [sp, G["rim"]], 0.86, 12)
    t.zone = "top"
    for k in (0, 1, 2):
        small(t, "roof", disc_of(k), n=16, ms=50)
    big = T.Gear((211, 84), 40, 2.6, ramp="gun")
    big.spokes, big.rim, big.hub = 10, 6, 11
    deep = [big, spokes(big.drive(16, 128, ramp="copper")), spokes(big.drive(12, -140, ramp="copper")), spokes(big.drive(16, -42, ramp="copper")), spokes(big.drive(20, 52, ramp="copper")), spokes(big.drive(16, -92, ramp="brass"))]
    gang(t, "roof", deep, 0.50, 16, 50, free=(E.reduce2(np.repeat((dww := full(well, dw))[..., None] < -0.5, 3, 2).astype(np.float32))[..., 0] > 0.5))
    cuckoo_bird(t, 12)
    t.zone = "low"
    for k in (5, 6):
        small(t, "proud", disc_of(k), n=8, ms=60, face="copper")
    free = (ledge(E.YW, E.XW) > 0.5)
    T.gearbed(t, "bed", lambda x, y: y > 420 and ledge(np.float32(y * ASP), np.float32(x)) > -14 and E.sd_poly(np.array([[x]], np.float32), np.array([[y * ASP]], np.float32), lines(APRON))[0, 0] > -12,
              4, n=48, ms=110, free=free, layers=[
        dict(m=2.1, sizes=[8, 10, 12, 16, 20], ramps=["gun", "copper"], light=0.15),
        dict(m=2.3, sizes=[8, 9, 12, 16, 20, 24], ramps=["copper", "brass", "gun"], light=0.27),
        dict(m=2.5, sizes=[8, 12, 16, 20, 24, 32], ramps=["brass", "gun", "copper", "brass"], light=0.44)])
    t.zone = None
    # ---- things that stand on the floor
    outside(t)
    apron(t)
    drain(t)
    lip(t)
    housing(t, *D1)
    housing(t, *D2)
    cuckoo_house(t)
    for c, r in [((c["x"], c["y"]), c["r"]) for c in L["circles"] if c["spin"]]:
        sl = E.bwin([c], r + 2)
        t.cover[sl][np.hypot(X[sl] - c[0], Y[sl] - c[1] * ASP) < r + 1] = 0
    for d, ramp, r in t.wall_jobs:
        t.metal(E.FULL, d, ramp, bevel=r * 0.95, top=0.80, lo=0.22 if ramp == "wall" else 0.30, ao=0.4)
    t.flush_walls()
    hub(t)
    rails(t)
    portals(t)
    owl(t, G["owl"])
    trapdoors(t, I)
    t.overhead = (t.over_m & ~t.ends).reshape(H, 2, W, 2).mean((1, 3)) >= 0.5
    points(t, I)
    t.over_w = t.over_m.reshape(H, 2, W, 2).mean((1, 3))
    # ---- lamps
    keys(t, I)
    wish_eye(t, (87, 22), I["wish"])
    wish_eye(t, (183, 268), I["wish"] + 1)
    wish_eye(t, (158, 362), I["wish"] + 2)
    for k in range(3):
        note_lamp(t, box_at(22 + 16 * k, 5.8), I["songs"] + k)
    for k in range(3):
        back_lamp(t, (142 + 18 * k, 521), I["back"] + k)
    sectors(t, I)
    t.zone = "top"
    hour_hand(t, I)
    t.zone = None
    mainspring(t, I, art=False)
    chevrons(t, I)
    pawl(t, I)
    shaft_rings(t, I)
    one, two = dot_frames()
    t.display(*D1, one, ms=600)
    t.display(*D2, two, ms=400)
    t.skymask = (np.hypot(E.XW - CLOCK[0], E.YW - CLOCK[1] * ASP) < R_GLASS - 0.4) & (np.hypot(E.XW - CLOCK[0], E.YW - CLOCK[1] * ASP) > 7)
    for f in L["flippers"]:
        t.flippers = list(t.flippers) + [dict(key=f["name"], piv=tuple(f["piv"]), len=f["len"], rest=f["rest"], up=f["rest"] + f["swing"], r0=6.6, r1=3.6,
                                              draw=talon if f["name"] == "claw" else bat)]
    # a riding ball is not drawn behind the owl, nor under display 1
    t.extra = dict(hide=[[4, int(RUN_IN) + 1, 32, int(RUN_OUT) - 1], [252, 189, 313, 243]])
    t.compile()
    o = t.runs["owl"]
    o["frames"] = [o["frames"][LOOK.index(k)] for k in range(6)]
    c = t.runs["cuckoo"]
    c["frames"] = [c["frames"][SEEN.index(k)] for k in range(4)]
    scenes(t)
    events(t)
    for name, top in (("The clock", 0), ("The owl and the box", 176), ("The mill", 300), ("The gear floor", 440)):
        t.view(name, top)
    return t


def full(sl, d):
    out = np.full((E.MH, E.MW), 99.0, np.float32)
    out[sl] = d
    return out


def looking(t, idx, look):
    t.framings(idx, os.path.join(look, "framings.png"), sec=1.5)
    t.picture(t.with_flippers(idx), 1.5, sx=2).save(os.path.join(look, "whole.png"))
    for k, (nm, crop) in enumerate((("top", (0, 0, 320, 160)), ("mid", (0, 140, 320, 300)), ("mill", (0, 280, 320, 440)), ("low", (0, 430, 320, 640)))):
        t.picture(t.with_flippers(idx), 1.5, sx=4, crop=crop).save(os.path.join(look, "c-%s.png" % nm))
    K.overlay(t, idx, L, os.path.join(look, "overlay.png"), 0.4, sx=3)


if __name__ == "__main__":
    look = sys.argv[sys.argv.index("--look") + 1] if "--look" in sys.argv else None
    t = build()
    idx = t.save(look or os.path.join(HERE, "out"))
    if look:
        looking(t, idx, look)
