#!/usr/bin/env python3
"""ESCAPEMENT's PLUNGER on the glass (FLIPPER-SPEC 114.8; docs/plans/floppy-flipper/esc/ROUND7.md, 9).

Five pulls from one waiting ball - a tap of one image, one just under a third, one just over, a half, one held past its whole -
each let go and followed until the view has left. In every image:
  the pose     is the rule's: the sixths of the pull, begun; let go, past its rest for 0.07 s, a little under it to 0.10,
               and after a short pull past its rest for 0.035
  the ball     is drawn as much lower as the cup is, and the model's own place has not moved
  the view     stands until the plunger is at rest, and then goes
  the glass    is the picture with that pose, the ball on it

    python3 tests/flipper/ffs6.py [vga cga herc]
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import ffs3                 # noqa: E402  (before the others: it sets their table)
import ffs1                 # noqa: E402

ffesc, T = ffs1.ffesc, ffs3.T
A = ffesc.A
STEPS = 4
WAIT, CARRY = A["FFST_WAIT"], A["FFST_CARRY"]
KEY = 4                                            # (the wind key, as esim.py's K_LAUNCH)


def run(card):
    rate = T.RATES[card]
    pull = ffesc.sim(card).K["PULL_MAX"]
    dy = [0, 2, 4, 6, 8, 10, 12, 0] if card == "vga" else [0, 2, 3, 4, 5, 6, 7, 0] if card == "cga" else [0, 3, 6, 9, 12, 16, 19, 0]
    P = A["FFZP_PLUNGER"]
    bad, seen, judged, glass, late = [], set(), 0, 0, 0
    third = pull // 3 // STEPS
    pulls = [1, third, third + 2, pull // 2 // STEPS, pull // STEPS + 6]
    with ffs3.boot(card) as ui:
        r = ffs3.Rig(ui, card)
        g, m = r.g, r.m
        pic = ffs1.Picture(card)
        r.put("ffe_tin", b"\0\0")
        r.put("ffe_tgo", b"\3")
        m.bp_exec(r.heard)
        m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec(r.end)
        for _ in range(4):
            r.image(0)
        assert r.w("ffs_state")[0] == WAIT
        lst = struct.unpack("<20H", m.read(g.eat("ffz_tlist"), 40))
        keep = []
        for a, n in zip(lst[::2], lst[1::2]):
            if not n:
                break
            keep.append((a, bytes(m.read(g.ebase + a, n))))
        older = None
        for n in pulls:
            for a, b in keep:                      # the same ball waits again
                m.write(g.ebase + a, b)
            r.put("ffz_plp", b"\0")
            foot, k = None, 0
            while k < 90 and (foot is None or foot != r.w("ffe_cam")[0] or k < 12):
                foot = r.w("ffe_cam")[0]
                r.image(0)
                k += 1
            foot, y0 = r.w("ffe_cam")[0], r.w("ffe_bmy")[0]
            older = g.state()
            since = None
            for i in range(n + 14):
                r.image(KEY if i < n else 0)
                state, charge, path = (r.w("ffs_" + q)[0] for q in ("state", "charge", "path"))
                long = charge * 3 > pull
                if state == WAIT:
                    ok, stands = {-(-6 * charge // pull)}, True
                else:
                    since = STEPS - 1 if since is None else since + STEPS
                    at = [(since + d) / rate * (1 if long else 2) for d in (-1, 0, 1)]
                    ok, stands = {7 if t < .07 else 1 if t < .1 and long else 0 for t in at}, None if min(at) < .1 <= max(at) else max(at) < .1
                pose = m.read(g.eat("ffe_ptru") + P, 1)[0]
                low = r.w("ffe_bcy", "h")[0] - r.w("ffe_bmy", "h")[0]
                cam = r.w("ffe_cam")[0]
                seen.add(pose)
                what = "pull of %d images, image %d (charge %d of %d, %s)" % (n, i, charge, pull, "held" if state == WAIT else "%d steps after" % since)
                if pose not in ok:
                    bad.append("%s: pose %d, not %s" % (what, pose, sorted(ok)))
                if low != (dy[pose] if state == WAIT else 0):
                    bad.append("%s: the ball drawn %d lower in pose %d" % (what, low, pose))
                if state == WAIT and r.w("ffe_bmy")[0] != y0:
                    bad.append("%s: the model's ball has moved" % what)
                if stands and cam != foot:
                    bad.append("%s: the view at %d, not %d" % (what, cam, foot))
                if card != "vga" and m.read(g.vat("ffv_gp") + P, 1)[0] != pose:
                    late += 1
                st = g.state()
                pic.note(st)
                obs = pic.observed(m)
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, pic.expect(st))
                w, q = pic.either(obs, st, older)
                judged += 1
                if w and not (card != "vga" and w <= 100):
                    glass += 1
                    if glass <= 4:
                        ffs1.M.write_png_rgb(str(ffs1.ffe1.OUT / ("s6-%s-wrong%d.png" % (card, glass))), *m.fbuf())
                        print("     %s: %d pixels of the glass wrong, %s; view %d" % (what, w, pic.where, st["cam"]))
                older = st
                if n == pulls[-1] and i in (n - 1, n):
                    ffs1.M.write_png_rgb(str(ffs1.ffe1.OUT / ("s6-%s-%s.png" % (card, "held" if i < n else "gone"))), *m.fbuf())
            if since is None or r.w("ffe_cam")[0] == foot:
                bad.append("a pull of %d images: it was not let go, or the view has not left" % n)
            print("  a pull of %d images: %d of %d; the view at %d, then %d" % (n, charge, pull, foot, r.w("ffe_cam")[0]))
        m.bp_exec()
        m.run()
    if seen != set(range(8)):
        bad.append("poses seen: %s" % sorted(seen))
    print("==== %s: %d images, poses %s; %d against the rule; %d of them with the glass's cup behind the ball; %d glasses wrong" % (
        card, judged, sorted(seen), len(bad), late, glass))
    for b in bad[:12]:
        print("     " + b)
    return not bad and not glass and not late


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    a_ = ap.parse_args()
    ffs1.build()
    ok = [run(c) for c in a_.cards]
    sys.exit(0 if all(ok) else 1)
