#!/usr/bin/env python3
"""The table compiler: Event Horizon's collision layer -> what the guest reads.

A PLANNING tool. It turns ehcollide.py's fields into the ONE compiled table
that ffsim.py (the reference model), the browser build and, later, the 8088
all play:

    python3 docs/plans/floppy-flipper/sim/fftable.py
        writes sim/eh.table.json and sim/eh.table.bin, and prints the sizes

THE BALL IS A POINT. Every wall is grown by the ball's true radius (8 units:
8 pixels across, 6.67 lines up and down, because a pixel is 1.2 times as tall
as it is wide) and what is stored is where the ball's CENTRE may not be.

THE MAP (one a level; level 0 the playfield, level 1 the ramp)
    one byte a cell, row by row; a cell is CELL_W pixels x CELL_H lines
    (2 x 2: 160 x 300 = 48,000 bytes)
        0            free
        bits 7-6     material: 1 wall, 2 rubber, 3 kicker (bumper, sling face)
        bits 5-0     the surface normal, an index into NORMALS: 64 directions
                     in TRUE space, index i at angle i * 5.625 degrees, measured
                     from +x toward +y (y is DOWN), pointing at free space
    A cell is solid when the mean of the wall field over it is under 8.

PATCHES  walls that are there only some of the time: a rectangle of cells
    with the same bytes. The seven drop targets, and the plunger gate.
    The one-way flaps at the orbits' feet are BAKED into level 0: only the
    cells on a flap's upper side are kept (normals with a negative y), so a
    ball rising through it meets nothing and a falling one meets a wall.

REGIONS  one byte a 4 x 4 cell (80 x 150 = 12,000 bytes): what the ball is
    over, an id from ehcollide.REG. Level 0 only.

PROPS    in the JSON, as integers: positions and lengths are true units x 256
    ("8.8"), angles are 1024ths of a turn (0 = +x, increasing toward +y),
    unit vectors are x 16384 ("1.14").

The binary is every blob end to end; the JSON's "blobs" gives (offset, length).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ehcollide as EC  # noqa: E402
from ehcollide import ASPECT, BALL_R, H, W  # noqa: E402

ONE = 256                    # 8.8
UNIT = 16384                 # 1.14
TURN = 1024
REG_CELL = 4


def f8(v):
    return int(round(v * ONE))


def u14(v):
    return int(round(v * UNIT))


def ang(a):
    """Radians to 1024ths of a turn."""
    return int(round(a * TURN / (2 * math.pi)))


def normals():
    return [(u14(math.cos(2 * math.pi * i / 64)), u14(math.sin(2 * math.pi * i / 64))) for i in range(64)]


def compile_field(d, mat, cell):
    """A wall field (negative inside a solid) and its materials -> map bytes."""
    cw, ch = cell
    gy, gx = np.gradient(d.astype(np.float64), ASPECT, 1.0)
    rows, cols = H // ch, W // cw

    def blk(a):
        return a.reshape(rows, ch, cols, cw)

    D = blk(d).mean((1, 3))
    GX, GY = blk(gx).mean((1, 3)), blk(gy).mean((1, 3))
    ni = np.round(np.arctan2(GY, GX) * 64 / (2 * math.pi)).astype(np.int64) & 63
    flat_d = blk(d).transpose(0, 2, 1, 3).reshape(rows, cols, -1)
    k = flat_d.argmin(-1)
    if np.isscalar(mat):
        m = np.full((rows, cols), mat, np.int64)
    else:
        flat_m = blk(mat).transpose(0, 2, 1, 3).reshape(rows, cols, -1)
        m = np.take_along_axis(flat_m, k[..., None], -1)[..., 0].astype(np.int64)
    # A round top must not read as flat. Where a normal quantises to straight up
    # (48) but its neighbours lean apart, lean it with the true field, or by the
    # column's parity where the field is symmetric: ffsim eases a resting ball
    # off any surface that is not exactly level.
    up = ni == 48
    lean = np.zeros_like(GX)
    lean[:, 1:-1] = GX[:, 2:] - GX[:, :-2]
    peak = up & (lean > 0.02)
    side = np.where(np.abs(GX) > 1e-4, GX > 0, (np.arange(cols)[None, :] & 1) == 1)
    ni = np.where(peak, np.where(side, 49, 47), ni)
    return np.where(D < BALL_R, (m << 6) | ni, 0).astype(np.uint8)


def compile_table(cell=(2, 2), C=None):
    """The whole table for one cell size. Returns (json-able dict, blobs dict)."""
    C = C or EC.build()
    cw, ch = cell
    rows, cols = H // ch, W // cw
    P = C["props"]
    blobs = {}
    map0 = compile_field(C["d0"], C["mat0"], cell)
    patches = []
    for p in C["patches"]:
        full = compile_field(p["d"], p["mat"], cell)
        if p["kind"] == "oneway":                       # baked: the upper side only
            keep = (full != 0) & ((full & 63) > 32) & (map0 == 0)
            map0[keep] = full[keep]
            continue
        ys, xs = np.nonzero(full)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        name = "patch:" + p["name"]
        blobs[name] = full[y0:y1, x0:x1].tobytes()
        patches.append(dict(name=p["name"], kind=p["kind"], cx0=x0, cy0=y0, cw=x1 - x0, ch=y1 - y0, blob=name))
    map0[0, :] = np.where(map0[0, :] == 0, (1 << 6) | 16, map0[0, :])       # nothing leaves the grid
    map1 = compile_field(C["d1"], EC.MAT_WALL, cell)
    blobs["map0"] = map0.tobytes()
    blobs["map1"] = map1.tobytes()
    rm = EC.region_map(C)
    reg = rm[REG_CELL // 2::REG_CELL, REG_CELL // 2::REG_CELL].copy()
    blobs["regions"] = reg.tobytes()

    flippers = []
    for f in P["flippers"]:
        (px, py), (tx, ty) = f["pivot"], f["tip"]
        ln = math.hypot(tx - px, ty - py)
        fl = min(1.0, ln / 42.0) ** 0.5                 # ehart.sprites' taper: 6.6 at the pivot, 3.4 at the tip
        rb, rt = 6.6 * fl, 3.4 * fl
        flippers.append(dict(name=f["name"], key=f["key"], px=f8(px), py=f8(py), len=f8(ln),
                             rest=ang(math.atan2(ty - py, tx - px)), dir=-1 if f["name"] == "left" else 1,
                             rb=f8(rb + BALL_R), rt=f8(rt + BALL_R),
                             taper=int(round((rb - rt) / ln * 65536)),
                             tsin=u14((rb - rt) / ln), tcos=u14(math.sqrt(1 - ((rb - rt) / ln) ** 2)),
                             art_rb=rb, art_rt=rt))
    hc = P["hole"]
    moon = []
    a0, a1 = P["moon"]["arc"]
    for k in range(8):
        t = math.radians(a0 + (a1 - a0) * k / 7.0)
        moon.append((f8(hc[0] + P["moon"]["orbit_r"] * math.cos(t)), f8(hc[1] + P["moon"]["orbit_r"] * math.sin(t))))
    worms = []
    for k in ("A", "B"):
        w = P["worms"][k]
        worms.append(dict(name=k, x=f8(w["centre"][0]), y=f8(w["centre"][1]), ox=u14(w["out"][0]), oy=u14(w["out"][1])))
    rp = P["ramp"]
    sz = P["slow_zone"]
    lane = P["plunger"]["lane"]
    table = dict(
        name="EVENT HORIZON", abi=1, world=[W, H], cell=[cw, ch], cols=cols, rows=rows,
        reg_cell=REG_CELL, reg_cols=W // REG_CELL, reg_rows=H // REG_CELL,
        ball_r=f8(BALL_R), normals=normals(), regions=EC.REG,
        patches=patches,
        drops=[dict(rect=list(r), patch=i) for i, r in enumerate(P["drops"])],
        flippers=flippers,
        hole=dict(x=f8(hc[0]), y=f8(hc[1]), r=f8(P["hole_r"]), well_r=f8(P["well_r"])),
        moon=dict(r=f8(P["moon"]["r"] + BALL_R), art_r=P["moon"]["r"], pos=moon),
        worms=worms,
        bumpers=[[f8(b[0]), f8(b[1])] for b in P["bumpers"]],
        plunger=dict(x=f8(P["plunger"]["x"]), rest_y=f8(P["plunger"]["rest_y"]),
                     lane=[f8(lane[0]), f8(lane[1] * ASPECT), f8(lane[2]), f8(lane[3] * ASPECT)]),
        ramp=dict(mx=f8(rp["mouth"][0]), my=f8(rp["mouth"][1]), dx=u14(rp["dir"][0]), dy=u14(rp["dir"][1]),
                  end_y=f8(rp["end"][1] - 3.0), cross_y=f8(rp["cross_y"]),
                  centre=[[round(x, 2), round(y / ASPECT, 2)] for x, y in rp["centre"]]),
        kickback=[f8(P["kickback"][0]), f8(P["kickback"][1])],
        slow_zone=[f8(sz[0]), f8(sz[1] * ASPECT), f8(sz[2]), f8(sz[3] * ASPECT)],
        framings=[[n, y] for n, y in P["framings"]],
        displays=[list(r) for _, r in sorted(P["displays"].items(), key=lambda kv: kv[1][1])],
        divergences=[list(d) for d in EC.DIVERGENCES],
        layout_moves=[],
    )
    return table, blobs


def pack(table, blobs):
    """One binary and the JSON that indexes it."""
    out = bytearray()
    index = {}
    for k, b in blobs.items():
        index[k] = [len(out), len(b)]
        out += b
    t = dict(table)
    t["blobs"] = index
    return t, bytes(out)


def load(path=None):
    """The compiled table as ffsim wants it: the JSON, with each blob's bytes."""
    path = path or os.path.join(HERE, "eh.table.json")
    with open(path) as f:
        t = json.load(f)
    with open(os.path.splitext(path)[0] + ".bin", "rb") as f:
        raw = f.read()
    t["data"] = {k: raw[o:o + n] for k, (o, n) in t["blobs"].items()}
    return t


def in_memory(cell=(2, 2), C=None):
    table, blobs = compile_table(cell, C)
    t, raw = pack(table, blobs)
    t = json.loads(json.dumps(t))
    t["data"] = {k: raw[o:o + n] for k, (o, n) in t["blobs"].items()}
    return t


def main():
    C = EC.build()
    table, blobs = compile_table((2, 2), C)
    t, raw = pack(table, blobs)
    with open(os.path.join(HERE, "eh.table.json"), "w") as f:
        json.dump(t, f, indent=1, sort_keys=True)
        f.write("\n")
    with open(os.path.join(HERE, "eh.table.bin"), "wb") as f:
        f.write(raw)
    print("eh.table.bin %d bytes:" % len(raw))
    for k, (o, n) in t["blobs"].items():
        print("  %-22s %6d" % (k, n))
    m0 = np.frombuffer(blobs["map0"], np.uint8)
    print("level 0: %d of %d cells solid; materials wall %d, rubber %d, kicker %d" % (
        (m0 != 0).sum(), m0.size, (m0 >> 6 == 1).sum(), (m0 >> 6 == 2).sum(), (m0 >> 6 == 3).sum()))
    t4, b4 = compile_table((4, 4), C)
    print("at 4 x 4: map %d bytes a level" % len(b4["map0"]))


if __name__ == "__main__":
    main()
