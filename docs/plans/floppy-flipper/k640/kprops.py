#!/usr/bin/env python3
"""640K: everything on the table that moves, as pictures and records, on the VGA, the CGA and the Hercules.

    python3 docs/plans/floppy-flipper/k640/kprops.py            # out/props/*.png, out/k640-props.json, the two plates, KPROPS.md
    python3 docs/plans/floppy-flipper/k640/kprops.py --gifs DIR # and GIFs of each prop over the real plates, to look at

kcards.py has the pens, the two small cards' plates and the fittings that have a rest pose on them; this file has
what is no part of a plate (flippers, bug, card, part, disk, door), what each prop is driven by, and the checks.

THREE KINDS
  box    N pictures of one place, each the plate with the prop in it: one copy takes the last away and puts the
         next down, nothing is written twice. Outside what the strokes touch a pose IS the plate (asserted).
  stamp  a box whose picture is the same at several places (24 chips, 15 level lamps): kept once.
  loose  pictures with holes, kept once and drawn anywhere over anything, as the ball is; what they cover is put
         back from the picture (CGA, Hercules) or from a copy of what was under them (VGA).
A picture that is another one MIRRORED, or another one MOVED DOWN, says so (`mirror`, `shift`) and need not be kept.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import kcards as C
from kcards import A, CARDS, CGA, HERC, HY, IDX, VGA, circ, draw, grow, less, line, poly, rect, ring, taper, ti
from kcards import k

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PR = os.path.join(OUT, "props")
FPS = 35
HOLE = 255                                                 # a loose picture's holes, on every card


# ================================================================== what is no part of a plate
def flip_ends(name, q):
    """A flipper q of the way up its swing: pivot and tip, world points."""
    pv, tp = k.B_["flippers"][name]
    ln = math.hypot(tp[0] - pv[0], (tp[1] - pv[1]) * A)
    a = math.atan2((tp[1] - pv[1]) * A, tp[0] - pv[0]) + (-1 if tp[0] > pv[0] else 1) * 2 * math.pi * k.B_["swing"][name] / 1024 * q
    return pv, (pv[0] + ln * math.cos(a), pv[1] + ln * math.sin(a) / A)


def flipper(name, q):
    """Steel in a red rubber, a screw at the pivot. Lit from straight above, so that the right one is the left
    one mirrored, pixel for pixel."""
    p, t = flip_ends(name, q)
    r0, r1 = 6.6, 3.4                                      # the size the model has (k640.table.json's art_rb, art_rt)
    out, body = taper(p, t, r0, r1), taper(p, t, r0 - 1.9, r1 - 1.6)
    up = (0.0, -1.0)
    s = [(taper(p, t, r0, r1, 1.1), 0, 0, 0), (out, C.shade("red", 2, 3, out, up), 2, 1), (taper(p, t, r0 - 1.3, r1 - 1.1), ti("red", 1), 3, 0),
         (body, C.shade("wall", 3, 6, body, up), 3, None), (taper(p, t, r0 - 2.6, r1 - 2.35), None, None, 1)]
    a, b = (p[0] + (t[0] - p[0]) * 0.30, p[1] + (t[1] - p[1]) * 0.30), (p[0] + (t[0] - p[0]) * 0.84, p[1] + (t[1] - p[1]) * 0.84)
    s += [(line([a, b], 0.55), ti("wall", 2), None, None), (circ(p[0], p[1], 2.7), ti("wall", 1), 0, 0), (circ(p[0], p[1], 1.5), ti("gold", 4), 2, 1)]
    return s


# ---- the bug. Drawn in its own frame: u along the way it goes, v to its right; true units, about 18 long
def bug(way, leg, x=0.0, y=0.0, size=1.0):
    a = math.radians(way)
    ca, sa = math.cos(a) * size, math.sin(a) * size

    def at(u, v):
        return (x + u * ca - v * sa, y + (u * sa + v * ca) / A)

    def oval(u, v, ru, rv, g=0.0):
        n = [(u + (ru + g) * math.cos(j * math.pi / 12), v + (rv + g) * math.sin(j * math.pi / 12)) for j in range(24)]
        return poly([at(*q) for q in n])
    s, legs = [], []
    for j, (u, fan_) in enumerate(((2.2, 26), (-1.2, 0), (-4.4, -34))):        # three pairs; a gait of two tripods
        for sd in (-1, 1):
            b = math.radians(fan_ + (12 if (j + (sd > 0) + leg) % 2 else -12))
            legs.append([at(u, sd * 3.0), at(u + 6.8 * math.sin(b), sd * (3.0 + 5.4 * math.cos(b)))])
    feel = [[at(7.0, sd * 1.2), at(10.4, sd * (3.4 if leg ^ (sd > 0) else 2.2))] for sd in (-1, 1)]
    for q in legs + feel:
        s.append((line(q, 1.35), 0, 0, 0))
    shell = oval(-1.4, 0, 6.2, 4.7)
    s += [(oval(-1.4, 0, 6.2, 4.7, 1.0), 0, 0, 0), (oval(5.4, 0, 2.5, 2.9, 0.9), 0, 0, 0)]
    for q in legs + feel:
        s.append((line(q, 0.55), ti("beige", 5), 1, 1))
    s += [(oval(5.4, 0, 2.4, 2.8), ti("wall", 5), 2, 1), (oval(4.2, 0, 1.2, 4.0), 0, 0, 0), (shell, ti("amber", 3), 3, 1),
          (oval(-0.8, -1.0 if ca >= 0 else 1.0, 3.6, 2.2), ti("gold", 5), None, None), (line([at(-7.4, 0), at(4, 0)], 0.62), ti("amber", 1), 0, 0)]
    for u, v in ((0.9, 2.6), (0.9, -2.6), (-3.8, 2.3), (-3.8, -2.3)):
        s.append((circ(*at(u, v), 1.0), ti("red", 2), None, None))
    for sd in (-1, 1):
        s.append((circ(*at(6.3, sd * 1.5), 0.75), 0, None, None))
    return s


def bug_squash(x=0.0, y=0.0):
    """Caught: flat, wide, its legs out all round, its eyes crossed."""
    s = []
    for j in range(8):
        b = 2 * math.pi * (j + 0.5) / 8
        q = [(x + 5 * math.cos(b), y + 3.2 * math.sin(b) / A), (x + 10.6 * math.cos(b), y + 7.6 * math.sin(b) / A)]
        s += [(line(q, 1.4), 0, 0, 0), (line(q, 0.6), ti("beige", 5), 3, 1)]
    s += [(circ(x, y, 8.8, 5.4), 0, 0, 0), (circ(x, y, 7.8, 4.4), ti("amber", 3), 3, 1), (line([(x - 7, y + 0.2), (x + 2, y + 0.2)], 0.5), ti("amber", 0), 0, 0)]
    for v in (-1.7, 2.1):
        for sg in (-1, 1):
            s.append((line([(x + 3.0, y + v - 1.0 * sg), (x + 5.0, y + v + 1.0 * sg)], 0.5), 0, 0, 0))
    return s


def bug_puff(n, x=0.0, y=0.0):
    """The puff, and the word: a bug report closed."""
    s = []
    if n == 0:
        for j in range(8):
            b = 2 * math.pi * j / 8 + 0.2
            q = [(x + 5.0 * math.cos(b), y + 5.0 * math.sin(b) / A), (x + 9.4 * math.cos(b), y + 9.4 * math.sin(b) / A)]
            s += [(line(q, 1.7), 0, 0, 0), (line(q, 0.9), ti("gold", 5), 3, 1)]
        return s + [(circ(x, y, 3.4), 0, 0, 0), (circ(x, y, 2.4), ti("wall", 6), 3, 1)]
    for j in range(6):
        b = 2 * math.pi * j / 6 + 0.5
        s += [(circ(x + 10.4 * math.cos(b), y + 9.6 * math.sin(b) / A, 2.0), 0, 0, 0), (circ(x + 10.4 * math.cos(b), y + 9.6 * math.sin(b) / A, 1.1), ti("gold", 3), 2, 1)]
    w = C.Word(int(x) - 9, int(y) - 3, "FIXED")
    return s + [(rect(x - 11, y - 5, x + 11, y + 4), 0, 0, 0), (w, ti("wall", 6), 3, 1)]


def bug_hole(x=0.0, y=0.0):
    """Half way down a hole in the board: where it goes after its last place, and where it comes from."""
    s = [(circ(x, y, 6.6), 0, 0, 0), (ring(x, y, 5.6, 6.8), ti("gold", 2), 2, 1)]
    for sd in (-1, 1):
        q = [(x + sd * 1.4, y - 1.5), (x + sd * 3.0, y - 5.4), (x + sd * 5.2, y - 7.0)]
        s += [(line(q, 1.3), 0, 0, 0), (line(q, 0.55), ti("beige", 5), 3, 1)]
    s += [(circ(x, y - 0.6, 3.4), ti("wall", 5), 3, 1), (rect(x - 4, y + 0.9, x + 4, y + 4), 0, 0, 0)]
    for sd in (-1, 1):
        s.append((circ(x + sd * 1.4, y - 1.2, 0.8), 0, 0, 0))
    return s


# ---- the drive
DX = k.DR["door"][0][0]


def door(up):
    """The shutter across the drive's mouth, raised by so many lines."""
    y0, y1 = 366, 434 - up
    if y1 <= y0:
        return []
    s = [(rect(DX - 3, y0, DX + 3, y1), 0, 0, 0), (rect(DX - 2, y0, DX + 2, y1), ti("wall", 3), 3, 1), (rect(DX - 2, y0, DX - 1, y1), ti("wall", 5), None, None),
         (rect(DX + 1, y0, DX + 2, y1), ti("wall", 1), None, None)]
    for y in range(434 - 4, 366 + up, -8):                 # its slats move with it
        s += [(rect(DX - 2, y - up, DX + 2, y - up + 1), ti("wall", 0), 0, 0)]
    return s + [(rect(DX - 3, y1 - 3, DX + 3, y1), ti("red", 2), 2, 1), (rect(DX - 3, y1 - 4, DX + 3, y1 - 3), 0, 0, 0)]


def disk(off):
    """A 5.25 inch disk over the turntable: a black square, a hub, the long hole the head reads through. It ends where the
    door begins (DX - 4): a disk is read with the door shut too, and neither may have a pixel of the other's box."""
    x, y = k.DSK[0] + 1.5 + off, k.DSK[1]
    s = [(rect(x - 14, y - 12, x + 14, y + 12), 0, 0, 0), (rect(x - 13, y - 11, x + 13, y + 11, 1), ti("chip", 2), 3, 1),
         (rect(x - 12, y - 10, x + 13, y + 11, 1), ti("chip", 1), 0, 0)]
    s += [(rect(x - 11, y - 9, x + 3, y - 4), ti("beige", 5), 2, 1), (rect(x - 9, y - 8, x + 1, y - 7), ti("red", 2), 0, 0), (rect(x - 9, y - 6, x - 2, y - 5), ti("beige", 2), 0, 0)]
    s += [(circ(x - 0.5, y + 1.4, 4.4), 0, 0, 0), (ring(x - 0.5, y + 1.4, 3.0, 4.6), ti("wall", 4), 1, 1), (circ(x - 0.5, y + 1.4, 1.4), ti("wall", 2), 3, 1)]
    s += [(rect(x - 2, y + 6.4, x + 1, y + 10.4, 1.4), k.rD if off == 0 else 0, 1, 1), (rect(x + 8, y - 1, x + 10, y + 1), 0, 1, 1)]
    return [(C.both(q[0], rect(9.9, 380, DX - 4, 416)),) + q[1:] for q in s if not isinstance(q[0], C.Word)]


# ---- a card on its way into a slot, and a part on its way to the tape
def pcb(i, x=0.0, y=0.0):
    """An 8-bit card, face on: bracket at the left, gold at the foot, and what it does drawn in chips."""
    r = k.CARDC[i]
    n = len(C.E.R[r]) - 1
    s = [(rect(x - 12, y - 7, x + 12, y + 8), 0, 0, 0), (rect(x - 9, y - 6, x + 11, y + 4), ti(r, max(1, n - 2)), 1, 0.25), (rect(x - 9, y - 6, x + 11, y - 5), ti(r, n), 3, 1),
         (rect(x - 11, y - 6, x - 9, y + 6), ti("wall", 5), 3, 1), (rect(x - 5, y + 4, x + 8, y + 6), ti("gold", 4), 2, 1)]
    for j in range(-4, 8, 2):
        s.append((rect(x + j, y + 4, x + j + 1, y + 6), ti("gold", 1), 0, 0))
    ink, sp = ti("wall", 6), []
    if i == 0:                                             # VIDEO: a screen
        sp = [(rect(x - 5, y - 4, x + 6, y + 3), 0, 0, 0), (rect(x - 4, y - 3, x + 5, y + 2), ink, 3, 1), (rect(x - 3, y - 2, x + 4, y + 1), ti("blue", 1), 0, 0)]
    elif i == 1:                                           # SOUND: a note
        sp = [(rect(x - 4, y - 4.6, x + 6, y + 3.4), 0, 0, 0), (rect(x + 1, y - 4, x + 2, y + 2), ink, 3, 1), (rect(x + 1, y - 4, x + 5, y - 2.6), ink, 3, 1), (circ(x, y + 1.6, 1.8), ink, 3, 1)]
    elif i == 2:                                           # MEMORY: chips in a row
        sp = [(rect(x - 7 + 5 * j, y - 3.6, x - 3 + 5 * j, y + 2.4), 0, 0, 0) for j in range(3)] + [(rect(x - 6 + 5 * j, y - 3, x - 4 + 5 * j, y + 2), ink, 3, 1) for j in range(3)]
    elif i == 3:                                           # DISK: a platter
        sp = [(circ(x + 1, y - 0.8, 4.9), 0, 0, 0), (ring(x + 1, y - 0.8, 2.4, 4.1), ink, 3, 1), (circ(x + 1, y - 0.8, 0.9), ink, 3, 1)]
    else:                                                  # TURBO: a bolt
        b = [(x + 3, y - 4.4), (x - 1, y - 0.6), (x + 3, y - 0.8), (x - 1, y + 3)]
        sp = [(line(b, 2.2), 0, 0, 0), (line(b, 1.0), ink, 3, 1)]
    return s + sp


def part(x=0.0, y=0.0):
    s = [(rect(x - 5, y - 6, x + 6, y + 6, 2), 0, 0, 0), (rect(x, y - 6, x + 1, y + 6), ti("wall", 4), 1, 1), (rect(x - 3, y - 3, x + 4, y + 4, 1.5), ti("beige", 5), 3, 1)]
    return s + [(rect(x - 3, y - 1.6, x + 4, y - 0.6), ti("red", 2), 2, 0), (rect(x - 3, y + 1.0, x + 4, y + 2.0), ti("blue", 2), 2, 0)]


def spark(x=0.0, y=0.0):
    s = []
    for j in range(4):
        b = math.pi * (j + 0.5) / 2
        q = [(x + 0.5 + 2.4 * math.cos(b), y + 2.4 * math.sin(b) / A), (x + 0.5 + 7.0 * math.cos(b), y + 7.0 * math.sin(b) / A)]
        s += [(line(q, 1.6), 0, 0, 0), (line(q, 0.8), ti("wall", 6), 3, 1)]
    return s


# ================================================================================ the records
PROPS = []


def add(pid, kind, cls, driver, poses, box=None, places=None, cards="vga cga herc", play=None, note="", rest=None, drop="", mirror=None, shift=None):
    """poses: {name: strokes}. box: (x0, y0, x1, y1) world, whole eights
    across; of a loose thing the pixels past a byte its places stand at (the card's own copies; the VGA needs one). play: what is shown when, by the VIDEO
    card's level (a level not named is the last below it): [[pose, seconds], ...]; seconds None is until changed."""
    assert kind != "stamp" or box[0] % 4 == box[2] % 4 == 0, (pid, box)
    r = dict(id=pid, kind=kind, cls=cls, driver=driver, poses=poses, box=box, places=places, cards=cards.split(), play=play or {}, note=note,
             rest=rest or next(iter(poses)), drop=drop, mirror=mirror or {}, shift=shift or {})
    PROPS.append(r)
    return r


def box8(x0, y0, x1, y1):
    return (max(0, int(math.floor(x0 / 8.0)) * 8), int(math.floor(y0)), min(320, int(math.ceil(x1 / 8.0)) * 8), int(math.ceil(y1)))


def around(polys, pad=1.5):
    b = [s[0][1] for s in polys if not isinstance(s[0], C.Word)]
    return box8(min(q[0] for q in b) - 0.2, min(q[1] for q in b), max(q[2] for q in b) + 0.2, max(q[3] for q in b))


def records():
    # ------------------------------------------------------------------ MUST: the flippers
    for i, n in enumerate(("left", "right", "upper", "middle")):
        ps = {"p%d" % j: flipper(n, j / 5.0) for j in range(6)}
        ps = dict([("none", [])], **ps)
        add("flip_" + n, "box", "MUST", "fp[%d] / swing, the nearest of 6 (p0 is at rest)" % i, ps, around([s for q in ps.values() for s in q]), rest="none",
            play={0: [["p0..p5", None]]}, mirror={"p%d" % j: "flip_left" for j in range(6)} if n == "right" else {},
            drop="p2, p4: with p0 p1 p3 p5 a stroke still reads",
            note="`none` is the plate, needed once to take a pose away. The model shows any pose after any other")
    # ------------------------------------------------------------------ the bug
    ways = dict(e=8, ne=-52, se=50, s=92)
    ps = {}
    for w, a in ways.items():
        for l_ in (0, 1):
            ps["%s%d" % (w, l_)] = bug(a, l_)
    ps.update(squash=bug_squash(), puff=bug_puff(0), fixed=bug_puff(1), hole=bug_hole())
    add("bug", "loose", "FAST", "bug_i, bug_on, bug_t; EV BUG", ps, box=[0], places=[list(p) for p in k.BUG],
        play={0: [["WAY0", 0.5]], 2: [["WAY0", 0.38], ["WAY1 a third of the way on", 0.06], ["WAY0 two thirds on", 0.06]],
              "BUG": [["squash", 0.11], ["puff", 0.09], ["fixed", 0.45]]},
        mirror={"w0": "e0", "w1": "e1", "sw0": "se0", "sw1": "se1"},
        note="ways by place, towards the next: e se ne se se e se s s sw w w hole. DEBUG halves the times. On the CGA and the Hercules a centre is taken to a multiple of 4 across",
        drop="ne0 ne1 (one place uses them: se does); hole; puff")
    # ------------------------------------------------------------------ struck things
    for i in range(3):
        ps = {q: C.cap(i, q) for q in ("rest", "up", "down")}
        x, y = k.BUMP[i]
        add("cap%d" % i, "box", "FAST", "EV CAP(%d)" % i, ps, box8(x - 10.4, y - 10.6, x + 10.4, y + 8.7),
            play={0: [["up", 0.11], ["rest", None]], 2: [["up", 0.11], ["down", 0.06], ["rest", None]]}, drop="down",
            note="VGA: the palette's own ring of charge plays with it")
    ps = {q: C.sling(q) for q in ("rest", "kick", "back")}
    add("sling", "box", "FAST", "EV SLING", ps, box8(63, 477, 95.9, 519), play={0: [["kick", 0.11], ["rest", None]], 2: [["kick", 0.09], ["back", 0.06], ["rest", None]]}, drop="back")
    ps = {q: C.speaker(q) for q in ("rest", "out", "inn")}
    sr = 0.8 * k.SPK_R + 1
    add("speaker", "box", "FAST", "EV SPEAKER (never before a SOUND card)", ps, box8(k.SPK[0] - sr, k.SPK[1] - sr + 1, k.SPK[0] + sr, k.SPK[1] + sr - 1),
        play={0: [["out", 0.09], ["rest", None]], 1: [["out", 0.09], ["inn", 0.06], ["rest", None]], 2: [["out", 0.09], ["inn", 0.06], ["out", 0.06], ["rest", None]]},
        drop="inn", note="VGA: its rings are the lamps `speaker`, lit in the poses")
    ps = {q: C.switch(q) for q in ("on", "mid", "slam", "off")}
    add("switch", "box", "FAST", "kickback; EV SWITCH throws it, EV SWITCHLIT or a new ball puts it back", ps, box8(13, 519, 33, 537),
        play={0: [["off", None]], 1: [["slam", 0.09], ["off", None]], 2: [["mid", 0.06], ["slam", 0.11], ["off", None]],
              "SWITCHLIT": [["mid", 0.09], ["on", None]]}, drop="mid", note="VGA: its red is the lamp `switch`")
    # ------------------------------------------------------------------ the drive
    ps = dict(open=[], shut=door(0), up1=door(17), up2=door(34), up3=door(51))
    add("door", "box", "MUST", "gate; it opens on the first CARD(3)", ps, box8(DX - 3, 366, DX + 3, 434),
        play={0: [["up2", 0.11], ["open", None]], 1: [["up1", 0.09], ["up2", 0.09], ["up3", 0.09], ["open", None]]},
        note="shut is how a game begins", drop="up1 up3", shift=dict(up1="shut, 17 up", up2="shut, 34 up", up3="shut, 51 up"))
    ps = dict(none=[], in1=disk(20), in2=disk(8), seat=disk(0))
    add("disk", "box", "FAST", "state DRIVE, timer", ps, box8(10, 391, 44, 415.5),
        play={0: [["seat", None]], 1: [["in1", 0.09], ["in2", 0.09], ["seat", None]], "last 0.18 s": [["in2", 0.09], ["in1", 0.09], ["none", None]]},
        note="the ball is under it: do not draw the ball from in2 to in2. VGA: the slot in the jacket shows the run `disk`, so the disk turns", drop="in1")
    add("head", "box", "SLOW", "state DRIVE, timer", {"t%d" % j: C.head(j) for j in range(4)}, box8(10, 416, 34, 431),
        play={0: [["t0", None]], 1: [["t1", 0.11], ["t2", 0.11], ["t1", 0.17], ["t3", 0.11], ["t2", 0.11], ["t3", 0.23]]}, drop="t2",
        note="while `seat` shows, round and round; t0 when the disk goes")
    # ------------------------------------------------------------------ building it up
    add("card", "loose", "FAST", "EV CARD(i), over slot i", {k.SLOT_NAMES[i].lower(): pcb(i) for i in range(5)}, box=[0], places=[[x, 58] for x in k.SLOTS],
        play={0: [["at line 72", 0.09], ["at its level's lamp", 0.11]], 1: [["at line 58", 0.06], ["line 72", 0.06], ["2 lines past its lamp", 0.06], ["at its lamp", 0.14]]},
        note="one picture a card, moved. Its level's lamp is at line 89 - 11 x (level - 1); it goes, and the lamp is lit")
    add("part", "loose", "FAST", "EV PART(n), over the tape's place n - 1", dict(part=part(), spark=spark()), box=[0], places=[[x, 142] for x in k.TPX],
        play={0: [], 1: [["part at line 128", 0.06], ["part at 136", 0.06], ["spark at 141", 0.06]]}, drop="spark", note="then the lamp `parts` n - 1 is lit")
    add("chip_out", "loose", "FAST", "EV CHIP(i); and back when `drops` fills", dict(up=C.loose_chip("up"), tilt=C.loose_chip("tilt"), bits=C.loose_chip("bits")),
        box=[0, 2], places=[list(c) for c in k.CHIPS],
        play={0: [["tilt", 0.09]], 1: [["up", 0.06], ["tilt", 0.09], ["bits", 0.06]], "refill": [["up", 0.09]]}, drop="bits",
        note="the socket goes empty on the event (VGA: the lamp `chips`), so nothing waits for the picture. Back: chip i starts 0.02 s x i after the refill; lamp on when `up` ends",
        mirror=dict(tilt_l="tilt: throw it left if the ball came from the right"))
    # ------------------------------------------------------------------ the keyboard, the button
    ps = dict(up=C.bar("dark"), lit=C.bar("lit"), down=C.bar("down"))
    add("anykey", "box", "SLOW", "state WAIT; EV LAUNCH", ps, box8(110, 578, 212, 599),
        play={0: [["lit", 0.4], ["up", 0.4]], "LAUNCH": [["down", 0.14], ["up", None]]}, shift=dict(down="up (VGA: lit is its lamp), 2 down"),
        note="VGA: up and down only, lit is the lamp `anykey`. It goes down under whoever pressed any key")
    for c, i in (("h", 12), ("a", 7)):
        x0, y0, x1, y1 = k.KEYS[i]
        add("key_" + c, "box", "AMBIENT", "state WAIT, 6 s of nobody", dict(up=C.keycap(i, "up"), down=C.keycap(i, "down")), box8(x0, y0, x1, y1),
            play={0: [["down", 0.11], ["up", None]]}, shift=dict(down="up, 2 down"),
            note="pressed by nobody: H, A, H, A, 0.25 s apart, then 6 s of nothing" if c == "h" else "")
    add("turbo", "box", "FAST", "turbo", dict(out=C.turbo("out")) | {"in": C.turbo("in")}, box8(k.TBX, k.TBY, k.TBX + 44, k.TBY + 16), play={0: [["in", None]]}, note="VGA: lit by its lamp")
    # ------------------------------------------------------------------ the small cards' own: lamps, and the fan
    two = "cga herc"

    def lamp(pid, f, places, driver, box, cls="SLOW", note="", kind="stamp", drop=""):
        add(pid, kind, cls, driver, dict(off=f(False), on=f(True)), box, places=places, cards=two, note=note, play={0: [["on", None]]}, drop=drop)
    for pid, n, kind, box, places in (("chip", 0, "stamp") + C.AT["chip"],) + tuple(
            ("chip%d" % n, n, "box", box8(138, k.CHIPS[n][1] - 4, 154, k.CHIPS[n][1] + 4), None) for n in (7, 15, 23)):
        add(pid, kind, "MUST", "drops, bit i" if n == 0 else "drops, bit %d" % n, {q: C.chip(*k.CHIPS[n], q) for q in ("in", "gone")}, box, places=places, cards=two,
            play={0: [["gone", None]]}, note="chips 0-6, 8-14, 16-22. An odd column begins half a byte on: a second copy, a byte wider, black at both ends" if n == 0 else
            "against the memory board's edge" if n < 23 else "under the memory board's foot")
    lamp("level", lambda v: C.l_level(24, 89, v), C.AT["level"][1], "cards[i] > level", C.AT["level"][0])
    lamp("want", lambda v: C.l_want(24, v), C.AT["want"][1], "lit = i, blinking; all five in RECALC", C.AT["want"][0], note="0.33 s on, 0.33 off")
    lamp("parts", lambda v: C.l_part(k.TPX[0], v), C.AT["parts"][1], "parts > i", C.AT["parts"][0])
    for i in range(5):
        lamp("op%d" % i, lambda v, i=i: C.l_op(i, v), None, "pch over its fifth, or the last PC(k) >= %d for 2 s; HALT blinks 4" % i, box8(k.OPX - 8, 300.5 - 11.4 * i - 4.6, k.OPX + 8, 300.5 - 11.4 * i + 4.6), "FAST", kind="box",
             note="the shaft's lit steps: they light under the captive ball as it passes")
    lamp("prog", lambda v: C.l_prog(0, v), C.AT["prog"][1], "progs, bit i; blinking while mode = i + 1", C.AT["prog"][0])
    lamp("drive", C.l_drive, None, "dlit, or cards[3] = 3 (its top is open, so not gate); blinking while the head steps", box8(44, 365.4, 61, 381), kind="box")
    lamp("drive_in", C.l_drive_in, None, "as `drive`", box8(14, 351.2, 28, 364.0), kind="box", note="the same lamp's arrow in the drive's open top")
    lamp("boot", C.l_boot, None, "progs = 31 and cards[0] = 3", box8(46, 429, 88, 438), kind="box")
    lamp("heat", lambda v: C.l_heat(0, v), C.AT["heat"][1], "heat x 7 / HEAT_MAX > i; the top one blinks", C.AT["heat"][0], drop="on a Hercules short of room: the display has the bar too")
    lamp("extra", C.l_extra, None, "xlit", box8(k.CPX - 9, 235, k.CPX + 7, 244), kind="box")
    lamp("sign", C.l_sign, None, "cards[2] = 3, or found = 24", box8(k.NX - 1, k.NY - 1, k.NX + 47, k.NY + 15), kind="box", drop="first of all")
    lamp("save", C.l_save, None, "save_t", box8(112, 576, 208, 577), kind="box", note="one line over the bar")
    add("fan", "box", "AMBIENT", "always; it blows from the start", {"f%d" % j: C.fan(j) for j in range(3)}, box8(278, 110, 310, 170), cards=two,
        play={0: [["f0", 0.11], ["f1", 0.11], ["f2", 0.11]]}, drop="all: it stands still", note="0.06 s a pose while Turbo is in")


# ================================================================================ the pictures
def cardbox(card, b):
    """A world box in a card's pixels: whole bytes across, whole lines."""
    return (b[0] * card.sx, int(math.floor(b[1] * card.sy + 1e-6)), b[2] * card.sx, int(math.ceil(b[3] * card.sy - 1e-6)))


BYTE = dict(vga=4, cga=4, herc=8)                          # pixels a byte holds (on the VGA, an address: four planes)
SIZE = dict(vga=1.0, cga=0.25, herc=0.125)                 # bytes a pixel


def cut(card, pics):
    """What of a box its poses change, out to whole bytes: (x0, y0, x1, y1) in the box."""
    d = np.zeros(pics[0].shape, bool)
    for p in pics[1:]:
        d |= p != pics[0]
    if not d.any():
        return None
    ys, xs = np.nonzero(d)
    n = BYTE[card.name]
    return int(xs.min()) // n * n, int(ys.min()), (int(xs.max()) // n + 1) * n, int(ys.max()) + 1


def bands(d, n, most=3):
    """The least area of at most `most` rectangles, one under another, that cover a pose's own bytes."""
    b = d.reshape(d.shape[0], -1, n).any(2)
    ys = np.nonzero(b.any(1))[0]
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    lo = [int(np.nonzero(r)[0].min()) if r.any() else 99 for r in b]
    hi = [int(np.nonzero(r)[0].max()) + 1 if r.any() else 0 for r in b]
    best = {(y0, 0): (0, [])}
    for m in range(1, most + 1):
        for e in range(y0 + 1, y1 + 1):
            c = None
            for s in range(y0, e):
                if (s, m - 1) in best:
                    l_, h_ = min(lo[s:e]), max(hi[s:e])
                    v = best[(s, m - 1)][0] + (e - s) * max(0, h_ - l_)
                    if c is None or v < c[0]:
                        c = (v, best[(s, m - 1)][1] + [(l_ * n, s, h_ * n, e)])
            if c:
                best[(e, m)] = c
    return min((best[(y1, m)] for m in range(1, most + 1) if (y1, m) in best), key=lambda q: q[0])


def render(ground):
    """Every record's pictures on its cards, with the checks."""
    faults = []
    for r in PROPS:
        r["pics"], r["cut"], r["bytes"], r["full"] = {}, {}, {}, {}
        for cn in r["cards"]:
            card, g = CARDS[cn], ground[cn]
            if r["kind"] == "loose":
                ps, (ox, oy) = {}, (160, 300)              # drawn about a point whose Hercules line is whole
                for ph in r["box"] if cn != "vga" else r["box"][:1]:
                    raw = {n: draw(np.full((card.h, card.w), HOLE, np.uint8), card, moved(st, ox + ph, oy)) for n, st in r["poses"].items()}
                    for n, b in raw.items():
                        if n not in r.setdefault("world", {}):       # each its own box round the place: whole eights across
                            e = []                         # on any of its cards
                            for c2 in [CARDS[q] for q in r["cards"]]:
                                ys, xs = np.nonzero(draw(np.full((c2.h, c2.w), HOLE, np.uint8), c2, moved(r["poses"][n], ox, oy)) != HOLE)
                                e.append((xs.min() / c2.sx, ys.min() / c2.sy, (xs.max() + 1) / c2.sx, (ys.max() + 1) / c2.sy))
                            e = [f(q) for f, q in zip((min, min, max, max), zip(*e))]
                            x0 = int(math.floor((e[0] - ox) / 4 + 1e-6)) * 4
                            r["world"][n] = [x0, int(math.floor(e[1] - oy + 0.02)), x0 + int(math.ceil((e[2] - ox - x0) / 8 - 1e-6)) * 8, int(math.ceil(e[3] - oy - 0.02))]
                        x0, y0, x1, y1 = r["world"][n]
                        over = (b[:, (ox + x1) * card.sx:] != HOLE).any()       # the copy half a byte on may need a byte more
                        wn = cardbox(card, (ox + x0, oy + y0, ox + x1 + 4 * bool(over), oy + y1))
                        o = b.copy()
                        o[wn[1]:wn[3], wn[0]:wn[2]] = HOLE
                        if (o != HOLE).any():
                            faults.append("%s %s runs out of its box on %s by %d pixels" % (r["id"], n, cn, (o != HOLE).sum()))
                        ps[n + ("+%d" % ph if ph else "")] = b[wn[1]:wn[3], wn[0]:wn[2]].copy()
                r["pics"][cn] = ps
                # VGA: a byte a pixel, holes and all. The others: the picture and its mask
                r["full"][cn] = r["bytes"][cn] = int(sum(q.size for q in ps.values()) * (1 if cn == "vga" else 2 * SIZE[cn]))
                continue
            wn = cardbox(card, r["box"])
            ps = {}
            for n, st in r["poses"].items():
                if cn == "vga" and r["id"] == "anykey" and n == "lit":
                    continue                               # there it is the lamp's colour
                b = g.copy()
                draw(b, card, st, clip=wn)
                if r["id"] == "chip23":
                    m = C.wall_masks(card)[1]
                    b[m] = g[m]
                ps[n] = b[wn[1]:wn[3], wn[0]:wn[2]].copy()
                far = b != g
                far[wn[1]:wn[3], wn[0]:wn[2]] = False
                assert not far.any(), "%s %s changes the plate outside its box on %s" % (r["id"], n, cn)
                loose = draw(np.full(g.shape, HOLE, np.uint8), card, st)               # and nothing is lost at the box's edge
                loose[wn[1]:wn[3], wn[0]:wn[2]] = HOLE
                lost = (loose != HOLE) & (loose != g)
                if lost.any() and not (cn == "vga" and n == r["rest"]):
                    ys, xs = np.nonzero(lost)
                    faults.append("%s %s: %d of its pixels are cut off by its box on %s, at %s" % (
                        r["id"], n, lost.sum(), cn, (xs.min() / card.sx, ys.min() / card.sy, xs.max() / card.sx, ys.max() / card.sy)))
            if cn == "vga":
                ps[r["rest"]] = g[wn[1]:wn[3], wn[0]:wn[2]].copy()                     # kart's own, always
            at_rest = ps[r["rest"]]
            q = at_rest != g[wn[1]:wn[3], wn[0]:wn[2]]
            if q.any():
                ys, xs = np.nonzero(q)
                faults.append("%s: its rest pose is not the %s plate: %d pixels, at %s" % (r["id"], cn, q.sum(), (
                    (xs.min() + wn[0]) / card.sx, (ys.min() + wn[1]) / card.sy, (xs.max() + wn[0]) / card.sx, (ys.max() + wn[1]) / card.sy)))
            if r["kind"] == "stamp":
                for dx, dy in r["places"]:                 # the plate holds this very picture at every place
                    x, y = wn[0] + dx * card.sx, C.place_line(card, r["box"], dy)
                    q = g[y:y + wn[3] - wn[1], x:x + wn[2] - wn[0]]
                    if dx * card.sx % BYTE[cn]:            # half a byte on: what is beside it must be black everywhere
                        n2 = BYTE[cn] // 2
                        if g[y:y + wn[3] - wn[1], [x - 1 - j for j in range(n2)] + [x + wn[2] - wn[0] + j for j in range(n2)]].any():
                            faults.append("%s at %s has something beside it on %s" % (r["id"], (dx, dy), cn))
                    if not np.array_equal(q, at_rest):
                        faults.append("%s at %s is another picture on %s: %d pixels" % (r["id"], (dx, dy), cn, (q != at_rest).sum()))
            r["pics"][cn] = ps
            c = cut(card, [at_rest] + [p for p in ps.values()])
            r["cut"][cn] = [wn[0] + c[0], wn[1] + c[1], wn[0] + c[2], wn[1] + c[3]]
            one = (c[2] - c[0]) * (c[3] - c[1]) * SIZE[cn]
            n = len(ps) - len(r["shift"])
            r["full"][cn] = int((len(ps) - (r["id"][:5] == "flip_")) * one)
            r["bytes"][cn] = int(n * one)
            if r["id"] == "chip":                          # ... and the second copy, a byte wider
                r["bytes"][cn] = r["full"][cn] = int(n * (2 * one + c[3] - c[1]))
            if r["id"][:5] == "flip_":                     # a clean copy, and each pose's own bytes in three bands
                tot = one
                r.setdefault("bands", {})[cn] = {}
                for m, p in ps.items():
                    if m != "none":
                        a_, bs = bands(p != at_rest, BYTE[cn])
                        tot += a_ * BYTE[cn] * SIZE[cn]
                        r["bands"][cn][m] = bs
                r["bytes"][cn] = int(tot)
            names = list(ps)
            for i, a_ in enumerate(names):                 # every pose is another picture
                for b_ in names[i + 1:]:
                    d = int((ps[a_] != ps[b_]).sum())
                    if d < 8 and not (cn == "vga" and r["id"] == "anykey"):
                        faults.append("%s: %s and %s are one picture on %s (%d pixels)" % (r["id"], a_, b_, cn, d))
    assert not faults, "\n" + "\n".join(faults)


def moved(st, x, y):
    out = []
    for s in st:
        if isinstance(s[0], C.Word):
            w = C.Word.__new__(C.Word)
            w.__dict__ = dict(s[0].__dict__, x=s[0].x + x, y=s[0].y + y)
            out.append((w,) + s[1:])
            continue
        f, b = s[0]
        v = s[1]
        if callable(v):
            v = (lambda X, Y, v=v: v(X - x, Y - y * A))
        out.append(((lambda X, Y, f=f: f(X - x, Y - y * A)), (b[0] + x, b[1] + y, b[2] + x, b[3] + y), ))
        out[-1] = (out[-1], v) + s[2:]
    return out


# ================================================================================ to look at
CGA_RGB = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170),
           (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]


def tint(card, a, video=3):
    """A card's picture as colours, 320 (CGA, VGA) or 640 across."""
    if card.name == "vga":
        return k.t.palette_at(0, ("mono", "cga", "ega", "vga")[video])[a]
    if card.name == "herc":
        return np.array([(0, 0, 0), (255, 255, 255)], np.uint8)[a]
    mode, _sel, cols = C.SETS[video][1:4]
    if mode == 0x1E:
        o = np.zeros((a.shape[0], a.shape[1] * 2), np.uint8)
        o[:, 0::2], o[:, 1::2] = a >> 1, a & 1
        return np.array([CGA_RGB[0], CGA_RGB[cols[3]]], np.uint8)[o]
    return np.array([CGA_RGB[c] for c in cols], np.uint8)[a]


def lay(card, buf, pic, x, y):
    """A loose picture on a card's picture, its left top at the card's (x, y)."""
    h, w = pic.shape
    x0, y0, x1, y1 = max(0, -x), max(0, -y), min(w, buf.shape[1] - x), min(h, buf.shape[0] - y)
    v, q = buf[y + y0:y + y1, x + x0:x + x1], pic[y0:y1, x0:x1]
    v[q != HOLE] = q[q != HOLE]


def loose_at(card, r, n, x, y):
    """Where a loose picture of a thing whose middle is at world (x, y) goes: (picture's name, x, y) on the card."""
    if card.name != "vga":
        ph = 2 if len(r["box"]) > 1 and int(round(x)) % 4 == 2 else 0
        x = x - ph if len(r["box"]) > 1 else x
        if r["id"] == "bug":
            x = int(round(x / 4.0)) * 4
        n2 = n + ("+%d" % ph if ph else "")
    else:
        n2 = n
    x0, y0 = r["world"][n][:2]
    return n2, int(x + x0) * card.sx, int(math.floor((y + y0) * card.sy + 1e-6))


def big(rgb, card, z=3, wide=None):
    """At a tube's shape: z screen pixels a world pixel. wide: the world pixels across, if the picture is in half ones."""
    wide = wide or rgb.shape[1] // card.sx
    if rgb.shape[1] > wide * z:                            # half pixels, shown smaller than they are: their mean
        rgb = rgb.reshape(rgb.shape[0], wide * z, -1, 3).mean(2).astype(np.uint8)
    return Image.fromarray(rgb).resize((wide * z, max(1, int(round(rgb.shape[0] / card.sy * 1.2 * z)))), Image.NEAREST)


def contact(card, ground, path, video=3, z=3, only=None):
    rows = []
    for r in PROPS:
        if card.name not in r["cards"] or only and r["id"] not in only:
            continue
        tiles = []
        if r["kind"] == "loose":
            x, y = r["places"][min(2, len(r["places"]) - 1)]
            if r["id"] == "card":
                x, y = k.SLOTS[1], 78
            for n in r["poses"]:
                b = ground[card.name].copy()
                n2, px, py = loose_at(card, r, n, x if r["id"] != "bug" else 160, y)
                lay(card, b, r["pics"][card.name][n2], px, py)
                wn = cardbox(card, box8(x - 16, y - 14, x + 16, y + 12))
                tiles.append(b[wn[1]:wn[3], wn[0]:wn[2]])
        else:
            m = 8
            wn = cardbox(card, (max(0, r["box"][0] - m), max(0, r["box"][1] - 3), min(320, r["box"][2] + m), min(600, r["box"][3] + 3)))
            wb = cardbox(card, r["box"])
            for n, p in r["pics"][card.name].items():
                b = ground[card.name].copy()
                b[wb[1]:wb[3], wb[0]:wb[2]] = p
                tiles.append(b[wn[1]:wn[3], wn[0]:wn[2]])
        rows.append((r, [big(tint(card, t_, video), card, z, t_.shape[1] // card.sx) for t_ in tiles]))
    W_ = 1500
    x, y, hh, at = 4, 4, 0, []
    for r, ts in rows:
        w = max(sum(t_.width + 4 for t_ in ts), 90)
        if x + w > W_ and x > 4:
            x, y, hh = 4, y + hh + 18, 0
        at.append((x, y, r, ts))
        x += w + 14
        hh = max(hh, ts[0].height)
    im = Image.new("RGB", (W_, y + hh + 20), (48, 50, 60))
    d = ImageDraw.Draw(im)
    for x, y, r, ts in at:
        d.text((x, y), r["id"] + ": " + " ".join(n for n in r["poses"] if n in r["pics"][card.name]), fill=(230, 230, 230))
        for t_ in ts:
            im.paste(t_, (x, y + 12))
            x += t_.width + 4
    im.convert("P", palette=Image.ADAPTIVE, colors=128).save(path, optimize=True)


# ---- films: each prop played on the real plate, as the engine should show it. A frame is (seconds, {box: pose},
# [(loose id, its picture, world x, y)], [stamps lit: (id, n)])
WAYS = ["e", "se", "ne", "se", "se", "e", "se", "s", "s", "sw", "w", "w", "hole"]


def f_flippers(v):
    out = []
    for names in (("flip_left", "flip_right"), ("flip_left",), ("flip_right",)):
        for j in (0, 1, 3, 5, 5, 5, 5, 4, 2, 1, 0, 0, 0, 0):
            out.append((0.03, {n: "p%d" % (j if n in names else 0) for n in ("flip_left", "flip_right")}, [], []))
    return (80, 500, 240, 600), out


def f_flip2(v):
    return (72, 160, 232, 260), [(0.03, dict(flip_upper="p%d" % j), [], []) for j in (0, 1, 3, 4, 5, 5, 5, 5, 4, 2, 0, 0, 0, 0, 0, 0)]


def f_flip3(v):
    return (200, 330, 320, 430), [(0.03, dict(flip_middle="p%d" % j), [], []) for j in (0, 1, 3, 4, 5, 5, 5, 5, 4, 2, 0, 0, 0, 0, 0, 0)]


def f_bug(v):
    out = []
    B = k.BUG
    for i in range(6 if v < 9 else 13):
        w, (x, y), (x2, y2) = WAYS[i], B[i], B[(i + 1) % 13]
        if v < 2:
            out.append((0.5, {}, [("bug", w + str(i % 2), x, y)], []))
            continue
        out += [(0.2, {}, [("bug", w + "0", x, y)], []), (0.06, {}, [("bug", w + "1", x, y)], []), (0.12, {}, [("bug", w + "0", x, y)], [])]
        out += [(0.06, {}, [("bug", w + "1", x + (x2 - x) / 3.0, y + (y2 - y) / 3.0)], []), (0.06, {}, [("bug", w + "0", x + (x2 - x) / 1.5, y + (y2 - y) / 1.5)], [])]
    x, y = B[6]
    out += [(0.2, {}, [("bug", "se0", x, y)], []), (0.11, {}, [("bug", "squash", x, y)], []), (0.09, {}, [("bug", "puff", x, y)], []), (0.45, {}, [("bug", "fixed", x, y)], []), (0.5, {}, [], [])]
    out += [(0.09, {}, [("bug", "hole", *B[0])], []), (0.1, {}, [("bug", "e0", *B[0])], [])]
    return (88, 350, 264, 410), out


def f_switch(v):
    q = {0: ["off"], 1: ["slam", "off"]}.get(v, ["mid", "slam", "off"])
    t_ = dict(mid=0.06, slam=0.11, off=1.0)
    return (0, 500, 48, 545), [(0.7, dict(switch="on"), [], [])] + [(t_[n], dict(switch=n), [], []) for n in q] + ([(0.09, dict(switch="mid"), [], [])] if v > 1 else [])


def f_struck(v):
    out = []
    for i in (0, 2, 1):
        out += [(0.11, {"cap%d" % i: "up"}, [], [])] + ([(0.06, {"cap%d" % i: "down"}, [], [])] if v > 1 else []) + [(0.12, {}, [], [])]
    return (180, 120, 280, 215), out + [(0.5, {}, [], [])]


def f_sling(v):
    return (40, 465, 120, 530), [(0.6, {}, [], []), (0.09, dict(sling="kick"), [], [])] + ([(0.06, dict(sling="back"), [], [])] if v > 1 else [])


def f_speaker(v):
    q = {0: ["out"], 1: ["out", "inn"]}.get(v, ["out", "inn", "out"])
    return (k.SPK[0] - 36, k.SPK[1] - 20, k.SPK[0] + 36, k.SPK[1] + 20), [(0.6, {}, [], [])] + [((0.09, 0.06, 0.06)[i], dict(speaker=n), [], []) for i, n in enumerate(q)]


def f_drive(v):
    shut = [(0.6, dict(door="shut"), [], [])]
    door_ = [(0.09, dict(door=n), [], []) for n in (("up2",) if v == 0 else ("up1", "up2", "up3"))] + [(0.4, {}, [], [])]
    ins = [(0.09, dict(disk=n), [], []) for n in (() if v == 0 else ("in1", "in2"))]
    read = [(0.12, dict(disk="seat"), [], [])]
    for j, (h, t_) in enumerate(((1, .11), (2, .11), (1, .17), (3, .11), (2, .11), (3, .23)) * 2):
        read.append((t_, dict(disk="seat", head="t%d" % (h if v else 0), **({} if False else {})), [], [("drive", 0)] if j % 2 == 0 else []))
    return (0, 332, 96, 445), shut + door_ + ins + read + [(0.09, dict(disk=n), [], []) for n in ("in2", "in1")] + [(0.4, {}, [], [])]


def f_card(v):
    out = [(0.4, {}, [], [])]
    lit = []
    for i, lv in ((0, 1), (1, 1), (3, 1), (0, 2), (2, 1), (4, 1), (0, 3)):
        x, y = k.SLOTS[i], 89 - 11 * (lv - 1)
        c = k.SLOT_NAMES[i].lower()
        ys = ((72, .09), (y, .11)) if v == 0 else ((58, .06), (72, .06), (y + 2, .06), (y, .14))
        out += [(t_, {}, [("card", c, x, yy)], [("level", n) for n in lit]) for yy, t_ in ys]
        lit.append(3 * i + lv - 1)
        out.append((0.35, {}, [], [("level", n) for n in lit]))
    return (8, 40, 176, 132), out


def f_part(v):
    out = [(0.4, {}, [], [("parts", 0)])]
    for n in range(1, 4):
        lit = [("parts", j) for j in range(n)]
        out += [(0.06, {}, [("part", "part", k.TPX[n], y)], lit) for y in (128, 136)] + [(0.06, {}, [("part", "spark", k.TPX[n], 141)], lit), (0.5, {}, [], lit + [("parts", n)])]
    return (8, 118, 104, 156), out


def f_chips(v):
    out, gone = [(0.3, {}, [], [])], []
    for i in (2, 3, 11, 10, 18, 6):
        gone.append(i)
        g_ = [("chip", j) for j in gone]
        c = k.CHIPS[i]
        for n, t_ in ((("tilt", 0.09),) if v == 0 else (("up", 0.06), ("tilt", 0.09), ("bits", 0.06))):
            out.append((t_, {}, [("chip_out", n, *c)], g_))
        out.append((0.2, {}, [], g_))
    while gone:                                            # the refill
        i = min(gone)
        g_ = [("chip", j) for j in gone]
        out.append((0.09, {}, [("chip_out", "up", *k.CHIPS[i])], g_))
        gone.remove(i)
    return (8, 256, 160, 326), out + [(0.4, {}, [], [])]


def f_keys(v):
    out = []
    for _ in range(2):
        out += [(0.4, dict(anykey="lit"), [], []), (0.4, {}, [], [])]
    for c in "haha":
        out += [(0.11, {"anykey": "lit", "key_" + c: "down"}, [], []), (0.14, dict(anykey="lit"), [], [])]
    return (8, 540, 280, 600), out + [(0.4, {}, [], []), (0.14, dict(anykey="down"), [], [("save", 0)]), (0.5, dict(turbo="in"), [], [("save", 0)])]


def f_shaft(v):
    out = [(0.3, {}, [], [])]
    for h in list(range(0, 5)) + [4, 4, 4]:
        out.append((0.06, {"op%d" % j: "on" for j in range(h + 1)}, [], []))
    for b in range(6):
        out.append((0.14, {"op%d" % j: "on" for j in range(5 if b % 2 else 4)}, [], []))
    return (184, 220, 296, 345), out


def f_fan(v):
    return (256, 100, 320, 180), [(0.11, dict(fan="f%d" % j), [], []) for j in range(3)]


FILMS = dict(flippers=f_flippers, upper=f_flip2, middle=f_flip3, bug=f_bug, switch=f_switch, caps=f_struck, sling=f_sling, speaker=f_speaker, drive=f_drive,
             card=f_card, part=f_part, chips=f_chips, keys=f_keys, shaft=f_shaft, fan=f_fan)


def film(name, card, ground, video, z=3):
    """-> (pictures, seconds each)."""
    by = {r["id"]: r for r in PROPS}
    crop, frames = FILMS[name](video)
    wn = cardbox(card, crop)
    ims, secs = [], []
    for t_, poses, loose, lit in frames:
        b = ground[card.name].copy()
        for pid, n in lit:
            r = by[pid]
            if card.name not in r["cards"]:
                continue
            if pid == "chip":
                n = n - n // 8                             # (no film knocks out one of the last column)
            on = r["pics"][card.name]["gone" if pid == "chip" else "on"]
            dx, dy = (r["places"] or [(0, 0)])[n]
            x, y = (r["box"][0] + dx) * card.sx, C.place_line(card, r["box"], dy)
            b[y:y + on.shape[0], x:x + on.shape[1]] = on
        for pid, n in poses.items():
            r = by[pid]
            if card.name in r["cards"]:
                q = cardbox(card, r["box"])
                b[q[1]:q[3], q[0]:q[2]] = r["pics"][card.name].get(n, r["pics"][card.name][r["rest"]])
        for pid, n, x, y in loose:
            r = by[pid]
            m = r["mirror"].get(n) if pid == "bug" else None
            n2, px, py = loose_at(card, r, m or n, x, y)
            p = r["pics"][card.name][n2]
            if m:                                          # turned about the thing's own middle
                x0, _y0, x1, _y1 = r["world"][m]
                px, p = px - (x0 + x1) * card.sx, p[:, ::-1]
            lay(card, b, p, px, py)
        q = b[wn[1]:wn[3], wn[0]:wn[2]]
        rgb = tint(card, q, video)
        if card.name == "vga":
            pal = lamp_pal(video, lit, poses)
            rgb = pal[q]
        ims.append(big(rgb, card, z, crop[2] - crop[0])), secs.append(t_)
    return ims, secs


def lamp_pal(video, lit, poses):
    """The VGA's colours in a video state with these lamps lit."""
    v = ("mono", "cga", "ega", "vga")[video]
    pal = k.t.palette_at(0, v).copy()
    runs = k.t.runs

    def put(name, i, on):
        c = k.through(v, [runs[name]["on"][i] if on else runs[name]["off"][i]])[0]
        pal[runs[name]["start"] + i] = np.clip(c, 0, 255)
    for name, n in (("cards", 15), ("parts", 9), ("chips", 24), ("op", 5)):
        for i in range(n):
            put(name, i, name == "chips")
    for pid, i in lit:
        if pid in ("level", "parts", "chip"):
            put(dict(level="cards", parts="parts", chip="chips")[pid], i, pid != "chip")
    for i in range(5):
        if poses.get("op%d" % i) == "on":
            put("op", i, True)
    put("anykey", 0, poses.get("anykey") in ("lit", "down")), put("turbo", 0, poses.get("turbo") == "in")
    put("switch", 0, poses.get("switch", "on") in ("on", "slam"))
    for i in range(3):
        c = runs["speaker"]
        pal[c["start"] + i] = np.clip(k.through(v, [k.K.lerp(c["off"][i], c["on"][i], 1.0 if poses.get("speaker") else 0.33)])[0], 0, 255)
    return pal


def gif(ims, secs, path):
    q = [i.quantize(64, dither=0) for i in ims]
    q[0].save(path, save_all=True, append_images=q[1:], duration=[max(20, int(round(t_ * 100)) * 10) for t_ in secs], loop=0, optimize=False)


# ================================================================================ the checks between props, and the files
# What goes first when a card is short: the first is the last to go. (MEMORY: KPROPS.md)
def clear_of_captive():
    """On the small cards a loose thing is made again when a box it stands on changes, and what it leaves behind is then not
    put back (apps/flipper/ffloose.inc, ffv_lmeets). The captive ball moves AS its steps light, so its five bytes keep
    clear of every box beside its shaft."""
    x0 = (k.CPX - 8) // 4 * 4
    for r in PROPS:
        if r["kind"] == "box" and r["id"][:2] == "op":
            assert r["box"][0] >= x0 + 20 or r["box"][2] <= x0, (r["id"], r["box"], "the captive ball's bytes", x0, x0 + 20)


ORDER = ("flip_left flip_right flip_upper flip_middle chip chip7 chip15 chip23 bug door switch sling cap0 cap1 cap2 level want parts op0 op1 op2 op3 op4 disk head "
         "speaker anykey turbo card chip_out prog drive boot part drive_in fan extra heat save key_h key_a sign").split()
# Boxes that share a pixel, as they stand (none may be added unseen; the VGA cannot put back what another box lay over)
MEET = {}


def meetings():
    """Which boxes hold a pixel of another's, by card; and that no picture that is drawn loose is where a flipper goes."""
    out = {}
    for cn in CARDS:
        rs = []
        for r in PROPS:
            if cn in r["cards"] and r["kind"] != "loose":
                q, b = r["cut"][cn], cardbox(CARDS[cn], r["box"])
                for dx, dy in r["places"] or [(0, 0)]:
                    x, y = dx * CARDS[cn].sx, C.place_line(CARDS[cn], r["box"], dy) - b[1]
                    rs.append((r["id"], q[0] + x, q[1] + y, q[2] + x, q[3] + y))
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                    out.setdefault("%s %s" % (a[0], b[0]), []).append(cn)
    return out


def bug_clear(ground):
    """The bug at every place, against every pixel a flipper is drawn on: the fewest pixels between them."""
    by = {r["id"]: r for r in PROPS}
    fl = np.zeros((600, 320), bool)
    for n in ("left", "right", "upper", "middle"):
        r = by["flip_" + n]
        x0, y0, x1, y1 = r["box"]
        for p in r["pics"]["vga"].values():
            fl[y0:y1, x0:x1] |= p != r["pics"]["vga"]["none"]
    b = np.full((600, 320), HOLE, np.uint8)
    for (x, y), w in zip(k.BUG, WAYS):
        for leg in ("0", "1") if w != "hole" else ("",):
            n = by["bug"]["mirror"].get(w + leg, w + leg)
            x0, y0, x1, _y1 = by["bug"]["world"][n]
            p = by["bug"]["pics"]["vga"][n]
            m = n != w + leg
            lay(VGA, b, p[:, ::-1] if m else p, x + (-x1 if m else x0), y + y0)
    return int((fl & (b != HOLE)).sum())


def ball(card):
    """The bit ball's first picture, for the pictures of the whole table: (picture, x, y offsets on the card)."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sim"))
    from build_web import unpack
    d = json.load(open(os.path.join(HERE, "ball", "out2", "k640-ball-bit.json")))
    f = d[card.name]["frames"] if card.name != "vga" else d["frames"]
    w, h = (32, 21) if card.name == "herc" else (16, 13)
    a = np.frombuffer(unpack(__import__("base64").b64decode(f["z"]), f["n"]), np.uint8).reshape(-1, h, w)
    return a[0]


def table_picture(card, ground, video):
    """The table in play: what a player would have before them."""
    by = {r["id"]: r for r in PROPS}
    b = ground[card.name].copy()
    lit = {"level": [0, 3, 9] if video else [], "want": [2], "parts": [0, 1] if video else [0], "prog": [0], "heat": [0, 1, 2] if video else []}
    for pid, ns in list(lit.items()) + [("chip", (3, 9, 10, 17))]:
        r = by[pid]
        on = r["pics"][card.name]["gone" if pid == "chip" else "on"]
        for n in ns:
            dx, dy = r["places"][n - n // 8 if pid == "chip" else n]
            x, y = (r["box"][0] + dx) * card.sx, C.place_line(card, r["box"], dy)
            b[y:y + on.shape[0], x:x + on.shape[1]] = on
    pose = dict(flip_left="p0", flip_right="p4", flip_upper="p0", flip_middle="p0", op0="on", op1="on")
    pose.update({} if video else dict(door="shut"))
    for pid, n in pose.items():
        q = cardbox(card, by[pid]["box"])
        b[q[1]:q[3], q[0]:q[2]] = by[pid]["pics"][card.name][n]
    n2, x, y = loose_at(card, by["bug"], "se0", *k.BUG[4])
    lay(card, b, by["bug"]["pics"][card.name][n2], x, y)
    dots = {c[:2]: d for c, d in k.SAMPLE.items()}
    for (x, y), d in dots.items():                         # the displays' dots, as Event Horizon's cards show them
        for j in range(24):
            for i in range(64):
                if d[j, i] > 2:
                    hi = d[j, i] > 7
                    if card.name == "cga":
                        b[y + 2 * j, x + 2 * i:x + 2 * i + 2] = 3 if hi else 2
                        b[y + 2 * j + 1, x + 2 * i:x + 2 * i + 2] = 3 if hi else 0
                    else:
                        yy_ = int((y + 2 * j) * HY)
                        b[yy_:yy_ + (3 if hi else 1), (x + 2 * i) * 2:(x + 2 * i) * 2 + (3 if hi else 2)] = 1
    p = ball(card)
    for x, y in ((184, 300), (k.CPX - 2, 316)):
        lay(card, b, p, (x - 8) * card.sx, int(round((y - 6.5) * card.sy)))
    return b


def save(a, pal, path):
    im = Image.fromarray(np.asarray(a, np.uint8), "P")
    im.putpalette([int(v) for v in np.asarray(pal).reshape(-1)])
    im.save(path, optimize=True)


def files(ground):
    os.makedirs(PR, exist_ok=True)
    pals = dict(vga=k.t.palette_at(0, "vga"), cga=np.array([CGA_RGB[c] for c in C.SETS[1][3]] + [(90, 60, 60)]), herc=np.array([(0, 0, 0), (255, 255, 255), (90, 60, 60)]))
    recs = []
    for r in PROPS:
        o = {q: r[q] for q in ("id", "kind", "cls", "driver")}
        o.update(poses=list(r["poses"]), rest=r["rest"], cards=r["cards"], play=r["play"])
        if r["kind"] == "loose":
            o["at"] = r["world"]                           # each picture's box round the place it stands at
        else:
            o["box"], o["cut"] = [r["box"][0], r["box"][1], r["box"][2] - r["box"][0], r["box"][3] - r["box"][1]], r["cut"]
        if r["places"]:
            o["places"] = r["places"]
        for q in ("mirror", "shift", "note", "drop", "bands"):
            if r.get(q):
                o[q] = r[q]
        o["bytes"], o["bytes_whole"], o["strip"] = r["bytes"], r["full"], {}
        for cn, ps in r["pics"].items():                   # one PNG a prop a card: its pictures side by side; a hole is the last colour
            hole = dict(vga=255, cga=4, herc=2)[cn]
            sh, x, cells = np.full((max(p.shape[0] for p in ps.values()), sum(p.shape[1] for p in ps.values())), hole, np.uint8), 0, {}
            for n, p in ps.items():
                sh[:p.shape[0], x:x + p.shape[1]] = np.where(p == HOLE, hole, p) if r["kind"] == "loose" else p
                cells[n] = [x, 0, p.shape[1], p.shape[0]]
                x += p.shape[1]
            save(sh, pals[cn], os.path.join(PR, "%s-%s.png" % (r["id"], cn)))
            o["strip"][cn] = cells
        recs.append(o)
    doc = dict(about="640K's props: ../KPROPS.md. Boxes are [x, y, w, h] in world pixels and lines; `cut` is [x0, y0, x1, y1] in the card's own pixels: "
                     "what the poses change, whole bytes across. `strip` says where each picture is in props/<id>-<card>.png. A loose thing's `at` is its box round its place.",
               fps=FPS, herc_lines=936, cga_sets=[dict(name=a, mode_3D8=b, colour_3D9=c, colours=list(d)) for a, b, c, d in C.SETS], order=ORDER, props=recs)
    with open(os.path.join(OUT, "k640-props.json"), "w") as f:
        f.write(json.dumps(doc, separators=(",", ":")).replace('{"id"', '\n{"id"') + "\n")
    save(ground["cga"], pals["cga"][:4], os.path.join(OUT, "k640-cga-plate.png"))
    save(ground["herc"], pals["herc"][:2], os.path.join(OUT, "k640-herc-plate.png"))
    ims = [big(tint(CGA, table_picture(CGA, ground, v), v), CGA, 1, 320) for v in range(7)]
    sh = Image.new("RGB", (sum(i.width + 6 for i in ims) - 6, ims[0].height), (70, 70, 80))
    for j, i in enumerate(ims):
        sh.paste(i, (j * (i.width + 6), 0))
    sh.convert("P", palette=Image.ADAPTIVE, colors=48).save(os.path.join(OUT, "k640-cga.png"), optimize=True)
    big(tint(HERC, table_picture(HERC, ground, 3)), HERC, 2, 320).convert("P", palette=Image.ADAPTIVE, colors=2).save(os.path.join(OUT, "k640-herc.png"), optimize=True)
    for c in CARDS.values():
        contact(c, ground, os.path.join(PR, "CONTACT-%s.png" % c.name), video=1 if c is CGA else 3, z=2)


def write_table():
    """KPROPS.md's table, between its marks: the rest of that file is written by hand."""
    by = {r["id"]: r for r in PROPS}
    at, o = 0, ["| prop | what moves it | pictures | box | VGA | CGA | Hercules | VRAM so far | first to go |", "|---|---|---|---|---|---|---|---|---|"]
    tot = dict(vga=0, cga=0, herc=0)
    for pid in ORDER:
        r = by[pid]
        if r["kind"] != "loose":
            at += r["bytes"].get("vga", 0) // 4
        for cn in tot:
            tot[cn] += r["bytes"].get(cn, 0)
        if r["kind"] == "loose":
            b = "loose, up to %d x %d" % (max(q[2] - q[0] for q in r["world"].values()), max(q[3] - q[1] for q in r["world"].values()))
        else:
            b = "%d, %d: %d x %d" % (r["box"][0], r["box"][1], r["box"][2] - r["box"][0], r["box"][3] - r["box"][1])
            if r["kind"] == "stamp":
                b += ", at %d places" % len(r["places"])
        o.append("| `%s` | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            pid, r["driver"].replace("|", "/"), " ".join(r["poses"]), b, r["bytes"].get("vga", "palette"), r["bytes"]["cga"], r["bytes"]["herc"],
            at if "vga" in r["cards"] and r["kind"] != "loose" else "RAM" if r["kind"] == "loose" else "", r["drop"]))
    o.append("| **all** | | | | **%d** | **%d** | **%d** | **%d** | |" % (tot["vga"], tot["cga"], tot["herc"], at))
    path = os.path.join(HERE, "KPROPS.md")
    t = open(path).read()
    a, b = "<!-- table: kprops.py writes it -->\n", "<!-- end of the table -->"
    i, j = t.index(a) + len(a), t.index(b)
    with open(path, "w") as f:
        f.write(t[:i] + "\n".join(o) + "\n" + t[j:])


def checks(ground):
    by = {r["id"]: r for r in PROPS}
    assert sorted(ORDER) == sorted(by), set(ORDER) ^ set(by)
    m = meetings()
    clear_of_captive()
    assert m == MEET, "boxes that meet: %r" % m
    n = bug_clear(ground)
    assert n == 0, "the bug and a flipper share %d pixels" % n
    for cn, card in CARDS.items():                         # the right flipper is the left one mirrored
        for j in range(6):
            a, b = [draw(np.full((card.h, card.w), HOLE, np.uint8), card, by["flip_" + q]["poses"]["p%d" % j]) for q in ("left", "right")]
            d = int((a != b[:, ::-1]).sum())
            assert d == 0, "flippers' p%d differ from each other's mirror on %s by %d pixels" % (j, cn, d)
    return m


def main():
    ground = dict(vga=IDX, cga=C.ground(CGA), herc=C.ground(HERC))
    plate = np.array(Image.open(os.path.join(OUT, "k640-plate.png")))
    assert np.array_equal(plate, IDX), "out/k640-plate.png is not what kart.py paints now"
    records()
    render(ground)
    checks(ground)
    if "--gifs" in sys.argv:
        d = sys.argv[sys.argv.index("--gifs") + 1]
        os.makedirs(d, exist_ok=True)
        only = sys.argv[sys.argv.index("--gifs") + 2:]
        for n in only or FILMS:
            for c, v in ((VGA, 3), (VGA, 0), (CGA, 1), (HERC, 3)):
                gif(*film(n, c, ground, v), os.path.join(d, "%s-%s%s.gif" % (n, c.name, "-mono" if c is VGA and v == 0 else "")))
        return
    files(ground)
    write_table()
    for cn in CARDS:
        print("%-4s %3d pictures, %6d bytes; every box whole %6d" % (cn, sum(len(r["pics"].get(cn, ())) for r in PROPS),
                                                                     sum(r["bytes"].get(cn, 0) for r in PROPS), sum(r["full"].get(cn, 0) for r in PROPS)))


if __name__ == "__main__":
    main()
