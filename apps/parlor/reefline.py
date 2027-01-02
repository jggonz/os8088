"""Reef Line §155.4. Bake the redesign into opaque XT-sized board stamps."""
from PIL import Image, ImageDraw, ImageOps

REFERENCE = 'docs/parlor/reefline-reference.png'
# The disk faces and numerals are sampled independently so each heading
# can carry either colour without baking in the reference's selected 4.
RED = (356, 419, 465, 529)
GOLD = (484, 419, 593, 529)
DIGITS = (159, 290, 418, 542, 672, 799, 925)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def sample(src, rect, size):
    return src.crop(rect).resize(size, Image.Resampling.LANCZOS)


def disk(src, gold, size, mono):
    """Red has a dark centre, gold a white one. Keep the two bevels."""
    image = Image.new('L', size)
    w, h = size
    if mono:
        d = ImageDraw.Draw(image)
        d.ellipse((0, 0, w-1, h-1), fill=255)
        thickness = 2 if h < 20 else 4
        groove = (thickness, thickness, w-1-thickness, h-1-thickness)
        if gold:
            d.ellipse(groove, outline=0, width=2)
            d.arc(groove, 170, 260, fill=255, width=2)
        else:
            d.ellipse(groove, fill=0)
            d.arc((w//5, h//5, w*4//5, h*4//5), 184, 257, fill=255, width=3)
            d.arc(groove, 25, 78, fill=255, width=2)
        return image
    face = sample(src, GOLD if gold else RED, size)
    for y in range(h):
        for x in range(w):
            r, g, b = face.getpixel((x, y))
            t = BAYER[y % 4][x % 4]
            if gold:
                if b >= 96:
                    ink = 15
                elif r < 110:
                    ink = 0
                else:
                    ink = 14 if g >= 123 + 4*t else 6
            elif g >= 116:
                ink = 15
            elif r < 72:
                ink = 0
            elif g > 23 or r > 186 + 5*t:
                ink = 12
            else:
                ink = 4
            image.putpixel((x, y), ink)
    image.paste(0, (0, 0, w, h), ImageOps.invert(oval_mask(size)))
    return image


def oval_mask(size):
    w, h = size
    mask = Image.new('L', size)
    ImageDraw.Draw(mask).ellipse((0, 0, w-1, h-1), fill=255)
    return mask


def guide(d, mono):
    ink = 255 if mono else 14
    for angle in range(-7, 353, 24):
        d.arc((8, 4, 47, 33), angle, angle+14, fill=ink, width=3)
    d.polygon([(25, 12), (30, 12), (30, 19), (36, 19),
               (28, 26), (19, 19), (25, 19)], fill=ink)
    if not mono:
        d.line((25, 18, 25, 12, 30, 12), fill=15)


def cell(src, kind, mono):
    # Adjacent stamps touch. Keep the teal weave periodic across both
    # boundaries and the bottom glint visible below a landed disk.
    image = Image.new('L', (56, 38))
    for y in range(38):
        for x in range(56):
            if mono:
                ink = 255 if x % 8 == (y//2)*3 % 8 else 0
            else:
                ink = 0 if (x+y) % 2 == 0 else 3
            image.putpixel((x, y), ink)
    d = ImageDraw.Draw(image)
    d.ellipse((3, 1, 52, 36), fill=0)
    if mono:
        if kind in (0, 5):
            d.arc((4, 2, 51, 35), -12, 192, fill=255, width=2)
            d.arc((4, 2, 51, 35), 236, 304, fill=255, width=2)
    else:
        d.arc((3, 1, 52, 36), 13, 167, fill=11, width=1)
        d.line((24, 36, 31, 36), fill=15)
        d.arc((6, 3, 49, 34), 216, 324, fill=3)
    if kind == 5:
        guide(d, mono)
    elif kind:
        token = disk(src, kind in (2, 4), (44, 32), mono)
        image.paste(token, (6, 3), oval_mask(token.size))
        if kind >= 3:
            # Bright brackets hold each member of a winning four.
            for x, dx in ((1, 1), (54, -1)):
                for y, dy in ((2, 1), (35, -1)):
                    corner = (x+dx*12, y, x, y, x, y+dy*8)
                    d.line(corner, fill=0, width=5)
                    d.line(corner, fill=255 if mono else 15, width=3)
    return image


def digit(src, cx, selected):
    # The green channel separates the ivory 4 from its red disk as well
    # as the six unselected labels from the dark ground.
    face = src.crop((cx-20, 41, cx+20, 87)).getchannel('G')
    face = face.point(lambda v: 255 if v > 169 else 0)
    face = face.crop(face.getbbox())
    h = 16 if selected else 18
    w = round((h+2)*face.width/face.height)
    face = face.resize((w, h), Image.Resampling.LANCZOS)
    return face.point(lambda v: 255 if v > 105 else 0)


def heading(src, mask, team, mono):
    image = Image.new('L', (40, 26))
    d = ImageDraw.Draw(image)
    ink = 255 if mono else 15
    x, y = (40-mask.width)//2, (26-mask.height)//2
    if team:
        if team == 2:
            ink = 0
        d.ellipse((2, 0, 37, 25), fill=255 if mono else 14)
        # At least two rows of white for a continuous ring on CGA.
        d.ellipse((4, 2, 35, 23) if mono else (4, 1, 35, 24), fill=0)
        if mono:
            if team == 2:
                d.ellipse((6, 1, 33, 24), fill=255)
        else:
            # Sample just the smooth raised centre, keeping the glint clear
            # of the numeral and the embossed rim outside the text.
            inner = (499, 435, 577, 508) if team == 2 else (373, 436, 448, 507)
            face = sample(src, inner, (28, 22))
            body = Image.new('L', face.size)
            for j in range(22):
                for i in range(28):
                    r, g, b = face.getpixel((i, j))
                    if b > 140 and j < 4:
                        shade = 15
                    elif team == 2:
                        shade = 14 if g > 144 else 6
                    else:
                        shade = 12 if r > 221 else 4
                    body.putpixel((i, j), shade)
            image.paste(body, (6, 2), oval_mask(body.size))
            d.arc((3, 0, 36, 25), 210, 262, fill=15, width=1)
            shadow = (x+1, y+1, x+mask.width+1, y+mask.height+1)
            image.paste(6 if team == 2 else 0, shadow, mask)
    image.paste(ink, (x, y, x+mask.width, y+mask.height), mask)
    return image


def portrait(src, who, mono):
    image = Image.new('L', (32, 22))
    cpu = who == 1
    crop = (1067, 166, 1167, 236) if cpu else (1076, 80, 1158, 155)
    face = sample(src, crop, (32 if cpu else 28, 22))
    for y in range(face.height):
        for x in range(face.width):
            r, g, b = face.getpixel((x, y))
            if mono:
                ink = 255 if r+g+b > 323 or b > r+60 else 0
            elif b > r+36:
                ink = 11 if g > 150 else 9
                if who == 2:
                    ink = 14 if g > 150 else 6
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
            image.putpixel((x if cpu else x+2, y), ink)
    if cpu:
        d = ImageDraw.Draw(image)
        ink = 255 if mono else 11
        d.rectangle((12, 3, 26, 13), fill=0)
        d.rectangle((15, 5, 16, 7), fill=ink)
        d.rectangle((22, 5, 23, 7), fill=ink)
        d.line((14, 8, 17, 10, 21, 10, 24, 8), fill=ink, width=2)
    return ImageOps.mirror(image) if who == 2 else image


def triangle(src, right, mono):
    face = sample(src, (1085, 587, 1138, 662), (24, 24))
    image = Image.new('L', face.size)
    for y in range(24):
        for x in range(24):
            r, g, b = face.getpixel((x, y))
            if mono:
                ink = 255 if r > 135 else 0
            else:
                ink = 15 if b > 77 else 14 if g > 164 else 6 if r > 82 else 0
            image.putpixel((x, y), ink)
    return ImageOps.mirror(image) if right else image


def rail(screw, mono):
    image = Image.new('L', (8, 38))
    d = ImageDraw.Draw(image)
    band = (0, 255, 255, 255, 255, 0, 255, 0) if mono else (6, 14, 15, 14, 14, 6, 14, 6)
    for x, ink in enumerate(band):
        d.line((x, 0, x, 37), fill=ink)
    if screw:
        y = 4 if screw == 1 else 26
        d.ellipse((0, y, 7, y+7), fill=0)
        d.ellipse((1, y+1, 6, y+6), fill=255 if mono else 14)
        d.line((1, y+6, 6, y+1), fill=0, width=2)
    return image


def base(src, mono):
    beam = sample(src, (100, 941, 220, 985), (56, 12))
    image = Image.new('L', beam.size)
    for y in range(12):
        for x in range(56):
            r, g, b = beam.getpixel((x, y))
            if mono:
                ink = 255 if y in (0, 1, 2, 9, 10) else 0
            elif y == 0 or g > 147:
                ink = 14
            elif r > 138 or (r > 50 and (x+y) % 2):
                ink = 6
            else:
                ink = 0
            image.putpixel((x, y), ink)
    return image


def sprites():
    src = Image.open(REFERENCE).convert('RGB')

    def pair(func, *args):
        return func(*args, False), func(*args, True)

    for kind in range(6):
        yield pair(cell, src, kind)
    for team in range(3):
        for cx in DIGITS:
            images = pair(heading, src, digit(src, cx, team != 0), team)
            # The unselected heading also wipes the old arrow in one blit.
            if not team:
                images = tuple(ImageOps.expand(im, (0, 0, 0, 8)) for im in images)
            yield images
    for who in range(3):
        yield pair(portrait, src, who)
    for gold in (False, True):
        yield pair(disk, src, gold, (24, 16))
    for right in (False, True):
        yield pair(triangle, src, right)
    for screw in range(3):
        yield pair(rail, screw)
    yield pair(base, src)
    arrow = Image.new('L', (24, 6))
    for i in range(3):
        ImageDraw.Draw(arrow).rectangle((4*i, 2*i, 23-4*i, 2*i+1), fill=14)
    yield arrow, arrow.point(lambda v: 255 if v else 0)
