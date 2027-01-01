"""Build the desert puppet stage and keyboard. All sizes are logical pixels."""
from PIL import Image, ImageDraw, ImageOps
import os88font


def draws(mono):
    white, black = (255,0) if mono else (15,0)
    sky = white if mono else 9
    dark, light = (0,255) if mono else (6,14)
    glyphs = os88font.parse("fonts/tallx.f8")
    for code in range(65,91):
        im = Image.frombytes('1',(8,8),bytes(glyphs[code])).convert('L')
        im = im.point([white if not v else black for v in range(256)])
        yield im.resize((16,16), Image.Resampling.NEAREST)
    # Recess spent keys. The check or cross survives removal of color.
    for state in range(3):
        im = Image.new('L',(24,28),black)
        d = ImageDraw.Draw(im)
        face = (black if mono else (2 if state==1 else 4)) if state else white
        d.rounded_rectangle((1,1,22,26),radius=4,
                            fill=face if state else dark,outline=white)
        d.rounded_rectangle((2,2,21,23),radius=3,fill=face)
        if state==1:
            d.line([(15,5),(17,7),(21,2)],fill=white,width=2)
        elif state==2:
            d.line((15,2,20,7),fill=white,width=2)
            d.line((20,2,15,7),fill=white,width=2)
        yield im

    # Six separable puppet stamps. Their bounding boxes never overlap.
    im = Image.new('L',(48,32),sky)
    d = ImageDraw.Draw(im)
    d.rectangle((22,0,25,4),fill=black)
    d.ellipse((12,8,35,31),fill=light,outline=black,width=2)
    d.rounded_rectangle((10,0,37,13),radius=5,fill=dark,outline=black,width=2)
    d.rectangle((11,8,36,10),fill=white if mono else 4)
    d.polygon([(3,6),(8,10),(38,10),(44,6),(44,12),(40,16),(7,16),(3,12)],
              fill=dark,outline=black,width=2)
    d.line((8,13,40,13),fill=light,width=2)
    for x in (18,27):
        d.rectangle((x,18,x+2,21),fill=black)
    d.line([(19,24),(22,26),(26,26),(29,24)],fill=black,width=2)
    yield im
    shirt = black if mono else 4
    im = Image.new('L',(16,24),sky)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,15,23),fill=shirt,outline=black,width=2)
    d.polygon([(8,3),(10,7),(14,7),(11,11),(12,15),(8,13),(4,15),(5,11),
               (2,7),(6,7)],fill=light)
    d.rectangle((1,17,14,22),fill=black)
    d.rectangle((4,18,11,21),outline=light,width=2)
    yield im
    im = Image.new('L',(16,24),sky)
    d = ImageDraw.Draw(im)
    d.polygon([(15,0),(0,15),(5,20),(15,10)],fill=shirt,outline=black,width=2)
    d.ellipse((0,13,9,22),fill=light,outline=black,width=2)
    yield im
    yield ImageOps.mirror(im)
    im = Image.new('L',(16,22),sky)
    d = ImageDraw.Draw(im)
    d.polygon([(8,0),(15,0),(11,16),(3,16)],fill=black if mono else 1,outline=black)
    d.polygon([(4,12),(12,12),(12,21),(0,21),(0,17),(3,17)],
              fill=dark,outline=black,width=2)
    d.line((5,14,10,14),fill=light,width=2)
    yield im
    yield ImageOps.mirror(im)
    # Timber brace.
    im = Image.new('L',(32,32),sky)
    d = ImageDraw.Draw(im)
    d.polygon([(0,20),(19,0),(31,0),(0,31)],fill=dark,outline=black,width=2)
    d.line((0,23,22,0),fill=light,width=2)
    yield im

    # Monument Valley. Keep the edge horizon aligned with the stage fills.
    im = Image.new('L',(96,72),sky)
    d = ImageDraw.Draw(im)
    d.rectangle((0,50,95,71),fill=white if mono else 12)
    red = black if mono else 4
    ochre = white if mono else 12
    d.polygon([(0,51),(12,44),(19,30),(20,18),(26,17),(28,10),(33,10),
               (36,1),(61,1),(64,7),(68,8),(70,31),(81,42),(95,50),
               (95,55),(0,55)],fill=red)
    for x,y,w in [(36,4,6),(45,4,4),(55,4,5),(63,10,3),(29,13,4),(22,21,4)]:
        d.polygon([(x,y),(x+w,y),(x+w-1,30),(x-2,37)],fill=ochre)
        d.line((x,y,x+w-1,y),fill=light,width=2)
    for x in range(12,78,9):
        d.polygon([(x,50),(x+10,34+(x%12)),(x+7,49)],fill=ochre)
    d.line((10,61,83,61),fill=dark,width=2)
    d.line((52,67,95,67),fill=dark,width=2)
    yield im
    im = Image.new('L',(48,16),sky)
    d = ImageDraw.Draw(im)
    for x,y,r in [(0,6,11),(9,0,16),(22,4,13),(32,8,9)]:
        d.ellipse((x,y,x+r,y+r),fill=white,outline=black if mono else 11,width=2)
    d.rectangle((6,9,36,13),fill=white)
    d.rectangle((1,12,46,14),fill=black if mono else 11)
    yield im
    im = Image.new('L',(40,56),sky)
    d = ImageDraw.Draw(im)
    d.rectangle((0,34,39,55),fill=white if mono else 12)
    for x,y,x1,y1 in [(1,20,10,38),(1,31,23,40),(29,10,37,28),
                      (19,21,37,30),(14,0,25,54)]:
        d.rounded_rectangle((x,y,x1,y1),radius=4,fill=black if mono else 2,
                            outline=black,width=2)
        if x1-x<15:
            d.line((x+3,y+4,x+3,y1-3),fill=white if mono else 10,width=2)
    d.rectangle((5,52,34,55),fill=black)
    yield im
    im = Image.new('L',(32,32),sky)
    d = ImageDraw.Draw(im)
    d.ellipse((0,0,31,31),fill=light,outline=black if mono else white,width=2)
    for y in (18,24):
        d.line((1,y,30,y),fill=black if mono else white,width=2)
    yield im
    im = Image.new('L',(16,28),black)
    d = ImageDraw.Draw(im)
    d.rectangle((2,0,13,27),fill=dark)
    d.rectangle((2,0,3,27),fill=light)
    d.line((6,4,7,15),fill=light,width=2)
    d.line((12,8,11,22),fill=black,width=2)
    d.rectangle((6,20,9,23),fill=black if not mono else white)
    yield im
    im = Image.new('L',(16,24),sky)
    d = ImageDraw.Draw(im)
    d.rectangle((6,0,9,13),fill=black)
    d.ellipse((2,10,13,23),outline=black,width=3)
    d.rectangle((4,6,11,11),fill=dark,outline=black)
    d.line((5,8,10,8),fill=light,width=2)
    yield im


def sprites():
    return zip(draws(False),draws(True))
