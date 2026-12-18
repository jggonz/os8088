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

  * THE PROPS (REGULUS-SPEC 11.6, Wave N7): every models/props/*.rrm gets
    the same second reading; the PROPS part is read back by a reader of its
    own - the 'RRP', 1 mark, its size, the first id RRP_FIRST, a directory
    row an id in rrmodel.PROP_IDS's order, every blob landing inside the
    part, no blob over R3D's RRP_GUEST, the blob the model's own bytes, the
    class its catalogue line's - and the private-tree build's rrprops.bin is
    exactly that part; the bump each row carries is rrsim.MODEL_BUMP's, and
    MODEL_BUMP is the DRAWN size (rrmodel.prop_bump of the compiled radius),
    the lanegate's a RING (LB_RING) round its own; the part fits MODELS
    above RRP_OFF in RRP_ROOM (11.6.4: a group member, no loader's room).

Red arms in the row: a level with an order row reversed, and one with a face
flipped inside out, must each be refused by the second reader; a PROPS part
with a row past its end, a row's class changed and a bump off its drawn size
must each be refused by the part's reader.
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
    names = sorted(names + ["pod"])     # (RR_ABI 73: R3D's own copy of the PROP)
    check(len(names) >= 5, "%d shipped models" % len(names))
    models = {}
    for n in names:
        try:
            models[n] = rrmodel.compile_file(rrmodel.prop_path(n) if n == "pod"
                                             else os.path.join(MODEL_DIR, n + ".rrm"))
        except rrmodel.ModelError as e:
            check(False, "%s.rrm compiles: %s" % (n, e))
    nlev = 0
    for n, m in models.items():
        eq(len(m["levels"]), 1, "%s: one mesh (RR_ABI 188: no levels of detail)" % n)
        b = rrmodel.model_bytes(m)        # (the blob: 'RM', 2, radius, the mesh)
        eq(b[:4], b"RM" + bytes([2, m["radius"]]), "%s: the blob's header (REGULUS-SPEC 11.6.6)" % n)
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
    check(nlev >= 5, "%d meshes audited" % nlev,
          "an empty loop audits nothing")

    # --- the order R3D indexes by, and the build's copy ---------------------
    rrmdl = {}
    for line in open(ABI_INC, encoding="utf-8"):
        mm = re.match(r"^RRMDL_([A-Z]+)\s+equ\s+(\d+)", line)
        if mm and mm.group(1) not in ("COUNT", "OWN"):
            rrmdl[mm.group(1).lower()] = int(mm.group(2))
    order = [k for k, _ in sorted(rrmdl.items(), key=lambda kv: kv[1])]
    eq(sorted(order), names, "RRMDL_* names exactly the shipped .rrm files")
    import rrsim
    eq(list(rrsim.HOST_SHIPS), order[:len(rrsim.HOST_SHIPS)],
       "rrsim's first three SHIP_NAMES are the first RRMDL_* models, in order",
       "FLT publishes the enemy's preset's model (REGULUS-SPEC 12.4): a "
       "reordering flies the wrong hull")
    # (RR_SIMVER 26) every later enemy-table row flies the PROPS hull of
    # its own name, and every player class with a hull of its own its own
    for nm in rrsim.SHIP_NAMES[len(rrsim.HOST_SHIPS):]:
        eq(rrmodel.PROP_IDS.get(rrsim.ENEMY_SHIPS[nm]["model"]), nm,
           "the enemy table's %s flies its own hull" % nm, "REGULUS-SPEC 19.9")
    import rrship
    for c in rrship.CLASSES:
        if c["name"].lower() in rrmodel.PROP_IDS.values():
            eq(rrmodel.PROP_IDS.get(c["model"]), c["name"].lower(),
               "the class %s flies its own hull" % c["name"], "REGULUS-SPEC 19.1")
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
    # --- THE PROPS (REGULUS-SPEC 11.6) --------------------------------------
    pdir = rrmodel.PROP_DIR
    pnames = sorted(f[:-4] for f in os.listdir(pdir) if f.endswith(".rrm"))
    snames = sorted(f[:-4] for f in os.listdir(rrmodel.SHIP_DIR) if f.endswith(".rrm"))
    eq(sorted(pnames + snames), sorted(rrmodel.PROP_IDS.values()),
       "models/props/ and models/ships/ hold exactly rrmodel.PROP_IDS's props",
       "a prop with no id ships nowhere; an id with no file is a hole")
    eq(sorted(snames), sorted(rrmodel.PROP_IDS[i] for i in rrmodel.PROP_IDS
                              if rrmodel.is_ship(i)),
       "the ship hulls are the ids SHIP_FIRST .. SHIP_END - 1", "REGULUS-SPEC 11.6.1, 17.1.2")
    props = {}
    for n in pnames + snames:
        props[n] = rrmodel.compile_file(rrmodel.prop_path(n))
        for L in props[n]["levels"]:
            for pr in audit_level("%s %s" % (n, L["name"]), L):
                check(False, pr, "REGULUS-SPEC 11.6: a prop is a model like any")
    K = {}
    for line in open(ABI_INC, encoding="utf-8"):
        mm = re.match(r"^(\w+)\s+equ\s+(\d+)\s*(;.*)?$", line)
        if mm:
            K[mm.group(1)] = int(mm.group(2))
    import rrsim

    def read_props(b):
        """The part's own reader -> (problems, rows)."""
        bad, rows = [], []
        if b[:4] != b"RRP\x01":
            return ["no 'RRP', 1 mark"], rows
        if int.from_bytes(b[K["RRP_SIZE"]:K["RRP_SIZE"] + 2], "little") != len(b):
            bad.append("RRP_SIZE is not the part's length")
        if b[K["RRP_ID0"]] != K["RRP_FIRST"]:
            bad.append("the first id is not RRP_FIRST")
        ids = sorted(rrmodel.PROP_IDS)
        if b[K["RRP_COUNT"]] != len(ids):
            bad.append("%d rows, want %d" % (b[K["RRP_COUNT"]], len(ids)))
        for k in range(b[K["RRP_COUNT"]]):
            o = K["RRP_DIR"] + k * K["RRPD_SIZE"]
            off = int.from_bytes(b[o + K["RRPD_OFF"]:o + K["RRPD_OFF"] + 2], "little")
            ln = int.from_bytes(b[o + K["RRPD_LEN"]:o + K["RRPD_LEN"] + 2], "little")
            cl, rad = b[o + K["RRPD_CLASS"]], b[o + K["RRPD_RADIUS"]]
            bump = int.from_bytes(b[o + K["RRPD_BUMP"]:o + K["RRPD_BUMP"] + 2], "little")
            name = rrmodel.PROP_IDS.get(K["RRP_FIRST"] + k)
            if off + ln > len(b) or off < K["RRP_DIR"] + b[K["RRP_COUNT"]] * K["RRPD_SIZE"]:
                bad.append("%s: its blob is not inside the part" % name)
                continue
            if ln > K["RRP_GUEST"]:
                bad.append("%s: %d bytes, over the guest slot" % (name, ln))
            if name not in props:
                bad.append("row %d: no prop" % k)
                continue
            if K["RRP_FIRST"] + k in rrmodel.PROP_EMPTY:
                if ln:                  # (P1: R3D's own - held once, there)
                    bad.append("%s: an empty row holds %d bytes (R3D's own "
                               "model held twice)" % (name, ln))
            else:                       # (11.6.5: an LZB stream, unpacked by
                import os88lz           # the reference decoder, not rrmodel's)
                mb = rrmodel.model_bytes(props[name])
                try:
                    got = os88lz.decompress(b[off:off + ln], os88lz.LZB, len(mb))
                except ValueError:
                    got = None
                if got != mb:
                    bad.append("%s: the blob unpacked is not the model's bytes" % name)
                elif len(mb) > K["RRP_GUEST"]:
                    bad.append("%s: %d bytes unpacked, over the guest slot" % (name, len(mb)))
            want_c = rrmodel.prop_class(rrmodel.prop_path(name))
            if rrmodel.PROP_CLASSES[cl] != want_c or rad != props[name]["radius"]:
                bad.append("%s: class %s radius %d, want %s %d"
                           % (name, rrmodel.PROP_CLASSES[cl], rad, want_c, props[name]["radius"]))
            want_b = rrmodel.prop_bump(rrmodel.BUMP_RADIUS.get(name, props[name]["radius"]))
            if want_c == "gate":
                want_b |= rrsim.LB_RING
            if bump != want_b or rrsim.MODEL_BUMP.get(K["RRP_FIRST"] + k) != want_b:
                bad.append("%s: bump %d (rrsim %s), its drawn size says %d"
                           % (name, bump, rrsim.MODEL_BUMP.get(K["RRP_FIRST"] + k), want_b))
            rows.append((name, off, ln))
        return bad, rows

    eq((K["RRP_SHIP0"], K["RRP_NSHIP"]), (rrmodel.SHIP_FIRST, len(snames)),
       "rrabi.inc's RRP_SHIP0 and RRP_NSHIP are rrmodel's ship hulls",
       "VID names a target by them (REGULUS-SPEC 11.6.1)")
    part, _ = rrmodel.props_part()
    bad, rows = read_props(part)
    for pr in bad:
        check(False, "the PROPS part: " + pr, "REGULUS-SPEC 11.6")
    eq(len(rows), len(rrmodel.PROP_IDS), "the PROPS part: every prop read back")
    # P1 (plans/completed/REGULUS-SHARED-RAM-PLAN.md, REGULUS-SPEC 11.6): the pod's row
    # is empty - R3D carries it (RRMDL_POD) - and the red arm is the part as
    # it was, the pod's blob in it
    eq(rrmodel.PROP_EMPTY, (29,), "P1: the pod (29) is the one empty PROPS row")
    keep = rrmodel.PROP_EMPTY
    rrmodel.PROP_EMPTY = ()
    try:
        full, _ = rrmodel.props_part()
    finally:
        rrmodel.PROP_EMPTY = keep
    eq(len(full) - len(part), len(rrmodel.pack_blob(rrmodel.model_bytes(props["pod"]))),
       "P1: the empty row saves exactly the pod's model bytes (packed, 11.6.5)")
    check(any("empty row holds" in x for x in read_props(full)[0]), "P1's red arm: "
          "the PROPS with the pod's blob in row 29 again is refused")
    try:
        rrmodel.refuse_empty([rrmodel.PROP_EMPTY[0]], "a doctored rule set")
        check(False, "P1's red arm: a system record naming prop 29 is refused")
    except rrmodel.ModelError:
        check(True, "P1's red arm: a system record naming prop 29 is refused")
    check(len(part) <= K["RRP_ROOM"]     # (a group member: no loader's room)
          and K["RRP_OFF"] + K["RRP_ROOM"] + K["RR_ARTB_SIZE"]
          == __import__("rrbudget").equs()["RR_MODELS_SIZE"],  # (then the art buffer, 13.2.1; 2.5)
          "the PROPS part (%d bytes) fits MODELS' RRP_ROOM %d above RRP_OFF "
          "(REGULUS-SPEC 11.6.4)" % (len(part), K["RRP_ROOM"]))
    # THE LIVERIES (REGULUS-SPEC 11.6.3, RR_ABI 99): the trailer read the
    # way R3D reads it - the part's last byte the count, the records before
    # it - each livery's pairs to materials, never to `hull` (CGA's white)
    def read_liv(b):
        n = b[-1]
        recs = []
        for k in range(1, n + 1):
            o = len(b) - 1 - (n - k + 1) * K["RRL_SIZE"]
            mp = list(range(16))
            for q in range(K["RRL_PAIRS"]):
                a, c = b[o + 2 * q], b[o + 2 * q + 1]
                if a < 16:
                    mp[a] = c
            recs.append(mp[:rrmodel.T.NMAT])
        return recs
    livs = read_liv(part)
    eq(len(livs), len(rrmodel.LIVERY_FACTIONS), "the PROPS part: a livery a faction")
    eq(K["RRL_PAIRS"], rrmodel.LIV_PAIRS, "rrabi.inc's RRL_PAIRS is rrmodel's LIV_PAIRS")
    eq(K["RRL_COUNT"], len(livs), "rrabi.inc's RRL_COUNT (SETUP's L) is the part's count")
    for k, mp in enumerate(livs, 1):
        eq(mp, rrmodel.livery_map(k), "livery %d (%s) read back as R3D reads it"
           % (k, rrmodel.LIVERY_FACTIONS[k - 1]), "REGULUS-SPEC 11.6.3")
        check(all(c < rrmodel.T.NMAT and (c == m or c != rrmodel.T.MAT["hull"])
                  for m, c in enumerate(mp)), "livery %d maps to materials, never to hull" % k)
    br = bytearray(part)
    br[-1] -= 1                         # red arm: the count off by one moves
    check(read_liv(bytes(br))[0] != livs[0], "red: a livery count off by one is read wrong")
    built_p = open(os.path.join(t.dir, "rrgen", "rrprops.bin"), "rb").read()
    eq(built_p, part, "the build's rrprops.bin is the part rrmodel makes now",
       "R3D's guest would draw a prop this row did not prove")
    # red arms: the reader refuses a row past the end, a class changed, a
    # bump off the drawn size
    o0 = K["RRP_DIR"]
    br = bytearray(part)
    br[o0 + K["RRPD_LEN"]:o0 + K["RRPD_LEN"] + 2] = (len(part)).to_bytes(2, "little")
    check(any("not inside" in pr for pr in read_props(bytes(br))[0]),
          "red: a directory row past the part's end is refused")
    br = bytearray(part)
    br[o0 + K["RRPD_CLASS"]] ^= 1
    check(any("class" in pr for pr in read_props(bytes(br))[0]),
          "red: a row's class changed is refused")
    br = bytearray(part)
    br[o0 + K["RRPD_BUMP"]] ^= 0x10
    check(any("bump" in pr for pr in read_props(bytes(br))[0]),
          "red: a bump off the drawn size is refused")
    done("t_regulus_model")


if __name__ == "__main__":
    main()
