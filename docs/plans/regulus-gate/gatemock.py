#!/usr/bin/env python3
"""gatemock.py - the mock-ups and the cost model of docs/plans/REGULUS-GATE-PLAN.md.

HOST ONLY, and not game code: nothing in `make` runs it. It draws the proposed FLAT
lanegates through the reference renderer's own Frame (tools/rrrender.py: each adapter's
real inks and dithers), pastes each view into a real cockpit screenshot (cockpit-*.png
beside this file, MartyPC, 2026-12-16) and writes the plan's sheets here. Needs Pillow.

    python3 docs/plans/regulus-gate/gatemock.py        # flat-*.png, approach-*.png,
                                                       #   anyangle.png, onaxis-check.png
    python3 docs/plans/regulus-gate/gatemock.py cost   # the PREDICTED cost table (plan 4.1)
    GATERUNS=dir python3 .../gatemock.py now           # now.png, from gatebench.py's runs

A range is in hu (2,000 to the km, as the HUD reads it). The cockpit's own readouts are
the base screenshot's and do not follow the mock-up.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
import rrgal as G                                   # noqa: E402
import rrrender as R                                # noqa: E402
import rrtables as T                                # noqa: E402
from PIL import Image, ImageDraw, ImageFont         # noqa: E402

RED, WHITE, CYAN = T.ink(T.MAT["red"], 7), T.ink(T.MAT["hull"], 7), T.ink(T.MAT["beam"], 4)
GREY = T.ink(T.MAT["dark"], 4)
HU = 300.0 / 17                     # hu a lattice unit (rrrender.PERSP_K / 64)
RIM, AP, FX, FI = 14 * HU, 9 * HU, 4 * HU, 2 * HU   # lanegate.rrm: rim, aperture, the front's x
LIGHT = (0, 0, -16384)
km = lambda z: "%.2f km" % (z / 2000.0)             # noqa: E731


# ---------------------------------------------------------------- drawing
def rect(fr, x0, y0, x1, y1, ink):
    for r in range(max(0, int(y0)), min(fr.h, int(y1))):
        fr.span(r, int(x0), int(x1), ink)


def sq(g, half, depth):
    """A square of half-size `half` hu, `depth` hu ahead on the axis -> (x0, y0, x1, y1)."""
    depth = max(depth, 8)
    hx, hy = half * g["fx16"] / 16.0 / depth, half * g["fy16"] / 16.0 / depth
    cx, cy = g["w"] // 2, g["h"] // 2
    return (round(cx - hx), round(cy - hy), round(cx + hx), round(cy + hy))


def stars(fr, seed=7, n=26):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, s = rnd.randrange(fr.w), rnd.randrange(fr.h), rnd.choice((2, 4, 5, 7))
        if fr.pixel(x, y) == 0:
            fr.dot(x, y, T.ink(T.MAT["dust"], s))


def sight(fr):
    cx, cy = fr.w // 2, fr.h // 2
    k = 2 if fr.fmt == "1bpp" else 1
    R.line(fr, cx - 5 * k, cy, cx - 2 * k, cy, WHITE)
    R.line(fr, cx + 2 * k, cy, cx + 5 * k, cy, WHITE)
    R.line(fr, cx, cy - 4 * k, cx, cy - 2 * k, WHITE)
    R.line(fr, cx, cy + 2 * k, cx, cy + 4 * k, WHITE)


def ringfill(fr, o, i, ink_lr, ink_tb=None):
    """The band between rectangles o (outer) and i (inner): four rectangles."""
    ink_tb = ink_lr if ink_tb is None else ink_tb
    rect(fr, o[0], o[1], i[0], o[3], ink_lr)
    rect(fr, i[2], o[1], o[2], o[3], ink_lr)
    rect(fr, i[0], o[1], i[2], i[1], ink_tb)
    rect(fr, i[0], i[3], i[2], o[3], ink_tb)


def outline(fr, s, ink):
    x0, y0, x1, y1 = s
    R.line(fr, x0, y0, x1, y0, ink)
    R.line(fr, x0, y1, x1, y1, ink)
    R.line(fr, x0, y0, x0, y1, ink)
    R.line(fr, x1, y0, x1, y1, ink)


# ------------------------------------------------- the gate, four ways
def c_now(fr, z, ang=(64, 0, 0), c=None):
    """TODAY: the mesh in true perspective (rrrender is the guest's word-for-word rule)."""
    sc = {"objects": [{"model": "lanegate", "persp": True, "centre": list(c or (0, 0, z)),
                       "basis": [list(b) for b in R.euler_basis(*ang)],
                       "range": max(1, int(z))}], "light": LIGHT}
    fr.buf[:] = R.render(sc, fr.g).buf


def c_squared(fr, z):
    """A: what true perspective gives on the axis, as rectangles: pylons, bars, the field."""
    g = fr.g
    O, F, B = sq(g, RIM, z - FX), sq(g, AP, z - FI), sq(g, AP, z + FI)
    ringfill(fr, O, F, RED, WHITE)
    ringfill(fr, F, B, CYAN)


def c_open(fr, z):
    """B: an open frame - four corner blocks, thin rails, the field's band."""
    g = fr.g
    O, F, B = sq(g, RIM, z - FX), sq(g, AP, z - FI), sq(g, AP, z + FI)
    t, u = max(1, (F[0] - O[0]) // 4), max(1, (F[1] - O[1]) // 4)
    rect(fr, O[0], O[1], O[0] + t, O[3], RED)
    rect(fr, O[2] - t, O[1], O[2], O[3], RED)
    rect(fr, O[0], O[1], O[2], O[1] + u, WHITE)
    rect(fr, O[0], O[3] - u, O[2], O[3], WHITE)
    for x0, x1 in ((O[0], F[0]), (F[2], O[2])):
        for y0, y1 in ((O[1], F[1]), (F[3], O[3])):
            rect(fr, x0, y0, x1, y1, RED)
    ringfill(fr, F, B, CYAN)


def c_emit(fr, z):
    """C: emitters and beams - four lamps at the aperture's corners, the field as light."""
    g = fr.g
    F, B = sq(g, AP, z - FI), sq(g, AP, z + FI)
    e, ev = max(2, (F[2] - F[0]) // 12), max(2, (F[3] - F[1]) // 12)
    w = 1 if (F[2] - F[0]) < 90 else 2
    for s in (F, B):
        rect(fr, s[0], s[1], s[2], s[1] + w, CYAN)
        rect(fr, s[0], s[3] - w, s[2], s[3], CYAN)
        rect(fr, s[0], s[1], s[0] + w, s[3], CYAN)
        rect(fr, s[2] - w, s[1], s[2], s[3], CYAN)
    for x, y in ((F[0], F[1]), (F[2], F[1]), (F[0], F[3]), (F[2], F[3])):
        rect(fr, x - e, y - ev, x + e, y + ev, RED)
        rect(fr, x - e // 2, y - ev // 2, x + max(1, e // 2), y + max(1, ev // 2), WHITE)


def c_slab(fr, c, ang):
    """THE FLAT GATE AT ANY ANGLE (option 3): four rectangles - the rim's front and back,
    the aperture's front and back - each at its own depth along the gate's axis and
    squeezed by the view's angle to it. No keystone and no roll: every edge stays level
    or upright. On the axis it is c_squared exactly."""
    g = fr.g
    B = [[v / 16384.0 for v in b] for b in R.euler_basis(*ang)]
    ax = B[0] if B[0][2] < 0 else [-v for v in B[0]]            # toward the eye
    wx, wy = max(abs(B[2][0]), abs(B[1][0])), max(abs(B[1][1]), abs(B[2][1]))

    def slab(half, x):
        p = [c[i] + ax[i] * x for i in range(3)]
        z = max(p[2], 8.0)
        cx = g["w"] / 2 + p[0] * g["fx16"] / 16 / z
        cy = g["h"] / 2 + p[1] * g["fy16"] / 16 / z
        hx, hy = half * wx * g["fx16"] / 16 / z, half * wy * g["fy16"] / 16 / z
        return [round(cx - hx), round(cy - hy), round(cx + hx), round(cy + hy)]
    Of, Ob, F, Bk = slab(RIM, FX), slab(RIM, -FX), slab(AP, FI), slab(AP, -FI)
    U = [min(Of[0], Ob[0]), min(Of[1], Ob[1]), max(Of[2], Ob[2]), max(Of[3], Ob[3])]
    H = [max(F[0], Bk[0]), max(F[1], Bk[1]), min(F[2], Bk[2]), min(F[3], Bk[3])]

    def ins(r, x, y):
        return r[0] <= x < r[2] and r[1] <= y < r[3]
    for y in range(max(0, U[1]), min(fr.h, U[3])):
        run = None
        xe = min(fr.w, U[2])
        for x in range(max(0, U[0]), xe + 1):
            if x >= xe:
                ink = None
            elif ins(F, x, y):
                ink = None if ins(H, x, y) else CYAN            # the field's walls; the way through
            elif ins(Of, x, y):
                ink = RED if (x < F[0] or x >= F[2]) else WHITE  # the front: pylons, bars
            else:
                ink = GREY                                       # the rim's thickness
            if run and run[1] != ink:
                if run[1] is not None:
                    fr.span(y, run[0], x, run[1])
                run = None
            if run is None:
                run = (x, ink)


def lights_on_axis(fr, z, n=5, first=260.0, step=1.55):
    """The approach lights seen from the line: squares strung along the axis, nearer than
    the gate."""
    d, out = first, []
    for k in range(n):
        if z - d > 30:
            out.append((z - d, sq(fr.g, 46, z - d), k))
        d *= step
    for _, s, k in sorted(out, key=lambda t: -t[0]):
        outline(fr, s, G.LANE_INK if k & 1 else CYAN)


# ------------------------------------------------------------ the views
def view(ad, fn, z, lights=False, seed=7):
    fr = R.Frame(T.ADAPTERS[ad])
    fn(fr, z)
    if lights:
        lights_on_axis(fr, z)
    stars(fr, seed)
    sight(fr)
    return fr


def mesh(ad, c, ang, lights=0, seed=5):
    """Today's mesh off its axis, and (lights) the approach lights along its axis."""
    g = T.ADAPTERS[ad]
    fr = R.Frame(g)
    c_now(fr, c[2], ang, c)
    B = R.euler_basis(*ang)
    ax = [v / 16384.0 for v in B[0]]
    if ax[2] > 0:
        ax = [-v for v in ax]
    d, pts = 330.0, []
    for k in range(lights):
        p = [c[i] + ax[i] * d for i in range(3)]
        if p[2] > 60:
            pts.append((p, k))
        d *= 1.5
    for p, k in sorted(pts, key=lambda t: -t[0][2]):
        x = g["w"] / 2 + p[0] * g["fx16"] / 16 / p[2]
        y = g["h"] / 2 + p[1] * g["fy16"] / 16 / p[2]
        hx = max(1, round(46 * g["fx16"] / 16 / p[2]))
        hy = max(1, round(46 * g["fy16"] / 16 / p[2]))
        outline(fr, (round(x - hx), round(y - hy), round(x + hx), round(y + hy)),
                G.LANE_INK if k & 1 else CYAN)
    stars(fr, seed)
    sight(fr)
    return fr


def slabview(ad, c, ang, seed=5):
    fr = R.Frame(T.ADAPTERS[ad])
    c_slab(fr, c, ang)
    stars(fr, seed)
    sight(fr)
    return fr


def lane(ad, jt, jn=218):
    """The lane as NAV draws it today (rrgal.lane_packet, R3D's markers)."""
    g = T.ADAPTERS[ad]
    fr = R.Frame(g)
    for mk in G.lane_packet(jt, jn, g):
        R.draw_marker(fr, mk, g)
    stars(fr, 3, 10)
    return fr


# --------------------------------------------------- cockpit and sheets
COCK = {"planar16": ("cockpit-vga.png", (64, 16), (2, 2), (640, 400)),
        "cga": ("cockpit-cga.png", (64, 8), (2, 1), (640, 400)),
        "herc": ("cockpit-herc.png", (136, 8), (1, 1), (640, 400))}


def cockpit(ad, fr):
    path, org, sc, out = COCK[ad]
    base = Image.open(os.path.join(HERE, path)).convert("RGB")
    im = Image.new("RGB", (fr.w, fr.h))
    px = im.load()
    for y in range(fr.h):
        for x in range(fr.w):
            px[x, y] = tuple(fr.rgb(x, y))
    base.paste(im.resize((fr.w * sc[0], fr.h * sc[1]), Image.NEAREST), org)
    return base.resize(out, Image.NEAREST)


def font(n):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", n)
    except OSError:
        return ImageFont.load_default()


def sheet(name, cells, cols, title, cellsize=(640, 400), pad=6, cap=22):
    cw, ch = cellsize
    rows = (len(cells) + cols - 1) // cols
    S = Image.new("RGB", (cols * (cw + pad) + pad, 30 + rows * (ch + cap + pad) + pad),
                  (24, 24, 28))
    d = ImageDraw.Draw(S)
    d.text((pad, 6), title, fill=(255, 255, 255), font=font(17))
    for i, (im, c) in enumerate(cells):
        x, y = pad + (i % cols) * (cw + pad), 30 + pad + (i // cols) * (ch + cap + pad)
        S.paste(im if im.size == (cw, ch) else im.resize((cw, ch), Image.NEAREST), (x, y))
        d.text((x + 2, y + ch + 3), c, fill=(230, 230, 120), font=font(14))
    S.save(os.path.join(HERE, name), optimize=True)
    print("wrote", name)


def sheets():
    V = "planar16"
    sheet("onaxis-check.png",
          [(cockpit(V, view(V, c_now, 520)), "today's mesh, on its axis, level, 0.26 km"),
           (cockpit(V, view(V, c_squared, 520)), "three rectangles from the range alone")],
          2, "ON ITS AXIS THE GATE IS RECTANGLES (only the mitred corners differ)")
    for key, name, fn in (("a-squared", "A  SQUARED: today's gate, drawn as rectangles", c_squared),
                          ("b-open", "B  OPEN FRAME: corner blocks, thin rails, the field", c_open),
                          ("c-emitters", "C  EMITTERS AND BEAMS: four lamps, the field as light", c_emit)):
        cells = [(cockpit(V, view(V, fn, z)), "VGA/EGA  " + km(z)) for z in (1500, 1000, 620, 420, 300)]
        cells.append((cockpit(V, view(V, c_now, 620)), "for comparison: today's mesh, 0.31 km"))
        cells += [(cockpit("cga", view("cga", fn, z)), "CGA  " + km(z)) for z in (1000, 420)]
        cells.append((cockpit("herc", view("herc", fn, 1000)), "Hercules  " + km(1000)))
        sheet("flat-%s.png" % key, cells, 3, name)
    for ad, tag in ((V, "vga"), ("cga", "cga")):
        sheet("approach-%s.png" % tag, [
            (cockpit(ad, mesh(ad, (-420, 110, 2500), (84, -3, 0), 6, 11)), "1  off the axis, 1.3 km: the gate small, its lights"),
            (cockpit(ad, mesh(ad, (-150, 40, 1700), (71, -1, 0), 6, 11)), "2  into a light: LANE LOCK, turning onto the line"),
            (cockpit(ad, view(ad, c_squared, 1100, True)), "3  on the line, level, 0.55 km: the flat gate"),
            (cockpit(ad, view(ad, c_squared, 520)), "4  0.26 km (today: 5 fps here)"),
            (cockpit(ad, view(ad, c_squared, 300)), "5  0.15 km: the field goes by"),
            (cockpit(ad, lane(ad, 100)), "6  the lane, as built today: its squares"),
        ], 3, "THE APPROACH (%s): lights, lock, the flat gate, the lane" % tag.upper())
    cells = []
    for c, ang, nm in (((0, 0, 900), (64, 0, 0), "face on"), ((-40, 10, 900), (78, 0, 0), "20 deg off"),
                       ((-60, 10, 900), (92, 0, 0), "40 deg off"), ((-60, 10, 800), (107, 0, 0), "60 deg off"),
                       ((30, 20, 700), (82, -9, 0), "25 deg off, 13 up"),
                       ((30, 20, 700), (82, 0, 28), "25 deg off, ROLLED 40")):
        cells.append((cockpit(V, mesh(V, c, ang)), "today (mesh): " + nm))
        cells.append((cockpit(V, slabview(V, c, ang)), "flat slabs: " + nm))
    sheet("anyangle.png", cells, 4, "THE FLAT GATE OFF ITS AXIS: today's mesh beside four level rectangles",
          cellsize=(480, 300))


def now():
    """now.png: MartyPC's glass at six ranges of gatebench.py's passage, with its cycles."""
    runs = os.environ["GATERUNS"]
    plan = json.load(open(os.path.join(runs, "plan.json")))
    by = {m: {x["f"]: x for x in json.load(open(os.path.join(runs, "now-%s.json" % m)))} for m in "vch"}
    cells = []
    for f in (250, 258, 263, 269, 272, 275):
        w = [by[m][f]["work"] for m in "vch"]
        cells.append((Image.open(os.path.join(runs, "now-v-f%03d.png" % f)).convert("RGB"),
                      "%s  VGA %dk (%.1f fps)  CGA %dk (%.1f)  Herc %dk (%.1f)" % (
                          km(plan[f]), w[0] // 1000, 4772727 / w[0], w[1] // 1000, 4772727 / w[1],
                          w[2] // 1000, 4772727 / w[2])))
    sheet("now.png", cells, 3, "THE GATE TODAY: the mesh in true perspective - MartyPC, cycles a frame (fps at 4.77 MHz)")


# ------------------------------------------------------- the cost model
# PREDICTED, from unit costs MEASURED on this tree (2026-12-16, MartyPC): frame 262's
# trace on CGA - r3_fillbox 62,259 cycles for the view's 8,192 bytes, vid_rce 149,825
# for the same bytes to the card - and the stage table's whole-view erase on Hercules
# (159k / 11,648 bytes) and VGA (36k / 4,096 bytes). ROW is a guess at a rectangle
# row's set-up and end masks. BASE is the measured frame with the gate out of view.
ROW, CROW = 60, 30
FILL = {"cga": 6.7, "herc": 13.0, "planar16": 8.0}
COPY = {"cga": 17.8, "herc": 0, "planar16": 0}
BASE = {"cga": 200, "herc": 200, "planar16": 190}
PPB = {"cga": 4, "herc": 8, "planar16": 8}


def cost():
    def cover(ad, fn, z):
        fr = R.Frame(T.ADAPTERS[ad])
        fn(fr, z)
        p = PPB[ad]
        return [[any(fr.pixel(x, y) for x in range(b * p, b * p + p)) for b in range(fr.w // p)]
                for y in range(fr.h)], fr

    def count(mask):
        runs = n = 0
        for row in mask:
            prev = False
            for a in row:
                n += a
                runs += a and not prev
                prev = a
        return runs, n
    print("PREDICTED: the flat gate's cycles a frame, k - SIMPLE (erase the last frame's, draw, copy")
    print("both) / DELTA (only the bytes that changed) - then the whole frame, and its frames a second")
    for name, fn in (("A squared", c_squared), ("B open frame", c_open), ("C emitters", c_emit)):
        for ad in ("cga", "herc", "planar16"):
            out = []
            for z in (1000, 620, 420, 300):
                (m1, f1), (m0, f0) = cover(ad, fn, z), cover(ad, fn, z + 40)
                p = PPB[ad]
                dm = [[any(f1.pixel(x, y) != f0.pixel(x, y) for x in range(b * p, b * p + p))
                       for b in range(f1.w // p)] for y in range(f1.h)]
                um = [[a or b for a, b in zip(r1, r0)] for r1, r0 in zip(m1, m0)]
                (r1, b1), (r0, b0), (ru, bu), (rd, bd) = count(m1), count(m0), count(um), count(dm)
                cp = COPY[ad] > 0
                simple = (r1 + r0) * ROW + (b1 + b0) * FILL[ad] + ru * CROW * cp + bu * COPY[ad]
                delta = rd * (ROW + CROW * cp) + bd * (FILL[ad] + COPY[ad])
                out.append("%s %3.0f/%3.0f -> %3.0f/%3.0fk %4.1f/%4.1f" % (
                    km(z), simple / 1000, delta / 1000, BASE[ad] + simple / 1000,
                    BASE[ad] + delta / 1000, 4772.727 / (BASE[ad] + simple / 1000),
                    4772.727 / (BASE[ad] + delta / 1000)))
            print("%-13s %-8s %s" % (name, ad, " | ".join(out)))


if __name__ == "__main__":
    {"cost": cost, "now": now}.get(sys.argv[1] if len(sys.argv) > 1 else "", sheets)()
