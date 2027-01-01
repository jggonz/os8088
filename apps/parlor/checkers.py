"""Checkers §154.2. Bake the supplied reference into native board stamps."""
from PIL import Image, ImageDraw, ImageOps

# Reference crops are in source pixels. Game coordinates are independent
# of these: one square is a 48x34 block, or 48x17 in the CGA desktop.
REFERENCE = "docs/parlor/checkers-reference.png"
RED = (801, 635, 906, 741)
BLACK = (210, 67, 313, 172)
TURN = (1072, 578, 1172, 669)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def sample(src, crop, size):
    return src.crop(crop).resize(size, Image.Resampling.LANCZOS)


def square(src, light, mono):
    pic = Image.new("L", (48, 34))
    d = pic.load()
    if mono:
        if light:
            for y in range(34):
                for x in range(48):
                    d[x, y] = 255 if (x + y // 2) % 2 else 0
        return pic
    crop = (78, 63, 197, 178) if light else (443, 62, 556, 178)
    wood = sample(src, crop, pic.size).convert("L")
    # Constrain the wood grain to shades of ochre and the felt to teal.
    # The IBM palette lacks both soft maple and deep blue-green.
    for y in range(34):
        for x in range(48):
            v = wood.getpixel((x, y))
            threshold = BAYER[y % 4][x % 4]
            if light:
                if v < 189 + threshold * 2:
                    d[x, y] = 6
                elif threshold < 5:
                    d[x, y] = 14
                else:
                    d[x, y] = 15
            else:
                d[x, y] = 3 if v > 36 + 3 * threshold else 0
    return pic


def token(pic, image, origin, red, mono, tilted=False):
    """Preserve the bright edge on the reference's ridged disks.

    The two sides use opposite face polarity in mono. The black disk's
    specular glint and rim are retained even in the small captured row.
    """
    ox, oy = origin
    pixels = pic.load()
    for y in range(image.height):
        for x in range(image.width):
            r, g, b = image.getpixel((x, y))
            if g > r + 16:  # exposed felt
                continue
            if tilted and r < 35:
                continue
            if mono:
                if red:
                    color = 255 if r >= 116 else 0
                    if g > 145 or (tilted and 27 < g < 76):
                        color = 0
                else:
                    color = 255 if (g >= 52 if tilted else b >= 90) else 0
            elif red:
                if g > 185:
                    color = 15
                elif g >= 40 or (r > 230 and (x + y) % 3 == 0):
                    color = 12
                elif r > 80 or r > 46 and x % 2:
                    color = 4
                else:
                    color = 0
            else:
                level = g if tilted else b
                color = 15 if level > 203 else 7 if level > 130 else 8 if level > 58 else 0
            pixels[x+ox, y+oy] = color


def turn_rim(pic, mono):
    # The source shows only a red tilted piece. For the black counterpart,
    # pick out its steel edge against the equally black sidebar.
    d = ImageDraw.Draw(pic)
    d.line([(2,22), (4,17), (10,10), (16,6), (23,3), (28,2), (33,3),
            (36,7), (35,12), (31,18), (26,23), (20,27), (13,29),
            (7,29), (3,26), (2,22)], fill=255 if mono else 7, width=2)
    d.line([(5,29), (8,33), (13,34), (18,33), (25,30), (32,24),
            (37,18), (39,13), (38,10)], fill=255 if mono else 8, width=2)


def crown(pic, red, mono):
    d = ImageDraw.Draw(pic)
    ink = 0 if red else 255
    gold = ink if mono else 14
    outline = 255-ink if mono else 0
    shape = [(13, 10), (19, 14), (23, 6), (28, 14), (34, 10),
             (31, 20), (16, 20)]
    d.polygon([(x+1,y+2) for x,y in shape], fill=outline)
    d.rectangle((16, 21, 32, 25), fill=outline)
    d.polygon(shape, fill=gold)
    d.rectangle((16, 22, 31, 23), fill=gold)
    if not mono:
        d.line((15, 12, 17, 18, 29, 18), fill=6)
        d.line((22, 10, 23, 7, 26, 13), fill=15)
        d.rectangle((23, 15, 24, 17), fill=6)


def cells(src, mono):
    bg = square(src, False, mono)
    chips = [sample(src, rect, (40, 30)) for rect in (RED, BLACK)]
    gold = 255 if mono else 14
    for index in range(16):
        if index == 5:
            yield square(src, True, mono)
            continue
        tile = bg.copy()
        d = ImageDraw.Draw(tile)
        code = index - (11 if index >= 11 else 6 if index >= 6 else 0)
        if code:
            red = code in (1, 3)
            d.ellipse((6, 6, 44, 32), fill=0)
            token(tile, chips[0 if red else 1], (4, 2), red, mono)
            if not mono:
                # Grooves follow the rounded side wall below the lip.
                for n, y in enumerate((22, 24, 25, 26, 27, 28)):
                    for x in (7+3*n, 40-3*n):
                        d.line((x, y, x, y+2), fill=0 if red else 8)
                if red:
                    d.arc((10, 5, 36, 23), 144, 334, fill=0)
                    d.arc((11, 6, 35, 22), 344, 125, fill=12)
                else:
                    d.arc((6, 6, 41, 31), 23, 138, fill=8)
            elif code < 3:
                d.ellipse((11, 6, 36, 23), outline=0 if red else 255, width=2)
            if code > 2:
                crown(tile, red, mono)
        if 6 <= index <= 10:
            d.rectangle((0, 0, 47, 33), outline=gold, width=2)
            if not mono:
                d.line((1, 1, 46, 1), fill=15)
        if index == 6:
            d.ellipse((18, 13, 30, 22), fill=0)
            d.ellipse((18, 12, 29, 20), fill=gold)
            if not mono:
                d.arc((18, 12, 29, 20), 0, 160, fill=6, width=2)
                d.line((21, 14, 24, 13), fill=15)
        if index >= 11:
            for x, dx in ((1, 1), (46, -1)):
                for y, dy in ((2, 1), (31, -1)):
                    d.polygon([(x,y), (x+6*dx,y), (x,y+6*dy)], fill=gold)
        yield tile


def portrait(src, player, mono):
    crop = (1081, 95, 1173, 157) if player == 1 else (1092, 18, 1168, 86)
    art = sample(src, crop, (32, 20))
    pic = Image.new("L", art.size)
    for y in range(20):
        for x in range(32):
            r, g, b = art.getpixel((x, y))
            if mono:
                v = 255 if r+g > 263 or g > 157 else 0
            elif b > r+24:
                v = (9 if player == 0 else 4) if b > 107 else 0
            elif r > 218 and g > 203:
                v = 15
            elif r > 215 and g > 156:
                v = 14
            elif r > 192 and g > 94:
                v = 12
            elif r > 96:
                v = 6
            else:
                v = 0
            pic.putpixel((x,y), v)
    if player == 1:
        d = ImageDraw.Draw(pic)
        d.rounded_rectangle((12, 2, 25, 11), radius=1, fill=0)
        ink = 255 if mono else 11
        d.rectangle((15, 4, 16, 5), fill=ink)
        d.rectangle((21, 4, 22, 5), fill=ink)
        d.line((15, 8, 17, 10, 20, 10, 22, 8), fill=ink)
    return ImageOps.mirror(pic) if player == 2 else pic


def action(move, mono):
    # The two capitals share a baseline with the return arrow. The ten
    # logical rows are doubled exactly, keeping every serif on CGA.
    letters = {
        'J': (31, 6, 6, 6, 6, 102, 102, 60),
        'u': (0, 0, 102, 102, 102, 102, 102, 59),
        'm': (0, 0, 118, 107, 107, 107, 107, 107),
        'p': (0, 0, 110, 99, 99, 99, 99, 126, 96, 112),
        'M': (99, 119, 127, 107, 99, 99, 99, 99),
        'o': (0, 0, 62, 99, 99, 99, 99, 62),
        'v': (0, 0, 99, 99, 54, 54, 28, 8),
        'e': (0, 0, 62, 99, 127, 96, 99, 62),
    }
    pic = Image.new("L", (96, 10), 255 if mono else 14)
    d = ImageDraw.Draw(pic)
    for j, char in enumerate("Move" if move else "Jump"):
        for y, row in enumerate(letters[char]):
            for x in range(7):
                if row & (64 >> x):
                    left = 4 + j*16 + 2*x
                    d.line((left, y, left+1, y), fill=0)
    d.rectangle((77, 5, 91, 6), fill=0)
    d.rectangle((88, 2, 91, 6), fill=0)
    d.polygon([(71, 5), (79, 2), (79, 8)], fill=0)
    return pic.resize((96, 20), Image.Resampling.NEAREST)


def sprites():
    src = Image.open(REFERENCE).convert("RGB")
    assert src.size == (1448, 1086)
    yield from zip(cells(src, False), cells(src, True))
    for player in (0, 1):
        yield portrait(src, player, False), portrait(src, player, True)
    focus = Image.new("L", (48, 4))
    for x in range(0, 48, 8):
        ImageDraw.Draw(focus).rectangle((x, 0, x+3, 3), fill=11)
    yield focus, focus.point(lambda p: 255 if p else 0)
    for shape in ((16, 14), (40, 36)):
        for red in (True, False):
            tilted = shape[0] == 40
            art = sample(src, TURN if tilted else (RED if red else BLACK), shape)
            c, m = Image.new("L", shape), Image.new("L", shape)
            token(c, art, (0, 0), red, False, tilted)
            token(m, art, (0, 0), red, True, tilted)
            if tilted and not red:
                turn_rim(c, False)
                turn_rim(m, True)
            yield c, m
    for move in (False, True):
        yield action(move, False), action(move, True)
    yield portrait(src, 2, False), portrait(src, 2, True)
