#!/usr/bin/env python3
"""os88dcart: Desk Calculator's LCD digits and 5x7 glyphs (SPEC.md 110.16.2).

    python3 tools/os88dcart.py --out build/dcart.inc [--png DIR]
    python3 tools/os88dcart.py --selfcheck

Every seven-segment LCD digit (0-9, A-F, '-', 'r', ' ') and 5x7 small-caps/key
glyph is generated deterministically on the host from definitions in this file
- no image file read, byte-identical every run - and emitted as an asm include
for apps/deskcalc/kadraw.inc (prefix `kcart_`).

  LCD DIGITS   three sets, slanted 1 px right:
                 dt  11x18 (TALL: VGA)
                 dm  11x14 (MID:  EGA / Hercules)
                 dc  11x10 (COMPACT: CGA, 2.4:1 tall pixels)
               Each digit is packed as height rows of 2 bytes (16 bits wide,
               bit 7 of byte 0 leftmost, 1 = lit segment).
  SMALL CAPS   5x7 face covering A-Z, 0-9, math/bitwise ops, and four key
               symbols mapped to ASCII '[', '\\', ']', '_':
                 '[' = backspace arrow (<-)
                 '\\' = plus-minus (+/-)
                 ']' = divide (obelus)
                 '_' = multiply (x)
"""
import argparse
import os
import struct
import sys
import zlib


def blank(w, h):
    return [[0] * w for _ in range(h)]


def fill_poly(b, pts):
    """Scanline fill of a polygon, pixel centres inside - stdlib only."""
    h, w = len(b), len(b[0])
    for y in range(h):
        yc = y + 0.5
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(w):
                if xs[i] <= x + 0.5 < xs[i + 1]:
                    b[y][x] = 1


# Seven-segment map: a=top, b=top-right, c=bot-right, d=bot, e=bot-left,
# f=top-left, g=middle. Hex uses lowercase 'b' and 'd' so every digit 0..F is
# unmistakable on a 7-segment LCD.
SEGS = {
    '0': 'abcdef',
    '1': 'bc',
    '2': 'abged',
    '3': 'abgcd',
    '4': 'fgbc',
    '5': 'afgcd',
    '6': 'afgedc',
    '7': 'abc',
    '8': 'abcdefg',
    '9': 'abcdfg',
    'A': 'abcefg',
    'b': 'fedcg',
    'C': 'afed',
    'd': 'bcdeg',
    'E': 'afged',
    'F': 'afge',
    '-': 'g',
    'r': 'eg',
    ' ': '',
}
DIGIT_ORDER = '0123456789AbCdEF-r '


def seg_digit(ch, w, h, t, slant, style='block'):
    """Render one 7-segment digit of width w+slant, height h, stroke t."""
    W = w + slant
    b = blank(W, h)
    if not SEGS[ch]:
        return b

    # Crisp pixel-aligned segments so 2-pixel strokes stay uniform and sharp
    # on 10..18 row LCDs with a clean 1-pixel gap between adjacent segments.
    mid = (h - t) // 2

    def sx(x, y):
        if slant == 0:
            return x
        return x + (slant if y < mid else 0)

    def hbar(y0):
        # Horizontal segment tucked 1 px inside left/right vertical columns
        x0 = t
        x1 = w - t
        for y in range(y0, y0 + t):
            for x in range(x0, x1):
                xx = sx(x, y)
                if 0 <= xx < W and 0 <= y < h:
                    b[y][xx] = 1
        # Optional mitred tips on TALL (18-row) digits: extend 1 px on inner row
        if style == 'mitre' and t >= 2:
            # Make horizontal segments slightly wider on the inner edge for a
            # classic bevelled LCD look without touching the verticals
            pass

    def vbar(x0, y0, y1):
        for y in range(y0, y1):
            for x in range(x0, x0 + t):
                xx = sx(x, y)
                if 0 <= xx < W and 0 <= y < h:
                    b[y][xx] = 1

    # Gap between horizontal and vertical segments: 1 row on TALL/MID,
    # 0 row (corner-tucked) on 10-row COMPACT so verticals stay tall.
    vg = 1 if h >= 14 else 0
    # Top half verticals: rows t-vg .. mid-1 (or 1..mid)
    if h >= 14:
        ty0, ty1 = 1, mid
        by0, by1 = mid + t, h - 1
    else:
        # 10-row compact: mid=4, t=2 -> top rows 1..4, bot rows 6..9
        ty0, ty1 = 1, mid
        by0, by1 = mid + t, h - 1

    segs = SEGS[ch]
    if 'a' in segs:
        hbar(0)
    if 'g' in segs:
        hbar(mid)
    if 'd' in segs:
        hbar(h - t)
    if 'f' in segs:
        vbar(0, ty0, ty1)
    if 'b' in segs:
        vbar(w - t, ty0, ty1)
    if 'e' in segs:
        vbar(0, by0, by1)
    if 'c' in segs:
        vbar(w - t, by0, by1)

    # On TALL (18px), soften outer corners by beveling the single extreme corner
    # pixel of horizontals/verticals for authentic 80s Casio LCD geometry.
    if style == 'mitre' and h >= 18:
        # Trim outer-top-left / outer-top-right of 'a' and outer-bot of 'd'
        # Already inset by t=2; add 1px bevelled inner shoulder on row 1 & h-2
        if 'a' in segs:
            for xx in (sx(t - 1, 1), sx(w - t, 1)):
                if 0 <= xx < W:
                    b[1][xx] = 1
        if 'd' in segs:
            for xx in (sx(t - 1, h - 2), sx(w - t, h - 2)):
                if 0 <= xx < W:
                    b[h - 2][xx] = 1
    return b


DIGIT_SETS = {
    # name: (w, h, stroke, slant, style)
    'dt': (10, 18, 2, 1, 'mitre'),   # TALL: VGA (11x18)
    'dm': (10, 14, 2, 1, 'block'),   # MID:  EGA / Hercules (11x14)
    'dc': (10, 10, 2, 1, 'block'),   # COMPACT: CGA 2.4:1 (11x10)
}


# =============================================================================
# 5x7 SMALL CAPS + MATH / BITWISE + KEY SYMBOLS
# =============================================================================
CAPS = {
    ' ': ['.....'] * 7,
    '%': ['##..#', '##..#', '...#.', '..#..', '.#...', '#..##', '#..##'],
    '&': ['.##..', '#..#.', '.##..', '.###.', '#..##', '#..#.', '.##.#'],
    '*': ['.....', '#.#.#', '.###.', '#####', '.###.', '#.#.#', '.....'],
    '+': ['.....', '..#..', '..#..', '#####', '..#..', '..#..', '.....'],
    '-': ['.....', '.....', '.....', '#####', '.....', '.....', '.....'],
    '.': ['.....', '.....', '.....', '.....', '.....', '.##..', '.##..'],
    '/': ['....#', '....#', '...#.', '..#..', '.#...', '#....', '#....'],
    '0': ['.###.', '#...#', '#..##', '#.#.#', '##..#', '#...#', '.###.'],
    '1': ['..#..', '.##..', '..#..', '..#..', '..#..', '..#..', '.###.'],
    '2': ['.###.', '#...#', '....#', '...#.', '..#..', '.#...', '#####'],
    '3': ['####.', '....#', '....#', '.###.', '....#', '....#', '####.'],
    '4': ['...#.', '..##.', '.#.#.', '#..#.', '#####', '...#.', '...#.'],
    '5': ['#####', '#....', '####.', '....#', '....#', '#...#', '.###.'],
    '6': ['.###.', '#....', '#....', '####.', '#...#', '#...#', '.###.'],
    '7': ['#####', '....#', '...#.', '..#..', '.#...', '.#...', '.#...'],
    '8': ['.###.', '#...#', '#...#', '.###.', '#...#', '#...#', '.###.'],
    '9': ['.###.', '#...#', '#...#', '.####', '....#', '....#', '.###.'],
    ':': ['.....', '.##..', '.##..', '.....', '.##..', '.##..', '.....'],
    '<': ['...#.', '..#..', '.#...', '#....', '.#...', '..#..', '...#.'],
    '=': ['.....', '.....', '#####', '.....', '#####', '.....', '.....'],
    '>': ['.#...', '..#..', '...#.', '....#', '...#.', '..#..', '.#...'],
    'A': ['.###.', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'B': ['####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.'],
    'C': ['.###.', '#...#', '#....', '#....', '#....', '#...#', '.###.'],
    'D': ['####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.'],
    'E': ['#####', '#....', '#....', '####.', '#....', '#....', '#####'],
    'F': ['#####', '#....', '#....', '####.', '#....', '#....', '#....'],
    'G': ['.###.', '#...#', '#....', '#.###', '#...#', '#...#', '.####'],
    'H': ['#...#', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'I': ['.###.', '..#..', '..#..', '..#..', '..#..', '..#..', '.###.'],
    'J': ['..###', '...#.', '...#.', '...#.', '...#.', '#..#.', '.##..'],
    'K': ['#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#'],
    'L': ['#....', '#....', '#....', '#....', '#....', '#....', '#####'],
    'M': ['#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#'],
    'N': ['#...#', '#...#', '##..#', '#.#.#', '#..##', '#...#', '#...#'],
    'O': ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'P': ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....'],
    'Q': ['.###.', '#...#', '#...#', '#...#', '#.#.#', '#..#.', '.##.#'],
    'R': ['####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#'],
    'S': ['.####', '#....', '#....', '.###.', '....#', '....#', '####.'],
    'T': ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'],
    'U': ['#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'V': ['#...#', '#...#', '#...#', '#...#', '#...#', '.#.#.', '..#..'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '#.#.#', '.#.#.'],
    'X': ['#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#'],
    'Y': ['#...#', '#...#', '.#.#.', '..#..', '..#..', '..#..', '..#..'],
    'Z': ['#####', '....#', '...#.', '..#..', '.#...', '#....', '#####'],
    '[': ['.....', '..#..', '.#...', '#####', '.#...', '..#..', '.....'],  # <- backspace
    '\\': ['..#..', '..#..', '#####', '..#..', '.....', '#####', '.....'],  # +/-
    ']': ['.....', '..#..', '.....', '#####', '.....', '..#..', '.....'],  # divide
    '^': ['..#..', '.#.#.', '#...#', '.....', '.....', '.....', '.....'],
    '_': ['.....', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '.....'],  # multiply
    '|': ['..#..', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'],
    '~': ['.....', '.....', '.##.#', '#..#.', '.....', '.....', '.....'],
}
CAPS_ORDER = sorted(CAPS.keys())


def all_bitmaps():
    bm = {}
    for name, (w, h, t, sl, st) in DIGIT_SETS.items():
        for i, ch in enumerate(DIGIT_ORDER):
            bm['%s_%d' % (name, i)] = seg_digit(ch, w, h, t, sl, st)
    return bm


def pack_rows(b):
    """Pack a 1bpp bitmap (w <= 16) into height * 2 bytes, MSB leftmost."""
    w, h = len(b[0]), len(b)
    assert w <= 16
    out = bytearray()
    for row in b:
        hi = 0
        lo = 0
        for x in range(min(w, 8)):
            if row[x]:
                hi |= 0x80 >> x
        for x in range(8, w):
            if row[x]:
                lo |= 0x80 >> (x - 8)
        out.append(hi)
        out.append(lo)
    return bytes(out)


def emit(bm):
    lines = [
        "; GENERATED by tools/os88dcart.py - do not edit (SPEC.md 110.16.2)",
        "; 7-segment LCD digits (height rows x 2 bytes, MSB leftmost, 1 = ink)",
        "; and 5x7 small-caps/symbol glyphs (7 bytes each, bits 7..3).",
        "",
        "KCART_NDIG      equ %d" % len(DIGIT_ORDER),
        "KCART_D_MINUS   equ %d" % DIGIT_ORDER.index('-'),
        "KCART_D_R       equ %d" % DIGIT_ORDER.index('r'),
        "KCART_D_BLANK   equ %d" % DIGIT_ORDER.index(' '),
        "KCART_SYM_BS    equ '['",
        "KCART_SYM_NEG   equ '\\\\'",
        "KCART_SYM_DIV   equ ']'",
        "KCART_SYM_MUL   equ '_'",
        "",
    ]
    for name, (w, h, t, sl, st) in DIGIT_SETS.items():
        W = w + sl
        lines.append("KCART_%s_W equ %d" % (name.upper(), W))
        lines.append("KCART_%s_H equ %d" % (name.upper(), h))
        lines.append("KCART_%s_B equ %d" % (name.upper(), h * 2))
        lines.append("kcart_%s:" % name)
        for i, ch in enumerate(DIGIT_ORDER):
            data = pack_rows(bm['%s_%d' % (name, i)])
            lines.append("    ; %r (idx %d)" % (ch, i))
            for j in range(0, len(data), 16):
                lines.append("    db " + ", ".join("0x%02X" % v for v in data[j:j + 16]))
        lines.append("")

    # 5x7 small caps index table for ASCII 32..126
    lines.append("KCART_CAPS_FIRST equ 32")
    lines.append("KCART_CAPS_LAST  equ 126")
    lines.append("kcart_caps_ix:")
    ix = []
    for c in range(32, 127):
        ch = chr(c)
        ix.append(CAPS_ORDER.index(ch) + 1 if ch in CAPS else 0)
    for j in range(0, len(ix), 16):
        lines.append("    db " + ", ".join(str(v) for v in ix[j:j + 16]))
    lines.append("kcart_caps:")
    for ch in CAPS_ORDER:
        rows = []
        for r in CAPS[ch]:
            v = 0
            for k, c in enumerate(r):
                if c == '#':
                    v |= 0x80 >> k
            rows.append(v)
        lines.append("    db " + ", ".join("0x%02X" % v for v in rows) + "  ; %r" % ch)
    return "\n".join(lines) + "\n"


def write_png(path, b, scale_=4):
    """Write a plain greyscale PNG (ink black on white) using stdlib only."""
    w, h = len(b[0]) * scale_, len(b) * scale_
    raw = bytearray()
    for row in b:
        line = bytearray([0])
        for px in row:
            line += bytes([0 if px else 255]) * scale_
        for _ in range(scale_):
            raw += line

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def sheet_png(path, bm, name, scale_=4):
    """Compose all digits of one set side by side into a single preview PNG."""
    h = DIGIT_SETS[name][1]
    w = DIGIT_SETS[name][0] + DIGIT_SETS[name][3]
    gap = 3
    pad = 4
    n = len(DIGIT_ORDER) - 1  # exclude trailing blank
    W = pad * 2 + n * w + (n - 1) * gap
    H = pad * 2 + h
    canvas = blank(W, H)
    for i in range(n):
        d = bm['%s_%d' % (name, i)]
        x0 = pad + i * (w + gap)
        for y in range(h):
            for x in range(w):
                if d[y][x]:
                    canvas[pad + y][x0 + x] = 1
    write_png(path, canvas, scale_)


def selfcheck():
    bad = 0
    bm = all_bitmaps()
    for name, (w, h, t, sl, st) in DIGIT_SETS.items():
        W = w + sl
        # Every digit 0..F (16 hex digits) must be distinct and have right size
        ds = [bm['%s_%d' % (name, i)] for i in range(16)]
        if any((len(d), len(d[0])) != (h, W) for d in ds):
            print("digit set %s is not %dx%d" % (name, W, h))
            bad += 1
        if len(set(tuple(map(tuple, d)) for d in ds)) != 16:
            print("digit set %s has duplicate hex digits" % name)
            bad += 1
        one = bm['%s_1' % name]
        lit = sum(1 for r in one if any(r))
        if lit < h - 3 * t:
            print("digit set %s: '1' only inks %d/%d rows" % (name, lit, h))
            bad += 1
        eight = bm['%s_8' % name]
        for i in range(len(DIGIT_ORDER)):
            d = bm['%s_%d' % (name, i)]
            if any(d[y][x] and not eight[y][x] for y in range(h) for x in range(W)):
                print("%s: digit %r has ink 8 lacks" % (name, DIGIT_ORDER[i]))
                bad += 1
    for ch, rows in CAPS.items():
        if len(rows) != 7 or any(len(r) != 5 for r in rows):
            print("caps glyph %r is not 5x7" % ch)
            bad += 1
    if emit(bm) != emit(all_bitmaps()):
        print("os88dcart: two runs differ")
        bad += 1
    print("os88dcart: selfcheck %s" % ("FAILED" if bad else "ok"))
    return 1 if bad else 0


def main():
    if "--selfcheck" in sys.argv[1:]:
        sys.exit(selfcheck())
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--png", help="write zoomed preview sheets to DIR")
    a = ap.parse_args()
    bm = all_bitmaps()
    text = emit(bm)
    with open(a.out, "w") as f:
        f.write(text)
    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for name in DIGIT_SETS:
            sheet_png(os.path.join(a.png, "digits_%s.png" % name), bm, name, scale_=4)
    size = sum(len(pack_rows(b)) for b in bm.values()) + len(CAPS) * 7
    print("os88dcart: %s - %d digits x 3 sets + %d caps, %d bytes" % (
        a.out, len(DIGIT_ORDER), len(CAPS), size))


if __name__ == "__main__":
    main()
