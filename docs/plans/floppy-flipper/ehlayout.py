#!/usr/bin/env python3
"""Event Horizon's first-draft layout: the positions, and a diagram of them.

A PLANNING file, not an asset. It is the one place the draft positions in
docs/plans/FLOPPY-FLIPPER-EVENT-HORIZON.md are written down, so the diagram and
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
# glass: the panels are centred on the playfield (x 84-212), not the screen;
# bumper 3 is 4 lines higher, clear of the ramp's crossing. edge: the arch
# starts 6 lines under the backboard display and everything above the hole
# moved down to suit; the plunger lane's top is at 126.
GLASS = dict(
    name="glass",
    playfield=(8, 4, 292, 578),                  # the floor between the walls
    apron=(8, 578, 292, 600),
    plunger=(298, 60, 316, 596),
    displays={"G1 scanner": (84, 150, 212, 214), "G2 helm": (84, 448, 212, 512)},
    dot=2,                                       # a dot's width in pixels
    framings=[("TOP", 0), ("HOLE", 150), ("LOWER", 290), ("BASE", 400)],
    top_lanes=[(112, 39), (150, 39), (188, 39)],             # centres; 18 x 22
    bumpers=[(112, 84), (178, 78), (146, 108)], bumper_r=13,
    hole=(150, 300), hole_r=9, disk_r=40, well_r=62,
    moon_orbit_r=70, moon_arc=(200, 340), moon_r=8,
    drops=[(39, 262 + 11 * i) for i in range(7)], drop_word="HORIZON",
    standups=[(238, 266), (238, 290), (70, 404), (90, 394)],
    ramp=[(232, 410), (258, 352), (258, 240), (244, 172), (214, 134), (86, 134),
          (52, 170), (30, 250), (30, 430), (40, 464)],
    ramp_wire=5,                                 # ramp[5:] is the wire rail
    wormholes={"A": (46, 122), "B": (252, 438)}, wormhole_r=9,
    orbits=[(8, 130, 28, 410), (272, 130, 292, 410)],
    spinners=[(18, 410), (282, 410)],
    slow_zone=(60, 372, 240, 440),
    slings=[[(50, 470), (50, 514), (84, 526)], mirror([(50, 470), (50, 514), (84, 526)])],
    flippers=[((100, 548), (137, 566)), ((200, 548), (163, 566))],
    kickback=(17, 548),
)

EDGE = dict(
    name="edge",
    playfield=(8, 64, 292, 536),
    apron=(8, 536, 292, 600),
    plunger=(298, 126, 316, 596),
    displays={"D1 scanner (backboard)": (32, 0, 288, 64), "D2 helm (apron)": (32, 536, 288, 600)},
    dot=4,
    framings=[("TOP", 0), ("HOLE", 200), ("BASE", 400)],
    top_lanes=[(112, 108), (150, 108), (188, 108)],
    bumpers=[(112, 152), (178, 146), (146, 178)], bumper_r=13,
    hole=(150, 296), hole_r=9, disk_r=40, well_r=62,
    moon_orbit_r=70, moon_arc=(200, 340), moon_r=8,
    drops=[(39, 256 + 11 * i) for i in range(7)], drop_word="HORIZON",
    standups=[(238, 262), (238, 286), (70, 406), (90, 396)],
    ramp=[(232, 392), (258, 334), (258, 246), (204, 206), (112, 206),
          (58, 216), (30, 246), (30, 406), (40, 428)],
    ramp_wire=4,
    wormholes={"A": (46, 176), "B": (254, 410)}, wormhole_r=9,
    orbits=[(8, 150, 28, 396), (272, 150, 292, 396)],
    spinners=[(18, 396), (282, 396)],
    slow_zone=(60, 360, 240, 436),
    slings=[[(50, 432), (50, 476), (84, 488)], mirror([(50, 432), (50, 476), (84, 488)])],
    flippers=[((100, 510), (135, 528)), ((200, 510), (165, 528))],
    kickback=(17, 510),
)

LAYOUTS = {"glass": GLASS, "edge": EDGE}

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
    for a_, b_ in L["flippers"]:
        d.line([p(*a_), p(*b_)], fill=C["flip"], width=8)
    for n, r_ in L["displays"].items():
        box(r_, fill=(40, 22, 0), outline=C["disp"], width=2)
        label(r_[0] + 6, r_[1] + 6, n, "disp", fb)
        label(r_[0] + 6, r_[1] + 22, "%d x %d, dots of %d px" %
              (r_[2] - r_[0], r_[3] - r_[1], L["dot"]), "disp")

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
