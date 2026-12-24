#!/usr/bin/env python3
"""eclips.py - the display's videos and pages for ESCAPEMENT.

    python3 docs/plans/floppy-flipper/esc/clips/eclips.py [--check DIR]

Deterministic, well under a minute, needs numpy and Pillow. It rewrites
everything beside itself: ten clips in exactly the formats ../../clips/ffclips.py
writes (<name>.json, .raw, .gif, -sheet.png, mono-<name>.png), the pages of words
and pictures (escenes.json, escenes.png, mono-escenes.png, the moving ones as
page-*.gif), reel.html (all of it at speed, in one file) and ECLIPS.md. The
drawing primitives, the renderer and the measuring are ffclips' own, imported;
the fonts and the packed sizes are tools/ffdmd.py's; the pages are packed with
tools/ffpages.py and its decoder's picture is compared with the one shown here.
None of those files is changed.

THE MEDIUM: 64 x 24 dots, four levels, 12 frames a second. A dot is two pixels
by two LINES of a 320 x 200 screen, so it is a fifth taller than wide: every
round thing here is AX = 1.2 dots wide for one high, and is round on the glass.

ONE FAMILY OF PICTURES runs through the ten:
  the tower   `stopped` and `runs` end on the same view of it: the same gable, dial
              and roofs. The sun goes down in the one and comes up in the other, and
              the birds that leave in the first come home in the second.
  the dial    one drawing of a clock face, at any size: it has stopped at seven in
              `stopped`, stands at twelve in `midnight`, falls to seven in `missed`.
  the owl     one face, at two sizes, with lids, brows and eyes that look.
  the mice    one mouse, at a gallop in `run`, on its hind legs in `gameover`.
  the wheels  one gear, any size: still, starting, or lit by a passing lantern.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.path.normpath(os.path.join(HERE, "..", ".."))
ROOT = os.path.normpath(os.path.join(FF, "..", "..", ".."))
sys.path[:0] = [os.path.join(FF, "clips"), os.path.join(ROOT, "tools")]

import numpy as np                                             # noqa: E402
from PIL import Image, ImageDraw                               # noqa: E402
import ffclips as F                                            # noqa: E402
import ffdmd                                                   # noqa: E402
import ffpages                                                 # noqa: E402
from ffclips import W, H, blank, put, setd, sprite             # noqa: E402

AX = 1.2
CLIPS = []


def clip(name, title, when, frames, fps=12):
    def deco(fn):
        CLIPS.append((name, fps, fn, title, when, frames))
        return fn
    return deco


# ---------------------------------------------------------------------------
# small tools
# ---------------------------------------------------------------------------

def box(c, x, y, w, h, v):
    """A filled rectangle, set exactly."""
    x, y, w, h = (int(round(q)) for q in (x, y, w, h))
    c[max(0, y):max(0, y + h), max(0, x):max(0, x + w)] = v


def frame(c, x, y, w, h, v, fill=None):
    if fill is not None:
        box(c, x, y, w, h, fill)
    box(c, x, y, w, 1, v)
    box(c, x, y + h - 1, w, 1, v)
    box(c, x, y, 1, h, v)
    box(c, x + w - 1, y, 1, h, v)


def small(c, s, x, y, v=3):
    """The 3 x 5 font of tools/ffdmd.py (FONT3), at any dot."""
    for k, ch in enumerate(s):
        assert ch == " " or ch in ffdmd.FONT3, "no 3x5 glyph for %r" % ch
        for j, row in enumerate(ffdmd.FONT3[ch].split("/")):
            for i in range(3):
                if row[i] == "1":
                    setd(c, x + k * 4 + i, y + j, v)


def medium(c, s, x, y, v=3):
    """The 5 x 7 font of tools/ffdmd.py (FONT_COLS), at any dot."""
    for k, ch in enumerate(s):
        assert ch == " " or any(ffdmd.glyph(ch)), "no 5x7 glyph for %r" % ch
        for j, bits in enumerate(ffdmd.glyph(ch)):
            for i in range(5):
                if bits >> (4 - i) & 1:
                    setd(c, x + k * 6 + i, y + j, v)


def line(c, x0, y0, x1, y1, v, t=1):
    """A line with a brush t dots square, set exactly."""
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    o = (t - 1) / 2.0
    for i in range(n + 1):
        x = int(math.floor(x0 + (x1 - x0) * i / n - o + .5))
        y = int(math.floor(y0 + (y1 - y0) * i / n - o + .5))
        for j in range(t):
            for k in range(t):
                setd(c, x + k, y + j, v)


def path(c, pts, v, t=1):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        line(c, ax, ay, bx, by, v, t)


def at(cx, cy, r, deg):
    """A place on a round of r dots high: 0 is twelve o'clock, on clockwise."""
    a = math.radians(deg)
    return cx + AX * r * math.sin(a), cy - r * math.cos(a)


def polar(cx, cy):
    """For every dot, how far from (cx, cy) (in rows) and which way (degrees)."""
    y, x = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = (x - cx) / AX, y - cy
    return np.hypot(dx, dy), np.degrees(np.arctan2(dx, -dy)) % 360


def disc(c, cx, cy, r, v):
    c[polar(cx, cy)[0] <= r] = v


def ring(c, cx, cy, r, v):
    """The outline of a round, a dot thick."""
    for x, y in F.ring_dots(cx, cy, AX * r, r):
        setd(c, x, y, v)


def fillpoly(c, pts, v, edge=None):
    for y in range(H):
        xs = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if (ay <= y) != (by <= y):
                xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            for x in range(max(0, int(math.ceil(a))), min(W - 1, int(math.floor(b))) + 1):
                c[y, x] = v
    if edge is not None:
        path(c, pts + pts[:1], edge)


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


# ---------------------------------------------------------------------------
# the family
# ---------------------------------------------------------------------------

BALL5 = [".333.", "32333", "33333", "33331", ".331."]
BALL7 = ["..33333..", ".3333332.", "331333322", "333333322", "333333221", ".3332221.", "..22211.."]


def ball(c, x, y, r=2):
    """The steel ball, lit from the upper left; a dark dot of margin round it."""
    x, y = int(round(x)), int(round(y))
    d, _ = polar(x, y)
    if r == 3:
        c[d <= 4.4] = 0
        sprite(c, BALL7, x - 4, y - 3)
        return
    if r == 2:
        for j in range(-3, 4):
            for i in range(-3, 4):
                if abs(i) + abs(j) < 5:
                    setd(c, x + i, y + j, 0)
        sprite(c, BALL5, x - 2, y - 2)
        return
    c[d <= r + 1.1] = 0
    c[d <= r] = 2
    ring(c, x, y, r, 3)
    c[(polar(x + r * .3, y + r * .3)[0] > r * .95) & (d <= r)] = 3
    c[(polar(x - r * .35, y - r * .35)[0] > r * 1.1) & (d <= r - .8)] = 1


def dial(c, cx, cy, r, hour, minute, lit=False, tick=2, hand=3, rim=3):
    """A clock face. hour and minute are where the hands point, in degrees; lit,
    the lamp behind it is on and everything on it is dark."""
    ink = 0 if lit else hand
    disc(c, cx, cy, r, 3 if lit else 0)
    for k in range(12):
        x, y = at(cx, cy, r - 2, 30 * k)
        setd(c, x, y, 0 if lit else (hand if k % 3 == 0 and tick > 1 else tick))
        if k % 3 == 0 and r > 7:
            x, y = at(cx, cy, r - 3, 30 * k)
            setd(c, x, y, 0 if lit else tick)
    ring(c, cx, cy, r, rim)
    if hour is not None:
        line(c, cx, cy, *at(cx, cy, r * .52, hour), ink, 2 if r > 6 else 1)
    if minute is not None:
        line(c, cx, cy, *at(cx, cy, r * .82, minute), ink)
    setd(c, cx, cy, ink)


def gear(c, cx, cy, r, teeth, turn, v=3, rim=None, spokes=4, back=None):
    """A wheel r rows to the root of its teeth. turn is in degrees."""
    d, a = polar(cx, cy)
    rim = v if rim is None else rim
    b = (a - turn) % 360
    if back is not None:
        c[d <= r + 1.6] = back
    tooth = ((b * teeth / 360.0) % 1.0) < .5
    c[(d > r - .5) & (d <= r + 1.5) & tooth] = v
    c[(d > r - 1.5) & (d <= r)] = rim
    if r > 3.4:
        s = (b % (360.0 / spokes))
        s = np.minimum(s, 360.0 / spokes - s)
        c[(d <= r - 1) & (d * np.sin(np.radians(s)) < .55) & (s < 80)] = rim
        c[d <= (1.7 if r > 5 else 1.1)] = rim
        c[d <= .5] = 0


def eye(c, cx, cy, r, lid, look=(0, 0), clock=None, iris=2, rim=3):
    """An owl's eye. lid: 0 wide, 1 shut; look: where the pupil goes, -1 to 1.
    clock: the pupil is a clock's hands, at that many degrees."""
    d, a = polar(cx, cy)
    y = np.mgrid[0:H, 0:W][0]
    c[d <= r + .4] = 0
    if lid >= 1:                                # a shut lid: the lower lashes
        m = np.zeros((H, W), bool)
        for x_, y_ in F.ring_dots(cx, cy, AX * r, r):
            if 0 <= y_ < H and 0 <= x_ < W and y_ > cy + r * .35:
                m[y_, x_] = True
        c[m] = rim
        return
    px, py = cx + look[0] * r * .42 * AX, cy + look[1] * r * .4
    c[d <= r - 1.4] = iris
    if clock is None:
        q, _ = polar(px, py)
        c[q <= r * .5] = 0
        setd(c, px - r * .2, py - r * .3, 3)
    else:
        c[d <= r - 1.4] = 0
        for k in range(12):
            x_, y_ = at(cx, cy, r - 2.6, 30 * k)
            setd(c, x_, y_, 3 if k % 3 == 0 else 2)
        line(c, cx, cy, *at(cx, cy, r * .3, 0), 3, 3)
        line(c, cx, cy, *at(cx, cy, r * .74, clock), 3)
    ring(c, cx, cy, r, rim)
    if lid > 0:                                 # the upper lid, coming down
        edge = cy - r + 2 * r * lid + .12 * r - .16 * ((np.mgrid[0:H, 0:W][1] - cx) / AX) ** 2 / r
        c[(d <= r + .4) & (y < edge)] = 0
        m = (d <= r + .4) & (y >= edge) & (y < edge + 1)
        c[m] = rim


def owl(c, cx, cy, lid=0.0, look=(0, 0), brow=0, dim=False):
    """Her face, 29 dots across and the height of the glass: tufts, brows, two
    eyes, a beak. brow lowers the brows' inner ends by so many rows."""
    hi, lo = (2, 1) if dim else (3, 2)
    # the head
    pts = [(-14, -11), (-9, -8), (-4, -7), (4, -7), (9, -8), (14, -11), (14, -2), (12, 6), (7, 11), (-7, 11), (-12, 6), (-14, -2)]
    fillpoly(c, [(cx + x, cy + y) for x, y in pts], 0)
    path(c, [(cx + x, cy + y) for x, y in pts[5:] + pts[:1]], lo)
    for s in (-1, 1):
        eye(c, cx + s * 6.5, cy, 4.6, lid, look, iris=lo, rim=hi)
        path(c, [(cx + s * 14, cy - 11), (cx + s * 8, cy - 7), (cx + s * 1, cy - 4 + brow)], hi)
        path(c, [(cx + s * 14, cy - 10), (cx + s * 8, cy - 6)], hi)
    for j, n in enumerate((1, 1, 0)):           # the beak
        box(c, cx - n, cy + 3 + j, 2 * n + 1, 1, hi)
    for x, y in ((-3, 8), (0, 9), (3, 8)):      # her breast
        setd(c, cx + x, cy + y, lo)


# the mouse at a gallop: stretched, landing, gathered, pushing off. The ear and the
# tail that streams out behind are what say mouse
MOUSE = [
    ["...........333...",
     "..........31113..",
     "....22222231113..",
     "...222222223332..",
     "222.2222222220222",
     "...22222222220223",
     "....22222222222..",
     "...22.......22..."],
    ["..........333....",
     ".........31113...",
     "....2222231113...",
     "22.2222222333222.",
     "..222222222202222",
     "....2222222202223",
     ".....2222222222..",
     "......22...22...."],
    [".........333.....",
     "........31113....",
     "....222231113....",
     "...222222333222..",
     "..22222222202222.",
     "22..222222202223.",
     ".....22222222....",
     ".......2222......"],
    ["..........333....",
     ".........31113...",
     "....2222231113...",
     "...2222222333222.",
     ".2222222222202222",
     "2...2222222202223",
     "....222222222....",
     "...22...22......."],
]
# the same mouse, from in front
FACE = ["..333......333..",
        ".31113....31113.",
        "3111113333111113",
        "3111132222311113",
        ".33322222222333.",
        "...2222222222...",
        "...2332222332...",
        "...2332222332...",
        "1.1.22222222.1.1",
        ".1.1.223322.1.1.",
        "......2222......"]


# ---------------------------------------------------------------------------
# the tower at a distance: what `stopped` and `runs` both show
# ---------------------------------------------------------------------------
TX, TY, TR = 32, 13, 7.4                        # its dial
ROOFS = [(0, 4, 18), (4, 9, 20), (9, 13, 19), (13, 16, 16), (16, 19, 20), (45, 50, 19), (50, 53, 15), (53, 59, 18), (59, 64, 20)]
WINDOWS = [(6, 18), (2, 21), (10, 21), (16, 22), (51, 17), (55, 20), (61, 22), (47, 21)]
BIRD = [["3...3", ".3.3.", "..3.."], ["..3..", ".333.", "3...3"]]


def tower(c, hour, minute, lit, windows=0, sun=None, wall=1):
    """The view: a sun or none behind, the roofs, the gable, the dial."""
    if sun:
        x, y, r, rays = sun
        d, a = polar(x, y)
        if rays:
            m = (d > r + 2) & (d < r + 2 + rays) & (np.abs((a + 11.25) % 22.5 - 11.25) * d * math.pi / 180 < .55)
            c[m] = 1
        c[d <= r] = 2
        ring(c, x, y, r, 3)
    for x0, x1, y in ROOFS:
        box(c, x0, y, x1 - x0, H - y, wall)
        setd(c, (x0 + x1) // 2, y - 1, wall)
    for k, (x, y) in enumerate(WINDOWS):
        setd(c, x, y, 3 if k < windows else 0)
    # the gable: walls, roof, and the dial in it
    fillpoly(c, [(19, 7), (32, -1), (45, 7), (45, 24), (19, 24)], 0)
    path(c, [(17, 8), (31, 0), (33, 0), (47, 8)], 3 if lit else 2)
    path(c, [(19, 8), (19, 24)], 2), path(c, [(45, 8), (45, 24)], 2)
    dial(c, TX, TY, TR, hour, minute, lit, tick=2)


def birds(c, places, f):
    for k, (x, y) in enumerate(places):
        sprite(c, BIRD[(f + k) % 2], x, y)


@clip("stopped", "The tower stops", "LAUNCH, the first ball of a game", 16)
def stopped():
    """Dusk, and the tower's lamp is lit. The minute hand ticks up to the hour, goes
    past it, comes back, trembles, and stands: seven. The lamp behind the dial fails,
    the birds that live on the roof go up and leave, and the sun goes under. What is
    left is a dark dial and two bright hands."""
    out = []
    MIN = [-30, -20, -20, -10, -10, 0, 9, -7, 5, -3, 0, 0, 0, 0, 0, 0]
    LIT = [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0]
    for f in range(16):
        c = blank()
        sun = (8, 12 + f * .75, 4.7, 0) if f < 13 else None
        if f > 11:
            for x, y in ((4, 3), (13, 7), (57, 4), (50, 9), (61, 11))[:f - 11]:
                setd(c, x, y, 2 if (x + f) % 3 else 3)
        tower(c, 210 + (MIN[f] / 30.0 if f < 10 else 0), MIN[f], LIT[f], windows=0, sun=sun)
        if f >= 9:
            k = f - 9
            birds(c, [(35 + 3 * k, 0 - k * .3), (43 + 3.4 * k, 4 - k * .5), (47 + 4.4 * k, 9 - .4 * k)], f)
        else:
            for x in (39, 42, 25):
                setd(c, x, 3 if x != 42 else 5, 3), setd(c, x + 1, 3 if x != 42 else 5, 3)
        out.append(c)
    return out


@clip("wound", "Wound", "LAUNCH, every ball after a game's first", 16)
def wound():
    """The shaft in the right-hand wall is a screw. The ball sits on it, the spring
    under it goes down, and the thread takes it up; it pops out of the top, comes down
    on the rail over the great dial, and runs round it to the left. The dial's hand has
    stopped at twelve and jumps as the ball goes over it."""
    out = []
    CX_, CY_, R = 23, 25, 14
    BY = [15, 17, 18, 16, 13, 10, 6, 2]
    for f in range(16):
        c = blank()
        # the dial, its top half, and the rail round it
        kick = {11: 9, 12: -7, 13: 4}.get(f, 0)
        for k in range(-3, 4):
            x, y = at(CX_, CY_, R - 2, 30 * k)
            passed = f > 9 and 30 * k > [56, 40, 18, -6, -34, -62][f - 10] - 4
            line(c, x, y, *at(CX_, CY_, R - 4, 30 * k), 3 if passed else 2, 2 if passed else 1)
        ring(c, CX_, CY_, R + .3, 2)
        line(c, CX_, CY_, *at(CX_, CY_, R - 5, kick), 3)
        for k in range(-13, 14):
            x, y = at(CX_, CY_, R + 2, 6.5 * k)
            setd(c, x, y, 1)
        ring(c, CX_, CY_, R + 3.2, 3)
        # the screw
        X0, X1 = 51, 61
        turn = ([0, -1, -2, 0, 3, 6, 10, 14] + [16] * 8)[f]
        for y in range(3, H):
            for x in range(X0, X1 + 1):
                q = (y + (x - X0) * .45 + turn) % 6
                c[y, x] = 3 if q < 1 else 2 if q < 2 else 0
            c[y, X0 - 2] = c[y, X1 + 2] = 2
        if f < 8:
            ball(c, 56, BY[f], 3)
            if f < 4:
                box(c, 53, BY[f] + 5, 7, 1, 3)
        else:
            k = f - 8
            if k == 0:
                bx, by = 52, 0
            elif k == 1:
                bx, by = 46, 3
            else:
                bx, by = at(CX_, CY_, R + 6.2, [0, 0, 56, 40, 18, -6, -34, -62][k])
            ball(c, bx, by, 3)
        out.append(c)
    return out


@clip("run", "The mouse run", "UNDER: the ball goes in at the hole and under the machine", 14)
def run():
    """Dark. Three pairs of eyes. They turn to look; the ball is coming. The mice go
    up in the air, come down running, and it bowls them along the duct with its own
    light on them. They get out at the end, and so does the ball. Then the one that
    stayed at home puts its head up, looks after it, and looks at you."""
    out = []
    M = [(20, 42, 63), (20, 42, 63), (18, 40, 61), (18, 40, 60), (18, 39, 60), (22, 43, 65), (30, 52, 80), (46, 70, 90)]
    B = [2, 7, 9, 10, 10, 10, 12, 18, 36, 56]

    def eyes(c, x, y, look=0):
        for k in (0, 4):
            box(c, x + k + look, y, 2, 2, 3)
    for f in range(14):
        c = blank()
        k = f - 2
        if f < 2:
            for x, y in ((24, 14), (38, 15), (53, 14)):
                eyes(c, x, y, 1 if f == 0 else -1)
            if f == 1:
                box(c, 0, 9, 1, 9, 2)
            out.append(c)
            continue
        sh = min(k, 9) * 7                      # the duct
        box(c, 0, 3, W, 1, 1), box(c, 0, 22, W, 1, 2)
        for x in range(-sh % 16, W, 16):
            box(c, x, 2, 3, 1, 2)
            box(c, x + 4, 23, 5, 1, 1)
        if k < 8:
            for i, x in enumerate(M[k]):
                y = {0: 5, 1: 9}.get(k, 14) + (1 if i == 1 and k == 0 else 0)
                sprite(c, MOUSE[(k + i * 2) % 4 if k > 1 else 0], x - 2, y)
        if k < 10:
            x = B[k]
            ball(c, x, 15, 6.2)
            a = math.radians(40 * k)
            line(c, *[q for s in (-1, 1) for q in (x + s * 5.4 * math.cos(a), 15 + s * 4.6 * math.sin(a))], 3)
        if k >= 9:                              # the one that stayed at home
            box(c, 20, 23 - (6 if k == 9 else 11), 18, 12, 0)
            sprite(c, FACE, 21, 23 - (6 if k == 9 else 11))
            box(c, 0, 22, W, 1, 2)
            if k > 9:
                for q in (25, 31):
                    setd(c, q + (1 if k == 10 else 0) + (q == 31), 18, 0)
        out.append(c)
    return out


@clip("lid", "The lid", "GRAB: the ball is in the music box", 10)
def lid():
    """The box is shut. The ball drops into the mouth in its lid, and the lid jumps; a line
    of light runs along it. The lid goes up, and in it there is a sun, and the light of it;
    three notes come up out of the works. The sun goes in, and the lid's inside is clear,
    for the song's name, and below it the barrel turns and the three buttons stand: this is
    the page the song is chosen on."""
    # WHAT HAPPENS IS IN ROWS 0 TO 11: on the VGA the view stands so that no more of the display is seen (16 rows on the
    # CGA; ../ROUND7.md, 7.1). Below them is the works, which the Hercules has too
    out = []
    LID = [0, 0, 0, 7, 11, 14, 14, 14, 14, 14]
    for f in range(10):
        c = blank()
        up = LID[f]
        if up:
            song_ground(c, f % 2, up, min(9, max(1, 3 * (f - 2))))
            if f < 9:                           # the sun that is painted in it
                v = 3 if f < 8 else 1
                q = blank()
                d, a = polar(32, 14)
                far = 11 if f < 5 else 14 if f < 7 else 12
                q[(d > 6) & (d < far) & (np.abs((a + 11.25) % 22.5 - 11.25) * d * math.pi / 180 < .5)] = max(1, v - 1)
                q[d <= 4.8] = v
                q[14:], q[:, :1], q[:, 63:], q[:15 - up] = 0, 0, 0, 0
                c[q > 0] = q[q > 0]
        else:
            dy = {1: 1, 2: -1}.get(f, 0)
            top = 7 + dy
            box(c, 0, 15, 64, 9, 1), frame(c, 0, 15, 64, 9, 2)              # the box
            box(c, 0, top + 2, 64, 13 - dy - 2, 1)                          # its lid, rounded
            box(c, 5, top, 54, 1, 3 if f == 2 else 2), box(c, 2, top + 1, 60, 1, 3 if f == 2 else 2)
            box(c, 5, top + 1, 54, 1, 1)
            box(c, 0, top + 2, 1, 13 - dy - 2, 2), box(c, 63, top + 2, 1, 13 - dy - 2, 2)
            box(c, 0, 14, 64, 1, 3 if f == 2 else 2)
            for x in (10, 51):                                              # two straps
                box(c, x, top, 3, 24 - top, 2)
            box(c, 27, top, 10, 4, 0), frame(c, 26, top - 1, 12, 5, 2)      # the mouth
            box(c, 27, top - 1, 10, 1, 0)
            frame(c, 28, 14, 8, 6, 3, 0), box(c, 31, 16, 2, 3, 3)           # the lock
            if f < 2:                                                       # the ball comes down into it
                y = (2, 7)[f]
                for k in range(1, 4):
                    if y - 3 - k >= 0:
                        box(c, 31, y - 3 - k, 2, 1, 1)
                ball(c, 32, y, 2)
                if f:
                    box(c, 27, top + 2, 10, 2, 0)
            else:                                                           # it is in: the light runs along the lid
                for x in range(4, 64, 8):
                    if not 24 < x < 40:
                        line(c, x, top - 2, x + (x - 32) / 8.0, top - 5, 1 if x % 16 == 4 else 2)
                box(c, 28, top, 8, 2, 3), box(c, 30, top - 3, 4, 3, 2)
        for x, y, g in ((9, 9, 5), (48, 9, 6), (17, 8, 7)):
            if g <= f < 9:
                sprite(c, NOTE, x + (f - g), y - 3 * (f - g))
        out.append(c)
    return out


NOTE = ["..33.", "..3.3", "..3..", "333..", "333.."]


def barrel(c, turn, rows=9, y0=15):
    """The barrel, 34 across: its pins are in four rows and pass under the comb."""
    x0, w = 2, 34
    pins = [(3, 0), (7, 2), (10, 1), (14, 3), (17, 0), (20, 2), (24, 1), (27, 3), (30, 0), (5, 3), (12, 2), (22, 0), (29, 2), (18, 3)]
    for j in range(rows):
        lv = (2, 1, 1, 0, 0, 1, 1, 2, 2)[j] if j < 9 else 0
        box(c, x0, y0 + j, w, 1, 1 if j not in (0, 8) else 2)
        box(c, x0 - 1 + (j in (0, 8)), y0 + j, 2 - (j in (0, 8)), 1, 3)
        box(c, x0 + w - 1, y0 + j, 2 - (j in (0, 8)), 1, 3)
        for x, q in pins:
            if j and j < 8 and (j - 1 + turn * 2 - q * 2) % 8 < 1:
                box(c, x0 + x, y0 + j, 1, 1, 3)
            if j and j < 8 and (j - 1 + turn * 2 - q * 2) % 8 == 1:
                box(c, x0 + x, y0 + j, 1, 1, 0)


ICONS = [[".333.", "3.3.3", "3.333", "3...3", ".333."],
         ["3.3.3", "33333", "33333", ".....", "33333"],
         ["..333", ".3333", "3333.", "333..", "3...."]]


def button(c, i, lit):
    x = 40 + 8 * i
    frame(c, x, 15, 7, 9, 3 if lit else 1, 3 if lit else 0)
    for p in ((x, 15), (x + 6, 15), (x, 23), (x + 6, 23)):
        setd(c, *p, 0)
    for j, r in enumerate(ICONS[i]):
        for k, ch in enumerate(r):
            if ch == "3":
                setd(c, x + 1 + k, 17 + j, 0 if lit else 2)


def song_ground(c, turn, up=12, rows=9, lit=None):
    """What `lid` ends on and the song's pages stand on."""
    frame(c, 0, 14 - up, 64, up + 1, 2)
    box(c, 0, 14, 64, 1, 3)
    if rows > 0:
        barrel(c, turn, rows)
    if rows > 2:
        for i in range(3):
            button(c, i, lit == i)
        box(c, 38, 15 + rows, 25, 9 - rows, 0)
    box(c, 0, 15, 1, 9, 2), box(c, 63, 15, 1, 9, 2)


@clip("back", "Time turns back", "TURNBACK, over and over while time runs back", 11)
def back():
    """The watch from the left drop. Its hand goes round the wrong way, once a loop, and
    drags the light after it. The ball goes round it the same wrong way, and its track is
    not behind it but ahead of it: it is running back along where it has been, and
    leaves nothing."""
    out = []
    N = 11
    for f in range(N):
        c = blank()
        u = f / float(N)
        for k in range(30, -1, -1):             # where it has been is ahead of it
            x, y = at(31.5, 12, 1, -360 * u - 4 * k - 90)
            x, y = 31.5 + (x - 31.5) * 22, 12 + (y - 12) * 8.5
            if k == 0:
                ball(c, x, y)
            elif k % 2 == 0:
                put(c, x, y, 2 if k < 16 else 1)
        cx, cy = 31.5, 13
        disc(c, cx, cy, 11.6, 0)
        box(c, 29, 0, 6, 3, 0)
        frame(c, 29, 0, 6, 3, 2)
        ring(c, cx, cy, 10.4, 3), ring(c, cx, cy, 9.2, 2)
        d, a = polar(cx, cy)
        hand = -360 * u
        lag = (a - hand) % 360
        c[(d < 6.6) & (d > 1) & (lag < 75)] = 1
        c[(d < 6.6) & (d > 1) & (lag < 36)] = 2
        for k in range(12):
            x, y = at(cx, cy, 7.6, 30 * k)
            setd(c, x, y, 3 if k % 3 == 0 else 2)
        line(c, cx, cy, *at(cx, cy, 6.6, hand), 3, 2)
        out.append(c)
    return out


@clip("midnight", "Midnight", "MIDNIGHT: the fifth job is done; the table stops, ball and all", 36)
def midnight():
    """The wheels go, and the great hand comes up to meet the small one. They meet, and
    everything stops. Twelve comes up out of the dark, stands, and goes down again.
    Behind it something has woken: two lids, a crack of light, and the owl is looking at
    you, and her eyes are clocks, and both of them say twelve. Then the brows come
    down. She is waiting."""
    out = []
    for f in range(36):
        c = blank()
        if f < 9:
            m = [-34, -28, -22, -16, -10, -4, 0, 0, 0][f]
            t = min(f // 3, 2)
            gear(c, 5, 19, 7, 14, 15 * t, 2, spokes=5), gear(c, 58, 6, 8, 16, -13 * t, 2, spokes=6)
            dial(c, 32, 12, 11.2, None, m)
            line(c, 32, 12, *at(32, 12, 4.4, m / 12.0), 3, 3)
            if f in (6, 7):
                ring(c, 32, 12, 14.5 if f == 6 else 19, 3 if f == 6 else 2)
        elif f < 18:
            k = f - 9
            y = [20, 13, 7, 4, 4, 4, 4, 4, 4][k]
            v = 3 if k < 8 else 1
            xii(c, y, v)
        else:
            k = f - 18
            lid_ = [1, 1, 1, .72, .45, .2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0][k]
            brow = [0, 0, 0, 0, 0, -1, -2, -2, -2, -2, -1, 1, 2, 2, 2, 2, 2, 2][k]
            for s in (-1, 1):
                eye(c, 31.5 + s * 15.5, 13, 9.6, lid_, clock=0 if k % 3 or k < 9 else 13)
            if k > 1:
                for s in (-1, 1):
                    path(c, [(31.5 + s * 31, -2), (31.5 + s * 15, 2 + brow * .5), (31.5 + s * 2, 6 + brow)], 3, 2)
                fillpoly(c, [(29, 17), (34, 17), (31.5, 22)], 2, 3)
        out.append(c)
    return out


def xii(c, y, v, x=14, h=16):
    """XII in strokes three dots thick, with its feet."""
    for a, b in ((x, x + 13), (x + 13, x)):
        line(c, a + 1, y + 1, b + 1, y + h - 2, v, 3)
    for k in (21, 31):
        box(c, x + k, y, 3, h, v)
        box(c, x + k - 2, y, 7, 1, v), box(c, x + k - 2, y + h - 1, 7, 1, v)


@clip("runs", "The tower runs", "RUNS: the twelfth stroke; the table stops, ball and all", 42)
def runs():
    """In the dark a small wheel gives a tooth. It takes the next one with it, and that
    the next, each lit as it starts, and the train runs from one side of the glass to the
    other. The bells. Then the tower from outside, as it was the evening it stopped: the
    lamp behind the dial comes on, the hands go round, the sun comes up behind the roofs,
    the birds come home, and the owl settles on the gable and shuts her eyes."""
    out = []
    G = [(5, 17, 3.6, 8), (16.5, 13, 5.6, 12), (31, 15.5, 5.6, 12), (43, 9, 3.6, 8), (56, 14, 7.4, 16)]
    for f in range(42):
        c = blank()
        if f < 14:
            for i, (x, y, r, n) in enumerate(G):
                start = 2 + 2 * i
                go = max(0, f - start) // 2 + (f >= start)
                turn = (1 if i % 2 == 0 else -1) * (go * 11.0 * 5.6 / r) + (180.0 / n if i % 2 else 0)
                on = f >= start
                gear(c, x, y, r, n, turn, 2 if on else 1, 3 if on else 1, spokes=4 if r < 7 else 6)
        elif f < 21:
            k = f - 14
            for x, s in ((14, 1), (49, -1)):
                bell(c, x, 0, s * 19 * math.cos(k * math.pi / 4))
        else:
            k = f - 21
            j = k // 2
            tower(c, 210 + 45 * j, 180 * j, k > 0, sun=(54, max(9, 21 - j * 2), 5.2, 0 if k < 10 else min(9, 3 * (k - 9))))
            for i, (x, y) in enumerate(((37, 2), (41, 4))):
                a = 5 + 2 * i - k
                if a <= 0:
                    box(c, x, y, 2, 1, 3)
                elif a < 5:
                    sprite(c, BIRD[a % 2], x - 1 + 4 * a, y - 2 - a // 2)
            a = 9 - k                           # and she comes home
            if 0 < a < 5:
                sprite(c, FLY[a % 2], 9 - 4 * a, 3 - a)
            elif a <= 0:
                sprite(c, PERCH, 10, 0)
                if k >= 15:
                    sprite(c, ["3333333", "0003000"], 11, 2)
        out.append(c)
    return out


PERCH = ["3.......3", "333333333", "300030003", "303030303", "333323333", ".3333333.", "..33333..", "...2.2..."]
FLY = [["3.........3", ".33.3.3.33.", "..3333333..", "....333...."], ["....3.3....", "..3333333..", ".33.333.33.", "3.........3"]]


def bell(c, x, y, a):
    P = [(-2, 1), (2, 1), (4, 4), (5, 9), (6, 13), (9, 17), (-9, 17), (-6, 13), (-5, 9), (-4, 4)]
    r = math.radians(a)
    rot = lambda p: (x + AX * (p[0] * math.cos(r) - p[1] * math.sin(r)), y + p[0] * math.sin(r) + p[1] * math.cos(r))  # noqa: E731
    clap = rot((-math.copysign(3, a), 20))
    disc(c, clap[0], clap[1], 1.6, 3)
    fillpoly(c, [rot(p) for p in P], 2, 3)
    q = [rot((-5.6, 12)), rot((5.6, 12))]
    line(c, *q[0], *q[1], 3)


@clip("missed", "Missed", "MISSED: midnight's seconds are gone", 16)
def missed():
    """Both hands stand at twelve and shake. They cannot hold. The small one drops,
    swings and hangs at seven; the great one goes all the way round the wrong way after
    it. The owl beside the dial watches them go, and then looks at you, and lowers her
    lids: again, then."""
    out = []
    HR = [0, 6, -6, -10, -40, -95, -165, -172, -140, -152, -147, -150, -150, -150, -150, -150]
    MN = [0, -4, 5, -6, -8, -30, -90, -170, -250, -310, -350, -372, -354, -361, -360, -360]
    for f in range(16):
        c = blank()
        dial(c, 14, 12, 11.2, HR[f], MN[f])
        if f < 5:
            lk, ld, br = (-1, -.6), 0, -1
        elif f < 8:
            lk, ld, br = (-1, .5), 0, -1
        elif f < 11:
            lk, ld, br = (-1, 1), .1, 0
        else:
            lk, ld, br = (0, .2), [0, 0, .3, .5, .5][f - 11], [0, 1, 1, 1, 1][f - 11]
        owl(c, 48, 12, ld, lk, br)
        out.append(c)
    return out


@clip("tilt", "The mainspring", "TILT", 20)
def tilt():
    """The mainspring in its barrel, wound far too tight. It shivers, draws itself in, and
    lets go: the coils open past the edges of the glass, and what is left of the wire
    lashes across it and goes slack. It does not come to rest level. The one wheel that
    was left finds that out, and rolls down it and away."""
    out = []
    for f in range(20):
        c = blank()
        if f < 6:
            shake = (0, 0, 1, -1, 0, 0)[f]
            r1 = (10.4, 10.4, 9.8, 9.8, 9.8, 8.4)[f]
            ring(c, 32, 12, 11.6, 2)
            spiral(c, 32 + shake, 12, 1.2, r1, (3, 3, 3.3, 3.3, 3.3, 3.6)[f], (0, 0, 40, 40, 40, 80)[f], 3)
        elif f < 9:
            k = f - 6
            spiral(c, 32, 12, 1 + 2.5 * k, 13 + 10 * k, 2.9 - .7 * k, 180 + 60 * k, 3, 2 if k else 1)
        else:
            k = f - 9
            am = [9, 5, 2, 0, 0, 0, 0, 0, 0, 0, 0][k]
            slope = lambda x: 12 + min(1, k / 2.0) * (x - 26) * .24                             # noqa: E731
            pts = [(x, slope(x) + am * math.sin(x * .3 + k * 2.4)) for x in range(-2, 67)]
            path(c, pts, 3 if k < 9 else 2)
            wx = [6, 7, 9, 11, 14, 19, 26, 34, 44, 57, 74][k]
            wy = [-9, -5, 1][k] if k < 3 else slope(wx) - 6.4
            gear(c, wx, wy, 4, 8, wx * 11, 3, spokes=4, back=0)
        out.append(c)
    return out


def spiral(c, cx, cy, r0, r1, turns, rot, v, t=1):
    n = int(40 * turns) + 60
    path(c, [at(cx, cy, r0 + (r1 - r0) * i / n, rot + 360 * turns * i / n) for i in range(n + 1)], v, t)


@clip("gameover", "Good night", "GAMEOVER", 22)
def gameover():
    """The lantern is on the floor among the stopped wheels, and lights as many of them as
    it can. A mouse comes, on its hind legs, takes it by the ring, and carries it home.
    The light goes with it, a wheel at a time, and the tower is dark. But the owl has
    seen it go. She looks after it, looks at you, and shuts her eyes."""
    out = []
    WHEELS = [(8, 0), (27, 20), (46, 0), (65, 20)]
    LX = [27] * 7 + [28, 30, 34, 38, 41, 45, 48, 52, 55, 60, 69, 90, 90, 90, 90]
    MX = [None, None, -9, -3, 3, 9, 14, 17, 19, 23, 27, 30, 34, 37, 41, 44, 49, 58, 90, 90, 90, 90]
    for f in range(22):
        c = blank()
        ly = 14 if f < 7 else 13
        for x, t in WHEELS:                     # a wheel is lit or it is not
            if abs(x - LX[f] - 3) < 23:
                gear(c, x, 5.5, 5.2, 10, t, 1, spokes=5)
        for x in range(W):
            if abs(x - LX[f] - 3) < 18:
                setd(c, x, 23, 2 if abs(x - LX[f] - 3) < 9 else 1)
        if MX[f] is not None:
            x = MX[f] - 3
            for j, row in enumerate(WALK[f % 2]):
                for i, ch in enumerate(row):
                    if ch != ".":
                        for p, q in ((-1, 0), (1, 0), (0, -1), (0, 0)):
                            if 6 + j + q < 23:
                                setd(c, x + i + p, 6 + j + q, 0)
            sprite(c, WALK[f % 2], x, 6)
        lantern(c, LX[f], ly, f < 7 and f % 4 == 0)
        if f >= 17:                             # who has watched it go
            for s in (-1, 1):
                eye(c, 14 + s * 7, 8, 4.6, 0 if f < 21 else 1, (.9, .4) if f < 19 else (0, .1))
        out.append(c)
    return out


WALK = [[".333.........",
         "31113........",
         "31113222.....",
         "3111322222...",
         ".333222022...",
         ".222222022222",
         "..22222222223",
         "...22222222..",
         "...2222..33..",
         "..222222233..",
         "..22222......",
         ".222222......",
         ".222222......",
         ".222222......",
         "2222222......",
         "2222222......",
         "..22.22......"]]
WALK.append(WALK[0][:14] + [".222222......", "2222222......", "...222......."])


WALK = [["..." + r for r in w[:12]] + ["2.." + w[12], ".2." + w[13], "..2" + w[14], "..." + w[15], "..." + w[16]] for w in WALK]


def lantern(c, x, y, flick):
    for r, row in enumerate(("..333..", ".3...3.", ".33333.", "3333333", "3.333.3", "3.333.3", "3..3..3", "3333333", "3333333")):
        for i, ch in enumerate(row):
            setd(c, x + i, y + r, 3 if ch == "3" else 0)
    if flick:
        setd(c, x + 2, y + 4, 0)


# ---------------------------------------------------------------------------
# the pages
# ---------------------------------------------------------------------------

def rows_of(draw, w, h, dx=0, dy=0):
    """A picture drawn with the tools above, as a sprite's rows."""
    c = blank()
    draw(c)
    return ["".join(str(v) for v in c[y, dx:dx + w]) for y in range(dy, dy + h)]


def _spring(c):
    ring(c, 8, 10, 7.2, 1)
    spiral(c, 8, 10, .6, 5.9, 2.1, 30, 3)


def _signal(c):                                 # a post, its arm thrown up, its lamp
    box(c, 5, 2, 2, 15, 2)
    box(c, 2, 17, 8, 2, 2), box(c, 0, 19, 12, 1, 1)
    line(c, 6, 5, 14, 1, 3, 3)
    disc(c, 13, 10, 2.4, 3), setd(c, 12, 9, 1)
    line(c, 7, 10, 9, 10, 1)


def _music(c):                                  # two notes, tied
    line(c, 6, 3, 15, 1, 3, 2), line(c, 6, 5, 15, 3, 3)
    box(c, 5, 3, 2, 13, 3), box(c, 14, 1, 2, 13, 3)
    disc(c, 3.6, 16, 2.4, 3), disc(c, 12.6, 14, 2.4, 3)


def _mouse(c):
    sprite(c, FACE, 0, 5)
    setd(c, 5, 12, 0), setd(c, 10, 12, 0)


def _dial7(c):
    dial(c, 8, 10, 7.4, 210, 0)


def _dial12(c):
    dial(c, 9, 10, 8.6, None, None)
    line(c, 9, 10, 9, 6, 3, 3), line(c, 9, 10, 9, 3, 3)


def _watch(c):
    box(c, 7, 0, 5, 3, 2), box(c, 8, 1, 3, 1, 0)
    ring(c, 9, 11, 8.2, 3), ring(c, 9, 11, 7, 1)
    line(c, 9, 11, *at(9, 11, 5, -60), 3, 2)
    for a in (-30, 0, 30, 60):
        x, y = at(9, 11, 5, a)
        setd(c, x, y, 2 if a < 20 else 1)


def _cup(c):                                    # the catch: a ball in it, a spring under it
    for y, x in ((14, 5), (16, 12), (18, 5)):
        line(c, 5, y, 12, y + 1, 2)
    box(c, 2, 10, 2, 4, 3), box(c, 14, 10, 2, 4, 3), box(c, 2, 13, 14, 1, 3)
    sprite(c, BALL7, 5, 5)
    line(c, 9, 0, 9, 3, 1), line(c, 7, 2, 9, 0, 1), line(c, 9, 0, 11, 2, 1)


def _lock(c):
    frame(c, 2, 9, 14, 10, 3, 2)
    path(c, [(5, 9), (5, 4), (7, 2), (11, 2), (13, 4), (13, 9)], 3, 2)
    box(c, 2, 9, 14, 1, 3), box(c, 8, 12, 3, 2, 0), box(c, 9, 14, 1, 3, 0)


def _open(c):
    frame(c, 2, 9, 14, 10, 2, 0)
    path(c, [(5, 6), (5, 4), (7, 1), (11, 1), (13, 4), (13, 9)], 2, 2)
    box(c, 8, 12, 3, 2, 2), box(c, 9, 14, 1, 3, 2)


def _cuckoo(c):                                 # out of its door, and calling
    box(c, 0, 2, 5, 17, 1), box(c, 0, 2, 5, 1, 2), box(c, 5, 2, 1, 17, 2)
    box(c, 0, 5, 4, 11, 0), box(c, 0, 13, 10, 1, 2)
    disc(c, 10, 7, 3.6, 3), fillpoly(c, [(4, 11), (8, 5), (12, 10), (8, 13)], 3)
    path(c, [(14, 6), (16, 5)], 2), path(c, [(14, 8), (16, 9)], 2)
    box(c, 11, 5, 1, 2, 0)


OWLET = ["33.............33", ".333.........333.", "..3333.....3333..", "....333333333....", "..33333.3.33333..", ".3.....333.....3.",
         ".3..33..3..33..3.", ".3..33..3..33..3.", ".3.....333.....3.", "..33333.3.33333..", ".2.....333.....2.", ".2......3......2.",
         ".2...2..2..2...2.", ".2.............2.", "..2..2..2..2..2..", "...2.........2...", "....222222222....", "....33.....33....", "1" * 17]


def _owlet(c):                                  # all of her, on her perch
    sprite(c, OWLET, 0, 0)


def _tower(c):
    q = blank()
    tower(q, 210, 0, False)
    c[:, :30] = q[:, 17:47]


LAMPS = ["note", "owl", "clock"]


def lamp(i, lit):
    """The rail's three lamps, as the instrument beside the lower display has them."""
    def draw(c):
        v, g = (0, 3) if lit else (2, 0)
        disc(c, 7.5, 5, 5.2, g), ring(c, 7.5, 5, 5.2, 3 if lit else 1)
        if i == 0:
            box(c, 7, 2, 1, 5, v), box(c, 5, 6, 3, 2, v), box(c, 8, 2, 2, 1, v), setd(c, 10, 3, v)
        elif i == 1:
            for x in (4, 9):
                frame(c, x, 3, 3, 3, v)
            setd(c, 7, 6, v), setd(c, 8, 6, v), setd(c, 7, 7, v), setd(c, 8, 7, v)
        else:
            frame(c, 5, 2, 6, 7, v)
            for p in ((5, 2), (10, 2), (5, 8), (10, 8)):
                setd(c, *p, g)
            box(c, 7, 3, 1, 3, v), setd(c, 8, 5, v)
    return rows_of(draw, 16, 11)


def _barrel(turn):
    def draw(c):
        song_ground(c, turn, 14, 9)
    return rows_of(draw, 40, 9, 0, 15)


def _button(i, lit):
    def draw(c):
        song_ground(c, 0, 14, 9, i if lit else None)
    return rows_of(draw, 8, 9, 40 + 8 * i, 15)


SPRITES = {
    "spring": rows_of(_spring, 18, 20), "signal": rows_of(_signal, 18, 20), "music": rows_of(_music, 18, 20),
    "mouse": rows_of(_mouse, 18, 20), "dial7": rows_of(_dial7, 18, 20), "dial12": rows_of(_dial12, 20, 20),
    "watch": rows_of(_watch, 20, 20), "cup": rows_of(_cup, 18, 20), "lock": rows_of(_lock, 18, 20),
    "open": rows_of(_open, 18, 20), "cuckoo": rows_of(_cuckoo, 19, 20), "owlet": rows_of(_owlet, 18, 20),
    "owl": rows_of(lambda c: owl(c, 14, 12), 29, 24), "tower": rows_of(_tower, 30, 24),
    "barrel0": _barrel(0), "barrel1": _barrel(1),
    # the night's five, small
    "s0": [".33333.", "3.....3", "3.333.3", "3.3.3.3", "3.3.3.3", "3.33..3", "3....3."],
    "s1": ["....333", "..333..", "333....", "...3...", "...3...", "...3...", ".33333."],
    "s2": ["..33333", "..3...3", "..3...3", "..3...3", ".33..33", "333.333", ".3...3."],
    "s3": [".33.33.", "3..3..3", "3.333.3", ".33333.", ".3.3.3.", ".33333.", "..333.."],
    "s4": ["..333..", ".3.3.3.", "3..3..3", "3..33.3", "3.....3", ".3...3.", "..333.."],
}
for _i, _n in enumerate(LAMPS):
    SPRITES["lamp_%s" % _n], SPRITES["lit_%s" % _n] = lamp(_i, False), lamp(_i, True)
    SPRITES["b%d" % _i], SPRITES["b%dlit" % _i] = _button(_i, False), _button(_i, True)

LOW, UP, ANY = "lower", "upper", "either"
PAGES = []


def T(s, x, y, level=3, font="3x5", **k):
    return dict(op="text", font=font, x=x, y=y, s=s, level=level, **k)


def mid(s, y, level=3, font="3x5", **k):
    return T(s, None, y, level, font, align="center", **k)


def P(name, x=0, y=2, **k):
    return dict(op="sprite", name=name, x=x, y=y, **k)


# THE FRAME of a page with a score (FLIPPER-SPEC 107), every table's: ffdmd.py has its rows
Y0, YR, YA, YB, YC = ffdmd.Y_SCORE, ffdmd.Y_RULE, ffdmd.Y_A, ffdmd.Y_B, ffdmd.Y_CLOCK
SCORE = [mid("{SCORE}", Y0, 3, "5x7")]
RULE = [dict(op="box", x=2, y=YR, w=60, h=1, level=1)]
TOP = SCORE + RULE


def bar(y, value, most, level=3, h=1, **k):
    return dict(op="bar", x=2, y=y, w=60, h=h, value=value, max=most, level=level, ground=1, **k)


def page(name, group, display, when, until, els, note="", **ex):
    PAGES.append(dict(name=name, group=group, display=display, when=when, until=until, elements=els, example=ex, note=note))


def three(pic, a, b, c=None, x=20, lv=(3, 3, 2), **k):
    """A picture and two or three lines beside it."""
    ys = (2, 9, 17) if c else (6, 13)
    return [P(pic, **k)] + [T(s, x, y, v) for s, y, v in zip((a, b, c) if c else (a, b), ys, lv)]


def four(pic, *lines, x=20, lv=(3, 3, 2, 3), **k):
    """A picture and four lines beside it."""
    return [P(pic, **k)] + [T(s, x, 6 * i, v) for i, (s, v) in enumerate(zip(lines, lv))]


JOBS = [("spring", "WIND", "THE SPRING", "WIND THE SPRING"), ("signal", "SET", "THE SIGNALS", "SET THE SIGNALS"),
        ("music", "WAKE", "THE MUSIC", "WAKE THE MUSIC"), ("mouse", "CATCH", "THE MICE", "CATCH THE MICE"),
        ("dial7", "START", "THE CLOCK", "START THE CLOCK")]
SONGS = [("GRANDFATHER'S", "CLOCK", "GRANDFATHER'S"), ("MOUNTAIN", "KING", "MOUNTAIN KING"), ("GREENSLEEVES", "", "GREENSLEEVES")]
RAIL = ["THE MUSIC BOX", "THE OWL", "THE CLOCK"]

# the night's opening
page("open1", "the opening", ANY, "a game's first ball waits: by turns, 2.4 s each", "LAUNCH (the clip)",
     [P("tower", 0, 0), T("TOWER", 32, 2), T("STOPPED", 32, 9), T("AT SEVEN", 32, 16, 2)],
     "The tower as `stopped` leaves it.")
page("open2", "the opening", ANY, "the second of the turns", "LAUNCH (the clip)",
     [P("owl", 0, 0), T("SHE HAS", 32, 2), T("FIVE", 32, 9), T("JOBS", 32, 16)])
page("open3", "the opening", ANY, "the third", "LAUNCH (the clip)", three("dial12", "THEN", "STRIKE", "MIDNIGHT", x=24, lv=(2, 3, 3)))
page("hold", "waiting", LOW, "SERVE: the ball lies on the shaft (on a first ball, the fourth of the turns)", "LAUNCH (the clip)",
     TOP + [mid("HOLD + RELEASE", YA), mid("BALL {BALL} OF 3", YB, 2), bar(YC, "PULL", 60)],
     "PULL is how far the shaft is wound, 0 to 60.", SCORE="188,400", BALL=2, PULL=22)
# the standing pages
page("stand", "the night's work", LOW, "play, and nothing to say: the lower display's own", "a message, or MIDNIGHT",
     SCORE + [mid("{JOB}", 10), T("BALL {BALL}", 0, YB, 2), T("{DID}/{NEED}", 28, YB), T("{HOUR}:00", None, YB, 2, align="right"), bar(YC, "WORK", 60)],
     "Score, ball, job, how much of it is done, the hour; the bar is the whole night's work, WORK of 60.",
     SCORE="268,150", JOB="CATCH THE MICE", BALL=2, DID=1, NEED=3, HOUR=9, WORK=32)
for _i, (_p, _a, _b, _all) in enumerate(JOBS):
    page("job%d" % (_i + 1), "the night's work", ANY, "she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8",
         "2.5 s", four(_p, _a, _b, "{DID} OF {NEED}", "PAYS DOUBLE"),
         "The job she asks for pays 20,000, any other 10,000." if _i == 0 else "", DID=[2, 1, 0, 1, 1][_i], NEED=[4, 3, 1, 3, 2][_i])
page("work", "the night's work", ANY, "by turns with `stand`, 2 s in 8, the other time round", "2 s",
     [T("THE NIGHT'S WORK", 0, 0, 2)] + [P("s%d" % k, 4 + 12 * k, 7) for k in range(5)] +
     [b for k in range(5) for b in (dict(op="box", x=4 + 12 * k, y=15, w=7, h=2, level=1),
                                    dict(op="box", x=4 + 12 * k, y=15, w=7, h=2, level=3, upto="J%d" % k, step=1))] +
     [T("NIGHT {NIGHT}", 0, 19), T("BACK {BACK}", None, 19, 3, align="right")],
     "The five lamps of the floor, in their order. J0 to J4 are 1 when that job is done; BACK is the turn backs held.",
     J0=1, J1=1, J2=0, J3=1, J4=0, NIGHT=1, BACK=2)
page("oclock", "a job done", ANY, "JOB(i), the night not over", "2.5 s, then `job` of the next",
     four("cuckoo", "{HOUR} O'CLOCK", "{POINTS}", "+ TURN BACK", "HIT CUCKOO", lv=(3, 3, 2, 2)),
     "POINTS is what the job has just paid: 20,000 if it was the one she asked for (JOB's argument has 8 in it), else 10,000; twice that in a song.",
     HOUR=9, POINTS="20,000")
page("oclock2", "a job done", ANY, "JOB(i) on a night when this one hands back nothing", "2.5 s",
     three("cuckoo", "{HOUR} O'CLOCK", "{POINTS}", "HIT CUCKOO", x=20), "From night 3, every other job. POINTS as on `oclock`.", HOUR=8, POINTS="10,000")
page("catchset", "a job done", ANY, "BIRD: the cuckoo hit", "2 s", three("cup", "THE CATCH", "IS SET", "10,000"))
page("hoot", "the night's work", UP, "HOOT: a knock on her head", "1 s, then `job`", [P("owl", 0, 0), T("SHE", 32, 2), T("THINKS", 32, 9), T("AGAIN", 32, 16)])
# the music box
for _i, (_a, _b, _all) in enumerate(SONGS):
    page("song%d" % (_i + 1), "the music box", ANY, "GRAB, as the `lid` clip ends, and PICK(%d)" % _i, "SONG",
         [dict(op="box", x=0, y=0, w=1, h=14, level=2), dict(op="box", x=63, y=0, w=1, h=14, level=2),
          dict(op="box", x=0, y=14, w=64, h=1, level=3), *([mid(_a, 0), mid(_b, 6)] if _b else [mid(_a, 3)]), *[T(_s, _x, 6 if _b else 3, 2, blink="on") for _s, _x in (("<", 4), (">", 57))],
          P("barrel1", 0, 15, blink="on"), P("barrel0", 0, 15, blink="off")] +
         [P("b%d%s" % (k, "lit" if k == _i else ""), 40 + 8 * k, 15) for k in range(3)],
         "`lid`'s last picture without the lid's top edge, the words in it and one button lit; the barrel goes on turning at the blink. On the VGA and the CGA the view "
         "stands so that the music box is seen and of the display only rows 0 to 11 (../ROUND7.md, 7): what must be read is there, on `awake` and `begun` too." if _i == 0 else "")
page("playing", "the music box", ANY, "SONG(i), for its 30 s: it takes turns with `stand`, 3 s and 3 s", "SONGEND",
     TOP + [mid("{SONG}", YA), T("ALL X2", 0, YB, 2), T("{SECS}", None, YB, 3, align="right"), bar(YC, "SECS", 30)],
     SCORE="301,900", SONG="MOUNTAIN KING", SECS=21)
# the rail
for _i in range(3):
    page("rail%d" % (_i + 1), "the rail", LOW, "LEVER(%d): the rail is set" % _i, "2 s",
         [mid("RAIL TO", 0, 2), mid(RAIL[_i], 6)] + [P(("lit_" if k == _i else "lamp_") + LAMPS[k], 4 + 20 * k, 13) for k in range(3)],
         "The three lamps of the instrument beside the lower display." if _i == 0 else "")
page("slip", "the rail", ANY, "SLIP: from night 3 the signals fall back to the box", "2 s",
     [mid("SIGNAL SLIPS TO", 0, 2, blink="on"), mid(RAIL[0], 6), P("lit_note", 4, 13, blink="on"), P("lamp_note", 4, 13, blink="off"),
      P("lamp_owl", 24, 13), P("lamp_clock", 44, 13)])
page("climb", "the rail", UP, "UP: the ball goes round over the clock", "1.5 s", three("dial7", "ROUND", "THE CLOCK", "2,000", x=24))
page("toowl", "the rail", UP, "ROUND: the top flipper's shot over the clock", "1.5 s", three("owlet", "ROUND TO", "THE OWL", "2,000"))
page("claw", "the rail", ANY, "TRAP(1): her trapdoor", "1.5 s", three("owlet", "BACK TO", "HER CLAW", "1,500"))
page("siding", "the rail", ANY, "HUNT(1)", "1.5 s", three("owlet", "THE", "SIDING", "AGAIN: X2", lv=(3, 3, 2)))
page("hunt", "the rail", ANY, "HUNT(n), n 2 to 5", "1.5 s", [P("owlet"), T("HUNT", 24, 1, 2), T("X{N}", 24, 8, 3, "5x7"), T("{POINTS}", 24, 17)],
     N=3, POINTS="3,000")
page("ticks", "the rail", UP, "STRIKE: past the pendulum, the clock's job not done", "1.5 s", three("dial7", "IT TICKS", "{LEFT} MORE", x=24), LEFT=1)
# the mice
page("mousep", "the mice", ANY, "MOUSE(i); after `run`, when it took one", "1.5 s", three("mouse", "SHE HAS", "A MOUSE", "{LEFT} TO GO"),
     "LEFT is how many are still up on the board.", LEFT=2)
page("under", "the mice", UP, "UNDER with no mouse left to take, as the `run` clip ends", "1.5 s", three("mouse", "UNDER THE", "MACHINE", "2,000"))
page("latched", "the mice", ANY, "LATCHED: the third mouse", "2 s", three("lock", "THE DROP", "IS SHUT", "{SECS} SECONDS"), "", SECS=15)
page("unlatched", "the mice", ANY, "UNLATCHED", "1.5 s", three("open", "THE DROP", "IS OPEN"))
page("mice", "the mice", ANY, "MICE: they are up again", "1.5 s", three("mouse", "THE MICE", "ARE BACK"))
# midnight
page("mstart", "midnight", ANY, "as the `midnight` clip ends", "2 s", [mid("MIDNIGHT!", 1, 3, "5x7"), mid("HIT THE LIGHTS", 11), mid("12 IN {SECS} SECS", 18, 2)],
     "What gives a stroke is lit, and nothing else is (../ROUND7.md).", SECS=45)
page("strike", "midnight", ANY, "from then: the objective. Every STROKE(n) lights a cell", "RUNS or MISSED",
     TOP + [T("HIT ANY LIGHT", 0, YA, 3, blink="on"), T("HIT ANY LIGHT", 0, YA, 2, blink="off"), T("{SECS}", None, YA, 3, align="right"),
            bar(YB, "STROKES", 12, h=4, seg=[4, 1]), bar(YC, "TIME", 60, 2)],
     "Twelve cells, a stroke each. TIME is what is left of the seconds, of 60: they are 45 on night 1 and fewer after.",
     SCORE="702,900", SECS=27, STROKES=7, TIME=36)
page("up", "midnight", ANY, "RUNS, as the `runs` clip ends", "3 s", [mid("THE TOWER RUNS", 1), mid("100,000", 8, 3, "5x7", blink="on"),
     mid("100,000", 8, 2, "5x7", blink="off"), mid("NOW NIGHT {NIGHT}", 18, 2)], NIGHT=2)
page("again", "midnight", ANY, "MISSED, as the `missed` clip ends", "2.5 s", three("dial7", "MISSED IT", "SEVEN", "AGAIN", x=24, lv=(3, 2, 2)))
# the catch, and time
page("caught", "the catch", LOW, "CAUGHT(save): the half second before SPRING", "SPRING, and 1 s", three("cup", "CAUGHT!", "UP YOU GO"))
page("turnback", "the catch", LOW, "CAUGHT(back): 0.9 s in the catch before TURNBACK", "TURNBACK (the clip)", three("watch", "TIME", "TURNS", "BACK", x=24, lv=(3, 3, 3)))
page("forward", "the catch", ANY, "FORWARD: time runs on again", "1.5 s", three("watch", "ON AGAIN", "{BACK} LEFT", x=24, lv=(3, 2)), BACK=1)
page("saved", "the catch", LOW, "SAVED: lost down the middle with the save on", "2.5 s, then `hold`", TOP + [mid("BALL SAVED", YA, blink="on"), mid("HOLD + RELEASE", YB, 2)], SCORE="14,900")
page("warn", "a ball ends", ANY, "TILTWARN", "1.5 s", three("spring", "STEADY!", "ONE MORE", "TILTS IT"))
page("tilted", "a ball ends", ANY, "TILT, as the `tilt` clip ends", "SERVE or GAMEOVER", [mid("TILT", 2, 3, "5x7"), mid("SPRING IS LOOSE", 12),
     mid("BALL {BALL} IS LOST", 18, 2)], BALL=2)
# the end
page("over", "the end", LOW, "GAMEOVER, as its clip ends", "a key, 4 s, then `high` by turns",
     TOP + [mid("GAME OVER", YA), mid("NIGHT {NIGHT}, {HOUR}:00", YB, 2)],
     "Where the tower was left.", SCORE="318,150", NIGHT=2, HOUR=9)
page("high", "the end", LOW, "GAMEOVER, by turns with `over`", "a key", three("owlet", "BEST NIGHT", "{HIGH}", lv=(2, 3)), HIGH="880,880")
page("newhigh", "the end", LOW, "GAMEOVER with a score past the best", "a key",
     [dict(op="frame", x=0, y=0, w=64, h=24, level=3, blink="on"), dict(op="frame", x=0, y=0, w=64, h=24, level=1, blink="off"),
      mid("HER BEST NIGHT", 5), mid("{SCORE}", 13, 3, "5x7", blink="on"), mid("{SCORE}", 13, 2, "5x7", blink="off")], SCORE="902,900")
page("atitle", "attract", ANY, "attract, by turns with `open1` to `open3`", "3 s", [mid("ESCAPEMENT", 4, 3, "5x7"), mid("FLOPPY FLIPPER", 15, 2)])
page("atplay", "attract", ANY, "attract, by turns", "3 s", [mid("WIND IT UP", 6, blink="on"), mid("ANY FLIPPER KEY", 14, 2)])
page("athelp", "attract", ANY, "attract, by turns", "3 s", [mid("PRESS H", 6), mid("FOR HELP", 13, 2)])
# (last, so that the others keep their numbers)
page("awake", "a job done", ANY, "JOB(2) with the ball in the box: the lid's clip ends, and the box holds it 1.2 s longer (HOLD_WAKE)", "1.2 s, then `song1` to `song3`",
     [mid("THE MUSIC WAKES", 0), mid("{HOUR}:00 +{POINTS}", 6), mid("NOW CHOOSE", 13, 2), mid("A SONG", 19, 2)],
     "In place of `oclock`, which the choice of a song would lie over until the ball is out again. POINTS as on `oclock`.", HOUR=10, POINTS="20,000")
page("begun", "the night's work", ANY, "GRAB with a ball that counts and does not end the job (from night 3): where `awake` stands; and for `job3` while she asks for the music and its box is shut",
     "1.2 s, then `song1` to `song3`", [mid("THE MUSIC WAKES", 0), mid("{DID} OF {NEED}", 6, 3), mid("AGAIN AFTER", 12, 2), mid("THE SONG", 18, 2)],
     "The box is shut while its song plays. DID and NEED are the music's, whatever she asks for by then.", DID=1, NEED=2)
page("away", "the mice", ANY, "LATCHED, the third mouse, if the night wants more; and for `job4` while she asks for the mice and they are away", "2 s, then `latched`",
     three("mouse", "{DID} OF {NEED}", "THEY COME", "BACK", lv=(3, 2, 2)), "DID and NEED are the mice's, whatever she asks for by then.", DID=3, NEED=4)

# the values a page can show, their codes and their most characters: a proposal for the table's tool
VALUES = ["SCORE", "HIGH", "POINTS", "BALL", "JOB", "DID", "NEED", "HOUR", "WORK", "SECS", "TIME", "STROKES", "NIGHT", "BACK", "LEFT",
          "SONG", "PULL", "N", "J0", "J1", "J2", "J3", "J4"]
WIDEST = dict(SCORE=10, HIGH=10, POINTS=6, BALL=1, JOB=15, DID=1, NEED=1, HOUR=2, SECS=2, NIGHT=2, BACK=1, LEFT=1, SONG=13, N=1)


def page_dots(p, lit=True, **now):
    """A page as the text layer has it. `lit` is the lamps' half."""
    c, v = blank(), dict(p["example"], **now)
    for e in p["elements"]:
        if e.get("blink") == ("off" if lit else "on"):
            continue
        op, lv = e["op"], e.get("level", 3)
        if op == "text":
            t = e["s"].format(**v)
            pitch, wide = (4, 3) if e["font"] == "3x5" else (6, 5)
            w = pitch * (len(t) - 1) + wide
            x = {None: e["x"], "right": 63 - w, "center": ffdmd.middle(len(t), pitch)}[e.get("align")]
            assert x >= 0 and x + w <= W, (p["name"], t)
            (small if pitch == 4 else medium)(c, t, x, e["y"], lv)
        elif op == "box":
            if "upto" not in e or e["step"] <= v[e["upto"]]:
                box(c, e["x"], e["y"], e["w"], e["h"], lv)
        elif op == "frame":
            frame(c, e["x"], e["y"], e["w"], e["h"], lv)
        elif op == "sprite":
            sprite(c, SPRITES[e["name"]], e["x"], e["y"])
        elif op == "bar":
            n = (2 * e["w"] * min(v[e["value"]], e["max"]) + e["max"]) // (2 * e["max"])
            on, off = e.get("seg", [e["w"], 0])
            if off:                             # whole cells only
                n = (n + (on + off) // 2) // (on + off) * (on + off)
            for i in range(e["w"]):
                if i % (on + off) < on:
                    box(c, e["x"] + i, e["y"], 1, e["h"], lv if i < n else e["ground"])
        else:
            raise ValueError(op)
    return c


def balance():
    """A picture with words beside it that stands plainly to the left goes over by whole canvas bytes, all of it, to
    where its two sides are nearest to even (FLIPPER-SPEC 107); less than four dots better, and it stays."""
    for p in PAGES:
        pic, *words = p["elements"]
        if pic["op"] != "sprite" or not words or any(e["op"] != "text" or e.get("align") for e in words):
            continue
        xs = np.nonzero(np.array(page_dots(p)).any(axis=0))[0]
        left, right = int(xs[0]), W - 1 - int(xs[-1])
        by = min(range(0, right + 1, 4), key=lambda d: abs(left + d - (right - d)))
        if abs(left - right) - abs(left + by - (right - by)) >= 4:
            for e in p["elements"]:
                e["x"] += by


balance()


def check_pages(data):
    """The pages packed by tools/ffpages.py, and its decoder's drawing of each held to
    the one here, both halves of the blink and three sets of figures. -> bytes."""
    order = [p["name"] for p in PAGES]
    code = {n: 0x80 + i for i, n in enumerate(VALUES)}
    name = {v: k for k, v in code.items()}
    blob = ffpages.pack(data, order, code, WIDEST | {("newhigh", "SCORE"): 9})        # (inside its frame)
    for i, p in enumerate(PAGES):
        for turn in range(3):
            ex = dict(p["example"])
            if turn:
                for k in ex:
                    ex[k] = {"SCORE": ("0", "99,999,950"), "HIGH": ("0", "99,999,950"), "POINTS": ("500", "10,000"), "JOB": ("WAKE THE MUSIC", "WIND THE SPRING"),
                             "SONG": ("GRANDFATHER'S", "GREENSLEEVES"), "SECS": (1, 30), "HOUR": (7, 11), "NIGHT": (1, 12), "STROKES": (0, 12), "WORK": (0, 60),
                             "TIME": (0, 60), "PULL": (0, 60)}.get(k, (turn - 1, turn - 1))[turn - 1]
            for lit in (True, False):
                got = ffpages.draw(blob, i, lambda k: ex[name[k]], lit)
                want = page_dots(p, lit, **ex)
                if p["name"] == "newhigh" and turn == 2:
                    continue
                if (np.array(got) != want).any():
                    for a, b in zip(got, want):
                        print("".join(" .+#"[v] for v in a) + "|" + "".join(" .+#"[v] for v in b))
                    raise SystemExit("eclips: ffpages draws %s (lit %d, %s) differently" % (p["name"], lit, ex))
    return len(blob)


def page_sheet(mono=False):
    pad, cap, cols = 10, 14, 4
    fw, fh = W * F.CELL, H * F.CELL
    n = (len(PAGES) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (fw + pad), pad + n * (fh + cap + pad)), (0, 0, 0))
    dr = ImageDraw.Draw(im)
    for i, p in enumerate(PAGES):
        x, y = pad + (i % cols) * (fw + pad), pad + (i // cols) * (fh + cap + pad)
        dr.text((x, y), "%s - %s" % (p["name"], p["when"][:70]), fill=(200, 200, 200))
        im.paste(F.render(page_dots(p), mono), (x, y + cap))
    return im


def page_movies():
    """The pages that move, 12 frames a second: what the engine would make of them."""
    B = {p["name"]: p for p in PAGES}
    blink = lambda f: (f // 2) % 2 == 0                         # noqa: E731
    out = {"hold": [page_dots(B["hold"], blink(f), PULL=min(60, max(0, 6 * (f - 4)))) for f in range(18)],
           "strike": [page_dots(B["strike"], blink(f), STROKES=min(12, f // 6), SECS=45 - f // 2, TIME=60 - 60 * f // 90) for f in range(78)],
           "song": [page_dots(B["song%d" % (1 + f // 12)], blink(f)) for f in range(36)],
           "up": [page_dots(B["up"], blink(f)) for f in range(12)],
           "newhigh": [page_dots(B["newhigh"], blink(f)) for f in range(12)],
           "slip": [page_dots(B["slip"], blink(f)) for f in range(12)]}
    return out


def write_clip(name, fps, frames, check=None):
    base = os.path.join(HERE, name)
    with open(base + ".raw", "wb") as fh:
        for f in frames:
            fh.write(f.tobytes())
    with open(base + ".json", "w") as fh:
        json.dump({"name": name, "fps": fps, "frames": len(frames), "w": W, "h": H, "levels": 4}, fh)
        fh.write("\n")
    F.write_gif(base + ".gif", frames, fps)
    F.sheet(frames).save(base + "-sheet.png")
    F.sheet(frames, mono=True).save(os.path.join(HERE, "mono-" + name + ".png"))
    if check:
        F.sheet(frames, thresh=1).save(os.path.join(check, name + "-ge1.png"))
        F.sheet(frames, thresh=2).save(os.path.join(check, name + "-ge2.png"))
    return base + ".json"


def write_pages(lid_last):
    data = dict(w=W, h=H, levels=4, blink_half_seconds=0.164,
                fonts={"3x5": "tools/ffdmd.py FONT3, pitch 4", "5x7": "tools/ffdmd.py FONT_COLS, pitch 6"},
                values=VALUES, widest=WIDEST, sprites=SPRITES, pages=PAGES)
    where = os.path.join(HERE, "escenes.json")
    with open(where, "w") as fh:
        head = {k: v for k, v in data.items() if k not in ("sprites", "pages")}
        fh.write("{\n" + ",\n".join(" %s: %s" % (json.dumps(k), json.dumps(v)) for k, v in head.items()))
        fh.write(',\n "sprites": {\n' + ",\n".join("  %s: %s" % (json.dumps(k), json.dumps(v)) for k, v in SPRITES.items()))
        fh.write('\n },\n "pages": [\n')
        for i, p in enumerate(PAGES):
            q = {k: v for k, v in p.items() if k != "elements"}
            fh.write("  " + json.dumps(q)[:-1] + ',\n   "elements": [\n')
            fh.write(",\n".join("    " + json.dumps(e) for e in p["elements"]))
            fh.write("\n   ]}" + ("," if i + 1 < len(PAGES) else "") + "\n")
        fh.write(" ]\n}\n")
    with open(where) as fh:
        back = json.load(fh)
    assert back == json.loads(json.dumps(data)), "escenes.json is not what was meant"
    # `lid` ends on the song's page: the same dots, but for the lid's top edge, the words and the lit button
    song = page_dots(next(p for p in PAGES if p["name"] == "song1"))
    song[0:14, 1:63] = 0
    song[0] = lid_last[0]
    song[15:24, 40:48] = lid_last[15:24, 40:48]
    assert (song == lid_last).all(), "`lid` does not end on the song's page"
    # while a song is chosen the view shows rows 0 to 11 of these alone (../ROUND7.md, 7): what is to be read is there
    for p in PAGES:
        said = [e for e in p["elements"] if e["op"] == "text"]
        if p["name"] in ("song1", "song2", "song3", "awake", "begun"):
            assert all(e["y"] + 5 <= 12 for e in (said if p["name"][:4] == "song" else said[:2])), "%s is cut at row 11" % p["name"]
    page_sheet().save(os.path.join(HERE, "escenes.png"))
    page_sheet(True).save(os.path.join(HERE, "mono-escenes.png"))
    for name, fr in page_movies().items():
        F.write_gif(os.path.join(HERE, "page-%s.gif" % name), fr, 12)
    return check_pages(back)


# what follows each clip, for the reel
AFTER = {"stopped": ["stand"], "wound": ["stand"], "run": ["mousep"], "lid": ["song"], "back": ["forward"], "midnight": ["mstart", "strike"],
         "runs": ["up"], "missed": ["again"], "tilt": ["tilted"], "gameover": ["over", "high"]}
BEFORE = {"stopped": ["open1", "open2", "open3", "hold"], "back": ["turnback"], "tilt": ["warn"]}


def write_reel(clips):
    """reel.html: the clips and the pages, playing, in one file."""
    import base64
    b64 = lambda frs: base64.b64encode(b"".join(ffdmd.pack(f.tobytes()) for f in frs)).decode()     # noqa: E731
    films = [dict(n=n, t=t, w=w, s=len(clips[n]) / 12.0, before=BEFORE.get(n, []), after=AFTER[n], loop=5 if n == "back" else 1,
                  doc=" ".join(fn.__doc__.split()), f=b64(clips[n])) for n, fps, fn, t, w, k in CLIPS]
    moving = page_movies()
    pages = [dict(n=p["name"], g=p["group"], w=p["when"].replace("`", ""), d=p["display"],
                  f=b64(moving[p["name"]] if p["name"] in moving else [page_dots(p, (f // 2) % 2 == 0) for f in range(4)])) for p in PAGES]
    pages.append(dict(n="song", g="", w="the flippers choose", d="either", f=b64(moving["song"])))
    data = json.dumps(dict(films=films, pages=pages)).replace("</", "<\\/")
    with open(os.path.join(HERE, "reel.html"), "w") as fh:
        fh.write(REEL.replace("@DATA@", data))


REEL = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ESCAPEMENT: the display, playing</title>
<style>
:root{color-scheme:dark;--ink:#e9dcc3;--dim:#a08d6c;--line:#33291b;--bg:#0f0c08;--amber:#ffb828}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:28px 20px 64px}
h1{font-size:22px;margin:0 0 4px;font-weight:650}h2{font-size:17px;margin:44px 0 4px}h3{font-size:13px;margin:26px 0 8px;color:var(--dim);font-weight:600}
p{margin:0;color:var(--dim);max-width:68ch}
canvas{display:block;width:100%;background:#0c0500;border-radius:3px}
.hero{margin:20px 0 0;border:1px solid var(--line);border-radius:8px;padding:14px;background:#17120b}
.cap{display:flex;gap:14px;align-items:baseline;justify-content:space-between;flex-wrap:wrap;margin-top:12px;min-height:3em}
.cap b{color:var(--amber);font-weight:650}.cap span{color:var(--dim)}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
button{font:inherit;color:var(--ink);background:#231b10;border:1px solid var(--line);border-radius:6px;padding:6px 12px;cursor:pointer}
button:hover{background:#30250f}button:focus-visible{outline:2px solid var(--amber);outline-offset:2px}
button[aria-pressed=true],button[aria-current=true]{border-color:var(--amber);color:var(--amber)}
.films{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,430px),1fr));gap:26px 22px;margin-top:16px}
.films p{font-size:13.5px;margin-top:4px}.films .name{margin-top:9px;display:flex;justify-content:space-between;gap:8px}
.films .name span{color:var(--dim);font-size:13px;white-space:nowrap}
.pages{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px}
.pages figcaption{font-size:12.5px;line-height:1.35;color:var(--dim);margin-top:5px}.pages figcaption b{color:var(--ink);font-weight:600}
figure{margin:0}
</style></head><body><main>
<h1>ESCAPEMENT: the display</h1>
<p>Ten clips at 12 frames a second and fifty pages, on 64 by 24 dots at the shape they have on the table. The large display plays the clips in the order of a game, each with the pages it stands between.</p>
<div class="hero"><canvas id="big" width="960" height="432" role="img" aria-label="The display"></canvas>
<div class="cap"><div><b id="nm"></b> <span id="wh"></span></div><span id="tm"></span></div>
<div class="bar"><button id="play" aria-pressed="true">Pause</button><button id="slow" aria-pressed="false">Quarter speed</button><button id="mono" aria-pressed="false">One bit</button></div>
<div class="bar" id="pick"></div></div>
<h2>The clips</h2><p>Each one over and over, on its own.</p><div class="films" id="films"></div>
<h2>The pages</h2><p>What the display says between them. The figures are examples.</p><div id="pages"></div>
</main><script>
const D=@DATA@,$=i=>document.getElementById(i),AMB=['#220e02','#703404','#c46c0a','#ffb828'];
const un=s=>{const b=atob(s),n=b.length/384,o=[];for(let f=0;f<n;f++){const a=new Uint8Array(1536);for(let i=0;i<384;i++){const v=b.charCodeAt(f*384+i);a[i*4]=v>>6;a[i*4+1]=v>>4&3;a[i*4+2]=v>>2&3;a[i*4+3]=v&3}o.push(a)}return o};
let mono=false,on=!matchMedia('(prefers-reduced-motion: reduce)').matches,rate=1;
class Glass{constructor(c){this.c=c;this.g=c.getContext('2d');this.was=null;this.s=c.width/64}
show(a){const s=this.s,h=s*1.2,g=this.g,w=this.was;if(w===a)return;for(let i=0;i<1536;i++){if(w&&w[i]===a[i])continue;const x=i%64*s,y=(i/64|0)*h,v=a[i];g.fillStyle='#0c0500';g.fillRect(x,y,s,h);
if(mono){if(v){const k=[0,.34,.6,.86][v];g.fillStyle='#fff';g.fillRect(x+s*(1-k)/2,y+h*(1-k)/2,s*k,h*k)}}else{g.fillStyle=AMB[v];g.beginPath();g.roundRect(x+s*.1,y+h*.1,s*.8,h*.8,s*.22);g.fill()}}this.was=a}}
D.films.forEach(f=>f.F=un(f.f));D.pages.forEach(p=>p.F=un(p.f));const P=Object.fromEntries(D.pages.map(p=>[p.n,p]));
const big=new Glass($('big')),list=[];
D.films.forEach((f,k)=>{const pg=n=>({name:n+', a page',what:P[n].w,F:P[n].F,len:Math.max(26,P[n].F.length)});
f.at=list.length;f.before.forEach(n=>list.push({...pg(n),film:k}));f.main=list.length;list.push({name:f.t,what:f.w,F:f.F,len:f.F.length*f.loop,film:k,clip:1,s:f.s});f.after.forEach(n=>list.push({...pg(n),film:k}))});
let at=0,fr=0,hold=false;const picks=D.films.map((f,k)=>{const b=document.createElement('button');b.textContent=f.t;b.onclick=()=>{at=f.main;fr=0;cap();big.show(list[at].F[0])};$('pick').append(b);return b});
function cap(){const q=list[at];$('nm').textContent=q.name;$('wh').textContent=q.what;$('tm').textContent=q.clip?q.s.toFixed(2)+' s':'';picks.forEach((b,k)=>b.setAttribute('aria-current',k===q.film))}
const cards=[];const card=(c,F,gap)=>cards.push({g:new Glass(c),F,gap,f:0,seen:false,c});
const see=new IntersectionObserver(es=>es.forEach(e=>{const q=cards.find(q=>q.c===e.target);if(q)q.seen=e.isIntersecting}),{rootMargin:'80px'});
const canvas=(w)=>{const c=document.createElement('canvas');c.width=w;c.height=w*.45;c.setAttribute('role','img');return c};
const el=(t,x)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;return e};
D.films.forEach(f=>{const d=el('div'),c=canvas(640);c.setAttribute('aria-label',f.t);const n=el('div');n.className='name';n.append(el('b',f.t),el('span',f.n+', '+f.s.toFixed(2)+' s'));d.append(c,n,el('p',f.w),el('p',f.doc));$('films').append(d);card(c,f.F,f.loop>1?0:12);see.observe(c)});
let grp='',box;D.pages.forEach(p=>{if(!p.g)return;if(p.g!==grp){grp=p.g;$('pages').append(el('h3',grp[0].toUpperCase()+grp.slice(1)));box=el('div');box.className='pages';$('pages').append(box)}
const d=el('figure'),c=canvas(384),q=el('figcaption');c.setAttribute('aria-label',p.n);q.append(el('b',p.n),document.createTextNode(': '+p.w));d.append(c,q);box.append(d);card(c,p.F,0);see.observe(c)});
function draw(){big.show(list[at].F[fr%list[at].F.length]);cards.forEach(q=>q.seen&&q.g.show(q.F[Math.min(q.f,q.F.length-1)]))}
function step(){if(++fr>=list[at].len){fr=0;at=(at+1)%list.length;cap()}cards.forEach(q=>{if(++q.f>=q.F.length+q.gap)q.f=0})}
let last=0,acc=0;function tick(t){requestAnimationFrame(tick);const dt=Math.min(.2,(t-last)/1000);last=t;if(on){acc+=dt*12*rate;while(acc>=1){acc--;step()}}draw()}
const pl=()=>{$('play').textContent=on?'Pause':'Play';$('play').setAttribute('aria-pressed',on)};
$('play').onclick=()=>{on=!on;pl()};$('slow').onclick=()=>{rate=rate===1?.25:1;$('slow').setAttribute('aria-pressed',rate!==1)};
$('mono').onclick=()=>{mono=!mono;$('mono').setAttribute('aria-pressed',mono);big.was=null;cards.forEach(q=>q.g.was=null)};
pl();cap();requestAnimationFrame(tick);
</script></body></html>
"""


NOTES = {
    "stopped": "Reads at once, and the lamp going out is the moment of it: a bright face with dark hands becomes a dark face with "
               "bright ones. The tremble is a minute and a half either side of the hour, over four frames. The birds are what "
               "makes it a place. Weakest: the birds are five or six dots each and cross the gable for two frames, and the last star is "
               "hard to tell from the last bird. One bit: good; the lit face is solid and the hands are cut out of it.",
    "wound": "The screw, the ball and the rail are where they are on the table: up the right-hand wall, over the clock, down to the left. "
             "The ball goes down three dots before it goes up, which is the spring. The jump of the stopped hand and the numerals that light "
             "behind the ball are the joke, and are small. Weakest of the ten as a picture: it is a diagram of the launch, "
             "well made, and it plays more often than any other. One bit: good.",
    "run": "The mice read by three things: a round ear bigger than the head wants, a tail that streams out, and legs that change on every "
           "frame. The ball is the biggest thing in any of the clips and that is why it is frightening. The head that comes up at the end is "
           "the only mouse seen from in front and is the best of them. Weakest: the eyes in the first two frames are only pairs of dots "
           "until the light comes; and the third mouse is mostly off the glass. One bit: the mice are middle-sized dots under a "
           "bold ear, and hold.",
    "lid": "Made for its top half, which is all of it that the VGA shows: the ball comes down into the mouth, the lid jumps and rings, and then a sun comes up in it, "
           "with the notes going up past it. Whole, on the Hercules, it is a chest with a lock, and then the works and the three buttons under the open lid. Its last "
           "frame is the song's page to the dot, which the script checks: the lid's top edge goes, and the words and the lit button come. Weakest: the lid turns from "
           "a front into an inside between two frames. One bit: the chest is all fine dots under a bold edge, and the sun and the notes are solid.",
    "back": "Seamless: eleven frames, one turn, and frame 0 follows frame 10 as frame 1 follows frame 0. The hand has a trail and the trail is on the "
            "side it came from, so which way it turns is plain in a single frame. The ball is behind the watch in two frames of the "
            "eleven and partly behind it in two more. 4.5 seconds is 4.9 turns; five whole turns are 4.58, and would end the loop on its first picture. One bit: good.",
    "midnight": "The best of them. It has three beats and each is bigger than the last: the hands meet, the number stands, the eyes open. That her "
                "eyes are clocks is seen when the lids are half up, and that they say twelve at once after. The brows are the acting: up with the "
                "lids, then down. In the last five frames only a hand ticks. Weakest: the start, "
                "where the great hand is a single line of dots beside a thick short one. One bit: as good as in amber; it is all outline.",
    "runs": "The longest, and three films: a train of wheels that start one after another, two bells that swing to meet, and `stopped` run the other "
            "way. The rhyme is the point of the third, and needs `stopped` to have been seen. The owl on the gable is nine dots wide: she "
            "reads by her ears and by coming in on wings, and her eyes shut six frames before the end. Weakest: the dark wheels at the start are dim on "
            "dim, and four of the five are only shapes until they light. One bit: good; the hands on the lit face are plain.",
    "missed": "The second best, and the cheapest. The dial is the event and the owl is what it means. She watches the hands down and only then looks at "
              "you, and the lids come half way: disappointed and not cross. The great hand's whole turn backwards is six frames. "
              "Weakest: her pupils are big and the iris is a crescent when she looks aside. One bit: good.",
    "tilt": "The spring is a spring because it is wound tighter before it goes. The gag is the end: the wire comes to rest on a slope and the wheel rolls "
            "off it, so the picture says tilt without the word, and the page after says the word. Weakest: frame 5, where the coils "
            "are too tight for the dots, is a tangle, which for one frame is what is meant. One bit: good, all of it is the bright level.",
    "gameover": "A mouse on its hind legs with a lantern is legible from the frame it comes in. The wheels go out one at a time behind it, whole wheels "
                "and not a moving edge, which is cheaper and reads better. The owl's eyes make it a goodnight and not an ending. Weakest: where "
                "the ear is over a wheel they run together. One bit: good, the wheels are the smallest dots.",
}

MD = """# ESCAPEMENT: the display's clips and pages

Ten clips for the table's 64 x 24 display and %(npages)d pages of words and pictures, all
from `eclips.py` in this directory (run it with no arguments; it rewrites every file
here, this one included). The clips are section 6 of `../DESIGN.md`; the medium, the
format and the rules of cost are `../../clips/CLIPS.md`'s and are not repeated.

**To watch them: `reel.html`.** One file, no network: every clip at its speed on a
display of the table's shape, each between the pages it stands between, and all the pages.

- **The format** is the one `tools/ffdmd.py` reads: `<name>.json` beside `<name>.raw`.
  `<name>.gif`, `<name>-sheet.png` and `mono-<name>.png` are for looking.
- **Packed** is `tools/ffdmd.py`'s own stream, and **units** its worst frame after the
  first: span bytes and eight a row, which is what the guest pays to write one.
- **The bar.** Event Horizon: 200 frames, 26,372 bytes, worst units 575. 640K: 200
  frames, 21,433 bytes, worst units 538. These: %(nframes)d frames, %(blob)s bytes, worst
  units %(units)d. The aim was 21KB and they are over it: a wheel changes most of its teeth
  each time it turns, and this table is wheels. They turn on every second frame for that
  reason, which is also how a clock goes. The first thing to cut is the bells in `runs`,
  seven frames and about 1,900 bytes.
- **Round things** are drawn 1.2 dots wide for one high, which is round on a 320 x 200
  screen. The sheets and the GIFs have square dots and show them a little wide.
- **How they were judged:** from the sheets, frame against frame, in six passes, and from
  the one-bit sheets. Nobody has watched them at speed.

%(table)s

All ten: %(nframes)d frames, %(secs).1f seconds, **%(blob)s bytes packed** as one blob. The
lengths are section 6's.

"""

PAGES_MD = """# The pages

`escenes.json` has them as data, in the form of `../../k640/clips/kscenes.json`;
`escenes.png` is every page with example figures, `mono-escenes.png` the same on a
one-bit card, `page-*.gif` the ones that move. `eclips.py` packs them with
`tools/ffpages.py` as it stands (**%(size)s bytes**; nothing is asked of `ffpages.inc`
that it has not) and holds that file's own decoder to these pictures, both halves of the
blink and three sets of figures.

**The two displays show one canvas** (FLIPPER-SPEC 55), so every page is on both. The
column says which one the player is likely to be looking at.

**What is said, and when**, is the played table's (`../../clockwork/tower/ttables.js`,
`play.src.html`), said shorter where a picture says the rest. Every line ESCAPEMENT says there has its page.

**Order.** A clip first, then its page; but a job done is seen within a second of it (../ROUND7.md, 6). `hoot` and `oclock` give way to the `job` page of
what she asks next, and that to `stand`. While nothing is said `stand` is up, and `job` and
`work` take a turn of 2 seconds in every 8, by turns; while a song plays, `playing` takes
turns with `stand`. From MIDNIGHT until RUNS or MISSED only `strike` is up: a lever, a
mouse or a ride says nothing of its own then, it lights a cell.

**Figures.** WORK, TIME and PULL are 0 to 60; `values` and `widest` in the JSON are the
names and the most characters each was packed for. LEFT is the mice still up on `mousep`,
and what the clock still needs on `ticks`.

| page | what it says | which display | what brings it | until |
|---|---|---|---|---|
%(rows)s

Notes on some of them:

%(notes)s
"""


def write_md(table, blob, size):
    t = W * H / 100.0
    rows = ["| clip | frames | seconds | packed | changed dots, mean | worst | changed rows, mean | worst units |",
            "|---|---|---|---|---|---|---|---|"]
    for st in table:
        rows.append("| `%s` | %d | %.2f | %s | %.1f%% | %.1f%% | %.1f | %d |" % (
            st["name"], st["n"], st["n"] / 12.0, format(st["packed"], ","), sum(st["dots"]) / len(st["dots"]) / t,
            max(st["dots"]) / t, sum(st["rows"]) / float(len(st["rows"])), st["units"]))
    out = [MD % dict(npages=len(PAGES), table="\n".join(rows), nframes=sum(st["n"] for st in table), units=max(st["units"] for st in table),
                     secs=sum(st["n"] / 12.0 for st in table), blob=format(blob, ","))]
    for st in table:
        w = max(st["dots"])
        out += ["## %s (`%s`)\n" % (st["title"], st["name"]), "**Played when:** %s.\n" % st["when"], "**Shows:** %s\n" % st["doc"],
                "- %d frames at 12 a second, %.2f seconds; %s bytes packed; %s dots written after frame 0"
                % (st["n"], st["n"] / 12.0, format(st["packed"], ","), format(sum(st["dots"]), ",")),
                "- changed dots a frame: mean %d, worst %d (frame %d); frame 0 lights %d, the last holds %d"
                % (round(sum(st["dots"]) / float(len(st["dots"]))), w, st["dots"].index(w) + 1, st["first"], st["last"]),
                "", "**How it reads:** %s\n" % NOTES[st["name"]]]
    rows, notes = [], []
    for p in PAGES:
        words, seen = [], set()
        for e in p["elements"]:
            if e["op"] == "text" and (e["s"], e["y"]) not in seen and e["s"] not in "<>":
                seen.add((e["s"], e["y"]))
                words.append(e["s"])
        rows.append("| `%s` | %s | %s | %s | %s |" % (p["name"], " / ".join(words), p["display"], p["when"], p["until"]))
        if p["note"]:
            notes.append("- `%s`: %s" % (p["name"], p["note"]))
    out.append(PAGES_MD % dict(rows="\n".join(rows), notes="\n".join(notes), size=format(size, ",")))
    with open(os.path.join(HERE, "ECLIPS.md"), "w") as fh:
        fh.write("\n".join(out))


def main(argv):
    check = argv[2] if len(argv) > 2 and argv[1] == "--check" else None
    if check:
        os.makedirs(check, exist_ok=True)
    table, paths, all_ = [], [], {}
    for name, fps, fn, title, when, n in CLIPS:
        assert name.isalnum() and name == name.lower() and len(name) <= 8
        frames = all_[name] = fn()
        assert len(frames) == n, (name, len(frames))
        for f in frames:
            assert f.shape == (H, W) and f.dtype == np.uint8 and f.max() < 4
        paths.append(write_clip(name, fps, frames, check))
        dots, rows = F.measure(frames)
        table.append(dict(name=name, n=n, fps=fps, dots=dots, rows=rows, title=title, when=when,
                          doc=" ".join(fn.__doc__.split()), first=int((frames[0] > 0).sum()), last=int((frames[-1] > 0).sum())))
    blob, packed = ffdmd.build(paths, quiet=True)
    for st, (meta, stream, stats) in zip(table, packed):
        st["packed"], st["units"] = len(stream), max(s["units"] for s in stats[1:])
        t = W * H / 100.0
        print("%-9s %2d fr  dots mean %4.1f%% worst %4.1f%% (f%d)  rows mean %4.1f  packed %5d  worst units %d (f%d)"
              % (st["name"], st["n"], sum(st["dots"]) / len(st["dots"]) / t, max(st["dots"]) / t,
                 st["dots"].index(max(st["dots"])) + 1, sum(st["rows"]) / len(st["rows"]), st["packed"], st["units"],
                 [s["units"] for s in stats[1:]].index(st["units"]) + 1))
    if check:
        for st, (meta, stream, stats) in zip(table, packed):
            print("   ", st["name"], [s["bytes"] for s in stats])
    print("the blob: %d bytes" % len(blob))
    size = write_pages(all_["lid"][-1])
    write_reel(all_)
    write_md(table, len(blob), size)
    print("%d pages, %d bytes as tools/ffpages.py packs them" % (len(PAGES), size))


if __name__ == "__main__":
    main(sys.argv)
