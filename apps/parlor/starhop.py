"""Bake Star Hop §155.3 into byte-aligned EGA and monochrome stamps."""
from PIL import Image, ImageDraw, ImageOps

REFERENCE = 'docs/parlor/starhop-reference.png'
TEAMS = ((4, 12), (1, 9), (6, 14), (5, 13), (2, 10), (3, 11))


def sample(src, rect, size):
    return src.crop(rect).resize(size, Image.Resampling.LANCZOS)


def portrait(src, team, mono):
    pic = Image.new('L', (32, 20))
    if team:
        # Keep the cabinet and keyboard from the source. Replace only the
        # glass to keep the smile legible at ten lines per portrait on CGA.
        crop = sample(src, (1071, 146, 1156, 205), (32, 20))
    else:
        crop = sample(src, (1080, 14, 1165, 93), (28, 20))
    for y in range(20):
        for x in range(crop.width):
            r, g, b = crop.getpixel((x, y))
            if mono:
                ink = 255 if r+g+b > 382 or b > r+60 else 0
            elif b > r+36:
                ink = 11 if g > 150 else 9
            elif r < 71:
                ink = 0
            elif g < 127:
                ink = 6
            elif b < 123:
                ink = 14
            elif g > 203:
                ink = 15
            else:
                ink = 7
            pic.putpixel((x if team else x+2, y), ink)
    if team:
        d = ImageDraw.Draw(pic)
        d.rectangle((11, 3, 26, 13), fill=0)
        ink = 255 if mono else TEAMS[team-1][1]
        for x in (15, 21):
            d.rectangle((x, 4, x+1, 7), fill=ink)
        d.line((14, 8, 16, 10, 21, 10, 23, 8), fill=ink, width=2)
    return pic


def arrow(mono):
    pic = Image.new('L', (96, 14))
    d = ImageDraw.Draw(pic)
    ink = 255 if mono else 14
    for x in range(3, 82, 8):
        y = 2 + ((x-46)**2 // 375)*2
        d.rectangle((x, y, x+3, y+2), fill=ink)
    d.polygon([(80, 11), (90, 4), (94, 13)], fill=ink)
    return pic


def wood(src, mono):
    # Repeating grain is continuous across all four cell phases, the small
    # spacers between cells, and the sloped edge of the board.
    pic = Image.new('L', (8, 16), 255 if mono else 6)
    if not mono:
        grain = sample(src, (490, 163, 511, 200), pic.size).convert('L')
        for y in range(16):
            for x in range(8):
                shade = grain.getpixel((x, y))
                if (x+y) % 2 == 0 and shade > 166:
                    pic.putpixel((x, y), 14 if shade > 171 else 12)
    return pic


def mark(d, x, y, team):
    # Distinguish the six sides even when every odd scanline is dropped.
    if team == 1:
        d.rectangle((x-4, y-4, x-2, y-2), fill=255)
    elif team == 2:
        d.ellipse((x-3, y-3, x+2, y+2), fill=255)
    elif team == 3:
        d.rectangle((x-2, y-5, x+1, y+4), fill=255)
    elif team == 4:
        d.rectangle((x-5, y-2, x+4, y+1), fill=255)
    elif team == 5:
        d.rectangle((x-1, y-5, x, y+4), fill=255)
        d.rectangle((x-5, y-1, x+4, y), fill=255)
    else:
        d.line((x-4, y-4, x+3, y+4), fill=255, width=2)
        d.line((x-4, y+4, x+3, y-4), fill=255, width=2)


def cell(grain, x, kind, mono, icon=False):
    pic = Image.new('L', (24, 20 if icon else 16))
    if not icon:
        for i in range(0, 24, 8):
            pic.paste(grain, (i, 0))
    y = pic.height // 2
    d = ImageDraw.Draw(pic)

    def oval(rx, ry, ink, dx=0, dy=0):
        d.ellipse((x-rx+dx, y-ry+dy, x+rx-1+dx, y+ry-1+dy), fill=ink)

    selected = kind > 7
    if selected:
        kind -= 7
        d.rectangle((x-8, 0, x+7, 15), fill=0)
        if not mono:
            oval(8, 8, 14)
    if kind in (0, 7):
        if selected:
            oval(8, 8, 255 if mono else 14)
            oval(6, 6, 0)
            oval(3, 3, 255 if mono else 14)
        elif mono:
            oval(7, 6, 0)
            oval(5, 4, 255)
            if kind:
                oval(2, 2, 0)
        else:
            oval(8, 7, 14 if icon else 15)
            oval(7, 6, 0)
            oval(5, 3, 6, dy=2)
            if kind:
                oval(2, 2, 14)
    elif mono:
        oval(8, 8, 255)
        if selected:
            oval(6, 6, 0)
        else:
            oval(7, 7, 0)
        mark(d, x, y, kind)
    else:
        dark, light = TEAMS[kind - 1]
        r = 6 if selected else 8
        oval(r, r, 0)
        oval(r-1, r-1, dark, dy=-1)
        oval(r-3, r-4, light, dx=-1, dy=-2)
        d.point((x+3, y-1), fill=light)
        d.point((x-3, y+2), fill=light)
        oval(2, 2, 15, dx=-3, dy=-4)
        d.point((x+2, y-4), fill=15)
        d.line((x-2, y+r-3, x+1, y+r-3), fill=light)
    return pic


def felt(width, height, mono):
    pic = Image.new('L', (width, height))
    if not mono:
        for y in range(0, height, 2):
            for x in range((2, 6, 3, 7)[y//2 % 4], width, 8):
                pic.putpixel((x, y), 3)
    return pic


def corner(src, mono, flip, bottom):
    pic = Image.new('L', (24, 22))
    leaf = sample(src, (25, 22, 102, 98), (19, 17)).convert('L')
    for y in range(17):
        for x in range(19):
            v = leaf.getpixel((x, y))
            if v > 70:
                pic.putpixel((x+5, y+5), 255 if mono else 14 if v > 105 else 6)
    d = ImageDraw.Draw(pic)
    for i, ink in enumerate((0, 255, 255, 0) if mono else (6, 15, 14, 6)):
        d.line((i, 21, i, 4, 4, i, 23, i), fill=ink)
    if flip:
        pic = ImageOps.mirror(pic)
    return ImageOps.flip(pic) if bottom else pic


def edge(grain, row, right, mono):
    # Match lower diagonals by x phase to one of the first eight rows.
    cx = (208, 194, 180, 166, 40, 54, 68, 82, 96)[row]
    gap = 8 + ((-cx if right else cx) % 8)
    if right:
        gap = 24 - gap
    pic = felt(24, 16, mono)
    rim = (0, 255, 255, 0, 0) if mono else (0, 6, 14, 15, 0)
    for y in range(16):
        slope = 15-y if row < 4 else min(y, 15-y) if row == 8 else y
        start = gap + (14*slope+7)//16 - 7
        for i in range(start, 24):
            x = 23-i if right else i
            k = i-start
            ink = rim[k] if k < len(rim) else grain.getpixel((x % 8, y))
            pic.putpixel((x, y), ink)
    # A 16-pixel overhang leaves only two bytes of bevel to the right.
    if gap == 16:
        return pic.crop((0, 0, 16, 16))
    return pic


def sprites():
    src = Image.open(REFERENCE).convert('RGB')
    samples = (wood(src, False), wood(src, True))

    def pair(func, *args):
        return tuple(func(*args, m) for m in (False, True))

    for team in range(7):
        yield pair(portrait, src, team)
    for team in (1, 2, 3, 4, 5, 6, 0):
        yield tuple(cell(g, 12, team, m, True) for m, g in enumerate(samples))
    yield pair(arrow)
    for kind in range(15):
        for x in (8, 10, 12, 14):
            yield tuple(cell(g, x, kind, m) for m, g in enumerate(samples))
    yield samples
    yield pair(felt, 64, 32)
    for bottom in (False, True):
        for flip in (False, True):
            yield tuple(corner(src, m, flip, bottom) for m in (False, True))
    for row in range(9):
        for right in (False, True):
            yield tuple(edge(g, row, right, m) for m, g in enumerate(samples))
