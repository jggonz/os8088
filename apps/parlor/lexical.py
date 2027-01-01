"""Lexical's 24x18 board. The short display reads every second scanline."""
from string import ascii_uppercase

from PIL import Image, ImageDraw, ImageOps
from os88font import parse


POINTS = (1, 3, 3, 2, 1, 4, 2, 4, 1, 8, 5, 1, 3, 1, 1, 3, 10, 1, 1, 1,
          1, 4, 4, 8, 4, 10)
DIGITS = ('75557', '26227', '71747', '71717', '55711', '74717', '74757',
          '71111', '75757', '75717')


def board(font, kind, aim, mono):
    white = 255 if mono else 15
    gold = 255 if mono else 14
    color = 0 if mono else (3, 3, 1, 6, 4, 6)[kind]
    im = Image.new('L', (24, 18))
    d = ImageDraw.Draw(im)
    if not kind and not mono:
        # An optical mix for the supplied reference's dark teal. The IBM
        # four-plane palette has just one cyan below the bright range.
        for y in range(1, 17):
            for x in range(1+(y&1), 23, 2):
                d.point((x, y), fill=color)
    else:
        d.rectangle((1, 1, 22, 16), fill=color)
    edge = white if mono else (8 if kind == 0 else (11, 9, 14, 12, 14)[kind-1])
    d.line((1, 4, 1, 0, 6, 0), fill=edge)
    if kind:
        d.line((17, 16, 22, 16, 22, 12), fill=edge)
    if aim:
        d.rectangle((0, 0, 23, 16), fill=gold)
        dx = 5 if kind else 11
        if aim == 1:
            pts = [(-4,-2),(0,-2),(0,-5),(5,0),(0,5),(0,2),(-4,2)]
        else:
            pts = [(-2,-5),(2,-5),(2,0),(4,0),(0,6),(-4,0),(-2,0)]
        d.polygon([(dx+x, 8+y) for x,y in pts], fill=0)
    if kind == 5:
        x = 16 if aim else 11
        d.polygon([(x,1),(x+2,6),(x+6,6),(x+3,10),(x+4,15),
                   (x,12),(x-4,15),(x-3,10),(x-6,6),(x-2,6)],
                  fill=0 if aim else gold)
    elif kind:
        text = ('', '2L', '3L', '2W', '3W')[kind]
        for j, ch in enumerate(text):
            for y, row in enumerate(font[ord(ch)]):
                for x in range(8):
                    if row & (128 >> x):
                        xx = 10+j*7+x if aim else 4+j*8+x
                        d.line((xx, 2*y, xx, 1+2*y), fill=0 if aim else white)
    return im


def tile(glyph, points, mono):
    shade, face, light = (0, 255, 255) if mono else (6, 15, 14)
    im = Image.new('L', (24,18))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,22,17),radius=2,fill=shade)
    d.rounded_rectangle((0,0,21,15),radius=2,fill=light)
    d.rectangle((1,1,20,14),fill=face)
    for y,row in enumerate(glyph):
        for x in range(8):
            if row & (128 >> x):
                d.rectangle((2+2*x,2*y,3+2*x,1+2*y),fill=0)
    for j,ch in enumerate(str(points)):
        for y,row in enumerate(DIGITS[int(ch)]):
            for x in range(3):
                if int(row) & (4 >> x):
                    xx = 18 + x + (j-1)*4 if points==10 else 18+x
                    d.line((xx, 6+2*y, xx, 7+2*y), fill=0)
    return im


def details():
    # The portraits and cloth bag are cropped directly from the supplied
    # 640x480 artwork. The master remains outside the target image.
    source = Image.open('docs/parlor/lexical-reference.png').convert('RGB')
    pal = Image.new('P', (1,1))
    pal.putpalette(bytes(c for i in range(16) for c in
                         ((170,85,0) if i==6 else
                          tuple((85 if i&8 else 0)+(170 if i&mask else 0)
                                for mask in (4,2,1)))))
    for bounds in ((475,8,514,38), (471,42,514,71), (474,166,516,201)):
        rgb=source.crop(bounds).resize((32,20), Image.Resampling.LANCZOS)
        color=rgb.quantize(palette=pal,dither=Image.Dither.NONE)
        mono=ImageOps.autocontrast(rgb.convert('L')).convert('1')
        yield color,mono


def sprites():
    font = parse('fonts/tallx.f8')
    for aim in range(3):
        for kind in range(6):
            yield tuple(board(font,kind,aim,m) for m in (False,True))
    for ch,value in zip(ascii_uppercase, POINTS):
        yield tuple(tile(font[ord(ch)],value,m) for m in (False,True))
    yield from details()
    yield Image.new('L',(24,18)), Image.new('L',(24,18))
    mark = Image.new('L',(24,2))
    for x in range(1,22,4):
        ImageDraw.Draw(mark).rectangle((x,0,x+2,1),fill=12)
    yield mark,mark.point(lambda c:255 if c else 0)
    arrow = Image.new('L',(8,16))
    ImageDraw.Draw(arrow).polygon([(0,0),(7,8),(0,15)],fill=14)
    yield arrow,arrow.point(lambda c:255 if c else 0)
    # Broad, double-height lettering for the primary action.
    for mono in (False,True):
        im = Image.new('L',(136,16),255 if mono else 14)
        d = ImageDraw.Draw(im)
        for j,ch in enumerate("Play Word"):
            for y,row in enumerate(font[ord(ch)]):
                for x in range(8):
                    if row & (128 >> x):
                        xx=15*j+2*x
                        d.rectangle((xx,2*y,xx+1,2*y+1),fill=0)
        if not mono:
            color=im
    yield color,im
