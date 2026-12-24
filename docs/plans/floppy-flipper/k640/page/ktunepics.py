#!/usr/bin/env python3
"""../tuning/*.png, TUNING.md's before and after.   python3 page/ktunepics.py SHOTDIR   (ktunecheck.js SHOTDIR takes the shots)"""
import os
import sys

from PIL import Image, ImageDraw

UP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICS = dict(a=((76, 505, 244, 600), ("now", "A", "A2")), b=((140, 215, 312, 415), ("now", "B")), c=((8, 255, 170, 375), ("now", "C")),
            d=((100, 530, 226, 600), ("now", "D")), all=((8, 215, 312, 600), ("now", "A2+B+C")))


def main(shots):
    os.makedirs(os.path.join(UP, "tuning"), exist_ok=True)
    for name, (box, which) in PICS.items():
        n, w, h = 2 if name == "all" else 3, box[2] - box[0], box[3] - box[1]
        out = Image.new("RGB", ((w * n + 8) * len(which) - 8, int(h * n * 1.2) + 14), (30, 28, 24))
        g = ImageDraw.Draw(out)
        for i, s in enumerate(which):
            im = Image.open(os.path.join(shots, s + ".png")).convert("RGB").crop(box).resize((w * n, h * n), 0).resize((w * n, int(h * n * 1.2)), 0)
            out.paste(im, (i * (w * n + 8), 14))
            g.text((i * (w * n + 8) + 4, 1), s, fill=(255, 220, 120))
        out.quantize(128).save(os.path.join(UP, "tuning", name + ".png"), optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
