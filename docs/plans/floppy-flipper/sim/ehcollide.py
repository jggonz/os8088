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

WHERE THIS LAYER STILL DIFFERS FROM THE ART is the list DIVERGENCES below. None
of it is a position: the layout it plays is ehlayout's own, and every wall is
built from the same shape functions ehart paints with.
"""
import copy
import math
import hashlib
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
           INLANE_L=27, INLANE_R=28, OUTLANE_L=29, OUTLANE_R=30, FOOT_L=31, FOOT_R=32)

# ------------------------------------------------- where the two still differ --
# The layout the model plays IS ehlayout.LAYOUTS['glass'] now, and the walls
# are built from ehart's own shape functions (divider, foot_arc, gate_arc,
# ramp_line, ramp_mouth), so position for position the picture and this
# layer agree. What is left is not a position: it is a thing the art paints
# that the ball does not treat as a plain wall.
DIVERGENCES = [
    ("props that are not walls", "the spinner plates, the kickback's chevron and the plunger's cap carry the "
     "art's wall flag (it drives the Hercules outline); here a spinner and the kickback are regions the ball "
     "passes over, and the plunger is a launch from the lane's floor."),
    ("solid props", "bumpers are whole discs with the kicker material, slingshots whole triangles, the "
     "stand-ups' faces and the seven HORIZON targets are walls (targets only while up, with corners "
     "rounded to 3.5 so the bank's top is no shelf). The art flags only a bumper's skirt, a sling's band "
     "and a stand-up's bracket."),
    ("the ramp", "is level 1: a channel for the ball's centre between the painted rails and funnel "
     "guides. On level 0 it is no wall at all - a ball passes under it everywhere and goes up only "
     "through the mouth."),
    ("the plunger gate", "the art paints the gate WIRE; shut, the whole corner behind the wire is solid."),
    ("the orbit scoops", "one-way: only the upper side of each wire is in the map, so a ball rising "
     "under it passes."),
]
LAYOUT_MOVES = []            # folded into ehlayout.py (see its comment block)


def play_layout():
    """The layout the simulator plays: ehlayout's glass layout, as it stands."""
    return copy.deepcopy(LAYOUTS["glass"])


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
    lx0, lx1 = float(pl[0]), float(pl[2])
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
    lx0, lx1 = float(pl[0]), float(pl[2])
    lane_floor = pl[3] - 41.0
    shapes = []                                    # (name, material, field)

    def add(name, mat, d):
        shapes.append((name, mat, d.astype(np.float32)))

    # the outside, and the apron's two wedges with the drain between them
    add("exterior", MAT_WALL, -poly(interior(L)))
    wl = [(pfx0 - 12, ay - 22), (125, ay + 2), (125, H + 30), (-12, H + 30)]
    wr = [(2 * cx - x, y) for x, y in wl]
    add("apron", MAT_WALL, np.minimum(poly(wl), poly(wr)))
    # the orbit lanes' inner guides, flared at the foot
    g_l, g_r = o_l[2] + 2, o_r[0] - 2
    for side, n in ((0, "left"), (1, "right")):
        og = ehart.orbit_guide(L, side)
        add("orbit guide " + n, MAT_WALL, ehart.sd_pline(X, Y, [T(p) for p in og]) - 2.0)
        add("orbit guide %s posts" % n, MAT_RUBBER,
            np.minimum(circle((og[0][0], og[0][1] - 1), 3.0), circle((og[-1][0], og[-1][1] + 1), 3.0)))
    # the top lanes' guides
    lanes = L["top_lanes"]
    step = lanes[1][0] - lanes[0][0]
    for i in range(len(lanes) + 1):
        gx = lanes[0][0] - step / 2 + i * step
        add("top lane guide %d" % i, MAT_WALL, capsule((gx, lanes[0][1] - 6), (gx, lanes[0][1] + 6), 6.0))
    # the plunger lane's gate post, on the divider's top
    add("gate post", MAT_RUBBER, capsule(((pfx1 + lx0) / 2, pl[1] + 2), ((pfx1 + lx0) / 2, pl[1] + 3),
                                         (lx0 - pfx1) / 2))
    # slingshots: the whole triangle inside the painted band; the long face kicks
    kick_faces = []
    for sgn, tri, n in ((1, sl_l, "left"), (-1, sl_r, "right")):
        d = poly(tri) - 2.0
        for p in tri:
            d = np.minimum(d, circle(p, 2.7))
        add("sling " + n, MAT_RUBBER, d)
        a, b = T(tri[0]), T(tri[2])                               # the face toward the table's centre
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        fa, fb = (a[0] + ux * 9, a[1] + uy * 9), (b[0] - ux * 9, b[1] - uy * 9)
        add("sling %s face" % n, MAT_KICK, ehart.sd_seg(X, Y, fa, fb) - 2.05)
        kick_faces.append((fa, fb))
    # inlane guides: the divider between inlane and outlane, tangent onto the flipper's hub
    for side, n in ((0, "left"), (1, "right")):
        p0, p1, p2 = ehart.divider(L, side)
        add("divider " + n, MAT_WALL, ehart.sd_pline(X, Y, [T(p0), T(p1), T(p2)]) - 1.5)
        add("divider %s post" % n, MAT_RUBBER, circle(p0, 2.0))
    # the upper flipper's feed wall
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
    feet = []
    for side, n in ((0, "left"), (1, "right")):
        arc = ehart.foot_arc(L, side)
        feet.append(arc)
        patch("orbit foot " + n, "oneway", MAT_WALL, ehart.sd_pline(X, Y, [T(p) for p in arc]) - 1.0)

    # --------------------------------------------------------- the ramp ----
    solid, wire = ehart.ramp_line(L)
    e0, mdir, mperp, (m_l, m_r, len_l, len_r) = ehart.ramp_mouth(L)
    rw = float(L["ramp_w"])
    HW_RAMP = rw - 1.0 - BALL_R                                    # rail's inner face less the ball: 3.0
    tail = (e0[0] - mdir[0] * 26, e0[1] - mdir[1] * 26)            # the channel runs out past the mouth
    last = wire[-1]
    ln2 = math.hypot(last[0] - wire[-2][0], last[1] - wire[-2][1])
    edir = ((last[0] - wire[-2][0]) / ln2, (last[1] - wire[-2][1]) / ln2)
    end = (last[0] + edir[0] * 10, last[1] + edir[1] * 10)
    centre = [tail] + solid + wire[1:] + [end]
    d_c = ehart.sd_pline(X, Y, centre)
    # THE FUNNEL, IN THE RAMP'S OWN COORDINATES (ehart.ramp_frame): s along the centre line from the
    # mouth, t across it (+ toward the right-hand rail). The CENTRE may be m_l / m_r off the line at
    # the mouth, closing to the channel over each guide's length - the guides the art paints, which
    # are the ramp's rails flared. (They ran straight on along the first leg, and ended 7 units to
    # the right of the channel they fed.)
    # SIXTH PASS: the guides are ehart.ramp_rail_lines' two CURVES (the art's rails, each one smooth
    # line from the mouth's post into the ramp's own rail), and the centre may come within RAIL_CLEAR
    # of either. RAIL_CLEAR is 8.5 through the funnel - what the old rule (|t| under a width that
    # closed in a straight line) left between the centre and a guide's line, measured square to the
    # guide - and grows to rw - HW_RAMP by s_hand, where the funnel hands over to the channel.
    s_m, t_m = ehart.ramp_frame(L, X, Y)
    between = ehart.ramp_between(L, X, Y)
    if between is None:
        d_f = np.full(X.shape, 99.0, np.float32)
    else:
        inside, s_hand = between
        clear = 8.5 + (rw - HW_RAMP - 8.5) * ehart.smooth(max(len_l, len_r), s_hand, s_m)
        near = (s_m > -30) & (s_m < s_hand) & (np.abs(t_m) < max(m_l, m_r) + 12)
        d_f = np.where(near, clear - inside, 99.0)
    # negative = solid for the centre once BALL_R is added, as on level 0
    d1 = np.minimum(d_c - HW_RAMP, d_f)                            # < 0 inside the channel
    d1 = -(d1) + BALL_R                                            # < BALL_R outside it: solid
    ramp_in = (t_m >= -m_l) & (t_m <= m_r) & (s_m >= -5) & (s_m <= 7)

    # -------------------------------------------------------- regions ------
    regions = []                                   # (id, name, mask), later entries on top

    def region(name, mask):
        regions.append((REG[name], name, mask))

    def rect(x0, y0, x1, y1):
        return (X >= x0) & (X < x1) & (Y >= y0 * ASPECT) & (Y < y1 * ASPECT)

    hc = T(L["hole"])
    region("WELL", np.hypot(X - hc[0], Y - hc[1]) < L["well_r"])
    # an orbit lane's FIELD (ffsim's G_LANE) runs from its spinner up the wall to the arch's shoulder
    region("ORBIT_L", rect(o_l[0], pfy0 + 43, o_l[2], o_l[3] - 12))
    region("ORBIT_R", rect(o_r[0], pfy0 + 43, o_r[2], o_r[3] - 12))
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
    ft = L["orbit_feet"]

    def bend(x0, sgn):
        """Inside an orbit lane's bend: between its inner guide and its outer wire."""
        bx, by_ = x0 + sgn * ft["r"], ft["top"] * ASPECT
        rr = np.hypot(X - bx, Y - by_)
        ang = np.degrees(np.arctan2(Y - by_, -(X - bx) * sgn))
        return (rr < ft["r"] + 2) & (rr > ft["r"] - 22) & (ang > -2) & (ang < ft["sweep"] + 6)

    region("FOOT_L", bend(pfx0, 1))
    region("FOOT_R", bend(pfx1, -1))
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
        ramp=dict(mouth=e0, dir=mdir, end=last, centre=centre, cross_y=(L["ramp"][L["ramp_wire"]][1] + 14) * ASPECT,
                  half=HW_RAMP),
        kickback=T((kx, ky)), slow_zone=L["slow_zone"], framings=L["framings"],
        displays=L["displays"], standups=[s["centre"] for s in standups],
        spinners=[T(s) for s in L["spinners"]],
    )
    return dict(L=L, shapes=shapes, d0=d0, mat0=mat0, patches=patches, d1=d1.astype(np.float32),
                regions=regions, props=props, ramp_centre=centre, kick_faces=kick_faces, feet=feet)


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
    with open(ehart.__file__.replace(".pyc", ".py"), "rb") as f:      # the painter too: a change to the art
        key = hashlib.md5(f.read()).hexdigest() + " "                # with no change of layout must not
    key += repr(sorted((k, repr(v)) for k, v in L.items()))          # be served the old plate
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


def _grow(m):
    """A mask grown by one pixel each way (the art's edges are anti-aliased)."""
    g = m.copy()
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    g[:, 1:] |= m[:, :-1]
    g[:, :-1] |= m[:, 1:]
    return g


def check_against_art(C, P):
    """Do the art's wall flag and this layer's level-0 walls agree? Pixel
    counts, with every KNOWN difference (DIVERGENCES) taken out by name; what
    is left, `unexplained`, should be nothing but edge pixels."""
    L = C["L"]
    art = P["wall"] > 0.5
    mine = C["d0"] < 0
    for p in C["patches"]:
        if p["kind"] == "oneway":
            mine = mine | (p["d"] < 0)
    named = {n: d < 0 for n, _, d in C["shapes"]}
    ext = named["exterior"]
    solid_props = np.zeros((H, W), bool)
    for n, m in named.items():
        if n.startswith(("bumper", "sling", "standup", "apron")):
            solid_props |= m
    props = np.zeros((H, W), bool)                 # painted with the wall flag, not walls here
    for sx, sy in L["spinners"]:
        props |= (np.abs(X - sx) < 11) & (np.abs(Y - sy * ASPECT) < 4)
    kx, ky = L["kickback"]
    props |= (np.abs(X - kx) < 9) & (np.abs(Y - (ky + 1) * ASPECT) < 6)
    pl = L["plunger"]
    props |= (X > pl[0]) & (X < pl[2]) & (Y > (pl[3] - 44) * ASPECT) & (Y < (pl[3] - 30) * ASPECT)
    only_art = art & ~_grow(mine) & ~props
    only_mine = mine & ~_grow(art) & ~ext & ~solid_props
    rows = [("art wall flag, pixels", int(art.sum())),
            ("collision level 0 walls and scoops, pixels", int(mine.sum())),
            ("in both", int((art & mine).sum())),
            ("art only, in the props that are regions here (spinners, kickback, plunger cap)", int((art & ~mine & props).sum())),
            ("collision only, outside the art's 4.2-unit rail band (the hull beyond it)", int((mine & ~art & ext).sum())),
            ("collision only, in props solid here (bumper bodies, sling plastics, stand-up faces, apron)",
             int((mine & ~art & ~ext & solid_props).sum())),
            ("UNEXPLAINED: art only, more than a pixel from any collision wall", int(only_art.sum())),
            ("UNEXPLAINED: collision only, more than a pixel from any art wall", int(only_mine.sum()))]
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
    Image.fromarray(region_map(C) * 7).save(os.path.join(md, "regions.png"))
    rows, only_art, only_mine = check_against_art(C, P)
    diff = np.zeros((H, W, 3), np.uint8)
    diff[C["d0"] < 0] = (70, 70, 70)
    diff[only_art] = (255, 60, 60)
    diff[only_mine] = (60, 160, 255)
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
