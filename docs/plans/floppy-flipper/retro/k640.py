#!/usr/bin/env python3
"""640K - concept art for the retro table (a PLANNING file; the kit is rckit.py).

    python3 docs/plans/floppy-flipper/retro/k640.py            # out/k640.json, out/k640.png

A bare system board at night, seen like a city from the air. The design is
docs/plans/completed/FLOPPY-FLIPPER-RETRO.md section 2; what this picture moved from it is written beside
each position in L below. World units: x in pixels (320), y in lines (640), a line 1.2 pixels tall.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rckit as K  # noqa: E402

E = K.E
A = 1.2
H = 640

RAMPS = [
    ("black",  [(0, 0, 0)]),
    ("mask",   [(3, 9, 11), (6, 17, 17), (9, 26, 23), (13, 37, 31), (19, 51, 41), (28, 69, 54),
                (46, 96, 72), (82, 136, 100)]),
    ("chip",   [(11, 11, 16), (24, 24, 31), (41, 42, 51), (66, 68, 78)]),
    ("wall",   [(32, 36, 48), (62, 68, 84), (96, 104, 122), (134, 142, 160), (174, 181, 196),
                (214, 220, 230), (255, 255, 255)]),
    ("beige",  [(40, 30, 26), (78, 61, 49), (120, 99, 78), (160, 137, 108), (198, 175, 139),
                (226, 207, 172), (248, 236, 210)]),
    ("gold",   [(46, 27, 9), (92, 57, 14), (146, 98, 24), (202, 148, 44), (242, 198, 84), (255, 238, 160)]),
    ("plum",   [(24, 14, 27), (41, 25, 42), (62, 40, 59), (88, 60, 81), (118, 86, 105), (156, 122, 136)]),
    ("red",    [(52, 8, 12), (112, 18, 22), (184, 36, 34), (244, 86, 66)]),
    ("cyan",   [(0, 42, 58), (0, 92, 114), (38, 162, 188), (150, 232, 246)]),
    ("amber",  [(62, 22, 4), (140, 62, 8), (226, 128, 20), (255, 200, 92)]),
    ("blue",   [(10, 17, 46), (20, 38, 92), (44, 78, 154), (106, 152, 220)]),
    ("silk",   [(64, 86, 76), (116, 136, 118), (186, 198, 176)]),
    ("moss",   [(36, 40, 18), (62, 66, 28), (100, 100, 48)]),
    ("violet", [(38, 28, 84), (74, 56, 144), (128, 108, 206)]),
]

# ------------------------------------------------------------------ positions
# The lower table is Event Horizon's, 40 lines down (it has been played). Moved from the design's
# table: the drive's slot faces the left flipper from beside the processor, with the ribbon ramp
# outside it against the right orbit's guide; the hard disk stands above the drive, not below;
# the processor is 10 left of the playfield's centre to make room for them.
L = dict(
    playfield=(8, 4, 292, 618), apron=(8, 618, 292, 640), plunger=(296, 60, 318, 636),
    displays={}, orbits=[(8, 145, 28, 390), (272, 145, 292, 390)],
    orbit_feet=dict(top=390, r=130.0, sweep=38.0), orbit_inner=4.0,
    slings=[[(52, 510), (52, 544), (86, 556)], [(248, 510), (248, 544), (214, 556)]],
    flippers=[((100, 588), (137, 606)), ((200, 588), (163, 606))],
)
CX = 150
CARDS = [80, 108, 136, 164, 192, 220]
CARD_Y = (28, 56)
BUMP = [(108, 92), (184, 88), (146, 121)]
BR = 13.0
FAN = (43, 78)
FAN_R = 25.0
D1, D2 = (88, 176), (88, 488)
CPU = (140, 308)
PKG = (62, 66)                                          # half sizes, true units
DROPX, DROPY = 39, 256
RIBBON = [(256, 392), (256, 170.2), (233, 151), (64, 151), (49, 163.5), (49, 184)]
WIRE = [(49, 184), (49, 189), (30, 204.8), (30, 470), (40, 504)]
HDD = (224, 268)
SPK = (94, 436)
SPK_R = 25.0

rng = np.random.default_rng(640)


class Board(K.Table):
    def flush_walls(self):
        """ehart's, but every metal pixel is one of its ramp's own colours (rq below)."""
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if ao:
                self.paint(sl, ao * np.clip(1 - d / 3.2, 0, 1) * (d > 0), (0, 0, 0.02))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            if outline:
                self.paint(sl, E.aa(d - 0.75), (0, 0, 0.03))
        for sl, d, ramp, bevel, top, wall, ao, lo, hi, outline in self.walls:
            k = E.smooth(0, bevel, -d)
            v = top * k + (0.52 + 0.48 * lit_of(d)) * (1 - k)
            self.paint(sl, E.aa(d), rq(ramp, lo + (hi - lo) * v, sl), cover=True, wall=wall)
        self.walls = []


t = Board("k640", H, RAMPS, led=[(18, 9, 2), (255, 186, 44)])
t.title = "640K"
XM, YM, XW, YW = E.XM, E.YM, E.XW, E.YW
C, rc, aa, T = E.col, E.rc, E.aa, E.T
bwin, mwin, wwin = E.bwin, E.mwin, E.wwin
F3, F5 = E.F3, dict(E.F5)
F5.setdefault("J", "00111/00010/00010/00010/00010/10010/01100")
F3.setdefault("/", "001/001/010/100/100")
F3.setdefault("(", "010/100/100/100/010")
F3.setdefault(")", "010/001/001/001/010")
F3.setdefault("+", "000/010/111/010/000")
F3.setdefault("=", "000/111/000/111/000")
F3.setdefault("_", "000/000/000/000/111")
F3.setdefault("%", "101/001/010/100/101")
F3.setdefault("\\", "100/100/010/001/001")
BLK = np.zeros(3, np.float32)


# ------------------------------------------------------------------- helpers
def P(x0, y0, x1, y1, c, a=1.0, cover=False):
    """A world-pixel rectangle, half open."""
    x0, y0, x1, y1 = [int(round(v)) for v in (x0, y0, x1, y1)]
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, 320), min(y1, H)
    if x1 <= x0 or y1 <= y0:
        return
    sl = (slice(y0 * 2, y1 * 2), slice(x0 * 2, x1 * 2))
    v = t.rgb[sl]
    v += (np.asarray(c, np.float32) - v) * a
    if cover:
        t.cover[sl] = np.maximum(t.cover[sl], a)


def bev(x0, y0, x1, y1, ramp, f, d=1, up=1, dn=1, cover=False):
    """A raised block: face f of the ramp, `up` steps lighter on its lit edges, `dn` darker on the others."""
    n = len(E.R[ramp]) - 1
    P(x0, y0, x1, y1, C(ramp, f), cover=cover)
    P(x0, y0, x1, y0 + d, C(ramp, min(n, f + up)))
    P(x0, y0, x0 + d, y1, C(ramp, min(n, f + up)))
    P(x0, y1 - d, x1, y1, C(ramp, max(0, f - dn)))
    P(x1 - d, y0, x1, y1, C(ramp, max(0, f - dn)))


def shadow(x0, y0, x1, y1, off=2, a=0.6):
    P(x0 + off, y0 + off, x1 + off, y1 + off, BLK, a)


def text(x, y, s, c, font=F3, centre=False, a=1.0, sx=1, sy=1):
    t.text(x, y, s, c, font=font, centre=centre, a=a, sx=sx, sy=sy)


def tw(s, font=F3):
    return E.text_mask(s, font).shape[1]


def rbox(sl, x0, y0, x1, y1, r):
    """Distance to a rounded box given in world units, on a master window."""
    return E.sd_box(XM[sl], YM[sl], x0 + r, y0 * A + r, x1 - r, y1 * A - r) - r


def lit_of(d, dx=None, dy=None):
    gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
    return -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)


def slab(x0, y0, x1, y1, ramp, f, r=2.0, bevel=2.0, sh=4.0, cover=True, brushed=0.0, amp=0.32, wall=False):
    """A solid rounded thing standing on the board: shadow, outline, lit bevel."""
    sl = mwin(x0 - 6, y0 - 6, x1 + sh + 8, y1 + sh + 8)
    d = rbox(sl, x0, y0, x1, y1, r)
    if sh:
        sx, sy = int(sh * 2 * 0.8), int(sh * 2 / A)
        t.paint(sl, 0.62 * np.clip(0.9 - np.roll(np.roll(d, sy, 0), sx, 1) / 2.2, 0, 1), BLK)
    t.paint(sl, aa(d - 0.8), BLK)
    k = E.smooth(bevel, 0, -d)
    v = f + amp * lit_of(d) * k + 0.05 * (1 - (YM[sl] / A - y0) / max(1, y1 - y0) * 2) * (1 - k)
    if brushed:
        n = np.repeat(np.random.default_rng(int(x0 * 7 + y0)).random((d.shape[0] // 2 + 1, 1)), 2, 0)[:d.shape[0]]
        v = v + brushed * (n - 0.5) * (1 - k) * 1.3
    t.paint(sl, aa(d), rq(ramp, v, sl), cover=cover, wall=wall)
    return sl, d


def rq(ramp, v, sl, amt=0.42):
    """A ramp's colours, exactly: each world pixel is one of its entries, neighbours mixed in an ordered
    dither. For big calm surfaces, which the free quantiser would speckle with other materials."""
    r = E.R[ramp]
    h, w = v.shape
    q = np.broadcast_to(v, (h, w)).reshape(h // 2, 2, w // 2, 2).mean((1, 3)) * (len(r) - 1)
    y0, x0 = sl[0].start // 2, sl[1].start // 2
    b = E.BAYER4[(np.arange(y0, y0 + h // 2) % 4)[:, None], (np.arange(x0, x0 + w // 2) % 4)[None]] - 0.5
    return E.up(r[np.clip(np.round(q + b * amt), 0, len(r) - 1).astype(int)])


def screw(x, y, r=2.6, ramp="wall"):
    sl = bwin([(x, y)], r + 3)
    X, Y = XM[sl] - x, YM[sl] - y * A
    q = np.hypot(X, Y)
    t.paint(sl, aa(q - r - 0.7), BLK)
    t.paint(sl, aa(q - r), rc(ramp, 0.62 - 0.12 * (X + Y) / r))
    t.paint(sl, aa(np.abs(X * 0.8 - Y * 0.6) - 0.35) * (q < r - 0.4), C(ramp, 0))


# ------------------------------------------------------------ inside / outside
pfx0, pfy0, pfx1, _ = L["playfield"]
pl = L["plunger"]
ay = L["apron"][1]
b_l, b_r = 43.0, pl[1] - pfy0


def interior(X, Y):
    yl, yr = (pfy0 + b_l) * A, (pfy0 + b_r) * A
    bot = (H + 40) * A
    left = np.minimum(E.sd_box(X, Y, pfx0, yl, CX + 40, bot),
                      np.maximum(E.sd_ell(X, Y, (CX, yl), CX - pfx0, b_l * A), X - (CX + 40)))
    right = np.minimum(E.sd_box(X, Y, CX - 40, yr, pfx1, bot),
                       np.maximum(np.maximum(E.sd_ell(X, Y, (CX, yr), pl[2] - CX, b_r * A), (CX - 40) - X), Y - yr))
    wl = [T(p) for p in ((pfx0 - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30))]
    wr = [(2 * CX - x, y) for x, y in wl]
    ap = np.minimum(E.sd_poly(X, Y, wl), E.sd_poly(X, Y, wr))
    main = np.maximum(np.minimum(left, right), -ap)
    return np.minimum(main, E.sd_box(X, Y, pl[0], yr - 4, pl[2], pl[3] * A)), ap


d_in, d_ap = interior(XM, YM)
d_inw, d_apw = interior(XW, YW)


def edge_y(x):
    """The apron's upper edge, in lines."""
    x = np.where(np.asarray(x, np.float32) > CX, 2 * CX - np.asarray(x, np.float32), x)
    return ay - 22 + (x + 4) * 24.0 / 129.0


# ==================================================================== 1. the board
base = np.zeros((H, 320, 3), np.float32) + C("mask", 2)
# copper pours: big chamfered areas of plane under the mask, one step apart, each with its clearance
for _ in range(260):
    w, h = int(rng.integers(18, 74)), int(rng.integers(12, 60))
    x, y = int(rng.integers(-10, 310)), int(rng.integers(-10, H))
    yy, xx = np.mgrid[y:y + h, x:x + w]
    ch = int(rng.integers(3, 10))
    m = ((xx - x) + (yy - y) >= ch) & ((x + w - 1 - xx) + (y + h - 1 - yy) >= ch)
    inn = m & (xx > x) & (yy > y) & (xx < x + w - 1) & (yy < y + h - 1) & \
        ((xx - x) + (yy - y) > ch) & ((x + w - 1 - xx) + (y + h - 1 - yy) > ch)
    ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < 320)
    base[yy[m & ok], xx[m & ok]] = C("mask", 1)
    base[yy[inn & ok], xx[inn & ok]] = C("mask", int(rng.choice([2, 3, 2, 3, 1])))
    if rng.random() < 0.16:                               # a hatched ground plane
        hm = inn & ok & (((xx + yy) % 4 == 0) | ((xx - yy) % 4 == 0))
        base[yy[hm], xx[hm]] = C("mask", 3)
base[366:396, 74:210] = C("mask", 2)                       # calm ground under the job lamps
t.rgb[:] = E.up(base)

# --------------------------------------------------------------- what traces keep out of
occ = np.zeros((H, 320), bool)
occ |= d_inw > -3.0
occ |= (np.arange(H)[:, None] - edge_y(XW[0])[None]) > -15             # the gold edge
occ[:, 292:] = True


def keep(x0, y0, x1, y1, m=0):
    occ[max(0, int(y0 - m)):int(y1 + m), max(0, int(x0 - m)):int(x1 + m)] = True


def keepc(p, r):
    occ[np.hypot(XW - p[0], YW - p[1] * A) < r] = True


for o in L["orbits"]:
    keep(o[0], o[1], o[2] + 4 if o[0] < 100 else o[2], o[3])
keep(268, 145, 292, 394)
keep(30 - 5, 145, 34, 396)
for side in (0, 1):
    arc = E.foot_arc(L, side)
    occ[E.sd_pline(XW, YW, [T(p) for p in arc]) < 3] = True
    dv = E.divider(L, side)
    occ[E.sd_pline(XW, YW, [T(p) for p in dv]) < 4] = True
    occ[E.sd_poly(XW, YW, [T(p) for p in L["slings"][side]]) < 4.5] = True
keep(8, 496, 50, 566), keep(250, 496, 292, 566)
keep(12, 47, 74, 109), keep(12, 108, 54, 139)                                  # the supply
keep(74, 22, 226, 68)                                  # the cards and their labels
for b in BUMP:
    keepc(b, BR + 2.5)
keep(76, 162, 228, 242)                                # the monitor
keep(CPU[0] - PKG[0] - 5, CPU[1] - 55 - 5, CPU[0] + PKG[0] + 5, CPU[1] + 55 + 5)
keep(203, 243, 246, 356)                               # the bay
keep(34, 252, 50, 407)                                 # memory and SW1
keep(76, 370, 208, 394)                                # the job lamps
keepc(SPK, SPK_R + 4)
keep(182, 412, 230, 458)                               # the empty socket
keep(121, 424, 181, 456)                               # the title
keep(79, 477, 225, 545), keep(94, 540, 210, 556)       # the front panel
keep(123, 614, 177, H)
keep(238, 372, 270, 418)                               # the ramp's mouth and its arrow
for p, r in (((53, 461), 9), ((247, 461), 9), ((224, 363), 9)):
    keepc(p, r)
for f in L["flippers"]:
    occ[E.sd_seg(XW, YW, T(f[0]), T(f[1])) < 9] = True

# ------------------------------------------------------------- 2. parts on the board
PARTS = []                                               # drawn after the traces


def dip(x, y, w, h, label="", vert=False, pins="wall", tag=None):
    keep(x - 3, y - 4, x + w + 4, y + h + 5)

    def draw():
        shadow(x, y, x + w, y + h, 2, 0.6)
        pc, ps = C(pins, 3 if pins == "wall" else 4), C(pins, 1)
        if vert:
            for j in range(y + 2, y + h - 1, 3):
                P(x - 2, j, x, j + 1, pc), P(x - 2, j + 1, x, j + 2, ps)
                P(x + w, j, x + w + 2, j + 1, pc), P(x + w, j + 1, x + w + 2, j + 2, ps)
        else:
            for i in range(x + 2, x + w - 1, 3):
                P(i, y - 2, i + 1, y, pc), P(i, y + h, i + 1, y + h + 1, pc), P(i, y + h + 1, i + 1, y + h + 2, ps)
        bev(x, y, x + w, y + h, "chip", 1, up=1, dn=1)
        P(x + 1, y + 1, x + w - 1, y + 2, C("chip", 2))
        if vert:                                          # the notch and the pin-1 dot
            m = x + w // 2
            P(m - 1, y, m + 2, y + 2, C("chip", 0)), P(x + 2, y + 3, x + 3, y + 4, C("chip", 3))
            if label:                                     # read from the side, as on a real board
                mk = np.rot90(E.text_mask(label), 1)
                if mk.shape[0] + 6 < h:
                    t.stamp(x + (w - 5) // 2, y + h - 3 - mk.shape[0], mk, C("wall", 2))
        else:
            m = y + h // 2
            P(x, m - 1, x + 2, m + 1, C("chip", 0)), P(x + 3, y + h - 3, x + 4, y + h - 2, C("chip", 3))
            if label and tw(label) + 7 < w:
                text(x + 5 + (w - 6 - tw(label)) // 2, y + (h - 5) // 2, label, C("wall", 2))
    PARTS.append(draw)
    if tag:
        silk(tag[0], tag[1], tag[2])


def silk(x, y, s, k=1):
    keep(x - 1, y - 1, x + tw(s) + 1, y + 6)
    PARTS.append(lambda: text(x, y, s, C("silk", k)))


def resistor(x, y, vert=False, bands=("red", "gold", "amber")):
    """An axial resistor: leads, a beige body with a lit top, colour bands."""
    w, h = (4, 11) if vert else (13, 3)
    keep(x - 2, y - 4 if vert else y - 2, x + w + 2, y + h + (4 if vert else 2))
    cs = [C(b, min(2, len(E.R[b]) - 1)) for b in bands]

    def draw():
        shadow(x, y, x + w, y + h, 1, 0.55)
        if vert:
            P(x + 1, y - 3, x + 2, y + h + 3, C("wall", 3))
            P(x, y, x + 4, y + h, C("beige", 3)), P(x, y + 1, x + 1, y + h - 1, C("beige", 5))
            P(x + 3, y, x + 4, y + h, C("beige", 1))
            for i, c in enumerate(cs):
                P(x, y + 2 + 3 * i, x + 4, y + 3 + 3 * i, c)
        else:
            P(x - 3, y + 1, x + w + 3, y + 2, C("wall", 3))
            P(x, y, x + w, y + 3, C("beige", 3)), P(x, y, x + w, y + 1, C("beige", 5)), P(x, y + 2, x + w, y + 3, C("beige", 1))
            for i, c in enumerate(cs):
                P(x + 2 + 3 * i, y, x + 4 + 3 * i, y + 3, c)
    PARTS.append(draw)


def can(x, y, r, ramp="blue"):
    """A small electrolytic from above: sleeve, bright top, its score and its stripe."""
    keepc((x, y), r + 2.5)

    def draw():
        sl = bwin([(x, y)], r + 5)
        X, Y = XM[sl] - x, YM[sl] - y * A
        q = np.hypot(X, Y)
        t.paint(sl, 0.6 * aa(np.hypot(X - 2, Y - 2.4) - r), BLK)
        t.paint(sl, aa(q - r), rq(ramp, 0.45 - 0.35 * (X + Y) / (r * 1.4), sl))
        t.paint(sl, aa(q - r) * (np.abs(np.arctan2(Y, X)) < 0.5), C("wall", 4))
        t.paint(sl, aa(q - r + 1.6), rq("wall", 0.62 - 0.22 * (X + Y) / r, sl))
        t.paint(sl, aa(np.minimum(np.abs(X), np.abs(Y)) - 0.3) * (q < r - 2.4), C("wall", 1))
    PARTS.append(draw)


def disc(x, y, vert=False, ramp="amber"):
    """A ceramic disc or tantalum bead on its leads."""
    w, h = (4, 7) if vert else (8, 4)
    keep(x - 1, y - 1, x + w + 2, y + h + 2)

    def draw():
        shadow(x, y, x + w, y + h, 1, 0.5)
        P(x + 1, y, x + w - 1, y + h, C(ramp, 1)), P(x, y + 1, x + w, y + h - 1, C(ramp, 1))
        P(x + 1, y + 1, x + w - 1, y + h - 1, C(ramp, 2)), P(x + 1, y + 1, x + 3, y + 2, C(ramp, 3))
    PARTS.append(draw)


def smd(x, y, vert=False):
    """A chip capacitor: tan between two bright ends."""
    w, h = (3, 6) if vert else (6, 3)
    keep(x - 1, y - 1, x + w + 1, y + h + 1)

    def draw():
        P(x, y, x + w, y + h, C("wall", 4)), P(x + 1, y + 1, x + w + 1, y + h + 1, BLK, 0.4)
        if vert:
            P(x, y + 2, x + 3, y + 4, C("beige", 3))
        else:
            P(x + 2, y, x + 4, y + 3, C("beige", 3))
    PARTS.append(draw)


def header(x, y, n, rows=2, vert=False):
    w, h = (rows * 3 + 1, n * 3 + 1) if vert else (n * 3 + 1, rows * 3 + 1)
    keep(x - 2, y - 2, x + w + 3, y + h + 3)

    def draw():
        shadow(x, y, x + w, y + h, 2, 0.5)
        bev(x, y, x + w, y + h, "chip", 1)
        for i in range(w // 3):
            for j in range(h // 3):
                P(x + 1 + 3 * i, y + 1 + 3 * j, x + 3 + 3 * i, y + 2 + 3 * j, C("gold", 4))
                P(x + 1 + 3 * i, y + 2 + 3 * j, x + 3 + 3 * i, y + 3 + 3 * j, C("gold", 2))
    PARTS.append(draw)


# upper right: the start-up ROMs, the clock crystal
dip(228, 74, 11, 32, "ROM 0", vert=True), dip(228, 112, 11, 26, "ROM1", vert=True)
keep(242, 72, 272, 86), keep(250, 86, 270, 133)
resistor(247, 135)
# left of the monitor: the DMA chip and its neighbours, below the ramp's end
dip(42, 214, 28, 11, "DMA"), can(67, 204, 5.0), smd(55, 206), silk(42, 206, "U3")
dip(40, 233, 30, 11, "TIMER")
# right of the monitor, under the cable
smd(232, 204, True), smd(232, 214, True), can(236, 232, 5.0, "plum")
# the open board
resistor(50, 414), resistor(50, 421, bands=("gold", "red", "blue")), silk(50, 405, "R14")
disc(66, 405), smd(124, 402), smd(133, 402), silk(142, 401, "C40"), resistor(158, 402, bands=("blue", "amber", "red"))
can(190, 402, 5.2), disc(200, 399), silk(211, 402, "C41")
header(126, 462, 8), silk(154, 464, "J5"), smd(166, 465), can(233, 470, 4.6, "plum")
dip(196, 463, 26, 9, "U27")
# under the flippers
dip(128, 566, 44, 12, "KB CTRL"), silk(131, 582, "U88"), resistor(150, 583), can(114, 570, 5.0), can(186, 570, 5.0)
smd(70, 578), smd(224, 578), resistor(42, 584), resistor(245, 584, bands=("blue", "red", "gold"))

# ---------------------------------------------------------------------- 3. routing
occ0 = occ.copy()
TR = []                                                  # (ys, xs, s, run name)
VIAS = []
CPX, CPY = CPU


def raster(pts):
    out, s = [], 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(abs(x1 - x0), abs(y1 - y0))
        st = math.hypot(x1 - x0, (y1 - y0) * A) / max(n, 1)
        for k in range(n):
            out.append((x0 + int(round((x1 - x0) * k / n)), y0 + int(round((y1 - y0) * k / n)), s))
            s += st
    out.append((pts[-1][0], pts[-1][1], s))
    return out


def offset(pts, d):
    """A polyline moved d pixels to its left-hand side, corners mitred."""
    out = []
    for i, p in enumerate(pts):
        ns = []
        for a, b in ((i - 1, i), (i, i + 1)):
            if a < 0 or b >= len(pts):
                continue
            ux, uy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
            q = math.hypot(ux, uy)
            ns.append((uy / q, -ux / q))
        if len(ns) == 2:
            mx, my = ns[0][0] + ns[1][0], ns[0][1] + ns[1][1]
            k = 2.0 / (mx * mx + my * my) if mx * mx + my * my > 0.2 else 1
            mx, my = mx * k, my * k
        else:
            mx, my = ns[0]
        out.append((int(round(p[0] + mx * d)), int(round(p[1] + my * d))))
    return out


def lay(pts, run, minlen=9, s0=None, via=True, force=False):
    """One trace. Stops, with a via, where something is in its way."""
    px, got = raster(pts), []
    for x, y, s in px:
        if not (0 <= x < 320 and 0 <= y < H) or (occ[y, x] and not force):
            break
        got.append((x, y, s))
    if len(got) < minlen:
        return False
    for x, y, _s in got:
        occ[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            if 0 <= y + dy < H and 0 <= x + dx < 320:
                occ[y + dy, x + dx] = True
    a = np.array(got, np.float32)
    if s0 is None:
        s0 = math.hypot(got[0][0] - CPX, (got[0][1] - CPY) * A)
    TR.append((a[:, 1].astype(int), a[:, 0].astype(int), a[:, 2] + s0, run))
    if via:
        VIAS.append(got[-1][:2])
    return got


def bus(pts, k, run, pitch=3, s0=None, via=True, start_via=False, force=False):
    n = 0
    for i in range(k):
        q = offset(pts, (i - (k - 1) / 2.0) * pitch)
        g = lay(q, run, s0=s0, via=via, force=force)
        if g:
            n += 1
            if start_via:
                VIAS.append(g[0][:2])
    return n


# the buses that carry packets: hand routed
cl, cr = CPX - PKG[0] - 4, CPX + PKG[0] + 4
ct, cb = CPY - 55 - 4, CPY + 55 + 4
occ[ct - 2:cb + 2, cl - 2:cr + 2] = True
for i in range(9):                                        # memory to processor: nine lines, one a chip, fanned
    y0 = DROPY + 4 + 11 * i
    y1 = CPY + int(round((y0 - CPY) * 0.86))
    x0 = 49
    j = abs(y1 - y0)
    xm = 54 + (abs(i - 4)) * 2
    lay([(x0, y0), (xm, y0), (xm + j, y1), (cl - 1, y1)][:: 1], "busB", s0=i * 13.0, force=True, via=False)
bus([(176, ct - 1), (176, 244)], 6, "busA", force=True, via=False)       # up to the monitor
bus([(104, 244), (104, ct - 1)], 6, "busB", force=True, via=False)
# processor to the drives, and out under them to the ramp's side
# processor down through the open board to the front panel, and to the keyboard
bus([(151, 394), (151, 412), (155, 416), (155, 423)], 5, "busA", via=False)
bus([(87, 463), (100, 463), (112, 475), (112, 477)], 4, "busC", via=False)
bus([(233, 400), (233, 440), (237, 444), (237, 455)], 3, "busB", s0=0)
bus([(64, 398), (64, 392), (72, 384), (72, 366)], 4, "busC")
# lower board: out of the panel, round the flippers, down to the gold edge
bus([(100, 557), (92, 565), (92, 575), (66, 601), (66, 606)], 5, "busA", via=False)
bus([(200, 557), (208, 565), (208, 575), (234, 601), (234, 606)], 5, "busB", via=False)
bus([(150, 557), (150, 565)], 9, "busC", via=False)
bus([(150, 590), (150, 613)], 6, "busB", via=False)
# top: the supply feeds the capacitors, the cards come down to the monitor
bus([(76, 84), (90, 84), (94, 88)], 3, "busB")
bus([(160, 69), (160, 104), (164, 108), (164, 138)], 3, "busA")
bus([(128, 69), (128, 104)], 4, "busC")
bus([(206, 69), (206, 118), (194, 130), (194, 160)], 4, "busB")
bus([(86, 69), (86, 72), (84, 74), (84, 118), (92, 126), (92, 160)], 4, "busA")
bus([(62, 112), (62, 160)], 4, "busB")
bus([(258, 66), (258, 88)], 3, "busA")

# everything else walks, as an autorouter does: away from the processor, straight while it can be,
# round what is in the way on 45 degree legs, and beside whatever was laid before it. A slow field
# turns whole neighbourhoods of runs together, which is what makes them buses and not hair.
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
field = E.fbm(np.random.default_rng(12), 46, 2).reshape(H, 2, 320, 2).mean((1, 3))
fq = np.quantile(field, (0.30, 0.70))


def head_for(x, y):
    dx, dy = x - CPX, (y - CPY) * A
    return (0 if dx > 0 else 4) if abs(dx) > abs(dy) * 1.05 else (2 if dy > 0 else 6)


def walk(x, y, main, limit=150, minlen=20, run="ripple"):
    if not (0 <= x < 320 and 0 <= y < H) or occ[y, x]:
        return None
    path, side, sidestep = [(x, y)], 1, 0
    while len(path) < limit:
        f_ = field[y, x]
        turn = -1 if f_ < fq[0] else 1 if f_ > fq[1] else 0
        for d in (main + turn, main, main + side, main - side, main + 2 * side, main - 2 * side):
            if abs(d - main) == 2 and sidestep > 16:
                continue
            dx, dy = DIRS[d % 8]
            nx_, ny_ = x + dx, y + dy
            if 0 <= nx_ < 320 and 0 <= ny_ < H and not occ[ny_, nx_] and (nx_, ny_) not in path[-3:]:
                if d != main:
                    side = 1 if d > main else -1
                sidestep = sidestep + 1 if abs(d - main) == 2 else 0
                x, y = nx_, ny_
                path.append((x, y))
                break
        else:
            break
    if len(path) < minlen:
        return None
    for x, y in path:
        occ[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            if 0 <= y + dy < H and 0 <= x + dx < 320:
                occ[y + dy, x + dx] = True
    q_ = np.array(path, float)
    st_ = np.hypot(np.diff(q_[:, 0]), np.diff(q_[:, 1]) * A)
    s_ = np.concatenate([[0], np.cumsum(st_)]) + math.hypot(path[0][0] - CPX, (path[0][1] - CPY) * A)
    TR.append((q_[:, 1].astype(int), q_[:, 0].astype(int), s_, run))
    VIAS.append(path[-1])
    return path


occ[ct - 2:cb + 2, cl - 2:cr + 2] = True
for i in range(cl + 3, cr - 1, 4):                          # from the processor's own pads first
    walk(i, ct - 4, 6, 60, 6), walk(i, cb + 3, 2, 200, 6)
for j in range(ct + 3, cb - 1, 4):
    walk(cl - 4, j, 4, 80, 6), walk(cr + 3, j, 0, 80, 6)
srcs = [(x, 69, 2) for x in range(78, 226, 3)] + [(x, 556, 2) for x in range(96, 210, 3)] + \
       [(x, 474, 6) for x in range(82, 222, 3)] + [(x, 396, 2) for x in range(80, 204, 3)] + \
       [(x, 18, 6) for x in range(80, 224, 3)] + [(x, 140, 2) for x in range(14, 54, 3)]
for x, y, dr in srcs:
    for dy in range(0, 5):
        if walk(x, y + dy * (1 if dr == 2 else -1), dr, 170, 12, "ripple" if rng.random() < 0.8 else None):
            VIAS.append((x, y + dy * (1 if dr == 2 else -1)))
            break
order = sorted(((int(rng.integers(8, 292)), int(rng.integers(8, 634))) for _ in range(9000)),
               key=lambda p: math.hypot(p[0] - CPX, (p[1] - CPY) * A) + rng.random() * 40)
for lo in (46, 24, 13):
    for x, y in order:
        if not occ[y, x]:
            g = walk(x, y, head_for(x, y), 170, lo, "ripple" if rng.random() < 0.8 else None)
            if g and rng.random() < 0.5:
                VIAS.append(g[0])

traceimg = {None: C("mask", 4), "ripple": C("mask", 4), "busA": C("mask", 5), "busB": C("mask", 5), "busC": C("mask", 5)}
for ys, xs, s, run in TR:
    for x, y in zip(xs, ys):                              # a trace stands a little proud: a dark line on its lee side
        P(x, y + 1, x + 1, y + 2, C("mask", 1), 0.5)
for ys, xs, s, run in TR:
    for x, y in zip(xs, ys):
        P(x, y, x + 1, y + 1, traceimg[run])
for k, (x, y) in enumerate(VIAS):                          # vias: a ring of tinned copper, some only a dot
    if k % 5 == 0:
        P(x - 1, y - 1, x + 2, y + 2, C("gold", 1)), P(x - 1, y - 1, x + 1, y, C("gold", 2)), P(x - 1, y, x, y + 1, C("gold", 2))
        P(x, y, x + 1, y + 1, BLK)
    else:
        P(x - 1, y, x + 2, y + 1, C("mask", 1)), P(x, y - 1, x + 1, y + 2, C("mask", 1)), P(x, y, x + 1, y + 1, C("gold", 2))
for f in PARTS:
    f()

# ============================================================ 4. the big fittings on the floor
# ---- the power supply: a pressed steel plate with the fan's opening
sl, d = slab(13, 48, 73, 108, "wall", 0.24, r=4, bevel=2.2, sh=3, cover=False, brushed=0.10, amp=0.22)
for sx, sy in ((18, 52), (68, 52), (18, 104), (68, 104)):
    screw(sx, sy, 2.2)
sl = bwin([FAN], FAN_R + 6)
q = np.hypot(XM[sl] - FAN[0], YM[sl] - FAN[1] * A)
lt = -((XM[sl] - FAN[0]) * 0.55 + (YM[sl] - FAN[1] * A) * 0.83) / np.maximum(q, 1)
t.paint(sl, aa(q - FAN_R - 1.6), rq("wall", 0.34 - 0.24 * lt, sl))
t.paint(sl, aa(q - FAN_R), C("chip", 0))

# its loom: four wires down to a power plug on the board, each a rounded lead with a lit side
for i, (r_, a_, b_, x_) in enumerate((("chip", 2, 3, 20), ("red", 2, 3, 24), ("gold", 3, 4, 28), ("red", 2, 3, 32), ("chip", 2, 3, 36))):
    pts = [(x_ + 6 + 2 * i, 107), (x_ + 6 + 2 * i, 111), (x_, 120), (x_, 128)]
    ws = bwin(pts, 6)
    fpw, _m = E.fillet([T(p) for p in pts], 8)
    dd = E.sd_pline(XM[ws], YM[ws], fpw)
    t.paint(ws, 0.6 * np.roll(np.roll(aa(dd - 1.2), 4, 0), 3, 1), BLK)
    t.paint(ws, aa(dd - 1.7), BLK), t.paint(ws, aa(dd - 1.2), C(r_, a_))
    t.paint(ws, aa(E.sd_pline(XM[ws] + 0.5, YM[ws] + 0.3, fpw) - 0.4), C(r_, b_))
shadow(16, 126, 41, 135, 2, 0.6)
bev(16, 126, 41, 135, "beige", 5, up=1, dn=2)
for x_ in (19, 23, 27, 31, 35):
    P(x_, 129, x_ + 3, 133, C("beige", 2)), P(x_, 129, x_ + 3, 130, C("beige", 0)), P(x_ + 1, 130, x_ + 2, 133, C("gold", 4))
# ---- the speaker: a steel basket, a paper cone (the rings are palette), a dust cap
sl = bwin([SPK], SPK_R + 6)
X, Y = XM[sl] - SPK[0], YM[sl] - SPK[1] * A
q = np.hypot(X, Y)
lt = -(X * 0.55 + Y * 0.83) / np.maximum(q, 1)
t.paint(sl, 0.6 * aa(np.hypot(X - 2.5, Y - 3) - SPK_R), BLK)
t.paint(sl, aa(q - SPK_R), rq("wall", 0.33 + 0.25 * lt, sl))
t.paint(sl, aa(np.abs(q - SPK_R + 0.6) - 0.5), rc("wall", 0.5 + 0.3 * lt))
t.paint(sl, aa(q - SPK_R + 3.2), C("chip", 0))
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    P(SPK[0] + 23.2 * math.cos(a) - 1, SPK[1] + 23.2 * math.sin(a) / A - 1, SPK[0] + 23.2 * math.cos(a) + 1,
      SPK[1] + 23.2 * math.sin(a) / A + 1, C("wall", 0))

# ---- the coprocessor's empty socket
bev(184, 414, 228, 456, "chip", 1, d=1, up=2), P(185, 415, 227, 416, C("chip", 2))
P(194, 424, 218, 446, C("mask", 2))
P(194, 424, 218, 425, BLK), P(194, 424, 195, 446, BLK), P(195, 445, 218, 446, C("chip", 3))
for i in range(186, 226, 3):
    for j in range(416, 455, 3):
        if not (192 <= i <= 218 and 422 <= j <= 446):
            P(i, j, i + 2, j + 2, C("gold", 2)), P(i, j, i + 1, j + 1, C("gold", 4)), P(i + 1, j + 1, i + 2, j + 2, C("chip", 0))
P(184, 454, 187, 456, C("mask", 2))
text(206, 428, "MATH", C("silk", 2), centre=True), text(206, 436, "U2", C("silk", 1), centre=True)

# ---- the table's name, etched in bare copper
m = E.scale_mask(E.text_mask("640K", F5), 2, 2)
nx, ny = 152 - m.shape[1] // 2, 428
P(nx - 5, ny - 4, nx + m.shape[1] + 5, ny + 26, C("mask", 1))
for a_ in (0, 1):
    P(nx - 5, (ny - 4, ny + 25)[a_], nx + m.shape[1] + 5, (ny - 3, ny + 26)[a_], C("silk", 0))
    P((nx - 5, nx + m.shape[1] + 4)[a_], ny - 4, (nx - 4, nx + m.shape[1] + 5)[a_], ny + 26, C("silk", 0))
t.stamp(nx + 1, ny + 1, m, BLK)
t.stamp(nx, ny, m, C("gold", 3))
hi = m & ~np.roll(np.roll(m, 1, 0), 1, 1)
t.stamp(nx, ny, hi, C("gold", 5))
text(152, ny + 18, "SYSTEM BOARD", C("silk", 1), centre=True)

# ---- the processor -------------------------------------------------------------------
px0, px1, py0, py1 = CPX - PKG[0], CPX + PKG[0], CPY - 55, CPY + 55
for i in range(px0 + 3, px1 - 2, 4):                      # its pads
    for y0, y1 in ((py0 - 4, py0), (py1, py1 + 4)):
        P(i, y0, i + 2, y1, C("gold", 3)), P(i + 1, y0, i + 2, y1, C("gold", 1)), P(i, y0, i + 1, y0 + 1, C("gold", 5))
for j in range(py0 + 3, py1 - 2, 4):
    for x0, x1 in ((px0 - 4, px0), (px1, px1 + 4)):
        P(x0, j, x1, j + 2, C("gold", 3)), P(x0, j + 1, x1, j + 2, C("gold", 1)), P(x0, j, x0 + 1, j + 1, C("gold", 5))
sl, d = slab(px0, py0, px1, py1, "plum", 0.50, r=3, bevel=2.6, sh=4, cover=False, amp=0.34)
X, Y = XM[sl] - CPX, YM[sl] - CPY * A
inside = aa(d + 2.0)
qx, qy = np.abs(X), np.abs(Y)
qq = np.maximum(qx, qy * 62 / 66)                          # square rings scaled to the package
grain = E.fbm(np.random.default_rng(9), 9, 3)[sl]
t.paint(sl, inside, rq("plum", 0.36 + 0.26 * grain - 0.0007 * (X + Y), sl))
# printed runs from the ledge to the package's edge
ang = np.arctan2(Y * 62 / 66, X)
for sgn_ax in (0, 1):
    u, v = (X, Y * 62 / 66) if sgn_ax == 0 else (Y * 62 / 66, X)
    fr = u / np.maximum(np.abs(v), 1) * 53
    ln = np.abs(np.mod(fr + 2, 4.0) - 2.0) * np.abs(v) / 53
    on = (np.abs(v) >= np.abs(u) - 0.5) & (np.abs(v) > 51) & (np.abs(v) < 60.5)
    t.paint(sl, aa(ln - 0.42) * on * 0.75, C("plum", 1))
# the seal ring: a gold frame, then the ledge, then the cavity
seal = E.sd_box(X, Y, -52, -55, 52, 55)
lt = lit_of(seal)
t.paint(sl, aa(seal - 0.8), C("plum", 0))
t.paint(sl, aa(seal), rq("gold", 0.62 + 0.36 * lt * E.smooth(3.4, 0, -seal), sl))
t.paint(sl, aa(seal + 3.6), C("gold", 0))
t.paint(sl, aa(seal + 4.4), rc("plum", 0.16))
DIE = 40.0
die = E.sd_box(X, Y, -DIE, -DIE, DIE, DIE)
t.paint(sl, 0.8 * np.clip(1 - die / 5, 0, 1), BLK)

# the lettering on the ceramic
for s_, x_, y_ in (("OS8088", px0 + 5, py0 + 2), ("640K-10", px1 - 5 - tw("640K-10"), py0 + 2)):
    text(x_, y_, s_, C("plum", 5))
text(px0 + 5, py1 - 7, "8948", C("plum", 4)), text(px1 - 5 - tw("CERAMIC"), py1 - 7, "CERAMIC", C("plum", 4))
P(px0 + 3, py1 - 12, px0 + 6, py1 - 10, C("gold", 4))

# the die: a floor plan of blocks with streets between them, pads round its edge
dx0, dx1, dy0, dy1 = CPX - 40, CPX + 40, CPY - 33, CPY + 33
P(dx0, dy0, dx1, dy1, C("violet", 0))
P(dx0, dy0, dx1, dy0 + 1, C("violet", 2)), P(dx0, dy0, dx0 + 1, dy1, C("violet", 2))
for i in range(dx0 + 2, dx1 - 2, 4):
    for j in (dy0 + 1, dy1 - 3):
        P(i, j, i + 2, j + 2, C("gold", 4)), P(i + 1, j + 1, i + 2, j + 2, C("gold", 2))
for j in range(dy0 + 5, dy1 - 5, 4):
    for i in (dx0 + 1, dx1 - 3):
        P(i, j, i + 2, j + 2, C("gold", 4)), P(i + 1, j + 1, i + 2, j + 2, C("gold", 2))
BLOCKS = [  # x0 y0 x1 y1 (from the die's top left), kind, ramp
    (5, 5, 27, 17, "rom", "blue"), (29, 5, 49, 12, "logic", "violet"), (51, 5, 75, 17, "ram", "cyan"),
    (29, 14, 49, 17, "bar", "gold"), (29, 19, 51, 21, "bar", "blue"),
    (5, 19, 15, 34, "path", "plum"), (5, 36, 15, 47, "logic", "violet"), (17, 19, 27, 47, "ram", "blue"),
    (53, 19, 63, 29, "logic", "violet"), (53, 31, 63, 47, "logic", "cyan"), (65, 19, 75, 47, "path", "blue"),
    (29, 45, 51, 47, "bar", "gold"),
    (5, 49, 21, 61, "ram", "violet"), (23, 49, 37, 61, "logic", "cyan"), (39, 49, 51, 54, "bar", "plum"),
    (39, 56, 51, 61, "logic", "gold"), (53, 49, 75, 61, "rom", "cyan"),
]
WINDOWS = np.zeros((H, 320), bool)
STREET = np.zeros((H, 320), bool)
STREET[dy0 + 4:dy1 - 4, dx0 + 4:dx1 - 4] = True
for x0, y0, x1, y1, kind, ramp in BLOCKS:
    x0, x1, y0, y1 = x0 + dx0, x1 + dx0, y0 + dy0, y1 + dy0
    STREET[y0 - 0:y1 + 0, x0 - 0:x1 + 0] = False
    P(x0, y0, x1, y1, C(ramp, 0) if ramp != "plum" else C("plum", 1))
    P(x0, y0, x1, y0 + 1, C(ramp, 1 if ramp != "plum" else 3)), P(x0, y0, x0 + 1, y1, C(ramp, 1 if ramp != "plum" else 3))
    P(x0, y1 - 1, x1, y1, BLK), P(x1 - 1, y0, x1, y1, BLK)
    for y in range(y0 + 1, y1 - 1):
        for x in range(x0 + 1, x1 - 1):
            if kind == "rom" and (x - x0) % 2 and (y - y0) % 2:
                P(x, y, x + 1, y + 1, C(ramp, 2 if (x * 7 + y * 13) % 5 < 2 else 1))
                WINDOWS[y, x] = rng.random() < 0.42
            elif kind == "ram" and (x - x0) % 3 and (y - y0) % 2:
                P(x, y, x + 1, y + 1, C(ramp, 1))
                WINDOWS[y, x] = rng.random() < 0.30
            elif kind == "path" and (x - x0) % 2:
                P(x, y, x + 1, y + 1, C(ramp, 1 if ramp != "plum" else 3))
                WINDOWS[y, x] = (y - y0) % 3 == 0 and rng.random() < 0.6
            elif kind == "logic" and rng.random() < 0.5:
                P(x, y, x + 1, y + 1, C(ramp, 1))
                WINDOWS[y, x] = rng.random() < 0.6
            elif kind == "bar" and (x - x0) % 3:
                P(x, y, x + 1, y + 1, C(ramp, 2))
# bond wires: from each pad out to the ledge, each with its shadow
wires = []
for i, x in enumerate(range(dx0 + 3, dx1 - 1, 4)):
    f = (x - CPX) / 40.0
    for sg, yd in ((-1, dy0 + 1), (1, dy1 - 1)):
        wires.append(((x, yd), (CPX + f * 47.0, CPY + sg * 41.5)))
for i, y in enumerate(range(dy0 + 6, dy1 - 4, 4)):
    f = (y - CPY) / 33.0
    for sg, xd in ((-1, dx0 + 1), (1, dx1 - 1)):
        wires.append(((xd, y), (CPX + sg * 47.0, CPY + f * 38.5)))
for a_, b_ in wires:                                      # fingers on the ledge
    P(b_[0] - 1, b_[1] - 1, b_[0] + 1, b_[1] + 1, C("gold", 3))
for a_, b_ in wires:
    ws = bwin([a_, b_], 4)
    dd = E.sd_seg(XM[ws] - 1.0, YM[ws] - 1.8, T(a_), T(b_))
    t.paint(ws, 0.75 * aa(dd - 0.4), BLK)
for a_, b_ in wires:
    ws = bwin([a_, b_], 3)
    t.paint(ws, aa(E.sd_seg(XM[ws], YM[ws], T(a_), T(b_)) - 0.42), C("gold", 4))
FETCH_R = 9.5
sl = bwin([CPU], 16)
q = np.hypot(XM[sl] - CPX, YM[sl] - CPY * A)
t.paint(sl, aa(q - 13.5), C("gold", 0))
STREET[np.hypot(XW - CPX, YW - CPY * A) < 13.4] = False
WINDOWS[np.hypot(XW - CPX, YW - CPY * A) < 14.5] = False

# ---- light on the board at night: warm round the processor and the screens, dark at the rim
fl = np.ones((E.MH, E.MW), np.float32)
r_c = np.hypot((XM - CPX) / 1.0, YM - CPY * A)
spill = np.exp(-np.maximum(E.sd_box(XM, YM, px0, py0 * A, px1, py1 * A), 0) / 20.0)
spill2 = np.exp(-np.maximum(E.sd_box(XM, YM, 88, 176 * A, 216, 224 * A), 0) / 13.0)
spill3 = np.exp(-np.maximum(E.sd_box(XM, YM, 88, 488 * A, 216, 536 * A), 0) / 13.0)
out_pkg = E.sd_box(XM, YM, px0, py0 * A, px1, py1 * A) > 0
fl *= 0.90 + 0.22 * E.fbm(np.random.default_rng(3), 80, 3)
fl *= 1 - 0.28 * E.smooth(-26, 0, d_in)
warm = (0.5 * spill * out_pkg + 0.45 * spill2 + 0.45 * spill3)[..., None]
for bx in ((12, 47, 74, 110), (px0 - 4, py0 - 4, px1 + 4, py1 + 4), (SPK[0] - 27, SPK[1] - 23, SPK[0] + 27, SPK[1] + 23)):
    b_ = mwin(*bx)                                         # solid things keep their own colours
    fl[b_], warm[b_] = 1, 0
t.rgb *= fl[..., None]
t.rgb *= 1 + warm * np.array((1.25, 0.75, 0.20), np.float32)

# ================================================================= 5. lanes, exterior, walls
def lane(x0, y0, x1, y1, c=None, a=0.8):
    P(x0, y0, x1, y1, C("mask", 0) if c is None else c, a)


for o in L["orbits"]:
    lane(o[0], o[1], o[2], o[3])
sl_l = L["slings"][0]
in_l, out_l = (32, 496, 50, 550), (8, 496, 28, 574)
for x0, y0, x1, y1 in (in_l, out_l):
    lane(x0, y0, x1, y1), lane(300 - x1, y0, 300 - x0, y1)
P(pl[0], 30, pl[2], pl[3], C("mask", 0), 0.85)
for y in range(66, 596):                                    # the plunger lane: a ruled strip between two guard traces
    P(299, y, 300, y + 1, C("mask", 3)), P(314, y, 315, y + 1, C("mask", 3))
for k in range(0, 41):
    y = 590 - 13 * k
    P(299, y, 303 if k % 4 else 304, y + 1, C("silk", 0)), P(311 if k % 4 else 310, y, 315, y + 1, C("silk", 0))
for x in CARDS[:-1]:
    lane(x + 4, CARD_Y[0] - 2, x + 24, CARD_Y[1] + 2)

# the outside: beige case plastic, with a woven tooth and moulded vents
ext = np.zeros((H, 320, 3), np.float32) + C("beige", 2)
ext[(np.arange(H)[:, None] + np.arange(320)[None]) % 2 == 0] = C("beige", 2) * 0.93
t.paint(E.FULL, aa(-d_in), E.up(ext), cover=True)
dw = -d_inw
t.stamp(0, 0, (np.abs(dw + 8.0) < 0.7), C("beige", 1))
t.stamp(0, 0, (np.abs(dw + 9.2) < 0.7), C("beige", 4))
yy, xx = np.mgrid[0:H, 0:320]
vent = (dw < -12.5) & (yy < 44) & (yy % 4 == 1) & (xx > 4) & (xx < 315)
t.stamp(0, 0, vent, C("beige", 0)), t.stamp(0, 1, vent, C("beige", 4))
screw(8, 9, 3.4), screw(312, 8, 3.4)

# the gold edge along the apron: the board's own fingers, plugged into the keyboard
ew = edge_y(XW[0])
v_ap = (yy - ew[None])                                    # lines below the apron's edge
fing = (v_ap > -12) & (v_ap < -3) & (xx > 8) & (xx < 292) & ((xx < 121) | (xx > 179))
ph = np.where(xx < CX, xx - 1, 300 - xx) % 5
t.stamp(0, 0, fing, C("mask", 1))
t.stamp(0, 0, fing & (ph < 3), C("gold", 2)), t.stamp(0, 0, fing & (ph == 0), C("gold", 4))
t.stamp(0, 0, fing & (ph == 2), C("gold", 1))
t.stamp(0, 0, (v_ap > -13) & (v_ap <= -12) & (xx > 8) & (xx < 292) & ((xx < 121) | (xx > 179)), C("silk", 0))

# the drain
ds = mwin(125, ay - 6, 175, H)
t.paint(ds, E.smooth(ay - 6, ay + 6, YM[ds] / A), BLK)

band = np.maximum(-d_in, -(-d_in + 4.2))
t.metal(E.FULL, band, ao=0.6)


def capsule(a, b, r, **kw):
    s_ = bwin([a, b], r + 5)
    t.metal(s_, E.sd_seg(XM[s_], YM[s_], T(a), T(b)) - r, **kw)


def post(p, r=3.0):
    s_ = bwin([p], r + 5)
    t.metal(s_, E.sd_circle(XM[s_], YM[s_], T(p), r), top=0.95, bevel=2.2)


for side in (0, 1):
    og = E.orbit_guide(L, side)
    s_ = bwin(og, 8)
    t.metal(s_, E.sd_pline(XM[s_], YM[s_], [T(p) for p in og]) - 2.0)
    post((og[0][0], og[0][1] - 1)), post((og[-1][0], og[-1][1] + 1))
    p0, p1, p2 = E.divider(L, side)
    s_ = bwin([p0, p1, p2], 8)
    t.metal(s_, E.sd_pline(XM[s_], YM[s_], [T(p0), T(p1), T(p2)]) - 1.5)
    post(p0, 2.0)
    arc = E.foot_arc(L, side)
    s_ = bwin(arc, 6)
    t.metal(s_, E.sd_pline(XM[s_], YM[s_], [T(p) for p in arc]) - 1.0, top=0.85, bevel=0.9, ao=0.45)
    post(arc[0], 2.0), post(arc[-1], 1.6)
capsule((294, pl[1] + 2), (294, pl[1] + 3), 2.0)
faces = []
for tri in L["slings"]:
    s_ = bwin(tri, 8)
    d = E.sd_poly(XM[s_], YM[s_], [T(p) for p in tri]) - 2.0
    t.metal(s_, d, top=0.95, bevel=1.3)
    faces.append((s_, d, tri))
for tri in L["slings"]:
    for p in tri:
        post(p, 2.7)
for b in BUMP:
    s_ = bwin([b], BR + 6)
    q = np.hypot(XM[s_] - b[0], YM[s_] - b[1] * A)
    t.metal(s_, np.abs(q - (BR - 0.7)) - 0.9, top=0.9, bevel=1.0, ao=0.7)
# the plunger's cap
pcx = 307
s_ = mwin(pl[0], pl[3] - 44, pl[2], pl[3] - 30)
t.metal(s_, E.sd_box(XM[s_], YM[s_], pl[0] + 3.5, (pl[3] - 40) * A, pl[2] - 3.5, (pl[3] - 36) * A) - 1.0, top=0.85, ao=0.4)
# cards: the slot's black body on the board, then the card standing in it
for x in CARDS:
    P(x - 4, CARD_Y[0] + 1, x + 6, CARD_Y[1] + 6, BLK, 0.55)
    capsule((x + 0.0, CARD_Y[0] + 2.5), (x, CARD_Y[1] - 2.5), 3.6, top=0.45, bevel=1.6)
t.flush_walls()

# ---- the cards' own detail, seen from above: board edge, parts, bracket, gold
cc = ["blue", "red", "cyan", "amber", "plum", "blue"]
for i, (x, r_) in enumerate(zip(CARDS, cc)):
    y0, y1 = CARD_Y
    P(x - 3, y0 + 3, x + 3, y1 - 3, C("chip", 0))
    P(x - 1, y0 + 3, x, y1 - 3, C(r_, 2)), P(x, y0 + 3, x + 1, y1 - 3, C(r_, 1))
    for j, yy_ in enumerate(range(y0 + 5, y1 - 7, 5)):
        P(x + 1, yy_, x + 3, yy_ + 3, C("chip", 2)), P(x + 1, yy_, x + 3, yy_ + 1, C("chip", 3))
        P(x - 3, yy_ + 1, x - 1, yy_ + 3, C("wall", 2) if j % 2 else C("gold", 3))
    P(x - 4, y0 - 1, x + 4, y0 + 2, C("wall", 4)), P(x - 4, y0 - 1, x + 4, y0, C("wall", 6)), P(x - 4, y0 + 2, x + 4, y0 + 3, C("wall", 0))
    P(x - 1, y0, x + 1, y0 + 1, C("wall", 0))
    for yy_ in range(y1 - 6, y1 - 2, 2):
        P(x - 3, yy_, x + 3, yy_ + 1, C("gold", 4)), P(x - 3, yy_ + 1, x + 3, yy_ + 2, C("gold", 1))

# ---- slingshots: blue plastic, a voltage bolt (palette) at the point farthest from the bands
for s_, d, tri in faces:
    X, Y = XM[s_], YM[s_]
    a = aa(d + 2.6)
    g = E.sling_star(tri)
    q = np.hypot(X - g[0], Y - g[1])
    t.paint(s_, a, rq("blue", 0.62 - 0.030 * q, s_), cover=True)
    t.wall[s_] *= 1 - a
    t.paint(s_, aa(np.abs(d + 2.6) - 0.45) * (d < -1.5), C("blue", 0))
    t.paint(s_, aa(np.abs(d + 4.6) - 0.35) * (d < -3), C("blue", 0))

# ---- capacitor bumpers
for b in BUMP:
    s_ = bwin([b], BR + 2)
    X, Y = XM[s_] - b[0], YM[s_] - b[1] * A
    q = np.hypot(X, Y)
    t.paint(s_, aa(q - (BR - 1.6)), C("chip", 0), cover=True)
    t.paint(s_, aa(q - 7.4), rq("wall", 0.60 - 0.30 * (X + Y) / 10.0, s_), cover=True)
    t.paint(s_, aa(np.abs(q - 7.4) - 0.5), C("wall", 6))

# ================================================================= 6. things that stand up
# ---- the hard disk: a cast frame, the platter's well, the arm
slab(206, 246, 243, 291, "wall", 0.40, r=4, bevel=2.2, sh=4, brushed=0.10)
s_ = bwin([HDD], 22)
q = np.hypot(XM[s_] - HDD[0], YM[s_] - HDD[1] * A)
t.paint(s_, aa(q - 18.4), C("wall", 0)), t.paint(s_, aa(q - 17.4), BLK)
for sx, sy in ((210, 250), (239, 250), (210, 287), (239, 287)):
    screw(sx, sy, 1.7)
# ---- the floppy drive: a steel lid and its label, a beige front, the slot a ball fits
slab(204, 295, 244, 340, "wall", 0.46, r=2, bevel=2.0, sh=5, brushed=0.14)
P(209, 299, 239, 317, C("beige", 5)), P(209, 299, 239, 303, C("red", 2)), P(209, 317, 239, 318, C("wall", 0))
P(209, 299, 239, 300, C("red", 3))
text(224, 305, "DRIVE A", C("beige", 1), centre=True)
P(212, 313, 236, 314, C("beige", 3)), P(212, 315, 230, 316, C("beige", 3))
sl, d = slab(204, 320, 244, 341, "beige", 0.60, r=2, bevel=1.8, sh=0)
P(210, 327, 238, 342, BLK), P(210, 326, 238, 327, C("beige", 1)), P(209, 327, 210, 341, C("beige", 1)), P(238, 327, 239, 341, C("beige", 5))
P(212, 329, 236, 331, C("chip", 2)), P(212, 331, 236, 332, C("chip", 1))
P(218, 322, 230, 325, C("chip", 2)), P(218, 322, 230, 323, C("chip", 3)), P(218, 325, 230, 326, C("beige", 0))    # the latch

# ---- DIP switch blocks (stand-ups): SW1 under the memory, SW2 at the top right
SWS = [(34, 362, "SW1"), (252, 88, "SW2")]
SW_NUB = []
for x, y, s in SWS:
    shadow(x, y, x + 14, y + 36, 2, 0.6)
    bev(x, y, x + 14, y + 36, "red", 2, up=1, dn=1, cover=True)
    t.cover[y * 2:(y + 36) * 2, x * 2:(x + 14) * 2] = 1
    for k in range(4):
        yy_ = y + 2 + k * 9 - (k > 1)
        P(x + 2, yy_, x + 12, yy_ + 6, C("chip", 0)), P(x + 2, yy_ + 5, x + 12, yy_ + 6, C("red", 0))
        SW_NUB.append((x + 3, yy_ + 1, k % 2))
keep_ = P(37, 399, 49, 405, C("mask", 1)), text(37, 399, "SW1", C("silk", 1)), text(254, 126, "SW2", C("silk", 1))

# ---- the clock crystal, a bright can by the switches
slab(244, 76, 268, 83, "wall", 0.60, r=3.6, bevel=2.2, sh=2, cover=False)
text(256, 77, "4.77", C("wall", 0), centre=True)

# ---- the memory bank's strip: legs either side of each target
P(DROPX - 5, DROPY - 3, DROPX + 6, DROPY + 9 * 11, C("mask", 0))
for i in range(9):
    for j in (1, 4, 7):
        P(DROPX - 5, DROPY + 11 * i + j, DROPX - 4, DROPY + 11 * i + j + 1, C("wall", 3))
        P(DROPX + 4, DROPY + 11 * i + j, DROPX + 6, DROPY + 11 * i + j + 1, C("wall", 3))

# ---- a display's housing, in case plastic
def housing(x, y, l, tp, r, bt, rad=5.0, glass=4):
    x0, y0, x1, y1 = x - l, y - tp, x + 128 + r, y + 48 + bt
    s_, d = slab(x0, y0, x1, y1, "beige", 0.60, r=rad, bevel=2.6, sh=5, amp=0.36)
    g = rbox(s_, x - glass, y - glass + 0.5, x + 128 + glass, y + 48 + glass - 0.5, 3.5)
    li = lit_of(g)
    t.paint(s_, aa(g - 2.6), rq("beige", 0.42 - 0.34 * li, s_, 0.2))                 # the recess's slope
    t.paint(s_, aa(g), BLK, cover=True)
    return s_, g


G1 = housing(D1[0], D1[1], 11, 11, 11, 15)
# the monitor's chin: brand plate, two knobs, vents over the top
P(90, 230, 125, 238, C("beige", 2)), P(90, 230, 125, 231, C("beige", 1)), P(90, 238, 125, 239, C("beige", 5))
text(92, 232, "PHOSPHOR", C("beige", 6))
for x in (178, 192):
    s_ = bwin([(x, 234.5)], 7)
    q = np.hypot(XM[s_] - x, YM[s_] - 234.5 * A)
    t.paint(s_, aa(q - 4.8), C("beige", 1)), t.paint(s_, aa(q - 3.9), rc("chip", 0.72 - 0.07 * (XM[s_] - x + YM[s_] - 234.5 * A)))
    P(x - 1, 232, x, 235, C("wall", 5))
for x in range(136, 168, 4):
    P(x, 231, x + 2, 238, C("beige", 0)), P(x + 2, 231, x + 3, 238, C("beige", 5))
P(206, 233, 212, 236, C("beige", 1))
for x in range(100, 204, 4):
    P(x, 167, x + 2, 170, C("beige", 1)), P(x + 2, 167, x + 3, 170, C("beige", 5))

slab(94, 536, 210, 554, "beige", 0.52, r=3, bevel=2.2, sh=4)
G2 = housing(D2[0], D2[1], 8, 9, 8, 7, rad=4)
P(96, 541, 208, 542, C("beige", 1))
# the panel's lower lip: lock, lamps, the button
s_ = bwin([(103, 547.5)], 8)
q = np.hypot(XM[s_] - 103, YM[s_] - 547.5 * A)
t.paint(s_, aa(q - 5.0), C("wall", 0)), t.paint(s_, aa(q - 4.2), rc("wall", 0.70 - 0.06 * (XM[s_] - 103 + YM[s_] - 547.5 * A)))
P(102, 545, 104, 550, BLK)
for x in range(188, 206, 3):
    P(x, 544, x + 1, 551, C("beige", 0)), P(x + 1, 544, x + 2, 551, C("beige", 5))
P(131, 543, 169, 552, C("chip", 0)), P(131, 552, 169, 553, C("beige", 6))
P(113, 545, 123, 550, C("beige", 1)), P(175, 545, 182, 550, C("beige", 1))

# ---- the keyboard: two wedges of keycaps on a beige case, their rows along the apron's edge
kb = (d_inw > 5.2) & (yy > 590) & (xx < 293) & (xx > 1)
kb[:, 123:178] = False
t.stamp(0, 0, kb, C("beige", 2), cover=True)
KEYS = []
LETTERS = ["1234567", "QWERTYU", "ASDFGHJ"]
RIGHTS = ["890-", "IOP", "KL"]
for side in (0, 1):
    x_a, x_b = (12, 121) if side == 0 else (179, 288)
    v = 5
    for row in range(4):
        hh = 11 if row == 0 else 10
        pitch = 21 if row == 0 else 14
        xs0 = x_a + (0 if row == 0 else 3 * row)
        k = 0
        x = xs0
        while x + pitch - 2 <= x_b + 1:
            KEYS.append((side, row, k, x, x + pitch - 2, v, v + hh - 1))
            x += pitch
            k += 1
        v += hh + 1
FK = np.zeros((H, 320), np.int32)                          # which F key's face a pixel is on, plus one
for side, row, k, x0, x1, v0, v1 in KEYS:
    ys_ = ew[None] + 0
    xm = int((x0 + x1) // 2)
    if edge_y(xm) + v0 + 4 > H:
        continue
    loc = np.floor(yy - np.round(ew)[None]).astype(int)
    m = (xx >= x0) & (xx < x1) & (loc >= v0) & (loc < v1) & (yy < H)
    fx, fy = xx - x0, loc - v0
    w, h = x1 - x0, v1 - v0
    t.stamp(0, 0, m, C("beige", 1), cover=True)
    t.stamp(0, 0, m & (fx >= 0) & (fy <= h - 2) & (fx <= w - 2), C("beige", 3))
    face = m & (fx >= 2) & (fx <= w - 3) & (fy >= 1) & (fy <= h - 4)
    t.stamp(0, 0, face, C("beige", 5))
    t.stamp(0, 0, face & ((fy == 1) | (fx == 2)), C("beige", 6))
    if row == 0:
        FK[face & ~((fy == 1) | (fx == 2))] = 1 + k + 5 * side
        # the legend goes in with the lamps
    else:
        ls = (LETTERS[row - 1] if side == 0 else RIGHTS[row - 1])
        if k < len(ls) and edge_y(xm) + v1 < H + 1:
            text(xm - 1, int(round(float(edge_y(xm)))) + v0 + 2, ls[k], C("beige", 1))
        elif edge_y(xm) + v1 < H + 1:
            P(xm - 2, round(float(edge_y(xm))) + v0 + 4, xm + 2, round(float(edge_y(xm))) + v0 + 5, C("beige", 2))

# ---- plunger lane: rod, spring
P(306, pl[3] - 36, 308, pl[3], C("gold", 3))
for j in range(pl[3] - 34, pl[3] - 1, 3):
    P(302, j, 312, j + 1, C("wall", 4)), P(302, j + 1, 312, j + 2, C("wall", 1))
ga = E.gate_arc(dict(L, displays={}))
s_ = bwin(ga, 5)
gd = E.sd_pline(XM[s_], YM[s_], [T(p) for p in ga]) - 0.6
t.paint(s_, aa(gd - 0.7) * 0.8, BLK), t.paint(s_, aa(gd), C("gold", 4), cover=True)

# ================================================================= 7. the ribbon cable
rp = [T(p) for p in RIBBON]
s_ = mwin(20, 130, 292, 412)
X, Y = XM[s_], YM[s_]
RW = 12.0


def ribbon_coords(X, Y, pts):
    """(signed lateral, arc length, segment, end clearance) with mitred corners: a cable folds, it does not bend."""
    best = np.full(X.shape, 1e9, np.float32)
    lat, s, seg = np.zeros_like(best), np.zeros_like(best), np.zeros(X.shape, int)
    acc = 0.0
    dirs = []
    for a, b in zip(pts, pts[1:]):
        q = math.hypot(b[0] - a[0], b[1] - a[1])
        dirs.append(((b[0] - a[0]) / q, (b[1] - a[1]) / q, q))
    for i, (a, (ux, uy, q)) in enumerate(zip(pts, dirs)):
        al = (X - a[0]) * ux + (Y - a[1]) * uy
        la = -(X - a[0]) * uy + (Y - a[1]) * ux
        dd = np.hypot(la, al - np.clip(al, 0, q))
        take = dd < best - 1e-3
        if i:                                             # a tie outside a corner: the fold's bisector decides
            vx, vy = dirs[i - 1][0] + ux, dirs[i - 1][1] + uy
            tie = np.abs(dd - best) <= 1e-3
            take |= tie & (((X - a[0]) * vx + (Y - a[1]) * vy) > 0)
        best = np.where(take, dd, best)
        lat, s, seg = np.where(take, la, lat), np.where(take, acc + al, s), np.where(take, i, seg)
        acc += q
    return lat, s, seg, acc, best


lat, sarc, seg, stot, near = ribbon_coords(X, Y, rp)
bed = np.maximum(np.maximum(np.abs(lat) - RW, -sarc), sarc - stot)
bed = np.where(near > 30, 30, bed)
rise = np.clip(sarc / 60.0, 0, 1)
for off, a_ in ((8, 0.42), (5, 0.4)):
    sh = np.roll(np.roll(aa(bed - 0.5) * (0.35 + 0.65 * rise), int(off * 2 / A), 0), int(off * 2 * 0.8), 1)
    t.paint(s_, sh * a_ * (1 - aa(bed)), BLK)
t.paint(s_, aa(bed - 1.0), BLK)
SEGV = np.array([0.50, 0.68, 0.58, 0.40, 0.50])                   # each flat of the fold takes the light differently
strand = np.mod(lat + RW, 2.4)
val = SEGV[seg] + np.where(strand < 1.2, 0.07, -0.16) + 0.05 * (1 - rise) * -1
t.paint(s_, aa(bed), rq("wall", val, s_, 0.2), cover=True)
t.paint(s_, aa(bed) * (lat > RW - 3.4), rc("red", 0.40 + 0.75 * (SEGV[seg] - 0.3) + np.where(strand < 1.2, 0.12, -0.1)))
# the creases
gy, gx = np.gradient(seg.astype(np.float32))
cr_ = (np.hypot(gx, gy) > 0) & (bed < 0)
t.paint(s_, cr_ * 0.75, C("wall", 0))
t.paint(s_, np.roll(np.roll(cr_, 2, 0), -2, 1) * (bed < 0) * 0.5, C("wall", 6))
edge = np.abs(np.abs(lat) - RW) - 0.8                      # clear rails on both edges
rail = np.maximum(np.maximum(edge, -sarc), sarc - stot)
rail = np.where(near > 30, 30, rail)
t.paint(s_, aa(rail), rq("wall", np.where(lat > 0, 0.70, 0.85), s_, 0), cover=True)

# the connectors at its two ends: black plastic, a gold row, a keyed notch
def plug(p, vert, w=15.5):
    x, y = p
    x0, x1, y0, y1 = (x - w, x + w, y - 4, y + 5)
    shadow(x0, y0, x1, y1, 3, 0.55)
    bev(x0, y0, x1, y1, "chip", 2, up=1, dn=2, cover=True)
    for i in range(int(x0) + 3, int(x1) - 3, 3):
        P(i, y0 + 3, i + 1, y0 + 5, C("gold", 4)), P(i, y0 + 5, i + 1, y0 + 6, C("gold", 1))


plug((256, 391), True, 13.5)
for a, b in (((243, 392), (238, 405)), ((269, 392), (269.5, 398))):    # the entrance's guides
    s2 = bwin([a, b], 6)
    d = E.sd_seg(XM[s2], YM[s2], T(a), T(b)) - 1.6
    t.paint(s2, aa(d - 0.8), BLK), t.paint(s2, aa(d), rc("wall", 0.72 + 0.28 * lit_of(d)), cover=True)

# the return: two steel wires with hoops, down over the left orbit's guide into the inlane
wp = [T(p) for p in WIRE]
fp, _m = E.fillet(wp, 14.0)
s_ = bwin(WIRE, 10)
dw_, sw_ = E.pline_st(XM[s_], YM[s_], fp)
tot = sw_.max()
inw = np.minimum(sw_ - 0.5, tot - 2 - sw_)
wires_ = np.maximum(np.abs(dw_ - 3.8) - 0.6, -inw)
hoop = np.maximum(np.maximum(np.abs(np.mod(sw_ + 9, 30.0) - 1.0) - 0.6, dw_ - 4.4), -inw)
sh = np.roll(np.roll(aa(np.minimum(wires_, hoop)), 7, 0), 6, 1)
t.paint(s_, sh * 0.4, BLK)
t.paint(s_, aa(np.minimum(wires_, hoop) - 0.8) * 0.7, BLK)
t.paint(s_, aa(hoop), C("gold", 2), cover=True), t.paint(s_, aa(wires_), C("gold", 4), cover=True)
# where the cable ends: a square header the wires start from, turned with the cable
hx, hy = rp[-1]
s_ = bwin([(hx, hy / A)], 24)
ux, uy = (rp[-1][0] - rp[-2][0]), (rp[-1][1] - rp[-2][1])
q = math.hypot(ux, uy)
ux, uy = ux / q, uy / q
al, la = (XM[s_] - hx) * ux + (YM[s_] - hy) * uy, -(XM[s_] - hx) * uy + (YM[s_] - hy) * ux
d = np.maximum(np.abs(al + 1) - 4.0, np.abs(la) - 14)
t.paint(s_, 0.55 * np.roll(np.roll(aa(d), 6, 0), 5, 1), BLK), t.paint(s_, aa(d - 0.8), BLK)
t.paint(s_, aa(d), rc("chip", 0.66 + 0.33 * lit_of(d) * E.smooth(1.6, 0, -d)), cover=True)
t.paint(s_, aa(np.abs(al + 1) - 0.8) * (np.mod(la, 3.0) < 1.5) * (np.abs(la) < 12), C("gold", 4))

# ==================================================================== 8. runs
free = t.cover_w() < 0.35
lab = t.lab
Wsl = (slice(0, H), slice(0, 320))
tc = np.array(RAMPS[1][1][4], float)                      # an unlit trace
tc2 = np.array(RAMPS[1][1][5], float)


def fr_cycle(cols, turn=1):
    return K.rotate(cols, turn)


busA = K.pulse(8, [tuple(tc2), (0, 84, 104), (40, 176, 200), (214, 252, 255)], width=0.62)
busB = K.pulse(8, [tuple(tc2), (112, 66, 14), (232, 158, 40), (255, 244, 180)], width=0.62)
busC = K.pulse(6, [tuple(tc2), (120, 24, 24), (238, 74, 54), (255, 206, 176)], width=0.66)
rA = t.run("busA", 8, fr_cycle(busA), ms=65)
rB = t.run("busB", 8, fr_cycle(busB), ms=110)
rC = t.run("busC", 6, fr_cycle(busC), ms=165)


def ripple_cols(n, stops, power=3.0):
    return [K.grad(stops, (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / n)) ** power) for k in range(n)]


RIP = [tuple(tc), (32, 84, 62), (78, 148, 102), (172, 224, 162)]
rR = t.run("ripple", 12, fr_cycle(ripple_cols(12, RIP)), ms=95)
START = dict(busA=(rA, 8, 5.0), busB=(rB, 8, 5.0), busC=(rC, 6, 6.0), ripple=(rR, 12, 9.0))


def put(ys, xs, idx, need=True):
    ok = free[ys, xs] & (lab[ys, xs] == 0) if need else np.ones(len(ys), bool)
    lab[ys[ok], xs[ok]] = np.broadcast_to(np.asarray(idx), ys.shape)[ok]


for ys, xs, s, run in TR:
    if run:
        i0, n, cell = START[run]
        put(ys, xs, i0 + (np.floor(s / cell).astype(int) % n))
# the vias a ripple passes light with it
for k, (x, y) in enumerate(VIAS):
    if k % 3 == 0 and free[y, x]:
        s = math.hypot(x - CPX, (y - CPY) * A)
        lab[y, x] = rR + int(s / 9.0) % 12

# the orbits: address and data buses, five lines a lane, their packets making a chevron
for i, o in enumerate(L["orbits"]):
    xc = (o[0] + o[2]) // 2
    for dx in (-6, -3, 0, 3, 6):
        ys = np.arange(o[1] + 4, o[3] - 2)
        s = (o[3] - ys) * A - abs(dx) * 1.5 + 300
        put(ys, np.full(len(ys), xc + dx), (rA if i == 0 else rB) + (np.floor(s / 5.0).astype(int) % 8))
    arc = E.foot_arc(L, i)
# the plunger lane, slow and red
chev = np.array([[c == "1" for c in r] for r in ("0001000", "0011100", "0110110", "1100011")])
for k, y in enumerate(range(pl[3] - 62, pl[1] + 20, -13)):
    v = lab[y:y + 4, 304:311]
    v[chev] = rC + k % 6
for y in range(pl[1] + 6, pl[1] + 24, 9):
    lab[y:y + 2, 306:308] = rC + y % 6
# the arch: lights both ways to the apex
for sgn in (-1, 1):
    a_, b_ = (CX - pfx0 - 6, b_l - 5.0) if sgn < 0 else (pl[2] - CX - 6, b_r - 5.0)
    yc = pfy0 + (b_l if sgn < 0 else b_r)
    for i in range(60):
        th = math.radians(4 + i * (4.2 if sgn < 0 else 3.8))
        if th > math.radians(87):
            break
        x, y = int(CX + sgn * a_ * math.cos(th)), int(yc - b_ * math.sin(th))
        if free[y:y + 2, x:x + 2].all():
            lab[y:y + 2, x:x + 2] = rB + i % 8
# inside the inlane guides, and down the apron's gold
for side in (0, 1):
    sg = 1 if side == 0 else -1
    pts = E.divider(L, side)
    i = 0
    for a, b in zip(pts[:-1], pts[1:]):
        ln = math.hypot(b[0] - a[0], (b[1] - a[1]) * A)
        for k in range(int(ln // 6) + 1):
            u = k * 6 / ln
            x, y = int(round(a[0] + (b[0] - a[0]) * u + sg * 5)), int(round(a[1] + (b[1] - a[1]) * u - 3))
            if free[y:y + 2, x:x + 2].all():
                lab[y:y + 2, x:x + 2] = rA + i % 8
                i += 1
u_ = np.where(xx < CX, xx - 1, 300 - xx)
m = fing & (ph == 1) & (v_ap > -10) & (v_ap < -5) & free
lab[m] = (rB + (u_ // 5) % 8)[m]

# ---- the die: windows that come and go, streets that pulse out from FETCH
wn = 8
wcol = [(255, 226, 140), (255, 190, 80), (150, 232, 246), (255, 240, 200), (255, 160, 60), (200, 240, 255),
        (255, 214, 120), (190, 170, 255)]
wfr = []
for f in range(24):
    fr = []
    for k in range(wn):
        b = 0.5 + 0.5 * math.sin(2 * math.pi * (f / 24 * (1 + k % 3) + k * 0.37))
        fr.append(K.lerp((26, 22, 52), wcol[k], 0.12 + 0.88 * b ** 1.4))
    wfr.append(fr)
rW = t.run("city", wn, wfr, ms=130)
ys, xs = np.nonzero(WINDOWS)
lab[ys, xs] = rW + rng.integers(0, wn, len(ys))
core = [K.grad([(30, 18, 34), (120, 62, 18), (240, 150, 40), (255, 248, 200)],
               (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / 8)) ** 2.2) for k in range(8)]
rK = t.run("core", 8, fr_cycle(core), ms=95)
q = np.hypot(XW - CPX, YW - CPY * A)
ys, xs = np.nonzero(STREET)
lab[ys, xs] = rK + (np.floor(q[ys, xs] / 5.0).astype(int) % 8)
plaza = STREET & (np.abs(xx - CPX + 0.5) < 11.6) & (np.abs(yy - CPY + 0.5) < 12.6)
spoke = np.mod(np.arctan2(YW - CPY * A, XW - CPX) / (2 * math.pi) * 28, 1.0) < 0.5    # the square round FETCH: rays, not a slab
lab[plaza & ~spoke] = 0
t.stamp(0, 0, plaza & ~spoke, C("gold", 0))
m = (q >= FETCH_R) & (q < 13.4)
lab[m] = (rK + (np.floor((np.arctan2(YW - CPY * A, XW - CPX) / (2 * math.pi) * 2 + (q - 9) / 9) * 8).astype(int) % 8))[m]
sl = bwin([CPU], 16)
t.stamp(0, 0, q < FETCH_R, BLK)
t.stamp(0, 0, (q < FETCH_R) & (q > FETCH_R - 1.4), C("gold", 1))
lab[q < FETCH_R] = 0

# ---- the fan: seven blades, eight shades a blade
fanc = [(12, 13, 18), (22, 24, 32), (40, 44, 56), (66, 72, 88), (100, 108, 126), (146, 154, 172), (92, 100, 118), (34, 38, 50)]
rF = t.run("fan", 8, fr_cycle(fanc), ms=50)
sl = bwin([FAN], FAN_R + 2, "w")
X, Y = XW[sl] - FAN[0], YW[sl] - FAN[1] * A
q = np.hypot(X, Y)
th = np.arctan2(Y, X)
f = 7 * th / (2 * math.pi) - 0.045 * q
m = (q > 8.2) & (q < FAN_R - 0.6)
t.label(sl, m, rF + (np.floor(f * 8).astype(int) % 8))
# the hub, and the wire guard over the blades: art on top of the run
hub = bwin([FAN], 12)
Xh, Yh = XM[hub] - FAN[0], YM[hub] - FAN[1] * A
qh = np.hypot(Xh, Yh)
t.paint(hub, aa(qh - 8.2), BLK), t.paint(hub, aa(qh - 7.4), rc("chip", 0.75 - 0.05 * (Xh + Yh)))
t.paint(hub, aa(qh - 5.2), C("beige", 4)), t.paint(hub, aa(np.abs(qh - 5.2) - 0.4), C("beige", 2))
P(FAN[0] - 2, FAN[1] - 2, FAN[0] + 3, FAN[1] - 1, C("red", 2)), P(FAN[0] - 2, FAN[1], FAN[0] + 2, FAN[1] + 1, C("beige", 2))
guard = np.zeros(q.shape, bool)
for r_ in (12.5, 18.5, 24.2):
    guard |= np.abs(q - r_) < 0.52
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    al = X * math.cos(a) + Y * math.sin(a)
    guard |= (np.abs(-X * math.sin(a) + Y * math.cos(a)) < 0.6) & (al > 7) & (al < 27)
lab[sl][guard] = 0
gm = np.zeros((H, 320), bool)
gm[sl] = guard
t.stamp(0, 0, gm, C("wall", 4))

# ---- the hard disk: three tracks of eight sectors, a colour each
def platter(a, b, f):
    """Bronze oxide with a sheen that turns, one lit sector a track where something is being read."""
    base = [(74, 44, 24), (92, 56, 28), (80, 50, 30)][int(a * 3 + 0.01)]
    sheen = max(0.0, math.cos(2 * math.pi * (b - f)) * math.cos(2 * math.pi * (b - f))) ** 3
    c = K.lerp(base, (214, 170, 120), 0.75 * sheen)
    tr = int(a * 3 + 0.01)
    hot = ((b * 8 - f * 8 - (0, 3, 6)[tr]) % 8)
    if hot < 1:
        c = K.lerp(c, (255, 224, 120) if tr != 1 else (120, 240, 255), 0.9)
    elif hot > 7:
        c = K.lerp(c, (255, 224, 120) if tr != 1 else (120, 240, 255), 0.4)
    return c


rP = t.run("platter", 24, K.grid_program(3, 8, 16, platter), ms=70)
sl = bwin([HDD], 20, "w")
X, Y = XW[sl] - HDD[0], YW[sl] - HDD[1] * A
q = np.hypot(X, Y)
b = np.floor((np.arctan2(Y, X) / (2 * math.pi)) * 8).astype(int) % 8
a = np.clip(np.floor((q - 5.0) / 3.95).astype(int), 0, 2)
m = (q >= 5.0) & (q < 17.0)
t.label(sl, m, rP + a * 8 + b)
s_ = bwin([HDD], 24)                                       # the hub, and the arm over the disk
qh = np.hypot(XM[s_] - HDD[0], YM[s_] - HDD[1] * A)
t.paint(s_, aa(qh - 5.0), rc("wall", 0.75 - 0.05 * (XM[s_] - HDD[0] + YM[s_] - HDD[1] * A))), t.paint(s_, aa(qh - 1.5), C("wall", 0))
arm_a, arm_b = (238, 285), (228, 273)
arm = np.minimum(E.sd_seg(XM[s_], YM[s_], T(arm_a), T(arm_b)) - 1.1, E.sd_circle(XM[s_], YM[s_], T(arm_a), 3.4))
armw = arm.reshape(arm.shape[0] // 2, 2, arm.shape[1] // 2, 2).mean((1, 3)) if arm.shape[0] % 2 == 0 else None
t.paint(s_, aa(arm - 1.0), BLK), t.paint(s_, aa(arm), rc("gold", 0.78 + 0.2 * lit_of(arm)))
ws = (slice(s_[0].start // 2, s_[0].stop // 2), slice(s_[1].start // 2, s_[1].stop // 2))
lab[ws][armw < 0.8] = 0

# ---- the speaker's cone
spc = [K.grad([(20, 18, 22), (52, 44, 44), (112, 92, 78), (214, 186, 144)], (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / 6)) ** 1.6)
       for k in range(6)]
rS = t.run("speaker", 6, fr_cycle(spc), ms=85)
sl = bwin([SPK], SPK_R, "w")
q = np.hypot(XW[sl] - SPK[0], YW[sl] - SPK[1] * A)
m = (q > 6.5) & (q < SPK_R - 3.8)
t.label(sl, m, rS + (np.floor(q / 1.6).astype(int) % 6))
s_ = bwin([SPK], 10)
X, Y = XM[s_] - SPK[0], YM[s_] - SPK[1] * A
qh = np.hypot(X, Y)
t.paint(s_, aa(qh - 6.5), BLK), t.paint(s_, aa(qh - 5.6), rc("chip", 0.62 - 0.07 * (X + Y)))
P(SPK[0] - 3, SPK[1] - 3, SPK[0] - 1, SPK[1] - 2, C("wall", 4))

# ---- the charge: three rings in each can, five more out across the board
def charge_idle(f, n=16):
    out = []
    for k in range(8):
        if k < 3:
            b = 0.5 + 0.5 * math.cos(2 * math.pi * (f / n - k / 5.0))
            out.append(K.grad([(80, 34, 10), (214, 110, 22), (255, 214, 110), (255, 246, 200)], 0.15 + 0.75 * b))
        else:
            b = max(0.0, math.cos(2 * math.pi * (f / n - k / 8.0))) ** 3
            out.append(K.lerp(tuple(tc), (120, 110, 48), 0.55 * b * (1 - (k - 3) / 7)))
    return out


rG = t.run("charge", 8, [charge_idle(f) for f in range(16)], ms=95)
qa = np.min([np.hypot(XW - b[0], YW - b[1] * A) for b in BUMP], 0)
m = (qa >= 8.0) & (qa < BR - 1.6)
lab[m] = (rG + 1 + (qa > 9.7))[m]
for b in BUMP:                                            # the scored vent on the can's top
    for k in range(-4, 5):
        lab[b[1] + int(round(k * 0.85)), b[0] + k] = rG
        lab[b[1] - int(round(k * 0.85)), b[0] + k] = rG
halft = ((xx + 2 * yy) % 4 == 0)
zone = (qa > BR + 1.5) & (qa < 47) & free & (yy > 66) & (yy < 141) & (xx > 76) & (xx < 226) & ~occ0
trace_px = np.zeros((H, 320), bool)
for ys, xs, s, run in TR:
    trace_px[ys, xs] = True
ring = np.clip(np.floor((qa - BR - 1.5) / 6.2).astype(int), 0, 4)
m = zone & ((halft & (lab == 0)) | (trace_px & (lab >= rR) & (lab < rR + 12)))
lab[m] = (rG + 3 + ring)[m]

# ---- slings' bolts, from the cans' run
for tri in L["slings"]:
    g = E.sling_star(tri)
    bx, by = int(round(g[0])) - 3, int(round(g[1] / A)) - 5
    bolt = np.array([[c == "1" for c in r] for r in ("0000110", "0001100", "0011000", "0111110", "0001100", "0011000",
                                                      "0110000", "0100000", "0000000")])
    v = lab[by + 1:by + 1 + bolt.shape[0], bx:bx + 7]
    inside_ = E.sd_poly(XW, YW, [T(p) for p in tri])[by + 1:by + 1 + bolt.shape[0], bx:bx + 7] < -2.6
    v[bolt & inside_] = rG + 1

# ---- the monitor's scan bar: in the dark glass round the dots
scan = [K.grad([(22, 11, 3), (54, 28, 6), (150, 84, 18)], (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / 6)) ** 2.4) for k in range(6)]
rN = t.run("scan", 6, fr_cycle(scan), ms=110)
for (dx, dy) in (D1, D2):
    g = E.sd_box(XW, YW, dx - 4 + 3.5, (dy - 3.5) * A + 3.5, dx + 132 - 3.5, (dy + 51.5) * A - 3.5) - 3.5
    m = (g < -0.4) & ~((xx >= dx) & (xx < dx + 128) & (yy >= dy) & (yy < dy + 48))
    by_ = np.tile(E.BAYER4, (H // 4, 80))
    lab[m] = (rN + np.floor((yy - dy) / 6.0 + by_ * 0.9).astype(int) % 6)[m]


# ---- lamps: lens, rim, bezel. One colour each
def lens(sl, d, idx, rim=1.2, bezel=1.1, glint=True):
    f_ = free[sl]
    gy, gx = np.gradient(d.astype(np.float32), A, 1.0)
    ul = (gx * 0.55 + gy * 0.83) < 0
    core_, r_, bz = d < 0, (d >= 0) & (d < rim), (d >= rim) & (d < rim + bezel)
    x, y = sl[1].start, sl[0].start
    lab[sl][(core_ | r_ | bz) & f_] = 0
    t.stamp(x, y, r_ & f_, BLK)
    t.stamp(x, y, bz & ul & f_, C("wall", 3)), t.stamp(x, y, bz & ~ul & f_, C("chip", 1))
    t.label(sl, core_ & f_, idx)


def lamp_circ(p, r, idx):
    sl = bwin([p], r + 5, "w")
    lens(sl, E.sd_circle(XW[sl], YW[sl], T(p), r), idx)


def lamp_box(p, hw, hh, idx, word=None, rad=1.5):
    sl = wwin(p[0] - hw - 4, p[1] - hh - 4, p[0] + hw + 4, p[1] + hh + 4)
    d = E.sd_box(XW[sl], YW[sl], p[0] - hw + rad, (p[1] - hh) * A + rad, p[0] + hw - rad, (p[1] + hh) * A - rad) - rad
    lens(sl, d, idx)
    if word:
        m_ = E.text_mask(word)
        x, y = int(round(p[0] - m_.shape[1] / 2.0)), int(round(p[1] - 2.5))
        t.stamp(x, y, m_, BLK)
        lab[y:y + 5, x:x + m_.shape[1]][m_] = 0


def lamp_arrow(p, u, ln, wd, idx):
    c = T(p)
    un = math.hypot(*u)
    ux, uy = u[0] / un, u[1] / un
    pts = [(c[0] + ux * ln / 2, c[1] + uy * ln / 2),
           (c[0] - ux * ln / 2 - uy * wd / 2, c[1] - uy * ln / 2 + ux * wd / 2),
           (c[0] - ux * ln / 6, c[1] - uy * ln / 6),
           (c[0] - ux * ln / 2 + uy * wd / 2, c[1] - uy * ln / 2 - ux * wd / 2)]
    sl = bwin([p], max(ln, wd) / 2 + 4, "w")
    lens(sl, E.sd_poly(XW[sl], YW[sl], pts), idx)


CY, GR, RD, AM, WH, YE = (120, 236, 255), (110, 255, 150), (255, 78, 60), (255, 178, 44), (244, 246, 255), (255, 232, 120)
BL, VI = (110, 160, 255), (196, 150, 255)
# the five cards on offer: one lit steadily, moving slowly
ls_ = [BL, RD, GR, AM, WH]
pat = [[1.0 if k == f // 6 else 0.10 for k in range(5)] for f in range(30)]
rLn = t.lamprun("cards", 5, ls_, pattern=pat, ms=160)
for i, w in enumerate(("VIDEO", "SOUND", "MEM", "DISK", "TURBO")):
    x = CARDS[i] + 14
    lamp_box((x, 42), 4.5, 7, rLn + i, rad=2)
    P(x - 10, 60, x + 10, 67, C("mask", 1))
    text(x + 0.5, 61, w, C("silk", 2), centre=True)
# the memory bank: nine chips, a pose each
rD = t.run("memory", 10, [[(tuple(255 * v for v in (0.97, 0.88, 0.62)) if k < 8 else RD) if (k <= 8 and (f % 12 >= k or f % 12 < 0 or k == 8 and f % 12 > 8))
                                   else ((64, 60, 50) if k < 9 else (30, 20, 8)) for k in range(10)] for f in range(12)], ms=210, kind="pose")
for i, ch in enumerate("MEMORYOKP"):
    x, y = DROPX - 4, DROPY + 11 * i
    lab[y:y + 9, x:x + 8] = rD + i
    m_ = E.text_mask(ch, F5)
    lab[y + 1:y + 8, x + 2:x + 2 + m_.shape[1]][m_[:, :6]] = rD + 9
# F1 to F10: the bonus ladder
pat = [[1.0 if k <= (f // 2) % 13 else 0.0 for k in range(10)] for f in range(26)]
rFk = t.lamprun("fkeys", 10, AM, off=(196, 176, 142), pattern=pat, ms=170)
m = FK > 0
lab[m] = (rFk + FK - 1)[m]
for side, row, k, x0, x1, v0, v1 in KEYS:
    if row:
        continue
    s = "F%d" % (1 + k + 5 * side)
    xm = (x0 + x1) // 2
    m_ = E.text_mask(s)
    x, y = xm - m_.shape[1] // 2, int(round(float(edge_y(xm)))) + v0 + 2
    t.stamp(x, y, m_, C("beige", 0))
    lab[y:y + 5, x:x + m_.shape[1]][m_] = 0
# PRESS ANY KEY
rAny = t.lamprun("anykey", 1, YE, off=(120, 98, 52), pattern=[[0.5 + 0.5 * math.cos(2 * math.pi * f / 12)] for f in range(12)], ms=90)
P(130, 618, 170, 638, C("beige", 0)), P(130, 618, 169, 637, C("beige", 2)), P(131, 618, 169, 619, C("beige", 4))
lab[620:635, 132:168] = rAny
t.stamp(132, 620, np.pad(np.ones((1, 34), bool), ((0, 14), (0, 2))), C("beige", 6))
lab[620, 132:166] = 0
for s, y in (("PRESS", 622), ("ANY KEY", 628)):
    m_ = E.text_mask(s)
    x = 150 - m_.shape[1] // 2
    t.stamp(x, y, m_, C("beige", 0))
    lab[y:y + 5, x:x + m_.shape[1]][m_] = 0
# the five jobs
jobs = [("COMP", CY), ("CALC", GR), ("PARITY", RD), ("SAVER", VI), ("LOWMEM", AM)]
pat = [[0.55 + 0.45 * math.cos(2 * math.pi * (f / 20 - k / 5)) if k in (0, 2, 3) else 0.12 + 0.12 * math.cos(2 * math.pi * f / 20) for k in range(5)] for f in range(20)]
rJ = t.lamprun("jobs", 5, [j[1] for j in jobs], pattern=pat, ms=90)
for i, (w, c) in enumerate(jobs):
    x = 88 + 26 * i
    sl = bwin([(x, 377)], 11, "w")
    ax_, ay_ = np.abs(XW[sl] - x - 0.5), np.abs(YW[sl] - 377 * A)
    lens(sl, np.maximum(ax_ * 0.866 + ay_ * 0.5, ay_) - 5.4, rJ + i)
    text(x + 1, 387, w, C("silk", 2), centre=True)
# shots: both orbits, the cable, the drive, FETCH
pat = [[0.15 + 0.85 * max(0.0, math.cos(2 * math.pi * (f / 15 - k / 5))) for k in range(5)] for f in range(15)]
rAr = t.lamprun("arrows", 5, [CY, AM, WH, RD, YE], pattern=pat, ms=100)
for i in (0, 1):
    mp, md = E.orbit_mouth(L, i)
    lamp_arrow(mp, md, 13, 12, rAr + i)
lamp_arrow((250, 410), (0.10, -1), 13, 12, rAr + 2)
lamp_arrow((224, 361), (0, -1), 12, 12, rAr + 3)
lamp_box((CPX, py1 - 5), 13, 3.5, rAr + 4, word="FETCH", rad=1.0)
# DIP switches: two poses of a white slider
dp = [[1, 0, 0, 1], [1, 0, 0, 1], [1, 0, 1, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 1, 0, 1]]
rDp = t.run("dips", 4, [[(246, 244, 236) if v else (16, 14, 18) for v in p] for p in dp], ms=520, kind="pose")
for x, y, k in SW_NUB:
    lab[y:y + 4, x:x + 4] = rDp + 2 * k
    lab[y:y + 4, x + 4:x + 8] = rDp + 2 * k + 1
# the drive's lamp, three locks, the turbo button, the disk light
pat = []
for f in range(24):
    pat.append([1.0 if f % 6 < 3 else 0.25, 1.0, 0.5 + 0.5 * math.cos(2 * math.pi * f / 12), 0.0,
                0.55 + 0.45 * math.cos(2 * math.pi * f / 24), 1.0 if (f * 7) % 11 < 5 else 0.1])
rDr = t.lamprun("drive", 6, [RD, GR, GR, GR, AM, RD], pattern=pat, ms=120)
P(233, 322, 238, 325, BLK)
lab[322:325, 233:238] = rDr
for i in range(3):
    lamp_circ((214 + 10 * i, 349), 2.6, rDr + 1 + i)
lab[544:551, 132:168] = rDr + 4
m_ = E.text_mask("TURBO")
t.stamp(150 - 9, 545, m_, C("amber", 0))
lab[545:550, 141:141 + m_.shape[1]][m_] = 0
P(132, 544, 168, 545, C("beige", 6)), lab.__setitem__((slice(544, 545), slice(132, 168)), 0)
lab[546:549, 115:121] = rDr + 5
lab[546:549, 176:181] = rDr + 1
lab[234:235, 207:211] = rDr + 1
# inlanes, outlanes, kickback
pat = [[1.0, 0.15, 0.3 + 0.3 * math.cos(2 * math.pi * f / 16), 0.5 + 0.5 * math.cos(2 * math.pi * f / 16)] if f < 8 else
       [0.15, 1.0, 0.3 + 0.3 * math.cos(2 * math.pi * f / 16), 0.5 + 0.5 * math.cos(2 * math.pi * f / 16)] for f in range(16)]
rLa = t.lamprun("lanes", 4, [CY, CY, RD, GR], pattern=pat, ms=110)
free = t.cover_w() < 0.35
lamp_circ((41, 536), 4.4, rLa), lamp_circ((259, 536), 4.4, rLa + 1)
lamp_circ((18, 540), 4.2, rLa + 2), lamp_circ((282, 540), 4.2, rLa + 2)
lamp_box((18, 556), 5, 5, rLa + 3, rad=2)
# the ribbon's data
ribc = [K.grad([(100, 108, 126), (70, 170, 200), (190, 246, 255)], max(0.0, 1 - (5 - k) / 3.0)) for k in range(6)]
rRb = t.run("ribbon", 6, fr_cycle(ribc), ms=75)
s_ = wwin(20, 130, 292, 412)
latw, sw, segw, _tot, nearw = ribbon_coords(XW[s_], YW[s_], rp)
st = np.floor((latw + RW) / 2.4).astype(int)
m = (np.abs(latw) < RW - 1.6) & (latw < RW - 4) & (sw > 6) & (sw < stot - 6) & (nearw < 30) & (st % 3 == 1) & (np.mod(latw + RW, 2.4) < 1.3)
t.label(s_, m, rRb + (np.floor(sw / 7.0 + st * 1.7).astype(int) % 6))
# beads down the return wires
s_ = bwin(WIRE, 8, "w")
dw2, sw2 = E.pline_st(XW[s_], YW[s_], fp)
m = (dw2 < 1.2) & (np.mod(sw2, 7.0) < 2.8) & (sw2 > 10) & (sw2 < tot - 6)
t.label(s_, m, rRb + (np.floor(sw2 / 7.0).astype(int) % 6))

# ---- memory marks up the left orbit: a line is a kilobyte
for k in range(64, 640, 64):
    y = 640 - k
    if 150 < y < 385:
        P(8, y, 14, y + 1, C("silk", 2)), lab.__setitem__((slice(y, y + 1), slice(8, 28)), 0)
        w = "%dK" % k
        P(9, y + 2, 27, y + 9, C("mask", 0)), lab.__setitem__((slice(y + 2, y + 9), slice(9, 27)), 0)
        text(18, y + 3, w, C("silk", 1), centre=True)

# -------------------------------------------------------------------- flippers
for piv, tip in L["flippers"]:
    K.sprite_flipper(t, piv, tip)

# ================================================================= 9. the displays
def post_frames():
    out = []
    for f, k in enumerate((64, 192, 320, 448, 576, 640, 640, 640)):
        d = K.dots()
        K.dot_text(d, 2, 1, "OS8088 BIOS", 9)
        d[8, 2:62] = 3
        K.dot_text(d, 2, 11, "%03dK" % k, 15, font=dict(F5))
        if f < 5:
            K.dot_text(d, 33, 13, "TESTING"[:3 + f], 7)
        elif f % 2:
            K.dot_text(d, 36, 11, "OK", 15, font=dict(F5))
        else:
            K.dot_text(d, 36, 11, "OK", 8, font=dict(F5))
        n = int(60 * k / 640)
        for x in range(60):
            d[20:23, 2 + x] = (15 if x > n - 4 else 9 if x % 6 else 5) if x < n else 2
        out.append(d)
    return out


def disk_frames():
    out = []
    for f in range(4):
        d = K.dots()
        y0 = (6, 4, 2, 2)[f]
        d[y0:y0 + 17, 3:20] = 7                              # a 5.25 disk going in
        d[y0, 3:20] = 11
        d[y0:y0 + 17, 3] = 11
        yy_, xx_ = np.mgrid[0:24, 0:64]
        q = np.hypot(xx_ - 11, yy_ - y0 - 8)
        d[(q < 5.3)] = 2
        d[(q < 4.2)] = 12
        d[(q < 2.3)] = 0
        d[y0 + 14:y0 + 17, 10:13] = 0
        d[y0 + 1:y0 + 3, 5:14] = 14
        d[21:23, 0:24] = 10
        d[22, 2:22] = 0
        K.dot_text(d, 27, 3, "INSERT", 12), K.dot_text(d, 27, 10, "DISK", 12)
        K.dot_text(d, 27, 17, "3 OF 3", 15 if f % 2 else 8)
        out.append(d)
    return out


def score_frames():
    out = []
    for f in range(8):
        d = K.dots()
        parts = [E.text_mask(c, F5) for c in "8,088,640"]
        x = (64 - sum(p.shape[1] + 1 for p in parts) + 1) // 2
        for p in parts:
            d[1:8, x:x + p.shape[1]][p] = 15
            x += p.shape[1] + 1
        d[10, 2:62] = 4
        if f % 4 < 3:
            K.dot_text(d, 2, 12, "BALL 2", 11), K.dot_text(d, 39, 12, "4.77M", 11)
        else:
            K.dot_text(d, 2, 12, "BALL 2", 11), K.dot_text(d, 39, 12, "TURBO", 15)
        for x in range(15):                                   # five upgrade tracks, three steps each
            i, j = divmod(x, 3)
            on = j < (2, 1, 3, 1, 0)[i]
            blink = i == 1 and j == 1 and f % 2
            d[19:22, 3 + i * 12 + j * 3:5 + i * 12 + j * 3] = 14 if on or blink else 3
        out.append(d)
    return out


t.display(D1[0], D1[1], post_frames() + disk_frames(), ms=420)
t.display(D2[0], D2[1], score_frames(), ms=420)

# ================================================================= 10. scenes and events
def dim(c, f, tint=(1, 1, 1)):
    return tuple(c[k] * f * tint[k] for k in range(3))


def scaled(name, f=1.0, tint=(1, 1, 1), ms=None):
    r = t.runs[name]
    return ([[dim(c, f, tint) for c in fr] for fr in r["frames"]], ms or r["ms"])


CGA = [(0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)]
EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
       (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85),
       (255, 255, 255)]
MONO = [K.grad([(0, 4, 1), (4, 46, 14), (18, 124, 38), (70, 220, 90), (190, 255, 180)], k / 11.0) for k in range(12)]

LAMPS = ("cards", "jobs", "arrows", "drive", "lanes", "anykey")


def solid(name, fn, n, ms):
    """n frames for a run, colour fn(k 0..1, f 0..1)."""
    m = t.runs[name]["n"]
    return ([[fn(k / m, f / n) for k in range(m)] for f in range(n)], ms)


t.scene("vga", "VGA: 256 colours", "The machine as built up: every shot has bought something.")

# POWER ON: the art goes to moonlight, everything is unlit but the screens and the key, and one
# clock edge at a time goes out from the processor
def moon(c):
    l_ = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11
    return K.lerp((0, 0, 0), K.lerp(c, (l_ * 0.62, l_ * 0.86, l_ * 1.10), 0.72), 0.34)


ART = [c for _n, cs in RAMPS for c in cs]
coldtr = moon(tc)


def cold_ripple(n, lo, stops, span, frames=30):
    out = []
    for f in range(frames):
        fr = []
        for k in range(n):
            d = (f * 0.5 - k) % n if f * 0.5 < n + 3 else 99
            fr.append(K.grad([lo] + stops, max(0.0, 1 - min(d, 99) / span)))
        out.append(fr)
    return out


cold = {"ripple": (cold_ripple(12, coldtr, [(14, 60, 64), (90, 190, 180), (226, 255, 250)], 3.4), 90),
        "core": (cold_ripple(8, (8, 7, 14), [(60, 34, 20), (220, 150, 60), (255, 246, 210)], 3.0), 90)}
for n_ in ("busA", "busB", "busC"):
    cold[n_] = ([[moon(tc2)] * t.runs[n_]["n"]], 500)
cold["ribbon"] = ([[moon((100, 108, 126))] * 6], 500)
cold["city"] = ([[K.lerp((8, 8, 16), wcol[k], 0.75 if (f + k * 3) % 8 == 0 else 0.03) for k in range(8)] for f in range(8)], 340)
cold["fan"] = (fr_cycle([moon(c) for c in fanc]), 150)
cold["platter"] = ([[dim(c, 0.34, (0.7, 0.85, 1.1)) for c in fr] for fr in t.runs["platter"]["frames"]], 170)
cold["speaker"] = ([[moon(spc[k]) for k in range(6)]], 500)
cold["charge"] = ([[K.lerp((26, 16, 12) if k < 3 else moon(tc), (150, 84, 30), 0.35 * b if k < 3 else 0) for k in range(8)]
                   for b in (0, .3, .7, 1, .7, .3)], 260)
cold["scan"] = (t.runs["scan"]["frames"], 240)
cold["memory"] = ([[((90, 104, 100) if k < 9 and f % 14 > k else (16, 24, 26)) if k < 9 else (4, 6, 8) for k in range(10)]
                   for f in range(14)], 260)
cold["fkeys"] = ([[moon((196, 176, 142))] * 10], 500)
cold["dips"] = ([[moon((246, 244, 236)) if v else (4, 4, 6) for v in dp[0]]], 500)
for n_ in ("cards", "jobs", "arrows", "lanes", "drive"):
    lo_ = [min(fr[k] for fr in t.runs[n_]["frames"]) for k in range(t.runs[n_]["n"])]
    cold[n_] = ([[dim(c, 0.45) for c in lo_]], 500)
cold["drive"] = ([[(255, 78, 60) if k in (0, 5) and f == 1 else (14, 10, 12) for k in range(6)] for f in range(4)], 300)
t.scene("post", "POST: power on, 1981", "Cold start. The board is dark; the clock's first edges go out along the traces.",
        runs=cold, art=[moon(c) for c in ART])
t.scene("mono", "MONO: green phosphor", "Where a game begins. The whole table in twelve greens.", remap=("lum", MONO))


# On the two colour cards the art's 64 are chosen by hand, as an artist with that card would, and
# everything that moves goes to the nearest colour the card has.
def authored(card, table):
    return [card[k] for n_, cs in RAMPS for k in table[n_]]


def recolour(name, stops_lo, f_=None):
    """A run whose dark end is lifted to a colour the card has, so that an unlit trace still shows."""
    r = t.runs[name]
    lo = np.array(stops_lo, float)
    out = []
    for fr in r["frames"]:
        l_ = [(c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11) for c in fr]
        out.append([tuple(lo) if l < 62 else c for c, l in zip(fr, l_)])
    return out, r["ms"]


t.scene("cga", "CGA: four colours", "The first video card: black, cyan, magenta and white, and nothing else.",
        remap=("nearest", CGA), art=authored(CGA, {
            "black": [0], "mask": [0, 0, 0, 0, 0, 0, 1, 1], "chip": [0, 0, 0, 1], "wall": [0, 0, 1, 1, 1, 3, 3],
            "beige": [0, 0, 2, 2, 3, 3, 3], "gold": [0, 0, 2, 2, 3, 3], "plum": [0, 0, 2, 2, 3, 3], "red": [0, 0, 2, 2],
            "cyan": [0, 0, 1, 1], "amber": [0, 2, 2, 3], "blue": [0, 0, 1, 1], "silk": [0, 1, 3], "moss": [0, 0, 0],
            "violet": [0, 2, 2]}),
        runs={"fkeys": ([[(255, 85, 255) if c[2] < 90 else (255, 255, 255) for c in fr] for fr in t.runs["fkeys"]["frames"]], 170)})
t.scene("ega", "EGA: sixteen colours", "The second card: the sixteen fixed colours.",
        remap=("nearest", EGA), art=authored(EGA, {
            "black": [0], "mask": [0, 0, 0, 0, 2, 2, 2, 10], "chip": [0, 0, 8, 8], "wall": [0, 8, 8, 7, 7, 15, 15],
            "beige": [0, 6, 6, 7, 7, 15, 15], "gold": [0, 6, 6, 14, 14, 15], "plum": [0, 0, 5, 5, 13, 15], "red": [0, 4, 4, 12],
            "cyan": [0, 3, 3, 11], "amber": [0, 6, 12, 14], "blue": [0, 1, 9, 9], "silk": [2, 7, 15], "moss": [0, 0, 6],
            "violet": [1, 1, 9]}),
        runs={"ripple": ([[(0, 170, 0) if c[1] < 100 else (85, 255, 85) if c[1] < 190 else (255, 255, 255) for c in fr]
                          for fr in t.runs["ripple"]["frames"]], 95), "busA": recolour("busA", (0, 0, 170)),
              "busB": recolour("busB", (170, 85, 0)), "busC": recolour("busC", (170, 0, 0)),
              "charge": ([[c if k < 3 or c[0] > 60 else (85, 85, 85) for k, c in enumerate(fr)]
                          for fr in t.runs["charge"]["frames"]], 95)})

# TURBO: twice the clock, and the processor runs hot
hotart = {"plum": [(34, 8, 10), (66, 14, 12), (112, 28, 16), (164, 54, 22), (214, 98, 38), (255, 176, 96)],
          "violet": [(70, 14, 20), (148, 40, 24), (236, 112, 44)]}
fast = {}
for n_, r in t.runs.items():
    if n_ not in ("memory", "dips", "cards", "fkeys"):
        fast[n_] = (r["frames"], max(25, r["ms"] // 2))
fast["ripple"] = (fr_cycle(ripple_cols(12, [tuple(tc), (92, 60, 20), (226, 112, 26), (255, 226, 130)], 2.2)), 47)
fast["core"] = (fr_cycle([K.grad([(70, 12, 6), (190, 48, 10), (255, 150, 40), (255, 255, 230)],
                                 (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / 8)) ** 1.4) for k in range(8)]), 47)
fast["city"] = ([[K.lerp((120, 24, 8), (255, 240, 170), 0.5 + 0.5 * math.sin(2 * math.pi * (f / 24 * (1 + k % 3) + k * 0.37)))
                  for k in range(8)] for f in range(24)], 60)
fast["drive"] = ([[c if k != 4 else (255, 214, 90) for k, c in enumerate(fr)] for fr in t.runs["drive"]["frames"]], 60)
t.scene("turbo", "TURBO: 10 MHz", "The button is in: the ball and the scoring run twice as fast, and the processor glows.",
        runs=fast, art=[c for n_, cs in RAMPS for c in hotart.get(n_, cs)])

# ---- one-shots
def bump_(x, w):
    return max(0.0, 1 - abs(x) / w)


def hit_charge(k, f):
    head = f * 1.9 - 0.12
    b = bump_(k - head, 0.24)
    lo = (90, 38, 10) if k < 0.37 else tuple(tc)
    c = K.lerp(lo, (255, 176, 52) if k > 0.3 else (255, 250, 226), b)
    return K.lerp(c, (255, 255, 246), max(0.0, 1 - f * 6) if k < 0.37 else 0.0)


def after(name, colour, start=0.35, f_=None):
    """The base program at its first frame, with a pulse that travels up the run's indices."""
    b0 = t.runs[name]["frames"][0]
    m_ = len(b0)
    return lambda k, f: K.lerp(b0[int(k * m_ + 0.5)], colour, bump_((f - start) * 1.9 - (1 - k if name == "ripple" else k), 0.30))


t.event("hit", "Bumper hit", {
    "charge": solid("charge", hit_charge, 26, 34),
    "busA": solid("busA", after("busA", (255, 255, 255), 0.25), 26, 34),
    "busB": solid("busB", after("busB", (255, 255, 255), 0.30), 26, 34),
    "cards": solid("cards", lambda k, f: K.lerp(t.runs["cards"]["frames"][0][int(k * 5 + 0.5)], (255, 240, 190), bump_(f * 1.5 - k * 0.8 - 0.1, 0.22)), 26, 34),
}, "A ring of charge out of the struck can, across the copper, and away down the buses.")


def alarm(name):
    b0 = t.runs[name]["frames"][0]
    m_ = len(b0)

    def fn(k, f):
        p = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * f)          # three swells, no strobe
        c = b0[int(k * m_ + 0.5)]
        l_ = (c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11) / 255
        red = K.grad([(34, 4, 6), (170, 16, 18), (255, 70, 50), (255, 190, 160)], 0.30 + 0.45 * p + 0.25 * l_)
        env = min(1.0, f * 8, (1 - f) * 6)
        if name == "memory" and k > 0.85:
            return c                                       # the letters stay dark on their faces
        return K.lerp(c, red, env * (0.35 + 0.65 * p))
    return solid(name, fn, 48, 42)


t.event("parity", "Parity error", {n_: alarm(n_) for n_ in ("ripple", "busA", "busB", "cards", "jobs", "arrows", "lanes",
                                                            "memory", "charge", "city", "drive")},
        "One bad chip: red through every lamp and trace, three times.")


def sweep(name, off, w=0.34):
    b0 = t.runs[name]["frames"][0]
    m_ = len(b0)

    def fn(k, f):
        x = f * 3.1 - off * 1.75 - 0.55 * k
        if name == "memory" and k > 0.85:
            return b0[9]
        c = K.lerp(b0[int(k * m_ + 0.5)], (255, 214, 110), bump_(x - 0.10, w))
        return K.lerp(c, (255, 255, 255), bump_(x, w * 0.6))
    return solid(name, fn, 60, 36)


t.event("upgrade", "A card is fitted", {n_: sweep(n_, o) for n_, o in (
    ("cards", 0.05), ("charge", 0.25), ("scan", 0.30), ("city", 0.35), ("core", 0.38), ("ripple", 0.45), ("memory", 0.50),
    ("platter", 0.50), ("busA", 0.55), ("busB", 0.58), ("jobs", 0.70), ("speaker", 0.75), ("arrows", 0.80), ("drive", 0.95),
    ("lanes", 1.00), ("fkeys", 1.10), ("anykey", 1.30))}, "Light runs down the table from the slots to the keyboard.")

# ---- the demonstration ball
t.ball([
    (307, 588, 0), (307, 588, 0.5), (307, 300, 0.95), (307, 70, 1.3), (300, 44, 1.38), (276, 26, 1.48), (240, 16, 1.62),
    (205, 15, 1.80), (184, 22, 1.98), (178, 34, 2.14), (178, 58, 2.42), (176, 71, 2.55),          # the DISK lane
    (152, 82, 2.72), (127, 84, 2.88), (140, 94, 3.0), (152, 104, 3.10), (184, 108, 3.30), (212, 120, 3.50), (240, 129, 3.72),
    (262, 135, 3.92), (278, 139, 4.08), (283, 150, 4.2), (282, 260, 4.72), (282, 390, 5.12), (276, 420, 5.22), (258, 450, 5.36),
    (206, 508, 5.70), (150, 564, 6.12), (126, 587, 6.38), (112, 581, 6.60), (124, 588, 6.95),    # the orbit, then the flipper
    (176, 508, 7.14), (236, 418, 7.38), (256, 385, 7.48), (256, 260, 7.80), (256, 172, 8.08), (233, 152, 8.18),
    (150, 151, 8.45), (64, 151, 8.80), (49, 164, 8.92), (49, 190, 9.08), (31, 206, 9.25), (30, 330, 9.75), (30, 470, 10.15),
    (40, 505, 10.28), (41, 548, 10.45), (68, 565, 10.72), (98, 577, 11.0),                       # the cable and home
    (120, 440, 11.28), (138, 312, 11.62), (140, 307, 11.72), (140, 307, 12.8),                   # FETCH
    (152, 350, 13.05), (176, 430, 13.45), (196, 520, 13.85), (198, 574, 14.08), (182, 586, 14.22),
    (110, 520, 14.40), (62, 474, 14.55), (42, 450, 14.63), (24, 420, 14.72), (18, 388, 14.80), (18, 240, 15.18), (18, 120, 15.5),
    (19, 60, 15.68), (38, 33, 15.80), (80, 17, 15.95), (140, 13, 16.15), (200, 15, 16.35), (250, 27, 16.55), (280, 60, 16.75),
    (282, 145, 17.05), (282, 390, 17.75), (276, 420, 17.85), (258, 450, 17.98), (220, 500, 18.25), (178, 566, 18.62),
    (152, 604, 18.85), (150, 640, 19.05)])
t.view("TOP", 0), t.view("CHIP", 160), t.view("BOARD", 300), t.view("KEYS", 440)

if __name__ == "__main__":
    idx = t.save(os.path.join(HERE, "out"))
