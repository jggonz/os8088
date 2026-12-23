#!/usr/bin/env python3
"""Third round: the phosphor's PATTERN. The owner: "it looks awesome when it
hits and animates, but its a little hard to read its rolling."

    python3 kball3.py       out3/ : the designs side by side, their scores, and
                            the chosen one as the engine and the page take it

The light is kball2.py's (its 16 entries, breath, flare and hues); only what is
drawn on the glass changes, and two of the eight wire entries become the two
of a lit patch. "today" is the second round's grid.
"""
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kball as B  # noqa: E402
import kball2 as Q  # noqa: E402

F = B.F
OUT = os.path.join(HERE, "out3")
GLASS, HALO, WIRE, SPOT, LAND = range(5)


def polar(n, p):
    """(angle from the pole, angle round it, u, v) of each normal."""
    u, v = B.local(n, p)
    return np.arccos(np.clip(n @ p, -1, 1)), np.arctan2(v, u), u, v


def near(a, b, x, y, r):
    return np.hypot(a - x, b - y) < r


def stroke(u, v, pts, w):
    """A thick line through points of the mark's own plane."""
    m = np.zeros(u.shape, bool)
    for (x0, y0, w0), (x1, y1, w1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        f = np.clip(((u - x0) * dx + (v - y0) * dy) / (dx * dx + dy * dy), 0, 1)
        m |= np.hypot(u - x0 - f * dx, v - y0 - f * dy) < (w0 + (w1 - w0) * f) * w
    return m


class Glow3(Q.Phosphor2):
    """Entries: 0 rim, 1 2 glass, 3 glint, 4-9 the wires in six bands from the
    spot to the far side, 10 11 the lit patch, 12 halo, 13 14 spot, 15 bloom."""
    rest = [.50, .10, .20, .93] + [.74] * 6 + [.44, .40] + [.50, .88, 1.0, .33]
    struck = [.90, .55, .66, 1.0] + [1.0] * 6 + [.82, .76] + [.6, 1.0, 1.0, .88]
    tau = [.13, .06, .07, .10] + [.20] * 6 + [.15, .14] + [.16, .2, .2, .11]
    cga = [(B.C, B.C), (B.M, B.M), (B.M, B.M), (B.W, B.W)] + [(B.W, B.W)] * 6 + [(B.C, B.C)] * 2 + [(B.K, B.K), (B.W, B.W), (B.W, B.W), (B.M, B.M)]
    herc = [4, 0, 0, 4] + [4] * 6 + [2, 2] + [0, 4, 4, 0]
    spot_r = 3.5
    # NO CARRIER's three scenes, which 640K never asks for
    P1 = [(0, (3, 14, 8)), (.2, (8, 60, 30)), (.42, (28, 144, 66)), (.72, (104, 240, 128)), (.9, (214, 255, 216)), (1, (255, 255, 255))]
    ALARM = [(0, (22, 2, 8)), (.2, (92, 8, 22)), (.42, (214, 24, 40)), (.72, (255, 112, 84)), (.9, (255, 226, 190)), (1, (255, 255, 255))]
    CITY = [(0, (2, 12, 20)), (.2, (4, 56, 78)), (.42, (10, 150, 180)), (.72, (90, 240, 240)), (.9, (216, 255, 250)), (1, (255, 255, 255))]
    ink = dict(Q.Phosphor2.ink, offline=lambda v: Q.ramp(Glow3.P1, v), online=lambda v: Q.ramp(Glow3.CITY, v), mom=lambda v: Q.ramp(Glow3.ALARM, v))
    # in four colours the lit side is cyan, the wires white and the dark side
    # magenta, so the three stay three
    CGA4 = [.50, .10, .20, .93] + [.92] * 6 + [.60, .60] + [.10, .93, 1.0, .33]

    def level(self, state):
        return list(self.CGA4 if state == "cga" else self.rest)

    def __init__(self):
        self.pals = {s: np.array([self.ink[s](v) for v in self.level(s)], np.uint8) for s in B.STATES}
        self.pal = self.pals["vga"]

    def flare(self, state):
        out = []
        for f in range(8):
            t = f * Q.HIT_MS / 1000
            out.append([self.ink[state](a + (b - a) * math.exp(-max(0, t - .02) / q))
                        for a, b, q in zip(self.level(state), self.struck, self.tau)])
        return dict(ms=Q.HIT_MS, frames=out)

    def blur_index(self, geo, d, idx):
        """As the second round's, the lit side carried as light."""
        o = super().blur_index(geo, d, idx)
        return np.where((idx != 255) & (idx // 4 == HALO), 10, o).astype(np.uint8)

    def mat(self, n, p):
        m = self.draw(n, p)
        return np.where(m == LAND, HALO, m)                  # the blur knows four

    def index(self, geo, p):
        full = self.draw(geo.n, p)
        share = geo.area(full, 5)
        share[..., WIRE] *= 1.2
        m = np.where(geo.mask, share.argmax(-1), -1)
        th = np.arccos(np.clip(geo.pn @ p, -1, 1)) / math.pi
        lit = np.pad((m == WIRE) | (m == SPOT), 1)
        by = lit[:-2, 1:-1] | lit[2:, 1:-1] | lit[1:-1, :-2] | lit[1:-1, 2:]
        s = geo.shade
        o = np.where(by, 15, np.where(s == 2, 2, 1))
        o = np.where(m == LAND, np.where(th < .22, 10, 11), o)
        o = np.where(geo.ring, 0, o)
        o = np.where(m == HALO, 12, o)
        o = np.where(m == WIRE, 4 + np.clip(th * 6, 0, 5.99).astype(int), o)
        o = np.where((s == 3) & (m != SPOT), 3, o)
        inner = geo.area(self.core(geo.n, p).astype(int), 2)
        o = np.where(m == SPOT, np.where(inner[..., 1] > inner[..., 0], 14, 13), o)
        return np.where(geo.mask, o, 255).astype(np.uint8)

    def core(self, n, p):
        return n @ p > math.cos((self.spot_r - 1.2) / F.BR)

    def idle(self, state):
        """The second round's swell, over six bands, the patch and the spot."""
        n, ms = 12, 60 if state == "turbo" else 100
        wave = state == "cga"
        out = []
        for f in range(n):
            lv = self.level(state)
            c = lambda lag: math.cos(2 * math.pi * (f / n - lag))                # noqa: E731
            for g in range(6):
                lv[4 + g] += (.12 if wave else .15) * c(g / 6 * (1 if wave else .4))
            if not wave:
                lv[10] += .07 * c(.05)
                lv[11] += .07 * c(.13)
                lv[0] += .06 * c(.25)
                lv[15] += .06 * c(.2)
            if state == "turbo":
                lv = [min(1, v * 1.08 + .03) for v in lv]
            out.append([self.ink[state](v) for v in lv])
        return dict(ms=ms, frames=out)


class Today(Q.Phosphor2):
    title = "today: the grid"


class Seam(Glow3):
    title = "A  one curved seam"

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        lat = math.pi / 2 - th
        m = np.zeros(th.shape, int)
        m[np.abs(lat - .62 * np.sin(2 * ph)) * np.sqrt(np.clip(1 - .35 * np.abs(np.cos(2 * ph)), .3, 1)) < .20] = WIRE
        m[np.hypot(u, v) < self.spot_r] = SPOT
        return m


class TwoSpots(Glow3):
    title = "B  a large spot, a small one"
    spot_r = 4.4

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        m = np.zeros(th.shape, int)
        m[stroke(u, v, [(0, 0, 1), (-6, 7, 1)], 1.1)] = WIRE
        m[near(u, v, -6, 7, 2.5)] = SPOT
        m[th * F.BR < self.spot_r] = SPOT
        return m


class Crowded(Glow3):
    title = "C  rings crowd one pole"
    spot_r = 2.9

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        r = th * F.BR
        m = np.zeros(th.shape, int)
        m[(np.abs(r - 5.4) < 1.15) | (np.abs(r - 9.4) < 1.0) | (np.abs(r - 14.6) < .8)] = WIRE
        m[r < self.spot_r] = SPOT
        return m


class Bolt(Glow3):
    title = "D  a branching bolt"
    spot_r = 3.4

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        m = np.zeros(th.shape, int)
        m[stroke(u, v, [(0, 0, 1.6), (4, 4, 1.4), (1.5, 8, 1.3), (6, 12.5, 1), (4, 17, .8)], 1)] = WIRE
        m[stroke(u, v, [(4, 4, 1), (9.5, 2, .8)], 1) | stroke(u, v, [(1.5, 8, 1), (-5, 10, .8)], 1)] = WIRE
        m[th * F.BR < self.spot_r] = SPOT
        return m


class Land(Glow3):
    title = "E  a land of light"
    spot_r = 3.0
    sea = [((-3, -4), (4, -5)), ((-6, 3), (-1, 5)), ((4, 2), (6, 5))]

    def coast(self, ph):
        return 9.8 + 1.9 * np.sin(2 * ph + .5) + 1.1 * np.sin(3 * ph + 2)

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        r = th * F.BR
        m = np.zeros(th.shape, int)
        e = self.coast(ph)
        m[r < e] = LAND
        m[np.abs(r - e) < 1.0] = WIRE
        m[r < self.spot_r] = SPOT
        a, b = B.local(n, -p)
        for s, t in self.sea[:2]:
            m[stroke(a, b, [s + (1,), t + (1,)], 1.0) & (n @ p < -.2)] = WIRE
        return m


class Half(Glow3):
    title = "F  one side lit, one ring"
    spot_r = 3.2

    def draw(self, n, p):
        th = np.arccos(np.clip(n @ p, -1, 1))
        r, q = th * F.BR, (math.pi - th) * F.BR
        m = np.zeros(th.shape, int)
        m[r < 12.0] = LAND
        m[np.abs(r - 12.2) < 1.15] = WIRE
        m[r < self.spot_r + 1.6] = GLASS
        m[r < self.spot_r] = SPOT
        m[np.abs(q - 3.2) < 1.05] = WIRE
        return m


class Comet(Glow3):
    title = "G  a comet"
    spot_r = 4.2

    def draw(self, n, p):
        th, ph, u, v = polar(n, p)
        m = np.zeros(th.shape, int)
        m[stroke(u, v, [(0, 0, 4.2), (5, 5, 3.0), (10, 9, 1.6), (15, 11, .8)], 1)] = LAND
        m[stroke(u, v, [(0, 0, 2), (5, 5, 1.3), (10, 9, .8)], 1)] = WIRE
        m[th * F.BR < self.spot_r] = SPOT
        return m


class Tide(Glow3):
    """Light by degrees: bright round the spot, dimmer out to a bold shore,
    dark beyond, and one island in the dark, off its middle."""
    title = "H  a lit side, an island"
    spot_r = 3.0
    rest = [.50, .10, .20, .93] + [.76] * 6 + [.52, .38] + [.10, .90, 1.0, .33]
    at, isle = (-1.6, -1.6), (2.4, -2.4)

    def draw(self, n, p):
        th = np.arccos(np.clip(n @ p, -1, 1))
        u, v = B.local(n, p)
        a, b = B.local(n, -p)
        r = th * F.BR
        m = np.zeros(th.shape, int)
        m[r < 11.6] = LAND
        m[np.abs(r - 11.9) < 1.2] = WIRE
        m[near(u, v, *self.at, self.spot_r + 1.3)] = GLASS
        m[near(u, v, *self.at, self.spot_r)] = SPOT
        m[near(a, b, *self.isle, 2.5)] = WIRE
        return m

    def core(self, n, p):
        return near(*B.local(n, p), *self.at, self.spot_r - 1.1)


class Bar(Tide):
    title = "I  a lit side, a bar"

    def draw(self, n, p):
        m = Tide.draw(self, n, p)
        a, b = B.local(n, -p)
        m[(n @ p < -.3) & (m == WIRE)] = GLASS
        m[stroke(a, b, [(-4.5, 2.5, 1), (4.5, -2.5, 1)], 1.15)] = WIRE
        return m


class Tide2(Tide):
    title = "J  H, spot in the middle"
    at = (0, 0)


class Ripple(Tide):
    """Rings that are not round one middle: they crowd on one side of the spot
    and open on the other, with light between, and dark past the last."""
    title = "K  ripples off their middle"
    at, isle = (-1.3, -1.3), (2.4, -2.4)
    spot_r = 2.8
    rings = [((-.5, -.5), 6.5, 1.05), ((.8, .8), 11.9, 1.3)]

    def draw(self, n, p):
        u, v = B.local(n, p)
        a, b = B.local(n, -p)
        m = np.zeros(u.shape, int)
        for (x, y), r, w in self.rings[::-1]:
            d = np.hypot(u - x, v - y)
            m[d < r] = LAND
            m[np.abs(d - r) < w] = WIRE
        m[near(u, v, *self.at, self.spot_r + .9)] = GLASS
        m[near(u, v, *self.at, self.spot_r)] = SPOT
        m[near(a, b, *self.isle, 2.5)] = WIRE
        return m


class Ripple3(Ripple):
    title = "L  three ripples, dark between"
    rings = [((-1.2, -1.2), 5.6, 1.05), ((-.2, -.2), 9.8, 1.1), ((1.2, 1.2), 14.4, 1.15)]

    def draw(self, n, p):
        m = Ripple.draw(self, n, p)
        return np.where(m == LAND, GLASS, m)


class Break(Tide):
    title = "M  H, the shore broken once"

    def draw(self, n, p):
        m = Tide.draw(self, n, p)
        u, v = B.local(n, p)
        m[stroke(u, v, [(3, 4, .7), (9, 11, 2.2)], 1.3) & (n @ p > -.25)] = GLASS
        return m


DESIGNS = [Today, Seam, TwoSpots, Crowded, Bolt, Land, Half, Comet, Tide, Bar, Tide2]


# --------------------------------------------------------------------------
# the measure
# --------------------------------------------------------------------------
LUM = np.array([.30, .59, .11])
WAYS = [(math.cos(a), math.sin(a)) for a in np.arange(8) * math.pi / 4]


def light(ball, state="vga"):
    """Every frame as brightness 0..1, the ball at the middle of its breath."""
    e = np.append(np.array([ball.skin.ink[state](v) for v in (ball.skin.level(state) if hasattr(ball.skin, "level") else ball.skin.rest)], float) @ LUM / 255, 0)
    return np.stack([e[np.where(f == 255, 16, f)] for f in ball.frames])


def soft(a, disc):
    """A frame as a glance takes it: blurred by two pixels, within the ball."""
    k = np.exp(-np.arange(-5, 6) ** 2 / 8.0)
    w = disc.astype(float)
    conv = lambda x: np.apply_along_axis(np.convolve, 0, np.apply_along_axis(np.convolve, 1, x, k, "same"), k, "same")   # noqa: E731
    return conv(a * w) / np.maximum(conv(w), 1e-6)


def shift(a, dx, dy):
    """a moved (dx, dy) pixels, NaN where nothing came."""
    o = np.full(a.shape, np.nan)
    h, w = a.shape
    o[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = a[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return o


def score(ball, state="vga"):
    """What the eye has to go on, over 24 ways of holding the ball, 8 ways of
    rolling it and the frames the game would really show:
      step[s]   how different two images running are at s pixels an image
      way[s]    how often the best match of one image in the next (moved up to
                7 pixels any way) lies within 45 degrees of the way it rolls
      turn[q]   how different a frame is from those q quarter turns on
      same      the share of quarter, half and three quarter turns that differ
                by less than a third of the usual: pictures that look alike"""
    lv, disc = light(ball, state), ball.geo.mask & ~ball.geo.ring
    pick = lambda p: lv[int(np.argmax(ball.poles @ p))]                          # noqa: E731
    dif = lambda a, b: float(np.sqrt(((a - b)[disc] ** 2).mean()))               # noqa: E731
    starts = F.fib_poles(24)
    circ = 2 * math.pi * F.BR
    step, way = {}, {}
    for s in (2, 4, 6, 8, 12):
        d, ok, n = [], 0, 0
        for p in starts:
            for dx, dy in WAYS:
                a, b = pick(p), pick(F.roll_pole(p, dx * s, dy * s))
                d.append(dif(a, b))
                if s < 4:
                    a, b = pick(p), pick(F.roll_pole(p, dx * 4, dy * 4))         # 128 frames move about 2 px at a time: look over two
                best, at = 9, None
                ma = np.where(disc, a, np.nan)
                for my in range(-5, 6):
                    for mx in range(-7, 8):
                        q = shift(ma, mx, my)
                        k = disc & ~np.isnan(q)
                        if k.sum() < 60:
                            continue
                        e = ((q - b)[k] ** 2).mean() / max(b[k].var() + q[k].var(), 1e-4)
                        if e < best:
                            best, at = e, (mx, my * F.ASPECT)
                if at != (0, 0):
                    n += 1
                    ok += (at[0] * dx + at[1] * dy) / math.hypot(*at) > .70
                else:
                    n += 1
        step[s], way[s] = float(np.mean(d)), ok / n
    gl = np.stack([soft(f, disc) for f in lv])
    glance = lambda p: gl[int(np.argmax(ball.poles @ p))]                        # noqa: E731
    look = {q: float(np.mean([dif(glance(p), glance(F.roll_pole(p, dx * circ * q / 4, dy * circ * q / 4))) for p in starts for dx, dy in WAYS]))
            for q in (1, 2, 3)}
    # where the light is: how far its centre swings, and how truly it points at the spot's side
    g = F.Geo(F.BW, F.BH, F.BR, F.ASPECT).pn
    c = np.stack([((f * disc)[..., None] * g[..., :2]).sum((0, 1)) / max((f * disc).sum(), 1e-6) for f in lv])
    swing = float(np.corrcoef(np.concatenate([c[:, 0], c[:, 1]]), np.concatenate([ball.poles[:, 0], ball.poles[:, 1]]))[0, 1])
    turn, every = {}, []
    for q in (1, 2, 3):
        e = [dif(pick(p), pick(F.roll_pole(p, dx * circ * q / 4, dy * circ * q / 4))) for p in starts for dx, dy in WAYS]
        turn[q] = float(np.mean(e))
        every += e
    every = np.array(every)
    return dict(step=step, way=way, turn=turn, look=look, points=swing, spread=float(c.std()), least=float(np.percentile(every, 5)), same=float((every < .12).mean()))


def one_score(cls):
    b = Q.Ball2(cls())
    return b, {st: score(b, st) for st in ("vga", "mono")}


# --------------------------------------------------------------------------
# the outputs
# --------------------------------------------------------------------------
CHOSEN = Ripple
SHOWN = [Today, Seam, TwoSpots, Crowded, Bolt, Land, Half, Comet, Tide, Ripple3, Ripple]
NC = ("offline", "online", "mom")
RUNS = [(2, .3, .95), (4, .95, -.3), (6, -.7, .7), (8, -.2, -.98), (12, .3, .95)]


def lines(cls):
    """One design's two lines of the sheet, VGA and mono, and its score."""
    ball = Q.Ball2(cls())
    img = B.sheet(230 + 5 * (6 * 56 + 14), 2 * 66 + 10)
    F.label(img, (6, 20), cls.title, fill=(255, 220, 120) if cls is CHOSEN else (220, 220, 230), font=F.FONTB)
    if cls is CHOSEN:
        F.label(img, (6, 42), "CHOSEN", fill=(255, 220, 120))
    for j, st in enumerate(("vga", "mono")):
        x = 230
        for sp, dx, dy in RUNS:
            ball.reset()
            for i in range(6):
                ball.advance(sp * dx, sp * dy / F.ASPECT)
                f = ball.pick("vga", False)[0]
                B.paste(img, F.cell(f, Q.glow_at(ball.skin, st, i / Q.HZ), np.array(B.FLOOR[st], np.uint8), 3, 3.6, pad=1), x, 4 + j * 66)
                x += 56
            x += 14
    return np.asarray(img), cls.title, {st: score(ball, st) for st in ("vga", "mono")}


def out_nc(ball, out):
    """On NO CARRIER: three scenes, the ball at two places in its turn."""
    sys.path.insert(0, os.path.join(B.PLAN, "nocarrier/ball"))
    import nball as N
    plate, k, w, hh = B.Plate("nocarrierb"), 4, 40, 28
    img = B.sheet(80 + len(N.PLACES) * (w * k + 4), 30 + 6 * 138)
    for i, (say, x, y) in enumerate(N.PLACES):
        F.label(img, (82 + i * (w * k + 4), 8), say)
        for j in range(6):
            sc = NC[j // 2]
            ball.reset()
            ball.advance(4, 5 + 7 * (i % 3) if j % 2 == 0 else 24)
            a = plate.view(x - w // 2, y - hh // 2, w, hh, sc, .4).copy()
            f, hx, hy = ball.pick("vga", False)
            B.put(a, f, w // 2 - hx, hh // 2 - hy, Q.glow_at(ball.skin, sc, .3 * j))
            B.paste(img, F.mag(a, k, k * 1.2), 80 + i * (w * k + 4), 28 + j * 138)
            F.label(img, (6, 80 + j * 138), sc)
    B.save(img, "on-no-carrier.png", out)


def chosen(_):
    ball = Q.Ball2(CHOSEN())
    s = ball.skin
    Q.out_glow(ball, Q.GLOWS + ("CGA", "HERC"), OUT, "strip-phosphor.png")
    Q.out_places(ball, OUT, "table-phosphor.png")
    pts = B.path_points()
    legs = [i for i in range(1, len(pts) - 1) if abs((pts[i][0] - pts[i - 1][0]) - (pts[i + 1][0] - pts[i][0])) > .5]
    Q.STARTS[:] = [0] + [b for a, b in zip([-9] + legs, legs) if b - a > 1]
    B.out_gif(ball, B.Plate(), OUT, Q.journey(s), "k640-ball-phosphor.gif")
    B.out_json(ball, OUT, "k640-ball-phosphor.json", dict(glow=Q.programs(s, Q.GLOWS + NC)))
    out_nc(ball, OUT)
    return {st: Q.cost(s, st) for st in Q.GLOWS + NC}, B.sizes(ball, lambda g, sk, f: Q.cga_own(sk, np.asarray(f)))


def main():
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        c = pool.submit(chosen, 0)
        got = list(pool.map(lines, SHOWN))
        co, sz = c.result()
    head = B.sheet(got[0][0].shape[1], 26)
    x = 232
    for (sp, dx, dy), way in zip(RUNS, ("down", "right", "down left", "up", "down")):
        F.label(head, (x, 6), "%d px an image, %s" % (sp, way))
        x += 6 * 56 + 14
    B.save(Image.fromarray(np.concatenate([np.asarray(head)] + [g[0] for g in got])), "candidates.png", OUT)
    with open(os.path.join(OUT, "scores.txt"), "w") as f:
        f.write("COMPUTED by kball3.py's score(): 24 ways of holding the ball, 8 ways of rolling it, the frames the game shows.\n"
                "glance  how different the ball is a quarter, a half, three quarters of a turn on, blurred by 2 pixels as a glance has it\n"
                "pixels  the same, pixel by pixel\n"
                "way     how often the best match of one image in the next lies the way the ball rolls, at 4 6 8 12 pixels an image\n"
                "points  how truly the middle of the light says where the spot is (a correlation; 1 is always)\n"
                "step    how different two images running are, at 2 4 6 8 12\n\n")
        f2 = lambda v: " ".join("%.2f" % q for q in v)                           # noqa: E731
        for _, title, sc in got:
            for st in ("vga", "mono"):
                q = sc[st]
                f.write("%-32s %-4s glance %s  pixels %s  way %s  points %.2f  step %s\n" % (
                    title if st == "vga" else "", st, f2(q["look"].values()), f2(q["turn"].values()), f2(list(q["way"].values())[1:]),
                    q["points"], f2(q["step"].values())))
        f.write("\nengine chunk %s\n" % "  ".join("%s %d (zlib %d)" % ((c,) + v) for c, v in sz.items()))
        for st, c in co.items():
            f.write("%-8s idle %4.1f steps/s, worst step %2d colours, %5.1f colours/s = %4.2f a 35 Hz frame;  a hit: worst step %2d (%d clocks), %3d colours over %d ms\n"
                    % (st, c["steps"], c["idle_worst"], c["idle_rate"], c["idle_rate"] / 35, c["flare_worst"], c["flare_worst"] * 114, c["flare_all"], c["flare_ms"]))
    print(open(os.path.join(OUT, "scores.txt")).read())


if __name__ == "__main__":
    main()
