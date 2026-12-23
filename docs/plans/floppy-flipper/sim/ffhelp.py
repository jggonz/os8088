#!/usr/bin/env python3
"""Event Horizon's HELP SCREENS: the pages as data, the bytes the engine gets, the mock-ups.

    python3 docs/plans/floppy-flipper/sim/ffhelp.py             # write sim/help.json
    python3 docs/plans/floppy-flipper/sim/ffhelp.py --render    # ... and art/help/help-<card>.png, every page on all three cards
    python3 docs/plans/floppy-flipper/sim/ffhelp.py --render --pages DIR   # ... and each page on its own in DIR
    python3 docs/plans/floppy-flipper/sim/ffhelp.py --ascii     # the pages as 40 x 24 characters, to lay one out
    python3 docs/plans/floppy-flipper/sim/ffhelp.py --check     # exit 1 if help.json would change

sim/HELP.md is the format, byte for byte, written for the engine. This file is
the table's part: what each page says and which piece of the table it shows.
A page is made of a few items on a grid of 40 x 24 character cells:

    PICT   a rectangle of the table, copied as it is, at a cell
    TEXT   words at a cell, in the OS's 8 x 8 font
    BOX    an outline round something in the picture
    TAG    one character on a filled cell, over the picture (a number, an arrow)

NOTHING HERE IS A PIXEL POSITION TYPED IN. A picture is a window of so many
cells centred on NAMED features, and a box or a tag is put on a named feature:
names are prop ids in art/props/props.json, lamp groups, or keys of the layout
(ehlayout.py), resolved by `Features`. Move the art, run this again, and the
pictures and marks follow.

`decode` reads the bytes back with no help from the structures they were made
from, and the mock-ups are drawn from what it reads: so what the pictures show
is what the BYTES say. The page's viewer (ffhelp.js) is a third reader.
"""
import base64
import hashlib
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(PLAN)))       # the repository
PROPS = os.path.join(PLAN, "art", "props", "props.json")
OUT = os.path.join(HERE, "help.json")
SHEETS = os.path.join(PLAN, "art", "help")
sys.path.insert(0, HERE)
sys.path.insert(0, PLAN)

COLS, ROWS = 40, 24                  # the grid, on every card
W, H = 320, 600                      # the table, world pixels and lines
GROUND, TEXT, ACCENT, MARK = 0, 1, 2, 3          # the four colour roles
CHIP = 4                                         # in text: ground on the mark's colour, as a TAG is drawn
# the VGA's four colours (DAC 240-243, spare in every table's palette: FLIPPER-SPEC 4), 8-bit here
VGA_RGB = [(0, 0, 0), (208, 216, 232), (255, 200, 80), (80, 255, 120)]
I_PICT, I_BOX, I_TAG, I_TEXT = 1, 2, 3, 4
GLYPH0 = 0x80                        # the first text code of the table's own glyphs
LEFT, RIGHT, UP, DOWN = "\x80", "\x81", "\x82", "\x83"
FOOT_COLS = 34                       # the foot line's words; the page number has columns 35-39

CARDS = {
    # cell w, h; screen w, h; first line of the grid; pixels a world pixel; mark thickness x, y
    "vga": dict(cw=8, ch=8, sw=320, sh=200, y0=4, sx=1, name="VGA 320x200, 256 colours"),
    "cga": dict(cw=8, ch=8, sw=320, sh=192, y0=0, sx=1, name="CGA 320x192 of 200, 4 colours"),
    "herc": dict(cw=16, ch=13, sw=640, sh=312, y0=0, sx=2, name="Hercules 640x312, 1 bit"),
}


def hline(y):
    """The Hercules line of world line y: y * 936 / 600, rounded down."""
    return y * 39 // 25


# ------------------------------------------------------------- the features --
class Features:
    """A named piece of the table -> its box in world pixels and lines (x0, y0, x1, y1)."""

    def __init__(self):
        import ehlayout
        with open(PROPS) as f:
            self.props = json.load(f)["props"]
        with open(os.path.join(HERE, "eh.table.json")) as f:
            self.table = json.load(f)
        self.L = ehlayout.LAYOUTS["glass"]
        self.asp = ehlayout.ASPECT
        self.by = {p["id"]: p for p in self.props}
        self.lamps = [p for p in self.props if p["vga"] == "palette"]
        self.lamp_n = {p["id"]: i for i, p in enumerate(self.lamps)}

    def disc(self, c, r):
        return (c[0] - r, c[1] - r / self.asp, c[0] + r, c[1] + r / self.asp)

    def seg(self, a, b, pad):
        return (min(a[0], b[0]) - pad, min(a[1], b[1]) - pad, max(a[0], b[0]) + pad, max(a[1], b[1]) + pad)

    def one(self, name):
        L = self.L
        if name in self.by:
            p = self.by[name]
            return (p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"])
        if name.startswith("group:") or name in ("standups_upper", "standups_lower"):
            return self.box(*self.ids(name))
        if name == "hole":
            return self.disc(L["hole"], L["hole_r"] + 3)
        if name == "disk":
            return self.disc(L["hole"], L["disk_r"])
        if name == "well":
            return self.disc(L["hole"], L["well_r"])
        if name in ("wormhole_a", "wormhole_b"):
            return self.disc(L["wormholes"][name[-1].upper()], L["wormhole_r"] + 7)
        if name == "bumpers":
            return self.box("bumper0", "bumper1", "bumper2")
        if name == "ramp_mouth":                               # the first leg of the ramp's line, as wide as the ramp
            return self.seg(L["ramp"][0], L["ramp"][1], L["ramp_w"])
        if name == "ramp_mouth_foot":                          # where a ball goes in: the sill, from post to post
            (ax, ay), (bx, by), m = L["ramp"][0], L["ramp"][1], L.get("ramp_mouth", (0, 0))
            ux, uy = bx - ax, (by - ay) * self.asp             # (the first leg, in true units: the sill lies square to it)
            n = math.hypot(ux, uy)
            px, py = -uy / n, ux / n / self.asp                # one true unit toward the right-hand post, in pixels and lines
            if not (m[0] or m[1]):                             # (no funnel: the mouth is as wide as the ramp)
                return (ax - L["ramp_w"], ay - 6, ax + L["ramp_w"], ay + 10)
            return self.seg((ax - px * (m[0] + 8.8), ay - py * (m[0] + 8.8)), (ax + px * (m[1] + 8.8), ay + py * (m[1] + 8.8)), 3)
        if name == "ramp_return":                              # the wire's last leg, into the left inlane
            return self.seg(L["ramp"][-2], L["ramp"][-1], 5)
        if name in ("flipper_l", "flipper_r"):
            a, b = L["flippers"][0 if name[-1] == "l" else 1]
            return self.seg(a, b, 6)
        if name == "flipper_u":
            return self.seg(L["upper_flipper"][0], L["upper_flipper"][1], 6)
        if name in ("display_upper", "display_lower"):
            d = sorted(L["displays"].values(), key=lambda r: r[1])
            return d[0 if name.endswith("upper") else 1]
        if name in ("orbit_l", "orbit_r"):
            return L["orbits"][0 if name[-1] == "l" else 1]
        if name in ("orbit_mouth_l", "orbit_mouth_r"):         # the foot of an orbit lane, where a shot goes in
            o = L["orbits"][0 if name[-1] == "l" else 1]
            return (o[0], o[3] - 4, o[2], o[3] + 22)
        if name == "plunger_lane":
            return L["plunger"]
        if name == "moon":
            m = self.table["moon"]["pos"][3]                   # where a new game finds it (ffsim reset)
            return self.disc((m[0] / 256.0, m[1] / 256.0 / self.asp), L["moon_r"] + 1)
        if name == "arch":
            return (L["playfield"][0], L["playfield"][1], L["playfield"][2], L["top_lanes"][0][1] + 12)
        raise KeyError("no feature named %r" % name)

    def ids(self, name):
        """The prop ids a name stands for: a group's lamps, the upper or lower stand-ups, or itself."""
        if name.startswith("group:"):
            return [p["id"] for p in self.lamps if p.get("group") == name[6:]]
        if name in ("standups_upper", "standups_lower"):
            s = sorted([p for p in self.props if p["kind"] == "standup"], key=lambda p: p["y"])
            return [p["id"] for p in (s[:2] if name.endswith("upper") else s[2:])]
        return [name]

    def box(self, *names):
        bs = [self.one(n) for n in names]
        return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


# ------------------------------------------------------------- pages --
def problem(msg):
    """A page that would be drawn wrong stops the build - or, laying one out (--draft), is said."""
    if "--draft" not in sys.argv:
        raise AssertionError(msg)
    sys.stderr.write(msg + "\n")


class Pict:
    def __init__(self, col, row, wc, hr, sx, sy):
        self.col, self.row, self.wc, self.hr, self.sx, self.sy = col, row, wc, hr, sx, sy
        self.x1, self.y1 = sx + wc * 8, sy + hr * 8


class Page:
    def __init__(self, F, title):
        self.F, self.title = F, title
        self.items, self.lit, self.cells = [], [], {}
        self.pict_ = None
        self._text(0, 0, "\x02" + title, "title")

    # a window of wc x hr cells centred on some features (or, with x=0 and wc=40, the table's
    # whole width); `up` moves it that many lines up from centred
    def pict(self, col, row, wc, hr, around, up=0, right=0):
        b = self.F.box(*around)
        sx = int(round(((b[0] + b[2]) / 2.0 - wc * 4 + right) / 8.0)) * 8
        sy = int(round(((b[1] + b[3]) / 2.0 - hr * 4 - up) / 2.0)) * 2
        sx = max(0, min(W - wc * 8, sx))
        sy = max(0, min(H - hr * 8, sy))
        for c in range(col, col + wc):
            for r in range(row, row + hr):
                self._claim(c, r, "a picture")
        assert col >= 0 and col + wc <= COLS and row >= 1 and row + hr <= ROWS - 1, (self.title, col, row, wc, hr)
        p = Pict(col, row, wc, hr, sx, sy)
        miss = [n for n in around if not self._inside(p, self.F.one(n), 2)]
        if miss:
            problem("%s: the picture at %d,%d does not hold %s" % (self.title, sx, sy, miss))
        self.items.append((I_PICT, col, row, sx, sy, wc, hr * 8))
        self.pict_ = p
        return p

    @staticmethod
    def _inside(p, b, pad):
        return b[0] >= p.sx - pad and b[1] >= p.sy - pad and b[2] <= p.x1 + pad and b[3] <= p.y1 + pad

    def light(self, *names):
        """Lamps lit in this page's pictures (ids or `group:` names)."""
        for n in names:
            for i in self.F.ids(n):
                if self.F.lamp_n[i] not in self.lit:
                    self.lit.append(self.F.lamp_n[i])

    def box(self, *names, **kw):
        """An outline round the named features, `pad` pixels clear of them, in the last picture."""
        pad, p = kw.get("pad", 3), self.pict_
        b = self.F.box(*names)
        x0 = max(p.sx, int(math.floor((b[0] - pad) / 4.0)) * 4)
        x1 = min(p.x1, int(math.ceil((b[2] + pad) / 4.0)) * 4)
        y0 = max(p.sy, int(math.floor(b[1] - pad)))
        y1 = min(p.y1, int(math.ceil(b[3] + pad)))
        assert x1 - x0 >= 8 and y1 - y0 >= 6, (self.title, names)
        self.items.append((I_BOX, x0, y0, x1, y1))
        return (x0, y0, x1, y1)

    def tag(self, ch, name, side="r", dx=0, dy=0):
        """A character on a filled cell beside the named feature: side l, r, t (above), b (below),
        c (on it); dx in cells, dy in lines nudge it. It stays inside the picture."""
        p, b = self.pict_, self.F.box(name)
        cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        if side == "l":
            x, y = math.floor((b[0] - 10) / 8.0) * 8, cy - 4
        elif side == "r":
            x, y = math.ceil((b[2] + 2) / 8.0) * 8, cy - 4
        elif side == "t":
            x, y = round((cx - 4) / 8.0) * 8, b[1] - 10
        elif side == "b":
            x, y = round((cx - 4) / 8.0) * 8, b[3] + 2
        else:
            x, y = round((cx - 4) / 8.0) * 8, cy - 4
        x, y = int(x) + dx * 8, int(round(y)) + dy
        x = max(p.sx, min(p.x1 - 8, x))
        y = max(p.sy, min(p.y1 - 8, y))
        for it in self.items:
            if it[0] == I_TAG and abs(it[1] - x) < 16 and abs(it[2] - y) < 8:
                problem("%s: tag %r lies on or against another" % (self.title, ch))
        self.items.append((I_TAG, x, y, ch))

    def _claim(self, c, r, what):
        if not (0 <= c < COLS and 0 <= r < ROWS):
            return problem("%s: %s runs off the grid at %d,%d" % (self.title, what, c, r))
        if (c, r) in self.cells:
            return problem("%s: %s at column %d, row %d lies on %s" % (self.title, what, c, r, self.cells[(c, r)]))
        self.cells[(c, r)] = what

    def _text(self, col, row, s, what="text"):
        c, r = col, row
        for ch in s:
            if ch == "\n":
                c, r = col, r + 1
            elif ord(ch) >= 32:
                assert ord(ch) < 127 or GLYPH0 <= ord(ch) < GLYPH0 + len(GLYPHS), repr(ch)
                if ch != " ":
                    self._claim(c, r, what)
                c += 1
        self.items.append((I_TEXT, col, row, s))

    def text(self, col, row, width, s):
        """Words wrapped to `width` columns from (col, row). {braces} are the accent colour; <angles>
        are a CHIP, drawn as a tag on the picture is (a tag's number, where the words speak of it);
        a blank line in `s` is a blank row. Answers the row after."""
        lines = []
        for para in re.split(r"\n[ \t]*\n", s.strip()):       # a blank line parts two paragraphs, and is a blank row
            lines += ([""] if lines else []) + wrap(" ".join(para.split()), width)
        if row + len(lines) > ROWS - 1 and "--draft" in sys.argv:      # (laying a page out: say it, and cut)
            sys.stderr.write("%s: text runs past row 22 (%d rows from %d)\n" % (self.title, len(lines), row))
            lines = lines[:ROWS - 1 - row]
        assert row >= 1 and row + len(lines) <= ROWS - 1, "%s: text runs past row 22 (%d rows from %d)" % (self.title, len(lines), row)
        self._text(col, row, markup("\n".join(lines)))
        return row + len(lines)


def visible(s):
    return len(s.replace("{", "").replace("}", "").replace("<", "").replace(">", ""))


def wrap(s, width):
    out, line = [], ""
    for word in s.split(" "):
        t = (line + " " + word) if line else word
        if visible(t) <= width:
            line = t
        else:
            assert line and visible(word) <= width, (word, width)
            out.append(line)
            line = word
    return out + [line]


def markup(s):
    """{accent} and <chip> as the colour bytes; text is role 1 between them."""
    return (s.replace("{", chr(ACCENT)).replace("}", chr(TEXT)).replace("<", chr(CHIP)).replace(">", chr(TEXT)))


# ------------------------------------------------------------- the font --
def cp437(code):
    """A glyph of code page 437's own half, as tools/cp437font.py draws it for apps/os88cp437.inc."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import cp437font
    g = list(cp437font.glyph(code))
    return g if isinstance(g[0], int) else list(cp437font.rows_to_bytes(g))


def _glyphs():
    try:
        return [cp437(c) for c in (0x1B, 0x1A, 0x18, 0x19)]    # left, right, up, down arrows
    except Exception as e:                                     # the tree's tool moved: say so, and draw plain ones
        sys.stderr.write("ffhelp: tools/cp437font.py did not give the arrows (%s); using built-in shapes\n" % e)
        return [[0x00, 0x30, 0x60, 0xFE, 0x60, 0x30, 0x00, 0x00], [0x00, 0x18, 0x0C, 0xFE, 0x0C, 0x18, 0x00, 0x00],
                [0x18, 0x3C, 0x7E, 0x18, 0x18, 0x18, 0x18, 0x00], [0x18, 0x18, 0x18, 0x18, 0x7E, 0x3C, 0x18, 0x00]]


GLYPHS = _glyphs()


def f8(path):
    """A fonts/*.f8 face -> {code: [8 rows]}."""
    out, code, rows = {}, None, []
    with open(path) as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("char "):
                code, rows = int(line.split()[1]), []
            elif code is not None and len(line) == 8 and set(line) <= set(".#"):
                rows.append(sum(0x80 >> i for i in range(8) if line[i] == "#"))
                if len(rows) == 8:
                    out[code] = rows
                    code = None
    assert sorted(out) == list(range(32, 127)), path
    return out


def tallx():
    """The repository's own 8 x 8 face (fonts/tallx.f8): what the page's viewer draws with."""
    return f8(os.path.join(ROOT, "fonts", "tallx.f8"))


def rom_font():
    """THE OS'S FONT IS THE MACHINE'S ROM SET (kernel/font.inc: glyphs 32-126 of the 8 x 8 table
    at F000:FA6E, or the display adapter's own). No ROM is in the tree, so the mock-ups read the
    set out of a GLaBIOS image where MartyPC's build fetched one ($FF_ROM8X8, or build/martypc
    of this checkout or of the main one); without one they fall back to tallx and say so."""
    cands = [os.environ.get("FF_ROM8X8", "")]
    roots = [ROOT]
    try:
        import subprocess
        common = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], stderr=subprocess.DEVNULL).decode().strip()
        roots.append(os.path.dirname(os.path.abspath(os.path.join(ROOT, common))))
    except Exception:
        pass
    for r in roots:
        d = os.path.join(r, "build", "martypc", "src", "install", "media", "roms", "GLaBIOS")
        if os.path.isdir(d):
            cands += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith("8XC.ROM") or n.endswith("8X.ROM")]
    for p in cands:
        if p and os.path.isfile(p):
            with open(p, "rb") as f:
                d = f.read()
            off = len(d) - 0x10000 + 0xFA6E
            font = {c: list(d[off + c * 8:off + c * 8 + 8]) for c in range(32, 127)}
            if not any(font[32]) and any(font[65]) and len(d) >= 8192:
                return font, "the ROM's 8x8 set, from " + os.path.basename(p)
    return tallx(), "fonts/tallx.f8 (no ROM image was found)"


# ------------------------------------------------------------- the pages --
FOOT = LEFT + RIGHT + " or flippers: page  H/Esc: back"


def pages(F):
    out = []

    # 1 ---- the keys (apps/flipper/flipper.asm and ffeng.asm ffe_keys; FLIPPER-SPEC 8.3, 21, 22)
    p = Page(F, "EVENT HORIZON: THE KEYS")
    p.pict(0, 1, 40, 8, ["flipper_l", "flipper_r", "plunger"], up=-2)
    p.tag("1", "flipper_l", "t", dy=-4)
    p.tag("2", "flipper_r", "t", dy=-4)
    p.tag("3", "plunger", "l")
    keys = [("<1>", "LEFT FLIPPER", "Left Shift or Z"),
            ("<2>", "RIGHT FLIPPERS", "Right Shift, / or M"),
            ("<3>", "PLUNGER", "Space, " + DOWN + ": hold, let go"),
            ("", "NUDGE", LEFT + " " + RIGHT + " " + UP),
            None,
            ("", "START A GAME", "Enter"),
            ("", "PAUSE", "P"),
            ("", "THESE PAGES", "H"),
            ("", "QUIT", "Esc or F"),
            None,
            ("", "SOUND, MUSIC", "N, U"),
            ("", "DISPLAY LINES", "L"),
            ("", "BALL RATE", "1 or 2")]
    for i, k_ in enumerate(keys):
        if k_ is None:
            continue
        n_, a_, b_ = k_
        if n_:
            p._text(0, 10 + i, markup(n_))
        p._text(2, 10 + i, markup("{" + a_ + "}"))
        p._text(17, 10 + i, b_)
    out.append(p)

    # 2 ---- the plunge, the skill shot, the top lanes (sim/RULES.md: the plunger's four notches; DISPLAY-SKILL.md)
    p = Page(F, "THE PLUNGE AND THE SKILL SHOT")
    p.pict(0, 1, 40, 5, ["group:top lanes"], up=-1)
    p.light("top_lane_2")
    p.box("group:top lanes")
    p.tag("1", "group:top lanes", "l", dx=-1)
    p.pict(34, 7, 6, 7, ["plunger"], up=-2)
    p.tag("2", "plunger", "l")
    p.text(0, 7, 33, """
        Hold {SPACE} to pull the plunger <2> back past 3 brass marks. Let go:""")
    for i, (a_, b_) in enumerate((("short of the marks", "RIGHT LANE"), ("past one mark", "MIDDLE LANE"),
                                  ("past two", "LEFT LANE"), ("a full pull", "LEFT ORBIT"))):
        p._text(1, 9 + i, a_)
        p._text(21, 9 + i, markup("{" + b_ + "}"))
    r = p.text(0, 14, 40, """
        {SKILL SHOT}: the lower display shows which {TOP LANE} <1> to plunge for, and where
        your pull is aimed. {5,000}.""")
    p.text(0, r, 40, """
        Each lane lights for 500; the flippers move the lights. All three: {2,000}, and the
        bonus goes up a step, to x6.""")
    p.text(0, 21, 40, """
        {BALL SAVE}: a ball lost in its first 10 seconds comes back, once for each ball.""")
    out.append(p)

    # 3 ---- the ramp
    p = Page(F, "THE RAMP")
    p.pict(22, 1, 18, 21, ["ramp_mouth", "ramp_arrow", "flipper_u"], up=14)
    p.light("ramp_arrow")
    p.box("ramp_mouth_foot", "ramp_arrow", pad=3)          # (the arrow stands before the middle of the sill: the outline
    p.tag("1", "ramp_mouth_foot", "l")                     # holds both, or its foot is a line through the lamp)
    p.tag("2", "ramp_arrow", "r")
    p.text(0, 1, 21, """
        The {RAMP} is the track that climbs the right side. <1> is its mouth.

        The arrow <2> blinks when the ramp is the shot to make.

        Shoot it from the {LEFT FLIPPER}, with the ball three quarters of the way to the tip.

        {2,500}, and it {OPENS THE BLACK HOLE}.

        The ball rides up, round the back, and down a wire to the left flipper again.""")
    out.append(p)

    # 4 ---- the hole
    p = Page(F, "THE BLACK HOLE")
    p.pict(0, 1, 18, 20, ["disk", "jackpot", "group:lock lamps"])
    p.light("jackpot")
    p.box("hole", pad=5)
    p.tag("1", "hole", "r", dx=1)
    p.tag("2", "jackpot", "r")
    p.text(19, 1, 21, """
        The {BLACK HOLE} <1> is the main shot. The ramp opens it.

        {OPEN}: it starts a {MODE} for 20 seconds. 2,000.

        {LOCK LIT}: it locks the ball. 5,000.

        Neither: 1,000.

        The lamp above it <2> blinks when the hole is worth shooting.

        The hole keeps the ball for 3 seconds, then throws it back at a flipper.""")
    out.append(p)

    # 5 ---- the modes
    p = Page(F, "THE FIVE MODES")
    p.pict(0, 1, 40, 5, ["group:mode lamps"], up=-3)
    p.light("group:mode lamps")
    p.box("group:mode lamps")
    p.text(0, 7, 40, "The open hole starts the next {MODE}, in this order. A mode lasts 20 seconds.")
    modes = [("TIME", "DILATION", "Every score is doubled.", "The ball moves slowly."),
             ("GRAVITY", "SHIFT", "The hole pulls harder.", "Shoot the hole: 10,000."),
             ("LIGHTS", "OUT", "The table goes dark.", "Ramp and orbits score x5."),
             ("HAWKING", "RADIATION", "Each bumper hit scores 500", "more, up to 5,000."),
             ("SPAGHETTI-", "FICATION", "HORIZON and stand-up", "targets: 2,500 each.")]
    r = 10
    for n1, n2, a_, b_ in modes:
        p._text(1, r, markup("{" + n1 + "}"))
        p._text(1, r + 1, markup("{" + n2 + "}"))
        p._text(13, r, a_)
        p._text(13, r + 1, b_)
        r += 2
    p.text(0, 21, 40, "A ramp during a mode opens the hole again: the next mode takes over.")
    out.append(p)

    # 6 ---- HORIZON and the locks
    p = Page(F, "HORIZON AND THE LOCKS")
    p.pict(0, 1, 11, 12, ["group:HORIZON drop targets"])
    p.light("group:HORIZON drop targets")
    p.box("group:HORIZON drop targets")
    p.tag("1", "group:HORIZON drop targets", "r", dx=1)
    p.text(12, 1, 28, """
        Seven drop targets spell {HORIZON} <1>.

        Hit one and it drops: 500. All seven: {5,000}, a {LOCK} is lit, and they stand up
        again.

        Then shoot the {BLACK HOLE}: the ball is locked, 5,000, and a new one comes to the
        plunger.""")
    p.pict(29, 14, 11, 8, ["flipper_u"], up=2)
    p.tag("2", "flipper_u", "l")
    p.text(0, 14, 28, """
        Aim at HORIZON with the small {UPPER FLIPPER} <2>, on the right. The right flipper
        key works it.

        No ball is lost by a lock. The third lock is the {SINGULARITY}: the next page.""")
    out.append(p)

    # 7 ---- the Singularity (sim/RULES.md)
    p = Page(F, "THE SINGULARITY")
    p.pict(0, 1, 16, 12, ["hole", "lock_1", "lock_3"])
    p.light("lock_1", "lock_2", "lock_3", "jackpot")
    p.tag("1", "hole", "c")
    p.text(17, 1, 23, """
        The third lock: {100,000}. The table goes dark, the hole <1> is open, and the three
        probes are let go, one at a time.

        One you lose is no ball lost, and there is no ball save.""")
    p.text(0, 14, 40, """
        With each probe the {RAMP}, both {ORBITS} and all of {HORIZON} are jackpots:
        {10,000}. A HORIZON target is 2,500.

        {THE HOLE} takes the probe and pays {20,000}, and 10,000 more for each jackpot that
        probe has made, to {60,000}. So: one more shot, or the hole now?""")
    out.append(p)

    # 7 ---- orbits and spinners
    p = Page(F, "ORBITS AND SPINNERS")
    p.pict(0, 1, 40, 12, ["spinner0", "spinner1", "left_orbit_arrow", "right_orbit_arrow"])
    p.light("left_orbit_arrow", "right_orbit_arrow", "left_spinner_lamp", "right_spinner_lamp")
    p.box("spinner0", pad=3)
    p.box("spinner1", pad=3)
    p.tag("1", "left_orbit_arrow", "r")
    p.tag("2", "right_orbit_arrow", "l")
    p.tag("3", "spinner0", "r", dx=1)
    p.text(0, 14, 40, """
        An {ORBIT} is a trip up a side lane, through its {SPINNER} <3>, round the top of the
        table and down the far side. The arrows <1> and <2> show the way in.

        Shoot the left lane from the right flipper, the right lane from the left: {1,000}, or
        {2,000} if your last orbit was the other side. Each spin: 100.""")
    out.append(p)

    # 8 ---- the top: bumpers, wormholes, stand-ups, the moon
    p = Page(F, "BUMPERS, WORMHOLES, THE MOON")
    p.pict(0, 1, 40, 10, ["bumpers", "wormhole_a", "standups_upper"])
    p.light("wormhole_a_lamp", "standups_upper")
    p.box("bumpers", pad=2)
    p.tag("1", "bumpers", "r")
    p.tag("2", "wormhole_a", "t")
    p.tag("3", "standups_upper", "l")
    p.text(0, 12, 40, """
        {BUMPERS} <1> kick the ball away: 100 a hit.

        {WORMHOLES}: this one <2>, and one lower down on the left. A ball that falls in one
        comes out of the other: {1,500}.

        {STAND-UP TARGETS} <3>: 500. These two move the {MOON}, the small ball that circles
        the black hole. Hit the moon: 250.""")
    out.append(p)

    # 9 ---- the bottom of the table
    p = Page(F, "ROUND THE FLIPPERS")
    p.pict(0, 1, 40, 13, ["sling0", "sling1", "flipper_l", "flipper_r", "kickback"])
    p.light("kickback", "left_inlane", "right_outlane")
    p.tag("1", "sling0", "c")
    p.tag("2", "left_inlane", "t")
    p.tag("3", "right_outlane", "t")
    p.tag("4", "kickback", "t")
    p.text(0, 15, 40, """
        {SLINGSHOTS} <1> kick the ball: 10. An {INLANE} <2> feeds a flipper: 100. An
        {OUTLANE} <3> loses the ball: 1,000.

        {KICKBACK} <4>: while it is lit, the left outlane throws the ball back, once. The
        two targets to the right of the black hole light it again.""")
    out.append(p)

    # 10 ---- the ball's end, tilt, the displays, and how to aim
    p = Page(F, "BONUS, TILT AND AIMING")
    p.pict(0, 1, 18, 9, ["display_lower", "group:bonus ladder"])
    p.light("bonus_2x", "bonus_3x")
    p.box("group:bonus ladder", pad=2)
    p.tag("1", "group:bonus ladder", "r")
    p.text(19, 1, 21, """
        The two {DISPLAYS} in the floor show your score and what to shoot next.

        A game is {3 BALLS}.

        <1> is the bonus multiplier.""")
    p.text(0, 11, 40, """
        {BONUS}, when a ball is lost: bumper hits x1, HORIZON targets x2, orbits x3, ramps
        x5. Times 100, times the multiplier.

        {NUDGE} with the arrow keys to save a ball. Three quick nudges {TILT}: flippers dead,
        bonus lost.

        {CATCH}: hold a flipper up and the ball stops on it. Let go, then flip: late, near the
        tip, for a hard shot; early, near the pivot, for a soft one.""")
    out.append(p)
    return out


# ------------------------------------------------------------- the bytes --
def compile_chunk(pgs):
    """The help as the engine receives it (sim/HELP.md, "The bytes")."""
    n = len(pgs)
    head = bytearray([1, n, len(GLYPHS), 0])
    for c in VGA_RGB:
        head += bytes(v >> 2 for v in c)
    body = bytearray()
    base = len(head) + 2 + 2 * n + 8 * len(GLYPHS)
    foot = base
    body += FOOT.encode("latin-1") + b"\0"
    assert len(FOOT) <= FOOT_COLS
    offs = []
    for p in pgs:
        offs.append(base + len(body))
        body += bytes([len(p.lit)]) + bytes(p.lit)
        for it in p.items:
            if it[0] == I_PICT:
                _, col, row, sx, sy, wc, h = it
                body += struct.pack("<BBBBHBB", I_PICT, col, row, sx // 8, sy, wc, h)
            elif it[0] == I_BOX:
                _, x0, y0, x1, y1 = it
                body += struct.pack("<BBHBH", I_BOX, x0 // 4, y0, x1 // 4, y1)
            elif it[0] == I_TAG:
                _, x, y, ch = it
                body += struct.pack("<BBHB", I_TAG, x // 8, y, ord(ch))
            else:
                _, col, row, s = it
                body += bytes([I_TEXT, col, row]) + s.encode("latin-1") + b"\0"
        body += b"\0"
    out = head + struct.pack("<H", foot) + b"".join(struct.pack("<H", o) for o in offs)
    for g in GLYPHS:
        out += bytes(g)
    assert len(out) == base
    return bytes(out + body)


def decode(b):
    """The chunk read back, as an engine would read it. -> dict(colours, glyphs, foot, pages:
    [dict(lit, items)]); items are (kind, fields...) with every coordinate in world or cell units."""
    assert b[0] == 1
    n, g = b[1], b[2]
    colours = [tuple(b[4 + 3 * i:7 + 3 * i]) for i in range(4)]
    foot, = struct.unpack_from("<H", b, 16)
    offs = struct.unpack_from("<%dH" % n, b, 18)
    glyphs = [list(b[18 + 2 * n + 8 * i:26 + 2 * n + 8 * i]) for i in range(g)]

    def cstr(o):
        e = b.index(0, o)
        return b[o:e].decode("latin-1"), e + 1

    out = []
    for o in offs:
        lit = list(b[o + 1:o + 1 + b[o]])
        o += 1 + b[o]
        items = []
        while b[o]:
            k = b[o]
            if k == I_PICT:
                col, row, sx, sy, wc, h = struct.unpack_from("<BBBHBB", b, o + 1)
                items.append((k, col, row, sx * 8, sy, wc, h))
                o += 8
            elif k == I_BOX:
                x0, y0, x1, y1 = struct.unpack_from("<BHBH", b, o + 1)
                items.append((k, x0 * 4, y0, x1 * 4, y1))
                o += 7
            elif k == I_TAG:
                x, y, ch = struct.unpack_from("<BHB", b, o + 1)
                items.append((k, x * 8, y, ch))
                o += 5
            elif k == I_TEXT:
                s, e = cstr(o + 3)
                items.append((k, b[o + 1], b[o + 2], s))
                o = e
            else:
                raise ValueError("item %d at %d" % (k, o))
        out.append(dict(lit=lit, items=items))
    return dict(colours=colours, glyphs=glyphs, foot=cstr(foot)[0], pages=out)


def lz4_size(raw):
    """What the chunk is on the disk, packed as tools/fftable.py packs a stored chunk."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    try:
        import os88lz
        return len(os88lz.compress(raw, os88lz.LZ4))
    except Exception as e:
        sys.stderr.write("ffhelp: tools/os88lz.py not used (%s)\n" % e)
        return None


def make():
    F = Features()
    pgs = pages(F)
    raw = compile_chunk(pgs)
    d = decode(raw)
    assert len(d["pages"]) == len(pgs)
    text = sum(len(it[3]) for p in d["pages"] for it in p["items"] if it[0] == I_TEXT)
    kinds = {k: sum(1 for p in d["pages"] for it in p["items"] if it[0] == i)
             for k, i in (("pict", I_PICT), ("box", I_BOX), ("tag", I_TAG), ("text", I_TEXT))}
    return dict(
        note="written by sim/ffhelp.py from the layout and art/props/props.json; do not edit. sim/HELP.md is the format.",
        table="EVENT HORIZON", grid=[COLS, ROWS], pages=len(pgs),
        titles=[p.title for p in pgs],
        lamps_lit=[[F.lamps[n]["id"] for n in p.lit] for p in pgs],
        sizes=dict(bytes=len(raw), lz4=lz4_size(raw), text_bytes=text, items=kinds,
                   by_page=[(b - a) for a, b in zip(struct.unpack_from("<%dH" % len(pgs), raw, 18),
                                                    list(struct.unpack_from("<%dH" % len(pgs), raw, 18))[1:] + [len(raw)])]),
        vga_colours=dict(zip(("ground", "text", "accent", "mark"), VGA_RGB)),
        chunk=base64.b64encode(raw).decode("ascii"),
    )


def page_data():
    """What sim/build_web.py puts in the page (DATA.help): the chunk, and an 8 x 8 face to draw it
    with - the repository's own fonts/tallx.f8 (the machine draws with its ROM's)."""
    d = make()
    font = tallx()
    return dict(chunk=d["chunk"], font=base64.b64encode(bytes(v for c in range(32, 127) for v in font[c])).decode("ascii"),
                titles=d["titles"])


# ------------------------------------------------------------- the mock-ups --
def pictures(lit_sets):
    """The table as each card holds it with the flippers and the moon at rest and a page's lamps
    lit: {card: [picture a lit set]} - VGA 600 x 320 RGB, CGA 600 x 320 of 0..3, Hercules
    936 x 640 of 0..1. ehart.py paints them (about a minute for ten pages); the plates in art/
    and sim/eh.plate.npz are held to it first, as tools/fftable.py holds them."""
    import numpy as np
    from PIL import Image
    import ehart
    key = hashlib.md5(open(ehart.__file__.replace(".pyc", ".py"), "rb").read() + open(PROPS, "rb").read()
                      + repr(lit_sets).encode()).hexdigest()
    cache = os.path.join(HERE, "__pycache__", "ffhelp-pictures.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        if str(z["key"]) == key:
            return {c: list(z[c]) for c in CARDS}
    L = ehart.LAYOUTS["glass"]
    cv = ehart.build(L)
    for lm in cv.lamps:
        lm["lit"] = False
    pal = ehart.palette(cv)
    _, plate = ehart.finish(L, cv, pal, False, False)
    z = np.load(os.path.join(HERE, "eh.plate.npz"), allow_pickle=True)
    assert (z["plate"] == plate).all(), "sim/eh.plate.npz is not what ehart.py draws now"
    for c, name in (("cga", "eh-cga-plate.png"), ("herc", "eh-herc-plate.png")):
        ref = np.array(Image.open(os.path.join(PLAN, "art", name)))
        got = ehart.cga(cv, pal, plate, leds=False) if c == "cga" else ehart.hercules(cv, ehart.finish(L, cv, pal, False, False)[0], plate, leds=False)
        assert ref.shape == got.shape and (ref == got).all(), "art/%s is not what ehart.py draws now" % name
    rgb, idx = ehart.finish(L, cv, pal, True, False)           # the flippers and the moon in: at rest
    names = [lm["name"] for lm in cv.lamps]
    out = {c: [] for c in CARDS}
    for lit in lit_sets:
        for i, lm in enumerate(cv.lamps):
            lm["lit"] = i in lit
        p = ehart.palette(cv, lit=lambda lm_: lm_["lit"])
        p[240:244] = VGA_RGB
        out["vga"].append(p[idx])
        out["cga"].append(ehart.cga(cv, p, idx, leds=False).astype(np.uint8))
        out["herc"].append(ehart.hercules(cv, rgb, idx, cv.sprite, leds=False).astype(np.uint8))
    assert len(names) == len(Features().lamps)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.savez_compressed(cache, key=key, **{c: np.array(out[c]) for c in CARDS})
    return out


def render(card, d, k, pic, font, total=None):
    """Page k of the decoded chunk `d` on a card, from that card's picture of the table: what the
    engine is asked to draw, pixel for pixel. -> RGB array (sh, sw, 3)."""
    import numpy as np
    C = CARDS[card]
    cw, ch, sx, y0 = C["cw"], C["ch"], C["sx"], C["y0"]
    if card == "vga":
        col = [np.array([v * 4 + (v >> 4) for v in c], np.uint8) for c in d["colours"]]     # 6 bits a gun, as the DAC has them
        scr = np.zeros((C["sh"], C["sw"], 3), np.uint8)
    elif card == "cga":
        col = [0, 3, 1, 3]                                    # ground black, text white, accent cyan, mark white
        scr = np.zeros((C["sh"], C["sw"]), np.uint8)
    else:
        col = [0, 1, 1, 1]
        scr = np.zeros((C["sh"], C["sw"]), np.uint8)
    line = hline if card == "herc" else (lambda y: y)
    glyph_rows = [0, 2, 3, 5, 6, 8, 9, 11] if card == "herc" else list(range(8))     # where a glyph's 8 rows go
    glyph_tall = [2, 1, 2, 1, 2, 1, 2, 1] if card == "herc" else [1] * 8             # ... and how many lines each is

    def cell(x, y, code, fg, bg):
        """One character, opaque, its top left at screen pixel (x, y)."""
        rows = d["glyphs"][code - GLYPH0] if code >= GLYPH0 else font.get(code, font[32])
        gh = glyph_rows[-1] + glyph_tall[-1]
        scr[y:y + (ch if bg is None else gh), x:x + cw] = col[GROUND if bg is None else bg]
        for r in range(8):
            for b in range(8):
                if rows[r] & (0x80 >> b):
                    scr[y + glyph_rows[r]:y + glyph_rows[r] + glyph_tall[r], x + b * sx:x + (b + 1) * sx] = col[fg]

    def text(c, r, s):
        role, x, y = TEXT, c, r
        for chh in s:
            o = ord(chh)
            if o == 10:
                x, y = c, y + 1
            elif o < 8:
                role = o
            else:
                if o != 32:
                    if role == CHIP:
                        cell(x * cw, y0 + y * ch, o, GROUND, MARK)
                    else:
                        cell(x * cw, y0 + y * ch, o, role, None)
                x += 1

    last = None
    for it in d["pages"][k]["items"]:
        if it[0] == I_PICT:
            _, c, r, wx, wy, wc, h = it
            a, b = line(wy), line(wy + h)
            scr[y0 + r * ch:y0 + r * ch + b - a, c * cw:(c + wc) * cw] = pic[a:b, wx * sx:(wx + wc * 8) * sx]
            last = (c * cw - wx * sx, y0 + r * ch - a)        # screen = world * scale + this
        elif it[0] == I_BOX:
            _, x0, wy0, x1, wy1 = it
            X0, X1 = last[0] + x0 * sx, last[0] + x1 * sx
            Y0, Y1 = last[1] + line(wy0), last[1] + line(wy1)
            t = 2 if card == "herc" else 1                    # an upright is one world pixel wide
            for (xa, xb, ya, yb, c_) in ((X0, X1, Y0, Y1, MARK), (X0 + t, X1 - t, Y0 + 1, Y1 - 1, GROUND)):
                scr[ya, xa:xb] = col[c_]
                scr[yb - 1, xa:xb] = col[c_]
                scr[ya:yb, xa:xa + t] = col[c_]
                scr[ya:yb, xb - t:xb] = col[c_]
        elif it[0] == I_TAG:
            _, wx, wy, code = it
            cell(last[0] + wx * sx, last[1] + line(wy), code, GROUND, MARK)
        else:
            text(it[1], it[2], it[3])
    text(0, ROWS - 1, chr(ACCENT) + d["foot"])
    n = len(d["pages"]) if total is None else total
    num = "%2d/%-2d" % (k + 1, n)
    text(35, ROWS - 1, chr(ACCENT) + num)
    if card == "vga":
        return scr
    if card == "cga":
        import ehart
        return np.array(ehart.CGA_PALS["2h"], np.uint8)[scr]
    return np.array([(0, 0, 0), (236, 236, 236)], np.uint8)[scr]


def true_shape(card, img):
    """The page as a 4:3 tube shows it, 640 wide: a VGA or CGA line is 2.4 as tall as a pixel of
    the 640, a Hercules line 1.5 (1.55 on the tube). Each line is scaled by area, not by
    doubling some lines and not others, so every stroke keeps its weight."""
    import numpy as np
    from PIL import Image
    if card == "herc":
        big, size = np.repeat(img, 3, 0), (640, img.shape[0] * 3 // 2)
    else:
        big, size = np.repeat(np.repeat(img, 12, 0), 2, 1), (640, int(round(img.shape[0] * 2.4)))
    return np.asarray(Image.fromarray(big).resize(size, Image.BOX))


def sheets(d, titles, pages_dir=None):
    """art/help/help-<card>.png: every page on each card at the tube's true shape, two across.
    With `pages_dir`, each page on its own there as well (page-NN-<card>.png), to look at closely."""
    import numpy as np
    from PIL import Image
    font, fname = rom_font()
    pics = pictures([sorted(p["lit"]) for p in d["pages"]])
    os.makedirs(SHEETS, exist_ok=True)
    n = len(d["pages"])
    made = []
    for card in ("vga", "cga", "herc"):
        tiles = []
        for k in range(n):
            img = true_shape(card, render(card, d, k, pics[card][k], font))
            tiles.append(img)
            if pages_dir:
                os.makedirs(pages_dir, exist_ok=True)
                Image.fromarray(img).save(os.path.join(pages_dir, "page-%02d-%s.png" % (k + 1, card)), optimize=True)
        th, tw = tiles[0].shape[0], tiles[0].shape[1]
        cap, gap, across = 14, 10, 2
        down = (n + across - 1) // across
        sheet = np.zeros((cap + down * (th + cap + gap) + gap, across * (tw + gap) + gap, 3), np.uint8)
        sheet[:] = (40, 44, 56)

        def label(x, y, s):
            for i, chh in enumerate(s):
                rows = font.get(ord(chh), font[32])
                for r in range(8):
                    for b in range(8):
                        if rows[r] & (0x80 >> b):
                            sheet[y + r, x + i * 8 + b] = (230, 230, 230)

        label(gap, 3, "EVENT HORIZON help on %s, as a 4:3 tube shows it. Font: %s" % (CARDS[card]["name"], fname))
        for k, t in enumerate(tiles):
            x = gap + (k % across) * (tw + gap)
            y = cap + gap + (k // across) * (th + cap + gap)
            label(x, y - 1, "page %d of %d: %s" % (k + 1, n, titles[k]))
            sheet[y + cap - 3:y + cap - 3 + th, x:x + tw] = t
        path = os.path.join(SHEETS, "help-%s.png" % card)
        Image.fromarray(sheet).save(path, optimize=True)
        made.append(path)
    return made, fname


def ascii_pages(d):
    """Every page as 24 rows of 40 characters: pictures as ':', a tag's cell as '#'."""
    out = []
    for k, p in enumerate(d["pages"]):
        g = [[" "] * COLS for _ in range(ROWS)]
        for it in p["items"]:
            if it[0] == I_PICT:
                for r in range(it[2], it[2] + (it[6] + 7) // 8):
                    for c in range(it[1], it[1] + it[5]):
                        g[r][c] = ":"
            elif it[0] == I_TEXT:
                c, r = it[1], it[2]
                for chh in it[3]:
                    if chh == "\n":
                        c, r = it[1], r + 1
                    elif ord(chh) >= 32:
                        g[r][c] = chh if ord(chh) < 127 else "<>^v"[ord(chh) - GLYPH0]
                        c += 1
        for c, chh in enumerate(d["foot"]):
            g[ROWS - 1][c] = chh if ord(chh) < 127 else "<>^v"[ord(chh) - GLYPH0]
        for c, chh in enumerate("%2d/%-2d" % (k + 1, len(d["pages"]))):
            g[ROWS - 1][35 + c] = chh
        out.append("+" + "-" * COLS + "+\n" + "\n".join("|" + "".join(r) + "|" for r in g) + "\n+" + "-" * COLS + "+")
    return "\n".join(out)


def text_out(d):
    return json.dumps(d, indent=1, sort_keys=True) + "\n"


def main():
    d = make()
    t = text_out(d)
    if "--check" in sys.argv:
        with open(OUT) as f:
            if f.read() != t:
                print("help.json is stale: run sim/ffhelp.py")
                sys.exit(1)
        print("help.json is current")
        return
    with open(OUT, "w") as f:
        f.write(t)
    s = d["sizes"]
    print("help.json: %d pages, chunk %d bytes (LZ4 %s), %d of them text; items %s" % (
        d["pages"], s["bytes"], s["lz4"], s["text_bytes"], s["items"]))
    print("  bytes a page: %s" % s["by_page"])
    if "--ascii" in sys.argv:
        print(ascii_pages(decode(base64.b64decode(d["chunk"]))))
    if "--render" in sys.argv:
        pd = sys.argv[sys.argv.index("--pages") + 1] if "--pages" in sys.argv else None
        made, fname = sheets(decode(base64.b64decode(d["chunk"])), d["titles"], pd)
        print("  mock-ups (%s): %s" % (fname, ", ".join(os.path.relpath(p, PLAN) for p in made)))


if __name__ == "__main__":
    main()
