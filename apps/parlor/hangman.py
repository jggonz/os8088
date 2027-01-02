"""Hangman §155.5. Separate the supplied desert scene into XT blit regions."""
from PIL import Image, ImageDraw, ImageFilter, ImageOps

REFERENCE = 'docs/parlor/hangman-reference.png'
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
# Source key centres. The larger word display uses the same serif letterforms.
ROWS = (
    ('QWERTYUIOP', 695, (97, 194, 290, 383, 478, 570, 663, 760, 852, 944)),
    ('ASDFGHJKL', 795, (143, 241, 338, 434, 527, 621, 716, 811, 905)),
    ('ZXCVBNM', 894, (233, 330, 429, 526, 623, 719, 815)),
)


def sample(src, rect, size):
    return src.crop(rect).resize(size, Image.Resampling.LANCZOS)


def portrait(src, mono):
    face = sample(src, (1072, 75, 1178, 178), (40, 28))
    out = Image.new('L', face.size)
    for y in range(28):
        for x in range(40):
            r, g, b = face.getpixel((x, y))
            if mono:
                ink = 255 if r+g+b > 355 or b > r+60 else 0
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
            out.putpixel((x, y), ink)
    return out


def arrow(src, right, mono):
    face = sample(src, (1085, 586, 1138, 660), (24, 24))
    out = Image.new('L', face.size)
    for y in range(24):
        for x in range(24):
            r, g, b = face.getpixel((x, y))
            if mono:
                ink = 255 if r > 135 else 0
            else:
                ink = 15 if b > 77 else 14 if g > 164 else 6 if r > 82 else 0
            out.putpixel((x, y), ink)
    return ImageOps.mirror(out) if right else out


def alphabet(src):
    masks = {}
    for row, cy, centers in ROWS:
        for letter, cx in zip(row, centers):
            face = src.crop((cx-30, cy-24, cx+30, cy+26))
            if letter in 'ETIASDKBN':
                mask = face.getchannel('B').point(lambda b: 255 if b > 145 else 0)
            else:
                mask = face.getchannel('G').point(lambda g: 255 if g < 106 else 0)
            mask = mask.crop(mask.getbbox())
            w = min(16, round(16*mask.width/mask.height))
            mask = mask.resize((w, 16), Image.Resampling.LANCZOS)
            glyph = Image.new('L', (16, 16))
            glyph.paste(mask.point(lambda v: 255 if v > 105 else 0), ((16-w)//2, 0))
            masks[letter] = glyph
    for letter in sorted(masks):
        glyph = masks[letter]
        yield glyph.point(lambda v: 15 if v else 0), glyph


def keycap(state, mono):
    # The native glyph routine replaces x=8..23, y=6..21. The edges carry
    # the distinction between a hit, a miss, and the focused key in mono.
    pic = Image.new('L', (32, 28))
    d = ImageDraw.Draw(pic)
    if mono:
        paper = 255 if state in (0, 3) else 0
        d.rounded_rectangle((1, 0, 30, 27), 4, fill=255)
        d.rounded_rectangle((3, 2, 28, 25), 3, fill=0)
        d.rounded_rectangle((4, 3, 27, 23), 2, fill=paper)
        if state == 1:
            d.rounded_rectangle((5, 4, 26, 23), 2, outline=255)
        elif state == 2:
            for y in (2, 10, 18):
                for x in (0, 26):
                    d.rectangle((x, y, x+5, y+3), fill=0)
        elif state == 3:
            d.rectangle((0, 0, 31, 27), outline=255, width=4)
            d.rectangle((4, 4, 27, 23), outline=0, width=2)
    else:
        paper, edge, rim = ((7, 6, 15), (3, 2, 11), (4, 4, 12), (14, 6, 15))[state]
        d.rounded_rectangle((0, 0, 31, 27), 4, fill=edge)
        d.rounded_rectangle((1, 0, 30, 25), 4, fill=0)
        d.rounded_rectangle((1, 0, 30, 24), 4, fill=paper, outline=rim, width=2)
        d.line((3, 2, 5, 1, 25, 1), fill=15)
        d.line((4, 24, 27, 24), fill=edge)
        if state == 3:
            d.rounded_rectangle((0, 0, 31, 27), 4, outline=14, width=2)
            d.rounded_rectangle((3, 3, 28, 24), 3, outline=6)
    return pic


def landscape(src):
    scene = sample(src, (16, 14, 1016, 467), (408, 124))
    # Restore the sky behind the four painted parts of the reference figure.
    # Neighbouring sky on the same scanline carries the sunset gradient.
    for y in range(33, 82):
        left = scene.getpixel((178, y))
        right = scene.getpixel((240, y))
        for x in range(179, 240):
            rgb = tuple((a*(240-x)+b*(x-178))//62 for a, b in zip(left, right))
            scene.putpixel((x, y), rgb)
    return scene


def dusk(r, g, b, t):
    """Map the desert's blue, violet, crimson and amber bands to IBM colours."""
    if r > 195 and g > 184 and b > 142:
        return 15
    if b > r+18:
        if r < 25:
            return 1 if b > 58+4*t else 0
        if r < 58:
            return 5 if t < (r-22)//4 else 1
        return 5 if t < (r-30)//4 else 1
    if b > 57 and b > g:
        if r < 85:
            return 5 if t < r//6 else 1
        if r < 155:
            return 5 if t < (166-r)//4 else 4
        return 12 if t < (r-140)//6 else 4
    if g > 185:
        return 14
    if g > 126:
        return 14 if t < (g-111)//4 else 6
    if r > 205:
        if g > 84:
            return 14 if t < (g-78)//4 else 12
        return 12 if t < (r-190)//4 else 4
    if g > 42 and g > b+15:
        if g > r or (g > 59 and r < 75):
            return 2
        return 6 if r > 100 else 0
    if r > 88:
        return 4 if t < (r-82)//6 else 0
    return 0


def panorama(src, mono):
    scene = landscape(src)
    out = Image.new('L', scene.size)
    for y in range(124):
        for x in range(408):
            r, g, b = scene.getpixel((x, y))
            if mono:
                # CGA retains only the even scanlines. Use a complete Bayer
                # matrix on those rows so every luminance survives the cut.
                t = BAYER[(y//2 + y%2) % 4][x % 4]
                ink = 255 if (r*4 + g*4 + b) > 230+120*t or g > 195 else 0
            else:
                ink = dusk(r, g, b, BAYER[y % 4][x % 4])
            # Keep the two narrow cloud bands visible across the sun.
            if 323 <= x <= 372 and y in (74, 80) and r > 220 and g > 145:
                ink = (255 if x % 3 else 0) if mono else 12
            out.putpixel((x, y), ink)
    d = ImageDraw.Draw(out)
    light = 255 if mono else 15
    for x, y in ((33, 10), (72, 16), (286, 18), (318, 10), (383, 6)):
        d.line((x-1, y, x+1, y), fill=light)
        d.line((x, y-1, x, y+1), fill=light)
    return out


def stage(src, mono):
    # A single 64x70 rectangle clears the entire figure at round change.
    bg = panorama(src, mono)
    for rect in ((0, 0, 176, 124), (176, 0, 240, 32), (176, 32, 240, 102),
                 (176, 102, 240, 124), (240, 0, 408, 124)):
        yield bg.crop(rect)

    figure = Image.new('L', bg.size)
    d = ImageDraw.Draw(figure)

    def stamp(box):
        # Outline the cumulative silhouette so the strokes join cleanly.
        cut = bg.crop(box)
        outer = figure.filter(ImageFilter.MaxFilter(5 if mono else 3)).crop(box)
        bounds = (0, 0, cut.width, cut.height)
        cut.paste(0, bounds, outer)
        cut.paste(255 if mono else 15, bounds, figure.crop(box))
        return cut

    d.ellipse((195, 33, 220, 50), outline=255, width=3 if mono else 2)
    yield stamp((192, 32, 224, 52))
    d.rectangle((206, 48, 209, 78), fill=255)
    yield stamp((200, 46, 216, 82))
    for line, crop in (
            ((206, 55, 183, 63), (176, 52, 208, 68)),
            ((209, 55, 232, 63), (208, 52, 240, 68)),
            ((206, 78, 188, 97), (184, 76, 208, 102)),
            ((209, 78, 227, 97), (208, 76, 232, 102))):
        d.line(line, fill=255, width=3)
        yield stamp(crop)


def sprites():
    src = Image.open(REFERENCE).convert('RGB')
    yield portrait(src, False), portrait(src, True)
    for right in (False, True):
        yield arrow(src, right, False), arrow(src, right, True)
    yield from alphabet(src)
    for state in range(4):
        yield keycap(state, False), keycap(state, True)
    yield from zip(stage(src, False), stage(src, True))
