#!/usr/bin/env python3
"""Drive tests/ffprobe/ffp1.asm: Floppy Flipper's probes P1 and P3.

Not a suite row. It builds the probe and a scratch floppy into build/ffp/,
boots it on MartyPC's XT with a VGA, and reports:

  P1  that the unchained 320x200 mode holds a 320x600 table and scrolls it by
      the start address alone (pictures written to build/ffp/, for looking);
  P3  the clocks a palette step costs, by the looped and the unrolled writer,
      and the frame's period.

MartyPC's VGA charges no ISA wait states (docs/MARTYPC-DEBUG.md), so every
figure here is a FLOOR for a real card. The CPU side - the instructions - is
exact.

    python3 tests/ffprobe/ffp1.py
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88geom as G        # noqa: E402

OUT = ROOT / "build" / "ffp"
ART = ROOT / "docs/plans/floppy-flipper/art/eh-vga.png"


def build():
    from PIL import Image
    OUT.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(a, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    run("nasm", "-f", "bin", "-w+error", "-I", "apps/",
        "--before", "[map symbols %s]" % (OUT / "ffp1.map"),
        "-o", str(OUT / "ffp1.bin"), "tests/ffprobe/ffp1.asm")
    run("python3", "tools/os88pkg.py", str(OUT / "ffp1.bin"), "-o", str(OUT / "ffp1.o88"))
    im = Image.open(ART)
    assert im.mode == "P" and im.size == (320, 600)
    (OUT / "EHTBL.BIN").write_bytes(im.tobytes())
    pal = (im.getpalette() + [0] * 768)[:768]
    (OUT / "EHPAL.BIN").write_bytes(bytes(v >> 2 for v in pal))
    run("python3", "tools/os88disk.py", "-o", str(OUT / "ffp1-360.img"), "--size", "360",
        "--no-pack", str(OUT / "ffp1.o88"), str(OUT / "EHPAL.BIN"), str(OUT / "EHTBL.BIN"))
    sym = {}
    for line in (OUT / "ffp1.map").read_text().splitlines():
        t = line.split()
        if len(t) == 3 and t[2].startswith("fp_"):
            sym[t[2]] = int(t[0], 16)
    return sym


def main():
    sym = build()
    with os88ui.boot("build/os8088-360.img", apps=str(OUT / "ffp1-360.img"),
                     machine="os8088_xt_vga", quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.open("FFP1.O88")
        w = ui.window("Flipper probe 1")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        at = lambda n: base + sym[n]
        word = lambda n: struct.unpack("<H", m.read(at(n), 2))[0]

        def stop(n, limit=120):
            m.bp_exec(at(n))
            m.run()
            assert m.wait_stop(limit) == "breakpoint", "never reached " + n
            return m.status()["cycles"]

        def shot(name):
            wd, ht, rgb = m.fbuf()
            M.write_png_rgb(str(OUT / name), wd, ht, rgb)
            return wd, ht

        t0 = m.status()["cycles"]
        m.key("Enter")
        first = stop("fp_frame", 240)          # the load is done when the loop starts
        res = chr(m.read(at("fp_res"), 1)[0])
        print("result byte: %r   (K = ran)" % res)
        print("load: %.1f s of guest time" % ((first - t0) / M.GUEST_HZ))
        assert res == "K", "the probe did not reach its loop"
        v = m.video()
        print("video: mode %s" % v.get("mode"))

        # P3: a palette step, by each writer. A step happens every third frame.
        for label, key in (("unrolled", "KeyU"), ("looped", "KeyL")):
            m.bp_exec()                        # (nothing armed while the key goes in)
            m.run(); m.key(key); m.advance(frames=6); m.pause()
            costs, periods, last = [], [], None
            for _ in range(13):
                a = stop("fp_dac0")
                b = stop("fp_dac1")
                costs.append(b - a)
                if last is not None:
                    periods.append(a - last)
                last = a
            steps = sorted(c for c in costs if c > 1000)
            idle = sorted(c for c in costs if c <= 1000)
            print("%-8s  a step of 56 colours (48 on alternate steps): %s clk;"
                  "  a frame with no step: %s clk" % (label, steps, idle[:1]))
            print("          frame period %s clk (2 refreshes)"
                  % sorted(set(round(p, -2) for p in periods)))

        # the start-address write, and what is left of the blanking after it
        a = stop("fp_dac1"); b = stop("fp_done")
        print("camera + start address: %d clk" % (b - a))

        # P1: look at it. Stop the camera at a few lines and take the glass.
        m.bp_exec(); m.run()
        for speed, name in (("Digit0", None), ("Digit4", None)):
            m.key(speed)
        for i in range(4):
            m.advance(frames=24); m.pause()
            line = word("fp_line")
            wd, ht = shot("ffp1-line%03d.png" % line)
            print("shot at line %3d: %dx%d" % (line, wd, ht))
            m.run()
        print("frames shown: %d" % word("fp_frames"))
        m.key("Escape")
        m.advance(frames=30)
        shot("ffp1-after.png")


if __name__ == "__main__":
    main()
