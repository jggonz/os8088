#!/usr/bin/env python3
"""rrfacegen.py - Regulus Run's FACTION PILOT PORTRAITS, drawn as code
(REGULUS-SPEC 21.2, 13.5; docs/plans/completed/REGULUS-FACTIONS-PLAN.md
section 3). It WRITES the art source - apps/regulus/art/pilots/<face>.face,
rrface.py's own format, one file a pilot - and is run by hand, never by
`make`: the .face files it writes are committed and are the source the
build reads (rrface.py --art), exactly as the two hand-placed ones are
(KRAG, VANCE - this tool never touches those).

    python3 tools/rrfacegen.py --write          the sixteen .face files
    python3 tools/rrfacegen.py --check          the files are what this draws
    python3 tools/rrfacegen.py --sheets DIR     PNG sheets: a pilot's frames
                                                and the three 18-up sheets

WHY CODE: eighteen faces in three adapters' grids and eight frames each is
864 hand grids, and the faces must stay DISTINCT at 24 x 28 - a silhouette
and one or two props apiece (the plan's concept table). Each pilot below is
a short drawing in a 24 x 28 space (the 320x200 grid's pixels); the same
drawing is rasterised again at Hercules' 48 x 44 (x 2, x 44/28: both grids
are one shape on the glass), so the two grids agree by construction, and
the FRAMES are the same drawing with its eyes and mouth in another state,
cut to rrface's two boxes. Nothing is thresholded from a picture: every
pixel is a shape's.

THE GROUND is the faction's (tools/rrfac.py FACTIONS[f]['ground']): its
Regulus-16 role on mode 0Dh; on CGA its ink in its PATTERN (a patch grid:
the dots between are black); on Hercules its 8x4 pattern, the tone 'd'.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrfac as F       # noqa: E402

PILOTDIR = os.path.join(ROOT, "apps", "regulus", "art", "pilots")
LO_W, LO_H, HE_W, HE_H = 24, 28, 48, 44
GND = "@"                                   # the ground, until a grid says whose

# Hercules tones (rrface hpat): the role's brightness, and the outline black
HPAT = [("W", (0xFF, 0xFF, 0xFF, 0xFF)), ("h", (0x77, 0xDD, 0x77, 0xDD)),
        ("m", (0xAA, 0x55, 0xAA, 0x55)), ("l", (0x88, 0x22, 0x88, 0x22))]
HTONE = {".": ".", "W": "W", "y": "W", "o": "W", "c": "W", "C": "h", "G": "h",
         "r": "h", "R": "m", "b": "m", "S": "m", "v": "m", "a": "l", "s": "l",
         "g": "l", "u": "l"}
# CGA (palette 1: black, cyan, magenta, white): role -> ink
CGA = {".": 0, "a": 0, "s": 0, "u": 0, "g": 0, "b": 1, "S": 1, "G": 1, "C": 1,
       "v": 2, "r": 2, "o": 2, "R": 3, "y": 3, "c": 3, "W": 3}
CGA_PAT = {
    None: lambda x, y: True,
    "checker": lambda x, y: x & 1 == 0 and y & 1 == 0,
    "diagonal": lambda x, y: (x + y) % 4 < 2,
    "hlines": lambda x, y: y & 1 == 0,
    "vbars": lambda x, y: x % 3 == 0,
    "hatch": lambda x, y: (x + y) % 4 == 0 or (x - y) % 4 == 0,
}
EYES = ["left", "right", "shut", "squint", "smug"]
MOUTHS = ["open", "half", "grit", "smirk"]
FRAMES = [("neutral", None, None), ("left", "left", None), ("right", "right", None),
          ("blink", "shut", None), ("grimace", "squint", "grit"), ("talka", None, "open"),
          ("talkb", None, "half"), ("taunt", "smug", "smirk")]


# =====================================================================
# the canvas: shapes in 24 x 28 space, rasterised at either size
# =====================================================================
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.sx, self.sy = w / LO_W, h / LO_H
        self.g = [[GND] * w for _ in range(h)]
        self.clip = None

    def _set(self, i, j, role):
        if 0 <= i < self.w and 0 <= j < self.h:
            if self.clip:
                x0, y0, x1, y1 = self.clip
                if not (x0 <= i < x1 and y0 <= j < y1):
                    return
            self.g[j][i] = role

    def _each(self, inside, role):
        for j in range(self.h):
            v = (j + 0.5) / self.sy
            for i in range(self.w):
                u = (i + 0.5) / self.sx
                if inside(u, v):
                    self._set(i, j, role)

    def ell(self, cx, cy, rx, ry, role):
        self._each(lambda u, v: ((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2 <= 1.0, role)

    def rect(self, x0, y0, x1, y1, role):
        self._each(lambda u, v: x0 <= u < x1 and y0 <= v < y1, role)

    def px(self, x, y, role, w=1, h=1):
        self.rect(x, y, x + w, y + h, role)

    def row(self, x, y, s, key=None):
        """a run of role letters from (x, y), a lo pixel each ('_' keeps)"""
        for k, ch in enumerate(s):
            if ch != "_":
                self.px(x + k, y, (key or {}).get(ch, ch))

    def poly(self, pts, role):
        def inside(u, v):
            n, c = len(pts), False
            for k in range(n):
                (x1, y1), (x2, y2) = pts[k], pts[(k + 1) % n]
                if (y1 > v) != (y2 > v) and u < (x2 - x1) * (v - y1) / (y2 - y1) + x1:
                    c = not c
            return c
        self._each(inside, role)

    def outline(self, role="."):
        """a ring of `role` round every non-ground region, on the ground"""
        g = [r[:] for r in self.g]
        for j in range(self.h):
            for i in range(self.w):
                if g[j][i] != GND:
                    continue
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if 0 <= a < self.w and 0 <= b < self.h and g[b][a] not in (GND, role):
                        self.g[j][i] = role
                        break


# =====================================================================
# the parts every face is drawn from
# =====================================================================
def body(c, suit, collar=None, tie=None, lapel=None, neck="r"):
    c.rect(10, 19, 14, 23, neck)                        # the neck
    c.poly([(1, 28), (2, 23), (7, 21), (17, 21), (22, 23), (23, 28)], suit)
    if collar:
        c.poly([(8, 21), (12, 25), (16, 21), (15, 21), (12, 23), (9, 21)], collar)
    if lapel:
        c.poly([(7, 21), (11, 28), (9, 28), (5, 23)], lapel)
        c.poly([(17, 21), (13, 28), (15, 28), (19, 23)], lapel)
    if tie:
        c.poly([(11, 22), (13, 22), (13.6, 27), (12, 28), (10.4, 27)], tie)


def head(c, skin, shade, cx=12, cy=12, rx=6.6, ry=8.2):
    c.ell(cx, cy, rx, ry, skin)
    c.ell(cx + 2.6, cy + 1.2, rx * 0.55, ry * 0.85, shade)    # light from the upper left
    c.ell(cx - 0.4, cy - 0.2, rx * 0.86, ry * 0.9, skin)


def eyes(c, st, y=11, lx=8, rx=13, white="W", pupil=".", lid="r", brow=".", browy=None,
         skin="o"):
    """two 3-pixel eyes at (lx, y) and (rx, y), their brows a row above
    (browy); st one of None + EYES"""
    by = (y - 1) if browy is None else browy
    for x in (lx, rx):
        s = {None: "W.W", "left": ".WW", "right": "WW.", "smug": "L.L",
             "shut": "LLL", "squint": "..."}[st]
        c.row(x, y, s, {"W": white, ".": pupil, "L": lid})
        if brow is None:
            continue
        if st == "squint":                              # brows down, in a frown
            c.px(x, by, skin, 3)
            c.px(x, by + 0.5, brow, 3, 0.5)
            c.px(x + (2 if x == lx else 0), by, brow, 1)
        elif st == "smug":                              # brows up
            c.px(x, by, skin, 3)
            c.px(x, by - 0.5, brow, 3, 0.5)
        else:
            c.px(x, by, brow, 3)


def mouth(c, st, x=9, y=16, w=6, lip="R", teeth="W", dark=".", skin="o"):
    if st is None:
        c.px(x + 1, y, dark, w - 2)
    elif st == "open":
        c.px(x + 1, y - 0.2, dark, w - 2, 2.2)
        c.px(x + 1, y - 0.2, teeth, w - 2, 0.8)
        c.px(x + 2, y + 1.4, lip, w - 4, 0.8)
    elif st == "half":
        c.px(x + 1, y, dark, w - 2, 1.2)
        c.px(x + 2, y + 1, lip, w - 4)
    elif st == "grit":
        c.px(x, y - 0.2, dark, w, 1.6)
        c.px(x + 1, y, teeth, w - 2, 1)
    elif st == "smirk":
        c.px(x + 1, y, dark, w - 3)
        c.px(x + w - 2, y - 1, dark, 1)
        c.px(x + 1, y + 1, lip, 2)


# =====================================================================
# THE PILOTS (the plan's section 3 and 4 concepts, silhouette first)
# =====================================================================
def cyborg(c, e, m, tie, extra):                        # THE ORG: suits and chrome
    body(c, "a", collar="W", tie=tie, lapel="b", neck="b")
    head(c, "c", "b", rx=6.4, ry=8.0)
    c.rect(5.6, 4, 18.4, 7, "S")                        # the chrome cranium
    c.rect(6, 4.6, 18, 5.2, "W")
    c.px(14.6, 8, "S", 4, 7)                            # the plate over the right
    c.px(15, 13, "a", 3, 1)
    extra(c)
    eyes(c, e, lx=7, rx=14, brow="a", lid="b", skin="c", white="W")
    c.px(15, 11, "R" if e != "shut" else "b")           # the scanner LENS
    mouth(c, m, x=8, y=16, w=7, lip="b", skin="c")


def p_twoforone(c, e, m):
    def extra(c):
        c.px(4, 9, "R", 2, 4)                           # the price tag
        c.px(4.5, 10, "W", 1, 2)
        c.px(5, 6, "a", 1, 3)
        c.px(18.4, 10, "a", 1, 5)                       # the headset
        c.poly([(18.6, 14), (19.2, 14), (14, 17.2), (13.6, 16.6)], "a")
        c.px(13, 16.5, "R", 1.2, 1)
    cyborg(c, e, m, "R", extra)
    if m is None:                                       # the fixed retail grin
        c.px(8, 15.4, ".", 1)
        c.px(14, 15.4, ".", 1)


def p_quota(c, e, m):
    def extra(c):
        c.px(8, 4, "b", 8, 1.6)                         # the comb-over on the chrome
        c.px(9, 3.4, "b", 5, 1)
        c.poly([(8, 21), (12, 26), (16, 21), (15.5, 21), (12, 24.5), (8.5, 21)], "G")
        c.px(12, 25, "W", 2, 2)                         # the lanyard's badge
    cyborg(c, e, m, "s", extra)
    if e in (None, "left", "right"):                    # half-lidded, always
        c.px(7, 10.5, "b", 3, 0.6)
        c.px(14, 10.5, "b", 3, 0.6)


def p_tolliver(c, e, m):
    body(c, "S", collar="y", neck="r")
    c.px(16, 23, "y", 2, 1.4)                           # the gold badge
    head(c, "o", "r", rx=6.4, ry=8.4, cy=12.4)
    c.rect(7, 18, 17, 20.5, "o")                        # the SQUARE jaw
    c.rect(7, 19.6, 17, 20.6, "r")
    c.poly([(5, 9), (5, 5), (9, 2), (16, 2.4), (19, 5), (19, 8), (15, 6), (9, 6.6)], "a")
    c.poly([(6, 7), (8, 3.6), (14, 3), (11, 5), (8, 7.5)], "b")   # the heroic wave
    eyes(c, e, lx=7, rx=14, brow="a", skin="o")
    if e not in ("squint",):
        c.px(14, 8.6, "a", 3, 1)                        # one raised eyebrow
        c.px(14, 9.6, "o", 3, 0.6)
    mouth(c, m, x=8, y=16.5, w=8, skin="o")


def p_spork(c, e, m):
    body(c, "C", collar="a", neck="y")
    c.px(7, 22, "a", 10, 1)
    head(c, "y", "o", rx=6.0, ry=8.4, cy=12.6)
    c.poly([(5.4, 9), (3.6, 5.4), (6.4, 8)], "y")       # pointed ears
    c.poly([(18.6, 9), (20.4, 5.4), (17.6, 8)], "y")
    c.poly([(5.6, 9.2), (6, 5), (9, 3.4), (15, 3.4), (18, 5), (18.4, 9.2)], ".")
    c.rect(6, 8.2, 18, 9.0, ".")                        # the straight fringe
    eyes(c, e, lx=7, rx=14, browy=9.6, brow=".", lid="o", skin="y")
    c.px(14, 8.8, ".", 3, 0.6)                          # one brow, always up
    mouth(c, "half" if m == "smirk" else m, x=8, y=16.6, w=8, skin="y", lip="o")


def p_duchess(c, e, m):
    body(c, "v", collar="W", neck="y")
    for k in range(5):
        c.px(8 + k * 2, 22.2, "W", 1, 1)                # the pearls
    head(c, "y", "o", rx=5.8, ry=7.6, cy=13)
    c.poly([(1, 8), (12, 1.4), (23, 8), (19, 9), (12, 7.4), (5, 9)], "u")  # the tricorn
    c.poly([(3, 7.6), (12, 3), (21, 7.6), (12, 5.4)], "v")
    c.poly([(14, 2), (21, 0), (23, 2), (17, 4)], "W")    # the plume
    c.px(15, 13, "W" if e != "shut" else "o")           # (the monocle's rim, below)
    eyes(c, e, y=12, lx=7, rx=13, brow="r", skin="y", lid="o")
    c.ell(14.5, 12.5, 2.2, 1.9, "y") if False else None
    c.px(12.6, 11, "y", 0.4, 0.4)
    c.px(17, 12, "y", 1, 1)                             # the monocle
    c.px(17.2, 13, "y", 0.5, 4)
    c.px(9, 15, ".")                                    # the beauty mark
    mouth(c, m, x=8, y=17, w=7, lip="R", skin="y")
    if m == "smirk":                                    # the FAN
        c.poly([(9, 18.6), (11, 15), (16, 15), (17, 18.6)], "W")
        c.px(10, 17, "v", 6, 0.6)


def p_dozer(c, e, m):
    body(c, "y", neck="r", collar="a")
    c.px(4, 23.4, "a", 16, 1)                           # the reflective band
    c.ell(5.6, 21, 1.6, 1.6, "R")                       # ear defenders, round the neck
    c.ell(18.4, 21, 1.6, 1.6, "R")
    c.rect(7, 20, 17, 21, "R")
    head(c, "o", "r", rx=6.8, ry=7.6, cy=13)
    c.rect(5.6, 14, 18.4, 19.6, "o")                    # the square jaw, stubbled
    for k in range(6):
        c.px(6.6 + k * 2, 18.4 + (k & 1), "r")
    c.poly([(3, 9), (5, 3), (12, 1.4), (19, 3), (21, 9)], "y")   # the hard hat
    c.rect(2.4, 8, 21.6, 9.4, "o")
    c.px(14, 5, "a", 1, 1)                              # its dent
    c.ell(12, 4.6, 1.6, 1.4, "W")                       # the lamp
    eyes(c, e, lx=7, rx=14, brow="a", skin="o")
    c.poly([(6, 15.2), (12, 13.8), (18, 15.2), (18, 16.6), (12, 15.4), (6, 16.6)], "b")  # moustache
    mouth(c, m, x=8, y=17, w=8, skin="o")


def p_temp(c, e, m):
    body(c, "C", neck="o")
    c.poly([(9, 21), (12, 25), (15, 21), (14.4, 21), (12, 24), (9.6, 21)], "R")   # lanyard
    c.rect(10.6, 24.4, 13.6, 27, "W")                   # VISITOR
    c.px(11, 25, "R", 2, 0.6)
    head(c, "o", "r", rx=5.6, ry=7.0, cy=14)
    c.poly([(2, 12), (4, 4), (12, 1.6), (20, 4), (22, 12)], "W")   # the hat, too big
    c.rect(1, 10.6, 23, 12, "c")
    c.ell(9, 14, 2.4, 1.8, "W")                         # big round eyes
    c.ell(15, 14, 2.4, 1.8, "W")
    if e in (None, "left", "right", "smug"):
        d = {None: 0, "left": -1, "right": 1, "smug": 0}[e]
        c.px(8.5 + d, 13.4, ".", 1.2, 1.2)
        c.px(14.5 + d, 13.4, ".", 1.2, 1.2)
    elif e == "shut":
        c.rect(6.6, 12, 17.4, 16, "o")
        c.px(7.6, 14, "r", 3)
        c.px(13.6, 14, "r", 3)
    elif e == "squint":
        c.px(8, 13.6, ".", 2, 0.8)
        c.px(14, 13.6, ".", 2, 0.8)
    mouth(c, m, x=9, y=18.4, w=6, skin="o")
    if m is None:                                       # the wobble
        c.px(10, 18.4, "o")
        c.px(10, 19, ".")


def p_waybill(c, e, m):
    body(c, "o", collar="y", neck="C")
    c.px(11, 23, "y", 2, 3)
    head(c, "C", "s", rx=5.4, ry=9.6, cy=11)            # bald, elongated
    c.ell(12, 12, 7.8, 9.2, "S")                        # the curved glass visor
    c.ell(12, 12, 7.0, 8.6, GND)
    head(c, "C", "s", rx=5.4, ry=9.6, cy=11)
    c.px(17, 5, "W", 1, 1)                              # the bubbles
    c.px(18.4, 8, "W", 0.6, 0.6)
    c.px(5, 16, "W", 0.6, 0.6)
    c.px(17.2, 3.4, "W", 1, 0.6)
    if e in (None, "left", "right", "smug", "squint"):  # wide, all blue
        c.ell(9, 11.6, 1.8, 1.4, "S" if e != "squint" else "s")
        c.ell(15, 11.6, 1.8, 1.4, "S" if e != "squint" else "s")
        d = {None: 0, "left": -1, "right": 1, "smug": 0, "squint": 0}[e]
        c.px(8.6 + d, 11, "W", 0.8, 0.8)
        c.px(14.6 + d, 11, "W", 0.8, 0.8)
        if e == "smug":
            c.rect(7, 10, 17, 11.4, "C")
    else:
        c.px(7.6, 11.6, "s", 3)
        c.px(13.6, 11.6, "s", 3)
    mouth(c, m, x=10, y=16, w=4, lip="s", skin="C")


def p_rush(c, e, m):
    body(c, "R", collar="y", neck="r")
    c.px(5, 24, "W", 3, 2)                              # the parcel strap's buckle
    head(c, "o", "r", rx=6.2, ry=7.8, cy=13)
    c.poly([(5, 9), (6, 4), (12, 2.4), (18, 4), (19, 9)], "C")   # the cap, backwards
    c.rect(4, 7.4, 20, 9, "C")
    c.poly([(3.6, 5), (1, 2.4), (3, 6.6), (1, 6), (4.8, 8)], "W")  # its wing
    c.rect(18.6, 10, 20.4, 14, "a")                     # the scanner on the ear
    c.px(19, 11, "R", 1, 1)
    c.px(5.2, 10.6, "C", 1, 1.4)                        # sweat
    c.px(18, 7.6, "C", 0.8, 1)
    eyes(c, e, lx=7, rx=13, brow="a", skin="o")
    mouth(c, "open" if m is None else m, x=8, y=16.4, w=8, skin="o")   # always panicking


def klang(c, e, m, hair, beard, plate):
    body(c, "a", neck="r")
    if plate:
        c.ell(19, 23, 5, 3.6, "o")                      # the bronze plate
        c.ell(19.6, 22.4, 3, 1.6, "y")
    head(c, "o", "R", rx=6.6, ry=8.2, cy=12.4)
    for k in range(3):                                  # the ridges
        c.px(8 + k * 3, 6.6 + (k % 2) * 0.6, "R", 2, 0.8)
        c.px(8 + k * 3, 8.2, "R", 2, 0.6)
    hair(c)
    eyes(c, e, y=11, lx=7, rx=14, white="y", brow="R", skin="o", lid="R")
    beard(c, m)


def p_throgg(c, e, m):
    def hair(c):
        c.poly([(3, 16), (2, 6), (6, 2), (12, 1), (18, 2), (22, 6), (21, 16), (18.2, 10),
                (17, 5), (12, 4.4), (7, 5), (5.8, 10)], "a")
        c.px(3, 6, "b", 1, 6)
        c.px(20, 7, "b", 1, 6)

    def beard(c, m):
        c.poly([(7, 17), (17, 17), (15, 23), (12, 26.6), (9, 23)], "a")
        c.px(11, 22, "o", 2, 1)                         # the braid's ring
        c.px(11, 24, "o", 2, 1)
        mouth(c, "grit" if m is None else m, x=8, y=16.2, w=8, lip="R", skin="o")
    klang(c, e, m, hair, beard, True)


def p_oldmaw(c, e, m):
    def hair(c):
        c.ell(12, 3.2, 4.4, 2.8, "c")                   # the grey bun
        c.poly([(5.6, 8), (7, 4.4), (12, 3.6), (17, 4.4), (18.4, 8), (12, 5.8)], "c")
        c.poly([(17, 0.4), (19, 0.4), (8, 6.4), (7, 5.6)], "W")   # the dagger through it
        c.px(17, 0, "o", 3, 1.2)

    def beard(c, m):
        c.poly([(2, 28), (4, 20), (12, 22.4), (20, 20), (22, 28)], "v")   # the shawl
        c.px(6, 23.4, "u", 12, 0.6)
        mouth(c, "smirk" if m is None else m, x=8, y=16.4, w=8, lip="R", teeth="y", skin="o")
        if m is None:
            c.px(10, 16, "y")
            c.px(13, 16, "y")
    klang(c, "squint" if e is None else e, m, hair, beard, False)


def p_oda(c, e, m):
    body(c, "o", collar="y", neck="o")
    c.px(4, 23, "a", 3, 5)                              # the tool strap
    head(c, "o", "r", rx=6.0, ry=7.6, cy=13)
    c.poly([(5, 12), (5, 5), (9, 2.6), (15, 2.6), (19, 5), (19, 12), (17.6, 6.4), (6.4, 6.4)], "R")
    c.rect(5, 6, 19, 8.2, "a")                          # the welding goggles, pushed up
    c.ell(9, 7, 2, 1.4, "C")
    c.ell(15, 7, 2, 1.4, "C")
    c.px(14, 15, "r", 3, 0.6)                           # the grease smear
    eyes(c, e, lx=7, rx=14, brow="R", skin="o")
    mouth(c, m, x=8, y=17, w=7, skin="o")


def p_morel(c, e, m):
    body(c, "s", collar="y", neck="r")
    head(c, "o", "r", rx=6.2, ry=7.8, cy=12.6)
    c.poly([(5.2, 10), (5.6, 5), (12, 3), (18.4, 5), (18.8, 10), (17, 7), (7, 7)], "c")   # grey
    c.ell(9, 11, 2.4, 1.6, "a")                         # the round spectacles
    c.ell(15, 11, 2.4, 1.6, "a")
    c.ell(9, 11, 1.6, 0.9, "o")
    c.ell(15, 11, 1.6, 0.9, "o")
    eyes(c, e, lx=8, rx=14, brow="c", skin="o", white="W")
    c.poly([(7, 15), (17, 15), (16, 20), (12, 21.4), (8, 20)], "c")   # the grey beard
    mouth(c, m, x=8, y=17, w=8, skin="c", lip="b")


def p_talia(c, e, m):
    body(c, "S", collar="y", neck="o")
    c.poly([(16, 22), (20, 22), (20, 24), (16, 24)], "r")   # the torn insignia
    head(c, "o", "r", rx=5.8, ry=7.6, cy=12.8)
    c.poly([(5, 13), (5.4, 5), (10, 2.6), (16, 3), (19, 6), (19, 9), (12, 6), (7, 7), (6.6, 13)], "R")
    c.poly([(14, 4), (19, 6), (20, 15), (18.4, 15), (18.4, 8)], "R")   # the side swept
    c.px(14.6, 13, "r", 2.4, 0.6)                       # the scar
    eyes(c, e, lx=7, rx=13, brow="r", skin="o")
    mouth(c, m, x=8, y=17, w=7, skin="o")


def p_iskra(c, e, m):
    body(c, "u", collar="C", neck="o")
    head(c, "o", "r", rx=5.8, ry=7.6, cy=12.8)
    c.poly([(5, 18), (5, 6), (9, 3), (15, 3), (19, 6), (19, 18), (17.6, 9), (12, 6.2), (6.4, 9)], ".")
    c.px(4.4, 6, "C", 2, 1)                             # the star-chart headband
    c.rect(5.4, 7, 18.6, 8, "C")
    c.px(12, 7, "W", 1, 1)
    c.px(5, 12, "S", 1.6, 3)                            # the hacked ORG implant
    c.px(5.4, 13, "R", 0.8, 0.8)
    eyes(c, e, lx=7, rx=14, brow=".", skin="o")
    mouth(c, m, x=8, y=17, w=7, skin="o")


def p_braka(c, e, m):
    def hair(c):
        c.poly([(4, 14), (5, 4), (9, 1), (12, 0.6), (15, 1), (19, 4), (20, 14), (17.6, 7), (6.4, 7)], "R")
        c.px(3.4, 13, "R", 2, 6)                        # two long braids
        c.px(18.6, 13, "R", 2, 6)
        c.px(3.4, 18, "y", 2, 1)
        c.px(18.6, 18, "y", 2, 1)

    def beard(c, m):
        mouth(c, "half" if m is None else m, x=8, y=16.4, w=8, lip="R", teeth="y", skin="o")
        c.px(16, 9.4, "W", 0.6, 0.6)                    # a tear, apologising
    klang(c, e, m, hair, beard, False)
    c.ell(5, 24, 2.4, 2.4, "o")                         # the quiver's rim
    c.px(3, 19, "y", 1, 5)
    c.px(5, 18.4, "y", 1, 5)


SPECS = {
    "twoforone": (p_twoforone, "the Org's sales drone: chrome cranium, a red scanner lens, a price tag, a headset; suit and red tie"),
    "quota": (p_quota, "the Org's manager drone: the SAME chrome-and-suit base, a comb-over, half-lidded, a lanyard"),
    "tolliver": (p_tolliver, "the Feds' captain: a heroic wave of hair, a square jaw, one brow up, a gold badge"),
    "spork": (p_spork, "the Feds' science officer: pointed ears, a straight black fringe, one brow up, a high collar"),
    "duchess": (p_duchess, "a posh pirate: a plumed tricorn, a monocle, a beauty mark, pearls; a fan in the taunt"),
    "dozer": (p_dozer, "Gorse Co's foreman: a dented hard hat with its lamp, a walrus moustache, ear defenders"),
    "temp": (p_temp, "Gorse Co's intern: a hard hat too big, huge round eyes, a VISITOR badge, a wobble"),
    "waybill": (p_waybill, "the Guild's navigator: a bald long head behind a curved visor with bubbles, wide blue eyes"),
    "rush": (p_rush, "the Guild's courier: a winged cap backwards, a scanner on one ear, sweat, mouth open"),
    "throgg": (p_throgg, "the Klang warrior-poet: ridged brow, a wild mane, a braided beard, a bronze plate"),
    "oldmaw": (p_oldmaw, "the Klang grandmother: ridged brow, a grey bun with a dagger through it, a shawl"),
    "oda": (p_oda, "ex-Gorse salvage hand: welding goggles pushed up, red hair, a grease smear"),
    "morel": (p_morel, "ex-Guild lane pilot: grey hair and beard, round spectacles"),
    "talia": (p_talia, "the Feds' deserter: side-swept red hair, a scar, the torn insignia"),
    "iskra": (p_iskra, "the cartographer who escaped the Org: black hair, a star-chart band, a hacked implant"),
    "braka": (p_braka, "the Klang exile: ridged brow, two braids, a quiver - and a tear, apologising"),
}


# =====================================================================
# a pilot's grids, cut into rrface's base, boxes and overlays
# =====================================================================
def draw(fn, w, h, e, m):
    c = Canvas(w, h)
    fn(c, e, m)
    c.outline(".")
    if w == HE_W:                       # Hercules: two pixels of it (its tones
        c.outline(".")                  # are patterns, and need the edge)
    return c.g


def boxes_lo(name):
    """the eyes box and the mouth box (lo pixels): every state's change
    inside them - found by drawing every state and taking the union"""
    fn = SPECS[name][0]
    base = draw(fn, LO_W, LO_H, None, None)

    def union(states, key):
        xs, ys = [], []
        for s in states:
            g = draw(fn, LO_W, LO_H, *((s, None) if key == "e" else (None, s)))
            for j in range(LO_H):
                for i in range(LO_W):
                    if g[j][i] != base[j][i]:
                        xs.append(i)
                        ys.append(j)
        return (min(xs), min(ys), max(xs) + 1, max(ys) + 1) if xs else (8, 10, 16, 11)
    return union(EYES, "e"), union(MOUTHS, "m")


def herc_box(b):
    x0, y0, x1, y1 = b
    return (x0 * 2, int(y0 * HE_H / LO_H), x1 * 2, -(-y1 * HE_H // LO_H))


def grids(name):
    """-> {(kind, part): rows} and the boxes, as rrface reads them"""
    fn = SPECS[name][0]
    be, bm = boxes_lo(name)
    out, bx = {}, {}
    for kind, (w, h), conv in (("lo", (LO_W, LO_H), None), ("herc", (HE_W, HE_H), HTONE)):
        base = draw(fn, w, h, None, None)
        eb = be if kind == "lo" else herc_box(be)
        mb = bm if kind == "lo" else herc_box(bm)
        bx[(kind, "eyes")], bx[(kind, "mouth")] = eb, mb

        def tone(ch):
            if ch == GND:
                return "@"
            return conv[ch] if conv else ch
        out[(kind, "base")] = ["".join(tone(ch) for ch in r) for r in base]
        for box, states, b in (("eyes", EYES, eb), ("mouth", MOUTHS, mb)):
            x0, y0, x1, y1 = b
            for s in states:
                g = draw(fn, w, h, *((s, None) if box == "eyes" else (None, s)))
                rows = []
                for j in range(y0, y1):
                    rows.append("".join("_" if g[j][i] == base[j][i] else tone(g[j][i])
                                        for i in range(x0, x1)))
                out[(kind, box + ":" + s)] = rows
    return out, bx


def face_text(name):
    pid = [i for i in range(1, F.P_N + 1) if F.PILOTS[i]["face"] == name][0]
    p = F.PILOTS[pid]
    fac = F.FACTIONS[p["fac"]]
    role, ink, pat, hbytes = fac["ground"]
    g, bx = grids(name)
    side = 0 if pid >= F.P_PLAYER0 else 1
    L = ["# %s - %s. GENERATED by tools/rrfacegen.py (REGULUS-SPEC 21.2): edit" % (p["name"], SPECS[name][1]),
         "# the drawing there and run --write, never this file by hand. The channel",
         "# ground is %s's (rrfac): role %s, CGA ink %d %s, Hercules pattern d."
         % (fac["name"], role, ink, pat or "solid"), "",
         "pilot %s" % p["name"].replace(" ", "_"), "faction %s" % fac["word"].replace(" ", "_").lower(), "side %d" % side, ""]
    for box in ("eyes", "mouth"):
        x0, y0, x1, y1 = bx[("lo", box)]
        L.append("box lo %s %d %d %d %d" % (box, x0, y0, x1 - x0, y1 - y0))
    L.append("")

    def grid(kind, part, rows, gnd):
        L.append("grid %s %s" % (kind, part))
        L.extend(r.replace("@", gnd) for r in rows)
        L.append("")
    grid("lo", "base", g[("lo", "base")], role)
    for box, states in (("eyes", EYES), ("mouth", MOUTHS)):
        for s in states:
            grid("lo", box + ":" + s, g[("lo", box + ":" + s)], role)
    # CGA: the ground's PATTERN as a patch grid over the base (its ink where
    # the pattern is set, black between); the face's pixels as the map says
    ok = CGA_PAT[pat]
    patch = []
    for j, r in enumerate(g[("lo", "base")]):
        patch.append("".join((str(ink) if ok(i, j) else "0") if ch == "@" else "_"
                             for i, ch in enumerate(r)))
    grid("cga", "base", patch, "_")
    for nm, _e, _m in FRAMES:
        parts = ([("eyes", _e)] if _e else []) + ([("mouth", _m)] if _m else [])
        L.append(("frame %-8s" % nm + " ".join("%s=%s" % pp for pp in parts)).rstrip())
    L.append("")
    cmap = dict(CGA)
    L.append("cga " + " ".join("%s %d" % (k, cmap[k]) for k in sorted(cmap)))
    L.append("")
    L.append("# ---- Hercules: 48 x 44 at 720x348's tall pixels, 1bpp ------------------")
    for k, b in HPAT:
        L.append("hpat %s %s" % (k, " ".join("%02X" % v for v in b)))
    L.append("hpat d %s" % " ".join("%02X" % v for v in hbytes))
    for box in ("eyes", "mouth"):
        x0, y0, x1, y1 = bx[("herc", box)]
        L.append("box herc %s %d %d %d %d" % (box, x0, y0, x1 - x0, y1 - y0))
    L.append("")
    grid("herc", "base", g[("herc", "base")], "d")
    for box, states in (("eyes", EYES), ("mouth", MOUTHS)):
        for s in states:
            grid("herc", box + ":" + s, g[("herc", box + ":" + s)], "d")
    return "\n".join(L).rstrip() + "\n"


def path_of(name):
    return os.path.join(PILOTDIR, name + ".face")


# =====================================================================
# the sheets: a pilot's eight frames, and the 18-up by adapter
# =====================================================================
def sheets(outdir):
    from PIL import Image
    import rrface as RF
    os.makedirs(outdir, exist_ok=True)
    ps = {os.path.basename(p.path)[:-5]: p for p in RF.pilots()}
    order = [F.PILOTS[i]["face"] for i in range(1, F.P_N + 1)]
    names = {F.PILOTS[i]["face"]: F.PILOTS[i]["name"] for i in range(1, F.P_N + 1)}
    out = []
    for adp in ("p16", "cga", "herc"):
        tiles = []
        for nm in order:
            p = ps[nm]
            img = frame_img(RF, p, adp, "neutral")
            tiles.append((nm, img))
        w, h = tiles[0][1].size
        z = 3 if adp != "herc" else 2
        cols = 6
        cw, ch = w * z + 8, h * z + 22
        sheet = Image.new("RGB", (cols * cw + 8, 3 * ch + 8), (40, 40, 48))
        try:
            import rrpanel
            glyphs = rrpanel.font()
        except Exception:
            glyphs = None
        for k, (nm, img) in enumerate(tiles):
            x, y = 8 + (k % cols) * cw, 8 + (k // cols) * ch
            sheet.paste(img.resize((w * z, h * z), Image.NEAREST), (x, y))
            label(sheet, glyphs, x, y + h * z + 4, names[nm])
        f = os.path.join(outdir, "faces-18up-%s.png" % adp)
        sheet.save(f)
        out.append(f)
        # and at REAL size: the 18 side by side, x1 (what the glass shows)
        real = Image.new("RGB", (cols * (w + 4) + 4, 3 * (h + 4) + 4), (0, 0, 0))
        for k, (nm, img) in enumerate(tiles):
            real.paste(img, (4 + (k % cols) * (w + 4), 4 + (k // cols) * (h + 4)))
        if adp == "herc":
            real = real.resize((real.size[0], int(real.size[1] * 1.55)), Image.NEAREST)
        else:
            real = real.resize((real.size[0], int(real.size[1] * 1.2)), Image.NEAREST)
        f = os.path.join(outdir, "faces-18up-%s-real.png" % adp)
        real.resize((real.size[0] * 2, real.size[1] * 2), Image.NEAREST).save(f)
        out.append(f)
    for nm in order:                                    # each pilot's frames
        p = ps[nm]
        row = []
        for adp in ("p16", "cga", "herc"):
            row.append([frame_img(RF, p, adp, fr) for fr, _e, _m in FRAMES])
        w = max(len(r) * (r[0].size[0] * 3 + 4) for r in row)
        h = sum(r[0].size[1] * 3 + 4 for r in row)
        s = Image.new("RGB", (w + 4, h + 4), (40, 40, 48))
        y = 4
        for r in row:
            x = 4
            for im in r:
                s.paste(im.resize((im.size[0] * 3, im.size[1] * 3), Image.NEAREST), (x, y))
                x += im.size[0] * 3 + 4
            y += r[0].size[1] * 3 + 4
        f = os.path.join(outdir, "frames-%s.png" % nm)
        s.save(f)
        out.append(f)
    return out


def frame_img(RF, p, adp, frame):
    from PIL import Image
    px = RF.frame_pixels(p, adp, frame)
    h, w = len(px), len(px[0])
    img = Image.new("RGB", (w, h))
    pal = {"p16": RF.DAC_RGB, "cga": RF.CGA_RGB, "herc": RF.HERC_RGB}[adp]
    for j in range(h):
        for i in range(w):
            img.putpixel((i, j), tuple(pal[px[j][i]]))
    return img


def label(img, glyphs, x, y, text):
    from PIL import ImageDraw
    ImageDraw.Draw(img).text((x, y), text, fill=(230, 230, 230))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sheets", metavar="DIR")
    a = ap.parse_args()
    if a.write:
        for nm in SPECS:
            with open(path_of(nm), "w") as f:
                f.write(face_text(nm))
        print("rrfacegen: %d faces -> %s" % (len(SPECS), os.path.relpath(PILOTDIR, ROOT)))
    if a.check:
        bad = [nm for nm in SPECS if not os.path.exists(path_of(nm))
               or open(path_of(nm)).read() != face_text(nm)]
        if bad:
            raise SystemExit("rrfacegen: not what the drawing makes: %s (run --write)" % ", ".join(bad))
        print("rrfacegen: %d faces are the drawings'" % len(SPECS))
    if a.sheets:
        for f in sheets(a.sheets):
            print(f)


if __name__ == "__main__":
    main()
