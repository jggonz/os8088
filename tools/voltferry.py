"""Ferry Point GT. Paint the VGA master in the simulation's coordinate space."""
from math import cos, sin, pi, hypot
from random import Random
import numpy as np
from PIL import Image, ImageDraw
from voltgarage import COLORS
from voltworld import OUT, COURSES, RAMPS, table

LEVEL = 4
# 116 seawater, 124 pine, 132 sunlit grasses, 140 wharf, 148 plaster,
# 156 red tile, 164 road, 172 ship trim, 180 sand and 188 wave animation.
COAST = bytes.fromhex("""
043843 05505a 086069 07737b 15858a 329899 76c5b7 c7efd2
142e35 163e39 195344 236849 46844b 80a548 b0c757 dcec84
66502c 8c6532 b5853e d49e44 e6b04b f1c45d ffda77 ffe598
3d272c 5a3630 754333 965638 b87147 d18a50 e8aa64 ffcd81
544447 85716a a48770 bfa889 e1c496 f6daa3 ffe9bb fff5d5
641e26 842929 a73427 c3472d df5930 f87641 ff9754 ffbe6b
2e3444 3a4052 42485a 4b5264 555c6d 5e6474 727785 969391
082e38 0e453f 18583e 287454 4b976c 8db894 c6d3ab fdf3c8
92613d b27c44 cf9750 eeb966 f5cc7e ffdb91 ffe5a9 fff1c7
299596 52b3aa 97d6c6 d2f6dc
""")
assert len(COLORS)==116*3 and len(COAST)==76*3


def ribbon(path, shape):
    """Round each corner locally and measure signed offset and arc length."""
    path = np.array(path,dtype=float)
    points = []
    for i,p in enumerate(path):
        a,b = path[i-1],path[(i+1)%len(path)]
        def tangent(v):
            return p+(v-p)*min(.42,36/np.linalg.norm(v-p))
        u,v = tangent(a),tangent(b)
        for t in np.linspace(0,1,9):
            points.append((1-t)**2*u+2*t*(1-t)*p+t*t*v)
    # Limit projection to a box round each edge. Clockwise has land
    # on the left and the inner marina on the right.
    dist = np.full(shape,1000.)
    arc = np.zeros(shape)
    run = 0.
    for (a,b),(u,v) in zip(points,points[1:]+points[:1]):
        w,h = u-a,v-b
        length = hypot(w,h)
        if length<.001:
            continue
        r = np.s_[max(0,int(min(b,v))-100):min(shape[0],int(max(b,v))+101),
                  max(0,int(min(a,u))-100):min(shape[1],int(max(a,u))+101)]
        y,x = np.mgrid[r]
        t = np.clip(((x-a)*w+(y-b)*h)/length**2,0,1)
        near = np.hypot(x-a-t*w,y-b-t*h)
        closer = near<abs(dist[r])
        dist[r][closer] = np.where((y-b)*w>(x-a)*h,near,-near)[closer]
        arc[r][closer] = run+t[closer]*length
        run += length
    return dist,arc


def paint():
    rng = Random(1957)
    rand = rng.randrange
    im = Image.new('P',(768,512),118)
    im.putpalette(COLORS+COAST)
    d = ImageDraw.Draw(im)
    rect,poly,line,oval = d.rectangle,d.polygon,d.line,d.ellipse
    def box(x,y,w,h,c):
        rect((x,y,x+w-1,y+h-1),c)
    def dot(x,y,r,c):
        oval((x-r,y-r,x+r,y+r),c)
    def wave(x,y,c):
        line((x,y,x+3,y,x+5,y-2,x+9,y-2),c)
        box(x+7,y,2,1,c)
    for _ in range(3100):
        x,y=rand(768),rand(512)
        wave(x,y,rng.choice([117,119,119,120,121,188,189]))
    for x in range(0,768,11):
        for y in (464,477,486):
            wave(x,y+rand(-5,6),rng.choice([122,123,190,191]))
    # Land around the outside of the road, timber on the water side.
    path = COURSES[LEVEL]
    signed,arc = ribbon(path,(512,768))
    dist = abs(signed)
    y,x = np.indices(dist.shape)
    inner = Image.new('1',im.size)
    ImageDraw.Draw(inner).polygon(path,1)
    outside = ~np.asarray(inner)
    bank = outside & (y < 390+x//7+7*np.sin(x*.034)) & ((y>92)|(x<164)|(x>506))
    scene = np.asarray(im).copy()
    scene[bank] = 137
    scene[(dist<65)] = 140
    scene[dist<62] = 143
    scene[dist<60] = 145
    scene[(dist<60)&(y%5==0)] = 142
    scene[(dist<60)&(y%5==1)] = 146
    scene[(dist<60)&((x+(y//5%3)*17)%53==0)] = 143
    im.paste(Image.fromarray(scene,mode='P'))
    for _ in range(12500):
        u,v=rand(768),rand(512)
        if bank[v,u] and dist[v,u]>63:
            c=rand(134,140)
            line((u,v,u+rand(-1,2),v-rand(1,5)),c)
            if rand(14)==0:
                dot(u,v,1,160)
        elif 45<dist[v,u]<60:
            box(u,v,rand(1,7),1,rng.choice([144,146]))
    def tree(x,y,r):
        dot(x+3,y+5,r+2,124)
        dot(x,y,r+1,125)
        for j in range(28):
            a=rand(360)*pi/180
            w=rand(r)
            u,v=x+round(w*cos(a)),y+round(w*sin(a))
            color=rand(126,129)
            dot(u,v,3,color)
            dot(u-1,v-2,2,color+1)
            box(u-2,v-4,2,2,color+2)
            if j%5==0:
                box(u,v-2,2,2,161)
    for _ in range(550):
        u,v=rand(768),rand(512)
        if dist[v,u]>76 and bank[v,u]:
            tree(u,v,rand(5,13))
    # A whitewashed guard rail separates the sheds from the quay.
    rail = np.asarray(im).copy()
    rail[(dist>=65)&(dist<68)&bank] = 140
    rail[(dist>=67)&(dist<69)&bank] = 155
    im.paste(Image.fromarray(rail,mode='P'))
    def shed(x,y,w,h,roof):
        box(x+4,y+4,w+3,h+21,132)
        box(x,y,w,h+21,153)
        box(x,y+h,w,4,150)
        box(x,y+h+18,w,3,159)
        for u in range(x+5,x+w-15,20):
            box(u,y+h+6,15,10,172)
            box(u+1,y+h+7,13,4,119)
            for j in range(3):
                box(u+j*5,y+h+6,1,10,150)
            box(u,y+h+11,15,1,151)
            box(u,y+h+16,15,1,155)
        box(x-2,y,w+4,h,roof)
        for u in range(x-2,x+w+1,4):
            box(u,y,1,h,roof+2)
            box(u+1,y,1,h,roof+1)
            box(u+3,y,1,h,roof-1)
        box(x-2,y+h//3,w+4,2,roof+3)
        box(x-2,y+h-2,w+4,2,148)
        for u in (x+10,x+w-13):
            box(u,y+6,8,9,148)
            box(u-2,y+2,7,10,151)
            box(u-3,y+1,9,4,155)
            box(u-2,y+2,7,2,148)
    for args in [(3,56,78,45,159),(91,-16,60,48,150),(563,9,72,31,159),
                 (654,38,89,48,159),(709,119,65,27,150),(4,373,70,32,150),
                 (37,419,85,30,159),(219,444,53,24,159),(610,448,98,41,150)]:
        shed(*args)
    def post(x,y):
        box(x-3,y-1,8,7,140)
        box(x-2,y-5,5,9,141)
        box(x-2,y-4,2,8,145)
        oval((x-3,y-7,x+3,y-3),109)
        box(x-1,y-6,3,1,152)
    def crate(x,y):
        box(x+2,y+2,12,12,140)
        box(x,y,12,12,142)
        box(x,y,12,9,147)
        box(x+1,y+1,10,7,143)
        line((x+1,y+1,x+10,y+7),146,2)
        for u in (1,6,10):
            box(x+u,y+9,1,3,145)
    def ferry(x,y):
        # Bow at left. Build hull and upper decks from the waterline up.
        def deck(u,v,w,h,c):
            poly([(u,v+h//2),(u+6,v+6),(u+20,v),(u+w-9,v),(u+w,v+7),
                  (u+w,v+h-7),(u+w-9,v+h),(u+20,v+h),(u+5,v+h-6)],c)
        for j in range(50):
            wave(x+rand(7,153),y+rand(56,64),rng.choice([121,122,190,191]))
        deck(x-3,y+13,163,44,116)
        deck(x,y+12,158,43,159)
        deck(x,y+10,158,43,172)
        deck(x,y+5,158,43,174)
        deck(x,y,158,43,155)
        deck(x+3,y+2,152,39,151)
        for j in range(16):
            box(x+21+j*8,y+46,3,2,109)
        for j in (0,1):
            u,v=x+26+j*13,y-4-j*10
            w=114-j*28
            box(u,v,w,39,153)
            for k in range(0,w-5,8):
                box(u+3+k,v+31,6,5,172)
                box(u+3+k,v+31,6,1,120)
            box(u-2,v-2,w+4,32,155)
            box(u,v,w,28,152)
            for a in range(u+3,u+w,5):
                box(a,v+25,1,5,109)
            line((u,v+25,u+w,v+25),109)
        for u in (x+63,x+91):
            box(u,y-26,14,27,173)
            box(u+3,y-26,5,27,175)
            box(u,y-21,14,8,155)
            oval((u-1,y-30,u+14,y-23),155)
            oval((u+1,y-29,u+12,y-25),104)
        for u in (x+34,x+128):
            box(u,y-23,2,34,148)
            poly([(u+1,y-23),(u+14,y-20),(u+1,y-16)],160)
            box(u+1,y-21,7,2,155)
        for u in (x+12,x+143):
            line((u,y+33,u-12,y+59),140,2)
            line((u-1,y+33,u-13,y+59),155)
            post(u-12,y+59)
    ferry(214,1)
    # Tie the ferry to a pier that reaches the south quay.
    box(362,274,175,19,140)
    box(431,291,35,59,140)
    for v in range(274,347,5):
        box(362 if v<290 else 432,v,174 if v<290 else 33,4,145)
        box(362 if v<290 else 432,v,174 if v<290 else 33,1,146)
    for u in (365,405,481,532):
        post(u,289)
    crate(467,277)
    ferry(377,219)
    for u,v in [(186,52),(400,45),(413,49),(478,45),(355,164),(340,166),
                (504,168),(593,338),(385,340),(403,345),(279,287)]:
        crate(u,v)
    # Pier fingers and moored launches.
    for u in (216,280,344):
        box(u,156,17,78,140)
        box(u,156,16,73,145)
        for v in range(156,228,5):
            box(u,v,16,1,142)
        post(u+4,225)
        post(u+12,191)
        for x in (u+25,u+45):
            v=178+rand(20)
            oval((x-2,v+2,x+14,v+39),116)
            oval((x,v,x+12,v+34),155)
            box(x+2,v+8,9,22,rng.choice([160,118,151]))
            box(x+3,v+15,7,9,155)
            box(x+3,v+12,7,4,172)
            box(x+4,v+32,5,4,104)
    # A striped beacon marks entry to the return straight.
    u,v=731,420
    dot(u+4,v+7,23,132)
    dot(u,v,22,148)
    dot(u,v-2,21,152)
    for n in range(4):
        w=15-n
        box(u-w,v-n*13-13,w*2,14,159 if n%2 else 153)
        box(u-w,v-n*13-13,4,14,162 if n%2 else 155)
        box(u+w-5,v-n*13-13,5,14,157 if n%2 else 150)
    box(u-16,v-55,32,5,104)
    box(u-10,v-69,20,14,172)
    for i in (-8,-2,4):
        box(u+i,v-66,4,9,14)
    poly([(u-14,v-69),(u,v-81),(u+14,v-69)],159)
    box(u-1,v-85,2,7,104)
    # Fender posts, ropes and breakers along the wharf.
    last=None
    for j in range(0,int(arc.max()),19):
        yy,xx=np.where((arc>=j)&(arc<j+1)&(abs(signed-59)<.75))
        if not len(xx):
            continue
        u,v=int(xx[0]),int(yy[0])
        if last and hypot(u-last[0],v-last[1])<26:
            line([last,((u+last[0])//2,(v+last[1])//2+2),(u,v-4)],153)
        post(u,v)
        last=(u,v-4)
    # Road, red-and-ivory kerbs, staggered rubber and a broken centre line.
    scene=np.asarray(im).copy()
    def band(radius,c):
        scene[dist<radius]=c
    band(44,140)
    band(43,154)
    scene[(dist<43)&((arc//11)%2==0)]=159
    band(38,155)
    band(37,165)
    band(36,168)
    band(33,169)
    for shift in (-21,-13,12,20):
        axis=shift+2.7*np.sin(arc/36+shift*.03)+np.sin(arc/12)
        scene[(abs(signed-axis)<.95)&(np.sin(arc/48+shift)>.1)]=168
        scene[(abs(signed-axis)<.52)&(np.sin(arc/48+shift)>.5)]=167
    scene[(dist<.85)&(arc%29<13)]=154
    im.paste(Image.fromarray(scene,mode='P'))
    for v in (101,123):
        for u in (243,275,303):
            line((u-11,v-8,u+9,v-8,u+9,v+8,u-11,v+8),171)
    for u in range(312,328,4):
        for v in range(76,148,4):
            box(u,v,4,4,155 if (u+v)%8 else 104)
    for u,v,sign in RAMPS[LEVEL]:
        a=u-24 if sign==1 else u
        box(a,v-16,32,32,104)
        box(a+1,v-15,30,30,165)
        for b in range(-15,16):
            for t in range(23):
                if (t+abs(b)//2)%8<4:
                    box(a+(t if sign==1 else 31-t),v+b,1,1,14)
        box(u,v-15,8,30,107)
        box(u,v-15,2,30,155)
        for t in range(8):
            for b in (-16,14):
                box(a+t*4,v+b,4,2,159 if t%2 else 155)
    for u,v,side in ((510,52,1),(313,450,-1),(74,128,1)):
        for a in range(4):
            x=u+8*a
            box(x,v,8,12,104)
            line((x+4-side*2,v+1,x+4+side,v+5,x+4-side*2,v+10),14,2)
    for _ in range(1750):
        u,v=rand(768),rand(512)
        if 1<dist[v,u]<34 and im.getpixel((u,v))==169:
            box(u,v,rand(1,4),1,168)
    # Painted braking bars and chevrons on the eastern approach.
    for u in (476,484,492):
        for v in (89,128):
            line((u,v,u+4,v+6,u,v+12),154,2)
    for u,v in ((309,67),(331,169),(548,341)):
        box(u+1,v-21,2,21,140)
        box(u,v-22,1,22,155)
        for j in range(4):
            for k in range(5):
                box(u+2+k*3,v-22+j*3,3,3,155 if (j+k)%2 else 104)
    return im


if __name__=='__main__':
    paint().save(OUT/'ferry.png')
    with (OUT/'coast.inc').open('w') as f:
        table(f,'coast_dac',bytes(c>>2 for c in COAST))
