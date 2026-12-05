#!/usr/bin/env python3
"""The desktop ink on an MCGA desktop (SPEC.md 39.35.2).

    python3 tests/mcgaink.py [--png out.png]

A private `VIDEO=mcga` tree (os88build.tree), QEMU's standard VGA: the BIOS
sets mode 11h as a single-plane 640x480 framebuffer, the kernel believes it
is on an MCGA ([vid_kind] = VID_MCGA). What this PROVES: the compact Display
page offers the ink button on an MCGA (cp_vid_inkok), a press steps
[vid_cgaink], and the apply path runs and changes what the card draws (a VGA
takes the attribute-palette arm of vid_ink_apply, the probe `AX=1200h` BL=10h
answering). What it does NOT prove: a real MCGA's DAC - a VGA decodes no 3D9h
and has an Attribute Controller the MCGA lacks. `vm/ps2-m30` on 86Box is the
instrument for that, and nothing here claims it.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import dispcp                                               # noqa: E402
import heapmap                                              # noqa: E402
import os88build                                            # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H           # noqa: E402

VID_MCGA = 5
SOCK, PIDFILE = os88qemu.paths("mcgaink")


def main():
    out_png = None
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    t = os88build.tree("VIDEO=mcga", targets=("os8088.img", "apps.img")).apply()
    img, apps = t.img("os8088.img"), t.img("apps.img")
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse -display none -qmp unix:%s,server,nowait"
        " -daemonize -pidfile %s" % (img, apps, SOCK, PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)
    q = heapmap.Qmp(SOCK)
    S = os88sym.linear
    fails = []

    def run(*a):
        subprocess.run(["python3", "tools/mouse.py", "--screen", "640x480",
                        SOCK] + list(a), cwd=ROOT, check=True,
                       capture_output=True)

    def lit(path):
        ppm = os.path.abspath(path + ".ppm")
        q.hmp('screendump "%s"' % ppm)
        w, h, pix = shot.read_ppm(ppm)
        os.unlink(ppm)
        n = {}
        for i in range(0, w * h * 3, 3):
            c = (pix[i], pix[i + 1], pix[i + 2])
            n[c] = n.get(c, 0) + 1
        return w, h, pix, n

    os88qemu.acted(q, lambda: q.read(S("vid_kind"), 1)[0] == VID_MCGA, 120.0,
                   "vid_kind = VID_MCGA")
    os88qemu.pace(q, 3.0)
    import cpface
    cpface.compact(q, S)
    run("to", "12", "8")
    run("down")
    os88qemu.pace(q, 0.8)
    run("to", "12", str(MBAR_H + 1 + MENU_ITEM_H + 8))
    os88qemu.pace(q, 0.8)
    run("up")
    os88qemu.pace(q, 2.0)
    win = dispcp._cp_win(q, S)
    if win is None:
        print("mcgaink: FAIL\n  no Control Panel window")
        return 1
    wx, wy = win
    hide = q.read(S("cp_hide"), 1)[0]
    row = sum(1 for r in range(dispcp.CP_IVID) if not (hide & (1 << r)))
    run("click", str(wx + 1 + dispcp.CP_IX + 30),
        str(wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH
            + dispcp.CP_IROWH // 2))
    os88qemu.pace(q, 2.0)
    if q.read(S("cp_sel"), 1)[0] != dispcp.CP_IVID:
        print("mcgaink: FAIL\n  the Display page did not open")
        return 1
    ink0 = q.read(S("vid_cgaink"), 1)[0]
    w, h, pix0, n0 = lit(os.path.join(ROOT, "build", "mcgaink-shot"))
    run("click", str(wx + 1 + dispcp.CP_RX + dispcp.CPV_BTNX + 40),
        str(wy + TITLE_H + 1 + dispcp.CPV_BTNY + 9))
    os88qemu.pace(q, 2.0)
    ink1 = q.read(S("vid_cgaink"), 1)[0]
    if ink1 == ink0:
        fails.append("the ink button did nothing on an MCGA (vid_cgaink %d)" % ink0)
    w, h, pix1, n1 = lit(os.path.join(ROOT, "build", "mcgaink-shot"))
    if out_png:
        shot.png(out_png, w, h, pix1)
    if n1.get((255, 255, 255), 0) >= n0.get((255, 255, 255), 0) and ink1 != ink0:
        fails.append("no pixel left white after the ink step: the apply did "
                     "not reach the card (white %d -> %d)"
                     % (n0.get((255, 255, 255), 0), n1.get((255, 255, 255), 0)))
    if fails:
        print("mcgaink: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("mcgaink: ok - the ink steps %d -> %d on an MCGA desktop and the "
          "glass follows (a forced VGA: the apply path, not a real DAC)"
          % (ink0, ink1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
