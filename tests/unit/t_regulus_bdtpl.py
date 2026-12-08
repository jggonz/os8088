#!/usr/bin/env python3
"""t_regulus_bdtpl - Regulus Run's TEMPLATE BACKDROPS and the bodies' FORMS
(docs/REGULUS-SPEC.md 11.7, 17.1.1): the host reference the guest is held to.

Host only:

  * `rrbdtpl.selfcheck()` passes: every op inside the unit circle, every
    polygon 3..TPL_MAXV corners, every op FULL or FAST or both;
  * the build's rrtables.inc (when built) carries rrbdtpl's emitted lines
    exactly - R3D draws the bytes the host draws;
  * every kind and variant, FULL and FAST, on Hercules, CGA and the planar
    card, turned through four nights: something lit, every lit pixel inside
    rrrender.backdrop_box (the box the guest erases), and FAST a different
    picture from FULL;
  * the GENERATOR's forms (GENVER 3) over 64 seeds a tier, all eight tiers:
    only a star or a planet has one, a star's from FORMS_SUN and a planet's
    from FORMS_PLANET, never FORM_DYSON; byte 15 of its POI record is it;
    NAV's backdrop (rrnav.bd_fields) of a form is its kind, variant 0, a
    star's at twice its tangent;
  * RED ARMS: a template point pushed outside the unit circle fails the
    selfcheck; ringed's corners drawn 1.6 times out are seen past the box;
    a record with FORM_DYSON written in is seen.
"""
import os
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
                    box = R.backdrop_box(bd, g)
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

# RED: ringed's corners drawn 1.6 times out (past its unit circle) are seen
# outside the box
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
st, pp = fr.stride, fr.w // fr.stride
lit = {((i % st * pp + k) // fr.ppb, i // st) for i, b in enumerate(fr.buf) if b
       for k in range(pp) if fr.pixel(i % st * pp + k, i // st)}
check(not all(box[0] <= x < box[2] and box[1] <= y < box[3] for x, y in lit),
      "RED: ringed drawn 1.6 times past its circle stayed inside the box")
BT.TEMPLATES[k0] = keep

# --- the generator's forms
seen = {}
for tier in range(8):
    for s in range(64):
        seed = (s * 331 + 7 + tier * 4099) & 0xFFFF
        sy = G.generate(G.context(seed, tier))
        rec = N.system_bytes(sy)
        for i, p in enumerate(sy["pois"]):
            f = p.get("form", 0)
            check(rec[16 + 16 * i + 15] == f, "seed %04X tier %d POI %d: byte 15 %d, form %d"
                  % (seed, tier, i, rec[16 + 16 * i + 15], f))
            if not f:
                continue
            seen[f] = seen.get(f, 0) + 1
            ok = (p["kind"] == N.K_SUN and f in N.FORMS_SUN) or \
                 (p["kind"] == N.K_PLANET and f in N.FORMS_PLANET)
            check(ok and f != N.FORM_DYSON, "seed %04X tier %d POI %d (%s) has form %d"
                  % (seed, tier, i, N.KIND_NAMES[p["kind"]], f))
            W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]
            out = N.bd_fields(sy, i, [0, 0, 16384], 300, W, True)
            r = struct.unpack_from("<H", out[8], 6)[0]
            check(out[0][0] == f and out[2][2] == 0 and
                  r == (600 if p["kind"] == N.K_SUN else 300),
                  "seed %04X POI %d: NAV's backdrop kind %d variant %d radius %d (want %d, 0, %d)"
                  % (seed, i, out[0][0], out[2][2], r, f, 600 if p["kind"] == N.K_SUN else 300))
check(set(seen) == set(N.FORMS_SUN + N.FORMS_PLANET),
      "the forms drawn over 512 systems: %r (want every star's and planet's form)" % sorted(seen))
sy = G.generate(G.context(0x1234, 1))
sy["pois"][0]["form"] = N.FORM_DYSON
rec = N.system_bytes(sy)
check(rec[16 + 15] == N.FORM_DYSON and N.FORM_DYSON not in N.FORMS_SUN + N.FORMS_PLANET,
      "RED: a record with FORM_DYSON written in is not seen")

done("t_regulus_bdtpl")
