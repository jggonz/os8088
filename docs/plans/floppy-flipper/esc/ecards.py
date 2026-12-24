#!/usr/bin/env python3
"""ESCAPEMENT on the two small cards: the CGA's 320 x 640 in four colours, the Hercules's 640 x 1000 in one bit.

    python3 docs/plans/floppy-flipper/esc/ecards.py       # out/esc-{cga,herc}-plate.png, -over.png, -views.png

eprops.py draws what moves, with this file's pens. CARDS.md says what was chosen and why.

A REDUCTION IS AUTHORED (as ../ehart.py's and ../k640/kcards.py's are). No pixel here comes from the colour
picture: every part is drawn again from the layout's numbers and from ../clockwork/tower/escapement.py's own
(its rails, its signs, where the owl's eyes are), with a fixed answer for its material on each card.

THE PEN. A stroke is (shape, what it is on a CGA, what it is on a Hercules). A shape is a signed distance in
true units, x in world pixels, y in lines x 1.2. draw() rasters it at each card's own resolution. None: not
drawn on that card. The plate and a prop's rest pose are made by the same strokes, so they are one picture.

THE CGA'S FOUR ARE NUMBERS: 0 the dark, 1 verdigris (the iron's seams, green copper, what leads the ball), 2
copper (gears, sleepers, wood), 3 brass (walls, rails, words, whatever is lit). Which colours those are is two
registers (SETS), so a song or midnight can change the room without a pixel moving.

THE GEAR FLOOR is one tile of meshing wheels, 128 pixels wide - 32 bytes on both cards - laid from byte 0. So
a row of floor is, to the packer, the row's first 32 bytes and "again".
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "clockwork", "tower"))
import escapement as S  # noqa: E402  (its numbers; nothing of it is painted)

E, TK, TAU = S.E, S.TK, S.TAU
A = 1.2
W, H = 320, 640
HY = 1.56                                                  # Hercules lines a world line, the other tables'
HH = 1000                                                  # (640 x 1.56 is 998.4: whole scroll rows)
OUT = os.path.join(HERE, "out")
L = TK.layout("escapement")
FLIP = {f["name"]: f for f in L["flippers"]}


# --------------------------------------------------------------------------------- the cards
class Card:
    def __init__(self, name, sx, sy, w, h, ss):
        self.name, self.sx, self.sy, self.w, self.h, self.ss = name, sx, sy, w, h, ss

    def win(self, x0, y0, x1, y1):
        """A world box as this card's pixels, whole, clipped."""
        return (max(0, int(math.floor(x0 * self.sx))), max(0, int(math.floor(y0 * self.sy + 1e-6))),
                min(self.w, int(math.ceil(x1 * self.sx))), min(self.h, int(math.ceil(y1 * self.sy - 1e-6))))

    def grid(self, wn, ss=1):
        """True-unit coordinates of the (sub)pixel centres of a window."""
        x = (wn[0] + (np.arange((wn[2] - wn[0]) * ss) + 0.5) / ss) / self.sx
        y = (wn[1] + (np.arange((wn[3] - wn[1]) * ss) + 0.5) / ss) / self.sy * A
        return np.meshgrid(x.astype(np.float32), y.astype(np.float32))


CGA = Card("cga", 1, 1.0, 320, 640, 4)
HERC = Card("herc", 2, HY, 640, HH, 3)
CARDS = dict(cga=CGA, herc=HERC)
BYTE = dict(cga=4, herc=8)                                 # pixels a byte: four world pixels on both

BAY4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])


def pat_cga(spec, xs, ys):
    """A colour, or (kind, a, b): b on a chequer, on every other line or column, on one in 4 or in 8, else a."""
    if isinstance(spec, (int, np.integer)):
        return np.full(xs.shape, spec, np.uint8)
    kind, a, b = spec
    m = {"chk": (xs + ys) % 2 == 0, "row": ys % 2 == 0, "col": xs % 2 == 0, "qtr": (xs % 2 == 0) & (ys % 2 == 0),
         "dot": ((xs + 2 * ys) % 4 == 0) & (ys % 2 == 0), "far": (xs % 8 == 0) & (ys % 4 == 0) | (xs % 8 == 4) & (ys % 4 == 2), "wide": (xs % 4 == 0) & (ys % 4 == 0) | (xs % 4 == 2) & (ys % 4 == 2)}[kind]
    return np.where(m, b, a).astype(np.uint8)


def pat_herc(spec, xs, ys):
    """0, 1, a share of lit dots (a 4 x 4 ordered pattern), or a named pattern."""
    if isinstance(spec, (int, np.integer)):
        return np.full(xs.shape, spec, np.uint8)
    if isinstance(spec, str):
        return {"row": ys % 2 == 0, "row3": ys % 3 == 0, "col": xs % 2 == 0, "chk": (xs + ys) % 2 == 0, "big": (xs // 2 + ys // 2) % 2 == 0,
                "diag": (xs + ys) % 4 == 0, "dot": (xs % 4 == 0) & (ys % 4 == 0) | (xs % 4 == 2) & (ys % 4 == 2),
                "far": (xs % 8 == 0) & (ys % 4 == 0) | (xs % 8 == 4) & (ys % 4 == 2)}[spec].astype(np.uint8)
    return (BAY4[ys % 4, xs % 4] < spec * 16).astype(np.uint8)


# ------------------------------------------------------------------------------------ shapes
def rect(x0, y0, x1, y1, r=0.0):
    return (lambda X, Y: E.sd_box(X, Y, x0 + r, y0 * A + r, x1 - r, y1 * A - r) - r), (x0, y0, x1, y1)


def circ(cx, cy, r, ry=None):
    if ry is None:
        return (lambda X, Y: np.hypot(X - cx, Y - cy * A) - r), (cx - r, cy - r / A, cx + r, cy + r / A)
    return (lambda X, Y: E.sd_ell(X, Y, (cx, cy * A), r, ry)), (cx - r, cy - ry / A, cx + r, cy + ry / A)


def ring(cx, cy, r0, r1):
    f, b = circ(cx, cy, r1)
    return (lambda X, Y: np.maximum(np.hypot(X - cx, Y - cy * A) - r1, r0 - np.hypot(X - cx, Y - cy * A))), b


def arc(cx, cy, r0, r1, a0, a1):
    """Part of a ring, degrees; 0 right, 90 down."""
    def f(X, Y):
        q, t = np.hypot(X - cx, Y - cy * A), np.degrees(np.arctan2(Y - cy * A, X - cx))
        d = np.abs((t - (a0 + a1) / 2 + 180) % 360 - 180) - (a1 - a0) / 2
        return np.maximum(np.maximum(q - r1, r0 - q), d * math.pi / 180 * q)
    return f, circ(cx, cy, r1)[1]


def line(pts, r):
    q = [(p[0], p[1] * A) for p in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (lambda X, Y: E.sd_pline(X, Y, q) - r), (min(xs) - r, min(ys) - r / A, max(xs) + r, max(ys) + r / A)


def poly(pts, r=0.0):
    q = [(p[0], p[1] * A) for p in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (lambda X, Y: E.sd_poly(X, Y, q) - r), (min(xs) - r, min(ys) - r / A, max(xs) + r, max(ys) + r / A)


def taper(a, b, r0, r1, grow_=0.0):
    ax, ay, bx, by = a[0], a[1] * A, b[0], b[1] * A
    vx, vy = bx - ax, by - ay

    def f(X, Y):
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        return np.hypot(X - (ax + t * vx), Y - (ay + t * vy)) - (r0 + (r1 - r0) * t) - grow_
    m = max(r0, r1) + grow_
    return f, (min(a[0], b[0]) - m, min(a[1], b[1]) - m / A, max(a[0], b[0]) + m, max(a[1], b[1]) + m / A)


def grow(s, g):
    f, b = s
    return (lambda X, Y: f(X, Y) - g), (b[0] - g, b[1] - g / A, b[2] + g, b[3] + g / A)


def edge(s, w):
    """A shape's own outline, w thick, inside it."""
    f, b = s
    return (lambda X, Y: np.maximum(f(X, Y), -f(X, Y) - w)), b


def both(s, q):
    return (lambda X, Y: np.maximum(s[0](X, Y), q[0](X, Y))), tuple(f(a, b) for f, a, b in zip((max, max, min, min), s[1], q[1]))


def less(s, q):
    return (lambda X, Y: np.maximum(s[0](X, Y), -q[0](X, Y))), s[1]


def where(b, fn):
    """fn(X, Y) -> bool, in a world box."""
    return (lambda X, Y: np.where(fn(X, Y), -1.0, 1.0)), b


def gear(g, teeth=0.0):
    r = g.tip + 0.5
    return (lambda X, Y: g.field(X, Y, teeth)), (g.c[0] - r, g.c[1] - r / A, g.c[0] + r, g.c[1] + r / A)


ROWS5, ROWS7 = (2, 1, 2, 1, 2), (2, 1, 1, 2, 1, 1, 2)      # small capitals at Hercules lines


class Word:
    """Lettering: world position of its top left."""
    def __init__(self, x, y, s, tall=False, sc=1, gap=1, centre=False):
        self.m = E.text_mask(s, S.F3Q if not tall else E.F5, gap)
        self.x, self.y, self.sc, self.tall = x - (self.m.shape[1] * sc // 2 if centre else 0), y, sc, tall
        self.w, self.h = self.m.shape[1] * sc, self.m.shape[0] * sc

    def mask(self, card):
        if card.name != "herc":
            return self.x, self.y, E.scale_mask(self.m, self.sc, self.sc)
        rows = ROWS7 if self.tall else ROWS5
        m = np.repeat(self.m[np.repeat(np.arange(len(rows)), np.array(rows) * self.sc)], 2 * self.sc, 1)
        return 2 * self.x, int(round(self.y * HY)) + (int(round(self.h * HY)) - m.shape[0]) // 2, m


class Bits:
    """A small picture in whole world pixels: rows of text, the characters `on` its ink."""
    def __init__(self, x, y, art, on="#", mirror=False):
        rows = art.split()
        self.m = np.array([[c in on for c in r.ljust(max(map(len, rows)), ".")] for r in rows])
        if mirror:
            self.m = self.m[:, ::-1]
        self.x, self.y = x, y

    def mask(self, card):
        if card.name != "herc":
            return self.x, self.y, self.m
        n = int(round(self.m.shape[0] * HY))
        m = self.m[np.minimum(((np.arange(n) + 0.5) / HY).astype(int), self.m.shape[0] - 1)]
        return 2 * self.x, int(round(self.y * HY)), np.repeat(m, 2, 1)


def answer(card, spec, xs, ys):
    return (pat_cga if card.name == "cga" else pat_herc)(spec, xs, ys)


def _put(buf, x, y, m, fn, cl):
    ys, xs = np.nonzero(m)
    ok = (ys + y >= cl[1]) & (ys + y < cl[3]) & (xs + x >= cl[0]) & (xs + x < cl[2])
    v = fn(xs + x, ys + y)
    buf[ys[ok] + y, xs[ok] + x] = v[ok]


def draw(buf, card, strokes, clip=None, only=None):
    """Lay strokes on a card's picture. clip: a box in its pixels. only: a mask that says where it may."""
    n = dict(cga=1, herc=2)[card.name]
    cl = clip or (0, 0, card.w, card.h)
    if only is not None:
        keep = buf.copy()
    for s in strokes:
        spec = s[n]
        if spec is None:
            continue
        fn = lambda xs, ys, spec=spec: answer(card, spec, xs, ys)                          # noqa: E731
        if isinstance(s[0], (Word, Bits)):
            x, y, m = s[0].mask(card)
            if len(s) > 3 and s[3]:                        # in a black line
                g = np.zeros((m.shape[0] + 2, m.shape[1] + 2), bool)
                for dy in range(3):
                    for dx in range(3):
                        g[dy:dy + m.shape[0], dx:dx + m.shape[1]] |= m
                _put(buf, x - 1, y - 1, g, lambda xs, ys: np.zeros(xs.shape, np.uint8), cl)
            _put(buf, x, y, m, fn, cl)
            continue
        f, b = s[0]
        wn = card.win(b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)
        ss = card.ss if (wn[2] - wn[0]) * (wn[3] - wn[1]) < 9000 else 2                    # (before the clip: a pose must raster as the plate does)
        wn = (max(wn[0], cl[0]), max(wn[1], cl[1]), min(wn[2], cl[2]), min(wn[3], cl[3]))
        if wn[2] <= wn[0] or wn[3] <= wn[1]:
            continue
        X, Y = card.grid(wn, ss)
        c = (f(X, Y) < 0).reshape(wn[3] - wn[1], ss, wn[2] - wn[0], ss).mean((1, 3)) >= 0.5
        _put(buf, wn[0], wn[1], c, fn, cl)
    if only is not None:
        buf[~only] = keep[~only]
    return buf


C1, C2, C3 = ("chk", 0, 1), ("chk", 0, 2), ("chk", 0, 3)


def solid(s, c, h, line_=1.2):
    """A thing with a black line round it."""
    return [(grow(s, line_), 0, 0), (s, c, h)]


# ===================================================================== wheels
def wheel(g, c=2, h=0.5, teeth=0.0, back=True):
    """A wheel in one of the cut-aways: its metal in a chequer, hard teeth, a bright boss."""
    x, y = g.c
    s = [(circ(x, y, g.tip + 1.0), 0, 0)] if back else []
    s += [(gear(g, teeth), ("chk", 0, c), h), (edge(gear(g, teeth), 0.9), None, 1)]
    s += [(ring(x, y, g.root - 1.6, g.root - 0.4), c, None), (circ(x, y, g.hub), c, 0), (ring(x, y, g.hub - 1.0, g.hub), None, 1), (circ(x, y, g.hub * 0.42), 0, 1)]
    return s


FLOOR_SEED = 58
TILE = 128                                                 # the gear floor's tile, in world pixels and in true units


def floor_wheels():
    """Meshing wheels on a torus TILE by TILE true units, packed by a seed picked for how little it leaves empty."""
    m, out, dead = 3.0, [], 0
    rng = np.random.default_rng(FLOOR_SEED)

    def gap(p, q, r):
        dx, dy = [abs((a - b + TILE / 2) % TILE - TILE / 2) for a, b in zip(p, q)]
        return math.hypot(dx, dy) - r

    def fits(c, tip, mate=None):
        return all(gap(c, E.T(o.c), tip + o.tip + 0.6) > 0 for o in out if o is not mate)
    out.append(S.Gear((34, 34 / A), 24, m, way=1, off=0.1))
    while dead < 900:
        sizes = [16, 14, 12, 10] if dead < 300 else [10, 8, 7]
        if dead < 700:                                     # one that meshes with one that is there
            p = out[rng.integers(len(out))]
            g = p.drive(int(rng.choice(sizes)), float(rng.uniform(0, 360)))
        else:                                              # or a new train
            p, g = None, S.Gear(tuple(rng.uniform(0, TILE, 2) / (1, A)), int(rng.choice(sizes)), m, off=float(rng.uniform(0, 6)))
        c = E.T(g.c)
        if fits(c, g.tip, p):
            g.c = (c[0] % TILE, c[1] % TILE / A)
            out.append(g)
            dead = 0
        else:
            dead += 1
    return out


_TILE = {}


def floor_tile(card):
    """The tile in a card's own pixels: (rows, columns). Its height is whole lines: 107 or 166."""
    if card.name in _TILE:
        return _TILE[card.name]
    w = TILE * card.sx
    h = int(round(TILE / A * card.sy))
    ss = card.ss
    X, Y = np.meshgrid((np.arange(w * ss) + 0.5) / ss / card.sx, (np.arange(h * ss) + 0.5) / (h * ss) * TILE)
    out = np.zeros((h, w), np.uint8)
    ys, xs = np.mgrid[0:h, 0:w]

    def cover(f):
        return (f < 0).reshape(h, ss, w, ss).mean((1, 3)) >= 0.5
    for k, g in enumerate(floor_wheels()):
        d, q = np.full(X.shape, 9e3, np.float32), np.full(X.shape, 9e3, np.float32)
        th = np.zeros(X.shape, np.float32)
        cx, cy = E.T(g.c)
        for ox in (-TILE, 0, TILE):
            for oy in (-TILE, 0, TILE):
                if abs(cx + ox - TILE / 2) > TILE / 2 + g.tip + 1 or abs(cy + oy - TILE / 2) > TILE / 2 + g.tip + 1:
                    continue
                d = np.minimum(d, g.field(X - ox, Y - oy, 0))
                r = np.hypot(X - cx - ox, Y - cy - oy)
                th = np.where(r < q, np.arctan2(Y - cy - oy, X - cx - ox), th)
                q = np.minimum(q, r)
        floor_wheel(card, out, xs, ys, cover, g, d, q, th)
    _TILE[card.name] = out
    return out


def floor_wheel(card, out, xs, ys, cover, g, d, q, th):
    """One wheel of the floor. Dim: its rim is what one sees, in dots, with a dot for each tooth."""
    cga = card.name == "cga"
    body = cover(d)
    out[cover(q - g.tip - 0.5)] = 0
    if cga:
        tooth = body & cover(g.root - 0.2 - q)
        rim = cover(np.maximum(q - g.root, g.root - 1.3 - q))
        out[tooth & (ys % 2 == 0) & ((xs + ys // 2) % 2 == 0)] = 2
        out[rim & ((xs + ys) % 2 == 0)] = 2
        hub = cover(np.maximum(q - 3.2, 1.6 - q))
        out[hub & ((xs + ys) % 2 == 0)] = 2
    else:
        rim = cover(np.maximum(d, -d - 0.8))
        out[rim & ((xs + ys) % 2 == 0)] = 1
        hub = cover(np.maximum(q - 3.4, 2.4 - q))
        out[hub & ((xs + ys) % 2 == 0)] = 1
    if g.N >= 16:                                          # arms
        k = g.N // 4
        v = np.abs((th * k / TAU + 0.5) % 1.0 - 0.5) * TAU / k * q
        arm = cover(np.maximum(np.maximum(v - (0.75 if cga else 0.6), 4.4 - q), q - (g.root - 2.6)))
        out[arm & ((xs + ys) % 2 == 0)] = 2 if cga else 1


def lay_floor(buf, card, mask):
    t = floor_tile(card)
    y0 = int(400 * card.sy)
    ys, xs = np.nonzero(mask)
    buf[ys, xs] = t[(ys - y0) % t.shape[0], xs % t.shape[1]]


# ===================================================================== the iron floor
def iron(card):
    """Plates 40 by 32, laid in courses: a seam is dots, a corner has its rivet, some plates a tread."""
    b = np.zeros((card.h, card.w), np.uint8)
    ys, xs = np.mgrid[0:card.h, 0:card.w]
    if card.name == "cga":
        row = ys // 32
        x = xs + (row % 2) * 20
        ex, ey, cx = x % 40, ys % 32, x // 40
        b[(ey == 0) & (xs % 4 == 0) | (ex == 0) & (ys % 4 == 0)] = 1
        kind = (cx * 7 + row * 5) % 4
        inn = (ex > 4) & (ex < 38) & (ey > 4) & (ey < 29)
        b[(kind == 1) & inn & (xs % 8 == 0) & (ys % 8 == 4) | (kind == 1) & inn & (xs % 8 == 4) & (ys % 8 == 0)] = 1
        for rx, ry in ((4, 3), (36, 3), (4, 29), (36, 29)):
            b[(ex == rx) & (ey == ry)] = 1
    else:
        row = ys // 50
        x = xs + (row % 2) * 40
        ex, ey, cx = x % 80, ys % 50, x // 80
        b[(ey == 0) & (xs % 4 == 0) | (ex == 0) & (ys % 4 == 0)] = 1
        kind = (cx * 7 + row * 5) % 4
        inn = (ex > 7) & (ex < 74) & (ey > 5) & (ey < 46)
        b[(kind == 1) & inn & (xs % 8 == 0) & (ys % 8 == 4) | (kind == 1) & inn & (xs % 8 == 4) & (ys % 8 == 0)] = 1
        for rx, ry in ((8, 5), (72, 5), (8, 45), (72, 45)):
            b[(ex // 2 == rx // 2) & (ey == ry)] = 1
    return b


def stone(card, buf):
    """The tower's own wall, down each side."""
    s = []
    for x0, x1, top in ((0, 8, 70), (312, 320, 88)):
        s += [(rect(x0, top, x1, 641), ("qtr", 0, 1), 0.25)]
        for k, y in enumerate(range(top + 6, 640, 16)):
            s += [(rect(x0, y, x1, y + 1), 0, 0), (rect(x0 + (2 if k % 2 else 5), y, x0 + (3 if k % 2 else 6), y + 16), 0, 0)]
    draw(buf, card, s)


# ===================================================================== rails
G = S.GAUGE
RL, RJ, RD, smooth = S.RL, S.RJ, S.RD, S.wire               # the roads as lines, and a wire beside one: escapement.py's
RLEN = {n: d[-1][2] for n, d in RD.items()}


def px(q):
    """True units to world pixels."""
    return [(p[0], p[1] / A) for p in q]


def dist(n, x, y):
    P = RL[n]
    return min(float(E.sd_seg(np.array(x), np.array(y), a, b)) for a, b in zip(P, P[1:]))


def pieces(pts, keep):
    """The runs of a line whose points pass."""
    out, cur = [], []
    for p in pts:
        if keep(p):
            cur.append((p[0], p[1] / A))
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [c for c in out if len(c) > 2]


def rail_parts():
    """-> (wires, sleepers, the two blades): polylines in world pixels."""
    jy = RJ[1]
    wires, blades = [], [None, None]
    inn = lambda n, p: dist(n, p[0], p[1]) < G - 0.3                                       # noqa: E731
    for n, other in (("left", "right"), ("right", "left")):
        for sg in (-1, 1):
            w = smooth(n, sg * G)
            top = lambda p: p[1] < jy + 0.5 or abs(p[0] - 188) > 40                        # noqa: E731
            wires += pieces(w, lambda p: top(p) and not (inn(other, p) and p[1] > 225 * A))
            b = pieces(w, lambda p: top(p) and inn(other, p) and p[1] > 225 * A)
            if b and (n, sg) in (("left", 1), ("right", -1)):
                blades[0 if n == "left" else 1] = max(b, key=len)
    ties = []
    for n in ("left", "right"):
        d, a, b = (smooth(n, o) for o in (0.0, -G - 1.6, G + 1.6))
        s0 = 4.5
        for i, p in enumerate(d):
            if p[2] >= s0:
                s0 += 9.0
                if p[1] > jy - 3 and abs(p[0] - 188) < 40 or n == "right" and dist("left", p[0], p[1]) < G:     # (the junction's, and where two roads lie over each other)
                    continue
                ties.append([(a[i][0], a[i][1] / A), (b[i][0], b[i][1] / A)])
    ties += [px(t) for t in S.JUNCTION["ties"] if t[0][1] < 392]
    d, a, b = (smooth("up", o) for o in (0.0, -G - 1.6, G + 1.6))                          # the foot of the ramp's own road
    ties += [px((a[i][:2], b[i][:2])) for i in (next(i for i, p in enumerate(d) if p[2] >= s0) for s0 in np.arange(4.5, 72, 9.0)) if a[i][1] >= 392]
    wires += [px(sorted(w, key=lambda p: -p[1])) for w in S.JUNCTION["wires"]]
    return wires, ties, blades


WIRES, TIES, BLADES = rail_parts()


def chunks(pts, n=7):
    """A long line as short ones, end on end: each is rastered in its own small window."""
    return [pts[k:k + n + 1] for k in range(0, max(1, len(pts) - 1), n)]


def rail(under=False):
    """under: the black it lies in. Then sleepers, then the wires over them, and the nose where two of them meet."""
    if under:                                              # (the siding's stops short of its mouth)
        return [(line(q, G + 1.0), 0, 0) for r in (RL["up"], RL["left"], RL["right"], [p for p in RD["siding"] if p[2] > 9.0][::10]) for q in chunks(px(r), 3)]
    s = [(line(t, 0.62), 2, 1) for t in TIES]
    s += [(line(q, 1.75), 0, 0) for w in WIRES for q in chunks(w)] + [(line(q, 1.0), 3, 1) for w in WIRES for q in chunks(w)]
    return s + [(poly(px(S.JUNCTION["nose"]), 0.9), 3, 1)]


def rail_studs():
    s = []
    for n, at in (("left", (28, 62, 96, 128, 168, 208, 248, 288, 328, 352)), ("right", (60, 92, 128, 156, 190, 230, 268, 306, 344))):
        w = (smooth(n, -G), smooth(n, G))
        for s0 in at:
            if s0 < RLEN[n] - 12:
                i = next(i for i, p in enumerate(w[0]) if p[2] >= s0)
                for q in w:
                    if 9 < q[i][0] < 311:
                        s += [(circ(q[i][0], q[i][1] / A, 2.0), 3, 1), (circ(q[i][0], q[i][1] / A, 0.8), 2, 0)]
    return s


# ===================================================================== walls
def wall_strokes():
    """-> (steel, brass): the walls the ball meets, as the layout has them."""
    steel, brass = [], []
    for w in L["walls"]:
        if w["id"] in ("key", "latch", "lever", "board") or (w["id"] or "").startswith("mouse"):
            continue
        a, b, r = w["a"], w["b"], w["r"]
        if (a, b) in (([286, 250], [284, 276]), ([46, 358], [46, 346]), ([46, 346], [120, 334]), ([120, 334], [120, 347]), ([46, 358], [120, 347])):
            continue
        for p, q in ([((8, 636), (8, 135)), ((8, 84), (8, 72))] if a[1] == 636 else [(a, b)]):
            (brass if r == 1.5 else steel).append(line([p, q], r))
    return steel, brass


POSTS = (((8, 72), 3.2), ((34, 92), 2.6), ((34, 126), 2.6), ((288, 322), 2.8), ((160, 398), 3.4), ((222, 398), 3.4), ((173, 354), 2.8), ((209, 354), 2.8),
         ((33, 494), 3.2), ((24, 449), 2.6), ((312, 354), 2.6))


# ===================================================================== the clock's end
CK, RC = S.CLOCK, S.RC


def polar(c, r, deg):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a) / A)


def sky():
    """Past the arch: the glass roof's ribs, stars, and the evening low down."""
    out = where((132, 0, 320, 100), lambda X, Y: ((np.hypot(X - CK[0], Y - CK[1] * A) > 97.5) & (Y < CK[1] * A + 6)) & ((X > 143) | (Y > 50) & (X > 138)))
    s = [(out, 0, 0)]
    glow = both(out, rect(132, 34, 320, 100))
    s += [(glow, ("wide", 0, 2), "far"), (both(out, rect(132, 62, 320, 100)), ("qtr", 0, 2), "dot")]
    for r in (116, 140):
        s += [(both(ring(CK[0], CK[1], r - 1.9, r + 1.9), out), 0, 0), (both(ring(CK[0], CK[1], r - 0.6, r + 0.6), out), C1, "chk")]
    for a in (-22, -38, -54, -70, -90, -110, -126, -140):
        q = line([polar(CK, 97, a), polar(CK, 175, a)], 0.7)
        s += [(both(grow(q, 1.3), out), 0, 0), (both(q, out), C1, "chk")]
    rng = np.random.default_rng(5)
    for _ in range(34):
        x, y = int(rng.integers(146, 318)), int(rng.integers(1, 44))
        if math.hypot(x - CK[0], (y - CK[1]) * A) > 103 and min(abs(math.hypot(x - CK[0], (y - CK[1]) * A) - r) for r in (116, 140)) > 3:
            s.append((rect(x, y, x + 1, y + 1), 3, 1))
    return s


def arch():
    band = arc(CK[0], CK[1], 88.0, 98.0, -163, 2)
    s = [(grow(band, 1.2), 0, 0), (band, C2, 0.25), (arc(CK[0], CK[1], 96.6, 98.0, -163, 2), 2, 1), (arc(CK[0], CK[1], 91.4, 92.6, -163, 2), 0, 0), (arc(CK[0], CK[1], 88, 91.4, -163, 2), 3, 1)]
    for a in np.arange(-154, 1, 18.0):
        p = polar(CK, 94.6, a)
        s += [(circ(p[0], p[1], 2.2), 0, 0), (circ(p[0], p[1], 1.3), 3, 1)]
    return s


def lane_rings():
    """Hair lines in the lane round the clock, the iron there left plain."""
    s = [(circ(CK[0], CK[1], 88), 0, 0)]
    for r, n in ((64.0, 60), (71.5, 48), (79.0, 60)):
        def f(X, Y, r=r, n=n):
            q, t = np.hypot(X - CK[0], Y - CK[1] * A), np.arctan2(Y - CK[1] * A, X - CK[0])
            return np.maximum(np.abs(q - r) - 0.75, (np.abs(np.mod(t * n / TAU, 1) - 0.5) - 0.13) * TAU / n * q)
        s.append(((f, circ(CK[0], CK[1], r + 1)[1]), 2, "chk"))
    return s


NUM = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


def numeral(k):
    """An hour, seen from behind, so they go round to the left: black strokes across the chapter ring."""
    a = -math.radians(30 * k)
    cx, cy = CK[0] + 41.6 * math.sin(a), CK[1] * A - 41.6 * math.cos(a)
    word = NUM[k]
    wid = dict(I=2.6, V=5.4, X=5.4)
    tot, at, segs = sum(wid[c] for c in word), 0.0, []
    h = 3.4
    for c in word:
        w = wid[c]
        m, e = at + w / 2 - tot / 2, 1.9
        segs += dict(I=[((m, -h), (m, h))], V=[((m - e, -h), (m, h)), ((m + e, -h), (m, h))], X=[((m - e, -h), (m + e, h)), ((m + e, -h), (m - e, h))])[c]
        at += w

    def w_(p):                                             # mirrored, turned, set down
        x, y = -p[0], p[1]
        return cx + x * math.cos(a) - y * math.sin(a), (cy + x * math.sin(a) + y * math.cos(a)) / A
    return [(line([w_(p), w_(q)], 0.62), 0, 0) for p, q in segs]


BASE = 17.0                                                # the river, true units below the clock's middle


def clock():
    x, y = CK
    s = [(circ(x, y, RC + 2.6), 0, 0)]
    g = S.Gear(CK, 44, 2.4, inner=49.0)
    s += [(gear(g), 2, 0.5), (edge(gear(g), 0.8), None, 1), (ring(x, y, 50.6, 52.0), 0, 0)]
    s += [(circ(x, y, 50.6), 3, 1), (circ(x, y, 48.6), 0, 0), (circ(x, y, 47.4), 3, 1)]
    for k in range(60):
        if k % 5:
            p, q = polar(CK, 45.6, 6 * k), polar(CK, 47.6, 6 * k)
            s.append((line([p, q], 0.3), None, 0))
    for k in range(12):
        s += numeral(k)
    s += [(circ(x, y, 36.2), 0, 0)]
    # the evening: bars of light that thicken toward the sun, the sun, the roofs against it, the river
    gl = circ(x, y, 35.0)
    sun = (x - 24.5, y - 2 / A)
    s += [(both(gl, rect(x - 36, y - 22 / A, x + 36, y + BASE / A)), ("wide", 0, 2), "far"),
          (both(gl, rect(x - 36, y - 12 / A, x + 36, y + BASE / A)), ("qtr", 0, 2), "dot"),
          (both(gl, rect(x - 36, y - 2 / A, x + 36, y + BASE / A)), C2, 0.25),
          (circ(sun[0], sun[1], 7.6), 0, 0), (circ(sun[0], sun[1], 6.2), 3, 1)]
    for x0, y0, a, b in ((-15, -19, 15, 1.0), (15, -13, 13, 1.0), (-13, -8, 12, 0.9), (18, -3, 11, 0.9)):
        s.append((both(gl, circ(x + x0, y + y0 / A, a, b)), 2, 1))

    def roofs(X, Y):
        h, far = S.skyline(X - x)
        up = BASE - (Y - y * A)
        return (np.maximum(h + 1.0, far) > up) & (up > -0.6)
    s.append((both(where((x - 36, y - 20, x + 36, y + 17), roofs), gl), 0, 0))
    rng = np.random.default_rng(3)
    for _ in range(22):                                    # windows
        wx, wy = int(rng.integers(-31, 32)), int(rng.integers(5, 13))
        s.append((both(rect(x + wx, y + wy, x + wx + 1, y + wy + 1), where((x - 36, y, x + 36, y + 15), lambda X, Y: (S.skyline(X - x)[0] > BASE + 1.4 - (Y - y * A)))), 3, 1))
    s.append((both(gl, rect(x - 36, y + 15, x + 36, y + 40)), 0, 0))
    for k, yy in enumerate(range(16, 30, 2)):
        w = 27 - 1.1 * k
        s.append((both(gl, rect(x - w + 3 * (k % 2), y + yy, x + w - 5 * (k % 3), y + yy + 1)), 2, 0.5))
        s.append((both(gl, rect(sun[0] - 3 + k % 2, y + yy, sun[0] + 5 - k % 3, y + yy + 1)), 3, 1))
    for dx in range(-33, 34, 11):                          # a bridge over it
        s.append((both(gl, rect(x + dx - 1, y + 14, x + dx + 1, y + 19)), 0, 0))
    s.append((both(gl, rect(x - 36, y + 14, x + 36, y + 15.6)), 0, 0))
    return s


def spade(deg, length, neck, wide, r0):
    """A hand: a stem, then a leaf. deg from twelve, clockwise."""
    a = math.radians(deg)

    def f(X, Y):
        x, y = X - CK[0], Y - CK[1] * A
        s, q = x * math.sin(a) - y * math.cos(a), np.abs(x * math.cos(a) + y * math.sin(a))
        stem = np.where((s > r0) & (s < neck + 2), 1.1, -9)
        leaf = np.where((s > neck) & (s < length), wide * np.interp((s - neck) / (length - neck), [0, 0.18, 0.40, 0.66, 1], [0.3, 0.86, 1, 0.6, 0.12]), -9)
        return q - np.maximum(stem, leaf)
    e = (CK[0] + length * math.sin(a), CK[1] - length * math.cos(a) / A)
    return f, (min(e[0], CK[0]) - 6, min(e[1], CK[1]) - 6, max(e[0], CK[0]) + 6, max(e[1], CK[1]) + 6)


def hands(hour):
    """The minute hand stands at twelve. The hour hand, seen from behind, goes round to the left: hour is 7 to 12."""
    x, y = CK
    big, sm = spade(0, 42.5, 31, 2.3, 0), spade(-30.0 * hour, 28.5, 12, 4.4, 0)
    s = [(grow(sm, 1.5), 0, 0), (grow(big, 1.3), 0, 0), (sm, 3, 1), (big, 3, 1)]
    if hour == 12:                                         # one over the other: the hour's leaf is split by the minute's stem
        s += [(line([(x, y - 11 / A), (x, y - 27 / A)], 0.8), 0, 0)]
    return s + [(circ(x, y, 6.2), 0, 0), (circ(x, y, 5.0), 3, 1), (circ(x, y, 2.2), 2, 0)]


# ===================================================================== bells, the cuckoo's house
CUPS = S.CUPS


def bell_wheels():
    e = S.wheel(CUPS[0], 20, 2.6, "brass", way=-1)
    q0, q1 = E.T(CUPS[0]), E.T(CUPS[1])
    away, need = math.hypot(q1[0] - q0[0], q1[1] - q0[1]), (16 * 2.6 + 0.25, 12 * 2.6 + 0.25)
    turn = math.acos((need[0] ** 2 + away ** 2 - need[1] ** 2) / (2 * need[0] * away)) if away < sum(need) else 0.0
    f = S.dress(e.drive(12, math.degrees(math.atan2(q1[1] - q0[1], q1[0] - q0[0]) + turn)))
    fc = E.T(f.c)
    g = S.dress(f.drive(12, math.degrees(math.atan2(q1[1] - fc[1], q1[0] - fc[0]))))
    return e, f, g, S.wheel(CUPS[2], 16, 2.6, "brass", way=1)


def cut_away(gs, pad=2.8, extra=()):
    """The iron cut round some wheels: black, with a rolled lip."""
    fs = [circ(g.c[0], g.c[1], g.tip + pad) for g in gs] + list(extra)
    b = tuple(f(q[1][i] for q in fs) for i, f in enumerate((min, min, max, max)))
    d = (lambda X, Y: np.min([q[0](X, Y) for q in fs], 0)), b
    return [(grow(d, 1.6), 0, 0), (d, 1, 1), (grow(d, -1.1), 0, 0)]


def cup(n, lit=False):
    x, y = CUPS[n]
    s = [(circ(x, y, 13.0), 0, 0), (circ(x, y, 12.0), 3, 1), (circ(x, y, 10.0), 0, 0)]
    c = (2, 2, 1)[n]
    if lit:
        s += [(circ(x, y, 9.2), c, 1), (circ(x, y, 7.2), 0, 0), (circ(x, y, 6.2), 3, 1), (circ(x, y, 1.8), 0, 0)]
    else:
        s += [(circ(x, y, 7.6), ("chk", 0, c), 0.5), (edge(circ(x, y, 7.6), 1.0), c, 1), (circ(x - 2.4, y - 2.4, 1.7), 3, 1), (circ(x + 0.4, y + 0.4, 1.3), 0, 0)]
    return s


BIRD = (30, 110)


def chalet():
    """The cuckoo's house on the tower's wall."""
    s = [(poly([(-4, 84), (8, 87), (36, 91), (36, 128), (8, 134), (-4, 134)], 1.4), 0, 0)]
    s += [(poly([(0, 84), (8, 87), (34, 91), (34, 126), (8, 132), (0, 132)]), ("col", 0, 2), "col")]
    s += [(line([(8, 132), (34, 126)], 2.0), 3, 1), (line([(34, 97), (34, 126)], 2.0), 3, 1)]
    s += [(circ(13, 112.5, 11.0), 0, 0), (ring(13, 112.5, 7.8, 9.8), 3, 1)]
    for k in range(6):
        s.append((line([polar((13, 112.5), 3, 60 * k + 10), polar((13, 112.5), 7.4, 60 * k + 10)], 0.8), 2, 1))
    s += [(circ(13, 112.5, 2.7), 3, 1), (circ(13, 112.5, 1.0), 0, 0)]
    return s


def gable():
    """Its roof: shingles of green copper, over the wall and over the ball."""
    s = []
    ax, ay = 15.0, 73.5
    pitch = 0.92 / A
    roof = poly([(ax, ay - 1), (ax + 28, ay - 1 + 28 * pitch), (ax + 28, ay + 11 + 28 * pitch), (ax, ay + 11), (ax - 28, ay + 11 + 28 * pitch), (ax - 28, ay - 1 + 28 * pitch)])
    face = poly([(ax - 15, 86), (ax, 82), (ax + 17, 95), (ax + 17, 100), (ax - 15, 100)])
    s += [(both(face, rect(0, 80, 33, 100)), 0, 0), (arc(ax, 97, 3.0, 6.0, -175, -5), 2, 1), (circ(ax, 96, 1.6), 3, 1)]
    s += [(grow(roof, 1.6), 0, 0), (roof, C1, 0.25)]
    for k in (3.4, 7.0):
        s.append((line([(ax - 27, ay + k + 27 * pitch), (ax, ay + k), (ax + 27, ay + k + 27 * pitch)], 0.55), 0, 0))
    s += [(line([(ax - 27, ay + 10.4 + 27 * pitch), (ax, ay + 10.4), (ax + 27, ay + 10.4 + 27 * pitch)], 0.9), 1, 1),
          (line([(ax - 28, ay - 0.6 + 28 * pitch), (ax, ay - 0.6), (ax + 28, ay - 0.6 + 28 * pitch)], 0.9), 1, 1)]
    s += [(rect(13, 68, 17, 74), 0, 0), (rect(14, 70, 16, 74), 3, 1), (circ(15, 69.6, 2.3), 3, 1)]
    return s


def bird(x, gape):
    """The bird in profile, facing out: its body, head and tail, then its beak's two halves."""
    y = BIRD[1]
    return ([circ(x - 0.5, y + 1.5, 8.4, 5.6), circ(x + 4, y - 3.4, 4.8), poly([(x - 5, y - 1), (x - 12, y + 3), (x - 12, y + 6), (x - 4, y + 5)])],
            [poly([(x + 7, y - 6), (x + 13.6, y - 5.2 - gape), (x + 7.6, y - 3)]), poly([(x + 7, y - 3.4), (x + 12.4, y - 2.6 + gape), (x + 6.6, y - 0.6)])])


HALF, FULL = (41.0, 0.4), (49.6, 2.2)


def cuckoo(pose):
    """shut, ajar, half, out: a door, an eye in the dark, the bird on its lazy tongs with its beak open."""
    y = BIRD[1]
    s = [(grow(q, 1.5), 0, 0) for w in (HALF, FULL) for part in bird(*w) for q in part] + [(rect(30, y - 3, 46, y + 6), 0, 0)]      # the dark it comes out in
    s += [(rect(24, 101, 36, 120), 0, 0)]
    if pose in ("shut", "ajar"):
        s += [(line([(34, 100), (34, 121)], 2.0), 3, 1), (rect(24, 101, 34, 120), 0, 0), (rect(24, 101, 34, 120), 2, 1), (rect(25, 102, 33, 119), 0, 0)]
    if pose == "shut":
        s += [(rect(25, 102, 33, 119), C2, 0.5), (rect(28.5, 102, 29.5, 119), 0, 0), (Bits(26, 107, "##.## ##### ##### .###. ..#.."), 3, 1, True)]
    elif pose == "ajar":
        s += [(rect(25, 102, 27, 119), 2, 1), (rect(31, 102, 33, 119), 2, 1), (circ(29.3, 108, 1.5), 3, 1)]
    else:
        x, gape = HALF if pose == "half" else FULL
        s += [(rect(24, 101, 26, 120), 2, 1), (rect(32, 100, 36, 102), 3, 1), (rect(32, 119, 36, 121), 3, 1)]
        for k in range(int((x - 30) / 5)):
            a = 27 + 5 * k
            for g in (-1, 1):
                s.append((line([(a, y + 1.5 - 2.6 * g), (a + 5, y + 1.5 + 2.6 * g)], 0.65), 2, 1))
        body, bk = bird(x, gape)
        s += [(grow(q, 1.5), 0, 0) for q in body + bk] + [(q, 3, 1) for q in body] + [(q, 2, 1) for q in bk]
        s += [(edge(circ(x - 3, y + 1.4, 5.2, 2.8), 0.9), 0, 0), (circ(x + 4.8, y - 4.2, 1.2), 0, 0), (circ(x - 3, y + 1.4, 3.8, 1.6), 2, 0.5)]
    return s


# ===================================================================== the mouse run and its tube
def mouserun():
    s = []
    # the skirting, gnawed
    s += [(rect(9, 223, 49, 250), 0, 0), (rect(10, 224, 48, 249), ("row", 0, 2), "row"), (rect(10, 224, 48, 226), 3, 1), (rect(10, 227, 48, 228), 0, 0), (rect(47, 224, 48, 249), 2, 1)]
    hole = both(poly([(13, 250), (13, 239), (17, 231.5), (26.5, 228.6), (36, 231.5), (40, 239), (40, 250)]), rect(10, 224, 48, 250))
    s += [(grow(hole, 1.6), 3, 1), (hole, 0, 0)]
    for x, y in ((14, 236), (18, 231), (27, 228.6), (35, 231), (39.4, 236.5)):
        s.append((circ(x, y, 1.7), 0, 0))
    for x, y in ((16, 253), (20, 255), (41, 252), (38, 255), (45, 254)):
        s += [(rect(x, y, x + 1, y + 1), 3, 1)]
    # the tube
    tube = line([(14.4, 227), (14.4, 186), (15.2, 180), (18, 176), (20, 174)], 3.9)
    s += [(grow(tube, 1.2), 0, 0), (tube, C2, 0.25), (both(tube, line([(11.6, 227), (11.6, 186), (13, 179)], 1.1)), 3, 1), (both(tube, line([(17.6, 227), (17.6, 187), (18, 181)], 0.7)), 2, 1)]
    for y, w in ((225.6, 6.0), (209.5, 5.2), (191, 5.2)):
        s += [(rect(14.4 - w - 1, y - 2.6, 14.4 + w + 1, y + 2.6), 0, 0), (rect(14.4 - w, y - 1.7, 14.4 + w, y + 1.7), 3, 1)]
    s += [(rect(11, 212.6, 18, 222), 0, 0), (rect(12, 213.4, 17, 221), 3, 1), (rect(13, 214.4, 16, 220), 0, 0), (rect(13, 215, 14, 217), 1, 1)]
    # the mouth and its lid
    x, y = 20, 172
    s += [(circ(x, y, 12.6), 0, 0), (circ(x, y, 11.4), 3, 1), (circ(x, y, 9.4), 0, 0), (arc(x, y, 6.6, 8.6, 10, 150), 2, 1)]
    lid = circ(x + 0.6, y - 15.0 / A, 10.4, 6.0)
    s += [(grow(lid, 1.3), 0, 0), (lid, 2, 1), (circ(x + 0.6, y - 16.2 / A, 8.4, 4.0), C2, 0.5), (edge(lid, 1.0), 3, 1)]
    s += [(rect(x - 7, y - 9.6, x - 3, y - 7.4), 3, 1), (rect(x + 3, y - 9.6, x + 7, y - 7.4), 3, 1)]
    return s


def mouse_sign():
    x0, y0 = 48, 244
    s = [(rect(x0 - 1, y0 - 1, x0 + 18, y0 + 14), 0, 0), (rect(x0, y0, x0 + 17, y0 + 13), 3, 1), (Bits(x0 + 2, y0 + 2, S.LITTLE), 0, 0)]
    for x in (51, 62):
        for k in range(5):
            s.append((rect(x + k % 2, y0 - 2 - 2 * k, x + 1 + k % 2, y0 - 2 * k), 2 if k % 2 else 3, 1))
    return s


# ===================================================================== mice, the vane, the pendulum
MICE = [175 + 22 * k for k in range(3)]


def board():
    """The pillar they live in, its rings, its cap and foot; and the slate before it, screwed down, the pit's edge round it."""
    s = [(rect(159, 158, 180, 233), 0, 0), (rect(177, 158, 178, 214), 1, 1), (rect(177, 215, 178, 232), ("row", 0, 1), "row3"), (rect(166, 158, 177, 159), 1, 1)]
    s += [(rect(149, 157, 160, 235), 0, 0), (rect(150, 162, 152, 230), 3, 1), (rect(153, 162, 159, 230), ("row", 0, 2), "row")]
    for y, up in ((157, 0), (229, 1)):
        s += [(rect(148, y, 161, y + 6), 0, 0), (rect(149, y + up, 160, y + 2 + up), 3, 1), (rect(149, y + 3 + up, 160, y + 4 + up), 3, 1)]
    s += [(rect(x, y, x + 1, y + 1), 1, 1) for x in (164, 173) for y in (161, 230)]
    return s + [(both(circ(154.5, y, 6.0, 3.0), rect(149, y - 3, 160, y + 3)), 3, 1) for y in (186, 208)]


def mouse(pose):
    """A hole of the pillar (the first; the three are one picture), and what is in it. look, sniff: he is up. leap: just
    caught. in: nobody home."""
    y = MICE[0]
    hole = both(circ(161, y, 8.6, 8.0), rect(152, y - 8, 159, y + 8))
    s = [(rect(152, y - 11, 176, y + 10), 0, 0), (rect(152, y - 11, 159, y + 10), ("row", 0, 2), "row"), (both(grow(hole, 1.3), rect(152, y - 11, 159, y + 10)), 3, 1), (hole, 0, 0)]
    s += [(rect(152, y - 11, 160, y - 9), 3, 1), (rect(152, y + 9, 160, y + 10), 0, 0), (rect(161, y - 11, 176, y - 10), ("col", 0, 1), "col")]
    if pose == "in":
        return s
    x0, y0 = 152 + dict(look=0, sniff=1, leap=2)[pose], y - 8
    art = "\n".join(("..." + r[3:] if j < 5 else r) for j, r in enumerate(S.MOUSE.split()))       # (without its key: at this size it is a third ear)
    big = Bits(x0, y0, art, "LDP")
    s += [(Bits(x0 + i, y0 + j, art, "LDP"), 0, 0) for i, j in ((1, 0), (0, -1), (0, 1))]
    s += [(big, 3, 1), (Bits(x0, y0, art, "P"), 2, "row"), (arc(x0 + 9, y0 + 4.6, 4.6, 5.6, 60, 175), None, 0)]
    if pose in ("sniff", "leap"):
        for j, i in S.TWITCH:
            if x0 + i < 176:
                s.append((rect(x0 + i, y0 + j, x0 + i + 1, y0 + j + 1), 1, 1))
    if pose == "leap":
        for a, b in (((170, y - 9), (173, y - 6)), ((175, y - 8), (173.4, y - 5)), ((172, y + 5), (175, y + 8)), ((168, y + 6), (169, y + 9))):
            s.append((line([a, b], 0.7), 3, 1))
    return s


VANE = (186, 183.5)                                        # (a little over escapement.py's, clear of the pendulum's box)


def vane_wire():
    x, y = VANE
    return [(rect(174, y - 1, 200, y + 2), 0, 0), (rect(174, y, 200, y + 1), 2, 1), (circ(x, y, 10.8), 0, 0)]


def vane(pose):
    """The governor on its wire: two poses, half a cup's pitch apart, and a blur."""
    x, y = VANE
    s = [(circ(x, y, 10.0), 0, 0)]
    if pose == "blur":
        s += [(ring(x, y, 4.6, 9.4), C2, 0.5), (ring(x, y, 8.2, 9.4), 3, 1)]
    else:
        for k in range(4):
            a = 90 * k + dict(a=0, b=45)[pose]
            s += [(line([polar(VANE, 2, a), polar(VANE, 6, a)], 0.8), 3, 1), (arc(x, y, 5.0, 9.4, a - 24, a + 24), 3, 1), (arc(x, y, 6.2, 8.2, a + 2, a + 18), 2, 0)]
    return s + [(circ(x, y, 3.2), 0, 0), (circ(x, y, 2.3), 2, 1)]


PIV, PLEN, BOB, AMP = S.PIV, S.PLEN, S.BOB, S.AMP
VISOR = 54.5                                               # the rod is behind a plate as far as this from its pivot


def works():
    """The wheels that turn the clock's rim, and the black the pendulum swings in."""
    ring_ = S.Gear(CK, 44, 2.4, way=1)
    a = ring_.drive(20, 45)
    b = ring_.drive(16, 139)
    a2, b2 = a.drive(12, 88), None
    b2 = b.drive(20, 50)
    gs = [S.dress(g) for g in (b2, a2, a, b)]
    p = PIV

    def fan(X, Y):
        x, y = X - p[0], Y - p[1] * A
        return np.maximum(np.maximum(np.hypot(x, y + 2) - (PLEN + 15), (np.abs(np.arctan2(x, y + 30)) - 0.56) * np.hypot(x, y + 30)), 126 * A - Y)
    f = (fan, (170, 126, 282, 230))
    s = cut_away(gs, 3.0, [f])
    s = [(both(q[0], rect(128, 100, 309, 234)),) + q[1:] for q in s]
    for g in gs:
        s += wheel(g, 2, 0.5)
    q = [(x * sg, y) for sg in (-1, 1) for x, y in S.LEG[::sg]]             # between the case's legs, which the wheels beside it go behind
    s += [(both(grow(f, -1.2), poly([(p[0] + x, p[1] + y / A) for x, y in q])), 0, 0)]
    return s


def pend_case():
    """The bracket it hangs from, and the plate that hides the top of its rod: a fan of brass ribs. And the case's two legs."""
    x, y = PIV
    s = []
    for sg in (-1, 1):
        a, b = [(x + sg * q[0], y + q[1] / A) for q in S.LEG]
        b = (b[0] - (b[0] - a[0]) * 0.2, b[1] - (b[1] - a[1]) * 0.2)        # (to under the rail)
        s += [(line([a, b], 2.6), 0, 0), (line([a, b], 1.3), 1, 1)]
    fan = arc(x, y, 8.0, VISOR - 1.0, 57, 123)
    s += [(grow(fan, 1.2), 0, 0), (fan, 0, 0), (arc(x, y, VISOR - 3.2, VISOR - 1.0, 57, 123), 3, 1)]
    for a in (60, 72, 84, 96, 108, 120):
        s.append((line([polar(PIV, 12, a), polar(PIV, VISOR - 5.0, a)], 0.6), 2, 1))
    s += [(arc(x, y, r, r + 1.3, 57, 123), 2, 0.5) for r in (24.0, 38.0)]
    br = poly([(210, 145), (242, 145), (234, 151), (231, 156), (221, 156), (218, 151)], 1.0)
    s += [(grow(br, 1.3), 0, 0), (br, 1, 0.5), (edge(br, 1.0), 1, 1), (circ(x, y, 3.8), 0, 0), (circ(x, y, 2.8), 3, 1), (rect(x - 2, y - 0.5, x + 2, y + 0.5), 0, 0)]
    for q in (213.5, 238.5):
        s.append((circ(q, 147, 1.4), 3, 1))
    return s


PPOS = [-0.86, -0.6, -0.31, 0.0, 0.31, 0.6, 0.86]          # where the bob is drawn, shares of the swing (its ends clear of the owl's trapdoor)


def pendulum(k):
    a = AMP * PPOS[k]
    x, y = PIV
    at = lambda r: (x + r * math.sin(a), y + r * math.cos(a) / A)                          # noqa: E731
    c = at(PLEN)
    s = [(arc(x, y, VISOR - 0.6, PLEN + BOB + 1.0, 90 - 35, 90 + 35), 0, 0)]                 # the dark it swings in
    s += [(line([at(VISOR + 2.4), c], 2.8), 0, 0), (line([at(VISOR + 1.4), c], 1.5), 3, 1), (circ(c[0], c[1], BOB + 0.8), 0, 0), (circ(c[0], c[1], BOB - 0.6), 3, 1)]
    s += [(circ(c[0], c[1], 7.4), 0, 0), (circ(c[0], c[1], 6.2), 2, 0.5), (circ(c[0] - 2.2, c[1] - 1.8, 1.6), 3, 1)]
    return s


# ===================================================================== the display's panels
def panel1():
    p = poly([(-4, -4), (142, -4), (142, 44), (134, 60.5), (8, 69), (-4, 70)])
    s = [(grow(p, 1.2), 0, 0), (p, ("row", 0, 2), "row3"), (edge(p, 1.6), 2, 1)]
    s += [(rect(3, 3, 141, 60), 0, 0), (rect(4, 4, 140, 59), 3, 1), (rect(5, 5, 139, 58), 0, 0), (rect(6, 6, 138, 57), 2, 0.5), (rect(7, 7, 137, 57), 0, 0)]
    return s


def panel2():
    p = poly([(97, 437), (103, 428), (120, 426), (216, 426), (233, 428), (239, 437), (239, 492), (233, 497), (103, 497), (97, 492)])
    s = [(grow(p, 1.6), 0, 0), (p, 0, 0), (edge(p, 1.1), 1, 1), (grow(p, -2.6), ("far", 0, 1), "far")]
    s += [(rect(138, 426, 199, 438), 0, 0), (rect(99, 436, 237, 492), 0, 0), (rect(100, 437, 236, 491), 3, 1), (rect(101, 438, 235, 490), 0, 0), (rect(102, 438.6, 234, 489.6), 2, 0.5), (rect(103, 439, 233, 489), 0, 0)]
    s.append((Word(168, 429, "ESCAPEMENT", True, gap=3, centre=True), 3, 1))
    for x, y in ((106, 432), (230, 432)):
        s += [(circ(x, y, 2.4), 0, 0), (circ(x, y, 1.7), 1, 1)]
    return s


# ===================================================================== the middle: shafts, box, levers
def shafts():
    """The line shaft that carries the drive up; and the screw that takes it off to the music box."""
    s = []
    for a, b in (((156, 412), (156, 240)), ((156, 314), (178, 309.6))):
        s += [(line([a, b], 5.4), 0, 0), (line([a, b], 4.4), 1, 1), (line([a, b], 3.4), 0, 0)]
        n = int(math.hypot(b[0] - a[0], (b[1] - a[1]) * A) / 6)
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        for k in range(n):
            p, q = (a[0] + ux * (k + 0.2), a[1] + uy * (k + 0.2)), (a[0] + ux * (k + 0.75), a[1] + uy * (k + 0.75))
            nx, ny = -uy / 6 * 1.6 * A, ux / 6 * 1.6
            s.append((line([(p[0] - nx, p[1] - ny / A), (q[0] + nx, q[1] + ny / A)], 0.7), 2, 1))
    for x, y in ((156, 254), (156, 300), (156, 352), (156, 402)):
        s += [(rect(147, y - 3, 165, y + 3), 0, 0), (rect(148, y - 2, 164, y + 2), 1, 1), (rect(151, y - 0.6, 161, y + 0.6), 0, 0)]
    s += [(line([(127, 276), (145.4, 279.2)], 5.8), 0, 0), (line([(127, 276), (145.4, 279.2)], 2.9), 1, 1)]
    for j in range(5):
        x, y = 129.4 + 3.8 * j, 276.4 + 0.66 * j
        s.append((line([(x - 0.9, y + 3.0), (x + 0.9, y - 3.0)], 0.75), 0, 0))
    for q in ([(149, 283), (163, 283), (160, 288), (152, 288)], [(147, 273), (147, 286), (151.5, 282.5), (151.5, 276.5)],
              [(149, 316), (163, 316), (160, 321), (152, 321)], [(165, 306), (165, 319), (161, 315.5), (161, 309.5)]):
        s += solid(poly(q), 2, 1, 1.2)
    return s


def rods():
    """From the levers to the points: two steel rods and their cranks."""
    s = []
    for off in (0.0, 3.6):
        P = [(119, 337 - off), (131, 325 - off), (168.4 - off, 325 - off), (168.4 - off, 275), (173, 267 - off)]
        s.append((line(P, 2.0), 0, 0))
    for off in (0.0, 3.6):
        P = [(119, 337 - off), (131, 325 - off), (168.4 - off, 325 - off), (168.4 - off, 275), (173, 267 - off)]
        s.append((line(P, 0.75), 1, 1))
    for p in ((131.5, 323.4), (166.4, 323.4), (166.4, 276)):
        s += [(circ(p[0], p[1], 4.2), 0, 0), (circ(p[0], p[1], 3.0), 3, 1), (circ(p[0], p[1], 1.0), 0, 0)]
    return s


BO, BE1, BE2 = E.T(S.BOX[0]), (72.0, -25.2), (10.0, 56.4)
LA, LB = S.LA, S.LB


def bx(u, w):
    """A place on the music box: u along it, w down its front, both true units."""
    a, b = u / LA, w / LB
    return (BO[0] + a * BE1[0] + b * BE2[0], (BO[1] + a * BE1[1] + b * BE2[1]) / A)


def bq(u0, w0, u1, w1, r=0.0):
    return poly([bx(u0, w0), bx(u1, w0), bx(u1, w1), bx(u0, w1)], r)


def musicbox():
    """The cabinet: an outline; a lid with a sun, a star and the near lip of the mouth a ball goes in by (trap()); the works in the dark (barrel()); a front, two straps down to the floor, and the songs' lamps in it (song())."""
    up = lambda p: (p[0], p[1] - S.TALL / A)                                               # noqa: E731
    s = [(poly(S.BOX, 4.0), 0, 0), (poly(S.BOX, 2.0), 3, 1), (poly(S.BOX, -0.6), 0, 0)]
    lid = bq(2.4, 2.4, LA - 2.4, 14.6)
    s += [(lid, C2, 0.25)]
    for r, r0, c, h in ((1.7, 6.4, 0, 0), (0.8, 7.2, 3, 1)):
        for k in range(7):
            a = math.radians(180 + 30 * k)
            d = lambda q: bx(S.SUN + q * math.cos(a), 14.6 + q * math.sin(a))              # noqa: E731,B023
            s.append((both(line([d(r0), d(11.5)], r), lid), c, h))
    c = bx(S.SUN, 14.6)
    s += [(both(circ(c[0], c[1], 6.0), lid), 0, 0), (both(circ(c[0], c[1], 4.8), lid), 3, 1)]
    p = bx(LA - 9.4, 7.4)
    q = [(p[0] + (4.0 if j % 2 == 0 else 1.68) * math.sin(math.pi * j / 5 - 0.33), p[1] - (4.0 if j % 2 == 0 else 1.68) * math.cos(math.pi * j / 5 - 0.33) / A) for j in range(10)]
    s += [(poly(q, 1.2), 0, 0), (poly(q), 3, 1)]
    s += [(both(bq(S.MOUTH - 11.5, -0.4, S.MOUTH + 11.5, 9.9), lid), 0, 0), (bq(S.MOUTH - 10.3, 4.4, S.MOUTH + 10.3, 8.8), 3, 1), (bq(S.MOUTH - 8.6, 0.8, S.MOUTH + 8.6, 7.2), 0, 0)]
    s += [(bq(0, 14.6, LA, 16.0), 3, 1)]
    a, b = S.BOX[3], S.BOX[2]
    front = poly([up(a), up(b), b, a], -0.4)
    s += [(front, 0, 0), (front, ("row", 0, 2), 0.25), (line([up(a), up(b)], 1.1), 3, 1)]
    for f in S.STRAPS:
        x, y = 52 + 72 * f, 314 - 22 * f
        s += [(rect(x - 2.6, y - 16.0, x + 2.6, y + 7.0), 0, 0), (rect(x - 1.4, y - 15.6, x + 1.4, y + 6.2), 1, 1)]
    # the drum's arbor comes out by a boss; the drive goes in by a gland
    p = bx(-1.4, S.DRUM[2])
    s += [(circ(p[0], p[1], 4.4, 5.0), 0, 0), (circ(p[0], p[1], 3.2, 4.0), 3, 1)]
    return s + [(rect(120.0, 268.6, 127.0, 282.4), 0, 0), (rect(121.0, 269.6, 123.6, 281.4), 2, 1), (rect(124.6, 271.4, 126.4, 279.6), 2, 1)]


def barrel(k):
    """The works: a drum of pins over a comb of steel. Three poses are a pin's way from the back to the teeth."""
    u0, u1, bc, r, c0, c1 = 13, 62, 22.4, 5.0, 28.8, 34.0
    s = [(bq(u0 - 2, bc - r - 1.4, u1 + 2, c1 + 1.0), 0, 0)]
    s += [(bq(u0, bc - r, u1, bc + r), C2, 0.25), (bq(u0, bc - r, u1, bc - r + 1.2), 2, 1), (bq(u0, bc + r - 1.0, u1, bc + r), 2, 1)]
    s += [(bq(u0 - 1, bc - r - 1, u0 + 1.4, bc + r + 1), 3, 1), (bq(u1 - 1.4, bc - r - 1, u1 + 1, bc + r + 1), 3, 1)]
    rng = np.random.default_rng(12)
    step = (2 * r - 3.0) / 3.0 / 1.33
    for j in range(14):
        ph = (int(rng.integers(0, 3)) + k) % 3
        for n in range(3):
            w = bc - r + 2.4 + step * (ph + 3 * n)
            if w < bc + r - 1.4:
                p = bx(u0 + 3.6 + 3.0 * j, w)
                s.append((rect(p[0] - 1, p[1] - 0.9, p[0] + 1, p[1] + 0.9), 3, 1))
    s += [(line([bx(u0 + 2.2 + 2.6 * j, c0), bx(u0 + 2.2 + 2.6 * j, c1 - 1)], 0.62), 1, 1) for j in range(17)]                # the comb
    return s + [(bq(u0 + 0.8, c1 - 2.0, u1 - 0.8, c1), 1, 1)]


LEVERS, SIGNS = S.LEVERS, S.SIGNS


def frame_case():
    b = poly([(46, 346), (120, 334), (120, 347), (46, 358)], 2.0)
    s = [(grow(b, 1.4), 0, 0), (b, 0, 0), (b, C1, 0.25), (edge(b, 1.8), 3, 1)]
    return s


def lever_lamp(k, lit=False):
    """One lever's place on the frame: the enamel sign with where it sends the rail, and the plate you hit."""
    x, y = LEVERS[k]
    x0, y0 = int(x) - 7, int(round(y)) - 14
    pl = line([(x - 7, y + 1.05), (x + 7, y - 1.05)], 3.0)
    s = [(grow(pl, 1.4), 0, 0), (rect(x0 - 1, y0 - 1, x0 + 18, y0 + 12), 0, 0)]
    if lit:
        s += [(rect(x0, y0, x0 + 17, y0 + 11), 3, 1), (Bits(x0 + 3, y0 + 2, SIGNS[k]), 0, 0), (pl, 3, 1)]
    else:
        s += [(rect(x0, y0, x0 + 17, y0 + 11), 2, 1), (rect(x0 + 1, y0 + 1, x0 + 16, y0 + 10), 0, 0), (Bits(x0 + 3, y0 + 2, SIGNS[k]), 3, 1), (pl, 2, 1), (grow(pl, -1.2), None, 0)]
    return s


def lever_arm(k, over):
    """A lever: upright, or thrown over because the rail is set by it. Where either may be is a slot of shade."""
    x, y = LEVERS[k]
    fx, fy = x + 0.5, y - 20.5
    t = [(fx + 11.6 * math.cos(a), fy + 11.6 * math.sin(a) / A) for a in (math.radians(-90), math.radians(-30))]
    s = [q for p in t for q in ((line([(fx, fy), p], 2.4), 0, 0), (circ(p[0], p[1], 4.4), 0, 0))]
    p, c = t[bool(over)], 3 if over else 1
    s += [(line([(fx, fy), p], 1.2), c, 1), (circ(p[0], p[1], 3.4), c, 1)]
    return s if over else s + [(circ(p[0], p[1], 1.8), 0, 0)]


def lever_stubs():
    return [(rect(x - 1.5, y - 20.6, x + 2.5, y - 13), 0, 0) for x, y in LEVERS] + [(rect(x - 0.5, y - 20, x + 1.5, y - 13), 1, 1) for x, y in LEVERS]


def lens(x, y, r, lit, art=None, c=1):
    """A lamp let into the floor. Dark: a ring, and its picture in the ring's colour. Lit: the picture black on light."""
    s = [(circ(x, y, r + 1.4), 0, 0), (circ(x, y, r), 3 if lit else c, 1)]
    if not lit:
        s.append((circ(x, y, r - 1.1), 0, 0))
    if art:
        s.append((art, 0 if lit else c, 0 if lit else 1))
    return s


NOTE = "...######.. ...######.. ...#....#.. ...#....#.. .###..###.. .###..###.."
SONG = ("..###.. .#.#.#. #..#..# #..##.# #.....# .#...#. ..###..", "#..#..# #..#..# ##.#.## ####### ####### .......  #######", "....### ..##### .###.## ###.### ##.###. #####.. #......")
SONGAT = [(x + 0.5, y) for x, y in S.SONGS]                # in the box's front


def song(k, lit=False):
    x, y = SONGAT[k]
    a = Bits(int(math.floor(x - 3.5 + 0.5)), int(round(y - 3.4)), SONG[k])
    return lens(a.x + 3.5, a.y + 3.5, 7.4, lit, a, (2, 2, 1)[k])


WISH = (((150, 118), -18), ((140, 266), 180), ((139, 344), 176))


def wish(k, lit=False):
    """What the owl wants: an eye, and a point toward it."""
    (x, y), ang = WISH[k]
    a = math.radians(ang)
    at = lambda u, v: (x + u * math.cos(a) - v * math.sin(a), y + (u * math.sin(a) + v * math.cos(a)) / A)                                # noqa: E731
    tip = [at(3.0, -7.2), at(16.0, 0), at(3.0, 7.2)]
    s = []
    for g, c, h in ((1.4, 0, 0), (0.0, 3 if lit else 2, 1)) + (() if lit else ((-1.2, 0, 0),)):
        s += [(circ(x, y, 8.0 + g), c, h), (poly(tip, g), c, h)]
    s += [(circ(x, y, 5.4), 0, 0), (circ(x, y, 4.2), 3 if lit else 2, 1), (circ(x, y, 2.6), 0, 0), (rect(x - 1, y - 1, x, y), 3, 1)]
    return s


# ===================================================================== the owl
def ow(x, y):
    """The owl's own numbers (escapement.py's owl) to the table's."""
    return (x + S.OWLX, y - S.OWLUP)


EYES = [ow(*p) for p in S.EYES]


def owl_body():
    n = lambda *q: [ow(*p) for p in q]                                                     # noqa: E731
    s = [(poly([(320, 208), (312, 236), (286, 250), (284, 276), (288, 322), (312, 340), (320, 340)], 1.0), 0, 0)]
    c = ow(303, 322)
    body = circ(c[0], c[1], 20.5, 34.0)
    s += [(both(body, rect(280, 260, 320, 332)), 0, 0)]

    def scales(X, Y):                                      # small plates, rows over rows
        j = np.floor(Y / A / 4)
        return (np.mod(Y / A, 4) < 1.1) & (np.mod(X + 3 * np.mod(j, 2), 6) < 4) | (np.mod(Y / A, 4) < 2.1) & (np.mod(X + 3 * np.mod(j, 2) + 2, 6) < 1.1)
    s += [(both(where((285, 266, 320, 330), scales), body), 2, 1)]
    # wings: long feathers, folded
    for p, q, w, v in ((ow(289.5, 294), ow(288.8, 349), 4.0, 3), (ow(294.8, 300), ow(296.4, 354), 3.0, 2), (ow(314.5, 296), ow(314, 352), 4.0, 2)):
        f = taper(p, q, w, 1.6)
        s += [(grow(f, 1.2), 0, 0), (f, v, 0.5 if v == 2 else 1), (line([p, q], 0.5), 0, 0)]
    # the window in her breast
    x, y = ow(303, 321)
    s += [(circ(x, y, 11.2), 0, 0), (ring(x, y, 7.8, 10.0), 3, 1)]
    for k in range(6):
        s.append((line([polar((x, y), 2.4, 60 * k), polar((x, y), 6.6, 60 * k)], 0.9), 2, 1))
    s += [(circ(x, y, 2.8), 3, 1), (circ(x, y, 1.0), 0, 0)]
    # her perch, her feet, the leg that goes down to the claw
    s += [(rect(290, ow(0, 347)[1], 320, ow(0, 351)[1]), 0, 0), (rect(291, ow(0, 348)[1], 320, ow(0, 350)[1]), 1, 1)]
    for fx in (300, 312):
        for dx in (-3, 0, 3):
            s += [(line([(fx + dx * 0.4, 323), (fx + dx, 332)], 1.9), 0, 0)]
        for dx in (-3, 0, 3):
            s += [(line([(fx + dx * 0.4, 323), (fx + dx, 332)], 0.9), 3, 1)]
    for a, b in ((ow(313.4, 354), ow(313.6, 374)), (ow(313.6, 374), ow(299, 393))):
        s += [(line([a, b], 3.4), 0, 0), (line([a, b], 2.2), 3, 1)]
    for yy in (359, 364, 369):
        p = ow(313.4, yy)
        s += [(rect(p[0] - 3, p[1] - 0.8, p[0] + 3, p[1] + 0.8), 0, 0)]
    return s


def owl_head():
    """Over the table: the ball knocks on her brass crown."""
    cx, cy = ow(S.OX, S.OY)
    s = []
    for b, t, w in ((ow(285, 274), ow(269, 262), 4.6), (ow(309, 268), ow(319, 243), 4.6)):       # the tufts
        f = taper(b, t, w, 0.8)
        s += [(grow(f, 1.4), 0, 0), (f, 2, 1), (line([b, t], 0.5), 0, 0)]
    head = circ(cx, cy + 0.5, 25.4, 20.5)
    crown = poly([(286, 250), (312, 236), (320, 232), (320, 246), (306, 246), (290, 256)])
    s += [(grow(head, 1.4), 0, 0), (head, 0, 0), (poly([(288, 252), (312, 239), (320, 239), (320, 262), (288, 262)]), 0, 0)]

    def rays(X, Y):                                        # feathers round each eye
        out = np.zeros(X.shape, bool)
        for k, (x, y) in enumerate(EYES):
            q, t = np.hypot(X - x, Y - y * A), np.arctan2(Y - y * A, X - x)
            me = (X < cx) if k == 0 else (X >= cx)
            out |= me & (q > 11.2) & (q < 15.6) & (np.abs(np.mod(t * 22 / TAU, 1) - 0.5) < 0.27)
        return out
    s += [(both(where((266, 244, 320, 280), rays), grow(head, -0.5)), 2, 1)]
    s += [(grow(crown, 1.4), 0, 0), (crown, 3, 1), (line([(289, 252.4), (313, 239.6), (320, 236)], 0.7), 0, 0)]
    x, y = 302.0, 245.6
    s += [(circ(x, y, 5.4), 0, 0), (circ(x, y, 3.9), 2, 1), (circ(x - 0.8, y - 0.8, 1.3), 3, 0)]
    for x, y in EYES:
        s += [(circ(x, y, 11.4), 0, 0), (ring(x, y, 8.8, 10.6), 3, 1)]
    return s


def beak():
    cx = ow(S.OX, 0)[0]
    q = [(cx, 257), (cx + 3.4, 262.5), (cx + 2.4, 268), (cx, 274), (cx - 2.4, 268), (cx - 3.4, 262.5)]
    s = [(poly(q, 2.0), 0, 0), (poly(q, 0.4), 3, 1), (poly([(cx + 0.3, 259), (cx + 3.4, 262.5), (cx + 2.4, 268), (cx + 0.3, 273)]), 1, 0.5)]
    for sg, x1, y1 in ((-1, 278.5, 248.6), (1, 319.0, 247.0)):                            # brows, from the beak up
        f = taper((cx + sg * 2.0, 256.4), (x1, y1), 2.4, 0.8)
        s += [(grow(f, 1.3), 0, 0), (f, 3, 1)]
    return s


GAZE = dict(you=(0.0, 0.3), half=(0.0, 0.8), up=(-1.0, -4.0), across=(-4.4, 0.6), down=(-3.2, 3.8))


def owl(pose):
    s = []
    for x, y in EYES:
        s.append((circ(x, y, 8.8), 0, 0))
        if pose == "shut":
            s += [(circ(x, y, 8.0), C2, 0.25), (both(circ(x, y, 8.0), rect(x - 9, y + 0.2, x + 9, y + 1.6)), 0, 0), (line([(x - 7, y + 0.8), (x, y + 2.2), (x + 7, y + 0.8)], 0.8), 3, 1)]
            continue
        g = GAZE[pose]
        s += [(circ(x, y, 8.0), 3, 1), (both(circ(x + g[0], y + g[1] / A, 4.4), circ(x, y, 8.4)), 0, 0)]
        s += [(circ(x + g[0] - 1.5, y + (g[1] - 1.6) / A, 1.1), 3, 1)]
        if pose == "half":
            s += [(both(circ(x, y, 8.8), rect(x - 9, y - 9, x + 9, y - 0.4)), 0, 0), (both(circ(x, y, 8.0), rect(x - 9, y - 9, x + 9, y - 1.4)), C2, 0.25), (both(circ(x, y, 8.8), rect(x - 9, y - 1.6, x + 9, y - 0.4)), 3, 1)]
    return s + beak()


# ===================================================================== points, trapdoors
SIGNAL = (213, 254)


def signal_post():
    x, y = SIGNAL
    return [(line([(189, 252), (205, 254)], 1.8), 0, 0), (line([(189, 252), (205, 254)], 0.8), 1, 1), (circ(x, y, 11.4), 0, 0), (ring(x, y, 8.4, 10.2), 1, 1), (circ(x, y, 8.2), 0, 0)]


def points(way):
    """way 0 left, 1 right. The blade that is closed is a whole wire; the other lies open, a broken one."""
    s = [(line(b, 2.4), 0, 0) for b in BLADES]
    s += [(line(b, 0.8), 2, 1) for b in [BLADES[1 - way][k:k + 3] for k in range(1, len(BLADES[1 - way]) - 3, 6)]]
    s += [(line(BLADES[way], 2.2), 0, 0), (line(BLADES[way], 1.25), 3, 1)]
    x, y = SIGNAL
    g = -1 if way == 0 else 1
    s += [(circ(x, y, 8.0), 0, 0), (rect(min(x - g * 6, x + g), y - 1.3, max(x - g * 6, x + g), y + 1.3), 3, 1), (poly([(x + 6.4 * g, y), (x - 0.4 * g, y - 4.4), (x - 0.4 * g, y + 4.4)]), 3, 1)]
    return s


TRAPS = {}
for _n, _r in (("trapbox", "left"), ("trapclaw", "right")):
    _q = next(r for r in L["rails"] if r["id"] == _r)["traps"][0]
    _d = min(RD[_r], key=lambda p: math.hypot(p[0] - _q["x"], p[1] - _q["y"] * A))
    TRAPS[_n] = (_d[0], _d[1], _d[3] if _d[3] > 0 else -_d[3], _d[4] if _d[3] > 0 else -_d[4])


def trap(name, open_):
    x, y, ux, uy = TRAPS[name]
    at = lambda s, w: (x + s * ux - w * uy, (y + s * uy + w * ux) / A)                      # noqa: E731
    q = lambda s0, w0, s1, w1, r=0.0: poly([at(s0, w0), at(s1, w0), at(s1, w1), at(s0, w1)], r)                                          # noqa: E731
    s = [(q(-10.0, -5.6, 10.0, 5.6), 0, 0)]
    if open_:                                              # a hole; its two leaves hang from either end
        s += [(q(-8.6, -4.6, -6.4, 4.6), 3, 1), (q(6.4, -4.6, 8.6, 4.6), 3, 1)]
    else:
        s += [(q(-8.6, -4.6, 8.6, 4.6), 3, 1), (q(-0.7, -5.0, 0.7, 5.0), 0, 0), (q(-5.8, -5, -4.8, 5), 0, 0), (q(4.8, -5, 5.8, 5), 0, 0)]
    if open_:                                              # down it goes
        s += [(line([(x - 4.4, y / A - 2.6), (x, y / A + 1.6), (x + 4.4, y / A - 2.6)], 1.1), 3, 1)]
    if name == "trapbox":                                  # and the mouth in the box's lid opens and shuts with it
        s += [(bq(S.MOUTH - 8.6, 0.8, S.MOUTH + 8.6, 7.2), 0, 0)] + ([] if open_ else [(bq(S.MOUTH - 8.6, 1.9, S.MOUTH + 8.6, 5.6), 3, 1)])
    if name == "trapclaw":                                 # where the ball goes: an arrow in the floor below
        fx, fy = S.FALL[0], S.FALL[1] + 1
        ar = [(fx - 2.4, fy - 6), (fx + 2.4, fy - 6), (fx + 2.4, fy), (fx + 7, fy), (fx, fy + 8), (fx - 7, fy), (fx - 2.4, fy)]
        s += [(poly(ar, 1.4), 0, 0), (poly(ar), 3 if open_ else 2, 1)] + ([] if open_ else [(poly(ar, -1.1), 0, 0)])
    return s


# ===================================================================== the ramp, the siding's mouth, her paper
def chevron(x, y, ang, w=8.0, th=1.4, rise=0.7):
    a = math.radians(ang)
    at = lambda u, v: (x + u * math.cos(a) - v * math.sin(a), y + (u * math.sin(a) + v * math.cos(a)) / A)                                # noqa: E731
    return line([at(-w * rise, -w), at(0, 0), at(-w * rise, w)], th)


def ramp():
    p = poly([(173, 350), (209, 350), (212, 378), (222, 399), (191, 403), (160, 399), (170, 378)])
    s = [(p, 0, 0), (p, ("row", 0, 2), 0.25), (both(p, rect(150, 396, 230, 404)), 0, 0), (line([(162, 398.6), (191, 402.4), (220, 398.6)], 0.9), 2, 1)]
    for y in (381, 392):
        q = chevron(191, y, -90, 9.0, 1.6)
        s += [(grow(q, 1.6), 0, 0), (q, 1, 1)]
    return s


def junction_bed():
    """What lies on the floor where the two roads become one: the siding's mouth, and the way there from the claw."""
    q = px(S.BELL)
    s = [(poly(q, 2.0), 0, 0), (poly(q, 1.0), ("row", 0, 2), 0.25), (line(q[1:-1], 0.9), 3, 1)]
    u = S.MOUTHWAY
    for a in (20.0, 31.0, 42.0):
        c = chevron(206 + a * u[0], 316 + a * u[1] / A, math.degrees(math.atan2(-u[1], -u[0])), 7.0, 1.3)
        s += [(grow(c, 1.3), 0, 0), (c, 1, 1)]
    return s


def lane_arrows():
    """Up between the bells and round over the clock."""
    s = []
    P = [(86, 167), (103, 147), (118, 127), (130, 105), (142, 84), (159, 64), (184, 50)]
    for a, b in zip(P, P[1:]):
        c = chevron(a[0], a[1], math.degrees(math.atan2((b[1] - a[1]) * A, b[0] - a[0])), 6.6, 1.2)
        s += [(grow(c, 1.2), 0, 0), (c, 1, 1)]
    return s


def way_in():
    """The way to the hole under the rail: on the floor, half under the rail as the ball goes. Laid on the rail's own black, under
    its sleepers and wires, each between two of them. On the CGA they are escapement.py's arrows, in a colour of their own; on the
    Hercules, where rail and arrows are the one white, they are three, and solid."""
    s = []
    for k, y in enumerate(S.WAY_IN):
        x = 21.5 + 0.0125 * max(0.0, 268.0 - y) ** 2
        s.append((line([(x - 6.4, y + 4.4), (x, y + 0.8), (x + 10.4, y + 6.6)], 0.9), 1, None))
        if k % 2 == 0:
            p = poly([(x + 10.6, y - 2.8), (x + 18.8, y + 5.4), (x + 2.4, y + 5.4)])
            s += [(grow(p, 1.6), None, 0), (p, None, 1)]
    return s


def drawing():
    """Her drawing, left on the floor: the owl in outline."""
    o, u = (228, 357), (0.985, -0.17)
    at = lambda a, b: (o[0] + a * u[0] - b * u[1], o[1] + (a * u[1] + b * u[0]) / A)        # noqa: E731
    P = [at(0, 0), at(54, 0), at(54, 42), at(46, 50), at(0, 50)]
    s = [(poly(P, 1.2), 0, 0), (edge(poly(P), 1.0), 1, 1), (poly([at(54, 42), at(46, 42), at(46, 50)]), 1, 1)]
    ln = []
    for e in (-6.6, 6.6):
        c = at(25 + e, 17)
        ln += [ring(c[0], c[1], 4.9, 6.0), circ(c[0], c[1], 1.8)]
    c = at(25, 37)
    ln += [both(arc(c[0], c[1], 9.6, 10.6, -40, 220), rect(0, c[1] - 7, 320, c[1] + 10)), ring(c[0], c[1], 3.4, 4.4), line([at(23, 22), at(25, 27), at(27, 22)], 0.6),
           line([at(13, 13), at(10, 4), at(19, 9)], 0.6), line([at(37, 13), at(40, 4), at(31, 9)], 0.6), line([at(46, 7), at(46, 40)], 0.45), line([at(44, 7), at(48, 7)], 0.45), line([at(44, 40), at(48, 40)], 0.45)]
    s += [(q, 1, 1) for q in ln]
    for a, b in ((3.5, 3.5), (50, 3.5), (3.5, 46)):
        p = at(a, b)
        s.append((circ(p[0], p[1], 1.5), 3, 1))
    return s


# ===================================================================== the wheels under the middle, the gear floor
GREAT = S.wheel((86, 392), 32, 2.6, "brass", way=1)
P1 = S.dress(GREAT.drive(16, 8))
OWLW = S.wheel((254, 284), 32, 2.6, "brass", way=-1)
OWL2 = S.dress(OWLW.drive(16, 57))


def big_wheel(g, pose=0, c=2):
    """A great wheel. Only its arms ever turn: a tooth on, its teeth look as they did."""
    x, y = g.c
    r1 = g.root - g.rim
    s = [(circ(x, y, g.tip + 1.0), 0, 0), (gear(S.Gear(g.c, g.N, g.m, way=g.way, off=g.off)), ("chk", 0, c), 0.5), (ring(x, y, g.root - 1.5, g.root - 0.3), c, 1), (circ(x, y, r1 + 1.4), c, 1)]
    return s + arms(g, pose, c)


def arms(g, pose, c=2):
    x, y = g.c
    r1 = g.root - g.rim
    s = [(circ(x, y, r1), 0, 0)]
    n = g.spokes
    for k in range(n):
        a = math.degrees(g.off) + 360.0 / n * (k + g.way * pose / 3.0)
        s += [(both(line([polar(g.c, g.hub - 1, a), polar(g.c, r1 + 1, a)], 1.15), circ(x, y, r1)), c, 0.5), (both(line([polar(g.c, g.hub - 1, a), polar(g.c, r1 + 1, a)], 0.6), circ(x, y, r1)), None, 1)]
    return s + [(circ(x, y, g.hub + 1.2), 0, 0), (circ(x, y, g.hub), c, 1), (circ(x, y, g.hub - 1.4), 0, 0), (circ(x, y, g.hub - 3.0), ("chk", 0, c), 0.5), (circ(x, y, 2.2), 3, 1)]


OPEN = poly(S.OPEN, 2.0)


def gear_floor(buf, card):
    X, Y = card.grid((0, 0, card.w, card.h))
    f = np.minimum(OPEN[0](X, Y), np.hypot(X - GREAT.c[0], Y - GREAT.c[1] * A) - GREAT.tip - 4)
    lay_floor(buf, card, f < 0)
    lip = (f >= 0) & (f < 1.2) & (Y < 470 * A)
    buf[(f >= 1.2) & (f < 2.4)] = 0
    buf[lip] = 1


FLING = [S.Gear((92, 524), 12, 17 / 6.95, "brass", spokes=4, way=1, rim=3.2, hub=5.4), S.Gear((246, 500), 10, 15 / 5.95, "brass", spokes=5, way=-1, rim=3.0, hub=4.8)]


def fling(n, pose=0):
    """The two wheels that throw the ball: solid brass, brighter than all that lies under them."""
    g = FLING[n]
    x, y = g.c
    t = pose * (0.75 if n == 0 else 0.5)
    r1 = g.root - g.rim
    s = [(circ(x, y, g.tip + 1.6), 0, 0), (gear(S.Gear(g.c, g.N, g.m, way=g.way, off=g.off), t), 3, 1), (circ(x, y, r1), 0, 0)]
    for k in range(g.spokes):
        a = math.degrees(g.off) + 360.0 / g.spokes * k + g.way * t * 360.0 / g.N
        s.append((line([polar(g.c, 2, a), polar(g.c, r1 + 1, a)], 1.3), 3, 1))
    return s + [(circ(x, y, g.hub), 3, 1), (circ(x, y, 2.4), 2, 0)]


# ===================================================================== the foot
def wedge():
    p = poly([(4, 434), (8, 436), (24, 449), (8, 462), (4, 464)])
    return [(grow(p, 1.0), 0, 0), (p, C1, 0.25), (circ(13.5, 449, 5.2), 0, 0), (circ(13.5, 449, 4.0), 3, 1), (rect(10.5, 448.5, 16.5, 449.5), 0, 0)]


LOCK = "..###.. .#...#. .#...#. ####### ###.### ###.### #######"
GATE = S.GATE


def latch(shut):
    """The gate over the left drop, and its lamp."""
    x, y = 25, 474
    s = [(circ(x, y, 9.4), 0, 0), (line(GATE, 4.4), 0, 0), (line([(13, 480), (13, 505)], 3.0), 0, 0)]
    a = Bits(22, 470, LOCK)
    s += lens(25.5, 473.6, 8.0, shut, a, 1)
    if shut:
        s += [(line(GATE, 3.4), 0, 0), (line(GATE, 2.3), 3, 1)]
        for k in (0.2, 0.5, 0.8):
            p = (GATE[0][0] + 26 * k, GATE[0][1] + 17 * k)
            s.append((line([(p[0] - 1.4, p[1] + 2.0), (p[0] + 1.4, p[1] - 2.0)], 0.7), 0, 0))
    else:
        s += [(line([(13, 480), (13, 505)], 1.5), 1, 1), (circ(13, 480, 2.4), 3, 1)]
    return s


JOBS, PICTURES = S.JOBS, S.PICTURES


def cartouche():
    pts = [(120, 533.5), (140, 526.5), (160, 524), (180, 526.5), (200, 533.5), (186, 555), (160, 562), (134, 555)]
    s = [(line(JOBS, 13.0), 0, 0), (line([(134, 555), (160, 562), (186, 555)], 13.0), 0, 0), (poly(pts), 0, 0)]
    s += [(line([(127, 545), (131, 549)], 0.7), 2, 1), (line([(193, 545), (189, 549)], 0.7), 2, 1), (line([(143, 560), (150, 562)], 0.7), 2, 1), (line([(177, 560), (170, 562)], 0.7), 2, 1)]
    s += [(rect(122, 504, 198, 517), 0, 0), (rect(123, 505, 197, 516), 2, 1), (rect(124, 506, 196, 515), 0, 0), (Word(160, 508, "THE NIGHT'S WORK", centre=True), 3, 1)]
    return s


def job(k, lit=False):
    """A job of the night: dark, lit, or "half": begun and not done, the bulb full to its middle."""
    x, y = JOBS[k]
    rows = PICTURES[k].split()
    a = Bits(int(round(x - len(rows[0]) / 2.0)), int(round(y - len(rows) / 2.0)), PICTURES[k])
    if lit != "half":
        return lens(x, y, 8.0, lit, a, (1, 2, 1, 2, 2)[k])
    dry, wet = lens(x, y, 8.0, False, a, (1, 2, 1, 2, 2)[k]), lens(x, y, 8.0, True, a)
    top = a.y + WET
    low = rect(x - 10, top, x + 10, y + 10)                # (the picture's own dry rows are blank, so that it stays where it is)
    dip = Bits(a.x, a.y, "\n".join("." * len(r) if j < WET else r for j, r in enumerate(rows)))
    dry = [(q, c, "chk" if isinstance(q, Bits) else h) for q, c, h in dry]                 # (on the Hercules a dark lamp's sign is as white as the light: dimmed)
    return dry + [(dip if isinstance(q, Bits) else both(q, low), c, h) for q, c, h in wet]


WET = 5                                                    # a begun job's bulb is full to here: the first row of its picture that is in the light


BACKS = ((134, 555), (160, 562), (186, 555))


def back(k, lit=False):
    """A turn back you hold: an arrow the wrong way round."""
    x, y = BACKS[k]
    return lens(x, y, 8.6, lit, Bits(x - 5, int(round(y - 4)), "...#..... ..##..... .#######. ..##...## ...#....# ........# .......## ..#####.."), 1)


WIN = S.WINDOWS


def indicator():
    """Where the rail goes: display 2's casting carried on round three windows."""
    p = poly([(240, 429), (247, 435), (258, 441), (296, 441), (296, 469), (258, 469), (250, 474), (243, 481), (240, 484)])
    lob = [circ(x, y, 12.8) for x, y in WIN]
    s = []
    for g, c, h in ((1.4, 0, 0), (0.0, 1, 1), (-1.1, 0, 0)):
        s += [(grow(q, g), c, h) for q in [p] + lob]
    for x0 in (272.4, 276.4):
        s += [(rect(x0 - 1.8, 410, x0 + 1.8, 436), 0, 0)]
    for x0 in (272.4, 276.4):
        s += [(rect(x0 - 0.7, 410, x0 + 0.7, 436), 1, 1)]
    s += [(rect(268, 409, 281, 413.5), 0, 0), (rect(269, 410, 280, 412.6), 1, 1), (rect(269, 424, 280, 428), 0, 0), (rect(270, 425, 279, 427), 3, 1)]
    s += [(rect(264, 432, 286, 442), 0, 0), (rect(265, 433, 285, 441), 3, 1), (Word(267, 435, "RAIL"), 0, 0)]
    for (x, y) in WIN:
        s += [(circ(x, y, 11.2), 0, 0), (ring(x, y, 9.2, 10.4), 2, 1)]
    q = (248, 480.5)
    s += [(circ(q[0], q[1], 7.4), 0, 0), (ring(q[0], q[1], 5.0, 6.2), 3, 1), (circ(q[0], q[1], 2.0), 3, 1)]
    return s


def dest(k, lit=False):
    x, y = WIN[k]
    a = Bits(int(math.floor(x - 7)), int(round(y - 5.5)), S.ROUTES[k])
    s = [(circ(x, y, 9.2), 0, 0)]
    if lit:
        return s + [(circ(x, y, 8.6), 3, 1), (a, 0, 0)]
    return s + [(a, 2, 1)]


KEYS = [w for w in L["walls"] if w["id"] == "key"]


def key(n):
    """A winding key in the wall: its bow over the stone, its boss where the ball hits."""
    w = KEYS[n]
    x, y = w["a"][0], (w["a"][1] + w["b"][1]) / 2
    o = -1 if x < 160 else 1
    e = x + o * 6.0
    s = [(circ(e, y - 3.8, 5.0), 0, 0), (circ(e, y + 3.8, 5.0), 0, 0), (ring(e, y - 3.8, 1.9, 3.9), 3, 1), (ring(e, y + 3.8, 1.9, 3.9), 3, 1)]
    b = line([w["a"], w["b"]], 4.0)
    return s + [(grow(b, 1.2), 0, 0), (b, 3, 1), (circ(x, y - 2.2, 2.3), 0, 0), (rect(x - 0.9, y - 1.6, x + 0.9, y + 4), 0, 0)]


def key_left(n, lit=False):
    """The lamp that says a key wants winding: on the left it stands across the rail from it."""
    y = 358 + 20 * n
    q = [(28.6, y), (38.0, y - 4.4), (38.0, y + 4.4)]
    s = [(rect(28, y - 7, 40, y + 7), 0, 0), (poly(q, 0.6), 3 if lit else 2, 1)]
    return s + ([] if lit else [(poly(q, -0.8), 0, 0)])


def key_right(n, lit=False):
    """...and on the right beside it (a line or two low: the claw's box ends over the first)."""
    y = 401 + 16 * n
    q = [(303.4, y), (295.0, y - 4.0), (295.0, y + 4.0)]
    s = [(rect(292, y - 4, 304, y + 5), 0, 0), (poly(q, 0.6), 3 if lit else 2, 1)]
    return s + ([] if lit else [(poly(q, -0.8), 0, 0)])


def drain():
    """A well with a brass kerb and no bottom."""
    d = both(circ(160, 648, 58, 40), rect(90, 600, 232, 641))
    s = [(grow(d, 4.0), 0, 0), (grow(d, 2.4), 3, 1), (d, 0, 0)]
    for k, (r, n) in enumerate(((52, 18), (46, 16), (39, 14))):
        q = both(circ(160, 648, r, r * 40 / 58.0), rect(90, 600, 232, 641))
        s.append((edge(q, 0.8), 1, "col" if k else 0.5))
    for x in (154.5, 165.5):
        s.append((line([(x, 616.5), (160 + (x - 160) * 0.8, 641)], 0.8), 2, 1))
    for y in range(620, 640, 5):
        s.append((rect(155, y, 165, y + 1), 2, 1))
    return s


def screw_thread(X, Y):
    return np.mod((Y + 1.5 * (X - 304.6)) / 6.0, 1) < 0.36


def apron():
    """The launching side: iron under the long guide, a lead screw in its slot, the maker's lantern, spare wheels."""
    p = poly([(312, 440), (308, 478), (294, 516), (262, 556), (207, 590.6), (200, 600), (206, 641), (330, 641), (330, 440)])
    s = [(grow(p, 1.0), 0, 0), (p, 0, 0), (p, ("far", 0, 1), "far")]
    slot = both(rect(296, 486, 313, 641), grow(p, -2.0))
    s += [(grow(slot, 1.4), 1, 1), (slot, 0, 0)]
    sc = both(rect(301.6, 487, 307.6, 607), grow(p, -4.0))
    s += [(sc, 2, 0.25), (both(sc, where((301, 486, 308, 608), screw_thread)), 3, 1)]
    # the lantern
    x, y = 262, 612
    s += [(circ(x, y, 17), 0, 0), (ring(x, y - 14.4, 3.8, 5.4), 1, 1), (rect(x - 10, y - 13, x + 10, y + 16), 0, 0)]
    s += [(poly([(x - 9, y - 8), (x - 3.5, y - 13.5), (x + 3.5, y - 13.5), (x + 9, y - 8)]), 3, 1), (rect(x - 9, y + 9, x + 9, y + 13), 3, 1), (rect(x - 8, y - 8, x + 8, y + 9), 2, 0.25)]
    s += [(rect(x - 6.6, y - 7, x + 6.6, y + 8), C3, 0.25), (circ(x, y + 1.6, 4.2, 7.6), 0, 0), (circ(x, y + 1.6, 3.2, 6.6), 3, 1)]
    for (px, py), n, m, a0, c in (((226, 612), 10, 1.75, 0.2, 2), ((242, 600), 12, 1.75, 0.5, 3)):
        g = S.Gear((px, py), n, m, off=a0)
        s += [(circ(px, py, g.tip + 1.2), 0, 0), (gear(g), c, 1), (circ(px, py, 3.0), 0, 0), (circ(px, py, 1.3), c, 1)]
    for a, b in (((285, 562), (277, 592)), ((285, 562), (292, 592))):
        s += [(line([a, b], 2.4), 0, 0), (line([a, b], 1.1), 3, 1)]
    s += [(circ(285, 562, 5.0), 0, 0), (circ(285, 562, 3.8), 3, 1), (circ(285, 562, 1.4), 0, 0)]
    s += [(rect(221, 624, 253, 637), 0, 0), (rect(222, 625, 252, 636), 3, 1), (Word(226, 628, "OS8088"), 0, 0)]
    s += [(both(circ(284, 633, 6.4), rect(270, 620, 296, 636)), 2, 1), (both(circ(284, 633.4, 4.8), rect(270, 620, 296, 636)), 0, 0), (line([(283, 634), (279, 635), (275, 632.6), (271, 630), (268, 632)], 0.7), 3, 1)]
    return s


PULL = dict(cga=(0, 2, 3, 4, 5, 6, 7, S.JUMP), herc=S.PULL + (S.JUMP,))      # (the CGA's view of a ball that waits ends at line 618: seven down is its last)


def plunger(k, card="herc"):
    """The cup the ball waits in. k: 0 at rest, to 6 wound; 7 let go, past its rest: the spring is what shortens."""
    dy = PULL[card][k]
    y = 607.5 + dy
    s = [(rect(296, 603, 313, 634), 0, 0)]
    if dy > 0:                                        # the lead screw comes down with it, as far from the cup as it was
        sc = rect(301.6, 603, 307.6, y - 4.5)
        s += [(sc, 2, 0.25), (both(sc, where((301, 600, 308, 625), screw_thread)), 3, 1)]
    y0, y1 = y + 4.4, 633.0
    if y1 - y0 < 13:                                       # near shut: a line lit and a line dark, up from the foot
        s += [(rect(299, 631.0 - 2 * j, 310.6, 632.0 - 2 * j), 1, 1) for j in range(int((y1 - y0 - 1) / 2))]
    n = 5 if y1 - y0 > 13 else 0
    for j in range(n):
        a, b = y0 + (y1 - y0) * j / n, y0 + (y1 - y0) * (j + 0.8) / n
        s.append((line([(299.6, a), (309.6, b)], 0.95 if y1 - y0 > 16 else 0.8), 1, 1))
    return s + [(rect(296.2, y - 1, 312.8, y + 4.6), 0, 0), (rect(297, y, 312, y + 3.6), 3, 1), (rect(296, 633.4, 313, 641), 1, 0.5), (rect(296, 633.4, 313, 634.6), 1, 1)]


CATCH, DIAL = S.CATCH, S.DIAL


def catch_case():
    """The machine that brings a lost ball back: a well, a rack, a wheel, a watch, a plate with its name."""
    p = poly([(4, 652), (4, 555), (34, 553.5), (40, 558.5), (82, 580), (86, 588), (85, 603), (81, 612), (85, 621), (85, 652)], 1.0)
    p = both(p, rect(10, 540, 100, 641))
    s = [(grow(p, 1.4), 0, 0), (p, 1, 1), (grow(p, -1.1), 0, 0), (grow(p, -3.4), ("far", 0, 1), "far")]
    s += [(rect(10, 557, 35, 641), 0, 0), (rect(33.6, 558, 35.0, 641), 3, 1), (arc(22, 566, 12.4, 14.0, -180, 0), 3, 1)]
    for y in range(560, 640, 4):                           # the rack
        s.append((rect(35, y, 38, y + 2), 3, 1))
    for k, y in enumerate(range(566, 594, 7)):             # courses of stone, going down into the dark
        s += [(rect(11, y, 33, y + 0.8), 1, "col")]
        for x in ((17, 28) if k % 2 else (22,)):
            s.append((rect(x, y, x + 1, y + 7), 1, "row"))
    c = DIAL
    g = S.Gear(c, 24, 1.62, off=0.0)
    s += [(circ(c[0], c[1], 22.6), 0, 0), (gear(g), 2, 0.5), (edge(gear(g), 0.8), None, 1)]
    pin = polar(c, 28.6, 120)
    g2 = S.Gear(pin, 10, 1.7, off=0.2)
    s += [(circ(pin[0], pin[1], 10.2), 0, 0), (gear(g2), 2, 1), (circ(pin[0], pin[1], 2.2), 0, 0)]
    s += [(rect(c[0] - 4.6, c[1] - 18, c[0] + 4.6, c[1] - 13), 0, 0), (ring(c[0], c[1] - 20, 3.0, 4.8), 3, 1), (rect(c[0] - 3.4, c[1] - 17, c[0] + 3.4, c[1] - 13), 3, 1)]
    s += [(circ(c[0], c[1], 17.4), 0, 0), (circ(c[0], c[1], 16.4), 3, 1), (circ(c[0], c[1], 13.4), 0, 0)]
    s += [(rect(49, 619, 83, 634), 0, 0), (rect(50, 620, 82, 633), 3, 1), (Word(54, 623, "BACK", True), 0, 0)]
    return s


WATCH = ("dead", "up", "left", "down", "right")


def watch(pose):
    """Its hand goes round the wrong way: up, left, down, right. dead: nothing is held for you."""
    x, y = DIAL
    s = [(circ(x, y, 13.0), 0, 0)]
    if pose != "dead":
        s.append((circ(x, y, 12.4), 3, 1))
    ink = 0 if pose != "dead" else 2
    for k in range(12):
        s.append((line([polar(DIAL, 9.6, 30 * k), polar(DIAL, 11.0, 30 * k)], 0.6), ink, ink and 1))
    a = dict(dead=-90, up=-90, left=180, down=90, right=0)[pose]
    t = polar(DIAL, 9.0, a)
    n = (math.cos(math.radians(a + 90)) * 2.8, math.sin(math.radians(a + 90)) * 2.8 / A)
    m = polar(DIAL, 4.0, a)
    c = 0 if pose != "dead" else 2
    s += [(line([DIAL, t], 1.0), c, c and 1), (poly([(m[0] + n[0], m[1] + n[1]), t, (m[0] - n[0], m[1] - n[1])]), c, c and 1), (circ(x, y, 2.0), c, c and 1)]
    return s


def bowl(pose):
    """The sprung bowl in the well. gone: nothing armed, its jaws hang; set: it waits; up: it has thrown the ball."""
    x, y = CATCH
    s = [(rect(10.5, 588, 33.6, 634), 0, 0)]
    top = dict(gone=1, set=0, up=-12)[pose]
    yb = y + top
    if pose == "gone":
        for g in (-1, 1):
            s += [(line([(x + 9.0 * g, y + 1), (x + 8.6 * g, y + 9), (x + 6 * g, y + 13)], 1.0), 2, 1)]
    else:
        b = both(ring(x, yb, 8.0, 11.2), rect(8, yb, 36, yb + 14))
        s += [(b, 3, 1), (circ(x - 9.5, yb, 1.9), 3, 1), (circ(x + 9.5, yb, 1.9), 3, 1), (rect(x - 4, yb + 8.2, x + 4, yb + 11.4), 3, 1)]
    y0, y1 = (y + 13 if pose != "up" else yb + 13), 630.0
    n = 3 if pose != "up" else 5
    for j in range(n):
        a, b = y0 + (y1 - y0) * j / n, y0 + (y1 - y0) * (j + 0.75) / n
        s.append((line([(x - 6, a), (x + 6, b)], 1.1), 1, 1))
    return s + [(rect(13, 630.6, 31, 634), 3, 1)]


def spin(pose):
    """The paddle wheel in the alley, on the drum's own arbor and at its slope: two cheeks and its blades, a third of the way on
    in each pose. escapement.py's own pixels."""
    win, i, k = S.paddle()
    x0, y0 = win[1].start, win[0].start
    lit = {"flat": (-6, -5, 0, 1, 6), "half": (-4, -3, 2, 3), "edge": (-2, -1, 4, 5)}[pose]
    art = "\n".join("".join("." if a < 0 else "C" if a in (0, 8) else "B" if b in lit else "o" for a, b in zip(p, q)) for p, q in zip(i, k))
    f = lambda u0, w0, u1, w1: poly([bx(u0, w0), bx(u1, w0), bx(u1, w1), bx(u0, w1)])      # noqa: E731
    w = S.DRUM[2]
    s = [(f(-17.4, w - 2.0, -1.6, w + 2.0), 0, 0), (f(-16.6, w - 0.7, -2.0, w + 0.7), 1, 1), (f(-16.8, w - 4.2, -14.2, w + 4.2), 0, 0), (f(-16.2, w - 3.4, -14.8, w + 3.4), 3, 1)]
    s += [(Bits(x0 + a, y0 + b, art, "CBo"), 0, 0) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
    return s + [(Bits(x0, y0, art, "C"), 2, 1), (Bits(x0, y0, art, "B"), 3, 1)]


# ===================================================================== flippers
def flip_ends(name, q):
    f = FLIP[name]
    a = math.radians(f["rest"] + f["swing"] * q)
    p = f["piv"]
    return p, (p[0] + f["len"] * math.cos(a), p[1] + f["len"] * math.sin(a) / A)


def flipper(name, q):
    """Two of polished steel in a copper rubber; the pallet, with its jewel; the owl's claw, jointed, with a talon."""
    p, t = flip_ends(name, q)
    at = lambda u: (p[0] + (t[0] - p[0]) * u, p[1] + (t[1] - p[1]) * u)                     # noqa: E731
    s = [(taper(p, t, 6.6, 3.4, 1.2), 0, 0)]
    if name in ("left", "right"):
        s += [(taper(p, t, 6.6, 3.4), 2, 1), (taper(p, t, 5.2, 2.2), 3, 0), (taper(p, t, 4.2, 1.3), None, 1)]
    elif name == "top":
        s += [(taper(p, t, 6.6, 3.4), 3, 1), (taper(at(0.2), at(0.66), 2.6, 1.7), 0, 0), (taper(at(0.24), at(0.62), 1.3, 0.8), 2, 1), (line([at(0.76), at(0.77)], 5.2), None, None)]
        s += [(both(taper(p, t, 6.6, 3.4), circ(t[0], t[1], 8.0)), 0, 0), (both(taper(p, t, 5.6, 3.2), circ(t[0], t[1], 6.8)), 2, 1), (circ(t[0], t[1], 1.2), 3, 0)]
    else:
        for a, b, r0, r1 in ((0.0, 0.21, 6.4, 5.2), (0.27, 0.43, 5.6, 4.8), (0.49, 0.63, 5.2, 4.6)):
            s.append((taper(at(a), at(b), r0, r1), 0, 0))
        s += [(taper(p, t, 6.6, 3.4), 3, 1)]
        ux, uy = (t[0] - p[0]), (t[1] - p[1]) * A
        ln = math.hypot(ux, uy)
        nx, ny = -uy / ln * 7, ux / ln * 7 / A
        for u in (0.30, 0.50):
            c = at(u)
            s.append((line([(c[0] - nx, c[1] - ny), (c[0] + nx, c[1] + ny)], 0.9), 0, 0))
        c = at(0.68)
        s += [(both(taper(p, t, 7.0, 3.8), line([(c[0] - nx, c[1] - ny), (c[0] + nx, c[1] + ny)], 1.2)), 0, 0)]
        s += [(taper(at(0.78), at(0.98), 1.5, 0.7), 1, 0)]
    return s + [(circ(p[0], p[1], 2.9), 0, 0), (circ(p[0], p[1], 1.6), 2 if name != "claw" else 3, 1)]


# ===================================================================== the picture
def layers():
    """The plate from the floor up: [(a prop's name or None, strokes)]. What lies later lies over."""
    o = []
    st = lambda *q: o.extend((None, p) for p in q)                                         # noqa: E731
    pr = lambda n, p: o.append((n, p))                                                     # noqa: E731
    st(lane_rings(), works(), cut_away(bell_wheels()))
    for g in bell_wheels():
        st(wheel(g))
    st(cut_away([OWLW, OWL2], 3.5), wheel(OWL2), big_wheel(OWLW))
    st([(circ(P1.c[0], P1.c[1], P1.tip + 3), 0, 0)], wheel(P1), big_wheel(GREAT))
    pr("great", arms(GREAT, 0))
    st(sky(), arch(), panel1(), clock())
    pr("hour", hands(7))
    st(shafts(), rods(), drawing(), ramp(), junction_bed(), lane_arrows())
    st(panel2(), indicator(), cartouche(), apron(), drain(), wedge(), catch_case(), pend_case())
    pr("pendulum", pendulum(3))
    for n in range(3):
        pr("cup%d" % n, cup(n))
    st(chalet())
    pr("cuckoo", cuckoo("shut"))
    st(mouserun(), board(), vane_wire())
    pr("vane", vane("a"))
    for n in range(3):
        pr("wish%d" % n, wish(n)), pr("dest%d" % n, dest(n)), pr("back%d" % n, back(n))
    st(musicbox())
    pr("barrel", barrel(0))
    for n in range(3):                                     # (they are in its front)
        pr("song%d" % n, song(n))
    st(frame_case(), lever_stubs())
    for n in range(3):
        pr("arm%d" % n, lever_arm(n, n == 0)), pr("lever%d" % n, lever_lamp(n))
    for n in range(5):
        pr("job%d" % n, job(n))
    pr("fling0", fling(0)), pr("fling1", fling(1)), pr("spin", spin("flat")), pr("plunger", plunger(0))
    pr("bowl", bowl("set")), pr("watch", watch("up")), pr("latch", latch(False))
    st(owl_body())
    steel, brass = wall_strokes()
    st([(grow(q, 1.3), 0, 0) for q in steel + brass] + [(q, 3, 1) for q in steel + brass] + [(circ(p[0], p[1], r), 3, 1) for p, r in POSTS])
    for n in range(6):
        st(key(n))
    st(rail(True), way_in())
    pr("over rail", rail() + rail_studs())
    st(signal_post())
    pr("points", points(0)), pr("trapbox", trap("trapbox", True)), pr("trapclaw", trap("trapclaw", False))
    st(mouse_sign())
    pr("over roof", gable()), pr("over owl", owl_head())
    pr("owl", owl("you"))
    return o


COVERS = ("over rail", "over roof", "over owl", "owl", "points", "trapbox", "trapclaw")    # what a ball on the FLOOR goes under
STAMPS = dict(mouse=([[0, 22 * n] for n in range(3)], (152, 164, 176, 185), lambda: mouse("look")),
              keyl=([[0, 20 * n] for n in range(3)], (28, 352, 40, 364), lambda: key_left(0)),
              keyr=([[0, 16 * n] for n in range(3)], (292, 397, 304, 406), lambda: key_right(0)))
HOLE = 255


def place_line(card, box, dy):
    """The card's line where a picture that stands at several places begins at one of them."""
    return int(math.floor((box[1] + dy) * card.sy + 1e-6))


def cardbox(card, b):
    """A world box in a card's pixels: whole bytes across, whole lines."""
    return (b[0] * card.sx, int(math.floor(b[1] * card.sy + 1e-6)), b[2] * card.sx, int(math.ceil(b[3] * card.sy - 1e-6)))


def ground(card, later=None, over=None):
    """The plate. later: a dict to be given, for each prop, a mask of what lies over it. over: one to be given the
    cover layer, what a ball on the floor passes under."""
    b = iron(card)
    gear_floor(b, card)
    stone(card, b)
    ls = layers()
    for n, st in ls:
        draw(b, card, st)
    for n, (places, box, fn) in STAMPS.items():            # one picture, copied to each place, so that a prop's poses do for all
        wn = cardbox(card, box)
        one = draw(np.zeros((card.h, card.w), np.uint8), card, fn(), wn)[wn[1]:wn[3], wn[0]:wn[2]]
        for dx, dy in places:
            y = place_line(card, box, dy)
            b[y:y + one.shape[0], wn[0]:wn[2]] = one
    if later is not None or over is not None:
        m = np.zeros((card.h, card.w), bool)
        cov = np.zeros((card.h, card.w), bool)
        for i in range(len(ls) - 1, -1, -1):
            n, st = ls[i]
            if n and later is not None:
                later[n] = m.copy()
            t = draw(np.full((card.h, card.w), HOLE, np.uint8), card, st)
            m |= t != HOLE
            if over is not None and n in COVERS:
                cov |= t != HOLE
        if over is not None:                               # ...but not where it may come up on to the rail from the floor (escapement.py's rail())
            X, Y = card.grid((0, 0, card.w, card.h))
            y = Y / A
            f = lambda n: np.min([E.sd_seg(X, Y, p, q) for p, q in zip(RL[n], RL[n][1:])], 0)                                     # noqa: E731
            cov &= ~((np.abs(X - 191) < 20) & (y > 358)) & ~((y > 298) & (f("up") > G + 2.2) & (X > 188) & (X < 226)) & ~((y > 468) & (X < 100)) & ~((X < 192) & (y < 54))
            cov &= ~((np.hypot(X - SIGNAL[0], Y - SIGNAL[1] * A) < 12) | (np.abs(X - S.FALL[0]) < 9) & (np.abs(y - S.FALL[1] - 1) < 11))      # (the points' lamp and the fall's arrow are in the floor)
            over["over"] = cov
    return b


# ------------------------------------------------------------------------------- what a real CGA can be told
# (name, port 3D8h, port 3D9h, the 16-colour number of each of the picture's four): ../k640/KPROPS.md has the ports.
# The picture never changes: a mood is two OUTs.
SETS = [
    ("the workshop: green copper, copper, brass", 0x2A, 0x10, (0, 10, 12, 14)),
    ("Mountain King: the same, dark: embers", 0x2A, 0x00, (0, 2, 4, 6)),
    ("Greensleeves: cyan, magenta, white", 0x2A, 0x30, (0, 11, 13, 15)),
    ("time runs back: the dark cyan, magenta, grey", 0x2A, 0x20, (0, 3, 5, 7)),
    ("midnight: cyan, red, white", 0x2E, 0x30, (0, 11, 12, 15))]
CGA_RGB = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
           (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]


def pal(card, mood=0):
    return np.array([CGA_RGB[c] for c in SETS[mood][3]] if card.name == "cga" else [(0, 0, 0), (255, 255, 255)], np.uint8)


def look(card, a, z=3, mood=0):
    """A card's pixels at a tube's shape: z screen pixels a world pixel."""
    im = Image.fromarray(pal(card, mood)[a])
    return im.resize((a.shape[1] // card.sx * z, int(round(a.shape[0] / card.sy * 1.2 * z))), Image.NEAREST)


def save(a, colours, path):
    im = Image.fromarray(np.ascontiguousarray(a.astype(np.uint8)), "P")
    im.putpalette([int(v) for v in np.array(colours).reshape(-1)])
    im.save(path, optimize=True, bits=1 if len(colours) == 2 else 4 if len(colours) > 4 else 2)


def packed(card, a):
    """The picture as the card's memory has it."""
    n = BYTE[card.name]
    bits = 8 // n
    o = np.zeros((a.shape[0], a.shape[1] // n), np.uint8)
    for k in range(n):
        o |= a[:, k::n].astype(np.uint8) << (8 - bits * (k + 1))
    return o


def lz4(card, a):
    """What tools/fftable.py's packer makes of it: one chunk on the CGA, two halves on the Hercules."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "tools"))
    import os88lz
    p = packed(card, a)
    cut = [p] if card.name == "cga" else [p[:500], p[500:]]
    return sum(len(os88lz.compress(q.tobytes(), os88lz.LZ4)) for q in cut)


def with_flippers(card, a, q=0.0):
    a = a.copy()
    for n in FLIP:
        draw(a, card, flipper(n, q))
    return a


def views(card, a, path, z=2, mood=0, cols=4):
    """The screens a player sees, side by side."""
    n = 192 if card.name == "cga" else 222
    tops = (0, 130, 290, 448) if card.name == "cga" else (0, 140, 280, 418)
    ims = [look(card, a[int(round(y * card.sy)):int(round((y + n) * card.sy))], z, mood) for y in tops]
    w, h = ims[0].width, max(i.height for i in ims)
    rows = -(-len(ims) // cols)
    o = Image.new("RGB", (cols * (w + 8) - 8, rows * (h + 8) - 8), (70, 70, 80))
    for k, im in enumerate(ims):
        o.paste(im, (k % cols * (w + 8), k // cols * (h + 8)))
    o.convert("P", palette=Image.ADAPTIVE, colors=8).save(path, optimize=True)


def main():
    import zlib
    os.makedirs(OUT, exist_ok=True)
    for cn, card in CARDS.items():
        over = {}
        a = ground(card, over=over)
        save(a, pal(card), os.path.join(OUT, "esc-%s-plate.png" % cn))
        save(over["over"], [(0, 0, 0), (255, 255, 255)], os.path.join(OUT, "esc-%s-over.png" % cn))
        views(card, with_flippers(card, a), os.path.join(OUT, "esc-%s-views.png" % cn), cols=4 if cn == "cga" else 2)
        if cn == "cga":
            ims = [look(card, with_flippers(card, a), 1, m) for m in range(len(SETS))]
            o = Image.new("RGB", (sum(i.width + 6 for i in ims) - 6, ims[0].height), (70, 70, 80))
            for k, i in enumerate(ims):
                o.paste(i, (k * (i.width + 6), 0))
            o.convert("P", palette=Image.ADAPTIVE, colors=16).save(os.path.join(OUT, "esc-cga-sets.png"), optimize=True)
        p = packed(card, a)
        print("%-4s plate %d x %d: %d bytes; zlib-9 %d; LZ4 as the table packs it %d; cover %d pixels" % (cn, card.w, card.h, p.size, len(zlib.compress(p.tobytes(), 9)), lz4(card, a), over["over"].sum()))


if __name__ == "__main__":
    main()
