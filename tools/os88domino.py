#!/usr/bin/env python3
"""Cuban Dominoes' pictures (SPEC.md 152.3).

  python3 tools/os88domino.py build OUTDIR    the package's parts (make does this)
  python3 tools/os88domino.py convert         apps/domino/art/*.png -> art/native/
                                              (Pillow; run by hand, commit the result)

`build` is standard library only. It rasterises the tiles, pips, arrows and
racks from shapes in square units, once for each adapter's pixel shape, and
packs them behind the directory of words that is the adapter's whole layout.
"""
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'apps/domino/art'
NATIVE = ART / 'native'

BLACK, FELT, IVORY, TAN, GOLD, WHITE, WOOD, NAVY = range(8)
VGA_FIXED = [(0, 0, 0), (8, 72, 52), (252, 232, 196), (180, 120, 64),
             (252, 204, 32), (255, 255, 255), (132, 60, 24), (20, 28, 72),
             # ...and the street's teal, leaves, flowers, sign and sky
             (64, 176, 156), (92, 140, 40), (232, 68, 120), (184, 16, 16), (48, 168, 236)]
EGA_FIXED = [(0, 0, 0), (0, 85, 0), (255, 255, 170), (170, 85, 0),
             (255, 255, 85), (255, 255, 255), (85, 0, 0), (0, 0, 85)]
LIT = {IVORY, GOLD, WHITE}              # the slots a 1bpp screen lights

# ya: a pixel's height over its width. The rest are the DL_* words of dm.h.
SCREENS = {
    'vga': dict(W=80, H=480, PL=4, FH=13, CH=24, HH=32, COLS=26, X0=1, Y0=134,
                SCH=104, BANDY=104, BANDH=16, HANDX=15, HANDY=391, MARKY=458, MARKH=3,
                STATY=464, STATH=16, BACKH=26, RAILH=4, RX=(56, 30, 4),
                CUP=(3, 392, 8, 56), CIG=(68, 392, 10, 60), ROWS=308, ya=1.0),
    'ega': dict(W=80, H=350, PL=4, FH=13, CH=18, HH=24, COLS=26, X0=1, Y0=89,
                SCH=66, BANDY=66, BANDH=13, HANDX=15, HANDY=282, MARKY=332, MARKH=2,
                STATY=336, STATH=14, BACKH=20, RAILH=3, RX=(56, 30, 4),
                CUP=(3, 284, 8, 42), CIG=(68, 284, 10, 46), ROWS=216, ya=1.371),
    'herc': dict(W=90, H=348, PL=1, FH=13, CH=16, HH=21, COLS=28, X0=3, Y0=115,
                 SCH=92, BANDY=92, BANDH=14, HANDX=20, HANDY=286, MARKY=330, MARKH=2,
                 STATY=334, STATH=14, BACKH=24, RAILH=3, RX=(64, 35, 6),
                 CUP=(5, 288, 9, 40), CIG=(75, 288, 11, 42), ROWS=230, ya=1.552),
    'cga': dict(W=80, H=200, PL=1, FH=8, CH=11, HH=13, COLS=26, X0=1, Y0=45,
                SCH=30, BANDY=30, BANDH=9, HANDX=15, HANDY=163, MARKY=190, MARKH=1,
                STATY=191, STATH=9, BACKH=12, RAILH=2, RX=(58, 38, 18),
                CUP=(3, 163, 8, 26), CIG=(68, 163, 10, 26), ROWS=134, ya=2.4),
}
PASSES = {'vga': (0, 4, 2, 6, 1, 5, 3, 7), 'ega': (0, 4, 2, 6, 1, 5, 3, 7),
          'herc': (0, 2, 1, 3), 'cga': (0, 1)}      # the title's rows, interlaced
CARDS = ('one', 'friends', 'cable')                 # the window's pictures, 136 wide
DESK = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170),
        (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255), (85, 255, 85),
        (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]


# --- PNG, palettised, no library ---------------------------------------------
def png_write(path, w, h, px, pal):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    raw = b''.join(b'\0' + bytes(px[y * w:(y + 1) * w]) for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
                     + chunk(b'PLTE', b''.join(bytes(c) for c in pal))
                     + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def png_read(path):
    """-> w, h, bytes of indices, palette. Only what png_write wrote."""
    d = path.read_bytes()
    at, idat, pal, w, h = 8, b'', [], 0, 0
    while at < len(d):
        n, t = struct.unpack('>I4s', d[at:at + 8])
        b = d[at + 8:at + 8 + n]
        if t == b'IHDR':
            w, h, depth, kind, _, _, lace = struct.unpack('>IIBBBBB', b)
            if (depth, kind, lace) != (8, 3, 0):
                sys.exit(f'{path}: remake it with `os88domino.py convert`')
        elif t == b'PLTE':
            pal = [tuple(b[i:i + 3]) for i in range(0, n, 3)]
        elif t == b'IDAT':
            idat += b
        at += 12 + n
    raw = zlib.decompress(idat)
    out = bytearray()
    for y in range(h):
        row = raw[y * (w + 1):(y + 1) * (w + 1)]
        if row[0]:
            sys.exit(f'{path}: a filtered row; remake it with `os88domino.py convert`')
        out += row[1:]
    return w, h, bytes(out), pal


# --- shapes -------------------------------------------------------------------
class Shape:
    """A picture w x h pixels drawn in square units: x in pixels, y in pixels
    times ya. Coverage is sampled 4 x 4 and decided at one half."""

    def __init__(self, w, h, ya, ground):
        self.w, self.h, self.ya = w, h, ya
        self.px = bytearray([ground]) * (w * h)

    def paint(self, colour, inside):
        for y in range(self.h):
            for x in range(self.w):
                n = sum(inside(x + (i + .5) / 4, (y + (j + .5) / 4) * self.ya)
                        for i in range(4) for j in range(4))
                if n >= 8:
                    self.px[y * self.w + x] = colour

    def rows(self, y1, y2, x1, x2, colour):
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                if 0 <= x < self.w and 0 <= y < self.h:
                    self.px[y * self.w + x] = colour


PIPS = {0: '', 1: 'e', 2: 'ai', 3: 'aei', 4: 'acgi', 5: 'acegi',
        6: 'adgcfi', 7: 'adgcfie', 8: 'abcdfghi', 9: 'abcdefghi'}


def pips(s, n, x0, y0, side_w, side_h, upright, colour=BLACK):
    """n pips in a box of whole pixels, all one stamp on whole pixels so that
    they match. 6, 7 and 8 have a direction: an upright half stands them in
    two columns and a lying half turns them."""
    pw = max(3, round(side_w * .2))
    ph = max(2, round(pw / s.ya))
    if ph == 2 and side_h < 12:
        pw = 3
    gx, gy = (side_w - 3 * pw) / 4, (side_h - 3 * ph) / 4
    for c in PIPS[n]:
        i = 'abcdefghi'.index(c)
        col, row = i % 3, i // 3
        if not upright:
            col, row = row, 2 - col
        x = x0 + int(gx + col * (pw + gx) + .5)
        y = y0 + int(gy + row * (ph + gy) + .5)
        for j in range(ph):
            cut = 1 if ph >= 3 and pw >= (5 if ph == 3 else 4) and j in (0, ph - 1) else 0
            if ph >= 6 and j in (0, ph - 1):
                cut = 2
            s.rows(y + j, y + j, x + cut, x + pw - 1 - cut, colour)


def half(side, n, w, h, ya, mono, ground=FELT):
    """One half of a tile. side is where its OUTER end is: L, R, T or B. The
    other end carries the dividing line."""
    s = Shape(w, h, ya, ground)
    x1, y1, x2, y2 = 0, 0, w - 1, h - 1         # the body, open at the join
    if side in 'LR':
        y2 = h - 2 if h > 14 else h - 1
        if side == 'L':
            x1 = 1
        else:
            x2 = w - 2
    else:
        x1, x2 = 1, w - 2
        if side == 'T':
            y1 = 1 if h > 14 else 0
        else:
            y2 = h - 2 if h > 14 else h - 1
    s.rows(y1, y2, x1, x2, IVORY)
    if not mono:                                # a thick edge below and right
        t = max(1, round(2 / ya))
        if side != 'T':
            s.rows(y2 - t + 1, y2, x1, x2, TAN)
        if side != 'L':
            s.rows(y1, y2, x2, x2, TAN)
        if side in 'LT' or side == 'R':
            s.rows(y1, y1, x1, x2, WHITE) if side != 'B' else None
    edge = BLACK
    for (cx, cy, on) in ((x1, y1, side in 'LT'), (x2, y1, side in 'RT'),
                         (x1, y2, side in 'LB'), (x2, y2, side in 'RB')):
        if on:
            s.rows(cy, cy, cx, cx, ground)
    if side == 'L':
        s.rows(y1 + 1, y2 - 1, w - 1, w - 1, edge)
    elif side == 'R':
        pass
    elif side == 'T':
        s.rows(h - 1, h - 1, x1 + 2, x2 - 2, edge)
    if mono and side == 'R':
        pass
    bx, by, bw, bh = x1, y1, x2 - x1 + 1, y2 - y1 + 1
    if not mono and side != 'T':
        bh -= max(1, round(2 / ya))
    pips(s, n, bx, by, bw, bh, side in 'TB')
    # the brass pin on the join: each half draws its own half of it
    if not mono and w >= 24:
        pin = max(1, round((2 if w > 24 else 1) / ya))
        if side == 'L':
            s.rows(h // 2 - pin, h // 2 + pin - 1, w - 2, w - 1, GOLD)
        elif side == 'R':
            s.rows(h // 2 - pin, h // 2 + pin - 1, 0, 1, GOLD)
        elif side == 'T':
            s.rows(h - pin, h - 1, w // 2 - 2, w // 2 + 1, GOLD)
        else:
            s.rows(0, pin - 1, w // 2 - 2, w // 2 + 1, GOLD)
    return s


def back(h, ya, mono):
    s = Shape(16, h, ya, NAVY)
    s.rows(0, h - 1, 0, 14, WHITE if mono else NAVY)
    s.rows(0, h - 1, 15, 15, BLACK)
    s.rows(0, 0, 0, 14, WHITE if mono else TAN)
    if mono:
        s.rows(1, h - 1, 1, 13, BLACK)
        for y in range(2, h - 1, 2):
            for x in range(3, 12, 2):
                s.rows(y, y, x + (y // 2 & 1), x + (y // 2 & 1), WHITE)
    else:
        s.rows(0, h - 1, 0, 0, TAN)
        m = h // 2
        k = max(1, round(3 / ya))
        for d in range(-k, k + 1):
            r = round((k - abs(d)) * ya)
            s.rows(m + d, m + d, 7 - r, 7 + r, GOLD)
        s.rows(m, m, 7, 7, NAVY)
    return s


def arrow(direction, colour, w, h, ya):
    s = Shape(w, h, ya, FELT)
    cx, cy = w / 2, h * ya / 2
    r = min(w, h * ya) * .36

    def inside(x, y):
        dx, dy = x - cx, y - cy
        for _ in range(direction):              # turn back to "right"
            dx, dy = dy, -dx
        return -r * .8 <= dx <= r and abs(dy) <= (r - dx) * .62
    s.paint(colour, inside)
    return s


# --- packing --------------------------------------------------------------------
def planar(w, h, px, planes):
    """Whole planes one after another: bit n of a slot is plane n, or the slot
    looked up in LIT on a 1bpp screen."""
    out = bytearray()
    for p in range(planes):
        for y in range(h):
            for x in range(0, w, 8):
                v = 0
                for i in range(8):
                    c = px[y * w + x + i]
                    v = v << 1 | (c >> p & 1 if planes > 1 else c in LIT)
                out.append(v)
    return bytes(out)


EXTRA = {                               # 0x7f.. : 8 columns, drawn on 13 rows
    0x7f: '........ ........ ........ ...##... ...##... ........ ...##... ...##... ..###... .##..... .##..##. ..####.. ........',
    0x80: '........ .##.##.. #.##.... ........ .####... .##..#.. .##..#.. .##..#.. .##..#.. .##..#.. ........ ........ ........',
    0x81: '........ ........ ........ ...#.... ..##.... .####### ####### .####### ..##.... ...#.... ........ ........ ........',
    0x82: '........ ........ ........ ...#.... ...##... ######.. #######. ######.. ...##... ...#.... ........ ........ ........',
    0x83: '........ ........ ...#.... ..###... .#####.. #######. ..###... ..###... ..###... ..###... ........ ........ ........',
    0x84: '........ ........ ..###... ..###... ..###... ..###... #######. .#####.. ..###... ...#.... ........ ........ ........',
}


def font(rows):
    """32..126 of WIN16's Terminal (LGPL, apps/win16/fonts/trm12.txt) with a
    plain zero, one row down in 13, then EXTRA. An 8-row font leaves 32..126
    blank: the program copies the system's."""
    out = bytearray(0x85 * rows - 32 * rows)
    if rows == 13:
        cur, n = None, 0
        for line in (ROOT / 'apps/win16/fonts/trm12.txt').read_text().splitlines():
            if line.startswith('char '):
                cur, n = int(line.split()[1]), 0
            elif cur and line and set(line) <= set('#.'):
                out[(cur - 32) * rows + n + 1] = sum(0x80 >> x for x, c in enumerate(line[:8]) if c == '#')
                n += 1
        for y in range(3, 9):           # its zero has a stroke: two sides
            out[(ord('0') - 32) * rows + y] = 0xCC
    for code, art in EXTRA.items():
        g = art.split()
        if rows == 8:
            g = g[2:10]
        for y in range(rows):
            out[(code - 32) * rows + y] = sum(0x80 >> i for i, c in enumerate(g[y][:8]) if c == '#')
    return bytes(out)


def art_part(name):
    k = SCREENS[name]
    mono, ya, planes = k['PL'] == 1, k['ya'], k['PL']
    body, at = bytearray(), {}

    def put(key, data):
        at[key] = 84 + len(body)
        body.extend(data)

    def native(what, w, h):
        pw, ph, px, pal = png_read(NATIVE / f'{name}-{what}.png')
        if (pw, ph) != (w, h):
            sys.exit(f'{name}-{what}.png is {pw}x{ph}, the layout wants {w}x{h}: run convert')
        return planar(w, h, px, planes), pal
    scene, pal = native('scene', k['W'] * 8, k['SCH'])
    put('SCENE', scene)
    put('HALF', b''.join(planar(24, k['CH'], half(s, n, 24, k['CH'], ya, mono).px, planes)
                         for s in 'LRTB' for n in range(10)))
    put('HAND', b''.join(planar(32, k['HH'], half(s, n, 32, k['HH'], ya, mono).px, planes)
                         for s in 'TB' for n in range(10)))
    put('BACK', planar(16, k['BACKH'], back(k['BACKH'], ya, mono).px, planes))
    put('ARROW', b''.join(planar(24, k['CH'], arrow(d, c, 24, k['CH'], ya).px, planes)
                          for c in (WHITE, GOLD) for d in range(4)))
    put('CUP', native('cup', k['CUP'][2] * 8, k['CUP'][3])[0])
    put('CIG', native('cigar', k['CIG'][2] * 8, k['CIG'][3])[0])
    put('FONT', font(k['FH']))
    if name == 'vga':
        put('PAL', bytes(v >> 2 for c in pal[:16] for v in c))
    elif name == 'ega':
        put('PAL', bytes(ega_reg(c) for c in pal[:16]) + b'\0')     # + overscan
    else:
        at['PAL'] = 0
    words = [0x4d44, k['W'], k['H'], planes, k['FH'], k['CH'], k['HH'], k['COLS'], k['X0'],
             k['Y0'], k['SCH'], k['BANDY'], k['BANDH'], k['HANDX'], k['HANDY'], k['MARKY'],
             k['MARKH'], k['STATY'], k['STATH'], k['BACKH'], k['RAILH'], *k['RX'],
             *k['CUP'], *k['CIG']]
    words += [at[x] for x in ('SCENE', 'HALF', 'HAND', 'BACK', 'ARROW', 'CUP', 'CIG', 'FONT', 'PAL')]
    words.append(k['ROWS'])
    assert len(words) == 42
    out = struct.pack('<42H', *words) + bytes(body)
    assert len(out) < 65000, (name, len(out))
    return out


def ega_reg(c):
    """(r, g, b) of 0/85/170/255 -> the rgbRGB a palette register takes."""
    v = 0
    for i, x in enumerate(c):
        n = x // 85
        v |= (n >> 1) << (2 - i) | (n & 1) << (5 - i)
    return v


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    for name, k in SCREENS.items():
        (out / f'DM{name.upper()}.BIN').write_bytes(art_part(name))
        w, h, px, _ = png_read(NATIVE / f'{name}-title.png')
        px = bytearray(px)
        for y in range(k['ROWS'], h):               # the menu's ground is plain
            px[y * w + 128:(y + 1) * w - 128] = bytes([FELT]) * (w - 256)
        for i, first in enumerate(PASSES[name]):
            rows = range(first, h, len(PASSES[name]))
            (out / f'DT{name.upper()}{i}.BIN').write_bytes(
                planar(w, len(rows), b''.join(px[y * w:(y + 1) * w] for y in rows), k['PL']))
    for part, rows, planes in (('DWCOL', (64,), 4), ('DWBW', (64, 32), 1)):
        d = b''
        for h in rows:
            for c in CARDS:
                pw, ph, px, _ = png_read(NATIVE / f'{"col" if planes > 1 else "bw"}{h}-{c}.png')
                assert (pw, ph) == (136, h)
                d += planar(pw, ph, px, planes)
        (out / f'{part}.BIN').write_bytes(d)


# --- convert: the generated sources -> native pictures ------------------------------
def convert():
    import numpy as np
    from PIL import Image
    NATIVE.mkdir(exist_ok=True)

    def grab(src, w, h, box=None, mode='RGB'):
        im = Image.open(ART / f'{src}.png').convert(mode)
        if box:
            im = im.crop(box)
        return im.resize((w, h), Image.LANCZOS)

    def strip(src, w, h, ya, mode, low):
        """The widest crop of the panorama with the strip's true shape, `low`
        of the way down the spare height."""
        im = Image.open(ART / f'{src}.png')
        sw, sh = im.size
        need = h * ya / w * sw
        if need <= sh:
            y = (sh - need) * low
            return grab(src, w, h, (0, round(y), sw, round(y + need)), mode)
        cut = sh / (h * ya / w)
        x = (sw - cut) / 2
        return grab(src, w, h, (round(x), 0, round(x + cut), sh), mode)

    def free_colours(samples, fixed, n, allowed=None):
        """k-means with the fixed slots held."""
        x = samples.astype(float)
        rng = np.random.default_rng(9)
        c = np.vstack([np.array(fixed, float)] + [x[rng.integers(len(x))][None] for _ in range(n)])
        for i in range(len(fixed), len(c)):     # start each where the error is
            d = ((x[:, None] - c[None, :i]) ** 2).sum(2).min(1)
            c[i] = x[rng.choice(len(x), p=d / d.sum())]
        for _ in range(40):
            who = ((x[:, None] - c[None]) ** 2).sum(2).argmin(1)
            for i in range(len(fixed), len(c)):
                if (who == i).any():
                    c[i] = x[who == i].mean(0)
        if allowed is None:
            return [tuple(int(v) for v in np.clip(np.round(q), 0, 255)) for q in c]
        pal = list(fixed)
        while len(pal) < 16:                    # the card's colour that helps most
            p = np.array(pal, float)
            d = ((x[:, None] - p[None]) ** 2).sum(2).min(1)
            gain = [(np.maximum(d - ((x - np.array(a, float)) ** 2).sum(1), 0).sum(), a)
                    for a in allowed if a not in pal]
            pal.append(max(gain)[1])
        return pal

    def dither(im, pal, amount):
        a = np.asarray(im, float).copy()
        p = np.array(pal, float)
        h, w, _ = a.shape
        out = bytearray(w * h)
        for y in range(h):
            xs = range(w) if y % 2 == 0 else range(w - 1, -1, -1)
            s = 1 if y % 2 == 0 else -1
            for x in xs:
                v = a[y, x]
                i = int(((p - v) ** 2).sum(1).argmin())
                out[y * w + x] = i
                e = (v - p[i]) * amount
                if 0 <= x + s < w:
                    a[y, x + s] += e * 7 / 16
                if y + 1 < h:
                    if 0 <= x - s < w:
                        a[y + 1, x - s] += e * 3 / 16
                    a[y + 1, x] += e * 5 / 16
                    if 0 <= x + s < w:
                        a[y + 1, x + s] += e / 16
        return out

    props = Image.open(ART / 'props.png').convert('RGB')
    pw, ph = props.size

    def prop(name, which, k, ya):
        """One prop, trimmed of its flat ground and fitted to its box."""
        src = Image.open(ART / f'{name}.png').convert('RGB')
        sw, sh = src.size
        side = src.crop((0, 0, sw // 2, sh) if which == 'CUP' else (sw // 2, 0, sw, sh))
        a = np.asarray(side, int)
        on = (abs(a - a[2, 2]).sum(2) > 60)
        ys, xs = np.where(on.any(1))[0], np.where(on.any(0))[0]
        side = side.crop((xs[0], ys[0], xs[-1] + 1, ys[-1] + 1))
        ground = tuple(int(v) for v in a[2, 2])
        bw, bh = k[which][2] * 8, k[which][3]
        f = min(bw / side.width, bh * ya / side.height)
        nw, nh = max(1, int(side.width * f)), max(1, int(side.height * f / ya))
        out = Image.new('RGB', (bw, bh), ground)
        out.paste(side.resize((nw, nh), Image.LANCZOS), ((bw - nw) // 2, bh - nh))
        return out, ground

    ega_all = [(r, g, b) for r in (0, 85, 170, 255) for g in (0, 85, 170, 255) for b in (0, 85, 170, 255)]
    for name, k in SCREENS.items():
        W, H, ya = k['W'] * 8, k['H'], k['ya']
        if k['PL'] == 4:
            scene = strip('scene', W, k['SCH'], ya, 'RGB', .62)
            title = grab('title', W, H)
            fixed = VGA_FIXED if name == 'vga' else EGA_FIXED
            pick = np.vstack([np.asarray(scene).reshape(-1, 3)[::11],
                              np.asarray(title)[:H * 3 // 5].reshape(-1, 3)[::37]])
            pal = free_colours(pick, fixed, 16 - len(fixed), None if name == 'vga' else ega_all)
            amount = .7
            png_write(NATIVE / f'{name}-scene.png', W, k['SCH'], dither(scene, pal, amount), pal)
            t = np.asarray(title, int).copy()   # the felt flat, so the menu joins it
            far = abs(t - np.array((8, 72, 52))).sum(2) < 75
            far[:H * 3 // 5] = False
            t[far] = pal[FELT]
            png_write(NATIVE / f'{name}-title.png', W, H, dither(t, pal, amount), pal)
            for which, n in (('CUP', 'cup'), ('CIG', 'cigar')):
                im, ground = prop('props', which, k, ya)
                a = np.asarray(im, int).copy()
                a[abs(a - np.array(ground)).sum(2) < 24] = pal[FELT]
                png_write(NATIVE / f'{name}-{n}.png', *im.size, dither(a, pal, .5), pal)
        else:
            pal = [(0, 0, 0)] * 5 + [(255, 255, 255)] + [(0, 0, 0)] * 10

            def ink(im, cut=128):
                return bytearray(WHITE if v >= cut else BLACK for v in np.asarray(im.convert('L')).reshape(-1))
            png_write(NATIVE / f'{name}-scene.png', W, k['SCH'],
                      ink(strip('mscene', W, k['SCH'], ya, 'L', .75)), pal)
            png_write(NATIVE / f'{name}-title.png', W, H, ink(grab('mtitle', W, H, None, 'L')), pal)
            for which, n in (('CUP', 'cup'), ('CIG', 'cigar')):
                im, _ = prop('mprops', which, k, ya)
                png_write(NATIVE / f'{name}-{n}.png', *im.size, ink(im, 110), pal)
        print(name, pal)
    for c in CARDS:
        png_write(NATIVE / f'col64-{c}.png', 136, 64, dither(grab(f'w-{c}', 136, 64), DESK, .4), DESK)
        bw = [(0, 0, 0)] * 5 + [(255, 255, 255)] + [(0, 0, 0)] * 10
        for h in (64, 32):
            png_write(NATIVE / f'bw{h}-{c}.png', 136, h, bytearray(
                WHITE if v > 140 else BLACK for v in np.asarray(grab(f'mw-{c}', 136, h, None, 'L')).reshape(-1)), bw)


if __name__ == '__main__':
    if sys.argv[1:2] == ['build'] and len(sys.argv) == 3:
        build(Path(sys.argv[2]))
    elif sys.argv[1:] == ['convert']:
        convert()
    else:
        sys.exit(__doc__)
