#!/usr/bin/env python3
"""Four packages' COLOUR faces on the packed display (SPEC.md 120.27.1).

    make vesatest && python3 tests/vesafaces.py [--only NAME]

Plan item R7: six packages probed OSAPI_GFX_BLITP, were refused on a packed
display and drew a mono face on a colour desktop; VX_BLITP (120.11.2) fixed
all of them with one kernel change and no package change. tests/vesablitp.py
holds Desk Clock; this row holds the four nothing else looked at, each on a
vesa.img system disk of its own (build/vesafaces-<pkg>.img: the package at
the root, an AUTOSTRT link, and for RealDMG its demo cartridge):

  isoTron   the window's surface is colour: 5,000+ pixels of EGA magenta and
            blue in the picture (the mono face is black, white and cyan);
  MIDIRack  the transport buttons carry their icons: 300+ pixels of the EGA
            dark grey (82,85,82) in the buttons' top rows (the mono fallback
            is the bare bevel and a label: 113);
  WireChat  the status LED is the shaded planar picture: 10+ grey pixels
            inside its 16x14 box (the fallback is a hollow outline: 0);
  RealDMG   Machine > Load Game > GBDEMO.GB, then the frame is the
            handheld's FOUR-GREEN ramp (SPEC.md 120.27.2, rw_dtab: 9BBC0F
            8BAC0F 306230 0F380F as RGB565): 500+ pixels of those four
            colours in the 160x144 picture, and every one of the four
            present (the dither is black and white only: 0; the pre-120.27.2
            four greys: 0 - the desktop owns no such green).

Broken on purpose (measured): gfx_blitp's `jb .no` made `jne .no` (the
pre-120.11.2 refusal) fails all four. QEMU by name, vesa's reason.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88qemu                                             # noqa: E402
import vesa                                                 # noqa: E402
import vesablit4                                            # noqa: E402

G_DARK = (82, 85, 82)       # EGA 8 as the card renders 565
G_LIGHT = (173, 170, 173)   # EGA 7
# RealDMG's rw_dtab (09DE1h 08D61h 03306h 009C1h) as the card renders 565
# (each field's top bits replicated into the low ones), lightest first
RAMP = ((156, 190, 8), (140, 174, 8), (49, 97, 49), (8, 56, 8))
CHROMA = {(173, 0, 173), (0, 0, 173)}    # EGA 5 and 1: the surface's, not the
                                       # mono face's cyan pen (EGA 11)


def count(pix, w, box, want):
    x0, y0, x1, y1 = box
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            if vesa.px(pix, w, x, y) in want:
                n += 1
    return n


def shot(q):
    return vesa.screendump(q, os.path.join(ROOT, "build", "vfaces-shot"))


def boot(pkg):
    vesa.kill_stale()
    # kern_mega: RealDMG's own ARM (the shipped package refuses there,
    # REALDMG-SPEC 10.3.4) on a gate disk the Makefile builds beside this one
    vesablit4.launch("build/vesafaces-%s%s.img"
                     % (pkg, "-m" if pkg == "realdmg" and os88qemu.MEGA
                        else ""))
    q = heapmap.Qmp(vesa.SOCK)
    fails = []
    vesa.desk_up(q, fails)
    return q, fails


# EVERY count reads the dump at ITS OWN width: these were written against
# QEMU's 1024x768 and passed 1024 as the stride, so on kern_mega's Bochs
# (800x600, its largest VBE mode) the box was read off the wrong rows -
# WireChat's shaded LED, on the glass at (424..432, 42..50), counted 0 and
# was reported as the mono outline (fix-mega F3). The boxes themselves hold
# at both sizes: each package opens at the same origin.
def iso(q):
    w, _, pix = shot(q)
    return count(pix, w, (8, 48, 650, 450), CHROMA), 5000, "chromatic pixels"


def midi(q):
    w, _, pix = shot(q)
    return count(pix, w, (160, 208, 410, 224), {G_DARK}), 300, \
        "dark-grey icon pixels"


def wchat(q):
    w, _, pix = shot(q)
    return count(pix, w, (422, 38, 438, 52), {G_DARK, G_LIGHT}), 10, \
        "grey LED pixels"


def root_row(name):
    """Where the Open dialog lists `name` in kern_mega's twin root (folders
    first, then files, each by name), read off the image itself: the twin's
    root carries mega.img's own files above the cartridge."""
    import os88fat
    fat = os88fat.Fat12(vesa.launch.srv.a_img)
    dirs, files = [], []
    for _, _, e in fat.entries():
        if e[11] & 0x0A or e[0] == 0x2E:        # the label, hidden files
            continue                            #   (the drivers), "." ".."
        (dirs if e[11] & 0x10 else files).append(fat.pretty(e[:11]))
    return (sorted(dirs) + sorted(files)).index(name)


def dmg_load_mega(m):
    """Machine > Load Game > GBDEMO.GB on kern_mega's twin: the cartridge is
    further down the list, scrolled into view by the list's down arrow
    (tests/realdmgdepth.py's dmg_mega, the same flow)."""
    m.press(147, 9)
    m.release_at(170, 28)
    time.sleep(4)                           # host: the dialog opening
    m.dblclick(143, 128)                    # ".." to the root
    time.sleep(4)                           # host: the listing
    row = root_row("GBDEMO.GB")
    for _ in range(max(0, row - 7)):
        m.click(344, 254)
        time.sleep(1)
    m.dblclick(170, 128 + 16 * min(row, 7))


def dmg(q, wait=True):
    m = vesa.Mouse()
    if os88qemu.MEGA:
        dmg_load_mega(m)
    else:
        dmg_load_std(m)
    return dmg_wait(q, wait)


def dmg_load_std(m):
    m.press(147, 9)                         # Machine > Load Game...
    m.release_at(170, 28)
    time.sleep(3)                           # host: the dialog opening
    m.dblclick(143, 128)                    # ".." out of MEDIA
    time.sleep(3)                           # host: the listing
    m.dblclick(170, 208)                    # GBDEMO.GB


def dmg_wait(q, wait):
    if not wait:
        return 0, 0, ""
    for _ in range(30):                     # the notice, then the first frame
        time.sleep(3)                       # host: the worker's first frames
        w, _, pix = shot(q)
        per = [count(pix, w, (160, 80, 320, 222), {c}) for c in RAMP]
        n = sum(per)
        if n >= 500 and min(per) > 0:
            break
    print("vesafaces: realdmg ramp pixels by shade (lightest first): %r"
          % (per,))
    if min(per) == 0:                       # a shade missing is not the ramp
        n = min(n, 499)
    return n, 500, "green-ramp frame pixels"


CASES = (("isotron", iso), ("midirack", midi), ("wirechat", wchat),
         ("realdmg", dmg))


def main():
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    bad = []
    for pkg, fn in CASES:
        if only and pkg != only:
            continue
        try:
            q, fails = boot(pkg)
            if fails:
                bad.append("%s: %s" % (pkg, fails))
                continue
            time.sleep(3)                   # host: the package's first paint
            try:
                n, want, what = fn(q)
            except subprocess.CalledProcessError as e:
                # tools/mouse.py exits 1 when the guest it drives has
                # faulted (kern_mega's #GP card): name it, do not traceback
                bad.append("%s: the pointer driver failed (%s) - the guest "
                           "faulted or stopped answering" % (pkg, e.cmd[-3:]))
                continue
        finally:
            vesa.kill_stale()
        print("vesafaces: %-8s %6d %s (want >= %d)" % (pkg, n, what, want))
        if n < want:
            bad.append("%s: %d %s, want >= %d - the mono face (or the old greys) was drawn"
                       % (pkg, n, what, want))
    if bad:
        print("vesafaces: FAIL")
        for b in bad:
            print("  " + b)
        return 1
    print("vesafaces: ok - four colour faces on the packed display")
    return 0


if __name__ == "__main__":
    sys.exit(main())
