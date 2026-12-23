#!/usr/bin/env python3
"""640K, pass two - concept art for the retro table (a PLANNING file; the kit is rckit.py).

    python3 docs/plans/floppy-flipper/retro/k640b.py           # out/k640b.json, out/k640b.png

A square-cornered computer case seen from above with its lid off. What the ball meets is
layouts.json's (K.layout("k640"), made by play/tables.js) and is not this file's to move: every
wall below is drawn from that data, and nothing else is drawn as a solid thing. World units: x in
pixels (320), y in lines (600), a line 1.2 pixels tall.

The runs the GAME writes, 98 colours: chips bug launch load want cards op disks switch turbo heat
anykey door speaker. The rest, 62, run by themselves: busA busB ripple core city fan wind ribbon
charge.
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
H = 600
G = K.layout("k640")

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
    ("navy",   [(8, 15, 28), (11, 23, 42), (17, 36, 62)]),
    ("violet", [(38, 28, 84), (74, 56, 144), (128, 108, 206)]),
]

# ------------------------------------------------------------------ positions
SLOTS = [24, 56, 88, 120, 152]
SLOT_NAMES = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"]
CARDX = [40, 72, 104, 136, 168]
D1, D2 = [tuple(p) for p in G["displays"]]                 # (176,54) the monitor, (96,412) the panel
BUMP = [(c["x"], c["y"]) for c in G["circles"] if c["id"] == "cap"]
BR = 12.0
SPK, SPK_R = (48, 350), 17.0
FAN, FAN_R = (312, 140), 27.0
CPU = (241, 300)
CPX, CPY = CPU
BUG = [tuple(p) for p in G["movers"][0]["pts"]]
LAUNCH, LOAD = G["paths"]["launch"], G["paths"]["load"]
KBY = 574                                                 # the keyboard's upper edge
WALLS = G["walls"]
PORT = [(314, 446), (306, 480), (287, 507), (257, 527), (222, 541), (222, KBY), (320, KBY), (320, 446)]   # the case's front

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


t = Board("k640b", H, RAMPS, led=[(18, 9, 2), (255, 186, 44)])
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


# ==================================================================== 1. the board
yy, xx = np.mgrid[0:H, 0:320]
occ = np.zeros((H, 320), bool)                             # what traces keep out of


def keep(x0, y0, x1, y1, m=0):
    occ[max(0, int(y0 - m)):int(y1 + m), max(0, int(x0 - m)):int(x1 + m)] = True


def keepc(p, r):
    occ[np.hypot(XW - p[0], YW - p[1] * A) < r] = True


def seg_w(a, b):
    return E.sd_seg(XW, YW, T(a), T(b))


base = np.zeros((H, 320, 3), np.float32) + C("mask", 2)
# copper pours: big chamfered areas of plane under the mask, one step apart, each with its clearance
for _ in range(240):
    w, h = int(rng.integers(18, 74)), int(rng.integers(12, 60))
    x, y = int(rng.integers(-10, 310)), int(rng.integers(-10, H))
    qy, qx = np.mgrid[y:y + h, x:x + w]
    ch = int(rng.integers(3, 10))
    m = ((qx - x) + (qy - y) >= ch) & ((x + w - 1 - qx) + (y + h - 1 - qy) >= ch)
    inn = m & (qx > x) & (qy > y) & (qx < x + w - 1) & (qy < y + h - 1) & \
        ((qx - x) + (qy - y) > ch) & ((x + w - 1 - qx) + (y + h - 1 - qy) > ch)
    ok = (qy >= 0) & (qy < H) & (qx >= 0) & (qx < 320)
    base[qy[m & ok], qx[m & ok]] = C("mask", 1)
    base[qy[inn & ok], qx[inn & ok]] = C("mask", int(rng.choice([2, 3, 2, 3, 1])))
    if rng.random() < 0.16:                               # a hatched ground plane
        hm = inn & ok & (((qx + qy) % 4 == 0) | ((qx - qy) % 4 == 0))
        base[qy[hm], qx[hm]] = C("mask", 3)

# the memory's own board: blue, under the roof and as far down as its last bank
MEMP = [(10, 197), (108, 226), (102, 235), (154, 262), (154, 322), (10, 322)]
mem = E.sd_poly(XW, YW, [T(p) for p in MEMP])
base[mem < 0] = C("navy", 1)
for x in range(10, 154, 24):                              # its ground plane, in tiles
    for y in range(206, 322, 17):
        m = (xx > x) & (xx < x + 23) & (yy > y) & (yy < y + 16) & (mem < -2)
        base[m & ((x // 24 + y // 17) % 2 == 0)] = C("navy", 0)
base[(np.abs(mem) < 0.7)] = C("navy", 2)
base[(yy >= 319) & (yy < 326) & (xx >= 14) & (xx < 152)] = C("navy", 0)
m = (yy >= 320) & (yy < 326) & (xx >= 14) & (xx < 152)     # and its gold fingers, plugged into the board
base[m & (xx % 4 < 3)] = C("gold", 1)
base[m & (xx % 4 == 0)] = C("gold", 2)

# calm ground for the bug: one colour, so that a pose that is off is not there at all
CALM = np.zeros((H, 320), bool)
for x, y in BUG:
    CALM |= E.sd_box(XW, YW, x - 7, (y - 6) * A, x + 7, (y + 6) * A) < 2.5
CALM |= (yy >= 364) & (yy < 409) & (xx > 80) & (xx < 220)
base[CALM] = C("mask", 2)
POSE = np.zeros((H, 320), bool)
for x, y in BUG:
    POSE |= (np.abs(xx - x) < 9) & (np.abs(yy - y) < 8)
base[CALM & ~POSE & (xx % 5 == 2) & (yy % 4 == 1)] = C("mask", 4)   # a wiring area: bare holes, waiting for someone's idea
t.rgb[:] = E.up(base)

for w in WALLS:
    if not (w["id"] or "").startswith("chip"):
        occ |= seg_w(w["a"], w["b"]) < w["r"] + 2.6
for x in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11):
    occ[:, x] = True
occ[:, 308:] = True
occ[E.sd_poly(XW, YW, [T(p) for p in PORT]) < 4] = True
keep(0, 0, 320, 45)                                        # the bus
keep(10, 40, 172, 131)                                     # the cage
keep(170, 45, 312, 111)                                    # the monitor
occ[E.sd_poly(XW, YW, [T(p) for p in ((314, 108), (284, 124), (277, 142), (284, 160), (314, 172))]) < 1] = True
for b in BUMP:
    keepc(b, BR + 3)
occ[np.abs(mem) < 2.5] = True
keep(10, 267, 154, 330)                                    # its chips and its gold
keep(18, 210, 74, 240)                                    # its name
keep(196, 246, 286, 353), keep(200, 353, 282, 396)                                   # the processor
keep(282, 252, 296, 346)                                   # its thermometer
keepc(SPK, SPK_R + 4)
keep(10, 374, 78, 429)                                     # the drive and its lamps
occ |= CALM
keep(86, 404, 234, 474)                                    # the front panel
keep(58, 466, 100, 520)
keep(10, 494, 40, 540)                                     # the switch
for q_ in (((62, 470), (62, 504), (96, 516)),):
    occ[E.sd_poly(XW, YW, [T(p) for p in q_]) < 6] = True
keep(0, KBY - 3, 320, H)
LP, LQ = [T(p) for p in LAUNCH], [T(p) for p in LOAD]
dl, sl_ = E.pline_st(XW, YW, LP)
occ[dl < 6.5] = True
for f in G["flippers"]:
    occ[E.sd_seg(XW, YW, T(f["piv"]), T(f["tip"])) < 8] = True

# ---- the wind: lines of air out of the fan's mouth, parting round the cans. Laid before the traces
WIND = []
for k in range(14):
    y0 = 111 + 7.6 * k
    ym = 119 + 3.4 * k
    pts, s = [], 0.0
    for x in range(277, 177, -1):
        u = (277 - x) / 78.0
        y = ym + (y0 - ym) * E.smooth(0, 1, min(u, 1.0))
        for cx, cy in BUMP:
            if abs(x - cx) < 32:
                dy = y - cy
                need = (BR + 4.5) / A * math.sqrt(max(0.0, 0.5 + 0.5 * math.cos(math.pi * (x - cx) / 32.0)))
                if abs(dy) < need + 6:
                    y = cy + (1 if dy >= 0 else -1) * max(abs(dy), need + 0.25 * abs(dy))
        pts.append((x, int(round(y)), 277 - x))
    ln = []
    for x, y, d in pts:
        if occ[y, x] or not 110 < y < 236:
            if len(ln) > 8:
                WIND.append((k, ln))
            ln = []
            continue
        ln.append((x, y, d))
    if len(ln) > 8:
        WIND.append((k, ln))
wocc = np.zeros((H, 320), bool)
for k, ln in WIND:
    for x, y, d in ln:
        wocc[max(0, y - 2):y + 3, x] = True
occ |= wocc

# ------------------------------------------------------------- 2. parts on the board
PARTS = []                                               # drawn after the traces


def dip(x, y, w, h, label="", vert=False, pins="wall", tag=None):
    keep(x - 3, y - 4, x + w + 4, y + h + 5)

    def draw():
        shadow(x, y, x + w, y + h, 1, 0.45)
        pc, ps = C(pins, 2), C(pins, 1)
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


# under the cage, on the way to the memory's roof
dip(18, 152, 30, 11, "BIOS"), dip(80, 162, 38, 11, "BUS CTL"), dip(126, 188, 34, 11, "BASIC")
can(62, 158, 4.6), resistor(24, 178), smd(56, 178), smd(146, 160), smd(146, 166), silk(156, 160, "C4")
can(164, 214, 4.6, "plum"), resistor(140, 220, bands=("gold", "red", "blue")), silk(140, 226, "R14")
disc(104, 190), silk(114, 189, "C41")
# on the memory's board
dip(20, 246, 36, 11, "DECODE"), dip(64, 246, 36, 11, "PARITY"), can(128, 258, 4.6), smd(108, 250), smd(108, 256)
resistor(82, 232, bands=("red", "gold", "amber"))
# between memory and processor, and under the memory
dip(74, 336, 28, 11, "DMA"), dip(114, 336, 32, 11, "TIMER"), silk(74, 351, "U3"), silk(114, 351, "U8")
resistor(166, 350), can(190, 352, 4.6), smd(180, 256, True), smd(186, 256, True)
# down on the open board
dip(104, 486, 42, 11, "KB CTRL"), dip(176, 486, 38, 11, "DISK IO")
can(232, 482, 4.6, "plum"), smd(224, 472), smd(233, 472), resistor(232, 500, bands=("blue", "red", "gold"))
can(140, 512, 4.6), can(182, 512, 4.6), silk(104, 503, "U88"), silk(188, 503, "U27")
resistor(292, 430), smd(294, 438), silk(276, 428, "J5")
resistor(18, 440), can(20, 456, 4.6), smd(66, 446), disc(56, 440), silk(66, 452, "C40")
resistor(24, 556), smd(66, 556), smd(66, 562), can(88, 562, 4.6)
keep(245, 434, 287, 472)                                   # the empty socket
SOCK = (246, 436, 285, 470)

# ---------------------------------------------------------------------- 3. routing
occ0 = occ.copy()
TR = []                                                  # (ys, xs, s, run name)
VIAS = []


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
cl, cr, ct, cb = 199, 283, 247, 351                         # just outside the processor's pads
MY = (270, 286, 288, 302, 304, 318)                         # memory to processor: a pair of lines a bank
for i, y0 in enumerate(MY):
    y1 = 272 + 12 * i
    xm = 172 + abs(i * 2 - 5)
    lay([(200, y1), (xm + abs(y1 - y0), y1), (xm, y0), (12, y0)], "busA", s0=i * 13.0, force=True, via=False)
for i, x in enumerate(SLOTS):                              # each slot's own lines, down off the end of its connector
    y1 = 194 + (x - 8) * 0.27 - 8
    bus([(x - 1, 132), (x - 1, y1)], 5 if i % 2 else 4, ("busA", "busB")[i % 2], s0=0)
bus([(26, 432), (26, 494)], 3, "busB", s0=0)
bus([(190, 475), (190, 484)], 5, "busA", s0=0), bus([(116, 475), (116, 484)], 5, "busB", s0=0)
bus([(202, 500), (202, 520), (222, 540)], 3, "busB", s0=0)
bus([(48, 541), (48, 552), (70, 570)], 4, "busA", s0=0)
bus([(300, 196), (300, 246)], 2, "busB", s0=0)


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


occ[ct:cb, cl:cr] = True
for i in range(cl + 2, cr, 4):                              # from the processor's own pads first
    walk(i, ct - 2, 6, 60, 6), walk(i, cb + 2, 2, 90, 6)
for j in range(ct + 4, cb, 4):
    walk(cl - 2, j, 4, 60, 6), walk(296, j, 0, 60, 6)
srcs = [(x, 133, 2) for x in range(14, 170, 3)] + [(x, 474, 2) for x in range(92, 230, 3)] + \
       [(x, 112, 2) for x in range(178, 280, 4)] + [(x, 569, 6) for x in range(14, 216, 3)] + \
       [(x, 329, 2) for x in range(12, 154, 3)]
for x, y, dr in srcs:
    for dy in range(0, 5):
        if walk(x, y + dy * (1 if dr == 2 else -1), dr, 170, 12, "ripple" if rng.random() < 0.8 else None):
            VIAS.append((x, y + dy * (1 if dr == 2 else -1)))
            break
order = sorted(((int(rng.integers(8, 312)), int(rng.integers(40, 580))) for _ in range(9000)),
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

# ============================================================ 4. the big fittings, flat in the floor
def seg_m(sl, a, b):
    return E.sd_seg(XM[sl], YM[sl], T(a), T(b))


# ---- the start-up trace: wide bare copper from the keyboard to the bus (its light is a run)
TW = 3.1
ws = E.FULL
dlm = E.sd_pline(XM, YM, LP)
t.paint(ws, aa(dlm - TW - 2.6) * 0.55, C("mask", 0)), t.paint(ws, aa(dlm - TW - 1.0), BLK)
t.paint(ws, aa(dlm - TW), C("mask", 6))

# ---- the slots' floors: a dark bay between two boards, with the edge connector they stand in
for x in SLOTS:
    P(x - 13, 43, x + 13, 131, C("mask", 0), 0.86)
    P(x - 12, 129, x + 12, 130, C("silk", 0), 0.7)
for x in CARDX:                                            # the boards are tall: a shadow falls to the right of each
    P(x + 3, 46, x + 8, 133, BLK, 0.55), P(x + 8, 48, x + 10, 134, BLK, 0.3)

# ---- the bus: a flat grey ribbon with a red edge, right across the machine, clamped over each board
RY0, RY1 = 13, 37
P(10, RY0 - 2, 310, RY1 + 3, BLK, 0.8)
sl = mwin(10, RY0, 310, RY1)
v = np.where(np.floor(YM[sl] / A - RY0) % 2 == 0, 0.33, 0.20)
v = v + 0.10 * np.sin(XM[sl] / 10.2 + 0.5) - 0.02                                    # it does not lie quite flat
t.paint(sl, np.ones(v.shape), rq("wall", v, sl, 0.5))
for k in range(3):
    P(10, RY0 + k, 310, RY0 + k + 1, C("red", (3, 2, 1)[k]))
P(10, RY1, 310, RY1 + 1, C("wall", 0))
for x in CARDX:                                            # the clamps
    P(x - 4, RY0 - 1, x + 4, RY1 + 1, C("chip", 1)), P(x - 4, RY0 - 1, x - 3, RY1 + 1, C("chip", 3))
    P(x - 4, RY0 - 1, x + 4, RY0, C("chip", 3)), P(x + 3, RY0 - 1, x + 4, RY1 + 1, BLK)
    for y in range(RY0 + 2, RY1 - 1, 3):
        P(x - 1, y, x + 1, y + 1, C("gold", 3)), P(x - 1, y + 1, x + 1, y + 2, C("gold", 1))
for x in SLOTS:                                            # where the ball leaves it: printed on the cable
    for k in range(6):
        P(x - 6 + k, RY1 - 9 + k, x - 3 + k, RY1 - 8 + k, C("wall", 5)), P(x + 3 - k, RY1 - 9 + k, x + 6 - k, RY1 - 8 + k, C("wall", 5))
P(292, RY0 - 2, 310, RY1 + 2, C("chip", 1)), P(292, RY0 - 2, 310, RY0 - 1, C("chip", 3)), P(292, RY0 - 2, 293, RY1 + 2, C("chip", 3))   # its plug
for y in range(RY0 + 1, RY1 - 1, 3):
    P(306, y, 309, y + 1, C("gold", 4)), P(306, y + 1, 309, y + 2, C("gold", 2))


# ---- a display's bezel, flush: case plastic let into the board, the glass a step down in it
def bezel(x, y, l, tp, r, bt, rad=4.0, glass=3, f=0.42):
    x0, y0, x1, y1 = x - l, y - tp, x + 128 + r, y + 48 + bt
    s_ = mwin(x0 - 4, y0 - 4, x1 + 4, y1 + 4)
    d = rbox(s_, x0, y0, x1, y1, rad)
    li = lit_of(d)
    t.paint(s_, aa(d - 1.0), BLK)
    t.paint(s_, aa(d), rq("beige", f + 0.05 * li * (d > -2.2), s_))
    g = rbox(s_, x - glass, y - glass + 0.5, x + 128 + glass, y + 48 + glass - 0.5, 3.0)
    t.paint(s_, aa(g - 1.8), rq("beige", 0.30 - 0.26 * lit_of(g), s_, 0.2))
    t.paint(s_, aa(g), BLK)
    FIT[wwin(x0 - 1, y0 - 1, x1 + 1, y1 + 1)] |= E.sd_box(XW, YW, x0 + rad, y0 * A + rad, x1 - rad, y1 * A - rad)[
        wwin(x0 - 1, y0 - 1, x1 + 1, y1 + 1)] < rad + 1


FIT = np.zeros((H, 320), bool)                             # flat things that lie over traces
bezel(D1[0], D1[1], 5, 7, 5, 8)
for x in range(200, 262, 4):
    P(x, 105, x + 2, 108, C("beige", 0)), P(x + 2, 105, x + 3, 108, C("beige", 4))
P(177, 103, 192, 110, C("beige", 0)), text(179, 104, "CRT", C("beige", 5)), P(290, 105, 296, 108, C("beige", 1))
bezel(D2[0], D2[1], 6, 3, 6, 10)
P(98, 463, 222, 464, C("beige", 1)), P(98, 464, 222, 465, C("beige", 4))
for x in range(184, 212, 3):
    P(x, 465, x + 1, 469, C("beige", 0)), P(x + 1, 465, x + 2, 469, C("beige", 4))
P(98, 465, 149, 470, C("beige", 0)), text(100, 465, "SYSTEM BOARD", C("beige", 5))
P(154, 465, 172, 469, C("chip", 0))

# ---- the speaker: a steel basket, a paper cone (the rings are palette), a dust cap
sl = bwin([SPK], SPK_R + 6)
X, Y = XM[sl] - SPK[0], YM[sl] - SPK[1] * A
q = np.hypot(X, Y)
lt = -(X * 0.55 + Y * 0.83) / np.maximum(q, 1)
t.paint(sl, aa(q - SPK_R - 1.2), BLK)
t.paint(sl, aa(q - SPK_R), rq("wall", 0.42 + 0.22 * lt, sl))
t.paint(sl, aa(np.abs(q - SPK_R + 0.6) - 0.5), rc("wall", 0.60 + 0.35 * lt))
t.paint(sl, aa(q - SPK_R + 3.0), C("chip", 0))
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    px_, py_ = SPK[0] + 15.4 * math.cos(a), SPK[1] + 15.4 * math.sin(a) / A
    P(px_ - 1, py_ - 1, px_ + 1, py_ + 1, C("wall", 0))

# ---- the coprocessor's empty socket
x0, y0, x1, y1 = SOCK
P(x0, y0, x1, y1, C("chip", 1)), P(x0, y0, x1, y0 + 1, C("chip", 2)), P(x0, y0, x0 + 1, y1, C("chip", 2))
P(x0 + 10, y0 + 8, x1 - 9, y1 - 8, C("mask", 2))
P(x0 + 10, y0 + 8, x1 - 9, y0 + 9, BLK), P(x0 + 10, y0 + 8, x0 + 11, y1 - 8, BLK)
for i in range(x0 + 2, x1 - 2, 3):
    for j in range(y0 + 2, y1 - 2, 3):
        if not (x0 + 8 <= i <= x1 - 9 and y0 + 6 <= j <= y1 - 8):
            P(i, j, i + 2, j + 2, C("gold", 1)), P(i, j, i + 1, j + 1, C("gold", 3)), P(i + 1, j + 1, i + 2, j + 2, C("chip", 0))
text((x0 + x1) // 2 + 1, y0 + 11, "MATH", C("silk", 1), centre=True), text((x0 + x1) // 2 + 1, y0 + 18, "U2", C("silk", 0), centre=True)

# ---- drive A: a steel tray, black inside, a disk's edge waiting in the dark
P(10, 379, 40, 426, C("chip", 0))
P(10, 383, 38, 422, BLK)
for y in (388, 419):
    P(11, y, 38, y + 1, C("chip", 2)), P(11, y + 1, 38, y + 2, C("chip", 1))
sl = mwin(11, 390, 38, 419)
q = np.hypot(XM[sl] - 17, YM[sl] - 404 * A)
t.paint(sl, aa(q - 14.5) * 0.9, C("chip", 1)), t.paint(sl, aa(np.abs(q - 14.0) - 0.4), C("chip", 2))
t.paint(sl, aa(q - 6.0), BLK), t.paint(sl, aa(np.abs(q - 5.6) - 0.5), C("chip", 3)), t.paint(sl, aa(q - 2), C("chip", 2))
P(24, 402, 38, 406, C("chip", 2)), P(24, 402, 38, 403, C("chip", 3)), P(22, 401, 26, 407, C("wall", 1))       # the head on its arm
P(45, 384, 75, 393, C("mask", 1)), text(47, 386, "DRIVE A", C("silk", 2))
P(45, 416, 75, 417, C("silk", 0)), text(61, 419, "DISKS", C("silk", 1), centre=True)
for i in range(3):
    text(51 + 10 * i, 408, "123"[i], C("silk", 1), centre=True)

# ---- the big red switch: a steel plate, a red paddle that rocks
P(11, 516, 36, 537, C("wall", 0)), P(11, 516, 36, 517, C("wall", 2)), P(11, 516, 12, 537, C("wall", 2)), P(11, 536, 36, 537, C("wall", 2)), P(35, 516, 36, 537, C("wall", 2))
P(13, 518, 34, 535, BLK)
for x, y in ((12, 517), (34, 517), (12, 535), (34, 535)):
    P(x, y, x + 1, y + 1, C("wall", 4))
text(24, 502, "BIG", C("silk", 1), centre=True), text(24, 509, "RED", C("red", 3), centre=True)

# ---- the processor's thermometer: a glass tube in the floor
TX, TY0, TY1 = 288, 266, 339
s_ = mwin(TX - 8, TY0 - 14, TX + 8, TY1 + 8)
d = rbox(s_, TX - 4.6, TY0 - 3, TX + 4.6, TY1 + 3, 4)
t.paint(s_, aa(d - 1.2), C("wall", 1)), t.paint(s_, aa(d), BLK)
text(TX + 1, TY0 - 11, "HOT", C("silk", 1), centre=True)
for k in range(9):
    P(TX + 6, TY0 + 9 * k, TX + (9 if k % 4 == 0 else 8), TY0 + 9 * k + 1, C("silk", 1))

# ---- below the processor: what to do with it
text(218, 356, "OS8088", C("silk", 1), centre=True), text(266, 356, "640K-10", C("silk", 1), centre=True)
for k in range(5):                                         # an arrow at the shaft's mouth, printed
    P(241 - k, 366 + k, 242 + k, 367 + k, C("silk", 1))
P(240, 371, 243, 377, C("silk", 1))
for k in range(3):
    P(240, 380 + 5 * k, 243, 382 + 5 * k, C("silk", 0))
for a, b in zip(BUG[:-1], BUG[1:]):                        # the bug's tracks, so that you know where it goes
    n = int(math.hypot(b[0] - a[0], (b[1] - a[1]) * A) // 4)
    for k in range(1, n):
        x, y = int(a[0] + (b[0] - a[0]) * k / n), int(a[1] + (b[1] - a[1]) * k / n) + (k % 2) * 2 - 1
        if all(abs(x - p[0]) > 8 or abs(y - p[1]) > 6 for p in BUG):
            P(x, y, x + 1, y + 1, C("mask", 5))
P(100, 364, 142, 371, C("mask", 1)), text(121, 365, "DEBUG AREA", C("silk", 0), centre=True)

# ---- the memory's name, etched in bare copper
m = E.scale_mask(E.text_mask("640K", F5), 2, 2)
t.stamp(22, 214, m, BLK), t.stamp(21, 213, m, C("gold", 3))
t.stamp(21, 213, m & ~np.roll(np.roll(m, 1, 0), 1, 1), C("gold", 5))
text(45, 230, "MEMORY BOARD", C("silk", 1), centre=True)

# ---- light on the board: warm round the processor and the screens, dark at the rim, cool by the fan
fl = 0.90 + 0.22 * E.fbm(np.random.default_rng(3), 80, 3)
box_ = lambda x0, y0, x1, y1: np.maximum(E.sd_box(XM, YM, x0, y0 * A, x1, y1 * A), 0)          # noqa: E731
edge_d = np.minimum(np.minimum(XM - 10, 310 - XM), (YM - 10 * A))
fl *= 1 - 0.30 * E.smooth(26, 0, edge_d)
warm = 0.60 * np.exp(-box_(204, 262, 278, 346) / 18.0) + 0.45 * np.exp(-box_(176, 54, 304, 102) / 12.0) + \
    0.45 * np.exp(-box_(96, 412, 224, 460) / 12.0) + 0.5 * np.exp(-box_(110, KBY, 210, 600) / 14.0)
cool = 0.5 * np.exp(-np.hypot(np.maximum(280 - XM, 0) / 2.2, YM - 142 * A) / 22.0)
for bx in ((10, 10, 310, 41), (170, 45, 311, 110), (88, 406, 232, 472), (30, 332, 67, 369), (8, 378, 42, 426)):
    b_ = mwin(*bx)                                         # made things keep their own colours
    fl[b_], warm[b_], cool[b_] = 1, 0, 0
cm = E.up(CALM)
fl[cm], warm[cm], cool[cm] = 1, 0, 0
t.rgb *= fl[..., None]
t.rgb *= 1 + warm[..., None] * np.array((1.25, 0.75, 0.20), np.float32) + cool[..., None] * np.array((0.1, 0.5, 0.8), np.float32)

# ================================================================= 5. the case and the keyboard
dc = np.minimum(np.minimum(XM - 8, 312 - XM), (YM - 8 * A))                      # > 0 inside the case
port = E.sd_poly(XM, YM, [T(p) for p in PORT])
out = np.maximum(-dc, -1e3)
rim = np.zeros((H, 320), bool)
rim[:8] = True
rim[:, :8] = True
rim[:, 312:] = True
bg = np.zeros((H, 320, 3), np.float32) + C("beige", 3)
t.stamp(0, 0, rim, C("beige", 3), cover=True)
P(0, 0, 320, 1, C("beige", 5)), P(0, 0, 1, H, C("beige", 5)), P(319, 0, 320, H, C("beige", 1))
P(1, 1, 319, 2, C("beige", 4)), P(1, 1, 2, H, C("beige", 4)), P(318, 1, 319, H, C("beige", 2))
for y in range(40, 440, 6):                                # louvres down the right side
    if y % 60 < 42:
        P(315, y, 318, y + 2, C("beige", 0)), P(315, y + 2, 318, y + 3, C("beige", 5))
P(2, 30, 6, 400, C("beige", 0)), P(1, 30, 2, 400, C("beige", 2))                 # the drive's cable, in its channel
P(2, 30, 6, 31, BLK)
# the back panel along the top: a bracket for every board, then the ports
for x in [12] + CARDX:
    P(x - 7, 1, x + 7, 6, C("wall", 4)), P(x - 7, 1, x + 7, 2, C("wall", 6)), P(x - 7, 5, x + 7, 6, C("wall", 2))
    P(x + 6, 1, x + 7, 6, C("wall", 1)), P(x - 8, 1, x - 7, 6, BLK), P(x + 7, 1, x + 8, 6, BLK)
    P(x - 1, 2, x + 2, 5, C("wall", 1)), P(x, 3, x + 1, 4, C("wall", 5))
for x in (22, 54, 86, 118, 150):
    P(x, 3, x + 8, 5, C("beige", 0)), P(x, 5, x + 8, 6, C("beige", 5))
P(184, 1, 212, 6, C("chip", 1)), P(184, 1, 212, 2, C("chip", 3))                 # the monitor's plug
for x in range(187, 210, 3):
    P(x, 3, x + 1, 4, C("gold", 4)), P(x + 1, 4, x + 2, 5, C("gold", 2))
sl = mwin(219, 0, 232, 7)
t.paint(sl, aa(np.hypot(XM[sl] - 225, YM[sl] - 3.6 * A) - 3.8), C("chip", 0))     # the keyboard's
t.paint(sl, aa(np.abs(np.hypot(XM[sl] - 225, YM[sl] - 3.6 * A) - 3.6) - 0.5), C("wall", 4))
for x in range(240, 300, 4):
    P(x, 2, x + 2, 6, C("beige", 0)), P(x + 2, 2, x + 3, 6, C("beige", 5))
screw(4, 4, 2.6), screw(316, 4, 2.6), screw(316, 452, 2.2)

# ---- the front of the case, bottom right: the slide's far side. Badge, turbo button, lock
pw = E.sd_poly(XW, YW, [T(p) for p in PORT])
t.stamp(0, 0, pw < 0, C("beige", 3), cover=True)
t.stamp(0, 0, (pw < 0) & (np.abs(pw + 3.5) < 0.6), C("beige", 2)), t.stamp(0, 0, (pw < 0) & (np.abs(pw + 4.6) < 0.6), C("beige", 4))
P(222, KBY - 1, 320, KBY, C("beige", 1))
for k in range(9):                                         # moulded vents, following the slide
    y = 470 + 5 * k
    xl = int(np.interp(y, [446, 480, 507, 527], [322, 311, 295, 268])) + 4
    P(xl, y, 316, y + 2, C("beige", 0)), P(xl, y + 2, 316, y + 3, C("beige", 5))
P(256, 523, 314, 546, C("wall", 1)), P(256, 523, 314, 524, C("wall", 4)), P(256, 523, 257, 546, C("wall", 4))
P(256, 545, 314, 546, BLK), P(313, 523, 314, 546, BLK), P(257, 524, 313, 545, C("chip", 1))
m = E.scale_mask(E.text_mask("640K", F5), 2, 2)
t.stamp(263, 528, m, BLK), t.stamp(262, 527, m, C("gold", 3))
t.stamp(262, 527, m & ~np.roll(np.roll(m, 1, 0), 1, 1), C("gold", 5))
P(230, 553, 274, 569, C("beige", 1)), P(230, 568, 274, 569, C("beige", 5)), P(231, 554, 273, 568, C("chip", 0))     # TURBO's well
s_ = bwin([(303, 560)], 9)
q = np.hypot(XM[s_] - 303, YM[s_] - 560 * A)
t.paint(s_, aa(q - 6.4), C("beige", 1)), t.paint(s_, aa(q - 5.4), rc("wall", 0.66 - 0.05 * (XM[s_] - 303 + YM[s_] - 560 * A)))
P(302, 557, 304, 564, BLK)
for i, (c, y) in enumerate((("red", 556), ("gold", 563))):
    P(281, y - 1, 290, y + 3, C("beige", 1)), P(282, y, 289, y + 2, C(c, 3))

# ---- the keyboard, right across the front: the ball drains over it
P(0, KBY, 320, H, C("beige", 2), cover=False), P(0, KBY, 320, KBY + 1, C("beige", 5)), P(0, KBY + 1, 320, KBY + 2, C("beige", 3))
P(0, KBY - 1, 222, KBY, BLK, 0.7)
BARX = (108, 212)


def key(x0, y0, x1, y1, s=""):
    P(x0, y0, x1, y1, C("beige", 0)), P(x0, y0, x1 - 1, y1 - 1, C("beige", 3))
    P(x0 + 1, y0, x1 - 2, y1 - 3, C("beige", 5)), P(x0 + 1, y0, x1 - 2, y0 + 1, C("beige", 6)), P(x0 + 1, y0, x0 + 2, y1 - 3, C("beige", 6))
    if s and s in F3 or s.isalnum() and s:
        text((x0 + x1) // 2 - 1, y0 + 2, s, C("beige", 1))


for row in range(2):
    y0 = KBY + 3 + 12 * row
    for k in range(7):
        x = 11 + 13 * k + 5 * row
        if x + 12 <= BARX[0] - 2:
            key(x, y0, x + 12, y0 + 11, "QWERTYU"[k] if row == 0 else "ASDFGHJ"[k])
        x = BARX[1] + 4 + 13 * k + 5 * row
        if x + 12 <= 318:
            key(x, y0, x + 12, y0 + 11, "YUIOP-+"[k] if row == 0 else "HJKL,-"[k] if k < 6 else "")
key(BARX[0], KBY + 3, BARX[1], KBY + 24)

# ================================================================= 6. what the ball meets
def by_id(i):
    return [w for w in WALLS if (w["id"] or "") == i]


def chains():
    """The walls end to end, as polylines of one thickness."""
    out = []
    for w in WALLS:
        if (w["id"] or "").startswith("chip") or w["id"] == "drivedoor":
            continue
        a, b = tuple(w["a"]), tuple(w["b"])
        if out and out[-1][0][-1] == a and out[-1][1] == w["r"] and out[-1][2] == w["id"]:
            out[-1][0].append(b)
        else:
            out.append([[a, b], w["r"], w["id"]])
    return out


# solids first: what is inside the closed ones
SHAFT = [(230, 262), (252, 262), (252, 350), (230, 350)]
BOXP = [(204, 346), (204, 266), (241, 250), (278, 266), (278, 346)]
# the processor stands proud of the board: its shadow, then its pads
sl = mwin(190, 240, 300, 364)
d = E.sd_poly(XM[sl], YM[sl], [T(p) for p in BOXP]) - 2
t.paint(sl, 0.5 * aa(np.roll(np.roll(d, 10, 0), 9, 1) - 0.5) * (d > 0) * (YM[sl] < 352 * A), BLK)
for j in range(270, 345, 4):
    for x0, x1 in ((199, 202), (280, 283)):
        P(x0, j, x1, j + 2, C("gold", 2)), P(x0, j + 1, x1, j + 2, C("gold", 1))
for i in list(range(207, 228, 4)) + list(range(256, 277, 4)):
    P(i, 348, i + 2, 351, C("gold", 2)), P(i + 1, 348, i + 2, 351, C("gold", 1))
t.paint(sl, aa(d), rq("plum", 0.42 + 0.2 * E.fbm(np.random.default_rng(9), 9, 3)[sl], sl), cover=True)
P(232, 264, 250, 348, C("chip", 0))                       # the shaft's floor
t.cover[528:700, 464:500] = 0
sl = mwin(232, 262, 250, 349)
t.paint(sl, np.clip(1 - (XM[sl] - 232) / 5, 0, 1) * 0.8, BLK)

pol, ribs = [], None
for pts, r, wid in chains():
    s_ = bwin(pts, r + 6)
    d = E.sd_pline(XM[s_], YM[s_], [T(p) for p in pts]) - r
    ramp = "gold" if (204, 346) in pts else "wall"
    if wid == "sling":
        ramp = "red"
    if len(pts) == 2 and pts[0][1] == 46 and pts[1][1] == 128:
        t.metal(s_, d, ramp="wall", top=0.42, bevel=1.4)
    else:
        t.metal(s_, d, ramp=ramp, top=0.95 if r < 2 or wid == "sling" else 0.80, bevel=1.3, ao=0.7)
for b in BUMP:
    s_ = bwin([b], BR + 6)
    q = np.hypot(XM[s_] - b[0], YM[s_] - b[1] * A)
    t.paint(s_, 0.5 * aa(np.hypot(XM[s_] - b[0] - 3, YM[s_] - b[1] * A - 4) - BR), BLK)
    t.metal(s_, np.abs(q - (BR - 0.9)) - 0.9, top=0.9, bevel=1.0, ao=0.7)
# the fan's housing is solid: black inside
fp_ = [T(p) for p in ((311, 112), (286, 126), (280, 142), (286, 158), (311, 168))]
sl = mwin(276, 108, 312, 172)
d = E.sd_poly(XM[sl], YM[sl], fp_)
t.paint(sl, aa(d), rq("wall", np.full(d.shape, 0.24), sl), cover=True)
q = np.hypot(XM[sl] - FAN[0], YM[sl] - FAN[1] * A)
t.paint(sl, aa(q - FAN_R - 1.4) * (d < 0), C("wall", 0)), t.paint(sl, aa(q - FAN_R) * (d < 0), C("chip", 0))
# the slingshot
SL = [(62, 470), (62, 504), (96, 516)]
s_ = bwin(SL, 8)
dsl = E.sd_poly(XM[s_], YM[s_], [T(p) for p in SL])
t.paint(s_, aa(dsl), C("chip", 0), cover=True)
under = t.rgb.copy()
t.flush_walls()
m = (XM < 5) | (XM > 315) | (YM < 5 * A) | ((port < -3) & (XM < 319))   # the case's plastic keeps its colour beside a wall
t.rgb[m] = under[m]

# ---- the boards in the cage, each seen edge on: bracket, parts one side, chips the other, gold at the foot
CARDC = ["blue", "red", "cyan", "amber", "violet"]
for i, (x, r_) in enumerate(zip(CARDX, CARDC)):
    y0, y1 = 46, 128
    n = len(E.R[r_]) - 1
    P(x - 2, y0, x + 2, y1, C("chip", 0))
    P(x - 1, y0 + 2, x + 1, y1, C(r_, n - 1)), P(x, y0 + 2, x + 1, y1, C(r_, max(0, n - 2)))
    P(x - 3, y0, x - 2, y1, C("wall", 5)), P(x + 2, y0, x + 3, y1, C("wall", 2))                       # its two lit edges
    for j, y in enumerate(range(y0 + 5, y1 - 16, 9)):
        h = (7, 5, 7, 4)[(i + j) % 4]
        P(x, y, x + 2, y + h, C("chip", 1)), P(x, y, x + 2, y + 1, C("chip", 3))
        P(x - 2, y + 1, x - 1, y + 4, C("gold", 4) if (i + j) % 3 else C("wall", 6)), P(x - 2, y + 5, x - 1, y + 7, C(r_, n))
    P(x - 3, y0 - 2, x + 3, y0 + 1, C("wall", 5)), P(x - 3, y0 - 2, x + 3, y0 - 1, C("wall", 6)), P(x - 3, y0 + 1, x + 3, y0 + 2, C("wall", 1))
    for y in range(y1 - 13, y1 - 1, 2):
        P(x - 2, y, x + 2, y + 1, C("gold", 5)), P(x - 2, y + 1, x + 2, y + 2, C("gold", 1))

for i, x in enumerate(SLOTS):                              # what goes in which slot
    x0, x1 = x - 13 if i else 11, x + 13
    P(x0, 47, x1, 56, C("chip", 1)), P(x0, 47, x1, 48, C("chip", 2)), P(x0, 55, x1, 56, BLK)
    text((x0 + x1) // 2, 49, SLOT_NAMES[i], C("silk", 2), centre=True)

# ---- the slingshot's plastic
t.paint(s_, aa(dsl + 3.4), rq("blue", 0.70 + 0.030 * dsl, s_), cover=True)
t.paint(s_, aa(np.abs(dsl + 3.4) - 0.5) * (dsl < 0), C("blue", 0))

# ---- capacitor bumpers: a can, its scored top
for b in BUMP:
    s_ = bwin([b], BR + 2)
    X, Y = XM[s_] - b[0], YM[s_] - b[1] * A
    q = np.hypot(X, Y)
    t.paint(s_, aa(q - (BR - 1.9)), C("chip", 0), cover=True)
    t.paint(s_, aa(q - 6.6), rq("wall", 0.62 - 0.30 * (X + Y) / 9.0, s_), cover=True)
    t.paint(s_, aa(np.abs(q - 6.6) - 0.5), C("wall", 6))

# ---- inside the processor: a ledge of gold fingers, bond wires, two halves of a lit die
for x0, x1 in ((206, 228), (254, 276)):
    P(x0, 268, x1, 344, C("plum", 1))
DIE = [(213, 274, 228, 341), (254, 274, 269, 341)]
roof = lambda x: 266 - (x - 204) * 16 / 37.0 if x < 241 else 250 + (x - 241) * 16 / 37.0                # noqa: E731
wires = []
for sg, (x0, y0, x1, y1) in zip((-1, 1), DIE):
    P(x0 - 1, y0 - 1, x1 + 1, y1 + 1, BLK), P(x0, y0, x1, y1, C("violet", 0))
    P(x0, y0, x1, y0 + 1, C("violet", 2)), P(x0, y0, x0 + 1, y1, C("violet", 2))
    xe = 207 if sg < 0 else 274
    xp = x0 + 1 if sg < 0 else x1 - 2
    for k, y in enumerate(range(y0 + 2, y1 - 2, 4)):
        yo = 270 + int((y - y0) * 71 / 67.0)
        P(xe - (1 if sg < 0 else 0), yo, xe + (2 if sg < 0 else 3) - 1, yo + 2, C("gold", 3))
        P(xp, y, xp + 1, y + 2, C("gold", 4))
        wires.append(((xp + 0.5, y + 0.8), (xe + 0.5, yo + 0.8)))
    for x in range(x0 + 1, x1, 3):
        yo = roof(x) + 5
        P(x, yo - 1, x + 2, yo + 1, C("gold", 3)), P(x, y0 + 1, x + 2, y0 + 2, C("gold", 4))
        wires.append(((x + 0.8, y0 + 1), (x + 0.8 + sg * 0.6, yo)))
for x in range(230, 254, 3):                               # across the head of the shaft
    P(x, roof(x) + 4, x + 1, 260, C("gold", 2))
for a_, b_ in wires:
    ws = bwin([a_, b_], 4)
    t.paint(ws, 0.75 * aa(E.sd_seg(XM[ws] - 0.8, YM[ws] - 1.6, T(a_), T(b_)) - 0.4), BLK)
for a_, b_ in wires:
    ws = bwin([a_, b_], 3)
    t.paint(ws, aa(E.sd_seg(XM[ws], YM[ws], T(a_), T(b_)) - 0.42), C("gold", 4))
BLOCKS = [(3, 4, 13, 14, "rom", "blue"), (3, 16, 7, 30, "path", "cyan"), (9, 16, 13, 24, "logic", "violet"), (9, 26, 13, 38, "ram", "cyan"),
          (3, 32, 7, 46, "ram", "blue"), (9, 40, 13, 46, "bar", "gold"), (3, 48, 13, 56, "ram", "violet"), (3, 58, 8, 64, "logic", "cyan"),
          (10, 58, 13, 64, "bar", "amber")]
WINDOWS = np.zeros((H, 320), bool)
STREET = np.zeros((H, 320), bool)
for sg, (dx0, dy0, dx1, dy1) in zip((-1, 1), DIE):
    STREET[dy0 + 3:dy1 - 1, dx0 + 2:dx1 - 1 - (sg > 0)] = True
    for bx0, by0, bx1, by1, kind, ramp in BLOCKS:
        if sg > 0:                                         # the other half is the first, turned over
            bx0, bx1 = 15 - bx1, 15 - bx0
        x0, x1, y0, y1 = bx0 + dx0, bx1 + dx0, by0 + dy0, by1 + dy0
        STREET[y0:y1, x0:x1] = False
        P(x0, y0, x1, y1, C(ramp, 0)), P(x0, y0, x1, y0 + 1, C(ramp, 1)), P(x0, y0, x0 + 1, y1, C(ramp, 1))
        for y in range(y0 + 1, y1 - 1):
            for x in range(x0 + 1, x1 - 1):
                lit = kind == "rom" and (x - x0) % 2 and (y - y0) % 2 or kind == "ram" and (y - y0) % 2 or \
                    kind == "path" and (x - x0) % 2 or kind == "logic" and rng.random() < 0.6 or kind == "bar"
                if lit:
                    P(x, y, x + 1, y + 1, C(ramp, 2 if kind == "bar" or rng.random() < 0.3 else 1))
                    WINDOWS[y, x] = kind != "bar" and rng.random() < 0.55

# ==================================================================== 7. the free runs
cov = t.cover_w()
free = cov < 0.35
lab = t.lab
tc = np.array(RAMPS[1][1][4], float)                      # an unlit trace
tc2 = np.array(RAMPS[1][1][5], float)
CY, GR, RD, AM, WH, YE = (120, 236, 255), (110, 255, 150), (255, 78, 60), (255, 178, 44), (244, 246, 255), (255, 232, 120)
BL, VI = (96, 116, 255), (214, 118, 255)


def fr_cycle(cols, turn=1):
    return K.rotate(cols, turn)


def ripple_cols(n, stops, power=3.0):
    return [K.grad(stops, (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / n)) ** power) for k in range(n)]


rA = t.run("busA", 8, fr_cycle(K.pulse(8, [tuple(tc2), (0, 84, 104), (40, 176, 200), (214, 252, 255)], width=0.62)), ms=65)
rB = t.run("busB", 6, fr_cycle(K.pulse(6, [tuple(tc2), (112, 66, 14), (232, 158, 40), (255, 244, 180)], width=0.66)), ms=110)
RIP = [tuple(tc), (32, 84, 62), (78, 148, 102), (172, 224, 162)]
rR = t.run("ripple", 10, fr_cycle(ripple_cols(10, RIP)), ms=100)
START = dict(busA=(rA, 8, 5.0), busB=(rB, 6, 6.0), ripple=(rR, 10, 10.0))
occl = FIT | CALM


def put(ys, xs, idx):
    ok = free[ys, xs] & (lab[ys, xs] == 0) & ~occl[ys, xs]
    lab[ys[ok], xs[ok]] = np.broadcast_to(np.asarray(idx), ys.shape)[ok]


def dot2(x, y, i):
    """A 2 x 2 light, on open floor only."""
    if free[y:y + 2, x:x + 2].all() and not occl[y:y + 2, x:x + 2].any() and not lab[y:y + 2, x:x + 2].any():
        t.stamp(x - 1, y - 1, np.ones((4, 4), bool), BLK, a=0.55)
        lab[y:y + 2, x:x + 2] = i


for ys, xs, s, run in TR:
    if run:
        i0, n, cell = START[run]
        put(ys, xs, i0 + (np.floor(s / cell).astype(int) % n))
for k, (x, y) in enumerate(VIAS):                          # the vias a ripple passes light with it
    if k % 3 == 0 and free[y, x] and not occl[y, x]:
        lab[y, x] = rR + int(math.hypot(x - CPX, (y - CPY) * A) / 10.0) % 10

# ---- each slot's guide lines, running down between the boards
for i, x in enumerate(SLOTS):
    ys = np.arange(58, 129)
    for sx in (-11, 10):
        put(ys, np.full(len(ys), x + sx), rA + (ys * A / 5.0).astype(int) % 8)

# ---- the wind
wcol_ = K.pulse(7, [(11, 32, 28), (30, 76, 80), (92, 150, 160), (206, 236, 240)], width=0.72)
rWd = t.run("wind", 7, fr_cycle(wcol_), ms=60)
for k, ln in WIND:
    for x, y, d in ln:
        if free[y, x] and (d + k * 17) % 61 < 52:          # each line breaks off and begins again
            lab[y, x] = rWd + int((d + k * 11) / 5.0) % 7
            if k % 3 == 1 and d < 60 and free[y + 1, x]:
                lab[y + 1, x] = rWd + int((d + k * 11) / 5.0) % 7

# ---- lights along the slide, the memory's roof, the inlane and the right-hand lane: a chase
def chase(pts, off, i0, n, step=7, turn=1, skip=6):
    d_, i, carry = 0, 0, skip
    for a, b in zip(pts[:-1], pts[1:]):
        a_, b_ = T(a), T(b)
        q = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        ux, uy = (b_[0] - a_[0]) / q, (b_[1] - a_[1]) / q
        while carry < q:
            x, y = a_[0] + ux * carry + uy * off, a_[1] + uy * carry - ux * off
            dot2(int(round(x - 1)), int(round(y / A - 1)), i0 + (i * turn) % n)
            i += 1
            carry += step
        carry -= q


chase([(312, 446), (304, 480), (286, 506), (256, 526), (208, 544)], -6.5, rB, 6)
chase([(8, 194), (111, 222)], 6.5, rA, 8, step=6)
chase([(39, 456), (39, 518), (112, 544)], 6.0, rA, 8, step=6)
chase([(299, 262), (299, 384)], 0, rB, 6, step=9)

# ---- the die: windows that come and go, streets that carry a beat up from the ball's end of the shaft
wcol = [(255, 226, 140), (150, 232, 246), (255, 170, 60), (255, 240, 200), (190, 170, 255)]
wfr = [[K.lerp((26, 22, 52), wcol[k], 0.12 + 0.88 * (0.5 + 0.5 * math.sin(2 * math.pi * (f / 24 * (1 + k % 3) + k * 0.37))) ** 1.4)
        for k in range(5)] for f in range(24)]
rW = t.run("city", 5, wfr, ms=130)
ys, xs = np.nonzero(WINDOWS)
lab[ys, xs] = rW + rng.integers(0, 5, len(ys))
core = ripple_cols(8, [(30, 18, 34), (120, 62, 18), (240, 150, 40), (255, 248, 200)], 2.2)
rK = t.run("core", 8, fr_cycle(core), ms=85)
q = np.hypot(XW - CPX, YW - 346 * A)
ys, xs = np.nonzero(STREET & ~WINDOWS)
lab[ys, xs] = rK + (np.floor(q[ys, xs] / 5.0).astype(int) % 8)
for y in range(264, 344):                                  # and the shaft's own two rails
    for x in (232, 249):
        if free[y, x]:
            lab[y, x] = rK + int((346 - y) * A / 5.0) % 8

# ---- the fan: seven blades, eight shades a blade, half of it in the opening
fanc = [(12, 13, 18), (22, 24, 32), (40, 44, 56), (70, 76, 92), (108, 116, 134), (158, 166, 184), (96, 104, 122), (34, 38, 50)]
rF = t.run("fan", 8, fr_cycle(fanc), ms=50)
sl = wwin(280, 112, 310, 170)
X, Y = XW[sl] - FAN[0], YW[sl] - FAN[1] * A
q, th = np.hypot(X, Y), np.arctan2(Y, X)
inside_f = E.sd_poly(XW[sl], YW[sl], fp_) < -2.2
m = (q > 7.4) & (q < FAN_R - 0.6) & inside_f
t.label(sl, m, rF + (np.floor((7 * th / (2 * math.pi) - 0.05 * q) * 8).astype(int) % 8))
gm = np.zeros((H, 320), bool)
g_ = np.zeros(q.shape, bool)
for r_ in (13.0, 20.0):
    g_ |= np.abs(q - r_) < 0.52
for ang in (math.pi, math.pi * 0.72, math.pi * 1.28):
    al = X * math.cos(ang) + Y * math.sin(ang)
    g_ |= (np.abs(-X * math.sin(ang) + Y * math.cos(ang)) < 0.6) & (al > 7) & (al < 28)
gm[sl] = g_ & inside_f
lab[gm] = 0
t.stamp(0, 0, gm, C("wall", 3))
s_ = mwin(296, 126, 310, 154)
q = np.hypot(XM[s_] - FAN[0], YM[s_] - FAN[1] * A)
t.paint(s_, aa(q - 8.0), BLK), t.paint(s_, aa(q - 7.2), rc("chip", 0.75)), t.paint(s_, aa(q - 5.0), C("beige", 4))
P(307, 138, 310, 139, C("red", 2)), P(307, 140, 310, 141, C("beige", 2))
for px_, py_ in ((287, 129), (287, 154)):
    P(px_, py_, px_ + 2, py_ + 1, C("wall", 4)), P(px_, py_ + 1, px_ + 2, py_ + 2, C("wall", 1))

# ---- the bus's data: packets both ways along the ribbon
ribc = [K.grad([(100, 108, 126), (70, 170, 200), (200, 248, 255)], max(0.0, 1 - (5 - k) / 3.2)) for k in range(6)]
rRb = t.run("ribbon", 6, fr_cycle(ribc), ms=70)
clear = np.zeros(320, bool)
clear[12:291] = True
for x in CARDX:
    clear[x - 5:x + 5] = False
for j, y in enumerate(range(RY0 + 5, RY1 - 1, 4)):
    for x in np.nonzero(clear)[0]:                         # single strands: the clear ones between carry the grey
        if any(abs(x - s) < 7 and RY1 - 10 < y for s in SLOTS):
            continue
        u = x + 23 * j
        lab[y, x] = rRb + (u // 7 if j % 2 else -(u // 7)) % 6

# ---- the charge: the cans' scored tops and two rings, and a halo on the floor
def charge_idle(f, n=16):
    out = []
    for k in range(3):
        b = 0.5 + 0.5 * math.cos(2 * math.pi * (f / n - k / 4.0))
        out.append(K.grad([(80, 34, 10), (214, 110, 22), (255, 214, 110), (255, 246, 200)], 0.15 + 0.75 * b))
    b = max(0.0, math.cos(2 * math.pi * (f / n - 0.75)))
    return out + [K.lerp((11, 32, 28), (120, 90, 34), 0.7 * b)]


rG = t.run("charge", 4, [charge_idle(f) for f in range(16)], ms=95)
qa = np.min([np.hypot(XW - b[0], YW - b[1] * A) for b in BUMP], 0)
m = (qa >= 7.2) & (qa < BR - 1.7)
lab[m] = (rG + 1 + (qa > 8.7))[m]
for b in BUMP:
    for k in range(-3, 4):
        lab[b[1] + int(round(k * 0.85)), b[0] + k] = rG
        lab[b[1] - int(round(k * 0.85)), b[0] + k] = rG
m = (qa > BR + 1.2) & (qa < BR + 4.2) & free & ((xx + yy) % 2 == 0) & (lab < rWd)
lab[m] = rG + 3
g = (74, 498)                                              # the slingshot's bolt, from the same charge
bolt = np.array([[c == "1" for c in r] for r in ("00011", "00110", "01100", "11111", "00110", "01100", "01000")])
lab[g[1] - 5:g[1] + 2, g[0] - 6:g[0] - 1][bolt] = rG + 1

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

# ==================================================================== 8. the runs the game writes
GROUND = tuple(255 * v for v in C("mask", 2))
# ---- MEMORY: a socket and its pins are art, the chip's body one flat colour
CHIP_ON, CHIP_OFF = (74, 76, 94), (6, 9, 13)
drop = {(5, 0), (12, 1), (18, 2), (3, 1), (20, 0)}
pat = []
for f in range(16):
    fr = [1.0] * 24
    for j, (c_, ph_) in enumerate(((21, 0), (18, 3), (10, 6), (5, 9), (19, 11))):
        fr[c_] = 0.0 if (f - ph_) % 16 < 7 else 1.0
    fr[22] = 0.0
    pat.append(fr)
rCh = t.lamprun("chips", 24, CHIP_ON, off=CHIP_OFF, pattern=pat, ms=340)
for w in WALLS:
    if (w["id"] or "").startswith("chip"):
        cx, cy = (w["a"][0] + w["b"][0]) // 2, w["a"][1]
        x0, x1, y0, y1 = cx - 8, cx + 8, cy - 3, cy + 3     # 16 x 6 pixels: the ball's own idea of it
        P(x0, y0 - 1, x1, y1 + 1, BLK), P(x0, y1 + 1, x1 + 1, y1 + 2, BLK, 0.5)
        for i in range(x0 + 1, x1, 3):                     # the contacts it sits in, or does not
            P(i, y0 - 1, i + 1, y0, C("gold", 4)), P(i, y1, i + 1, y1 + 1, C("gold", 2))
        P(x0, y0, x1, y1, C("chip", 1))
        P(x0, y0, x1, y0 + 1, C("wall", 3)), P(x0, y0, x0 + 1, y1, C("wall", 2))       # the lit edge: chip's or socket's
        P(x0, y1 - 1, x1, y1, C("chip", 1)), P(x1 - 1, y0 + 1, x1, y1, C("chip", 1))
        lab[y0 - 1:y1 + 1, x0:x1] = 0
        lab[y0 + 1:y1 - 1, x0 + 1:x1 - 1] = rCh + w["n"]
        P(x0 + 1, cy - 1, x0 + 2, cy + 1, BLK)              # the notch
        lab[cy - 1:cy + 1, x0 + 1] = 0

# ---- the bug: a beetle, a pose a step
BUGE = ["0100010000100", "0010010001000", "0011111100010", "0111111110100", "1111111110110", "1000000001110",
        "1111111110110", "0111111110100", "0011111100010", "0010010001000", "0100010000100"]
BUGF = ["0010001000010", "0010010001000", "0011111100010", "0111111110100", "1111111110110", "1000000001110",
        "1111111110110", "0111111110100", "0011111100010", "0010010001000", "1000100001000"]
BUGD = ["0000010010000", "0001101010000", "0010011110000", "0001011101100", "0111110111010", "0011101111000", "0111011111100",
        "1010111111011", "0001111110111", "0010011101110", "0010001001101", "0000010011010"]


def art(rows, fx=False, fy=False):
    a_ = np.array([[c == "1" for c in r] for r in rows])
    return a_[::-1 if fy else 1, ::-1 if fx else 1]


HEAD = ["SE", "E", "E", "E", "SE", "E", "W", "W", "W", "W", "NW"]
assert len(BUG) == len(HEAD)
nb = len(BUG)
rBg = t.lamprun("bug", nb, (240, 220, 176), off=GROUND, pattern=[[1.0 if k == f else 0.0 for k in range(nb)] for f in range(nb)], ms=500)
used = np.zeros((H, 320), bool)
for k, ((x, y), hd) in enumerate(zip(BUG, HEAD)):
    m = art(BUGD, hd == "NW", hd == "NW") if len(hd) == 2 else art((BUGE, BUGF)[k % 2], hd == "W")
    x0, y0 = x - m.shape[1] // 2, y - m.shape[0] // 2
    v = lab[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]
    clash = used[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] & m
    v[m & ~clash] = rBg + k                                # (one leg tip of pose 7 is given up to pose 6)
    used[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] |= m

# ---- the ball as light: start-up from the keyboard, and the drive's load up the case's edge
n = 12
pat = [[max(0.0, 1 - abs(f - 3 - k) * 0.45) if f - 3 - k <= 0 else max(0.0, 1 - (f - 3 - k) * 0.22) for k in range(n)] for f in range(26)]
rLn = t.lamprun("launch", n, (255, 244, 176), off=(16, 52, 36), pattern=pat, ms=80)
dlw, slw = E.pline_st(XW, YW, LP)
m = (dlw < TW - 0.9) & free & ~FIT
lab[m] = (rLn + np.clip((slw / slw.max() * n).astype(int), 0, n - 1))[m]
m = (dlw >= TW - 0.9) & (dlw < TW + 1.3) & free & ~FIT
lab[m] = 0                                                 # its edges, plated in short lengths, stay clean of the rest
m &= dlw < TW + 0.1
t.stamp(0, 0, m & (np.mod(slw, 8) < 6.0), C("mask", 6)), t.stamp(0, 0, m & (np.mod(slw, 8) >= 6.0), C("mask", 2))
P(154, 559, 167, 570, BLK), lab.__setitem__((slice(559, 570), slice(154, 167)), 0)               # the pad the ball waits on
sl = wwin(150, 552, 172, 572)
q = np.hypot(XW[sl] - 160.5, YW[sl] - 564 * A)
t.stamp(150, 552, (q < 7.4), C("mask", 0)), t.stamp(150, 552, (q < 6.4), C("gold", 2)), t.stamp(150, 552, (q < 4.6), BLK)
lab[sl][q < 7.4] = 0
lab[sl][q < 3.8] = rLn
n = 8
pat = [[max(0.0, 1 - abs(f - 1 - k) * 0.5) for k in range(n)] for f in range(24)]
rLd = t.lamprun("load", n, (120, 240, 255), off=(58, 46, 38), pattern=pat, ms=100)
dqw, sqw = E.pline_st(XW, YW, LQ)
m = (dqw < 1.2) & ((xx < 6) | (xx >= 10) & (yy > 300))
m &= (cov < 0.35) | (xx < 6)
kq = np.clip((sqw / sqw.max() * n).astype(int), 0, n - 1)
P(0, 26, 6, 31, C("beige", 0)), P(1, 390, 6, 402, C("beige", 0))
lab[m] = (rLd + kq)[m]

# ---- the slots: which card is wanted, and how good a one is fitted
CARDL = [BL, RD, CY, AM, VI]
rWa = t.lamprun("want", 5, YE, pattern=[[(0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * math.pi * f / 8))) if k == (f // 16) % 5 else 0.0
                                        for k in range(5)] for f in range(80)], ms=90)
fit_ = (1, 2, 0, 1, 0)
rCa = t.lamprun("cards", 15, [CARDL[i // 3] for i in range(15)],
                pattern=[[1.0 if (i % 3) < fit_[i // 3] or (i % 3) == fit_[i // 3] and (f + i // 3 * 2) % 8 < 4 else 0.0 for i in range(15)]
                         for f in range(8)], ms=240)
for i, x in enumerate(SLOTS):
    for lv in range(3):
        lamp_box((x, 88 - 11 * lv), 7.5, 3.2, rCa + 3 * i + lv, rad=1.0)
    lamp_arrow((x, 110), (0, -1), 24, 19, rWa + i)

# ---- the processor's five steps, bottom to top
OPC = [GR, CY, BL, AM, RD]
rOp = t.lamprun("op", 5, OPC, off=[K.lerp((14, 14, 20), c, 0.30) for c in OPC],
                pattern=[[1.0 if k <= (0, 1, 2, 3, 4, 4, 3, 2, 1, 0, -1, -1)[f] else 0.0 for k in range(5)] for f in range(12)], ms=170)
for k, w in enumerate(("NOP", "ADD", "MUL", "JMP", "HLT")):
    lamp_box((241, 331 - 14.4 * k), 7.0, 5.0, rOp + k, word=w, rad=1.0)

# ---- the thermometer
HT = [K.grad([(60, 200, 255), (110, 255, 150), (255, 214, 70), (255, 120, 40), (255, 50, 40)], k / 7.0) for k in range(8)]
rHt = t.lamprun("heat", 8, HT, pattern=[[1.0 if k < abs((f % 14) - 7) + 1 else 0.0 for k in range(8)] for f in range(14)], ms=260)
for k in range(8):
    y1 = TY1 - 9 * k
    lab[y1 - 8:y1, TX - 3:TX + 3] = rHt + k
    t.stamp(TX - 3, y1 - 8, np.ones((8, 6), bool), C("chip", 0))

# ---- the drive's three disks, its door; the switch; turbo; the key
rDk = t.lamprun("disks", 3, GR, pattern=[[1.0 if k <= f // 4 - 1 else 0.0 for k in range(3)] for f in range(16)], ms=200)
for i in range(3):
    lamp_circ((51 + 10 * i, 401), 3.0, rDk + i)
door = by_id("drivedoor")[0]
rDo = t.lamprun("door", 1, (222, 202, 166), off=(8, 8, 12), pattern=[[1.0]] * 14 + [[0.0]] * 5, ms=300)
dd = seg_w(door["a"], door["b"])
m = (dd < 2.0) & (cov < 0.35)
t.stamp(0, 0, (dd < 3.0) & (cov < 0.35), BLK)
lab[(dd < 3.0) & (cov < 0.35)] = 0
lab[m] = rDo
rSw = t.lamprun("switch", 1, (255, 60, 44), off=(104, 16, 18), pattern=[[0.55 + 0.45 * math.cos(2 * math.pi * f / 16)] for f in range(16)], ms=90)
lab[519:534, 14:33] = rSw
P(14, 519, 33, 534, C("red", 1))
lab[526:527, 14:33] = 0
P(14, 526, 33, 527, C("red", 0)), P(14, 519, 33, 520, C("red", 3))
lab[519, 14:33] = 0
for y in (521, 522, 523, 524):                             # I, and O
    P(23, y, 24, y + 1, BLK), lab.__setitem__((y, 23), 0)
for dx, dy in ((0, 0), (1, 0), (-1, 1), (2, 1), (-1, 2), (2, 2), (0, 3), (1, 3)):
    P(23 + dx, 528 + dy, 24 + dx, 529 + dy, BLK), lab.__setitem__((528 + dy, 23 + dx), 0)
rTu = t.lamprun("turbo", 1, AM, pattern=[[1.0]] * 10 + [[0.0]] * 10, ms=300)
lab[556:566, 233:271] = rTu
P(232, 555, 272, 556, C("beige", 5)), P(233, 556, 271, 566, C("amber", 1))
m_ = E.text_mask("TURBO", F5)
t.stamp(252 - m_.shape[1] // 2, 558, m_, C("amber", 0))
lab[558:565, 252 - m_.shape[1] // 2:252 - m_.shape[1] // 2 + m_.shape[1]][m_] = 0
rAny = t.lamprun("anykey", 1, YE, off=(122, 100, 56), pattern=[[0.5 + 0.5 * math.cos(2 * math.pi * f / 14)] for f in range(14)], ms=90)
bx0, bx1, by0, by1 = BARX[0] + 3, BARX[1] - 4, KBY + 5, KBY + 20
lab[by0:by1, bx0:bx1] = rAny
P(bx0, by0, bx1, by1, C("gold", 4))
m_ = E.text_mask("PRESS ANY KEY", F5)
x = (bx0 + bx1) // 2 - m_.shape[1] // 2
t.stamp(x, by0 + 4, m_, C("beige", 0))
lab[by0 + 4:by0 + 11, x:x + m_.shape[1]][m_] = 0

# ---- the speaker's cone: three rings with dark rolls between them
SPC = (236, 208, 160)
rSp = t.lamprun("speaker", 3, SPC, off=(74, 60, 52), pattern=[[max(0.0, 1 - abs((f % 12) - 2 * k) * 0.5) for k in range(3)] for f in range(24)], ms=80)
sl = bwin([SPK], SPK_R, "w")
q = np.hypot(XW[sl] - SPK[0], YW[sl] - SPK[1] * A)
for k, (a, b) in enumerate(((4.6, 6.8), (7.9, 10.1), (11.2, 13.4))):
    t.label(sl, (q >= a) & (q < b), rSp + k)
s_ = bwin([SPK], 7)
X, Y = XM[s_] - SPK[0], YM[s_] - SPK[1] * A
t.paint(s_, aa(np.hypot(X, Y) - 4.2), rc("chip", 0.66 - 0.08 * (X + Y)))
P(SPK[0] - 2, SPK[1] - 2, SPK[0], SPK[1] - 1, C("wall", 4))

# the lamps on the panel's lip are lit by runs that are there already
lab[466:468, 156:162] = rDk
lab[466:468, 164:170] = rAny

# ==================================================================== 9. the displays
d1 = K.dots()
K.dot_text(d1, 2, 1, "OS8088 BIOS", 9)
d1[8, 2:62] = 4
K.dot_text(d1, 2, 11, "640K", 15, font=dict(F5))
K.dot_text(d1, 36, 11, "OK", 15, font=dict(F5))
for x in range(60):
    d1[20:23, 2 + x] = 9 if x % 6 else 5
d2 = K.dots()
parts = [E.text_mask(c, F5) for c in "8,088,640"]
x = (64 - sum(p.shape[1] + 1 for p in parts) + 1) // 2
for p in parts:
    d2[1:8, x:x + p.shape[1]][p] = 15
    x += p.shape[1] + 1
d2[10, 2:62] = 4
K.dot_text(d2, 2, 13, "BALL 2", 11), K.dot_text(d2, 39, 13, "4.77M", 11)
d2[20:22, 2:46] = 8
d2[20:22, 46:62] = 3
t.display(D1[0], D1[1], [d1], ms=420)
t.display(D2[0], D2[1], [d2], ms=420)
t.flipcols = dict(body=[E.tidx("wall", k) for k in (2, 3, 4, 5, 6)], rubber=E.tidx("red", 3))

# ==================================================================== 10. scenes and events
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
# Four colours by BRIGHTNESS, 32 steps of it, so that whatever the game writes reads: what is dark is
# black, a chip in its socket or a dull lamp magenta, a lamp cyan, a bright one white. The card's own
# four come through it unchanged, so the art's 64 can still be chosen by hand.
CGALUM = [CGA[0]] * 11 + [CGA[2]] * 13 + [CGA[1]] * 5 + [CGA[3]] * 3
LUM = lambda c: c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11                           # noqa: E731


def authored(card, table):
    return [card[k] for n_, cs in RAMPS for k in table[n_]]


def poster(name, steps):
    """A free run in a card's own colours: steps is [(brightness below which, colour), ...]."""
    r = t.runs[name]
    return [[tuple(next(c for lim, c in steps if LUM(q_) < lim)) for q_ in fr] for fr in r["frames"]], r["ms"]


K0, KC, KM, KW = CGA
t.scene("mono", "MONO: green phosphor", "Where a game begins: twelve greens.", remap=("lum", MONO),
        runs={"wind": ([[K.lerp((9, 26, 23), c, 1.0) for c in fr] for fr in t.runs["wind"]["frames"]], 60)})
t.scene("cga", "CGA: four colours", "The first video card: black, cyan, magenta and white, and nothing else.",
        remap=("lum", CGALUM), art=authored(CGA, {
            "black": [0], "mask": [0, 0, 0, 0, 0, 0, 1, 1], "chip": [0, 0, 0, 1], "wall": [0, 0, 1, 1, 1, 3, 3],
            "beige": [0, 0, 2, 2, 3, 3, 3], "gold": [0, 0, 2, 2, 3, 3], "plum": [0, 0, 0, 2, 2, 3], "red": [0, 0, 2, 2],
            "cyan": [0, 0, 1, 1], "amber": [0, 2, 2, 3], "blue": [0, 0, 1, 1], "silk": [0, 1, 3], "navy": [0, 0, 1],
            "violet": [0, 2, 2]}),
        runs={"ripple": poster("ripple", [(96, K0), (184, KC), (999, KW)]), "busA": poster("busA", [(70, K0), (190, KC), (999, KW)]),
              "busB": poster("busB", [(80, K0), (200, KM), (999, KW)]), "wind": poster("wind", [(90, K0), (180, KC), (999, KW)]),
              "core": poster("core", [(60, K0), (190, KM), (999, KW)]), "city": poster("city", [(90, K0), (150, KM), (190, KC), (999, KW)]),
              "fan": poster("fan", [(60, K0), (130, KC), (999, KW)]), "ribbon": poster("ribbon", [(125, K0), (200, KC), (999, KW)]),
              "charge": ([[c if k < 3 else K0 if LUM(c) < 50 else KM for k, c in enumerate(fr)] for fr in t.runs["charge"]["frames"]], 95)})
DG, DB, BR_, DR, GY = EGA[2], EGA[1], EGA[6], EGA[4], EGA[8]
t.scene("ega", "EGA: sixteen colours", "The second card: the sixteen fixed colours.",
        remap=("nearest", EGA), art=authored(EGA, {
            "black": [0], "mask": [0, 0, 0, 0, 0, 2, 2, 10], "chip": [0, 0, 8, 8], "wall": [0, 8, 8, 7, 7, 15, 15],
            "beige": [0, 6, 6, 7, 7, 15, 15], "gold": [0, 6, 6, 14, 14, 15], "plum": [0, 0, 5, 5, 13, 15], "red": [0, 4, 4, 12],
            "cyan": [0, 3, 3, 11], "amber": [0, 6, 12, 14], "blue": [0, 1, 9, 9], "silk": [2, 7, 15], "navy": [1, 1, 9],
            "violet": [1, 1, 9]}),
        runs={"ripple": poster("ripple", [(100, DG), (190, EGA[10]), (999, EGA[15])]), "busA": poster("busA", [(62, DB), (120, EGA[3]), (200, EGA[11]), (999, EGA[15])]),
              "busB": poster("busB", [(100, BR_), (200, EGA[14]), (999, EGA[15])]), "wind": poster("wind", [(60, K0), (100, GY), (180, EGA[11]), (999, EGA[15])]),
              "ribbon": poster("ribbon", [(125, EGA[7]), (200, EGA[9]), (999, EGA[11])])})
t.scene("vga", "VGA: 256 colours", "The machine as built up: every card has bought something.")


def moon(c):
    l_ = LUM(c)
    return K.lerp((0, 0, 0), K.lerp(c, (l_ * 0.62, l_ * 0.86, l_ * 1.10), 0.72), 0.34)


ART = [c for _n, cs in RAMPS for c in cs]


def cold_ripple(n, lo, stops, span, frames=30):
    return [[K.grad([lo] + stops, max(0.0, 1 - min((f * 0.5 - k) % n if f * 0.5 < n + 3 else 99, 99) / span)) for k in range(n)]
            for f in range(frames)]


cold = {"ripple": (cold_ripple(10, moon(tc), [(14, 60, 64), (90, 190, 180), (226, 255, 250)], 3.4), 90),
        "core": (cold_ripple(8, (8, 7, 14), [(60, 34, 20), (220, 150, 60), (255, 246, 210)], 3.0), 90),
        "busA": ([[moon(tc2)] * 8], 500), "busB": ([[moon(tc2)] * 6], 500),
        "ribbon": ([[moon((100, 108, 126))] * 6], 500), "wind": ([[moon((11, 32, 28))] * 7], 500),
        "city": ([[K.lerp((8, 8, 16), wcol[k], 0.75 if (f + k * 3) % 8 == 0 else 0.03) for k in range(5)] for f in range(8)], 340),
        "fan": (fr_cycle([moon(c) for c in fanc]), 150),
        "charge": ([[K.lerp((26, 16, 12), (150, 84, 30), 0.35 * b) if k < 3 else moon((11, 32, 28)) for k in range(4)]
                    for b in (0, .3, .7, 1, .7, .3)], 260),
        "chips": ([[moon(CHIP_ON if k < f % 26 else CHIP_OFF) if k != f % 26 else (150, 190, 180) for k in range(24)] for f in range(26)], 130),
        "bug": ([[moon(GROUND)] * nb], 500), "door": ([[moon((222, 202, 166))]], 500), "anykey": (t.runs["anykey"]["frames"], 110)}
for n_ in ("want", "cards", "op", "heat", "disks", "switch", "turbo", "speaker", "launch", "load"):
    r = t.runs[n_]
    cold[n_] = ([[dim(c, 0.40, (0.8, 0.95, 1.1)) for c in r["off"]]], 500)
t.scene("post", "POST: power on, 1981", "Cold start: the clock's first edges go out along the traces, and the memory is counted.",
        runs=cold, art=[moon(c) for c in ART])

# TURBO: twice the clock, and the processor runs hot
hotart = {"plum": [(34, 8, 10), (66, 14, 12), (112, 28, 16), (164, 54, 22), (214, 98, 38), (255, 176, 96)],
          "violet": [(70, 14, 20), (148, 40, 24), (236, 112, 44)]}
fast = {n_: (r["frames"], max(25, r["ms"] // 2)) for n_, r in t.runs.items() if n_ not in ("chips", "bug", "cards", "want", "door", "disks")}
fast["ripple"] = (fr_cycle(ripple_cols(10, [tuple(tc), (92, 60, 20), (226, 112, 26), (255, 226, 130)], 2.2)), 50)
fast["core"] = (fr_cycle(ripple_cols(8, [(70, 12, 6), (190, 48, 10), (255, 150, 40), (255, 255, 230)], 1.4)), 42)
fast["city"] = ([[K.lerp((120, 24, 8), (255, 240, 170), 0.5 + 0.5 * math.sin(2 * math.pi * (f / 24 * (1 + k % 3) + k * 0.37)))
                  for k in range(5)] for f in range(24)], 60)
fast["turbo"] = ([[(255, 214, 90)]], 500)
fast["heat"] = ([[HT[k] if k < 5 + f % 4 else dim(HT[k], 0.2) for k in range(8)] for f in range(4)], 220)
t.scene("turbo", "TURBO: 10 MHz", "The button is in: ball and scoring run twice as fast, and the processor heats.",
        runs=fast, art=[c for n_, cs in RAMPS for c in hotart.get(n_, cs)])


# ---- one-shots
def bump_(x, w):
    return max(0.0, 1 - abs(x) / w)


def shot(name, fn, n, ms):
    """n frames for a run: fn(k 0..1, f 0..1, the colour it has now)."""
    b0 = t.runs[name]["frames"][0]
    return ([[fn(k / len(b0), f / n, b0[k]) for k in range(len(b0))] for f in range(n)], ms)


t.event("hit", "Bumper hit", {
    "charge": shot("charge", lambda k, f, c: K.lerp(c, (255, 252, 230) if k < 0.7 else (255, 176, 52), bump_(f * 1.6 - k * 0.6 - 0.02, 0.35)), 24, 34),
    "wind": shot("wind", lambda k, f, c: K.lerp(c, (255, 226, 150), bump_(f * 1.7 - k - 0.1, 0.3)), 24, 34),
    "busA": shot("busA", lambda k, f, c: K.lerp(c, (255, 255, 255), bump_(f * 1.7 - k - 0.25, 0.3)), 24, 34),
    "busB": shot("busB", lambda k, f, c: K.lerp(c, (255, 255, 255), bump_(f * 1.7 - k - 0.3, 0.3)), 24, 34),
}, "A ring of charge out of the struck can, and away down the buses.")


def alarm(k, f, c):
    p = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * f)              # three swells, no strobe
    red = K.grad([(34, 4, 6), (170, 16, 18), (255, 70, 50), (255, 190, 160)], 0.30 + 0.45 * p + 0.25 * LUM(c) / 255)
    return K.lerp(c, red, min(1.0, f * 8, (1 - f) * 6) * (0.35 + 0.65 * p))


t.event("parity", "Parity error", {n_: shot(n_, alarm, 48, 42) for n_ in ("ripple", "busA", "busB", "cards", "want", "charge", "city", "op", "core")},
        "One bad chip: red through every trace and lamp, three times.")


def sweep(off, w=0.34):
    def fn(k, f, c):
        x = f * 3.1 - off * 1.75 - 0.55 * k
        return K.lerp(K.lerp(c, (255, 214, 110), bump_(x - 0.10, w)), (255, 255, 255), bump_(x, w * 0.6))
    return fn


t.event("upgrade", "A card is fitted", {n_: shot(n_, sweep(o), 60, 36) for n_, o in (
    ("ribbon", 0.0), ("cards", 0.08), ("want", 0.15), ("charge", 0.30), ("wind", 0.35), ("ripple", 0.45), ("city", 0.42), ("core", 0.45),
    ("op", 0.50), ("busA", 0.60), ("busB", 0.64), ("speaker", 0.75), ("disks", 0.85), ("switch", 1.05), ("anykey", 1.25))},
    "Light runs down the table from the bus to the keyboard.")

# ---- the demonstration ball
# a ball the play model really played (engine.js's Auto, seed 146): start-up, two rides on the bus, the drive,
# the memory, the processor, the slide
BALL = [(160, 560, 0.01), (160, 557, 0.02), (160, 485, 0.18), (162, 479, 0.19), (235, 440, 0.35), (239, 429, 0.38),
        (252, 422, 0.41), (304, 372, 0.55), (306, 366, 0.56), (306, 50, 1.25), (299, 24, 1.31), (123, 24, 2.78),
        (120, 40, 2.79), (120, 49, 2.92), (120, 62, 3.05), (120, 79, 3.18), (120, 103, 3.32), (120, 151, 3.55),
        (120, 179, 3.66), (120, 215, 3.79), (128, 217, 3.84), (135, 210, 3.86), (138, 203, 3.88), (157, 124, 4.02),
        (147, 44, 4.18), (145, 24, 4.19), (24, 24, 5.21), (96, 24, 5.81), (88, 40, 5.82), (88, 49, 5.95),
        (88, 64, 6.09), (88, 81, 6.22), (88, 105, 6.36), (88, 151, 6.58), (88, 207, 6.79), (109, 197, 6.94),
        (127, 193, 7.06), (146, 192, 7.19), (164, 196, 7.32), (182, 204, 7.45), (196, 214, 7.56), (209, 230, 7.69),
        (221, 249, 7.82), (209, 242, 8.01), (199, 242, 8.18), (189, 250, 8.35), (178, 267, 8.54), (172, 281, 8.65),
        (166, 299, 8.76), (171, 338, 8.96), (177, 390, 9.18), (140, 390, 9.34), (108, 393, 9.46), (71, 402, 9.62),
        (33, 417, 9.78), (26, 415, 9.82), (26, 415, 10.71), (13, 402, 10.72), (4, 393, 10.75), (4, 34, 11.56),
        (6, 29, 11.58), (20, 25, 11.61), (25, 24, 11.62), (119, 24, 12.41), (120, 40, 12.42), (120, 49, 12.55),
        (120, 63, 12.69), (120, 82, 12.84), (120, 107, 12.98), (120, 156, 13.21), (120, 217, 13.44),
        (129, 217, 13.48), (136, 210, 13.51), (163, 141, 13.65), (165, 138, 13.66), (159, 179, 13.84),
        (153, 227, 14.01), (156, 222, 14.02), (201, 142, 14.15), (181, 96, 14.22), (180, 87, 14.24),
        (187, 52, 14.29), (209, 88, 14.42), (228, 124, 14.54), (232, 125, 14.55), (300, 92, 14.72), (301, 90, 14.74),
        (276, 69, 14.88), (244, 50, 15.06), (211, 63, 15.26), (179, 87, 15.46), (188, 107, 15.59), (195, 128, 15.71),
        (200, 152, 15.82), (202, 179, 15.94), (192, 141, 16.06), (179, 107, 16.19), (185, 77, 16.32),
        (191, 52, 16.45), (198, 64, 16.58), (206, 80, 16.71), (213, 100, 16.84), (219, 124, 16.96),
        (219, 123, 16.98), (207, 68, 17.19), (203, 52, 17.26), (202, 52, 17.28), (195, 69, 17.42), (189, 91, 17.56),
        (180, 126, 17.75), (177, 149, 17.85), (172, 199, 18.04), (166, 256, 18.22), (166, 260, 18.24),
        (194, 300, 18.38), (175, 368, 18.59), (173, 369, 18.61), (152, 346, 18.74), (139, 345, 18.79),
        (110, 345, 18.92), (81, 350, 19.05), (55, 358, 19.16), (24, 372, 19.31), (18, 366, 19.36), (28, 351, 19.55),
        (37, 345, 19.74), (46, 348, 19.92), (55, 360, 20.11), (64, 380, 20.29), (73, 409, 20.48), (82, 446, 20.66),
        (90, 491, 20.85), (94, 493, 20.86), (155, 507, 21.01), (225, 529, 21.18), (262, 495, 21.35),
        (297, 469, 21.52), (288, 440, 21.74), (280, 422, 21.95), (282, 428, 22.11), (284, 442, 22.28),
        (286, 461, 22.44), (287, 488, 22.61), (264, 511, 22.78), (248, 520, 22.86), (191, 542, 23.12),
        (186, 540, 23.14), (176, 530, 23.16), (119, 402, 23.36), (83, 326, 23.49), (80, 320, 23.51),
        (92, 366, 23.66), (103, 417, 23.82), (115, 474, 23.98), (128, 543, 24.15), (139, 541, 24.18),
        (152, 529, 24.21), (213, 434, 24.36), (269, 354, 24.51), (302, 376, 24.59), (295, 388, 24.64),
        (282, 393, 24.68), (276, 392, 24.69), (264, 382, 24.72), (251, 355, 24.76), (256, 369, 24.88),
        (264, 398, 25.05), (248, 354, 25.12), (240, 352, 25.14), (235, 356, 25.15), (223, 387, 25.24),
        (226, 388, 25.25), (264, 384, 25.36), (302, 384, 25.48), (293, 384, 25.54), (281, 378, 25.66),
        (269, 375, 25.79), (258, 377, 25.92), (246, 383, 26.05), (235, 391, 26.16), (225, 403, 26.28),
        (215, 418, 26.39), (204, 439, 26.52), (184, 486, 26.75), (174, 514, 26.86), (163, 550, 26.99),
        (170, 551, 27.01), (174, 545, 27.02), (190, 448, 27.16), (205, 356, 27.31), (206, 357, 27.32),
        (209, 365, 27.35), (227, 418, 27.52), (240, 462, 27.65), (255, 515, 27.79), (252, 517, 27.81),
        (195, 519, 28.01)]
t.ball([(160, 560, 0)] + [(x, y, s + 0.8) for x, y, s in BALL])
t.view("CAGE", 0), t.view("MEMORY", 180), t.view("PANEL", 320), t.view("KEYS", 400)

if __name__ == "__main__":
    idx = t.save(os.path.join(HERE, "out"))
