#!/usr/bin/env python3
"""Hibernate and wake on the MCGA desktop (SPEC.md 87, 39.35).

    python3 tests/mcgahiber.py [--break kind|wipe]

Registered as `mcgahiber` (soak).  tests/hibernate.py proves the RESUME on a
CGA machine and (hibernatem) a Hercules one; nobody had run it with the
desktop in MCGA's mode 11h, where the wake must put back a 640x480 1bpp
framebuffer at A000 - 38,400 bytes of it - and the kind (5) the About box's
witness and the bar's layout all hang off.

A private `VIDEO=mcga` tree (never `build/`) supplies the kernel, HIBER.DRV,
CTRL.DRV and the boot records; tests/hibernate.py's own fixture, boot,
hibernate and restart are used as they are (`_B.at` follows the tree once
`apply()` has run).  On `os8088_xt_vga_hdd`, XT-IDE's rung 0 like the CGA row.

  1. BEFORE: [vid_kind] = 5, 640 x 480, the About box open (the witness), and
     the framebuffer is read.
  2. Hibernate... by the mouse; the ROM's text screen; Space restarts.
  3. AFTER: [hb_resumes] = 1, the About instance back with its window,
     [vid_kind] = 5, [vid_mono] = 1, [vid_planes] = 1, 640 x 480, mode 11h's
     palette still showing ink (the glass is the framebuffer, bit for bit), and
     the framebuffer equals the one taken before to within the pointer's own
     footprint - the wake REPAINTS nothing it did not have to, and a desktop
     that came back wiped or in a CGA's mode would not.

--break (docs/WRITING-TESTS.md 1):
  kind   boots the SHIPPED VGA kernel instead of VIDEO=mcga: [vid_kind] != 5
  wipe   zeroes A000:0000..38400 after the wake, before the compare
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, "tools")
sys.path.insert(0, "tests")
sys.path.insert(0, "tests/unit")
import os88build                                           # noqa: E402
import os88geom as geom                                    # noqa: E402
import os88marty as M                                      # noqa: E402
import os88sym                                             # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--break", dest="brk", choices=("kind", "wipe"))
A = ap.parse_args()

TARGETS = ("kernel.sys", "boothd.bin", "mbr.bin", "hiber.drv", "ctrl.drv",
           "hdd.drv", "mines.o88")
MACHINE = "os8088_xt_vga_hdd"
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# pictures for the eye; $MCGA_SHOTS puts them somewhere kept
SHOTS = os.environ.get("MCGA_SHOTS") or os.path.join(_ROOT, "build", "mcga-shots")
FB = 0xA0000
FBLEN = 80 * 480
# the pointer is an arrow: a few rows of a few bytes each, drawn over (and
# restored from) the framebuffer - so a before/after frame may differ by that
# footprint and not by more
POINTER_BYTES = 16 * 4 * 2

fails = []


def check(ok, what, **kw):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what,
                         "" if ok or not kw else "   %s" % (kw,)), flush=True)
    if not ok:
        fails.append(what)


def shot(m, path):
    """The card's rendering as a PNG, for the eye (the assertions are reads)."""
    try:
        w, h, rgb = m.fbuf()
        M.write_png_rgb(path, w, h, rgb)
    except Exception as e:                       # noqa: BLE001 - not a check
        print("shot %s: %s" % (path, e))


def main():
    import hibernate as H                                   # noqa: E402
    if A.brk == "kind":
        tree = os88build.plain().apply()
    else:
        tree = os88build.tree("VIDEO=mcga", targets=TARGETS).apply()
    os.makedirs(SHOTS, exist_ok=True)
    H.MACHINE = MACHINE
    eq = os88sym.equates()
    VID_MCGA = eq["VID_MCGA"]
    print("== hibernate and wake, VIDEO=mcga tree %s on %s"
          % (tree.dir, MACHINE), flush=True)
    try:
        H.fixture()
        with H.boot(False) as m:
            from os88mouse import Mouse
            mo = Mouse(marty=m)
            S = m.sym

            def kind():
                return m.read(S("vid_kind"), 1)[0]

            def size():
                return struct.unpack("<HH", m.read(S("vid_w"), 2)
                                     + m.read(S("vid_h"), 2))
            check(kind() == VID_MCGA, "before: [vid_kind] = VID_MCGA (5)",
                  got=kind())
            check(size() == (640, 480), "before: 640 x 480", got=size())
            mo.menu(H.CHIP_X, H.CHIP_Y, H.CHIP_X, H.ABOUT_Y)    # the witness
            H.quiet(m)
            check(any(k == H.KIND_ABOUT for k, _ in H.instances(m)),
                  "the About box is up before hibernating")
            M.ui_done(m)
            before = m.read(FB, FBLEN)
            ink0 = sum(bin(b).count("1") for b in before)
            check(ink0 > 2000, "the desktop has ink before the hibernate",
                  ink=ink0)

            H.hibernate(m, mo, mouse=True)
            H.restart(m, lambda mm: H.word(mm, "hb_resumes") == 1,
                      "[hb_resumes] to reach 1")
            H.quiet(m)
            inst = H.instances(m)
            about = [w for k, w in inst if k == H.KIND_ABOUT]
            check(len(about) == 1 and H.visible(m, about[0]),
                  "the About box came back with the memory, window visible",
                  got=inst)
            check(kind() == VID_MCGA, "after: [vid_kind] = VID_MCGA",
                  got=kind())
            check(m.read(S("vid_mono"), 1)[0] == 1
                  and m.read(S("vid_planes"), 1)[0] == 1,
                  "after: [vid_mono] = 1, [vid_planes] = 1")
            check(size() == (640, 480), "after: 640 x 480", got=size())
            M.pace(m, 1.5)
            t0 = H.word(m, "ticks")
            M.pace(m, 1.0)
            check(H.word(m, "ticks") != t0, "the tick is running after the wake")
            M.ui_done(m)
            if A.brk == "wipe":
                m.write(FB, bytes(FBLEN))
            after = m.read(FB, FBLEN)
            diff = sum(1 for i in range(FBLEN) if before[i] != after[i])
            check(diff <= POINTER_BYTES,
                  "the framebuffer after the wake equals the one before to "
                  "within the pointer's footprint", differing=diff,
                  allowed=POINTER_BYTES)
            w, h, rgb = m.fbuf()
            bad = 0
            for y in range(480):
                for x in range(640):
                    i = (y * w + x) * 3
                    lit = 1 if (rgb[i] | rgb[i + 1] | rgb[i + 2]) else 0
                    if lit != (after[y * 80 + (x >> 3)] >> (7 - (x & 7))) & 1:
                        bad += 1
            check(bad == 0, "the glass is the framebuffer after the wake "
                  "(mode 11h is displayed, not just stored)", differing=bad)
            shot(m, os.path.join(SHOTS, "mcgahiber-resumed.png"))
    finally:
        H.sweep()
    if fails:
        print("mcgahiber: %d FAILED: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("mcgahiber: a hibernate and wake on the MCGA desktop: 640x480 mode "
          "11h, kind 5, the About box and the desktop back%s"
          % (" - WITH THE RED ARM APPLIED, WHICH SHOULD HAVE FAILED IT"
             if A.brk else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
