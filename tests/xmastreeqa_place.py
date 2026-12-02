#!/usr/bin/env python3
"""xmastreeqa_place.py - qa1: every surface, by mouse, on the 640 KB VGA XT.

London (R04: fireplace, mantel, sill) with Scrawny Spruce (T09, the sparse
tree). Positions come from the package's own live meta (canopy grid, surface
grid, shelves, topper anchors); results are read back from the scene arrays.

  tree ornaments on branches, refused in a gap (preview valid vs invalid);
  every tree ornament type; colour variant before placing; topper snapping
  to its anchor; tinsel + bead garlands and a light string on their paths;
  wreath on a wall (refused on the floor); stocking hung from the mantel;
  candles on a shelf; gifts on the floor (refused on a wall); rug; tree
  skirt snapping to the tree base; the cat (one only) and its idle frames;
  select by click; recolour by swatch and C; front/back with ] and [; nudge
  by arrows and Shift+arrows; drag = one undo step; Del removes.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-place.json")
rep = {"checks": []}
S_TREE_B, S_TOPPER_B, S_DRAPE_B, S_STRING_B = 4, 5, 6, 7
S_WALL_B, S_SHELF_B, S_FLOOR_B, S_FBACK_B = 0, 1, 2, 3


def check(name, ok, detail=""):
    rep["checks"].append([name, bool(ok), str(detail)[:400]])
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, str(detail)[:300]), flush=True)


def hover(D, lx, ly):
    x, y = D.disp(lx, ly)
    D.mo.to(x, y)
    guest(D.m, 0.6)
    D.drain()


def place(D, def_, lx, ly, expect=True, label=None, var=None):
    """pick def (if not the tool), hover, click at room-logical (lx, ly)"""
    place.prev = D.scene()["items"]
    if D.tool() != def_:
        D.pick(def_)
    if var is not None and D.find(A_SWATCH, var) is not None:
        D.click(A_SWATCH, var)
    n0 = D.scene()["n"]
    hover(D, lx, ly)
    pv = D.preview()
    x, y = D.disp(lx, ly)
    D.mo.click(x, y)
    guest(D.m, 0.4)
    D.drain()
    sc = D.scene()
    key = lambda i: (i["slot"], i["def_"], i["var"], i["x"], i["y"], i["attach"])  # noqa: E731
    new = [it for it in sc["items"] if key(it) not in [key(i) for i in place.prev]] if sc["n"] > n0 else []
    place.prev = sc["items"]
    nm = label or deco(def_)["name"]
    if expect:
        check("%s placed at (%d,%d)" % (nm, lx, ly), sc["n"] == n0 + 1 and pv["valid"] == 1,
              "preview=%s new=%s msg=%r" % (pv, new, D.msg()))
    else:
        check("%s refused at (%d,%d)" % (nm, lx, ly), sc["n"] == n0 and pv["valid"] == 0,
              "preview=%s msg=%r" % (pv, D.msg()))
    return (new[0] if new else None), pv, D.msg()


place.prev = []


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        D.click(A_NEW, settle=1.5)
        choose(D, 4, S_TREE)
        choose(D, 9, S_EDIT)
        D.drain(180)
        guest(m, 2)
        sc = D.scene()
        check("London + Scrawny Spruce, bare", sc["room"] == 4 and sc["tree"] == 9 and sc["n"] == 0 and sc["fx"] == 0,
              {k: sc[k] for k in ("room", "tree", "n", "fx")})
        D.shot("vga-initial", box=(0, 38, 640, 416), evidence=True)
        rm, tm = D.room_meta(), D.tree_meta()
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        rep["meta"] = dict(room=rm, tree=tm, tree_xy=(tx, ty), grid=(gw, gh, len(cells)))
        print("meta", rep["meta"])
        sy = tm["stand_y"]
        # ---- a bauble in a gap of the sparse tree: refused; on a branch: placed
        def near(c, r):
            return any((c[0] + dx, c[1] + dy) in cells for dx in range(-r, r + 1) for dy in range(-r, r + 1))
        xs = [c[0] for c in cells]
        gaps = [(cx, cy) for cy in range(2, min(gh, sy // 4) - 2) for cx in range(min(xs), max(xs) + 1)
                if not near((cx, cy), 3) and any(c[1] == cy for c in cells)]
        mid = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))
        check("the sparse tree has gaps between its whorls", len(gaps) > 0, len(gaps))
        g = gaps[len(gaps) // 2]
        D.pick(1)
        hover(D, tx + g[0] * 4 + 2, ty + g[1] * 4 + 2)
        D.shot("vga-preview-invalid", box=(0, 38, 448, 336), evidence=False)
        it, pv, msg = place(D, 1, tx + g[0] * 4 + 2, ty + g[1] * 4 + 2, expect=False, label="bauble in a gap")
        x0, y0 = D.disp(tx + g[0] * 4 - 30, ty + g[1] * 4 - 30)
        D.shot("vga-preview-invalid", box=(x0, y0, 64, 64), zoom=3, evidence=True)
        c = mid[0]
        it, pv, msg = place(D, 1, tx + c[0] * 4 + 2, ty + c[1] * 4 + 1, label="bauble on a branch")
        hover(D, tx + mid[6][0] * 4 + 2, ty + mid[6][1] * 4 + 1)
        x0, y0 = D.disp(tx + mid[6][0] * 4 - 30, ty + mid[6][1] * 4 - 30)
        D.shot("vga-preview-valid", box=(x0, y0, 64, 64), zoom=3, evidence=True)
        if it:
            check("the bauble is stored tree-local on a TREE surface", it["attach"] & 15 == S_TREE_B, it)
            check("its hook is on a canopy cell", (it["x"] // 4, it["y"] // 4) in cells, it)
        # every tree ornament type, spaced over the canopy (the dense rows)
        spots = sorted(cells, key=lambda c: (c[1], c[0]))
        used = [c]
        def far_spot(minsep=5):
            for s in spots[::-1] if len(used) % 2 else spots:
                if s[1] * 4 < sy - 8 and all(abs(s[0] - u[0]) + abs(s[1] - u[1]) >= minsep for u in used):
                    used.append(s)
                    return s
            return None
        for d in (2, 3, 4, 5, 6, 7, 8, 9):
            s = far_spot()
            if s is None:
                check("room for %s on the canopy" % deco(d)["name"], False)
                continue
            place(D, d, tx + s[0] * 4 + 2, ty + s[1] * 4 + 1, var=1 if deco(d).get("variants", [""])[1:] else None)
        sc = D.scene()
        vs = {i["def_"]: i["var"] for i in sc["items"]}
        check("the colour picked before placing is the one placed (var 1)",
              all(vs.get(d) == 1 for d in (2, 3, 4, 5, 6, 8, 9) if d in vs), vs)
        # ---- topper: snaps to the anchor
        top = tm["tops"][0]
        it, pv, msg = place(D, 10, tx + top[0] + 9, ty + top[1] + 14, label="star topper near the tip")
        if it:
            check("the topper snapped to topper anchor 0", it["attach"] & 15 == S_TOPPER_B and (it["x"], it["y"]) == tuple(top),
                  (it, top))
        place(D, 11, tx + top[0], ty + top[1] + 6, expect=tm["ntop"] > 1, label="a second topper (angel)")
        # ---- garlands and lights on their paths
        it, pv, msg = place(D, 13, tx + tm["w"] // 2, ty + tm["h"] // 2, label="tinsel garland")
        if it:
            check("tinsel is on a DRAPE path", it["attach"] & 15 == S_DRAPE_B, it)
        it, pv, msg = place(D, 14, tx + tm["w"] // 2, ty + tm["h"] // 3, label="bead garland",
                            expect=tm["ndrape"] > 1)
        rep["bead_msg"] = msg
        if it:
            check("beads are on a DRAPE path", it["attach"] & 15 == S_DRAPE_B, it)
        it, pv, msg = place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="light string")
        if it:
            check("the light string is on a STRING path", it["attach"] & 15 == S_STRING_B, it)
        D.shot("place-tree-dressed", box="room")
        # ---- room items
        grid = D.surface()
        tb = (tx, ty, tx + tm["w"], ty + tm["h"])

        def cell_pt(kind, w=6, h=6, avoid=()):
            for cy in range(42):
                for cx in range(56):
                    x, y = cx * 8 + 4, cy * 8 + 4
                    if all(0 <= cy + dy < 42 and 0 <= cx + dx < 56 and grid[cy + dy][cx + dx] == kind
                           for dy in range(-(h // 2), h - h // 2) for dx in range(-(w // 2), w - w // 2)):
                        if not 48 <= x <= 400:
                            continue
                        if tb[0] - 40 <= x <= tb[2] + 40 and tb[1] - 30 <= y <= tb[3] + 20:
                            continue
                        if any(abs(x - a) < 70 and abs(y - b) < 50 for a, b in avoid):
                            continue
                        return x, y
            return None
        wall = cell_pt(1, 7, 6)
        floor_pts = []
        for _ in range(3):
            p = cell_pt(2, 4, 3, avoid=floor_pts)
            if p:
                floor_pts.append(p)
        print("wall point", wall, "floor points", floor_pts)
        check("the room has a free wall point and floor points", wall and floor_pts, (wall, floor_pts))
        place(D, 25, wall[0], wall[1], label="wreath on a wall")
        place(D, 25, floor_pts[0][0], floor_pts[0][1], expect=False, label="wreath on the floor")
        rep["wreath_floor_msg"] = D.msg()
        hx, hy, hw, hh = rm["heat"]
        mantel = ([s for s in rm["shelves"] if s[0] <= hx and s[1] >= hx + hw] or sorted(rm["shelves"], key=lambda s: s[2]))[0]
        sx = (mantel[0] + mantel[1]) // 2
        it, pv, msg = place(D, 26, sx - 30, mantel[2] + 3, label="stocking on the mantel")
        if it:
            check("the stocking hangs from the shelf line", it["attach"] & 15 in (S_SHELF_B,) and it["y"] == mantel[2],
                  (it, mantel))
        it, pv, msg = place(D, 29, sx + 25, mantel[2] - 3, label="candles on the mantel")
        if it:
            check("the candles stand on the shelf line", it["attach"] & 15 == S_SHELF_B, (it, mantel))
        sill = [s for s in rm["shelves"] if s is not mantel]
        if sill:
            s = sill[0]
            place(D, 29, (s[0] + s[1]) // 2, s[2] - 2, label="candles on the other shelf (sill)")
        fx0, fy0 = floor_pts[0]
        it, pv, msg = place(D, 20, fx0, fy0, label="gift box on the floor", var=2)
        g1 = it
        place(D, 20, wall[0] + 60 if wall[0] < 300 else wall[0] - 60, wall[1], expect=False, label="gift on a wall")
        rep["gift_wall_msg"] = D.msg()
        it, pv, msg = place(D, 21, fx0 + 10, fy0 + 3, label="wide gift overlapping it")
        g2 = it
        place(D, 22, fx0 - 22, fy0 + 1, label="tall gift")
        place(D, 23, fx0 + 30, fy0 + 2, label="gift bag")
        fx1, fy1 = floor_pts[1] if len(floor_pts) > 1 else (fx0 + 80, fy0)
        place(D, 31, fx1, fy1, label="rug")
        it, pv, msg = place(D, 32, tx + tm["w"] // 2 + 30, ty + tm["h"] - 10, label="tree skirt")
        if it:
            bx, by = tx + tm["pivx"], ty + tm["pivy"]
            check("the skirt snapped to the tree base", (it["x"], it["y"]) == (bx, by) or abs(it["x"] - bx) + abs(it["y"] - by) <= 2,
                  (it, (bx, by)))
        fx2, fy2 = floor_pts[2] if len(floor_pts) > 2 else (fx1 + 60, fy1 + 10)
        it, pv, msg = place(D, 24, fx2, fy2, label="cat")
        cat = it
        place(D, 24, fx1, fy1 + 8, expect=False, label="a second cat")
        rep["cat2_msg"] = D.msg()
        check("the second cat's refusal says why", "one" in D.msg().lower() or "cat" in D.msg().lower(), D.msg())
        # drop the tool, then the cat's idle frames over 20 s
        D.key("Escape")
        check("Esc drops the tool and its preview", D.tool() == 0 and D.preview()["on"] == 0, (D.tool(), D.preview()))
        if cat:
            cx, cy = D.disp(cat["x"] - 28, cat["y"] - 31)
            frames = set()
            for k in range(20):
                guest(m, 1.0)
                w, h, px = D.frame()
                crop = bytes(px[((cy + r) * w + cx) * 3:((cy + r) * w + cx + 56) * 3] for r in range(32)) \
                    if False else b"".join(px[((cy + r) * w + cx) * 3:((cy + r) * w + cx + 56) * 3] for r in range(32))
                frames.add(crop)
            check("the cat idles (more than one picture in 20 s)", len(frames) > 1, "%d distinct" % len(frames))
            D.shot("vga-cat", box=(cx - 8, cy - 8, 72, 48), zoom=3, evidence=True)
        # ---- select, recolour, order, nudge, drag, delete
        if g1 and g2:
            pts = item_centre(D, g1)
            D.click_at(*pts)
            sel = D.word("_xt_sel")
            check("a click on an item selects it", sel in (g1["slot"], g2["slot"]), (sel, g1["slot"], g2["slot"]))
            s = sel
            it0 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            D.click(A_SWATCH, 4)
            it1 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            check("a swatch recolours the selection", it1["var"] == 4, (it0["var"], it1["var"]))
            D.key("KeyC")
            it2 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            check("C cycles its colour", it2["var"] == 5, it2["var"])
            seqs = {i["slot"]: i["seq"] for i in D.scene()["items"]}
            D.key("BracketRight")
            seqs2 = {i["slot"]: i["seq"] for i in D.scene()["items"]}
            D.key("BracketLeft")
            seqs3 = {i["slot"]: i["seq"] for i in D.scene()["items"]}
            fl = [i["slot"] for i in D.scene()["items"] if i["attach"] & 15 == S_FLOOR_B]
            check("] brings it to the front of its layer", seqs2[s] == max(seqs2[k] for k in fl), (seqs[s], seqs2[s], {k: seqs2[k] for k in fl}))
            check("[ sends it to the back", seqs3[s] == min(seqs3[k] for k in fl), (seqs3[s], {k: seqs3[k] for k in fl}))
            D.shot("vga-order", box="room")
            # the swatch took the focus (arrows would walk the swatches): give
            # the room the focus again by clicking the selected item
            rep["focus_after_swatch"] = D.focus()
            D.click_at(*item_centre(D, it2))
            check("clicking the item again keeps it selected and focuses the room",
                  D.word("_xt_sel") == s and D.focus()[0] == A_ROOM, (D.word("_xt_sel"), D.focus()))
            u0 = D.word("_xt_hc")
            x0 = it2["x"]
            D.key("ArrowRight")
            it3 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            check("Right nudges it 1 px", it3["x"] == x0 + 1, (x0, it3["x"], D.focus(), D.msg()))
            D.chord("ShiftLeft", "ArrowLeft")
            it4 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            check("Shift+Left nudges it 8 px", it4["x"] == x0 + 1 - 8, (it3["x"], it4["x"]))
            u1 = D.word("_xt_hc")
            # the history holds XT_UNDO_MAX = 24 commands (SPEC table, US-07):
            # once full a new command drops the oldest and the count stays 24
            check("two nudges are two undo steps", u1 == min(u0 + 2, 24), (u0, u1))
            # drag 40 px right: one move command however many mouse events
            px0, py0 = item_centre(D, it4)
            D.slow_drag(px0, py0, px0 + 40, py0)
            it5 = [i for i in D.scene()["items"] if i["slot"] == s][0]
            u2 = D.word("_xt_hc")
            if u1 < 24:
                one = u2 == u1 + 1
            else:                           # history full: ONE Ctrl+Z must undo the whole drag
                D.chord("ControlLeft", "KeyZ")
                one = [i for i in D.scene()["items"] if i["slot"] == s][0]["x"] == it4["x"]
                D.chord("ControlLeft", "KeyY")
                one = one and [i for i in D.scene()["items"] if i["slot"] == s][0]["x"] == it5["x"]
                for _ in range(40):             # undo/redo may drop the selection: PgDn in the room
                    if D.word("_xt_sel") == s:  # walks the items (a click could hit an item on top)
                        break
                    D.key("PageDown")
            check("a drag moves it (one command)", it5["x"] != it4["x"] and one,
                  (it4["x"], it5["x"], u1, u2, D.msg()))
            n0 = D.scene()["n"]
            D.key("Delete")
            sc = D.scene()
            check("Del removes the selection", sc["n"] == n0 - 1 and all(i["slot"] != s for i in sc["items"]),
                  (n0, sc["n"], D.msg()))
        D.key("Escape")
        D.drain()
        guest(m, 2)
        D.shot("vga-decorated", box=(0, 38, 640, 416), evidence=True)
        rep["final"] = D.scene()
        rep["undo"] = (D.word("_xt_hc"), D.word("_xt_hn"))
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
