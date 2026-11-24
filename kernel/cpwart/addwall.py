#!/usr/bin/env python3
"""addwall.py - the Wallpaper page's two icons, drawn as pixel art and added to
the CPWIDE.DAT sheets (SPEC.md 136.7.6). Run once from the repo root; it is kept
beside the sheets as the record of how the cells were made (no generation
service: the art is drawn here, pixel by pixel, in the sheets' own palette).

  cp-icons-16.png  256x32 (16 across, 2 down)  ->  176x48 (11 across, 3 down):
                   the 32 cells are re-laid in index order, cell 32 = Wallpaper
  cp-icons-32.png  384x32 (12 across)          ->  416x32: cell 12 = Wallpaper

Idempotent: a sheet already in its new size is left alone.
"""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PAL = [0x000000, 0x0000AA, 0x00AA00, 0x00AAAA, 0xAA0000, 0xAA00AA, 0xAA5500,
       0xAAAAAA, 0x555555, 0x5555FF, 0x55FF55, 0x55FFFF, 0xFF5555, 0xFF55FF,
       0xFFFF55, 0xFFFFFF]
KEY = 0xFF00FF


def rgb(i):
    v = KEY if i is None else PAL[i]
    return (v >> 16, (v >> 8) & 255, v & 255)


def picture(n):
    """A framed landscape: sky, sun, two hills, a ground. n = 16 or 32."""
    c = [[None] * n for _ in range(n)]
    s = n // 16                       # 1 or 2: the pixel scale

    def rect(x0, y0, x1, y1, col):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                c[y][x] = col
    x0, y0, x1, y1 = 1 * s, 2 * s, 14 * s - 1, 13 * s - 1
    rect(x0 + s, y0 + s, x1 + s, y1 + s, 8)      # a dark shadow, down-right
    rect(x0, y0, x1, y1, 0)                      # the frame
    rect(x0 + s, y0 + s, x1 - s, y1 - s, 9)      # the sky
    # hills: a triangle (light green) over a band of ground (green)
    top, bot = y0 + 4 * s, y1 - s
    for y in range(top, bot + 1):
        half = (y - top) * 7 // 8 + (1 if s == 1 else 2)
        cx = x0 + 5 * s
        for x in range(cx - half, cx + half + 1):
            if x0 + s <= x <= x1 - s:
                c[y][x] = 10
    rect(x0 + s, y1 - 3 * s + 1, x1 - s, y1 - s, 2)      # the ground
    rect(x0 + 9 * s, y0 + 2 * s, x0 + 10 * s + s - 1, y0 + 3 * s + s - 1, 14)  # sun
    rect(x0 + s, y0 + s, x1 - s, y0 + s, 15)     # a highlight along the top
    return c


def paste(im, col, cols, cell, n, c):
    px = im.load()
    ox, oy = (n % cols) * cell, (n // cols) * cell
    for y in range(cell):
        for x in range(cell):
            px[ox + x, oy + y] = rgb(c[y][x])


def main():
    p16 = os.path.join(HERE, "cp-icons-16.png")
    p32 = os.path.join(HERE, "cp-icons-32.png")
    old = Image.open(p16).convert("RGB")
    if old.size == (256, 32):
        new = Image.new("RGB", (176, 48), rgb(None))
        for n in range(32):
            cell = old.crop(((n % 16) * 16, (n // 16) * 16,
                             (n % 16) * 16 + 16, (n // 16) * 16 + 16))
            new.paste(cell, ((n % 11) * 16, (n // 11) * 16))
        paste(new, 0, 11, 16, 32, picture(16))
        new.save(p16)
    old = Image.open(p32).convert("RGB")
    if old.size == (384, 32):
        new = Image.new("RGB", (416, 32), rgb(None))
        new.paste(old, (0, 0))
        paste(new, 0, 13, 32, 12, picture(32))
        new.save(p32)


if __name__ == "__main__":
    main()
