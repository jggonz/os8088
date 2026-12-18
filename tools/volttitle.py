"""Convert the Volt Rally logo to native packed rows, run-length encoded."""
from itertools import groupby
from pathlib import Path

from PIL import Image

ART = Path('apps/volt/art')


def convert(name, width, height, bits, inks):
    with Image.open(ART / 'title.png') as src:
        logo = src.crop((0, 125, 2172, 650)).resize((width, height), Image.Resampling.BOX)
    pixels = []
    for r, g, b in logo.getdata():
        color = (0 if max(r, g, b) < 106 else 1 if r < 120 else
                 2 if g < 115 else 3 if b < 120 else 4)
        pixels.append(inks[color])
    step = 8 // bits
    packed = [sum(p << (8 - bits * (i + 1)) for i, p in enumerate(pixels[n:n+step]))
              for n in range(0, len(pixels), step)]
    data = []
    for value, group in groupby(packed):
        count = len(list(group))
        while count:
            data.extend([min(count, 255), value])
            count -= min(count, 255)
    data.append(0)
    if name == 'cga':
        from voltworld import encode
        data = encode(bytes(packed))
    with (ART / f'title-{name}.inc').open('w') as out:
        for n in range(0, len(data), 24):
            print('    db ' + ','.join(map(str, data[n:n+24])), file=out)


if __name__ == '__main__':
    convert('vga', 320, 72, 8, [0, 11, 12, 14, 15])
    convert('cga', 320, 72, 2, [0, 1, 2, 3, 3])
    convert('mono', 640, 72, 1, [0, 1, 1, 1, 1])
    convert('herc', 640, 126, 1, [0, 1, 1, 1, 1])
