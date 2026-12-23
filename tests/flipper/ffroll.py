#!/usr/bin/env python3
"""ffroll.py - THE BALL'S ANIMATION AGAINST ITS TRAVEL (FLIPPER-SPEC 6.8, 12.4, 92.2).

    python3 tests/flipper/ffroll.py [vga cga herc] [--images 700]

The game played with real keys at both ball rates, and after every image, from the
model's own words (the ball's place now and an image ago):

  speed      [ffe_spd] is the travel by the model's measure - the greater of the two
             and 3/8 of the lesser, WHICHEVER WAY IT GOES - 60 at most, 0 at rest
  blur       a blur frame from FFB_ON a travel until under FFB_OFF, and no other time
  direction  the blur frame's, the nearest of eight to the travel's
  turn       the pole is the last image's turned by travel / 8 about the axis across it
             (an exact rotation, here), and the frame shown is one of its nearest
A long image turns no pole and finds no direction (92.2): its speed and blur are held.
Nothing is said unless slow travel each way, fast travel and rest were all met.
"""
import argparse
import math
import pathlib
import struct
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "tools"), str(R / "tests" / "flipper")]
import ffe1                                                 # noqa: E402
import ffe2                                                 # noqa: E402

A = ffe1.T.A
ON, OFF, B0 = A["FFB_ON"], A["FFB_OFF"], A["FFB_BLUR0"]
TURN = 12.0                                                 # degrees a turn may be out by
NEAR = 30.0                                                 # ...and a frame from the pole


def turned(p, dx, dy):
    """p rolled by (dx, dy) on a ball of radius 8, as Sim's page does."""
    d = math.hypot(dx, dy)
    tx, ty, a = dx / d, dy / d, d / 8
    par, perp = p[0] * tx + p[1] * ty, p[1] * tx - p[0] * ty
    q, z = par * math.cos(a) + p[2] * math.sin(a), p[2] * math.cos(a) - par * math.sin(a)
    return np.array([q * tx - perp * ty, q * ty + perp * tx, z])


def angle(a, b):
    c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def run(card, images):
    poles = np.array(ffe1.T._ball()[1].poles)
    said, bad = [], 0
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        a = {k: g.eat(k) for k in ("ffs_x", "ffs_y", "ffe_ox", "ffe_px", "ffe_spd", "ffe_blur", "ffe_bfr", "ffe_hide", "ffe_long")}
        w = lambda k, n, f: struct.unpack(f, m.read(a[k], n))              # noqa: E731
        print("==== %s: the ball's animation against its travel" % card)
        met = {}
        for rate, key, on in (("ball at half refresh", "Digit1", False), ("ball at every refresh", "Digit2", True)):
            g.setting(key, A["FFS_RATE2"], on)
            m.bp_exec(g.eat("..@ffe_t_end")); m.run(); assert m.wait_stop(60) == "breakpoint"
            pole, blur = np.array(w("ffe_px", 6, "<3h"), float), m.read(a["ffe_blur"], 1)[0]
            seen = dict(rest=0, slow_left=0, slow_right=0, slow_up=0, slow_down=0, fast=0, blurred=0, long=0)
            worst, total, turns, far = 0.0, 0.0, 0, 0.0
            for i in range(images):
                k = i % 240
                for name, down, up in (("Space", 4, 60), ("ShiftLeft", 90, 98), ("ShiftRight", 97, 105), ("ShiftLeft", 150, 220), ("ShiftRight", 165, 172)):
                    if k in (down, up):
                        m.key(name, down=k == down, up=k == up)
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                x, y = (struct.unpack("<H", m.read(a[n] + 1, 2))[0] for n in ("ffs_x", "ffs_y"))
                ox, oy = w("ffe_ox", 4, "<2H")
                dx, dy = ((v + 32768) % 65536 - 32768 for v in (x - ox, y - oy))
                hide, lng, spd, bfr = (m.read(a["ffe_hide"], 1)[0], m.read(a["ffe_long"], 1)[0], m.read(a["ffe_spd"], 1)[0], w("ffe_bfr", 2, "<H")[0])
                was, pole = pole, np.array(w("ffe_px", 6, "<3h"), float)
                hi, lo = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
                want = 0 if hide else min(60, hi + (3 * lo >> 3))
                blur = 1 if want >= ON else 0 if want < OFF else blur
                off = []
                if spd != want:
                    off.append("its speed is %d, its travel's %d" % (spd, want))
                if (bfr >= B0) != bool(blur):
                    off.append("a %s frame at a travel of %d" % ("blur" if bfr >= B0 else "roll", want))
                elif want and not lng:
                    if blur:
                        d = (math.atan2(dy, dx) / (2 * math.pi) * 8 - (bfr - B0) // 3 + 4) % 8 - 4
                        if abs(d) > 0.65:
                            off.append("the blur's direction is %d of 8, the travel's %.1f" % ((bfr - B0) // 3, math.atan2(dy, dx) / (2 * math.pi) * 8 % 8))
                    else:
                        e = angle(pole, turned(was, dx, dy)); turns += 1; total += e; worst = max(worst, e)
                        if e > TURN:
                            off.append("the pole's turn is %.0f degrees out" % e)
                if not blur and bfr < B0:
                    e = angle(pole, poles[bfr]); far = max(far, e)
                    if e > NEAR:
                        off.append("the frame shown is %.0f degrees from the pole" % e)
                if off:
                    bad += 1
                    if len(said) < 12:
                        said.append("%s, image %d, travel (%d, %d): %s" % (rate, i, dx, dy, "; ".join(off)))
                seen["long"] += lng; seen["blurred"] += blur; seen["rest"] += not want; seen["fast"] += want >= ON
                if 0 < want < OFF:
                    seen["slow_left"] += dx < 0; seen["slow_right"] += dx > 0; seen["slow_up"] += dy < 0; seen["slow_down"] += dy > 0
            m.bp_exec()
            for name in ("Space", "ShiftLeft", "ShiftRight"):
                m.key(name, down=False, up=True)
            print("     %-22s %d images: %s" % (rate, images, ", ".join("%s %d" % kv for kv in seen.items())))
            print("     %-22s %d turns, %.1f degrees out in the mean, %.1f at most; a frame %.0f from its pole at most"
                  % ("", turns, total / max(1, turns), worst, far))
            met = {k: v + met.get(k, 0) for k, v in seen.items()}
        for k, v in met.items():
            if not v and k != "long":
                bad += 1; said.append("%s was never met" % k)
        m.run(); m.key("Escape"); m.advance(frames=30)
    for s in said:
        print("     WRONG  " + s)
    print("==== %s: %s" % (card, "the animation is the travel's" if not bad else "%d IMAGES WRONG" % bad))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--images", type=int, default=700, help="images a rate")
    z = ap.parse_args()
    ffe2.build()
    sys.exit(0 if all([run(c, z.images) for c in z.cards]) else 1)
