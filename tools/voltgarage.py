"""Original Volt Rally side elevations and 16-heading mode 13h sprites."""
from math import cos, sin, pi
from PIL import Image, ImageDraw
from voltworld import OUT, PALETTE, table

# Paint ramps from sill to sun glint. Slots 64..103. Same order as garage.inc.
PAINT = bytes.fromhex("""
530e22 99162c d6252d fc4134 ffa16b
090b16 171526 252438 424057 706581
474354 8f8ea0 bfbeca ece7d9 fffff1
0c2459 133d9a 1c59d7 398aff 8fdfff
803119 bd481b f68518 ffba29 ffe08e
173d47 227477 2dada1 4ed6b6 afffc7
542019 992f1b b34122 ee6424 ffab39
132323 28392d 485939 68774c acb97a
""")
# Tyre, rim and glass.
TRIM = bytes.fromhex("""
080e1b 162031 323845 747e88 c6c9bc fcf2d6
0a1727 122e44 23526b 528899 8dc4c7 dff5dc
""")
COLORS = PALETTE + PAINT + TRIM
# Rear wheel, front wheel, belt, top, rear pillar, windscreen, bonnet, tail.
PROFILES = [
    (35,108,28,15,54,78,104,16),  # Fiero, rear deck and flying buttresses
    (34,109,27,14,54,76,101,10),  # Trans Am, long nose and gold trim
    (34,109,27,15,52,77,100,10),  # Formula, offset scoop
    (36,108,26,11,49,75,97,13),   # Fox Mustang
    (32,108,28,15,51,72,99,9),    # IROC-Z
    (34,107,25,9,45,77,95,14),    # E30
    (41,104,23,6,39,79,88,25),    # Wrangler
    (37,106,23,4,25,80,87,19),    # G
]


def profile(i):
    im = Image.new('P',(144,52),0)
    d = ImageDraw.Draw(im)
    rect, line, poly = d.rectangle, d.line, d.polygon
    rear,front,belt,top,p,q,h,tail = PROFILES[i]
    truck = i >= 6
    nose = (128,135,134,131,135,131,123,130)[i]
    c = 64+i*5
    radius = 11 if truck else 9
    floor = 36 if truck else 40
    wheel = 47-radius
    d.ellipse((8,41,136,50),1)
    # Bumpers, arches and lower fairings.
    rect((tail-3,belt+3,nose+2,floor),104)
    poly([(tail,belt-2),(nose-13,belt),(nose,belt+(1 if truck else 4)),
          (nose,floor-2),(tail,floor-2)],c+2)
    rect((tail-1,belt+6,nose+1,floor-3),c+1)
    line((tail,belt+4,nose,belt+4),c+3)
    line((tail,belt-2,h,belt-2,nose,belt+3),c+4)
    line((tail+1,floor-2,nose-2,floor-2),c+3)
    stripe = [104,14,22,108,104,104,104,104][i]
    rect((tail,belt+6,nose,belt+7),stripe)
    # Sloping hatch, pillars, two panes, visible side mirror.
    base = (29,19,19,24,17,31,27,22)[i]
    poly([(base,belt-2),(p,top),(q,top),(h,belt-2)],c+2)
    line((base,belt-2,p,top,q,top,h,belt-2),c+4)
    post = p+7 if not truck else 58
    poly([(base+6,belt-3),(p+1,top+2),(q-2,top+2),(h-6,belt-3)],110)
    poly([(post+3,belt-5),(post+3,top+3),(q-2,top+3),(h-10,belt-5)],111)
    poly([(q-9,top+3),(q-4,top+3),(q+5,belt-5),(q+1,belt-5)],112)
    line((post+2,top+2,q-1,top+2,h-6,belt-3),113)
    rect((post-1,top+1,post+1,belt-3),104)
    for x in (post,h-6):
        line((x,belt-1,x-1,floor-4),c)
    line((post+3,belt+1,post+8,belt+1),104)
    rect((h-8,belt-6,h-3,belt-3),104)
    line((h-7,belt-6,h-4,belt-6),c+4)
    rect((tail-1,belt,tail+4,belt+3),22)
    rect((nose-4,belt+3,nose,belt+4),109)
    rect((nose-3,belt+5,nose,belt+6),46)
    if truck:
        rect((tail-8,13,tail-2,31),104)
        line((tail-6,14,tail-6,30),106)
        rect((tail,top+1,post-3,belt-3),104 if i==6 else c+2)
        rect((tail+3,top+3,post-6,belt-5),111)
        line((tail+5,top+4,post-7,top+4),113)
        rect((tail-1,top-1,q,top+1),106 if i==6 else c+4)
        rect((h,belt-2,nose,belt+1),c+3)
        rect((nose-3,belt,nose,belt+4),109)
        rect((rear+14,floor-1,front-14,floor+1),107)
    if i in (0,1,4,5):
        rect((tail+2,belt-6,tail+4,belt-2),c)
        rect((tail-3,belt-7,tail+10,belt-6),stripe if i==1 else c+3)
    if i in (0,4):
        poly([(rear+11,32),(rear+19,31),(rear+18,35),(rear+12,35)],104)
    if i==2:
        poly([(103,25),(103,21),(117,26)],106)
    if i==5:
        for a,b in enumerate([11,4,22]):
            line((front-19+a*2,30,front-16+a*2,25),b,2)
    for center in (rear,front):
        def disc(r,color):
            d.ellipse((center-r,wheel-r,center+r,wheel+r),color)
        disc(radius+1,104)
        disc(radius,105)
        disc(radius-1,104)
        disc(radius-3,14 if i==1 else 108)
        disc(radius-4,106)
        for n in range(5):
            a = n*2*pi/5
            line((center,wheel,center+round((radius-5)*sin(a)),
                  wheel-round((radius-5)*cos(a))),14 if i==1 else 108)
        disc(1,109)
        line((center-3,wheel-radius,center+3,wheel-radius),107)
    return im


def sprite(i,angle):
    """Stamp horizontal slices upward. Wheels and windows stay below the roof."""
    im = Image.new('P',(30,30),254)
    d = ImageDraw.Draw(im)
    a = angle*pi/8
    def at(x,y,z):
        return (round(15+x*cos(a)-y*sin(a)),round(16+x*sin(a)+y*cos(a)-z))
    def box(x,y,u,v,z,tone):
        d.polygon([at(x,y,z),at(u,y,z),at(u,v,z),at(x,v,z)],tone)
    def line(x,y,u,v,z,tone):
        d.line([at(x,y,z),at(u,v,z)],tone)
    c = 64+i*5
    truck = i>=6
    roof = 5 if truck else 4
    tail = -9 if truck else -11
    hood = 10 if truck else 11
    box(tail,-5,hood,5,0,104)
    for x in (-7,7):
        for y in (-5,5):
            box(x-2,y-1,x+2,y+1,0,104)
            line(x-1,y,x+1,y,0,107)
    box(tail,-5,hood,5,1,c)
    box(tail,-5,hood,5,2,c+2)
    line(tail,-5,hood-1,-5,2,c+4)
    line(tail,5,hood-1,5,2,c+1)
    for y in (-4,3):
        line(tail,y,tail,y+1,2,23)
        line(hood,y,hood,y+1,2,109)
        line(3,y,3,y*1.5,2,104)
    back = (-7,-9,-9,-8,-9,-7,-9,-9)[i]
    nose = 4 if truck else 5
    box(back,-4,nose,4,3,110)
    line(nose-1,-3,nose-1,3,3,112)
    line(nose,-3,nose,1,3,114)
    line(back,-3,back,1,3,112)
    lo,hi = (-8,3) if truck else (-4,2)
    box(lo,-3,hi,3,roof,105 if i==6 else c+3)
    line(lo,-3,hi,-3,roof,c+4)
    if truck:
        x,y=at(-10,0,3)
        d.ellipse((x-2,y-2,x+2,y+2),104)
        d.point((x,y),108)
        for v in (-2,0,2):
            line(-7,v,2,v,roof,106 if i==6 else c+1)
    elif i==0:
        for x in (-9,-8):
            line(x,-3,x,3,3,105)
        line(-10,-5,-10,5,3,c+4)
    elif i==1:
        for y in (-3,3):
            line(6,y,8,0,3,14)
        line(6,0,9,0,3,14)
        for y in (-5,5):
            line(tail,y,hood,y,2,14)
    elif i==2:
        box(7,-3,9,-1,3,106)
        line(tail,0,back,0,3,22)
    elif i==3:
        for y in (-1,1):
            line(6,y,10,y,3,109)
            line(lo,y,hi,y,roof,109)
    elif i==4:
        for y in (-3,2):
            box(7,y,9,y+1,3,104)
        line(-10,-4,-10,4,3,104)
    elif i==5:
        for x,color in enumerate((11,4,22)):
            line(6+x,3,8+x,-3,3,color)
        line(-10,-5,-10,5,3,c+4)
    return im


def generate():
    garage = Image.new('P',(144,52*8))
    cars = Image.new('P',(30*16,30*8))
    silhouettes = bytearray()
    for i in range(8):
        side = profile(i)
        garage.paste(side,(0,i*52))
        small = side.resize((56,20),Image.Resampling.NEAREST)
        # White body, dark windows and tyre outlines on both monochrome adapters.
        dots = [v in (14,22,46,107,108,109,113) or 64<=v<104 for v in small.tobytes()]
        silhouettes.extend(sum(128>>k for k in range(8) if dots[j+k])
                           for j in range(0,len(dots),8))
        for a in range(16):
            cars.paste(sprite(i,a),(a*30,i*30))
    for im,name in ((garage,'garage'),(cars,'cars')):
        im.putpalette(COLORS.ljust(768,b'\0'))
        im.save(OUT/(name+'.png'))
    with (OUT/'extra-dac.inc').open('w') as f:
        table(f,'extra_dac',bytes(c>>2 for c in COLORS[len(PALETTE):]))
        print('dac_end:',file=f)
    with (OUT/'profiles.inc').open('w') as f:
        table(f,'profiles',silhouettes)


if __name__ == '__main__':
    generate()
