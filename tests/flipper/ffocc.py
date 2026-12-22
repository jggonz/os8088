#!/usr/bin/env python3
"""Floppy Flipper: THE OCCLUSION STUDY'S PROTOTYPE, looked at and priced.

    python3 tests/flipper/ffocc.py [--look] [--price] [--count]

docs/reports/FLIPPER-OCCLUSION-2026-12-22.md is the study; this is where its
measured figures come from. NOTHING HERE SHIPS: the prototype is the code
under FF_OCC in apps/flipper/ffvga.asm (`ffv_cover`) and ffeng.asm, which no
Makefile rule defines - this builds a private tree with it,

    make BUILD=build/ffocc FFTEST=1 NASM="nasm -DFF_OCC" build/ffocc/flipper360.img

and the cover map is MADE HERE and written into the running module, because
the table file has no cover chunk. The map is a stand-in for the layer the
plate generator would supply: the VGA plate's pixels in the ramp's violet
(indices 48 to 50) within 14 pixels of the ramp's channel, where a ball on
the floor can lie on them (the model's level-0 map, widened by the ball's own
frame).

    --count   the cover, counted (host only: no emulator)
    --look    a ball put on the floor under the left rail: two pictures in
              build/flipper/, with the map empty and with it written
    --price   the replayed game (ffe8.py's, 768 images) with the map written
              and with it empty: clocks in ffv_cover, by where a call ended;
              the compose; the retraces missed

VGA only, and MartyPC's VGA charges no ISA wait states: the figures are
floors. Run by hand. Not a suite row.
"""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffe8                # noqa: E402

T = ffe1.T
A = T.A
OCC = ROOT / "build" / "ffocc"
COVX0, COVW, COVH = 6, 64, 344          # ffvga.asm FFV_COVX0, FFV_COVW, FFV_COVH


def dilate(a, st, anchor):
    """`a` widened by the shape `st`, whose own origin is `anchor`."""
    out = np.zeros_like(a)
    ay, ax = anchor
    h, w = a.shape
    for y, x in zip(*np.nonzero(st)):
        dy, dx = int(y) - ay, int(x) - ax
        y0, y1, x0, x1 = max(0, dy), min(h, h + dy), max(0, dx), min(w, w + dx)
        out[y0:y1, x0:x1] |= a[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    return out


def cover():
    """-> (the cover: a bool a VGA pixel, 600 x 320; the floor places where
    the ball's frame lies on some of it; the ball's mask and hot spot)."""
    _, tab = T.simmods()
    d = tab["data"]
    two = np.ones((2, 2), bool)
    free0 = np.kron(np.frombuffer(bytes(d["map0"]), np.uint8).reshape(300, 160) == 0, two).astype(bool)
    free1 = np.kron(np.frombuffer(bytes(d["map1"]), np.uint8).reshape(300, 160) == 0, two).astype(bool)
    rows, _ = T.art("vga")
    art = np.array([list(r) for r in rows], dtype=np.uint8)
    rail = (art >= 48) & (art <= 50) & dilate(free1, np.ones((29, 29), bool), (14, 14))
    roll, _, rhot, _ = T.ball_pixels("vga")
    bm = np.array([list(r) for r in roll[0]], dtype=np.uint8) != 255
    cov = rail & dilate(free0, bm, (rhot[1], rhot[0]))
    touch = dilate(cov, bm[::-1, ::-1], (bm.shape[0] - 1 - rhot[1], bm.shape[1] - 1 - rhot[0])) & free0
    return cov, touch, free0, free1, bm, rhot


def maps(cov):
    """-> (first line, past the last, the fine map's bytes, the tiles')."""
    ys = np.nonzero(cov.any(1))[0]
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    nib = np.zeros((600, 80), np.uint8)
    for p in range(4):
        nib |= cov[:, p::4].astype(np.uint8) << p
    assert y1 - y0 <= COVH and not nib[:, :COVX0].any() and not nib[:, COVX0 + COVW:].any()
    tile = nib.reshape(75, 8, 20, 4).any((1, 3)).astype(np.uint8)
    return y0, y1, nib[y0:y1, COVX0:COVX0 + COVW].tobytes(), tile.tobytes(), nib


def count():
    import os88lz
    cov, touch, free0, free1, bm, rhot = cover()
    y0, y1, fine, tile, nib = maps(cov)
    ys, xs = np.nonzero(cov)
    spans = sum(int((np.diff(np.concatenate(([0], r.astype(np.int8), [0]))) == 1).sum()) for r in cov)
    print("the cover, from the VGA plate (a stand-in for the generator's layer):")
    print("  %d pixels, x %d to %d, lines %d to %d; %d spans on %d lines (5 a line at most)"
          % (cov.sum(), xs.min(), xs.max(), ys.min(), ys.max(), spans, len(set(ys.tolist()))))
    print("  %d VGA addresses hold some; %d tiles of 4 addresses by 8 lines, of 1,500" % ((nib != 0).sum(), sum(tile)))
    print("  the ramp's channel is %d pixels of the model's level 1, %d of them free floor beneath"
          % (free1.sum(), (free0 & free1).sum()))
    print("  a ball on the floor lies on some cover at %d of %d floor places (%.1f%%)"
          % (touch.sum(), free0.sum(), 100.0 * touch.sum() / free0.sum()))
    most = (0, 0)
    for y, x in zip(*np.nonzero(touch)):
        ty, tx = int(y) - rhot[1], int(x) - rhot[0]
        if ty < 0 or tx < 0 or ty + bm.shape[0] > 600 or tx + bm.shape[1] > 320:
            continue
        c = cov[ty:ty + bm.shape[0], tx:tx + bm.shape[1]] & bm
        blk = np.zeros((bm.shape[0], 20), bool)
        blk[:, tx % 4:tx % 4 + bm.shape[1]] = c
        most = max(most, (int(c.sum()), int(blk.reshape(bm.shape[0], 5, 4).any(2).sum())))
    print("  the most under one ball: %d of its %d pixels, in %d addresses" % (most[0], bm.sum(), most[1]))
    bits = np.packbits(cov[y0:y1, 4 * COVX0:4 * (COVX0 + COVW)], axis=1).tobytes()
    for name, b in (("a byte an address (the prototype's)", fine), ("a bit a pixel", bits), ("the tiles", tile)):
        print("  %-36s %6d bytes in memory, %5d stored (lz4)" % (name, len(b), len(os88lz.compress(b))))
    rec = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
S = checks.new_sim(K=ffsim.build_constants(140))
A = checks.Auto(S, seed=11)
out = []
for i in range(6144):
    k = A.keys()
    for j in range(4):
        S.step(k)
    out.append((S.x, S.y, S.level, S.state == ffsim.ST_PLAY))
json.dump(out, sys.stdout)
"""
    o = json.loads(subprocess.run([sys.executable, "-c", rec, str(ffe2.SIM)], check=True,
                                  capture_output=True, text=True).stdout)
    n = up = hit = 0
    for x, y, level, play in o:
        if not play:
            continue
        n += 1
        up += level != 0
        px, ln = x >> 8, int(y / 256 / 1.2)
        hit += level == 0 and 0 <= ln < 600 and 0 <= px < 320 and bool(touch[ln, px])
    print("  the autoplayed game, 6,144 images: a ball in play on %d - on the ramp on %d (%.1f%%), on the floor "
          "and lying on cover on %d (%.1f%%)" % (n, up, 100.0 * up / n, hit, 100.0 * hit / n))


def build():
    subprocess.run(["make", "BUILD=build/ffocc", "FFTEST=1", "NASM=nasm -DFF_OCC", "build/ffocc/flipper360.img"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe2.TEST = OCC
    ffe1.B = OCC


def poke(g, on=True):
    m = g.m
    y0, y1, fine, tile, _ = maps(cover()[0])
    m.pause()
    m.write(g.vat("ffv_cov"), fine)
    m.write(g.vat("ffv_ctile"), tile)
    m.write(g.vat("ffv_cy0"), struct.pack("<HH", y0, y1 if on else y0))
    m.run()


def look(g):
    """The ball put on the floor at (30, line 369) - under the ramp's left
    rails, the place with the most cover under one ball."""
    import ffe7
    m = g.m
    R = ffe7.Run(g, "vga", long_hold=False)
    end = g.eat("..@ffe_t_end")
    for on in (False, True):
        poke(g, on)
        R.frame()
        m.write(g.eat("ffs_x"), struct.pack("<iihhHH", 30 << 8, int(369 * 1.2 * 256), 0, 0, 0, A["FFST_PLAY"]))
        m.write(g.eat("ffe_tjk"), b"\1")
        for _ in range(3):
            g.stop(end); m.bp_exec()
        m.advance(frames=1); m.pause()
        st = g.state()
        wd, ht, rgb = m.fbuf()
        a = np.frombuffer(rgb, dtype=np.uint8).reshape(ht, wd, 3)
        y, x = (st["by"] - st["cam"]) * 2, st["bx"] * 2
        big = np.kron(a[max(0, y - 40):y + 40, max(0, x - 60):x + 60], np.ones((4, 4, 1), np.uint8))
        name = ffe1.OUT / ("occ-%s.png" % ("on" if on else "off"))
        M.write_png_rgb(str(name), big.shape[1], big.shape[0], big.tobytes())
        print("  the map %s: the ball at (%d, line %d), level %d -> %s"
              % ("written" if on else "empty", st["bx"], st["by"], g.word(g.eat("ffs_level")), name))
        m.run()
    R.frame(); R.park(); m.run()


def price(g, images=768):
    m = g.m
    out = subprocess.run([sys.executable, "-c", ffe8.RECORD, str(ffe2.SIM), "140", str(images), "4", "11"],
                         check=True, capture_output=True, text=True).stdout
    inputs, _ = json.loads(out)
    names = ffe1.mark_names(g)
    for on in (True, False):
        poke(g, on)
        g.setting("Digit1", A["FFS_RATE2"], False)
        m.pause()
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0)); m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        s0, hits = g.state(), []
        for i in range(0, len(inputs), ffe2.BATCH):
            chunk = inputs[i:i + ffe2.BATCH]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk)); m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), struct.pack("<H", 0)); m.write(g.eat("ffe_tgo"), b"\3")
            with M.bp_trace(m, *names.keys(), log=True, cap=2000000) as tr:
                m.run()
                while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                    m.advance(frames=20)
            m.pause()
            hits += [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
        s1 = g.state()
        m.write(g.eat("ffe_tgo"), b"\0"); m.run()
        f = lambda v: "%d calls, median %d, 95th %d, worst %d" % (            # noqa: E731
            len(v), v[len(v) // 2], v[int(len(v) * 0.95)], v[-1]) if v else "none"
        calls, t0, scan = [], None, False                  # (clocks, did it scan the box)
        for n, c in hits:
            if n == "v_cov0":
                t0, scan = c, False
            elif n == "v_cov2":
                scan = True
            elif n == "v_cov1" and t0 is not None:
                calls.append((c - t0, scan))
                t0 = None
        allc = sorted(v for v, _ in calls)
        comp = sorted(ffe1.spans(hits, "comp", "mid"))
        print("  the map %s, %d images (clocks):" % ("WRITTEN" if on else "empty", images))
        print("    ffv_cover                              %s; %d clocks a frame over the run"
              % (f(allc), sum(allc) // images))
        print("    ...out at the level or the rectangle   %s" % f(sorted(v for v, sc in calls if not sc and v <= 300)))
        print("    ...out at the coarse map               %s" % f(sorted(v for v, sc in calls if not sc and v > 300)))
        print("    ...the scan of the box, and its puts   %s" % f(sorted(v for v, sc in calls if sc)))
        print("    the compose (FFV_BALLC)         mean %d, 95th %d, worst %d" % (sum(comp) // len(comp),
                                                                                comp[int(len(comp) * 0.95)], comp[-1]))
        print("    retraces missed %d in %d frames" % (s1["miss"] - s0["miss"], s1["frames"] - s0["frames"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--price", action="store_true")
    a = ap.parse_args()
    if a.count or not (a.look or a.price):
        count()
    if a.look or a.price:
        build()
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        with ffe2.boot("vga") as ui:
            g = ffe1.Game(ui, "vga")
            g.start()
            ffe2.normals(g)
            print("==== vga, the FF_OCC prototype (floors: MartyPC charges no ISA wait states)")
            if a.look:
                look(g)
            if a.price:
                price(g)
            g.m.run(); g.m.key("Escape"); g.m.advance(frames=30)
