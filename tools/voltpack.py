"""Slice authored indexed masters into VOLTMEGA PARTS, without quantization."""
from pathlib import Path
import sys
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


if __name__ == '__main__':
    Path(sys.argv[2]).write_bytes(part(sys.argv[1]))
