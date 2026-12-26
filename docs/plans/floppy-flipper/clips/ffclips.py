#!/usr/bin/env python3
"""ffclips.py - the dot-matrix clips for Floppy Flipper's "Event Horizon" table.

Run it with no arguments:

    python3 docs/plans/floppy-flipper/clips/ffclips.py

It is deterministic (every random choice comes from a fixed seed), needs
numpy and Pillow and nothing else, takes a few seconds, and rewrites
everything beside itself:

    <name>.json        {"name","fps","frames","w":64,"h":24,"levels":4}
    <name>.raw         frames x 1536 bytes, one byte a dot (0-3), row-major,
                       frame 0 first - the INTERCHANGE FORMAT the encoder reads
    <name>.gif         preview: 8x8 pixels a dot, a 6x6 amber square in it
    <name>-sheet.png   contact sheet, every frame, numbered
    mono-<name>.png    the same sheet as a 1-bit card shows it: a level is a
                       dot SIZE (off, 2x2, 4x4, 6x6 of the 8x8 cell)
    CLIPS.md           one section a clip, with the measured figures

`--check DIR` also writes, into DIR (never beside the clips), each clip
thresholded at level >= 1 and level >= 2 - the "squint" test.

THE MEDIUM (FLOPPY-FLIPPER-PLAN.md section 11): 64 x 24 dots, four levels
(0 off, 1 dim, 2 mid, 3 bright), 12 frames a second. Nothing here is a
downscale of a bigger picture: every shape is computed AT 64x24 - an
ellipse is the set of dots its outline passes through, a sprite is typed
in as rows of digits, text is a 5x7 font.

THE COST IS CHANGED DOTS. The machine rewrites only the dots that differ
from the frame before, so every clip is built from things that move over a
field that does not: thin rings on black, spiral arms that are a few dozen
dots, a sprite, a word. `measure()` counts, for each frame after the
first, the dots that differ from the frame before and the ROWS that hold
at least one of them; CLIPS.md quotes the mean and the worst. Frame 0 is
counted apart, as dots lit, because what it replaces is not the clip's.

The seven clips, and the name each is written under (eight characters at
most, so "blackhole" is BLACKHOL and "singularity" is SINGULAR):

    wormhole  rings of a tunnel rushing past, then out among the stars
    blackhol  the probe spirals into the hole, is drawn out, and the dark
    lock      the probe docks into a clamp: PROBE LOCKED
    singular  the hole opens and the three locked probes light
    jackpot   a burst that uncovers the word
    launch    the probe leaves the station
    tilt      the word shakes, tears and goes out
"""

import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

W, H, LEVELS = 64, 24, 4
CX, CY = 31.5, 11.5            # the centre of the panel, in dot coordinates
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# drawing, at the target size
# ---------------------------------------------------------------------------


def blank():
    return np.zeros((H, W), np.uint8)


def put(c, x, y, v):
    """Light one dot to at least level v (max blend); off-panel is ignored."""
    x = int(round(x))
    y = int(round(y))
    if 0 <= x < W and 0 <= y < H and c[y, x] < v:
        c[y, x] = v


def setd(c, x, y, v):
    """Set one dot to exactly v."""
    x = int(round(x))
    y = int(round(y))
    if 0 <= x < W and 0 <= y < H:
        c[y, x] = v


def ring_dots(cx, cy, rx, ry):
    """The outline of an ellipse: the dots inside it that have a neighbour
    (left, right, above or below) outside it. Thin, closed and symmetric
    when the centre is - which an angle-sampled outline is not at this
    size."""
    def inside(x, y):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0
    out = set()
    for y in range(int(math.floor(cy - ry)) - 1, int(math.ceil(cy + ry)) + 2):
        if not -1 <= y <= H:
            continue
        for x in range(max(-1, int(math.floor(cx - rx)) - 1),
                       min(W, int(math.ceil(cx + rx)) + 1) + 1):
            if inside(x, y) and not (inside(x - 1, y) and inside(x + 1, y) and
                                     inside(x, y - 1) and inside(x, y + 1)):
                out.add((x, y))
    return out


def ring(c, cx, cy, rx, ry, v):
    for x, y in ring_dots(cx, cy, rx, ry):
        put(c, x, y, v)


def disc(c, cx, cy, rx, ry, v, exact=False):
    """A filled ellipse."""
    for y in range(H):
        for x in range(W):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                if exact:
                    c[y, x] = v
                elif c[y, x] < v:
                    c[y, x] = v


def line(c, x0, y0, x1, y1, v):
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        put(c, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, v)


def sprite(c, rows, x, y, exact=True):
    """Rows of characters: '.' is transparent, '0'-'3' a level. (x, y) is
    the top left dot."""
    x = int(round(x))
    y = int(round(y))
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == '.':
                continue
            if exact:
                setd(c, x + i, y + j, int(ch))
            else:
                put(c, x + i, y + j, int(ch))


# The probe: a steel sphere with a glowing band, drawn the one way a 5x5
# sprite can say that - a bright outline with a bright bar across a dim
# middle. Thresholded it is still a circle with a line through it.
PROBE5 = [".333.",
          "31113",
          "33333",
          "31113",
          ".333."]
PROBE3 = [".3.",
          "333",
          ".3."]
PROBE9 = ["..33333..",
          ".3222223.",
          "322222223",
          "311111113",
          "333333333",
          "311111113",
          "322222223",
          ".3222223.",
          "..33333.."]
# the same sphere with its band out (docked, or not yet lit)
PROBE5_OFF = [".222.",
              "2...2",
              "2...2",
              "2...2",
              ".222."]


def halo(c, x, y, w, h):
    """Blank a one-dot margin round a w x h sprite at (x, y), so a sprite
    over a busy field keeps its outline."""
    x = int(round(x))
    y = int(round(y))
    for j in range(-1, h + 1):
        for i in range(-1, w + 1):
            if (i in (-1, w)) and (j in (-1, h)):
                continue
            setd(c, x + i, y + j, 0)


def probe_rows(d):
    """The probe at any odd diameter, drawn by the rule PROBE5 and PROBE9
    were typed by: a bright outline, a bright band across the middle, a
    dim line either side of the band, and a mid fill."""
    h = d // 2
    def inside(x, y):
        return x * x + y * y <= d * d / 4.0
    rows = []
    for y in range(-h, h + 1):
        row = ""
        for x in range(-h, h + 1):
            if not inside(x, y):
                row += "."
            elif y == 0 or not (inside(x - 1, y) and inside(x + 1, y) and
                                inside(x, y - 1) and inside(x, y + 1)):
                row += "3"
            elif abs(y) == 1:
                row += "1"
            else:
                row += "2"
        rows.append(row)
    return rows


assert probe_rows(5) == PROBE5 and probe_rows(9) == PROBE9


def probe_at(c, cx, cy, d):
    """Draw the probe of diameter d centred on (cx, cy), with a dark dot
    of margin all round it."""
    cx = int(round(cx))
    cy = int(round(cy))
    h = d // 2
    for y in range(cy - h - 1, cy + h + 2):
        for x in range(cx - h - 1, cx + h + 2):
            if (x - cx) ** 2 + (y - cy) ** 2 <= (d / 2.0 + 1.1) ** 2:
                setd(c, x, y, 0)
    sprite(c, probe_rows(d), cx - h, cy - h)


FONT = {
    'A': [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    'B': ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    'C': [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    'D': ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    'E': ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    'I': [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    'J': ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    'K': ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    'L': ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    'O': [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    'P': ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    'R': ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    'T': ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    ' ': [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


def text_dots(s, x, y, tall=1):
    """The dots of a 5x7 string (6 dots a character), top left at (x, y);
    tall=2 doubles every row."""
    out = []
    for k, ch in enumerate(s):
        g = FONT[ch]
        for j, row in enumerate(g):
            for i, b in enumerate(row):
                if b == '#':
                    for t in range(tall):
                        out.append((x + 6 * k + i, y + j * tall + t))
    return out


def text_w(s):
    return 6 * len(s) - 1


class Rng:
    """A tiny fixed generator, so the clips never depend on numpy's or
    Python's random streams changing between versions."""

    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def next(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.s >> 8

    def uni(self):
        return (self.next() & 0xFFFF) / 65536.0

    def rint(self, n):
        return self.next() % n


# ---------------------------------------------------------------------------
# the clips
# ---------------------------------------------------------------------------

CLIPS = []          # (name, fps, function, title, when)


def clip(name, fps, title, when):
    def deco(fn):
        CLIPS.append((name, fps, fn, title, when))
        return fn
    return deco


@clip("wormhole", 12, "Wormhole",
      "the ball enters one wormhole and comes out of the other")
def wormhole():
    """First person down the throat. Rings are born small at the vanishing
    point every third frame and grow by a fixed ratio, so each is a thin
    outline that moves faster the nearer it is; the vanishing point wanders,
    which bends the tube. The larger rings have five gaps that turn as the
    ring comes, for the twist. The last ring is the mouth: it opens with a
    flare, bright and thick, and a field of stars glitters inside it. As
    the mouth sweeps out past the edges the probe comes by from the lower
    left, large, and swings up and away to the right on a curve, shrinking
    as it goes, to rest as the nine-dot probe among the stars."""
    CUT = 6                     # the owner's 2.5 seconds: the first six frames of
    N = 36                      # the 36 drawn are not kept (see the return)
    GROW = 1.26                 # ratio a frame
    AX = 1.7                    # the tube is wider than tall, like the panel
    BORN = [-6, -3, 0, 3, 6, 9, 12, 15, 18]
    EXIT = 21
    TWIST = True
    # the probe's way out: a curve from the lower left corner to its rest
    P0, P1, P2 = (0.0, 23.0), (34.0, 23.5), (41.0, 10.0)
    PF0, PF1 = 25, 32           # first frame it shows; frame it comes to rest
    PSIZE = (15, 15, 13, 13, 11, 11, 9, 9)
    rng = Rng(0x57A7)
    # the stars: (x, y, period, phase, big). Each one twinkles on its own
    # clock; a big one opens into a cross at its brightest.
    stars = []
    while len(stars) < 30:
        sx, sy = 1 + rng.rint(62), 1 + rng.rint(22)
        if abs(sx - P2[0]) < 8 and abs(sy - P2[1]) < 7:
            continue            # not where the probe comes to rest
        if any(abs(sx - q[0]) < 4 and abs(sy - q[1]) < 3 for q in stars):
            continue
        stars.append((sx, sy, 5 + rng.rint(4), rng.rint(8), len(stars) % 5 == 0))
    TWINKLE = (1, 1, 2, 3, 2, 1, 1, 2, 1)
    frames = []
    for f in range(N):
        c = blank()
        vx = CX + 8.0 * math.sin(2 * math.pi * f / 30.0 + 0.6)
        vy = CY + 2.5 * math.sin(2 * math.pi * f / 19.0)
        if f >= EXIT:           # the tube straightens as it ends
            k = max(0.0, 1.0 - (f - EXIT) / 6.0)
            vx = CX + (vx - CX) * k
            vy = CY + (vy - CY) * k

        def centre(r):
            k = max(0.0, 1.0 - r / 13.0)
            return CX + (vx - CX) * k, CY + (vy - CY) * k

        # the mouth, and the stars beyond it
        re = None
        if f >= EXIT:
            re = 1.2 * GROW ** (f - EXIT) * 1.06 ** max(0, f - EXIT - 4)
            ex, ey = centre(re)
            for sx, sy, per, ph, big in stars:
                if ((sx - ex) / (AX * re)) ** 2 + ((sy - ey) / re) ** 2 >= 0.72:
                    continue
                lv = TWINKLE[(f + ph) % per]
                if big:
                    lv = min(3, lv + 1)
                put(c, sx, sy, lv)
                if big and lv == 3 and TWINKLE[(f + ph) % per] == 3:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        put(c, sx + dx, sy + dy, 2)
        for b in BORN:
            age = f - b
            if age < 0:
                continue
            r = 1.6 * GROW ** age
            if re is not None and r < re + 1.5:
                continue        # the mouth has passed it
            x, y = centre(r)
            lv = 1 if r < 2.6 else (2 if r < 6.5 else 3)
            if TWIST and r >= 5.0:
                # five gaps a ring, turning as the ring comes: the rifling
                ph = b * 0.41 + age * 0.16
                for qx, qy in ring_dots(x, y, AX * r, r):
                    an = math.atan2(qy - y, (qx - x) / AX) - ph
                    if (an % (2 * math.pi / 5)) > 0.34:
                        put(c, qx, qy, lv)
            else:
                ring(c, x, y, AX * r, r, lv)
        if re is not None:
            ring(c, ex, ey, AX * re, re, 3)
            if re > 3:
                ring(c, ex, ey, AX * re - 1, re - 0.6, 3)
            # the flare as the mouth opens: light down the tube
            k = f - EXIT
            if k in (1, 2, 3):
                reach = (0, 5, 11, 15)[k]
                for i in range(1, reach + 1):
                    lv = 3 if (k < 3 and i <= reach - 3) else (2 if k < 3 else 1)
                    if k == 3 and i % 2 == 0:
                        continue
                    put(c, ex + i, ey, lv)
                    put(c, ex - i, ey, lv)
                for i in range(1, (0, 2, 3, 2)[k] + 1):
                    put(c, ex, ey + i, 2 if k < 3 else 1)
                    put(c, ex, ey - i, 2 if k < 3 else 1)
        # the probe, coming by and running on ahead
        if f >= PF0:
            u = min(1.0, (f - PF0) / float(PF1 - PF0))
            t = 1.0 - (1.0 - u) ** 1.8         # fast past us, slowing away
            px = (1 - t) ** 2 * P0[0] + 2 * t * (1 - t) * P1[0] + t * t * P2[0]
            py = (1 - t) ** 2 * P0[1] + 2 * t * (1 - t) * P1[1] + t * t * P2[1]
            probe_at(c, px, py, PSIZE[min(f - PF0, len(PSIZE) - 1)])
        frames.append(c)
    return frames[CUT:]         # 30 frames: the tunnel is 15 of them, the way out as it was


@clip("blackhol", 12, "Black hole",
      "a capture: the ball falls into the hole")
def blackhole():
    """The disk seen at a tilt: a bright rim round the dark, a still field
    of dim dust, and two spiral arms that turn over it. The probe comes in
    from the left and never stops: it is carried round the hole on one
    spiral, the way the arms turn, each pass closer than the last, with a
    short dim tail behind it. On the last half turn it is drawn out along
    that spiral into a curved thread whose head reaches the rim first and
    whose tail is wound in after it; the rim flares, the disk is pulled in,
    and it is dark."""
    N = 36
    HX, HY, AX = 41.5, 11.5, 2.0
    RIM, ROUT = 3.0, 10.8
    P0, P1, GONE = 2, 17, 24    # sphere from P0 to P1, thread until GONE
    frames = []
    ang = 0.0

    # The spiral, as a list of points with the distance along it in dots.
    # The probe is placed by DISTANCE, so its step on the panel is even.
    # It has two parts. The ORBIT: in from the left, over the top, round
    # the right and under the bottom, closing slowly. The PLUNGE: from the
    # bottom round the left side and in to the rim, falling as steeply as
    # the arms do, so the thread it is drawn into lies like a third arm.
    TH0, THB, SWEEP = math.pi + 0.25, 2.5 * math.pi, 2.7
    RB = 8.0                            # the radius where the plunge starts
    path, dist = [], [0.0]
    for i in range(3001):
        th = TH0 + (THB + SWEEP - TH0) * i / 3000.0
        if th <= THB:
            s = (th - TH0) / (THB - TH0)
            r = RB + 0.7 * (1.0 - s) + 14.0 * (1.0 - s) ** 16
        else:
            u = (th - THB) / SWEEP
            r = RB * math.exp(-math.log(RB / RIM) * u ** 1.6)
        path.append((HX + AX * r * math.cos(th), HY + r * math.sin(th)))
        if i:
            dist.append(dist[-1] + math.hypot(path[i][0] - path[i - 1][0],
                                              path[i][1] - path[i - 1][1]))
    total = dist[-1]

    def at(d):
        d = min(total, max(0.0, d))
        lo, hi = 0, len(dist) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if dist[mid] < d:
                lo = mid + 1
            else:
                hi = mid
        return path[lo]

    # Distance along the spiral at each frame: an even step while it is a
    # sphere, a little more each frame once it is being drawn out.
    wts = [1.0] * (P1 - P0) + [1.1 + 0.15 * k for k in range(GONE - P1)]
    step = total / sum(wts)
    where = [0.0]
    for w in wts:
        where.append(where[-1] + w * step)
    STRETCH = (0, 7, 14, 21, 28, 34, 34, 34)

    for f in range(N):
        c = blank()
        # how far out the disk reaches: it grows in, holds, and is swallowed
        if f < 4:
            rmax = 5.0 + 2.0 * f
        elif f <= GONE + 1:
            rmax = ROUT
        else:
            rmax = max(0.0, ROUT - 1.55 * (f - GONE - 1))
        # the dust: every dot of it stands still, so it costs nothing
        for y in range(H):
            for x in range(W):
                r = math.hypot((x - HX) / AX, y - HY)
                if RIM + 0.8 < r <= rmax and (x + 2 * y) % 4 == 0:
                    c[y, x] = 1
        ang += (2 * math.pi / 24.0) * (1.0 if f <= GONE else 1.0 + 0.3 * (f - GONE))
        for a in (0, 1):
            for i in range(160):
                s = i / 159.0
                r = RIM + 0.9 + 7.0 * s
                if r > rmax:
                    break
                th = a * math.pi - 2.1 * math.log(r / RIM) + ang
                put(c, HX + AX * r * math.cos(th), HY + r * math.sin(th),
                    3 if s < 0.35 else 2)
        # the probe
        if P0 <= f <= P1:
            d = where[f - P0]
            x, y = at(d)
            n = 16
            for i in range(n + 1):              # the tail it leaves
                back = 3.4 + 4.6 * i / n
                if d - back >= 0:
                    tx, ty = at(d - back)
                    setd(c, tx, ty, 2 if back < 6.0 else 1)
            halo(c, x - 2, y - 2, 5, 5)
            sprite(c, PROBE5, x - 2, y - 2)
        elif P1 < f < GONE:
            # drawn out along the spiral: the head runs for the rim, the
            # tail follows it round
            k = f - P1
            d0 = where[f - P0]
            d1 = min(total, d0 + STRETCH[k])
            fat = (0, 0.0, 0.32, 0.20, 0.10, 0.0, 0.0)[k]
            dots = {}
            n = int((d1 - d0) * 3) + 2
            for i in range(n + 1):
                t = i / float(n)
                x, y = at(d0 + (d1 - d0) * t)
                q = (int(round(x)), int(round(y)))
                dots[q] = 3
                if t < fat:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        dots.setdefault((q[0] + dx, q[1] + dy), 3)
            for (x, y) in dots:                 # a dark margin round it
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        setd(c, x + dx, y + dy, 0)
            if k == 1:
                x, y = at(d0)
                halo(c, x - 2, y - 2, 5, 5)
                sprite(c, PROBE5, x - 2, y - 2)
            for (x, y), lv in dots.items():
                put(c, x, y, lv)
        # the rim
        rr = RIM if f <= 30 else RIM - 0.8 * (f - 30)
        if f in (GONE, GONE + 1):               # the flare
            ring(c, HX, HY, AX * (rr + 1.0) + 0.4, rr + 1.0, 3)
        if rr > 0.4:
            disc(c, HX, HY, AX * rr + 0.4, rr, 0, exact=True)
            ring(c, HX, HY, AX * rr + 0.4, rr, 3)
        elif f < N - 1 and rr > -0.5:
            setd(c, HX, HY, 3)
        frames.append(c)
    hops = [math.hypot(at(where[i + 1])[0] - at(where[i])[0],
                       at(where[i + 1])[1] - at(where[i])[1])
            for i in range(P1 - P0)]
    blackhole.facts = [
        "the probe's step on the panel while it is a sphere (frames %d to %d): "
        "%.1f to %.1f dots a frame, mean %.1f; it was 4 to 11"
        % (P0, P1, min(hops), max(hops), sum(hops) / len(hops)),
        "the thread's tail then moves %.1f, rising to %.1f, dots a frame along "
        "the spiral (frames %d to %d); the probe is never still"
        % (wts[P1 - P0] * step, wts[-1] * step, P1 + 1, GONE - 1)]
    return frames


@clip("lock", 12, "Probe locked",
      "a lock (one, two or three): the probe stays in the hole")
def lock():
    """A clamp stands open on the left. The probe comes in from the right,
    slowing; the jaws close round it; the clamp flashes; PROBE LOCKED is
    written beside it."""
    N = 26
    BX, BY = 13, 11                     # where the probe ends up (its centre)
    upper = sorted(p for p in ring_dots(BX, BY, 6.4, 6.4) if p[1] < BY)
    lower = sorted(p for p in ring_dots(BX, BY, 6.4, 6.4) if p[1] > BY)
    t1 = text_dots("PROBE", 30, 3)
    t2 = text_dots("LOCKED", 27, 13)
    frames = []
    for f in range(N):
        c = blank()
        # the rail the jaws slide on, and the wall it is bolted to
        for y in range(1, 23):
            setd(c, 2, y, 2)
            setd(c, 0, y, 1)
        for y in (1, 6, 11, 16, 21):
            setd(c, 1, y, 1)
        off = (4, 3, 1, 0)[min(3, max(0, f - 12))] if f >= 12 else 4
        shut = f >= 15
        lv = 3 if shut else 2
        for x, y in upper:
            setd(c, x, y - off, lv)
        for x, y in lower:
            setd(c, x, y + off, lv)
        for x in range(3, 7):           # the arms from rail to jaw
            setd(c, x, BY - 1 - off, lv)
            setd(c, x, BY + 1 + off, lv)
        # the probe
        t = min(1.0, f / 11.0)
        px = BX + 57.0 * (1.0 - t) ** 2
        ipx = int(round(px))
        sprite(c, PROBE9, ipx - 4, BY - 4)
        speed = 57.0 * 2 * (1.0 - t) / 11.0
        if speed > 2.5:                 # speed lines behind it
            n = int(min(14, speed * 1.6))
            for i in range(n):
                put(c, ipx + 6 + i, BY - 3, 2 if i < n // 2 else 1)
                put(c, ipx + 7 + i, BY, 2 if i < n // 2 else 1)
                put(c, ipx + 6 + i, BY + 3, 2 if i < n // 2 else 1)
        # the clunk: ticks thrown off the clamp as it shuts
        if f in (15, 16):
            for k in range(8):
                a = math.pi / 8 + k * math.pi / 4
                r0 = 8.2 if f == 15 else 9.6
                put(c, BX + r0 * math.cos(a), BY + r0 * math.sin(a),
                    3 if f == 15 else 1)
        if shut:                        # the latch, where the jaws meet
            lamp = 3 if f % 2 == 1 or f >= 22 else 1
            setd(c, BX + 7, BY, lamp)
            setd(c, BX + 8, BY, lamp)
        # the words, wiped on from the left
        if f >= 17:
            edge = 27 + 7 * (f - 16)
            for x, y in t1 + t2:
                if x < edge:
                    setd(c, x, y, 3)
            if edge < 62:
                for y in range(3, 20):
                    put(c, edge, y, 1)  # the wipe's leading edge
        frames.append(c)
    return frames


def dim(rows, table):
    """A sprite with its levels remapped: table[level] is the new level
    ('.' drops the dot)."""
    return ["".join(ch if ch == '.' else table[int(ch)] for ch in r)
            for r in rows]


@clip("singular", 12, "Singularity",
      "the third lock: the hole opens and the final mode starts")
def singular():
    """The hole, small, with its arms turning. Its rim swells until it has
    passed the edges of the panel - the hole has opened and we are inside
    it. The three locked probes are there in the dark as ghosts, and light
    one after another."""
    N = 30
    AX = 2.0
    PX = (12, 52, 32)                   # the order they light: left, right, centre
    LIGHT = (16, 19, 22)
    ALL = 26                            # and then all three flash together
    ghost = dim(PROBE9, "..11")
    flash = dim(PROBE9, "3333")
    frames = []
    ang = 0.0
    for f in range(N):
        c = blank()
        ry = 3.0 if f < 6 else 3.0 * 1.21 ** (f - 5)
        rx = AX * ry + 0.4
        ang += 2 * math.pi / 20.0
        # the probes, inside the hole
        for k, x in enumerate(PX):
            if ((x - CX) / (rx - 5.5)) ** 2 + 0.0 > 1.0 or f < 8:
                continue                # the rim has not passed it yet
            if f < LIGHT[k]:
                sprite(c, ghost, x - 4, 7)
            elif f == LIGHT[k] or f == ALL:
                sprite(c, flash, x - 4, 7)
                for a in range(8):
                    th = a * math.pi / 4
                    for r in (6.0, 7.0):
                        put(c, x + r * math.cos(th) * 1.15, 11 + r * math.sin(th), 3)
            else:
                sprite(c, PROBE9, x - 4, 7)
                if f == LIGHT[k] + 1 or f == ALL + 1:
                    for a in range(8):
                        th = a * math.pi / 4
                        put(c, x + 8.6 * math.cos(th) * 1.15,
                            11 + 8.6 * math.sin(th), 1)
        # the arms ride on the rim and are pushed out with it
        for a in (0, 1):
            for i in range(90):
                s = i / 89.0
                r = ry + 0.9 + 4.6 * s
                th = a * math.pi - 2.1 * math.log(r / ry) + ang
                put(c, CX + AX * r * math.cos(th), CY + r * math.sin(th),
                    3 if s < 0.4 else 2)
        # the rim
        if f in (2, 4):                 # two beats before it goes
            ring(c, CX, CY, rx + 2, ry + 1, 3)
        ring(c, CX, CY, rx, ry, 3)
        if f >= 6:
            ring(c, CX, CY, rx + 1.2, ry + 0.7, 3)
        frames.append(c)
    return frames


@clip("jackpot", 12, "Jackpot", "a jackpot is collected")
def jackpot():
    """A point of light bursts. The shock ring uncovers the word as it
    passes over it, rays run out to the edges, the word blinks twice and
    stands with a few sparks round it."""
    N = 30
    AX = 1.6
    word = text_dots("JACKPOT", 11, 5, tall=2)
    wset = set(word)
    rng = Rng(0x7AC2)
    rays = []
    for k in range(14):
        a = (k + 0.2 + 0.6 * rng.uni()) * 2 * math.pi / 14
        rays.append((a, 3.0 + 1.6 * rng.uni(), 3.0 + 3.0 * rng.uni(),
                     rng.rint(3)))
    sparks = []                         # (frame it starts, x, y)
    for k in range(9):
        while True:
            x, y = 2 + rng.rint(60), 1 + rng.rint(22)
            if not (8 <= x <= 54 and 3 <= y <= 20) and \
               all(abs(x - a) + abs(y - b) > 8 for _, a, b in sparks):
                break
        sparks.append((10 + (7 * k) // 4, x, y))
    frames = []
    for f in range(N):
        c = blank()
        R = 1.5 + 2.5 * (f - 2)         # the shock ring, in rows
        if f == 0:
            setd(c, CX, CY, 3)
            setd(c, CX + 1, CY, 3)
        elif f <= 2:
            disc(c, CX + 0.5, CY, AX * 1.6 * f, 1.6 * f, 3)
        else:
            ring(c, CX + 0.5, CY, AX * R, R, 3)
            for a, v, ln, d in rays:
                r1 = 4.0 + v * (f - 3 - d)
                if r1 < 2.0:
                    continue
                r0 = max(1.0, r1 - ln)
                n = int(ln * 2) + 1
                for i in range(n + 1):
                    r = r0 + (r1 - r0) * i / n
                    if r < R + 1.0:
                        continue        # rays run ahead of the ring, not in it
                    put(c, CX + 0.5 + AX * r * math.cos(a), CY + r * math.sin(a),
                        3 if i > n * 0.55 else 2)
        # a second, fainter ring behind the word
        if 13 <= f <= 20:
            R2 = 2.0 + 2.8 * (f - 13)
            ring(c, CX + 0.5, CY, AX * R2, R2, 2)
        for f0, x, y in sparks:
            age = f - f0
            if age == 0 or age == 3:
                put(c, x, y, 2)
            elif age in (1, 2):
                put(c, x, y, 3)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    put(c, x + dx, y + dy, 3 if age == 1 else 1)
        # the word: only the part the ring has passed, and nothing over it
        if f >= 3:
            lv = 1 if f in (14, 18) else 3
            for x, y in word:
                if math.hypot((x - CX - 0.5) / AX, y - CY) < R - 1.6:
                    for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                        if (x + dx, y + dy) not in wset:
                            setd(c, x + dx, y + dy, 0)
            for x, y in word:
                if math.hypot((x - CX - 0.5) / AX, y - CY) < R - 1.6:
                    setd(c, x, y, lv)
        frames.append(c)
    return frames


STATION = ["1111112.....3.............",
           "1311112.....2.............",
           "1111112.....2.............",
           "1311112...22222...........",
           "1111112.....2.............",
           "1311112.....2.............",
           "1111112...................",
           "11111122222222222222222222",
           "1311112...................",
           "1111112...................",
           "1111112...................",
           "1111113...................",
           "1111112...................",
           "1111112...................",
           "1311112...................",
           "11111122222222222222222222",
           "1111112...................",
           "1311112....2......2.......",
           "1111112..2121212121212....",
           "1311112..2222222222222....",
           "1111112..2121212121212....",
           "1311112..2222222222222....",
           "1111112..2121212121212....",
           "1111112..................."]


@clip("launch", 12, "Launch", "a ball is served: the probe leaves the station")
def launch():
    """The station fills the left of the panel: a hull, a mast, a solar
    panel, and a bay of two rails with the probe between them. Three pairs
    of lamps count along the rails, the bay flashes, and the probe is
    thrown out to the right on a bright wake that breaks up and fades
    among the stars."""
    N = 24
    rng = Rng(0x1A7C)
    stars = []
    while len(stars) < 9:
        x, y = 30 + rng.rint(33), rng.rint(24)
        if 6 <= y <= 16 or any(abs(x - a) < 5 and abs(y - b) < 3
                               for a, b, _ in stars):
            continue
        stars.append((x, y, 1 + rng.rint(2)))
    GO = 7
    P0 = 10                             # the probe's left edge at rest
    frames = []
    for f in range(N):
        c = blank()
        for x, y, lv in stars:
            setd(c, x, y, lv)
        sprite(c, STATION, 0, 0)
        setd(c, 12, 0, 3 if (f // 3) % 2 == 0 else 1)      # the mast lamp
        for k in range(3):                                  # the count
            if 1 + 2 * k <= f < GO + 2:
                for y in (6, 8, 14, 16):
                    setd(c, 17 + 4 * k, y, 3)
        d = f - GO
        px = P0 if d < 0 else P0 + (1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 66)[min(d, 10)]
        if d in (0, 1):                 # the bay lights as it fires
            for y in range(9, 14):
                for x in range(7, px):
                    setd(c, x, y, 3 if d == 0 else 2)
        if d >= 2:                      # the wake
            for x in range(7, min(W, px)):
                back = px - x           # dots behind the probe
                lv = 3 if back < 7 else (2 if back < 18 else 1)
                if d >= 9:              # the probe has gone: break up, fade
                    lv = max(0, 2 - (d - 9) // 2)
                    if (x * 7 + d * 3) % (3 + (d - 9)) < (d - 8):
                        lv = 0
                if lv:
                    put(c, x, 11, lv)
                    if back < 4 and d < 9:
                        put(c, x, 10, 2)
                        put(c, x, 12, 2)
        if px < W + 2:
            sprite(c, PROBE5, px, 9)
        frames.append(c)
    return frames


def big_word(x0, y0):
    """TILT in block letters 10 wide and 16 tall, as a list of rows; each
    row is the list of lit columns."""
    rows = [set() for _ in range(16)]

    def rect(x, y, w, h):
        for j in range(y, y + h):
            for i in range(x, x + w):
                rows[j].add(i)
    for k in (0, 3):                    # T
        rect(x0 + 14 * k, 0, 10, 3)
        rect(x0 + 14 * k + 3, 3, 4, 13)
    rect(x0 + 14, 0, 10, 3)             # I
    rect(x0 + 14 + 3, 3, 4, 10)
    rect(x0 + 14, 13, 10, 3)
    rect(x0 + 28, 0, 4, 16)             # L
    rect(x0 + 28 + 4, 13, 6, 3)
    return rows


@clip("tilt", 12, "Tilt", "the table is tilted and the ball is lost")
def tilt():
    """The word, big. It is knocked from side to side, tears into bands
    that slide apart, loses rows, dims, and goes out."""
    N = 24
    rows = big_word(6, 4)
    rng = Rng(0x7117)
    DX = (0, 0, 2, -2, 2, -1, 2, -2, 1, -2, 1, -2, 2, -1, 1, -2, 1, 0, -1, 1, 0, 0, 0, 0)
    DY = (0, 0, 0, 1, 0, -1, 1, 0, -1, 0, 1, 0, 0, -1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0)
    frames = []
    for f in range(N):
        c = blank()
        e = max(0, f - 2)               # two frames of plain shaking first
        tear = max(0, e - 5)            # how far a band may slide
        drop = 0.0 if e < 8 else min(1.0, (e - 7) / 14.0)
        lv = 3 if e < 11 else (2 if e < 16 else 1)
        band_dx, left = 0, 0
        for j in range(16):
            if left == 0:               # a new band of rows
                left = 1 + rng.rint(4)
                band_dx = 0 if tear == 0 else \
                    (rng.rint(2 * tear + 1) - tear) // 2
            left -= 1
            gone = rng.uni() < drop
            if gone or f >= N - 1:
                continue
            y = 4 + j + DY[f]
            for x in rows[j]:
                if e >= 18 and ((x + 3 * j + f) % 5) < (e - 17):
                    continue            # what is left crumbles
                setd(c, x + DX[f] + band_dx, y, lv)
        frames.append(c)
    return frames


# clips are appended below this line

# ---------------------------------------------------------------------------
# measuring and writing
# ---------------------------------------------------------------------------


def measure(frames):
    """Changed dots and changed rows for each frame after the first."""
    dots, rows = [], []
    for a, b in zip(frames, frames[1:]):
        d = a != b
        dots.append(int(d.sum()))
        rows.append(int(d.any(axis=1).sum()))
    return dots, rows


AMBER = [(34, 14, 2), (112, 52, 4), (196, 108, 10), (255, 184, 40)]
PANEL = (12, 5, 0)
CELL = 8


def render(frame, mono=False):
    """One frame as the display shows it: 8x8 pixels a dot."""
    im = Image.new("RGB", (W * CELL, H * CELL), PANEL)
    px = im.load()
    for y in range(H):
        for x in range(W):
            v = int(frame[y, x])
            if mono:
                n = (0, 2, 4, 6)[v]
                o = (CELL - n) // 2
                col = AMBER[3]
                # an unlit dot still shows faintly, as the panel's own grid
                px[x * CELL + 3, y * CELL + 3] = AMBER[0]
            else:
                n, o, col = 6, 1, AMBER[v]
            for j in range(n):
                for i in range(n):
                    px[x * CELL + o + i, y * CELL + o + j] = col
    return im


def sheet(frames, mono=False, cols=4, thresh=None):
    pad, cap = 10, 12
    fw, fh = W * CELL, H * CELL
    rows = (len(frames) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (fw + pad), pad + rows * (fh + cap + pad)),
                   (0, 0, 0))
    dr = ImageDraw.Draw(im)
    for n, f in enumerate(frames):
        if thresh is not None:
            f = np.where(f >= thresh, 3, 0).astype(np.uint8)
        x = pad + (n % cols) * (fw + pad)
        y = pad + (n // cols) * (fh + cap + pad)
        dr.text((x, y), "%02d" % n, fill=(200, 200, 200))
        im.paste(render(f, mono), (x, y + cap))
    return im


def write_gif(path, frames, fps):
    ims = [render(f) for f in frames]
    ms = int(round(100.0 / fps)) * 10          # GIF time is in 1/100 s
    dur = [ms] * len(ims)
    dur[-1] = 900                              # a hold before it loops
    pal = ims[0].quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    ims = [i.quantize(palette=pal, dither=Image.Dither.NONE) for i in ims]
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=dur,
                loop=0, optimize=False, disposal=1)


def main(argv):
    check = None
    if len(argv) >= 3 and argv[1] == "--check":
        check = argv[2]
        os.makedirs(check, exist_ok=True)
    md = [MD_HEAD]
    table = []
    for name, fps, fn, title, when in CLIPS:
        assert name.isalnum() and name == name.lower() and len(name) <= 8, name
        frames = fn()
        for f in frames:
            assert f.shape == (H, W) and f.dtype == np.uint8 and f.max() < LEVELS
        n = len(frames)
        with open(os.path.join(HERE, name + ".raw"), "wb") as fh:
            for f in frames:
                fh.write(f.tobytes())
        with open(os.path.join(HERE, name + ".json"), "w") as fh:
            json.dump({"name": name, "fps": fps, "frames": n, "w": W, "h": H,
                       "levels": LEVELS}, fh)
            fh.write("\n")
        write_gif(os.path.join(HERE, name + ".gif"), frames, fps)
        sheet(frames).save(os.path.join(HERE, name + "-sheet.png"))
        sheet(frames, mono=True).save(os.path.join(HERE, "mono-" + name + ".png"))
        if check:
            sheet(frames, thresh=1).save(os.path.join(check, name + "-ge1.png"))
            sheet(frames, thresh=2).save(os.path.join(check, name + "-ge2.png"))
        dots, rows = measure(frames)
        tot = W * H
        st = dict(name=name, n=n, fps=fps, secs=n / fps, raw=n * tot,
                  first=int((frames[0] != 0).sum()),
                  dmean=100.0 * sum(dots) / len(dots) / tot,
                  dworst=100.0 * max(dots) / tot, dworst_at=dots.index(max(dots)) + 1,
                  rmean=sum(rows) / len(rows), rworst=max(rows),
                  last=int((frames[-1] != 0).sum()))
        st["dsum"] = sum(dots)
        table.append(st)
        print("%-9s %2d fr %2d fps %.2f s  dots mean %4.1f%% worst %4.1f%% (f%d)"
              "  rows mean %4.1f worst %2d  first %d lit  last %d lit"
              % (name, n, fps, st["secs"], st["dmean"], st["dworst"],
                 st["dworst_at"], st["rmean"], st["rworst"], st["first"],
                 st["last"]))
        md.append(md_section(st, title, when, NOTES[name], fn.__doc__,
                             getattr(fn, "facts", [])))
    md.insert(1, md_table(table))
    with open(os.path.join(HERE, "CLIPS.md"), "w") as fh:
        fh.write("\n".join(md))


MD_HEAD = """# Event Horizon: the display's clips

Seven clips for the table's 64 x 24 dot display, every frame computed by
`ffclips.py` in this directory (run it with no arguments; it rewrites every
file here, this one included, so edit the script and not this page).

- **The format** the encoder reads: `<name>.json` and `<name>.raw`, one byte
  a dot, value 0-3, row-major, frame 0 first, 1,536 bytes a frame.
- **To look at one:** `<name>.gif` plays it as the display would show it
  (the GIF clock is in hundredths, so 12 frames a second plays at 12.5),
  `<name>-sheet.png` is every frame, numbered, and `mono-<name>.png` is the
  same sheet as a 1-bit card shows it, a level being a dot size.
- **Names are eight characters at most**, so the black hole is `blackhol`
  and Singularity is `singular`.
- **Changed dots** is the count of dots that differ from the frame before,
  as a share of the 1,536; **changed rows** is how many of the 24 rows hold
  at least one of them. Both are over every frame but the first. The first
  frame is given apart, as dots lit, because what it replaces is whatever
  was on the display. *2-bit* is the clip packed four dots a byte with no
  other coding, and *dots written* is the sum of changed dots over the
  clip: what a delta coder has to carry.
- **If space runs short, drop `tilt` first** (the owner's order). The
  other six were approved as pictures; `tilt` is a word, and the text
  layer can say it.
- **The budget** asked for was a mean of about 30% of dots a frame and a
  worst frame under about 50%. Every clip is inside it. The two
  whole-screen subjects, the wormhole and the tilt, are the dearest; the
  wormhole also touches nearly every row on every frame, which no design
  that fills the panel with moving rings can avoid.
- **How they were judged:** by the owner, playing the first pass: `lock`,
  `singular`, `jackpot`, `launch` and `tilt` were approved as they were and
  are unchanged, and `wormhole` and `blackhol` went back for the second
  pass described in their sections. That second pass was judged only from
  the contact sheets, frame against frame, and from the two threshold
  sheets `--check` writes (level 1 and up, level 2 and up); nobody has
  watched it play.
"""

NOTES = {
    "wormhole": "Cut to 2.5 seconds on the owner's word (2026-12-22), the "
                "length the wormhole now holds the ball: the first six frames "
                "of the tunnel are gone and every frame kept is as it was, so "
                "the tunnel is 15 frames and the way out is untouched. "
                "The tunnel reads well, and the owner approved it. The rings are levels "
                "2 and 3 and survive either threshold, and the wandering "
                "vanishing point bends the tube. The emergence is the second "
                "pass: a flare along the tube as the mouth opens, thirty stars "
                "that each twinkle on their own clock (six of them open into "
                "crosses), and the probe coming by from the lower left at "
                "fifteen dots across and swinging up and away to the right, "
                "shrinking to the nine-dot probe, where it rests for the last "
                "four frames. On the sheet the curve and the shrinking read "
                "as depth. What the sheet cannot show: whether the probe's "
                "size steps (15, 13, 11, 9, two frames each) pop, and whether "
                "the twinkle is a glitter or a flicker. Monochrome: the same "
                "picture; the dimmest stars are single small dots.",
    "blackhol": "Reads well. The rim, the two arms and the still dust make a "
                "disk at a glance. Second pass: the probe is placed by "
                "distance along one spiral, so it moves an even step, leaves "
                "a short dim tail, and never parks. It is carried over the "
                "top and down the right side; as it rounds the bottom it is "
                "drawn out ahead of itself, and the thread lies round the "
                "left side and into the rim like a third arm, its tail "
                "speeding up until it is wound in. On the sheet the curve is "
                "plain in frames 19 to 22. What the sheet cannot show: "
                "whether a thread that appears over two frames reads as the "
                "sphere being drawn out or as something new, and whether "
                "frame 19 (a three-dot-thick lump where the sphere was) "
                "holds the eye. Monochrome: good; the dust is a fine speckle "
                "and the tail is small dots. At level 2 and up the dust and "
                "the far end of the tail are gone.",
    "lock": "The clearest of the set: a nine-dot probe, a clamp that visibly "
            "shuts, and the words. It carries its own text, so the text "
            "layer has only the lock's number to add. Monochrome: good; the "
            "open clamp (level 2) is medium dots and goes to full when it "
            "shuts.",
    "singular": "Reads as a ring that swells past the frame and three probes "
                "that light in turn, which is the event. Whether the swelling "
                "ring says \"the hole opens\" without the banner that follows "
                "it is less sure. The ghosts are level 1, so on a hard "
                "threshold at 2 the probes simply appear when they light. "
                "Its worst frame (30%) is the thick rim crossing the panel "
                "as the outer two ghosts come up. Monochrome: good.",
    "jackpot": "The word carries it, and it is the clip's own (tall 5x7 "
               "letters, bright). The burst is short: a ring and rays for "
               "eight frames, then a fainter ring behind the word and a "
               "few sparks. Frames 3 to 5, with part of the word inside a "
               "small ring, are busy. Monochrome: good; the two blinks "
               "(the word at level 1) become the word in small dots.",
    "launch": "The weakest picture and the cheapest clip. The firing reads "
              "(the count on the rails, the bay lighting, the probe on its "
              "wake); the station is a dim slab with windows, a mast and a "
              "panel, and says \"structure\" more than \"station\". The probe "
              "is five dots here against nine in `lock`. Monochrome: the "
              "hull is small dots and stays behind the rails; fine.",
    "tilt": "Reads strongly: block letters, a shake, bands tearing apart, "
            "rows dropping out, dimming, dark. It is a word and not a "
            "picture. It is the dearest per frame after the wormhole "
            "(letters three dots thick cost their edges every time they "
            "move). Monochrome: good; the dimming becomes shrinking dots.",
}


def md_table(table):
    out = ["| clip | frames | fps | seconds | raw bytes | changed dots, mean | "
           "worst | changed rows, mean | worst |",
           "|---|---|---|---|---|---|---|---|---|"]
    for st in table:
        out.append("| `%s` | %d | %d | %.2f | %s | %.1f%% | %.1f%% | %.1f | %d |"
                   % (st["name"], st["n"], st["fps"], st["secs"],
                      format(st["raw"], ","), st["dmean"], st["dworst"],
                      st["rmean"], st["rworst"]))
    tot = sum(st["raw"] for st in table)
    out.append("")
    out.append("All seven: %s bytes raw, %s packed at 2 bits a dot, %.1f "
               "seconds." % (format(tot, ","), format(tot // 4, ","),
                             sum(st["secs"] for st in table)))
    out.append("")
    return "\n".join(out)


def md_section(st, title, when, note, doc, facts):
    doc = " ".join(doc.split())
    return "\n".join([
        "## %s (`%s`)" % (title, st["name"]),
        "",
        "**Played when:** %s." % when,
        "",
        "**Shows:** %s" % doc,
        "",
        "- %d frames at %d a second: %.2f seconds" % (st["n"], st["fps"], st["secs"]),
        "- %s bytes raw (%s at 2 bits a dot); %s dots written after frame 0"
        % (format(st["raw"], ","), format(st["raw"] // 4, ","),
           format(st["dsum"], ",")),
        "- changed dots a frame: mean %.1f%% (%d dots), worst %.1f%% (%d dots, "
        "frame %d)" % (st["dmean"], round(st["dmean"] * W * H / 100.0),
                       st["dworst"], round(st["dworst"] * W * H / 100.0),
                       st["dworst_at"]),
        "- changed rows a frame: mean %.1f, worst %d of 24" % (st["rmean"],
                                                              st["rworst"]),
        "- frame 0 lights %d dots; the last frame holds %d"
        % (st["first"], st["last"])] + ["- " + x for x in facts] + [
        "",
        "**How it reads:** %s" % note,
        "",
    ])


if __name__ == "__main__":
    main(sys.argv)
