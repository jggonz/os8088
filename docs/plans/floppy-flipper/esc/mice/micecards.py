#!/usr/bin/env python3
"""The same options on the CGA and the Hercules: crops, not plates.

    python3 docs/plans/floppy-flipper/esc/mice/micecards.py [SCRATCH]   # out/cards-cga.png, out/cards-herc.png

../ecards.py is imported and not changed: its `board` and `mouse` are replaced for one picture. A mouse there is a STAMP,
one picture at three places 22 lines apart (eprops.py), 152 to 176 by 164 to 185: so each option's board repeats every
22 lines, and what the stamp covers is drawn in every pose. The empty pose has no tail left in it.
"""
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(HERE))
import ecards as C  # noqa: E402

rect, both, grow, circ, line, Bits = C.rect, C.both, C.grow, C.circ, C.line, C.Bits
OUT = os.path.join(HERE, "out")
board0, mouse0 = C.board, C.mouse
POSES = ("in", "look", "sniff", "leap")
WOOD, DIM = (("row", 0, 2), "row"), (("chk", 0, 2), 0.25)               # (CGA, Hercules)


def arch(y):
    return both(circ(161, y, 8.6, 8.0), rect(152, y - 8, 159, y + 8))


def beast(pose, y):
    """The mouse alone, as ../ecards.py has him."""
    if pose == "in":
        return []
    q = mouse0(pose)
    at = next(i for i, s in enumerate(q) if isinstance(s[0], Bits))
    return q[at:]


def pits(x=177, c=1):
    """The edge of the pit, taken round the shelf."""
    return [(rect(159, 158, 180, 233), 0, 0), (rect(x, 158, x + 1, 214), c, 1), (rect(x, 215, x + 1, 232), ("row", 0, c), "row3"), (rect(166, 158, x, 159), c, 1)]


def joint(y, c=1, h="col", x1=176):
    return (rect(161, y, x1, y + 1), ("col", 0, c), h)


# each: (board, what of the shelf and the post a stamp has, before the mouse is laid on it)
def s_fixed():
    return pits() + board0(), lambda y: [(rect(152, y - 11, 159, y + 10), *WOOD), (both(grow(arch(y), 1.3), rect(152, y - 11, 159, y + 10)), 3, 1), (arch(y), 0, 0), joint(y - 11)]


def s_step():
    b = [(rect(148, 157, 180, 235), 0, 0), (rect(150, 162, 159, 229), *WOOD), (rect(150, 162, 152, 229), 3, 1), (rect(176, 162, 178, 229), 2, 1)]
    for y in (158, 229):
        b += [(rect(149, y, 178, y + 5), 2, 0.5), (rect(149, y, 178, y + 1), 3, 1), (rect(149, y + 4, 178, y + 5), 0, 0)]
    return b, lambda y: [(rect(152, y - 11, 159, y + 10), *WOOD), (rect(155, y - 11, 156, y + 10), 0, 0), (both(grow(arch(y), 1.3), rect(152, y - 11, 159, y + 10)), 2, 1), (arch(y), 0, 0),
                         (rect(161, y - 11, 176, y - 10), 2, "chk")]


def s_pillar():
    b = pits() + [(rect(149, 157, 160, 235), 0, 0), (rect(150, 162, 152, 230), 3, 1), (rect(153, 162, 159, 230), *WOOD)]
    for y in (157, 229):
        b += [(rect(148, y, 161, y + 6), 0, 0), (rect(149, y + (y > 200), 160, y + 2 + (y > 200)), 3, 1), (rect(149, y + 3 + (y > 200), 160, y + 4 + (y > 200)), 3, 1)]
    b += [(rect(x, y, x + 1, y + 1), 1, 1) for x in (164, 173) for y in (161, 230)]

    def one(y):
        return [(rect(152, y - 11, 159, y + 10), *WOOD), (both(grow(arch(y), 1.3), rect(152, y - 11, 159, y + 10)), 3, 1), (arch(y), 0, 0),
                (rect(152, y - 11, 160, y - 9), 3, 1), (rect(152, y + 9, 160, y + 10), 0, 0), joint(y - 11)]
    b += [(both(circ(154.5, y, 6.0, 3.0), rect(149, y - 3, 160, y + 3)), 3, 1) for y in (186, 208)]
    return b, one


def s_beam():
    b = pits() + [(rect(149, 156, 159, 241), 0, 0), (rect(150, 157, 159, 240), *WOOD), (rect(150, 157, 152, 240), 3, 1), (rect(150, 157, 159, 158), 3, 1)]
    for y in (160, 228):
        b += [(rect(149, y - 1, 177, y + 4), 0, 0), (rect(149, y, 176, y + 3), 1, 1)] + [(rect(x, y + 1, x + 1, y + 2), 0, 0) for x in (154, 164, 172)]

    def one(y):
        return [(rect(152, y - 11, 159, y + 10), *WOOD), (arch(y), 0, 0), (rect(152, y - 11, 176, y - 9), 0, 0), (rect(152, y - 11, 176, y - 10), 1, 1), (rect(152, y + 9, 176, y + 10), 1, 1)]
    b += [(rect(149, y, 152, y + 3), 1, 1) for y in (184, 206)] + [(rect(152, y + 1, 176, y + 2), 1, 1) for y in (184, 206)]
    return b, one


def s_pigeon():
    b = [(rect(148, 156, 180, 235), 0, 0), (rect(149, 157, 178, 234), 2, 0.5), (rect(149, 157, 178, 158), 3, 1), (rect(149, 157, 150, 234), 3, 1), (rect(152, 164, 176, 228), 0, 0),
         (rect(162, 159, 173, 163), 0, 0), (rect(163, 160, 172, 162), 3, 1)]
    return b, lambda y: [(rect(152, y - 11, 159, y + 10), *WOOD), (grow(arch(y), 0.8), 0, 0), (rect(152, y - 11, 176, y - 9), 2, 0.5), (rect(159, y + 8.5, 176, y + 10), 2, 0.5),
                         (rect(163, y - 11, 172, y - 10), 3, 1)]


def s_housing():
    b = [(rect(148, 156, 180, 235), 0, 0), (rect(150, 158, 152, 233), 1, 1), (rect(176, 158, 177, 233), 1, 1)]
    for y in (157, 229):
        b += [(rect(150, y, 178, y + 4), 1, 1)] + [(rect(x, y + 1, x + 1, y + 3), 0, 0) for x in (155, 172)]
    b += [(rect(152, y, 176, y + 2), 1, 1) for y in (185, 207)]

    def one(y):
        return [(rect(152, y - 11, 159, y + 10), ("chk", 0, 1), 0.25), (both(grow(arch(y), 1.6), rect(152, y - 11, 159, y + 10)), 3, 1), (arch(y), 0, 0), (rect(152, y - 11, 176, y - 10), 1, 1), (rect(152, y + 9, 176, y + 10), 1, 1)]
    return b, one


OPTIONS = dict(original=None, fixed=s_fixed, step=s_step, pillar=s_pillar, beam=s_beam, pigeon=s_pigeon, housing=s_housing)


def plate(card, key, poses):
    """The whole plate, the three mice in these poses, for a crop of it."""
    C.board, C.mouse = board0, mouse0
    keep = C.STAMPS["mouse"]
    if key != "original":
        b, one = OPTIONS[key]()
        C.board = lambda: b
        C.mouse = lambda p: [(rect(152, 164, 176, 185), 0, 0)] + one(C.MICE[0]) + beast(p, C.MICE[0])
    try:
        C.STAMPS["mouse"] = keep[:2] + (lambda: C.mouse("look"),)
        a = C.ground(card)
        box = keep[1]
        wn = C.cardbox(card, box)
        for k, p in enumerate(poses):
            one_ = C.draw(np.zeros((card.h, card.w), np.uint8), card, C.mouse(p), wn)[wn[1]:wn[3], wn[0]:wn[2]]
            y = C.place_line(card, box, 22 * k)
            a[y:y + one_.shape[0], wn[0]:wn[2]] = one_
    finally:
        C.board, C.mouse, C.STAMPS["mouse"] = board0, mouse0, keep
    return a


CROP = (112, 146, 212, 250)


def crop(card, a, z):
    x0, y0, x1, y1 = CROP
    return C.look(card, a[int(y0 * card.sy):int(y1 * card.sy), x0 * card.sx:x1 * card.sx], z)


def main():
    os.makedirs(OUT, exist_ok=True)
    for cn, card in C.CARDS.items():
        z = 2
        cols = []
        for key in OPTIONS:
            cols.append([crop(card, plate(card, key, p), z) for p in (("in",) * 3, ("look", "sniff", "in"))])
        w, h = cols[0][0].size
        for key, (a, b) in zip(OPTIONS, cols) if len(sys.argv) > 1 else ():            # for choose.html
            q = Image.new("RGB", (2 * w + 6, h), (70, 70, 80))
            q.paste(a, (0, 0)), q.paste(b, (w + 6, 0))
            q.convert("P", palette=Image.ADAPTIVE, colors=8).save(os.path.join(sys.argv[1], "%s-%s.png" % (key, cn)), optimize=True)
        o = Image.new("RGB", (len(cols) * (w + 6) - 6, 2 * (h + 6) - 6), (70, 70, 80))
        for i, c in enumerate(cols):
            for j, im in enumerate(c):
                o.paste(im, (i * (w + 6), j * (h + 6)))
        o.convert("P", palette=Image.ADAPTIVE, colors=8).save(os.path.join(OUT, "cards-%s.png" % cn), optimize=True)


if __name__ == "__main__":
    main()
