#!/usr/bin/env python3
"""OPUS 8088, the music box (FLOPPY-FLIPPER-CLOCKWORK.md section 6): first concept painting.

    python3 docs/plans/floppy-flipper/clockwork/opus.py [--look DIR]

A PLANNING file. 320 x 600. The box is looked down into: crimson velvet and a mirror under the lid,
a rosewood sound board, the brass barrel right across the table, its steel comb, the works, velvet.

WHERE THE 160 COLOURS GO: 96 pins (one colour each: they are DATA the rules write), 12 comb teeth,
and 52 for everything else, shared hard: every wheel is fluted once a tooth, so that teeth, faces,
the mirror's rim and the governor's worm all repeat together and one run of 8 plays the lot.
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

E, K = C.E, C.K
TAU = 2 * math.pi
W, H, ASP = 320, 600, E.ASPECT

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("rose", [(20, 7, 9), (36, 12, 13), (54, 19, 17), (76, 29, 22), (102, 43, 29), (134, 63, 39), (172, 92, 56), (212, 136, 88)]),
    ("velvet", [(30, 2, 12), (52, 3, 18), (80, 5, 25), (112, 9, 33), (148, 18, 43), (188, 38, 58), (230, 86, 94)]),
    ("brass", [(28, 11, 7), (54, 27, 10), (86, 48, 15), (122, 74, 23), (160, 104, 34), (196, 138, 52), (226, 174, 80), (246, 208, 122),
               (255, 234, 172), (255, 251, 224)]),
    ("wall", [(52, 34, 34), (104, 78, 68), (158, 128, 108), (206, 180, 152), (236, 218, 190), (253, 243, 222), (255, 255, 255)]),
    ("steel", [(16, 15, 22), (40, 39, 50), (72, 74, 88), (110, 116, 132), (152, 162, 178), (198, 208, 220), (242, 248, 252)]),
    ("plum", [(24, 9, 26), (42, 18, 44), (66, 34, 66), (96, 58, 92), (134, 94, 126), (178, 142, 168)]),
    ("leaf", [(20, 32, 18), (46, 70, 34), (90, 116, 54), (152, 168, 92)]),
    ("pearl", [(150, 140, 156), (196, 204, 200), (224, 206, 216), (246, 238, 226)]),
    ("sky", [(70, 146, 142), (170, 220, 206)]),
    ("ruby", [(84, 0, 20), (176, 10, 44), (255, 80, 104)]),
]
GILT = "brass"
rc = E.rc

# ---------------------------------------------------------------- the layout --
MIRROR, MIRROR_R = (88, 93), 50.0
AXIS, BR = 284.0, 52.0                                             # the barrel's axis and radius, in lines
BX0, BX1 = 26, 294
STEP = 20.0                                                        # degrees of barrel from one row to the next
THETA = [(-3.5 + r) * STEP for r in range(8)]
ROWS = [AXIS + BR * math.sin(math.radians(a)) for a in THETA]
COLS = [50 + 20 * c for c in range(12)]
SPRING, GOV = (84, 421), (253, 411)
XL, XR = 14, 306                                                   # the case's inner faces
FL = [dict(key="left", piv=(110, 548), len=42.8, rest=30.3, up=-28, ramp="wall", rubber="velvet"),
      dict(key="right", piv=(210, 548), len=42.8, rest=149.7, up=208, ramp="wall", rubber="velvet"),
      dict(key="left", piv=(36, 196), len=43.7, rest=29.6, up=-30, ramp="wall", rubber="velvet")]


def stretch(rng, cx, cy, octaves=3, pers=0.5):
    """Smooth noise with cells cx by cy true units, over the whole master."""
    out, amp, tot = np.zeros((E.MH, E.MW), np.float32), 1.0, 0.0
    for o in range(octaves):
        gw, gh = max(2, int(320 / cx * 2 ** o) + 2), max(2, int(720 / cy * 2 ** o) + 2)
        out += np.asarray(Image.fromarray(rng.random((gh, gw)).astype(np.float32)).resize((E.MW, E.MH), Image.BICUBIC)) * amp
        tot += amp
        amp *= pers
    return out / tot


def spline(pts, n=8, closed=False):
    """A Catmull-Rom curve through true points."""
    P = [np.array(p, float) for p in pts]
    P = [P[-1]] + P + P[:2] if closed else [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for k in range(n):
            u = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)))
    if not closed:
        out.append(tuple(P[-2]))
    return out


def twin(pts, pad):
    """The master window round TRUE points."""
    return E.bwin([(x, y / ASP) for x, y in pts], pad)


# ================================================================== the canvas
class Box(C.Clock):
    """A Clock that remembers where mother-of-pearl shows, so that the pearl run can be laid at the end."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.pearl = np.zeros((E.MH, E.MW), np.float32)

    def paint(self, sl, a, c, cover=False, wall=False, over=None, pearl=False):
        super().paint(sl, a, c, cover, wall, over)
        a = np.clip(a, 0, 1)
        self.pearl[sl] = np.maximum(self.pearl[sl] * (1 - a), a) if pearl else self.pearl[sl] * (1 - a)

    def index(self, gain=0.55):
        return super().index(gain)

    # ---- marquetry: shapes let into the wood, a dark line round each, no height
    def inlay(self, sl, d, ramp, v, pearl=False, line=0.9, a=1.0, cover=False):
        if line:
            self.paint(sl, E.aa(d - line) * 0.75 * a, rc("rose", 0.0), cover=cover)
        self.paint(sl, E.aa(d) * a, rc(ramp, v), pearl=pearl, cover=cover)

    def vine(self, pts, w0=1.0, w1=0.4, ramp=GILT, v=0.6, **k):
        """A tapering stem through TRUE points."""
        P = spline(pts, 6)
        sl = twin(P, w0 + 2)
        d, s = E.pline_st(E.XM[sl], E.YM[sl], P)
        ln = max(1e-3, float(s.max()))
        self.inlay(sl, d - (w0 + (w1 - w0) * s / ln), ramp, v, **k)
        return P

    def leaf(self, p, ang, ln, wd, ramp="leaf", pearl=False, vein=True, bend=0.0, **k):
        """A pointed leaf from TRUE point p, `ang` degrees."""
        a = math.radians(ang)
        q = (p[0] + ln * math.cos(a), p[1] + ln * math.sin(a))
        sl = twin([p, q], wd + abs(bend) + 2)
        X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1]
        u, t = (X * math.cos(a) + Y * math.sin(a)) / ln, -X * math.sin(a) + Y * math.cos(a)
        t = t - bend * np.sin(np.clip(u, 0, 1) * math.pi)
        half = wd * np.sin(np.clip(u, 0, 1) ** 0.75 * math.pi)
        d = np.where((u > 0) & (u < 1), np.abs(t) - half, np.maximum(np.hypot(np.minimum(u, 0) * ln, t), 0) + np.maximum(u - 1, 0) * ln)
        self.inlay(sl, d, ramp, np.clip(0.62 - 0.38 * np.sign(t) * (np.abs(t) > 0.3), 0, 1) if vein else 0.75, pearl=pearl, **k)

    def flower(self, p, r, petals=5, turn=0.0, ramp="pearl", pearl=True, heart=("brass", 0.75), v=0.85, **k):
        """A flower at TRUE point p."""
        sl = twin([p], r + 3)
        X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1]
        q, th = np.hypot(X, Y), np.arctan2(Y, X) - turn
        lobe = np.abs(np.cos(th * petals / 2))
        d = q - r * (0.52 + 0.48 * lobe ** 0.6)
        self.inlay(sl, d, ramp, v, pearl=pearl, **k)
        if r > 3:                                                  # the cuts between the petals
            self.paint(sl, E.aa(np.abs(lobe) * q * 0.9 - 0.35) * (q < r * 0.75) * 0.6, rc("plum", 0.5))
        self.paint(sl, E.aa(q - max(0.9, r * 0.28)), rc(*heart))

    def ground(self, sl, d, rgb, edge=0.0):
        """A floor of material `rgb` (a full-size picture) wherever d < 0."""
        self.paint(sl, E.aa(d), rgb[sl])

    def rail(self, pts, r=2.2, ramp="wall", **k):
        P = [E.T(p) for p in pts]
        sl = E.bwin(pts, r + 5)
        self.metal(sl, E.sd_pline(E.XM[sl], E.YM[sl], P) - r, ramp=ramp, **k)

    def button(self, p, r=2.4, ramp=GILT, cover=False):
        """A small domed stud."""
        sl = E.bwin([p], r + 4)
        X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1] * ASP
        q = np.hypot(X, Y)
        self.paint(sl, 0.6 * np.clip(1 - (np.hypot(X - 1, Y - 1.4) - r) / 2, 0, 1), rc("black", 0), cover=cover)
        self.paint(sl, E.aa(q - r), rc(ramp, np.clip(0.55 - 0.36 * (X * 0.55 + Y * 0.83) / r + 0.4 * np.exp(-((X + r * .35) ** 2 + (Y + r * .45) ** 2) / (r * r * .12)), 0, 1)), cover=cover)


class Wheel(C.Gear):
    """A wheel fluted once a tooth between hub and rim: its face turns in the same colours as its teeth."""

    def draw(self, X, Y, teeth):
        rgb, a = super().draw(X, Y, teeth)
        x, y = X - E.T(self.c)[0], Y - E.T(self.c)[1]
        r = np.hypot(x, y)
        if self.inner:
            u = (np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N) * self.N / TAU
            u = ((u + 0.5) % 1.0 - 0.5) * TAU / self.N * r
            b = np.hypot(u, r - 46.2) - 1.5
            m = E.aa(b)[..., None]
            rgb = rgb * (1 - m) + rc("pearl", 0.95) * m
            a = np.maximum(a, m[..., 0])
        lo, hi = (self.inner, self.inner) if self.inner else (self.hub + 0.8, self.root - self.rim)
        if getattr(self, "coil", False):                              # the ratchet, and the mainspring behind its arms
            th = np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N
            uu = (th * self.N / TAU) % 1.0
            dr = np.maximum(r - (17.5 + 4.2 * uu), 14.5 - r)
            m = E.aa(r - 23.5)[..., None]
            rgb = rgb * (1 - m) + rc("brass", 0.06) * m
            q = (r / 2.5 - np.arctan2(y, x) / TAU) % 1.0
            sp = np.clip(1.25 - 2.4 * np.abs(q - 0.45), 0, 1)
            m = E.aa(r - 14.8)[..., None]
            rgb = rgb * (1 - m) + rc("steel", sp * (0.62 + 0.25 * np.cos(np.arctan2(y, x) + 2.2))) * m
            m = E.aa(dr)[..., None]
            rgb = rgb * (1 - m) + C.shade(dr, 1.0, "brass", 0.80) * m
            sq = np.maximum(np.abs(x), np.abs(y)) - 2.8
            for rad, c0, v0 in ((5.2, "brass", 0.72), (4.0, "brass", 0.30)):
                m = E.aa(r - rad)[..., None]
                rgb = rgb * (1 - m) + rc(c0, v0 - 0.05 * (x + y) / 3) * m
            m = E.aa(sq)[..., None]
            rgb = rgb * (1 - m) + rc("steel", np.clip(0.75 - 0.10 * (x + y), 0, 1)) * m
        elif hi - lo > 2:
            u = (np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N + self.sweep * (r - lo) / (hi - lo)) * self.N / TAU
            w = 0.5 + 0.5 * np.cos(TAU * u)
            m = np.clip((r - lo) / 1.0, 0, 1) * np.clip((hi - r) / 1.0, 0, 1)
            v = 0.10 + 0.52 * w ** 1.2 + 0.10 * np.cos(2 * (np.arctan2(y, x) + 0.6))
            rgb = rgb * (1 - m[..., None]) + rc(self.ramp, v) * m[..., None]
        return rgb, a


# =================================================================== materials
def materials(rng):
    X, Y = E.XM, E.YM
    n1, n2 = stretch(rng, 150, 34, 4), stretch(rng, 46, 7, 3)
    n3 = stretch(rng, 30, 1.6, 2)
    u = Y * 0.115 + 5.2 * n1 + 0.0016 * X
    fig = 0.5 + 0.5 * np.sin(TAU * u)                              # the figure: long dark tongues in the red
    v = 0.16 + 0.34 * fig ** 0.7 + 0.22 * (n2 - 0.5) + 0.22 * (n3 - 0.5)
    v -= 0.20 * np.clip((0.22 - np.abs(np.mod(u + 0.35, 1.0) - 0.5)) / 0.22, 0, 1) ** 3
    wood = rc("rose", np.clip(v, 0.02, 0.74))
    m1, m2 = stretch(rng, 14, 170, 4), stretch(rng, 1.8, 40, 2)     # the same, along the sides
    fv = 0.5 + 0.5 * np.sin(TAU * (X * 0.09 + 3.0 * m1))
    woodv = rc("rose", np.clip(0.22 + 0.30 * fv + 0.26 * (m2 - 0.5), 0.05, 0.7))

    # tufted velvet: diamonds, a gilt button at each corner, a fold along each side
    p, q = 30.0, 34.0
    a, b = (X / p + Y / q), (X / p - Y / q)
    fa, fb = np.abs(a - np.round(a)), np.abs(b - np.round(b))
    pu = np.minimum(fa, fb)                                        # 0 in a fold, .5 in the middle of a cushion
    ca, cb = a - np.floor(a) - 0.5, b - np.floor(b) - 0.5
    lit = -(ca + cb) * 0.42 * 1.0 - (ca - cb) * 0.62               # its slope toward the light
    nap = stretch(rng, 5, 5, 2) - 0.5
    puff = np.clip(0.30 + 0.40 * np.sqrt(np.clip(pu * 2, 0, 1)) * 0.5 + 0.40 * lit * (0.4 + pu) + 0.08 * nap, 0.02, 0.86)
    puff *= 0.45 + 0.55 * np.clip(pu / 0.055, 0, 1)
    tuft = rc("velvet", puff)
    # plain velvet, a damask woven into it tone on tone
    big = stretch(rng, 90, 70, 3)
    px, py = 40.0, 48.0
    j = np.floor(Y / py)
    x2 = np.mod(X - 160 + px * 0.5 * np.mod(j, 2) + px / 2, px) - px / 2
    y2 = np.mod(Y, py) - py / 2
    r2, t2 = np.hypot(x2, y2 * 0.92), np.arctan2(x2, -y2)
    palm = r2 - 15.5 * (0.45 + 0.55 * np.abs(np.cos(1.5 * t2)) ** 0.7) * (0.72 + 0.28 * np.cos(t2))
    core = r2 - 4.0
    og = np.abs(np.abs(x2) - px / 2 * (0.5 + 0.5 * np.cos(TAU * y2 / py)) * 0.98) - 0.9
    dam = np.maximum(np.maximum(E.aa(palm) * (1 - E.aa(core)), E.aa(og)), E.aa(core + 2))
    vv = 0.22 + 0.22 * (big - 0.5) + 0.05 * nap + 0.17 * dam + 0.05 * dam * np.sin(Y * 2.6)
    damask = rc("velvet", np.clip(vv, 0.03, 0.6))
    return dict(wood=wood, woodv=woodv, tuft=tuft, damask=damask, tuftc=(p, q), nap=nap)


# ================================================================== the barrel
def barrel_v(X, Yl, rng_x):
    """The brass barrel's lightness at true X and LINE Yl: a satin cylinder under one lamp."""
    s = np.clip((Yl - AXIS) / BR, -0.999, 0.999)
    th = np.degrees(np.arcsin(s))
    dif = np.clip(np.cos(np.radians(th + 32)), 0, 1)
    v = 0.07 + 0.52 * dif ** 1.5 + 0.27 * np.exp(-((th + 40) / 11.0) ** 2) + 0.17 * np.exp(-((th - 76) / 10.0) ** 2)
    v = v * (0.86 + 0.14 * np.cos((X - 120) / 175.0 * 1.35)) + rng_x * (0.25 + v) * 0.55
    return np.clip(v, 0.02, 0.97)


def level(Yl):
    """The barrel's lines, each row of pins on a level strip (so that a pin that is not there cannot be seen)."""
    for r, y in enumerate(ROWS):
        h = row_size(r)[1] + 0.6
        Yl = Yl + (y - Yl) * 0.85 * np.exp(-((Yl - y) / h) ** 4)
    return Yl


def paint_barrel(t, rng):
    lathe = (0.055 * (rng.random(E.MW) - 0.5) + 0.05 * np.sin(np.arange(E.MW) * 0.21) * np.sin(np.arange(E.MW) * 0.037)).astype(np.float32)
    lathe = np.convolve(lathe, [0.25, 0.5, 0.25], "same").astype(np.float32)
    pit = E.mwin(XL - 2, 225, XR + 2, 344)
    X, Y = E.XM[pit], E.YM[pit]
    t.paint(pit, E.aa(E.sd_box(X, Y, XL - 2, 227 * ASP, XR + 2, 342 * ASP)), rc("black", 0))
    # what light gets in beside it
    t.paint(pit, 0.8 * np.clip(1 - np.abs(Y / ASP - 229) / 2.0, 0, 1), rc("rose", 0.25))
    sl = E.mwin(BX0, AXIS - BR, BX1, AXIS + BR)
    X, Yl = E.XM[sl], E.YM[sl] / ASP
    lx = lathe[sl[1]][None]
    for c in COLS:
        lx = lx * np.where(np.abs(X - c) < 5, 0.25, 1)
    v = barrel_v(X, level(Yl), lx)
    rgb = rc("brass", v)
    red = np.exp(-(((level(Yl) - AXIS) / BR - 0.80) / 0.16) ** 2)           # the velvet, reflected in its underside
    rgb = rgb * (1 - 0.38 * red[..., None]) + rc("velvet", 0.38 + 0.3 * v) * (0.38 * red[..., None])
    t.paint(sl, np.ones(X.shape), rgb)
    for x0, s in ((BX0, 1), (BX1, -1)):                             # a turned collar at each end
        for off, w, dv in ((0.0, 1.2, -0.28), (2.2, 1.0, 0.16), (4.2, 0.8, -0.2), (7.0, 0.6, -0.16)):
            m = E.aa(np.abs(X - (x0 + s * (off + 0.6))) - w * 0.5)
            t.paint(sl, m, rc("brass", np.clip(v + dv, 0, 1)))
    for c in COLS:                                                  # each note's track: a hair line down either side
        for dx in (-7.5, 7.5):
            t.paint(sl, E.aa(np.abs(X - c - dx) - 0.25) * 0.5, rc("brass", np.clip(v - 0.16, 0, 1)))


def row_size(r):
    k = math.cos(math.radians(THETA[r]))
    return 4.2, 1.1 + 2.6 * k                                       # half width, half height in lines


def pin_mask(r, c):
    hw, hh = row_size(r)
    sl = E.wwin(COLS[c] - 7, ROWS[r] - 6, COLS[c] + 7, ROWS[r] + 6)
    X, Y = E.XW[sl], E.YW[sl] / ASP
    m = ((np.abs(X - COLS[c]) / hw) ** 2.6 + (np.abs(Y - ROWS[r]) / hh) ** 2.6) < 1
    return sl, m & (np.abs(Y - AXIS) < BR)


def pins(t, idx0):
    """Label every pin."""
    for r in range(8):
        for c in range(12):
            sl, m = pin_mask(r, c)
            t.lab[sl][m & (t.lab[sl] == 0)] = idx0 + r * 12 + c


def pin_colours(plate):
    """on, off for the 96. plate: the quantised art under them."""
    on, off = [], []
    tab = np.array(E.TABLE, np.float32)
    for r in range(8):
        for c in range(12):
            sl, m = pin_mask(r, c)
            off.append(tuple(float(q) for q in tab[plate[sl][m]].mean(0)))
            k = 0.62 + 0.38 * math.cos(math.radians(THETA[r] + 25))
            on.append((255 * min(1, k + .10), 246 * k, 206 * k ** 1.5))
    return on, off


NOTES = "CDEGAcdegaXY"                                              # twelve notes of a pentatonic scale, low to high
TUNE = ("C.G.e / g / a.G / E.g / A.c.X / d / e.E / G.a / D.d.a / e / g.A.Y / E.e / G.d.g / c / d.D / A.c / "
        "C.e.g / a / X.G / E.a.Y / A.g.X / e / g.E / C.d / D.d.a / e / d.G.Y / A / C.c.e / E.g / C.G.X / c.Y")


def tune_rows():
    out = np.zeros((32, 12), np.float32)
    for k, s in enumerate(TUNE.replace(" ", "").split("/")):
        for ch in s.split("."):
            if ch:
                out[k, NOTES.index(ch)] = 1
    return out


def pin_frames(tune):
    T = len(tune)
    return [[float(tune[(f - r) % T, c]) for r in range(8) for c in range(12)] for f in range(T)]


def comb_frames(tune, sub=3, tail=(1.0, 0.62, 0.34, 0.18, 0.08)):
    T = len(tune)
    out = np.zeros((T * sub, 12))
    for f in range(T):
        for c in range(12):
            if tune[(f - 8) % T, c]:                                # it left row 7 as this step began
                for k, v in enumerate(tail):
                    out[(f * sub + k) % (T * sub), c] = max(out[(f * sub + k) % (T * sub), c], v)
    return out.tolist()


# ==================================================================== the comb
ROOT = (373, 353)


def comb_line(x, a, b):
    """A line that slopes from a at the longest tooth to b at the shortest."""
    return a + (b - a) * (x - COLS[0]) / (COLS[-1] - COLS[0])


def ln_px(Yl, tip):
    """1 at the tip, 0 from twelve lines below it."""
    return np.clip((tip + 7 - Yl) / 5, -1, 0)


def paint_comb(t):
    sl = E.mwin(34, 334, 288, 396)
    X, Y = E.XM[sl], E.YM[sl]
    Yl = Y / ASP
    x0, x1 = COLS[0] - 10.5, COLS[-1] + 10.5
    root, plate, bar = comb_line(X, *ROOT), comb_line(X, 379, 359), comb_line(X, 389, 369)
    cs = (ROOT[1] - ROOT[0]) / (COLS[-1] - COLS[0]) * ASP
    cs = 1 / math.hypot(1, cs)
    whole = np.maximum(np.maximum(x0 - X, X - x1), np.maximum((340 - Yl) * ASP, (Yl - bar) * ASP * cs))
    t.paint(sl, 0.65 * np.clip(1 - np.maximum(whole - 1, 0) / 6, 0, 1) * (whole > -1), rc("black", 0))
    d_pl = np.maximum(np.maximum(x0 - X, X - x1), np.maximum((root - 3 - Yl) * ASP * cs, (Yl - bar) * ASP * cs))
    t.paint(sl, E.aa(d_pl - 0.8), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d_pl), C.shade(d_pl, 1.4, "steel", 0.44 + 0.10 * np.cos((X - Y) / 16.0) + 0.05 * np.sin(X * 3.0)), cover=True)
    back = np.maximum(np.maximum(x0 - X, X - x1), np.maximum((341 - Yl) * ASP, (Yl - root) * ASP * cs))
    t.paint(sl, E.aa(back), rc("steel", 0.0) * 0.6, cover=True)
    k = np.arange(12)
    for i in k:                                                     # the teeth, each with its own light
        c = COLS[i]
        w = 7.6
        tip = 338.5
        r = comb_line(np.float32(c), *ROOT)
        d = np.maximum(np.abs(X - c) - (w - 1.9 * np.clip((tip + 9 - Yl) / 9, 0, 1) ** 1.5), np.maximum((tip - Yl) * ASP, (Yl - root) * ASP))
        u = (X - c) / w                                             # -1 its left edge, 1 its right
        ln = (Yl - tip) / (r - tip)                                 # 0 at the tip
        v = 0.50 - 0.30 * u + 0.16 * np.cos((ln * 2.2 + u * 0.5 - 0.35) * 3.1) - 0.24 * np.clip(ln - 0.72, 0, 1)
        lens = np.clip((ln_px(Yl, tip) + 1), 0, 1)
        v = v * (1 - lens) + (0.80 - 0.10 * u) * lens                # the polished tip
        v = np.where(np.abs(u + 0.82) < 0.14, 0.97, v)
        v = np.where(u > 0.78, 0.10, v)
        t.paint(sl, E.aa(np.maximum(d - 1.0, (Yl - root - 1) * ASP)), rc("black", 0), cover=True)
        t.paint(sl, E.aa(d), rc("steel", v), cover=True)
        t.paint(sl, E.aa(np.maximum(d, (Yl - tip - 1.2) * ASP)), rc("steel", 1.0), cover=True)
    # the brass bar that holds it down, and its screws
    d_b = np.maximum(np.maximum(x0 + 2.5 - X, X - x1 + 2.5), np.maximum((plate - Yl) * ASP * cs, (Yl - bar + 1.4) * ASP * cs))
    t.paint(sl, E.aa(d_b - 0.9), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d_b), C.shade(d_b, 1.6, "brass", 0.56 + 0.10 * np.sin(X * 2.2) * 0.5 + 0.10 * np.cos(X / 23)), cover=True)
    for i in range(0, 12, 1):
        x = COLS[i]
        if i % 2 == 0 or i == 11:
            t.screw((x, comb_line(x, 384, 364)), 2.9, "steel", 0.4 + i, cover=True)


def comb_labels(t, i0):
    """What flashes on a tooth: its polished tip, and a streak down it."""
    for i, c in enumerate(COLS):
        r = comb_line(c, *ROOT)
        sl = E.wwin(c - 9, 338, c + 9, r + 2)
        X, Yl = E.XW[sl], E.YW[sl] / ASP
        ln = (Yl - 341) / (r - 341)
        hw = 5.6 - 1.4 * np.clip((349 - Yl) / 9, 0, 1)
        m = ((np.abs(X - c + 0.4) / (hw - 0.4)) ** 3 + (np.abs(Yl - 345) / 5.0) ** 3) < 1
        m |= (np.abs(X - c + 1.2) < 2.4 * np.clip(1.1 - ln, 0, 1)) & (Yl >= 347) & (ln < 0.97)
        t.lab[sl][m] = i0 + i


# ==================================================================== the swan
def swan_layer(cx, cy, tilt=0.0, s=1.0, still=None):
    """fn(X, Y) -> (rgb, alpha) of a white enamel swan, afloat at true (cx, cy), looking right. still: where
    the marks on her wing and side are drawn from; they do not follow her few pixels of drift, so they cost no
    colours of the run and stay as crisp as ordinary art."""
    neck = spline([(11, 4), (20, -3), (21.5, -12), (15, -19), (10.5, -27), (14, -34.5), (20, -35.5)], 7)

    def fn(X, Y):
        sx, sy = X - (still or (cx, cy))[0], Y - (still or (cx, cy))[1]
        x, y = (X - cx) / s, (Y - cy) / s
        ca, sa = math.cos(tilt), math.sin(tilt)
        x, y = x * ca + y * sa, -x * sa + y * ca
        # the hull: breast right, tail up at the left, cut off at the water
        body = E.sd_ell(x, y, (-2.0, 3.5), 20.5, 9.5)
        tail = E.sd_poly(x, y, [(-17, -2), (-31, -12), (-27, -1), (-20, 8)]) - 0.6
        d_b = np.maximum(np.minimum(body, tail), y - 9.5)
        nd, ns = E.pline_st(x, y, neck)
        d_n = nd - (4.6 - 2.5 * np.clip(ns / 40.0, 0, 1))
        d_h = E.sd_ell(x, y, (19.6, -35.0), 4.6, 3.5)
        d_n = np.minimum(d_n, d_h)
        beak = E.sd_poly(x, y, [(22.5, -37.0), (31.0, -31.6), (30.0, -30.2), (22.8, -32.4)]) - 0.3
        # the wing, raised: three rows of feathers fanned from the shoulder
        wx, wy = x - 9.0, y - 4.0
        wr, wt = np.hypot(wx, wy), np.degrees(np.arctan2(-wy, -wx))   # 0 to the left, 90 up
        reach = 33.0 - 10.0 * np.clip((wt - 22) / 60.0, -0.4, 1.2) ** 2 - 3.0 * np.abs(np.sin(np.radians(wt * 6.0))) * 1.0
        d_w = np.maximum(wr - reach, np.maximum((-6 - wt), (wt - 82)) * np.maximum(wr, 4) * 0.0175)
        out = np.zeros(X.shape + (3,), np.float32)
        al = np.zeros(X.shape, np.float32)

        def lay(d, rgb, line=0.9, ink=0.0):
            nonlocal out, al
            e = E.aa(d - line)[..., None] * ink
            out = out * (1 - e) + rc("plum", 0.35) * e
            al = np.maximum(al, e[..., 0])
            a = E.aa(d)[..., None]
            out = out * (1 - a) + rgb * a
            al = np.maximum(al, a[..., 0])

        white = lambda v: rc("swan_", v)                             # noqa: E731
        lay(d_b, white(0.84 - 0.060 * (sy + 1) - 0.010 * sx))
        lay(d_n, white(np.clip(0.93 - 0.11 * (nd * np.sign(x - np.interp(ns, [0, 20, 40], [15, 18, 14]))), 0.3, 1)))
        qr, qt = np.hypot(sx - 9.0, sy - 4.0), np.degrees(np.arctan2(4.0 - sy, 9.0 - sx))
        tip = 1.6 * np.abs(np.sin(np.radians(qt * 7.0)))              # rows of feathers, each with a scalloped edge
        v = 1.0 - 0.30 * np.clip((18 - qt) / 30, 0, 1)
        for rad in (10.0, 16.5, 23.0):
            v = v - 0.62 * np.exp(-((qr - rad + tip) / 0.75) ** 2) - 0.16 * np.clip(1 - np.abs(qr - rad + tip - 2.0) / 2.0, 0, 1)
        v = v - 0.45 * (np.abs(np.sin(np.radians(qt * 7.0))) < 0.16) * (qr > 16.5)
        lay(d_w, white(np.clip(v, 0, 1)))
        lay(beak - 0.6, rc("brass", 0.50 + 0.0 * x), 0.7)
        lay(np.hypot(x - 21.6, y + 36.0) - 1.3, rc("black", 0) + 0 * x[..., None], 0, 0)
        crown = np.maximum(E.sd_ell(x, y, (18.6, -39.4), 3.4, 2.0), 0 * x - 9)
        lay(crown, rc("brass", 0.8 - 0.1 * (x - 18)), 0.5)
        return out, al
    return fn


def swan_anim(mirror_c, image=False):
    F = 16
    C_ = E.T(mirror_c)

    def fn(X, Y, k):
        a = TAU * k / F
        cx, cy = C_[0] - 1 + 4.2 * math.cos(a), C_[1] + 9 + 2.2 * math.sin(a)
        tilt = 0.045 * math.sin(a + 0.6)
        water = cy + 9.5
        up = swan_layer(cx, cy, tilt, still=(C_[0] - 1, C_[1] + 9))
        if not image:
            rgb, al = up(X, Y)
            return rgb, al * (Y <= water + 0.3)
        d = Y - water                                               # upside down, squashed, a little broken
        rgb, al = up(X + 1.0 * np.sin(Y * 0.9 + 2 * a) * np.clip(d / 12, 0, 1), water - d * 1.35)
        flat = np.broadcast_to(rc("plum", 0.80), rgb.shape)
        return flat, al * (d > 0.6) * np.clip(1.0 - np.maximum(d - 14, 0) / 30.0, 0, 1)
    return fn, F


# ===================================================================== lettering
def serif(t, x, yl, s, h, ramp, v, pearl=False, line=1.0, gap=0.16, cover=False):
    """OPUS 8088 in a fat-faced Victorian serif: thick and thin strokes. x, yl: left, top line; h true units tall."""
    y = yl * ASP
    for ch in s:
        if ch == " ":
            x += h * 0.4
            continue
        w = h * {"O": .82, "P": .72, "U": .84, "S": .62, "8": .66, "0": .68}[ch]
        sl = E.mwin(x - 4, (y - 4) / ASP, x + w + 4, (y + h + 4) / ASP)
        X, Y = (E.XM[sl] - x) / h, (E.YM[sl] - y) / h
        ww = w / h
        tk, tn, sf = 0.115, 0.032, 0.035
        box = lambda x0, y0, x1, y1: E.sd_box(X, Y, x0, y0, x1, y1)     # noqa: E731

        def ring(cx, cy, a, b, ia, ib, X=X, Y=Y):
            return np.maximum(E.sd_ell(X, Y, (cx, cy), a, b), -E.sd_ell(X, Y, (cx, cy), ia, ib))
        if ch in "O0":
            d = ring(ww / 2, 0.5, ww / 2, 0.515, ww / 2 - 0.20, 0.465)
        elif ch == "P":
            d = np.minimum(box(0.10, 0, 0.31, 1), np.minimum(box(0, 0, 0.42, 2 * sf), box(0, 1 - 2 * sf, 0.42, 1)))
            d = np.minimum(d, np.maximum(ring(0.34, 0.27, ww - 0.34, 0.27, ww - 0.34 - 0.18, 0.215), 0.31 - X))
        elif ch == "U":
            d = np.minimum(box(0.08, 0, 0.28, 0.66), np.minimum(box(0, 0, 0.36, 2 * sf), box(ww - 0.27, 0, ww, 2 * sf)))
            d = np.minimum(d, box(ww - 0.165, 0, ww - 0.10, 0.66))
            cxu = (0.08 + ww - 0.10) / 2
            bowl = np.maximum(E.sd_ell(X, Y, (cxu, 0.64), cxu - 0.08, 0.375), -E.sd_ell(X, Y, (cxu + 0.065, 0.64), cxu - 0.215, 0.31))
            d = np.minimum(d, np.maximum(bowl, 0.64 - Y))
        elif ch == "S":
            p = spline([(ww - .07, .24), (ww - .16, .06), (ww / 2, .035), (.13, .15), (.15, .33), (ww / 2, .50), (ww - .13, .67), (ww - .12, .86),
                        (ww / 2, .965), (.15, .94), (.06, .76)], 6)
            dd, ss = E.pline_st(X, Y, p)
            q = ss / float(ss.max())
            d = dd - (tn + 0.075 * np.exp(-((q - 0.5) / 0.22) ** 2) + 0.03 * np.exp(-((q - 0.0) / 0.06) ** 2) + 0.03 * np.exp(-((q - 1.0) / 0.06) ** 2))
        else:                                                        # 8
            d = np.minimum(ring(ww / 2, 0.255, ww / 2 - .05, 0.265, ww / 2 - .20, 0.205), ring(ww / 2, 0.725, ww / 2, 0.285, ww / 2 - .175, 0.225))
        t.inlay(sl, d * h, ramp, v, pearl=pearl, line=line, cover=cover)
        x += w + gap * h
    return x


# ==================================================================== the bees
BELLS = [(177 + 23.0 * k, 121, 10.8 - 0.55 * k) for k in range(6)]


def paint_bees(t):
    """Six enamelled bees on a rosewood rail. Their bodies stand still; the wings and the mallets are the run."""
    top, bot = 86 * ASP, 107 * ASP
    sl = E.mwin(156, 82, 306, 122)
    X, Y = E.XM[sl], E.YM[sl]
    i = np.clip(np.round((X - 177) / 23.0), 0, 5)
    dx = X - 177 - 23 * i
    d = np.maximum(np.maximum(E.sd_box(X, Y, 163, top - 8, 305.5, bot - 6) - 3, -99), -99)
    d = np.minimum(d, np.maximum(np.hypot(dx, (Y - bot + 12) * 0.9) - 11.2, top - Y))    # a scallop over each bell
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(d - 1, 0) / 5, 0, 1), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d - 0.8), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d), rc("brass", 0.70), cover=True)
    t.paint(sl, E.aa(d + 1.3), rc("rose", 0.05), cover=True)
    for x, yl, r in BELLS:
        y = 97 * ASP
        sb = E.mwin(x - 11, 86, x + 11, 122)
        X, Y = E.XM[sb] - x, E.YM[sb] - y
        t.paint(sb, E.aa(np.hypot(X, Y + 6.2) - 2.5), rc("brass", 0.38 - 0.05 * X), cover=True)              # head
        for sx in (-1, 1):
            t.paint(sb, E.aa(E.sd_seg(X, Y, (sx * 0.8, -8), (sx * 3.0, -11)) - 0.35), rc("brass", 0.7), cover=True)
        body = E.sd_ell(X, Y, (0, 1.2), 3.7, 6.0)
        band = np.mod(Y + 0.2, 3.7) < 1.5
        lit = np.clip(0.80 - 0.07 * X - 0.02 * Y, 0, 1)
        t.paint(sb, E.aa(body - 0.7), rc("black", 0), cover=True)
        t.paint(sb, E.aa(body), np.where(band[..., None], rc("rose", 0.02), rc("brass", lit)), cover=True)


def label_bees(t):
    """Six colours: wings up, wings down; mallets up and down for the odd bees and the even; and a glint on the bell."""
    n = 8
    dark, wing = (30, 11, 13), (198, 232, 222)
    mal, bell, hot = (250, 226, 160), tuple(255 * float(v) for v in rc("brass", 0.80)), (255, 255, 246)
    fr = []
    for k in range(n):
        up = k % 2 == 0
        a = [0, 0, .5, 1, 1, .5, 0, 0][k]                              # the even bees strike in the first half
        hit = [0, 0, 0, 1, .55, .25, .1, 0][k]
        hit2 = [.55, .25, .1, 0, 0, 0, 0, 1][k]
        fr.append([K.lerp(dark, wing, 1.0 if up else 0.30), K.lerp(dark, wing, 0.30 if up else 1.0),
                   K.lerp(dark, mal, 1 - a), K.lerp(dark, mal, a), K.lerp(bell, hot, hit), K.lerp(bell, hot, hit2)])
    i0 = t.run("bees", 6, fr, 95)
    for j, (x, yl, r) in enumerate(BELLS):
        sl = E.wwin(x - 12, 86, x + 12, 126)
        X, Y = E.XW[sl] - x, E.YW[sl] - 97 * ASP
        bo = E.sd_ell(X, Y, (0, 1.2), 3.7, 6.0) < 0.5
        for sx in (-1, 1):
            u = E.sd_seg(X, Y, (sx * 3.4, -1.6), (sx * 8.4, -6.2)) - 1.7
            w = E.sd_seg(X, Y, (sx * 3.6, -0.4), (sx * 9.0, 2.2)) - 1.7
            t.lab[sl][(u < 0) & ~bo] = i0
            t.lab[sl][(w < 0) & (u > 0.4) & ~bo] = i0 + 1
        ty = yl * ASP - r - 97 * ASP
        a = j % 2
        upm = E.sd_ell(X, Y, (0, 9.4), 2.6, 1.5) < 0
        dnm = E.sd_ell(X, Y, (0, 13.0), 2.6, 1.5) < 0
        t.lab[sl][upm] = i0 + (3 if a else 2)
        t.lab[sl][dnm & ~upm] = i0 + (2 if a else 3)
        qx, qy = X, Y - (yl - 97) * ASP
        g = (np.hypot(qx + r * .34, qy + r * .42) < r * 0.27) | ((np.abs(np.hypot(qx, qy) - r * 0.80) < 0.7) & (qx + qy < 2))
        t.lab[sl][g] = i0 + 4 + a


# =============================================================== the whole box
def pearl_colours(n=8):
    st = [(250, 240, 226), (252, 214, 216), (224, 190, 226), (186, 194, 232), (178, 222, 222), (204, 236, 204), (244, 240, 206)]
    st = st + [st[0]]
    return [[K.grad(st, ((k + f / 2) / n) % 1.0) for k in range(n)] for f in range(2 * n)]


def lay_pearl(t, i0, n, rng):
    X, Y = E.XW, E.YW
    f = (X * 0.030 + Y * 0.041 + 1.2 * np.sin(X * 0.11 + Y * 0.05) + 0.7 * np.sin(Y * 0.17 - X * 0.07)) * 1.0
    f = f + 0.45 * (rng.random(X.shape) - 0.5)
    m = (E.reduce2(t.pearl[..., None])[..., 0] > 0.5) & (t.lab == 0)
    t.lab[m] = i0 + np.floor((f / 3.0 % 1.0) * n).astype(int)[m] % n


def case_field(X, Y, r=34.0):
    """Distance (true) inside the case's opening: negative where the ball can be."""
    return E.sd_box(X, Y, XL + r, 14 * ASP + r, XR - r, 900) - r


def build():
    rng = np.random.default_rng(8088)
    E.R.pop("swan_", None)
    t = Box("opus", H, RAMPS, led=[(34, 5, 14), (255, 222, 156)])
    t.title = "OPUS 8088"
    E.R["swan_"] = np.array([(88, 66, 92), (138, 122, 148), (188, 184, 202), (226, 228, 238), (250, 250, 252), (255, 255, 255)], np.float32) / 255
    X, Y = E.XM, E.YM
    M = materials(rng)
    F = E.FULL

    # ---------------------------------------------------------------- 1. the floors
    t.rgb[:] = M["tuft"]
    p, q = M["tuftc"]
    for i in range(-2, 24):
        for j in range(-14, 14):
            a, b = i, j
            x, y = p * (a + b) / 2, q * (a - b) / 2
            if 0 < x < 320 and 0 < y < 190:
                t.button((x, y / ASP), 1.7)
    board = 146 * ASP - Y + 5.0 * np.cos(X / 146 * TAU + 0.35) * 1.2  # the sound board's top edge, a slow curve
    t.paint(F, 0.6 * np.clip(1 - np.maximum(board, 0) / 6, 0, 1) * (board > 0), rc("black", 0))
    t.paint(F, E.aa(board), M["wood"])
    t.paint(F, E.aa(np.abs(board + 1.2) - 1.0), rc("brass", 0.72))
    t.paint(F, E.aa(np.abs(board + 3.2) - 0.7), rc("rose", 0.0))
    t.paint(F, E.aa(np.abs(board + 6.0) - 0.8), rc("pearl", 0.8), pearl=True)
    t.paint(F, E.aa(np.abs(board + 7.8) - 0.5), rc("rose", 0.0))
    low = 446 * ASP - Y                                              # and the lower velvet begins
    t.paint(F, E.aa(low), M["damask"])
    t.paint(F, 0.55 * np.clip(1 - np.maximum(-low, 0) / 9, 0, 1) * (low < 0), rc("black", 0))
    t.paint(F, E.aa(np.abs(low) - 1.4), rc("brass", 0.62))
    t.paint(F, E.aa(np.abs(low + 0.9) - 0.4), rc("brass", 0.95))
    # light falls from the upper left, and the corners are deep in the box
    vig = 0.80 + 0.26 * np.exp(-((X - 110) / 190) ** 2 - ((np.mod(Y, 720) - 300) / 330) ** 2)
    pool = np.exp(-((X - 160) / 105) ** 2 - ((Y - 668) / 60) ** 2) * (low < -4)
    t.rgb *= (vig + 0.42 * pool)[..., None]

    # ---------------------------------------------------------------- 2. the barrel in its pit
    paint_barrel(t, rng)
    for r in range(8):                                               # a drilled place for every pin: its lower lip, very faint
        hw, hh = row_size(r)
        for c in COLS:
            sl = E.mwin(c - 7, ROWS[r] - 6, c + 7, ROWS[r] + 7)
            Xs, Yl = E.XM[sl], E.YM[sl] / ASP
            e = (np.abs(Xs - c - 0.8) / hw) ** 2.6 + (np.abs(Yl - ROWS[r] - 1.0) / hh) ** 2.6
            v = barrel_v(Xs, level(Yl), 0)
            own = (np.abs(Xs - c) / hw) ** 2.6 + (np.abs(Yl - ROWS[r]) / hh) ** 2.6
            t.paint(sl, np.clip((1.12 - e) * 4, 0, 1) * (own > 1) * 0.8, rc("brass", np.clip(v - 0.11, 0, 1)))

    # ---------------------------------------------------------------- 3. moving things, queued
    F6 = 6
    mir = Wheel(MIRROR, 42, 2.7, way=1, inner=MIRROR_R, face="flat", top=0.66)
    P1 = C.Gear.drive(mir, 12, 60)
    P1.__class__ = Wheel
    R1 = C.Gear.drive(P1, 26, 47)
    R1.__class__ = Wheel
    SB = Wheel(SPRING, 24, 2.86, way=-1, top=0.62, hub=22.0, rim=4)
    G1 = C.Gear.drive(SB, 12, -16)
    G2 = C.Gear.drive(G1, 24, 7)
    G4 = Wheel((284, 499), 12, 2.7, way=1)
    G5 = C.Gear.drive(G4, 16, 98)
    for g in (G1, G2, G5):
        g.__class__ = Wheel
    SB.coil = True
    t.parts = dict(R1=R1.c, P1=P1.c, G1=G1.c, G2=G2.c)
    under_lid(t, M, P1)
    t.shadow(P1.c, P1.tip, 0.5)
    bird(t)
    sound_board(t, M, R1)
    bedplate(t, M, [SB, G1, G2])
    for g in (mir, P1, R1, SB, G1, G2, G4, G5):
        if g in (SB, G1, G2):
            t.shadow(g.c, g.tip, 0.5)
        t.animate("train", g.win(), lambda X, Y, k, g=g: g.draw(X, Y, k / F6), F6, 8, 50)
    swan, SF = swan_anim(MIRROR)
    glass = np.hypot(E.XW - MIRROR[0], E.YW - MIRROR[1] * ASP) < 42.5
    t.animate("swan", E.bwin([MIRROR], MIRROR_R - 4), swan, SF, 15, 100, free=glass & (E.YW < (MIRROR[1] * ASP + 20.5)))
    head = E.bwin([(MIRROR[0] + 21, MIRROR[1] - 21)], 15)
    for _ in range(1):                                               # weight: the head is small, and it is what one looks at
        t.animate("swan", head, swan, SF, 15, 100, free=glass)
    t.animate("image", E.bwin([MIRROR], MIRROR_R - 4), swan_anim(MIRROR, True)[0], SF, 4, 100, free=glass)

    def cable(X, Y, k):                                              # the rings round the barrel, and its end wheels
        Yl = Y / ASP
        s = np.clip((Yl - AXIS) / BR, -0.9999, 0.9999)
        th = np.degrees(np.arcsin(s))
        v = barrel_v(X, Yl, 0)
        i = np.round((X - 40) / 20)
        dx = X - (40 + 20 * i)
        u = (2 * th / STEP - k / F6 + dx * 0.20) % 1.0
        ring = (np.abs(dx) < 2.2) & (i >= 0) & (i <= 12)
        w = 0.5 + 0.5 * np.cos(TAU * u)
        rv = np.where(np.abs(dx) > 1.6, v * 0.45, v * (0.34 + 0.95 * w) + 0.16 * w)
        end = (X < BX0 - 1.0) | (X > BX1 + 1.0)
        ue = (th / STEP - k / F6) % 1.0
        we = np.clip((0.30 - np.abs(ue - 0.5)) / 0.08, 0, 1)
        ev = 0.04 + we * (0.12 + 0.95 * v) + 0.25 * we * (ue < 0.32)
        val = np.where(end, ev, rv)
        a = ((ring & (X > BX0) & (X < BX1)) | (end & (X > XL + 0.5) & (X < XR - 0.5))) & (np.abs(Yl - AXIS) < BR)
        return rc("brass", np.clip(val, 0, 1)), a.astype(np.float32)
    t.animate("sheen", E.mwin(XL, AXIS - BR, XR, AXIS + BR), cable, F6, 8, 30)

    works_inlay(t)
    paint_comb(t)
    fan(t)
    embroidery(t)
    lower(t, M)
    shoulder_floor(t, M, (G4, G5))
    paint_bees(t)
    case(t, M)
    t.flippers = FL
    ormolu(t)
    t.wood = M["wood"]
    walls(t)
    t.flush_walls()
    plaque(t)
    key(t)
    click(t)
    bellows_dress(t)

    # ---------------------------------------------------------------- 4. runs
    displays(t)
    on, off = pin_colours(t.index())
    tune = tune_rows()
    i_pins = t.lamprun("pins", 96, on, off, pin_frames(tune), 180)
    pins(t, i_pins)
    con = [(255, 240, 196)] * 12
    coff = [tuple(255 * float(v) for v in rc("steel", 0.80))] * 12
    i_comb = t.lamprun("comb", 12, con, coff, comb_frames(tune), 60)
    comb_labels(t, i_comb)
    label_bees(t)
    label_bellows(t, t.runs["bees"]["start"])
    for k, c in zip(range(-2, 3), (1, 4, 6, 8, 10)):                   # the lyre's strings sound with five of the teeth
        for yl in range(544, 568):
            x = int(160 + 2.8 * k * (1 - 0.14 * (yl - 544) / 24.0))
            if t.lab[yl, x] == 0:
                t.lab[yl, x] = i_comb + c
    t.compile()
    i_p = t.run("pearl", 6, pearl_colours(6), 190)
    lay_pearl(t, i_p, 6, np.random.default_rng(5))
    moods(t, tune, on, off, con, coff)
    ball(t)
    t.extra = dict(barrel=[BX0, int(AXIS - BR), BX1, int(AXIS + BR)], rows=[round(v, 1) for v in ROWS], cols=COLS)
    for name, top in (("LID", 14), ("BARREL", 190), ("WORKS", 330), ("FLIPPERS", 400)):
        t.view(name, top)
    return t




def under_lid(t, M, P1):
    # the mirror: silvered glass, a gilt rim that is a wheel
    sl = E.bwin([MIRROR], 66)
    X, Y = E.XM[sl], E.YM[sl]
    c = E.T(MIRROR)
    q = np.hypot(X - c[0], Y - c[1])
    t.paint(sl, 0.75 * np.clip(1 - (np.hypot(X - c[0] - 3, Y - c[1] - 4) - 58) / 7, 0, 1), rc("black", 0))
    a = (X - c[0]) * 0.55 + (Y - c[1]) * 0.83
    v = 0.30 - 0.0045 * a + 0.24 * np.exp(-((a + 36) / 6) ** 2) + 0.14 * np.exp(-((a + 24) / 2.6) ** 2)
    k = np.clip((v - 0.46) / 0.14, 0, 1)[..., None]
    glass = rc("plum", v + 0.06) * (1 - k) + rc("steel", np.minimum(v + 0.08, 0.60)) * k
    t.paint(sl, E.aa(q - MIRROR_R - 1), glass)
    for r, k in ((MIRROR_R - 7.0, 0.9),):       # cut lines near its edge
        t.paint(sl, E.aa(np.abs(q - r) - 0.4) * k, rc("pearl", 0.4))
    t.paint(sl, E.aa(np.abs(q - 46.2) - 2.6), rc("rose", 0.04))         # the groove the pearl beads go round in
    th = np.arctan2(Y - c[1], X - c[0])
    t.paint(sl, 0.55 * np.clip(1 - (MIRROR_R + 0.5 - q) / 4, 0, 1) * (q < MIRROR_R + 1) * (0.5 + 0.5 * np.cos(th - 4.1)), rc("black", 0))

    # the shelf the bells stand on
    sl = E.mwin(160, 88, 306, 132)
    X, Y = E.XM[sl], E.YM[sl]
    for x, yl, r in BELLS:
        cb = (x, yl * ASP)
        qx, qy = X - cb[0], Y - cb[1]
        q = np.hypot(qx, qy)
        t.paint(sl, 0.7 * np.clip(1 - (np.hypot(qx - 2.4, qy - 3.4) - r) / 4, 0, 1), rc("black", 0))
        t.paint(sl, E.aa(q - r - 0.8), rc("black", 0), cover=True)
        lit = np.clip(0.56 - 0.50 * (qx * 0.55 + qy * 0.83) / r - 0.12 * (q / r) ** 3, 0, 1)
        lit += 0.55 * np.exp(-((qx + r * .36) ** 2 + (qy + r * .46) ** 2) / (r * r * .07))
        lit -= 0.24 * (np.abs(q - r * 0.80) < 0.5)
        lit += 0.18 * np.exp(-((q - r * 0.90) / 0.8) ** 2) * (qx + qy > 0)
        t.paint(sl, E.aa(q - r), rc("brass", lit), cover=True)
        t.paint(sl, E.aa(q - 2.0), rc("steel", 0.75 - 0.2 * (qx + qy)), cover=True)


def tracery(X, Y, c, r):
    """The rose: > 0 in the wood, < 0 where it is cut right through."""
    x, y = X - c[0], Y - c[1]
    q, th = np.hypot(x, y), np.arctan2(y, x)
    n = 8
    a = (th * n / TAU + 0.5) % 1.0 - 0.5                               # eight petals
    s = a * TAU / n * q
    petal = np.hypot((q - r * 0.63) / 1.55, s) - r * 0.195
    b = ((th * n / TAU) % 1.0 - 0.5) * TAU / n * q
    drop = np.hypot((q - r * 0.86), b) - r * 0.085
    eye = np.hypot((q - r * 0.36) / 1.3, b) - r * 0.055
    return np.minimum(np.minimum(petal, drop), eye)


def sound_board(t, M, R1):
    c = E.T(R1.c)
    r = 35.0
    sl = E.bwin([R1.c], r + 14)
    X, Y = E.XM[sl], E.YM[sl]
    q = np.hypot(X - c[0], Y - c[1])
    t.paint(sl, E.aa(q - r), rc("black", 0.0))                         # the hole, and the wheel that turns down there
    d = np.maximum(-tracery(X, Y, c, r), q - r - 6.5)
    lift = E.aa(d)
    sh = C.shade(d, 0.9, "rose", 0.70 + 0.07 * np.sin(Y * 0.9 + 1.4 * np.sin(X * 0.13)), lo=0.0, hi=1.0)
    t.paint(sl, lift * E.aa(q - r - 6.5), sh, cover=True)
    ring = np.abs(q - r - 3.2) - 1.7
    t.paint(sl, E.aa(ring - 0.8), rc("rose", 0), cover=True)
    t.paint(sl, E.aa(ring), rc("pearl", 0.9), cover=False, pearl=True)
    th = np.arctan2(Y - c[1], X - c[0])
    beads = np.abs((th * 32 / TAU) % 1.0 - 0.5) * TAU / 32 * q
    t.paint(sl, E.aa(beads - 0.5) * E.aa(ring), rc("rose", 0.1))
    t.paint(sl, E.aa(np.abs(q - r - 6.5) - 0.8), rc("brass", 0.8))
    t.paint(sl, E.aa(np.abs(q - r - 0.4) - 0.7), rc("brass", 0.65), cover=True)
    t.jewel(R1.c, 3.4, cover=True)

    # marquetry: a spray either side, a cartouche for the name
    cx, cy = 253.0, 186 * ASP
    for k in range(2):
        s = 1 if k else -1
        for up in (-1, 1):
            P = t.vine([(cx + s * 4, cy + up * 26), (cx + s * 20, cy + up * 30), (cx + s * 36, cy + up * 26), (cx + s * 43, cy + up * 15),
                        (cx + s * 36, cy + up * 11), (cx + s * 33, cy + up * 18)], 1.2, 0.6, "brass", 0.62)
            t.leaf((cx + s * 15, cy + up * 29.5), 90 - s * up * -30 if up > 0 else -90 + s * 30, 9, 2.6)
            t.leaf((cx + s * 27, cy + up * 29.5), (60 if s > 0 else 120) * up, 9, 2.6)
            t.leaf((cx + s * 40, cy + up * 22), (20 if s > 0 else 160) * up, 8, 2.4)
    t.flower((cx, cy - 28), 5.2, 5, 0.3)
    t.flower((cx, cy + 28), 5.2, 5, -0.3)
    for s in (-1, 1):
        t.flower((cx + s * 33.5, cy - 17), 3.0, 5, 0.2, ramp="velvet", pearl=False, v=0.85)
        t.flower((cx + s * 33.5, cy + 17), 3.0, 5, 0.2, ramp="velvet", pearl=False, v=0.85)
    serif(t, 253 - 29, 186 - 17, "OPUS", 17.5, "pearl", 0.95, pearl=True, gap=0.13)
    serif(t, 253 - 27, 186 + 1.5, "8088", 17.5, "brass", 0.86, gap=0.17)


def bedplate(t, M, gears):
    sl = E.mwin(XL, 214, XR, 232)
    Y, X = E.YM[sl] / ASP, E.XM[sl]
    for y, w, r, v in ((222.6, 1.3, "brass", 0.62), (222.2, 0.3, "brass", 0.95), (225.4, 0.8, "rose", 0.0)):
        t.paint(sl, E.aa((np.abs(Y - y) - w) * ASP), rc(r, v))
    # rosewood between the comb and the velvet, a well for the train
    sl = E.mwin(XL, 340, XR, 448)
    X, Y = E.XM[sl], E.YM[sl]
    t.paint(sl, E.aa(342 * ASP - Y) * E.aa(Y - 445 * ASP) * 1.0, M["wood"][sl] * 0.95)
    d = np.full(X.shape, 1e3, np.float32)
    for g in gears[1:]:
        d = np.minimum(d, E.sd_circle(X, Y, E.T(g.c), g.tip + 3.2))
    line = E.sd_pline(X, Y, [E.T(g.c) for g in gears]) - 11
    d = np.minimum(d, line)
    t.paint(sl, E.aa(d - 3.2), rc("brass", 0.55))
    t.paint(sl, E.aa(np.abs(d - 3.0) - 0.4), rc("brass", 0.92))
    t.paint(sl, E.aa(d - 0.6), rc("black", 0))
    t.paint(sl, E.aa(d), rc("velvet", np.clip(0.02 + 0.10 * np.clip(-d / 9, 0, 1), 0, 1)))


def works_inlay(t):
    spray(t, 293, 528, -1, 1.0, -1)
    spray(t, 27, 517, -1, 0.92, 1)


def fan(t):
    """The governor: four vanes in a gilt cup, on a worm that the last wheel drives."""
    c = E.T(GOV)
    g2 = t.parts["G2"]
    sl = E.bwin([GOV, g2], 6)
    a, b = E.T(GOV), E.T(g2)
    X, Y = E.XM[sl], E.YM[sl]
    d, s, side = E.pline_stn(X, Y, [b, a])
    t.paint(sl, E.aa(d - 3.6), rc("black", 0))
    t.paint(sl, E.aa(d - 2.6), rc("steel", np.clip(0.55 - 0.16 * d * side + 0.3 * np.cos(TAU * (s / 4.0 + 0.10 * d * side)), 0, 1)))
    sl = E.bwin([GOV], 32)
    X, Y = E.XM[sl], E.YM[sl]
    q, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    t.shadow(GOV, 26)
    t.paint(sl, E.aa(q - 24), rc("brass", 0.02 + 0.40 * np.clip((q - 17) / 7, 0, 1) ** 1.5 + 0.06 * np.cos(th + 2.2 - math.pi)))
    t.paint(sl, E.aa(np.abs(q - 20.5) - 0.5), rc("brass", 0.62))

    def fn(X, Y, k, n=4, F=6):
        x, y = X - c[0], Y - c[1]
        q, th = np.hypot(x, y), np.arctan2(y, x) - TAU / n * k / F
        s = ((th * n / TAU + 0.5) % 1.0 - 0.5) * TAU / n * q
        wd = 1.6 + q * 0.24
        van = np.maximum(np.abs(s) - wd, np.maximum(q - 18.6, 4.0 - q))
        rgb = rc("steel", np.clip(0.66 - 0.5 * s / wd, 0.12, 1))
        return rgb, E.aa(van)
    t.animate("fan", sl, fn, 6, 5, 40)


def lower(t, M):
    # the label: a gilt frame with pearl corners on the velvet
    x0, y0, x1, y1 = 96, 462, 224, 510
    sl = E.mwin(x0 - 18, y0 - 16, x1 + 18, y1 + 16)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0 - 3, y0 * ASP - 3, x1 + 3, y1 * ASP + 3)
    t.paint(sl, 0.6 * np.clip(1 - (E.sd_box(X, Y, x0, y0 * ASP + 2, x1 + 2, y1 * ASP + 3) - 9) / 5, 0, 1), rc("black", 0))
    t.paint(sl, E.aa(d - 7.6), rc("black", 0))
    t.paint(sl, E.aa(d - 7.0), C.shade(d - 7.0, 1.6, "brass", 0.55 + 0.06 * np.sin((X + Y) * 1.2)))
    t.paint(sl, E.aa(np.abs(d - 3.6) - 1.7), rc("rose", 0.30))
    t.paint(sl, E.aa(np.abs(d - 0.6) - 0.6), rc("brass", 0.95))
    for k in range(17):
        x = x0 + 4 + k * 7.5
        for y in (y0 * ASP - 6.6, y1 * ASP + 6.6):
            t.flower((x, y), 2.0, 4, 0.78, line=0)
    for k in range(6):
        y = y0 * ASP + 4.5 + k * 9.7
        for x in (x0 - 6.6, x1 + 6.6):
            t.flower((x, y), 2.0, 4, 0.78, line=0)


def displays(t):
    d1, d2 = [], []
    air = [(3, 2), (8, 4), (12, 1), (17, 0), (22, 3), (27, 5), (31, 4), (36, 2), (41, 1), (46, 3), (51, 5), (56, 6), (61, 4)]
    for f in range(8):
        d = K.dots()
        K.dot_text(d, 32, 1, "AIR 7  WALTZ", 15, centre=True)
        for k in range(5):
            d[10 + 2 * k, :] = 4
        for x, n in air:
            x = (x * 1 - f * 2) % 64
            yy = 9 + n
            hot = 15 if 28 <= x <= 33 else 10
            d[yy:yy + 2, max(0, x):x + 3] = hot
            d[max(7, yy - 4):yy, min(63, x + 2)] = hot
        d[9:20, 31] = np.maximum(d[9:20, 31], 6)
        d[21:23, 2:2 + 60] = 2
        d[21:23, 2:2 + int(60 * (f + 1) / 8)] = 9
        d1.append(d)
    for f in range(6):
        d = K.dots()
        s = "808,800"
        x = 3
        m = E.text_mask(s, E.F5)
        x = (64 - m.shape[1]) // 2
        d[2:9, x:x + m.shape[1]][m] = 15
        d[10, 2:62] = 4
        K.dot_text(d, 2, 12, "BALL 1", 11)
        K.dot_text(d, 62 - 15, 12, "X 2", 15 if f % 2 else 9)
        n = 46 - 3 * f
        for x in range(60):
            d[19:22, 2 + x] = (max(3, 15 - x // 5) if x < n else 1)
        d[19:22, 2 + n] = 15
        d2.append(d)
    t.display(160, 32, d1, 180)
    t.display(96, 462, d2, 520)


def card(t):
    """The tune sheet: a printed card in a gilt frame, round display 1."""
    x0, y0, x1, y1 = 160, 32, 288, 80
    sl = E.mwin(x0 - 14, y0 - 14, x1 + 14, y1 + 14)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0, y0 * ASP, x1, y1 * ASP)
    t.paint(sl, 0.6 * np.clip(1 - (E.sd_box(X, Y, x0, y0 * ASP + 2, x1 + 2, y1 * ASP + 3) - 7) / 5, 0, 1), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d - 7.6), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d - 7.0), rc("wall", 0.72 - 0.0012 * (X - x0) - 0.002 * (Y - y0 * ASP)), cover=True)
    t.paint(sl, E.aa(np.abs(d - 6.4) - 0.5), rc("brass", 0.6), cover=True)
    t.paint(sl, E.aa(np.abs(d - 0.8) - 0.8), rc("velvet", 0.75), cover=True)
    for k in range(17):                                               # a printed garland
        x = x0 + 4 + 7.5 * k
        for y in (y0 * ASP - 3.8, y1 * ASP + 3.8):
            if k % 2:
                t.flower((x, y), 2.0, 5, 0.3, "velvet", False, v=0.8, line=0, cover=True)
            else:
                for s in (-1, 1):
                    t.leaf((x, y), 90 - 90 * s, 4.2, 1.2, "leaf", vein=False, line=0, cover=True)
    for k in range(6):
        y = y0 * ASP + 5 + 9.6 * k
        for x in (x0 - 3.8, x1 + 3.8):
            if k % 2:
                t.flower((x, y), 2.0, 5, 0.3, "velvet", False, v=0.8, line=0, cover=True)
            else:
                for s in (-1, 1):
                    t.leaf((x, y), 90 * s, 4.2, 1.2, "leaf", vein=False, line=0, cover=True)


def case(t, M):
    X, Y = E.XM, E.YM
    card(t)
    d = -case_field(X, Y)                                             # < 0 outside the opening
    side = np.minimum(X, 320 - X) < Y * 1.0
    wood = np.where(side[..., None], M["woodv"], M["wood"])
    t.paint(E.FULL, E.aa(d + 0.0), wood * 1.05, cover=True)
    t.paint(E.FULL, E.aa(np.abs(np.minimum(np.minimum(X, 320 - X), Y) - 1.0) - 0.5), rc("brass", 0.55), cover=True)
    # an undulating vine right round the case, pearl buds on it
    def border(p0, p1, n, amp=2.3):
        ux, uy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(ux, uy)
        ux, uy = ux / L, uy / L
        nx, ny = -uy, ux
        m = n * 2
        pts = [(p0[0] + ux * L * k / m + nx * amp * (1 if k % 2 else -1) * (0 < k < m),
                p0[1] + uy * L * k / m + ny * amp * (1 if k % 2 else -1) * (0 < k < m)) for k in range(m + 1)]
        t.vine(pts, 0.6, 0.6, "brass", 0.62, line=0.5, cover=True)
        base = math.degrees(math.atan2(uy, ux))
        for k in range(m):
            s = 1 if k % 2 else -1
            a, b = pts[k], pts[k + 1]
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            t.leaf(mid, base + 52 * s, 5.4, 1.5, "leaf", vein=False, line=0.4, cover=True)
            q = (a[0] - nx * 3.4 * (1 if k % 2 else -1) * 1.0, a[1] - ny * 3.4 * (1 if k % 2 else -1))
            if 0 < k:
                t.flower(q, 2.5, 5, 0.6 * k, line=0.5)
    border((5.6, 44 * ASP), (5.6, 560 * ASP), 22)
    border((314.4, 44 * ASP), (314.4, 560 * ASP), 22)
    border((44, 6.0 * ASP), (276, 6.0 * ASP), 9)
    t.metal(E.FULL, np.maximum(d - 0.0, -(d + 4.0)), ramp="wall", ao=0.7, bevel=1.5, top=0.66)


def walls(t):
    A = [
        [(14, 182), (31, 192)],                                       # onto the upper flipper
        [(12, 434), (21, 443), (27, 455)],                             # a bracket that turns the left lane on to the bellows
    ]
    for a in A:
        P = [E.T(p) for p in a]
        if len(P) > 2:
            P, _ = E.fillet(P, 8)
        sl = E.bwin(a, 7)
        t.metal(sl, E.sd_pline(E.XM[sl], E.YM[sl], P) - 1.8, ramp="wall")
    # the spring barrel's and the governor's rims
    for c, r in ((SPRING, 38.6), (GOV, 24.0)):
        sl = E.bwin([c], r + 8)
        t.metal(sl, np.abs(E.sd_circle(E.XM[sl], E.YM[sl], E.T(c), r)) - 1.7, ramp="wall")
    # the apron
    pts = [(13, 561), (124, 583), (136, 592), (136, 640), (-10, 640)]
    sl = E.mwin(8, 550, 140, 600)
    d = E.sd_poly(E.XM[sl], E.YM[sl], [E.T(p) for p in pts])
    t.paint(sl, E.aa(d), t.wood[sl], cover=True)
    line = E.sd_pline(E.XM[sl], E.YM[sl], [E.T(p) for p in pts[:4]])
    stringing(t, sl, d, line)
    t.metal(sl, np.maximum(d, line - 3.6), ramp="wall")
    bellows(t)
    shoulder_rail(t)


def stringing(t, sl, d, line):
    """A string of pearl let into the wood along an edge: line, the distance from that edge."""
    t.paint(sl, E.aa(np.abs(line - 7.0) - 0.9) * (d < 0), rc("pearl", 0.8), pearl=True)
    t.paint(sl, E.aa(np.abs(line - 5.6) - 0.4) * (d < 0), rc("rose", 0))
    t.paint(sl, E.aa(np.abs(line - 8.4) - 0.4) * (d < 0), rc("rose", 0))


# ---- the bird whistle's bellows: two, one on the other, hinged at the flipper's end. The top board kicks.
HINGE = (97.0, 541.5)
BOARDS = [(59.0, 90.0), (34.0, 67.0), (8.0, 54.0)]                # each board's angle above "straight left", and its length
PLEATS = 3


def bellows_polar(X, Y):
    x, y = E.T(HINGE)[0] - X, E.T(HINGE)[1] - Y
    q, ph = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    ln = np.interp(ph, [b[0] for b in BOARDS[::-1]], [b[1] for b in BOARDS[::-1]])
    up = ph > BOARDS[1][0]                                         # in the upper bellows?
    lo, hi = np.where(up, BOARDS[1][0], BOARDS[2][0]), np.where(up, BOARDS[0][0], BOARDS[1][0])
    u = (ph - lo) / (hi - lo) * PLEATS
    return q, ph, ln, up, u


def board_end(k):
    a, ln = math.radians(BOARDS[k][0]), BOARDS[k][1]
    return HINGE[0] - ln * math.cos(a), HINGE[1] - ln * math.sin(a) / ASP


def bellows(t):
    sl = E.mwin(28, 468, 122, 566)
    X, Y = E.XM[sl], E.YM[sl]
    h = E.T(HINGE)
    q, ph, ln, up, u = bellows_polar(X, Y)
    tri = 1 - np.abs((u % 1.0) - 0.5) * 2                          # 0 in a valley, 1 on a crest
    inside = np.maximum(q - (ln - 6.0 + 6.5 * tri), np.maximum(BOARDS[2][0] - ph, ph - BOARDS[0][0]) * np.maximum(q, 5) * 0.0175)
    big = E.sd_poly(X, Y, [h] + [E.T(board_end(k)) for k in range(3)])
    t.paint(sl, 0.75 * np.clip(1 - (np.roll(np.roll(big, 9, 0), 6, 1) - 2) / 7, 0, 1), rc("black", 0))
    lit = np.clip(0.34 + 0.66 * tri ** 0.8 + 0.16 * ((u % 1.0) > 0.5) - 0.10 * (1 - up) - 0.30 * np.clip(1 - q / 30, 0, 1), 0, 1)
    t.paint(sl, E.aa(inside - 1.0), rc("black", 0), cover=True, wall=True)
    t.paint(sl, E.aa(inside), rc("rose", lit), cover=True, wall=True)
    # the nozzle, under the flipper's hub
    n = [(h[0] + 2, h[1] + 3), (h[0] + 13, h[1] + 16)]
    d, s_, side = E.pline_stn(X, Y, n)
    d = d - (4.6 - 0.12 * s_)
    d = np.minimum(d, np.hypot(X - n[1][0], Y - n[1][1]) - 3.4)
    t.paint(sl, E.aa(d - 1.0), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.6, "brass", 0.66), cover=True)
    t.paint(sl, E.aa(np.hypot(X - n[1][0] - 0.6, Y - n[1][1] - 0.6) - 1.5), rc("black", 0), cover=True)
    for k, r, ramp in ((2, 4.0, "brass"), (1, 1.9, "brass"), (0, 4.8, "wall")):
        t.metal(sl, E.sd_seg(X, Y, h, E.T(board_end(k))) - r, ramp=ramp, top=0.72)
    t.metal(sl, E.sd_circle(X, Y, E.T(board_end(0)), 5.4), ramp="wall")
    t.metal(sl, E.sd_circle(X, Y, h, 5.6), ramp="brass", top=0.72)


def bellows_dress(t):
    """After the walls: wood let into the boards, brass straps, the hinge's screw."""
    sl = E.mwin(28, 468, 122, 566)
    X, Y = E.XM[sl], E.YM[sl]
    h = E.T(HINGE)
    for k, r in ((0, 2.7), (2, 2.4)):
        e = E.T(board_end(k))
        d, s_, side = E.pline_stn(X, Y, [h, e])
        L_ = BOARDS[k][1]
        on = (s_ > 11) & (s_ < L_ - 7)
        t.paint(sl, E.aa(d - r) * on, rc("rose", 0.34 + 0.16 * np.sin(s_ * 0.9)), cover=True)
        for at in (11.5, L_ * 0.52, L_ - 8.5):
            t.paint(sl, E.aa(np.maximum(np.abs(s_ - at) - 2.4, d - r - 2.0)), rc("black", 0), cover=True)
            t.paint(sl, E.aa(np.maximum(np.abs(s_ - at) - 1.6, d - r - 1.6)), rc("brass", 0.80 - 0.10 * d * side), cover=True)
    t.screw(HINGE, 3.2, "steel", 0.9, cover=True)
    t.button((27.5, 455.5), 3.4, cover=True)


def label_bellows(t, i0):
    """The folds breathe on the bees' mallets' two colours: as one bellows fills, its crests spread, and the other's close."""
    sl = E.wwin(28, 468, 122, 556)
    X, Y = E.XW[sl], E.YW[sl]
    q, ph, ln, up, u = bellows_polar(X, Y)
    h = E.T(HINGE)
    clear = np.ones(X.shape, bool)
    for k, r in ((0, 6.4), (1, 3.2), (2, 5.2)):
        clear &= E.sd_seg(X, Y, h, E.T(board_end(k))) > r
    f = u % 1.0
    tri = 1 - np.abs(f - 0.5) * 2
    on = clear & (q > 20) & (q < ln - 7.5 + 6.5 * tri) & (u > 0) & (u < PLEATS)
    w = 0.70 / np.maximum(q * 0.0175 * 25 / PLEATS, 1)              # a pixel and a bit, whatever the distance
    a, b = on & (np.abs(f - 0.66) < w), on & (np.abs(f - 0.28) < w)
    t.lab[sl][a & ~b] = i0 + np.where(up, 2, 3)[a & ~b]
    t.lab[sl][b] = i0 + np.where(up, 3, 2)[b]


# ---- the shoulder: one gilt rail from the right wall to the right flipper, like the side of a violin
SHOULDER = [(309, 447), (294, 454), (279, 465), (267, 480), (261, 497), (255.5, 512), (246, 525.5), (232, 536), (216.5, 544.8)]
FOOT = [(215, 553.5), (209, 566), (198, 582), (184, 592), (184, 640)]


def shoulder_floor(t, M, wheels):
    """The rosewood behind the rail, with a window on two wheels of the train. (No cover: the wheels show.)"""
    top = [(x, y / ASP) for x, y in spline([E.T(p) for p in SHOULDER], 8)]
    foot = [(x, y / ASP) for x, y in spline([E.T(p) for p in FOOT[:4]], 6)] + FOOT[4:]
    t.sh_top, t.sh_foot = top, foot
    sl = E.mwin(176, 440, 312, 600)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, [E.T(p) for p in top + foot + [(340, 640), (340, 447)]])
    grain = rc("rose", np.clip(0.36 + 0.16 * np.sin(E.sd_pline(X, Y, [E.T(p) for p in top]) * 0.52 + 1.5 * np.sin(Y * 0.05)) +
                               0.10 * np.sin(X * 0.9 + Y * 0.35), 0.05, 0.75))
    t.paint(sl, 0.6 * np.clip(1 - (d - 1) / 6, 0, 1) * (d > -1), rc("black", 0))
    t.paint(sl, E.aa(d), 0.55 * M["wood"][sl] + 0.45 * grain, wall=True)
    line = np.minimum(E.sd_pline(X, Y, [E.T(p) for p in top]), E.sd_pline(X, Y, [E.T(p) for p in foot]))
    stringing(t, sl, d, line)
    w = np.full(X.shape, 1e3, np.float32)
    for g in wheels:
        w = np.minimum(w, E.sd_circle(X, Y, E.T(g.c), g.tip + 1.6))
    t.paint(sl, E.aa(w - 2.6), rc("brass", 0.50))
    t.paint(sl, E.aa(np.abs(w - 2.2) - 0.4), rc("brass", 0.92))
    t.paint(sl, E.aa(w - 0.6), rc("black", 0))
    t.paint(sl, E.aa(w), rc("velvet", 0.05))
    # carving in the corner under them
    t.vine([(226, 668), (242, 676), (258, 669), (272, 676), (288, 668), (298, 674)], 1.2, 0.6, "brass", 0.62)
    for x, y, a in ((232, 672, -60), (236, 675, 120), (250, 673, -110), (254, 671, 50), (266, 674, -50), (270, 676, 100), (282, 671, -120), (292, 671, 60)):
        t.leaf((x, y), a, 8.5, 2.4)
    t.flower((243, 666), 4.4, 5, 0.3)
    t.flower((222, 672), 3.0, 5, 0.1, ramp="velvet", pearl=False, v=0.9)
    t.flower((276, 668), 3.0, 5, 0.1, ramp="velvet", pearl=False, v=0.9)
    t.flower((299, 681), 2.6, 5, 0.1, ramp="velvet", pearl=False, v=0.9)


def shoulder_rail(t):
    for pts, r, ramp, top in ((t.sh_top, 2.8, "brass", 0.76), (t.sh_foot, 1.9, "wall", 0.66)):
        sl = E.mwin(176, 440, 306, 600)
        t.metal(sl, E.sd_pline(E.XM[sl], E.YM[sl], [E.T(p) for p in pts]) - r, ramp=ramp, top=top, lo=0.18)


def click(t):
    """The ratchet's click: a steel finger that holds what has been wound."""
    c = E.T(SPRING)
    a = [(c[0] + 27.0, c[1] - 24.0), (c[0] + 21, c[1] - 14.5), (c[0] + 17.0, c[1] - 11.5)]
    sl = twin(a, 7)
    d, s, side = E.pline_stn(E.XM[sl], E.YM[sl], a)
    d = np.minimum(d - (2.6 - 0.075 * s), np.hypot(E.XM[sl] - a[0][0], E.YM[sl] - a[0][1]) - 3.6)
    t.paint(sl, E.aa(d - 1.1), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.0, "steel", 0.78), cover=True)
    t.screw((a[0][0], a[0][1] / ASP), 2.0, "brass", 0.6, cover=True)


# ================================================================== the light, and what happens
def lum(c):
    return 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def m_wound(c, ramp=""):
    """Fresh wound: every lamp lit, everything a little more golden."""
    k = lum(c) / 255
    c = [c[0] * 1.20 + 10 * k, c[1] * 1.13 + 8 * k, c[2] * 1.00]
    return K.lerp(c, (255, 226, 140), 0.22 * k)


def m_down(c, ramp=""):
    """Run down: the lamp is low; brown, dim, half its colour gone."""
    k = lum(c)
    g = (k * 1.05, k * 0.93, k * 0.84)
    c = K.lerp(c, g, 0.36)
    return tuple(v * (0.44 + 0.22 * k / 255) for v in c)


def m_night(c, ramp=""):
    """The nursery at night: plum shadows, silver light; what is brass keeps a night light's warmth."""
    k = lum(c) / 255
    if ramp in ("brass", "warm"):
        q = K.grad([(16, 6, 16), (52, 24, 30), (100, 54, 40), (156, 94, 52), (214, 150, 84), (250, 206, 138), (255, 238, 196)], k ** 0.95)
        return K.lerp(q, c, 0.15)
    top = K.grad([(12, 4, 14), (44, 18, 48), (80, 42, 80), (122, 86, 124), (170, 150, 178), (212, 206, 224), (242, 242, 250)], k ** 0.80)
    keep = 0.30 if ramp in ("velvet", "ruby") else 0.12
    return K.lerp(top, tuple(v * 0.7 for v in c), keep)


def moods(t, tune, on, off, con, coff):
    base = {n: r["frames"] for n, r in t.runs.items()}
    names = E.GROUP

    def art(f):
        return [tuple(min(255.0, max(0.0, float(v))) for v in f(c, n)) for c, n in zip(E.TABLE, names)]

    def tint(name, f, ramp):
        return [[f(c, ramp) for c in fr] for fr in base[name]]

    def lamps(pat, ons, offs):
        return [[K.lerp(offs[k], ons[k], p[k]) for k in range(len(ons))] for p in pat]

    slow = np.zeros((32, 12), np.float32)                             # a cradle song for the night
    for k, q in enumerate("C.G / .. / e / .. / g / .. / e / .. / A.c / .. / e / .. / a / .. / g / .. / "
                          "D.A / .. / d / .. / g / .. / d / .. / C.E / .. / G / .. / c / .. / X / ..".replace(" ", "").split("/")):
        for ch in q.split("."):
            if ch:
                slow[k, NOTES.index(ch)] = 1
    kinds = dict(train="brass", sheen="brass", swan="steel", image="steel", bees="warm", fan="steel", pearl="pearl")

    def scene(sid, label, note, f, ms, tn=tune, warm=False):
        runs = {n: (tint(n, f, kinds[n]), ms[n]) for n in kinds}
        ons, offs = [f(c, "brass") for c in on], [f(c, "brass") for c in off]
        runs["pins"] = (lamps(pin_frames(tn), ons, offs), ms["pins"])
        runs["comb"] = (lamps(comb_frames(tn), [f(c, "brass") for c in con], [f(c, "steel") for c in coff]), ms["pins"] // 3)
        t.scene(sid, label, note, runs, None if f is same else art(f))
    same = lambda c, ramp="": c                                       # noqa: E731
    t.scene("play", "Playing", "The box plays what you have pinned: each shot sets a pin, and the comb plucks it when it comes round.")
    scene("wound", "Wound", "Fresh from the ratchet: the tune runs half as fast again, the lamps are up, and everything pays double.", m_wound,
          dict(pins=120, sheen=20, train=32, swan=66, image=66, bees=62, fan=24, pearl=130))
    scene("rundown", "Running down", "The spring is nearly spent: pins crawl to the comb, scores shrink, and the ratchet is the only shot that matters.", m_down,
          dict(pins=540, sheen=90, train=160, swan=280, image=280, bees=300, fan=130, pearl=420))
    scene("lullaby", "Lullaby", "Night in the nursery: the tune gets slower and slower, and you score for keeping it awake.", m_night,
          dict(pins=300, sheen=50, train=90, swan=170, image=170, bees=240, fan=70, pearl=260), slow)

    # ---- events
    n = 34
    chord = np.zeros((n, 12))
    for f in range(n):
        for c in range(12):
            run = max(0.0, 1 - abs(f - 1.4 * c) / 2.6)                # the light runs up the comb
            ring = 1.0 if f == 18 else 0.0
            tail = max(0.0, 1 - (f - 18) / 15.0) ** 1.5 * (0.72 + 0.28 * math.cos(f * 2.1 + c)) if f > 18 else 0.0
            chord[f, c] = max(run, ring, tail if c in (0, 2, 4, 5, 7, 9, 11) else tail * 0.35)
    hot = [(255, 250, 226)] * 12
    low = [tuple(v) for v in coff]
    t.event("pluck", "A chord", dict(comb=(lamps(chord.tolist(), hot, low), 34)), "Three in a row across the barrel: the whole comb answers, low to high.")
    n = 56
    pat, com = [], []
    for f in range(n):
        p = []
        for r in range(8):
            for c in range(12):
                d = f * 0.62 - (c * 0.8 + (7 - r) * 0.55)              # a wave of pins from the lower left
                a = 0.0 if d < 0 else (1.0 if f < 34 else 0.55 + 0.45 * math.cos((f - 34) * 0.9 - r * 0.8 - c * 0.2))
                p.append(a * min(1.0, max(0.0, (n - 1 - f) / 9.0)))
        pat.append(p)
        com.append([max(0.0, 1 - abs(((f * 0.62) % 12) - c) / 2.0) if f < 34 else (0.55 + 0.45 * math.cos((f - 34) * 0.9 + c)) * min(1, (n - 1 - f) / 9.0) for c in range(12)])
    t.event("encore", "Encore", dict(pins=(lamps(pat, [(255, 250, 214)] * 96, off), 60), comb=(lamps(com, hot, low), 60),
                                     bees=(base["bees"] * 7, 60)), "The box plays everything you wrote, once, and every pin that is plucked pays.")
    back = []
    for k in range(9):                                                # one tooth back, a hair too far, and held by the click
        back += [base["train"][q] for q in (5, 4, 2, 1, 0, 0, 5, 0, 0, 0)]
    t.event("wind", "Winding", dict(train=(back, 36), fan=([base["fan"][0]] * 40 + base["fan"] * 4, 50)),
            "The ratchet clicks round, a tooth at a time, and the spring takes the load.")


# ============================================================================ the ball
def ball(t):
    """Off the mirror, down over the barrel, along the comb, both flippers, up to the third, the bells, and home."""
    pts, flips, now = [], [], [0.0]
    G = 230.0
    step = 0.03

    def add(x, y):
        pts.append((x, y, now[0]))

    def fly(p, T, g=G):
        x0, y0 = pts[-1][:2]
        t0 = now[0]
        n = max(2, int(round(T / step)))
        vy = (p[1] - y0) / T - g * T / 2
        for k in range(1, n + 1):
            u = T * k / n
            now[0] = t0 + u
            add(x0 + (p[0] - x0) * k / n, y0 + vy * u + g * u * u / 2)

    def mirror(a0, a1, T, r=39.0):
        t0, n = now[0], int(T / 0.05)
        for k in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            now[0] = t0 + T * k / n
            add(MIRROR[0] + r * math.cos(a), MIRROR[1] + r * math.sin(a) / ASP)

    def shoulder(a, T):
        """Down the gilt rail from its point `a` (0..1) to the right flipper, which hits it."""
        P = np.array([E.T(p) for p in t.sh_top])
        d = np.gradient(P, axis=0)
        d /= np.hypot(d[:, 0], d[:, 1])[:, None]
        P = P + np.stack([-d[:, 1], d[:, 0]], 1) * 10.9
        q = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        q0, q1 = a * q[-1], q[-1]
        n, t0 = int(T / step), now[0]
        for k in range(1, n + 1):
            u = (0.45 + 0.55 * k / n) * k / n
            z = q0 + (q1 - q0) * u
            now[0] = t0 + T * k / n
            add(float(np.interp(z, q, P[:, 0])), float(np.interp(z, q, P[:, 1])) / ASP)
        fly((176.5, 551.5), 0.20, 60)
        flips.append((now[0], "right"))

    def lane(out):
        """The left flipper's shot: under the governor, up the right-hand lane, over the barrel, which pulls it back."""
        fly((253, 455), 0.17)
        fly((297.5, 420), 0.10)
        fly((291, 335), 0.20)
        fly(out, 0.52, 330)
    mirror(125, 302, 1.45)
    fly((160.5, 112), 0.42)
    fly((139, 230), 0.66)
    fly((133, 331.5), 0.60, 40)
    fly((108, 331.5), 0.52)
    fly((84, 331.5), 0.46)
    fly((56, 331.5), 0.42)
    fly((24, 331.5), 0.40)
    fly((25, 434), 0.50)                                              # the left lane, the bracket, the bellows
    fly((80.2, 496.4), 0.56)
    fly((249, 495), 0.62)                                             # which kick it across to the gilt rail
    shoulder(0.52, 0.62)
    fly((152, 387.5), 0.30)                                           # the comb, from below
    fly((135, 547.6), 0.80)
    fly((143.5, 551.5), 0.12, 60)
    flips.append((now[0], "left"))
    lane((200, 228))
    fly((62, 195.5), 0.86)
    fly((67, 198.5), 0.16, 60)
    flips.append((now[0], "left"))
    fly((191.5, 134.5), 0.36)
    fly((297.5, 168), 0.46)
    fly((262, 230), 0.42)
    fly((258, 331.5), 0.60, 40)
    fly((296, 331.5), 0.46)
    fly((296.5, 432), 0.50)
    shoulder(0.13, 0.95)                                              # the whole of the rail
    fly((57, 464), 0.17)                                              # between the spring barrel and the bellows
    fly((24, 424), 0.11)
    fly((28, 335), 0.22)
    fly((106, 228), 0.52, 330)
    a = math.radians(125)
    fly((MIRROR[0] + 39 * math.cos(a), MIRROR[1] + 39 * math.sin(a) / ASP), 0.62)
    t.ball(pts)
    t.flips = flips


def check_ball(t, idx):
    """Where the demonstration ball touches something solid by more than a pixel."""
    solid = (E.reduce2(t.wall[..., None])[..., 0] > 0.5)
    X, Y = E.XW, E.YW
    for x, yl, r in BELLS:
        solid |= np.hypot(X - x, Y - yl * ASP) < r
    Yl = Y / ASP
    solid |= (X > COLS[0] - 10.5) & (X < COLS[-1] + 10.5) & (Yl > 338.5) & (Yl < comb_line(X, 389, 369))
    for q, (x, y, s) in enumerate(t.path):
        n = int((solid & (np.hypot(X - x, Y - y * ASP) < 6.6)).sum())
        if n:
            print("  ball at %.2f s (%.0f, %.0f) is %d px into something" % (s, x, y, n))
    print("  ball: %d points, %.1f s, flips %s" % (len(t.path), t.path[-1][2], [(round(a, 2), b) for a, b in t.flips]))


# ================================================================ marquetry, embroidery, mounts
def bird(t):
    """A song bird in marquetry, on a branch that runs along under the upper flipper."""
    t.vine([(22, 260), (44, 264), (66, 260), (88, 257), (106, 260), (122, 255)], 1.5, 0.7, "brass", 0.45)
    for x, y, a in ((30, 262, 200), (38, 263, -60), (52, 263, -120), (60, 261, -30), (74, 260, -130), (82, 258, 50), (112, 260, -50), (116, 257, 25),
                    (100, 260, 30)):
        t.leaf((x, y), a, 9, 2.6)
    for x, y in ((44, 259), (68, 263.5), (24, 255), (108, 263)):
        t.flower((x, y), 2.6, 5, 0.3, ramp="velvet", pearl=False, v=0.9)
    x, y = 97.0, 238.0
    t.leaf((x - 6, y + 6), 128, 24, 3.0, "steel", bend=-1.0)              # tail
    t.leaf((x - 5, y + 5), 116, 21, 2.4, "steel")
    sl = E.bwin([(x, y / ASP)], 26)
    X, Y = E.XM[sl] - x, E.YM[sl] - y
    body = np.minimum(E.sd_ell(X * 0.80 + Y * 0.60, -X * 0.60 + Y * 0.80, (0.0, 0), 11.5, 7.4), np.hypot(X - 6.5, Y + 11.0) - 5.6)
    t.inlay(sl, body, "sky", np.clip(0.25 + 0.5 * (-Y - X) / 14, 0, 1))
    t.inlay(sl, np.maximum(E.sd_ell(X, Y, (5.0, 1.0), 5.4, 8.8), body + 0.5), "pearl", 0.9, pearl=True, line=0)
    t.leaf((x + 1.5, y - 3), 122, 20, 4.4, "steel")
    t.leaf((x + 0.5, y - 1), 126, 14, 2.8, "sky")
    t.inlay(sl, E.sd_poly(X, Y, [(11.5, -13.5), (17.5, -13.2), (11.0, -9.6)]), "brass", 0.8)
    t.inlay(sl, E.sd_poly(X, Y, [(11.0, -9.6), (16.0, -8.4), (10.0, -7.6)]), "brass", 0.6, line=0.5)
    t.paint(sl, E.aa(np.hypot(X - 8.0, Y + 12.2) - 1.0), rc("black", 0))


def spray(t, x, y, dirn, s=1.0, side=1, metal="brass"):
    """A small climbing spray from true (x, y); dirn -1 climbs."""
    P = t.vine([(x, y), (x + 5 * side * s, y + 13 * s * dirn), (x - 3 * side * s, y + 28 * s * dirn), (x + 4 * side * s, y + 43 * s * dirn),
                (x, y + 54 * s * dirn)], 1.1, 0.5, metal, 0.6)
    for k, (yy, xx, a) in enumerate(((8, 3, 20), (17, 4, 160), (25, -2, 200), (34, 0, -10), (43, 4, 20), (47, 2, 170))):
        t.leaf((x + xx * side * s, y + yy * s * dirn), (a if side > 0 else 180 - a) + (-14 if dirn < 0 else 14), 8.5 * s, 2.4 * s)
    t.flower((x, y + 56 * s * dirn), 5.0 * s, 5, 0.3)
    t.flower((x - 5 * side * s, y + 31 * s * dirn), 2.8 * s, 5, 0.1, ramp="velvet", pearl=False, v=0.9)
    return P


def thread(t, pts, w=0.9, v=0.62):
    """Couched gold thread on the velvet: a twisted cord."""
    P = spline(pts, 8)
    sl = twin(P, w + 3)
    d, s, side = E.pline_stn(E.XM[sl], E.YM[sl], P)
    t.paint(sl, 0.7 * np.clip(1 - (d - w) / 1.4, 0, 1), rc("velvet", 0.0))
    t.paint(sl, E.aa(d - w), rc("brass", v + 0.20 * np.cos(TAU * (s / 3.2 + 0.25 * side * d))))


def embroidery(t):
    """The lower velvet: a lyre in gold between the flippers, scrolls in the corners."""
    cx, by = 160.0, 684.0
    for s in (-1, 1):
        thread(t, [(cx + s * 3, by), (cx + s * 12, by - 5), (cx + s * 15.5, by - 17), (cx + s * 11, by - 30), (cx + s * 10, by - 42), (cx + s * 17, by - 47),
                   (cx + s * 20, by - 41), (cx + s * 15.5, by - 38)], 1.5)
        t.leaf((cx + s * 13, by - 8), 90 - s * 60, 8, 2.2, "brass", vein=True, line=0.6)
        t.leaf((cx + s * 11, by - 27), 90 - s * 118, 7, 1.8, "brass", vein=True, line=0.6)
    thread(t, [(cx - 11, by - 33), (cx, by - 35), (cx + 11, by - 33)], 1.2)
    thread(t, [(cx - 9, by + 3), (cx, by + 4), (cx + 9, by + 3)], 1.6)
    for k in range(-2, 3):
        a, b = (cx + 2.8 * k, by - 33), (cx + 2.4 * k, by - 3)
        sl = twin([a, b], 2)
        t.paint(sl, E.aa(E.sd_seg(E.XM[sl], E.YM[sl], a, b) - 0.35), rc("pearl", 0.9))
    t.flower((cx, by - 1), 3.6, 5, 0.3)
    sl = E.mwin(116, 566, 204, 600)                                   # the drain: the velvet goes down into the dark
    t.paint(sl, E.smooth(574 * ASP, 594 * ASP, E.YM[sl]), rc("black", 0))
    for yy, v in ((604, 0.60), (614, 0.46), (624, 0.32)):             # arrows woven into the one outlane
        sl = twin([(27, yy)], 9)
        d = E.sd_pline(E.XM[sl], E.YM[sl], [(22, yy + 4), (27, yy - 1), (32, yy + 4)]) - 0.9
        t.paint(sl, E.aa(d), rc("brass", v))


def ormolu(t):
    """Gilt mounts in the two upper corners of the case: a shell and leaves, a pearl boss."""
    for s in (1, -1):
        c = (8.5 if s > 0 else 311.5, 10.0)
        for a, ln, w in ((4, 40, 3.8), (86, 42, 3.8), (18, 25, 3.2), (72, 25, 3.2), (32, 17, 2.8), (58, 17, 2.8), (45, 13, 3.0)):
            t.leaf(c, a if s > 0 else 180 - a, ln, w, "brass", line=1.0, cover=True)
        t.button((c[0] + s * 1.5, (c[1] + 1.5) / ASP), 5.4, cover=True)
        t.flower((c[0] + s * 1.5, c[1] + 1.5), 3.4, 5, 0.4, line=0.5)
    for s in (1, -1):                                                 # and a strap where the barrel's arbor is let in
        x = 5.6 if s > 0 else 314.4
        sl = E.mwin(x - 6, 262, x + 6, 306)
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_box(X, Y, x - 3.2, 268 * ASP, x + 3.2, 300 * ASP) - 1.2
        t.paint(sl, E.aa(d - 0.9), rc("black", 0), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.4, "brass", 0.60), cover=True)
        for y in (270.5, 297.5):
            t.screw((x, y), 2.2, "steel", 0.7, cover=True)
        t.jewel((x, 284), 2.6, cover=True)


def key(t):
    """The winding key, laid on the apron, its tassel over the edge of the wood."""
    y = 705.5
    sl = E.mwin(196, 568, 306, 600)
    X, Y = E.XM[sl], E.YM[sl]
    def piece(d, v=0.62, ramp="brass", bev=1.5):                       # noqa: E306
        t.paint(sl, 0.55 * np.clip(1 - np.maximum(np.roll(np.roll(d, 3, 0), 3, 1), 0) / 3, 0, 1) * (d > 0), rc("black", 0), cover=True)
        t.paint(sl, E.aa(d - 0.8), rc("black", 0), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, bev, ramp, v), cover=True)
    piece(np.maximum(np.abs(Y - y) - 2.3, np.abs(X - 236) - 24))
    piece(np.minimum(np.maximum(np.abs(Y - y) - 4.2, np.abs(X - 214.5) - 5), np.maximum(np.abs(Y - y) - 3.8, np.abs(X - 254) - 1.8)), 0.7)
    for sy in (-1, 1):
        lobe = E.sd_ell(X, Y, (267, y + sy * 5.4), 9.5, 6.2)
        piece(np.maximum(lobe, -E.sd_ell(X, Y, (267, y + sy * 5.4), 5.6, 3.0)), 0.68)
    t.paint(sl, E.aa(np.abs(X - 212.5) - 0.8) * (np.abs(Y - y) < 3), rc("brass", 0.15), cover=True)
    P = spline([(272, y - 6), (281, y - 10), (288, y - 3), (289, y + 2)], 8)
    d, s, side = E.pline_stn(X, Y, P)
    t.paint(sl, E.aa(d - 1.9), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d - 1.2), rc("velvet", 0.75 + 0.2 * np.cos(TAU * s / 3.0)), cover=True)
    piece(np.hypot(X - 289, Y - y - 3.0) - 3.2, 0.7)
    tas = np.maximum(np.abs(X - 289) - (2.6 + 0.22 * (Y - y - 5)), np.maximum(y + 5 - Y, Y - y - 17))
    t.paint(sl, E.aa(tas - 0.8), rc("black", 0), cover=True)
    t.paint(sl, E.aa(tas), rc("velvet", 0.72 + 0.28 * np.cos(X * 3.4)), cover=True)


def plaque(t):
    """The maker's plate on the other side: ours."""
    x0, x1, y0, y1 = 20, 92, 586, 597
    sl = E.mwin(x0 - 5, y0 - 5, x1 + 5, 600)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0 + 3, y0 * ASP + 3, x1 - 3, y1 * ASP - 3) - 3
    t.paint(sl, E.aa(d - 1.0), rc("black", 0), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.4, "brass", 0.66 + 0.04 * np.sin(X * 0.9)), cover=True)
    t.text((x0 + x1) // 2, 589, "FLOPPY FLIPPER", rc("rose", 0.05), centre=True)
    for x in (x0 + 4, x1 - 4):
        t.button((x, 591.5), 1.3, "steel", cover=True)


def main():
    t = build()
    out = os.path.join(HERE, "out")
    idx = t.save(out)
    if len(sys.argv) > 2 and sys.argv[1] == "--look":
        d = sys.argv[2]
        check_ball(t, idx)
        vi = t.with_flippers(idx)
        np.save(os.path.join(d, "vi.npy"), vi)
        t.strip(vi, (0,), sx=3).save(os.path.join(d, "whole.png"))
        import pickle
        t.jobs = {}
        pickle.dump(dict(runs=t.runs, scenes=t.scenes, events=t.events, pal=t.pal, leds2=t.leds2, path=t.path, flips=t.flips), open(os.path.join(d, "t.pkl"), "wb"))
    return t, idx


if __name__ == "__main__":
    main()
