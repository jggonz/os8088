#!/usr/bin/env python3
"""kclips.py - the display's videos and pages for the 640K table.

    python3 docs/plans/floppy-flipper/k640/clips/kclips.py [--check DIR]

Deterministic, a few seconds, needs numpy and Pillow. It rewrites everything
beside itself: nine clips in exactly the formats ../../clips/ffclips.py
writes (<name>.json, .raw, .gif, -sheet.png, mono-<name>.png), the still and
scripted pages (kscenes.json, kscenes.png, mono-kscenes.png and the moving
ones as page-*.gif), and KCLIPS.md. The drawing primitives, the renderer and the
measuring are ffclips' own, imported; the two fonts and the packed sizes are
tools/ffdmd.py's, imported. Neither file is changed.

THE MEDIUM: 64 x 24 dots, four levels, 12 frames a second. Every shape is
computed or typed at that size. The cost is the dots that change, so every
clip is something moving over something that does not.

ONE FAMILY OF PICTURES runs through the nine:
  the bank     40 chips, eight across and five down, 16K each: two rows are on
               the board (256K) and three are the table's wall. `post` counts
               the two; `memfull` lights the three; the MEMORY page is the same
               forty.
  the bus      five slots under a rail. `signal` ends on the ON THE BUS page's
               own dots, so the page takes over without a cut.
  the digits   one stroke font, two dots thick: 256K, 640K, 8088, HLT,
               GAME OVER.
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
from ffclips import W, H, blank, put, setd, sprite, line       # noqa: E402

CLIPS = []


def clip(name, title, when, secs, fps=12):
    def deco(fn):
        CLIPS.append((name, fps, fn, title, when, secs))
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


def small(c, s, x, y, v=3, pitch=4):
    """The 3 x 5 font of tools/ffdmd.py (FONT3), at any dot."""
    for k, ch in enumerate(s):
        assert ch == " " or ch in ffdmd.FONT3, "no 3x5 glyph for %r" % ch
        for j, row in enumerate(ffdmd.FONT3[ch].split("/")):
            for i in range(3):
                if row[i] == "1":
                    setd(c, x + k * pitch + i, y + j, v)


def medium(c, s, x, y, v=3, pitch=6):
    """The 5 x 7 font of tools/ffdmd.py (FONT_COLS), at any dot."""
    for k, ch in enumerate(s):
        assert ch == " " or any(ffdmd.glyph(ch)), "no 5x7 glyph for %r" % ch
        for j, bits in enumerate(ffdmd.glyph(ch)):
            for i in range(5):
                if bits >> (4 - i) & 1:
                    setd(c, x + k * pitch + i, y + j, v)


# THE STROKE FONT: polylines on a 4 x 6 field, drawn with a square brush at
# whatever size is asked - so a letter can be 16 dots wide, or turning, or
# being squashed by a dying tube, and is still computed at 64 x 24.
STROKE = {
    "0": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    "1": [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "2": [[(0, 0), (4, 0), (4, 3), (0, 3), (0, 6), (4, 6)]],
    "3": [[(0, 0), (4, 0), (4, 6), (0, 6)], [(1, 3), (4, 3)]],
    "4": [[(0, 0), (0, 4), (4, 4)], [(3, 0), (3, 6)]],
    "5": [[(4, 0), (0, 0), (0, 3), (4, 3), (4, 6), (0, 6)]],
    "6": [[(4, 0), (0, 0), (0, 6), (4, 6), (4, 3), (0, 3)]],
    "7": [[(0, 0), (4, 0), (4, 2), (2, 4), (2, 6)]],
    "8": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)], [(0, 3), (4, 3)]],
    "9": [[(4, 3), (0, 3), (0, 0), (4, 0), (4, 6), (0, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (1, 3), (4, 6)], [(0, 3), (1, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "G": [[(4, 0), (0, 0), (0, 6), (4, 6), (4, 3), (2.4, 3)]],
    "A": [[(0, 6), (0, 0), (4, 0), (4, 6)], [(0, 3.5), (4, 3.5)]],
    "M": [[(0, 6), (0, 0), (4, 0), (4, 6)], [(2, 0), (2, 3.5)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.4, 3)]],
    "O": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    "V": [[(0, 0), (0, 3.5), (2, 6), (4, 3.5), (4, 0)]],
    "R": [[(0, 6), (0, 0), (4, 0), (4, 3), (0, 3)], [(2, 3), (4, 6)]],
}


def stroke(c, ch, x, y, w, h, v=3, t=2, th=None):
    """One stroke letter, its box w x h with the top left at (x, y); the
    brush is t wide and th high. Outside corners lose their dot."""
    th = t if th is None else th
    sx, sy = max(0, w - t), max(0, h - th)
    for pl in STROKE[ch]:
        for (ax, ay), (bx, by) in zip(pl, pl[1:]):
            x0, y0 = x + ax * sx / 4.0, y + ay * sy / 6.0
            x1, y1 = x + bx * sx / 4.0, y + by * sy / 6.0
            n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
            for i in range(n + 1):
                px, py = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                for j in range(th):
                    for k in range(t):
                        setd(c, int(round(px)) + k, int(round(py)) + j, v)


def strokes(c, s, x, y, w, h, gap=2, v=3, t=2, th=None):
    for k, ch in enumerate(s):
        if ch != " ":
            stroke(c, ch, x + k * (w + gap), y, w, h, v, t, th)


def bank(c, x, y, lit, on=3, off=1):
    """The forty chips: eight across, five down, 16K each, the board's own two
    rows first. `lit` of them are lit."""
    for i in range(40):
        r, k = divmod(i, 8)
        box(c, x + 3 * k, y + 4 * r, 2, 3, on if i < lit else off)


# ---------------------------------------------------------------------------
# the bus page, which `signal` ends on
# ---------------------------------------------------------------------------
CARDS = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"]
BALL5 = [".333.", "32333", "33333", "33331", ".331."]
SLOTX = [0, 13, 26, 39, 52]                     # five boxes 11 wide


def slot(c, i, y, level, look):
    """A card slot, 11 x 12, its mouth open at the top. look: 'plain' (not the
    lit one), 'bright' or 'dim' (the lit one, by the blink)."""
    x = SLOTX[i]
    edge = 2 if look == "plain" else 3
    ink = 2 if look == "plain" else 0 if look == "bright" else 3
    fill = {"plain": 0, "bright": 3, "dim": 1}[look]
    frame(c, x, y, 11, 12, edge, fill)
    box(c, x + 3, y, 5, 1, 0)                   # the mouth
    small(c, CARDS[i][0], x + 4, y + 2, ink)
    for k in range(3):                          # its level, three pips
        on = k < level
        v = (0 if look == "bright" else 3) if on else \
            (2 if look == "bright" else 1 if look == "plain" else 0)
        box(c, x + 2 + 3 * k, y + 8, 1 + (k < 2), 2, v)


def rail(c, y):
    for x in range(W):
        setd(c, x, y, 1)


def bus_page(ball, lit, levels, on, text=True, dy=0):
    """ON THE BUS. `ball` the ball's centre column (0..63) or None."""
    c = blank()
    if text:
        small(c, "FLIP TO GET OFF", 0, 0, 3)
    rail(c, 8 + dy)
    if ball is not None:
        sprite(c, BALL5, ball - 2, 6 + dy)
    for i in range(5):
        slot(c, i, 12 + dy, levels[i], "plain" if i != lit else "bright" if on else "dim")
    return c


# ---------------------------------------------------------------------------
# the clips
# ---------------------------------------------------------------------------

@clip("post", "Power on", "LAUNCH, the first ball of a game", 1.3)
def post():
    """A cursor alone in the dark. Then the machine counts its memory: 16K a
    chip, and the chips are the table's own, eight across. It counts the two
    rows that are on the board, gets to 256K, and beeps - the glass rings, the
    sound goes out - and prints OK. The three rows it did not find are left
    standing dark beside the number. They are the wall the player is about to
    break."""
    out = []
    COUNT = [0, 0, 0, 2, 5, 8, 11, 14, 16]
    for f in range(16):
        c = blank()
        if f < 3:
            if f != 1:
                box(c, 1, 11, 6, 2, 3)          # the cursor, waiting
            out.append(c)
            continue
        n = COUNT[min(f, 8)]
        strokes(c, "%03d" % (n * 16), 1, 1, 9, 12, gap=1)
        medium(c, "K", 32, 6)
        bank(c, 41, 3, n)
        if f in (9, 10):                        # the beep
            if f == 9:
                frame(c, 0, 0, W, H, 3)
            box(c, 3, 17, 2, 3, 3)              # a small loudspeaker
            line(c, 5, 16, 5, 20, 3), line(c, 6, 15, 6, 21, 3)
            for r, v in (((4, 3), (8, 3)) if f == 9 else ((8, 1), (12, 2), (16, 2), (20, 1))):
                for a in range(-12, 13):
                    q = a * math.pi / 60
                    y = 18 + 0.85 * r * math.sin(q)
                    if 14 < y < 22.4:
                        put(c, 6 + r * math.cos(q), y, v)
        if f > 10:
            medium(c, "OK", 1, 16, 3)
            if f != 13:
                box(c, 14, 21, 6, 2, 3)
        out.append(c)
    return out


@clip("signal", "The signal", "LAUNCH, every ball after a game's first", 1.3)
def signal():
    """The ANY key goes down. A pulse leaves it and runs up a trace of the
    board, and the view climbs after it: vias, a chip, other traces falling
    away below. It turns on to the bus, slows, and is a ball again, over the
    five slots, exactly where the page that follows has it."""
    # the world is 112 rows: 0..23 is the bus page, 88..111 the keyboard
    path = [(31, 97), (31, 82), (43, 70), (43, 56), (30, 43), (30, 36), (40, 26),
            (62, 26), (63, 25), (63, 8), (50, 8)]
    pts = []
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        n = int(max(abs(bx - ax), abs(by - ay)))
        for i in range(n):
            pts.append((int(round(ax + (bx - ax) * i / n)), int(round(ay + (by - ay) * i / n))))
    pts.append(path[-1])
    others = [[(5, 111), (5, 76), (11, 70), (11, 27)],
              [(55, 111), (55, 60), (50, 55), (50, 38)],
              [(24, 88), (24, 62), (19, 57), (19, 30)],
              [(59, 111), (59, 34)]]
    vias = [(5, 84), (55, 73), (24, 72), (11, 50), (50, 37), (59, 33), (11, 26),
            (43, 62), (30, 39), (31, 88), (19, 29)]

    def scene(s, press, head, ball):
        c = blank()

        def put_w(x, y, v):
            if 0 <= y - s < H:
                put(c, x, y - s, v)
        for tr in [path] + others:
            for (ax, ay), (bx, by) in zip(tr, tr[1:]):
                n = int(max(abs(bx - ax), abs(by - ay)))
                for i in range(n + 1):
                    put_w(int(round(ax + (bx - ax) * i / n)), int(round(ay + (by - ay) * i / n)), 1)
        for x, y in vias:
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                put_w(x + dx, y + dy, 2)
            if 0 <= y - s < H:
                setd(c, x, y - s, 0)
        # a chip beside the trace
        for (cx, cy, cw, ch) in ((29, 62, 10, 9), (38, 33, 9, 12)):
            if -ch < cy - s < H and cy - s + ch > 0:
                y0 = cy - s
                for j in range(1, ch - 1, 2):
                    if 0 <= y0 + j < H:
                        setd(c, cx - 1, y0 + j, 2)
                        setd(c, cx + cw, y0 + j, 2)
                for j in range(ch):
                    if 0 <= y0 + j < H:
                        c[y0 + j, cx:cx + cw] = 2 if j in (0, ch - 1) else 0
                        c[y0 + j, cx] = c[y0 + j, cx + cw - 1] = 2
        # the keyboard
        if s > 88 - H + 8:
            y0 = 98 - s
            for x in (-9, 48):
                frame(c, x, y0, 25, 12, 1, 0)
                box(c, x + 3, y0 + 2, 19, 1, 1)
            d = 1 if press else 0
            if d and 0 <= y0 < H:
                box(c, 18, y0, 28, 1, 0)
            frame(c, 18, y0 + d, 28, 12, 3, 3 if press == 2 else 0)
            medium(c, "ANY", 23, y0 + d + 3, 0 if press == 2 else 3)
        # the bus page's own dots
        if s < H:
            b = bus_page(None, 0, [0] * 5, True, text=False)
            for y in range(H):
                if 0 <= y - s < H:
                    m = b[y] > 0
                    c[y - s][m] = np.maximum(c[y - s][m], b[y][m]) if y == 8 else b[y][m]
                    if y >= 12:
                        c[y - s] = b[y]
        # the pulse
        if head is not None:
            for k in range(16):
                i = head - k
                if 0 <= i < len(pts):
                    x, y = pts[i]
                    v = 3 if k < 7 else 2
                    put_w(x, y, v)
                    if k < 3:
                        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            put_w(x + dx, y + dy, 3 if k == 1 else 2)
        if ball is not None and s == 0:
            sprite(c, BALL5, ball - 2, 6)
        return c
    L = len(pts) - 1
    #        0     1     2   3   4   5   6   7   8   9   10  11
    HEAD = [None, None, 0, 7, 17, 30, 45, 61, 76, 92, 107, 121]
    VIEW = [88, 88, 88, 84, 74, 61, 47, 33, 21, 10, 3, 0]
    out = [scene(VIEW[f], {1: 2, 2: 1}.get(f, 0), HEAD[f], None) for f in range(12)]
    for f in range(12, 16):
        out.append(bus_page([57, 54, 52, 51][f - 12], 0, [0] * 5, f != 15, text=False))
    signal.facts = ["the pulse's path is %d dots; the last frame is the ON THE BUS page without its words" % L]
    return out


# THE CHAMELEON. Six inks: three are the display's shades and three are what an
# engraver does for colours - lines, a weave, a slant - so all six can be told
# apart in one hue, or in none.
INKS = [lambda x, y: 3,
        lambda x, y: 1,
        lambda x, y: 3 if y % 2 else 1,
        lambda x, y: 2,
        lambda x, y: 3 if (x + y) % 2 else 0,
        lambda x, y: 2 if (x - y) % 3 else 0]
# the body and the head with its casque, facing right, as a polygon in dots
BODY = [(18, 14), (19, 10), (22, 6), (26, 3), (30, 2), (34, 3), (37, 5), (38, 5), (37, 1), (39, 0), (43, 1), (48, 4),
        (52, 8), (55, 11), (55, 13), (50, 15), (44, 15), (39, 17), (32, 18), (24, 18), (19, 17)]
CREST = [(20, 6), (23, 3), (26, 1), (29, 0), (32, 1), (35, 2)]
LEGS = [[(25, 16), (22, 18), (25, 20)], [(38, 15), (42, 18), (40, 20)]]
EYE = (45, 7)


def _chameleon():
    """-> ({dot: how far along the animal it is, 0 the tail's tip to 1 the
    snout}, the tail's own line): computed once, at 64 x 24. The bands lean
    with the ribs, so they are arcs and not posts."""
    def along(x, y):
        return 0.34 + 0.66 * min(1.0, max(0.0, (x - 18 + 0.05 * (y - 9) ** 2) / 38.0))
    im = Image.new("1", (W, H))
    ImageDraw.Draw(im).polygon(BODY, fill=1)
    at = {(x, y): along(x, y) for y in range(H) for x in range(W) if im.getpixel((x, y))}
    body = set(at)
    for leg in LEGS:
        for (ax, ay), (bx, by) in zip(leg, leg[1:]):
            for i in range(17):
                x, y = ax + (bx - ax) * i / 16.0, ay + (by - ay) * i / 16.0
                for u in (-1, 0, 1):
                    q = (int(round(x)) + u, int(round(y)))
                    at.setdefault(q, along(*q))
    coil = {}
    for i in range(601):                        # the tail: a coil, wound inward and thinning
        k = i / 600.0
        q, r = 0.45 + k * 3.05 * math.pi, 9.4 - 8.2 * k
        x, y = 9.8 + r * math.cos(q), 12.6 + 0.86 * r * math.sin(q)
        d = (int(round(x)), int(round(y)))
        if d not in body:
            coil.setdefault(d, 0.34 * (1 - k))
            if k < 0.45:
                for u, v in ((1, 0), (0, 1)):
                    e = (d[0] + u, d[1] + v)
                    if e not in body:
                        coil.setdefault(e, 0.34 * (1 - k))
    return at, coil


CHAM, COIL = _chameleon()


def chameleon(front, turn, eye="ahead", fly=None, tongue=None):
    """front: how far the inks have come (0 none, 1 to the snout); turn: how
    many bands they have moved on. eye: ahead, shut, up, or you. The outline
    is always bright, so the animal is there whatever it is wearing."""
    c = blank()
    for x in range(14, W):                      # the branch, and a twig
        setd(c, x, 21, 2), setd(c, x, 22, 1)
    for x, y in ((57, 20), (58, 19), (59, 18), (60, 18), (59, 17)):
        setd(c, x, y, 2)

    def ink(t, x, y):
        return INKS[(int(t * 7.999) - turn) % 6](x, y)
    for (x, y), t in COIL.items():
        # (two dots thick: too thin for a hatching, so the shade nearest it)
        setd(c, x, y, (3, 1, 3, 2, 3, 2)[(int(t * 7.999) - turn) % 6] if t < front else 3)
    for (x, y), t in CHAM.items():
        edge = any((x + u, y + v) not in CHAM for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        setd(c, x, y, 3 if edge else ink(t, x, y) if t < front else 0)
    for x, y in CREST:
        setd(c, x, y, 3)
    for x, y in ((24, 20), (27, 20), (39, 20), (42, 20)):       # the feet have hold of the branch
        setd(c, x, y, 3), setd(c, x, y + 1, 3)
    ex, ey = EYE                                # the turret: a ring, and an eye loose in it
    for dy in range(-4, 5):
        for dx in range(-4, 5):
            r = dx * dx + dy * dy
            if r <= 18 and (ex + dx, ey + dy) in CHAM:
                setd(c, ex + dx, ey + dy, 0 if r > 10 or r <= 5 else 3)
    if eye == "shut":
        box(c, ex - 2, ey, 5, 1, 3)
    else:
        dx, dy = {"ahead": (1, 0), "up": (1, -1), "you": (0, 0)}[eye]
        if eye == "you":
            box(c, ex - 1, ey - 1, 3, 3, 3)
        else:
            box(c, ex + dx - (dy == 0), ey + dy, 2, 2, 3)
    for x in range(48, 55):                     # the mouth
        setd(c, x, 12, 0 if front > 1 else 3)
    if tongue:
        line(c, 55, 11, tongue[0], tongue[1], 3)
        box(c, tongue[0] - 1, tongue[1] - 1, 3, 3, 3)
    if fly:
        x, y, wings = fly
        setd(c, x, y, 3), setd(c, x + 1, y, 3)
        for u in ((-1, 2) if wings else (0, 1)):
            setd(c, x + u, y - 1, 2)
    return c


@clip("video", "Video", "VIDEO fitted; the bus holds the ball while it plays", 1.5)
def video():
    """How do four shades of one amber say that colour has come? A chameleon.
    It is a line drawing on a one-bit card, sitting on a branch. It blinks.
    Then ink runs up it from the coil of its tail to its snout, a band at a
    time, and no two bands are alike: three shades, and three hatchings, which
    is how an engraver has always printed a colour in black. The bands go on
    moving up the body, which is the palette cycling, and the whole table is
    about to do it. A fly has been about all this time. The eye turns to it;
    the tongue is out and back in two frames; and the eye turns to you."""
    out = []
    for f in range(18):
        front = [0, 0, 0, 0, .22, .42, .6, .8, 1.01][min(f, 8)]
        turn = [0, 1, 1, 2, 2, 3][min(max(0, f - 8), 5)]
        eye = "shut" if f == 2 else "up" if 10 <= f < 15 else "you" if f >= 15 else "ahead"
        fly = (59 + (0, 1, 1, 0)[f % 4], 5 + (0, 0, 1, 1)[f % 4], f % 2) if f < 13 else None
        tongue = {13: (60, 5), 14: (57, 9)}.get(f)
        out.append(chameleon(front, turn, eye, fly, tongue))
    return out


@clip("disk", "The drive", "DISK: the drive has the ball and reads the next program", 2.0)
def disk():
    """A 5.25-inch disk slides in from the left and the lever drops. It spins
    up. The head comes in from the right on its arm, over the disk, one track
    at a time: a knock and a wait, a knock and a wait. At the last track the
    ring under it lights, the data runs back along the arm, and out of the end
    of it comes the name of what was found."""
    out = []
    SX = [-19, -9, -3, 0]
    HEADX = {6: 58, 7: 45, 8: 34, 9: 26, 10: 26, 11: 23, 12: 23, 13: 20, 14: 20, 15: 17}
    NAME = "AUTOEXEC"
    for f in range(24):
        c = blank()
        dx = SX[min(f, 3)]
        frame(c, dx, 0, 24, 24, 2, 0)           # the jacket, and its notch
        for y in (3, 4):
            setd(c, dx + 23, y, 0), setd(c, dx + 22, y, 2)
        cx, cy = dx + 11.5, 11.5
        t = max(0, f - 5)
        a = 0.6 + 0.35 * min(t, 3) ** 1.5 + 0.8 * max(0, t - 3)
        for y in range(1, 23):                  # the disk: a sheen that turns with it
            for x in range(max(0, dx + 1), max(0, dx + 23)):
                r = math.hypot(x - cx, y - cy)
                if 4.4 < r < 10.4:
                    q = (math.atan2(y - cy, x - cx) - a) % math.pi
                    c[y, x] = 2 if q < 0.62 else 1
                elif 2.6 < r <= 4.4:
                    c[y, x] = 3
        if f == 4:                              # the lever
            box(c, 26, 1, 2, 22, 3)
            for y in (4, 11, 18):
                box(c, 30, y, 3, 1, 2)
        elif f == 5:
            box(c, 26, 1, 2, 22, 2)
        if f >= 6:
            hx = HEADX.get(f, 17)
            if f >= 16:                         # the track being read
                rr = hx + 1.5 - cx
                for x, y in F.ring_dots(cx, cy, rr, rr):
                    setd(c, x, y, 3)
            box(c, hx - 1, 8, 7, 8, 0)
            box(c, hx - 1, 10, W, 4, 0)
            box(c, hx + 5, 11, W - hx - 5, 2, 2)
            knock = f in (11, 13, 15)
            frame(c, hx, 9, 5, 6, 3, 3 if knock or f > 15 else 0)
            if f >= 16:                         # the data, running back
                for k in range(8):
                    x = hx + 6 + (k * 8 + (f - 16) * 4) % 56
                    if x < W and x - hx - 6 <= (f - 15) * 14:
                        box(c, x, 11, 3, 2, 3)
        if f >= 9:
            small(c, "A:", 28, 3, 2)
        if f >= 17:
            small(c, NAME[:(f - 16) * 3], 28, 17, 3)
        out.append(c)
    return out


@clip("halt", "HLT", "HALT: the captive ball reaches the top and the whole table stops", 1.6)
def halt():
    """Instructions go by on a belt, one after another, as they do all game.
    One of them is HLT. It gets to the middle and everything stops at once: the
    picture tears, is caught half drawn with HLT cut across, and nothing on
    the glass moves by a single dot for more than half a second. That is the
    joke: the display has stopped too. Then the tear closes, and on it goes."""
    out = []
    for f in range(20):
        c = blank()
        if f < 7:
            hx = 21 - (6 - f) * 9               # HLT's own box
            for x in range(W):
                m = (x - f * 9) % 6
                if m < 3:
                    setd(c, x, 4, 1), setd(c, x, 19, 1)
            for k in range(-2, 5):
                x = hx + 23 * k
                nm = "HLT" if k == 0 else ["JMP", "MUL", "ADD", "NOP"][k - 1] if k > 0 else ["ADD", "NOP"][-k - 1]
                frame(c, x, 6, 21, 12, 3 if k == 0 else 1, 0)
                medium(c, nm, x + 2, 8, 3 if k == 0 else 2)
            out.append(c)
            continue
        big = blank()
        strokes(big, "HLT", 5, 2, 16, 20, gap=3, t=4)
        if f == 7:                              # the stop: the box flashes
            c = out[-1].copy()
            frame(c, 21, 6, 21, 12, 3, 3)
            medium(c, "HLT", 23, 8, 0)
            for y in (1, 22):
                box(c, 24, y, 15, 1, 3)
            out.append(c)
            continue
        if f < 18:
            t = [(-10, 12, -4), (6, -8, 9), (0, 0, 5)][min(f - 8, 2)]
            bands = ((0, 8, t[0]), (8, 15, t[1]), (15, 24, t[2]))
        else:
            bands = ((0, 24, 0),)
        for y0, y1, s in bands:
            for y in range(y0, y1):
                for x in range(W):
                    if 0 <= x - s < W and big[y, x - s]:
                        c[y, x] = big[y, x - s]
        if f < 18:                              # the seams
            for y in (8, 15) if f < 10 else (15,):
                for x in range(W):
                    if c[y, x] == 0 and (x * 5 + y) % 7 < 3:
                        c[y, x] = 1
        out.append(c)
    return out


def chip(c, x, y, st):
    """A memory chip, 7 x 7 with its legs. 0 found dark, 1 flaring, 2 lit."""
    legs, edge, body = {0: (1, 1, 0), 1: (3, 3, 3), 2: (3, 2, 2)}[st]
    for k in range(3):
        setd(c, x + 1 + 2 * k, y, legs), setd(c, x + 1 + 2 * k, y + 6, legs)
    frame(c, x, y + 1, 7, 5, edge, body)
    if st == 2:
        setd(c, x + 1, y + 3, 0)


@clip("memfull", "640K", "MEMFULL: the last of the 24 chips", 1.8)
def memfull():
    """The table's wall, three rows of eight, dark. Light runs through it from
    corner to corner, each chip flaring as it is found. It runs through once
    more, and this time what it leaves behind is not chips but the number they
    make: 640K. Then the one thing that was ever said about it."""
    out = []
    for f in range(22):
        c = blank()
        for r in range(3):
            for k in range(8):
                when = 1 + int(round((k + 2.0 * r) * 0.62))
                chip(c, 8 * k, 8 * r, 0 if f < when else 1 if f == when else 2)
        edge = (f - 9) * 11                     # the second light
        if f >= 10:
            n = blank()
            strokes(n, "640", 5, 1, 11, 15, gap=2)
            strokes(n, "K", 45, 1, 12, 15)
            c[:, :min(W, edge)] = n[:, :min(W, edge)]
            box(c, edge, 0, 3, H, 3)
        if f >= 16:
            small(c, "IS ENOUGH"[:[2, 6, 9][min(f - 16, 2)]], 14, 18, 3)
        out.append(c)
    return out


def the_one(c, ang, fx=50.0, v=3):
    """The parity bit: a 1 thirteen dots high with its flag and its foot,
    turned `ang` degrees about the foot (90 is flat on its back)."""
    q = math.radians(ang)
    fy = 17.0 - abs(math.sin(q))
    dots = [(i / 2.0, t) for i in range(25) for t in (0, 1)] + [(11, -1), (0, -1), (0, 2)]
    for i, t in dots:
        setd(c, fx + i * math.sin(q) + t * math.cos(q), fy - i * math.cos(q) + t * math.sin(q), v)


@clip("parity", "PARITY CHECK 1", "TILT", 1.6)
def parity():
    """A byte and its parity bit, standing in a row. The table is shaken, and
    the bit at the end, which has nobody beside it, rocks, goes past the point
    and falls over. Then black, and the machine's own message for its own
    fault, in its own flat way: PARITY CHECK, and there is the 1, still lying
    where it fell. It has tilted."""
    out = []
    BITS = "10110010"
    ANG = [0, -7, 8, -12, 15, 24, 45, 72, 90, 90]
    for f in range(20):
        c = blank()
        sh = {1: -1, 2: 1, 3: -1, 4: 1}.get(f, 0)
        if f < 10:
            for x in range(W):
                setd(c, x, 18, 3 if f == 8 else 1)
            for k, b in enumerate(BITS):
                x = 1 + 6 * k + sh
                if b == "1":
                    box(c, x + 1, 5, 2, 13, 2)
                    setd(c, x, 6, 2)
                else:
                    frame(c, x, 5, 5, 13, 2)
            the_one(c, ANG[f], 51.0 + sh)
            if f == 8:                          # the dust it raises
                for x, y in ((50, 13), (54, 11), (58, 12), (62, 10), (57, 8)):
                    setd(c, x, y, 2)
        else:
            if f > 10:
                medium(c, "PARITY", 9, 1, 3)
                medium(c, "CHECK", 15, 11, 3)
            the_one(c, 90, 51.0)
        out.append(c)
    return out


MB, DK = 4, 5                                   # the menu bar's and the Dock's rows
POINTER = ["3....", "33...", "333..", "3333.", "33333", "333..", "3.33."]
DRIVE = ["330030033", "330030033", "330000033", "333333333", "300000003", "303333303", "303333303", "303333303"]


def desktop(rows=H, drives=1, tiles=5, ptr=None, hot=False, zoom=None, win=None, typed=0, caret=False):
    """os8088's desktop at 64 x 24: a white menu bar with the chip and two
    menus, the grey, drive A at the right, the Dock along the bottom."""
    c = blank()
    for y in range(rows):
        for x in range(W):
            c[y, x] = 3 if y < MB - 1 or y > H - DK else 0 if y in (MB - 1, H - DK) else 2 * ((x + y) & 1)
    box(c, 2, 0, 3, 3, 0)                       # the chip and its legs
    for x in (1, 5):
        setd(c, x, 0, 0), setd(c, x, 2, 0)
    box(c, 9, 1, 6, 1, 0), box(c, 18, 1, 9, 1, 0)
    if drives:                                  # drive A, black on white; white on black when hit
        box(c, 51, 4, 11, 10, 0)
        for j, r in enumerate(DRIVE):
            for i, ch in enumerate(r):
                setd(c, 52 + i, 5 + j, 3 - int(ch) if hot else int(ch))
        if hot:
            frame(c, 51, 4, 11, 10, 3)
    for i in range(tiles):
        frame(c, 2 + 7 * i, H - 4, 6, 4, 0)
    if win:
        x, y, w, h = win
        box(c, x + 1, y + 1, w, h, 0)           # its shadow
        frame(c, x, y, w, h, 0, 3)
        box(c, x + 2, y + 2, w - 4, 1, 0)       # the title bar's stripe, the close box
        box(c, x + 3, y + 1, 5, 3, 3)
        frame(c, x + 4, y + 1, 3, 3, 0)
        box(c, x + 1, y + 4, w - 2, 1, 0)
        strokes(c, "HELLO"[:typed], x + 3, y + 6, 6, 7, v=0, th=1)
        if caret:
            box(c, x + 3 + 8 * typed, y + 6, 1, 7, 0)
    if zoom:
        x, y, w, h = zoom
        for i in range(w):
            for yy in (y, y + h - 1):
                setd(c, x + i, yy, 3 if i % 4 < 2 else 0)
        for j in range(h):
            for xx in (x, x + w - 1):
                setd(c, xx, y + j, 3 if j % 4 < 2 else 0)
    if ptr:                                     # the arrow, with a dark edge of its own
        for j, r in enumerate(POINTER):
            for i, ch in enumerate(r):
                if ch != ".":
                    for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        setd(c, ptr[0] + i + u, ptr[1] + j + v, 0)
        sprite(c, POINTER, ptr[0], ptr[1])
    return c


@clip("boot", "It boots", "BOOT: the system disk, the machine finished and every program run", 3.5)
def boot():
    """os8088 starts, on its own terms. First its loading screen: 8088 in
    strokes, turning like a coin over a bar that fills. Then the desktop is
    painted from the top down - the menu bar with its chip, the grey, the
    drive, the Dock - and the Dock fills, a tile for each of the five
    programs that were run. The pointer goes to the drive; twice; the frame
    flies out; and there is a window, and in it the word a computer should say
    first."""
    out = []
    TURN = [90, 58, 12, -34, -78, -122, -160, -194, -236, -282, -334, -360, -360]
    FILL = [0, 4, 9, 13, 18, 24, 29, 34, 39, 43, 47, 50, 50]
    for f in range(13):
        c = blank()
        k = math.cos(math.radians(TURN[f]))
        for i, ch in enumerate("8088"):
            m = 32 + (-22.5 + 15 * i) * k       # the digit's middle
            w = max(2, int(round(12 * abs(k))))
            stroke(c, ch, int(math.floor(m - w / 2.0 + 1e-6)), 1, w, 15, 3 if abs(k) > .5 else 2,
                   2 if w > 5 else 1, 2)
        frame(c, 6, 19, 52, 4, 2)
        box(c, 7, 20, FILL[f], 2, 3)
        out.append(c)
    for r in (6, 12, 18):
        out.append(desktop(rows=r, drives=0, tiles=0))
    P = [None, (28, 13), (32, 13), (39, 12), (47, 11), (54, 10), (58, 9)]
    for f in range(7):                          # 16..22
        out.append(desktop(drives=min(1, f), tiles=max(0, min(5, f - 1)), ptr=P[f]))
    for h in (True, False, True):               # 23..25: click, click
        out.append(desktop(ptr=P[-1], hot=h))
    out.append(desktop(ptr=P[-1], hot=True, zoom=(33, 5, 22, 9)))
    out.append(desktop(ptr=P[-1], hot=True, zoom=(16, 4, 38, 13)))
    WIN = (3, 3, 46, 15)
    out.append(desktop(ptr=P[-1], win=WIN))
    for f in range(29, 42):
        n = max(0, min(5, (f - 28) // 1 - 1))
        out.append(desktop(ptr=P[-1], win=WIN, typed=n, caret=f < 35 or (f // 3) % 2 == 1))
    return out


@clip("gameover", "The tube goes off", "GAMEOVER", 1.8)
def gameover():
    """The words, and somebody turns the set off. The picture is squashed flat
    from above and below, is a white line across the glass, draws in from both
    ends to a dot, and the dot stays - as it did, after bedtime - and fades."""
    out = []
    for f in range(22):
        c = blank()
        if f < 8:
            hh = [24, 24, 24, 24, 24, 16, 8, 4][f]
            top = (24 - hh) / 2.0
            lh = max(1, int(round(hh * 10 / 24.0)))
            th = 2 if hh >= 16 else 1
            strokes(c, "GAME", 3, top + hh / 24.0, 13, lh, gap=2, th=th)
            strokes(c, "OVER", 3, top + hh * 13 / 24.0, 13, lh, gap=2, th=th)
        elif f == 8:
            box(c, 0, 11, W, 2, 3)
        elif f < 13:
            half = [27, 17, 8, 3][f - 9]
            box(c, 32 - half, 11, 2 * half, 2, 3)
            if f == 12:
                box(c, 31, 9, 2, 6, 2), box(c, 26, 11, 12, 2, 2), box(c, 30, 11, 4, 2, 3)
        else:
            v = [3, 3, 3, 2, 2, 1, 1, 0, 0][f - 13]
            if v:
                box(c, 31, 11, 2, 2, v)
        out.append(c)
    return out


# ---------------------------------------------------------------------------
# the pages: words and small drawn things, for the text layer
# ---------------------------------------------------------------------------
# A page is a list of elements, drawn in order, and kscenes.json is that list:
# what is below draws the previews from the JSON's own data and nothing else.
#   text   font "3x5" (pitch 4) or "5x7" (pitch 6), x, y the top left dot, s
#          the words with {FIGURES}, level; align "center" (in the middle by its
#          dots: FLIPPER-SPEC 107) or "right" (ending at column 62); `blink` "on" or "off" shows it in
#          one half of the lamps' blink only
#   box    x, y, w, h, level; `upto` and `step`: only if the value `upto` is
#          `step` or more                frame  the same, an outline
#   sprite name, x, y                  a picture from "sprites"
#   bar    x, y, w, h, value, max, level, ground (what is left of it), seg
#          [on, off] cuts it into cells
#   bank   x, y, value                 the forty chips, 2 x 3 dots on 3 x 4
#   slots  y, lit, levels              the five slots (sprites slot_*)
#   ball   y, value                    the 5 x 5 ball centred on a figure
def T(s, x, y, level=3, font="3x5", **k):
    return dict([("op", "text"), ("font", font), ("x", x), ("y", y), ("s", s), ("level", level)] + sorted(k.items()))


def mid(s, y, level=3, font="3x5", **k):
    """A line in the middle by its own dots, with the figures it has (ffdmd.py middle())."""
    return T(s, None, y, level, font, align="center", **k)


# THE FRAME of a page with a score (FLIPPER-SPEC 107), every table's: ffdmd.py has its rows
Y0, YR, YA, YB, YC = ffdmd.Y_SCORE, ffdmd.Y_RULE, ffdmd.Y_A, ffdmd.Y_B, ffdmd.Y_CLOCK
RULE = dict(op="box", x=2, y=YR, w=60, h=1, level=1)
SCORE = [mid("{SCORE}", Y0, 3, "5x7"), RULE]
UP, LOW, ANY = "upper", "lower", "either"
SPRITES = {
    "ball9": ["..33333..", ".3322233.", "332222223", "322222223", "322222222", "322222221", "332222211", ".3322211.", "..32111.."],
    "bug": ["3.......3", ".3.333.3.", "..33333..", "3.32223.3", ".3322233.", "..32223..", ".3322233.", "3.32223.3", "..33333..", ".3.333.3.", "3.......3"],
    "chips": ["3.3.3.....", "3333333...", "3222223...", "3222223...", "3333333...", "3.3.3.....", ".....3.3.3", "...1111111", "...1.....1", "...1.....1", "...1111111", ".....1.1.1"],
    "cpu": ["....33....", "...3333...", "..333333..", "....33....", "....33....", "..........", ".22222222.", "2222222222", ".22222222.", "2222222222", ".22222222.", ".........."],
    "slots3": ["33.33.33.3", "3..3..3..3", "3.33.33.33", "3..3..3..3", "3.33.33.33", "3..3..3..3", "3333333333", "..........", ".3...3...3", ".3...3...3", "333.333.33", ".3...3...3"],
    "screen": ["3333333333", "3........3", "3...33...3", "3..3333..3", "3..3333..3", "3...33...3", "3........3", "3333333333", "....33....", "..222222.."],
    "disk": ["3333333333", "3........3", "3...33...3", "3..3..3..3", "3..3..3..3", "3...33...3", "3........3", "3...33...3", "3...33...3", "3333333333"],
    "key": ["33333333333333", "3............3", "3............3", "3............3", "3............3", "3............3", "3............3", "3............3", "33333333333333"],
    "keydown": ["33333333333333"] * 9,
}
for _look in ("plain", "bright", "dim"):
    _c = blank()
    slot(_c, 0, 0, 0, _look)
    SPRITES["slot_" + _look] = ["".join(str(int(v)) for v in r[:11]) for r in _c[:12]]

CARD_WORDS = {                                  # card: a line and a line for levels 1, 2, 3
    "VIDEO": [("FOUR COLORS", "2 MORE CARDS"), ("SIXTEEN COLORS", "1 MORE CARD"), ("256 COLORS", "VIDEO IS FULL")],
    "SOUND": [("THREE VOICES", "SPEAKER KICKS"), ("FM SYNTHESIS", "1 MORE CARD"), ("16-BIT STEREO", "SOUND IS FULL")],
    "MEMORY": [("BONUS X2", "AT BALL'S END"), ("BONUS X3", "AT BALL'S END"), ("BONUS X4", "MEMORY IS FULL")],
    "DISK": [("DRIVE A IS OPEN", "SHOOT IT"), ("DISKS SCORE X2", "SHOOT DRIVE A"), ("DRIVE ALWAYS LIT", "DISK IS FULL")],
    "TURBO": [("SPACE FOR TURBO", "RUNS 12 SECONDS"), ("MORE COOLING", "RUNS 16 SECONDS"), ("MORE COOLING", "RUNS 20 SECONDS")],
}
VIDEO_ON = {"cga": ["CYAN AND MAGENTA", "GREEN AND RED", "CYAN RED WHITE"],       # ../KPROPS.md's colour sets
            "herc": ["MORE LIGHT", "MORE STILL", "ALL THE LIGHT"]}
assert all(4 * len(s) - 1 <= W for v in VIDEO_ON.values() for s in v)
PROGRAMS = [("DEBUG", "DEBUG", "CATCH THE BUG", "bug", ["CATCH", "THE BUG"]),
            ("MEMTEST", "MEMTEST", "HIT THE CHIPS", "chips", ["HIT", "THE CHIPS"]),
            ("BENCHMARK", "BENCHMARK", "HIT THE CPU HARD", "cpu", ["HIT THE", "CPU HARD"]),
            ("RECALC", "RECALC", "ANY 3 SLOTS", "slots3", ["THROUGH", "ANY 3 SLOTS"]),
            ("SCR SAVER", "SAVER", "TOUCH ANYTHING", "screen", ["TOUCH", "ANYTHING"])]
PAGES = []


def page(name, group, display, when, until, els, note="", **ex):
    PAGES.append(dict(name=name, group=group, display=display, when=when, until=until, elements=els,
                      example=ex, note=note))


page("anykey", "waiting", LOW, "SERVE: the ball lies on the keyboard", "LAUNCH (the clip)",
     SCORE[:1] + [dict(op="sprite", name="key", x=26, y=9, blink="on"), dict(op="sprite", name="keydown", x=26, y=9, blink="off"),
                  T("PRESS", 4, 11), T("ANY", 28, 11, 3, blink="on"), T("ANY", 28, 11, 0, blink="off"), T("KEY", 44, 11),
                  mid("BALL {BALL} OF {BALLS}", 19, 2)],
     "The ANY key goes down and up at the lamps' blink. No rule: the key's frame stands where it was.", SCORE="188,400", BALL="2", BALLS="3")
page("onbus", "waiting", UP, "ONBUS: the ball rides the bus, from the launch, a slot or the drive", "OFFBUS",
     [T("FLIP TO GET OFF", 0, 0), dict(op="box", x=0, y=8, w=64, h=1, level=1), dict(op="ball", y=6, value="BALLX"),
      dict(op="slots", y=12, lit="LIT", levels="LEVELS")],
     "The ball's column is 5 + 13 * (x - 24) / 32 for the ball's world x, 24 to 152: the slots are at 32 apart on the "
     "table and 13 here. The lit slot is the only one ever filled, in both halves of the blink. On the last of the four "
     "turns the words are LAST STOP, at column 14.", BALLX=31, LIT=0, LEVELS=[1, 1, 0, 0, 0])
page("laststop", "waiting", UP, "ONBUS, the fourth turn: it is about to drop by itself", "OFFBUS",
     [T("LAST STOP", 14, 0, blink="on"), dict(op="box", x=0, y=8, w=64, h=1, level=1), dict(op="ball", y=6, value="BALLX"),
      dict(op="slots", y=12, lit="LIT", levels="LEVELS")], BALLX=57, LIT=1, LEVELS=[1, 0, 0, 0, 0])
for _i, _c in enumerate(CARDS):
    for _l in range(3):
        _a, _b = CARD_WORDS[_c][_l]
        _x = [dict(op="box", x=44 + 7 * k, y=Y0 + 1, w=6, h=5, level=3 if k <= _l else 1, **({"blink": "on"} if k == _l else {}))
              for k in range(3)]
        page("%s%d" % (_c.lower(), _l + 1), "a card", UP, "CARD(%d), the slot now at %d" % (_i, _l + 1), "3 s",
             [T(_c, 0, Y0, 3, "5x7")] + _x + [RULE, mid(_a, YA), mid(_b, YB, 2)],
             ("On a CGA the first line is %s; on a Hercules, %s." % (VIDEO_ON["cga"][_l], VIDEO_ON["herc"][_l])) if _c == "VIDEO" else "")
page("cardfull", "a card", UP, "CARDFULL(i)", "2 s",
     [T("{CARD}", 0, Y0, 3, "5x7")] + [dict(op="box", x=44 + 7 * k, y=Y0 + 1, w=6, h=5, level=3) for k in range(3)] +
     [RULE, mid("{CARD} OK", YA), mid("{POINTS}", YB, 2)],
     "Not while a program or BOOT runs, whose page it would cover: the slot's lamps and the sound say it then. Nor `needparts`.",
     CARD="SOUND", POINTS="5,000")
page("needparts", "a card", UP, "NEEDPARTS: slot in bits 0 to 3, how many are missing in bits 4 to 7", "2 s",
     SCORE + [mid("{CARD} CARD", YA), mid("NEEDS {N} PART{S}", YB, 2, blink="on"), mid("NEEDS {N} PART{S}", YB, 1, blink="off")],
     SCORE="51,700", CARD="MEMORY", N=2, S="S")
for _i, (_big, _sm, _do, _ic, _two) in enumerate(PROGRAMS):
    page("load%d" % (_i + 1), "a program starts", LOW, "PROGRAM(%d), as the `disk` clip ends" % (_i + 1), "2.5 s, or ONBUS",
         [T(_big, 0, 0, 3, "5x7"), dict(RULE, y=8), dict(op="sprite", name=_ic, x=1, y=11), T(_two[0], 16, 11), T(_two[1], 16, 18)])
    _extra = []
    if _big == "RECALC":
        _extra = [dict(op="bar", x=50, y=YB, w=11, h=5, value="SLOTS", max=3, level=3, ground=1, seg=[3, 1])]
    page("run%d" % (_i + 1), "a program runs", ANY, "from PROGRAM(%d)'s page until PROGEND" % (_i + 1), "PROGEND",
         SCORE + [T("A>" + _sm, 0, YA), T("{SECS}", 56, YA), T(_do, 0, YB, 2)] + _extra +
         [dict(op="bar", x=2, y=YC, w=60, h=1, value="SECS", max=25, level=3, ground=1)],
         "", SCORE="268,150", SECS=[21, 17, 12, 8, 4][_i], SLOTS=2)
page("total", "a program runs", ANY, "RECALC: the third slot, its 30,000", "2 s", SCORE + [mid("RECALC TOTAL", YA), mid("{POINTS}", YB, 3, blink="on")],
     SCORE="318,150", POINTS="35,000")
page("progend", "a program runs", ANY, "PROGEND", "2 s", SCORE + [mid("A>{PROGRAM}", YA), mid("{POINTS}", YB, 2)],
     SCORE="318,150", PROGRAM="MEMTEST", POINTS="38,000")
page("sysdisk", "the boot", ANY, "PROGEND with all five run and VIDEO at 3, and then as the objective", "DISK",
     SCORE + [dict(op="sprite", name="disk", x=1, y=11), T("SYSTEM DISK", 16, 11, blink="on"), T("SHOOT DRIVE", 16, 18, 2)],
     SCORE="702,900")
page("bootrun", "the boot", ANY, "from the `boot` clip's end, 40 s", "PROGEND",
     SCORE + [T("OS8088 IS UP", 0, YA), T("{SECS}", 56, YA), T("ALL X10", 0, YB, 2), T("{KB}K", 63, YB, 3, align="right"),
              dict(op="bar", x=2, y=YC, w=42, h=1, value="KB", max=640, level=2, ground=1),
              dict(op="box", x=45, y=YC - 1, w=1, h=2, level=3),
              dict(op="bar", x=47, y=YC, w=17, h=1, value="PAST", max=384, level=3, ground=0)],
     "The bar is the memory's, not the clock's: 640K is the post at column 45 and it is past it. KB climbs with every "
     "shot from 640 toward 1024, and PAST is KB less 640.", SCORE="1,944,000", SECS=23, KB=832, PAST=192)
page("memory", "memory", ANY, "CHIP(i)", "2 s after the last chip",
     [T("{KB}K", 0, 1, 3, "5x7"), T("OK", 28, 3, 2), T("{LEFT} TO GO", 0, 11), T("PART IN {NEXT}", 0, 18, 2),
      dict(op="bank", x=41, y=2, value="CHIPS")],
     "The bank is the one in `post`: its first two rows are the board's. A chip knocked out lights the next cell, not "
     "its own. CHIPS is 16 and the chips out; KB is 16 times that. The score is off for as long as this is up.",
     KB=448, LEFT=12, NEXT=4, CHIPS=28)
page("turbo", "heat", ANY, "TURBOON; it takes turns with the objective while Turbo is on, and stays from 75", "TURBOOFF",
     SCORE + [mid("TURBO  ALL X2", YA), T("HEAT", 0, YB + 1, 2),
              dict(op="bar", x=19, y=YB, w=43, h=7, value="HEAT", max=100, level=3, ground=1, seg=[3, 1])],
     "Eleven cells. From 80 the word is HOT! and blinks.", SCORE="401,300", HEAT=60)
page("hot", "heat", ANY, "HOT: it has tripped out; after 3 s it takes turns with the objective", "the bar is empty", SCORE +
     [mid("OVERHEATED", YA, blink="on"), mid("QUARTER SCORES", YB, 2),
      dict(op="bar", x=2, y=YC, w=60, h=1, value="HEAT", max=100, level=3, ground=1)],
     "Every shot pays a quarter until the bar is empty.", SCORE="433,800", HEAT=88)
page("pc", "a hit", ANY, "PCHIT, PC(k)", "1.5 s",
     [T("{OP}", 0, 1, 3, "5x7"), T("{POINTS}", 0, 11, 3), T("CPU", 0, 18, 2)] +
     [dict(op="box", x=26, y=19 - 4 * k, w=20 + 4 * k, h=3, level=1) for k in range(5)] +
     [dict(op="box", x=26, y=19 - 4 * k, w=20 + 4 * k, h=3, level=3, upto="STEP", step=k) for k in range(5)],
     "The five steps as the shaft has them, NOP at the foot. Those up to the one reached are bright.",
     OP="JMP", POINTS="10,000", STEP=3)
page("bug", "a hit", ANY, "BUG", "2 s", [dict(op="sprite", name="bug", x=3, y=6), T("BUG CAUGHT", 20, 3), T("{POINTS}", 20, 10, 3),
     T("SWITCH LIT", 20, 17, 2)], "The last line only if SWITCHLIT came with it.", POINTS="10,000")
page("switch", "a hit", LOW, "SWITCH", "2 s", SCORE + [mid("BIG RED SWITCH", YA), mid("BACK ON", YB, 2)], SCORE="96,200")
page("shut", "a hit", LOW, "DRIVESHUT", "1.5 s", SCORE + [mid("DRIVE NOT READY", YA), mid("FIT A DISK CARD", YB, 2)], SCORE="22,100")
page("next", "waiting", ANY, "play with no program on: the objective", "a message or a program",
     SCORE + [mid("FILL THE SLOT", YA, 3), mid("{CARD}", YB, 2)], SCORE="51,700", CARD="MEMORY")
page("drivelit", "waiting", ANY, "no program on, the drive open and lit: the objective, by turns with `next` (alone when no card can be bought)", "DISK",
     SCORE + [mid("SHOOT DRIVE A", YA), mid("RUN {PROGRAM}", YB, 2)], SCORE="51,700", PROGRAM="BENCHMARK")
page("findparts", "waiting", ANY, "no program on, no card can be bought and the drive is not lit: the objective", "a part",
     SCORE + [mid("EARN PARTS", YA), mid("BUG CHIPS CPU", YB, 2)], SCORE="51,700")
page("status", "waiting", ANY, "takes turns with the objective, 4 s and 2 s", "",
     SCORE + [T("BALL {BALL}", 0, YA), T("{KB}K", 63, YA, 3, align="right"), T("HIGH {HIGH}", 0, YB, 2)], SCORE="51,700", BALL=2, KB=352, HIGH="640,000")
page("hltlit", "extra ball", ANY, "MEMFULL, the first of a game, after its clip", "3 s",
     SCORE + [mid("HLT IS LIT", YA, blink="on"), mid("FOR EXTRA BALL", YB, 2)], SCORE="355,000")
page("extra", "extra ball", ANY, "EXTRA, after the `halt` clip", "3 s",
     [mid("EXTRA BALL", 1, 3, "5x7"), dict(op="sprite", name="ball9", x=20, y=12), T("+1", 34, 13, 3, "5x7")])
page("saved", "a ball ends", LOW, "SAVED", "2.5 s", SCORE + [mid("BALL SAVED", YA), mid("PRESS ANY KEY", YB, 2)], SCORE="14,900")
page("warn", "a ball ends", ANY, "TILTWARN", "1.5 s", SCORE + [mid("DANGER", YA, blink="on"), mid("ONE MORE TILTS", YB, 2)], SCORE="70,300")
page("parityp", "a ball ends", LOW, "TILT, once its clip has played", "BALLEND",
     [T("PARITY CHECK 1", 0, 1), T("BALL {BALL} IS LOST", 0, 8, 2), dict(op="box", x=0, y=18, w=4, h=2, level=3, blink="on")],
     "No score and no rule: a machine that has stopped shows its message and a cursor.", BALL=2)
page("bonus", "a ball ends", LOW, "BALLEND", "2.5 s, or a key",
     [mid("{TOTAL}", Y0, 3, "5x7"), RULE, mid("{KB}K AT 100", YA), mid("MEMORY CARD X{MULT}", YB, 2),
      dict(op="bar", x=2, y=YC, w=60, h=1, value="KB", max=384, level=3, ground=1)],
     "TOTAL counts up a KB at a time as the bar empties into it, a second and a half in all, then goes to the score.",
     TOTAL="57,600", KB=192, MULT=3, BALL=2)
page("over", "the end", LOW, "GAMEOVER, after its clip", "a key, 6 s, then `high` by turns",
     SCORE + [mid("GAME OVER", YA), mid("PRESS ANY KEY", YB, 2, blink="on")], SCORE="318,150")
page("high", "the end", LOW, "GAMEOVER, by turns with `over`", "a key",
     [mid("BEST SCORE", 1, 2), mid("{HIGH}", 9, 3, "5x7"), mid("640K IS ENOUGH", 19, 1)],
     "The last line is there when the best is 640,000 or more.", HIGH="640,000")
page("newhigh", "the end", LOW, "GAMEOVER with a score past the best", "a key",
     [dict(op="frame", x=0, y=0, w=64, h=24, level=3, blink="on"), dict(op="frame", x=0, y=0, w=64, h=24, level=1, blink="off"),
      mid("NEW HIGH SCORE", 5), mid("{SCORE}", 13, 3, "5x7", blink="on"), mid("{SCORE}", 13, 2, "5x7", blink="off")],
     SCORE="702,900")
# ATTRACT's (k640/ATTRACT.md): three seconds each, `high` between the second and the third
page("atitle", "attract", ANY, "attract, by turns", "3 s", [mid("640K", 4, 3, "5x7"), mid("FLOPPY FLIPPER", 15, 2)])
page("atkey", "attract", ANY, "attract, by turns", "3 s", [mid("PRESS ANY KEY", 6, blink="on"), mid("(WHERE IS IT?)", 14, 2)])
page("atplay", "attract", ANY, "attract, by turns", "3 s", [mid("ABORT, RETRY,", 6), mid("PLAY?", 13, blink="on")])
page("athelp", "attract", ANY, "attract, by turns", "3 s", [mid("PRESS H", 6), mid("FOR HELP", 13, 2)])


def page_dots(p, lit=True, **now):
    """A page as the text layer has it. `lit` is the lamps' half."""
    c, v = blank(), dict(p["example"], **now)
    for e in p["elements"]:
        if e.get("blink") == ("off" if lit else "on"):
            continue
        op, lv = e["op"], e.get("level", 3)
        if op == "text":
            s = e["s"].format(**v)
            pitch, wide = (4, 3) if e["font"] == "3x5" else (6, 5)
            w = pitch * (len(s) - 1) + wide
            x = {None: e["x"], "right": 63 - w, "center": ffdmd.middle(len(s), pitch)}[e.get("align")]
            assert x >= 0 and x + w <= W, (p["name"], s)
            (small if pitch == 4 else medium)(c, s, x, e["y"], lv)
        elif op == "box":
            if "upto" not in e or e["step"] <= v[e["upto"]]:
                box(c, e["x"], e["y"], e["w"], e["h"], lv)
        elif op == "frame":
            frame(c, e["x"], e["y"], e["w"], e["h"], lv)
        elif op == "sprite":
            sprite(c, SPRITES[e["name"]], e["x"], e["y"])
        elif op == "bar":
            n = int(round(e["w"] * min(1.0, v[e["value"]] / float(e["max"]))))
            on, off = e.get("seg", [e["w"], 0])
            if off:                             # whole cells only
                n = int(round(n / float(on + off))) * (on + off)
            for i in range(e["w"]):
                if i % (on + off) < on:
                    box(c, e["x"] + i, e["y"], 1, e["h"], lv if i < n else e["ground"])
        elif op == "bank":
            bank(c, e["x"], e["y"], v[e["value"]])
        elif op == "ball":
            sprite(c, BALL5, v[e["value"]] - 2, e["y"])
        elif op == "slots":
            for i in range(5):
                slot(c, i, e["y"], v[e["levels"]][i], "plain" if i != v[e["lit"]] else "bright" if lit else "dim")
        else:
            raise ValueError(op)
    return c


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
    """The pages that move, as GIFs, 12 frames a second: what the engine would
    make of them, not clips."""
    P = {p["name"]: p for p in PAGES}
    blink = lambda f: (f // 2) % 2 == 0                         # noqa: E731
    commas = lambda n: format(int(n), ",")                      # noqa: E731
    out = {}
    fr = []
    for f in range(51):                                         # 120 px/s over 128 px and back
        t = (128 + f * 10.0) % 256
        fr.append(page_dots(P["onbus"], blink(f), BALLX=int(round(5 + 13 * (t if t <= 128 else 256 - t) / 32.0))))
    out["onbus"] = fr
    fr = []
    for f in range(48):
        n = 28 + f // 4
        fr.append(page_dots(P["memory"], blink(f), CHIPS=n, KB=16 * n, LEFT="%2d" % (40 - n), NEXT=8 - (n - 16) % 8))
    out["memory"] = fr
    fr = []
    for f in range(36):
        k = min(1.0, f / 18.0)
        fr.append(page_dots(P["bonus"], blink(f), TOTAL=commas(576 * int(round(100 * k))), KB=int(192 * (1 - k))))
    out["bonus"] = fr
    out["anykey"] = [page_dots(P["anykey"], (f // 4) % 2 == 0) for f in range(16)]
    out["turbo"] = [page_dots(P["turbo"], blink(f), HEAT=min(100, 4 + f * 2)) for f in range(48)]
    out["newhigh"] = [page_dots(P["newhigh"], (f // 3) % 2 == 0) for f in range(12)]
    out["video1"] = [page_dots(P["video1"], (f // 3) % 2 == 0) for f in range(12)]
    return out


# ---------------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------------

def write_pages():
    data = dict(w=W, h=H, levels=4, blink_half_seconds=0.164,
                fonts={"3x5": "tools/ffdmd.py FONT3, pitch 4", "5x7": "tools/ffdmd.py FONT_COLS, pitch 6"},
                sprites=SPRITES, video_card_words=VIDEO_ON, pages=PAGES)
    with open(os.path.join(HERE, "kscenes.json"), "w") as fh:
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
    with open(os.path.join(HERE, "kscenes.json")) as fh:
        assert json.load(fh) == json.loads(json.dumps(data)), "kscenes.json is not what was meant"
    page_sheet().save(os.path.join(HERE, "kscenes.png"))
    page_sheet(True).save(os.path.join(HERE, "mono-kscenes.png"))
    for name, fr in page_movies().items():
        F.write_gif(os.path.join(HERE, "page-%s.gif" % name), fr, 12)


NOTES = {
    "post": "Reads at once: a number climbing, a beep, OK. It stops at 256K and not 640K on purpose. The table's bank is "
            "24 chips of 16K, so a machine at the start of a game HAS 256K, and the three dark rows say what the game is. "
            "Frame 0 is almost black, which is the anticipation; the count is six steps and goes by in half a second, so "
            "it is a flutter and not something to read. Monochrome: good, the missing chips are small dots.",
    "signal": "The key and the arrival read; the climb between them is six frames and is speed rather than a place. The "
              "pulse stays near the middle of the glass while the board falls past it, and turns on to the bus along the "
              "right edge, as the ball does on the table. The last four frames are the ON THE BUS page's dots, so the "
              "change to the page is only its words appearing. It is the dearest clip a second. Weakest: frames 8 to 10, "
              "where the slots come in from above in three jumps.",
    "video": "Not the test card DESIGN.md asked for: a test card in one hue is a grey scale, and drawn that way it said "
             "brightness and not colour. An animal that is known for changing says it with no hue at all. The outline, the "
             "crest and the turret eye stay bright throughout, so it is the same chameleon whatever it is wearing, in the "
             "line drawing and on a one-bit card alike. The coil is two dots thick, too thin for a hatching, and wears "
             "shades only. The inks move on three times. The last three frames are one picture, its eye on the player. "
             "Weakest: the fly is four dots, and may be missed until the tongue takes it.",
    "disk": "Reads as a disk, and as reading. The two-lobed sheen makes the spin plain; the knock is the head's square "
            "filling. AUTOEXEC is right for all five programs, since the page that follows names the one that was found, "
            "and it is the text layer's small font, so it is the smallest writing in the clips. Monochrome: good. "
            "Weakest: the lever (frames 4 and 5) is a bright bar and has to be taken on trust.",
    "halt": "The belt is quick and is read by its boxes, not its letters; HLT is the only bright one and is legible from "
            "frame 4. Frames 10 to 17 are the same frame eight times: nothing is written for two thirds of a second, "
            "which is the clip's idea and also what it costs. Frames 8 and 9 are meant to be unreadable. Monochrome: good.",
    "memfull": "The two passes of light rhyme, and the second one leaves the number. IS ENOUGH is the joke; the message "
               "after it is 640K OK. The last four frames hold. Monochrome: good.",
    "parity": "The bit's rocking and its fall are the most like something alive in the set. The 1 lying down is legible "
              "because it was seen to fall; the last frame alone, cold, could be taken for a bar. The page after it says "
              "PARITY CHECK 1 in full for that reason. Monochrome: good.",
    "boot": "os8088 as it is: the 8088 that turns like a coin and the bar are its loading screen (kernel/splash.inc), and "
            "the desktop has the menu bar with its chip, the grey, a drive, the Dock and its tiles, and a window with a "
            "striped title and a close box. The Dock has a tile for each program run. Five frames of the 8088 are the "
            "mirror image, 8808, which is what the back of a coin is. The window's word is the largest thing that fits "
            "and holds for the last seven frames with its caret blinking. Weakest: the drive under the pointer is a "
            "cluttered fifteen dots, and the grey is a fine checker that a hard threshold turns into a pattern.",
    "gameover": "Nobody who has owned a tube needs it explained. The words hold for five frames, the collapse is three, "
                "and the dot is half of the clip. The last two frames are black. The cheapest a second. Monochrome: good, "
                "the dot shrinks as it fades.",
}

MD = """# 640K: the display's clips and pages

Nine clips for the table's 64 x 24 display and %(npages)d pages of words, all from
`kclips.py` in this directory (run it with no arguments; it rewrites every file
here, this one included). The clips are section 7 of `../DESIGN.md`; the medium,
the format and the rules of cost are `../../clips/CLIPS.md`'s and are not
repeated.

- **The format** is the one `tools/ffdmd.py` reads: `<name>.json` beside
  `<name>.raw`. `<name>.gif`, `<name>-sheet.png` and `mono-<name>.png` are for
  looking.
- **Packed** is `tools/ffdmd.py`'s own stream for the clip, and **units** its
  worst frame after the first: span bytes and eight a row, which is what the
  guest pays to write one. Every stream is decoded by that file's reference
  decoder and compared before its size is quoted.
- **Event Horizon's seven, for the bar:** 200 frames, 26,372 bytes packed, means
  of 2.0%% to 21.3%% of dots a frame, a worst frame of 35.7%%, worst units 575 (its
  jackpot).
- **What is over the bar.** Three clips have a frame that changes more dots than
  Event Horizon's worst: `boot`, `halt` and `signal`. In units, which is
  what the frame is budgeted by, all nine are under its 575.
- **How they were judged:** from the sheets, frame against frame, and from the
  one-bit sheets. Nobody has watched them at speed: the GIFs' timing was checked
  by their frame clocks and not by eye.

%(table)s

All nine: %(nframes)d frames, %(secs).1f seconds, **%(blob)s bytes packed** as one blob.

**The holds are the clips' own lengths** (adopted 2026-12-23): the frame counts
are section 7's seconds times twelve, rounded up, and a hold lasts frames / 12.
post and signal 1.33 s, video 1.50, halt and parity 1.67, memfull and gameover
1.83, disk 2.00, boot 3.50.

"""

PAGES_MD = """# The pages

`kscenes.json` has them as data; `kscenes.png` is every page with example
figures, `mono-kscenes.png` the same on a one-bit card, and `page-*.gif` the ones
that move. The previews are drawn from the JSON, so what it says is what is
there.

**The two glasses show one canvas** (FLIPPER-SPEC 55), so every page is on both.
The table's column says which one the player is looking at when it comes up:
*upper* is the monitor (world y 54), *lower* the panel (y 412), *either* means
the ball may be at any height.

**Fonts** are the two the engine has: 5 x 7 for figures and titles (ten
characters) and 3 x 5 for words (sixteen). Every character used has a glyph;
the script stops if one has not. 3 x 5 has no `%%`, `&` or `$`. Most lines begin
on a multiple of four dots, a canvas byte, as `fd_small` wants. Those that do not
are LAST STOP, every right-aligned figure and a centred line of an odd number.

**What the engine must learn to draw** beyond its lines of words: a filled box
and an outline; a small sprite (`sprites` in the JSON); a bar, plain or cut into
cells; the bank of forty; the five slots. `blink` is the lamps' half period.

**Order.** A clip comes first, then its page. `onbus` holds while the ball rides
and puts off a card's page until the ball is off, except that `video` plays over
it, bus and ball held, and `video1` to `3` then follow for a second before the
bus page is back. A program's page (`run`) is the objective while it runs.

**Elements.** `text`: font, x, y, words with {FIGURES}, level; `align` "center"
(in the middle by its dots: `ffdmd.py middle()`) or "right" (ending at column 62). `box`, `frame`:
x, y, w, h, level; a box with `upto` and `step` is drawn only if that value has
reached the step. `sprite`: name, x, y; `.` is see-through. `bar`: `value` of
`max`, `ground` the level of what is empty, `seg` [on, off] whole cells. `bank`,
`ball` and `slots` as in `kclips.py`. `blink`: "on" shows in the lit half only,
"off" in the other.

| page | what it says | which display | what brings it | until |
|---|---|---|---|---|
%(rows)s

Notes on some of them:

%(notes)s

On a card with fewer colours the VIDEO card's first line is not the VGA's: CGA
CYAN AND MAGENTA, GREEN AND RED, CYAN RED WHITE; Hercules MORE LIGHT, MORE
STILL, ALL THE LIGHT (`video_card_words`). The CGA's are its plate's colour sets
(`../KPROPS.md`).
"""


def write_md(table, blob):
    t = W * H / 100.0
    rows = ["| clip | frames | seconds | packed | changed dots, mean | worst | changed rows, mean | worst units |",
            "|---|---|---|---|---|---|---|---|"]
    for st in table:
        rows.append("| `%s` | %d | %.2f | %s | %.1f%% | %.1f%% | %.1f | %d |" % (
            st["name"], st["n"], st["n"] / float(st["fps"]), format(st["packed"], ","), sum(st["dots"]) / len(st["dots"]) / t,
            max(st["dots"]) / t, sum(st["rows"]) / float(len(st["rows"])), st["units"]))
    out = [MD % dict(npages=len(PAGES), table="\n".join(rows), nframes=sum(s["n"] for s in table),
                     secs=sum(s["n"] / float(s["fps"]) for s in table), blob=format(blob, ","))]
    for st in table:
        w = max(st["dots"])
        out += ["## %s (`%s`)\n" % (st["title"], st["name"]), "**Played when:** %s.\n" % st["when"], "**Shows:** %s\n" % st["doc"],
                "- %d frames at 12 a second, %.2f seconds; %s bytes packed; %s dots written after frame 0"
                % (st["n"], st["n"] / 12.0, format(st["packed"], ","), format(sum(st["dots"]), ",")),
                "- changed dots a frame: mean %d, worst %d (frame %d); frame 0 lights %d, the last holds %d"
                % (round(sum(st["dots"]) / float(len(st["dots"]))), w, st["dots"].index(w) + 1, st["first"], st["last"])]
        out += ["- " + x for x in st["facts"]] + ["", "**How it reads:** %s\n" % NOTES[st["name"]]]
    rows, notes = [], []
    for p in PAGES:
        words, seen = [], set()
        for e in p["elements"]:
            if e["op"] == "text" and (e["s"], e["y"]) not in seen:
                seen.add((e["s"], e["y"]))
                words.append(e["s"])
        rows.append("| `%s` | %s | %s | %s | %s |" % (p["name"], " / ".join(words), p["display"], p["when"], p["until"]))
        if p["note"] and p["group"] != "a card":
            notes.append("- `%s`: %s" % (p["name"], p["note"]))
    out.append(PAGES_MD % dict(rows="\n".join(rows), notes="\n".join(notes)))
    with open(os.path.join(HERE, "KCLIPS.md"), "w") as fh:
        fh.write("\n".join(out))


def main(argv):
    check = argv[2] if len(argv) > 2 and argv[1] == "--check" else None
    if check:
        os.makedirs(check, exist_ok=True)
    table, paths = [], []
    for name, fps, fn, title, when, secs in CLIPS:
        assert name.isalnum() and name == name.lower() and len(name) <= 8
        frames = fn()
        assert len(frames) == math.ceil(secs * fps - 1e-9), (name, len(frames))
        for f in frames:
            assert f.shape == (H, W) and f.dtype == np.uint8 and f.max() < 4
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
        dots, rows = F.measure(frames)
        paths.append(base + ".json")
        table.append(dict(name=name, n=len(frames), fps=fps, dots=dots, rows=rows, title=title, when=when,
                          doc=" ".join(fn.__doc__.split()), facts=getattr(fn, "facts", []),
                          first=int((frames[0] > 0).sum()), last=int((frames[-1] > 0).sum())))
    blob, packed = ffdmd.build(paths, quiet=True)
    for st, (meta, stream, stats) in zip(table, packed):
        st["packed"] = len(stream)
        st["units"] = max(s["units"] for s in stats[1:])
        st["clk"] = max(s["clk"] for s in stats[1:])
        t = W * H / 100.0
        print("%-9s %2d fr  dots mean %4.1f%% worst %4.1f%% (f%d)  rows mean %4.1f  packed %5d  worst units %d, decode %d"
              % (st["name"], st["n"], sum(st["dots"]) / len(st["dots"]) / t, max(st["dots"]) / t,
                 st["dots"].index(max(st["dots"])) + 1, sum(st["rows"]) / len(st["rows"]), st["packed"], st["units"], st["clk"]))
    print("the blob: %d bytes" % len(blob))
    write_pages()
    write_md(table, len(blob))


if __name__ == "__main__":
    main(sys.argv)
