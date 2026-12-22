#!/usr/bin/env python3
"""Event Horizon's collision layer, made from the art's own geometry.

A PLANNING tool, host side only (numpy + Pillow). It reads the SAME positions
the concept art is painted from (ehlayout.LAYOUTS['glass'], through ehart's
own distance-field helpers) and produces, at world resolution (320 x 600):

  level 0   the playfield's walls, each with a material
  level 1   the ramp: the channel the ball's centre rides in, bed and wire
  patches   walls that come and go: the seven HORIZON drop targets, the
            plunger lane's one-way gate, a one-way flap at each orbit's foot
  regions   rollovers, kickers' neighbourhoods, the hole and its well, the
            wormholes, lanes, the drain, the ramp's mouth
  props     the numbers fftable.py compiles (flippers, hole, moon, plunger...)

    python3 docs/plans/floppy-flipper/sim/ehcollide.py
        writes sim/masks/*.png, sim/eh-collision.png (the overlay, true aspect)
        and sim/eh.plate.npz (the plate this layout paints, through ehart)

EVERYTHING IS A SIGNED DISTANCE FIELD IN TRUE UNITS (x = pixels, y = lines x
1.2), negative inside a solid. The union of solids is the minimum of their
fields, which is exact outside every solid - and "outside every solid, within
a ball's radius of one" is precisely the band fftable.py turns into the
centre map. The playfield's outline is one closed polygon (arches sampled as
64 chords a quarter), not the min/max of boxes and ellipses ehart paints it
with: those have seams that are invisible in a painting and would be phantom
walls in a distance field.

WHERE THIS LAYER DIVERGES FROM THE ART is the list DIVERGENCES below; every
entry is a deliberate, named fix, drawn on the overlay in its own colour.
"""
import copy
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
sys.path.insert(0, PLAN)
import ehart  # noqa: E402  (the art's own helpers; nothing in it is changed)
from ehlayout import ASPECT, H, LAYOUTS, W  # noqa: E402

BALL_R = 8.0                       # the ball's true radius: 16 pixels wide, 13.3 lines tall
MAT_WALL, MAT_RUBBER, MAT_KICK = 1, 2, 3
MAT_NAMES = {1: "wall", 2: "rubber", 3: "kicker"}

X, Y = ehart.XW, ehart.YW          # pixel centres, true units, shape (600, 320)
T = ehart.T

# region ids (one byte a 4x4 cell in the compiled table)
REG = dict(NONE=0, TOPLANE1=1, TOPLANE2=2, TOPLANE3=3, BUMPER1=4, BUMPER2=5, BUMPER3=6,
           SLING_L=7, SLING_R=8, WELL=9, WORM_A=10, WORM_B=11, SPIN_L=12, SPIN_R=13,
           ORBIT_L=14, ORBIT_R=15, ARCH_TOP=16, DRAIN=17, PLUNGER=18, FEED=20, RAMP_IN=21,
           KICKBACK=22, STANDUP1=23, STANDUP2=24, STANDUP3=25, STANDUP4=26,
           INLANE_L=27, INLANE_R=28, OUTLANE_L=29, OUTLANE_R=30)

# ---------------------------------------------------------------- the fixes --
# Each is a place the collision layer is NOT the picture, and why.
DIVERGENCES = [
    ("plunger lane", "collision lane is x 296-318 (22 wide), the art's is 298-316 (18): an 18-pixel lane "
     "leaves a 16-pixel ball a 2-pixel channel, one map cell. The right arch's semi-axis is 168 (art 166) to "
     "meet it, and the gate post is r=2 at x=294 (art r=3 at 295)."),
    ("plunger gate", "the art's gate is a short brass flap from (295,61) to (314,50). Collision closes the "
     "lane with the MIRROR OF THE LEFT ARCH (centre (150,47), 142 x 43) once the ball has left it, so an "
     "orbit ball follows a smooth arch down into the right orbit lane instead of meeting the lane's mouth. "
     "The area right of that arch (about x 275-318, y 25-61) is then solid though the art shows floor."),
    ("spinners", "the art's spinner plates are metal with the wall flag; in collision a spinner is a region "
     "the ball passes through."),
    ("kickback", "the art's chevron at (17,548) carries the wall flag and would close the left outlane; in "
     "collision it is a region (a kick when lit)."),
    ("plunger cap", "not a wall: the lane's floor is at y 555 and the plunger is a launch."),
    ("bumpers", "whole discs of radius 13 with the kicker material (the art flags only the skirt ring)."),
    ("slingshots", "the art flags the rubber band only; collision is the whole triangle. The side facing the "
     "inlane is cut flush at the triangle's own edge (x=50 / x=250), not the band's (x=48 / 252), and the "
     "inlane/outlane divider is r=1.5 one pixel inward (x=29 / 271; art r=2 at 28 / 272) with a r=2 top post "
     "(art r=3): as drawn the inlane is 17.3 wide at the sling's posts and the outlane 18, against a 16-pixel "
     "ball. The guide's lower leg runs tangent onto the flipper's hub and ends inside it, at about (102,544) / "
     "(198,544); as drawn it stops 7 pixels short and 2.3 lines below the hub's top, a step a rolling ball "
     "stops in."),
    ("ramp", "level 1 is a channel for the ball's CENTRE, 3.5 either side of the ramp's centre line with the "
     "corners filleted (radius 22): the art's bed is 16.4 between rails, 0.2 either side for a 16-pixel "
     "ball, with sharp corners. THE MOUTH IS A FUNNEL the art does not have: a ball whose centre crosses the "
     "mouth line within 12 units of the ramp's axis goes up (the art's mouth admits 0.2), and the channel "
     "narrows to 3.5 over the next 30 units, so a ball at the funnel's edge is drawn over the ramp's rail. On level 0 the ramp is no wall at all: a ball passes under it "
     "everywhere, and goes up only through the mouth."),
    ("HORIZON targets", "walls while up (the art paints them as lamps with no wall flag), with their corners "
     "rounded to radius 3.5 so that the top of the bank is not a flat shelf a ball can sit on."),
    ("stand-ups", "bracket and face are both solid (the art flags the bracket only)."),
    ("orbit feet", "ADDED, not in the art: a one-way flap at the foot of each orbit lane, (8,418)-(20,436) "
     "and (292,418)-(280,436), solid to a falling ball and open to a rising one. As drawn, each orbit lane "
     "(x 8-28) stands exactly over its outlane (x 8-26) and every completed orbit drains."),
    ("wormholes", "each horseshoe's arms are cut 5 units shorter than the art's (the cut is 6 units behind "
     "the centre, not 1), so the mouth is wide enough to be shot at.")
]


# Positions MOVED for play, against ehlayout.LAYOUTS['glass']. The art the
# simulator shows is painted by ehart from THIS layout, so picture and
# collision agree about them; ehlayout.py itself is not changed.
LAYOUT_MOVES = [
    ("wormholes.B", (252, 438), (234, 430),
     "as drawn its horseshoe is 14 from the right orbit's foot and 15.4 from the right divider's post: the "
     "right orbit lane ends in a pocket. 18 left and 8 up it clears both, and sits under the upper flipper's "
     "tip, so a miss there lands on its roof"),
    ("slings, lower two corners", "(50,514) (84,526)", "(50,504) (84,516)",
     "and the mirror. As drawn the corner over the flipper and the inlane guide under it leave 16.8 for a "
     "16-pixel ball (the way out of the inlane); 10 lines higher they leave 24. The guide's bend follows, "
     "to (28,518)"),
    ("upper_flipper tip (its rest pose)", (236, 377), (248, 386),
     "at rest it pointed 34 degrees below level, and a flipper throws along its face's normal: about 34 "
     "degrees left of straight up at most, over the hole, never at the HORIZON bank, which is 58 to 80 "
     "degrees left of up from there. It also stood in the way of a left-flipper shot at the ramp. At 62 "
     "degrees below level its late throws reach the bank. Its swing is 66 degrees, to 4 above level, so "
     "that a held flipper cradles a ball against the orbit guide"),
    ("moon_arc", (200, 340), (200, 320),
     "at 340 degrees the moon stands 11 pixels from the right-hand stand-ups, and a ball wedges between "
     "them (the autoplayer found it); at 320 the gap is 23"),
    ("feed_wall end", (245, 348), (245, 336),
     "the wall's last 12 lines stand in the ramp's mouth, where the ramp's own right rail would be"),
]


def play_layout():
    """The layout the simulator plays: glass, with the 64x24 displays the owner
    chose (ehart.variant moves nothing else), and LAYOUT_MOVES applied."""
    L = ehart.variant(LAYOUTS["glass"], (64, 24))
    L["wormholes"] = dict(L["wormholes"], B=(234, 430))
    L["feed_wall"] = (L["feed_wall"][0], (245, 336))
    L["upper_flipper"] = ((263, 362), (248, 386))
    L["moon_arc"] = (200, 320)
    tri = [(50, 470), (50, 504), (84, 516)]
    L["slings"] = [tri, [(W - 20 - x, y) for x, y in tri]]
    return L


# ------------------------------------------------------------------ fields --
def capsule(a, b, r):
    return ehart.sd_seg(X, Y, T(a), T(b)) - r


def circle(p, r):
    return ehart.sd_circle(X, Y, T(p), r)


def poly(pts):
    return ehart.sd_poly(X, Y, [T(p) for p in pts])


def box(x0, y0, x1, y1):
    return ehart.sd_box(X, Y, x0, y0 * ASPECT, x1, y1 * ASPECT)


def interior(L, closed=False, n=64):
    """The playfield's free area as one closed polygon, world units. `closed`
    is the outline with the plunger gate shut: the left arch mirrored."""
    pfx0, pfy0, pfx1, _ = L["playfield"]
    pl = L["plunger"]
    cx = (pfx0 + pfx1) / 2.0
    b_l, b_r = 43.0, float(pl[1] - pfy0)
    lx0, lx1 = pl[0] - 2.0, pl[2] + 2.0
    bot = H + 40.0
    pts = [(pfx0, bot), (pfx0, pfy0 + b_l)]
    for k in range(1, n + 1):
        t = math.pi / 2 * k / n
        pts.append((cx - (cx - pfx0) * math.cos(t), pfy0 + b_l - b_l * math.sin(t)))
    if closed:
        for k in range(1, n + 1):
            t = math.pi / 2 * k / n
            pts.append((cx + (pfx1 - cx) * math.sin(t), pfy0 + b_l - b_l * math.cos(t)))
        pts.append((pfx1, bot))
    else:
        for k in range(1, n + 1):
            t = math.pi / 2 * k / n
            pts.append((cx + (lx1 - cx) * math.sin(t), pfy0 + b_r - b_r * math.cos(t)))
        floor = pl[3] - 41.0                                     # the plunger's cap: the lane's floor
        pts += [(lx1, floor), (lx0, floor), (lx0, pl[1]), (pfx1, pl[1]), (pfx1, bot)]
    return pts


def fillet(pts, radius, n=6):
    """Round a true-space polyline's corners with arcs of `radius` (shorter where
    a leg is short), as short chords."""
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        ux, uy = a[0] - b[0], a[1] - b[1]
        vx, vy = c[0] - b[0], c[1] - b[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        cosang = max(-1.0, min(1.0, ux * vx + uy * vy))
        half = math.acos(cosang) / 2                               # half the inside angle
        if half > math.radians(88):
            out.append(b)
            continue
        t = min(radius / math.tan(half), 0.45 * lu, 0.45 * lv)
        p0 = (b[0] + ux * t, b[1] + uy * t)
        p1 = (b[0] + vx * t, b[1] + vy * t)
        for k in range(n + 1):                                     # a quadratic Bezier through the corner
            s = k / n
            out.append(((1 - s) ** 2 * p0[0] + 2 * s * (1 - s) * b[0] + s * s * p1[0],
                        (1 - s) ** 2 * p0[1] + 2 * s * (1 - s) * b[1] + s * s * p1[1]))
    out.append(pts[-1])
    return out


# ------------------------------------------------------------------- build --
def build(L=None):
    """Every field, mask and number. Returns a dict (see the module docstring)."""
    L = L or play_layout()
    pfx0, pfy0, pfx1, pfy1 = L["playfield"]
    pl = L["plunger"]
    cx = (pfx0 + pfx1) / 2.0
    o_l, o_r = L["orbits"]
    sl_l, sl_r = L["slings"]
    ay = L["apron"][1]
    lx0, lx1 = pl[0] - 2.0, pl[2] + 2.0
    lane_floor = pl[3] - 41.0
    shapes = []                                    # (name, material, field)

    def add(name, mat, d):
        shapes.append((name, mat, d.astype(np.float32)))

    # the outside, and the apron's two wedges with the drain between them
    add("exterior", MAT_WALL, -poly(interior(L)))
    wl = [(pfx0 - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30)]
    wr = [(2 * cx - x, y) for x, y in wl]
    add("apron", MAT_WALL, np.minimum(poly(wl), poly(wr)))
    # the orbit lanes' inner guides
    g_l, g_r = o_l[2] + 2, o_r[0] - 2
    for gx, o, n in ((g_l, o_l, "left"), (g_r, o_r, "right")):
        add("orbit guide " + n, MAT_WALL, capsule((gx, o[1] + 3), (gx, o[3] - 3), 2.0))
        add("orbit guide %s posts" % n, MAT_RUBBER,
            np.minimum(circle((gx, o[1] + 2), 3.0), circle((gx, o[3] - 2), 3.0)))
    # the top lanes' guides
    lanes = L["top_lanes"]
    step = lanes[1][0] - lanes[0][0]
    for i in range(len(lanes) + 1):
        gx = lanes[0][0] - step / 2 + i * step
        add("top lane guide %d" % i, MAT_WALL, capsule((gx, lanes[0][1] - 6), (gx, lanes[0][1] + 6), 6.0))
    # the plunger lane's gate post, on the divider's top
    add("gate post", MAT_RUBBER, capsule(((pfx1 + lx0) / 2, pl[1] + 2), ((pfx1 + lx0) / 2, pl[1] + 3),
                                         (lx0 - pfx1) / 2))
    # slingshots: the whole triangle, cut flush on the inlane side; the long face kicks
    kick_faces = []
    for sgn, tri, n in ((1, sl_l, "left"), (-1, sl_r, "right")):
        d = poly(tri) - 2.0
        for p in tri:
            d = np.minimum(d, circle(p, 2.7))
        d = np.maximum(d, (tri[0][0] - X) * sgn)                  # nothing on the inlane side of x=50
        add("sling " + n, MAT_RUBBER, d)
        a, b = T(tri[0]), T(tri[2])                               # the face toward the table's centre
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        fa, fb = (a[0] + ux * 9, a[1] + uy * 9), (b[0] - ux * 9, b[1] - uy * 9)
        add("sling %s face" % n, MAT_KICK, ehart.sd_seg(X, Y, fa, fb) - 2.05)
        kick_faces.append((fa, fb))
    # inlane guides: the divider between inlane and outlane, down to the flipper's pivot
    for sgn, tri, fl, n in ((1, sl_l, L["flippers"][0], "left"), (-1, sl_r, L["flippers"][1], "right")):
        dvx = tri[0][0] - 22 * sgn + sgn                           # one pixel inward of the art's
        piv = fl[0]
        p0, p1 = (dvx, tri[0][1] - 14), (dvx, tri[1][1] + 14)
        # the lower leg runs TANGENT onto the flipper's hub (radius 6.6), so a ball rolls from
        # guide to flipper with no notch between them: its end is inside the hub
        t1, hub = T(p1), T(piv)
        end = (hub[0] - 7 * sgn, hub[1] - 4.0)
        for _ in range(4):
            ux, uy = end[0] - t1[0], end[1] - t1[1]
            ln = math.hypot(ux, uy)
            ux, uy = ux / ln, uy / ln
            nx_, ny_ = (uy * sgn, -ux * sgn)                      # the leg's upper normal
            end = (hub[0] + (6.6 - 1.5) * nx_, hub[1] + (6.6 - 1.5) * ny_)
        p2 = (end[0], end[1] / ASPECT)
        add("divider " + n, MAT_WALL, ehart.sd_pline(X, Y, [T(p0), T(p1), T(p2)]) - 1.5)
        add("divider %s post" % n, MAT_RUBBER, circle(p0, 2.0))
    # the upper flipper's feed wall, shortened clear of the ramp's mouth
    fw0, fw1 = L["feed_wall"]
    add("feed wall", MAT_WALL, capsule(fw0, fw1, 1.6))
    add("feed wall post", MAT_RUBBER, circle(fw0, 2.6))
    # stand-up targets: bracket and face
    fmid = ((L["flippers"][0][0][0] + L["flippers"][1][0][0]) / 2.0, L["flippers"][0][1][1])
    hx, hy = L["hole"]
    standups = []
    for i, (x, y) in enumerate(L["standups"]):
        p, f = T((x, y)), T(fmid)
        ln = math.hypot(f[0] - p[0], f[1] - p[1])
        nx, ny = (f[0] - p[0]) / ln, (f[1] - p[1]) / ln
        if y < hy + 60:
            nx, ny = (-1.0 if x > hx else 1.0), 0.0
        tx, ty = -ny, nx
        a = (p[0] - 2.2 * nx - 5 * tx, p[1] - 2.2 * ny - 5 * ty)
        b = (p[0] - 2.2 * nx + 5 * tx, p[1] - 2.2 * ny + 5 * ty)
        fa = (p[0] + 1.3 * nx - 5 * tx, p[1] + 1.3 * ny - 5 * ty)
        fb = (p[0] + 1.3 * nx + 5 * tx, p[1] + 1.3 * ny + 5 * ty)
        add("standup %d" % (i + 1), MAT_RUBBER,
            np.minimum(ehart.sd_seg(X, Y, a, b) - 1.7, ehart.sd_seg(X, Y, fa, fb) - 1.5))
        standups.append(dict(face=(fa, fb), n=(nx, ny), centre=p))
    # bumpers
    for i, b in enumerate(L["bumpers"]):
        add("bumper %d" % (i + 1), MAT_KICK, circle(b, float(L["bumper_r"])))
    # wormholes: a horseshoe behind each scoop, its arms cut 5 short of the art's
    worms = {}
    for name, wp in L["wormholes"].items():
        w_, f = T(wp), T(fmid)
        ln = math.hypot(w_[0] - f[0], w_[1] - f[1])
        nx, ny = (w_[0] - f[0]) / ln, (w_[1] - f[1]) / ln
        r = np.hypot(X - w_[0], Y - w_[1])
        back = (X - w_[0]) * nx + (Y - w_[1]) * ny
        add("wormhole " + name, MAT_WALL, np.maximum(np.abs(r - (L["wormhole_r"] + 2.4)) - 1.2, -(back - 6.0)))
        worms[name] = dict(centre=w_, n=(nx, ny))

    d0 = np.stack([d for _, _, d in shapes])
    which = d0.argmin(0)
    mats = np.array([m for _, m, _ in shapes], np.uint8)
    d0 = d0.min(0)
    mat0 = mats[which]
    # the kick faces win wherever they are within a hair of the nearest surface
    for (name, m, d) in shapes:
        if m == MAT_KICK and "face" in name:
            mat0 = np.where(d <= d0 + 0.3, MAT_KICK, mat0)

    # ------------------------------------------------------------ patches --
    patches = []

    def patch(name, kind, mat, d, pad=BALL_R + 3):
        solid = d < BALL_R
        ys, xs = np.nonzero(solid)
        bb = (max(0, int(xs.min()) - 2), max(0, int(ys.min()) - 2), min(W, int(xs.max()) + 3),
              min(H, int(ys.max()) + 3))
        patches.append(dict(name=name, kind=kind, mat=mat, d=d.astype(np.float32), bbox=bb))

    for i, (x, y) in enumerate(L["drops"]):
        patch("drop %d" % (i + 1), "drop", MAT_RUBBER,
              ehart.sd_box(X, Y, x - 0.5, y * ASPECT + 3.5, x + 0.5, (y + 9) * ASPECT - 3.5) - 3.5)
    d_gate = -poly(interior(L, closed=True))
    d_gate = np.where((X > cx) & (Y < (pl[1] + 8) * ASPECT), d_gate, 99.0)     # the gate is only the corner
    patch("plunger gate", "gate", MAT_WALL, d_gate)
    for n, a, b in (("left", (pfx0, 418), (pfx0 + 12, 436)), ("right", (pfx1, 418), (pfx1 - 12, 436))):
        patch("orbit foot " + n, "oneway", MAT_WALL, capsule(a, b, 1.0))

    # --------------------------------------------------------- the ramp ----
    rp = [T(p) for p in L["ramp"]]
    e0 = rp[0]
    ln = math.hypot(rp[1][0] - e0[0], rp[1][1] - e0[1])
    mdir = ((rp[1][0] - e0[0]) / ln, (rp[1][1] - e0[1]) / ln)      # up the ramp, at the mouth
    tail = (e0[0] - mdir[0] * 26, e0[1] - mdir[1] * 26)            # the channel runs out past the mouth
    last = rp[-1]
    ln2 = math.hypot(last[0] - rp[-2][0], last[1] - rp[-2][1])
    edir = ((last[0] - rp[-2][0]) / ln2, (last[1] - rp[-2][1]) / ln2)
    end = (last[0] + edir[0] * 10, last[1] + edir[1] * 10)
    centre = fillet([tail] + rp + [end], 22.0)
    d_c = ehart.sd_pline(X, Y, centre)
    HW_RAMP, HW_MOUTH = 3.5, 12.0
    s_m = (X - e0[0]) * mdir[0] + (Y - e0[1]) * mdir[1]            # along the mouth's axis, + up the ramp
    t_m = -(X - e0[0]) * mdir[1] + (Y - e0[1]) * mdir[0]           # across it
    # the mouth is a funnel: HW_MOUTH either side at the mouth line, narrowing to the
    # channel 30 units up the ramp
    hw = HW_RAMP + (HW_MOUTH - HW_RAMP) * np.clip((30.0 - s_m) / 30.0, 0, 1)
    near = (s_m > -30) & (s_m < 34) & (np.abs(t_m) < 30)
    d_f = np.where(near, np.abs(t_m) - hw, 99.0)
    # negative = solid for the centre once BALL_R is added, as on level 0
    d1 = np.minimum(d_c - HW_RAMP, d_f)                            # < 0 inside the channel
    d1 = -(d1) + BALL_R                                            # < BALL_R outside it: solid
    ramp_in = (np.abs(t_m) <= HW_MOUTH) & (s_m >= -5) & (s_m <= 7)

    # -------------------------------------------------------- regions ------
    regions = []                                   # (id, name, mask), later entries on top

    def region(name, mask):
        regions.append((REG[name], name, mask))

    def rect(x0, y0, x1, y1):
        return (X >= x0) & (X < x1) & (Y >= y0 * ASPECT) & (Y < y1 * ASPECT)

    hc = T(L["hole"])
    region("WELL", np.hypot(X - hc[0], Y - hc[1]) < L["well_r"])
    region("ORBIT_L", rect(o_l[0], o_l[1], o_l[2], o_l[3] - 12))
    region("ORBIT_R", rect(o_r[0], o_r[1], o_r[2], o_r[3] - 12))
    region("ARCH_TOP", rect(cx - 15, pfy0, cx + 15, pfy0 + 22))
    region("PLUNGER", rect(lx0, pl[1] + 4, lx1, lane_floor))
    fw = L["feed_wall"]
    region("FEED", rect(fw[0][0] + 2, fw[0][1], g_r - 2, fw[1][1]))
    region("DRAIN", rect(0, 588, W, H))
    iy = sl_l[0][1] + 18
    region("INLANE_L", rect(g_l - 1, iy, sl_l[0][0], iy + 12))
    region("INLANE_R", rect(sl_r[0][0], iy, g_r + 1, iy + 12))
    region("OUTLANE_L", rect(pfx0, iy, g_l - 3, iy + 12))
    region("OUTLANE_R", rect(g_r + 3, iy, pfx1, iy + 12))
    for i, (lx, ly) in enumerate(lanes):
        region("TOPLANE%d" % (i + 1), rect(lx - 9, ly - 11, lx + 9, ly + 11))
    region("SPIN_L", rect(o_l[0], o_l[3] - 12, o_l[2], o_l[3] + 4))
    region("SPIN_R", rect(o_r[0], o_r[3] - 12, o_r[2], o_r[3] + 4))
    kx, ky = L["kickback"]
    region("KICKBACK", rect(pfx0, ky - 10, g_l - 3, ky + 6))
    region("RAMP_IN", ramp_in)
    for name in ("A", "B"):
        c = worms[name]["centre"]
        region("WORM_" + name, np.hypot(X - c[0], Y - c[1]) < 18.0)
    for i, b in enumerate(L["bumpers"]):
        region("BUMPER%d" % (i + 1), circle(b, L["bumper_r"] + BALL_R + 4.0) < 0)
    for (fa, fb), n in zip(kick_faces, ("SLING_L", "SLING_R")):
        region(n, ehart.sd_seg(X, Y, fa, fb) < 2.0 + BALL_R + 5.0)
    for i, s in enumerate(standups):
        (fa, fb), (nx, ny), c = s["face"], s["n"], s["centre"]
        front = (X - c[0]) * nx + (Y - c[1]) * ny > -1.0
        region("STANDUP%d" % (i + 1), (ehart.sd_seg(X, Y, fa, fb) < 1.5 + BALL_R + 3.5) & front)

    props = dict(
        hole=hc, hole_r=float(L["hole_r"]), well_r=float(L["well_r"]),
        moon=dict(r=float(L["moon_r"]), orbit_r=float(L["moon_orbit_r"]), arc=L["moon_arc"]),
        bumpers=[T(b) for b in L["bumpers"]], bumper_r=float(L["bumper_r"]),
        worms={k: dict(centre=v["centre"], out=(-v["n"][0], -v["n"][1])) for k, v in worms.items()},
        drops=[(x - 4, y, x + 4, y + 9) for x, y in L["drops"]],
        flippers=[dict(name="left", pivot=T(L["flippers"][0][0]), tip=T(L["flippers"][0][1]), key="L"),
                  dict(name="right", pivot=T(L["flippers"][1][0]), tip=T(L["flippers"][1][1]), key="R"),
                  dict(name="upper", pivot=T(L["upper_flipper"][0]), tip=T(L["upper_flipper"][1]), key="R")],
        plunger=dict(x=(lx0 + lx1) / 2.0, rest_y=(lane_floor) * ASPECT - BALL_R, lane=(lx0, pl[1], lx1, lane_floor)),
        ramp=dict(mouth=e0, dir=mdir, end=last, centre=centre, cross_y=(L["ramp"][L["ramp_wire"]][1] + 14) * ASPECT),
        kickback=T((kx, ky)), slow_zone=L["slow_zone"], framings=L["framings"],
        displays=L["displays"], standups=[s["centre"] for s in standups],
        spinners=[T(s) for s in L["spinners"]],
    )
    return dict(L=L, shapes=shapes, d0=d0, mat0=mat0, patches=patches, d1=d1.astype(np.float32),
                regions=regions, props=props, ramp_centre=centre, kick_faces=kick_faces)


def region_map(C):
    """One region id a world pixel (later regions on top)."""
    out = np.zeros((H, W), np.uint8)
    for rid, _, mask in C["regions"]:
        out[mask] = rid
    return out


# ------------------------------------------------------------------- plate --
def render_plate(L, cache=True):
    """The plate ehart paints for this layout: indices, the palette, the lamp
    and cycle tables, and the flipper/moon sprites' rest picture. Cached in
    sim/eh.plate.npz (ehart takes about ten seconds)."""
    path = os.path.join(HERE, "eh.plate.npz")
    key = repr(sorted((k, repr(v)) for k, v in L.items()))
    if cache and os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        if str(z["key"]) == key:
            return {k: z[k] for k in z.files}
    cv = ehart.build(L)
    pal = ehart.palette(cv)
    _, plate = ehart.finish(L, cv, pal, False, False)
    _, full = ehart.finish(L, cv, pal, True, True)
    wall = cv.wall.reshape(H, ehart.S, W, ehart.S).mean((1, 3))
    lamps = [(lm["name"], lm["group"], lm["core"], lm["halo"],
              [int(v) for v in ehart.dac(lm["on"])], [int(v) for v in ehart.dac(lm["off"])],
              [int(v) for v in ehart.dac(lm["halo_on"])], [int(v) for v in ehart.dac(lm["halo_off"])])
             for lm in cv.lamps]
    cycles = [(n, a, ln, cv.turn[n]) for n, (a, ln) in cv.cycles.items()]
    out = dict(key=key, plate=plate, full=full, pal=pal, wall=wall.astype(np.float32),
               lamps=np.array(lamps, dtype=object), cycles=np.array(cycles, dtype=object))
    np.savez_compressed(path, **out)
    return out


# ----------------------------------------------------------------- overlay --
def overlay(C, P, path, sx=3, sy=3.6):
    """The collision layer over the art at the tube's true shape."""
    pal = P["pal"].astype(np.float32)
    rgb = pal[P["plate"]] * 0.55
    d0, d1 = C["d0"], C["d1"]

    def tint(mask, col, a):
        rgb[mask] = rgb[mask] * (1 - a) + np.array(col, np.float32) * a

    tint(d0 < 0, (255, 60, 60), 0.55)                              # level 0 walls
    tint(C["mat0"] == MAT_KICK, (0, 0, 0), 0.0)
    tint((d0 < 0) & (C["mat0"] == MAT_KICK), (255, 220, 40), 0.6)
    tint((d0 < 0) & (C["mat0"] == MAT_RUBBER), (255, 140, 200), 0.4)
    tint((d0 >= BALL_R) & (d0 < BALL_R + 1.0), (255, 255, 0), 0.9)  # where the centre stops
    tint((d1 < BALL_R) & (d1 > BALL_R - 1.2), (190, 120, 255), 0.9)  # the ramp's channel edge
    for p in C["patches"]:
        col = {"drop": (120, 255, 120), "gate": (255, 150, 0), "oneway": (0, 255, 255)}[p["kind"]]
        tint(p["d"] < 0, col, 0.7)
        tint((p["d"] >= BALL_R) & (p["d"] < BALL_R + 1.0) & (d0 >= BALL_R), col, 0.8)
    rm = region_map(C)
    edge = np.zeros((H, W), bool)
    edge[:-1] |= rm[:-1] != rm[1:]
    edge[:, :-1] |= rm[:, :-1] != rm[:, 1:]
    tint(edge, (80, 200, 255), 0.7)
    h2 = int(round(H * sy))
    rows = np.minimum((np.arange(h2) / sy).astype(int), H - 1)
    big = np.repeat(rgb[rows], sx, 1)
    img = Image.fromarray(np.clip(big, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for f in C["props"]["flippers"]:
        a, b = f["pivot"], f["tip"]
        d.line([a[0] * sx, a[1] / ASPECT * sy, b[0] * sx, b[1] / ASPECT * sy], fill=(255, 255, 255), width=3)
    for rid, name, mask in C["regions"]:
        ys, xs = np.nonzero(mask)
        if len(xs):
            d.text((xs.mean() * sx - 14, ys.mean() * sy - 5), name, fill=(170, 230, 255))
    img.save(path, optimize=True)
    return img.size


def check_against_art(C, P):
    """Where this layer's undilated level-0 walls and the art's wall flag
    disagree, by pixel count, with the known reasons named."""
    art = P["wall"] > 0.5
    mine = C["d0"] < 0
    rows = []
    only_art = art & ~mine
    only_mine = mine & ~art
    rows.append(("art wall flag, pixels", int(art.sum())))
    rows.append(("collision level 0, pixels", int(mine.sum())))
    rows.append(("in both", int((art & mine).sum())))
    rows.append(("art only (spinners, kickback, plunger cap, lane's last 2 px, shorter arms/wall)", int(only_art.sum())))
    ext = C["shapes"][0][2] < 0
    rows.append(("collision only", int(only_mine.sum())))
    rows.append(("  of which the outside beyond the art's 4.2-unit rail band", int((only_mine & ext).sum())))
    rows.append(("  of which inside the playfield (bumper bodies, sling plastics, apron, stand-up faces)",
                 int((only_mine & ~ext).sum())))
    return rows, only_art, only_mine


def main():
    C = build()
    P = render_plate(C["L"])
    md = os.path.join(HERE, "masks")
    os.makedirs(md, exist_ok=True)

    def save(name, mask):
        Image.fromarray((mask.astype(np.uint8) * 255)).convert("1").save(os.path.join(md, name + ".png"))

    save("walls-level0", C["d0"] < 0)
    save("centre-solid-level0", C["d0"] < BALL_R)
    save("ramp-channel-level1", C["d1"] >= BALL_R)
    for p in C["patches"]:
        save("patch-" + p["name"].replace(" ", "-"), p["d"] < 0)
    Image.fromarray(region_map(C) * 8).save(os.path.join(md, "regions.png"))
    rows, only_art, only_mine = check_against_art(C, P)
    diff = np.zeros((H, W, 3), np.uint8)
    diff[C["d0"] < 0] = (70, 70, 70)
    diff[only_art] = (255, 60, 60)
    diff[only_mine & ~(C["shapes"][0][2] < 0)] = (60, 160, 255)
    Image.fromarray(diff).save(os.path.join(md, "diff-against-art.png"))
    for k, v in rows:
        print("%-90s %7d" % (k, v))
    print("overlay", overlay(C, P, os.path.join(HERE, "eh-collision.png")))
    print("%d shapes, %d patches, %d regions" % (len(C["shapes"]), len(C["patches"]), len(C["regions"])))
    for name, why in DIVERGENCES:
        print(" * %s: %s" % (name, why))
    for name, a, b, why in LAYOUT_MOVES:
        print(" > moved %s %s -> %s: %s" % (name, a, b, why))


if __name__ == "__main__":
    main()
