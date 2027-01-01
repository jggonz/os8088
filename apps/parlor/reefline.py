"""Original Reef Line game pieces. Even rows carry the compact CGA face."""
from PIL import Image, ImageDraw
from os88font import parse


def cell(kind, mono):
    """One opaque 40x36 portal including its sea-green frame."""
    light = 255 if mono else 15
    edge = 255 if mono else 11
    image = Image.new('L', (40, 36), 0 if mono else 3)
    d = ImageDraw.Draw(image)
    d.ellipse((1, 0, 38, 35), fill=0 if mono else 2)
    d.arc((1, 0, 38, 35), 5, 175, fill=edge, width=2)
    d.ellipse((2, 1, 37, 33), fill=0)
    if mono:
        d.ellipse((2, 0, 37, 34), outline=255, width=2)
    else:
        d.ellipse((3, 6, 36, 32), fill=1)
        for y in range(7, 27, 2):
            for x in range(4+(y % 4), 36, 4):
                if image.getpixel((x,y))==1:
                    d.point((x,y),fill=0)
    if kind in (2,4):
        # The pearl is solid in monochrome. A crescent under the glint
        # distinguishes it from both an empty portal and the shell's ribs.
        if mono:
            d.ellipse((6, 4, 33, 30), fill=255)
            d.arc((9, 6, 30, 28), 178, 275, fill=0, width=2)
        else:
            for shape, ink in [((5, 4, 34, 32), 0), ((5, 3, 34, 30), 6),
                               ((7, 3, 32, 26), 14), ((10, 4, 27, 20), 15)]:
                d.ellipse(shape, fill=ink)
            d.arc((7, 5, 32, 28), 0, 80, fill=14, width=2)
            d.line((28, 8, 30, 10), fill=15, width=2)
    if kind in (1,3):
        # A fan with a scalloped lip, outlined ribs and a short hinge.
        base = 255 if mono else 12
        shade = 0 if mono else 5
        d.polygon([(4,14),(6,8),(19,5),(33,8),(35,14),(26,28),
                   (27,30),(12,30),(13,28)],fill=base)
        for x, y in ((9,13),(14,10),(20,8),(26,10),(30,13)):
            d.ellipse((x-5,y-5,x+5,y+5), fill=base, outline=light, width=2)
        d.polygon([(5,14),(20,9),(34,14),(24,28),(15,28)],fill=base)
        for x, y in ((6,14),(12,9),(18,6),(24,8),(30,12),(33,15)):
            d.line((x,y,16+(x-6)//4,26),fill=shade,width=2)
            if not mono:
                d.line((x+2,y+1,18+(x-6)//4,26), fill=13)
        d.rectangle((13,26,26,28),fill=shade)
        d.line((14,28,25,28),fill=light)
    if kind>2:
        # High contrast clips around every piece in a winning line.
        for x, dx in ((0,1),(39,-1)):
            for y, dy in ((0,1),(34,-1)):
                d.line((x+11*dx,y,x,y,x,y+8*dy),fill=light,width=3)
        d.rectangle((0,0,39,35),outline=light,width=2)
    return image


def reef(right, mono):
    w=32 if right else 24
    image=Image.new('L',(w,216),0 if mono else 1)
    d=ImageDraw.Draw(image)
    pale=255 if mono else 11
    lime=255 if mono else 10
    pink=255 if mono else 13
    for y,x,r in [(4,10,4),(16,4,3),(34,11,6),(53,16,3),(65,12,3),(85,8,4)]:
        if right:
            y+=23
            x=w-x-1
        d.ellipse((x-r,y-r,x+r,y+r),outline=pale)
        d.line((x-1,y-r+2,x+1,y-r+1),fill=255 if mono else 15)
    for bias, height in ((8,9),(w-9,6)):
        # Tapered swaying kelp.
        x=bias
        for j in range(height):
            y=211-j*14
            nx=x+(-5 if j%2 else 5)
            d.line((x,y,nx,y-14),fill=lime,width=2)
            tip=nx+(9 if j%2 else -9)
            d.polygon([(x,y-2),(tip,y-5),(tip,y-16),(x,y-8)],fill=lime)
            d.line((x,y-4,tip,y-13),fill=0 if mono else 2)
            x=nx
    for x,y,dx in ((5,176,1),(w-6,151,-1)):
        for color,width in ((0 if mono else 4,6),(pink,3)):
            d.line((x,215,x+dx*3,y+26,x,y),fill=color,width=width)
            for j in range(3):
                yy=y+10+14*j
                xx=x+dx*(8+j)
                d.line((x,yy+10,xx,yy+4,xx,yy-6),fill=color,width=width)
    for x in range(0,w,8):
        d.ellipse((x-2,206+x%5,x+8,219),fill=0 if mono else 6,outline=255 if mono else 14)
    return image


def number(c, font, mono):
    image=Image.new('L',(40,24),0 if mono else 1)
    d=ImageDraw.Draw(image)
    for j,bits in enumerate(font[ord(c)]):
        for i in range(8):
            if bits & (128 >> i):
                x=12+2*i
                y=2*j
                d.rectangle((x,y,x+1,y+1),fill=255 if mono else 15)
    return image


def sprites():
    glyphs=parse('fonts/tallx.f8')
    for kind in range(5):
        yield cell(kind,False),cell(kind,True)
    for side in (False,True):
        yield reef(side,False),reef(side,True)
    for c in "1234567":
        yield number(c,glyphs,False),number(c,glyphs,True)
    color=Image.new('L',(40,8),1)
    mono=Image.new('L',(40,8))
    for image,ink in [(color,14),(mono,255)]:
        ImageDraw.Draw(image).polygon([(9,0),(30,0),(19,6)],fill=ink)
    yield color,mono
