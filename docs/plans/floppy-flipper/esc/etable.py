#!/usr/bin/env python3
"""ESCAPEMENT's table compiler: elayout.py -> what esim.py, esim.js and (later) the 8088 read.

    python3 docs/plans/floppy-flipper/esc/etable.py       # writes escapement.table.json and .bin and
                                                          # escapement-collision.png, and prints the sizes

The form is the other two tables' (../sim/fftable.py, ../k640/ktable.py): one byte a 2 x 2 cell of world pixels
and lines (material << 6 | normal), made by fftable.compile_field from signed distance fields in true units;
regions, a byte a 4 x 4 cell; props as integers. One level. 640 lines are 320 rows of cells: 51,200 bytes, and
12,800 of regions. What differs:

    patches   the latch over the left drop (kind "gate") and the three mice (kind "drop", ONE blob at three places,
              11 rows apart). A patch holds only cells the map leaves free: the map is asked first.
    bodies    the two wheels, the cuckoo and the pendulum's bob are discs tested in their own region, as 640K's
              bug is; they are not in the map.
    rails     every piece's segments end to end in one list (see rail_segments).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sim"))
import fftable as FT  # noqa: E402
import elayout  # noqa: E402

ASPECT, W, H, BALL_R = elayout.ASPECT, elayout.W, elayout.H, elayout.BALL_R
f8, u14, ang = FT.f8, FT.u14, FT.ang

X, Y = np.meshgrid(np.arange(W) + 0.5, (np.arange(H) + 0.5) * ASPECT)       # pixel centres, true units

# REGION IDS, in the order the step tests them. Up to LAST_WALL an id is only read inside the map's own bounce
# (which thing was hit). LAST_EDGE and below that: asked on the step the ball comes onto it, and never again until
# it has left. From BODY up: a round body to test, every step. So ONE compare settles a step whose region is as
# it was. SLING_L, BUMPER1.. and STANDUP1..4 are the names ffsim.Sim.move reads: her head, the cups, and the first
# and last of the things that are hit (SLING_R is an id no cell has).
REG = dict(NONE=0, SLING_L=1, BUMPER1=2, BUMPER2=3, BUMPER3=4,
           KEY0=5, KEY1=6, KEY2=7, KEY3=8, KEY4=9, KEY5=10, LEVER0=11, LEVER1=12, LEVER2=13, BOX=14, CLOCK=15, BOARD=16,
           LAST_WALL=16, SPIN=17, VANE=18, OUTLANE=19, RAMP=20, SIDING=21, ROUND=22, RUN=23, WELL=24, DRAIN=25, LAST_EDGE=25,
           BODY=26, WHEEL0=26, WHEEL1=27, BIRD=28, SWEEP=29, STANDUP1=5, STANDUP4=16, SLING_R=255)

# what lies past the end of a rail's segment (fwd), or before its start (bck)
SEG_NEXT, SEG_POINTS, SEG_HOME, SEG_UP, SEG_FOOT, SEG_JOIN = 0, 1, 2, 3, 4, 5
SEG_TRAP = 8                                              # + 0 the box's trapdoor, + 1 the claw's: at the join, if it is open
SEG_MAX = 110.0                                           # units: a place on a segment, and a step past it, is a signed word


def T(p):
    return float(p[0]), float(p[1]) * ASPECT


def sd_seg(a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1)
    return np.hypot(X - (a[0] + t * vx), Y - (a[1] + t * vy))


def pline(pts):
    p = [T(q) for q in pts]
    d = sd_seg(p[0], p[1])
    for a, b in zip(p[1:], p[2:]):
        d = np.minimum(d, sd_seg(a, b))
    return d


def poly(pts):
    d = pline(list(pts) + [pts[0]])
    p = [T(q) for q in pts]
    inside = np.zeros(X.shape, bool)
    for a, b in zip(p, p[1:] + p[:1]):
        if a[1] != b[1]:
            inside ^= ((a[1] > Y) != (b[1] > Y)) & (X < (b[0] - a[0]) * (Y - a[1]) / (b[1] - a[1]) + a[0])
    return np.where(inside, -d, d)


def circle(c, r):
    return np.hypot(X - c[0], Y - c[1] * ASPECT) - r


def compile_field(d, mat):
    """fftable's, for a table of our height (it reads its module's own H)."""
    h, FT.H = FT.H, H
    try:
        return FT.compile_field(d, mat, (2, 2))
    finally:
        FT.H = h


def bob_at(B, a):
    """The bob's centre when it hangs at the angle a: true units."""
    p, n = T(B["bob"]["pivot"]), B["bob"]["len"]
    return p[0] + n * math.sin(a), p[1] + n * math.cos(a)


def fields(B):
    """The solid field and its materials from a built layout."""
    shapes, faces = [], []
    for w in B["walls"]:
        if w.get("face"):
            faces.append((w, pline(w["pts"]) - w["r"]))
            continue
        d = poly(w["pts"]) if w["closed"] else pline(w["pts"])
        shapes.append((w["id"], w["mat"], (-d if w.get("outside") else d) - w["r"], w.get("region")))
    for i, c in enumerate(B["cups"]):
        shapes.append(("cup %d" % i, elayout.KICK, circle(c, B["cup_r"]), None))
    shapes.append(("clock", elayout.WALL, circle(B["clock"], B["clock_r"]), None))
    st = np.stack([s[2] for s in shapes])
    d0 = st.min(0)
    mat = np.array([s[1] for s in shapes], np.uint8)[st.argmin(0)]
    for w, d in faces:                                    # a face is that part of a solid that lies along its line
        mat = np.where(d <= d0 + 0.3, w["mat"], mat)
    under = (st.argmin(0) == len(shapes) - 1) & (Y > B["clock"][1] * ASPECT + 52)     # the clock is struck from below
    mat = np.where(under, elayout.TARGET, mat)
    return dict(d0=d0, mat0=mat, shapes=shapes, faces=faces, under=under)


def regions(B, F):
    rm = np.zeros((H, W), np.uint8)
    d0 = F["d0"]
    near = BALL_R + 3
    path = np.full(X.shape, 1e9)
    for k in range(-24, 25):
        x, y = bob_at(B, B["bob"]["amp"] * k / 24.0)
        path = np.minimum(path, np.hypot(X - x, Y - y) - B["bob"]["r"])
    rm[path < near + 1] = REG["SWEEP"]
    rm[circle(B["bird"], B["bird_r"]) < near] = REG["BIRD"]
    for i, w in enumerate(B["wheels"]):
        rm[circle(w["at"], w["r"]) < near] = REG["WHEEL%d" % i]
    for name, (x0, y0, x1, y1) in B["zones"].items():
        rm[(X >= x0) & (X < x1) & (Y >= y0 * ASPECT) & (Y < y1 * ASPECT)] = REG[name.upper()]
    # the things that are hit: inside the wall only, and a hair past it
    skin = (d0 < BALL_R + 1.5)
    for name, m, d, reg in F["shapes"]:
        if reg:
            rm[skin & (d <= d0 + 0.3)] = REG[reg]
        if name[:4] == "cup ":
            rm[skin & (d <= d0 + 0.3)] = REG["BUMPER%d" % (int(name[4:]) + 1)]
    for w, d in F["faces"]:
        rm[skin & (d <= d0 + 0.3)] = REG[w["face"]]
    rm[skin & F["under"]] = REG["CLOCK"]
    return rm


def rail_segments(B):
    """Every piece's segments, end to end: siding, up, left, right. A segment is cut where a trapdoor is and
    where it would be over SEG_MAX long, so a trapdoor is always at a join and a step crosses one join at most."""
    segs, first, last = [], {}, {}
    for name in ("siding", "up", "left", "right"):
        p = [T(q) for q in B["rails"][name]]
        traps = {}
        for k, t in enumerate(("box", "claw")):
            piece, q = B["traps"][t]
            if piece != name:
                continue
            q, best = T(q), (1e9, 0, 0)
            for i, (a, b) in enumerate(zip(p, p[1:])):
                n2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                f = min(1, max(0, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / n2))
                best = min(best, (math.hypot(a[0] + f * (b[0] - a[0]) - q[0], a[1] + f * (b[1] - a[1]) - q[1]), i, f))
            i, f = best[1:]
            at = (p[i][0] + f * (p[i + 1][0] - p[i][0]), p[i][1] + f * (p[i + 1][1] - p[i][1]))
            p.insert(i + 1, at)
            traps[at] = SEG_TRAP + k
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            n = int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / SEG_MAX))
            q += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n)] + [b]
        first[name] = len(segs)
        end = {"siding": SEG_POINTS, "up": SEG_POINTS, "left": SEG_HOME, "right": SEG_UP}[name]
        root = SEG_FOOT if name in ("siding", "up") else SEG_JOIN
        for i, (a, b) in enumerate(zip(q, q[1:])):
            ln = math.hypot(b[0] - a[0], b[1] - a[1])
            assert 9.0 < ln <= SEG_MAX, (name, i, ln)      # longer than the fastest step
            segs.append(dict(piece=name, x=f8(a[0]), y=f8(a[1]), ux=u14((b[0] - a[0]) / ln), uy=u14((b[1] - a[1]) / ln), len=f8(ln),
                             fwd=end if i == len(q) - 2 else traps.get(b, SEG_NEXT), bck=root if i == 0 else traps.get(a, SEG_NEXT)))
        last[name] = len(segs) - 1
    return segs, first, last


def bob_table(B):
    """Half a swing in 128 places: the bob's place from its pivot (8.8), and how far it goes in a whole turn of the
    phase over 256 (8.8). The other half is the same with x turned round. [dx, dy, qx, qy]"""
    out = []
    n, A = B["bob"]["len"], B["bob"]["amp"]
    for i in range(128):
        ph = 2 * math.pi * (i + 0.5) / 256
        a, da = A * math.sin(ph), A * math.cos(ph) * 2 * math.pi / 256
        out.append([f8(n * math.sin(a)), f8(n * math.cos(a)), f8(n * math.cos(a) * da), f8(-n * math.sin(a) * da)])
    return out


def compile_table(L=None):
    B = elayout.build(L)
    F = fields(B)
    m0 = compile_field(F["d0"], F["mat0"])
    m0[0, :] = np.where(m0[0, :] == 0, (1 << 6) | 16, m0[0, :])
    blobs = {"map0": m0.tobytes()}
    rm = regions(B, F)
    blobs["regions"] = rm[2::4, 2::4].copy().tobytes()
    patches = []

    def patch(name, kind, d, mat, blob, x_from=0):
        full = np.where(m0 == 0, compile_field(d, mat), 0).astype(np.uint8)
        full[:, :x_from] = 0
        ys, xs = np.nonzero(full)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        b = full[y0:y1, x0:x1].tobytes()
        assert blobs.setdefault(blob, b) == b, name
        patches.append(dict(name=name, kind=kind, cx0=x0, cy0=y0, cw=x1 - x0, ch=y1 - y0, blob=blob))

    patch("latch", "gate", pline(B["latch"]) - 2.0, elayout.WALL, "patch:latch")
    bx = int(B["board"][0][0] + 2 + BALL_R) // 2          # a mouse is what stands out of the board to the right
    for i, p in enumerate(B["mice"]):
        patch("mouse %d" % i, "drop", pline(p) - B["mouse_r"], elayout.TARGET, "patch:mouse", bx)

    flippers = []
    for name in ("left", "right", "top", "claw"):
        (ax, ay), (bx, by) = [T(p) for p in B["flippers"][name]]
        ln = math.hypot(bx - ax, by - ay)
        k = min(1.0, ln / 42.0) ** 0.5
        rb, rt = 6.6 * k, 3.4 * k
        left = bx > ax
        flippers.append(dict(name=name, key="L" if left else "R", px=f8(ax), py=f8(ay), len=f8(ln),
                             rest=ang(math.atan2(by - ay, bx - ax)) & 1023, dir=-1 if left else 1,
                             rb=f8(rb + BALL_R), rt=f8(rt + BALL_R), taper=int(round((rb - rt) / ln * 65536)),
                             tsin=u14((rb - rt) / ln), tcos=u14(math.sqrt(1 - ((rb - rt) / ln) ** 2)),
                             art_rb=rb, art_rt=rt, swing=B["swing"][name]))

    def pt(p):
        return [f8(p[0]), f8(p[1] * ASPECT)]

    segs, first, last = rail_segments(B)
    table = dict(
        name="ESCAPEMENT", abi=1, world=[W, H], cell=[2, 2], cols=W // 2, rows=H // 2, reg_cell=4,
        reg_cols=W // 4, reg_rows=H // 4, ball_r=f8(BALL_R), normals=FT.normals(), regions=REG,
        patches=patches, flippers=flippers, wait=pt(B["wait"]), drawer=pt(B["drawer"]), up_out=pt(B["up_out"]), catch=pt(B["catch"]),
        launch=[pt(p) for p in B["launch"]], under=[pt(p) for p in B["under"]],
        cups=[pt(c) for c in B["cups"]],
        wheels=[dict(x=pt(w["at"])[0], y=pt(w["at"])[1], r=f8(w["r"] + BALL_R), spin=w["spin"]) for w in B["wheels"]],
        bird=dict(x=pt(B["bird"])[0], y=pt(B["bird"])[1], r=f8(B["bird_r"] + BALL_R)),
        bob=dict(x=pt(B["bob"]["pivot"])[0], y=pt(B["bob"]["pivot"])[1], r=f8(B["bob"]["r"] + BALL_R), path=bob_table(B)),
        mice=[int(round((p[0][1] + p[1][1]) / 2)) for p in B["mice"]],       # the line of each mouse's middle
        segs=segs, piece_first=first, piece_last=last,
        displays=[list(d) for d in B["displays"]],
    )
    return table, blobs, B, F, rm


def in_memory(L=None):
    table, blobs = compile_table(L)[:2]
    t, raw = FT.pack(table, blobs)
    t = json.loads(json.dumps(t))
    t["data"] = {k: raw[o:o + n] for k, (o, n) in t["blobs"].items()}
    return t


def load():
    return FT.load(os.path.join(HERE, "escapement.table.json"))


def save(table, blobs, stem):
    t, raw = FT.pack(table, blobs)
    with open(stem + ".json", "w") as f:
        json.dump(t, f, indent=1, sort_keys=True)
        f.write("\n")
    with open(stem + ".bin", "wb") as f:
        f.write(raw)
    return t, raw


def picture(table, blobs, B, rm, path):
    """The map at the tube's shape: where the ball's CENTRE may not be, over the walls themselves."""
    from PIL import Image, ImageDraw
    m = np.frombuffer(blobs["map0"], np.uint8).reshape(H // 2, W // 2).copy()
    for p in table["patches"]:
        b = np.frombuffer(blobs[p["blob"]], np.uint8).reshape(p["ch"], p["cw"])
        a = m[p["cy0"]:p["cy0"] + p["ch"], p["cx0"]:p["cx0"] + p["cw"]]
        a[...] = np.where((a == 0) & (b != 0), 0xFF, a)
    col = np.zeros((H // 2, W // 2, 3), np.uint8) + np.array([12, 16, 20], np.uint8)
    pal = np.array([[34 + (i * 37) % 90, 50 + (i * 71) % 90, 50 + (i * 113) % 90] for i in range(64)], np.uint8)
    r = rm[1::2, 1::2]
    col[r > 0] = pal[r[r > 0]]
    for v, c in ((1, (110, 114, 130)), (2, (60, 130, 90)), (3, (170, 90, 50))):
        col[(m >> 6 == v) & (m != 0xFF)] = c
    col[m == 0xFF] = (120, 60, 130)
    sx, sy = 3, 3.6
    img = Image.fromarray(col).resize((int(W * sx), int(H * sy)), 0)
    d = ImageDraw.Draw(img)
    for w in B["walls"]:
        pts = [(x * sx, y * sy) for x, y in w["pts"]]
        d.line(pts + (pts[:1] if w["closed"] else []), fill=(255, 255, 255), width=max(1, int(w["r"] * 2 * sx)))
    for f in B["flippers"].values():
        d.line([(x * sx, y * sy) for x, y in f], fill=(255, 210, 60), width=20)

    def disc(c, r, fill):
        d.ellipse([(c[0] - r) * sx, (c[1] - r / 1.2) * sy, (c[0] + r) * sx, (c[1] + r / 1.2) * sy], outline=fill, width=3)

    for c in B["cups"]:
        disc(c, B["cup_r"], (255, 140, 60))
    disc(B["clock"], B["clock_r"], (90, 220, 220))
    disc(B["bird"], B["bird_r"], (240, 90, 90))
    for w in B["wheels"]:
        disc(w["at"], w["r"], (255, 200, 80))
    for a in (-1, 0, 1):
        x, y = bob_at(B, a * B["bob"]["amp"])
        disc((x, y / ASPECT), B["bob"]["r"], (240, 220, 120))
    for s in table["segs"]:
        a = (s["x"] / 256, s["y"] / 307.2)
        b = (a[0] + s["ux"] * s["len"] / 16384 / 256, a[1] + s["uy"] * s["len"] / 16384 / 307.2)
        d.line([(a[0] * sx, a[1] * sy), (b[0] * sx, b[1] * sy)], fill=(120, 200, 255), width=2)
        disc(b, 1.5 + 2 * (s["fwd"] >= SEG_TRAP), (120, 200, 255))
    for x0, y0, x1, y1 in B["displays"]:
        d.rectangle([x0 * sx, y0 * sy, x1 * sx, y1 * sy], outline=(255, 200, 80), width=2)
    img.resize((640, 1536)).quantize(64).save(path, optimize=True)


def main():
    table, blobs, B, F, rm = compile_table()
    faults = elayout.space_check(B)
    t, raw = save(table, blobs, os.path.join(HERE, "escapement.table"))
    picture(table, blobs, B, rm, os.path.join(HERE, "escapement-collision.png"))
    print("escapement.table.bin %d bytes:" % len(raw))
    for k, (o, n) in t["blobs"].items():
        print("  %-12s %6d" % (k, n))
    m = np.frombuffer(blobs["map0"], np.uint8)
    print("the map: %d of %d cells solid; wall %d, target %d, kicker %d" % (
        (m != 0).sum(), m.size, (m >> 6 == 1).sum(), (m >> 6 == 2).sum(), (m >> 6 == 3).sum()))
    print("the rail: %d segments; the pendulum: %d places" % (len(table["segs"]), len(table["bob"]["path"])))
    print("rules of space:", "; ".join(faults) or "kept")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
