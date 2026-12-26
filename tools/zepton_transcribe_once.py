#!/usr/bin/env python3
"""ONE-OFF: turn the ZEPTON cart (a PICO-8 game by REZ) into committed tables.

    python3 -I tools/zepton_transcribe_once.py <zepton.p8> [out.inc]

make never runs this. apps/zepton/art/cart.inc is the committed result, and
apps/zepton/art/README.md says where the cart came from. Everything the game
shows or plays comes from the cart: sprite sheet, height maps, fog ramps,
ship, effects and songs. The sine and sky tables are its arithmetic.
"""
import math
import sys
from pathlib import Path


def db(out, label, data, per=32):
    out.append(label + ':')
    data = list(data)
    for i in range(0, len(data), per):
        out.append('    db ' + ','.join(str(v & 255) for v in data[i:i + per]))


def dw(out, label, data, per=16):
    out.append(label + ':')
    data = list(data)
    for i in range(0, len(data), per):
        out.append('    dw ' + ','.join(str(v & 65535) for v in data[i:i + per]))


def section(lines, name):
    start = lines.index('__%s__' % name) + 1
    end = start
    while end < len(lines) and not lines[end].startswith('__'):
        end += 1
    return lines[start:end]


def sky():
    """game()'s six bands and their scan lines, as one colour a world row."""
    col = {}

    def band(a, b, c):
        a, b = math.floor(a), math.floor(b)
        for y in range(min(a, b), max(a, b) + 1):
            col[y] = c
    y2, h, c = 4.0, 2.0, 1
    # The cart's loop runs from 0 over a table from 1: the first band has no
    # colour of its own, and the second hides it.
    for c in (15, 15, 14, 13, 5, 1):
        band(y2, y2 - h - 1, c)
        band(y2 + 2, y2 + 2, c)
        y2 -= h
        h *= 1.5
    band(-64, y2, 1)
    col[3], col[4], col[5] = 7, 12, 13
    return [col[y] for y in range(-64, 6)]


def rectangles(pixels):
    """Cover a sprite's pixels with one-colour rectangles, row by row."""
    high, wide = len(pixels), len(pixels[0])
    left = [[bool(c) for c in row] for row in pixels]
    out = []
    for y in range(high):
        for x in range(wide):
            if not left[y][x]:
                continue
            c, x1, y1 = pixels[y][x], x, y
            while x1 + 1 < wide and left[y][x1 + 1] and pixels[y][x1 + 1] == c:
                x1 += 1
            while y1 + 1 < high and all(left[y1 + 1][i] and pixels[y1 + 1][i] == c
                                        for i in range(x, x1 + 1)):
                y1 += 1
            for j in range(y, y1 + 1):
                left[j][x:x1 + 1] = [False] * (x1 + 1 - x)
            out.append((c, x, y, x1, y1))
    return out


def main():
    lines = Path(sys.argv[1]).read_bytes().decode('latin1').replace('\r', '').split('\n')
    dest = Path(sys.argv[2] if len(sys.argv) > 2 else
                Path(__file__).resolve().parents[1] / 'apps/zepton/art/cart.inc')
    gfx = [line.ljust(128, '0') for line in section(lines, 'gfx')]
    assert len(gfx) == 96, len(gfx)

    def sget(x, y):
        return int(gfx[y][x], 16)
    out = ['; Generated once by tools/zepton_transcribe_once.py from the ZEPTON cart',
           '; (a PICO-8 game by REZ). See README.md in this folder. Do not edit.']
    # The 128x96 sheet, two pixels a byte, left pixel in the high nibble.
    db(out, 'gfx', [int(row[i:i + 2], 16) for row in gfx for i in range(0, 128, 2)], 64)
    db(out, 'sky_col', sky())
    # dt()'s fog: the farthest rows remap through sheet columns 96..100.
    db(out, 'fog_map', [sget(96 + k, 80 + c) for k in range(5) for c in range(16)], 16)
    # 16*sin over 192 steps in 8.8: every period in voxel() divides 192.
    dw(out, 'sin192', [round(4096 * math.sin(2 * math.pi * k / 192)) for k in range(192)])
    dw(out, 'cos40', [round(4096 * math.cos(2 * math.pi * 3 * j / 40)) for j in range(40)])
    dw(out, 'sin_q', [round(16384 * math.sin(math.pi / 2 * k / 256)) for k in range(257)])
    # _init()'s ship: x and z in half units, y, colour, in drawing order.
    ship = []
    for k in range(2):
        for j in range(7):
            for i in range(7):
                c = sget(8 * k + i, j + 16)
                if c:
                    ship.append((2 * i - 7, -(k + 1), 2 * j - 7, c))
    out.append('; Sprite 42, the sun, as rectangles: colour, x0, y0, x1, y1.')
    sun = rectangles([[sget(80 + x, 16 + y) for x in range(32)] for y in range(16)])
    out.append('SUN_N equ %d' % len(sun))
    db(out, 'sun_rects', [v for r in sun for v in r], 20)
    out.append('SHIP_N equ %d' % len(ship))
    db(out, 'ship', [v for part in ship for v in part], 16)
    # 1/(cz+sz-v.z)*f in 4.12 for the seven ship planes.
    dw(out, 'ship_zf', [round(4096 * 128 / (38 - (j - 3.5))) for j in range(7)])
    # Effects: speed, loop start, loop end, 0, then 32 words
    # pitch | wave<<6 | volume<<9 | effect<<12.
    sfx = section(lines, 'sfx')
    songs = [m.split() for m in section(lines, 'music') if m.strip()][:12]
    used = 1 + max(int(m[1][i:i + 2], 16) & 63 for m in songs for i in range(0, 8, 2))
    out.append('SFX_N equ %d' % used)
    out.append('sfx_data:')
    for n in range(used):
        s = sfx[n]
        head = [int(s[i:i + 2], 16) for i in range(2, 8, 2)]
        out.append('    db %d,%d,%d,0 ; %d' % (*head, n))
        words = []
        for i in range(8, 168, 5):
            p, w, v, e = int(s[i:i + 2], 16), int(s[i + 2], 16), int(s[i + 3], 16), int(s[i + 4], 16)
            assert p < 64 and w < 8 and v < 8 and e < 8
            words.append(p | w << 6 | v << 9 | e << 12)
        out.append('    dw ' + ','.join(map(str, words)))
    db(out, 'music_data', [v for flags, chans in songs
                           for v in [int(flags, 16)] + [int(chans[i:i + 2], 16) for i in range(0, 8, 2)]], 5)
    dw(out, 'pitch_hz', [round(440 * 2 ** ((p - 33) / 12)) for p in range(64)])
    dest.write_text('\n'.join(out) + '\n')
    print(dest, len(ship), 'ship voxels', used, 'effects')


main()
