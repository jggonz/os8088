#!/usr/bin/env python3
"""Pack native EGA planes and two monochrome bands for the Parlor games."""
from pathlib import Path
import runpy
import sys
from PIL import Image, ImageDraw, ImageOps
import os88font

GAMES = ('lexical', 'checkers', 'starhop', 'reefline', 'hangman', 'mahjong')
TITLES = ('LEXICAL', 'CHECKERS', 'STAR HOP', 'REEF LINE', 'HANGMAN', 'MAHJONG')
EGA = [(0,0,0), (0,0,170), (0,170,0), (0,170,170), (170,0,0), (170,0,170),
       (170,85,0), (170,170,170), (85,85,85), (85,85,255), (85,255,85),
       (85,255,255), (255,85,85), (255,85,255), (255,255,85), (255,255,255)]


def banner(i):
    # Frame the scene with a double rule and a two-storey letterpress title.
    art = Image.open('docs/parlor/scenes.png').convert('RGB')
    w, h = art.width // 2, art.height // 3
    x, y = w * (i % 2), h * (i // 2)
    image = art.crop((x+2, y+2, x+w-2, y+h-2)).resize((188,100), Image.Resampling.LANCZOS)
    palette = Image.new('P', (1,1))
    palette.putpalette(bytes(v for col in EGA for v in col))
    color = Image.new('L', (192,132))
    mono = Image.new('L', color.size)
    pixels = image.quantize(palette=palette, dither=Image.Dither.NONE)
    color.paste(Image.frombytes('L', image.size, pixels.tobytes()), (2,30))
    mono.paste(ImageOps.autocontrast(image.convert('L')).convert('1'), (2,30))
    glyph = os88font.parse('fonts/tallx.f8')
    for tile, bg, fg, rim in ((color,(1,4,1,3,6,4)[i],(15,14,14,15,15,14)[i],7),
                               (mono,0,255,255)):
        d = ImageDraw.Draw(tile)
        d.rectangle((0,0,191,131),outline=rim)
        d.rectangle((2,2,189,27),fill=bg)
        left = 96 - 8*len(TITLES[i])
        for j, c in enumerate(TITLES[i]):
            for dy, bits in enumerate(glyph[ord(c)]):
                for dx in range(8):
                    if bits & 128 >> dx:
                        xx = left + 16*j + dx*2
                        yy = 8 + dy*2
                        d.rectangle((xx, yy, xx+1, yy+1),fill=fg)
        for cx in (10, 181):
            d.polygon([(cx,8),(cx+5,14),(cx,21),(cx-5,14)], fill=fg)
    return color, mono


def pack(c, m):
    w, h = c.size
    assert w%8 == h%2 == 0 and m.size == c.size and 0 < w <= 352 and 0 < h <= 256
    assert c.mode in ('P','L') and max(c.tobytes()) < 16
    c = Image.frombytes('L', c.size, c.tobytes())
    planes = [c.point([255 if x & bit else 0 for x in range(256)], '1').tobytes()
              for bit in (1,2,4,8)]
    mono = m.convert('1',dither=Image.Dither.NONE).tobytes()
    short = b''.join(mono[r*w//8:(r+1)*w//8] for r in range(0,h,2))
    return b''.join(planes) + mono + short


def build(key, out):
    i = GAMES.index(key)
    # Wide boards reserve the unused banner slot in the sprite table.
    wide = key in ('lexical', 'checkers', 'starhop', 'reefline', 'hangman')
    pictures = [] if wide else [banner(i)]
    mod = Path('apps/parlor',key+'.py')
    pictures.extend(runpy.run_path(str(mod))['sprites']())
    table = []
    words = {
        'starhop': ('Jump', 'Move', 'Pick', 'Done', 'Back', 'Wait', 'New'),
        'reefline': ('Drop', 'Next', 'New'),
        'hangman': ('Guess', 'Next', 'New', 'Set', 'Solve'),
    }.get(key)
    if words:
        table.append(f'_rail_buttons: dw {len(pictures)}')
        pictures.extend(runpy.run_path('apps/parlor/railbuttons.py')['actions'](words))
    table.append('_pictures:')
    if key == "hangman":
        table.append("    dw _hm_tile, 16, 16, 32")
    elif wide:
        table.append('    times 4 dw 0')
    data = bytearray()
    for number, (color, mono) in enumerate(pictures):
        w,h = color.size
        table.append(f'    dw parlor_bits+{len(data)}, {w}, {h}, {w*h//8}')
        pixels = pack(color,mono)
        if key == 'hangman' and 3 <= number <= 28:
            # A-Z share the key background. hmtype.inc tints the two masks
            # just before stamping the key, word slot or miss indicator.
            assert (w,h) == (16,16)
            pixels = pixels[128:]
        data.extend(pixels)
    print(f'{key}: {len(pictures)} sprites, {len(data)} bytes')
    out = Path(out)
    (out/(key+'.art')).write_bytes(data)
    table.extend(['parlor_bits:', f'    incbin "{key}.art"'])
    (out/(key+'.art.inc')).write_text('\n'.join(table)+'\n')
    glyphs = os88font.parse('fonts/tallx.f8')
    initial = Image.frombytes('1',(8,8),bytes(glyphs[ord(TITLES[i][0])]))
    icon = initial.resize((16,16),Image.Resampling.NEAREST)
    rows = '    times 16 dw 0xffff\n    db ' + ','.join(map(str,icon.tobytes())) + '\n'
    (out/(key+'.icon.inc')).write_text(rows)


if __name__ == '__main__':
    build(*sys.argv[1:])
