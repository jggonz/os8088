"""Star Hop. The two row phases keep the 12-pixel stagger on byte boundaries."""
from PIL import Image, ImageDraw, ImageOps


def marble(kind, x, mono):
    # Each game piece has a permanent, distinctive 7-scanline silhouette.
    # The turn badge repeats the marble pattern for monochrome users.
    image = Image.new('L', (24, 14), 255 if mono else 7)
    d = ImageDraw.Draw(image)
    if not mono:
        d.line((0,7,23,7),6)
        for dx in (-6,6):
            d.line((x+dx,0,x,7,x+dx,13),6)
        d.line((x-6,2,x-5,2),15)
        d.point((x+7,10),15)
    if kind == 0 or kind == 7:
        if kind == 0:
            if mono:
                d.ellipse((x-4,3,x+3,9),outline=0,width=2)
            else:
                d.ellipse((x-5,3,x+4,11),fill=15)
                d.ellipse((x-5,2,x+4,10),fill=6)
                d.ellipse((x-4,3,x+3,9),fill=0)
                d.ellipse((x-3,5,x+2,9),fill=8)
        else:
            d.polygon([(x-1,0),(x+7,6),(x-1,13),(x-8,6)], fill=0)
            d.polygon([(x-1,2),(x+4,6),(x-1,10),(x-5,6)],fill=255 if mono else 14)
            d.rectangle((x-2,5,x,7),fill=0)
        return image

    if kind > 7:                      # Selected piece. Invert its surround.
        kind -= 7
        d.rectangle((0,0,23,13),fill=0 if mono else 14)
        d.rectangle((x-8,0,x+7,13),fill=255 if mono else 14)
    if mono:
        d.ellipse((x-7,1,x+6,12),fill=0)
        # All thin horizontal details straddle an even row on CGA.
        if kind == 1:
            d.rectangle((x-4,3,x-1,4),fill=255)
            d.rectangle((x-4,4,x-3,5),fill=255)
        elif kind == 2:
            d.ellipse((x-4,3,x+3,10),fill=255)
        elif kind == 3:
            d.rectangle((x-1,1,x,11),fill=255)
        elif kind == 4:
            d.rectangle((x-5,5,x+4,7),fill=255)
        elif kind == 5:
            d.rectangle((x-1,2,x,10),fill=255)
            d.rectangle((x-4,5,x+3,7),fill=255)
        else:
            d.line((x-4,2,x+3,10),fill=255,width=2)
            d.line((x-4,10,x+3,2),fill=255,width=2)
    else:
        dark,bright = [(4,12),(1,9),(6,14),(2,10),(5,13),(3,11)][kind-1]
        d.ellipse((x-8,0,x+7,13),fill=0)
        d.ellipse((x-7,1,x+6,12),fill=dark)
        d.ellipse((x-6,1,x+4,9),fill=bright)
        d.ellipse((x-3,4,x+4,10),fill=dark)
        d.arc((x-6,1,x+5,11),15,80,fill=bright)
        d.rectangle((x-4,2,x-1,3),fill=15)
        d.rectangle((x-5,3,x-4,5),fill=15)
        d.point((x+3,4),15)
    return image


def peak(mono):
    img = Image.new('L',(72,44),0 if mono else 1)
    d = ImageDraw.Draw(img)
    for x, y in [(0,14),(18,8),(52,20),(32,4)]:
        d.polygon([(x-22,43),(x,y),(x+26,43)],fill=255 if mono else 9)
        d.polygon([(x+2,y+6),(x+24,43),(x-18,43),(x-4,y+11),(x,y+13)],
                  fill=0 if mono else 3)
        d.polygon([(x-7,y+10),(x,y),(x+10,y+14),(x+1,y+7),(x+1,y+10)],
                  fill=255 if mono else 15)
    for x in range(0,72,4):
        y = 30 - (x*7)%11
        d.polygon([(x-6,43),(x,y),(x+6,43)], fill=0)
        d.line((x-5,y+12,x,y,x+4,y+12),fill=255 if mono else 1)
    return img


def twinkle(mono):
    img = Image.new('L',(24,18),0 if mono else 1)
    d = ImageDraw.Draw(img)
    d.polygon([(11,0),(13,7),(21,8),(13,10),(11,16),(10,10),(2,8),(10,7)],
              fill=255 if mono else 14)
    d.rectangle((10,6,13,9),fill=255 if mono else 15)
    d.point((22,2),fill=255 if mono else 11)
    return img


def sprites():
    for x in (8,12):
        for kind in range(14):
            yield marble(kind,x,False), marble(kind,x,True)
    yield peak(False), peak(True)
    yield ImageOps.mirror(peak(False)), ImageOps.mirror(peak(True))
    yield twinkle(False), twinkle(True)
    for x in (8,12):
        for m in (False,True):
            tile = marble(7,x,m)
            d = ImageDraw.Draw(tile)
            d.rectangle((0,0,23,13),outline=0,width=2)
            if not m:
                color = tile
        yield color,tile
    for flip in (False,True):
        for dy in (-1,1):
            for mono in (False,True):
                tile = Image.new('L',(8,14),0 if mono else 1)
                d = ImageDraw.Draw(tile)
                d.polygon([(7,0),(7,13),(0,0 if dy<0 else 13)],
                          fill=255 if mono else 7)
                d.line((0,0 if dy<0 else 13,7,13 if dy<0 else 0),
                       fill=255 if mono else (6 if dy<0 else 15),width=2)
                if flip:
                    tile = ImageOps.mirror(tile)
                if not mono:
                    color=tile
            yield color,tile
