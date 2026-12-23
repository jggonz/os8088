#!/usr/bin/env python3
"""ESCAPEMENT's ball: this round's four (a crescent moon and the great wheel), the first
round's eight, their scores, and the three to choose from finished.

    python3 eball.py        out/ and choose.html (under two minutes on four free cores)

It IMPORTS the ball studies and changes nothing in them: ../../ball/ffball.py for
the box, the sphere, the 128 pole directions and the blur's box; ../../k640/ball/
kball.py for marks that stay upright; kball3.py for the MEASURES (glance, points,
way). EBALLS.md is what was seen.

WHAT IS NEW HERE
  materials   A skin is any number of materials, each with its own six colours:
              rim on the shadow side, shadow, body, lit, glint, rim on the lit side. The
              sixteen entries are shared out by hand, not four by four: a black ink
              needs one, an enamel four.
  half tones  Where an edge cuts a pixel nearly in half a skin may name the entry
              between the two (VGA only). A digit then slides and does not jump.
  the blur    Each of a direction's three variants leans to a different side of the
              ball, so a fast ball flickers light and dark as the real one would.
"""
import base64
import json
import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PLAN, "k640/ball"))
import kball as B  # noqa: E402
import kball3 as K3  # noqa: E402

F = B.F
OUT = os.path.join(HERE, "out")
R = F.BR
local, stroke, near, cells = B.local, K3.stroke, K3.near, K3.Q.cells
# the CGA's four in each mood, as ../ecards.py's SETS has them (../CARDS.md): the workshop's first
E16 = B.EG
MOODS = dict(work=(0, 10, 12, 14), king=(0, 2, 4, 6), green=(0, 11, 13, 15), back=(0, 3, 5, 7), midnight=(0, 11, 12, 15))
CGAS = {m: np.array([E16[i] for i in q], np.uint8) for m, q in MOODS.items()}
CGA = CGAS["work"]
RIMS, SHADOW, BODY, LIT, GLINT, RIML = range(6)

# the light on the ball, drawn by hand on its 16 x 13; it never moves
ART = [
    "....55555550....",
    "...5333322220...",
    "..533443222220..",
    ".53444433222210.",
    "5334443322222110",
    "5333433322222110",
    "5333333222222110",
    "5332222222221110",
    "5222222222211110",
    ".02222222211110.",
    "..022221111110..",
    "...0111111110...",
    "....00000000....",
]


def shade_of(geo):
    """The light map: ART on the ball's own box, the same light computed on any other."""
    if (geo.W, geo.H) == (F.BW, F.BH):
        return np.array([[0 if c == "." else int(c) for c in r] for r in ART])
    n = geo.pn
    lv = (n * F.LIGHT).sum(-1)
    s = np.where(lv < .12, 1, np.where(lv < .70, 2, 3))
    s = np.where(((n[..., 0] + .40) / .22) ** 2 + ((n[..., 1] + .48) / .19) ** 2 < 1, 4, s)
    rim = np.hypot(n[..., 0], n[..., 1]) > .93
    rim |= geo.ring
    return np.where(rim, np.where(lv > .1, RIML, RIMS), s)


# --------------------------------------------------------------------------
# the skins
# --------------------------------------------------------------------------
class Skin:
    """draw(n, p) -> the material at each normal of a ball whose pole is p.
    pal    16 colours; mats: name -> the six entries of a material
    cga    name -> six pairs of k g r y (the card's 0 to 3); herc: name -> six tones 0-4"""
    pal = ""
    mats, cga_, herc_ = {}, {}, {}
    half = {}
    weigh = {}
    dark = ()                                                   # which materials take the white line on Hercules
    line = .83
    streak_ = {}                                                # on the small cards' blurs, instead of the black: name -> pairs, tone
    hit = {}                                                    # entry -> its colour the moment the ball is struck
    spark = (1, 2, 3)

    def __init__(self):
        self.pal = np.array(B.h(self.pal), np.uint8)
        assert self.pal.shape == (16, 3), (self.name, self.pal.shape)
        self.pals = {"vga": self.pal}
        self.names = list(self.mats)
        self.m = {n: i for i, n in enumerate(self.names)}
        self.tab = np.array([self.mats[n] for n in self.names])
        self.ctab = np.array([[["kgry".index(c) for c in q] for q in self.cga_[n].split()] for n in self.names])
        self.htab = np.array([[int(c) for c in self.herc_[n]] for n in self.names])
        self.inner = np.array([n in self.dark for n in self.names])
        g = lambda t: np.repeat(np.asarray(t, float)[:, None], 3, 1)             # noqa: E731
        lum = CGA @ K3.LUM
        self.lv = dict(vga=self.pal.astype(float), herc=g([0] * 16), cga=g([0] * 16))
        for nm, row in self.mats.items():                       # a card's tones, laid on the entries: for the measures
            for k, e in enumerate(row):
                self.lv["herc"][e] = self.htab[self.m[nm]][k] * 63.75
                self.lv["cga"][e] = lum[self.ctab[self.m[nm]][k]].mean()
        self.ink = {s: (lambda v: v) for s in self.lv}

    def level(self, state):
        return list(self.lv[state])

    def idle(self, state):
        return dict(ms=1000, frames=[[tuple(int(x) for x in c) for c in self.pal]])

    def flare(self, state):
        """Struck, it lights and cools again in a third of a second: palette only."""
        out = []
        for f in (1, 1, .72, .48, .28, .12):
            q = self.pal.astype(float)
            for i, c in self.hit.items():
                q[i] += (np.array(B.h(c)[0]) - q[i]) * f
            out.append([tuple(int(x) for x in c) for c in q])
        return dict(ms=K3.Q.HIT_MS, frames=out)

    def share(self, geo, p):
        s = geo.area(self.draw(geo.n, p), len(self.names))
        for k, w in self.weigh.items():
            s[..., self.m[k]] *= w
        return s

    def frame(self, geo, p, card="vga"):
        s = self.share(geo, p)
        m = tidy(np.where(geo.mask, s.argmax(-1), -1), geo)
        sh = geo.shade
        if card != "vga":
            return self.on_card(geo, m, sh, card)
        o = self.tab[np.maximum(m, 0), sh]
        q = np.sort(s / np.maximum(s.sum(-1, keepdims=True), 1e-9), -1)
        two = np.argsort(-s, -1, kind="stable")[..., :2]
        for (a, b), e in self.half.items():
            a, b = self.m[a], self.m[b]
            k = ((two[..., 0] == a) & (two[..., 1] == b)) | ((two[..., 0] == b) & (two[..., 1] == a))
            o = np.where(k & (q[..., -1] < .66) & (sh >= SHADOW) & (sh <= LIT), e, o)
        return np.where(geo.mask, o, 255).astype(np.uint8)

    def on_card(self, geo, m, sh, card, blur=False):
        ct, ht = self.ctab.copy(), self.htab.copy()
        for k, (c, h) in self.streak_.items() if blur else ():
            ct[self.m[k], SHADOW:RIML] = ["kgry".index(x) for x in c]
            ht[self.m[k], SHADOW:RIML] = h
        yy, xx = np.mgrid[0:geo.H, 0:geo.W]
        m0 = np.maximum(m, 0)
        if card == "cga":
            o = ct[m0, sh, (xx + yy) & 1]
        else:
            # a black line all round, and inside it, on a dark side, a white one: on
            # one bit a pixel nothing else parts a dark ball from a dotted floor
            r = np.hypot(geo.pn[..., 0], geo.pn[..., 1])
            t = np.where(geo.ring, 0, np.where((r > self.line) & self.inner[m0], 4, ht[m0, sh]))
            o = F.herc_levels(geo.H, geo.W)[t, yy, xx]
        return np.where(m >= 0, o, 255).astype(np.uint8)

    def blurs(self, card="vga", **kw):
        out = []
        for k in range(F.NBLUR):
            geo, d = F.blur_geo(k, **kw)
            lead = geo.pn[..., 0] * d[0] + geo.pn[..., 1] * d[1] > -.1
            sh = shade_of(geo)
            sh = np.where(((sh == RIMS) | (sh == RIML)) & ~lead, np.where(sh == RIMS, SHADOW, BODY), sh)
            N = 36
            each = [geo.area(self.draw(geo.n, np.array([d[0] * math.cos(t), d[1] * math.cos(t), math.sin(t)])), len(self.names))
                    for t in (np.arange(N) + .5) * 2 * math.pi / N]
            fr = []
            for v in range(F.NVAR):
                w = [1 + .75 * math.cos(2 * math.pi * ((j + .5) / N - .25 - v / F.NVAR)) for j in range(N)]
                m = streaks(geo, d, sum(a * b for a, b in zip(w, each)), v)
                fr.append(np.where(m >= 0, self.tab[np.maximum(m, 0), sh], 255).astype(np.uint8) if card == "vga" else self.on_card(geo, m, sh, card, True))
            out.append((geo, fr))
        return out


def tidy(m, geo):
    """A lone pixel of one material takes its neighbours' (as kball.clean)."""
    pad = np.pad(m, 1, constant_values=-1)
    nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]], -1)
    out = m.copy()
    for y, x in zip(*np.nonzero((m >= 0) & (nb != m[..., None]).all(-1))):
        k = [t for t in nb[y, x] if t >= 0]
        if k:
            out[y, x] = max(sorted(set(k)), key=k.count)
    return out


def streaks(geo, d, share, v):
    """ffball.streak() for any number of materials: each line along the travel
    takes one material, by a threshold that drifts along it; a comb behind."""
    sc = geo.R / R
    X, Y = np.meshgrid(np.arange(geo.W) + .5 - geo.centre[0], (np.arange(geo.H) + .5 - geo.centre[1]) * geo.aspect)
    par, perp = (X * d[0] + Y * d[1]) / sc, (Y * d[0] - X * d[1]) / sc
    wide = 2.2 if abs(d[0] * d[1]) < .1 else 2.7                                  # a diagonal line needs more to hold together
    line = np.floor(perp / wide + .5).astype(int)
    t = (line * .6180339887 + .31 + (F.jitter(line, v + 80) - .5) * .10 + .016 * (par + (F.jitter(line, v) - .5) * 10)) % 1.0
    s = (share / np.maximum(share.sum(-1, keepdims=True), 1e-9)) ** 1.6
    s /= np.maximum(s.sum(-1, keepdims=True), 1e-9)
    m = np.minimum((np.cumsum(s, -1) < t[..., None]).sum(-1), share.shape[-1] - 1)
    tooth = np.floor(perp / 1.1 + .5).astype(int)
    edge = np.sqrt(np.clip(R ** 2 - perp ** 2, 0, None))
    reach = 4.5 * F.jitter(tooth, v + 40) - .5
    gone = (par < -(edge - 1)) & ((tooth & 1 == 1) | (par < -(edge + reach)))
    return np.where(geo.mask & ~gone, m, -1)


def sides(n, p):
    """(u, v, r) round the pole and (a, b, q) round the far one."""
    u, v = local(n, p)
    a, b = local(n, -p)
    return u, v, np.hypot(u, v), a, b, np.hypot(a, b)


HALFWAY = math.pi / 2 * R                                       # 12.57: from a pole to the ball's waist


class Jewel(Skin):
    name, title = "jewel", "THE JEWEL AND THE SCREW"
    story = "A ruby bearing in a gold setting, in polished steel. On the far side, heat-blued steel and one bright screw."
    #        ink     steel                    white   ruby                    gold            blued steel                     half
    pal = "#1a2030 #60708c #b0c0d8 #e0ecfc #ffffff #6c0820 #d41438 #ff7088 #a06810 #ffc848 #182c80 #2850d8 #5c90ff #98c4ff #707c98 #ffc0cc"
    mats = dict(steel=(0, 1, 2, 3, 4, 1), ruby=(5, 5, 6, 7, 15, 6), gold=(8, 8, 9, 9, 4, 8), blue=(10, 10, 11, 12, 13, 13), ink=(0, 0, 0, 0, 1, 0))
    half = {("steel", "ink"): 14}
    cga_ = dict(steel="kk gg yy yy yy gg", ruby="rr rr rr rr yy rr", gold="kk kk kk kk kk kk", blue="kk gg gg gg yy yy", ink="kk kk kk kk kk kk")
    herc_ = dict(steel="034444", ruby="111124", gold="000000", blue="000000", ink="000000")
    dark = ("blue",)
    spark = (6, 9, 3)
    hit = {5: "#d02040", 6: "#ff5070", 7: "#ffd0d8", 11: "#5088ff", 12: "#a0d0ff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY - .6, 0, 3)
        m[np.abs(r - HALFWAY + .6) < .75] = 4
        k = np.hypot(u + .8, v + .8)
        m[k < 5.9] = 2
        m[k < 4.4] = 1
        k = np.hypot(a - 1.2, b + 1.2)
        m[k < 4.6] = 0
        m[(k < 4.6) & (np.abs((a - 1.2) * .6 + (b + 1.2) * .8) < .95)] = 4
        return m


SEVEN = "######## ######## .....##. ....##.. ...##... ...##... ..##.... ..##...."
TWELVE = ".##.#####. ###.##..## .##.....## .##...###. .##..##... .##.##.... .##.######"


class Hours(Skin):
    name, title = "hours", "SEVEN AND TWELVE"
    story = "The hour the tower stopped at, black on enamel; and midnight, gold on oxblood. The night's work, from one to the other."
    #        ink     enamel                           white   oxblood                         gold                    half    spare
    pal = "#181420 #7c7068 #dcd0b8 #fff4dc #ffffff #40081c #8c1430 #c02848 #f08890 #c88828 #ffdc70 #887c74 #c86838 #181420 #584c50 #fff0b0"
    mats = dict(enamel=(1, 1, 2, 3, 4, 1), ink=(0, 0, 0, 0, 0, 0), red=(5, 5, 6, 7, 8, 8), gold=(9, 9, 10, 10, 15, 10), line=(0, 14, 14, 14, 14, 14))
    half = {("enamel", "ink"): 11, ("red", "gold"): 12}
    cga_ = dict(enamel="kk gg yy yy yy gg", ink="kk kk kk kk kk kk", red="kk rr rr rr rr yy", gold="yy yy yy yy yy yy", line="kk kk kk kk kk kk")
    herc_ = dict(enamel="034444", ink="000000", red="000000", gold="444444", line="000000")
    dark = ("red", "line")
    spark = (9, 10, 3)
    hit = {0: "#ff5010", 14: "#ffb040", 6: "#e83848", 7: "#ff7070", 9: "#fff0a0", 10: "#ffffff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY, 0, 2)
        m[np.abs(r - HALFWAY) < .7] = 4
        m[cells(u, v, SEVEN, 1.0, 1.22)] = 1
        m[cells(a, b, TWELVE, 1.05, 1.3)] = 3
        return m


class Gear(Skin):
    name, title = "gear", "ENGRAVED: THE GREAT WHEEL"
    story = "Silver, one great wheel cut in it and filled with black. Its far side is green enamel with the pinion the wheel drives."
    #        ink             silver                           white   green                                   pinion                 half
    pal = "#101820 #2c3848 #68788c #b8c8d8 #e8f4ff #ffffff #08382c #107858 #20a878 #80e8c0 #b8a050 #f4e8a0 #8090a0 #48b890 #101820 #101820"
    mats = dict(silver=(2, 2, 3, 4, 5, 2), ink=(0, 0, 0, 1, 2, 0), green=(6, 6, 7, 8, 9, 9), brass=(10, 10, 11, 11, 5, 11))
    half = {("silver", "ink"): 12}
    cga_ = dict(silver="kk gg yy yy yy gg", ink="kk kk kk kk kk kk", green="kk gg gg gg yy yy", brass="yy yy yy yy yy yy")
    herc_ = dict(silver="034444", ink="000001", green="000000", brass="444444")
    dark = ("green",)
    spark = (7, 8, 11)
    hit = {7: "#30c890", 8: "#80ffc8", 10: "#ffe890", 11: "#ffffff", 3: "#f0f8ff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY + .6, 0, 2)
        t = np.arctan2(v + .6, u + .6)
        k = np.hypot(u + .6, v + .6)
        m[(k < 6.4) | ((k < 9.6) & (np.cos(6 * t) > .15))] = 1
        m[k < 4.3] = 0
        m[k < 1.9] = 1
        t, k = np.arctan2(b + 1, a - 1), np.hypot(a - 1, b + 1)
        m[(k < 3.0) | ((k < 5.4) & (np.cos(5 * t + 1) > .1))] = 3
        m[k < 1.2] = 2
        return m


SHUT = "##........## ####....#### .##########. ...######..."


class Eye(Skin):
    name, title = "eye", "HER EYE"
    story = "The owl's. Open on one side, amber and black in white feathers; shut on the other, in the dark. She winks as it rolls."
    #        ink     feathers                         white   amber                   lid                                     lash    halves          spare
    pal = "#140c14 #706c88 #ccc8dc #f4f0ff #ffffff #b04808 #ff9c14 #ffdc50 #180c38 #38206c #5c3ca0 #a890f0 #fff0c8 #80440c #8c88a0 #140c14"
    mats = dict(white=(1, 1, 2, 3, 4, 1), ink=(0, 0, 0, 0, 4, 0), amber=(5, 5, 6, 7, 4, 6), lid=(8, 8, 9, 10, 11, 11), lash=(12, 12, 12, 12, 4, 12))
    half = {("amber", "ink"): 13, ("white", "ink"): 14}
    cga_ = dict(white="kk gg yy yy yy gg", ink="kk kk kk kk yy kk", amber="rr rr rr rr yy rr", lid="kk gg gg gg gg yy", lash="yy yy yy yy yy yy")
    herc_ = dict(white="034444", ink="000004", amber="222224", lid="000000", lash="444444")
    dark, weigh = ("lid",), {"lash": 1.25}
    spark = (5, 6, 7)
    hit = {5: "#ff9010", 6: "#ffec60", 7: "#ffffff", 9: "#7848e0", 10: "#a878ff", 12: "#ffffff", 2: "#ffffff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY - 1, 0, 3)
        k = np.hypot(u, v)
        m[k < 6.9] = 1
        m[k < 5.9] = 2
        m[k < 2.6] = 1
        m[cells(a, b, SHUT, 1.0, 1.22)] = 4
        return m


class Moon(Skin):
    name, title = "moon", "THE MOON'S DIAL"
    story = "The moon-phase disc of a long-case clock, wrapped round: a cream moon with its seas, a gold line, and the night with one star."
    #        sea dark                moon                            white   night                                   star            spare   half
    pal = "#5c5068 #a89880 #8c7c84 #ac9c8c #f0e0b4 #fff8d8 #ffffff #101458 #2028a0 #3c44d8 #88a0ff #ffc030 #fff090 #a07850 #c0b098 #5c58a0"
    mats = dict(moon=(2, 3, 4, 5, 6, 3), sea=(0, 0, 2, 2, 3, 0), night=(7, 7, 8, 9, 10, 10), star=(11, 11, 12, 12, 6, 12), shore=(11, 11, 11, 12, 6, 12))
    half = {("moon", "sea"): 14}
    cga_ = dict(moon="kk gg yy yy yy gg", sea="kk rr rr rr rr rr", night="kk gg gg gg gg yy", star="yy yy yy yy yy yy", shore="kk kk kk kk kk kk")
    herc_ = dict(moon="034444", sea="122222", night="000000", star="444444", shore="000000")
    dark = ("night", "shore")
    spark = (11, 12, 5)
    hit = {4: "#ffffff", 5: "#ffffff", 3: "#fff0b0", 2: "#f0c060", 8: "#4858ff", 9: "#80a0ff", 11: "#fff0a0", 12: "#ffffff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        k = np.hypot(u + .6, v + .6)
        m = np.where(k < 11.6, 0, 2)
        m[np.abs(k - 11.8) < .8] = 4
        m[B.ell(u, v, -2.6, -2.6, 4.3, 3.0) | B.ell(u, v, 1.2, .4, 2.6, 3.4)] = 1
        m[B.ell(u, v, 5.0, 6.2, 2.4, 2.0)] = 1
        x, y = np.abs(a - 1), np.abs(b + 1)
        m[(x ** .62 + y ** .62 < 7 ** .62) | (np.hypot(x, y) < 2.6)] = 3
        return m


class Key(Skin):
    name, title = "key", "THE LOCK AND ITS KEY"
    story = "A steel lock plate with its keyhole; on the far side the key that winds the tower, bright on old green copper."
    #        ink     steel                            white   verdigris                               key                     ring           half
    pal = "#0c1018 #58687c #a8b8c8 #dceaf4 #ffffff #0c4040 #148074 #28b09c #90f0d8 #c89838 #ffe088 #fff8d0 #6c5428 #d8a850 #606c80 #60c0a0"
    mats = dict(steel=(1, 1, 2, 3, 4, 1), ink=(0, 0, 0, 0, 0, 0), green=(5, 5, 6, 7, 8, 8), key=(9, 9, 10, 10, 11, 10), plate=(12, 12, 13, 13, 11, 13))
    half = {("steel", "ink"): 14, ("green", "key"): 15}
    cga_ = dict(steel="kk gg yy yy yy gg", ink="kk kk kk kk kk kk", green="kk gg gg gg gg yy", key="yy yy yy yy yy yy", plate="rr rr rr rr rr rr")
    herc_ = dict(steel="034444", ink="000000", green="000000", key="444444", plate="222222")
    dark = ("green",)
    spark = (9, 10, 11)
    hit = {0: "#ff9020", 9: "#ffe890", 10: "#ffffff", 6: "#30c0a8", 7: "#70f0d8"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY - .4, 0, 2)
        m[np.abs(r - HALFWAY + .4) < .7] = 1
        hole = (np.hypot(u, v + 2.0) < 3.0) | ((v > -1) & (v < 6.4) & (np.abs(u) < 1.3 + (v + 1) * .22))
        big = (np.hypot(u, v + 2.0) < 4.4) | ((v > -1) & (v < 7.6) & (np.abs(u) < 2.7 + (v + 1) * .22))
        m[big] = 4
        m[hole] = 1
        k = np.hypot(a, b + 3.8)
        m[(k < 3.9) & (k > 1.5)] = 3
        m[(np.abs(a) < 1.15) & (b > -1) & (b < 7.6)] = 3
        m[(a > 0) & (a < 4.2) & (((b > 5.2) & (b < 7.6)) | ((b > 1.8) & (b < 3.9)))] = 3
        return m


class Porcelain(Skin):
    name, title = "porcelain", "BLUE AND WHITE"
    story = "Porcelain, painted like the clock on a kitchen wall in Delft: a cobalt spring winding out from its middle, and its negative behind."
    #        cobalt ink      porcelain                        white   cobalt                                  half    spare
    pal = "#101c50 #2438a0 #7088b8 #c8d8f0 #f4f8ff #ffffff #182880 #2444d0 #4878ff #a0c8ff #8098d0 #e8f0ff #c0d4f8 #101c50 #101c50 #101c50"
    mats = dict(white=(2, 2, 3, 4, 5, 2), line=(0, 0, 1, 1, 8, 1), cobalt=(6, 6, 7, 8, 9, 9), flower=(12, 12, 11, 11, 5, 11))
    half = {("white", "line"): 10}
    cga_ = dict(white="kk gy yy yy yy gg", line="gg gg gg gg gg gg", cobalt="kk gg gg gg gg yy", flower="yy yy yy yy yy yy")
    herc_ = dict(white="034444", line="000000", cobalt="000000", flower="444444")
    dark = ("cobalt",)
    spark = (7, 8, 11)
    hit = {0: "#4060ff", 1: "#70a0ff", 7: "#6090ff", 8: "#a0d0ff", 3: "#ffffff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        t = np.arctan2(v, u)
        m = np.where(r < 11.4, 0, 2)
        turn = (t / (2 * math.pi) + .62) % 1.0
        for k in (0, 1):
            at = 2.0 + 4.6 * (k + turn)
            m[(np.abs(r - at) < 1.05) & (at < 9.8)] = 1
        m[r < 2.0] = 1
        t, k = np.arctan2(b + 1, a - 1), np.hypot(a - 1, b + 1)
        m[k < 2.9 + 2.1 * np.cos(4 * t)] = 3
        m[k < 2.6] = 3
        m[k < 1.0] = 2
        return m


class Bell(Skin):
    name, title = "bell", "THE JINGLE BELL"
    story = "A ball that is a bell: silver, with the slit and two holes that let the sound out, and a red enamelled crown with its loop."
    #        ink     silver                           white   red                                     loop                    belt           half
    pal = "#100c18 #646c84 #b4bcd0 #e8f0fc #ffffff #500818 #b01828 #e83840 #ff9890 #b0bcd0 #f4f8ff #ffd868 #a87820 #6c7088 #100c18 #d87070"
    mats = dict(silver=(1, 1, 2, 3, 4, 1), ink=(0, 0, 0, 0, 0, 0), red=(5, 5, 6, 7, 8, 8), loop=(9, 9, 10, 10, 4, 10), belt=(12, 12, 11, 11, 4, 11))
    half = {("silver", "ink"): 13, ("red", "loop"): 15}
    cga_ = dict(silver="kk gg yy yy yy gg", ink="kk kk kk kk kk kk", red="kk rr rr rr rr yy", loop="yy yy yy yy yy yy", belt="kk kk kk kk kk kk")
    herc_ = dict(silver="034444", ink="000000", red="000000", loop="444444", belt="000000")
    dark = ("red",)
    spark = (6, 7, 10)
    hit = {6: "#ff4848", 7: "#ff8080", 11: "#ffffff", 2: "#f0f4ff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY, 0, 2)
        m[np.abs(r - HALFWAY) < .95] = 4
        x, y = u * .87 + v * .5, v * .87 - u * .5
        m[(np.abs(y) < .95) & (np.abs(x) < 6)] = 1
        m[near(x, y, -5.4, 0, 2.5) | near(x, y, 5.4, 0, 2.5)] = 1
        k = np.hypot((a - .8) / 1.0, (b + .8) / 1.0)
        m[(k < 4.9) & (k > 2.2)] = 3
        return m


# --------------------------------------------------------------------------
# the second round: a crescent on one side, the great wheel on the other
# --------------------------------------------------------------------------
class Night(Skin):
    """The moon is a disc round the pole with a second disc bitten out of it, low on
    the right, so that what is left lies in the light; the wheel is one cog of eight
    teeth round the far pole, with a hole. What varies:
    disc, bite   (u, v, r): how deep the crescent is
    shine        the bite is not sky but the moon's own dark side, faint
    stars        (u, v, r) in the sky: they are the island on the side of the ball
                 that the bite leaves empty
    the sixteen  0-3 the moon, 4 its edge, 5-8 the sky and the lit rim, 9 the star,
                 10-12 the wheel, 13 14 the wheel's ground, 15 earthshine"""
    disc, bite, shine, stars = (-1.2, -1.0, 10.2), (3.9, 3.3, 7.6), False, ()
    cog, cogh = (5.7, 8.9, 2.3), (5.0, 7.5, 1.9)                # on Hercules short of the white line, or it is a football
    mats = dict(moon=(0, 0, 1, 2, 3, 1), sky=(5, 5, 6, 7, 8, 8), shine=(5, 5, 15, 15, 8, 8), star=(9, 9, 9, 9, 3, 9),
                wheel=(10, 10, 11, 12, 3, 12), ground=(14, 13, 14, 14, 7, 7), shore=(13, 13, 13, 13, 13, 13))
    half = {("moon", "sky"): 4, ("moon", "shine"): 4}
    # a yellow crescent on black in a green ring; a green wheel on black in a red one
    cga_ = dict(moon="kk yy yy yy yy yy", sky="gg kk kk kk kk gg", shine="gg kg kg kg kg gg", star="yy yy yy yy yy yy",
                wheel="gg gg gg gg gg gg", ground="rr kk kk kk kk rr", shore="kk kk kk kk kk kk")
    # white on black, in a white line; the faint side of the moon one dot in four
    herc_ = dict(moon="034444", sky="000000", shine="111111", star="444444", wheel="444444", ground="000000", shore="000000")
    dark, line = ("sky", "shine", "ground", "shore"), .87
    streak_ = dict(sky=("kg", 1), shine=("kg", 1), ground=("kr", 1), shore=("kr", 1))
    weigh = {"star": 1.5}
    spark = (11, 9, 3)
    hit = {0: "#f0d890", 1: "#ffffff", 2: "#ffffff", 6: "#4858ff", 7: "#80a0ff", 9: "#ffffff", 10: "#c0d0ff", 11: "#ffffff", 12: "#ffffff"}

    def draw(self, n, p):
        u, v, r, a, b, q = sides(n, p)
        m = np.where(r < HALFWAY, 1, 5)
        m[np.abs(r - HALFWAY) < .55] = 6
        moon = near(u, v, *self.disc) & (r < HALFWAY - .5)
        bite = near(u, v, *self.bite)
        m[moon & ~bite] = 0
        if self.shine:
            m[moon & bite] = 2
        for st in self.stars:
            m[near(u, v, *st)] = 3
        root, tip, hole = self.cog if n.shape[1] <= F.BBW * F.SS else self.cogh
        t = np.arctan2(b, a)
        m[(q < root) | ((q < tip) & (np.cos(8 * t) > .1))] = 4
        m[q < hole] = 5
        return m


#            moon                                    edge    sky                             star    wheel                   ground          shine
class Crescent(Night):
    name, title = "crescent", "CRESCENT AND GREAT WHEEL"
    story = "A fat crescent on a blue sky with one star; on the far side the great wheel, blued silver on midnight."
    pal = "#b49c80 #ecdcb0 #fff8d8 #ffffff #a0987c #141c70 #2430a8 #4050e0 #90a8ff #ffd860 #40588c #7c98cc #b0c8f0 #080c28 #101840 #1c2860"
    stars = ((6.8, 5.6, 2.6),)


class Old(Night):
    name, title = "old-moon", "OLD MOON, BRASS ON BOTTLE GREEN"
    story = "The shallowest bite: most of the moon is there, and nothing in the sky. The great wheel in brass on bottle green."
    pal = "#b49c80 #ecdcb0 #fff8d8 #ffffff #a0987c #141c70 #2430a8 #4050e0 #90a8ff #ffd860 #7c5010 #c08828 #f0c050 #04201c #0c3830 #5c6c98"
    disc, bite = (-.6, -.5, 10.8), (6.2, 5.0, 7.0)


class Shine(Night):
    name, title = "earthshine", "EARTHSHINE, BRASS ON VIOLET"
    story = "A fat crescent with the rest of the moon faint in its arms, as it is a few nights after new. The great wheel in brass on deep violet."
    pal = "#b49c80 #ecdcb0 #fff8d8 #ffffff #a0987c #141c50 #20307c #3850b4 #98b0ff #ffd860 #885c20 #c89838 #f0c860 #180830 #301050 #6474a4"
    disc, bite, shine = (-.8, -.7, 10.4), (3.9, 3.2, 7.9), True


class Stars(Night):
    name, title = "two-stars", "THIN CRESCENT, SILVER ON OXBLOOD"
    story = "The deepest bite, a true crescent with two stars by it. The great wheel in grey silver on oxblood."
    pal = "#b49c80 #ecdcb0 #fff8d8 #ffffff #a0987c #141c70 #2430a8 #4050e0 #90a8ff #ffe080 #545c78 #8c98b4 #c4d0e4 #30081c #601030 #802040"
    disc, bite, stars = (-.8, -.6, 9.8), (2.9, 2.4, 7.9), ((3.4, -1.6, 1.6), (4.8, 5.4, 2.1))


SKINS = [Crescent, Old, Shine, Stars, Jewel, Hours, Gear, Eye, Moon, Key, Porcelain, Bell]
PICK, SECOND = "crescent", "earthshine"
CHOSEN = [PICK, SECOND, "moon"]
ROUND2 = ["crescent", "earthshine", "old-moon", "two-stars"]


# --------------------------------------------------------------------------
# a ball in the engine's form
# --------------------------------------------------------------------------
class Ball(B.Ball):
    def __init__(self, skin):
        self.skin, self.tech = skin, "A"
        self.geo, self.hgeo = F.Geo(F.BW, F.BH, R, F.ASPECT), F.Geo(F.HW, F.HH, F.HR, F.HASPECT)
        self.geo.shade, self.hgeo.shade = shade_of(self.geo), shade_of(self.hgeo)
        self.poles = F.fib_poles(F.NPOLE)
        self.frames = [skin.frame(self.geo, p) for p in self.poles]
        self.cframes = [skin.frame(self.geo, p, "cga") for p in self.poles]
        self.hframes = [skin.frame(self.hgeo, p, "herc") for p in self.poles]
        bl, hb = skin.blurs(), skin.blurs("herc", W=F.HBW, H=F.HBH, R=F.HR, aspect=F.HASPECT, e=2 * F.BLUR_E, hh=F.HH / 2)
        self.bgeo, self.blur, self.cblur = [g for g, _ in bl], [f for _, f in bl], [f for _, f in skin.blurs("cga")]
        self.hblur = [f for _, f in hb]
        self.bhot = [(int(g.centre[0]), int(g.centre[1])) for g in self.bgeo]
        self.hbhot = [(int(g.centre[0]), int(g.centre[1])) for g, _ in hb]
        self.reset()


# --------------------------------------------------------------------------
# the table
# --------------------------------------------------------------------------
HY = 1.56                                                       # Hercules lines a world line
LOWLINE = 212


class Plate:
    """../../clockwork/tower/out/escapement.json for the VGA, ../out/esc-*-plate.png and their
    cover layers, ../ecards.py's, for the two small cards."""

    def __init__(self):
        with open(os.path.join(PLAN, "clockwork/tower/out/escapement.json")) as f:
            d = json.load(f)
        raw = lambda s: np.frombuffer(base64.b64decode(s), np.uint8).reshape(-1, 3)   # noqa: E731
        self.w, self.h = d["w"], d["h"]
        self.idx = np.frombuffer(zlib.decompress(base64.b64decode(d["idx"])), np.uint8).reshape(self.h, self.w)
        self.over = np.unpackbits(np.frombuffer(base64.b64decode(d["over"]), np.uint8)).reshape(self.h, self.w).astype(bool)
        self.pal = {"top": raw(d["pal"]).copy(), "low": raw(d["pal"]).copy()}
        self.pal["low"][48:64] = raw(d["low_art"])
        self.d, self.raw, self.runs = d, raw, []
        for r in d["runs"]:
            fr = [raw(f) for f in r["frames"]]
            for z in ("top", "low"):
                if r["zone"] in (None, z):
                    self.pal[z][r["start"]:r["start"] + r["n"]] = fr[0]
            if d["kinds"][r["name"]] == "cycle":
                self.runs.append(dict(start=r["start"], n=r["n"], ms=r["ms"], zone=r["zone"], frames=fr))
        self.rgb = np.concatenate([self.pal["top"][self.idx[:LOWLINE]], self.pal["low"][self.idx[LOWLINE:]]])
        self.moods = {q["id"]: self.mood(q) for q in d["scenes"]}
        rd = lambda n: np.asarray(Image.open(os.path.join(HERE, "../out/esc-%s.png" % n))).astype(np.uint8)   # noqa: E731
        self.cga, self.herc, self.cover, self.hover = rd("cga-plate"), rd("herc-plate"), rd("cga-over").astype(bool), rd("herc-over").astype(bool)

    def mood(self, q):
        """A scene's two palettes, and what cycles in it."""
        z2 = {z: p.copy() for z, p in self.pal.items()}
        runs = []
        for z, p in z2.items():
            if q["art"]:
                a = self.raw(q["art"])
                p[:len(a)] = a
        z2["low"][48:64] = self.raw(q["art_low"] or self.d["low_art"])
        for r in self.d["runs"]:
            v = q["runs"].get(r["name"], r)
            fr = [self.raw(f) for f in v["frames"]]
            for z in z2:
                if r["zone"] in (None, z):
                    z2[z][r["start"]:r["start"] + r["n"]] = fr[0]
            if self.d["kinds"][r["name"]] == "cycle":
                runs.append(dict(start=r["start"], n=r["n"], ms=v["ms"], zone=r["zone"], frames=fr))
        return dict(id=q["id"], label=q["label"], pal=z2, runs=runs,
                    rgb=np.concatenate([z2["top"][self.idx[:LOWLINE]], z2["low"][self.idx[LOWLINE:]]]))

    def scene(self, ball, cx, cy, w, hh, card, blur=True, under=True, mood=None, pal16=None):
        """w x hh world pixels round the ball at (cx, cy), as rgb. The rails and
        the owl go over it, as in the game."""
        x0, y0 = int(np.clip(round(cx) - w // 2, 0, self.w - w)), int(np.clip(round(cy) - hh // 2, 0, self.h - hh))
        f, hx, hy = ball.pick(card, blur)
        if card == "herc":
            sx, sy, pal, a, ov = 2, HY, F.HPAL, self.herc, self.hover
            wx, wy = int(round(x0 * 2)), int(round(y0 * HY))
            a, ov = a[wy:wy + int(hh * HY), wx:wx + w * 2], ov[wy:wy + int(hh * HY), wx:wx + w * 2]
            px, py = int(round(cx * 2)) - wx - hx, int(round(cy * HY)) - wy - hy
            a = pal[a].copy()
        else:
            pal = CGAS[mood or "work"] if card == "cga" else ball.skin.pal if pal16 is None else pal16
            a = (pal[self.cga] if card == "cga" else self.moods[mood]["rgb"] if mood else self.rgb)[y0:y0 + hh, x0:x0 + w].copy()
            ov = (self.cover if card == "cga" else self.over)[y0:y0 + hh, x0:x0 + w]
            px, py = int(round(cx)) - x0 - hx, int(round(cy)) - y0 - hy
        was = a.copy()
        B.put(a, f, px, py, pal)
        if under:
            a[ov] = was[ov]
        return a


CARDS = ("vga", "cga", "herc")
SAY = dict(vga="VGA", cga="a real CGA", herc="a real Hercules")
# where the ball is put: the darkest and the brightest of this table
PLACES = [("the pit under the clock", 226, 180), ("blue-black iron", 96, 210), ("the gear floor", 92, 520),
          ("the great gear, brass", 84, 392), ("the ramp's foot", 190, 384), ("the clock's dial", 180, 74),
          ("the lit display", 166, 452), ("beside the silver rail", 24, 480)]


def grow(a, k, card):
    return F.mag(a, k / 2, k * 1.2 / HY) if card == "herc" else F.mag(a, k, k * 1.2)


# --------------------------------------------------------------------------
# the measures
# --------------------------------------------------------------------------
def stands_out(ball, plate):
    """Of the ball's pixels, the share plainly unlike the ground it lies on (over 70
    from the ground's mean, colour weighed as the eye does): its worst twentieth of
    the frames, at the worst of the eight places. On the VGA in every mood."""
    looks = [("vga", m, plate.moods[m]["rgb"], ball.frames, ball.skin.pal) for m in plate.moods] + [("cga", m, c[plate.cga], ball.cframes, c) for m, c in CGAS.items()]
    out = {}
    for card, mood, art, fr, pal in looks:
        for say, x, y in PLACES:
            g = art[y - 12:y + 12, x - 14:x + 14].reshape(-1, 3).astype(float).mean(0)
            v = float(np.percentile([(np.sqrt((((pal[f[f != 255]].astype(float) - g) ** 2) * (.9, 1.5, .6)).sum(-1)) > 70).mean() for f in fr], 5))
            if v < out.get(card, (9,))[0]:
                out[card] = (v, say + (", " + mood if mood else ""))
    return out


def score(ball, plate):
    return {st: K3.score(ball, st) for st in ("vga", "herc")}, stands_out(ball, plate)


# --------------------------------------------------------------------------
# the pictures
# --------------------------------------------------------------------------
#        px an image, dx, dy, images, from
RUNS = [("at rest", 0, 0, 1, 1, (92, 505)), ("2 px an image, down", 2, .12, .99, 7, (92, 505)), ("5 px, right, over the iron", 5, .99, -.1, 7, (76, 187)),
        ("10 px, down left, gears", 10, -.7, .7, 6, (215, 500)), ("18 px, right: blur", 18, 1, 0, 3, (90, 540)), ("18 px, down", 18, 0, 1, 2, (120, 500))]


def film(ball, plate, card, sp, dx, dy, n, at, w, hh, skip=1):
    ball.reset()
    x, y = at
    out = []
    for i in range(n * skip):
        ball.advance(sp * dx, sp * dy / F.ASPECT)
        x, y = x + sp * dx, y + sp * dy / F.ASPECT
        a = plate.scene(ball, x, y, w, hh, card)
        if i % skip == 0:
            out.append(a)
    return out


def block(ball, plate):
    """One candidate's part of candidates.png: rolling on the three cards, then in
    eight places."""
    s, k, w, hh = ball.skin, 3, 24, 18
    cw, ch = w * k + 2, int(hh * k * 1.2) + 2
    n = sum(r[4] for r in RUNS)
    pk = 3
    top = 48
    img = B.sheet(170 + n * cw + len(RUNS) * 10, top + 6 * ch + 26 + 14)
    F.label(img, (6, 4), s.title + {PICK: "   - THE PICK", SECOND: "   - runner-up", "moon": "   - the last round's pick"}.get(s.name, ""), fill=(255, 220, 120), font=F.FONTB)
    for j, c in enumerate(CARDS):
        F.label(img, (6, top + 24 + j * ch), SAY[c])
        x = 170
        for say, sp, dx, dy, m, at in RUNS:
            if j == 0:
                F.label(img, (x, top - 20), say if m > 2 else say.split(":")[0][:11])
            for a in film(ball, plate, c, sp, dx, dy, m, at, w, hh):
                B.paste(img, grow(a, k, c)[:ch - 2, :cw - 2], x, top + j * ch)
                x += cw
            x += 10
        y = top + 3 * ch + 26
        F.label(img, (6, y + 20 + j * ch), "in place: " + SAY[c])
        for i, (say, px, py) in enumerate(PLACES):
            for q in (0, 1):
                ball.reset()
                ball.advance(4 * q, (3 if q == 0 else 24))
                a = grow(plate.scene(ball, px, py, 36, hh, c, False), pk, c)[:ch - 2, :36 * pk]
                B.paste(img, a, 170 + (i * 2 + q) * (36 * pk + 2) + i * 6, y + j * ch)
            if j == 0:
                F.label(img, (170 + i * (2 * (36 * pk + 2) + 6), y - 18), say)
    return img


def strip(ball, plate):
    """The picture to judge one of the three by: images running, over the table."""
    s, k, w, hh, n = ball.skin, 5, 22, 18, 14
    cw, ch = w * k + 2, int(hh * k * 1.2) + 4
    rows = [("1 px an image, down:\nnearly at rest", 1, .1, .99, "vga", (92, 505), 0, None), ("2 px, right, iron", 2, 1, .05, "vga", (84, 187), 0, None),
            ("4 px, down, gears", 4, 0, 1, "vga", (208, 490), 0, None), ("6 px, down left", 6, -.7, .7, "vga", (208, 490), 0, None),
            ("8 px, up", 8, .1, -.99, "vga", (92, 600), 0, None), ("12 px, right", 12, 1, 0, "vga", (76, 540), 0, None),
            ("18 px: blur, right", 18, 1, 0, "vga", (44, 540), 0, None), ("18 px: blur, down left", 18, -.7, .7, "vga", (250, 440), 0, None),
            ("4 px, STRUCK on\nthe 4th image", 4, .3, .95, "vga", (208, 490), 3, None)]
    rows += [("6 px: " + plate.moods[m]["label"], 6, .3, .95, "vga", (208, 490), 0, m) for m in plate.moods if m != "work"]
    rows += [("4 px: a real CGA,\n" + plate.moods[m]["label"], 4, .3, .95, "cga", (208, 490), 0, m) for m in plate.moods]
    rows += [("8 px, up: " + SAY[c], 8, .1, -.99, c, (92, 600), 0, None) for c in ("cga", "herc")]
    rows += [("4 px: " + SAY["herc"], 4, .3, .95, "herc", (208, 490), 0, None), ("4 px, right, over the\nowl's wheel: Hercules", 4, 1, .1, "herc", (222, 300), 0, None),
             ("the same: CGA", 4, 1, .1, "cga", (222, 300), 0, None)]
    rows += [("18 px: " + SAY[c], 18, 1, 0, c, (44, 540), 0, None) for c in ("cga", "herc")]
    img = B.sheet(170 + n * cw, 30 + len(rows) * ch)
    F.label(img, (6, 6), s.title + " - %d images running, 35 a second, read left to right" % n, fill=(255, 220, 120), font=F.FONTB)
    fl = s.flare("vga")["frames"]
    for j, (say, sp, dx, dy, card, (x, y), hit, mood) in enumerate(rows):
        F.label(img, (6, 44 + j * ch), say)
        ball.reset()
        for i in range(n):
            ball.advance(sp * dx, sp * dy / F.ASPECT)
            x, y = x + sp * dx, y + sp * dy / F.ASPECT
            q = (i - hit) // 2 if hit and i >= hit else 99
            a = plate.scene(ball, x, y, w, hh, card, mood=mood, pal16=np.array(fl[q], np.uint8) if q < len(fl) else None)
            B.paste(img, grow(a, k, card)[:ch - 4, :cw - 2], 170 + i * cw, 28 + j * ch)
    B.save(img, "strip-%s.png" % s.name, OUT)


def write_json(ball):
    """kball.out_json's form, key for key as ../../k640/ball/out3's; the CGA's colours are this table's."""
    s = ball.skin
    s.no = [c.name for c in SKINS].index(s.name) + 1
    enc = lambda q: dict(ms=round(q["ms"], 2), frames=[base64.b64encode(np.array(f, np.uint8).tobytes()).decode() for f in q["frames"]])  # noqa: E731
    nm = "esc-ball-%s.json" % s.name
    B.out_json(ball, OUT, nm, dict(glow=dict(start=64, n=16, states=dict(vga=dict(idle=enc(s.idle("vga")), flare=enc(s.flare("vga")))))))
    p = os.path.join(OUT, nm)
    with open(p) as f:
        d = json.load(f)
    d["cga"]["pal"] = CGA.tolist()
    with open(p, "w") as f:
        json.dump(d, f, separators=(",", ":"))


def sizes(ball):
    """The chunk the engine's own tool makes of it, and zlib-9 of that."""
    of = {f.tobytes(): c for f, c in zip(ball.frames, ball.cframes)}
    of.update({f.tobytes(): c for a, b in zip(ball.blur, ball.cblur) for f, c in zip(a, b)})
    return B.sizes(ball, lambda g, sk, f: of[np.asarray(f).astype(np.uint8).tobytes()])


def z64(a):
    return base64.b64encode(zlib.compress(np.asarray(a, np.uint8).tobytes(), 9)).decode()


def page_ball(ball):
    s = ball.skin
    flat = lambda q: np.stack([f for v in q for f in v])                          # noqa: E731
    return dict(name=s.name, title=s.title, story=s.story, final=s.name in CHOSEN, now=s.name in ROUND2, tag={PICK: "My pick", SECOND: "Runner-up", "moon": "Last round's pick"}.get(s.name, ""), pal=s.pal.tolist(), flare=s.flare("vga")["frames"],
                vga=z64(np.stack(ball.frames)), vb=z64(flat(ball.blur)), cga=z64(np.stack(ball.cframes)), cb=z64(flat(ball.cblur)),
                herc=z64(np.stack(ball.hframes)), hb=z64(flat(ball.hblur)), hot=ball.bhot, hhot=ball.hbhot)


def one(cls):
    ball, plate = Ball(cls()), Plate()
    sz = None
    if cls.name in CHOSEN:
        strip(ball, plate)
        write_json(ball)
        sz = sizes(ball)
    return np.asarray(block(ball, plate)), score(ball, plate), page_ball(ball), sz


def page(balls):
    pl = Plate()
    ink = lambda m: dict(label=m["label"], top=z64(m["pal"]["top"]), low=z64(m["pal"]["low"]),  # noqa: E731
                         runs=[dict(at=r["start"], n=r["n"], ms=r["ms"], zone=r["zone"], f=z64(np.stack(r["frames"])), k=len(r["frames"])) for r in m["runs"]])
    data = dict(w=pl.w, h=pl.h, split=LOWLINE, idx=z64(pl.idx), over=z64(np.packbits(pl.over)), cga=z64(pl.cga), cover=z64(np.packbits(pl.cover)),
                herc=z64(np.packbits(pl.herc)), hover=z64(np.packbits(pl.hover)), hy=HY, cgapal=[CGAS[m].tolist() for m in pl.moods], moods=[ink(m) for m in pl.moods.values()], balls=balls, start=list(B.START))
    with open(os.path.join(HERE, "choose.src.html")) as f:
        src = f.read()
    assert src.count("/*DATA*/null") == 1
    with open(os.path.join(HERE, "choose.html"), "w") as f:
        f.write(src.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))


def main():
    os.makedirs(OUT, exist_ok=True)
    order = ROUND2 + ["moon"]
    sk = sorted(SKINS, key=lambda c: order.index(c.name) if c.name in order else 9)
    with ProcessPoolExecutor(4) as pool:
        got = list(pool.map(one, sk))
    B.save(Image.fromarray(np.concatenate([g[0] for g in got])), "candidates.png", OUT)
    page([g[2] for g in got])
    f2 = lambda v: " ".join("%.2f" % q for q in v)                               # noqa: E731
    with open(os.path.join(OUT, "scores.txt"), "w") as f:
        f.write("COMPUTED by eball.py with ../../k640/ball/kball3.py's score(): 24 ways of holding the ball, 8 ways of rolling it.\n"
                "glance  how different the ball is a quarter, a half, three quarters of a turn on, blurred by 2 pixels as a glance has it\n"
                "way     how often the best match of one image in the next lies the way the ball rolls, at 4 6 8 12 pixels an image\n"
                "points  how truly the middle of the light says where the pole is (a correlation; 1 is always)\n"
                "step    how different two images running are, at 2 4 6 8 12\n"
                "stands  the share of its pixels plainly unlike the ground, at the worst place and mood, in its worst frames\n"
                "The measures see brightness and not colour. herc: the Hercules' tones laid on the VGA's frames.\n"
                "For scale, 640K's phosphor: glance 0.20 0.27 0.20, way 0.64 0.67 0.66 0.54, points 0.79; its old grid: 0.13 0.13 0.13, 0.75 0.73 0.60 0.19, 0.34\n\n")
        for c, (_, (sc, so), _, sz) in zip(sk, got):
            for st in sc:
                q = sc[st]
                f.write("%-26s %-4s glance %s  way %s  points %.2f  step %s\n" % (
                    c.title if st == "vga" else "", st, f2(q["look"].values()), f2(list(q["way"].values())[1:]), q["points"], f2(q["step"].values())))
            f.write("%-26s stands %s\n" % ("", ";  ".join("%s %.2f (%s)" % ((k,) + v) for k, v in so.items())))
            if sz:
                f.write("%-26s chunk  %s\n" % ("", "  ".join("%s %d (zlib %d)" % ((k,) + v) for k, v in sz.items())))
    print(open(os.path.join(OUT, "scores.txt")).read())


if __name__ == "__main__":
    main()
