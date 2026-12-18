"""Slice authored indexed masters into VOLTMEGA PARTS, without quantization."""
from pathlib import Path
import sys
import json
import struct
from PIL import Image

ART = Path('apps/volt/art')


def part(name):
    if name == 'garage':
        with Image.open(ART/'garage.png') as im:
            assert im.mode == 'P' and im.size == (144,416)
            return im.tobytes()
    if name in ('cars0','cars1'):
        with Image.open(ART/'cars.png') as im:
            assert im.mode == 'P' and im.size == (480,240)
            start = int(name[-1])*120
            return b''.join(im.crop((x,y,x+30,y+30)).tobytes()
                            for y in range(start,start+120,30) for x in range(0,480,30))
    raise ValueError(name)


def course(source):
    import os88lz
    data = json.loads(source.read_text())
    title = data['title'].encode('ascii')
    gates = data['gates']
    if not (1<=len(title)<=14 and all(32<=v<=95 for v in title)):
        raise ValueError('title needs 1..14 uppercase display cells')
    if not (3<=len(gates)<=20 and gates[-1]==[320,112] and
            all(16<=x<=751 and 36<=y<=495 for x,y in gates)):
        raise ValueError('invalid gates or missing finish')
    header = bytearray(512)
    struct.pack_into('<4s14sH',header,0,b'VRC1',title.ljust(14),len(gates))
    for i,(x,y) in enumerate(gates):
        struct.pack_into('<HH',header,20+i*4,x,y)
    header[116] = ('standard','headlamps','dust').index(data.get('effect','standard'))
    if 'fork' in data:
        first, west = data['fork']['first'], data['fork']['x']
        if not (2 <= first <= len(gates)-2 and
                16 <= west < min(gates[first-1][0],gates[first][0])):
            raise ValueError('invalid fork gates or alternate x')
        struct.pack_into('<BH',header,117,first,west)
    with Image.open(source.parent/data['grid']) as grid:
        if grid.mode!='L' or grid.size!=(96,64):
            raise ValueError('expected 96x64 tile IDs')
        tiles = grid.tobytes()
        if not any(120<=t<128 for t in tiles):
            raise ValueError('missing launch tiles')
    with Image.open(source.parent/data['scene']) as scene:
        if scene.mode!='P' or scene.size!=(768,512) or scene.getextrema()[1]>=192:
            raise ValueError('expected a 768x512 indexed scene in slots 0..191')
        palette = scene.getpalette()
        if len(palette)<192*3:
            raise ValueError('incomplete scene palette')
        header[128:356] = bytes(c>>2 for c in palette[116*3:192*3])
        streams = bytearray()
        for i in range(8):
            raw = scene.crop((0,i*64,768,i*64+64)).tobytes()
            z = os88lz.compress(raw,tight=True)
            if os88lz.decompress(z,os88lz.LZ4,len(raw))!=raw:
                raise ValueError('course did not round trip')
            struct.pack_into('<H',header,100+2*i,len(z))
            streams.extend(z)
    result = header+tiles+streams
    if len(result)>64512:
        raise ValueError(f'course is {len(result)} bytes, limit 64512')
    return result


if __name__ == '__main__':
    name = sys.argv[1]
    Path(sys.argv[2]).write_bytes(course(Path(name)) if name.endswith('.json') else part(name))
