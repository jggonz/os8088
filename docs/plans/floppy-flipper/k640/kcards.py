#!/usr/bin/env python3
"""640K on the two small cards: the CGA's 320 x 600 in four colours, the Hercules's 640 x 936 in one bit.

    python3 docs/plans/floppy-flipper/k640/kcards.py      # out/k640-cga*.png, out/k640-herc*.png

kprops.py draws the moving things and uses this file's pens. KPROPS.md says what the choices are and why.

A REDUCTION IS AUTHORED, AS ../ehart.py's ARE. Nothing here is dithered from the colour picture: each material
has a fixed answer on each card (CGA_ART, HERC_ART), a wall is solid white in a black line, words are solid ink,
a wire is a row of dots, and everything a player must see is drawn again from klayout.py's numbers by the same
strokes that draw its poses. So the plate and a prop's rest pose are one picture.

THE PEN. A stroke is a shape - a signed distance in true units, x in world pixels, y in lines x 1.2 - and what
it is on each card: a VGA index, a CGA colour, a Hercules bit (or a pattern of them; None: not drawn there).
draw() rasters it at each card's own resolution, so the Hercules has its own finer edges.

THE CGA'S COLOURS ARE NUMBERS 0-3; WHICH FOUR THEY ARE IS TWO REGISTERS (SETS). In the black and white set
the card is in 640 x 200 and each number is two dots: 0 none, 1 the right one, 2 the left one, 3 both. So 1 and
2 are the same grey there, and NOTHING may be told by 1 against 2 alone.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "retro"))
import rckit as K  # noqa: E402

E = K.E
TEXTS = []                                                 # every word kart prints: (x, y, word, tall font, scale)


def _listen(real):
    def text(self, x, y, s, c, font=E.F3, a=1.0, centre=False, sx=1, sy=1):
        w = E.text_mask(s, font).shape[1] * sx
        TEXTS.append((int(round(x - (w // 2 if centre else 0))), int(round(y)), s, len(font["A"].split("/")) == 7, sx))
        return real(self, x, y, s, c, font=font, a=a, centre=centre, sx=sx, sy=sy)
    return text


_real = E.Canvas.text
E.Canvas.text = _listen(_real)
import kart as k  # noqa: E402
E.Canvas.text = _real

A = 1.2
W, H = 320, 600
HY = 936 / 600.0                                           # Hercules lines a world line
OUT = os.path.join(HERE, "out")
B_ = k.B_
T_ = k.t
IDX = T_.index()                                           # kart's plate, as an index picture
R = {n: E.RAMP0[n] for n, _c in k.RAMPS}                   # the first index of each art ramp


def ti(ramp, n):
    return R[ramp] + n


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


VGA = Card("vga", 1, 1.0, 320, 600, 4)
CGA = Card("cga", 1, 1.0, 320, 600, 4)
HERC = Card("herc", 2, HY, 640, 936, 3)
CARDS = dict(vga=VGA, cga=CGA, herc=HERC)

BAY4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])


def pat_cga(spec, xs, ys):
    """A CGA answer: a colour, or (kind, a, b): "chk" a chequer, "row" every other line, "dot" one in four b."""
    if isinstance(spec, (int, np.integer)):
        return np.full(xs.shape, spec, np.uint8)
    kind, a, b = spec
    m = {"chk": (xs + ys) % 2 == 0, "row": ys % 2 == 0, "col": xs % 2 == 0, "dot": ((xs + ys) % 4 == 0) & (ys % 2 == 0)}[kind]
    return np.where(m, b, a).astype(np.uint8)


def pat_herc(spec, xs, ys):
    """A Hercules answer: 0, 1, or a share of lit dots (a 4 x 4 ordered pattern; 0.5 is a chequer)."""
    if isinstance(spec, (int, np.integer)):
        return np.full(xs.shape, spec, np.uint8)
    if isinstance(spec, str):
        return {"row": ys % 2 == 0, "col": xs % 2 == 0, "chk": (xs + ys) % 2 == 0, "big": (xs // 2 + ys // 2) % 2 == 0,
                "diag": (xs + ys) % 4 == 0}[spec].astype(np.uint8)
    return (BAY4[ys % 4, xs % 4] < spec * 16).astype(np.uint8)


# ------------------------------------------------------------------------------------ shapes
def rect(x0, y0, x1, y1, r=0.0):
    return (lambda X, Y: E.sd_box(X, Y, x0 + r, y0 * A + r, x1 - r, y1 * A - r) - r), (x0, y0, x1, y1)


def circ(cx, cy, r, ry=None):
    if ry is None:
        return (lambda X, Y: np.hypot(X - cx, Y - cy * A) - r), (cx - r, cy - r / A, cx + r, cy + r / A)
    return (lambda X, Y: (np.hypot((X - cx) / r, (Y - cy * A) / ry) - 1) * min(r, ry)), (cx - r, cy - ry / A, cx + r, cy + ry / A)


def ring(cx, cy, r0, r1):
    f, b = circ(cx, cy, r1)
    return (lambda X, Y: np.maximum(np.hypot(X - cx, Y - cy * A) - r1, r0 - np.hypot(X - cx, Y - cy * A))), b


def line(pts, r):
    q = [(p[0], p[1] * A) for p in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (lambda X, Y: E.sd_pline(X, Y, q) - r), (min(xs) - r, min(ys) - r / A, max(xs) + r, max(ys) + r / A)


def poly(pts, r=0.0):
    q = [(p[0], p[1] * A) for p in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (lambda X, Y: E.sd_poly(X, Y, q) - r), (min(xs) - r, min(ys) - r / A, max(xs) + r, max(ys) + r / A)


def taper(a, b, r0, r1, grow=0.0):
    """A flipper's shape: a stroke that narrows from r0 to r1."""
    ax, ay, bx, by = a[0], a[1] * A, b[0], b[1] * A
    vx, vy = bx - ax, by - ay

    def f(X, Y):
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        return np.hypot(X - (ax + t * vx), Y - (ay + t * vy)) - (r0 + (r1 - r0) * t) - grow
    m = max(r0, r1) + grow
    n = r1 + grow                                          # (across, each end by its own thickness: the hub's would widen the tip's side)
    return f, (min(a[0] - r0 - grow, b[0] - n), min(a[1], b[1]) - m / A, max(a[0] + r0 + grow, b[0] + n), max(a[1], b[1]) + m / A)


def grow(s, g):
    f, b = s
    return (lambda X, Y: f(X, Y) - g), (b[0] - g, b[1] - g / A, b[2] + g, b[3] + g / A)


def both(s, q):
    """Where both shapes are."""
    return (lambda X, Y: np.maximum(s[0](X, Y), q[0](X, Y))), tuple(f(a, b) for f, a, b in zip((max, max, min, min), s[1], q[1]))


def less(s, q):
    return (lambda X, Y: np.maximum(s[0](X, Y), -q[0](X, Y))), s[1]


# The small capitals at Hercules lines: a glyph's rows are 2 1 2 1 2 lines, so its bars are as thick as its stems
ROWS5, ROWS7 = (2, 1, 2, 1, 2), (2, 1, 1, 2, 1, 1, 2)


class Word:
    """Lettering: world position of its top left; `grow` 1 for the black line round it."""
    def __init__(self, x, y, s, tall=False, sc=1, line=False):
        m = E.text_mask(s, k.F5 if tall else k.F3)
        self.m, self.x, self.y, self.sc, self.tall = m, x, y, sc, tall
        self.w, self.h = m.shape[1] * sc, m.shape[0] * sc

    def mask(self, card):
        """-> (x, y, mask) in the card's pixels."""
        if card.name != "herc":
            return self.x, self.y, E.scale_mask(self.m, self.sc, self.sc)
        rows = ROWS7 if self.tall else ROWS5
        rr = np.repeat(np.arange(len(rows)), np.array(rows) * self.sc)
        m = np.repeat(self.m[rr], 2 * self.sc, 1)
        tall = int(round(self.h * HY))
        return 2 * self.x, int(round(self.y * HY)) + (tall - m.shape[0]) // 2, m


def draw(buf, card, strokes, clip=None):
    """Lay strokes (shape or Word, vga, cga, herc) on a card's picture. clip: a box in the card's pixels."""
    n = dict(vga=1, cga=2, herc=3)[card.name]
    cl = clip or (0, 0, card.w, card.h)
    for s in strokes:
        spec = s[n]
        if spec is None:
            continue
        if isinstance(s[0], Word):
            x, y, m = s[0].mask(card)
            if len(s) > 4 and s[4]:                        # in a black line
                g = np.zeros((m.shape[0] + 2, m.shape[1] + 2), bool)
                for dy in range(3):
                    for dx in range(3):
                        g[dy:dy + m.shape[0], dx:dx + m.shape[1]] |= m
                _put(buf, x - 1, y - 1, g, lambda xs, ys: np.zeros(xs.shape, np.uint8), cl)
            _put(buf, x, y, m, lambda xs, ys: answer(card, spec, xs, ys), cl)
            continue
        f, b = s[0]
        wn = card.win(b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)
        wn = (max(wn[0], cl[0]), max(wn[1], cl[1]), min(wn[2], cl[2]), min(wn[3], cl[3]))
        if wn[2] <= wn[0] or wn[3] <= wn[1]:
            continue
        X, Y = card.grid(wn, card.ss)
        c = (f(X, Y) < 0).reshape(wn[3] - wn[1], card.ss, wn[2] - wn[0], card.ss).mean((1, 3)) >= 0.5
        if callable(spec):
            X, Y = card.grid(wn)
            _put(buf, wn[0], wn[1], c, lambda xs, ys: spec(X, Y)[c], cl)
        else:
            _put(buf, wn[0], wn[1], c, lambda xs, ys: answer(card, spec, xs, ys), cl)
    return buf


def answer(card, spec, xs, ys):
    if card.name == "vga":
        return np.full(xs.shape, spec, np.uint8)
    return (pat_cga if card.name == "cga" else pat_herc)(spec, xs, ys)


def _put(buf, x, y, m, fn, cl):
    ys, xs = np.nonzero(m)
    ok = (ys + y >= cl[1]) & (ys + y < cl[3]) & (xs + x >= cl[0]) & (xs + x < cl[2])
    v = fn(xs + x, ys + y)
    buf[ys[ok] + y, xs[ok] + x] = v[ok]


def shade(ramp, lo, hi, s=None, light=(-0.55, -0.83), at=None):
    """A VGA answer: a ramp's colours lit from the upper left across a shape's edge, whole entries."""
    n = len(E.R[ramp]) - 1

    def f(X, Y):
        d = s[0](X, Y)
        gy, gx = np.gradient(d) if min(d.shape) > 1 else (d * 0, d * 0)
        li = (gx * light[0] + gy * light[1]) / (np.hypot(gx, gy) + 1e-6)
        v = lo + (hi - lo) * (0.5 + 0.5 * li)
        return np.clip(np.round(v), 0, n).astype(np.uint8) + R[ramp]
    return f


# --------------------------------------------------------------------- the materials, a card each
def table(d):
    """{ramp: an answer for each of its colours} -> 64 answers."""
    out = []
    for n, cs in k.RAMPS:
        assert len(d[n]) == len(cs), n
        out += d[n]
    return out


C1K, C2K = ("chk", 0, 1), ("chk", 0, 2)
# What each art colour is in four: the board is black, a chip's body black with its pins and name in colour 1,
# case plastic a chequer of colour 2 with white edges, steel white, gold colour 2
CGA_ART = table({
    "black": [0], "mask": [0] * 8, "chip": [0, 0, 0, 1], "wall": [0, 0, 1, 1, 3, 3, 3],
    "beige": [0, 0, C2K, C2K, 2, 3, 3], "gold": [0, 0, 2, 2, 3, 3], "plum": [0] * 6, "red": [0, 2, 2, 2],
    "cyan": [0, 0, 1, 1], "amber": [0, 0, 2, 3], "blue": [0, 0, 1, 1], "silk": [0, 1, 3], "navy": [0, 0, 0],
    "violet": [0, 0, 2]})
HERC_ART = table({
    "black": [0], "mask": [0] * 8, "chip": [0, 0, 0, 1], "wall": [0, 0, 0.25, 0.5, 1, 1, 1],
    "beige": [0, 0, 0.25, 0.25, 0.5, 1, 1], "gold": [0, 0, 0.25, 1, 1, 1], "plum": [0] * 6, "red": [0, 0.25, 0.5, 1],
    "cyan": [0, 0, 0.5, 1], "amber": [0, 0, 0.5, 1], "blue": [0, 0, 0.5, 1], "silk": [0, 1, 1], "navy": [0, 0, 0],
    "violet": [0, 0, 0.5]})


def reduce_art(card):
    """The still picture through the material table; every run's pixel is left black: it is drawn after."""
    ys, xs = np.mgrid[0:card.h, 0:card.w]
    src = IDX if card.name == "cga" else IDX[np.minimum((np.arange(936) + 0.5) / HY, 599).astype(int)][:, np.arange(640) // 2]
    out = np.zeros((card.h, card.w), np.uint8)
    pat, art = (pat_cga, CGA_ART) if card.name == "cga" else (pat_herc, HERC_ART)
    for i in range(64):
        m = src == i
        if m.any():
            out[m] = pat(art[i], xs[m], ys[m])
    return out


# How a wire is told, by the run that lights it on the VGA: (colour on the CGA, steps lit, of how many, and a
# longer piece: so many steps lit, of how many). The bus is a row of dashes; what only shimmers there is dots here
# with a piece of wire showing now and then; a wire nobody lights is left out.
WIRE = dict(packet=(1, 5, 11, 0, 1), rippleA=(1, 1, 4, 6, 44), rippleB=(1, 1, 6, 8, 40), sound=(2, 1, 3, 6, 30), disk=(2, 1, 6, 7, 40), mem=(1, 3, 6, 0, 1))
RUNOF = {}
for _n, _r in T_.runs.items():
    for _i in range(_r["n"]):
        RUNOF[_r["start"] + _i] = _n


def wires(buf, card):
    for j, (ys, xs, _s, run) in enumerate(k.TR):
        if run is None:
            continue
        r, v, n = T_.runs[run], IDX[ys, xs], np.arange(len(ys))
        c, on, of, pc, pof = WIRE[run]
        if card.name == "herc" and run == "packet":        # white on black is louder there than cyan
            on, of = 5, 16
        m = (v >= r["start"]) & (v < r["start"] + r["n"]) | (v >= R["mask"] + 4) & (v <= R["mask"] + 6)
        piece = (n + 17 * j) % pof < pc
        m &= (n % of < on) | piece
        if card.name == "cga":
            buf[ys[m], xs[m]] = c
        else:
            hy = (ys[m] * HY).astype(int)
            buf[hy, 2 * xs[m]] = 1
            two = (piece | (pc == 0))[m]
            buf[hy[two], 2 * xs[m][two] + 1] = 1
            up = two & (np.gradient(ys.astype(float))[m] != 0)       # a line down has 1.56 lines to a pixel
            buf[np.minimum(hy[up] + 1, 935), 2 * xs[m][up]] = 1


def view(a, pal, sx, sy, path, crop=None):
    if crop:
        a = a[crop[1]:crop[3], crop[0]:crop[2]]
    im = Image.fromarray(np.asarray(pal, np.uint8)[a])
    im.resize((a.shape[1] * sx, a.shape[0] * sy), Image.NEAREST).save(path)


KC, KM, KW = (85, 255, 255), (255, 85, 255), (255, 255, 255)


# ------------------------------------------------------------------------- walls, drawn as the model has them
def wall_field(X, Y):
    """Distance to the metal of every wall as kart draws it (< 0 on it), true units. A closed wall that shows an
    inside (the processor, the fan's housing, the drive's wedge, the slingshot) is its rim."""
    d = np.full(X.shape, 1e9, np.float32)
    for n, w in k.WALLS.items():
        if n.startswith("case") or n in ("slide", "sling face"):
            continue
        q = k.shape(w, X, Y)
        if n in ("shaft", "fan"):
            leg = (Y > (k.SH["foot"] - k.SH["knee"] - 1) * A + (X - k.fx0) * 0.6) & (X < k.fx0 + 6) if n == "shaft" and k.TOE else False
            q = np.where(leg, q, np.maximum(q, -q - 4.0))  # (the leg the package stands out on is gold right through)
            if n == "fan":                                 # (its back is the case's side)
                q = np.maximum(q, X - 309.5)
        elif n == "drive foot":
            q = np.maximum(np.maximum(q, -q - 3.6), 10.0 - X)
        elif n == "sling":
            q = np.maximum(q, -q - 3.4)
        d = np.minimum(d, q)
    d = np.minimum(d, E.sd_pline(X, Y, [(p[0], p[1] * A) for p in k.SLIDE[:6]]) - k.WALLS["slide"]["r"])
    for b in k.BUMP:
        d = np.minimum(d, np.abs(np.hypot(X - b[0], Y - b[1] * A) - (k.BR - 0.9)) - 0.95)
    return d


def wall_masks(card):
    """What is wall, and that with the black line round it."""
    X, Y = card.grid((0, 0, card.w, card.h), 2)
    d = wall_field(X, Y).reshape(card.h, 2, card.w, 2)
    pw = E.sd_poly(X, Y, [(p[0], p[1] * A) for p in k.PORT]).reshape(card.h, 2, card.w, 2).mean((1, 3))
    on = (d < 0).mean((1, 3)) >= 0.5
    near = (d < (1.3 if card.name == "cga" else 1.15)).mean((1, 3)) >= 0.5
    return on, near & ~(pw < -2.0) | on                    # (inside the case's front there is no floor to keep clear)


def walls(buf, card):
    """Solid white in a black line."""
    on, near = wall_masks(card)
    buf[near] = 0
    buf[on] = 3 if card.name == "cga" else 1


# ------------------------------------------------------------------- the parts lying on the board, by their kind
def closure(f):
    return dict(zip(f.__code__.co_freevars, (c.cell_contents for c in f.__closure__ or ())))


def small_parts():
    """kart's PARTS (its closures say where each lies), as strokes for the small cards."""
    out = []
    for f in k.PARTS:
        kind, v = f.__qualname__.split(".")[0], closure(f)
        x, y = v.get("x"), v.get("y")
        if kind == "dip":
            w, h, lab = v["w"], v["h"], v["label"]
            out.append((rect(x - 1, y - 3, x + w + 1, y + h + 3), None, 0, 0))
            out.append((rect(x, y, x + w, y + h), None, 1, 0.25)), out.append((rect(x + 1, y + 1, x + w - 1, y + h - 1), None, 0, 0))
            for i in range(x + 2, x + w - 1, 3):           # legs
                for ya, yb in ((y - 2, y), (y + h, y + h + 2)):
                    out.append((rect(i, ya, i + 1, yb), None, 1, 1))
            out.append((rect(x, y + h // 2 - 1, x + 2, y + h // 2 + 1), None, 0, 0))
            if lab and k.tw(lab) + 7 < w:
                out.append((Word(x + 5 + (w - 6 - k.tw(lab)) // 2, y + (h - 5) // 2, lab), None, 1, 1))
        elif kind == "resistor":
            w, h, vert = v["w"], v["h"], v.get("vert")
            out.append((rect(x - 4, y - 1, x + w + 4, y + h + 1), None, 0, 0))
            out.append((rect(x - 3, y + 1, x + w + 3, y + 2), None, 1, 1)), out.append((rect(x, y, x + w, y + 3), None, 3, 1))
            for i in range(3):
                out.append((rect(x + 2 + 3 * i, y, x + 4 + 3 * i, y + 3), None, (2, 0, 2)[i], 0))
        elif kind == "can":
            r = v["r"]
            out.append((circ(x, y, r + 1.2), None, 0, 0)), out.append((circ(x, y, r), None, 1, 1))
            out.append((circ(x, y, r - 1.3), None, 0, 0)), out.append((circ(x - 0.8, y - 0.7, 1.4), None, 3, 1))
        elif kind == "disc":
            w, h = v["w"], v["h"]
            out.append((rect(x - 1, y - 1, x + w + 1, y + h + 1, 2), None, 0, 0)), out.append((rect(x, y, x + w, y + h, 2), None, 2, 0.5))
        elif kind == "smd":
            w, h = v["w"], v["h"]
            out.append((rect(x - 1, y - 1, x + w + 1, y + h + 1), None, 0, 0)), out.append((rect(x, y, x + w, y + h), None, 1, 1))
            out.append((rect(x, y + 2, x + 3, y + 4) if v["vert"] else rect(x + 2, y, x + 4, y + 3), None, 0, 0))
    return out


# --------------------------------------------------------------------------------------- the fittings
# Each is a function of a pose. A stroke's VGA answer is None where kart has painted it already; the VGA's poses
# give their own. The CGA's and the Hercules's plate is the rest pose of every one of these.
SW = (13, 520, 33, 537)


def switch(pose):
    """The big red switch from above: a rocker, I at the top, O at the foot. The half that is IN is short and in
    shadow; the half that is OUT is long and shows its end. on: armed, and lit. off: thrown."""
    x0, y0, x1, y1 = SW
    hot, dk, face = k.rSw, ti("red", 1), dict(on=(2, 1), mid=(2, 1), slam=(3, 1), off=(C2K, 0.25))[pose]
    ym = dict(on=528, mid=528, slam=531, off=530)[pose]
    s = [(rect(10, 517, 36, 540), None, 1, 1), (rect(11, 518, 35, 539), None, 0, 0), (rect(x0, y0 - 1, x1, y1), 0, 0, 0),
         (rect(x0, y0, x1, y1), hot, face[0], face[1])]
    if pose == "on":
        s += [(rect(x0, y0, x1, y0 + 1), ti("red", 3), face[0], face[1]), (rect(x0, ym, x1, ym + 1), ti("red", 0), 0, 0),
              (rect(x0, y1 - 1, x1, y1), ti("red", 0), 3, 1)]
    elif pose == "mid":                                    # on its edge: a bright ridge, both halves falling away
        s += [(rect(x0, y0, x1, y0 + 4), dk, 0, 0), (rect(x0, y1 - 4, x1, y1), dk, 0, 0), (rect(x0, ym - 1, x1, ym + 1), ti("red", 3), 3, 1)]
    else:
        n = 3 if pose == "slam" else 2
        s += [(rect(x0, y0 - 1, x1, y0 - 1 + n), ti("wall", 6) if pose == "slam" else ti("red", 3), 3, 1),
              (rect(x0, y0 - 1 + n, x1, y0 + n), 0, 0, 0), (rect(x0, ym, x1, y1), dk if pose == "slam" else ti("red", 0), 0, 0),
              (rect(x0, y1 - 1, x1, y1), dk, 2, 0.5)]
    xm, dy = (x0 + x1) // 2, dict(on=0, mid=0, slam=2, off=1)[pose]
    if pose != "mid":
        s.append((rect(xm, y0 + 3 + dy, xm + 1, y0 + 7 + dy - (pose == "slam")), 0, 0 if pose != "off" else 3, 0 if pose != "off" else 1))
        o = (0, 0, 0) if pose == "on" else (ti("red", 3), 2, 1)
        s.append((Word(xm - 1, 530 if pose == "on" else 531 + (pose == "slam"), "O"),) + o)
    return s


SLA, SLB, SLC = k.SLP
_ln = math.hypot(SLC[0] - SLA[0], (SLC[1] - SLA[1]) * A)
SLN = ((SLC[1] - SLA[1]) * A / _ln, -(SLC[0] - SLA[0]) / _ln)        # out of the face, true units


def sling(pose):
    """The slingshot: its band thrown out, and drawn in past rest on the way back."""
    amp = dict(rest=0.0, kick=6.0, back=-2.2)[pose]
    face = []
    for i in range(17):
        u = i / 16.0
        o = amp * math.sin(math.pi * u) ** 1.2
        face.append((SLA[0] + (SLC[0] - SLA[0]) * u + SLN[0] * o, SLA[1] + (SLC[1] - SLA[1]) * u + SLN[1] * o / A))
    hot = pose == "kick"
    cx, cy = [sum(p[j] for p in k.SLP) / 3.0 for j in (0, 1)]
    bolt = [(cx - 0.5, cy - 5), (cx - 3.5, cy - 1), (cx - 0.5, cy - 1.4), (cx - 3, cy + 2.4)]
    s = []
    mid = [(SLA[0] + (SLC[0] - SLA[0]) * u, SLA[1] + (SLC[1] - SLA[1]) * u) for u in (0.2, 0.8)]
    if hot:                                                # the plastic, as far as the band has gone
        s.append((less(both(line(mid, 5.0), poly([SLA] + face + [SLC], 3.0)), poly(k.SLP, -6.0)), ti("blue", 1), 0, 0))
    elif pose == "back":
        s.append((line(mid, 3.0), 0, 0, 0))
    s.append((poly([(66, 487), (66, 506.5), (83, 512.5)], 1.0), None, C1K, 0.25))
    s += [(grow(line(bolt, 0.8), 1.2), None, 0, 0), (line(bolt, 0.9), ti("wall", 6) if hot else None, 3 if hot else 2, 1)]
    if pose == "rest":
        return s + [(line(face, 3.0), None, 0, 0), (line(face, 2.0), None, 2, 1)]
    s += [(line(face[3:14], 3.0), 0, 0, 0), (line(face[2:15], 2.0), ti("wall", 6) if hot else ti("red", 3), 3 if hot else 2, 1)]
    if hot:                                                # (its ends are the rest pose's)
        s.append((line(face[4:13], 1.0), ti("red", 3), 2, 0))
    return s


def cap(n, pose):
    """A capacitor: its can, the scored top. Struck, the can jumps in its ring and comes down hard."""
    x, y = k.BUMP[n]
    up = pose == "up"
    s = [(circ(x, y, 10.2), 0, 0, 0)]
    if pose == "rest":
        s += [(ring(x, y, 7.8, 9.2), None, 2, 0.25)]
        dy, r = 0.0, 6.6
    elif up:
        s += [(circ(x, y, 10.2), ti("gold", 5), 2, 1), (circ(x, y, 7.8), 0, 0, 0)]
        dy, r = -4.0, 7.4
        s += [(line([(x, y - 3.6), (x, y)], 6.6), ti("blue", 1), 1, 0), (line([(x - 3, y - 3.6), (x - 3, y + 3.6)], 1.0), ti("blue", 3), 3, 1),
              (line([(x + 3, y - 2), (x + 3, y + 3.6)], 0.9), None, None, 1)]
    else:
        s += [(circ(x, y, 9.8), ti("gold", 3), 2, 0.5), (circ(x, y, 7.4), 0, 0, 0)]
        dy, r = 1.0, 5.6
    top = circ(x, y + dy, r)
    s += [(grow(top, 1.0), 0, 0, 0), (top, ti("wall", 5) if up else ti("wall", 3), 3, 1)]
    if pose == "down":
        s.append((circ(x, y + dy, r - 1.2), ti("wall", 2), 1, 0.5))
    a = 3.4 if r > 6 else 2.0
    for sg in (1, -1):                                     # the score across it, which is where it would burst
        s.append((line([(x - a, y + dy - sg * a / A), (x + a, y + dy + sg * a / A)], 0.75 if r > 6 else 0.5), ti("red", 2) if up else 0, 0, 0))
    return s


def speaker(pose):
    """The cone from the front. OUT, the cap is near and the rolls crowd to the rim; IN, it is far and they crowd to it."""
    x, y = k.SPK
    R = k.SPK_R
    rs = dict(rest=((4.0, 5.9), (7.0, 8.9), (10.0, 11.9)), out=((6.5, 7.8), (8.6, 9.8), (10.6, 11.9)), inn=((3.0, 4.7), (5.6, 7.1), (7.9, 9.0)))[pose]
    c, dy = dict(rest=(3.4, 0), out=(5.4, -0.9), inn=(2.1, 0.7))[pose]
    if R != 15:                                            # (drawn for one 15 across)
        rs, c = [(a * R / 15.0, b * R / 15.0) for a, b in rs], c * R / 15.0
    s = [(circ(x, y, max(R - 3.0, R * 0.8)), 0, 0, 0)]
    if pose == "rest":
        s = [(circ(x, y, R + 1.4), None, 0, 0), (ring(x, y, R - 1.8, R), None, 3, 1)] + s
        for j in range(8):
            a = math.pi / 8 + j * math.pi / 4
            s.append((circ(x + (R - 0.9) * math.cos(a), y + (R - 0.9) * math.sin(a) / A, 1.2), None, 0, 0))
    for j, (a, b) in enumerate(rs):
        s.append((ring(x, y + (dy * (2 - j) / 3.0 if pose != "rest" else 0), a, b), k.rSp + j, 2, 0.5 if pose == "rest" else 1))
    out = pose == "out"
    s += [(circ(x, y + dy, c + 0.8), 0, 0, 0), (circ(x, y + dy, c), ti("wall", 4) if out else ti("chip", 3), 3 if out else 0, 1 if out else 0)]
    if out:
        s.append((circ(x - 1.6, y + dy - 1.6, 1.5), ti("wall", 6), 0, 0))
    else:
        s.append((ring(x, y + dy, c - 0.9, c), ti("wall", 2), 1, 1))
    return s


def place_line(card, box, dy):
    """The card's line where a picture that stands at several places begins at one of them."""
    return int(math.floor((box[1] + dy) * card.sy + 1e-6))


def stamps(buf, card, strokes, box, places):
    """Draw it at its first place and copy it to the others, so that it is one picture on every card."""
    wn = (box[0] * card.sx, place_line(card, box, 0), box[2] * card.sx, int(math.ceil(box[3] * card.sy - 1e-6)))
    one = draw(np.zeros((card.h, card.w), np.uint8), card, strokes, wn)[wn[1]:wn[3], wn[0]:wn[2]]
    for dx, dy in places:
        x, y = wn[0] + dx * card.sx, place_line(card, box, dy)
        buf[y:y + one.shape[0], x:x + one.shape[1]] = one


# ------------------------------------------------------------------------- lamps: a lit pose and a dark one
# Only what a player needs is a pair (LAMPS_ in kprops.py): the rest of kart's lamps stand still on these cards.
def l_level(x, y, lit):
    s = [(rect(x - 9.5, y - 5.0, x + 9.5, y + 5.0), None, 0, 0)]
    if lit:
        return s + [(rect(x - 8, y - 3.8, x + 8, y + 3.8, 1), None, 3, 1)]
    return s + [(rect(x - 8, y - 3.8, x + 8, y + 3.8, 1), None, 1, 1), (rect(x - 7, y - 2.9, x + 7, y + 2.9), None, 0, 0)]


def dart(p, ln, wd, u=(0, -1)):
    ux, uy = u
    c = (p[0], p[1] * A)
    q = [(c[0] + ux * ln / 2, c[1] + uy * ln / 2), (c[0] - ux * ln / 2 - uy * wd / 2, c[1] - uy * ln / 2 + ux * wd / 2),
         (c[0] - ux * ln / 6, c[1] - uy * ln / 6), (c[0] - ux * ln / 2 + uy * wd / 2, c[1] - uy * ln / 2 - ux * wd / 2)]
    return [(a, b / A) for a, b in q]


def l_want(x, lit):
    q = dart((x, 111), 24, 19)
    s = [(poly(q, 2.4), None, 0, 0), (poly(q, 1.0), None, 3 if lit else 1, 1)]
    return s + ([] if lit else [(poly(q, -0.2), None, 0, 0)])


def l_part(x, lit):
    y0, y1 = k.TAPE[1] + 3, k.TAPE[3] - 3
    s = [(rect(x - 6, y0, x + 7, y1), None, 0, 0)]
    if lit:
        return s + [(rect(x - 6, y0 + 4, x + 7, y0 + 5), None, 1, 1), (rect(x - 3, y0 + 1, x + 4, y1 - 1, 1), None, 3, 1),
                    (rect(x - 1, y0 + 1, x, y1 - 1), None, 2, 0), (rect(x + 1, y0 + 1, x + 2, y1 - 1), None, 2, 0)]
    return s + [(rect(x - 1, y0 + 4, x + 2, y0 + 5), None, 1, 1)]


def l_op(i, lit):
    x, y = k.OPX, 300.5 - 11.4 * i
    w = Word(int(round(x - 5.5)), int(round(y - 2.5)), k.OPW[i])
    s = [(rect(x - 9.5, y - 5.4, x + 9.5, y + 5.4), None, 0, 0)]
    if lit:
        return s + [(rect(x - 8, y - 4.4, x + 8, y + 4.4, 1), None, 3, 1), (w, None, 0, 0)]
    return s + [(w, None, 2, 1)]


def l_prog(i, lit):
    x, y = 48, k.PRY + 1.5 + 9 * i
    s = [(rect(x - 3, y - 3, x + 4, y + 3), None, 0, 0), (rect(x - 2.6, y - 2.5, x + 2.6, y + 2.5), None, 3 if lit else 2, 1)]
    return s + ([] if lit else [(rect(x - 1.6, y - 1.5, x + 1.6, y + 1.5), None, 0, 0)])


def l_drive(lit):
    q = dart((52, 373), 16, 15, (-1, 0))
    s = [(poly(q, 1.8), None, 0, 0), (poly(q, 0.4), None, 3 if lit else 1, 1)]
    return s + ([] if lit else [(poly(q, -0.9), None, 0, 0)])


def l_drive_in(lit):
    """The same lamp's other arrow: down, in the drive's open top."""
    q = dart(k.INTO, 10, 12, (0, 1))
    s = [(poly(q, 1.4), None, 0, 0), (poly(q, 0.2), None, 3 if lit else 1, 1)]
    return s + ([] if lit else [(poly(q, -0.8), None, 0, 0)])


def tray():
    """The drive's loading tray and its mouth: flat plastic in outline under the solid shelf, the slot it slides a disk
    into black. (The shelf is a wall: walls() draws it, tray_top() the groove in it.)"""
    (x0, y0), (x1, y1) = k.TRAY
    ap = [(x1, y1), (x0, y0), (x0 + 1, y0 + 6), (k.dx1 + 7, 363), (k.dx1, 367), (x1, 367)]
    s = [(poly(ap, 1.0), None, 0, 0), (poly(ap, 0.0), None, 2, 0.5), (poly(ap, -1.2), None, 0, 0)]
    return s + [(poly([(max(x, k.CX0), y) for x, y in k.MOUTH]), None, 0, 0)] + l_drive_in(False)


def tray_top():
    (x0, y0), (x1, y1) = k.TRAY
    at = lambda u: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)                                # noqa: E731
    return [(line([at(0.16), at(0.94)], 0.85), None, 0, 0), (line([at(0.42), at(0.60)], 0.7), None, 2, 1)]


def l_boot(lit):
    w = k.E.text_mask("BOOT DISK").shape[1]
    s = [(rect(46, 429, 88, 438), None, 0, 0)]
    if lit:
        s.append((rect(47, 430, 87, 437), None, 3, 1))
    return s + [(Word(67 - w // 2, 431, "BOOT DISK"), None, 0 if lit else 2, 0 if lit else 1)]


def l_heat(i, lit):
    x, y1 = k.HX, k.HY1 - k.HCELL * i
    s = [(rect(x - 3, y1 - 9, x + 3, y1), None, 0, 0)]
    return s + [(rect(x - 3, y1 - 9, x + 3, y1 - 1), None, 2, 1)] + ([(rect(x - 2, y1 - 8, x - 1, y1 - 2), None, 3, 0)]) if lit else \
        s + [(rect(x - 1, y1 - 5, x + 1, y1 - 4), None, 1, 1)]


def star5(x, y, r0, r1):
    return [(x + (r0 if j % 2 == 0 else r1) * math.sin(math.pi * j / 5), y - (r0 if j % 2 == 0 else r1) * math.cos(math.pi * j / 5) / A) for j in range(10)]


def l_extra(lit):
    q = star5(k.CPX + 0.5, 239.6, 5.2, 2.3)
    s = [(rect(k.CPX - 7, 235, k.CPX + 8, 244), None, 0, 0), (poly(q, 0.2), None, 3 if lit else 2, 1)]
    return s + ([] if lit else [(poly(q, -1.0), None, 0, 0)])


def l_sign(lit):
    m = k.E.text_mask("640K", k.F5)
    x, y = k.NX, k.NY
    return [(rect(x - 3, y - 3, x + 2 * m.shape[1] + 3, y + 2 * m.shape[0] + 3), None, 0, 0),
            (Word(x, y, "640K", True, 2), None, 3 if lit else 2, 1 if lit else 0.5)]


def l_save(lit):
    s = [(rect(113, 576, 208, 577), None, 0, 0)]
    return s + [(rect(113, 576, 208, 577), None, 3 if lit else C1K, 1 if lit else 0.25)]


# Where the pictures that are the same at many places stand: the first one's box, and how far off the others are
AT = dict(
    level=((12, 84, 36, 94), [[32 * i, -11 * lv] for i in range(5) for lv in range(3)]),
    want=((12, 98, 36, 126), [[32 * i, 0] for i in range(5)]),
    parts=((16, 137, 32, 146), [[16 * i, 0] for i in range(9)]),
    prog=((44, 383, 52, 390), [[0, 9 * i] for i in range(5)]),
    heat=((k.HX - 5, k.HY1 - 9, k.HX + 7, k.HY1), [[0, -10 * i] for i in range(7)]),
    chip=((k.CHIPS[0][0] - 8, k.CHIPS[0][1] - 4, k.CHIPS[0][0] + 8, k.CHIPS[0][1] + 4),
          [[c[0] - k.CHIPS[0][0], c[1] - k.CHIPS[0][1]] for i, c in enumerate(k.CHIPS) if i % 8 < 7]))
# (the last column stands against the memory board's edge, 23 under its foot: three pictures of their own)


# ---- the bank: a chip in its socket, the empty socket, and the three pictures between them
def chip(cx, cy, pose):
    x0, x1, y0, y1 = cx - 8, cx + 8, cy - 3, cy + 3
    s = [(rect(x0, y0 - 1, x1, y1 + 1), None, 0, 0)]
    for i in range(x0 + 1, x1, 3):
        s += [(rect(i, y0 - 1, i + 1, y0), None, 3, 1), (rect(i, y1, i + 1, y1 + 1), None, 1, 1)]
    if pose == "in":
        s += [(rect(x0, y0, x1, y1), None, 2, 0.5), (rect(x0, y0, x1, y0 + 1), None, 3, 1), (rect(x0, y0, x0 + 1, y1), None, 3, 1),
              (rect(x0 + 1, cy - 1, x0 + 3, cy + 1), None, 0, 0)]
    return s


def loose_chip(pose, cx=0, cy=0):
    """A chip on its way out, by itself (the socket is the picture's). up: it cracks and rides up on its legs;
    tilt: over it goes; gone: what is left in the air."""
    fc, hi, lo, bk = ti("wall", 3), ti("wall", 6), ti("wall", 1), 0
    if pose == "up":
        y = cy - 3
        s = [(rect(cx - 9, y - 4, cx + 9, y + 5), bk, 0, 0)]
        for i in range(cx - 7, cx + 8, 3):
            s.append((rect(i, y + 3, i + 1, y + 6), ti("gold", 4), 3, 1))
        s += [(rect(cx - 8, y - 3, cx + 8, y + 3), fc, 2, 0.5), (rect(cx - 8, y - 3, cx + 8, y - 2), hi, 3, 1), (rect(cx - 8, y - 3, cx - 7, y + 3), hi, 3, 1),
              (rect(cx - 8, y + 2, cx + 8, y + 3), lo, 2, 0.5)]
        s.append((line([(cx + 1, y - 3), (cx - 1, y - 1), (cx + 2, y), (cx, y + 3)], 0.7), bk, 0, 0))
        return s
    if pose == "tilt":
        a = math.radians(-32)
        ca, sa = math.cos(a), math.sin(a)
        c = (cx + 2.0, cy - 6.5)

        def at(u, v):                                      # u along the chip, v across it, true units
            return (c[0] + u * ca - v * sa, c[1] + (u * sa + v * ca) / A)
        body = [at(-7.5, -3.4), at(7.5, -3.4), at(7.5, 3.4), at(-7.5, 3.4)]
        s = [(poly(body, 1.6), bk, 0, 0)]
        for u in (-6, -2, 2, 6):
            s.append((line([at(u, 3.2), at(u, 6.0)], 0.6), ti("gold", 4), 3, 1))
        s += [(poly(body), fc, 2, 0.5), (line([at(-7, -3), at(7, -3)], 0.7), hi, 3, 1), (line([at(-7, 3), at(7, 3)], 0.6), lo, None, 1)]
        s.append((line([at(0.5, -3.4), at(-1.5, -0.6), at(1.5, 0.8), at(0, 3.4)], 0.7), bk, 0, 0))
        return s
    out = []                                               # bits: two halves and a spark
    for (x, y, r) in ((-6, -9, 1.7), (4, -11.5, 1.4), (8, -5, 1.2), (-1, -5.5, 1.0)):
        out += [(circ(cx + x, cy + y, r + 1), bk, 0, 0), (circ(cx + x, cy + y, r), ti("gold", 5) if r < 1.3 else fc, 3, 1)]
    return out


# ---- keys, bar, button
def keycap(i, pose):
    x0, y0, x1, y1 = k.KEYS[i]
    dn = 2 if pose == "down" else 0
    c = "QWERTYUASDFGHJ"[i]
    s = [(rect(x0, y0, x1, y1), ti("beige", 0), 0, 0)]
    if not dn:
        s += [(rect(x0, y0, x1 - 1, y1 - 1), ti("beige", 3), 2, 0.5)]
    s += [(rect(x0 + 1, y0 + dn, x1 - 2, y1 - 3 + dn), ti("beige", 5) if not dn else ti("beige", 4), 3, 1), (rect(x0 + 1, y0 + dn, x1 - 2, y0 + 1 + dn), ti("beige", 6), 3, 1)]
    s.append((Word((x0 + x1) // 2 - 1, y0 + 2 + dn, c), ti("beige", 1), 0, 0))
    return s


def bar(pose):
    """PRESS ANY KEY. dark, lit (it waits for you), down."""
    x0, x1, y0, y1 = k.BARX[0], k.BARX[1], k.KBY + 3, k.KBY + 24
    dn, lit = 2 if pose == "down" else 0, pose != "dark"
    s = [(rect(x0, y0, x1, y1), ti("beige", 0), 0, 0)]
    if not dn:
        s += [(rect(x0, y0, x1 - 1, y1 - 1), ti("beige", 3), 2, 0.25), (rect(x0, y0, x1 - 1, y0 + 1), None, 3, 1), (rect(x0, y0, x0 + 1, y1 - 1), None, 3, 1),
              (rect(x0 + 2, y0 + 2, x1 - 3, y1 - 3), None, 0, 0)]
    s += [(rect(x0 + 3, y0 + 3 + dn, x1 - 4, y1 - 4 + dn), k.rAny, 3 if lit else 0, 1 if lit else 0)]
    if not lit:
        s += [(rect(x0 + 3, y0 + 3, x1 - 4, y1 - 4), None, 2, 1), (rect(x0 + 4, y0 + 4, x1 - 5, y1 - 5), None, 0, 0)]
    for q, x in k.BARW:
        s.append((Word(x - k.E.text_mask(q, k.F5).shape[1] // 2, y0 + 7 + dn, q, True), ti("beige", 0), 0 if lit else 3, 0 if lit else 1))
    if k.NUB:                                              # the pointing stick: it stands while the bar goes down round it
        (x, y), r = k.NUB
        s += [(circ(x, y, r + 1.6), 0, 0, 0), (circ(x, y, r), ti("red", 2), 3, 1), (circ(x - 0.6, y - 0.6, r * 0.45), ti("red", 3), 2, 1)]
    return s


def turbo(pose):
    x, y, dn = k.TBX, k.TBY, 2 if pose == "in" else 0
    w = k.E.text_mask("TURBO", k.F5).shape[1]
    s = [(rect(x, y, x + 44, y + 16), ti("chip", 0), 0, 0)]
    if dn:
        s += [(rect(x + 2, y + 3, x + 43, y + 16), k.rTu, 3, 1), (rect(x + 1, y + 1, x + 43, y + 3), 0, 0, 0)]
    else:
        s += [(rect(x + 1, y + 1, x + 43, y + 15), ti("beige", 5), 2, 1), (rect(x + 2, y + 2, x + 42, y + 14), k.rTu, 0, 0)]
    s.append((Word(x + 22 - w // 2, y + 5 + (1 if dn else 0), "TURBO", True), 0, 0 if dn else 3, 0 if dn else 1))
    return s


# --------------------------------------------------------------------------------- the picture, without a prop
def disc_floor():
    """The drive from above: turntable, rails, and the carriage where it rests (head() draws it elsewhere)."""
    x, y = k.DSK
    s = [(rect(10, 367, 44, 434), None, 0, 0), (circ(x, y, 13.4), None, 1, 1), (circ(x, y, 12.4), None, 0, 0),
         (ring(x, y, 8.2, 9.2), None, C1K, 0.5), (circ(x, y, 5.0), None, 1, 1), (circ(x, y, 3.8), None, 0, 0), (circ(x, y, 1.6), None, 3, 1)]
    return s + head(0)


HEAD_Y = (420, 417, 422, 424)                              # the carriage's top line: at rest, and the tracks it steps to


def head(n):
    """The head's carriage on its two rails, the lead screw between."""
    y = HEAD_Y[n]
    s = [(rect(10, 416, 34, 431), ti("chip", 0), 0, 0)]
    for x in (14, 27):
        s += [(rect(x, 417, x + 1, 431), ti("wall", 3), 1, 1), (rect(x + 1, 417, x + 2, 431), ti("wall", 0), None, None)]
    for j in range(418, 430, 2):
        s += [(rect(20, j, 23, j + 1), ti("gold", 2), 2, 1), (rect(20, j + 1, 23, j + 2), ti("gold", 1), None, None)]
    s += [(rect(11, y - 1, 31, min(431, y + 7)), 0, 0, 0), (rect(12, y, 30, y + 6), ti("wall", 1), 1, 1), (rect(12, y, 30, y + 1), ti("wall", 2), 3, 1),
          (rect(12, y, 13, y + 6), ti("wall", 2), None, None), (rect(12, y + 5, 30, y + 6), ti("wall", 0), None, None),
          (rect(29, y, 30, y + 6), ti("wall", 0), None, None), (rect(13, y + 1, 29, y + 5), None, 0, 0),
          (rect(20, y + 1, 23, y + 4), ti("gold", 4), 3, 1), (rect(14, y + 2, 16, y + 3), ti("wall", 4), 1, 1)]
    return s


def fan(f, n=3):
    """The fan's blades, f of n poses: a third of a blade's pitch each."""
    x, y = k.FAN
    hub = circ(x, y, 7.2)

    def blades(X, Y):
        q, th = np.hypot(X - x, Y - y * A), np.arctan2(Y - y * A, X - x)
        ph = (7 * th / (2 * math.pi) - 0.05 * q - f / float(n)) % 1
        inside = np.maximum(k.shape(k.WALLS["fan"], X, Y) + 5.6, X - 310.2)
        return np.maximum(np.maximum(np.maximum(8.6 - q, q - 25.5), inside), np.where(ph < 0.46, -1.0, 1.0))

    def well(X, Y):
        return np.maximum(k.shape(k.WALLS["fan"], X, Y) + 4.6, X - 310.2)
    bx = (278, 108, 312, 172)
    side = rect(270, 100, 310, 180)
    return [((well, bx), None, 0, 0), ((blades, bx), None, C1K, 0.25), (both(hub, side), None, 0, 0), (both(circ(x, y, 5.6), side), None, 3, 1)]


def ground(card):
    """The still picture: everything that is no prop, and every prop at rest, dark."""
    cga = card.name == "cga"
    b = reduce_art(card)
    X, Y = card.grid((0, 0, card.w, card.h))
    xw, yl = (X.astype(int), (Y / A).astype(int))
    # ---- the board is laid again: black, and its wires
    board = (E.sd_poly(X, Y, [(p[0], p[1] * A) for p in k.PORT]) > 0) & (xw >= 10) & (xw < 310) & (yl >= 41) & (yl < k.KBY - 1)
    b[board] = 0
    wires(b, card)
    d, s = E.pline_st(X, Y, [(p[0], p[1] * A) for p in k.LAUNCH])            # the start-up line: its two edges, broken
    edge = (np.abs(d - 3.0) < (0.62 if cga else 0.36)) & (np.mod(s, 11) < 7) & board & (yl > 48)
    b[edge] = 1
    for ln_, on, of in ((k.WIND, 5, 13),):                 # the wind: broken lines of air
        for kk, pts in ln_:
            for x, y, dd in pts:
                if (dd + kk * 17) % 61 < 52 and (dd + kk * 5) % of < on:
                    if cga:
                        b[y, x] = 1
                    else:
                        b[int(y * HY), 2 * x:2 * x + 2] = 1
    if cga:                                                # the bug's ground: every other hole of kart's
        m = k.CALM & (k.walkd < 11.5) & (k.xx % 10 == 2) & (k.yy % 8 == 1)
        b[m] = 1
        m = (np.abs(k.walkd - 14.6) < 0.62) & ((k.xx + 2 * k.yy) % 12 < 3)
        b[m] = 1
    else:
        for y, x in zip(*np.nonzero(k.CALM & (k.walkd < 11.5) & (k.xx % 10 == 2) & (k.yy % 8 == 1))):
            b[int(y * HY), 2 * x] = 1
        for y, x in zip(*np.nonzero((np.abs(k.walkd - 14.6) < 0.62) & ((k.xx + 2 * k.yy) % 12 < 3))):
            b[int(y * HY), 2 * x] = 1
    draw(b, card, small_parts())
    S = []
    add = S.append
    # ---- the bus: its red edge, strands every fourth line, the clamps, the marks where the ball leaves it
    add((rect(10, 11, 310, 41), None, 0, 0)), add((rect(10, 13, 310, 15), None, 2, 1))
    for y in range(18, 37, 4):
        add((rect(10, y, 310, y + 1), None, ("col", 0, 1), "col"))
    add((rect(10, 39, 310, 40), None, C1K, 0.25))
    for x in k.CARDX:
        add((rect(x - 5, 12, x + 5, 38), None, 0, 0)), add((rect(x - 4, 12, x + 4, 38), None, 1, 1)), add((rect(x - 3, 13, x + 3, 37), None, 0, 0))
        for y in range(15, 36, 4):
            add((rect(x - 1, y, x + 1, y + 2), None, 2, 1))
    for x in k.SLOTS:
        q = [(x - 7, 27), (x, 34), (x + 7, 27)]
        add((line(q, 3.4), None, 0, 0)), add((line(q, 1.5), None, 3, 1))
    add((rect(294, 11, 312, 39), None, 0, 0)), add((rect(295, 11, 310, 39), None, 1, 1)), add((rect(296, 12, 310, 38), None, 0, 0))
    for y in range(15, 36, 4):
        for x in (298, 302, 306):
            add((rect(x, y, x + 2, y + 2), None, 2, 1))
    # ---- the cage: black bays, a name to each
    add((rect(10, 45, 170, 131), None, 0, 0))
    for i, x in enumerate(k.SLOTS):
        w = k.tw(k.SLOT_NAMES[i])
        add((Word(((x - 14 if i else 10) + x + 13) // 2 - w // 2, 49, k.SLOT_NAMES[i]), None, 3, 1))
    # ---- the parts' tape
    x0, y0, x1, y1 = k.TAPE
    add((rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1), None, 0, 0))
    for y in (y0, y1 - 1):
        add((rect(x0, y, x1, y + 1), None, ("col", 0, 2), "col"))
    draw(b, card, S)
    stamps(b, card, l_level(k.SLOTS[0], 89, False), *AT["level"])
    stamps(b, card, l_want(k.SLOTS[0], False), *AT["want"])
    stamps(b, card, l_part(k.TPX[0], False), *AT["parts"])
    S.clear()
    # ---- the two displays: black glass, one line of case round it, the rest of the bezel a chequer
    for (x, y), (l_, t_, r_, d_), nm, nx in ((k.D1, (5, 7, 5, 8), "CRT", 179), (k.D2, (6, 3, 6, 8), "TERMINAL", 145)):
        box = rect(x - l_, y - t_, x + 128 + r_, y + 48 + d_, 4)
        add((grow(box, 1.0), None, 0, 0)), add((box, None, 2, 1)), add((grow(box, -1.2), None, C2K, 0.25))
        add((rect(x - 3, y - 2, x + 131, y + 50, 2), None, 0, 0))
        w = k.tw(nm)
        add((rect(nx - 3, y + 49, nx + w + 2, y + 48 + d_, 0), None, 0, 0)), add((Word(nx, y + 50 if nm == "CRT" else y + 51, nm), None, 3, 1))
    # ---- MEMORY: its name, the lines between the banks, the chips
    add((Word(21, 255, "MEMORY BOARD"), None, 1, 1))
    draw(b, card, S)
    S.clear()
    S.extend(chip(*k.CHIPS[23], "in"))
    for i in range(14, 148, 4):                            # and its gold fingers
        if math.hypot(i - k.SPK[0], (k.MB + 2 - k.SPK[1]) * A) > k.SPK_R + 4:
            add((rect(i, k.MB, i + 1, k.MB + 4), None, 2, 1))
    S.extend(l_sign(False)), S.extend(speaker("rest"))
    # ---- the processor: a black well in its rim, the die and its bond wires
    fx0, fx1 = k.fx0, k.fx1
    inner = (lambda X_, Y_: k.shape(k.WALLS["shaft"], X_, Y_) + 1.0), (182, 228, 268, 338)
    add((inner, None, 0, 0))
    for a_, b_ in k.wires[::2]:
        add((line([a_, b_], 0.5), None, 2, 0.5))
    x0, y0, x1, y1 = k.DX0, k.DY0, k.DX1, k.DY1
    add((rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1), None, 0, 0)), add((rect(x0, y0, x1, y1), None, 1, 1)), add((rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1), None, 0, 0))
    for bx0, by0, bx1, by1, kind, ramp in k.BLOCKS:
        pc, ph = dict(rom=(C2K, "chk"), ram=(("row", 0, 1), "row"), path=(("col", 0, 1), "col"), logic=(C1K, 0.5), bar=(2, 1))[kind]
        add((rect(bx0 + x0, by0 + y0, bx1 + x0, by1 + y0), None, pc, ph))
    for j in range(250, 330, 4):                           # its legs
        if not k.TOE or j <= k.SH["foot"] - k.SH["knee"] - 6:
            add((rect(fx0 - 4, j, fx0 - 1, j + 1), None, 2, 1))
        add((rect(fx1 + 1, j, fx1 + 4, j + 1), None, 2, 1))
    add((rect(k.SX0 - 1, k.SY0 - 1, k.SX1 + 1, k.SY1), None, C2K, 0.25)), add((rect(k.SX0, k.SY0, k.SX1, k.SY1), None, 0, 0))
    add((rect(k.SX0, k.SY1 - 1, k.SX1, k.SY1), None, 2, 1))
    for i in range(5):
        S.extend(l_op(i, False))
    S.extend(l_extra(False))
    # ---- the thermometer
    x, y0, y1 = k.HX, k.HY0, k.HY1
    add((rect(x - 6.4, y0 - 5, x + 6.4, y1 + 5, 4), None, 0, 0)), add((rect(x - 5.4, y0 - 4, x + 5.4, y1 + 4, 4), None, 1, 1))
    add((rect(x - 4.4, y0 - 3, x + 4.4, y1 + 3, 3), None, 0, 0)), add((Word(x + 1 - 6, y0 - 11, "HOT"), None, 3, 1))
    q = [(k.CPX - 6, 344), (k.CPX + 0.5, 338), (k.CPX + 7, 344)]           # where to hit the processor
    add((poly(q), None, 3, 1)), add((rect(k.CPX - 1, 344, k.CPX + 2, 351), None, 3, 1))
    for j in range(3):
        add((rect(k.CPX - 1, 353 + 5 * j, k.CPX + 2, 355 + 5 * j), None, 1, 0.5))
    # ---- the drive, and what is on its disks
    S.extend(disc_floor())
    add((rect(44, 366, 91, 441), None, 0, 0)), add((rect(46, 380, 88, 381), None, C1K, 0.5)), add((rect(46, 427, 88, 428), None, C1K, 0.5))
    add((Word(62, 371, "DRIVE A"), None, 3, 1))
    for i, w in enumerate(k.PROGS):
        add((Word(53, k.PRY - 1 + 9 * i, w), None, 1, 1))
    S.extend(l_drive(False)), S.extend(l_boot(False)), S.extend(tray())
    # ---- the lower board's words, its empty socket, the pad the ball waits on
    add((rect(139, 397, 183, 406), None, 0, 0)), add((Word(141, 399, "DEBUG AREA"), None, 1, 1))
    x0, y0, x1, y1 = k.SOCK
    add((rect(x0, y0, x1, y1), None, 1, 1)), add((rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1), None, 0, 0))
    for i in range(x0 + 3, x1 - 2, 3):
        for j in range(y0 + 3, y1 - 2, 3):
            if not (x0 + 7 <= i <= x1 - 8 and y0 + 6 <= j <= y1 - 8):
                add((rect(i, j, i + 1, j + 1), None, 2, 1))
    add((Word(274, 438, "MATH"), None, 1, 1)), add((Word(278, 445, "U2"), None, 1, 1))
    wt = k.WT
    add((circ(wt[0], wt[1], 10.4), None, 0, 0)), add((ring(wt[0], wt[1], 7.6, 8.8), None, 2, 1)), add((ring(wt[0], wt[1], 3.8, 5.2), None, 1, 0.5))
    add((Word(18, 504, "BIG"), None, 3, 1)), add((Word(18, 510, "RED"), None, 2, 1))
    draw(b, card, S)
    # ---- the walls over all that; then what stands in or on them
    walls(b, card)
    for n, st in (("chip", chip(*k.CHIPS[0], "in")), ("heat", l_heat(0, False)), ("prog", l_prog(0, False))):
        stamps(b, card, st, *AT[n])
    draw(b, card, chip(*k.CHIPS[7], "in") + chip(*k.CHIPS[15], "in"))
    S = tray_top() + fan(0) + [(Word(15, 440, "A"), None, 3, 1)]
    dw = [(p[0] - (2 if p[0] > 20 else 0), p[1]) for p in k.WALLS["drive foot"]["pts"]]
    S = [((lambda X_, Y_: np.maximum(k.shape(k.WALLS["drive foot"], X_, Y_) + 4.6, 10.2 - X_), (8, 430, 42, 464)), None, 0, 0)] + S
    S += switch("on") + [((lambda X_, Y_: k.shape(k.WALLS["sling"], X_, Y_) + 3.4, (58, 470, 102, 526)), None, 0, 0)] + sling("rest")
    for i in range(3):
        S += cap(i, "rest")
    # ---- the case's front, the keyboard
    x, y = k.BDX, k.BDY
    S += [(rect(x - 1, y - 1, 316, y + 16), None, 3, 1), (rect(x, y, 315, y + 15), None, 0, 0)]
    for j in range(4):
        S.append((rect(x + 2, y + 2 + 3 * j, x + 7, y + 4 + 3 * j), None, (2, 3, 2, 1)[j], (1, 0.5, 1, 0.5)[j]))
    S.append((Word(x + 9, y + 4, "OS8088", True), None, 3, 1))
    x, y = k.TBX, k.TBY
    S += [(rect(x - 2, y - 2, x + 46, y + 18), None, 3, 1), (rect(x - 1, y - 1, x + 45, y + 17), None, 0, 0)] + turbo("out")
    S += [(rect(281, 550, 291, 555), None, 0, 0), (rect(282, 551, 290, 554), None, 2, 1), (rect(281, 558, 291, 563), None, 0, 0), (rect(282, 559, 290, 562), None, 1, 0.5),
          (circ(304, 557, 7.6), None, 0, 0), (circ(304, 557, 6.2), None, 3, 1), (rect(303, 553, 305, 561), None, 0, 0)]
    x0, y0, x1, y1 = k.FDX0, k.FDY0, k.FDX1, k.FDY1
    S += [(rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1), None, 3, 1), (rect(x0, y0, x1, y1), None, 0, 0), (rect(x0 + 4, y0 + 12, x1 - 4, y0 + 13), None, 1, 1),
          (rect(x0 + 4, y0 + 16, x1 - 4, y0 + 17), None, 1, 1), (rect(x0 + 34, y0 + 5, x0 + 50, y0 + 22), None, 1, 1), (rect(x0 + 35, y0 + 6, x0 + 49, y0 + 21), None, 0, 0),
          (rect(x0 + 37, y0 + 13, x0 + 47, y0 + 15), None, 3, 1), (Word(x0 + 6, y0 + 4, "OS88"), None, 1, 1)]
    draw(b, card, S)
    S = [(rect(k.CX0, k.KBY - 1, 222, k.KBY), None, 0, 0)]
    for i in range(len(k.KEYS)):
        S += keycap(i, "up")
    S += bar("dark") + l_save(False)
    m = E.sd_poly(X, Y, [(p[0], p[1] * A) for p in k.PORT]) < 1.8       # it goes under the case's front
    front = b[m].copy()
    draw(b, card, S)
    b[m] = front
    return b


# ------------------------------------------------------------------------------- what a real CGA can be told
# (name, port 3D8h, port 3D9h, the 16-colour number of each of the picture's four). 3D8h: 08h video on, 02h
# graphics, 04h the burst off (which on an RGB monitor also swaps in cyan, red and white), 10h 640 x 200. 3D9h:
# 20h cyan and magenta or green and red, 10h the bright ones, and in its low four bits the ground in 320 x 200,
# the INK in 640 x 200. All of it is memory the same bytes long at the same place: a set is two OUTs.
SETS = [
    ("black and white", 0x1E, 0x0F, (0, 15, 15, 15)),
    ("cyan, magenta, white", 0x2A, 0x30, (0, 11, 13, 15)),
    ("green, red, yellow", 0x2A, 0x10, (0, 10, 12, 14)),
    ("cyan, red, white", 0x2E, 0x30, (0, 11, 12, 15)),
    ("BOOT: the same on blue", 0x2E, 0x31, (1, 11, 12, 15)),
    ("SAVER: the same, the dark ones", 0x2E, 0x20, (0, 3, 4, 7)),
    ("TILT: black and white, dim", 0x1E, 0x07, (0, 7, 7, 7))]
