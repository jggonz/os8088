#!/usr/bin/env python3
"""640K: every position, once. World pixels and world LINES (320 x 600; a line is 1.2 pixels tall).

The picture (kart.py), the props, the collision map (ktable.py) and the model (ksim.py) all read
this file and nothing else says where a thing is. It began as ../retro/play/tables.js (k640), the
float layout the owner played; MODEL.md lists what has moved since and why.

    python3 docs/plans/floppy-flipper/k640/klayout.py          # prints it, and checks the rules of space

    WALLS     each a dict: pts, r (its half-thickness), closed (a solid polygon), mat, id
              A wall is drawn, and is solid, exactly where these say: line of radius r round pts,
              and the inside too when closed.
    the rest  one name a mechanism; the comment beside it says what the numbers are.
"""
import copy
import math
import os

W, H, ASPECT = 320, 600, 1.2
BALL_R = 8.0
WALL, RUBBER, KICK = 1, 2, 3

SLOT_X = [24, 56, 88, 120, 152]
SLOT_NAMES = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"]


def hub_end(q, piv, r=5.1):
    """Where a guide from q ends so that it runs TANGENT onto a flipper's hub (a ball rolls from one
    to the other). World points."""
    hx, hy = piv[0], piv[1] * ASPECT
    sx, sy = q[0], q[1] * ASPECT
    ex, ey = hx, hy - 5
    for _ in range(6):
        ln = math.hypot(ex - sx, ey - sy)
        nx, ny = (ey - sy) / ln, -(ex - sx) / ln
        if ny > 0:
            nx, ny = -nx, -ny
        ex, ey = hx + r * nx, hy + r * ny
    return (round(ex, 2), round(ey / ASPECT, 2))


# THE TUNING ROUND's changes (TUNING.md), each to stand alone and to combine. TAKEN names what the table has: "now", one
# letter, or some with a plus between, as "A+B". This is the one line to change; then the rebuild chain MODEL.md lists.
TAKEN = "now"


def hubs_in(d, s):
    for n, q in (("left", s), ("right", -s)):
        (ax, ay), (bx, by) = d["flippers"][n]
        d["flippers"][n] = ((ax + q, ay), (bx + q, by))


def tune_a(d):
    """The bottom flippers 2 nearer each, 23 between them for a ball of 16: half way to Event Horizon's 19."""
    hubs_in(d, 2)


def tune_a2(d):
    """...and 4 nearer each: Event Horizon's own opening."""
    hubs_in(d, 4)


def tune_b(d):
    """The processor 9 to the right, and the corner that stood out into the channel (the lip) gone; the memory board's
    foot 2 lines lower, which turns a falling ball a little more."""
    s = d["shaft"]
    s["x"], s["peak"], s["toe"] = s["x"] + 9, s["peak"] + 9, None
    d["board"][-2:] = [(156, 298), (152, 306)]


def tune_c(d):
    """The way into the memory: the loading tray 10 shorter, the speaker a fifth smaller, a little down and to the left."""
    d["tray"], d["speaker"], d["speaker_r"] = [(56, 338), (34, 348)], (103, 356), 12.0


def tune_d(d):
    """A rubber pointing stick on the keyboard, in the middle under the gap."""
    d["nub"] = ((160, 589), 3.0)


def tune_e(d):
    """RETRY, a rule and no place."""
    d["retry"] = 1


CHANGES = dict(A=tune_a, A2=tune_a2, B=tune_b, C=tune_c, D=tune_d, E=tune_e)
# what the page says of each (page/ktune.page.js), and which cannot go together. `rule`: it is in the model and not in
# the table's shape or picture, so it needs no picture of its own
ABOUT = dict(
    A=dict(what="Narrower gap, half way", more="Bottom flippers 2 closer each side: 23 between them, not 27"),
    A2=dict(what="Narrower gap, all the way", more="4 closer each side: 19, the same as Event Horizon"),
    B=dict(what="Processor to the right, its lip gone", more="9 to the right, so a falling ball misses the gap without the lip"),
    C=dict(what="Easier way into the memory", more="A shorter disk tray, and a speaker a little smaller and lower"),
    D=dict(what="A pointing stick under the gap", more="A red rubber stick on the keyboard: a ball straight down can bounce back up"),
    E=dict(what="Rule: RETRY", more="Once a ball, one that falls between the flippers and touches neither is served again", rule=dict(retry=1)))
CLASH = [dict(pair=["A", "A2"], why="Not both: they are two sizes of one change. Turn the other off first")]


def combos():
    """Every combination that has a picture of its own."""
    import itertools
    shape = [n for n in CHANGES if "rule" not in ABOUT[n]]
    out = [c for n in range(1, len(shape) + 1) for c in itertools.combinations(shape, n)]
    return ["now"] + ["+".join(c) for c in out if not any(set(q["pair"]) <= set(c) for q in CLASH)]


def layout(name=None):
    """The numbers a tuning run may change, then everything built from them. name: as TAKEN, which it is by default
    ($K640_LAYOUT says otherwise for one run)."""
    d = dict(
        slot_x=list(SLOT_X), slot_r=2.0, slot_y=(46, 128), slot_foot=[128, 106, 108, 130, 120], duct=(188, 152), gate=(76, 84),
        lid=((168, 44), (312, 40)),
        bus_y=24, bus=(24, 152), bus_line=38, drop_y=44,
        displays=[(176, 54, 304, 102), (96, 412, 224, 460)],
        fan=[(312, 112), (286, 126), (280, 142), (286, 158), (312, 168)],
        wind=(160, 104, 276, 250),
        caps=[(222, 142), (258, 184), (204, 196)], cap_r=12.0,
        roof=[(8, 208.3), (54, 217.9)],
        board=[(78, 232), (130, 253.5), (156, 266), (156, 296), (151, 304)],
        chip0=(20, 278), chip_pitch=(18, 16), chip_half=5.0, chip_r=3.4,
        shaft=dict(x=231, peak=231, top=230, eave=246, foot=328, half=37, roof=311, room=20.0, mouth=33.0,
                   toe=(184.5, 331.5), knee=7),             # the package's lower left corner, drawn out into the channel: it
                                                              # turns a ball that falls down there off its straight way out
        pc=dict(rest=316, top=250),                       # the captive ball's centre, at rest and at its highest
        drive=dict(post=((39.5, 363), (40, 364)), foot=((8, 434), (40, 436), (8, 460)), door=((40, 366), (40, 434)),
                   box=(8, 366, 32, 434), hold=(18, 405)),   # open at the top: only a post at the door's head
        tray=[(66, 337), (34, 350)], tray_r=2.0,          # the drive's loading tray: what falls off the chips rolls down it
        speaker=(108, 350), speaker_r=15.0,
        bug=[(110, 384), (134, 392), (158, 384), (176, 364), (190, 380), (206, 392), (228, 394), (244, 412), (246, 436),
             (240, 460), (218, 476), (190, 480), (160, 476)], bug_r=10.0,
        sling=[(62, 475), (62, 509), (96, 521)],
        lane=[(37, 466), (37, 523)],
        slide=[(312, 446), (304, 482), (286, 510), (256, 530)],
        switch=(10, 525, 35, 537), kick_at=(23, 517),
        flippers=dict(left=((106, 553), (143, 571)), right=((214, 553), (177, 571)),
                      upper=((85, 227), (127, 249)), middle=((300, 378), (270, 405))),
        middle_guide=[(312, 346)],
        swing=dict(left=162, right=162, upper=268, middle=190),
        launch=[(160, 566), (160, 480), (236, 440), (236, 430), (250, 424), (306, 370), (306, 44), (300, 24), (152, 24)],
        load=[(18, 405), (4, 396), (4, 30), (24, 24)],
        wait=(160, 566),
        retry=0,                                         # a RULE: a ball that falls between the bottom flippers and touches neither is served again, once a ball (page/kretry.js)
        nub=None,                                        # a rubber pointing stick on the keyboard, under the gap: ((x, line), radius)
    )
    name = name or os.environ.get("K640_LAYOUT") or TAKEN
    for c in name.split("+") if name != "now" else ():
        CHANGES[c](d)
    return d


def build(L=None):
    """The layout as walls and props: what ktable.py makes solid and what the art paints."""
    L = copy.deepcopy(L or layout())
    A = []

    def wall(name, pts, r=2.0, mat=WALL, closed=False, **o):
        A.append(dict(id=name, pts=[tuple(map(float, p)) for p in pts], r=float(r), mat=mat, closed=closed, **o))

    # the case: solid from its inner face outward (three slabs), open at the foot
    wall("case left", [(8, 610), (8, 8), (-20, 8), (-20, 610)], closed=True)
    wall("case top", [(-20, 8), (340, 8), (340, -20), (-20, -20)], closed=True)
    wall("case right", [(312, 8), (312, 610), (340, 610), (340, 8)], closed=True)
    for i in range(5):
        x = L["slot_x"][i] + 16
        tail = [L["duct"]] if i == 4 and L["duct"] else []      # the last card's foot turns out: a duct that
        wall("card %d" % i, [(x, L["slot_y"][0]), (x, L["slot_foot"][i])] + tail, r=L["slot_r"])  # throws a rising ball left
    wall("lid", L["lid"])
    wall("fan", L["fan"], mat=RUBBER, closed=True)
    F = L["flippers"]
    # the roof runs on over the upper flipper's hub and a shade above it: a slow ball that
    # touched the near side of the hub was held there, pushed back as hard as it rolled
    hx, hy = F["upper"][0]
    wall("roof", L["roof"] + [(hx + 4, hy - 5.1)], r=1.5)
    wall("board", L["board"])
    s = L["shaft"]
    x, b, m, h, y = s["x"], s["room"] + 2, s["mouth"] + 2, s["half"] - 2, s["roof"] - 2 / ASPECT
    toe = [s["toe"], (x - h, s["foot"] - s["knee"])] if s["toe"] else [(x - h, s["foot"])]
    wall("shaft", [(x - m, s["foot"])] + toe + [(x - h, s["eave"]), (s["peak"], s["top"]), (x + h, s["eave"]),
                   (x + h, s["foot"]), (x + m, s["foot"]), (x + b, y), (x - b, y)], closed=True)
    end = hub_end(L["middle_guide"][-1], F["middle"][0])
    wall("middle guide", L["middle_guide"] + [end], r=1.5)
    d = L["drive"]
    wall("drive post", d["post"])
    wall("tray", L["tray"], r=L["tray_r"])
    wall("drive foot", d["foot"], closed=True)
    wall("sling", L["sling"], mat=RUBBER, closed=True)
    wall("sling face", [L["sling"][0], L["sling"][2]], mat=KICK, face=True)
    end = hub_end(L["lane"][-1], F["left"][0])
    wall("lane", L["lane"] + [end], r=1.5)
    end = hub_end(L["slide"][-1], F["right"][0])
    wall("slide", L["slide"] + [end, (222, 610), (330, 610), (330, 446)], r=1.5, closed=True)
    if L["nub"]:
        (x, y), r = L["nub"]
        wall("nub", [(x, y), (x, y + 0.1)], r=r, mat=RUBBER)
    chips = [(L["chip0"][0] + L["chip_pitch"][0] * c, L["chip0"][1] + L["chip_pitch"][1] * r)
             for r in range(3) for c in range(8)]
    L.update(walls=A, chips=chips)
    return L


def space_check(B):
    """DESIGN's rules of space that are about numbers alone. Returns a list of faults."""
    out = []
    ds = B["displays"]
    for x0, y0, x1, y1 in ds:
        if (x1 - x0, y1 - y0) != (128, 48) or x0 % 8:
            out.append("a display is not 128 x 48 on a multiple of 8")
    if ds[1][1] - ds[0][1] < 200:
        out.append("the displays are under 200 lines apart")
    F = B["flippers"]
    span = {n: (min(p[1], t[1]) - 5.5, max(p[1], t[1]) + 2.8) for n, (p, t) in F.items()}
    for a in span:
        for b in span:
            for c in span:
                if a < b < c:
                    s = [span[k] for k in (a, b, c)]
                    if max(v[1] for v in s) - min(v[0] for v in s) <= 200:
                        out.append("three flippers in one 200-line view: %s %s %s" % (a, b, c))
    return out


if __name__ == "__main__":
    B = build()
    for w in B["walls"]:
        print("%-14s r %.1f %s %s" % (w["id"], w["r"], "solid" if w["closed"] else "line ", w["pts"]))
    print("faults:", space_check(B) or "none")
