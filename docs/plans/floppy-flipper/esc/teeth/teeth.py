#!/usr/bin/env python3
"""ESCAPEMENT's wheels: rims that turn with their arms. A TRIAL; the table's own painter is imported and not changed.

    python3 docs/plans/floppy-flipper/esc/teeth/teeth.py [KEY ...]      # out/plates/KEY.json (o: the table as it is)

THE RECKONING. The big wheels are on `train`: four colours, 560 ms a tick. An arm's place is one of the four, and every wheel
with arms has four teeth to an arm (dress()), so a tick is a quarter of the arms' spacing: ONE WHOLE TOOTH. Their teeth stand
still because that is what a wheel seen once a tooth looks like. A rim that is to be seen to turn on that run can have M marks
where the arms are A only if M = A x (4k + 1); 4k + 3 would seem to go backwards.
    `gap`   k = 0: a mark to an arm. True, and easy to miss.
    `cut`   k = 1: 40 on the 32, 25 on the 20, 20 on the 16. True in every still, but the eye takes the NEAREST tooth: it sees
            the rim creep a quarter of ITS pitch, 2.25 degrees, while the arms go 11.25. (The owner saw it at once.)
    `one`   So one speed wants one pitch: as many arms as teeth. A tick is then a quarter of that pitch for both, and each
            wheel's count follows its size: 16 on the great wheels is 10 on the 20 and 8 on the 16.
THE COLOURS. One lit of four is a tooth that goes out here and comes on there. `soft`: the place behind the lit one is its shaded
flank, so that half of a tooth's ground is the same tooth's a tick later; and the last quarter of a tick is half way between the
two. Four entries still; 16 frames of 140 ms for 4 of 560.
"""
import inspect
import json
import os
import shutil
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
TOWER = os.path.join(HERE, "..", "..", "clockwork", "tower")
sys.path[:0] = [TOWER, HERE]
import escapement as M  # noqa: E402
import glide  # noqa: E402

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


def one(g, r, turn):
    """ONE SPEED. Teeth and arms cut as one: as many of the one as of the other."""
    return (r > g.lines - 0.7) & (r < g.tip), np.floor(np.mod(turn * g.marks + 0.25, 1) * 4)


WAYS = dict(gap=gap, fine=fine, cut=cut, holes=holes, star=star, one=one)
DEEP = 0.48                                                               # how much of a tooth's height the rim takes, in `cut`
LIT = 0.62                                                                # `gap`: how light the teeth on either side must be, to the run's lit colour


def deepen(t, sl, d, g, over):
    """The painted rim carried out over the teeth's feet: each pixel is the one the same way round, further in."""
    X, Y = E.XM[sl], E.YM[sl]
    r, _ = polar(g, X, Y)
    h = g.lines - g.root
    m = (r > g.root - 0.5) & (r < g.root + h) & (d < 0) & ~over
    k = (r - np.where(r > g.root + h - 1.0, 0, h) * 0.9) / np.maximum(r, 1)
    k = np.where(r > g.root + h - 1.0, (g.root - 0.6) / np.maximum(r, 1), k)
    ix = np.clip(np.round((g.c[0] + (X - g.c[0]) * k) / E.DX - 0.5).astype(int), 0, E.MW - 1)
    iy = np.clip(np.round((g.c[1] * ASP + (Y - g.c[1] * ASP) * k) / E.DY - 0.5).astype(int), 0, E.MH - 1)
    t.rgb[sl][m] = t.rgb[iy, ix][m]


def soften(t, shade):
    r_ = t.runs["train"]
    if len(r_["frames"]) != 4:
        return
    off, on = np.array(r_["frames"][0][1], float), np.array(r_["frames"][0][0], float)
    face = lambda p: [on, off + (on - off) * shade, off, off][p % 4]       # noqa: E731  p: how far behind the lit place
    fr = []
    for tick in range(4):
        a, b = ([face(tick + d - i) for i in range(4)] for d in (0, 1))
        fr += [[tuple(c) for c in a]] * 3 + [[tuple(((p ** 2.2 + q ** 2.2) / 2) ** (1 / 2.2)) for p, q in zip(a, b)]]      # half the LIGHT of each: no dip
    r_.update(frames=fr, ms=140)
    for i in range(4):
        t.pal[r_["start"] + i] = np.array(fr[0][i], np.float32)


def ticker(q_, late):
    way = q_["way"]

    def ticker_(t, sl, d, gears, light, move=None, run="train", *a, **k):
        TICKER(t, sl, d, gears, light, move, run, *a, **k)
        if run != "train":
            return                                                        # (the clock's wheels: their rims are on `works` and turn already)
        if q_.get("soft") is not None:
            soften(t, q_["soft"])
        i = t.runs[run]["start"]
        w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
        ok = d[::2, ::2] < -0.8
        if move is not None:
            ok &= move[w]
        for q, (g, _) in enumerate(gears):
            if not g.spokes:
                continue
            g.marks = int(round(g.N * q_["marks"] / 32.0)) if way == "one" else g.spokes * 5
            g.lines = g.root + q_.get("deep", DEEP) * (g.tip - g.root)     # where the painted rim ends
            free = ok.copy()
            for g2, _ in gears[q + 1:]:                                   # what lies over it
                free &= polar(g2, E.XW[w], E.YW[w])[0] > g2.tip
            if way in ("cut", "one") and g.lines > g.root:
                over = np.zeros(d.shape, bool)
                for g2, _ in gears[q + 1:]:
                    over |= polar(g2, E.XM[sl], E.YM[sl])[0] < g2.tip + 0.5
                deepen(t, sl, d, g, over)
            r, turn = polar(g, E.XW[w], E.YW[w])
            if way == "one":                                              # the arms, cut again
                arm = free & (r > g.hub + 0.3) & (r < g.root - g.rim) & (t.lab[w] >= i) & (t.lab[w] < i + 4)
                t.lab[w][arm] = (i + np.floor(np.mod(turn * g.marks + 0.25, 1) * 4).astype(int) % 4)[arm]
            m, k = WAYS[way](g, r, turn)
            m &= free
            if way in ("gap", "cut", "one"):
                late.append((g, w, m, k))
            else:
                t.lab[w][m] = (i + k.astype(int) % 4)[m]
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


def plant(t, late, q_):
    """`cut` and `one`, when every shadow has fallen. A tooth's whole pitch turns or stands, by the light on the rim under it: in
    shadow a colour that moves would shine, so there the teeth are painted, as dim as the rim, and stand."""
    r_ = t.runs["train"]
    lit = max(M.lum(np.array(f, np.float32)).max() for f in r_["frames"]) / 255.0
    rgb = E.reduce2(t.rgb)
    open_ = bare(t)
    for g, w, m, k in late:
        X, Y = E.XW[w], E.YW[w]
        r, turn = polar(g, X, Y)
        cell = np.floor(turn * g.marks + 0.25).astype(int) % g.marks
        rim = (r > g.lines - 4.0) & (r < g.lines - 0.6) & open_[w]        # (what lies over it is not its light)
        tone = np.array([rgb[w][rim & (cell == q)].mean(0) if (rim & (cell == q)).any() else (0, 0, 0) for q in range(g.marks)])
        whole = np.array([(m & (cell == q)).sum() for q in range(g.marks)])
        bare_ = np.array([(m & open_[w] & (cell == q)).sum() for q in range(g.marks)])
        go = (M.lum(tone) > 0.62 * lit * q_.get("still", 1)) & (bare_ > 0.55 * np.maximum(whole, 1))
        m, k = m & open_[w], k.astype(int) % 4
        t.lab[w][m & go[cell]] = (r_["start"] + k)[m & go[cell]]
        sl = tuple(slice(2 * p.start, 2 * p.stop) for p in w)
        big = lambda q: np.repeat(np.repeat(q, 2, 0), 2, 1)               # noqa: E731
        still = m & ~go[cell]
        c = np.where((k == 0)[..., None], tone[cell] * 0.85, np.where((k == 3)[..., None], tone[cell] * 0.45, np.array(r_["frames"][0][2], float) / 255.0))
        t.rgb[sl][big(still)] = (big(c) * ("still" not in q_))[big(still)]       # (`still`: no tooth stands beside those that turn)


BRASS = ((60, 36, 14), (104, 72, 28), (142, 104, 46))                         # shade, face, lit edge: about the arms' own tone
TRY = dict(glide=dict(way="glide", tones=BRASS, beat=112, dark=0.10), brisk=dict(way="glide", tones=BRASS, beat=84, dark=0.10),
           cut=dict(way="cut", soft=0.30), one=dict(way="one", marks=16, soft=0.36, deep=0.36, still=0.3),                              # the two on the page
           cut0=dict(way="cut"), gap=dict(way="gap"), one12=dict(way="one", marks=12, soft=0.36, deep=0.36), one20=dict(way="one", marks=20, soft=0.36, deep=0.36),
           one24=dict(way="one", marks=24, soft=0.36, deep=0.36), hard=dict(way="one", marks=16, deep=0.0),                       # tried
           fine=dict(way="fine"), holes=dict(way="holes"), star=dict(way="star"))


def build(key):
    q, late = TRY[key], []
    old = {n: getattr(M, n) for n in ("ticker", "run_arrows", "gearfloor", "hands", "mice")}
    new = q["way"] == "glide"

    def last(t):
        if new:
            glide.plant(M, t, late, bare, q["dark"])
        elif late:
            fill(t, late) if q["way"] == "gap" else plant(t, late, q)
        t.cover[t.marked & (t.cover == MARK)] = 1                         # (as it was, before the foot's colours are fitted)
        old["run_arrows"](t)
    try:
        M.run_arrows, M.gearfloor = last, floor
        M.ticker = glide.ticker(M, polar, late, q) if new else ticker(q, late)
        if new:
            M.hands = glide.hands(M, inspect.getsource(old["hands"]))
            M.mice = lambda t, L: glide.mice(t, L, old["mice"])
        return M.build()[0]
    finally:
        for n, f in old.items():
            setattr(M, n, f)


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
    main(sys.argv[1:] or ["o", "cut", "one"])
