#!/usr/bin/env python3
"""t_regulus_bdtpl - Regulus Run's TEMPLATE BACKDROPS and the bodies' FORMS
(REGULUS-SPEC 11.7, 17.1.1, 17.1.2): the host reference the guest is held to.

Host only:

  * `rrbdtpl.selfcheck()` passes: every op inside the unit circle, every
    polygon 3..TPL_MAXV corners, every op FULL or FAST or both, every FAST
    list inside THE FAST BUDGET (11.7.1: FAST_MAXPOLY polygons,
    FAST_MAXPTS points, FAST_MAXLINE lines), each kind and variant checked
    here by name;
  * the build's rrtables.inc (when built) carries rrbdtpl's emitted lines
    exactly - R3D draws the bytes the host draws;
  * every kind and variant, FULL and FAST, on Hercules, CGA and the planar
    card, turned through four nights: something lit, every lit pixel inside
    rrrender.backdrop_box (the box the guest erases), and FAST a different
    picture from FULL;
  * the GENERATOR's forms (GENVER 5) over 64 seeds a tier, all eight tiers:
    a star's from FORMS_SUN, a planet's from FORMS_PLANET, a belt's
    FORM_ROCKS (r ROCKS_R), a wreck's FORM_DERELICT with a variant 0..2 (r
    DERELICT_R, its model DERELICT_MODEL's), a COMET's always FORM_COMET,
    never FORM_DYSON; byte 15 of its POI record is it; NAV's backdrop
    (rrnav.bd_fields) of a form is its kind and variant, a star's at twice
    its tangent, a local's ink its model; every form and derelict variant
    drawn; a LOCAL is an area candidate exactly when it has a form (17.1.2);
  * THE DECORATION (17.1.3): in more than 16 of the 512 systems, its
    direction GAL_EL off the plane; galaxy_fields draws it ahead with no
    item, and not behind the view, on a kept planet, or with none named;
  * RED ARMS: a template point pushed outside the unit circle fails the
    selfcheck; ringed's FULL ops masked FAST as well fail the FAST
    budget; ringed's corners drawn 1.6 times out are seen past the box;
    a record with FORM_DYSON written in is seen; a derelict of variant 3
    is seen.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrbdtpl as BT                                        # noqa: E402
import rrrender as R                                        # noqa: E402
import rrtables as T                                        # noqa: E402
import rrnav as N                                           # noqa: E402
import rrgal as G                                           # noqa: E402

# --- the selfcheck, and its red arm
try:
    BT.selfcheck()
    check(True, "rrbdtpl selfcheck")
except AssertionError as e:
    check(False, "rrbdtpl selfcheck: %s" % e)
keep = BT.TEMPLATES[0]
bad = bytearray(keep)
for i in range(len(bad)):               # the first POLY's first corner: a = 100
    if bad[i] & 15 == BT.TPL_POLY:
        bad[i + 3] = 100
        break
BT.TEMPLATES[0] = bytes(bad)
try:
    BT.selfcheck()
    check(False, "RED: a corner at a = 100 passed the selfcheck")
except AssertionError:
    check(True, "RED: the selfcheck sees a corner outside the unit circle")
BT.TEMPLATES[0] = keep

# --- THE FAST BUDGET (11.7.1): every FAST list inside it, and its red arm -
# ringed's FULL ops masked FAST as well (the FULL picture drawn as FAST)
for k in BT.KINDS:
    b0, n = BT.BASE[k]
    for v in range(n):
        fp, fn, fl = BT.fast_load(BT.TEMPLATES[b0 + v])
        check(fp <= BT.FAST_MAXPOLY and fn <= BT.FAST_MAXPTS and fl <= BT.FAST_MAXLINE,
              "%s v%d FAST: %d polygons, %d points, %d lines (budget %d, %d, %d)"
              % (k, v, fp, fn, fl, BT.FAST_MAXPOLY, BT.FAST_MAXPTS, BT.FAST_MAXLINE))
bad, i = bytearray(keep), 0
while bad[i]:
    op = bad[i] & 15
    bad[i] |= BT.TPL_FAST
    i += 3 + 2 * bad[i + 2] if op == BT.TPL_POLY else (5 if op == BT.TPL_DISC else 6)
BT.TEMPLATES[0] = bytes(bad)
try:
    BT.selfcheck()
    check(False, "RED: ringed's FULL ops masked FAST passed the FAST budget")
except AssertionError:
    check(True, "RED: the selfcheck sees ringed's FULL ops put back in FAST")
BT.TEMPLATES[0] = keep

# --- the build's tables are the reference's
inc = os.path.join(ROOT, "build", "rrgen", "rrtables.inc")
if os.path.exists(inc):
    txt = open(inc).read()
    check("\n".join(BT.emit_lines()) in txt, "build/rrgen/rrtables.inc carries rrbdtpl's "
          "emitted tables (rebuild: make regulus)")

# --- every kind, FULL and FAST, inside its box, on three adapters
nights = [[57, 95], [-80, 40], [100, -20], [0, -127]]
for ad in ("herc", "cga", "planar16"):
    g = T.ADAPTERS[ad]
    for kind in BT.KINDS:
        for v in range(BT.BASE[kind][1]):
            for j, nt in enumerate(nights):
                bd = {"kind": kind, "dir": R.unit((0.03 * (j - 1), -0.02 * j, 1)),
                      "radius": BT.T_TYP[kind], "night": nt, "variant": v}
                pics = []
                for fast in (False, True):
                    fr = R.render({"objects": [], "light": R.DEFAULT_LIGHT, "backdrop": bd,
                                   "facet": fast}, g)
                    box = R.backdrop_box(bd, g, fast)   # (the mask's own: tpl_box)
                    circ = R.px_box(g, *R.tpl_circle(R.disc_geom(bd, g)))
                    check(box is not None and circ[0] <= box[0] and circ[1] <= box[1]
                          and box[2] <= circ[2] and box[3] <= circ[3],
                          "%s %s v%d night %r %s: the box %r is outside its unit circle's %r"
                          % (ad, kind, v, nt, "fast" if fast else "full", box, circ))
                    st, pp = fr.stride, (fr.w // fr.stride)
                    lit = {((i % st * pp + k) // fr.ppb, i // st) for i, b in enumerate(fr.buf) if b
                           for k in range(pp) if fr.pixel(i % st * pp + k, i // st)}
                    pics.append(bytes(fr.buf))

                    def inside(bx, lit=lit):    # (card bytes [x0, x1) x [r0, r1))
                        return all(bx[0] <= x < bx[2] and bx[1] <= y < bx[3] for x, y in lit)
                    check(lit and box is not None and inside(box),
                          "%s %s v%d night %r %s: lit outside the box %r" %
                          (ad, kind, v, nt, "fast" if fast else "full", box))
                check(pics[0] != pics[1], "%s %s v%d night %r: FAST draws FULL's picture"
                      % (ad, kind, v, nt))

# R3D keeps every point an op list turns (r3_tbox's r3_tpc, R3_TPMAX)
tpmax = int(re.search(r"^R3_TPMAX\s+equ\s+(\d+)", open(os.path.join(ROOT, "apps/regulus/rr3d.asm")).read(),
                      re.M).group(1))
for kind in BT.KINDS:
    for v in range(BT.BASE[kind][1]):
        for nm, sel in (("FULL", BT.TPL_FULL), ("FAST", BT.TPL_FAST)):
            n = sum(len(o[3]) if o[0] == BT.TPL_POLY else 2 if o[0] == BT.TPL_LINE else 1
                    for o in BT.ops(BT.template(R.BD_KINDS[kind], v)) if o[1] & sel)
            check(n <= tpmax, "%s v%d %s turns %d points, R3_TPMAX is %d" % (kind, v, nm, n, tpmax))

# RED: ringed's corners drawn 1.6 times out (past its unit circle): its box
# (the op list's own, tpl_box) is then outside its unit circle's
k0 = BT.BASE["ringed"][0]
keep = BT.TEMPLATES[k0]
big = bytearray(keep)
i = 0
while big[i]:
    op = big[i] & 15
    if op == BT.TPL_POLY:
        cnt = big[i + 2]
        for c in range(2 * cnt):
            v = big[i + 3 + c] - 256 if big[i + 3 + c] > 127 else big[i + 3 + c]
            big[i + 3 + c] = max(-127, min(127, int(v * 1.6))) & 0xFF
        i += 3 + 2 * cnt
    else:
        i += {BT.TPL_DISC: 5, BT.TPL_PLAN: 6, BT.TPL_LINE: 6}[op]
BT.TEMPLATES[k0] = bytes(big)
g = T.ADAPTERS["cga"]
bd = {"kind": "ringed", "dir": R.unit((0, 0, 1)), "radius": BT.T_TYP["ringed"], "night": [57, 95]}
fr = R.render({"objects": [], "light": R.DEFAULT_LIGHT, "backdrop": bd}, g)
box = R.backdrop_box(bd, g)
circ = R.px_box(g, *R.tpl_circle(R.disc_geom(bd, g)))
check(not (circ[0] <= box[0] and circ[1] <= box[1] and box[2] <= circ[2] and box[3] <= circ[3]),
      "RED: ringed drawn 1.6 times past its circle stayed inside the circle's box")
BT.TEMPLATES[k0] = keep


# --- the generator's forms


def form_ok(p):
    # a POI's form is one its kind may have (17.1.1, 17.1.2)
    f, k = p.get("form", 0), p["kind"]
    fk, fv = f & 15, f >> N.FORM_VSH
    return f != N.FORM_DYSON and (
        (k == N.K_SUN and f in N.FORMS_SUN) or
        (k == N.K_PLANET and f in N.FORMS_PLANET) or
        (k == N.K_BELT and f == N.FORM_ROCKS and p["r"] == N.ROCKS_R) or
        (k == N.K_WRECK and fk == N.FORM_DERELICT and fv < 3 and p["r"] == N.DERELICT_R
         and p["model"] == G.DERELICT_MODEL[fv]) or
        (k == N.K_COMET and f == N.FORM_COMET and p["r"] == N.COMET_R))


seen, gals, der = {}, [], None
for tier in range(8):
    for s in range(64):
        seed = (s * 331 + 7 + tier * 4099) & 0xFFFF
        sy = G.generate(G.context(seed, tier))
        rec = N.system_bytes(sy)
        for i, p in enumerate(sy["pois"]):
            f, k = p.get("form", 0), p["kind"]
            check(rec[16 + 16 * i + 15] == f, "seed %04X tier %d POI %d: byte 15 %d, form %d"
                  % (seed, tier, i, rec[16 + 16 * i + 15], f))
            check(N.sky_local(p) == (N.KIND_CLASS[k] == N.CL_LOCAL and f != 0),
                  "seed %04X POI %d: a %s with form %d is %san area candidate"
                  % (seed, i, N.KIND_NAMES[k], f, "" if N.sky_local(p) else "not "))
            check(k != N.K_COMET or f == N.FORM_COMET, "seed %04X: a COMET with no form" % seed)
            if not f:
                continue
            seen[f] = seen.get(f, 0) + 1
            if k == N.K_WRECK:
                der = p
            fk, fv = f & 15, f >> N.FORM_VSH
            check(form_ok(p), "seed %04X tier %d POI %d (%s) has form %d"
                  % (seed, tier, i, N.KIND_NAMES[k], f))
            W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]
            out = N.bd_fields(sy, i, [0, 0, 16384], 300, W, True)
            r = struct.unpack_from("<H", out[8], 6)[0]
            ink = out[8][8]
            check(out[0][0] == fk and out[2][2] == fv and r == (600 if k == N.K_SUN else 300)
                  and (k in N.BODIES or ink == p["model"]),
                  "seed %04X POI %d: NAV's backdrop kind %d variant %d radius %d ink %d (want %d, %d, %d)"
                  % (seed, i, out[0][0], out[2][2], r, ink, fk, fv, 600 if k == N.K_SUN else 300))
        a = sy["pois"][0].get("aux", 0)
        if a:
            gals.append(a)
            g = N.galaxy_dir(a)
            n = N.isqrt32(g[0] * g[0] + g[1] * g[1] + g[2] * g[2])
            check(g[2] == (-1 if a & 0x20 else 1) * N.sin10(N.GAL_EL) and abs(n - 16384) < 64,
                  "seed %04X: the decoration %02X's direction %r is GAL_EL off the plane" % (seed, a, g))
want = set(N.FORMS_SUN + N.FORMS_PLANET) | {N.FORM_ROCKS, N.FORM_COMET} | \
    {N.FORM_DERELICT | v << N.FORM_VSH for v in range(3)}
check(set(seen) == want,
      "the forms drawn over 512 systems: %r (want every form, every derelict variant)" % sorted(seen))
check(len(gals) > 16, "the decoration in %d of 512 systems" % len(gals))


class _NV:                      # galaxy_fields' view of an area: its items
    def __init__(self, its):
        self._its = its

    def items(self):
        return self._its


# THE DECORATION (17.1.3): ahead and alone drawn; behind, on a kept item, or
# with none named, not
sy = G.generate(G.context(0x1234, 1))
sy["pois"][0]["aux"] = 0x80
g = N.galaxy_dir(0x80)
Wf = N.look_at(g)
bd = N.galaxy_fields(sy, _NV([]), Wf)
check(bd is not None and bd[0][0] == N.FORM_GALAXY, "the decoration ahead with no item is drawn")
check(N.galaxy_fields(sy, _NV([]), N.look_at([-g[0], -g[1], -g[2]])) is None,
      "the decoration behind the view is drawn")
check(N.galaxy_fields(sy, _NV([dict(i=1, kind=N.K_PLANET, t=200, d0=g[0], d1=g[1], d2=g[2])]),
                      Wf) is None, "the decoration on top of a kept planet is drawn")
sy["pois"][0]["aux"] = 0
check(N.galaxy_fields(sy, _NV([]), Wf) is None, "a system with no decoration draws one")
sy["pois"][0]["form"] = N.FORM_DYSON
rec = N.system_bytes(sy)
check(rec[16 + 15] == N.FORM_DYSON and not form_ok(sy["pois"][0]),
      "RED: a record with FORM_DYSON written in is not seen")
check(der is not None and not form_ok(dict(der, form=N.FORM_DERELICT | 3 << N.FORM_VSH)),
      "RED: a derelict of variant 3 passes the form check")

done("t_regulus_bdtpl")
