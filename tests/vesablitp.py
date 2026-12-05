#!/usr/bin/env python3
"""A package's PLANE blit on the packed display (SPEC.md 120.11.2), held to
mode 12h's picture of the same package (SPEC.md 110.14.4).

    make vesatest && python3 tests/vesablitp.py [--leg 16|8] [--png DIR]

Boots build/vgablitp.img (no SYSTEM.CFG: a plain VGA, mode 12h),
build/vesablitp.img (1024x768x16) and build/vesablitp8.img (1024x768x8) -
each tests/vesa.py's disk plus \\AUTOSTRT\\DKCLOK.LNK, a link to Desk Clock -
so each machine boots straight into the clock. Desk Clock composes its face
in four planes on a colour display and puts it down with OSAPI_GFX_BLITP,
which it first PROBES; refused, it falls back to a one-plane face. On a
packed display VX_BLITP draws the planes as pixels.

THE REFERENCE IS THE VGA LEG, pixel by pixel, never a colour count. The
clock's round dial leaves corners where the DESKTOP shows through: the clock
reads two pixels of the ground off the glass and composes the desktop's own
dither into them (110.14.4), so the dither runs on through the corners with
no seam. Per leg, every 2x2 block of the clock's window is classed GROUND (all four
pixels the desktop's pattern at their screen positions, read off a far
corner of the desktop - a solid area never is, so the hands moving cannot
change it) or FACE; the assertions are

  - the ground mask, relative to the window, is the VGA leg's block for block
    - so the corners are the desktop on every display and nothing else is
    (the reference must have ground there at all, which is the four-plane
    face: the one-plane face on a colour display composes them white);
  - every FACE pixel is a colour the VGA leg's face also has (the hands and
    the digits move with the clock, so their pixels are not compared, but
    the colours they are drawn in are).

Round 1's version of this row asserted "a block of 2,000+ EGA magenta
pixels" as the correct face; that magenta was the defect (fix-bpwalk D8,
2026-12-05): OSAPI_GFX_SAVE answers pixels, not planes, on a packed display,
the clock decoded them as planes, and its 8-byte sample buffer took 32.
Broken on purpose (measured): dk_gsample's call to dk_gpack taken out - 821
of 1,011 ground blocks differ at 16bpp and at 8bpp, and the 16bpp face has
EGA magenta. QEMU by name, vesa's reason.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88geom                                             # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import blitpwalk                                            # noqa: E402

IMG = {"vga": "build/vgablitp.img", "16": "build/vesablitp.img",
       "8": "build/vesablitp8.img"}


def ega(c):
    """A screen colour -> its EGA levels: QEMU renders VGA's 6-bit DAC and
    the 565 words to slightly different 8-bit values, so a gun is classed by
    its nearest of 00, 55, AA and FF."""
    return tuple(min(range(4), key=lambda k: abs(g - (0, 85, 170, 255)[k]))
                 for g in c)


def leg_picture(leg, png):
    S = os88sym.linear
    # UNDER $OS88_MEGA the machine is kern_mega's on Bochs's VBE (vesa.launch:
    # the gate disk rebuilt on mega.img with its SYSTEM.CFG, so the 8bpp leg's
    # class byte rides across) and the socket is vesa's; the VGA leg is the
    # same disk with no SYSTEM.CFG, i.e. kern_mega's own mode 12h desktop
    sock, pid = (vesa.SOCK, vesa.PIDFILE) if os88qemu.MEGA else \
        (blitpwalk.SOCK, blitpwalk.PIDFILE)
    os88qemu.kill(pid, sock)
    if os88qemu.MEGA:
        vesa.launch(IMG[leg])
    else:
        blitpwalk.launch(IMG[leg])
    try:
        q = heapmap.Qmp(sock)
        if not os88qemu.kernel_up(q, S, secs=120.0, what="the desktop"):
            raise SystemExit("%s: the desktop never came up" % leg)
        if not os88qemu.acted(q, lambda: bool(os88geom.instances(q, S)),
                              secs=60.0, what="Desk Clock", poll=0.25):
            raise SystemExit("%s: the AUTOSTRT link opened no clock" % leg)
        os88qemu.ui_done(q, S, cap=12.0, what="the first paint")
        os88qemu.pace(q, 3.0)
        wins = os88geom.win_list(q, S)
        x, y, w, h = os88geom.win_rect(q, wins[0], S)
        sw, sh, pix = vesa.screendump(q, "vesablitp")
        if png:
            shot.png(os.path.join(png, "vesablitp-%s.png" % leg), sw, sh,
                     pix)
    finally:
        os88qemu.kill(pid, sock)

    def px(X, Y):
        i = (Y * sw + X) * 3
        return ega((pix[i], pix[i + 1], pix[i + 2]))
    # the desktop's pattern, off a far corner: one colour for each parity
    rx, ry = sw - 200, sh - 100
    pat = {(rx + ry) & 1: px(rx, ry), (rx + ry + 1) & 1: px(rx + 1, ry)}
    # GROUND by 2x2 block: all four pixels the pattern's. A solid area (the
    # white dial, a black hand) matches the dither in half its pixels at
    # most, so a block of it is never ground and the mask does not move
    # with the time
    ground = {}
    face = set()
    for j in range(0, h - 1, 2):
        for i in range(0, w - 1, 2):
            g = all(px(x + i + a, y + j + b) == pat[(x + i + a + y + j + b) & 1]
                    for a in (0, 1) for b in (0, 1))
            ground[(i, j)] = g
            if not g:
                face.update(px(x + i + a, y + j + b)
                            for a in (0, 1) for b in (0, 1))
    print("vesablitp %s: clock at (%d,%d) %dx%d, %d ground 2x2 blocks, face "
          "colours %r" % (leg, x, y, w, h, sum(ground.values()),
                          sorted(face)))
    return (w, h), ground, face, pat


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", choices=("16", "8"), action="append")
    ap.add_argument("--png", help="a directory for the screenshots")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    fails = []
    ref = leg_picture("vga", a.png)
    if ref[3][0] == ref[3][1]:
        fails.append("vga: the desktop is not a dither - nothing to hold "
                     "the corners to")
    if sum(ref[1].values()) < 50:
        fails.append("vga: the reference clock has no ground in its "
                     "corners (%d blocks): not the four-plane face"
                     % sum(ref[1].values()))
    for leg in a.leg or ["16", "8"]:
        size, ground, face, _ = leg_picture(leg, a.png)
        if size != ref[0]:
            fails.append("%s: the clock is %dx%d, mode 12h's %dx%d"
                         % ((leg,) + size + ref[0]))
            continue
        bad = [p for p in ground if ground[p] != ref[1][p]]
        if bad:
            fails.append("%s: %d 2x2 blocks of the clock are ground on one "
                         "display and not the other (first at %r, ground on "
                         "VGA: %r)" % (leg, len(bad), bad[0], ref[1][bad[0]]))
        extra = face - ref[2]
        if extra:
            fails.append("%s: face colours mode 12h does not draw: %r"
                         % (leg, sorted(extra)))
    if fails:
        print("vesablitp: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesablitp: ok - Desk Clock's four-plane face is mode 12h's on the "
          "packed display")
    return 0


if __name__ == "__main__":
    sys.exit(main())
