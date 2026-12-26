#!/usr/bin/env python3
"""SIDE B: the inside of a floppy drive, and the thing that lives on the disk's other side.

A PLANNING file: concept art for docs/plans/completed/FLOPPY-FLIPPER-RETRO.md section 5, painted with
rckit.py. Run it to write out/sideb.png and out/sideb.json; import build() to look at it.

THE TWO TRICKS
  the disk     40 run colours, 5 tracks x 8 angular cells. A cell is a PLACE; the data goes
               round through the places with six blended steps a cell, and the paint dithers a
               cell's edge into its neighbour's, so the blend reads as turning.
  the floor    every floor pixel in the playfield is one of 16 run colours, 4 shades of picture
               A (the casting) x 4 of picture B (what is growing in it). Side A gives the four
               B-shades of an A-shade ONE colour, so the second picture is not faint there, it
               is absent; side B spreads them.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import rckit as K  # noqa: E402
import ehart as E  # noqa: E402

A12 = 1.2
W, H = 320, 600
T, aa, smooth, rc = E.T, E.aa, E.smooth, E.rc

# ------------------------------------------------------------------ colours --
RAMPS = [
    ("black",  [(0, 0, 0)]),
    ("hull",   [(8, 10, 16), (23, 29, 40), (40, 50, 65), (74, 89, 108), (92, 108, 128), (126, 144, 164),
                (164, 182, 200)]),
    ("wall",   [(40, 48, 60), (78, 92, 110), (120, 137, 156), (166, 183, 200), (212, 225, 236), (255, 255, 255)]),
    ("disk",   [(8, 5, 5), (20, 12, 10), (36, 21, 15), (58, 36, 25), (92, 62, 43), (138, 102, 74), (190, 158, 126),
                (236, 218, 194)]),
    ("copper", [(38, 13, 8), (80, 31, 14), (132, 59, 24), (188, 97, 42), (234, 148, 78), (255, 204, 148),
                (255, 238, 212)]),
    ("pcb",    [(3, 17, 19), (5, 32, 34), (9, 51, 50), (18, 78, 72), (44, 118, 104), (104, 172, 150)]),
    ("cream",  [(62, 50, 40), (112, 94, 70), (168, 148, 112), (216, 200, 160), (250, 240, 212)]),
    ("brass",  [(48, 35, 13), (98, 73, 27), (164, 128, 50), (232, 200, 112)]),
    ("red",    [(52, 9, 14), (112, 19, 26), (186, 37, 38), (250, 86, 66)]),
    ("rubber", [(13, 12, 16), (27, 26, 32), (48, 47, 55), (80, 79, 90)]),
    ("ink",    [(36, 48, 112), (84, 104, 178)]),
    ("cyan",   [(0, 52, 66), (0, 106, 126), (74, 200, 220)]),
]
# side B's own colours, ramp for ramp: not a tint. Steel is bone, copper is acid, the board is raw
# flesh, brass is violet, the paper has gone bad, and the disk's gloss is a wet eye's.
SIDE_B = [
    [(0, 0, 0)],
    [(9, 3, 15), (23, 9, 36), (41, 17, 60), (68, 32, 94), (98, 54, 128), (138, 88, 164), (184, 138, 200)],
    [(58, 30, 58), (112, 72, 92), (164, 130, 128), (212, 190, 168), (240, 230, 204), (255, 255, 240)],
    [(10, 2, 14), (26, 5, 30), (48, 10, 48), (78, 20, 70), (120, 44, 96), (176, 92, 126), (226, 160, 160),
     (255, 236, 214)],
    [(8, 26, 8), (20, 58, 10), (46, 106, 14), (92, 164, 22), (156, 226, 48), (214, 255, 118), (246, 255, 208)],
    [(28, 2, 22), (54, 5, 38), (92, 12, 58), (142, 26, 82), (196, 66, 112), (240, 140, 160)],
    [(44, 40, 24), (86, 84, 44), (138, 140, 78), (190, 196, 122), (232, 240, 184)],
    [(34, 14, 74), (76, 34, 146), (132, 76, 220), (208, 160, 255)],
    [(56, 0, 26), (124, 0, 46), (208, 16, 76), (255, 84, 122)],
    [(9, 4, 14), (23, 11, 32), (43, 23, 56), (74, 44, 92)],
    [(110, 0, 30), (188, 16, 60)],
    [(22, 60, 0), (72, 140, 0), (190, 255, 60)],
]

# ------------------------------------------------------------------ layout --
PF = (8, 4, 292, 578)
PL = (296, 60, 318, 596)
CX = 150.0
AY = 578
DC = (152, 300)                         # the disk's centre, and its radii (true units)
RD, RT, TW, RH = 109.0, 36.0, 14.0, 34.0  # edge, innermost track's inner edge, a track's width, the hub ring
HOLE_R = 9.0
LANES = [(112, 39), (150, 39), (188, 39)]
COILS = [(110, 78), (182, 76), (146, 106)]
COIL_R = 14.0
D1, D2 = (88, 134), (88, 448)
FLY, FLY_R, PUL, PUL_R = (241, 104), 21.0, (250, 193), 7.0
BANK = [(33, 256 + 11 * i) for i in range(8)]
EYE = (150, 408)                        # the index lamp, and on side B the great eye round it
SL_L = [(52, 470), (52, 504), (86, 516)]
SL_R = [(300 - x, y) for x, y in SL_L]
FLIP = [((100, 548), (137, 566)), ((200, 548), (163, 566))]
L = dict(playfield=PF, plunger=PL, slings=[SL_L, SL_R], flippers=FLIP, orbits=[(8, 138, 28, 350), (272, 138, 292, 350)],
         orbit_feet=dict(top=350, r=130.0, sweep=38.0), orbit_inner=4.0,
         displays=dict(one=(88, 134, 216, 182), two=(88, 448, 216, 496)))


class Table(K.Table):
    """The kit's quantiser matches by colour alone, and casting and polished steel share colours on
    side A; on side B they must part, so a wall's pixels are held to the wall's own ramp."""

    def index(self, gain=1.0):
        idx = super().index(gain)
        m = ((mean2(self.wall) > 0.3) | (self.steel & (self.cover_w() > 0.3))) & (self.lab == 0) & (idx > E.RAMP0["hull"]) & (idx < E.RAMP0["hull"] + 7)
        ramp = E.oklab(E.R["wall"])[:, 0]
        k = np.interp(E.oklab(E.reduce2(self.rgb)[m])[:, 0], ramp, np.arange(6))
        th = np.tile(E.BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W][m]
        idx[m] = E.RAMP0["wall"] + np.floor(k + 0.5 + (th - 0.5) * 0.3).astype(int)
        # and the frame outside the rail is one metal: no stray teal or ink where a shade falls between
        h0 = E.RAMP0["hull"]
        ok = (idx == 0) | ((idx >= h0) & (idx < h0 + 13)) | ((idx >= E.RAMP0["rubber"]) & (idx < E.RAMP0["rubber"] + 2))
        m = self.outside & (self.lab == 0) & ~ok
        k = np.interp(E.oklab(E.reduce2(self.rgb)[m])[:, 0], E.oklab(E.R["hull"])[:, 0], np.arange(7))
        idx[m] = h0 + np.floor(k + 0.5).astype(int)
        return idx


def dith(v, wide=0.5):
    """World-resolution shades from a float field: flat, patterned only near a band's edge."""
    h, w = v.shape
    th = np.tile(E.BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    return np.floor(v + 0.5 + (th - 0.5) * wide).astype(int)


def bayer(sl):
    return E.BAYER4[(np.arange(sl[0].start, sl[0].stop) % 4)[:, None], (np.arange(sl[1].start, sl[1].stop) % 4)[None]]


def bayer8(sl):
    return E.BAYER8[(np.arange(sl[0].start, sl[0].stop) % 8)[:, None], (np.arange(sl[1].start, sl[1].stop) % 8)[None]]


def mean2(a):
    return a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))


def spline(pts, n=14):
    """Catmull-Rom through layout points; returns true-unit points."""
    p = [np.array(T(q)) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(n):
            u = k / n
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * u
                              + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * u * u
                              + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * u ** 3))
    out.append(p[-2])
    return np.array(out)


# =================================================================== picture A: the casting ==
def casting(rng):
    """The chassis as a height field, lit from the upper left. Returns a value 0..1 (master grid)."""
    X, Y = E.XM, E.YM
    h = np.zeros(X.shape, np.float32)
    dc = T(DC)
    r = np.hypot(X - dc[0], Y - dc[1])
    th = np.arctan2(Y - dc[1], X - dc[0])

    def raise_(d, z, b=1.6):
        k_ = smooth(0, b, -d)
        np.maximum(h, h * (1 - k_) + z * k_, out=h)

    def cut(d, z, b=1.6):
        h[:] = h - z * smooth(0, b, -d)

    n1, n2 = E.fbm(rng, 60, 4), E.fbm(rng, 22, 4)
    # pockets milled between the ribs round the well: a wedge with rounded corners each
    pocket = np.full(X.shape, 99.0, np.float32)
    for a0, a1, r0, r1 in [(24, 41, 125, 171), (45, 60, 125, 168), (120, 135, 125, 168), (139, 156, 125, 171),
                           (203, 215, 134, 162), (318, 334, 126, 160), (64, 77, 125, 141), (103, 116, 125, 141)]:
        m = math.radians((a0 + a1) / 2)
        half = math.radians((a1 - a0) / 2)
        dth = np.abs(np.mod(th - m + math.pi, 2 * math.pi) - math.pi)
        qx, qy = (dth - half) * r + 3.5, np.maximum(r0 + 3.5 - r, r - r1 + 3.5)
        d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - 3.5
        pocket = np.minimum(pocket, d)
    # square-shouldered pockets elsewhere on the plate
    for x0, y0, x1, y1 in [(36, 62, 62, 90), (36, 98, 62, 118), (222, 50, 236, 60), (252, 50, 266, 60),
                           (56, 440, 72, 462), (228, 440, 244, 462),
                           (84, 524, 104, 538), (196, 524, 216, 538), (122, 546, 178, 566), (233, 134, 251, 154), (237, 158, 251, 178)]:
        pocket = np.minimum(pocket, E.sd_box(X, Y, x0 + 4, y0 * A12 + 4, x1 - 4, y1 * A12 - 4) - 4)
    cut(pocket, 2.0, 1.7)
    inp = pocket < -2.6
    # a second, shallower step inside each: how a mill leaves it
    cut(pocket + 5.0, 0.9, 1.2)
    # the well's rim: a raised, turned ring, and a fine groove in it
    raise_(np.maximum(r - 121.0, 114.5 - r), 2.2, 1.5)
    cut(np.abs(r - 117.6) - 0.6, 1.0, 0.7)
    cut(r - 113.5, 3.0, 2.5)
    # long ribs that tie the well to the walls, and run on down the plate
    ribs = [((56, 206), (32, 184)), ((44, 404), (66, 384)), ((32, 444), (74, 408)), ((268, 444), (226, 408)),
            ((106, 541), (70, 519)), ((194, 541), (230, 519)), ((150, 540), (150, 546)), ((150, 566), (150, 576)),
            ((74, 66), (92, 56)), ((34, 94), (74, 94)), ((66, 60), (66, 118)), ((244, 48), (244, 60)),
            ((56, 436), (74, 436)), ((226, 436), (244, 436)), ((40, 430), (40, 452)), ((260, 430), (260, 452))]
    for a, b in ribs:
        raise_(E.sd_seg(X, Y, T(a), T(b)) - 1.7, 1.7, 1.3)
    for k in (0, 1, 2):                                    # three beads rolled across the foot of the plate
        raise_(np.maximum(np.abs(np.hypot(X - 150, Y - 760 * A12) - (252 + 9 * k)) - 1.1, np.abs(X - 150) - 92 + 14 * k), 1.0, 1.1)
    # an oval housing round the index sensor
    e = E.sd_ell(X, Y, T(EYE), 34.0, 15.5)
    raise_(np.abs(e) - 1.8, 1.9, 1.3)
    cut(e + 3.0, 1.4, 1.6)
    raise_(E.sd_circle(X, Y, T(EYE), 9.5), 1.2, 1.4)
    # bosses under the screws
    for p in SCREWS:
        raise_(E.sd_circle(X, Y, T(p), 6.0), 2.4, 1.5)
    gy, gx = np.gradient(h, E.DY, E.DX)
    lit = gx * 0.55 + gy * 0.83
    v = 0.385 + 0.075 * np.clip(h, -2, 2) + 0.34 * np.clip(lit, -1.3, 1.6)
    # what stands up throws a shadow down and right
    sh = np.roll(np.roll(h, 4, 0), 4, 1) - h
    v -= 0.15 * np.clip(sh, 0, 1.5)
    # tool marks: turned round the well, swirled (perlage) under the flippers, brushed elsewhere
    ringm = np.sin(r * 1.9 + 4 * n1) * smooth(190, 120, r)
    row = np.floor(Y / 12.0)
    px = np.mod(X + 6.0 * np.mod(row, 2), 12.0) - 6.0
    py = np.mod(Y, 12.0) - 6.0
    swirl = np.sin(np.hypot(px + 2.0, py + 2.0) * 1.9) * smooth(8.0, 5.0, np.hypot(px, py)) + 0.7 * np.cos(np.arctan2(py, px) + 2.25)
    low = smooth(500 * A12, 516 * A12, Y)
    top = smooth(130 * A12, 118 * A12, Y)
    g = np.random.default_rng(5).random((E.MH, 26)).astype(np.float32)
    brush = np.asarray(E.Image.fromarray(g).resize((E.MW, E.MH), E.Image.BICUBIC)) - 0.5
    v += 0.065 * ringm * (1 - low) * (pocket > 0) + 0.075 * swirl * low * (pocket > 0)
    v += 0.16 * brush * (1 - low) * (0.35 + 0.65 * top) * (pocket > 0)
    v += 0.16 * (n1 - 0.5) + 0.10 * (n2 - 0.5)
    v += 0.04 * np.clip(1 - (X + Y) / 700.0, -1, 1)        # the light falls off across the plate
    v += 0.055 * inp * (np.mod(X - Y * 0.9, 5.0) < 1.4)    # and a face-mill's scallops in the pockets
    return v


SCREWS = [(74, 52), (236, 46), (30, 111 + 6), (38, 432), (92, 410), (208, 410), 
          (120, 541), (180, 541), (56, 520), (244, 520)]


# =================================================================== picture B: what grows ==
class Growth:
    """A float field of side B's shades (0 bare floor .. 3 brightest), painted back to front."""

    def __init__(self):
        self.v = np.zeros((H, W), np.float32)

    def put(self, sl, mask, val):
        v = self.v[sl]
        v[mask] = np.broadcast_to(val, v.shape)[mask]

    def vein(self, pts, r0, r1, rng, fork=0):
        """A wandering vessel: bright core, dark walls, and thinner ones off it."""
        c = spline(pts, 10)
        for k in range(1, len(c) - 1):
            c[k] += rng.normal(0, 0.9, 2)
        sl = E.bwin([(p[0], p[1] / A12) for p in c], r0 + 4, "w")
        X, Y = E.XW[sl], E.YW[sl]
        d = np.full(X.shape, 99.0, np.float32)
        n = len(c) - 1
        for k in range(n):
            d = np.minimum(d, E.sd_seg(X, Y, c[k], c[k + 1]) - (r0 + (r1 - r0) * k / n))
        old = self.v[sl]
        self.put(sl, (d < 0.9) & (old < 1), 1.0)
        self.put(sl, d < 0.0, 2.0)
        self.put(sl, d < -0.75, 2.9)
        for _ in range(fork):
            k = int(rng.integers(n // 4, n - 1))
            dirn = c[k + 1] - c[k]
            dirn = dirn / (np.hypot(*dirn) + 1e-6)
            s = 1 if rng.random() < 0.5 else -1
            a = s * rng.uniform(0.5, 1.1)
            u = np.array([dirn[0] * math.cos(a) - dirn[1] * math.sin(a), dirn[0] * math.sin(a) + dirn[1] * math.cos(a)])
            ln = rng.uniform(9, 24)
            q = [c[k], c[k] + u * ln * 0.5 + rng.normal(0, 2, 2), c[k] + u * ln]
            self.vein([(p[0], p[1] / A12) for p in q], max(0.55, r0 * 0.55), 0.3, rng, 1 if fork > 2 else 0)

    def tentacle(self, pts, r0, r1, side=1, suck=True, bend=1.0):
        c = spline(pts, 16)
        seg = np.hypot(*(c[1:] - c[:-1]).T)
        s = np.concatenate([[0], np.cumsum(seg)])
        f = s / s[-1]
        rad = r1 + (r0 - r1) * (1 - f) ** bend
        sl = E.bwin([(p[0], p[1] / A12) for p in c], r0 + 5, "w")
        X, Y = E.XW[sl], E.YW[sl]
        best = np.full(X.shape, 9e9, np.float32)
        ki = np.zeros(X.shape, int)
        for k in range(len(c)):
            d = np.hypot(X - c[k][0], Y - c[k][1]) / rad[k]
            m = d < best
            best[m], ki[m] = d[m], k
        tan = np.gradient(c, axis=0)
        tan /= np.hypot(tan[:, 0], tan[:, 1])[:, None] + 1e-6
        rr, tx, ty = rad[ki], tan[ki, 0], tan[ki, 1]
        dx, dy = X - c[ki, 0], Y - c[ki, 1]
        u = (-dx * ty + dy * tx) / rr                      # -1..1 across
        along = s[ki] + dx * tx + dy * ty
        d = (np.abs(u) - 1) * rr
        d = np.maximum(d, (best - 1) * rr)
        nx, ny = -ty * u, tx * u
        nz = np.sqrt(np.clip(1 - u * u, 0, 1))
        lam = np.clip(-0.52 * nx - 0.62 * ny + 0.58 * nz, 0, 1)
        val = 0.85 + 1.75 * lam
        val += 0.28 * np.sin(along * 2 * math.pi / np.maximum(rr * 0.62, 2.6)) * nz
        val = np.where(lam > 0.93, 3.0, val)
        halo = (d >= 0) & (d < 1.7)
        self.put(sl, halo, 0.0)
        self.put(sl, d < 0, np.clip(val, 1.0, 3.0))
        self.put(sl, (d < 0) & (d > -0.9), np.where(lam > 0.62, 2.0, 1.0))
        if suck:
            pos = r0 * 0.7
            while pos < s[-1] - r1:
                k = int(np.searchsorted(s, pos))
                k = min(k, len(c) - 1)
                rk = rad[k] * 0.40
                if rad[k] < 2.6:
                    break
                ctr = c[k] + side * np.array([-tan[k, 1], tan[k, 0]]) * rad[k] * 0.52
                q = np.hypot((X - ctr[0]), (Y - ctr[1]))
                self.put(sl, (q < rk + 0.5) & (d < -0.3), 3.0)
                self.put(sl, (q < rk - 0.75) & (d < -0.3), 1.0)
                pos += rad[k] * 0.98 + 0.8

    def eye(self, c, a, b, look=(0, 0), slit=True, lids=True, tilt=0.0, iris=0.62):
        """An eye: lids, a wet white, an iris with spokes, a slit."""
        c = T(c)
        sl = E.bwin([(c[0], c[1] / A12)], a + 7, "w")
        X0, Y0 = E.XW[sl] - c[0], E.YW[sl] - c[1]
        ct, st = math.cos(tilt), math.sin(tilt)
        X, Y = X0 * ct + Y0 * st, -X0 * st + Y0 * ct
        # an almond: two circular arcs
        R_ = (a * a + b * b) / (2 * b)
        d = np.maximum(np.hypot(X, Y - (R_ - b)) - R_, np.hypot(X, Y + (R_ - b)) - R_)
        if lids:
            self.put(sl, d < 4.6, 0.0)
            self.put(sl, d < 3.6, np.where(Y + X * 0.3 < 0, 2.0 + 0.9 * ((d > 1.4) & (d < 2.6)), 1.0 + 0.8 * (d < 1.6)))
        self.put(sl, d < 0.8, 0.0)
        ball = 3.0 - 1.5 * smooth(0.35 * a, 1.05 * a, np.hypot(X + 0.15 * a, Y * 1.1 + 0.2 * b)) - 0.7 * smooth(-0.2 * b, -b, Y)
        th = np.arctan2(Y, X)
        blood = (np.abs(np.mod(th * 9 / math.pi + 0.9 * np.sin(X * 0.7), 1.0) - 0.5) < 0.12) & (np.abs(X) > iris * b * 1.25)
        if a > 25:
            ball = np.maximum(ball, 3.05 - 1.1 * smooth(0.62 * a, a, np.abs(X)))
            blood = blood & (np.abs(X) > 0.52 * a)
        else:
            ball = 3.0 - 1.0 * smooth(0.55 * a, a, np.abs(X)) - 0.5 * smooth(-0.35 * b, -b, Y)
            blood = blood & (np.abs(X) > 0.7 * a)
        ball = np.where(blood, 1.0, ball)
        self.put(sl, d < 0, np.clip(ball, 1, 3))
        ix, iy = X - look[0], Y - look[1]
        q = np.hypot(ix, iy)
        ir = b * iris * 1.25
        ia = np.arctan2(iy, ix)
        spoke = 1.7 + 0.9 * np.cos(ia * 11 + 2.0 * np.sin(q)) * smooth(ir, ir * 0.3, q) + 0.5 * smooth(ir * 0.9, ir * 0.4, q)
        if a <= 25:
            spoke = np.where(q > ir * 0.62, 1.0, 1.9)
        self.put(sl, (q < ir) & (d < 0), np.clip(spoke, 1, 3))
        self.put(sl, (q < ir) & (q > ir - 1.1) & (d < 0), 1.0)
        pup = (np.abs(ix) / (0.24 * ir + 0.35) + (np.abs(iy) / (0.92 * ir)) ** 2 < 1) if slit else (q < 0.45 * ir)
        self.put(sl, pup & (d < 0), 0.0)
        g = np.hypot(ix + ir * 0.42, iy + ir * 0.45)
        self.put(sl, (g < max(0.8, ir * 0.17)) & (d < 0), 3.0)

    def fangs(self, c, r0, r1, a0, a1, n, curve=0.0):
        """A row of teeth standing on a circle, points inward, in dark gums."""
        c = T(c)
        sl = E.bwin([(c[0], c[1] / A12)], r0 + 6, "w")
        X, Y = E.XW[sl] - c[0], E.YW[sl] - c[1]
        r, th = np.hypot(X, Y), np.degrees(np.arctan2(Y, X))
        u = np.mod(th - a0, 360.0) / (a1 - a0)
        on = u < 1
        k = np.floor(u * n)
        f = u * n - k - 0.5
        ln = np.where(np.mod(k, 3) == 0, 1.0, np.where(np.mod(k, 3) == 1, 0.62, 0.8))
        tip = r0 - (r0 - r1) * ln
        prog = np.clip((r - tip) / (r0 - tip), 0, 1)
        gum = on & (r > r0 - 2.2 + 1.2 * np.cos(f * 2 * math.pi)) & (r < r0 + 3.0)
        t_ = on & (r > tip) & (r < r0) & (np.abs(f + curve * (1 - prog) * 0.5) < 0.46 * prog ** 0.72)
        rim = on & (r > tip - 1.2) & (r < r0 + 1) & (np.abs(f) < 0.5 * np.clip(prog + 0.12, 0, 1) ** 0.72)
        self.put(sl, rim, 0.0)
        self.put(sl, gum, 1.6 + 0.5 * np.cos(f * 6.283))
        self.put(sl, t_, np.clip(3.1 - 1.5 * np.clip(f * 3.0, 0, 1) - 0.25 * prog, 1, 3))


def growth():
    rng = np.random.default_rng(66)
    g = Growth()
    # veins first: they lie flat on the floor, everything else is over them
    for pts, r in [(((60, 196), (44, 170), (36, 140), (50, 108), (40, 74)), 1.9),
                   (((50, 108), (74, 90), (88, 62), (80, 40)), 1.6),
                   (((40, 74), (30, 54), (44, 36), (70, 24), (110, 18), (150, 16)), 1.5),
                   (((250, 206), (262, 176), (258, 150)), 1.6),
                   (((262, 80), (244, 66), (214, 58), (206, 40)), 1.6),
                   (((262, 80), (276, 100), (289, 146), (287, 200), (289, 260), (287, 330)), 1.5),
                   (((12, 140), (13, 190), (11, 240), (13, 300), (11, 345), (26, 400)), 1.5),
                   (((12, 140), (16, 100), (26, 64), (46, 40)), 1.5),
                   (((70, 410), (44, 440), (18, 470), (16, 520), (30, 552)), 1.8),
                   (((232, 410), (256, 440), (282, 474), (284, 520), (268, 552)), 1.8),
                   (((60, 536), (96, 566), (132, 584)), 1.4), (((240, 536), (204, 566), (168, 584)), 1.4),
                   (((112, 512), (128, 530), (120, 548), (146, 566), (150, 590)), 1.6),
                   (((190, 512), (174, 532), (184, 548), (156, 562), (150, 590)), 1.6),
                   (((44, 470), (40, 500), (52, 526), (84, 540)), 1.4),
                   (((258, 470), (262, 500), (248, 526), (216, 540)), 1.4),
                   (((148, 60), (146, 84), (150, 120)), 1.2), (((96, 430), (80, 440), (66, 462)), 1.3),
                   (((204, 430), (222, 440), (234, 462)), 1.3)]:
        g.vein(pts, r, 0.7, rng, 5)
    # the mouth the disk sits in
    g.fangs(DC, 122.0, 110.4, 28, 152, 36)
    g.fangs(DC, 122.0, 110.4, 200, 332, 38)
    g.fangs(DC, 121.0, 111.5, 154, 199, 13)
    # arms out from under the disk: the big ones low, where the ball is longest in view
    g.tentacle([(118, 392), (96, 404), (70, 402), (48, 416), (40, 440), (50, 458), (66, 456), (70, 442), (60, 434)],
               11.5, 1.6, 1, bend=0.8)
    g.tentacle([(184, 392), (210, 402), (234, 398), (256, 412), (264, 436), (252, 456), (234, 452), (232, 438)],
               11.0, 1.6, -1, bend=0.8)
    g.tentacle([(60, 372), (44, 384), (30, 376), (20, 392), (24, 424), (14, 452), (18, 486), (10, 510)], 6.5, 1.0, 1)
    g.tentacle([(244, 370), (258, 380), (270, 372), (282, 390), (276, 422), (286, 452), (280, 490), (288, 516)],
               6.5, 1.0, -1)
    # up the left shoulder and round the top
    g.tentacle([(78, 226), (58, 212), (46, 190), (54, 160), (40, 132), (52, 104), (72, 108), (70, 122)], 8.0, 1.2, 1)
    g.tentacle([(42, 124), (30, 104), (23, 70), (40, 46), (66, 44), (74, 58), (62, 68), (52, 62)], 6.0, 1.2, -1)
    g.tentacle([(228, 224), (246, 214), (262, 196), (264, 164), (258, 134), (268, 104), (264, 78), (252, 56),
                (236, 54), (228, 64), (234, 74)], 6.5, 1.2, 1)
    g.tentacle([(206, 58), (190, 60), (170, 58), (150, 62), (130, 56), (112, 60), (96, 54)], 3.6, 0.8, 1)
    # what comes up from the drain
    g.tentacle([(140, 592), (134, 572), (112, 560), (104, 540), (118, 526), (136, 532), (134, 546), (122, 544)],
               7.5, 1.2, 1, bend=0.8)
    g.tentacle([(160, 592), (168, 570), (190, 560), (198, 540), (184, 524), (166, 530), (166, 544), (178, 546)],
               7.5, 1.2, -1, bend=0.8)
    g.tentacle([(98, 578), (74, 556), (52, 546), (36, 528), (40, 508), (30, 494)], 5.0, 1.0, 1)
    g.tentacle([(202, 578), (226, 556), (248, 546), (264, 528), (260, 508), (270, 494)], 5.0, 1.0, -1)
    # eyes
    g.eye(EYE, 33.0, 15.0, slit=False, iris=0.60)
    for c, a, b, look, tl in [((52, 78), 13, 7.5, (2, 1), -0.35), ((72, 110), 8, 5, (1, 0), 0.5),
                              ((22, 116), 6.5, 4.2, (0, 1), 1.2),
                              ((62, 392), 7, 4.4, (1, -1), -0.6), ((242, 390), 7, 4.4, (-1, -1), 0.6),
                              ((92, 526), 9, 5.4, (2, 1), 0.45), ((208, 526), 9, 5.4, (-2, 1), -0.45),
                              ((38, 482), 5.5, 3.6, (0, 1), 1.4), ((262, 482), 5.5, 3.6, (0, 1), 1.7),
                              ((150, 552), 8.5, 5.4, (0, 1), 0.0), ((130, 24), 6.5, 4, (0, 1), -0.15),
                              ((178, 24), 6.5, 4, (0, 1), 0.2), ((234, 40), 7, 4.4, (-1, 1), 0.4)]:
        g.eye(c, a, b, look, tilt=tl)
    return g.v


# ======================================================================== the table ==
def build():
    t = Table("sideb", H, RAMPS, led=[(3, 15, 14), (150, 255, 214)])
    t.title = "SIDE B"
    rng = np.random.default_rng(525)
    X, Y, XW, YW = E.XM, E.YM, E.XW, E.YW
    FULL = E.FULL
    dc = T(DC)
    r = np.hypot(X - dc[0], Y - dc[1])
    floor_ok = np.ones((H, W), bool)                      # world pixels that are bare casting

    def own(sl_m, a):
        """These master pixels are a thing, not floor."""
        m = np.zeros((E.MH, E.MW), np.float32)
        m[sl_m] = a
        floor_ok[mean2(m) > 0.3] = False

    # ------------------------------------------------------------ 1. the casting --
    v = casting(rng)
    ln = E.oklab(np.array(RAMPS[1][1][:4], np.float32) / 255)[:, 0]

    def floor_rgb(val):
        return rc("hull", np.clip(val, 0, 1) * 3 / 6.0)

    t.rgb[:] = floor_rgb(v)
    # stamped words
    for x, y, s in [(34, 214, "TRK"), (36, 221, "00"), (40, 74, "P1"), (92, 560, "0V"), (202, 560, "5V"),
                    (143, 555, "8088")]:
        if not s:
            continue
        m = E.text_mask(s)
        t.stamp(x + 1, y + 1, m, E.col("hull", 0), 0.8)
        t.stamp(x, y, m, E.col("hull", 3), 0.9)

    def shade_floor(sl, a, c=(0, 0, 0.01)):
        t.paint(sl, a, c)

    def lane(x0, y0, x1, y1, k=0.62):
        sl = E.mwin(x0, y0, x1, y1)
        shade_floor(sl, np.full(t.rgb[sl].shape[:2], k, np.float32), E.col("hull", 0))

    for o in L["orbits"]:
        lane(*o)
    for lx, ly in LANES:
        lane(lx - 13, ly - 13, lx + 13, ly + 13, 0.72)
    for x0, y0, x1, y1 in ((32, 456, 52, 510), (8, 456, 28, 534)):
        lane(x0, y0, x1, y1)
        lane(300 - x1, y0, 300 - x0, y1)

    def shadow(sl, d, dx=3, dy=4, a=0.55, soft=2.5):
        """What stands d < 0 over the floor darkens it, down and to the right."""
        s = np.clip(0.5 - d / soft, 0, 1)
        s = np.roll(np.roll(s, dy, 0), dx, 1) * (1 - aa(d))
        t.paint(sl, s * a, (0, 0, 0.015))

    def screw(p, rr=3.6, ramp="wall", ang=0.6):
        sl = E.bwin([p], rr + 3)
        c = T(p)
        dx, dy = X[sl] - c[0], Y[sl] - c[1]
        q = np.hypot(dx, dy)
        t.paint(sl, aa(q - rr - 0.8), (0, 0, 0.02))
        t.paint(sl, aa(q - rr), rc(ramp, 0.50 - 0.36 * (dx + dy) / rr))
        ca, sa = math.cos(ang), math.sin(ang)
        a, b = np.abs(dx * ca + dy * sa), np.abs(-dx * sa + dy * ca)
        slot = np.minimum(np.maximum(a - rr * 0.72, b - 0.55), np.maximum(b - rr * 0.72, a - 0.55))
        t.paint(sl, aa(slot) * 0.95, (0.02, 0.02, 0.05))
        own(sl, aa(q - rr - 0.8))

    # ------------------------------------------------- 2. the mouth, under the arch --
    ac = (CX, (PF[1] + 43) * A12)
    e1 = E.sd_ell(X, Y, ac, 116.0, 36.5 * A12)
    e2 = E.sd_ell(X, Y, (CX, (PF[1] + 50) * A12), 126.0, 32.0 * A12)
    slot = np.maximum(np.maximum(e1, -e2), Y - 34 * A12)
    t.paint(FULL, aa(slot - 1.6), E.col("hull", 4))
    t.paint(FULL, aa(slot - 0.5), (0, 0, 0))
    t.paint(FULL, aa(slot + 1.6), rc("rubber", 0.35 + 0.25 * np.sin(X * 1.9)))
    t.paint(FULL, aa(slot + 3.4), E.col("disk", 1))
    t.paint(FULL, aa(np.abs(slot + 4.6) - 0.5), E.col("disk", 3))
    own(FULL, aa(slot - 1.6))

    # ------------------------------------------------- 3. the stepper's stator --
    sc = T((146, 88))
    d_st = E.sd_ell(X, Y, sc, 68.0, 42.0)
    ths = np.arctan2((Y - sc[1]) / 42.0, (X - sc[0]) / 68.0)
    shadow(FULL, d_st)
    lam_ = 0.30 + 0.05 * np.sin(np.hypot((X - sc[0]) / 68.0, (Y - sc[1]) / 42.0) * 90)
    t.paint(FULL, aa(d_st), rc("hull", lam_))
    t.paint(FULL, aa(np.abs(d_st + 0.9) - 0.7), rc("hull", 0.62 - 0.2 * (np.cos(ths) + np.sin(ths))))
    inner = d_st + 7.0
    teeth = np.abs(np.mod(ths / (2 * math.pi) * 36, 1.0) - 0.5) * 2
    d_in = np.maximum(inner, -(inner + 5.0)) + 0
    t.paint(FULL, aa(inner), E.col("rubber", 0))
    t.paint(FULL, aa(d_in) * (teeth < 0.52), rc("hull", 0.55 + 0.12 * (teeth < 0.25)))
    # the rotor's face: a fine toothed magnet ring, dark, lying between the three coils
    rr = np.hypot(X - sc[0], Y - sc[1])
    tr = np.arctan2(Y - sc[1], X - sc[0])
    t.paint(FULL, aa(inner + 6.2), rc("rubber", 0.24 + 0.06 * np.sin(rr * 1.6)))
    t.paint(FULL, aa(np.abs(rr - 27.0) - 2.6) * (d_st < -9), np.where((np.mod(tr / (2 * math.pi) * 40, 1) < 0.5)[..., None],
            E.col("rubber", 2), E.col("rubber", 1)))
    for i, c in enumerate(COILS):                          # copper light on the iron near each coil
        q = np.hypot(X - c[0], Y - c[1] * A12)
        gl = np.exp(-np.maximum(q - COIL_R, 0) / 7.0) * (d_st < 0)
        t.rgb += (rc("copper", 0.10 + 0.38 * gl) - t.rgb) * (0.62 * gl)[..., None]
    own(FULL, aa(d_st - 0.3))

    # its harness: four wires from the motor down to a plug on the board
    for i, (rp, a_) in enumerate((("red", 0.80), ("brass", 0.85), ("ink", 0.9), ("cream", 0.85))):
        pts = spline([(83 - 0.6 * i, 96 + 2.3 * i), (75 - i, 98 + 2.5 * i), (69 + 0.6 * i, 106 + 2.0 * i), (70 + 2.6 * i, 118),
                      (68 + 2.6 * i, 131)], 10)
        pl_ = [tuple(p) for p in pts]
        s_ = E.bwin([(p[0], p[1] / A12) for p in pl_], 8)
        d = E.sd_pline(X[s_], Y[s_], pl_)
        shadow(s_, d - 1.2, 4, 5, 0.5)
        t.paint(s_, aa(d - 1.7), (0, 0, 0.01))
        dl = E.sd_pline(X[s_] + 0.5, Y[s_] + 0.5, pl_)
        t.paint(s_, aa(d - 1.05), rc(rp, a_ - 0.42 * np.clip(dl, 0, 1.6)))
        own(s_, aa(d - 1.7))
    s_ = E.mwin(78, 88, 90, 108)
    d = E.sd_box(X[s_], Y[s_], 81, 94 * A12, 86, 105 * A12) - 1.0
    t.paint(s_, aa(d - 0.8), (0, 0, 0))
    t.paint(s_, aa(d), rc("rubber", 0.8))
    own(s_, aa(d - 0.8))

    # ------------------------------------------------- 4. the controller board --
    d_b = E.sd_box(X, Y, 37, 128 * A12 + 3, 222, 206 * A12 - 3) - 3.0
    d_b = np.maximum(d_b, 131.0 - r)
    d_b = np.maximum(d_b, 26.0 - np.hypot(X - FLY[0], Y - FLY[1] * A12))
    for p in ((41, 133), (41, 201)):
        d_b = np.maximum(d_b, 2.0 - np.hypot(X - p[0], Y - p[1] * A12))
    shadow(FULL, d_b, a=0.7)
    n3 = E.fbm(rng, 30, 3)
    t.paint(FULL, aa(d_b), rc("pcb", 0.26 + 0.16 * (n3 - 0.5)))
    t.paint(FULL, aa(np.abs(d_b + 0.8) - 0.6), rc("pcb", 0.62))
    own(FULL, aa(d_b))
    bw = mean2(d_b.astype(np.float32)) < -1.6

    def chip(x, y, w, h_, word=None, pins="tb"):
        """A chip from above: legs, body, notch, a printed line."""
        sl = E.mwin(x - 4, y - 4, x + w + 5, y + h_ + 5)
        d = E.sd_box(X[sl], Y[sl], x + 0.8, y * A12 + 0.8, x + w - 0.8, (y + h_) * A12 - 0.8) - 0.8
        shadow(sl, d, 2, 3, 0.7)
        if "t" in pins:
            for k in range(int(x) + 1, int(x + w) - 1, 3):
                for yy, c in ((y - 2, 4), (y - 1, 3), (y + h_, 3), (y + h_ + 1, 1)):
                    t.stamp(k, int(yy), np.ones((1, 1), bool), E.col("wall", c))
        if "l" in pins:
            for k in range(int(y) + 1, int(y + h_) - 1, 3):
                for xx, c in ((x - 2, 4), (x - 1, 3), (x + w, 3), (x + w + 1, 1)):
                    t.stamp(int(xx), k, np.ones((1, 1), bool), E.col("wall", c))
        t.paint(sl, aa(d), rc("rubber", 0.42 - 0.10 * (Y[sl] - y * A12) / (h_ * A12)))
        t.paint(sl, aa(np.abs(d + 0.5) - 0.5) * ((X[sl] - x < 1.2) | (Y[sl] - y * A12 < 1.2)), E.col("rubber", 3))
        if word:
            t.text(x + w / 2 + 1, y + h_ // 2 - 2, word, E.col("hull", 4), centre=True)

    t.traces = []                                          # polylines the data runs along
    for k in range(6):
        t.traces.append([(47 + 4 * k, 160), (47 + 4 * k, 168 + 2 * k), (52 + 2.0 * k, 174 + 2 * k), (52 + 2.0 * k, 184)])
    for k in range(3):                                     # three buses under the display
        t.traces.append([(80, 186.5 + 2.6 * k), (222, 186.5 + 2.6 * k)])
    t.traces += [[(84, 131), (216, 131)], [(82, 140), (76, 144), (72, 144)], [(82, 148), (74, 152), (72, 152)]]
    for pts in t.traces:                                    # their copper, under the light
        sl = E.bwin(pts, 5)
        d = E.sd_pline(X[sl], Y[sl], [T(p) for p in pts])
        t.paint(sl, aa(d - 1.1) * aa(d_b[sl] + 2), E.col("pcb", 0))
        t.paint(sl, aa(d - 0.55) * aa(d_b[sl] + 2), E.col("pcb", 3))
        for p in (pts[0], pts[-1]):
            q = np.hypot(X[sl] - p[0], Y[sl] - p[1] * A12)
            t.paint(sl, aa(q - 1.6) * aa(d_b[sl] + 2), E.col("brass", 2))
            t.paint(sl, aa(q - 0.6) * aa(d_b[sl] + 2), (0, 0, 0))
    chip(46, 140, 26, 16, "8088")
    chip(50, 187, 20, 8)
    for i, (x, y) in enumerate(((78, 158), (78, 163), (78, 168), (78, 173))):   # resistors
        t.stamp(x - 3, y + 1, np.ones((1, 9), bool), E.col("wall", 2))
        t.stamp(x - 1, y, np.ones((3, 5), bool), E.col("cream", 2))
        t.stamp(x, y, np.ones((3, 1), bool), E.col("red", 2))
        t.stamp(x + 2, y, np.ones((3, 1), bool), E.col("brass", 1 + i % 3))
    s_ = E.mwin(64, 126, 82, 138)                          # the harness's plug
    d = E.sd_box(X[s_], Y[s_], 67.5, 130 * A12, 78.5, 134 * A12) - 1.0
    shadow(s_, d, 2, 3, 0.7)
    t.paint(s_, aa(d - 0.6), (0, 0, 0))
    t.paint(s_, aa(d), rc("cream", 0.72 - 0.04 * (Y[s_] - 131 * A12)))
    for k in range(4):
        t.stamp(68 + 3 * k, 132, np.ones((2, 1), bool), E.col("cream", 0))
    for x, y, rr_ in ((40, 176, 4.0), (41, 164, 3.2), (43, 196, 3.4)):   # electrolytics
        sl = E.bwin([(x, y)], 8)
        q = np.hypot(X[sl] - x, Y[sl] - y * A12)
        shadow(sl, q - rr_, 2, 3, 0.7)
        t.paint(sl, aa(q - rr_), rc("rubber", 0.5))
        t.paint(sl, aa(q - rr_ + 1.0), rc("hull", 0.75 - 0.06 * (X[sl] - x + Y[sl] - y * A12)))
        t.paint(sl, aa(np.minimum(np.abs(X[sl] - x), np.abs(Y[sl] - y * A12)) - 0.35) * aa(q - rr_ + 1.4), E.col("hull", 1))

    # ------------------------------------------------- 5. flywheel, belt, motor pulley --
    fc, pc = T(FLY), T(PUL)
    dfx, dfy = pc[0] - fc[0], pc[1] - fc[1]
    dd = math.hypot(dfx, dfy)
    ux, uy = dfx / dd, dfy / dd
    Rf, Rp = FLY_R + 1.4, PUL_R + 1.4
    ca = (Rf - Rp) / dd
    sa = math.sqrt(1 - ca * ca)
    n_a = (ux * ca - uy * sa, uy * ca + ux * sa)           # the two tangent normals
    n_b = (ux * ca + uy * sa, uy * ca - ux * sa)
    fsl = E.mwin(214, 78, 270, 206)
    Xf, Yf = X[fsl], Y[fsl]
    # the wheel stands in a round recess
    qf, qp = np.hypot(Xf - fc[0], Yf - fc[1]), np.hypot(Xf - pc[0], Yf - pc[1])
    t.paint(fsl, aa(qf - 25.2), E.col("hull", 0))
    t.paint(fsl, aa(np.abs(qf - 25.4) - 0.6), rc("hull", 0.42 - 0.010 * (Xf - fc[0] + Yf - fc[1])))
    t.paint(fsl, aa(qp - 11.0), E.col("hull", 0))
    own(fsl, aa(np.minimum(qf - 25.2, qp - 11.0)))

    def hull_dist(Xg, Yg, a, b, ra, rb):
        """Distance to the outline of the belt's loop (a tapered capsule)."""
        vx, vy = b[0] - a[0], b[1] - a[1]
        l_ = math.hypot(vx, vy)
        px, py = Xg - a[0], Yg - a[1]
        s_ = (px * vx + py * vy) / l_
        t_ = np.abs(-px * vy + py * vx) / l_
        k_ = (ra - rb) / l_
        c_ = math.sqrt(1 - k_ * k_)
        w_ = s_ * c_ - t_ * k_                             # along the slanted side
        return np.where(w_ < 0, np.hypot(px, py) - ra, np.where(w_ > l_ * c_, np.hypot(px - vx, py - vy) - rb,
                                                                s_ * k_ + t_ * c_ - ra))
    d_loop = hull_dist(Xf, Yf, fc, pc, Rf, Rp)
    band = np.abs(d_loop) - 1.7
    shadow(fsl, band, 3, 4, 0.75)
    # the wheel: a turned steel face with an anisotropic glint
    th_f = np.arctan2(Yf - fc[1], Xf - fc[0])
    glint = 0.5 + 0.5 * np.cos(2 * (th_f + 2.2))
    t.paint(fsl, aa(qf - FLY_R), rc("hull", 0.42 + 0.44 * glint ** 3 + 0.04 * np.sin(qf * 3.1)))
    t.paint(fsl, aa(np.abs(qf - 15.0) - 0.8), E.col("hull", 1))
    t.paint(fsl, aa(np.abs(qf - 6.0) - 0.8), E.col("hull", 0))
    t.paint(fsl, aa(qf - 5.2), rc("brass", 0.75 - 0.07 * (Xf - fc[0] + Yf - fc[1])))
    t.paint(fsl, aa(qf - 1.6), (0, 0, 0))
    t.paint(fsl, aa(qp - PUL_R), rc("brass", 0.60 - 0.055 * (Xf - pc[0] + Yf - pc[1])))
    t.paint(fsl, aa(np.abs(qp - 4.2) - 0.6), E.col("brass", 0))
    t.paint(fsl, aa(qp - 1.7), E.col("wall", 4))
    t.paint(fsl, aa(band - 0.6), (0, 0, 0))
    t.paint(fsl, aa(band), E.col("rubber", 2))
    own(fsl, aa(band - 0.6))

    # ------------------------------------------------- 6. the disk --
    th = np.arctan2(Y - dc[1], X - dc[0])
    t.paint(FULL, aa(r - 113.6), (0, 0, 0.01))
    t.paint(FULL, aa(r - RD), E.col("disk", 1))
    edge = np.cos(th + 2.25)                                # lit where it faces the light
    t.paint(FULL, aa(np.abs(r - (RD - 1.0)) - 1.0), rc("disk", 0.40 + 0.34 * edge))
    grooves = 0.5 + 0.5 * np.cos((r - RT) * 2 * math.pi / 3.5)
    t.paint(FULL, aa(r - RD + 2.4) * (r > RH), rc("disk", 0.16 + 0.10 * grooves))
    # the reinforced hub: a pale ring, its clamp, the spindle
    t.paint(FULL, aa(r - RH - 1.0), E.col("disk", 0))
    t.paint(FULL, aa(r - RH), rc("cream", 0.52 + 0.30 * edge * np.sign(r - 28.5) + 0.10 * np.sin(th * 40) * (np.abs(r - 28.5) < 3)))
    t.paint(FULL, aa(np.abs(r - 28.5) - 3.6), rc("cream", 0.66 + 0.14 * np.cos(2 * (th + 2.25))))
    t.paint(FULL, aa(r - 23.4), (0, 0, 0))
    t.paint(FULL, aa(r - 22.4), rc("wall", 0.48 + 0.34 * edge))
    t.paint(FULL, aa(r - 20.2), E.col("rubber", 0))
    t.paint(FULL, aa(r - HOLE_R - 1.8), rc("wall", 0.55 - 0.40 * edge))
    t.paint(FULL, aa(r - HOLE_R), (0, 0, 0))
    own(FULL, aa(r - 113.0))

    # ------------------------------------------------- 7. the label round display 2 --
    lx0, ly0, lx1, ly1 = 78, 423, 226, 502
    sl = E.mwin(lx0 - 4, ly0 - 4, lx1 + 8, ly1 + 8)
    d_l = E.sd_box(X[sl], Y[sl], lx0 + 6, ly0 * A12 + 6, lx1 - 6, ly1 * A12 - 6) - 6.0
    shadow(sl, d_l, 2, 3, 0.6)
    n4 = E.fbm(rng, 34, 4)[sl]
    paper = 3.05 + 1.5 * (n4 - 0.5) - 0.0045 * (Y[sl] - ly0 * A12) - 0.5 * smooth(6, 0, -d_l)
    t.paint(sl, aa(d_l), E.R["cream"][np.clip(E.up(dith(mean2(paper.astype(np.float32)), 0.5)), 2, 4)])
    t.paint(sl, aa(np.abs(d_l + 0.7) - 0.6), rc("cream", 0.88))
    own(sl, aa(d_l))
    for yy in range(434, 446, 5):                          # ruled lines, and the red margin
        t.stamp(lx0 + 5, yy, np.ones((1, lx1 - lx0 - 10), bool), E.col("ink", 1), 0.75)
    t.stamp(lx0 + 5, 498, np.ones((1, lx1 - lx0 - 10), bool), E.col("ink", 1), 0.75)
    t.stamp(lx0 + 4, ly0 + 2, np.ones((3, lx1 - lx0 - 8), bool), E.col("red", 2))
    # writing on it, in a careful hand: strokes on a 4 x 6 grid, y down, slanted as it is drawn
    HAND = {"m": ["0,6 0,3 .3,2.4 1,2.2 1.6,3 1.6,6", "1.6,3 2.4,2.2 3.2,2.6 3.4,6"], "y": ["0,2.4 .4,4.8 1.6,5 2.4,2.4", "2.4,2.4 2,7 .4,7.6"],
            "g": ["2.4,2.6 1,2.2 0,4 .8,5.6 2.2,5 2.4,2.4 2.2,7 .4,7.6"], "a": ["2.4,2.8 1,2.2 0,4.2 .8,6 2.2,5 2.4,2.4 2.8,6"],
            "e": ["0,4.2 2.2,3.8 1.8,2.2 .4,2.6 0,4.6 1,6 2.6,5.4"], "s": ["2.2,2.6 .8,2.2 .4,3.4 2,4.6 1.6,6 0,5.6"],
            "d": ["2.4,3 1,2.4 0,4.2 .8,6 2.2,5 2.8,-.6 2.6,6"], "o": ["1.2,2.2 0,3.8 .8,6 2.2,5.4 2.4,3 1.2,2.2"],
            "n": ["0,6 .2,2.4", ".2,3.4 1.6,2.2 2.4,3 2.4,6"], "t": ["1.2,-.2 .8,5 1.6,6 2.4,5.4", "0,1.8 2.4,1.6"],
            "r": ["0,6 .2,2.4", ".2,3.6 1.2,2.2 2.2,2.6"], "!": ["1,-.8 .6,4", ".5,5.6 .6,6"], " ": []}

    def script(x, y, word):
        for ch in word:
            for st_ in HAND[ch]:
                pts = [tuple(float(q) for q in p.split(",")) for p in st_.split()]
                pts = [(x + p[0] * 1.15 - (p[1] - 6) * 0.22, y + (p[1] - 6) * 1.05) for p in pts]
                s2 = E.bwin(pts, 4)
                t.paint(s2, aa(E.sd_pline(X[s2], Y[s2], [T(p) for p in pts]) - 0.60), E.col("ink", 0))
            x += 4.9 if ch == "m" else 2.6 if ch in " !" else 4.0
    script(lx0 + 9, 438, "my games")
    script(lx0 + 88, 438, "do not erase!")

    # ------------------------------------------------------- 8. walls --
    pfx0, pfy0, pfx1, _ = PF
    b_l, b_r = 43.0, PL[1] - pfy0
    yl, yr, bot = (pfy0 + b_l) * A12, (pfy0 + b_r) * A12, (H + 40) * A12
    left = np.minimum(E.sd_box(X, Y, pfx0, yl, CX + 40, bot),
                      np.maximum(E.sd_ell(X, Y, (CX, yl), CX - pfx0, b_l * A12), X - (CX + 40)))
    right = np.minimum(E.sd_box(X, Y, CX - 40, yr, pfx1, bot),
                       np.maximum(np.maximum(E.sd_ell(X, Y, (CX, yr), PL[2] - CX, b_r * A12), (CX - 40) - X), Y - yr - 8))
    d_main = np.minimum(left, right)
    wl = [T(p) for p in ((pfx0 - 12, AY - 22), (125, AY + 2), (125, H + 30), (-12, H + 30))]
    wr = [(2 * CX - x, y) for x, y in wl]
    d_apron = np.minimum(E.sd_poly(X, Y, wl), E.sd_poly(X, Y, wr))
    d_main = np.maximum(d_main, -d_apron)
    d_in_ = np.minimum(d_main, E.sd_box(X, Y, PL[0], yr - 4, PL[2], PL[3] * A12))
    d_out = -d_in_
    # outside the rail: the drive's own frame, lighter than the floor, folded sheet with a flange
    nx = E.fbm(rng, 40, 4)
    g = np.random.default_rng(6).random((E.MH, 60)).astype(np.float32)
    brush = np.asarray(E.Image.fromarray(g).resize((E.MW, E.MH), E.Image.BICUBIC)) - 0.5
    g2 = np.random.default_rng(9).random((E.MH, 14)).astype(np.float32)
    brush = 0.45 * brush + 0.55 * (np.asarray(E.Image.fromarray(g2).resize((E.MW, E.MH), E.Image.BICUBIC)) - 0.5)
    ev = 0.44 + 0.17 * brush + 0.26 * (nx - 0.5) - 0.0005 * (X - 160)
    ext = E.R["hull"][np.clip(E.up(dith(mean2(ev.astype(np.float32)) * 6, 0.45)), 0, 6)]
    t.paint(FULL, aa(d_out), ext, cover=True)
    t.outside = mean2(d_out.astype(np.float32)) < -4.5
    t.paint(FULL, aa(np.abs(d_out + 7.0) - 0.5) * aa(d_out + 5.5), E.col("hull", 0))
    t.paint(FULL, aa(np.abs(d_out + 8.0) - 0.5) * aa(d_out + 5.5), E.col("hull", 5))
    lane_pl = E.sd_box(X, Y, PL[0], yr - 4, PL[2], PL[3] * A12)
    t.paint(FULL, aa(lane_pl) * 0.55, E.col("hull", 0))
    t.metal(FULL, np.maximum(d_out, -(d_out + 4.2)), ao=0.6)

    def capsule(a, b, rad, **kw):
        a, b = T(a), T(b)
        s_ = E.bwin([(a[0], a[1] / A12), (b[0], b[1] / A12)], rad + 5)
        t.metal(s_, E.sd_seg(X[s_], Y[s_], a, b) - rad, **kw)

    def post(p, rad=3.0):
        s_ = E.bwin([p], rad + 5)
        t.metal(s_, E.sd_circle(X[s_], Y[s_], T(p), rad), top=0.95, bevel=2.2)

    for side in (0, 1):
        og = E.orbit_guide(L, side)
        s_ = E.bwin(og, 8)
        t.metal(s_, E.sd_pline(X[s_], Y[s_], [T(p) for p in og]) - 2.0)
        post((og[0][0], og[0][1] - 1)), post((og[-1][0], og[-1][1] + 1))
        arc = E.foot_arc(L, side)
        s_ = E.bwin(arc, 6)
        t.metal(s_, E.sd_pline(X[s_], Y[s_], [T(p) for p in arc]) - 1.0, top=0.85, bevel=0.9, ao=0.45)
        post(arc[0], 2.0), post(arc[-1], 1.6)
        p0, p1, p2 = E.divider(L, side)
        s_ = E.bwin([p0, p1, p2], 8)
        t.metal(s_, E.sd_pline(X[s_], Y[s_], [T(p0), T(p1), T(p2)]) - 1.5)
        post(p0, 2.0)
    for i in range(4):
        capsule((93 + 38 * i, 33), (93 + 38 * i, 45), 6.0, top=0.42, bevel=2.4)
    capsule((294, 62), (294, 63), 2.0)
    faces = []
    for tri in (SL_L, SL_R):
        s_ = E.bwin(tri, 8)
        d = E.sd_poly(X[s_], Y[s_], [T(p) for p in tri]) - 2.0
        t.metal(s_, d, top=0.95, bevel=1.3)
        faces.append((s_, d, tri))
        for p in tri:
            post(p, 2.7)
    # stand-ups on the well's left shoulder, square to the disk
    stand = []
    for a in (217, 228, 239):
        q = math.radians(a)
        nxx, nyy = -math.cos(q), -math.sin(q)
        p = (dc[0] + 126 * math.cos(q), dc[1] + 126 * math.sin(q))
        tx, ty = -nyy, nxx
        s_ = E.bwin([(p[0], p[1] / A12)], 12)
        t.metal(s_, E.sd_seg(X[s_], Y[s_], (p[0] - 2.4 * nxx - 5 * tx, p[1] - 2.4 * nyy - 5 * ty),
                             (p[0] - 2.4 * nxx + 5 * tx, p[1] - 2.4 * nyy + 5 * ty)) - 1.7, top=0.5, bevel=1.2)
        stand.append(((p[0] + 1.3 * nxx - 5 * tx, p[1] + 1.3 * nyy - 5 * ty),
                      (p[0] + 1.3 * nxx + 5 * tx, p[1] + 1.3 * nyy + 5 * ty)))
    # the coils' steel flanges
    for c in COILS:
        s_ = E.bwin([c], COIL_R + 7)
        q = np.hypot(X[s_] - c[0], Y[s_] - c[1] * A12)
        t.metal(s_, np.abs(q - (COIL_R - 0.6)) - 1.0, top=0.9, bevel=1.0, ao=0.7)
    # the plunger's cap
    pcx = (PL[0] + PL[2]) / 2.0
    s_ = E.mwin(PL[0], PL[3] - 44, PL[2], PL[3] - 30)
    t.metal(s_, E.sd_box(X[s_], Y[s_], PL[0] + 3.5, (PL[3] - 40) * A12, PL[2] - 3.5, (PL[3] - 36) * A12) - 1.0,
            top=0.85, ao=0.4)
    t.flush_walls()

    for i, p in enumerate(SCREWS):
        screw(p, ang=0.3 + p[0] * 0.7)
        if i % 3 == 0:                                     # a dab of locking paint, half on the screw
            q = [(p[0] + 1.6, p[1] + 1), (p[0] + 5.4, p[1] + 3.2)]
            s_ = E.bwin(q, 4)
            t.paint(s_, aa(E.sd_seg(X[s_], Y[s_], T(q[0]), T(q[1])) - 1.2), E.col("red", 2))
            own(s_, aa(E.sd_seg(X[s_], Y[s_], T(q[0]), T(q[1])) - 1.2))
    for p in ((21, 13), (306, 14)):
        screw(p, 6.0, ang=0.5)

    # ------------------------------------------------- 9. over the metal --
    for s_, d, tri in faces:                                # the slings' plastics: copper, a little gear
        a = aa(d + 2.6)
        gx, gy = E.sling_star(tri)
        q = np.hypot(X[s_] - gx, Y[s_] - gy)
        t.paint(s_, a, rc("copper", 0.50 - 0.022 * q), cover=True)
        t.wall[s_] *= 1 - a
        t.paint(s_, aa(np.abs(d + 2.6) - 0.45) * (d < -1.5), E.col("copper", 0))
        t.paint(s_, a * aa(np.abs(d + 4.4) - 0.35), E.col("copper", 4))
    # coils: windings seen from above, a steel core in the middle
    for c in COILS:
        s_ = E.bwin([c], COIL_R + 2)
        q = np.hypot(X[s_] - c[0], Y[s_] - c[1] * A12)
        a_ = np.arctan2(Y[s_] - c[1] * A12, X[s_] - c[0])
        t.paint(s_, aa(q - COIL_R + 1.6), E.col("copper", 0) * 0.4 + E.col("copper", 1) * 0.6, cover=True)
        t.paint(s_, aa(q - 5.2), (0, 0, 0))
        t.paint(s_, aa(q - 4.4), rc("wall", 0.66 + 0.30 * np.cos(a_ + 2.25) * smooth(0, 4, q)))
        t.paint(s_, aa(np.maximum(np.abs(X[s_] - c[0] + (Y[s_] - c[1] * A12) * 0.6) - 0.7, q - 3.0)), E.col("wall", 0))
        own(s_, aa(q - COIL_R))
    # the carriage: two polished rails, a cast body, an arm, the head
    hx = 205.0                                              # the head's centre, over the third track in
    ry = [T((0, 293.2))[1], T((0, 306.8))[1]]
    csl = E.mwin(180, 280, 272, 330)
    Xc, Yc = X[csl], Y[csl]
    cy = dc[1]
    d_rail = np.minimum(E.sd_seg(Xc, Yc, (212, ry[0]), (263, ry[0])), E.sd_seg(Xc, Yc, (212, ry[1]), (263, ry[1]))) - 1.8
    d_blk = E.sd_box(Xc, Yc, 258, cy - 13, 265, cy + 13) - 1.5
    d_body = E.sd_box(Xc, Yc, 226, cy - 12, 246, cy + 12) - 2.0
    arm = [(226, cy - 10), (213, cy - 5.5), (213, cy + 5.5), (226, cy + 10)]
    d_arm = E.sd_poly(Xc, Yc, arm) - 0.6
    d_head = E.sd_box(Xc, Yc, hx - 7, cy - 7, hx + 7, cy + 7) - 1.6
    d_all = np.minimum(np.minimum(np.minimum(d_rail, d_blk), np.minimum(d_body, d_arm)), d_head)
    shadow(csl, d_all, 5, 7, 0.72, 3.0)
    t.paint(csl, aa(d_all - 0.9), (0, 0, 0.01), cover=True)
    for y_ in ry:                                           # polished: a hard bright line, a dark one, bounce light
        k = (Yc - y_) / 1.8
        s1 = E.sd_seg(Xc, Yc, (212, y_), (263, y_)) - 1.8
        t.paint(csl, aa(s1), rc("wall", np.where(k < -0.35, 0.72, np.where(k < 0.1, 1.0, 0.30 - 0.1 * k))), cover=True)

    def slab(d, ramp, base, bev=1.6):
        gy_, gx_ = np.gradient(d, E.DY, E.DX)
        lit_ = -(gx_ * 0.55 + gy_ * 0.83)
        kk = smooth(0, bev, -d)
        t.paint(csl, aa(d), rc(ramp, base * kk + (base + 0.38 * lit_) * (1 - kk)), cover=True)
    slab(d_blk, "hull", 0.66)
    slab(d_arm, "hull", 0.74)
    slab(d_body, "hull", 0.80)
    slab(E.sd_box(Xc, Yc, 230, cy - 7, 242, cy + 7) - 1.0, "hull", 0.34)
    t.paint(csl, aa(np.abs(np.mod(Xc, 3.0) - 1.5) - 0.4) * aa(E.sd_box(Xc, Yc, 231, cy - 6, 241, cy + 6)), E.col("hull", 4))
    slab(d_head, "cream", 0.80)                            # the ferrite in its ceramic
    t.paint(csl, aa(E.sd_box(Xc, Yc, hx - 4.5, cy - 4.5, hx + 4.5, cy + 4.5)), E.col("cream", 1))
    t.paint(csl, aa(E.sd_box(Xc, Yc, hx - 3.4, cy - 3.4, hx + 3.4, cy + 3.4)), E.col("rubber", 0))
    for p in ((228.5, 291), (243.5, 291), (228.5, 309), (243.5, 309)):
        t.stamp(int(p[0]), int(p[1]), np.ones((2, 2), bool), E.col("wall", 4))
        t.stamp(int(p[0]) + 1, int(p[1]) + 1, np.ones((1, 1), bool), E.col("wall", 0))
    # its flex: amber film with copper lines, from the body up round the rim to the board
    fx = spline([(236, 290), (238, 276), (252, 262), (263, 246), (259, 226), (242, 213), (224, 203)], 12)
    fxl = [tuple(p) for p in fx]
    s_ = E.bwin([(p[0], p[1] / A12) for p in fxl], 12)
    d, arc_ = E.pline_st(X[s_], Y[s_], fxl)
    shadow(s_, d - 5.0, 5, 7, 0.65, 3.0)
    t.paint(s_, aa(d - 5.7), (0, 0, 0.01), cover=True)
    t.paint(s_, aa(d - 4.9), rc("copper", 0.34 + 0.22 * np.sin(arc_ / 14.0 + 1.2)), cover=True)
    t.paint(s_, aa(np.abs(d - 4.3) - 0.5), rc("copper", 0.70))
    for q in (0.0, 2.4):
        t.paint(s_, aa(np.abs(d - q) - 0.45), rc("copper", 0.12))
    s_ = E.mwin(214, 195, 232, 211)                         # its connector on the board
    d = E.sd_box(X[s_], Y[s_], 218, 198.5 * A12, 227, 207.5 * A12) - 1.0
    t.paint(s_, aa(d - 0.8), (0, 0, 0), cover=True)
    t.paint(s_, aa(d), rc("cream", 0.70 - 0.02 * (Y[s_] - 200 * A12)), cover=True)
    for k in range(4):
        t.stamp(219 + 2 * k, 201, np.ones((4, 1), bool), E.col("brass", 1))

    # the way out: a wire from the carriage's end block down to the right inlane
    t.wire = [tuple(p) for p in spline([(259, 316), (259, 342), (255, 370), (254, 402), (257, 434), (258, 462)], 10)]
    s_ = E.bwin([(p[0], p[1] / A12) for p in t.wire], 14)
    d, arc_ = E.pline_st(X[s_], Y[s_], t.wire)
    rails = np.abs(d - 5.0) - 0.75
    endc = np.minimum(Y[s_] - 316 * A12, 464 * A12 - Y[s_])
    rails = np.maximum(rails, -endc)
    hoop = np.maximum(np.maximum(np.abs(np.mod(arc_ + 6, 26.0) - 2.0) - 0.7, d - 5.4), -endc)
    both = np.minimum(rails, hoop)
    sh = np.clip(0.5 - both / 1.5, 0, 1)
    t.paint(s_, np.roll(np.roll(sh, 7, 0), 5, 1) * 0.5, (0, 0, 0.015))
    t.paint(s_, aa(both - 0.8) * 0.85, (0, 0, 0.02))
    t.paint(s_, aa(hoop), E.col("wall", 2), cover=True)
    t.paint(s_, aa(rails), E.col("wall", 4), cover=True)

    # displays' frames: 1 is a socket on the board, 2 a window cut in the paper
    for i, (x0, y0) in enumerate((D1, D2)):
        x1, y1 = x0 + 128, y0 + 48
        s_ = E.mwin(x0 - 6, y0 - 6, x1 + 7, y1 + 7)
        d = E.sd_box(X[s_], Y[s_], x0 - 2, (y0 - 1.6) * A12, x1 + 2, (y1 + 1.6) * A12) - 1.6
        gy_, gx_ = np.gradient(d, E.DY, E.DX)
        lt = -(gx_ * 0.55 + gy_ * 0.83)
        shadow(s_, d, 2, 3, 0.6)
        t.paint(s_, aa(d - 0.9), (0, 0, 0.02))
        ramp = "wall" if i == 0 else "rubber"
        t.paint(s_, aa(d), rc(ramp, (0.36 if i == 0 else 0.55) + 0.4 * lt), cover=True)
        t.paint(s_, aa(E.sd_box(X[s_], Y[s_], x0 - 1, (y0 - 1) * A12, x1 + 1, (y1 + 1) * A12)), (0, 0, 0), cover=True)
        own(s_, aa(d - 0.9))
    # plunger rod and spring
    rod = E.mwin(pcx - 1, PL[3] - 36, pcx + 1, PL[3])
    t.paint(rod, np.ones(t.rgb[rod].shape[:2], np.float32), E.col("brass", 2))
    for j in range(PL[3] - 34, PL[3] - 1, 3):
        t.stamp(int(pcx) - 5, j, np.ones((1, 10), bool), E.col("wall", 3))
        t.stamp(int(pcx) - 5, j + 1, np.ones((1, 10), bool), E.col("wall", 0))
    ga = E.gate_arc(L)
    s_ = E.bwin(ga, 5)
    d = E.sd_pline(X[s_], Y[s_], [T(p) for p in ga]) - 0.6
    t.paint(s_, aa(d - 0.7) * 0.8, (0, 0, 0.02))
    t.paint(s_, aa(d), E.col("brass", 3), cover=True)
    # the drain
    ds = E.mwin(125, AY - 4, 175, H)
    t.paint(ds, smooth(AY - 4, AY + 12, Y[ds] / A12), (0, 0, 0))
    for k in range(9):                                     # louvres pressed in the front panel
        for x in (20 + 5 * k, 278 - 5 * k):
            s_ = E.mwin(x - 2, 572, x + 5, 588)
            d = E.sd_box(X[s_], Y[s_], x + 1, 577 * A12, x + 1.4, 583 * A12) - 0.9
            t.paint(s_, aa(d - 0.8) * (X[s_] > x + 1.2), E.col("hull", 5))
            t.paint(s_, aa(d), E.col("hull", 0))
    for j in range(76, 552, 5):                            # a rule engraved up the plunger lane: 360 K of it
        big_ = (j - 76) % 25 == 0
        t.stamp(298, j, np.ones((1, 4 if big_ else 2), bool), E.col("hull", 3 if big_ else 2))
        t.stamp(316 - (4 if big_ else 2), j, np.ones((1, 4 if big_ else 2), bool), E.col("hull", 3 if big_ else 2))
    # the apron's plates
    for x, s in ((15, "FLOPPY FLIPPER"), (0, "SIDE B - 360K")):
        m = E.text_mask(s)
        x = x if x else 300 - 15 - m.shape[1]
        t.stamp(x - 4, H - 13, np.ones((11, m.shape[1] + 8), bool), E.col("hull", 0))
        t.stamp(x - 3, H - 12, np.ones((9, m.shape[1] + 6), bool), E.col("rubber", 1))
        t.stamp(x, H - 10, m, E.col("wall", 4))
    for p in ((86, 594), (214, 594)):
        screw(p, 3.4, ang=1.1)

    own(FULL, np.maximum(aa(d_out), 0))

    # ================================================================ labels ==
    free = t.cover_w() < 0.35
    lab = t.lab
    rw = np.hypot(XW - dc[0], YW - dc[1])
    tw = np.arctan2(YW - dc[1], XW - dc[0])
    B4 = np.tile(E.BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]
    B8 = np.tile(E.BAYER8, (H // 8 + 1, W // 8 + 1))[:H, :W]

    # -- the disk
    DISK = t.run("disk", 40, disk_spin(DATA_A), 70)
    trk = np.floor((rw - RT) / TW).astype(int)             # 0 inner .. 4 outer
    on = (trk >= 0) & (trk < 5) & free
    fr = np.mod(rw - RT, TW)
    pos = tw / (2 * math.pi) * 8 + SKEW * trk
    cell = np.floor(pos + 0.5 + (B8 - 0.5) * 0.70).astype(int) % 8
    groove = (fr < 0.9) | (fr > TW - 0.8)
    fine = (np.abs(fr - 4.9) < 0.6) | (np.abs(fr - 9.3) < 0.6)
    chk = (np.arange(W)[None] + np.arange(H)[:, None]) % 2 == 0
    m = on & ~groove & ~(fine & chk)
    lab[m] = (DISK + np.clip(trk, 0, 4) * 8 + cell)[m]
    # gloss: it stays still while the data goes round, which is what makes it glass-smooth
    def wedge(a0, wid):
        q = np.abs(np.mod(tw - a0 + math.pi, 2 * math.pi) - math.pi)
        return np.exp(-(q / wid) ** 2)
    gloss = 0.95 * wedge(-2.18, 0.15) + 0.50 * wedge(-2.56, 0.06) + 0.62 * wedge(0.96, 0.14) + 0.36 * wedge(0.62, 0.05)
    gloss *= (rw > RH + 1) & (rw < RD - 1.5) & free
    gm = (gloss * 0.62 > B4) & (rw > RT - 1)
    lab[gm] = 0
    lvl = np.clip(3.2 + 3.6 * gloss + 0.6 * np.cos(rw * 2 * math.pi / 3.5), 0, 7)
    gcol = E.R["disk"][np.clip(dith(lvl), 0, 7)]
    small = (gm & (gloss > 0.02))
    big = E.up(small)
    t.rgb[big] = E.up(gcol)[big]

    # -- hub: a spiral of machined light, and eight index marks round the ring
    HUB = t.run("hub", 8, K.rotate(HUB_A), 70)
    q = 2 * tw / (2 * math.pi) + (rw - 10) / 13.0
    m = (rw > HOLE_R + 1.9) & (rw < 20.0) & free
    lab[m] = (HUB + np.floor(q * 8).astype(int) % 8)[m]
    for k in range(8):
        a = 2 * math.pi * k / 8
        c = (dc[0] + 28.6 * math.cos(a), dc[1] + 28.6 * math.sin(a))
        m = np.hypot(XW - c[0], YW - c[1]) < 2.0
        lab[m] = HUB + k
        ring = np.hypot(X - c[0], Y - c[1])
        t.paint(FULL, aa(np.abs(ring - 2.5) - 0.5), E.col("cream", 0))

    # -- flywheel teeth and the belt: one run, one speed at the rim
    BELT = t.run("belt", 8, K.rotate(BELT_A), 60)
    fw = E.wwin(214, 78, 270, 206)
    Xw, Yw = XW[fw], YW[fw]
    qf, qp = np.hypot(Xw - fc[0], Yw - fc[1]), np.hypot(Xw - pc[0], Yw - pc[1])
    af = np.arctan2(Yw - fc[1], Xw - fc[0])
    m = (qf > FLY_R - 4.4) & (qf < FLY_R - 0.2)
    lab[fw][m] = (BELT + np.floor(af / (2 * math.pi) * 12 * 8).astype(int) % 8)[m]
    # five spokes' worth of light on the wheel's face, on the hub's run
    m = (qf > 7.2) & (qf < 14.0)
    lab[fw][m] = (HUB + np.floor(af / (2 * math.pi) * 3 * 8 + qf * 0.18).astype(int) % 8)[m]
    # belt: arc length round the loop
    loop = []
    a_a, a_b = math.atan2(n_a[1], n_a[0]), math.atan2(n_b[1], n_b[0])
    sweep = (2 * math.pi - (np.mod(a_a - a_b, 2 * math.pi)))
    for k in range(41):
        a = a_a + sweep * k / 40
        loop.append((fc[0] + Rf * math.cos(a), fc[1] + Rf * math.sin(a)))
    s2 = 2 * math.pi - sweep
    for k in range(21):
        a = a_b + s2 * k / 20
        loop.append((pc[0] + Rp * math.cos(a), pc[1] + Rp * math.sin(a)))
    loop.append(loop[0])
    d, arc_ = E.pline_st(Xw, Yw, loop)
    m = d < 0.95
    lab[fw][m] = (BELT + np.floor(arc_ / (2 * math.pi * Rf / 12) * 8).astype(int) % 8)[m]

    # -- coils
    COIL = t.run("coils", 12, coil_frames(), 70)
    for i, c in enumerate(COILS):
        s_ = E.bwin([c], COIL_R + 2, "w")
        q = np.hypot(XW[s_] - c[0], YW[s_] - c[1] * A12)
        a_ = np.arctan2(YW[s_] - c[1] * A12, XW[s_] - c[0])
        k = np.clip(np.floor((q - 5.2) / 1.85), 0, 3).astype(int)
        m = (q > 5.4) & (q < COIL_R - 1.7)
        shine = np.clip(np.cos(a_ + 2.25), -0.72, 1) ** 8
        wire_ = np.mod(q, 1.85) < 0.55
        m &= ~(wire_ & (q > 6.0))
        m2 = m & (shine * 0.9 > bayer(s_))
        lab[s_][m] = (COIL + 4 * i + k)[m]
        lab[s_][m2 & (k % 2 == 1)] = 0
        t.stamp(s_[1].start, s_[0].start, m2 & (k % 2 == 1), E.col("copper", 5))

    # -- the head: a glow on the disk, its lamp, sparks in four steps outward
    HEAD = t.run("head", 8, head_frames(), 80)
    s_ = E.wwin(180, 276, 236, 324)
    Xh, Yh = XW[s_] - hx, YW[s_] - cy
    q = np.hypot(Xh, Yh)
    fh = free[s_] & (rw[s_] > RT) & (lab[s_] > 0)
    for k, (r0, dens) in enumerate(((13.0, 0.62), (19.0, 0.36), (26.0, 0.17))):
        r1 = (0, 13.0, 19.0)[k]
        m = fh & (q >= r1) & (q < r0) & (bayer(s_) < dens)
        lab[s_][m] = HEAD + k
    core = np.maximum(np.abs(Xh), np.abs(Yh)) < 2.6
    lab[s_][core] = HEAD + 3
    srng = np.random.default_rng(4)
    for k in range(17):
        a = srng.uniform(0.55, 2 * math.pi - 0.55)
        for j in range(4):
            q_ = 11.5 + 4.6 * j + srng.uniform(-1.2, 1.2)
            x, y = int(hx + q_ * math.cos(a)), int((cy + q_ * math.sin(a)) / A12)
            if free[y, x] and rw[y, x] > RT:
                lab[y, x] = HEAD + 4 + j
                if j < 2 and free[y, x + 1]:
                    lab[y, x + 1] = HEAD + 4 + j

    # -- the scar: a hairline across the grooves from rim to hub, dark until the crash
    SCAR = t.run("scar", 6, [[(26, 15, 12)] * 6], 200, "event")
    for k in range(700):
        f = k / 699.0
        rad = RD - 5 - f * (RD - RH - 8)
        a = 0.62 + f * 5.1
        x, y = int(dc[0] + rad * math.cos(a)), int((dc[1] + rad * math.sin(a)) / A12)
        if free[y, x] and lab[y, x] and (lab[y, x] < HEAD or lab[y, x] >= HEAD + 8):
            lab[y, x] = SCAR + min(5, int(f * 6))

    # -- traces
    TRC = t.run("traces", 8, K.rotate(TRACE_A), 90)
    off = 0
    for i, pts in enumerate(t.traces):
        s_ = E.bwin(pts, 4, "w")
        d, arc_ = E.pline_st(XW[s_], YW[s_], [T(p) for p in pts])
        m = (d < 0.62) & bw[s_] & free[s_] & (arc_ > 2.5) & (arc_ < arc_.max() - 2.5)
        lab[s_][m] = (TRC + (np.floor(arc_ / 4.0).astype(int) + 3 * i) % 8)[m]
        off += 1
    # and along the flex, both lines
    d, arc_ = E.pline_st(XW, YW, fxl)
    m = (np.abs(d - 2.4) < 0.75) & (arc_ > 6) & (arc_ < arc_.max() - 9)
    lab[m] = (TRC + np.floor(arc_ / 5.0).astype(int) % 8)[m]

    # -- the drop targets: a face and a letter each
    ons, offs = [], []
    for i in range(8):
        ons += [(255, 226, 120), (66, 34, 4)]
        offs += [(22, 26, 34), (52, 62, 76)]
    st0 = [1, 1, 1, 0, 1, 1, 0, 1]
    DROP = t.run("format c:", 16, drop_frames(st0, ons, offs), 260, "lamp")
    bank = E.wwin(32, 252, 43, 348)
    t.stamp(32, 253, np.ones((94, 10), bool), E.col("rubber", 0), cover=True)
    t.stamp(42, 253, np.ones((94, 1), bool), E.col("hull", 4))
    t.stamp(32, 253, np.ones((1, 11), bool), E.col("hull", 4))
    lab[bank] = 0
    floor_ok[bank] = False
    for i, (x, y) in enumerate(BANK):
        lab[y:y + 10, x:x + 8] = DROP + 2 * i
        g = E.scale_mask(E.text_mask(":"), 2, 1) if i == 7 else E.text_mask("FORMATC"[i], E.F5)
        if i == 7:
            lab[y + 2:y + 4, x + 3:x + 5] = DROP + 15
            lab[y + 6:y + 8, x + 3:x + 5] = DROP + 15
        else:
            v_ = lab[y + 1:y + 8, x + 1:x + 1 + g.shape[1]]
            v_[g] = DROP + 2 * i + 1

    # -- lamps: one colour each, a lens in a steel seat
    def seat(sl_, d, idx, word=None):
        gy_, gx_ = np.gradient(d.astype(np.float32), A12, 1.0)
        ul = (gx_ * 0.55 + gy_ * 0.83) < 0
        f_ = free[sl_]
        t.stamp(sl_[1].start, sl_[0].start, (d >= 0) & (d < 1.2) & f_, (0, 0, 0.02))
        t.stamp(sl_[1].start, sl_[0].start, (d >= 1.2) & (d < 2.4) & f_ & ul, E.col("hull", 0))
        t.stamp(sl_[1].start, sl_[0].start, (d >= 1.2) & (d < 2.4) & f_ & ~ul, E.col("wall", 2))
        core = (d < 0) & f_
        lab[sl_][(d < 2.4) & f_] = 0
        lab[sl_][core] = idx
        floor_ok[sl_] &= ~((d < 2.4) & f_)
        if word:
            tm = E.text_mask(word)
            x, y = int(round((sl_[1].start + sl_[1].stop) / 2 - tm.shape[1] / 2)), int((sl_[0].start + sl_[0].stop) / 2 - 2.5)
            t.stamp(x, y, tm, (0.02, 0.02, 0.03))
            v_ = lab[y:y + 5, x:x + tm.shape[1]]
            v_[tm] = 0

    def disc_l(p, rad, idx):
        s_ = E.bwin([p], rad + 4, "w")
        seat(s_, np.hypot(XW[s_] - p[0], YW[s_] - p[1] * A12) - rad, idx)

    def box_l(p, hw, hh, idx, word=None, rad=1.6):
        s_ = E.wwin(p[0] - hw - 3, p[1] - hh - 3, p[0] + hw + 3, p[1] + hh + 3)
        seat(s_, E.sd_box(XW[s_], YW[s_], p[0] - hw + rad, (p[1] - hh) * A12 + rad, p[0] + hw - rad,
                          (p[1] + hh) * A12 - rad) - rad, idx, word)

    def arrow_l(p, u, ln_, wd, idx):
        c = T(p)
        n_ = math.hypot(*u)
        a, b = u[0] / n_, u[1] / n_
        pts = [(c[0] + a * ln_ / 2, c[1] + b * ln_ / 2), (c[0] - a * ln_ / 2 - b * wd / 2, c[1] - b * ln_ / 2 + a * wd / 2),
               (c[0] - a * ln_ / 6, c[1] - b * ln_ / 6), (c[0] - a * ln_ / 2 + b * wd / 2, c[1] - b * ln_ / 2 - a * wd / 2)]
        s_ = E.bwin([p], max(ln_, wd) / 2 + 4, "w")
        seat(s_, E.sd_poly(XW[s_], YW[s_], pts), idx)

    AM, RDL, CY, GR, WH = (255, 184, 60), (255, 70, 52), (112, 226, 255), (120, 255, 150), (240, 246, 255)
    LN = t.lamprun("a: b: c:", 3, CY, pattern=[[1, 0, 0], [0.3, 1, 0], [0, 0.3, 1], [0.0, 0, 0.3]], ms=240)
    for i, (x, y) in enumerate(LANES):
        box_l((x, y), 6, 6, LN + i, "ABC"[i] + ":", 2.0)
    ST = t.lamprun("stand-ups", 3, GR, pattern=[[1, 0.1, 0.1], [0.1, 1, 0.1], [0.1, 0.1, 1], [0.1, 1, 0.1]], ms=300)
    for i, (a, b) in enumerate(stand):
        s_ = E.bwin([(a[0], a[1] / A12), (b[0], b[1] / A12)], 4, "w")
        m = E.sd_seg(XW[s_], YW[s_], a, b) < 1.6
        lab[s_][m] = ST + i
    AR = t.lamprun("arrows", 6, [CY, CY, AM, AM, RDL, GR], ms=170,
                   pattern=[[1, 0, 0.2, 1, 1, 0], [0.5, 0, 1, 0.2, 1, 0], [1, 0, 0.2, 1, 0, 1], [0.5, 1, 1, 0.2, 0, 1],
                            [0, 0.5, 0.2, 1, 1, 0], [0, 1, 1, 0.2, 0, 1]])
    for i in (0, 1):
        p, u = E.orbit_mouth(L, i, 12.0)
        p = ((62, 424), (238, 424))[i]
        arrow_l(p, u, 13, 12, AR + i)
    for i, a in enumerate((120, 60)):
        q = math.radians(a)
        arrow_l((dc[0] + 127 * math.cos(q), (dc[1] + 129 * math.sin(q)) / A12), (-math.cos(q), -math.sin(q)), 13, 12,
                AR + 2 + i)
    disc_l((216, 62), 3.6, AR + 4), disc_l((246, 66), 3.6, AR + 5)
    for x, y, s in ((216, 68, "WR"), (246, 72, "RD")):
        m = E.text_mask(s)
        t.stamp(x - 3, y, m, E.col("wall", 3))
        floor_ok[y:y + 5, x - 3:x + 4] &= ~m
    LAD = t.lamprun("ladder", 5, AM, pattern=[[1, 1, 0.0, 0, 0], [1, 1, 0.6, 0, 0], [1, 1, 1, 0, 0], [1, 1, 0.6, 0, 0]],
                    ms=200)
    for i in range(5):
        box_l((CX - 40 + 20 * i, 510), 7, 4.5, LAD + i, "%dX" % (i + 2))
    LOW = t.lamprun("lower lamps", 6, [CY, CY, RDL, RDL, GR, AM], ms=320,
                    pattern=[[1, 0, 0, 1, 1, 1], [1, 0, 0, 0.2, 0.5, 1], [0, 1, 1, 0, 1, 0.4], [0, 1, 0.2, 0, 0.5, 1]])
    disc_l((42, 490), 4.4, LOW), disc_l((258, 490), 4.4, LOW + 1)
    disc_l((18, 500), 4.2, LOW + 2), disc_l((282, 500), 4.2, LOW + 3)
    # the write-protect tab: a silver sticker over a notch, and it is the kickback
    t.stamp(11, 474, np.ones((14, 14), bool), E.col("wall", 3))
    t.stamp(12, 475, np.ones((12, 12), bool), E.col("wall", 2))
    floor_ok[474:488, 11:25] = False
    box_l((18, 481), 4, 3.6, LOW + 4)
    disc_l((CX, 585), 5.0, LOW + 5)
    IDX = t.lamprun("index lamp", 1, (255, 60, 44), off=(60, 8, 10), pattern=[[1], [0.5], [0.15], [0], [0], [0], [0], [0]],
                    ms=70)
    disc_l(EYE, 4.2, IDX)

    # -- the little status lights
    LEDS = t.run("status", 6, status_frames(), 150, "lamp")
    for k, (x, y) in enumerate(((74, 196), (78, 196), (82, 196), (64, 199), (40, 152), (40, 156))):
        lab[y:y + 2, x:x + 2] = LEDS + k
    for k, (x, y) in enumerate(((30, 568), (36, 569), (264, 568), (270, 567), (86, 584), (212, 584))):
        if lab[y, x] == 0:
            lab[y:y + 2, x:x + 3] = LEDS + k

    # -- running lights in the guides
    CH = t.run("chase", 8, K.rotate(CHASE_A), 85)

    def dot(x, y, c, n=2):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W - n and 0 <= y < H - n and free[y:y + n, x:x + n].all() and (lab[y:y + n, x:x + n] == 0).all() \
                and floor_ok[y:y + n, x:x + n].all():
            lab[y:y + n, x:x + n] = c
            floor_ok[y:y + n, x:x + n] = False
            return True
        return False
    for side in (0, 1):
        sg = 1 if side == 0 else -1
        pts = E.divider(L, side)
        i_ = 0
        for a_, b_ in zip(pts[:-1], pts[1:]):
            l_ = math.hypot(b_[0] - a_[0], (b_[1] - a_[1]) * A12)
            for k in range(int(l_ // 6) + 1):
                f = k * 6 / l_
                if dot(a_[0] + (b_[0] - a_[0]) * f + sg * 5, a_[1] + (b_[1] - a_[1]) * f - 3, CH + i_ % 8):
                    i_ += 1
        for k in range(22):                                # along the apron, toward the drain
            x_ = 10 + k * 6
            y_ = AY - 22 + (x_ + 4) * 24.0 / 129 - 5
            dot(x_ if sg > 0 else 298 - x_, y_, CH + k % 8)
        o = L["orbits"][side]
        chev = np.array([[c == "1" for c in r_] for r_ in ("000010000", "000111000", "001101100", "011000110", "110000011")])
        for i, y in enumerate(range(o[3] - 14, o[1] + 4, -11)):
            x_ = (o[0] + o[2]) // 2 - 4
            lab[y:y + 5, x_:x_ + 9][chev] = CH + i % 8
            floor_ok[y:y + 5, x_:x_ + 9][chev] = False
    for sg in (-1, 1):                                     # over the arch, both ways to the top
        a_, b_ = (CX - 8 - 6, 38.0) if sg < 0 else (PL[2] - CX - 6, b_r - 5.0)
        yc = 4 + (b_l if sg < 0 else b_r)
        for i in range(30):
            q = math.radians(4 + i * (5.2 if sg < 0 else 4.4))
            if q > math.radians(86):
                break
            dot(CX + sg * a_ * math.cos(q), yc - b_ * math.sin(q), CH + i % 8)
    for k in range(48):
        dot(pcx - 1, PL[3] - 46 - k * 10, CH + k % 8)
    d, arc_ = E.pline_st(XW, YW, t.wire)                   # beads down the wire
    m = (d < 1.2) & (np.mod(arc_, 7.0) < 2.7) & (arc_ > 3) & (arc_ < arc_.max() - 3) & (YW > 317 * A12) & (YW < 462 * A12)
    lab[m] = (CH + np.floor(arc_ / 7.0).astype(int) % 8)[m]
    floor_ok[(d < 1.9) & m] = False
    for tri in (SL_L, SL_R):                               # the slings' plastics: triangles that close on the middle
        s_ = E.bwin(tri, 1, "w")
        d = -E.sd_poly(XW[s_], YW[s_], [T(p) for p in tri])
        m = (d > 3.6) & (np.mod(d - 3.6, 1.9) < 1.15)
        lab[s_][m] = (CH + np.floor((d - 3.6) / 1.9).astype(int) * 2 % 8)[m]

    # ------------------------------------------------- 10. flippers, displays --
    for a, b in FLIP:
        K.sprite_flipper(t, a, b)
    # flippers, rails and wire are the walls' metal, not the casting's
    d = E.sd_pline(XW, YW, t.wire) - 6.0
    for y_ in ry:
        d = np.minimum(d, E.sd_seg(XW, YW, (212, y_), (263, y_)) - 2.2)
    for a, b in FLIP:
        d = np.minimum(d, E.sd_seg(XW, YW, T(a), T(b)) - 6.0)
    t.steel = d < 0
    d1, d2 = led_frames()
    t.display(D1[0], D1[1], d1, 160)
    t.display(D2[0], D2[1], d2, 220)

    # ------------------------------------------------- 11. the floor's two pictures --
    HID = t.run("two sides", 16, [HID_A], 400, "event")
    small = E.reduce2(t.rgb)
    lum = E.oklab(small.reshape(-1, 3))[:, 0].reshape(H, W)
    a_val = np.interp(lum, ln, [0, 1, 2, 3])
    # the words on the plate change with the side
    tx, ty = 114, 520
    big_a, big_b = [E.scale_mask(E.text_mask(s, E.F5), 2, 2) for s in ("SIDE A", "SIDE B")]
    hm, wm = big_a.shape
    A_ = np.clip(dith(a_val, 0.55), 0, 3)
    z = A_[ty:ty + hm + 1, tx:tx + wm + 1]
    z[1:, 1:][big_a] = 0
    z[:-1, :-1][big_a] = 3
    gv = growth()
    B_ = np.clip(dith(gv, 0.75), 0, 3)
    B_[(gv > 0) & (B_ == 0)] = 1
    hal = np.zeros_like(B_, bool)
    for dy in range(-3, 5):
        for dx in range(-3, 5):
            hal[ty + dy:ty + dy + hm, tx + dx:tx + dx + wm] |= big_b
    B_[hal] = 0
    z = B_[ty:ty + hm + 1, tx:tx + wm + 1]
    z[1:, 1:][big_b] = 1
    z[:-1, :-1][big_b] = 3
    m = floor_ok & (t.cover_w() < 0.30) & (lab == 0)
    t.floor_mask = m
    lab[m] = (HID + 4 * A_ + B_)[m]

    scenes(t)
    for n_, y in (("MOTOR", 0), ("DISK", 190), ("LOWER", 300), ("FLIPPERS", 400)):
        t.view(n_, y)
    t.ball(ball_path())
    return t


# ==================================================================== palette programs ==
SKEW = 0.42                             # each track's sectors start a little later than the one inside it
SUB = 6                                 # blended steps a cell
BLANK, W1, W2, W3, BAD, INF = 0, 1, 2, 3, 4, 5
STATE = {BLANK: (34, 20, 15), W1: (18, 82, 104), W2: (38, 124, 138), W3: (18, 54, 88), BAD: (226, 134, 30),
         INF: (124, 232, 44)}
DATA_A = [[0, 0, 0, 0, 3, 0, 0, 0],     # inner track first
          [0, 0, 1, 0, 0, 0, 0, 3],
          [0, 2, 0, 0, 1, 0, 4, 0],
          [2, 1, 0, 3, 0, 0, 1, 2],
          [1, 2, 3, 2, 1, 2, 0, 0]]


def turn(cols, p):
    """40 place colours from 5x8 data colours turned p cells round (p may be a fraction)."""
    out = []
    f0 = math.floor(p)
    f = p - f0
    f0, f = (f0 + 1, f - 1) if f > 0.5 else (f0, f)        # -0.5 .. 0.5
    # three cells share each colour (a quadratic spline): a sector is nearly as soft standing on its
    # place as halfway between two, so it glides, where a plain crossfade beats
    w = (0.5 * (0.5 - f) ** 2, 0.75 - f * f, 0.5 * (0.5 + f) ** 2)
    for tr in range(5):
        for k in range(8):
            c = [cols[tr][(k - f0 + d) % 8] for d in (1, 0, -1)]
            out.append(tuple(sum(w[i] * c[i][j] for i in range(3)) for j in range(3)))
    return out


def tone(s, tr, k, pul=0.0):
    c = STATE[s]
    if s == INF:
        return K.lerp((58, 128, 16), (206, 255, 104), pul)
    return tuple(v * (0.88 + 0.10 * ((k * 5 + tr * 3) % 3)) for v in c)


def disk_spin(data, frames=8 * SUB, sign=1, pul=None):
    out = []
    for f in range(frames):
        q = 0.5 + 0.5 * math.sin(2 * math.pi * f / 12)
        cols = [[tone(data[tr][k], tr, k, q) for k in range(8)] for tr in range(5)]
        out.append(turn(cols, sign * f / SUB))
    return out


def wave8(stops, power=1.0):
    return [K.grad(stops, (0.5 + 0.5 * math.cos(2 * math.pi * k / 8)) ** power) for k in range(8)]


HUB_A = wave8([(24, 30, 38), (84, 100, 118), (176, 194, 208), (244, 250, 255)], 1.4)
BELT_A = wave8([(16, 16, 20), (44, 46, 54), (104, 112, 124), (200, 210, 220)], 1.5)
TRACE_A = K.pulse(8, [(14, 66, 62), (24, 120, 104), (110, 230, 180), (236, 255, 236)], 0.6)
CHASE_A = K.pulse(8, [(30, 18, 12), (110, 52, 16), (240, 140, 40), (255, 238, 190)], 0.7)
HID_A = [c for c in RAMPS[1][1][:4] for _ in range(4)]


def coil_frames(stops=((70, 28, 12), (150, 72, 28), (236, 142, 66), (255, 246, 214))):
    """Three coils in turn, twelve steps a coil round; the current climbs in and rings outward."""
    out = []
    for f in range(24):
        fr = []
        for i in range(3):
            for k in range(4):
                ph = ((f / 24.0) - i / 3.0 - k * 0.030) % 1.0
                b = math.exp(-((min(ph, 1 - ph)) / 0.10) ** 2) if ph < 0.5 else math.exp(-((1 - ph) / 0.05) ** 2)
                fr.append(K.grad(stops, 0.18 + 0.06 * (k % 2) + 0.80 * b))
        out.append(fr)
    return out


def head_frames(glow=(90, 170, 200), hot=(226, 250, 255), idle=(30, 24, 22)):
    out = []
    for f in range(24):
        w = max(0.0, math.sin(2 * math.pi * f / 24)) ** 1.5
        fr = [K.lerp((26, 34, 40), glow, w * a) for a in (1.0, 0.75, 0.5)]
        fr.append(K.lerp((90, 12, 12), (255, 96, 60), 0.35 + 0.65 * w))
        for j in range(4):
            b = 1.0 if (f - j) in (4, 9) else 0.35 if (f - j) in (5, 10) else 0.0
            fr.append(K.lerp(idle, hot, b))
        out.append(fr)
    return out


def status_frames(on=((120, 255, 140), (255, 184, 60), (255, 70, 52), (255, 70, 52), (120, 255, 140), (255, 184, 60))):
    pat = ["100110", "110100", "010011", "101010", "001101", "110010", "011100", "100011"]
    return [[K.lerp((16, 20, 22), on[k], 1.0 if p[k] == "1" else 0.12) for k in range(6)] for p in pat]


def drop_frames(st, ons, offs, blink=None):
    out = []
    for f in range(4):
        fr = []
        for i in range(8):
            v = st[i]
            if blink == i:
                v = f % 2
            for j in range(2):
                a = ons[2 * i + j] if v else offs[2 * i + j]
                fr.append(K.lerp(a, (255, 250, 214), 0.45) if (v and j == 0 and f == i % 4) else a)
        out.append(fr)
    return out


# -- side B's floor: rows are the casting's shades, columns what grows
def hid_b(breath, glow=1.0):
    fl = [(9, 3, 15), (21, 9, 34), (36, 16, 54), (62, 30, 86)]
    b = 0.5 + 0.5 * math.sin(breath)
    b2 = 0.5 + 0.5 * math.sin(breath - 0.9)
    b3 = 0.5 + 0.5 * math.sin(breath - 1.7)
    g1 = K.lerp((14, 40, 30), (26, 62, 26), b)
    g2 = K.lerp((58, 118, 24), (104, 184, 30), b2)
    g3 = K.lerp((206, 232, 112), (250, 250, 196), b3)
    out = []
    for a in range(4):
        k = 0.86 + 0.09 * a
        out += [K.lerp(fl[a], (fl[a][0] * 1.25, fl[a][1] * 1.2, fl[a][2] * 1.3), b)]
        out += [tuple(min(255, v * k) for v in c) for c in (g1, g2, g3)]
    return out


def eye_disk(f, n):
    """Side B's disk: forty sectors make an eye that looks about, blinks, and turns the other way."""
    out = []
    ph = -2 * math.pi * f / 48.0
    bl = f % n
    lid = 0.30                                             # how far the lids come in
    if 60 <= bl < 72:
        lid = 0.30 + 0.95 * math.sin(math.pi * (bl - 60) / 12.0)
    for tr in range(5):
        rr = (RT + TW * (tr + 0.5)) / RD                   # 0.39 .. 0.91
        for k in range(8):
            a = 2 * math.pi * (k - 0.0 - SKEW * tr) / 8
            sp = 0.5 + 0.5 * math.cos(4 * (a + ph) + tr * 0.9)
            y = rr * math.sin(a)
            if tr <= 2:                                    # the iris
                c = K.grad([(40, 84, 8), (118, 196, 20), (214, 255, 70), (255, 255, 176)],
                           (0.95 - 0.26 * tr) * (0.35 + 0.65 * sp))
                if tr == 2:
                    c = K.lerp(c, (30, 60, 10), 0.35)
                if abs(math.cos(a)) < 0.45 and tr < 2:      # the slit
                    c = (14, 4, 20) if tr == 0 else (34, 30, 20)
            else:                                          # the white, bloodshot
                v = 0.5 + 0.5 * math.cos(2 * (a + ph) + tr * 1.7)
                c = K.lerp((226, 214, 176), (196, 76, 96), v ** 2 * 0.8)
                if tr == 3:
                    c = K.lerp(c, (120, 120, 70), 0.25)
            edge = 1.0 - lid                               # the lids: |y| beyond the edge is flesh
            cov = min(1.0, max(0.0, (abs(y) - edge) / 0.22 + 0.5))
            fl = K.lerp((66, 18, 78), (112, 40, 116), 0.5 - 0.5 * y)
            out.append(K.lerp(c, fl, cov))
    return out


def scenes(t):
    rot = K.rotate
    # A: the clean side
    t.scene("a", "SIDE A", "A clean drive: part of the disk is written, one sector is bad.")
    # the virus: it starts in one sector and takes its neighbours
    data = [row[:] for row in DATA_A]
    order = [(2, 6)]
    seen = {(2, 6)}
    g = np.random.default_rng(12)
    while len(order) < 27:
        tr, k = order[int(g.integers(max(0, len(order) - 9), len(order)))]
        nb = [(tr + 1, k), (tr - 1, k), (tr, (k + 1) % 8), (tr, (k - 1) % 8)]
        nb = [q for q in nb if 0 <= q[0] < 5 and q not in seen]
        if nb:
            q = nb[int(g.integers(0, len(nb)))]
            order.append(q)
            seen.add(q)
    n = 8 * SUB * 5
    fr, hid = [], []
    for f in range(n):
        front = 1 + (len(order) - 1) * min(1.0, f / (n * 0.82)) ** 1.25
        cols = [[tone(data[tr][k], tr, k) for k in range(8)] for tr in range(5)]
        for i, (tr, k) in enumerate(order):
            if i < front:
                age = min(1.0, front - i)
                p = 0.5 + 0.5 * math.sin(2 * math.pi * f / 12 - 0.8 * i)
                cols[tr][k] = K.lerp(cols[tr][k], tone(INF, tr, k, p), age)
        fr.append(turn(cols, f / SUB))
        # near the end the floor stirs: its brightest lines show for a moment, and go
        s = max(0.0, (f / n - 0.55) / 0.45) * max(0.0, math.sin(2 * math.pi * f / 40)) ** 3
        b = hid_b(0)
        hid.append([K.lerp(HID_A[j], b[j], s * (0.0, 0.10, 0.30, 0.55)[j % 4]) for j in range(16)])
    ons = [(255, 226, 120), (66, 34, 4)] * 8
    offs = [(22, 26, 34), (52, 62, 76)] * 8
    acid = [(20, 40, 12), (70, 140, 24), (160, 240, 60), (236, 255, 190)]
    t.scene("virus", "INFECTED", "It starts in one sector and spreads as the disk turns. Watch the floor.", runs={
        "disk": (fr, 70), "two sides": (hid, 70),
        "head": (head_frames((90, 200, 40), (220, 255, 150)), 80),
        "traces": (rot(K.pulse(8, acid, 0.6)), 90), "scar": ([[(34, 60, 18)] * 6], 200),
        "format c:": (drop_frames([1, 0, 1, 0, 0, 1, 0, 0], ons, offs, blink=1), 200),
        "index lamp": ([[(150, 255, 60)], [(90, 180, 40)], [(30, 60, 14)], [(14, 26, 8)]], 90)})
    # format: a bright spoke goes round and what it has passed is blank; then the tracks are laid
    n = 120
    fr = []
    for f in range(n):
        cols = []
        for tr in range(5):
            row = []
            for k in range(8):
                pos = (k - SKEW * tr) % 8 / 8.0
                was = tone(DATA_A[tr][k] or W3, tr, k)
                sweep = f / 56.0                            # turns of the spoke, tracks lagging a little
                behind = sweep - pos - 0.04 * (4 - tr)
                laid = tone(W3 if (k + tr) % 2 else W1, tr, k)
                c = was
                if behind > 0:
                    c = K.lerp((250, 252, 255), STATE[BLANK], min(1.0, behind / 0.30))
                g2 = (f - 74) / 7.5 - (4 - tr)              # a second pass writes the new tracks, outermost first
                if g2 > 0:
                    c = K.lerp(K.lerp(c, (120, 240, 255), min(1, g2 * 2)), laid, min(1.0, max(0, g2 - 0.5)))
                row.append(c)
            cols.append(row)
        fr.append([c for row in cols for c in row])
    t.scene("format", "FORMAT C:", "The sweep wipes the disk; stay ahead of it.", runs={
        "disk": (fr, 60), "head": (head_frames((150, 220, 255), (255, 255, 255)), 40),
        "format c:": ([[c for i in range(8) for c in (((255, 250, 214), (60, 30, 4)) if (i - f) % 8 < 3 else
                       ((150, 110, 40), (40, 24, 6)))] for f in range(8)], 110),
        "traces": (rot(K.pulse(8, [(14, 66, 62), (60, 150, 170), (200, 250, 255), (255, 255, 255)], 0.9)), 50),
        "belt": (rot(BELT_A), 40), "hub": (rot(HUB_A), 45)})
    # B
    n = 144
    violet = [(30, 8, 40), (90, 30, 120), (170, 90, 230), (240, 210, 255)]
    t.scene("b", "SIDE B", "The same pixels. It was in the metal all along.",
            art=[c for ramp in SIDE_B for c in ramp], runs={
        "disk": ([eye_disk(f, n) for f in range(n)], 80),
        "two sides": ([hid_b(2 * math.pi * f / 40) for f in range(40)], 100),
        "hub": (rot(wave8([(8, 2, 14), (40, 10, 54), (120, 40, 130), (240, 160, 230)], 1.5), -1), 90),
        "belt": (rot(wave8([(24, 4, 24), (78, 16, 60), (170, 60, 110), (250, 180, 190)], 1.5), -1), 70),
        "coils": (coil_frames(((20, 40, 8), (70, 130, 14), (170, 240, 50), (250, 255, 214))), 80),
        "head": (head_frames((150, 60, 220), (240, 200, 255), (24, 8, 30)), 80),
        "scar": ([[(120 + 60 * math.sin(2 * math.pi * f / 12 - k), 16, 60) for k in range(6)] for f in range(12)], 100),
        "traces": (rot(K.pulse(8, [(80, 6, 44), (150, 20, 70), (255, 90, 120), (255, 226, 214)], 0.7)), 110),
        "format c:": (drop_frames([1, 1, 0, 1, 1, 0, 1, 1], [(224, 255, 120), (40, 8, 52)] * 8,
                                  [(30, 12, 42), (84, 44, 108)] * 8), 260),
        "a: b: c:": ([[K.lerp((30, 8, 44), (208, 130, 255), 1.0 if k == f else 0.1) for k in range(3)] for f in range(3)], 260),
        "stand-ups": ([[K.lerp((40, 0, 24), (255, 70, 130), 1.0 if k == f else 0.15) for k in range(3)] for f in range(3)], 260),
        "arrows": ([[K.lerp((26, 10, 36), c, p) for c, p in zip([(208, 130, 255)] * 2 + [(214, 255, 80)] * 2 +
                    [(255, 70, 130), (208, 130, 255)], ps)] for ps in
                    ([1, 0.1, 1, 0.1, 1, 0], [0.4, 0.4, 0.5, 0.5, 0, 1], [0.1, 1, 0.1, 1, 1, 0], [0.4, 0.4, 0.5, 0.5, 0, 1])], 200),
        "ladder": ([[K.lerp((36, 12, 50), (208, 130, 255), 1.0 if k <= f else 0.1) for k in range(5)] for f in range(5)], 200),
        "lower lamps": ([[K.lerp((30, 8, 40), c, p) for c, p in zip([(208, 130, 255)] * 2 + [(255, 60, 110)] * 2 +
                         [(214, 255, 80)] * 2, ps)] for ps in ([1, 0, 1, 0, 1, 1], [0, 1, 0, 1, 0.4, 0.4])], 380),
        "index lamp": ([[K.lerp((120, 0, 50), (255, 70, 120), 0.5 - 0.5 * math.cos(2 * math.pi * f / 16))] for f in range(16)], 110),
        "status": (status_frames([(214, 255, 80), (208, 130, 255), (255, 60, 110)] * 2), 170),
        "chase": (rot(K.pulse(8, violet, 0.7)), 100)})

    # -- one-shots -------------------------------------------------------
    n = 22
    fr, hd = [], []
    for f in range(n):
        cols = [[tone(DATA_A[tr][k], tr, k) for k in range(8)] for tr in range(5)]
        fr.append(turn(cols, f / SUB))
        w = max(0.0, 1 - f / 18.0)
        k = int(round(f / SUB + SKEW)) % 8                  # the sector under the head goes with the disk
        for q, a in ((k, 1.0),):
            fr[-1][8 + q] = K.lerp(fr[-1][8 + q], (255, 255, 255), w * a)
        hd.append([K.lerp((26, 34, 40), (210, 250, 255), max(0, 1 - f / 9.0) * a) for a in (1, 0.9, 0.7)] +
                  [K.lerp((90, 12, 12), (255, 255, 255), max(0, 1 - f / 12.0))] +
                  [K.lerp((30, 24, 22), (240, 255, 255), max(0.0, 1 - abs(f - 1 - 2 * j) / 2.0)) for j in range(4)])
    t.event("read", "READ", {"disk": (fr, 60), "head": (hd, 60)}, "The head reads the sector passing under it.")
    n = 56
    fr, hd, sc, ld = [], [], [], []
    base = [[tone(DATA_A[tr][k], tr, k) for k in range(8)] for tr in range(5)]
    for f in range(n):
        ease = 1 - math.exp(-f / 9.0)                       # the disk drags to a stop, shivering
        p = turn(base, 1.6 * ease + (0.08 * (f % 2) if f < 40 else 0))
        for tr in range(5):
            for k in range(8):
                a = ((k - SKEW * tr) / 8.0) % 1.0
                f_t = (4 - tr) + 0.5
                near = abs(((0.1 + 0.81 * (f_t / 5.0)) - a + 0.5) % 1.0 - 0.5)
                hot = max(0.0, 1 - near / 0.13) * max(0.0, 1 - abs(f - 4 - 5 * f_t) / 11.0)
                p[tr * 8 + k] = K.lerp(p[tr * 8 + k], (255, 150, 60), hot)
        fr.append(p)
        hd.append([K.lerp((30, 20, 16), (255, 170, 70), max(0, 1 - f / 44.0) * (0.5 + 0.5 * ((f * 7) % 5 > 1)) * a)
                   for a in (1, 0.85, 0.65)] + [(255, 255, 255) if f % 3 else (255, 90, 30)] +
                  [K.lerp((30, 24, 22), ((255, 255, 230), (255, 200, 90))[j % 2], 1.0 if (f - j) % 4 == 0 and f < 40 else
                          0.4 if (f - j) % 4 == 1 and f < 40 else 0) for j in range(4)])
        sc.append([K.grad([(26, 15, 12), (120, 20, 8), (255, 110, 20), (255, 250, 220)],
                          0 if f < 3 + 4 * k else max(0.0, 1 - (f - 3 - 4 * k) / 30.0)) for k in range(6)])
        ld.append([(255, 60, 40) if (f // 3) % 2 else (40, 8, 10)])
    t.event("crash", "HEAD CRASH", {"disk": (fr, 60), "head": (hd, 60), "scar": (sc, 60), "index lamp": (ld, 60)},
            "The head comes down and cuts a spiral into the disk.")
    # the flip: everything that is a run goes to white, and side B is under it when the white thins
    n = 40
    runs = {}
    for name, rr_ in t.runs.items():
        a_ = rr_["frames"]
        b_ = t.scenes[-1]["runs"].get(name, rr_)["frames"]
        out = []
        for f in range(n):
            src = a_[f % len(a_)] if f < 17 else b_[f % len(b_)]
            row = []
            for k, c in enumerate(src):
                lag = 0.0
                if name == "disk":                         # it goes out from the hub
                    lag = 1.4 * (k // 8)
                elif name == "two sides":
                    lag = 1.5 * (3 - k % 4)
                u, d = float(smooth(2 + lag, 13 + lag, f)), float(smooth(18 + lag, 34 + lag, f))
                row.append(K.lerp(c, (255, 255, 246), u * (1 - d)))
            out.append(row)
        runs[name] = (out, 60)
    t.event("flip", "FLIP THE DISK", runs, "White-out; side B is there when it clears. Follow it with scene B.")


# ==================================================================== the dots, the ball ==
def led_frames():
    d1 = []
    yy, xx = np.mgrid[0:24, 0:64].astype(np.float32)
    for f in range(8):
        d = K.dots()
        # a little disk, turning
        q, a = np.hypot(xx - 11.5, yy - 11.5), np.arctan2(yy - 11.5, xx - 11.5)
        k = np.floor(np.mod(a / (2 * math.pi) * 8 - f, 8)).astype(int) % 8
        shade = np.array([14, 9, 3, 3, 6, 3, 9, 3])[k]
        ring = (np.floor((q - 3.5) / 2.2).astype(int) % 2) * 2
        d[(q < 10.6) & (q > 3.4)] = np.clip(shade - ring, 2, 15)[(q < 10.6) & (q > 3.4)]
        d[(q < 2.6) & (q > 1.2)] = 12
        d[11:13, 16:22] = 0
        d[11:13, 17:24] = 15
        K.dot_text(d, 27, 2, "WRITING")
        K.dot_text(d, 27, 9, "TRK 17", 10)
        d[16:21, 27:62] = 2
        for i in range(12):
            on = i < 7 or (i == 7 and f % 2)
            d[17:20, 28 + i * 3 - (i // 12):30 + i * 3] = 13 if on else 4 if i < 9 else 3
        K.dot_text(d, 53, 9, "S%d" % (f + 1), 10)
        d1.append(d)
    d2 = []
    for f in range(8):
        d = K.dots()
        x = 7
        for ch in "368,640":
            m = E.text_mask(ch, E.F5)
            d[2:2 + m.shape[0], x:x + m.shape[1]][m] = 15
            x += m.shape[1] + 2
        d[10, 2:62] = 4
        K.dot_text(d, 2, 12, "BALL 2", 11)
        K.dot_text(d, 41, 12, "160 KB"[0:3] + "KB", 11)
        for i in range(30):                                 # the side's sectors filling
            v = 13 if i < 14 else (15 if f % 2 else 5) if i == 14 else 3
            d[19:22, 2 + 2 * i:3 + 2 * i] = v
        i = (f * 4) % 30
        d[18, 2 + 2 * i] = 9
        d2.append(d)
    return d1, d2


def ball_path(g=250.0, step=0.045):
    """The demonstration ball: free flight under gravity between bounces, straight rolls on guides."""
    out = [(307.0, 545.0, 0.0), (307.0, 545.0, 0.5)]
    now = [0.5]

    def fly(x, y, dt):
        x0, y0 = out[-1][:2]
        vy = (y - y0) / dt - 0.5 * g * dt
        n = max(2, int(dt / step))
        for k in range(1, n + 1):
            u = dt * k / n
            out.append((x0 + (x - x0) * u / dt, y0 + vy * u + 0.5 * g * u * u, now[0] + u))
        now[0] += dt

    def roll(x, y, dt):
        now[0] += dt
        out.append((float(x), float(y), now[0]))

    def arch(a0, a1, dt, left):
        cx_, cy_, a, b = (150, 47, 132, 34) if left else (150, 64, 156, 50)
        for k in range(1, 9):
            q = math.radians(a0 + (a1 - a0) * k / 8)
            roll(cx_ + a * math.cos(q), cy_ - b * math.sin(q), dt / 8)
    roll(307, 66, 0.42)                                    # the plunge, over the arch, and in at lane B
    arch(0, 84, 0.34, False)
    fly(150, 30, 0.22), fly(151, 55, 0.16)
    fly(129, 68, 0.13), fly(162, 67, 0.16), fly(151, 88, 0.14), fly(138, 82, 0.12), fly(127, 94, 0.12), fly(94, 122, 0.24)
    fly(100, 214, 0.56), fly(112, 268, 0.34)                # down the board, onto the disk: it is carried round
    fly(100, 352, 0.62), fly(104, 420, 0.34), fly(79, 487, 0.36)
    fly(190, 540, 0.62)                                    # off the left sling to the right flipper
    fly(51, 300, 0.36), fly(92, 332, 0.42)                 # at FORMAT C:
    fly(116, 542, 0.72), roll(121, 545, 0.18)
    fly(152, 300, 0.34), roll(152, 300, 1.1)               # up the middle: the spindle takes it
    roll(206, 300, 0.45), roll(252, 300, 0.30), roll(259, 318, 0.16)
    for x, y in ((259, 342), (255, 370), (254, 402), (257, 434), (259, 466)):
        roll(x, y, 0.15)                                   # out along the arm and down the wire
    fly(259, 507, 0.18), roll(243, 516, 0.16), roll(207, 530, 0.24), roll(186, 541, 0.14)
    roll(52, 416, 0.24), roll(30, 384, 0.06), roll(19, 350, 0.06), roll(18, 140, 0.32)   # the left orbit
    roll(18, 60, 0.14)
    arch(172, 96, 0.30, True)
    arch(94, 32, 0.34, False)
    fly(282, 72, 0.16), fly(282, 350, 0.62), fly(272, 386, 0.10), fly(246, 420, 0.12)
    fly(109, 535, 0.52), fly(132, 548, 0.30), fly(150, 566, 0.16), fly(150, 598, 0.18)
    roll(150, 598, 0.6)
    return out


def main():
    t = build()
    t.save(os.path.join(HERE, "out"))


if __name__ == "__main__":
    main()
