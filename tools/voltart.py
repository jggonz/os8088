"""Author Volt Rally circuits and masked sprites. Run at repository root."""
from collections import defaultdict, deque
from math import cos, sin, pi, hypot
from pathlib import Path
from struct import pack

from PIL import Image, ImageDraw

OUT = Path('apps/volt/art')
CIRCUITS = [[(160,43),(250,43),(284,74),(284,143),(246,172),
             *chicane,(76,172),(36,136),(36,80),(76,43)] for chicane in
            ([], [(207,172),(167,117),(126,117)])]
RGB = '060b20 111935 1b2852 284173 386399 4b94b1 116467 169587 5f3276 8b4ba8 50eeae 46edff d13354 ff507b ffd755 f4ffff'
PALETTE = bytes.fromhex(RGB)


def road_mask(points):
    def on_road(x,y):
        for (a,b),(c,d) in zip(points, points[1:] + points[:1]):
            u,v = c-a,d-b
            s = max(0, min(1, ((x-a)*u + (y-b)*v)/(u*u+v*v)))
            if hypot(a+s*u-x,b+s*v-y) <= 19:
                return True
        return False
    im = Image.new('1',(80,50))
    im.putdata([int(on_road(4*x+2,4*y+2)) for y in range(50) for x in range(80)])
    return im.tobytes()


def roads():
    (OUT/'roads.bin').write_bytes(b''.join(map(road_mask,CIRCUITS)))


def compress(data):
    """Literal lengths 1..127, copies 4..131 from earlier absolute offsets."""
    index = defaultdict(lambda:deque(maxlen=40))
    out = bytearray()
    pos = pending = 0
    while pos < len(data):
        q = index[data[pos:pos+4]]
        size = 0
        for offset in reversed(q):
            n = 4
            while n < 131 and pos+n < len(data) and data[offset+n] == data[pos+n]:
                n += 1
            if n > size:
                size,source = n,offset
            if size == 131:
                break
        if size:
            out += pack('<BH',size+124,source)
            pending = 0
        else:
            if not pending:
                pending = len(out)
                out.append(0)
            out[pending] += 1
            out.append(data[pos])
            if out[pending] == 127:
                pending = 0
        for i in range(pos,pos+max(1,size)):
            index[data[i:i+4]].append(i)
        pos += max(1,size)
    out.append(0)
    check = bytearray()
    i = 0
    while out[i]:
        n = out[i]
        i += 1
        if n >= 128:
            ref = out[i] + out[i+1]*256
            i += 2
            for j in range(n-124):
                check.append(check[ref+j])
        else:
            check += out[i:i+n]
            i += n
    assert check == data
    return out


def track(mode,num):
    mono = mode in ('mono','herc')
    vga = mode == 'vga'
    w,h = {'mono':(640,200),'herc':(720,348)}.get(mode,(320,200))
    def pt(x,y):
        return (int(x*2)+40,int(y*7/4)) if h>200 else (int(x*w/320),int(y))
    im = Image.new('P',(w,h))
    im.putpalette(PALETTE if vga else bytes.fromhex(
        '000000 ffffff' if mono else '000000 55ffff ff55ff ffffff'))
    d = ImageDraw.Draw(im)
    def box(x,y,u,v,c):
        d.rectangle([pt(x,y),pt(u,v)],c)
    def line(ps,c):
        d.line([pt(x,y) for x,y in ps],c)
    pink,ice,white,dim,mid = ((13,11,15,2,4) if vga else
                              (1,1,1,0,0) if mono else (2,1,3,0,1))
    # Crosshatch infield, industrial decking and inset lights.
    for y in range(18,200,8):
        for x in range(-16,340,8):
            if vga:
                box(x,y,x+6,y+6,1)
            d.point(pt(x,y),3 if vga else ice)
    for x in (-15,290):
        for y in range(21,200,31):
            box(x,y,x+44,y+27,0)
            box(x+1,y+1,x+43,y+26,dim)
            line([(x+1,y+25),(x+1,y+1),(x+42,y+1)],mid or white)
            for i in range(4,44,6):
                box(x+i,y+4,x+i+2,y+5,14 if vga else pink)
                line([(x+i,y+11),(x+i,y+20)],mid or ice)
    # Draw a continuous road by outlining segments and rounded joints.
    points = CIRCUITS[num]
    path = points + points[:1]
    def stroke(r,col,drop=0):
        for (x,y),(u,v) in zip(path,path[1:]):
            length = hypot(u-x,v-y)
            a,b = r*(v-y)/length,r*(x-u)/length
            d.polygon([pt(x+a,y+b+drop),pt(u+a,v+b+drop),
                       pt(u-a,v-b+drop),pt(x-a,y-b+drop)],col)
            d.ellipse([pt(x-r,y-r+drop),pt(x+r,y+r+drop)],col)
    stroke(25,0,4)
    stroke(24,8 if vga else 0,3)
    stroke(23,ice)
    stroke(22,mid if vga else 0)
    stroke(21,0)
    stroke(20,pink)
    for (x,y),(u,v) in zip(path,path[1:]):
        length = hypot(u-x,v-y)
        a,b = (u-x)/length,(v-y)/length
        for i in range(4,int(length)-4,10):
            for k in (-19,19):
                line([(x+a*j+b*k,y+b*j-a*k) for j in (i,i+4)],white)
    stroke(18,dim)
    if vga:
        stroke(17,3)
    stroke(16,1 if vga else 0)
    for (x,y),(u,v) in zip(path,path[1:]):
        length = hypot(u-x,v-y)
        a,b = (u-x)/length,(v-y)/length
        for i in range(4,int(length)-4,10):
            line([(x+a*j,y+b*j) for j in (i,i+3)],4 if vga else ice)
    for x,y,dx,dy in ((212,43,1,0),(284,110,0,1),(36,110,0,-1),(98,43,1,0)):
        for k in (-8,0,8):
            line([(x+dx*(k+p)-dy*q,y+dy*(k+p)+dx*q)
                  for p,q in [(-2,-4),(2,0),(-2,4)]],5 if vga else ice)
    for y in range(25,61,3):
        for x in range(154,166,3):
            box(x,y,x+2.9,y+2.9,white if ((x+y)//3)%2 else 0)
    # Volt monogram and italic stencil lettering.
    y = 96 if num == 0 else 73
    box(100,y-5,218,y+21,0)
    line([(101,y+18),(106,y-3),(217,y-3)],ice)
    line([(101,y+20),(212,y+20),(217,y-1)],pink)
    letters = ['1000110001100010101000100','0111010001100011000101110',
               '1000010000100001000011111','1111100100001000010000100']
    for j,char in enumerate(letters):
        for i,c in enumerate(char):
            if c == '1':
                px,py = 139+18*j+3*(i%5)-i//5,y+3*(i//5)
                box(px,py,px+2.9,py+2.9,white if i<15 else ice)
    d.polygon([pt(112+x,y+t) for x,t in
               [(11,0),(22,0),(13,6),(19,6),(2,18),(9,9),(2,9)]],
              14 if vga else pink)
    box(-20,0,340,15.99,0)
    return im


def pixels(row,bpp):
    step = 8//bpp
    return bytes(sum(row[x+i] << (8-(i+1)*bpp) for i in range(step))
                 for x in range(0,len(row),step))


def background(mode,num,bpp):
    im = track(mode,num)
    banks = {'vga':1,'herc':4}.get(mode,2)
    raw = im.tobytes()
    result = bytearray()
    for bank in range(banks):
        result.extend(bytes(8192*bank-len(result)))
        for y in range(bank,im.height,banks):
            result.extend(pixels(raw[y*im.width:(y+1)*im.width],bpp))
    return compress(bytes(result))


def sprite(mode,angle,shift,bpp):
    # W remains bright on monochrome. C is tinted in the blitter.
    car = ['.WWW..WWW..',
           'WCCWWWWCCW.',
           'WKKKCCKCCCW',
           'WCKKCCKKCCW',
           'WKKKCCKCCCW',
           'WCCWWWWCCW.',
           '.WWW..WWW..']
    missile = ['.....','.....','..C...WW...','.CWWWWWWW..','..C...WW...']
    a = angle*pi/8
    rocket = angle >= 16
    width = 12 if bpp==8 else 16
    mask = (1<<bpp)-1
    result = bytearray()
    for y in range(-6,6):
        row = []
        for x in range(width):
            dx = x-width//2-shift
            u = round(dx*cos(a)+y*sin(a))+5
            v = round(-dx*sin(a)+y*cos(a))+3
            c = '.'
            if 0<=u<11 and 0<=v<7:
                if rocket:
                    if v in (2,3,4):
                        c = missile[v][u]
                else:
                    c = car[v][u]
            # Keep the front brighter than the rear, and a narrow black sill.
            if not rocket and c=='W' and u<9 and bpp>1 and v not in (0,6):
                c = 'C'
            if c=='.' and abs(dx)<=6 and abs(y)<=5 and 0<=u<11 and 0<=v<7:
                c = 'K'
            row.extend(c*(2 if bpp==1 else 1))
        planes = [pixels([level if c==key else 0 for c in row],bpp)
                  for key,level in (('.',mask),('C',mask),('W',min(mask,15)))]
        for i in range(0,len(planes[0]),2):
            for plane in planes:
                result.extend(plane[i:i+2])
    return result


def generate(mode,bpp):
    banks = {'vga':1,'herc':4}.get(mode,2)
    stride = {'vga':320,'herc':90}.get(mode,80)
    rows = 348 if mode=='herc' else 200
    with (OUT/(mode+'.inc')).open('w') as f:
        print('; Generated by tools/voltart.py',file=f)
        def table(label,data):
            print('vp_'+label+':',file=f)
            for i in range(0,len(data),24):
                print('    db '+','.join(map(str,data[i:i+24])),file=f)
        if bpp==8:
            table('dac',bytes(c>>2 for c in PALETTE))
        table('rows',b''.join(pack('<H',y%banks*8192+y//banks*stride)
                              for y in range(rows)))
        for i in range(2):
            table('track'+str(i),background(mode,i,bpp))
        angles = [*range(16),*range(16,32,2)]
        table('cars',b''.join(sprite(mode,a,s,bpp) for a in angles
                              for s in ([0] if bpp==8 else [-1,1])))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    roads()
    for mode,bpp in [('vga',8),('mono',1),('herc',1),('cga',2)]:
        generate(mode,bpp)
