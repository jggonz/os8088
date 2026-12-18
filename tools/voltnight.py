"""Afterhours V8. Freight railway, brick works and sodium loading lamps."""
import numpy as np
from voltscene import Scene

# Yard, masonry, brick, sodium light, cyan light, metal, raceway, HUD,
# freight and four cycling runway lamps. The headlamps lift 169 to 170/171.
NIGHT = bytes.fromhex("""
070420 0b062a 110b37 180f47 211459 301c68 412980 584391
120b30 211644 322359 48306e 5a3885 7658a0 9375bf a698e6
1b0b31 271039 381543 501c4a 662855 853858 994960 be5860
703144 96383b bd4f28 da6617 f48b19 ffad22 ffce59 fff4c3
101750 102168 113781 1455a7 1681ca 1abbe4 67faff daffff
090920 130e30 211c49 383664 504c86 726cad a698cd ddc7e3
0b072e 100935 181048 1d1459 211862 221962 343486 5456aa
100924 201252 371b70 72368f a84180 e16769 f88438 ffbb24
251135 491948 79265c 98356c c94469 f36368 f89578 ffeb98
0666ac 12a7e5 61eafa dfffff
""")


def paint():
    s = Scene('night',NIGHT,1982)
    box, dot, line, oval = s.box,s.dot,s.d.line,s.d.ellipse
    rand = s.seed.randrange
    # Small halftone steps keep the light pools legible at 320 by 200.
    def glow(u,v,r,inks):
        pix = s.im.load()
        for b in range(-r*2//3, r*2//3+1):
            for a in range(-r,r+1):
                x,y = u+a,v+b
                if 0<=x<768 and 0<=y<512:
                    d = (a*a+b*b*2)**.5/r
                    n = int(d*len(inks)+((x^y)&1)*.47+((y//2)&1)*.23)
                    if n<len(inks):
                        pix[x,y] = inks[n]

    def lamp(u,v):
        glow(u,v+3,17,(145,144,143,142,141,140))
        box(u-4,v-3,8,4,116)
        box(u-3,v,6,2,146)
        box(u-2,v,4,1,147)

    def fan(u,v):
        box(u+3,v+4,16,15,116)
        box(u,v,16,16,125)
        box(u,v,16,13,128)
        box(u,v,16,1,130)
        dot(u+7,v+6,6,117)
        for a,b in ((4,-2),(-4,2),(-2,-4),(2,4)):
            line((u+7,v+6,u+7+a,v+6+b),127,2)
        dot(u+7,v+6,1,130)

    def stack(u,v):
        oval((u-10,v-2,u+13,v+8),116)
        box(u-9,v-43,18,45,132)
        for b in range(v-42,v,3):
            for j,c in enumerate((136,135,134,133)):
                box(u-8+j*4,b,4,2,c)
            for a in range(u-7+(b%2)*3,u+8,6):
                box(a,b,1,2,132)
        oval((u-10,v-47,u+10,v-39),128)
        oval((u-8,v-46,u+8,v-41),116)

    def factory(x,y,w,h,doors=False):
        # Deep vertical facades, brick bond and clerestory glazing.
        v=y+h
        box(x+4,y+5,w+4,h+50,116)
        box(x,y,w,h+50,132)
        for b in range(v,v+49,3):
            for a in range(x+2+(b%2)*4,x+w-6,8):
                box(a,b,7,2,134+(a//11+b//7)%2)
        box(x-2,y-1,w+4,h+3,116)
        box(x-1,y-2,w+2,h-1,128)
        box(x,y,w,h-5,119)
        for a in range(x+5,x+w-16,40):
            box(a,y,1,h-5,118)
        for a in range(x+4,x+w-30,34):
            box(a,v+6,31,13,116)
            for col in range(5):
                box(a+1+6*col,v+7,5,4,141+col%2)
                box(a+1+6*col,v+12,5,5,144+col%2)
            if doors:
                box(a,v+28,30,22,116)
                for k in range(7):
                    box(a+2,v+29+3*k,26,2,126+max(0,3-k))
                lamp(a+15,v+23)
            else:
                box(a,v+28,31,14,116)
                for j in range(5):
                    box(a+1+6*j,v+29,5,12,143+j%3)
                box(a,v+35,30,1,116)
        if h>28:
            for a in range(x+8,x+w-25,56):
                fan(a,y+6)
                fan(a+16,y+6)
                line((a+10,y+22,a+10,y+25,a+40,y+25),126,2)
        if h>42:
            stack(x+w-21,v-11)

    def pallet(x,y):
        box(x+2,y+2,22,16,116)
        for b in range(y+12,y-1,-4):
            box(x,b,19,4,132)
            box(x,b,19,2,141)
            box(x+4,b+2,2,2,137)
            box(x+13,b+2,2,2,137)
        for i in range(3):
            box(x+i*7,y-3,5,4,143)

    def forklift(x,y):
        box(x-3,y+11,25,6,116)
        for a in (x,x+13):
            dot(a+2,y+12,4,116)
            dot(a+2,y+12,2,126)
        box(x,y+3,17,8,143)
        box(x,y+3,17,2,145)
        box(x+1,y-9,16,2,144)
        box(x+2,y-8,2,12,116)
        box(x+14,y-8,2,13,116)
        box(x+6,y-3,2,8,116)
        box(x+6,y+1,5,4,116)
        box(x+18,y-10,3,24,116)
        for b in (y+7,y+13):
            box(x+20,b,13,2,141)

    def fence(x,y,w):
        for a in range(x,x+w,4):
            line((a,y,a+9,y+13),125)
            line((a+9,y,a,y+13),125)
        box(x,y,w,2,128)
        for a in range(x,x+w,24):
            box(a,y-2,3,18,116)
            box(a,y-2,1,17,129)

    box(0,0,768,512,120)
    for x in range(0,768,40):
        box(x,0,1,512,119)
    for y in range(0,512,32):
        box(0,y,768,1,119)
    for _ in range(1150):
        box(rand(768),rand(512),rand(1,4),1,119)
    for args in [(-28,2,166,74),(163,-52,142,34,True),(341,-72,156,51,True),
                 (552,-38,175,58),(705,98,87,50,True),(705,284,123,61),
                 (157,175,204,50,True),(367,161,167,37),(537,234,70,46),
                 (222,270,98,24),(357,395,155,62),(92,445,195,42),
                 (-52,305,90,62,True)]:
        factory(*args)
    for x,y in [(150,76),(164,124),(358,296),(129,378),(431,57),
                (495,44),(507,56),(285,281),(317,298),(194,32),(81,408)]:
        pallet(x,y)
    for x,y in [(385,37),(229,40),(181,295),(340,276),(580,284),(114,382)]:
        forklift(x,y)
    for x,y,w in [(222,54,130),(316,159,141),(115,326,177),(205,452,118)]:
        fence(x,y,w)
    # Elevated freight line runs across both sides of the district.
    y=241
    box(0,y-7,768,45,116)
    for x in range(0,768,32):
        box(x,y-6,31,31,125)
        box(x,y-4,31,8,128)
        box(x,y+4,31,2,121)
    for x in range(0,768,8):
        box(x,y-19,4,16,126)
        box(x,y-18,1,14,129)
    for b in (y-17,y-7):
        box(0,b,768,3,116)
        box(0,b,768,1,130)
    for x in range(0,768,10):
        s.d.polygon([(x,y+8),(x+5,y+8),(x+1,y+15),(x-4,y+15)],143)
    for x in (24,144,603,721):
        box(x-10,y-6,20,41,116)
        box(x-9,y-6,18,38,126)
        box(x-8,y-5,16,7,128)
        lamp(x,y+13)

    a=np.asarray(s.im).copy()
    off,dist,arc=s.offset,s.dist,s.arc
    for w,c in [(47,116),(45,128),(44,130),(41,127),(40,164),(37,168),(34,169)]:
        a[dist<w]=c
    a[(dist>40)&(dist<45)&(arc%12<1)]=125
    for k in (-13,13):
        a[(abs(off-k)<.79)&(arc%31<14)]=130
    s.apply(a)
    # Cyan studs on the two curbs. Put pools beneath the lamp housings.
    for j in range(18,int(arc.max()),57):
        for side in (-1,1):
            yy,xx=np.where((arc>=j)&(arc<j+1.2)&(abs(off-side*43)<.8))
            if len(xx):
                u,v=int(xx[0]),int(yy[0])
                glow(u,v,20,(154,153,152,151,150,149,149))
                box(u-3,v-2,7,5,116)
                box(u-2,v-1,5,3,189+j%3)
                box(u-1,v-1,3,1,155)
    s.markings(179,116,128)
    for x,y,sign in [(517,56,1),(165,165,1),(321,448,-1),(573,338,-1)]:
        box(x-2,y-2,36,15,116)
        for u in range(x,x+32,8):
            line((u+3-2*sign,y,u+3+sign,y+5,u+3-2*sign,y+10),179,2)
    s.save(s.grid(3))


if __name__ == '__main__':
    paint()
