#!/usr/bin/env python3
"""640K's final VGA picture (KART.md is its map; DESIGN.md the contract; the kit is ../retro/rckit.py).

    python3 docs/plans/floppy-flipper/k640/kart.py     # writes out/k640*.json and out/k640*.png

A square-cornered computer seen from above with its lid off. WHAT THE BALL MEETS IS klayout.py's:
every wall is drawn from build()'s shapes with their own thickness, the lamps and fittings hang on its
numbers, and nothing else is drawn as a solid thing. main() then compares the picture with the map the
model runs on (k640.table.bin) and prints how far apart they are.

World units: x in pixels (320), y in lines (600), a line 1.2 pixels tall; "true units" are pixels.

A run is some consecutive colours (96-255) and a program that rewrites them. Two kinds:
    lamps       the game writes them from its state: one colour each, off and on
    free runs   they move by themselves, once woken: WAKES says by which card. Before that they are HELD
"""
import base64
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "retro"))
import klayout  # noqa: E402
import rckit as K  # noqa: E402

E = K.E
A = 1.2
H = klayout.H
B_ = klayout.build()                                      # every position there is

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

# ------------------------------------------------------------------ positions, all of them klayout's
SLOTS = B_["slot_x"]
SLOT_NAMES = klayout.SLOT_NAMES
CARDX = [x + 16 for x in SLOTS]
(CY0, CY1), DUCT = B_["slot_y"], B_["duct"]
D1, D2 = [d[:2] for d in B_["displays"]]                   # the monitor, the front panel
BUMP, BR = B_["caps"], B_["cap_r"]
SPK, SPK_R = B_["speaker"], B_["speaker_r"]
FANP = B_["fan"]
FAN, FAN_R = (312, 140), 27.0
BUG = B_["bug"]
LAUNCH, LOAD = B_["launch"], B_["load"]
WALLS = {w["id"]: w for w in B_["walls"]}
SH = B_["shaft"]
CPX, CPY = SH["x"], 276                                    # the processor's middle
PCR, PCT = B_["pc"]["rest"], B_["pc"]["top"]
DR = B_["drive"]
TRAY, TRR = B_["tray"], B_["tray_r"]                       # the drive's loading tray: from its lip down to the drive's mouth
TOE = SH["toe"]                                            # the package's drawn out corner
CHIPS = B_["chips"]
KBY = 575                                                 # the keyboard's upper edge
SLIDE = WALLS["slide"]["pts"]
CASE = WALLS["case left"]["r"]                            # the case's inner face stands this far in from its line
CX0, CX1, CTOP = int(8 + CASE), int(312 - CASE), int(round(8 + CASE / A))
PORT = SLIDE                                              # the case's front: solid behind the slide
TWOPI = 2 * math.pi

rng = np.random.default_rng(640)


class Board(K.Table):
    def index(self, gain=1.0):
        """The kit's, but steel stays steel: where a rail's soft edge lands on a purple, the nearest of the
        colours that belong there is taken instead."""
        idx = super().index(gain)
        rgb = E.reduce2(self.rgb)
        a, n = E.RAMP0["plum"], len(E.R["plum"])
        ys, xs = np.nonzero((idx >= a) & (idx < a + n) & ~PLUM)
        ok = np.concatenate([np.arange(E.RAMP0[r], E.RAMP0[r] + len(E.R[r])) for r in ("black", "chip", "wall", "mask", "beige")])
        d = ((E.oklab(rgb[ys, xs])[:, None] - E.PAL_LAB[ok][None]) ** 2).sum(-1)
        idx[ys, xs] = ok[d.argmin(1)]
        return idx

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


# ==================================================================== 1. the board
yy, xx = np.mgrid[0:H, 0:320]
PLUM = np.zeros((H, 320), bool)                            # the few places that are purple
occ = np.zeros((H, 320), bool)                             # what traces keep out of


def keep(x0, y0, x1, y1, m=0):
    occ[max(0, int(y0 - m)):int(y1 + m), max(0, int(x0 - m)):int(x1 + m)] = True


def keepc(p, r):
    occ[np.hypot(XW - p[0], YW - p[1] * A) < r] = True


def seg_w(a, b):
    return E.sd_seg(XW, YW, T(a), T(b))


def shape(w, X, Y):
    """Distance to one of klayout's walls (true units, < 0 inside), as ktable.py works it out."""
    pts = [T(p) for p in w["pts"]]
    return (E.sd_poly(X, Y, pts) if w["closed"] else E.sd_pline(X, Y, pts)) - w["r"]


SOLID = np.full((H, 320), 1e9, np.float32)
for w in B_["walls"]:
    SOLID = np.minimum(SOLID, shape(w, XW, YW))
for b in BUMP:
    SOLID = np.minimum(SOLID, np.hypot(XW - b[0], YW - b[1] * A) - BR)

# where a flipper sweeps: ground for a sprite, so nothing there moves
FZ = np.zeros((H, 320), bool)
for n_, (pv, tp) in B_["flippers"].items():
    px_, py_ = T(pv)
    ln_ = math.hypot(tp[0] - pv[0], (tp[1] - pv[1]) * A)
    a0 = math.atan2((tp[1] - pv[1]) * A, tp[0] - pv[0])
    sg = -1 if tp[0] > pv[0] else 1
    for k in range(9):
        a_ = a0 + sg * TWOPI * B_["swing"][n_] / 1024.0 * k / 8
        FZ |= E.sd_seg(XW, YW, (px_, py_), (px_ + ln_ * math.cos(a_), py_ + ln_ * math.sin(a_))) < 9
FZ &= SOLID > 0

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
rf, bd = WALLS["roof"]["pts"], WALLS["board"]["pts"]
MB = int(CHIPS[-1][1] + 8)                                 # where the bank ends and its gold fingers begin
MEMP = [(8, rf[0][1])] + rf[1:] + [(bd[0][0], bd[0][1])] + bd[1:4] + [(bd[4][0], MB), (8, MB)]
mem = E.sd_poly(XW, YW, [T(p) for p in MEMP])
base[mem < 0] = C("navy", 1)
for x in range(10, 158, 24):                              # its ground plane, in tiles
    for y in range(208, MB, 17):
        m = (xx > x) & (xx < x + 23) & (yy > y) & (yy < y + 16) & (mem < -2)
        base[m & ((x // 24 + y // 17) % 2 == 0)] = C("navy", 0)
base[(np.abs(mem) < 0.7)] = C("navy", 2)
FING = (yy >= MB - 1) & (yy < MB + 5) & (xx >= 13) & (xx < 149) & (np.hypot(XW - SPK[0], YW - SPK[1] * A) > SPK_R + 3)
base[FING & (xx % 4 < 3)] = C("gold", 1)                   # and its gold fingers, plugged into the board
base[FING & (xx % 4 == 0)] = C("gold", 2)
base[FING & (yy == MB - 1)] = C("navy", 0)

# the bug's walk: a strip of plated holes, the part of the board nobody has wired. Low in contrast, so
# that a bug reads on it, and a thing in itself, so that it is not a hole in the picture
walkd = E.sd_pline(XW, YW, [T(p) for p in BUG])
CALM = walkd < 13.5
base[(walkd < 15.5)] = C("mask", 1)
base[CALM] = C("mask", 2)
hole = CALM & (walkd < 11.5) & (xx % 5 == 2) & (yy % 4 == 1)
base[hole] = C("mask", 4)
base[np.roll(np.roll(hole, 1, 0), 1, 1) & CALM] = C("mask", 1)
t.rgb[:] = E.up(base)

for n_, w in WALLS.items():
    if not n_.startswith("card"):
        occ |= shape(w, XW, YW) < 2.6
occ[:, :13] = True
occ[:, 307:] = True
keep(0, 0, 320, 45)                                        # the bus
keep(10, 40, 172, CY1 + 3)                                 # the cage
keep(170, 45, 312, 111)                                    # the monitor
for b in BUMP:
    keepc(b, BR + 3)
occ[np.abs(mem) < 2.5] = True
TAPE = (13, 134, 159, 149)                                 # the parts: nine on a tape, under the cards
keep(10, CHIPS[0][1] - 10, 156, MB + 7)                    # the bank and its gold
keep(18, 233, 74, 268)                                     # its name
keep(SH["x"] - 41, 224, SH["x"] + 41, 352)                 # the processor
HX, HY0, HCELL = SH["x"] + 50, 256, 10                            # its thermometer: 7 cells
if TOE:
    keepc(TOE, 7)
keep(HX - 8, HY0 - 13, HX + 10, HY0 + 7 * HCELL + 5)
keepc(SPK, SPK_R + 4)
keep(10, 355, 92, 442)                                     # the drive, and the programs beside it
occ |= walkd < 17
keep(10, TRAY[1][1] - 6, 46, 366)                          # the drive's mouth, under its tray
keep(136, 396, 184, 407)                                  # its label
keep(D2[0] - 8, D2[1] - 5, D2[0] + 136, D2[1] + 58)        # the front panel
keep(10, 498, 38, 545)                                     # the switch
occ[shape(WALLS["sling"], XW, YW) < 6] = True
keep(0, KBY - 3, 320, H)
LP, LQ = [T(p) for p in LAUNCH], [T(p) for p in LOAD]
dl, sl_ = E.pline_st(XW, YW, LP)
occ[dl < 6.5] = True

# ---- the wind: lines of air out of the fan's mouth, parting round the cans. Laid before the traces
WX0, WY0, WX1, WY1 = B_["wind"]
WIND = []
for k in range(16):
    y0 = WY0 + 8 + 8.0 * k
    ym = 119 + 3.0 * k
    pts = []
    for x in range(277, WX0 + 22, -1):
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
        if occ[y, x] or not WY0 < y < WY1 - 12:
            if len(ln) > 8:
                WIND.append((k, ln))
            ln = []
            continue
        ln.append((x, y, d))
    if len(ln) > 8:
        WIND.append((k, ln))
for k, ln in WIND:
    for x, y, d in ln:
        occ[max(0, y - 2):y + 3, x] = True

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
    if ramp == "plum":
        PLUM[np.hypot(XW - x, YW - y * A) < r + 1] = True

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


# under the cage: one transceiver a slot, between the lines of the main bus
dip(30, 157, 21, 10, "ROM"), dip(62, 157, 21, 9, "CLK"), dip(94, 154, 21, 9, "BUF"), resistor(127, 152, bands=("gold", "red", "blue"))
smd(12, 172), smd(12, 177), can(40, 174, 4.0), silk(47, 173, "C4")
resistor(16, 193), disc(38, 192), silk(48, 192, "R14"), can(74, 197, 4.6, "plum"), smd(14, 184)
# on the memory's board
dip(82, 254, 33, 10, "PARITY"), smd(122, 260), smd(130, 263), can(146, 244, 4.6), smd(138, 236, True), smd(146, 232, True)
# between memory and drive
dip(62, 352, 26, 10, "DMA"), dip(129, 333, 30, 11, "TIMER"), silk(132, 348, "U8")
can(170, 334, 4.6), smd(168, 322, True), smd(174, 322, True)
# down on the open board
dip(108, 495, 40, 11, "KEYBD"), dip(170, 495, 38, 11, "DISK IO"), silk(108, 512, "U88"), silk(190, 512, "U27")
can(232, 492, 4.6, "plum"), smd(226, 505), smd(234, 505), resistor(240, 482, bands=("blue", "red", "gold"))
can(140, 518, 4.0), can(180, 518, 4.0)
resistor(284, 414), smd(290, 422), silk(268, 413, "J5"), smd(273, 474), smd(273, 480), disc(260, 500)
resistor(48, 452), can(80, 456, 4.6), smd(48, 460), smd(56, 460), silk(66, 445, "C40")
resistor(20, 555), smd(60, 560), smd(68, 560), can(86, 562, 4.6), silk(40, 553, "R9")
SOCK = (262, 428, 299, 459)                                # the coprocessor's empty socket
keep(SOCK[0] - 2, SOCK[1] - 2, SOCK[2] + 3, SOCK[3] + 3)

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


# THE MAIN BUS, hand routed: two lines out of every slot, gathered, down the channel and into the
# processor. This is the one run of packets that moves from the first minute: what the machine is for.
for k in range(10):
    x0 = SLOTS[k // 2] + (3 if k % 2 else -3)
    yh, xv, yc = 184 - 3 * k, 160 + 3 * k, 304 - 6 * k
    lay([(x0, CY1 + 2), (x0, yh - 4), (x0 + 4, yh), (xv - 5, yh), (xv, yh + 5), (xv, yc - 4), (xv + 4, yc), (SH["x"] - 37, yc)],
        "packet", s0=0.0, force=True, via=False)
for i, j in ((0, 1), (1, 2)):                              # the memory's lines: a pair between two banks, and one each side
    ym = (CHIPS[8 * i][1] + CHIPS[8 * j][1]) // 2
    for k in (0, 1):
        lay([(12, ym - 1 + 2 * k), (153, ym - 1 + 2 * k)], "mem", s0=17.0 * i + 9 * k, force=True, via=False)
lay([(12, CHIPS[0][1] - 7), (153, CHIPS[0][1] - 7)], "mem", s0=5.0, force=True, via=False)


# everything else walks, as an autorouter does: away from the processor, straight while it can be,
# round what is in the way on 45 degree legs, and beside whatever was laid before it. A slow field
# turns whole neighbourhoods of runs together, which is what makes them buses and not hair.
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
field = E.fbm(np.random.default_rng(12), 46, 2).reshape(H, 2, 320, 2).mean((1, 3))
fq = np.quantile(field, (0.30, 0.70))
SRC = {"rippleA": (CPX, CPY), "rippleB": (CPX, CPY), "sound": SPK, "disk": (24, 400), None: (CPX, CPY)}


def whose(x, y):
    """Which card wakes the trace that starts here: each part of the board belongs to one."""
    if math.hypot(x - SPK[0], (y - SPK[1]) * A) < 62 and y > 318 or 318 < y < 366 and x < 156:
        return "sound"
    if x < 96 and y > 364:
        return "disk"
    return "rippleA" if y < 340 else "rippleB"


def head_for(x, y, c=(CPX, CPY)):
    dx, dy = x - c[0], (y - c[1]) * A
    return (0 if dx > 0 else 4) if abs(dx) > abs(dy) * 1.05 else (2 if dy > 0 else 6)


def walk(x, y, main, limit=150, minlen=20, run=None):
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
    c_ = SRC[run]
    s_ = np.concatenate([[0], np.cumsum(st_)]) + math.hypot(path[0][0] - c_[0], (path[0][1] - c_[1]) * A)
    TR.append((q_[:, 1].astype(int), q_[:, 0].astype(int), s_, run))
    VIAS.append(path[-1])
    return path


def some(x, y, p=0.84):
    return whose(x, y) if rng.random() < p else None


cl, cr, cb = SH["x"] - 41, SH["x"] + 41, 352
for i in range(cl + 6, cr - 4, 4):                         # from the processor's own pads first
    walk(i, cb + 1, 2, 90, 6, "rippleB")
for j in range(236, 344, 4):
    walk(HX + 11, j, 0, 60, 6, "rippleA"), walk(cl - 1, j, 4, 60, 8, "rippleA")
for a_ in range(0, 360, 14):                               # out of the speaker, all round
    x, y = SPK[0] + (SPK_R + 5) * math.cos(math.radians(a_)), SPK[1] + (SPK_R + 5) * math.sin(math.radians(a_)) / A
    walk(int(x), int(y), int(round(a_ / 45.0)) % 8, 110, 6, "sound")
srcs = [(x, CY1 + 4, 2) for x in range(14, 170, 3)] + [(x, 472, 2) for x in range(92, 230, 3)] + \
       [(x, 112, 2) for x in range(192, 280, 4)] + [(x, KBY - 5, 6) for x in range(14, 216, 3)] + \
       [(x, MB + 8, 2) for x in range(12, 154, 3)] + [(x, 443, 2) for x in range(44, 92, 3)]
for x, y, dr in srcs:
    for dy in range(0, 5):
        y_ = y + dy * (1 if dr == 2 else -1)
        if walk(x, y_, dr, 170, 12, some(x, y_)):
            if x % 4 == 1:
                VIAS.append((x, y_))
            break
order = sorted(((int(rng.integers(8, 312)), int(rng.integers(40, 580))) for _ in range(9000)),
               key=lambda p: math.hypot(p[0] - CPX, (p[1] - CPY) * A) + rng.random() * 40)
for lo in (46, 24, 13):
    for x, y in order:
        if not occ[y, x]:
            r_ = some(x, y)
            g = walk(x, y, head_for(x, y, SRC[r_]), 170, lo, r_)
            if g and rng.random() < 0.5:
                VIAS.append(g[0])

for ys, xs, s, run in TR:
    for x, y in zip(xs, ys):                              # a trace stands a little proud: a dark line on its lee side
        P(x, y + 1, x + 1, y + 2, C("mask", 1), 0.5)
for ys, xs, s, run in TR:
    c_ = C("mask", 5 if run in ("packet", "mem") else 4)
    for x, y in zip(xs, ys):
        P(x, y, x + 1, y + 1, c_)
for k, (x, y) in enumerate(VIAS):                          # vias: a ring of tinned copper, some only a dot
    if k % 5 == 0:
        P(x - 1, y - 1, x + 2, y + 2, C("gold", 1)), P(x - 1, y - 1, x + 1, y, C("amber", 1)), P(x - 1, y, x, y + 1, C("amber", 1))
        P(x, y, x + 1, y + 1, BLK)
    else:
        P(x - 1, y, x + 2, y + 1, C("mask", 1)), P(x, y - 1, x + 1, y + 2, C("mask", 1)), P(x, y, x + 1, y + 1, C("amber", 1))
for f in PARTS:
    f()

# ============================================================ 4. the big fittings, flat in the floor
FIT = np.zeros((H, 320), bool)                             # flat things that lie over traces


def flat(x0, y0, x1, y1):
    FIT[int(y0):int(y1), int(x0):int(x1)] = True


# ---- the start-up trace: wide bare copper from the keyboard to the bus (its light is a run)
TW = 3.1
dlm = E.sd_pline(XM, YM, LP)
t.paint(E.FULL, aa(dlm - TW - 2.6) * 0.55, C("mask", 0)), t.paint(E.FULL, aa(dlm - TW - 1.0), BLK)
t.paint(E.FULL, aa(dlm - TW), C("mask", 5))

# ---- the parts: nine on a paper tape, as they come off the reel
TPX = [TAPE[0] + 9 + 16 * i for i in range(9)]
P(TAPE[0] - 1, TAPE[1] - 1, TAPE[2] + 1, TAPE[3] + 2, BLK, 0.75)
P(TAPE[0], TAPE[1], TAPE[2], TAPE[3], C("chip", 0))
for y in (TAPE[1], TAPE[3] - 3):
    P(TAPE[0], y, TAPE[2], y + 3, C("beige", 1)), P(TAPE[0], y, TAPE[2], y + 1, C("beige", 2))
    for x in range(TAPE[0] + 1, TAPE[2] - 1, 4):
        P(x + 1, y + 1, x + 2, y + 2, BLK)
for x in TPX[:-1]:
    P(x + 8, TAPE[1] + 3, x + 9, TAPE[3] - 3, C("chip", 1))
flat(TAPE[0] - 1, TAPE[1] - 1, TAPE[2] + 1, TAPE[3] + 1)
mk = np.rot90(E.text_mask("PARTS"), 1)
P(160, 132, 167, 153, C("mask", 1)), t.stamp(161, 133, mk, C("silk", 1)), flat(160, 132, 167, 153)

# ---- the slots' floors: a dark bay between two boards, with the edge connector they stand in
for x in SLOTS:
    P(x - 14, CY0 - 3, x + 14, CY1 + 3, C("mask", 0), 0.95)
    P(x - 13, CY1 + 1, x + 13, CY1 + 2, C("silk", 0), 0.7)
for x in CARDX:                                            # the boards are tall: a shadow falls to the right of each
    P(x + 2, CY0, x + 7, CY1 + 5, BLK, 0.55), P(x + 7, CY0 + 2, x + 9, CY1 + 6, BLK, 0.3)

# ---- the bus: a flat grey ribbon with a red edge, right across the machine, clamped over each board
RY0, RY1 = 13, 37
P(8, RY0 - 5, 312, RY0, C("chip", 0)), P(8, RY1, 312, RY1 + 6, C("chip", 0))
P(8, RY0 - 2, 312, RY1 + 3, BLK, 0.8)
sl = mwin(8, RY0, 312, RY1)
v = np.where(np.floor(YM[sl] / A - RY0) % 2 == 0, 0.34, 0.20)
v = v + 0.10 * np.sin(XM[sl] / 10.2 + 0.5) - 0.02                                    # it does not lie quite flat
t.paint(sl, np.ones(v.shape), rq("wall", v, sl, 0.5))
for k in range(3):
    P(8, RY0 + k, 312, RY0 + k + 1, C("red", (3, 2, 1)[k]))
P(8, RY1, 312, RY1 + 1, C("wall", 0))
for x in CARDX:                                            # the clamps
    P(x + 4, RY0, x + 6, RY1, BLK, 0.45)
    P(x - 4, RY0 - 1, x + 4, RY1 + 1, C("chip", 1)), P(x - 4, RY0 - 1, x - 3, RY1 + 1, C("chip", 3))
    P(x - 4, RY0 - 1, x + 4, RY0, C("chip", 3)), P(x + 3, RY0 - 1, x + 4, RY1 + 1, BLK)
    for y in range(RY0 + 2, RY1 - 1, 3):
        P(x - 1, y, x + 1, y + 1, C("gold", 3)), P(x - 1, y + 1, x + 1, y + 2, C("gold", 1))
for x in SLOTS:                                            # where the ball leaves it: printed on the cable
    for k in range(6):
        P(x - 6 + k, RY1 - 9 + k, x - 3 + k, RY1 - 8 + k, C("wall", 5)), P(x + 3 - k, RY1 - 9 + k, x + 6 - k, RY1 - 8 + k, C("wall", 5))
PLX = 295                                                  # its plug, where the start-up line comes up into it
P(PLX, RY0 - 2, 312, RY1 + 2, C("chip", 1)), P(PLX, RY0 - 2, 312, RY0 - 1, C("chip", 3)), P(PLX, RY0 - 2, PLX + 1, RY1 + 2, C("chip", 3))
for y in range(RY0 + 1, RY1 - 1, 3):
    for x in (298, 302, 306):
        P(x, y, x + 2, y + 1, C("gold", 4)), P(x, y + 1, x + 2, y + 2, C("gold", 1))
flat(8, 8, 312, RY1 + 3)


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


bezel(D1[0], D1[1], 5, 7, 5, 8)
for x in range(200, 262, 4):
    P(x, 105, x + 2, 108, C("beige", 0)), P(x + 2, 105, x + 3, 108, C("beige", 4))
P(177, 103, 192, 110, C("beige", 0)), text(179, 104, "CRT", C("beige", 5)), P(290, 105, 296, 108, C("beige", 1))
bezel(D2[0], D2[1], 6, 3, 6, 8)
P(98, 464, 126, 468, C("beige", 0))
for x in range(99, 126, 3):
    P(x, 464, x + 1, 468, C("beige", 4))
for x in range(190, 218, 3):
    P(x, 464, x + 1, 468, C("beige", 0)), P(x + 1, 464, x + 2, 468, C("beige", 4))
P(140, 463, 180, 468, C("beige", 0)), text(160, 463, "TERMINAL", C("beige", 5), centre=True)

# ---- the speaker: a steel basket, a paper cone (the rings are palette), a dust cap
sl = bwin([SPK], SPK_R + 6)
X, Y = XM[sl] - SPK[0], YM[sl] - SPK[1] * A
q = np.hypot(X, Y)
lt = -(X * 0.55 + Y * 0.83) / np.maximum(q, 1)
t.paint(sl, aa(q - SPK_R - 1.2), BLK)
t.paint(sl, aa(q - SPK_R), rq("wall", 0.42 + 0.22 * lt, sl))
t.paint(sl, aa(np.abs(q - SPK_R + 0.6) - 0.5), rc("wall", 0.60 + 0.35 * lt))
t.paint(sl, aa(q - SPK_R + 2.4), C("chip", 0))
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    px_, py_ = SPK[0] + (SPK_R - 1.6) * math.cos(a), SPK[1] + (SPK_R - 1.6) * math.sin(a) / A
    P(px_ - 1, py_ - 1, px_ + 1, py_ + 1, C("wall", 0))

# ---- the coprocessor's empty socket
x0, y0, x1, y1 = SOCK
P(x0, y0, x1, y1, C("chip", 1)), P(x0, y0, x1, y0 + 1, C("chip", 2)), P(x0, y0, x0 + 1, y1, C("chip", 2))
P(x0 + 9, y0 + 8, x1 - 8, y1 - 8, C("mask", 2))
P(x0 + 9, y0 + 8, x1 - 8, y0 + 9, BLK), P(x0 + 9, y0 + 8, x0 + 10, y1 - 8, BLK)
for i in range(x0 + 2, x1 - 2, 3):
    for j in range(y0 + 2, y1 - 2, 3):
        if not (x0 + 7 <= i <= x1 - 8 and y0 + 6 <= j <= y1 - 8):
            P(i, j, i + 2, j + 2, C("gold", 1)), P(i, j, i + 1, j + 1, C("gold", 3)), P(i + 1, j + 1, i + 2, j + 2, C("chip", 0))
text((x0 + x1) // 2 + 1, y0 + 10, "MATH", C("silk", 1), centre=True), text((x0 + x1) // 2 + 1, y0 + 17, "U2", C("silk", 0), centre=True)

# ---- DRIVE A from above: a black bay between its two walls, the turntable, the head on its rails.
# The door is a sprite (its strip of floor is flat black); a disk slides in over the turntable
(dx0, dy0, dx1, dy1), HOLD = DR["box"], DR["hold"]
dx1 = DR["door"][0][0]
# It is loaded from above: over the bay, from the tray's low end to the post at the door's head, is a moulded mouth
MOUTH = [(8, TRAY[1][1] - 3), (TRAY[1][0] - 1, TRAY[1][1]), (TRAY[1][0] - 1, 369), (8, 369)]
INTO = (21, 357.5)                                         # an arrow down into it, lit with the drive
bay = (xx >= 8) & (xx < dx1 + 3) & (YW > 366 * A) & (yy < DR["foot"][0][1] + 1)
t.stamp(0, 0, bay, C("chip", 0)), FIT.__ior__(bay)
sl = mwin(8, TRAY[0][1] - 3, TRAY[0][0] + 5, 370)
q = E.sd_poly(XM[sl], YM[sl], [T(p) for p in [(8, TRAY[1][1] - 1), TRAY[1], TRAY[0], (TRAY[0][0] + 1, TRAY[0][1] + 6),
                                                      (dx1 + 7, 363), (dx1, 367), (8, 367)]])
t.paint(sl, aa(q - 0.8), BLK), t.paint(sl, aa(q), C("beige", 0))                         # its plastic, flat, a step down from the tray
t.paint(sl, aa(np.abs(q + 0.7) - 0.6) * (q < 0), C("beige", 2))
for k in range(4):                                         # with ribs under the tray, as such a moulding has
    x = TRAY[1][0] + 8 + 7 * k
    if x > TRAY[0][0] - 3:
        break
    P(x, TRAY[1][1] + 3 - 3 * k, x + 1, TRAY[1][1] + 9 - 3 * k, C("beige", 1))
q = E.sd_poly(XM[sl], YM[sl], [T(p) for p in MOUTH])
t.paint(sl, aa(q), C("chip", 0))
FIT[wwin(8, TRAY[1][1] - 3, dx1 + 2, 367)] = True
FIT |= E.sd_poly(XW, YW, [T(p) for p in [TRAY[1], TRAY[0], (TRAY[0][0] + 1, TRAY[0][1] + 6), (dx1 + 7, 363), (dx1, 367)]]) < 1
P(TRAY[1][0] - 1, TRAY[1][1] + 2, TRAY[1][0], 366, C("beige", 4))                         # and the slot's lit edge
DSK = (21, HOLD[1] - 2)
DSR = 14.5
sl = mwin(8, 366, dx1 + 3, 434)
q = np.hypot(XM[sl] + 0 - DSK[0], YM[sl] - DSK[1] * A)
t.paint(sl, aa(q - DSR - 1.2), BLK), t.paint(sl, aa(q - DSR), C("chip", 1))
for r_ in (13.6, 10.4):
    t.paint(sl, aa(np.abs(q - r_) - 0.35), C("chip", 2))
t.paint(sl, aa(q - 6.2), BLK), t.paint(sl, aa(q - 5.2), C("wall", 1)), t.paint(sl, aa(q - 3.0), C("wall", 3)), t.paint(sl, aa(q - 1.2), BLK)
for x in (14, 27):                                         # the rails, the lead screw between, the head's carriage
    P(x, 417, x + 1, 432, C("wall", 3)), P(x + 1, 417, x + 2, 432, C("wall", 0))
for y in range(418, 432, 2):
    P(20, y, 23, y + 1, C("gold", 2)), P(20, y + 1, 23, y + 2, C("gold", 1))
bev(12, 420, 30, 426, "wall", 1, up=1, dn=1), P(20, 421, 23, 424, C("gold", 4)), P(14, 422, 16, 423, C("wall", 4))
P(dx1 - 4, 367, dx1 + 3, 434, BLK)

# ---- beside it, what is on the disks: printed on the board, a lamp to each
PRX, PRY = 45, 385
P(PRX - 1, 366, 90, 440, C("mask", 1)), P(PRX - 1, 366, 90, 367, C("mask", 4)), P(PRX - 1, 439, 90, 440, C("mask", 0))
P(PRX - 1, 366, PRX, 440, C("mask", 4)), P(89, 366, 90, 440, C("mask", 0))
flat(PRX - 1, 366, 90, 440)
text(62, 371, "DRIVE A", C("silk", 2))
P(PRX + 1, 380, 88, 381, C("silk", 0)), P(PRX + 1, 427, 88, 428, C("silk", 0))
PROGS = ["DEBUG", "MEMTEST", "BENCHMARK", "RECALC", "SAVER"]
for i, s_ in enumerate(PROGS):
    text(53, PRY - 1 + 9 * i, s_, C("silk", 2 if i % 2 == 0 else 1))

# ---- the big red switch's plate: steel, and a well for the paddle
SWX0, SWY0, SWX1, SWY1 = B_["switch"]
SWY0 -= 6
P(SWX0, SWY0 - 1, SWX1 + 2, SWY1 + 4, BLK, 0.6)
bev(SWX0, SWY0 - 2, SWX1 + 1, SWY1 + 3, "wall", 0, up=2, dn=0)
P(SWX0 + 2, SWY0, SWX1 - 1, SWY1 + 1, BLK)
for x, y in ((SWX0 + 1, SWY0 - 1), (SWX1 - 1, SWY0 - 1), (SWX0 + 1, SWY1 + 1), (SWX1 - 1, SWY1 + 1)):
    P(x, y, x + 1, y + 1, C("wall", 4))
flat(SWX0 - 1, SWY0 - 3, SWX1 + 2, SWY1 + 4)
text(23, SWY0 - 15, "BIG", C("silk", 1), centre=True), text(23, SWY0 - 9, "RED", C("red", 3), centre=True)

# ---- the processor's thermometer: a glass tube in the floor
HY1 = HY0 + 7 * HCELL
s_ = mwin(HX - 8, HY0 - 14, HX + 8, HY1 + 8)
d = rbox(s_, HX - 4.6, HY0 - 3, HX + 4.6, HY1 + 3, 4)
t.paint(s_, aa(d - 1.2), C("wall", 1)), t.paint(s_, aa(d), BLK)
text(HX + 1, HY0 - 11, "HOT", C("silk", 1), centre=True)
for k in range(8):
    P(HX + 6, HY0 + HCELL * k, HX + (9 if k % 7 == 0 else 8), HY0 + HCELL * k + 1, C("silk", 1))
flat(HX - 6, HY0 - 4, HX + 6, HY1 + 4)

# ---- below the processor: where to hit it
for k in range(6):
    P(CPX - k, 338 + k, CPX + 1 + k, 339 + k, C("silk", 1))
P(CPX - 1, 344, CPX + 2, 351, C("silk", 1))
for k in range(3):
    P(CPX - 1, 353 + 5 * k, CPX + 2, 355 + 5 * k, C("silk", 0))

# ---- light on the board: warm round the processor and the screens, dark at the rim, cool by the fan
fl = 0.90 + 0.22 * E.fbm(np.random.default_rng(3), 80, 3)
box_ = lambda x0, y0, x1, y1: np.maximum(E.sd_box(XM, YM, x0, y0 * A, x1, y1 * A), 0)          # noqa: E731
edge_d = np.minimum(np.minimum(XM - 8, 312 - XM), (YM - 8 * A))
fl *= 1 - 0.30 * E.smooth(26, 0, edge_d)
fl *= 1 - 0.55 * E.smooth(7, 0, XM - CX0)                    # the case's left side is a wall: its shadow lies on the floor
warm = 0.60 * np.exp(-box_(CPX - 37, 244, CPX + 33, 330) / 18.0) + 0.45 * np.exp(-box_(176, 54, 304, 102) / 12.0) + \
    0.45 * np.exp(-box_(96, 412, 224, 460) / 12.0) + 0.5 * np.exp(-box_(110, KBY, 210, 600) / 14.0)
cool = 0.5 * np.exp(-np.hypot(np.maximum(280 - XM, 0) / 2.2, YM - 142 * A) / 22.0)
for bx in ((CX0, CTOP, CX1, 41), (170, 45, 311, 110), (90, 408, 230, 469), (SPK[0] - 19, SPK[1] - 16, SPK[0] + 19, SPK[1] + 16),
           (8, TRAY[1][1] - 3, 43, 434), (43, 365, 91, 441), TAPE, (HX - 6, HY0 - 4, HX + 6, HY1 + 4)):
    b_ = mwin(*bx)                                         # made things keep their own colours
    fl[b_], warm[b_], cool[b_] = 1, 0, 0
cm = E.up(CALM)
fl[cm], warm[cm], cool[cm] = 1, 0, 0
t.rgb *= fl[..., None]
t.rgb *= 1 + warm[..., None] * np.array((1.25, 0.75, 0.20), np.float32) + cool[..., None] * np.array((0.1, 0.5, 0.8), np.float32)

# ---- printed after the light has fallen, so that it is one colour: the edge of the bug's ground, and its name
t.stamp(0, 0, (np.abs(walkd - 14.6) < 0.62) & ((xx + 2 * yy) % 8 < 5) & ~FIT & (dl > 6), C("silk", 0))
text(160, 399, "DEBUG AREA", C("silk", 0), centre=True)

# ================================================================= 5. the case and the keyboard
# The sides are 10 pixels, so the case is said in section: a painted lip standing in the light, the step the lid
# sat in, and the bare steel of the inside, which is the face the ball meets
rim = np.zeros((H, 320), bool)
rim[:CTOP] = True
rim[:, :CX0] = True
rim[:, CX1:] = True
t.stamp(0, 0, rim, C("beige", 3), cover=True)
P(0, 0, 320, 1, C("beige", 5)), P(0, 1, 320, 2, C("beige", 4))
P(0, 0, 1, H, C("beige", 5)), P(1, 2, 2, H, C("beige", 4)), P(319, 0, 320, H, C("beige", 1)), P(318, 1, 319, H, C("beige", 2))
P(6, 7, 7, H, C("beige", 0)), P(CX1 + 3, 7, CX1 + 4, H, C("beige", 0)), P(6, 6, CX1 + 4, 7, C("beige", 0))        # the step
for x0, cs in ((7, (3, 6, 4)), (CX1, (3, 6, 2))):         # the steel: turned to the light, and away from it
    for k, c_ in enumerate(cs):
        P(x0 + k, 7, x0 + k + 1, H, C("wall", c_))
P(7, 7, CX1 + 3, 8, C("wall", 6)), P(8, 8, CX1 + 2, 9, C("wall", 4)), P(9, 9, CX1 + 1, CTOP, C("wall", 2))
for y in range(52, 440, 6):                                # louvres down the right side
    if y % 66 < 42:
        P(315, y, 318, y + 2, C("beige", 0)), P(315, y + 2, 318, y + 3, C("beige", 5))
P(2, 30, 5, 398, C("beige", 0)), P(5, 30, 6, 398, C("beige", 4))                 # the drive's cable, in its channel
for y in range(90, 390, 96):                               # its clips
    P(1, y, 6, y + 5, C("beige", 2)), P(1, y, 6, y + 1, C("beige", 5)), P(1, y + 4, 6, y + 5, C("beige", 0)), P(3, y + 2, 4, y + 3, C("wall", 5))
for y in (424, 500, 560):                                  # lugs the lid screwed down to
    screw(3.4, y, 2.0)
for y in (180, 300, 430):
    P(314, y - 3, 319, y + 4, C("beige", 2)), screw(316.5, y + 0.5, 1.9)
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
    P(x, 2, x + 2, 5, C("beige", 0)), P(x + 2, 2, x + 3, 5, C("beige", 5))
screw(3.6, 4, 2.4), screw(316, 4, 2.4)

# ---- the front of the case, bottom right: a solid thing behind its own rail. The ball rolls on the floor
# to the left of it; nothing of it is under a ball
pw = E.sd_poly(XW, YW, [T(p) for p in PORT])
t.stamp(0, 0, pw < 0, C("beige", 3), cover=True)
t.stamp(0, 0, (pw < 0) & (np.abs(pw + 3.6) < 0.6), C("beige", 1)), t.stamp(0, 0, (pw < 0) & (np.abs(pw + 4.7) < 0.6), C("beige", 5))
P(319, 440, 320, H, C("beige", 1)), P(318, 446, 319, H, C("beige", 2))


def slide_x(y):
    """The slide's edge on a line."""
    return float(np.interp(y, [p[1] for p in SLIDE[:5]], [p[0] for p in SLIDE[:5]]))


for k in range(8):                                         # moulded vents, following the slide
    y = 474 + 5 * k
    xl = int(slide_x(y + 2)) + 9
    if xl < 314:
        P(xl, y, 316, y + 2, C("beige", 0)), P(xl, y + 2, 316, y + 3, C("beige", 6))
# the maker's plate
BDX, BDY = 269, 529
P(BDX - 1, BDY - 1, 316, BDY + 16, C("beige", 1)), P(BDX, BDY, 316, BDY + 16, C("beige", 5)), P(BDX, BDY, 315, BDY + 15, C("chip", 1))
m = E.text_mask("OS8088", F5)
for k, c_ in enumerate(("red", "amber", "gold", "cyan")):  # four stripes, one to a video card
    P(BDX + 2, BDY + 2 + 3 * k, BDX + 7, BDY + 4 + 3 * k, C(c_, (2, 2, 4, 2)[k]))
t.stamp(BDX + 10, BDY + 5, m, BLK), t.stamp(BDX + 9, BDY + 4, m, C("wall", 6))
# TURBO's well, two lights, the lock
TBX, TBY = 230, 549
P(TBX - 1, TBY - 1, TBX + 45, TBY + 17, C("beige", 1)), P(TBX, TBY + 16, TBX + 45, TBY + 17, C("beige", 6)), P(TBX, TBY, TBX + 44, TBY + 16, C("chip", 0))
for i, (c, y) in enumerate((("red", 551), ("gold", 559))):
    P(281, y - 1, 291, y + 4, C("beige", 1)), P(282, y + 3, 291, y + 4, C("beige", 5)), P(282, y, 290, y + 3, C(c, 3))
s_ = bwin([(304, 557)], 9)
q = np.hypot(XM[s_] - 304, YM[s_] - 557 * A)
t.paint(s_, aa(q - 7.4), C("beige", 1)), t.paint(s_, aa(q - 6.2), rc("wall", 0.66 - 0.05 * (XM[s_] - 304 + YM[s_] - 557 * A)))
t.paint(s_, aa(np.abs(q - 4.2) - 0.4), C("wall", 2)), P(303, 553, 305, 561, BLK)
# a drive's face: black, its slot, its lever
FDX0, FDY0, FDX1, FDY1 = 229, 571, 313, 598
P(FDX0 - 1, FDY0 - 1, FDX1 + 1, FDY1 + 1, C("beige", 1)), P(FDX0, FDY1, FDX1 + 1, FDY1 + 1, C("beige", 6)), P(FDX1, FDY0, FDX1 + 1, FDY1, C("beige", 5))
bev(FDX0, FDY0, FDX1, FDY1, "chip", 1, up=1, dn=1)
P(FDX0 + 4, FDY0 + 11, FDX1 - 4, FDY0 + 16, C("chip", 0)), P(FDX0 + 4, FDY0 + 12, FDX1 - 4, FDY0 + 14, BLK), P(FDX0 + 4, FDY0 + 16, FDX1 - 4, FDY0 + 17, C("chip", 3))
bev(FDX0 + 34, FDY0 + 5, FDX0 + 50, FDY0 + 22, "chip", 2, up=1, dn=2), P(FDX0 + 36, FDY0 + 12, FDX0 + 48, FDY0 + 13, C("chip", 0)), P(FDX0 + 36, FDY0 + 13, FDX0 + 48, FDY0 + 14, C("chip", 3))
text(FDX0 + 6, FDY0 + 4, "OS88", C("chip", 3))
for x in range(FDX0 + 56, FDX1 - 5, 3):
    P(x, FDY0 + 4, x + 1, FDY0 + 8, C("chip", 0)), P(x + 1, FDY0 + 4, x + 2, FDY0 + 8, C("chip", 2))

# ---- the keyboard, on the desk in front: flat keys the ball drains over
front_ = t.rgb.copy()
P(CX0, KBY, 226, H, C("beige", 2)), P(CX0, KBY, 226, KBY + 1, C("beige", 5)), P(CX0, KBY + 1, 226, KBY + 2, C("beige", 3))
P(CX0, KBY - 1, 222, KBY, BLK, 0.7)
flat(CX0, KBY - 1, 226, H)
BARX = (110, 212)


def key(x0, y0, x1, y1, s=""):
    P(x0, y0, x1, y1, C("beige", 0)), P(x0, y0, x1 - 1, y1 - 1, C("beige", 3))
    P(x0 + 1, y0, x1 - 2, y1 - 3, C("beige", 5)), P(x0 + 1, y0, x1 - 2, y0 + 1, C("beige", 6)), P(x0 + 1, y0, x0 + 2, y1 - 3, C("beige", 6))
    if s and s in F3 or s.isalnum() and s:
        text((x0 + x1) // 2 - 1, y0 + 2, s, C("beige", 1))


KEYS = []
for row in range(2):
    y0 = KBY + 3 + 11 * row
    for k in range(7):
        x = 11 + 13 * k + 5 * row
        if x + 12 <= BARX[0] - 2:
            KEYS.append((x, y0, x + 12, y0 + 10))
            key(*KEYS[-1], "QWERTYU"[k] if row == 0 else "ASDFGHJ"[k])
key(BARX[0], KBY + 3, BARX[1], KBY + 24)
m = E.up(pw < 0)
t.rgb[m] = front_[m]                                      # it goes under the case's front, not over it

# ================================================================= 6. what the ball meets
# ---- the processor: a ceramic body with a gold rim; its foot is a bell, and out of the bell's roof looks
# the captive ball. Its shaft is a slot of dark glass (flat: the ball in it is a sprite)
sl = mwin(176, 220, SH["x"] + 45, 348)
dcp = shape(WALLS["shaft"], XM[sl], YM[sl])
t.paint(sl, 0.55 * aa(np.roll(np.roll(dcp, 10, 0), 9, 1) - 0.5) * (dcp > 0), BLK)
fx0, fx1 = SH["x"] - SH["half"], SH["x"] + SH["half"]
if TOE:
    q = np.hypot(XM[sl] - TOE[0] - 0.5, YM[sl] - (TOE[1] + 0.5) * A)                       # the pad its bent leg stands on
    t.paint(sl, aa(q - 6.2), BLK), t.paint(sl, aa(q - 5.2), C("gold", 1)), t.paint(sl, aa(np.abs(q - 4.7) - 0.5), C("gold", 2))
for j in range(250, 330, 4):                               # its legs
    for x0, x1 in ((fx0 - 4, fx0), (fx1, fx1 + 4)):
        if TOE and x0 < fx0 and j > SH["foot"] - SH["knee"] - 6:   # (there the package itself runs out: its corner)
            continue
        P(x0, j, x1, j + 2, C("gold", 2)), P(x0, j + 1, x1, j + 2, C("gold", 1))
t.paint(sl, aa(dcp), rq("plum", 0.30 + 0.16 * E.fbm(np.random.default_rng(9), 9, 3)[sl], sl), cover=True)
bell = (xx > fx0) & (xx < fx1) & (yy >= SH["roof"]) & (yy < SH["foot"] + 2) & (SOLID > 0)
t.stamp(0, 0, bell, C("mask", 1)), FIT.__ior__(bell)
PLUM |= shape(WALLS["shaft"], XW, YW) < 0
t.metal(sl, np.maximum(dcp, -dcp - 4.0), ramp="gold", top=0.95, bevel=1.4, ao=0.7)

# ---- the rest: rails and boards, each as thick as the model has it
for n_, w in WALLS.items():
    if n_.startswith("case") or n_ in ("shaft", "fan", "drive foot", "slide", "sling face"):
        continue
    if n_ == "sling":
        SLP = w["pts"]
        s_ = bwin(SLP, 10)
        d = shape(w, XM[s_], YM[s_])
        t.paint(s_, aa(d + 2), C("chip", 0), cover=True)
        dsl = d
        edge = np.abs(d + 1.9) - 1.9
        fa = E.sd_seg(XM[s_], YM[s_], T(SLP[0]), T(SLP[2]))
        t.metal(s_, np.where(fa < 2.05, 9.0, edge), ramp="wall", top=0.90, bevel=1.3, ao=0.7)
        t.metal(s_, np.maximum(fa - w["r"], d), ramp="red", top=0.95, bevel=1.3, ao=0.7)
        SLW = s_
        continue
    pts = w["pts"]
    if n_ == "drive post":
        s_ = bwin(pts, 7)
        t.metal(s_, shape(w, XM[s_], YM[s_]), ramp="beige", top=0.95, bevel=1.3, ao=0.7)
        continue
    if n_ == "tray":                                       # the drive's own plastic, and its shadow on the board
        s_ = bwin(pts, 12)
        t.paint(s_, 0.6 * aa(shape(w, XM[s_] - 4, YM[s_] - 5)) * (XM[s_] > pts[1][0]), BLK)
        t.metal(s_, shape(w, XM[s_], YM[s_]), ramp="beige", top=0.95, bevel=1.5, ao=0.7)
        continue
    s_ = bwin(pts, w["r"] + 7)
    d = shape(w, XM[s_], YM[s_])
    if n_.startswith("card"):
        t.metal(s_, d, ramp="wall", top=0.42, bevel=1.4)
        if len(pts) > 2:                                   # the last one's foot turns out: a duct, in bright steel
            t.metal(s_, E.sd_seg(XM[s_], YM[s_], T(pts[1]), T(pts[2])) - w["r"], ramp="wall", top=0.80, bevel=1.3, ao=0.7)
    else:
        t.metal(s_, d, ramp="wall", top=0.95 if w["r"] < 2 else 0.80, bevel=1.3, ao=0.7)
pts = SLIDE[:6]                                            # the slide's rail, and on down beside the drain
s_ = bwin(pts, 8)
t.metal(s_, E.sd_pline(XM[s_], YM[s_], [T(p) for p in pts]) - WALLS["slide"]["r"], ramp="wall", top=0.95, bevel=1.3, ao=0.7)
w = WALLS["drive foot"]                                    # the drive's near wall: a steel wedge
s_ = bwin(w["pts"], 9)
dft = shape(w, XM[s_], YM[s_])
t.paint(s_, aa(dft) * (XM[s_] >= CX0), rq("wall", 0.30 + 0.10 * lit_of(dft) * (dft > -5), s_), cover=True)
t.metal(s_, np.maximum(dft, -dft - 3.6), ramp="wall", top=0.80, bevel=1.3, ao=0.7)
for b in BUMP:
    s_ = bwin([b], BR + 7)
    q = np.hypot(XM[s_] - b[0], YM[s_] - b[1] * A)
    t.paint(s_, 0.5 * aa(np.hypot(XM[s_] - b[0] - 3, YM[s_] - b[1] * A - 4) - BR), BLK)
    t.metal(s_, np.abs(q - (BR - 0.9)) - 0.9, top=0.9, bevel=1.0, ao=0.7)
# the fan's housing is solid: black inside
sl = mwin(274, 106, 314, 174)
dfn = shape(WALLS["fan"], XM[sl], YM[sl])
ins = XM[sl] < CX1
t.paint(sl, aa(dfn) * ins, rq("wall", np.full(dfn.shape, 0.24), sl), cover=True)
q = np.hypot(XM[sl] - FAN[0], YM[sl] - FAN[1] * A)
t.paint(sl, aa(q - FAN_R - 1.4) * (dfn < 0) * ins, C("wall", 0)), t.paint(sl, aa(q - FAN_R) * (dfn < 0) * ins, C("chip", 0))
t.metal(sl, np.maximum(dfn, -dfn - 4.0), ramp="wall", top=0.80, bevel=1.3, ao=0.7)

# ---- MEMORY: a socket and its pins are art, the chip's body one colour of its own. Under the walls, since the
# board's foot stands over the corner of the last one
CHW, CHH = 8, 3                                            # half of 16 x 6: the ball's own idea of it
for cx, cy in CHIPS:
    x0, x1, y0, y1 = cx - CHW, cx + CHW, cy - CHH, cy + CHH
    P(x0, y0 - 1, x1, y1 + 1, BLK), P(x0, y1 + 1, x1 + 1, y1 + 2, BLK, 0.5)
    for i in range(x0 + 1, x1, 3):                         # the contacts it sits in, or does not
        P(i, y0 - 1, i + 1, y0, C("gold", 4)), P(i, y1, i + 1, y1 + 1, C("gold", 2))
    P(x0, y0, x1, y1, C("chip", 1))
    P(x0, y0, x1, y0 + 1, C("wall", 3)), P(x0, y0, x0 + 1, y1, C("wall", 2))       # the lit edge: chip's or socket's
    P(x0 + 1, cy - 1, x0 + 2, cy + 1, BLK)                  # the notch

under = t.rgb.copy()
t.flush_walls()
m = (XM < 9.5) | (XM > CX1) | (YM < (CTOP - 1) * A) | (E.up(pw) < -3) & (XM < 319)       # the case's plastic keeps its colour beside a wall
t.rgb[m] = under[m]

# ---- the tray, from above: a groove along it with a disk's edge standing in it, and the lip that holds it there
(tx0, ty0), (tx1, ty1) = TRAY
s_ = bwin(TRAY, 6)
at = lambda u: (tx0 + (tx1 - tx0) * u, ty0 + (ty1 - ty0) * u)                              # noqa: E731
t.paint(s_, aa(E.sd_seg(XM[s_], YM[s_], T(at(0.10)), T(at(0.97))) - 0.75), C("beige", 0))
t.paint(s_, aa(E.sd_seg(XM[s_], YM[s_], T(at(0.20)), T(at(0.86))) - 0.6), C("blue", 2))
t.paint(s_, aa(E.sd_seg(XM[s_], YM[s_], T(at(0.42)), T(at(0.58))) - 0.6), C("wall", 5))    # (its shutter)
# ---- the package's corner: a leg of it, bent out and soldered down; a score where it leaves the body
if TOE:
    s_ = mwin(TOE[0] - 3, SH["foot"] - SH["knee"] - 4, fx0 + 8, TOE[1] + 3)
    q = shape(WALLS["shaft"], XM[s_], YM[s_])
    t.paint(s_, aa(q + 1.5) * (YM[s_] > (SH["foot"] - SH["knee"] - 1) * A + (XM[s_] - fx0) * 0.6), C("gold", 3))
    for k in range(3):
        P(fx0 + 1 + k, SH["foot"] - SH["knee"] - 1 + 2 * k, fx0 + 3 + k, SH["foot"] - SH["knee"] + 2 * k, C("gold", 1))

# ---- the drive's wedge: its plate and two screws
text(15, 440, "A", C("wall", 5)), P(21, 440, 27, 441, C("wall", 3)), P(21, 442, 25, 443, C("wall", 3))

# ---- the boards in the cage, each seen edge on: bracket, parts one side, chips the other, gold at the foot
CARDC = ["blue", "red", "cyan", "amber", "violet"]
for i, (x, r_) in enumerate(zip(CARDX, CARDC)):
    y0, y1 = CY0, int(B_["slot_foot"][i])
    n = len(E.R[r_]) - 1
    P(x - 1, y0, x + 1, y1, C(r_, n - 1)), P(x, y0, x + 1, y1, C(r_, max(0, n - 2)))
    P(x - 2, y0, x - 1, y1, C("wall", 5)), P(x + 1, y0, x + 2, y1, C("wall", 1))                      # its two lit edges
    for j, y in enumerate(range(y0 + 5, y1 - 16, 9)):
        h = (6, 4, 6, 3)[(i + j) % 4]
        P(x, y, x + 1, y + h, C("chip", 1)), P(x, y, x + 1, y + 1, C("chip", 3))
        P(x - 1, y + 1, x, y + 4, C("gold", 4) if (i + j) % 3 else C("wall", 6)), P(x - 1, y + 5, x, y + 7, C(r_, n))
    P(x - 3, y0 - 2, x + 3, y0 + 1, C("wall", 5)), P(x - 3, y0 - 2, x + 3, y0 - 1, C("wall", 6)), P(x - 3, y0 + 1, x + 3, y0 + 2, C("wall", 1))
    for y in range(y1 - 13, y1 - 1, 2):
        P(x - 1, y, x + 1, y + 1, C("gold", 5)), P(x - 1, y + 1, x + 1, y + 2, C("gold", 1))
for i, x in enumerate(SLOTS):                              # what goes in which slot
    x0, x1 = x - 14 if i else 10, x + 13
    P(x0, 47, x1, 56, C("chip", 1)), P(x0, 47, x1, 48, C("chip", 2)), P(x0, 55, x1, 56, BLK)
    text((x0 + x1) // 2, 49, SLOT_NAMES[i], C("silk", 2), centre=True)

# ---- the slingshot's plastic
t.paint(SLW, aa(dsl + 5.2), rq("blue", 0.70 + 0.030 * dsl, SLW), cover=True)
t.paint(SLW, aa(np.abs(dsl + 5.2) - 0.5) * (dsl < 0), C("blue", 0))

# ---- capacitor bumpers: a can, its scored top
for b in BUMP:
    s_ = bwin([b], BR + 2)
    X, Y = XM[s_] - b[0], YM[s_] - b[1] * A
    q = np.hypot(X, Y)
    t.paint(s_, aa(q - (BR - 1.9)), C("chip", 0), cover=True)
    t.paint(s_, aa(q - 6.6), rq("wall", 0.62 - 0.30 * (X + Y) / 9.0, s_), cover=True)
    t.paint(s_, aa(np.abs(q - 6.6) - 0.5), C("wall", 6))

# ---- inside the processor, left: a ledge of gold fingers, bond wires, a lit die
DX0, DY0, DX1, DY1 = fx0 + 9, 253, fx0 + 24, 305
wires = []
P(DX0 - 1, DY0 - 1, DX1 + 1, DY1 + 1, BLK), P(DX0, DY0, DX1, DY1, C("violet", 0))
P(DX0, DY0, DX1, DY0 + 1, C("violet", 2)), P(DX0, DY0, DX0 + 1, DY1, C("violet", 2))
for y in range(DY0 + 2, DY1 - 1, 4):
    yo = 250 + int((y - DY0) * 1.08)
    P(fx0 + 3, yo, fx0 + 5, yo + 2, C("gold", 3)), P(DX0 + 1, y, DX0 + 2, y + 2, C("gold", 4))
    wires.append(((DX0 + 1.5, y + 0.8), (fx0 + 4, yo + 0.8)))
for x in range(DX0 + 2, DX1, 3):
    yo = 230 + (CPX - x) * 16 / 35.0 + 5.5
    P(x, yo - 1, x + 2, yo + 1, C("gold", 3)), P(x, DY0 + 1, x + 2, DY0 + 2, C("gold", 4))
    wires.append(((x + 0.8, DY0 + 1), (x + 0.8, yo)))
for a_, b_ in wires:
    ws = bwin([a_, b_], 4)
    t.paint(ws, 0.75 * aa(E.sd_seg(XM[ws] - 0.8, YM[ws] - 1.6, T(a_), T(b_)) - 0.4), BLK)
for a_, b_ in wires:
    ws = bwin([a_, b_], 3)
    t.paint(ws, aa(E.sd_seg(XM[ws], YM[ws], T(a_), T(b_)) - 0.42), C("gold", 4))
BLOCKS = [(3, 4, 13, 14, "rom", "blue"), (3, 16, 7, 27, "path", "cyan"), (9, 16, 13, 23, "logic", "violet"), (9, 25, 13, 34, "ram", "cyan"),
          (3, 29, 7, 40, "ram", "blue"), (9, 36, 13, 41, "bar", "gold"), (3, 43, 13, 50, "ram", "violet")]
WINDOWS = np.zeros((H, 320), bool)
STREET = np.zeros((H, 320), bool)
STREET[DY0 + 3:DY1 - 1, DX0 + 2:DX1 - 1] = True
for bx0, by0, bx1, by1, kind, ramp in BLOCKS:
    x0, x1, y0, y1 = bx0 + DX0, bx1 + DX0, by0 + DY0, by1 + DY0
    STREET[y0:y1, x0:x1] = False
    P(x0, y0, x1, y1, C(ramp, 0)), P(x0, y0, x1, y0 + 1, C(ramp, 1)), P(x0, y0, x0 + 1, y1, C(ramp, 1))
    for y in range(y0 + 1, y1 - 1):
        for x in range(x0 + 1, x1 - 1):
            lit = kind == "rom" and (x - x0) % 2 and (y - y0) % 2 or kind == "ram" and (y - y0) % 2 or \
                kind == "path" and (x - x0) % 2 or kind == "logic" and rng.random() < 0.6 or kind == "bar"
            if lit:
                P(x, y, x + 1, y + 1, C(ramp, 2 if kind == "bar" or rng.random() < 0.3 else 1))
                WINDOWS[y, x] = kind != "bar" and rng.random() < 0.55
# ---- the shaft: dark glass from the bell's roof to the captive ball's highest place, and its lip
SX0, SX1 = CPX - 9, CPX + 9
SY0, SY1 = int(PCT - 8 / A - 1), int(SH["roof"])
P(SX0 - 1, SY0 - 1, SX1 + 1, SY1, C("gold", 1)), P(SX0, SY0, SX1, SY1, C("chip", 0))
P(SX0, SY1 - 1, SX1, SY1, C("gold", 1))                    # the lip: what a ball meets when the captive one is up

# ==================================================================== 7. the free runs
# WAKES says which card starts each; HELD is what it shows until then (KART.md has the table). A held trace
# is one plain colour from end to end: a packet that stands still would look like a fault
cov = t.cover_w()
free = cov < 0.35
lab = t.lab
MASK = RAMPS[1][1]
tc, tc2 = MASK[4], MASK[5]                                # an unlit trace; one of the main bus's
WAKES, HELD, ALSO = {}, {}, {}
CY, GR, RD, AM, WH, YE = (120, 236, 255), (110, 255, 150), (255, 78, 60), (255, 178, 44), (244, 246, 255), (255, 232, 120)
BL, VI = (96, 116, 255), (214, 118, 255)
LUM = lambda c: c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11                           # noqa: E731


def fr_cycle(cols, turn=1):
    return K.rotate(cols, turn)


def ripple_cols(n, stops, power=3.0):
    return [K.grad(stops, (0.5 + 0.5 * math.cos(TWOPI * (k + 0.5) / n)) ** power) for k in range(n)]


def free_run(name, frames, ms, wakes, held, shows):
    """wakes: (card, level) or None for a run that moves from the start. held: its colours until then."""
    n = len(frames[0])
    WAKES[name], HELD[name], ALSO[name] = wakes, [tuple(held)] * n if not isinstance(held, list) else held, shows
    return t.run(name, n, frames, ms=ms)


rP = free_run("packet", fr_cycle(K.pulse(6, [tc2, (0, 84, 104), (40, 176, 200), (214, 252, 255)], width=0.66)), 70, None, tc2,
              "the main bus: packets from the slots down into the processor")
rA = free_run("rippleA", fr_cycle(ripple_cols(6, [tc, (36, 96, 66), (92, 172, 112), (186, 240, 170)], 2.4)), 110, ("VIDEO", 1), tc,
              "the traces above and round the processor: ripples going out from it")
rB = free_run("rippleB", fr_cycle(ripple_cols(6, [tc, (24, 92, 84), (56, 160, 146), (150, 236, 214)], 2.4)), 130, ("VIDEO", 1), tc,
              "the traces of the lower board, the same, slower and bluer; in four colours sparse, one cyan piece in six")
rS = free_run("sound", fr_cycle(ripple_cols(4, [tc, (110, 44, 40), (232, 112, 84)], 2.0)), 125, ("SOUND", 1), tc,
              "the wires round the speaker: rings going out from it")
rD = free_run("disk", fr_cycle(ripple_cols(4, [tc, (112, 74, 20), (236, 178, 66)], 2.0)), 95, ("DISK", 1), tc,
              "the wires round the drive, and the light on the disk as it turns")
rM = free_run("mem", fr_cycle(K.pulse(4, [(17, 36, 62), (0, 92, 114), (60, 188, 212), (226, 252, 255)], width=0.80)), 90, ("MEMORY", 1), (24, 48, 74),
              "the lines between the banks of memory")
START = dict(packet=(rP, 6, 7.0), rippleA=(rA, 6, 13.0), rippleB=(rB, 6, 13.0), sound=(rS, 4, 11.0), disk=(rD, 4, 11.0), mem=(rM, 4, 8.0))
occl = FIT | (walkd < 16) | FZ


def put(ys, xs, idx, over=False):
    ok = free[ys, xs] & (lab[ys, xs] == 0) & (over | ~occl[ys, xs])
    lab[ys[ok], xs[ok]] = np.broadcast_to(np.asarray(idx), ys.shape)[ok]


def dot2(x, y, i):
    """A 2 x 2 light, on open floor only."""
    if free[y:y + 2, x:x + 2].all() and not (FIT | FZ)[y:y + 2, x:x + 2].any():
        t.stamp(x - 1, y - 1, np.ones((4, 4), bool), BLK, a=0.55)
        lab[y - 1:y + 3, x - 1:x + 3] = np.where(lab[y - 1:y + 3, x - 1:x + 3] > 0, 0, 0)
        lab[y:y + 2, x:x + 2] = i


COVERED = np.zeros((H, 320), bool)                         # parts stand on traces
for ys, xs, s, run in TR:
    if run:
        i0, n, cell = START[run]
        # only where the trace itself is still what one sees
        px_ = t.rgb[ys * 2, xs * 2]
        put(ys, xs, i0 + (np.floor(s / cell).astype(int) % n), over=run == "mem")
for k, (x, y) in enumerate(VIAS):                          # the vias a ripple passes light with it
    r_ = whose(x, y)
    if k % 3 == 0 and free[y, x] and not occl[y, x]:
        i0, n, cell = START[r_]
        lab[y, x] = i0 + int(math.hypot(x - SRC[r_][0], (y - SRC[r_][1]) * A) / cell) % n

# ---- each slot's guide lines, running down between the boards: the main bus begins here
for i, x in enumerate(SLOTS):
    ys = np.arange(58, CY1 + 1)
    for sx in (-12, 11):
        put(ys, np.full(len(ys), x + sx), rP + (ys * A / 7.0).astype(int) % 6)

# ---- the wind
FLOOR = tuple(int(v) for v in MASK[2])
rWd = free_run("wind", fr_cycle(K.pulse(5, [FLOOR, (30, 76, 80), (92, 150, 160), (206, 236, 240)], width=0.78)), 65, ("TURBO", 1),
               [MASK[4], MASK[2], MASK[2], MASK[4], MASK[4]], "the lines of air out of the fan")
for k, ln in WIND:
    for x, y, d in ln:
        if free[y, x] and not FIT[y, x] and (d + k * 17) % 61 < 52:                # each line breaks off and begins again
            i = rWd + int((d + k * 11) / 6.0) % 5
            lab[y, x] = i
            if k % 3 == 1 and d < 60 and free[y + 1, x]:
                lab[y + 1, x] = i


# ---- lights along the slide, the memory's roof and the inlane: a chase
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


rCs = free_run("chase", fr_cycle([(255, 236, 170), (150, 92, 30), (52, 40, 22)]), 150, ("SOUND", 3), (26, 38, 30),
               "lights down the slide, the memory's roof and the inlane, in step with the drums")
chase(SLIDE[:5], -6.5, rCs, 3, step=8)
chase(WALLS["roof"]["pts"], 6.0, rCs, 3, step=8, skip=8)
chase(WALLS["lane"]["pts"], 6.0, rCs, 3, step=8, skip=8)

# ---- the die: streets that carry a beat (always), windows that come and go (VIDEO 3)
rK = free_run("core", fr_cycle(ripple_cols(6, [(30, 18, 34), (120, 62, 18), (240, 150, 40), (255, 248, 200)], 2.2)), 95, None, (60, 36, 26),
              "the die's streets: a beat up from the shaft's foot")
wcol = [(255, 226, 140), (150, 232, 246), (255, 130, 90)]
wfr = [[K.lerp((26, 22, 52), wcol[k], 0.12 + 0.88 * (0.5 + 0.5 * math.sin(TWOPI * (f / 18 * (1 + k % 3) + k * 0.37))) ** 1.4)
        for k in range(3)] for f in range(18)]
rW = free_run("city", wfr, 140, ("VIDEO", 3), (56, 50, 92), "the die's windows, in three colours")
ys, xs = np.nonzero(WINDOWS)
lab[ys, xs] = rW + rng.integers(0, 3, len(ys))
q = np.hypot(XW - CPX, YW - 312 * A)
ys, xs = np.nonzero(STREET & ~WINDOWS)
lab[ys, xs] = rK + (np.floor(q[ys, xs] / 6.0).astype(int) % 6)

# ---- the fan: seven blades, half of them in the opening. It turns from the start, because it blows from the start
fanc = [(12, 13, 18), (28, 30, 40), (62, 68, 84), (112, 120, 138), (150, 158, 176), (52, 56, 70)]
rF = free_run("fan", fr_cycle(fanc), 60, None, (40, 44, 56), "the fan's blades")
sl = wwin(276, 108, 312, 172)
X, Y = XW[sl] - FAN[0], YW[sl] - FAN[1] * A
q, th = np.hypot(X, Y), np.arctan2(Y, X)
inside_f = (shape(WALLS["fan"], XW[sl], YW[sl]) < -4.6) & (XW[sl] < CX1)
m = (q > 7.4) & (q < FAN_R - 0.6) & inside_f
t.label(sl, m, rF + (np.floor((7 * th / TWOPI - 0.05 * q) * 6).astype(int) % 6))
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
s_ = mwin(296, 126, CX1, 154)
q = np.hypot(XM[s_] - FAN[0], YM[s_] - FAN[1] * A)
t.paint(s_, aa(q - 8.0), BLK), t.paint(s_, aa(q - 7.2), rc("chip", 0.75)), t.paint(s_, aa(q - 5.0), C("beige", 4))
P(307, 138, CX1, 139, C("red", 2)), P(307, 140, CX1, 141, C("beige", 2))
lab[wwin(296, 126, CX1, 154)][np.hypot(XW[wwin(296, 126, CX1, 154)] - FAN[0], YW[wwin(296, 126, CX1, 154)] - FAN[1] * A) < 8.0] = 0

# ---- the bus's data: packets both ways along the ribbon
RIBG = (100, 108, 126)
rRb = free_run("ribbon", fr_cycle([K.grad([RIBG, (70, 170, 200), (200, 248, 255)], max(0.0, 1 - (5 - k) / 3.2)) for k in range(6)]), 75, None, RIBG,
               "the ribbon the ball rides: packets both ways")
clear = np.zeros(320, bool)
clear[9:PLX - 1] = True
for x in CARDX:
    clear[x - 5:x + 7] = False
for j, y in enumerate(range(RY0 + 5, RY1 - 1, 4)):
    for x in np.nonzero(clear)[0]:                         # single strands: the clear ones between carry the grey
        if any(abs(x - s) < 7 and RY1 - 10 < y for s in SLOTS):
            continue
        u = x + 23 * j
        lab[y, x] = rRb + (u // 7 if j % 2 else -(u // 7)) % 6


# ---- the charge: the cans' scored tops, a ring, and the ring's light on the floor
def charge_idle(f, n=16):
    b = [0.5 + 0.5 * math.cos(TWOPI * (f / n - k / 4.0)) for k in range(3)]
    return [K.grad([(80, 34, 10), (214, 110, 22), (255, 214, 110), (255, 246, 200)], 0.15 + 0.75 * v) for v in b[:2]] + \
        [K.lerp(MASK[1], (120, 90, 34), 0.75 * max(0.0, math.cos(TWOPI * (f / n - 0.6))))]


rG = free_run("charge", [charge_idle(f) for f in range(16)], 95, ("SOUND", 2), [(112, 52, 14), (146, 72, 18), MASK[1]],
              "the capacitors' tops and rings, and their light on the floor")
qa = np.min([np.hypot(XW - b[0], YW - b[1] * A) for b in BUMP], 0)
lab[(qa >= 7.2) & (qa < BR - 1.7)] = rG + 1
for b in BUMP:
    for k in range(-3, 4):
        lab[b[1] + int(round(k * 0.85)), b[0] + k] = rG
        lab[b[1] - int(round(k * 0.85)), b[0] + k] = rG
m = (qa > BR + 1.2) & (qa < BR + 4.4) & free & ((xx + yy) % 2 == 0) & ~FIT
lab[m] = rG + 2
sx_, sy_ = [int(round(sum(p[k] for p in SLP) / 3.0)) for k in (0, 1)]                # the slingshot's bolt, from the same charge
bolt = np.array([[c == "1" for c in r] for r in ("00011", "00110", "01100", "11111", "00110", "01100", "01000")])
lab[sy_ - 5:sy_ + 2, sx_ - 4:sx_ + 1][bolt] = rG + 1

# ==================================================================== 8. the lamps: what the game writes
# A lens is one colour of its own, and is made round by art that does not change: a bezel, a glint on its upper left. Its HALO is a chequer of the SAME colour on the floor round it: lit, it
# glows; out, its colour is nearly the floor's. So every lamp has a core and a halo and none pays for two
def lens(sl, d, idx, rim=1.2, bezel=1.1, halo=2.8, glint=True, on=None):
    f_ = free[sl] if on is None else on[sl]
    gy, gx = np.gradient(d.astype(np.float32), A, 1.0)
    sd = gx * 0.55 + gy * 0.83
    core_, r_, bz = d < 0, (d >= 0) & (d < rim), (d >= rim) & (d < rim + bezel)
    x, y = sl[1].start, sl[0].start
    if halo:                                               # close to, a chequer; further off, one in four
        h_ = d - rim - bezel
        h_ = (h_ >= 0) & ((h_ < 1.0) & ((xx[sl] + yy[sl]) % 2 == 0) | (h_ < halo) & (xx[sl] % 2 == 0) & (yy[sl] % 2 == 0)) & f_
        t.label(sl, h_, idx)
    lab[sl][(core_ | r_ | bz) & f_] = 0
    t.stamp(x, y, r_ & f_, BLK)
    t.stamp(x, y, bz & (sd < 0) & f_, C("wall", 3)), t.stamp(x, y, bz & (sd >= 0) & f_, C("chip", 1))
    t.label(sl, core_ & f_, idx)
    if glint:
        gl = core_ & (d > -2.1) & (d <= -0.9) & (sd < -0.72) & f_
        lab[sl][gl] = 0
        t.stamp(x, y, gl, C("silk", 2))


def lamp_circ(p, r, idx, **o):
    sl = bwin([p], r + 7, "w")
    lens(sl, E.sd_circle(XW[sl], YW[sl], T(p), r), idx, **o)


def lamp_box(p, hw, hh, idx, word=None, rad=1.5, **o):
    sl = wwin(p[0] - hw - 6, p[1] - hh - 6, p[0] + hw + 6, p[1] + hh + 6)
    d = E.sd_box(XW[sl], YW[sl], p[0] - hw + rad, (p[1] - hh) * A + rad, p[0] + hw - rad, (p[1] + hh) * A - rad) - rad
    lens(sl, d, idx, **o)
    if word:
        m_ = E.text_mask(word)
        x, y = int(round(p[0] - m_.shape[1] / 2.0)), int(round(p[1] - 2.5))
        t.stamp(x, y, m_, BLK)
        lab[y:y + 5, x:x + m_.shape[1]][m_] = 0


def lamp_arrow(p, u, ln, wd, idx, **o):
    c = T(p)
    un = math.hypot(*u)
    ux, uy = u[0] / un, u[1] / un
    pts = [(c[0] + ux * ln / 2, c[1] + uy * ln / 2),
           (c[0] - ux * ln / 2 - uy * wd / 2, c[1] - uy * ln / 2 + ux * wd / 2),
           (c[0] - ux * ln / 6, c[1] - uy * ln / 6),
           (c[0] - ux * ln / 2 + uy * wd / 2, c[1] - uy * ln / 2 - ux * wd / 2)]
    sl = bwin([p], max(ln, wd) / 2 + 7, "w")
    lens(sl, E.sd_poly(XW[sl], YW[sl], pts), idx, **o)


def chase_pat(n, on=1):
    return [[1.0 if k == f else 0.0 for k in range(n)] for f in range(n)]


def breathe(n=14, lo=0.15):
    return [[lo + (1 - lo) * (0.5 + 0.5 * math.cos(TWOPI * f / n))] for f in range(n)]


NOTE = {}


def lamps(name, n, on, off=None, pattern=None, ms=120, what=""):
    NOTE[name] = what
    return t.lamprun(name, n, on, off, pattern, ms)


# ---- MEMORY: 24 chips
CHIP_ON, CHIP_OFF = (74, 76, 94), (6, 9, 13)
pat = []
for f in range(16):
    fr = [1.0] * 24
    for j, (c_, ph_) in enumerate(((21, 0), (18, 3), (10, 6), (5, 9), (19, 11))):
        fr[c_] = 0.0 if (f - ph_) % 16 < 7 else 1.0
    fr[22] = 0.0
    pat.append(fr)
rCh = lamps("chips", 24, CHIP_ON, CHIP_OFF, pat, 340, "a chip: in its socket, or knocked out. 0-7 the top bank, left to right. Back to front of MEMORY 2: a refresh passes")
for n_, (cx, cy) in enumerate(CHIPS):
    x0, x1, y0, y1 = cx - CHW, cx + CHW, cy - CHH, cy + CHH
    f_ = free[y0 - 1:y1 + 2, x0:x1]
    lab[y0 - 1:y1 + 2, x0:x1][f_] = 0
    v, f_ = lab[y0 + 1:y1 - 1, x0 + 1:x1 - 1], free[y0 + 1:y1 - 1, x0 + 1:x1 - 1]
    v[f_] = rCh + n_
    lab[cy - 1:cy + 1, x0 + 1] = 0
    P(x1 - 2, y1 - 2, x1 - 1, y1 - 1, C("chip", 0))
    lab[y1 - 2, x1 - 2] = 0
# the board's name, in tubes of light: what is counted here
rMk = lamps("mem640", 1, (255, 214, 96), (74, 50, 20), breathe(16, 0.3), 110, "the 640K sign: lit from MEMORY 3, and at 640K OK")
m = E.scale_mask(E.text_mask("640K", F5), 2, 2)
NX, NY = 21, 237
P(NX - 3, NY - 3, NX + m.shape[1] + 3, NY + m.shape[0] + 3, C("navy", 0)), P(NX - 3, NY - 3, NX + m.shape[1] + 3, NY - 2, C("navy", 2))
lab[NY - 3:NY + m.shape[0] + 3, NX - 3:NX + m.shape[1] + 3] = 0
t.stamp(NX + 1, NY + 1, m, BLK)
lab[NY:NY + m.shape[0], NX:NX + m.shape[1]][m] = rMk
text(NX + m.shape[1] // 2, NY + 18, "MEMORY BOARD", C("silk", 1), centre=True)

# ---- the ball as light: start-up from the keyboard, and the drive's load up the case's edge
n = 8
pat = [[max(0.0, 1 - abs(f - 3 - k) * 0.45) if f - 3 - k <= 0 else max(0.0, 1 - (f - 3 - k) * 0.22) for k in range(n)] for f in range(22)]
rLn = lamps("launch", n, (255, 244, 176), (16, 52, 36), pat, 110, "the start-up line, keyboard (0) to bus (7)")
dlw, slw = E.pline_st(XW, YW, LP)
SLN = slw[RY1 + 4, int(LAUNCH[5][0])]                      # its length as far as the plug: from there the ribbon has it
kl = np.clip((slw / SLN * n).astype(int), 0, n - 1)
m = (dlw < TW - 0.9) & free & ~FIT
lab[m] = (rLn + kl)[m]
m = (dlw >= TW - 0.9) & (dlw < TW + 1.3) & free & ~FIT
lab[m] = 0                                                 # its edges, plated in short lengths, stay clean of the rest
m &= dlw < TW + 0.1
t.stamp(0, 0, m & (np.mod(slw, 8) < 6.0), C("mask", 5)), t.stamp(0, 0, m & (np.mod(slw, 8) >= 6.0), C("mask", 2))
WT = B_["wait"]
sl = wwin(WT[0] - 11, WT[1] - 11, WT[0] + 12, WT[1] + 9)
q = np.hypot(XW[sl] - WT[0], YW[sl] - WT[1] * A)           # the pad the ball waits on
t.stamp(sl[1].start, sl[0].start, (q < 9.6), BLK), t.stamp(sl[1].start, sl[0].start, (q < 8.8), C("gold", 2)), t.stamp(sl[1].start, sl[0].start, (q < 7.0), C("mask", 0))
lab[sl][q < 9.6] = 0
lab[sl][(q < 5.6) & (q > 3.6)] = rLn
n = 4
pat = [[max(0.0, 1 - abs(f - 1 - k) * 0.6) for k in range(n)] for f in range(14)]
rLd = lamps("load", n, (120, 240, 255), (58, 46, 38), pat, 150, "the drive's cable, drive (0) to bus (3). From DISK 2 it idles: a slow beat upward")
dqw, sqw = E.pline_st(XW, YW, LQ)
m = (xx < 5) & (xx > 1) & (yy > 30)
for y in range(90, 390, 96):
    m[y:y + 5] = False
kq = np.clip((sqw / sqw.max() * n).astype(int), 0, n - 1)
P(1, 25, 6, 31, C("chip", 2)), P(1, 25, 6, 26, C("chip", 3)), P(1, 392, 6, 404, C("chip", 2)), P(1, 392, 6, 393, C("chip", 3)), P(2, 398, 5, 399, C("gold", 4))
lab[m & (yy < 390)] = (rLd + kq)[m & (yy < 390)]

# ---- the slots: which card is wanted, and how good a one is fitted
CARDL = [BL, RD, CY, AM, VI]
BAYF = tuple(int(v * 0.55) for v in MASK[1])
rWa = lamps("want", 5, YE, None, [[(0.35 + 0.65 * (0.5 + 0.5 * math.cos(TWOPI * f / 8))) if k == (f // 16) % 5 else 0.0
                                   for k in range(5)] for f in range(80)], 90, "the lit slot: its arrow (0 VIDEO .. 4 TURBO)")
fit_ = (1, 2, 0, 1, 0)
rCa = lamps("cards", 15, [CARDL[i // 3] for i in range(15)], None,
            [[1.0 if (i % 3) < fit_[i // 3] or (i % 3) == fit_[i // 3] and (f + i // 3 * 2) % 8 < 4 else 0.0 for i in range(15)]
             for f in range(8)], 240, "slot x 3 + level - 1: the level lamps, bottom to top")
rBy = lamps("bay", 5, [(26, 34, 96), (92, 20, 16), (18, 78, 88), (92, 60, 8), (70, 26, 92)], BAYF,
            [[(0.33 * fit_[k] + 0.2 * (0.5 + 0.5 * math.cos(TWOPI * f / 8))) for k in range(5)] for f in range(8)], 160,
            "the light in a slot: a third for each level fitted, and it swells with the arrow while the slot is wanted")
GY0, GY1 = B_["gate"]
for i, x in enumerate(SLOTS):
    ys_, xs_ = np.mgrid[57:CY1, x - 9:x + 11]             # the light on the bay's floor
    put(ys_.ravel(), xs_.ravel(), np.full(ys_.size, rBy + i))
    for lv in range(3):
        lamp_box((x, 89 - 11 * lv), 7.5, 3.4, rCa + 3 * i + lv, rad=1.0, halo=0)
    lamp_arrow((x, 111), (0, -1), 24, 19, rWa + i, halo=0)

# ---- the parts: a resistor each, on their tape
PTC = (255, 206, 120)
rPt = lamps("parts", 9, PTC, (50, 43, 38), [[1.0 if k < f % 11 else 0.0 for k in range(9)] for f in range(11)], 260,
            "parts in hand, 0 to 9, from the left")
for i, x in enumerate(TPX):
    y0, y1 = TAPE[1] + 3, TAPE[3] - 3
    P(x, y0 - 1, x + 1, y1 + 1, C("wall", 1))              # its leads, held by the paper
    P(x - 3, y0 + 1, x + 4, y1 - 1, BLK)
    lab[y0 + 1:y1 - 1, x - 3:x + 4] = rPt + i
    for xb, c_ in ((x - 1, ("red", 1)), (x + 1, ("blue", 1))):                      # two bands, and its round ends
        P(xb, y0 + 1, xb + 1, y1 - 1, C(*c_))
        lab[y0 + 1:y1 - 1, xb] = 0
    for yb in (y0 + 1, y1 - 2):
        P(x - 3, yb, x - 2, yb + 1, C("chip", 0)), P(x + 3, yb, x + 4, yb + 1, C("chip", 0))
        lab[yb, x - 3] = lab[yb, x + 3] = 0

# ---- the processor's five steps: words beside the shaft, and marks on both its edges
OPC = [GR, CY, BL, AM, RD]
OPW = ("NOP", "ADD", "MUL", "JMP", "HLT")
rOp = lamps("op", 5, OPC, [K.lerp((14, 14, 20), c, 0.30) if c != BL else (24, 28, 92) for c in OPC],
            [[1.0 if k <= (0, 1, 2, 3, 4, 4, 3, 2, 1, 0, -1, -1)[f] else 0.0 for k in range(5)] for f in range(12)], 170,
            "how high the captive ball went: 0 NOP .. 4 HLT")
OPX = fx1 - 14
INCPU = (xx > SX1 + 1) & (xx < fx1 - 1)
STEP = (PCR - PCT) / 5.0
for k, w_ in enumerate(OPW):
    lamp_box((OPX, 300.5 - 11.4 * k), 8.0, 4.4, rOp + k, word=w_, rad=1.0, halo=0, glint=False, on=INCPU)
    ya, yb = int(round(PCR - STEP * (k + 1))) + 1, min(int(round(PCR - STEP * k)), SY1 - 1)
    for x in (SX0, SX1 - 1):
        P(x, ya, x + 1, yb, BLK)
        lab[ya:yb, x] = rOp + k
# in the gable, an extra ball
rEx = lamps("extra", 1, (255, 246, 190), (58, 40, 18), breathe(12, 0.0), 90, "HLT is lit for an extra ball")
star = np.array([[c == "1" for c in r] for r in ("0001000", "0001000", "0111110", "1111111", "0111110", "0110110", "0100010")])
P(CPX - 7, 235, CPX + 7, 242, C("plum", 0))
t.stamp(CPX - 3, 236, star[1:], BLK)
lab[235:241, CPX - 3:CPX + 4][star[1:]] = rEx

# ---- the thermometer
HT = [K.grad([(60, 200, 255), (110, 255, 150), (255, 214, 70), (255, 120, 40), (255, 50, 40)], k / 6.0) for k in range(7)]
rHt = lamps("heat", 7, HT, [K.lerp((4, 4, 8), c, 0.13) for c in HT], [[1.0 if k < abs((f % 12) - 6) + 1 else 0.0 for k in range(7)] for f in range(12)], 260,
            "Turbo's heat, from the bottom")
for k in range(7):
    y1 = HY1 - HCELL * k
    P(HX - 3, y1 - HCELL + 1, HX + 3, y1, C("chip", 0))
    lab[y1 - HCELL + 1:y1, HX - 3:HX + 3] = rHt + k
    P(HX - 2, y1 - HCELL + 2, HX - 1, y1 - 2, C("wall", 3))
    lab[y1 - HCELL + 2:y1 - 2, HX - 2] = 0

# ---- the drive lit; its programs; the system disk
rDv = lamps("drive", 1, GR, None, breathe(12, 0.2), 90, "the drive is lit: its arrow, and the light on the case's own drive")
lamp_arrow((52, 373), (-1, 0), 16, 15, rDv, halo=1.0, rim=0.8, bezel=1.0, glint=False)
lamp_arrow(INTO, (0, 1), 10, 12, rDv, halo=0, rim=0.8, bezel=1.0, glint=False)          # and one down into its mouth
lab[366:382, :44] = np.where(lab[366:382, :44] == rDv, 0, lab[366:382, :44])            # not over the door
P(FDX1 - 12, FDY0 + 19, FDX1 - 4, FDY0 + 23, BLK), lab.__setitem__((slice(FDY0 + 20, FDY0 + 22), slice(FDX1 - 11, FDX1 - 5)), rDv)
PRC = [RD, CY, GR, AM, VI]
rPr = lamps("prog", 5, PRC, None, [[1.0 if k < f // 3 or k == f // 3 and f % 3 == 0 else 0.0 for k in range(5)] for f in range(18)], 220,
            "the programs, 0 DEBUG .. 4 SAVER: lit when run, blinking while it runs")
for i in range(5):
    lamp_box((48, PRY + 1.5 + 9 * i), 2.6, 2.5, rPr + i, rad=1.0, halo=0, bezel=0, glint=False)
rBo = lamps("boot", 1, WH, (44, 44, 54), breathe(10, 0.0), 90, "the SYSTEM DISK is in the drive's mouth: BOOT is lit")
lab[429:438, 46:88] = 0
P(46, 429, 88, 438, BLK)
lab[430:437, 47:87] = rBo
m_ = E.text_mask("BOOT DISK")
t.stamp(67 - m_.shape[1] // 2, 431, m_, BLK), lab.__setitem__((slice(431, 436), slice(67 - m_.shape[1] // 2, 67 - m_.shape[1] // 2 + m_.shape[1])),
                                                               np.where(m_, 0, rBo))

# ---- the light on the disk as it turns: along two of its grooves, from the drive's own run
sl = wwin(8, 370, dx1, 432)
X, Y = XW[sl] - DSK[0], YW[sl] - DSK[1] * A
q, th = np.hypot(X, Y), np.arctan2(Y, X)
m = ((np.abs(q - 8.6) < 0.62) | (np.abs(q - 12.0) < 0.62)) & (yy[sl] < 417)
t.label(sl, m & free[sl], rD + np.floor((2 * th / TWOPI) % 1 * 4).astype(int) % 4)

# ---- the big red switch: its paddle, I and O
rSw = lamps("switch", 1, (255, 60, 44), (104, 16, 18), breathe(16, 0.1), 90, "the kickback is lit")
x0, y0, x1, y1 = SWX0 + 3, SWY0 + 1, SWX1 - 2, SWY1
P(x0, y0, x1, y1, C("red", 1)), lab.__setitem__((slice(y0, y1), slice(x0, x1)), rSw)
ymid = (y0 + y1) // 2
for ya, c_ in ((y0, ("red", 3)), (ymid, ("red", 0)), (y1 - 1, ("red", 0))):
    P(x0, ya, x1, ya + 1, C(*c_)), lab.__setitem__((ya, slice(x0, x1)), 0)
xm = (x0 + x1) // 2
marks = [(0, 3 + k) for k in range(4)] + [(0, 10), (1, 10), (-1, 11), (2, 11), (-1, 12), (2, 12), (0, 13), (1, 13)]
for dx, dy in marks:
    P(xm + dx, y0 + dy, xm + dx + 1, y0 + dy + 1, BLK), lab.__setitem__((y0 + dy, xm + dx), 0)

# ---- turbo's button; the keyboard's bar, and the light round it
rTu = lamps("turbo", 1, AM, (92, 64, 34), [[1.0]] * 10 + [[0.0]] * 10, 300, "Turbo is in")
P(TBX + 1, TBY + 1, TBX + 43, TBY + 15, C("beige", 5)), P(TBX + 2, TBY + 2, TBX + 43, TBY + 15, C("amber", 0))
lab[TBY + 2:TBY + 14, TBX + 2:TBX + 42] = rTu
m_ = E.text_mask("TURBO", F5)
x = TBX + 22 - m_.shape[1] // 2
t.stamp(x, TBY + 5, m_, BLK), lab.__setitem__((slice(TBY + 5, TBY + 12), slice(x, x + m_.shape[1])), np.where(m_, 0, rTu))
rAny = lamps("anykey", 1, YE, (122, 100, 56), breathe(14, 0.0), 90, "waiting for a key")
bx0, bx1, by0, by1 = BARX[0] + 3, BARX[1] - 4, KBY + 6, KBY + 20
P(bx0, by0, bx1, by1, C("gold", 4)), lab.__setitem__((slice(by0, by1), slice(bx0, bx1)), rAny)
NUB = B_["nub"]                                           # the pointing stick stands in the bar's middle: the words part for it
BARW = [("PRESS ANY KEY", (bx0 + bx1) // 2)] if not NUB else [("PRESS", (bx0 + int(NUB[0][0]) - 4) // 2), ("ANY KEY", (int(NUB[0][0]) + 6 + bx1) // 2)]
for s_, x in BARW:
    m_ = E.text_mask(s_, F5)
    x -= m_.shape[1] // 2
    t.stamp(x, by0 + 4, m_, C("beige", 0)), lab.__setitem__((slice(by0 + 4, by0 + 11), slice(x, x + m_.shape[1])), np.where(m_, 0, rAny))
if NUB:
    (nx_, ny_), nr = NUB
    s_ = bwin([NUB[0]], nr + 3)
    q = np.hypot(XM[s_] - nx_, YM[s_] - ny_ * A)
    t.paint(s_, aa(q - nr - 1.6), BLK), t.paint(s_, aa(q - nr), C("red", 2), cover=True)
    t.paint(s_, aa(np.hypot(XM[s_] - nx_ + 0.6, YM[s_] - ny_ * A + 0.8) - nr * 0.45), C("red", 3))
    lab[np.hypot(XW - nx_, YW - ny_ * A) < nr + 1.6] = 0
rSv = lamps("save", 1, GR, (54, 62, 44), breathe(8, 0.1), 80, "the ball save: a line of light round the bar, and two on the board above")
for x0, y0, x1, y1 in ((bx0 - 1, by0 - 2, bx1 + 1, by0 - 1), (bx0 - 1, by1 + 1, bx1 + 1, by1 + 2), (bx0 - 2, by0 - 1, bx0 - 1, by1 + 1), (bx1 + 1, by0 - 1, bx1 + 2, by1 + 1)):
    lab[y0:y1, x0:x1] = rSv
P(bx0 - 1, by0 - 1, bx1 + 1, by0, C("beige", 0)), P(bx0 - 1, by1, bx1 + 1, by1 + 1, C("beige", 0))

# ---- the speaker's cone: three rings with dark rolls between them
rSp = lamps("speaker", 3, (236, 208, 160), (74, 60, 52), [[max(0.0, 1 - abs((f % 12) - 2 * k) * 0.5) for k in range(3)] for f in range(24)], 80,
            "the cone, from the middle out: lit in turn when it throws the ball; steady at a third from SOUND 1")
sl = bwin([SPK], SPK_R, "w")
q = np.hypot(XW[sl] - SPK[0], YW[sl] - SPK[1] * A)
for k, (a, b) in enumerate([(u * SPK_R / 15.0, v * SPK_R / 15.0) for u, v in ((4.0, 5.9), (7.0, 8.9), (10.0, 11.9))]):   # (of one 15 across)
    t.label(sl, (q >= a) & (q < b), rSp + k)
s_ = bwin([SPK], 7)
X, Y = XM[s_] - SPK[0], YM[s_] - SPK[1] * A
t.paint(s_, aa(np.hypot(X, Y) - 3.6), rc("chip", 0.66 - 0.08 * (X + Y)))
P(SPK[0] - 2, SPK[1] - 2, SPK[0], SPK[1] - 1, C("wall", 4))

# ==================================================================== 9. the displays
d1 = K.dots()
K.dot_text(d1, 32, 2, "READY", 15, font=dict(F5), centre=True)
d1[11, 2:62] = 4
K.dot_text(d1, 32, 15, "PRESS ANY KEY", 9, centre=True)
d2 = K.dots()
parts = [E.text_mask(c, F5) for c in "128,640"]
x = (64 - sum(p.shape[1] + 1 for p in parts) + 1) // 2
for p in parts:
    d2[1:8, x:x + p.shape[1]][p] = 15
    x += p.shape[1] + 1
d2[10, 2:62] = 4
K.dot_text(d2, 2, 14, "BALL 2", 11), K.dot_text(d2, 39, 14, "4.77M", 11)
t.display(D1[0], D1[1], [d1], ms=420)
t.display(D2[0], D2[1], [d2], ms=420)
SAMPLE = {(d["x"], d["y"]): d["frames"][0] for d in t.leds2}
for x, y in (D1, D2):                                      # the plate itself has them dark: the game writes the dots
    lab[y:y + 48, x:x + 128] = K.LED0
t.flipcols = dict(body=[E.tidx("wall", k) for k in (2, 3, 4, 5, 6)], rubber=E.tidx("red", 3))

# ==================================================================== 10. the card states
def dim(c, f, tint=(1, 1, 1)):
    return tuple(c[k] * f * tint[k] for k in range(3))


CGA = [(0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)]
EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
       (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85),
       (255, 255, 255)]
MONO = [K.grad([(0, 4, 1), (4, 46, 14), (18, 124, 38), (70, 220, 90), (190, 255, 180)], k / 11.0) for k in range(12)]
# Four colours by BRIGHTNESS, 32 steps of it, so that whatever the game writes reads: what is dark is
# black, a chip in its socket or a dull lamp magenta, a lamp cyan, a bright one white. The card's own
# four come through it unchanged, so the art's 64 can still be chosen by hand.
CGALUM = [CGA[0]] * 11 + [CGA[2]] * 13 + [CGA[1]] * 5 + [CGA[3]] * 3
GREY = [(255 * ((k + 0.5) / 12) ** 1.25,) * 3 for k in range(12)]                # the grey that MONO's step k is made of
ART = [c for _n, cs in RAMPS for c in cs]
FREE = [n_ for n_ in t.runs if n_ in WAKES]
CARDS = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"]


def authored(card, table):
    return [card[k] for n_, cs in RAMPS for k in table[n_]]


def poster(name, steps):
    """A free run in a card's own colours: steps is [(brightness below which, colour), ...]."""
    r = t.runs[name]
    return [[tuple(next(c for lim, c in steps if LUM(q_) < lim)) for q_ in fr] for fr in r["frames"]], r["ms"]


PROG = {s_: {n_: (t.runs[n_]["frames"], t.runs[n_]["ms"]) for n_ in FREE} for s_ in ("mono", "cga", "ega", "vga", "turbo", "boot")}
HOLD_ = {s_: {n_: HELD[n_] for n_ in FREE} for s_ in PROG}
ARTS = {}

# ---- MONO: twelve greens, and the board said in few of them. This is the plain machine, and stays plain
ARTS["mono"] = authored(GREY, {
    "black": [0], "mask": [0, 1, 1, 1, 2, 3, 3, 4], "chip": [0, 1, 2, 4], "wall": [2, 3, 5, 7, 8, 9, 11],
    "beige": [1, 2, 4, 5, 6, 7, 8], "gold": [1, 2, 3, 5, 8, 9], "plum": [1, 1, 2, 2, 3, 4], "red": [1, 3, 5, 7],
    "cyan": [1, 2, 4, 7], "amber": [1, 3, 5, 8], "blue": [1, 1, 3, 6], "silk": [2, 4, 7], "navy": [1, 1, 2],
    "violet": [1, 2, 4]})
for n_ in ("rippleA", "rippleB", "sound", "disk"):
    HOLD_["mono"][n_] = [GREY[2]] * t.runs[n_]["n"]
HOLD_["mono"]["mem"] = [GREY[2]] * 4
HOLD_["mono"]["wind"] = [GREY[2], GREY[1], GREY[1], GREY[2], GREY[2]]
HOLD_["mono"]["chase"] = [GREY[2]] * 3
HOLD_["mono"]["charge"] = [GREY[4], GREY[5], GREY[1]]
HOLD_["mono"]["city"] = [GREY[2]] * 3

# ---- CGA: black, cyan, magenta and white
K0, KC, KM, KW = CGA
ARTS["cga"] = authored(CGA, {
    "black": [0], "mask": [0, 0, 0, 0, 0, 1, 1, 1], "chip": [0, 0, 0, 1], "wall": [0, 0, 1, 1, 1, 3, 3],
    "beige": [0, 0, 2, 2, 3, 3, 3], "gold": [0, 0, 2, 2, 3, 3], "plum": [0, 0, 0, 2, 2, 3], "red": [0, 0, 2, 2],
    "cyan": [0, 0, 1, 1], "amber": [0, 0, 2, 3], "blue": [0, 0, 1, 1], "silk": [0, 1, 3], "navy": [0, 0, 1],
    "violet": [0, 2, 2]})
for n_, st in dict(rippleA=[(108, K0), (184, KC), (999, KW)], rippleB=[(104, K0), (176, KC), (999, KW)], sound=[(70, K0), (999, KM)],
                   disk=[(90, K0), (999, KM)], packet=[(70, K0), (190, KC), (999, KW)], mem=[(70, K0), (190, KC), (999, KW)],
                   wind=[(90, K0), (180, KC), (999, KW)], core=[(60, K0), (190, KM), (999, KW)], city=[(90, K0), (150, KM), (190, KC), (999, KW)],
                   fan=[(60, K0), (130, KC), (999, KW)], ribbon=[(125, K0), (200, KC), (999, KW)], chase=[(80, K0), (200, KM), (999, KW)]).items():
    PROG["cga"][n_] = poster(n_, st)
# The owner: four colours is "missing a bit in the wires area, lower", and the others are fine. So the lower
# board wakes with VIDEO 1 and not 2, but thinly there - one cyan piece in six, slower, no white - and its
# brighter still traces ("mask" 6) are drawn. No other state's colours change by this.
PROG["cga"]["rippleB"] = ([[KC if k == f else K0 for k in range(6)] for f in range(6)], 210)
PROG["cga"]["charge"] = ([[c if k < 2 else K0 if LUM(c) < 50 else KM for k, c in enumerate(fr)] for fr in t.runs["charge"]["frames"]], 95)
for n_ in FREE:
    HOLD_["cga"][n_] = [K0] * t.runs[n_]["n"]
HOLD_["cga"]["charge"], HOLD_["cga"]["city"] = [KM, KM, K0], [KM, K0, K0]

# ---- EGA: the sixteen fixed colours
DG, DB, BR_, DR_, DGY = EGA[2], EGA[1], EGA[6], EGA[4], EGA[8]
ARTS["ega"] = authored(EGA, {
    "black": [0], "mask": [0, 0, 0, 0, 0, 2, 2, 10], "chip": [0, 0, 8, 8], "wall": [0, 8, 8, 7, 7, 15, 15],
    "beige": [0, 6, 6, 7, 7, 15, 15], "gold": [0, 6, 6, 14, 14, 15], "plum": [0, 0, 5, 5, 13, 15], "red": [0, 4, 4, 12],
    "cyan": [0, 3, 3, 11], "amber": [0, 6, 12, 14], "blue": [0, 1, 9, 9], "silk": [2, 7, 15], "navy": [1, 1, 9],
    "violet": [1, 1, 9]})
for n_, st in dict(rippleA=[(108, DG), (184, EGA[10]), (999, EGA[15])], rippleB=[(104, EGA[3]), (176, EGA[11]), (999, EGA[15])],
                   sound=[(70, DR_), (999, EGA[12])], disk=[(90, BR_), (999, EGA[14])],
                   packet=[(62, DB), (120, EGA[3]), (200, EGA[11]), (999, EGA[15])], mem=[(62, DB), (120, EGA[3]), (200, EGA[11]), (999, EGA[15])],
                   wind=[(60, K0), (100, DGY), (180, EGA[11]), (999, EGA[15])], ribbon=[(125, EGA[7]), (200, EGA[9]), (999, EGA[11])]).items():
    PROG["ega"][n_] = poster(n_, st)
for n_ in ("rippleA", "rippleB", "sound", "disk"):
    HOLD_["ega"][n_] = [DGY if False else K0] * t.runs[n_]["n"]
HOLD_["ega"]["mem"], HOLD_["ega"]["wind"], HOLD_["ega"]["chase"] = [DGY] * 4, [K0] * 5, [K0] * 3
HOLD_["ega"]["charge"], HOLD_["ega"]["city"] = [BR_, BR_, K0], [DB, K0, DB]

REMAP = dict(mono=("lum", MONO), cga=("lum", CGALUM), ega=("nearest", EGA), vga=None, turbo=None, boot=None)

# ---- TURBO: over whatever the VIDEO card can show, faster and hotter. In 256 colours the processor glows
hotart = {"plum": [(34, 8, 10), (66, 14, 12), (112, 28, 16), (164, 54, 22), (214, 98, 38), (255, 176, 96)],
          "violet": [(70, 14, 20), (148, 40, 24), (236, 112, 44)]}
ARTS["turbo"] = [c for n_, cs in RAMPS for c in hotart.get(n_, cs)]
for n_ in FREE:
    PROG["turbo"][n_] = (t.runs[n_]["frames"], int(t.runs[n_]["ms"] * 0.6))
PROG["turbo"]["rippleA"] = (fr_cycle(ripple_cols(6, [tc, (92, 60, 20), (226, 112, 26), (255, 226, 130)], 2.0)), 66)
PROG["turbo"]["core"] = (fr_cycle(ripple_cols(6, [(70, 12, 6), (190, 48, 10), (255, 150, 40), (255, 255, 230)], 1.4)), 48)
PROG["turbo"]["city"] = ([[K.lerp((120, 24, 8), (255, 240, 170), 0.5 + 0.5 * math.sin(TWOPI * (f / 18 * (1 + k % 3) + k * 0.37)))
                          for k in range(3)] for f in range(18)], 70)

# ---- BOOT: the machine is up. The board turns the blue of a screen that has come on, and everything runs white and gold
bootart = {"mask": [(3, 5, 20), (6, 10, 34), (9, 16, 50), (13, 24, 68), (24, 42, 98), (36, 64, 130), (66, 104, 176), (120, 160, 220)],
           "navy": [(20, 10, 40), (30, 16, 58), (52, 30, 88)]}
ARTS["boot"] = [c for n_, cs in RAMPS for c in bootart.get(n_, cs)]
BT = bootart["mask"]
for n_, st in dict(rippleA=[BT[4], (92, 120, 200), (190, 214, 255), (255, 255, 255)], rippleB=[BT[4], (120, 100, 90), (236, 190, 90), (255, 250, 210)],
                   sound=[BT[4], (180, 70, 130), (255, 170, 220)], disk=[BT[4], (60, 150, 110), (170, 255, 200)]).items():
    n = t.runs[n_]["n"]
    PROG["boot"][n_] = (fr_cycle(ripple_cols(n, st, 1.8)), int(t.runs[n_]["ms"] * 0.75))
PROG["boot"]["wind"] = (fr_cycle(K.pulse(5, [BT[2], (40, 70, 130), (120, 160, 230), (230, 240, 255)], width=0.78)), 60)
PROG["boot"]["charge"] = ([c[:2] + [K.lerp(BT[1], (150, 120, 60), LUM(c[2]) / 90.0)] for c in ([charge_idle(f) for f in range(16)])], 60)


# ---- what is awake, and what the lamps say, in a given state of the machine
def awake(n_, lv):
    w = WAKES[n_]
    return w is None or lv[w[0]] >= w[1]


def level(lv, card, k):
    return lv[card] >= k


def programs(vid, lv, turbo=False):
    """Every free run's (frames, ms) for a video state and card levels: the build-up, in one function.
    The second and third levels of a card also change the pace of what moves already."""
    p = PROG["turbo" if turbo and vid == "vga" else vid]
    out_ = {}
    for n_ in FREE:
        fr, ms = p[n_]
        if not awake(n_, lv):
            fr, ms = [HOLD_[vid][n_]], 500
        elif n_ in ("packet", "core") and level(lv, "TURBO", 2) or n_ == "fan" and level(lv, "TURBO", 3):
            ms = int(ms * 0.75)
        if turbo and vid != "vga":
            ms = int(ms * 0.6)
        out_[n_] = (fr, max(28, ms))
    return out_


def lampstate(name, vals, ms=500):
    """vals: a list of frames of brightnesses for a lamp run."""
    r = t.runs[name]
    return [[K.lerp(r["off"][k], r["on"][k], v[k]) for k in range(r["n"])] for v in vals], ms


def one(n, *k):
    return [1.0 if i in k else 0.0 for i in range(n)]


def playing(lv, want, parts, prog, now, out_chips=(), op=0, heat=0, turbo=0, drive=0, switch=1, boot=0, extra=0, save=0, key=0, mem=0):
    """The lamps as the game would have them."""
    lvl = [lv[c] for c in CARDS]
    sw = [0.35 + 0.65 * (0.5 + 0.5 * math.cos(TWOPI * f / 8)) for f in range(8)]
    d = dict(cards=lampstate("cards", [[1.0 if i % 3 < lvl[i // 3] else 0.0 for i in range(15)]]),
             want=lampstate("want", [[s if k == want or want == 9 else 0.0 for k in range(5)] for s in sw], 90),
             bay=lampstate("bay", [[min(1.0, lvl[k] / 3.0 + (0.45 * s if k == want or want == 9 else 0)) for k in range(5)] for s in sw], 90),
             parts=lampstate("parts", [[1.0 if k < parts else 0.0 for k in range(9)]]),
             prog=lampstate("prog", [[1.0 if k in prog or k == now and f < 3 else 0.0 for k in range(5)] for f in range(5)], 90),
             op=lampstate("op", [[1.0 if k <= op else 0.0 for k in range(5)]]),
             heat=lampstate("heat", [[1.0 if k < heat else 0.0 for k in range(7)]]),
             chips=lampstate("chips", [[0.0 if k in out_chips else 1.0 for k in range(24)]]),
             launch=lampstate("launch", [[0.0] * 8]), load=lampstate("load", [[0.0] * 4]),
             speaker=lampstate("speaker", [[0.33 if lv["SOUND"] else 0.0] * 3]))
    for n_, v in dict(turbo=turbo, drive=drive, switch=switch, boot=boot, extra=extra, save=save, anykey=key, mem640=mem).items():
        d[n_] = (t.runs[n_]["frames"], t.runs[n_]["ms"]) if v == 2 else lampstate(n_, [[float(v)]])
    if lv["MEMORY"] >= 2:                                  # MEMORY 2: a refresh goes through the bank, chip by chip
        on = t.runs["chips"]["on"][0]
        d["chips"] = ([[CHIP_OFF if k in out_chips else K.lerp(on, (150, 156, 184), max(0.0, 1 - abs(k % 8 - (f - 2)) * 0.5)) for k in range(24)]
                       for f in range(20)], 90)
    if lv["DISK"] >= 2:                                    # DISK 2: the cable idles
        d["load"] = lampstate("load", [[0.55 if k == f else 0.0 for k in range(4)] for f in range(9)], 170)
    return d


def lv(*a):
    return dict(zip(CARDS, a))


STATES = {
    "mono": (lv(0, 0, 0, 0, 0), dict(want=7, parts=0, prog=(), now=9, op=-1, key=2)),
    "cga": (lv(1, 1, 0, 0, 0), dict(want=2, parts=2, prog=(), now=9, out_chips=(3, 9, 17), op=0)),
    "ega": (lv(2, 2, 1, 1, 1), dict(want=1, parts=4, prog=(), now=0, out_chips=(3, 9, 10, 17, 22), op=1, drive=1)),
    "vga": (lv(3, 3, 3, 3, 3), dict(want=7, parts=0, prog=(0, 1, 2), now=3, out_chips=(1, 5, 14, 22), op=2, drive=1, mem=1)),
}
t.scene("mono", "MONO: where it starts", "One green tube, no cards. The bus, its packets, the die and the fan move; nothing else.",
        remap=REMAP["mono"], art=ARTS["mono"], runs={**programs("mono", STATES["mono"][0]), **playing(STATES["mono"][0], **STATES["mono"][1])})
t.scene("cga", "CGA: four colours", "VIDEO 1, SOUND 1: the upper board wakes, the lower one thinly, and the speaker's wires.",
        remap=REMAP["cga"], art=ARTS["cga"], runs={**programs("cga", STATES["cga"][0]), **playing(STATES["cga"][0], **STATES["cga"][1])})
t.scene("ega", "EGA: sixteen colours", "VIDEO 2, SOUND 2, and one each of the rest: the lower board in full, the capacitors, the memory, the drive, the wind.",
        remap=REMAP["ega"], art=ARTS["ega"], runs={**programs("ega", STATES["ega"][0]), **playing(STATES["ega"][0], **STATES["ega"][1])})
t.scene("vga", "VGA: 256 colours", "Every card at 3: everything there is, moving.",
        runs={**programs("vga", STATES["vga"][0]), **playing(STATES["vga"][0], **STATES["vga"][1])})


# ---- POST: power on. The clock's first edges go out along the traces, and the memory is counted
def moon(c, f=0.34):
    l_ = LUM(c)
    return K.lerp((0, 0, 0), K.lerp(c, (l_ * 0.62, l_ * 0.86, l_ * 1.10), 0.72), f)


def cold_ripple(n, lo, stops, span, frames=30):
    return [[K.grad([lo] + stops, max(0.0, 1 - min((f * 0.5 - k) % n if f * 0.5 < n + 3 else 99, 99) / span)) for k in range(n)]
            for f in range(frames)]


def dark(names, f=0.40):
    return {n_: ([[dim(c, f, (0.8, 0.95, 1.1)) for c in t.runs[n_]["off"]]], 500) for n_ in names}


LAMPS = [n_ for n_ in t.runs if n_ not in FREE]
flatm = {n_: ([[moon(c) for c in HELD[n_]]], 500) for n_ in FREE}
t.scene("post", "POST: power on, 1981", "The first ball's cold start: a pulse goes out along the wires and the memory is counted.",
        art=[moon(c) for c in ART], runs={**flatm, **dark(LAMPS),
        "packet": (cold_ripple(6, moon(tc2), [(14, 60, 64), (90, 190, 180), (226, 255, 250)], 3.4), 90),
        "rippleA": (cold_ripple(6, moon(tc), [(14, 60, 64), (90, 190, 180), (226, 255, 250)], 3.0), 120),
        "core": (cold_ripple(6, (8, 7, 14), [(60, 34, 20), (220, 150, 60), (255, 246, 210)], 3.0), 90),
        "fan": (fr_cycle([moon(c) for c in fanc]), 160),
        "chips": ([[moon(CHIP_ON if k < f % 26 else CHIP_OFF) if k != f % 26 else (150, 190, 180) for k in range(24)] for f in range(26)], 50),
        "launch": (t.runs["launch"]["frames"], 60), "anykey": (t.runs["anykey"]["frames"], 110)})

# ---- TURBO, over 256 colours
hs = playing(STATES["vga"][0], **dict(STATES["vga"][1], turbo=1, heat=5, op=3))
hs["heat"] = lampstate("heat", [[1.0 if k < 5 else (0.5 if k == 5 and f else 0.0) for k in range(7)] for f in range(2)], 220)
t.scene("turbo", "TURBO: 10 MHz", "The button is in: everything half as fast again, and the processor glows.",
        art=ARTS["turbo"], runs={**programs("vga", STATES["vga"][0], turbo=True), **hs})

# ---- SCREEN SAVER: the lights are out; what is touched lights (here a can, a slot, two chips and the speaker have been)
SVD = 0.30
sv = {n_: ([[moon(c, SVD) for c in HELD[n_]]], 500) for n_ in FREE}
SVART = [moon(c, 0.62 if n_ == "wall" else 0.50 if n_ in ("gold", "red") else SVD) for n_, cs in RAMPS for c in cs]
sl_off = dark(LAMPS, 0.45)
sl_off["chips"] = ([[moon(CHIP_ON, 0.5) if k not in (4, 12) else (190, 200, 240) for k in range(24)]], 500)
sl_off["cards"] = ([[t.runs["cards"]["on"][k] if k // 3 == 1 else dim(t.runs["cards"]["off"][k], 0.45) for k in range(15)]], 500)
sl_off["bay"] = ([[t.runs["bay"]["on"][k] if k == 1 else dim(BAYF, 0.5) for k in range(5)]], 500)
sl_off["speaker"] = lampstate("speaker", [[max(0.0, 1 - abs(f - 2 * k) * 0.35) for k in range(3)] for f in range(10)], 90)
sl_off["launch"] = ([[moon(c, SVD) for c in t.runs["launch"]["off"]]], 500)
sl_off["prog"] = lampstate("prog", [[1.0 if k == 4 and f < 3 else 0.0 for k in range(5)] for f in range(5)], 90)
sv["charge"] = ([charge_idle(0)] + [[K.lerp((26, 16, 12), c, 0.9 ** f) for c in charge_idle(0)] for f in range(12)], 90)
t.scene("saver", "SCREEN SAVER", "Dark, the rails in moonlight; whatever is touched lights, and fades.", art=SVART, runs={**sv, **sl_off})

# ---- PARITY CHECK 1: the tilt. Mono at once, every lamp out, every run stopped; one chip blinks, the bad one
pr = {n_: ([[GREY[1] if LUM(c) < 60 else GREY[2] for c in HELD[n_]]], 500) for n_ in FREE}
pr.update({n_: ([[GREY[1]] * t.runs[n_]["n"]], 500) for n_ in LAMPS})
pr["chips"] = ([[GREY[10] if k == 13 and f else GREY[2] for k in range(24)] for f in range(2)], 280)
pr["bay"] = ([[GREY[0]] * 5], 500)
t.scene("parity", "PARITY CHECK 1", "The tilt: mono, the lamps out, nothing moves but the chip that failed.", remap=REMAP["mono"],
        art=[GREY[max(0, int(round(k * 0.7)))] for k in [min(range(12), key=lambda j: abs(GREY[j][0] - c[0])) for c in ARTS["mono"]]], runs=pr)

# ---- BOOT: the finale
bt = playing(STATES["vga"][0], **dict(STATES["vga"][1], want=9, prog=(0, 1, 2, 3, 4), now=9, out_chips=(), op=4, turbo=1, boot=2, save=2, mem=2, parts=9))
bt["op"] = lampstate("op", [[0.3 + 0.7 * (0.5 + 0.5 * math.cos(TWOPI * (f / 10 - k / 5.0))) for k in range(5)] for f in range(10)], 80)
bt["parts"] = lampstate("parts", [[0.3 + 0.7 * (0.5 + 0.5 * math.cos(TWOPI * (f / 9 - k / 9.0))) for k in range(9)] for f in range(9)], 80)
bt["chips"] = ([[K.lerp((60, 66, 100), (240, 246, 255), max(0.0, 1 - abs((k % 8) + (k // 8) * 1.5 - f) * 0.4)) for k in range(24)] for f in range(14)], 70)
bt["heat"] = lampstate("heat", [[1.0 if (k + f) % 7 < 4 else 0.15 for k in range(7)] for f in range(7)], 90)
bt["launch"] = ([[(20, 36, 84)] * 8], 500)
bt["load"] = (t.runs["load"]["frames"], 100)
t.scene("boot", "BOOT: os8088", "The finale: the board turns screen blue, every slot and every program is lit, the bank runs in waves.",
        art=ARTS["boot"], runs={**programs("boot", STATES["vga"][0]), **bt})


# ==================================================================== 11. one-shots
def bump_(x, w):
    return max(0.0, 1 - abs(x) / w)


def shot(name, fn, n, ms):
    """n frames for a run: fn(k 0..1, f 0..1, the colour it has now)."""
    b0 = t.runs[name]["frames"][0]
    return ([[fn(k / len(b0), f / n, b0[k]) for k in range(len(b0))] for f in range(n)], ms)


t.event("hit", "Bumper hit", {
    "charge": shot("charge", lambda k, f, c: K.lerp(c, (255, 252, 230) if k < 0.6 else (255, 176, 52), bump_(f * 1.6 - k * 0.6 - 0.02, 0.35)), 24, 34),
    "wind": shot("wind", lambda k, f, c: K.lerp(c, (255, 226, 150), bump_(f * 1.7 - k - 0.1, 0.3)), 24, 34),
    "packet": shot("packet", lambda k, f, c: K.lerp(c, (255, 255, 255), bump_(f * 1.7 - k - 0.25, 0.3)), 24, 34),
}, "A ring of charge out of the struck can, across the wind and away down the bus.")


def alarm(k, f, c):
    p = 0.5 - 0.5 * math.cos(TWOPI * 3 * f)                # three swells, no strobe
    red = K.grad([(34, 4, 6), (170, 16, 18), (255, 70, 50), (255, 190, 160)], 0.30 + 0.45 * p + 0.25 * LUM(c) / 255)
    return K.lerp(c, red, min(1.0, f * 8, (1 - f) * 6) * (0.35 + 0.65 * p))


t.event("parity", "Parity error", {n_: shot(n_, alarm, 40, 42) for n_ in ("rippleA", "rippleB", "packet", "mem", "sound", "disk", "cards", "want", "charge", "city", "op", "core")},
        "The tilt's first moment: red through every trace, three swells, and the scene after it is `parity`.")


def sweep(off, w=0.34):
    def fn(k, f, c):
        x = f * 3.1 - off * 1.75 - 0.55 * k
        return K.lerp(K.lerp(c, (255, 214, 110), bump_(x - 0.10, w)), (255, 255, 255), bump_(x, w * 0.6))
    return fn


t.event("upgrade", "A card is fitted", {n_: shot(n_, sweep(o), 60, 36) for n_, o in (
    ("ribbon", 0.0), ("cards", 0.08), ("want", 0.15), ("bay", 0.12), ("parts", 0.22), ("charge", 0.30), ("wind", 0.35), ("packet", 0.38), ("rippleA", 0.45),
    ("mem", 0.52), ("city", 0.42), ("core", 0.45), ("op", 0.50), ("sound", 0.65), ("speaker", 0.70), ("disk", 0.82), ("prog", 0.80), ("rippleB", 0.88),
    ("switch", 1.05), ("anykey", 1.25))},
    "Light runs down the table from the bus to the keyboard; when it has passed, what the card woke is awake.")

t.event("halt", "HLT", {"op": lampstate("op", [[1.0, 1.0, 1.0, 1.0, float(f % 2 == 0)] for f in range(12)], 140)},
        "Everything else stops on the frame it is on (k640-build.json's `halt`); a page that cannot freeze shows only the word.")

# HALT: HLT stops the machine. Nothing is written but this
HALT = dict(seconds=1.67, freeze=FREE + [n_ for n_ in LAMPS if n_ not in ("op", "extra")],
            writes=dict(op="HLT (4) goes on and off, 140 ms each; 0-3 stay lit", extra="as it was, or lit when the ball is won"),
            how="stop every run where it is and write no colour but op's until the clip ends; then all go on from the same step")

t.view("CAGE", 0), t.view("MEMORY", 180), t.view("PANEL", 340), t.view("KEYS", 400)

# ==================================================================== 12. out
def hx(cols):
    return "".join("%02x%02x%02x" % tuple(E.dac(c)) for c in np.clip(np.array(cols, np.float32), 0, 255))


def through(vid, cols):
    a = np.array(cols, np.float32)
    return K.remap(a, *REMAP[vid]) if REMAP[vid] else a


def build_json():
    runs_ = {}
    for n_ in FREE:
        w = WAKES[n_]
        runs_[n_] = dict(start=t.runs[n_]["start"], n=t.runs[n_]["n"], wakes=w and dict(card=w[0], level=w[1]), shows=ALSO[n_],
                         before={v: hx(through(v, HOLD_[v][n_])) for v in ("mono", "cga", "ega", "vga")} if w else None,
                         after={v: dict(ms=PROG[v][n_][1], frames=[hx(through(v, f)) for f in PROG[v][n_][0]])
                                for v in ("mono", "cga", "ega", "vga", "turbo", "boot")})
    also = [dict(card="MEMORY", level=2, run="chips", does="a refresh passes along the banks: a chip in place brightens as it goes by, 20 steps of 90 ms"),
            dict(card="MEMORY", level=3, run="mem640", does="the 640K sign is lit"),
            dict(card="DISK", level=2, run="load", does="the drive's cable idles: one segment at 0.55, 9 steps of 170 ms, 5 of them dark"),
            dict(card="DISK", level=3, run="drive", does="the drive is always lit"),
            dict(card="TURBO", level=2, run="packet core", does="ms x 0.75"),
            dict(card="TURBO", level=3, run="fan", does="ms x 0.75"),
            dict(card="SOUND", level=1, run="speaker", does="the cone at a third, not dark")]
    lamps_ = {n_: dict(start=t.runs[n_]["start"], n=t.runs[n_]["n"], what=NOTE[n_],
                       **{v: dict(on=hx(through(v, t.runs[n_]["on"])), off=hx(through(v, t.runs[n_]["off"]))) for v in ("mono", "cga", "ega", "vga")})
              for n_ in LAMPS}
    return dict(about="640K's visual build-up. A free run shows `before` until its card is at `level`, then `after` in the video state "
                      "(VIDEO 0-3 = mono cga ega vga; turbo and boot are vga's). Colours are rrggbb, already in the card's own.",
                video=["mono", "cga", "ega", "vga"], runs=runs_, more=also, lamps=lamps_, halt=HALT,
                art={v: hx(through(v, ARTS.get(v, ART))) for v in ("mono", "cga", "ega", "vga", "turbo", "boot")})


def ground(idx):
    """The places where another file's sprites go: their boxes, and what the picture has there."""
    F = B_["flippers"]
    out_ = []

    def box(name, x0, y0, x1, y1, note=""):
        x0, y0, x1, y1 = [int(round(v)) for v in (x0, y0, x1, y1)]
        a = idx[max(0, y0):y1, max(0, x0):x1]
        v, c = np.unique(a, return_counts=True)
        out_.append(dict(name=name, box=[int(max(0, x0)), int(max(0, y0)), int(x1), int(y1)], colours=len(v),
                         runs=sorted({n_ for n_, r in t.runs.items() if ((v >= r["start"]) & (v < r["start"] + r["n"])).any()}),
                         most="%d%% is index %d" % (round(100 * c.max() / a.size), v[c.argmax()]), note=note))
    for n_, (pv, tp) in F.items():
        ln = math.hypot(tp[0] - pv[0], (tp[1] - pv[1]) * A)
        a0, sg = math.atan2((tp[1] - pv[1]) * A, tp[0] - pv[0]), -1 if tp[0] > pv[0] else 1
        ps = [(pv[0] + ln * math.cos(a0 + sg * TWOPI * B_["swing"][n_] / 1024 * k / 8), pv[1] + ln * math.sin(a0 + sg * TWOPI * B_["swing"][n_] / 1024 * k / 8) / A)
              for k in range(9)] + [pv]
        box("flipper " + n_, int(min(p[0] for p in ps) - 7), int(min(p[1] for p in ps) - 6), int(max(p[0] for p in ps) + 8), int(max(p[1] for p in ps) + 7),
            "the box round its whole sweep. Within 9 pixels of the sweep itself nothing moves" + (" but the start-up line" if n_ == "middle" else ""))
    for k, (x, y) in enumerate(BUG):
        box("bug %d" % k, x - 10, y - 8, x + 10, y + 8, "holes at 5 x 4, one step lighter than the floor" + ("; the start-up line crosses it" if k in (7, 8, 12) else ""))
    dd = DR["door"]
    box("drive door", dd[0][0] - 3, 366, dd[0][0] + 3, 434, "black: draw the shut door here; open, there is nothing")
    box("disk slot", 9, 372, dd[0][0] - 3, 417, "a disk slides in from the right over the turntable, centre %s" % (DSK,))
    box("big red switch", SWX0 + 3, SWY0 + 1, SWX1 - 2, SWY1, "the paddle is the lamp `switch` with I and O in black; its rest pose is the picture's")
    x_, y_ = [p[0] for p in SLP], [p[1] for p in SLP]
    box("slingshot", min(x_) - 3, min(y_) - 3, max(x_) + 5, max(y_) + 4, "its rest pose is the picture's: the red face is klayout's `sling face`")
    box("any key", BARX[0], KBY + 3, BARX[1], KBY + 24, "the bar at rest; the lamps `anykey` and `save` are in it")
    box("a pressed key", *KEYS[3], "one of %d keys 12 x 10" % len(KEYS))
    for k, b in enumerate(BUMP):
        box("bumper cap %d" % k, b[0] - 12, b[1] - 10, b[0] + 12, b[1] + 11, "the cap at rest is the picture's; the run `charge` is its ring (+1) and score (+0)")
    box("captive ball's shaft", SX0 + 1, SY0, SX1 - 1, SH["foot"], "dark glass to line %d, open floor below; the ball's centre goes from (%d, %d) to (%d, %d)" % (SY1, CPX, PCR, CPX, PCT))
    return out_


def overlay():
    """The picture against the map the model runs on. Two questions, both to a pixel: is every solid pixel of the
    model drawn as a wall (and no other), and would a ball stopped by what is DRAWN stop where the map says."""
    tab = json.load(open(os.path.join(HERE, "k640.table.json")))
    raw = open(os.path.join(HERE, "k640.table.bin"), "rb").read()
    o, n = tab["blobs"]["map0"]
    m0 = np.frombuffer(raw[o:o + n], np.uint8).reshape(300, 160) > 0
    drawn = t.cover_w() >= 0.5
    model = SOLID < 0
    miss, extra = model & ~drawn, drawn & ~model
    far = lambda m, d: float(np.abs(d[m]).max()) if m.any() else 0.0            # noqa: E731
    ys, xs = np.nonzero(drawn & ~(np.roll(drawn, 1, 0) & np.roll(drawn, -1, 0) & np.roll(drawn, 1, 1) & np.roll(drawn, -1, 1)))
    cx, cy = (np.arange(160) * 2 + 1.0), (np.arange(300) * 2 + 1.0) * A
    best = np.full((300, 160), 1e9, np.float32)
    for y, x in zip(ys, xs):                               # the nearest drawn wall pixel to each cell of the map
        a0, a1, b0, b1 = max(0, y // 2 - 6), y // 2 + 7, max(0, x // 2 - 7), x // 2 + 8
        q = np.hypot(cx[None, b0:b1] - x - 0.5, cy[a0:a1, None] - (y + 0.5) * A)
        best[a0:a1, b0:b1] = np.minimum(best[a0:a1, b0:b1], q)
    dc = drawn[1::2, 1::2]
    hit = dc | (best < 8.0 + 0.5)
    bad = hit != m0
    slack = np.where(m0, best - 8.5, 8.5 - best)[bad & ~dc]
    res = dict(solid=int(model.sum()), missing=int(miss.sum()), extra=int(extra.sum()), missing_far=round(far(miss, SOLID), 2), extra_far=round(far(extra, SOLID), 2),
               cells=int(bad.sum()), of=int(m0.sum()), worst=round(float(slack.max()), 2) if slack.size else 0.0)
    return res, miss, extra, m0


def overlay_picture(idx, path, sx=3):
    from PIL import ImageDraw
    _r, miss, extra, m0 = overlay()
    a = t.palette_at(0, "vga")[idx].astype(float)
    e = m0.repeat(2, 0).repeat(2, 1)
    edge = e & ~(np.roll(e, 1, 0) & np.roll(e, -1, 0) & np.roll(e, 1, 1) & np.roll(e, -1, 1))
    a[edge] = (90, 90, 160)
    a[(SOLID < 0) & ~miss] = a[(SOLID < 0) & ~miss] * 0.5 + np.array((255, 40, 40)) * 0.5
    a[miss], a[extra] = (255, 255, 0), (0, 255, 255)
    im = Image.fromarray(a.astype(np.uint8)).resize((320 * sx, int(H * sx * 1.2)), Image.NEAREST)
    d = ImageDraw.Draw(im)
    P_ = lambda p: (p[0] * sx, p[1] * sx * 1.2)                                  # noqa: E731
    for f in B_["flippers"].values():
        d.line([P_(f[0]), P_(f[1])], fill=(60, 255, 255), width=3)
    for c, r in [(b, B_["bug_r"]) for b in BUG] + [(SPK, SPK_R), ((CPX, PCR), 8), ((CPX, PCT), 8)] + [((x, B_["bus_y"]), 8) for x in SLOTS]:
        d.ellipse([(c[0] - r) * sx, c[1] * sx * 1.2 - r * sx, (c[0] + r) * sx, c[1] * sx * 1.2 + r * sx], outline=(60, 255, 60))
    im.save(path)


def stand_ins(im, sx, scene, ball=(150, 170)):
    """For looking at only: flippers, a ball, a bug and the captive ball, none of them the game's own."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    pal = t.palette_at(0, scene)
    w5, rd = tuple(int(v) for v in pal[E.tidx("wall", 5)]), tuple(int(v) for v in pal[E.tidx("red", 3)])
    for f in B_["flippers"].values():
        for ex, c in ((1.6, rd), (0, w5)):
            for k in range(41):
                u = k / 40.0
                x, y, r = f[0][0] + (f[1][0] - f[0][0]) * u, f[0][1] + (f[1][1] - f[0][1]) * u, 5.0 - 3.2 * u + ex
                d.ellipse([(x - r) * sx, y * sx * 1.2 - r * sx, (x + r) * sx, y * sx * 1.2 + r * sx], fill=c)
    for x, y in (ball, (CPX, PCR)):
        for r, c in ((8, (90, 96, 110)), (7, (170, 178, 192)), (4, (225, 230, 240))):
            o_ = -(8 - r) * 0.35
            d.ellipse([(x + o_ - r) * sx, (y * 1.2 + o_ - r) * sx, (x + o_ + r) * sx, (y * 1.2 + o_ + r) * sx], fill=c)
    x, y = BUG[7]
    d.ellipse([(x - 6) * sx, (y * 1.2 - 5) * sx, (x + 6) * sx, (y * 1.2 + 5) * sx], fill=(240, 220, 176))
    return im


def with_dots(idx):
    a = idx.copy()
    for (x, y), d in SAMPLE.items():
        a[y:y + 48, x:x + 128] = K.LED0 + E.scale_mask(d, 2, 2)
    return a


SCENES = ["mono", "cga", "ega", "vga", "post", "turbo", "saver", "parity", "boot"]


def main(outdir=os.path.join(HERE, "out")):
    idx = t.save(outdir)
    os.replace(os.path.join(outdir, "k640.png"), os.path.join(outdir, "k640-plate.png"))
    with open(os.path.join(outdir, "k640-build.json"), "w") as f:
        json.dump(build_json(), f, indent=1)
    g = ground(idx)
    with open(os.path.join(outdir, "k640-props-ground.json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(b) for b in g) + "\n]\n")
    seen = with_dots(idx)
    ims = [t.picture(seen, 1.13, s_, sx=1) for s_ in SCENES]
    sheet = Image.new("RGB", (sum(i.width for i in ims) + 6 * 8, ims[0].height))
    for k, i in enumerate(ims):
        sheet.paste(i, (k * (i.width + 6), 0))
    sheet.convert("P", palette=Image.ADAPTIVE, colors=256).save(os.path.join(outdir, "k640-scenes.png"), optimize=True)
    res = overlay()[0]
    print("the model's solids: %(solid)d pixels; %(missing)d of them not drawn (at most %(missing_far).2f true pixels in), %(extra)d drawn beyond them "
          "(at most %(extra_far).2f out)" % res)
    print("a ball stopped by the picture against k640.table.bin's map: %(cells)d cells of %(of)d differ, at most %(worst).2f pixels" % res)
    for s_ in SCENES:
        sc = next(s for s in t.scenes if s["id"] == s_)
        rate = sum(r["n"] * 1000.0 / sc["runs"].get(n_, r)["ms"] for n_, r in t.runs.items() if len(sc["runs"].get(n_, r)["frames"]) > 1)
        print("  %-7s %4.0f colour writes a second, %2.0f a frame" % (s_, rate, rate / 35))
    for n_ in [n_ for n_ in LAMPS if n_ != "bay"]:                                       # every lamp must tell in every video state
        for v in ("mono", "cga", "ega", "vga"):
            a, b = through(v, t.runs[n_]["on"]), through(v, t.runs[n_]["off"])
            bad = [k for k in range(len(a)) if abs(LUM(a[k]) - LUM(b[k])) < 40]
            if bad:
                print("  WEAK: lamp %s %s in %s" % (n_, bad, v))
    return idx


if __name__ == "__main__":
    main()
