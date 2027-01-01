"""Checkers. Each 40x32 opaque stamp includes the wood beneath the piece."""
from PIL import Image, ImageDraw


def cell(index, mono):
    black, white = (0, 255) if mono else (0, 15)
    light, dark, rim = (0, 0, 255) if mono else (14, 4, 6)
    pic = Image.new("L", (40, 32), light if index == 5 else dark)
    d = ImageDraw.Draw(pic)
    if mono:
        if index == 5:
            for y in range(32):
                for x in range(y//2 % 2, 40, 2):
                    d.point((x, y), fill=white)
    else:
        # Pair horizontal streaks with a fine dark bottom edge.
        hi = white if index == 5 else 6
        lo = 6 if index == 5 else 0
        d.line((0, 0, 39, 0), fill=hi)
        d.line((0, 31, 39, 31), fill=lo)
        for y in (3, 7, 10, 15, 16, 20, 26, 29):
            x = y * 13 % 30
            d.line((x, y, min(x + y % 13 + 3, 39), y), fill=hi)
    if index == 5:
        return pic
    if index == 6:
        d.polygon([(20, 6), (30, 16), (20, 26), (10, 16)], fill=black)
        d.polygon([(20, 8), (28, 16), (20, 24), (12, 16)], fill=white if mono else 11)
        d.polygon([(20, 12), (24, 16), (20, 20), (16, 16)], fill=black)
        return pic

    selected = 7 <= index <= 10
    last = index >= 11
    if selected or last:
        color = white if mono else (11 if selected else 14)
        if selected:
            d.rectangle((0, 0, 39, 31), outline=color, width=2)
            d.rectangle((2, 2, 37, 29), outline=black)
        for x, dx in ((1, 1), (38, -1)):
            for y, dy in ((2, 1), (29, -1)):
                d.polygon([(x,y), (x+6*dx,y), (x,y+6*dy)], fill=color)
    if index in (0, 11):
        return pic

    rank = index - (6 if selected else 11 if last else 0)
    red = rank in (1, 3)
    if mono:
        surface = black if red else white
        specular = white if red else black
        lip, edge, gloss = white, black, specular
    else:
        surface = 4 if red else 15
        specular = 12 if red else 14
        lip, edge, gloss = (12, 4, 15) if red else (15, 6, 14)
    d.ellipse((4, 4, 36, 30), fill=black)
    d.ellipse((5, 5, 35, 29), fill=lip)
    d.ellipse((5, 4, 35, 27), fill=edge)
    d.ellipse((4, 1, 36, 26), fill=black)
    d.ellipse((5, 2, 35, 25), fill=lip)
    d.ellipse((7, 4, 33, 23), fill=surface)
    if not mono:
        d.arc((6, 3, 34, 24), 195, 302, fill=gloss, width=2)
        d.arc((7, 3, 33, 23), 10, 155, fill=edge)
        d.line((13, 27, 23, 27), fill=gloss)
    if rank <= 2:
        d.ellipse((10, 6, 30, 21), outline=specular, width=2)
        if not mono:
            d.arc((10, 6, 30, 21), 198, 274, fill=edge)
            d.line((13, 10, 16, 8), fill=gloss)
    else:
        crown = [(9, 8), (16, 12), (20, 5), (24, 12),
                 (31, 8), (28, 17), (12, 17)]
        if not mono:
            d.polygon([(x,y+1) for x,y in crown], fill=black)
        gold = specular if mono else 14 if red else 6
        d.polygon(crown, fill=gold)
        d.rectangle((12, 20, 28, 21), fill=gold)
        if not mono:
            d.rectangle((19, 12, 21, 15), fill=1 if red else 4)
            d.line((13, 16, 26, 16), fill=gloss)
    return pic


def rail(mono):
    pic = Image.new("L", (16, 32), 0 if mono else 6)
    d = ImageDraw.Draw(pic)
    gold, edge = (255, 0) if mono else (14, 4)
    d.line((1, 0, 1, 31), fill=edge, width=2)
    d.line((4, 0, 4, 31), fill=gold)
    d.line((13, 0, 13, 31), fill=gold)
    d.line((15, 0, 15, 31), fill=0)
    d.polygon([(9, 7), (12, 16), (9, 25), (6, 16)], fill=gold)
    d.polygon([(9, 11), (10, 16), (9, 21), (8, 16)], fill=edge)
    return pic


def cursor(mono):
    pic = Image.new("L", (40, 4), 0)
    for x in range(0, 40, 8):
        ImageDraw.Draw(pic).rectangle((x, 0, x+3, 3), fill=255 if mono else 13)
    return pic


def sprites():
    for i in range(16):
        yield cell(i, False), cell(i, True)
    yield rail(False), rail(True)
    yield rail(False).transpose(Image.Transpose.FLIP_LEFT_RIGHT), rail(True).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    yield cursor(False), cursor(True)
