"""Mahjong face stamps. Keep distinguishing strokes on even scanlines."""
from PIL import Image, ImageDraw

# Circle and bamboo counts share the same nine-point engraving grid.
PIPS = ("4", "17", "048", "0268", "02468", "023568", "0124568",
        "01235678", "012345678")

# Each row of a character is a five-bit mask. The number suit has a
# common red wan, short enough to leave room for its blue numeral.
NUMERALS = ((0, 0, 31, 0, 0), (14, 0, 0, 0, 31), (31, 0, 14, 0, 31),
            (31, 21, 21, 17, 31), (31, 8, 30, 10, 31), (4, 31, 0, 10, 17),
            (8, 31, 8, 9, 7), (10, 10, 10, 17, 17), (8, 30, 10, 10, 19))
WINDS = ((31, 16, 16, 30, 16, 16, 31), (15, 16, 16, 14, 1, 1, 30),
         (17, 17, 17, 21, 21, 21, 10), (17, 25, 25, 21, 19, 19, 17))


def glyph(d, rows, x, y, ink, scale=2):
    for j, row in enumerate(rows):
        for i in range(5):
            if row & (16 >> i):
                a, b = x + i * scale, y + j * 2
                d.rectangle((a, b, a+scale-1, b+1), fill=ink)


def stamp(face, mono):
    white, black, red, blue, green, gold, shade = (
        (255, 0, 0, 0, 0, 255, 255) if mono else (15, 0, 4, 1, 2, 14, 7))
    pic = Image.new("L", (24, 28), black)
    d = ImageDraw.Draw(pic)
    d.rounded_rectangle((1, 1, 22, 26), radius=2, fill=shade)
    d.rounded_rectangle((1, 1, 20, 23), radius=2, fill=white)
    if not mono:
        d.line((2, 2, 19, 2), fill=gold)
        d.line((2, 25, 21, 25, 21, 3), fill=6)
        d.line((2, 26, 20, 26), fill=3)
    else:
        d.line((2, 24, 21, 24, 21, 3), fill=black)

    if face == 0:
        for r, col in ((9, green), (7, white), (6, blue), (4, white), (3, red)):
            d.ellipse((11-r, 12-r, 11+r, 12+r), fill=col)
        d.rectangle((10, 12, 12, 13), fill=gold)
    elif face == 9:  # one bamboo, the bird
        d.polygon([(7, 13), (6, 19), (17, 21), (14, 16), (14, 9),
                   (10, 4), (8, 5), (8, 10), (3, 8)], fill=green)
        d.polygon([(8, 6), (4, 8), (8, 8)], fill=red)
        d.line((8, 16, 12, 11), fill=gold, width=2)
        d.rectangle((9, 6, 10, 7), fill=white)
    elif face < 18:
        n = face % 9 + 1
        for p in map(int, PIPS[n-1]):
            x = 11 + 6 * (p % 3 - 1)
            y = 12 + 6 * (p // 3 - 1)
            col = (red if p == 4 or (p < 3 and n in (2, 7, 9))
                   else green if face >= 9 or p in (0, 8) else blue)
            if face < 9:
                d.ellipse((x-2, y-2, x+2, y+2), fill=col)
                d.point((x, y), fill=white)
            else:
                d.rectangle((x-1, y-2, x+1, y+2), fill=col)
                d.line((x-2, y, x+2, y), fill=col)
    elif face < 27:
        glyph(d, NUMERALS[face-18], 4, 4, blue, 3)
        glyph(d, (31, 8, 15, 9, 19), 6, 14, red)
    elif face < 31:
        glyph(d, WINDS[face-27], 6, 6, blue)
        for x in (4, 17):
            for y in (4, 20):
                d.rectangle((x, y, x+1, y+1), fill=red)
    elif face == 31:
        glyph(d, (4, 4, 31, 21, 21, 31, 4, 4, 4), 4, 4, red, 3)
    elif face == 32:
        glyph(d, (27, 10, 21, 14, 4, 31, 14, 21, 4), 4, 4, green, 3)
    elif face == 33:
        d.rectangle((4, 4, 17, 21), outline=blue, width=2)
        d.rectangle((8, 8, 13, 17), outline=blue)
    elif face == 34:
        for x,y in ((11, 6), (6, 10), (16, 10), (8, 16), (14, 16)):
            d.ellipse((x-3, y-3, x+3, y+3), fill=red)
        d.ellipse((8, 8, 14, 14), fill=gold)
        d.rectangle((10, 10, 12, 12), fill=red)
    else:
        d.polygon([(3, 8), (8, 10), (11, 4), (14, 10), (19, 8),
                   (16, 14), (11, 16), (6, 14)], fill=red)
        d.polygon([(3, 16), (11, 19), (19, 16), (15, 21), (7, 21)], fill=green)
    return pic


def trim(i, mono):
    h = 2 if i == 0 else 4
    pic = Image.new("L", (24, h))
    d = ImageDraw.Draw(pic)
    if i < 2:  # one or two stepped ledges
        for y in range(0, h, 2):
            d.line((2, y, 21, y), fill=255 if mono else 14)
            d.line((20, y, 21, y), fill=0 if mono else 6)
    else:
        d.rectangle((0, 0, 23, 3), fill=0 if mono else (13 if i == 2 else 11))
        for x in range(2, 24, 4 if i == 2 else 8):
            d.rectangle((x, 0, x+1, 3), fill=255 if mono else 0)
    return pic


def sprites():
    for face in range(36):
        yield stamp(face, False), stamp(face, True)
    for i in range(4):
        yield trim(i, False), trim(i, True)
