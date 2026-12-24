"""ESCAPEMENT's wheels, the third round: teeth with a lit and a shaded side, that GLIDE. For teeth.py's build().

WHERE THE COLOURS COME FROM. `train` has nine entries here in place of four, and no other picture loses a colour that shows:
  * `hand` had two for each of twelve hours. A night begins at seven and ends at twelve, so the hours one to six are never shown:
    twelve are enough. (Its twelve frames stay, so the pose is still the hour.)
  * That is room at the top. `mouse0` lies wholly in lines 167 to 182, above line 200, so its five may live there.
  * So five of the common ones are free. Seven at the top are over, and stay in `hand`, unused: an end must name its whole bank.
THE MOTION is `works`', the clock's own wheels': small steps, five to a tooth, nothing blended. Five places: the shaded side, the
face, the lit edge, and two of gap. The arms go on a tooth at a time, once in the five, in the first four entries, as ever: so the
shafts, the screw and all else that borrows `train` are untouched, and rim and arms have one speed.
"""
import numpy as np

GAP, ARM = (4, 3, 5), (112, 82, 32)


def frames(tones):
    out = []
    for tick in range(4):
        for q in range(5):
            arms = [ARM if i == (tick + (q >= 3)) % 4 else GAP for i in range(4)]
            out.append(arms + [(tuple(tones) + (GAP, GAP))[(i - q) % 5] for i in range(5)])
    return out


def ticker(M, polar, late, q_):
    old, E = M.ticker, M.E

    def ticker_(t, sl, d, gears, light, move=None, run="train", *a, **k):
        if run != "train":
            return old(t, sl, d, gears, light, move, run, *a, **k)
        if run not in t.runs:
            t.run(run, 9, frames(q_["tones"]), q_["beat"])
        old(t, sl, d, gears, light, move, run, *a, **k)
        w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
        ok = d[::2, ::2] < -0.8
        if move is not None:
            ok &= move[w]
        for q, (g, _) in enumerate(gears):
            if not g.spokes:
                continue
            free = ok.copy()
            for g2, _ in gears[q + 1:]:
                free &= polar(g2, E.XW[w], E.YW[w])[0] > g2.tip
            r, turn = polar(g, E.XW[w], E.YW[w])
            late.append((g, w, free & (r > g.root - 0.2) & (r < g.tip), np.floor(np.mod(turn * g.N + 0.5, 1) * 5).astype(int) % 5, turn))
    return ticker_


def plant(M, t, late, bare, dark):
    """When every shadow has fallen: a tooth's whole pitch is on the run or, in the deep of the shade, is not to be seen at all.
    Nothing of the still teeth is left beside those that move."""
    E, r_ = M.E, t.runs["train"]
    rgb, open_ = E.reduce2(t.rgb), bare(t)
    for g, w, m, k, turn in late:
        r = np.hypot(E.XW[w] - g.c[0], E.YW[w] - g.c[1] * M.ASP)
        cell = np.floor(turn * g.N + 0.5).astype(int) % g.N
        rim = (r > g.root - 4.0) & (r < g.root - 0.6) & open_[w]
        tone = np.array([M.lum(rgb[w][rim & (cell == q)]).mean() if (rim & (cell == q)).any() else 0 for q in range(g.N)])
        go = tone > dark
        m = m & open_[w]
        t.lab[w][m & go[cell]] = (r_["start"] + 4 + k)[m & go[cell]]
        sl = tuple(slice(2 * p.start, 2 * p.stop) for p in w)
        t.rgb[sl][np.repeat(np.repeat(m & ~go[cell], 2, 0), 2, 1)] = np.array(GAP) / 255.0


def hands(M, src):
    """escapement.py's hands(), with the six hours that are shown."""
    for a, b in (("    for k in range(12):\n        m = (spade(", "    for k in (0, 7, 8, 9, 10, 11):\n        m = (spade("),
                 ('    t.zone = "top"\n', '    cols, who = cols + [(0, 0, 0)] * 7, who + [-1] * 7\n    t.zone = "top"\n'),
                 ('t.run("hand", 24, ', 't.run("hand", 19, ')):
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    space = dict(M.__dict__)
    exec(src, space)
    return space["hands"]


def mice(t, L, old):
    """The first mouse's five among the top's own."""
    run = t.run

    def run_(name, *a, **k):
        if name != "mouse0":
            return run(name, *a, **k)
        z, t.zone = t.zone, "top"
        i = run(name, *a, **k)
        t.zone = z
        return i
    t.run = run_
    try:
        old(t, L)
    finally:
        del t.run
    r = t.runs["mouse0"]
    for n in range(5):
        t.zpal["top"][r["start"] + n] = t.pal.pop(r["start"] + n)
