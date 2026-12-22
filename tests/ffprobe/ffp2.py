#!/usr/bin/env python3
"""Drive tests/ffprobe/ffp2.asm: Floppy Flipper's probes P2, P5 and P8.

Not a suite row. It builds the probe and a scratch floppy into build/ffp/,
boots it on MartyPC's CGA and Hercules 5150s, and reports what an entering
row costs, the frame's period, and whether R5 moves the picture a line at a
time. These two cards ARE timed faithfully by MartyPC, unlike the VGA.

    python3 tests/ffprobe/ffp2.py [cga|herc ...]
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88geom as G       # noqa: E402

OUT = ROOT / "build" / "ffp"
ART = ROOT / "docs/plans/floppy-flipper/art"
MACHINE = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla"}


def pictures():
    """EHCGA.BIN: 320x600, 2 bits a pixel. EHHRC.BIN: 640x936, 1 bit."""
    from PIL import Image
    im = Image.open(ART / "eh-cga.png").convert("RGB")
    assert im.size == (320, 600)
    # the card's own order: 0 black, 1 cyan, 2 red (magenta's place), 3 white
    def idx(p):
        r, g, b = p
        if r + g + b < 96:
            return 0
        if r > 160 and g > 160 and b > 160:
            return 3
        return 2 if r > b else 1
    px = [idx(im.getpixel((x, y))) for y in range(600) for x in range(320)]
    out = bytearray()
    for i in range(0, len(px), 4):
        out.append(px[i] << 6 | px[i + 1] << 4 | px[i + 2] << 2 | px[i + 3])
    (OUT / "EHCGA.BIN").write_bytes(out)
    im = Image.open(ART / "eh-herc.png").convert("1")
    assert im.size == (640, 936)
    (OUT / "EHHRC.BIN").write_bytes(im.tobytes())


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(a, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    run("nasm", "-f", "bin", "-w+error", "-I", "apps/",
        "--before", "[map symbols %s]" % (OUT / "ffp2.map"),
        "-o", str(OUT / "ffp2.bin"), "tests/ffprobe/ffp2.asm")
    run("python3", "tools/os88pkg.py", str(OUT / "ffp2.bin"), "-o", str(OUT / "ffp2.o88"))
    pictures()
    run("python3", "tools/os88disk.py", "-o", str(OUT / "ffp2-360.img"), "--size", "360",
        "--no-pack", str(OUT / "ffp2.o88"), str(OUT / "EHCGA.BIN"), str(OUT / "EHHRC.BIN"))
    sym = {}
    for line in (OUT / "ffp2.map").read_text().splitlines():
        t = line.split()
        if len(t) == 3 and t[2].startswith("f2_"):
            sym[t[2]] = int(t[0], 16)
    return sym


def rows_of(rgb, wd, ht):
    """The frame as a list of rows of bytes, for comparing two frames."""
    step = wd * 3
    return [bytes(rgb[y * step:(y + 1) * step]) for y in range(ht)]


def shift_between(a, b, most=6):
    """How many lines frame b's picture sits ABOVE frame a's: the d that makes
    b[y] == a[y + d] over the middle of the frame, or None."""
    n = len(a)
    best = None
    for d in range(-most, most + 1):
        lo, hi = n // 4, 3 * n // 4
        same = sum(1 for y in range(lo, hi) if 0 <= y + d < n and b[y] == a[y + d])
        if best is None or same > best[1]:
            best = (d, same, hi - lo)
    return best


def one(card, sym):
    print("==== %s (%s) ====" % (card, MACHINE[card]))
    with os88ui.boot("build/os8088-360.img", apps=str(OUT / "ffp2-360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.open("FFP2.O88")
        w = ui.window("Flipper probe 2")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        at = lambda n: base + sym[n]
        word = lambda n: struct.unpack("<H", m.read(at(n), 2))[0]

        def stop(n, limit=120):
            m.bp_exec(at(n))
            m.run()
            assert m.wait_stop(limit) == "breakpoint", "never reached " + n
            return m.status()["cycles"]

        def glass(name=None):
            wd, ht, rgb = m.fbuf()
            if name:
                M.write_png_rgb(str(OUT / name), wd, ht, rgb)
            return rows_of(rgb, wd, ht), wd, ht

        t0 = m.status()["cycles"]
        m.key("Enter")
        first = stop("f2_frame", 300)
        res = chr(m.read(at("f2_res"), 1)[0])
        print("result byte %r; picture loaded and first screen written in %.1f s of guest time"
              % (res, (first - t0) / M.GUEST_HZ))
        assert res == "K"
        full = word("f2_nrow")
        print("rows in the first screen: %d" % full)

        # the frame's period, and an entering row's cost, at each speed
        for speed in (1, 2, 4):
            m.bp_exec(); m.run(); m.key("Digit%d" % speed); m.advance(frames=4); m.pause()
            costs, periods, last, rows = [], [], None, []
            for _ in range(14):
                n0 = word("f2_nrow")
                a = stop("f2_rows0")
                b = stop("f2_rows1")
                rows.append(word("f2_nrow") - n0)
                costs.append(b - a)
                if last is not None:
                    periods.append(a - last)
                last = a
            per = {}
            for c, r in zip(costs, rows):
                per.setdefault(r, []).append(c)
            print("%d line(s) a frame: rows entered -> clk %s"
                  % (speed, {r: (min(v), max(v)) for r, v in sorted(per.items())}))
            print("   frame period (2 refreshes): %s clk"
                  % sorted(set(round(p, -2) for p in periods)))

        # fine scroll: one line a game frame, which is two refreshes. Take the
        # glass at EVERY refresh and see how far the picture moved each time
        def climb(label, most):
            m.bp_exec(); m.run(); m.advance(frames=6); m.pause()
            prev, moves = None, []
            for i in range(17):
                rows, wd, ht = glass()
                if prev is not None:
                    d = shift_between(prev, rows, most)
                    moves.append(d[0] if d[1] == d[2] else "?")
                prev = rows
                m.run(); m.advance(frames=1); m.pause()
            print("%s: lines the picture climbed, refresh by refresh: %s" % (label, moves))

        m.key("Digit1")
        climb("fine scroll ON,  1 line a frame", 6)
        m.run(); m.key("KeyF")
        climb("fine scroll OFF, a row a frame ", 12)
        m.run(); m.key("KeyF")
        m.run(); m.key("Digit0"); m.advance(frames=8); m.pause()
        rows, wd, ht = glass("ffp2-%s.png" % card)
        print("glass: %dx%d, camera at line %d, %d frames shown"
              % (wd, ht, word("f2_line"), word("f2_frames")))
        m.run(); m.key("Escape"); m.advance(frames=20)


def cga_index(p):
    """A pixel as the CGA's own value: 0 black, 1 cyan, 2 red, 3 white."""
    r, g, b = p
    if r + g + b < 96:
        return 0
    if r > 160 and g > 160 and b > 160:
        return 3
    return 2 if r > b else 1


def fast(sym):
    """The CGA beyond its slack: 8 lines (4 rows) a frame, two of them written
    after vertical sync. EVERY refresh's finished frame is checked against the
    picture itself, line by line - a row shown before it was written, or never
    written, is a line that matches nothing."""
    from PIL import Image
    im = Image.open(ART / "eh-cga.png").convert("RGB")
    pic = [bytes(cga_index(im.getpixel((x, y))) for x in range(320)) for y in range(600)]
    where = {}
    for y, row in enumerate(pic):
        where.setdefault(row, []).append(y)
    print("==== cga, beyond the slack (%s) ====" % MACHINE["cga"])
    with os88ui.boot("build/os8088-360.img", apps=str(OUT / "ffp2-360.img"),
                     machine=MACHINE["cga"], quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.open("FFP2.O88")
        w = ui.window("Flipper probe 2")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        at = lambda n: base + sym[n]

        def stop(n, limit=120):
            m.bp_exec(at(n))
            m.run()
            assert m.wait_stop(limit) == "breakpoint", "never reached " + n
            return m.status()["cycles"]

        m.key("Enter")
        stop("f2_frame", 300)
        for fine in (True, False):
            m.bp_exec(); m.run()
            if not fine:
                m.key("KeyF")
            m.key("Digit8"); m.advance(frames=4); m.pause()
            costs = []
            for _ in range(12):
                a = stop("f2_blank0"); b = stop("f2_blank1")
                costs.append(b - a)
            print("fine scroll %s, 8 lines a frame: rows written after the sync cost %s clk"
                  % ("ON " if fine else "OFF", sorted(set(costs))))
            m.bp_exec(); m.run(); m.advance(frames=2); m.pause()
            worst, lines, moved = 0, [], []
            for i in range(120):                 # 120 refreshes: down the table and back
                wd, ht, rgb = m.fbuf()
                rows = [bytes(cga_index(rgb[(y * wd + x * 2) * 3:(y * wd + x * 2) * 3 + 3])
                              for x in range(320)) for y in range(ht)]
                votes = {}
                for y, row in enumerate(rows):
                    for line in where.get(row, ()):
                        votes[line - y] = votes.get(line - y, 0) + 1
                top = max(votes, key=votes.get)
                bad = [y for y, row in enumerate(rows)
                       if not (0 <= top + y < 600 and row == pic[top + y])]
                # (with fine scroll the whole window sits a line low on alternate
                # frames, so the frame's last line can be one the picture does
                # not reach: allow the edges)
                bad = [y for y in bad if 1 < y < ht - 2]
                worst = max(worst, len(bad))
                if lines:
                    moved.append(abs(top - lines[-1]))
                lines.append(top)
                m.run(); m.advance(frames=1); m.pause()
            print("   120 refreshes checked against the picture: worst frame has %d wrong line(s);"
                  " the view moved up to %d lines between refreshes, over lines %d-%d"
                  % (worst, max(moved), min(lines), max(lines)))
        m.run(); m.key("Escape"); m.advance(frames=20)


if __name__ == "__main__":
    sym = build()
    for card in (sys.argv[1:] or ["cga", "herc"]):
        fast(sym) if card == "fast" else one(card, sym)
