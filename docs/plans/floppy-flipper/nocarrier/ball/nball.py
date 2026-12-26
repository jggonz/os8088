#!/usr/bin/env python3
"""NO CARRIER's ball: characters 1 and 2 of the PC's set, in the colours a board
of 1990 would have sent them in.

    python3 nball.py        out/ beside this file

The drawing is ../../k640/ball/kball.py's `Char` (the first round's fifth
ball), the frames and the JSON are kball2.py's. Only the colours are this
file's. NO CARRIER never remaps its palette, so a ball has one set of 16; the
flash when it is struck is a palette program (kball2.py).
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "k640", "ball"))
import kball as B  # noqa: E402
import kball2 as Q  # noqa: E402

F, K, C, M, W, h = B.F, B.K, B.C, B.M, B.W, B.h
OUT = os.path.join(HERE, "out")
SCENES = ("offline", "online", "mom")


class Face(B.Char):
    one = None                      # the 16 colours
    hot = None                      # what the two sets of features flash to

    def __init__(self):
        self.pal = {s: self.one for s in B.STATES}
        super().__init__()

    def idle(self, state):
        return dict(ms=1000, frames=[[tuple(int(x) for x in c) for c in self.pal]])

    def flare(self, state):
        p, out = self.pal.astype(float), []
        for f in (1, 1, .72, .48, .28, .12):
            q = p.copy()
            for i in range(1, 4):
                for base, hot in zip((0, 4), self.hot):
                    q[base + i] = p[base + i] + (np.array(hot) - p[base + i]) * f
            out.append([tuple(int(x) for x in c) for c in q])
        return dict(ms=Q.HIT_MS, frames=out)


class Yellow(Face):
    """1Eh: yellow on blue, what a sysop's menu was."""
    name, no, title = "ansi-1E", 1, "1E: YELLOW AND BLUE"
    one = h("#482808 #f0a818 #ffe048 #fffcd0  #0c1448 #3454e0 #5480ff #7ca4ff"
            " #180c08 #281408 #381c0c #381c0c  #3c4890 #ffffff #ffffff #ffffff")
    hot = ((255, 255, 255), (170, 220, 255))


class Green(Face):
    """0Ah and its reverse A0h: the terminal's own green."""
    name, no, title = "ansi-0A", 2, "0A: THE TERMINAL'S GREEN"
    one = h("#0c4420 #28b848 #58f468 #d8ffc8  #38b058 #0c5430 #147440 #209050"
            " #04140c #04180c #08200c #08200c  #58e868 #a0ffa0 #c0ffb8 #e0ffd8")
    hot = ((240, 255, 230), (60, 220, 100))
    cga = [(K, K), (C, C), (W, W), (W, W), (K, K), (C, C), (C, C), (C, C),
           (K, K), (K, K), (K, K), (K, K), (W, W), (W, W), (W, W), (W, W)]


class White(Face):
    """0Fh and 4Fh: bright white, and white on red."""
    name, no, title = "ansi-0F", 3, "0F AND 4F: WHITE AND RED"
    one = h("#38405c #b4bcd8 #f0f4ff #ffffff  #480814 #b41c2c #f04038 #ff8c78"
            " #0c0c20 #14142c #1c1c3c #1c1c3c  #a05060 #ffffff #ffffff #ffffff")
    hot = ((255, 236, 120), (255, 170, 90))


FACES = [Yellow, Green, White]


# what the ball meets, from the city down to the bed
PLACES = [("plasma", 120, 60), ("skyline", 226, 150), ("the grid", 160, 215), ("rain", 60, 300), ("a roof", 160, 360), ("street", 60, 440),
          ("the dial", 88, 524), ("the desk", 200, 560), ("the hall", 290, 590), ("the quilt", 60, 640)]


def on_table(ball, plate):
    """Three rows, a scene each: the first face, the second, and between."""
    s, k, w, hh = ball.skin, 4, 40, 30
    img = B.sheet(80 + len(PLACES) * (w * k + 4), 48 + 6 * 147)
    F.label(img, (6, 6), "%d  %s" % (s.no, s.title), fill=(255, 220, 120), font=F.FONTB)
    for i, (say, x, y) in enumerate(PLACES):
        F.label(img, (82 + i * (w * k + 4), 28), say)
        for j in range(6):
            ball.reset()
            ball.advance(0, 24 / F.ASPECT if j % 2 else 3)
            a = plate.view(x - w // 2, y - hh // 2, w, hh, SCENES[j // 2], .4).copy()
            f, hx, hy = ball.pick("vga", False)
            B.put(a, f, w // 2 - hx, hh // 2 - hy, s.pal)
            B.paste(img, F.mag(a, k, k * 1.2), 80 + i * (w * k + 4), 46 + j * 147)
            F.label(img, (6, 100 + j * 147), SCENES[j // 2])
    return np.asarray(img)


def one(cls):
    ball = Q.Ball2(cls())
    s = ball.skin
    Q.out_glow(ball, ("vga", "CGA", "HERC"), OUT, "strip-%d-%s.png" % (s.no, s.name))
    B.out_json(ball, OUT, "nc-ball-%d.json" % s.no, dict(glow=Q.programs(s, ("vga",))))
    return on_table(ball, B.Plate("nocarrierb"))


def main():
    os.makedirs(OUT, exist_ok=True)
    with Q.ProcessPoolExecutor(3) as pool:
        got = list(pool.map(one, FACES))
    B.save(Image.fromarray(np.concatenate(got)), "on-the-table.png", OUT)


if __name__ == "__main__":
    main()
