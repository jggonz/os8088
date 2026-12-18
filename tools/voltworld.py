"""Volt Rally world authoring. Run from repo root with Python, Pillow and numpy."""
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw

OUT = Path('apps/volt/art')
# Clockwise courses on an eight-pixel grid. First point is the lap line.
COURSES = [
    [(320,112),(576,112),(672,208),(672,304),(576,400),(192,400),
     (96,304),(96,208),(192,112)],
    [(320,112),(608,112),(672,176),(672,336),(608,400),(448,400),
     (352,304),(272,304),(176,400),(96,320),(96,208),(192,112)],
    [(320,112),(528,112),(672,256),(672,336),(608,400),(304,400),
     (240,336),(240,264),(184,208),(128,264),(96,232),(96,184),(168,112)],
    [(320,112),(576,112),(672,208),(592,288),(672,368),(640,400),
     (208,400),(96,288),(96,224),(208,112)],
    [(320,112),(544,112),(672,240),(672,312),(584,400),(336,400),
     (240,304),(176,368),(96,288),(96,208),(192,112)]
]
RAMPS = [[(432,112,1),(368,400,-1)],[(432,112,1),(552,400,-1)],
         [(416,112,1),(416,400,-1)],[(432,112,1),(368,400,-1)],
         [(432,112,1),(488,400,-1)]]

# First sixteen entries double as title and car colors.
RGB = '''
060b20 111935 1b2852 284173 386399 4b94b1 116467 169587
5f3276 8b4ba8 50eeae 46edff d13354 ff507b ffd755 f4ffff
243044 2c394e 35455b 4b6171 8199a3 c1d6d5 d93646 ff5c49
12583f 18734b 328952 64ab52 94d95e e6f58d 153a35 0e2432
124375 185b8e 257daa 3fa7c3 95e1e1 71434c b66242 eb9146
2d2745 423550 685178 b2808a eac896 ffda9d f08034 f9b63e
101832 173458 237997 0dc7cf 8e2778 ef3a98 ffa6ca 662b45
563d4c 82534b b58057 daaa74 f8d18a 60362e 8d342c dc4932
'''
PALETTE = bytes.fromhex(RGB)


def landscape(level):
    # Draw in indexed color. Repeating 8-pixel motifs survive the adapter cuts.
    im = Image.new('P',(768,512),24)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(777+level)
    def box(x,y,w,h,c):
        d.rectangle((x,y,x+w-1,y+h-1),c)
    def panel(x,y,w,h,mid,top,bottom):
        box(x,y,w,h,bottom)
        box(x,y,w-1,h-2,mid)
        box(x,y,w-1,1,top)
        box(x,y,1,h-2,top)
    def tree(x,y):
        d.ellipse((x+3,y+4,x+15,y+15),30)
        d.ellipse((x,y,x+13,y+13),31)
        d.ellipse((x+1,y+1,x+12,y+11),25)
        for u,v in [(3,5),(6,2),(6,7)]:
            d.ellipse((x+u-2,y+v,x+u+4,y+v+4),26)
            box(x+u,y+v,3,2,27)
            box(x+u,y+v,1,1,28)
    def audience(x,y):
        box(x,y,16,16,1)
        for row in range(3):
            for i in range(4):
                a,b=x+i*4+row%2,y+row*5+1
                box(a,b+2,3,2,[11,15,13,14,7][(i+row*3)%5])
                box(a+1,b,2,2,44)
        box(x,y+15,16,1,20)
    def cargo(x,y,red):
        a,b,c=(62,23,55) if red else (33,36,1)
        box(x,y,32,16,31)
        panel(x,y,31,15,a,b,c)
        for u in range(3,30,4):
            box(x+u,y+2,1,9,b)
            box(x+u+1,y+3,1,9,c)
    def rock(x,y):
        d.polygon([(x+1,y+11),(x+5,y+2),(x+12,y),(x+15,y+7),(x+13,y+15)],56)
        d.polygon([(x,y+10),(x+3,y+3),(x+10,y),(x+13,y+6),(x+9,y+12)],58)
        d.polygon([(x,y+10),(x+3,y+3),(x+10,y),(x+8,y+6)],60)
        box(x+4,y+4,3,2,59)
    def neon(x,y):
        panel(x,y,16,16,40,9,48)
        panel(x+2,y+1,12,11,41,54,8)
        box(x+4,y+3,8,6,48)
        box(x+5,y+4,6,1,11)
        box(x+5,y+6,6,1,51)
        box(x+2,y+13,11,1,53)
    for y in range(0,512,16):
        for x in range(0,768,16):
            v = rng.integers(100)
            if level==0:
                box(x,y,16,16,32)
                if v<75:
                    for i,j in [(0,3),(9,12)]:
                        box(x+i,y+j,6,1,33)
                        box(x+i+3,y+j-1,3,1,34)
            elif level==1:
                box(x,y,16,16,57)
                if v<33:
                    rock(x,y)
                else:
                    box(x+6,y+4,3,1,58)
                    box(x+1,y+12,1,1,59)
            elif level==2:
                if v<46:
                    tree(x,y)
                else:
                    for u,w in [(5,2),(12,10)]:
                        box(x+u,y+w,1,2,26)
                        box(x+u+2,y+w-1,1,2,25)
            else:
                box(x,y,16,16,48)
                if v<45:
                    neon(x,y)
                else:
                    box(x,y,16,1,41)
                    box(x,y,1,16,41)
    for x in range(192,512,16):
        audience(x,32)
        audience(x,48)
    box(192,29,320,1,0)
    box(192,30,320,2,20)
    for x in range(192,512,32):
        panel(x,16,32,13,3,5,1)
        box(x+2,17,27,2,11)
        box(x+2,22,27,2,4)
    # Chevron direction boards at the braking points.
    for x,y,direction in [(544,48,1),(224,448,-1),(304,160,1),(448,352,-1)]:
        for a in range(x,x+48,8):
            box(a,y,8,16,0)
            for j in range(1,15):
                p=abs(j-8)//2
                box(a+(5-p if direction==1 else p),y+j,3,1,14)
    # Four italic letter tiles. Leave a black reveal around the sign.
    letters = ['1000110001100010101000100','0111010001100011000101110',
               '1000010000100001000011111','1111100100001000010000100']
    for u,v in [(352,160),(272,448),(304,16),(176,48)]:
        box(u,v,32,8,0)
        for j,char in enumerate(letters):
            for i,c in enumerate(char):
                if c=='1':
                    box(u+8*j+3+i%5-i//10,v+1+i//5,1,1,15 if i<15 else 11)
            box(u+8*j,v+7,8,1,13)
    if level==0:
        for y in range(176,336,16):
            for x in range(184,584,32):
                cargo(x,y,bool(rng.integers(2)))
    return im

def circuit(level):
    scene = np.asarray(landscape(0 if level == 4 else level)).copy()
    return road(scene, COURSES[level], RAMPS[level])


def road(scene, path, ramps, branch=()):
    """Common grip map for the built-ins and independently authored routes."""
    y,x = np.indices(scene.shape)
    dist = np.full(scene.shape,1000.)
    phase_x = np.zeros_like(scene,dtype=bool)
    straight = phase_x.copy()
    edges = list(zip(path,path[1:]+path[:1]))
    edges.extend(zip(branch,branch[1:]))
    for (a,b),(u,v) in edges:
        dx,dy = u-a,v-b
        t = np.clip(((x-a)*dx + (y-b)*dy)/(dx*dx+dy*dy),0,1)
        distance = np.hypot(x-a-t*dx,y-b-t*dy)
        closer = distance < dist
        phase_x[closer] = bool(dx)
        straight[closer] = not (dx and dy)
        dist = np.minimum(dist,distance)
    # Never splice a tree or container into a corner tile.
    near = dist.reshape(64,8,96,8).min(axis=(1,3)) < 44
    scene[near.repeat(8,0).repeat(8,1)] = 31
    scene[dist < 44] = 31
    stripe = ((np.where(phase_x,x,y)//8)%2 == 0)
    scene[dist < 43] = np.where(stripe,21,22)[dist < 43]
    scene[dist < 38] = 0
    scene[dist < 37] = 21
    scene[dist < 36] = 17
    scene[dist < 32] = 16
    scene[(dist<1)&stripe&straight] = 19
    scene[(dist<0.5)&stripe&~straight] = 19
    for u,v in [(320,112)]:
        for a in range(4):
            for b in range(16):
                scene[v-32+b*4:v-28+b*4,u-8+a*4:u-4+a*4] = 15 if (a+b)%2 else 0
        for i in range(3):
            for j in (-16,16):
                a,b=u-40-i*40,v+j
                scene[b-8:b+8,a-8:a+8]=16
                scene[b-6:b+6,a+5:a+7]=20
                scene[b-6:b-5,a-6:a+7]=20
                scene[b+5:b+6,a-6:a+7]=20
    # Paired tire marks on approach to the first bend.
    bend = path[1][0]
    for u in range(bend-40,bend,8):
        for v in (96,120):
            scene[v+1:v+3,u:u+8] = 1
            scene[v+5:v+7,u:u+8] = 1
    launch = set()
    for u,v,direction in ramps:
        slab = np.full((32,32),2,np.uint8)
        for b in range(32):
            for a in range(32):
                phase = (a+abs(b-16)//2)%8
                if phase < 4:
                    slab[b,a]=46 if phase<1 else 14
                if b<3 or b>=29:
                    slab[b,a] = 22 if (a//4)%2 else 15
        slab[:,24:]=0
        slab[:,24:26]=15
        slab[:,26:28]=14
        a=u-24 if direction==1 else u
        scene[v-16:v+16,a:a+32]=slab[:,::direction]
        launch.update((u//8,b) for b in range(v//8-2,v//8+2))
    return scene,launch,dist


def tiles():
    raw = []
    for level in range(len(COURSES)):
        im,launch,dist = circuit(level)
        for y in range(64):
            for x in range(96):
                tile = im[y*8:y*8+8,x*8:x*8+8].tobytes()
                group = 1 if (x,y) in launch else (0 if dist[y*8+4,x*8+4]<41 else 2)
                raw.append((group,tile))
    table = [bytes(64)]*256
    ids = {}
    for group,start,limit in [(0,0,120),(1,120,8),(2,128,128)]:
        counts = Counter(tile for g,tile in raw if g==group)
        match = [tile for tile,_ in counts.most_common(limit)]
        assert len(counts) <= limit, (group,len(counts),limit)
        table[start:start+len(match)]=match
        for number,tile in enumerate(match):
            ids[group,tile] = start+number
    # Two ripple patterns for wet driving. Unused road IDs remain
    # stable for VRC1 clients. These inks survive both mono conversions.
    assert not any(113<=i<120 for i in ids.values())
    for i in range(113,120):
        ripple = np.full((8,8),16,np.uint8)
        ripple[2,1:5] = 35
        ripple[4,4:7] = 21
        ripple[5,2:4] = 35
        table[i] = np.roll(ripple, 4*(i%2),axis=1).tobytes()
    return bytes(ids[t] for t in raw),table


def table(out,name,data):
    print(name+':',file=out)
    for i in range(0,len(data),24):
        print('    db '+','.join(map(str,data[i:i+24])),file=out)


def encode(data):
    """Literal runs and copies from earlier cells of this 6 KiB course."""
    out = bytearray()
    pos = 0
    pending = None
    while pos < len(data):
        # Binary search the longest earlier matching string.
        low, high = 3, min(131, len(data)-pos)+1
        while high-low > 1:
            mid = (low+high)//2
            if data.find(data[pos:pos+mid], 0, pos) >= 0:
                low = mid
            else:
                high = mid
        if low > 3:
            out.append(124+low)
            out.extend(data.index(data[pos:pos+low], 0, pos).to_bytes(2, 'little'))
            pending = None
            pos += low
        else:
            if pending is None or out[pending] == 127:
                pending = len(out)
                out.append(0)
            out[pending] += 1
            out.append(data[pos])
            pos += 1
    out.append(0)
    return out


def write_world(maps):
    # The VRC1 atlas is frozen. Ferry Point helped define its tiles but
    # its route and grid travel separately from the four built-ins.
    Image.frombytes('L',(96,64),maps[4*6144:5*6144]).save(OUT/'ferry-grid.png')
    builtins = COURSES[:4]
    with (OUT/'world.inc').open('w') as f:
        print('; Generated by tools/voltworld.py', file=f)
        print('vr_paths dw '+','.join(f'vr_course{i}' for i in range(len(builtins))),file=f)
        for i,path in enumerate(builtins):
            pairs = [str(v) for p in path[1:]+path[:1] for v in p]
            print(f'vr_course{i} dw '+','.join(pairs)+',0',file=f)
        print('world_maps dw '+','.join(f'map{i}' for i in range(len(builtins))),file=f)
        for i in range(len(builtins)):
            table(f, f'map{i}', encode(maps[i*6144:(i+1)*6144]))


def convert(mode,patterns):
    src = np.frombuffer(b''.join(patterns),np.uint8).reshape(256,8,8)
    if mode=='vga':
        return src
    cga = np.array([
        0,0,0,1,1,1,0,1,0,2,1,1,2,2,2,3,
        0,0,0,1,1,3,2,2,0,0,1,1,3,3,0,0,
        0,0,1,1,3,0,2,2,0,0,1,2,3,3,2,3,
        0,0,1,1,2,2,3,0,0,0,2,2,3,0,2,2],dtype=np.uint8)
    if mode=='cga':
        # The VGA gold arrows use the same bright ink as the driver.
        # Keep their red leading edge and leave the mono dithering alone.
        cga[14] = 3
        return cga[src]
    mono = (cga[src]==3).astype(np.uint8).repeat(2,axis=2)
    mono[:,:,::2] |= cga[src]==1
    mono[:,:,1::2] |= cga[src]==2
    if mode=='herc':
        mono = mono.repeat(2,axis=1)
    return mono


def render(mode,patterns,maps,preview):
    data = convert(mode,patterns)
    with (OUT/f'terrain-{mode}.inc').open('w') as f:
        print('; Generated by tools/voltworld.py', file=f)
        if mode=='vga':
            table(f,'vp_dac',bytes(c>>2 for c in PALETTE))
            packed = data.tobytes()
        elif mode=='cga':
            packed = ((data[:,:,::4]<<6) | (data[:,:,1::4]<<4) |
                      (data[:,:,2::4]<<2) | data[:,:,3::4]).tobytes()
        else:
            packed = np.packbits(data).tobytes()
        table(f,'vp_tiles',packed)
    if preview:
        index = np.frombuffer(maps,np.uint8).reshape(len(COURSES),64,96)
        for level in range(len(COURSES)):
            img = data[index[level]].transpose(0,2,1,3).reshape(64*data.shape[1],96*data.shape[2])
            out = Image.fromarray(img)
            out.putpalette(PALETTE if mode=='vga' else bytes.fromhex(
                '000000 55ff55 ff5555 ffff55' if mode=='cga' else '000000 ffffff'))
            out.save(f'{preview}-{mode}{level}.png')


if __name__=='__main__':
    import sys
    maps,patterns = tiles()
    write_world(maps)
    for mode in ('vga','cga','mono','herc'):
        render(mode,patterns,maps,sys.argv[1] if len(sys.argv)>1 else '')
