"""LexiBay chart, compass roses and letter tiles. Build with tools/parlor_art.py."""
from string import ascii_uppercase

from PIL import Image, ImageDraw
from os88font import parse


def chart(kind, aim, mono):
    # The centre rose and each outer rose award the same bonus.
    dark = 0 if mono else 1
    water = (0, 0, 0) if mono else (1, 3, 1)
    foam = 255 if mono else 11
    gold = 255 if mono else 14
    image = Image.new('L', (32, 20), dark)
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 30, 18), fill=water[kind], outline=255 if mono else 9)
    if kind == 2:
        for pts, color in [
                ([(15, 0), (19, 8), (30, 10), (19, 12), (15, 18), (11, 12),
                  (1, 10), (11, 8)], gold),
                ([(7, 2), (15, 6), (23, 2), (20, 10), (23, 16), (15, 13),
                  (7, 16), (10, 10)], 255 if mono else 6)]:
            d.polygon(pts, fill=color)
        d.ellipse((11, 6, 19, 14), fill=dark, outline=gold)
        d.rectangle((14, 8, 16, 11), fill=gold)
    elif kind == 1:
        for x in (7, 15):
            d.line((x, 10, x+2, 8, x+5, 10, x+8, 8), fill=foam)
    if aim:
        d.rectangle((0, 0, 30, 18), fill=gold, outline=dark)
        if aim == 1:
            path = [(7, 8), (16, 8), (16, 4), (24, 10), (16, 16), (16, 12), (7, 12)]
        else:
            path = [(13, 4), (17, 4), (17, 10), (23, 10), (15, 16), (7, 10), (13, 10)]
        d.polygon(path, fill=dark)
        if kind == 2:
            for x in (3, 27):
                d.line((x, 4, x, 16), fill=dark)
    return image


def piece(char, glyph, mono):
    shade, face, light, ink = (0, 255, 255, 0) if mono else (6, 14, 15, 0)
    image = Image.new('L', (32, 20))
    d = ImageDraw.Draw(image)
    d.rectangle((1, 0, 30, 18), fill=shade)
    d.rectangle((1, 0, 29, 17), fill=light)
    d.rectangle((3, 2, 29, 17), fill=face)
    for j, row in enumerate(glyph):
        for i in range(8):
            if row & (128 >> i):
                x, y = 5+i*2, 2+j*2
                d.rectangle((x,y,x+1,y+1), fill=ink)
    # Five scanlines, each doubled for the CGA form.
    digit = ('26227' if char in 'AEIOU' else
             '55711' if char in 'JQXZ' else '71747')
    for j, value in enumerate(digit):
        for i in range(3):
            if int(value) & (4 >> i):
                x, y = 22+2*i, 6+2*j
                d.rectangle((x,y,x+1,y+1), fill=ink)
    return image


def action(text, glyphs, mono):
    image = Image.new('L', (64, 24))
    d = ImageDraw.Draw(image)
    fg, bg = (255, 0) if mono else (15, 4)
    d.rectangle((2, 0, 61, 22), outline=fg, fill=bg)
    for j, c in enumerate(text):
        for y, bits in enumerate(glyphs[ord(c)]):
            for x in range(8):
                if bits & (128 >> x):
                    xx = 32 - len(text)*4 + 8*j + x
                    d.line((xx,4+2*y,xx,5+2*y), fill=fg)
    return image


def sprites():
    # ids 0..8 water x direction, 9..34 letters, 35 slot, 36 pennant,
    # 37..38 tray ends. The pennant fits both a chosen and a tentative tile.
    font = parse('fonts/tallx.f8')
    for aim in range(3):
        for kind in range(3):
            yield tuple(chart(kind, aim, m) for m in (False, True))
    for c in ascii_uppercase:
        yield tuple(piece(c, font[ord(c)], m) for m in (False, True))
    yield Image.new('L', (32, 20), 1), Image.new('L', (32, 20))
    mark = Image.new('L', (32, 2))
    d = ImageDraw.Draw(mark)
    for x in range(2, 31, 6):
        d.rectangle((x, 0, x+3, 1), fill=12)
    yield mark, mark.point(lambda p: 255 if p else 0)
    for text in ('Undo', 'Trade'):
        yield tuple(action(text, font, m) for m in (False, True))
