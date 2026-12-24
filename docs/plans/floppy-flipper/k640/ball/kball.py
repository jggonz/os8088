#!/usr/bin/env python3
"""640K's ball: five candidates, each in the engine's own frame form.

    python3 kball.py             everything in out/ (about 25 s on four cores)

It IMPORTS ../../ball/ffball.py (Event Horizon's study) and changes nothing
there: the box, the sampling, the 128 pole directions, the blur regime, the
CGA and Hercules reductions are all that file's. BALLS.md is what was seen.

WHAT IS NEW HERE: A MARK THAT IS NOT ROUND. A pole frame knows one direction,
so ffball's skins are rings round it and could carry no digit and no face.
But a mark that is only seen NEAR the pole needs only an up, and an up can be
chosen instead of tracked: each frame turns the mark by the shortest turn that
brings it from the front of the ball to where the pole is. So a face or a digit
comes over the edge the right way up, crosses the ball the right way up and
goes away over the other edge, whichever way the ball rolls. The engine learns
nothing: 128 frames chosen by the pole, as before. What is given up is the
mark's own spin, which nobody can see on a ball that has a different mark on
its other side.

A SKIN is 4 materials x 4 shades = 16 entries, 64-79. Because the table remaps
its palette as video cards are fitted and a ball is nothing but palette there,
every skin has FOUR hand-picked sets of 16: mono, cga, ega, vga. The mono set
uses only the table's twelve greens, cga the card's four colours, ega its
sixteen. The real CGA and Hercules cards use the `cga` and `herc` tables, which
may dither.
"""
import base64
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.abspath(os.path.join(PLAN, "../../.."))
sys.path[:0] = [os.path.join(PLAN, "ball"), os.path.join(PLAN, "retro")]
import ffball as F  # noqa: E402

OUT = os.path.join(HERE, "out")
STATES = ("mono", "cga", "ega", "vga")
K, C, M, W = F.K, F.C, F.M, F.Wh


def h(s):
    """'#rrggbb ...' to a list of rgb, each rounded to what the DAC can hold."""
    return [tuple((int(c[i:i + 2], 16) >> 2) * 255 // 63 for i in (0, 2, 4)) for c in s.replace("#", "").split()]


# the table's own colours (k640b.py): the twelve greens, CGA's four, EGA's sixteen
def _greens():
    st = [(0, 4, 1), (4, 46, 14), (18, 124, 38), (70, 220, 90), (190, 255, 180)]
    out = []
    for k in range(12):
        f = k / 11.0 * 4
        i = min(int(f), 3)
        out.append(tuple(int(round(st[i][j] + (st[i + 1][j] - st[i][j]) * (f - i))) for j in range(3)))
    return out


G12 = _greens()
CG = [tuple(int(v) for v in c) for c in F.CGA]
EG = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
      (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85),
      (255, 255, 255)]


def mono(*i):
    return [G12[k] for k in i]


def cga(s):
    return [CG["kcmw".index(c)] for c in s.replace(" ", "")]


def ega(*i):
    return [EG[k] for k in i]


# --------------------------------------------------------------------------
# marks: a place on the ball as (u, v), arc length from the mark's middle in
# pixel widths, u to the right and v down when the mark faces the player
# --------------------------------------------------------------------------
# where every ball starts: 25 degrees off facing the player, so that a mark
# crosses near the middle of the ball whichever way it first rolls, and far
# from both axes the table is square to
START = (0.30, -0.26, 0.92)


def local(n, q):
    """Normals -> (u, v) about the direction q, by the shortest turn from the
    front of the ball to q (see the top of this file)."""
    q = settle(q)
    q = q / np.linalg.norm(q)
    x, y, z = float(q[0]), float(q[1]), float(q[2])
    k = 1.0 / max(1.0 + z, 0.03)
    e1 = np.array([1 - x * x * k, -x * y * k, -x])
    e2 = np.array([-x * y * k, 1 - y * y * k, -y])
    c = np.clip(n @ q, -1, 1)
    a, b = (n * e1).sum(-1), (n * e2).sum(-1)
    s = np.maximum(np.hypot(a, b), 1e-9)
    r = np.arccos(c) * F.BR
    return a / s * r, b / s * r


def settle(q):
    """The place of a mark, moved less than half a pixel so that its middle
    falls on the grid: a column's edge across, a line's middle down. An eye is
    two pixels wide; without this it is one, two or three from one frame to
    the next, and the face twitches as it rolls."""
    if q[2] < 0.35:
        return q
    x = round(q[0] * F.BR) / F.BR
    y = round(q[1] * F.BR / F.ASPECT) * F.ASPECT / F.BR
    return np.array([x, y, math.sqrt(max(1 - x * x - y * y, 0.02))])


def ell(u, v, x, y, rx, ry):
    return ((u - x) / rx) ** 2 + ((v - y) / ry) ** 2 <= 1


def box(u, v, x0, y0, x1, y1):
    return (u >= x0) & (u <= x1) & (v >= y0) & (v <= y1)


GLASS_ART = [
    "....11111111....",
    "...1111111111...",
    "..111111111111..",
    ".11333111111111.",
    "1133311111111112",
    "1133111111111112",
    "1111111111111122",
    "1111111111111122",
    "1111111111111222",
    ".11111111111222.",
    "..111111122222..",
    "...1112222222...",
    "....22222222....",
]
MATTE_ART = [
    "....22222211....",
    "...2223322221...",
    "..223333322221..",
    ".22333333222211.",
    "2233333332222111",
    "2233333322222111",
    "2223333222222111",
    "2222222222221110",
    "1222222222211110",
    ".11222222111110.",
    "..111221111110..",
    "...1111111100...",
    "....11110000....",
]


class Skin(F.Skin):
    """mat(n, p): the material (0-3) at each normal of a ball whose pole is p."""
    art = F.SHADE_ART
    kind = "gloss"
    spark = (2, 3, 7)       # which of the 16 entries the signal is made of, dark to bright

    def __init__(self):
        self.pals = {s: np.array(self.pal[s], np.uint8) for s in STATES}
        for s, p in self.pals.items():
            assert p.shape == (16, 3), (self.name, s, p.shape)
        self.pal = self.pals["vga"]

    def dress(self, geo, small=False, lead=None):
        """The skin's own fixed shade map, on any box."""
        if small:
            geo.shade = F.shade_from_art(self.art)
        elif self.kind == "matte":
            n = geo.pn
            lv = (n * F.LIGHT).sum(-1) + 0.25 * n[..., 2]
            cuts = np.quantile(lv[geo.mask], [0.07, 0.36, 0.80])
            geo.shade = np.where(geo.mask, np.digitize(lv, cuts), 0)
        elif self.kind == "glass":
            n = geo.pn
            back = -(n[..., 0] * 0.6 + n[..., 1] * 0.8)
            s = np.ones(geo.mask.shape, int)
            s[(back < -0.62) & (n[..., 2] < 0.62)] = 2
            s[np.hypot(n[..., 0] + 0.50, n[..., 1] + 0.45) < 0.2] = 3
            geo.shade = np.where(geo.mask, s, 0)
        # THE RIM. Shade 0 is the edge ring all round and nothing else, dark
        # in every palette. ffball tried this for the probe and left it out;
        # this board is busier, and on the bus ribbon, the chips and the four
        # colours of CGA it is what parts the ball from the lines behind it.
        geo.shade = np.where(geo.ring if lead is None else geo.ring & lead, 0, np.maximum(geo.shade, 1))
        return geo


# --------------------------------------------------------------------------
# the five
# --------------------------------------------------------------------------
class Mouse(Skin):
    name, no = "mouse", 1
    title = "THE BALL OUT OF THE MOUSE"
    art, kind = MATTE_ART, "matte"
    #      0 rubber                          1 lint                            2 worn shiny              3 grime
    pal = {"vga": h("#1c1c26 #787c8a #a4a8b4 #ccd0d8  #38281c #c09060 #f0cc90 #fff0c8"
                    " #1c3048 #90c0e8 #d8f4ff #ffffff  #08080c #24242e #383844 #585866"),
           "ega": ega(0, 7, 7, 7, 0, 6, 14, 14, 0, 11, 15, 15, 0, 0, 8, 8),
           "cga": cga("kccc kmmm kwww kkkk"),
           "mono": mono(1, 5, 6, 7, 1, 9, 11, 11, 1, 10, 11, 11, 0, 1, 2, 3)}
    cga = [(K, C), (C, C), (C, C), (C, C), (M, M), (M, M), (M, M), (M, M),
           (C, W), (W, W), (W, W), (W, W), (K, K), (K, K), (K, K), (K, C)]
    herc = [1, 2, 2, 2, 4, 4, 4, 4, 4, 4, 4, 4, 0, 0, 0, 0]
    spark = (1, 2, 11)

    def mat(self, n, p):
        d = (n * p).sum(-1)
        u, v = local(n, p)
        a, b = local(n, -p)
        m = np.zeros(d.shape, int)
        th = np.arctan2(v, u)
        # the lint, off the middle and of uneven width, as a year of desk leaves it
        lat = -0.12 + 0.05 * np.sin(th * 2 + 0.6)
        m[np.abs(d - lat) < 0.15 + 0.05 * np.sin(th * 3)] = 1
        m[ell(u, v, -0.4, 0, 4.6, 4.2) | ell(u, v, 2.4, 1.8, 3.2, 2.8)] = 2
        m[ell(a, b, 0, 0, 4.4, 4.4)] = 3
        m[ell(a, b, 0, 0, 1.8, 1.8)] = 0
        return m


class Chip(Skin):
    name, no = "chip", 2
    title = "STEEL, ETCHED WITH A DIE"
    #      0 steel                           1 gold                            2 die                     3 the die's core, lit
    pal = {"vga": h("#1c2030 #8890a8 #c4cce0 #ffffff  #3c2408 #c88820 #ffc840 #fff4b0"
                    " #10081c #38207c #5834b4 #9478e8  #200810 #d02860 #ff5090 #ffc0d8"),
           "ega": ega(0, 7, 15, 15, 0, 6, 14, 15, 0, 1, 1, 1, 0, 12, 12, 12),
           "cga": cga("kwww kccc kmmm kwww"),
           "mono": mono(1, 9, 10, 11, 0, 5, 6, 7, 0, 2, 2, 3, 1, 10, 11, 11)}
    cga = [(C, C), (W, W), (W, W), (W, W), (K, C), (C, C), (C, C), (C, W),
           (M, M), (M, M), (M, M), (M, M), (W, W), (W, W), (W, W), (W, W)]
    herc = [3, 4, 4, 4, 0, 0, 0, 0, 1, 2, 2, 2, 4, 4, 4, 4]
    spark = (5, 6, 3)

    def mat(self, n, p):
        u, v = local(n, p)
        a, b = local(n, -p)
        d = (n * p).sum(-1)
        m = np.zeros(d.shape, int)
        legs = (np.abs(u) < 1.1) | (np.abs(v) < 1.1)
        m[(d > 0.16) & legs] = 1
        m[np.abs(d) < 0.17] = 1
        q = np.maximum(np.abs(u), np.abs(v))
        m[q < 5.4] = 1
        m[q < 4.0] = 2
        m[q < 1.7] = 3
        r = np.hypot(a, b)
        m[r < 5.2] = 1
        m[r < 2.3] = 2
        return m


class Phosphor(Skin):
    name, no = "phosphor", 3
    title = "A GLOBE OF PHOSPHOR"
    art, kind = GLASS_ART, "glass"
    #      0 glass                           1 the spot's halo                 2 the wire                3 the spot
    pal = {"vga": h("#040818 #142c68 #3058b0 #d8e8ff  #081848 #1c60c8 #3888e8 #d8e8ff"
                    " #103c70 #48c8ff #a0ecff #ffffff  #4078a8 #ffffff #ffffff #ffffff"),
           "ega": ega(0, 8, 7, 15, 0, 2, 2, 15, 2, 10, 10, 15, 2, 15, 15, 15),
           "cga": cga("kmmw kkkk kccw kwww"),
           "mono": mono(0, 3, 5, 11, 0, 1, 2, 3, 3, 9, 10, 11, 4, 11, 11, 11)}
    cga = [(K, M), (K, M), (M, M), (W, W), (K, K), (K, K), (K, K), (K, K),
           (C, C), (C, C), (C, C), (W, W), (W, W), (W, W), (W, W), (W, W)]
    herc = [1, 1, 2, 4, 0, 0, 0, 0, 4, 4, 4, 4, 4, 4, 4, 4]
    spark = (9, 10, 13)

    def wires(self, n, p):
        """The equator and four spokes a side: more wires than that are noise
        on a ball of 16 pixels (tried: two more rings read as scribble)."""
        d = (n * p).sum(-1)
        w = np.abs(d) < 0.13
        for q in (p, -p):
            u, v = local(n, q)
            w |= ((n * q).sum(-1) > 0) & (np.minimum(np.abs(u), np.abs(v)) < 0.95)
        return w

    def mat(self, n, p):
        m = np.zeros(n.shape[:-1], int)
        u, v = local(n, p)
        r = np.hypot(u, v)
        m[self.wires(n, p)] = 2
        m[r < 5.0] = 1
        m[r < 3.6] = 3
        return m


class Bit(Skin):
    name, no = "bit", 4
    title = "A BIT: 0 AND 1"
    #      0 the 0's shell                   1 the 1's shell                   2 ink                     3 the 1
    pal = {"vga": h("#20283c #a4bcd4 #e4f0fc #ffffff  #300840 #a428c0 #dc58f4 #f8b4ff"
                    " #080c1c #101430 #1c2450 #1c2450  #604070 #fff4ff #ffffff #ffffff"),
           "ega": ega(8, 15, 15, 15, 5, 13, 13, 13, 0, 0, 0, 0, 5, 15, 15, 15),
           "cga": cga("kcww kmmm kkkk kwww"),
           "mono": mono(1, 9, 11, 11, 0, 5, 7, 8, 0, 0, 1, 1, 4, 11, 11, 11)}
    cga = [(K, K), (C, C), (W, W), (W, W), (K, K), (M, M), (M, M), (M, M),
           (K, K), (K, K), (K, K), (K, K), (W, W), (W, W), (W, W), (W, W)]
    herc = [3, 4, 4, 4, 2, 1, 1, 1, 0, 0, 0, 0, 4, 4, 4, 4]
    spark = (5, 2, 3)

    def mat(self, n, p):
        u, v = local(n, p)
        a, b = local(n, -p)
        m = np.where((n * p).sum(-1) > 0, 0, 1)
        m[ell(u, v, 0, 0, 4.6, 5.6)] = 2
        m[ell(u, v, 0, 0, 1.9, 3.1)] = 0
        one = box(a, b, -1.05, -5.6, 2.05, 5.6) | box(a, b, -3.2, 3.2, 4.2, 5.7) | box(a, b, -3.2, -4.3, -1, -1.8)
        m[one] = 3
        return m


class Char(Skin):
    name, no = "char1", 5
    title = "CHARACTERS 1 AND 2"
    #      0 the first face                  1 the second face                 2 ink                     3 white
    pal = {"vga": h("#482808 #f0a818 #ffe048 #fffcd0  #0c1448 #3454e0 #5480ff #7ca4ff"
                    " #180c08 #281408 #381c0c #381c0c  #3c4890 #ffffff #ffffff #ffffff"),
           "ega": ega(6, 14, 14, 15, 1, 9, 9, 9, 0, 0, 0, 0, 7, 15, 15, 15),
           "cga": cga("kcww kmmm kkkk kwww"),
           "mono": mono(1, 9, 11, 11, 0, 5, 7, 8, 0, 0, 1, 1, 4, 11, 11, 11)}
    cga = [(K, K), (C, C), (W, W), (W, W), (K, K), (M, M), (M, M), (M, M),
           (K, K), (K, K), (K, K), (K, K), (W, W), (W, W), (W, W), (W, W)]
    herc = [3, 4, 4, 4, 2, 1, 1, 1, 0, 0, 0, 0, 4, 4, 4, 4]
    spark = (5, 2, 3)

    @staticmethod
    def face(u, v):
        """Drawn in the ball's own columns and lines: eyes two wide and three
        tall, a smile two lines thick with its corners a line higher."""
        x, y = np.abs(u), v / F.ASPECT
        return box(x, y, 1.8, -3.6, 4.15, -0.55) | box(x, y, -1, 1.45, 3.15, 3.55) | box(x, y, 2.85, 0.45, 4.6, 2.55)

    def mat(self, n, p):
        u, v = local(n, p)
        a, b = local(n, -p)
        d = (n * p).sum(-1)
        m = np.where(d > 0, 0, 1)
        m[self.face(u, v)] = 2
        m[self.face(a, b)] = 3
        return m


SKINS = [Mouse, Chip, Phosphor, Bit, Char]


# --------------------------------------------------------------------------
# frames, in ffball's form
# --------------------------------------------------------------------------
def clean(idx):
    """A lone pixel, one whose four neighbours are all of another material, is
    noise at this size: give it the commonest of theirs. The shade is kept."""
    m = np.where(idx == 255, -1, idx.astype(int) // 4)
    pad = np.pad(m, 1, constant_values=-1)
    nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]], -1)
    out = idx.copy()
    for y, x in zip(*np.nonzero(m >= 0)):
        k = [t for t in nb[y, x] if t >= 0]
        if k and m[y, x] not in k:
            out[y, x] = max(sorted(set(k)), key=k.count) * 4 + int(idx[y, x]) % 4
    return out


def tune(geo, skin):
    return skin.dress(geo, small=(geo.W, geo.H) == (F.BW, F.BH))


def frame(geo, skin, p):
    return clean(F.pick(geo, skin, geo.area(skin.mat(geo.n, p))))


def blurs(skin, **kw):
    """ffball.blur_frames_pole for a skin with marks: the ball averaged over
    one turn, end over end, then drawn as ffball's streaks."""
    out = []
    for k in range(F.NBLUR):
        geo, d = F.blur_geo(k, **kw)
        skin.dress(geo, lead=geo.pn[..., 0] * d[0] + geo.pn[..., 1] * d[1] > -0.1)
        share = np.zeros((geo.H, geo.W, 4))
        for j in range(36):
            th = 2 * math.pi * (j + 0.5) / 36
            share += geo.area(skin.mat(geo.n, np.array([d[0] * math.cos(th), d[1] * math.cos(th), math.sin(th)])))
        out.append((geo, [F.streak(geo, skin, d, share, v) for v in range(F.NVAR)]))
    return out


class Ball(F.Ball):
    """ffball.Ball with this file's skins; every attribute the browser build
    and tools/fftable.py read is here under the same name."""

    def __init__(self, skin):
        self.skin, self.tech = skin, "A"
        self.geo = tune(F.Geo(F.BW, F.BH, F.BR, F.ASPECT), skin)
        self.hgeo = tune(F.Geo(F.HW, F.HH, F.HR, F.HASPECT), skin)
        self.poles = F.fib_poles(F.NPOLE)
        self.frames = [frame(self.geo, skin, p) for p in self.poles]
        self.hframes = [F.herc_idx(self.hgeo, skin, frame(self.hgeo, skin, p)) for p in self.poles]
        self.cframes = [F.cga_frame(self.geo, skin, f) for f in self.frames]
        bl = blurs(skin)
        self.bgeo, self.blur = [g for g, _ in bl], [f for _, f in bl]
        self.bhot = [(int(g.centre[0]), int(g.centre[1])) for g in self.bgeo]
        self.cblur = [[F.cga_frame(g, skin, f) for f in fr] for g, fr in bl]
        hb = blurs(skin, W=F.HBW, H=F.HBH, R=F.HR, aspect=F.HASPECT, e=2 * F.BLUR_E, hh=F.HH / 2)
        self.hblur = [[F.herc_idx(g, skin, f) for f in fr] for g, fr in hb]
        self.hbhot = [(int(g.centre[0]), int(g.centre[1])) for g, _ in hb]
        self.reset()

    def pick(self, card="vga", blur=True):
        """(frame, hot x, hot y) the game would show on a card after advance()."""
        f = self.shown(blur)
        if self.blurred and blur:
            k = int(round(self.dir / (2 * math.pi / F.NBLUR))) % F.NBLUR
            if card == "herc":
                return (self.hblur[k][self.bvar],) + self.hbhot[k]
            return (f if card == "vga" else self.cblur[k][self.bvar],) + tuple(self.hot)
        i = self.index()
        if card == "herc":
            return self.hframes[i], F.HW // 2, F.HH // 2
        return (f if card == "vga" else self.cframes[i],) + tuple(self.hot)


    def reset(self, pole=None):
        super().reset()
        self.pole = np.array(START if pole is None else pole, float)
        self.pole /= np.linalg.norm(self.pole)


def make(cls):
    return Ball(cls())


# --------------------------------------------------------------------------
# the signal: what stands for the ball while it runs along a wire
# --------------------------------------------------------------------------
SPARK = ["...11... ..1221.. .123321. 11233211 .123321. ..1221.. ...11...",
         "...33... ...33... ..2332.. 33333333 ..2332.. ...33... ...33...",
         ".1....1. ..2112.. ..1331.. .133331. ..1331.. ..2112.. .1....1."]
SPARK = [np.array([[0 if c == "." else int(c) for c in row] for row in s.split()]) for s in SPARK]
SW, SH = 8, 7


def spark(skin, card, k):
    """Phase k as the card's pixel values, 255 where the wire shows: ball
    entries 0-15 on VGA; the card's own colours on CGA and Hercules (16x11)."""
    a = SPARK[k % 3]
    if card == "vga":
        tab = np.array([255, skin.spark[0], skin.spark[1], skin.spark[2]])
        return tab[a].astype(np.uint8)
    if card == "cga":
        return np.array([255, M, C, W])[a].astype(np.uint8)
    b = F.mag(a, 2, 11 / 7)
    yy, xx = np.mgrid[0:b.shape[0], 0:b.shape[1]]
    return np.where(b == 0, 255, np.where(b == 1, (xx + yy) & 1, 1)).astype(np.uint8)


# --------------------------------------------------------------------------
# the table, out of ../../retro/out/k640b.json
# --------------------------------------------------------------------------
class Plate:
    def __init__(self, name="k640b"):
        import rckit
        import zlib
        self.remap = rckit.remap
        with open(os.path.join(PLAN, "retro/out/%s.json" % name)) as f:
            d = json.load(f)
        raw = lambda s: np.frombuffer(base64.b64decode(s), np.uint8).reshape(-1, 3).astype(np.float32)   # noqa: E731
        self.idx = np.frombuffer(zlib.decompress(base64.b64decode(d["idx"])), np.uint8).reshape(d["h"], d["w"])
        self.base = raw(d["pal"])
        self.runs = [dict(r, frames=[raw(f) for f in r["frames"]]) for r in d["runs"]]
        self.scenes = {s["id"]: dict(s, art=s["art"] and raw(s["art"]),
                                     runs={k: dict(ms=v["ms"], frames=[raw(f) for f in v["frames"]])
                                           for k, v in s["runs"].items()}) for s in d["scenes"]}

    def pal(self, state, sec=0.0):
        """The 256 colours in a state, as rckit.Table.palette_at() has them."""
        p, sc = self.base.copy(), self.scenes[state]
        if sc["art"] is not None:
            p[:len(sc["art"])] = sc["art"]
        for r in self.runs:
            q = sc["runs"].get(r["name"], r)
            p[r["start"]:r["start"] + r["n"]] = q["frames"][int(sec * 1000 / q["ms"]) % len(q["frames"])]
        if sc["remap"]:
            p = self.remap(p, *sc["remap"])
        return np.clip(np.asarray(p), 0, 255).astype(np.uint8)

    def view(self, x0, y0, w, hh, state, sec=0.0):
        return self.pal(state, sec)[self.idx[y0:y0 + hh, x0:x0 + w]]

    def herc(self, x0, y0, w, hh, sec=0.0):
        """A STAND-IN for the Hercules plate, which is not drawn yet: the VGA
        picture's brightness in five fixed tones at twice the width."""
        a = self.view(x0, y0, w, hh, "vga", sec).astype(float) @ np.array([0.30, 0.59, 0.11])
        t = F.mag(np.digitize(a, [46, 78, 118, 160]), 2, 1.56)
        yy, xx = np.mgrid[0:t.shape[0], 0:t.shape[1]]
        return F.herc_levels(*t.shape)[t, yy, xx].astype(np.uint8)


def put(dst, f, x, y, pal=None):
    """Draw a frame (255 clear) with its top left at x, y, clipped."""
    H, Wd = f.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + Wd, dst.shape[1]), min(y + H, dst.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    s = f[y0 - y:y1 - y, x0 - x:x1 - x]
    d = dst[y0:y1, x0:x1]
    d[s != 255] = s[s != 255] if pal is None else pal[s[s != 255]]


def scene(plate, ball, cx, cy, w, hh, card, sec=0.0, blur=False):
    """w x hh world pixels round (cx, cy) with the ball there, as rgb; card is
    a state's name, or 'CGA' or 'HERC' for the real cards."""
    x0, y0 = int(np.clip(cx - w // 2, 0, 320 - w)), int(np.clip(cy - hh // 2, 0, 600 - hh))
    if card == "HERC":
        a = plate.herc(x0, y0, w, hh, sec)
        f, hx, hy = ball.pick("herc", blur)
        put(a, f, int(round((cx - x0) * 2)) - hx, int(round((cy - y0) * 1.56)) - hy)
        return F.HPAL[a]
    a = plate.view(x0, y0, w, hh, "cga" if card == "CGA" else card, sec).copy()
    f, hx, hy = ball.pick("cga" if card == "CGA" else "vga", blur)
    put(a, f, int(round(cx - x0)) - hx, int(round(cy - y0)) - hy, F.CGA if card == "CGA" else ball.skin.pals[card])
    return a


ALL = STATES + ("CGA", "HERC")
SAYS = dict(mono="VGA, MONO state", cga="VGA, CGA state", ega="VGA, EGA state", vga="VGA, 256 colours",
            CGA="a real CGA", HERC="a real Hercules")
PLACES = [("traces", 118, 178), ("memory chips", 84, 294), ("bus ribbon", 112, 24), ("monitor", 232, 78),
          ("wind and capacitor", 240, 160), ("steel rail", 148, 252)]
FLOOR = dict(mono=(3, 30, 9), cga=(0, 0, 0), ega=(0, 0, 0), vga=(10, 30, 28), CGA=(0, 0, 0), HERC=(0, 0, 0))


def big(ball, card, k=6.0, blur=True):
    """The ball now, on its state's floor, magnified; one size for every card."""
    fl = np.array(FLOOR[card], np.uint8)
    f = ball.pick({"CGA": "cga", "HERC": "herc"}.get(card, "vga"), blur)[0]
    if card == "HERC":
        return F.cell(f, F.HPAL, fl, k / 2, k / 2 * F.HASPECT, pad=2)
    return F.cell(f, F.CGA if card == "CGA" else ball.skin.pals[card], fl, k, k * 1.2, pad=1)


def paste(img, a, x, y):
    img.paste(Image.fromarray(a), (x, y))


def sheet(w, hh):
    return Image.new("RGB", (w, hh), (14, 14, 18))


def save(img, name, out=OUT):
    img.save(os.path.join(out, name), optimize=True)


def grow(a, k, card):
    return F.mag(a, k / 2, k / 2 * F.HASPECT) if card == "HERC" else F.mag(a, k, k * 1.2)


# --------------------------------------------------------------------------
# the pictures
# --------------------------------------------------------------------------
def out_strip(ball, out=OUT):
    """Consecutive images at slow, middle and fast, then the middle speed in
    every state. The picture to judge a ball by."""
    s = ball.skin
    rows = [("2 px an image, down", 2, 0, 1, "vga"), ("6 px, down", 6, 0, 1, "vga"), ("6 px, right", 6, 1, 0, "vga"),
            ("12 px, down", 12, 0, 1, "vga"), ("12 px, down right", 12, .707, .707, "vga"),
            ("18 px, right: blur", 18, 1, 0, "vga"), ("18 px, down: blur", 18, 0, 1, "vga")]
    rows += [("6 px, down: " + SAYS[c], 6, 0, 1, c) for c in ALL if c != "vga"]
    n, cw, ch = 12, 134, 118
    img = sheet(190 + n * cw, 30 + len(rows) * ch)
    F.label(img, (6, 6), "%d  %s - %d images running, 35 a second, read left to right" % (s.no, s.title, n), font=F.FONTB)
    for j, (say, sp, dx, dy, card) in enumerate(rows):
        F.label(img, (6, 40 + j * ch), "\n".join(say.replace(": ", ":\n").split("\n")))
        ball.reset()
        for i in range(n):
            ball.advance(sp * dx, sp * dy / F.ASPECT)
            paste(img, big(ball, card), 190 + i * cw, 28 + j * ch)
    save(img, "strip-%d-%s.png" % (s.no, s.name), out)


def out_table(ball, plate, out=OUT):
    """The ball on the table: a row for each state and card, a column for each
    place; every ball caught mid roll."""
    s, k, w, hh = ball.skin, 5, 52, 36
    cw, ch = w * k + 6, int(hh * k * 1.2) + 6
    img = sheet(120 + len(PLACES) * cw, 50 + len(ALL) * ch)
    F.label(img, (6, 6), "%d  %s on the table" % (s.no, s.title), font=F.FONTB)
    for i, (say, x, y) in enumerate(PLACES):
        F.label(img, (124 + i * cw, 30), say)
        ball.reset()
        ball.advance(0, 4 + 7 * i)
        for j, c in enumerate(ALL):
            a = grow(scene(plate, ball, x, y, w, hh, c, 0.35), k, c)
            paste(img, a[:ch - 6, :cw - 6], 120 + i * cw, 48 + j * ch)
    for j, c in enumerate(ALL):
        F.label(img, (6, 52 + j * ch), SAYS[c].replace(", ", ",\n"))
    save(img, "table-%d-%s.png" % (s.no, s.name), out)


def out_frames(ball, out=OUT):
    s, cw, ch = ball.skin, 74, 72
    img = sheet(16 * cw + 8, 28 + 8 * ch + 26 + 3 * 88 + 150)
    F.label(img, (6, 6), "%d  %s: 128 pole frames, 24 blur frames, and its four palettes" % (s.no, s.title), font=F.FONTB)
    fl = np.array(FLOOR["vga"], np.uint8)
    for i, f in enumerate(ball.frames):
        paste(img, F.cell(f, s.pal, fl, 4, 4.8, pad=1), 4 + i % 16 * cw, 28 + i // 16 * ch)
    y = 28 + 8 * ch
    F.label(img, (6, y + 6), "blur: a column for each direction (right, then clockwise), a row for each variant")
    for k in range(F.NBLUR):
        for v in range(F.NVAR):
            paste(img, F.cell(ball.blur[k][v], s.pal, fl, 4, 4.8, pad=1), 4 + k * 96, y + 26 + v * 88)
    y += 26 + 3 * 88 + 6
    for j, st in enumerate(STATES):
        F.label(img, (6, y + 8 + j * 34), st)
        for i in range(16):
            x = 60 + i * 34 + i // 4 * 12
            ImageDraw.Draw(img).rectangle([x, y + j * 34, x + 31, y + 30 + j * 34], fill=tuple(int(t) for t in s.pals[st][i]),
                                          outline=(60, 60, 66))
    save(img, "frames-%d-%s.png" % (s.no, s.name), out)


def path_points():
    """The GIF's journey over (8..168, 128..228): slow out of a slot, then
    faster and faster among the traces. (x, y, pixels an image)."""
    legs = [((56, 134), (56, 200), 2), ((56, 200), (152, 168), 4), ((152, 168), (76, 142), 6), ((76, 142), (40, 210), 6),
            ((40, 210), (156, 140), 9), ((156, 140), (60, 214), 12), ((60, 214), (20, 140), 12), ((20, 140), (158, 190), 18),
            ((158, 190), (88, 138), 9), ((88, 138), (56, 134), 3)]
    out = []
    for a, b, sp in legs:
        d = math.hypot(b[0] - a[0], (b[1] - a[1]) * 1.2)
        n = max(1, int(round(d / sp)))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out


def out_gif(ball, plate, out=OUT, glow=None, name=None, states=STATES, box=(8, 128, 160, 100), pts=None):
    """Top: the ball rolling on the spot at 2, 6, 12 and 18 pixels an image.
    Below: one journey over the table in its four states. 35 images a second
    (6 of 3 hundredths, one of 2)."""
    s, k = ball.skin, 2
    pts = pts or path_points()
    glow = glow or (lambda state, t: s.pals.get(state, s.pal))
    x0, y0, w, hh = box
    PW, PH, TH = w * k, int(hh * k * 1.2), 118
    tread = [make_copy(ball) for _ in range(4)]
    head = Image.new("RGB", (PW * 2 + 4, TH), (10, 30, 28))
    for i, sp in enumerate((2, 6, 12, 18)):
        F.label(head, (24 + i * 160, 100), "%d px an image" % sp, fill=(150, 170, 165))
    head = np.asarray(head)
    ims = []
    ball.reset()
    for t, (x, y) in enumerate(pts):
        big_ = np.zeros((TH + PH * 2 + 4, PW * 2 + 4, 3), np.uint8)
        big_[:TH] = head
        for i, sp in enumerate((2, 6, 12, 18)):
            tread[i].advance(0, sp / F.ASPECT)
            f, hx, hy = tread[i].pick("vga")
            f = F.mag(f, 6, 7.2)
            put(big_, f, 66 + i * 160 - hx * 6, 50 - int(hy * 7.2), glow("vga", t))
        px, py = pts[t - 1] if t else pts[-1]
        ball.advance(x - px, y - py)
        for i, st in enumerate(states):
            a = plate.view(x0, y0, w, hh, st, t / 35).copy()
            f, hx, hy = ball.shown(True), *ball.hot
            put(a, f, int(round(x - x0)) - hx, int(round(y - y0)) - hy, glow(st, t))
            yy, xx = TH + (i // 2) * (PH + 4), (i % 2) * (PW + 4)
            big_[yy:yy + PH, xx:xx + PW] = F.mag(a, k, k * 1.2)
        ims.append(big_)
    # one palette for the whole film, exact: count the colours it uses
    code = [i[..., 0].astype(int) << 16 | i[..., 1].astype(int) << 8 | i[..., 2] for i in ims]
    use, n = np.unique(np.concatenate([np.unique(c) for c in code]), return_counts=True)
    use = np.sort(use[np.argsort(-n, kind="stable")][:255])
    if len(np.unique(np.concatenate([np.unique(c) for c in code]))) > 255:      # the rarest go to their nearest
        rgb = np.stack([use >> 16, use >> 8 & 255, use & 255], -1)
        every = np.unique(np.concatenate([np.unique(c) for c in code]))
        er = np.stack([every >> 16, every >> 8 & 255, every & 255], -1)
        near = ((er[:, None] - rgb[None]) ** 2).sum(-1).argmin(1)
    else:
        every, near = use, np.arange(len(use))
    pal = np.zeros((256, 3), np.uint8)
    pal[:len(use)] = np.stack([use >> 16, use >> 8 & 255, use & 255], -1)
    film = []
    last = None
    for c in code:
        a = near[np.searchsorted(every, c)].astype(np.uint8)
        im = Image.fromarray(a if last is None else np.where(a == last, 255, a).astype(np.uint8), "P")
        last = a
        im.putpalette(pal.reshape(-1).tolist())
        film.append(im)
    film[0].save(os.path.join(out, name or "k640-ball-%d.gif" % s.no), save_all=True, append_images=film[1:], loop=0,
                 duration=[20 if i % 7 == 6 else 30 for i in range(len(film))], optimize=False, disposal=1, transparency=255)


def make_copy(ball):
    b = object.__new__(Ball)
    b.__dict__.update(ball.__dict__)
    b.reset()
    return b


def out_json(ball, out=OUT, name=None, more=None):
    """What the browser page needs. The first group of keys is exactly
    ../../sim/build_web.py's ball_data() (same names, same {n, z} blobs, which
    ffui.js's blob() opens); pals, start, spark, cga and herc are new."""
    sys.path.insert(0, os.path.join(PLAN, "sim"))
    from build_web import blob
    s = ball.skin
    st = lambda a: np.stack(a).astype(np.uint8)                                  # noqa: E731
    bl = lambda a: blob(st([f for v in a for f in v]))                           # noqa: E731
    d = dict(w=F.BW, h=F.BH, n=F.NPOLE, frames=blob(st(ball.frames)),
             poles=[[round(float(v), 5) for v in p] for p in ball.poles],
             bw=F.BBW, bh=F.BBH, blur=bl(ball.blur), bhot=[list(b) for b in ball.bhot],
             pal=s.pal.tolist(), radius=float(F.BR), blur_on=float(F.BLUR_ON), blur_off=float(F.BLUR_OFF),
             no=s.no, name=s.name, title=s.title, start=[round(float(v), 5) for v in np.array(START) / np.linalg.norm(START)],
             pals={k: v.tolist() for k, v in s.pals.items()},
             spark=dict(w=SW, h=SH, n=3, frames=blob(st([spark(s, "vga", k) for k in range(3)]))),
             cga=dict(pal=F.CGA.tolist(), frames=blob(st(ball.cframes)), blur=bl(ball.cblur),
                      spark=blob(st([spark(s, "cga", k) for k in range(3)]))),
             herc=dict(w=F.HW, h=F.HH, frames=blob(st(ball.hframes)), bw=F.HBW, bh=F.HBH, blur=bl(ball.hblur),
                       bhot=[list(b) for b in ball.hbhot], sw=16, sh=11,
                       spark=blob(st([spark(s, "herc", k) for k in range(3)]))))
    d.update(more or {})
    p = os.path.join(out, name or "k640-ball-%d.json" % s.no)
    with open(p, "w") as f:
        json.dump(d, f, separators=(",", ":"))
    return os.path.getsize(p)


def sizes(ball, cga=None):
    """The chunk the engine's own tool would write for each card: this ball
    handed to tools/fftable.py in the probe's place."""
    import importlib.util
    import types
    sp = importlib.util.spec_from_file_location("k_fftable", os.path.join(ROOT, "tools/fftable.py"))
    T = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(T)
    ff = types.SimpleNamespace(**{k: getattr(F, k) for k in dir(F) if not k.startswith("__")})
    ff.herc_of = lambda b, p: b.hframes[int(np.argmax(b.poles @ p))]
    if cga:
        ff.cga_frame = cga
    T._BALL = (ff, ball)
    import zlib
    out = {}
    for c in T.CARDS:
        b = T.ball_chunk(c)
        out[c] = (len(b), len(zlib.compress(b, 9)))
    return out


def one(cls):
    """Everything for one candidate, in a process of its own."""
    ball, plate = make(cls), Plate()
    out_strip(ball)
    out_table(ball, plate)
    out_frames(ball)
    out_gif(ball, plate)
    size = out_json(ball)
    row, small = contact_row(ball, plate), small_row(ball, plate)
    seen = []
    for dx, dy in ((1, 0), (0, 1)):            # how often a new picture, at 1 px an image
        ball.reset()
        ids = [ball.advance(dx, dy / F.ASPECT) or ball.index() for _ in range(400)]
        seen.append(400 / sum(a != b for a, b in zip(ids, ids[1:])))
    return row, small, sizes(ball), size, seen


def contact_row(ball, plate):
    """One candidate's line of the contact sheet."""
    s, ch = ball.skin, 150
    img = sheet(1900, ch * 2 + 30)
    F.label(img, (6, 4), "%d  %s" % (s.no, s.title), fill=(255, 220, 120), font=F.FONTB)
    for j, sp in enumerate((2, 6, 12)):
        ball.reset()
        for i in range(8):
            ball.advance(0, sp / F.ASPECT)
            paste(img, big(ball, "vga", 5), 48 + i * 87, 28 + j * 92)
        F.label(img, (4, 64 + j * 92), "%d px" % sp)
    k, w, hh = 4, 48, 34
    for i, c in enumerate(ALL):
        for j, (say, x, y) in enumerate((PLACES[0], PLACES[1])):
            ball.reset()
            ball.advance(0, 3 + 9 * j)
            a = grow(scene(plate, ball, x, y, w, hh, c, 0.35), k, c)
            paste(img, a[:ch - 8, :w * k], 750 + i * 192, 28 + j * (ch - 4))
        F.label(img, (752 + i * 192, 8), SAYS[c])
    return np.asarray(img)


def small_row(ball, plate):
    """The captive ball in the processor's shaft at three heights, resting
    with its second side to the player, and the signal's three phases on a
    wire; in every state."""
    s = ball.skin
    img = sheet(1500, 222)
    F.label(img, (6, 3), "%d  %s" % (s.no, s.title), fill=(255, 220, 120), font=F.FONTB)
    for i, c in enumerate(ALL):
        a = []
        for h_ in (0, 26, 58):
            ball.reset(pole=(0.02, -0.02, -1))
            ball.advance(0, -h_)
            a.append(scene(plate, ball, 241, 345 - 8 - h_, 26, 26, c, 0.35))
        a = np.concatenate(a, 1)
        paste(img, grow(a, 3, c), 6 + i * 248, 40)
        # the signal on the wire that leaves the keyboard
        card = {"CGA": "cga", "HERC": "herc"}.get(c, "vga")
        b = []
        for p in range(3):
            if c == "HERC":
                v = plate.herc(286, 170 + p * 50, 26, 18, 0.35)
                put(v, spark(s, card, p), 2 * 20 - 8, 14 - 5)
                v = F.HPAL[v]
            else:
                v = plate.view(286, 170 + p * 50, 26, 18, "cga" if c == "CGA" else c, 0.35).copy()
                put(v, spark(s, card, p), 20 - 4, 9 - 3, F.CGA if c == "CGA" else s.pals[c])
            b.append(v)
        b = np.concatenate(b, 1)
        paste(img, grow(b, 3, c), 6 + i * 248, 140)
        F.label(img, (8 + i * 248, 22), SAYS[c])
    return np.asarray(img)


def main():
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        got = list(pool.map(one, SKINS))
    save(Image.fromarray(np.concatenate([g[0] for g in got])), "contact.png")
    save(Image.fromarray(np.concatenate([g[1] for g in got])), "captive-and-signal.png")
    with open(os.path.join(OUT, "sizes.txt"), "w") as f:
        f.write("COMPUTED by kball.py: tools/fftable.py's own ball_chunk() with each candidate in\n"
                "the probe's place - bytes as the engine loads them, and zlib-9 of the same.\n"
                "'new picture' is the travel in pixels between changes of frame.\n\n")
        for cls, g in zip(SKINS, got):
            f.write("%d %-9s" % (cls.no, cls.name) + "  ".join("%s %5d (%5d)" % ((c,) + g[2][c]) for c in g[2])
                    + "   json %6d   new picture right %.2f, down %.2f\n" % (g[3], g[4][0], g[4][1]))
    print(open(os.path.join(OUT, "sizes.txt")).read())


if __name__ == "__main__":
    main()
