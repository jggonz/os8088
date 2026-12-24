#!/usr/bin/env python3
"""Everything on the table that moves or lights, as records and pixel poses.

    python3 props.py        writes ../art/props/: props.json, <id>-vga.png, <id>-cga.png,
                            <id>-herc.png, CONTACT*.png, PROPS.md

A POSE is the plate with the prop in that pose over the prop's box (x and w
multiples of 8 world pixels, 16 on Hercules), so one copy erases and draws.
The plate, its palette and the two reductions come from ehart's own code:
this file changes pixels of the VGA index plate inside each box and runs
ehart.cga() and ehart.hercules() over the changed plate, so outside a prop
every pose equals the card's plate exactly. A LAMP is palette on VGA (its
two indices, core and halo) and an off/on pair of poses on the other cards."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ehart  # noqa: E402
from ehlayout import ASPECT, H, LAYOUTS, W  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "art", "props")
HY = ehart.HERC_LINES / float(H)
NPOSE = 9                                # plates kept: the most poses any pixel prop has (the plunger's)
POSE_APART = 16                          # two poses of a prop are two pictures: they differ in at least this many of the
                                         # card's own pixels (a 4 x 4 patch; the least any pair has is 19, on Hercules)
POSE_SAME = {                            # ... but for these, which are one picture, and why:
    # one bit cannot tell a vane's lit side from its dark side, three-quarters on. The spin is face, threeq,
    # edge, back, so the picture still changes at every quarter turn. (Not restyled: see CHANGES.md)
    ("herc", "spinner", "threeq", "back"),
}
PL_POSES = 8                             # the plunger's pulled poses: two to each of its four notches

# HOW A LAMP IS LIT, as data, and TRUE: derived from ffui.js's lampStates() and objective() (the page's
# lamp logic) and held to them by web_check.js over a long autoplay. `light` is one of
#   ["steady", TEST]                 on while TEST holds
#   ["blink", RATE, TEST, ELSE]      blinking while TEST holds, otherwise as ELSE (a TEST, or null = off).
#                                    There is ONE rate ("fast"): 23 steps on, 23 off at 140 a second
#   ["flash", FRAMES, EVENT, ARG]    on for FRAMES displayed frames (4 steps each) after the event
#   ["flash", FRAMES, EVENT, ARG, RULE]   the same, and while it is NOT flashing the lamp follows RULE
#                                    (one of the three above). ARG is a number, or "any" for any argument
# A TEST is [NAME, op, value]: op "ge", "eq", "bit" (value = bit number), "nz", "z". NAME is a state word
# of ffsim.Sim or one of DERIVED below.
def lamp_light(name):
    n = int("".join(c for c in name if c.isdigit()) or 0)
    modes = ["time dilation", "gravity shift", "lights out", "hawking radiation", "spaghettification"]
    side = 0 if name.startswith("left") else 1
    if name.startswith("top lane"):
        return ["blink", "fast", ["want_lane", "eq", n - 1], ["lanes", "bit", n - 1]]
    if name.startswith("bumper"):
        return ["blink", "fast", ["want_bumpers", "nz", 0], ["hit_bumper_%d" % (n - 1), "nz", 0]]
    if name.startswith("stand-up"):
        return ["blink", "fast", ["want_standups", "nz", 0], ["hit_standup_%d" % (n - 1), "z", 0]]
    if name.startswith("HORIZON") or name.upper().startswith("DROP"):
        return ["steady", ["drops", "bit", "HORIZON".index(name.split()[-1][0]) if name.split()[-1][0] in "HORIZN" and not n else max(n - 1, 0)]]
    if name.endswith("orbit arrow"):
        return ["blink", "fast", ["want_arrows", "nz", 0], ["always", "nz", 0]]
    if name == "ramp arrow":
        return ["blink", "fast", ["want_ramp", "nz", 0], None]
    if name.endswith("spinner lamp"):
        return ["steady", ["spin_v[%d]" % side, "nz", 0]]
    if name.startswith("lock"):
        return ["blink", "fast", ["want_lock", "eq", n], ["locks", "ge", n]]
    if name.startswith("wormhole"):
        return ["steady", ["cool_worm", "z", 0]]
    if name.startswith("mode:"):
        m = modes.index(name[6:]) + 1
        return ["blink", "fast", ["want_mode", "eq", m], ["mode", "eq", m]]
    if name.startswith("bonus"):
        return ["steady", ["mult", "ge", n]]
    if name.endswith("inlane"):
        return ["flash", 13, "EV_INLANE", side]
    if name.endswith("outlane"):
        return ["flash", 20, "EV_OUTLANE", side]
    if name == "kickback":
        return ["steady", ["kickback", "nz", 0]]
    if name == "shoot again":
        return ["steady", ["save_t", "nz", 0]]
    if name == "jackpot":                                 # a jackpot (either kind) lights it for a second and a
        return ["flash", 52, "EV_JACKPOT", "any",         # half, over the wanted shot's blink
                ["blink", "fast", ["want_jackpot", "nz", 0], None]]
    raise ValueError("a lamp with no rule: " + name)


# THE OBJECTIVE, first that holds (ffui.js objective()): 0 none (game over; the bonus count; tilted);
# 1 the plunge (state PLAY, region PLUNGER, gate open); 2 a mode runs (mode != 0); 3 lock_lit;
# 4 hole_lit; 5 the skill shot (skill_t != 0, state PLAY); 6 the ramp.
DERIVED = dict(
    always="1",
    obj="the objective's number, as above",
    want_lane="skill_lane while obj is 1 or 5, else -1",
    want_arrows="1 while obj is 2 and mode is 1 or 3",
    want_ramp="1 while obj is 6, or obj is 2 and mode is 1 or 3",
    want_jackpot="1 while obj is 3 or 4, or obj is 2 and mode is 2",
    want_bumpers="1 while obj is 2 and mode is 4",
    want_standups="1 while obj is 2 and mode is 5",
    want_lock="locks + 1 while lock_lit and obj is 2 or 3, else 0",
    want_mode="next_mode while obj is 4, else 0",
    hit_bumper_N="nonzero for 20 steps after EV_BUMPER N",
    hit_standup_N="nonzero for 32 steps after EV_STANDUP N (the lamp is LIT, and dark while this runs)")
GROUPS = {
    "stand-up lamps": dict(kind="standup", cls="FAST"), "wormhole lamps": dict(kind="wormhole", cls="FAST"),
    "bumper flashes": dict(kind="bumper-lamp", cls="FAST"),
}


def box8(x0, y0, x1, y1):
    x0, x1 = max(0, int(x0) // 8 * 8), min(W, -(-int(math.ceil(x1)) // 8) * 8)
    return x0, max(0, int(y0)), x1, min(H, int(math.ceil(y1)))


def bulge(P, src, a, b, n, amp, half=3.5):
    """Move the strip of art along a-b (world pixels, lines) out along n by amp * sin(pi t)."""
    ax, ay, bx, by = a[0], a[1] * ASPECT, b[0], b[1] * ASPECT
    ln = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    x0, y0, x1, y1 = box8(min(a[0], b[0]) - 8, min(a[1], b[1]) - 7, max(a[0], b[0]) + 8, max(a[1], b[1]) + 7)
    for y in range(y0, y1):
        for x in range(x0, x1):
            px, py = x + 0.5 - ax, (y + 0.5) * ASPECT - ay
            t = (px * ux + py * uy) / ln
            if 0 < t < 1:
                off = amp * math.sin(math.pi * t)
                d = px * n[0] + py * n[1]
                if -half <= d <= half + off:
                    sx, sy = int(x + 0.5 - n[0] * off), int((y + 0.5) - n[1] * off / ASPECT)
                    if 0 <= sx < W and 0 <= sy < H:
                        P[y, x] = src[sy, sx]


def bulge_m(dst, src, a, b, n, amp, half=3.5):
    """bulge() for a MASTER-resolution map (ehart.S samples a world pixel): the same strip, the same
    displacement. The Hercules reduction draws walls from the canvas's wall map, not from the changed
    pixels, so a band that bulges has to move there too - or the card shows the band at rest with a
    white lens beside it."""
    S = ehart.S
    ax, ay, bx, by = a[0], a[1] * ASPECT, b[0], b[1] * ASPECT
    ln = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    x0, y0, x1, y1 = box8(min(a[0], b[0]) - 8, min(a[1], b[1]) - 7, max(a[0], b[0]) + 8, max(a[1], b[1]) + 7)
    for j in range(y0 * S, y1 * S):
        for i in range(x0 * S, x1 * S):
            xw, yw = (i + 0.5) / S, (j + 0.5) / S
            px, py = xw - ax, yw * ASPECT - ay
            t = (px * ux + py * uy) / ln
            if 0 < t < 1:
                off = amp * math.sin(math.pi * t)
                d = px * n[0] + py * n[1]
                if -half <= d <= half + off:
                    si, sj = int((xw - n[0] * off) * S), int((yw - n[1] * off / ASPECT) * S)
                    if 0 <= si < W * S and 0 <= sj < H * S:
                        dst[j, i] = src[sj, si]


def unstarred(plate, star):
    """The plate with a starburst's pixels given their nearest neighbour's colour that is not the
    starburst's: what a bulging band drags outward is the plastic's floor, never a second starburst."""
    out = plate.copy()
    ys, xs = np.nonzero(star)
    oy, ox = np.nonzero(~star)
    near = (np.abs(oy - ys.mean()) < 24) & (np.abs(ox - xs.mean()) < 24)
    oy, ox = oy[near], ox[near]
    for y, x in zip(ys, xs):
        k = int(np.argmin((oy - y) ** 2 * 1.44 + (ox - x) ** 2))
        out[y, x] = plate[oy[k], ox[k]]
    return out


FLIP_SHOWN = (6, 9)                      # the poses a flipper is SHOWN in, rest to up: the engine's (tools/fftable.py
                                         # NPOSE) and the page's (build_web.py NPOSE)
FLIP_MARGIN = 1                          # world pixels kept clear round what a flipper's sprite covers (the Hercules
                                         # draws a sprite in a black line: its pixels reach one of ITS pixels further)


LAMP_SHARED = frozenset([                # (a record, a lamp whose pixels lie in that record's box), as they stand: the
    # list is HELD to exactly this, so a lamp moved onto a neighbour's box stops the build. In such a box the
    # record's strip shows the lamp in the STRIP's state, not the lamp's own (a lamp's `on` is the card with every
    # lamp lit, a pose's is the card with every lamp off). A bumper's flash in its bumper's box is not listed:
    # that pair is one thing (`lamp` in the record)
    ("sling1", "right_inlane"), ("spinner0", "left_spinner_lamp"), ("spinner1", "right_spinner_lamp"),
    ("scoop0", "left_orbit_arrow"), ("lock_1", "mode__time_dilation"),
    ("bonus_3x", "bonus_4x"), ("bonus_4x", "bonus_3x"), ("bonus_5x", "bonus_6x"), ("bonus_6x", "bonus_5x"),
    ("bumper_1_flash", "bumper_3_flash")])   # (that last on the Hercules's rows only, where a bumper's lamp is its cap)


def flipper_seg(table, i, p):
    """Flipper i, p steps up from rest: its pivot and tip, world pixels and lines."""
    f = table["flippers"][i]
    a = (f["rest"] + f["dir"] * p) * 2 * math.pi / 1024
    px, py, ln = f["px"] / 256.0, f["py"] / 256.0, f["len"] / 256.0
    return (px, py / ASPECT), (px + ln * math.cos(a), (py + ln * math.sin(a)) / ASPECT)


def flipper_sweeps(L, table, K):
    """WHAT A FLIPPER CAN COVER: (windows, swept). swept[line, x] is true for every world pixel that
    ehart.sprites() gives any coverage of a flipper, at ANY step of its swing (each of the SWING + 1 angles
    the model has), and for the FLIP_MARGIN pixels round those. It is the flipper as PAINTED - its hub and
    tip radii are the art's, not the table file's `rb` and `rt`, which have the ball's radius added (they
    are what the ball's CENTRE may not enter). windows[i] is flipper i's own part of the table (x0, y0, x1,
    y1): its pivot and every tip, 12 round them, the lower pair parted half way between their pivots -
    tools/fftable.py's."""
    fls = table["flippers"]
    mid = (fls[0]["px"] + fls[1]["px"]) / 512.0
    wins = []
    swept = np.zeros((H, W), bool)
    scratch = np.zeros((ehart.MH, ehart.MW, 3), np.float32)
    for i, f in enumerate(fls):
        pts = [q for p in range(K["SWING"][i] + 1) for q in flipper_seg(table, i, p)]
        x0, x1 = min(q[0] for q in pts) - 12, max(q[0] for q in pts) + 12
        y0, y1 = min(q[1] for q in pts) - 12, max(q[1] for q in pts) + 12
        if i < 2:
            x0, x1 = (x0, min(x1, mid)) if f["px"] / 256.0 < mid else (max(x0, mid), x1)
        win = (max(0, int(x0)), max(0, int(y0)), min(W, int(x1) + 1), min(H, int(y1) + 1))
        wins.append(win)
        m = np.zeros((H, W), bool)
        for p in range(K["SWING"][i] + 1):               # ONE FLIPPER A RENDER (the lower pair's tips are 26 apart)
            V = dict(L)
            V["flippers"], V["upper_flipper"] = [], flipper_seg(table, i, p)
            al = ehart.sprites(V, scratch, np.zeros((H, W), np.uint8))
            m |= al.reshape(H, ehart.S, W, ehart.S).max((1, 3)) > 0
        inw = np.zeros((H, W), bool)
        inw[win[1] + 1:win[3] - 1, win[0] + 1:win[2] - 1] = True
        m[:win[1]], m[win[3]:], m[:, :win[0]], m[:, win[2]:] = False, False, False, False   # (sprites paints the moon too)
        assert m.any() and not (m & ~inw).any(), "flipper %d runs out of its window" % i
        swept |= m
    out = swept.copy()
    for dy in range(-FLIP_MARGIN, FLIP_MARGIN + 1):
        for dx in range(-FLIP_MARGIN, FLIP_MARGIN + 1):
            out |= np.roll(np.roll(swept, dy, 0), dx, 1)
    return wins, out


DISK_BOX = 26                                             # the disk's poses: pixels each side of the hole


def main():
    L = LAYOUTS["glass"]
    cv = ehart.build(L)
    pal = ehart.palette(cv)
    rgb, plate = ehart.finish(L, cv, pal, False, False)
    S = rgb.shape[0] // H
    lum = pal[:, 0] * 0.299 + pal[:, 1] * 0.587 + pal[:, 2] * 0.114
    table = json.load(open(os.path.join(HERE, "eh.table.json")))
    plates = [plate.copy() for _ in range(NPOSE)]
    Kc = __import__("ffsim").build_constants(140)
    fwins, swept = flipper_sweeps(L, table, Kc)           # what a flipper can cover, any step of its swing
    hswept = np.zeros((ehart.HERC_LINES, 2 * W), bool)    # ... in the Hercules's pixels: each of its rows is part of
    for yh in range(ehart.HERC_LINES):                    # one world line, or of two
        hswept[yh] = np.repeat(swept[int(yh / HY)] | swept[min(H - 1, int((yh + 0.999) / HY))], 2)

    def under(x0, y0, x1, y1):
        """The cards on which this box (world pixels, lines) holds a pixel a flipper can cover."""
        hit = ["vga", "cga"] if swept[y0:y1, x0:x1].any() else []
        return hit + (["herc"] if hswept[int(math.floor(y0 * HY)):int(math.ceil(y1 * HY)), 2 * x0:2 * x1].any() else [])
    wall1 = cv.wall.copy()                                # the wall map of pose 1: bands that bulge move in it
    props = []

    def bright(box, lo=False):
        v = plate[box[1]:box[3], box[0]:box[2]]
        v = v[v < ehart.N_TABLE]
        return int(v[np.argmin(lum[v]) if lo else np.argmax(lum[v])])

    def add(pid, kind, box, poses, cls, **kw):
        r = dict(id=pid, kind=kind, x=box[0], y=box[1], w=box[2] - box[0], h=box[3] - box[1], poses=poses)
        r["class"] = cls
        r.update(kw)
        props.append(r)
        return r

    # ---- slingshots: the band bulges out on a kick
    cxm = (L["playfield"][0] + L["playfield"][2]) / 2.0
    for k, tri in enumerate(L["slings"]):
        a, b = tri[0], tri[2]
        gx, gy = sum(p[0] for p in tri) / 3.0, sum(p[1] for p in tri) / 3.0
        nx, ny = -(b[1] - a[1]) * ASPECT, (b[0] - a[0])
        nl = math.hypot(nx, ny)
        nx, ny = nx / nl, ny / nl
        if nx * ((a[0] + b[0]) / 2 - gx) + ny * ((a[1] + b[1]) / 2 - gy) * ASPECT < 0:
            nx, ny = -nx, -ny
        # only the middle half of the face is redrawn: the whole triangle is 40 x 52 pixels, and a
        # diagonal's box cannot be tight
        a2 = (a[0] + (b[0] - a[0]) * 0.22, a[1] + (b[1] - a[1]) * 0.22)
        b2 = (a[0] + (b[0] - a[0]) * 0.78, a[1] + (b[1] - a[1]) * 0.78)
        box = box8(min(a2[0], b2[0], gx - 10) - 1, min(a2[1], gy - 9) - 1, max(a2[0], b2[0], gx + 10) + 4, max(b2[1], gy + 9) + 2)
        # THE STARBURST IS THE PLATE'S, pixel for pixel: the pixels of the bumper-gradient run inside
        # this box. At rest none of them is on the band or touches it (ehart.sling_star, STAR_CLEAR)
        b0, bn = cv.cycles["bumper gradient"]
        inbox = np.zeros(plate.shape, bool)
        inbox[box[1]:box[3], box[0]:box[2]] = True
        star = inbox & (plate >= b0) & (plate < b0 + bn)
        wl = cv.wall.reshape(H, ehart.S, W, ehart.S).mean((1, 3))
        band = inbox & (((plate >= ehart.tidx("wall", 0)) & (plate <= ehart.tidx("wall", 6))) | (wl > 0.2))
        near = band.copy()
        for dy_ in (-1, 0, 1):
            for dx_ in (-1, 0, 1):
                near |= np.roll(np.roll(band, dy_, 0), dx_, 1)
        assert star.sum() > 40 and not (star & near).any(), "sling %d: the starburst touches the band at rest" % k
        # the kick: the band bulges, dragging the plastic's floor (never the starburst) out with it ...
        bulge(plates[1], unstarred(plate, star), a2, b2, (nx, ny), 3.5)
        bulge_m(wall1, cv.wall, a2, b2, (nx, ny), 3.5)
        # ... and the ONE starburst lights where it is; where the bulged band covers it, the band wins
        hi_s = int(np.argmax(lum[:ehart.N_TABLE]))
        P1 = plates[1]
        band1 = (P1 >= ehart.tidx("wall", 0)) & (P1 <= ehart.tidx("wall", 6)) & (P1 != plate)
        P1[star & ~band1] = hi_s
        left = inbox & (P1 >= b0) & (P1 < b0 + bn)
        assert not left.any(), "sling %d: the kick pose still holds %d cycled pixels" % (k, left.sum())
        ch = P1 != plate                                  # (only the slings have been drawn so far)
        for r_ in props:
            ch[r_["y"]:r_["y"] + r_["h"], r_["x"]:r_["x"] + r_["w"]] = False
        ch[box[1]:box[3], box[0]:box[2]] = False
        assert not ch.any(), "sling %d: the kick pose changes pixels outside its box" % k
        add("sling%d" % k, "sling", box, ["rest", "kick"], "FAST", vga="poses",
            events=[dict(ev="EV_SLING", arg=k, play=["kick", "rest"], frames=[4])],
            note="the starburst inside rides the bumper-gradient cycle on VGA (palette, free); in `kick` the band "
                 "bulges and that same starburst, pixel for pixel, is lit white")
    # ---- bumpers: the cap and a ring light when struck
    R = float(L["bumper_r"])
    hi = max((bright(box8(bc[0] - R, bc[1] - R / ASPECT, bc[0] + R, bc[1] + R / ASPECT)) for bc in L["bumpers"]),
             key=lambda i_: lum[i_])
    for k, bc in enumerate(L["bumpers"]):
        box = box8(bc[0] - R - 1, bc[1] - (R + 1) / ASPECT, bc[0] + R + 1, bc[1] + (R + 1) / ASPECT)
        lo = bright(box, True)
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                r = math.hypot(x + 0.5 - bc[0], ((y + 0.5) - bc[1]) * ASPECT)
                if r < R - 1.5:                           # the whole cap alight, one dark ring left in it
                    plates[1][y, x] = lo if R - 7.0 <= r < R - 5.5 else hi
        add("bumper%d" % k, "bumper", box, ["idle", "struck"], "FAST", vga="lamp",
            lamp="bumper_%d_flash" % (k + 1),
            events=[dict(ev="EV_BUMPER", arg=k, play=["struck", "idle"], frames=[5])])
    # ---- spinners: the vane turning, and a blur
    for k, (sx, sy) in enumerate(L["spinners"]):
        box = box8(sx - 10, sy - 4, sx + 10, sy + 5)
        hi, lo = bright(box), bright(box, True)
        box = box8(sx - 10, sy - 4, sx + 10, sy + 5)
        for pose in (1, 2, 3, 4):
            P = plates[pose]
            P[sy - 3:sy + 4, sx - 9:sx + 9] = lo                                      # the slot under the vane
            if pose == 1:                                                             # three-quarter, lit side
                P[sy - 2:sy + 2, sx - 8:sx + 8] = hi
            elif pose == 2:                                                           # edge on
                P[sy, sx - 8:sx + 8] = hi
            elif pose == 3:                                                           # three-quarter, the dark side
                P[sy - 2, sx - 8:sx + 8] = hi
                P[sy + 1, sx - 8:sx + 8] = hi
                P[sy - 1:sy + 1, sx - 8] = hi
                P[sy - 1:sy + 1, sx + 7] = hi
            else:
                for y in range(sy - 3, sy + 4):
                    P[y, sx - 8 + (y & 1):sx + 8:2] = hi                              # too fast to see
        add("spinner%d" % k, "spinner", box, ["face", "threeq", "edge", "back", "blur"], "FAST", vga="poses",
            state="face while spin_v[%d] is 0 (a spinner at rest hangs face on, wherever spin_a stopped); "
                  "turning, spin_a[%d] * 4 / SPIN_UNIT: 0 face, 1 threeq, 2 edge, 3 back; "
                  "blur while spin_v[%d] is over SPIN_UNIT / 8 a step" % (k, k, k))
    # ---- the plunger: the cap drawn back two lines a pose, eight poses, over the spring
    # WHAT A POSE CHANGES IS 16 PIXELS BY 24 LINES (four bytes a line on every card, from x = 300):
    # the cap, its dark line above and below, and the PLUNGER_TRAVEL lines it is drawn back through. A pose is the plate
    # with the cap LOWER - floor where it stood, the cap, and under it the spring as the plate
    # has it, so the coils that are left stand still and the cap swallows them from the top: the
    # spring shortens, and no line below the box is ever redrawn. (Until the fifth play test the
    # whole 24 x 30 box - cap, rod and coils - was moved down 4 and 8 lines, and on the Hercules
    # the cap did not move at all: that card draws walls from the canvas's wall map, which the
    # pose did not touch.)
    pl = L["plunger"]
    px0, px1 = int(pl[0]) + 4, int(pl[0]) + 20
    wl0 = cv.wall.reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.5
    cap = np.nonzero(wl0[int(pl[3]) - 46:int(pl[3]) - 30, px0:px1].any(1))[0] + int(pl[3]) - 46
    ct, cb = int(cap.min()) - 1, int(cap.max()) + 2      # the cap's rows, with the dark line above and below
    trav = ehart.PLUNGER_TRAVEL
    assert trav % PL_POSES == 0 and cb - ct == 8, (ct, cb)
    assert not wl0[ct:cb, :px0][:, int(pl[0]) + 1:].any() and not wl0[ct:cb, px1:int(pl[2])].any(), "the cap is wider than its box"
    box = box8(px0, ct, px1, cb + trav)                  # (x and w in eights, as every record's: 296, 24 wide;
                                                         # the 16 pixels from 300 are all a pose changes)
    floor = plate[ct - 4:ct, px0:px1 - 1]                # four lines of the lane's floor, from just above the cap
    S_ = ehart.S
    pl_walls = []
    for pose in range(1, PL_POSES + 1):
        dy = pose * trav // PL_POSES
        P = plates[pose]
        P[ct:ct + dy, px0:px1 - 1] = np.tile(floor, (dy // 4 + 1, 1))[:dy]
        P[ct + dy:cb + dy, px0:px1 - 1] = plate[ct:cb, px0:px1 - 1]
        wm = cv.wall.copy()                              # the Hercules's walls: the cap is where the pose has it
        wm[ct * S_:(cb + dy) * S_, px0 * S_:px1 * S_] = 0
        wm[(ct + dy) * S_:(cb + dy) * S_, px0 * S_:px1 * S_] = cv.wall[ct * S_:cb * S_, px0 * S_:px1 * S_]
        pl_walls.append(wm)
    add("plunger", "plunger", box, ["rest"] + ["pull%d" % k for k in range(1, PL_POSES + 1)], "FAST", vga="poses",
        state="while the ball is in the plunger lane (state PLAY, region PLUNGER) and charge is not 0: pose "
              "(2 * charge + PL_STEP - 1) / PL_STEP, whole, 1 to 8 (PL_MAX is 4 * PL_STEP: two poses a notch, and "
              "the notch is (pose - 1) / 2). Otherwise rest - but for the eight steps after EV_PLUNGE, when the cap "
              "is seen on its way back: the pose the pull had reached, halved (whole) for the first four steps and "
              "quartered for the next four",
        ball_dy=[k * trav // PL_POSES for k in range(PL_POSES + 1)],
        note="ball_dy: lines the BALL is drawn below where the model has it while that pose shows and the ball "
             "lies on the plunger - it rides the cap down (the model's ball does not move while it charges). "
             "A card short of room takes every second pose (rest, pull2, pull4, pull6, pull8): one a notch")
    # ---- the kickback: its chevron jumps and lights when it fires
    kx, ky = L["kickback"]
    box = box8(kx - 8, ky - 8, kx + 8, ky + 6)
    hi_k = bright(box)
    v = plate[box[1]:box[3], box[0]:box[2]]
    dark = lum[v] < (lum[v].min() + lum[v].max()) / 2.0
    P = plates[1]
    P[box[1]:box[3] - 3, box[0]:box[2]] = np.where(dark[3:], plate[box[1]:box[3] - 3, box[0]:box[2]], hi_k)
    add("kick", "kickback", box, ["armed", "fired"], "FAST", vga="poses",
        events=[dict(ev="EV_KICKBACK", arg="any", play=["fired", "armed"], frames=[6])])
    # ---- the hole: a ring of light round its mouth while a shot at it is worth something
    hx, hy = L["hole"]
    hr = float(L["hole_r"])
    box = box8(hx - hr - 5, hy - (hr + 5) / ASPECT, hx + hr + 5, hy + (hr + 5) / ASPECT)
    hi_h = int(np.argmax(lum[:ehart.N_TABLE]))
    lo_h = int(np.argmin(lum[:ehart.N_TABLE]))
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            r = math.hypot(x + 0.5 - hx, ((y + 0.5) - hy) * ASPECT)
            if hr + 0.3 <= r < hr + 1.8:
                plates[1][y, x] = hi_h
            elif hr + 1.8 <= r < hr + 4.2:
                plates[1][y, x] = lo_h
    add("hole", "hole", box, ["shut", "open"], "SLOW", vga="poses",
        light=["blink", "slow", ["lock_lit", "nz", 0], ["hole_lit", "nz", 0]])
    # ---- the accretion disk TURNING, for the cards with no palette to turn it (FLIPPER-SPEC 94.4): the
    # Singularity's. Its index is the phase of a three-armed spiral, so a pose is the same picture with the
    # index moved on; these are 11 and 5 of the 16, a third of the run apart, in the order that turns it
    # BACKWARDS. The bright arms alone: the rim is an even tone on both cards. Plates of their own: the ring
    # above is on pose 1's
    d0, dn = cv.cycles["accretion disk"]
    box = box8(hx - DISK_BOX, hy - DISK_BOX / ASPECT, hx + DISK_BOX, hy + DISK_BOX / ASPECT)
    disk_src = [0]
    for k in (11, 5):
        P = plate.copy()
        v = P[box[1]:box[3], box[0]:box[2]]
        m = (v >= d0) & (v < d0 + dn)
        v[m] = d0 + (v[m] - d0 + k) % dn
        disk_src.append(len(plates))
        plates.append(P)
    add("disk", "disk", box, ["phase 0", "phase 11", "phase 5"], "FAST", vga="none",
        state="turning while the Singularity runs and no ball moves (FLIPPER-SPEC 94.2); at rest phase 0, the plate")
    # ---- the orbit feet's sprung wires: only the free end gives (the whole wire is 40 x 70 pixels)
    for side in (0, 1):
        arc = ehart.foot_arc(L, side)
        a, b = arc[-5], arc[-1]
        sg = 1 if side == 0 else -1
        ang = math.radians(L["orbit_feet"]["sweep"])
        n = (-sg * math.cos(ang), math.sin(ang))
        bulge(plates[1], plate, a, (b[0] + (b[0] - a[0]) * 0.6, b[1] + (b[1] - a[1]) * 0.6), n, 2.5, half=2.5)
        bulge_m(wall1, cv.wall, a, (b[0] + (b[0] - a[0]) * 0.6, b[1] + (b[1] - a[1]) * 0.6), n, 2.5, half=2.5)
        box = box8(min(a[0], b[0]) - 5, a[1] - 4, max(a[0], b[0]) + 6, b[1] + 6)
        add("scoop%d" % side, "scoop", box, ["rest", "sprung"], "AMBIENT", vga="none",
            state="sprung while reg is FOOT_%s (region %d) and vy > 0 - the test the model's own damper makes "
                  "there every step; no event exists for it, and none is needed" % ("LR"[side], 31 + side))
    # ---- the moon: one sprite, at each of its places on the arc
    V = dict(L)
    V["flippers"] = []
    mrgb = np.zeros((ehart.MH, ehart.MW, 3), np.float32)
    alpha = ehart.sprites(V, mrgb, np.zeros((H, W), np.uint8))
    mmask = alpha.reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.4
    midx = ehart.quantise(ehart.reduce2(mrgb))
    hc = ehart.T(L["hole"])
    mx = hc[0] + L["moon_orbit_r"] * math.cos(math.radians(250))
    my = (hc[1] + L["moon_orbit_r"] * math.sin(math.radians(250))) / ASPECT
    ys, xs = np.nonzero(mmask & (np.abs(np.arange(W)[None, :] - mx) < 12) & (np.abs(np.arange(H)[:, None] - my) < 11))
    mpos = [(p[0] / 256.0, p[1] / 256.0 / ASPECT) for p in table["moon"]["pos"]]
    moons = []
    for k, (px, py) in enumerate(mpos):
        dx, dy = int(round(px - mx)), int(round(py - my))
        P = plates[1]
        P[ys + dy, xs + dx] = midx[ys, xs]
        rim = np.hypot(xs - mx, (ys - my) * ASPECT) > 5.2                       # struck: dark, in a white rim
        plates[2][ys + dy, xs + dx] = np.where(rim, int(np.argmax(lum[:ehart.N_TABLE])), int(np.argmin(lum[:ehart.N_TABLE])))
        b = box8(xs.min() + dx, ys.min() + dy, xs.max() + dx + 1, ys.max() + dy + 1)
        moons.append(add("moon%d" % k, "moon", b, ["away", "here", "hit"], "SLOW", vga="sprite" if k else "poses",
                         state="here while the moon's position index is %d" % k,
                         events=[dict(ev="EV_MOON", arg="any", play=["hit", "here"], frames=[3])],
                         centre=[round(px, 1), round(py, 1)]))
    # ---- lamps: palette on VGA, off / on poses on the other cards
    lamps, tight, lit_x, lpix = [], [], {}, {}
    for lm in cv.lamps:
        ys, xs = np.nonzero((plate == lm["core"]) | (plate == lm["halo"]))
        if not len(ys):
            continue
        b = box8(xs.min() - 1, ys.min() - 1, xs.max() + 2, ys.max() + 2)
        if under(*b):                                     # the pixel of margin all round would put the box under a
            b = box8(xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)   # flipper: the box is the lamp's own pixels
            tight.append("".join(c if c.isalnum() else "_" for c in lm["name"].lower()))
            lit_x[tight[-1]] = (int(xs.min()), int(xs.max()))
        g = GROUPS.get(lm["group"], dict(kind="lamp", cls="SLOW"))
        nm = lm["name"]
        kind, cls = g["kind"], g["cls"]
        if nm.upper().startswith("HORIZON") or "drop" in lm["group"]:
            kind, cls = "drop", "MUST"
        pid = "".join(c if c.isalnum() else "_" for c in nm.lower())
        lpix[pid] = (ys, xs)
        r = add(pid, kind, b, ["off", "on"], cls, vga="palette", state=nm, group=lm["group"],
                indices=dict(core=int(lm["core"]), halo=int(lm["halo"])),
                rgb=dict(off=[int(round(v)) for v in lm["off"]], on=[int(round(v)) for v in lm["on"]],
                         halo_off=[int(round(v)) for v in lm["halo_off"]], halo_on=[int(round(v)) for v in lm["halo_on"]],
                         dim=[int(round((a_ + b_) / 2)) for a_, b_ in zip(lm["off"], lm["on"])]))
        r["light"] = lamp_light(nm)
        lamps.append(r)

    # ---- the cards' pictures of every pose
    def master(P):
        m = rgb.copy()
        ch = np.repeat(np.repeat(P != plate, S, 0), S, 1)
        m[ch] = np.repeat(np.repeat(pal[P].astype(np.float32) / 255.0, S, 0), S, 1)[ch]   # the master is 0..1
        return m

    keep = [lm["lit"] for lm in cv.lamps]                 # the plates show every lamp OFF
    for lm in cv.lamps:
        lm["lit"] = False
    p_off = ehart.palette(cv, lit=lambda lm_: False)
    cga = [ehart.cga(cv, p_off, P, leds=False) for P in plates]
    wall0 = cv.wall
    herc = []
    for i_, P in enumerate(plates):                       # pose 1's walls are where its bands are; and in
        wm = (wall1 if i_ == 1 else wall0).copy()         # every pulled pose the plunger's cap is where
        if 1 <= i_ <= PL_POSES:                           # that pose has it
            sl_ = (slice(ct * S_, (cb + trav) * S_), slice(px0 * S_, px1 * S_))
            wm[sl_] = pl_walls[i_ - 1][sl_]
        cv.wall = wm
        herc.append(ehart.hercules(cv, master(P), P, leds=False).astype(np.uint8))
    cv.wall = wall0
    # THE FLIPPERS AS EACH CARD SHOWS THEM, in every pose they are shown in (FLIP_SHOWN), by ehart's own sprites
    # and reductions - as tools/fftable.py builds the engine's poses: painted[card] is every pixel of the card
    # that any of those pictures has different from the plate
    painted = dict(vga=np.zeros(plate.shape, bool), cga=np.zeros(cga[0].shape, bool), herc=np.zeros(herc[0].shape, bool))
    for q_ in sorted(set(k_ / (n_ - 1.0) for n_ in FLIP_SHOWN for k_ in range(n_))):
        V_ = dict(L)
        ends = [flipper_seg(table, i_, Kc["SWING"][i_] * q_) for i_ in range(len(table["flippers"]))]
        V_["flippers"], V_["upper_flipper"] = ends[:2], ends[2]
        rgb_k, idx_k = ehart.finish(V_, cv, pal, True, False)
        painted["vga"] |= idx_k != plate
        painted["cga"] |= ehart.cga(cv, p_off, idx_k, leds=False) != cga[0]
        painted["herc"] |= ehart.hercules(cv, rgb_k, idx_k, cv.sprite, leds=False).astype(np.uint8) != herc[0]
    fpaint = []                                           # a flipper: {card: (x0, y0, x1, y1), the pixels it paints}
    for (wx0, wy0, wx1, wy1) in fwins:
        d_ = {}
        for card, sx_, sy_ in (("vga", 1, 1.0), ("cga", 1, 1.0), ("herc", 2, HY)):
            hx0, hy0_, hx1, hy1_ = wx0 * sx_, int(wy0 * sy_), wx1 * sx_, int(math.ceil(wy1 * sy_))
            ys_, xs_ = np.nonzero(painted[card][hy0_:hy1_, hx0:hx1])
            d_[card] = (hx0 + int(xs_.min()), hy0_ + int(ys_.min()), hx0 + int(xs_.max()) + 1, hy0_ + int(ys_.max()) + 1)
        fpaint.append(d_)
    inwin = dict(vga=np.zeros(plate.shape, bool), herc=np.zeros(herc[0].shape, bool))
    for (wx0, wy0, wx1, wy1) in fwins:
        inwin["vga"][wy0:wy1, wx0:wx1] = True
        inwin["herc"][int(wy0 * HY):int(math.ceil(wy1 * HY)), 2 * wx0:2 * wx1] = True
    inwin["cga"] = inwin["vga"]
    for card, sw_ in (("vga", swept), ("cga", swept), ("herc", hswept)):
        stray = int((painted[card] & inwin[card] & ~sw_).sum())
        assert not stray, "%s: a flipper paints %d pixels outside what flipper_sweeps() says it can cover" % (card, stray)
    lcga, lherc = [], []
    for on in (False, True):
        for lm in cv.lamps:
            lm["lit"] = on
        p2 = ehart.palette(cv, lit=lambda lm_: on)
        lcga.append(ehart.cga(cv, p2, plate, leds=False))
        lherc.append(ehart.hercules(cv, rgb, plate, leds=False).astype(np.uint8))
    for lm, k_ in zip(cv.lamps, keep):
        lm["lit"] = k_
    cpal = Image.open(os.path.join(OUT, "..", "eh-cga-plate.png")).getpalette()[:12]
    cplate = np.array(Image.open(os.path.join(OUT, "..", "eh-cga-plate.png")))
    hplate = np.array(Image.open(os.path.join(OUT, "..", "eh-herc-plate.png")))
    # CLEARANCE: NO LAMP'S BOX HOLDS A PIXEL A FLIPPER CAN COVER, on any card (asserted, every lamp).
    # What it protects: on the CGA and the Hercules a lamp is its box rewritten from a strip that knows no
    # flipper, and a flipper's pose is ITS box rewritten from a picture that knows no lit lamp - so a lamp's
    # box with a flipper's pixels in it is a flipper with a hole, or a lamp put out, whichever was written
    # last (on the VGA a lamp is two palette entries, and the flipper would simply hide part of it). "Can
    # cover" is flipper_sweeps(): the sprite at every step of the swing, a pixel round it - and every pixel
    # the real poses paint on each card is inside it (asserted above).
    # (Until the arrow was centred the rule was a BOX: pivot, every tip, the table file's rb and rt round
    # them, x out to eights. rb and rt have the ball's radius in them, 8 units, so that box began 10 pixels
    # left of and 6 lines above the first pixel the upper flipper paints - the floor before the middle of
    # the ramp's mouth - and only the two lamps that had been moved were held to it.)
    meets = []
    for r in props:
        cards = under(r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])
        if cards:
            meets.append((r["id"], "/".join(cards)))
    is_lamp = set(r["id"] for r in lamps)
    assert not [m for m in meets if m[0] in is_lamp], "a lamp's box holds a pixel a flipper can cover: %r" % meets
    # ... AND NO LAMP'S PIXELS LIE IN ANOTHER RECORD'S BOX, but for LAMP_SHARED (which is what there was)
    # - on any card: a Hercules row is part of one world line or of two, and a box there is whole rows, so a lamp
    # whose last line is the line before a box can be in that box's first row (the arrow was, at line 361)
    shared = set()
    for r in props:
        hy0, hy1 = int(math.floor(r["y"] * HY)), int(math.ceil((r["y"] + r["h"]) * HY))
        for pid, (ys, xs) in lpix.items():
            if pid == r["id"] or r.get("lamp") == pid:
                continue
            inx = (xs >= r["x"]) & (xs < r["x"] + r["w"])
            if (inx & (ys >= r["y"]) & (ys < r["y"] + r["h"])).any() or \
                    (inx & (np.floor(ys * HY) < hy1) & (np.ceil((ys + 1) * HY) > hy0)).any():
                shared.add((r["id"], pid))
    assert shared == LAMP_SHARED, "lamps in another record's box: new %r, gone %r (LAMP_SHARED)" % (
        sorted(shared - LAMP_SHARED), sorted(LAMP_SHARED - shared))
    same = np.array_equal(cga[0], np.array(Image.open(os.path.join(OUT, "..", "eh-cga-plate.png"))))
    hsame = np.array_equal(herc[0], np.array(Image.open(os.path.join(OUT, "..", "eh-herc-plate.png"))))

    def save(arr, palette, path):
        im = Image.fromarray(arr.astype(np.uint8), "P")
        im.putpalette(list(palette) + [0] * (768 - len(palette)))
        im.save(path, optimize=True)
        return im

    sheets = dict(vga=[], cga=[], herc=[])
    apart = {}
    tot = dict(vga=0, cga=0, herc=0, vga_poses=0, poses=0)
    for r in props:
        x0, y0, x1, y1 = r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]
        hy0, hy1 = int(math.floor(y0 * HY)), int(math.ceil(y1 * HY))
        r["herc"] = dict(x=2 * x0, y=hy0, w=2 * r["w"], h=hy1 - hy0)
        n = len(r["poses"])
        if r["vga"] == "palette":
            cs, hs = [c[y0:y1, x0:x1] for c in lcga], [h_[hy0:hy1, 2 * x0:2 * x1] for h_ in lherc]
            vs = None
        else:
            src = disk_src if r["id"] == "disk" else list(range(n))
            vs = [plates[i][y0:y1, x0:x1] for i in src]
            cs = [cga[i][y0:y1, x0:x1] for i in src]
            hs = [herc[i][hy0:hy1, 2 * x0:2 * x1] for i in src]
            if r["vga"] in ("poses", "sprite"):
                save(np.hstack(vs), pal.flatten().tolist(), os.path.join(OUT, r["id"] + "-vga.png"))
            if r["vga"] != "poses":                       # one moon sprite at 8 places; a bumper is its lamp
                n = 0                                     # on VGA; a scoop end is not drawn there
            tot["vga"] += n * r["w"] * r["h"]
            tot["vga_poses"] += n
        assert np.array_equal(cs[0], cplate[y0:y1, x0:x1]), "CGA pose 0 is not the plate: " + r["id"]
        assert np.array_equal(hs[0], hplate[hy0:hy1, 2 * x0:2 * x1]), "Hercules pose 0 is not the plate: " + r["id"]
        if vs is not None:
            assert np.array_equal(vs[0], plate[y0:y1, x0:x1]), "VGA pose 0 is not the plate: " + r["id"]
        # EVERY POSE IS ANOTHER PICTURE: on every card each two poses of a prop differ in POSE_APART pixels
        # or more (the seven HORIZON targets had two poses that were one picture on CGA and on Hercules,
        # so an engine drew a fallen target as a standing one)
        for card, ps in (("vga", vs), ("cga", cs), ("herc", hs)):
            for a_ in range(len(ps or [])):
                for b_ in range(a_ + 1, len(ps)):
                    d_ = int((ps[a_] != ps[b_]).sum())
                    apart.setdefault(card, []).append((d_, r["id"], r["poses"][a_], r["poses"][b_]))
                    known = (card, r["kind"], r["poses"][a_], r["poses"][b_]) in POSE_SAME
                    assert known or d_ >= POSE_APART, "%s: poses %s and %s differ in %d pixels on %s (under %d)" % (
                        r["id"], r["poses"][a_], r["poses"][b_], d_, card, POSE_APART)
                    assert not known or d_ < POSE_APART, "%s: poses %s and %s differ on %s now: take the pair out of POSE_SAME" % (
                        r["id"], r["poses"][a_], r["poses"][b_], card)
        save(np.hstack(cs), cpal, os.path.join(OUT, r["id"] + "-cga.png"))
        save(np.hstack(hs), [0, 0, 0, 255, 255, 255], os.path.join(OUT, r["id"] + "-herc.png"))
        n2 = len(r["poses"])
        r["bytes"] = dict(vga=0 if vs is None else n * r["w"] * r["h"], cga=n2 * r["w"] // 4 * r["h"],
                          herc=n2 * r["w"] // 4 * (hy1 - hy0))
        tot["cga"] += r["bytes"]["cga"]
        tot["herc"] += r["bytes"]["herc"]
        tot["poses"] += n
        sheets["vga"].append((r, None if vs is None else (np.hstack(vs), pal.flatten().tolist(), 3, 3.6)))
        sheets["cga"].append((r, (np.hstack(cs), cpal, 3, 3.6)))
        sheets["herc"].append((r, (np.hstack(hs), [0, 0, 0, 255, 255, 255], 1.5, 1.154)))
    json.dump(dict(note="see sim/props.py; boxes in world pixels (320 x 600); herc boxes in 640 x 936",
                   light_rules="steady TEST | blink RATE TEST ELSE (one rate, fast: 23 steps on, 23 off) | "
                               "flash FRAMES EVENT ARG [RULE while not flashing; ARG a number or any]; "
                               "TEST = [state word, ge|eq|bit|nz|z, value]",
                   derived_states=DERIVED,
                   frame_rate=35, palette_indices=2 * len(lamps), props=props),
              open(os.path.join(OUT, "props.json"), "w"), indent=1)
    for card, name in (("vga", "CONTACT.png"), ("cga", "CONTACT-cga.png"), ("herc", "CONTACT-herc.png")):
        rows = [(r, s) for r, s in sheets[card] if s is not None]
        cw, per = 400, (len(rows) + 2) // 3
        sheet = Image.new("RGB", (cw * 3, 60), (24, 26, 40))
        tiles, yy, col, hmax = [], 4, 0, 0
        for i, (r, (arr, pl_, fx, fy)) in enumerate(rows):
            if i and i % per == 0:
                hmax, yy, col = max(hmax, yy), 4, col + 1
            im = save(arr, pl_, os.path.join(OUT, ".tmp.png")).convert("RGB")
            im = im.resize((max(1, int(im.size[0] * fx)), max(1, int(im.size[1] * fy))), Image.NEAREST)
            if im.size[0] > cw - 8:
                im = im.resize((cw - 8, int(im.size[1] * (cw - 8) / float(im.size[0]))), Image.NEAREST)
            tiles.append((col * cw + 4, yy, im, "%s  %dx%d  %s" % (r["id"], r["w"], r["h"], "/".join(r["poses"]))))
            yy += im.size[1] + 16
        hmax = max(hmax, yy)
        sheet = Image.new("RGB", (cw * 3, hmax + 4), (24, 26, 40))
        d = ImageDraw.Draw(sheet)
        for x, y, im, text in tiles:
            d.text((x, y), text[:62], fill=(210, 214, 235))
            sheet.paste(im, (x, y + 12))
        sheet.save(os.path.join(OUT, name))
    os.remove(os.path.join(OUT, ".tmp.png"))
    o = ["# Event Horizon: the props\n",
         "Written by `sim/props.py` from ehart's plate; do not edit. `props.json` is the data, this is a reading of it.\n",
         "A pose is the plate with the prop in that pose over its box, so a copy erases and draws. "
         "Lamps are palette on VGA (two indices each: core, halo) and an off/on pair of poses on CGA and Hercules.\n",
         "| id | kind | class | box (w x h) | poses | VGA | bytes VGA / CGA / Hercules |", "|---|---|---|---|---|---|---|"]
    for r in props:
        o.append("| %s | %s | %s | %d x %d | %s | %s | %d / %d / %d |" % (
            r["id"], r["kind"], r["class"], r["w"], r["h"], ", ".join(r["poses"]),
            "indices %d, %d" % (r["indices"]["core"], r["indices"]["halo"]) if r["vga"] == "palette" else r["vga"],
            r["bytes"]["vga"], r["bytes"]["cga"], r["bytes"]["herc"]))
    o.append("\n**Totals**: %d props, %d of them lamps; %d palette indices (the lamps' own, already in PALETTE.md - "
             "no new index); %d pixel poses on VGA in %d bytes; %d poses on CGA in %d bytes; on Hercules %d bytes.\n" % (
                 len(props), len(lamps), 2 * len(lamps), tot["vga_poses"], tot["vga"], tot["poses"], tot["cga"], tot["herc"]))
    o.append("## Not a pixel prop, and why\n")
    o.append("- **The arch gate** and the whole of each orbit foot's wire: 86 units of wire is a 40 x 70 box. Only each "
             "foot's free end is a prop (`scoop0/1`, AMBIENT, the first to drop).")
    o.append("- **The hole opening, a lit lock, a wormhole's capture, the kickback firing, the HORIZON targets, the "
             "stand-ups, every arrow**: these are lamps. Palette on VGA, an off/on pair here.")
    o.append("- **The slingshots' and bumpers' glow** between hits: the bumper-gradient cycle (palette) on VGA; "
             "nothing on the other cards.")
    o.append("- **The moon** is one sprite on VGA (`moon0-vga.png`, pose `here`), drawn at the eight `centre`s; the "
             "other cards get a pose pair a position.\n")
    o.append("- **Bumpers on VGA** are their flash lamps (`vga: lamp`); the pose pair is for CGA and Hercules. "
             "**Scoop ends** are not drawn on VGA (`vga: none`).\n")
    o.append("VGA if a prop's first pose is taken from the plate instead of stored: %d bytes.\n" %
             sum(r["bytes"]["vga"] * (len(r["poses"]) - 1) // len(r["poses"]) for r in props if r["vga"] == "poses"))
    o.append("## Clearance\n")
    o.append("**No lamp's box holds a pixel a flipper can cover, on any card** (asserted, all %d lamps). On CGA and "
             "Hercules a lamp is its box rewritten from a strip that knows no flipper, and a flipper's pose is its "
             "own box rewritten from a picture that knows no lit lamp; so the two may not share a pixel. \"Can "
             "cover\" is the flipper's sprite (`ehart.sprites`) at every one of the model's steps of its swing "
             "(%s steps), with %d pixel round it. The table file's `rb` and `rt` are NOT the painted flipper: they "
             "have the ball's radius (8 units) added.\n" % (
                 len(lamps), ", ".join(str(v + 1) for v in Kc["SWING"]), FLIP_MARGIN))
    o.append("What each flipper paints, over the poses it is shown in (the engine's %d and the page's %d, rest to "
             "up) - the pixels that differ from the plate, as (x0, y0, x1, y1) in the card's own pixels and "
             "lines, x1 and y1 one past:\n" % FLIP_SHOWN)
    o.append("| flipper | VGA | CGA | Hercules |")
    o.append("|---|---|---|---|")
    for i, d_ in enumerate(fpaint):
        o.append("| %d (%s) | %s | %s | %s |" % (i, ("lower left", "lower right", "upper")[i] if len(fpaint) == 3 else "",
                                              d_["vga"], d_["cga"], d_["herc"]))
    o.append("\nEvery one of those pixels is inside what the flipper can cover (asserted).\n")
    if tight:
        o.append("A lamp's box is its pixels and one more all round, out to eights. Where that one pixel would put "
                 "the box under a flipper the box is the lamp's own pixels, out to eights: %s.\n" % ", ".join(
                     "`%s` (%d, %d, %d x %d; its lit pixels are x %d to %d)" % (
                         r["id"], r["x"], r["y"], r["w"], r["h"], lit_x[r["id"]][0], lit_x[r["id"]][1])
                     for r in props if r["id"] in tight))
    o.append("Props that are not lamps and whose box does hold such a pixel: %s.\n" % (
        ", ".join("%s (%s)" % m for m in meets) or "none"))
    o.append("**A lamp's pixels in ANOTHER record's box** (that record's strip then shows the lamp in the strip's "
             "own state - a lamp's `on` is the card with every lamp lit, a pose is the card with every lamp off - "
             "so whoever writes that box last decides those pixels): %s. The list is held to exactly this "
             "(`LAMP_SHARED`, asserted), and it is what there was; the ramp's arrow is in no other record's box "
             "and no other lamp is in its box.\n" % "; ".join("%s in `%s`'s" % (b_, a_) for a_, b_ in sorted(LAMP_SHARED)))
    o.append("Pose 0 of every record equals the card's plate over its box, on all three cards (asserted); "
             "the plates show every lamp off - so on CGA and Hercules the plate has the seven HORIZON targets "
             "FALLEN (`off`: an empty slot), and `on` is the target standing with its letter (the rule: on while "
             "its bit of `drops` is set, which is while it stands).\n")
    o.append("Every two poses of a prop differ in at least %d of the card's pixels, on every card (asserted). The least: %s. "
             "One picture all the same, and listed as such: %s.\n" % (
                 POSE_APART, "; ".join("%s %d (%s, %s/%s)" % (c_, min(v_)[0], min(v_)[1], min(v_)[2], min(v_)[3])
                                       for c_, v_ in ((c_, [x for x in apart[c_] if x[0] >= POSE_APART]) for c_ in ("vga", "cga", "herc"))),
                 ", ".join("%s %s %s/%s" % q for q in sorted(POSE_SAME))))
    o.append("The CGA pose 0 of every pixel prop equals `eh-cga-plate.png`: %s; Hercules against `eh-herc-plate.png`: %s.\n" % (same, hsame))
    open(os.path.join(OUT, "PROPS.md"), "w").write("\n".join(o) + "\n")
    print("%d props (%d lamps); VGA %d poses %d bytes; CGA %d bytes; Hercules %d bytes; plates match: cga %s herc %s" % (
        len(props), len(lamps), tot["vga_poses"], tot["vga"], tot["cga"], tot["herc"], same, hsame))


if __name__ == "__main__":
    main()
