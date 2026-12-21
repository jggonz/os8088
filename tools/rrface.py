#!/usr/bin/env python3
"""rrface.py - Regulus Run's pilot PORTRAITS: the art source's converter
(docs/plans/completed/REGULUS-COMBAT-PLAN.md Wave 7, "Portraits"). The game reads
--art's REGULUS.ART (docs/REGULUS-SPEC.md 13.5); --emit's per-pilot RF assets
are the prototype's format, kept for the sheets and the mock-ups.

    python3 tools/rrface.py --emit DIR      one asset per pilot per adapter (DIR/<PILOT>.<adp>)
    python3 tools/rrface.py --png DIR       contact sheets (every frame, 1x and 4x) + frame strips
    python3 tools/rrface.py --selfcheck     parse, size-check, pack, unpack and compare
    python3 tools/rrface.py --sizes         bytes per pilot per adapter, raw and RLE
    python3 tools/rrface.py --mock DIR --shot vga=P --shot cga=P --shot herc=P
                                             cockpit mock-ups and 2 fps GIFs (needs PIL)
    python3 tools/rrface.py --art FILE       REGULUS.ART: the game's portraits and comms
                                             (make regulus; REGULUS-SPEC 13.5)

THE GAME'S FILE, REGULUS.ART (--art; REGULUS-SPEC 13.5), read whole into the
shared TABLES segment by VID's INIT at the door - data, not a module's image,
so it costs no slot and no module cache. Little-endian, offsets from its start:

    0  'RRA', db 1             magic, version
    4  dw size
    6  dw the comm table
    8  6 x dw                  a portrait asset by [adapter 0 herc, 1 cga,
                               2 p16][side 0 own, 1 target]
   20  3 x dw                  the BLANK by adapter: a base's bytes (rows x
                               bytes, plane by plane - both sides' bases are
                               one size at one byte phase) of a DARK PANEL, a
                               dotted bezel on black: a portrait's well with
                               the portraits OFF (art_blank)
   26  3 x dw                  the BLANK PORTRAIT by adapter (Wave N6): an RFA
                               (below) whose base and two overlays (an eyes
                               box, a mouth box, every frame (0, 1)) are the
                               dark panel - the TARGET's well with no target,
                               so the faces' animation draws nothing on it
   32  6 x dw                  the LARGE portrait by [adapter][side] (Wave N6,
                               REGULUS-SPEC 17.12): an RFA at twice the size,
                               or 0 - ABSENT: the drawer DOUBLES the small one.
                               None is drawn yet: every entry is 0
   44  dw                      the ITEM ICONS (RR_ABI 96, REGULUS-SPEC
                               19.18.13): tools/rricons.py's table, 32
                               bytes an icon by an item's glyph byte - STN's
                               station pages put them, any module may
   46  the assets, the blanks, the blank portraits, the comm table, then
       the icons

A portrait asset (RFA): the frames as overlay INDICES, never "the base's own"
- each box's base pixels are an overlay of their own - so a frame change is
one copy a box:

    0  db base bytes a row, db rows, db planes, db overlays
    4  dw the base's data (rows x bytes, plane by plane)
    6  8 x (db eyes, db mouth)   overlay indices, FRAMES order
   22  overlays x (db byte x, db row, db bytes, db rows, dw data)   portrait-local
       bytes; the screen byte is the portrait's (x >> pixels-a-byte) + byte x

The comm table: 11 x dw, a candidate list by RRCM_* code (0 = a fight's
START, then DEATH .. DECOY: rrabi.inc); a list is db n, n x (db speaker - 0
own pilot, 1 the target's, 2 the ship's computer - db chance /256, 0 always,
dw pool); a pool is db n, n x (db length, the characters). COMM_MAP below is
who answers which trigger.

THE ART IS apps/regulus/art/pilots/*.face - hand-placed pixels, one grid per
adapter: Regulus-16 role letters for the 320x200 portrait (mode 0Dh takes the
role as it is; CGA takes a per-pilot role -> colour map, with a patch grid for
the pixels the map gets wrong), and a separate 1bpp grid for Hercules at its
own size and aspect, whose tone letters name 8x4 patterns the file chooses.
Nothing here is auto-thresholded: the converter only maps and packs.

A portrait is a BASE face plus small OVERLAY rectangles (an eyes box and a
mouth box), and a FRAME is a base with at most one overlay per box. The eight
frames every pilot has, in this order:

    neutral  left  right  blink  grimace  talka  talkb  taunt

The asset (little-endian; REGULUS-COMBAT-PLAN Wave 7 "Portraits"):

    0  'RF'                    magic
    2  db 1                    version
    3  db adapter              0 Hercules, 1 CGA, 2 mode 0Dh (planar)
    4  db width, db height     pixels, rows
    6  db phase                the screen x MOD pixels-a-byte the data is shifted to
    7  db bytes a row          (a plane row, planar)
    8  db planes               1, or 4
    9  db overlays             N
    10 db frames               8
    11 db 0
    12 frames: 8 x (db eyes overlay, db mouth overlay)   0FFh = the base's own
    28 overlays: N x (db box 0 eyes 1 mouth, db byte x, db row y, db bytes,
                      db rows, db 0, dw data offset)
       the base (rows x bytes, plane by plane), then each overlay's data

Overlays are byte-aligned on the SCREEN (the phase), so a frame change is a
straight copy of whole bytes. Standard library only for everything but --mock.
"""
import argparse
import glob
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrtables as RT  # noqa: E402

SRCDIR = os.path.join(ROOT, "apps", "regulus", "art", "pilots")
FRAMES = ["neutral", "left", "right", "blink", "grimace", "talka", "talkb", "taunt"]
BOXES = ["eyes", "mouth"]

# The role letters of a 320x200 grid (Regulus-16, tools/rrtables.py ROLES).
ROLE_KEY = {
    ".": "black", "a": "grey1", "b": "grey2", "c": "grey3", "v": "violet2",
    "s": "steel1", "S": "steel2", "r": "red1", "R": "red2", "o": "orange",
    "y": "yellow", "g": "green1", "G": "green2", "C": "cyan", "u": "violet1",
    "W": "white",
}

# Where each portrait goes on the screen (the proposed layout: Wave 7's
# section in REGULUS-COMBAT-PLAN.md), and the card's pixels a byte.
ADP = {
    "herc": dict(code=0, grid="herc", ppb=8, planes=1, bpp=1,
                 at=((48, 120), (624, 120))),
    "cga": dict(code=1, grid="lo", ppb=4, planes=1, bpp=2,
                at=((4, 22), (292, 22))),
    "p16": dict(code=2, grid="lo", ppb=8, planes=4, bpp=4,
                at=((4, 22), (292, 22))),
}
SIZE = {"lo": (24, 28), "herc": (48, 44)}

CGA_RGB = RT.CGA_RGB
DAC_RGB = [tuple(v * 255 // 63 for v in rgb) for rgb in RT.DAC]
HERC_RGB = ((0, 0, 0), (255, 255, 255))


class FaceError(Exception):
    pass


# =====================================================================
# the source
# =====================================================================
class Pilot:
    def __init__(self, path):
        self.path = path
        self.name = None
        self.faction = None
        self.side = 0
        self.grids = {}          # (kind, part) -> list of str; kind lo|cga|herc
        self.boxes = {}          # (grid, box) -> (x, y, w, h)
        self.cgamap = {}         # role letter -> cga colour 0..3
        self.hpat = {}           # herc tone letter -> (4 bytes)
        self.frames = {}         # frame -> {box: part}
        self.parse()

    def err(self, n, msg):
        raise FaceError("%s:%d: %s" % (os.path.relpath(self.path, ROOT), n, msg))

    def parse(self):
        with open(self.path) as f:
            lines = f.read().split("\n")
        i = 0
        while i < len(lines):
            n = i + 1
            line = lines[i].split("#", 1)[0].strip() if not lines[i].startswith("grid") else lines[i].strip()
            i += 1
            if not line:
                continue
            w = line.split()
            if w[0] == "pilot":
                self.name = w[1]
            elif w[0] == "faction":
                self.faction = w[1]
            elif w[0] == "side":
                self.side = int(w[1])
            elif w[0] == "box":                 # box GRID NAME x y w h
                if w[1] not in SIZE or w[2] not in BOXES:
                    self.err(n, "box: grid lo|herc and eyes|mouth")
                self.boxes[(w[1], w[2])] = tuple(int(v) for v in w[3:7])
            elif w[0] == "cga":                 # cga LETTER COLOUR ...
                for k in range(1, len(w), 2):
                    if w[k] not in ROLE_KEY:
                        self.err(n, "cga: %r is no role letter" % w[k])
                    self.cgamap[w[k]] = int(w[k + 1])
            elif w[0] == "hpat":                # hpat LETTER b0 b1 b2 b3
                self.hpat[w[1]] = tuple(int(v, 16) for v in w[2:6])
            elif w[0] == "frame":               # frame NAME eyes=PART mouth=PART
                d = {}
                for kv in w[2:]:
                    k, v = kv.split("=")
                    if k not in BOXES:
                        self.err(n, "frame: eyes= or mouth=")
                    d[k] = v
                self.frames[w[1]] = d
            elif w[0] == "grid":                # grid KIND PART, rows to a blank line
                kind, part = w[1], w[2]
                rows = []
                while i < len(lines) and lines[i].strip() and not lines[i].startswith("#"):
                    rows.append(lines[i].rstrip())
                    i += 1
                self.grids[(kind, part)] = (rows, n)
            else:
                self.err(n, "unknown keyword %r" % w[0])
        self.check()

    def size_of(self, kind, part):
        g = "herc" if kind == "herc" else "lo"
        if part == "base":
            return SIZE[g]
        box = part.split(":")[0]
        x, y, w, h = self.boxes[(g, box)]
        return w, h

    def check(self):
        if not self.name or not self.faction:
            raise FaceError("%s: pilot and faction are required" % self.path)
        for (kind, part), (rows, n) in self.grids.items():
            w, h = self.size_of(kind, part)
            if len(rows) != h:
                self.err(n, "grid %s %s: %d rows, want %d" % (kind, part, len(rows), h))
            for k, r in enumerate(rows):
                if len(r) != w:
                    self.err(n + 1 + k, "grid %s %s row %d: %d wide, want %d" % (kind, part, k, len(r), w))
                for ch in r:
                    if kind == "lo" and ch not in ROLE_KEY and ch != "_":
                        self.err(n + 1 + k, "role letter %r" % ch)
                    if kind == "cga" and ch not in "0123_":
                        self.err(n + 1 + k, "cga colour %r" % ch)
                    if kind == "herc" and ch not in self.hpat and ch not in "._":
                        self.err(n + 1 + k, "herc tone %r has no hpat" % ch)
        for kind in ("lo", "herc"):
            if (kind, "base") not in self.grids:
                raise FaceError("%s: no grid %s base" % (self.path, kind))
        for f in FRAMES:
            if f not in self.frames:
                raise FaceError("%s: frame %s missing" % (self.path, f))
            for box, part in self.frames[f].items():
                for kind in ("lo", "herc"):
                    if (kind, box + ":" + part) not in self.grids:
                        raise FaceError("%s: frame %s wants grid %s %s:%s" % (self.path, f, kind, box, part))
        for (kind, part) in self.grids:
            if kind == "cga" and (("lo", part) not in self.grids):
                raise FaceError("%s: grid cga %s patches no lo grid" % (self.path, part))
        for ch in ROLE_KEY:
            if ch not in self.cgamap and any(ch in "".join(r) for (k, _), (r, _n) in self.grids.items() if k == "lo"):
                raise FaceError("%s: role %r is used but has no cga colour" % (self.path, ch))

    def parts(self, box):
        """The overlay parts of a box, in the order frames first name them."""
        out = []
        for f in FRAMES:
            p = self.frames[f].get(box)
            if p and p not in out:
                out.append(p)
        return out


# =====================================================================
# pixels: a part as a 2D list of adapter pixel values
# =====================================================================
def part_pixels(p, adp, part):
    """part = "base" or "eyes:left"; the box's pixels in the adapter's values.
    An overlay's '_' is the base's pixel under it."""
    A = ADP[adp]
    if A["grid"] == "herc":
        rows, _ = p.grids[("herc", part)]
        base = None
        if part != "base":
            bx, by, _w, _h = p.boxes[("herc", part.split(":")[0])]
            base = part_pixels(p, adp, "base")
        out = []
        for y, r in enumerate(rows):
            line = []
            for x, ch in enumerate(r):
                if ch == "_":
                    line.append(base[by + y][bx + x])
                    continue
                if ch == ".":
                    line.append(0)
                    continue
                # tone pattern, phased by the BOX-LOCAL position of the whole
                # portrait (so an overlay lines up with the base under it)
                gx = x + (bx if base else 0)
                gy = y + (by if base else 0)
                line.append((p.hpat[ch][gy & 3] >> (7 - (gx & 7))) & 1)
            out.append(line)
        return out
    rows, _ = p.grids[("lo", part)]
    patch = p.grids.get(("cga", part), (None, 0))[0] if adp == "cga" else None
    base = None
    if part != "base":
        bx, by, _w, _h = p.boxes[("lo", part.split(":")[0])]
        base = part_pixels(p, adp, "base")
    out = []
    for y, r in enumerate(rows):
        line = []
        for x, ch in enumerate(r):
            if patch and patch[y][x] != "_":
                line.append(int(patch[y][x]))
            elif ch == "_":
                line.append(base[by + y][bx + x])
            elif adp == "cga":
                line.append(p.cgamap[ch])
            else:
                line.append(RT.ROLE[ROLE_KEY[ch]])
        out.append(line)
    return out


def frame_pixels(p, adp, frame):
    A = ADP[adp]
    img = [row[:] for row in part_pixels(p, adp, "base")]
    for box, part in p.frames[frame].items():
        x0, y0, w, h = p.boxes[(A["grid"], box)]
        ov = part_pixels(p, adp, box + ":" + part)
        for y in range(h):
            for x in range(w):
                img[y0 + y][x0 + x] = ov[y][x]
    return img


# =====================================================================
# packing
# =====================================================================
def pack_rect(img, x0, y0, w, h, adp, phase):
    """Bytes of the rectangle (portrait-local x0..x0+w) at the screen phase,
    widened to whole card bytes; planar: plane by plane. Pixels outside the
    portrait (the phase's slack) are 0 - the runtime masks them."""
    A = ADP[adp]
    ppb, bpp = A["ppb"], A["bpp"]
    sx0 = x0 + phase
    b0 = sx0 // ppb
    b1 = (sx0 + w - 1) // ppb
    nb = b1 - b0 + 1
    out = bytearray()
    planes = range(4) if A["planes"] == 4 else [None]
    for pl in planes:
        for y in range(y0, y0 + h):
            for b in range(b0, b1 + 1):
                v = 0
                for q in range(ppb):
                    sx = b * ppb + q
                    x = sx - phase
                    px = img[y][x] if 0 <= x < len(img[0]) and x0 <= x < x0 + w else 0
                    if pl is None:
                        v |= (px & ((1 << bpp) - 1)) << (8 - bpp * (q + 1))
                    else:
                        v |= ((px >> pl) & 1) << (7 - q)
                out.append(v)
    return bytes(out), b0, nb


def build_asset(p, adp):
    A = ADP[adp]
    g = A["grid"]
    W, H = SIZE[g]
    phase = A["at"][p.side][0] % A["ppb"]
    base = part_pixels(p, adp, "base")
    bdata, _b0, nb = pack_rect(base, 0, 0, W, H, adp, phase)
    ovs, index = [], {}
    for bi, box in enumerate(BOXES):
        x, y, w, h = p.boxes[(g, box)]
        for part in p.parts(box):
            img = [row[:] for row in base]
            ov = part_pixels(p, adp, box + ":" + part)
            for yy in range(h):
                for xx in range(w):
                    img[y + yy][x + xx] = ov[yy][xx]
            # the overlay is the card bytes its box touches, whole
            data, b0, obn = pack_rect(img, x, y, w, h, adp, phase)
            # widen to whole bytes: re-pack those bytes from the composed image
            lo = b0 * A["ppb"] - phase
            hi = (b0 + obn) * A["ppb"] - phase
            data, b0, obn = pack_rect(img, max(0, lo), y, min(W, hi) - max(0, lo), h, adp, phase)
            index[(box, part)] = len(ovs)
            ovs.append((bi, b0, y, obn, h, data))
    hdr = bytearray(b"RF")
    hdr += bytes([1, A["code"], W, H, phase, nb, A["planes"], len(ovs), len(FRAMES), 0])
    for f in FRAMES:
        d = p.frames[f]
        hdr += bytes([index[("eyes", d["eyes"])] if "eyes" in d else 0xFF,
                      index[("mouth", d["mouth"])] if "mouth" in d else 0xFF])
    off = len(hdr) + 8 * len(ovs) + len(bdata)
    recs = bytearray()
    for bi, b0, y, obn, h, data in ovs:
        recs += struct.pack("<BBBBBBH", bi, b0, y, obn, h, 0, off)
        off += len(data)
    return bytes(hdr + recs + bdata + b"".join(o[5] for o in ovs)), bdata, ovs


def unpack_frame(asset, frame_no):
    """Decode an asset back to pixels: base, then the frame's overlays."""
    code, W, H, phase, nb, planes, nov, nfr = asset[3], asset[4], asset[5], asset[6], asset[7], asset[8], asset[9], asset[10]
    adp = [k for k, v in ADP.items() if v["code"] == code][0]
    A = ADP[adp]
    ppb, bpp = A["ppb"], A["bpp"]
    recs = [struct.unpack_from("<BBBBBBH", asset, 28 + 8 * k) for k in range(nov)]
    base_off = 28 + 8 * nov
    screen = {}          # (sx, y) -> value, in screen-phase x

    def put(off, b0, y0, obn, h):
        for pl in range(planes):
            for y in range(h):
                for b in range(obn):
                    v = asset[off + (pl * h + y) * obn + b]
                    for q in range(ppb):
                        sx = (b0 + b) * ppb + q
                        if planes == 4:
                            bit = (v >> (7 - q)) & 1
                            old = screen.get((sx, y0 + y), 0)
                            screen[(sx, y0 + y)] = (old & ~(1 << pl)) | (bit << pl)
                        else:
                            screen[(sx, y0 + y)] = (v >> (8 - bpp * (q + 1))) & ((1 << bpp) - 1)
    put(base_off, 0, 0, nb, H)
    for k in (asset[12 + 2 * frame_no], asset[13 + 2 * frame_no]):
        if k != 0xFF:
            bi, b0, y, obn, h, _z, off = recs[k]
            put(off, b0, y, obn, h)
    return [[screen[(x + phase, y)] for x in range(W)] for y in range(H)]


def rle(data):
    """PackBits: 0nnnnnnn = n+1 literal bytes follow; 1nnnnnnn b = n+2 copies (2..129)."""
    out = bytearray()
    i, n = 0, len(data)
    lit = bytearray()
    while i < n:
        j = i
        while j < n and j - i < 129 and data[j] == data[i]:
            j += 1
        if j - i >= 3 or (j - i == 2 and not lit):
            while lit:
                out.append(min(len(lit), 128) - 1)
                out += lit[:128]
                lit = lit[128:]
            out += bytes([0x80 | (j - i - 2), data[i]])
            i = j
        else:
            lit.append(data[i])
            i += 1
    while lit:
        out.append(min(len(lit), 128) - 1)
        out += lit[:128]
        lit = lit[128:]
    return bytes(out)


def unrle(data):
    out, i = bytearray(), 0
    while i < len(data):
        c = data[i]
        if c & 0x80:
            out += bytes([data[i + 1]]) * ((c & 0x7F) + 2)
            i += 2
        else:
            out += data[i + 1:i + 2 + c]
            i += c + 2
    return bytes(out)


COMMS = os.path.join(ROOT, "apps", "regulus", "art", "comms.txt")
TRIGGERS = ["START", "TOOK_HIT", "GAVE_HIT", "MY_SHIELDS", "YOUR_SHIELDS", "MISSILE",
            "INCOMING", "FLARE_OK", "FLEE", "THEY_FLEE", "KILL", "DEATH"]
MSG_CELLS = 20          # rrpanel.py TEXTLEN[TS_MSG]: the message line, every adapter


def comms():
    """{voice: [(trigger, text)]} from apps/regulus/art/comms.txt, checked
    against the message line's width and VID's glyphs (32..95)."""
    out, voice = {}, None
    with open(COMMS) as f:
        for n, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            where = "%s:%d" % (os.path.relpath(COMMS, ROOT), n)
            if line.startswith("voice "):
                voice = line[6:].strip()
                out[voice] = []
                continue
            parts = line.split(None, 1)
            if voice is None or len(parts) != 2 or parts[0] not in TRIGGERS:
                raise FaceError("%s: want TRIGGER  TEXT under a voice" % where)
            text = parts[1].strip()
            if len(text) > MSG_CELLS:
                raise FaceError("%s: %r is %d characters, the line has %d" % (where, text, len(text), MSG_CELLS))
            bad = [c for c in text if not 32 <= ord(c) < 96]
            if bad:
                raise FaceError("%s: %r has no glyph" % (where, bad[0]))
            out[voice].append((parts[0], text))
    return out


def pilots():
    return [Pilot(f) for f in sorted(glob.glob(os.path.join(SRCDIR, "*.face")))]


# =====================================================================
# THE GAME'S FILE (REGULUS-SPEC 13.5): --art
# =====================================================================
# Who speaks for a COMM (rrabi.inc RRCM_*; 0 = a fight's START, which VID
# notices itself): candidates (speaker, trigger, chance of 256), one of them
# picked by the flight's hash, then its chance. Speakers: 0 the own pilot,
# 1 the target's - each the VOICE of the pilot in that well (REGULUS-SPEC
# 21.8: a candidate names its trigger's cell, VID reads the pool out of the
# voice it holds for that side) - 2 the ship's COMPUTER (a voice of its own).
# OWN_PILOT is the own well's default (a Skirmish's, the title's portrait),
# TGT_PILOT a Skirmish's enemy.
OWN_PILOT, TGT_PILOT = "VANCE", "KRAG"
COMM_MAP = [
    ("START", [(1, "START", 256), (0, "START", 256), (2, "START", 256)]),
    ("DEATH", [(1, "KILL", 256), (0, "DEATH", 256), (2, "DEATH", 256)]),
    ("KILL", [(1, "DEATH", 256), (0, "KILL", 256)]),
    ("E_JUMP", [(1, "FLEE", 256), (0, "THEY_FLEE", 256)]),
    ("MSL_IN", [(1, "MISSILE", 192), (2, "INCOMING", 192)]),
    ("E_FLEE", [(1, "FLEE", 192), (0, "THEY_FLEE", 192), (2, "THEY_FLEE", 192)]),
    ("P_SHDOWN", [(1, "YOUR_SHIELDS", 160)]),
    ("E_SHDOWN", [(0, "YOUR_SHIELDS", 160), (1, "MY_SHIELDS", 160)]),
    ("P_HURT", [(0, "TOOK_HIT", 96), (1, "GAVE_HIT", 96), (2, "TOOK_HIT", 96)]),
    ("E_HURT", [(1, "TOOK_HIT", 96), (0, "GAVE_HIT", 96)]),
    ("DECOY", [(0, "FLARE_OK", 160), (2, "FLARE_OK", 160), (1, "FLARE_OK", 160)]),
]
ART_ADP = ("herc", "cga", "p16")


def art_asset(p, adp, base_off):
    """The runtime portrait (module docstring, RFA) with every offset from
    the ART file's start, the asset at base_off. -> bytes."""
    A = ADP[adp]
    g = A["grid"]
    W, H = SIZE[g]
    phase = A["at"][p.side][0] % A["ppb"]
    base = part_pixels(p, adp, "base")
    bdata, _b0, nb = pack_rect(base, 0, 0, W, H, adp, phase)
    ovs, index = [], {}
    for box in BOXES:
        x, y, w, h = p.boxes[(g, box)]
        for part in [None] + p.parts(box):
            img = [row[:] for row in base]
            if part is not None:
                ov = part_pixels(p, adp, box + ":" + part)
                for yy in range(h):
                    for xx in range(w):
                        img[y + yy][x + xx] = ov[yy][xx]
            _d, b0, obn = pack_rect(img, x, y, w, h, adp, phase)
            lo = b0 * A["ppb"] - phase
            hi = (b0 + obn) * A["ppb"] - phase
            data, b0, obn = pack_rect(img, max(0, lo), y, min(W, hi) - max(0, lo), h, adp, phase)
            index[(box, part)] = len(ovs)
            ovs.append((b0, y, obn, h, data))
    hdr = bytearray([nb, H, A["planes"], len(ovs)])
    head = 22 + 6 * len(ovs)
    hdr += struct.pack("<H", base_off + head)
    for f in FRAMES:
        d = p.frames[f]
        hdr += bytes([index[("eyes", d.get("eyes"))], index[("mouth", d.get("mouth"))]])
    off = base_off + head + len(bdata)
    recs = bytearray()
    for b0, y, obn, h, data in ovs:
        recs += struct.pack("<BBBBH", b0, y, obn, h, off)
        off += len(data)
    out = bytes(hdr + recs + bdata + b"".join(o[4] for o in ovs))
    assert len(hdr) + len(recs) == head
    return out


def blank_pixels(adp):
    """The portraits OFF (RRO_NOFACE): a dark panel - black, a dotted bezel
    inside it in the adapter's dimmest ink."""
    A = ADP[adp]
    W, H = SIZE[A["grid"]]
    ink = {"herc": 1, "cga": 1, "p16": RT.ROLE["grey1"]}[adp]
    d = 3 if A["grid"] == "herc" else 2
    img = [[0] * W for _ in range(H)]
    for y in range(d, H - d):
        for x in range(d, W - d):
            edge = y in (d, H - 1 - d) or x in (d, W - 1 - d)
            if edge and not (x + y) & 1:
                img[y][x] = ink
    return img


def art_blank(adp):
    A = ADP[adp]
    W, H = SIZE[A["grid"]]
    ph = {at[0] % A["ppb"] for at in A["at"]}
    assert len(ph) == 1, "both portraits at one byte phase"
    return pack_rect(blank_pixels(adp), 0, 0, W, H, adp, ph.pop())[0]


def art_blankp(adp, tgt, base_off):
    """THE BLANK PORTRAIT (RRA_BLANKP): an RFA whose base and both boxes'
    one overlay each are the dark panel, at the target's phase and boxes."""
    A = ADP[adp]
    g = A["grid"]
    W, H = SIZE[g]
    phase = A["at"][1][0] % A["ppb"]
    img = blank_pixels(adp)
    bdata, _b0, nb = pack_rect(img, 0, 0, W, H, adp, phase)
    ovs = []
    for box in BOXES:
        x, y, w, h = tgt.boxes[(g, box)]
        _d, b0, obn = pack_rect(img, x, y, w, h, adp, phase)
        lo = b0 * A["ppb"] - phase
        hi = (b0 + obn) * A["ppb"] - phase
        data, b0, obn = pack_rect(img, max(0, lo), y, min(W, hi) - max(0, lo), h, adp, phase)
        ovs.append((b0, y, obn, h, data))
    head = 22 + 6 * len(ovs)
    hdr = bytearray([nb, H, A["planes"], len(ovs)]) + struct.pack("<H", base_off + head)
    hdr += bytes([0, 1] * len(FRAMES))
    off = base_off + head + len(bdata)
    recs = bytearray()
    for b0, y, obn, h, data in ovs:
        recs += struct.pack("<BBBBH", b0, y, obn, h, off)
        off += len(data)
    return bytes(hdr + recs + bdata + b"".join(o[4] for o in ovs))


def by_id():
    """{pilot id (rrfac): its Pilot} - every pilot of rrfac's table has a
    .face (asserted)."""
    import rrfac
    ps = {os.path.splitext(os.path.basename(q.path))[0]: q for q in pilots()}
    out = {}
    for i in range(1, rrfac.P_N + 1):
        f = rrfac.PILOTS[i]["face"]
        if f not in ps:
            raise FaceError("pilot %d %s: no %s.face" % (i, rrfac.PILOTS[i]["name"], f))
        if ps[f].name != rrfac.PILOTS[i]["name"].replace(" ", "_"):
            raise FaceError("%s.face names %s, rrfac %s" % (f, ps[f].name, rrfac.PILOTS[i]["name"]))
        out[i] = ps[f]
    return out


def voice_of(pid):
    """A pilot id's voice name in comms.txt (its rrfac name)."""
    import rrfac
    return rrfac.PILOTS[pid]["name"]


def side_triggers(spk):
    """The triggers COMM_MAP asks speaker `spk` for."""
    return sorted({t for _n, cands in COMM_MAP for s, t, _c in cands if s == spk},
                  key=TRIGGERS.index)


ART_HEAD = 48           # the header's bytes (RRA_VOICE, the last word, at 46)
RRF_OFF = 8192          # THE PILOT STORE's place in TABLES (rrabi RRF_OFF:
                        # RR_TABLES_KB's 8KB, after the ART and the glyphs)
RRF_HEAD = 8            # 'RRF', 1, dw size, db adapter, db ids; then the dir


def art_file():
    """REGULUS.ART (module docstring), deterministic."""
    import rrfac
    ids = by_id()
    own, tgt = ids[rrfac.P_VANCE], ids[rrfac.P_KRAG]
    assert own.side == 0 and tgt.side == 1, "the own pilot is side 0, the target's 1"
    body = bytearray(ART_HEAD)
    for k, adp in enumerate(ART_ADP):                   # the BLANKs (RRA_BLANK)
        a0, a1 = art_asset(own, adp, 0), art_asset(tgt, adp, 0)
        bl = art_blank(adp)
        assert a0[0] * a0[1] * a0[2] == a1[0] * a1[1] * a1[2] == len(bl), \
            "a blank is either side's base's size"
        for q in ids.values():
            a = art_asset(q, adp, 0)
            assert a[0] * a[1] * a[2] == len(bl), "%s: a base of the wells' size" % q.name
        struct.pack_into("<H", body, 20 + 2 * k, len(body))
        body += bl
    for k, adp in enumerate(ART_ADP):                   # the BLANK PORTRAITs
        struct.pack_into("<H", body, 26 + 2 * k, len(body))
        body += art_blankp(adp, tgt, len(body))
    c = comms()
    for spk in (0, 1):                                  # every pilot of a side
        need = side_triggers(spk)                       # speaks every trigger
        for pid, q in ids.items():                      # its side is asked for
            if q.side != spk:
                continue
            v = voice_of(pid)
            if v not in c:
                raise FaceError("comms.txt: no voice %s (pilot %d)" % (v, pid))
            have = {t for t, _x in c[v]}
            miss = [t for t in need if t not in have]
            if miss:
                raise FaceError("comms.txt: %s has no %s line" % (v, ", ".join(miss)))
    voices = [None] + [voice_of(i) for i in range(1, rrfac.P_N + 1)] + ["COMPUTER"]
    cpos = len(body)                                    # THE COMM TABLE: a list a
    body += bytes(2 * len(COMM_MAP))                    # code, a candidate's word
    for code, (name, cands) in enumerate(COMM_MAP):     # its trigger's cell in a
        struct.pack_into("<H", body, cpos + 2 * code, len(body))   # VOICE
        body.append(len(cands))
        for spk, trig, ch in cands:
            body += struct.pack("<BBH", spk, ch & 255, 2 * TRIGGERS.index(trig))
    empty = len(body)                                   # the EMPTY pool
    body.append(0)
    vpos = len(body)                                    # THE VOICE INDEX: a dw
    struct.pack_into("<H", body, 46, vpos)              # an id, then COMPUTER's
    body += bytes(2 * len(voices))
    for k, v in enumerate(voices):
        struct.pack_into("<H", body, vpos + 2 * k, len(body))
        if v is None:                                   # (nobody: every cell
            body += struct.pack("<%dH" % len(TRIGGERS), *[empty] * len(TRIGGERS))
            continue                                    # the empty pool)
        at = len(body)
        body += bytes(2 * len(TRIGGERS))
        for ti, t in enumerate(TRIGGERS):
            lines = [x for tr, x in c[v] if tr == t]
            if not lines:
                struct.pack_into("<H", body, at + 2 * ti, empty)
                continue
            struct.pack_into("<H", body, at + 2 * ti, len(body))
            body.append(len(lines))
            for x in lines:
                body.append(len(x))
                body += x.encode("ascii")
    import rricons                                      # THE ITEM ICONS (RRA_ICONS)
    struct.pack_into("<H", body, 44, len(body))
    body += rricons.table()
    body[0:4] = b"RRA\x01"
    struct.pack_into("<HH", body, 4, len(body), cpos)
    return bytes(body)


def store_file(adp, art):
    """THE PILOT STORE for one adapter (REGULUS-SPEC 21.8): every pilot's
    portrait as an RFA, its offsets TABLES' (the store at RRF_OFF), by id - id
    0 nobody's the ART's BLANK PORTRAIT."""
    import rrfac
    ids = by_id()
    n = rrfac.P_N + 1
    body = bytearray(RRF_HEAD + 2 * n)
    k = ART_ADP.index(adp)
    struct.pack_into("<H", body, RRF_HEAD, struct.unpack_from("<H", art, 26 + 2 * k)[0])
    for pid in range(1, n):
        struct.pack_into("<H", body, RRF_HEAD + 2 * pid, RRF_OFF + len(body))
        body += art_asset(ids[pid], adp, RRF_OFF + len(body))
    body[0:4] = b"RRF\x01"
    struct.pack_into("<HBB", body, 4, len(body), k, n)
    return bytes(body)


# =====================================================================
# THE CGA DERIVATION (REGULUS-SPEC 21.8.2, RR_ABI 137): CGA's pilot store is
# not shipped - VIDC's INIT makes it, in place in TABLES, out of the mode 0Dh
# store its kit carries (rrvid.asm vid_cgad). cga_side() is the data VIDC
# carries for it (rrcgad.inc) and cga_derive() the guest's algorithm step for
# step, over the same bytes in the same order; the build is refused unless
# it gives the CGA store store_file() would have shipped, byte for byte.
# =====================================================================
CGA_PATS = (None, "checker", "diagonal", "hlines", "vbars", "hatch")
CGD_PILOT = 5           # a pilot's side record: db role | pattern << 4 (0 no
                        # ground), db its ink x 55h, db its map, db the eyes'
                        # CGA bytes (x byte << 4 | bytes), db the mouth's
CGD_ALL = 0xFFFFFFFF
CGD_WIN = 0x0FFFFFF0    # a mode 0Dh row's 32 bits (phase 4): x 0..23
CGD_EDGE = (1 << 27) | (1 << 4)     # x 0 and x 23


def cga_pat_rows(pat):
    """A pattern's four rows, 24 bits each (bit 23 - x)."""
    import rrfacegen as RG
    ok = RG.CGA_PAT[pat]
    return [sum(1 << (23 - x) for x in range(24) if ok(x, y)) for y in range(4)]


def cga_side(ground=None):
    """-> (the side data's bytes, [per pilot (role, pat code, ink, map index,
    eyes (x byte, bytes), mouth (x byte, bytes))], the maps). ground: {pid:
    False} for a pilot whose ground is NOT the faction's pattern (its map
    alone). Layout: 18 x CGD_PILOT, the maps (4 bytes each, 2bpp, role 0 in
    bits 7-6), the patterns (6 x 4 rows x 3 bytes, CGA_PATS' order)."""
    import rrfac
    ids = by_id()
    letter = {v: k for k, v in ROLE_KEY.items()}
    maps, recs = [], []
    for pid in range(1, rrfac.P_N + 1):
        p = ids[pid]
        cm = tuple(p.cgamap.get(letter[RT.ROLES[i][0]], 0) for i in range(16))
        if cm not in maps:
            maps.append(cm)
        role, ink, pat, _h = rrfac.FACTIONS[rrfac.PILOTS[pid]["fac"]]["ground"]
        code = CGA_PATS.index(pat) + 1
        if ground and ground.get(pid) is False:
            code = 0
        ext = []
        for box in BOXES:
            x, _y, w, _h2 = p.boxes[("lo", box)]
            ext.append((x // 4, (x + w - 1) // 4 - x // 4 + 1))
        recs.append((RT.ROLE[ROLE_KEY[role]], code, ink, maps.index(cm), ext[0], ext[1]))
    if len(maps) > 4:
        raise FaceError("the CGA derivation: %d role maps, 4 at most" % len(maps))
    out = bytearray()
    for role, code, ink, mi, e, m in recs:
        out += bytes([role | code << 4, ink * 0x55, mi, e[0] << 4 | e[1], m[0] << 4 | m[1]])
    for cm in maps + [maps[0]] * (4 - len(maps)):
        for q in range(4):
            out.append(cm[4 * q] << 6 | cm[4 * q + 1] << 4 | cm[4 * q + 2] << 2 | cm[4 * q + 3])
    for pat in CGA_PATS:
        for r in cga_pat_rows(pat):
            out += r.to_bytes(3, "big")
    return bytes(out), recs, maps


def cga_side_inc(side):
    """rrcgad.inc: the side data VIDC assembles (rrvid.asm vid_cgad)."""
    lines = ["; GENERATED by tools/rrface.py --store (REGULUS-SPEC 21.8.2): never edit,",
             "; never commit. THE CGA DERIVATION's side data: a pilot's record, the",
             "; role maps, the ground patterns (rrface.py cga_side).",
             "CGD_PILOT equ %d" % CGD_PILOT,
             "CGD_MAPS equ %d" % (18 * CGD_PILOT),
             "CGD_PATS equ %d" % (18 * CGD_PILOT + 16),
             "%macro CGD_DATA 0"]
    for k in range(0, len(side), 16):
        lines.append("    db " + ", ".join("%d" % b for b in side[k:k + 16]))
    lines.append("%endmacro")
    return ("\n".join(lines) + "\n").encode()


def cga_derive(s2, art, side, red=None):
    """THE GUEST'S DERIVATION (rrvid.asm vid_cgad), modelled step for step:
    TABLES as VIDC's INIT finds it (the ART at 0, the mode 0Dh store at
    RRF_OFF) made, IN PLACE, into TABLES with the CGA store there. -> the CGA
    store's bytes. red: a test's broken rule ('bottom': the flood seeded
    from the bottom row too; 'map': a map entry wrong)."""
    import rrfac
    t = bytearray(tables_of(art, s2))
    n = rrfac.P_N + 1
    u16 = lambda o: t[o] | t[o + 1] << 8                       # noqa: E731

    def w16(o, v):
        t[o], t[o + 1] = v & 255, v >> 8

    mb, pb = (n - 1) * CGD_PILOT, (n - 1) * CGD_PILOT + 16
    w16(RRF_OFF + RRF_HEAD, u16(26 + 2))                # nobody: CGA's BLANK PORTRAIT
    out = RRF_OFF + RRF_HEAD + 2 * n
    for pid in range(1, n):
        rec = side[(pid - 1) * CGD_PILOT:pid * CGD_PILOT]
        ip = u16(RRF_OFF + RRF_HEAD + 2 * pid)
        nov = t[ip + 3]
        hb = bytes(t[ip:ip + RRFA_OV_ + 6 * nov])        # the RFA's head, kept
        w16(RRF_OFF + RRF_HEAD + 2 * pid, out)
        gr, code = rec[0] & 15, rec[0] >> 4
        ink = rec[1]
        m16 = []
        for q in range(4):
            v = side[mb + 4 * rec[2] + q]
            m16 += [v >> 6, v >> 4 & 3, v >> 2 & 3, v & 3]
        if red == "map":
            m16[RT.ROLE["white"]] ^= 1
        prow = [int.from_bytes(side[pb + 12 * (code - 1) + 3 * r:pb + 12 * (code - 1) + 3 * r + 3], "big")
                if code else 0 for r in range(4)]
        g = [CGD_ALL if gr >> pl & 1 else 0 for pl in range(4)]
        bo = u16(ip + 4)
        bplanes = bytes(t[bo:bo + 448])                 # the base, copied out

        def eqrow(y):
            """32 bits of the ground role in base row y"""
            v = 0
            for pl in range(4):
                v |= int.from_bytes(bplanes[112 * pl + 4 * y:112 * pl + 4 * y + 4], "big") ^ g[pl]
            return ~v & CGD_ALL
        # the GROUND: the base's ground-role pixels 4-connected to its top
        # row or a side column (never the bottom: a body reuses the role)
        eq = [eqrow(y) & CGD_WIN for y in range(28)]
        mask = [0] * 28
        if code:
            mask = [eq[y] & (CGD_ALL if y == 0 else CGD_EDGE) for y in range(28)]
            if red == "bottom":
                mask[27] = eq[27]

            def hs(m, e):
                while True:
                    nm = (m | m << 1 | m >> 1) & e
                    if nm == m:
                        return m
                    m = nm
            ch = True
            while ch:
                ch = False
                for order, nb_ in ((range(28), -1), (range(27, -1, -1), 1)):
                    for y in order:
                        m = mask[y]
                        if 0 <= y + nb_ < 28:
                            m |= mask[y + nb_] & eq[y]
                        m = hs(m, eq[y])
                        if m != mask[y]:
                            mask[y] = m
                            ch = True

        def rect(src, b0p, obnp, h, y0, c0, nc, dst):
            """CGA bytes c0..c0+nc-1 of rows y0.. out of mode 0Dh planes
            (src: their bytes, copied out of TABLES first; b0p the first
            byte, obnp a row's), into TABLES at dst, nc a row"""
            for r in range(h):
                y = y0 + r
                for B in range((c0 + 1) >> 1, ((c0 + nc) >> 1) + 1):
                    at = r * obnp + B - b0p
                    pl = [src[at + k * h * obnp] for k in range(4)]
                    e8 = ~((pl[0] ^ g[0]) | (pl[1] ^ g[1]) | (pl[2] ^ g[2]) | (pl[3] ^ g[3])) & 255
                    g8 = e8 & (mask[y] >> (8 * (3 - B)) & 255)
                    for half in (0, 1):
                        c = 2 * B - 1 + half
                        if not c0 <= c < c0 + nc:
                            continue
                        v = 0
                        for k in range(4):
                            bit = 7 - 4 * half - k
                            role = sum((pl[q] >> bit & 1) << q for q in range(4))
                            ink2 = m16[role]
                            if g8 >> bit & 1:
                                x = 4 * c + k
                                ink2 = ink & 3 if prow[y & 3] >> (23 - x) & 1 else 0
                            v |= ink2 << (6 - 2 * k)
                        t[dst + r * nc + c - c0] = v
        # the order is the guest's: what a write lands on is copied out first
        hd = 22 + 6 * nov
        t[out:out + 4] = bytes([6, 28, 1, nov])
        w16(out + 4, out + hd)
        t[out + 6:out + 22] = hb[6:22]
        rect(bplanes, 0, 4, 28, 0, 0, 6, out + hd)
        cur = out + hd + 168
        for j in range(nov):
            b0p, y, obnp, h = hb[22 + 6 * j:26 + 6 * j]
            src = hb[26 + 6 * j] | hb[27 + 6 * j] << 8
            e = rec[3] if j < hb[7] else rec[4]
            c0, nc = e >> 4, e & 15
            planes = bytes(t[src:src + 4 * obnp * h])
            t[out + 22 + 6 * j:out + 26 + 6 * j] = bytes([c0, y, nc, h])
            w16(out + 26 + 6 * j, cur)
            rect(planes, b0p, obnp, h, y, c0, nc, cur)
            cur += nc * h
        out = cur
    t[RRF_OFF:RRF_OFF + 4] = b"RRF\x01"
    w16(RRF_OFF + 4, out - RRF_OFF)
    t[RRF_OFF + 6], t[RRF_OFF + 7] = 1, n
    return bytes(t[RRF_OFF:out])


RRFA_OV_ = 22


def cga_check(art, stores):
    """The build's refusal (REGULUS-SPEC 21.8.2): the derivation's side data
    for these pilots, and the CGA store cga_derive makes out of mode 0Dh's -
    which must decode, frame by frame, to every pilot's CGA art and be the
    shipped form's bytes exactly. A pilot whose faction pattern is not its
    CGA ground (KRAG and VANCE are hand-placed) takes its map alone, where
    that is its art. -> the side data."""
    ids = by_id()

    def bad(store):
        t = tables_of(art, store)
        out = {}
        for pid, p in ids.items():
            o = struct.unpack_from("<H", t, RRF_OFF + RRF_HEAD + 2 * pid)[0]
            try:
                rfa_check(t, o, p, "cga", "the DERIVED CGA store")
            except FaceError as e:
                out[pid] = e
        return out
    side, _r, _m = cga_side()
    miss = bad(cga_derive(stores[2], art, side))
    if miss:
        alt, _r, _m = cga_side({pid: False for pid in miss})
        miss2 = bad(cga_derive(stores[2], art, alt))
        off = {pid: False for pid in miss if pid not in miss2}
        side, _r, _m = cga_side(off)
        miss = bad(cga_derive(stores[2], art, side))
    if miss:
        raise FaceError("%s - THE CGA DERIVATION (REGULUS-SPEC 21.8.2): a pilot's "
                        "ground must be the pixels of its role 4-connected to the "
                        "portrait's top row or a side column, and no body pixel of "
                        "that role may touch them; fix the art" % list(miss.values())[0])
    if cga_derive(stores[2], art, side) != stores[1]:
        raise FaceError("the DERIVED CGA store decodes to the art but is not the "
                        "shipped form's bytes (REGULUS-SPEC 21.8.2)")
    return side


def tables_of(art, store):
    """TABLES as the door leaves it: the ART at 0, the store at RRF_OFF."""
    t = bytearray(RRF_OFF + len(store))
    t[:len(art)] = art
    t[RRF_OFF:] = store
    return t


def rfa_check(b, off, p, adp, who):
    """An RFA at TABLES offset `off` decodes, frame by frame, to p's art."""
    A = ADP[adp]
    nb, H, planes, nov = b[off:off + 4]
    boff = struct.unpack_from("<H", b, off + 4)[0]
    recs = [struct.unpack_from("<BBBBH", b, off + 22 + 6 * j) for j in range(nov)]
    ppb, bpp = A["ppb"], A["bpp"]
    phase = A["at"][p.side][0] % ppb
    for fi, f in enumerate(FRAMES):
        scr = {}

        def put(o, b0, y0, obn, h):
            for pl in range(planes):
                for y in range(h):
                    for bb in range(obn):
                        v = b[o + (pl * h + y) * obn + bb]
                        for q in range(ppb):
                            sx = (b0 + bb) * ppb + q
                            if planes == 4:
                                bit = (v >> (7 - q)) & 1
                                old = scr.get((sx, y0 + y), 0)
                                scr[(sx, y0 + y)] = (old & ~(1 << pl)) | (bit << pl)
                            else:
                                scr[(sx, y0 + y)] = (v >> (8 - bpp * (q + 1))) & ((1 << bpp) - 1)
        put(boff, 0, 0, nb, H)
        for j in (b[off + 6 + 2 * fi], b[off + 7 + 2 * fi]):
            b0, y, obn, h, o = recs[j]
            put(o, b0, y, obn, h)
        W = SIZE[A["grid"]][0]
        got = [[scr[(x + phase, y)] for x in range(W)] for y in range(H)]
        if got != frame_pixels(p, adp, f):
            raise FaceError("%s: %s %s %s does not decode to its art" % (who, p.name, adp, f))
    return nb * H * planes


def art_check(b, stores=None):
    """A second reader of REGULUS.ART and the pilot stores: every pilot's
    every frame decodes to its art out of TABLES as the door leaves it, every
    comm candidate names a cell of every voice whose pool's lines fit the
    message line. -> the lines read."""
    import rrfac
    assert b[:4] == b"RRA\x01" and struct.unpack_from("<H", b, 4)[0] == len(b)
    import rricons
    io = struct.unpack_from("<H", b, 44)[0]             # (the item icons, RRA_ICONS)
    if b[io:io + len(rricons.table())] != rricons.table():
        raise FaceError("REGULUS.ART: the item icons are not rricons.py's")
    if any(struct.unpack_from("<6H", b, 8)) or any(struct.unpack_from("<6H", b, 32)):
        raise FaceError("REGULUS.ART: RRA_DIR and RRA_LARGE are retired (0): the store holds the portraits")
    ids = by_id()
    if stores is None:
        stores = [store_file(adp, b) for adp in ART_ADP]
    for k, adp in enumerate(ART_ADP):
        s = stores[k]
        if s[:4] != b"RRF\x01" or struct.unpack_from("<H", s, 4)[0] != len(s) or \
                s[6] != k or s[7] != rrfac.P_N + 1:
            raise FaceError("the %s pilot store: not 'RRF', 1, its size, adapter, ids" % adp)
        t = tables_of(b, s)
        blank = struct.unpack_from("<H", b, 20 + 2 * k)[0]
        if b[blank:blank + len(art_blank(adp))] != art_blank(adp):
            raise FaceError("REGULUS.ART: %s's BLANK is not its dark panel" % adp)
        if struct.unpack_from("<H", t, RRF_OFF + RRF_HEAD)[0] != struct.unpack_from("<H", b, 26 + 2 * k)[0]:
            raise FaceError("the %s pilot store: nobody (id 0) is not the BLANK PORTRAIT" % adp)
        for pid, p in ids.items():
            off = struct.unpack_from("<H", t, RRF_OFF + RRF_HEAD + 2 * pid)[0]
            if not RRF_OFF <= off < len(t):
                raise FaceError("the %s pilot store: pilot %d outside it" % (adp, pid))
            rfa_check(t, off, p, adp, "the %s pilot store" % adp)
    cpos = struct.unpack_from("<H", b, 6)[0]
    vpos = struct.unpack_from("<H", b, 46)[0]
    nv = rrfac.P_N + 2
    c = comms()
    voices = [None] + [voice_of(i) for i in range(1, rrfac.P_N + 1)] + ["COMPUTER"]
    n = 0
    for vi in range(nv):
        vat = struct.unpack_from("<H", b, vpos + 2 * vi)[0]
        for ti, trig in enumerate(TRIGGERS):
            pool = struct.unpack_from("<H", b, vat + 2 * ti)[0]
            q = pool + 1
            got = []
            for _ in range(b[pool]):
                ln = b[q]
                got.append(b[q + 1:q + 1 + ln].decode("ascii"))
                q += 1 + ln
            want = [] if voices[vi] is None else [x for tr, x in c[voices[vi]] if tr == trig]
            if got != want:
                raise FaceError("REGULUS.ART: voice %s %s reads %r" % (voices[vi], trig, got))
            for t_ in got:
                assert 0 < len(t_) <= MSG_CELLS and all(32 <= ord(ch_) < 96 for ch_ in t_), t_
            n += len(got)
    for code, (name, cands) in enumerate(COMM_MAP):
        lo = struct.unpack_from("<H", b, cpos + 2 * code)[0]
        if b[lo] != len(cands):
            raise FaceError("REGULUS.ART: comm %s has %d candidates" % (name, b[lo]))
        for k, (spk, trig, ch) in enumerate(cands):
            s, chb, cell = struct.unpack_from("<BBH", b, lo + 1 + 4 * k)
            if (s, chb, cell) != (spk, ch & 255, 2 * TRIGGERS.index(trig)):
                raise FaceError("REGULUS.ART: comm %s candidate %d" % (name, k))
    return n


def sizes(ps):
    rows = []
    for p in ps:
        for adp in ADP:
            asset, bdata, ovs = build_asset(p, adp)
            hdr = 28 + 8 * len(ovs)
            raw = len(asset)
            packed = hdr + len(rle(bdata)) + sum(len(rle(o[5])) for o in ovs)
            rows.append((p.name, adp, len(bdata), sum(len(o[5]) for o in ovs), len(ovs), hdr, raw, packed))
    return rows


# =====================================================================
# pictures (stdlib PNG)
# =====================================================================
def to_rgb(adp, img):
    pal = HERC_RGB if adp == "herc" else CGA_RGB if adp == "cga" else DAC_RGB
    return [[pal[v] for v in row] for row in img]


def write_png(path, rgb):
    h, w = len(rgb), len(rgb[0])
    raw = b"".join(b"\x00" + bytes(v for px in rgb[y] for v in px) for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def zoom(rgb, sx, sy):
    return [[px for px in row for _ in range(sx)] for row in rgb for _ in range(sy)]


def canvas(w, h, c=(40, 40, 48)):
    return [[c] * w for _ in range(h)]


def paste(dst, src, x, y):
    for yy, row in enumerate(src):
        dst[y + yy][x:x + len(row)] = row


# the aspect a portrait is SEEN at: 320x200 pixels are 1.2 times as tall as
# wide on a 4:3 tube, Hercules' 720x348 about 1.55. Zooms that show it:
VIEWZOOM = {"lo": (5, 6), "herc": (4, 6)}


def contact_sheet(p):
    """Every frame on every adapter: a row at 1x, a row at 4x, and a row at
    the screen's own aspect (5x6 for 320x200, 4x6 for Hercules)."""
    pad = 8
    strips = []
    for adp in ("p16", "cga", "herc"):
        g = ADP[adp]["grid"]
        W, H = SIZE[g]
        for zx, zy in ((1, 1), (4, 4), VIEWZOOM[g]):
            row = [zoom(to_rgb(adp, frame_pixels(p, adp, f)), zx, zy) for f in FRAMES]
            strips.append(row)
    width = max(sum(len(im[0]) + pad for im in s) for s in strips) + pad
    height = sum(len(s[0]) + pad for s in strips) + pad
    cv = canvas(width, height)
    y = pad
    for s in strips:
        x = pad
        for im in s:
            paste(cv, im, x, y)
            x += len(im[0]) + pad
        y += len(s[0]) + pad
    return cv


def emit(outdir):
    os.makedirs(outdir, exist_ok=True)
    for p in pilots():
        for adp in ADP:
            asset, _b, _o = build_asset(p, adp)
            with open(os.path.join(outdir, "%s.%s" % (p.name, adp)), "wb") as f:
                f.write(asset)


def pngs(outdir):
    os.makedirs(outdir, exist_ok=True)
    for p in pilots():
        write_png(os.path.join(outdir, "sheet-%s.png" % p.name.lower()), contact_sheet(p))


def selfcheck():
    ps = pilots()
    if not ps:
        raise FaceError("no pilots under %s" % SRCDIR)
    for p in ps:
        for adp in ADP:
            asset, bdata, ovs = build_asset(p, adp)
            again, _b, _o = build_asset(p, adp)
            if asset != again:
                raise FaceError("%s %s: not deterministic" % (p.name, adp))
            for k, f in enumerate(FRAMES):
                if unpack_frame(asset, k) != frame_pixels(p, adp, f):
                    raise FaceError("%s %s %s: the asset does not decode to the art" % (p.name, adp, f))
            for blk in [bdata] + [o[5] for o in ovs]:
                if unrle(rle(blk)) != blk:
                    raise FaceError("%s %s: RLE does not round-trip" % (p.name, adp))
    c = comms()
    art = art_file()
    if art != art_file():
        raise FaceError("REGULUS.ART: not deterministic")
    stores = [store_file(adp, art) for adp in ART_ADP]
    na = art_check(art, stores)
    print("rrface: REGULUS.ART %d bytes, %d lines in %d voices read back out of it"
          % (len(art), na, len(c)))
    print("rrface: THE PILOT STORE %s bytes (%s), every pilot's every frame "
          "decoding out of TABLES" % (" / ".join(str(len(x)) for x in stores),
                                      " / ".join(ART_ADP)))
    print("rrface: %d pilots, %d frames x %d adapters each decode to their art; "
          "%d comm lines in %d voices fit the %d-cell line"
          % (len(ps), len(FRAMES), len(ADP), sum(len(v) for v in c.values()), len(c), MSG_CELLS))


# =====================================================================
# mock-ups (PIL): portraits over the shortened OWN/TGT bars, and GIFs
# =====================================================================
def mock(outdir, shots, taunt):
    from PIL import Image
    import rrpanel
    glyphs = rrpanel.font()
    os.makedirs(outdir, exist_ok=True)
    ps = pilots()
    you = [p for p in ps if p.side == 0][0]
    foe = [p for p in ps if p.side == 1][0]

    def img_of(adp, p, frame):
        rgb = to_rgb(adp, frame_pixels(p, adp, frame))
        im = Image.new("RGB", (len(rgb[0]), len(rgb)))
        im.putdata([px for row in rgb for px in row])
        return im

    def text(im, x, y, s, fg, bg):
        for k, ch in enumerate(s):
            o = ord(ch.upper())
            gl = glyphs.get(o if 32 <= o < 96 else 63, [0] * 8)
            for r in range(8):
                for q in range(8):
                    im.putpixel((x + k * 8 + q, y + r), fg if gl[r] >> (7 - q) & 1 else bg)

    for key, path in shots.items():
        src = Image.open(path).convert("RGB")
        if key in ("vga", "cga"):
            sx, sy = src.size[0] // 320, src.size[1] // 200
            im = src.resize((320, 200), Image.NEAREST) if (sx, sy) != (1, 1) else src.copy()
            adp = "p16" if key == "vga" else "cga"
            pal = DAC_RGB if adp == "p16" else CGA_RGB
            panel = im.getpixel((2, 60)) if adp == "p16" else None
            for side, p in ((0, you), (1, foe)):
                px, py = ADP[adp]["at"][side]
                # the panel under the portrait and its frame: rows 20..52
                x0 = px - 2
                for y in range(20, 53):
                    for x in range(x0, x0 + 28):
                        if adp == "p16":
                            im.putpixel((x, y), panel)
                        else:   # CGA's frame2: cyan dither, from the panel's own pixels
                            im.putpixel((x, y), im.getpixel((x, 70 + (y & 3))))
                # a sunken well round the portrait, and the gauges' new top
                for x in range(px - 1, px + 25):
                    im.putpixel((x, py - 1), pal[0])
                    im.putpixel((x, py + 28), pal[3] if adp == "cga" else pal[15])
                for y in range(py - 1, py + 29):
                    im.putpixel((px - 1, y), pal[0])
                    im.putpixel((px + 24, y), pal[3] if adp == "cga" else pal[15])
                im.paste(img_of(adp, p, "talka" if side == 1 else "neutral"), (px, py))
                for k in range(2):           # the gauge wells' new top edge, row 53
                    gx = (4 if side == 0 else 292) + k * 12
                    for x in range(gx - 1, gx + 9):
                        im.putpixel((x, 53), pal[0])
            msg = taunt.center(20)
            text(im, 32 + 128 - 80, 137 + 6, msg, pal[15] if adp == "p16" else pal[3], pal[0])
            im1 = im
            big = im.resize((960, 720), Image.NEAREST)
            im1.save(os.path.join(outdir, "mock-%s-1x.png" % key))
            big.save(os.path.join(outdir, "mock-%s.png" % key))
        else:
            # MartyPC's Hercules capture starts 16 pixels into the card's
            # row (its view rim is at 119, the card's at 135): DX moves the
            # card's coordinates onto the capture
            DX = -16
            im = src.crop((0, 0, 720, 348)).copy()
            tile = im.crop((56 + DX, 120, 64 + DX, 124))
            for side, p in ((0, you), (1, foe)):
                px, py = ADP["herc"]["at"][side]
                px += DX
                # cover the panel's inside from under the label well to row 167
                xa, xb = ((12, 124) if side == 0 else (596, 708))
                for y in range(119, 168):
                    for x in range(xa + DX, xb + DX):
                        im.putpixel((x, y), tile.getpixel(((x - DX) & 7, (y - 120) & 3)))
                for x in range(px - 2, px + 50):
                    im.putpixel((x, py - 2), (0, 0, 0))
                    im.putpixel((x, py + 45), (255, 255, 255))
                for y in range(py - 2, py + 46):
                    im.putpixel((px - 2, y), (0, 0, 0))
                    im.putpixel((px + 49, y), (255, 255, 255))
                for y in (py - 1, py + 44):
                    for x in range(px - 1, px + 49):
                        im.putpixel((x, y), (0, 0, 0))
                for y in range(py - 1, py + 45):
                    im.putpixel((px - 1, y), (0, 0, 0))
                    im.putpixel((px + 48, y), (0, 0, 0))
                im.paste(img_of("herc", p, "talka" if side == 1 else "neutral"), (px, py))
                # the gauge wells' new top edge
                bx = (16 if side == 0 else 720 - 16 - 104) + DX
                for k in range(2):
                    gx = bx + 8 + k * 56
                    for x in range(gx - 4, gx + 28):
                        im.putpixel((x, 168), (255, 255, 255))
                        im.putpixel((x, 169), (0, 0, 0))
            msg = taunt.center(20)
            text(im, 136 + 224 - 80 + DX, 16 + 208 + 16 + 4 + 3, msg, (255, 255, 255), (0, 0, 0))
            im.save(os.path.join(outdir, "mock-herc-1x.png"))
            im.resize((1440, 1080), Image.NEAREST).save(os.path.join(outdir, "mock-herc.png"))

    # 2 fps animations: a pilot on the three adapters side by side, at the
    # screen's aspect
    seq = ["neutral", "neutral", "left", "neutral", "right", "blink", "neutral",
           "talka", "talkb", "talka", "talkb", "neutral", "grimace", "grimace",
           "neutral", "taunt", "taunt", "blink"]
    for p in ps:
        frames = []
        for f in seq:
            cv = Image.new("RGB", (5 * 24 * 2 + 4 * 48 + 40, 6 * 44 + 20), (40, 40, 48))
            x = 10
            for adp in ("p16", "cga", "herc"):
                g = ADP[adp]["grid"]
                zx, zy = VIEWZOOM[g]
                W, H = SIZE[g]
                cv.paste(img_of(adp, p, f).resize((W * zx, H * zy), Image.NEAREST), (x, 10))
                x += W * zx + 10
            frames.append(cv)
        frames[0].save(os.path.join(outdir, "anim-%s.gif" % p.name.lower()), save_all=True,
                       append_images=frames[1:], duration=500, loop=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--png", metavar="DIR")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--sizes", action="store_true")
    ap.add_argument("--mock", metavar="DIR")
    ap.add_argument("--shot", action="append", default=[], metavar="ADP=PNG")
    ap.add_argument("--taunt", default="YOUR CARGO OR YOUR LIFE"[:20])
    ap.add_argument("--art", metavar="FILE")
    ap.add_argument("--store", metavar="DIR", help="with --art: the three PILOT "
                    "STOREs (rrfst0..2.bin: Hercules, CGA, mode 0Dh), rrpstore.inc "
                    "and rrcgd.inc (the CGA derivation's side data, 21.8.2: rrfst1 "
                    "is the derivation's reference and is not shipped)")
    a = ap.parse_args()
    try:
        if a.art:
            art = art_file()
            stores = [store_file(adp, art) for adp in ART_ADP]
            art_check(art, stores)
            cside = cga_check(art, stores)          # (REGULUS-SPEC 21.8.2)
            outs = [(a.art, art)]
            if a.store:
                for k, s_ in enumerate(stores):
                    outs.append((os.path.join(a.store, "rrfst%d.bin" % k), s_))
                outs.append((os.path.join(a.store, "rrcgd.inc"), cga_side_inc(cside)))
                big = max(len(s_) for s_ in stores)
                outs.append((os.path.join(a.store, "rrpstore.inc"), (
                    "; GENERATED by tools/rrface.py --store (REGULUS-SPEC 21.8): never edit,\n"
                    "; never commit. THE PILOT STORE, TABLES past RRF_OFF: the largest\n"
                    "; adapter's (%s) rounded up to a KB.\n"
                    "RR_PSTORE_KB equ %d ; %d bytes\n" % (" / ".join(str(len(x)) for x in stores),
                                                         (big + 1023) // 1024, big)).encode()))
            for path, data in outs:
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                if os.path.exists(path) and open(path, "rb").read() == data:
                    continue                # (unchanged: nothing reassembles)
                with open(path + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(path + ".tmp", path)
            print("rrface: %s, %d bytes%s" % (a.art, len(art), "; the pilot stores %s"
                  % " / ".join(str(len(x)) for x in stores) if a.store else ""))
        if a.selfcheck:
            selfcheck()
        if a.emit:
            emit(a.emit)
        if a.png:
            pngs(a.png)
        if a.sizes:
            print("pilot      adapter  base  overlays(n)  header  asset  asset+RLE")
            for name, adp, b, o, n, h, raw, packed in sizes(pilots()):
                print("%-10s %-7s %5d  %5d (%2d)    %4d   %5d  %5d" % (name, adp, b, o, n, h, raw, packed))
        if a.mock:
            mock(a.mock, dict(s.split("=", 1) for s in a.shot), a.taunt)
    except FaceError as e:
        print("rrface: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
