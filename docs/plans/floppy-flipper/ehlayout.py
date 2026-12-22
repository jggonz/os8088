#!/usr/bin/env python3
"""Draw Event Horizon's first-draft layout: docs/plans/floppy-flipper/eh-layout.png.

A PLANNING diagram, not an asset. It draws the positions written in
docs/plans/FLOPPY-FLIPPER-EVENT-HORIZON.md so they can be argued over before
any art or code exists. World units are VGA pixels: 320 wide, 600 tall, a
view of 200 lines. Run it from anywhere; it needs Pillow and nothing else.

    python3 docs/plans/floppy-flipper/ehlayout.py
"""
import math
import os
from PIL import Image, ImageDraw, ImageFont

W, H, VIEW = 320, 600, 200          # the table and the view, in world pixels
S = 2                               # drawn at twice size
PAD_L, PAD_R, PAD_T = 150, 250, 20  # margins for the framings and the key

# name: (x, y) or shapes, all in world pixels -------------------------------
DISPLAYS = {"D1 scanner (backboard)": (32, 0, 288, 64),
            "D2 helm (apron)": (32, 536, 288, 600)}
FRAMINGS = [("TOP", 0), ("HOLE", 200), ("BASE", 400)]
HOLE = (150, 290)
BUMPERS = [(112, 150), (178, 142), (146, 182)]
TOP_LANES = [112, 150, 188]
DROPS = [(34, 250 + 12 * i) for i in range(7)]          # H O R I Z O N
STANDUPS = [(264, 262), (268, 288), (70, 410), (90, 400)]
RAMP = [(232, 392), (262, 330), (256, 240), (204, 206), (112, 206),
        (60, 246), (36, 330), (24, 420), (24, 452)]
WORM_A, WORM_B = (38, 196), (250, 430)
SPINNERS = [(16, 400), (284, 400)]
SLINGS = [[(40, 452), (40, 500), (86, 512)], [(260, 452), (260, 500), (214, 512)]]
FLIPPERS = [((100, 514), (135, 534)), ((200, 514), (165, 534))]
SLOW_ZONE = (60, 350, 240, 430)
PLUNGER = (298, 100, 316, 596)

BG, FLOOR, WALL = (10, 10, 22), (22, 24, 46), (150, 160, 190)
C = dict(disp=(255, 170, 40), hole=(0, 0, 0), disk=(200, 90, 30),
         well=(90, 60, 120), bump=(230, 70, 90), lane=(90, 200, 255),
         drop=(250, 230, 90), stand=(120, 230, 140), ramp=(170, 130, 255),
         worm=(60, 220, 200), spin=(255, 255, 255), sling=(255, 120, 60),
         flip=(240, 240, 240), slow=(70, 110, 160), frame=(120, 255, 120),
         moon=(200, 200, 210), text=(225, 225, 235), dim=(140, 140, 160))


def main():
    img = Image.new("RGB", (PAD_L + W * S + PAD_R, PAD_T * 2 + H * S), BG)
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.load_default(size=13)
        fb = ImageFont.load_default(size=15)
    except TypeError:                       # an older Pillow
        f = fb = ImageFont.load_default()

    def p(x, y):
        return (PAD_L + x * S, PAD_T + y * S)

    def box(r, **k):
        d.rectangle([p(r[0], r[1]), p(r[2], r[3])], **k)

    def circ(c, r, **k):
        d.ellipse([p(c[0] - r, c[1] - r), p(c[0] + r, c[1] + r)], **k)

    def label(x, y, s, col=None, font=None):
        d.text(p(x, y), s, fill=col or C["text"], font=font or f)

    # the floor, the walls, the plunger lane
    box((8, 64, 292, 536), fill=FLOOR, outline=WALL)
    d.arc([p(8, 64), p(292, 150)], 180, 360, fill=WALL, width=2)
    box(PLUNGER, outline=WALL)
    label(299, 300, "p\nl\nu\nn\ng\ne\nr", C["dim"])
    # orbit lanes
    for x0 in (8, 276):
        box((x0, 150, x0 + 16, 400), outline=C["lane"])
    label(27, 344, "orbit", C["lane"])
    label(246, 344, "orbit", C["lane"])

    # the slow zone (a mode's field)
    box(SLOW_ZONE, outline=C["slow"])
    label(SLOW_ZONE[0] + 4, SLOW_ZONE[3] - 12, "time-dilation zone (mode)", C["slow"])

    # the black hole: well, disk, capture
    circ(HOLE, 62, outline=C["well"])
    circ(HOLE, 40, fill=C["disk"])
    circ(HOLE, 22, fill=(120, 40, 10))
    circ(HOLE, 9, fill=C["hole"], outline=(255, 220, 160))
    label(HOLE[0] - 60, HOLE[1] + 44, "gravity well", C["well"])
    label(HOLE[0] - 44, HOLE[1] - 38, "accretion disk", (255, 210, 170))
    # the moon on its arc
    d.arc([p(HOLE[0] - 70, HOLE[1] - 70), p(HOLE[0] + 70, HOLE[1] + 70)],
          200, 340, fill=C["moon"], width=1)
    a = math.radians(250)
    circ((HOLE[0] + 70 * math.cos(a), HOLE[1] + 70 * math.sin(a)), 8, fill=C["moon"])
    label(92, 212, "moon", C["moon"])

    # top lanes and bumpers
    for i, x in enumerate(TOP_LANES):
        box((x - 9, 92, x + 9, 116), outline=C["lane"])
    label(204, 96, "top lanes", C["lane"])
    for b in BUMPERS:
        circ(b, 13, fill=C["bump"])
    label(196, 150, "star cluster\n(bumpers)", C["bump"])

    # drop targets, stand-ups
    for i, t in enumerate(DROPS):
        box((t[0] - 4, t[1], t[0] + 4, t[1] + 10), fill=C["drop"])
        d.text(p(t[0] + 8, t[1] - 1), "HORIZON"[i], fill=C["drop"], font=f)
    for t in STANDUPS:
        box((t[0] - 5, t[1] - 5, t[0] + 5, t[1] + 5), fill=C["stand"])
    label(226, 268, "targets", C["stand"])

    # the ramp (second layer) and the wormhole
    d.line([p(*q) for q in RAMP], fill=C["ramp"], width=3)
    label(236, 396, "ramp in", C["ramp"])
    label(40, 440, "rail to inlane", C["ramp"])
    for w, n in ((WORM_A, "wormhole A"), (WORM_B, "wormhole B")):
        circ(w, 9, outline=C["worm"], width=2)
        label(w[0] + 12, w[1] - 6, n, C["worm"])
    for s_ in SPINNERS:
        d.line([p(s_[0] - 7, s_[1]), p(s_[0] + 7, s_[1])], fill=C["spin"], width=3)
    label(30, 394, "spinner", C["spin"])

    # slingshots, flippers, drain
    for t in SLINGS:
        d.polygon([p(*q) for q in t], outline=C["sling"])
    for a_, b_ in FLIPPERS:
        d.line([p(*a_), p(*b_)], fill=C["flip"], width=8)
    label(136, 518, "drain", C["dim"])

    # the two displays
    for n, r in DISPLAYS.items():
        box(r, fill=(40, 22, 0), outline=C["disp"], width=2)
        label(r[0] + 8, r[1] + 24, n + "   256 x 64", C["disp"], fb)

    # the framings, down the left margin
    for i, (n, c) in enumerate(FRAMINGS):
        x = 30 + i * 36
        y0, y1 = PAD_T + c * S, PAD_T + (c + VIEW) * S
        d.line([(x, y0), (x, y1)], fill=C["frame"], width=3)
        d.line([(x - 6, y0), (x + 6, y0)], fill=C["frame"], width=3)
        d.line([(x - 6, y1), (x + 6, y1)], fill=C["frame"], width=3)
        d.text((x - 16, (y0 + y1) // 2 - 8), n, fill=C["frame"], font=fb)
    d.text((8, 4), "camera framings", fill=C["frame"], font=f)

    # the ruler and the key, down the right margin
    kx = PAD_L + W * S + 16
    for y in range(0, H + 1, 100):
        d.line([(PAD_L + W * S, PAD_T + y * S), (kx - 6, PAD_T + y * S)], fill=C["dim"])
        d.text((kx, PAD_T + y * S - 7), "y=%d" % y, fill=C["dim"], font=f)
    key = ["EVENT HORIZON", "first-draft layout", "",
           "world: 320 x 600", "view:  320 x 200", "drawn at 2x", "",
           "The two displays are", "472 lines apart, so", "no view shows both.", "",
           "No ball ever crosses", "a display: one is", "above the arch, one",
           "is the apron.", "",
           "Positions are for", "argument, and are", "tuned in the", "browser build."]
    for i, s_ in enumerate(key):
        d.text((kx + 60, 60 + i * 18), s_, fill=C["text"], font=fb if i == 0 else f)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eh-layout.png")
    img.save(out, optimize=True)
    print("wrote", out, img.size)


if __name__ == "__main__":
    main()
