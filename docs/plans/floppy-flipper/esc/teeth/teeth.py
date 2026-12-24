#!/usr/bin/env python3
"""ESCAPEMENT's wheels: rims that turn with their arms. A TRIAL; the table's own painter is imported and not changed.

    python3 docs/plans/floppy-flipper/esc/teeth/teeth.py [KEY ...]      # out/plates/KEY.json (o: the table as it is)

THE RECKONING. The big wheels are on `train`: four colours, one lit at a time, 560 ms. An arm's place is one of the four, and
every wheel with arms has four teeth to an arm (dress()), so a tick is a quarter of the arms' spacing: ONE WHOLE TOOTH, on the
32 and its 16 and 20 alike. Their teeth stand still because that is what a wheel seen once a tooth looks like. A rim that is to
be SEEN to turn has to have something on it that is not the same at every tooth. With one colour of four lit it can have M
marks, each at most a quarter of 1/M wide, and it goes round with the arms only if M = arms x (4k + 1):
    k = 0   a mark to an arm, one tooth wide: it hops a tooth a tick, exactly with the arm. True on every wheel at once.
    k = 1   five to an arm: 40 on the 32, 25 on the 20, 20 on the 16. It creeps a quarter of its own pitch a tick.
    (4k + 3, 24 or 56 on the 32, would seem to go backwards; 4k + 2 only flickers.)
Wheels in mesh stay in mesh either way, for the arms do.
"""
import json
import os
import shutil
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
TOWER = os.path.join(HERE, "..", "..", "clockwork", "tower")
sys.path.insert(0, TOWER)
import escapement as M  # noqa: E402

E, ASP, TAU = M.E, M.ASP, M.TAU
OUT = os.path.join(HERE, "out", "plates")
TICKER, FLOOR = M.ticker, M.gearfloor


def polar(g, x, y):
    """How far from a wheel's middle, and how far round it (turns, its own way)."""
    return np.hypot(x - g.c[0], y - g.c[1] * ASP), g.way * (np.arctan2(y - g.c[1] * ASP, x - g.c[0]) - g.off) / TAU


# ---------------------------------------------------------------- the ways: (of the run, its place of four)
def gap(g, r, turn):
    """BROAD TEETH. One gap in four is filled: the tooth at the end of each arm is a broad one, and goes round with the arm."""
    k = np.floor(turn * g.N)                                              # the gap after tooth k
    d = np.abs(turn * g.N - k - 0.5) * TAU / g.N * r
    return (r > g.root - 0.6) & (r < g.tip - 0.5) & (d < np.interp(r, [g.root, g.tip], [0.20, 0.31]) * TAU / g.N * r), k


def fine(g, r, turn, low=0.2):
    """FINE CUT. The teeth are the run's, five where there were four."""
    return (r > g.root + low) & (r < g.tip), np.floor(np.mod(turn * g.spokes * 5 + 0.125, 1) * 4)


def cut(g, r, turn):
    """The same, on a deeper rim."""
    return fine(g, r, turn, DEEP * (g.tip - g.root) - 0.9)                 # (rooted in it)


def holes(g, r, turn):
    """The rim inside the teeth is pierced, a hole at each tooth, and one in four is stopped with brass."""
    k = np.round(turn * g.N)
    return np.hypot(r - g.root + g.rim * 0.5, (turn * g.N - k) * TAU / g.N * r) < min(1.35, g.rim * 0.36), k


def star(g, r, turn):
    """Whole teeth on the run, one in four lit."""
    k = np.round(turn * g.N)
    return (r > g.root - 0.6) & (r < g.tip) & (np.abs(turn * g.N - k) < 0.30), k


WAYS = dict(gap=gap, fine=fine, cut=cut, holes=holes, star=star)
DEEP = 0.48                                                               # how much of a tooth's height the rim takes, in `cut`
LIT = 0.62                                                                # `gap`: how light the teeth on either side must be, to the run's lit colour


def deepen(t, sl, d, g, over):
    """The painted rim carried out over the teeth's feet: each pixel is the one the same way round, further in."""
    X, Y = E.XM[sl], E.YM[sl]
    r, _ = polar(g, X, Y)
    h = DEEP * (g.tip - g.root)
    m = (r > g.root - 0.5) & (r < g.root + h) & (d < 0) & ~over
    k = (r - np.where(r > g.root + h - 1.0, 0, h) * 0.9) / np.maximum(r, 1)
    k = np.where(r > g.root + h - 1.0, (g.root - 0.6) / np.maximum(r, 1), k)
    ix = np.clip(np.round((g.c[0] + (X - g.c[0]) * k) / E.DX - 0.5).astype(int), 0, E.MW - 1)
    iy = np.clip(np.round((g.c[1] * ASP + (Y - g.c[1] * ASP) * k) / E.DY - 0.5).astype(int), 0, E.MH - 1)
    t.rgb[sl][m] = t.rgb[iy, ix][m]


def ticker(way, least, late):
    def ticker_(t, sl, d, gears, light, move=None, run="train", *a, **k):
        TICKER(t, sl, d, gears, light, move, run, *a, **k)
        if run != "train":
            return                                                        # (the clock's wheels: their rims are on `works` and turn already)
        w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
        ok = d[::2, ::2] < -0.8
        if move is not None:
            ok &= move[w]
        for q, (g, _) in enumerate(gears):
            if not g.spokes or g.N < least:
                continue
            free = ok.copy()
            for g2, _ in gears[q + 1:]:                                   # what lies over it
                free &= polar(g2, E.XW[w], E.YW[w])[0] > g2.tip
            if way == "cut":
                over = np.zeros(d.shape, bool)
                for g2, _ in gears[q + 1:]:
                    over |= polar(g2, E.XM[sl], E.YM[sl])[0] < g2.tip + 0.5
                deepen(t, sl, d, g, over)
            m, k = WAYS[way](g, *polar(g, E.XW[w], E.YW[w]))
            m &= free
            if way in ("gap", "cut"):
                late.append((g, w, m, k))
            else:
                t.lab[w][m] = (t.runs[run]["start"] + k.astype(int) % 4)[m]
    return ticker_


MARK = 0.75


def floor(t):
    """gearfloor() marks the great wheel's lowest lines as covered, only to keep the foot's wheels off them. The mark is made
    one that can be told from a real cover, which is laid later and is whole."""
    FLOOR(t)
    X, Y = E.XM, E.YM
    m = (np.hypot(X - 86, Y - 392 * ASP) < 32 * 1.3 + 2.6 + 1.2) & (Y > 424 * ASP) & (Y < 446 * ASP) & (t.cover == 1)
    t.cover[m], t.marked = MARK, m


def bare(t):
    mark = E.reduce2((t.marked & (t.cover == MARK))[..., None].astype(np.float32))[..., 0] > 0.99
    return ((t.cover_w() < 0.5) | mark) & (t.lab == 0)


def fill(t, late):
    """`gap`, when every shadow has fallen: a gap is filled only where the teeth on both sides of it are lit, and nothing lies on it."""
    r_ = t.runs["train"]
    lit = max(M.lum(np.array(f, np.float32)).max() for f in r_["frames"]) / 255.0
    light = M.lum(E.reduce2(t.rgb))
    open_ = bare(t)
    for g, w, m, k in late:
        r, turn = polar(g, E.XW[w], E.YW[w])
        tooth = np.round(turn * g.N).astype(int) % g.N
        on = (r > g.root + 0.5) & (r < g.tip - 0.5) & (np.abs(turn * g.N - np.round(turn * g.N)) < 0.18)
        see = [light[w][on & (tooth == q) & open_[w]] for q in range(g.N)]
        good = np.array([len(v) > 1 and v.mean() > LIT * lit for v in see])
        k = k.astype(int) % g.N
        m = m & open_[w] & good[k] & good[(k + 1) % g.N]
        t.lab[w][m] = (r_["start"] + k % 4)[m]


def plant(t, late):
    """`cut`, when every shadow has fallen: a tooth turns where the rim under it is lit. In shadow a colour that moves would
    shine, so there the teeth are painted, as dim as the rim, and stand."""
    r_ = t.runs["train"]
    lit = max(M.lum(np.array(f, np.float32)).max() for f in r_["frames"]) / 255.0
    rgb = E.reduce2(t.rgb)
    open_ = bare(t)
    for g, w, m, k in late:
        X, Y = E.XW[w], E.YW[w]
        r, _ = polar(g, X, Y)
        q = (g.root + DEEP * (g.tip - g.root) * 0.4) / np.maximum(r, 1)     # the rim, the same way round
        ix = np.clip((g.c[0] + (X - g.c[0]) * q).astype(int), 0, M.W - 1)
        iy = np.clip(((g.c[1] * ASP + (Y - g.c[1] * ASP) * q) / ASP).astype(int), 0, M.H - 1)
        under, k = rgb[iy, ix], k.astype(int) % 4
        light = M.lum(under)
        m = m & open_[w]
        go = m & (light > 0.55 * lit)
        t.lab[w][go] = (r_["start"] + k)[go]
        dim = m & ~go & (k == 0)
        sl = tuple(slice(2 * p.start, 2 * p.stop) for p in w)
        big = np.repeat(np.repeat(dim, 2, 0), 2, 1)
        t.rgb[sl][big] = np.repeat(np.repeat(under * 0.8, 2, 0), 2, 1)[big]


def build(key):
    way, least = key.rstrip("0123456789"), int("0" + "".join(c for c in key if c.isdigit()))
    late, arrows = [], M.run_arrows

    def last(t):
        (plant if way == "cut" else fill)(t, late)
        t.cover[t.marked & (t.cover == MARK)] = 1                         # (as it was, before the foot's colours are fitted)
        arrows(t)
    try:
        M.ticker = ticker(way, least, late)
        M.run_arrows, M.gearfloor = last, floor
        return M.build()[0]
    finally:
        M.ticker, M.run_arrows, M.gearfloor = TICKER, arrows, FLOOR


def main(keys):
    os.makedirs(OUT, exist_ok=True)
    for k in keys:
        if k == "o":
            shutil.copy(os.path.join(TOWER, "out", "escapement.json"), os.path.join(OUT, "o.json"))
            continue
        d = os.path.join(OUT, k)
        build(k).save(d)
        os.replace(os.path.join(d, "escapement.json"), os.path.join(OUT, k + ".json"))
        shutil.rmtree(d)


if __name__ == "__main__":
    main(sys.argv[1:] or ["o", "gap", "cut"])
