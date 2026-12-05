#!/usr/bin/env python3
"""A package's PLANE blit on the packed display (SPEC.md 120.11.2).

    make vesatest && python3 tests/vesablitp.py [--png out.png] [--img disk]

Boots build/vesablitp.img - tests/vesa.py's disk plus \\AUTOSTRT\\DKCLOK.LNK,
a link to Desk Clock (STIKAPPS\\DESKCLOK.O88) - so the machine boots straight
into Desk Clock on the 1024x768x16 desktop. Desk Clock composes its COLOUR
face in four planes and puts it down with OSAPI_GFX_BLITP, which it first
PROBES (DI bit 15) and falls back to a one-plane black-and-white face when
refused; gfx_blitp refused every packed display until VX_BLITP (SPEC.md
120.11.2), so the clock drew in monochrome on a colour desktop.

WHAT IT ASSERTS: the glass holds a large block of one chromatic EGA colour
(the face's panel, 2,000 pixels or more of a colour that is neither black,
white nor a grey) and the clock's black hands and rim stand on it - the plane
translation put the right palette index down, as the card renders 565. The
desktop around it is black and white, so every chromatic pixel is the
package's. Broken on purpose (measured): vxp_blitp composing the index with two
planes swapped paints the panel another colour and the row FAILS; the kernel
refusing the probe again (`jne .no` for `jb .no` in gfx_blitp) leaves the
mono face and the row FAILS with no chromatic pixel at all. QEMU by name,
vesa's reason.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import vesablit4                                            # noqa: E402

from vesablit4 import EGA16, q565                           # noqa: E402

MIN_PANEL = 2000


def main():
    out_png = None
    img = "build/vesablitp.img"
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--img":
            img = args.pop(0)
    vesa.kill_stale()
    vesablit4.launch(img)
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        vesa.desk_up(q, fails)
        sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png, sw, sh, pix)
        if (sw, sh) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("screen is %dx%d, want %dx%d" %
                         (sw, sh, vesa.WANT_W, vesa.WANT_H))
        else:
            greys = {q565(EGA16[i]) for i in (0, 7, 8, 15)}
            count = {}
            for y in range(sh):
                for x in range(sw):
                    c = vesa.px(pix, sw, x, y)
                    if c not in greys:
                        count[c] = count.get(c, 0) + 1
            chroma = {q565(c): i for i, c in enumerate(EGA16)
                      if i not in (0, 7, 8, 15)}
            ega = {c: n for c, n in count.items() if c in chroma}
            top = max(ega.items(), key=lambda kv: kv[1]) if ega else None
            print("vesablitp: chromatic EGA pixels %r" %
                  {chroma[c]: n for c, n in sorted(ega.items())})
            if not top or top[1] < MIN_PANEL:
                fails.append("no colour face: the largest chromatic EGA block "
                             "is %s pixels, want >= %d (the mono face, or "
                             "nothing, was drawn)" %
                             (top[1] if top else 0, MIN_PANEL))
            elif chroma[top[0]] != 5:
                fails.append("the face's panel is EGA colour %d, want 5 "
                             "(magenta)" % chroma[top[0]])
    finally:
        vesa.kill_stale()
    if fails:
        print("vesablitp: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesablitp: ok - Desk Clock's four-plane face on the packed display")
    return 0


if __name__ == "__main__":
    sys.exit(main())
