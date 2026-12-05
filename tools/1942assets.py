#!/usr/bin/env python3
"""Compile original or locally imported cartridge art to native 8088 graphics."""
import argparse
import importlib.util
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/'apps/1942/art'

def accelerated(s):
    if s['name'] in ('dir28_3','dir28_4','dir28_5','dir28_11','dir28_12','dir28_13'):return True
    return not s['name'].startswith(('font','dir','loop','pow','title')) and s['name'] not in ('carrier','ship','island','wing','roll')

def sources(rom=None):
    pal=json.loads((ART.parent/'palette.json').read_text())
    sprites=json.loads((ART/'sprites.json').read_text())
    byname={s['name']:s for s in sprites}
    for name,source in [('scout','blue'),('diver','blue'),('bomber','boss'),('heavy','boss'),('enemybank','enemy')]:
        sprites.append(dict(byname[source],name=name))
    world=None
    if rom:
        spec=importlib.util.spec_from_file_location('nes1942',ROOT/'tools/1942nes.py')
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        sprites,pal,world=mod.import_art(rom,sprites,pal)
    if not rom:
        byname={s['name']:s for s in sprites}
        sprites.append(dict(byname['scout'],name='secret'))
        sprites.append(dict(byname['pick'],name='bonus'))
        for base,source in [(0x10,'elite'),(0x28,'enemy'),(0x40,'scout')]:
            for i in range(8,16):sprites.append(dict(byname[source],name='dir%02x_%d'%(base,i)))
        for i in range(7):sprites.append(dict(byname['roll'],name='loop%d'%i))
        sprites.append(dict(byname['player'],name='wing',w=12,h=12,
                            pixels=bytes(bytes.fromhex(byname['player']['pixels'])[y*2*24+x*2] for y in range(12) for x in range(12)).hex()))
        for i in range(5):sprites.append(dict(byname['pick'],name='pow%d'%i))
        for base,source in [(0x10,'elite'),(0x28,'enemy'),(0x40,'scout'),(0x50,'blue'),(0x60,'diver')]:
            for i in range(8):sprites.append(dict(byname[source],name='dir%02x_%d'%(base,i)))
        for i in range(4):sprites.append(dict(name='title%d'%i,w=1,h=1,pixels='00'))
        pal['late_rgb']=pal['rgb']
    return sprites,pal,world
def word(n):return struct.pack('<H',n)
def checksum(data):return sum(data)&65535

def validate(pal,sprites):
    rgb=pal['rgb']
    if not 8<=len(rgb)<=256 or rgb[0]!=[0,0,0]:raise ValueError('palette requires black index 0 and 8..256 entries')
    if any(len(c)!=3 or any(type(v)is not int or not 0<=v<256 for v in c) for c in rgb):raise ValueError('invalid RGB')
    if len(pal['cga_map'])!=len(rgb) or any(type(v)is not int or not 0<=v<4 for v in pal['cga_map']):raise ValueError('invalid CGA map')
    if len(pal['cga'])!=3 or any(type(p['register'])is not int or not 0<=p['register']<64 for p in pal['cga']):raise ValueError('invalid CGA profile')
    for s in sprites:
        if not 1<=s['w']<=64 or not 1<=s['h']<=64:raise ValueError('invalid sprite size')
        pixels=bytes.fromhex(s['pixels'])
        if len(pixels)!=s['w']*s['h'] or max(pixels)>=len(rgb):raise ValueError('invalid sprite pixels')

def streams(s,pal,cga):
    w,h=s['w'],s['h'];pix=bytes.fromhex(s['pixels']);out=[]
    for phase in range(4):
        data=bytearray()
        if not cga:
            for y in range(h):
                row=pix[y*w+phase:(y+1)*w:4];x=0
                while x<len(row):
                    if not row[x]:x+=1;continue
                    end=x+1
                    while end<len(row) and row[end]:end+=1
                    data+=word(y*80+x)+bytes([end-x])+row[x:end];x=end
        else:
            sw=(w*5+3)//4;sh=(h*5+5)//6
            for y in range(sh):
                pairs=[]
                for group in range((sw+phase+3)//4):
                    mask=bits=0
                    for p in range(4):
                        x=group*4+p-phase
                        ink=pix[min(h-1,y*6//5)*w+min(w-1,x*4//5)] if 0<=x<sw else 0
                        mask=(mask<<2)|(0 if ink else 3)
                        bits=(bits<<2)|(pal['cga_map'][ink] if ink else 0)
                    pairs.append((mask,bits))
                x=0
                while x<len(pairs):
                    if pairs[x][0]==255:x+=1;continue
                    masked=pairs[x][0]!=0;end=x+1
                    while end<len(pairs) and pairs[end][0]!=255 and (pairs[end][0]!=0)==masked:end+=1
                    data+=word(y*80+x)+bytes([end-x,masked])
                    data+=bytes(v for pair in pairs[x:end] for v in pair) if masked else bytes(p[1] for p in pairs[x:end])
                    x=end
        out.append(data+b'\xff\xff')
    return out

def cga_program(s,pal,phase):
    w,h=s['w'],s['h'];pix=bytes.fromhex(s['pixels']);sw=(w*5+3)//4;sh=(h*5+5)//6
    code=bytearray()
    def emit(off,mask,bits,size):
        if mask==(1<<(size*8))-1:return
        disp=word(off)
        if size==2:
            if mask:code.extend(b'\x26\x81\xa5'+disp+word(mask))
            code.extend((b'\x26\x81\x8d' if mask else b'\x26\xc7\x85')+disp+word(bits))
        else:
            if mask:code.extend(b'\x26\x80\xa5'+disp+bytes([mask]))
            code.extend((b'\x26\x80\x8d' if mask else b'\x26\xc6\x85')+disp+bytes([bits]))
    for y in range(sh):
        pairs=[]
        for group in range((sw+phase+3)//4):
            mask=bits=0
            for p in range(4):
                x=group*4+p-phase
                ink=pix[min(h-1,y*6//5)*w+min(w-1,x*4//5)] if 0<=x<sw else 0
                mask=(mask<<2)|(0 if ink else 3)
                bits=(bits<<2)|(pal['cga_map'][ink] if ink else 0)
            pairs.append((mask,bits))
        x=0
        while x<len(pairs):
            mask,bits=pairs[x]
            if x+1<len(pairs) and mask!=255 and pairs[x+1][0]!=255:
                m,b=pairs[x+1];emit(y*80+x,mask|(m<<8),bits|(b<<8),2);x+=2
            else:emit(y*80+x,mask,bits,1);x+=1
    return code+b'\xcb'       # RETF: validated graphics program, ES:DI only


def bank(sprites,pal,cga):
    data=bytearray(b'N42C' if cga else b'N42V')+bytes(2)+word(len(sprites))+bytes(len(sprites)*2)
    records={}
    for i,s in enumerate(sprites):
        compiled=cga and accelerated(s)
        key=(s['w'],s['h'],s['pixels'],compiled)
        if key in records:
            struct.pack_into('<H',data,8+i*2,records[key]);continue
        records[key]=len(data)
        struct.pack_into('<H',data,8+i*2,len(data));start=len(data)
        data+=bytes([s['w']|(128 if compiled else 0),s['h']])+bytes(8)
        variants=[cga_program(s,pal,p) for p in range(4)] if compiled else streams(s,pal,cga)
        for p,stream in enumerate(variants):
            struct.pack_into('<H',data,start+2+p*2,len(data));data+=stream
    if len(data)>65500:raise ValueError('sprite bank exceeds one segment')
    struct.pack_into('<H',data,4,len(data));return data

def scene(pixels,pal,cga):
    if len(pixels)!=61440 or max(pixels)>=len(pal['rgb']):raise ValueError('invalid stage pixels')
    if cga:
        data=bytearray()
        for y in range(200):
            for x in range(0,320,4):
                b=0
                for p in range(4):b=(b<<2)|pal['cga_map'][pixels[(y*6//5)*256+(x+p)*4//5]]
                data.append(b)
    # VGA: the 256x240 pixels ROW-MAJOR, as committed. The guest splits the
    # planes while it copies the scene into the latches (n_scenecheck), and
    # lz4 finds the terrain's horizontal repeats in this order that it could
    # not in four 64x240 planes: ~21.5KB less file over the three scenes
    # (size pass vsp1, SPEC.md 101.2).
    else:data=pixels
    # No header: a scene is a PART of 1942.O88 (SPEC.md 101.2), whose row
    # carries its length, so the N42B tag and the length word it used to
    # validate a file against were bytes the guest only stepped over.
    return bytes(data)

def vga_cache(sprites):
    unique={(s['w'],s['h'],s['pixels']):s for s in sprites if accelerated(s)}
    size=sum(((s['w']+p+3)//4)*s['h'] for s in unique.values() for p in (0,2))
    padding=((65536-57600-size)//160)//4*4
    if padding<4:raise ValueError('VGA cache leaves no scrolling page margins')
    pagebytes=(240+padding)*80;cachebase=pagebytes*2+19200
    planes=[bytearray() for _ in range(4)];commands=[];entries=[];records={}
    for i,s in enumerate(sprites):
        if not accelerated(s):entries.append('0');continue
        key=(s['w'],s['h'],s['pixels'])
        if key in records:entries.append('n_cache%d'%records[key]);continue
        records[key]=i
        entries.append('n_cache%d'%i);commands+=['n_cache%d: dw n_cache%d_0,n_cache%d_2'%(i,i,i)]
        w,h=s['w'],s['h'];pix=bytes.fromhex(s['pixels'])
        for phase in (0,2):
            start=len(planes[0]);stride=(w+phase+3)//4;groups={}
            for y in range(h):
                row=[]
                for x in range(stride):
                    mask=0
                    for p in range(4):
                        sx=x*4+p-phase;v=pix[y*w+sx] if 0<=sx<w else 0
                        planes[p].append(v)
                        if v:mask|=1<<p
                    row.append(mask)
                x=0
                while x<stride:
                    if not row[x]:x+=1;continue
                    end=x+1
                    while end<stride and row[end]==row[x]:end+=1
                    groups.setdefault(row[x],[]).append((y*80+x,cachebase+start+y*stride+x,end-x));x=end
            # Group: plane-mask byte, run-count byte (<=255), then runs of
            # destination word, VRAM source word and length byte; mask 0 ends.
            commands+=['n_cache%d_%d:'%(i,phase)]
            for mask,runs in groups.items():
                for k in range(0,len(runs),255):
                    chunk=runs[k:k+255]
                    commands+=['    db %d,%d'%(mask,len(chunk))]
                    for dst,src,n in chunk:
                        if not 0<n<256:raise ValueError('VGA cache run length')
                        commands+=['    dw %d,%d'%(dst,src),'    db %d'%n]
            commands+=['    db 0']
    if len(planes[0])+cachebase>65536:raise ValueError('VGA cache exceeds offscreen memory')
    # The four planes INTERLEAVED, pixel order (plane p of byte i at 4i+p):
    # n_loadgfx splits them while it copies, and lz4 packs this order ~36%
    # shorter than four planes end to end (size pass vsp1, SPEC.md 101.2).
    if len(planes[0])%2:raise ValueError('VGA cache plane must be even (n_loadgfx copies pairs)')
    return bytes(planes[i%4][i//4] for i in range(4*len(planes[0]))),['N_PAGE_BYTES equ %d'%pagebytes,'N_PAGE_PAD equ %d'%(padding*80),'N_CACHE_START equ %d'%cachebase,'N_CACHE_BYTES equ %d'%len(planes[0]),'n_cacheindex: dw '+','.join(entries)]+commands

def write(path,data):
    if not path.exists() or path.read_bytes()!=data:path.write_bytes(data)

def build(out,rom=None):
    sprites,pal,world=sources(rom);validate(pal,sprites)
    out.mkdir(parents=True,exist_ok=True)
    inc=['; Generated adapter-native graphics.', 'N_ROM equ %d'%bool(world)]
    spec=importlib.util.spec_from_file_location('data1942',ROOT/'tools/1942data.py')
    data=importlib.util.module_from_spec(spec);spec.loader.exec_module(data)
    if rom:
        spec=importlib.util.spec_from_file_location('nes1942',ROOT/'tools/1942nes.py')
        nes=importlib.util.module_from_spec(spec);spec.loader.exec_module(nes)
        cart=nes.Cartridge(rom);campaign,audio=data.campaign(cart),data.sounds(cart)
    else:campaign,audio=data.fallback()
    tracks=data.gameplay_tracks();audio[14]=tracks[0];audio+=tracks[1:]   # 14, 23, 24
    inc+=data.assembly(campaign,audio)
    write(out/'1942-campaign.json',(json.dumps(campaign)+'\n').encode())
    write(out/'1942-audio.json',(json.dumps(audio)+'\n').encode())
    # An executable-resident bitmap is available before the first file read.
    font={s['name']:s for s in sprites}
    loading='1942  LOADING GRAPHICS'
    inc.append('n_loadingbits:')
    for y in range(8):
        row=[bytes.fromhex(font['font%d'%ord(c)]['pixels'])[y*8:y*8+8] for c in loading]
        bits=[sum((1<<(7-x)) for x,v in enumerate(r) if v) for r in row]
        inc.append('    db '+','.join(map(str,bits)))
    inc.append('N_LOAD_WIDTH equ %d'%len(loading))
    inc.append('n_enemyarts: dw n_enemyart,n_eliteart,n_bossart,n_blueart,n_scoutart,n_diverart,n_bomberart,n_heavyart,n_secretart')
    enemy_names=['enemy','elite','boss','blue','scout','diver','bomber','heavy','secret']
    byname={s['name']:s for s in sprites}
    inc.append('n_enemywidths: dw '+','.join(str(144 if world and n=='boss' else byname[n]['w']) for n in enemy_names))
    inc.append('n_enemyheights: dw '+','.join(str(96 if world and n=='boss' else byname[n]['h']) for n in enemy_names))
    write(out/'1942-sprites.json',(json.dumps(sprites)+'\n').encode())
    write(out/'1942-palette.json',(json.dumps(pal)+'\n').encode())
    if world:
        write(out/'WORLD.V42',world)
        meta=8+256+23*240;tiles=meta+1024
        cworld=bytearray(world[:tiles])
        for m in range(256):
            for y in range(16):
                row=[]
                for half in range(2):
                    t=world[meta+m*4+(y//8)*2+half];at=tiles+t*64+(y%8)*8
                    row+=world[at:at+8]
                scaled=[pal['cga_map'][row[x*4//5]] for x in range(20)]
                for x in range(0,20,4):
                    a,b,c,d=scaled[x:x+4];cworld.append(a<<6|b<<4|c<<2|d)
        struct.pack_into('<H',cworld,4,len(cworld))
        assert len(cworld)<=32768
        write(out/'WORLD.C42',cworld)
        inc+=['N_WORLD_V_SIZE equ %d'%len(world),'N_WORLD_V_SUM equ %d'%checksum(world),
              'N_WORLD_C_SIZE equ %d'%len(cworld),'N_WORLD_C_SUM equ %d'%checksum(cworld)]
    for i,s in enumerate(sprites):inc.append('n_%sart equ %d'%(s['name'],i))
    # CGA extents by logical width/height (validate() bounds both to 1..64).
    inc.append('n_cgawt: db '+','.join(str((w*5+3)//4) for w in range(65)))
    inc.append('n_cgaht: db '+','.join(str((h*5+5)//6) for h in range(65)))
    def emit(name,data):
        inc.append(name+':')
        for i in range(0,len(data),16):inc.append('    db '+','.join(map(str,data[i:i+16])))
    emit('n_dac',[v*63//255 for c in pal['rgb'] for v in c]);inc.append('N_COLORS equ %d'%len(pal['rgb']))
    if pal['late_rgb']==pal['rgb']:inc.append('n_latedac equ n_dac')
    else:emit('n_latedac',[v*63//255 for c in pal['late_rgb'] for v in c])
    emit('n_cgainks',pal['cga_map'])
    emit('n_cgaregs',[p['register'] for p in pal['cga']])
    cached,commands=vga_cache(sprites);inc+=commands
    write(out/'1942L.GFX',cached)
    inc+=['N_L_SIZE equ %d'%len(cached),'N_L_SUM equ %d'%checksum(cached)]
    for cga in (False,True):
        tag='C' if cga else 'V'
        split=next(i for i,s in enumerate(sprites) if s['name']=='loop0')
        if not cga:inc.append('N_SPRITE_SPLIT equ %d'%split)
        extra=bank(sprites[split:],pal,cga);write(out/('1942%sX.GFX'%tag),extra)
        inc+=['N_%sX_SIZE equ %d'%(tag,len(extra)),'N_%sX_SUM equ %d'%(tag,checksum(extra))]
        data=bank(sprites[:split],pal,cga);write(out/('1942%s.GFX'%tag),data)
        inc+=['N_%s_SIZE equ %d'%(tag,len(data)),'N_%s_SUM equ %d'%(tag,checksum(data))]
        for name in (() if world else ('SEA','REEF','PORT')):
            data=scene((ART/(name.lower()+'.idx')).read_bytes(),pal,cga);write(out/(name+'.'+tag+'42'),data)
            inc+=['N_%s_%s_SUM equ %d'%(name,tag,checksum(data))]
    # The static address tables that remove MUL/DIV from every draw operation
    # (n_yv, n_yc, n_xc) are built in bss by n_entry, not emitted here: 1,472
    # bytes of image that packed to ~1.1KB (size pass vsp1).
    write(out/'1942art.inc',('\n'.join(inc)+'\n').encode())
    print('1942 assets: %s, %d sprites'%('cartridge tiles and scrolling route' if world else 'original art',len(sprites)))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('-o',type=Path,default=Path('build'));ap.add_argument('--rom',type=Path);a=ap.parse_args();build(a.o,a.rom)
if __name__=='__main__':main()
