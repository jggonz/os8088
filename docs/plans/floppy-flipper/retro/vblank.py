#!/usr/bin/env python3
"""VBLANK, a retro table for Floppy Flipper: the first-pass concept art (a PLANNING file).

The table is a 1990 demo production built as a physical stage. Design: section 4 of
docs/plans/completed/FLOPPY-FLIPPER-RETRO.md. Rules: ARTISTS.md beside this file. Kit: rckit.py.

    python3 docs/plans/floppy-flipper/retro/vblank.py            # writes out/vblank.{json,png}
    python3 docs/plans/floppy-flipper/retro/vblank.py --looks DIR  # and pictures to look at

ONE CLOCK. The song is 125 beats a minute, so a beat is 480 ms and a bar 1920. Every run's
loop divides a bar, which is why the table seems to be played rather than to blink.

THE STAGE is 64 colours numbered ring * 8 + sector: 8 rings (half logarithmic, half even) and
8 steps of angle, repeated FIVE times round the disc and twisted by 0.8 of a step group from
the middle to the rim. A pixel near a cell's border picks its neighbour by an ordered dither, so
what is written into 64 colours is seen interpolated: no dartboard. No pixel of it is ever
redrawn; stage() says what each effect writes.
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rckit as K  # noqa: E402

E = K.E
H, W, A = 600, 320, E.ASPECT
BEAT, BAR = 480, 1920
SEED = 1990

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("glass", [(5, 6, 13), (10, 12, 23), (17, 20, 36), (26, 31, 52), (38, 45, 72), (56, 66, 100)]),
    ("gun", [(13, 14, 20), (20, 22, 30), (28, 31, 41), (38, 42, 54), (52, 57, 71), (73, 80, 97), (104, 113, 132)]),
    ("wall", [(26, 32, 54), (54, 66, 100), (88, 104, 146), (126, 146, 188), (166, 186, 220), (202, 220, 244),
              (232, 243, 255), (255, 255, 255)]),
    ("wash", [(13, 9, 30), (24, 15, 50), (39, 24, 78), (61, 38, 116), (92, 60, 166), (140, 104, 222)]),
    ("magenta", [(38, 6, 36), (76, 12, 64), (126, 20, 96), (184, 38, 132), (236, 82, 176), (255, 162, 216)]),
    ("orange", [(44, 14, 6), (92, 32, 6), (150, 58, 8), (212, 100, 18), (250, 156, 48), (255, 220, 132)]),
    ("cyan", [(4, 24, 38), (6, 50, 70), (10, 88, 114), (20, 138, 166), (66, 200, 220), (170, 246, 255)]),
    ("blue", [(8, 16, 48), (14, 32, 84), (26, 60, 138), (52, 104, 198), (120, 172, 248)]),
    ("red", [(52, 8, 14), (116, 16, 26), (194, 34, 42), (252, 86, 72)]),
    ("green", [(10, 52, 34), (34, 134, 66), (116, 242, 138)]),
    ("mist", [(66, 50, 88), (108, 84, 136), (158, 134, 184), (208, 188, 226)]),
]

# -- the layout: Event Horizon's lower table (it has been played), the rest is this table's own --
L = dict(
    playfield=(8, 4, 292, 578), apron=(8, 578, 292, 600), plunger=(296, 74, 318, 596),
    display_dots=(64, 24),
    top_lanes=[(99, 60), (133, 60), (167, 60), (201, 60)], lane_names=["DRUMS", "BASS", "CHORD", "LEAD"],
    bumpers=[(101, 97), (199, 97), (150, 110)], bumper_r=17,
    stage=(150, 295), stage_r=80.0, truss=(82.0, 93.0), well_r=9.5,
    drops=[(37, 257 + 13 * i) for i in range(6)], drop_word="GREETZ",
    ramp=[(230, 367), (251, 321), (257, 286), (257, 163), (235, 138), (84, 138), (56, 146), (30, 178), (30, 430),
          (40, 464)], ramp_wire=5, ramp_w=9.5, ramp_fillet=22.0,
    orbits=[(8, 134, 28, 350), (272, 134, 292, 350)],
    orbit_feet=dict(top=350, r=130.0, sweep=38.0), orbit_inner=4.0, spinners=[(18, 344), (282, 344)],
    slings=[[(52, 470), (52, 504), (86, 516)], [(248, 470), (248, 504), (214, 516)]],
    flippers=[((100, 548), (137, 566)), ((200, 548), (163, 566))],
    kickback=(17, 548), d1=(88, 156), d2=(88, 448),
)
CX = 150.0
SC = (150.0, 295 * A)                    # the stage's centre, true units
CONSOLE = (57, 151, 243, 209)            # the rack display 1 and the meters are built into
RACK2 = (83, 443, 221, 501)              # display 2's
ARCH_T, ARCH_B = 4.0, 56.0               # the arch: its top, and how far down its sides begin


# ------------------------------------------------------------------ colour --
def s1(x):
    return math.sin(2 * math.pi * x)


def c1(x):
    return math.cos(2 * math.pi * x)


def mul(c, k):
    return tuple(min(255.0, max(0.0, v * k)) for v in c)


def add(a, b, k=1.0):
    return tuple(min(255.0, a[i] + b[i] * k) for i in range(3))


def cyc(stops, x):
    x = (x % 1) * len(stops)
    i = int(x)
    return K.lerp(stops[i % len(stops)], stops[(i + 1) % len(stops)], x - i)


def kick(f, beats=4, hard=3.6):
    """How hard the drum is sounding, f of the way through `beats` beats."""
    return math.exp(-hard * ((f * beats) % 1))


MAG, ORA, CYA, VIO, WHT = (255, 64, 170), (255, 132, 24), (40, 214, 255), (142, 84, 255), (255, 255, 255)


# -------------------------------------------------- the stage's effects --
def fx_tunnel(a, b, f):
    w = s1(1.5 * a - 4 * f) * s1(b + f)            # 5 rings a square: fewer, and it shimmers
    e = min(1.0, abs(w) * 2.4) ** 0.7
    hot = K.grad([(30, 4, 56), (150, 14, 132), (240, 44, 160)] if w > 0 else
                 [(8, 8, 60), (10, 74, 168), (34, 196, 244)], a)
    hot = K.lerp(hot, WHT, 0.34 * a * max(0.0, abs(w) - 0.55) / 0.45)
    return mul(K.lerp(K.grad([(4, 2, 14), (14, 7, 38), (26, 18, 66)], a), hot, e),
               (0.12 + 0.88 * a ** 0.9) * (0.84 + 0.26 * kick(f)))


def fx_plasma(a, b, f):
    p = s1(a * 0.9 + f) + s1(b - 2 * f) + s1(b + a * 1.3 + f)
    return cyc([(24, 0, 70), (168, 18, 156), (255, 118, 58), (255, 224, 112), (40, 190, 170), (18, 60, 176)], p / 5 + f)


def fx_fire(a, b, f):
    n = 0.42 * s1(b - a * 0.9 + f) + 0.30 * s1(2 * b + a * 0.5 - 3 * f) + 0.34 * s1(a * 1.6 - 4 * f) + \
        0.20 * s1(3 * b + 2 * f)
    return K.grad([(4, 0, 0), (62, 4, 4), (156, 20, 2), (236, 88, 6), (255, 180, 44), (255, 242, 176)],
                  1.00 - a * 0.86 + n * 0.46 + 0.10 * kick(f))


def fx_rays(a, b, f):
    k, q = max(0.0, c1(b - 2 * f)) ** 2.4, max(0.0, c1(b + f + 0.5)) ** 5
    hue = cyc([(255, 60, 160), (255, 150, 30), (60, 226, 255)], f)
    fall = 1.18 - 0.55 * a
    c = add((5, 4, 20), hue, k * fall)
    c = add(c, (140, 150, 255), q * fall * 0.9)
    return add(c, WHT, 0.7 * max(0.0, k - 0.75) * (1 - a) * 4)


def fx_checker(a, b, f):
    k = 0.5 + 0.5 * math.tanh(3.0 * s1(a * 1.5 - 4 * f) * s1(b + f))
    return K.lerp(mul((64, 30, 122), 0.25 + a * 0.6), mul(K.lerp((255, 160, 60), WHT, a), 0.32 + 0.70 * a), k)


def fx_crash(a, b, f):
    on = 1.0 if (f * 4) % 1 < 0.5 else 0.10
    if a > 0.74:
        return mul((255, 26, 22), on * (1.0 if a > 0.8 else 0.7))
    return mul((40, 4, 8), 0.25 + 0.5 * on * a)


def stage(fn, frames=32):
    return K.grid_program(8, 8, frames, lambda a, b, f: fn(a + 0.0625, b, f))


# --------------------------------------------------- the other programs --
def copper(hues, frames=32, turns=2, dim=1.0, floor=0.10):
    """Two bars, 8 colours each, rolling toward lower indices (up the table). Each new bar that
    comes in takes the next hue."""
    out = []
    for f in range(frames):
        fr = []
        for k in range(16):
            u = 2 * (k / 16.0 + turns * f / frames)
            hue = hues[int(u) % len(hues)]
            v = math.sin(math.pi * (u % 1)) ** 1.25
            c = K.grad([mul(hue, floor), mul(hue, 0.42), mul(hue, 0.84), K.lerp(hue, WHT, 0.50)], v)
            fr.append(mul(c, dim))
        out.append(fr)
    return out


def checker(light, dark, frames=16, dim=1.0):
    """The sliding floor: one period is two squares, and moves one square a beat."""
    out = []
    for f in range(frames):
        fr = []
        for k in range(8):
            v = 0.5 + 0.5 * math.tanh(2.6 * s1(k / 8.0 + 0.0625 - f / frames))
            fr.append(mul(K.lerp(dark, light, v), dim * (0.86 + 0.24 * kick(f / frames, 2))))
        out.append(fr)
    return out


def twister(ca, cb, frames=16):
    face = [0.16, 0.42, 0.80, 1.18]
    base = [mul(ca, v) if v <= 1 else K.lerp(ca, WHT, 0.62) for v in face] + \
           [mul(cb, v) if v <= 1 else K.lerp(cb, WHT, 0.62) for v in face]
    out = []
    for f in range(frames):
        q = f * 8.0 / frames
        i, r = int(q), q - int(q)
        out.append([K.lerp(base[(k - i) % 8], base[(k - i - 1) % 8], r) for k in range(8)])
    return out


def starlayer(c, off=(9, 11, 24), n=5, sub=3):
    out = []
    for f in range(n * sub):
        q = f / sub
        fr = []
        for k in range(n):
            d = abs((k - q + n / 2) % n - n / 2)
            fr.append(K.lerp(off, c, max(0.0, 1 - d) ** 0.7))
        out.append(fr)
    return out


def meters(which, hues=None, frames=32, gain=1.0):
    """A bar of 8 segments as a threshold: attack at once, fall away, a peak that hangs."""
    hits = {0: [(0, 1.0), (4, 0.72), (8, 0.95), (12, 0.75), (14, 0.55)],                  # sixteenths of a bar
            1: [(0, 0.55), (3, 0.9), (6, 0.65), (8, 0.5), (10, 1.0), (13, 0.7), (15, 0.5)]}[which]
    hues = hues or [(30, 190, 255), (60, 130, 255), (130, 90, 255), (200, 70, 240), (255, 64, 170), (255, 90, 90),
                    (255, 150, 40), (255, 226, 120)]
    out = []
    for f in range(frames):
        t = f * 16.0 / frames
        lv = pk = 0.0
        for at, v in hits:
            d = (t - at) % 16
            lv = max(lv, v * math.exp(-0.30 * d))
            pk = max(pk, v - max(0.0, d - 2.5) * 0.12)
        n, p = lv * 8.4 * gain, int(min(7.9, max(0.0, pk * 8.4 * gain)))
        out.append([K.lerp(mul(hues[k], 0.13), hues[k], 0.85 if k == p and n < k else min(1.0, max(0.0, n - k)))
                    for k in range(8)])
    return out


def balls(frames=32, hit=((0, 8), (4, 12), (2, 6, 10, 14)), cols=(MAG, CYA, ORA), dim=1.0):
    """Three colours a ball: the glint, its bloom, the ring round the foot. Kick, snare and hat."""
    out = []
    for f in range(frames):
        t = f * 16.0 / frames
        fr = []
        for h, c in zip(hit, cols):
            v = max(math.exp(-0.75 * ((t - a) % 16)) for a in h)
            fr += [mul(K.lerp(K.lerp(c, WHT, 0.70), WHT, v), dim), mul(K.lerp(mul(c, 0.86), K.lerp(c, WHT, 0.75), v), dim),
                   mul(K.lerp(mul(c, 0.22), K.lerp(c, WHT, 0.35), v), dim)]
        out.append(fr)
    return out


def cones(c, frames=16):
    """Dust cap, cone, cone, surround: the push starts at the cap and runs out to the rim."""
    out = []
    for f in range(frames):
        fr = []
        for k in range(4):
            v = max(0.0, 1 - 2.2 * (((f / frames) * 2 - k * 0.10) % 1)) if (f / frames) * 2 - k * 0.10 >= 0 else 0.0
            fr.append(K.lerp([(120, 126, 156), (74, 78, 104), (50, 53, 74), (32, 34, 50)][k], K.lerp(c, WHT, 0.30 - 0.08 * k), v))
        out.append(fr)
    return out


# ------------------------------------------------------------ dot pictures --
def dots_pattern():
    """The song's rows going by: a tracker's screen, the playing row bright in the middle."""
    n = "C-4 E-4 G-4 A-3 C-5 D-4 F-4 B-3".split()
    rows = [["C-2", n[0], "---", n[4]], ["---", "---", n[2], "---"], ["C-2", n[3], "---", n[5]],
            ["F-3", "---", n[1], n[4]], ["C-2", n[1], "---", "---"], ["---", n[0], n[6], n[2]],
            ["C-2", "---", "---", n[4]], ["F-3", n[7], n[3], n[5]]]
    out = []
    for f in range(8):
        d = K.dots()
        d[9:16, :] = 3
        for i in range(-2, 3):
            r = (f + i) % 8
            y = 10 + i * 7
            K.dot_text(d, 1, y, "%d" % (r * 2 // 10 * 0 + r), 15 if i == 0 else 4)
            for c in range(4):
                s = rows[r][c]
                x = 7 + c * 15
                if s == "---":
                    d[max(0, y + 2):y + 3, x:x + 11:2] = 9 if i == 0 else 3
                else:
                    K.dot_text(d, x, y, s, 15 if i == 0 else (7 if abs(i) == 1 else 4))
        d[:, 5] = np.maximum(d[:, 5], 2)
        for c in range(1, 4):
            d[::2, 5 + c * 15] = np.maximum(d[::2, 5 + c * 15], 2)
        out.append(d)
    return out


def dots_score():
    """The score over a line of letters riding a sine wave, on a band of raster shades."""
    out = []
    msg = "SYNC FOR DOUBLE"
    for f in range(8):
        d = K.dots()
        x = 5
        for ch in "1,250,000":
            K.dot_text(d, x, 0, ch, 15, E.F5)
            x += E.text_mask(ch, E.F5).shape[1] + 1
        d[8, 1:63] = 4
        for y in range(9, 24):
            d[y, :] = max(0, round(3.6 * math.sin(math.pi * (((y - 9) / 7.5 + f / 8.0) % 1)) - 0.4))
        for i, ch in enumerate(msg):
            y = 14 + int(round(2.8 * math.sin(2 * math.pi * (i / 7.0 - f / 8.0))))
            m = E.text_mask(ch)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    x0 = 2 + i * 4 + dx
                    v = d[y + dy:y + dy + 5, x0:x0 + m.shape[1]]
                    v[m[:, :v.shape[1]]] = 0
            K.dot_text(d, 2 + i * 4, y, ch, 13)
        out.append(d)
    return out


# ------------------------------------------------------------------ helpers --
def signed_path(X, Y, pts):
    """Distance across a polyline (signed, + on its right) and along it."""
    best = np.full(X.shape, 1e9, np.float32)
    t_, s_ = np.zeros(X.shape, np.float32), np.zeros(X.shape, np.float32)
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        vx, vy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(vx, vy)
        q = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (ln * ln), 0, 1)
        dx, dy = X - (a[0] + q * vx), Y - (a[1] + q * vy)
        d = np.hypot(dx, dy)
        m = d < best
        best = np.where(m, d, best)
        t_ = np.where(m, np.sign(vx * dy - vy * dx) * d, t_)
        s_ = np.where(m, acc + q * ln, s_)
        acc += ln
    return best, t_, s_, acc


def lit_of(d):
    gy, gx = np.gradient(d, E.DY, E.DX)
    return -(gx * 0.55 + gy * 0.83) / (np.hypot(gx, gy) + 1e-6)


def world(a):
    return a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))


def floor_deck(rng):
    """The stage floor at world resolution: glass panels and gunmetal staging, bolted together."""
    gun, gl = E.R["gun"], E.R["glass"]
    img = np.zeros((H, W, 3), np.float32)
    leaves = []

    def split(x0, y0, x1, y1, dep):
        w, h = x1 - x0, (y1 - y0) * A
        if dep >= 8 or (w <= 48 and h <= 48 and (rng.random() < 0.55 or (w <= 28 and h <= 28))) or w < 14 or h < 14:
            leaves.append((x0, y0, x1, y1))
            return
        if w >= h:
            c = x0 + int(round(w * rng.uniform(0.36, 0.64) / 2)) * 2
            split(x0, y0, c, y1, dep + 1)
            split(c, y0, x1, y1, dep + 1)
        else:
            c = y0 + int(round((y1 - y0) * rng.uniform(0.36, 0.64) / 2)) * 2
            split(x0, y0, x1, c, dep + 1)
            split(x0, c, x1, y1, dep + 1)

    split(0, 0, W, H, 0)
    words = ["DMX", "CH 1", "CH 4", "XLR", "50HZ", "125", "MIC", "FOH", "LINE", "A-12", "RIG 2", "L", "R"]
    glassy = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in leaves:
        w, h = x1 - x0, y1 - y0
        yy, xx = np.mgrid[y0:y1, x0:x1]
        glass = rng.random() < 0.46
        ramp, s = (gl, int(rng.integers(0, 3))) if glass else (gun, int(rng.integers(1, 4)))
        img[y0:y1, x0:x1] = ramp[s]
        if glass:                                          # black glass: a sheen lies across it
            glassy[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = True
            q = np.mod(xx + yy * A + rng.integers(0, 60), 64)
            img[y0:y1, x0:x1][q < 7] = ramp[s + 1]
            img[y0:y1, x0:x1][(q > 10) & (q < 12)] = ramp[s + 1]
        img[y0, x0:x1] = img[y0:y1, x0] = E.R["black"][0]
        if h > 3 and w > 3:
            img[y0 + 1, x0 + 1:x1] = ramp[s + 2 if glass else s + 1]
            img[y0 + 1:y1, x0 + 1] = ramp[s + 1]
        if w >= 12 and h >= 10:
            for rx, ry in ((x0 + 3, y0 + 3), (x1 - 3, y0 + 3), (x0 + 3, y1 - 3), (x1 - 3, y1 - 3)):
                img[ry, rx] = gun[min(6, s + 3)]
                img[ry + 1, rx] = gun[0]
        if glass:
            continue
        u = rng.random()
        ix0, ix1, iy0, iy1 = x0 + 5, x1 - 5, y0 + 5, y1 - 5
        if ix1 - ix0 < 5 or iy1 - iy0 < 3:
            continue
        v = img[iy0:iy1, ix0:ix1]
        ay, ax = yy[5:h - 5, 5:w - 5], xx[5:w and h - 5, 5:w - 5]
        if u < 0.30:                                       # tread plate: raised lozenges, turn about
            a = (np.mod(ax + ay, 6) == 0) & (np.mod((ax - ay) // 3, 2) == 0)
            b = (np.mod(ax - ay, 6) == 3) & (np.mod((ax + ay) // 3, 2) == 1)
            v[a | b] = gun[s + 1]
            v[np.roll(a | b, 1, 0) & ~(a | b)] = gun[max(0, s - 1)]
        elif u < 0.48:                                     # a speaker grille: drilled steel
            v[(ay % 3 == 0) & ((ax + (ay // 3) % 2 * 2) % 4 == 0)] = gun[0]
            v[(ay % 3 == 1) & ((ax + (ay // 3) % 2 * 2) % 4 == 0)] = gun[s + 2]
        elif u < 0.60:                                     # cooling slots
            v[ay % 3 == 0] = gun[0]
            v[ay % 3 == 1] = gun[s + 2]
        elif u < 0.74 and w >= 26:                         # a patch bay: a row of sockets
            my = (y0 + y1) // 2
            for jx in range(x0 + 6, x1 - 7, 7):
                img[my - 1:my + 3, jx:jx + 4] = gun[s + 2]
                img[my:my + 2, jx + 1:jx + 3] = E.R["black"][0]
        elif u < 0.86:                                     # a stencil
            m = E.text_mask(words[rng.integers(0, len(words))])
            if m.shape[1] + 9 <= w:
                img[y1 - 9:y1 - 4, x0 + 6:x0 + 6 + m.shape[1]][m] = gun[s + 3]
    return img, glassy


# --------------------------------------------------------------- the letters --
def letters():
    """V B L A N K as polygons in a unit box (x right, y down): outer outline and holes. Chamfered,
    as a logo cut from plate would be."""
    q = 0.34                                               # a stroke, as a share of the letter's width
    return [
        ("V", [[(0, 0), (q, 0), (0.5, 0.60), (1 - q, 0), (1, 0), (0.66, 1), (0.34, 1)]], []),
        ("B", [[(0, 0), (0.80, 0), (0.98, 0.14), (0.98, 0.38), (0.87, 0.49), (1, 0.61), (1, 0.85), (0.82, 1), (0, 1)]],
         [[(q, 0.20), (0.64, 0.20), (0.64, 0.38), (q, 0.38)], [(q, 0.60), (0.66, 0.60), (0.66, 0.80), (q, 0.80)]]),
        ("L", [[(0, 0), (q, 0), (q, 0.76), (1, 0.76), (0.94, 1), (0, 1)]], []),
        ("A", [[(0.33, 0), (0.67, 0), (1, 1), (0.67, 1), (0.61, 0.79), (0.39, 0.79), (0.33, 1), (0, 1)]],
         [[(0.5, 0.26), (0.565, 0.57), (0.435, 0.57)]]),
        ("N", [[(0, 0), (0.33, 0), (0.69, 0.55), (0.69, 0), (1, 0), (1, 1), (0.69, 1), (0.31, 0.46), (0.31, 1), (0, 1)]], []),
        ("K", [[(0, 0), (q, 0), (q, 0.36), (0.63, 0), (1, 0), (0.60, 0.47), (1, 1), (0.63, 1), (q, 0.62), (q, 1),
                (0, 1)]], []),
    ]


def logo_shape(X, Y, x0, x1, top, bot, gap=3.6):
    """The word's distance field. top(x), bot(x): the lines its letters hang between."""
    n = 6
    lw = (x1 - x0 - gap * (n - 1)) / n
    d = np.full(X.shape, 1e3, np.float32)
    for i, (_, outer, holes) in enumerate(letters()):
        lx = x0 + i * (lw + gap)

        def warp(poly):
            pts = []
            for a, b in zip(poly, poly[1:] + poly[:1]):    # split the edges, so they can bend
                for k in range(6):
                    u, v = a[0] + (b[0] - a[0]) * k / 6, a[1] + (b[1] - a[1]) * k / 6
                    x = lx + u * lw
                    pts.append((x, (top(x) + (bot(x) - top(x)) * v) * A))
            return pts
        dl = E.sd_poly(X, Y, warp(outer[0]))
        for hq in holes:
            dl = np.maximum(dl, -E.sd_poly(X, Y, warp(hq)))
        d = np.minimum(d, dl)
    return d


# ===================================================================== the table
def build():
    t = K.Table("vblank", H, RAMPS, led=[(16, 5, 22), (255, 150, 220)])
    t.title = "VBLANK"
    rng = np.random.default_rng(SEED)
    XM, YM, XW, YW, FULL = E.XM, E.YM, E.XW, E.YW, E.FULL
    T, aa, rc, col = E.T, E.aa, E.rc, E.col
    px0, py0, px1, py1 = L["playfield"]
    pl = L["plunger"]
    ay = L["apron"][1]
    r_s = np.hypot(XM - SC[0], YM - SC[1])
    a_s = np.arctan2(YM - SC[1], XM - SC[0])
    R0, (T0, T1) = L["stage_r"], L["truss"]

    # ---------------------------------------------------------------- the runs --
    hues = [MAG, ORA, CYA, VIO]
    g_stage = t.run("stage", 64, stage(fx_tunnel), BAR // 32)
    g_cop = t.run("copper", 16, copper(hues), BAR // 32)
    g_chk = t.run("checker", 8, checker((96, 58, 176), (12, 9, 30)), 2 * BEAT // 16)
    g_twi = t.run("twister", 8, twister((36, 196, 250), (246, 44, 158)), 2 * BEAT // 16)
    g_mA = t.run("meter A", 8, meters(0), BAR // 32)
    g_mB = t.run("meter B", 8, meters(1), BAR // 32)
    g_bal = t.run("balls", 9, balls(), BAR // 32)
    g_con = t.run("cones", 4, cones(MAG), 2 * BEAT // 16)
    g_st = [t.run("stars far", 5, starlayer((104, 116, 176)), BAR // 15), t.run("stars mid", 5, starlayer((176, 190, 236)), BAR // 30),
            t.run("stars near", 5, starlayer((255, 255, 255)), BAR // 60)]
    on, un = 1.0, 0.0
    off = lambda cs: [K.lerp((10, 10, 18), c, 0.30) for c in cs]  # noqa: E731
    bars = lambda v: [[v[j][k] for j in range(len(v))] for k in range(len(v[0]))]  # noqa: E731
    g_ch = t.lamprun("channels", 4, [CYA, (110, 255, 150), VIO, MAG], off([CYA, (110, 255, 150), VIO, MAG]), pattern=bars(
        [[on, .55, .30, .25] * 2, [on] * 2 + [.6, .4] + [on, .7] + [.5, .4], [on, .85, .75, .65, .55, .5, .45, .4],
         [un] * 4 + [un, on, un, on]]), ms=BEAT // 2)
    g_gr = t.lamprun("greetz", 6, (150, 244, 255), off=(58, 70, 98), pattern=[[1, 1, 0, 1, 0, 0]] * 3 +
                     [[1, 1, 1, 1, 0, 0]] + [[1, 1, 0, 1, 0, 0]] + [[1, 1, 1, 1, 0, 0]] * 3, ms=BEAT // 2)
    g_fa = t.lamprun("faders", 5, (255, 178, 44), off=(78, 48, 18), pattern=[[1, 1, k % 2, 0, 0] for k in range(2)], ms=BEAT)
    g_ar = t.lamprun("arrows", 4, [CYA, CYA, MAG, (255, 236, 120)], off([CYA, CYA, MAG, (255, 236, 120)]), pattern=bars(
        [[1, 0, 0, 1, 0, 0, 1, 0], [0, 0, 1, 0, 0, 1, 0, 0], [0, 1, 0, 0, 1, 0, 0, 1], [1, .3, 1, .3, 1, .3, 1, .3]]), ms=BEAT // 2)
    g_again = t.lamprun("shoot again", 1, (255, 232, 96), pattern=[[1], [1], [1], [.25]], ms=BEAT)

    # ------------------------------------------------------------ 1. the floor --
    n1, n2 = E.fbm(rng, 90, 4), E.fbm(rng, 46, 4)
    deck, glassy = floor_deck(rng)
    t.rgb[:] = E.up(deck)
    # the light that falls on it: the lamps' wash, thrown in pools round the stage and off the letters
    pool = 1.0 * np.exp(-np.maximum(r_s - T1, 0) / 17.0)
    for x, y, rx, ry, k in ((150, 60, 120, 40, 0.42), (52, 124, 60, 40, 0.50), (248, 116, 60, 40, 0.50),
                            (52, 396, 50, 52, 0.66), (250, 400, 50, 52, 0.66), (150, 536, 100, 40, 0.46),
                            (150, 108, 60, 30, 0.72)):
        pool = np.maximum(pool, k * np.exp(-1.6 * (((XM - x) / rx) ** 2 + ((YM - y * A) / (ry * A)) ** 2)))
    pool = np.clip(pool * (0.72 + 0.56 * n1), 0, 1)
    lum = t.rgb.mean(-1)
    lit = rc("wash", np.clip(0.02 + 0.78 * pool + 1.1 * (lum - 0.09), 0, 1))
    t.rgb += (lit - t.rgb) * np.clip(pool * 1.05, 0, 0.80)[..., None]
    # and what the glass gives back: the stage and the letters, drawn down the floor in streaks
    streak = 0.5 + 0.5 * np.sin(XM * 0.9 + 3 * n2) * np.sin(XM * 0.37 + 1.3)
    refl = np.exp(-np.maximum(YM - (SC[1] + T1), 0) / 40.0) * (YM > SC[1] + 40) * np.clip(1 - np.abs(XM - 150) / 96, 0, 1)
    refl = np.maximum(refl, 0.8 * np.exp(-np.maximum(YM - 48 * A, 0) / 22.0) * (YM > 44 * A) *
                      np.clip(1.2 - np.abs(XM - 150) / 90, 0, 1))
    gm = E.up(glassy.astype(np.float32))
    t.paint(FULL, 0.55 * refl * streak * (0.35 + 0.65 * gm), rc("magenta", 0.10 + 0.45 * refl * streak))

    # the sky behind the letters: the arch is open to the dark
    sky = np.maximum(E.sd_ell(XM, YM, (150, 60 * A), 136, 51 * A), YM - 61 * A)
    sky = np.minimum(sky, E.sd_box(XM, YM, 14 + 8, 40 * A, 286 - 8, 70 * A - 8) - 8)
    sk = aa(sky)
    t.paint(FULL, sk, rc("glass", np.clip(0.02 + 0.55 * (n1 - 0.42), 0, 1)))
    neb = np.clip((n2 - 0.44) * 3.2, 0, 1) * np.clip(1 - np.abs(YM - 26 * A) / 52, 0, 1)
    t.paint(FULL, sk * neb * 0.75, rc("wash", 0.10 + 0.55 * n1 * neb))
    neb2 = np.clip((E.fbm(rng, 70, 4) - 0.50) * 3.6, 0, 1)
    t.paint(FULL, sk * neb2 * 0.7, rc("magenta", 0.02 + 0.30 * neb2))
    t.paint(FULL, aa(np.abs(sky - 0.8) - 0.6), col("wash", 3))
    t.paint(FULL, aa(np.abs(sky + 0.8) - 0.8) * 0.8, (0, 0, 0.02))

    vector_sheet(t)

    # cables: gaffered down, from the rack and the truss to the speakers
    def cable(pts, c, r=1.35):
        q, _ = E.fillet([T(p) for p in pts], 16)
        sl = E.bwin(pts, 8)
        d = E.sd_pline(XM[sl], YM[sl], q) - r
        t.paint(sl, np.roll(aa(d), 3, 0) * 0.6, (0, 0, 0))
        t.paint(sl, aa(d - 0.5), (0, 0, 0.02))
        t.paint(sl, aa(d), rc(c, 0.26 + 0.34 * lit_of(d)))

    for sg in (0, 1):
        m = lambda p: (p[0], p[1]) if sg == 0 else (300 - p[0], p[1])  # noqa: E731
        cable([m(p) for p in ((60, 340), (48, 356), (50, 398), (42, 440), (46, 462))], "gun", 1.6)
        cable([m(p) for p in ((66, 352), (56, 374), (58, 432), (74, 452), (82, 452))], "wash", 1.4)
        cable([m(p) for p in ((56, 184), (46, 196), (46, 226), (60, 240))], "gun", 1.5)
        cable([m(p) for p in ((60, 206), (54, 216), (62, 236), (74, 232))], "orange", 1.2)

    # --------------------------------------------------- the checkerboard's bed --
    hz, slope = 322.0, 0.74
    yl = YM / A
    half = np.where(yl > hz, (yl - hz) * slope, 0)
    dchk = np.maximum(np.maximum((np.abs(XM - 150) - half) * 0.80, T1 + 1.5 - r_s), YM - (RACK2[1] - 3) * A)
    dchk = np.where(yl > 345, dchk, 99.0)
    t.paint(FULL, aa(dchk - 3.4), (0, 0, 0.02))
    t.paint(FULL, aa(np.abs(dchk - 1.9) - 1.0) * (yl < RACK2[1] + 1) * (r_s > T1 + 1), rc("wall", 0.42 + 0.22 * np.sin(yl * 0.21)))
    t.paint(FULL, aa(dchk), col("glass", 0))

    # lane floors
    def lane(x0, y0, x1, y1, c=None):
        sl = E.mwin(x0, y0, x1, y1)
        t.paint(sl, np.ones(t.rgb[sl].shape[:2], np.float32), col("black", 0) if c is None else c)

    for o in L["orbits"]:
        lane(o[0], o[1] - 4, o[2], o[3])
    lane(pl[0], pl[1] - 6, pl[2], pl[3], col("glass", 0))
    for lx, ly in L["top_lanes"]:
        lane(lx - 12, ly - 13, lx + 12, ly + 12)
    for x0, x1 in ((32, 52), (8, 27)):
        y0, y1 = 458, (508 if x0 == 32 else 532)
        lane(x0, y0, x1, y1, col("gun", 0))
        lane(300 - x1, y0, 300 - x0, y1, col("gun", 0))
    for x0, x1 in ((8, 28), (272, 292)):                   # tape at the foot of each outlane
        sl = E.wwin(x0, 523, x1, 531)
        st = np.mod(XW[sl] + YW[sl], 6) < 3
        t.stamp(x0, 523, st, col("magenta", 2))
        t.stamp(x0, 523, ~st, col("gun", 0))

    # stencils: which channel each lane brings in, and the tempo
    for (lx, ly), wd in zip(L["top_lanes"], L["lane_names"]):
        t.text(lx + 1, ly + 14, wd, (0, 0, 0), centre=True)
        t.text(lx, ly + 13, wd, col("wall", 3), centre=True)

    # the calm floor between the flippers: one mark, laid in low contrast
    t.text(151, 527, "125 BPM", (0, 0, 0), centre=True, sx=2, sy=2)
    t.text(150, 526, "125 BPM", col("wash", 3), centre=True, sx=2, sy=2)

    console(t, g_mA, g_mB)                                 # set into the floor, so before the walls
    rack2(t, g_fa)

    # ------------------------------------------------------------ 2. outer walls --
    ysl = (ARCH_T + ARCH_B) * A
    b_r = pl[1] - ARCH_T
    yr = pl[1] * A
    bot = (H + 40) * A
    left = np.minimum(E.sd_box(XM, YM, px0, ysl, CX + 40, bot),
                      np.maximum(E.sd_ell(XM, YM, (CX, ysl), CX - px0, ARCH_B * A), XM - (CX + 40)))
    right = np.minimum(E.sd_box(XM, YM, CX - 40, yr, px1, bot),
                       np.maximum(np.maximum(E.sd_ell(XM, YM, (CX, yr), pl[2] - CX, b_r * A), (CX - 40) - XM), YM - yr))
    d_main = np.minimum(np.minimum(left, right), E.sd_box(XM, YM, 44, 34 * A, 284, 110 * A))   # no seam where they meet
    wl = [T(p) for p in ((px0 - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30))]
    wr = [(300 - x, y) for x, y in wl]
    d_ap = np.minimum(E.sd_poly(XM, YM, wl), E.sd_poly(XM, YM, wr))
    d_main = np.maximum(d_main, -d_ap)
    band = aa(np.maximum(d_ap - 7.0, 2.0 - d_ap)) * (XM > px0) * (XM < px1) * (YM > (ay - 30) * A)
    t.paint(FULL, band, col("gun", 0))
    d_in = np.minimum(d_main, E.sd_box(XM, YM, pl[0], yr - 4, pl[2], pl[3] * A))
    d_out = -d_in
    ext = desk(rng)
    t.paint(FULL, aa(d_out), E.up(ext), cover=True)
    corners(t, d_out, g_con)
    t.metal(FULL, np.maximum(d_out, -(d_out + 4.4)), ao=0.7, top=0.62, bevel=2.0)
    ds = E.mwin(125, ay - 4, 175, H)
    t.paint(ds, E.smooth(ay - 6, ay + 10, YM[ds] / A), (0, 0, 0))

    def capsule(a, b, r, **kw):
        a_, b_ = T(a), T(b)
        sl = E.bwin([a, b], r + 5)
        t.metal(sl, E.sd_seg(XM[sl], YM[sl], a_, b_) - r, **kw)

    def post(p, r=3.0):
        sl = E.bwin([p], r + 5)
        t.metal(sl, E.sd_circle(XM[sl], YM[sl], T(p), r), top=0.95, bevel=2.2)

    for side in (0, 1):
        og = E.orbit_guide(L, side)
        sl = E.bwin(og, 8)
        t.metal(sl, E.sd_pline(XM[sl], YM[sl], [T(p) for p in og]) - 2.0)
        post((og[0][0], og[0][1] - 1))
        post((og[-1][0], og[-1][1] + 1))
        p0, p1, p2 = E.divider(L, side)
        sl = E.bwin([p0, p1, p2], 8)
        t.metal(sl, E.sd_pline(XM[sl], YM[sl], [T(p0), T(p1), T(p2)]) - 1.5)
        post(p0, 2.0)
        arc = E.foot_arc(L, side)
        sl = E.bwin(arc, 6)
        t.metal(sl, E.sd_pline(XM[sl], YM[sl], [T(p) for p in arc]) - 1.0, top=0.85, bevel=0.9, ao=0.45)
        post(arc[0], 2.0)
        post(arc[-1], 1.6)
    lanes = L["top_lanes"]
    for i in range(5):                                     # the lanes' guides: chrome microphones' cousins
        gx = lanes[0][0] - 17 + 34 * i
        capsule((gx, 54), (gx, 66), 5.4, top=0.44, bevel=2.8)
    capsule(((px1 + pl[0]) / 2.0, pl[1] + 2), ((px1 + pl[0]) / 2.0, pl[1] + 3), (pl[0] - px1) / 2.0)
    faces = []
    for tri in L["slings"]:
        sl = E.bwin(tri, 8)
        d = E.sd_poly(XM[sl], YM[sl], [T(p) for p in tri]) - 2.0
        t.metal(sl, d, top=0.95, bevel=1.3)
        faces.append((sl, d, tri))
        for p in tri:
            post(p, 2.7)
    kx, ky = L["kickback"]
    sl = E.bwin([(kx - 7, ky - 3), (kx + 7, ky + 5)], 5)
    t.metal(sl, E.sd_pline(XM[sl], YM[sl], [T((kx - 6, ky + 3)), T((kx, ky - 1)), T((kx + 6, ky + 3))]) - 1.3, top=0.8)
    for sx, sy in L["spinners"]:
        capsule((sx - 8, sy), (sx + 8, sy), 1.1, top=0.9, ao=0.4)
    pcx = (pl[0] + pl[2]) / 2.0
    sl = E.mwin(pl[0], pl[3] - 44, pl[2], pl[3] - 30)
    t.metal(sl, E.sd_box(XM[sl], YM[sl], pl[0] + 3.5, (pl[3] - 40) * A, pl[2] - 3.5, (pl[3] - 36) * A) - 1.0, top=0.85, ao=0.4)
    for bp in L["bumpers"]:                                # the balls' chrome feet
        sl = E.bwin([bp], 24)
        r = np.hypot(XM[sl] - bp[0], YM[sl] - bp[1] * A)
        t.metal(sl, np.abs(r - 15.8) - 1.2, top=0.92, bevel=1.1, ao=0.7)
    t.flush_walls()

    # ------------------------------------------------------- 3. over the walls --
    speakers(t, faces, g_con)
    for sx, sy in L["spinners"]:
        t.stamp(int(sx) - 2, int(sy) - 1, np.ones((2, 4), bool), col("magenta", 4), cover=True)
    rod = E.mwin(pcx - 1, pl[3] - 36, pcx + 1, pl[3])
    t.paint(rod, np.ones(t.rgb[rod].shape[:2], np.float32), col("wall", 4))
    for j in range(int(pl[3]) - 34, int(pl[3]) - 1, 3):
        t.stamp(int(pcx) - 5, j, np.ones((1, 10), bool), col("wall", 4))
        t.stamp(int(pcx) - 5, j + 1, np.ones((1, 10), bool), col("wall", 1))
    gate = gate_wire(L)
    sl = E.bwin(gate, 5)
    gd = E.sd_pline(XM[sl], YM[sl], [T(p) for p in gate]) - 0.6
    t.paint(sl, aa(gd - 0.7) * 0.8, (0, 0, 0.02))
    t.paint(sl, aa(gd), col("orange", 4), cover=True)

    logo(t, g_cop)
    woofer(t, (76, 391), 14.0, g_con)
    for i, bp in enumerate(L["bumpers"]):
        vball(t, bp, ("magenta", "cyan", "orange")[i], g_bal + 3 * i)
    rig(t, g_cop, g_stage, r_s, a_s)
    ramp(t, g_twi, g_ch)
    drops(t, g_gr)

    # ---------------------------------------------------------- 4. the labels --
    free = t.cover_w() < 0.5
    lab = t.lab
    B8 = np.tile(E.BAYER8, (H // 8 + 1, W // 8))[:H, :W]
    B8b = np.tile(E.BAYER8.T[::-1], (H // 8 + 1, W // 8))[:H, :W]
    # the stage
    r, th = np.hypot(XW - SC[0], YW - SC[1]), np.arctan2(YW - SC[1], XW - SC[0]) / (2 * math.pi)
    u = np.clip((r - 9) / (R0 - 9), 0, 1)
    u = 0.5 * np.log(np.maximum(r, 9) / 9) / math.log(R0 / 9) + 0.5 * u
    v = th * 5 + 0.8 * u
    ia = np.clip(np.floor(u * 8 + (B8 - 0.5) * 0.7), 0, 7).astype(int)
    ib = np.floor(v * 8 + (B8b - 0.5) * 0.7).astype(int) % 8
    m = (r < R0 - 0.5) & (r > L["well_r"] + 1.4) & free
    t.label(FULL_W(), m, g_stage + ia * 8 + ib)
    # the copper: bars bent into chevrons up both orbit lanes
    for o in L["orbits"]:
        sl = E.wwin(o[0], o[1] - 2, o[2], o[3] + 6)
        x, y = XW[sl], YW[sl] / A
        dx = np.abs(x - (o[0] + o[2]) / 2.0)
        k = np.floor((y + dx * 0.55 + (B8[sl] - 0.5) * 1.2) / 2.0).astype(int) % 16
        soft = np.minimum(np.minimum((10.2 - dx) / 4.0, (y - o[1] + 2) / 26.0), (o[3] + 5 - y) / 22.0)
        t.label(sl, free[sl] & (soft > B8b[sl]) & (lab[sl] == 0), g_cop + k)
    # the checkerboard
    yy = YW / A
    dep = np.maximum(yy - hz, 1)
    xq = (XW - 150) / dep / (slope / 4)
    z = 150.0 / dep / (slope / 4) * 0.80
    ph = z / 2 + 0.5 * np.mod(np.floor(xq), 2)
    k = np.floor(ph * 8 + (B8 - 0.5) * 0.6).astype(int) % 8
    dcw = world(dchk)
    fog = np.clip((yy - 366) / 34.0, 0.0, 1) * np.clip((-dcw) / 3.0, 0, 1)
    m = (dcw < -0.4) & free & (lab == 0) & (fog > B8b)
    t.label(FULL_W(), m, g_chk + k)
    grout = (np.abs(xq - np.round(xq)) * dep * slope / 4 < 0.45) & (dcw < 0) & (lab > 0) & (yy > 384)
    lab[grout & free] = 0

    # lamps
    for i, (lx, ly) in enumerate(lanes):
        lens(t, (lx, ly - 1), "loz", (4.2, 6.2), g_ch + i, free)
    for i in (0, 1):
        mp, md = E.orbit_mouth(L, i)
        lens(t, (mp[0] + (2 if i == 0 else -2), mp[1]), "arrow", (18, 15), g_ar + i, free, u=md)
    lens(t, (221, 390), "arrow", (18, 15), g_ar + 2, free, u=(0.40, -0.92))
    lens(t, (150, 384), "arrow", (17, 16), g_ar + 3, free, u=(0, -1))
    for sg in (0, 1):
        f = lambda x: x if sg == 0 else 300 - x  # noqa: E731
        lens(t, (f(42), 486), "disc", (4.6,), g_ch + (0 if sg == 0 else 3), free)
        lens(t, (f(18), 494), "disc", (4.4,), g_ar + (0 if sg == 0 else 1), free)
    lens(t, (150, 583), "disc", (5.2,), g_again, np.ones((H, W), bool))
    # the inlane guides' running lights, and the plunger lane's: the copper again
    n = 0
    for side in (0, 1):
        pts = E.divider(L, side)
        i = 0
        for a, b in zip(pts[1:], pts[2:]):
            ln = math.hypot(b[0] - a[0], (b[1] - a[1]) * A)
            for k in range(1, int(ln // 6)):
                x, y = int(a[0] + (b[0] - a[0]) * k * 6 / ln), int(a[1] + (b[1] - a[1]) * k * 6 / ln - 6)
                if free[y:y + 2, x:x + 2].all():
                    lab[y:y + 2, x:x + 2] = g_cop + (15 - i * 2) % 16
                    i += 1
    for k in range(38):
        y = pl[3] - 50 - k * 12
        if y > pl[1] + 6:
            for j, w_ in enumerate((1, 3, 5)):
                lab[y + j, int(pcx) - w_ + j // 9:int(pcx) + w_] = g_cop + (15 - k * 2 % 16 + 1) % 16
            n += 1
    for sg in (1, -1):                                     # toward the drain, along the desk's lip
        for k in range(22):
            x = px0 + 5 + k * 5
            y = ay - 22 + (x - (px0 - 12)) * 24.0 / (125 - (px0 - 12)) - 5
            x = int(x if sg > 0 else 300 - x - 2)
            if free[int(y):int(y) + 2, x:x + 2].all() and k % 1 == 0:
                lab[int(y):int(y) + 2, x:x + 2] = g_cop + (15 - k) % 16

    stars(t, g_st, world(sky), glassy, free & (t.cover_w() < 0.05), rng)
    t.display(L["d1"][0], L["d1"][1], dots_pattern(), BEAT // 4)
    t.display(L["d2"][0], L["d2"][1], dots_score(), BEAT // 4)
    for piv, tip in L["flippers"]:
        K.sprite_flipper(t, piv, tip, rubber="magenta")
    scenes(t)
    t.ball(ball_path())
    for n_, y in (("TITLE", 0), ("STAGE", 190), ("FLOOR", 300), ("FLIPPERS", 400)):
        t.view(n_, y)
    return t


def FULL_W():
    return (slice(0, H), slice(0, W))


def gate_wire(L):
    """The plunger lane's one-way gate: the left arch, mirrored."""
    px1 = L["playfield"][2]
    pts = []
    for k in range(25):
        a = math.radians(58 + 32.0 * k / 24)
        pts.append((CX + (px1 - CX) * math.sin(a), ARCH_T + ARCH_B - ARCH_B * math.cos(a)))
    pts.append((px1, L["plunger"][1]))
    return pts


# ------------------------------------------------------------ the set pieces --
def lens(t, p, shape, size, idx, free, u=None):
    """An insert: a chrome bezel, a dark rim, a lens of ONE run colour with a fixed glint in it."""
    XW, YW = E.XW, E.YW
    sl = E.bwin([p], max(size) + 8, "w")
    X, Y = XW[sl], YW[sl]
    c = E.T(p)
    if shape == "disc":
        d = np.hypot(X - c[0], Y - c[1]) - size[0]
    elif shape == "loz":
        d = E.sd_box(X, Y, c[0] - size[0] + 2, c[1] - size[1] * E.ASPECT + 2, c[0] + size[0] - 2,
                     c[1] + size[1] * E.ASPECT - 2) - 2
    else:
        ln, wd = size
        un = math.hypot(*u)
        ux, uy = u[0] / un, u[1] / un
        q = [(0.5, 0), (-0.06, 0.5), (-0.06, 0.20), (-0.5, 0.20), (-0.5, -0.20), (-0.06, -0.20), (-0.06, -0.5)]
        d = E.sd_poly(X, Y, [(c[0] + ux * ln * i - uy * wd * j, c[1] + uy * ln * i + ux * wd * j) for i, j in q])
    d = d.astype(np.float32)
    gy, gx = np.gradient(d, E.ASPECT, 1.0)
    ul = (gx * 0.55 + gy * 0.83) < 0
    x0, y0 = sl[1].start, sl[0].start
    ok = free[sl]
    t.lab[sl][(d < 3.6) & ok] = 0
    t.stamp(x0, y0, (d < 3.6) & ok, E.col("black", 0))
    bz = (d >= 1.3) & (d < 2.6) & ok
    t.stamp(x0, y0, bz & ul, E.col("wall", 1))
    t.stamp(x0, y0, bz & ~ul, E.col("wall", 4))
    t.label(sl, (d < 0.4) & ok, idx)
    if shape != "arrow":                                   # the glint
        gl = np.hypot(X - c[0] + size[0] * 0.38, Y - c[1] + size[-1] * 0.45) < 1.0
        t.lab[sl][gl] = 0
        t.stamp(x0, y0, gl, E.col("wall", 7))


def desk(rng):
    """Everything outside the rail: black flight-case boarding, and the mixing desk in the apron."""
    gun, wal = E.R["gun"], E.R["wall"]
    img = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    img[:] = gun[1]
    img[(xx + yy) % 4 == 0] = gun[2]
    img[(xx - yy) % 8 == 3] = gun[0]
    y0 = 552
    img[y0:] = gun[2]
    for x in list(range(9, 125, 11)) + list(range(176, 292, 11)):
        ch = (x // 11)
        img[y0:, x] = gun[0]
        img[y0:, x + 1] = gun[4]
        top = 572 + int(24 * (min(x + 6, 300 - x - 6) - 8) / 113.0) - 12
        cx = x + 6
        for j, (dy, cname) in enumerate(((0, "red"), (7, "cyan"))):   # two knobs, each with its pointer
            ky = top + dy
            if ky > 588:
                continue
            for oy in range(-2, 3):
                for ox in range(-3, 4):
                    rr = ox * ox + (oy * 1.2) ** 2
                    if rr < 10.0:
                        img[ky + oy, cx + ox] = gun[6] if ox + oy < -2 else gun[5] if ox + oy < 0 else gun[4] \
                            if ox + oy < 2 else gun[0]
            a = rng.uniform(-2.2, 2.2)
            for q in (0.0, 1.0, 2.2):                      # the pointer
                img[ky + int(round(-q * 0.8 * math.cos(a))), cx + int(round(q * math.sin(a)))] = \
                    E.R["wall"][6] if j == 0 else E.R["cyan"][4]
        fy0, fy1 = top + 13, 598
        if fy1 - fy0 > 7:                                  # the fader's slot, its scale and its cap
            img[fy0:fy1, cx - 1:cx + 1] = 0
            img[fy0:fy1, cx + 1] = gun[4]
            img[fy0:fy1:3, cx - 4:cx - 2] = gun[4]
            q = int(rng.integers(fy0, fy1 - 4))
            c = ("magenta", "orange", "cyan", "wash")[ch % 4]
            img[q:q + 4, cx - 3:cx + 4] = E.R[c][3]
            img[q, cx - 3:cx + 4] = E.R[c][5]
            img[q + 3, cx - 3:cx + 4] = E.R[c][1]
            img[q + 1:q + 3, cx - 3:cx + 4] = E.R[c][4]
            img[q + 2, cx - 3:cx + 4] = wal[7]
    return img


def corners(t, d_out, g_con):
    """A speaker cabinet stands in each top corner, outside the arch."""
    for cx, cy, r in ((15, 12, 9.5), (309, 11, 8.5)):
        sl = E.bwin([(cx, cy)], r + 6)
        X, Y = E.XM[sl] - cx, E.YM[sl] - cy * E.ASPECT
        q = np.hypot(X, Y)
        t.paint(sl, E.aa(q - r), (0, 0, 0))
        t.paint(sl, E.aa(np.abs(q - r + 1) - 1.0), E.rc("gun", 0.62 - 0.38 * (X + Y) / (1.4 * r)))
        t.paint(sl, E.aa(q - r + 3), E.rc("gun", np.clip(0.10 + 0.40 * (X + Y) / (1.4 * r) + 0.2, 0, 1)))
        ws = E.bwin([(cx, cy)], r + 6, "w")
        qw = np.hypot(E.XW[ws] - cx, E.YW[ws] - cy * E.ASPECT)
        i = np.select([qw < 2.2, qw < 4.0, qw < 5.6, qw < r - 2.4], [0, 1, 2, 3], -1)
        t.label(ws, i >= 0, g_con + np.maximum(i, 0))


def speakers(t, faces, g_con):
    """The slingshots: a wedge cabinet in black tolex, a driver on a chrome ring, two bolts."""
    XM, YM, XW, YW = E.XM, E.YM, E.XW, E.YW
    for sl, d, tri in faces:
        X, Y = XM[sl], YM[sl]
        a = E.aa(d + 2.6)
        t.paint(sl, a, E.rc("gun", 0.16 + 0.10 * np.mod(np.floor(X) + np.floor(Y / E.ASPECT), 2)), cover=True)
        t.wall[sl] *= 1 - a
        t.paint(sl, E.aa(np.abs(d + 3.0) - 0.5) * (d < -1.5), E.col("magenta", 3))
        c = E.sling_star(tri)
        q = np.hypot(X - c[0], Y - c[1])
        lit = np.clip(0.55 - 0.45 * ((X - c[0]) * 0.55 + (Y - c[1]) * 0.83) / 7.0, 0, 1)
        t.paint(sl, E.aa(q - 9.0), (0, 0, 0))
        t.paint(sl, E.aa(np.abs(q - 8.1) - 0.85), E.rc("wall", lit))
        ws = E.bwin(tri, 8, "w")
        qw = np.hypot(XW[ws] - c[0], YW[ws] - c[1])
        k = np.select([qw < 2.0, qw < 4.0, qw < 5.8, qw < 7.3], [0, 1, 2, 3], -1)
        t.label(ws, k >= 0, g_con + np.maximum(k, 0))
        # the horn above it
        sg = 1 if tri[0][0] < 150 else -1
        hx, hy = tri[0][0] + 4.6 * sg, (tri[0][1] + 14) * E.ASPECT
        hq = E.sd_box(X, Y, hx - 1.6, hy - 2.4, hx + 1.6, hy + 2.4)
        t.paint(sl, E.aa(hq - 1.0), E.col("gun", 5))
        t.paint(sl, E.aa(hq), (0, 0, 0))


def vector_sheet(t):
    """The bumpers' ground: black glass let into the floor, and under it a sheet of small vector
    balls caught in mid-wave, joined by wires. The three bumpers are three of them come to the top."""
    sl = E.mwin(40, 78, 262, 130)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, 50 + 16, 82.5 * A + 16, 250 - 16, 124.5 * A - 16) - 16
    t.paint(sl, E.aa(d - 2.4), (0, 0, 0.01))
    t.paint(sl, E.aa(np.abs(d - 1.0) - 0.9), E.rc("wall", 0.14 + 0.18 * -lit_of(d)))
    g = np.clip((Y / A - 82) / 42.0, 0, 1)
    t.paint(sl, E.aa(d), E.rc("wash", 0.02 + 0.22 * g ** 1.6))
    rows, cols = 6, 15
    pt = {}
    for j in range(rows):
        z = 1.0 + 0.36 * (rows - 1 - j)                    # the far row first
        for i in range(cols):
            u = i - (cols - 1) / 2.0
            h = math.sin(u * 0.85 + j * 0.9) * 3.4
            pt[i, j] = (150 + u * 25.0 / z, (74 + 49.0 / z ** 0.85 + h / z) * A, 3.7 / z)
    inside = E.aa(d + 1.2)
    for j in range(rows):
        f = 0.24 + 0.09 * j
        for i in range(cols):
            for q in ((i + 1, j), (i, j + 1)):
                if q in pt:
                    a_, b_ = pt[i, j], pt[q]
                    s2 = E.bwin([(a_[0], a_[1] / A), (b_[0], b_[1] / A)], 3)
                    k = E.aa(E.sd_seg(E.XM[s2], E.YM[s2], a_[:2], b_[:2]) - 0.28)
                    m = np.zeros((E.MH, E.MW), np.float32)
                    m[s2] = k
                    t.paint(sl, m[sl] * inside * 0.8, E.rc("blue", f * 0.8))
    for j in range(rows):
        for i in range(cols):
            x, y, rr = pt[i, j]
            q = np.hypot(X - x, Y - y)
            lam = np.clip(0.62 - ((X - x) * 0.55 + (Y - y) * 0.83) / rr * 0.42, 0, 1)
            t.paint(sl, E.aa(q - rr - 0.6) * inside, (0, 0, 0.02))
            t.paint(sl, E.aa(q - rr) * inside, E.rc("blue", (0.26 + 0.10 * j) * lam ** 1.3 * 1.25))


def woofer(t, p, r, g_con):
    """A driver let into the floor under a flat steel grille: the ball rolls across it."""
    c = E.T(p)
    sl = E.bwin([p], r + 8)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
    q = np.hypot(X, Y)
    lit = np.clip(0.5 + 0.5 * (X * 0.55 + Y * 0.83) / r, 0, 1)
    t.paint(sl, E.aa(q - r - 2.2), (0, 0, 0))
    t.paint(sl, E.aa(np.abs(q - r) - 1.6), E.rc("gun", 0.42 + 0.5 * (1 - lit)))
    for k in range(8):
        a = (k + 0.5) * math.pi / 4
        b = np.hypot(X - r * math.cos(a), Y - r * math.sin(a))
        t.paint(sl, E.aa(b - 0.9), E.col("black", 0))
    t.paint(sl, E.aa(q - r + 1.8), E.rc("gun", 0.05 + 0.30 * lit))
    ws = E.bwin([p], r + 8, "w")
    Xw, Yw = E.XW[ws] - c[0], E.YW[ws] - c[1]
    qw = np.hypot(Xw, Yw)
    i = np.select([qw < r * 0.26, qw < r * 0.48, qw < r * 0.68, qw < r - 2.2], [0, 1, 2, 3], -1)
    holes = ((np.floor(E.XW[ws]).astype(int) + np.floor(E.YW[ws] / E.ASPECT).astype(int) % 2) % 2 == 0) | (qw < r * 0.26)
    t.label(ws, (i >= 0) & holes, g_con + np.maximum(i, 0))


def logo(t, g_cop):
    """VBLANK, cut from plate and chromed: the bevel is art, the face is the copper run."""
    x0, x1 = 51.0, 249.0
    sl = E.mwin(40, 4, 262, 56)
    X, Y = E.XM[sl], E.YM[sl]
    top = lambda x: 9.5 + 15.0 * ((x - 150) / 99.0) ** 2  # noqa: E731
    bot = lambda x: 41.5 + 1.5 * ((x - 150) / 99.0) ** 2  # noqa: E731
    d = logo_shape(X, Y, x0, x1, top, bot)
    glow = np.exp(-np.maximum(d, 0) / 6.0)                 # it lights the sky behind it
    t.paint(sl, 0.55 * glow * (d > 0), E.rc("magenta", 0.25 + 0.35 * glow))
    dep = 9                                                # the plate's thickness, far edge first
    for k in range(dep, 0, -1):
        dk = np.roll(d, (k, k // 3), (0, 1))
        if k == dep:
            t.paint(sl, 0.6 * E.aa(np.roll(dk, (5, 4), (0, 1)) - 1), (0, 0, 0))
            t.paint(sl, E.aa(dk - 1.1), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(dk), E.rc("blue", 0.02 + 0.66 * (1 - k / (dep + 1.0)) ** 1.1))
    lit = lit_of(d)
    t.paint(sl, E.aa(d - 1.0), (0, 0, 0.02), cover=True)
    # chrome: what each facet of the bevel sees of the room, sky above and floor below
    q = np.where(lit > 0, 0.62 + 0.38 * lit, 0.40 + 0.34 * lit)
    q = q + 0.10 * np.sin(X * 0.23 + Y * 0.11)
    t.paint(sl, E.aa(d), E.rc("wall", np.clip(q, 0.03, 1)))
    t.paint(sl, E.aa(d + 2.6), (0, 0, 0.03))
    ws = E.wwin(40, 4, 262, 56)
    dw = world(d)
    y = np.arange(ws[0].start, ws[0].stop)[:, None] + np.zeros(dw.shape, int)
    t.label(ws, dw < -2.5, g_cop + ((y - 8) // 2) % 16)
    for sx, sy, n in ((60, 24, 4), (149, 10, 5), (241, 27, 4), (118, 12, 3)):   # sparkles where the light catches
        for k in range(-n, n + 1):
            f = 1 - abs(k) / (n + 1.0)
            t.px(sx + k, sy, E.col("wall", 7), f)
            t.px(sx, sy + k, E.col("wall", 7), f)
            t.lab[sy, sx + k] = 0
            t.lab[sy + k, sx] = 0


def vball(t, p, ramp, idx):
    """A shaded vector ball on a chrome foot: static shading, a glint and a ring that play."""
    c = E.T(p)
    sl = E.bwin([p], 20)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
    r, R = np.hypot(X, Y), 13.0
    t.paint(sl, E.aa(r - 14.9), (0, 0, 0), cover=True)
    nx, ny = X / R, Y / R
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    lam = np.clip(-0.48 * nx - 0.60 * ny + 0.64 * nz, 0, 1)
    rim = np.clip(0.55 * nx + 0.70 * ny - 0.42, 0, 1) * (1 - nz) * 1.7   # light come back up off the floor
    t.paint(sl, E.aa(r - R), E.rc(ramp, 0.04 + 0.80 * lam ** 1.15 + rim), cover=True)
    # the room in it: the truss's reflection, a thin bright arc
    q = np.hypot(X + 1.0, Y + 1.5)
    arc = E.aa(np.abs(q - 9.6) - 0.5) * (X < 1) * (Y < 2)
    t.paint(sl, arc * 0.55, E.rc(ramp, 1.0))
    ws = E.bwin([p], 20, "w")
    Xw, Yw = E.XW[ws] - c[0], E.YW[ws] - c[1]
    rw = np.hypot(Xw, Yw)
    g = np.hypot(Xw + 4.4, (Yw + 5.4) * 1.15)
    b4 = np.tile(E.BAYER4, (20, 20))[ws[0].start % 4:, ws[1].start % 4:][:g.shape[0], :g.shape[1]]
    t.label(ws, (g + 2.6 * (b4 - 0.5) < 4.4) & (rw < R - 1.5), idx + 1)
    t.label(ws, g < 2.4, idx)
    t.label(ws, (rw >= R + 0.1) & (rw < R + 1.6), idx + 2)


def rig(t, g_cop, g_stage, r, a):
    """The circular truss over the stage: two tubes, a lattice, eight lamps on yokes; and the
    stage's own lip and the well in its middle."""
    FULL, aa, rc, col = E.FULL, E.aa, E.rc, E.col
    T0, T1 = L["truss"]
    R0 = L["stage_r"]
    X, Y = E.XM - SC[0], E.YM - SC[1]
    up = -(np.cos(a) * 0.55 + np.sin(a) * 0.83)            # +1 where the ring faces the light
    # its shadow, then the dark between the tubes
    sh = np.hypot(X - 3.0, Y - 4.5)
    t.paint(FULL, 0.60 * aa(np.abs(sh - (T0 + T1) / 2) - (T1 - T0) / 2 - 0.5) * (r > T1), (0, 0, 0.01))
    t.paint(FULL, aa(np.abs(r - (T0 + T1) / 2) - (T1 - T0) / 2), col("glass", 0))
    mid, wid = (T0 + T1) / 2, (T1 - T0)
    n = 40
    s = np.mod(a / (2 * math.pi) * n, 1.0)
    pitch = 2 * math.pi * mid / n
    zig = (np.abs(s * 2 - 1) * 2 - 1) * (wid / 2 - 1.2)
    dz = np.abs((r - mid) - zig) * 0.66
    node = np.minimum(s, 1 - s) * pitch
    for off, c in ((0.9, 0.10), (0.0, 0.50)):
        t.paint(FULL, aa(np.hypot(0, dz) - 0.62 - off * 0.6) * (np.abs(r - mid) < wid / 2), rc("wall", c + 0.18 * up * (off == 0)))
    t.paint(FULL, aa(node - 0.55) * (np.abs(r - mid) < wid / 2), rc("wall", 0.34 + 0.14 * up))
    for rr, w_ in ((T0 + 0.6, 1.25), (T1 - 0.6, 1.45)):
        q = (r - rr) / w_
        t.paint(FULL, aa(np.abs(r - rr) - w_ - 0.8), (0, 0, 0.02))
        t.paint(FULL, aa(np.abs(r - rr) - w_), rc("wall", np.clip(0.52 + 0.40 * up * q - 0.10 * np.abs(q), 0.05, 1)))
    # couplers: where the truss's quarters bolt together
    for k in range(8):
        a0 = k * math.pi / 4
        s_ = X * math.cos(a0) + Y * math.sin(a0)
        w_ = -X * math.sin(a0) + Y * math.cos(a0)
        d = E.sd_box(s_, w_, T0 - 1.0, -2.6, T1 + 1.0, 2.6)
        t.paint(FULL, aa(d - 0.7), (0, 0, 0))
        t.paint(FULL, aa(d), rc("gun", 0.72 + 0.22 * lit_of(d)))
        t.paint(FULL, aa(np.abs(w_) - 0.4) * (d < -1), col("gun", 1))
    # the stage's lip: a chrome trim ring, the light catching it where it faces up and left
    t.paint(FULL, aa(np.abs(r - (R0 + 0.4)) - 1.5), (0, 0, 0))
    t.paint(FULL, aa(np.abs(r - (R0 + 0.6)) - 0.8), rc("wall", np.clip(0.42 - 0.42 * up, 0.12, 0.95)))
    # the lamps
    ws = FULL_W()
    Xw, Yw = E.XW - SC[0], E.YW - SC[1]
    for k in range(8):
        a0 = (k + 0.5) * math.pi / 4
        ca, sa = math.cos(a0), math.sin(a0)
        s_, w_ = X * ca + Y * sa, -X * sa + Y * ca
        # yoke, body (a can, wide at the mouth), cooling fins, lens
        yk = np.minimum(E.sd_box(s_, np.abs(w_), 86.5, 5.6, 97, 6.6), E.sd_box(s_, w_, 96.4, -6.6, 97.6, 6.6))
        body = np.maximum(np.maximum(83.0 - s_, s_ - 103.0), np.abs(w_) - (5.0 - 0.09 * (s_ - 83)))
        sh_ = np.roll(np.roll(aa(np.minimum(body, yk)), 7, 0), 5, 1)
        t.paint(FULL, 0.55 * sh_, (0, 0, 0))
        t.paint(FULL, aa(yk - 0.8), (0, 0, 0))
        t.paint(FULL, aa(yk), rc("wall", 0.40 + 0.25 * lit_of(yk)))
        t.paint(FULL, aa(body - 0.9), (0, 0, 0))
        side = w_ / 5.0 * np.sign(-(-sa) * 0.55 - ca * 0.83 if abs(sa * 0.55 - ca * 0.83) > 0.05 else 1)
        t.paint(FULL, aa(body), rc("wall", np.clip(0.30 + 0.24 * side - 0.12 * side ** 2, 0.02, 1)))
        fin = (np.mod(s_, 3.0) < 1.0) & (s_ > 92) & (s_ < 101)
        t.paint(FULL, aa(body + 0.8) * fin, col("gun", 2))
        lens_ = np.hypot((s_ - 83.5) / 0.62, w_)
        t.paint(FULL, aa((lens_ - 5.2) * 0.62), rc("wall", 0.75))
        sw, ww = Xw * ca + Yw * sa, -Xw * sa + Yw * ca
        lw = np.hypot((sw - 83.5) / 0.62, ww)
        t.label(ws, lw < 4.0, g_cop + (2 * k + 1) % 16)
        g = np.hypot(X - 83.0 * ca + 1.2, Y - 83.0 * sa + 1.2) < 0.9
        gw = world(g.astype(np.float32)) > 0.5
        t.lab[gw] = 0
        t.paint(FULL, g.astype(np.float32), col("wall", 7))
    # the well: the capture
    q = r
    wr = L["well_r"]
    t.paint(FULL, aa(q - wr - 1.6), (0, 0, 0))
    t.paint(FULL, aa(np.abs(q - wr) - 1.3), rc("wall", np.clip(0.55 + 0.45 * up, 0.08, 1)))
    t.paint(FULL, aa(q - wr + 1.3), rc("glass", np.clip(0.45 - 0.55 * up * q / wr, 0, 0.8) * (q > 5.0)))


def ramp(t, g_twi, g_ch):
    """The twister: a four-sided bar in two colours that seems to turn, between chrome rails, over
    a black bed; then two wires that carry the ball down the left side."""
    XM, YM, aa, rc, col, T = E.XM, E.YM, E.aa, E.rc, E.col, E.T
    solid, wire = E.ramp_line(L)
    rw = L["ramp_w"]
    rs = E.bwin(L["ramp"], 30)
    X, Y = XM[rs], YM[rs]

    def cut(p, q, X=X, Y=Y):
        ln = math.hypot(q[0] - p[0], q[1] - p[1])
        return ((X - p[0]) * (q[0] - p[0]) + (Y - p[1]) * (q[1] - p[1])) / ln

    best, tr, s, ln = signed_path(X, Y, solid)
    h0, h1 = cut(solid[0], solid[1]), cut(solid[-1], solid[-2])
    inb = np.minimum(h0, h1)
    m_len, wide = 40.0, 7.5                                # the mouth opens like a funnel
    half = rw + wide * np.clip((m_len - h0) / m_len, 0, 1) ** 1.4 * (np.abs(cut(solid[0], solid[1])) < 60)
    bed = np.maximum(best - half, -inb)
    rise = np.clip(h0 / 60.0, 0, 1)
    sh = np.roll(np.roll(aa(bed - 1) * (0.3 + 0.7 * rise), 11, 0), 7, 1)
    t.paint(rs, sh * 0.62 * (1 - aa(bed)), (0, 0, 0.01))
    t.paint(rs, aa(bed - 2.0), (0, 0, 0.01), cover=True)
    t.paint(rs, aa(bed + 1), rc("glass", 0.02 + 0.25 * (1 - rise)), cover=True)
    rail = np.maximum(np.abs(best - half) - 1.35, -inb)
    q = lit_of(np.maximum(best - half, -1e3))
    t.paint(rs, aa(rail - 0.9), (0, 0, 0.02))
    side = np.clip((best - half) / 1.35, -1, 1)
    t.paint(rs, aa(rail), rc("wall", np.clip(0.62 + 0.36 * side * q - 0.10 * np.abs(side), 0.1, 1)), cover=True)
    # hangers: brackets under the rails, every so often
    hang = np.maximum(np.maximum(np.abs(np.mod(s, 46.0) - 23.0) - 1.6, np.abs(best - half) - 2.8), -inb + 30)
    t.paint(rs, aa(hang - 0.7), (0, 0, 0))
    t.paint(rs, aa(hang), rc("wall", 0.55 + 0.4 * q * side), cover=True)
    # the sill and its posts
    md = ((solid[1][0] - solid[0][0]), (solid[1][1] - solid[0][1]))
    k = math.hypot(*md)
    md = (md[0] / k, md[1] / k)
    # the flap: rolled steel from the floor up into the bed, three chevrons cut in it
    fl = np.maximum(best - half + 1.4, np.maximum(-h0, h0 - 20.0))
    t.paint(rs, aa(fl), rc("wall", np.clip(0.44 - 0.024 * h0, 0, 1)), cover=True)
    t.paint(rs, aa(np.maximum(np.abs(h0 - 1.2) - 1.0, fl)), col("wall", 5))
    tm = np.abs((X - solid[0][0]) * -md[1] + (Y - solid[0][1]) * md[0])
    for k in range(2):
        cv = np.maximum(np.abs(h0 - (8.0 + 6.5 * k) + tm * 0.62 - 1.0) - 1.25, tm - 8.0)
        t.paint(rs, aa(np.maximum(cv, fl) - 0.7), (0, 0, 0.02))
        t.paint(rs, aa(np.maximum(cv, fl)), col("magenta", 4))
    for sg in (1, -1):
        pp = (solid[0][0] - sg * md[1] * (rw + wide), solid[0][1] + sg * md[0] * (rw + wide))
        dp = np.hypot(X - pp[0], Y - pp[1]) - 2.6
        t.paint(rs, aa(dp - 0.9), (0, 0, 0))
        t.paint(rs, aa(dp), rc("wall", 0.80 - 0.4 * np.clip((X - pp[0] + Y - pp[1]) / 5.0, -1, 1)), cover=True)
    # the wires
    d2, _, s2, ln2 = signed_path(X, Y, wire)
    g0, g1 = cut(wire[0], wire[1]), cut(wire[-1], wire[-2])
    inw = np.minimum(g0, g1 + 2)
    t.paint(rs, 0.40 * np.roll(np.roll(aa(np.maximum(np.abs(d2 - 4.0) - 0.7, -inw)), 7, 0), 5, 1), (0, 0, 0))
    t.paint(rs, 0.88 * aa(np.maximum(d2 - 4.0, -inw)), rc("glass", 0.10), cover=True)
    wires = np.maximum(np.abs(d2 - 4.0) - 0.7, -inw)
    hoop = np.maximum(np.maximum(np.abs(np.mod(s2 + 9, 26.0) - 1.0) - 0.7, d2 - 5.2), -inw)
    t.paint(rs, aa(np.minimum(wires, hoop) - 0.8) * 0.8, (0, 0, 0.02))
    t.paint(rs, aa(hoop), col("wall", 2), cover=True)
    t.paint(rs, aa(wires), rc("wall", 0.80 - 0.14 * np.sign(d2 - 4.0)), cover=True)
    # -- the bar itself: labels. phase = along the bar + round it, so a shift along IS a turn
    ws = E.bwin(L["ramp"], 30, "w")
    Xw, Yw = E.XW[ws], E.YW[ws]
    b_, tw, sw, _ = signed_path(Xw, Yw, solid)
    Rb = rw - 2.3
    al = np.arcsin(np.clip(tw / Rb, -1, 1)) / math.pi
    b8 = np.tile(E.BAYER8, (H // 8 + 2, W // 8 + 1))[ws[0], ws[1]]
    ph = sw / 40.0 + al
    k = np.floor(ph * 8 + (b8 - 0.5) * 0.55).astype(int) % 8
    c0, c1_ = cut(solid[0], solid[1], Xw, Yw), cut(solid[-1], solid[-2], Xw, Yw)
    m = (np.abs(tw) < Rb) & (b_ < Rb) & (c0 > 17) & (c1_ > 1.0)
    edge = np.clip((1 - np.abs(tw) / Rb) / 0.12, 0, 1)     # the bar turns away from the eye at its edges
    m &= (0.40 + 0.60 * edge > b8)
    m &= np.clip((c0 - 14) / 14.0, 0, 1) > b8 * 0.9         # and comes up out of the bed at the mouth
    t.label(ws, m, g_twi + k)
    b2, _, s2, _ = signed_path(Xw, Yw, wire)               # beads of light down the wire
    m = (b2 < 1.15) & (np.mod(s2, 8.0) < 3.0) & (s2 > 4) & (s2 < ln2 - 6)
    t.label(ws, m & (t.lab[ws] == 0), g_twi + np.floor(s2 / 8.0).astype(int) % 8)


def plate(t, x0, y0, x1, y1, cut=0.0, shade=0.42):
    """A rack unit's face: rolled steel with a bevelled edge, a shadow and four rack screws."""
    sl = E.mwin(x0 - 6, y0 - 6, x1 + 8, y1 + 9)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x0 + 1.5, y0 * A + 1.5, x1 - 1.5, y1 * A - 1.5) - 1.5
    if cut:
        k = (np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2 + (y0 * A - Y)) * 0.7071 + cut * 0.7071
        d = np.maximum(d, k)
    t.paint(sl, 0.6 * np.roll(np.roll(E.aa(d - 0.5), 8, 0), 5, 1), (0, 0, 0))
    t.paint(sl, E.aa(d - 1.0), (0, 0, 0.01))
    lit = lit_of(d)
    k = E.smooth(0.4, 2.2, -d)
    brush = 0.05 * np.sin(Y * 5.1) + 0.04 * np.sin(X * 0.07 + Y * 0.3)
    t.paint(sl, E.aa(d), E.rc("gun", np.clip((shade + brush) * k + (0.62 + 0.42 * lit) * (1 - k), 0, 1)), cover=False)
    return sl, d


def screws(t, pts):
    for x, y in pts:
        t.stamp(x - 1, y - 1, np.ones((3, 3), bool), E.col("gun", 0))
        t.stamp(x - 1, y - 1, np.array([[1, 1, 0], [1, 1, 0], [0, 0, 0]], bool), E.col("wall", 4))
        t.stamp(x, y, np.ones((1, 1), bool), E.col("gun", 1))


def glass_frame(t, x, y):
    """A display's window: a chrome trim round black glass."""
    sl = E.mwin(x - 5, y - 5, x + 133, y + 53)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, x - 2, (y - 2) * A, x + 130, (y + 50) * A) - 0.8
    t.paint(sl, E.aa(d - 0.8), (0, 0, 0))
    t.paint(sl, E.aa(d), E.rc("wall", 0.42 - 0.40 * lit_of(d)))
    d = E.sd_box(X, Y, x - 1, (y - 1) * A, x + 129, (y + 49) * A)
    t.paint(sl, E.aa(d), (0, 0, 0))


def console(t, g_a, g_b):
    """Display 1 in a rack: the pattern in the middle, two meters each side of it."""
    x0, y0, x1, y1 = CONSOLE
    plate(t, x0, y0, x1, y1, cut=11.0)
    glass_frame(t, *L["d1"])
    screws(t, [(x0 + 14, y0 + 4), (x1 - 14, y0 + 4)])
    for i, mx in enumerate((62, 72, 221, 231)):
        t.stamp(mx - 1, 164, np.ones((36, 8), bool), (0, 0, 0))
        t.stamp(mx - 1, 200, np.ones((1, 8), bool), E.col("gun", 5))
        t.stamp(mx + 6, 164, np.ones((36, 1), bool), E.col("gun", 5))
        g = g_a if i in (0, 3) else g_b
        for k in range(8):
            y = 165 + 4 * (7 - k) + 1
            t.lab[y:y + 3, mx:mx + 6] = g + k
    for x, s in ((62, "D"), (72, "B"), (221, "C"), (231, "L")):
        t.text(x + 1, 203, s, E.col("wall", 3))


def rack2(t, g_fa):
    """Display 2, and under it the bonus ladder as five lit fader caps."""
    x0, y0, x1, y1 = RACK2
    plate(t, x0, y0, x1, y1)
    glass_frame(t, *L["d2"])
    y = 504
    plate(t, 98, y, 202, y + 14, shade=0.30)
    for i in range(5):
        x = 103 + 20 * i
        t.stamp(x - 1, y + 2, np.ones((10, 16), bool), (0, 0, 0))
        t.stamp(x - 1, y + 12, np.ones((1, 16), bool), E.col("gun", 5))
        t.lab[y + 3:y + 11, x:x + 14] = g_fa + i
        t.lab[y + 3, [x, x + 13]] = t.lab[y + 10, [x, x + 13]] = 0
        m = E.text_mask("%dX" % (i + 2))
        t.lab[y + 5:y + 10, x + 3:x + 3 + m.shape[1]][m] = 0
        t.stamp(x + 3, y + 5, m, E.col("black", 0))
        t.stamp(x + 1, y + 3, np.ones((1, 12), bool), E.col("wall", 6))
        t.lab[y + 3, x + 1:x + 13] = 0


def drops(t, g_gr):
    """G R E E T Z: six drop targets standing in a slot."""
    x0, y0 = L["drops"][0]
    y1 = L["drops"][-1][1] + 12
    t.stamp(x0 - 2, y0 - 3, np.ones((y1 - y0 + 4, 14), bool), E.col("black", 0), cover=True)
    t.stamp(x0 - 2, y0 - 3, np.ones((y1 - y0 + 4, 1), bool), E.col("gun", 5))
    t.stamp(x0 - 2, y0 - 3, np.ones((1, 14), bool), E.col("gun", 5))
    t.stamp(x0 + 11, y0 - 3, np.ones((y1 - y0 + 4, 1), bool), E.col("gun", 2))
    f5 = dict(E.F5)
    for i, ch in enumerate(L["drop_word"]):
        x, y = L["drops"][i]
        t.lab[y:y + 11, x:x + 10] = g_gr + i
        m = E.text_mask(ch, f5)
        t.lab[y + 2:y + 9, x + 2:x + 2 + m.shape[1]][m] = 0
        t.stamp(x + 2, y + 2, m, E.col("black", 0))
        t.lab[y, x:x + 10] = 0
        t.stamp(x, y, np.ones((1, 10), bool), E.col("wall", 6))
        t.lab[y + 10, x:x + 10] = 0
        t.stamp(x, y + 10, np.ones((1, 10), bool), E.col("wall", 2))


def stars(t, g_st, sky, glassy, free, rng):
    """Three layers of stars, each on short tracks: five steps, one lit, so a star crosses its
    track and the next begins. The far layer takes short slow steps, the near one long quick ones."""
    r = np.hypot(E.XW - SC[0], E.YW - SC[1])
    ok_sky = (sky < -2) & free & (t.lab == 0)
    dark = E.reduce2(t.rgb).max(-1) < 0.20
    low = (E.YW / A > 505) & (E.YW / A < 556) & (E.XW > 34) & (E.XW < 266)
    low |= (E.YW / A > 70) & (E.YW / A < 81) & (E.XW > 78) & (E.XW < 222)      # keep off the lettering
    ok_gl = glassy & free & (t.lab == 0) & dark & (r > 100) & ~low
    used = np.zeros((H, W), bool)
    for layer, (step, n_sky, n_fl) in enumerate(((2, 120, 50), (3, 70, 34), (5, 36, 14))):
        for ok, n in ((ok_sky, n_sky), (ok_gl, n_fl)):
            ys, xs = np.nonzero(ok)
            for j in rng.integers(0, len(ys), n):
                y, x = int(ys[j]), int(xs[j])
                k0 = int(rng.integers(0, 5))
                if used[max(0, y - 1):y + 2, max(0, x - 2):x + step * 5 + 2].any():
                    continue
                for k in range(5):
                    q = x + k * step
                    if q < W - 1 and ok[y, q]:
                        t.lab[y, q] = g_st[layer] + (k0 + k) % 5
                        used[y, q] = True


# ------------------------------------------------------- scenes, events, ball --
def scenes(t):
    base = [E.dac(c) for c in E.TABLE]
    w0, wn = E.RAMP0["wash"], len(E.R["wash"])
    lum = [0.045, 0.085, 0.14, 0.22, 0.34, 0.54]

    def wash(hue):
        """The room's light in another colour: the art's six wash colours, rewritten."""
        a = list(base)
        top = K.lerp(hue, WHT, 0.10)
        for k in range(wn):
            a[w0 + k] = mul(top, lum[k] * 1.55)
        return a

    F, B2 = BAR // 32, 2 * BEAT // 16

    def tint(sid, label, note, fn, hs, ck, tw, hue):
        t.scene(sid, label, note, art=wash(hue), runs={
            "stage": (stage(fn), F), "copper": (copper(hs), F), "checker": (checker(*ck), B2), "twister": (twister(*tw), B2),
            "cones": (cones(hs[0]), B2), "balls": (balls(cols=(hs[0], hs[1 % len(hs)], hs[2 % len(hs)])), F)})

    t.scene("tunnel", "TUNNEL", "The first effect: falling through a twisted tube, a ring a beat.")
    tint("plasma", "PLASMA", "Three waves added together and looked up in a wheel of colour.", fx_plasma,
         [(255, 110, 60), (60, 200, 170), (190, 40, 190), (255, 214, 90)], ((30, 122, 124), (22, 6, 44)),
         ((255, 170, 60), (150, 40, 210)), (60, 170, 190))
    tint("fire", "FIRE", "Heat runs out from the middle. The copper turns to embers and the room to orange.", fx_fire,
         [(255, 90, 16), (255, 176, 40), (220, 30, 20), (255, 120, 30)], ((160, 54, 14), (22, 6, 6)),
         ((255, 150, 30), (196, 26, 20)), (255, 110, 40))
    tint("rays", "RAYS", "Two sets of beams turning against each other.", fx_rays,
         [(60, 160, 255), (120, 230, 255), (90, 90, 255), (190, 210, 255)], ((56, 90, 190), (6, 8, 30)),
         ((90, 200, 255), (70, 70, 230)), (80, 130, 255))
    tint("checker", "CHECKER", "Black and white squares pour out of the middle of the stage.", fx_checker,
         [(255, 200, 110), (240, 240, 255), (180, 110, 255), (240, 240, 255)], ((176, 160, 196), (30, 14, 56)),
         ((244, 240, 255), (130, 66, 220)), (170, 110, 255))
    # the tilt: the machine has gone down, and says so
    dead = [E.dac(mul(K.lerp(c, (sum(c) / 3.0,) * 3, 0.6), 0.36)) for c in base]
    for k in range(wn):
        dead[w0 + k] = mul((255, 30, 30), lum[k] * 0.62)
    red = lambda n, hi=0.0, m=16: [[mul((255, 30, 24), (0.75 if (f * 8 // m) % 2 == 0 else 0.10) * (hi or 1.0))] * n  # noqa: E731
                                   for f in range(m)]
    blk = lambda n, c=(9, 7, 12): [[c] * n]  # noqa: E731
    mt = [[(255, 40, 30) if k == 0 else (26, 6, 8) for k in range(8)]]
    t.scene("crash", "CRASH (TILT)", "Everything goes out but a red frame, flashing. No music.", art=dead, runs={
        "stage": (stage(fx_crash), 2 * F), "copper": (red(16, 0.45), 4 * F), "checker": (blk(8, (14, 6, 10)), BEAT),
        "twister": (blk(8, (26, 14, 20)), BEAT), "meter A": (mt, BEAT), "meter B": (mt, BEAT),
        "balls": ([[(96, 62, 84), (74, 40, 60), (26, 14, 20), (66, 92, 98), (44, 68, 76), (14, 22, 26), (104, 88, 70),
                    (82, 60, 38), (28, 18, 12)]], BEAT), "cones": (blk(4, (20, 18, 24)), BEAT), "stars far": (blk(5), BEAT),
        "stars mid": (blk(5), BEAT), "stars near": (blk(5), BEAT), "channels": (blk(4, (30, 8, 10)), BEAT),
        "greetz": (blk(6, (52, 24, 28)), BEAT), "faders": (blk(5, (44, 12, 12)), BEAT), "arrows": (red(4, 0.0), 4 * F),
        "shoot again": (red(1), 4 * F)})

    # one-shots
    n = 12

    def ring(a, b, f):
        d = a - (f * 1.5 - 0.15)
        v = math.exp(-(d / 0.13) ** 2) if d > 0 else math.exp(-(d / 0.34) ** 2)
        c = K.lerp(mul(fx_tunnel(a, b, f / 4), 0.45), (255, 90, 190), min(1, v * 1.2))
        return K.lerp(c, WHT, max(0.0, v - 0.55) * 1.8)

    def bright(fr, k):
        return [[K.lerp(c, WHT, k(f / len(fr))) for c in q] for f, q in enumerate(fr)]

    hit = lambda f: 0.92 * math.exp(-4.5 * f)  # noqa: E731
    t.event("beat", "KICK", {
        "stage": (stage(ring, n), 40), "cones": (bright(cones(MAG, 24)[:12], hit), 40),
        "balls": ([[K.lerp(c, WHT, hit(f / 12.0)) for c in balls()[8]] for f in range(12)], 40),
        "meter A": ([[mul(meters(0)[0][k], 1.0) if k < 8 - f * 0.7 else (14, 10, 24) for k in range(8)] for f in range(12)], 40),
        "checker": ([[K.lerp(c, WHT, 0.55 * hit(f / 12.0)) for c in checker((96, 58, 176), (12, 9, 30))[f]] for f in range(12)], 40)},
        "A shot on the beat: a ring runs out across the stage and every cone jumps.")

    def sweep(a, b, f):
        q = (b - f * 2) % 1
        v = max(0.0, 1 - 2.6 * min(q, 1 - q)) + 0.5 * max(0.0, 1 - 1.8 * q)
        c = cyc([MAG, ORA, (255, 236, 120), CYA, VIO], f * 1.0 + a * 0.6)
        return K.lerp(mul(c, 0.12 + 0.9 * min(1, v)), WHT, max(0.0, v - 0.7) * (1 - 0.4 * f))

    m = 24
    cw = []
    for f in range(m):
        fr = []
        for k in range(16):
            d = (15 - k) / 15.0 - (f / m * 2.2 - 0.3)
            fr.append(K.lerp(cyc(hs4(), k / 16.0 + f / m), WHT, math.exp(-(d / 0.20) ** 2)))
        cw.append(fr)
    t.event("sync", "SYNC", {
        "stage": (stage(sweep, m), 40), "copper": (cw, 40),
        "twister": (bright(twister(CYA, MAG, 24), lambda f: 0.6 * math.sin(math.pi * f)), 40),
        "greetz": ([[(255, 255, 255) if (f // 2 - k) % 6 < 2 else (60, 90, 130) for k in range(6)] for f in range(m)], 40),
        "faders": ([[(255, 240, 190) if (f // 2 - k) % 5 < 2 else (90, 56, 20) for k in range(5)] for f in range(m)], 40),
        "channels": ([[K.lerp((40, 40, 70), WHT, 1.0 if (f // 2 - k) % 4 < 2 else 0.0) for k in range(4)] for f in range(m)], 40)},
        "Four on the beat in a row: a bright sweep through everything.")


def hs4():
    return [MAG, ORA, CYA, VIO]


def ball_path():
    """A demonstration ball. Each leg is (x, y, seconds, pull): it moves evenly across and falls
    under gravity down the table, so a shot up slows and a drop quickens."""
    P = []
    now = 0.0

    def leg(x, y, dur, pull=1.0):
        nonlocal now
        if not P:
            P.append((x, y, now))
            return
        x0, y0, _ = P[-1]
        n = max(1, int(dur / 0.05))
        g = 420.0 * pull                                   # lines a second a second
        for i in range(1, n + 1):
            s = i / n
            P.append((x0 + (x - x0) * s, y0 + (y - y0) * s - 0.5 * g * dur * dur * s * (1 - s), now + dur * s))
        now += dur

    def along(pts, dur, ease=1.0):
        """Down or up a guide: constant distance a step, eased."""
        nonlocal now
        q = [(P[-1][0], P[-1][1])] + pts
        ln = [0.0]
        for a, b in zip(q, q[1:]):
            ln.append(ln[-1] + math.hypot(b[0] - a[0], (b[1] - a[1]) * A))
        n = max(2, int(dur / 0.05))
        for i in range(1, n + 1):
            s = (i / n) ** ease * ln[-1]
            j = min(len(q) - 2, max(k for k in range(len(ln)) if ln[k] <= s + 1e-6))
            f = (s - ln[j]) / max(1e-6, ln[j + 1] - ln[j])
            P.append((q[j][0] + (q[j + 1][0] - q[j][0]) * f, q[j][1] + (q[j + 1][1] - q[j][1]) * f, now + dur * i / n))
        now += dur

    def arch(x):                                           # the ball's centre, rolling round the arch
        if x < 150:
            return 60 - 47.5 * math.sqrt(max(0, 1 - ((x - 150) / 131.0) ** 2))
        return 74 - 61.5 * math.sqrt(max(0, 1 - ((x - 150) / 157.0) ** 2))

    P.append((307, 545, 0.0))
    now = 0.5
    P.append((307, 545, now))
    along([(307, 74)] + [(x, arch(x)) for x in range(306, 60, -6)], 1.35, 0.72)
    along([(x, arch(x)) for x in range(56, 21, -4)] + [(19, 66)], 0.35, 1.1)
    leg(34, 84, 0.25, 0.4)
    leg(76.5, 91, 0.45, 1.0)                               # off the wall and into the first ball
    leg(58, 104, 0.32, 1.0)
    leg(97, 122, 0.30, 0.6)                                # under it, and up between the first and the third
    leg(125, 112, 0.16, 0.3)
    leg(128, 92, 0.14, 0.3)
    leg(150, 85, 0.20, 0.8)
    leg(174.5, 98, 0.20, 0.8)                                # the second
    leg(175, 124, 0.24, 0.6)
    leg(158, 214, 0.55, 1.0)                               # over the pattern, and across the stage
    leg(151, 292, 0.32, 0.8)
    leg(150, 295, 0.10, 0)
    P.append((150, 295, now + 0.96))                       # held for two beats
    now += 0.96
    leg(176, 400, 0.62, 1.4)
    leg(190, 440, 0.16, 0.7)
    leg(206, 500, 0.24, 0.8)                               # to the right flipper
    along([(200, 535), (184, 545), (176, 549)], 0.30, 1.1)
    leg(55, 418, 0.34, 0.5)                                # up the left orbit
    along([(38, 392), (24, 366), (18, 344), (18, 134), (20, 66)] + [(x, arch(x)) for x in range(24, 270, 6)], 1.05, 0.88)
    along([(276, 60), (281, 82), (282, 134), (283, 344), (277, 372), (258, 404)], 1.00, 1.25)
    leg(150, 520, 0.55, 0.6)
    along([(118, 543), (124, 549)], 0.18, 1.0)             # the left flipper
    leg(226, 376, 0.30, 0.5)                               # up the twister
    solid, wire = E.ramp_line(L)
    along([(p[0], p[1] / A) for p in solid], 1.15, 0.84)
    along([(p[0], p[1] / A) for p in wire], 1.25, 1.25)
    along([(41, 500), (44, 512), (92, 536)], 0.42, 1.1)
    leg(112, 545, 0.14, 0.2)
    leg(52, 292, 0.42, 0.5)                                # the bank
    leg(92, 372, 0.50, 1.0)
    leg(118, 441, 0.36, 1.0)
    leg(141, 520, 0.36, 1.0)
    leg(150, 590, 0.26, 0.8)                               # and lost
    return P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--looks")
    a = ap.parse_args()
    t = build()
    idx = t.save(os.path.join(HERE, "out"))
    if a.looks:
        d = a.looks
        t.picture(idx, 0.5, sx=2).save(os.path.join(d, "whole.png"))
        t.strip(idx, (0.5,), tops=(0, 190), sx=3).save(os.path.join(d, "a.png"))
        t.strip(idx, (0.5,), tops=(300, 400), sx=3).save(os.path.join(d, "b.png"))
        ims = [np.asarray(t.picture(idx, 0.7, s["id"], sx=1)) for s in t.scenes]
        Image.fromarray(np.hstack(ims)).save(os.path.join(d, "scenes.png"))
    return t, idx


if __name__ == "__main__":
    main()
