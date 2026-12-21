#!/usr/bin/env python3
"""rrmodel.py - Regulus Run's model compiler and validator (COMBAT-PLAN 4.3-4.5, 4.11).

    python3 tools/rrmodel.py --selfcheck
    python3 tools/rrmodel.py build apps/regulus/models/*.rrm [--emit DIR] [--py FILE]
    python3 tools/rrmodel.py report apps/regulus/models/*.rrm
    python3 tools/rrmodel.py props --out build/rrgen/rrprops.bin    (the PROPS part,
                                                  every models/props/*.rrm; REGULUS-SPEC 11.6)
    python3 tools/rrmodel.py area --adapter cga -- DIR:DEG ...   (DIR = x,y,z; "--" lets a
                                                                  direction start with "-")

Standard library only. THIS FILE IS NORMATIVE for the model format, the
binary layout and the hull-order rule; the guest's R3D reads what it emits.

The source format (.rrm)
------------------------
One statement a line, `#` to end of line is a comment. Source axes are
x = starboard, y = UP, z = nose (right-handed). Coordinates are integers in
-15..15.

    model NAME
    hull NAME                   1..4 a model; each must be CONVEX
    hullm NAME                  the mirror image (x -> -x, .r <-> .l) of the
                                hull before it, faces, auto and paint included
    v NAME x y z                a vertex, attached to the current hull
    vm NAME x y z               NAME.r at (x,y,z) and NAME.l at (-x,y,z), x > 0
    use NAME ...                attach vertices already defined in this model
    f MAT a b c ...             a face, 3..6 vertices, COUNTER-CLOCKWISE seen
                                from outside (cross(b-a, c-a) points outward)
    fm MAT a b c ...            that face and its mirror (.r <-> .l)
    auto MAT                    the hull's faces are the convex hull of its
                                vertices (coplanar points merged into one face),
                                all of material MAT unless painted
    paint MAT a b c ...         the auto face containing these vertices is MAT
    paintm MAT a b c ...        ... and its mirror image too

A hull whose vertices are all coplanar is a FLAT hull (a double-sided panel):
give it its two faces explicitly, one each way round.

ONE MESH A MODEL (2026-12-13, RR_ABI 188, REGULUS-SPEC 11.6.6): the levels
of detail are gone - a model was three meshes (near, mid, far) picked by
range, and is now its one mesh at every range. `level near` is still read
(a no-op, so an old source compiles); `level mid` and `level far` are
REFUSED, so a mesh nothing would draw cannot be written.

Engine space (what is emitted)
------------------------------
x right, y DOWN, z nose: source y is negated and every face's vertex order is
reversed (a reflection), so an emitted face is still counter-clockwise from
outside by the right-hand rule, and a front face's projection walks
counter-clockwise ON SCREEN (next vertex = the LEFT chain from the top one).

Normals
-------
N = the Newell normal (exact integers). The CULL normal cn = N / gcd(N),
then, if any |component| > 15, cn = round_half_away(cn * 15 / max|cn|) reduced
by its gcd again. The SHADE normal sn = round_half_away(7 * N / |N|), each
component in -7..7, length 7 +- 1 (eight shades need no more: R3D's shade
tables are then 15 words an axis). At run time (rrrender.py):

    zt[i]   = basis[i].z >> 4                    (s2.14 -> s.10, arithmetic)
    visible = cn.x*zt[0] + cn.y*zt[1] + cn.z*zt[2] < 0

The compiler PROVES over PROOF_SAMPLES orientations (+ the 24 axis ones) that
this integer test agrees with the exact one whenever the face is more than
SLIVER off edge-on (|n_hat . view_z| >= SLIVER); a model that fails is refused.

Hull order
----------
Hulls are split recursively (a BSP over at most 4 hulls, so at most 3
planes); each split's plane is an integer normal pn (components <= 15) with
max over side A of pn.v <= min over side B of pn.v. At run time plane k gives
bit k = (pn.x*zt[0] + pn.y*zt[1] + pn.z*zt[2] < 0), meaning side B faces the
eye, and ORDER[bits] lists the hulls back to front.

The binary mesh layout (little-endian, offsets from the mesh record)
-------------------------------------------------------------------
    +0  db nverts, nfaces, nhulls, nplanes
    +4  db ext_x, ext_y, ext_z       max |coordinate| per axis (multiples needed)
    +7  db radius                    ceil(max |v|), lattice units
    +8  db npairs                    mirror pairs: vertices 0..2*npairs-1 are
                                     (x,y,z),(-x,y,z) pairs (mirror_pairs)
    +9  db cext                      max |component| of every cn and plane normal
    +10 nverts x (db x, y, z)        engine space, signed
        nplanes x (db x, y, z)       plane normals
        (1 << nplanes) x 4 db        hull order, back to front, 0FFh padded
        nhulls x (db first_face, nfaces_in_hull)
        faces, in hull order: db mat, nv, cn.x, cn.y, cn.z, sn.x, sn.y, sn.z,
                              nv x db vertex index
(Edges are not in the blob: R3D sets each up as a face walks it. Shared
edges were measured as a cache and as a per-object pass and lost both
ways - most walked edges have one visible face; R3D's r3_poly.)
The model blob: db 'RM', 2 (version: 1 was three levels), radius; then the
mesh record at +4 (BLOB_HDR).
"""
import argparse
import math
import os
import random
import struct
import sys
from math import gcd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T  # noqa: E402
import rrfac as F  # noqa: E402

LEVELS = ("near",)     # one mesh a model (RR_ABI 188): its name in reports
BUDGET = {"near": (24, 20)}    # faces, verts
BLOB_VER = 2           # the blob's version (1: three levels, until RR_ABI 188)
BLOB_HDR = 4           # 'RM', BLOB_VER, radius - then the mesh
MAX_HULLS = 4
MAX_EDGES = 32         # (a level's distinct edges: reported, and bounded)
LAT = 15
LAT_S = 7              # shade normals' length
SLIVER = 0.05          # |n_hat . z| below this is "edge-on": either answer is fine
PROOF_SAMPLES = 3000
PROOF_SEED = 0x5245    # 'RE'


class ModelError(Exception):
    pass


# ---------------------------------------------------------------- vectors

def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def newell(pts):
    n = [0, 0, 0]
    for i in range(len(pts)):
        c = cross(pts[i], pts[(i + 1) % len(pts)])
        n[0] += c[0]
        n[1] += c[1]
        n[2] += c[2]
    return tuple(n)


def vgcd(v):
    g = 0
    for c in v:
        g = gcd(g, abs(c))
    return g or 1


def reduce(v):
    g = vgcd(v)
    return tuple(c // g for c in v)


def cull_normal(N):
    cn = reduce(N)
    m = max(abs(c) for c in cn)
    if m > LAT:
        cn = reduce(tuple(T.rnd(c * LAT / m) for c in cn))
    return cn


def shade_normal(N):
    L = math.sqrt(dot(N, N))
    return tuple(T.rnd(LAT_S * c / L) for c in N)


# ---------------------------------------------------------------- parsing

def parse(text, path="<model>"):
    """Source text -> {'name', 'levels': {lev: {'verts': {name: (x,y,z) src},
    'hulls': [{'name', 'verts': [names], 'faces': [(mat, [names])], 'auto',
    'paint': [(mat, [names])]}]}}}"""
    m = {"name": None, "levels": {}, "path": path}
    lev = hull = None

    def err(ln, msg):
        raise ModelError("%s:%d: %s" % (path, ln, msg))

    def need_hull(ln):
        if hull is None:
            err(ln, "no current hull")

    def vertex(ln, name, xyz):
        if name in lev["verts"]:
            err(ln, "vertex %s defined twice" % name)
        for c in xyz:
            if not -LAT <= c <= LAT:
                err(ln, "coordinate %d outside -%d..%d" % (c, LAT, LAT))
        lev["verts"][name] = xyz
        hull["verts"].append(name)

    def mirror(n):
        if n.endswith(".r"):
            return n[:-2] + ".l"
        if n.endswith(".l"):
            return n[:-2] + ".r"
        return n

    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].split()
        if not line:
            continue
        k, a = line[0], line[1:]
        try:
            if k == "model":
                m["name"] = a[0]
            elif k == "level":
                if a[0] != "near" or lev is not None:
                    err(ln, "level %r: a model is ONE mesh (the levels of detail "
                            "went in RR_ABI 188, REGULUS-SPEC 11.6.6)" % a[0])
                lev = {"verts": {}, "hulls": []}
                m["levels"]["near"] = lev
                hull = None
            elif k == "hull":
                if lev is None:
                    lev = {"verts": {}, "hulls": []}
                    m["levels"]["near"] = lev
                hull = {"name": a[0], "verts": [], "faces": [], "auto": None, "paint": []}
                lev["hulls"].append(hull)
            elif k == "hullm":
                if hull is None:
                    err(ln, "hullm with no hull before it")
                prev = hull
                hull = {"name": a[0], "verts": [], "faces": [], "auto": prev["auto"], "paint": []}
                lev["hulls"].append(hull)
                for n in prev["verts"]:
                    mn = mirror(n)
                    if mn not in lev["verts"]:
                        if mn == n:
                            err(ln, "hullm: vertex %s has no .r/.l name" % n)
                        x, y, z = lev["verts"][n]
                        lev["verts"][mn] = (-x, y, z)
                    hull["verts"].append(mn)
                for mat, fn, fl in prev["faces"]:
                    hull["faces"].append((mat, [mirror(q) for q in reversed(fn)], fl))
                for mat, pn, pl in prev["paint"]:
                    hull["paint"].append((mat, [mirror(q) for q in pn], pl))
            elif k in ("v", "vm"):
                need_hull(ln)
                xyz = tuple(int(c) for c in a[1:4])
                if k == "v":
                    vertex(ln, a[0], xyz)
                else:
                    if xyz[0] <= 0:
                        err(ln, "vm needs x > 0")
                    vertex(ln, a[0] + ".r", xyz)
                    vertex(ln, a[0] + ".l", (-xyz[0], xyz[1], xyz[2]))
            elif k == "use":
                need_hull(ln)
                for n in a:
                    if n not in lev["verts"]:
                        err(ln, "unknown vertex %s" % n)
                    hull["verts"].append(n)
            elif k in ("f", "fm"):
                need_hull(ln)
                hull["faces"].append((a[0], a[1:], ln))
                if k == "fm":
                    hull["faces"].append((a[0], [mirror(n) for n in reversed(a[1:])], ln))
            elif k == "auto":
                need_hull(ln)
                hull["auto"] = a[0]
            elif k in ("paint", "paintm"):
                need_hull(ln)
                hull["paint"].append((a[0], a[1:], ln))
                if k == "paintm":
                    hull["paint"].append((a[0], [mirror(n) for n in a[1:]], ln))
            else:
                err(ln, "unknown statement %r" % k)
        except (IndexError, ValueError):
            err(ln, "malformed %r" % raw.strip())
    if not m["name"]:
        raise ModelError("%s: no model statement" % path)
    if "near" not in m["levels"]:
        raise ModelError("%s: no hull" % path)
    return m


# ---------------------------------------------------------------- convex hull

def convex_faces(pts):
    """Faces of the convex hull of integer points (engine space), each a list
    of point indices, counter-clockwise from outside, coplanar points merged
    and collinear ones dropped. Deterministic."""
    n = len(pts)
    faces = []
    seen = set()
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                N = cross(sub(pts[j], pts[i]), sub(pts[k], pts[i]))
                if N == (0, 0, 0):
                    continue
                d0 = dot(N, pts[i])
                side = [dot(N, p) - d0 for p in pts]
                if all(s <= 0 for s in side):
                    pass
                elif all(s >= 0 for s in side):
                    N = (-N[0], -N[1], -N[2])
                else:
                    continue
                key = reduce(N)
                if key in seen:
                    continue
                seen.add(key)
                on = [q for q in range(n) if dot(N, sub(pts[q], pts[i])) == 0]
                faces.append(_order_polygon(pts, on, N))
    return faces


def _order_polygon(pts, idx, N):
    """2D convex hull of coplanar points idx around normal N, CCW about N,
    collinear points dropped, starting from the lowest index."""
    # gift wrap in 3D using the normal for orientation
    start = min(idx, key=lambda q: (pts[q], q))
    hull = [start]
    cur = start
    while True:
        cand = None
        for q in idx:
            if q == cur:
                continue
            if cand is None:
                cand = q
                continue
            c = dot(cross(sub(pts[cand], pts[cur]), sub(pts[q], pts[cur])), N)
            if c < 0 or (c == 0 and dot(sub(pts[q], pts[cur]), sub(pts[q], pts[cur])) >
                         dot(sub(pts[cand], pts[cur]), sub(pts[cand], pts[cur]))):
                cand = q
        # cand is the most clockwise; we want CCW: walk the other way
        if cand == start:
            break
        hull.append(cand)
        cur = cand
        if len(hull) > len(idx):
            raise ModelError("polygon ordering failed")
    # The walk above picks the point with every other point to its LEFT about
    # N... verify orientation and flip if needed.
    if dot(newell([pts[q] for q in hull]), N) < 0:
        hull = [hull[0]] + hull[:0:-1]
    s = hull.index(min(hull))
    return hull[s:] + hull[:s]


# ---------------------------------------------------------------- compile

def _eng(p):
    return (p[0], -p[1], p[2])


def compile_level(src, lvname, path):
    names = list(src["verts"].keys())
    vidx = {n: i for i, n in enumerate(names)}
    verts = [_eng(src["verts"][n]) for n in names]
    hulls = []
    faces = []
    for h in src["hulls"]:
        hverts = sorted(set(vidx[n] for n in h["verts"]))
        hf = []
        if h["auto"]:
            if h["faces"]:
                raise ModelError("%s: %s hull %s mixes auto and f" % (path, lvname, h["name"]))
            pts = [verts[i] for i in hverts]
            for poly in convex_faces(pts):
                hf.append([h["auto"], [hverts[q] for q in poly], 0])
            for mat, pn, ln in h["paint"]:
                want = set()
                for n in pn:
                    if n not in vidx:
                        raise ModelError("%s:%d: unknown vertex %s" % (path, ln, n))
                    want.add(vidx[n])
                hit = [f for f in hf if want <= set(f[1])]
                if len(hit) != 1:
                    raise ModelError("%s:%d: paint %s matches %d faces of hull %s"
                                     % (path, ln, " ".join(pn), len(hit), h["name"]))
                hit[0][0] = mat
        else:
            for mat, fn, ln in h["faces"]:
                for n in fn:
                    if n not in vidx:
                        raise ModelError("%s:%d: unknown vertex %s" % (path, ln, n))
                # the reflection y -> -y reverses winding; keep the first vertex
                idx = [vidx[n] for n in fn]
                hf.append([mat, [idx[0]] + idx[:0:-1], ln])
                for i in idx:
                    if i not in hverts:
                        hverts.append(i)
        hverts = sorted(set(hverts))
        hp = [verts[i] for i in hverts]
        flat = all(dot(cross(sub(hp[1], hp[0]), sub(hp[2], hp[0])), sub(p, hp[0])) == 0
                   for p in hp) if len(hp) >= 3 else True
        first = len(faces)
        for mat, idx, ln in hf:
            where = "%s:%s: %s hull %s face %s" % (path, ln, lvname, h["name"],
                                                    " ".join(names[i] for i in idx))
            if mat not in T.MAT:
                raise ModelError("%s: unknown material %s" % (where, mat))
            if not 3 <= len(idx) <= 6:
                raise ModelError("%s: %d vertices (3..6)" % (where, len(idx)))
            if len(set(idx)) != len(idx):
                raise ModelError("%s: repeated vertex" % where)
            P = [verts[i] for i in idx]
            N = newell(P)
            if N == (0, 0, 0):
                raise ModelError("%s: degenerate" % where)
            for p in P:
                if dot(N, sub(p, P[0])) != 0:
                    raise ModelError("%s: not planar" % where)
            for i in range(len(P)):
                c = cross(sub(P[(i + 1) % len(P)], P[i]), sub(P[(i + 2) % len(P)], P[(i + 1) % len(P)]))
                if dot(c, N) <= 0:
                    raise ModelError("%s: polygon not strictly convex at vertex %s"
                                     % (where, names[idx[(i + 1) % len(P)]]))
            if not flat:
                sides = [dot(N, sub(p, P[0])) for p in hp]
                if max(sides) > 0:
                    if min(sides) < 0:
                        raise ModelError("%s: hull %s is not convex here" % (where, h["name"]))
                    raise ModelError("%s: winding is inward; list it the other way round"
                                     % where)
            faces.append(dict(mat=T.MAT[mat], matname=mat, idx=idx, N=N,
                              cn=cull_normal(N), sn=shade_normal(N), hull=len(hulls)))
        hulls.append(dict(name=h["name"], verts=hverts, first=first,
                          count=len(faces) - first, flat=flat))
    nf, nv = len(faces), len(verts)
    bf, bv = BUDGET[lvname]
    if nf > bf or nv > bv:
        raise ModelError("%s: level %s has %d faces / %d vertices, budget %d / %d"
                         % (path, lvname, nf, nv, bf, bv))
    if not 1 <= len(hulls) <= MAX_HULLS:
        raise ModelError("%s: level %s has %d hulls (1..%d)" % (path, lvname, len(hulls), MAX_HULLS))
    used = set(i for f in faces for i in f["idx"])
    if used != set(range(nv)):
        raise ModelError("%s: level %s has unused vertices %s" % (
            path, lvname, [names[i] for i in range(nv) if i not in used]))
    planes, order = hull_order(hulls, verts, faces, path, lvname)
    ext = tuple(max(abs(v[a]) for v in verts) for a in range(3))
    radius = int(math.ceil(math.sqrt(max(dot(v, v) for v in verts))))
    edges = {}
    elist = []
    for f in faces:
        n = len(f["idx"])
        f["eid"] = []
        for k in range(n):
            a, b = f["idx"][k], f["idx"][(k + 1) % n]
            key = frozenset((a, b))
            if key not in edges:
                edges[key] = len(edges)
                elist.append((a, b))
            f["eid"].append(edges[key])
    if len(edges) > MAX_EDGES:
        raise ModelError("%s: level %s has %d edges (at most %d)" % (path, lvname, len(edges), MAX_EDGES))
    cext = max(abs(c) for v in [f["cn"] for f in faces] + list(planes) for c in v)
    return mirror_pairs(dict(name=lvname, names=names, verts=verts, faces=faces, hulls=hulls,
                             planes=planes, order=order, ext=ext, radius=radius,
                             nedges=len(edges), cext=cext, edges=elist))


def mirror_pairs(L):
    """The vertices renumbered: the MIRROR PAIRS first - (x, y, z) followed
    by (-x, y, z), x != 0 - then the rest in their order; npairs (header byte
    8) counts the pairs. A pair shares its y and z lattice steps, so R3D's
    vertex loop sums their y and z multiples once (r3_xform, REGULUS-SPEC
    11.3). Only the NUMBERING moves: every face keeps its corners in their
    order from the same first one, every hull and edge its vertices, so
    nothing drawn can tell."""
    V = L["verts"]
    used, pairs = set(), []
    for i, v in enumerate(V):
        if i in used or v[0] == 0:
            continue
        for j in range(i + 1, len(V)):
            if j not in used and V[j] == (-v[0], v[1], v[2]):
                used |= {i, j}
                pairs.append((i, j))
                break
    new = [i for pr in pairs for i in pr] + [i for i in range(len(V)) if i not in used]
    rn = {o: n for n, o in enumerate(new)}
    L["verts"] = [V[o] for o in new]
    L["names"] = [L["names"][o] for o in new]
    for f in L["faces"]:
        f["idx"] = [rn[i] for i in f["idx"]]
    for h in L["hulls"]:
        h["verts"] = sorted(rn[i] for i in h["verts"])
    L["edges"] = [(rn[a], rn[b]) for a, b in L["edges"]]
    L["npairs"] = len(pairs)
    return L


# ---------------------------------------------------------------- hull order

def _candidates(levelfaces):
    out = []
    seen = set()
    for f in levelfaces:
        n = reduce(f["N"])
        if max(abs(c) for c in n) <= LAT:
            for s in (n, tuple(-c for c in n)):
                if s not in seen:
                    seen.add(s)
                    out.append(s)
    R = range(-6, 7)
    for x in R:
        for y in R:
            for z in R:
                v = (x, y, z)
                if v != (0, 0, 0) and vgcd(v) == 1 and v not in seen:
                    seen.add(v)
                    out.append(v)
    return out


def _separates(n, A, B, verts):
    """True if pn.v over A's vertices <= over B's (B on the + side) - and
    not the DEGENERATE plane that holds every vertex of both (coplanar flat
    hulls, a flat far level: it says nothing about which is nearer, and
    t_regulus_model's second reader rightly refuses an order it justified;
    found on the lanegate's far level, Wave N7)."""
    a = [dot(n, verts[i]) for i in A]
    b = [dot(n, verts[i]) for i in B]
    return max(a) <= min(b) and not (min(a) == max(a) == min(b) == max(b))


def hull_order(hulls, verts, allfaces, path, lvname):
    cands = None

    def hv(group):
        s = set()
        for h in group:
            s.update(hulls[h]["verts"])
        return s

    planes = []

    def split(group):
        nonlocal cands
        if len(group) == 1:
            return ("leaf", group[0])
        if cands is None:
            cands = _candidates(allfaces)
        best = None
        for mask in range(1, 1 << len(group)):
            if mask & 1 == 0:     # canonical: side A holds group[0]
                continue
            A = [group[i] for i in range(len(group)) if mask >> i & 1]
            B = [group[i] for i in range(len(group)) if not mask >> i & 1]
            if not B:
                continue
            va, vb = hv(A), hv(B)
            for n in cands:
                if _separates(n, va, vb, verts):
                    key = (abs(len(A) - len(B)), cands.index(n), mask)
                    if best is None or key < best[0]:
                        best = (key, A, B, n)
                    break
        if best is None:
            raise ModelError("%s: level %s: hulls %s cannot be separated by a plane"
                             % (path, lvname, [hulls[h]["name"] for h in group]))
        _, A, B, n = best
        k = len(planes)
        planes.append(n)
        return ("node", k, split(A), split(B))

    tree = split(list(range(len(hulls))))
    order = []
    for bits in range(1 << len(planes)):
        def walk(t):
            if t[0] == "leaf":
                return [t[1]]
            _, k, a, b = t
            # bit set: side B (+) faces the eye, so A is drawn first
            return walk(a) + walk(b) if bits >> k & 1 else walk(b) + walk(a)
        order.append(walk(tree))
    return planes, order


# ---------------------------------------------------------------- the proof

def _rot_samples():
    rng = random.Random(PROOF_SEED)
    mats = []
    # 24 axis-aligned rotations
    perms = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
    for p in perms:
        for sx in (1, -1):
            for sy in (1, -1):
                for sz in (1, -1):
                    M = [[0.0] * 3 for _ in range(3)]
                    M[0][p[0]], M[1][p[1]], M[2][p[2]] = sx, sy, sz
                    det = (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
                           - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                           + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))
                    if det > 0:
                        mats.append(M)
    for _ in range(PROOF_SAMPLES):
        q = [rng.gauss(0, 1) for _ in range(4)]
        L = math.sqrt(sum(c * c for c in q))
        w, x, y, z = (c / L for c in q)
        mats.append([[1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
                     [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
                     [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]])
    return mats


_SAMPLES = None


def basis_s214(M):
    return [tuple(T.rnd(c * 16384) for c in row) for row in M]


def zt_of(B):
    return (B[0][2] >> 4, B[1][2] >> 4, B[2][2] >> 4)


def prove(level, path):
    """Check the integer cull and plane tests against the exact ones."""
    global _SAMPLES
    if _SAMPLES is None:
        _SAMPLES = [(M, zt_of(basis_s214(M))) for M in _rot_samples()]
    tests = [("face %d" % i, f["N"], f["cn"]) for i, f in enumerate(level["faces"])]
    tests += [("plane %d" % i, p, p) for i, p in enumerate(level["planes"])]
    worst = 0.0
    for label, N, cn in tests:
        L = math.sqrt(dot(N, N))
        for M, zt in _SAMPLES:
            ez = (N[0] * M[0][2] + N[1] * M[1][2] + N[2] * M[2][2]) / L
            it = cn[0] * zt[0] + cn[1] * zt[1] + cn[2] * zt[2]
            if (ez < 0) != (it < 0):
                if abs(ez) >= SLIVER:
                    raise ModelError("%s: level %s %s: quantised cull %s disagrees with the "
                                     "exact one %.4f off edge-on (normal %s -> %s)"
                                     % (path, level["name"], label, it, ez, N, cn))
                worst = max(worst, abs(ez))
    check_order(level, path)
    return worst


# ---------------------------------------------------------------- the order, seen

ORDER_EPS = 1e-6       # lattice units: projections that only touch do not overlap


def _hull2d(pts):
    """2D convex hull (monotone chain), counter-clockwise, no collinear points."""
    pts = sorted(set(pts))
    if len(pts) <= 2:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lo, hi = half(pts), half(reversed(pts))
    return lo[:-1] + hi[:-1]


def _overlap2d(A, B):
    """True when two convex 2D point sets' hulls overlap with positive area
    (separating-axis test over both hulls' edge normals)."""
    ha, hb = _hull2d(A), _hull2d(B)
    if len(ha) < 3 or len(hb) < 3:
        return False                # a hull seen edge-on covers nothing
    for h in (ha, hb):
        for i in range(len(h)):
            ex, ey = h[(i + 1) % len(h)][0] - h[i][0], h[(i + 1) % len(h)][1] - h[i][1]
            ax, ay = -ey, ex
            pa = [ax * p[0] + ay * p[1] for p in ha]
            pb = [ax * p[0] + ay * p[1] for p in hb]
            L = math.sqrt(ax * ax + ay * ay)
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= ORDER_EPS * L:
                return False
    return True


def check_order(level, path):
    """The hull-order table SEEN: over the proof's orientations, the row R3D
    picks (the integer plane bits, exactly as at run time) must never draw a
    hull before one that lies BEHIND it where their pictures overlap.
    Independent of the BSP that built the table: for each pair of hulls a
    plane that separates the two alone is searched afresh, and the one on
    its far side (exact view direction) must be drawn first. A pair whose
    plane is within SLIVER of edge-on is not judged (either order is right
    there to within a sliver). Refuses a wrong table (ModelError)."""
    hulls, V, P = level["hulls"], level["verts"], level["planes"]
    nh = len(hulls)
    if nh < 2:
        return
    hv = []
    for h in hulls:
        s = set()
        for f in level["faces"][h["first"]:h["first"] + h["count"]]:
            s.update(f["idx"])
        hv.append(sorted(s))
    cands = _candidates(level["faces"])
    sep = {}
    for a in range(nh):
        for b in range(nh):
            if a == b:
                continue
            for n in cands:
                if _separates(n, hv[a], hv[b], V):      # b on n's + side
                    sep[a, b] = n
                    break
            else:
                raise ModelError("%s: level %s: hulls %d and %d have no separating plane"
                                 % (path, level["name"], a, b))
    for M, zt in _SAMPLES:
        bits = 0
        for k, p in enumerate(P):
            if p[0] * zt[0] + p[1] * zt[1] + p[2] * zt[2] < 0:
                bits |= 1 << k
        row = level["order"][bits]
        if sorted(row) != list(range(nh)):
            raise ModelError("%s: level %s: order[%d] = %s is not a permutation"
                             % (path, level["name"], bits, row))
        d = (M[0][2], M[1][2], M[2][2])
        sx, sy = (M[0][0], M[1][0], M[2][0]), (M[0][1], M[1][1], M[2][1])
        proj = [[(dot(V[i], sx), dot(V[i], sy)) for i in hv[h]] for h in range(nh)]
        for x in range(nh):
            for y in range(x + 1, nh):
                a, b = row[x], row[y]                   # a drawn before b
                n = sep[a, b]
                nd = dot(n, d) / math.sqrt(dot(n, n))
                if nd >= SLIVER and _overlap2d(proj[a], proj[b]):
                    raise ModelError("%s: level %s: order[%d] = %s draws hull %s before hull %s, "
                                     "which is behind it (seen along %s)"
                                     % (path, level["name"], bits, row, hulls[a]["name"],
                                        hulls[b]["name"], tuple(round(c, 3) for c in d)))


# ---------------------------------------------------------------- model

def compile_source(text, path="<model>", proof=True):
    """-> dict(name, path, levels, radius): `levels` is a list of ONE mesh
    (RR_ABI 188: no levels of detail - the list kept so a reader's
    m["levels"][0] stands)"""
    src = parse(text, path)
    L = compile_level(src["levels"]["near"], "near", path)
    if proof:
        L["proof_worst"] = prove(L, path)
    return dict(name=src["name"], path=path, levels=[L], radius=L["radius"])


def compile_file(path, proof=True):
    with open(path) as f:
        return compile_source(f.read(), path, proof)


def level_bytes(L):
    b = bytearray()
    b += bytes([len(L["verts"]), len(L["faces"]), len(L["hulls"]), len(L["planes"])])
    b += bytes(L["ext"]) + bytes([L["radius"], L.get("npairs", 0), L["cext"]])
    for v in L["verts"]:
        b += bytes(c & 255 for c in v)
    for p in L["planes"]:
        b += bytes(c & 255 for c in p)
    for o in L["order"]:
        b += bytes(o + [255] * (4 - len(o)))
    for h in L["hulls"]:
        b += bytes([h["first"], h["count"]])
    for f in L["faces"]:
        b += bytes([f["mat"], len(f["idx"])] + [c & 255 for c in f["cn"]]
                   + [c & 255 for c in f["sn"]] + f["idx"])
    return bytes(b)


def model_bytes(m):
    """The blob: 'RM', BLOB_VER, radius, then the one mesh (RR_ABI 188)."""
    assert len(m["levels"]) == 1
    return b"RM" + bytes([BLOB_VER, m["radius"]]) + level_bytes(m["levels"][0])


# ---------------------------------------------------------------- the PROPS part
# Model ids 0..15 are R3D's own (RRMDL_*, in its image); 16 up are PROPS
# (REGULUS-NAV-PLAN 9.5, REGULUS-SPEC 11.6): every .rrm under
# apps/regulus/models/props/, compiled and proved like a built-in, packed
# into ONE part with a directory in front, which the spine reads at the door
# into MODELS at RRP_OFF. R3D copies one blob at a time into its GUEST SLOT
# and converts it there. The ids are docs/plans/completed/REGULUS-PROPS.md's
# catalogue and are FIXED: a system record names a prop by id.
PROP_FIRST = 16
PROP_IDS = {16: "rock1", 17: "lanegate", 18: "beacon", 19: "rock2", 20: "rock3",
            21: "wreck", 22: "hub", 23: "spindle", 24: "refinery", 25: "bastion",
            26: "freighter", 27: "lancer", 28: "corvette", 29: "pod",
            # THE SHIPS (REGULUS-SPEC 11.6.1, RR_ABI 58): the hulls of
            # apps/regulus/models/ships/ (REGULUS-SHIPS-ART), ids 30 up -
            # the player classes' own hulls, then the three enemy-only ones
            30: "wren", 31: "pilgrim", 32: "atlas", 33: "lantern", 34: "magpie",
            35: "cutter", 36: "picket", 37: "frigate",
            # THE FACTION HULLS (REGULUS-SPEC 11.6.2): REGULUS-FACTION-SHIPS'
            # eleven, promoted from models/proto/ - military, then civil
            38: "bigbox", 39: "prowler", 40: "warden", 41: "jalopy", 42: "talon",
            43: "dropvan", 44: "mattock", 45: "skip", 46: "jerrycan", 47: "liner",
            48: "bulker",
            # THE SKY'S LOCAL THINGS (REGULUS-SPEC 17.1.2, RR_ABI 100): props
            # again, past the hulls - a comet's nucleus, then the three
            # derelicts by a wreck's variant (rrgal.DERELICT_MODEL)
            49: "comet", 50: "dwarship", 51: "dfreight", 52: "dsection"}
SHIP_FIRST = 30         # ...from here the files are models/ships/'s, not props/'s,
SHIP_END = 49           # ...to here: props/'s again (17.1.2)


def is_ship(i):
    """A prop id that is a ship hull (models/ships/)."""
    return SHIP_FIRST <= i < SHIP_END
PROP_CLASSES = ("station", "gate", "rock", "ship", "small")    # RRPC_* 0..4
PROP_GUEST = 352        # R3D's guest slot (RRP_GUEST): a blob's bytes at most (720 until RR_ABI 188's one mesh a model, 1024 until the size pass)
PROP_HDR = 8            # 'RRP', 1, dw size, db count, db first id
PROP_ROW = 8            # dw offset, dw length, db class, db radius, dw bump
PROP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps",
                        "regulus", "models", "props")
SHIP_DIR = os.path.join(os.path.dirname(PROP_DIR), "ships")
assert sorted(PROP_IDS) == list(range(PROP_FIRST, PROP_FIRST + len(PROP_IDS)))
# THE EMPTY ROWS (plans/completed/REGULUS-SHARED-RAM-PLAN.md P1, REGULUS-SPEC 11.6):
# an id whose model R3D carries in its own image has a directory row of
# length 0 in the PROPS - the ids stay fixed and contiguous, the bytes are
# held once. The pod (29) is RRMDL_POD 4 since RR_ABI 73; nothing generated
# names 29 (`refuse_empty`), and an id naming it draws nothing
PROP_EMPTY = (29,)


def refuse_empty(ids, who):
    """ModelError when any model id in IDS is an empty PROPS row (P1): a
    system record naming one would draw nothing."""
    bad = sorted(set(ids) & set(PROP_EMPTY))
    if bad:
        raise ModelError("%s names prop %s, an empty PROPS row (R3D's own model: "
                         "name its RRMDL_* id)" % (who, ", ".join(map(str, bad))))


# THE LIVERIES (REGULUS-SPEC 11.6.3): one hull, several factions - a
# livery is a few (from, to) MATERIAL pairs applied to a model's faces when
# R3D converts it into its guest slot (r3_gload, at a load: nothing a
# frame). Livery k (1..) is faction k's - tools/rrfac.py's ids, THE
# faction table - so a spawn's livery is its faction id, and
# LIVERY_FACTIONS is rrfac's words in id order; 0 is the hull as authored. Each is at most LIV_PAIRS pairs; the
# PROPS part carries them as a TRAILER (props_part). Each follows its
# faction's colour in rrfac (the portrait ground's role: MERIDIAN orange,
# GORSE yellow, SCALLYWAGS violet, THE FEDS steel, THE ORG green, THE KLANG
# red), then the pair that keeps the liveries furthest apart on CGA and
# Hercules (REGULUS-SPEC 11.6.3's measure, RR_SIMVER 44): never `hull`
# (CGA's white).
LIV_PAIRS = 4
LIVERIES = {
    # saffron and gold on steel: the trims to the engines' glow, the dark
    # panels to steel
    F.F_MER: (("red", "glow"), ("violet", "glow"), ("green", "glow"), ("dark", "steel")),
    # hazard yellow and company green: red and the glass to glow (on
    # Hercules the glow's scanlines read as a hazard stripe), violet and
    # the steel to green (the steel apart from MERIDIAN's on CGA)
    F.F_GOR: (("red", "glow"), ("violet", "green"), ("glass", "glow"), ("steel", "green")),
    # the union's purple: every trim and the steel to violet, glass dark
    # (red until RR_SIMVER 44: THE KLANG's solid magenta on CGA)
    F.F_SCW: (("red", "violet"), ("green", "violet"), ("steel", "violet"), ("glass", "dark")),
    # the toll authority's blue steel: the trims to glass (steel to cyan -
    # rrfac's CGA cyan), the steel to dust (violet until RR_SIMVER 44)
    F.F_FED: (("red", "glass"), ("violet", "glass"), ("green", "glass"), ("steel", "dust")),
    # green on black, the price-tag orange: red and violet to green, steel
    # to dark, glass to glow
    F.F_ORG: (("red", "green"), ("violet", "green"), ("steel", "dark"), ("glass", "glow")),
    # blood red and the forge's glow: every trim and the steel to red, the
    # glass to glow (dark until RR_SIMVER 44: apart from SCALLYWAGS on
    # Hercules, where red and violet are one tone)
    F.F_KLA: (("violet", "red"), ("green", "red"), ("steel", "red"), ("glass", "glow")),
}
assert sorted(LIVERIES) == list(range(1, F.F_N)), "a livery a faction, rrfac's ids"
LIVERY_FACTIONS = tuple(F.FACTIONS[i]['word'] for i in range(1, F.F_N))


def livery_map(k):
    """Livery k -> the material map (a list of NMAT) R3D's conversion applies:
    0 or a livery past the table is the identity (R3D draws it as authored)."""
    mp = list(range(T.NMAT))
    if 0 < k <= len(LIVERY_FACTIONS):
        for a, b in LIVERIES[k]:
            mp[T.MAT[a]] = T.MAT[b]
    return mp


def livery_trailer():
    """The PROPS part's trailer: LIV_PAIRS x (db from, db to) a livery, unused
    pairs 0FFh 0FFh, in livery order, then db the count (the part's last byte)."""
    b = bytearray()
    for f in range(1, len(LIVERY_FACTIONS) + 1):
        pr = LIVERIES[f]
        assert len(pr) <= LIV_PAIRS and len({a for a, _ in pr}) == len(pr), f
        for a, c in pr:
            assert a != c and c != "hull", (f, a, c)
            b += bytes((T.MAT[a], T.MAT[c]))
        b += b"\xff\xff" * (LIV_PAIRS - len(pr))
    return bytes(b) + bytes((len(LIVERY_FACTIONS),))


def prop_path(name):
    """A prop's source: models/ships/ for a ship hull (SHIP_FIRST up), else
    models/props/."""
    ships = [PROP_IDS[i] for i in PROP_IDS if is_ship(i)]
    return os.path.join(SHIP_DIR if name in ships else PROP_DIR, name + ".rrm")


def prop_class(path):
    """A prop's catalogue line, '# prop: CLASS KIND STYLE | role' -> CLASS;
    a hull of models/ships/ (its '# ship:' line) is a SHIP."""
    if os.path.dirname(os.path.abspath(path)) == os.path.abspath(SHIP_DIR):
        return "ship"
    for line in open(path):
        if line.startswith("# prop:"):
            c = line[7:].split()[0]
            if c not in PROP_CLASSES:
                raise ModelError("%s: class %r is not one of %s" % (path, c, PROP_CLASSES))
            return c
    raise ModelError("%s: no '# prop:' catalogue line" % path)


# THE BUMPS KEPT (RR_ABI 188, REGULUS-SPEC 11.6.6): three props' radius was a
# mid or far mesh's, a lattice unit past the near one's - the simulation's
# MODEL_BUMP (rrsim) was pinned off it, and a bump is the SIM's (RR_SIMVER),
# so with the levels gone these keep the radius their bump was made from
BUMP_RADIUS = {"rock3": 13, "atlas": 20, "jerrycan": 16}


def prop_bump(radius):
    """The suggested sphere bump, hu: LOCAL_BUMP's station value (300) scaled
    by the model's lattice radius against the built-in station's (17) - all
    meet the size curve's ceiling at 150 m (docs/plans/completed/REGULUS-PROPS.md)."""
    return int(300 * radius / 17 / 10 + 0.5) * 10


def pack_blob(b):
    """A prop's blob as the PROPS part keeps it (REGULUS-SPEC 11.6.5, the size
    pass): os88lz's LZB stream of model_bytes, which R3D's r3_gload unpacks
    into its guest slot through the spine's rr_unlzb (RRSV_UNLZB)"""
    import os88lz
    z = os88lz.compress(b, os88lz.LZB)
    assert os88lz.decompress(z, os88lz.LZB, len(b)) == b
    return z


def unpack_blob(z):
    """pack_blob's inverse: the model's bytes, read the way rr_unlzb reads
    (os88lz's reference decoder, no length but the stream's own)"""
    import os88lz as L
    r = L._BitIn(z)
    r.p, end = L._tail_bounds(z)
    out = bytearray()
    while r.p < end:
        if r.bit() == 0:
            out.append(r.byte())
        else:
            ml = r.gamma()
            off = ((r.gamma() - 2) << 8) | r.byte()
            if off == 0 or off > len(out) or len(out) + ml > PROP_GUEST:
                raise ModelError("a PROPS blob's stream is bad (offset %d, length %d)"
                                 % (off, ml))
            for k in range(ml):
                out.append(out[len(out) - off])
    if r.p > end:
        raise ModelError("a PROPS blob's stream runs past its tail")
    return bytes(out + z[end:])


def props_part(prop_dir=PROP_DIR, bumps=None):
    """The PROPS part's bytes (REGULUS-SPEC 11.6), and the per-id summary.
    bumps: id -> the simulation's bump word (rrsim.MODEL_BUMP: the sim owns
    it; the directory carries a copy for a generator and a reader)."""
    if bumps is None:
        import rrsim
        bumps = rrsim.MODEL_BUMP
    found = sorted(fn[:-4] for fn in os.listdir(prop_dir) if fn.endswith(".rrm"))
    want = sorted(PROP_IDS[i] for i in PROP_IDS if not is_ship(i))
    if found != want:
        raise ModelError("props: %s holds %s, PROP_IDS names %s"
                         % (prop_dir, found, want))
    ids = sorted(PROP_IDS)
    rows, blobs, info = [], [], []
    off = PROP_HDR + PROP_ROW * len(ids)
    for i in ids:
        path = os.path.join(prop_dir, PROP_IDS[i] + ".rrm") if not is_ship(i) \
            else prop_path(PROP_IDS[i])
        m = compile_file(path)
        b = model_bytes(m)
        if len(b) > PROP_GUEST:
            raise ModelError("%s: %d bytes, over R3D's %d-byte guest slot"
                             % (path, len(b), PROP_GUEST))
        c = PROP_CLASSES.index(prop_class(path))
        bump = bumps[i]
        if i in PROP_EMPTY:
            b = b""                     # (P1: R3D's own - the row, no blob)
        else:
            b = pack_blob(b)            # (11.6.5: kept PACKED, unpacked at a load)
        rows.append(struct.pack("<HHBBH", off, len(b), c, m["radius"], bump))
        blobs.append(b)
        info.append((i, PROP_IDS[i], PROP_CLASSES[c], m["radius"], bump, len(b), off))
        off += len(b)
    liv = livery_trailer()
    head = b"RRP\x01" + struct.pack("<HBB", off + len(liv), len(ids), PROP_FIRST)
    part = head + b"".join(rows) + b"".join(blobs) + liv
    assert len(part) == off + len(liv)
    return part, info


def emit_nasm(models, path):
    L = ["; GENERATED by tools/rrmodel.py - do not edit.", ""]
    for m in models:
        L.append("; %s: %s" % (m["name"], ", ".join(
            "%s %d faces %d verts" % (lv["name"], len(lv["faces"]), len(lv["verts"]))
            for lv in m["levels"])))
        L.append("rrmdl_%s:" % m["name"])
        b = model_bytes(m)
        for i in range(0, len(b), 16):
            L.append("    db " + ", ".join("0x%02X" % c for c in b[i:i + 16]))
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


def emit_py(models, path):
    keep = ("name", "verts", "planes", "order", "ext", "radius", "cext")
    data = {}
    for m in models:
        data[m["name"]] = dict(radius=m["radius"], levels=[
            dict({k: L[k] for k in keep},
                 hulls=[dict(first=h["first"], count=h["count"]) for h in L["hulls"]],
                 faces=[dict(mat=f["mat"], idx=f["idx"], cn=f["cn"], sn=f["sn"]) for f in L["faces"]])
            for L in m["levels"]])
    with open(path, "w") as f:
        f.write("# GENERATED by tools/rrmodel.py - do not edit.\nMODELS = %r\n" % data)


def report(m):
    out = ["%s (%s), radius %d" % (m["name"], m["path"], m["radius"])]
    for L in m["levels"]:
        bf, bv = BUDGET[L["name"]]
        out.append("  %-4s %2d/%2d faces %2d/%2d verts %d hulls %d planes %2d edges ext %s cext %d  "
                   "%d bytes  worst sliver %.3f" % (L["name"], len(L["faces"]), bf, len(L["verts"]), bv,
                                          len(L["hulls"]), len(L["planes"]), L["nedges"], L["ext"], L["cext"],
                                          len(level_bytes(L)), L.get("proof_worst", 0)))
    return "\n".join(out)


# ---------------------------------------------------------------- area check

def circumscribed_half_angle(geom):
    tx = geom["w"] * 8 / geom["fx16"]
    ty = geom["h"] * 8 / geom["fy16"]
    return math.atan(math.sqrt(tx * tx + ty * ty))


def area_check(bodies, cone_half):
    """bodies: [(direction (x,y,z), angular radius in radians)], up to four.
    Refuses (ModelError) a set where any pair could be in view together under
    any roll: separation must exceed the view cone's full apex angle (2 x the
    circumscribed half-angle) plus both radii."""
    if not 1 <= len(bodies) <= 4:
        raise ModelError("an area holds 1..4 backdrops, not %d" % len(bodies))
    worst = None
    for i in range(len(bodies)):
        for j in range(i + 1, len(bodies)):
            (a, ra), (b, rb) = bodies[i], bodies[j]
            ca = dot(a, b) / math.sqrt(dot(a, a) * dot(b, b))
            sep = math.acos(max(-1.0, min(1.0, ca)))
            need = 2 * cone_half + ra + rb
            margin = sep - need
            if worst is None or margin < worst[0]:
                worst = (margin, i, j)
            if margin <= 0:
                raise ModelError("backdrops %d and %d are %.1f deg apart; need more than %.1f"
                                 % (i, j, math.degrees(sep), math.degrees(need)))
    return worst


# ---------------------------------------------------------------- selfcheck

def selfcheck():
    import time
    t0 = time.time()
    tet = """
model t
hull a
v a 0 0 9
v b -6 -4 -5
v c 6 -4 -5
v d 0 6 -5
f hull a b c
f hull a c d
f hull a d b
f dark b d c
hull w
v w1 7 -4 -5
v w2 14 -4 -5
v w3 7 -4 3
f red w1 w2 w3
f red w1 w3 w2
"""
    m = compile_source(tet, "<tet>")
    near = m["levels"][0]
    assert len(m["levels"]) == 1
    assert len(near["faces"]) == 6 and len(near["planes"]) == 1 and len(near["hulls"]) == 2
    # ONE mesh a model (RR_ABI 188): `level near` is read, a second level refused
    assert model_bytes(compile_source(tet.replace("model t\n", "model t\nlevel near\n"),
                                      "<tet>", proof=False)) == model_bytes(m)
    for extra in ("level mid\nhull z\nv z 0 0 1\n", "level near\n"):
        try:
            compile_source(tet.replace("model t\n", "model t\nlevel near\n") + extra,
                           "<lv>", proof=False)
            raise AssertionError("a second level not refused")
        except ModelError as e:
            assert "ONE mesh" in str(e), e
    # every auto face is outward and convex: compile_level checked it.
    # the order table is a permutation for every bit pattern
    for o in near["order"]:
        assert sorted(o) == [0, 1]
    # a winding error is caught
    bad = tet.replace("f hull a b c", "f hull a c b")
    try:
        compile_source(bad, "<bad>", proof=False)
        raise AssertionError("inward face not refused")
    except ModelError as e:
        assert "inward" in str(e) or "convex" in str(e), e
    # non-planar refused
    try:
        compile_source(tet.replace("hull w\n", "hull w\nv w4 10 0 -2\n").replace(
            "f red w1 w3 w2", "f red w1 w3 w4 w2"), "<np>", proof=False)
        raise AssertionError("non-planar not refused")
    except ModelError:
        pass
    # auto hull merges coplanar points: a cube with a mid-edge point is 6 quads
    cube = "model c\nhull a\n" + "".join(
        "v p%d %d %d %d\n" % (i, x, y, z) for i, (x, y, z) in enumerate(
            [(-3, -3, -3), (3, -3, -3), (3, 3, -3), (-3, 3, -3), (-3, -3, 3), (3, -3, 3),
             (3, 3, 3), (-3, 3, 3), (0, 3, 3)])) + "auto hull\npaint red p4 p5 p6\n"
    try:
        compile_source(cube, "<cube>")
        raise AssertionError("unused interior-of-edge vertex not refused")
    except ModelError as e:
        assert "unused" in str(e), e
    cm = compile_source(cube.replace("v p8 0 3 3\n", ""), "<cube>")
    cl = cm["levels"][0]
    assert len(cl["faces"]) == 6 and all(len(f["idx"]) == 4 for f in cl["faces"])
    assert sum(f["matname"] == "red" for f in cl["faces"]) == 1
    # quantised normals still prove
    assert cull_normal((3, 4, 100)) == (0, 1, 15) or max(abs(c) for c in cull_normal((3, 4, 100))) <= 15
    assert max(abs(c) for c in cull_normal((97, 89, 83))) <= 15
    # area check
    import rrtables
    ch = circumscribed_half_angle(rrtables.ADAPTERS["cga"])
    tetra = [((1, 1, 1), 0.1), ((1, -1, -1), 0.1), ((-1, 1, -1), 0.1), ((-1, -1, 1), 0.1)]
    area_check(tetra, ch)
    try:
        area_check([((0, 0, 1), 0.1), ((1, 0, 1), 0.1)], ch)
        raise AssertionError("close pair not refused")
    except ModelError:
        pass
    # the hull order is checked as SEEN: a table walked the wrong way round
    # is refused (the BSP's own construction cannot catch that)
    wrong = dict(near, order=[list(reversed(o)) for o in near["order"]])
    try:
        check_order(wrong, "<reversed>")
        raise AssertionError("a reversed hull order not refused")
    except ModelError as e:
        assert "behind it" in str(e), e
    check_order(near, "<tet>")
    # the shipped models and the props (NAV-PLAN 9.5), if present, and the
    # ship art not yet wired into anything (ships/, ships/sketch/:
    # docs/plans/completed/REGULUS-SHIPS-ART.md)
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "regulus", "models")
    n = 0
    for d in (here, os.path.join(here, "props"), os.path.join(here, "ships"),
              os.path.join(here, "ships", "sketch")):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".rrm"):
                mm = compile_file(os.path.join(d, fn))
                b = model_bytes(mm)
                assert b[:4] == b"RM" + bytes([BLOB_VER, mm["radius"]])
                assert b[BLOB_HDR:] == level_bytes(mm["levels"][0]), fn
                n += 1
    # the PROPS part (REGULUS-SPEC 11.6): its directory lands every blob, by
    # id, and a missing or extra prop file is refused
    if os.path.isdir(PROP_DIR):
        part, info = props_part(bumps={i: prop_bump(20) for i in PROP_IDS})
        assert part[:4] == b"RRP\x01" and struct.unpack_from("<H", part, 4)[0] == len(part)
        assert part[6] == len(PROP_IDS) and part[7] == PROP_FIRST
        for k, (i, name, c, rad, bump, ln, off) in enumerate(info):
            o, l2, c2, r2, b2 = struct.unpack_from("<HHBBH", part, PROP_HDR + PROP_ROW * k)
            assert (o, l2, PROP_CLASSES[c2], r2) == (off, ln, c, rad), name
            assert (b"" if i in PROP_EMPTY else unpack_blob(part[o:o + l2])) == \
                (b"" if i in PROP_EMPTY else model_bytes(compile_file(prop_path(name))))
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as td:       # red arm: an extra file
            for fn in os.listdir(PROP_DIR):
                shutil.copy(os.path.join(PROP_DIR, fn), td)
            shutil.copy(os.path.join(PROP_DIR, "pod.rrm"), os.path.join(td, "pod2.rrm"))
            try:
                props_part(td, bumps={i: 0 for i in PROP_IDS})
                raise AssertionError("a prop with no id not refused")
            except ModelError as e:
                assert "PROP_IDS" in str(e), e
    print("rrmodel: selfcheck ok (%d shipped models and props proved, %.1fs)" % (n, time.time() - t0))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    sub_ = ap.add_subparsers(dest="cmd")
    b = sub_.add_parser("build")
    b.add_argument("files", nargs="+")
    b.add_argument("--emit", metavar="DIR")
    b.add_argument("--py", metavar="FILE")
    r = sub_.add_parser("report")
    r.add_argument("files", nargs="+")
    pp = sub_.add_parser("props")
    pp.add_argument("--out", metavar="FILE", required=True)
    a = sub_.add_parser("area")
    a.add_argument("--adapter", default="cga")
    a.add_argument("bodies", nargs="+", help="x,y,z:radius_degrees")
    args = ap.parse_args()
    if args.selfcheck:
        selfcheck()
    try:
        if args.cmd in ("build", "report"):
            ms = [compile_file(f) for f in args.files]
            for m in ms:
                print(report(m))
            if args.cmd == "build" and args.emit:
                os.makedirs(args.emit, exist_ok=True)
                emit_nasm(ms, os.path.join(args.emit, "rrmodels.inc"))
                print("rrmodel: wrote", os.path.join(args.emit, "rrmodels.inc"))
            if args.cmd == "build" and args.py:
                emit_py(ms, args.py)
                print("rrmodel: wrote", args.py)
        elif args.cmd == "props":
            part, info = props_part()
            with open(args.out, "wb") as f:
                f.write(part)
            print("rrmodel: props  id  name       class    radius  bump  bytes  offset")
            for i, name, c, rad, bump, ln, off in info:
                print("rrmodel: props  %2d  %-10s %-8s %6d %5s %6d %7d"
                      % (i, name, c, rad, "ring" if bump & 0x8000 else bump, ln, off))
            print("rrmodel: wrote %s, %d bytes (%d props, directory %d bytes)"
                  % (args.out, len(part), len(info), PROP_HDR + PROP_ROW * len(info)))
        elif args.cmd == "area":
            bodies = []
            for s in args.bodies:
                d, r = s.split(":")
                bodies.append((tuple(float(c) for c in d.split(",")), math.radians(float(r))))
            ch = circumscribed_half_angle(T.ADAPTERS[args.adapter])
            w = area_check(bodies, ch)
            print("area ok: cone half-angle %.1f deg, worst margin %.1f deg (pair %d,%d)"
                  % (math.degrees(ch), math.degrees(w[0]), w[1], w[2]))
    except ModelError as e:
        print("rrmodel: REFUSED:", e, file=sys.stderr)
        sys.exit(1)
    if not args.selfcheck and not args.cmd:
        ap.print_help()


if __name__ == "__main__":
    main()
