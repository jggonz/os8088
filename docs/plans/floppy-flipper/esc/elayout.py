#!/usr/bin/env python3
"""ESCAPEMENT: every position, once. World pixels and world LINES (320 x 640; a line is 1.2 pixels tall).

The collision map (etable.py), the model (esim.py) and the pictures read this file and nothing else says where
a thing is. It began as ../clockwork/tower/ttables.js (`escapement`), the layout the owner played and approved;
MODEL.md section 5 lists what has moved since and why.

    python3 docs/plans/floppy-flipper/esc/elayout.py          # prints it, and checks the rules of space

    WALLS     each a dict: pts, r (its half-thickness), closed (a solid polygon), mat, id
              A wall is solid exactly where these say: a line of radius r round pts, and the inside too when closed.
    the rest  one name a mechanism; the comment beside it says what the numbers are.
"""
import copy
import math

W, H, ASPECT = 320, 640, 1.2
BALL_R = 8.0
WALL, TARGET, KICK = 1, 2, 3                              # the map's materials. The base calls 2 rubber; here it is
                                                          # a thing that is HIT: the same bounce as a wall, and an event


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


def arc(x, y, r, a0, a1, n):
    return [(round(x + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), 2),
             round(y + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)) / ASPECT, 2)) for k in range(n + 1)]


def layout():
    """The numbers a tuning run may change, then everything built from them."""
    return dict(
        clock=(222, 94), clock_r=56.0, dome_r=90.0,       # the clock is solid; the ball goes ROUND it, under the dome
        gable=[(8, 72), (132, 64)],                       # the stair wall's top, up to the dome's foot
        bob=dict(pivot=(226, 152), len=76.0, r=11.0, amp=0.5),    # the pendulum: true units, radians
        house=[(8, 88), (34, 92), (34, 126), (8, 132)],   # the cuckoo's house
        bird=(52, 110), bird_r=9.0,                       # and the cuckoo, when it is out
        cups=[(46, 156), (82, 104), (122, 178)], cup_r=12.0,
        box=[(42, 266), (114, 246), (124, 292), (52, 314)],   # the music box: its lid is the first side, its end the second
        keys=[((10, 352 + 20 * i), (10, 364 + 20 * i)) for i in range(3)]
        + [((310, 394 + 16 * i), (310, 404 + 16 * i)) for i in range(3)], key_r=4.0,
        owl=[(312, 236), (286, 250), (284, 276), (288, 322), (312, 340)],     # her niche; its first side is her head
        board=((152, 162), (152, 232)),                   # the skirting board, and the mice's holes along it
        mice=[((158, 168 + 22 * i), (158, 182 + 22 * i)) for i in range(3)], mouse_r=4.0,
        frame=[(46, 358), (46, 346), (120, 334), (120, 347)],     # the signal frame; the levers are on its underside
        levers=[((53 + 24 * i, 360.5 - 3.6 * i), (67 + 24 * i, 358.4 - 3.6 * i)) for i in range(3)], lever_r=3.0,
        mouth=[[(160, 398), (170, 378), (173, 354)], [(222, 398), (212, 378), (209, 354)]],       # the ramp's
        wheels=[dict(at=(92, 524), r=17.0, spin=190), dict(at=(246, 500), r=15.0, spin=-190)],    # units a second at the rim
        tooth=[(8, 436), (24, 449), (8, 462)],            # turns a ball off the left wall over the drop
        lane=[(33, 494), (37, 501), (37, 552)],           # between the left drop and the guide to the left flipper
        latch=((8, 478), (34, 495)),                      # shuts the drop, when it is shut
        slide=[(312, 440), (308, 478), (294, 516), (262, 556)],
        top_guide=[(8, 188)], claw_guide=[(312, 354)],
        flippers=dict(left=((110, 594), (147, 612)), right=((210, 594), (173, 612)),
                      top=((22, 206), (62, 222)), claw=((298, 372), (259, 392.3))),
        swing=dict(left=162, right=162, top=162, claw=162),       # 1,024ths: 57 degrees
        # what the ball is over: boxes, lines
        zones=dict(spin=(10, 280, 38, 290), vane=(162, 184, 204, 192), ramp=(172, 364, 210, 382), siding=(190, 302, 214, 326),
                   round=(212, 18, 236, 40), run=(9, 230, 42, 246), outlane=(8, 520, 36, 532), well=(8, 598, 37, 620),
                   drain=(0, 628, W, H)),
        # the rail, a piece at a time, each the way UP it; a trap is a place on it (the nearest point is taken)
        rails=dict(siding=[(206, 316), (198, 296), (188, 276), (176, 262)],
                   up=[(191, 376), (190, 330), (186, 292), (176, 262)],
                   left=[(176, 262), (160, 238), (128, 224), (96, 222), (56, 228), (28, 240), (20, 262), (20, 424), (48, 452), (70, 486)],
                   right=[(176, 262), (186, 238), (212, 226), (262, 220), (290, 206), (303, 184), (304, 150), (304, 96), (294, 56),
                          (270, 30), (238, 20), (204, 21), (172, 36)]),
        traps=dict(box=("left", (84, 223)), claw=("right", (278, 216))),
        up_out=(177, 41),                                 # where the ball is let go off the right piece's far end: the floor under it
        # carried paths
        launch=[(304, 600), (308, 430), (308, 250), (304, 150), (304, 96), (294, 56), (270, 30), (238, 20), (232, 30)],
        under=[(24, 238), (30, 262), (70, 236), (66, 200), (22, 178), (20, 178)],
        wait=(304, 600),                                  # the ball before a launch
        drawer=(140, 270),                                # out of the music box
        catch=(22, 606),                                  # held at the foot of the left drop
        displays=[(8, 8, 136, 56), (104, 440, 232, 488)],
    )


def build(L=None):
    """The layout as walls and props: what etable.py makes solid and what the art paints."""
    L = copy.deepcopy(L or layout())
    A = []

    def wall(name, pts, r=2.0, mat=WALL, closed=False, **o):
        A.append(dict(id=name, pts=[tuple(map(float, p)) for p in pts], r=float(r), mat=mat, closed=closed, **o))

    cx, cy = L["clock"]
    dome = arc(cx, cy, L["dome_r"], 200, 360, 18)
    # THE CASE: everything outside this outline is solid (`outside`). Open at the foot
    L["case"] = [(8, H + 40)] + L["gable"] + dome + [(312, H + 40)]
    wall("case", L["case"], closed=True, outside=True)
    wall("house", L["house"] + [(-20, 132), (-20, 88)], closed=True)
    wall("box", L["box"], closed=True)
    wall("lid", L["box"][:3], mat=TARGET, face="BOX")     # a FACE: it adds nothing solid, it says what the solid is
    wall("owl", L["owl"] + [(340, 340), (340, 236)], closed=True)
    wall("head", L["owl"][:2], mat=KICK, face="SLING_L")
    wall("board", L["board"], mat=TARGET, region="BOARD")
    wall("frame", L["frame"], closed=True)
    for i, p in enumerate(L["levers"]):
        wall("lever %d" % i, p, r=L["lever_r"], mat=TARGET, region="LEVER%d" % i)
    for i, p in enumerate(L["keys"]):
        wall("key %d" % i, p, r=L["key_r"], mat=TARGET, region="KEY%d" % i)
    for i, p in enumerate(L["mouth"]):
        wall("mouth %d" % i, p)
    wall("tooth", L["tooth"], closed=True)
    F = L["flippers"]
    wall("lane", L["lane"] + [hub_end(L["lane"][-1], F["left"][0])], r=1.5)
    wall("slide", L["slide"] + [hub_end(L["slide"][-1], F["right"][0]), (222, H + 40), (340, H + 40), (340, 440)], r=1.5, closed=True)
    wall("top guide", L["top_guide"] + [hub_end(L["top_guide"][-1], F["top"][0])], r=1.5)
    wall("claw guide", L["claw_guide"] + [hub_end(L["claw_guide"][-1], F["claw"][0])], r=1.5)
    L.update(walls=A)
    return L


def space_check(B):
    """The rules of space that are about numbers alone. Returns a list of faults."""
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
        print("%-12s r %.1f %s %s" % (w["id"], w["r"], "solid" if w["closed"] else "line ", w["pts"]))
    print("faults:", space_check(B) or "none")
