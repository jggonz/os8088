"""Washout Rally. A dirt bypass and a faster line through the river."""
import numpy as np
from voltscene import Scene
from voltferry import ribbon

# Canyon relief, sandstone, sand, brush, water, boulders, road, HUD,
# wake and dust, four glints.
SUN = bytes.fromhex("""
4b1f33 692237 832f30 9d3026 b43e22 c5502d dd642f e67946
a14036 b3553b c96a48 e48057 f39167 ffa478 ffb68a ffc79a
ad5d39 c77946 d98a50 e49b59 eca967 f9b877 ffce8b ffdc9b
35352a 454328 545022 676321 7c781e 97932b b7a735 e1bf45
164b51 136265 148079 1a9587 29aa96 47bea8 76d1b3 c6edd1
72534a 876052 996f5a b88768 cda17d e0b491 f1ccaa ffe5bb
86492e 9e5e36 bb7840 cc8b48 e49f57 f6b56a fbc77b ffd38b
f9cd83 71472a 5b362a 472925 341e22 281919 21151c 190f14
ffd38d ffdc98 ffe2a4 fff1c5 48d7c3 85ebda d5f9dd fffff5
38b5a9 68d2b9 a4e9ce fffbdb
""")


def layout():
    s = Scene('washout',SUN,1979)
    # Two lanes are legal between the same approach and exit gates.
    fork=s.spec['fork']
    i=fork['first']
    bypass=s.path.copy()
    for j in (i,i+1):
        bypass[j]=[fork['x'],s.path[j][1]]
    grid=s.grid(1,bypass[i-1:i+3])
    off,arc=ribbon(bypass,(512,768))
    alt=abs(off)<s.dist
    s.offset[alt]=off[alt]
    s.arc[alt]=arc[alt]
    s.dist=abs(s.offset)
    y,x=s.y,s.x
    # Paint the river and sample the physical surface at tile centers.
    axis=256+10*np.sin((x-240)/38)+6*np.sin((x-240)/18)
    width=14+39*np.clip(1-abs(x-240)/109,0,1)**.48
    water=width-abs(y-axis)
    water=np.minimum(water,np.minimum(x-172,520-x))
    wet=water[4::8,4::8]>0
    rows,cols=np.indices(grid.shape)
    ford=wet & (grid<113)
    grid[ford]=113+((rows+cols)%2)[ford]
    return s,grid,water


def paint():
    s,grid,water=layout()
    rand=s.seed.randrange
    box,dot,poly,line=s.box,s.dot,s.d.polygon,s.d.line
    x,y,dist,off,arc=s.x,s.y,s.dist,s.offset,s.arc
    a=np.asarray(s.im).copy()
    a[:]=137
    # The sides of the canyon have repeated narrow vertical gullies,
    # sharp ledges and illuminated caps. Quantize strata on a two-pixel grid.
    xx,yy=(x//2)*2,(y//2)*2
    edge=6*np.sin(xx/16+yy/24)+3*np.cos(yy/9)+2*np.sin(xx/4)
    rise=dist-53+edge
    high=np.minimum(rise,-water-12+edge*.6)[yy,xx]
    grooves=((xx//4+yy//23*7)%9)
    for n in range(4):
        height=n*26
        # Bright sandstone in the distance alternates with terracotta.
        for step,c in ((0,117),(4,121),(12,124),(14,127),
                       (17,129),(22,125),(24,130)):
            a[high>height+step]=c
        cut=(high>height+2)&(high<=height+12)
        a[cut&(grooves<3)]=118
        a[cut&(grooves==4)]=122
        a[cut&(grooves==7)]=120
    # Tire ruts follow the road through both branches.
    for width,ink in [(43,135),(41,136),(38,170),(35,169)]:
        a[dist<width]=ink
    for k in (-21,-12,12,21):
        lane=abs(off-k-np.sin(arc/26)*1.6)
        a[lane<1.8]=168
        a[(lane<.8)&(arc%29<25)]=167
    a[(dist<38)&(dist>35)&(arc%7<2)]=166
    # Channel through the canyon, visible shoals and semitransparent ruts.
    water=water+1.6*np.sin(x/4)+1.4*np.sin(y/6)
    for level,ink in ((-3,135),(0,147),(2,154),(5,153),(8,152),(12,151),(18,150)):
        a[water>level]=ink
    a[(dist<36)&(water>3)]=152
    a[(dist<36)&(water>1)&(water<10)]=154
    for k in (-19,-11,11,19):
        a[(abs(off-k)<1.8)&(water>2)]=151
    s.apply(a)

    def stone(u,v,r):
        # Polygonal light face, warm shadow, small top plane.
        dot(u+1,v+2,r,156)
        poly([(u-r,v+1),(u-r+1,v-r//2),(u,v-r),(u+r-1,v-r//2),
              (u+r,v+r//2),(u,v+r)],161)
        poly([(u-r,v+1),(u,v),(u+r,v+r//2),(u,v+r)],159)
        poly([(u,v-r),(u+r-1,v-r//2),(u+1,v-1),(u-r+2,v-1)],163)

    def sage(u,v,r):
        dot(u+2,v+3,r+1,140)
        dot(u,v,r,141)
        for dx,dy in [(-3,1),(1,2),(3,-1),(-2,-2),(0,-3)]:
            b=rand(142,145)
            dot(u+dx,v+dy,r//2,b)
            box(u+dx-1,v+dy-2,3,2,b+1)
            box(u+dx,v+dy-3,2,1,b+2)

    def cactus(u,v):
        box(u-3,v-20,6,22,140)
        box(u-2,v-21,4,22,143)
        box(u-2,v-20,1,20,145)
        for k in (-1,1):
            dx=6*k
            dy=rand(5,11)
            line((u,v-dy,u+dx,v-dy,u+dx,v-dy-7),140,4)
            line((u,v-dy-1,u+dx,v-dy-1,u+dx,v-dy-7),144,2)
            box(u+dx-1,v-dy-8,2,2,146)
        box(u,v-21,2,2,121)

    for _ in range(1300):
        u,v=rand(768),rand(512)
        if water[v,u]>0:
            continue
        if dist[v,u]<37:
            box(u,v,rand(1,4),1,rand(168,171))
        elif high[v,u]<0:
            box(u,v,rand(1,4),1,rand(133,137))
    for _ in range(490):
        u,v=rand(768),rand(512)
        if 46<dist[v,u]<72 and high[v,u]<5 and water[v,u]<-8:
            sage(u,v,rand(4,7))
        elif 44<dist[v,u]<57 and water[v,u]<2:
            stone(u,v,rand(3,7))
    for u,v in [(186,66),(246,59),(356,58),(475,60),(548,55),
                (388,178),(629,131),(704,361),(360,348),(436,466),
                (548,463),(109,393),(38,241),(138,251),(365,315)]:
        cactus(u,v)
    # The shallow water changes brightness as the current runs east.
    for _ in range(620):
        u,v=rand(170,516),rand(188,314)
        if water[v,u]>1:
            c=rand(188,192) if rand(3) else 153
            box(u,v,rand(2,6),1,c)
            if rand(4)==0:
                box(u+3,v-1,4,1,c)
    for u,v in [(178,242),(188,238),(197,218),(204,205),(196,277),
                (185,281),(280,306),(279,266),(286,274),(289,225),
                (320,264),(330,271),(361,228),(455,251),(483,266)]:
        stone(u,v,rand(4,9))
        box(u+4,v+4,6,1,191)
    s.markings(163,116,167)
    def flag(u,v,side):
        box(u,v-29,3,30,116)
        box(u,v-29,1,29,163)
        for j in range(14):
            n=abs(j-6)//2
            a=u+(3+j if side==1 else -j-1)
            box(a,v-27+n,1,13,187)
            box(a,v-27+n+j//3,1,5,121)
            box(a,v-14+n,1,1,116)
    for u,v,k in [(314,73,1),(326,173,1),(43,207,1),(127,206,-1),
                  (203,202,1),(277,202,-1),(211,329,1),(290,333,-1),
                  (569,89,1),(635,399,-1),(52,339,1),(130,310,-1)]:
        flag(u,v,k)
    # A fork sign on the approach. The left arrow leads to the longer
    # dry lane, the right arrow to the ford. The course runs clockwise.
    for u,v in [(174,314),(307,348)]:
        box(u-12,v-9,25,23,116)
        box(u-11,v-8,23,21,179)
        box(u-10,v-7,21,19,172)
        line((u,v+9,u,v+3,u-6,v-3),179,3)
        line((u,v+3,u+6,v-3),179,3)
        for dx in (-1,1):
            poly([(u+dx*8,v-6),(u+dx*8,v+1),(u+dx*1,v-6)],179)
        box(u-7,v+14,3,5,116)
        box(u+6,v+14,3,5,116)
    for u,v,side in [(482,53,1),(520,162,1),(532,450,-1),(351,447,-1)]:
        box(u-2,v-2,36,15,116)
        for a in range(u,u+32,8):
            line((a+3-2*side,v,a+3+side,v+5,a+3-2*side,v+10),172,2)
    s.save(grid)


if __name__=='__main__':
    paint()
