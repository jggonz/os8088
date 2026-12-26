#!/usr/bin/env python3
"""Event Horizon's first-draft layout: the positions, and a diagram of them.

A PLANNING file, not an asset. It is the one place the draft positions in
docs/plans/completed/FLOPPY-FLIPPER-EVENT-HORIZON.md are written down, so the diagram and
the concept art (ehart.py) cannot disagree. Import LAYOUTS, or run it:

    python3 docs/plans/floppy-flipper/ehlayout.py      # writes both diagrams

UNITS. x is world pixels, y is world lines: the table is 320 x 600 and a view
is 320 x 200. A 320x200 screen fills a 4:3 tube, so A PIXEL IS 1.2 TIMES AS
TALL AS IT IS WIDE (ASPECT). Anything round is therefore an ellipse in these
units: a radius r below is its HORIZONTAL radius in pixels, and its vertical
radius is r / ASPECT lines. The diagram is drawn with y stretched by ASPECT,
so it shows the table's true proportions.

TWO VARIANTS of the display placement, because the owner wants both
prototyped and the choice made on measured cost:
  glass - two 128x64 displays set into the floor as glass panels the ball
          rolls over (dots of 2 pixels), one above the hole and one between
          the slingshots. A display is in view in every framing.
  edge  - two 256x64 displays (dots of 4 pixels) outside the playfield, in
          the backboard and the apron. No ball ever crosses one.
"""
import math
import os

W, H, VIEW = 320, 600, 200
ASPECT = 1.2                         # a pixel's height over its width


def mirror(tri):
    return [(W - 20 - x, y) for x, y in tri]     # about the playfield's centre, x = 150


# Revised by the concept-art pass (ehart.py), where the first draft could not
# be drawn round a 16-pixel ball. In both variants: the orbit lanes are 20 wide
# (were 16, the ball's own width); the HORIZON bank, the upper stand-ups and
# the ramp moved inward to clear them and each other; the slingshots moved in
# and up so an outlane AND an inlane fit beside each and a ball passes between
# a slingshot and its flipper; the ramp's return is a wire rail over the left
# orbit's guide and ends in the left inlane (`ramp_wire` is where it starts).
# glass: the panels sit near the playfield's centre (x 88-216), not the screen's;
# bumper 3 is 4 lines higher, clear of the ramp's crossing. edge: the arch
# starts 6 lines under the backboard display and everything above the hole
# moved down to suit; the plunger lane's top is at 126.
#
# The THIRD FLIPPER (`upper_flipper`, rest pose, pivot then tip) is on the
# right below the hole, pointing down-left: it swings up and sends the ball
# left and a little upward at the HORIZON bank. It is fed by a short lane
# (`feed_wall` is its left wall, with the right-hand stand-ups mounted on it;
# the right orbit's guide is its right wall) that catches a ball coming down
# the right side and drops it on the flipper's heel. A ball that misses rolls
# off the tip onto the open floor above the main flippers. To make room the
# ramp's entrance moved up beside the hole's frame (it was at 232,410) and its
# right leg now leans in to it; the ramp passes over the top of the feed lane,
# not over the flipper.
# Wormhole A moved 6 right and the spinner lamps into the lane mouths, to give
# each wormhole a vortex of radius 20 on the floor.
# The THIRD PASS folded the play layout back in (sim/ehcollide.py had kept
# it as overrides): what the host model needed in order to PLAY is now what
# the art paints.
#   plunger      22 wide (was 18: a 16-pixel ball's centre had a 2-pixel lane).
#   displays     64 x 24 dots, the owner's choice: 48 lines each.
#   upper_flipper  rests 62 degrees below level (was 34): a flipper throws
#                along its face's normal, and at 34 that is over the hole,
#                never at the HORIZON bank.
#   feed_wall    ends at 336 (was 348), clear of the ramp's mouth.
#   wormhole B   26 left and 18 up: where it was, it closed the right orbit's
#                foot into a pocket, and it stood in the line of the left
#                flipper's shot at the right orbit.
#   slings       2 pixels inward and their lower corners 10 lines higher:
#                the inlane is 19 wide and its way out under the sling 24.
#   moon_arc     ends at 320 degrees (340 wedged a ball against the stand-ups).
#   ramp_w       the ramp's half width, rail to rail centre: 12 (was 9.2,
#                which left a 16-pixel ball 0.2 either side).
#   ramp_fillet  the radius its corners are rounded to.
#   ramp_mouth   the mouth is a funnel: (left, right, length[, right length])
#                - a ball whose CENTRE crosses the mouth within `left` /
#                `right` units of the ramp's axis goes up, and each guide
#                closes to the ramp's own rail over its length, MEASURED ALONG
#                THE RAMP'S CENTRE LINE (ehart.ramp_frame), so a guide IS the
#                ramp's rail, flared: it ends on the rail, wherever the ramp
#                has bent to by then. (Until the fifth play test the funnel
#                ran straight on along the first leg for all 92 units while
#                the ramp bent left under it, and its guides ended 7 pixels
#                to the right of the rails they were meant to join - over the
#                right orbit lane.) Both guides close at about 18 degrees:
#                the right-hand one over 50 units, so that it stands clear of
#                the orbit lane's inner guide all the way down.
#   displays     THE UPPER DISPLAY IS AT x = 80 (was 88): its frame, 4 pixels
#                wider each side, stood 4.8 units into the ramp's left rail at
#                its top right corner. At 80 it clears that rail by 1.9 and
#                the wire rail on its left by 2.6; at 72 (the owner's first
#                figure, 16 pixels) it would stand 3.7 into the wire rail. 8
#                is also the grid a display's x must keep (check(), below).
#   orbit_feet   THE BEND at the foot of each orbit lane (third pass). From
#                line `top` (the foot of the `orbits` rectangle) the lane
#                curves inward on a circle whose centre is level with `top`:
#                its OUTER wall is a one-way wire of radius `r` (true units)
#                swept `sweep` degrees, so the mouth looks down the line a
#                shot comes up from the far flipper, and the ball enters ALONG
#                the lane instead of across it. A ball falling down the lane
#                rides the wire out toward that flipper (and the wire's spring
#                takes its speed); a ball rising under the wire (the kickback,
#                or a shot that was a little low) lifts it and joins the lane.
#   orbit_inner  degrees: the lane's inner guide follows the same centre for
#                this much of the bend and stops, well short of `sweep`: the
#                rest is the mouth. (It replaces `orbit_flare`, a straight
#                lean, which is gone.)
#   The spinners moved up with the feet of the `orbits` rectangles, to the last
#   of the straight lane. WORMHOLE B CROSSED THE TABLE: on the right it stood
#   in the line from the left flipper to the right orbit's mouth (it took the
#   five steps of timing next to the orbit's own, and nowhere on that side is
#   clear of both the ramp's line and the orbit's); on the left, the line to
#   the left orbit passes well clear of it. The lower stand-ups made room: they
#   are above it now, between it and the left orbit's guide.
#   gate_arc     the plunger lane's one-way gate is a sprung wire along the
#                mirror of the left arch: shut, the right orbit has a smooth
#                outer wall like the left's.
GLASS = dict(
    name="glass",
    playfield=(8, 4, 292, 578),                  # the floor between the walls
    apron=(8, 578, 292, 600),
    plunger=(296, 60, 318, 596),
    displays={"G1 scanner": (80, 158, 208, 206), "G2 helm": (88, 448, 216, 496)},
    dot=2,                                       # a dot's width in pixels
    display_dots=(64, 24),                       # the dot grid: columns, rows
    dot_lines=2, dot_gap=0,                      # lit lines a dot row, dark lines under it
    framings=[("TOP", 0), ("HOLE", 150), ("LOWER", 290), ("BASE", 400)],
    top_lanes=[(112, 39), (150, 39), (188, 39)],             # centres; 18 x 22
    bumpers=[(112, 84), (178, 78), (146, 108)], bumper_r=13,
    hole=(150, 300), hole_r=9, disk_r=40, well_r=62,
    moon_orbit_r=70, moon_arc=(200, 320), moon_r=8,
    drops=[(39, 262 + 11 * i) for i in range(7)], drop_word="HORIZON",
    standups=[(238, 266), (238, 290), (240, 124), (254, 108)],
    ramp=[(234, 342), (252, 300), (258, 270), (258, 240), (244, 172), (214, 134), (86, 134),
          (52, 170), (30, 250), (30, 430), (40, 464)],
    ramp_wire=6,                                 # ramp[6:] is the wire rail
    ramp_w=12.0, ramp_fillet=22.0, ramp_mouth=(34.0, 20.0, 116.0, 66.0),
    upper_flipper=((263, 362), (248, 386)),
    feed_wall=((245, 256), (245, 336)),
    wormholes={"A": (52, 120), "B": (88, 402)}, wormhole_r=9,
    orbits=[(8, 130, 28, 350), (272, 130, 292, 350)],
    orbit_feet=dict(top=350, r=130.0, sweep=38.0), orbit_inner=4.0,
    gate_arc=True,
    spinners=[(18, 344), (282, 344)],
    slow_zone=(60, 372, 240, 440),
    slings=[[(52, 470), (52, 504), (86, 516)], mirror([(52, 470), (52, 504), (86, 516)])],
    flippers=[((100, 548), (137, 566)), ((200, 548), (163, 566))],
    kickback=(17, 548),
)

EDGE = dict(
    name="edge",
    playfield=(8, 64, 292, 536),
    apron=(8, 536, 292, 600),
    plunger=(296, 126, 318, 596),
    displays={"D1 scanner (backboard)": (32, 8, 288, 56), "D2 helm (apron)": (32, 544, 288, 592)},
    dot=4,
    display_dots=(64, 24), dot_lines=2, dot_gap=0,
    framings=[("TOP", 0), ("HOLE", 200), ("BASE", 400)],
    top_lanes=[(112, 108), (150, 108), (188, 108)],
    bumpers=[(112, 152), (178, 146), (146, 178)], bumper_r=13,
    hole=(150, 296), hole_r=9, disk_r=40, well_r=62,
    moon_orbit_r=70, moon_arc=(200, 320), moon_r=8,
    drops=[(39, 256 + 11 * i) for i in range(7)], drop_word="HORIZON",
    standups=[(238, 262), (238, 286), (56, 380), (70, 368)],
    ramp=[(234, 338), (252, 296), (258, 268), (258, 246), (204, 206), (112, 206),
          (58, 216), (30, 246), (30, 406), (40, 428)],
    ramp_wire=5,
    ramp_w=12.0, ramp_fillet=22.0, ramp_mouth=(18.0, 10.0, 48.0),
    upper_flipper=((263, 358), (248, 382)),
    feed_wall=((245, 252), (245, 332)),
    wormholes={"A": (52, 176), "B": (88, 400)}, wormhole_r=9,
    orbits=[(8, 150, 28, 340), (272, 150, 292, 340)],
    orbit_feet=dict(top=340, r=130.0, sweep=38.0), orbit_inner=20.0,
    gate_arc=True,
    spinners=[(18, 334), (282, 334)],
    slow_zone=(60, 360, 240, 436),
    slings=[[(52, 432), (52, 466), (86, 478)], mirror([(52, 432), (52, 466), (86, 478)])],
    flippers=[((100, 510), (135, 528)), ((200, 510), (165, 528))],
    kickback=(17, 510),
)

LAYOUTS = {"glass": GLASS, "edge": EDGE}


def check(L):
    """The rules a layout's displays must keep. A display is its dot grid
    exactly. A GLASS display may sit anywhere on the floor - it need not be
    centred - but its left edge and its width are multiples of 8 pixels: the
    EGA arm writes 8 pixels a byte, and 8 serves VGA, CGA and Hercules (which
    need 4) as well."""
    cols, rows = L["display_dots"]
    for name, (x0, y0, x1, y1) in L["displays"].items():
        assert x1 - x0 == cols * L["dot"], (L["name"], name, "width is not the dot grid's")
        assert y1 - y0 == rows * (L["dot_lines"] + L["dot_gap"]), (L["name"], name, "height is not the dot grid's")
        if L["name"].startswith("glass"):
            assert x0 % 8 == 0 and (x1 - x0) % 8 == 0, (L["name"], name, "x0 and width must be multiples of 8")


for _L in LAYOUTS.values():
    check(_L)

C = dict(bg=(10, 10, 22), floor=(22, 24, 46), wall=(150, 160, 190),
         disp=(255, 170, 40), disk=(200, 90, 30), well=(120, 90, 160),
         bump=(230, 70, 90), lane=(90, 200, 255), drop=(250, 230, 90),
         stand=(120, 230, 140), ramp=(170, 130, 255), worm=(60, 220, 200),
         spin=(255, 255, 255), sling=(255, 120, 60), flip=(240, 240, 240),
         slow=(80, 125, 180), frame=(120, 255, 120), moon=(200, 200, 210),
         text=(225, 225, 235), dim=(140, 140, 160))


def draw(L, out):
    from PIL import Image, ImageDraw, ImageFont
    SX, SY = 2.0, 2.0 * ASPECT
    pad_l, pad_r, pad_t = 40 + 36 * len(L["framings"]), 250, 20
    img = Image.new("RGB", (int(pad_l + W * SX + pad_r), int(pad_t * 2 + H * SY)), C["bg"])
    d = ImageDraw.Draw(img)
    try:
        f, fb = ImageFont.load_default(size=13), ImageFont.load_default(size=15)
    except TypeError:                            # an older Pillow
        f = fb = ImageFont.load_default()

    def p(x, y):
        return (pad_l + x * SX, pad_t + y * SY)

    def box(r, **k):
        d.rectangle([p(r[0], r[1]), p(r[2], r[3])], **k)

    def circ(c, r, **k):                         # round on the glass
        d.ellipse([p(c[0] - r, c[1] - r / ASPECT), p(c[0] + r, c[1] + r / ASPECT)], **k)

    def label(x, y, s, col="text", font=None):
        d.text(p(x, y), s, fill=C[col], font=font or f)

    pf = L["playfield"]
    box(pf, fill=C["floor"], outline=C["wall"])
    box(L["apron"], outline=C["wall"])
    box(L["plunger"], outline=C["wall"])
    label(L["plunger"][0] + 2, 300, "p\nl\nu\nn\ng\ne\nr", "dim")
    d.arc([p(pf[0], pf[1]), p(pf[2], pf[1] + 86)], 180, 360, fill=C["wall"], width=2)
    for o in L["orbits"]:
        box(o, outline=C["lane"])
        label(o[0] + (18 if o[0] < 100 else -34), o[3] - 60, "orbit", "lane")
    z = L["slow_zone"]
    box(z, outline=C["slow"])
    label(z[0] + 4, z[3] - 10, "time-dilation zone (mode)", "slow")

    h = L["hole"]
    circ(h, L["well_r"], outline=C["well"])
    circ(h, L["disk_r"], fill=C["disk"])
    circ(h, L["disk_r"] * 0.55, fill=(120, 40, 10))
    circ(h, L["hole_r"], fill=(0, 0, 0), outline=(255, 220, 160))
    label(h[0] - 30, h[1] + 40, "gravity well", "well")
    r = L["moon_orbit_r"]
    d.arc([p(h[0] - r, h[1] - r / ASPECT), p(h[0] + r, h[1] + r / ASPECT)],
          L["moon_arc"][0], L["moon_arc"][1], fill=C["moon"])
    a = math.radians(250)
    circ((h[0] + r * math.cos(a), h[1] + r * math.sin(a) / ASPECT), L["moon_r"], fill=C["moon"])
    label(h[0] - 62, h[1] - 66, "moon", "moon")

    for x, y in L["top_lanes"]:
        box((x - 9, y - 11, x + 9, y + 11), outline=C["lane"])
    label(L["top_lanes"][-1][0] + 14, L["top_lanes"][-1][1] - 6, "top lanes", "lane")
    for b in L["bumpers"]:
        circ(b, L["bumper_r"], fill=C["bump"])
    label(L["bumpers"][1][0] + 18, L["bumpers"][1][1] - 2, "star cluster\n(bumpers)", "bump")
    for i, t in enumerate(L["drops"]):
        box((t[0] - 4, t[1], t[0] + 4, t[1] + 9), fill=C["drop"])
        label(t[0] + 8, t[1] - 2, L["drop_word"][i], "drop")
    for t in L["standups"]:
        box((t[0] - 5, t[1] - 4, t[0] + 5, t[1] + 4), fill=C["stand"])
    d.line([p(*q) for q in L["ramp"]], fill=C["ramp"], width=3)
    label(L["ramp"][0][0] - 6, L["ramp"][0][1] + 2, "ramp in", "ramp")
    for n, w in L["wormholes"].items():
        circ(w, L["wormhole_r"], outline=C["worm"], width=2)
        label(w[0] + 12, w[1] - 5, "wormhole " + n, "worm")
    for s in L["spinners"]:
        d.line([p(s[0] - 7, s[1]), p(s[0] + 7, s[1])], fill=C["spin"], width=3)
    for t in L["slings"]:
        d.polygon([p(*q) for q in t], outline=C["sling"])
    ft = L.get("orbit_feet")
    if ft:                                       # the bend at each orbit's foot: outer wire, inner guide
        for side, x0, o in ((1, pf[0], L["orbits"][0]), (-1, pf[2], L["orbits"][1])):
            arc = []
            for k in range(17):
                a_ = math.radians(ft["sweep"]) * k / 16
                arc.append(p(x0 + side * ft["r"] * (1 - math.cos(a_)), ft["top"] + ft["r"] * math.sin(a_) / ASPECT))
            d.line(arc, fill=C["lane"], width=2)
            gx = o[2] + 2 if side == 1 else o[0] - 2
            ri = ft["r"] - abs(gx - x0)
            arc = []
            for k in range(11):
                a_ = math.radians(L.get("orbit_inner", 0.0)) * k / 10
                arc.append(p(gx + side * ri * (1 - math.cos(a_)), ft["top"] + ri * math.sin(a_) / ASPECT))
            d.line(arc, fill=C["wall"], width=2)
        label(pf[0] + 40, ft["top"] + 30, "bend", "lane")
    if L.get("gate_arc"):                        # the plunger gate: the mirror of the left arch
        cx_ = (pf[0] + pf[2]) / 2.0
        arc = [p(cx_ + (pf[2] - cx_) * math.sin(math.radians(56 + 34 * k / 12.0)),
                 pf[1] + 43 - 43 * math.cos(math.radians(56 + 34 * k / 12.0))) for k in range(13)]
        d.line(arc + [p(pf[2], L["plunger"][1])], fill=C["disp"], width=2)
        label(pf[2] - 52, pf[1] + 50, "gate", "disp")
    for a_, b_ in L["flippers"] + [L["upper_flipper"]]:
        d.line([p(*a_), p(*b_)], fill=C["flip"], width=8)
    d.line([p(*q) for q in L["feed_wall"]], fill=C["wall"], width=2)
    label(L["upper_flipper"][1][0] - 46, L["upper_flipper"][1][1] + 6, "third flipper", "flip")
    label(L["feed_wall"][0][0] + 3, L["feed_wall"][0][1] + 30, "feed", "dim")
    for n, r_ in L["displays"].items():
        box(r_, fill=(40, 22, 0), outline=C["disp"], width=2)
        label(r_[0] + 6, r_[1] + 6, n, "disp", fb)
        label(r_[0] + 6, r_[1] + 22, "%d x %d: %d x %d dots, x0 = %d" %
              ((r_[2] - r_[0], r_[3] - r_[1]) + tuple(L["display_dots"]) + (r_[0],)), "disp")

    for i, (n, c) in enumerate(L["framings"]):
        x = 26 + i * 36
        y0, y1 = pad_t + c * SY, pad_t + (c + VIEW) * SY
        d.line([(x, y0), (x, y1)], fill=C["frame"], width=3)
        for y in (y0, y1):
            d.line([(x - 6, y), (x + 6, y)], fill=C["frame"], width=3)
        d.text((x - 14, (y0 + y1) / 2 - 8), n, fill=C["frame"], font=f)
    d.text((6, 3), "camera framings", fill=C["frame"], font=f)
    kx = pad_l + W * SX + 14
    for y in range(0, H + 1, 100):
        d.line([(pad_l + W * SX, pad_t + y * SY), (kx - 4, pad_t + y * SY)], fill=C["dim"])
        d.text((kx, pad_t + y * SY - 7), "y=%d" % y, fill=C["dim"], font=f)
    key = ["EVENT HORIZON", "first-draft layout: " + L["name"], "",
           "world: 320 x 600", "view:  320 x 200", "a pixel is 1.2 tall,", "drawn to true shape", "",
           "Positions are for", "argument, and are", "tuned in the", "browser build."]
    for i, s in enumerate(key):
        d.text((kx + 60, 60 + i * 18), s, fill=C["text"], font=fb if i == 0 else f)
    img.save(out, optimize=True)
    print("wrote", out, img.size)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for name, L in LAYOUTS.items():
        draw(L, os.path.join(here, "eh-layout-%s.png" % name))
