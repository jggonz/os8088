#!/usr/bin/env python3
"""One-time correction of the generated mono tiles (2026-11-30, QA-2).

The Codex-generated bricks-m.png drew the odd rows of each brick course
empty in the left bricks and checkered in the right ones, so the left 16
logical columns were far darker than the rest and the 64-px repeat showed
as a stripe on Hercules/CGA.  stone-m.png had two nearly empty column
groups (48 and 29 white of 256).  This script edits the SOURCE PNGs at the
logical-pixel level (64x32, each drawn as an 8x8 block) and is kept so the
edit is reproducible; nothing regenerates the art.  Idempotent.

  bricks: every non-mortar odd row of a course is recomputed as the
          checker partner of the row above (white where x+y is even and
          both horizontal neighbours above are white, wrapping at 64).
  stone:  every 8x8 logical block with fewer than STONE_MIN white pixels
          gets Bayer-ordered checker pixels added until it has STONE_MIN.

Usage: fixmono.py [--check]   (prints per-8-column densities either way)
"""
import sys, os
import numpy as np
from PIL import Image

D = os.path.dirname(os.path.abspath(__file__))
STONE_MIN = 18
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def load(n):
    im = np.array(Image.open(f'{D}/{n}-m.png').convert('L'))
    return (im[::8, ::8] > 127)


def save(n, l):
    im = np.kron(l.astype(np.uint8) * 255, np.ones((8, 8), np.uint8))
    Image.fromarray(im, 'L').save(f'{D}/{n}-m.png')


def fix_bricks(l):
    h, w = l.shape
    for y in range(h):
        if y % 8 in (1, 3, 5):
            for x in range(w):
                l[y, x] = ((x + y) % 2 == 0 and l[y - 1, (x - 1) % w]
                           and l[y - 1, (x + 1) % w])
    return l


def fix_stone(l):
    h, w = l.shape
    for by in range(0, h, 8):
        for bx in range(0, w, 8):
            blk = l[by:by + 8, bx:bx + 8]
            need = STONE_MIN - int(blk.sum())
            if need <= 0:
                continue
            cells = sorted(((BAYER[y % 4][x % 4], y, x)
                            for y in range(8) for x in range(8)
                            if (x + y) % 2 == 0 and not blk[y, x]))
            for _, y, x in cells[:need]:
                blk[y, x] = True
    return l


def dens(l):
    return [int(l[:, i:i + 8].sum()) for i in range(0, l.shape[1], 8)]


if __name__ == '__main__':
    for n, f in (('bricks', fix_bricks), ('stone', fix_stone)):
        l = load(n)
        print(n, 'before', dens(l))
        if '--check' not in sys.argv:
            l = f(l.copy())
            save(n, l)
        print(n, 'after ', dens(load(n)))
