#!/usr/bin/env python3
"""WIN16 reads the packed display (SPEC.md 120.19).

    make vesatest && make win16fixtures && python3 tests/win16vesa.py [--png out.png]

*As a user of a Windows 3.x program on the 1024x768 VESA desktop, what it
reads back off the screen - a pixel, a copy of the screen, a raster operation
onto it, text cut by a clip edge - works as on a VGA.*

Boots build/vesapx.img - tests/vesa.py's disk plus \\AUTOSTRT\\VESAPX.LNK, a
link to VESAPX.EXE (tests/win16/vesapx.c, `make win16fixtures`) on a B: this
row builds out of WIN16, DOS.O88 and the fixture. The fixture paints sixteen
stripes and checks GetPixel, a screen-to-bitmap BitBlt, SRCINVERT with a white
bitmap, SRCAND with a monochrome one and transparent text through a clip edge
that cuts its only chunk; its 32 x 32 lamp is green when every check held.

WHAT IT ASSERTS: the lamp is GREEN (its own verdict: GetPixel, the bitmap copy
and the clipped text read the screen right), and - read off the GLASS, not off
the program's say-so - the SRCINVERT row shows each stripe's complement and
the SRCAND row is black on the left of each cell and the stripe on its right.

THE RED IT WAS WRITTEN AGAINST: on a VESA display GetPixel answered
CLR_INVALID, the screen copy and the raster operations drew nothing (their
refusal was `cmp dl, VID_KIND_VESA / je .out`), and the cut text chunk was
dropped: the lamp was RED, the SRCINVERT row stayed the original stripes and
the SRCAND row was never cut. QEMU by name, vesa's reason.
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
import os88fixture                                          # noqa: E402
import os88build as _B                                      # noqa: E402
import os88qemu                                             # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402

# os8088's sixteen, as the glass shows them (the DAC's 6-bit guns 0/21/42/63)
DAC = [(0, 0, 0), (0, 0, 42), (0, 42, 0), (0, 42, 42),
       (42, 0, 0), (42, 0, 42), (42, 21, 0), (42, 42, 42),
       (21, 21, 21), (21, 21, 63), (21, 63, 21), (21, 63, 63),
       (63, 21, 21), (63, 21, 63), (63, 63, 21), (63, 63, 63)]
GLASS = [tuple((g * 255 + 31) // 63 for g in c) for c in DAC]


def q4(c):
    """A QEMU 565 -> 888 channel, back to the nearest of the DAC's four."""
    return min((0, 85, 170, 255), key=lambda v: abs(v - c))


def ega(pix, w, x, y):
    return tuple(q4(c) for c in vesa.px(pix, w, x, y))


LAMPS = (GLASS_GREEN, GLASS_RED) = ((85, 255, 85), (255, 85, 85))   # indexes 10 and 12


def index(c):
    """The sixteen's index of a glass colour, or None."""
    for i, g in enumerate(GLASS):
        if tuple(q4(v) for v in g) == c:
            return i
    return None


def lamp(pix, sw, sh):
    """(x, y, colour) of the 32 x 32 solid lamp, green or red, or None."""
    for y in range(24, sh - 32, 2):
        for x in range(0, sw - 32, 2):
            c = ega(pix, sw, x, y)
            if c not in LAMPS:
                continue
            if all(ega(pix, sw, x + dx, y + dy) == c
                   for dx, dy in ((0, 0), (31, 0), (0, 31), (31, 31), (15, 15))):
                # back up to the corner: the scan may have entered it late
                while ega(pix, sw, x - 1, y) == c:
                    x -= 1
                while ega(pix, sw, x, y - 1) == c:
                    y -= 1
                return x, y, c
    return None


def pkgs():
    """WIN16 and its DOS.O88 for the B: disk: the shipped pair, or - under
    kern_mega (OS88_MEGA, tests/megaport.txt) - the ARMS (SPEC.md 20.18,
    124.31): WIN16 on kern_mega rides build/megak/apps/win16.o88 and kern_dos'
    own DOS.O88, and the shipped pair refuses there"""
    if os88qemu.MEGA:
        return ["build/megak/apps/win16.o88", "build/megak/kdos/DOS.O88"]
    return ["build/win16.o88", "build/win16/DOS.O88"]


def launch(img, b):
    if os88qemu.MEGA:       # kern_mega on Bochs's VBE: tests/vesa.py's launch
        return vesa.launch(img, b, declared=False)
    os88fixture.need(img)
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), b, vesa.SOCK, vesa.PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(vesa.PIDFILE, vesa.SOCK)


class Stop(Exception):
    pass


def main():
    out_png = None
    imgs = [("build/vesapx.img", "%dx%dx16" % (vesa.WANT_W, vesa.WANT_H)),
            ("build/vesapx8.img", "800x600x8")]    # (800x600 on kern_mega's Bochs)
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--img":
            imgs = [(args.pop(0), "custom")]
    if not os.path.exists("build/win16/VESAPX.EXE"):
        print("win16vesa: SKIP - no build/win16/VESAPX.EXE (`make win16fixtures`)")
        return 77
    bad = 0
    for img, tag in imgs:
        png = out_png and out_png.replace(".png", "-%s.png" % tag)
        bad += leg(img, tag, png)
    return 1 if bad else 0


def leg(img, tag, out_png):
    work = tempfile.mkdtemp(prefix="w16v-")
    bimg = os.path.join(work, "b.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", bimg, "--size", "1440",
                    *pkgs(), "build/win16/VESAPX.EXE",
                    "--folder", "SYSTEM/APPDATA", "--folder", "SYSTEM/APPDATA/WIN16"],
                   check=True, capture_output=True)
    vesa.kill_stale()
    launch(img, bimg)
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        if not vesa.desk_up(q, fails, autostart=False):
            raise Stop()
        found = {}

        def glass():
            sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            L = lamp(pix, sw, sh)
            found.update(sw=sw, sh=sh, pix=pix, lamp=L)
            return L is not None
        # host: VESAPX's lamp is a pixel pattern found by scanning a whole 1024x768 dump; WIN16 takes tens of guest s to start it, so the floor keeps the scan off 20 dumps a second
        if not os88qemu.acted(q, glass, 90.0, "VESAPX's lamp", poll=2.0):
            fails.append("VESAPX never painted its lamp (WIN16 did not start it?)")
            if "pix" in found and out_png:
                shot.png(out_png, found["sw"], found["sh"], found["pix"])
            raise Stop()
        sw, sh, pix = found["sw"], found["sh"], found["pix"]
        lx, ly, lc = found["lamp"]
        if out_png:
            shot.png(out_png, sw, sh, pix)
        print("win16vesa %s: the lamp at %d,%d is %s" % (tag, lx, ly,
              "GREEN" if lc == GLASS_GREEN else "RED"))
        if lc != GLASS_GREEN:
            fails.append("the lamp is RED: the fixture's own checks failed")
        # --- the glass: the original stripes, SRCINVERT's and SRCAND's ----
        for i in range(16):
            sx = lx + i * 16
            org = index(ega(pix, sw, sx + 8, ly + 48))
            inv = index(ega(pix, sw, sx + 8, ly + 68))
            lft = ega(pix, sw, sx + 3, ly + 85)
            rgt = index(ega(pix, sw, sx + 12, ly + 85))
            if org != i:
                fails.append("stripe %d is index %s on the glass" % (i, org))
            if inv != 15 - i:
                fails.append("SRCINVERT stripe %d is index %s, want %d"
                             % (i, inv, 15 - i))
            if lft != (0, 0, 0) or rgt != i:
                fails.append("SRCAND cell %d: left %s right %s, want black "
                             "and index %d" % (i, lft, rgt, i))
    except Stop:
        pass
    finally:
        vesa.kill_stale()
        shutil.rmtree(work, ignore_errors=True)
    if fails:
        print("win16vesa %s: FAIL" % tag)
        for f in fails:
            print("  " + f)
        return 1
    print("win16vesa %s: ok - GetPixel, the screen copy, SRCINVERT, SRCAND and "
          "the cut text read the packed display" % tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
