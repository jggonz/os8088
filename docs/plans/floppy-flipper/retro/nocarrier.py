#!/usr/bin/env python3
"""NO CARRIER: the concept picture (FLOPPY-FLIPPER-RETRO.md section 3), computed.

    python3 docs/plans/floppy-flipper/retro/nocarrier.py [--look DIR]

A PLANNING file. 320 x 700. Three worlds, cool to warm down the table: a city drawn in
text-mode blocks, a sleeping town in the rain, a bedroom desk under a lamp.

HOW IT IS PAINTED. The floor is pixel art at WORLD resolution, kept in `Art`: a picture and,
beside it, the label (palette index) each pixel will carry if it moves. Painting over something
clears its label, so a run can never show through what was put on top of it. Walls, wires,
bezels and sprites then go on at the kit's master resolution and mask the labels they cover.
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
    ("cyan", [(0, 24, 40), (0, 58, 80), (0, 112, 136), (36, 186, 204), (150, 246, 250)]),
    ("magenta", [(32, 6, 40), (76, 14, 82), (140, 28, 136), (216, 62, 190), (255, 156, 236)]),
    ("violet", [(14, 9, 38), (26, 18, 68), (46, 34, 116), (86, 68, 184), (152, 136, 244)]),
    ("green", [(6, 42, 34), (18, 104, 66), (92, 222, 116)]),
    ("red", [(56, 8, 18), (116, 18, 30), (192, 40, 44), (255, 100, 78)]),
    ("gold", [(64, 44, 14), (150, 108, 28), (246, 206, 84)]),
    ("roof", [(26, 16, 36), (46, 28, 52), (74, 46, 70), (110, 74, 94)]),
]
CITY = ("cyan", "magenta", "violet", "gold")           # the ramps the board owns: OFFLINE greys them

# ---------------------------------------------------------------- positions --
CX = 150.0
PF = (8, 4, 292, 678)
PL = (296, 60, 318, 696)
D1 = (56, 292)                                          # display 1, the exchange
D2 = (88, 548)                                          # display 2, the monitor
UP = [(228, 462), (240, 424), (252, 384), (252, 236), (253, 185)]
DOWN = [(150, 256), (128, 266), (60, 267), (39, 288), (39, 536), (42, 562)]
BUMPERS = [(93, 72), (207, 72), (226, 110), (74, 110)]
HANDLES = ["RAVEN", "NULL", "KIWI", "ORBIT"]
UFLIP = [((112, 227), (138, 239)), ((188, 227), (162, 239))]
FLIP = [((100, 648), (137, 666)), ((200, 648), (163, 666))]
SLING = [[(52, 570), (52, 604), (86, 616)], [(248, 570), (248, 604), (214, 616)]]
DOORS = [("FILES", 70), ("DOORS", 150), ("CHAT", 230)]
DOOR_Y = (145, 173)
KEYS = "123456789*0#"
KEY0, KEYP = (126, 381), (24, 17)
BANK = (113, 354)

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


CWIN = [(90, 240, 255), (255, 110, 220), (255, 232, 110), (120, 255, 160), (190, 180, 255), (60, 190, 240),
        (255, 150, 90), (230, 90, 210), (210, 250, 255), (120, 130, 255)]
TWIN = [(255, 196, 92), (255, 176, 70), (250, 210, 126), (255, 162, 60), (236, 190, 110), (255, 220, 150),
        (240, 150, 64), (180, 206, 255)]
NEON = [(70, 240, 255), (255, 214, 70), (110, 255, 130), (255, 90, 210), (150, 130, 255), (255, 130, 60),
        (90, 200, 255), (255, 70, 60)]
LED_ON = [(90, 255, 110), (90, 255, 110), (255, 70, 50), (255, 70, 50), (255, 60, 50), (255, 60, 50), (90, 255, 110),
          (90, 255, 110)]
ARROW = [(120, 240, 255), (255, 214, 90), (120, 240, 255), (120, 240, 255), (120, 255, 140), (255, 120, 210)]
LADDER = [(255, 200, 80), (255, 170, 60), (255, 130, 50), (255, 90, 60)]
PLASMA = [(20, 12, 58), (40, 18, 92), (84, 24, 122), (132, 30, 128), (150, 40, 116), (96, 30, 130), (48, 34, 134),
          (20, 56, 142), (8, 92, 146), (14, 116, 140), (12, 76, 132), (22, 34, 100)]


def lampframes(on, off, pat):
    return [[K.lerp(off[k], on[k], float(p[k])) for k in range(len(on))] for p in pat]


def dimmed(cols, k=0.16, base=(6, 6, 12)):
    return [K.lerp(base, c, k) for c in cols]


def make_runs(t):
    rng = np.random.default_rng(SEED)
    I = {}
    I["plasma"] = t.run("plasma sky", 20, flow(20, PLASMA, sub=2), 80)
    up_p = [2, 1, 0.1, 1, 1, 0.1, 0.55, 0.05, 0.25, 0]
    dn_p = [2, 0.1, 1, 0.1, 0.7, 0.05, 0.4, 0.05, 0.05, 0]
    I["up"] = t.run("bits up", 10, bits(up_p[::-1], (70, 240, 255), (4, 26, 40)), 55)
    I["down"] = t.run("bits down", 10, bits(dn_p[::-1], (255, 170, 60), (40, 18, 10)), 95)
    pat = np.ones((96, 8), np.float32)
    for a_, b_, k in ((10, 12, 0), (13, 14, 0), (50, 51, 1), (30, 31, 2), (32, 35, 2), (70, 71, 3), (72, 73, 3)):
        pat[a_:b_, k] = 0.25
    pat[:, 4] = 0.55 + 0.45 * np.sin(np.arange(96) / 96 * 2 * math.pi * 3)
    pat[:, 5] = (np.arange(96) % 24 < 17)
    pat[:, 6] = (np.arange(96) % 32 < 22)
    pat[:, 7] = 0.30 + 0.12 * np.sin(np.arange(96) / 96 * 2 * math.pi * 4)
    I["neon"] = t.run("neon signs", 8, lampframes(NEON, dimmed(NEON, 0.2), pat), 90, "lamp")
    I["cwin"] = t.run("city windows", 10, lampframes(CWIN, dimmed(CWIN, 0.2, (8, 6, 22)),
                                                     irregular(rng, 10, 64, 0.62, fade=0)), 130, "lamp")
    I["twin"] = t.run("town windows", 8, lampframes(TWIN, [(26, 26, 44)] * 7 + [(30, 40, 70)],
                                                    irregular(rng, 8, 72, 0.9, (8, 30), 1)), 260, "lamp")
    rp = [0, 0, 0, 0.12, 0.3, 0.55, 1, 0.45]
    I["rain"] = t.run("rain", 8, bits(rp, (150, 186, 236), (12, 19, 44)), 45)
    bc = []
    for f in range(20):
        v = max(0.0, math.cos((f / 20) * 2 * math.pi)) ** 1.5
        bc.append([K.lerp((70, 8, 14), (255, 84, 60), v), K.lerp((18, 22, 56), (150, 28, 40), v),
                   K.lerp((18, 28, 62), (74, 22, 54), v)])
    I["beacon"] = t.run("beacon", 3, bc, 90)
    I["led"] = t.run("modem lights", 8, lampframes(LED_ON, dimmed(LED_ON, 0.2, (20, 10, 8)), leds_online(rng)), 80,
                     "lamp")
    I["lamp"] = t.run("lamp glow", 9, lamp_frames(1.0, 0.055), 120)
    I["key"] = t.run("keypad", 12, keys_attract(), 160, "lamp")
    I["conn"] = t.run("CONNECT", 7, lampframes([(255, 216, 96)] * 7, [(74, 48, 22)] * 7,
                                               [[1.0 if (k <= f - 2 and f < 14) or (f >= 14 and f % 2) else 0.12
                                                 for k in range(7)] for f in range(18)]), 220, "lamp")
    I["clock"] = t.run("clock", 2, [[(255, 74, 48), (255, 74, 48) if f < 4 else (50, 12, 12)] for f in range(8)], 125)
    I["door"] = t.run("door light", 10, [door_level(3.2 + 0.4 * math.sin(f / 16 * 2 * math.pi)) for f in range(16)],
                      140, "fill")
    ap = [[1.0 if (f // 3) % 6 == k or (f // 3 + 3) % 6 == k else 0.12 for k in range(6)] for f in range(18)]
    I["arrow"] = t.run("shot arrows", 6, lampframes(ARROW, dimmed(ARROW, 0.2, (8, 10, 18)), ap), 170, "lamp")
    lp = [[1.0 if k <= (f // 4) - 1 else 0.1 for k in range(4)] for f in range(20)]
    I["ladder"] = t.run("speed ladder", 4, lampframes(LADDER, dimmed(LADDER, 0.2, (24, 14, 10)), lp), 150, "lamp")
    I["bump"] = t.run("callers", 6, flow(6, [(60, 10, 70), (190, 40, 170), (255, 170, 240), (255, 250, 255),
                                             (120, 220, 255), (30, 70, 150)], sub=2), 60)
    I["portal"] = t.run("doorways", 8, flow(8, [(20, 10, 60), (50, 40, 150), (70, 130, 230), (150, 240, 255),
                                                (240, 255, 255), (90, 170, 240), (40, 60, 170)], sub=2, turn=1), 65)
    I["chase"] = t.run("orbit chase", 6, bits([0, 0.05, 0.15, 0.35, 0.7, 1], (140, 220, 255), (14, 22, 44)), 100)
    I["reel"] = t.run("cassette reels", 4, bits([1, 0.45, 0.1, 0.1], (240, 222, 190), (60, 44, 40)), 130)
    return I


def leds_online(rng, frames=60):
    """HS AA CD OH steady, RD busy, SD a short answer after a burst, TR and MR steady."""
    p = np.ones((frames, 8), np.float32)
    p[:, 1] = 0
    rd = irregular(rng, 1, frames, 0.6, (1, 4))[:, 0]
    rd[20:26] = 0
    rd[46:52] = 0
    p[:, 4] = rd
    p[:, 5] = 0
    p[[21, 23, 24, 47, 49, 50], 5] = 1
    return p


def lamp_frames(level, amp, n=30):
    st = [(26, 13, 12), (48, 25, 18), (78, 44, 26), (112, 67, 36), (148, 93, 48), (184, 122, 64), (216, 154, 86),
          (242, 190, 118), (255, 224, 162)]
    return [[tuple(min(255, c * (level + amp * (k / 8 + 0.3) * math.sin(2 * math.pi * f / n))) for c in st[k])
             for k in range(9)] for f in range(n)]


def door_level(v):
    """The light along the floor: full out to v of 10 steps, then a soft end."""
    out = []
    for k in range(10):
        f = min(1.0, max(0.0, (v - k) / 3)) ** 1.2
        out.append(K.lerp(K.lerp((44, 23, 16), (30, 15, 13), k / 9), K.lerp((255, 236, 170), (112, 66, 34), (k / 9) ** 1.25), f))
    return out


def keys_attract():
    pat = []
    for f in range(24):
        p = [0.16] * 12
        for j, k in enumerate((f // 2, f // 2 - 1, f // 2 + 6)):
            p[k % 12] = max(p[k % 12], (1.0, 0.5, 0.8)[j])
        pat.append(p)
    on = [(255, 226, 150)] * 12
    return lampframes(on, [(40, 44, 66)] * 12, pat)


# ================================================================== the city
def city(A, I, rng):
    """Text-mode: every shape sits on a grid of 4 x 4 half blocks."""
    # the sky: a plasma in shade blocks
    sl = A.win(5, 4, 318, 176)
    gx, gy = np.arange(sl[1].start, sl[1].stop) // 4 * 4 + 2.0, np.arange(sl[0].start, sl[0].stop) // 4 * 4 + 2.0
    X, Y = np.meshgrid(gx, gy * ASP)
    p = (np.sin(X / 34 + 1.2 * np.sin(Y / 40)) + np.sin(Y / 23 + 0.8 * np.sin(X / 52)) +
         np.sin((X + Y) / 47 + 0.6) + 0.9 * np.sin(np.hypot(X - 190, Y + 30) / 26))
    cell = E.up(np.random.default_rng(8).random((80, 80)).astype(np.float32))
    cell = np.repeat(np.repeat(cell[::2, ::2], 4, 0), 4, 1)[:X.shape[0], :X.shape[1]]
    v = (p * 0.27 + 4) * 20 + 2.2 * (cell - 0.5)             # each character a little off its neighbours: line noise finds it
    A.a[sl] = col("violet", 1)
    thr = np.floor(bayer(sl) * 4) / 4
    A.lb[sl] = I["plasma"] + (np.floor(v).astype(int) + (np.floor((v % 1) * 4) / 4 > thr)) % 20

    def windows(x0, y0, x1, y1, ramp, style, dens):
        for y in range(y0, y1 - 2, 6 if style != 1 else 5):
            for x in range(x0, x1 - 1, 4):
                u = rng.random()
                if style == 1:                               # ribbon glass
                    A.rect(x, y, x + 3, y + 2, col(ramp, 0 if u < 0.55 else 2))
                    if u > 1 - dens * 0.6:
                        A.labrect(x, y, x + 3, y + 2, I["cwin"] + int(rng.integers(10)))
                else:
                    A.rect(x, y, x + 2, y + 3, col(ramp, 0) if u < 0.5 else col(ramp, 2))
                    if u > 1 - dens:
                        A.labrect(x, y, x + 2, y + 3, I["cwin"] + int(rng.integers(10)))

    def shade(x0, y0, x1, y1, c, k):
        """A shade block: k quarters of the pixels, in the fixed pattern of the character."""
        sl_ = A.win(x0, y0, x1, y1)
        A.put(sl_, bayer(sl_) < k / 4, c)

    def bld(x0, x1, top, ramp, style=0, dens=0.35, base=173, far=False):
        dk = 0 if far else 1
        A.rect(x0, top, x1, base, col(ramp, dk))
        w = x1 - x0
        shade(x1 - w // 3, top, x1, base, col(ramp, 0) if not far else col("black", 0), 2)
        A.rect(x1 - 2, top, x1, base, col("violet", 0))
        A.rect(x0, top, x0 + 1, base, col(ramp, 3 if not far else 2))
        if not far:
            A.rect(x0 + 1, top, x0 + 2, base, col(ramp, 2))
        A.rect(x0, top, x1 - 1, top + 1, col(ramp, 4 if not far else 2))
        if not far:
            A.rect(x0 + 1, top + 1, x1 - 2, top + 2, col(ramp, 2))
        windows(x0 + 4, top + 5, x1 - 3, base - 3, ramp, style, dens)

    # the far skyline, low and dim, then the near one
    x = 28
    while x < 272:
        w = int(rng.integers(3, 7)) * 4
        bld(x, x + w, 4 * int(rng.integers(26, 34)), ["violet", "violet", "cyan", "magenta"][rng.integers(4)],
            int(rng.integers(2)), 0.16, far=True)
        x += w
    near = [(28, 48, 104, "cyan", 1), (48, 60, 120, "magenta", 0), (88, 104, 92 + 28, "violet", 1),
            (104, 124, 108, "cyan", 0), (176, 192, 100, "violet", 0), (192, 212, 124, "magenta", 1),
            (244, 256, 128, "violet", 0), (252, 274, 100, "cyan", 1), (60, 88, 128, "violet", 0),
            (212, 246, 128, "cyan", 0)]
    for x0, x1, top, ramp, style in near:
        bld(x0, x1, top, ramp, style)
        u = rng.integers(4)
        if u == 0:                                           # a stepped penthouse
            A.rect(x0 + 4, top - 4, x1 - 8, top, col(ramp, 1))
            A.rect(x0 + 4, top - 4, x1 - 8, top - 3, col(ramp, 3))
        elif u == 1:                                         # a mast
            A.rect(x0 + 6, top - 14, x0 + 7, top, col(ramp, 3))
            for k in (0, 4, 8):
                A.rect(x0 + 5 - k // 4, top - 11 + k, x0 + 8 + k // 4, top - 10 + k, col(ramp, 3))
        elif u == 2:                                         # a tank
            A.rect(x1 - 10, top - 6, x1 - 4, top - 1, col(ramp, 2))
            A.rect(x1 - 10, top - 6, x1 - 4, top - 5, col(ramp, 4))
    # roof signs
    for x0, y0, s, n in ((29, 93, "BBS", 5), (252, 89, "ANSI", 6)):
        w = 4 * len(s) + 3
        A.rect(x0, y0, x0 + w, y0 + 9, col("black", 0))
        A.rect(x0, y0, x0 + w, y0 + 1, col("violet", 3))
        A.text(x0 + 2, y0 + 2, s, None, label=I["neon"] + n)

    # the sysop's tower: four tiers, a double-line frame, its name down the front
    tiers = [(122, 178, 122), (128, 172, 92), (136, 164, 66), (142, 158, 56)]
    for x0, x1, top in tiers:
        A.rect(x0, top, x1, 173, col("violet", 1))
        shade(x0 + (x1 - x0) // 2 + 6, top, x1, 173, col("violet", 0), 2)
        A.rect(x0, top, x1, top + 1, col("violet", 4))
        A.rect(x0, top + 2, x1, top + 3, col("violet", 3))
        for a_, b_, c_ in ((x0, x0 + 1, 4), (x0 + 2, x0 + 3, 3), (x1 - 3, x1 - 2, 2), (x1 - 1, x1, 2)):
            A.rect(a_, top, b_, 173, col("violet", c_))
    for x0, x1, top, nxt in ((128, 172, 92, 122), (122, 178, 122, 140), (136, 164, 66, 92)):
        for y in range(top + 6, nxt - 2, 5):
            for x in list(range(x0 + 5, 142, 4)) + list(range(159, x1 - 4, 4)):
                A.rect(x, y, x + 2, y + 3, col("violet", 0))
                if rng.random() < 0.5:
                    A.labrect(x, y, x + 2, y + 3, I["cwin"] + int(rng.integers(10)))
    A.rect(149, 30, 151, 56, col("violet", 4))               # the mast and its aerials
    for y, w in ((36, 3), (42, 5), (48, 7)):
        A.rect(150 - w, y, 150 + w, y + 1, col("violet", 4))
    A.labrect(148, 27, 152, 31, I["neon"] + 7)
    for k, r in enumerate((9, 15, 21)):                      # and what it sends
        sl_ = A.win(120, 8, 180, 50)
        X, Y = A.grid(sl_)
        q = np.hypot(X - 150, Y - 29 * ASP)
        m = (np.abs(q - r) < 0.7) & (np.abs(X - 150) > np.abs(Y - 29 * ASP) * 1.1)
        A.lb[sl_][m] = I["chase"] + (2 * k) % 6
    A.glow(150.5, 92, 24, (1, 0.25, 0.7), 0.22, 1.3)
    A.rect(144, 62, 157, 121, col("black", 0))
    A.rect(143, 62, 144, 121, col("violet", 3))
    A.rect(157, 62, 158, 121, col("violet", 2))
    for k, ch in enumerate("SYSOP"):
        A.text(148, 66 + 11 * k, ch, None, F5, label=I["neon"] + 3)

    # the plaza: a wet grid in perspective, with the street's light in it
    sl = A.win(8, 173, 292, 252)
    X, Y = A.grid(sl)
    A.a[sl] = col("violet", 0)
    A.lb[sl] = 0
    ys = (np.arange(sl[0].start, sl[0].stop) - 173).astype(np.float32)
    ref = A.a[np.clip(172 - (ys * 1.7).astype(int), 40, 172)][:, sl[1]]
    f_ = np.clip(1 - ys / 60.0, 0, 1)[:, None, None]
    lbr = A.lb[np.clip(172 - (ys * 1.7).astype(int), 40, 172)][:, sl[1]]
    ref = np.where((lbr >= I["cwin"])[..., None], col("cyan", 2), ref)
    rip = ((np.arange(sl[0].start, sl[0].stop) % 3) != 0)[:, None, None]
    A.a[sl] = A.a[sl] * (1 - 0.55 * f_ * rip) + ref * 0.55 * f_ * rip
    depth = (Y - 146 * ASP) / (60 * ASP)
    vx = np.abs(np.mod((X - 150) / np.maximum(depth, 0.2) + 14, 28) - 14) * depth
    hz = np.abs(np.mod(7.0 / np.maximum(depth, 0.2) + 0.5, 1) - 0.5) * depth * depth * 11
    A.put(sl, np.clip(1.0 - np.minimum(vx, hz) * 1.2, 0, 1), col("magenta", 2), 0.62)

    # the doorways
    for (s, x), n, tint in zip(DOORS, (0, 1, 2), ((0.2, 0.9, 1), (1, 0.8, 0.25), (0.15, 1, 0.75))):
        y0, y1 = DOOR_Y
        A.glow(x, y0 - 8, 20, tint, 0.10 if s == "DOORS" else 0.18)
        A.rect(x - 18, y0 - 14, x + 19, y1, col("black", 0))
        A.rect(x - 18, y0 - 14, x + 19, y0 - 13, col("violet", 3))
        A.rect(x - 18, y0 - 4, x + 19, y0 - 3, col("violet", 3))
        A.rect(x - 18, y0 - 14, x - 17, y1, col("violet", 3))
        A.rect(x + 18, y0 - 14, x + 19, y1, col("violet", 2))
        A.text(x, y0 - 12, s, None, F5, centre=True, label=I["neon"] + n)
        sl_ = A.win(x - 11, y0 - 1, x + 12, y1)
        X, Y = A.grid(sl_)
        q = np.maximum(np.abs(X - x - 0.5) / 12.0, np.abs(Y - (y1 - 11) * ASP) / np.where(Y > (y1 - 11) * ASP, 13.2, 20.0))
        v_ = np.floor(7.5 * np.log(np.maximum(q, 0.09)) / math.log(6.5)).astype(int)      # square rings, going in
        A.lb[sl_] = I["portal"] + v_ % 8
        # its light on the wet ground
        sl_ = A.win(x - 30, y1, x + 31, y1 + 34)
        X, Y = A.grid(sl_)
        dy = Y / ASP - y1
        g = np.clip(1 - np.abs(X - x) / (12 + dy * 0.5), 0, 1) ** 0.7 * np.clip(1 - dy / 34, 0, 1) ** 1.3
        A.a[sl_] += (1 - A.a[sl_]) * np.array(tint, np.float32) * (0.62 * g * (0.75 + 0.25 * ((dy % 3) > 1)))[..., None]

    # the wires between the callers: box-drawing lines, right angles only
    for (x0, y0), (x1, y1) in ((BUMPERS[0], BUMPERS[3]), (BUMPERS[1], BUMPERS[2])):
        for d in (0, 2):
            A.rect(min(x0, x1) + d, y0 + d, max(x0, x1) + 1, y0 + 1 + d, col("cyan", 3))
            A.rect(x1 + d, y0 + d, x1 + 1 + d, y1, col("cyan", 3))
    for x0, x1, y in ((BUMPERS[0][0], 136, 72), (164, BUMPERS[1][0], 72)):
        for d in (0, 2):
            A.rect(x0, y + d, x1, y + 1 + d, col("cyan", 3))
            for x in range(x0 + 14, x1 - 2, 3):
                A.labrect(x, y + 1, x + 2, y + 2, I["up"] + (x // 3) % 10)
    for (x, y), s in zip(BUMPERS, HANDLES):
        w = len(s) * 4 + 3
        A.rect(x - w // 2, y + 13, x - w // 2 + w, y + 21, col("black", 0))
        A.rect(x - w // 2, y + 13, x - w // 2 + w, y + 14, col("cyan", 2))
        A.text(x - w // 2 + 2, y + 15, s, col("cyan", 4))


# ================================================================== the town
def town(A, I, rng, n1, n2):
    y0, y1 = 214, 484
    sl = A.win(8, y0, 292, y1)
    X, Y = A.grid(sl)
    yl = Y / ASP
    # below the upper table's walls the city's letters come loose and turn to rain
    g = 0.10 + 0.36 * E.smooth(236, 372, yl) + 0.26 * (n1[sl] - 0.5)
    fade = E.smooth(214, 246, yl)
    A.put(sl, np.maximum(fade, 0), rc("night", g))
    cl = E.smooth(0.50, 0.74, n2[sl]) * E.smooth(244, 262, yl) * E.smooth(372, 330, yl)
    A.put(sl, cl * 0.45, col("night", 4), keep=True)
    for x in range(34, 268, 7):
        y = 214 + int(rng.integers(0, 10))
        for k in range(int(rng.integers(3, 8))):
            c = K.lerp(col("cyan", 3), col("night", 3), min(1, k / 5))
            A.text(x, y + 7 * k, "01#%/+"[rng.integers(6)], c, al=max(0.25, 0.9 - 0.14 * k))

    # the moon, behind its cloud
    mx, my = 208, 283
    A.glow(mx, my, 30, (0.42, 0.58, 0.95), 0.34)
    A.glow(mx, my, 17, (0.6, 0.72, 1.0), 0.25)
    sm = A.win(mx - 14, my - 14, mx + 14, my + 14)
    Xm, Ym = A.grid(sm)
    q = np.hypot(Xm - mx, Ym - my * ASP)
    lit = np.clip(0.95 - 0.035 * (Xm - mx) - 0.03 * (Ym - my * ASP) - 0.35 * E.smooth(8, 12, q), 0.35, 1)
    A.put(sm, np.clip(0.5 + 11.5 - q, 0, 1), rc("wall", lit))
    for cx_, cy_, r in ((-4, -3, 2.8), (3, 2, 3.4), (-3, 5, 1.9), (5, -5, 1.6), (0, -8, 1.3), (-7, 2, 1.2)):
        A.disc(mx + cx_, my + cy_ / ASP, r, col("wall", 3), 0.75)
        A.disc(mx + cx_ + 0.6, my + (cy_ + 0.7) / ASP, r - 0.8, col("wall", 4), 0.8)
    for y, a_, b_, al in ((288, 192, 214, 0.75), (291, 198, 226, 0.85), (293, 194, 212, 0.6), (277, 206, 236, 0.4), (274, 218, 243, 0.3)):
        A.line([(a_, y), (b_, y)], col("night", 4), 0.8, al)

    # stars in the gaps of the cloud
    for _ in range(90):
        x, y = int(rng.integers(30, 270)), int(rng.integers(244, 330))
        if n2[y, x] < 0.52 and math.hypot(x - mx, y - my) > 20:
            A.rect(x, y, x + 1, y + 1, col("night", int(rng.integers(5, 8))), 0.9)

    # the far hills, with the lights of the next town
    for k, (yb, amp, c) in enumerate(((342, 9, col("night", 2)), (354, 7, col("night", 1)))):
        xs = np.arange(30, 271)
        top = yb + amp * np.sin(xs / (19.0 + 5 * k) + k * 2) + 3 * np.sin(xs / 7.0 + k)
        for x, t_ in zip(xs, top):
            A.rect(x, int(t_), x + 1, 440, c)
            A.rect(x, int(t_), x + 1, int(t_) + 1, col("night", 4 - k), 0.8)
        for _ in range(26):
            x = int(rng.integers(32, 268))
            y = int(top[x - 30]) + int(rng.integers(2, 9))
            A.labrect(x, y, x + 1, y + 1, I["twin"] + int(rng.integers(8)))

    water_tower(A, I, 225, 334)

    def bush(x, y, r):
        for _ in range(int(r * 5)):
            a_, d_ = rng.uniform(0, 2 * math.pi), r * math.sqrt(rng.random())
            px, py = x + d_ * math.cos(a_), y - abs(d_ * math.sin(a_)) * 0.8
            A.rect(px, py, px + 2, py + 1, rc("night", 0.12 + 0.3 * (1 - d_ / r) * (math.sin(a_) > 0) + 0.08 * rng.random()))

    def tree(x, y, h):
        A.rect(x, y - h // 3, x + 2, y, col("roof", 0))
        for k in range(h):
            w = 1 + (k % 6) * 0.8 + k * 0.17
            yy = y - h - 2 + k
            A.rect(x + 1 - w, yy, x + 1 + w, yy + 1, col("night", 1 if (k % 6) > 3 else 2))
            A.rect(x + 1 - w, yy, x + 1 - w * 0.3, yy + 1, col("night", 3), 0.7)

    # the houses, far row then near row
    house(A, I, rng, 62, 106, 393, 16, 20, "roof", gable=(66, 84), chim=96)
    house(A, I, rng, 196, 238, 396, 15, 19, "night", gable=(216, 234), chim=203)
    tree(56, 402, 26)
    tree(238, 404, 24)
    A.rect(44, 393, 108, 440, col("night", 1), 0.75)
    A.rect(192, 396, 246, 440, col("night", 1), 0.75)
    fence(A, 46, 108, 398)
    fence(A, 192, 246, 401)
    house(A, I, rng, 52, 104, 437, 18, 22, "night", gable=(82, 103), chim=60, door=66)
    house(A, I, rng, 194, 240, 437, 18, 21, "roof", gable=(195, 215), chim=230, door=222)
    for x, r in ((48, 6), (106, 5), (191, 5), (243, 6)):
        bush(x, 438, r)

    # the wet road: what stands above it, upside down, broken by ripples
    ry = 440
    n = y1 - ry
    src = np.clip(ry - 2 - (np.arange(n) * 1.15).astype(int), 300, ry)
    rows = A.a[src].copy()
    lb = A.lb[src]
    warm = lb >= I["twin"]
    warm &= lb < I["twin"] + 8
    rows[warm] = col("amber", 1)
    for k in range(n):
        rows[k] = np.roll(rows[k], int(round(1.4 * math.sin(k * 1.9) * (k / n + 0.3))), 0)
    rows = (rows + np.roll(rows, 1, 0) + np.roll(rows, -1, 0) + np.roll(rows, 2, 0)) / 4
    k_ = (np.linspace(0.85, 0.40, n) * (0.7 + 0.3 * ((np.arange(n) % 4) < 2)))[:, None, None]
    road = rc("night", 0.13 + 0.16 * n1[ry:y1])
    A.a[ry:y1, 8:292] = (road * (1 - 0.35 * k_) + rows * k_)[:, 8:292]
    A.lb[ry:y1, 8:292] = 0
    A.rect(30, ry - 2, 270, ry - 1, col("night", 5))
    A.rect(30, ry - 1, 270, ry, col("night", 3))
    A.rect(30, ry, 270, ry + 1, col("night", 0))
    for x in range(36, 268, 26):                              # the centre line, and puddle rings
        A.poly([(x, 464), (x + 13, 464), (x + 11, 467), (x - 3, 467)], col("beige", 3), 0.75)
    for _ in range(16):
        x, y, r = rng.integers(44, 262), rng.integers(446, 480), rng.uniform(2, 4.5)
        s_ = A.win(x - 6, y - 4, x + 7, y + 4)
        Xr, Yr = A.grid(s_)
        A.put(s_, np.clip(0.8 - np.abs(np.hypot(Xr - x, (Yr - y * ASP) * 2.2) - r), 0, 1), col("night", 5), 0.6)

    # rain: slanted streaks on whatever is dark
    lum = A.a @ np.array([0.3, 0.59, 0.11], np.float32)
    for _ in range(300):
        x, y = int(rng.integers(30, 268)), int(rng.integers(246, 470))
        ln, ph = int(rng.integers(8, 20)), int(rng.integers(8))
        for k in range(ln):
            px, py = x - k // 4, y + k
            if 30 <= px < 270 and py < 480 and A.lb[py, px] == 0 and lum[py, px] < 0.17 and k % 8 < 7:
                A.lb[py, px] = I["rain"] + (k + ph) % 8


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
    A.rect(x0 + 7, ridge - 1, x1 - 7, ridge, col(rr, 6 if rr == "night" else 3))
    A.rect(x0 - 2, top, x1 + 2, top + 1, col("wall", 1))
    A.line([(x0 + 7, ridge), (x0 - 2, top)], col(rr, 5 if rr == "night" else 3), 0.2)

    def window(x, y, w=6, h=7, idx=None):
        idx = I["twin"] + int(rng.integers(7)) if idx is None else idx
        A.glow(x + w / 2, y + h / 2, 8, (1, 0.66, 0.25), 0.22)
        A.rect(x - 1, y - 1, x + w + 1, y + h + 1, col("beige", 2))
        A.rect(x - 1, y + h + 1, x + w + 2, y + h + 2, col("night", 0))
        A.rect(x, y, x + w, y + h, col("amber", 1))
        A.labrect(x, y, x + w, y + h, idx)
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


LAMP_AT = (70, 519)


def room(A, I, rng, n1, n2, n3):
    lx, ly = LAMP_AT
    X, Y = E.XW, E.YW
    d = np.hypot((X - lx - 34) / 1.35, (Y - (ly + 26) * ASP))
    glow = np.exp(-(d / 74.0) ** 2) * 0.72 + 0.30 * np.exp(-(d / 150.0) ** 2)
    wood = grain(n1, n2, n3)

    def lit(sl, base, mask=None):
        """Lay a surface (base 0..1) under the lamp: near the lamp it breathes, far off it is paint."""
        v = np.clip((base[sl] if base.shape == (H, W) else base) * (0.34 + 1.02 * glow[sl]) + 0.10 * glow[sl], 0, 1)
        m = np.ones(v.shape, bool) if mask is None else mask
        A.put(sl, m, rc("wood", np.clip(v * 1.02, 0, 0.98)))
        lv = np.clip(v * 8.2 + bayer(sl) - 0.5, 0, 8).astype(int)
        near = m & (glow[sl] > 0.30 + 0.12 * bayer(sl))
        A.lb[sl][near] = (I["lamp"] + lv)[near]

    # the wall under the window: striped paper
    sl = A.win(8, 488, 292, 532)
    st = 0.36 + 0.05 * (np.mod(X, 12) < 6) + 0.05 * ((np.mod(X, 12) == 3.5) & (np.mod(np.floor(Y / ASP), 6) < 2)) \
        + 0.10 * (n3 - 0.5)
    lit(sl, st)
    # the desk
    sl = A.win(8, 530, 292, 682)
    lit(sl, wood)
    A.rect(8, 529, 292, 530, col("wood", 6), 0.5)
    A.rect(8, 528, 292, 529, col("wood", 0), 0.8)

    # the sill: rain light above, lamp light below
    for y, r_, i in ((480, "night", 1), (481, "night", 6), (482, "wall", 4), (483, "beige", 4), (484, "beige", 3),
                     (485, "beige", 3), (486, "beige", 2), (487, "beige", 1), (488, "wood", 0), (489, "wood", 1)):
        A.rect(8, y, 292, y + 1, col(r_, i))
    for x in range(9, 290, 1):
        if rng.random() < 0.16:
            A.rect(x, 482, x + 2, 483, col("wall", 6))
    # on the sill: a plant, a mug, a row of disks
    plant(A, rng, 114, 481)
    for k in range(6):
        x = 134 + 4 * k
        c = ("red", 2) if k % 3 == 0 else ("beige", 3) if k % 3 == 1 else ("night", 5)
        A.rect(x, 468 + (k == 4), x + 3, 482, col("wood", 0))
        A.rect(x, 468 + (k == 4), x + 1, 482, col(*c))
        A.rect(x + 1, 470, x + 2, 474, col("beige", 4))
    A.rect(166, 471, 174, 482, col("beige", 3))
    A.rect(166, 471, 168, 482, col("beige", 5))
    A.rect(172, 471, 174, 482, col("beige", 1))
    A.rect(174, 474, 177, 475, col("beige", 3))
    A.rect(176, 474, 177, 479, col("beige", 2))
    A.rect(174, 479, 177, 480, col("beige", 2))
    A.rect(166, 475, 174, 477, col("red", 2))

    posters(A, I)
    desk_lamp(A, I)
    clock(A, I, 46, 541)

    # small things on the desk: a coffee ring, a pencil, a note with a number on it
    for r, a_ in ((8.5, 0.35), (7.6, 0.2)):
        s_ = A.win(214, 640, 250, 672)
        Xr, Yr = A.grid(s_)
        th = np.arctan2(Yr - 655 * ASP, Xr - 231)
        A.put(s_, np.clip(1 - np.abs(np.hypot(Xr - 231, Yr - 655 * ASP) - r), 0, 1) * (np.sin(th * 2 + 1) > -0.6),
              col("wood", 4), a_ + 0.1, keep=True)
    A.poly([(141, 641), (162, 639), (164, 656), (143, 658)], col("wood", 0), 0.6)
    A.poly([(139, 639), (160, 637), (162, 654), (141, 656)], col("amber", 1), 0.62)
    for k, s in enumerate(("555", "0142")):
        A.text(143, 641 + 7 * k, s, col("wood", 1), al=0.9)


def plant(A, rng, x, y):
    A.poly([(x - 6, y - 7), (x + 7, y - 7), (x + 5, y + 1), (x - 4, y + 1)], col("red", 1))
    A.rect(x - 6, y - 8, x + 7, y - 6, col("red", 2))
    for k in range(9):
        a_ = math.radians(200 + 17.5 * k)
        r = 9 + 4 * rng.random()
        tip = (x + 0.5 + r * math.cos(a_), y - 9 + r * math.sin(a_) / ASP)
        A.line([(x + 0.5, y - 8), tip], col("green", 1), 0.5)
        A.rect(tip[0], tip[1], tip[0] + 1, tip[1] + 1, col("green", 2))


def posters(A, I):
    """Two abstract prints: a striped sun, and a folded grid."""
    x0, y0 = 100, 493
    w, h = 27, 26
    for px, k in ((x0, 0), (x0 + 74, 1)):
        A.rect(px + 1, y0 + 2, px + w + 2, y0 + h + 2, col("wood", 0), 0.7)
        A.rect(px, y0, px + w, y0 + h, col("beige", 4))
        s_ = A.win(px + 2, y0 + 2, px + w - 2, y0 + h - 2)
        X, Y = A.grid(s_)
        cx_, cy_ = px + w / 2, (y0 + 15) * ASP
        if k == 0:
            q = np.hypot(X - cx_, Y - cy_)
            A.put(s_, np.ones(q.shape), rc("roof", 0.2 + 0.5 * (Y / ASP - y0) / h))
            sun = (q < 9.5) & ((np.floor(Y / ASP) % 3 > 0) | (Y < cy_ - 2))
            A.put(s_, sun, rc("red", np.clip(0.95 - (Y - cy_ + 9) / 24, 0.4, 1)))
            A.put(s_, sun & (Y < cy_ - 5), col("amber", 1))
            A.put(s_, (Y / ASP > y0 + 20) & (np.mod(X + Y, 5) < 2), col("night", 5))
        else:
            A.put(s_, np.ones(X.shape), col("night", 2))
            z = 4 * np.sin((X - px) / 4.2) + (Y - y0 * ASP)
            A.put(s_, (np.mod(z, 5) < 1.3), col("night", 6))
            A.put(s_, (np.mod(X - px + 0.3 * z, 6) < 1.0) & (Y / ASP > y0 + 9), col("night", 5))
            A.put(s_, np.hypot(X - px - 19, Y - (y0 + 7) * ASP) < 3.6, col("amber", 2))
        for tx, ty in ((px - 1, y0 - 1), (px + w - 3, y0 - 1)):
            A.rect(tx, ty, tx + 4, ty + 2, col("amber", 3), 0.8)


def desk_lamp(A, I):
    """A jointed lamp at the left: the base on the desk, the arm, the shade and its light."""
    A.disc(60, 534.5, 9, col("wood", 0), 0.8)
    A.disc(59, 533, 8.4, col("red", 1))
    A.disc(58, 532, 6.4, col("red", 2))
    for a, b in (((59, 531), (49, 514)), ((49, 514), (62, 500))):
        A.line([(a[0] + 1.5, a[1] + 1), (b[0] + 1.5, b[1] + 1)], col("wood", 0), 1.0, 0.7)
        A.line([a, b], col("beige", 2), 0.7)
        A.line([(a[0] - 0.5, a[1]), (b[0] - 0.5, b[1])], col("beige", 5), 0.0)
    A.disc(49, 514, 2.4, col("beige", 4))
    A.poly([(58, 497), (68, 494), (87, 508), (66, 517)], col("wood", 0), 0.6)
    A.poly([(57, 495), (67, 492), (86, 506), (65, 515)], col("red", 2))
    A.poly([(57, 495), (62, 493.5), (74, 511), (65, 515)], col("red", 1))
    A.poly([(65, 492.7), (67, 492), (86, 506), (83, 507.4)], col("red", 3))
    A.poly([(65, 515), (86, 506), (84, 511), (71, 517)], col("amber", 3))
    s_ = A.win(62, 504, 90, 520)
    X, Y = A.grid(s_)
    d_ = E.sd_poly(X, Y, [E.T(p) for p in ((65, 515), (86, 506), (84, 511), (71, 517))])
    A.lb[s_][d_ < 0.3] = I["lamp"] + 8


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
            A.labrect(cx, y + 6, cx + 1, y + 8, I["clock"] + 1)
            A.labrect(cx, y + 10, cx + 1, y + 12, I["clock"] + 1)
            cx += 3
            continue
        on = [c == "1" for c in SEG[ch]]
        q = y + 4
        for o, r in zip(on, ((1, 0, 5, 1), (0, 1, 1, 4), (5, 1, 6, 4), (1, 4, 5, 5), (0, 5, 1, 8), (5, 5, 6, 8),
                             (1, 8, 5, 9))):
            if o:
                A.labrect(cx + r[0], q + r[1], cx + r[2], q + r[3], I["clock"])
            else:
                A.rect(cx + r[0], q + r[1], cx + r[2], q + r[3], col("red", 0), 0.6)
        cx += 7


# ============================================================= walls and rails
class NoCarrier(K.Table):
    def flush_walls(self):
        """The kit's metal, with the light on it going from the city's steel to lamplight down the table."""
        warm = E.smooth(470 * ASP, 590 * ASP, E.YM)
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if ao:
                self.paint(sl, ao * np.clip(1 - d / 3.2, 0, 1) * (d > 0), (0, 0, 0.02))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if outline:
                self.paint(sl, E.aa(d - 0.75), (0, 0, 0.03))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            gy, gx = np.gradient(d, E.DY, E.DX)
            n = np.hypot(gx, gy) + 1e-6
            lit = -(gx * 0.55 + gy * 0.83) / n
            k = E.smooth(0, bevel, -d)
            t = lo + (hi - lo) * (top * k + (0.52 + 0.48 * lit) * (1 - k))
            c = E.rc(ramp, t)
            if ramp == "wall":
                w = warm[sl][..., None]
                c = c * (1 - w) + E.rc("beige", t * 0.92 + 0.06) * w
            self.paint(sl, E.aa(d), c, cover=True, wall=wall)
        self.walls = []

    def index(self, gain=1.0):
        """The kit's reduction, but the city's floor may use only the city's ramps and nothing else may use
        them (the up wire's cyan apart): OFFLINE can then grey the board and only the board."""
        idx = super().index(gain)
        keep = E.PAL_LAB.copy()
        city_ = np.array([g in CITY or g == "black" for g in E.GROUP])
        small = E.reduce2(self.rgb)
        E.PAL_LAB[~city_] += 50
        alt = E.quantise(small, gain)
        E.PAL_LAB[:] = keep
        E.PAL_LAB[np.array([g in ("gold", "magenta", "violet") for g in E.GROUP])] += 50
        low = E.quantise(small, gain)
        E.PAL_LAB[:] = keep
        yl = np.arange(H)[:, None]
        m = (self.lab == 0) & (yl > 226)
        idx[m] = low[m]
        E.PAL_LAB[np.array([g in CITY + ("green",) for g in E.GROUP])] += 50      # the room has no cold light in it
        low = E.quantise(small, gain)
        E.PAL_LAB[:] = keep
        m &= yl > 488
        idx[m] = low[m]
        m = (self.lab == 0) & (self.cover_w() < 0.02) & (E.BAYER4[yl % 4, np.arange(W)[None] % 4] > (yl - 214) / 26)
        idx[m] = alt[m]
        return idx

    def cap(self, a, b, r, **kw):
        sl = E.bwin([a, b], r + 5)
        self.metal(sl, E.sd_seg(E.XM[sl], E.YM[sl], E.T(a), E.T(b)) - r, **kw)

    def rail(self, pts, r, **kw):
        sl = E.bwin(pts, r + 6)
        self.metal(sl, E.sd_pline(E.XM[sl], E.YM[sl], [E.T(p) for p in pts]) - r, **kw)

    def post(self, p, r=3.0, **kw):
        sl = E.bwin([p], r + 5)
        kw = dict(dict(top=0.95, bevel=2.2), **kw)
        self.metal(sl, E.sd_circle(E.XM[sl], E.YM[sl], E.T(p), r), **kw)


def tangent(p, piv, r, wr, sgn):
    """Where a guide's lower leg from p meets a flipper's hub so that a ball rolls across."""
    t1, hub = E.T(p), E.T(piv)
    end = (hub[0] - 7 * sgn, hub[1] - 4.0)
    for _ in range(4):
        ux, uy = end[0] - t1[0], end[1] - t1[1]
        ln = math.hypot(ux, uy)
        nx, ny = uy / ln * sgn, -ux / ln * sgn
        end = (hub[0] + (r - wr) * nx, hub[1] + (r - wr) * ny)
    return (end[0], end[1] / ASP)


def orbit_arc(side, x0, r, sweep, n=14):
    s = 1 if side == 0 else -1
    return [(x0 + s * r * (1 - math.cos(math.radians(sweep) * k / n)),
             450 + r * math.sin(math.radians(sweep) * k / n) / ASP) for k in range(n + 1)]


def walls(t, A, ext):
    XM, YM = E.XM, E.YM
    arch, b_l, b_r = 4, 43.0, 56.0
    yl, yr = (arch + b_l) * ASP, (arch + b_r) * ASP
    bot = (H + 40) * ASP
    left = np.minimum(E.sd_box(XM, YM, PF[0], yl, CX + 40, bot),
                      np.maximum(E.sd_ell(XM, YM, (CX, yl), CX - PF[0], b_l * ASP), XM - (CX + 40)))
    right = np.minimum(E.sd_box(XM, YM, CX - 40, yr - 24, PF[2], bot),
                       np.maximum(np.maximum(E.sd_ell(XM, YM, (CX, yr), PL[2] - CX, b_r * ASP), (CX - 40) - XM), YM - yr))
    d_main = np.minimum(left, right)
    ay = PF[3]
    wl = [E.T(p) for p in ((PF[0] - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30))]
    wr = [(2 * CX - x, y) for x, y in wl]
    d_apr = np.minimum(E.sd_poly(XM, YM, wl), E.sd_poly(XM, YM, wr))
    d_main = np.maximum(d_main, -d_apr)
    d_in = np.minimum(d_main, E.sd_box(XM, YM, PL[0], yr - 4, PL[2], PL[3] * ASP))
    d_out = -d_in
    t.paint(E.FULL, E.aa(d_out), E.up(ext), cover=True)
    t.metal(E.FULL, np.maximum(d_out, -(d_out + 4.2)), ao=0.6)
    s = E.mwin(125, ay - 4, 175, H)
    t.paint(s, E.smooth(ay - 6, ay + 10, YM[s] / ASP), (0, 0, 0))
    # the orbits' inner guides, and the upper table's floor joined to them
    for side in (0, 1):
        s_ = 1 if side == 0 else -1
        mx = (lambda x: x) if side == 0 else (lambda x: 2 * CX - x)
        g = [(mx(29.5), 134), (mx(29.5), 450)] + orbit_arc(side, mx(29.5), 108, 4, 4)[1:]
        t.rail(g, 2.0)
        t.post((g[0][0], g[0][1] - 1), 3.2)
        t.post((g[-1][0], g[-1][1] + 1), 3.0)
        t.rail([(mx(30), 192), tangent((mx(30), 192), UFLIP[side][0], 5.6, 1.7, s_)], 1.7)
        arc = orbit_arc(side, PF[0] if side == 0 else PF[2], 130, 38)
        t.rail(arc, 1.0, top=0.85, bevel=0.9, ao=0.45)
        t.post(arc[0], 2.0)
        t.post(arc[-1], 1.7)
        # the divider between inlane and outlane
        p0, p1 = (mx(29), 556), (mx(29), 618)
        t.rail([p0, p1, tangent(p1, FLIP[side][0], 6.6, 1.5, s_)], 1.5)
        t.post(p0, 2.1)
        # the slingshots' rubber
        tri = SLING[side]
        sl = E.bwin(tri, 8)
        t.metal(sl, E.sd_poly(XM[sl], YM[sl], [E.T(p) for p in tri]) - 2.0, top=0.95, bevel=1.3)
        for p in tri:
            t.post(p, 2.7)
        t.cap((mx(10), 444), (mx(26), 444), 1.1, top=0.9, ao=0.4)            # the spinner
    # the funnel under the upper flippers: what falls between them finds the wire
    for s_ in (1, -1):
        t.rail([(CX - s_ * 34, 236), (CX - s_ * 13, 248), (CX - s_ * 11, 254)], 1.4, top=0.8)
        t.post((CX - s_ * 34, 236), 2.2)
    t.rail([(CX + 11, 254), (CX + 9, 259), (CX + 3, 262)], 1.2, top=0.8)
    # the plunger lane's gate and the wall's head
    t.cap((294, 62), (294, 63), 2.0)
    # doorways: jambs and a lintel, so that each is a pocket
    for s, x in DOORS:
        for q in (-14, 15):
            t.cap((x + q, DOOR_Y[0]), (x + q, DOOR_Y[1] - 1), 1.7, top=0.75, ao=0.5)
        t.cap((x - 14, DOOR_Y[0] - 1), (x + 15, DOOR_Y[0] - 1), 1.3, top=0.7, ao=0.3)
    for b in BUMPERS:
        sl = E.bwin([b], 20)
        r = np.hypot(XM[sl] - b[0], YM[sl] - b[1] * ASP)
        t.metal(sl, np.abs(r - 12.3) - 0.95, top=0.95, bevel=1.0, ao=0.7)
    # kickback
    t.rail([(12, 651), (18, 647), (24, 651)], 1.3, top=0.8)
    # the plunger's cap
    sl = E.mwin(PL[0], PL[3] - 44, PL[2], PL[3] - 30)
    t.metal(sl, E.sd_box(XM[sl], YM[sl], PL[0] + 3.5, (PL[3] - 40) * ASP, PL[2] - 3.5, (PL[3] - 36) * ASP) - 1.0,
            top=0.85, ao=0.4)
    t.flush_walls()

    for (x, y) in ((18, 444), (282, 444)):
        t.stamp(x - 2, y - 1, np.ones((2, 4), bool), col("red", 3), cover=True)
    # the gate wire
    pts = [(CX + (PF[2] - CX) * math.sin(math.radians(56 + 34 * k / 24)), 47 - 43 * math.cos(math.radians(56 + 34 * k / 24)))
           for k in range(25)] + [(PF[2], 60)]
    gs = E.bwin(pts, 5)
    gd = E.sd_pline(XM[gs], YM[gs], [E.T(p) for p in pts]) - 0.6
    t.paint(gs, E.aa(gd - 0.7) * 0.8, (0, 0, 0.02))
    t.paint(gs, E.aa(gd), col("amber", 2), cover=True)
    # the plunger's rod and spring
    rod = E.mwin(306, PL[3] - 36, 308, PL[3])
    t.paint(rod, np.ones(t.rgb[rod].shape[:2], np.float32), col("amber", 0))
    for j in range(PL[3] - 34, PL[3] - 1, 3):
        t.stamp(302, j, np.ones((1, 10), bool), col("beige", 4))
        t.stamp(302, j + 1, np.ones((1, 10), bool), col("beige", 1))
    return d_out, d_apr


def wire_ramp(t, pts, half, ramp, fil=16.0):
    """A phone line as a wire ramp: two rails on ties, over a dark bed. Returns its centre line."""
    fp, _ = E.fillet([E.T(p) for p in pts], fil)
    sl = E.bwin(pts, 26)
    X, Y = E.XM[sl], E.YM[sl]
    d, s = E.pline_st(X, Y, fp)

    def cut(p, q):
        ln = math.hypot(q[0] - p[0], q[1] - p[1])
        return ((X - p[0]) * (q[0] - p[0]) + (Y - p[1]) * (q[1] - p[1])) / ln
    inb = -np.minimum(cut(fp[0], fp[1]) + 1, cut(fp[-1], fp[-2]) + 1)
    bed = E.aa(np.maximum(d - half + 0.5, inb))
    t.cover[sl] *= 1 - bed                                  # the line runs over whatever wall it crosses
    sh = np.roll(np.roll(E.aa(np.maximum(np.abs(d - half) - 1.1, inb)), 6, 0), 6, 1)
    t.paint(sl, sh * 0.6, (0, 0, 0.02))
    t.paint(sl, bed * 0.62, (0.01, 0.015, 0.04))
    n = E.R[ramp].shape[0] - 1
    hoop = np.maximum(np.maximum(np.abs(np.mod(s + 9, 26.0) - 1.2) - 0.7, d - half - 0.6), inb)
    t.paint(sl, E.aa(hoop - 0.6) * 0.6, (0, 0, 0.02))
    t.paint(sl, E.aa(hoop), col(ramp, n - 2), cover=False)
    rail = np.maximum(np.abs(d - half) - 0.95, inb)
    t.paint(sl, E.aa(rail - 0.8), (0, 0, 0.03))
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * 0.55 + gy * 0.83) * np.sign(d - half)
    t.paint(sl, E.aa(rail), rc(ramp, 0.72 + 0.30 * lit * np.clip(np.abs(d - half), 0, 1)), cover=True)
    return fp


def wire_bits(t, fp, half, idx, n, step, pad0=2, pad1=3):
    sl = (slice(0, H), slice(0, W))
    x0, x1 = min(p[0] for p in fp) - 9, max(p[0] for p in fp) + 9
    sl = E.wwin(x0, min(p[1] for p in fp) / ASP - 8, x1, max(p[1] for p in fp) / ASP + 8)
    d, s = E.pline_st(E.XW[sl], E.YW[sl], fp)
    m = (d < half - 1.6) & (np.mod(s, step) < step - 1.2) & (s > pad0) & (s < s.max() - pad1) & (t.cover_w()[sl] < 0.3)
    k = np.floor(s / step).astype(int)
    t.label(sl, m, idx + (k % n))


def insert(t, sl, d, idx, hole=None, rim=1.2):
    """A lamp set in the floor: a dark socket, a rim lit from the upper left, the lens."""
    gy, gx = np.gradient(d.astype(np.float32), ASP, 1.0)
    ul = (gx * 0.55 + gy * 0.83) < 0
    x, y = sl[1].start, sl[0].start
    t.stamp(x, y, (d >= 0) & (d < 1.1), (0, 0, 0.02))
    t.stamp(x, y, (d >= 1.1) & (d < 1.1 + rim) & ul, col("wall", 3))
    t.stamp(x, y, (d >= 1.1) & (d < 1.1 + rim) & ~ul, col("wall", 0))
    t.lab[sl][(d >= 0) & (d < 1.1 + rim)] = 0
    core = d < 0
    if hole is not None:
        t.stamp(x, y, hole & core, (0, 0, 0.02))
        core = core & ~hole
        t.lab[sl][hole] = 0
    t.label(sl, core, idx)


def arrow(t, p, ang, idx, ln=9.0, wd=6.5):
    """A shot arrow at p pointing `ang` degrees from straight up (clockwise)."""
    a = math.radians(ang)
    u, v = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a))
    c = E.T(p)
    pt = [(c[0] + u[0] * f + v[0] * s, c[1] + u[1] * f + v[1] * s) for f, s in
          ((ln, 0), (-ln * 0.55, wd), (-ln * 0.2, 0), (-ln * 0.55, -wd))]
    sl = E.bwin([p], ln + 6, "w")
    insert(t, sl, E.sd_poly(E.XW[sl], E.YW[sl], pt), idx)


def main():
    t = NoCarrier("nocarrier", H, RAMPS, led=[(4, 16, 10), (130, 255, 150)])
    t.title = "NO CARRIER"
    rng = np.random.default_rng(SEED)
    I = make_runs(t)

    def noise(base, oc, seed):
        return E.fbm(np.random.default_rng(seed), base, oc).reshape(H, 2, W, 2).mean((1, 3))
    n1, n2, n3 = noise(60, 5, 1), noise(80, 5, 2), noise(9, 3, 3)
    A = Art()
    city(A, I, rng)
    town(A, I, rng, n1, n2)
    room(A, I, rng, n1, n2, n3)
    paint_table(t, A, I, rng, n1, n2, n3)
    return t, A, I


def paint_table(t, A, I, rng, n1, n2, n3):
    from_lanes(A, I, n1)
    keypad_plate(A)
    pole(A, I)
    phone(A, rng)
    modem(A, I)
    door(A, I, n1, n2, n3)
    disks(A)
    sign_plaque(A, I)
    ext = outside(rng, n1, n3)
    t.rgb[:] = E.up(A.a)
    d_out, d_apr = walls(t, A, ext)
    cassettes(t, I)
    bumpers(t, I)
    names(t)
    up = wire_ramp(t, UP, 6.2, "cyan")
    ramp_mouth(t)
    dn = wire_ramp(t, DOWN, 4.6, "amber")
    exchange_bezel(t)
    monitor_bezel(t, I)
    # the floor's labels, wherever nothing stands on them
    free = (t.cover_w() < 0.35) & (t.lab == 0)
    bedded = np.abs(E.up(A.a) - t.rgb).max(-1).reshape(H, 2, W, 2).mean((1, 3)) < 0.02
    ok = free & (A.lb > 0) & bedded
    t.lab[ok] = A.lb[ok]
    late = t.lab_late if hasattr(t, "lab_late") else []
    for f in late:
        f()
    wire_bits(t, up, 6.2, I["up"], 10, 5.0)
    wire_bits(t, dn[::1], 4.6, I["down"], 10, 5.0)
    keypad_lamps(t, I)
    bank(t, I)
    arrows(t, I)
    displays(t)
    for a, b in UFLIP:
        K.sprite_flipper(t, a, b, 5.6, 3.2, rubber="red")
    for a, b in FLIP:
        K.sprite_flipper(t, a, b, body="beige", rubber="red")


def from_lanes(A, I, n1):
    """The lanes' floors: dark strips that take the colour of the world beside them."""
    def strip(x0, x1, y0, y1):
        sl = A.win(x0, y0, x1, y1)
        yl = E.YW[sl] / ASP
        c = rc("violet", 0.05 + 0.12 * n1[sl])
        nn = rc("night", 0.04 + 0.16 * n1[sl])
        w1 = E.smooth(200, 270, yl)[..., None]
        ww = rc("wood", 0.03 + 0.20 * n1[sl])
        w2 = E.smooth(470, 560, yl)[..., None]
        al = np.clip((452 - yl) / 26, 0, 1)[..., None] if y1 < 460 else 1.0
        al = al * (bayer(sl) < (yl - y0 + 1) / 30)[..., None]       # the sky breaks up into the lane
        A.a[sl] += ((c * (1 - w1) + nn * w1) * (1 - w2) + ww * w2 - A.a[sl]) * al
        A.lb[sl][(al[..., 0] > 0) if y1 != 452 else (al[..., 0] > 0) | (yl > 300)] = 0
    for x0, x1 in ((8, 28), (272, 292)):
        strip(x0, x1, 132, 452)
    strip(294, 319, 58, 698)
    for x0, x1 in ((8, 29), (271, 292)):
        strip(x0, x1, 556, 660)
    for x0, x1 in ((30, 51), (249, 270)):
        sl = A.win(x0, 556, x1, 640)
        yl = E.YW[sl] / ASP
        edge = E.smooth(556, 572, yl) * E.smooth(640, 616, yl) * E.smooth(0, 5, np.minimum(E.XW[sl] - x0, x1 - E.XW[sl]))
        A.put(sl, edge, col("wood", 0), 0.62)
    for x0, x1 in ((8, 28), (272, 292)):                      # a double line down each lane's sides
        for x in (x0 + 1, x0 + 3, x1 - 4, x1 - 2):
            for y in range(158, 440):
                A.rect(x, y, x + 1, y + 1, K.lerp(col("cyan", 1), col("night", 3), min(1, max(0, (y - 200) / 60))), 0.8)
    chev = np.array([[c == "1" for c in r] for r in ("000010000", "000111000", "001101100", "011000110", "110000011")])
    for cx in (18, 282):
        for k, y in enumerate(range(428, 146, -11)):
            A.lab(cx - 4, y, chev, I["chase"] + k % 6)
    small = np.array([[c == "1" for c in r] for r in ("0001000", "0011100", "0110110", "1100011")])
    for k, y in enumerate(range(640, 90, -14)):
        A.lab(304, y, small, I["chase"] + k % 6)


def keypad_plate(A):
    x0, y0, x1, y1 = 110, 370, 191, 441
    A.rect(x0 + 2, y0 + 3, x1 + 3, y1 + 3, col("black", 0), 0.6)
    sl = A.win(x0, y0, x1, y1)
    X, Y = A.grid(sl)
    A.put(sl, np.ones(X.shape), rc("wall", 0.17 - 0.07 * (Y / ASP - y0) / 70 + 0.03 * (np.mod(X + np.floor(Y), 2))))
    for a, b, c, d, i in ((x0, y0, x1, y0 + 1, 3), (x0, y0, x0 + 1, y1, 2), (x1 - 1, y0, x1, y1, 0), (x0, y1 - 1, x1, y1, 0)):
        A.rect(a, b, c, d, col("wall", i))
    A.rect(x0 + 3, y0 + 3, x1 - 3, y0 + 4, col("black", 0))
    A.rect(x0 + 3, y1 - 4, x1 - 3, y1 - 3, col("wall", 1))
    for x, y in ((x0 + 2, y0 + 2), (x1 - 4, y0 + 2), (x0 + 2, y1 - 4), (x1 - 4, y1 - 4)):
        A.rect(x, y, x + 2, y + 2, col("wall", 4))


def key_at(k):
    return KEY0[0] + KEYP[0] * (k % 3), KEY0[1] + KEYP[1] * (k // 3)


def keypad_lamps(t, I):
    for k, ch in enumerate(KEYS):
        x, y = key_at(k)
        sl = E.wwin(x - 12, y - 9, x + 13, y + 9)
        d = E.sd_box(E.XW[sl], E.YW[sl], x - 7, (y - 4) * ASP, x + 7, (y + 4) * ASP) - 2.0
        hole = np.zeros(d.shape, bool)
        m = E.text_mask(ch, F5)
        oy, ox = y - 3 - sl[0].start, x - m.shape[1] // 2 - sl[1].start
        hole[oy:oy + 7, ox:ox + m.shape[1]] = m
        insert(t, sl, d, I["key"] + k, hole)


def bank(t, I):
    """CONNECT: seven drop targets under the exchange, each one colour with a dark letter."""
    x0, y0 = BANK
    sl = E.mwin(x0 - 3, y0 - 3, x0 + 80, y0 + 13)
    t.paint(sl, np.ones(t.rgb[sl].shape[:2], np.float32), col("black", 0))
    t.lab[y0 - 3:y0 + 13, x0 - 3:x0 + 80] = 0
    t.stamp(x0 - 3, y0 - 3, np.ones((2, 83), bool), col("wall", 2))
    t.stamp(x0 - 3, y0 - 3, np.ones((1, 83), bool), col("wall", 5))
    for k, ch in enumerate("CONNECT"):
        x = x0 + 11 * k
        t.lab[y0:y0 + 10, x:x + 10] = I["conn"] + k
        m = E.text_mask(ch, F5)
        t.stamp(x + 3, y0 + 2, m, (0.05, 0.02, 0.0))
        t.lab[y0 + 2:y0 + 9, x + 3:x + 8][m] = 0
        t.stamp(x, y0 + 10, np.ones((2, 10), bool), col("wall", 1))


def pole(A, I):
    """Telephone poles: the wires' supports are their crossarms."""
    def arm(x0, x1, y, shaft):
        A.rect(x0 + 1, y + 2, x1 + 1, y + 4, col("black", 0), 0.55)
        A.rect(x0, y, x1, y + 3, col("wood", 3))
        A.rect(x0, y, x1, y + 1, col("wood", 5))
        A.line([(shaft, y + 11), ((x0 + x1) / 2 + (6 if shaft < (x0 + x1) / 2 else -6), y + 3)], col("wood", 3), 0.3)
        for x in (x0 + 1, x1 - 3):
            A.rect(x, y - 3, x + 2, y, col("cyan", 3))
            A.rect(x, y - 3, x + 1, y - 2, col("wall", 6))
    for x, y0, y1, arms, xa in ((263, 262, 438, (282, 336, 392), (240, 268)), (47, 356, 440, (366, 420), (31, 52))):
        A.rect(x, y0, x + 5, y1, col("black", 0), 0.5)
        A.rect(x - 1, y0, x + 3, y1, col("wood", 2))
        A.rect(x - 1, y0, x, y1, col("wood", 5))
        A.rect(x, y0, x + 1, y1, col("wood", 4))
        for y in range(y0 + 6, y1, 9):
            A.rect(x, y, x + 1, y + 3, col("wood", 1))
        for y in arms:
            arm(xa[0], xa[1], y, x)
    # the drops to the houses: sagging lines
    for a, b, sag in (((262, 340), (232, 380), 6), ((50, 370), (74, 412), 5), ((262, 398), (238, 420), 4)):
        pts = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f + sag * math.sin(f * math.pi)) for f in np.linspace(0, 1, 9)]
        A.line(pts, col("black", 0), 0.1, 0.9)


def phone(A, rng):
    """The handset off its cradle at the right of the desk, and its cord."""
    # the cord: a coil along a curve
    path = [(236, 561), (228, 552), (226, 530), (233, 512), (245, 506)]
    fp, _ = E.fillet([E.T(p) for p in path], 18, 10)
    ln_ = [0.0]
    for a, b in zip(fp, fp[1:]):
        ln_.append(ln_[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    fx, fy = [p[0] for p in fp], [p[1] for p in fp]
    for q, c, dx, dy in ((0, ("wood", 0), 1.5, 1.8), (1, ("red", 1), 0, 0), (2, ("red", 3), 0, 0)):
        for s in np.arange(0, ln_[-1], 0.2):
            px, py = np.interp(s, ln_, fx), np.interp(s, ln_, fy)
            qx, qy = np.interp(s + 0.5, ln_, fx) - np.interp(s - 0.5, ln_, fx), np.interp(s + 0.5, ln_, fy) - np.interp(s - 0.5, ln_, fy)
            k = math.hypot(qx, qy) + 1e-6
            th = s / 4.4 * 2 * math.pi
            if q == 2 and math.cos(th) < 0.1:
                continue                                    # only the near half of each turn is lit
            x = px - qy / k * 3.4 * math.sin(th) + qx / k * 1.7 * math.cos(th) + dx
            y = (py + qx / k * 3.4 * math.sin(th) + qy / k * 1.7 * math.cos(th) + dy) / ASP
            A.rect(int(x), int(y), int(x) + 1, int(y) + 1, col(*c), 0.6 if q == 0 else 1.0)
    A.rect(243, 498, 254, 512, col("wood", 0), 0.7)           # the socket on the wall
    A.rect(242, 496, 252, 510, col("beige", 3))
    A.rect(242, 496, 252, 497, col("beige", 5))
    A.rect(251, 497, 252, 510, col("beige", 1))
    A.rect(245, 501, 249, 506, col("black", 0))
    A.rect(246, 503, 248, 507, col("red", 2))
    # the handset
    a, b = E.T((241, 556)), E.T((253, 529))
    sl = A.win(228, 512, 270, 568)
    X, Y = A.grid(sl)
    ux, uy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(ux, uy)
    ux, uy = ux / ln, uy / ln
    s = (X - a[0]) * ux + (Y - a[1]) * uy
    v = -(X - a[0]) * uy + (Y - a[1]) * ux
    bar = E.sd_box(s, v, -1, -2.6, ln + 1, 3.4) - 1.6
    caps = np.minimum(E.sd_box(s, v, -5, -6.0, 5, 3.0) - 2.5, E.sd_box(s, v, ln - 5, -6.0, ln + 5, 3.0) - 2.5)
    d = np.minimum(bar, caps)
    shd = np.roll(np.roll(np.clip(0.5 - d, 0, 1), 3, 0), 2, 1)
    A.put(sl, shd, col("wood", 0), 0.7)
    gy, gx = np.gradient(d, ASP, 1.0)
    lit = -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)
    k = E.smooth(0, 3, -d)
    A.put(sl, np.clip(0.9 - d, 0, 1), col("red", 0))
    A.put(sl, np.clip(0.5 - d, 0, 1), rc("red", 0.52 * k + (0.55 + 0.42 * lit) * (1 - k)))
    for c_ in (0, ln):
        q = np.hypot(s - c_, v + 2.0)
        A.put(sl, (q < 4.4), col("red", 0), 0.75)
        A.put(sl, (q < 3.7) & (np.mod(np.floor(s) + np.floor(v), 2) == 0), col("wood", 0))
    A.put(sl, (np.abs(v + 1.0) < 0.5) & (s > 6) & (s < ln - 6), col("red", 3), 0.7)


def modem(A, I):
    x0, y0, x1, y1 = 99, 609, 206, 634
    A.poly([(x0 + 2, y0 + 3), (x1 + 4, y0 + 3), (x1 + 4, y1 + 4), (x0 + 3, y1 + 4)], col("wood", 0), 0.8)
    for y in range(y0, y0 + 8):                                 # its lid, in the lamp's light
        sl = A.win(x0, y, x1, y + 1)
        A.put(sl, np.ones((1, sl[1].stop - sl[1].start)), rc("beige", 0.84 - 0.26 * (E.XW[sl] - x0) / 107 - 0.02 * (y - y0)))
    A.rect(x0, y0, x1, y0 + 1, col("beige", 5))
    for x in range(x0 + 60, x1 - 8, 3):
        A.rect(x, y0 + 2, x + 1, y0 + 6, col("beige", 1))
    A.text(x0 + 5, y0 + 2, "MODEM 9600", col("beige", 1))
    A.rect(x0, y0 + 8, x1, y1, col("beige", 2))
    A.rect(x0, y0 + 8, x1, y0 + 9, col("beige", 1))
    A.rect(x0, y0 + 8, x0 + 1, y1, col("beige", 4))
    A.rect(x0, y1 - 1, x1, y1, col("beige", 0))
    A.rect(x0 + 4, y0 + 10, x1 - 4, y1 - 2, col("beige", 0))
    A.rect(x0 + 5, y0 + 11, x1 - 4, y1 - 2, (0.05, 0.035, 0.045))
    for k, s in enumerate(("HS", "AA", "CD", "OH", "RD", "SD", "TR", "MR")):
        x = x0 + 8 + 12 * k
        A.rect(x, y0 + 10, x + 7, y0 + 16, col("black", 0))
        A.labrect(x, y0 + 11, x + 7, y0 + 15, I["led"] + k)
        for cx_ in (x, x + 6):
            for cy_ in (y0 + 11, y0 + 14):
                A.rect(cx_, cy_, cx_ + 1, cy_ + 1, col("black", 0))
        A.text(x, y0 + 17, s, col("beige", 5))


def door(A, I, n1, n2, n3):
    """The left outlane is the way out of the room: a door, and what shows under it."""
    x0, x1, y0, y1 = 9, 28, 562, 636
    A.rect(x0, y0 - 2, x1, y1, col("beige", 1))
    A.rect(x0, y0 - 2, x1, y0 - 1, col("beige", 3))
    A.rect(x0 + 2, y0, x1 - 1, y1, col("wood", 3))
    A.rect(x0 + 2, y0, x0 + 3, y1, col("wood", 5))
    A.rect(x1 - 2, y0, x1 - 1, y1, col("wood", 1))
    for a, b in ((y0 + 4, y0 + 30), (y0 + 40, y1 - 6)):
        A.rect(x0 + 5, a, x1 - 4, b, col("wood", 2))
        A.rect(x0 + 5, a, x1 - 4, a + 1, col("wood", 0))
        A.rect(x0 + 5, a, x0 + 6, b, col("wood", 0))
        A.rect(x0 + 5, b - 1, x1 - 4, b, col("wood", 5))
        A.rect(x1 - 5, a, x1 - 4, b, col("wood", 4))
    A.disc(x1 - 5, y0 + 35, 1.9, col("amber", 1))
    A.rect(x1 - 6, y0 + 34, x1 - 5, y0 + 35, col("amber", 3))
    A.rect(x0, y1 - 1, x1, y1, col("wood", 0))
    # the light: out from under the door and along the floor toward the drain
    sl = A.win(8, y1, 128, 684)
    X, Y = A.grid(sl)
    s = np.hypot(np.maximum(np.abs(X - 18) - 7, 0), Y - y1 * ASP)
    g = grain(n1, n2, n3)[sl]
    lv = np.floor(s / 10.5 + (0.95 * (bayer(sl) - 0.5) + 3.0 * (0.5 - g)) * E.smooth(2, 22, s)).astype(int)
    under = Y / ASP > 618 + np.maximum(X - 29, 0) * 0.395 + 1          # not over the inlane's guide
    m = (lv < 10) & (s < 106) & under
    A.lb[sl][m] = I["door"] + np.clip(lv, 0, 9)[m]
    A.lb[A.win(8, y1, 29, y1 + 2)] = I["door"]


def disks(A):
    """The right outlane: the pile of floppies nobody has labelled."""
    for k, (x, y, c) in enumerate(((274, 614, "amber"), (273, 591, "night"), (275, 568, "red"))):
        A.rect(x + 1, y + 2, x + 18, y + 19, col("black", 0), 0.6)
        A.rect(x, y, x + 16, y + 17, rc("roof", 0.18 + 0.05 * k))
        A.rect(x, y, x + 16, y + 1, col("beige", 2))
        A.rect(x, y, x + 1, y + 17, col("beige", 1))
        A.rect(x + 2, y + 2, x + 14, y + 7, col("beige", 4))
        A.rect(x + 2, y + 2, x + 14, y + 4, rc(c, 0.62))
        A.rect(x + 4, y + 5, x + 11, y + 6, col("beige", 1))
        A.disc(x + 8, y + 11.5, 2.6, col("beige", 1))
        A.disc(x + 8, y + 11.5, 1.4, col("black", 0))
        A.rect(x + 15, y + 3, x + 16, y + 5, col("black", 0))


def sign_plaque(A, I):
    """Under the upper table: what it says when the ball falls through."""
    x0, y0, x1, y1 = 171, 246, 239, 260
    A.rect(x0 + 2, y0 + 2, x1 + 2, y1 + 3, col("black", 0), 0.6)
    A.rect(x0, y0, x1, y1, col("black", 0))
    for a, b, c, d in ((x0, y0, x1, y0 + 1), (x0, y1 - 1, x1, y1), (x0, y0, x0 + 1, y1), (x1 - 1, y0, x1, y1)):
        A.rect(a, b, c, d, col("violet", 3))
    A.text((x0 + x1) // 2, y0 + 4, "NO CARRIER", None, F5, centre=True, label=I["neon"] + 7)


def outside(rng, n1, n3):
    """What lies past the rail: shade blocks at the top, wood at the foot."""
    a = np.zeros((H, W, 3), np.float32)
    yl = E.YW / ASP
    cell = np.modf(np.sin(np.floor(E.XW / 4) * 12.98 + np.floor(yl / 4) * 78.23) * 43758.5)[0]
    c = rc("violet", 0.10 + 0.34 * np.abs(cell) * (E.bayer if False else 1))
    nn = rc("night", 0.10 + 0.25 * n1)
    w = rc("wood", np.clip(0.44 + 0.5 * (n3 - 0.5) + 0.12 * np.sin(yl * 1.1 + 8 * n1), 0, 1))
    w1, w2 = E.smooth(200, 300, yl)[..., None], E.smooth(480, 560, yl)[..., None]
    a[:] = (c * (1 - w1) + nn * w1) * (1 - w2) + w * w2
    return a


def names(t):
    """The apron: two drawers under the desk, a name plate on each."""
    for x0, w, s in ((14, 63, "FLOPPY FLIPPER"), (236, 50, "NO CARRIER")):
        y0 = H - 14
        t.stamp(x0, y0, np.ones((11, w), bool), col("wood", 0), cover=True)
        t.stamp(x0 + 1, y0 + 1, np.ones((9, w - 2), bool), col("amber", 0))
        t.stamp(x0 + 1, y0 + 1, np.ones((1, w - 2), bool), col("amber", 2))
        t.stamp(x0 + 2, y0 + 2, np.ones((7, w - 4), bool), col("wood", 1))
        t.text(x0 + w // 2, y0 + 3, s, col("amber", 2), F3, centre=True)
    for x in (100, 200):                                       # the drawers' knobs
        sl = E.bwin([(x, H - 9)], 8)
        r = np.hypot(E.XM[sl] - x, E.YM[sl] - (H - 9) * ASP)
        t.paint(sl, E.aa(r - 5), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(r - 4), rc("amber", 0.75 - 0.13 * (r + (E.XM[sl] - x) * 0.6)), cover=True)


def cassettes(t, I):
    """The slingshots: a cassette under each rubber, two hubs turning."""
    for side, tri in enumerate(SLING):
        sl = E.bwin(tri, 8)
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_poly(X, Y, [E.T(p) for p in tri]) - 2.0
        a = E.aa(d + 2.6)
        s_ = 1 if side == 0 else -1
        x0 = tri[0][0]
        u = (X - x0) * s_                                     # 0 at the long upright, growing inward
        yl = Y / ASP
        t.paint(sl, a, rc("roof", 0.45 - 0.010 * (yl - 570)), cover=True)
        t.paint(sl, a * (np.abs(yl - 584) < 1.6), col("beige", 4))
        t.paint(sl, a * (np.abs(yl - 588.6) < 1.1), col("red", 2))
        t.paint(sl, a * (yl > 609) * (np.mod(X, 4) < 2), col("roof", 0))
        t.paint(sl, a * E.aa(np.abs(d + 3.4) - 0.5), col("roof", 3))
        for cu, cy, r in ((9.5, 598.0, 6.2),):
            q = np.hypot(u - cu, Y - cy * ASP)
            t.paint(sl, a * E.aa(q - r - 1.0), (0, 0, 0.02))
            t.paint(sl, a * E.aa(np.abs(q - r) - 0.6), col("beige", 5))
        t.cover[sl] = np.maximum(t.cover[sl], a)

        def reel(side=side, x0=x0, s_=s_):
            c = (x0 + s_ * 9.5, 598.0)
            w = E.bwin([c], 9, "w")
            q = np.hypot(E.XW[w] - c[0], E.YW[w] - c[1] * ASP)
            th = np.arctan2(E.YW[w] - c[1] * ASP, E.XW[w] - c[0])
            t.label(w, (q < 5.2) & (q > 1.6), I["reel"] + np.floor(((th / (2 * math.pi)) * 3 % 1) * 4).astype(int) % 4)
        t.lab_late = getattr(t, "lab_late", []) + [reel]


def bumpers(t, I):
    """The callers: a node in a ring of light, a screen in the middle of each."""
    for k, b in enumerate(BUMPERS):
        sl = E.bwin([b], 14)
        r = np.hypot(E.XM[sl] - b[0], E.YM[sl] - b[1] * ASP)
        t.paint(sl, E.aa(r - 11.4), col("violet", 0), cover=True)

        def ring(b=b, k=k):
            w = E.bwin([b], 13, "w")
            X, Y = E.XW[w] - b[0], E.YW[w] - b[1] * ASP
            q = np.hypot(X, Y)
            v = np.floor((q - 5) / 1.15 * 1.0 + k * 1.5).astype(int)
            t.label(w, (q > 5.6) & (q < 11.2), I["bump"] + (5 - v % 6))
        t.lab_late = getattr(t, "lab_late", []) + [ring]
        t.paint(sl, E.aa(r - 5.4), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(r - 4.6), rc("wall", 0.95 - 0.08 * (E.XM[sl] - b[0] + E.YM[sl] - b[1] * ASP + 5)))
        t.text(b[0] + 0, b[1] - 2, "%d" % (k + 1), col("magenta", 1), F3, centre=True)


def ramp_mouth(t):
    """Where the line goes up: two guides closing on the wire."""
    fp = [E.T(p) for p in UP]
    d = (fp[1][0] - fp[0][0], fp[1][1] - fp[0][1])
    ln = math.hypot(*d)
    d = (d[0] / ln, d[1] / ln)
    n = (-d[1], d[0])
    for s_ in (1, -1):
        a = (fp[0][0] + n[0] * 6.2 * s_ + d[0] * 6, fp[0][1] + n[1] * 6.2 * s_ + d[1] * 6)
        b = (fp[0][0] + n[0] * 17 * s_ - d[0] * 12, fp[0][1] + n[1] * 17 * s_ - d[1] * 12)
        sl = E.bwin([(a[0], a[1] / ASP), (b[0], b[1] / ASP)], 8)
        t.metal(sl, E.sd_seg(E.XM[sl], E.YM[sl], a, b) - 1.2, ramp="cyan", top=0.8, lo=0.3)
        t.post((b[0], b[1] / ASP), 2.4, ramp="cyan", lo=0.3)
    t.flush_walls()


def exchange_bezel(t):
    """Display 1: a switchboard. A steel panel, a row of jacks over the glass, cords between them."""
    x, y = D1
    sl = E.mwin(x - 9, y - 13, x + 137, y + 61)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x - 5, (y - 9) * ASP, x + 133, (y + 54) * ASP) - 2.0
    sh = np.roll(np.roll(E.aa(d), 8, 0), 6, 1)
    t.paint(sl, sh * 0.55, (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0.02), cover=True)
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)
    k = E.smooth(0, 2.0, -d)
    t.paint(sl, E.aa(d), rc("wall", 0.22 * k + (0.45 + 0.42 * lit) * (1 - k)), cover=True)
    for i in range(16):                                        # jacks
        jx = x + 4 + 8 * i
        t.stamp(jx - 2, y - 7, np.array([[0, 1, 1, 0], [1, 1, 1, 1], [1, 1, 1, 1], [0, 1, 1, 0]], bool), col("amber", 0))
        t.stamp(jx - 1, y - 6, np.ones((2, 2), bool), col("black", 0))
    rng = np.random.default_rng(5)
    for a, b, r in ((1, 5, "red"), (7, 9, "amber"), (10, 14, "red"), (3, 6, "night")):
        xa, xb = x + 4 + 8 * a, x + 4 + 8 * b
        pts = [(xa + (xb - xa) * f, y - 5 + 3.2 * math.sin(f * math.pi)) for f in np.linspace(0, 1, 9)]
        s2 = E.bwin(pts, 3)
        q = E.sd_pline(E.XM[s2], E.YM[s2], [E.T(p) for p in pts])
        t.paint(s2, E.aa(q - 1.1), (0, 0, 0.02))
        t.paint(s2, E.aa(q - 0.7), col(r, 5 if r == "night" else 2))
    inner = E.sd_box(X, Y, x - 1.5, (y - 1) * ASP, x + 129.5, (y + 49) * ASP)
    t.paint(sl, E.aa(inner - 1), col("wall", 1), cover=True)
    t.paint(sl, E.aa(inner), (0, 0, 0), cover=True)
    t.text(x + 65, y + 50, "TELEPHONE EXCHANGE", col("wall", 3), F3, centre=True)
    for sx, sy in ((x - 5, y - 8), (x + 131, y - 8), (x - 5, y + 51), (x + 131, y + 51)):
        t.stamp(sx, sy, np.ones((2, 2), bool), col("wall", 5))


def monitor_bezel(t, I):
    """Display 2: the monitor on the desk."""
    x, y = D2
    sl = E.mwin(x - 9, y - 11, x + 138, y + 62)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x - 1, (y - 5) * ASP, x + 129, (y + 52) * ASP) - 3.4
    sh = np.roll(np.roll(E.aa(d), 10, 0), 8, 1)
    t.paint(sl, sh * 0.6, (0.03, 0.01, 0.01))
    t.paint(sl, E.aa(d - 0.8), (0.04, 0.02, 0.02), cover=True)
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)
    k = E.smooth(0, 2.4, -d)
    t.paint(sl, E.aa(d), rc("beige", (0.66 - 0.0012 * (X - x)) * k + (0.55 + 0.42 * lit) * (1 - k)), cover=True)
    inner = E.sd_box(X, Y, x - 1, (y - 1) * ASP, x + 129, (y + 49) * ASP)
    t.paint(sl, E.aa(inner - 1.4), rc("beige", np.clip(0.18 + 0.25 * (Y > (y + 40) * ASP), 0, 1)), cover=True)
    t.paint(sl, E.aa(inner), (0, 0, 0), cover=True)
    for i in range(14):
        t.stamp(x + 66 + 3 * i, y + 50, np.ones((2, 1), bool), col("beige", 1))
    t.lab[y + 50:y + 52, x + 116:x + 119] = I["led"] + 7
    t.stamp(x + 6, y + 50, np.ones((2, 12), bool), col("beige", 1))


def arrows(t, I):
    a = I["arrow"]
    arrow(t, (55, 470), -28, a)                                 # the left orbit
    arrow(t, (150, 455), 0, a + 1)                              # the keypad
    arrow(t, (215, 503), 14, a + 2)                             # the line up
    arrow(t, (256, 472), 24, a + 3)                             # the right orbit
    # the doors, from the upper flippers
    arrow(t, (92, 196), -20, a + 4)
    arrow(t, (208, 196), 20, a + 5)
    # speeds, over the monitor
    for k, s in enumerate(("300", "1200", "2400", "9600")):
        x = 108 + 29 * k
        sl = E.wwin(x - 15, 521, x + 16, 539)
        d = E.sd_box(E.XW[sl], E.YW[sl], x - 9, 527 * ASP, x + 10, 533 * ASP) - 2.0
        hole = np.zeros(d.shape, bool)
        m = E.text_mask(s, F3)
        hole[528 - sl[0].start:533 - sl[0].start, x - m.shape[1] // 2 - sl[1].start:][:, :m.shape[1]] = m
        insert(t, sl, d, I["ladder"] + k, hole)


def displays(t):
    d1 = []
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
        d[15, 0:64:4] = np.maximum(d[15, 0:64:4], 3)
        d1.append(d)
    t.display(D1[0], D1[1], d1, 110)
    d2 = []
    for f in range(8):
        d = K.dots()
        K.dot_text(d, 32, 1, "1,250,000", 15, F5, centre=True)
        d[10, 2:62] = 4
        K.dot_text(d, 2, 12, "BLOCK %d" % (40 + f), 12, F3)
        K.dot_text(d, 43, 12, "44:%d" % (59 - f), 12, F3)
        d[18, 2:62] = d[22, 2:62] = 5
        d[18:23, 2] = d[18:23, 61] = 5
        for x in range(3, 61):
            d[19:22, x] = 13 if x < 24 + 4 * f else 1
        d2.append(d)
    t.display(D2[0], D2[1], d2, 500)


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


def scenes(t, I):
    rng = np.random.default_rng(99)
    base = {k: v["frames"] for k, v in t.runs.items()}
    dark = {k: [grey(f, a, lift=b) for f in base[k]] for k, a, b in
            (("plasma sky", 0.26, 7), ("callers", 0.20, 8), ("doorways", 0.16, 5))}
    art = [tuple(c) for c in E.TABLE]
    for name in CITY:
        i, n = E.RAMP0[name], len(E.R[name])
        art[i:i + n] = grey(art[i:i + n], 0.42)
    off_neon = [K.lerp((14, 16, 24), c, 0.10) for c in NEON]
    idle = [[(5, 20, 30)] * 10]
    idle_d = [[(30, 16, 10)] * 10]
    led = lambda pat: lampframes(LED_ON, dimmed(LED_ON, 0.2, (20, 10, 8)), pat)      # noqa: E731
    #            HS AA CD OH RD SD TR MR
    l_off = [[0, 0, 0, 0, 0, 0, 1, 1]]
    neon_off = [off_neon[:7] + [K.lerp((20, 6, 8), NEON[7], 0.5 + 0.5 * (0.5 + 0.5 * math.cos(f / 16 * 2 * math.pi)))]
                for f in range(16)]
    cw_off = [[(16, 18, 26)] * 10]
    chase_off = bits([0, 0.02, 0.05, 0.1, 0.25, 0.4], (140, 180, 220), (14, 22, 44))
    t.scene("online", "ONLINE", "Connected at 2400: the city, both wires and the modem are alive.")
    offline = {"plasma sky": (dark["plasma sky"], 260), "callers": (dark["callers"][:1], 1000),
               "doorways": (dark["doorways"][:1], 1000), "neon signs": (neon_off, 110), "city windows": (cw_off, 1000),
               "bits up": (idle, 1000), "bits down": (idle_d, 1000), "modem lights": (led(l_off), 1000),
               "CONNECT": ([[K.lerp((60, 40, 20), (90, 60, 26), 0.5 + 0.5 * math.sin(f / 12 * 2 * math.pi))] * 7
                            for f in range(12)], 160),
               "speed ladder": (lampframes(LADDER, dimmed(LADDER, 0.2, (24, 14, 10)), [[0.08] * 4]), 1000),
               "orbit chase": (chase_off, 150)}
    t.scene("offline", "OFFLINE", "The line is down: the board is dark, the town and the room are warm.", offline, art)
    # dialing: 555-0142, a tone each; then the ring; only the up wire carries anything
    seq = [4, 4, 4, 10, 0, 3, 1]
    keys, leds = [], []
    for k in seq:
        for f in range(4):
            p = [0.13] * 12
            if f < 3:
                p[k] = 1.0
            keys.append(p)
    for f in range(12):
        keys.append([0.13 + 0.30 * (0.5 - 0.5 * math.cos(f / 12 * 2 * math.pi))] * 12)
    for f in range(40):
        hs = f >= 28
        leds.append([1 if hs and f % 4 < 2 else 0, 0, 0, 1, 1 if hs and (f // 2) % 2 else 0,
                     1 if (not hs and f % 4 < 2) or (hs and (f // 2) % 2 == 0) else 0, 1, 1])
    dial = dict(offline)
    dial.update({"keypad": (lampframes([(255, 226, 150)] * 12, [(40, 44, 66)] * 12, keys), 130),
                 "modem lights": (led(leds), 130),
                 "bits up": (bits([0, 0, 0.05, 0.12, 0.25, 0.5, 1, 2, 0, 0], (70, 240, 255), (5, 20, 30)), 50),
                 "bits down": (idle_d, 1000),
                 "plasma sky": ([grey(f, 0.38, (0.8, 1.0, 1.4), 8) for f in base["plasma sky"]], 160),
                 "CONNECT": (lampframes([(255, 216, 96)] * 7, [(74, 48, 22)] * 7,
                                        [[1.0 if k < f // 3 else 0.12 for k in range(7)] for f in range(27)]), 130)})
    t.scene("dialing", "DIALING", "555-0142: tones on the keypad, pulses climbing, the modem in its handshake.", dial, art)
    mom = {"plasma sky": (noise_run(rng, 20, 40, 5, 0.62), 90), "callers": (noise_run(rng, 6, 32, 2, 0.8), 90),
           "doorways": (noise_run(rng, 8, 32, 2, 0.8), 90), "city windows": (noise_run(rng, 10, 32, 3), 90),
           "neon signs": ([f[:7] + [(255, 70, 60)] for f in noise_run(rng, 8, 40, 2)], 100),
           "bits up": (idle, 1000), "bits down": (idle_d, 1000),
           "modem lights": (led([[1, 0, 0, 1, int(rng.random() < 0.5), 0, 1, 1] for _ in range(32)]), 80),
           "door light": ([door_level(12.0 + 0.8 * math.sin(f / 10 * 2 * math.pi)) for f in range(10)], 110),
           "shot arrows": (lampframes(ARROW, dimmed(ARROW, 0.2, (8, 10, 18)), [[0, 1, 0, 0, 0, 0], [0, 0.2, 0, 0, 0, 0]]), 240),
           "orbit chase": (chase_off, 150)}
    t.scene("mom", "MOM!", "She has picked up the phone: line noise on the board, the hall light on, the wires dead.", mom)

    # -- one-shots
    def cadence(on, off, f, white=0.0):
        """Two short rings: on for 7 frames, a gap of 4, on for 7, with the bell's own shake in it."""
        lit = f < 7 or 11 <= f < 18
        v = (1.0 if f % 2 else 0.72) if lit else max(0.0, 0.5 - 0.16 * (f - 7 if f < 11 else f - 18))
        return [K.lerp(off, on, v)] * 10
    n = 24
    t.event("ring", "RING", {
        "bits up": ([cadence((190, 252, 255), (5, 20, 30), f) for f in range(n)], 62),
        "bits down": ([cadence((255, 226, 150), (30, 16, 10), f) for f in range(n)], 62),
        "keypad": ([[K.lerp((40, 44, 66), (255, 240, 200), 1.0 if f < 7 or 11 <= f < 18 else 0.13)] * 12 for f in range(n)], 62),
        "modem lights": (led([[1, int((f < 7 or 11 <= f < 18)), 0, 0, 0, 0, 1, 1] for f in range(n)]), 62)},
        "Every wire in town flashes, twice.")
    blk = [2, 1, 1, 1, 2, 0, 0, 0, 0, 0]
    down = [idle_d[0]] * 5 + bits(blk[::-1], (255, 214, 120), (30, 16, 10)) * 3 + [idle_d[0]] * 3
    lad = [[1.0 if f >= 30 and (f - 30) // 2 >= k else 0.1 for k in range(4)] for f in range(44)]
    t.event("block", "BLOCK", {
        "doorways": ([[K.lerp((30, 40, 120), (255, 255, 255), max(0, 1 - abs(k - (9 - f)) / 3)) for k in range(8)]
                      for f in range(14)], 50),
        "bits down": (down, 60),
        "modem lights": (led([[1, 0, 1, 1, int(f >= 20 and f % 2 == 0), int(f >= 36), 1, 1] for f in range(44)]), 60),
        "speed ladder": (lampframes(LADDER, dimmed(LADDER, 0.2, (24, 14, 10)), lad), 60)},
        "A block of the file leaves FILES, comes down the wire and lands in the modem.")
    prof = [3.2 + 9.0 * E.smooth(0, 14, f) * (1 - E.smooth(30, 46, f)) for f in range(47)]
    t.event("door", "DOOR", {"door light": ([door_level(float(v)) for v in prof], 85)}, "Too much noise: the light under the door grows.")
    for name, top in (("CITY", 0), ("LINE", 130), ("TOWN", 260), ("DESK", 400), ("BASE", 500)):
        t.view(name, top)
    t.ball(ball_path())


def ball_path():
    """Plunge, a visit to the board, NO CARRIER, down the line, and back up it."""
    pts, now = [], 0.0

    def go(p, v=None, dt=None):
        nonlocal now
        if pts:
            d = math.hypot(p[0] - pts[-1][0], (p[1] - pts[-1][1]) * ASP)
            now += dt if dt is not None else d / v
        pts.append((p[0], p[1], now))

    def fall(p, v0, v1, n=6):
        """Straight to p, speeding up (or slowing down) on the way."""
        a = pts[-1]
        for k in range(1, n + 1):
            f = k / n
            go((a[0] + (p[0] - a[0]) * f, a[1] + (p[1] - a[1]) * f), v0 + (v1 - v0) * (f - 0.5 / n))

    def arc(p, bow, v0, v1, n=10):
        """A curve to p that bows by `bow` pixels in x: a ball in flight."""
        a = pts[-1]
        for k in range(1, n + 1):
            f = k / n
            go((a[0] + (p[0] - a[0]) * f + bow * 4 * f * (1 - f), a[1] + (p[1] - a[1]) * f), v0 + (v1 - v0) * (f - 0.5 / n))

    go((307, 645))
    go((307, 649.5), dt=0.6)
    fall((307, 62), 700, 520, 10)
    for k in range(1, 15):                                   # round the arch, off its rail
        a = math.radians(3 + 6.2 * k)
        go((CX + 158 * math.cos(a), 60 - 44 * math.sin(a)), 470 - 16 * k)
    arc((118, 46), -8, 200, 180, 6)
    fall((108, 54), 120, 170)                                # caller 1, caller 4, and out
    fall((132, 40), 300, 120)
    arc((97, 97), 14, 60, 250)
    fall((112, 116), 300, 140)
    arc((108, 198), 9, 90, 240)
    fall((112, 213), 170, 190, 3)
    fall((122, 219), 200, 210, 3)
    fall((82, 183), 420, 330)                                # the left short flipper finds FILES
    fall((70, 166), 320, 180)
    go((70, 164), dt=0.8)
    fall((74, 186), 120, 200)
    arc((112, 217), -3, 170, 200)
    fall((134, 228), 190, 230)
    fall((148, 238), 200, 190, 4)                            # between the flippers: NO CARRIER
    fall((150, 256), 170, 170, 4)
    for p, v in (((139, 261), 120), ((126, 266), 150), ((66, 267), 190), ((50, 275), 200), ((40, 290), 220)):
        go(p, v)
    fall((39, 536), 230, 380, 8)
    fall((41, 562), 370, 330, 3)
    fall((40, 611), 300, 320)
    fall((92, 632), 250, 260)
    fall((102, 634), 260, 260, 2)
    fall((122, 645), 260, 270)
    fall((166, 560), 720, 640, 5)                            # the left flipper, up the line
    fall((222, 479), 620, 560, 5)
    for p in ((228, 462), (240, 424), (250, 392), (252, 380)):
        go(p, 520)
    fall((252, 236), 480, 280, 8)
    fall((253, 184), 260, 170, 4)
    fall((250, 189.5), 90, 130, 3)
    fall((190, 213), 150, 220)
    fall((177, 219), 230, 230)
    fall((152, 170), 430, 330)                               # the right short flipper finds DOORS
    fall((150, 164), 200, 90, 2)
    go((150, 163), dt=0.9)
    return [(x, y, s * 1.3) for x, y, s in pts]


if __name__ == "__main__":
    T_, A_, I_ = main()
    scenes(T_, I_)
    ix = T_.save(os.path.join(HERE, "out"))
    if "--look" in sys.argv:
        def crop(n, x0, y0, x1, y1, sx=6, sec=0.6, sc=None):
            T_.picture(ix, sec, sc, crop=(x0, y0, x1, y1), sx=sx).save(os.path.join(o, n + ".png"))
        o = sys.argv[sys.argv.index("--look") + 1]
        T_.strip(ix, (0.6,), tops=[0, 130], sx=3).save(os.path.join(o, "a.png"))
        T_.strip(ix, (0.6,), tops=[260, 400, 500], sx=3).save(os.path.join(o, "b.png"))
        T_.picture(ix, 0.6, sx=2).save(os.path.join(o, "full.png"))
        T_.strip(ix, (0, 0.15, 0.3, 0.45, 0.6), None, sx=2, crop=(4, 230, 292, 450), event="ring").save(os.path.join(o, "m5.png"))
        T_.strip(ix, (0.6,), "offline", [0, 200], sx=2).save(os.path.join(o, "s1.png"))
        T_.strip(ix, (0.95,), "dialing", [100, 260, 480], sx=2).save(os.path.join(o, "s2.png"))
        T_.strip(ix, (0.95,), "mom", [0, 200, 500], sx=2).save(os.path.join(o, "s3.png"))
        T_.strip(ix, (0, 0.15, 0.3, 0.45), None, sx=4, crop=(20, 230, 130, 330)).save(os.path.join(o, "m1.png"))
        T_.strip(ix, (0.1, 0.5, 0.9, 1.4, 1.8, 2.3), None, sx=3, crop=(8, 600, 210, 684), event="door").save(os.path.join(o, "m2.png"))
        T_.strip(ix, (0.1, 0.5, 0.8, 1.2, 1.7), None, sx=2, crop=(20, 230, 230, 640), event="block").save(os.path.join(o, "m3.png"))
        T_.strip(ix, (0, 0.3, 0.6, 0.9, 1.2), None, sx=2, crop=(8, 0, 292, 180)).save(os.path.join(o, "m4.png"))
        crop("c1", 4, 0, 320, 180)
        crop("c2", 28, 180, 272, 300)
        crop("c3", 28, 290, 272, 440)
        crop("c4", 28, 430, 300, 560)
        crop("c5", 4, 550, 300, 700)
