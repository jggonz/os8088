#!/usr/bin/env python3
"""ANTICLOCKWISE: the loft behind a great station clock (docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md, 3).

    python3 docs/plans/floppy-flipper/clockwork/anticlockwise.py [--look DIR]

A PLANNING file. 320 x 640. The dial is seen from INSIDE: its numerals are back to front, the city and
the sky are behind the frosted glass, and the hands are two shadows on it. The light it lets in falls on
everything else, so the picture is painted in that order: sky, city, glass, then the room by that light.

Five things here that the kit does not do, all in Loft or beside it:
  * compile(): moving parts in `crisp` are fitted with REAL histories (k-medoids), not means, so nothing
    leaves a half-lit ghost behind it;
  * turn_wheels(): every spoke and pocket wall is cut to one share of its pitch, so sixteen colours turn
    three wheels exactly;
  * index(): glass is matched to the sky's colours only, so that it is still glass when the light changes;
  * hands(): every pose of a hand has its own pixels, and three shades of the sky it hides under each;
  * relight(): a scene gives the 64 art colours new values, and every run's colours are carried along by
    the same change, so what moves is always lit as what stands still.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import math  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clockkit as C  # noqa: E402

E, K, TAU = C.E, C.K, C.TAU
W, H, ASP = 320, 640, E.ASPECT
SEED = 1159

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("oak", [(15, 9, 10), (29, 17, 14), (47, 28, 19), (69, 42, 26), (98, 61, 35), (131, 85, 49), (168, 115, 69), (208, 156, 100)]),
    ("iron", [(9, 12, 14), (18, 23, 27), (30, 38, 43), (47, 58, 63), (71, 85, 89), (104, 121, 123), (150, 167, 166)]),
    ("brass", [(34, 17, 8), (70, 41, 14), (114, 73, 22), (160, 111, 34), (205, 157, 60), (238, 203, 110), (255, 239, 186)]),
    ("wall", [(58, 38, 28), (118, 84, 54), (174, 136, 90), (216, 184, 134), (244, 223, 182), (255, 250, 234)]),
    ("sky", [(32, 32, 80), (48, 41, 102), (70, 49, 119), (97, 59, 131), (127, 71, 138), (160, 85, 138), (192, 102, 130),
             (220, 122, 118), (240, 147, 106), (252, 177, 104), (255, 207, 122), (255, 231, 162)]),
    ("city", [(20, 16, 36), (34, 26, 56), (54, 39, 78), (84, 56, 98), (122, 76, 112)]),
    ("opal", [(104, 74, 96), (152, 108, 108), (196, 144, 120), (220, 170, 130), (240, 198, 148), (255, 230, 186)]),
    ("red", [(66, 12, 16), (148, 30, 28), (234, 86, 60)]),
    ("verd", [(13, 28, 34), (28, 60, 62), (58, 104, 94), (118, 164, 138)]),
    ("fire", [(122, 46, 12), (232, 124, 34), (255, 208, 100)]),
    ("sun", [(255, 240, 184), (255, 253, 230)]),
]
rc = E.rc


def T(p):
    return E.T(p)


def col(n, i):
    return E.R[n][i]


# ------------------------------------------------------------------------- places --
DC, DR = (172, 298), 112.0                              # the dial
CX, CY = DC[0], DC[1] * ASP
GW, GN, GM = (57, 474), 36, 2.9                          # the great wheel
APEX, LFOOT, RFOOT = (214, 14), (8, 124), (312, 72)
HX = 287                                                 # the wall between the table and the hoist
PIV, PLEN = (192, 409), 106.0                            # the pendulum: its pivot and how far down its bob is
SWING = math.degrees(2 * 15.5 / 3 / PLEN / 0.24)               # a step in the middle is a third of the bob
BELLS = [((196, 74), 24.0), ((128, 100), 15.0), ((252, 104), 13.0)]
D1, D2 = (48, 142), (96, 526)


# a hand's colour and the pale edge round it, at dusk and by any other light
HAND, EDGE = (10, 7, 18), (255, 214, 176)
HAND_BY = dict(dawn=((22, 26, 40), (255, 250, 236)), noon=((18, 22, 34), (250, 253, 255)), midnight=((2, 3, 10), (158, 188, 226)),
               back=((16, 8, 38), (222, 232, 252)))


# ================================================================== the canvas ==
class Loft(C.Clock):
    def hand_frames(self, name, seq, art=None, dark=HAND, pale=EDGE):
        """A hand's colours when it stands at each place of seq in turn, by any light."""
        cols, what = self.hands[name]
        cols = relight([cols], art, ("sky", "city", "sun"))[0] if art else cols
        return [[(pale if e else dark) if p == at else c for c, (p, e) in zip(cols, what)] for at in seq]

    regions = ()                                                       # (world mask, ramps): what may be used where

    def index(self, gain=0.8):
        """The kit's quantiser, but glass is matched to the sky's colours only, and so on: a colour borrowed
        from brass looks the same at dusk and turns brown at midnight, when the glass has gone blue."""
        idx = super().index(gain)
        small = E.reduce2(self.rgb)
        keep = E.PAL_LAB.copy()
        for mask, ramps in self.regions:
            E.PAL_LAB[:] = np.where(np.array([g in ramps for g in E.GROUP])[:, None], keep, 99.0)
            m = mask & (self.lab == 0)
            idx[m] = E.quantise(small, gain)[m]
        E.PAL_LAB[:] = keep
        return idx

    def compile(self, crisp=("pendulum", "escape"), verbose=True):
        """The kit's compiler, but a group named in `crisp` plays REAL histories (the pixel nearest each
        mean) and not means: an edge may land a pixel off, but nothing leaves a half-lit ghost behind it."""
        cov, base = self.cover_w(), self.rgb.copy()
        for g, j in self.jobs.items():
            F, hist, where = j["frames"], [], []
            for win, fn, free, over in j["items"]:
                X, Y = E.XM[win], E.YM[win]
                w = (slice(win[0].start // 2, win[0].stop // 2), slice(win[1].start // 2, win[1].stop // 2))
                h, wd = w[0].stop - w[0].start, w[1].stop - w[1].start
                fr, b = np.empty((F, h, wd, 3), np.float32), base[win]
                seen = {}
                for k in range(F):
                    key = fn.key(k) if hasattr(fn, "key") else k
                    if key not in seen:
                        rgb, a = fn(X, Y, k)
                        a = np.clip(a, 0, 1)[..., None]
                        seen[key] = (b * (1 - a) + np.asarray(rgb, np.float32) * a).reshape(h, 2, wd, 2, 3).mean((1, 3))
                    fr[k] = seen[key]
                ok = np.ones((h, wd), bool) if over else cov[w] < 0.5
                if free is not None:
                    ok &= free[w]
                ok &= (self.lab[w] == 0) | over
                sp = (fr.max(0) - fr.min(0)).max(-1)
                still = ok & (sp < 0.05)
                m2 = E.scale_mask(still, 2, 2)
                mean = np.repeat(np.repeat(fr.mean(0), 2, 0), 2, 1)
                self.rgb[win][m2] = mean[m2]
                base[win][m2] = mean[m2]
                mv = ok & ~still
                hist.append(fr[:, mv].transpose(1, 0, 2))
                where.append((w, mv))
            P = np.concatenate(hist)
            if not len(P):
                print("  %s: nothing moves there" % g)
                continue
            lab, cen = self.medoids(P, j["n"]) if g in crisp else C.kmeans(P, j["n"])
            i = self.run(g, len(cen), [[tuple(255 * c) for c in cen[:, k]] for k in range(F)], j["ms"], j["kind"])
            at = 0
            for w, mv in where:
                c = int(mv.sum())
                v = i + lab[at:at + c]
                if g == "pendulum":                                    # a pixel no history suits is better left as wall
                    v[((P[at:at + c] - cen[lab[at:at + c]]) ** 2).mean((1, 2)) > 0.03] = 0
                self.lab[w][mv] = v
                at += c
            if verbose:
                print("  %-12s %5d px, %3d frames of %3d ms, %2d colours, rms error %.3f"
                      % (g, len(P), F, j["ms"], len(cen), np.sqrt(((P - cen[lab]) ** 2).mean())))
        self.jobs = {}

    @staticmethod
    def medoids(P, n, size=2200, passes=4):
        """n real histories that stand best for all the others: k-medoids, built greedily, then swapped."""
        A = E.oklab(P.reshape(-1, 3)).reshape(len(P), -1) / math.sqrt(P.shape[1])
        pick = np.random.default_rng(SEED).permutation(len(A))[:size]
        S = A[pick]
        sq = (S ** 2).sum(1)
        D = np.maximum(sq[:, None] + sq[None] - 2 * S @ S.T, 0)
        med, near = [], np.full(len(S), 9.0, np.float32)
        for _ in range(n):
            med.append(int(np.minimum(near[:, None], D).sum(0).argmin()))
            near = np.minimum(near, D[:, med[-1]])
        for _ in range(passes):
            moved = False
            for k in range(n):
                rest = D[:, med[:k] + med[k + 1:]].min(1)
                cost = np.minimum(rest[:, None], D).sum(0)
                c = int(cost.argmin())
                if cost[c] < cost[med[k]] - 1e-5:
                    med[k], moved = c, True
            if not moved:
                break
        B = S[med]
        lab = ((A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None]).argmin(1)
        return lab, P[pick[med]]


# ============================================================= surfaces and light ==
class Room:
    """What the painters share: noise, and the dial's light at every point of the room."""

    def __init__(self):
        rng = np.random.default_rng(SEED)
        self.n1 = E.fbm(rng, 26, 5, 0.55)
        self.n2 = E.fbm(rng, 90, 4, 0.5)
        self.n3 = E.fbm(rng, 5, 2, 0.6)
        q = np.hypot(E.XM - CX, E.YM - CY)
        up = np.clip((CY - E.YM) / 260, -1, 1)
        self.light = np.exp(-np.maximum(q - DR, 0) / 34.0) * 0.62 + np.exp(-np.maximum(q - DR, 0) / 105.0) * 0.30 - 0.05 * up

    def grain(self, u, w):
        """Oak: u runs along the grain, w across it (true units)."""
        a = E.sample(self.n1, np.mod(u * 0.16, 300) * 2, np.mod(w * 2.1, 700) / E.DY * 0.9)
        b = E.sample(self.n2, np.mod(u * 0.3 + 40, 300) * 2, np.mod(w * 1.3 + 90, 700) / E.DY * 0.9)
        rings = np.abs(np.mod(b * 9 + a * 2, 1.0) - 0.5) * 2
        return (a - 0.5) * 0.55 + (rings - 0.5) * 0.16


def oak(R, sl, v, pw=14.0, along="x", seed=0, light=0.55, joints=True):
    """Boards: value v (0..1) plus the dial's light."""
    X, Y = E.XM[sl], E.YM[sl]
    u, w = (X, Y) if along == "x" else (Y, X)
    i = np.floor(w / pw)
    r = np.mod(np.sin(i * 12.9898 + seed * 7.1) * 43758.5453, 1.0)
    r2 = np.mod(np.sin(i * 78.233 + seed * 3.7) * 12543.21, 1.0)
    g = R.grain(u + r * 180, w + r2 * 60)
    ln = 110 + 60 * r2
    end = np.mod(u + r * 210, ln)
    t = v + g * 0.36 + (r - 0.5) * 0.07
    t = t * (0.62 + 1.0 * light * R.light[sl] * 2) + 0.18 * light * R.light[sl]
    if joints:
        e = np.mod(w, pw)
        t = np.where(e < 0.8, t * 0.35, np.where(e < 1.6, t * 1.22 + 0.02, np.where(e > pw - 0.7, t * 0.75, t)))
        t = np.where(end < 0.8, t * 0.4, t)
        nail = np.hypot(np.minimum(end, ln - end) - 4, np.minimum(np.abs(e - 3.6), np.abs(e - pw + 3.2)))
        t = np.where(nail < 0.9, t * 0.35, t)
    return rc("oak", np.clip(t, 0, 1))


def beam(t, R, a, b, w, v=0.42, cover=False, light=0.3, shade=0.6):
    """A squared timber from a to b, w true units thick."""
    A, B = T(a), T(b)
    sl = E.bwin([a, b], w + 6)
    X, Y = E.XM[sl], E.YM[sl]
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    ux, uy = (B[0] - A[0]) / ln, (B[1] - A[1]) / ln
    s, q = (X - A[0]) * ux + (Y - A[1]) * uy, -(X - A[0]) * uy + (Y - A[1]) * ux
    d = np.maximum(np.abs(q) - w / 2, np.maximum(-s, s - ln))
    t.paint(sl, shade * np.clip(1 - np.maximum(d - 0.5, 0) / 4, 0, 1), (0, 0, 0.02))
    g = R.grain(s + a[0] * 3, q + a[1] * 5)
    up = q if ux * 0.83 + uy * -0.55 > 0 else -q                       # which long edge faces the light
    val = v + g * 0.4 + 0.26 * E.smooth(-w / 2 + 1.8, -w / 2, up) - 0.24 * E.smooth(w / 2 - 2.2, w / 2, up)
    val = val * (0.8 + light * R.light[sl])
    t.paint(sl, E.aa(d - 0.7), (0, 0, 0.02), cover=cover)
    t.paint(sl, E.aa(d), rc("oak", np.clip(val, 0, 1)), cover=cover)


def rivet(t, x, y, r=1.3, ramp="iron", cover=False):
    sl = E.bwin([(x, y)], r + 3)
    X, Y = E.XM[sl] - x, E.YM[sl] - y * ASP
    q = np.hypot(X, Y)
    t.paint(sl, E.aa(np.hypot(X - 0.6, Y - 0.8) - r - 0.4) * 0.7, (0, 0, 0.01), cover=cover)
    t.paint(sl, E.aa(q - r), rc(ramp, np.clip(0.62 - 0.4 * (X * 0.55 + Y * 0.83) / r, 0, 1)), cover=cover)


# ==================================================================== the sky ==
def streaks(X, Y):
    """Long evening clouds: (how much cloud, where along it), for the dial's glass and the belfry's air."""
    out, ph = np.zeros(X.shape, np.float32), np.zeros(X.shape, np.float32)
    for x, y, a, b, k in STREAKS:
        u = (X - x) / a
        yy = Y - y - 2.2 * np.sin(X * 0.055 + y) - 1.1 * np.sin(X * 0.13 + y * 2)
        thick = b * np.sqrt(np.clip(1 - u * u, 0, 1)) * (0.72 + 0.28 * np.sin(X * 0.21 + y) * np.sin(X * 0.077 + 1.7 * y))
        d = np.where(yy > 0, yy / np.maximum(thick * 0.55, 1e-3), -yy / np.maximum(thick, 1e-3))
        m = np.clip(1.25 - d, 0, 1) * (np.abs(u) < 1)
        ph = np.where(m > out, X / 46.0 + k + yy * 0.02, ph)
        out = np.maximum(out, m)
    return out, ph


STREAKS = [(CX - 34, CY - 49, 52, 6.0, 0.0), (CX - 8, CY - 26, 60, 4.6, 0.4), (CX + 52, CY - 3, 40, 3.6, 0.8),
           (CX - 62, CY - 5, 34, 3.8, 0.2),
           (118, 70, 66, 6.0, 0.6), (236, 100, 58, 5.0, 0.1), (60, 106, 62, 5.4, 0.3), (60, 32, 70, 6.5, 0.7), (285, 24, 44, 5.0, 0.35)]


def paint_sky(t, R):
    """The air outside, over the whole plate above line 126 and behind the dial."""
    Y = E.YM
    sl = E.mwin(0, 0, W, 130)
    h = np.clip(Y[sl] / (126 * ASP), 0, 1) * 0.50 + (R.n2[sl] - 0.5) * 0.10
    t.paint(sl, np.ones(h.shape), rc("sky", h))
    sl = E.bwin([DC], DR + 2)
    X, Y = E.XM[sl], E.YM[sl]
    h = np.clip((Y - (CY - 100)) / 134.0, 0, 1)
    sx, sy = SUN
    q = np.hypot(X - sx, (Y - sy) * 1.12)
    v = 0.06 + 0.70 * h ** 1.15 + 0.42 * np.exp(-q / 34.0) - 0.05 * np.abs(X - sx) / 100 + (R.n2[sl] - 0.5) * 0.10
    t.paint(sl, np.ones(h.shape), rc("sky", np.clip(v, 0, 1)))
    t.paint(sl, E.aa((q - 12.0) * 0.4), col("sun", 0))
    t.paint(sl, E.aa((q - 9.2) * 0.5), col("sun", 1))


SUN = (CX - 33.0, CY + 20.0)
HORIZ = CY + 36.0                                        # where the far roofs begin, true units
DECK = CY + 57.0                                         # the viaduct's deck


def skyline(kind, X):
    """The top of a row of buildings, as a height above DECK for every x (true units)."""
    x = X - CX
    h = np.zeros(X.shape, np.float32)

    def box(c, w, top):
        np.maximum(h, np.where(np.abs(x - c) < w / 2, top, 0), out=h)

    def gable(c, w, eave, ridge):
        np.maximum(h, np.where(np.abs(x - c) < w / 2, eave + (ridge - eave) * (1 - np.abs(x - c) / (w / 2)), 0), out=h)

    def dome(c, w, base, k=1.0):
        np.maximum(h, np.where(np.abs(x - c) < w / 2, base + k * np.sqrt(np.clip((w / 2) ** 2 - (x - c) ** 2, 0, None)), 0), out=h)

    if kind == "far":
        for c, w, top in ((-104, 16, 20), (-90, 12, 24), (-76, 18, 21), (-58, 14, 25), (-44, 10, 22), (-20, 22, 21), (0, 14, 26), (16, 14, 22),
                          (30, 12, 27), (62, 16, 23), (78, 14, 27), (94, 16, 22), (108, 14, 24)):
            box(c, w, top)
        for c, w, e, r in ((-98, 9, 20, 28), (-64, 10, 22, 32), (-10, 12, 20, 28), (22, 9, 20, 30), (70, 12, 22, 31), (100, 12, 22, 30)):
            gable(c, w, e, r)
        box(44, 26, 25), box(44, 17, 31), dome(44, 15, 32, 1.15), box(44, 4.4, 45), gable(44, 3.4, 45, 56)       # the great dome
        for c in (-82, -36, 88):
            gable(c, 5.4, 26, 50 if c != -36 else 44), box(c, 5.4, 26)                                            # spires
    elif kind == "mid":
        for c, w, e, r in ((-100, 20, 12, 19), (-80, 18, 14, 21), (-61, 16, 11, 19), (-43, 18, 14, 20), (-24, 16, 10, 17), (-7, 18, 13, 21), (12, 16, 10, 18),
                           (72, 20, 13, 20), (92, 18, 11, 19), (108, 16, 14, 20)):
            gable(c, w, e, r)
            box(c - w * 0.28, 2.4, r + 1.6), box(c + w * 0.30, 2.2, r - 0.2)
        for c, top in ((-52, 36), (-46, 31), (26, 34)):                                                          # works' chimneys
            np.maximum(h, np.where(np.abs(x - c) < 1.7, top, 0), out=h)
    elif kind == "near":
        for c, w, e, r in ((-106, 22, 7, 13), (-86, 17, 6, 12), (-70, 14, 8, 14), (-16, 15, 6, 11.5), (0, 16, 8, 14), (17, 15, 5, 11), (88, 18, 6, 12), (106, 18, 8, 14)):
            gable(c, w, e, r)
            box(c - w * 0.25, 2.2, r + 1.2)
        dome(52, 46, 2.0, 0.80), box(52, 46, 4)                                                                  # the train shed
        dome(-43, 30, 2.0, 0.74), box(-43, 30, 4)
    return h


def paint_city(t, R):
    sl = E.bwin([DC], DR + 2)
    X, Y = E.XM[sl], E.YM[sl]
    sx, sy = SUN
    warm = np.exp(-np.hypot(X - sx, (Y - sy) * 1.2) / 30.0)
    up = DECK - Y
    for kind, v, hz in (("far", 0.86, 0.55), ("mid", 0.52, 0.34), ("near", 0.20, 0.10)):
        hgt = skyline(kind, X)
        d = hgt - up                                                 # > 0 inside
        c = rc("city", np.clip(v + 0.10 * (up / 30.0), 0, 1))
        glow = np.clip(hz * (0.18 + 1.1 * warm), 0, 0.75)[..., None]
        c = c * (1 - glow) + rc("sky", 0.62 + 0.3 * warm) * glow
        t.paint(sl, np.clip(d * 0.9 + 0.5, 0, 1) * (up > -1), c)
        rim = np.clip(1 - np.abs(d - 0.7) * 1.3, 0, 1) * (up > 0) * np.clip(warm * 1.7, 0, 1)
        t.paint(sl, rim * 0.8, rc("sky", 0.95))
    # glass in the two train sheds: fans of panes with the sunset in them
    for c, w, k in ((52, 46, 0.80), (-43, 30, 0.74)):
        x, y = X - CX - c, up - 2.0
        r = np.hypot(x, y / k)
        th = np.arctan2(y, x)
        fan = (r < w / 2 - 2.6) & (y > 0.5) & (r > w * 0.13)
        bars = (np.abs(np.mod(th / (math.pi / 10) + 0.5, 1) - 0.5) * math.pi / 10 * r < 0.55) | (np.abs(r - w * 0.33) < 0.6)
        t.paint(sl, fan * 1.0, rc("sky", np.clip(0.46 + 0.30 * y / w * 2 + 0.25 * warm, 0, 1)))
        t.paint(sl, (fan & bars) * 0.9, col("city", 0))
        t.paint(sl, ((r <= w * 0.13) & (y > 0)) * 1.0, col("city", 0))
    # the river, under a viaduct
    d = Y - DECK
    riv = np.clip(d / 50.0, 0, 1)
    rip = np.sin(Y * 2.3 + 1.5 * np.sin(X * 0.09)) * np.sin(X * 0.17 + Y * 0.9)
    col_ = np.exp(-(((X - sx) / (6 + d * 0.28)) ** 2))
    v = 0.66 - 0.52 * riv + 0.10 * rip + col_ * (0.34 + 0.30 * (rip > 0.1))
    t.paint(sl, (d > 0) * 1.0, rc("sky", np.clip(v, 0.02, 1)))
    ar = np.abs(np.mod(X - CX + 11, 22) - 11)
    arch = np.maximum(ar - 8.2, 9.0 - np.sqrt(np.clip(8.2 ** 2 - ar ** 2, 0, None)) - (d - 4.0) + 0.0)
    via = (d > -2.2) & (d < 21) & ((d < 4.4) | (arch > 0))
    t.paint(sl, via * 1.0, rc("city", np.clip(0.30 - 0.012 * d, 0, 1)))
    t.paint(sl, ((d > -2.4) & (d < -1.2)) * 1.0, rc("sky", np.clip(0.45 + 0.5 * warm, 0, 1)))
    t.paint(sl, ((d > 3.2) & (d < 4.2)) * 0.8, col("city", 3))
    t.paint(sl, ((d >= 21) & (d < 30) & (arch > 0)) * 0.5 * (rip > -0.3), col("city", 1))       # its reflection


# ==================================================================== the dial ==
R_OUT, R_NUM, R_IN = 106.0, 94.0, 82.0


def dial_polar(sl):
    X, Y = E.XM[sl] - CX, E.YM[sl] - CY
    return X, Y, np.hypot(X, Y), np.arctan2(Y, X)


def tracery(X, Y, q, th):
    """The cast-iron frame that holds the panes: its distance field."""
    a = np.mod(th / (TAU / 12), 1.0) - 0.5                            # 0 in the middle of a pane, the bars at +-0.5
    an = a * TAU / 12
    bars = np.abs(q * np.sin((0.5 - np.abs(a)) * TAU / 12)) - 0.62
    bars = np.where((q > 25) & (q < R_IN), bars, 9)
    rc_ = 63.0                                                         # each pane is an arch
    rad = rc_ * math.sin(TAU / 24) - 0.6
    px, py = q * np.cos(an) - rc_, q * np.sin(an)
    ring = np.hypot(px, py)
    arch = np.where(px > 0, np.abs(ring - rad) - 0.5, 9)
    eye = np.abs(np.hypot(q * np.cos((0.5 - np.abs(a)) * TAU / 12) - 75.0, q * np.sin((0.5 - np.abs(a)) * TAU / 12)) - 3.4) - 0.45
    d = np.minimum(np.minimum(bars, arch), np.where(q < R_IN, eye, 9))
    d = np.minimum(d, np.abs(q - R_IN) - 1.2)
    d = np.minimum(d, np.abs(q - 25.0) - 0.8)
    return d


def paint_dial(t, R):
    sl = E.bwin([DC], DR + 14)
    X, Y, q, th = dial_polar(sl)
    inside = q < R_OUT + 1
    # the glass: a little milk in it, more at the edge of each pane
    d = tracery(X, Y, q, th)
    milk = np.clip(1 - (d - 0.5) / 5.0, 0, 1) ** 2 * 0.16 * (q < R_IN)
    t.paint(sl, milk, col("opal", 3))
    # the chapter ring: opal glass, lit through by the sky behind it
    hy = np.clip((Y + 60) / 120, 0, 1)
    sx, sy = SUN[0] - CX, SUN[1] - CY
    near = np.exp(-np.hypot(X - sx, Y - sy) / 60)
    v = 0.42 + 0.34 * hy + 0.35 * near - 0.12 * np.clip(Y / 100, 0, 1) + 0.07 * np.cos((q - R_NUM) / 12 * math.pi)
    t.paint(sl, (inside & (q > R_IN)) * 0.93, rc("opal", np.clip(v, 0, 1)))
    t.paint(sl, E.aa(d) * inside, col("city", 2))
    # the iron rim it is all bolted into
    rim = np.maximum(R_OUT - q, q - (DR + 5))
    t.paint(sl, 0.7 * np.clip(1 - np.maximum(q - DR - 5, 0) / 9, 0, 1) * (q > DR), (0, 0, 0.02))
    t.paint(sl, E.aa(rim - 0.8), (0, 0, 0.02))
    lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)
    prof = 0.34 + 0.26 * lit * np.sign(q - (R_OUT + 5.5)) * E.smooth(1.0, 4.5, np.abs(q - (R_OUT + 5.5)))
    c = rc("iron", np.clip(prof + (R.n3[sl] - 0.5) * 0.12, 0, 1))
    t.paint(sl, E.aa(rim), c)
    t.paint(sl, E.aa(np.abs(q - (R_OUT + 1.1)) - 1.0), rc("opal", np.clip(0.35 + 0.5 * near + 0.3 * hy, 0, 1)))   # light on its inner lip
    for k in range(24):
        an = (k + 0.5) * TAU / 24
        rivet(t, CX + (R_OUT + 5.6) * math.cos(an), (CY + (R_OUT + 5.6) * math.sin(an)) / ASP, 1.5)


ROMAN = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


def numeral_place(k):
    a = -math.radians(30 * k)                                          # seen from behind: the hours go round to the LEFT
    return (CX + R_NUM * math.sin(a), (CY - R_NUM * math.cos(a)) / ASP), math.degrees(a)


def numeral_mask(k, h=16.5):
    """Hour k as a world-resolution mask, drawn by the kit's own roman() on a blank."""
    blank = np.zeros((E.MH, E.MW, 3), np.float32)
    keep = NUM.rgb
    NUM.rgb = blank
    c, a = numeral_place(k)
    NUM.roman(c, ROMAN[k], h, ramp="wall", v=1.0, angle=a, mirror=True, bold=1.55)
    NUM.rgb = keep
    return blank[..., 0]


NUM = None


HOUR_AT = dict(dusk=149.0, dawn=172.0, twelve=6.0)                 # degrees clockwise from the top, seen from inside
MINUTES = (68, 54, 40, 26)                                         # the last minutes of the hour


def hand_field(sl, deg, length, neck, wide, tail):
    """A spade hand and its counterweight, on the world grid: < 0 inside. It is narrow at the hub and wide far
    out, so that no two places of one hand want the same pixels: each place then keeps its own piece of sky."""
    a = math.radians(deg)
    x, y = E.XW[sl] - CX, E.YW[sl] - CY
    s, q = x * math.sin(a) - y * math.cos(a), np.abs(x * math.cos(a) + y * math.sin(a))
    stem = np.where((s > 10) & (s < neck + 4), np.interp(s, [10, neck], [1.5, 2.3]), -9)
    leaf = np.where((s > neck) & (s < length), wide * np.interp((s - neck) / (length - neck), [0, 0.14, 0.36, 0.62, 1], [0.25, 0.82, 1, 0.58, 0.04]), -9)
    collar = 3.7 - np.abs(s - neck + 3.5) * 1.6
    back = np.where((s < -10) & (s > -tail), np.interp(-s, [10, tail - 7, tail - 6, tail], [1.5, 1.7, 3.1, 3.3]), -9)
    return q - np.maximum(np.maximum(stem, leaf), np.maximum(collar, back))


def hands(t):
    """The two hands, whole, over the tracery. Under each place of a hand its pixels know what they hide: the
    sky in two or three shades, and the iron; and a pale edge of light parts it from the ironwork."""
    small = E.reduce2(t.rgb)
    sl = E.bwin([DC], 92, "w")
    L = E.oklab(small[sl].reshape(-1, 3)).reshape(small[sl].shape)[..., 0]
    thr = np.tile(E.BAYER4, (161, 81))[sl]
    x, y = E.XW[sl] - CX, E.YW[sl] - CY
    r = np.hypot(x, y)
    bar = (tracery(x, y, r, np.arctan2(y, x)) < 0.35) & (r < R_IN + 1.6)
    taken = np.zeros(thr.shape, bool)

    def places(name, fields, angles, shades, first, ms):
        cols, what = [], []
        bodies = []
        for d in fields:
            m = (d < 0) & ~taken
            taken[m] = True
            bodies.append(m)
        out = []
        for p, (d, m) in enumerate(zip(fields, bodies)):
            # the minute hand's blade is in the evening and its tail in the sunset: the tail has shades of its own,
            # and against that light it wants no pale edge
            a = math.radians(angles[p])
            tail = (x * math.sin(a) - y * math.cos(a) < 0) & (shades == 2)
            edge = (d >= 0) & (d < 1.25) & ~taken & ~bar & ~tail & (r < R_IN) & (r > 13)
            taken[edge] = True
            parts = ((m & ~tail, 2, 0), (m & tail, 2, 0), (edge, 1, 1)) if shades == 2 else ((m & ~bar, 3, 0), (m & bar, 1, 0), (edge, 2, 1))
            for part, n, e in parts:
                v = L[part]
                order, px = np.argsort(v), small[sl][part]
                k = max(1, len(order) // (3 * n))
                at = [order[int((len(order) - k) * g / max(n - 1, 1)):][:k] for g in range(n)] if n > 1 else [order]
                if n == 2:                                             # two shades: near enough to each other not to speckle
                    at = [order[:len(order) // 2], order[len(order) // 2:]]
                f = np.interp(v, [v[o].mean() + 1e-5 * g for g, o in enumerate(at)], range(n))
                f = np.minimum(np.floor(f) + ((f % 1) > 0.25 + 0.5 * thr[part]), n - 1).astype(int)
                out.append((part, len(cols) + f))
                cols += [px[o].mean(0) * 255 for o in at]
                what += [(p, e)] * n
        cols = [tuple(c) for c in cols]
        t.hands[name] = (cols, what)
        i = t.run(name, len(cols), t.hand_frames(name, first), ms, "state")
        for m, k in out:
            t.lab[sl][m] = i + k
    t.hands = {}
    n = len(MINUTES)
    t.walk = [k for k in range(n) for _ in range(4)] + [n - 1] + list(range(n - 2, 0, -1))
    places("hour", [hand_field(sl, HOUR_AT[k], 57, 31, 7.4, 28) for k in ("dusk", "dawn", "twelve")], list(HOUR_AT.values()), 3, [0], 1000)
    places("minute", [hand_field(sl, d, 84, 55, 5.6, 31) for d in MINUTES], MINUTES, 2, t.walk, 280)


# ================================================================ the belfry ==
def inside_gable():
    return E.sd_poly(E.XM, E.YM, [T(p) for p in (LFOOT, APEX, RFOOT, (312, 660), (8, 660))])


def paint_belfry(t, R):
    sl = E.mwin(0, 0, W, 130)
    X, Y = E.XM[sl], E.YM[sl]
    # far roofs along the bottom of the open side, and the parapet
    x = X
    h = 9 + 4 * (np.mod(x, 37) < 20) + 5 * np.maximum(0, 1 - np.abs(np.mod(x, 53) - 20) / 9) + 13 * np.maximum(0, 1 - np.abs(x - 97) / 4)
    t.paint(sl, (Y > 119 * ASP - h) * 1.0, rc("city", 0.66))
    h = 3 + 4 * (np.mod(x + 11, 29) < 14) + 6 * np.maximum(0, 1 - np.abs(np.mod(x + 9, 61) - 20) / 10) + 5 * (np.mod(x, 43) < 3)
    t.paint(sl, (Y > 120 * ASP - h) * 1.0, rc("city", 0.30))
    # louvres, in the two low corners
    for x0, x1, y0 in ((8, 70, 80), (278, 312, 60)):
        s2 = E.mwin(x0, y0, x1, 122)
        X2, Y2 = E.XM[s2], E.YM[s2]
        e = np.mod(Y2, 9.0)
        v = np.where(e < 1.3, 0.66, np.where(e < 5.8, 0.40 - 0.035 * e, 0)) + (R.n1[s2] - 0.5) * 0.25
        t.paint(s2, np.ones(e.shape), rc("oak", np.clip(np.where(e < 6.4, v, 0.0), 0, 1)))
        t.paint(s2, (e >= 6.4) * 0.8, rc("sky", 0.16 + 0.2 * (Y2 / 150)))
    # the frame
    beam(t, R, (72, 60), (72, 122), 8, 0.36)
    beam(t, R, (277, 40), (277, 122), 8, 0.36)
    beam(t, R, (214, 14), (214, 50), 9, 0.44)
    beam(t, R, (174, 47), (212, 25), 6, 0.38)
    beam(t, R, (254, 47), (216, 25), 6, 0.36)
    beam(t, R, (112, 82), (146, 52), 6, 0.36)
    beam(t, R, (60, 84), (316, 84), 9, 0.42)
    beam(t, R, (128, 48), (290, 48), 11, 0.48)
    for x_, y_ in ((72, 84), (277, 84), (277, 48), (214, 48)):         # iron straps
        s2 = E.bwin([(x_, y_)], 10)
        d = E.sd_box(E.XM[s2], E.YM[s2], x_ - 6, y_ * ASP - 6, x_ + 6, y_ * ASP + 6)
        t.paint(s2, E.aa(d - 0.7), (0, 0, 0.02))
        t.paint(s2, E.aa(d), C.shade(d, 1.2, "iron", 0.52))
        for dx, dy in ((-3.2, -2.7), (3.2, -2.7), (-3.2, 2.7), (3.2, 2.7)):
            rivet(t, x_ + dx, y_ + dy, 1.0)
    # the hammer of the great bell: its head, its lever, and the rod that comes up from the works
    for a, b, w, v in (((234, 122), (234, 90), 1.3, 0.62), ((234, 90), (226, 76), 1.6, 0.70), ((234, 90), (243, 95), 1.6, 0.6)):
        s2 = E.bwin([a, b], 6)
        d = E.sd_seg(E.XM[s2], E.YM[s2], T(a), T(b)) - w
        t.paint(s2, E.aa(d - 0.8), (0, 0, 0.02))
        t.paint(s2, E.aa(d), C.shade(d, 1.0, "iron", v + 0.15))
    s2 = E.bwin([(225, 75)], 9)
    d = E.sd_box(E.XM[s2], E.YM[s2], 221, 75 * ASP - 3.4, 230, 75 * ASP + 3.4)
    t.paint(s2, E.aa(d - 0.8), (0, 0, 0.02))
    t.paint(s2, E.aa(d), C.shade(d, 1.4, "iron", 0.72))
    rivet(t, 234, 90, 1.7, "brass")


def paint_outside(t, R, gd):
    """What is not table: the copper roof, the air over it, and the tower's stone down each side."""
    sl = E.mwin(0, 0, W, 128)
    X, Y = E.XM[sl], E.YM[sl]
    d = gd[sl]
    ax, ay = T(APEX)
    for foot, side in ((LFOOT, -1), (RFOOT, 1)):
        fx, fy = T(foot)
        ln = math.hypot(fx - ax, fy - ay)
        ux, uy = (fx - ax) / ln, (fy - ay) / ln
        s = (X - ax) * ux + (Y - ay) * uy
        n = -(X - ax) * uy + (Y - ay) * ux
        n = np.abs(n)
        m = (d > 0) & (n < 19) & (np.sign(X - ax) == side) & (Y < 126 * ASP)
        e = np.mod(s, 13.0)
        v = (0.50 if side < 0 else 0.26) + 0.34 * np.exp(-((e - 1.2) / 0.9) ** 2) - 0.30 * np.exp(-((e - 3.2) / 1.0) ** 2)
        v = v + (R.n1[sl] - 0.5) * 0.5 - 0.012 * n - 0.3 * (np.mod(n + 40 * np.floor(s / 13.0) * 0.37, 16) < 0.9)
        t.paint(sl, m * 1.0, rc("verd", np.clip(v, 0, 1)))
        t.paint(sl, ((np.abs(n - 18.4) < 1.3) & m) * 1.0, rc("verd", 0.95 if side < 0 else 0.6))
        t.paint(sl, ((np.abs(n - 20) < 0.9) & (d > 0) & (np.sign(X - ax) == side)) * 0.6, (0.01, 0.01, 0.04))
    s2 = E.mwin(196, 0, 232, 16)                                       # the finial
    X2, Y2 = E.XM[s2] - ax, E.YM[s2]
    f = np.minimum(np.abs(X2) - 1.0, np.hypot(X2, Y2 - 6.4) - 3.1)
    f = np.minimum(f, np.maximum(np.abs(X2) - (Y2 - 9) * 1.5, np.maximum(9 - Y2, Y2 - 17)))
    t.paint(s2, E.aa(f - 0.8), (0, 0, 0.03))
    t.paint(s2, E.aa(f), C.shade(f, 1.4, "brass", 0.68))
    for x0, x1 in ((0, 8), (312, 320)):                                # the tower's stone
        s2 = E.mwin(x0, 124, x1, H)
        X2, Y2 = E.XM[s2], E.YM[s2]
        row = np.floor(Y2 / 17)
        e = np.mod(Y2, 17)
        v = 0.34 + 0.12 * np.mod(np.sin(row * 7.7 + x0) * 99, 1) + (R.n1[s2] - 0.5) * 0.5 + 0.22 * (e < 1.6) - 0.3 * (e > 15.8)
        t.paint(s2, np.ones(v.shape), rc("iron", np.clip(v, 0, 1)))


def bell(c, r, amp, phase, frames):
    """fn(X, Y, k): a bronze bell seen from the side, hung from its headstock, rocking."""
    X0, Y0 = T(c)
    top = Y0 - r * 1.02                                               # the pivot, at the crown

    def fn(X, Y, k):
        a = math.radians(amp) * math.sin(TAU * k / frames + phase)
        x, y = X - X0, Y - top
        x, y = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        hgt = r * 1.72
        u = np.clip((y - r * 0.08) / hgt, 0, 1)
        w = r * (0.40 * np.sqrt(np.clip(u / 0.10, 0, 1)) + 0.17 * E.smooth(0.05, 0.55, u) + 0.43 * u ** 3.4)
        d = np.maximum(np.abs(x) - w, np.maximum(r * 0.08 - y, y - r * 0.08 - hgt)) * 0.9
        q = np.clip(x / np.maximum(w, 1), -1, 1)
        v = 0.50 - 0.34 * q + 0.42 * np.exp(-((q + 0.48) / 0.17) ** 2) - 0.25 * E.smooth(0.2, 0.9, q) + 0.34 * E.smooth(0.86, 0.96, q)
        for at, wd, k2 in ((0.24, 0.016, 0.30), (0.30, 0.016, 0.30), (0.74, 0.02, 0.34)):   # raised lines
            v = v + k2 * np.exp(-((u - at) / wd) ** 2) - k2 * 0.8 * np.exp(-((u - at - 0.035) / wd) ** 2)
        v = v + 0.30 * E.smooth(0.90, 0.96, u)
        rgb = rc("brass", np.clip(v, 0.04, 1))
        cl = np.hypot(x + r * 0.55 * math.sin(a) * 6, y - hgt - r * 0.12) - r * 0.17            # the clapper
        out, al = np.where((d < 0)[..., None], rgb, 0.0), E.aa(d - 0.9)
        out = np.where(((cl < 0) & (d > 0))[..., None], rc("iron", 0.55), out)
        al = np.maximum(al, E.aa(cl - 0.8))
        yo = np.maximum(np.abs(x) - r * 0.16, np.abs(y) - r * 0.12)
        out = np.where(((yo < 0) & (d > 0))[..., None], rc("iron", 0.5), out)
        return out * 1.0, np.maximum(al, E.aa(yo - 0.7))
    return fn


# ================================================================ the movement ==
R_POCK, POCKETS = 37.4, GN // 4


DARK = np.array((0.02, 0.02, 0.025), np.float32)


PHASES = 16
SPOKE = [0.98, 0.80, 0.70, 0.46]                                   # a wall or a spoke, lit edge to shaded edge
WINDOW = [0.0, 0.0, 0.01, 0.02, 0.03, 0.05, 0.07, 0.09, 0.12, 0.15, 0.19, 0.12]      # and the hollow after it, a little light at its far side


def still_wheel(t, g, hoops, hub):
    """What of a wheel does not change as it turns: the dark behind it, its rim, its hoops, its hub."""
    t.shadow(g.c, g.tip)
    c = T(g.c)
    sl = g.win()
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
    q = np.hypot(X, Y) + 1e-6
    lit = -(X * 0.55 + Y * 0.83) / q
    t.paint(sl, E.aa(q - g.root), DARK)
    for r, w, ramp, v in hoops:
        t.paint(sl, E.aa(np.abs(q - r) - w - 0.7), DARK)
        t.paint(sl, E.aa(np.abs(q - r) - w), rc(ramp, np.clip(v + 0.34 * lit * np.sign(q - r) * E.smooth(0, 1.4, np.abs(q - r)), 0, 1)))
    t.paint(sl, E.aa(q - hub - 0.8), DARK)
    t.paint(sl, E.aa(q - hub), C.shade(q - hub, 1.6, "brass", C.brushed(X, Y, (0, 0), 0.60)))
    t.paint(sl, E.aa(q - hub * 0.36), rc("brass", 0.12))


def turn_wheels(t, wheels, ms):
    """Spokes, and the walls between the great wheel's nine pockets. All of them are cut to the same share of
    their pitch, so ONE set of sixteen colours turns every one of them, exactly, a quarter of a tooth a frame."""
    prof = [tuple(255 * rc("iron", v)) for v in SPOKE] + [tuple(255 * (rc("iron", v) * 0.55 + DARK * 0.45)) for v in WINDOW]
    i = t.run("arms", PHASES, [[prof[(k - f) % PHASES] for k in range(PHASES)] for f in range(PHASES)], ms)
    free = (t.cover_w() < 0.5) & (E.XW > 9) & (E.XW < 311)
    for g, arms, bands in wheels:
        c = T(g.c)
        x, y = E.XW - c[0], E.YW - c[1]
        q = np.hypot(x, y)
        ph = g.way * (np.arctan2(y, x) - g.off) * arms / TAU
        for a, b in bands:
            m = (q > a) & (q < b) & free & (t.lab == 0)
            t.lab[m] = i + (np.floor(ph * PHASES).astype(int) % PHASES)[m]


def turn_teeth(t, gears, motion, ms, free):
    """The kit's train(), for the teeth alone (and the whole face of a wheel that has no spokes)."""
    for g in gears:
        c, cut = T(g.c), g.root - 1.6
        if not (g.spokes or g.inner) and free.sum() > 9999:                      # (the ones under the grating are painted there)
            t.shadow(g.c, g.tip)
            sl = g.win()
            rgb, a = g.draw(E.XM[sl], E.YM[sl], 0)
            t.paint(sl, np.where(np.hypot(E.XM[sl] - c[0], E.YM[sl] - c[1]) <= cut, a, 0), rgb)

        def rim(X, Y, k, g=g, c=c, cut=cut):
            rgb, a = g.draw(X, Y, motion[k])
            return rgb, np.where(np.hypot(X - c[0], Y - c[1]) > cut, a, 0)
        t.animate("teeth", g.win(), rim, len(motion), 8, ms, free=free)


def paint_floor(t, R):
    """Every board the ball can roll on below the belfry, by the dial's light."""
    sl = E.mwin(0, 118, W, 402)
    t.paint(sl, np.ones(R.n1[sl].shape), oak(R, sl, 0.30, 17, "y", 1))
    sl = E.mwin(0, 396, W, 640)
    t.paint(sl, np.ones(R.n1[sl].shape), oak(R, sl, 0.33, 16, "x", 3))
    beam(t, R, (0, 123), (320, 123), 10, 0.46)
    beam(t, R, (0, 399), (320, 399), 6, 0.40)


def light_pool(t, R):
    """The window's light on the loft floor: the dial again, laid down and stretched."""
    sl = E.mwin(8, 402, HX, 625)
    X, Y = E.XM[sl], E.YM[sl]
    v = (Y - 402 * ASP) / (200 * ASP)
    x = (X - 128 - 40 * v) / (0.98 + 0.12 * v)
    y = (Y - 505 * ASP) / 1.12
    q, th = np.hypot(x, y), np.arctan2(y, x)
    d = tracery(x, y, q, th)
    m = np.clip((R_IN + 18 - q) / 7, 0, 1) * np.clip((d + 1.2) / 2.8, 0, 1)
    m = m * 0.85 * np.clip(1.15 - v, 0, 1)
    b = t.rgb[sl]
    b += (np.minimum(b * 2.3 + np.array((0.07, 0.025, 0.01)), 1) - b) * m[..., None]


def bracket(t, R):
    """The casting the pendulum hangs from: solid, its top edge the wall that brings the ball to the left."""
    P = [T(p) for p in ((HX, 396), (178, 412), (174, 417), (180, 421), (204, 420), (228, 412), (252, 408), (HX, 409))]
    sl = E.mwin(166, 390, HX + 2, 426)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, P) - 1.0
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(E.sd_poly(X - 2, Y - 5, P), 0) / 6, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
    v = 0.44 + (R.n3[sl] - 0.5) * 0.14
    t.paint(sl, E.aa(d), C.shade(d, 1.8, "iron", v), cover=True, wall=True)
    for x, y in ((214, 412.5), (238, 407.5), (262, 403.5), (280, 402.5)):
        rivet(t, x, y, 1.6, cover=True)
    s2 = E.bwin([PIV], 10)
    d = E.sd_box(E.XM[s2], E.YM[s2], PIV[0] - 6, PIV[1] * ASP + 4, PIV[0] + 6, PIV[1] * ASP + 13)
    t.paint(s2, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
    t.paint(s2, E.aa(d), C.shade(d, 1.6, "brass", 0.66), cover=True)
    t.screw((PIV[0], PIV[1] + 7), 2.2, "iron", 0.7, cover=True)


ESC, ANCHOR, EM = (258, 449), (258, 421.5), 3.1


def escapement():
    """fn(X, Y, k): at each swing the wheel lets half a tooth by and the anchor rocks over. Two places are all
    that its teeth ever have, so they are exact; its crossings are a run of their own (crossings())."""
    g = C.Gear(ESC, 15, EM, ramp="brass", teeth="escape", hub=4.6, way=1, off=0.12, top=0.66)
    P = T(ANCHOR)

    def fn(X, Y, k):
        over = 2 <= (k + BEGIN) % 24 < 14
        rgb, al = g.draw(X, Y, 0.5 * over)
        al = np.where(np.hypot(X - T(ESC)[0], Y - T(ESC)[1]) < g.root - 3.0, 0, al)
        a = math.radians(9.0 if over else -9.0)
        x, y = X - P[0], Y - P[1]
        x, y = np.abs(x * math.cos(a) - y * math.sin(a)), x * math.sin(a) + y * math.cos(a)
        d = E.sd_pline(x, y, [(0, 0), (9, 1.0), (15.6, 6.0), (15.0, 13.5)]) - (1.9 - 0.04 * y)
        d = np.minimum(d, np.hypot(x, y) - 4.2)
        c = C.shade(d, 1.0, "brass", 0.80)
        out = np.where((d < 0.9)[..., None], np.where((d < 0)[..., None], c, DARK), rgb)
        return out, np.maximum(al, E.aa(d - 0.8))
    fn.key = lambda k: 2 <= (k + BEGIN) % 24 < 14
    return fn, g


def crossings(t, g):
    """The escape wheel's five arms: a sixth of a turn between them goes by in six ticks."""
    prof = [tuple(255 * rc("brass", 0.72)), tuple(255 * rc("brass", 0.20))] + [tuple(255 * DARK)] * 4
    i = t.run("crossings", 6, [[prof[(k - (f + BEGIN + 10) // 12) % 6] for k in range(6)] for f in range(72)], 84)
    x, y = E.XW - T(ESC)[0], E.YW - T(ESC)[1]
    q, ph = np.hypot(x, y), (np.arctan2(y, x) - g.off) * 5 / TAU
    m = (q > 5.4) & (q < g.root - 3.6) & (t.lab == 0) & (t.cover_w() < 0.5)
    t.lab[m] = i + (np.floor(ph * 6).astype(int) % 6)[m]


BOB, PEND, BEGIN = 15.5, 41, 6                                     # its radius; its colours; the clock starts with it at the right


def pit(t, R):
    """The tall slot the pendulum swings in: a frame, the brick of the tower a long way back and dimly lit by the
    dial, the light on its far jamb, and under the bob a brass plate engraved with its degrees."""
    sl = E.bwin([PIV, (PIV[0] - 52, PIV[1] + 60), (PIV[0] + 52, PIV[1] + 112)], 16)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - PIV[0], Y - PIV[1] * ASP
    s, an = np.hypot(x, y), np.arctan2(x, y)
    half = np.where(s > PLEN - 26, BOB + 5, 7 + (BOB - 2) * np.clip(s / (PLEN - 26), 0, 1) ** 2)
    lim = math.radians(SWING) + half / np.maximum(s, half)
    side = (np.abs(an) - lim) * s
    d = np.maximum(side, s - PLEN - BOB - 9)
    t.paint(sl, 0.5 * np.clip(1 - np.maximum(d - 3, 0) / 4, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 3.6), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 3.0), C.shade(d - 3.0, 1.4, "iron", 0.48))
    # the back wall: brick, lighter to the right, where the dial's light falls
    row = np.floor(Y / 6.5)
    e, f = np.mod(Y, 6.5), np.mod(X + 6.5 * np.mod(row, 2), 13)
    tone = np.mod(np.sin(row * 12.99 + np.floor((X + 6.5 * np.mod(row, 2)) / 13) * 78.23) * 4375.85, 1)
    v = 0.215 + 0.08 * np.sin(np.clip(an / lim, -1, 1) * 1.4) + 0.07 * (tone - 0.5) - 0.08 * ((e < 0.9) | (f < 0.9))
    v = v * (0.55 + 0.45 * E.smooth(2, 30, s))
    t.paint(sl, E.aa(d), rc("oak", np.clip(v, 0, 1)) * np.array((0.96, 0.96, 1.10), np.float32))
    t.paint(sl, E.aa(d) * np.clip(1 + (side * (an < 0) - 40 * (an > 0)) / 5, 0, 1) * 0.75, (0.01, 0.01, 0.02))             # the near jamb's shadow
    m = E.aa(d) * E.aa(-side - 4.2) * 0 + E.aa(d) * (side > -3.4) * (an > 0)
    t.paint(sl, m, rc("oak", np.clip(0.44 - 0.05 * (e < 0.9) * 4 + 0.10 * (tone - 0.5), 0, 1)))
    # the degree plate
    p = np.maximum(np.abs(s - PLEN - BOB - 5.4) - 3.4, side + 1.0)
    t.paint(sl, E.aa(p - 0.8), (0, 0, 0.01))
    t.paint(sl, E.aa(p), C.shade(p, 1.0, "brass", 0.44))
    deg = np.degrees(an)
    fine = np.maximum(np.abs(np.mod(deg + 1.5, 3) - 1.5) * s * math.pi / 180 - 0.35, s - PLEN - BOB - 4.6)
    ten = np.maximum(np.abs(np.mod(deg + 6, 12) - 6) * s * math.pi / 180 - 0.6, s - PLEN - BOB - 7.4)
    t.paint(sl, E.aa(p + 0.6) * E.aa(np.minimum(fine, ten)), rc("brass", 0.02))
    return sl





def pendulum(frames):
    """A gridiron rod (bars of two metals, so that heat cannot lengthen it) and a turned brass lens."""
    X0, Y0 = T(PIV)

    # Its places are a third of its own width apart, so that where one leaves off another begins: the fewest
    # edges there can be. They are close to a sine all the same, with the moment's rest at each end.
    q4 = [0.0, 0.24, 0.48, 0.72, 0.96, 0.96, 0.96]
    at = [math.copysign(q4[min(k % 12, 12 - k % 12)], 1 if k % 24 < 12 else -1) for k in range(BEGIN, BEGIN + frames)]

    def whole(d):
        return E.up(d.reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2).mean((1, 3)))

    def fn(X, Y, k):
        a = math.radians(SWING) * at[k]
        x, y = X - X0, Y - Y0
        s, q = whole(x * math.sin(a) + y * math.cos(a)), whole(x * math.cos(a) - y * math.sin(a))
        rod = np.maximum(np.abs(q) - 1.6, np.maximum(2 - s, s - PLEN + BOB))
        rod = np.where((np.abs(s - 34) < 0.8) | (np.abs(s - 40) < 0.8), 1, rod)                    # two rings turned in it
        grid = np.where(np.abs(q) < 0.8, -1, np.where((np.abs(q) > 2.0) & (np.abs(q) < 3.5), -1, 1))
        cross = np.minimum(np.abs(s - 55), np.minimum(np.abs(s - 70), np.abs(s - 85))) - 1.4
        grid = np.where((np.abs(q) < 3.5) & (cross < 0), -1, grid)
        rod = np.where((s > 53.6) & (s < 86.4), grid, rod)
        b = np.hypot(q, s - PLEN)
        u, w = q / BOB, (y - PLEN * math.cos(a)) / BOB
        w = whole(w)
        lit = -(u * 0.55 + w * 0.83)
        v = np.where(u < -0.34, 0.80, np.where(u < 0.34, 0.68, 0.52))
        v = np.where(b < 4.4, 0.24, v)
        if abs(at[k]) > 0.9:                                           # while it hangs at the end, every turned line of it
            v = 0.60 + 0.20 * lit
            v = np.where(np.hypot((u + 0.40) / 0.26, (w + 0.36) / 0.20) < 1, 1.0, v)
            v = np.where(b > BOB - 4.0, 0.34, v)
            v = np.where(b > BOB - 2.6, np.where(lit > -0.2, 1.0, 0.72), v)
            v = np.where(b < 5.0, 0.24, v)
            v = np.where(b < 3.5, 0.88, v)
        rgb = np.where((b > BOB)[..., None], rc("brass", 0.78), rc("brass", v))
        d = np.minimum(rod, b - BOB)
        return np.where((d < 0)[..., None], rgb, 0.0), (d < 0).astype(np.float32)
    fn.key = lambda k: round(at[k], 4)
    return fn


# =================================================================== the hoist ==
def hoist(t, R, I):
    sl = E.mwin(HX, 90, 313, H)
    X, Y = E.XM[sl], E.YM[sl]
    u = (X - 300) / 11.0
    v = 0.12 + 0.05 * np.cos(u * 3) + (R.n3[sl] - 0.5) * 0.08 + 0.10 * (np.mod(Y, 24) < 1.1) - 0.10 * (np.mod(Y, 24) > 22.8)
    t.paint(sl, np.ones(v.shape), rc("iron", np.clip(v, 0, 1)))
    for y in range(110, 640, 20):
        for x in (292.5, 307.5):
            rivet(t, x, y, 1.0)
    # the weight: a brass cylinder, eight windows in it
    y0, y1 = 316, 424
    sl = E.mwin(290, y0 - 6, 311, y1 + 8)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, 292.6, y0 * ASP + 2, 307.4, y1 * ASP - 2) - 1.4
    u = (X - 300) / 8.6
    v = 0.52 - 0.30 * u + 0.36 * np.exp(-((u + 0.45) / 0.20) ** 2) - 0.2 * np.exp(-((u - 0.75) / 0.25) ** 2)
    e = (Y / ASP - y0 - 6) / 16.0
    v = v + 0.22 * (np.abs(np.mod(e, 1) - 0.03) < 0.05) - 0.25 * (np.abs(np.mod(e, 1) - 0.93) < 0.05)
    t.paint(sl, 0.7 * np.clip(1 - np.maximum(d - 1, 0) / 4, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02))
    t.paint(sl, E.aa(d), rc("brass", np.clip(v, 0.03, 1)))
    for k in range(6):
        y = y1 - 20 - 16 * k
        t.paint(E.mwin(293, y, 307, y + 12), np.ones((24, 28)), (0.02, 0.01, 0.0))
        t.lab[y + 1:y + 11, 294:306] = I["spring"] + k
        t.lab[y + 1:y + 11, 297:303] = 0


# ============================================================ fittings and words ==
def rail(t, pts, w=2.5, ramp="wall", top=0.783, **kw):
    P = [T(p) for p in pts]
    sl = E.bwin(pts, w + 6)
    d = (E.sd_pline(E.XM[sl], E.YM[sl], P) if len(P) > 2 else E.sd_seg(E.XM[sl], E.YM[sl], P[0], P[1])) - w
    t.metal(sl, d, ramp, bevel=1.5, top=top, **kw)


def knob(t, p, r=4.2):
    """The brass cap on the end of a rail."""
    sl = E.bwin([p], r + 5)
    t.metal(sl, E.sd_circle(E.XM[sl], E.YM[sl], T(p), r), "brass", bevel=2.4, top=0.72)


def frame(t, x0, y0, x1, y1, w, ramp, top, cover=False):
    """A mitred moulding round a rectangle (its inside), w true units wide."""
    sl = E.mwin(x0 - w - 6, y0 - w - 6, x1 + w + 6, y1 + w + 8)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0, y0 * ASP, x1, y1 * ASP)
    o = d - w
    t.paint(sl, 0.7 * np.clip(1 - np.maximum(E.sd_box(X - 2, Y - 4, x0, y0 * ASP, x1, y1 * ASP) - w, 0) / 6, 0, 1), (0, 0, 0.02))
    ring = np.maximum(o, -d)
    t.paint(sl, E.aa(ring - 0.8), (0, 0, 0.02), cover=cover)
    t.paint(sl, E.aa(ring), C.shade(ring, 1.6, ramp, top), cover=cover)


def insert(t, sl, d, idx, ring=1.5):
    """A lamp let into the floor: a lens that carries idx, a dark gasket and a brass rim, on the world grid."""
    free = t.cover_w()[sl] < 0.5
    gy, gx = np.gradient(d.astype(np.float32), ASP, 1.0)
    lit = (gx * 0.55 + gy * 0.83) < 0
    y, x = sl[0].start, sl[1].start
    t.stamp(x, y, (d < 1.2) & free, (0.02, 0.01, 0.01))
    b = (d >= 1.2) & (d < 1.2 + ring) & free
    t.stamp(x, y, b & lit, rc("brass", 0.75))
    t.stamp(x, y, b & ~lit, rc("brass", 0.25))
    m = (d < 0) & free & (t.lab[sl] == 0)
    t.lab[sl][m] = idx


def glyphs():
    f3, f5 = dict(E.F3), dict(E.F5)
    f3.update({"?": "110/001/010/000/010", "!": "010/010/010/000/010", ",": "000/000/000/010/100", "'": "010/010/000/000/000"})
    f5.update({":": "0/0/1/0/1/0/0", "?": "01110/10001/00001/00110/00100/00000/00100", "'": "1/1/0/0/0/0/0",
               "J": "00111/00010/00010/00010/00010/10010/01100", "Q": "01110/10001/10001/10001/10101/10010/01101"})
    return f3, f5


F3, F5 = glyphs()
LOCO = ["......................####..........", "..............##......#..#..........", ".............####.....#..#####......",
        "..............##...####..#...#......", "..............##..##########.#..####", "..####################.....#.#..#..#",
        ".#####################.###.#.#..#..#", ".#####################.###.#.#..#..#", "###########################.########",
        "##.####.####.####.#########.########", "...#..#.#..#.#..#...............#..#", "...####.####.####...##....##....####"]


def dot_frames():
    def pix(rows):
        return np.array([[c == "#" for c in r] for r in rows])
    one, two = [], []
    for k in range(2):                                                 # the last train
        d = K.dots()
        K.dot_text(d, 2, 1, "18:50", 10 if k else 15, F3)
        K.dot_text(d, 62 - 23, 1, "PLAT 8", 7, F3)
        d[7, 1:63] = 4
        K.dot_text(d, 32, 9, "MIDNIGHT", 15, F5, centre=True)
        K.dot_text(d, 32, 18, "THE LAST TRAIN", 9 if k else 7, F3, centre=True)
        one.append(d)
    for k in range(3):                                                 # it crosses the board
        d = K.dots()
        d[21, :] = 5
        d[22, k % 2::4] = 3
        x = 34 - 30 * k
        m = pix(LOCO)
        for i in range(-1, 3):
            for (yy, xx) in np.argwhere(m):
                if i == 0 and 0 <= x + xx < 64:
                    d[9 + yy, x + xx] = 12
            if i > 0:                                                  # a carriage, its windows lit
                x0 = x + 36 + 26 * (i - 1)
                for xx in range(x0, x0 + 24):
                    if 0 <= xx < 64:
                        d[12:19, xx] = 6
                        d[19, xx] = 9
                        if (xx - x0) % 6 in (2, 3, 4):
                            d[13:16, xx] = 15
                        if (xx - x0) % 12 in (3, 4, 5):
                            d[20, xx] = 9
        for j in range(5):
            px, py, r = x + 15 + j * 7, 6 - j * 1.1, 1.5 + 0.55 * j
            yy, xx = np.mgrid[0:24, 0:64]
            q = np.hypot(xx - px, yy - py)
            d[(q < r) & (d == 0)] = max(2, 9 - 2 * j)
        one.append(d)
    for k in range(3):                                                 # the last thing it asks
        d = K.dots()
        K.dot_text(d, 38, 3, "TURN", 15, F5, centre=True)
        K.dot_text(d, 38, 13, "BACK?", 15 if k % 2 == 0 else 8, F5, centre=True)
        yy, xx = np.mgrid[0:24, 0:64]
        q = np.hypot(xx - 11.5, yy - 11.5)
        d[(q > 8.6) & (q < 10.4)] = 9
        a = -TAU * k / 6
        for s in np.arange(0, 7, 0.4):
            d[int(round(11.5 - s * math.cos(a))), int(round(11.5 + s * math.sin(a)))] = 15
        for s in np.arange(0, 5, 0.4):
            d[int(round(11.5 - s * math.cos(a / 12 - 1))), int(round(11.5 + s * math.sin(a / 12 - 1)))] = 12
        one.append(d)
    for k, (sc, sec) in enumerate((("1,159,000", 7), ("1,159,000", 8), ("1,161,500", 9), ("1,161,500", 9))):
        d = K.dots()
        K.dot_text(d, 32, 1, sc, 15, F5, centre=True)
        d[9, 2:62] = 4
        K.dot_text(d, 2, 11, "BALL 2", 10, F3)
        K.dot_text(d, 62 - 31, 11, "WOUND %02d" % sec, 10, F3)
        for i in range(12):
            d[18:22, 2 + 5 * i:6 + 5 * i] = (15 if i == sec - 1 and k % 2 else 12) if i < sec else 2
        two.append(d)
    return one, two


# ================================================================== the colours ==
def luma(c):
    return 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def graded(cols, mul, sat=1.0, lift=(0, 0, 0)):
    out = []
    for c in cols:
        y = luma(c)
        out.append(tuple(min(255.0, max(0.0, (y + (c[k] - y) * sat) * mul[k] + lift[k])) for k in range(3)))
    return out


def moods():
    """The 64 art colours by other light."""
    base = {n: cs for n, cs in RAMPS}
    M = {}
    M["dawn"] = dict(
        oak=graded(base["oak"], (0.92, 0.98, 1.10), 0.80, (2, 4, 8)), iron=graded(base["iron"], (0.98, 1.04, 1.14), 1.0, (3, 5, 8)),
        brass=graded(base["brass"], (0.96, 0.99, 1.10), 0.85, (2, 3, 6)), wall=graded(base["wall"], (0.94, 0.98, 1.10), 0.7),
        sky=[(70, 98, 142), (84, 114, 158), (100, 132, 172), (120, 150, 184), (144, 166, 192), (170, 180, 198), (196, 192, 200), (218, 202, 196),
             (236, 212, 190), (246, 222, 190), (252, 232, 200), (255, 243, 218)],
        city=[(38, 48, 70), (56, 68, 92), (82, 96, 120), (112, 124, 146), (144, 150, 168)],
        opal=[(112, 120, 138), (156, 158, 166), (192, 188, 186), (212, 204, 194), (230, 220, 204), (250, 240, 220)],
        verd=graded(base["verd"], (0.95, 1.05, 1.12), 0.9, (4, 8, 12)), sun=[(255, 246, 214), (255, 253, 238)])
    M["noon"] = dict(
        oak=graded(base["oak"], (1.20, 1.18, 1.12), 0.92, (5, 5, 5)), iron=graded(base["iron"], (1.18, 1.20, 1.22), 1.0, (6, 7, 8)),
        brass=graded(base["brass"], (1.06, 1.08, 1.06), 1.0, (4, 4, 4)), wall=graded(base["wall"], (1.05, 1.07, 1.10), 0.7),
        sky=[(44, 104, 178), (56, 118, 190), (70, 132, 202), (88, 148, 212), (108, 162, 220), (130, 178, 226), (152, 192, 232), (174, 206, 236),
             (194, 218, 240), (210, 228, 244), (224, 238, 248), (238, 247, 252)],
        city=[(44, 50, 60), (70, 74, 84), (104, 104, 110), (142, 140, 142), (176, 176, 178)],
        opal=[(150, 160, 170), (192, 198, 202), (216, 219, 217), (230, 231, 225), (243, 242, 233), (255, 254, 246)],
        verd=graded(base["verd"], (1.15, 1.15, 1.10), 1.0, (6, 8, 8)), sun=[(236, 245, 250), (246, 251, 254)])
    M["midnight"] = dict(
        oak=[(7, 7, 14), (16, 13, 22), (31, 23, 29), (54, 37, 35), (86, 56, 39), (126, 82, 46), (170, 116, 64), (222, 166, 100)],
        iron=graded(base["iron"], (0.62, 0.70, 0.92), 1.1, (0, 0, 3)),
        brass=[(20, 12, 14), (44, 29, 20), (78, 52, 26), (118, 82, 36), (164, 122, 56), (212, 174, 100), (246, 222, 170)],
        wall=[(38, 32, 42), (82, 68, 70), (128, 108, 96), (172, 150, 124), (214, 194, 162), (250, 238, 214)],
        sky=[(5, 7, 26), (7, 11, 36), (10, 16, 48), (13, 23, 61), (17, 31, 75), (22, 41, 90), (29, 52, 105), (39, 66, 122), (52, 82, 138), (70, 103, 156),
             (96, 130, 176), (136, 166, 200)],
        city=[(4, 5, 15), (9, 12, 28), (24, 32, 62), (24, 34, 66), (33, 46, 82)],
        opal=[(100, 60, 36), (152, 96, 50), (202, 140, 74), (226, 170, 96), (245, 200, 122), (255, 232, 176)],
        verd=graded(base["verd"], (0.42, 0.55, 0.80), 0.8, (0, 0, 8)), sun=[(206, 222, 240), (244, 248, 255)])
    M["back"] = dict(
        oak=[(12, 9, 22), (22, 17, 38), (35, 28, 58), (52, 43, 80), (74, 63, 106), (102, 89, 136), (138, 125, 170), (184, 172, 208)],
        iron=[(8, 8, 18), (17, 18, 34), (30, 32, 56), (48, 52, 82), (72, 78, 114), (106, 114, 150), (154, 164, 196)],
        brass=graded(base["brass"], (1.05, 0.96, 0.86), 1.05), wall=[(50, 40, 74), (98, 86, 136), (146, 134, 182), (188, 180, 216), (222, 218, 242), (250, 250, 255)],
        sky=[(26, 14, 62), (38, 22, 88), (52, 34, 116), (66, 50, 142), (82, 72, 166), (100, 96, 186), (122, 124, 204), (144, 154, 218),
             (168, 184, 228), (192, 212, 236), (216, 236, 240), (240, 252, 246)],
        city=[(20, 12, 44), (36, 24, 70), (58, 42, 100), (86, 68, 134), (118, 100, 166)],
        opal=[(86, 82, 126), (126, 124, 170), (164, 164, 204), (188, 190, 220), (210, 212, 234), (238, 240, 252)],
        red=graded(base["red"], (1.0, 0.75, 1.3), 0.8), verd=[(28, 24, 54), (54, 50, 94), (92, 92, 140), (142, 146, 188)],
        sun=[(248, 255, 250), (255, 255, 255)])
    out = {}
    for m, d in M.items():
        art = []
        for n, cs in RAMPS:
            c2 = d.get(n, cs)
            assert len(c2) == len(cs), (m, n)
            art += [tuple(c) for c in c2]
        out[m] = art
    return out


def relight(frames, art, ramps):
    """Carry a run's colours along with the art's: each is a blend of the art colours near it."""
    F = np.array(frames, np.float32)
    idx = [k for k, g in enumerate(E.GROUP) if g in ramps]
    old = E.oklab(np.array(E.TABLE, np.float32)[idx] / 255.0)
    new = np.array(art, np.float32)[idx]
    q = E.oklab(F.reshape(-1, 3) / 255.0)
    d = ((q[:, None] - old[None]) ** 2).sum(-1)
    w = 1.0 / (d + 2e-5) ** 2
    out = (w @ new) / w.sum(1, keepdims=True)
    return [[tuple(c) for c in f] for f in out.reshape(F.shape)]


# ==================================================================== the table ==
GAS = (27, 262)


def small_runs(t):
    """The lamps, and everything that is only a list of lights."""
    I = {}
    amber = (255, 190, 84)
    I["hours"] = t.lamprun("hours", 12, [(255, 92, 30)] * 12, [tuple(255 * col("city", 0))] * 12,
                           [[float(k == 7) * (0.84 + 0.16 * math.cos(f / 12 * TAU)) for k in range(12)] for f in range(12)], 90)
    I["spring"] = t.lamprun("spring", 6, amber, (54, 30, 14), [[float(k < 3) if k != 3 else 0.5 + 0.5 * math.sin(f / 10 * TAU) for k in range(6)] for f in range(10)], 100)
    I["rings"] = t.lamprun("rings", 2, [(255, 216, 130), (240, 150, 112)], RING_OFF["dusk"], [[0.0] * 2], 1000)
    fr = [[1.0 if 0 <= f - k < 3 else 0.0 for k in range(5)] for f in range(8)] + [[0.0] * 5] * 12
    I["express"] = t.lamprun("express", 5, (255, 226, 140), (30, 22, 48), fr, 130)
    tw = [[1, 0.2], [1, 0.2], [1, 1], [0.8, 1], [1, 1], [1, 0.7]]
    I["town"] = t.lamprun("town", 2, (255, 206, 112), (58, 40, 78), tw, 900)
    I["stars"] = t.run("stars", 2, [[(0, 0, 0)] * 2] * 10, 420)
    I["gas"] = t.run("gaslight", 2, gas_frames(1.0), 95)
    I["lamps"] = t.lamprun("lamps", 3, [(255, 176, 60), (110, 226, 180), (255, 176, 60)], [(62, 34, 14), (18, 54, 48), (62, 34, 14)],
                           [[1, 1, 0], [1, 1, 0], [0.1, 1, 0], [0.1, 0.3, 0]], 240)
    return I


RING_OFF = dict(dusk=[(80, 54, 122)] * 2, dawn=[(116, 144, 180)] * 2, noon=[(100, 156, 216)] * 2, midnight=[(14, 25, 64)] * 2, back=[(60, 44, 130)] * 2)


def twinkle(sky, star):
    """The high stars and the low ones, winking by turns. sky: what is behind each; by day a star IS that."""
    return [[K.lerp(sky[k], star or sky[k], (0.72 + 0.28 * math.cos(TAU * (f / 10 + k / 2))) * (1 - 0.35 * k)) for k in range(2)] for f in range(10)]


STAR = dict(dusk=(206, 184, 214), dawn=None, noon=None, midnight=(232, 240, 255), back=(200, 232, 236))


def gas_frames(k, glass=(60, 40, 30)):
    out = []
    for f in range(12):
        b = 0.90 + 0.10 * math.sin(f / 12 * TAU * 2) + 0.05 * math.sin(f / 12 * TAU * 5 + 1)
        out.append([K.lerp(glass, c, k * min(1, b)) for c in ((232, 138, 50), (255, 236, 170))])
    return out


def gas_lamp(t, R, I):
    """A gas bracket on the boards of the left lane."""
    x, y = GAS
    sl = E.bwin([(x, y)], 40)
    X, Y = E.XM[sl] - x, E.YM[sl] - y * ASP
    for a, b, w in (((-16, 16), (-4, 18), 1.2), ((-4, 18), (0, 10), 1.2)):
        d = E.sd_seg(X, Y, a, b) - w
        t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02))
        t.paint(sl, E.aa(d), C.shade(d, 1, "brass", 0.75))
    d = np.hypot(X + 16, Y - 16) - 4.5
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02))
    t.paint(sl, E.aa(d), C.shade(d, 1.6, "brass", 0.6))
    q = np.hypot(X, Y / 1.12)
    t.paint(sl, np.exp(-(q / 15.0) ** 2) * 0.45, col("fire", 2))
    g = np.abs(np.hypot(X, Y + 1) - 8.4) - 0.6
    t.paint(sl, E.aa(g) * 0.8, rc("wall", np.clip(0.7 - (X + Y) / 24, 0, 1)))
    d = E.sd_box(X, Y, -4, 7.5, 4, 10) - 0.8
    t.paint(sl, E.aa(d - 0.6), (0, 0, 0.02))
    t.paint(sl, E.aa(d), C.shade(d, 1, "brass", 0.7))
    w = E.bwin([(x, y)], 12, "w")
    X, Y = E.XW[w] - x, E.YW[w] - y * ASP
    r = np.hypot(X, Y / 1.1)
    t.lab[w][r < 7.4] = I["gas"]
    yy = Y - 5.0
    fl = np.hypot(X * (1.25 + np.clip(-yy, 0, 12) * 0.12), yy * 0.62 + 2.6)
    t.lab[w][fl < 4.4] = I["gas"] + 1


def glass_lights(t, I, sky, clear):
    """What shines or moves behind the glass, at world resolution: clouds, a train, windows."""
    X, Y = E.XW, E.YW
    m, ph = streaks(X, Y)
    thr = np.tile(E.BAYER4, (161, 81))[:H, :W]
    ok = sky & (t.lab == 0) & (m > 0.15 + 0.7 * thr)
    t.lab[ok] = I["cloud"] + (np.floor(ph * 5 + 0.8 * (thr - 0.5)).astype(int) % 5)[ok]
    q = np.hypot(X - CX, Y - CY)
    rng = np.random.default_rng(SEED + 5)
    for k in range(400):
        x, y = int(rng.integers(3, W - 3)), int(rng.integers(2, 250))
        if sky[y - 1:y + 2, x - 1:x + 2].all() and not t.lab[y - 1:y + 2, x - 1:x + 2].any() and rng.random() < 0.9 - y / 260:
            t.lab[y, x] = I["stars"] + (y > 42)
    small = E.reduce2(t.rgb)
    t.night = [tuple(255 * small[t.lab == I["stars"] + k].mean(0)) for k in range(2)]
    t.runs["stars"]["frames"] = twinkle(t.night, STAR["dusk"])
    t.pal.update({I["stars"] + k: np.array(t.runs["stars"]["frames"][0][k], np.float32) for k in range(2)})
    x0 = CX - 54
    line = int((DECK - 5.6) / ASP)
    for x in range(int(x0), int(x0) + 105):
        c, e = divmod(x - int(x0), 21)
        if e in (0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14, 16, 17, 18):
            for y in (line, line + 1):
                if clear[y, x] and t.lab[y, x] == 0:
                    t.lab[y, x] = I["express"] + c
    rng = np.random.default_rng(SEED + 2)
    top = np.maximum(np.maximum(skyline("near", X[0]), skyline("mid", X[0])), skyline("far", X[0]) - 3)
    for y in range(int((DECK - 44) / ASP), int((DECK - 8) / ASP), 3):
        for x in range(int(CX - 80) + (y // 3) % 2, int(CX + 80), 3):
            up = DECK - (y + 0.5) * ASP
            shed = min(abs(x - CX - 52) - 24, abs(x - CX + 43) - 16) < 0 and up < 22
            if min(top[x - 1:x + 2]) > up + 2 and clear[y, x] and not shed and t.lab[y, x] == 0 and rng.random() < 0.8:
                t.lab[y, x] = I["town"] + int(rng.integers(2))


def bell_marks(t, I, gd):
    """The rings a struck bell sends out: thin arcs either side of each, almost lost in the air until then."""
    X, Y = E.XW, E.YW
    free = t.cover_w() < 0.5
    for (c, r), step in zip(BELLS, (6.4, 5.4, 5.4)):
        x, y = X - c[0], Y - c[1] * ASP
        q, th = np.hypot(x, y), np.abs(np.arctan2(y, np.abs(x)))
        for k in range(3):
            m = (np.abs(q - (r + 7 + step * k)) < 0.75) & (th < 0.62) & free & (gd < -4) & (t.lab == 0) & (Y < 117 * ASP)
            t.lab[m] = I["rings"] + k % 2


def fittings(t, R, I):
    """The boards of names, the arrows, the slingshot, the apron."""
    # the departures board
    x, y = D1
    sl = E.mwin(x - 6, y - 11, x + 134, y + 53)
    t.paint(sl, np.ones(R.n1[sl].shape), rc("iron", 0.10 + 0.04 * R.n3[sl]))
    for hx in (x + 14, x + 114):
        s2 = E.mwin(hx - 3, y - 16, hx + 4, y - 9)
        d = np.abs(E.XM[s2] - hx) - 1.4
        t.paint(s2, E.aa(d - 0.8), (0, 0, 0.02))
        t.paint(s2, E.aa(d), C.shade(d, 1, "iron", 0.8))
    frame(t, x - 5, y - 10, x + 133, y + 52, 3.4, "brass", 0.62)
    frame(t, x - 0.5, y - 0.5, x + 128.5, y + 48.5, 1.1, "iron", 0.30)
    t.text(x + 64, y - 9, "DEPARTURES", col("opal", 5), F5, centre=True)
    for dx in (12, 116):
        c = (x + dx, y - 5.4)
        s2 = E.bwin([c], 8)
        q = np.hypot(E.XM[s2] - c[0], E.YM[s2] - c[1] * ASP)
        t.paint(s2, E.aa(q - 4.2), rc("opal", 0.95))
        t.paint(s2, E.aa(np.abs(q - 4.2) - 0.6), rc("brass", 0.7))
        t.paint(s2, E.aa(np.minimum(E.sd_seg(E.XM[s2], E.YM[s2], T(c), (c[0], c[1] * ASP - 3)), E.sd_seg(E.XM[s2], E.YM[s2], T(c), (c[0] - 2.2, c[1] * ASP + 1))) - 0.4), (0, 0, 0))
    for dx, dy in ((-5, -10), (133, -10), (-5, 52), (133, 52)):
        t.screw((x + dx, y + dy), 1.9, "iron", 0.6 + dx)
    # the lamp desk
    x, y = D2
    sl = E.mwin(x - 9, y - 5, x + 137, y + 54)
    t.paint(sl, np.ones(R.n1[sl].shape), rc("oak", 0.42 + 0.3 * R.grain(E.XM[sl], E.YM[sl])))
    frame(t, x - 6, y - 3.4, x + 134, y + 51.4, 2.6, "oak", 0.72)
    frame(t, x - 0.5, y - 0.5, x + 128.5, y + 48.5, 2.2, "brass", 0.62)
    lower_left(t, R, I)
    # the slingshot: a flat steel spring in a red case
    P = [T(p) for p in ((283, 508), (283, 541), (233, 576))]
    sl = E.mwin(222, 500, HX, 584)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, P)
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(E.sd_poly(X - 2, Y - 4, P), 0) / 6, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), rc("red", np.clip(0.22 + 0.25 * E.smooth(-1, -7, d) - 0.1 * (Y - 620 * ASP) / 100, 0, 1)), cover=True)
    c = T((272, 534))
    q, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    sp = np.abs(np.mod(q / 2.7 - th / TAU, 1) - 0.5) * 2.7 - 0.55
    t.paint(sl, E.aa(sp) * (q < 8.6), rc("brass", np.clip(0.75 - 0.03 * (X - c[0] + Y - c[1]), 0, 1)))
    # the apron: tread plate, and between its halves the stairs going down
    sl = E.mwin(0, 540, W, H)
    X, Y = E.XM[sl], E.YM[sl]
    yl = Y / ASP
    hole = [T(p) for p in ((84, 626), (112, 634), (112, 660), (196, 660), (208, 606), (190, 616), (150, 612))]
    d = E.sd_poly(X, Y, hole)
    t.paint(sl, np.clip(0.9 - d / 9, 0, 1), (0.01, 0.005, 0.01))
    worn = 1.8 * np.exp(-((X - 160) / 22.0) ** 2)                       # a hundred years of boots, in the middle of each
    for k in range(4):                                                 # treads, each lower and darker
        y0 = 611 + 8 * k
        e = yl - y0 - worn
        m = (e > 0) & (e < 5.6) & (d < -1)
        v = 0.74 - 0.085 * e + 0.13 * np.exp(-((X - 160) / 20.0) ** 2) + (R.n1[sl] - 0.5) * 0.5
        t.paint(sl, m * (1.0 - 0.17 * k), rc("oak", np.clip(v, 0, 1)))
        t.paint(sl, ((e > 0) & (e < 1.3) & (d < -1)) * (1.0 - 0.17 * k), rc("brass", np.clip(0.62 - 0.06 * k + 0.12 * np.exp(-((X - 160) / 16.0) ** 2), 0, 1)))
    for P in ([(0, 594), (8, 596), (112, 636), (112, 645), (0, 645)], [(214, 594), (HX, 543), (HX, 645), (190, 645), (208, 606)]):
        d = E.sd_poly(X, Y, [T(p) for p in P])
        i, j = np.floor(X / 6), np.floor(Y / 6)
        x, y = np.mod(X, 6) - 3, np.mod(Y, 6) - 3
        w = np.where(np.mod(i + j, 2) < 1, 1, -1)
        lz = np.hypot((x + w * y) / 1.0, (x - w * y) / 0.36) - 2.6     # raised lozenges, this way and that
        lit = E.smooth(0.6, -0.8, lz)
        v = 0.25 + (R.n2[sl] - 0.5) * 0.2 + 0.24 * lit * (x * -0.55 + y * -0.83 > -0.2) - 0.16 * E.smooth(1.8, 0.4, lz) * (1 - lit)
        t.paint(sl, E.aa(d), rc("iron", np.clip(v, 0, 1)), cover=True)
    oil_can(t, (256, 603))


LANTERN = (24, 543)


def lower_left(t, R, I):
    """The corner under the great wheel, where whoever keeps the clock works: a lantern, a look at the lower
    works through a grating, a spanner, and somebody's tally in chalk. Flat, all of it: the ball rolls over it."""
    # the grating: a hole in the boards, an iron frame, wheels turning under it, and its bars
    x0, y0, x1, y1 = GRATE
    sl = E.mwin(x0 - 8, y0 - 8, x1 + 8, y1 + 8)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0, y0 * ASP, x1, y1 * ASP)
    t.paint(sl, E.aa(d - 3.6), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 3.0), C.shade(d - 3.0, 1.2, "iron", 0.46))
    t.paint(sl, E.aa(d), rc("iron", 0.03))
    for k in range(4):
        rivet(t, (x0 - 1.4, x1 + 1.4)[k % 2], (y0 - 1.2, y1 + 1.2)[k // 2], 1.0)
    for g in grate_gears():
        c, w = T(g.c), g.win()
        rgb, a = g.draw(E.XM[w], E.YM[w], 0)
        t.paint(w, np.where(np.hypot(E.XM[w] - c[0], E.YM[w] - c[1]) < g.root - 1.6, a, 0) * E.aa(E.sd_box(E.XM[w], E.YM[w], x0, y0 * ASP, x1, y1 * ASP)), rgb * 0.8)
    for k in range(1, 3):
        x = x0 + (x1 - x0) * k / 3
        b = np.maximum(np.abs(X - x) - 0.9, d)
        t.paint(sl, E.aa(np.maximum(np.abs(X - x - 0.8) - 1.4, d)), (0, 0, 0.01), cover=True)
        t.paint(sl, E.aa(b), rc("iron", np.where(X < x, 0.66, 0.44)), cover=True)
    # the spanner, lying along the guide
    c, an = T((83, 599)), math.radians(33)
    sl = E.bwin([(83, 599)], 26)
    X, Y = E.XM[sl], E.YM[sl]

    def spanner(X, Y):
        x, y = X - c[0], Y - c[1]
        x, y = x * math.cos(an) + y * math.sin(an), -x * math.sin(an) + y * math.cos(an)
        d = np.maximum(np.abs(y) - 1.9, np.abs(x) - 15)
        for e, rr, turn in ((-16, 5.4, 0.35), (16, 4.4, -0.35)):
            u, v = x - e, y
            jaw = np.maximum(np.abs(-u * math.sin(turn) + v * math.cos(turn)) - rr * 0.42, -(u * math.cos(turn) + v * math.sin(turn)) * np.sign(e) - 1)
            d = np.minimum(d, np.maximum(np.hypot(u, v) - rr, -jaw))
        return d
    t.paint(sl, 0.55 * np.clip(1 - np.maximum(spanner(X - 1.5, Y - 2.5), 0) / 2.5, 0, 1), (0, 0, 0.01))
    d = spanner(X, Y)
    t.paint(sl, E.aa(d - 0.7), (0, 0, 0.02))
    t.paint(sl, E.aa(d), C.shade(d, 1.0, "iron", 0.60))
    # the tally: four and one across, twice, and two
    for x, n in ((62, 5), (73, 2)):
        for k in range(min(n, 4)):
            t.stamp(x + 2 * k, 536 + k % 2, np.ones((7, 1), bool), rc("opal", 0.7), 0.62)
        if n == 5:
            w = E.bwin([(x + 3, 540)], 9)
            t.paint(w, E.aa(E.sd_seg(E.XM[w], E.YM[w], T((x - 1.5, 543)), T((x + 8.5, 536.5))) - 0.45) * 0.62, rc("opal", 0.7))
    lantern(t, I)


GRATE = (15, 565, 50, 589)


def grate_gears():
    a = C.Gear((27, 580), 12, 2.9, way=1)
    return [a, a.drive(8, -40)]


def lantern(t, I):
    """A hurricane lamp, lit: its flame is the gaslight's."""
    x0, y0 = LANTERN
    sl = E.bwin([LANTERN], 24)
    X, Y = E.XM[sl] - x0, E.YM[sl] - y0 * ASP
    t.paint(sl, 0.5 * np.exp(-(np.hypot(X, Y + 1) / 13.0) ** 2), col("fire", 2))
    parts = [(np.maximum(np.abs(np.hypot(X, (Y + 9) * 0.9) - 9.5) - 0.7, Y + 11), "iron", 0.62),                      # the bail
             (np.maximum(np.abs(np.abs(X) - 7.6) - 0.8, np.abs(Y + 1) - 9.5), "brass", 0.60),                        # its two side tubes
             (np.maximum(np.abs(X) - np.interp(Y, [-15, -11, -10, -7], [2, 2.6, 6, 6.6]), np.abs(Y + 11) - 4), "brass", 0.66),
             (np.maximum(np.abs(X) - np.interp(Y, [7, 8, 12, 14], [5, 8.6, 9.4, 9.4]), np.abs(Y - 10.5) - 3.6), "brass", 0.58)]
    for d, ramp, v in parts:
        t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02))
    for d, ramp, v in parts:
        t.paint(sl, E.aa(d), C.shade(d, 1.0, ramp, v))
    w = E.bwin([LANTERN], 14, "w")
    X, Y = E.XW[w] - x0, E.YW[w] - y0 * ASP
    t.lab[w][(np.abs(X) < 5.0 - 0.07 * (Y + 0.5) ** 2 * 0.5) & (np.abs(Y + 0.5) < 6.6)] = I["gas"]
    t.lab[w][np.hypot(X * (1.5 + np.clip(-Y, 0, 9) * 0.16), (Y - 1.2) * 0.62 + 0.6) < 2.9] = I["gas"] + 1


def oil_can(t, c):
    """The clock keeper's: it has been left on the plate."""
    x0, y0 = T(c)
    sl = E.bwin([c, (c[0] - 34, c[1] - 12)], 26)
    X, Y = E.XM[sl] - x0, E.YM[sl] - y0

    def body(X, Y):
        w = 13.0 - 9.5 * E.smooth(-1, -13, Y)
        b = np.maximum(np.abs(X) - w, np.maximum(-14 - Y, Y - 9)) - 1.0
        s = E.sd_pline(X, Y, [(0, -14), (-5, -20), (-30, -25)]) - (2.2 + 0.028 * np.clip(X, -30, 0) * 1.6)
        h = np.abs(np.hypot((X - 13.5) * 1.1, Y + 3) - 7.5) - 1.3
        return b, s, np.maximum(h, 11 - X)
    b, s, h = body(X - 3, Y - 4)
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(np.minimum(np.minimum(b, s), h), 0) / 4, 0, 1), (0, 0, 0.02), cover=True)
    b, s, h = body(X, Y)
    for d, v in ((h, 0.6), (s, 0.72)):
        t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.1, "brass", v), cover=True)
    u = X / (13.0 - 9.5 * E.smooth(-1, -13, Y))
    v = 0.52 - 0.34 * u + 0.40 * np.exp(-((u + 0.45) / 0.18) ** 2) - 0.25 * (np.abs(Y - 1.5) < 0.7) + 0.2 * (np.abs(Y - 0.3) < 0.5) - 0.3 * (np.abs(Y + 13) < 0.7)
    t.paint(sl, E.aa(b - 0.8), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(b), rc("brass", np.clip(v, 0.03, 1)), cover=True)


def plaque(t, x, y, s):
    w = E.text_mask(s, F3).shape[1]
    sl = E.mwin(x - 4, y - 4, x + w + 4, y + 9)
    d = E.sd_box(E.XM[sl], E.YM[sl], x - 2.5, (y - 2.5) * ASP, x + w + 2.5, (y + 7.5) * ASP)
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.0, "brass", 0.50), cover=True)
    t.text(x, y, s, (0.03, 0.02, 0.02), F3)


def flipper(X, Y, a, b):
    """A flipper of cream enamel with a red rubber: one flat colour, a lit edge, a shaded edge."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    d = np.hypot(X - a[0] - f * vx, Y - a[1] - f * vy) - (6.6 - 3.0 * f)
    e = d + 1.5
    gy, gx = np.gradient(e, E.DY, E.DX)
    lit = -(gx * 0.55 + gy * 0.83)
    rgb = np.where((e > -1.3)[..., None], np.where((lit > 0)[..., None], col("wall", 5), col("wall", 2)), col("wall", 4))
    rgb = np.where((e > 0)[..., None], np.where((lit > -0.3)[..., None], col("red", 2), col("red", 1)), rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 3.2)[..., None], col("brass", 4), rgb)
    return d, np.where((h < 1.6)[..., None], col("brass", 1), rgb)


def build():
    global NUM
    t = NUM = Loft("anticlockwise", H, RAMPS, led=[(20, 13, 9), (255, 222, 146)])
    t.title = "ANTICLOCKWISE"
    R = Room()
    X, Y = E.XM, E.YM
    g = np.hypot(X - GAS[0], Y - GAS[1] * ASP)
    R.light += 0.75 * np.exp(-(g / 26.0) ** 2) + 0.25 * np.exp(-g / 40.0)
    g = np.hypot(X - LANTERN[0], Y - LANTERN[1] * ASP)
    R.light += 0.62 * np.exp(-(g / 30.0) ** 2) + 0.22 * np.exp(-g / 50.0)
    R.light += 0.42 * np.exp(-(((X - 140) / 110) ** 2 + ((Y - 520 * ASP) / 95) ** 2))
    gd = inside_gable()
    I = small_runs(t)
    st = [(150, 86, 142), (186, 104, 138), (226, 136, 122), (250, 178, 116), (255, 208, 136)]
    I["cloud"] = t.run("clouds", 5, [[K.lerp(st[(k - f // 2) % 5], st[(k - f // 2 - 1) % 5], (f % 2) / 2) for k in range(5)] for f in range(10)], 340)
    # behind the glass
    paint_floor(t, R)
    keep = t.rgb.copy()
    paint_sky(t, R)
    sky0 = t.rgb.copy()
    paint_city(t, R)
    q = np.hypot(X - CX, Y - CY)
    out = (q > DR) & (Y > 119 * ASP)
    t.rgb[out] = keep[out]
    air = np.abs(t.rgb - sky0).max(-1) < 1e-4
    paint_belfry(t, R)
    out = (gd > 0) & (Y < 126 * ASP)
    t.rgb[out] = sky0[out]
    paint_outside(t, R, gd)
    air &= (np.abs(t.rgb - sky0).max(-1) < 1e-4) | (Y > 130 * ASP)
    d = tracery(X - CX, Y - CY, q, np.arctan2(Y - CY, X - CX))
    clear = (q < R_IN - 1.6) & (d > 0.7) & (q > 13.5)
    air &= clear | (Y < 118 * ASP)
    paint_dial(t, R)
    beam(t, R, (9, 124), (HX, 124), 9, 0.46)
    for x in (24, 208, 264):
        rivet(t, x, 124, 1.6)
    light_pool(t, R)
    masks = [numeral_mask(k) for k in range(12)]
    for k, m in enumerate(masks):
        t.paint(E.FULL, np.clip(m, 0, 1), col("city", 0))
        t.lab[E.reduce2(m[..., None])[..., 0] > 0.5] = I["hours"] + k
    xw, yw = E.XW - CX, E.YW - CY                                       # the minutes, round the outside
    qw, tw = np.hypot(xw, yw), np.degrees(np.arctan2(xw, -yw))
    e = np.abs(np.mod(tw + 3, 6) - 3) * qw * math.pi / 180
    m = (np.abs(qw - 104.2) < 1.3) & (e < 0.8)
    t.lab[m] = I["hours"] + (np.round(-tw / 30).astype(int) % 12)[m]

    def half(a):
        return E.reduce2(a[..., None].astype(np.float32))[..., 0] > 0.6
    hands(t)
    glass_lights(t, I, half(air), half(clear))
    gas_lamp(t, R, I)
    hoist(t, R, I)
    # the works
    great = C.Gear(GW, GN, GM, ramp="brass", inner=GN * GM / 2 - 5.0, face="flat")
    b = great.drive(10, -20)
    c = b.drive(20, -62, spokes=5)
    up = C.Gear((236, 163), 20, GM, spokes=5, way=-1)
    up2 = up.drive(10, 38)
    hub = C.Gear(DC, 8, 2.6, way=-1)
    lo = C.Gear((271, 489), 10, GM)
    s1, s2 = C.Gear((300, 105), 7, 2.6, hub=2.6), C.Gear((300, 613), 7, 2.6, hub=2.6)
    indoors = (E.XW > 9) & (E.XW < 311)
    rt = GN * GM / 2
    still_wheel(t, great, ((26.2, 1.8, "brass", 0.62), (rt - 4.8, 1.6, "brass", 0.62)), 7.0)
    wheels = [(great, POCKETS, ((7.8, 23.8), (28.6, rt - 7.0)))]
    for g in (c, up):
        still_wheel(t, g, ((g.root - 2.8, 1.6, "iron", 0.66),), 4.6)
        wheels.append((g, 5, ((5.4, g.root - 5.0),)))
    turn_teeth(t, [great, b, c, up, up2, hub, lo, s1, s2], C.turning(1, 4), 56, indoors)
    for (p, r), (amp, ph) in zip(BELLS, ((5, 0), (7, 2.1), (8, 4.0))):
        t.animate("bells", E.bwin([p], r * 1.25 + 3), bell(p, r, amp, ph, 24), 24, 8, 90)
    fn, esc = escapement()
    sl = E.bwin([ESC, ANCHOR], 40)                                     # an iron cheek behind it, so that the teeth stand on one dark
    d = np.minimum(np.hypot(X[sl] - ESC[0], Y[sl] - ESC[1] * ASP) - esc.tip - 2.5, E.sd_box(X[sl], Y[sl], ANCHOR[0] - 19, 404 * ASP, ANCHOR[0] + 19, ESC[1] * ASP) - 2)
    t.paint(sl, 0.6 * np.clip(1 - np.maximum(d, 0) / 5, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d), C.shade(d, 1.2, "iron", 0.13, hi=0.6))
    t.animate("escape", E.bwin([ESC, ANCHOR], esc.tip + 2), fn, 24, 4, 84)
    still_wheel(t, esc, ((esc.root - 2.2, 1.3, "brass", 0.60),), 4.4)
    t.animate("pendulum", pit(t, R), pendulum(24), 24, PEND, 84)
    pitch = TAU * s1.r / 7

    def chain(X, Y, k):
        u, x = np.mod((640 * ASP - Y) / pitch - k / 4, 1.0), np.abs(X - 300)
        side = np.hypot(x, np.maximum(np.abs(u - 0.5) * pitch - 1.4, 0))
        ring = np.abs(side - 1.9) - 0.85                               # a link lying flat, a link on edge
        edge = np.maximum(x - 0.8, 2.0 - np.abs(u - 0.5) * pitch + 0.2)
        d = np.minimum(ring, edge)
        return np.where((d < 0)[..., None], np.where((ring < edge)[..., None], rc("brass", 0.72), rc("brass", 0.42)), 0.0), E.aa(d - 0.5)
    t.animate("teeth", E.mwin(296, 99, 304, 634), chain, 4, 8, 56)
    fittings(t, R, I)
    in_grate = np.zeros((H, W), bool)
    in_grate[GRATE[1]:GRATE[3], GRATE[0]:GRATE[2]] = True
    turn_teeth(t, grate_gears(), C.turning(1, 4), 56, in_grate)
    bracket(t, R)
    # what is solid
    rail(t, [(8, 640), LFOOT, APEX, RFOOT, (312, 640)], 3.0)
    rail(t, [(HX, 98), (HX, 542), (217, 590)])
    rail(t, [(HX, 395), (173, 413)], 2.6)
    a0 = [math.radians(a) for a in range(28, 151, 6)]
    rail(t, [(GW[0] + 58.5 * math.cos(a), GW[1] + 58.5 * math.sin(a) / ASP) for a in a0], 2.4)
    rail(t, [(60, 557), (104, 588)])
    rail(t, [(8, 596), (112, 635)])
    rail(t, [(208, 608), (190, 640)], 2.0)
    rail(t, [(43, 429), (39.5, 419), (41, 409), (46, 401)], 2.0)
    sl = E.bwin([(280, 505), (229, 575)], 8)
    t.metal(sl, E.sd_seg(E.XM[sl], E.YM[sl], T((280, 506)), T((229, 573))) - 2.0, "red", bevel=1.2, top=0.95)
    for p in ((HX, 98), (60, 557), (173, 413), (280, 506), (229, 573)):
        knob(t, p, 4.0 if p[0] != 173 else 3.6)
    knob(t, (GW[0] + 58.5 * math.cos(a0[0]), GW[1] + 58.5 * math.sin(a0[0]) / ASP), 3.6)
    t.flush_walls()
    turn_wheels(t, wheels, 56)
    crossings(t, esc)
    plaque(t, 14, 628, "FLOPPY FLIPPER")
    plaque(t, 222, 628, "ANTICLOCKWISE")
    plaque(t, 135, 621, "MIND THE STEP")
    q = np.hypot(E.XW - CX, E.YW - CY)
    t.regions = [((q < R_IN + 1.5) & (q > 13.5), ("sky", "city", "sun")), ((q >= R_IN + 1.5) & (q < R_OUT + 1.6), ("opal", "city"))]
    t.compile()
    bell_marks(t, I, E.reduce2(gd[..., None])[..., 0])
    one, two = dot_frames()
    t.display(*D1, one, ms=520)
    t.display(*D2, two, ms=640)
    # lamps in the floor
    sl = E.wwin(144, 580, 178, 604)
    d = E.sd_circle(E.XW[sl], E.YW[sl], T((160.5, 590)), 9.0)
    insert(t, sl, d, I["lamps"])
    t.text(160, 587, "2X", (0.03, 0.02, 0.01), F5, centre=True)
    lab = E.text_mask("2X", F5)
    t.lab[587:594, 160 - lab.shape[1] // 2:160 - lab.shape[1] // 2 + lab.shape[1]][lab] = 0
    for p, u, k in (((121, 489), (-0.80, 0.60), 1), ((27, 352), (0.0, -1.0), 2)):
        c0, v = T(p), (-u[1], u[0])
        pt = [(c0[0] + u[0] * f + v[0] * w, c0[1] + u[1] * f + v[1] * w) for f, w in ((9, 0), (0, 7.5), (0, 3), (-8, 3), (-8, -3), (0, -3), (0, -7.5))]
        sl = E.bwin([p], 15, "w")
        insert(t, sl, E.sd_poly(E.XW[sl], E.YW[sl], pt), I["lamps"] + k)
    t.flippers = [dict(key="left", piv=(110, 592), len=42.8, rest=30, up=-24, draw=flipper),
                  dict(key="right", piv=(210, 592), len=42.8, rest=150, up=204, draw=flipper),
                  dict(key="left", piv=(46, 400), len=40, rest=28, up=-28, draw=flipper)]
    for name, top in (("The belfry", 0), ("The dial", 196), ("The movement", 352), ("The flippers", 440)):
        t.view(name, top)
    states(t, I)
    ball_path(t)
    return t


def ball_path(t):
    """Up the hoist; two bells; down over the dial; into a pocket of the great wheel and up; the gantry flipper;
    back down the bracket, behind the pendulum's back; one save; and lost."""
    P = [(300, 604, 0.0)] + [(300, 604 - 500 * k / 10, 1.65 * k / 10) for k in range(1, 11)]
    P += [(298, 94, 1.72), (293, 87, 1.82), (285, 84, 1.94), (276, 85.5, 2.07), (266.5, 91.5, 2.2),            # over the top, onto the small bell
          (257, 84, 2.31), (246, 79, 2.43), (236, 78, 2.52), (227.5, 81.5, 2.6),                                     # and the great one
          (229, 86, 2.68), (229, 95, 2.80), (227, 108, 2.93), (224, 124, 3.06), (220, 143, 3.19), (215, 164, 3.32), (209, 186, 3.45),
          (202, 209, 3.58), (193, 233, 3.72), (182, 257, 3.87), (169, 281, 4.03), (155, 305, 4.2), (141, 329, 4.37), (128, 352, 4.53),
          (117, 374, 4.68), (110, 396, 4.82), (108, 417, 4.95), (112, 437, 5.08), (119, 453, 5.2), (123, 468, 5.32), (121, 479, 5.42),
          (113, 485, 5.53), (102, 487, 5.65)]
    speed = 360.0 / GN / (4 * 0.056)                                          # the wheel, degrees a second
    t0 = 5.70
    gap = 360.0 / POCKETS
    a0 = gap * 10 / PHASES + speed * t0                                          # where a pocket stands then
    t0 += (22 - a0) % gap / speed                                      # it waits on the cradle for the next one
    a0 = 22.0
    a1 = 224.0
    n = 24
    for k in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * k / n)
        P.append((GW[0] + R_POCK * math.cos(a), GW[1] + R_POCK * math.sin(a) / ASP, t0 + (a1 - a0) * k / n / speed))
    s = P[-1][2]
    P += [(25, 439, s + 0.10), (23.5, 421, s + 0.20), (23.5, 404, s + 0.29), (25.5, 390, s + 0.38), (31, 381.5, s + 0.48), (39, 380, s + 0.58), (48, 384, s + 0.70),
          (56, 389, s + 0.82), (65, 393.5, s + 0.94)]
    hit = s + 0.96
    P += [(82, 372, hit + 0.07), (104, 343, hit + 0.16), (128, 312, hit + 0.26), (152, 281, hit + 0.37), (175, 252, hit + 0.49), (196, 226, hit + 0.62),
          (214, 203, hit + 0.76), (229, 184, hit + 0.91), (241, 170, hit + 1.07), (250, 161, hit + 1.24), (256, 158, hit + 1.40), (260, 160, hit + 1.55), (261, 168, hit + 1.71),
          (260, 182, hit + 1.88), (257, 202, hit + 2.06), (252, 227, hit + 2.25), (246, 256, hit + 2.44), (239, 288, hit + 2.63), (231, 322, hit + 2.81), (223, 357, hit + 2.98),
          (214, 396.5, hit + 3.15), (209, 393, hit + 3.24), (203, 394, hit + 3.33), (197, 399.5, hit + 3.44)]
    late = ((0.10 - BEGIN / 24) * 2.016 - (hit + 3.44 + 0.45 + 0.45)) % 2.016 + 0.45     # it rolls as long as it takes for the bob to have just gone by
    P += [(197 - 29 * f ** 1.5, 399.5 + 4.9 * f ** 1.5, hit + 3.44 + late * f) for f in (0.25, 0.5, 0.75, 1.0)]
    u = P[-1][2]
    P += [(158, 412, u + 0.10), (149, 428, u + 0.21), (143, 447, u + 0.30), (140, 466, u + 0.40), (138, 487, u + 0.50), (135, 509, u + 0.60), (130, 532, u + 0.70),
          (122, 553, u + 0.79), (113, 571, u + 0.87), (109, 578, u + 0.92), (118, 582, u + 1.02), (127, 587, u + 1.14)]
    h2 = u + 1.16
    P += [(146, 575, h2 + 0.05), (176, 562, h2 + 0.13), (208, 550, h2 + 0.22), (237, 542.5, h2 + 0.31), (222, 531, h2 + 0.40), (203, 525, h2 + 0.51), (184, 525, h2 + 0.63), (170, 532, h2 + 0.75),
          (163, 545, h2 + 0.87), (160.5, 562, h2 + 0.98), (160, 582, h2 + 1.09), (160, 604, h2 + 1.19), (160, 628, h2 + 1.29), (160, 650, h2 + 1.38)]
    t.ball(P)
    t.flips = [(hit - 0.02, "left"), (h2 - 0.02, "left"), (h2 + 0.95, "right")]
    return P


def states(t, I):
    base = {n: r["frames"] for n, r in t.runs.items()}
    M = moods()
    by = {"arms": ("iron", "brass", "black", "wall"), "teeth": ("brass", "black", "wall", "oak"), "escape": ("brass", "black"),
          "bells": ("brass", "iron", "sky", "city", "oak", "black"), "pendulum": ("brass", "iron", "black", "oak"), "clouds": ("sky", "sun"), "crossings": ("brass", "black", "iron")}
    notes = dict(
        dawn="Six o'clock: the first hour. The ball starts here, and the town is still asleep.",
        noon="Halfway there. Everything on the table pays, and the light hides nothing.",
        midnight="The last train is at the platform: twelve strokes, twelve shots, and the spring is refilled at every one.",
        back="You are spending the spring: ball, wheels, pendulum and sun all run backwards until it is empty.")
    t.scene("dusk", "Dusk", "Almost seven, and the hour you are working on glows on the dial. Finish its job to make the clock strike.")
    on = {"dawn": ("dawn", 6, 0.15, 0.0), "noon": ("twelve", 11, 0.0, 0.0), "midnight": ("twelve", 0, 1.0, 1.0), "back": ("dusk", 7, 0.5, 0.8)}
    where = ["dusk", "dawn", "twelve"]
    for sid, label in (("dawn", "Dawn"), ("noon", "Noon"), ("midnight", "Midnight"), ("back", "Turning back")):
        art = M[sid]
        A = {n: art[E.RAMP0[n]:E.RAMP0[n] + len(c)] for n, c in RAMPS}
        runs = {n: (relight(base[n], art, r), t.runs[n]["ms"]) for n, r in by.items()}
        p, h, town, gas = on[sid]
        runs["hour"] = (t.hand_frames("hour", [where.index(p)], art, *HAND_BY[sid]), 1000)
        runs["minute"] = (t.hand_frames("minute", t.walk, art, *HAND_BY[sid]), 280)
        hot = (255, 92, 30) if sid != "back" else (255, 170, 70)
        runs["hours"] = ([[K.lerp(A["city"][0], hot, float(k == h) * (0.84 + 0.16 * math.cos(f / 12 * TAU))) for k in range(12)] for f in range(12)], 90)
        runs["rings"] = ([RING_OFF[sid]], 1000)
        runs["stars"] = (twinkle(relight([t.night], art, ("sky",))[0], STAR[sid]), 420)
        runs["gaslight"] = (gas_frames(gas, {"dawn": (128, 128, 130), "noon": (176, 176, 168)}.get(sid, (60, 40, 30))), 95)
        off = K.lerp(A["city"][1], A["city"][2], 0.5)
        tw = [[1, 0.6], [1, 1], [0.8, 1], [1, 1], [0.7, 1]]
        lit = (255, 210, 120) if sid != "back" else (255, 190, 120)
        runs["town"] = ([[K.lerp(off, lit, town * v) for v in f] for f in tw], 900)
        runs["express"] = ([[K.lerp(A["city"][0], lit if sid != "noon" else (170, 176, 184), float(c[0] > 120)) for c in f] for f in base["express"]], 130)
        t.scene(sid, label, notes[sid], runs=runs, art=art)
    # ---- events
    dark = tuple(255 * col("city", 0))
    strike = []
    for f in range(36):
        strike.append([K.lerp(dark, (255, 150, 50), max(0.0, 1 - ((f / 2.0 - k) % 12) / 4.0) if f < 30 else 0.2) for k in range(12)])
    r = t.runs["rings"]
    rings = [[K.lerp(r["off"][k], r["on"][k], max(0.0, 1 - ((f - 2.0 * k) % 12) / 5.0) if f >= 2.0 * k else 0.0) for k in range(2)] for f in range(36)]
    t.event("strike", "The hour strikes", dict(hours=(strike, 80), rings=(rings, 80), bells=(base["bells"] * 3, 40)),
            "The job is done: the bells ring it, the light goes round the numerals, and the sky moves on.")
    sp = t.runs["spring"]
    fill = [[K.lerp(sp["off"][k], sp["on"][k] if k != f // 3 else (255, 250, 214), float(k <= f / 3)) for k in range(6)] for f in range(18)] + \
           [[K.lerp(sp["on"][k], (255, 250, 214), v) for k in range(6)] for v in (1, 0, 1, 0, 0, 0)]
    t.event("wind", "Wind the spring", dict(spring=(fill, 90), teeth=(base["teeth"] * 24, 25), arms=(base["arms"] * 6, 25)),
            "Every good shot winds the weight up the hoist: each window is time you can take back.")
    lamp = t.runs["lamps"]
    flash = [1, 1, 0.3, 0, 0, 0, 1, 1, 0.5, 0, 1, 0, 1, 0]
    t.event("twice", "Twice!", dict(lamps=([[K.lerp(lamp["off"][k], (255, 240, 190), v) for k in range(3)] for v in flash], 110),
                                    rings=([[K.lerp(r["off"][k], r["on"][k], v) for k in range(2)] for v in flash], 110),
                                    hours=([[K.lerp(dark, (255, 170, 60), v) for k in range(12)] for v in flash], 110)),
            "You made that shot, took it back, and made it again: it counts both times.")


def looking(t, idx, look):
    """Pictures for whoever is painting: the whole table, its scenes, its zones, and the ball's path on it."""
    from PIL import Image, ImageDraw
    up = t.with_flippers(idx)
    t.picture(up, sx=2).save(os.path.join(look, "whole.png"))
    ims = [t.picture(up, 0.4, s["id"], sx=2) for s in t.scenes]
    o = Image.new("RGB", (sum(i.width + 8 for i in ims), ims[0].height))
    for k, i in enumerate(ims):
        o.paste(i, (k * (i.width + 8), 0))
    o.save(os.path.join(look, "scenes.png"))
    for name, sec in (("dial", (20, 196, 300, 400)), ("belfry", (0, 0, 320, 200)), ("works", (0, 384, 320, 524)), ("low", (0, 500, 320, 640))):
        t.picture(up, 0.4, crop=sec, sx=4).save(os.path.join(look, name + ".png"))
    im = t.picture(up, sx=2)
    d = ImageDraw.Draw(im)
    last = None
    for x, y, s in t.path:
        c = (x * 2, y * 2.4)
        d.ellipse([c[0] - 16, c[1] - 16, c[0] + 16, c[1] + 16], outline=(80, 255, 120))
        if last:
            d.line([last, c], fill=(80, 255, 255), width=2)
        d.text(c, "%.1f" % s, fill=(255, 255, 255))
        last = c
    im.save(os.path.join(look, "path.png"))


if __name__ == "__main__":
    look = sys.argv[sys.argv.index("--look") + 1] if "--look" in sys.argv else None
    t = build()
    idx = t.save(look or os.path.join(HERE, "out"))
    if look:
        looking(t, idx, look)
