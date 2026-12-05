#!/usr/bin/env python3
"""OSAPI_GFX_BLITP's region walk (SPEC.md 5.4.3.6, DI bit 14), under a
covering window, on a plain VGA and on the VESA desktop at 16bpp and 8bpp.

    make vesatest && python3 tests/blitpwalk.py [--leg vga|16|8] [--png DIR]

Boots build/bpwalkv.img (no SYSTEM.CFG: a plain VGA), build/bpwalk.img
(1024x768x16) and build/bpwalk8.img (1024x768x8) - each a system disk with
tests/bpwalk/'s package opened at boot. The package's TIMER, its own clip
region armed, puts a 128x32 four-plane block down with ONE OSAPI_GFX_BLITP
asking for the walk every 165 ms; the block is the Browser's layout (the
four planes of a row interleaved, DI = 16, BP = 64) and its 8x8 cell (c, b)
is colour (c + 5b) AND 15, so all sixteen colours are in every band.

WHAT IT ASSERTS, per leg:

  - S0, the package alone: the block is found on the glass with SIXTEEN
    DISTINCT colours and every cell the colour its index says - which fixes
    the leg's colour of each index for what follows (a CLIP_SET region of
    one fragment is already a walk);
  - the A: Disk window opened, then dragged three times - its corner 45
    pixels into the block and 12 rows down, then 77 and 19 (both off the
    byte grid, so a piece's left edge is a mask and its top row is not the
    block's), then clear of it: after each, with the timer's walked blits and
    the damage repaint both landed, every block pixel outside the window is
    its cell's colour.

This is the walk's gate, and it was written for QA's V1 (fix-bpwalk,
2026-12-05: the Browser's pictures black and white after a covering window
moved). The walk was exact on the tree as it stood - every leg green - and
V1's cause was the Browser's two-colour claim (SPEC.md 71.11.1,
tests/brcover.py). Broken on purpose (measured): gfx_bppiece's frame offset
GFX_BPSTEP 14 -> 10, so every piece reads a wrong word for its plane step -
all three legs red at S0, no block of sixteen colours on the glass. QEMU by
name: vesa's reason (the VBE BIOS is `-vga std`'s), and the VGA leg rides
the same machine.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88build as _B                                      # noqa: E402
import os88fixture                                          # noqa: E402
import os88geom                                             # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import subprocess                                           # noqa: E402
import vesa                                                 # noqa: E402
from os88geom import VID_VESA                               # noqa: E402

SOCK, PIDFILE = os88qemu.paths("bpwalk")
IMG = {"vga": "build/bpwalkv.img", "16": "build/bpwalk.img",
       "8": "build/bpwalk8.img"}
COLS, ROWS, CELL = 16, 32, 8


def idx(c, b):
    return (c + 5 * b) & 15


def launch(img):
    os88fixture.need(img, "build/apps.img")
    em = "qemu" + "-system-i386"     # never whole on a command line
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), _B.at("build/apps.img"), SOCK, PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)


class Mouse:
    def __init__(self, w, h):
        self.screen = "%dx%d" % (w, h)

    def run(self, *args):
        subprocess.run(["python3", "tools/mouse.py", "--screen", self.screen,
                        SOCK] + list(args), cwd=ROOT, check=True,
                       capture_output=True)

    def drag(self, x0, y0, x1, y1):
        self.run("to", str(x0), str(y0))
        self.run("down")
        self.run("to", str((x0 + x1) // 2), str((y0 + y1) // 2))
        self.run("to", str(x1), str(y1))
        self.run("up")

    def dblclick(self, x, y):
        self.run("to", str(x), str(y))
        subprocess.run(["python3", "tools/qmp.py", SOCK,
                        "mouse_button 1", "sleep 0.08", "mouse_button 0",
                        "sleep 0.12",
                        "mouse_button 1", "sleep 0.08", "mouse_button 0"],
                       cwd=ROOT, check=True, capture_output=True)


def find_block(pix, sw, sh, r):
    """The block's top left inside window rect r: x on the byte grid, every
    cell of band 0 uniform and the sixteen of them distinct. None if not."""
    x0, y0, x1, y1 = r
    for y in range(y0, y1 - ROWS):
        for x in range((x0 + 7) & ~7, x1 - COLS * CELL + 1, 8):
            cols = []
            ok = True
            for c in range(COLS):
                cx = x + c * CELL
                v = vesa.px(pix, sw, cx, y)
                if (vesa.px(pix, sw, cx + 7, y) != v or
                        vesa.px(pix, sw, cx + 3, y + 7) != v):
                    ok = False
                    break
                cols.append(v)
            if not ok or len(set(cols)) != 16:
                continue
            # ...and the bands below it: cell (c, b) is cell
            # ((c + 5b) AND 15, 0)'s colour
            if all(vesa.px(pix, sw, x + c * CELL + 3, y + b * CELL + 3) ==
                   cols[idx(c, b)] for b in range(1, ROWS // CELL)
                   for c in range(COLS)):
                return x, y
    return None


def check(pix, sw, bx, by, pal, skip=None):
    """Block pixels that are not their cell's colour, outside rect skip."""
    bad = []
    for y in range(ROWS):
        for x in range(COLS * CELL):
            X, Y = bx + x, by + y
            if skip and skip[0] <= X < skip[2] and skip[1] <= Y < skip[3]:
                continue
            want = pal[idx(x // CELL, y // CELL)]
            if vesa.px(pix, sw, X, Y) != want:
                bad.append((X, Y, vesa.px(pix, sw, X, Y), want))
    return bad


def one(leg, png):
    fails = []
    S = os88sym.linear
    os88qemu.kill(PIDFILE, SOCK)
    launch(IMG[leg])
    try:
        q = heapmap.Qmp(SOCK)
        if not os88qemu.kernel_up(q, S, secs=120.0, what="the desktop"):
            return ["the desktop never came up"]
        kind = 0 if leg == "vga" else VID_VESA
        os88qemu.acted(q, lambda: vesa.byte(q, "vid_kind") == kind, 30.0,
                       "vid_kind %d" % kind, poll=0.25)
        if vesa.byte(q, "vid_kind") != kind:
            return ["the desktop did not come up on kind %d" % kind]
        if not os88qemu.acted(q, lambda: bool(os88geom.instances(q, S)),
                              secs=60.0, what="the package", poll=0.25):
            return ["the AUTOSTRT link opened no instance"]
        os88qemu.ui_done(q, S, cap=12.0, what="the first paint")
        os88qemu.pace(q, 1.5)                   # the first ticks
        sw, sh, _ = vesa.screendump(q, "bpwalk")
        m = Mouse(sw, sh)

        def snap(name):
            m.run("to", str(sw - 20), str(sh - 40))   # out of every rect
            os88qemu.pace(q, 1.0)                     # six ticks
            w, h, p = vesa.screendump(q, "bpwalk")
            if png:
                shot.png(os.path.join(png, "blitpwalk-%s-%s.png" % (leg,
                                                                    name)),
                         w, h, p)
            return p

        def rect(slot):
            x, y, w, h = os88geom.win_rect(q, slot, S)
            return (x, y, x + w, y + h)

        s0 = snap("s0")
        z = os88geom.zorder(q, S)
        mine = rect(z[-1])
        at = find_block(s0, sw, sh, mine)
        if not at:
            return ["S0: no block of sixteen distinct colours in the "
                    "package's window %r - the walk drew it wrong before "
                    "anything covered it" % (mine,)]
        bx, by = at
        pal = {}
        for c in range(COLS):
            pal[idx(c, 0)] = vesa.px(s0, sw, bx + c * CELL + 3, by + 3)
        bad = check(s0, sw, bx, by, pal)
        print("blitpwalk %s: block at (%d,%d), S0 %d wrong pixels"
              % (leg, bx, by, len(bad)))
        if bad:
            fails.append("S0: %d block pixels wrong (first %r)" % (len(bad),
                                                                  bad[0]))
        # the A: Disk window, then its top left onto (bx+45, by+12)
        m.dblclick(sw - 49, 45)
        os88qemu.pace(q, 3.0)
        z = os88geom.zorder(q, S)
        disk = z[-1]
        r = rect(disk)
        if r == mine:
            return fails + ["no Disk window opened"]
        # three drags: each move exposes what the window covered, and the
        # block's damage repaint draws it under the region. The corners
        # are off the byte grid on purpose (a piece's left edge a mask)
        for n, (tx, ty) in enumerate(((bx + 45, by + 12), (bx + 77, by + 19),
                                      (bx + 300, by + 200)), 1):
            m.drag(r[0] + 60, r[1] + 6, tx + 60, ty + 6)
            os88qemu.pace(q, 2.0)
            r = rect(disk)
            pix = snap("s%d" % n)
            bad = check(pix, sw, bx, by, pal, skip=r)
            print("blitpwalk %s: Disk window at %r, %d wrong block pixels "
                  "outside it" % (leg, r, len(bad)))
            if n < 3 and not (bx < r[0] < bx + COLS * CELL and
                              by < r[1] < by + ROWS):
                fails.append("drag %d: the Disk window is not over the "
                             "block: %r" % (n, r))
            if bad:
                fails.append("drag %d: %d visible block pixels wrong (first "
                             "%r): the damage repaint's walked pieces drew "
                             "the wrong source" % (n, len(bad), bad[0]))
    finally:
        os88qemu.kill(PIDFILE, SOCK)
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", choices=("vga", "16", "8"), action="append")
    ap.add_argument("--png", help="a directory for the screenshots")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    bad = []
    for leg in a.leg or ["vga", "16", "8"]:
        bad += ["%s: %s" % (leg, f) for f in one(leg, a.png)]
    if bad:
        print("blitpwalk: FAIL")
        for b in bad:
            print("  " + b)
        return 1
    print("blitpwalk: ok - every walked piece draws its own four planes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
