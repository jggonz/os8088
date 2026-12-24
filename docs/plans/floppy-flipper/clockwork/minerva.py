#!/usr/bin/env python3
"""MINERVA: the clockwork owl who is the table (docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md, section 5).

    python3 docs/plans/floppy-flipper/clockwork/minerva.py [OUTDIR]

A PLANNING file. 320 x 600. Her head's outline and her two wings ARE the side walls; the lanes
round her eyes run on the feathers of her face; the ball is hit with her claws.

HOW IT IS PAINTED. Every feather is one call of feather(): a shaped plate with a bevel, a quill,
engraved barbs, a rivet, a shadow, and verdigris where the next plate lies over it. TWO TRICKS
beside the kit's compiler:
  relight()  gives an area's OWN art colours a run of their own, so an effect can brighten it (the
             ripple down the wings, the beam over the floor) and at rest it is not there at all.
  gaze()     fits the eyes' eleven poses by WHICH POSES A PIXEL IS BLACK IN, so the pupil keeps its edge.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clockkit as C  # noqa: E402

K, E = C.K, C.E
TAU, ASP = 2 * math.pi, E.ASPECT
SEED = 8088

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("bench", [(7, 7, 6), (12, 14, 11), (17, 23, 17), (24, 35, 26), (36, 51, 38)]),
    ("floor", [(15, 8, 9), (24, 13, 13), (35, 20, 18), (49, 29, 24), (68, 43, 34), (94, 63, 48)]),
    ("copper", [(30, 9, 8), (62, 20, 13), (104, 37, 21), (148, 60, 33), (192, 92, 52), (228, 136, 84), (250, 184, 136),
                (255, 226, 196)]),
    ("brass", [(28, 17, 7), (62, 40, 13), (104, 71, 22), (150, 108, 36), (196, 150, 58), (232, 194, 100), (252, 230, 160),
               (255, 250, 220)]),
    ("verd", [(8, 28, 25), (16, 54, 46), (32, 90, 76), (70, 138, 116), (138, 194, 166)]),
    ("wall", [(40, 26, 18), (100, 70, 40), (158, 120, 68), (206, 168, 104), (238, 212, 156), (252, 240, 208), (255, 255, 248)]),
    ("steel", [(16, 19, 25), (40, 47, 57), (76, 87, 98), (122, 135, 144), (178, 191, 196), (236, 243, 242)]),
    ("oak", [(26, 13, 9), (50, 27, 15), (82, 47, 25), (120, 74, 39), (164, 110, 62)]),
    ("amber", [(70, 24, 4), (142, 62, 6), (214, 118, 14), (255, 182, 50), (255, 234, 150)]),
    ("ruby", [(82, 6, 20), (182, 26, 40), (255, 112, 98)]),
    ("blue", [(12, 18, 42), (30, 54, 108), (74, 114, 180), (176, 208, 238)]),
]

EYES = ((98, 92), (222, 92))
R_LENS, R_EYE, R_LANE = 38.5, 46.0, 72.0
HEART, R_HEART = (160, 292), 50.0
SH_L, SH_R = (52, 215), (257, 218)                                  # the shoulder wheels
F5 = dict(E.F5)
F5.update({"?": "01110/10001/00001/00110/00100/00000/00100", ".": "0/0/0/0/0/0/1", "!": "1/1/1/1/1/0/1", "'": "1/1/0/0/0/0/0"})
F3 = dict(E.F3)
F3.update({"?": "110/001/010/000/010", "!": "010/010/010/000/010", "'": "010/010/000/000/000", ",": "000/000/000/010/100"})


class Owl(C.Clock):
    """The kit's Clock, which also remembers which feather group each master pixel belongs to."""

    def __init__(self, *a):
        super().__init__(*a)
        self.grp = np.zeros((E.MH, E.MW), np.uint8)
        rng = np.random.default_rng(SEED)
        self.n1, self.n2, self.n3 = (E.fbm(np.random.default_rng(SEED + k), b, o) for k, (b, o) in enumerate(((70, 5), (22, 4), (7, 3))))
        self.rng = rng

    def save(self, outdir):
        """The still picture shows her awake: pose 2 of the gaze, not the first one, which is shut."""
        idx = super().save(outdir)
        im = Image.fromarray(idx, "P")
        im.putpalette(self.palette_at(0.85).reshape(-1).tolist())
        im.save(os.path.join(outdir, self.name + ".png"))
        return idx

    def train(self, group, gears, motion, n=16, ms=60, teeth=8, shadow=True, free=None):
        """The kit's train with sharper arms for few colours: an arm is a wedge one n-th of the arms' spacing wide, so
        n colours show it exactly at each of its n places, on every wheel of the train at once."""
        per = max(g.per for g in gears)
        for g in gears:
            if shadow:
                self.shadow(g.c, g.tip)
            c, cut = E.T(g.c), g.root - 1.6

            def edge(X, Y, k, g=g, c=c, cut=cut):
                rgb, a = g.draw(X, Y, motion[k])
                return rgb, np.where(np.hypot(X - c[0], Y - c[1]) > cut, a, 0)

            def arms(X, Y, k, g=g, c=c, cut=cut):
                rgb, a = g.draw(X, Y, 0)
                r = np.hypot(X - c[0], Y - c[1])
                if g.spokes:
                    u = ((np.arctan2(Y - c[1], X - c[0]) - g.off) * g.way * g.spokes / TAU) % 1.0
                    on = np.floor(u * n) == int(motion[k] / per * n + 1e-6) % n
                    win = (r > g.hub - 0.3) & (r < g.root - g.rim + 0.3)
                    rgb = np.where(win[..., None], np.where(on[..., None], E.rc(g.ramp, 0.66), 0.018), rgb)
                    a = np.where(win, 1.0, a)
                return rgb, np.where(r <= cut, a, 0)
            if g.spokes:
                self.animate(group + "-arms", g.win(), arms, len(motion), n, ms, free=free)
            else:                                                              # a plain wheel's face stands still: it is art
                sl = g.win()
                rgb, a = arms(E.XM[sl], E.YM[sl], 0)
                self.paint(sl, a, rgb)
            self.animate(group + "-" + g.ramp, g.win(), edge, motion.per1, teeth, ms, free=free)

    def paint(self, sl, a, c, cover=False, wall=False, over=None):
        super().paint(sl, a, c, cover=cover, wall=wall, over=over)
        if cover:
            self.grp[sl][np.clip(a, 0, 1) > 0.5] = 0


def norm(f):
    """An implicit shape's field, scaled to true units near its edge."""
    gy, gx = np.gradient(f, E.DY, E.DX)
    return f / np.maximum(np.hypot(gx, gy), 0.35)


def slide(d, dx, dy):
    """A field moved right and down by master pixels, its edge repeated: a shape's shadow."""
    p = np.pad(d, ((dy, 0), (dx, 0)), mode="edge")
    return p[:d.shape[0], :d.shape[1]]


def lines(pts):
    return [E.T(p) for p in pts]


# ================================================================== the feather
def feather(t, base, tip, w, ramp="brass", v=(0.30, 0.62), bend=0.0, group=0, tipr=0.42, neck=0.45, verd=0.5,
            rivet=True, cover=True, barb=0.055, shadow=0.6, point=False, edge=0.9, quill=True, hi=1.0):
    """One plate. base, tip: (x, line); w: its width in true units. v: how bright at the base and at the tip.
    bend: how far the middle bows to the left of the way it points. tipr: the share of its length that rounds off."""
    B, P = E.T(base), E.T(tip)
    ln = math.hypot(P[0] - B[0], P[1] - B[1])
    u = ((P[0] - B[0]) / ln, (P[1] - B[1]) / ln)
    sl = E.bwin([base, tip], w * 0.75 + abs(bend) + 7)
    X, Y = E.XM[sl], E.YM[sl]
    s = ((X - B[0]) * u[0] + (Y - B[1]) * u[1]) / ln
    q = -(X - B[0]) * u[1] + (Y - B[1]) * u[0] + bend * np.sin(math.pi * np.clip(s, 0, 1))
    k = np.clip((s - (1 - tipr)) / tipr, 0, 1.6)
    prof = (1 - np.clip(k, 0, 1) ** 1.25) if point else np.sqrt(np.clip(1 - k ** 2, 0, 1))
    grow = neck + (1 - neck) * E.smooth(0, 0.42, s)
    hw = np.maximum(w / 2 * prof * grow, 0.01)
    f = np.maximum(np.abs(q) - hw, np.maximum(-s, s - 1) * ln)
    d = norm(f)
    if shadow:
        sd = slide(d, 3, 5)
        t.paint(sl, shadow * np.clip(1 - sd / 5.0, 0, 1) * (sd > -3), (0.01, 0.0, 0.01))
    side = -u[1] * C.LIGHT[0] + u[0] * C.LIGHT[1]                        # + when the q > 0 vane faces the light
    e = np.clip(np.abs(q) / np.maximum(hw, 1), 0, 1)
    val = v[0] + (v[1] - v[0]) * np.clip(s, 0, 1) + 0.13 * side * np.sign(q) * (0.35 + 0.65 * e) - 0.10 * e ** 3
    val = val + barb * np.sin(TAU * (s * ln - np.abs(q) * 1.15) / 3.7) * E.smooth(0.06, 0.2, s)
    val = val + 0.05 * (t.n3[sl] - 0.5)
    if quill:
        val = np.where(np.abs(q) < 0.62, val + 0.24, val)
        val = np.where((np.abs(q + 1.15 * (1 if side > 0 else -1)) < 0.6), val - 0.13, val)
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    kb = E.smooth(0, 1.7, -d)
    val = val * kb + (0.48 + 0.50 * lit) * edge * (1 - kb) * (0.55 + 0.45 * np.clip(s * 1.6, 0, 1)) * hi
    col = E.rc(ramp, np.clip(val, 0.02, 1))
    g = np.clip((t.n2[sl] - 0.42) * 3.0 + 0.75 * (0.42 - s), 0, 1) * verd * np.clip(0.4 + e, 0, 1)
    col = col * (1 - g[..., None]) + E.rc("verd", np.clip(val * 1.05, 0, 1)) * g[..., None]
    t.paint(sl, E.aa(d - 0.9) * 0.95, (0.02, 0.008, 0.012), cover=cover)
    t.paint(sl, E.aa(d), col, cover=cover)
    if group:
        t.grp[sl][d < 0] = group
    if rivet:
        c = (B[0] + u[0] * ln * 0.17, B[1] + u[1] * ln * 0.17)
        rv(t, (c[0], c[1] / ASP), 1.5, ramp)
    t.last = (sl, d, s)
    return d


def rv(t, c, r=1.5, ramp="brass"):
    """A rivet: a lit dome with a dark foot."""
    sl = E.bwin([c], r + 3)
    X, Y = E.XM[sl] - E.T(c)[0], E.YM[sl] - E.T(c)[1]
    q = np.hypot(X, Y)
    t.paint(sl, np.clip(0.6 + r + 0.8 - np.hypot(X - 0.5, Y - 0.6), 0, 1) * 0.75, (0.02, 0.01, 0.01))
    t.paint(sl, np.clip(0.5 + r - q, 0, 1), E.rc(ramp, np.clip(0.72 - 0.42 * (X * 0.55 + Y * 0.83) / r, 0, 1)))


def scales(X, Y, w, h, r, grow=0.0):
    """Hanging scallops, upper rows over lower: (row, distance from the tip's edge inwards 0..1, x within -1..1)."""
    best = np.full(X.shape, -1.0, np.float32)
    row = np.floor(Y / h)
    qx = np.zeros(X.shape, np.float32)
    rr = np.zeros(X.shape, np.float32)
    done = np.zeros(X.shape, bool)
    for dj in (-2, -1, 0, 1):
        j = row + dj
        off = (j % 2) * w / 2
        cx = np.round((X - off) / w) * w + off
        q = np.hypot((X - cx) * 1.0, (Y - j * h) * 0.8) / r
        m = (q < 1) & ~done & (Y > j * h - r)
        best = np.where(m, 1 - q, best)
        qx = np.where(m, (X - cx) / r, qx)
        rr = np.where(m, j, rr)
        done |= m
    return rr, np.maximum(best, 0), qx


def arc(c, r, a0, a1, n=40):
    """Points (x, line) round a circle of true radius r."""
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)) / ASP)
            for k in range(n + 1)]


def spline(pts, n=10):
    """Catmull-Rom through (x, y[, t]) points."""
    p = [np.array(q, float) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out + [tuple(p[-2])]


def rail(t, pts, r=2.6, ramp="wall", **kw):
    """A wall along a line of points, with a round post at each end."""
    sl = E.bwin(pts, r + 6)
    P = lines(pts)
    d = E.sd_pline(E.XM[sl], E.YM[sl], P) - r
    t.metal(sl, d, ramp, bevel=r * 0.98, top=0.62, lo=0.0, **kw)


def post(t, p, r=4.0):
    sl = E.bwin([p], r + 6)
    d = E.sd_circle(E.XM[sl], E.YM[sl], E.T(p), r)
    t.metal(sl, d, "wall", bevel=2.2, top=0.8)


# ==================================================================== the bench
def bench(t):
    X, Y = E.XM, E.YM
    v = 0.16 + 0.62 * t.n1 * (0.5 + 0.5 * t.n2) + 0.05 * np.sin(Y * 1.9 + 9 * t.n2) * (t.n3 - 0.2)
    v = v + 0.16 * np.exp(-((X - 20) ** 2 + (Y - 190) ** 2) / 9000)
    t.rgb[:] = E.rc("bench", v)
    for x, y, r in ((12, 182, 6), (311, 14, 5), (160, 4, 4)):                       # small things left lying on it
        g = C.Gear((x, y), 10, 2 * r / 10, ramp="bench", hub=2)
        rgb, a = g.draw(E.XM[g.win()], E.YM[g.win()], 0.2)
        t.paint(g.win(), a * 0.6, rgb)


def silhouette():
    """Everything that is owl, as one polygon: for her shadow on the bench and for the dark under the feathers."""
    head = [(10, 1), (40, 16), (75, 20), (118, 17), (160, 22), (202, 17), (245, 20), (280, 16), (310, 1), (303, 40), (310, 92),
            (306, 118), (302, 128), (309, 158), (313, 190), (316, 300), (315, 420), (317, 520), (317, 575), (20, 575), (8, 520), (5, 420), (4, 300),
            (8, 224), (26, 190), (62, 184), (66, 172), (74, 165), (60, 163), (34, 152), (14, 128), (8, 92), (16, 45)]
    return head


# ===================================================================== the floor
def floor(t):
    """Inside her: the breast, small feathers engraved in dark bronze, warm where the heart shines on it."""
    X, Y = E.XM, E.YM
    d = E.sd_poly(X, Y, lines(silhouette()))
    sh = slide(d, 8, 18)
    t.paint(E.FULL, 0.75 * np.clip(1 - sh / 16, 0, 1), (0.005, 0.01, 0.008))
    row, tip, qx = scales(X + 3 * np.sin(Y / 47), Y, 17.0, 12.0, 13.0)
    v = 0.42 + 0.44 * (1 - tip) ** 2.2 - 0.14 * qx + 0.10 * (t.n1 - 0.5)
    v = v + 0.13 * ((tip > 0.09) & (tip < 0.20)) - 0.34 * (tip < 0.09) - 0.05 * np.abs(np.sin(qx * 9)) * (tip > 0.12)
    v = np.where(np.abs(qx) < 0.045, v + 0.06, v)
    # below, her tail: two tiers of long feathers fanned out from under the belly
    fx, fy = X - 160, Y - 396 * ASP
    fr, fa = np.hypot(fx, fy), np.degrees(np.arctan2(fx, fy))
    for k, (r0, r1, step, shift) in enumerate(((60, 214, 11.6, 0.0), (40, 150, 11.6, 0.5))):
        u = (fa / step + shift + 0.5) % 1.0 - 0.5
        end = r1 + 6 * np.cos(np.radians(fa) * 2) - 26 * (np.abs(u) * 2) ** 2.6
        q = fr * np.radians(step) * u
        w = 0.45 + 0.10 * (fr / r1) - 0.13 * np.sign(u) - 0.10 * (np.abs(u) * 2) ** 2 + 0.055 * np.sin(TAU * (fr - np.abs(q) * 1.2) / 5.2) + 0.12 * (t.n1 - 0.5)
        w = np.where(np.abs(q) < 0.75, w + 0.15, w)
        w = np.where((np.abs(u) > 0.465) | (np.abs(fr - end) < 1.2), 0.05, w)
        w = np.where((fr > end - 4.4) & (fr < end - 1.6), w + 0.12, w)
        w = np.where((fr > end) & (fr < end + 5), v - 0.16, w)
        on = (fr < end + 5) & (np.abs(fa) < 82) & (Y > 404 * ASP)
        v = np.where(on, w, v)
    wide = np.clip((np.abs(X - 160) - 70) / 80, 0, 1)
    v = v * (1 - 0.16 * wide) - 0.02
    col = E.rc("floor", np.clip(v, 0, 0.86))
    g = np.clip((t.n2 * 0.6 + t.n1 * 0.4 - 0.62) * 8, 0, 1) * 0.6
    col = col * (1 - g[..., None]) + E.rc("verd", np.clip(v * 0.55, 0, 1)) * g[..., None]
    H_ = E.T(HEART)
    q = np.hypot(X - H_[0], Y - H_[1])
    glow = np.clip(1 - (q - R_HEART) / 46, 0, 1) ** 2 * 0.42
    col = col + glow[..., None] * np.array((0.50, 0.19, 0.05)) * (0.4 + v[..., None] * 1.6)
    t.paint(E.FULL, E.aa(d), col)


# ====================================================================== the head
def face(t):
    """The two facial discs: the lanes. Three rings of radiating copper feathers, low, and darker than anything solid."""
    for side, c in zip((1, -1), EYES):
        c_ = E.T(c)
        sl = E.bwin([c], R_LANE + 6)
        X, Y = E.XM[sl], E.YM[sl]
        r, th = np.hypot(X - c_[0], Y - c_[1]), np.arctan2(Y - c_[1], X - c_[0])
        inside = (r < R_LANE + 2)
        v = np.full(X.shape, 0.1, np.float32)
        lit = -(np.cos(th) * C.LIGHT[0] + np.sin(th) * C.LIGHT[1])         # a dish: its far side faces the light
        for k, (r1, n, base) in enumerate(((R_LANE + 4, 44, 0.20), (R_LANE - 6, 44, 0.235), (R_LANE - 15.5, 36, 0.21))):
            u = (th * n / TAU + 0.5 * (k % 2)) % 1.0 - 0.5
            edge = r1 - 7.5 * (np.abs(u) * 2) ** 2.2                       # each one's rounded end
            m = r < edge
            f = base + 0.10 * lit - 0.13 * np.sign(u) * side * 0.35 - 0.10 * (np.abs(u) * 2) ** 3
            f = f + 0.10 * E.smooth(-7, 0, r - edge) + 0.10 * (np.abs(u) * r * TAU / n < 0.55)
            f = np.where(np.abs(r - edge) < 0.75, 0.015, f)
            f = np.where((r > edge) & (r < edge + 3.0), v * 0.55, f)
            v = np.where(m | (r < edge + 3.0), f, v)
        v = v - 0.10 * np.clip(1 - (r - R_EYE) / 9, 0, 1)
        col = E.rc("copper", np.clip(v, 0, 1))
        g = np.clip((t.n2[sl] - 0.55) * 3, 0, 1) * 0.5
        col = col * (1 - g[..., None]) + E.rc("verd", np.clip(v, 0, 1)) * g[..., None]
        me = (X < 160) if side > 0 else (X >= 160)
        t.paint(sl, inside * me, col)


def ruff(t):
    """What lies round the discs: the head's outer feathers, the crown, the tufts, the heavy brows."""
    under = silhouette()[:10] + [(310, 92), (306, 118), (299, 122), (292, 108), (262, 150), (250, 163), (236, 165), (210, 160), (196, 147), (160, 60), (124, 147), (110, 158),
                                 (74, 164), (34, 152)] + silhouette()[-3:]
    ring = lambda X, Y: np.minimum(*[E.sd_circle(X, Y, E.T(c), R_LANE) for c in EYES])                    # noqa: E731
    d = np.maximum(E.sd_poly(E.XM, E.YM, lines(under)), -ring(E.XM, E.YM))
    d = np.where((E.YM > 62 * ASP) & (np.abs(E.XM - 160) < 40), 9, d)
    t.paint(E.FULL, E.aa(d), E.rc("copper", 0.10 + 0.1 * t.n2), cover=True)

    def round_(c, r, a):
        return (c[0] + r * math.cos(a), c[1] + r * math.sin(a) / ASP)
    for side, c in zip((1, -1), EYES):
        def ang(deg, side=side):                                            # 0 is away from the beak, + is down
            return math.radians(180 - deg if side > 0 else deg)
        for lo, hi, r0, r1, w, ramp, v in ((-40, 84, 68, 91, 15, "copper", (0.10, 0.46)), (-44, 88, 66, 82, 11.5, "brass", (0.14, 0.52))):
            n = int((hi - lo) / 360 * TAU * r1 / (w * 0.70))
            for k in range(n + 1):
                deg = hi - (hi - lo) * k / n
                if side < 0 and 6 < deg < 66:                               # the lane comes in here
                    continue
                a = ang(deg)
                lean = 0.10 * side * (1 if deg > 0 else -1)
                feather(t, round_(c, r0, a), round_(c, r1 + 2 * math.sin(k * 2.1), a + lean), w, ramp, v, rivet=False, verd=0.6, tipr=0.6, shadow=0.45,
                        group=0 if ramp == "copper" else 1 + int((deg - lo) / 45.0))
    for side in (1, -1):
        m = lambda x: x if side > 0 else 320 - x                                                       # noqa: E731,B023
        # the tuft: long pointed plumes gathered to one tip, the outermost laid first
        for bx, by, tx, ty, w, ramp, v, b in (
                (34, 60, 9, 20, 15, "copper", (0.10, 0.44), 3), (42, 50, 7, 11, 17, "copper", (0.12, 0.52), 4), (76, 36, 40, 7, 17, "copper", (0.12, 0.42), -3),
                (60, 40, 22, 5, 17, "copper", (0.14, 0.50), -3), (52, 44, 8, 1, 18, "brass", (0.16, 0.66), 2)):
            feather(t, (m(bx), by), (m(tx), ty), w, ramp, v, bend=b * side, point=True, tipr=0.85, rivet=False, verd=0.45, neck=0.7)
        # the crown, small plates running back from the brow
        for k, (x0, y0) in enumerate(((112, 26), (96, 24), (128, 27), (142, 30))):
            feather(t, (m(x0), y0 + 6), (m(x0 - 14), y0 - 9), 15, "copper", (0.12, 0.44), rivet=False, verd=0.6, tipr=0.6)
        # the brow: three great plates from the bridge of the beak to the tuft
        for pts, w, ramp, v, b in ((((150, 44), (52, 13)), 15, "copper", (0.20, 0.50), -13), (((154, 53), (78, 20)), 13, "brass", (0.26, 0.66), -12),):
            feather(t, (m(pts[0][0]), pts[0][1]), (m(pts[1][0]), pts[1][1]), w, ramp, v, bend=b * side, tipr=0.5, neck=0.8, verd=0.35, rivet=False, point=True)
    # the forehead: a plate with a window in it, where she can be seen to be thinking
    c = E.T((160, 36))
    sl = E.mwin(118, 6, 202, 68)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines([(160, 9), (186, 20), (180, 42), (160, 64), (140, 42), (134, 20)])) - 2
    d = np.maximum(d, -(ring(X, Y) - 1))
    t.plate(sl, d, "brass", top=0.42, finish="grain", bevel=2.4)
    for p in ((160, 12), (181, 22), (139, 22), (178, 38), (142, 38)):
        rv(t, p, 1.7, "wall")


def beak(t):
    """A hooked steel beak over a brass cere: two facets that meet in a ridge."""
    pts = spline([(160, 120), (164, 123), (168.5, 131), (171, 140), (168, 150), (163.5, 157), (159, 164), (157.5, 158), (152.5, 150), (149, 140), (151.5, 131),
                  (156, 123), (160, 120)], 8)
    sl = E.bwin([(160, 120), (160, 164)], 18)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines(pts[:-1]))
    t.paint(sl, 0.7 * np.clip(1 - slide(d, 5, 6) / 5, 0, 1), (0.01, 0, 0.01))
    t.paint(sl, E.aa(d - 1.0), (0.01, 0.01, 0.02), cover=True, wall=True)
    y = Y / ASP
    x = X - 160 + 1.4 * np.clip((y - 144) / 20, 0, 1) ** 2
    v = np.where(x < 0, 0.72 + 0.030 * x, 0.36 - 0.018 * x)
    v = v - 0.22 * E.smooth(149, 164, y)
    v = np.where(np.abs(x) < 0.9, 0.95, v)
    v = v + 0.05 * np.sin(y * 1.5 + np.abs(x) * 0.7)
    kb = E.smooth(0, 1.4, -d)
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1])
    v = v * kb + (0.55 + 0.45 * lit) * (1 - kb)
    col = E.rc("steel", np.clip(v, 0.05, 1))
    cere = y < 133 - 0.035 * x * x
    col = np.where(cere[..., None], E.rc("brass", np.clip(v + 0.12, 0, 1)), col)
    col = np.where((np.abs(y - 133 + 0.035 * x * x) < 0.6)[..., None], 0.03, col)
    t.paint(sl, E.aa(d), col, cover=True, wall=True)
    for s in (-1, 1):                                                         # nostrils
        q = np.hypot((x - s * 3.6) * 0.9, (y - 129) * 1.5)
        t.paint(sl, np.clip(1.9 - q, 0, 1), (0.02, 0.01, 0.01))


def eye_art(t):
    """What stands round each lens: a milled brass bezel, and the hood that gives her that look."""
    for side, c in zip((1, -1), EYES):
        c_ = E.T(c)
        sl = E.bwin([c], R_EYE + 7)
        X, Y = E.XM[sl], E.YM[sl]
        x, y = (X - c_[0]) * side, Y - c_[1]                                  # x + is toward the beak
        r, th = np.hypot(x, y), np.arctan2(y, x)
        t.paint(sl, 0.7 * np.clip(1 - (np.hypot(X - c_[0] - 2.5, Y - c_[1] - 3.5) - R_EYE) / 6, 0, 1), (0.01, 0, 0.01))
        t.paint(sl, E.aa(r - R_EYE - 0.9), (0.02, 0.01, 0.01), cover=True, wall=True)
        d = np.maximum(r - R_EYE, R_LENS - r)
        mill = 0.12 * np.sign(np.sin(th * 60)) * (np.abs(r - 41.6) < 1.7)
        top = 0.46 + mill + 0.10 * np.cos(2 * (np.arctan2(Y - c_[1], X - c_[0]) + 0.95))
        top = np.where(np.abs(np.abs(r - 41.6) - 2.1) < 0.45, 0.12, top)
        col = C.shade(d, 1.6, "brass", top)
        t.paint(sl, (r < R_EYE) * E.aa(d), col, cover=True, wall=True)
        rim = np.abs(r - (R_EYE - 1.2)) - 1.35
        lit = -(X - c_[0]) * 0.55 - (Y - c_[1]) * 0.83
        t.paint(sl, E.aa(rim), E.rc("wall", np.clip(0.60 + 0.40 * lit / R_EYE, 0, 1)), cover=True, wall=True)
        t.cover[sl][r < R_LENS + 0.3] = 0
        # the hood: three plates lapped over the top of the lens, their lower edge falling toward the beak
        for k, (y0, sl_, ramp) in enumerate(((-27.0, 0.30, "copper"), (-31.5, 0.34, "copper"), (-36.5, 0.40, "brass"))):
            edge = y0 + sl_ * (x + 6) - 0.0042 * (x - 4) ** 2
            dh = np.maximum(norm(y - edge), r - R_EYE + 2.4)
            u = (x / 7.5 + 0.5 * k)
            vv = 0.36 + 0.05 * k + 0.16 * np.clip((y - edge + 6) / 6, 0, 1) - 0.10 * (np.abs((u % 1) - 0.5) > 0.42) - 0.004 * x
            t.paint(sl, E.aa(dh - 0.9), (0.02, 0.008, 0.01), cover=True)
            t.paint(sl, E.aa(dh), C.shade(dh, 1.5, ramp, vv), cover=True)
        for a in (200, 340, 90, 20, 160):
            p = (c[0] + 41.6 * math.cos(math.radians(a)), c[1] + 41.6 * math.sin(math.radians(a)) / ASP)
            t.screw(p, 2.0, "steel", angle=a * 0.7)


# ============================================================= the eyes themselves
POSES = [None, None, (0, 0), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
R_PUP, LOOK = 15.4, 6.9


def eye(x, y, pose):
    """One lens in one pose, x, y true units from its centre: rgb."""
    g = lambda stops, f: np.stack([np.interp(f, np.linspace(0, 1, len(stops)), [s[i] / 255.0 for s in stops]) for i in range(3)], -1)  # noqa: E731
    r, th = np.hypot(x, y), np.arctan2(y, x)
    lx, ly = POSES[pose] or (0, 0.0)
    px, py = lx * LOOK, ly * LOOK
    q = np.hypot(x - px, y - py)
    n = 14                                                                    # an iris of leaves, as in a camera
    sp = (th + 0.030 * r) * n / TAU
    u = sp % 1.0
    out = E.smooth(24, 28, r)                                                 # where no pupil ever comes: the detail goes here
    leaf = 0.22 * (u - 0.5) - 0.28 * (u < 0.09)
    f = 0.88 - 0.017 * np.maximum(r - 14, 0) - 0.008 * np.maximum(r - 24, 0) + (leaf + 0.18 * y / R_LENS) * out
    f = f - 0.50 * E.smooth(R_LENS - 7, R_LENS, r) - 0.40 * E.smooth(-20, -36, y) * out
    rgb = g([(30, 8, 4), (92, 28, 4), (166, 66, 6), (226, 118, 14), (255, 170, 34), (255, 214, 84), (255, 242, 170)], np.clip(f, 0, 1))
    pu = (q < R_PUP)[..., None] * 1.0
    rgb = rgb * (1 - pu) + np.array((6, 4, 8)) / 255 * pu
    for hx, hy, a, b, s in ((-12.5, -13.0, 7.0, 5.6, 1.0), (14.0, 15.0, 3.0, 2.2, 0.55)):          # a lamp in the glass
        h = np.clip(1.3 - np.hypot((x - hx) / a, (y - hy) / b) * 1.3 + 0.5, 0, 1)[..., None] * s
        rgb = rgb * (1 - h) + np.array((255, 252, 232)) / 255 * h
    if pose < 2:
        e = (13.5 - 0.010 * x * x) if pose == 0 else (-0.5 - 0.006 * x * x)     # the upper lid's edge
        lid = norm(y - e)
        ring = np.hypot(x * 0.92, y + 6)
        v = 0.50 - 0.010 * (x * 0.55 + y * 0.83) - 0.13 * (((e - y) / 6.2) % 1.0 < 0.2) + 0.10 * np.exp(-((e - y - 2.0) / 1.6) ** 2) - 0.004 * ring
        v = v - 0.35 * E.smooth(R_LENS - 7, R_LENS, r)
        cop = E.rc("copper", np.clip(v, 0.05, 1))
        a = E.aa(lid)[..., None]
        shd = np.clip(1 - np.maximum(lid, 0) / 5.0, 0, 1)[..., None] * 0.75
        rgb = rgb * (1 - shd)
        rgb = rgb * (1 - a) + cop * a
        if pose == 0:                                                          # and the lower one comes up to meet it
            lo = E.aa(1.3 - lid)[..., None]
            v2 = 0.36 - 0.010 * (x * 0.55 + (y - 20) * 0.83) - 0.3 * E.smooth(R_LENS - 7, R_LENS, r) + 0.12 * (lid < 3)
            rgb = rgb * (1 - lo) + E.rc("copper", np.clip(v2, 0.05, 1)) * lo
    return rgb


def gaze(t, n, inner=36):
    """Eleven poses in n colours. Both lenses are the same pixels, so they are fitted once, in two parts.
    Where the pupil can come, a pixel's history is WHICH POSES IT IS BLACK IN: those patterns are grouped
    into `inner` of them, and a pattern that straddles the pupil's edge in some pose is a burnt
    brown there, which reads as the edge's softness. The rest of the iris never changes but for the lids: that is an ordinary fit, and gets the
    leaves."""
    c = EYES[0]
    sl = E.bwin([c], R_LENS + 1)
    X, Y = E.XM[sl] - E.T(c)[0], E.YM[sl] - E.T(c)[1]
    h, w = X.shape[0] // 2, X.shape[1] // 2
    P = np.stack([np.asarray(eye(X, Y, k), np.float32).reshape(h, 2, w, 2, 3).mean((1, 3)) for k in range(11)], 2)      # h, w, pose, rgb
    x, y = X.reshape(h, 2, w, 2).mean((1, 3)), Y.reshape(h, 2, w, 2).mean((1, 3))
    m = np.hypot(x, y) < R_LENS + 0.5
    lamp = (P[:, :, 2:].min(-1) > 0.72).all(-1) & m                                    # the light in the glass: always there
    B = np.stack([(E.oklab(P[:, :, 1])[..., 0] > 0) & (y < -0.5 - 0.006 * x * x)]
                 + [np.hypot(x - q[0] * LOOK, y - q[1] * LOOK) < R_PUP for q in POSES[2:]], -1)
    near = m & ~lamp & B[..., 1:].any(-1)
    pats, inv, cnt = np.unique(B[near], axis=0, return_inverse=True, return_counts=True)
    pats, best = pats.astype(float), None
    wt = np.array([0.5, 1.6] + [1.0] * 8)
    for turn in range(14):                                                              # k-medians over the patterns,
        now = None                                                                     # the worst pose counting for more each turn
        for seed in range(40):
            rng = np.random.default_rng(SEED + seed)
            far_off = lambda p, wt=wt: (np.abs(pats - p) * wt).sum(1)                                     # noqa: E731
            cen = [pats[rng.choice(len(pats), p=cnt / cnt.sum())]]
            d = far_off(cen[0])
            for _ in range(inner - 1):
                k = rng.choice(len(pats), 8, p=cnt * d / (cnt * d).sum())
                o = [np.minimum(d, far_off(pats[q])) for q in k]
                b = int(np.argmin([(v * cnt).sum() for v in o]))
                cen.append(pats[k[b]])
                d = o[b]
            cen = np.array(cen)
            for _ in range(12):
                own = (np.abs(pats[:, None] - cen[None]) * wt).sum(-1).argmin(1)
                cen = np.array([np.average(pats[own == q], 0, cnt[own == q]).round() if (own == q).any() else cen[q] for q in range(inner)])
            own = (np.abs(pats[:, None] - cen[None]) * wt).sum(-1).argmin(1)
            if len(set(own)) < inner:
                continue
            per = (np.abs(pats - cen[own]) * cnt[:, None]).sum(0)                      # pixels wrong, a pose
            e = (per * wt).sum()
            if now is None or e < now[0]:
                now = (e, per)
            e = per[1:].max() + per[1:].mean() + 0.15 * per[0]
            if best is None or e < best[0]:
                best = (e, own, per)
        wt[1:] *= (np.maximum(now[1][1:], 5) / now[1][1:].mean()) ** 0.4
        wt[1:] /= wt[1:].mean()
    own = best[1]
    blk = np.array([np.average(pats[own == q], 0, cnt[own == q]) for q in range(inner)])                   # how black, a pose
    lab = np.full((h, w), -1, np.int32)
    lab[near] = own[inv.reshape(-1)]
    cols = np.zeros((11, n, 3), np.float32)
    bits = np.zeros((h, w, 11), bool)
    bits[..., 2:] = B[..., 1:]
    for k in range(inner):
        q = lab == k
        for p in range(11):
            if p == 0:
                cols[p, k] = P[q][:, 0].mean(0)
            elif p == 1:                                                              # half shut: lid, or what pose 2 shows
                lid = q & B[..., 0]
                cols[p, k] = P[lid][:, 1].mean(0) if blk[k][0] > 0.5 else P[q & ~B[..., 0]][:, 1].mean(0)
            else:
                iris = q & ~bits[..., p]
                f = float(E.smooth(0.45, 0.80, blk[k][p - 1]))
                far_ = P[iris][:, p].mean(0) if iris.any() else np.zeros(3)
                cols[p, k] = K.grad([far_, np.array((112, 50, 8)) / 255, np.array((6, 4, 8)) / 255], f)
    lab[lamp] = inner
    cols[:, inner] = P[lamp].mean(0)
    far = m & (lab < 0)
    wt = np.sqrt(np.array([2.2, 1.6, 6.0], np.float32))[None, :, None]
    G = E.oklab(P[far][:, :3].reshape(-1, 3)).reshape(-1, 3, 3) * wt
    G = G.reshape(len(G), -1)
    fits = [fit(G, n - inner - 1, q) for q in range(5)]
    a, cen = min(fits, key=lambda f: ((G - f[1][f[0]]) ** 2).sum())
    lab[far] = inner + 1 + a
    for k in range(n - inner - 1):
        cols[:, inner + 1 + k] = P[far][a == k].mean(0)
    i = t.run("gaze", n, [[tuple(255 * v) for v in f] for f in cols], 420, "state")
    cov = t.cover_w()
    for ex, ey in EYES:
        dx, dy = ex - c[0], ey - c[1]
        ws = (slice(sl[0].start // 2 + dy, sl[0].stop // 2 + dy), slice(sl[1].start // 2 + dx, sl[1].stop // 2 + dx))
        ok = m & (cov[ws] < 0.5)
        t.lab[ws][ok] = i + lab[ok]
    print("  gaze: %d px an eye, %d pupil patterns of %d; pixels wrong by pose:" % (m.sum(), inner, len(pats)), best[2].astype(int))


def fit(F, n, seed):
    rng = np.random.default_rng(SEED + seed)
    cen = [F[rng.integers(len(F))]]
    d = ((F - cen[0]) ** 2).sum(1)
    for _ in range(1, n):
        cand = rng.choice(len(F), 8, p=d / d.sum())
        opts = [np.minimum(d, ((F - F[k]) ** 2).sum(1)) for k in cand]
        b = int(np.argmin([o.sum() for o in opts]))
        cen.append(F[cand[b]])
        d = opts[b]
    cen = np.array(cen)
    for _ in range(40):
        a = ((F ** 2).sum(1)[:, None] - 2 * F @ cen.T + (cen ** 2).sum(1)[None]).argmin(1)
        cen = np.array([F[a == k].mean(0) if (a == k).any() else F[rng.integers(len(F))] for k in range(n)])
    a = ((F ** 2).sum(1)[:, None] - 2 * F @ cen.T + (cen ** 2).sum(1)[None]).argmin(1)
    return a, cen


# ===================================================================== the wings
LEFT = [((20, 238), (72, 268), 25), ((17, 258), (73, 291), 26), ((15, 279), (71, 314), 26), ((14, 301), (67, 336), 26),
        ((14, 326), (62, 374), 25), ((15, 352), (56, 402), 24), ((17, 380), (49, 430), 23)]
RIGHT = [((284, 240), (243, 262), 21), ((284, 257), (242, 281), 22), ((284, 275), (242, 301), 22), ((284, 294), (243, 321), 22),
         ((284, 312), (246, 341), 22), ((284, 330), (252, 361), 21), ((284, 347), (260, 382), 20)]


SLOPE = spline([(48.5, 431), (46.5, 446), (50, 466), (61, 488), (80, 508), (107, 527)], 8)
CLAW_L, CLAW_R, CLAW_E = (111, 531), (209, 531), (68, 353)                   # the talons' pivots
EGGS = ((231.5, 473.5, 10.8, 0.35), (219.8, 489.2, 10.6, -0.5), (242.4, 490, 10.9, 0.95))


def wing_base(t):
    """The dark under the feathers, and the long primaries down the outside edge."""
    for pts in ([(30, 190), (12, 200), (5, 240), (4, 320), (6, 440), (13, 442), (44, 420), (60, 330), (70, 250)],
                [(284, 200), (284, 370), (264, 368), (244, 330), (238, 250), (246, 205)]):
        sl = E.bwin(pts, 3)
        d = E.sd_poly(E.XM[sl], E.YM[sl], lines(pts))
        t.paint(sl, E.aa(d), E.rc("copper", 0.07 + 0.08 * t.n2[sl]), cover=True)
    for k, (y0, y1, x0, x1, w) in enumerate(((420, 577, 9, 16, 19), (350, 520, 6, 9, 19), (248, 458, 6, 6, 18))):
        for m in (lambda x: 321 - x,):
            feather(t, (m(x0), y0), (m(x1), y1), w, ("brass", "copper", "brass")[k], (0.06, 0.42), tipr=0.16, neck=0.12, verd=0.35, rivet=False)
    feather(t, (314, 200), (316, 380), 14, "copper", (0.10, 0.40), tipr=0.16, neck=0.8, verd=0.35, rivet=False)
    # the left wing's primaries: six long feathers that sweep on down to the talon. Their upper edge is the wall
    sl = E.mwin(0, 330, 112, 580)
    d = E.sd_poly(E.XM[sl], E.YM[sl], lines(SLOPE + [(104, 578), (2, 578), (3, 450), (12, 380), (40, 350)]))
    t.paint(sl, E.aa(d), E.rc("copper", 0.05 + 0.08 * t.n2[sl]), cover=True)
    for k, (b, p, w, bow) in enumerate((((7, 250), (13, 580), 20, -1), ((10, 300), (36, 580), 25, -5), ((16, 360), (60, 578), 26, -9),
                                        ((22, 375), (82, 569), 26, -13), ((29, 385), (101, 554), 26, -17), ((37, 392), (107, 533), 25, -20.5))):
        feather(t, b, p, w, "copper" if k % 2 == 0 else "brass", (0.16, 0.58), bend=bow, tipr=0.22, neck=0.25 if k < 2 else 0.8, verd=0.45, barb=0.03, rivet=False, group=1)
        sl, d, s = t.last
        m = d < 0
        t.grp[sl][m] = 1 + np.clip((s[m] * 9.0 - 1.4).astype(int), 0, 6)      # light runs ALONG them, not from one to the next


def wings(t):
    t.edges = []
    for rows, side in ((LEFT, 1), (RIGHT, -1)):
        D, S = np.full((E.MH, E.MW), 99.0, np.float32), np.zeros((E.MH, E.MW), np.float32)
        t.edges.append((D, S))
        for i in range(6, -1, -1):                                            # the lowest first: each laps the one below
            b, p, w = rows[i]
            feather(t, b, p, w, "brass", (0.12, 0.60), bend=-4 * side, group=i + 1, verd=0.62, tipr=0.36, rivet=False)
            sl, d, s = t.last
            m = d < D[sl]
            D[sl][m], S[sl][m] = d[m], s[m]
            c = (b[0] + (p[0] - b[0]) * 0.60, b[1] + (p[1] - b[1]) * 0.60)
            rv(t, c, 1.7, "brass")
        # the coverts: rows of small copper plates over the roots
        n = 13 if side > 0 else 9
        for j in range(n - 1, -1, -1):
            y = 234 + j * (15.0 if side > 0 else 14.5)
            for x0, dx, ln in ((10, 11, 24), (22, 12, 23)) if side > 0 else ((281, -10, 22),):
                x = x0 + (3 if j % 2 else 0) * side
                feather(t, (x, y), (x + dx * 0.9, y + ln), 15, "copper", (0.12, 0.50), group=min(7, 1 + j // 2) if side > 0 else min(7, 1 + (j * 7) // 9), rivet=False,
                        verd=0.6, tipr=0.55, neck=0.7, barb=0.04)


def shoulders(t):
    """Two round plates, each with a window through which the wheel that works the wing is seen."""
    for c, r in ((SH_L, 33.5), (SH_R, 27.5)):
        side = 1 if c is SH_L else -1
        for a in range(-10, 200, 21):                                         # a collar of plates
            th = math.radians(a if side > 0 else 180 - a)
            p = lambda q: (c[0] + q * math.cos(th), c[1] + q * math.sin(th) / ASP)                        # noqa: E731,B023
            if a < 60 or p(r + 11)[0] > 283:
                continue
            feather(t, p(r - 6), p(r + 11), 14, "copper", (0.15, 0.52), rivet=False, tipr=0.6, verd=0.5)
        t.disc(c, r + 1.5, "brass", top=0.4, bevel=2.0, cover=True)
        sl = E.bwin([c], r + 2)
        q = np.hypot(E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP)
        t.paint(sl, np.clip(r - 3.2 - q, 0, 1), E.rc("copper", 0.02 + 0.10 * np.clip(q / r, 0, 1)))
        t.cover[sl][q < r - 3.6] = 0
        for k in range(8):
            a = TAU * (k + 0.5) / 8
            rv(t, (c[0] + (r - 0.8) * math.cos(a), c[1] + (r - 0.8) * math.sin(a) / ASP), 1.2, "wall")


# ===================================================================== the heart
HB = 24


def heart_fn(X, Y, k):
    """The mainspring behind the ribs: it winds a little, glows, lets go."""
    c = E.T(HEART)
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    w = 0.5 - 0.5 * math.cos(TAU * k / HB)
    beat = 0.5 - 0.5 * math.cos(TAU * ((k / HB) ** 0.8 - 0.08))
    gap = 7.6 - 1.1 * w
    u = (r / gap - th / TAU + 0.9 * w) % 1.0
    v = np.exp(-((u - 0.42) / 0.20) ** 2)
    glow = np.clip(1.25 - r / 52, 0, 1.1) * (0.66 + 0.34 * beat)
    f = np.clip((0.10 + 0.20 * glow) + v * (0.18 + 0.62 * glow), 0, 1)
    stops = [(14, 4, 6), (58, 10, 8), (120, 28, 8), (190, 66, 12), (244, 124, 26), (255, 186, 70), (255, 238, 170)]
    rgb = np.stack([np.interp(f, np.linspace(0, 1, 7), [s[i] / 255.0 for s in stops]) for i in range(3)], -1)
    return rgb, (r < R_HEART - 1) * 1.0


def heart(t, n):
    c = E.T(HEART)
    sl = E.bwin([HEART], R_HEART + 22)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - c[0], Y - c[1]
    r = np.hypot(x, y)
    tick = np.abs(((np.arctan2(y, x) * 60 / TAU + 0.5) % 1) - 0.5) * r * TAU / 60                    # inlaid round her heart: a minute track
    five = np.abs(((np.arctan2(y, x) * 12 / TAU + 0.5) % 1) - 0.5) * r * TAU / 12
    on = (np.abs(r - 66) < 0.55) | ((tick < 0.5) & (r > 62.5) & (r < 66)) | ((five < 1.2) & (r > 60.5) & (r < 66))
    t.paint(sl, on * (Y > 250 * ASP) * (Y < 340 * ASP) * 0.9, E.rc("copper", 0.42))
    t.shadow(HEART, R_HEART + 2)
    t.paint(sl, r < R_HEART, (0.05, 0.01, 0.01))
    t.animate("heart", E.bwin([HEART], R_HEART), heart_fn, HB, n, 80)
    # the ribs: a breastbone and five pairs, lit from outside by the lamp and from inside by the spring
    d = np.full(X.shape, 99.0, np.float32)
    for k, y0 in enumerate((-34, -20, -6, 8, 22)):
        ax = np.abs(x)
        yy = y0 - 5.5 * np.sin(np.clip(ax / 46, 0, 1) * 2.2) + 0.0062 * ax ** 2 * (0.55 + 0.35 * k)
        d = np.minimum(d, norm(np.abs(y - yy) - (3.0 - 0.018 * ax)))
    d = np.minimum(d, E.sd_box(x, y, -3.0, -44, 3.0, 32) - 1.2)
    d = np.minimum(d, np.hypot(x, y - 33) - 5.0)
    d = np.maximum(d, r - R_HEART + 3)
    t.paint(sl, 0.55 * np.clip(1 - slide(d, 3, 4) / 3, 0, 1) * (r < R_HEART - 4), (0.10, 0.01, 0.0), cover=False)
    warm = np.clip(1.15 - r / 46, 0, 1)
    t.paint(sl, E.aa(d - 0.9), (0.05, 0.012, 0.008), cover=True)
    col = C.shade(d, 2.2, "brass", 0.56 - 0.0035 * (x * 0.55 + y * 0.83))
    gy, gx = np.gradient(d, E.DY, E.DX)
    inner = np.clip(gx * -np.sign(x) * 0.4 + gy * 0.9, 0, 1) * (1 - E.smooth(0, 1.6, -d)) * (0.35 + 0.65 * warm)
    col = col * (1 - inner[..., None]) + E.rc("amber", 0.72) * inner[..., None]
    t.paint(sl, E.aa(d), col, cover=True)
    for y0 in (-34, -20, -6, 8, 22):
        rv(t, (HEART[0], (c[1] + y0) / ASP), 1.5, "wall")
    # the hoop: a brass band with sixty teeth cut in its face, between two bright edges
    t.paint(sl, E.aa(r - R_HEART - 5.6) * (r > R_HEART - 4), (0.02, 0.01, 0.01), cover=True, wall=True)
    th = np.arctan2(y, x)
    band = np.abs(r - R_HEART - 0.4) - 4.2
    v = 0.44 + 0.22 * np.cos(th + 2.16) - 0.20 * (np.abs(((th * 48 / TAU) % 1) - 0.5) > 0.36) * (np.abs(r - R_HEART - 0.4) < 2.2)
    t.paint(sl, E.aa(band), E.rc("brass", v), cover=True, wall=True)
    for q0, sg in ((R_HEART + 4.0, 1), (R_HEART - 3.2, -1)):
        lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83) * sg
        t.paint(sl, E.aa(np.abs(r - q0) - 1.1), E.rc("wall", 0.60 + 0.40 * lit), cover=True, wall=True)
    door = E.sd_box(x, y, -14, 45, 14, 57) - 1.5
    t.paint(sl, E.aa(door - 1), (0.02, 0.01, 0.01), cover=True, wall=True)
    t.paint(sl, E.aa(door), C.shade(door, 2.0, "brass", 0.55 - 0.02 * (y - 51) - 0.2 * (np.abs(np.abs(x) - 0.0) < 0.6)), cover=True, wall=True)
    for dx in (-9, 9):
        rv(t, (HEART[0] + dx, HEART[1] + 42.5), 1.6, "wall")


# ===================================================================== the lower works
def gizzard(t):
    """A window in her belly with a small train in it. Flat glass: the ball rolls over it."""
    pts = [(108, 345), (212, 345), (219, 359), (208, 400), (184, 406), (136, 406), (112, 400), (101, 359)]
    sl = E.bwin(pts, 8)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines(pts)) - 1
    t.paint(sl, E.aa(d - 3.4), (0.02, 0.01, 0.01))
    t.paint(sl, E.aa(d - 2.6), C.shade(np.abs(d - 1.0) - 1.6, 1.0, "brass", 0.42))
    t.paint(sl, E.aa(d), E.rc("floor", 0.06 + 0.16 * np.clip(C.perlage(X, Y, 7.5) * 3 + 0.4, 0, 1)))
    a = C.Gear((160, 371), 16, 2.75, "copper", spokes=4, way=1, jewel=2.6, top=0.62)
    b = a.drive(12, 27, ramp="copper", spokes=3, jewel=2.2)
    c = a.drive(12, 153, ramp="copper", spokes=3, jewel=2.2)
    return [a, b, c]


def olive(t):
    """Minerva's olive: two sprays inlaid in the floor either side of the lamps, verdigris leaves on a copper stem."""
    for side in (1, -1):
        m = lambda x: x if side > 0 else 320 - x                                                        # noqa: E731,B023
        st = spline([(151, 541), (143, 537), (133, 529), (127, 516), (128, 502)], 8)
        sl = E.bwin([(m(x), y) for x, y in st], 14)
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_pline(X, Y, [E.T((m(x), y)) for x, y in st])
        t.paint(sl, E.aa(d - 1.0), E.rc("copper", 0.40))
        for k in range(2, len(st) - 1, 4):
            (x0, y0), (x1, y1) = st[k], st[k + 1]
            a = math.atan2((y1 - y0) * ASP, x1 - x0)
            for w in (-1, 1):
                b = a + w * 0.75
                p, q = (m(x0), y0), (m(x0 + 11 * math.cos(b)), y0 + 11 * math.sin(b) / ASP)
                leaf(t, p, q, 5.2, 0.42 + 0.10 * w * side)
    sl = E.mwin(140, 502, 180, 534)
    d = E.sd_box(E.XM[sl], E.YM[sl], 145, 507.5 * ASP, 175, 528.5 * ASP) - 2.5
    t.plate(sl, d, "brass", top=0.30, bevel=1.2, cover=False, lift=0.6)
    t.paint(sl, E.aa(d + 1.6), E.rc("black", 0) + 0.02)
    for s, y, f, c in (("WIND", 510, F5, 0.74), ("HER", 520, F3, 0.56)):
        t.text(161, y + 1, s, E.rc("floor", 0.0), f, centre=True)
        t.text(160, y, s, E.rc("brass", c), f, centre=True)


def leaf(t, a, b, w, v):
    A, B = E.T(a), E.T(b)
    sl = E.bwin([a, b], 6)
    X, Y = E.XM[sl], E.YM[sl]
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    u = ((B[0] - A[0]) / ln, (B[1] - A[1]) / ln)
    s = np.clip(((X - A[0]) * u[0] + (Y - A[1]) * u[1]) / ln, 0, 1)
    q = -(X - A[0]) * u[1] + (Y - A[1]) * u[0]
    d = np.abs(q) - w / 2 * np.sin(math.pi * s ** 0.8)
    d = np.maximum(d, np.where((s <= 0) | (s >= 1), 1.0, -9))
    t.paint(sl, E.aa(d - 0.9) * 0.8, E.rc("floor", 0.0))
    t.paint(sl, E.aa(d), E.rc("verd", np.clip(v + 0.16 * np.sign(q) - 0.2 * (np.abs(q) < 0.4), 0, 1)))


def bezel(t, x, y):
    """A display's frame: brass, engraved, screwed down, almost flat."""
    sl = E.mwin(x - 12, y - 12, x + 140, y + 62)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x - 1.5, y * ASP - 1.5, x + 129.5, (y + 48) * ASP + 1.5) - 4
    t.plate(sl, d, "brass", top=0.40, finish="grain", bevel=1.8, cover=False, lift=0.8)
    i = E.sd_box(X, Y, x - 0.5, y * ASP - 0.5, x + 128.5, (y + 48) * ASP + 0.5) - 0.6
    t.paint(sl, E.aa(i), (0.01, 0.005, 0.005))
    for sx in (x - 2.6, x + 130.6):
        for sy in (y - 2.2, y + 50.2):
            rv(t, (sx, sy), 1.3, "wall")


def lane(t):
    """The way up behind her raised wing: a trough of brass ribs."""
    P = [E.T(p) for p in spline([(299, 452), (299, 330), (299, 215), (298, 182), (293, 155), (285, 128), (281, 104)], 8)]
    sl = E.mwin(262, 100, 316, 456)
    X, Y = E.XM[sl], E.YM[sl]
    d, u, side = E.pline_stn(X, Y, P)
    q = (u / 8.4) % 1.0
    v = 0.10 + 0.13 * np.clip(1 - np.abs(q - 0.35) / 0.24, 0, 1) - 0.06 * side * d / 12
    v = np.where(np.abs(q - 0.66) < 0.07, 0.0, v)
    a = np.clip((14.5 - d) / 1.5, 0, 1) * np.clip((E.T((0, 452))[1] - Y) / 30, 0, 1) * np.clip((Y - 122 * ASP) / 18, 0, 1)
    t.paint(sl, a, E.rc("brass", v))
    t.paint(sl, a * np.clip((d - 8) / 6, 0, 1) * 0.6, (0.01, 0.005, 0.005))


def breastplate(t):
    pts = [(82, 160), (120, 157), (200, 157), (238, 160), (236, 214), (214, 232), (178, 246), (160, 249), (142, 246), (106, 232), (84, 214)]
    sl = E.bwin(pts, 6)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines(pts)) - 1
    row, tip, qx = scales(X, Y, 9.0, 6.5, 7.0)
    v = 0.26 + 0.16 * (1 - tip) - 0.17 * (tip < 0.10) - 0.05 * qx
    t.paint(sl, 0.45 * np.clip(1 - np.maximum(d, 0) / 5, 0, 1), (0, 0, 0))
    t.paint(sl, E.aa(d), C.shade(np.where(d > -3.4, d, -3.4 - 0 * d), 1.6, "copper", np.where(np.abs(d + 3.0) < 0.6, 0.06, np.where(d > -2.6, 0.5, v)), hi=0.85))
    bezel(t, 96, 168)
    m = E.scale_mask(E.text_mask("MINERVA", F5), 1, 1)
    m = E.scale_mask(m, 2, 2)
    x0, y0 = 160 - m.shape[1] // 2, 225
    t.stamp(x0 + 1, y0 + 1, m, E.rc("copper", 0.0))
    t.stamp(x0, y0, m, E.rc("brass", 0.72))
    top = m.copy()
    top[2:] &= ~m[:-2]
    t.stamp(x0, y0, top, E.rc("brass", 0.95))


def nest(t):
    """In place of a slingshot: a nest of wire and twigs, flat, and three brass eggs standing in it, the kickers. They
    touch, so nothing can lodge between them, and the ball has its own width and a half all round."""
    c = (231.5, 485)
    sl = E.bwin([c], 46)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - c[0], Y - c[1] * ASP
    q = np.hypot(x, y)
    t.paint(sl, 0.75 * np.clip(1 - (np.hypot(x - 2, y - 3) - 28) / 8, 0, 1), (0.01, 0.004, 0.004))
    rng = np.random.default_rng(SEED + 5)
    for k in range(110):                                                      # each twig a chord that bows round the bowl
        a, rad = rng.uniform(0, TAU), 18 + 11.5 * (((k * 0.618) % 1.0) ** 0.8)
        half, lean = rng.uniform(0.35, 0.70), rng.uniform(-3.2, 3.2)
        pts = [(c[0] + (rad + lean * f) * math.cos(a + half * f), c[1] + (rad + lean * f) * math.sin(a + half * f) / ASP) for f in (-1, -0.5, 0, 0.5, 1)]
        w = E.bwin(pts, 4)
        d = E.sd_pline(E.XM[w], E.YM[w], lines(pts)) - rng.uniform(0.6, 1.0)
        ramp, v = (("oak", 0.62), ("oak", 0.95), ("brass", 0.46), ("copper", 0.50), ("oak", 0.45))[k % 5]
        t.paint(w, E.aa(slide(d, 2, 3) - 0.3) * 0.7, (0.015, 0.006, 0.005))
        t.paint(w, E.aa(d), E.rc(ramp, np.clip(v + 0.16 * math.cos(a + 2.16) - 0.12 * d, 0, 1)))
    t.paint(sl, 0.8 * np.clip(1 - (q - 12) / 8, 0, 1), (0.02, 0.008, 0.006))
    for k, (ex, ey, rad, tilt) in enumerate(EGGS):
        w = E.bwin([(ex, ey)], rad + 9)
        X, Y = E.XM[w] - ex, E.YM[w] - ey * ASP
        d = np.hypot(X, Y) - rad
        t.paint(w, 0.85 * np.clip(1 - (np.hypot(X - 3, Y - 4.5) - rad) / 5, 0, 1), (0.01, 0.004, 0.004))
        t.paint(w, E.aa(d - 1.1), (0.02, 0.008, 0.008), cover=True, wall=True)
        u, v = X * math.cos(tilt) + Y * math.sin(tilt), -X * math.sin(tilt) + Y * math.cos(tilt)
        nz = np.sqrt(np.clip(1 - (np.hypot(X, Y) / (rad + 0.6)) ** 2, 0, 1))
        toward = (-X * 0.55 - Y * 0.83) / rad
        lit = 0.24 + 0.34 * nz + 0.44 * toward
        lat = v + 0.12 * u * u / rad                                           # a turned band round its waist, with a bead of pins
        lit = lit - 0.20 * (np.abs(np.abs(lat - 1.0) - 2.4) < 0.55)
        lit = np.where((np.hypot(X, Y) < rad - 2.0) & (np.abs(lat - 1.0) < 0.9) & (np.abs((u / 4.0) % 1 - 0.5) < 0.22), lit + 0.22, lit)
        lit = lit + 0.80 * np.exp(-((X + rad * 0.36) ** 2 + (Y + rad * 0.44) ** 2) / 5.0) + 0.16 * E.smooth(0.75, 1.0, np.hypot(X, Y) / rad) * (toward < -0.4)
        t.paint(w, E.aa(d), E.rc("brass", np.clip(lit, 0.06, 1)), cover=True, wall=True)
        rim = np.abs(d + 0.9) - 0.9
        t.paint(w, E.aa(rim), E.rc("wall", np.clip(0.55 + 0.5 * (-X * 0.55 - Y * 0.83) / rad, 0.08, 1)), cover=True, wall=True)
        t.grp[w][(d < -1.8) & (toward > -0.15)] = (5, 7, 3)[k]                                       # their glint is the wings' ripple


def foot(t, c, side):
    """What is behind a talon's hub: a scaled foot, and two toes that stay where they are, hooked over the perch."""
    m = lambda dx: c[0] + dx * side                                                                      # noqa: E731
    for tip, mid, w in (((m(-15), 580), (m(-11), 552), 5.4), ((m(9), 581), (m(8.5), 554), 5.0)):
        pts = spline([(c[0], c[1] + 4), mid, tip], 8)
        P = lines(pts)
        sl = E.bwin(pts, 12)
        X, Y = E.XM[sl], E.YM[sl]
        d0, u, sd = E.pline_stn(X, Y, P)
        ln = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(P, P[1:]))
        f = np.clip(u / ln, 0, 1)
        nail = f > 0.70
        half = np.where(nail, w * 0.92 * np.clip((1 - f) / 0.30, 0, 1) ** 0.75, w + 0.9 * np.abs(np.sin(u * math.pi / 8.2)) - 0.6)
        d = d0 - half
        t.paint(sl, 0.7 * np.clip(1 - slide(d, 5, 7) / 4, 0, 1), (0.01, 0.004, 0.004), cover=True)
        t.paint(sl, E.aa(d - 0.9), (0.02, 0.008, 0.008), cover=True)
        lit = 0.50 - 0.30 * np.where(np.abs(X - np.interp(Y, [p[1] for p in P], [p[0] for p in P])) < 0.8, 0, np.sign(X - np.interp(Y, [p[1] for p in P], [p[0] for p in P]))) * d0 / w
        band = (u / 8.2) % 1.0
        body = E.rc("brass", np.clip(lit + 0.10 * band - 0.42 * (band < 0.13), 0.04, 1))
        horn = E.rc("steel", np.clip(lit + 0.16, 0.1, 1))
        t.paint(sl, E.aa(d), np.where(nail[..., None], horn, body), cover=True)
    sl = E.bwin([c], 20)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
    d = np.hypot(X, Y - 7.5) - 12.0
    row, tip, qx = scales(X + 60, Y + 60, 5.6, 4.4, 4.5)
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 4, 6) / 4, 0, 1), (0.01, 0.004, 0.004))
    t.paint(sl, E.aa(d - 0.9), (0.02, 0.008, 0.008), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.8, "brass", 0.40 + 0.16 * (1 - tip) - 0.26 * (tip < 0.16)), cover=True)


def hinge(t):
    """Low on the folded wing, by the perch: the wheel that opens its primaries, on the shoulder's colours."""
    c, r = HINGE, 19.0
    t.disc(c, r + 1.8, "brass", top=0.42, bevel=2.0, cover=True)
    sl = E.bwin([c], r + 2)
    q = np.hypot(E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP)
    t.paint(sl, np.clip(r - 2.4 - q, 0, 1), E.rc("copper", 0.02 + 0.10 * np.clip(q / r, 0, 1)))
    t.cover[sl][q < r - 2.8] = 0
    for k in range(6):
        a = TAU * (k + 0.5) / 6
        rv(t, (c[0] + (r - 0.4) * math.cos(a), c[1] + (r - 0.4) * math.sin(a) / ASP), 1.2, "wall")


HINGE = (30, 543)


def perch(t):
    """The apron: a turned oak perch in brass collars. Her winding key goes through the middle of it."""
    sl = E.mwin(0, 566, 320, 600)
    X, Y = E.XM[sl], E.YM[sl]
    y = Y / ASP
    d = np.abs(y - 586) * ASP - 14.5
    v = 0.62 - 0.030 * (y - 578) * 1.6 + 0.10 * np.sin(X * 0.045 + 6 * t.n1[sl]) + 0.12 * (E.sample(t.n2, (E.XM[sl] * 0.32) * 2, (E.YM[sl] * 2.2 % 700) * 2) - 0.5) * 2
    v = np.where(np.abs(y - 577) < 1.0, v + 0.18, v)
    t.paint(sl, 0.8 * np.clip(1 - d / 6, 0, 1), (0, 0, 0))
    t.paint(sl, E.aa(d - 0.8), (0.02, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(d), E.rc("oak", np.clip(v, 0, 1)), cover=True)
    for x0, x1 in ((2, 10), (76, 84), (236, 244), (310, 318)):
        q = E.sd_box(X, Y, x0, 572 * ASP, x1, 600 * ASP) - 0.6
        t.paint(sl, E.aa(q - 0.8), (0.02, 0.01, 0.01), cover=True)
        vv = 0.92 - 0.036 * (y - 575) * 1.1 - 0.2 * (np.abs(X - (x0 + x1) / 2) < 0.7)
        t.paint(sl, E.aa(q), E.rc("brass", np.clip(vv, 0.05, 1)), cover=True)
    for x, s in ((54, "WAKE HER"), (266, "MIND HER")):
        w = len(s) * 4 + 7
        q = E.sd_box(X, Y, x - w / 2, 581 * ASP, x + w / 2, 591 * ASP) - 1
        t.plate(sl, q, "brass", top=0.60, finish=None, bevel=1.2)
        t.text(x, 584, s, E.rc("copper", 0.03), F3, centre=True)
        for dx in (-1, 1):
            rv(t, (x + dx * (w / 2 + 5), 586), 1.6, "brass")
    q = np.hypot(X - 160, (y - 583) * ASP)                                      # the arbor's plate
    t.paint(sl, E.aa(q - 21), (0.02, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(q - 20), C.shade(np.maximum(q - 20, 17.5 - q), 1.4, "brass", 0.55) * (q > 17.4)[..., None] + E.rc("copper", 0.03 + 0.16 * (np.abs(q - 13) < 0.8)) * (q <= 17.4)[..., None], cover=True)
    t.cover[sl][q < 18.4] = 0


KF = 8


def key_fn(X, Y, k):
    """The key, seen along its shaft: two pierced wings that go round a click at a time, eight clicks to the half
    turn. It is built of sixteenths of a turn and two depths, so sixteen colours play it with no blur at all."""
    x, y = X - 160, Y - 583 * ASP
    q, a = np.hypot(x, y), (np.arctan2(y, x) * 16 / TAU + 0.5) % 16
    sec = np.floor(a)
    off = (sec - k) % 8
    eye_ = (q > 10.4) & (q < 14.2)                                            # the hole pierced in each wing
    on = np.where(eye_, (off == 1) | (off == 7), (off <= 1) | (off == 7)) & (q > 6.4) & (q < 17.0)
    lit = np.abs(np.cos((sec % 8) * TAU / 16 - 0.98))                          # the same for both wings
    rgb = np.where(on[..., None], E.rc("brass", 0.60 + 0.22 * lit), E.rc("copper", 0.06))
    hub = q < 6.4
    rgb = np.where(hub[..., None], C.shade(q - 6.4, 1.5, "brass", np.where(q < 2, 0.15, 0.7)), rgb)
    return rgb, (q < 17.8) * 1.0


# ====================================================================== the walls
def mirror(p):
    return [(320 - q[0], q[1]) for q in p]


LANE_OUT = spline([(312, 446), (312, 330), (312, 215), (311, 185), (308, 160), (302.5, 130), (298, 108), (295.5, 93.5)], 8)
LANE_IN = spline([(285.5, 372), (285.5, 300), (285.5, 200), (285, 178), (279, 156), (268.5, 138.5)], 8)


RIGHT_LOW = spline([(312, 446), (312, 490), (312, 530), (311.5, 574)], 8)


def walls(t):
    cl, cr = EYES
    a0 = -math.degrees(math.acos(62 / (R_LANE + 1.5)))
    rail(t, arc(cl, R_LANE + 1.5, a0, -290, 80), 2.2)
    rail(t, arc(cr, R_LANE + 1.5, 180 - a0, 361, 60), 2.2)
    rail(t, arc(cr, R_LANE + 1.5, 51, 110, 24), 2.2)
    post(t, (160, 58.5), 4.6)
    neck = spline([(123, 150), (110, 158), (92, 161), (76, 165), (67, 174), (66, 188)], 8)
    rail(t, neck, 2.4)
    rail(t, mirror(spline([(123, 150), (110, 158), (92, 161), (76, 165), (66, 175), (63, 193)], 8)), 2.4)
    post(t, (123, 149), 4.2), post(t, (197, 149), 4.2)
    rail(t, LANE_OUT, 2.4), rail(t, LANE_IN, 2.4)
    post(t, (285.5, 372), 4.2)
    # each wing's edge, as one bright line round all seven tips: their union's outline, on the side the ball meets
    for D, S in t.edges:
        t.metal(E.FULL, np.maximum(np.abs(D + 0.2) - 1.35, np.maximum((0.66 - S) * 40, 46 - E.XM if D is t.edges[0][0] else E.XM - 262)), "wall", bevel=1.3, top=0.66, lo=0.12, ao=0.5)
    # the outer walls of the lower table, the dividers, the way down to the claws
    rail(t, SLOPE, 2.2), rail(t, RIGHT_LOW, 2.4)
    rail(t, E_fillet([(282, 466), (282, 512), (216, 532)]), 2.6)                # one divider, on the right alone
    post(t, (282, 466), 4.0)


def E_fillet(pts, r=10):
    p, _ = E.fillet(lines(pts), r)
    return [(x, y / ASP) for x, y in p]


# ================================================================ lights and the relighting trick
def relight(t, idx, mask, names, group, n_group):
    """Pixels of `mask` whose art colour is one of `names` ("brass3") get a run entry of their own per group:
    index start + group * len(names) + which. Returns (start, base colours of one group)."""
    which = [E.RAMP0[a[:-1]] + int(a[-1]) for a in names]
    start = t.next
    k = len(which)
    for j, a in enumerate(which):
        m = mask & (idx == a) & (t.lab == 0)
        t.lab[m] = start + group[m] * k + j
    return start, [E.TABLE[a] for a in which]


def world(a):
    return a.reshape(E.H, 2, E.W, 2).mean((1, 3))


def mix(a, b, f):
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


# ==================================================================== the scenes
def oklum(c):
    return (0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0


def grade(stops, keep, gain=1.0, sat=1.0):
    """A mood: every colour goes part of the way (1 - keep) to a gradient by its own brightness."""
    def f(c):
        c = tuple(min(255.0, max(0.0, v)) for v in c)
        m = K.grad(stops, min(1, oklum(c) ** 0.75 * 1.02))
        g = 255 * oklum(c)
        c2 = tuple(g + (v - g) * sat for v in c)
        return tuple(min(255, max(0, gain * (keep * c2[i] + (1 - keep) * m[i]))) for i in range(3))
    return f


ASLEEP = grade([(3, 5, 12), (10, 18, 36), (24, 42, 72), (54, 82, 122), (108, 146, 186), (186, 214, 238), (232, 244, 255)], 0.10, 0.80)
DUSK = grade([(6, 3, 16), (24, 10, 48), (62, 22, 84), (128, 40, 84), (206, 76, 56), (255, 146, 66), (255, 222, 150)], 0.22, 0.86)
FLIGHT = grade([(4, 8, 20), (14, 26, 52), (44, 66, 98), (104, 132, 160), (176, 196, 210), (232, 236, 226), (255, 255, 246)], 0.42, 1.04, 1.25)


def flight_art():
    """The last scene by material: brass goes to gold, copper to silver, everything she stands on falls away into night."""
    ramp = {"brass": [(10, 12, 26), (36, 40, 58), (84, 80, 88), (138, 122, 98), (206, 166, 88), (250, 212, 116), (255, 240, 180), (255, 252, 232)],
            "copper": [(12, 16, 32), (30, 38, 64), (54, 68, 100), (86, 104, 138), (126, 146, 176), (170, 188, 210), (212, 224, 236), (244, 248, 252)],
            "floor": [(5, 8, 22), (10, 15, 36), (17, 25, 54), (28, 40, 76), (46, 62, 104), (74, 94, 138)],
            "bench": [(3, 5, 16), (5, 9, 26), (9, 15, 38), (15, 24, 54), (26, 38, 78)],
            "wall": [(26, 30, 48), (72, 80, 104), (124, 134, 158), (176, 186, 204), (218, 226, 236), (244, 248, 252), (255, 255, 255)]}
    return [c for n, cols in RAMPS for c in (ramp.get(n) or [FLIGHT(q) for q in cols])]


def frames(t, name, f=None, pick=None):
    fr = t.runs[name]["frames"]
    if pick is not None:
        fr = [fr[k] for k in pick]
    return [[f(c) for c in p] for p in fr] if f else fr


# ====================================================================== the displays
def owl_dots(eye=1.0, look=0):
    d = np.zeros((24, 64), np.float32)
    y, x = np.mgrid[0:24, 0:64].astype(np.float32)
    for cx in (21.5, 41.5):
        r = np.hypot(x - cx, y - 12)
        d = np.where(np.abs(r - 9.3) < 0.7, 6, d)
        d = np.where((r < 8) & (np.abs(y - 12) < 8 * eye), 11 - r * 0.5, d)
        d = np.where((np.hypot(x - cx - look, y - 12) < 3.4) & (np.abs(y - 12) < 8 * eye), 0, d)
        d = np.where((np.abs(y - 12 - 0.02 * (x - cx) ** 2) < 0.6) & (r < 8) & (eye < 0.2), 13, d)
        d = np.where((np.hypot(x - cx + 2, y - 10) < 1.1) & (eye > 0.5), 15, d)
    b = (np.abs(x - 31.5) < 3.0 - 0.42 * (y - 13)) & (y > 12)
    d = np.where(b, 13, d)
    for s in (-1, 1):
        d = np.where((np.abs(y - 5.5 + (np.abs(x - 31.5) - 4) * 0.26) < 1.1) & ((x - 31.5) * s > 3) & ((x - 31.5) * s < 25), 15, d)
    return d


def displays(t):
    u = lambda a: np.clip(a, 0, 15).astype(np.uint8)                                                     # noqa: E731
    a = []
    for e, l in ((1.0, 0), (1.0, 3), (1.0, -3), (0.05, 0)):
        a.append(u(owl_dots(e, l)))
    q = K.dots()
    for k, s in enumerate(("I HAVE NO", "MOUTH AND", "SPEAK HOURLY")):
        K.dot_text(q, 32, 2 + 7 * k, s, 14 if k != 2 else 15, F3, True)
    a.insert(3, q)
    q = K.dots()
    K.dot_text(q, 32, 3, "WHAT AM I?", 15, F5, True)
    K.dot_text(q, 32, 15, "SHOOT IT", 9, F3, True)
    a.insert(4, q)
    t.display(96, 168, a, 900)
    b = []
    for k in range(4):
        q = K.dots()
        K.dot_text(q, 32, 2, "1,250,000", 15, F5, True)
        q[11, 2:62] = 4
        K.dot_text(q, 2, 14, "BALL 2", 10)
        K.dot_text(q, 40, 14, "WOUND", 10)
        for i in range(8):                                                     # turns of the key
            q[21:23, 2 + i * 8:8 + i * 8] = 14 if i < 5 else (9 if i == 5 and k % 2 else 2)
        b.append(q)
    t.display(72, 415, b, 350)


# ======================================================================= the claws
def claw(X, Y, piv, tip):
    """One of her toes: a brass hub, a heavy banded toe, and a steel claw that bends over at the end."""
    vx, vy = tip[0] - piv[0], tip[1] - piv[1]
    ln = math.hypot(vx, vy)
    vx, vy = vx / ln, vy / ln
    s = (X - piv[0]) * vx + (Y - piv[1]) * vy
    q = -(X - piv[0]) * vy + (Y - piv[1]) * vx
    if vx < 0:
        q = -q                                                                 # + is the underside, both hands
    f = np.clip(s / ln, 0, 1)
    j = 0.56                                                                   # where the toe ends and the claw begins
    g = np.clip((f - j) / (1 - j), 0, 1)
    toe = 7.4 - 1.5 * f / j + 0.55 * np.abs(np.sin(math.pi * (s - 6.5) / 5.6))
    half = np.where(f < j, toe, 5.7 * (1 - g ** 1.5) + 1.5 * g ** 1.5)
    mid = 2.6 * g ** 2
    top, und = mid - half, mid + half
    d = np.maximum(np.maximum(top - q, q - und), np.maximum(-s, s - ln - 0.6))
    d = np.minimum(d, np.hypot(X - piv[0], Y - piv[1]) - 8.0)
    v = 0.96 - 0.70 * (q - top) / (und - top + 0.5)
    band = ((s - 6.5) / 5.6) % 1.0
    toe = E.rc("brass", np.clip(v - 0.06 + 0.10 * band, 0.10, 1))
    toe = np.where((band < 0.16)[..., None], E.rc("brass", 0.10), toe)
    horn = E.rc("steel", np.clip(np.where(np.abs(q - top - 2.0) < 0.8, 1.0, v), 0.2, 1))
    rgb = np.where((f < j)[..., None], toe, horn)
    rgb = np.where((np.abs(f - j) * ln < 0.7)[..., None], 0.04, rgb)
    h = np.hypot(X - piv[0], Y - piv[1])
    kn = h < 8.0
    lit = -((X - piv[0]) * 0.55 + (Y - piv[1]) * 0.83) / 8.0
    rgb = np.where(kn[..., None], E.rc("brass", np.clip(0.62 + 0.38 * lit, 0, 1)), rgb)
    rgb = np.where((np.abs(h - 4.8) < 0.6)[..., None], E.rc("brass", 0.12), rgb)
    rgb = np.where((h < 2.2)[..., None], E.rc("wall", 0.95), rgb)
    rgb = np.where((d > -0.9)[..., None], rgb * 0.45, rgb)
    return d, rgb


# ======================================================================== all of her
def build():
    t = Owl("minerva", 600, RAMPS, [(20, 8, 6), (255, 206, 138)])
    t.title = "MINERVA"
    bench(t)
    floor(t)
    face(t)
    lane(t)
    breastplate(t)
    bezel(t, 72, 415)
    olive(t)
    # moving things
    giz = gizzard(t)
    ruff(t)
    low = (t.rgb.copy(), t.cover.copy())
    wing_base(t)
    P = [(62, 420), (250, 420), (300, 200), (312, 200), (312, 446)] + RIGHT_LOW + [(200, 580), (108, 580), (107, 560)] + SLOPE[::-1]
    inside = E.sd_poly(E.XM, E.YM, lines(P)) < 0
    inside &= E.YM > 200 * ASP
    t.rgb[inside], t.cover[inside] = low[0][inside], low[1][inside]
    wings(t)
    shoulders(t)
    hinge(t)
    a = C.Gear((SH_L[0] - 7.5, SH_L[1] - 4), 16, 2.45, "brass", spokes=4, way=1, jewel=3.0, top=0.66)
    b = a.drive(8, 35, ramp="brass", jewel=2.0)
    c = C.Gear((SH_R[0] + 1, SH_R[1] - 1), 16, 2.55, "brass", spokes=4, way=-1, jewel=3.0, top=0.66, off=0.3)
    well = np.zeros((600, 320), bool)
    for p, r in ((SH_L, 29.6), (SH_R, 23.6), (HINGE, 16.4)):
        well |= np.hypot(E.XW - p[0], E.YW - p[1] * ASP) < r
    h = C.Gear(HINGE, 12, 2.3, "brass", spokes=3, way=1, jewel=2.4, top=0.66, off=0.2)
    t.train("shoulder", [a, b, c, h], C.turning(4, 6), n=8, ms=70, teeth=6, free=well)
    t.train("gizzard", giz, C.turning(4, 4), n=7, ms=110, teeth=5)
    heart(t, 17)
    eye_art(t)
    beak(t)
    # the escapement in her forehead
    c_ = (160, 35)
    sl = E.bwin([c_], 22)
    q = np.hypot(E.XM[sl] - 160, E.YM[sl] - c_[1] * ASP)
    t.paint(sl, np.clip(15.5 - q, 0, 1), E.rc("copper", 0.05))
    t.cover[sl][q < 15.2] = 0
    esc = C.Gear(c_, 11, 2.3, "steel", spokes=0, teeth="escape", hub=4, jewel=2.4)
    t.train("escape", [esc], C.ticking(2, hold=6), n=6, ms=55, teeth=6, shadow=False)
    t.metal(sl, np.abs(q - 16.4) - 1.5, "wall", bevel=1.0, top=0.7)
    nest(t)
    perch(t)
    foot(t, CLAW_L, 1), foot(t, CLAW_R, -1)
    t.animate("key", E.bwin([(160, 583)], 21), key_fn, KF, 16, 170)
    walls(t)
    displays(t)
    t.flush_walls()
    t.compile()
    gaze(t, 48)
    lights(t)
    scenes(t)
    return t


def lights(t):
    idx = t.index()
    free = (t.cover_w() < 0.5) & (t.lab == 0)
    # -- the ripple down the wings
    grp = t.grp[::2, ::2].astype(np.int32)
    idx[(grp > 0) & (idx == E.RAMP0["brass"] + 5)] -= 1
    s, base = relight(t, idx, grp > 0, ("brass3", "brass4"), np.maximum(grp - 1, 0), 7)
    hot = [(212, 166, 76), (252, 222, 138)]
    flash = [(255, 206, 110), (255, 248, 206)]

    def ripple(amp, n=28, f=None, tail=2.2, hot=hot, base=base):
        out = []
        for k in range(n):
            head = k / n * 10.5 - 1.5
            fr = []
            for i in range(7):
                x = head - i
                a = amp * (math.exp(-(x / (tail if x > 0 else 0.7)) ** 2))
                fr += [mix(b, h, a) for b, h in zip(base, hot)]
            out.append([f(c) for c in fr] if f else fr)
        return out
    t.ripple, t.flash = ripple, flash
    t.run("wings", 14, ripple(1.0), 90)
    for rows, side in ((LEFT, 1), (RIGHT, -1)):                               # an insert before each feather, lit with it
        for i, (b, p, w) in enumerate(rows):
            if side > 0 and i in (3, 4):
                continue                                                      # the elbow's claw swings there
            c = (p[0] + 11.5 * side, p[1] + 2.5)
            for sl, X, Y, q in ((E.bwin([c], 8), E.XM, E.YM, 0), (E.bwin([c], 8, "w"), E.XW, E.YW, 1)):
                d = (np.abs(X[sl] - c[0]) + 1.1 * np.abs(Y[sl] - c[1] * ASP)) * 0.72 - 3.0
                if q:
                    t.label(sl, d < 0, s + i * 2 + 1)
                else:
                    t.paint(sl, E.aa(d - 2.2), (0.02, 0.01, 0.01))
                    t.paint(sl, E.aa(d - 1.4), C.shade(d - 1.4, 1.2, "brass", 0.45))
    # -- the lamps: eight turns of the key, in an arc over the claws
    on = [(255, 190, 70)] * 8
    pat = [[1.0 if j < 5 else (1.0 if j == 5 and (k // 2) % 2 else 0.0) for j in range(8)] for k in range(4)]
    i = t.lamprun("wound", 8, on, None, pat, 160)
    for j in range(8):
        a = math.radians(-154 + 128 * j / 7)
        c = (159 + 41 * math.cos(a), 520 + 41 * math.sin(a) / ASP)
        sl = E.bwin([c], 8, "w")
        q = np.hypot(E.XW[sl] - c[0], E.YW[sl] - c[1] * ASP)
        m = E.bwin([c], 8)
        Q = np.hypot(E.XM[m] - c[0], E.YM[m] - c[1] * ASP)
        t.paint(m, E.aa(Q - 5.6), (0.02, 0.01, 0.01))
        t.paint(m, E.aa(Q - 5.0), C.shade(Q - 5.0, 1.5, "brass", 0.5))
        t.label(sl, q < 3.6, i + j)
    # -- the lane behind the wing: arrows that climb
    n = 4
    i = t.run("climb", n, [[mix((40, 22, 18), (255, 196, 96), math.exp(-(((k + f) % n) / 1.0) ** 1.5)) for k in range(n)] for f in range(n)], 110)
    for j in range(11):
        y0 = 408 - j * 21
        for r in range(5):
            for dx in (-1, 1):
                for w in range(2):
                    x, y = 299 + dx * r - (dx < 0) * 0, y0 + r + w
                    if free[y, x]:
                        t.lab[y, x] = i + j % n
    # -- the beam
    t.beam_n = beam(t, t.index())


BA, BS = 7, ("floor1", "floor2", "floor3")


def beam(t, idx):
    """Her gaze on the floor: pixels numbered by the way they lie from her eyes and by the floor's own shade."""
    free = (t.cover_w() < 0.5) & (t.lab == 0)
    x, y = E.XW - 160, E.YW - 105 * ASP
    a = np.degrees(np.arctan2(x, y))
    f = (np.clip(a / 34 * 0.5 + 0.5, 0, 0.9999)) * (BA - 1)
    g = np.clip(np.floor(f + 0.5), 0, BA - 1).astype(np.int32)                 # no dither: she throws a fan of plain shafts
    reg = free & (E.YW > 150 * ASP) & (E.YW < 572 * ASP) & (np.abs(a) < 40)
    shade = E.PAL_LAB[:, 0]                                                   # the floor there is drawn in three shades and no more:
    rungs = np.array([shade[E.RAMP0[a[:-1]] + int(a[-1])] for a in BS])       # each dark colour goes to the nearest in brightness
    plain = [k for k in range(E.N_TABLE) if E.GROUP[k] != "verd" and (shade[E.RAMP0["floor"]] + rungs[0]) / 2 < shade[k] < rungs[2] + 0.03]
    s = t.next
    for k in plain:
        m = reg & (idx == k)
        t.lab[m] = s + g[m] * len(BS) + int(np.abs(rungs - shade[k]).argmin())
    base = [E.TABLE[E.RAMP0[a[:-1]] + int(a[-1])] for a in BS]
    t.beam_base = [base[j] for _ in range(BA) for j in range(len(BS))]
    t.run("beam", BA * len(BS), [t.beam_base], 1000)
    return BA


def scenes(t):
    N = len(BS)

    def still(f):
        return ([[f(c) for c in t.beam_base]], 1000)

    def sweep(f):
        out, n = [], 64
        lit = [(128, 58, 34), (182, 98, 46), (226, 142, 68)]
        for k in range(n):
            at = (0.5 + 0.40 * math.sin(TAU * k / n) + 0.10 * math.sin(3 * TAU * k / n)) * (BA - 1)
            fr = []
            for a in range(BA):
                w = math.exp(-(abs(a - at) / 0.95) ** 1.7)
                fr += [mix(f(t.beam_base[a * N + j]), lit[j], w) for j in range(N)]
            out.append(fr)
        return out, 60
    base = [tuple(c) for c in E.TABLE]
    ms = {n: r["ms"] for n, r in t.runs.items()}

    def runs(f, rate=1.0, gz=None, rip=1.0):
        out = {}
        for n in t.runs:
            if n in ("gaze", "beam", "wings"):
                continue
            out[n] = (frames(t, n, f), max(30, ms[n] / rate))
        out["wings"] = (t.ripple(rip, f=f), 90 / rate)
        out["beam"] = still(f)
        out["gaze"] = ([[c if max(c) < 40 else (gz or f)(c) for c in p] for p in t.runs["gaze"]["frames"]], ms["gaze"])
        return out
    t.scene("awake", "Awake", "She is wound and watching. Whatever the ball does, her eyes are on it.")
    r = runs(ASLEEP, 0.4, rip=0.4)
    r["gaze"] = ([[ASLEEP(c) for c in t.runs["gaze"]["frames"][0]]] * 11, 420)
    for n in ("shoulder-arms", "shoulder-brass", "gizzard-arms", "gizzard-copper", "key", "climb", "wound"):
        r[n] = (r[n][0][:1], 1000)
    dim = grade([(4, 6, 14), (20, 22, 44), (58, 44, 62), (120, 74, 66), (190, 120, 84), (230, 180, 140), (255, 230, 200)], 0.25, 0.62)
    h = frames(t, "heart", dim)
    r["heart"] = (h[:7] + h[6::-1], 260)
    t.scene("asleep", "Asleep", "Moonlight on cold brass. Turn the key eight times to wake her.", r, [ASLEEP(c) for c in base])
    fierce = grade([(8, 0, 8), (60, 6, 10), (150, 26, 6), (232, 74, 6), (255, 142, 20), (255, 206, 70), (255, 250, 200)], 0.25, 1.06)
    r = runs(DUSK, 1.0, fierce)
    r["beam"] = sweep(DUSK)
    r["heart"] = (frames(t, "heart", grade([(10, 0, 14), (80, 6, 30), (170, 24, 30), (240, 80, 30), (255, 160, 70), (255, 230, 160)], 0.4)), 60)
    r["wound"] = (frames(t, "wound"), ms["wound"])
    t.scene("dusk", "Dusk", "She is hunting. Shots made behind the beam score five times; stand in it and the claws close.", r, [DUSK(c) for c in base])
    fl = flight_art()
    gold = grade([(10, 10, 20), (70, 54, 34), (150, 108, 44), (228, 180, 74), (255, 226, 140), (255, 252, 232)], 0.15, 1.05)
    r = runs(FLIGHT, 2.0, grade([(4, 4, 16), (70, 40, 20), (190, 120, 30), (255, 200, 80), (255, 244, 180)], 0.6, 1.05), 1.0)
    r["heart"] = (frames(t, "heart"), 40)
    r["wings"] = (t.ripple(1.0, hot=[(226, 184, 92), (255, 236, 168)], base=[fl[E.RAMP0["brass"] + k] for k in (3, 4)]), 45)
    for n in ("shoulder-arms", "shoulder-brass", "key", "climb"):
        r[n] = (frames(t, n, gold), r[n][1])
    k = [fl[E.RAMP0[a[:-1]] + int(a[-1])] for a in BS]
    r["beam"] = ([k * BA], 1000)
    r["wound"] = (frames(t, "wound"), 80)
    t.scene("flight", "She flies", "Both wings out over a moonlit town: everything runs, and every feather scores.", r, fl)
    g = t.runs["gaze"]["frames"]
    t.event("blink", "Blink", {"gaze": ([g[1], g[0], g[1], g[2]], 95)}, "She has noticed.")
    t.event("ruffle", "Ruffle", {"wings": (t.ripple(1.0, 22, tail=1.6, hot=t.flash) + t.ripple(1.0, 14, tail=1.2, hot=t.flash), 45)}, "All seven feathers: the wing lifts.")
    hot = grade([(60, 8, 4), (190, 50, 8), (255, 130, 26), (255, 206, 96), (255, 250, 210)], 0.15, 1.1)
    hf = t.runs["heart"]["frames"]
    t.event("feed", "Feed her", {
        "heart": ([[mix(c, hot(c), 0.9 * (1 - k / 47) ** 0.7) for c in hf[(k * 2) % HB]] for k in range(48)], 50),
        "gizzard-arms": (frames(t, "gizzard-arms") * 3, 45), "gizzard-copper": (frames(t, "gizzard-copper") * 12, 45)}, "She has swallowed the ball. Listen to it go down.")


def play(t):
    """The demonstration ball, the claws, the framings."""
    t.flippers = [dict(key="left", piv=CLAW_L, len=42, rest=31, up=-28, r0=8, draw=claw),
                  dict(key="right", piv=CLAW_R, len=42, rest=149, up=208, r0=8, draw=claw),
                  dict(key="left2", piv=CLAW_E, len=36, rest=27, up=-30, r0=8, draw=claw)]
    p, now, flips = [], [0.0], []

    def at(x, y, dt=0.0):
        now[0] += dt
        p.append((x, y, now[0]))

    def fly(x, y, dt):                                                         # free under gravity from the last point to this one
        x0, y0, n = p[-1][0], p[-1][1], max(2, int(dt / 0.04))
        vy = (y - y0 - G / 2 * dt * dt) / dt
        for k in range(1, n + 1):
            q = dt * k / n
            at(x0 + (x - x0) * k / n, y0 + vy * q + G / 2 * q * q, dt / n)

    def along(pts, v):                                                         # held by a lane: it slows as it climbs, and the reverse
        y0 = pts[0][1]
        for a, b in zip(pts, pts[1:]):
            sp = math.sqrt(max(v * v / 4, v * v - 2 * G * (y0 - (a[1] + b[1]) / 2)))
            at(b[0], b[1], math.hypot((b[0] - a[0]) / ASP, b[1] - a[1]) / sp)
    G = 400.0
    cl, cr = EYES
    mid = 59.0
    at(160, 111), at(160, 111, 1.8)
    along([(160, 111), (161.5, 102)] + arc(cr, mid, 180, 516, 44) + arc(cl, mid, 2, -309, 40), 292)
    fly(139, 158, 0.17), fly(113, 257, 0.55), fly(84, 276, 0.25), fly(96, 297, 0.16), fly(82, 317, 0.18), fly(87, 347.5, 0.22)
    along([(87, 347.5), (91, 349.5), (95, 351.3), (99.3, 353)], 22)
    flips.append((now[0] - 0.02, "left2"))
    fly(241, 360, 0.42), fly(224, 457.8, 0.52), fly(66, 477, 0.50)           # off a feather, off an egg, on to the long slope
    q = [E.T(v) for v in SLOPE]
    roll = []
    for a, b in zip(q, q[1:]):
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        roll.append(((a[0] + b[0]) / 2 + 10.6 * (b[1] - a[1]) / n, ((a[1] + b[1]) / 2 - 10.6 * (b[0] - a[0]) / n) / ASP))
    roll = [v for v in roll if 479 < v[1] < 514]
    along([(66, 477)] + roll + [(114, 517.5), (123, 523.5), (133, 529), (143, 534.5)], 60)
    flips.append((now[0] - 0.02, "left"))
    fly(300, 371, 0.33)
    along([(300, 371), (299, 340), (299, 300), (299, 260), (299, 215), (298, 182), (293, 155), (286, 130), (281.5, 108)]
          + arc(cr, mid, 4, -176, 26) + [(165, 108), (171, 117), (178, 127), (183, 139), (184, 150)], 580)
    fly(207, 257, 0.55), fly(231, 280, 0.24), fly(224, 297, 0.14), fly(231, 319, 0.18), fly(221, 360, 0.24), fly(160.5, 553, 0.80)
    flips += [(now[0] - 0.06, "left"), (now[0] - 0.05, "right")]
    fly(160, 561, 0.04), at(160, 561, 0.4)
    t.ball(p)
    t.flips = flips
    print("  the ball: %.1f s, flips" % now[0], [(round(a, 2), b) for a, b in flips])
    t.view("THE EYES", 0), t.view("THE HEART", 175), t.view("THE GIZZARD", 290), t.view("THE CLAWS", 400)
    t.extra = dict(gaze=[160, EYES[0][1]])


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    t = build()
    play(t)
    idx = t.save(out)
    return t, idx


if __name__ == "__main__":
    main()
