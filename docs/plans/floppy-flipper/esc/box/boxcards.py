#!/usr/bin/env python3
"""The three options that would ask something of the two small cards, drawn as ../ecards.py draws: CROPS ONLY.

    python3 docs/plans/floppy-flipper/esc/box/boxcards.py            # out/cards.png

A (SEATED) and B (SUNK) want nothing: a small card's box is already outline, lid, drum and comb, black all round,
and neither the sole nor the wheels in the pit would say more there than the lines they would cost. C, D and E
change what is WHERE, so the small cards must follow. ecards.py is imported; nothing in it is changed.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(HERE))
import ecards as K  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

S, A, LA, LB, bq, bx, C2 = K.S, K.A, K.LA, K.LB, K.bq, K.bx, K.C2
poly, line, circ, rect, both, grow = K.poly, K.line, K.circ, K.rect, K.both, K.grow
HT = 18.5


def frame():
    return [(poly(S.BOX, 4.0), 0, 0), (poly(S.BOX, 2.0), 3, 1), (poly(S.BOX, -0.6), 0, 0)]


def sun(lid, u, w, r, rays, n=9):
    s = []
    for rad, c in ((1.7, (0, 0)), (0.8, (3, 1))):
        for k in range(n):
            a = math.radians(180 + 180.0 / (n - 1) * k)
            d = lambda q: bx(u + q * math.cos(a), w + q * math.sin(a))                     # noqa: E731,B023
            s.append((both(line([d(r + 1.6 + (0.8 if c[0] else 0)), d(rays)], rad), lid), c[0], c[1]))
    p = bx(u, w)
    return s + [(both(circ(p[0], p[1], r + 1.2), lid), 0, 0), (both(circ(p[0], p[1], r), lid), 3, 1)]


def star(u, w, r=4.4):
    p = bx(u, w)
    q = [(p[0] + (r if j % 2 == 0 else r * 0.42) * math.sin(math.pi * j / 5 - 0.33), p[1] - (r if j % 2 == 0 else r * 0.42) * math.cos(math.pi * j / 5 - 0.33) / A) for j in range(10)]
    return [(poly(q, 1.2), 0, 0), (poly(q), 3, 1)]


def works(k, u0, u1, bc, r, c0, c1, pitch=3.0):
    """Drum, pins and comb in three poses, as ecards.barrel, at another place and size."""
    s = [(bq(u0 - 2, bc - r - 1.4, u1 + 2, c1 + 1.0), 0, 0)]
    s += [(bq(u0, bc - r, u1, bc + r), C2, 0.25), (bq(u0, bc - r, u1, bc - r + 1.2), 2, 1), (bq(u0, bc + r - 1.0, u1, bc + r), 2, 1)]
    s += [(bq(u0 - 1, bc - r - 1, u0 + 1.4, bc + r + 1), 3, 1), (bq(u1 - 1.4, bc - r - 1, u1 + 1, bc + r + 1), 3, 1)]
    rng = np.random.default_rng(12)
    step = (2 * r - 3.0) / 3.0 / (2 if r > 7 else 1.33)
    for j in range(int((u1 - u0 - 5) / pitch)):
        ph = (int(rng.integers(0, 3)) + k) % 3
        for n in range(3):
            w = bc - r + 2.4 + step * (ph + 3 * n)
            if w < bc + r - 1.4:
                p = bx(u0 + 3.6 + pitch * j, w)
                s.append((rect(p[0] - 1, p[1] - 0.9, p[0] + 1, p[1] + 0.9), 3, 1))
    for j in range(int((u1 - u0 - 3) / 2.6)):
        u = u0 + 2.2 + 2.6 * j
        s.append((line([bx(u, c0), bx(u, c1 - 1)], 0.62), 1, 1))
    return s + [(bq(u0 + 0.8, c1 - 2.0, u1 - 0.8, c1), 1, 1)]


# ------------------------------------------------------------------------ C  CABINET
def c_box():
    up = lambda p: (p[0], p[1] - HT / A)                                                   # noqa: E731
    Cp, Dp = S.BOX[2], S.BOX[3]
    lid = bq(2.4, 2.4, LA - 2.4, 14.8)
    s = frame() + [(lid, C2, 0.25)] + sun(lid, LA / 2, 14.8, 4.8, 11.5, 7) + star(12, 8.6, 3.8) + star(LA - 12, 8.6, 3.8)
    s.append((bq(0, 15.0, LA, 16.4), 3, 1))
    front = poly([up(Dp), up(Cp), Cp, Dp], -0.4)
    s += [(front, 0, 0), (front, ("row", 0, 2), 0.25), (line([up(Dp), up(Cp)], 1.1), 3, 1)]
    for f in (0.335, 0.665):
        x, y = 52 + 72 * f, 314 - 22 * f
        s += [(rect(x - 3.2, y - 15.0, x + 3.2, y + 6.4), 0, 0), (rect(x - 2, y - 14.4, x + 2, y + 5.6), 1, 1), (rect(x - 0.8, y + 2.6, x + 0.8, y + 4.0), 0, 0)]
    return s


def c_song(k, lit=False):
    x, y = ((66.5, 301.5), (88.5, 295.5), (109.5, 288.5))[k]
    a = K.Bits(int(x - 3.5), int(round(y - 3.4)), K.SONG[k])
    return K.lens(a.x + 3.5, a.y + 3.5, 6.6, lit, a, (2, 2, 1)[k])


# ----------------------------------------------------------------------- D  MOVEMENT
def d_box():
    s = frame()
    hole = bq(2.0, 2.0, LA - 2.0, LB - 2.0)
    for (u, w, n) in ((70, 12, 20), (4, 14, 20)):
        g = S.wheel(bx(u, w), n, 2.6, "brass")
        s += [(both(K.gear(g), hole), C2, 0.25)]
    c = bx(LA / 2, 26)
    up = bq(0, 0, LA, 26.6)
    s += [(both(circ(c[0], c[1], 23.4), both(up, hole)), 0, 0), (both(circ(c[0], c[1], 21.8), both(up, hole)), 3, 1), (both(circ(c[0], c[1], 20.2), up), 0, 0)]
    half = both(circ(c[0], c[1], 19.6), up)
    s += [(half, C2, 0.25)] + sun(half, LA / 2, 26.4, 8.0, 17.6, 9)
    for u in (7.6, 65.0):
        s += [(bq(u - 5, 22, u + 5, 46), 0, 0), (bq(u - 3.6, 23, u + 3.6, 45), 1, 1), (bq(u - 2.2, 30, u + 2.2, 37), 0, 0), (bq(u - 1.2, 31, u + 1.2, 36), 3, 1)]
    for p, u in zip(K.SONGAT, (19, 45, 70)):
        a = bx(u, LB - 1)
        n = math.hypot(p[0] - a[0], (p[1] - a[1]) * A)
        q = (p[0] - (p[0] - a[0]) * 10.4 / n, p[1] - (p[1] - a[1]) * 10.4 / n)
        s = [(line([a, q], 2.0), 2, 1), (line([a, q], 0.9), 0, 0)] + s
    g = bx(LA + 3.4, 34.4)
    return s + K.solid(circ(g[0], g[1], 4.2, 6.0), 2, 1) + [(circ(g[0], g[1], 1.4), 0, 0)]


# ------------------------------------------------------------------------ E  STATION
P, Q = (156, 291), None


def e_shafts():
    s = []
    old = K_shafts()
    # the line shaft as it is, less the rod to the box and the two bevels that turned it
    keep = [q for n, q in enumerate(old)]
    s += keep
    for q in ([(149, 283), (163, 283), (160, 288), (152, 288)], [(147, 273), (147, 286), (151.5, 282.5), (151.5, 276.5)]):
        s.append((poly(q, 1.4), 0, 0))
    s.append((line([(150.4, 280.1), (120, 275)], 5.6), 0, 0))
    a, b = P, bx(LA - 7, 33.0)
    vx, vy = b[0] - a[0], (b[1] - a[1]) * A
    n = math.hypot(vx, vy)
    nx, ny = -vy / n, vx / n
    s.append((line([a, b], 9.4), 0, 0))
    for sg in (-1, 1):
        s.append((line([(a[0] + sg * nx * 7.4, a[1] + sg * ny * 7.4 / A), (b[0] + sg * nx * 6, b[1] + sg * ny * 6 / A)], 0.9), 2, 1))
    s += pulley(a, 7.4)
    return s


def pulley(c, r):
    return [(circ(c[0], c[1], r + 1.4), 0, 0), (circ(c[0], c[1], r), 2, 1), (circ(c[0], c[1], r - 1.8), 0, 0), (circ(c[0], c[1], 2.6), 3, 1)] + \
        [(line([(c[0] - (r - 1.6) * math.cos(t), c[1] - (r - 1.6) * math.sin(t) / A), (c[0] + (r - 1.6) * math.cos(t), c[1] + (r - 1.6) * math.sin(t) / A)], 0.7), 2, 1) for t in (0.5, 1.55, 2.6)]


def e_box():
    lid = bq(3.0, 3.0, LA - 3.0, 18.8)
    s = frame() + [(lid, C2, 0.25)] + sun(lid, LA / 2, 18.6, 5.2, 13.4) + star(12, 10) + star(LA - 12, 10) + [(bq(0, 19.4, LA, 21.0), 3, 1)]
    b = bx(LA - 7, 33.0)
    a = P
    vx, vy = b[0] - a[0], (b[1] - a[1]) * A
    n = math.hypot(vx, vy)
    nx, ny = -vy / n, vx / n
    m = (b[0] - vx / n * 22, b[1] - vy / n * 22 / A)                          # over the side of the case
    s.append((line([m, b], 8.2), 0, 0))
    for sg in (-1, 1):
        s.append((line([(m[0] + sg * nx * 6.4, m[1] + sg * ny * 6.4 / A), (b[0] + sg * nx * 6, b[1] + sg * ny * 6 / A)], 0.9), 2, 1))
    return s + pulley(b, 6.0)


def e_over():
    c0, c1, b_ = bx(37, 1.0), bx(52, 1.0), bx(LA - 9, 0.8)
    s = [(line([(112.6, 228.6), b_], 3.0), 0, 0), (line([(112.6, 228.6), b_], 1.6), 1, 1)]
    a0, a1 = (76.5, 230.0), (92.0, 229.0)
    s += [(line(q, 2.2), 0, 0) for q in ((a0, c0), (a1, c1))]
    for f in (0.28, 0.62):
        s.append((line([(a0[0] + (c0[0] - a0[0]) * f, a0[1] + (c0[1] - a0[1]) * f), (a1[0] + (c1[0] - a1[0]) * f, a1[1] + (c1[1] - a1[1]) * f)], 0.8), 2, 1))
    s += [(line(q, 1.1), 3, 1) for q in ((a0, c0), (a1, c1))]
    return s + [q for c in (c0, c1) for q in ((circ(c[0], c[1], 3.4), 0, 0), (circ(c[0], c[1], 2.4), 3, 1))]


K_shafts, K_layers = K.shafts, K.layers
ORIG = {n: getattr(K, n) for n in ("musicbox", "barrel", "song", "shafts", "layers")}
SET = {"o": {},
       "c": dict(musicbox=c_box, barrel=lambda k: works(k, 13, 62, 23.2, 5.6, 30.4, 35.4), song=c_song),
       "d": dict(musicbox=d_box, barrel=lambda k: works(k, 13, 59.6, 33.6, 8.8, 44.4, 51.6)),
       "e": dict(musicbox=e_box, barrel=lambda k: works(k, 9, 58.6, 31.6, 7.0, 40.6, 49.6), shafts=e_shafts)}
NAMES = dict(o="as it is", c="C  CABINET", d="D  MOVEMENT", e="E  STATION")


def plate(card, key):
    def layers():
        o = K_layers()
        if key == "c":                                                    # its lamps are in the box, not beside it
            songs = [q for q in o if q[0] and q[0].startswith("song")]
            o = [q for q in o if q not in songs]
            at = next(i for i, q in enumerate(o) if q[0] == "barrel")
            o[at + 1:at + 1] = songs
        if key == "e":
            at = next(i for i, q in enumerate(o) if q[0] == "trapbox")
            o.insert(at, ("over rail", e_over()))
        return o
    try:
        for n, f in SET[key].items():
            setattr(K, n, f)
        K.layers = layers
        return K.ground(card)
    finally:
        for n, f in ORIG.items():
            setattr(K, n, f)


def main():
    rows = []
    for key in "ocde":
        ims = []
        for card in (K.CGA, K.HERC):
            a = plate(card, key)
            a = K.with_flippers(card, a)
            y0, y1 = int(round(214 * card.sy)), int(round(372 * card.sy))
            ims.append(K.look(card, a[y0:y1, 0:200 * card.sx], 3))
            print(key, card.name, "%d bytes packed" % K.lz4(card, plate(card, key)))
        rows.append((key, ims))
    w, h = rows[0][1][0].size
    o = Image.new("RGB", (2 * (2 * w + 6) + 14, 2 * (h + 26)), (58, 60, 70))
    d = ImageDraw.Draw(o)
    for n, (key, ims) in enumerate(rows):
        x, y = (n % 2) * (2 * w + 20), (n // 2) * (h + 26)
        d.text((x + 6, y + 7), "%s: CGA, Hercules" % NAMES[key], fill=(235, 235, 235))
        for k, im in enumerate(ims):
            o.paste(im.resize((w, h), Image.NEAREST), (x + k * (w + 6), y + 22))
    o.save(os.path.join(HERE, "out", "cards.png"), optimize=True)


if __name__ == "__main__":
    main()
