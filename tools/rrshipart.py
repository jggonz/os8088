#!/usr/bin/env python3
"""rrshipart.py - Regulus Run's SHIP ART: the flyable hulls, the enemy-only
hulls, their plan-view OUTLINES and hold-cell MASKS, and their pictures
(docs/plans/completed/REGULUS-SHIPS-ART.md; REGULUS-SHIPS-PLAN 3.4, 3.5, 4.3, H-S25).

    python3 tools/rrshipart.py --selfcheck             proofs, costs, outlines, masks
    python3 tools/rrshipart.py report                  counts and predicted draw costs
    python3 tools/rrshipart.py outline [CLASS ...] [--adapter A]   polygons + masks as text
    python3 tools/rrshipart.py sheets --out DIR [NAME ...]  a turnaround sheet a model
    python3 tools/rrshipart.py lineup --out DIR        every hull at one scale
    python3 tools/rrshipart.py holds --out DIR [--font F]   the eight outlines with masks

Host side, standard library only. The models are `.rrm` SOURCE in
apps/regulus/models/ships/: compiled and proved by tools/rrmodel.py exactly as R3D's own and
the props are, drawn by tools/rrrender.py (normative) through rrprops.py's
counting wrapper, and costed by the props' rule

    cycles = 19k + faces drawn x 5k + rows x 430      (REGULUS-PROPS 1)

at 1 km (2,000 hu, where nearly every fight is) over rrprops' 48 poses.
The ceiling a model is held to is the built-in station's worst pose at the
dock, ~160k on CGA (REGULUS-SPEC 17.9.4/17.9.5, REGULUS-PROPS 1).

NOTHING HERE IS WIRED INTO THE GAME: no model id, no PROPS row, no part.
ships/ is deliberately outside models/ (which t_regulus_model holds equal
to RRMDL_*) and outside models/props/ (which `rrmodel.py props` packs
whole).

The OUTLINE (plan view; REGULUS-SHIPS-PLAN 4.3)
-----------------------------------------------
Each near-level hull is a convex solid, so its plan (source x and z, seen
from above, NOSE RIGHT, starboard down) is a convex polygon; the outline
is their union, drawn as one flat fill per polygon. Emitted two ways:

  * the plan's contract: integer polygons in a 64 x 32 lattice, square
    units, the model scaled uniformly to fit, at most 48 segments in all;
  * per adapter, integer polygons in PIXELS of the inventory's grid area
    (CGA/VGA 185 x 104, Hercules 320 x 160: the concept art's, inside the
    cockpit's viewscreen) with the pixel aspect corrected (1.2 on 320 x
    200, 1.55 on 720 x 348), and the 1-bit mask they fill (pixel centres).
    A 64 x 32 lattice scaled to those areas would stretch a hull by 35%
    (CGA) or 55% (Hercules) - the reason both forms are given.

The HOLD MASK: a class's cells on the 8 x 4 lattice (bit row x 8 + col), as
a sub-lattice C x R from (0, 0). The cells are centred on the outline at
the largest pitch (up to min(area / lattice, CAP), down to MIN_PITCH) and
the least zoom of the outline (to ZOOM_SOFT first, then up to 3, clipped
by the area as the concept's freighter is) at which the class's N cells
are each at least COVER_PICK inside it on CGA (`layouts`). The mask is then
proved on every adapter: a layout exists there with each cell at least
COVER_PICK inside the outline (`prove_mask`, the layout that adapter
draws). A cell is LEGIBLE at 24 x 18 pixels inside its frame (three 8x8
glyphs across; an 8x8 icon over a 3x5 small-font label, the concept's 7 x 4
cockpit cell); `LEGIBLE` gives the largest lattice each area holds.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrmodel as RM    # noqa: E402
import rrprops as P     # noqa: E402
import rrrender as R    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "apps", "regulus", "models")
SHIP_DIR = os.path.join(MODELS, "ships")

# ------------------------------------------------------------ the catalogue

# the six player classes flyable today (the owner's names, 2026-12-07;
# REGULUS-SHIPS-PLAN 3.1 calls CORSAIR HALBERD, PILGRIM DROVER and ATLAS
# CARAVEL). tools/rrship.py's selfcheck holds this list equal to its own
# CLASSES, mask for mask, so it carries only the classes rrship has ids for:
#   class      model      hold lattice  cells   role
CLASSES = [
    ("WREN",    "wren",    (3, 2), 6,  "the starter: small, scrappy, all-round"),
    ("KITE",    "raider",  (2, 2), 3,  "light, fastest, turns quickest, runs"),
    ("CORSAIR", "fighter", (2, 2), 4,  "the mid-range fighter"),
    ("MASTIFF", "gunship", (3, 2), 6,  "heavy guns, heavy armour, slow"),
    ("PILGRIM", "pilgrim", (6, 3), 16, "cargo runner: medium hold, can fight"),
    ("ATLAS",   "atlas",   (7, 4), 28, "freighter: large hold, heavy, slow"),
    # the two the owner put in this phase (REGULUS-SHIPS-PLAN 8: "no reason
    # not to have all we plan to in") - classes 6 and 7 since Wave H2
    ("LANTERN", "lantern", (2, 2), 4,  "sensor scout: weak guns, long scan, light, quick"),
    ("MAGPIE",  "magpie",  (4, 3), 12, "salvager: middling fighter, medium hold, scoop"),
]
ALL_CLASSES = CLASSES             # (LATER, the two above until H2, is gone)
ENEMIES = ["cutter", "picket", "frigate"]          # enemy-only hulls
NEW = ["wren", "pilgrim", "atlas", "lantern", "magpie"] + ENEMIES   # this art's own hulls
EXISTING = ["fighter", "gunship", "raider", "corvette", "freighter", "lancer"]

CEILING = 160000          # the built-in station's worst pose at the dock, CGA
NEAR_FACES = 18           # the existing flyable ships' near budget (corvette
NEAR_EDGES = 30           # 18 faces / 30 edges is the largest of them)


def path_of(name):
    for d in (SHIP_DIR, os.path.join(MODELS, "props"), MODELS):
        p = os.path.join(d, name + ".rrm")
        if os.path.exists(p):
            return p
    raise KeyError(name)


def ship_files():
    return [os.path.join(SHIP_DIR, f) for f in sorted(os.listdir(SHIP_DIR)) if f.endswith(".rrm")]


def model(name):
    """Compiled (and so PROVED: rrmodel refuses a model that fails) and
    registered with rrprops as a ship, so its drawing and costing apply."""
    if name not in P._cache:
        P._cache[name] = RM.compile_file(path_of(name))
    P.CATALOGUE.setdefault(name, ("ship", "-", "-", name))
    return P._cache[name]


def counts(name):
    m = model(name)
    return [dict(hulls=len(L["hulls"]), faces=len(L["faces"]), verts=len(L["verts"]),
                 edges=L["nedges"]) for L in m["levels"]], m["radius"], len(RM.model_bytes(m))


def costs(name):
    """-> {adapter: (mean, worst)} at 1 km over rrprops' 48 poses."""
    model(name)
    return {ad: P.stats(name, ad, r=2000, level=0, big=None)[:2]
            for ad in ("cga", "herc", "planar16")}


# ------------------------------------------------------------ the plan view

def _hull2(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def plan(name):
    """The near level's hulls seen from above, nose right, starboard down:
    a convex polygon (u = z, v = x) per hull, in lattice units."""
    L = model(name)["levels"][0]
    polys = []
    for h in L["hulls"]:
        polys.append(_hull2([(L["verts"][i][2], L["verts"][i][0]) for i in h["verts"]]))
    return polys


def _bbox(polys):
    us = [p[0] for q in polys for p in q]
    vs = [p[1] for q in polys for p in q]
    return min(us), min(vs), max(us), max(vs)


def lattice_outline(name, W=64, H=32):
    """The plan's contract: integer polygons in a W x H lattice, square
    units, scaled uniformly to fit with a unit's margin, centred."""
    polys = plan(name)
    u0, v0, u1, v1 = _bbox(polys)
    s = min((W - 2) / (u1 - u0), (H - 2) / (v1 - v0))
    ox = (W - s * (u1 - u0)) / 2 - s * u0
    oy = (H - s * (v1 - v0)) / 2 - s * v0
    out = [_dedup([(round(ox + s * u), round(oy + s * v)) for u, v in q]) for q in polys]
    return out


def _dedup(q):
    o = []
    for p in q:
        if not o or o[-1] != p:
            o.append(p)
    if len(o) > 1 and o[0] == o[-1]:
        o.pop()
    return o


# the inventory's grid area inside the viewscreen (the concept art's
# cockpit layout A), the pixel aspect, the largest and smallest cell pitch
AREA = {
    "cga":      dict(w=185, h=104, aspect=1.2,  cap=(41, 37)),
    "planar16": dict(w=185, h=104, aspect=1.2,  cap=(41, 37)),
    "herc":     dict(w=320, h=160, aspect=1.55, cap=(81, 57)),
}
MIN_PITCH = (25, 19)      # a 24 x 18 cell inside a one-pixel frame
COVER_PICK = 0.80


def legible(adapter):
    """The largest lattice whose cells stay legible in the area."""
    a = AREA[adapter]
    return (a["w"] - 1) // MIN_PITCH[0], (a["h"] - 1) // MIN_PITCH[1]


def pixel_outline(name, adapter, zoom=1.0):
    """Integer polygons in the area's pixels (nose right), the hull fitted
    to the area at zoom 1 with its physical aspect kept, centred."""
    a = AREA[adapter]
    polys = plan(name)
    u0, v0, u1, v1 = _bbox(polys)
    W, H, k = a["w"], a["h"], a["aspect"]
    s = min((W - 4) / (u1 - u0), (H - 4) * k / (v1 - v0)) * zoom
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    out = []
    for q in polys:
        c = _clip([(W / 2 + s * (u - cu), H / 2 + s * (v - cv) / k) for u, v in q], W, H)
        c = _dedup([(round(x), round(y)) for x, y in c])
        if len(c) >= 3:
            out.append(c)
    return out


def _clip(q, W, H):
    """A convex polygon clipped to 0..W x 0..H (Sutherland-Hodgman): the
    hull zoomed past the area is cut at its edge, so the guest fills what
    it is given and clips nothing."""
    for ax, lim, keep in ((0, 0, 1), (0, W, -1), (1, 0, 1), (1, H, -1)):
        out = []
        for i in range(len(q)):
            a, b = q[i - 1], q[i]
            ina, inb = (a[ax] - lim) * keep >= 0, (b[ax] - lim) * keep >= 0
            if inb:
                if not ina:
                    out.append(_cut(a, b, ax, lim))
                out.append(b)
            elif ina:
                out.append(_cut(a, b, ax, lim))
        q = out
        if not q:
            break
    return q


def _cut(a, b, ax, lim):
    t = (lim - a[ax]) / (b[ax] - a[ax])
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def _inside(q, x, y):
    n = len(q)
    if n < 3:
        return False
    sgn = 0
    for i in range(n):
        ax, ay = q[i]
        bx, by = q[(i + 1) % n]
        c = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if c != 0:
            if sgn == 0:
                sgn = 1 if c > 0 else -1
            elif (c > 0) != (sgn > 0):
                return False
    return True


def raster(polys, W, H):
    """The 1-bit mask the polygons fill (a pixel is in if its centre is in
    or on a polygon), rows of 0/1, clipped to W x H."""
    m = [bytearray(W) for _ in range(H)]
    for q in polys:
        xs = [p[0] for p in q]
        ys = [p[1] for p in q]
        for y in range(max(0, min(ys) - 1), min(H, max(ys) + 1)):
            for x in range(max(0, min(xs) - 1), min(W, max(xs) + 1)):
                if not m[y][x] and _inside(q, x + 0.5, y + 0.5):
                    m[y][x] = 1
    return m


def grid(adapter, lat, mask_rows, pitch=None):
    """Cell rectangles (x, y, w, h: the frame's outer box) of a C x R
    lattice at a pitch (default the largest the area and CAP allow),
    centred on the outline's filled extent, inside the area."""
    a = AREA[adapter]
    W, H = a["w"], a["h"]
    c, r = lat
    pw, ph = pitch or max_pitch(adapter, lat)
    ys = [y for y in range(H) if any(mask_rows[y])]
    xs = [x for x in range(W) if any(row[x] for row in mask_rows)]
    cx = (min(xs) + max(xs) + 1) // 2 if xs else W // 2
    cy = (min(ys) + max(ys) + 1) // 2 if ys else H // 2
    gw, gh = c * pw + 1, r * ph + 1
    x0 = max(0, min(W - gw, cx - gw // 2))
    y0 = max(0, min(H - gh, cy - gh // 2))
    return {(i, j): (x0 + i * pw, y0 + j * ph, pw + 1, ph + 1) for j in range(r) for i in range(c)}


def max_pitch(adapter, lat):
    a = AREA[adapter]
    return (min((a["w"] - 1) // lat[0], a["cap"][0]), min((a["h"] - 1) // lat[1], a["cap"][1]))


def coverage(mask_rows, rect):
    x, y, w, h = rect
    n = k = 0
    for yy in range(y + 1, y + h - 1):
        for xx in range(x + 1, x + w - 1):
            n += 1
            k += mask_rows[yy][xx]
    return k / n if n else 0


ZOOM_SOFT = 1.6          # past this the outline is clipped more than it shows


def layouts(name, adapter, lat):
    """The layouts tried, in order of preference: the largest cells (down
    to MIN_PITCH, the legible floor) with the outline zoomed no further
    than ZOOM_SOFT, the least zoom first; then, if none fits, the least
    zoom up to 3 at any legible pitch (the concept's freighter: the hull
    scaled up behind its hold and clipped). -> (zoom, pitch, mask, grid)."""
    a = AREA[adapter]
    pw0, ph0 = max_pitch(adapter, lat)
    if pw0 < MIN_PITCH[0] or ph0 < MIN_PITCH[1]:
        return
    pitches = []
    for f in range(10, 0, -1):
        p = (max(MIN_PITCH[0], pw0 * f // 10), max(MIN_PITCH[1], ph0 * f // 10))
        if p not in pitches:
            pitches.append(p)
    masks = {}

    def mr_at(k):
        if k not in masks:
            masks[k] = raster(pixel_outline(name, adapter, 1 + 0.05 * k), a["w"], a["h"])
        return masks[k]
    soft = int(round((ZOOM_SOFT - 1) / 0.05))
    for p in pitches:
        for k in range(0, soft + 1):
            yield 1 + 0.05 * k, p, mr_at(k), grid(adapter, lat, mr_at(k), p)
    for k in range(soft + 1, 41):
        for p in pitches:
            yield 1 + 0.05 * k, p, mr_at(k), grid(adapter, lat, mr_at(k), p)


def pick_mask(cls, adapter="cga"):
    """-> (cells, zoom, pitch): the class's N cells on its lattice, the
    most covered first (ties by index), in the first layout where all N
    are at least COVER_PICK inside the outline."""
    _, name, lat, n, _ = cls
    for zoom, pitch, mr, g in layouts(name, adapter, lat):
        cov = sorted(((-coverage(mr, rect), j * 8 + i, (i, j)) for (i, j), rect in g.items()))
        best = cov[:n]
        if len(best) == n and -best[-1][0] >= COVER_PICK:
            return sorted(c[2] for c in best), zoom, pitch
    raise ValueError("%s: no layout puts %d cells inside the outline" % (cls[0], n))


def prove_mask(cls, cells, adapter):
    """The first layout (in `layouts` order) in which every cell of the
    mask is at least COVER_PICK inside the outline on this adapter, as
    (zoom, pitch), or None: the layout that adapter draws."""
    _, name, lat, _, _ = cls
    for zoom, pitch, mr, g in layouts(name, adapter, lat):
        if all(coverage(mr, g[c]) >= COVER_PICK for c in cells):
            return zoom, pitch
    return None


# PANNIER, the cargo bay extender (REGULUS-SPEC 19.4.1): TWO more cells where
# the hull has room AT ITS PRESENT PICTURE - the zoom and pitch the class's
# own mask is drawn at on each adapter (prove_mask), unchanged, so that the
# hull looks the same with or without one. The class's grid is placed as if
# its lattice were CENTRE (grid's centring, the extra columns or rows taken
# into the centring), its own cells still at least COVER_PICK inside the
# outline, and the two new cells too, on every adapter. ONE placement a class
# whether or not a PANNIER is fitted: the guest keeps one grid record. Picked
# by pannier_search (the smallest CENTRE that holds two, then the pair best
# covered on its worst adapter, ties by index) and proved by the selfcheck;
# None where no CENTRE holds two (the class refuses a PANNIER: util_ok).
#   class: (CENTRE lattice, the two cells (col, row))
PANNIER = {
    "WREN": ((4, 2), ((3, 0), (3, 1))), "KITE": ((4, 2), ((2, 0), (1, 1))), "CORSAIR": ((4, 2), ((2, 0), (2, 1))),
    "MASTIFF": ((4, 2), ((3, 0), (3, 1))), "PILGRIM": ((6, 3), ((5, 0), (5, 2))), "ATLAS": None,
    "LANTERN": ((4, 2), ((2, 0), (2, 1))), "MAGPIE": ((5, 3), ((4, 0), (4, 1))),
}
PANNIER_N = 2
# The one exception to COVER_PICK for the two NEW cells, by class, with its
# reason. The WREN's hull tapers aft of its 3x2 hold: the best pair, a fourth
# column beside the hold, is 0.79/0.75 inside on CGA and planar16 (0.78/0.76
# on Hercules) - a side pack slung against the hull, its corner over the
# outline by a quarter - and the owner wants the starter to take a PANNIER.
# The class's OWN cells keep COVER_PICK (0.86 and better at that placement).
# The PILGRIM's (the owner, 2026-12-12: "a display, not a physics model"): its
# one free pair inside its own 6x3 grid, cells 5 and 21 - the corners its
# hull leaves empty - is 0.2 inside on CGA and planar16 and 0.39 on Hercules,
# and a 7th column does not fit its area; the owner allows the two cells
# OUTSIDE the hull, so they take any cover (0: a pack strapped on outside).
# The ATLAS has none: it refuses (the owner).
PANNIER_COVER = {"WREN": 0.75, "PILGRIM": 0.0}


_LAY = {}


def _base_lay(cls, cells, adapter):
    """The class's own picture on an adapter: (raster, pitch, W, H)."""
    k = (cls[0], tuple(sorted(cells)), adapter)
    if k not in _LAY:
        a = AREA[adapter]
        zoom, pitch = prove_mask(cls, cells, adapter)
        _LAY[k] = raster(pixel_outline(cls[1], adapter, zoom), a["w"], a["h"]), pitch, a["w"], a["h"]
    return _LAY[k]


def pannier_cover(cls, cells, centre, extra, adapter):
    """The worst cover of the class's cells and `extra` with the grid
    centred as `centre` at the class's own zoom and pitch, or None when the
    centred grid leaves the area."""
    mr, pitch, W, H = _base_lay(cls, cells, adapter)
    if centre[0] * pitch[0] + 1 > W or centre[1] * pitch[1] + 1 > H:
        return None
    g = grid(adapter, centre, mr, pitch)
    if any(c not in g for c in list(cells) + list(extra)):
        return None
    if min(coverage(mr, g[c]) for c in cells) < COVER_PICK:
        return -1.0                         # the class's own cells keep the rule
    return min(coverage(mr, g[c]) for c in list(cells) + list(extra))


def pannier_search(cls, cells):
    """-> (CENTRE, the two cells) or None: PANNIER's rule above, searched."""
    import itertools
    for area_ in range(cls[2][0] * cls[2][1], 33):     # (its own grid first: the
        #                                                    PILGRIM's has two free)
        best = None
        for C in range(cls[2][0], 9):
            for R in range(cls[2][1], 5):
                if C * R != area_:
                    continue
                free = [(i, j) for j in range(R) for i in range(C) if (i, j) not in cells]
                for pr in itertools.combinations(free, PANNIER_N):
                    cov = [pannier_cover(cls, cells, (C, R), pr, ad) for ad in AREA]
                    if any(c is None or c < PANNIER_COVER.get(cls[0], COVER_PICK) for c in cov):
                        continue
                    key = (-min(cov), sorted(j * 8 + i for i, j in pr))
                    if best is None or key < best[0]:
                        best = (key, ((C, R), pr))
        if best:
            return best[1]
    return None


def pannier_mask(name):
    """The PANNIER's two cells as a mask dword (0: the class refuses one)."""
    p = PANNIER[name]
    return mask_dd(p[1]) if p else 0


def mask_dd(cells):
    v = 0
    for i, j in cells:
        v |= 1 << (j * 8 + i)
    return v


def mask_rows8(cells):
    return ["".join("#" if (i, j) in cells else "." for i in range(8)) for j in range(4)]


# ------------------------------------------------------------ pictures

BG = (40, 40, 48)


def _scale(adapter):
    return {"herc": (2, 3), "cga": (5, 6), "planar16": (5, 6)}[adapter]


POSES = [("FRONT", 128, 8, 0), ("REAR 3/4", -36, 26, 20), ("SIDE", 64, 6, 0), ("TOP", 0, 58, 0)]
COLS = [("NEAR 300M", 600, 0, 1), ("NEAR 1KM", 2000, 0, 1), ("MID 2.5KM", 5000, 1, 1),
        ("FAR 12KM X3", 24000, 2, 3)]


def _crop(fr, cw, ch, zoom, adapter):
    sx, sy = _scale(adapter)
    sx, sy = sx * zoom // 2 or 1, sy * zoom // 2 or 1
    x0, y0 = (fr.w - cw) // 2, (fr.h - ch) // 2
    return R.frame_rows(fr, (x0, y0, cw, ch), (sx, sy)), cw * sx, ch * sy


def _cellsize(adapter):
    return (128, 80) if adapter == "herc" else (52, 40)


def turnaround(name, out, adapters=("cga", "herc", "planar16")):
    """One sheet: an adapter a column block, the four poses down, the
    three levels (near at 150 m and 1 km, mid, far x3) across."""
    model(name)
    blocks = []
    for ad in adapters:
        cw, ch = _cellsize(ad)
        tiles = []
        for pose in POSES:
            row = []
            for lab, r, lev, z in COLS:
                fr, _, _ = P.draw(name, ad, r, pose[1], pose[2], pose[3], lev)
                if z == 3:
                    rows, w, h = _crop(fr, cw // 3, ch // 3, 6, ad)
                else:
                    rows, w, h = _crop(fr, cw, ch, 2, ad)
                row.append((rows, w, h))
            tiles.append(row)
        blocks.append((ad, tiles))
    tw, th = blocks[0][1][0][0][1], blocks[0][1][0][0][2]
    gap, left, top = 4, 90, 34
    bw = len(COLS) * (tw + gap)
    W = left + len(blocks) * (bw + 12)
    H = top + 16 + len(POSES) * (th + gap)
    cv = P.blank(W, H, BG)
    P.text(cv, 4, 4, name + "  " + ROLE.get(name, ""), 2)
    for pi, pose in enumerate(POSES):
        P.text(cv, 4, top + 16 + pi * (th + gap) + 4, pose[0], 2)
    for bi, (ad, tiles) in enumerate(blocks):
        x0 = left + bi * (bw + 12)
        P.text(cv, x0 + bw // 2, 4, {"planar16": "VGA"}.get(ad, ad.upper()), 2, (255, 220, 120))
        for ci, col in enumerate(COLS):
            P.text(cv, x0 + ci * (tw + gap), top + 2, col[0], 2)
        for pi, row in enumerate(tiles):
            for ci, (rows, w, h) in enumerate(row):
                P.paste(cv, rows, x0 + ci * (tw + gap), top + 16 + pi * (th + gap))
    p = os.path.join(out, "turnaround_%s.png" % name)
    P.write_png(p, W, H, [bytes(r) for r in cv])
    return p


ROLE = {c[1]: c[0] for c in ALL_CLASSES}
ROLE.update({n: "ENEMY" for n in ENEMIES})


def lineup(names, out, r=2000, adapters=("cga", "herc", "planar16")):
    """Every hull at ONE scale (1 km, the near level): a row a hull, and
    3/4 front, rear 3/4 and top on each adapter across."""
    for n in names:
        model(n)
    poses = [("3/4 FRONT", 150, 14, 0), ("REAR 3/4", -36, 26, 20), ("TOP", 0, 58, 0)]
    tiles = {}
    for ad in adapters:
        cw, ch = (112, 64) if ad == "herc" else (64, 44)
        for n in names:
            for pz in poses:
                fr, _, _ = P.draw(n, ad, r, pz[1], pz[2], pz[3], 0)
                tiles[(n, ad, pz[0])] = _crop(fr, cw, ch, 2, ad)
    tw = max(t[1] for t in tiles.values())
    th = max(t[2] for t in tiles.values())
    gap, left, top = 3, 130, 40
    bw = len(poses) * (tw + gap) + 12
    W = left + len(adapters) * bw
    H = top + len(names) * (th + gap)
    cv = P.blank(W, H, BG)
    for ai, ad in enumerate(adapters):
        x0 = left + ai * bw
        P.text(cv, x0, 4, {"planar16": "VGA"}.get(ad, ad.upper()) + "  AT 1 KM, NEAR LEVEL", 2,
               (255, 220, 120))
        for pi, pz in enumerate(poses):
            P.text(cv, x0 + pi * (tw + gap), 22, pz[0], 2)
    for i, n in enumerate(names):
        y = top + i * (th + gap)
        P.text(cv, 4, y + th // 2 - 6, n, 3)
        for ai, ad in enumerate(adapters):
            for pi, pz in enumerate(poses):
                rows, w, h = tiles[(n, ad, pz[0])]
                P.paste(cv, rows, left + ai * bw + pi * (tw + gap), y)
    p = os.path.join(out, "lineup.png")
    P.write_png(p, W, H, [bytes(rw) for rw in cv])
    return p


INK = {   # outline fill, cell frame, cell ground, label
    "cga": ((0, 170, 170), (255, 255, 255), (0, 0, 0), (255, 85, 255)),
    "planar16": ((0, 0, 140), (85, 255, 255), (0, 0, 0), (255, 170, 0)),
    "herc": (None, (240, 236, 220), (0, 0, 0), (240, 236, 220)),
}


def _font(path):
    if path and os.path.exists(path):
        return open(path, "rb").read()
    return None


def hold_picture(cls, adapter, cells, font=None, lat=None, n=None):
    """The class's outline, flat, with its usable cells framed over it, in
    the area's pixels; -> (rows of RGB at the adapter's aspect, w, h)."""
    _, name, lat0, n0, _ = cls
    lat = lat or lat0
    a = AREA[adapter]
    W, H = a["w"], a["h"]
    zoom, pitch = prove_mask((cls[0], name, lat, n or n0, ""), cells, adapter) or (1.0, None)
    mr = raster(pixel_outline(name, adapter, zoom), W, H)
    g = grid(adapter, lat, mr, pitch)
    fill, frame, ground, lab = INK[adapter]
    px = [[(0, 0, 0)] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if mr[y][x]:
                if fill:
                    px[y][x] = fill
                elif (x % 2 == 0 and y % 2 == 0):    # Hercules: 25% dots
                    px[y][x] = frame
    for c in cells:
        x, y, w, h = g[c]
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if yy in (y, y + h - 1) or xx in (x, x + w - 1):
                    px[yy][xx] = frame
                else:
                    px[yy][xx] = ground
        if font:
            tx = x + (w - 24) // 2
            ty = y + h - 10
            for k, ch in enumerate("ORE"):
                gl = font[ord(ch) * 8:ord(ch) * 8 + 8]
                for gy in range(8):
                    for gx in range(8):
                        if gl[gy] >> (7 - gx) & 1 and 0 <= ty + gy < H:
                            px[ty + gy][tx + 8 * k + gx] = lab
            # an 8x8 "icon" box over the label
            ix, iy = x + (w - 8) // 2, y + 2
            for gy in range(7):
                for gx in range(8):
                    if gy in (0, 6) or gx in (0, 7):
                        if iy + gy < ty:
                            px[iy + gy][ix + gx] = lab
    sx, sy = _scale(adapter)
    sx, sy = max(1, sx // 2), max(1, sy // 2)
    if adapter == "herc":
        sx, sy = 2, 3
    else:
        sx, sy = 5, 6
    rows = []
    for y in range(H):
        r = bytearray()
        for x in range(W):
            r += bytes(px[y][x]) * sx
        rows.extend([bytes(r)] * sy)
    return rows, W * sx, H * sy


def holds_sheet(out, font=None, adapters=("cga", "herc", "planar16")):
    """A sheet an adapter: the eight classes' outlines with their masks, and
    ATLAS at that adapter's largest legible 8 x 4-format lattice."""
    masks = {c[0]: pick_mask(c)[0] for c in ALL_CLASSES}
    paths = []
    for ad in adapters:
        tiles = [(c, hold_picture(c, ad, masks[c[0]], font)) for c in ALL_CLASSES]
        cmax, rmax = legible(ad)
        lat = (min(8, cmax), min(4, rmax))
        cls = ("ATLAS", "atlas", lat, lat[0] * lat[1], "")
        try:
            cells = pick_mask(cls, ad)[0]
        except ValueError:
            cells = []
        tiles.append((("ATLAS MAX", "atlas", lat, len(cells), ""),
                      hold_picture(cls, ad, cells, font, lat, len(cells))))
        gap, top, cols = 16, 34, 3
        tw = max(t[1][1] for t in tiles)
        th = max(t[1][2] for t in tiles)
        rows_n = -(-len(tiles) // cols)
        W = gap + cols * (tw + gap)
        H = top + rows_n * (th + gap + 22)
        cv = P.blank(W, H, BG)
        P.text(cv, gap, 6, "%s  HOLD OUTLINES AND MASKS  GRID AREA %dX%d PX  NOSE RIGHT  LEGIBLE MAX %dX%d"
               % ({"planar16": "VGA"}.get(ad, ad.upper()), AREA[ad]["w"], AREA[ad]["h"],
                  cmax, rmax), 3, (255, 220, 120))
        for k, (c, (rows, w, h)) in enumerate(tiles):
            rr, cc = divmod(k, cols)
            x, y = gap + cc * (tw + gap), top + rr * (th + gap + 22)
            P.text(cv, x, y, "%s  %d CELLS ON %dX%d" % (c[0], c[3], c[2][0], c[2][1]), 3)
            P.paste(cv, rows, x, y + 20)
        p = os.path.join(out, "holds_%s.png" % {"planar16": "vga"}.get(ad, ad))
        P.write_png(p, W, H, [bytes(rw) for rw in cv])
        paths.append(p)
    return paths


# ------------------------------------------------------------ text outputs

def outline_text(cls, adapters=("cga", "herc", "planar16")):
    cells, zoom, pitch = pick_mask(cls)
    lines = ["%s (%s)  lattice %dx%d  cells %d  mask dd %08Xh  (picked on CGA: zoom %.2f, pitch %dx%d)"
             % ((cls[0], cls[1], cls[2][0], cls[2][1], len(cells), mask_dd(cells), zoom) + tuple(pitch))]
    lines += ["  8x4: " + r for r in mask_rows8(cells)]
    lo = lattice_outline(cls[1])
    lines.append("  64x32 outline, %d segments: %s" % (sum(len(q) for q in lo), lo))
    for ad in adapters:
        z, pt = prove_mask(cls, cells, ad)
        lines.append("  %-8s zoom %.2f pitch %dx%d  %s" % ((ad, z) + pt + (pixel_outline(cls[1], ad, z),)))
    return "\n".join(lines)


def report(names):
    out = ["| model | near h/f/v/e | mid h/f/v/e | far h/f/v/e | radius | bytes | "
           "CGA k mean/worst | Herc k | VGA k | worst vs ceiling (CGA) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        lv, rad, nb = counts(n)
        c = costs(n)
        out.append("| %s | %s | %s | %s | %d | %d | %d/%d | %d/%d | %d/%d | %d%% |" % (
            (n,) + tuple("%d/%d/%d/%d" % (L["hulls"], L["faces"], L["verts"], L["edges"]) for L in lv)
            + (rad, nb, c["cga"][0] / 1000, c["cga"][1] / 1000, c["herc"][0] / 1000,
               c["herc"][1] / 1000, c["planar16"][0] / 1000, c["planar16"][1] / 1000,
               100 * c["cga"][1] / CEILING)))
    return "\n".join(out)


# ------------------------------------------------------------ the selfcheck

def selfcheck():
    names = NEW
    fails = []
    for n in names:
        model(n)                                   # compile_file proves or raises
    for n in names:                                # the flyable/enemy budgets
        lv, rad, nb = counts(n)
        if lv[0]["faces"] > NEAR_FACES or lv[0]["edges"] > NEAR_EDGES:
            fails.append("%s: near %d faces / %d edges over %d / %d"
                         % (n, lv[0]["faces"], lv[0]["edges"], NEAR_FACES, NEAR_EDGES))
        if nb > 1024:
            fails.append("%s: %d bytes, over R3D's 1KB guest slot" % (n, nb))
        w = costs(n)
        for ad, (mean, worst) in w.items():
            if worst > CEILING * (1.0 if ad != "herc" else 229 / 160):
                fails.append("%s: worst %dk on %s over the station's ceiling" % (n, worst // 1000, ad))
    for cls in ALL_CLASSES:                        # masks inside the outlines
        cells = pick_mask(cls)[0]
        if len(cells) != cls[3] or any(i >= 8 or j >= 4 for i, j in cells):
            fails.append("%s: mask %s" % (cls[0], cells))
        if any(i >= legible("cga")[0] for i, j in cells):
            fails.append("%s: a cell past CGA's legible lattice" % cls[0])
        for ad in AREA:
            if prove_mask(cls, cells, ad) is None:
                fails.append("%s: a cell outside the outline on %s" % (cls[0], ad))
        lo = lattice_outline(cls[1])
        if sum(len(q) for q in lo) > 48 or any(not (0 <= x < 64 and 0 <= y < 32) for q in lo for x, y in q):
            fails.append("%s: 64x32 outline %s" % (cls[0], lo))
    for k, cls in enumerate(ALL_CLASSES):         # PANNIER's two cells (19.4.1)
        own = pick_mask(cls)[0]
        got = pannier_search(cls, own)
        if got != PANNIER[cls[0]]:
            fails.append("%s: PANNIER %s, the search finds %s" % (cls[0], PANNIER[cls[0]], got))
        if got and (set(got[1]) & set(own) or any(i >= 8 or j >= 4 for i, j in got[1])):
            fails.append("%s: PANNIER's cells %s" % (cls[0], got[1]))
    # red arm: PANNIER's rule refuses a cell outside the hull (the KITE's
    # bay at its far corner, where the claws are not)
    kite = ALL_CLASSES[1]
    if pannier_cover(kite, pick_mask(kite)[0], (4, 2), ((3, 1), (2, 1)), "cga") >= COVER_PICK:
        fails.append("red arm: a PANNIER cell off the KITE's hull was not refused")
    # red arm: the WREN's PANNIER stands on its exception alone - at
    # COVER_PICK the search refuses it, as it did before the exception
    # (and the PILGRIM's, 2026-12-12: the owner's "outside the hull")
    if set(PANNIER_COVER) != {"WREN", "PILGRIM"}:
        fails.append("PANNIER_COVER is the WREN's and the PILGRIM's exceptions alone: %s"
                     % sorted(PANNIER_COVER))
    for ci, ex in ((0, "WREN"), (4, "PILGRIM")):
        saved = PANNIER_COVER.pop(ex)
        try:
            if pannier_search(ALL_CLASSES[ci], pick_mask(ALL_CLASSES[ci])[0]) is not None:
                fails.append("red arm: the %s's PANNIER fits without its exception" % ex)
        finally:
            PANNIER_COVER[ex] = saved
    if [c[0] for c in ALL_CLASSES if PANNIER[c[0]] is None] != ["ATLAS"]:
        fails.append("the classes refusing a PANNIER: %s (want the ATLAS alone)"
                     % [c[0] for c in ALL_CLASSES if PANNIER[c[0]] is None])
    # red arm: a cell far outside the hull must be refused
    full = [(i, j) for j in range(4) for i in range(7)]
    if prove_mask(("KITE", "raider", (7, 4), 28, ""), full, "cga") is not None:
        fails.append("red arm: a full 7x4 hold over the KITE's claws was not refused")
    if prove_mask(("ATLAS", "atlas", (7, 4), 28, ""), full, "cga") is None:
        fails.append("the ATLAS's full 7x4 hold was refused")
    # determinism: the same outline twice
    if pixel_outline("wren", "cga") != pixel_outline("wren", "cga"):
        fails.append("outline not deterministic")
    if fails:
        for f in fails:
            print("rrshipart: FAIL", f)
        return 1
    print("rrshipart: selfcheck ok (%d hulls proved and in budget, %d class masks inside their outlines "
          "on 3 adapters; PANNIER's cells on %d of them)"
          % (len(names), len(ALL_CLASSES), sum(1 for v in PANNIER.values() if v)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("cmd", nargs="?", choices=("report", "outline", "sheets", "lineup", "holds"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=".")
    ap.add_argument("--adapter", action="append")
    ap.add_argument("--font", help="an 8x8 font (2KB, 256 glyphs) to label the cells")
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    if a.cmd in ("sheets", "lineup", "holds"):
        os.makedirs(a.out, exist_ok=True)
    allh = NEW
    if a.cmd == "report":
        print(report(a.names or (allh + EXISTING)))
    elif a.cmd == "outline":
        for c in ALL_CLASSES:
            if not a.names or c[0] in [n.upper() for n in a.names]:
                print(outline_text(c, a.adapter or ("cga", "herc", "planar16")))
    elif a.cmd == "sheets":
        for n in a.names or (allh + EXISTING):
            print("wrote", turnaround(n, a.out, a.adapter or ("cga", "herc", "planar16")))
    elif a.cmd == "lineup":
        print("wrote", lineup(a.names or ([c[1] for c in ALL_CLASSES] + ENEMIES), a.out))
    elif a.cmd == "holds":
        for p in holds_sheet(a.out, _font(a.font)):
            print("wrote", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
