#!/usr/bin/env python3
"""640K's table compiler: klayout.py -> what ksim.py, ksim.js and (later) the 8088 read.

    python3 docs/plans/floppy-flipper/k640/ktable.py      # writes k640.table.json and k640.table.bin
                                                          # and k640-collision.png, and prints the sizes

The form is eh.table's (../sim/fftable.py): one byte a 2 x 2 cell (material << 6 | normal), made by
fftable.compile_field from signed distance fields in true units; regions, a byte a 4 x 4 cell; props as
integers. One level (640K has no ramp). What differs:

    patches   the drive's door (kind "gate") and the 24 chips (kind "drop"). THE CHIPS SHARE ONE BLOB:
              their pitch is a whole number of cells both ways, so one chip's bytes serve all 24, and a
              cell of the bank is looked up by two small tables (bank.col, bank.row) and never by a walk.
    bodies    the speaker, the bug and the captive ball are discs tested in their own region, as Event
              Horizon's moon is; they are not in the map.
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
import klayout  # noqa: E402
from ehcollide import X, Y, capsule, circle, poly  # noqa: E402
from ehcollide import ehart  # noqa: E402

ASPECT, W, H, BALL_R = klayout.ASPECT, klayout.W, klayout.H, klayout.BALL_R
f8, u14, ang = FT.f8, FT.u14, FT.ang

# REGION IDS, in the order the model tests them: under LAST_EDGE an id only means something on the step the
# ball comes onto it; the rest are asked about every step; from FORCE up they also change the forces.
# SLING_L .. STANDUP4 are the names ffsim.Sim.move reads (STANDUP1 the drive's door, STANDUP2 the fan;
# SLING_R is an id no cell has).
REG = dict(NONE=0, SLING_L=1, STANDUP1=2, STANDUP2=3, STANDUP3=4, STANDUP4=5, INLANE=6, OUTLANE=7, SLIDE=8,
           ROOF=9, LAST_EDGE=9, SWITCH=10, DRIVE=11, DRAIN=12, BUS=13, PC=14, SPEAKER=15, BUG=16,
           FORCE=20, GATE1=20, GATE5=24, SLOT=25, WIND=26, BUMPER1=27, BUMPER2=28, BUMPER3=29, SLING_R=255)


def fields(B):
    """The solid field and its materials, and the regions, from a built layout."""
    shapes, flaps = [], []
    for w in B["walls"]:
        if w.get("oneway"):                               # baked apart: its upper side only (compile_table)
            flaps.append(ehart.sd_pline(X, Y, [ehart.T(p) for p in w["pts"]]) - w["r"])
            continue
        if w["closed"]:
            d = np.minimum(poly(w["pts"]), 1e9) - w["r"]
        elif len(w["pts"]) == 2:
            d = capsule(w["pts"][0], w["pts"][1], w["r"])
        else:
            d = ehart.sd_pline(X, Y, [ehart.T(p) for p in w["pts"]]) - w["r"]
        shapes.append((w["id"], w["mat"], d, w.get("face")))
    for i, c in enumerate(B["caps"]):
        shapes.append(("cap %d" % i, klayout.KICK, circle(c, B["cap_r"]), False))
    st = np.stack([s[2] for s in shapes])
    d0 = st.min(0)
    mat = np.array([s[1] for s in shapes], np.uint8)[st.argmin(0)]
    for n, m, d, face in shapes:                          # the sling's face kicks between its two posts
        if face:
            a, b = [ehart.T(p) for p in [w for w in B["walls"] if w["id"] == n][0]["pts"]]
            ln = math.hypot(b[0] - a[0], b[1] - a[1])
            u = ((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1])) / ln
            mat = np.where((d <= d0 + 0.3) & (u > 7) & (u < ln - 7), klayout.KICK,
                           np.where(d <= d0 + 0.3, klayout.RUBBER, mat))
    return dict(d0=d0, mat0=mat, flaps=flaps, shapes={s[0]: s[2] for s in shapes})


def regions(B, F):
    rm = np.zeros((H, W), np.uint8)

    def put(name, mask):
        rm[mask] = REG[name]

    def rect(x0, y0, x1, y1):
        return (X >= x0) & (X < x1) & (Y >= y0 * ASPECT) & (Y < y1 * ASPECT)

    near = BALL_R + 3
    put("WIND", rect(*B["wind"]))
    for i, c in enumerate(B["caps"]):
        put("BUMPER%d" % (i + 1), circle(c, B["cap_r"]) < near)
    y0, y1 = B["slot_y"]
    put("SLOT", rect(10, B["bus_line"], B["slot_x"][4] + 16, y1))
    for i, x in enumerate(B["slot_x"]):
        rm[rect(x - 16, B["gate"][0], x + 16, B["gate"][1])] = REG["GATE1"] + i
    put("BUS", rect(0, 0, W, B["bus_line"]))
    put("STANDUP2", F["shapes"]["fan"] < near)
    put("SLING_L", F["shapes"]["sling"] < near)
    hx, hy = B["flippers"]["upper"][0]
    (rx, ry), rk = B["roof"][0], [w for w in B["walls"] if w["id"] == "roof"][0]["pts"][-1]
    above = Y < (ry + (X - rx) * (rk[1] - ry) / (rk[0] - rx)) * ASPECT
    put("ROOF", rect(12, ry - 14, hx - 14, hy) & (F["shapes"]["roof"] < near) & above)
    s = B["shaft"]
    put("PC", rect(s["x"] - s["mouth"] - 2, s["roof"], s["x"] + s["mouth"] + 2, s["foot"] + 4))
    put("SPEAKER", circle(B["speaker"], B["speaker_r"]) < near)
    path = np.full(X.shape, 1e9)
    for p in B["bug"]:
        path = np.minimum(path, circle(p, B["bug_r"]))
    put("BUG", (path < near) & ~(rm == REG["SPEAKER"]))
    dr = B["drive"]
    (ax, ay), (bx, by) = dr["door"]
    put("STANDUP1", rect(ax - 1, ay - 2, ax + 14, by + 2))
    put("DRIVE", rect(*dr["box"]))
    sl, ln = B["sling"], B["lane"]
    iy = sl[1][1] - 10
    put("INLANE", rect(ln[0][0] + 2, iy, sl[0][0] - 8, iy + 10))
    put("OUTLANE", rect(8, ln[0][1] + 16, ln[0][0], ln[0][1] + 26))
    put("SWITCH", rect(*B["switch"]))
    put("SLIDE", rect(284, 470, W, 490))
    put("DRAIN", rect(0, 588, W, H))
    return rm


def compile_table(L=None):
    B = klayout.build(L)
    F = fields(B)
    cell = (2, 2)
    m0 = FT.compile_field(F["d0"], F["mat0"], cell)
    for d in F["flaps"]:                                  # a flap is the cells whose normal looks up: a rising ball
        full = FT.compile_field(d, klayout.WALL, cell)    # moves away from every one of them and goes through
        keep = (full != 0) & ((full & 63) > 32) & (m0 == 0)
        m0[keep] = full[keep]
    m0[0, :] = np.where(m0[0, :] == 0, (1 << 6) | 16, m0[0, :])
    blobs = {"map0": m0.tobytes()}
    rm = regions(B, F)
    blobs["regions"] = rm[2::4, 2::4].copy().tobytes()
    patches = []

    def patch(name, kind, d, mat, blob):
        full = FT.compile_field(d, mat, cell)
        ys, xs = np.nonzero(full)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        b = full[y0:y1, x0:x1].tobytes()
        if blob in blobs:
            assert blobs[blob] == b, name
        blobs[blob] = b
        patches.append(dict(name=name, kind=kind, cx0=x0, cy0=y0, cw=x1 - x0, ch=y1 - y0, blob=blob))

    dr = B["drive"]
    patch("door", "gate", capsule(dr["door"][0], dr["door"][1], 2.0), klayout.RUBBER, "patch:door")
    (cx, cy), (px, py) = B["chip0"], B["chip_pitch"]
    assert px % 2 == 0 and py % 2 == 0
    h = B["chip_half"]
    patch("chip 0", "drop", capsule((cx - h, cy), (cx + h, cy), B["chip_r"]), klayout.RUBBER, "patch:chip")
    p0 = patches[-1]
    for i in range(1, 24):
        patches.append(dict(p0, name="chip %d" % i, cx0=p0["cx0"] + (i & 7) * (px // 2),
                            cy0=p0["cy0"] + (i >> 3) * (py // 2)))
    bw, bh = 7 * (px // 2) + p0["cw"], 2 * (py // 2) + p0["ch"]

    def last(n, pitch, k):                                # the last patch that starts at or before a cell
        return [min(k - 1, c // (pitch // 2)) for c in range(n)]

    bank = dict(cx0=p0["cx0"], cy0=p0["cy0"], cw=bw, ch=bh, col=last(bw, px, 8), row=last(bh, py, 3))

    flippers = []
    for name in ("left", "right", "upper", "middle"):
        (ax, ay), (bx, by) = [ehart.T(p) for p in B["flippers"][name]]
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

    table = dict(
        name="640K", abi=1, world=[W, H], cell=[2, 2], cols=W // 2, rows=H // 2, reg_cell=4,
        reg_cols=W // 4, reg_rows=H // 4, ball_r=f8(BALL_R), normals=FT.normals(), regions=REG,
        patches=patches, bank=bank, flippers=flippers,
        slots=[f8(x) for x in B["slot_x"]], bus=dict(x0=f8(B["bus"][0]), x1=f8(B["bus"][1]), y=f8(B["bus_y"] * ASPECT)),
        drop_y=f8(B["drop_y"] * ASPECT), wait=pt(B["wait"]),
        launch=[pt(p) for p in B["launch"]], load=[pt(p) for p in B["load"]],
        bumpers=[pt(c) for c in B["caps"]],
        speaker=dict(x=f8(B["speaker"][0]), y=f8(B["speaker"][1] * ASPECT), r=f8(B["speaker_r"] + BALL_R)),
        bug=dict(r=f8(B["bug_r"] + BALL_R), pos=[pt(p) for p in B["bug"]]),
        pc=dict(x=f8(B["shaft"]["x"]), y=f8(B["pc"]["rest"] * ASPECT), r=f8(2 * BALL_R),
                top=f8((B["pc"]["rest"] - B["pc"]["top"]) * ASPECT)),
        drive=dict(x=f8(dr["hold"][0]), y=f8(dr["hold"][1] * ASPECT)),
        kick=dict(x=f8(B["kick_at"][0]), y=f8(B["kick_at"][1] * ASPECT)),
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
    return FT.load(os.path.join(HERE, "k640.table.json"))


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
    m = np.frombuffer(blobs["map0"], np.uint8).reshape(300, 160).copy()
    for p in table["patches"]:
        b = np.frombuffer(blobs[p["blob"]], np.uint8).reshape(p["ch"], p["cw"])
        a = m[p["cy0"]:p["cy0"] + p["ch"], p["cx0"]:p["cx0"] + p["cw"]]
        a[...] = np.where((a == 0) & (b != 0), 0xFF, a)
    col = np.zeros((300, 160, 3), np.uint8) + np.array([12, 16, 20], np.uint8)
    pal = np.array([[34 + (i * 37) % 90, 50 + (i * 71) % 90, 50 + (i * 113) % 90] for i in range(64)], np.uint8)
    r = rm[1::2, 1::2]
    col[r > 0] = pal[r[r > 0]]
    for v, c in ((1, (110, 114, 130)), (2, (60, 130, 90)), (3, (170, 90, 50))):
        col[(m >> 6 == v) & (m != 0xFF)] = c
    col[m == 0xFF] = (120, 60, 130)
    img = Image.fromarray(col.repeat(6, 0)[:, :].repeat(5, 1)).resize((800, 1800), 0)
    d = ImageDraw.Draw(img)
    sx, sy = 2.5, 3.0
    for w in B["walls"]:
        pts = [(x * sx, y * sy) for x, y in w["pts"]]
        d.line(pts + (pts[:1] if w["closed"] else []), fill=(255, 255, 255), width=max(1, int(w["r"] * 5)))
    for f in B["flippers"].values():
        d.line([(x * sx, y * sy) for x, y in f], fill=(255, 210, 60), width=20)

    def disc(c, r, fill):
        d.ellipse([(c[0] - r) * sx, (c[1] - r / 1.2) * sy, (c[0] + r) * sx, (c[1] + r / 1.2) * sy], outline=fill, width=3)

    for c in B["caps"]:
        disc(c, B["cap_r"], (255, 140, 60))
    disc(B["speaker"], B["speaker_r"], (90, 220, 220))
    for c in B["bug"]:
        disc(c, B["bug_r"], (240, 90, 90))
    disc((B["shaft"]["x"], B["pc"]["rest"]), 8, (255, 255, 255))
    for x0, y0, x1, y1 in B["displays"]:
        d.rectangle([x0 * sx, y0 * sy, x1 * sx, y1 * sy], outline=(255, 200, 80), width=2)
    img.resize((640, 1440)).save(path, optimize=True)


def main():
    table, blobs, B, F, rm = compile_table()
    faults = klayout.space_check(B)
    t, raw = save(table, blobs, os.path.join(HERE, "k640.table"))
    picture(table, blobs, B, rm, os.path.join(HERE, "k640-collision.png"))
    print("k640.table.bin %d bytes:" % len(raw))
    for k, (o, n) in t["blobs"].items():
        print("  %-12s %6d" % (k, n))
    m = np.frombuffer(blobs["map0"], np.uint8)
    print("the map: %d of %d cells solid; wall %d, rubber %d, kicker %d" % (
        (m != 0).sum(), m.size, (m >> 6 == 1).sum(), (m >> 6 == 2).sum(), (m >> 6 == 3).sum()))
    print("rules of space:", "; ".join(faults) or "kept")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
