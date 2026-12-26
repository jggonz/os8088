#!/usr/bin/env python3
"""ESCAPEMENT's music box, THE CABINET, finished: the one the owner chose (boxes.py's C), for the VGA.

    python3 docs/plans/floppy-flipper/esc/box/cabinet.py       # out/plates/f/

Separate painters, to be moved into ../../clockwork/tower/escapement.py; it is imported and not changed. BOXES.md has
the list of what replaces what. Every painter here takes the table and nothing else, as those it replaces do.

    musicbox     the cabinet: an open top with a mouth in its lid's edge under the trapdoor, a front, two straps
    drive_in     the last of the line shaft, a threaded rod, and the copper gland it enters by        (new)
    spinner      a paddle wheel in the alley, on the drum's own arbor, between two bearings
    run_arrows   the way in: the last two turn into the hole
    song_lamps   the three lamps, in the front
    barrel       everything that moves with the drum: pins, comb, end wheel, and the paddle wheel
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import boxes as B  # noqa: E402
import numpy as np  # noqa: E402
from boxes import ASP, C, E, LA, M, NIGHT, T, TAU, Sheet, at, cast, comb, drum, lines, rc, rivet, slide, works  # noqa: E402

HT = 21.0                                                                 # how tall the front stands, true units
SONGAT = ((65.0, 301.5), (88.0, 294.5), (111.0, 287.5))                   # the lamps, their radius the old one: 7.2
STRAPS = (0.34, 0.66)
MOUTH, SUN = 42.5, 18.5                                                   # u of the mouth, under the trapdoor, and of the sun
ARROWS = ((34.0, 254.6, -132), (34.8, 263.4, -108), (35.8, 272.4, -92), (36.5, 300, -90), (36.5, 310, -90))      # the way each points, degrees
WHEEL = (37.2, 285.0, 3.8, 7.4)                                           # the paddle wheel: middle, half its width, its radius (true)
GLAND = (123.2, 275.7)
SHAFT = ((146.0, 279.4), GLAND)


def musicbox(t):
    """A cabinet, seen a little from above. The song lamps are the stops in its front; the ball goes in at the top."""
    S = Sheet(t, 24)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    A_, B_, C_, D_ = (T(p) for p in M.BOX)
    Cu, Du = (C_[0], C_[1] - HT), (D_[0], D_[1] - HT)
    for f in STRAPS:                                                      # the straps' feet on the floor, flush
        x0, y0 = 52 + 72 * f, (314 - 22 * f) * ASP
        tab = E.sd_box(X, Y, x0 - 3.6, y0 - 2, x0 + 3.6, y0 + 10.0) - 0.8
        t.paint(S.sl, 0.7 * np.clip(1 - slide(tab, 3, 4) / 3, 0, 1) * (d > 0), NIGHT)
        t.paint(S.sl, E.aa(tab - 0.9) * (d > 0), NIGHT)
        t.paint(S.sl, E.aa(tab) * (d > 0), C.shade(tab, 1.1, "iron", 0.74))
    cast(t, S, (13, 14), 11.0, 0.80)
    for f in STRAPS:
        rivet(t, 52 + 72 * f, 314 - 22 * f + 5.4, 1.7, "iron", cover=False)
    S.put(E.aa(d), NIGHT)
    top = E.sd_poly(X, Y, [A_, B_, Cu, Du]) - 1.6
    front = E.sd_poly(X, Y, [Du, Cu, C_, D_]) - 1.4
    side = E.sd_poly(X, Y, [A_, Du, D_]) - 1.6
    h = Y - (314 * ASP - 26.4 * (X - 52) / 72.0)                          # above the front's foot: negative
    S.put(E.aa(side), M.oak(t, X, Y, Y, X, 0.16, S.sl))
    S.put(E.aa(front), M.oak(t, X, Y, X * 0.94 - Y * 0.34, h, 0.42 - 0.011 * (h + HT), S.sl))
    S.put((front < 0) & (h > -1.6), M.oak(t, X, Y, X, h, 0.24, S.sl))                          # the plinth
    S.put((front < 0) & (np.abs(h + 1.5) < 0.45), rc("oak", 0.85))
    S.put((front < 0) & (h < -HT + 2.0), rc("oak", 0.95))                                      # the lit lip of the top
    S.put((front < 0) & (np.abs(h + HT - 2.5) < 0.5), NIGHT)
    # the open top
    S.put(E.aa(top), M.oak(t, X, Y, u, w, 0.74, S.sl))
    S.put(E.aa(np.abs(top + 1.0) - 0.45), rc("brass", 0.52))
    inn = top + 3.4
    S.put(E.aa(inn - 0.5), NIGHT)
    keep = S.on.copy()
    S.on = keep & (inn < 0)
    wm = 57.3 - HT * 0.985                                                 # w of the open top's near edge
    B.silk(S, 1.4, 1.6, LA - 1.4, 14.2, (SUN, 14.0), r_sun=5.2, rays=11.0, r=0.2, stars=False, dark=1.25)
    for su, sw, k in ((59.0, 9.4, 0.86), (68.6, 6.6, 1.1)):                 # the sun comes up on one side, the stars go down on the other
        q, th = np.hypot(u - su, w - sw), np.arctan2(w - sw, u - su)
        S.put(q < k * (1.8 + 2.3 * np.abs(np.cos(2.5 * th)) ** 3), rc("brass", 0.78))
    S.put(np.abs(w - 14.8) < 0.8, rc("brass", 0.46))
    S.put(w > 15.6, rc("brass", np.clip(0.13 + 0.04 * np.sin(u * 2.2) * np.sin(w * 1.9), 0, 1)))
    S.put(np.clip(1 - (w - 15.6) / 4.0, 0, 1) * (w > 15.6), NIGHT, 0.7)
    S.put(np.clip(1 - (u - 1.8) / 5.0, 0, 1) * (w > 15.6), NIGHT, 0.7)
    drum(t, S, 13.0, 62.0, 22.0, 5.4)
    comb(t, S, 28.4, wm - 2.0, base=2.6)
    # the mouth: a slot in the lid's edge under the trapdoor, as wide as a ball, lipped with brass all round
    S.on = keep
    m = E.sd_box(u, w, MOUTH - 7.2, 3.0, MOUTH + 7.2, 4.4) - 2.2
    S.put(E.aa(m - 2.3), NIGHT)
    S.put(E.aa(m - 1.5), rc("brass", np.clip(0.62 + 0.05 * (w - 3.4), 0, 0.95)))
    S.put(E.aa(m), NIGHT)
    for f in STRAPS:
        x0 = 52 + 72 * f
        st = np.maximum(np.abs(X - x0) - 2.0, front + 0.2)
        S.put(E.aa(st - 0.8), NIGHT)
        S.put(E.aa(st), rc("iron", np.clip(0.60 - 0.12 * (X - x0), 0, 1)))
        for hh in (-HT + 3.2, -3.0):
            rivet(t, x0, (314 * ASP - 26.4 * f + hh) / ASP, 1.1, "iron")
    S.put(E.aa(np.abs(front + 0.6) - 0.45) * (h > -HT + 1), rc("brass", 0.38))
    # where the drum's arbor comes out of the side: a brass boss
    S.on[:] = True
    S.fld(np.maximum(np.hypot((X - 44.6) * 1.5, Y - WHEEL[1] * ASP) - 4.4, X - 46.6), "brass", 0.56, 1.3)
    S.put(np.hypot(X - 44.0, Y - WHEEL[1] * ASP) < 1.1, NIGHT)
    drive_in(t)


def drive_in(t):
    """The last of the line shaft, plainly a rod going in: threaded steel, a collar, and a copper gland on the cabinet."""
    A_, B_ = T(SHAFT[0]), T(SHAFT[1])
    sl = E.bwin([(120, 272), (149, 283)], 6)
    X, Y = E.XM[sl], E.YM[sl]
    ln = math.hypot(B_[0] - A_[0], B_[1] - A_[1])
    ux, uy = (B_[0] - A_[0]) / ln, (B_[1] - A_[1]) / ln
    a, b = (X - A_[0]) * ux + (Y - A_[1]) * uy, (X - A_[0]) * uy - (Y - A_[1]) * ux            # b: + is up
    rod = np.maximum(np.abs(b) - 3.0, np.maximum(-a, a - ln))
    t.paint(sl, E.aa(rod - 0.9), NIGHT, cover=True)
    t.paint(sl, E.aa(rod), rc("wall", np.clip(0.32 + 0.13 * b, 0.06, 0.72)), cover=True)
    groove = np.mod(a + 0.8 * b, 5.0) < 1.6
    t.paint(sl, E.aa(rod) * groove, NIGHT, cover=True)
    for c, half, r, ramp in ((ln - 0.6, 1.7, 7.4, "copper"), (ln - 3.6, 1.6, 5.2, "copper")):
        g = E.sd_box(a, b, c - half, -r, c + half, r) - 0.4
        t.paint(sl, E.aa(g - 0.8), NIGHT, cover=True)
        t.paint(sl, E.aa(g), rc(ramp, np.clip(0.48 + 0.055 * b + 0.30 * np.exp(-((b - 0.45 * r) / 1.1) ** 2), 0.05, 1)), cover=True)


def drive_turns(t):
    """The thread's gold, going round: the big wheels' own four, in the grooves alone."""
    i = t.runs["train"]["start"]
    w = E.bwin([(120, 272), (149, 283)], 2, "w")
    x, y = E.XW[w], E.YW[w]
    A_, B_ = T(SHAFT[0]), T(SHAFT[1])
    ln = math.hypot(B_[0] - A_[0], B_[1] - A_[1])
    ux, uy = (B_[0] - A_[0]) / ln, (B_[1] - A_[1]) / ln
    a, b = (x - A_[0]) * ux + (y - A_[1]) * uy, (x - A_[0]) * uy - (y - A_[1]) * ux
    m = (np.abs(b) < 2.9) & (a > 0.5) & (a < ln - 5.6) & (np.mod(a + 0.8 * b, 5.0) < 1.6) & (t.lab[w] == 0)
    t.lab[w][m] = (i + np.floor((b + 2.9) / 1.46).astype(int) % 4)[m]


def spinner(t):
    """A paddle wheel across the alley, on the drum's own arbor: a bearing on the cabinet's side, one by the rail."""
    cx, cy, hw, r = WHEEL
    sl = E.mwin(26, 274, 46, 297)
    X, Y = E.XM[sl], E.YM[sl] - cy * ASP
    t.paint(sl, 0.6 * np.clip(1 - slide(np.maximum(np.abs(X - cx) - hw, np.abs(Y) - r), 2, 3) / 4, 0, 1) * (X < 44), NIGHT)
    ax = E.sd_box(X, Y, 30.0, -1.0, 43.6, 1.0)
    t.paint(sl, E.aa(ax - 0.8), NIGHT, cover=True)
    t.paint(sl, E.aa(ax), rc("wall", np.clip(0.72 - 0.28 * Y, 0, 0.95)), cover=True)
    p = E.sd_box(X, Y, 31.0, -3.4, 31.6, 3.4) - 0.6                        # the bearing by the rail
    t.paint(sl, E.aa(p - 0.8), NIGHT, cover=True)
    t.paint(sl, E.aa(p), rc("brass", np.clip(0.62 - 0.06 * Y, 0, 1)), cover=True)
    e = E.sd_box(X, Y, cx - hw, -r, cx + hw, r)
    t.paint(sl, E.aa(e - 0.6), NIGHT, cover=True)
    t.paint(sl, E.aa(e), rc("brass", 0.40), cover=True)
    for s_ in (-1, 1):                                                    # its cheeks
        q = E.sd_box(X, Y, cx + s_ * hw - 0.5, 1 - r, cx + s_ * hw + 0.5, r - 1)
        t.paint(sl, E.aa(q), rc("copper", np.clip(0.62 - 0.05 * Y, 0, 1)), cover=True)


def paddles(t):
    """Its blades, in the drum's own five colours: a lit edge, the dark behind it, the blade. They turn as the drum does."""
    i = t.runs["barrel"]["start"]
    cx, cy, hw, r = WHEEL
    w = E.bwin([(cx, cy)], 10, "w")
    x, y = E.XW[w] - cx, E.YW[w] - cy * ASP
    m = (np.abs(x) < hw - 0.6) & (np.abs(y) < r)
    k = np.floor(np.arcsin(np.clip(y / r, -1, 1)) * 3.0 * 5 / math.pi + 0.5).astype(int)
    t.lab[w][m] = (i + np.mod(-k, 5))[m]


def run_arrows(t):
    """The way in, up the alley beside the rail, and round into the hole under it."""
    i = t.runs["climb"]["start"]
    for k, (x0, y0, ang) in enumerate(ARROWS):
        w = E.bwin([(x0, y0)], 9, "w")
        a = math.radians(ang)
        x, y = E.XW[w] - x0, E.YW[w] - y0 * ASP
        f, q = x * math.cos(a) + y * math.sin(a), np.abs(-x * math.sin(a) + y * math.cos(a))
        m = (np.abs(f + q * 0.74) < 1.8) & (q < (4.3 if k == 0 else 5.2)) & ~t.railpix[w] & (t.cover_w()[w] < 0.5) & (t.lab[w] == 0)
        t.lab[w][m] = i + k % 3


def song_lamps(t):
    B.lamps(t, SONGAT, 7.2, 1.1, "brass")


def barrel(t):
    works(t, ((67.4, 22.0, 5.6, 1.8),))
    paddles(t)
    drive_turns(t)


MINE = dict(musicbox=musicbox, spinner=spinner, run_arrows=run_arrows, song_lamps=song_lamps, barrel=barrel)


def build():
    """The table with these in it. The box's four walls are the cabinet's own edge now: walls() leaves them out."""
    old = {n: getattr(M, n) for n in list(MINE) + ["walls"]}
    try:
        for n, f in MINE.items():
            setattr(M, n, f)
        M.walls = lambda t, L: old["walls"](t, dict(L, walls=[w for w in L["walls"] if (w["a"][0], w["a"][1], w["b"][0], w["b"][1]) not in B.BOXWALLS]))
        return M.build()
    finally:
        for n, f in old.items():
            setattr(M, n, f)


if __name__ == "__main__":
    build()[0].save(os.path.join(HERE, "out", "plates", "f"))
