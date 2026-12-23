#!/usr/bin/env python3
"""Floppy Flipper: TWO NEIGHBOURING LAMPS ARE EACH SHOWN IN THEIR OWN STATE
(FLIPPER-SPEC 68.2; sim/props.py's LAMP_SHARED; CGA and Hercules - the VGA's
lamps are palette entries and have no boxes).

    python3 tests/flipper/ffe13.py [cga|herc ...] [--settle N]

A lamp's `on` strip is cut from a picture with EVERY lamp lit, so where two
lamps' boxes meet, one's strip can paint the other lit. Here each such pair
goes through all four combinations of on and off, each lamp changed last in
turn, by the engine's own path: attract's show is replaced in the guest by one
group holding the pair, whose step's mask says which are lit (ffa_apply,
ffe_due, the wheel). After each change the view rests, the images pass, and
both lamps' pixels on the finished frame are held to the plate with each LIT
lamp's own pixels on it. A lamp's own pixels are its strip's, less those of
the other lamp's place (the rectangle round its palette entries on the VGA's
plate).

It boots MartyPC. Suite rows flipper-lamp-pairs-<card> (soak). Exit status 1
when anything is wrong.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe10               # noqa: E402

T = ffe1.T
A = T.A
# (the lamps of LAMP_SHARED that are two lamps; its other rows are a lamp
# beside a slingshot, a spinner or a scoop, whose box the builder has cut
# clear of the lamp's)
PAIRS = [("bonus_3x", "bonus_4x"), ("bonus_5x", "bonus_6x"), ("lock_1", "mode__time_dilation")]
# each combination, reached by each lamp changing last
WALK = [(0, 0), (0, 1), (1, 1), (1, 0), (0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]
PERIOD = 60                # images between the group's steps: the host reads between two
SPARE = 256                # bytes before the head: between it and the table's code nothing is (FLIPPER-SPEC 85)


class Lamps:
    """Every lamp's number, strip and place on one card."""

    def __init__(self, card):
        import numpy as np
        self.np = np
        recs = json.loads((T.PROPS_DIR / "props.json").read_text())["props"]
        self.ids = [r["id"] for r in recs if "indices" in r]
        self.spr = T.sprites(card)
        self.perb = {"cga": 4, "herc": 8}[card]
        self.art = np.array([list(r) for r in T.art(card)[0]], np.uint8)
        vga = np.array([list(r) for r in T.art("vga")[0]], np.uint8)
        self.place = {}
        for r in recs:
            if "indices" not in r:
                continue
            ys, xs = np.nonzero((vga == r["indices"]["core"]) | (vga == r["indices"]["halo"]))
            x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
            if card == "herc":
                x0, x1, y0, y1 = 2 * x0, 2 * x1, T.herc_line(y0), T.herc_line(y1)
            m = np.zeros(self.art.shape, bool)
            m[y0:y1, x0:x1] = True
            self.place[r["id"]] = m

    def sprite(self, rid):
        n = self.ids.index(rid)
        k = next(k for k, f in enumerate(self.spr) if f["drv"][0] == "LAMP" and f["drv"][1] == n)
        return n, k

    def own(self, rid, other):
        """-> (mask of the lamp's own pixels, the picture with it lit)."""
        np = self.np
        f = self.spr[self.sprite(rid)[1]]
        lit = self.art.copy()
        for j, row in enumerate(f["data"][1]):
            lit[f["y"] + j, f["x"] * self.perb:f["x"] * self.perb + len(row)] = list(row)
        return (lit != self.art) & (~self.place[other] | self.place[rid]), lit


def run(card, settle):
    import numpy as np
    L = Lamps(card)
    d = T.card_desc(card)
    bad = 0
    with os88ui.boot("build/os8088-360.img", apps=str(ffe1.B / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True) as ui:
        g = ffe10.launch(ui, card)
        m = g.m
        print("==== %s: the lamp pairs" % card)
        # (the fine scroll off, so the table is at the view's line: ffe1.py)
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
        pic = ffe1.Picture(card)
        m.bp_exec(g.eat("..@ffe_t_end"))
        for _ in range(20):                             # (every group has been set once)
            ffe10.step(g)
        m.write(g.eat("ffa_ng"), b"\0")                 # (the show stands)
        for a, b in PAIRS:
            own = {a: L.own(a, b), b: L.own(b, a)}
            ys, xs = np.nonzero(own[a][0] | own[b][0])
            y0, y1 = int(ys.min()), int(ys.max()) + 1
            # the pan goes on until both are well inside the view, and rests
            m.write(g.eat("ffa_hold"), struct.pack("<H", 0))
            for _ in range(900):
                ffe10.step(g)
                cam = g.state()["cam"]
                if cam + 8 <= y0 and y1 + 8 <= cam + d["view"]:
                    break
            else:
                raise SystemExit("%s: the view never held %s and %s" % (card, a, b))
            m.write(g.eat("ffa_hold"), struct.pack("<H", 0xFFFF))
            # one group of the two lamps, a mask a step of the walk
            rec = bytes([2, PERIOD, 0, len(WALK), 1, L.sprite(a)[0], L.sprite(b)[0]])
            rec += b"".join(struct.pack("<H", va | vb << 1) for va, vb in WALK)
            at = g.word(g.eat("ffe_l") + A["FFL_HEAD"]) - SPARE
            m.write(g.ebase + at, rec)
            m.write(g.eat("ffa_gp"), struct.pack("<H", at))
            m.write(g.eat("ffa_gc"), b"\1")             # (its first step is the next image)
            m.write(g.eat("ffa_gs"), bytes([len(WALK) - 1]))
            m.write(g.eat("ffa_go"), b"\1")
            m.write(g.eat("ffa_ng"), b"\1")
            last = (0, 0)
            for step, (va, vb) in enumerate(WALK):
                for _ in range(1 if step == 0 else PERIOD - settle):
                    ffe10.step(g)
                for _ in range(settle):
                    ffe10.step(g)
                st = g.state()
                got = m.read(g.eat("ffe_lit"), A["FFJ_NLAMP"])
                assert (got[L.sprite(a)[0]], got[L.sprite(b)[0]]) == (va, vb), \
                    "%s: the group did not reach step %d" % (card, step)
                obs = pic.observed(m)
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, pic.expect(st))      # (finds where the field sits)
                oy, ox = pic.yoff if card == "herc" else (0, 0)
                top = pic.top(st)
                truth = L.art.copy()
                for rid, on in ((a, va), (b, vb)):
                    mk, lit = own[rid]
                    if on:
                        truth[mk] = lit[mk]
                seen = obs[oy + y0 - top:oy + y1 - top, ox:ox + truth.shape[1]]
                diff = seen != truth[y0:y1, :seen.shape[1]]
                wrong = {rid: int((diff & own[rid][0][y0:y1, :seen.shape[1]]).sum()) for rid in (a, b)}
                was = "" if step == 0 else " (%s changed)" % (a if va != last[0] else b)
                last = (va, vb)
                if any(wrong.values()):
                    bad += 1
                    print("  WRONG  %s %d, %s %d%s: %s's pixels %d, %s's %d"
                          % (a, va, b, vb, was, a, wrong[a], b, wrong[b]))
                    x0 = int(xs.min()) - 8
                    ffe1.OUT.mkdir(parents=True, exist_ok=True)
                    shot(seen[:, max(0, x0):int(xs.max()) + 9], card,
                         ffe1.OUT / ("lamps-%s-%s-%d%d-%d.png" % (card, a, va, vb, step)))
            print("  %s and %s: %d changes read" % (a, b, len(WALK)))
            m.write(g.eat("ffa_ng"), b"\0")
        m.bp_exec()
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    print("  %s: %s" % (card, "every lamp of the pairs is shown in its own state" if not bad
                        else "%d STATES SHOWN WRONG" % bad))
    return not bad


def shot(a, card, path, k=8):
    """The pixels read, 8 to 1."""
    import numpy as np
    pal = {"cga": [(0, 0, 0), (0, 170, 170), (170, 0, 170), (255, 255, 255)],
           "herc": [(0, 0, 0), (255, 255, 255)]}[card]
    rgb = np.array(pal, np.uint8)[a]
    rgb = np.repeat(np.repeat(rgb, k, 0), k, 1)
    M.write_png_rgb(str(path), rgb.shape[1], rgb.shape[0], rgb.tobytes())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["cga", "herc"])
    ap.add_argument("--settle", type=int, default=12, help="images between a change and its read")
    a = ap.parse_args()
    ffe1.build()
    ok = [run(c, a.settle) for c in a.cards]
    sys.exit(0 if all(ok) else 1)
