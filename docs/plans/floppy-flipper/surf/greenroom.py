#!/usr/bin/env python3
"""THE GREEN ROOM: a concept picture for the surf table (docs/plans/FLOPPY-FLIPPER-SURF.md, section 5).

One colossal wave, standing up and throwing over the whole table, lit from behind. Dutch floats at its foot
with a camera; the Kid is up in it. How the water is made:

THE FLOW. Q (0 at the daylight, 1 at the crest and the foot) and S (how far along: across the trough to the
left, up the face, over the roof, down the lip). The ribs of the wave are lines of equal Q, and the light goes
along S, each rib in its own time. A rib between two glints has EXACTLY the colour of the still glass beside it.
The thrown LIP is a sheet of its own in front of the roof, with a ragged edge and a shadow; the CURTAIN falls
from its end; the FOAM BALL is where it lands.

    python3 greenroom.py [outdir]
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
ASP = 1.2
rc = E.rc

SEA = [(1, 22, 30), (0, 44, 50), (0, 72, 70), (0, 106, 90), (10, 146, 108), (56, 186, 122), (138, 220, 138), (212, 246, 182)]
COMMON = [("black", [(2, 6, 14)]),
          ("wall", [(30, 48, 66), (84, 112, 132), (142, 172, 186), (196, 220, 226), (255, 255, 255)]),
          ("sea", SEA),
          ("foam", [(96, 176, 176), (160, 216, 208), (214, 242, 234)]),
          ("yellow", [(112, 62, 8), (188, 116, 10), (246, 182, 20), (255, 226, 84)]),
          ("red", [(92, 10, 22), (172, 24, 32), (232, 58, 44), (255, 128, 92)]),
          ("skin", [(116, 46, 40), (190, 98, 70), (238, 152, 112), (255, 204, 166)]),
          ("hair", [(70, 34, 16), (132, 72, 28), (190, 122, 54), (234, 180, 100)]),
          ("navy", [(12, 18, 40), (28, 40, 78), (58, 78, 126)]),
          ("blue", [(8, 58, 108), (24, 108, 168), (86, 176, 220)]),
          ("rock", [(42, 34, 44), (84, 66, 72), (134, 108, 102), (188, 160, 140)])]
TOP = [("sky", [(38, 118, 206), (82, 164, 232), (140, 206, 246), (200, 234, 250), (255, 250, 224)]),
       ("sand", [(180, 132, 84), (228, 186, 124), (252, 226, 170)]),
       ("palm", [(8, 52, 38), (34, 104, 48), (96, 156, 60)]),
       ("head", [(48, 82, 118), (92, 134, 156), (150, 184, 184)]),
       ("hut", [(150, 44, 40), (246, 120, 70)])]
LOW = [("deep", [(0, 34, 58), (0, 62, 88), (4, 98, 118), (34, 142, 146), (104, 194, 176)]),
       ("reef", [(66, 34, 62), (120, 56, 82), (178, 92, 92), (226, 150, 116)]),
       ("lime", [(70, 98, 20), (166, 186, 40)])]


def Tl(pts):
    return [E.T(p) for p in pts]


def spline(pts, n=10, closed=False):
    p = [np.array(q, float) for q in pts]
    p = [p[-1]] + p + [p[0], p[1]] if closed else [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out if closed else out + [tuple(p[-2])]


def slide(d, dx, dy):
    p = np.pad(d, ((dy, 0), (dx, 0)), mode="edge")
    return p[:d.shape[0], :d.shape[1]]


def step(x, k):
    return np.clip(x * k + 0.5, 0, 1)


def mix(a, b, f):
    return a + (np.asarray(b, np.float32) - a) * np.asarray(f, np.float32)[..., None]


# ================================================================== the shape of the wave ==
EYE = (186.0, 152 * ASP)                                              # the middle of the daylight, true units
TILT = math.radians(13)
UP, DOWN, HALF = 43.0, 25.0, 68.0                                      # the almond: how high, how deep, half how long


def almond(X, Y, grow=0.0):
    """The daylight: two arcs that meet in points. < 0 inside."""
    x, y = X - EYE[0], Y - EYE[1]
    u, v = x * math.cos(TILT) + y * math.sin(TILT), -x * math.sin(TILT) + y * math.cos(TILT)
    r1, r2 = (HALF ** 2 + UP ** 2) / (2 * UP), (HALF ** 2 + DOWN ** 2) / (2 * DOWN)
    return np.maximum(np.hypot(u, v - (r1 - UP)) - r1, np.hypot(u, v + (r2 - DOWN)) - r2) - grow


_deg = [0, 30, 60, 90, 120, 145, 165, 180, 200, 225, 250, 270, 295, 320, 340, 360]
_out = [104, 150, 240, 350, 340, 270, 224, 206, 196, 184, 164, 150, 138, 124, 110, 104]


def flow(X, Y):
    """(Q, S): the rib, and how far along it, in pixels at the middle of the face."""
    x, y = X - EYE[0], Y - EYE[1]
    th, r = np.degrees(np.arctan2(y, x)) % 360, np.hypot(x, y)
    a = np.radians(np.arange(720) / 2)
    lo, hi = np.zeros(720), np.full(720, 90.0)
    for _ in range(22):
        m = (lo + hi) / 2
        ins = almond(EYE[0] + m * np.cos(a), EYE[1] + m * np.sin(a)) < 0
        lo, hi = np.where(ins, m, lo), np.where(ins, hi, m)
    ker = np.ones(41) / 41
    wrap = lambda v: np.convolve(np.concatenate([v[-20:], v, v[:20]]), ker, "valid")  # noqa: E731
    A = np.maximum(wrap(wrap(wrap(np.convolve(np.concatenate([lo[-60:], lo, lo[:60]]), np.ones(121) / 121, "valid")))), 30)
    B = wrap(np.interp(np.arange(720) / 2, _deg, _out))
    mid = A + 0.55 * (B - A)
    s = np.cumsum(np.hypot(mid, np.gradient(mid) / math.radians(0.5))) * math.radians(0.5)
    s -= s[80]                                                         # 0 at the right of the trough
    f = lambda v: np.interp(th * 2, np.arange(721), np.append(v, v[0]))  # noqa: E731
    sx = np.interp(((th - 40) % 360) * 2, np.arange(720), np.concatenate([s[80:], s[:80] + s[-1] - s[0]]))
    q = (r - f(A)) / (f(B) - f(A))
    return q.astype(np.float32), sx.astype(np.float32), th.astype(np.float32)


CREST = spline([(-14, 74), (14, 56), (44, 38), (84, 25), (126, 18), (170, 19), (210, 27), (244, 42), (271, 66), (287, 100), (292, 140), (290, 184), (286, 226)])
LIPIN = spline([(-14, 92), (20, 74), (54, 58), (94, 49), (136, 46), (178, 51), (214, 62), (240, 82), (256, 110), (262, 146), (260, 186), (250, 232)])


def body(X, Y):
    """< 0 in the wave: below its crest and left of the lip's outer edge."""
    return E.sd_poly(X, Y, Tl(CREST + [(286, 330), (290, 420), (292, 470), (330, 480), (330, 700), (-40, 700), (-40, 74)]))


def lipsheet(X, Y):
    return E.sd_poly(X, Y, Tl(CREST + LIPIN[::-1]))


def tone_of(X, Y, Q, th, n):
    """How bright the glass is, 0..1 of the ramp "sea": the sun is behind the top of it."""
    top = np.exp(-((th - 258) / 56) ** 2) + 0.7 * np.exp(-((th - 200) / 34) ** 2)
    v = 0.33 + 0.44 * top * E.smooth(0.05, 0.75, Q)
    v = v + 0.16 * np.exp(-((Q - 0.03) / 0.05) ** 2) * (th > 170)       # the mouth's edge catches the day
    v = v - 0.12 * np.exp(-((Q - 0.20) / 0.12) ** 2) * (th > 150)
    v = v + 0.36 * np.exp(-(((X - EYE[0] + 0.10 * (Y - EYE[1])) / (52 + 0.10 * (Y - EYE[1]))) ** 2)) * (th > 10) * (th < 170) * E.smooth(0, 14, Y - EYE[1] - 12) * np.exp(-np.clip(Y - 215, 0, None) / 120)
    v = v + 0.16 * E.smooth(330, 460, Y)                                 # the trough lies open to the sky
    return v + 0.16 * (n - 0.5)


class Green(S.Surf):
    dome = (130, 402, 190, 426)

    def index(self, gain=0.45):
        """Things and people are never painted with a water colour: the shutter turns those white."""
        out = super().index(gain)
        rgb, cov = E.reduce2(self.rgb), self.cover_w() > 0.5
        low = np.arange(640)[:, None] >= T.LOW0
        blue = np.zeros(cov.shape, bool)
        x0, y0, x1, y1 = self.dome
        blue[y0:y1, x0:x1] = True
        keep = E.PAL_LAB
        for where, not_ in ((~low & ~blue, ("sea", "foam", "blue", "pad")), (blue, ("sea", "foam", "pad")), (low & ~blue, ("sea", "foam", "blue", "pad"))):
            ids = [i for i in range(self.pad_[0]) if E.GROUP[i] not in not_]
            tab = [E.TABLE[i] for i in ids]
            if where is not blue and where[-1, 0]:
                ids += [E.RAMP0["reef"] + k for k in range(4)]
                tab += [tuple(255 * v for v in c) for c in E.R["reef"]]
            E.PAL_LAB = E.oklab(np.array(tab, np.float32) / 255.0)
            q = np.array(ids, np.uint8)[E.quantise(rgb, 0.25)]
            m = where & cov & (self.lab == 0)
            out[m] = q[m]
        E.PAL_LAB = keep
        return out


# ======================================================================================= paint ==
def fields(t):
    X, Y = E.XM, E.YM
    f = t.f = type("F", (), {})()
    f.Q, f.S, f.th = flow(X, Y)
    f.w = lambda a: a[::2, ::2]
    warp = (S.fnoise(X, Y, 46, 5) - 0.5)
    f.rib = np.log1p(np.clip(f.Q, 0, 3) * 5) * 24 + warp * 1.6           # ribs crowd together toward the daylight
    a = S.noise(f.rib * 10, f.S * 0.20 + 300, 9, 3)
    b = S.noise(f.rib * 21, f.S * 0.26 + 90, 9, 4)
    f.streak = 0.62 * a + 0.38 * b                                       # long in the way of the flow, fine across it
    f.soft = S.fnoise(X, Y, 60, 8)
    f.wander = S.noise(f.rib * 9, f.S * 0.25 + 40, 9, 21)
    line = S.noise(f.rib * 27, f.S * 0.11 + 500, 9, 6)                     # threads of foam, drawn up out of the trough
    line = E.smooth(0.80, 0.88, line) * E.smooth(0.10, 0.25, f.Q) * (f.th > 25) * E.smooth(262, 205, f.th) * E.smooth(560, 470, Y)
    f.streak = np.maximum(f.streak, 0.62 * (line > 0.3))
    f.tone = np.clip(0.36 * line + tone_of(X, Y, f.Q, f.th, f.soft) + 0.44 * (f.streak - 0.5), 0.02, 0.97)
    f.body, f.lip, f.eye = body(X, Y), lipsheet(X, Y), almond(X, Y)


def sky_and_beach(t):
    X, Y = E.XM, E.YM
    sl = E.mwin(0, 0, 320, 250)
    X, Y = X[sl], Y[sl]
    v = 0.05 + 0.50 * (Y / 300) + 0.10 * (S.fnoise(X, Y * 2, 60, 11) - 0.5)
    t.paint(sl, np.ones(X.shape), rc("sky", np.clip(v, 0, 0.7)))
    for cx, cy, r, seed in ((262, 24, 15, 1), (288, 34, 12, 2), (306, 20, 17, 3), (16, 22, 13, 4), (34, 12, 9, 5), (-2, 30, 10, 6), (311, 74, 11, 7), (296, 80, 7, 8), (150, -2, 9, 9), (166, 0, 7, 9)):
        c = np.hypot((X - cx) * 0.8, Y - cy * ASP) - r - 5 * (S.noise(X, Y, 9, 70 + seed) - 0.5)
        c = np.maximum(c, Y - cy * ASP - r * 0.42)
        lit = np.clip(0.95 - 0.028 * (Y - cy * ASP + r) - 0.016 * (X - cx), 0, 1)
        t.paint(sl, E.aa(c), np.where((lit > 0.62)[..., None], rc("wall", 1.0), rc("sky", np.where(lit > 0.40, 0.75, 0.5))))
    # through the eye: the bay, bright
    hz = 170 * ASP                                                      # the water's edge far off
    e = E.aa(t.f.eye[sl] - 1.5)
    v = 0.42 + 0.44 * np.clip((Y - 120) / 70, 0, 1)
    sun = (150.0, 140 * ASP)
    sd = np.hypot(X - sun[0], Y - sun[1])
    v = v + 0.5 * np.exp(-sd / 15)
    t.paint(sl, e, rc("sky", np.clip(v, 0, 1)))
    for cx, cy, a, b in ((196, 141, 26, 3.6), (214, 138, 17, 4.6), (182, 143, 13, 2.6), (232, 149, 16, 3)):
        q = ((X - cx) / a) ** 2 + ((Y - cy * ASP) / b) ** 2 + 0.8 * (S.noise(X, Y, 5, 3) - 0.5)
        t.paint(sl, e * (q < 1), rc("sky", np.where(Y < cy * ASP, 1.0, 0.75)))
    t.paint(sl, e * E.aa(sd - 6.2), rc("sky", 1.0))
    y = Y / ASP
    # the headland, far and near
    h1 = 157 - 9 * np.exp(-((X - 214) / 20) ** 2) - 14 * np.exp(-((X - 247) / 17) ** 2) - 2 * S.noise(X, X * 0, 5, 14)
    t.paint(sl, e * step(y - h1, 1.6) * (y < 164), rc("head", np.clip(0.75 - 0.05 * (y - h1) + 0.35 * (S.noise(X * 1.5 + y, y, 5, 15) - 0.5), 0, 1)))
    # the beach, a strip of sand with palms, a hut and an umbrella; the bay before it
    bh = 160.2 + 0.018 * (X - 200) + 0.7 * np.sin(X / 9)
    t.paint(sl, e * step(y - bh, 2) * (X > 172 + 3 * np.sin(y)), rc("sand", np.clip(0.95 - 0.10 * (y - bh), 0.3, 1)))
    for px, ph, ln in ((196, 14, -3), (204, 18, 3), (228, 20, -4), (238, 23, 5), (246, 17, 3)):
        base = 162.0
        top = (px + ln, base - ph)
        d = limb(X, Y, [(px, base * ASP), (px + ln * 0.35, (base - ph * 0.55) * ASP), (top[0], top[1] * ASP)], [1.1, 0.8, 0.6])
        t.paint(sl, e * E.aa(d), rc("palm", 0.0))
        for a_ in (-165, -140, -100, -60, -25, 8, 172):
            ca, sa = math.cos(math.radians(a_)), math.sin(math.radians(a_))
            r = 6.2 if ph > 16 else 4.8
            d = limb(X, Y, [(top[0], top[1] * ASP), (top[0] + ca * r * 0.7, top[1] * ASP + sa * r * 0.6), (top[0] + ca * r * 1.25, top[1] * ASP + sa * r * 0.6 + 3.4)], [1.1, 1.2, 0.4])
            t.paint(sl, e * E.aa(d), rc("palm", 0.35 + 0.65 * (a_ in (-140, -165, -100))))
    hut = box(X, Y, 211, 154.5 * ASP, 221, 162 * ASP)
    t.paint(sl, e * E.aa(hut), rc("sand", 0.25))
    t.paint(sl, e * E.aa(poly(X, Y, Tl([(208.5, 155.5), (216, 149.5), (223.5, 155.5)]))), rc("hut", np.where(X < 216, 1.0, 0.2)))
    t.paint(sl, e * E.aa(box(X, Y, 214.5, 157 * ASP, 217.5, 162 * ASP)), rc("palm", 0.0))
    um = np.maximum(ell(X, Y, (187, 159.4 * ASP), 5.4, 4.4), Y - 159.4 * ASP)
    t.paint(sl, e * E.aa(seg(X, Y, (187, 159 * ASP), (188, 164 * ASP)) - 0.5), rc("palm", 0.0))
    t.paint(sl, e * E.aa(um), np.where((np.mod(X - 187 + 60, 3.6) < 1.8)[..., None], rc("hut", 0.6), rc("sky", 1.0)))
    t.f.eyesea = e * step(y - (163.6 + 0.022 * (X - 200) + 0.5 * np.sin(X / 5)) + 2.2 * (X < 172), 2)
    t.paint(sl, t.f.eyesea, rc("sky", 0.25))
    # outside, right of the lip: the open sea, and the channel that goes round the end of the wave
    o = E.mwin(240, 0, 320, 460)
    X, Y = E.XM[o], E.YM[o]
    y = Y / ASP
    hor = 150
    rp = S.ripple(X, Y, 6, 16, 3) + 0.5 * np.exp(-np.abs(y - hor) / 22) + 0.25 * (S.noise(X, Y, 30, 17) - 0.5)
    t.paint(o, step(y - hor, 2), rc("blue", np.where(rp > 0.62, 1.0, np.where(rp > 0.16, 0.5, 0.0))))
    t.paint(o, step(y - hor, 2) * step(hor + 1.4 - y, 2), rc("foam", 0.6))


def glass(t):
    """The still face and roof."""
    f = t.f
    m = E.aa(f.body) * (1 - E.aa(f.eye + 4.8 * (f.streak - 0.5)))
    t.paint(E.FULL, m, rc("sea", f.tone))
    f.glass = m


def lip(t):
    """The thrown sheet: in front of the roof, so it has a shadow, a thick wet edge and a fringe of drops."""
    f = t.f
    sl = E.mwin(0, 0, 320, 250)
    X, Y = E.XM[sl], E.YM[sl]
    fr = S.noise(f.S[sl] * 1.0, f.S[sl] * 0 + 7, 9, 31) * 0.6 + S.noise(f.S[sl], f.S[sl] * 0 + 3, 4, 32) * 0.4
    side = E.sd_poly(X, Y, Tl(LIPIN + [(330, 260), (330, -40), (-40, -40)]))     # < 0 on the outer side of the ragged edge
    rag = side - 9 * (fr - 0.45)
    d = np.maximum(f.body[sl] - 3.0 * (S.noise(X, Y, 5, 33) - 0.6), rag)
    f.lipd, f.rag = d, rag
    for off, a in ((24, 0.36), (12, 0.40), (5, 0.5)):                       # what it throws on the roof behind it
        t.paint(sl, a * np.clip(1 - rag / off, 0, 1) * (rag > 0) * E.aa(f.body[sl]) * (1 - E.aa(f.eye[sl])), rc("sea", 0.02))
    k = np.clip(-rag / 26, 0, 1)
    v = 0.92 - 0.30 * k + 0.34 * (f.streak[sl] - 0.5) + 0.22 * E.smooth(3.5, 0, -rag) + 0.14 * E.smooth(6, 0, -f.body[sl])
    v = v - 0.10 * E.smooth(80, 130, Y) * (X > 200)
    f.lipv = np.clip(v, 0.3, 1.12)
    t.paint(sl, E.aa(d), np.where((f.lipv > 0.97)[..., None], rc("wall", np.clip(f.lipv * 1.3 - 0.45, 0, 1)), rc("sea", f.lipv)), cover=False)
    # drops flung off the fringe, and the feather blown back off the crest by the wind from the land
    n = S.hash2(np.floor(X / 1.5), np.floor(Y / 1.5), 41)
    for i in range(70):
        h = lambda q: float(S.hash2(np.float64(i), np.float64(q), 77))        # noqa: E731
        k_ = int(h(1) * (len(LIPIN) - 1))
        cx, cy = LIPIN[k_]
        if cy > 190:
            continue
        r = 0.7 + 1.5 * h(4) ** 2
        cy = cy * ASP + 3 + 20 * h(3) ** 1.6
        dd = np.hypot((X - cx - 4 * (h(2) - 0.5)) * 1.25, Y - cy) - r
        t.paint(sl, E.aa(dd - 0.6) * 0.8, rc("sea", 0.3))
        t.paint(sl, E.aa(dd), rc("wall", 1.0))
    drop = (rag > 0) & (rag < 16) & (n > 0.80 + 0.012 * rag) & (S.noise(X, Y, 10, 42) > 0.42) & (E.aa(f.eye[sl]) < 0.5)
    t.paint(sl, drop * 1.0, rc("foam", 0.9))


def spray(t):
    """The feather: the wind off the land blows the top of the wave back over itself, up and to the left."""
    sl = E.wwin(0, 0, 320, 120)
    X, Y = E.XW[sl], E.YW[sl]
    C_ = Tl(CREST)
    d, s = E.pline_st(X, Y, C_)
    up = half(t.f.body, sl) > 0
    th = np.radians(-158)
    a, b = X * math.cos(th) + Y * math.sin(th), -X * math.sin(th) + Y * math.cos(th)
    n = 0.55 * S.noise(a * 0.45, b * 1.9, 9, 45) + 0.45 * S.noise(a * 0.7, b * 2.3, 4, 46)
    gust = 9 + 24 * S.noise(s, s * 0 + 5, 38, 47) * np.exp(-((s - 190) / 130) ** 2)
    k = 1 - d / gust
    m = up & (k > 0) & (n + 0.62 * k > 0.80) & (S._B[(np.arange(Y.shape[0])[:, None]) % 4, np.arange(320)[None] % 4] < 0.42 + 0.9 * k)
    t.f.spray = (sl, m, a / 40 + 0.7 * S.noise(X, Y, 16, 48), np.clip(0.25 + k, 0, 1))


def foamfield(X, Y):
    """The white water: > 0 in it. It falls at the right, rolls down and left across the table."""
    P = [(272, 206, 13), (264, 246, 24), (240, 306, 40), (196, 356, 45), (122, 386, 38), (44, 392, 30), (-20, 386, 26)]
    best = np.full(X.shape, -9.0, np.float32)
    for (x0, y0, w0), (x1, y1, w1) in zip(P, P[1:]):
        a, b = E.T((x0, y0)), E.T((x1, y1))
        vx, vy = b[0] - a[0], b[1] - a[1]
        u = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
        d = np.hypot(X - a[0] - u * vx, Y - a[1] - u * vy)
        best = np.maximum(best, 1 - d / (w0 + (w1 - w0) * u))
    a, b = E.T((196, 404)), E.T((300, 430))                               # and trails of it, lying about on the water
    u = np.clip(((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1])) / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2), 0, 1)
    d = np.hypot(X - a[0] - u * (b[0] - a[0]), Y - a[1] - u * (b[1] - a[1]))
    return np.maximum(best, 0.12 - 0.35 * d / 16)


def foam(t):
    f = t.f
    sl = E.wwin(0, 190, 320, 470)
    X, Y = E.XW[sl], E.YW[sl]
    D = foamfield(X, Y)
    wx, wy = X + 15 * S.noise(X, Y, 15, 50), Y + 13 * S.noise(X, Y, 13, 49)
    big1, _ = S.cells(wx, wy, 25, 151)
    sm1, _ = S.cells(wx, wy, 13, 52)
    lob = 0.62 * np.sqrt(np.clip(1 - big1 ** 2, 0, 1)) + 0.38 * np.sqrt(np.clip(1 - sm1 ** 2, 0, 1))      # heads on heads
    gy, gx = np.gradient(lob, 1.2, 1.0)
    lit = -(gx * -0.55 + gy * -0.83) * -1
    v = 0.56 + 7.5 * lit + 0.9 * (lob - 0.78) + 0.10 * np.clip(D, 0, 1) - 0.16 * E.smooth(0.72, 1.0, sm1) + 0.30 * (S.noise(X, Y, 3.2, 53) - 0.5)
    edge = D + 0.42 * (lob - 0.42) + 0.10 * (S.noise(X, Y, 4, 53) - 0.5) + 0.9 * (S.noise(X, Y, 8, 153) - 0.6) * E.smooth(285, 235, Y)
    m = edge > 0.16
    ln = S.cells(X + 7 * S.noise(X, Y, 14, 59), Y * 1.25, 13, 54)
    ln = 1 - (ln[1] - ln[0]) / (0.10 + 0.95 * np.clip(edge + 0.36, 0, 0.5))
    lower = E.smooth(-10, 26, (Y - 316) + 0.62 * (X - 200))
    thin = (edge > -0.40) & (edge <= 0.16) & (ln > 0.45) & (lower > S.noise(X, Y, 9, 56) * 0.9 + 0.1)
    f.foamm, f.foamD = np.zeros((640, 320), bool), np.full((640, 320), -9.0, np.float32)
    f.foamm[sl] = m | thin
    f.foamD[sl] = edge
    dist = np.hypot(X - 284, Y - 250)
    ph = -big1 * 0.8 + dist / 80.0 + 0.5 * S.noise(X, Y, 30, 55)

    def fn(p, v):
        g = 0.5 + 0.5 * math.cos(TAU * (p - 0.1))
        return K.grad([(26, 112, 124), (92, 176, 180), (172, 220, 214), (226, 246, 240), (255, 255, 255), (255, 255, 255)], 0.86 * v + 0.26 * g - 0.10)
    f.foamrun = (sl, m | thin, ph, np.where(thin & ~m, 0.55, np.clip(v, 0, 1)), fn)
    # its shadow on the glass
    M = E.mwin(0, 190, 320, 470)
    up = np.repeat(np.repeat(np.clip((edge + 0.12) * 4, 0, 1), 2, 0), 2, 1)
    t.paint(M, 0.40 * slide(up, 4, 10) * E.aa(f.body[M]), rc("sea", 0.0))


# ==================================================================================== figures ==
INK = (0.015, 0.03, 0.07)
seg, ell, box, poly = E.sd_seg, E.sd_ell, E.sd_box, E.sd_poly


def limb(X, Y, pts, r):
    """A bent tube through pts; r one radius or one a point."""
    r = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    d = np.full(X.shape, 1e3, np.float32)
    for a, b, p, q in zip(pts, pts[1:], r, r[1:]):
        vx, vy = b[0] - a[0], b[1] - a[1]
        u = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(vx * vx + vy * vy, 1e-6), 0, 1)
        d = np.minimum(d, np.hypot(X - a[0] - u * vx, Y - a[1] - u * vy) - (p + (q - p) * u))
    return d


class Fig:
    """A figure built back to front out of distance fields: a dark outline, and light from the upper left in the
    three or four tones of a ramp."""
    def __init__(self, X, Y):
        self.X, self.Y = X, Y
        self.rgb = np.zeros(X.shape + (3,), np.float32)
        self.al = np.zeros(X.shape, np.float32)

    def add(self, d, ramp, v=0.62, w=6.0, amp=0.42, line=1.25, ink=INK, clip=None, lo=0.0):
        d = np.asarray(d, np.float32)
        if clip is not None:
            d = np.maximum(d, clip)
        gy, gx = np.gradient(d, E.DY, E.DX)
        n = np.hypot(gx, gy) + 1e-6
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * np.clip(1 + d / w, 0, 1) ** 0.8
        if line:
            o = E.aa(d - line)
            self.rgb = mix(self.rgb, ink, o)
            self.al = np.maximum(self.al, o)
        a = E.aa(d)
        self.rgb = mix(self.rgb, rc(ramp, np.clip(v + amp * lit, lo, 1)), a)
        self.al = np.maximum(self.al, a)
        return d

    def flat(self, d, ramp, v, a=1.0, clip=None):
        """Marks on what is there: no outline."""
        if clip is not None:
            d = np.maximum(d, clip)
        k = E.aa(d) * a
        self.rgb = mix(self.rgb, rc(ramp, v) if isinstance(ramp, str) else ramp, k)

    def dark(self, d, ramp, v=0.0, a=1.0, soft=2.0, clip=None):
        k = np.clip(1 - d / soft, 0, 1) * a
        if clip is not None:
            k = k * E.aa(clip)
        self.rgb = mix(self.rgb, rc(ramp, v), k)

    def out(self):
        return self.rgb, self.al


# ---------------------------------------------------------------------------------------- Dutch --
DX, DY0 = 160.0, 513 * ASP                                             # the middle of his face, true units


def dutch_body(X, Y):
    """Arms up to the camera, a belly, frog's legs down to the two ankles the flippers turn on."""
    x, y = X - DX, Y - DY0
    g = Fig(X, Y)
    for s in (-1, 1):                                                   # legs: shin, knee, thigh
        shin = limb(x, y, [(s * 45, 66), (s * 54, 88)], [8.2, 6.4])
        g.add(shin, "skin", 0.58)
        for k in range(5):
            hx, hy = s * (46 + k * 1.6 + (k % 2) * 3 - 2), 70 + k * 3.4
            g.flat(seg(x, y, (hx, hy), (hx + s * 1.6, hy + 1.8)) - 0.35, "hair", 0.35, clip=shin)
        th = g.add(limb(x, y, [(s * 17, 78), (s * 43, 64)], [15, 10.5]), "navy", 0.50, w=9)
        hem = np.abs(seg(x, y, (s * 36, 50), (s * 41, 80))) - 1.7
        g.flat(hem, "yellow", 0.72, clip=th)
        kn = g.add(ell(x, y, (s * 46, 63.5), 8.8, 8.4), "skin", 0.64)
        g.dark(np.abs(np.hypot(x - s * 46, y - 60) - 5.2) - 0.1, "skin", 0.2, 0.6, 1.2, clip=np.maximum(kn, 62 - y))
    g.add(ell(x, y, (0, 78), 27, 13), "navy", 0.40, w=10)
    # the arms go up to the housing's grips
    for s in (-1, 1):
        fore = limb(x, y, [(s * 61, 20), (s * 71, 2), (s * 79, -42)], [7.4, 7.0, 4.6])
        g.add(fore, "skin", 0.60)
        for k in range(6):
            hx, hy = s * (68 + k * 1.7 + (k % 2) * 3 - 1), 8 - k * 7.4
            g.flat(seg(x, y, (hx, hy), (hx + s * 0.8, hy - 2.2)) - 0.35, "hair", 0.40, clip=fore)
        up = g.add(limb(x, y, [(s * 27, 36), (s * 60, 19)], [11.5, 7.4]), "skin", 0.62)
        sl = g.add(limb(x, y, [(s * 24, 38), (s * 43, 28.5)], [13.5, 10.6]), "navy", 0.52, w=9)
        g.flat(np.abs(seg(x, y, (s * 40, 18), (s * 47, 40))) - 1.6, "yellow", 0.72, clip=sl)
    skin = g.add(ell(x, y, (0, 60), 31, 23), "skin", 0.70, w=16, amp=0.38)       # the belly that will not stay in
    g.flat(ell(x, y, (0.5, 74.5), 2.6, 1.7), "skin", 0.0)
    for k in range(7):
        g.flat(seg(x, y, (-1 + (k % 3), 66 - k * 0.1 + k), (0.4 + (k % 2), 67.4 + k)) - 0.3, "hair", 0.35, clip=skin)
    chest = np.maximum(np.minimum(ell(x, y, (0, 50), 35, 24), ell(x, y, (0, 40), 32, 18)), y - 66 + 0.0062 * x * x)
    ch = g.add(chest, "navy", 0.55, w=16, amp=0.5)
    for s in (-1, 1):
        fl = np.maximum(np.abs(x - s * (27 - 0.06 * (y - 50))) - 4.0 + 0.10 * (y - 34), 34 - y)
        g.flat(fl, "yellow", np.clip(0.80 - 0.12 * s - 0.012 * (y - 50), 0, 1), clip=ch + 1.2)
    g.flat(np.abs(x) - 0.7, "wall", 0.45, clip=np.maximum(ch + 1, 36 - y))         # the zip
    g.flat(np.abs(y - 66 + 0.0062 * x * x + 1.3) - 0.7, "navy", 1.0, clip=ch + 1.0)
    g.add(ell(x, y, (0, 41), 1.8, 3.2), "yellow", 0.9, line=0.8)
    for s in (-1, 1):
        hand(g, x, y, s)
    return g.out()


def hand(g, x, y, s):
    """Four fingers over a grip, and a thumb."""
    for k in range(4):
        yy = -62 + k * 5.2
        g.add(limb(x, y, [(s * 86, yy + 1), (s * 75.5, yy)], [2.9, 2.6]), "skin", 0.66, w=3)
    g.add(limb(x, y, [(s * 82, -42), (s * 74, -39)], [3.8, 2.8]), "skin", 0.70, w=3)


def dutch_head(pose):
    """sighting | delighted | breath"""
    def fn(X, Y):
        x, y = X - DX, Y - DY0
        g = Fig(X, Y)
        puff = pose == "breath"
        jaw = ell(x, y, (0, 7), 20.5, 21)
        if pose == "delighted":
            jaw = np.minimum(jaw, ell(x, y, (0, 13), 19.5, 19))
        neck = g.add(ell(x, y, (0, 28), 17, 10), "skin", 0.38)
        for s in (-1, 1):                                               # straps behind the jaw
            g.add(limb(x, y, [(s * 21, 6), (s * 14, 25), (0, 30)], 1.7), "wall", 0.18, line=0.9)
        fc = g.add(jaw, "skin", 0.68, w=11, amp=0.40)
        g.dark(np.hypot(x, y - 30) - 7, "skin", 0.28, 0.5, 5, clip=fc)
        # cheeks
        for s in (-1, 1):
            if puff:
                continue
            else:
                yy = 8.5 if pose == "sighting" else 6.5
                g.dark(np.hypot(x - s * 13.2, (y - yy) * 1.1) - 2.6, "red", 0.84, 0.66, 3.6, clip=fc)
        # eyes
        look = dict(sighting=(-0.6, -2.0), delighted=(0, -1.7), breath=(0, 0.2))[pose]
        for s in (-1, 1):
            cx, cy = s * 8.3, -2.2
            if pose == "sighting" and s > 0:                            # the shut one, all wrinkles
                g.dark(ell(x, y, (cx, cy + 0.6), 6, 4.2), "skin", 0.36, 0.7, 2)
                g.flat(limb(x, y, [(cx - 5, cy + 1.2), (cx, cy - 0.2), (cx + 5.2, cy + 1.6)], 0.95), INK, 0)
                for q in (-1, 0, 1):
                    g.flat(seg(x, y, (cx + 6.0, cy + 1 + q * 1.4), (cx + 9.2, cy + 0.8 + q * 3.2)) - 0.42, "skin", 0.12)
                continue
            big = {"sighting": 1.10, "delighted": 1.12, "breath": 1.32}[pose]
            g.add(ell(x, y, (cx, cy), 5.0 * big, 5.2 * big), "wall", 0.94, line=1.1, amp=0.12)
            pr = 1.7 if puff else 2.7
            if not puff:
                g.flat(np.hypot(x - cx - look[0], y - cy - look[1]) - pr - 0.9, "blue", 0.55)
            g.flat(np.hypot(x - cx - look[0], y - cy - look[1]) - pr, INK, 0)
            g.flat(np.hypot(x - cx - look[0] + 1.2, y - cy - look[1] + 1.2) - 0.8, "wall", 1.0)
            if pose == "delighted":                                     # lower lids pushed up by the grin
                g.flat(np.maximum(ell(x, y, (cx, cy + 8.6), 7.6, 5.0), 0 * x), "skin", 0.80)
                g.flat(np.abs(ell(x, y, (cx, cy + 8.6), 7.6, 5.0)) - 0.4, "skin", 0.12, clip=y - cy - 5.4)
        # mouth, under the moustache
        if pose == "delighted":
            m = np.maximum(ell(x, y, (0, 15), 13.6, 12.0), 15 - y)
            g.add(m, "red", 0.10, amp=0.05)
            g.flat(np.maximum(m + 1.0, y - 19.6), "wall", 1.0)
            g.flat(ell(x, y, (0, 26), 7, 4), "red", 0.86, clip=m + 1)
        elif pose == "sighting":
            g.flat(limb(x, y, [(-5, 21.6), (1, 22.6), (6, 21.0)], 0.8), INK, 0)
            g.add(ell(x, y, (8.0, 22.2), 3.0, 2.6), "red", 0.88, line=0.9)            # tongue out, for care
        else:
            g.add(ell(x, y, (0, 21.6), 3.4, 2.7), "red", 0.72, line=1.0)
        # brows
        by = dict(sighting=(-9.6, -7.2), delighted=(-11.8, -11.8), breath=(-11.4, -11.4))[pose]
        for s, b in ((-1, by[0]), (1, by[1])):
            tilt = {"sighting": 1.2 * s, "delighted": 1.6, "breath": -2.4}[pose]
            g.add(limb(x, y, [(s * 3.6, b + 1 - tilt * 0.4), (s * 9, b - 1.2), (s * 14.4, b + 1.6 + (tilt if s > 0 or pose != "sighting" else 0))], [1.9, 2.4, 1.2]), "wall", 0.72, line=0.9, w=3)
        # the helmet: yellow, a white band over the top, and a life of being hit by boards
        cap = np.maximum(ell(x, y, (0, -8.5), 27.0, 21.0), y + 11.0 - 0.0105 * x * x)
        pads = np.minimum(limb(x, y, [(-23.6, -7), (-23.2, 7.5)], 4.6), limb(x, y, [(23.6, -7), (23.2, 7.5)], 4.6))
        g.add(pads, "yellow", 0.58, w=4)
        for s in (-1, 1):
            g.flat(np.hypot(x - s * 23.4, y - 4) - 1.5, "wall", 0.1)
        h = g.add(cap, "yellow", 0.74, w=15, amp=0.50)
        g.flat(np.abs(x) - 6.8 + 0.05 * (y + 28), INK, 0, clip=h)
        g.flat(np.abs(x) - 5.7 + 0.05 * (y + 28), "wall", np.clip(0.98 - 0.022 * np.abs(x + 2.5) - 0.010 * (y + 30), 0, 1), clip=h + 0.4)
        g.flat(np.abs(y + 11.0 - 0.0105 * x * x + 2.4) - 0.8, "yellow", 0.10, clip=h)
        g.flat(np.abs(y + 11.0 - 0.0105 * x * x + 0.7) - 1.0, "wall", 0.12, clip=h + 0.2)
        for ax, ay, bx, by_ in ((-20, -17, -14, -19), (-19, -15, -16, -16), (13, -22, 18, -19), (12, -17, 14, -14), (-3, -24, 1, -21)):
            g.flat(seg(x, y, (ax, ay), (bx, by_)) - 0.45, "yellow", 0.22)
        g.flat(ell(x, y, (-13, -21), 4.6, 2.2), "wall", 1.0, 0.9)
        # the moustache: two great white wings that hang, or fly up when he is happy, or hide behind his cheeks
        wing = dict(sighting=[(0, 9), (7, 8.4), (15, 10.8), (22, 16), (27, 23.5), (20, 22), (13, 20.0), (6, 18.6), (0, 15.6)],
                    delighted=[(0, 9), (7, 8.0), (15, 8.6), (22, 5), (27.5, -3), (26.5, 8), (20, 15.0), (12, 16.6), (6, 16.4), (0, 14.4)],
                    breath=[(0, 9), (5, 9), (10, 10.6), (13, 15), (12, 20), (8, 19.6), (4, 18.4), (0, 15.6)])[pose]
        for s in (-1, 1):
            w = g.add(poly(x, y, spline([(s * a, b) for a, b in wing], 6)), "wall", 0.76, w=7, amp=0.42, line=1.3)
            for k in range(4):                                          # combed
                f0, f1 = 0.24 + 0.17 * k, 0.30 + 0.15 * k
                top, bot = wing[:len(wing) // 2 + 1], wing[:len(wing) // 2 - 1:-1]
                q = [(s * (a[0] + (b[0] - a[0]) * f), a[1] + (b[1] - a[1]) * f) for a, b, f in zip(top, bot, (f0, f0, f1, f1, 0.5))]
                g.flat(limb(x, y, q[1:], 0.40), "wall", 0.36, clip=w + 0.7)
        n = g.add(ell(x, y, (0, 6.0), 6.4, 6.0), "skin", 0.78, w=6, amp=0.42)
        g.dark(np.hypot(x - 0.5, y - 7.6) - 1.5, "red", 0.88, 0.5, 4, clip=n)
        g.flat(ell(x, y, (-2.2, 3.4), 1.6, 1.1), "wall", 1.0, 0.85)
        if puff:                                                        # and all the air he has, over the straps
            for s in (-1, 1):
                c = g.add(ell(x, y, (s * 21.5, 12.0), 13.5, 13.0), "skin", 0.76, w=11, amp=0.42)
                g.dark(np.hypot(x - s * 22, y - 13) - 3.5, "red", 0.86, 0.70, 6, clip=c)
                g.flat(ell(x, y, (s * 21.5 - 5, 5.0), 3.0, 1.8), "wall", 1.0, 0.85)
        return g.out()
    return fn


# --------------------------------------------------------------------------------------- the Kid --
# joints, true units from the middle of his board: hip, chest, head, then knee+foot and elbow+hand, back and front
POSES = {
    "trim": dict(tilt=-7, hip=(-5, -17), chest=(1, -31), head=(7, -42), legs=[(-15, -14), (-15, -4), (8, -18), (12, -5)], arms=[(-12, -33), (-23, -40), (13, -30), (24, -35)]),
    "cutback": dict(tilt=27, hip=(3, -17), chest=(-9, -28), head=(-14, -39), legs=[(16, -12), (13, 1), (-7, -17), (-13, -10)], arms=[(-1, -36), (10, -45), (-21, -24), (-31, -17)]),
    "climb": dict(tilt=-38, hip=(-8, -14), chest=(-6, -29), head=(1, -39), legs=[(-19, -6), (-14, 6), (5, -18), (10, -11)], arms=[(-18, -27), (-28, -21), (6, -33), (17, -41)]),
    "hang": dict(tilt=-4, hip=(15, -26), chest=(9, -42), head=(12, -54), legs=[(16, -14), (18, -4), (22, -15), (24, -5)], arms=[(-3, -37), (-12, -29), (20, -37), (28, -28)]),
    "fall": dict(tilt=64, hip=(-2, -22), chest=(-14, -14), head=(-24, -7), legs=[(9, -32), (6, -46), (12, -22), (25, -30)], arms=[(-22, -25), (-34, -30), (-13, 1), (-23, 10)]),
}


def kid(pose, at, big=1.0, ghost=False):
    """The surfer. at: the middle of his board (x, line)."""
    P = POSES[pose]

    def fn(X, Y):
        x, y = (X - at[0]) / big, (Y - at[1] * ASP) / big
        g = Fig(X, Y)
        a = math.radians(P["tilt"])
        ox, oy = (16, -4) if pose == "fall" else (0, 0)
        u, v = (x - ox) * math.cos(a) + (y - oy) * math.sin(a), -(x - ox) * math.sin(a) + (y - oy) * math.cos(a)
        L, W = 31.0, 5.4
        w = W * np.sqrt(np.clip(1 - (np.abs(u + 3) / (L + 3 * np.sign(u + 3))) ** 2.6, 0, 1))
        bd = np.maximum(np.abs(v + 0.004 * u * u - 1) - w, np.abs(u) - L)
        if pose != "fall" and not ghost:                                # the water he throws off his tail
            for k in range(13):
                h = float(S.hash2(np.float64(k), np.float64(len(pose)), 9))
                g.add(np.hypot(u + 24 + k * 2.7, v - 4.5 + (4 + k * 0.55) * (h - 0.62)) - 3.2 + 0.17 * k, "wall", 1.0, w=3, amp=0.36, line=0, lo=0.6)
        for q in (-20, -25):                                            # fins under the tail
            g.add(limb(u, v, [(q, 4), (q - 3, 9)], [2.2, 0.8]), "navy", 0.5, line=0.8)
        b = g.add(bd * 0.8, "wall", 0.92, w=4, amp=0.35, line=1.2)
        g.flat(np.abs(v + 0.004 * u * u - 0.6) - 0.6, "red", 0.4, clip=b + 0.6)
        for c, rp, vv in ((10, "red", 0.66), (15, "yellow", 0.8), (20, "red", 0.66)):
            g.flat(np.abs(u - c - 0.2 * v) - 1.9, rp, vv - 0.05 * v, clip=b + 0.5)
        hip, ch, hd = P["hip"], P["chest"], P["head"]
        l, r = P["legs"], P["arms"]

        def leg(k, f, v0):
            dx = 5 if pose != "fall" else 3
            g.add(limb(x, y, [k, f, (f[0] + dx, f[1] + 0.6)], [2.9, 2.2, 1.7]), "skin", v0, w=3, line=1.0)
            g.add(limb(x, y, [hip, (hip[0] + (k[0] - hip[0]) * 1.02, hip[1] + (k[1] - hip[1]) * 1.02)], [4.3, 3.9]), "red", v0 + 0.05, w=4, line=1.0)
            g.flat(np.hypot(x - hip[0] - (k[0] - hip[0]) * 0.55, y - hip[1] - (k[1] - hip[1]) * 0.55) - 1.5, "yellow", 0.95)
        g.add(limb(x, y, [ch, r[0], r[1]], [2.6, 2.2, 1.6]), "skin", 0.44, w=3, line=1.0)
        leg(l[0], l[1], 0.42)
        g.add(limb(x, y, [hip, ch], [4.0, 5.4]), "skin", 0.62, w=6, line=1.0)
        leg(l[2], l[3], 0.60)
        g.add(limb(x, y, [ch, r[2], r[3]], [2.8, 2.2, 1.7]), "skin", 0.66, w=3, line=1.0)
        hx, hy = hd
        s = -1 if pose in ("cutback", "fall") else 1
        g.add(limb(x, y, [(hx - s * 5, hy - 3), (hx - s * 9.0, hy + 1.5), (hx - s * 12, hy + 0.5)], [4.6, 3.0, 1.0]), "hair", 0.66, w=5, line=1.0)
        g.add(ell(x, y, (hx, hy), 5.6, 6.4), "skin", 0.70, w=5, line=1.0)
        g.add(np.maximum(ell(x, y, (hx - s * 1.2, hy - 2.6), 7.0, 6.0), y - hy + 1.2 + s * (x - hx) * 0.16), "hair", 0.86, w=5, line=1.0)
        ey = hy + 0.2
        g.flat(np.hypot(x - hx - s * 3.0, y - ey) - 0.95, INK, 0)
        g.flat(np.hypot(x - hx + s * 0.4, y - ey) - 0.8, INK, 0)
        if pose == "fall":
            g.flat(ell(x, y, (hx + s * 1.6, hy + 3.4), 1.7, 1.9), INK, 0)
        else:
            g.flat(limb(x, y, [(hx - s * 0.4, hy + 3.0), (hx + s * 2, hy + 3.7), (hx + s * 3.8, hy + 2.4)], 0.6), "wall", 1.0)
        rgb, al = g.out()
        if ghost:
            v = lum(rgb)
            rgb = np.where((v < 0.09)[..., None], rc("foam", 0.5), rc("foam", np.clip(0.55 + 0.6 * v, 0, 1)))
            iy, ix = np.floor(Y / 1.2).astype(int), np.floor(X).astype(int)
            al = al * ((ix + iy) % 2 + (v < 0.09) > 0)
        return rgb, al
    return fn


def rough(t):
    fields(t)
    sky_and_beach(t)
    glass(t)
    lip(t)
    spray(t)
    foam(t)


# ================================================================================ the program ==
def half(a, sl):
    """A master field at world resolution, in a world window."""
    m = a[slice(sl[0].start * 2, sl[0].stop * 2), slice(sl[1].start * 2, sl[1].stop * 2)]
    return m.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2).mean((1, 3))


def f_face(p, v):
    base = K.grad(SEA, 0.02 + 0.95 * v)
    g = max(0, 1 - p / 0.34) ** 1.5 if p > 0.04 else 0.4
    d = max(0, 1 - abs(p - 0.90) / 0.12)
    c = K.lerp(base, K.lerp((60, 190, 160), (246, 255, 232), v), g * (0.35 + 0.6 * v))
    return K.lerp(c, SEA[0], d * 0.35)


def f_lip(p, v):
    base = K.grad([(30, 150, 104), (104, 206, 130), (190, 238, 168), (255, 255, 255)], v)
    g = max(0, 1 - p / 0.4) ** 1.3
    d = max(0, 1 - abs(p - 0.80) / 0.2)
    return K.lerp(K.lerp(base, (255, 255, 255), 0.85 * g), (16, 124, 96), 0.45 * d * (1 - 0.6 * v))


def f_spray(p, v):
    g = 0.5 + 0.5 * math.cos(TAU * p)
    return K.lerp((112, 180, 236), (255, 255, 255), min(1, 0.15 + 0.35 * v + 0.6 * g))


def f_bay(p, v):
    return K.lerp((36, 146, 178), (236, 255, 246), max(0, 1 - p / 0.35) * 0.9)


def f_low(p, v):
    base = K.grad([(0, 62, 88), (6, 112, 126), (50, 164, 154), (170, 232, 206)], v)
    g = max(0, 1 - p / 0.3) ** 1.3
    d = max(0, 1 - abs(p - 0.86) / 0.16)
    return K.lerp(K.lerp(base, (240, 255, 244), g * (0.12 + 0.75 * v)), (0, 50, 84), 0.4 * d)


def waters(t):
    f = t.f
    sl, m, ph, v, fn = f.foamrun
    x, y = E.XW[sl], E.YW[sl]
    out = (half(f.body, sl) > 0.5) & (x > 270) & ~m & (S.noise(x * 2.6 + 3 * np.sin(y / 19), y * 0.35, 9, 57) > 0.68)
    t.water("foam", sl, m | out, np.where(out, -y / 46 + S.noise(x * 2, y * 0.2, 9, 58), ph), np.where(out, 0.0, v), fn, 8, 4, ms=95, blend=0.35)
    sl = E.wwin(0, 0, 320, 440)
    liplab = half(E.aa(f.lipd), E.wwin(0, 0, 320, 250)) > 0.5
    stk, tone = half(f.streak, sl), half(f.tone, sl)
    m = (half(f.glass, sl) > 0.6) & (stk > 0.45)
    m[:250] &= ~liplab
    m &= E.YW[sl] < 424 * ASP + 14 * S.noise(E.XW[sl], E.YW[sl], 14, 60)
    ph = half(f.S, sl) / 104.0 + 1.6 * half(f.wander, sl)
    t.water("face", sl, m, ph, (tone - 0.02) / 0.95, f_face, 12, 4, ms=75, blend=0.55)
    t.zone = "top"
    s2 = E.wwin(0, 0, 320, 200)
    ph = half(f.S, s2) / 62.0 + 1.1 * half(f.wander, s2)
    t.water("lip", s2, liplab[:200], ph, np.clip((half(f.lipv, s2) - 0.45) / 0.6, 0, 1), f_lip, 10, 4, ms=60, blend=0.55)
    sl, m, ph, v = f.spray
    t.water("spray", sl, m, ph, v, f_spray, 8, 2, ms=70)
    s4 = E.wwin(0, 0, 320, 200)
    m = np.zeros((200, 320), bool)
    m[:] = half(np.pad(f.eyesea, ((0, 1280 - f.eyesea.shape[0]), (0, 0))), s4) > 0.5
    t.water("bay", s4, m & ~liplab[:200], E.YW[s4] / 7.0 + 0.03 * E.XW[s4] + 0.8 * S.noise(E.XW[s4], E.YW[s4] * 3, 9, 49), np.zeros(m.shape), f_bay, 8, 1, ms=130)
    t.zone = "low"
    s3 = E.wwin(0, 424, 320, 640)
    X, Y = E.XW[s3], E.YW[s3]
    lv = 0.30 + 0.45 * S.caustic(X, Y, 19, 61) + 0.24 * (S.fnoise(X, Y, 50, 62) - 0.5) + 0.35 * S.lace(X, Y, 15, 63, 0.4) * np.clip(1 - (Y - 508) / 90, 0, 1)
    lv = lv - 0.42 * half(f.shade, s3)
    solid = np.zeros((216, 320), bool)
    solid |= t.cover_w()[s3] > 0.5
    ring = grow(solid, 3) & ~solid
    lv = np.where(ring & (S.noise(X, Y, 7, 66) > 0.24), 0.98, lv)
    t.water("low", s3, np.ones(X.shape, bool), X / 84 - Y / 200 + 0.9 * S.noise(X, Y, 46, 64), np.clip(lv, 0, 1), f_low, 12, 4, ms=95)
    t.zone = None


def finn(X, Y, c, tip):
    """One of Dutch's fins: red rails, white blade, ribs, two water slots and a heel strap. It spreads like a fan."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s = (X - c[0]) * ux + (Y - c[1]) * uy
    q = -(X - c[0]) * uy + (Y - c[1]) * ux
    f = np.clip(s / L, 0, 1)
    half_ = 7.2 + 8.0 * E.smooth(0.30, 1.0, f)
    d = np.maximum(np.abs(q) - half_, np.maximum(-s - 6.4, s - L - 7.0 + 0.030 * q * q))
    d = np.where(s < 0, np.hypot(s, q) - 7.0, d)
    lit = -q * np.sign(ux if abs(ux) > 0.15 else 1) / half_
    rgb = rc("wall", np.clip(0.86 + 0.18 * lit, 0, 1))
    red = rc("red", np.clip(0.60 + 0.34 * lit, 0, 1))
    m = (np.abs(q) > half_ - 3.0) | (s < L * 0.40)
    rgb = np.where(m[..., None], red, rgb)
    for k in (-0.46, 0.0, 0.46):
        rib = (np.abs(q - k * half_) < 0.62) & (s > L * 0.42)
        rgb = np.where(rib[..., None], rc("red", 0.62), rgb)
    end = (np.abs(s - L * 0.40 - 0.05 * q * q) < 0.8) & (np.abs(q) < half_ - 2.4)
    rgb = np.where(end[..., None], rc("red", 0.05), rgb)
    slot = np.minimum(np.hypot((s - L * 0.29) / 2.4, (q - 3.0)), np.hypot((s - L * 0.29) / 2.4, (q + 3.0))) - 1.2
    rgb = np.where((slot < 0)[..., None], INK, rgb)
    foot = np.hypot((s + 0.4) / 1.25, q / 0.92) - 4.2
    rgb = np.where((foot < 1.1)[..., None], rc("red", 0.0), rgb)
    rgb = np.where((foot < 0)[..., None], rc("skin", np.clip(0.72 + 0.3 * lit, 0, 1)), rgb)
    rgb = np.where(((np.abs(s + 2.6) < 0.9) & (np.abs(q) < 6))[..., None], INK, rgb)
    return d, np.clip(rgb, 0, 1).astype(np.float32)


# ======================================================================== things on the water ==
def grow(m, k):
    for _ in range(k):
        n = m.copy()
        n[1:] |= m[:-1]
        n[:-1] |= m[1:]
        n[:, 1:] |= m[:, :-1]
        n[:, :-1] |= m[:, 1:]
        m = n
    return m


def prop(t, win, fn, by=(5, 7), dark=1.0, wall=True):
    """Something solid afloat: painted as a figure, its shadow on whatever moves under it."""
    g = Fig(E.XM[win], E.YM[win])
    fn(g, g.X, g.Y)
    rgb, al = g.out()
    big = E.mwin(win[1].start / 2 - 1, win[0].start / 2 - 1, win[1].stop / 2 + by[0] + 2, win[0].stop / 2 + by[1] + 2)
    a = np.zeros((big[0].stop - big[0].start, big[1].stop - big[1].start), np.float32)
    oy, ox = win[0].start - big[0].start + by[1] * 2, win[1].start - big[1].start + by[0] * 2
    q = a[oy:oy + al.shape[0], ox:ox + al.shape[1]]
    q[:] = al[:q.shape[0], :q.shape[1]]
    np.maximum(t.f.shade[big], a * dark, out=t.f.shade[big])
    t.f.things.append((win, rgb, al, wall))


def set_props(t):
    M = t.f.shade * (t.cover < 0.5)
    t.rgb += (rc("sea", 0.03) - t.rgb) * (0.55 * M)[..., None]
    for win, rgb, al, wall in t.f.things:
        t.paint(win, al, rgb, cover=True, wall=wall)


def floats(t, pts, first=0, pitch=11.0, r=3.6):
    """The table's rail: a lane rope, red and white floats threaded on it."""
    P = Tl(pts)
    win = E.bwin(pts, 8)

    def fn(g, X, Y):
        d, s = E.pline_st(X, Y, P)
        g.add(d - 1.3, "hair", 0.75, w=2, line=1.0)
        n = np.floor(s / pitch)
        u = (s / pitch - n - 0.5) * pitch
        c = np.hypot(np.maximum(np.abs(u) - 2.6, 0), d) - r + 0.2 * np.maximum(np.abs(u) - 2, 0)
        k = (n + first) % 3
        g.add(np.where(k == 0, c, 9), "red", 0.66, w=3.4, amp=0.5, line=1.1)
        g.add(np.where(k > 0, c, 9), "wall", 0.80, w=3.4, amp=0.45, line=1.1)
    prop(t, win, fn, by=(4, 5))


def reefhead(t, pts, seed, star, ramp="rock"):
    win = E.bwin(pts, 12)

    def fn(g, X, Y):
        d = poly(X, Y, spline(Tl(pts), 6, True)) - 5.0 * (S.noise(X, Y, 9, seed) - 0.5) - 2.6 * (S.noise(X, Y, 4, seed + 1) - 0.5)
        g.add(d, ramp, 0.40, w=13, amp=0.62, line=1.6)
        c1, c2 = S.cells(X, Y, 11, seed + 2)
        g.dark((c2 - c1) * 11 - 1.2, ramp, 0.0, 0.75, 1.6, clip=d + 1.5)
        n = S.noise(X, Y, 5, seed + 3)
        for cx, cy, r, vv in ((0.28, 0.80, 7.5, 0.80), (0.70, 0.72, 6.0, 0.95), (0.42, 0.16, 6.5, 0.70), (0.75, 0.36, 5.0, 0.86)):   # corals
            x0, x1, y0, y1 = min(q[0] for q in pts), max(q[0] for q in pts), min(q[1] for q in pts), max(q[1] for q in pts)
            cx = x0 + (x1 - x0) * (cx if pts[0][0] < 160 else 1 - cx)
            cy = (y0 + (y1 - y0) * cy) * ASP
            k = g.add(np.hypot(X - cx, Y - cy) - r + 1.6 * (S.noise(X, Y, 3, seed + 6) - 0.5), "reef", vv - 0.12, w=r, amp=0.5, line=0.9, clip=d + 0.5)
            g.dark(np.abs(np.sin((X - cx) * 1.3 + 2 * np.sin((Y - cy) * 0.7))) * 2 - 0.35, "reef", 0.1, 0.7, 0.8, clip=k + 1.2)
        g.flat(np.where((S.noise(X, Y, 3.4, seed + 4) > 0.80), -1.0, 1.0), "wall", 0.9, clip=np.maximum(d + 2, -d - 9))
        wet = np.abs(d + 2.2) - 0.7
        gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
        g.flat(np.where(gx * C.LIGHT[0] + gy * C.LIGHT[1] > 0.45, wet, 9), "wall", 0.95)
    prop(t, win, fn, by=(5, 7))
    t.f.stars.append(star)


def camera(t):
    """Display 2 is the back of the housing he is holding up."""
    win = E.mwin(62, 398, 258, 500)

    def fn(g, X, Y):
        y = Y / ASP
        # the port on the front, looking up at the wave
        g.add(box(X, Y, 132, 408 * ASP, 188, 430 * ASP) - 3, "navy", 0.42, w=9)
        g.add(box(X, Y, 126, 416 * ASP, 194, 421 * ASP) - 2, "wall", 0.34, w=4)
        g.add(np.maximum(ell(X, Y, (160, 410 * ASP), 27, 10.5), Y - 410 * ASP), "blue", 0.55, w=9, amp=0.6)
        g.flat(ell(X, Y, (149, 405.4 * ASP), 7, 1.8), "wall", 1.0)
        for s in (-1, 1):                                               # grips
            g.add(limb(X, Y, [(160 + s * 74, 444 * ASP), (160 + s * 84, 448 * ASP), (160 + s * 84, 487 * ASP), (160 + s * 74, 490 * ASP)], 3.6), "wall", 0.28, w=4)
        g.add(box(X, Y, 209, 415 * ASP, 219, 426 * ASP) - 1.5, "wall", 0.5, w=3)      # the shutter
        g.add(box(X, Y, 210, 412 * ASP, 218, 418 * ASP) - 2.5, "red", 0.72, w=4)
        g.add(box(X, Y, 98, 417 * ASP, 112, 426 * ASP) - 1.5, "wall", 0.36, w=3)      # the wind-on knob
        for k in range(5):
            g.flat(np.abs(X - 99 - k * 3) - 0.5, "wall", 0.05, clip=box(X, Y, 98, 418 * ASP, 112, 424 * ASP))
        h = g.add(box(X, Y, 90, 429 * ASP, 230, 485 * ASP) - 6.5, "yellow", 0.66, w=5, amp=0.46, line=1.6)
        for a, b, c, e in ((100, 478, 108, 484), (209, 430, 217, 429), (92, 455, 90, 462), (226, 470, 230, 477), (140, 484, 150, 486), (184, 427, 190, 429)):
            g.flat(seg(X, Y, E.T((a, b)), E.T((c, e))) - 0.6, "yellow", 0.08)
        for cx, cy in ((88, 428), (232, 428), (88, 486), (232, 486)):    # rubber corners
            g.add(np.maximum(box(X, Y, cx - 6, cy * ASP - 6, cx + 6, cy * ASP + 6) - 1.5, h - 0.8), "wall", 0.20, w=3, line=0.9)
        for cx in (88.2, 231.8):                                        # latches
            g.add(box(X, Y, cx - 2.6, 448 * ASP, cx + 2.6, 462 * ASP) - 1, "wall", 0.70, w=2, line=1.0)
            g.flat(np.abs(Y - 455 * ASP) - 0.6, "wall", 0.1, clip=box(X, Y, cx - 2.6, 448 * ASP, cx + 2.6, 462 * ASP))
        g.add(box(X, Y, 94.5, 430.8 * ASP, 225.5, 481.4 * ASP) - 1.2, "wall", 0.12, w=2.5, amp=0.7, line=0.8)
    prop(t, win, fn, by=(6, 9))


def frame1(t):
    """Display 1: a driftwood frame, lashed, with a peg or two."""
    x0, y0, x1, y1 = D1[0], D1[1], D1[0] + 128, D1[1] + 48
    win = E.mwin(x0 - 16, y0 - 18, x1 + 16, y1 + 16)

    def stick(g, X, Y, a, b, r, seed):
        a, b = E.T(a), E.T(b)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        u, v = (X - a[0]) * ux + (Y - a[1]) * uy, -(X - a[0]) * uy + (Y - a[1]) * ux
        d = np.maximum(np.abs(v + 1.0 * np.sin(u / 17 + seed)) - r - 0.8 * np.sin(u / 9.0 + seed * 2), np.maximum(-u, u - L))
        g.add(d, "hair", np.clip(0.60 + 0.30 * (S.noise(u, v * 7, 14, seed) - 0.5), 0, 1), w=r, amp=0.42, line=1.3)
        g.flat(np.where(S.noise(u, v * 9, 11, seed + 5) > 0.70, -1.0, 1.0), "hair", 0.10, clip=d + 0.9)

    def fn(g, X, Y):
        g.add(box(X, Y, x0 - 1, (y0 - 1) * ASP, x1 + 1, (y1 + 1) * ASP) - 1, "wall", 0.06, line=1)
        stick(g, X, Y, (x0 - 13, y0 - 4.5), (x1 + 12, y0 - 5.5), 4.0, 1)
        stick(g, X, Y, (x0 - 11, y1 + 6), (x1 + 13, y1 + 5), 4.0, 2)
        stick(g, X, Y, (x0 - 5.5, y0 - 12), (x0 - 4.5, y1 + 12), 3.8, 3)
        stick(g, X, Y, (x1 + 5, y0 - 13), (x1 + 5.5, y1 + 11), 3.8, 4)
        for cx, cy in ((x0 - 5, y0 - 5), (x1 + 5, y0 - 5), (x0 - 5, y1 + 5.5), (x1 + 5, y1 + 5)):
            for q in (-3.2, 0, 3.2):
                g.add(seg(X, Y, (cx - 5 + q * 0.4, cy * ASP + 4 + q), (cx + 5 + q * 0.4, cy * ASP - 4 + q)) - 1.1, "wall", 0.66, w=1.4, line=0.7)
        for cx in (x0 + 22, x0 + 106):                                  # pegs: it is a print, hung up to dry
            g.add(box(X, Y, cx - 2, (y0 - 11) * ASP, cx + 2, (y0 + 1) * ASP) - 0.8, "yellow", 0.72, w=2, line=0.9)
            g.flat(np.abs(Y - (y0 - 6) * ASP) - 0.6, "wall", 0.2, clip=box(X, Y, cx - 2, (y0 - 11) * ASP, cx + 2, (y0 + 1) * ASP))
    prop(t, win, fn, by=(5, 8))


BUOYS = [(154, 356), (206, 339), (226, 378)]


def buoys(t):
    for k, c in enumerate(BUOYS):
        cx, cy = E.T(c)

        def fn(g, X, Y):
            y = Y - cy
            g.add(ell(X, Y, (cx, cy + 5), 16.5, 10), "wall", 0.40, line=1.2, w=4)       # the fender round its middle
            b = g.add(np.hypot(X - cx, y) - 13.5, "red", 0.62, w=13, amp=0.52, line=1.5)
            band = np.abs(y - 2.0 + 0.020 * (X - cx) ** 2 * -1 + 1.5) - 3.0
            g.flat(band, "wall", np.clip(0.94 - 0.02 * (X - cx + 6), 0, 1), clip=b + 0.8)
            g.flat(ell(X, Y, (cx - 5, cy - 8), 3.4, 2.0), "wall", 1.0, 0.9)
        prop(t, E.bwin([c], 24), fn, by=(5, 7))


def prints(t):
    """The editor's three assignments, pegged on a line: they light up when they are wanted."""
    t.f.prints = []
    a, b = (10, 428), (82, 434)
    win = E.mwin(6, 420, 90, 474)

    def fn(g, X, Y):
        sag = lambda x: 428 + 6 * (x - 10) / 72 + 5 * (1 - ((x - 46) / 36) ** 2)   # noqa: E731
        g.add(np.abs(Y - sag(X) * ASP) - 0.7 + 9 * ((X < 8) | (X > 86)), "hair", 0.9, line=0.8)
        for k, x in enumerate((22, 45, 68)):
            yy = sag(x) + 1
            g.add(box(X, Y, x - 9.5, yy * ASP, x + 9.5, (yy + 24) * ASP), "wall", 0.96, w=2, amp=0.2, line=1.1)
            g.flat(box(X, Y, x - 7.5, (yy + 2) * ASP, x + 7.5, (yy + 18) * ASP), "wall", 0.0)
            g.add(box(X, Y, x - 1.2, (yy - 4) * ASP, x + 1.2, (yy + 3) * ASP) - 0.7, "yellow", 0.75, w=2, line=0.8)
            t.f.prints.append((x, int(round(yy + 2))))
    prop(t, win, fn, by=(4, 6))


def netfloats(t):
    """Five glass floats in a net: a keeper lights one."""
    t.f.glass5 = [(253, 440), (271, 443), (249, 459), (267, 462), (258, 478)]

    def fn(g, X, Y):
        for c in t.f.glass5:
            cx, cy = E.T(c)
            g.add(np.hypot(X - cx, Y - cy) - 9.2, "sea", 0.42, w=9, amp=0.5, line=1.3)
    prop(t, E.mwin(238, 426, 286, 492), fn, by=(4, 6))


def film(t):
    """The roll: a canister on its side and what is left of thirty-six frames, unrolled along the reef."""
    t.f.film = []
    a, b = E.T((26, 580)), E.T((122, 628))
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    t.f.filmgeo = (a, ux, uy, L)

    def fn(g, X, Y):
        u, v = (X - a[0]) * ux + (Y - a[1]) * uy, -(X - a[0]) * uy + (Y - a[1]) * ux
        st = np.maximum(np.abs(v) - 9.6, np.maximum(-u, u - L))
        g.add(st, "hair", 0.12, w=2, amp=0.3, line=1.0)
        for s in (-1, 1):
            hole = np.maximum(np.abs(np.mod(u, 5.0) - 2.5) - 1.2, np.abs(v - s * 7.6) - 1.0)
            g.flat(hole, "foam", 0.9, clip=st + 1)
        c = g.add(np.maximum(np.abs(v) - 12, np.abs(u + 3) - 8) - 1.5, "yellow", 0.62, w=8, amp=0.5, line=1.5)
        g.flat(np.abs(v) - 3.4, "red", 0.66, clip=c + 0.6)
        for s in (-1, 1):
            g.add(np.maximum(np.abs(v - s * 12.5) - 1.6, np.abs(u + 3) - 9), "wall", 0.5, w=2, line=1.0)
    prop(t, E.mwin(6, 562, 136, 640), fn, by=(3, 4), wall=False)


def plaques(t):
    win = E.mwin(196, 602, 312, 640)

    def fn(g, X, Y):
        d = box(X, Y, 212, 609 * ASP, 306, 630 * ASP) - 2
        g.add(d, "hair", np.clip(0.56 + 0.35 * (S.noise(X, Y * 6, 22, 71) - 0.5), 0, 1), w=3, amp=0.4, line=1.4)
        g.flat(np.where(S.noise(X, Y * 8, 16, 72) > 0.74, -1.0, 1.0), "hair", 0.1, clip=d + 2)
        for sx in (214, 304):
            g.add(np.hypot(X - sx, Y - 619.5 * ASP) - 1.6, "wall", 0.6, w=2, line=0.8)
    prop(t, win, fn, by=(3, 4), wall=False)


D1 = (16, 262)


def things(t):
    f = t.f
    f.shade = np.zeros((E.MH, E.MW), np.float32)
    f.things, f.stars = [], []
    floats(t, [(6, 232), (6, 640)])
    floats(t, [(314, 96), (314, 640)], 1)
    floats(t, spline([(32, 498), (32, 530), (34, 552), (52, 566), (99, 587)], 8), 0)
    floats(t, spline([(288, 322), (289, 400), (288, 500), (287, 540), (281, 556), (262, 568), (221, 587)], 8), 1)
    reefhead(t, [(60, 502), (74, 503), (80, 522), (91, 548), (86, 562), (68, 558), (56, 540), (54, 518)], 81, (68, 526))
    reefhead(t, [(260, 502), (246, 503), (240, 522), (229, 548), (234, 562), (252, 558), (264, 540), (266, 518)], 91, (252, 526))
    frame1(t)
    camera(t)
    buoys(t)
    prints(t)
    netfloats(t)
    film(t)
    plaques(t)
    sl = E.mwin(60, 440, 260, 610)
    rgb, al = dutch_body(E.XM[sl], E.YM[sl])
    big = E.mwin(64, 446, 264, 616)
    np.maximum(f.shade[big], al, out=f.shade[big])
    f.things.append((sl, rgb, al, False))
    set_props(t)


# ----------------------------------------------------------------------------------------- lamps --
def icon(rows, w=15):
    return np.array([[c == "#" for c in r.ljust(w, ".")[:w]] for r in rows.split("/")])


ICONS = ["..........###/.....##..#####/.....##..#####/....####..###/...######/..##.##.#/....###/...##.##/...#...#/...#...##/#############/.###########",      # man and ball
         "....#######/..##.....##/.##........##/##...###....##/##..#####...##/##.#######..##/##..#####..##/##........##/.##...####/..##/...######/.....####",  # inside the lip
         "....#...#/....#...#/....##.##/.....###/.....###......#/......#......##/............##/...###.....##/..#####...##/######.##/####.####.###/###############"]   # wipeout


def lamps(t):
    f = t.f
    X, Y = E.XW, E.YW
    # the Kid's line across the face: drops of foam, and the light runs along them
    pts = spline(TRACK, 14)
    P = np.array(Tl(pts))
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    n = 18
    i = t.lamprun("track", 6, (255, 255, 236), (96, 196, 150), [[max(0, 1 - ((f_ / 2 - k) % 6) / 3) for k in range(6)] for f_ in range(12)], 70)
    for k in range(n):
        q = s[-1] * (k + 0.5) / n
        cx, cy = np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])
        m = np.hypot(X - cx, (Y - cy) * 1.1) < 2.3
        t.lab[m & (t.cover_w() < 0.5)] = i + k % 6
    j = t.lamprun("buoy", 3, (255, 240, 130), (190, 84, 24), [[1, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1]], 160)
    for k, c in enumerate(BUOYS):
        d = np.hypot(X - c[0], Y - c[1] * ASP + 12.5)
        t.lab[d < 4.2] = j + k
        ring = (d >= 4.2) & (d < 5.4)
        t.lab[ring] = 0
        t.rgb[E.scale_mask(ring, 2, 2)] = INK
    st = t.lamprun("star", 2, (255, 150, 60), (150, 50, 60), [[1, 0], [1, 0], [0, 1], [0, 1]], 260)
    for k, c in enumerate(f.stars):
        x, y = X - c[0], Y - c[1] * ASP
        th, r = np.arctan2(y, x) + 0.3 + k, np.hypot(x, y)
        five = np.abs((th / (TAU / 5)) % 1 - 0.5) * 2
        R = 3.0 + 6.0 * five ** 1.7
        ed = (r < R + 1.3) & (r >= R)
        t.rgb[E.scale_mask(ed, 2, 2)] = INK
        t.lab[r < R] = st + k
        t.lab[(r < R) & ((X.astype(int) + (Y / ASP).astype(int)) % 3 == 0) & (np.abs(five - 0.95) < 0.1)] = 0
    t.zone = "low"
    pr = t.lamprun("prints", 3, [(255, 214, 90), (150, 240, 255), (255, 150, 120)], [(60, 74, 84)] * 3, [[1, 0, 0]] * 3 + [[1, 1, 0]] * 3 + [[1, 1, 1]] * 2 + [[0, 1, 1]] * 3, 300)
    for k, (x, y) in enumerate(f.prints):
        m = icon(ICONS[k])
        v = t.lab[y + 2:y + 2 + m.shape[0], x - 7:x - 7 + m.shape[1]]
        v[m] = pr + k
    gl = t.lamprun("keepers", 5, [(120, 255, 210), (255, 226, 110), (120, 220, 255), (255, 160, 120), (240, 250, 255)], [(6, 82, 84), (92, 74, 20), (10, 74, 110), (96, 44, 44), (70, 96, 108)],
                   [[1.0 if k <= q else 0 for k in range(5)] for q in (0, 1, 2, 2, 2, 3, 4, 4)], 260)
    for k, c in enumerate(f.glass5):
        cx, cy = E.T(c)
        d = np.hypot(X - cx, Y - cy)
        m = d < 8.6
        t.lab[m] = gl + k
        shade_ = m & ((X - cx) * 0.55 + (Y - cy) * 0.83 > 4.4)
        t.lab[shade_] = 0
        net = m & ((np.abs((X - cx + Y - cy) % 7.0 - 3.5) < 0.55) | (np.abs((X - cx - Y + cy) % 7.0 - 3.5) < 0.55))
        gls = np.hypot(X - cx + 3, Y - cy + 3.4) < 1.7
        for q, c_ in ((net, rc("hair", 0.75)), (gls, (1, 1, 1))):
            t.lab[q] = 0
            t.rgb[E.scale_mask(q, 2, 2)] = c_
    fl = t.lamprun("film", 8, (255, 238, 190), (86, 56, 30), [[1.0 if k >= q else 0 for k in range(8)] for q in (0, 0, 1, 2, 2, 3, 4, 5)], 420)
    a, ux, uy, L = f.filmgeo
    u, v = (X - a[0]) * ux + (Y - a[1]) * uy, -(X - a[0]) * uy + (Y - a[1]) * ux
    for k in range(8):
        c = 13 + k * 12.4
        m = (np.abs(u - c) < 5.0) & (np.abs(v) < 5.2) & (Y < 639 * ASP)
        t.lab[m] = fl + k
    t.zone = None
    t.text(259, 612, "THE GREEN ROOM", rc("yellow", 1.0), centre=True)
    t.text(259, 621, "OS8088", rc("wall", 0.95), centre=True)


TRACK = [(62, 226), (92, 234), (128, 236), (166, 230), (202, 216), (232, 200)]


# -------------------------------------------------------------------------------------- displays --
def show(t):
    d = []
    q = K.dots()
    K.dot_text(q, 32, 2, "250,000", 15, E.F5, True)
    q[11, 4:60] = 5
    K.dot_text(q, 2, 14, "FILM 31", 10)
    K.dot_text(q, 36, 14, "BALL 1", 10)
    for k in range(20):
        q[21:23, 2 + k * 3:4 + k * 3] = 13 if k < 13 else 3
    d.append(q)
    t.display(96, 432, d)
    q2 = K.dots()
    K.dot_text(q2, 32, 3, "THE GREEN", 15, E.F5, True)
    K.dot_text(q2, 32, 13, "ROOM", 15, E.F5, True)
    t.display(D1[0], D1[1], [q2])


def broken(X, Y, c, tip):
    """The upper flipper on the left: half of somebody's board."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s, q = (X - c[0]) * ux + (Y - c[1]) * uy, -(X - c[0]) * uy + (Y - c[1]) * ux
    w = 8.4 * np.sqrt(np.clip(1 - np.clip((s - 8) / (L), 0, 1) ** 3, 0, 1))
    d = np.maximum(np.abs(q) - w, np.maximum(-s - 9 + 2.2 * np.abs(np.mod(q, 5.0) - 2.5), s - L - 7))
    v = 0.92 - 0.028 * (q + 8)
    rgb = rc("wall", np.clip(v, 0, 1))
    rgb = np.where((np.abs(q + 0.3) < 0.8)[..., None], rc("hair", 0.5), rgb)
    for a, rp, vv in ((10, "blue", 0.45), (16, "yellow", 0.8), (22, "blue", 0.45)):
        rgb = np.where((np.abs(s - a - 0.3 * np.abs(q)) < 2.0)[..., None], rc(rp, np.clip(vv + 0.2 - 0.03 * (q + 8), 0, 1)), rgb)
    rgb = np.where((s < -5)[..., None], rc("yellow", 0.75), rgb)
    rgb = np.where((np.hypot(s, q) < 3.4)[..., None], INK, rgb)
    rgb = np.where((np.hypot(s, q) < 2.3)[..., None], rc("wall", 0.5), rgb)
    return d, np.clip(rgb, 0, 1).astype(np.float32)


def ski(X, Y):
    """The rescue ski, flat out, the lifeguard standing up on it."""
    x, y = X - 160, Y - 386 * ASP
    g = Fig(X, Y)
    for k in range(9):                                                  # its rooster tail
        g.add(np.hypot(x - 25 - k * 3.2, y - 3 + k * 1.9 + 3 * math.sin(k * 2.1)) - 4.6 + k * 0.36, "wall", 0.95, w=4, amp=0.3, line=0)
    hull = poly(x, y, spline([(-31, 2), (-20, -5), (-6, -7), (8, -6), (24, -8), (27, 3), (20, 9), (-12, 9), (-26, 7)], 6, True))
    h = g.add(hull, "red", 0.62, w=8, amp=0.5, line=1.5)
    g.flat(np.abs(y - 1.5 - 0.02 * x) - 1.6, "wall", 0.98, clip=h + 1.0)
    g.add(poly(x, y, [(-14, -5), (-8, -15), (-3, -15), (0, -5)]) - 1, "wall", 0.86, w=4, line=1.2)
    g.add(limb(x, y, [(-6, -15), (-10, -19)], 1.3), "wall", 0.2, line=1.0)
    g.add(box(x, y, 3, -10, 21, -6) - 1.5, "navy", 0.5, w=3, line=1.2)
    g.add(limb(x, y, [(10, -20), (4, -14), (6, -6)], [4.0, 3.2, 2.4]), "red", 0.56, w=4, line=1.1)
    g.add(limb(x, y, [(9, -21), (3, -33)], [4.6, 5.6]), "yellow", 0.76, w=5, line=1.2)
    g.add(limb(x, y, [(3, -34), (-4, -25), (-10, -20)], [2.7, 2.3, 1.8]), "skin", 0.62, w=3, line=1.0)
    g.add(ell(x, y, (0, -43), 5.4, 6.0), "skin", 0.68, w=5, line=1.1)
    g.add(np.maximum(ell(x, y, (0.6, -45), 6.4, 6.0), y + 44), "red", 0.70, w=4, line=1.0)
    g.add(limb(x, y, [(-9.5, -43.5), (-3, -44)], 0.9), "red", 0.45, line=0.9)
    g.flat(box(x, y, -5.4, -43, -0.5, -40.8), INK, 0)
    return g.out()


def copter(k):
    def fn(X, Y):
        x, y = X - 262, Y - 32 * ASP
        g = Fig(X, Y)
        g.add(limb(x, y, [(8, -2), (34, -6)], [3.2, 1.3]), "red", 0.66, w=3, line=1.1)
        g.add(poly(x, y, [(31, -6), (35, -14), (39, -14), (36, -4)]), "red", 0.5, w=3, line=1.1)
        g.flat(np.hypot(x - 36, y + 8) - 4.6 + 3 * np.abs(np.sin(np.arctan2(y + 8, x - 36) * 1.0 + k * 1.57)), "wall", 0.7)
        for q in (-10, 7):
            g.add(seg(x, y, (q, 8), (q - 1, 13)) - 0.7, "wall", 0.5, line=0.8)
        g.add(limb(x, y, [(-17, 11), (-14, 14), (13, 14)], 1.0), "wall", 0.6, line=0.9)
        b = g.add(ell(x, y, (0, 1), 17, 10), "red", 0.66, w=9, amp=0.5, line=1.4)
        g.flat(np.abs(y - 4.4) - 1.5, "wall", 1.0, clip=b + 0.8)
        g.add(np.maximum(ell(x, y, (-7, -1), 11, 8), np.maximum(x + 2.6, y - 2.6)), "blue", 0.72, w=6, amp=0.5, line=1.0)
        g.flat(limb(x, y, [(-14, -3), (-11, -6)], 0.9), "wall", 1.0)
        g.flat(box(x, y, 1, -5.5, 8, 2.5), INK, 0)                       # the open door, and somebody else after the same picture
        g.flat(np.hypot(x - 4, y + 2.0) - 2.2, "skin", 0.75)
        g.add(box(x, y, -2.0, 0.0, 4.5, 3.2), "wall", 0.4, w=2, line=0.9)
        g.add(seg(x, y, (1, -10), (1, -15)) - 1.0, "wall", 0.4, line=0.9)
        L = (31, 13)[k]
        g.add(np.maximum(np.abs(y + 15.4) - 0.9, np.abs(x - 1) - L), "wall", 0.86, w=1, line=0.7)
        return g.out()
    return fn


def finder(X, Y):
    """What Dutch sees: the corners of the frame."""
    x0, y0, x1, y1 = VF[0], VF[1] * ASP, VF[2], VF[3] * ASP
    x, y = np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y)
    d = np.minimum(np.maximum(np.maximum(-x, x - 2.4), np.maximum(-y, y - 17)), np.maximum(np.maximum(-y, y - 2.4), np.maximum(-x, x - 17)))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    g = Fig(X, Y)
    g.add(d - 0.9, "wall", 1.0, amp=0, line=0.9)
    g.flat(d, "red", 0.62)
    g.flat(np.minimum(np.maximum(np.abs(X - cx) - 6, np.abs(Y - cy) - 0.7), np.maximum(np.abs(X - cx) - 0.7, np.abs(Y - cy) - 6)), "red", 0.62)
    return g.out()


VF = (124, 34, 284, 158)


PEN = {"G": [[(0.98, 0.20), (0.80, 0.02), (0.42, 0.0), (0.10, 0.18), (0.0, 0.5), (0.10, 0.84), (0.42, 1.0), (0.80, 0.98), (1.0, 0.80), (1.0, 0.56), (0.60, 0.56)]],
       "R": [[(0, 1), (0, 0), (0.60, 0.0), (0.92, 0.10), (0.96, 0.32), (0.80, 0.52), (0.30, 0.56)], [(0.50, 0.58), (1.0, 1.0)]],
       "E": [[(0.94, 0), (0.0, 0), (0, 1), (0.98, 1)], [(0, 0.5), (0.74, 0.5)]],
       "N": [[(0, 1), (0, 0), (1.0, 1.0), (1.0, 0)]],
       "O": [[(0.5, 0), (0.12, 0.16), (0.0, 0.5), (0.12, 0.84), (0.5, 1), (0.88, 0.84), (1.0, 0.5), (0.88, 0.16), (0.5, 0)]],
       "M": [[(0, 1), (0.06, 0), (0.56, 0.72), (1.10, 0), (1.18, 1)]]}


def pen(X, Y, s, x, y, w, h, gap, r):
    """Lettering with a fat round pen, x and y true units: a distance field."""
    d = np.full(X.shape, 99.0, np.float32)
    for ch in s:
        if ch != " ":
            for q in PEN[ch]:
                q = [(x + a * w, y + b * h) for a, b in q]
                if len(q) > 6:
                    q = spline(q, 4)
                d = np.minimum(d, E.sd_pline(X, Y, q) - r)
        x += (w if ch != "M" else 1.18 * w) * (1 if ch != " " else 0.35) + gap
    return d


def masthead(X, Y):
    g = Fig(X, Y)
    d = pen(X, Y, "GREEN ROOM", 17, 39 * ASP, 18.5, 34, 11.6, 4.3)
    sh = slide(d, 5, 6)
    g.add(sh, "red", 0.30, amp=0, line=1.4)
    g.add(d, "yellow", np.clip(1.06 - (Y - 36 * ASP) / 78, 0, 1), w=3.4, amp=0.34, line=1.5)
    return g.out()


def words(t, name, x, y, rows):
    """Small lettering as a sprite: rows = [(text, ramp, dx, dy)], with a hard dark edge."""
    rgb, al = np.zeros((640, 320, 3), np.float32), np.zeros((640, 320), bool)
    for s, rp, dx, dy in rows:
        m = E.text_mask(s, E.F5)
        full = np.zeros((640, 320), bool)
        full[y + dy:y + dy + m.shape[0], x + dx:x + dx + m.shape[1]] = m
        o = grow(full, 1) | np.roll(full, (1, 1), (0, 1))
        rgb[o] = INK
        al |= o
        rgb[full] = rc(rp, 1.0)
    j, i = np.nonzero(al)
    win = E.mwin(i.min() - 1, j.min() - 1, i.max() + 2, j.max() + 2)
    up = lambda a: np.repeat(np.repeat(a[win[0].start // 2:win[0].stop // 2, win[1].start // 2:win[1].stop // 2], 2, 0), 2, 1)   # noqa: E731
    t.sprite(name, win, lambda X, Y: (up(rgb), up(al.astype(np.float32))), gain=0.0)


def bubbles(seed, n, spread):
    def fn(X, Y):
        g = Fig(X, Y)
        for i in range(n):
            h = lambda q: float(S.hash2(np.float64(i), np.float64(q), seed))    # noqa: E731
            r = 1.4 + 4.4 * h(1) ** 1.6
            cx, cy = 160 + (h(2) - 0.5) * spread, (520 + (h(3) - 0.5) * 34) * ASP
            d = np.hypot(X - cx, Y - cy) - r
            g.add(d, "blue", 0.55, w=r, amp=0.6, line=0.9)
            g.flat(np.abs(d + 0.9) - 0.45, "foam", 0.8, clip=d)
            g.flat(np.hypot(X - cx + r * 0.35, Y - cy + r * 0.4) - r * 0.26, "wall", 1.0)
        return g.out()
    return fn


def splash(X, Y):
    """Where the ball meets the board."""
    g = Fig(X, Y)
    for i in range(16):
        a = math.radians(-172 + i * 11)
        r = 8 + 9 * float(S.hash2(np.float64(i), np.float64(3), 5))
        g.add(limb(X, Y, [(160 + 5 * math.cos(a), 240 + 5 * math.sin(a)), (160 + r * math.cos(a), 240 + r * math.sin(a))], [1.9, 0.5]), "wall", 1.0, amp=0, line=0)
        g.add(np.hypot(X - 160 - (r + 5) * math.cos(a), Y - 240 - (r + 4) * math.sin(a)) - 1.2, "wall", 1.0, amp=0, line=0)
    return g.out()


def cast(t):
    w = E.mwin(114, 480, 206, 548)
    for p in ("sighting", "delighted", "breath"):
        t.sprite(p, w, dutch_head(p), gain=0.12)
    for p in POSES:
        t.sprite(p, E.mwin(80, 140, 180, 230), kid(p, (130, 200)), gain=0.10)
        t.sprite(p + "-was", E.mwin(80, 140, 180, 230), kid(p, (130, 200), ghost=True), gain=0.10)
    t.sprite("ski", E.mwin(122, 340, 226, 402), ski, gain=0.1)
    for k in (0, 1):
        t.sprite("copter%d" % k, E.mwin(226, 12, 306, 50), copter(k), gain=0.1)
    t.sprite("finder", E.mwin(120, 30, 288, 162), finder, gain=0)
    t.sprite("splash", E.mwin(132, 180, 188, 212), splash, gain=0)
    t.cast = ["sighting", list(at("trim", 150, 206)), ["ski", -84, 10], ["copter0", -8, 6]]
    for k in range(3):
        t.sprite("bub%d" % k, E.mwin(120, 496, 200, 544), bubbles(60 + k, (9, 12, 7)[k], (30, 56, 44)[k]), gain=0.1)
    t.sprite("cover", E.mwin(6, 28, 318, 76), masthead, gain=0.2)
    words(t, "coverline", 12, 200, [("MAN AND BALL", "wall", 0, 0), ("THE LAST GOLD MINUTES", "yellow", 0, 11)])


# ----------------------------------------------------------------------------------------- moods --
def lum(c):
    return c @ np.array((0.30, 0.59, 0.11), np.float32)


def graded(c, stops, keep=0.0, power=1.0):
    """A colour by its light along stops, keeping a share of its own hue."""
    v = np.clip(lum(c), 0, 1) ** power * (len(stops) - 1)
    q = np.array(stops, np.float32) / 255
    i = np.minimum(v.astype(int), len(stops) - 2)
    f = (v - i)[..., None]
    return (q[i] * (1 - f) + q[i + 1] * f) * (1 - keep) + c * keep


def m_noon(c):                                                          # overhead: harder, bluer, whiter
    d = np.clip((c - 0.5) * 1.10 + 0.53, 0, 1)
    g = np.clip(c[..., 1:2] - np.maximum(c[..., 0:1], c[..., 2:3]), 0, 1)
    return np.clip(d + g * np.array((-0.25, -0.05, 1.25)), 0, 1)


def m_gold(c):                                                          # the sun comes through the wave
    w = np.clip((c[..., 1:2] + c[..., 2:3]) - 1.6 * c[..., 0:1], 0, 1)     # how much of a water colour it is
    a = graded(c, [(6, 14, 44), (2, 44, 70), (0, 86, 88), (52, 132, 86), (214, 166, 66), (255, 206, 92), (255, 238, 170), (255, 252, 230)], 0.0, 1.0)
    b = np.clip(c * np.array((1.10, 0.86, 0.66)) + np.array((0.03, 0.0, 0.02)), 0, 1)
    return a * np.clip(w * 2.2, 0, 1) + b * (1 - np.clip(w * 2.2, 0, 1))


def m_under(c):                                                         # nothing down here is any colour but blue
    a = graded(c, [(0, 2, 14), (2, 16, 44), (6, 44, 84), (30, 96, 134), (110, 184, 200), (220, 250, 250)], 0.22, 1.05)
    return np.clip(a + (c[..., 0:1] - lum(c)[..., None]) * np.array((0.62, 0.10, -0.10)), 0, 1)


SKIES = {
    "noon": [(16, 84, 200), (36, 128, 230), (92, 184, 250), (196, 236, 255), (255, 255, 246), (214, 172, 112), (252, 222, 156), (255, 246, 210), (6, 66, 40), (34, 134, 50), (122, 186, 60), (52, 104, 152), (100, 152, 182), (164, 204, 206), (170, 40, 40), (255, 120, 70)],
    "gold": [(70, 50, 118), (176, 76, 116), (244, 132, 84), (255, 192, 92), (255, 246, 190), (130, 62, 60), (206, 112, 70), (255, 188, 104), (24, 14, 40), (62, 34, 52), (150, 82, 50), (74, 40, 92), (134, 66, 98), (206, 112, 96), (90, 20, 44), (226, 92, 52)],
    "under": [(0, 10, 34), (2, 24, 58), (8, 52, 92), (40, 110, 146), (170, 230, 236), (10, 30, 56), (24, 60, 86), (60, 120, 140), (0, 8, 24), (4, 22, 40), (10, 46, 62), (4, 20, 46), (8, 34, 64), (20, 60, 90), (20, 16, 40), (60, 50, 80)]}


def fl(fn, na, nb):
    return [[tuple(np.clip(fn(((f / na) - (k + 0.5) / na) % 1, j / max(1, nb - 1)), 0, 255)) for k in range(na) for j in range(nb)] for f in range(na)]


def u_low(p, v):                                                        # shafts of light, leaning, going over him
    ray = (0.5 + 0.5 * math.cos(TAU * p)) ** 1.6
    base = K.grad([(0, 5, 22), (1, 18, 46), (4, 40, 74), (24, 90, 124)], v)
    return K.lerp(base, (70, 190, 206), ray * (0.34 + 0.40 * v))


def programme(t):
    keep = ("buoy", "star", "prints", "keepers", "film")
    t.scene("glass", "Morning glass", "Clean, green and lit from behind.")
    for sid, lab, note, fn, sp in (("noon", "Noon", "Flat hard light: the wave is blue, and pictures pay least.", m_noon, 1.0),
                                   ("gold", "The last gold minutes", "The sun is in the barrel. Every picture pays the most now.", m_gold, 0.72),
                                   ("under", "Held down", "Kick for the light, left, right, left, right.", m_under, 0.6)):
        art = [tuple(255 * v) for v in fn(np.array(E.TABLE[:48], np.float32) / 255)] + SKIES[sid]
        low = [tuple(255 * v) for v in fn(np.array(t.low_art, np.float32) / 255)]
        runs = {}
        for n, r in t.runs.items():
            fr = np.array(r["frames"], np.float32)
            if n in keep and sid != "under":
                continue
            out = fn(fr / 255) * 255
            if n in keep:
                out = 0.55 * out + 0.45 * fr
            if n == "low" and sid == "under":
                out = np.array(fl(u_low, 12, 4))
            if n == "lip" and sid == "gold":
                out = np.clip(out * 1.04 + 4, 0, 255)
            if n == "spray" and sid == "gold":
                out = np.array(fl(lambda p, v: K.lerp((206, 110, 96), (255, 244, 196), min(1, 0.15 + 0.35 * v + 0.6 * (0.5 + 0.5 * math.cos(TAU * p)))), 8, 2))
            runs[n] = ([[tuple(c) for c in q] for q in out], int(r["ms"] / sp) if r["kind"] == "cycle" else r["ms"])
        t.scene(sid, lab, note, runs=runs, art=art, art_low=low)
    def m_flash(c):
        return graded(c, [(8, 76, 98), (84, 168, 170), (190, 236, 220), (240, 254, 246), (255, 255, 255)], 0.0, 0.60)
    a = [tuple(c) for c in E.TABLE[:48]]
    for n in ("sea", "foam", "blue"):
        k = E.RAMP0[n]
        a[k:k + len(E.R[n])] = [tuple(255 * v) for v in m_flash(E.R[n])]
    sk = [tuple(255 * v) for v in graded(np.array(E.TABLE[48:64], np.float32) / 255, [(90, 120, 140), (170, 204, 214), (232, 244, 246), (255, 255, 255)], 0.25, 0.8)]
    runs = {}
    for n in ("face", "lip", "foam", "low", "spray", "bay"):
        fr = np.array(t.runs[n]["frames"][:1], np.float32)
        q = m_flash(fr / 255) * 255
        runs[n] = ([[tuple(c) for c in f_] for f_ in (0.35 * fr + 0.65 * q if n == "lip" else q)], 100)
    t.scene("shutter", "The shutter", "One blink: the water stops, white, and what was happening is a photograph.", runs=runs, art=a + sk,
            art_low=[tuple(255 * v) for v in m_flash(np.array(t.low_art, np.float32) / 255)])
    flash = {}
    for n, k0 in (("face", 0.86), ("lip", 0.45), ("foam", 0.5), ("low", 0.88), ("spray", 0.7), ("bay", 0.5)):
        fr = t.runs[n]["frames"]
        flash[n] = ([[K.lerp(c, (255, 255, 250), min(1, k0 * q)) for c in fr[i % len(fr)]] for i, q in enumerate((1.16, 1.0, 1.0, 1.0, 0.85, 0.6, 0.4, 0.25, 0.12))], 55)
    t.event("shutter", "The shutter", flash, "The table stops, white, for a blink.")
    fr = t.runs["foam"]["frames"]
    t.event("burst", "The foam ball", {"foam": ([[K.lerp(c, (255, 255, 255) if k % 4 > 0 else (120, 220, 220), q) for k, c in enumerate(fr[(3 * i) % 8])] for i, q in enumerate((0.9, 0.8, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1))], 50)}, "It throws the ball anywhere.")
    r = t.runs["buoy"]
    t.event("buoy", "A buoy", {"buoy": ([[(255, 255, 255) if i % 2 == 0 else r["off"][k] for k in range(3)] for i in range(8)], 55)}, "Three rubber buoys.")
    g, h = t.runs["keepers"], t.runs["film"]
    t.event("keeper", "A keeper", {"keepers": ([[g["on"][k] if (i + k) % 3 else (255, 255, 255) for k in range(5)] for i in range(18)], 70),
                                   "film": ([[h["on"][k] if (i - k) % 4 == 0 else h["off"][k] for k in range(8)] for i in range(18)], 70)}, "A picture worth keeping lights a float.")
    q = t.runs["spray"]["frames"]
    t.event("gust", "Over the lip", {"spray": ([[K.lerp(c, (255, 255, 255), 0.7) for c in q[(2 * i) % 8]] for i in range(14)], 45)}, "The wind takes the top off it.")


# ---------------------------------------------------------------------------------- the storyboard --
def at(p, x, y, *w):
    """The Kid with the middle of his board at x, line."""
    return (p, x - 130, y - 200) + w


def photo(t, idx, pan, box_, cols=None):
    """A real photograph: what the table looked like in that box, in this scene."""
    im = np.asarray(t._panel(idx, pan, 1).resize((320, 200))).astype(np.float32) / 255
    x0, y0, x1, y1 = box_
    return im[y0 - pan["top"]:y1 - pan["top"], x0:x1]


def tones(a, rows=24, cols=64):
    """The same as a display's 64 x 24 dots, sixteen greys, stretched."""
    from PIL import Image
    g = lum(a)
    im = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((cols, rows), Image.BOX)).astype(np.float32) / 255
    lo, hi = np.percentile(im, 4), np.percentile(im, 96)
    return np.clip(np.clip((im - lo) / (hi - lo), 0, 1) ** 1.15 * 14 + 0.5, 0, 15).astype(np.uint8)


def story(t):
    apart = ["trim", "ski", "copter0"]                                  # the panel puts them where it wants them
    t.view("OVER THE LIP", 0)
    t.view("THE TUBE", 40)
    t.view("THE POCKET", 220)
    t.view("DUTCH", 440)
    t.panel("The wave of the decade", "One wave, standing up and curling over the whole table, for ever. The ball climbs the face; the Kid is already up there.",
            34, scene="glass", sec=0.75, ball=[(66, 224, 0), (58, 190, 0.35), (64, 150, 0.7), (92, 112, 1.1), (140, 90, 1.5), (190, 92, 1.9)], cast=[at("trim", 150, 206)], hide=apart, trail=3)
    t.panel("Dutch gets in close", "You are Dutch, the man in the water with the camera. Your swim fins are the flippers.",
            430, scene="glass", sec=0.42, ball=[(60, 566, 0), (98, 573, 0.24), (126, 566, 0.34), (110, 500, 0.6), (92, 430, 0.9)], hide=apart, up=("left",), trail=2)
    t.panel("You steer him", "The same two keys turn the Kid. His board is the upper flipper, and it moves: be under the ball when it comes down.",
            112, scene="glass", sec=0.95, ball=[(222, 114, 0), (196, 148, 0.4), (152, 203, 0.88), (120, 160, 1.3), (96, 114, 1.7)],
            cast=[at("cutback-was", 52, 222, 0, 9), at("climb-was", 212, 206, 0, 9), at("trim", 124, 220, 0, 9), ("splash", 146 - 160, 210 - 200, 0.8, 1.15)], hide=apart, trail=3)
    t.panel("Now", "The third key is the shutter. Ball, board and lip in one frame: press it.",
            20, scene="shutter", event="shutter", sec=0.5, ball=[(220, 90)], cast=[at("climb", 178, 130), ("finder", 0, 0)], hide=apart)
    t.panel("Print it", "The picture is what you are paid for. An empty sea pays ten thousand. This one pays a quarter of a million.",
            398, scene="glass", event="keeper", sec=0.5, led=1, ball=[(128, 562, 0), (66, 430, 0.4), (40, 412, 0.55), (22, 446, 0.8), (50, 530, 1.2), (92, 574, 1.6), (128, 562, 1.9)], hide=["sighting"] + apart, up=("left", "right"),
            cast=[("delighted", 0, 0), ("print", 0, 0)])
    t.panel("Over the lip", "Hit it hard enough and the ball goes right over the top, along the crest, through the spray.",
            0, scene="noon", event="gust", sec=0.62, ball=[(24, 42, 0), (60, 24, 0.25), (108, 13, 0.5), (170, 12, 0.8), (218, 21, 1.05), (262, 50, 1.4), (300, 110, 1.8)],
            cast=[at("trim", 128, 190), *[("copter%d" % (k % 2), -8, 6, k * 0.1, k * 0.1 + 0.1) for k in range(18)]], hide=apart, trail=4)
    t.panel("Held down", "Lose the ball and the wave takes you both under. Kick left, right, left, right, for the light.",
            430, scene="under", sec=0.5, led=2, ball=[(166, 624, 0), (150, 606, 0.5), (168, 590, 1.0), (160, 560, 1.5)], hide=["sighting"] + apart, up=("left",),
            cast=[("breath", 0, 0), ("bub0", 36, 26), ("bub1", 80, -8), ("bub2", 88, -58)])
    t.panel("The last gold minutes", "One frame left, and the sun is in the barrel. This is the cover.",
            24, scene="gold", sec=0.4, ball=[(236, 100)], cast=[at("hang", 148, 196), ("cover", 0, 0), ("coverline", 0, 0)], hide=apart)


def prints_of(t):
    """The picture of panel 4, as the display's dots, and as a print on a peg."""
    idx = t.index()
    pan = dict(t.panels[3], event=None, sec=0.3, cast=[c for c in t.panels[3]["cast"] if c[0] != "finder"])
    q = tones(photo(t, idx, pan, (138, 82, 266, 146)))
    for d in t.leds2:
        d["frames"].append(q)
    pan["scene"] = "glass"
    k = K.dots()
    K.dot_text(k, 32, 1, "KICK", 15, E.F5, True)
    K.dot_text(k, 4, 1, "L", 15, E.F5)
    K.dot_text(k, 55, 1, "R", 4, E.F5)
    K.dot_text(k, 4, 13, "AIR", 10)
    for i in range(11):
        k[13:18, 18 + i * 4:21 + i * 4] = 14 if i < 5 else 3
    for d in t.leds2:
        d["frames"].append(k)
    ph = photo(t, idx, pan, (154, 68, 240, 134))
    x0, y0 = 214, 488
    win = E.mwin(x0 - 8, y0 - 12, 320, y0 + 104)
    pay = E.scale_mask(E.text_mask("250,000", E.F5, 1), 2, 2)

    def fn(X, Y):
        g = Fig(X, Y)
        a_ = math.radians(-5)
        cx, cy = x0 + 51, (y0 + 48) * ASP
        turn = lambda X, Y: ((X - cx) * math.cos(a_) + (Y - cy) * math.sin(a_), -(X - cx) * math.sin(a_) + (Y - cy) * math.cos(a_))    # noqa: E731
        u, v = turn(X, Y)
        sh = np.maximum(np.abs(u - 4) - 48, np.abs(v - 6) - 55)
        g.al = np.maximum(g.al, E.aa(sh) * (np.floor(X) + np.floor(Y / ASP)) % 2)
        g.add(np.maximum(np.abs(u) - 48, np.abs(v) - 55), "wall", 0.97, w=2, amp=0.1, line=1.4)
        uw, vw = turn(np.floor(X) + 0.5, (np.floor(Y / ASP) + 0.5) * ASP)
        i, j = np.floor(uw + 43).astype(int), np.floor((vw + 50) / ASP).astype(int)
        ok = (i >= 0) & (i < 86) & (j >= 0) & (j < 66)
        g.rgb[ok] = ph[np.clip(j, 0, 65), np.clip(i, 0, 85)][ok]
        i, j = i - 43 + pay.shape[1] // 2, j - 70
        ok = (i >= 0) & (i < pay.shape[1]) & (j >= 0) & (j < pay.shape[0])
        g.rgb[ok & pay[np.clip(j, 0, pay.shape[0] - 1), np.clip(i, 0, pay.shape[1] - 1)]] = rc("red", 1 / 3)
        g.add(box(u, v, -2.5, -62, 2.5, -47) - 1, "yellow", 0.75, w=2.5, line=1.1)
        return g.out()
    t.sprite("print", win, fn, gain=0.15)


def build():
    t = Green("greenroom", COMMON, TOP, LOW, led=[(8, 14, 18), (232, 246, 236)], height=640)
    rough(t)
    things(t)
    show(t)
    lamps(t)
    waters(t)
    cast(t)
    t.flippers = [dict(key="left", piv=(106, 588), len=44, rest=24, up=-28, r0=6, r1=6, draw=finn),
                  dict(key="right", piv=(214, 588), len=44, rest=156, up=208, r0=6, r1=6, draw=finn),
                  dict(key="left2", piv=(24, 336), len=42, rest=26, up=-26, r0=6, r1=6, draw=broken)]
    programme(t)
    story(t)
    prints_of(t)
    t.ball([(300, 560, 0), (300, 300, 0.8), (302, 120, 1.4), (270, 40, 1.9), (200, 10, 2.4), (110, 8, 3.0), (40, 40, 3.5), (30, 120, 4.0), (60, 200, 4.4), (110, 196, 4.7), (170, 120, 5.2), (232, 92, 5.6), (236, 150, 6.0), (204, 312, 6.6),
            (170, 340, 6.8), (214, 362, 7.0), (150, 410, 7.4), (120, 520, 7.9), (126, 582, 8.2), (100, 470, 8.6), (70, 330, 9.1), (52, 230, 9.6), (80, 130, 10.2), (150, 96, 10.8), (196, 150, 11.3), (178, 196, 11.6), (226, 100, 12.1), (276, 60, 12.6), (300, 120, 13.0),
            (298, 300, 13.8), (270, 420, 14.3), (236, 540, 14.8), (190, 580, 15.1), (150, 440, 15.7), (110, 340, 16.3), (160, 640, 17.6)])
    return t


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    t = build()
    idx = t.save(out)
    t.storyboard(idx, os.path.join(out, "greenroom-story.png"))
    t.whole(idx, os.path.join(out, "greenroom-whole.png"))
