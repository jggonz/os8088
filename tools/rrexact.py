#!/usr/bin/env python3
"""rrexact.py - Regulus Run's R3D EXACTNESS harness (docs/REGULUS-SPEC.md 11.3).

    python3 tools/rrexact.py MACHINE ADAPTER [mesh|prims]
        MACHINE os8088_5150_herc_gla / os8088_5150_cga_gla / os8088_xt_vga
        ADAPTER herc / cga / planar16 / hercpage; the third word: mesh, prims
        or fx (the extension alone: the flash and the marks), or nav
        (REGULUS-SPEC 17.9's NAV extension alone: markers, streaks, a large
        object, a planet's phase, the sub-window - 58 scenes: the
        markers' EDGES round a disc, over a ship, past the view's edges and
        moving among them; streaks into a sub-window), or fd (REGULUS-SPEC
        12.10.7's DEBRIS FIELDS alone: near, far, two, past the view's edges,
        over a ship and a planet, with marks, markers and streaks, in a
        sub-window, drifting frame to frame, the records full, gone), or
        keep (REGULUS-SPEC 11.3.5's KEEP RULE and the dust's EXCLUSION
        box alone, RR_ABI 42: the title's planet kept frame after frame, a
        ship crossing its box and leaving, a line, the record changed, the
        flag off and on; the dust against the exclusion box, in flight), or
        ship (REGULUS-SPEC 11.3.6's SHIPS KEPT alone, RRSF_SHIP: a ship
        slid, turned and brought nearer by a little and by a lot, flashing,
        over each edge, two at once, the flag off and on), or
        tpl (REGULUS-SPEC 11.7's TEMPLATE KINDS alone: every kind and
        variant FULL and FAST, turned, at the edges, under a ship,
        interlaced, toggled, changed), or
        lane (REGULUS-SPEC 18.20's TUNNEL alone, Wave G6: the packets NAV
        writes in a lane, rrgal.lane_packet - its squares coming, the bend
        turning and straightening, the glare - with the lane's dust, frame
        after frame, a short lane and a long one), or
        file (the scenes in the JSON file $RRSCENES, [[name, scene], ...]:
        tests/regulusprops.py's packets out of a flight), or
        props (REGULUS-SPEC 11.6's GUEST SLOT alone: every prop by id, near,
        mid and far, the gate's levels, a station-class prop LARGE, a prop
        beside a ship, two props in turn - each a reload - one held, an id
        past the directory, the viewfinder's sub-window; R3D's own guest
        count checked against the loads the scenes must cost)
        (herc is R3D into COMPOSE - a Hercules beside a colour card:
        RRPRIMARY=herc on os8088_5150_both_gla makes the Hercules primary;
        hercpage is R3DH into the hidden Hercules page, a lone Hercules:
        os8088_5150_herc_gla, REGULUS-SPEC 8.4)

A MEASUREMENT harness, not a suite row (minutes on MartyPC). It pins packets
through SCENE (FLT and SHL unloaded, so the host owns the packet) and diffs
what R3D drew - COMPOSE's pixels, its dirty list, the lines' pieces and the
advanced dust (planar: the hidden page's view, four planes; hercpage: the
hidden Hercules page's view rows, Frame.card()) - against
rrrender (render(advance(scene)), the previous frame on the same page), one
pinned scene after another: ships at every range and pose, two objects,
lines (in the view, crossing its edges, gone), every backdrop kind and disc
size, the planets' night vector in every quadrant, the areas as FLT places
them, and the dust stepped by every motion. Prints a line a scene and
"EXACT <adapter>: ALL OK" or the count that differ; a differing scene's
pixels and packet are written beside $RREXACT (default build/rrexact/).
Runs on the tree's build/ (RRROOT: another tree or a rrbench snapshot).
"""
import sys, os, struct, json, re, copy
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ROOT = os.environ.get('RRROOT', REPO)
sys.path.insert(0, HERE)
os.chdir(ROOT)
OUT = os.path.abspath(os.environ.get("RREXACT", os.path.join(REPO, "build", "rrexact")))
os.makedirs(OUT, exist_ok=True)
import os88ui, os88marty, rrprobe, rrrender as R, rrtables as T
machine, adapter = sys.argv[1], sys.argv[2]
only = sys.argv[3] if len(sys.argv) > 3 else None
K = R.abi_equs()
PG = adapter == "hercpage"          # R3DH: the hidden Hercules page, no list
g = dict(T.ADAPTERS["herc" if PG else adapter])
P16 = adapter == "planar16"         # VP: R3D draws the hidden page, no list
PAGED = P16 or PG
L = R.DEFAULT_LIGHT

def poses():
    P = R.SHEET_POSES + [("roll", 37, 90, 200), ("odd", 201, 77, 13)]
    out = [("blank", {"objects": [], "light": L})]
    ships = R.SHEET_SHIPS
    if only in (None, "mesh"):
        for i, r in enumerate([300, 301, 700, 2000, 5000, 24000]):
            out.append(("ship%d" % i, R.ship_scene(ships[i % 4], r, P[i % len(P)], 0)))
        for r in (300, 1200):
            out.append(("left", R.ship_scene("fighter", r, P[0], 0, (-r * 2 // 5, 0))))
            out.append(("right", R.ship_scene("gunship", r, P[1], 0, (r * 2 // 5, 0))))
            out.append(("top", R.ship_scene("raider", r, P[4], 0, (0, -r // 4))))
            out.append(("bottom", R.ship_scene("station", r, P[5], 0, (0, r // 4))))
        out.append(("mid", R.ship_scene("fighter", 2500, P[2], 1, (300, 100))))
        out.append(("far", R.ship_scene("gunship", 9000, P[3], 2, (-500, -200))))
        two = R.ship_scene("raider", 1500, P[0], 0, (-200, 50))
        two["objects"].append(R.ship_scene("station", 2600, P[4], 0, (300, -80))["objects"][0])
        out.append(("two", two))
        two2 = R.ship_scene("station", 900, P[2], 0, (100, 0))
        two2["objects"].append(R.ship_scene("fighter", 600, P[1], 0, (-60, 20))["objects"][0])
        out.append(("two2", two2))
        out.append(("headon", R.ship_scene("fighter", 300, P[3], 0, (0, 0))))
        # THE CARGO POD (RR_ABI 73, R3D's own RRMDL_POD 4): near, mid and far,
        # and beside the station as a pod is drawn in an area (object 0)
        for k, (r, lv) in enumerate(((140, 0), (900, 0), (3000, 1), (7000, 2))):
            out.append(("pod%d" % k, R.ship_scene(4, r, P[k % len(P)], lv, (20 * k, -10 * k))))
        pod2 = R.ship_scene(4, 260, P[1], 0, (-40, 10))
        pod2["objects"].append(R.ship_scene("station", 2600, P[4], 0, (300, -80))["objects"][0])
        out.append(("pod+station", pod2))
    if only in (None, "prims", "fx"):
        w, h = g["w"], g["h"]
        cx, cy = w // 2, h // 2
        lines = [[cx - 8, cy, cx + 8, cy, "hull", 7], [cx, cy - 4, cx, cy + 4, "hull", 7],
                 [10, h - 5, cx - 20, cy + 10, "glow", 7], [w - 10, h - 5, cx + 20, cy + 10, "red", 6],
                 [-30, 5, 40, -9, "beam", 7], [w - 3, 2, w + 50, 60, "beam", 7],
                 [cx + 3, cy - 30, cx + 5, cy + 30, "beam", 6], [5, -10, 5, h + 10, "hull", 5]]
        sc = R.ship_scene("fighter", 2000, P[0], 0)
        sc["lines"] = lines
        out.append(("lines+ship", sc))
        sc = R.ship_scene("raider", 1400, P[2], 0, (100, 30))
        sc["lines"] = lines[:2] + [[cx - 30, cy - 20, cx - 25, cy - 40, "glow", 7]]
        out.append(("lines moved", sc))
        out.append(("lines gone", R.ship_scene("raider", 1400, P[2], 0, (100, 30))))
        # the beams as FLT draws them (12.4): wholly in the view, so the
        # walks with no test (R3FWALK) - both majors, both x directions,
        # one chunk to eight, lit and unlit inks
        for k, (tx, ty) in enumerate([(cx, cy), (cx - w // 5, cy - h // 3), (cx + w // 6, 3),
                                      (w - 1, h // 2), (1, h - 2)]):
            sc = R.ship_scene("gunship", 700, P[k % len(P)], 0, (tx - cx, ty - cy))
            sc["lines"] = [[w // 4, h - 1, tx, ty, "beam", 0], [3 * w // 4, h - 1, tx, ty, "beam", 0],
                           [tx, ty, w // 2, h - 1, "glow", 0], [cx - 8, cy, cx + 8, cy, "hull", 7],
                           [tx + 3, ty, tx + 3 + 9 * (1 - 2 * (k & 1)), ty + 5, "beam", 0],
                           [w - 2 - 3 * k, 1 + k, 2 + k, h - 3 - k, "beam", 0],
                           [5 + k, 7, 5 + 3 * k, h - 9, "dark", k],
                           [w - 30, h - 2, w - 9 - 40 * k, 2 + 9 * k, "red", 6]]
            out.append(("beams %d" % k, sc))
        # THE EXTENSION (11.1): a HIT FLASH - every visible face FLASH_INK,
        # one object or both, then off - and the MARKS - missiles (yours, the
        # enemy's: their tails clamped, coming and going), flares in both
        # twinkles, at and past the view's edges, over a ship and the lines;
        # moved, then gone (each erased as a piece)
        MK, EN, FLR = 1, 0x80, 2
        ipb, ieb, ifl = T.ink(T.MAT["beam"], 0), T.ink(T.MAT["glow"], 0), T.ink(T.MAT["sun"], 7)
        sc = R.ship_scene("gunship", 700, P[0], 0, (40, -10)); sc["flash"] = [2, 0]
        out.append(("FX flash", sc))
        sc = R.ship_scene("gunship", 700, P[0], 0, (40, -10)); sc["flash"] = [1, 0]
        out.append(("FX flash again", sc))
        out.append(("FX flash off", R.ship_scene("gunship", 700, P[0], 0, (40, -10))))
        two = R.ship_scene("raider", 1500, P[0], 0, (-200, 50))
        two["objects"].append(R.ship_scene("station", 2600, P[4], 0, (300, -80))["objects"][0])
        out.append(("FX flash two", dict(two, flash=[1, 2])))
        out.append(("FX flash far", dict(two, flash=[0, 1])))

        def mks(dx, dy):
            return [[cx + dx, cy + dy, cx + dx + 9, cy + dy + 12, MK, ipb],
                    [cx - 40 + dx, cy + 20 - dy, cx - 41 + dx, cy + 19 - dy, MK | EN, ieb],
                    [cx + 30 - dx, cy - 25 + dy, cx + 30 - dx, cy - 25 + dy, FLR, ifl],
                    [cx - 15 + dy, cy + 5 + dx, cx - 15 + dy, cy + 5 + dx, FLR | EN, ifl]]
        sc = R.ship_scene("fighter", 900, P[1], 0, (10, 5)); sc["marks"] = mks(0, 0)
        sc["lines"] = lines[:2]
        out.append(("FX marks", sc))
        sc = R.ship_scene("fighter", 900, P[1], 0, (14, 5)); sc["marks"] = mks(6, -3)
        sc["lines"] = lines[:2]
        out.append(("FX marks moved", sc))
        sc = R.ship_scene("fighter", 900, P[1], 0, (14, 5)); sc["marks"] = mks(6, -3)[:2]
        sc["lines"] = lines[:2]
        out.append(("FX marks fewer", sc))
        sc = {"objects": [], "light": L, "lines": lines[:3], "marks": [
            [0, 0, -5, -7, MK, ipb], [w - 1, h - 1, w + 20, h + 20, MK | EN, ieb],
            [-1, 4, -1, 4, FLR, ifl], [w, h // 2, w, h // 2, FLR, ifl]]}
        out.append(("FX marks edges", sc))
        sc = {"objects": [], "light": L, "marks": [[-40, 30, -30, 30, MK, ipb], [cx, h + 9, cx, h + 2, MK, ipb]]}
        out.append(("FX marks off view", sc))
        sc = R.ship_scene("gunship", 650, P[2], 0, (0, 0)); sc["flash"] = [2, 0]
        sc["marks"] = mks(-4, 2)
        sc["lines"] = lines
        out.append(("FX flash+marks", sc))
        PIP = 4                         # THE LEAD PIP (13.7, RR_ABI 193): two
        idot = T.ink(T.MAT["beam"], 1)  # bars, no tail, in the tracers' ink,
        sc = R.ship_scene("raider", 800, P[1], 0, (20, -6))     # over a ship
        sc["lines"] = lines[:2]         # and the lines, moved, beside a
        sc["marks"] = [[cx + 6, cy - 2, cx + 6, cy - 2, PIP, idot]]     # missile,
        out.append(("FX pip", sc))      # at the view's edges
        sc = R.ship_scene("raider", 800, P[1], 0, (24, -6))
        sc["lines"] = lines[:2]
        sc["marks"] = mks(2, 1)[:3] + [[cx + 9, cy - 1, cx - 40, cy + 30, PIP, idot]]
        out.append(("FX pip moved", sc))
        sc = {"objects": [], "light": L, "lines": lines[:2], "marks": [
            [0, 0, 0, 0, PIP, idot], [w - 1, h - 1, w - 1, h - 1, PIP, idot],
            [w, 5, w, 5, PIP, idot], [7, -1, 7, -1, PIP, idot]]}
        out.append(("FX pip edges", sc))
        out.append(("FX gone", R.ship_scene("gunship", 650, P[2], 0, (0, 0))))
        import random
        rnd = random.Random(0x5252)
        for k in range(4):                  # any slope, any direction, in the view
            sc = R.ship_scene("fighter", 3000, P[k], 0)
            sc["lines"] = [[rnd.randrange(w), rnd.randrange(h), rnd.randrange(w), rnd.randrange(h),
                            "beam", 0] for _ in range(8)]
            out.append(("random lines %d" % k, sc))
        sun = {"kind": "sun", "dir": R.unit((0.2, -0.15, 1)), "radius": 260, "mat": "sun", "shade": 6}
        sc = R.ship_scene("gunship", 3000, P[1], 0, (-600, 0)); sc["backdrop"] = sun
        out.append(("sun", sc))
        sc = {"objects": [], "light": L, "backdrop": dict(sun, dir=R.unit((-0.42, 0.3, 1)), radius=120)}
        out.append(("sun edge", sc))
        pl = {"kind": "planet", "dir": R.unit((-0.1, 0.05, 1)), "radius": 1400, "mat": "steel",
              "shade": 5, "night": [50, -30], "nightmat": "night", "nightshade": 1}
        sc = R.ship_scene("fighter", 1500, P[2], 0, (400, -100)); sc["backdrop"] = pl
        out.append(("planet", sc))
        out.append(("planet big", {"objects": [], "light": L, "backdrop": dict(pl, radius=4200, night=[-90, 40])}))
        neb = {"kind": "nebula", "blobs": [
            {"dir": R.unit((0.1 + 0.04 * k, -0.05 * k, 1)), "radius": 300 + 90 * k, "mat": "violet", "shade": k}
            for k in range(6)]}
        sc = R.ship_scene("station", 4000, P[4], 0, (-300, 200)); sc["backdrop"] = neb
        out.append(("nebula", sc))
        # the N-gon discs: every size class, both cores, the clip at each side
        for k, (r, dx, dy) in enumerate([(60, 0, 0), (140, 0.55, 0), (300, -0.5, 0.1), (520, 0.1, -0.3),
                                          (900, -0.2, 0.2), (1500, 0.6, 0.4), (2600, 0, 0)]):
            sc = {"objects": [], "light": L, "backdrop": dict(sun, dir=R.unit((dx, dy, 1)), radius=r)}
            out.append(("sun %d" % r, sc))
        # planets: the night vector in every quadrant and on every axis
        for k, nv in enumerate([[60, 40], [70, -50], [-80, -20], [-30, 90], [0, 100], [100, 0],
                                [0, -100], [-100, 0], [127, 127], [-127, 1]]):
            sc = R.ship_scene("gunship", 700, P[k % len(P)], 0, (80 - 40 * k, 30))
            sc["backdrop"] = dict(pl, dir=R.unit((-0.25 + 0.06 * k, 0.12 - 0.03 * k, 1)),
                                  radius=[520, 300, 900, 150, 520, 2600, 80, 520, 700, 400][k], night=nv)
            out.append(("planet q%d" % k, sc))
        # the areas as FLT places them, at a few orientations, with the gunship
        import rrsim as S, math
        def orient(yaw, pitch, roll):
            cy, sy, cp, sp, cr, sr = (math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch),
                                      math.cos(roll), math.sin(roll))
            def rot(v):
                x, y, z = v
                x, y = x * cr - y * sr, x * sr + y * cr
                x, z = x * cy - z * sy, x * sy + z * cy
                y, z = y * cp - z * sp, y * sp + z * cp
                return [int(round(x)), int(round(y)), int(round(z))]
            return [rot(v) for v in S.Orient().W]
        for area, (yw, pt, rl) in [(1, (0.1, 0.05, 0.3)), (2, (0.2, -0.1, 0)), (3, (-0.15, 0.1, 1.0)),
                                   (4, (3.1, 0.2, -0.5)), (4, (1.5, -0.1, 0.2)), (7, (0.05, 0, 2.0)),
                                   (8, (0.3, 0.1, 0.4)), (6, (-0.35, 0.05, 0.1))]:
            bd, st = S.area_packet(area, orient(yw, pt, rl))
            sc = R.ship_scene("gunship", 650, P[area % len(P)], 0, (60, -20))
            if bd:
                sc["backdrop"] = bd
            if st:
                sc["objects"].append(st)
            out.append(("area %d %s" % (area, (bd or {}).get("kind", "station")), sc))
        st = S.area_packet(8, orient(0.3, 0.1, 0.4))[1]
        out.append(("station alone", {"objects": [None, st], "light": L}))
        # INTERLACE (REGULUS-SPEC 11.3.1): the backdrop's discs on even rows,
        # its box erased and listed so (a sun's whole); the ship over it, the
        # lines through it, the view's edges, and the flag toggled frame to
        # frame (each box erased as it was drawn)
        def il(sc):
            return dict(sc, interlace=True)
        for k, (r, dx, dy) in enumerate([(-150, -0.1, 0.05), (60, -0.08, 0.02), (-90, -0.12, 0.08)]):
            sc = R.ship_scene(["gunship", "fighter", "raider"][k], 700 + 400 * k, P[k], 0,
                              (int(dx * (700 + 400 * k)), int(dy * (700 + 400 * k)) + r // 10))
            sc["backdrop"] = dict(pl, dir=R.unit((dx, dy, 1)), radius=[520, 900, 300][k])
            out.append(("IL planet ship %d" % k, il(sc)))
        sc = R.ship_scene("gunship", 650, P[1], 0, (-60, 30))
        sc["backdrop"] = dict(pl, dir=R.unit((-0.1, 0.05, 1)))
        sc["lines"] = lines
        out.append(("IL planet lines", il(sc)))
        out.append(("IL planet off", dict(sc, interlace=False)))
        out.append(("IL planet on", il(sc)))
        sc2 = R.ship_scene("gunship", 650, P[2], 0, (40, 10))
        sc2["backdrop"] = dict(pl, dir=R.unit((-0.08, 0.06, 1)))
        out.append(("IL planet moved", il(sc2)))
        out.append(("IL planet big", il({"objects": [], "light": L,
                                          "backdrop": dict(pl, radius=4200, night=[-90, 40])})))
        for k, (dx, dy) in enumerate([(-0.55, 0.1), (0.55, -0.1), (0.1, -0.33), (-0.1, 0.33), (0.6, 0.4)]):
            sc = R.ship_scene("fighter", 1500, P[k % len(P)], 0, (int(dx * 1500), int(dy * 1500)))
            sc["backdrop"] = dict(pl, dir=R.unit((dx, dy, 1)), radius=[520, 900, 300, 1400, 700][k],
                                  night=[[60, 40], [-70, 50], [0, 100], [-100, 0], [30, -90]][k])
            out.append(("IL planet edge %d" % k, il(sc)))
        sc = R.ship_scene("station", 4000, P[4], 0, (-300, 200)); sc["backdrop"] = neb
        out.append(("IL nebula", il(sc)))
        sc = R.ship_scene("gunship", 900, P[3], 0, (int(0.12 * 900), int(-0.08 * 900)))
        sc["backdrop"] = dict(neb, blobs=[dict(b, dir=R.unit((0.12 + 0.04 * j, -0.08 + 0.03 * j, 1)))
                                          for j, b in enumerate(neb["blobs"][:4])])
        out.append(("IL nebula ship", il(sc)))
        sc = R.ship_scene("gunship", 3000, P[1], 0, (-600, 0)); sc["backdrop"] = sun
        out.append(("IL sun", il(sc)))
        out.append(("IL sun edge", il({"objects": [], "light": L,
                                       "backdrop": dict(sun, dir=R.unit((-0.42, 0.3, 1)), radius=120)})))
        for area, (yw, pt, rl) in [(1, (0.1, 0.05, 0.3)), (3, (-0.15, 0.1, 1.0)), (4, (1.5, -0.1, 0.2))]:
            bd, st = S.area_packet(area, orient(yw, pt, rl))
            sc = R.ship_scene("gunship", 650, P[area % len(P)], 0, (60, -20))
            if bd:
                sc["backdrop"] = bd
            if st:
                sc["objects"].append(st)
            out.append(("IL area %d %s" % (area, (bd or {}).get("kind", "station")), il(sc)))
        out.append(("IL gone", il(R.ship_scene("gunship", 650, P[0], 0, (60, -20)))))
        # THE FACET OPTION (REGULUS-SPEC 5.3, RRSF_FACET): a nebula's blobs
        # with fewer sides; the flag off and on again over the SAME blobs (R3D's
        # cached quarter is for the other limits' N), with the interlace, and
        # the kinds that do not opt in (a sun, a planet) unchanged under it
        def fc(sc, on=True):
            return dict(sc, facet=on)
        sc = R.ship_scene("gunship", 900, P[2], 0, (int(-0.1 * 900), int(0.06 * 900)))
        sc["backdrop"] = dict(neb, blobs=[dict(b, dir=R.unit((-0.1 + 0.05 * j, 0.06 - 0.03 * j, 1)),
                                               radius=b["radius"] + 220 * j)
                                          for j, b in enumerate(neb["blobs"][:4])])
        out.append(("FC nebula ship", fc(sc)))
        out.append(("FC nebula off", fc(sc, False)))
        out.append(("FC nebula on", fc(sc)))
        out.append(("FC nebula IL", fc(il(sc))))
        sc = R.ship_scene("station", 4000, P[4], 0, (-300, 200)); sc["backdrop"] = neb
        out.append(("FC nebula station", fc(sc)))
        sc = R.ship_scene("gunship", 3000, P[1], 0, (-600, 0)); sc["backdrop"] = sun
        out.append(("FC sun", fc(sc)))
        sc = R.ship_scene("gunship", 650, P[1], 0, (-60, 30))
        sc["backdrop"] = dict(pl, dir=R.unit((-0.1, 0.05, 1)))
        out.append(("FC planet", fc(sc)))
        bd, st = S.area_packet(7, orient(0.05, 0, 2.0))
        sc = R.ship_scene("gunship", 650, P[1], 0, (60, -20)); sc["backdrop"] = bd
        out.append(("FC area 7 %s" % bd["kind"], fc(sc)))
        out.append(("FC gone", fc(R.ship_scene("gunship", 650, P[0], 0, (60, -20)), False)))
        sc = R.ship_scene("fighter", 2000, P[0], 0)
        sc["dust"] = [[0, 0, 0]] * 32; sc["dseed"] = 0
        sc["lines"] = lines[:2]
        out.append(("dust scatter", sc))
        for k, mo in enumerate([{"move": 40}, {"move": 40}, {"move": 120, "yaw": 300},
                                {"pitch": -500, "roll": 700}, {"move": -80}, {"yaw": -2600, "move": 10},
                                {"roll": -1500, "pitch": 900}, {}]):
            out.append(("dust %s" % mo, dict(copy.deepcopy(sc), motion=mo, CONT=True)))
    if only in (None, "prims", "dust"):     # BACKWARD (REGULUS-SPEC 11.1): the
        sc = R.ship_scene("fighter", 2000, P[0], 0)     # dust retired at its
        sc["dust"] = [[0, 0, 0]] * 32; sc["dseed"] = 0  # layer's rate or in the
        out.append(("dust rev scatter", sc))            # centre, back at an edge
        for k, mo in enumerate([{"move": -80}] * 4 + [{"move": -255}] * 4 + [{"move": -20}] * 2 +
                               [{"move": -60, "yaw": 900}, {"move": -60, "pitch": -700},
                                {"move": -100, "roll": 1500}, {"move": -6}, {}, {"move": 40},
                                {"move": -40}, {"move": -255, "yaw": -2600}]):
            out.append(("dust rev %d %s" % (k, mo), dict(copy.deepcopy(sc), motion=mo, CONT=True)))
    if only == "dust":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("dust rev")]
    if only in (None, "nav"):       # THE NAV EXTENSION (REGULUS-SPEC 17.9)
        out += nav_scenes()
    if only in (None, "props"):     # THE GUEST SLOT (REGULUS-SPEC 11.6)
        prs = props_scenes()
        if only is None:            # (after NAV's sub-window, as the fields)
            prs = [(n, dict(s, NOGLASS=True)) for n, s in prs]
        out += prs
    if only in (None, "fd"):        # THE DEBRIS FIELDS (REGULUS-SPEC 12.10.7)
        fds = fd_scenes()
        if only is None:            # after NAV's sub-window the glass is the panel's
            fds = [(n, dict(s, NOGLASS=True)) for n, s in fds]  # (17.9): the `fd`
        out += fds                  # group alone compares the fields' glass
    if only == "fx":                # the extension alone (11.1), quick
        out = [o for o in out if o[0] == "blank" or o[0].startswith("FX")]
    if only == "nav":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("NV")]
    if only == "fd":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("FD")]
    if only == "props":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("PR")]
    if only == "livery":            # (props' liveries alone, 11.6.3: quick)
        out = [out[0]] + [o for o in props_scenes() if o[0].startswith("PR liv")]
    if only in (None, "keep"):      # THE KEEP RULE (REGULUS-SPEC 11.3.5)
        kps = keep_scenes()
        if only is None:            # (after NAV's sub-window the glass is the panel's)
            kps = [(n, dict(s, NOGLASS=True)) for n, s in kps]
        out += kps
    if only == "keep":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("KP")]
    if only in (None, "ship"):      # THE SHIPS KEPT (REGULUS-SPEC 11.3.6)
        kss = ship_scenes()
        if only is None:
            kss = [(n, dict(s, NOGLASS=True)) for n, s in kss]
        out += kss
    if only == "ship":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("KS")]
    if only in (None, "lane"):      # THE TUNNEL (REGULUS-SPEC 18.20, G6)
        lns = lane_scenes()
        if only is None:
            lns = [(n, dict(s, NOGLASS=True)) for n, s in lns]
        out += lns
    if only == "lane":
        out = [o for o in out if o[0] == "blank" or o[0].startswith("LN")]
    if only in (None, "tpl"):       # THE TEMPLATE KINDS (REGULUS-SPEC 11.7)
        tps = tpl_scenes()
        if only is None:
            tps = [(n, dict(s, NOGLASS=True)) for n, s in tps]
        out += tps
    if only == "file":              # RRSCENES: [[name, scene], ...] - another
        out += [(n, s) for n, s in json.load(open(os.environ["RRSCENES"]))]   # tool's
    return out                      # (tests/regulusprops.py: a flight's own packets)


def tpl_scenes():
    """REGULUS-SPEC 11.7: every template kind and variant, FULL and FAST
    (RRSF_FACET), at its typical size and the destination ceiling, turned
    through every quadrant of the night, past each of the view's edges,
    under a ship, interlaced (its box whole: its lines run through every
    row), the flag toggled over the same record, the kind changed frame to
    frame (the old box erased), a variant past the count, a tiny one."""
    import rrbdtpl as BT
    out = []
    nights = [[57, 95], [-80, 40], [100, -20], [-30, -90], [0, 0], [127, 127], [-127, 5]]
    k = 0
    for kind in BT.KINDS:
        for v in range(BT.BASE[kind][1]):
            for fast in (False, True):
                bd = {"kind": kind, "dir": R.unit((0.06 * ((k % 5) - 2), 0.04 * ((k % 3) - 1), 1)),
                      "radius": BT.T_TYP[kind], "night": nights[k % len(nights)], "variant": v}
                out.append(("TP %s %d %s" % (kind, v, "fast" if fast else "full"),
                            {"objects": [], "light": L, "backdrop": bd, "facet": fast}))
                k += 1
    for j, kind in enumerate(BT.KINDS):                 # the destination ceiling
        bd = {"kind": kind, "dir": R.unit((0.02, -0.01, 1)), "radius": 1024,
              "night": nights[(j + 3) % len(nights)], "variant": j % 3}
        out.append(("TP big %s" % kind, {"objects": [], "light": L, "backdrop": bd, "facet": j & 1 == 1}))
    for j, (dx, dy) in enumerate([(-0.62, 0.05), (0.62, -0.1), (0.1, -0.36), (-0.1, 0.38),
                                   (0.7, 0.45), (-0.75, -0.4)]):    # past each edge
        kind = BT.KINDS[(3 * j + 1) % len(BT.KINDS)]
        bd = {"kind": kind, "dir": R.unit((dx, dy, 1)), "radius": 700,
              "night": nights[j % len(nights)], "variant": 2}
        out.append(("TP edge %d %s" % (j, kind), {"objects": [], "light": L, "backdrop": bd,
                                                 "facet": j == 3}))
    P = R.SHEET_POSES
    for j, kind in enumerate(("ringed", "blackhole", "dyson")):    # a ship over it
        sc = R.ship_scene(["gunship", "fighter", "raider"][j], 900, P[j], 0, (60, -20))
        sc["backdrop"] = {"kind": kind, "dir": R.unit((0.05, -0.02, 1)), "radius": 620,
                          "night": nights[j]}
        out.append(("TP ship %s" % kind, sc))
        out.append(("TP ship %s IL" % kind, dict(sc, interlace=True)))
        out.append(("TP ship %s IL fast" % kind, dict(sc, interlace=True, facet=True)))
    base = {"kind": "moons", "dir": R.unit((-0.08, 0.04, 1)), "radius": 620, "night": [60, -70]}
    for j, f in enumerate((False, True, False, True)):  # the flag over the same record
        out.append(("TP toggle %d" % j, {"objects": [], "light": L, "backdrop": base, "facet": f}))
    for j, kind in enumerate(("comet", "pulsar", "galaxy", "rocks")):   # rolled frame to frame
        out.append(("TP roll %d" % j, {"objects": [], "light": L, "facet": j == 2,
                                        "backdrop": dict(base, kind=kind, night=[95 - 30 * j, 20 + 35 * j])}))
    out.append(("TP to planet", {"objects": [], "light": L, "backdrop": {
        "kind": "planet", "dir": R.unit((0.1, 0.0, 1)), "radius": 300, "mat": "steel", "shade": 5,
        "night": [50, -30], "nightmat": "night", "nightshade": 1}}))
    out.append(("TP variant 9", {"objects": [], "light": L, "backdrop": dict(
        base, kind="derelict", variant=9)}))
    out.append(("TP tiny", {"objects": [], "light": L, "backdrop": dict(base, kind="moons", radius=40)}))
    out.append(("TP sun after", {"objects": [], "light": L, "backdrop": {
        "kind": "sun", "dir": R.unit((0.1, 0.05, 1)), "radius": 170, "mat": "sun", "shade": 6}}))
    out.append(("TP gone", {"objects": [], "light": L}))
    return out


def keep_scenes():
    """REGULUS-SPEC 11.3.5 (RR_ABI 42): THE KEEP RULE - SHL's title packet
    (rrtitle.title_scene: the ship turning, the planet's limb, RRSF_BDKEEP,
    the plate's RRSF_DUSTX) frame after frame, the dust drifting: the planet
    drawn on each page once and then kept; the ship moved down into the
    planet's box (drawn again while either frame of the page touches it) and
    back; a line (its pieces may cross it: drawn); the record changed (the
    night side: drawn); the flag off (drawn, nothing to keep) and on again
    (drawn once more, then kept). Then THE EXCLUSION BOX alone in flight:
    the dust scattered and flown through with a box over a quarter of the
    view, moved, and gone. Each step twice where a page mode's two pages
    must both see it."""
    import rrtitle as TT
    ad = "herc" if adapter in ("herc", "hercpage") else ("vga" if P16 else "cga")
    out = []

    def t(k, **kw):
        sc = TT.title_scene(kw.pop("cls", 0), 2 * k, ad)
        sc.update(kw)
        return sc
    sc = t(0)
    sc["dust"] = [[0, 0, 0]] * 16; sc["dseed"] = 0
    out.append(("KP title", sc))
    for k in range(1, 5):
        out.append(("KP title %d" % k, dict(t(k), CONT=True)))
    for k in range(5, 8):                   # the ship into the planet's box...
        sc = t(k)
        sc["objects"][0]["centre"] = (0, 120, TT.SH_DIST)
        out.append(("KP ship down %d" % k, dict(sc, CONT=True)))
    for k in range(8, 12):                  # ...and out again
        out.append(("KP ship up %d" % k, dict(t(k), CONT=True)))
    w, h = g["w"], g["h"]
    for k in range(12, 14):                 # a line across it
        out.append(("KP line %d" % k, dict(t(k, lines=[[2, h - 3, w - 3, h // 2, "beam", 0]]), CONT=True)))
    for k in range(14, 18):
        out.append(("KP after line %d" % k, dict(t(k), CONT=True)))
    for k in range(18, 22):                 # the record changed
        sc = t(k)
        sc["backdrop"]["night"] = [60, 70]
        out.append(("KP night %d" % k, dict(sc, CONT=True)))
    for k in range(22, 24):                 # the flag off: drawn as ever
        sc = t(k)
        sc.pop("bdkeep")
        out.append(("KP flag off %d" % k, dict(sc, CONT=True)))
    for k in range(24, 28):
        out.append(("KP flag on %d" % k, dict(t(k), CONT=True)))
    for k in range(28, 30):                 # another class, the same planet
        out.append(("KP class %d" % k, dict(t(k, cls=3), CONT=True)))
    sc = R.ship_scene("fighter", 2000, R.SHEET_POSES[0], 0)
    sc["dust"] = [[0, 0, 0]] * 32; sc["dseed"] = 0
    sc["dustx"] = [0, 0, w // 2, h // 2]
    out.append(("KP dustx scatter", sc))
    for k, mo in enumerate([{"move": 40}, {"move": 40}, {"move": 120, "yaw": 300},
                            {"pitch": -500, "roll": 700}, {"move": -80}]):
        out.append(("KP dustx %d" % k, dict(copy.deepcopy(sc), motion=mo, CONT=True)))
    sc = dict(copy.deepcopy(sc), dustx=[w // 3, h // 4, w - 5, h - 9])
    for k, mo in enumerate([{"move": 40}, {"pitch": -500, "move": 10}]):   # (no yaw:
        # a yaw here meets a dust respawn R3D and rrrender disagree on, on the
        # Hercules' geometry, with neither flag - found by this group, filed)
        out.append(("KP dustx moved %d" % k, dict(copy.deepcopy(sc), motion=mo, CONT=True)))
    sc.pop("dustx")
    out.append(("KP dustx gone", dict(sc, motion={"move": 40}, CONT=True)))
    return out


def ship_scenes():
    """REGULUS-SPEC 11.3.6: THE SHIPS KEPT (RRSF_SHIP) - a gunship drawn in
    full and then SLID about the view (its record replayed, moved by whole
    pixels), nearer by a little (replayed) and by a lot (in full), turned by
    a little and by a lot, flashing on a replay and on a full draw, slid over
    each edge of the view (the clamping cores, the rows cut at the top and
    the bottom) and out of it and back, a record MADE across the bottom edge
    moved up (in full) and one made across the top moved down (replayed: its
    rows above the view were recorded), another model and level in its slot,
    two ships kept at once and crossing, the flag off for two frames and on
    again, and a record's FIRST replay against its later ones (SHIP_FIRST).
    Each step
    twice where a page mode's two pages must both see it. Every build
    keeps, the planar one too."""
    P = R.SHEET_POSES
    w, h = g["w"], g["h"]
    out = []

    def at(r, px, py):                      # world offset that puts the centre
        c = R.project_centre((1000, 1000, r), g)    # px, py pixels off the view's
        return (int(px * 16000 / c[0]), int(py * 16000 / c[1]))

    def s(nm, r, px=0, py=0, pose=P[0], lev=0, **kw):
        sc = R.ship_scene(nm, r, pose, lev, at(r, px, py))
        sc["shipkeep"] = True
        sc.update(kw)
        return sc

    def add(name, nm, r, px=0, py=0, n=2, step=(3, 2), **kw):
        for k in range(n):                  # (the second: slid a few pixels on,
            sc = s(nm, r, px + k * step[0], py + k * step[1], **kw)  # a replay MOVED)
            out.append(("KS %s%s" % (name, " b" if k else ""), dict(sc, CONT=True)))
    sc = s("gunship", 700)
    sc["dust"] = [[0, 0, 0]] * 16; sc["dseed"] = 0
    out.append(("KS first", sc))
    add("again", "gunship", 700, n=1)
    add("slide 1", "gunship", 700, 4, 3)
    add("slide 2", "gunship", 700, -45, -20, n=3, step=(-2, 3))
    add("nearer a little", "gunship", 696, -48, -13)
    add("nearer a lot", "gunship", 560, -30, -10)
    add("turned a little", "gunship", 560, -28, -8, pose=("", 151, 14, 0))
    Q = ("", 170, 30, 10)
    add("turned a lot", "gunship", 560, -20, 0, pose=Q)
    add("flash kept", "gunship", 560, -14, 3, pose=Q, flash=[3, 0])
    add("after flash", "gunship", 560, -9, 6, pose=Q)
    add("flash full", "gunship", 560, 0, 10, pose=P[1], flash=[3, 0])
    add("after flash full", "gunship", 560, 5, 10, pose=P[1])
    add("left edge", "gunship", 560, -w // 2 + 12, 0, n=3, step=(-4, 1), pose=P[1])
    add("right edge", "gunship", 560, w // 2 - 12, 4, n=3, step=(4, -1), pose=P[1])
    add("top edge", "gunship", 560, 10, -h // 2 + 10, n=3, step=(1, -4), pose=P[1])
    add("bottom edge", "gunship", 560, -10, h // 2 - 22, n=4, step=(-1, 5), pose=P[1])
    add("corner", "gunship", 560, w // 2 - 14, h // 2 - 22, n=3, step=(4, 4), pose=P[1])
    add("out of the view", "gunship", 560, w, 0, pose=P[1])
    add("back", "gunship", 560, 0, 0, pose=P[1])
    add("made at the bottom", "gunship", 560, 0, h // 2 - 8, n=1, pose=P[2])
    add("...moved up", "gunship", 560, 1, h // 2 - 10, n=2, step=(1, -2), pose=P[2])
    add("...moved down", "gunship", 560, 3, h // 2 - 10, n=2, step=(1, 2), pose=P[2])
    add("made at the top", "gunship", 560, 0, -h // 2 + 6, n=3, step=(-1, 3))
    add("another model", "fighter", 560, -2, -h // 2 + 12)
    add("its slide", "fighter", 560, 20, 0)
    add("another level", "fighter", 560, 23, 2, lev=1)
    add("interlaced backdrop", "fighter", 560, 26, 4, lev=1, interlace=True, backdrop={
        "kind": "planet", "dir": R.unit((0.05, 0.02, 1)), "radius": 200, "mat": "steel", "shade": 5,
        "night": [50, -30], "nightmat": "night", "nightshade": 1})

    def two(name, r0, a, r1, b, pose1=P[1], n=2, **kw):
        for k in range(n):
            sc = s("gunship", r0, a[0] + 2 * k, a[1] + k, pose=P[2])
            sc["objects"].append(s("fighter", r1, b[0] - 3 * k, b[1] + 2 * k, pose=pose1)["objects"][0])
            sc.update(kw)
            out.append(("KS %s%s" % (name, " b" if k else ""), dict(sc, CONT=True)))
    two("two", 700, (-50, -20), 500, (50, 20), n=3)
    two("two crossing", 700, (-4, 2), 500, (6, 0), n=3)
    two("two swapped ranges", 500, (-4, 2), 700, (6, 0))
    two("two, one turned", 500, (-2, 4), 700, (2, 3), pose1=P[3])
    two("two, one flash", 500, (2, 6), 700, (-3, 6), pose1=P[3], flash=[0, 3])
    add("one again", "gunship", 560, 0, 0, pose=P[1])
    for k in range(2):
        sc = s("gunship", 560, 6 + 3 * k, 4 + 2 * k, pose=P[1])
        sc.pop("shipkeep")
        out.append(("KS flag off %d" % k, dict(sc, CONT=True)))
    add("flag on", "gunship", 560, 12, 8, pose=P[1])
    # a record's FIRST replay allows SHIP_FIRST times the move (1.5 of it:
    # kept), its later ones only the move (the same pose again: in full), and
    # no replay more than SHIP_FIRST times (2.5: in full, first or not)
    T = lambda yaw: ("", yaw, 6, 0)
    add("turn: away", "gunship", 560, 0, 0, n=1, pose=T(74))
    add("turn: made", "gunship", 560, 0, 0, n=1, pose=T(64))
    add("turn: first, 1.5 of it", "gunship", 560, 0, 0, n=1, pose=T(67))
    add("turn: second, 1.5 of it", "gunship", 560, 0, 0, n=2, step=(1, 0), pose=T(67))
    add("turn: first, 2.5 of it", "gunship", 560, 2, 0, n=1, pose=T(72))
    add("turn: first, under it", "gunship", 560, 2, 0, n=1, pose=T(73))
    add("turn: second, 1.5 of it from under", "gunship", 560, 2, 0, n=2, step=(1, 0), pose=T(75))
    return out


def lane_scenes():
    """REGULUS-SPEC 18.20 (Wave G6): THE TUNNEL - the marker packets
    rrgal.lane_packet makes (rrnav.asm nv_flane writes the same), with the
    lane's dust (LANE_NDUST, RRSC_MOVE LANE_MOVE): a lane of map length 19
    (224 ticks, 18.25) frame by frame through its start (the ENTRANCE, 18.25.5:
    one square at the far end, the next at jt 16 and 32), its middle, the
    MOUTH (no square born after the 14th: the last ones flying past) and its
    last quarter (the bend straightening, the glare on the nose), and ticks
    of a long one (127: 328 ticks); then out of the lane, the markers gone."""
    import rrgal as G_
    out = []
    sc0 = {"objects": [], "light": L, "dust": [[0, 0, 0]] * G_.LANE_NDUST, "dseed": 0}
    def lane(jt, jn, cont):
        return dict(copy.deepcopy(sc0), navx={"markers": G_.lane_packet(jt, jn, g)},
                    motion={"move": G_.LANE_MOVE}, CONT=cont)
    jn = G_.lane_ticks(19)
    for k, jt in enumerate(list(range(0, 12, 2)) + [16, 32, 60, 61, 62, 112, 113, 120, 150, 170, 190,
                                                       200, 208, 214, 218, 222, 223]):
        out.append(("LN %d/%d" % (jt, jn), lane(jt, jn, k > 0)))
    jn = G_.lane_ticks(127)
    for jt in (5, 6, 7, 200, 201, 260, 300, 316, 327):
        out.append(("LN %d/%d" % (jt, jn), lane(jt, jn, True)))
    out.append(("LN gone", dict(copy.deepcopy(sc0), navx={}, motion={"move": 40}, CONT=True)))
    return out


def fd_scenes():
    """REGULUS-SPEC 12.10.7: the DEBRIS FIELDS - a near field over a planet
    and a ship with the dust (the records full: the second field cut), the
    tick moving it (the drift, the tumble) frame to frame - each page's
    history on the Hercules card erasing its own - two fields, one far; past
    every edge of the view and centred off it; with the marks, a flash, the
    lines; in a NAVX packet with markers, with streaks, in a sub-window; then
    fewer pieces, and gone."""
    P = R.SHEET_POSES + [("roll", 37, 90, 200), ("odd", 201, 77, 13)]
    w, h = g["w"], g["h"]
    cx, cy = w // 2, h // 2
    i0, i1 = T.ink(T.MAT["red"], 0), T.ink(T.MAT["hull"], 4)
    hy, ho, hr, cold = T.ink(T.MAT["glow"], 2), T.ink(T.MAT["glow"], 0), T.ink(T.MAT["red"], 3), 255
    out = []
    plb = {"kind": "planet", "dir": R.unit((0.3, -0.2, 1)), "radius": 500, "mat": "steel", "shade": 5,
           "night": [60, -40], "nightmat": "night", "nightshade": 1}
    lines = [[cx - 8, cy, cx + 8, cy, "hull", 7], [cx, cy - 4, cx, cy + 4, "hull", 7]]
    base = R.ship_scene("gunship", 1400, P[0], 0, (80, -30))
    base["backdrop"] = plb
    base["lines"] = lines
    base["dust"], base["dseed"] = [[0, 0, 0]] * 16, 0

    def fd(x, y, rx, ry, seed, n, t, a=i0, b=i1, hot=cold, roll=R.FIELD_NOROLL):
        return [x, y, rx, ry, seed, n, t, a, b, hot, roll]
    sc = dict(copy.deepcopy(base), fields=[fd(cx - 10, cy + 6, 70, 58, 0x5A3C, 32, 96, hot=hy),
                                           fd(cx + 40, cy - 20, 20, 16, 0x1234, 32, 96, hot=hy)])
    out.append(("FD near full", sc))
    for k in range(1, 6):               # (the plates tumble every 8th tick: 3k
        sc = dict(copy.deepcopy(base),  # crosses it; the embers cool)
                  fields=[fd(cx - 10 + k, cy + 6, 70 + k, 58 + k, 0x5A3C, 24, 96 + 3 * k,
                             hot=[hy, ho, hr, cold, hy][k - 1]),
                          fd(cx + 40, cy - 20 - k, 20, 16, 0x1234 ^ (k << 8), 8, 96 + 3 * k, hot=ho)],
                  motion={"move": 30, "yaw": 120}, CONT=True)
        out.append(("FD drift %d" % k, sc))
    # THE ROLL (RR_ABI 20): the view rolling over a field at rest - one step
    # (0 -> 1 -> 2, across a quantisation step), a quarter, a half, back past
    # 0 - each of the four mirrors; then the roll and the radii moving at once
    for r, s in [(1, 0x5A3C), (2, 0x5A3C), (37, 0x5B3C), (64, 0xDA3C), (128, 0xDB3C),
                 (200, 0x5A3C), (255, 0xDB3C), (0, 0x5B3C)]:
        out.append(("FD roll %d %04X" % (r, s), dict(copy.deepcopy(base), CONT=True,
                    fields=[fd(cx - 10, cy + 6, 70, 58, s, 32, 99, roll=r),
                            fd(cx + 40, cy - 20, 20, 16, 0x1234 ^ s, 8, 99, hot=ho, roll=r)])))
    for k in range(1, 4):
        out.append(("FD roll near %d" % k, dict(copy.deepcopy(base), CONT=True,
                    motion={"move": 30, "roll": 40},
                    fields=[fd(cx - 10 + k, cy + 6, 70 + 4 * k, 58 + 3 * k, 0xDA3C, 32, 99 + k,
                               roll=(250 + 9 * k) & 255)])))
    sc = dict(copy.deepcopy(base), fields=[fd(cx + 60, cy - 30, 9, 7, 0x0F0F, 12, 7)], CONT=True)
    out.append(("FD far", sc))
    sc = {"objects": [], "light": L, "fields": [fd(3, 2, 60, 50, 77, 32, 33), fd(w - 2, h - 3, 60, 50, 99, 32, 34)]}
    out.append(("FD corners", sc))
    sc = {"objects": [], "light": L, "fields": [fd(-30, cy, 60, 50, 5, 32, 40), fd(cx, h + 20, 90, 60, 6, 32, 41)]}
    out.append(("FD off view", sc))
    sc = {"objects": [], "light": L, "fields": [fd(cx, cy, 127, 127, 0, 32, 255), fd(cx, cy, 0, 0, 1, 32, 0)]}
    out.append(("FD huge, a point", sc))
    sc = {"objects": [], "light": L, "fields": [fd(cx, h - 2, 30, 20, 0x8001, 16, 8 * 7, hot=hr),
                                                fd(cx - 40, h - 1, 30, 25, 0x0106, 16, 8 * 5)]}
    out.append(("FD plates cut", sc))       # (rows past the view's bottom)
    sc = R.ship_scene("fighter", 900, P[1], 0, (10, 5)); sc["flash"] = [2, 0]; sc["lines"] = lines
    sc["marks"] = [[cx + 30, cy - 25, cx + 30, cy - 25, 2, T.ink(T.MAT["sun"], 7)],
                   [cx - 20, cy + 10, cx - 25, cy + 12, 1, T.ink(T.MAT["beam"], 0)]]
    sc["fields"] = [fd(cx + 5, cy, 40, 33, 0xBEEF, 20, 12)]
    out.append(("FD marks flash", sc))
    im, isel = T.ink(T.MAT["beam"], 0), T.ink(T.MAT["glow"], 0)
    sc = dict(copy.deepcopy(base), navx={"markers": [[cx + 20, cy - 10, 6, 2, isel, 0], [cx - 60, cy + 20, 30, 1, im, 0]]},
              fields=[fd(cx - 10, cy + 6, 50, 40, 0x5A3C, 24, 50)])
    out.append(("FD navx markers", sc))
    sc = dict(copy.deepcopy(base), navx={"markers": [[cx + 22, cy - 10, 6, 2, isel, 0]]},
              fields=[fd(cx - 8, cy + 6, 52, 42, 0x5A3C, 24, 58)], CONT=True)
    out.append(("FD navx moved", sc))
    sc = {"objects": [], "light": L, "dust": [[0, 0, 0]] * 12, "dseed": 0, "navx": {"streak": True},
          "fields": [fd(cx, cy, 40, 30, 3, 32, 9)]}
    out.append(("FD streak scatter", sc))
    out.append(("FD streaks", dict(copy.deepcopy(sc), motion={"move": 160}, CONT=True)))
    out.append(("FD streaks 2", dict(copy.deepcopy(sc), motion={"move": 120}, CONT=True,
                                     fields=[fd(cx + 3, cy, 41, 31, 3, 32, 17)])))
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    sw, sh = (176, 120) if g["fmt"] == "1bpp" else (96, 72)
    sub = [((w - sw) // ppb // 2) & ~1, ((h - sh) // 2) & ~3, sw // ppb, sh]
    sc = dict(R.ship_scene("raider", 300, P[2], 0), navx={"sub": sub}, NOGLASS=True,
              fields=[fd(sw // 2, sh // 2, 60, 50, 21, 32, 3)])
    out.append(("FD sub", sc))
    out.append(("FD sub 2", dict(sc, fields=[fd(sw // 2 + 2, sh // 2, 60, 50, 21, 32, 11)])))
    out.append(("FD sub off", dict(R.ship_scene("raider", 900, P[2], 0), navx={}, NOGLASS=True,
                                   fields=[fd(cx, cy, 30, 20, 21, 16, 11)])))
    sc = dict(copy.deepcopy(base), fields=[fd(cx - 10, cy + 6, 70, 58, 0x5A3C, 6, 99)], NOGLASS=True)
    out.append(("FD fewer", sc))
    out.append(("FD gone", dict(copy.deepcopy(base), CONT=True, NOGLASS=True)))
    out.append(("FD gone 2", dict(copy.deepcopy(base), CONT=True, NOGLASS=True)))
    return out

def nav_scenes():
    """REGULUS-SPEC 17.9 (Wave N3): the MARKERS (every style, at and past the
    view's edges, moved, fewer, gone), the dust as STREAKS (scattered, at
    speed, turning, back to dots), a LARGE object (grown x1.25 and more, off
    every edge), a planet's PHASE (full to the rim's crescent, every quadrant,
    the 14-degree disc, interlaced), and the SUB-WINDOW (a turning station
    and gunship, a phase-lit planet, then the whole view again)."""
    P = R.SHEET_POSES + [("roll", 37, 90, 200), ("odd", 201, 77, 13)]
    w, h = g["w"], g["h"]
    cx, cy = w // 2, h // 2
    out = []
    im, isel, igl = T.ink(T.MAT["beam"], 0), T.ink(T.MAT["glow"], 0), T.ink(T.MAT["dust"], 7)
    def mk(dx, dy):
        return [[cx + 20 + dx, cy - 10 + dy, 6, 2, isel, 0], [cx - 60 + dx, cy + 20, 4, 1, im, 0],
                [cx + 70, cy + 30 - dy, 4, 1, im, 0], [cx - 30, cy - 40 + dy, 0, 0, igl, 0],
                [4 + dx, 3, 4, 1, im, 0], [w - 2, h + 2 - dy, 4, 1, im, 0],
                [cx + 5 * dx, 20, 9, 3, isel, 0], [-30, cy, 4, 1, im, 0]]
    lines = [[cx - 8, cy, cx + 8, cy, "hull", 7], [cx, cy - 4, cx, cy + 4, "hull", 7]]
    sc = R.ship_scene("gunship", 900, P[1], 0, (40, 10)); sc["lines"] = lines
    sc["navx"] = {"markers": mk(0, 0)}
    out.append(("NV markers", sc))
    sc = dict(sc, navx={"markers": mk(5, 3)})
    out.append(("NV markers moved", sc))
    sc = R.ship_scene("gunship", 900, P[1], 0, (44, 10)); sc["lines"] = lines
    sc["marks"] = [[cx + 30, cy - 25, cx + 30, cy - 25, 2, T.ink(T.MAT["sun"], 7)]]
    sc["navx"] = {"markers": mk(5, 3)[:3] + [[cx, cy, 2, 1, im, 0], [cx + 9, cy + 9, 1, 3, isel, 0]]}
    out.append(("NV markers fewer", sc))
    out.append(("NV markers gone", dict(sc, navx={})))
    out.append(("NV plain", R.ship_scene("gunship", 900, P[1], 0, (44, 10))))
    # LARGE markers (half MARK_EDGE_HALF and more: their EDGES are their
    # pieces) round a planet filling the view, over a ship, past every edge
    # of the view, moving; then small again, and gone
    plb = {"kind": "planet", "dir": R.unit((0.02, 0.01, 1)), "radius": 1900, "mat": "steel", "shade": 5,
           "night": [-60, 70], "nightmat": "night", "nightshade": 1}
    def big(dx, dy):
        return [[cx + dx, cy + dy, 40, 2, isel, 0], [cx - 70 + dx, cy + 5, 30, 1, im, 0],
                [cx + 90, cy - 50 + dy, R.MARK_EDGE_HALF, 1, im, 0], [8 + dx, cy, 25, 3, isel, 0],
                [w - 5, 10 + dy, 20, 1, im, 0], [cx + 2 * dx, cy - dy, R.MARK_EDGE_HALF - 1, 2, isel, 0],
                [cx + 3, cy - 2, 70, 1, im, 0], [cx - 40, h - 3 + dy, 60, 3, isel, 0]]
    sc = R.ship_scene("gunship", 700, P[2], 0, (30, 5)); sc["backdrop"] = plb; sc["lines"] = lines
    for k, (dx, dy) in enumerate([(0, 0), (4, -3), (9, 2), (9, 2)]):
        out.append(("NV big markers %d" % k, dict(copy.deepcopy(sc), navx={"markers": big(dx, dy)})))
    out.append(("NV big markers small", dict(copy.deepcopy(sc), navx={"markers": mk(2, 1)})))
    out.append(("NV big markers ship", dict(R.ship_scene("station", 400, P[3], 0, (-20, 8)),
                                             navx={"markers": big(-3, 4)[:6]})))
    out.append(("NV big markers gone", dict(copy.deepcopy(sc), navx={})))
    # streaks: scattered (no streak), then a jump's speeds, a turn, dots again
    sc = {"objects": [], "light": L, "dust": [[0, 0, 0]] * 16, "dseed": 0, "navx": {"streak": True}}
    out.append(("NV streak scatter", sc))
    for k, mo in enumerate([{"move": 60}, {"move": 160}, {"move": 255}, {"move": 255},
                            {"move": 400}, {"move": 90, "yaw": 300}, {"move": 30}]):
        out.append(("NV streak %d" % k, dict(copy.deepcopy(sc), motion=mo, CONT=True)))
    pl = {"kind": "planet", "dir": R.unit((0.05, -0.04, 1)), "radius": 700, "mat": "steel", "shade": 5,
          "night": [-90, 40], "nightmat": "night", "nightshade": 1, "phase": 60}
    out.append(("NV streak planet", dict(copy.deepcopy(sc), backdrop=pl, motion={"move": 200}, CONT=True)))
    out.append(("NV streak off", dict(copy.deepcopy(sc), navx={}, motion={"move": 40}, CONT=True)))
    # a LARGE object: x1.25 (g 8), more, its edges past the view's
    for k, (mdl, rng, grow, off) in enumerate([("station", 300, 8, (0, 0)), ("station", 300, 8, (-160, 0)),
                                                ("station", 300, 8, (150, 40)), ("gunship", 300, 8, (0, -90)),
                                                ("station", 320, 0, (20, 60)), ("station", 300, 12, (10, 0)),
                                                ("raider", 300, 8, (0, 0))]):
        sc = R.ship_scene(mdl, rng, P[k % len(P)], 0, off)
        sc["objects"][0].update(big=True, grow=grow)
        sc["navx"] = {}
        if k == 2:
            sc["backdrop"] = dict(pl, dir=R.unit((0.1, 0.05, 1)), radius=1024)
        out.append(("NV big %d" % k, sc))
    # a planet's PHASE: full .. the rim's crescent, every quadrant, 14 degrees
    for k, (ph, nv, r) in enumerate([(127, [60, 40], 700), (100, [-80, 30], 700), (40, [20, -100], 900),
                                     (-30, [-60, -70], 520), (-80, [110, 10], 1024), (-127, [0, 100], 700),
                                     (2, [-100, 0], 300), (-128, [30, 30], 140), (70, [127, 127], 1024),
                                     (-100, [-127, 1], 60)]):
        sc = R.ship_scene("fighter", 3000, P[k % len(P)], 0, (300 - 70 * k, 80))
        sc["backdrop"] = dict(pl, dir=R.unit((0.04 * k - 0.2, 0.03, 1)), radius=r, night=nv, phase=ph)
        sc["navx"] = {}
        out.append(("NV phase %d" % ph, sc))
    sc = {"objects": [], "light": L, "backdrop": dict(pl, radius=1024, phase=-60), "navx": {},
          "interlace": True}
    out.append(("NV phase IL", sc))
    out.append(("NV phase edge", {"objects": [], "light": L, "navx": {},
                                   "backdrop": dict(pl, dir=R.unit((0.42, -0.2, 1)), radius=1024, phase=90)}))
    out.append(("NV phase off", {"objects": [], "light": L, "backdrop": dict(pl, radius=1024, phase=90)}))
    # ...ROLLED (the turned N-gon, rrrender.planet_turn): the light turned a
    # few degrees at a time - inside one of the old vertex steps (22.5 to 45
    # degrees) and across them - crescent, half and gibbous; N 16, 12 and 8
    import math as _m
    for k, (deg, ph, r) in enumerate([(0, -60, 1024), (2, -60, 1024), (5, -60, 1024), (9, -60, 1024),
                                      (12, -60, 1024), (23, -60, 1024), (24, 0, 1024), (47, 70, 1024),
                                      (101, 70, 420), (104, 70, 420), (137, -90, 420), (200, 40, 180),
                                      (203, 40, 180), (271, -30, 180), (333, 100, 700)]):
        nv = [int(round(110 * _m.sin(_m.radians(deg)))), int(round(110 * _m.cos(_m.radians(deg))))]
        out.append(("NV phase roll %d %d" % (deg, ph), {
            "objects": [], "light": L, "navx": {},
            "backdrop": dict(pl, dir=R.unit((0.03, 0.02, 1)), radius=r, night=nv, phase=ph)}))
    out.append(("NV phase roll off", {"objects": [], "light": L,
                                      "backdrop": dict(pl, radius=1024, night=[57, 95], phase=-60)}))
    # the SUB-WINDOW: the viewfinder's turning model (17.12), a planet, then back
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    sw, sh = (176, 120) if g["fmt"] == "1bpp" else (96, 72)
    sub = [((w - sw) // ppb // 2) & ~1, ((h - sh) // 2) & ~3, sw // ppb, sh]
    for k in range(4):
        sc = R.ship_scene("station", 300, ("turn", 16 * k, 20, 0), 0)
        sc["navx"] = {"sub": sub}
        out.append(("NV sub station %d" % k, dict(sc, NOGLASS=k == 0)))
    for k in range(3):
        sc = R.ship_scene("gunship", 300, ("turn", 16 * k + 8, 10, 0), 0)
        sc["navx"] = {"sub": sub}
        out.append(("NV sub gunship %d" % k, sc))
    out.append(("NV sub planet", {"objects": [], "light": L, "navx": {"sub": sub},
                                  "backdrop": dict(pl, dir=[0, 0, 16384], radius=600, phase=-50)}))
    sub2 = [sub[0] + 2, sub[1] + 4, sub[2] - 2, sub[3] - 8]
    out.append(("NV sub moved", dict(R.ship_scene("raider", 300, P[2], 0), navx={"sub": sub2}, NOGLASS=True)))
    out.append(("NV sub off", dict(R.ship_scene("raider", 900, P[2], 0), navx={}, NOGLASS=True)))
    out.append(("NV sub plain", dict(R.ship_scene("raider", 900, P[3], 0), NOGLASS=True)))
    # streaks into a SUB-WINDOW after the whole view's: ends left outside the
    # window are no streak (17.9); then the whole view again (the glass is
    # the panel's from the first window on: not compared)
    sc = {"objects": [], "light": L, "dust": [[0, 0, 0]] * 16, "dseed": 0, "navx": {"streak": True},
          "NOGLASS": True}
    out.append(("NV streak2 scatter", sc))
    out.append(("NV streak2 0", dict(copy.deepcopy(sc), motion={"move": 160}, CONT=True)))
    out.append(("NV streak sub", dict(copy.deepcopy(sc), navx={"streak": True, "sub": sub},
                                      motion={"move": 120}, CONT=True)))
    out.append(("NV streak sub 2", dict(copy.deepcopy(sc), navx={"streak": True, "sub": sub},
                                        motion={"move": 180, "yaw": -200}, CONT=True)))
    out.append(("NV streak full", dict(copy.deepcopy(sc), motion={"move": 140}, CONT=True)))
    return out

def props_scenes():
    """REGULUS-SPEC 11.6 (Wave N7): the GUEST SLOT. Every prop at a near
    range, a turned pose; the levels; a LARGE station-class prop and the
    gate filling the view; a prop and a ship together; the same prop again
    (held: no load) and an id past the directory (not drawn); the
    viewfinder's sub-window turning one. Each scene's 'GL' is the guest
    loads it must cost (r3_gloads' step)."""
    import rrmodel as RM
    P = R.SHEET_POSES + [("roll", 37, 90, 200), ("odd", 201, 77, 13)]
    w, h = g["w"], g["h"]
    out = []
    for k, (i, name) in enumerate(sorted(RM.PROP_IDS.items())):
        if i in RM.PROP_EMPTY:      # (P1: an empty row - R3D's own, below)
            continue
        sc = R.ship_scene(i, 300 + 150 * (k % 3), P[k % len(P)], 0, ((k % 5) * 20 - 40, (k % 3) * 10 - 10))
        sc["GL"] = 1                # (by ID: "pod" by name is R3D's own 4, RR_ABI 73)
        out.append(("PR %d %s" % (i, name), sc))
    for lv, rng in ((0, 1500), (1, 4000), (2, 12000)):
        out.append(("PR lanegate L%d" % lv, dict(R.ship_scene("lanegate", rng, P[1], lv), GL=int(lv == 0))))
    sc = R.ship_scene("lanegate", 300, ("front", 90, 0, 0), 0)   # the way through, head on
    out.append(("PR lanegate through", dict(sc, GL=0)))
    sc = R.ship_scene("refinery", 300, P[2], 0, (10, 0))
    sc["objects"][0].update(big=True, grow=8)
    sc["navx"] = {}
    out.append(("PR refinery big", dict(sc, GL=1)))
    sc = R.ship_scene("beacon", 700, P[0], 0, (-60, 10))
    sc["objects"].insert(0, R.ship_scene("fighter", 900, P[3], 0, (80, -20))["objects"][0])
    out.append(("PR beacon and a ship", dict(sc, GL=1)))
    out.append(("PR beacon held", dict(copy.deepcopy(sc), GL=0)))
    sc = R.ship_scene("rock1", 600, P[4], 0)
    sc["objects"][0]["model"] = 16 + len(RM.PROP_IDS)          # past the directory
    out.append(("PR no such prop", dict(sc, GL=0, SKIPOBJ=True)))
    sc = copy.deepcopy(out[-3][1])                              # the beacon and the ship
    out.append(("PR held past no prop", dict(sc, GL=0)))        # again: the refused id
    sc = R.ship_scene("beacon", 500, P[1], 0, (30, -10))        # left the slot alone
    sc["objects"].insert(0, None)                               # FLT's empty object 0
    out.append(("PR empty object first", dict(sc, GL=0)))       # (model 0FFh) before a
    out.append(("PR empty object held", dict(copy.deepcopy(sc), GL=0)))     # prop, held
    # RRSOL_PERSP (REGULUS-SPEC 11.3.3, RR_ABI 35): the lanegate's ring FLOWN
    # THROUGH in true perspective - three passages (off axis, rolled, on
    # axis) frame after frame from 3 km to behind the eye: clipped by the
    # near plane and the view's sides, the whole view its box; beside a
    # ship; a second PERSP object not drawn; one wholly beside the view
    # culled; a flash
    def ring(c, ang):
        r = max(1, int(sum(x * x for x in c) ** 0.5))
        return {"model": "lanegate", "persp": True,
                "centre": list(c), "basis": [list(b) for b in R.euler_basis(*ang)], "range": r}
    gl = 1
    for nm, (cx, cy), ang, zs in (
            ("off", (110, 70), (70, 5, 9), (3000, 1200, 500, 330, 240, 170, 120, 80, 40, 10, -40)),
            ("rolled", (-150, 40), (58, -7, 40), (600, 240, 120, 60, 20, 0)),
            ("axis", (0, 0), (64, 0, 0), (300, 100, 30))):
        for z in zs:
            out.append(("PR persp %s %d" % (nm, z),
                        {"objects": [ring((cx, cy, z), ang)], "light": L, "GL": gl}))
            gl = 0
    # A SEQUENCE (REGULUS-SPEC 11.3.3.1): a passage frame after frame at a
    # game's step - each page's erase is its own frame two back, and the box
    # is the faces' - then the ring out of the view to the left, back in,
    # out below, back, and the frames just past it
    for z in range(1300, -140, -45):
        out.append(("PR persp seq %d" % z, {"objects": [ring((20, 75, z), (66, 3, 6))],
                                            "light": L, "GL": 0}))
    for k, (cx, cy, z) in enumerate(((-90, 30, 260), (-900, 30, 250), (-2600, 30, 240),
                                     (-700, 30, 230), (-60, 30, 220), (0, 1500, 210),
                                     (0, 90, 200), (10, 60, 140), (10, 60, 60),
                                     (10, 60, -20), (10, 60, -90))):
        out.append(("PR persp out-in %d" % k, {"objects": [ring((cx, cy, z), (64, -4, 11))],
                                               "light": L, "GL": 0}))
    sc = R.ship_scene("fighter", 900, P[3], 0, (80, -20))
    sc["objects"].append(ring((60, -40, 200), (70, 5, 9)))
    out.append(("PR persp and a ship", dict(sc, GL=0)))
    out.append(("PR persp flash", dict(copy.deepcopy(sc), flash=[1, 2], GL=0)))
    out.append(("PR persp two", {"objects": [ring((-200, 30, 900), (64, 3, 0)), ring((100, 0, 150), (70, 5, 9))],
                                 "light": L, "GL": 0}))
    out.append(("PR persp beside", {"objects": [ring((-3000, 0, 500), (64, 0, 0))], "light": L, "GL": 0}))
    out.append(("PR persp gone", dict(R.ship_scene("raider", 900, P[2], 0), GL=0)))
    # THE LIVERIES (REGULUS-SPEC 11.6.3, RR_ABI 99): a prop hull in a
    # faction's livery, held, in another livery (a reload), as authored; one
    # of R3D's own ships liveried through the guest slot, held, then plain
    # (its own blob: no load); the station refuses one; a livery past the
    # trailer draws as authored (still a load); a liveried hull's flash
    def liv(nm, k, rng, pose, gl, **kw):
        sc = R.ship_scene(nm, rng, P[pose], 0, (20, -10))
        sc["objects"][0]["livery"] = k
        return dict(sc, GL=gl, **kw)
    out.append(("PR liv prowler 4", liv("prowler", 4, 400, 1, 1)))
    out.append(("PR liv prowler 4 held", liv("prowler", 4, 600, 2, 0)))
    out.append(("PR liv prowler 2", liv("prowler", 2, 400, 3, 1)))
    out.append(("PR liv prowler 0", liv("prowler", 0, 400, 1, 1)))
    out.append(("PR liv jalopy 6", liv("jalopy", 6, 450, 0, 1)))
    out.append(("PR liv talon 3", liv("talon", 3, 450, 4, 1)))
    out.append(("PR liv fighter 3", liv("fighter", 3, 400, 1, 1)))
    out.append(("PR liv fighter 3 held", liv("fighter", 3, 900, 2, 0)))
    out.append(("PR liv fighter plain", liv("fighter", 0, 400, 1, 0)))
    out.append(("PR liv gunship 5", liv("gunship", 5, 500, 3, 1)))
    out.append(("PR liv station 1", liv("station", 1, 900, 1, 0)))
    out.append(("PR liv frigate past", liv("frigate", 15, 500, 2, 1)))
    out.append(("PR liv bigbox 5 flash", liv("bigbox", 5, 500, 0, 1, flash=[2, 0])))
    # (before the sub-window: after it the glass is the panel's, 17.9)
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    sw, sh = (176, 120) if g["fmt"] == "1bpp" else (96, 72)
    sub = [((w - sw) // ppb // 2) & ~1, ((h - sh) // 2) & ~3, sw // ppb, sh]
    for k in range(3):
        sc = R.ship_scene("spindle", 300, ("turn", 16 * k, 20, 0), 0)
        sc["navx"] = {"sub": sub}
        out.append(("PR sub spindle %d" % k, dict(sc, NOGLASS=k == 0, GL=int(k == 0))))
    out.append(("PR sub off", dict(R.ship_scene("raider", 900, P[2], 0), navx={}, NOGLASS=True, GL=0)))
    return out


def lstoff(label):
    Ls = open(os.environ.get("R3LST") or {"herc": "build/rr3dh.lst", "cga": "build/rr3dc.lst", "planar16": "build/rr3dp.lst",
                                         "hercpage": "build/rr3dk.lst"}[adapter]).read().split("\n")
    for i, l in enumerate(Ls):
        if re.search(r"(^|\s)%s:" % re.escape(label), l):
            for l2 in Ls[i + 1:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
TEND = lstoff("r3_t_end")


def bssoff(use):
    """A bss word's offset, off the listing line that USES it (an equ chain
    has no line of its own): the first bracketed operand's relocated word."""
    Ls = open(os.environ.get("R3LST") or {"herc": "build/rr3dh.lst", "cga": "build/rr3dc.lst", "planar16": "build/rr3dp.lst",
                                         "hercpage": "build/rr3dk.lst"}[adapter]).read().split("\n")
    for l in Ls:
        if use in l:
            mm = re.search(r"\[([0-9A-F]{2})([0-9A-F]{2})\]", l)
            return int(mm.group(2) + mm.group(1), 16)
GLOADS = bssoff("inc word [r3_gloads]")


def spine_fend():
    """The spine's frame loop's end (the TAP before "call rr_mailbox ...
    between frames"): a new packet is written there, never wherever a
    pause happens to land - R3D's frame reads the packet in more than one
    place (r3_ilframe's backdrop kind and interlace come before the SEQ
    test), so a packet written between them was drawn with the last
    packet's interlace state, on a wall-clock chance"""
    Ls = open("build/regulus.lst").read().split("\n")
    k = next(n for n, ln in enumerate(Ls) if "call rr_mailbox" in ln and "between frames" in ln)
    while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", Ls[k]):
        k -= 1
    return int(re.match(r"\s*\d+ ([0-9A-F]{8})", Ls[k]).group(1), 16)


FEND = spine_fend()
nbad = 0
PRIMARY = os.environ.get("RRPRIMARY")     # "herc": a two-card machine's Hercules
with os88ui.boot("build/os8088-360.img", apps=os.environ.get("RRIMG", "build/regulus360.img"), machine=machine,
                 quick=PRIMARY is None) as ui:
    m = ui.m
    if PRIMARY:                     # made the primary (Single desktop), so the window is on it:
        sys.path.insert(0, os.path.join(REPO, "tests"))  # R3D into COMPOSE, the copy (8.4)
        import dispcp, os88sym
        S = os88sym.linear
        cards = {c["idx"]: c for c in m.cards()}
        want = dispcp.PRIMARY_CARD[PRIMARY]
        card = [i for i, c in cards.items() if c["type"] == want][0]
        kind = [k for k, v in dispcp.KIND_CARD.items() if v == want][0]
        if m.read(S("vid_kind"), 1)[0] != kind:
            dispcp.open_panel(m, ui.mo, S, os88marty.settle)
            dispcp.set_primary(m, ui.mo, S, os88marty.settle,
                               dispcp.adapter_row(m.read(S("vid_avail"), 1)[0], kind), card=card)
            dispcp.close_panel(m, ui.mo, S, os88marty.settle, card=card)
        ui.card = card
    ui.path("B:/REGULUS.O88")
    os88marty.keystroke(m, "Enter")
    p = rrprobe.Probe(m)
    d = p.wait(lambda d: d["bracket"] and d["frames"] > 3, "flying", guest=60)
    p.command(rrprobe.CMDS["mode"], K["RRMO_SETUP"])         # (off the title: its
    p.wait_ticks(4)                 # plate, inside the view, goes - 15.9)
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_W1"])   # FLT off: the host owns SCENE
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_M1"])   # ...and SHL's packets off
    scn, comp = d["segs"]["SCENE"], d["segs"]["COMPOSE"]
    prev = None
    bypage = {}                     # (a page mode: each page's last frame)
    state = None
    kstate = {}                     # (the ships kept: R3D's records, 11.3.6)
    pnoglass = False
    psub = None
    pages = set()
    nglass = 0
    # THE GLASS (1bpp, 2bpp): once VID has presented a frame or two past the
    # one drawn (the next ones draw nothing: the packet is pinned), the
    # view on the card is COMPOSE's - VID's dirty-list copy, interlaced
    # rectangles (8.2) included
    VSEG, VY, VXB = (0xB000, 16, 17) if adapter == "herc" else (0xB800, 8, 8)
    def glass(fr_, f0, rect=None):
        global nglass
        p.wait(lambda d: d["frames"] >= f0 + 3, "VID to present", guest=20)
        m.pause()
        bad_ = []
        for y in range(g["h"]):
            s_ = VY + y
            off = ((s_ & 3) * 0x2000 + (s_ >> 2) * 90 if adapter == "herc"
                   else (s_ & 1) * 0x2000 + (s_ >> 1) * 80) + VXB
            row = bytes(m.read(m.lin(VSEG, off), g["stride"]))
            want_ = bytes(fr_.buf[y * g["stride"]:(y + 1) * g["stride"]])
            if rect is not None:        # a sub-window: the bytes VID copied (the
                xs = [x for r in rect if r[1] <= y < r[3] and (len(r) == 4 or (y - r[1]) % 2 == 0)
                      for x in range(r[0], r[2])]       # rest is the panel's)
                row, want_ = bytes(row[x] for x in xs), bytes(want_[x] for x in xs)
            if row != want_:
                bad_.append(y)
        m.run()
        nglass += bool(bad_)
        return "  glass %s" % ("OK" if not bad_ else "BAD rows %s" % bad_[:10])
    shots = os.environ.get("RREXACT_SHOTS")     # a dir: the glass after each
    shotre = re.compile(os.environ.get("RREXACT_SHOTRE", r"TP \w+ \d (full|fast)$"))
    pname = None                                # matching scene, to LOOK at
    for i, (name, sc) in enumerate(poses()):
        if prev is not None and not PAGED:
            print("   (scene %d on the glass)%s" % (i - 1, glass(prev, f0, psub) if not pnoglass
                                                       else "  glass not compared (a sub-window changed)"), flush=True)
        if sc.pop("CONT", False) and state is not None:
            sc = dict(sc, dust=state["dust"], dseed=state["dseed"])
        noglass = sc.pop("NOGLASS", False)
        gl = sc.pop("GL", None)         # the guest loads this scene costs (11.6)
        skipobj = sc.pop("SKIPOBJ", False)
        seq = 100 + i
        sc = dict(sc, seq=seq)          # (a flare's twinkle reads RRSC_SEQ)
        if m.stopped():                 # written at a frame's END, between
            m.run()                     # frames (spine_fend), never inside one
        m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": FEND}])
        m.wait_stop(60)
        if shots and pname is not None and shotre.search(pname):
            for _ in range(2):          # (a page flips at the next frame)
                m.run()
                m.wait_stop(60)
            os.makedirs(shots, exist_ok=True)
            wdt_, h_, d_ = m.fbuf()
            os88marty.write_png_rgb(os.path.join(shots, "%s_%s.png" % (adapter, pname[3:].replace(" ", "_"))),
                                    wdt_, h_, d_)
        pname = name
        if sc.get("navx") is not None:  # the NAV extension at RRSNX (17.9)
            m.write(m.lin(scn, K["RRSNX"]), R.pack_navx(sc))
        m.write(m.lin(scn, 0), R.pack_scene(sc, flags=K["RRSF_EXT"], seq=seq))
        w2 = p.block()["slots"]["W2"][0]
        gl0 = struct.unpack("<H", bytes(m.read(m.lin(w2, GLOADS), 2)))[0]
        m.breakpoints([{"type": "execseg", "seg": w2, "off": TEND}])
        m.run()
        while True:
            m.wait_stop(60)
            if struct.unpack("<H", bytes(m.read(m.lin(scn, K["RRSC_DRAWN"]), 2)))[0] == seq:
                break
            m.run()
        dl = bytes(m.read(m.lin(comp, 0), K["RR_COMP_PIX"]))
        ldl = bytes(m.read(m.lin(comp, K["RRD_LRECT"]), 4 * 255)) if "RRD_LRECT" in K else b""
        pk = bytes(m.read(m.lin(scn, 0), K["RRSC_SIZE"]))
        gl1 = struct.unpack("<H", bytes(m.read(m.lin(w2, GLOADS), 2)))[0]
        m.breakpoints([])
        if skipobj:                     # an id R3D must not draw: the
            sc = dict(sc, objects=[None] * len(sc["objects"]))  # reference draws none
        sa = R.advance(sc, g)
        if PAGED:                       # the page's own last frame: the KEEP
            hseg_ = struct.unpack("<H", dl[K["RRD_HSEG"]:K["RRD_HSEG"] + 2])[0]
            fr = R.render(sa, g, bypage.get(hseg_), kstate)     # rule reads it
            bypage[hseg_] = fr                                  # (11.3.5)
        else:
            fr = R.render(sa, g, prev, kstate)  # (kstate: the ships kept, 11.3.6)
        if P16:
            hseg = struct.unpack("<H", dl[K["RRD_HSEG"]:K["RRD_HSEG"] + 2])[0]
            assert dl[K["RRD_DREW"]] == 1, "R3D did not mark the page drawn"
            vseg = 0xA000
            base = (hseg - vseg) * 16
            pl = m.planes(offset=base, length=8000)
            pix = b"".join(bytes(pl[q][(8 + y) * 40 + 4:(8 + y) * 40 + 36]) for q in range(4) for y in range(g["h"]))
            want = b"".join(fr.planes())
            pages.add(hseg)
        elif PG:
            hseg = struct.unpack("<H", dl[K["RRD_HSEG"]:K["RRD_HSEG"] + 2])[0]
            assert dl[K["RRD_DREW"]] == 1, "R3DH did not mark the page drawn"
            rows = fr.card()
            pix = b"".join(bytes(m.read(m.lin(hseg, off), len(r))) for off, r in rows)
            want = b"".join(r for _, r in rows)
            pages.add(hseg)
        else:
            n = K["RR_COMP_PIX"] + g["h"] * g["stride"]
            got = bytes(m.read(m.lin(comp, 0), n))
            want = bytes(fr.buf)
            pix = got[K["RR_COMP_PIX"]:]
        f0 = p.block()["frames"]
        m.run()
        nx_ = sc.get("navx")
        if PAGED and nx_ and nx_.get("sub"):   # a page: the window's bytes are
            xb_, y0_, wb_, h_ = nx_["sub"]     # R3D's, the rest the panel's
            rb = 32 if P16 else g["stride"]
            keep = [j for j in range(len(want)) if y0_ <= (j // rb) % g["h"] < y0_ + h_
                    and xb_ <= j % rb < xb_ + wb_]
            pix = bytes(pix[j] for j in keep)
            want = bytes(want[j] for j in keep)
        bad = sum(1 for a, b in zip(pix, want) if a != b)
        lit = sum(1 for b in want if b)
        ok = bad == 0
        info = "%2d %-26s %s %4d bytes differ of %d (%d lit)" % (i, name[:26], "OK " if bad == 0 else "BAD", bad, len(want), lit)
        if bad:
            rows = sorted(set((j // (32 if P16 else g["stride"])) % g["h"] for j, (a, b) in enumerate(zip(pix, want)) if a != b))
            info += " rows %s" % rows[:12]
            open("%s/bad_%s_%d.bin" % (OUT, adapter, i), "wb").write(pix)
            json.dump(sc, open("%s/bad_%s_%d.json" % (OUT, adapter, i), "w"))
        RR = K["RRD_RECT"]; RDU = K["RRD_DUST"]
        IL = K["RRDR_ILACE"]           # an interlaced rectangle: y even, h rows
        gotd = [(dl[RR+4*k], dl[RR+1+4*k], dl[RR+4*k]+(dl[RR+2+4*k] & ~IL), dl[RR+1+4*k]+2*dl[RR+3+4*k]-1, 1)
                if dl[RR+2+4*k] & IL else
                (dl[RR+4*k], dl[RR+1+4*k], dl[RR+4*k]+dl[RR+2+4*k], dl[RR+1+4*k]+dl[RR+3+4*k])
                for k in range(dl[0] & ~K["RRDN_ILACE"])]
        # RRDN_ILACE in the count: exactly when the list ends with interlaced
        # rectangles (VID's door to its interlaced pass, REGULUS-SPEC 5.4, 8.2)
        nflag = P16 or bool(dl[0] & K["RRDN_ILACE"]) == any(len(r) == 5 for r in gotd)
        gotdots = [(dl[RDU+2*k+1], dl[RDU+2*k]) for k in range(dl[1])]
        if prev is not None and not PAGED:
            NL = K.get("RRD_NLRECT")
            if NL is not None:
                LR = K["RRD_LRECT"]
                ln_ = dl[NL]
                lb = ldl
                gotl = [(lb[4*k], lb[4*k+1], lb[4*k]+lb[4*k+2], lb[4*k+1]+lb[4*k+3]) for k in range(ln_)]
                lok = gotl == [tuple(r) for r in fr.ldirty]
                if not lok:
                    info += "  LINES BAD got %s want %s" % (gotl[:8], fr.ldirty[:8])
            else:
                lok = True
            dok = lok and nflag and gotd == [tuple(r) for r in fr.dirty] and gotdots == list(fr.dots)
            ok = ok and dok
            info += "  list %s" % ("OK" if dok else "BAD got %s %s want %s %s" % (gotd, gotdots[:6], fr.dirty, fr.dots[:6]))
        if sa.get("dust"):
            gs = R.unpack_scene(pk)[0]
            sok = gs["dust"] == sa["dust"] and gs["dseed"] == sa["dseed"]
            ok = ok and sok
            info += "  dust %s (%d dots)" % ("OK" if sok else "BAD", len(fr.dustdots))
            if not sok:
                info += " got %s want %s" % (gs["dust"][:3], sa["dust"][:3])
        if gl is not None:
            gok = (gl1 - gl0) & 0xFFFF == gl
            ok = ok and gok
            info += "  guest loads %d %s" % ((gl1 - gl0) & 0xFFFF, "OK" if gok else "BAD want %d" % gl)
        nbad += not ok
        print(info, flush=True)
        prev = fr
        state = sa
        pnoglass = noglass
        psub = ([tuple(r) for r in fr.dirty] + [tuple(r) for r in fr.ldirty]
                if (sc.get("navx") or {}).get("sub") else None)
    if prev is not None and not PAGED:
        print("   (scene %d on the glass)%s" % (i, glass(prev, f0, psub) if not pnoglass
                                               else "  glass not compared (a sub-window changed)"), flush=True)
    if os.environ.get("RREXACT_DUMP"):  # (R3D's slot as the scenes left it:
        seg = p.block()["slots"]["W2"][0]   # every site it patched in its own
        m.pause()                           # image, REGULUS-SPEC 7.4)
        try:
            open(os.environ["RREXACT_DUMP"], "wb").write(bytes(m.read(seg << 4, 0xA000)))
        finally:
            m.run()
    wdt, h, data = m.fbuf()
    os88marty.write_png_rgb("%s/exact_%s.png" % (OUT, adapter), wdt, h, data)
    if PAGED:                       # BOTH pages drawn and pinned, not one
        print("pages drawn:", sorted("%04X" % x for x in pages))
        if len(pages) != 2:
            print("PAGES BAD: %d page(s) drawn, want 2" % len(pages))
            nbad += 1
print("EXACT %s: %s%s" % (adapter, "ALL OK" if nbad == 0 else "%d BAD" % nbad,
                         "" if PAGED else "; glass %s" % ("ALL OK" if nglass == 0 else "%d BAD" % nglass)))
