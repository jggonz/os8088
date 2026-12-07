#!/usr/bin/env python3
"""WIN16's 256-colour and 24-bit DIBs at real depth (SPEC.md 120.26).

    make vesatest && make win16fixtures && python3 tests/win16dib.py [--png out.png]

*As a user of a Windows 3.x program on the 1024x768x16 VESA desktop, a 256-
colour picture it puts on the screen with SetDIBitsToDevice shows in its own
colours - and a window above it stays above it; on the 800x600x8 desktop it is
what it was, nothing drawn.*

Boots build/vesadib.img / build/vesadib8.img - tests/vesa.py's disks plus an
AUTOSTRT link to VESADIB.EXE (tests/win16/vesadib.c) on a B: this row builds
out of WIN16, DOS.O88 and the fixture. The fixture opens a window, a second
window over the right of the first, and draws into the first: an 8-bit 256 x 32
ramp, a 24-bit 64 x 16 gradient and a 32 x 16 sub-rectangle of the ramp.

WHAT IT ASSERTS, off the GLASS: at 16bpp the ramp's rectangle holds far more
than sixteen distinct colours; every sampled pixel of the three pictures is
its RGB565 formula (bottom-up rows, palette, xSrc); inside the covering
window not one pixel is a depth colour. At 8bpp the ramp's rectangle holds at
most sixteen colours (nothing was drawn).

THE RED IT WAS WRITTEN AGAINST: before WIN16 drew them at all, the first
sixteen's count was the window's white; and a depth blit with no clip walk
paints across the covering window.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import heapmap                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import os88qemu                                             # noqa: E402
import win16vesa as wv                                      # noqa: E402


def r565(c):
    """A glass colour (QEMU's 565 expanded to 888) back to its 565 fields."""
    return (c[0] >> 3, c[1] >> 2, c[2] >> 3)


def f565(r, g, b):
    return (r >> 3, g >> 2, b >> 3)


def want1(x, y):                    # DIB1: screen row y of 32, stored row 31-y
    i = (x + (31 - y) * 8) & 255
    return f565(i, 255 - i, (i * 5) & 255)


def want2(x, y):                    # DIB2: stored row 15-y
    return f565((x * 4) & 255, (15 - y) * 16, 128)


def want3(x, y):                    # DIB3: DIB1 from xSrc 100, rows ySrc 0..15
    i = (100 + x + (15 - y) * 8) & 255
    return f565(i, 255 - i, (i * 5) & 255)


def main():
    out_png = None
    only = None
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--only":
            only = args.pop(0)
    if not os.path.exists("build/win16/VESADIB.EXE"):
        print("win16dib: SKIP - no build/win16/VESADIB.EXE (`make win16fixtures`)")
        return 77
    bad = 0
    for img, tag, deep in (("build/vesadib.img", "%dx%dx16" % (vesa.WANT_W, vesa.WANT_H), True),
                           ("build/vesadib8.img", "800x600x8", False)):
        if only and only != tag:
            continue
        png = out_png and out_png.replace(".png", "-%s.png" % tag)
        bad += leg(img, tag, deep, png)
    return 1 if bad else 0


def leg(img, tag, deep, out_png):
    work = tempfile.mkdtemp(prefix="w16d-")
    bimg = os.path.join(work, "b.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", bimg, "--size", "1440",
                    *wv.pkgs(), "build/win16/VESADIB.EXE",
                    "--folder", "SYSTEM/APPDATA", "--folder", "SYSTEM/APPDATA/WIN16"],
                   check=True, capture_output=True)
    vesa.kill_stale()
    wv.launch(img, bimg)
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        if not vesa.desk_up(q, fails, autostart=False):
            raise wv.Stop()
        found = {}

        def glass():
            sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            L = wv.lamp(pix, sw, sh)
            found.update(sw=sw, sh=sh, pix=pix, lamp=L)
            return L is not None
        # host: the lamp is found by scanning a whole 1024x768 dump; WIN16 boots for tens of guest s, so the floor keeps the scan from dumping at 20 Hz
        if not os88qemu.acted(q, glass, 90.0, "VESADIB's lamp", poll=2.0):
            fails.append("VESADIB never painted its lamp")
            if "pix" in found and out_png:
                shot.png(out_png, found["sw"], found["sh"], found["pix"])
            raise wv.Stop()
        sw, sh, pix = found["sw"], found["sh"], found["pix"]
        lx, ly, lc = found["lamp"]
        if out_png:
            shot.png(out_png, sw, sh, pix)
        print("win16dib %s: the lamp at %d,%d is %s" % (tag, lx, ly,
              "GREEN" if lc == wv.GLASS_GREEN else "RED"))
        if lc != wv.GLASS_GREEN:
            fails.append("the lamp is RED: SetDIBitsToDevice answered a partial count")
        # --- DIB1: the ramp, columns 0..99 (left of the covering window) ----
        seen = set()
        for y in range(32):
            for x in range(256):
                seen.add(vesa.px(pix, sw, lx + x, ly + 40 + y))
        print("win16dib %s: %d distinct colours in the ramp's rectangle"
              % (tag, len(seen)))
        if deep:
            if len(seen) < 64:
                fails.append("only %d colours in the ramp's rectangle" % len(seen))
            bad = 0
            for y in range(32):
                for x in range(0, 100):
                    if r565(vesa.px(pix, sw, lx + x, ly + 40 + y)) != want1(x, y):
                        bad += 1
            if bad:
                fails.append("%d of 3200 ramp pixels are not their RGB565" % bad)
            bad = 0
            for y in range(16):
                for x in range(64):
                    if r565(vesa.px(pix, sw, lx + x, ly + 80 + y)) != want2(x, y):
                        bad += 1
            if bad:
                fails.append("%d of 1024 24-bit pixels are not their RGB565" % bad)
            bad = 0
            for y in range(16):
                for x in range(12):
                    if r565(vesa.px(pix, sw, lx + 96 + x, ly + 80 + y)) != want3(x, y):
                        bad += 1
            if bad:
                fails.append("%d of 192 sub-rectangle pixels wrong" % bad)
            # the covering window: its client is the sixteen, not the ramp
            leak = 0
            for y in range(40, 72):
                for x in range(130, 256):
                    if wv.index(wv.ega(pix, sw, lx + x, ly + y)) is None:
                        leak += 1
            print("win16dib %s: %d pixels of depth colour inside the covering window"
                  % (tag, leak))
            if leak:
                fails.append("%d depth pixels painted over the covering window" % leak)
        elif len(seen) > 16:
            fails.append("the 8bpp desktop shows %d colours: it must draw nothing"
                         % len(seen))
    except wv.Stop:
        pass
    finally:
        vesa.kill_stale()
        shutil.rmtree(work, ignore_errors=True)
    if fails:
        print("win16dib %s: FAIL" % tag)
        for f in fails:
            print("  " + f)
        return 1
    print("win16dib %s: ok" % tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
