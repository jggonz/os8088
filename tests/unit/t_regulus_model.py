#!/usr/bin/env python3
"""t_regulus_model - Regulus Run's reference renderer and model compiler
hold their invariants (docs/REGULUS-SPEC.md 11; COMBAT-PLAN 4.3-4.5, 4.11).

Host only. tools/rrmodel.py and tools/rrrender.py are NORMATIVE: R3D copies
what rrmodel emits and is matched to rrrender byte for byte, so a defect in
either is a defect the guest is then proved equal to. This row:

  * runs both tools' own `--selfcheck` (rrrender: rasteriser rules, every
    shipped model on every adapter deterministically, mesh/line/disc boxes
    proved, the SCENE packet round trip, dust; rrmodel: winding, planarity,
    convexity and the quantised-cull proof on a test model and every shipped
    model);
  * re-checks every shipped model's compiled levels as a SECOND READER,
    without rrmodel's own checking code: each non-flat hull is convex (every
    hull vertex on or behind every face of its hull, by an independent Newell
    normal), each face's cull normal points the way its winding does, cull
    and shade normals are in range and cext is their true maximum, faces are
    stored in hull order, and every hull-order row is a permutation of the
    hulls that is JUSTIFIED pair by pair: for every hull a drawn before hull
    b there is a plane of the level that separates them with b on the side
    that row's bit says faces the eye (REGULUS-SPEC 11, rrmodel's "Hull
    order");
  * the model order R3D indexes by (RRMDL_* in rrabi.inc) is the order of
    the emitted rrmodels.inc, the ships are rrsim's SHIP_NAMES in that order,
    and the private-tree build's rrmodels.inc is exactly what the compiler
    emits now - the guest flies the model this row proved.

Red arms in the row: a level with an order row reversed, and one with a face
flipped inside out, must each be refused by the second reader.
"""
import copy
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrmodel                                              # noqa: E402

MODEL_DIR = os.path.join(ROOT, "apps", "regulus", "models")
ABI_INC = os.path.join(ROOT, "apps", "regulus", "rrabi.inc")


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def newell(P):
    n = [0, 0, 0]
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return tuple(n)


def audit_level(where, L):
    """Problems with one compiled level, as sentences."""
    bad = []
    V, F, H = L["verts"], L["faces"], L["hulls"]
    nh = len(H)
    # faces in hull order, every face in exactly one hull
    at = 0
    for hi, h in enumerate(H):
        if h["first"] != at:
            bad.append("%s: hull %d's faces start at %d, not %d"
                       % (where, hi, h["first"], at))
        for f in F[h["first"]:h["first"] + h["count"]]:
            if f.get("hull", hi) != hi:
                bad.append("%s: a face of hull %d is stored in hull %d"
                           % (where, f["hull"], hi))
        at = h["first"] + h["count"]
    if at != len(F):
        bad.append("%s: the hulls cover %d of %d faces" % (where, at, len(F)))
    hverts = []
    for hi, h in enumerate(H):
        fs = F[h["first"]:h["first"] + h["count"]]
        hv = sorted(set(i for f in fs for i in f["idx"]))
        hverts.append(hv)
        for fi, f in enumerate(fs):
            P = [V[i] for i in f["idx"]]
            N = newell(P)
            if dot(N, f["cn"]) <= 0:
                bad.append("%s: hull %d face %d: cull normal %s against its "
                           "winding's %s" % (where, hi, fi, f["cn"], N))
            if not h.get("flat"):
                worst = max(dot(N, sub(V[i], P[0])) for i in hv)
                if worst > 0:
                    bad.append("%s: hull %d is not convex: a vertex is %d in "
                               "front of face %d" % (where, hi, worst, fi))
            if max(abs(c) for c in f["cn"]) > 15:
                bad.append("%s: cull normal %s over 15" % (where, f["cn"]))
            if max(abs(c) for c in f["sn"]) > 7:
                bad.append("%s: shade normal %s over 7" % (where, f["sn"]))
    allc = [c for f in F for c in f["cn"]] + [c for p in L["planes"]
                                              for c in p]
    if L["cext"] != max(abs(c) for c in allc):
        bad.append("%s: cext %d, true max %d"
                   % (where, L["cext"], max(abs(c) for c in allc)))
    # the hull order
    P = L["planes"]
    if len(L["order"]) != 1 << len(P):
        bad.append("%s: %d order rows for %d planes"
                   % (where, len(L["order"]), len(P)))

    def side(k, a, b):
        """+1: plane k puts a on side A and b on side B; -1 the reverse."""
        n = P[k]
        if max(dot(n, V[i]) for i in hverts[a]) <= min(dot(n, V[i])
                                                        for i in hverts[b]):
            return 1
        if max(dot(n, V[i]) for i in hverts[b]) <= min(dot(n, V[i])
                                                        for i in hverts[a]):
            return -1
        return 0
    for bits, row in enumerate(L["order"]):
        if sorted(row) != list(range(nh)):
            bad.append("%s: order[%d] = %s is not a permutation of %d hulls"
                       % (where, bits, row, nh))
            continue
        for x in range(nh):
            for y in range(x + 1, nh):
                a, b = row[x], row[y]          # a is drawn before b
                ok = False
                for k in range(len(P)):
                    s = side(k, a, b)
                    # bit set: side B faces the eye, so B is drawn last
                    if (s == 1 and bits >> k & 1) or (s == -1
                                                      and not bits >> k & 1):
                        ok = True
                        break
                if not ok:
                    bad.append("%s: order[%d] draws hull %d before hull %d "
                               "and no plane puts %d nearer the eye"
                               % (where, bits, a, b, b))
    return bad


def main():
    for tool, word in (("rrrender.py", "selfcheck ok"),
                       ("rrmodel.py", "selfcheck ok")):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool),
                            "--selfcheck"], capture_output=True, text=True)
        check(r.returncode == 0 and word in r.stdout,
              "%s --selfcheck (rc %d)" % (tool, r.returncode),
              "the reference's own invariants:\n" + r.stdout + r.stderr[-3000:])

    names = sorted(f[:-4] for f in os.listdir(MODEL_DIR) if f.endswith(".rrm"))
    check(len(names) >= 4, "%d shipped models" % len(names))
    models = {}
    for n in names:
        try:
            models[n] = rrmodel.compile_file(os.path.join(MODEL_DIR, n + ".rrm"))
        except rrmodel.ModelError as e:
            check(False, "%s.rrm compiles: %s" % (n, e))
    nlev = 0
    for n, m in models.items():
        eq(len(m["levels"]), 3, "%s: three levels of detail" % n)
        for L in m["levels"]:
            for p in audit_level("%s %s" % (n, L["name"]), L):
                check(False, p, "REGULUS-SPEC 11 / rrmodel's hull order")
            nlev += 1
            if len(L["hulls"]) > 1:
                # red arms, on a copy: the second reader must refuse both
                # EVERY row reversed: one row alone can be a pattern no
                # orientation reaches (two planes with opposite normals make
                # bits 00 and 11 edge-on only, where either order is right),
                # and the reader rightly accepts a reversal there
                rev = copy.deepcopy(L)
                rev["order"] = [list(reversed(o)) for o in rev["order"]]
                check(any("no plane" in p for p in audit_level("x", rev)),
                      "%s %s: the order table reversed is refused"
                      % (n, L["name"]))
                inv = copy.deepcopy(L)
                h = next(i for i, hh in enumerate(inv["hulls"])
                         if not hh.get("flat") and hh["count"] >= 4)
                f = inv["faces"][inv["hulls"][h]["first"]]
                f["idx"] = list(reversed(f["idx"]))
                check(any("not convex" in p or "against its winding" in p
                          for p in audit_level("x", inv)),
                      "%s %s: a face turned inside out is refused"
                      % (n, L["name"]))
    check(nlev >= 12, "%d levels audited" % nlev,
          "an empty loop audits nothing")

    # --- the order R3D indexes by, and the build's copy ---------------------
    rrmdl = {}
    for line in open(ABI_INC, encoding="utf-8"):
        mm = re.match(r"^RRMDL_([A-Z]+)\s+equ\s+(\d+)", line)
        if mm and mm.group(1) != "COUNT":
            rrmdl[mm.group(1).lower()] = int(mm.group(2))
    order = [k for k, _ in sorted(rrmdl.items(), key=lambda kv: kv[1])]
    eq(sorted(order), names, "RRMDL_* names exactly the shipped .rrm files")
    import rrsim
    eq(list(rrsim.SHIP_NAMES), order[:len(rrsim.SHIP_NAMES)],
       "rrsim's SHIP_NAMES are the first RRMDL_* models, in order",
       "FLT publishes the enemy's ship index as its model (REGULUS-SPEC "
       "12.4): a reordering flies the wrong hull")
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    built = open(os.path.join(t.dir, "rrgen", "rrmodels.inc")).read()
    eq(re.findall(r"^rrmdl_(\w+):", built, re.M), order,
       "the build's rrmodels.inc labels are in RRMDL_* order")
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "rrmodels.inc")
        rrmodel.emit_nasm([models[k] for k in order if k in models], p)
        eq(built, open(p).read(),
           "the build's rrmodels.inc is what rrmodel emits now",
           "R3D carries a model this row did not prove")
    done("t_regulus_model")


if __name__ == "__main__":
    main()
