#!/usr/bin/env python3
"""rrscanproto.py - Regulus Run's SCAN and COMMS panels: a host-side
PROTOTYPE (docs/plans/completed/REGULUS-NAV-PLAN.md, "Scan and communication panels:
prototype"). Pictures and numbers for a design decision; nothing in the game
reads any of it.

    python3 tools/rrscanproto.py --selfcheck
    python3 tools/rrscanproto.py --report            capacities and cost estimates
    python3 tools/rrscanproto.py --out DIR           every mock-up, sheets, GIFs (needs PIL)
        [--shot vga=PNG --shot cga=PNG --shot herc=PNG]   the cockpits to paint over

The candidates, each drawn on Hercules, CGA and mode 0Dh (VGA), in the
cockpit's 8x8 glyphs and in a prototype SMALL font:

    A  COCKPIT PANEL   the text replaces the cockpit's LOWER CONSOLE while it
                       is open; the 3D view keeps running above it.
    B  VIEWFINDER      the panel takes over the 3D VIEW; no scene is drawn, so
                       the frame is free for a LARGE portrait or a ROTATING
                       object (R3D drawing into a sub-window) beside the text.
    C  HYBRID          B out of combat; in combat a COMPACT console form that
                       keeps the scanner (and the message line, the side posts)
                       live. The same text source feeds all of them.

Four screens each: SCAN of a station (HIGHDOCK), SCAN of an enemy ship (the
gunship), a LONG COMM (KRAG hailing), SCAN of a planet (ASH: a phase-lit disc
in B). The text is apps/regulus/art/scantext.txt, wrapped here to each box.

THE SMALL FONTS BELOW ARE THIS PROTOTYPE'S, for these pictures only:
another agent is building the game's real small font (REGULUS-COMBAT-PLAN
Wave 7). LO (320x200): 4x5 capitals (a sixth row for a comma's tail) in a
5x7 cell. Hercules: 5x7 capitals in a 6x9 cell. Note that a Hercules pixel is
1.55 times as tall as it is wide, so the cockpit's 8x8 glyph on Hercules is
already PHYSICALLY smaller than the LO small font (8/720 x 8/464 of the
screen against 5/320 x 7/267): Hercules' "small" is a dense-table option.

Cost estimates are ESTIMATES: products of REGULUS-SPEC 6.4/6.5/8.3/13.3's
measured unit costs and rrrender's span and polygon counts, with the per-byte
constants named in COST below. Nothing here was run on MartyPC.
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrtables as T    # noqa: E402
import rrrender as R    # noqa: E402
import rrpanel as P     # noqa: E402
import rrface as F      # noqa: E402

TEXTFILE = os.path.join(ROOT, "apps", "regulus", "art", "scantext.txt")
SCRATCH = "/tmp/claude-0/s/957589517167/scratchpad"
SHOTS = {
    "vga": os.path.join(SCRATCH, "faces", "mock-vga-1x.png"),
    "cga": os.path.join(SCRATCH, "faces", "mock-cga-1x.png"),
    "herc": os.path.join(SCRATCH, "faces", "mock-herc-1x.png"),
}
ADPS = ("herc", "cga", "vga")
FACE_ADP = {"herc": "herc", "cga": "cga", "vga": "p16"}     # rrface's names
REND_ADP = {"herc": "herc", "cga": "cga", "vga": "planar16"}  # rrrender's

# =====================================================================
# The prototype SMALL fonts (data). '#' on. LO: 4 wide, rows 0-4 the
# capital, row 5 a tail (, ;). Hercules: 5 wide, rows 0-6, row 7 a tail.
# =====================================================================
SMALL_LO = """
A .##./#..#/####/#..#/#..#
B ###./#..#/###./#..#/###.
C .###/#.../#.../#.../.###
D ###./#..#/#..#/#..#/###.
E ####/#.../###./#.../####
F ####/#.../###./#.../#...
G .###/#.../#.##/#..#/.###
H #..#/#..#/####/#..#/#..#
I ###./.#../.#../.#../###.
J ..##/...#/...#/#..#/.##.
K #..#/#.#./##../#.#./#..#
L #.../#.../#.../#.../####
M #..#/####/####/#..#/#..#
N #..#/##.#/#.##/#..#/#..#
O .##./#..#/#..#/#..#/.##.
P ###./#..#/###./#.../#...
Q .##./#..#/#..#/#.##/.###
R ###./#..#/###./#.#./#..#
S .###/#.../.##./...#/###.
T ###./.#../.#../.#../.#..
U #..#/#..#/#..#/#..#/.##.
V #.#./#.#./#.#./#.#./.#..
W #..#/#..#/####/####/#..#
X #..#/#..#/.##./#..#/#..#
Y #.#./#.#./.#../.#../.#..
Z ####/...#/.##./#.../####
0 ###./#.#./#.#./#.#./###.
1 .#../##../.#../.#../###.
2 ###./...#/.##./#.../####
3 ###./...#/.##./...#/###.
4 #..#/#..#/####/...#/...#
5 ####/#.../###./...#/###.
6 .##./#.../###./#..#/.##.
7 ####/...#/..#./.#../.#..
8 .##./#..#/.##./#..#/.##.
9 .##./#..#/.###/...#/.##.
! .#../.#../.#../..../.#..
" #.#./#.#./..../..../....
# #.#./###./#.#./###./#.#.
% #..#/..#./.#../#.../#..#
& .#../#.#./.#../#.#./.#.#
' .#../.#../..../..../....
( ..#./.#../.#../.#../..#.
) .#../..#./..#./..#./.#..
* ..../#.#./.#../#.#./....
+ ..../.#../###./.#../....
, ..../..../..../..../.#../#...
- ..../..../###./..../....
. ..../..../..../..../.#..
/ ...#/..#./..#./.#../#...
: ..../.#../..../.#../....
; ..../.#../..../..../.#../#...
< ..#./.#../#.../.#../..#.
= ..../###./..../###./....
> #.../.#../..#./.#../#...
? ###./...#/.##./..../.#..
@ .##./#..#/#.##/#.../.###
[ ##../#.../#.../#.../##..
] .##./..#./..#./..#./.##.
^ .#../#.#./..../..../....
_ ..../..../..../..../####
"""
SMALL_HERC = """
A .###./#...#/#...#/#####/#...#/#...#/#...#
B ####./#...#/#...#/####./#...#/#...#/####.
C .###./#...#/#..../#..../#..../#...#/.###.
D ###../#..#./#...#/#...#/#...#/#..#./###..
E #####/#..../#..../####./#..../#..../#####
F #####/#..../#..../####./#..../#..../#....
G .###./#...#/#..../#.###/#...#/#...#/.####
H #...#/#...#/#...#/#####/#...#/#...#/#...#
I .###./..#../..#../..#../..#../..#../.###.
J ..###/...#./...#./...#./...#./#..#./.##..
K #...#/#..#./#.#../##.../#.#../#..#./#...#
L #..../#..../#..../#..../#..../#..../#####
M #...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#
N #...#/#...#/##..#/#.#.#/#..##/#...#/#...#
O .###./#...#/#...#/#...#/#...#/#...#/.###.
P ####./#...#/#...#/####./#..../#..../#....
Q .###./#...#/#...#/#...#/#.#.#/#..#./.##.#
R ####./#...#/#...#/####./#.#../#..#./#...#
S .####/#..../#..../.###./....#/....#/####.
T #####/..#../..#../..#../..#../..#../..#..
U #...#/#...#/#...#/#...#/#...#/#...#/.###.
V #...#/#...#/#...#/#...#/#...#/.#.#./..#..
W #...#/#...#/#...#/#.#.#/#.#.#/#.#.#/.#.#.
X #...#/#...#/.#.#./..#../.#.#./#...#/#...#
Y #...#/#...#/#...#/.#.#./..#../..#../..#..
Z #####/....#/...#./..#../.#.../#..../#####
0 .###./#...#/#..##/#.#.#/##..#/#...#/.###.
1 ..#../.##../..#../..#../..#../..#../.###.
2 .###./#...#/....#/...#./..#../.#.../#####
3 #####/...#./..#../...#./....#/#...#/.###.
4 ...#./..##./.#.#./#..#./#####/...#./...#.
5 #####/#..../####./....#/....#/#...#/.###.
6 ..##./.#.../#..../####./#...#/#...#/.###.
7 #####/....#/...#./..#../.#.../.#.../.#...
8 .###./#...#/#...#/.###./#...#/#...#/.###.
9 .###./#...#/#...#/.####/....#/...#./.##..
! ..#../..#../..#../..#../..#../...../..#..
" .#.#./.#.#./.#.#./...../...../...../.....
# .#.#./.#.#./#####/.#.#./#####/.#.#./.#.#.
% ##.../##..#/...#./..#../.#.../#..##/...##
& .##../#..#./#.#../.#.../#.#.#/#..#./.##.#
' ..#../..#../.#.../...../...../...../.....
( ...#./..#../.#.../.#.../.#.../..#../...#.
) .#.../..#../...#./...#./...#./..#../.#...
* ...../..#../#.#.#/.###./#.#.#/..#../.....
+ ...../..#../..#../#####/..#../..#../.....
, ...../...../...../...../...../.##../..#../.#...
- ...../...../...../#####/...../...../.....
. ...../...../...../...../...../.##../.##..
/ ...../....#/...#./..#../.#.../#..../.....
: ...../.##../.##../...../.##../.##../.....
; ...../.##../.##../...../.##../..#../.#...
< ...#./..#../.#.../#..../.#.../..#../...#.
= ...../...../#####/...../#####/...../.....
> .#.../..#../...#./....#/...#./..#../.#...
? .###./#...#/....#/...#./..#../...../..#..
@ .###./#...#/....#/.##.#/#.#.#/#.#.#/.###.
[ .###./.#.../.#.../.#.../.#.../.#.../.###.
] .###./...#./...#./...#./...#./...#./.###.
^ ..#../.#.#./#...#/...../...../...../.....
_ ...../...../...../...../...../...../#####
"""


def _parse_small(src, w):
    g = {}
    for line in src.strip().splitlines():
        ch, rows = line[0], line[2:].split("/")
        for r in rows:
            assert len(r) == w, (ch, r)
        g[ord(ch)] = [[c == "#" for c in r] for r in rows]
    return g


class Font:
    """A fixed cell: `adv` pixels a character, `pitch` rows a line, the glyph
    `gh` rows tall drawn at the top of the cell (opaque: the whole cell)."""
    def __init__(self, name, glyphs, adv, gh, pitch):
        self.name, self.g, self.adv, self.gh, self.pitch = name, glyphs, adv, gh, pitch

    def rows(self, ch):
        o = ord(ch.upper())
        if o == 32:
            return []
        return self.g.get(o) or self.g.get(63)


def big_font(pitch):
    raw = P.font()
    g = {o: [[bool(b >> (7 - q) & 1) for q in range(8)] for b in rows] for o, rows in raw.items()}
    return Font("8x8", g, 8, 8, pitch)


FONTS = {
    # adapter class -> {"big": .., "small": ..}
    "lo": {"big": big_font(9), "small": Font("4x5", _parse_small(SMALL_LO, 4), 5, 6, 7)},
    "herc": {"big": big_font(10), "small": Font("5x7", _parse_small(SMALL_HERC, 5), 6, 8, 9)},
}


def klass(adp):
    return "herc" if adp == "herc" else "lo"


# =====================================================================
# The text source
# =====================================================================
ORDER = {"scan": ["kind", "faction", "range", "danger", "services"],
         "ship": ["class", "faction", "pilot", "hull", "shield", "weapons", "speed", "threat"],
         "comm": ["pilot", "from"]}
LABEL = {"kind": "KIND", "faction": "FACTION", "range": "RANGE", "danger": "DANGER",
         "services": "SERVICES", "class": "CLASS", "pilot": "PILOT", "hull": "HULL",
         "shield": "SHIELD", "weapons": "WEAPONS", "speed": "SPEED", "threat": "THREAT",
         "from": "FROM"}


def load_text():
    out, cur = {}, None
    with open(TEXTFILE) as f:
        for n, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            key = parts[0]
            val = parts[1].strip() if len(parts) > 1 else ""
            if key in ("scan", "ship", "comm"):
                cur = dict(type=key, name=val, fields={}, para="")
                out[val] = cur
                continue
            if cur is None:
                raise SystemExit("%s:%d: a key outside a block" % (TEXTFILE, n))
            bad = [c for c in val if not 32 <= ord(c) < 96]
            if bad:
                raise SystemExit("%s:%d: %r has no glyph" % (TEXTFILE, n, bad[0]))
            if key in ("desc", "say"):
                cur["para"] = (cur["para"] + " " + val).strip()
                if len(cur["para"]) > 240:
                    raise SystemExit("%s:%d: the paragraph passes 240 characters" % (TEXTFILE, n))
            else:
                if len(val) > 40:
                    raise SystemExit("%s:%d: a value passes 40 characters" % (TEXTFILE, n))
                cur["fields"][key] = val
    return out


def entry_bytes(e):
    """The entry as the guest would store it: per field a key byte and a
    zero-terminated value, the paragraph zero-terminated, a name byte and an
    end byte (no dictionary, no packing: PKGZ packs the file on the disk)."""
    return 2 + sum(1 + len(v) + 1 for v in e["fields"].values()) + len(e["para"]) + 1


# =====================================================================
# The picture: an INDEXED surface in the adapter's own colours (Hercules
# 0/1, CGA palette 1 0..3, mode 0Dh a Regulus-16 role), so nothing drawn can
# be a colour the card has not got.
# =====================================================================
CGA_RGB = T.CGA_RGB
DAC_RGB = [tuple(v * 255 // 63 for v in rgb) for rgb in T.DAC]
HERC_RGB = [(0, 0, 0), (255, 255, 255)]
PAL = {"herc": HERC_RGB, "cga": CGA_RGB, "vga": DAC_RGB}
ROLE = T.ROLE

# semantic colours per adapter
INK = {
    "vga": dict(bg=ROLE["black"], rim=ROLE["grey3"], edge=ROLE["steel2"], bar=ROLE["steel2"],
                barfg=ROLE["white"], label=ROLE["cyan"], value=ROLE["white"], head=ROLE["yellow"],
                warn=ROLE["orange"], dim=ROLE["grey2"], well=ROLE["black"]),
    "cga": dict(bg=0, rim=3, edge=1, bar=1, barfg=0, label=1, value=3, head=3, warn=2, dim=1, well=0),
    "herc": dict(bg=0, rim=1, edge=1, bar=1, barfg=0, label=1, value=1, head=1, warn=1, dim=1, well=0),
}
INV_WARN = {"herc": True, "cga": False, "vga": False}   # Hercules shows a warning inverted


class Surf:
    def __init__(self, w, h, px=None):
        self.w, self.h = w, h
        self.px = px if px is not None else [[0] * w for _ in range(h)]
        self.cells = 0          # opaque text cells drawn
        self.fill_px = 0        # pixels filled

    def copy(self):
        return Surf(self.w, self.h, [r[:] for r in self.px])

    def fill(self, x, y, w, h, c):
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self.px[yy]
            for xx in range(max(0, x), min(self.w, x + w)):
                row[xx] = c
        self.fill_px += max(0, w) * max(0, h)

    def frame(self, x, y, w, h, c):
        for xx in range(x, x + w):
            self.px[y][xx] = c
            self.px[y + h - 1][xx] = c
        for yy in range(y, y + h):
            self.px[yy][x] = c
            self.px[yy][x + w - 1] = c

    def paste(self, img, x, y):
        for yy, row in enumerate(img):
            for xx, v in enumerate(row):
                if 0 <= x + xx < self.w and 0 <= y + yy < self.h:
                    self.px[y + yy][x + xx] = v

    def text(self, x, y, s, font, fg, bg):
        """Opaque cells: every pixel of every cell written once."""
        for k, ch in enumerate(s):
            g = font.rows(ch)
            cx = x + k * font.adv
            for r in range(font.pitch):
                gr = g[r] if r < len(g) else None
                for q in range(font.adv):
                    on = gr is not None and q < len(gr) and gr[q]
                    if 0 <= cx + q < self.w and 0 <= y + r < self.h:
                        self.px[y + r][cx + q] = fg if on else bg
            self.cells += 1

    def rgb(self, adp):
        pal = PAL[adp]
        return [[pal[v] for v in row] for row in self.px]


def nearest(pal, rgb):
    return min(range(len(pal)), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], rgb)))


def load_base(adp, path):
    """The cockpit, in card coordinates, as indices."""
    from PIL import Image
    src = Image.open(path).convert("RGB")
    pal = PAL[adp]
    if adp == "herc":
        # MartyPC's Hercules capture is 16 pixels into the card's row and 2
        # rows down (measured against rrpanel's art: 95% agreement): put it
        # back on the card, the uncaptured strip from the art itself
        c, inst, labels = P.build("herc")
        rows = P.card_rows("herc", c)
        glyphs = P.font()
        for x, y, cmb, t in labels:
            P.draw_text("herc", rows, x, y, t, cmb, glyphs)
        P.instrument_values("herc", inst, P.SAMPLE, rows, glyphs)
        art = P.to_rgb("herc", rows)
        s = Surf(720, 348, [[1 if art[y][x][0] > 128 else 0 for x in range(720)] for y in range(348)])
        W, H = src.size
        for y in range(348):
            for x in range(16, 720):
                cx, cy = x - 16, y + 2
                if cx < W and cy < H:
                    s.px[y][x] = 1 if src.getpixel((cx, cy))[0] > 128 else 0
        return s
    if src.size != (320, 200):
        src = src.resize((320, 200), Image.NEAREST)
    cache = {}
    px = []
    for y in range(200):
        row = []
        for x in range(320):
            v = src.getpixel((x, y))
            if v not in cache:
                cache[v] = nearest(pal, v)
            row.append(cache[v])
        px.append(row)
    return Surf(320, 200, px)


# =====================================================================
# Geometry (card pixels), from rrpanel's layouts
# =====================================================================
GEO = {
    "lo": dict(view=(32, 8, 256, 128), msg=(80, 143), msgwell=(76, 141, 168, 11),
               console=(0, 152, 320, 48),
               # C's compact form: the console's left and right blocks, the
               # scanner (x 113..203) left alone
               cblocks=((0, 152, 112, 47), (204, 152, 116, 47)),
               portrait=(48, 56), sub=(96, 72)),
    "herc": dict(view=(136, 16, 448, 208), msg=(280, 247), msgwell=(272, 244, 176, 14),
                 console=(0, 258, 720, 90),
                 cblocks=((0, 258, 286, 90), (434, 258, 286, 90)),
                 portrait=(96, 88), sub=(176, 120)),
}


# =====================================================================
# Text layout: boxes, word wrap, capacity
# =====================================================================
def wrap(text, cols):
    words, lines, cur = text.split(), [], ""
    for w in words:
        while len(w) > cols:
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:cols])
            w = w[cols:]
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= cols:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class Box:
    """A text box: cols x lines of opaque cells. `put` lays out runs; the
    box records what did not fit (overflow characters: paging)."""
    def __init__(self, surf, adp, x, y, w, h, font, bg):
        self.s, self.adp, self.x, self.y, self.font, self.bg = surf, adp, x, y, font, bg
        self.cols = w // font.adv
        self.lines = max(0, h // font.pitch)
        self.w, self.h = self.cols * font.adv, self.lines * font.pitch
        self.out = []            # [(segments [(text, colour)])]
        self.overflow = 0
        self.used = 0

    @property
    def capacity(self):
        return self.cols * self.lines

    def line(self, segs):
        if len(self.out) >= self.lines:
            self.overflow += sum(len(t) for t, _ in segs)
            return False
        self.out.append(segs)
        return True

    def para(self, text, colour, first=None):
        """A paragraph; `first` = a segment list that starts the first line."""
        if first:
            pre = sum(len(t) for t, _ in first)
            ls = wrap(text, self.cols - pre)
            if not ls:
                return self.line(first)
            self.line(first + [(ls[0], colour)])
            rest = " ".join(ls[1:])
            for ln in wrap(rest, self.cols):
                self.line([(ln, colour)])
            return
        for ln in wrap(text, self.cols):
            self.line([(ln, colour)])

    def flow(self, runs):
        """Coloured runs [(text, colour)] filled line by line, words kept
        whole; a run's leading spaces are kept (the fields' separators)."""
        toks = []
        for text, col in runs:
            lead = len(text) - len(text.lstrip(" "))
            words = text.split()
            for i, w in enumerate(words):
                toks.append((w, col, lead if i == 0 else 1))
        cur, n = [], 0
        for w, col, sp in toks:
            gap = sp if cur else 0
            if n + gap + len(w) > self.cols and cur:
                self.line(cur)
                cur, n, gap = [], 0, 0
            if gap:
                cur.append((" " * gap, col))
            cur.append((w, col))
            n += gap + len(w)
        if cur:
            self.line(cur)

    def field(self, label, value, lw, ink):
        """LABEL then the value at column lw, the value wrapped under itself."""
        ls = wrap(value, self.cols - lw)
        lab = (label + " " * lw)[:lw]
        col = "warn" if label in ("DANGER", "THREAT", "DGR", "THR") and value in ("HIGH", "MODERATE") else ink["value"]
        self.line([(lab, ink["label"]), (ls[0] if ls else "", col)])
        for ln in ls[1:]:
            self.line([(" " * lw, ink["label"]), (ln, col)])

    def draw(self, chars=None, more=True):
        """Every line full width (a short line padded with blank cells, so the
        box is written once and nothing under it needs a fill). `chars`: draw
        only so many characters (the teletype); blank cells after."""
        s, f = self.s, self.font
        n = 0
        if more and self.overflow and self.out:
            last = self.out[-1]
            txt = "".join(t for t, _ in last)
            tag = " MORE>"
            if len(txt) + len(tag) > self.cols:
                cut = self.cols - len(tag)
                keep, k = [], 0
                for t, c in last:
                    keep.append((t[:max(0, cut - k)], c))
                    k += len(t)
                last = keep
            self.out[-1] = last + [(tag, "more")]
        for i in range(self.lines):
            y = self.y + i * f.pitch
            segs = self.out[i] if i < len(self.out) else []
            x = self.x
            for t, c in segs:
                if c == "more":
                    fg, bg = (INK[self.adp]["bg"], INK[self.adp]["value"]) if self.adp == "herc" else (INK[self.adp]["warn"], self.bg)
                    c = fg
                elif c == "warn":
                    if INV_WARN[self.adp]:
                        c, bg = self.bg, INK[self.adp]["value"]
                    else:
                        c, bg = INK[self.adp]["warn"], self.bg
                else:
                    bg = self.bg
                for ch in t:
                    vis = ch if (chars is None or n < chars) else " "
                    if ch != " ":
                        n += 1
                    s.text(x, y, vis, f, c, bg)
                    x += f.adv
            pad = self.cols - (x - self.x) // f.adv
            if pad > 0:
                s.text(x, y, " " * pad, f, self.bg, self.bg)
            self.used += sum(len(t.replace(" ", "")) for t, _ in segs)
        return n


# =====================================================================
# 3D in a sub-window: R3D with a geometry record of its own
# =====================================================================
POLY = [0]
_poly = R.polygon


def _counting_polygon(fr, pts, ink):
    POLY[0] += 1
    return _poly(fr, pts, ink)


R.polygon = _counting_polygon


def sub_geom(adp, w, h, zoom):
    base = T.ADAPTERS[REND_ADP[adp]]
    g = T._geom(base["name"], base["fmt"], base["screen"], (w, h), (0, 0), base["aspect"],
                base["png_scale"])
    g["fx16"] = int(round(g["fx16"] * zoom))
    g["fy16"] = int(round(g["fy16"] * zoom))
    g["F7x"], g["F7y"] = g["fx16"] << 3, g["fy16"] << 3
    return g


def fit_zoom(adp, w, h, model, fill=0.92):
    """The focal zoom at which the model's bounding sphere fills `fill` of
    the sub-window's smaller half-extent, at range R_BUMP (the size ceiling)."""
    g = sub_geom(adp, w, h, 1.0)
    m = R.model(model)
    rad = m["levels"][0]["radius"]
    S = T.scale_for_range(T.R_BUMP)
    rx = (rad * T.hi16(S, g["F7x"]) >> 6) / 16
    ry = (rad * T.hi16(S, g["F7y"]) >> 6) / 16
    return min(fill * (w / 2) / rx, fill * (h / 2) / ry)


def object_pose(model, k, n, pitch=22):
    yaw = (16 + k * 256 // n) & 255
    sc = R.ship_scene(model, T.R_BUMP, ("spin", yaw, pitch, 0))
    return sc


def render_object(adp, w, h, model, k, n, zoom):
    g = sub_geom(adp, w, h, zoom)
    POLY[0] = 0
    fr = R.render(object_pose(model, k, n), g)
    polys = POLY[0]
    img = [[fr.pixel(x, y) for x in range(w)] for y in range(h)]
    ppb = fr.ppb
    mid = sum(max(0, (x1 - 1) // ppb - x0 // ppb - 1) for _, x0, x1, _ in fr.spans if x1 > x0)
    box = fr.slots[1]
    return img, dict(polys=polys, spans=len(fr.spans), mid=mid, box=box)


def planet_disc(adp, w, h, mat, shade, phase_deg, lit_from_left=True):
    """A PHASE-LIT disc: per row the lit span and the night span (two spans a
    row, through Frame.span, the renderer's inks and dithers). The light is
    `phase_deg` round from behind the viewer: 0 full, 90 half, 150 a crescent."""
    g = sub_geom(adp, w, h, 1.0)
    fr = R.Frame(g)
    asp = g["aspect"]                      # pixel width / height
    ry = int(h * 0.44)
    rx = ry / asp
    cx, cy = w / 2, h / 2
    cphi = math.cos(math.radians(phase_deg))
    lit = T.ink(T.MAT[mat], shade)
    dark = T.ink(T.MAT["night"], 3)
    spans = 0
    for row in range(h):
        yy = (row + 0.5 - cy) / ry
        if abs(yy) >= 1:
            continue
        hw = math.sqrt(1 - yy * yy)
        x0, x1 = cx - hw * rx, cx + hw * rx
        xt = cx - hw * rx * cphi if lit_from_left is False else cx + hw * rx * cphi
        a, b, t = int(round(x0)), int(round(x1)), int(round(xt))
        if lit_from_left:
            if t > a:
                fr.span(row, a, min(t, b), lit)
                spans += 1
            if b > t:
                fr.span(row, max(t, a), b, dark)
                spans += 1
        else:
            if t > a:
                fr.span(row, a, min(t, b), dark)
                spans += 1
            if b > t:
                fr.span(row, max(t, a), b, lit)
                spans += 1
    img = [[fr.pixel(x, y) for x in range(w)] for y in range(h)]
    return img, dict(polys=0, spans=spans, mid=0, box=None, rows=2 * ry)


# =====================================================================
# Portraits
# =====================================================================
PILOTS = {p.name: p for p in F.pilots()}


def portrait(adp, name, frame, scale=1):
    img = F.frame_pixels(PILOTS[name], FACE_ADP[adp], frame)
    if scale == 1:
        return img
    return [[v for v in row for _ in range(scale)] for row in img for _ in range(scale)]


# =====================================================================
# The screens
# =====================================================================
SCREENS = ["station", "ship", "comm", "planet"]
SCREEN_ENTRY = {"station": "HIGHDOCK", "ship": "GUNSHIP", "comm": "KRAG_HAIL", "planet": "ASH"}
SCREEN_MODEL = {"station": "station", "ship": "gunship"}
MSGLINE = {"station": "HIGHDOCK STATN 12KM", "ship": "SCAN: GUNSHIP", "comm": "HAIL: KRAG",
           "planet": "ASH   PLANET 4120KM"}
MSGLINE_B = "X:CLOSE  PGDN:MORE"   # (S until WASD, REGULUS-SPEC 19.12.1)


def title_of(e):
    if e["type"] == "comm":
        return "COMM  " + e["fields"].get("from", e["name"])
    return "SCAN  " + e["name"]


def kl_of(s):
    return "herc" if s.w == 720 else "lo"


def msg(s, adp, text):
    g = GEO[klass(adp)]
    f = FONTS[klass(adp)]["big"]
    ink = INK[adp]
    txt = text.center(20)[:20]
    x, y = g["msg"]
    # (the mock-up's own clean-up: the capture's taunt is not on VID's rows
    # on Hercules - the capture is two rows down - so the well is cleared)
    s.fill(x - 4, y - 2, 20 * 8 + 8, 12 if kl_of(s) == "herc" else 10, ink["well"])
    f8 = Font(f.name, f.g, 8, 8, 8)         # VID's field: 8 rows, no leading
    s.text(x, y, txt, f8, ink["value"] if adp != "cga" else 3, ink["well"])


def draw_title(s, adp, x, y, w, font, left, right=""):
    """A title bar: the bar colour, its text inverted, one pass."""
    ink = INK[adp]
    h = font.pitch + 2
    cols = w // font.adv
    txt = (" " + left).ljust(cols - len(right) - 1) + right + " "
    txt = txt[:cols]
    s.fill(x, y, w, 1, ink["bar"])
    s.text(x, y + 1, txt, font, ink["barfg"], ink["bar"])
    rest = w - cols * font.adv
    if rest:
        s.fill(x + cols * font.adv, y + 1, rest, font.pitch, ink["bar"])
    s.fill(x, y + 1 + font.pitch, w, 1, ink["bar"])
    return h


def spill(boxes, items, ink):
    """Lay items out through boxes in order, spilling into the next box:
    ("f", label, value, label width) a field kept whole in one box; ("p",
    text, colour) a paragraph, split across boxes; ("h", text, colour) one line."""
    bi = 0

    def room(b):
        return b.lines - len(b.out)
    for it in items:
        b = boxes[bi]
        if it[0] == "n":            # the next box, if this one holds anything
            if b.out and bi + 1 < len(boxes):
                bi += 1
            continue
        if it[0] == "f":
            _, lab, val, lw = it
            need = len(wrap(val, b.cols - lw)) or 1
            while need > room(b) and bi + 1 < len(boxes):
                bi += 1
                b = boxes[bi]
                need = len(wrap(val, b.cols - lw)) or 1
            b.field(lab, val, lw, ink)
        elif it[0] == "h":
            if room(b) < 1 and bi + 1 < len(boxes):
                bi += 1
                b = boxes[bi]
            b.line([(it[1][:b.cols], it[2])])
        else:
            words = it[1]
            while True:
                ls = wrap(words, b.cols)
                k = min(room(b), len(ls))
                for ln in ls[:k]:
                    b.line([(ln, it[2])])
                if k == len(ls):
                    break
                if bi + 1 >= len(boxes):
                    for ln in ls[k:]:
                        b.line([(ln, it[2])])
                    break
                words = " ".join(ls[k:])
                bi += 1
                b = boxes[bi]


# the compact (in-combat) form: the facts that matter in a fight first, and
# on LO three-letter labels
COMPACT = {"ship": ["CLASS", "PILOT", "HULL", "SHIELD", "THREAT", "WEAPONS", "SPEED", "FACTION"],
           "scan": ["KIND", "RANGE", "DANGER", "FACTION", "SERVICES"]}
SHORT = {"CLASS": "CLS", "PILOT": "PLT", "HULL": "HUL", "SHIELD": "SHD", "THREAT": "THR",
         "WEAPONS": "WPN", "SPEED": "SPD", "FACTION": "FAC", "KIND": "KND", "RANGE": "RNG",
         "DANGER": "DGR", "SERVICES": "SRV"}


def fields_of(e):
    return [(LABEL[k], e["fields"][k]) for k in ORDER[e["type"]] if k in e["fields"]]


def compose(adp, base, cand, fsize, screen, t=0, n=16, chars=None, zooms=None):
    """-> (Surf, info). t: the animation step (object pose, mouth frame);
    chars: the teletype's characters so far (None: all)."""
    kl = klass(adp)
    g = GEO[kl]
    font = FONTS[kl][fsize]
    ink = INK[adp]
    e = TEXT[SCREEN_ENTRY[screen]]
    s = base.copy()
    s.cells = s.fill_px = 0
    info = dict(boxes=[], obj=None, portrait=None)
    talk = ("talka", "talkb")[(t // 2) % 2] if screen == "comm" else None
    if cand == "C":
        cand = "B" if screen in ("station", "planet") else "Cc"
    if cand == "A":
        x, y, w, h = g["console"]
        s.fill(x, y, w, h, ink["bg"])
        mx, my, mw, mh = g["msgwell"]
        if kl == "lo":      # the scanner's bezel reaches into the well's foot
            s.fill(mx + 1, my + mh - 1, mw - 2, y - (my + mh - 1), ink["well"])
        else:               # the side blocks' tops beside the well
            s.fill(0, y - 2, mx, 2, ink["bg"])
            s.fill(mx + mw, y - 2, 720 - mx - mw, 2, ink["bg"])
        s.frame(x + 1, y + 1, w - 2, h - 2, ink["edge"])
        pad = 4 if kl == "lo" else 6
        tx, ty, tw, th = x + pad, y + pad, w - 2 * pad, h - 2 * pad
        hh = draw_title(s, adp, tx, ty, tw, font, title_of(e), "X:CLOSE")
        ty += hh + 1
        th -= hh + 1
        if kl == "herc":
            # two columns: the fields, then the paragraph
            lw = max(len(l) for l, _ in fields_of(e)) + 1
            fw = (34 if fsize == "big" else 44) * font.adv
            b1 = Box(s, adp, tx, ty, fw, th, font, ink["bg"])
            b2 = Box(s, adp, tx + fw + font.adv * 2, ty, tw - fw - font.adv * 2, th, font, ink["bg"])
            boxes = [b1, b2]
            spill(boxes, [("f", l, v, lw) for l, v in fields_of(e)] + [("n",), ("p", e["para"], ink["value"])], ink)
        else:
            b = Box(s, adp, tx, ty, tw, th, font, ink["bg"])
            # dense: the fields run on, separated by two spaces
            run = []
            for i, (lab, val) in enumerate(fields_of(e)):
                hot = lab in ("DANGER", "THREAT") and val in ("HIGH", "MODERATE")
                run.append(((" " * 2 if i else "") + lab, ink["label"]))
                run.append((" " + val, "warn" if hot else ink["value"]))
            if e["type"] == "comm":
                b.flow([(e["fields"]["from"].split(",")[0] + ":", ink["head"]), (" " + e["para"], ink["value"])])
            else:
                b.flow(run + [("  " + e["para"], ink["value"])])
            boxes = [b]
        for b in boxes:
            b.draw(chars)
        msg(s, adp, MSGLINE[screen])
        if screen == "comm":        # the small portrait above the TGT bar talks
            px, py = F.ADP[FACE_ADP[adp]]["at"][1]
            if adp == "herc":
                py += 2               # the capture's 2-row shift (load_base)
            s.paste(portrait(adp, "KRAG", talk), px, py)
            info["portrait"] = F.SIZE[F.ADP[FACE_ADP[adp]]["grid"]]
        info["boxes"] = boxes
        info["region"] = g["console"]
        return s, info
    if cand == "Cc":
        # the compact in-combat form: two blocks, the scanner kept
        for (x, y, w, h) in g["cblocks"]:
            s.fill(x, y, w, h, ink["bg"])
            s.frame(x + 1, y + 1, w - 2, h - 2, ink["edge"])
        pad = 4 if kl == "lo" else 6
        (x1, y1, w1, h1), (x2, y2, w2, h2) = g["cblocks"]
        boxes = []
        b1 = Box(s, adp, x1 + pad, y1 + pad, w1 - 2 * pad, h1 - 2 * pad, font, ink["bg"])
        b2 = Box(s, adp, x2 + pad, y2 + pad, w2 - 2 * pad, h2 - 2 * pad, font, ink["bg"])
        if e["type"] == "comm":
            spill([b1, b2], [("h", e["fields"]["from"].split(",")[0] + ":", ink["head"]),
                             ("p", e["para"], ink["value"])], ink)
        else:
            # in a fight the facts alone: the paragraph waits for B
            lw = 4 if kl == "lo" else 8
            fl = dict(fields_of(e))
            order = COMPACT[e["type"]][:6 if kl == "lo" else 8]
            spill([b1, b2], [("h", e["name"], ink["head"])] +
                  [("f", SHORT[l] if kl == "lo" else l, fl[l], lw) for l in order if l in fl], ink)
        for b in (b1, b2):
            b.draw(chars)
            boxes.append(b)
        msg(s, adp, MSGLINE[screen])
        if screen == "comm":
            px, py = F.ADP[FACE_ADP[adp]]["at"][1]
            if adp == "herc":
                py += 2
            s.paste(portrait(adp, "KRAG", talk), px, py)
        info["boxes"] = boxes
        info["region"] = g["cblocks"]
        return s, info
    # ---- B: the viewfinder ----
    vx, vy, vw, vh = g["view"]
    s.fill(vx, vy, vw, vh, ink["bg"])
    m = 4 if kl == "lo" else 6
    hh = draw_title(s, adp, vx, vy, vw, font, title_of(e), "%d/%d" % (1, 1))
    cy = vy + hh + 3
    inner_h = vy + vh - cy - 2
    boxes = []
    if screen == "comm":
        pw, ph = g["portrait"]
        px, py = vx + m, cy
        s.frame(px - 1, py - 1, pw + 2, ph + 2, ink["edge"])
        s.paste(portrait(adp, "KRAG", talk, 2), px, py)
        info["portrait"] = (pw, ph)
        # the name plate under the portrait
        nb = Box(s, adp, px - 1, py + ph + 3, pw + 2 + font.adv, font.pitch * 2, font, ink["bg"])
        nb.line([("KRAG"[:nb.cols], ink["head"])])
        nb.line([("REAVER"[:nb.cols], ink["label"])])
        tx = px + pw + m + 2
        b = Box(s, adp, tx, cy, vx + vw - m - tx, inner_h, font, ink["bg"])
        b.para(e["para"], ink["value"])
        boxes = [nb, b]
    else:
        sw, sh = g["sub"]
        sx, sy = vx + m, cy
        s.frame(sx - 1, sy - 1, sw + 2, sh + 2, ink["edge"])
        if screen == "planet":
            img, st = planet_disc(adp, sw, sh, "red", 4, 60 + 20 * math.sin(t * 2 * math.pi / n))
        else:
            mdl = SCREEN_MODEL[screen]
            z = (zooms or {}).get((adp, mdl)) or fit_zoom(adp, sw, sh, mdl)
            img, st = render_object(adp, sw, sh, mdl, t, n, z)
        s.paste(img, sx, sy)
        info["obj"] = st
        tx = sx + sw + m + 2
        lw = max(len(l) for l, _ in fields_of(e)) + 1
        b1 = Box(s, adp, tx, sy, vx + vw - m - tx, sh, font, ink["bg"])
        dy = sy + sh + 4
        b2 = Box(s, adp, sx, dy, vw - 2 * m, vy + vh - 2 - dy, font, ink["bg"])
        boxes = [b1, b2]
        spill(boxes, [("f", l, v, lw) for l, v in fields_of(e)] + [("n",), ("p", e["para"], ink["value"])], ink)
    for b in boxes:
        b.draw(chars)
    msg(s, adp, MSGLINE_B)
    info["boxes"] = boxes
    info["region"] = g["view"]
    return s, info


# =====================================================================
# COST: estimates from the measured unit costs (cycles of a 4.77 MHz 8088)
# =====================================================================
COST = dict(
    # an 8x8 opaque cell straight onto the card: CGA from REGULUS-SPEC 13.3
    # (the 20-cell message ~25,000 with the ~4,400 pass around it); mode 0Dh
    # a plane at a time (13.3: VP's HUD 11.4k against VID's 7.4k) ~2x;
    # Hercules 8 bytes a cell against CGA's 16 (an estimate)
    glyph8={"cga": 1030, "vga": 2000, "herc": 650},
    # the small font: a glyph ORed into a RAM line buffer (5-8 rows of a
    # shifted pattern, ~45 cycles a row) and the line copied to the card
    glyphs={"cga": 300, "vga": 300, "herc": 380},
    copy_byte={"cga": 13, "vga": 30, "herc": 13},    # RAM -> card; planar: up to 4 plane writes
    fill_byte={"cga": 9, "vga": 9, "herc": 9},       # REP STOSW to the card; planar: set/reset, 4 planes at once
    row_over=40,                                     # a row's set-up in a fill or a copy
    # R3D (REGULUS-SPEC 8.3 D6 and 6.4): a drawn row, a middle byte, a
    # polygon, an object's set-up; the transform of one object (6.4's
    # transform stage is ~31k for the scene: the ship and the backdrop)
    row={"cga": 472, "vga": 476, "herc": 450}, mid={"cga": 28, "vga": 41, "herc": 20},
    poly=5000, obj=18800, xform=20000,
    erase_byte={"cga": 7, "vga": 9, "herc": 9},      # COMPOSE in RAM; the card on a flip
    present_byte={"cga": 13, "vga": 0, "herc": 0},   # CGA copies COMPOSE's box; a flip copies nothing
    # a frame's fixed part with no scene (6.4/6.5): the spine and the keys
    # 13k, sound 2k, the HUD's idle pass 1k; two ticks 16k when not paused
    spine=13000, snd=2000, hud_idle=1000, ticks=16000,
    # the console art put back (13.2's stream: LIT/FILL/UP, ~10 a byte)
    art_byte=10,
    # every instrument redrawn once (13.3: 5-12k each, 6 or 7 of them)
    instr_all=60000,
    budget={"cga": 318182, "vga": 318182, "herc": 397727},
)
PAGES = {"cga": 1, "vga": 2, "herc": 2}       # VP and a lone Hercules flip (8.3, 8.4)
BPP = {"cga": 2, "vga": 1, "herc": 1}         # card bytes a pixel row: planar counts one plane's bytes


def bytes_of(adp, w):
    ppb = {"cga": 4, "vga": 8, "herc": 8}[adp]
    return -(-w // ppb)


def fill_cost(adp, w, h):
    return h * (bytes_of(adp, w) * COST["fill_byte"][adp] + COST["row_over"])


def text_cost(adp, fsize, box):
    """The whole box written once. 8x8: a cell with a glyph is a glyph's
    cost, a blank cell (a short line's tail, a space) a fill; the small
    font: every line composed in a RAM buffer and copied whole."""
    if fsize == "big":
        glyphs = box.used
        blank = box.capacity - glyphs
        cb = bytes_of(adp, 8) * 8
        return glyphs * COST["glyph8"][adp] + blank * cb * COST["fill_byte"][adp] + \
            box.lines * COST["row_over"] * 8
    lb = bytes_of(adp, box.cols * box.font.adv)
    per_line = box.font.pitch * (lb * (COST["copy_byte"][adp] + 4) + COST["row_over"])   # clear + copy
    return box.used * COST["glyphs"][adp] + box.lines * per_line


def object_cost(adp, st, box_bytes):
    c = COST["obj"] + COST["xform"] + COST["poly"] * st["polys"] + COST["row"][adp] * st["spans"] \
        + COST["mid"][adp] * st["mid"]
    c += box_bytes * COST["erase_byte"][adp] + box_bytes * COST["present_byte"][adp]
    return c


def rest_fill(adp, regions, boxes, other=0):
    """The region's bytes no text box (and no sub-window: `other` bytes)
    covers, filled once."""
    tot = sum(h * bytes_of(adp, w) for _, _, w, h in regions)
    bx = sum(b.h * bytes_of(adp, b.w) for b in boxes)
    rows = sum(h for _, _, _, h in regions)
    return max(0, tot - bx - other) * COST["fill_byte"][adp] + rows * COST["row_over"]


def costs(adp, cand, fsize, screen, info, objstats=None):
    """-> dict of open / frame / close estimates (cycles)."""
    kl = klass(adp)
    g = GEO[kl]
    pages = PAGES[adp]
    c = {}
    text = sum(text_cost(adp, fsize, b) for b in info["boxes"])
    form = cand if cand != "C" else ("B" if screen in ("station", "planet") else "Cc")
    if form in ("A", "Cc"):
        regions = [g["console"]] if form == "A" else list(g["cblocks"])
        area = sum(fill_cost(adp, w, h) for _, _, w, h in regions)
        # the fill is only what the text does not cover: estimate as the
        # region's bytes less the boxes' (drawn opaque) - kept simple: half
        c["open"] = pages * (text + rest_fill(adp, regions, info["boxes"]))
        # in flight the 3D frame goes on; VID's HUD skips the console (DBG's
        # rule, REGULUS-SPEC 13.3), the portrait's mouth flips 2-4 times a second
        c["frame"] = 0 if screen != "comm" else 1500 * pages
        art = sum(h * bytes_of(adp, w) for _, _, w, h in regions) * (4 if adp == "vga" else 1)
        c["close"] = pages * art * COST["art_byte"] + COST["instr_all"]
        c["frame_total"] = None
    else:
        vx, vy, vw, vh = g["view"]
        bg = fill_cost(adp, vw, vh)
        obj_box = 0
        if screen != "comm":
            sw, sh = g["sub"]
            obj_box = sh * bytes_of(adp, sw)
        c["open"] = pages * (text + rest_fill(adp, [g["view"]], info["boxes"], obj_box))
        fixed = COST["spine"] + COST["snd"] + COST["hud_idle"]
        if objstats:
            o = object_cost(adp, objstats, obj_box)
        else:
            o = 0
        if screen == "comm":
            o = 1500                # a mouth or eyes overlay copy (2x boxes)
        if screen == "planet":
            # drawn once at the open (two spans a row); a frame adds nothing
            # unless the terminator sweeps (the GIF), which redraws the disc
            c["sweep"] = o
            text += o
            o = 0
        c["frame"] = o
        c["frame_total"] = fixed + o
        # closing: the view cleared on every page and R3D's histories reset;
        # the next frame draws the whole scene, as after a mode set
        c["close"] = pages * vh * (bytes_of(adp, vw) * COST["fill_byte"][adp] + COST["row_over"])
    return c


# =====================================================================
# Output
# =====================================================================
LOZOOM = (2, 2.4)          # 320x200 -> 640x480 (4:3)
HZOOM = (1, 540 / 348)     # 720x348 -> 720x540


def to_image(surf, adp, zx=1, zy=1.0):
    from PIL import Image
    im = Image.new("RGB", (surf.w, surf.h))
    im.putdata([px for row in surf.rgb(adp) for px in row])
    if (zx, zy) != (1, 1.0):
        im = im.resize((int(surf.w * zx), int(round(surf.h * zy))), Image.NEAREST)
    return im


def aspect(adp):
    return HZOOM if adp == "herc" else LOZOOM


def zoomed(adp):
    return (2, 2 * 540 / 348) if adp == "herc" else (3, 3.6)


CANDS = [("A", "big"), ("A", "small"), ("B", "big"), ("B", "small"), ("C", None)]
C_FONT = {"herc": "big", "cga": "small", "vga": "small"}


def label_img(im, text):
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    d.text((6, 4), text, fill=(255, 230, 120))


def zooms_for():
    z = {}
    for adp in ADPS:
        sw, sh = GEO[klass(adp)]["sub"]
        for mdl in ("station", "gunship"):
            z[(adp, mdl)] = fit_zoom(adp, sw, sh, mdl)
    return z


def run_all(out, shots):
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    zooms = zooms_for()
    for adp in ADPS:
        base = load_base(adp, shots[adp])
        d = os.path.join(out, adp)
        os.makedirs(d, exist_ok=True)
        ax, ay = aspect(adp)
        cw, ch = int(base.w * ax), int(round(base.h * ay))
        gap, top = 10, 22
        sheet = Image.new("RGB", (len(CANDS) * (cw + gap) + gap, len(SCREENS) * (ch + gap + top) + gap),
                          (36, 36, 44))
        for ri, scr in enumerate(SCREENS):
            for ci, (cand, fs) in enumerate(CANDS):
                fsz = fs or C_FONT[adp]
                s, info = compose(adp, base, cand, fsz, scr, zooms=zooms)
                tag = "%s-%s-%s" % (cand, fsz, scr)
                to_image(s, adp).save(os.path.join(d, tag + "-1x.png"))
                zx, zy = zoomed(adp)
                to_image(s, adp, zx, zy).save(os.path.join(d, tag + "-zoom.png"))
                cell = to_image(s, adp, ax, ay)
                x0, y0 = gap + ci * (cw + gap), gap + ri * (ch + gap + top)
                sheet.paste(cell, (x0, y0 + top))
                from PIL import ImageDraw
                dr = ImageDraw.Draw(sheet)
                nm = {"A": "A console", "B": "B viewfinder", "C": "C hybrid"}[cand]
                cap = sum(b.capacity for b in info["boxes"])
                dr.text((x0 + 2, y0 + 5), "%s  %s font  %s  (%d cells)" % (nm, fsz, scr, cap),
                        fill=(255, 230, 120))
        p = os.path.join(out, "sheet-%s.png" % adp)
        sheet.save(p)
        print("wrote", p)
        # animations: the rotating station and ship (B), the talking portrait
        # (B and A, with the teletype), and 4-pose strips
        n = 16
        for scr in ("station", "ship", "planet"):
            frames = []
            for k in range(n):
                s, _ = compose(adp, base, "B", C_FONT[adp], scr, t=k, n=n, zooms=zooms)
                frames.append(to_image(s, adp, ax, ay))
            frames[0].save(os.path.join(out, "anim-%s-B-%s.gif" % (adp, scr)), save_all=True,
                           append_images=frames[1:], duration=140, loop=0)
            # a strip of four poses a quarter-turn apart, the sub-window alone
            g = GEO[klass(adp)]
            vx, vy, vw, vh = g["view"]
            sw, sh = g["sub"]
            m = 4 if klass(adp) == "lo" else 6
            fnt = FONTS[klass(adp)][C_FONT[adp]]
            sy = vy + fnt.gh + 2 + 3
            sx = vx + m
            zx, zy = zoomed(adp)
            tiles = []
            for k in (0, 4, 8, 12):
                tiles.append(frames[k].resize((cw, ch)).crop(
                    (int(sx * ax), int(sy * ay), int((sx + sw) * ax), int((sy + sh) * ay))))
            tiles = [t.resize((t.size[0] * 2, t.size[1] * 2), Image.NEAREST) for t in tiles]
            tw, th = tiles[0].size
            strip = Image.new("RGB", (4 * (tw + 8) + 8, th + 16), (36, 36, 44))
            for i, t in enumerate(tiles):
                strip.paste(t, (8 + i * (tw + 8), 8))
            strip.save(os.path.join(out, "strip-%s-%s.png" % (adp, scr)))
        for cand in ("B", "A"):
            frames = []
            e = TEXT["KRAG_HAIL"]
            total = len(e["para"].replace(" ", ""))
            k = 0
            chars = 0
            while chars < total + 24:
                s, _ = compose(adp, base, cand, C_FONT[adp], "comm", t=k, chars=chars, zooms=zooms)
                frames.append(to_image(s, adp, ax, ay))
                chars += 6          # 3 characters a frame at ~15 fps, shown every 2nd frame
                k += 1
            frames[0].save(os.path.join(out, "anim-%s-%s-comm.gif" % (adp, cand)), save_all=True,
                           append_images=frames[1:], duration=133, loop=0)
        print("wrote animations for", adp)


# =====================================================================
# The report
# =====================================================================
def report(shots):
    zooms = zooms_for()
    print("CAPACITY: characters a line x lines, per box; total cells (the screen's own text used)")
    print("%-5s %-2s %-5s %-8s  %-34s %6s %6s %5s" % ("adp", "c", "font", "screen", "boxes", "cells", "used", "over"))
    rows = []
    bases = {adp: load_base(adp, shots[adp]) if shots.get(adp) and os.path.exists(shots[adp])
             else Surf(*(720, 348) if adp == "herc" else (320, 200)) for adp in ADPS}
    for adp in ADPS:
        for cand, fs in CANDS:
            fsz = fs or C_FONT[adp]
            for scr in SCREENS:
                s, info = compose(adp, bases[adp], cand, fsz, scr, zooms=zooms)
                bx = " + ".join("%dx%d" % (b.cols, b.lines) for b in info["boxes"])
                cap = sum(b.capacity for b in info["boxes"])
                used = sum(b.used for b in info["boxes"])
                over = sum(b.overflow for b in info["boxes"])
                st = info["obj"]
                if st is not None and scr in ("station", "ship"):
                    # the mean over a turn of 16 poses
                    sw, sh = GEO[klass(adp)]["sub"]
                    acc = dict(polys=0, spans=0, mid=0)
                    worst = 0
                    for k in range(16):
                        _, s2 = render_object(adp, sw, sh, SCREEN_MODEL[scr], k, 16,
                                              zooms[(adp, SCREEN_MODEL[scr])])
                        for q in acc:
                            acc[q] += s2[q]
                        worst = max(worst, object_cost(adp, s2, sh * bytes_of(adp, sw)))
                    st = {q: v / 16 for q, v in acc.items()}
                    st["worst"] = worst
                c = costs(adp, cand, fsz, scr, info, st)
                rows.append((adp, cand, fsz, scr, bx, cap, used, over, c, st))
                print("%-5s %-2s %-5s %-8s  %-34s %6d %6d %5d" % (adp, cand, fsz, scr, bx, cap, used, over))
    print()
    print("COST ESTIMATES (thousands of cycles): open = drawn once (every page);")
    print("frame = what the panel adds to a frame (A: on top of the running 3D frame;")
    print("B: the whole frame's variable part, no scene); close = putting back what was covered")
    print("%-5s %-2s %-5s %-8s %8s %8s %8s %10s" % ("adp", "c", "font", "screen", "open", "frame", "close", "B frame"))
    for adp, cand, fsz, scr, bx, cap, used, over, c, st in rows:
        ft = c.get("frame_total")
        print("%-5s %-2s %-5s %-8s %8.1f %8.1f %8.1f %10s" % (adp, cand, fsz, scr, c["open"] / 1000,
              c["frame"] / 1000, c["close"] / 1000, "-" if ft is None else "%.1f" % (ft / 1000)))
    print()
    print("THE ROTATING OBJECT in B's sub-window (R3D at the size ceiling, a turn of 16 poses):")
    for adp in ADPS:
        sw, sh = GEO[klass(adp)]["sub"]
        for mdl in ("station", "gunship"):
            acc = dict(polys=0, spans=0, mid=0)
            cs = []
            for k in range(16):
                _, s2 = render_object(adp, sw, sh, mdl, k, 16, zooms[(adp, mdl)])
                for q in acc:
                    acc[q] += s2[q]
                cs.append(object_cost(adp, s2, sh * bytes_of(adp, sw)))
            fixed = COST["spine"] + COST["snd"] + COST["hud_idle"]
            mean = sum(cs) / 16
            print("  %-5s %-8s %3dx%-3d zoom %.2f: %4.1f polygons, %5.1f rows, %5.1f middle bytes;"
                  " %5.1fk mean, %5.1fk worst; a frame %5.1fk = %4.1f fps paused (%4.1f with ticks); budget %dk"
                  % (adp, mdl, sw, sh, zooms[(adp, mdl)], acc["polys"] / 16, acc["spans"] / 16,
                     acc["mid"] / 16, mean / 1000, max(cs) / 1000, (fixed + mean) / 1000,
                     4772727 / (fixed + mean), 4772727 / (fixed + mean + COST["ticks"]),
                     COST["budget"][adp] // 1000))
        img, st = planet_disc(adp, sw, sh, "red", 4, 60)
        pc = 2 * COST["poly"] + COST["row"][adp] * st["spans"] + COST["obj"]
        print("  %-5s planet   %3dx%-3d: %d spans (two a row): ~%.1fk once - static, drawn at the open"
              % (adp, sw, sh, st["spans"], pc / 1000))
    print()
    print("DISK AND MEMORY (the text as stored: key bytes, zero-terminated values and paragraph):")
    by = {"scan": [], "ship": [], "comm": []}
    for e in TEXT.values():
        by[e["type"]].append(entry_bytes(e))
    for k, v in by.items():
        print("  %-5s %d entries, %d-%d bytes, mean %.0f" % (k, len(v), min(v), max(v), sum(v) / len(v)))
    est = 16 * sum(by["scan"]) / len(by["scan"]) + 8 * sum(by["ship"]) / len(by["ship"]) \
        + 30 * sum(by["comm"]) / len(by["comm"])
    print("  16 POI descriptions + 8 ship classes + 30 long comms: ~%.0f bytes raw (%.1f KB)" % (est, est / 1024))
    return rows


def selfcheck():
    for kl, fs in FONTS.items():
        for k, f in fs.items():
            for o in list(range(48, 58)) + list(range(65, 91)) + [ord(c) for c in " .,:-/'!?"]:
                if o != 32:
                    assert o in f.g, (kl, k, chr(o))
            if k == "small":
                for o, rows in f.g.items():
                    assert len(rows) <= f.gh, (kl, chr(o))
    t = load_text()
    for e in t.values():
        if e["type"] == "comm" and "pilot" in e["fields"]:     # (a station's hail
            assert e["fields"]["pilot"] in PILOTS, e["name"]    # has none: N6)
    for name in SCREEN_ENTRY.values():
        assert name in t, name
    print("rrscanproto: %d fonts, %d text entries (%d bytes), %d screens x %d candidates x 3 adapters"
          % (sum(len(v) for v in FONTS.values()), len(t), sum(entry_bytes(e) for e in t.values()),
             len(SCREENS), len(CANDS)))


TEXT = load_text()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out", metavar="DIR")
    ap.add_argument("--shot", action="append", default=[], metavar="ADP=PNG")
    a = ap.parse_args()
    shots = dict(SHOTS)
    shots.update(dict(s.split("=", 1) for s in a.shot))
    if a.selfcheck:
        selfcheck()
    if a.report:
        report(shots)
    if a.out:
        run_all(a.out, shots)
    if not (a.selfcheck or a.report or a.out):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
