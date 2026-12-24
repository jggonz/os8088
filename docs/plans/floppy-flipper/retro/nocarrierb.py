#!/usr/bin/env python3
"""NO CARRIER, pass two: painted from the play layout, and driven by the game.

    python3 docs/plans/floppy-flipper/retro/nocarrierb.py [--look DIR]

A PLANNING file. 320 x 700, three worlds from cool to warm: a city drawn in text-mode blocks,
a sleeping town in the rain that the ball falls down roof by roof, a bedroom under a lamp.

HOW IT IS PAINTED. `L` is layouts.json's "nocarrier": every wall, circle and zone below is read
from it. The floor is pixel art at WORLD resolution, kept in `Art`: a picture and, beside it, the
label (palette index) each pixel will carry if it moves. Painting over something clears its label,
so a run can never show through what was put on top of it. Walls go on last, at the kit's master
resolution, and mask the labels they cover. What the ball cannot touch is flat, dark or both.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rckit as K  # noqa: E402

E = K.E
W, H, ASP = 320, 700, E.ASPECT
SEED = 247
L = K.layout("nocarrier")

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("night", [(5, 7, 20), (9, 13, 34), (14, 22, 52), (21, 34, 74), (32, 52, 102), (50, 78, 136), (82, 114, 172),
               (130, 160, 208)]),
    ("wall", [(34, 42, 62), (66, 80, 108), (100, 116, 148), (136, 152, 184), (172, 188, 216), (210, 222, 242),
              (255, 255, 255)]),
    ("wood", [(16, 8, 9), (32, 16, 14), (52, 27, 19), (78, 43, 26), (110, 64, 35), (148, 90, 48), (190, 126, 72),
              (228, 170, 106)]),
    ("amber", [(176, 98, 22), (236, 160, 50), (255, 210, 110), (255, 242, 196)]),
    ("beige", [(44, 36, 36), (80, 68, 62), (122, 106, 92), (164, 146, 124), (204, 188, 160), (240, 230, 206)]),
    ("cyan", [(0, 24, 40), (0, 58, 80), (0, 112, 136), (36, 186, 204)]),
    ("magenta", [(32, 6, 40), (76, 14, 82), (140, 28, 136), (216, 62, 190)]),
    ("violet", [(14, 9, 38), (26, 18, 68), (46, 34, 116), (86, 68, 184), (152, 136, 244)]),
    ("green", [(6, 42, 34), (18, 104, 66), (92, 222, 116)]),
    ("red", [(56, 8, 18), (116, 18, 30), (192, 40, 44), (255, 100, 78)]),
    ("moss", [(9, 22, 28), (15, 36, 36), (28, 60, 46)]),
    ("brick", [(66, 28, 34), (106, 48, 44), (150, 80, 60)]),
    ("roof", [(26, 16, 36), (46, 28, 52), (74, 46, 70), (110, 74, 94)]),
]
CITY = ("cyan", "magenta", "violet")                   # the ramps the board owns: OFFLINE greys them

F3 = dict(E.F3)
F3.update({"*": "101/010/111/010/101", "#": "101/111/101/111/101", "/": "001/001/010/100/100",
           "!": "010/010/010/000/010", "%": "101/001/010/100/101", "'": "010/010/000/000/000",
           "+": "000/010/111/010/000", "=": "000/111/000/111/000", ",": "000/000/000/010/100"})
F5 = dict(E.F5)
F5.update({"*": "00000/10101/01110/11111/01110/10101/00000", "#": "01010/11111/01010/01010/01010/11111/01010",
           ":": "0/0/1/0/1/0/0", ".": "0/0/0/0/0/0/1", "%": "11001/11001/00010/00100/01000/10011/10011",
           "J": "00111/00010/00010/00010/00010/10010/01100", "/": "00001/00001/00010/00100/01000/10000/10000"})
SEG = {"2": "1011101", "4": "0111010", "7": "1010010"}   # top, ul, ur, mid, ll, lr, bottom


def rc(n, t):
    return E.rc(n, t)


def col(n, i):
    return E.R[n][i]


def ci(c):
    """An art colour by name and step: "night3" -> its palette index."""
    return E.RAMP0[c[:-1]] + int(c[-1])


def bayer(sl):
    ys, xs = np.arange(sl[0].start, sl[0].stop), np.arange(sl[1].start, sl[1].stop)
    return E.BAYER4[(ys % 4)[:, None], (xs % 4)[None]]


# =================================================================== the floor
class Art:
    """The floor: `a` colours and `lb` labels at world resolution. y in lines; distances in true units."""

    def __init__(self):
        self.a = np.zeros((H, W, 3), np.float32)
        self.lb = np.zeros((H, W), np.int32)

    def win(self, x0, y0, x1, y1):
        return (slice(max(0, int(math.floor(y0))), min(H, int(math.ceil(y1)))),
                slice(max(0, int(math.floor(x0))), min(W, int(math.ceil(x1)))))

    def grid(self, sl):
        return E.XW[sl], E.YW[sl]

    def put(self, sl, m, c, al=1.0, keep=False):
        m = np.clip(np.asarray(m, np.float32), 0, 1) * al
        v = self.a[sl]
        v += (np.asarray(c, np.float32) - v) * m[..., None]
        if not keep:
            self.lb[sl][m > 0.45] = 0

    def rect(self, x0, y0, x1, y1, c, al=1.0):
        sl = self.win(x0, y0, x1, y1)
        self.put(sl, np.ones(self.lb[sl].shape), c, al)

    def ink(self, x0, y0, x1, y1, c, k=1.0):
        """Exact palette colours, no dither but the one asked for: k of the pixels, in the fixed pattern."""
        sl = self.win(x0, y0, x1, y1)
        m = bayer(sl) < k
        self.a[sl][m] = np.array(E.TABLE[ci(c)], np.float32) / 255.0
        self.lb[sl][m] = ci(c)

    def art(self, x, y, rows, key):
        """A small drawing: one letter a pixel, "." nothing."""
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch != "." and 0 <= y + j < H and 0 <= x + i < W:
                    self.ink(x + i, y + j, x + i + 1, y + j + 1, key[ch])

    def poly(self, pts, c, al=1.0):
        sl = self.win(min(p[0] for p in pts) - 1, min(p[1] for p in pts) - 1, max(p[0] for p in pts) + 1,
                      max(p[1] for p in pts) + 1)
        X, Y = self.grid(sl)
        self.put(sl, np.clip(0.5 - E.sd_poly(X, Y, [E.T(p) for p in pts]), 0, 1), c, al)

    def line(self, pts, c, w=0.5, al=1.0):
        sl = self.win(min(p[0] for p in pts) - 3, min(p[1] for p in pts) - 3, max(p[0] for p in pts) + 3,
                      max(p[1] for p in pts) + 3)
        X, Y = self.grid(sl)
        self.put(sl, np.clip(0.75 + w - E.sd_pline(X, Y, [E.T(p) for p in pts]), 0, 1), c, al)

    def disc(self, x, y, r, c, al=1.0):
        sl = self.win(x - r - 2, y - r - 2, x + r + 2, y + r + 2)
        X, Y = self.grid(sl)
        self.put(sl, np.clip(0.5 + r - np.hypot(X - x, Y - y * ASP), 0, 1), c, al)

    def mask(self, x, y, m, c, al=1.0):
        x, y = int(round(x)), int(round(y))
        sl = self.win(x, y, x + m.shape[1], y + m.shape[0])
        self.put(sl, m[sl[0].start - y:sl[0].stop - y, sl[1].start - x:sl[1].stop - x], c, al)

    def lab(self, x, y, m, i):
        x, y = int(round(x)), int(round(y))
        sl = self.win(x, y, x + m.shape[1], y + m.shape[0])
        m = m[sl[0].start - y:sl[0].stop - y, sl[1].start - x:sl[1].stop - x]
        self.lb[sl][m] = i

    def labrect(self, x0, y0, x1, y1, i):
        self.lb[self.win(x0, y0, x1, y1)] = i

    def text(self, x, y, s, c, font=F3, centre=False, sx=1, sy=1, al=1.0, label=None):
        m = E.scale_mask(E.text_mask(s, font), sx, sy)
        if centre:
            x -= m.shape[1] // 2
        if label is None:
            self.mask(x, y, m, c, al)
        else:
            self.lab(x, y, m, label)
        return m.shape[1]

    def glow(self, x, y, r, c, k, sy=1.0):
        """Coloured light added to what is there (never past it)."""
        q = r * 2.6
        sl = self.win(x - q, y - q * sy, x + q, y + q * sy)
        X, Y = self.grid(sl)
        g = k * np.exp(-((X - x) ** 2 + ((Y - y * ASP) / sy) ** 2) / (r * r))
        v = self.a[sl]
        v += (1 - v) * np.asarray(c, np.float32) * g[..., None]


# ================================================================ the runs
def flow(n, stops, power=1.0, sub=1, turn=1, arms=1):
    """A smooth travelling wave through colour stops (closed: stops[-1] leads back to stops[0])."""
    st = list(stops) + [stops[0]]
    fr = []
    for f in range(n * sub):
        fr.append([K.grad(st, (((k * arms) / n - turn * f / (n * sub)) % 1.0) ** power) for k in range(n)])
    return fr


def bits(pattern, on, off, turn=1):
    return K.rotate([K.lerp(off, on, v) if v <= 1 else (255, 255, 255) for v in pattern], turn)


def irregular(rng, n, frames, p_on, hold=(3, 14), fade=0):
    """n on/off tracks that change at unrelated moments and loop: windows, neon, line noise."""
    out = np.zeros((frames, n), np.float32)
    for k in range(n):
        f, v = 0, rng.random() < p_on
        while f < frames:
            h = int(rng.integers(*hold) * (1.5 if v else 0.7)) + 1
            out[f:f + h, k] = v
            f += h
            v = not v if rng.random() < 0.8 else rng.random() < p_on
    for _ in range(fade):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0)) / 3
    return out


# ================================================================== the runs
CWIN = [(90, 240, 255), (255, 110, 220), (255, 232, 110), (120, 255, 160), (190, 180, 255), (60, 190, 240), (255, 150, 90),
        (230, 90, 210)]
NEON = [(110, 230, 255), (255, 130, 60), (255, 90, 210), (255, 70, 60), (120, 255, 180), (255, 150, 60), (90, 200, 255)]
LED_ON = [(90, 255, 110), (90, 255, 110), (255, 70, 50), (255, 70, 50), (255, 60, 50), (255, 60, 50), (90, 255, 110),
          (90, 255, 110)]
PLASMA = [(20, 12, 58), (40, 18, 92), (84, 24, 122), (132, 30, 128), (150, 40, 116), (96, 30, 130), (48, 34, 134),
          (20, 56, 142), (8, 92, 146), (14, 116, 140), (12, 76, 132), (22, 34, 100)]
PORTAL = [(20, 10, 60), (50, 40, 150), (70, 130, 230), (150, 240, 255), (240, 255, 255), (70, 130, 220)]
BUMP = [(60, 10, 70), (190, 40, 170), (255, 170, 240), (255, 250, 255), (120, 220, 255), (30, 70, 150)]
WIRE_OFF, BIRD_OFF, CUSHION, CAT = (46, 62, 92), (14, 22, 52), (116, 18, 30), (255, 176, 84)
STEEL = [(255, 200, 104), (10, 12, 22), (6, 6, 12), (6, 6, 12), (10, 12, 22), (96, 62, 40)]


def lampframes(on, off, pat):
    return [[K.lerp(off[k], on[k], float(p[k])) for k in range(len(on))] for p in pat]


def dimmed(cols, k=0.16, base=(6, 6, 12)):
    return [K.lerp(base, c, k) for c in cols]


def leds(pat):
    return lampframes(LED_ON, dimmed(LED_ON, 0.2, (20, 10, 8)), pat)


def leds_online(rng, frames=60):
    """HS AA CD OH steady, RD busy, SD a short answer after a burst, TR and MR steady."""
    p = np.ones((frames, 8), np.float32)
    p[:, 1] = p[:, 5] = 0
    p[:, 4] = irregular(rng, 1, frames, 0.6, (1, 4))[:, 0]
    p[20:26, 4] = p[46:52, 4] = 0
    p[[21, 23, 24, 47, 49, 50], 5] = 1
    return p


def lamp_frames(amp, n=30):
    st = [(34, 17, 14), (56, 29, 20), (84, 48, 28), (116, 70, 38), (152, 96, 50), (190, 128, 68), (226, 166, 96), (255, 222, 156)]
    return [[tuple(min(255, c * (1 + amp * (k / 7 + 0.3) * math.sin(2 * math.pi * f / n))) for c in st[k])
             for k in range(8)] for f in range(n)]


def mom_colours():
    on = [K.lerp((255, 220, 136), (118, 68, 34), (k / 9) ** 0.8) for k in range(10)]
    return on, [K.lerp((40, 21, 16), (31, 16, 13), k / 9) for k in range(10)]


def mom_level(v):
    """The light under her door: how much of each of the 10 steps is lit at level v (0..10)."""
    return [min(1.0, max(0.0, v - k)) for k in range(10)]


def make_runs(t):
    rng = np.random.default_rng(SEED)
    I = {}
    # ---- the game's own: names and counts are fixed
    walk = [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1]
    I["at"] = t.lamprun("at", 8, (255, 250, 150), (9, 13, 34), [[float(k == w) for k in range(8)] for w in walk], 400)
    I["wire"] = t.lamprun("wire", 16, (210, 255, 255), WIRE_OFF,
                          [[max(0.0, 1 - abs(k - f) / (3.0 if k < f else 1.0)) for k in range(16)]
                           for f in range(-1, 30)], 70)
    I["digits"] = t.lamprun("digits", 3, (255, 214, 104), (58, 36, 20), [[float(k < f) for k in range(3)] for f in range(5)], 700)
    I["spin"] = t.lamprun("spin", 6, STEEL, STEEL, [[1.0] * 6], 110)
    t.runs["spin"].update(frames=K.rotate(STEEL, 1), ms=190)
    pat = irregular(rng, 9, 40, 0.75, (6, 20), 0)
    I["roof"] = t.lamprun("roof", 9, [(255, 200, 96), (255, 184, 78), (250, 214, 130)] * 3, [(17, 22, 44)] * 9, pat.tolist(), 420)
    I["birds"] = t.lamprun("birds", 3, (214, 226, 244), BIRD_OFF, [[1, 1, 1]] * 9 + [[1, 0, 1]] * 3 + [[1, 1, 1]] * 6 + [[0, 1, 1]] * 3, 420)
    on, off = mom_colours()
    I["mom"] = t.lamprun("mom", 10, on, off, [mom_level(2.6 + 0.5 * math.sin(f / 16 * 2 * math.pi)) for f in range(16)], 150)
    I["gate"] = t.lamprun("gate", 1, (222, 164, 100), (12, 7, 8), [[1.0]], 1000)
    I["catbed"] = t.lamprun("catbed", 1, CAT, CUSHION, [[1.0]], 1000)
    I["catpost"] = t.lamprun("catpost", 1, CAT, (0, 0, 0), [[0.0]], 1000)
    I["modem"] = t.lamprun("modem", 1, (110, 255, 140), (18, 52, 34), [[0.5 + 0.5 * math.cos(f / 8 * 2 * math.pi)] for f in range(8)], 90)
    I["blocks"] = t.lamprun("blocks", 8, (110, 255, 140), (10, 28, 30), [[float(k < f) for k in range(8)] for f in range(10)], 520)
    I["doors"] = t.lamprun("doors", 3, [(90, 240, 255), (255, 214, 70), (110, 255, 130)], [(22, 44, 56), (52, 42, 22), (20, 50, 34)],
                           [[1, .15, .15], [1, .15, .15], [.15, 1, .15], [.15, 1, .15], [.15, .15, 1], [.15, .15, 1]], 260)
    I["trunk"] = t.lamprun("trunk", 1, (255, 90, 60), (62, 20, 24), [[1.0], [0.0]], 480)
    I["carrier"] = t.lamprun("carrier", 1, (255, 72, 58), (34, 16, 34), [[1.0]] * 5 + [[0.1]] * 14, 300)
    # ---- free
    I["plasma"] = t.run("plasma sky", 18, flow(18, PLASMA, sub=2), 85)
    pat = np.ones((96, 7), np.float32)
    for a_, b_, k in ((10, 12, 0), (13, 14, 0), (50, 51, 1), (30, 31, 5), (32, 35, 5), (70, 71, 6), (72, 73, 6)):
        pat[a_:b_, k] = 0.25
    pat[:, 2] = 0.72 + 0.28 * np.sin(np.arange(96) / 96 * 2 * math.pi * 3)
    pat[:, 3] = 0.5 + 0.5 * np.cos(np.arange(96) / 96 * 2 * math.pi * 6)
    pat[:, 4] = (np.arange(96) % 24 < 17)
    I["neon"] = t.run("neon signs", 7, lampframes(NEON, dimmed(NEON, 0.2), pat), 90, "lamp")
    I["cwin"] = t.run("city windows", 8, lampframes(CWIN, dimmed(CWIN, 0.2, (8, 6, 22)), irregular(rng, 8, 64, 0.62)), 130, "lamp")
    I["bump"] = t.run("callers", 6, flow(6, BUMP, sub=2), 60)
    I["portal"] = t.run("doorways", 6, flow(6, PORTAL, sub=2), 75)
    I["letters"] = t.run("falling letters", 8, bits([0.03, 0.03, 0.06, 0.12, 0.24, 0.45, 1.0, 0.03], (120, 240, 236), (10, 24, 50)), 110)
    I["rain"] = t.run("rain", 8, bits([0, 0, 0, 0.10, 0.25, 0.45, 0.8, 0.36], (140, 176, 228), (12, 19, 44)), 45)
    bc = []
    for f in range(20):
        v = max(0.0, math.cos((f / 20) * 2 * math.pi)) ** 1.5
        bc.append([K.lerp((70, 8, 14), (255, 84, 60), v), K.lerp((18, 22, 56), (130, 26, 40), v), K.lerp((16, 25, 57), (62, 20, 50), v)])
    I["beacon"] = t.run("beacon", 3, bc, 90)
    I["bits"] = t.run("bits on the wires", 6, bits([0, 0.05, 0, 0.12, 0.4, 1], (110, 200, 240), (26, 40, 80)), 120)
    I["led"] = t.run("modem lights", 8, leds(leds_online(rng)), 80, "lamp")
    I["lamp"] = t.run("lamp glow", 8, lamp_frames(0.055), 120)
    I["clock"] = t.run("clock", 1, [[(255, 90, 64)], [(50, 12, 12)]], 500)
    I["zzz"] = t.run("asleep", 1, [[K.lerp((52, 28, 20), (228, 200, 150), (0.5 - 0.5 * math.cos(f / 16 * 2 * math.pi)) ** 1.5)] for f in range(16)], 150)
    return I


# ================================================================== the city
HANDLES = ["RAVEN", "NULL", "ORBIT", "KIWI"]
AT = ["...#######...", ".##.......##.", "##...###...##", "#...##.##...#", "#..##..##...#", "#..##..##..##", "#...########.", "##...........",
      ".##.......##.", "...#######..."]


def pix(rows, ch="#"):
    return np.array([[c == ch for c in r] for r in rows])


def city(A, I, rng):
    """Text-mode: every shape sits on a grid of 4 x 4 half blocks. All of it is flat but the tower."""
    sl = A.win(5, 4, 316, 160)
    gx, gy = np.arange(sl[1].start, sl[1].stop) // 4 * 4 + 2.0, np.arange(sl[0].start, sl[0].stop) // 4 * 4 + 2.0
    X, Y = np.meshgrid(gx, gy * ASP)
    p = (np.sin(X / 34 + 1.2 * np.sin(Y / 40)) + np.sin(Y / 23 + 0.8 * np.sin(X / 52)) +
         np.sin((X + Y) / 47 + 0.6) + 0.9 * np.sin(np.hypot(X - 190, Y + 30) / 26))
    cell = np.random.default_rng(8).random((44, 80)).astype(np.float32)
    cell = np.repeat(np.repeat(cell, 4, 0), 4, 1)[:X.shape[0], :X.shape[1]]
    v = (p * 0.27 + 4) * 18 + 2.0 * (cell - 0.5)             # each character a little off its neighbours: line noise finds it
    A.a[sl] = col("violet", 1)
    thr = np.floor(bayer(sl) * 4) / 4
    A.lb[sl] = I["plasma"] + (np.floor(v).astype(int) + (np.floor((v % 1) * 4) / 4 > thr)) % 18

    def windows(x0, y0, x1, y1, ramp, style, dens):
        for y in range(y0, y1 - 2, 6 if style != 1 else 5):
            for x in range(x0, x1 - 1, 4):
                u = rng.random()
                w, h = (3, 2) if style == 1 else (2, 3)
                A.rect(x, y, x + w, y + h, col(ramp, 0 if u < 0.55 else 2))
                if u > 1 - dens * (0.6 if style == 1 else 1):
                    A.labrect(x, y, x + w, y + h, I["cwin"] + int(rng.integers(8)))

    def shade(x0, y0, x1, y1, c, k):
        """A shade block: k quarters of the pixels, in the fixed pattern of the character."""
        sl_ = A.win(x0, y0, x1, y1)
        A.put(sl_, bayer(sl_) < k / 4, c)

    base = 153

    def bld(x0, x1, top, ramp, style=0, dens=0.35, far=False):
        A.rect(x0, top, x1, base, col(ramp, 0 if far else 1))
        shade(x1 - (x1 - x0) // 3, top, x1, base, col("black" if far else ramp, 0), 2)
        A.rect(x1 - 2, top, x1, base, col("violet", 0))
        A.rect(x0, top, x0 + 1, base, col(ramp, 1 if far else 2))
        A.rect(x0, top, x1 - 1, top + 1, col(ramp, 1 if far else 3))
        windows(x0 + 4, top + 5, x1 - 3, base - 3, ramp, style, dens)

    x = 28
    while x < 290:                                            # the far skyline, low and dim, then the near one
        w = int(rng.integers(3, 7)) * 4
        bld(x, x + w, 4 * int(rng.integers(25, 32)), ["violet", "violet", "cyan", "magenta"][rng.integers(4)],
            int(rng.integers(2)), 0.14, far=True)
        x += w
    near = [(32, 48, 112, "magenta", 0), (48, 64, 96, "cyan", 1), (64, 84, 116, "violet", 0), (120, 140, 108, "cyan", 0),
            (92, 120, 124, "magenta", 1), (180, 200, 112, "violet", 1), (200, 228, 124, "cyan", 0), (232, 252, 108, "magenta", 0),
            (252, 272, 92, "violet", 1), (272, 288, 116, "cyan", 1)]
    for k, (x0, x1, top, ramp, style) in enumerate(near):
        bld(x0, x1, top, ramp, style)
        u = (1, 9, 2, 0, 9, 2, 1, 0, 9, 1)[k]
        if u == 0:                                           # a stepped penthouse
            A.rect(x0 + 4, top - 4, x1 - 8, top, col(ramp, 1))
            A.rect(x0 + 4, top - 4, x1 - 8, top - 3, col(ramp, 2))
        elif u == 1:                                         # a mast
            A.rect(x0 + 6, top - 14, x0 + 7, top, col(ramp, 2))
            for q in (0, 4, 8):
                A.rect(x0 + 5 - q // 4, top - 11 + q, x0 + 8 + q // 4, top - 10 + q, col(ramp, 2))
        elif u == 2:                                         # a tank
            A.rect(x1 - 10, top - 6, x1 - 4, top - 1, col(ramp, 1))
            A.rect(x1 - 10, top - 6, x1 - 4, top - 5, col(ramp, 3))
    for x0, y0, s, n in ((49, 85, "BBS", 0), (252, 81, "ANSI", 1)):   # roof signs
        w = 4 * len(s) + 3
        A.rect(x0, y0, x0 + w, y0 + 9, col("black", 0))
        A.rect(x0, y0, x0 + w, y0 + 1, col("violet", 3))
        A.text(x0 + 2, y0 + 2, s, None, label=I["neon"] + n)

    # the mast over the tower, and what it sends: flat, and thin
    A.rect(160, 20, 161, 57, col("violet", 3))
    for y, w in ((27, 3), (34, 5), (42, 7)):
        A.rect(160 - w, y, 161 + w, y + 1, col("violet", 3))
    A.labrect(159, 17, 162, 20, I["neon"] + 3)
    sl_ = A.win(120, 9, 201, 44)
    X, Y = A.grid(sl_)
    q = np.hypot(X - 160.5, Y - 18.5 * ASP)
    for k, r in enumerate((9, 15, 21, 27)):
        A.lb[sl_][(np.abs(q - r) < 0.7) & (np.abs(X - 160.5) > np.abs(Y - 18.5 * ASP) * 1.1)] = I["portal"] + (2 * k) % 6
    # the loop: a dotted line round the tower
    pts = [(131, 146)] + [(160.5 - 29.5 * math.cos(math.radians(a)), 76 - 30 * math.sin(math.radians(a))) for a in range(0, 181, 12)] + [(190, 146)]
    sl_ = A.win(126, 40, 196, 148)
    d, s = E.pline_st(*A.grid(sl_), [E.T(p) for p in pts])
    A.put(sl_, d < 1.4, col("violet", 0), 0.7)
    m = (d < 0.8) & (np.mod(s, 6) < 2.6)
    A.lb[sl_][m] = I["bits"] + (np.floor(s / 6).astype(int) % 6)[m]

    # the sysop's tower, the one building the ball meets
    poly = [(146, 74), (160, 58), (174, 74), (174, 128), (146, 128)]
    A.poly(poly, col("violet", 2))
    sl_ = A.win(146, 58, 175, 129)
    X, Y = A.grid(sl_)
    ins = E.sd_poly(X, Y, [E.T(p) for p in poly]) < 0
    A.put(sl_, ins & (X > 162) & (bayer(sl_) < 0.5), col("violet", 1))
    A.put(sl_, ins & (Y / ASP < 73) & (np.mod(np.floor(Y / ASP), 3) < 1), col("violet", 3))
    A.rect(148, 73, 173, 74, col("violet", 4))
    for y in range(76, 117, 5):
        for x in (149, 169):
            A.rect(x, y, x + 3, y + 3, col("violet", 0))
            if rng.random() < 0.7:
                A.labrect(x, y, x + 3, y + 3, I["cwin"] + int(rng.integers(8)))
    A.rect(154, 75, 167, 116, col("black", 0))
    A.rect(153, 75, 154, 116, col("violet", 4))
    A.rect(167, 75, 168, 116, col("violet", 3))
    for k, ch in enumerate("SYSOP"):
        A.text(158, 76 + 8 * k, ch, None, F5, label=I["neon"] + 2)
    A.rect(148, 117, 173, 126, col("black", 0))
    A.text(160, 119, "DOORS", None, F3, centre=True, label=I["doors"] + 1)

    # the street and the plaza: a wet grid in perspective, with the city's light in it
    sl = A.win(8, base, 312, 256)
    X, Y = A.grid(sl)
    A.a[sl] = col("violet", 0)
    A.lb[sl] = 0
    ys = (np.arange(sl[0].start, sl[0].stop) - base).astype(np.float32)
    src = np.clip(base - 1 - (ys * 1.6).astype(int), 40, base - 1)
    ref, lbr = A.a[src][:, sl[1]], A.lb[src][:, sl[1]]
    ref = np.where((lbr >= I["cwin"])[..., None], col("cyan", 2), ref)
    rip = ((np.arange(sl[0].start, sl[0].stop) % 3) != 0)[:, None, None]
    f_ = np.clip(1 - ys / 60.0, 0, 1)[:, None, None]
    A.a[sl] = A.a[sl] * (1 - 0.5 * f_ * rip) + ref * 0.5 * f_ * rip
    depth = (Y - 136 * ASP) / (60 * ASP)
    vx = np.abs(np.mod((X - 160) / np.maximum(depth, 0.2) + 14, 28) - 14) * depth
    hz = np.abs(np.mod(7.0 / np.maximum(depth, 0.2) + 0.5, 1) - 0.5) * depth * depth * 11
    away = E.smooth(236, 200, Y / ASP)                        # flags of two shades, going out into the dark
    fu = np.floor((X - 160) / np.maximum(depth, 0.2) / 28 + 0.5) + np.floor(7.0 / np.maximum(depth, 0.2) + 0.5)
    A.put(sl, (np.mod(fu, 2) < 1) * away * (depth > 0.35), col("violet", 1), 0.62)
    A.put(sl, np.clip(1.0 - np.minimum(vx, hz) * 1.2, 0, 1), col("magenta", 2), 0.5)
    qx, qy = (X - 160.5) / 1.0, (Y - 198 * ASP) * 2.3         # a rose let into the middle: rings, eight points
    q, th = np.hypot(qx, qy), np.arctan2(qy, qx)
    A.put(sl, q < 44, col("violet", 0), 0.75)
    A.put(sl, (np.abs(q - 41) < 1.6) | (np.abs(q - 35) < 0.9), col("violet", 2), 0.9)
    star = q < 13 + 20 * np.abs(np.cos(th * 2)) ** 6 + 8 * np.abs(np.sin(th * 2)) ** 10
    A.put(sl, star, col("violet", 1), 0.95)
    A.put(sl, star & (np.mod(th * 4 / math.pi, 1) < 0.5), col("violet", 2), 0.9)
    A.put(sl, (q > 36) & (q < 40) & (np.mod(th * 20 / math.pi, 1) < 0.35), col("magenta", 1), 0.8)
    A.put(sl, q < 7, col("violet", 0))
    A.put(sl, q < 4.5, col("magenta", 2), 0.8)
    f = np.clip((Y / ASP - 172) / 40, 0, 1)                   # the light of the doors, down the middle
    A.put(sl, (np.abs(X - 160.5) < 10 + 26 * f) * (Y / ASP > 172) * (1 - f) ** 1.5, col("violet", 3), 0.30)
    for x, y, rx, ry in ((74, 181, 17, 3.6), (107, 191, 10, 2.4), (238, 184, 19, 4.0), (203, 178, 9, 2.0), (42, 176, 9, 1.8)):
        s_ = A.win(x - rx - 2, y - ry - 2, x + rx + 3, y + ry + 3)          # puddles, with the sky in them
        Xp, Yp = A.grid(s_)
        yp = Yp / ASP
        e = np.hypot((Xp - x) / rx, (yp - y) / ry) + 0.13 * np.sin(Xp * 0.55 + y) + 0.08 * np.sin(Xp * 1.3)
        A.put(s_, e < 1.0, col("violet", 0))
        A.put(s_, (e >= 0.86) & (e < 1.12) & (yp > y), col("violet", 3), 0.75)
        up = np.clip(150 - (yp - 150).astype(int) * 3 - 40, 12, 60).astype(int)
        w = A.lb[up, np.clip(Xp.astype(int), 8, 311)]
        ok = (e < 0.88) & (w >= I["plasma"]) & (w < I["plasma"] + 18) & (np.floor(yp).astype(int) % 2 == 0)
        A.lb[s_][ok] = w[ok]

    def portal(x0, y0, x1, y1, cx, cy):
        """A door in the floor: square rings going in, and its light on the wet ground."""
        s_ = A.win(x0, y0, x1, y1)
        X, Y = A.grid(s_)
        q = np.maximum(np.abs(X - cx) / (x1 - x0), np.abs(Y - cy * ASP) / ((y1 - y0) * ASP)) * 1.5
        A.lb[s_] = I["portal"] + np.floor(6 * np.log(np.maximum(q, 0.09)) / math.log(6.0)).astype(int) % 6
    portal(9, 109, 28, 140, 13, 125)
    portal(292, 109, 311, 140, 307, 125)
    A.poly([(149, 131), (172, 131), (177, 153), (144, 153)], col("violet", 0))
    A.poly([(150, 147), (171, 147), (175, 153), (146, 153)], col("violet", 3), 0.55)
    portal(150, 131, 171, 147, 160.5, 139)
    for x0, x1, s, n in ((11, 42, "FILES", 0), (283, 310, "CHAT", 2)):
        A.rect(x0, 91, x1, 101, col("black", 0))
        A.rect(x0, 91, x1, 92, col("violet", 3))
        A.text((x0 + x1) // 2, 93, s, None, F5, centre=True, label=I["doors"] + n)
    for x, m in ((32, ["..#", ".##", "###", ".##", "..#"]), (286, ["#..", "##.", "###", "##.", "#.."])):
        A.rect(x - 1, 121, x + 4, 128, col("black", 0))
        A.lab(x, 122, pix(m), I["doors"] + (0 if x < 99 else 2))
    # the download, block by block
    A.rect(12, 144, 55, 153, col("black", 0))
    A.rect(12, 144, 55, 145, col("cyan", 1))
    for k in range(8):
        A.labrect(14 + 5 * k, 146, 18 + 5 * k, 152, I["blocks"] + k)

    # the lines between the callers: box drawing, right angles only
    c0, c1, c2, c3 = [(int(c["x"]), int(c["y"])) for c in L["circles"] if c["id"] == "caller"]
    for (x0, y0), (x1, y1) in ((c0, c2), (c1, c3)):
        for d in (0, 2):
            A.rect(min(x0, x1) + d, y0 + d, max(x0, x1) + 1, y0 + 1 + d, col("cyan", 2))
            A.rect(x1 + d, y0 + d, x1 + 1 + d, y1, col("cyan", 2))
    for (x, y), s in zip((c0, c1, c2, c3), HANDLES):
        w = len(s) * 4 + 3
        A.rect(x - w // 2, y + 13, x - w // 2 + w, y + 21, col("black", 0))
        A.rect(x - w // 2, y + 20, x - w // 2 + w, y + 21, col("cyan", 1))
        A.text(x - w // 2 + 2, y + 14, s, None, label=I["neon"] + 6)

    # the @'s street: a wet road in front of the city, one row of a text screen high. Its asphalt is one
    # colour wherever the @ may stand; the city's lights lie in it between those places
    A.ink(8, 155, 312, 171, "night1")
    for x in range(10, 310):
        A.ink(x, 154, x + 1, 155, "violet1" if x % 8 == 1 else "violet3" if x % 8 in (2, 3) else "violet2")
        A.ink(x, 155, x + 1, 156, "violet0" if x % 8 == 1 else "violet1")
        A.ink(x, 170, x + 1, 171, "violet0" if x % 8 == 5 else "violet2" if x % 8 in (6, 7) else "violet1")
        A.ink(x, 171, x + 1, 172, "violet0")
    A.ink(10, 156, 310, 157, "night0")
    A.ink(10, 169, 310, 170, "night0")
    stand = np.zeros((H, W), bool)
    for k in range(8):
        stand[157:167, 70 + 24 * k - 6:70 + 24 * k + 7] = True
    q = tone(*np.meshgrid(np.arange(W) // 2, np.arange(H)))
    for y in range(157, 169):
        for x in range(10, 310):
            if not stand[y, x] and (q[y, x] < 0.07 or q[y, x] > 0.95):
                A.ink(x, y, x + 1, y + 1, "night0" if q[y, x] < 0.5 else "night2")
    ramps = {x: r for x0, x1, _, r, _ in near for x in range(x0, x1)}
    for x in range(12, 309):
        u = tone(x * 3.0, 9.0)
        if u < 0.42:
            continue
        c = ramps.get(x, "violet")
        for y in range(157, 169):
            f = (y - 157) / 12
            if stand[y, x] or y % 4 == 3 or tone(x // 2, y * 2.0) < f * 0.8:
                continue
            A.ink(x, y, x + 1, y + 1, c + ("2" if u > 0.80 and c != "cyan" or u > 0.92 else "1"))
    for x in (58, 60, 83, 107, 130, 179, 204, 226, 252, 270, 296, 30):     # the brightest windows, still winking in the wet
        i = I["cwin"] + int(rng.integers(8))
        for y in range(157, 169 - x % 3):
            if y % 4 != 3 and not stand[y, x] and tone(x, y * 3.0) > 0.25:
                A.lb[y, x] = i
    for x in (150, 153, 156, 159):                            # a crossing, from the doors to the plaza
        A.ink(x, 158, x + 2 - (x == 159), 168, "violet2")
        A.ink(x, 158, x + 1, 168, "violet3", 0.5)
    for x in (16, 40, 253, 277):                              # the lane, where the @ does not go
        A.ink(x, 162, x + 8, 163, "night5")
    m = pix(AT)
    for k in range(8):
        A.lab(70 + 24 * k - 6, 157, m, I["at"] + k)


def callers(t, I):
    """The bumpers: a node in a ring of light, a screen in the middle of each."""
    for c in L["circles"]:
        if c["id"] != "caller":
            continue
        k, b = c["n"], (c["x"], c["y"])
        sl = E.bwin([b], 17)
        r = np.hypot(E.XM[sl] - b[0], E.YM[sl] - b[1] * ASP)
        t.paint(sl, E.aa(r - 12), col("violet", 0), cover=True)
        t.lab[E.bwin([b], 14, "w")][np.hypot(E.XW[E.bwin([b], 14, "w")] - b[0], E.YW[E.bwin([b], 14, "w")] - b[1] * ASP) < 13] = 0
        t.metal(sl, np.abs(r - 12.0) - 1.0, top=0.95, bevel=1.0, ao=0.8)
        t.flush_walls()
        w = E.bwin([b], 13, "w")
        q = np.hypot(E.XW[w] - b[0], E.YW[w] - b[1] * ASP)
        v = np.floor((q - 5) / 1.1 + k * 1.5).astype(int)
        t.label(w, (q > 5.4) & (q < 10.9), I["bump"] + (5 - v % 6))
        t.paint(sl, E.aa(r - 5.2), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(r - 4.4), rc("wall", 0.95 - 0.08 * (E.XM[sl] - b[0] + E.YM[sl] - b[1] * ASP + 5)))
        t.text(b[0], b[1] - 2, "%d" % (k + 1), col("magenta", 1), F3, centre=True)


def fence(A, x0, x1, y):
    for x in range(x0, x1, 4):
        A.rect(x, y - 7, x + 2, y + 1, col("night", 4))
        A.rect(x, y - 7, x + 1, y + 1, col("night", 5))
        A.rect(x, y - 8, x + 1, y - 7, col("night", 6))
    A.rect(x0, y - 5, x1, y - 4, col("night", 3))


def house(A, I, rng, x0, x1, base, wallh, roofh, rr, gable=None, chim=None, door=None):
    """A house from the street: siding, a shingled roof wet with rain, a gable end, lit windows."""
    top = base - wallh
    if chim:
        A.rect(chim, top - roofh - 5, chim + 6, top - 4, col("red", 0))
        A.rect(chim, top - roofh - 5, chim + 2, top - 4, col("red", 1), 0.6)
        A.rect(chim - 1, top - roofh - 6, chim + 7, top - roofh - 4, col("roof", 3))
        for k in range(5):
            A.disc(chim + 4 + 2.2 * k, top - roofh - 9 - 3.4 * k, 1.6 + 0.6 * k, col("night", 5), 0.34 - 0.05 * k)

    def siding(a, b, t, bt, al=1.0):
        for y in range(t, bt):
            A.rect(a, y, b, y + 1, col("night", 3 if (y - t) % 3 else 1), al)
        A.rect(a, t, a + 1, bt, col("night", 5))
        A.rect(b - 1, t, b, bt, col("night", 1))

    def shingles(pts, ytop, ybot, xa):
        s_ = A.win(min(p[0] for p in pts) - 1, ytop - 1, max(p[0] for p in pts) + 1, ybot + 1)
        X, Y = A.grid(s_)
        m = np.clip(0.5 - E.sd_poly(X, Y, [E.T(p) for p in pts]), 0, 1)
        yy = (Y / ASP - ytop)
        row = np.floor(yy / 3).astype(int)
        xx = X + (row % 2) * 2.5
        cellv = np.modf(np.sin(np.floor(xx / 5) * 12.9 + row * 78.2) * 437.5)[0]
        v = 0.34 + 0.16 * cellv - 0.10 * E.smooth(xa, xa + 40, X)
        v = np.where((yy % 3) >= 2, v - 0.24, v + 0.06)
        v = np.where(np.mod(xx, 5) < 1, v - 0.16, v)
        hi = 0.42 if rr == "night" else 0.8
        lo = 0.36 if rr == "night" else 0.40
        A.put(s_, m, rc(rr, lo + hi * (v - 0.2)))

    siding(x0 + 2, x1 - 2, top, base)
    A.rect(x0 + 2, top, x1 - 2, top + 2, col("night", 0))
    ridge = top - roofh
    shingles([(x0 + 7, ridge), (x1 - 7, ridge), (x1 + 2, top), (x0 - 2, top)], ridge, top, x0)
    lamps_ = []
    A.rect(x0 + 7, ridge - 1, x1 - 7, ridge, col(rr, 6 if rr == "night" else 3))
    A.rect(x0 - 2, top, x1 + 2, top + 1, col("wall", 1))
    A.line([(x0 + 7, ridge), (x0 - 2, top)], col(rr, 5 if rr == "night" else 3), 0.2)

    def window(x, y, w=6, h=7):
        lit = rng.random() < 0.80
        if lit:
            lamps_.append((x, y, w, h))
        A.glow(x + w / 2, y + h / 2, 8, (1, 0.66, 0.25), 0.14 * lit)
        A.rect(x - 1, y - 1, x + w + 1, y + h + 1, col("beige", 2))
        A.rect(x - 1, y + h + 1, x + w + 2, y + h + 2, col("night", 0))
        A.rect(x, y, x + w, y + h, col("amber", 0) if lit else col("night", 1))
        A.rect(x + w // 2, y, x + w // 2 + 1, y + h, col("wood", 2))
        A.rect(x, y + h // 2, x + w, y + h // 2 + 1, col("wood", 2))

    if gable:
        a, b = gable
        m_ = (a + b) / 2
        gt = top - int((b - a) * 0.52)
        siding(a, b, top - 2, base)
        s_ = A.win(a - 2, gt - 1, b + 2, top + 2)
        X, Y = A.grid(s_)
        inside = np.clip(0.5 - E.sd_poly(X, Y, [E.T((a, top)), E.T((m_, gt)), E.T((b, top))]), 0, 1)
        A.put(s_, inside, col("night", 3))
        A.put(s_, inside * (np.mod(Y / ASP, 3) < 1), col("night", 1))
        A.line([(a - 2, top + 1), (m_, gt - 1)], col("wall", 3), 0.55)
        A.line([(m_, gt - 1), (b + 2, top + 1)], col("wall", 1), 0.55)
        window(int(m_ - 2), int(top - (b - a) * 0.52 * 0.42) - 2, 4, 5)
        window(int(m_ - 6), top + 5, 5, 7)
        window(int(m_ + 1), top + 5, 5, 7)
    for x in range(x0 + 7, x1 - 11, 12):
        if gable and gable[0] - 9 < x < gable[1] + 2 or door and abs(x - door) < 9:
            continue
        window(x, top + 5)
    if door:
        A.rect(door - 1, base - 13, door + 7, base, col("beige", 1))
        A.rect(door, base - 12, door + 6, base, col("red", 1))
        A.rect(door, base - 12, door + 1, base, col("red", 2))
        A.rect(door + 4, base - 6, door + 5, base - 5, col("amber", 2))
        A.rect(door + 8, base - 12, door + 10, base - 10, col("amber", 3))
        A.glow(door + 9, base - 11, 9, (1, 0.7, 0.3), 0.5)
        lamps_.append((door + 8, base - 12, 2, 2))
    return lamps_


def relight(A, wins, k=0):
    """After the haze: a window is the last thing the rain takes away."""
    for x, y, w, h in wins:
        A.glow(x + w / 2, y + h / 2, 7, (1, 0.62, 0.22), 0.13)
        if w < 3:
            A.ink(x, y, x + w, y + h, "amber1")
            continue
        A.ink(x, y, x + w, y + h, "amber0")
        A.ink(x, y, x + w, y + h, "amber1", 0.35 if k else 0.15)
        A.ink(x + w // 2, y, x + w // 2 + 1, y + h, "wood1")
        A.ink(x, y + h // 2, x + w, y + h // 2 + 1, "wood1")


def water_tower(A, I, x, y):
    """The tank's middle at (x, y); its legs stand behind the far houses."""
    leg = 390
    for dx, c in ((-11, 6), (11, 3), (-4, 4), (5, 4)):
        A.line([(x + dx, y + 9), (x + dx * 1.35, leg)], col("night", c), 0.4)
    for k, yy in enumerate(range(y + 16, leg - 6, 15)):
        w = 11.4 + 0.9 * k
        A.line([(x - w, yy), (x + w + 1, yy + 14)], col("night", 4), 0.0, 0.8)
        A.line([(x + w, yy), (x - w - 1, yy + 14)], col("night", 4), 0.0, 0.8)
        A.line([(x - w - 0.5, yy + 14), (x + w + 0.5, yy + 14)], col("night", 5), 0.15)
    A.rect(x - 1, y + 9, x + 2, leg, col("night", 3))         # the riser
    s_ = A.win(x - 17, y - 24, x + 18, y + 16)
    X, Y = A.grid(s_)
    u = (X - x) / 15.0
    sh = 0.92 - 0.46 * np.clip(u * 0.9 + 0.35, 0, 1) - 0.25 * E.smooth(-0.75, -1.0, u)
    yy = Y / ASP
    A.put(s_, (np.abs(u) <= 1) & (yy > y - 11) & (yy < y + 6), rc("night", sh))
    bowl = np.hypot(u, (yy - (y + 6)) / 6.0)
    A.put(s_, (bowl < 1) & (yy >= y + 6), rc("night", sh - 0.22))
    A.put(s_, (np.abs(u) * 11 < (yy - (y - 21))) & (yy < y - 11) & (yy > y - 21), rc("night", sh + 0.10))
    A.put(s_, (np.abs(u) <= 1) & (np.abs(yy - (y - 10.5)) < 0.6), col("night", 7))
    for dx in (-10, -5, 0, 6, 11):
        A.rect(x + dx, y - 10, x + dx + 1, y + 6, col("night", 3), 0.55)
    A.rect(x - 17, y + 6, x + 18, y + 7, col("night", 6))     # the catwalk
    A.rect(x - 17, y + 2, x + 18, y + 3, col("night", 5), 0.8)
    for dx in range(-17, 18, 5):
        A.rect(x + dx, y + 2, x + dx + 1, y + 7, col("night", 5))
    for yy_ in (y - 5, y - 1):
        A.rect(x - 14, yy_, x + 15, yy_ + 1, col("night", 2), 0.55)
    # the beacon
    s_ = A.win(x - 14, y - 40, x + 15, y - 12)
    X, Y = A.grid(s_)
    q = np.hypot(X - x - 0.5, Y - (y - 24) * ASP)
    by = bayer(s_)
    dark = (A.a[s_] @ np.array([0.3, 0.59, 0.11], np.float32)) < 0.24
    A.lb[s_][(q < 13) & dark & ((13 - q) / 6 > by)] = I["beacon"] + 2
    A.lb[s_][(q < 6.5) & dark & ((7.5 - q) / 3.5 > by)] = I["beacon"] + 1
    A.rect(x, y - 23, x + 1, y - 20, col("night", 5))
    A.labrect(x - 1, y - 26, x + 2, y - 23, I["beacon"])


# ================================================================ the bedroom
def grain(n1, n2, n3):
    """Boards seen from above: long rings, pores, a seam every 34 lines."""
    X, Y = E.XW, E.YW
    board = np.floor((Y / ASP - 530) / 37)
    off = np.modf(np.sin(board * 91.7) * 43.3)[0]
    ring = Y * 0.42 + 9 * n1 + 5 * np.sin(X / 60 + off * 9) + off * 30
    g = 0.5 + 0.5 * np.sin(ring * 1.25 + 7 * n2)
    v = 0.50 + 0.20 * (g - 0.5) + 0.26 * (n3 - 0.5) + 0.07 * off
    seam = np.mod(Y / ASP - 530, 37)
    v = np.where(seam < 1, v - 0.30, np.where(seam < 2, v + 0.08, v))
    return v


# ================================================================== the town
SAG = lambda x: 329 + 0.2 * (x - 116) - 0.00825 * (x - 116) * (x - 156)     # noqa: E731  the wire the birds are on
POLES = (89, 213)
MOON = (47, 270)


def backdrop(A, I, rng, n1, n2):
    """Everything behind: sky, moon, hills, far streets, poles, rain. Dark, blue, soft."""
    y0, y1 = 206, 482
    sl = A.win(8, y0, 312, y1)
    X, Y = A.grid(sl)
    yl = Y / ASP
    g = 0.09 + 0.30 * E.smooth(250, 400, yl) + 0.24 * (n1[sl] - 0.5)
    fade = E.smooth(214, 244, yl)
    A.put(sl, fade, rc("night", g))
    cl = E.smooth(0.50, 0.74, n2[sl]) * E.smooth(244, 262, yl) * E.smooth(400, 350, yl)
    A.put(sl, cl * 0.40, col("night", 4), keep=True)

    mx, my = MOON                                             # the moon, behind its cloud
    A.glow(mx, my, 34, (0.42, 0.58, 0.95), 0.30)
    A.glow(mx, my, 18, (0.6, 0.72, 1.0), 0.22)
    sm = A.win(mx - 14, my - 14, mx + 14, my + 14)
    Xm, Ym = A.grid(sm)
    q = np.hypot(Xm - mx, Ym - my * ASP)
    lit = np.clip(0.98 - 0.035 * (Xm - mx) - 0.03 * (Ym - my * ASP) - 0.35 * E.smooth(8, 12, q), 0.35, 0.95)
    A.put(sm, np.clip(0.5 + 11.5 - q, 0, 1), rc("night", lit))
    for cx_, cy_, r in ((-4, -3, 2.8), (3, 2, 3.4), (-3, 5, 1.9), (5, -5, 1.6), (0, -8, 1.3), (-7, 2, 1.2)):
        A.disc(mx + cx_, my + cy_ / ASP, r, col("night", 5), 0.7)
        A.disc(mx + cx_ + 0.6, my + (cy_ + 0.7) / ASP, r - 0.8, col("night", 6), 0.7)
    for y, a_, b_, al in ((275, 30, 54, 0.75), (278, 38, 68, 0.85), (281, 34, 50, 0.6), (264, 46, 78, 0.45), (261, 60, 86, 0.3)):
        A.line([(a_, y), (b_, y)], col("night", 4), 0.8, al)
    for _ in range(90):                                       # stars in the gaps of the cloud
        x, y = int(rng.integers(12, 308)), int(rng.integers(246, 360))
        if n2[y, x] < 0.52 and math.hypot(x - mx, y - my) > 20:
            A.rect(x, y, x + 1, y + 1, col("night", int(rng.integers(5, 8))), 0.8)

    # the far hills, with the lights of the next town
    for k, (yb, amp, c) in enumerate(((372, 9, col("night", 2)), (388, 7, col("night", 1)))):
        xs = np.arange(10, 311)
        top = yb + amp * np.sin(xs / (23.0 + 5 * k) + k * 2 + 1) + 3 * np.sin(xs / 7.0 + k)
        for x, t_ in zip(xs, top):
            A.rect(x, int(t_), x + 1, 442, c)
            A.rect(x, int(t_), x + 1, int(t_) + 1, col("night", 4 - k), 0.8)
        for _ in range(30):
            x = int(rng.integers(12, 308))
            y = int(top[x - 10]) + int(rng.integers(2, 9))
            A.rect(x, y, x + 1, y + 1, col("amber", int(rng.integers(0, 2))), 0.8)
    was = A.a.copy()
    water_tower(A, I, 262, 300)
    A.a[250:392, 230:296] += (was[250:392, 230:296] * 0.6 + col("night", 2) * 0.4 - A.a[250:392, 230:296]) * 0.42

    def tree(x, y, h, near=False):
        """A fir: tiers of branches, wet on the side the moon is."""
        A.rect(x, y - 4, x + 2, y + 1, col("roof", 0))
        for k in range(h):
            w = 1 + (k % 6) * 0.8 + k * 0.17
            yy = y - h - 2 + k
            A.rect(x + 1 - w, yy, x + 1 + w, yy + 1, col("moss" if near else "night", (0 if (k % 6) > 3 else 1) + (not near)))
            A.rect(x + 1 - w, yy, x + 1 - w * 0.3, yy + 1, col("moss", 2) if near else col("night", 3), 0.7)

    def round_tree(x, y, r, near=True):
        """A bare-ish garden tree: a crown of clumps on a thin trunk."""
        A.rect(x, y - 9, x + 1, y + 1, col("roof", 1 if near else 0))
        for dx, dy, q, c in ((0, 0, 1.0, 0), (-0.6, 0.25, 0.62, 0), (0.65, 0.2, 0.6, 0), (-0.35, -0.3, 0.55, 1), (-0.7, 0.1, 0.32, 1),
                             (0.3, -0.1, 0.35, 1), (-0.45, -0.45, 0.22, 2), (0.15, -0.35, 0.16, 2), (-0.8, 0.0, 0.14, 2)):
            A.disc(x + dx * r, y - 9 - r * 0.6 + dy * r, r * q, col("moss" if near else "night", c + (not near)))

    def village(x, base, w, h, rr, wins, side=0):
        """A house too far away for detail: a wall, a roof, a chimney, a light or two."""
        rf = int(w * 0.40)
        A.rect(x, base - h, x + w, base, col("night", 2))
        A.rect(x, base - h, x + 1, base, col("night", 4))
        A.rect(x + w - 3, base - h, x + w, base, col("night", 1))
        A.rect(x + w - 6, base - h - rf - 3, x + w - 4, base - h, col("night", 3))
        for k in range(rf):
            a, b = x - 1 + k // 2 + k % 2, x + w + 1 - k // 2 - k % 2
            A.rect(a, base - h - k - 1, b, base - h - k, col(rr, 2 if rr == "night" else 1 + (k % 2 == 0)))
            A.rect(a, base - h - k - 1, a + 1, base - h - k, col("night", 4))
        A.rect(x - 1 + rf // 2, base - h - rf - 1, x + w + 1 - rf // 2, base - h - rf, col("night", 5))
        A.rect(x, base - h, x + w, base - h + 1, col("night", 0))
        for dx in wins:
            far.append((x + dx, base - h + 2, 2, 3))

    # the next street up: small, soft, a light here and there
    far = []
    for x, b, w, h, rr, wins in ((88, 386, 17, 8, "night", (3, 11)), (109, 380, 13, 7, "roof", (8,)), (171, 382, 14, 7, "night", (3,)),
                                 (188, 388, 17, 8, "roof", (3, 11)), (282, 386, 16, 8, "roof", (4,)), (126, 370, 10, 6, "night", ()),
                                 (158, 371, 9, 6, "roof", (4,))):
        village(x, b, w, h, rr, wins)
    for x, b, h in ((106, 390, 15), (124, 380, 12), (185, 392, 16), (168, 382, 11), (206, 394, 18), (86, 392, 14)):
        tree(x, b, h)
    A.rect(10, 392, 310, 442, col("night", 1), 0.7)
    sl = A.win(8, 350, 312, 442)
    A.a[sl] += (col("night", 2) - A.a[sl]) * 0.42
    relight(A, far)

    # the houses down at the road
    far = house(A, I, rng, 42, 92, 438, 17, 18, "night", gable=(46, 66), chim=80, door=78)
    far += house(A, I, rng, 208, 262, 438, 17, 18, "roof", gable=(238, 259), chim=216, door=222)
    fence(A, 92, 108, 439)
    fence(A, 194, 208, 439)
    fence(A, 262, 294, 439)
    sl = A.win(8, 392, 312, 442)
    A.a[sl] += (col("night", 1) - A.a[sl]) * 0.45
    relight(A, far, 1)

    # what the ball's houses stand on: three terraces of a wet hill, walled with stone, all of it dim
    def bank(x0, x1, y, rise=0.0):
        """The hill itself, under a terrace."""
        for yy in range(int(y), 441):
            f = (yy - y) / 60
            a, b = x0 - 20 * f ** 0.7, x1 + 20 * f ** 0.7
            A.rect(max(10, a), yy, min(310, b), yy + 1, rc("moss", 0.12 + 0.12 * (n1[yy, 100] - 0.5)), 0.55 * (1 - f))

    def grass(x0, x1, yf, d=3):
        """The lawn's edge: tufts over the coping."""
        for x in range(int(x0), int(x1)):
            y = int(round(yf(x)))
            A.ink(x, y, x + 1, y + d, "moss1")
            A.ink(x, y, x + 1, y + 1, "moss2", 0.6)
            if (x * 7) % 5 < 2:
                A.ink(x, y + d, x + 1, y + d + 1 + (x * 3) % 2, "moss1")

    def stones(x0, x1, yf, h):
        """A dry stone wall: courses of three lines, each stone its own shade of night."""
        for x in range(int(x0), int(x1)):
            y = int(round(yf(x)))
            for k in range(h):
                r = k // 4
                q = (x + (r % 2) * 4 + r * 3) // 8
                n = (q * 7 + r * 5) % 5
                c = "night0" if k % 4 == 3 or (x + (r % 2) * 4 + r * 3) % 8 == 0 else ("night2", "roof0", "night2", "night1", "roof1")[n]
                if k % 4 == 0 and c not in ("night0", "night1") and n < 3:
                    c = "night3"
                A.ink(x, y + k, x + 1, y + k + 1, c)

    def hedge(x0, x1, y, h):
        """Clipped box: lumps of leaf, lit along the top."""
        for x in range(int(x0), int(x1)):
            t_ = y - h + (1 if (x * 5) % 7 < 3 else 0) + (1 if x in (int(x0), int(x1) - 1) else 0)
            A.ink(x, t_, x + 1, y, "moss0")
            A.ink(x, t_, x + 1, y, "moss1", 0.5)
            A.ink(x, t_, x + 1, t_ + 1, "moss2", 0.7)

    def steps(x0, x1, y0, y1):
        """A flight of wet steps down through the wall."""
        for k, y in enumerate(range(y0, y1, 2)):
            A.ink(x0 - k // 2, y, x1 + k // 2, y + 1, "night4" if k < 2 else "night3")
            A.ink(x0 - k // 2, y + 1, x1 + k // 2, y + 2, "night0")

    def spill(x, y, w, h, idx, k0=0.55, grow=0.5):
        """A window's light on the ground under it: it goes out with the window."""
        s_ = A.win(x - h * grow, y, x + w + h * grow, y + h)
        X, Y = A.grid(s_)
        f = (Y / ASP - y) / h
        yy, xx = np.floor(Y / ASP).astype(int), np.floor(X).astype(int)
        m = (np.abs(X - x - w / 2) < w / 2 + f * h * grow) & (tone((xx + yy * 5) // 3, yy) < k0 * (1 - f) ** 1.3)
        A.lb[s_][m] = idx

    # the left: a terrace that climbs to the wall
    yl0 = lambda x: 384.5 - (x - 8) * 0.1176                                      # noqa: E731
    bank(8, 80, 384)
    stones(10, 84, lambda x: yl0(x) + 3, 12)
    grass(10, 86, yl0)
    hedge(76, 90, 386, 7)
    A.ink(10, 388, 11, 398, "night0")
    for k, x in ((1, 16), (2, 45)):
        spill(x, int(yl0(x + 5)), 13, 13, I["roof"] + k)
    # the right: a lawn, a wall, a flight of steps and a hedge
    bank(210, 288, 385)
    stones(200, 296, lambda x: 387, 12)
    grass(198, 298, lambda x: 384)
    hedge(196, 212, 387, 8)
    hedge(276, 297, 387, 9)
    steps(238, 249, 385, 400)
    spill(218, 384, 11, 13, I["roof"] + 4)
    spill(255, 384, 13, 13, I["roof"] + 5)
    # the middle: the front garden, the wall along the road, a gate
    bank(112, 188, 427)
    stones(104, 196, lambda x: 432, 9)
    grass(106, 194, lambda x: 426, 5)
    hedge(103, 116, 432, 8)
    hedge(185, 197, 432, 8)
    steps(151, 163, 427, 441)
    for x in (148, 165):
        A.ink(x, 428, x + 2, 441, "night4")
        A.ink(x + 1, 428, x + 2, 441, "night2")
        A.ink(x - 1, 427, x + 3, 428, "night5")
    spill(120, 426, 15, 15, I["roof"] + 7, 0.7)
    spill(171, 426, 11, 15, I["roof"] + 8, 0.7)
    round_tree(99, 440, 8)
    round_tree(201, 440, 7)
    tree(192, 440, 20, True)
    tree(293, 398, 22, True)
    tree(14, 440, 14, True)

    # behind each roof, on the sky and not on the roof: a chimney, an aerial, smoke going with the rain
    def chimney(x, y0, y1, seed):
        A.ink(x, y0, x + 6, y1, "roof0")
        for y in range(y0 + 2, y1, 3):
            A.ink(x, y, x + 6, y + 1, "night0")
        A.ink(x, y0, x + 1, y1, "roof1")
        A.ink(x - 1, y0, x + 7, y0 + 2, "roof1")
        A.ink(x - 1, y0, x + 7, y0 + 1, "night4")
        A.ink(x + 1, y0 - 2, x + 3, y0, "roof1")
        r_ = np.random.default_rng(seed)
        px, py = x + 2.0, y0 - 4.0
        puffs = []                                            # each bigger than the last, and at the end thinner
        for k in range(8):
            r = (1.8 + 0.42 * k) * (1.18 if k % 2 else 0.86)
            puffs += [(px, py, r, k), (px + r * 0.95, py + 0.6, r * 0.7, k), (px - r * 0.7, py + 0.5, r * 0.6, k)]
            px += 0.9 + 0.40 * k + 2.4 * math.sin(k * 1.7 + seed) + r_.uniform(-0.5, 0.5)
            py -= 2.5 + 0.30 * k
        for c, off, q in (("night3", 0.0, 1.12), ("night4", -0.12, 0.92), ("night5", -0.42, 0.52), ("night4", -0.18, 0.40)):
            for cx, cy, r, k in puffs:
                s_ = A.win(cx - 8, cy - 7, cx + 9, cy + 8)
                X, Y = A.grid(s_)
                m = (np.hypot(X - cx - off * r, (Y / ASP - cy - off * r) * 1.1) < r * q) & (bayer(s_) < 1.9 - 0.21 * k)
                A.a[s_][m] = col("night", int(c[-1]))
                A.lb[s_][m] = ci(c)

    def aerial(x, y0, y1):
        A.ink(x, y0, x + 1, y1, "night4")
        for k, (dy, w) in enumerate(((0, 3), (3, 4), (6, 5), (9, 6))):
            A.ink(x - w, y0 + dy, x + w + 1, y0 + dy + 1, "night4")
            A.ink(x - w, y0 + dy, x - w + 1, y0 + dy + 1, "night5")
        A.ink(x + 1, y1 - 6, x + 5, y1 - 5, "night3")
    chimney(26, 312, 332, 1)
    aerial(63, 325, 346)
    chimney(262, 331, 350, 2)
    chimney(120, 377, 398, 3)
    aerial(178, 372, 394)
    # the poles and their wires: a thin dark line each
    for x in POLES:
        A.rect(x, 292, x + 2, 440, col("night", 0))
        A.rect(x, 292, x + 1, 440, col("night", 3), 0.7)
        for y in (298, 308):
            A.rect(x - 7, y, x + 9, y + 1, col("night", 3))
            A.rect(x - 7, y + 1, x + 9, y + 2, col("night", 0))
            for dx in (-6, -2, 3, 7):
                A.rect(x + dx, y - 2, x + dx + 1, y, col("night", 5), 0.8)
    a, b = POLES
    spans = [((9, 291), (a, 297), 9, 0), ((9, 303), (a, 307), 11, 3), ((a, 297), (b, 297), 13, 2),
             ((b, 297), (298, 292), 10, 4), ((b, 307), (298, 304), 11, 1)]
    for p, q_, sag, ph in spans:
        n = int(q_[0] - p[0])
        ys = [p[1] + (q_[1] - p[1]) * k / n + sag * 4 * (k / n) * (1 - k / n) for k in range(n)]
        for k in range(n):
            x, y = int(p[0]) + k, int(round(ys[k]))
            A.rect(x, y, x + 1, y + 1, col("night", 3))
            if k % 5 < 2 and 3 < k < n - 3:
                A.labrect(x, y, x + 1, y + 1, I["bits"] + (k // 5 + ph) % 6)

    street(A, I, n1, y1)

    # below the city its letters come loose, and turn to rain
    for x in list(range(14, 86, 7)) + list(range(232, 296, 7)):
        y, ph = 214 + int(rng.integers(0, 9)) + (0 if abs(x - 160) > 80 else 14), int(rng.integers(8))
        gy = 172 + (min(x, 320 - x) - 8) * 0.35 + 8           # under the city's floor
        for k in range(int(rng.integers(6, 11))):
            yy = y + 7 * k
            if yy < gy or math.hypot(x - mx, (yy - my) * ASP) < 24 or (x > 240 and yy > 262):
                continue
            A.text(x, yy, "01#%/+"[rng.integers(6)], None, label=I["letters"] + (k + ph) % 8)

    lum = A.a @ np.array([0.3, 0.59, 0.11], np.float32)       # rain: slanted streaks on whatever is dark
    for _ in range(430):
        x, y = int(rng.integers(12, 310)), int(rng.integers(250, 468))
        ln, ph = int(rng.integers(8, 20)), int(rng.integers(8))
        for k in range(ln):
            px, py = x - k // 4, y + k
            if 10 <= px < 310 and py < 474 and A.lb[py, px] < 64 and lum[py, px] < 0.17 and k % 8 < 7:
                A.lb[py, px] = I["rain"] + (k + ph) % 8


LAMPS = (96, 204)                                             # the lamps along the road


def street(A, I, n1, y1):
    """The wet road: what stands above it, upside down, broken by ripples; it runs out into the dark."""
    ry = 442
    for x in LAMPS:                                           # each lamp: a thin post, a hood, a cone of lit rain
        A.ink(x, 409, x + 1, 441, "night4")
        A.ink(x - 1, 437, x + 2, 441, "night3")
        s_ = A.win(x - 16, 409, x + 17, 441)
        X, Y = A.grid(s_)
        f = (Y / ASP - 409) / 32
        cone = (np.abs(X - x - 0.5) < 2 + 11 * f) & (bayer(s_) < 0.42 * (1 - f) ** 1.2)
        free = (A.a[s_] @ np.array([0.3, 0.59, 0.11], np.float32)) < 0.2
        for c, m in (("wood3", cone & free),):
            A.a[s_][m] = col("wood", 3)
            A.lb[s_][m] = ci(c)
        A.ink(x - 3, 407, x + 4, 408, "night5")
        A.ink(x - 2, 408, x + 3, 409, "amber2")
        A.ink(x - 1, 409, x + 2, 410, "amber1")
        A.glow(x + 0.5, 409, 9, (1, 0.62, 0.22), 0.30)
    n = y1 - ry
    src = np.clip(ry - 2 - (np.arange(n) * 1.3).astype(int), 300, ry)
    rows = A.a[src].copy()
    for k in range(n):
        rows[k] = np.roll(rows[k], int(round(1.4 * math.sin(k * 1.9) * (k / n + 0.3))), 0)
    rows = (rows + np.roll(rows, 1, 0) + np.roll(rows, -1, 0) + np.roll(rows, 2, 0)) / 4
    k_ = (np.linspace(0.95, 0.42, n) * (0.7 + 0.3 * ((np.arange(n) % 4) < 2)))[:, None, None]
    road = rc("night", 0.10 + 0.13 * n1[ry:y1])
    A.a[ry:y1, 8:312] = (road * (1 - 0.35 * k_) + rows * k_)[:, 8:312]
    A.lb[ry:y1, 8:312] = 0
    A.rect(10, ry - 1, 310, ry, col("night", 3))
    A.rect(10, ry, 310, ry + 1, col("night", 0))
    for x in range(20, 262, 30):
        A.poly([(x, 460), (x + 13, 460), (x + 11, 462), (x - 3, 462)], col("night", 4), 0.7)

    def smear(x, w, y0, y1_, c, k0, lab=None):
        """A light in a wet road: a broken column, longest under the light."""
        for y in range(y0, y1_):
            f = (y - y0) / (y1_ - y0)
            j = int(round(1.5 * math.sin(y * 1.7 + x) * (0.3 + f)))
            if y % 4 == 3 and f > 0.2:
                continue
            s_ = A.win(x + j, y, x + j + w, y + 1)
            m = tone((np.arange(s_[1].start, s_[1].stop)[None] + y * 5) // 2, y) < k0 * (1 - f) ** 0.8
            if lab is None:
                A.a[s_][m] = col(c[:-1], int(c[-1]))
                A.lb[s_][m] = ci(c)
            else:
                A.lb[s_][m] = lab
    for x in LAMPS:
        smear(x - 2, 5, 444, 474, "wood4", 1.0)
        smear(x - 1, 3, 444, 468, "amber0", 0.9)
        smear(x, 1, 445, 462, "amber2", 0.8)
    for x, w, k in ((121, 12, 7), (172, 9, 8), (148, 5, 6)):    # the middle house's windows, as long as they are lit
        smear(x, w, 446, 470 if k != 6 else 474, None, 0.55 if k != 6 else 0.4, I["roof"] + k)
    for x, w in ((50, 4), (57, 4), (243, 4), (250, 4), (87, 3), (231, 3)):   # and those of the row behind
        smear(x, w, 445, 464, "wood4", 0.7)
    for x, y, r in ((36, 466, 6), (112, 470, 5), (186, 468, 7), (236, 470, 5), (70, 471, 4), (140, 474, 4)):
        s_ = A.win(x - 9, y - 4, x + 10, y + 5)                 # rings where the drops fall
        X, Y = A.grid(s_)
        A.put(s_, np.clip(0.8 - np.abs(np.hypot(X - x, (Y - y * ASP) * 2.4) - r), 0, 1), col("night", 5), 0.6)


# ---- the three houses the ball lands on
class Ink:
    """The three houses are pixel art: every pixel an exact palette colour (or a run), clipped to `m`."""

    def __init__(self):
        self.ix = np.full((H, W), -1, np.int32)
        self.m = np.ones((H, W), bool)

    def rect(self, x0, y0, x1, y1, c, k=1.0):
        sl = (slice(max(0, int(y0)), min(H, int(y1))), slice(max(0, int(x0)), min(W, int(x1))))
        q = self.m[sl] & (bayer(sl) < k)
        self.ix[sl][q] = c if isinstance(c, (int, np.integer)) else ci(c)

    def px(self, x, y, c):
        self.rect(x, y, x + 1, y + 1, c)

    def where(self, m, c):
        self.ix[self.m & m] = c if isinstance(c, (int, np.integer)) else ci(c)

    def art(self, x, y, rows, key):
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch != ".":
                    self.px(x + i, y + j, key[ch])

    def shade(self, x0, y0, x1, y1, down, k=1.0):
        """One step darker, by a table of colour names: a shadow keeps what it falls on."""
        sl = (slice(int(y0), int(y1)), slice(int(x0), int(x1)))
        v, q = self.ix[sl], self.m[sl] & (bayer(sl) < k)
        src = v.copy()
        for a, b in down.items():
            v[q & (src == ci(a))] = ci(b)


def tone(a, b):
    """A fixed random number for tile (a, b)."""
    return np.modf(np.abs(np.sin(a * 12.9898 + b * 78.233)) * 437.585)[0]


def tiles(P, m, yt, cols, butt, w=5, h=3, glint=None, light=None, x0=0):
    """Courses of shingles under the line y = yt(x): each shingle its own shade, a dark butt under it,
    a joint beside it, and water standing on a few of them. light(x, v) moves the shades up or down."""
    ys, xs = np.nonzero(m & P.m)
    v = ys - np.round(yt(xs)).astype(int)
    r = np.floor_divide(v, h)
    xx = xs - x0 + (r % 2) * (w // 2 + 1)
    q = xx // w
    n = len(cols)
    f = tone(q, r) * 0.8 + (light(xs, v) if light else 0.1)
    k = np.clip((f * n).astype(int), 0, n - 1)
    c = np.array([ci(z) for z in cols])[k]
    c = np.where((xx % w) == 0, np.array([ci(z) for z in cols])[np.maximum(k - 1, 0)], c)
    c = np.where((xx % w == 0) & (k == 0), ci(butt), c)
    if glint:
        c = np.where((v % h == 0) & (xx % w == 1) & (tone(q + 31, r) < 0.30), ci(glint), c)
    c = np.where(v % h == h - 1, ci(butt), c)
    P.ix[ys, xs] = c


def window(P, x, y, w, h, idx, curtain="red1", inside=None, frame=("beige5", "beige3"), bars="wood1", box=False, cross=True, light="beige4"):
    """Glass (one lamp), a frame lit on the left, curtains, what stands in the room, a sill that catches the light."""
    P.rect(x - 1, y - 1, x + w + 1, y + h + 1, frame[0])
    P.rect(x + w, y, x + w + 1, y + h + 1, frame[1])
    P.rect(x, y, x + w, y + h, idx)
    if cross:
        P.rect(x + w // 2, y, x + w // 2 + 1, y + h, bars)
        P.rect(x, y + h // 2 - (h > 7), x + w, y + h // 2 - (h > 7) + 1, bars)
    if curtain:
        P.rect(x, y, x + w, y + 1, curtain)
        P.rect(x, y, x + 1, y + h, curtain)
        P.rect(x + w - 1, y, x + w, y + h, curtain)
        if w > 8:
            for q in (x + 1, x + w - 2):
                P.rect(q, y, q + 1, y + h // 2, curtain)
    if inside:
        dx, dy, rows = inside
        P.art(x + dx, y + dy, rows, {"#": "wood1", "o": "wood3"})
    P.rect(x - 2, y + h + 1, x + w + 2, y + h + 2, frame[0])
    if box:
        for k in range(-1, w + 1):
            P.px(x + k, y + h, ("moss2", "green1", "moss2", "green1", "moss1")[(k * 3) % 5])
            if k % 3 == 0:
                P.px(x + k, y + h - 1, ("red3", "amber2", "beige5")[(k // 3) % 3])
        P.rect(x - 2, y + h + 1, x + w + 2, y + h + 2, "wood3")
        P.rect(x - 2, y + h + 2, x + w + 2, y + h + 3, "wood1")
    else:
        P.rect(x - 1, y + h + 2, x + w + 2, y + h + 3, "wood0")
        P.rect(x, y + h + 3, x + w, y + h + 5, idx, 0.30)


FLOOR_LAMP = [".###.", "#####", "..#..", "..#..", "..#..", "..#..", ".###."]
ARMCHAIR = [".###...", ".####..", ".####..", "#######", "#######", ".#...#."]
PLANT = ["#.#.#", ".###.", "#.#.#", "..#..", ".###.", ".###."]


def outline(pts):
    """What the ball meets of one house: the distance to its walls (true units, negative inside),
    which wall is nearest, and how far along it."""
    q = [E.T(p) for p in pts]
    d = E.sd_poly(E.XW, E.YW, q)
    segs = [E.sd_seg(E.XW, E.YW, q[k], q[(k + 1) % len(q)]) for k in range(len(q))]
    return d, np.argmin(np.stack(segs), 0)


def coping(P, m, d, xs, rim, body, joint, w=5, cap=None):
    """The edge of a roof as the ball meets it: a wet lip, the shingles' ends under it, a joint every w."""
    P.where(m & (d <= 0.2), body)
    P.where(m & (d <= 0.2) & (d > -0.9) & (tone(np.floor(xs / w), 3.0) < 0.4), rim[1])
    P.where(m & (d <= 0.2) & (np.mod(xs, w) < 1), joint)
    P.where(m & (d > 0.2), rim[0])
    P.where(m & (d > 1.1) & (np.mod(xs, w) < 1), rim[1])


def footing(P, m, d, lit="beige4", mid="beige3", low="beige2", joint="beige0", w=8):
    """A foundation: dressed stones, a lit ledge on top, moss in a joint or two."""
    yl, xl = np.mgrid[0:H, 0:W]
    P.where(m, mid)
    P.where(m & (d > 0.7), low)
    P.where(m & (d < -0.8), lit)
    P.where(m & (tone(xl // w, 5) < 0.35) & (d >= -0.8) & (d <= 0.7), low)
    P.where(m & (xl % w == 0) & (d >= -0.8), joint)


SHADOW = {"brick2": "brick1", "brick1": "brick0", "brick0": "red0", "roof1": "roof0", "roof2": "roof1", "roof3": "roof2", "roof0": "black0",
          "night6": "night5", "night5": "night4", "night4": "night3", "night3": "night2", "night2": "night1", "beige5": "beige3", "beige4": "beige2",
          "beige3": "beige2", "beige2": "beige1", "beige1": "beige0"}


def lantern(P, x, y, r, warm):
    """A lamp by a door, and the wall it lights. warm: {colour: colour in its light}."""
    X, Y = E.XW, E.YW
    q = np.hypot(X - x - 0.5, Y - (y + 1) * ASP)
    by = E.BAYER4[(np.arange(H) % 4)[:, None], (np.arange(W) % 4)[None]]
    m = P.m & (q < r) & (by < 1.35 * (1 - q / r))
    src = P.ix.copy()
    for a, b in warm.items():
        P.ix[m & (src == ci(a))] = ci(b)
    P.px(x, y - 1, "wood1")
    P.px(x, y, "amber3")
    P.px(x, y + 1, "amber2")


def house_left(P, I, d, near, pts):
    """The old brick house against the wall: one long slope of slate, a skylight, a door at its low end."""
    yl, xl = np.mgrid[0:H, 0:W]
    yr = lambda x: 318 + (x + 0.5 - 8) * 36 / 76.0                                # noqa: E731
    inside = d < 0
    # brick: a course is two lines and a joint
    r = yl // 3
    xx = xl + (r % 2) * 3
    tn = tone(xx // 6, r) - 0.004 * (xl - 8) + 0.004 * (yl - 340)
    P.where(inside, "brick1")
    P.where(inside & (tn < 0.26), "brick0")
    P.where(inside & (tn > 0.80), "brick2")
    P.where(inside & ((yl % 3 == 2) | (xx % 6 == 0)), "roof0")
    P.where(inside & (yl % 3 == 0) & (tn > 0.62) & (xx % 6 != 0), "brick2")
    # the plinth levels the hill: stone to line 373
    st = inside & (yl >= 373)
    P.where(st, "beige1")
    P.where(st & (tone((xl + (yl // 4 % 2) * 4) // 9, yl // 4) < 0.45), "beige2")
    P.where(st & ((yl % 4 == 0) | ((xl + (yl // 4 % 2) * 4) % 9 == 0)), "beige0")
    P.where(inside & (yl == 372) & (xl < 74), "beige3")
    # a soldier course between the floors, and the corner stones on the wall's side
    P.where(inside & (yl >= 352) & (yl < 355) & (xl < 48), "brick2")
    P.where(inside & (yl >= 352) & (yl < 355) & (xl < 48) & (xl % 3 == 0), "roof0")
    # the slates
    v = yl - np.round(yr(xl)).astype(int)
    roof = inside & (v >= 0) & (v < 16)
    tiles(P, roof, yr, ("night3", "wall0", "night4", "wall1", "night5"), "night1", 6, 3, "wall3", lambda x, v: 0.30 - 0.0045 * (x - 8) - 0.006 * v)
    P.where(inside & (v == 16), "wall3")                      # the gutter, and its shadow
    P.where(inside & (v == 16) & (xl % 11 == 4), "wall1")
    P.where(inside & (v == 17), "wall1")
    P.where(inside & (v == 18), "black0")
    for k in (19, 20, 21):
        sh = inside & (v == k)
        src = P.ix.copy()
        for a, b in SHADOW.items():
            P.ix[sh & (src == ci(a)) & ((k < 21) | ((xl + yl) % 2 == 0))] = ci(b)
    # a skylight, with the moon in it
    for x in range(42, 53):
        y = int(round(yr(x))) + 4
        P.rect(x, y, x + 1, y + 8, "wall3" if x in (42, 52) else "night5")
        P.px(x, y, "wall4")
        P.px(x, y + 7, "night1")
        if 43 < x < 48:
            P.rect(x, y + 1 + (47 - x) // 2, x + 1, y + 4 + (47 - x) // 2, "night7")
        if x == 47:
            P.rect(x, y + 1, x + 1, y + 7, "night2")
    # windows
    window(P, 15, 341, 7, 8, I["roof"], "red1", box=False, light="brick2")
    window(P, 15, 358, 14, 10, I["roof"] + 1, "green0", (3, 3, FLOOR_LAMP), cross=False, box=True)
    P.rect(24, 359, 25, 368, "wood1")
    window(P, 43, 361, 9, 7, I["roof"] + 2, "red1", (2, 2, PLANT[:5]), cross=False, box=True)
    # the door at the low end, its little hood and step
    P.rect(61, 362, 70, 373, "beige4")
    P.rect(62, 363, 69, 373, "green1")
    P.rect(62, 363, 63, 373, "green0")
    P.rect(64, 364, 67, 367, "amber2")
    P.rect(64, 369, 67, 372, "green0")
    P.px(67, 368, "amber3")
    P.rect(60, 372, 72, 373, "beige4")
    lantern(P, 57, 363, 9, {"brick1": "brick2", "brick0": "brick1", "brick2": "wood6", "roof0": "red0"})
    # ivy up the wall's side
    r_ = np.random.default_rng(5)
    for _ in range(60):
        x, y = 10 + int(abs(r_.normal(0, 1.8))), 371 - int(r_.uniform(0, 30))
        P.px(x, y, ("moss2", "green1", "moss1")[r_.integers(3)])


def house_right(P, I, d, near, pts):
    """The blue cottage: a hipped roof of violet shingles, a dormer in it, a porch along the front."""
    yl, xl = np.mgrid[0:H, 0:W]
    inside = d < 0
    # clapboard: lit edge, face, shadow
    b = (yl - 360) % 3
    P.where(inside, "night5")
    P.where(inside & (b == 0), "night6")
    P.where(inside & (b == 2), "night3")
    P.where(inside & (b == 1) & (xl > 246), "night4")
    P.where(inside & (b == 0) & (xl > 246), "night5")
    P.where(inside & (b == 1) & (xl > 238) & (xl <= 246) & ((xl + yl) % 2 == 0), "night4")
    # the roof
    roof = inside & (yl < 357)
    tiles(P, roof, lambda x: 330 + 0 * x, ("roof0", "roof1", "roof2", "roof2", "roof3"), "roof0", 5, 3, "beige3",
          lambda x, v: 0.34 - 0.006 * (x - 216) + 0.0 * v)
    P.where(inside & (yl >= 356) & (yl < 358), "wall4")       # gutter
    P.where(inside & (yl == 357), "wall2")
    P.where(inside & (yl == 356) & (xl % 12 == 3), "wall6")
    P.where(inside & (yl == 358), "black0")
    P.where(inside & (yl == 359), "night2")
    P.where(inside & (yl == 360) & ((xl + yl) % 2 == 0), "night3")
    # the dormer: cheeks, a little roof of its own, and its light on the wet shingles under it
    for y in range(338, 354):
        w = min(8, int((y - 337) * 1.35))
        P.rect(244 - w, y, 245 + w, y + 1, "night4" if y > 344 else "night5")
    P.rect(252, 346, 256, 354, "roof0", 0.7)                  # its shadow
    for k in range(9):
        y = 337 + int(round(k * 0.8))
        P.rect(243 - k, y, 245 - k, y + 2, "beige5")
        P.rect(244 + k, y, 246 + k, y + 2, "beige3")
        P.px(243 - k, y + 2, "roof0")
        P.px(245 + k, y + 2, "roof0")
    window(P, 241, 345, 7, 7, I["roof"] + 3, "red1", frame=("beige5", "beige4"))
    P.rect(238, 354, 251, 355, "beige4")
    P.rect(238, 355, 252, 357, I["roof"] + 3, 0.42)
    # the front: two windows, a door, and the porch
    window(P, 219, 364, 9, 8, I["roof"] + 4, "red1", (2, 1, FLOOR_LAMP), cross=False)
    P.rect(215, 363, 217, 373, "red1")
    P.rect(229, 363, 231, 373, "red1")
    for y in range(364, 373, 2):
        P.rect(215, y, 217, y + 1, "red0")
        P.rect(229, y, 231, y + 1, "red0")
    window(P, 255, 364, 13, 8, I["roof"] + 5, "wood4", (3, 2, ARMCHAIR), cross=False)
    P.rect(236, 363, 245, 379, "beige5")                      # the door
    P.rect(237, 364, 244, 379, "red1")
    P.rect(237, 364, 238, 379, "red2")
    P.rect(239, 365, 243, 369, "amber1")
    P.rect(241, 365, 242, 369, "red1")
    P.rect(239, 371, 243, 377, "red0")
    P.px(243, 371, "amber3")
    lantern(P, 248, 365, 8, {"night5": "beige3", "night4": "beige2", "night3": "wood4", "night6": "beige4"})
    P.rect(208, 379, 281, 381, "wood4")                       # porch boards, rail, posts
    P.rect(208, 380, 281, 381, "wood2")
    for x in range(210, 235, 2):
        P.rect(x, 376, x + 1, 379, "wall4")
    P.rect(210, 375, 235, 376, "wall5")
    for x in range(252, 279, 2):
        P.rect(x, 376, x + 1, 379, "wall3")
    P.rect(252, 375, 279, 376, "wall4")
    for x in (233, 251):
        P.rect(x, 359, x + 2, 379, "wall5")
        P.rect(x + 1, 359, x + 2, 379, "wall3")
        P.rect(x - 1, 359, x + 3, 360, "wall4")
    P.rect(235, 378, 251, 379, "beige4")
    P.rect(235, 379, 251, 380, "beige2")


def house_middle(P, I, d, near, pts):
    """The big cream house: a red gable with carved boards, a round-headed attic window, a porch with a roof of its own."""
    yl, xl = np.mgrid[0:H, 0:W]
    inside = d < 0
    ux = np.abs(xl + 0.5 - 150)
    yr = lambda x: 372 + np.abs(x + 0.5 - 150) * 30 / 44.0                        # noqa: E731
    # the gable's boards, and scales up in the point of it
    P.where(inside, "beige4")
    P.where(inside & (yl % 3 == 2), "beige2")
    P.where(inside & (yl % 3 == 0) & (xl < 150), "beige5")
    P.where(inside & (yl % 3 != 2) & (xl > 152) & ((xl + yl) % 2 == 0), "beige3")
    P.where(inside & (yl % 3 == 1) & (xl > 164), "beige3")
    v = yl - np.round(yr(xl)).astype(int)
    roof = inside & (v < 9)
    tiles(P, roof, yr, ("red0", "red1", "brick1", "red1", "red2"), "red0", 5, 3, "red3",
          lambda x, v: 0.30 - 0.15 * E.smooth(140, 160, x) - 0.004 * np.abs(x - 118))
    P.where(inside & (np.abs(xl - 149.5) < 1) & (v < 9), "red0")
    for k, (l_, r_) in ((9, ("beige5", "beige4")), (10, ("beige5", "beige3")), (11, ("wood1", "wood1"))):
        P.where(inside & (v == k), l_)
        P.where(inside & (v == k) & (xl >= 150), r_)
    P.where(inside & (v == 12) & (xl % 4 < 2), "beige4")      # the carving, and the shade under it
    P.where(inside & (v == 12) & (xl % 4 >= 2), "beige1")
    P.where(inside & (v == 13), "beige1")
    P.where(inside & (v == 14) & ((xl + yl) % 2 == 0), "beige2")
    # the attic window, round at the top
    P.rect(144, 389, 156, 399, "beige5")
    P.rect(145, 388, 155, 389, "beige5")
    P.rect(147, 387, 153, 388, "beige5")
    P.rect(146, 390, 154, 398, I["roof"] + 6)
    P.rect(147, 389, 153, 390, I["roof"] + 6)
    P.rect(148, 388, 152, 389, I["roof"] + 6)
    P.rect(149, 388, 150, 398, "wood1")
    P.rect(146, 393, 154, 394, "wood1")
    P.px(146, 390, "red1")
    P.rect(146, 394, 147, 398, "red1")
    P.rect(153, 390, 154, 398, "red1")
    # the porch's roof, right across the front
    pr = inside & (yl >= 399) & (yl < 406)
    P.where(pr, "wall1")                                      # sheet iron: seams, and the sky in it
    P.where(pr & (yl < 401), "wall0")
    P.where(pr & (yl == 404), "night4")
    P.where(pr & (xl % 7 == 0), "wall3")
    P.where(pr & (xl % 7 == 1), "night2")
    P.where(pr & (yl >= 402) & (yl < 404) & (xl % 7 == 3) & (tone(xl // 7, 2) < 0.6), "wall2")
    P.rect(146, 399, 154, 402, I["roof"] + 6, 0.45)           # the attic's light on the wet of it
    P.where(inside & (yl == 398) & (ux > 7), "wood2")
    P.where(inside & (yl == 405), "wall4")
    P.where(inside & (yl == 405) & (xl > 150), "wall3")
    P.where(inside & (yl == 406), "wall1")
    P.where(inside & (yl == 407), "wood0")
    # under it: the wall in shade
    b = yl % 3
    un = inside & (yl >= 408)
    P.where(un, "beige3")
    P.where(un & (b == 0), "beige2")
    P.where(un & (yl == 408), "beige1")
    P.where(un & (yl == 409) & ((xl + yl) % 2 == 0), "beige1")
    P.where(un & (xl > 164) & ((xl + yl) % 2 == 0) & (b != 0), "beige2")
    window(P, 120, 410, 14, 8, I["roof"] + 7, "green0", (3, 2, ARMCHAIR), cross=False)
    P.art(129, 411, [".#.", "###", ".#.", ".#.", ".#.", ".#."], {"#": "wood1"})
    window(P, 171, 410, 9, 8, I["roof"] + 8, "green0", (2, 2, PLANT), cross=False)
    P.rect(152, 409, 161, 422, "beige5")                      # the door, with a fanlight
    P.rect(153, 410, 160, 422, "night3")
    P.rect(153, 410, 154, 422, "night5")
    P.rect(154, 411, 159, 413, "amber2")
    P.rect(156, 411, 157, 413, "wood1")
    P.rect(155, 415, 159, 420, "night2")
    P.px(159, 416, "amber3")
    lantern(P, 164, 411, 9, {"beige3": "amber2", "beige2": "amber1", "beige1": "amber0"})
    P.rect(106, 421, 194, 422, "wood5")                       # the deck
    P.rect(106, 422, 194, 423, "wood2")
    for a_, b_ in ((114, 149), (166, 187)):
        for x in range(a_, b_, 2):
            P.rect(x, 419, x + 1, 421, "beige4" if x < 150 else "beige3")
        P.rect(a_, 418, b_, 419, "beige5" if a_ < 150 else "beige4")
    for x in (113, 137, 149, 164, 185):
        P.rect(x, 407, x + 2, 421, "beige5")
        P.rect(x + 1, 407, x + 2, 421, "beige3")
        P.rect(x - 1, 407, x + 3, 408, "beige4")
    P.rect(151, 420, 164, 421, "beige5")
    P.rect(151, 421, 164, 422, "beige3")
    P.rect(151, 422, 164, 423, "beige4")


def wet(P, I, n, d, near, pts):
    """What the rain does to a house: it bursts along the roof's edge and falls in strings off the eaves."""
    P.m = d >= 3.0
    r_ = np.random.default_rng(40 + n)
    tops = {0: [0], 1: [0, 4], 2: [0, 4]}[n]
    for e in tops:
        a, b = pts[e], pts[(e + 1) % len(pts)]
        a, b = (a, b) if a[0] < b[0] else (b, a)
        for x in range(int(a[0]) + 5, int(b[0]) - 2, 5):
            x += int(r_.integers(0, 3))
            y = int(round(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))) - 4
            i = I["rain"] + int(r_.integers(8))
            P.px(x, y, i)
            if r_.random() < 0.6:
                P.px(x + (1 if r_.random() < 0.5 else -1), y - 1, I["rain"] + (i - I["rain"] + 7) % 8)
    for x, y0, y1 in {0: [(86, 357, 383)], 1: [(205, 361, 384), (282, 361, 384)], 2: [(103, 405, 430), (196, 405, 430)]}[n]:
        ph = int(r_.integers(8))
        for y in range(y0, y1):
            P.px(x, y, I["rain"] + (y + ph) % 8)


def houses(t, I):
    """The three houses. The inside is theirs; the outermost four units are what the ball meets, and are
    drawn as the thing that stands there: a wet roof's edge, a downpipe or corner stones, a footing."""
    yl, xl = np.mgrid[0:H, 0:W]
    ws = [[w for w in L["walls"] if w["id"] == "roof" and w["n"] == n] for n in range(3)]
    P = Ink()
    for n, draw in enumerate((house_left, house_right, house_middle)):
        pts = [ws[n][0]["a"]] + [w["b"] for w in ws[n]]
        if pts[0] == pts[-1]:
            pts = pts[:-1]
        d, near = outline(pts)
        body = d < 2.0
        t.paint(E.FULL, E.up((np.clip((5.5 - d) / 3.5, 0, 1) * 0.6 * (d >= 2.0) * (xl > 10))), (0, 0, 0.02))   # the shade round it
        P.m = (d < 3.0) & (xl >= 8)
        P.where(d >= 2.0, "black0")
        P.m = body & (xl >= (8 if n else 9))
        draw(P, I, d, near, pts)
        band = body & (d > -2.0)
        if n == 0:                                            # slope, low end, footing (and the table's wall)
            coping(P, band & (near == 0), d, xl, ("wall5", "wall4"), "wall3", "night4", 6)
            m = band & (near == 1)
            P.where(m, "wall4")                               # a downpipe
            P.where(m & (d > 0.9), "wall2")
            P.where(m & (d < -0.8), "brick0")
            P.where(m & (yl % 7 < 1) & (d >= -0.8), "wall6")
            footing(P, band & (near == 2), d)
        elif n == 1:                                          # slope, side, footing, side, slope
            coping(P, band & (near == 0), d, xl, ("wall5", "wall4"), "roof3", "roof1")
            coping(P, band & (near == 4), d, xl, ("wall5", "wall6"), "beige3", "roof2")
            for e, hi, lo in ((1, "wall4", "wall2"), (3, "wall5", "wall3")):
                m = band & (near == e)
                P.where(m, hi)
                P.where(m & (d < -0.6), lo)
                P.where(m & ((yl - 358) % 8 == 5), "wall6")
                P.where(m & ((yl - 358) % 8 == 6), "wall1")
            footing(P, band & (near == 2), d, w=9)
            P.rect(241, 329, 248, 331, "wall6")               # the ridge's cap
            P.rect(240, 331, 241, 333, "wall2")
            P.rect(248, 331, 249, 333, "wall2")
        else:
            coping(P, band & (near == 0), d, xl, ("wall5", "wall4"), "red2", "red0")
            coping(P, band & (near == 4), d, xl, ("wall5", "wall6"), "red3", "red1")
            for e in (1, 3):                                  # corner stones, long and short
                m = band & (near == e)
                P.where(m, "beige5" if e == 3 else "beige4")
                P.where(m & (((yl - 402) // 4) % 2 == 1), "beige3")
                P.where(m & ((yl - 402) % 4 == 3), "beige1")
            footing(P, band & (near == 2), d, w=9)
            P.rect(147, 371, 154, 373, "wall6")
            P.rect(146, 373, 147, 375, "wall2")
            P.rect(154, 373, 155, 375, "wall2")
        wet(P, I, n, d, near, pts)
    m = P.ix >= 0
    m[:, :10] &= E.sd_poly(E.XW, E.YW, [E.T(p) for p in RIM])[:, :10] < -2.0      # the table's own wall goes over
    t.lab[m] = P.ix[m]
    big = E.up(m)
    t.rgb[big & (E.up(P.ix) == 0)] = 0
    t.cover[big] = np.maximum(t.cover[big], 0.02)


def birds(A, I):
    m = pix(("..##......", "##.#......", "..#####...", "..######..", "...######.", "....##..##"))
    for c in L["circles"]:
        if c["id"] == "bird":
            x, y = int(c["x"]) - 5, int(c["y"]) - 3
            f = m if c["n"] != 1 else m[:, ::-1]
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (0, 0)):      # the sky they leave behind
                A.mask(x + dx, y + dy, f, col("night", 2))
            A.lab(x, y, f, I["birds"] + c["n"])
    a, b = POLES
    for x in range(a, b + 1):                                 # their wire
        y = int(round(SAG(x)))
        A.rect(x, y, x + 1, y + 1, col("night", 4))
        A.rect(x, y + 1, x + 1, y + 2, col("night", 0), 0.7)


def street_things(A, I):
    """The exchange box on the left wall, and the shop the right-hand flipper hangs on."""
    A.text(20, 408, "TRUNK", col("night", 6))
    A.rect(19, 415, 32, 424, col("night", 0))
    A.lab(20, 416, pix(("...##.......", "..###.......", ".###########", "############", ".###########", "..###.......", "...##.......")), I["trunk"])
    # the corner shop: flat and dark but for its window; the flipper sweeps over its front
    A.ink(262, 447, 310, 476, "roof0")
    for y in range(449, 476, 3):
        for x in range(262, 310):
            if tone((x + (y % 2) * 3) // 6, y) > 0.55:
                A.ink(x, y, x + 1, y + 2, "roof1")
        A.ink(262, y + 2, 310, y + 3, "night0")
    A.ink(260, 445, 310, 446, "night4")
    A.ink(260, 446, 310, 448, "night2")
    A.ink(260, 448, 310, 449, "black0")
    A.ink(265, 456, 296, 472, "night3")                       # the window's frame
    A.ink(265, 456, 296, 457, "night5")
    A.ink(266, 457, 295, 471, "wood2")
    A.ink(266, 457, 295, 464, "wood3", 0.6)
    A.ink(267, 461, 294, 462, "wood1")                        # a shelf of tins and bottles
    for k, x in enumerate(range(268, 293, 3)):
        h = (3, 2, 3, 4, 2, 3, 2, 4, 3)[k]
        A.ink(x, 461 - h, x + 2, 461, ("red1", "amber0", "moss2", "night4", "wood5", "red1", "brick2", "moss2", "amber0")[k])
    A.ink(270, 463, 291, 470, "black0")
    A.ink(270, 463, 291, 464, "night4")
    A.text(281, 464, "OPEN", None, F3, centre=True, label=I["neon"] + 5)
    A.ink(301, 455, 310, 475, "night3")                       # the door, ajar with light
    A.ink(302, 456, 309, 475, "wood2")
    A.ink(303, 457, 308, 466, "wood4", 0.8)
    A.ink(305, 457, 306, 466, "wood1")
    A.ink(303, 468, 308, 474, "wood1")
    A.ink(262, 475, 310, 477, "night1")
    A.ink(268, 475, 293, 477, "wood3", 0.5)
    A.ink(300, 475, 310, 477, "wood3", 0.5)


def clock(A, I, x, y):
    A.rect(x + 1, y + 2, x + 34, y + 19, col("wood", 0), 0.8)
    A.rect(x, y, x + 32, y + 17, col("beige", 2))
    A.rect(x, y, x + 32, y + 1, col("beige", 5))
    A.rect(x, y, x + 1, y + 17, col("beige", 4))
    A.rect(x + 1, y + 16, x + 32, y + 17, col("beige", 0))
    A.rect(x + 2, y + 3, x + 30, y + 15, col("black", 0))
    A.rect(x + 2, y + 14, x + 30, y + 15, col("red", 0))
    cx = x + 4
    for ch in "2:47":
        if ch == ":":
            A.labrect(cx, y + 6, cx + 1, y + 8, I["clock"])
            A.labrect(cx, y + 10, cx + 1, y + 12, I["clock"])
            cx += 3
            continue
        on = [c == "1" for c in SEG[ch]]
        q = y + 4
        for o, r in zip(on, ((1, 0, 5, 1), (0, 1, 1, 4), (5, 1, 6, 4), (1, 4, 5, 5), (0, 5, 1, 8), (5, 5, 6, 8),
                             (1, 8, 5, 9))):
            if o:
                A.rect(cx + r[0], q + r[1], cx + r[2], q + r[3], col("red", 3))
            else:
                A.rect(cx + r[0], q + r[1], cx + r[2], q + r[3], col("red", 0), 0.6)
        cx += 7


# ================================================================ the bedroom
LAMP_AT = (35, 654)
TOP = 478
GATE = next(w for w in L["walls"] if w["id"] == "gate")
SLIDE = [(8, 556), (16, 584), (36, 608), (64, 626), (110.37, 646.24)]
BED = SLIDE + [(116, 660), (118, 700), (0, 700), (0, 540)]


def lamplight():
    lx, ly = LAMP_AT
    d = np.hypot((E.XW - lx - 26) / 1.25, E.YW - (ly - 30) * ASP)
    return np.exp(-(d / 80.0) ** 2) * 0.74 + 0.34 * np.exp(-(d / 170.0) ** 2)


def room(A, I, rng, n1, n2, n3):
    X, Y = E.XW, E.YW
    yl = Y / ASP
    glow = lamplight()
    wood = grain(n1, n2, n3)

    def lit(sl, base, mask=None):
        """Lay a surface (base 0..1) under the lamp: near the lamp it breathes, far off it is paint."""
        v = np.clip((base[sl] if base.shape == (H, W) else base) * (0.36 + 0.92 * glow[sl]) + 0.09 * glow[sl], 0, 1)
        m = np.ones(v.shape, bool) if mask is None else mask
        A.put(sl, m, rc("wood", np.clip(v, 0, 0.98)))
        lv = np.clip(v * 7.6 + bayer(sl) - 0.5, 0, 7).astype(int)
        near = m & (glow[sl] > 0.34 + 0.12 * bayer(sl))
        A.lb[sl][near] = (I["lamp"] + lv)[near]
    sl = A.win(8, TOP, 312, 700)
    lit(sl, wood)
    A.rect(8, TOP - 4, 312, TOP, col("black", 0), 0.5)        # the sill: a soft dark line, not a rail
    A.rect(8, TOP, 312, TOP + 1, col("wood", 3), 0.7)
    A.rect(8, TOP + 1, 312, TOP + 5, col("wood", 1), 0.8)
    A.rect(8, TOP + 5, 312, TOP + 6, col("black", 0), 0.6)
    # the window's light on the floor
    for a in (146, 172):
        A.poly([(a, 488), (a + 21, 488), (a + 12, 515), (a - 9, 515)], col("night", 4), 0.34)
    # a rug, round, worn: its rings are what is left of three colours
    sl = A.win(130, 536, 222, 584)
    q = np.hypot((X[sl] - 176) / 1.45, Y[sl] - 560 * ASP)
    m = q < 27
    ring = np.floor(q / 3.4).astype(int)
    th = np.arctan2(Y[sl] - 560 * ASP, (X[sl] - 176) / 1.45)
    br = (np.mod(th * (ring + 2) * 1.6 + ring, 1.0) < 0.5)
    for r_, (c, k) in enumerate((("red", 0), ("night", 2), ("roof", 1), ("red", 1), ("night", 1), ("roof", 2), ("red", 0), ("night", 2))):
        A.put(sl, m & (ring == r_), col(c, k), 0.72)
    A.put(sl, m & br, col("black", 0), 0.26)
    A.put(sl, (q >= 27) & (q < 29.5) & (np.mod(th * 14, 1) < 0.5), col("roof", 1), 0.6)
    # floppies and a page, face up on the boards
    floppy(A, 150, 487, "red")
    floppy(A, 232, 551, "night")
    phone(A)
    door_light(A, I, wood)
    bed(A, I, rng, glow, n3)
    dial(A, I)
    modem(A, I)


def floppy(A, x, y, c):
    A.rect(x + 1, y + 1, x + 21, y + 18, col("black", 0), 0.45)
    A.rect(x, y, x + 20, y + 17, col("roof", 0))
    A.rect(x + 3, y + 1, x + 17, y + 5, rc(c, 0.4))
    A.rect(x + 4, y + 2, x + 14, y + 3, col("beige", 2), 0.8)
    A.disc(x + 10, y + 9.5, 3.4, col("wood", 2))
    A.disc(x + 10, y + 9.5, 1.8, col("black", 0))
    A.rect(x + 9, y + 13, x + 11, y + 16, col("wood", 2))


def phone(A):
    """The telephone the dial belongs to: laid flat, dark, a shape round the dial; and its cord to the modem."""
    x, y = L["dial"]["x"], L["dial"]["y"]
    s = A.win(x - 46, y - 40, x + 47, y + 38)
    X, Y = A.grid(s)
    d = E.sd_poly(X, Y, [E.T(p) for p in ((x - 27, y - 33), (x + 27, y - 33), (x + 39, y + 32), (x - 39, y + 32))]) - 5
    A.put(s, np.clip(1.5 - d, 0, 1), col("black", 0), 0.6)
    A.put(s, np.clip(0.5 - d, 0, 1), rc("red", 0.24 - 0.17 * E.smooth(y * ASP - 40, y * ASP + 40, Y) + 0.06 * (np.mod(np.floor(X) + np.floor(Y / ASP), 2))))
    A.put(s, (np.abs(d + 3) < 0.6), col("red", 1), 0.8)
    pts = [(x + 36, 494), (142, 503), (168, 522), (196, 526), (226, 520)]
    fp, _ = E.fillet([E.T(p) for p in pts], 30, 10)
    s = A.win(120, 486, 230, 536)
    d, u = E.pline_st(*A.grid(s), fp)
    A.put(s, (d < 2.6) & (np.mod(u, 4) < 2.4), col("red", 0), 0.9)
    A.put(s, (d < 1.4) & (np.mod(u, 4) < 1.4), col("red", 2), 0.8)


def dial(A, I):
    x, y, r = L["dial"]["x"], L["dial"]["y"], L["dial"]["r"]
    s = A.win(x - 37, y - 31, x + 38, y + 32)
    X, Y = A.grid(s)
    dx, dy = X - x, Y - y * ASP
    q, th = np.hypot(dx, dy), np.degrees(np.arctan2(dy, dx))
    lit = np.clip(0.55 - 0.45 * (dx * 0.55 + dy * 0.83) / np.maximum(q, 1), 0, 1)
    A.put(s, np.clip(r + 1.6 - q, 0, 1), col("black", 0), 0.8)
    A.put(s, np.clip(r + 0.5 - q, 0, 1), rc("wall", 0.25 + 0.7 * lit))
    A.put(s, q < r - 1.5, rc("night", 0.10 + 0.10 * lit))
    A.put(s, np.abs(q - 24.6) < 0.8, rc("wall", 0.75 - 0.45 * lit))
    # the finger wheel. Ten round holes, each with a lit lower lip, and the run only in them: what turns is
    # the plate under the wheel, whose one light mark goes by from hole to hole. At rest it is behind the web
    A.put(s, q < 24, col("wall", 3))
    A.put(s, (q < 24) & (q > 22.8) & (lit > 0.5), col("wall", 5))
    A.put(s, (q < 24) & (q > 22.8) & (lit < 0.35), col("wall", 1))
    R0 = 18.9
    hole, lip = np.full(q.shape, 9.0), np.zeros(q.shape)
    for k in range(10):
        a = math.radians(-60 - 36 * k)
        hx, hy = dx - R0 * math.cos(a), dy - R0 * math.sin(a)
        r_ = np.hypot(hx, hy)
        lip = np.where(r_ < hole, (hx * 0.55 + hy * 0.83) / np.maximum(r_, 0.1), lip)
        hole = np.minimum(hole, r_)
    A.put(s, (hole < 4.75) & (lip > 0.45), col("wall", 5))
    A.put(s, (hole < 4.75) & (lip < -0.45), col("wall", 1))
    m = hole < 3.95
    ph = np.floor(np.mod(th - 12 + 18, 36.0) / 6.0).astype(int)
    A.lb[s][m] = (I["spin"] + ph)[m]
    A.put(s, q <= 14.6, rc("wall", 0.25 + 0.7 * (1 - lit)))
    A.put(s, q <= 13.0, rc("wall", 0.30 + 0.68 * lit))
    A.put(s, q <= 10.4, col("black", 0))
    A.put(s, q <= 9.6, rc("beige", 0.72 + 0.2 * lit))
    A.text(x, y - 5, "555", col("red", 1), centre=True)
    A.text(x, y + 1, "0142", col("wood", 1), centre=True)
    for k in range(10):                                       # the digits, 1 at the upper right and on round
        a = math.radians(-60 - 36 * k)
        m = E.text_mask("1234567890"[k], F3)
        A.mask(x + 28.7 * math.cos(a) - 1.5, y + 28.7 * math.sin(a) / ASP - 2.5, m, col("amber", 3))
    a = math.radians(30)                                      # the finger stop
    p, e = ((x + r0 * math.cos(a_), y + r0 * math.sin(a_) / ASP) for r0, a_ in ((32, a), (19, a + 0.10)))
    A.line([(p[0] + 1, p[1] + 1), (e[0] + 1, e[1] + 1)], col("black", 0), 1.3)
    A.line([p, e], col("wall", 4), 0.7)
    A.line([(p[0] - .7, p[1] - .7), (e[0] - .7, e[1] - .7)], col("wall", 6), -0.1)


def modem(A, I):
    """The hood is the case, cut open: what the ball rolls into is its dark front."""
    A.poly([(214, 508), (240, 495), (270, 507), (270, 531), (224, 531)], col("black", 0), 0.9)
    s = A.win(214, 494, 270, 532)
    X, Y = A.grid(s)
    ins = E.sd_poly(X, Y, [E.T(p) for p in ((216, 508), (240, 497), (268, 508), (268, 529), (226, 529))]) < 0
    A.put(s, ins, col("black", 0))
    A.text(243, 500, "2400", col("beige", 3), centre=True)
    for k, n in enumerate(("HS", "AA", "CD", "OH", "RD", "SD", "TR", "MR")):
        x, y = 229 + 10 * (k % 4), 508 + 11 * (k // 4)
        A.labrect(x, y, x + 6, y + 3, I["led"] + k)
        A.text(x, y + 4, n, col("beige", 4))


def door_light(A, I, wood):
    """What shows under her door: ten steps of light out over the boards, and down her side of it."""
    X, Y = E.XW, E.YW
    a, b = E.T(GATE["a"]), E.T(GATE["b"])
    d = E.sd_seg(X, Y, a, b)
    side = (X - a[0]) * (b[1] - a[1]) - (Y - a[1]) * (b[0] - a[0])
    yl = Y / ASP
    # her side: the hall, a runner down it
    s = A.win(196, 540, 312, 700)
    hall = np.where(X[s] > 281, yl[s] > 542 + (312 - X[s]) * 0.484, yl[s] > 646 - (X[s] - 210) * 0.368)
    A.put(s, hall * E.smooth(196, 250, X[s]), rc("wood", 0.05 + 0.09 * wood[s]))
    by = E.BAYER4[(np.arange(H) % 4)[:, None], (np.arange(W) % 4)[None]]
    lv = np.floor(d / 7.6 + (0.95 * (by - 0.5) + 2.0 * (0.5 - wood)) * E.smooth(2, 20, d)).astype(int)
    up = np.zeros((H, W), bool)
    up[:] = side > 0 if side[500, 250] > 0 else side < 0
    ang = np.abs(X - 296) < 26 + d * 1.15                      # a fan, a little wider than the door
    seam = wood < 0.30
    room_ = up & ang & (yl > 484) & ~seam & ~((X > 211) & (X < 272) & (yl < 532) & (yl > 492 + np.abs(X - 240) * 0.45))
    down = ~up & (X > 281) & (d < 74) & (yl < 640)
    lv2 = np.floor(d / 9.5 + 0.9 * (by - 0.5)).astype(int)
    m = room_ & (lv >= 0) & (lv < 10)
    A.lb[m] = (I["mom"] + np.clip(lv, 0, 9))[m]
    m = down & (lv2 >= 0) & (lv2 < 10)
    A.lb[m] = (I["mom"] + np.clip(lv2, 0, 9))[m]
    for k, ch in enumerate("MOM"):                             # her name, on her side
        A.text(296, 566 + 11 * k, ch, col("wood", 0), F5, centre=True)
    # the drain
    s = A.win(112, 648, 312, 700)
    f = E.smooth(650, 676, yl[s] - 0.0025 * (X[s] - 160) ** 2)
    A.put(s, f, col("wood", 0), 0.95)
    f = E.smooth(662, 684, yl[s] - 0.0016 * (X[s] - 160) ** 2) - 0.5 + 1.4 * (f - 0.5)
    A.put(s, f + by[s] - 0.5 > 0.2, col("black", 0))


def bed(A, I, rng, glow, n3):
    """Below the slide is the bed: a patchwork quilt, and the table with the lamp on it. Out of play."""
    s = A.win(8, 552, 122, 700)
    X, Y = A.grid(s)
    ins = E.sd_poly(X, Y, [E.T(p) for p in BED]) < 0
    u, v = (X * 0.94 + Y * 0.34), (Y * 0.94 - X * 0.34)
    cu, cv = np.floor(u / 13).astype(int), np.floor(v / 13).astype(int)
    fu, fv = np.mod(u, 13), np.mod(v, 13)
    ramps = ["red", "night", "beige", "roof", "green", "amber"]
    kind = np.mod(cu * 2 + cv * 5 + (cu * cv) % 3, 6)
    A.put(s, ins, col("roof", 1))
    puff = np.clip(1 - (np.hypot(fu - 6, fv - 5.5) / 8) ** 2, 0, 1)
    g = glow[s]
    for k, r in enumerate(ramps):
        f = (0.10 + 0.20 * puff) + (0.36 * puff + 0.08) * g
        f = f * (0.7 if r in ("beige", "night") else 1) * (0.65 if r == "amber" else 1)
        A.put(s, ins & (kind == k), rc(r, np.clip(f, 0, 1)))
        pat = (np.mod(fu, 4) < 1) if k % 3 == 0 else (np.mod(fu + fv, 5) < 1.2) if k % 3 == 1 else (np.hypot(np.mod(fu, 4) - 2, np.mod(fv, 4) - 2) < 1)
        A.put(s, ins & (kind == k) & pat, rc(r, np.clip(f + 0.2, 0, 1)), 0.7)
    A.put(s, ins & ((fu < 0.9) | (fv < 0.9)), col("black", 0), 0.6)
    A.put(s, ins & (E.sd_poly(X, Y, [E.T(p) for p in BED]) > -5), col("black", 0), 0.45)
    A.put(s, ins * E.smooth(96, 118, X), col("black", 0), 0.9)
    A.a[s][ins] *= 0.80
    A.a[s] += ((A.a[s] @ np.array([0.3, 0.59, 0.11], np.float32))[..., None] - A.a[s]) * (0.22 * ins)[..., None]
    # the table, the lamp from above, the clock
    lx, ly = LAMP_AT
    A.disc(lx + 2, ly + 3, 25, col("black", 0), 0.6)
    A.disc(lx, ly, 24, col("wood", 2))
    A.disc(lx - 0.6, ly - 0.7, 22.5, col("wood", 5))
    s = A.win(lx - 24, ly - 21, lx + 25, ly + 22)
    X, Y = A.grid(s)
    q = np.hypot(X - lx, Y - ly * ASP)
    A.lb[s][q < 22] = (I["lamp"] + np.clip(7.4 - (q - 13) / 4.5 + bayer(s) - 0.9 * (np.mod(q + 0.2 * X, 3.4) < 1), 3, 7).astype(int))[q < 22]
    A.disc(lx + 1.5, ly + 2, 14.5, col("wood", 1), 0.7)
    A.disc(lx, ly, 13.6, col("red", 1))
    th = np.arctan2(Y - ly * ASP, X - lx)
    lit = np.clip(0.55 - 0.45 * ((X - lx) * 0.55 + (Y - ly * ASP) * 0.83) / np.maximum(q, 1), 0, 1)
    A.put(s, q < 12.8, rc("red", 0.42 + 0.5 * lit - 0.2 * (np.mod(th * 12 / math.pi, 1) < 0.25)))
    A.put(s, q < 6.4, col("red", 0))
    A.lb[s][q < 5.6] = I["lamp"] + 7
    A.put(s, (np.abs(q - 1.2) < 0.7), col("beige", 5))
    clock(A, I, 66, 671)


def lamps(t, I):
    """The number you have dialled, and the way into the modem."""
    t.lab[519:535, 131:172] = 0
    for k in range(3):
        s = E.wwin(130 + 14 * k, 517, 145 + 14 * k, 535)
        d = E.sd_box(E.XW[s], E.YW[s], 134 + 14 * k, 522 * ASP, 141 + 14 * k, 530 * ASP) - 1.5
        insert(t, s, d, I["digits"] + k)
    p, u = E.T((236, 542)), (0.42, -0.91)
    v = (-u[1], u[0])
    pt = [(p[0] + u[0] * f + v[0] * w, p[1] + u[1] * f + v[1] * w) for f, w in ((9, 0), (1, 8), (1, 3), (-8, 3), (-8, -3), (1, -3), (1, -8))]
    s = E.bwin([(236, 542)], 16, "w")
    insert(t, s, E.sd_poly(E.XW[s], E.YW[s], pt), I["modem"])


CATS = ["....#.....#....", "....##...##....", "....#######....", "....#o###o#....", "....#######....", ".....##o##.....",
        "....#######....", "...##.###.##...", "...#########...", "...#########..#", "..###.###.###.#", "..###.###.###.#", "..###.###.####.",
        "...##.#.#.##..."]
CATB = [".......######....", ".....###o##o###..", "....####o##o####.", ".#...#.#.##o##o##", ".##.##..#####o###", ".######.#########",
        "#o##o##.#########", "#######..########", ".##o###..#######.", "..####..########.", "...#...########..", "....##########...",
        "......######....."]


def cats(t, I):
    """One cat, two places. Each is one colour; the drawing in it is what is under it."""
    c = next(c for c in L["circles"] if c["id"] == "cat")
    s = E.bwin([(c["x"], c["y"])], 16)
    X, Y = E.XM[s], E.YM[s]
    q = np.hypot(X - c["x"], Y - c["y"] * ASP)
    th = np.arctan2(Y - c["y"] * ASP, X - c["x"])
    t.paint(s, E.aa(q - 11.5) * 0.8, (0, 0, 0.02), cover=True)
    lit = -((X - c["x"]) * 0.55 + (Y - c["y"] * ASP) * 0.83) / np.maximum(q, 1)
    t.paint(s, E.aa(q - 10.2), rc("beige", 0.62 + 0.34 * lit - 0.22 * (np.mod(th * 14 / math.pi + (q > 9) * 0.5, 1) < 0.35)), cover=True)
    t.paint(s, E.aa(q - 9.4), col("wood", 0), cover=True)
    w = E.bwin([(c["x"], c["y"])], 14, "w")
    qw = np.hypot(E.XW[w] - c["x"], E.YW[w] - c["y"] * ASP)
    t.lab[w][qw < 11.5] = 0
    t.stamp(w[1].start, w[0].start, qw < 9.0, np.array(CUSHION) / 255.0)
    m = pix(CATB)
    x, y = int(c["x"]) - 8, int(c["y"]) - 6
    t.stamp(x, y, pix(CATB, "o"), col("wood", 0))
    t.lab[y:y + m.shape[0], x:x + m.shape[1]][m] = I["catbed"]
    for k, (dx, dy) in enumerate(((13, -12), (18, -19), (24, -27))):
        z = E.text_mask("Z", F3)
        t.lab[int(c["y"]) + dy:int(c["y"]) + dy + 5, int(c["x"]) + dx:int(c["x"]) + dx + 3][z] = I["zzz"]
    c = next(c for c in L["circles"] if c["id"] == "post")
    m = pix(CATS)
    x, y = int(c["x"]) - 7, int(c["y"]) - 8
    t.stamp(x - 2, y - 2, np.ones((m.shape[0] + 3, m.shape[1] + 4), bool), (0, 0, 0))
    t.lab[y - 2:y + m.shape[0] + 2, x - 2:x + m.shape[1] + 2] = 0
    t.lab[y:y + m.shape[0], x:x + m.shape[1]][m] = I["catpost"]


# ==================================================================== walls
class NoCarrier(K.Table):
    def flush_walls(self):
        """The kit's metal, with the light on it going from the city's steel to lamplight down the table."""
        warm = E.smooth(455 * ASP, 520 * ASP, E.YM)
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if ao:
                self.paint(sl, ao * np.clip(1 - d / 3.2, 0, 1) * (d > 0), (0, 0, 0.02))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if outline:
                self.paint(sl, E.aa(d - 0.75), (0, 0, 0.03))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            gy, gx = np.gradient(d, E.DY, E.DX)
            lit = -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)
            k = E.smooth(0, bevel, -d)
            v = lo + (hi - lo) * (top * k + (0.52 + 0.48 * lit) * (1 - k))
            c = E.rc(ramp, v)
            if ramp == "wall":
                w = warm[sl][..., None]
                c = c * (1 - w) + E.rc("beige", v * 0.92 + 0.06) * w
            self.paint(sl, E.aa(d), c, cover=True, wall=wall)
        self.walls = []

    def index(self, gain=1.0):
        """The kit's reduction, but the city's floor may use only the city's ramps and nothing else may use
        them (a little cyan apart): OFFLINE can then grey the board and only the board."""
        idx = super().index(gain)
        keep, group = E.PAL_LAB.copy(), np.array(E.GROUP)
        small = E.reduce2(self.rgb)

        def only(ban):
            E.PAL_LAB[ban] += 50
            q = E.quantise(small, gain)
            E.PAL_LAB[:] = keep
            return q
        yl = np.arange(H)[:, None]
        free = self.lab == 0
        m = free & (yl > 226)
        low = only(np.isin(group, CITY))
        idx[m] = low[m]
        m &= yl >= TOP
        low = only(np.isin(group, CITY + ("moss", "brick")))
        idx[m] = low[m]
        city_ = np.isin(group, CITY) | (group == "black")
        m = free & (self.cover_w() < 0.02) & (E.BAYER4[yl % 4, np.arange(W)[None] % 4] > (yl - 206) / 34)
        alt = only(~city_)
        idx[m] = alt[m]
        for mask, ramps in self.only_:                        # a surface keeps to its own material's colours
            alt = only(~np.isin(group, ramps + ("black",)))
            m = free & mask & (self.cover_w() < 0.02) & (yl > 238)
            idx[m] = alt[m]
        hard = [E.quantise(small, 0.0)]                       # metal is flat bands: no pattern in it
        E.PAL_LAB[np.isin(group, CITY + ("green",))] += 50
        hard.append(E.quantise(small, 0.0))
        E.PAL_LAB[:] = keep
        m = free & (self.cover_w() > 0.7) & (E.XW > 7) & (E.XW < 313) & (E.YW > 8)
        idx[m] = np.where(yl > 226, hard[1], hard[0])[m]
        return idx

    def seg(self, w, **kw):
        sl = E.bwin([w["a"], w["b"]], w["r"] + 5)
        self.metal(sl, E.sd_seg(E.XM[sl], E.YM[sl], E.T(w["a"]), E.T(w["b"])) - w["r"], **kw)

    def post(self, p, r=3.0, **kw):
        sl = E.bwin([p], r + 5)
        self.metal(sl, E.sd_circle(E.XM[sl], E.YM[sl], E.T(p), r), **dict(dict(top=0.95, bevel=2.2), **kw))


RIM = [(8, 720), (8, 40), (22, 18), (46, 8), (274, 8), (298, 18), (312, 40), (312, 720)]


def walls(t, A, I, ext):
    """Every wall of the layout, as what it is where it stands."""
    out = E.sd_poly(E.XM, E.YM, [E.T(p) for p in RIM])
    t.paint(E.FULL, E.aa(-out), E.up(ext), cover=True)
    t.paint(E.FULL, E.aa(out + 1) * E.smooth(-8, 0, out) * 0.5, (0, 0, 0.02))
    is_gate = lambda w: w["id"] == "gate"                                        # noqa: E731
    for w in L["walls"]:
        a, b = w["a"], w["b"]
        if w["id"] in ("gate", "trunk", "sling", "roof"):    # these are drawn as what they are, below
            continue
        else:
            t.seg(w, top=0.72)
    # the slingshot: a rubber round a cassette
    tri = [(258, 572), (258, 606), (224, 618)]
    sl = E.bwin(tri, 8)
    d = E.sd_poly(E.XM[sl], E.YM[sl], [E.T(p) for p in tri]) - 2.0
    t.metal(sl, np.maximum(d, -d - 3.4), top=0.95, bevel=1.3)
    for p in tri:
        t.post(p, 2.6)
    # posts where a wall ends in the open
    for p in ((28, 110), (292, 110), (30, 140), (290, 140), (212, 508), (270, 532), (281, 558)):
        t.post(p, 2.4)
    cassette(t, I, tri)
    t.flush_walls()
    # the awning over the town's flipper: stripes along its own wall
    w = next(w for w in L["walls"] if w["a"] == [312, 432])
    sl = E.bwin([w["a"], w["b"]], 5)
    d, s = E.pline_st(E.XM[sl], E.YM[sl], [E.T(w["a"]), E.T(w["b"])])
    t.paint(sl, E.aa(d - 1.7) * (np.mod(s, 5) < 2.5) * (E.XM[sl] < 311), col("red", 3))
    # the exchange's cabinet, let into the left wall: what the ball hits is its right-hand face
    w = next(w for w in L["walls"] if w["id"] == "trunk")
    x1, y0, y1 = w["a"][0] + 2.5, w["a"][1] - 2, w["b"][1] + 2
    sl = E.mwin(0, y0 - 4, 20, y1 + 5)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, 2, y0 * ASP, x1, y1 * ASP)
    t.paint(sl, E.aa(d - 1.0), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), rc("green", 0.62 - 0.02 * (X - 2)), cover=True)
    t.paint(sl, E.aa(np.maximum(d, np.minimum(x1 - X - 1.4, Y - (y0 + 1.2) * ASP))), col("beige", 5))
    t.paint(sl, E.aa(d + 1.0) * (Y > (y1 - 2) * ASP), col("green", 0))
    for y in range(int(y0) + 3, int(y0) + 8, 2):
        t.stamp(4, y, np.ones((1, 7), bool), col("green", 0))
    t.stamp(3, int(y0) + 10, np.ones((18, 8), bool), col("black", 0))
    t.lab[int(y0) + 11:int(y0) + 27, 4:10] = I["trunk"]
    for y in range(int(y0) + 14, int(y0) + 27, 4):
        t.stamp(4, y, np.ones((1, 6), bool), col("black", 0))
        t.lab[y, 4:10] = 0
    # her door
    w = GATE
    sl = E.bwin([w["a"], w["b"]], 8)
    d, s = E.pline_st(E.XM[sl], E.YM[sl], [E.T(w["a"]), E.T(w["b"])])
    t.paint(sl, E.aa(d - 3.0), (0, 0, 0.02), cover=True)
    sw = E.bwin([w["a"], w["b"]], 8, "w")
    d, s = E.pline_st(E.XW[sw], E.YW[sw], [E.T(w["a"]), E.T(w["b"])])
    t.lab[sw][d < 3.0] = 0
    t.label(sw, (d < 2.0) & (E.XW[sw] < 311) & (s < s.max() - 1), I["gate"])
    t.stamp(sw[1].start, sw[0].start, (d < 1.0) & (np.abs(s - 28) < 1.2), col("wood", 1))
    t.lab[sw][(d < 1.0) & (np.abs(s - 28) < 1.2)] = 0
    t.seg(dict(a=(311, 539), b=(311, 545), r=2.4), top=0.9)
    t.post((281, 558), 3.0)
    t.flush_walls()


def cassette(t, I, tri):
    sl = E.bwin(tri, 8)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, [E.T(p) for p in tri]) - 2.0
    a = E.aa(d + 2.6)
    u, yl = tri[0][0] - X, Y / ASP
    t.paint(sl, a, rc("roof", 0.45 - 0.010 * (yl - 572)), cover=True)
    t.paint(sl, a * (np.abs(yl - 586) < 1.6), col("beige", 4))
    t.paint(sl, a * (np.abs(yl - 590.6) < 1.1), col("red", 2))
    t.paint(sl, a * (yl > 611) * (np.mod(X, 4) < 2), col("roof", 0))
    q = np.hypot(u - 9.5, Y - 600 * ASP)
    t.paint(sl, a * E.aa(q - 7.2), (0, 0, 0.02))
    t.paint(sl, a * E.aa(np.abs(q - 6.2) - 0.6), col("beige", 5))
    th = np.arctan2(Y - 600 * ASP, u - 9.5)
    t.paint(sl, a * E.aa(q - 4.6), col("beige", 3))
    t.paint(sl, a * E.aa(q - 4.6) * (np.mod(th * 3 / math.pi, 1) < 0.4), col("black", 0))
    t.paint(sl, a * E.aa(q - 1.6), (0, 0, 0.02))


# ============================================================ the phone line
def phone_line(A, I):
    """A cable strung up the right of the table, 16 lengths of it: thin, with a dark casing, on crossarms."""
    fp, _ = E.fillet([E.T(p) for p in L["paths"]["wire"]], 14, 8)
    sl = A.win(246, 120, 312, 522)
    X, Y = A.grid(sl)
    d, s = E.pline_st(X, Y, fp)
    x = 299
    A.rect(x + 3, 262, x + 6, 442, col("night", 0))           # its pole
    A.rect(x + 3, 262, x + 4, 442, col("night", 4), 0.7)
    for y in (276, 330, 384, 424):
        A.rect(x - 7, y, x + 11, y + 2, col("night", 3))
        A.rect(x - 7, y + 2, x + 11, y + 3, col("black", 0), 0.6)
        for dx in (-6, 7):
            A.rect(x + dx, y - 2, x + dx + 2, y, col("night", 6))
    for y in (150, 190, 222, 248):                            # and in the city, staples on the wall
        A.rect(303, y, 310, y + 1, col("violet", 3) if y < 210 else col("night", 5))
    A.put(sl, d < 2.0, col("black", 0), 0.75)
    m = d < 1.05
    A.lb[sl][m] = (I["wire"] + np.clip(np.floor(s / s.max() * 16), 0, 15).astype(int))[m]
    A.put(sl, (s < 1) & (d < 3.2), col("wall", 4), keep=False)


def insert(t, sl, d, idx, hole=None, rim=1.2):
    """A lamp set in the floor: a dark socket, a rim lit from the upper left, the lens."""
    gy, gx = np.gradient(d.astype(np.float32), ASP, 1.0)
    ul = (gx * 0.55 + gy * 0.83) < 0
    x, y = sl[1].start, sl[0].start
    t.stamp(x, y, (d >= 0) & (d < 1.1), (0, 0, 0.02))
    t.stamp(x, y, (d >= 1.1) & (d < 1.1 + rim) & ul, col("beige", 3))
    t.stamp(x, y, (d >= 1.1) & (d < 1.1 + rim) & ~ul, col("wood", 1))
    t.lab[sl][(d >= 0) & (d < 1.1 + rim)] = 0
    t.label(sl, d < 0, idx)


def outside(n1, n3):
    """What lies past the rail: shade blocks at the top, wood at the foot."""
    yl = E.YW / ASP
    cell = np.modf(np.sin(np.floor(E.XW / 4) * 12.98 + np.floor(yl / 4) * 78.23) * 43758.5)[0]
    c = rc("violet", 0.10 + 0.34 * np.abs(cell))
    nn = rc("night", 0.10 + 0.25 * n1)
    w = rc("wood", np.clip(0.36 + 0.4 * (n3 - 0.5) + 0.12 * np.sin(yl * 1.1 + 8 * n1), 0, 1))
    w1, w2 = E.smooth(200, 260, yl)[..., None], E.smooth(450, 510, yl)[..., None]
    return ((c * (1 - w1) + nn * w1) * (1 - w2) + w * w2).astype(np.float32)


def billboard(A, I):
    """Display 1: a wet board on a roof in town, flush; the big sign over it; its scaffold, far behind."""
    x, y = L["displays"][0]
    for a, b in (((x + 6, y + 52), (x + 6, y + 74)), ((x + 122, y + 52), (x + 122, y + 74)), ((x + 44, y + 52), (x + 44, y + 74)),
                 ((x + 84, y + 52), (x + 84, y + 74)), ((x + 6, y + 53), (x + 44, y + 72)), ((x + 44, y + 72), (x + 84, y + 53)),
                 ((x + 84, y + 53), (x + 122, y + 72))):
        A.line([a, b], col("night", 3), -0.1, 0.8)
    A.rect(x - 4, y - 18, x + 132, y + 52, col("black", 0))
    A.rect(x - 4, y - 18, x + 132, y - 17, col("night", 4))
    A.rect(x - 4, y - 18, x - 3, y + 52, col("night", 4))
    A.rect(x + 131, y - 17, x + 132, y + 52, col("night", 2))
    A.rect(x - 4, y + 51, x + 132, y + 52, col("night", 2))
    A.rect(x - 2, y - 2, x + 130, y - 1, col("night", 3))
    for k in range(17):                                       # drops along its foot
        A.rect(x + 1 + 8 * k, y + 52, x + 2 + 8 * k, y + 54 + k % 3, col("night", 6), 0.6)
    A.text(x + 64, y - 16, "NO CARRIER", None, F5, centre=True, sx=2, sy=2, label=I["carrier"])


def monitor(A, I):
    """Display 2: the monitor, let into the floor."""
    x, y = L["displays"][1]
    pts = [(x - 5, y - 8), (x + 126, y - 8), (x + 133, y - 3), (x + 133, y + 17), (x + 129.6, y + 23), (x + 129.6, y + 50),
           (x + 127, y + 52), (x - 2, y + 52), (x - 5, y + 49)]
    s = A.win(x - 8, y - 10, x + 137, y + 56)
    X, Y = A.grid(s)
    d = E.sd_poly(X, Y, [E.T(p) for p in pts])
    A.put(s, np.clip(1.8 - d, 0, 1), col("black", 0), 0.7)
    A.put(s, np.clip(0.5 - d, 0, 1), rc("beige", 0.44 - 0.0012 * (X - x) - 0.16 * (Y / ASP > y + 48)))
    A.put(s, (d < 0.5) & (d > -0.8) & (Y / ASP < y), col("beige", 3))
    A.put(s, (E.sd_box(X, Y, x, y * ASP, x + 128, (y + 48) * ASP) < 1.4) & (d < 0.5), col("beige", 0))
    A.disc(x + 129, y + 34, 4.6, col("black", 0))              # the slingshot's corner stands in a notch in the case
    A.text(x + 3, y - 7, "2:47 AM", col("beige", 0))
    for i in range(16):
        A.rect(x + 74 + 3 * i, y - 6, x + 75 + 3 * i, y - 3, col("beige", 0))
    A.labrect(x + 124, y - 6, x + 127, y - 4, I["led"] + 7)


def displays(t):
    d1, d2 = [], []
    for f in range(8):
        d = K.dots()
        K.dot_text(d, 32, 1, "555-0142", 15, F5, centre=True)
        K.dot_text(d, 32, 9, "TRUNK LINE 3", 10, F3, centre=True)
        xx = np.arange(64)
        yy = 18.5 + 3.6 * np.sin(xx * 0.42 + f * math.pi / 4) * (0.55 + 0.45 * np.sin(xx * 0.13 - f * math.pi / 4))
        for x in xx:
            d[int(round(yy[x])), x] = 15
            for e in (-1, 1):
                q = int(round(yy[x])) + e
                d[q, x] = max(d[q, x], 4)
        d1.append(d)
        d = K.dots()
        K.dot_text(d, 32, 1, "1,250,000", 15, F5, centre=True)
        d[10, 2:62] = 4
        K.dot_text(d, 2, 12, "BLOCK %d" % (40 + f), 12, F3)
        K.dot_text(d, 43, 12, "44:%d" % (59 - f), 12, F3)
        d[18, 2:62] = d[22, 2:62] = d[18:23, 2] = d[18:23, 61] = 5
        for x in range(3, 61):
            d[19:22, x] = 13 if x < 24 + 4 * f else 1
        d2.append(d)
    t.display(*L["displays"][0], d1, 110)
    t.display(*L["displays"][1], d2, 500)


def paint():
    t = NoCarrier("nocarrierb", H, RAMPS, led=[(4, 16, 10), (130, 255, 150)])
    t.title = "NO CARRIER"
    rng = np.random.default_rng(SEED)
    I = make_runs(t)

    def noise(base, oc, seed):
        return E.fbm(np.random.default_rng(seed), base, oc).reshape(H, 2, W, 2).mean((1, 3))
    n1, n2, n3 = noise(60, 5, 1), noise(80, 5, 2), noise(9, 3, 3)
    A = Art()
    city(A, I, rng)
    backdrop(A, I, rng, n1, n2)
    room(A, I, rng, n1, n2, n3)
    back = A.a.copy()
    billboard(A, I)
    street_things(A, I)
    phone_line(A, I)
    modem(A, I)
    monitor(A, I)
    birds(A, I)
    same = np.abs(A.a - back).max(-1) < 1e-4
    yl = np.arange(H)[:, None]
    x, y = L["displays"][1]
    mon = np.zeros((H, W), bool)
    mon[y - 9:y + 54, x - 6:x + 135] = ~same[y - 9:y + 54, x - 6:x + 135]
    t.only_ = [(same & (yl < TOP), ("night", "roof", "amber", "wood", "brick", "moss")), (same & (yl < 330), ("night",)), (mon, ("beige",)),
               (same & (yl >= TOP) & (E.XW > 125), ("wood", "roof", "red", "night", "beige"))]
    t.rgb[:] = E.up(A.a)
    walls(t, A, I, outside(n1, n3))
    ok = (t.cover_w() < 0.35) & (t.lab == 0) & (A.lb > 0)
    t.lab[ok] = A.lb[ok]
    houses(t, I)
    callers(t, I)
    lamps(t, I)
    cats(t, I)
    displays(t)
    t.flipcols = dict(body=[E.RAMP0["beige"] + k for k in (1, 2, 3, 4, 5)], rubber=E.RAMP0["red"] + 3)
    return t, I


def grey(cols, k=0.30, tint=(0.86, 0.95, 1.25), lift=5):
    """What the board looks like with nobody on it."""
    out = []
    for c in cols:
        v = (0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]) * k + lift
        out.append(tuple(min(255, v * f) for f in tint))
    return out


CGA16 = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
         (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85),
         (255, 255, 255)]


def noise_run(rng, n, frames, change, k=1.0):
    """Line noise: every frame a few of the colours are something else. It crawls; it does not strobe."""
    cur = [CGA16[i] for i in rng.integers(0, 16, n)]
    out = []
    for _ in range(frames):
        for q in rng.choice(n, change, replace=False):
            cur[q] = CGA16[rng.integers(0, 16)]
        out.append([tuple(v * k for v in c) for c in cur])
    return out




# A ball the play model really played (play/engine.js, seed 102): x and line in hex, every 50 ms.
BALL = ("0a724b0b422f0c22150c71ff0b21fa09e1f50891f10741ed0601ea04c1e80371e60231e50131e501c1e50251e602e1e80371ea0401ed"
        "0491f00521f405b1f90601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc0601fc"
        "0601fc0601fc0601fc0601fc0601fc0601fc0601fc07522707d22c08423108b23709223d0992440a024c0a72540ae25d0b52660bc270"
        "0c327b0c62820c327c0c126b0c12580c12450c12330c12220c12120c12020c11f30c01e50c01d70c01cb0c01be0c01b30c61ae0cf1ae"
        "0d81ae0e11b00ea1b10f31b40fc1b71051ba1081b11001930f818e0f019c0e81ab0e01ba0d81ca0d01da0c81eb0c11fd0b920f0b1221"
        "0a92350a224809a25d09227208b28709c2770b225f0c92470df2310f521b0fe1ff0fe1f10fe1e310b1dd11b1d912a1d512a1c712a1b9"
        "12a1ab12a19d12a18f12a18112a17312a16512a15712a14a12a13c12a12e12c12012d11212f1041310f61320e81320da1320cc1320be"
        "1320b01320a313209513208711e07d11107b10407a0f70790ea0790dd07a0d107b0c407d0b80800be0830c40860c908b0cf0900d4095"
        "0da09c0e00a30e50aa0eb0b20f00bb0f00b80ef0b50ed0b20ec0af0eb0ae0ea0ac0e90ac0e80ac0e60ad0e50af0e40b10e30b40e20b7"
        "0e10bb0e00c00dd0c10d90c10d50c20d10c30cd0c50c80c20c50ae0c40980c30820c206e0c105a0c00460bf0340be0220bd0100bc018"
        "0bb0200ba0290b90330b803d0b80480be0520c405c0b905d0c005b0c905a0ca0520c80470c603c0c40320c10280bf0200bd0180bb010"
        "0b90140b70180b501d0b30220b10280af02f0ad0360af03b0b603e0bc0420c20470c904c0cf0520d40540d50460d603a0d702e0d7023"
        "0d80180d90110da0160db01b0dc0210dd0280de02f0df0370de03f0dd0480db0510db0500dd0410df0340e20270e401b0e60110e8016"
        "0ea01c0eb0230ed02a0ea0220e40160df0130d90180d401f0ce0250c902d0c30350be03e0b90470bc0500c10590c20610bc0630c2066"
        "0ba0670c10680b806a0be06d0c50710c207a0bc0850b70910b109e0ab0ab0a60b90a00c709a0d60950e608f0f608a10708411807f12a"
        "07913c08213608d12d0981250a211e0ad1180b81120c210d0cd1090d71050e11020ec0ff0f60fe1000fc10b0fc1150fc11f0fd1290fe"
        "12c10012710312310611e10a11a10e11511311111910c11f10812610312e0ff1360fa13f0fb1410ff13e10313c10713b10b13a10f13a"
        "11213b11613c11a13e11e14112214412514712914c12d15112d15612b15d12916312816b12617312417c12318512118f11f19911e1a4"
        "11c1b01151ad10e19310a18e10519c1001ab0fc1ba0d61aa0d11a30e51a30f91a410c1a51201a712c1aa1231ad11b1b11111ad10918e"
        "1041920ff1a30fa1b30f51c50f01d70e91e60d91e50c91e50b91e60a91e70991e80891eb07a1ee06a1f105a1f604a1fa0451fc0451fc"
        "0451fc0451fc0451fc0451fc0451fc0451fc")


def scenes(t, I):
    rng = np.random.default_rng(99)
    base = {k: v["frames"] for k, v in t.runs.items()}
    art = [tuple(c) for c in E.TABLE]
    for name in CITY:
        i, n = E.RAMP0[name], len(E.R[name])
        art[i:i + n] = grey(art[i:i + n], 0.46)
    dim = [K.lerp((14, 16, 24), c, 0.10) for c in NEON]
    dark = lambda k, a, b: [grey(f, a, lift=b) for f in base[k]]                  # noqa: E731
    neon = [dim[:2] + [K.lerp(dim[2], NEON[3], 0.10)] + [K.lerp((20, 6, 8), NEON[3], 0.5 + 0.5 * math.cos(f / 16 * 2 * math.pi))]
            + dim[4:5] + [NEON[5] if f != 11 else dim[5]] + [K.lerp(dim[6], (150, 170, 200), 0.35)] for f in range(16)]
    t.scene("offline", "OFFLINE", "The line is down: the board is dark, the town and the room are warm.", {
        "plasma sky": (dark("plasma sky", 0.26, 7), 260), "callers": (dark("callers", 0.30, 10), 240),
        "doorways": (dark("doorways", 0.20, 6), 300), "neon signs": (neon, 110), "city windows": ([[(16, 18, 26)] * 8], 1000),
        "falling letters": (bits([0.02, 0.02, 0.04, 0.08, 0.14, 0.24, 0.45, 0.02], (120, 160, 190), (10, 24, 50)), 170),
        "bits on the wires": ([[(26, 40, 80)] * 6], 1000), "modem lights": (leds([[0, 0, 0, 0, 0, 0, 1, 1]]), 1000)}, art)
    t.scene("online", "ONLINE", "Connected at 2400: the city, the wires and the modem are alive.")
    t.scene("mom", "MOM!", "She has picked up the phone: line noise on the board, the hall light on, the wires dead.", {
        "plasma sky": (noise_run(rng, 18, 40, 5, 0.62), 90), "callers": (noise_run(rng, 6, 32, 2, 0.8), 90),
        "doorways": (noise_run(rng, 6, 32, 2, 0.8), 90), "city windows": (noise_run(rng, 8, 32, 3), 90),
        "neon signs": ([f[:3] + [(255, 70, 60), f[4], NEON[5], (150, 90, 90)] for f in noise_run(rng, 7, 40, 2)], 100),
        "falling letters": (noise_run(rng, 8, 32, 2, 0.6), 100), "bits on the wires": ([[(26, 40, 80)] * 6], 1000),
        "modem lights": (leds([[1, 0, 0, 1, int(rng.random() < 0.5), 0, 1, 1] for _ in range(32)]), 80),
        "asleep": ([[(52, 28, 20)]], 1000),
        "mom": (lampframes(*mom_colours(), [[1.0 - 0.05 * (1 + math.sin(f / 10 * 2 * math.pi + k)) for k in range(10)] for f in range(10)]), 110),
        "gate": ([[t.runs["gate"]["off"][0]]], 1000), "wire": ([[WIRE_OFF] * 16], 1000)})

    n = 24                                                    # two short rings, with the bell's shake in them
    on = [f < 7 or 11 <= f < 18 for f in range(n)]
    lv = [(1.0 if f % 2 else 0.72) if on[f] else max(0.0, 0.5 - 0.16 * (f - 7 if f < 11 else f - 18)) for f in range(n)]
    t.event("ring", "RING", {
        "wire": ([[K.lerp(WIRE_OFF, (210, 255, 255), v)] * 16 for v in lv], 62),
        "bits on the wires": ([[K.lerp((26, 40, 80), (170, 236, 255), v)] * 6 for v in lv], 62),
        "digits": ([[K.lerp((58, 36, 20), (255, 214, 104), v)] * 3 for v in lv], 62),
        "modem lights": (leds([[1, int(o), 0, 0, 0, 0, 1, 1] for o in on]), 62)}, "Every wire in town flashes, twice.")
    prof = [3 + 7.5 * E.smooth(0, 14, f) * (1 - E.smooth(30, 46, f)) for f in range(47)]
    t.event("door", "DOOR", {"mom": (lampframes(*mom_colours(), [mom_level(float(v)) for v in prof]), 85)},
            "Too much noise: the light under the door grows.")
    for name, top in (("CITY", 0), ("GAP", 130), ("TOWN", 290), ("ROOM", 450), ("BASE", 500)):
        t.view(name, top)
    t.ball([(int(BALL[k:k + 3], 16), int(BALL[k + 3:k + 6], 16), k / 120) for k in range(0, len(BALL), 6)])


if __name__ == "__main__":
    T_, I_ = paint()
    scenes(T_, I_)
    ix = T_.save(os.path.join(HERE, "out"))
    if "--look" in sys.argv:
        o = sys.argv[sys.argv.index("--look") + 1]
        import pickle
        with open(os.path.join(o, "t.pkl"), "wb") as f:
            pickle.dump((ix, {k: getattr(T_, k) for k in ("runs", "scenes", "events", "pal")}), f)
        K.overlay(T_, ix, L, os.path.join(o, "over.png"), 0.6, "online")
        for sid in ("offline", "online", "mom"):
            T_.picture(ix, 0.6, sid, sx=3).save(os.path.join(o, sid + ".png"))
