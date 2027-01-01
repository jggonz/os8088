#!/usr/bin/env python3
"""teXT Sans: the five faces of apps/text, drawn here and nowhere else.

    python3 tools/textfont.py -o apps/text/txfont.inc   write the faces
    python3 tools/textfont.py --check apps/text/txfont.inc   1 if stale
    python3 tools/textfont.py --preview DIR             PNGs (needs Pillow)

An original humanist sans. Every glyph is a few STROKES - stems and bars as
rectangles on whole pixels, curves as an elliptical pen run along superellipse
arcs, diagonals as slabs - in the pixel space of the face it is drawn for, so
a stem or a baseline is on the grid by construction and only curves, diagonals
and joins ever produce a grey. A scanline rasteriser takes exact horizontal
coverage on SUB rows a pixel. A 1bpp face thresholds the same strokes, and
ART replaces any glyph a threshold does not draw well.

The record format is described in the generated file's header.
"""
import argparse
import math
import os
import sys

SUB = 16                        # sample rows per pixel row
COLS = 20                       # canvas columns


class Face:
    def __init__(s, name, kind, planes, X, C, A, D, T, tw, th, pitch, caret,
                 space, aspect):
        s.name, s.kind, s.planes = name, kind, planes
        s.X, s.C, s.A, s.D, s.T = X, C, A, D, T     # rows over the baseline
        s.t, s.h = tw, th                           # the pen
        s.pitch, s.caret, s.space, s.aspect = pitch, caret, space, aspect
        s.rows = T + D


#              name        kind planes X  C  A  D  T   pen        pitch caret sp
FACES = [
    Face('tx_f_vga',  'v', 2, 8, 11, 12, 3, 13, 1.34, 1.0, 20, (1, 15), 4, 1.0),
    Face('tx_f_ega',  'e', 2, 6,  8,  9, 3, 10, 1.34, 1.0, 15, (1, 11), 4, 1.37),
    Face('tx_f_mono', 'm', 1, 8, 11, 12, 3, 13, 1.0, 1.0, 20, (1, 15), 4, 1.0),
    Face('tx_f_herc', 'h', 1, 6,  8,  9, 3, 10, 2.0, 1.0, 15, (1, 11), 5, 1.55),
    Face('tx_f_cga',  'c', 1, 5,  7,  7, 2,  9, 2.0, 1.0, 11, (1, 9), 4, 2.4),
]


class Canvas:
    """Strokes in, coverage out. y is up from the baseline, x right."""

    def __init__(s, f):
        s.f = f
        s.spans = {}            # sample row -> [(x0, x1)]
        s.art = {}              # (col, row) -> level, drawn over the strokes

    def _add(s, k, a, b):
        if b > a:
            s.spans.setdefault(k, []).append((a, b))

    def rect(s, x0, y0, x1, y1):
        for k in range(math.ceil(y0 * SUB - .5), math.ceil(y1 * SUB - .5)):
            s._add(k, x0, x1)

    def poly(s, pts):
        lo = min(p[1] for p in pts)
        hi = max(p[1] for p in pts)
        for k in range(math.floor(lo * SUB), math.ceil(hi * SUB) + 1):
            y = (k + .5) / SUB
            xs = []
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                if (ya <= y) != (yb <= y):
                    xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                s._add(k, a, b)

    def slab(s, xa, ya, xb, yb, w=None):
        """a diagonal w wide along x, xa/xb its LEFT edge at each end"""
        w = w or s.f.t * 1.12
        s.poly([(xa, ya), (xa + w, ya), (xb + w, yb), (xb, yb)])

    def pen(s, pts, tw=None, th=None):
        """the elliptical pen along a polyline"""
        a, b = (tw or s.f.t) / 2, (th or s.f.h) / 2
        out = []
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(xb - xa, yb - ya) * 6))
            out += [(xa + (xb - xa) * i / n, ya + (yb - ya) * i / n)
                    for i in range(n)]
        out.append(pts[-1])
        for x, y in out:
            for k in range(math.ceil((y - b) * SUB - .5),
                           math.ceil((y + b) * SUB - .5)):
                v = ((k + .5) / SUB - y) / b
                if abs(v) < 1:
                    r = a * math.sqrt(1 - v * v)
                    s._add(k, x - r, x + r)

    def put(s, art, x, top):
        """a little bitmap: '#' or 1..3 is a level; top = y of its top edge"""
        for r, row in enumerate(art.split('/')):
            for c, ch in enumerate(row):
                if ch not in ' .':
                    s.art[(x + c, top - 1 - r)] = 3 if ch == '#' else int(ch)

    def levels(s, gain=1.0):
        f = s.f
        cov = {}
        for k, sp in s.spans.items():
            row = k // SUB
            sp.sort()
            m = []
            for a, b in sp:
                if m and a <= m[-1][1]:
                    m[-1][1] = max(m[-1][1], b)
                else:
                    m.append([a, b])
            for a, b in m:
                for c in range(math.floor(a), math.ceil(b)):
                    o = min(b, c + 1) - max(a, c)
                    if o > 0:
                        cov[(c, row)] = cov.get((c, row), 0) + o / SUB
        out = {}
        for p, v in cov.items():
            if f.planes == 1:
                l = 3 if v >= .5 else 0
            else:
                l = min(3, int(v * 3 * gain + .5))
            if l:
                out[p] = l
        for p, l in s.art.items():
            out[p] = max(l, out.get(p, 0))
        return out


def arc(x0, y0, x1, y1, a0, a1, f, n=2.35):
    """centreline of the pen inside the box x0..x1, y0..y1, degrees ccw"""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0 - f.t) / 2, (y1 - y0 - f.h) / 2
    pts = []
    steps = max(6, int(abs(a1 - a0) / 6))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        c, s = math.cos(a), math.sin(a)
        pts.append((cx + rx * math.copysign(abs(c) ** (2 / n), c),
                    cy + ry * math.copysign(abs(s) ** (2 / n), s)))
    return pts


# --- the glyphs --------------------------------------------------------------
# Each takes the canvas and answers its ink width; W(...) picks that width for
# the face: 4bpp, mono, Hercules, CGA. BEAR gives the side bearings.
def W(f, aa, m, h, c):
    return {'v': aa, 'e': aa, 'm': m, 'h': h, 'c': c}[f.kind]


GL = {}


def g(*chars):
    def deco(fn):
        for ch in chars:
            GL[ch] = (lambda cv, f, fn=fn, ch=ch: fn(cv, f, ch))
        return fn
    return deco


def ring(cv, f, x0, y0, x1, y1, n=2.35):
    cv.pen(arc(x0, y0, x1, y1, 0, 360, f, n))


def arch(cv, f, x0, x1, top, bot):
    """n's shoulder and right leg, springing out of a stem at x0"""
    r = (top - bot) * .78
    cv.pen(arc(x0, top - 2 * r, x1, top, 142, 0, f))
    cv.rect(x1 - f.t, bot, x1, top - r)


@g('o')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    ring(cv, f, 0, 0, w, f.X)
    return w


@g('n', 'h')
def _(cv, f, ch):
    w = W(f, 7, 6, 8, 7)
    cv.rect(0, 0, f.t, f.X if ch == 'n' else f.A)
    arch(cv, f, 0, w, f.X, 0)
    return w


@g('m')
def _(cv, f, ch):
    w = W(f, 11, 11, 12, 11)
    mid = (w + f.t) / 2
    if f.planes == 2:
        mid = 6 + f.t - 1
    else:
        mid = math.floor(mid)
    cv.rect(0, 0, f.t, f.X)
    arch(cv, f, 0, mid, f.X, 0)
    arch(cv, f, mid - f.t, w, f.X, 0)
    return w


@g('u')
def _(cv, f, ch):
    w = W(f, 7, 6, 8, 7)
    r = f.X * .78
    cv.rect(w - f.t, 0, w, f.X)
    cv.pen(arc(0, 0, w, 2 * r, 180, 322, f))
    cv.rect(0, r, f.t, f.X)
    return w


@g('b', 'p')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    cv.rect(0, 0 if ch == 'b' else -f.D, f.t, f.A if ch == 'b' else f.X)
    ring(cv, f, 0, 0, w, f.X)
    return w


@g('d', 'q')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    cv.rect(w - f.t, 0 if ch == 'd' else -f.D, w, f.A if ch == 'd' else f.X)
    ring(cv, f, 0, 0, w, f.X)
    return w


@g('g')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    ring(cv, f, 0, 0, w, f.X)
    cv.rect(w - f.t, -f.D + 1.6, w, f.X)
    cv.pen(arc(0, -f.D, w, 1.6 * 2 - f.D + .2, 0, -128, f))
    return w


@g('c')
def _(cv, f, ch):
    w = W(f, 6, 6, 7, 6)
    cv.pen(arc(0, 0, w + .6, f.X, 48, 312, f))
    return w


@g('e')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    y = f.X // 2
    cv.pen(arc(0, 0, w, f.X, 0, 180, f))
    cv.pen(arc(0, 0, w, f.X, 180, 316 if f.X == 8 else 296, f))
    cv.rect(f.t * .5, y - 1, w, y - 1 + f.h)
    cv.rect(w - f.t, y - 1, w, y + .5)
    return w


@g('a')
def _(cv, f, ch):
    w = W(f, 6, 6, 7, 7)
    b = round(f.X * .6)
    cv.pen(arc(0, f.X - 4.4, w, f.X, 150, 0, f))
    cv.rect(w - f.t, 0, w, f.X - 2.2)
    cv.pen(arc(0, 0, w + 1, b, 90, 300, f))
    cv.rect((w + 1) / 2, b - f.h, w, b)
    return w


@g('s')
def _(cv, f, ch):
    w = W(f, 6, 6, 7, 6)
    m = f.X / 2
    cv.pen(arc(0, m - .5, w, f.X, 32, 270, f) +
           arc(0, 0, w, m + .5, 90, -148, f))
    return w


@g('i', 'l', '\xb9i')
def _(cv, f, ch):
    w = math.ceil(f.t)
    if ch == 'l':
        cv.rect(0, 0, f.t, f.A)
        # the foot that tells l from I and 1
        cv.pen(arc(0, 0, f.t + 3, 3, 200, 275, f))
        return W(f, 3, 3, 4, 4)
    cv.rect(0, 0, f.t, f.X)
    if ch == 'i':
        dot(cv, f, 0, f.X + (2 if f.X == 8 else 1))
    return w


def dot(cv, f, x, y):
    if f.kind == 'v':
        cv.put('32/32', x, y + 2)
    elif f.kind == 'e':
        cv.put('32', x, y + 1)
    elif f.kind == 'm':
        cv.put('#', x, y + 1)
    else:
        cv.put('##', x, y + 1)


@g('j')
def _(cv, f, ch):
    w = W(f, 4, 3, 4, 4)
    x = w - math.ceil(f.t)
    cv.rect(x, -f.D + 1.5, x + f.t, f.X)
    cv.pen(arc(x + f.t - 4.6, -f.D, x + f.t, -f.D + 3, 0, -90, f))
    dot(cv, f, x, f.X + (2 if f.X == 8 else 1))
    return w


@g('r')
def _(cv, f, ch):
    w = W(f, 5, 4, 6, 5)
    cv.rect(0, 0, f.t, f.X)
    r = f.X * .62
    cv.pen(arc(0, f.X - 2 * r, w + 1, f.X, 148, 62, f))
    return w


@g('f')
def _(cv, f, ch):
    w = W(f, 5, 5, 6, 6)
    x = 1
    cv.rect(x, 0, x + f.t, f.A - 2)
    cv.pen(arc(x, f.A - 4.4, x + 6, f.A, 180, 82, f))
    cv.rect(0, f.X - f.h, w, f.X)
    return w


@g('t')
def _(cv, f, ch):
    w = W(f, 5, 5, 6, 6)
    x = 1
    cv.rect(x, 2, x + f.t, f.X + (3 if f.X == 8 else 2))
    cv.pen(arc(x, 0, x + 6, 4.4, 180, 278, f))
    cv.rect(0, f.X - f.h, w, f.X)
    return w


@g('v', 'V', 'y')
def _(cv, f, ch):
    top = f.C if ch == 'V' else f.X
    w = W(f, 7, 7, 8, 8) if ch != 'V' else W(f, 9, 9, 10, 9)
    p = f.t * 1.12
    c = (w - p) / 2
    cv.slab(c, 0, 0, top)
    cv.slab(c, 0, w - p, top)
    if ch == 'y':
        k = (w - p - c) / top
        cv.slab(c - k * (f.D - .9), -f.D + .9, c, 0)
        cv.rect(c - k * f.D - 1.3, -f.D, c - k * (f.D - .9) + p * .7,
                -f.D + f.h)
    return w


@g('w', 'W')
def _(cv, f, ch):
    top = f.X if ch == 'w' else f.C
    w = W(f, 11, 11, 12, 12) if ch == 'w' else W(f, 13, 13, 15, 13)
    p = f.t * 1.08
    q = (w - p) / 4
    cv.slab(q, 0, 0, top, p)
    cv.slab(q, 0, 2 * q, top, p)
    cv.slab(3 * q, 0, 2 * q, top, p)
    cv.slab(3 * q, 0, 4 * q, top, p)
    return w


@g('x', 'X')
def _(cv, f, ch):
    top = f.X if ch == 'x' else f.C
    w = W(f, 7, 7, 8, 8) if ch == 'x' else W(f, 9, 9, 10, 9)
    p = f.t * 1.18
    cv.slab(0, 0, w - p, top, p)
    cv.slab(w - p, 0, 0, top, p)
    return w


@g('k', 'K')
def _(cv, f, ch):
    top = f.X if ch == 'k' else f.C
    w = W(f, 7, 6, 8, 7) if ch == 'k' else W(f, 8, 8, 9, 8)
    p = f.t * 1.2
    cv.rect(0, 0, f.t, f.A if ch == 'k' else f.C)
    j = top * .40
    cv.slab(f.t * .6, j, w - p - .3, top, p)
    a = .40
    xj = f.t * .6 + (w - p - .3 - f.t * .6) * .28
    cv.slab(w - p, 0, xj, j + (top - j) * .28 + .3, p)
    return w


@g('z', 'Z')
def _(cv, f, ch):
    top = f.X if ch == 'z' else f.C
    w = W(f, 6, 6, 7, 7) if ch == 'z' else W(f, 8, 8, 9, 8)
    p = f.t * 1.3
    cv.rect(0, 0, w, f.h)
    cv.rect(0, top - f.h, w, top)
    cv.slab(0, f.h * .6, w - p, top - f.h * .6, p)
    return w


# capitals
@g('H', 'I', 'L', 'E', 'F', 'T')
def _(cv, f, ch):
    w = {'H': W(f, 8, 8, 9, 8), 'I': W(f, 4, 3, 4, 4), 'L': W(f, 6, 6, 7, 7),
         'E': W(f, 7, 7, 7, 7), 'F': W(f, 6, 6, 7, 7),
         'T': W(f, 8, 7, 8, 8)}[ch]
    C, t, h = f.C, f.t, f.h
    mid = C // 2
    if ch == 'I':
        x = 1
        cv.rect(x, 0, x + t, C)
        cv.rect(0, 0, w, h)
        cv.rect(0, C - h, w, C)
        return w
    if ch == 'T':
        x = (w - 1) // 2
        cv.rect(x, 0, x + t, C)
        cv.rect(0, C - h, w, C)
        return w
    cv.rect(0, 0, t, C)
    if ch == 'H':
        cv.rect(w - t, 0, w, C)
        cv.rect(0, mid, w, mid + h)
    if ch in 'LE':
        cv.rect(0, 0, w, h)
    if ch in 'EF':
        cv.rect(0, C - h, w, C)
        cv.rect(0, mid, w - 1, mid + h)
    return w


@g('A')
def _(cv, f, ch):
    w = W(f, 9, 9, 10, 9)
    p = f.t * 1.12
    c = (w - p) / 2
    cv.slab(0, 0, c, f.C)
    cv.slab(w - p, 0, c, f.C)
    y = round(f.C * .27)
    k = c * (y + .5) / f.C
    cv.rect(k + p / 2, y, w - k - p / 2, y + f.h)
    return w


@g('M')
def _(cv, f, ch):
    w = W(f, 10, 9, 11, 10)
    p = f.t * 1.05
    cv.rect(0, 0, f.t, f.C)
    cv.rect(w - f.t, 0, w, f.C)
    c = (w - p) / 2
    lo = round(f.C * .36)
    cv.slab(c, lo, 0, f.C, p)
    cv.slab(c, lo, w - p, f.C, p)
    return w


@g('N')
def _(cv, f, ch):
    w = W(f, 8, 8, 9, 8)
    p = f.t * 1.15
    cv.rect(0, 0, f.t, f.C)
    cv.rect(w - f.t, 0, w, f.C)
    cv.slab(w - p, 0, 0, f.C, p)
    return w


@g('O', 'Q')
def _(cv, f, ch):
    w = W(f, 10, 9, 10, 9)
    ring(cv, f, 0, 0, w, f.C, 2.3)
    if ch == 'Q':
        y = -1.6 if f.D > 2 else -1.3
        cv.slab(w - f.t * 1.5, y, w * .5, f.C * .28, f.t * 1.35)
    return w


@g('C', 'G')
def _(cv, f, ch):
    w = W(f, 8, 8, 9, 8)
    if ch == 'C':
        cv.pen(arc(0, 0, w + 1.3, f.C, 48, 312, f, 2.3))
    else:
        cv.pen(arc(0, 0, w + .6, f.C, 48, 310, f, 2.3))
        y = f.C // 2 - 1
        cv.rect(w - f.t, 1, w, y + f.h)
        cv.rect(w - 4, y, w, y + f.h)
    return w


@g('D')
def _(cv, f, ch):
    w = W(f, 9, 8, 9, 8)
    cv.rect(0, 0, f.t, f.C)
    x = w * .42
    cv.rect(0, 0, x, f.h)
    cv.rect(0, f.C - f.h, x, f.C)
    cv.pen(arc(2 * x - w, 0, w, f.C, 90, -90, f, 2.3))
    return w


def lobe(cv, f, x, w, y0, y1):
    """a P/B/R bowl: bars off the stem and a half ring"""
    cv.rect(0, y0, x, y0 + f.h)
    cv.rect(0, y1 - f.h, x, y1)
    cv.pen(arc(2 * x - w, y0, w, y1, 90, -90, f))


@g('B', 'P', 'R')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    if ch == 'R':
        w = W(f, 8, 7, 9, 8)
    mid = f.C // 2
    cv.rect(0, 0, f.t, f.C)
    if ch == 'B':
        lobe(cv, f, w * .5, w - .34 * (f.planes - 1), mid, f.C)
        lobe(cv, f, w * .5, w, 0, mid + f.h)
    else:
        lo = mid - (1 if ch == 'P' and f.C > 8 else 0)
        e = w if ch == 'P' else w - 1
        lobe(cv, f, e * .5, e, lo, f.C)
        if ch == 'R':
            p = f.t * 1.15
            cv.slab(w - p, 0, w * .42, lo + .5, p)
    return w


@g('J')
def _(cv, f, ch):
    w = W(f, 5, 5, 6, 6)
    cv.rect(w - f.t, 2.5, w, f.C)
    cv.pen(arc(-1, 0, w, 5, 0, -125, f))
    return w


@g('S')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 8)
    m = f.C / 2
    i = .2 * (f.planes - 1)
    cv.pen(arc(i, m - .5, w - i, f.C, 34, 270, f) +
           arc(0, 0, w, m + .5, 90, -146, f))
    return w


@g('U')
def _(cv, f, ch):
    w = W(f, 8, 8, 9, 8)
    r = min(4, f.C * .5)
    cv.rect(0, r, f.t, f.C)
    cv.rect(w - f.t, r, w, f.C)
    cv.pen(arc(0, 0, w, 2 * r, 180, 360, f))
    return w


@g('Y')
def _(cv, f, ch):
    w = W(f, 9, 9, 10, 8)
    p = f.t * 1.12
    x = (w - 1) // 2 if f.t < 2 else (w - 2) // 2
    j = f.C * .44
    cv.rect(x, 0, x + f.t, j + .4)
    cv.slab(x, j, 0, f.C)
    cv.slab(x + f.t - p, j, w - p, f.C)
    return w


# figures: one advance, so columns of them line up
@g('0')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    ring(cv, f, 0, 0, w, f.C, 2.3)
    return w


@g('1')
def _(cv, f, ch):
    w = W(f, 5, 5, 6, 6)
    x = 2
    cv.rect(x, 0, x + f.t, f.C)
    cv.rect(0, 0, w, f.h)
    cv.slab(0, f.C - 2.4, x, f.C - .3, f.t * 1.1)
    return w


@g('2')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    r = f.C * .30
    top = arc(0, f.C - 2 * r, w - .2, f.C, 158, -18, f)
    cv.pen(top)
    x, y = top[-1]
    cv.pen([(x, y), (x - w * .2, y - f.C * .17), (f.t * .6, f.h * .9)])
    cv.rect(0, 0, w, f.h)
    return w


@g('3')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    m = f.C // 2
    cv.pen(arc(0, m, w - .3, f.C, 148, -90, f))
    cv.pen(arc(0, 0, w, m + f.h, 90, -148, f))
    cv.rect(w * .34, m, w * .55, m + f.h)
    return w


@g('4')
def _(cv, f, ch):
    w = W(f, 8, 8, 9, 8)
    x = w - 1 - math.ceil(f.t)
    y = round(f.C * .27)
    cv.rect(x, 0, x + f.t, f.C)
    cv.rect(0, y, w, y + f.h)
    cv.slab(0, y + .3, x + f.t - f.t * 1.2, f.C, f.t * 1.2)
    return w


@g('5')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    b = round(f.C * .64)
    cv.rect(0.66 * (f.planes - 1), f.C - f.h, w - 1, f.C)
    cv.rect(.66 * (f.planes - 1), b - 1, .66 * (f.planes - 1) + f.t, f.C)
    cv.pen(arc(0, 0, w, b, 128, -148, f))
    return w


@g('6', '9')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    b = round(f.C * .6)
    C = f.C
    a = arc(0, 0, w, b, 0, 360, f)
    s = arc(0, 0, w + 1.5, C, 180, 62, f, 2.2)
    if ch == '9':
        a = [(w - x, C - y) for x, y in a]
        s = [(w - x, C - y) for x, y in s]
    cv.pen(a)
    cv.pen(s)
    return w


@g('7')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    cv.rect(0, f.C - f.h, w, f.C)
    cv.slab(1.6, 0, w - f.t * 1.15, f.C - f.h * .5, f.t * 1.15)
    return w


@g('8')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    m = f.C // 2
    i = .34 * (f.planes - 1)
    ring(cv, f, i, m, w - i, f.C)
    ring(cv, f, 0, 0, w, m + f.h)
    return w


# --- accents and signs as little bitmaps, per kind of face ---------------------
# v and e share one set; m has 1px strokes; h and c 2px ones.
ACC = {
    'v': dict(acute='..23/.32.', grave='32../.23.', circ='.232./32.23',
              tilde='1331.3/3.1331', uml='32.23', ring='.33./3..3/.33.',
              macron='33333', caron='32.23/.232.'),
    'm': dict(acute='..#/.#.', grave='#../.#.', circ='..#../.#.#.',
              tilde='.##.#/#.##.', uml='#..#', ring='.#./#.#/.#.'),
    'h': dict(acute='..##/.##.', grave='##../.##.', circ='..##../##..##',
              tilde='.###.##/##.###.', uml='##.##', ring='.##./#..#/.##.'),
    'c': dict(acute='..##/.##.', grave='##../.##.', circ='..##../##..##',
              tilde='.###.##/##.###.', uml='##.##', ring='.##./#..#/.##.'),
}
ACC['e'] = dict(ACC['v'], uml='32.23', ring='.33./.33.')


def blob(cv, f, x, y):
    """a full stop's dot, y its bottom row"""
    if f.kind in 'vm':
        cv.put({'v': '##/##', 'm': '##/##'}[f.kind], x, y + 2)
    else:
        cv.put('##', x, y + 1)


def tail(cv, f, x):
    """a comma, hung from the dot at x"""
    if f.kind == 'v':
        cv.put('##/##/.3/32', x, 2)
    elif f.kind == 'm':
        cv.put('##/##/.#/#.', x, 2)
    elif f.kind == 'e':
        cv.put('##/.3/32', x, 1)
    else:
        cv.put('##/.#/#.', x, 1)


@g('.', ',', ':', ';')
def _(cv, f, ch):
    if ch in ',;':
        tail(cv, f, 0)
    else:
        blob(cv, f, 0, 0)
    if ch in ':;':
        blob(cv, f, 0, f.X - (2 if f.kind in 'vm' else 1))
    return 2


@g('!', '\xa1')
def _(cv, f, ch):
    n = 2 if f.kind in 'vm' else 1
    if ch == '!':
        cv.rect(0, 3 if n == 2 else 2, f.t, f.C)
        blob(cv, f, 0, 0)
    else:
        cv.rect(0, f.X - f.C, f.t, f.X - n - 1)
        blob(cv, f, 0, f.X - n)
    return 2


@g('?', '\xbf')
def _(cv, f, ch):
    w = W(f, 6, 6, 7, 7)
    C, b = f.C, 3 if f.X == 8 else 2
    r = C * .30
    a = arc(0, C - 2 * r, w, C, 155, -60, f)
    a += [(w / 2, b + C * .18), (w / 2, b + f.h * .4)]
    if ch == '\xbf':
        a = [(w - x, f.X - y) for x, y in a]
    cv.pen(a)
    x = math.floor(w / 2 - 1 + .5 * (w % 2))
    if f.planes == 2:
        x = 2
    blob(cv, f, x, 0 if ch == '?' else f.X - (2 if f.kind in 'vm' else 1))
    return w


@g('"', "'", '`', '\xb4')
def _(cv, f, ch):
    n = {'v': 4, 'e': 3, 'm': 4, 'h': 3, 'c': 2}[f.kind]
    if ch == '`':
        cv.put(ACC[f.kind]['grave'], 0, f.A)
        return 3
    if ch == '\xb4':
        cv.put(ACC[f.kind]['acute'], 0, f.A)
        return 3
    cv.rect(0, f.A - n, f.t, f.A)
    if ch == "'":
        return math.ceil(f.t)
    k = 3 if f.t < 2 else 4
    cv.rect(k, f.A - n, k + f.t, f.A)
    return k + math.ceil(f.t)


@g('(', ')', '[', ']', '{', '}')
def _(cv, f, ch):
    lo, hi = -min(f.D, 2), f.A
    w = W(f, 4, 3, 4, 4)
    tmp = Canvas(f)
    if ch in '()':
        tmp.pen(arc(0, lo - .6, 2 * w + 1, hi + .6, 112, 248, f, 2.1))
    elif ch in '[]':
        w = W(f, 4, 3, 4, 4)
        tmp.rect(0, lo, f.t, hi)
        tmp.rect(0, lo, w, lo + f.h)
        tmp.rect(0, hi - f.h, w, hi)
    else:
        w = W(f, 5, 5, 5, 5)
        m = (lo + hi) // 2
        tmp.rect(1, m + 1.2, 1 + f.t, hi - 1)
        tmp.rect(1, lo + 1, 1 + f.t, m - .2)
        tmp.rect(1.6, hi - f.h, w, hi)
        tmp.rect(1.6, lo, w, lo + f.h)
        tmp.rect(0, m, 1 + f.t * .5, m + f.h)
    for k, sp in tmp.spans.items():
        for a, b in sp:
            a, b = max(a, 0), min(b, w)
            if ch in ')]}':
                a, b = w - b, w - a
            cv._add(k, a, b)
    return w


@g('/', '\\', '|', '\xa6')
def _(cv, f, ch):
    lo, hi = -min(f.D, 2), f.A
    if ch in '|\xa6':
        cv.rect(0, lo, f.t, hi)
        if ch == '\xa6':
            cv.spans = {k: v for k, v in cv.spans.items()
                        if not 3 <= k // SUB <= 4}
        return math.ceil(f.t)
    w = W(f, 6, 6, 7, 7)
    a, b = (0, w - f.t) if ch == '/' else (w - f.t, 0)
    cv.slab(a, lo, b, hi, f.t)
    return w


def mid(f):
    return f.C // 2 - (1 if f.C > 7 else 0)


@g('-', '_', '=', '+', '\xad', '\xb1', '\xf7', '\xd7', '\xac', '~', '\xaf',
   '\u2017')
def _(cv, f, ch):
    w = W(f, 8, 7, 8, 8)
    y = mid(f)
    if ch in '-\xad':
        w = W(f, 5, 4, 6, 5)
        cv.rect(0, y, w, y + f.h)
    elif ch in '_\u2017':
        o = 1 if ch != '_' and f.D == 3 else 0
        cv.rect(0, -2 + o, w, -1 + o)
        if ch != '_':
            cv.rect(0, -f.D, w, -f.D + 1)
            if f.D == 2:
                cv.rect(0, 0, w, 1)
    elif ch == '\xaf':
        cv.rect(0, f.A - 1, w, f.A)
    elif ch == '=':
        k = 1
        cv.rect(0, y + k, w, y + k + f.h)
        cv.rect(0, y - (2 if f.X == 8 else 1), w,
                y - (2 if f.X == 8 else 1) + f.h)
    elif ch in '+\xb1':
        r = {'v': 3, 'm': 3, 'e': 2, 'h': 2, 'c': 1}[f.kind]
        u = 1 if ch == '\xb1' else 0
        x = (w - 1) // 2
        w = 2 * x + math.ceil(f.t)
        if f.planes == 2:
            w = 2 * x + 1
        cv.rect(0, y + u, w, y + f.h + u)
        cv.rect(x, y + u - r, x + (f.t if f.planes == 1 else 1),
                y + u + r + 1)
        if u:
            cv.rect(0, y - r - 1, w, y - r)
    elif ch == '\xf7':
        cv.rect(0, y, w, y + f.h)
        x = (w - 2) // 2
        k = 2 if f.X == 8 else 1
        cv.put('##', x, y + 1 + k + 1)
        cv.put('##', x, y - k)
    elif ch == '\xd7':
        r = f.X * .36
        w = W(f, 6, 7, 8, 7)
        cv.slab(0, y + .5 - r, w - f.t, y + .5 + r, f.t)
        cv.slab(w - f.t, y + .5 - r, 0, y + .5 + r, f.t)
    elif ch == '\xac':
        cv.rect(0, y, w, y + f.h)
        cv.rect(w - f.t, y - 2, w, y + f.h)
    else:
        a = {'v': '.1332..3/3..2331.', 'm': '.##..#/#..##.',
             'h': '.###.##/##.###.', 'c': '.###.##/##.###.'}
        a['e'] = a['v']
        cv.put(a[f.kind], 0, y + 2)
        w = W(f, 8, 6, 7, 7)
    return w


@g('<', '>', '\xab', '\xbb')
def _(cv, f, ch):
    y = mid(f) + .5
    if ch in '<>':
        w, r, n = W(f, 7, 6, 7, 7), f.X * .44, 1
    else:
        w, r, n = W(f, 4, 3, 4, 4), f.X * .32, 2
    p = f.t * 1.5 if f.planes == 2 else f.t * 1.1
    for i in range(n):
        o = i * (w if f.t < 2 else w - 0)
        a, b = (w - p, 0) if ch in '<\xab' else (0, w - p)
        cv.slab(o + b, y, o + a, y + r, p)
        cv.slab(o + a, y - r, o + b, y, p)
    return n * w


@g('#')
def _(cv, f, ch):
    w = W(f, 9, 8, 10, 9)
    C = f.C
    a = 2 if f.t < 2 else 2
    b = w - a - math.ceil(f.t) + (1 if f.planes == 2 else 0)
    t = f.t if f.planes == 1 else 1.2
    cv.rect(a, 0, a + t, C)
    cv.rect(b, 0, b + t, C)
    y0, y1 = round(C * .27), round(C * .64)
    cv.rect(0, y0, w, y0 + 1)
    cv.rect(0, y1, w, y1 + 1)
    return w


@g('$')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 8)
    C = f.C
    m = C / 2
    cv.pen(arc(.2, m - .5, w - .2, C, 34, 270, f) +
           arc(0, 0, w, m + .5, 90, -146, f))
    x = 3
    t = 1 if f.t < 2 else 2
    cv.rect(x, C, x + t, C + (1 if f.C < 11 else 1))
    cv.rect(x, -1, x + t, 0)
    if f.kind in 'vm':
        cv.rect(x, 0, x + t, C)
    return w


@g('%')
def _(cv, f, ch):
    w = W(f, 11, 11, 12, 11)
    C = f.C
    n = W(f, 5, 5, 5, 5)
    r = round(C * .5)
    ring(cv, f, 0, C - r, n, C)
    ring(cv, f, w - n, 0, w, r)
    cv.slab(2.2, 0, w - 2.2 - f.t, C, f.t * .95)
    return w


@g('&')
def _(cv, f, ch):
    w = W(f, 9, 9, 10, 9)
    C = f.C
    b = C * .56
    cv.pen(arc(1, b - .8, w - 2.4, C, -40, 228, f))
    cv.slab(w - f.t * 1.25, 0, 1.2, C * .72, f.t * 1.25)
    cv.pen(arc(0, 0, w - 1.4, b + .3, 105, 318, f))
    cv.pen([(w - 2.4, C * .16), (w - f.t * .6, C * .42)])
    return w


@g('*')
def _(cv, f, ch):
    a = {'v': '..1..3..1/.13.3.31/...333../.13.3.31/..1..3..1',
         'm': '..#../#.#.#/.###./#.#.#/..#..',
         'e': '.1.3.1/.3333./.1333/.1.3.1',
         'h': '...##.../##.##.##/.######./##.##.##/...##...',
         'c': '##.##/.###./##.##'}
    a['v'] = '...3.../31.3.13/.13331./.13331./31.3.13/...3...'
    a['e'] = '31.3.13/.13331./.13331./31.3.13'
    cv.put(a[f.kind], 0, f.C if f.kind != 'c' else f.C)
    return max(map(len, a[f.kind].split('/')))


@g('@')
def _(cv, f, ch):
    w = W(f, 13, 12, 13, 12)
    lo, hi = -2 if f.D > 2 else -1, f.C
    cv.pen(arc(0, lo, w, hi, -8, 300, f, 2.3))
    a, b = (4, w - 4) if f.t < 2 else (4, w - 3)
    y0, y1 = round(hi * .2), round(hi * .75)
    ring(cv, f, a - 1, y0, b, y1)
    cv.rect(b - f.t, y0, b, y1)
    cv.pen([(b - f.t * .5, y0 + .5), (w - 2, y0 + .5),
            (w - f.t / 2, y0 + 2)])
    return w


@g('^')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 8)
    p = f.t * 1.1
    c = (w - p) / 2
    r = f.C * .42
    cv.slab(0, f.C - r, c, f.C, p)
    cv.slab(w - p, f.C - r, c, f.C, p)
    return w


# --- CP850's upper half that is not a letter plus an accent ------------------
def scaled(cv, f, ch, x, top, big=False):
    """a small figure or letter for fractions, powers, ordinals, (c), (r)"""
    S = {
        '1': '.3/33/.3/.3/.3', '2': '33./..3/.3./3../333',
        '3': '33./..3/.3./..3/33.', '4': '3.3/3.3/333/..3/..3',
        'a': '33./..3/.33/3.3/.33', 'o': '.3./3.3/3.3/3.3/.3.',
        'C': '.33/3../3../3../.33', 'R': '33./3.3/33./3.3/3.3',
    }
    T4 = {
        '1': '.3/33/.3/.3', '2': '33./..3/.3./333', '3': '333/.33/..3/333',
        '4': '3.3/3.3/333/..3', 'a': '33./.33/3.3/.33', 'o': '.3./3.3/3.3/.3.',
        'C': '.33/3../3../.33', 'R': '33./3.3/33./3.3',
    }
    a = {'v': S, 'm': S, 'e': T4, 'h': T4, 'c': T4}[f.kind][ch]
    cv.put(a, x, top)
    return max(map(len, a.split('/')))


@g('\xb9', '\xb2', '\xb3', '\xaa', '\xba')
def _(cv, f, ch):
    return scaled(cv, f, {'\xb9': '1', '\xb2': '2', '\xb3': '3', '\xaa': 'a',
                          '\xba': 'o'}[ch], 0, f.C)


@g('\xbd', '\xbc', '\xbe')
def _(cv, f, ch):
    n, d = {'\xbd': '12', '\xbc': '14', '\xbe': '34'}[ch]
    k = {'v': 5, 'm': 5, 'e': 4, 'h': 4, 'c': 4}[f.kind]
    a = scaled(cv, f, n, 0, f.C)
    w = a + 1 + 5 + 3
    cv.slab(a, 0, w - 3 - 1.5, f.C, 1.1)
    scaled(cv, f, d, w - 3, k)
    return w


@g('\xa9', '\xae')
def _(cv, f, ch):
    w = W(f, 11, 11, 12, 11)
    save, f.t = f.t, 1.0
    ring(cv, f, 0, 0, w, f.C, 2.2)
    f.t = save
    k = {'v': 5, 'm': 5, 'e': 4, 'h': 4, 'c': 4}[f.kind]
    scaled(cv, f, 'C' if ch == '\xa9' else 'R', 4, (f.C + k) // 2)
    return w


@g('\xb0')
def _(cv, f, ch):
    a = {'v': '1331/3..3/3..3/1331', 'm': '.##./#..#/#..#/.##.',
         'e': '1331/3..3/1331', 'h': '.##./#..#/.##.', 'c': '.##./#..#/.##.'}
    cv.put(a[f.kind], 0, f.C)
    return 4


@g('\xa8', '\xb7', '\xb8', '\u25a0')
def _(cv, f, ch):
    if ch == '\xa8':
        cv.put(ACC[f.kind]['uml'], 0, f.A)
        return len(ACC[f.kind]['uml'])
    if ch == '\xb7':
        blob(cv, f, 0, mid(f))
        return 2
    if ch == '\xb8':
        cedilla(cv, f, 0)
        return 3
    cv.rect(0, 1, 6, 1 + round(6 / f.aspect))
    return 6


def cedilla(cv, f, x):
    if f.D > 2:
        cv.put({'v': '.3./.23/332', 'e': '.3./.23/332', 'm': '.#./..#/##.',
                'h': '.##/..#/###'}[f.kind], x, 0)
    else:
        cv.put('.##/##.', x, 0)


@g('\xa2')
def _(cv, f, ch):
    w = GL['c'](cv, f)
    x = 3
    t = 1 if f.t < 2 else 2
    cv.rect(x, f.X, x + t, f.X + 1)
    cv.rect(x, -1, x + t, 0)
    if f.kind in 'vm':
        cv.rect(x, -2, x + t, f.X + 2)
    return w


@g('\xa3')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 8)
    cv.rect(0, 0, w, f.h)
    cv.rect(1, 0, 1 + f.t, f.C - 2.4)
    cv.pen(arc(1, f.C - 5, w + .3, f.C, 180, 30, f))
    y = mid(f)
    cv.rect(0, y, w - 2, y + f.h)
    return w


@g('\xa5')
def _(cv, f, ch):
    w = GL['Y'](cv, f)
    y = round(f.C * .4)
    cv.rect(1, y, w - 1, y + 1)
    k = 2
    cv.rect(1, y - k, w - 1, y - k + 1)
    return w


@g('\u0192')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 8)
    cv.slab(2, -.5, 3.6, f.C - 1.5, f.t)
    cv.pen(arc(3.4, f.C - 4, 9, f.C, 165, 75, f))
    cv.pen(arc(-2, -2, 3.4, 2, -15, -100, f))
    cv.rect(1, f.X - 2, w - 1, f.X - 1)
    return w


@g('\xa4')
def _(cv, f, ch):
    w = W(f, 8, 8, 8, 8)
    hh = {'v': 8, 'm': 8, 'e': 6, 'h': 6, 'c': 5}[f.kind]
    ring(cv, f, 1, 1, w - 1, hh - 1)
    for x in (0, w - 1):
        for y in (0, hh - 1):
            cv.put('3', x, y + 1)
    return w


@g('\xa7')
def _(cv, f, ch):
    w = W(f, 6, 6, 7, 6)
    hi, lo = f.C, 0 if f.D < 3 else -1
    q = (hi - lo) / 3
    save, f.t = f.t, min(f.t, 1.34)
    ring(cv, f, 0, lo + q * .85, w, hi - q * .85)
    cv.pen(arc(.5, hi - q * 1.25, w - .5, hi, 30, 270, f))
    cv.pen(arc(.5, lo, w - .5, lo + q * 1.25, 90, -150, f))
    f.t = save
    return w


@g('\xb6')
def _(cv, f, ch):
    w = W(f, 8, 8, 9, 8)
    lo = -min(f.D, 2)
    t = 1 if f.t < 2 else 2
    for k in range(int(f.C * .45) * SUB, f.C * SUB):
        v = ((k + .5) / SUB - f.C * .725) / (f.C * .275)
        cv._add(k, 4 - 4 * math.sqrt(max(0, 1 - v * v)), 4)
    cv.rect(4 if t == 1 else 3, lo, 5, f.C)
    cv.rect(w - t, lo, w, f.C)
    cv.rect(4, f.C - 1, w, f.C)
    return w


@g('\xb5')
def _(cv, f, ch):
    w = GL['u'](cv, f)
    cv.rect(0, -f.D, f.t, f.X)
    return w


@g('\xdf')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    cv.rect(0, 0, f.t, f.A - 2)
    m = round(f.X * .62)
    cv.pen(arc(0, m - .2, w - .8, f.A, 180, -75, f))
    cv.pen(arc(w * .2, 0, w, m + .8, 90, -130, f))
    return w


@g('\xf0')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    b = f.X - (1 if f.X > 5 else 0)
    ring(cv, f, 0, 0, w, b)
    cv.pen([(w - f.t / 2, b * .5), (w - f.t * .8, b * .9),
            (w * .36, f.A - .5)])
    if f.kind in 'vm':
        cv.slab(1.4, f.A - 3.4, w - 1.8, f.A - .6, 1.6)
    else:
        cv.rect(1, f.A - 1.9 - (f.X > 5) * .1, w - 1, f.A - 1)
    return w


@g('\xfe', '\xde')
def _(cv, f, ch):
    w = W(f, 7, 7, 8, 7)
    if ch == '\xfe':
        cv.rect(0, -f.D, f.t, f.A)
        ring(cv, f, 0, 0, w, f.X)
    else:
        cv.rect(0, 0, f.t, f.C)
        k = round(f.C * .2)
        lobe(cv, f, w * .5, w, k, f.C - k)
    return w


@g('\xd0')
def _(cv, f, ch):
    tmp = Canvas(f)
    w = GL['D'](tmp, f)
    for k, sp in tmp.spans.items():
        cv.spans[k] = [(a + 1, b + 1) for a, b in sp]
    y = f.C // 2
    cv.rect(0, y, 5, y + 1)
    return w + 1


@g('\xf8', '\xd8')
def _(cv, f, ch):
    w = GL['o' if ch == '\xf8' else 'O'](cv, f)
    top = f.X if ch == '\xf8' else f.C
    cv.slab(0, -.6, w - f.t * .9, top + .6, f.t * .9)
    return w


@g('\xe6')
def _(cv, f, ch):
    a = W(f, 6, 6, 7, 7)
    GL['a'](cv, f)
    tmp = Canvas(f)
    w = GL['e'](tmp, f)
    o = a - math.ceil(f.t)
    for k, sp in tmp.spans.items():
        for p, q in sp:
            cv._add(k, p + o, q + o)
    return o + w


@g('\xc6')
def _(cv, f, ch):
    w = W(f, 12, 11, 13, 12)
    C, p = f.C, f.t * 1.12
    x = W(f, 5, 5, 6, 5)
    cv.rect(x, 0, x + f.t, C)
    cv.slab(0, 0, x - .2, C, p)
    y = round(C * .27)
    cv.rect(1.4 + y * .3, y, x, y + 1)
    for y, e in ((0, w), (C // 2, w - 1), (C - 1, w)):
        cv.rect(x, y, e, y + 1)
    return w


@g('\u25a1')                    # every box drawing character, and DEL
def _(cv, f, ch):
    w, t = W(f, 7, 7, 8, 7), 1 if f.t < 2 else 2
    for r in ((0, 0, w, 1), (0, f.C - 1, w, f.C), (0, 0, t, f.C),
              (w - t, 0, w, f.C)):
        cv.rect(*r)
    return w


# side bearings where they are not (1, 1)
BEAR = {
    'f': (0, 0), 't': (0, 0), 'r': (1, 0), 'j': (0, 1), 'v': (0, 1),
    'y': (0, 1), 'w': (0, 1), 'x': (0, 1), 'k': (1, 0), 'A': (0, 1),
    'V': (0, 1), 'W': (0, 1), 'X': (0, 1), 'Y': (0, 0), 'T': (0, 0),
    'K': (1, 0), 'J': (0, 1), 'L': (1, 0), 'F': (1, 0), 'P': (1, 0), 'z': (1, 1),
    '/': (0, 0), '\\': (0, 0), '-': (1, 1), '_': (0, 0), '\u2017': (0, 0),
    'l': (1, 0), '(': (1, 0), ')': (0, 1), '[': (1, 0), ']': (0, 1),
    '{': (0, 0), '}': (0, 0), '|': (2, 2), '\xa6': (2, 2), '.': (1, 1),
    ',': (1, 1), '!': (1, 1), "'": (1, 1), '\xa5': (0, 0), '\xd0': (0, 1),
    '\xc6': (0, 1), '\u0192': (0, 1),
}

ACCENTED = {}
for _b, _s in (('a', 'àáâãäå'), ('e', 'èéêë'), ('\xb9i', 'ìíîï'), ('n', 'ñ'),
               ('o', 'òóôõö'), ('u', 'ùúûü'), ('y', 'ýÿ'),
               ('A', 'ÀÁÂÃÄÅ'), ('E', 'ÈÉÊË'), ('I', 'ÌÍÎÏ'), ('N', 'Ñ'),
               ('O', 'ÒÓÔÕÖ'), ('U', 'ÙÚÛÜ'), ('Y', 'Ý')):
    import unicodedata as _u
    for _c in _s:
        ACCENTED[_c] = (_b, {0x300: 'grave', 0x301: 'acute', 0x302: 'circ',
                             0x303: 'tilde', 0x308: 'uml',
                             0x30a: 'ring'}[ord(_u.normalize('NFD', _c)[1])])

# ART[kind][char] = (top, 'row/row/...'): replaces the strokes, ink from x 0
ART = {k: {} for k in 'vemhc'}


def rows(text):
    """'row/row*3/...' -> the rows, a *n repeating one"""
    out = []
    for r in text.split('/'):
        r, _, n = r.partition('*')
        out += [r] * int(n or 1)
    return out


def art(kind, text):
    """lines of `char top row/row*n/...`"""
    for ln in text.strip().splitlines():
        ch, top, a = ln.split()
        ART[kind][ch] = (int(top), '/'.join(rows(a)))


art('m', """
w 8 #....#....#*2/.#..#.#..#.*4/..#.....#..*2
W 11 #.....#.....#*3/.#...#.#...#.*3/..#.#...#.#..*3/...#.....#...*2
N 11 #......#/##.....#/#.#....#*2/#..#...#*2/#...#..#*2/#....#.#/#.....##/#......#
K 11 #.....#/#....#./#...#../#..#.../#.#..../##...../#.#..../#..#.../#...#../#....#./#.....#
k 12 #.....*4/#...#./#..#../#.#.../##..../#.#.../#..#../#...#./#....#
R 11 #####../#....#.*4/#####../#..#.../#...#..*2/#....#.*2
B 11 #####../#....#.*3/######./#.....#*5/######.
Q 11 ..#####../.#.....#./#.......#*5/#....#..#/#.....#.#/.#.....#./..#####.#
& 11 ..###..../.#...#...*3/..#.#..../..##...../.#..#...#/#....#.#./#.....#../#....#.#./.####...#
% 11 .##.....#./#..#...#..*2/#..#..#.../.##..#..../.....#..../....#..##./...#..#..#*2/..#...#..#/..#....##.
X 11 #.......#/.#.....#.*2/..#...#../...#.#.../....#..../...#.#.../..#...#../.#.....#.*2/#.......#
x 8 #.....#/.#...#./..#.#../...#...*2/..#.#../.#...#./#.....#
z 8 ######/.....#/....#./...#../..#.../.#..../#...../######
v 8 #.....#*2/.#...#.*3/..#.#..*2/...#...
y 8 #.....#*2/.#...#.*3/..#.#..*2/...#...*2/..#..../##.....
\xa7 11 .####./#....#/#...../.###../#...#./#....#*2/.#...#/..###./.....#/#....#/.####.
Z 11 ########/.......#/......#./.....#..*2/....#.../...#..../..#.....*2/.#....../########
""")
art('h', """
o 6 ..####../.##..##./##....##*2/.##..##./..####..
c 6 ..####./.##..##/##.....*2/.##..##/..####.
e 6 ..####../.##..##./########/##....../.##..##./..####..
w 6 ##...##...##*2/##..####..##/.##.#..#.##./.####..####./..##....##..
W 8 ##....##....##*2/##...####...##/.##..####..##./.##.##..##.##.*2/..###....###../..##......##..
x 6 ##....##/.##..##./..####..*2/.##..##./##....##
X 8 ##......##/.##....##./..##..##../...####...*2/..##..##../.##....##./##......##
A 8 ....##..../...####.../...#..#.../..##..##..*2/.########./.##....##./##......##
N 8 ##....##/###...##/####..##/##.##.##*2/##..####/##...###/##....##
k 9 ##.....*3/##...##/##..##./####...*2/##..##./##...##
K 8 ##...##./##..##../##.##.../####....*2/##.##.../##..##../##...##.
4 8 .....##../....###../...####../..##.##../.##..##../#########/.....##..*2
\xa7 8 .#####./##...../.####../##..##./.##..##/..####./.....##/.#####.
^ 8 ...##.../..####../.##..##.
\xf0 9 .##.##./..###../.##.##./....##./.######/##...##*3/.#####.
& 8 ..####..../.##..##...*2/..####..../.####..##./##..####../##...###../.#####.##.
""")
art('c', """
a 5 .#####./.....##/.######/##...##/.######
b 7 ##.....*2/######./##...##*3/######.
d 7 .....##*2/.######/##...##*3/.######
p 5 ######./##...##*3/######./##.....*2
q 5 .######/##...##*3/.######/.....##*2
g 5 .######/##...##*3/.######/.....##/.#####.
c 5 .#####/##....*3/.#####
e 5 .#####./##...##/#######/##...../.#####.
o 5 .#####./##...##*3/.#####.
n 5 ######./##...##*4
h 7 ##.....*2/######./##...##*4
m 5 #########./##..##..##*4
u 5 ##...##*4/.######
r 5 ##.##/####./##...*3
s 5 .#####/##..../.####./....##/#####.
t 7 .##..*2/#####/.##..*3/..###
f 7 ..###/.##../#####/.##..*4
k 7 ##....*2/##..##/##.##./####../##.##./##..##
v 5 ##....##*2/.##..##./..####../...##...
w 5 ##..##..##*3/##.####.##/.###..###.
x 5 ##....##/.##..##./..####../.##..##./##....##
y 5 ##...##*4/.######/.....##/.#####.
z 5 #######/....##./..###../.##..../#######
A 7 ...##.../..####../.##..##./##....##/########/##....##*2
M 7 ##....##/###..###/########/##.##.##/##....##*3
N 7 ##....##/###...##/####..##/##.##.##/##..####/##...###/##....##
O 7 ..#####../.##...##./##.....##*3/.##...##./..#####..
Q 7 ..#####../.##...##./##.....##*2/##..##.##/.##..###./..####.##
V 7 ##....##*3/.##..##.*2/..####../...##...
W 7 ##...##...##*3/##..####..##/.##.#..#.##./.####..####./..##....##..
X 7 ##....##/.##..##./..####../...##.../..####../.##..##./##....##
K 7 ##...##/##..##./##.##../####.../##.##../##..##./##...##
Y 7 ##....##/.##..##./..####../...##...*4
R 7 ######./##...##*2/######./##.##../##..##./##...##
S 7 .######./##....##/##....../.######./......##/##....##/.######.
U 7 ##....##*6/.######.
0 7 .#####./##...##*5/.#####.
2 7 .#####./##...##/.....##/...###./.##..../##...../#######
4 7 ....###./...####./..##.##./.##..##./########/.....##.*2
7 7 #######/.....##/....##./...##../..##...*3
& 7 ..###..../.##.##.../..###..../.###.##../##..###../##...##../.####.##.
% 7 .##....##./#..#..##../.##..##.../....##..../...##..##./..##..#..#/.##....##.
C 7 .#####./##...##/##.....*3/##...##/.#####.
G 7 .#####./##...##/##...../##..###/##...##*2/.#####.
^ 7 ...##.../.##..##.
\xa7 7 .#####./##...../.####../##..##./.##..##/..####./.....##/.#####.
\xa5 7 ##....##/.##..##./..####../.######./...##.../.######./...##...
\xf0 7 ..##.##/...###./.######/##...##*3/.#####.
@ 7 .#######./##.....##/##.######/##.##..##/##.######/##......./.#######.
æ 5 .####.#####./....##...##/.###########/##..##....../.####.#####.
""".replace('.####.#####./....##...##/.###########/##..##....../.####.#####.',
            '.####.####./....##...##/.##########/##..##...../.####.#####'))


def draw(f, ch):
    """-> ({(x, row): level}, advance), x already inside the advance"""
    key = ch
    if ch == '\u0131':
        key = '\xb9i'
    bl, br = BEAR.get(ch, (1, 1))
    cv = Canvas(f)
    if ch in ART[f.kind]:
        top, art = ART[f.kind][ch]
        cv.put(art, 0, top)
        w = max(map(len, art.split('/')))
    elif ch in ACCENTED:
        base, acc = ACCENTED[ch]
        bl, br = BEAR.get(base, (1, 1))
        upper = base.isupper()
        save = f.C
        art = ACC[f.kind][acc]
        if acc == 'uml' and base == '\xb9i':
            art = '#..#' if f.t == 2 else '3.3'
        n = len(art.split('/'))
        if upper:
            f.C = f.T - 3 if f.kind != 'c' else 6
        key = base
        if base in ART[f.kind]:
            top, a = ART[f.kind][base]
            if upper:               # a row shorter, as the strokes are: one
                r = a.split('/')    # that repeats its neighbour
                k = [i for i in range(1, len(r)) if r[i] == r[i - 1]] or [2]
                del r[k[0]]
                top, a = top - 1, '/'.join(r)
            cv.put(a, 0, top)
            w = max(map(len, a.split('/')))
        else:
            w = GL[base](cv, f)
        zone = f.C if upper else f.X
        y = min(f.T, zone + n + (1 if f.T - zone > n else 0))
        aw = max(map(len, art.split('/')))
        cv.put(art, (w - aw + (acc == 'acute')) // 2, y)
        f.C = save
    elif ch in 'çÇ':
        b = 'c' if ch == 'ç' else 'C'
        if b in ART[f.kind]:
            top, a = ART[f.kind][b]
            cv.put(a, 0, top)
            w = max(map(len, a.split('/')))
        else:
            w = GL[b](cv, f)
        cedilla(cv, f, (w - 2) // 2)
    else:
        w = GL[key](cv, f)
    lv = cv.levels()
    if not lv:
        return {}, f.space
    x0 = min(x for x, _ in lv)
    x1 = max(x for x, _ in lv) + 1
    sh = bl - min(0, x0)
    adv = max(w + bl + br, x1 + sh)
    if ch in ACCENTED:              # an accent wider than its letter
        adv = max(adv, x1 + sh + 1)
    if ch in '0123456789':
        adv = W(f, 9, 9, 10, 9)
        sh = (adv - (x1 - x0) + 1) // 2 - x0
    lv = {(x + sh, y): l for (x, y), l in lv.items()}
    for (x, y) in lv:
        assert 0 <= x < adv, (f.name, ch, x, adv)
        assert -f.D <= y < f.T, (f.name, ch, y)
    assert adv <= 16, (f.name, ch, adv)
    return lv, adv


def codes():
    out = []
    for c in range(32, 256):
        ch = bytes([c]).decode('cp850')
        if ch == '\xa0':
            ch = ' '
        if c == 127 or 0x2500 <= ord(ch) <= 0x259f:
            ch = '\u25a1'
        out.append(ch)
    return out


def glyph(f, ch):
    return ({}, f.space) if ch == ' ' else draw(f, ch)


def record(f, lv):
    """the glyph's columns, as the bytes the editor ANDs into its band"""
    if not lv:
        return bytes([0])
    x0 = min(x for x, _ in lv)
    x1 = max(x for x, _ in lv)
    assert x1 - x0 < 16, f.name
    best = None
    starts = [(x0,)] if x1 - x0 < 8 else \
        [(a, b) for a in range(max(0, x1 - 15), x0 + 1)
         for b in range(x1 - 7, a + 9)]
    for st in starts:
        out = bytearray([len(st)])
        for i, sx in enumerate(st):
            end = st[i + 1] if i + 1 < len(st) else 99
            px = {(x - sx, y): l for (x, y), l in lv.items()
                  if sx <= x < min(sx + 8, end)}
            if not px:
                continue
            hi = max(y for _, y in px)
            lo = min(y for _, y in px)
            out += bytes([sx, f.T - 1 - hi, hi - lo + 1])
            for y in range(hi, lo - 1, -1):
                a = b = 0
                for x in range(8):
                    l = px.get((x, y), 0)
                    a |= (l >> 1) << (7 - x)
                    b |= (l & 1) << (7 - x)
                out.append(a ^ 255)
                if f.planes == 2:
                    out.append(b ^ 255)
        if best is None or len(out) < len(best):
            best = out
    return bytes(best)


def emit(f):
    advs, recs, ptr = [], {}, []
    for ch in codes():
        lv, adv = glyph(f, ch)
        r = record(f, lv)
        recs.setdefault(r, '%s_%d' % (f.name, len(recs)))
        ptr.append(recs[r])
        advs.append(adv)
    size = 10 + 224 + 448 + sum(map(len, recs))
    o = ['', '; %s: %d rows, %d bytes' % (f.name, f.rows, size), f.name + ':',
         '    db %d, %d, %d, %d, %d, %d' % (f.planes, f.rows, f.pitch,
                                            f.caret[0], f.caret[1], f.space),
         '    dw %s_adv, %s_ptr' % (f.name, f.name), f.name + '_adv:']
    for i in range(0, 224, 16):
        o.append('    db ' + ','.join(map(str, advs[i:i + 16])))
    o.append(f.name + '_ptr:')
    for i in range(0, 224, 8):
        o.append('    dw ' + ','.join(ptr[i:i + 8]))
    for r, lab in recs.items():
        o.append('%s: db %s' % (lab, ','.join(map(str, r))))
    return o, size


HEAD = """\
; =============================================================================
; apps/text/txfont.inc - teXT Sans, five faces. GENERATED by tools/textfont.py;
; never edited by hand (`python3 tools/textfont.py --check` holds it to that).
;
; A face: +0 db planes (2 = 4-level, 1 = 1bpp), +1 db rows, +2 db line pitch,
; +3 db caret top, +4 db caret rows, +5 db the space's advance, +6 dw the
; advances, +8 dw the glyph pointers - 224 of each, for codes 32..255 (CP850).
; A glyph: db columns (0..2), then a column: db x from the pen, db first row,
; db rows, and a row's byte pair A,B (one byte on a 1bpp face), bit 7 leftmost
; and COMPLEMENTED, 1 = paper. A is NOT the high bit of the level and B is NOT
; the low one: 0 paper, 1 light grey, 2 dark grey, 3 ink - so ANDed into a band
; of ones, A is planes 0..2 and B is plane 3 of colours 15, 7, 8 and 0.
; All of a glyph's ink is inside [0, advance).
; ============================================================================="""


def build():
    o, sizes = [HEAD], {}
    for f in FACES:
        a, sizes[f.name] = emit(f)
        o += a
    return '\n'.join(o) + '\n', sizes


# --- previews ----------------------------------------------------------------
PROSE = [
    'The quick brown fox jumps over the lazy dog. 0123456789',
    'Sphinx of black quartz, judge my vow! Pack my box with five',
    'dozen liquor jugs; how vexingly quick daft zebras jump?',
    'Writing should feel quiet. The page is white, the letters are',
    'black, and nothing else asks to be looked at. Illegal 1lI| O0o',
    '"Curves" (and \'joins\') carry the grey: minimum, illumination,',
    'rhythm & wave - a@b.com #42 $5.00 75% x*y=z [a] {b} <c> /d\\ ~^',
    'THE FIVE BOXING WIZARDS JUMP QUICKLY. HAMBURGEFONSTIV',
    'Ça été déjà vu: Übergröße, señor, naïve, Ærø, coração, það £¥¢§',
]


def preview(d):
    from PIL import Image
    os.makedirs(d, exist_ok=True)
    grey = (255, 170, 85, 0)
    for f in FACES:
        allg = codes()
        lines = PROSE + [''.join(allg[i:i + 32]) for i in range(0, 224, 32)
                         if i not in (160,)]
        im = Image.new('L', (560, f.pitch * len(lines) + 8), 255)
        for n, t in enumerate(lines):
            x = 6
            for ch in t:
                lv, adv = glyph(f, ch)
                for (c, r), l in lv.items():
                    if x + c < 560:
                        im.putpixel((x + c, 4 + n * f.pitch + f.T - 1 - r),
                                    grey[l])
                x += adv
        sx = 3 if f.kind != 'h' else 2.7
        sy = (3 if f.kind != 'h' else 2.7) * f.aspect
        k = im.resize((round(560 * sx), round(im.height * sy)), Image.NEAREST)
        half = k.height // 2
        k.crop((0, 0, k.width, half)).save('%s/%s-a.png' % (d, f.name))
        k.crop((0, half, k.width, k.height)).save('%s/%s-b.png' % (d, f.name))
        im.resize((560, round(im.height * f.aspect)), Image.LANCZOS).save(
            '%s/%s-1x.png' % (d, f.name))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('-o')
    ap.add_argument('--check', metavar='FILE')
    ap.add_argument('--preview', metavar='DIR')
    a = ap.parse_args()
    text, sizes = build()
    if a.check:
        with open(a.check, encoding='ascii') as fh:
            if fh.read() != text:
                sys.exit('textfont: %s is stale - python3 tools/textfont.py '
                         '-o %s' % (a.check, a.check))
    if a.o:
        with open(a.o, 'w', encoding='ascii') as fh:
            fh.write(text)
        for k, v in sizes.items():
            print('textfont: %s %d bytes' % (k, v))
    if a.preview:
        preview(a.preview)


if __name__ == '__main__':
    main()
