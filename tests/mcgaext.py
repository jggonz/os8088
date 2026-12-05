#!/usr/bin/env python3
"""MCGA + HERCULES: the extended desktop (SPEC.md 39.35.1)

    python3 tests/mcgaext.py

`vid_dual_ok` used to refuse whenever the MCGA bit was set, which was a
software refusal: a PS/2 Model 30 has ISA slots and the Hercules probe already
runs there. This row boots a private VIDEO=mcga kernel (mode 11h forced on a
VGA - 640x480x1 at A000, byte for byte the MCGA's framebuffer) on MartyPC's
`os8088_xt_vga_herc`, which has a real Hercules beside the VGA, and asserts
the three arrangements 39.35.1 admits from guest memory (the live block, the
two vid_ctx records, [vid_avail]):

  1. MCGA primary, Hercules right: ndisp 2, display 1 is the Hercules at
     (640, MBAR_H), the desktop is 640 + 720 wide.
  2. Hercules primary: the OTHER display is the MCGA in mode 11h (kind 5,
     640x480 - NOT its mode-6 CGA row), at (720, MBAR_H).
  3. the MCGA switched to mode 6 (VID_CGA) with the Hercules: the existing
     Hercules+CGA pair, OFFERED rather than refused.

and that each card's framebuffer carries a desktop (is not blank).

WHAT IT CANNOT SHOW on MartyPC is the MCGA BIOS: a VGA's BIOS is not an
MCGA's. `--machine ps2_m30_herc --detect` is the other half, registered as
`box-mcgaext` (tests/box86port.txt): 86Box's IBM PS/2 Model 30, its own BIOS
and MCGA, with an ISA Hercules beside it, booting the SHIPPED kern_big off
the 720KB disks. That BIOS POSTs on the Hercules and its DCC answers BL = 01h
(MDA active), BH = 0Ch (MCGA alternate) - the case vid_detect took for a VGA
until SPEC.md 39.35.1's fix, leaving a desktop drawn into an MCGA the BIOS
had refused mode 12h. Under --detect the row also asserts, ON THE GLASS:

  0. after the boot the MCGA's rendering carries the desktop and the
     Hercules is dark (Single, 39.19.1);
  1b. the pointer crosses the seam: [mouse_x] past 640 and the arrow drawn on
     the Hercules's glass;
  1c. Below: display 1 at (0, 480), both cards lit;
  4. Single again: the Hercules dark, the MCGA lit.

RED (docs/WRITING-TESTS.md 1): build/ with vid_detect's three-line DCC fix
taken out (viddet.inc, `.vga:`) - step 0 fails, the MCGA showing the BIOS's
black text raster; the run is recorded in SPEC.md 39.35.1.
"""
import argparse
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "tools"))
sys.path.insert(0, os.path.join(_ROOT, "tests"))

from os88geom import (VID_CTX_SZ, VID_CTX_VX, VID_CTX_VY,     # noqa: E402
                      VID_CTX_KIND, VID_CTX_CW, VID_CTX_CH)
import os88build, os88marty, os88mouse, os88sym, dispcp       # noqa: E402

S = os88sym.linear
VID_VGA, VID_HERC, VID_CGA, VID_EGA, VID_VESA, VID_MCGA = range(6)
NAMES = {0: "VGA", 1: "HERC", 2: "CGA", 3: "EGA", 4: "VESA", 5: "MCGA"}
A_HERC, A_CGA, A_MCGA = 1 << VID_HERC, 1 << VID_CGA, 1 << VID_MCGA
MBAR_H = 20


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def rd(m, name, n=1):
    b = m.read(S(name), n)
    return b[0] if n == 1 else b


def state(m):
    ctx = rd(m, "vid_ctx", 2 * VID_CTX_SZ)
    d = []
    for i in (0, 1):
        o = i * VID_CTX_SZ
        d.append(dict(kind=ctx[o + VID_CTX_KIND], vx=u16(ctx, o + VID_CTX_VX),
                      vy=u16(ctx, o + VID_CTX_VY), w=u16(ctx, o + VID_CTX_CW),
                      h=u16(ctx, o + VID_CTX_CH)))
    return dict(kind=rd(m, "vid_kind"), ndisp=rd(m, "vid_ndisp"),
                w=u16(rd(m, "vid_w", 2)), h=u16(rd(m, "vid_h", 2)), d=d)


def show(label, st):
    print("  %-34s kind=%s ndisp=%d desk=%dx%d  d0=%s@(%d,%d) %dx%d  "
          "d1=%s@(%d,%d) %dx%d" % (
              label, NAMES.get(st["kind"], "?"), st["ndisp"], st["w"], st["h"],
              NAMES.get(st["d"][0]["kind"], "?"), st["d"][0]["vx"],
              st["d"][0]["vy"], st["d"][0]["w"], st["d"][0]["h"],
              NAMES.get(st["d"][1]["kind"], "?"), st["d"][1]["vx"],
              st["d"][1]["vy"], st["d"][1]["w"], st["d"][1]["h"]))


def lit(m, card):
    w, h, d = m.fbuf(card=card)
    return sum(1 for i in range(0, len(d), 3) if d[i] or d[i + 1] or d[i + 2])


def check(ok, what):
    print("    %s  %s" % ("ok  " if ok else "FAIL", what))
    return 0 if ok else 1


def glass_lit(m, card, box=None):
    """non-black pixels of CARD's rendering, inside BOX (x0, y0, x1, y1)"""
    w, h, d = m.fbuf(card=card)
    x0, y0, x1, y1 = box or (0, 0, w, h)
    n = 0
    for y in range(max(0, y0), min(h, y1)):
        o = y * w * 3
        for x in range(max(0, x0), min(w, x1)):
            i = o + 3 * x
            if d[i] or d[i + 1] or d[i + 2]:
                n += 1
    return n


def glass_diff(m, card, before, box):
    w, h, d = m.fbuf(card=card)
    x0, y0, x1, y1 = box
    return sum(1 for y in range(y0, min(h, y1)) for x in range(x0, min(w, x1))
               if d[(y * w + x) * 3:(y * w + x) * 3 + 3] !=
               before[(y * w + x) * 3:(y * w + x) * 3 + 3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_herc")
    ap.add_argument("--detect", action="store_true",
                    help="the SHIPPED kern_big on the 720KB disks: the kind "
                         "comes out of vid_detect (box-mcgaext, 86Box)")
    A = ap.parse_args()
    if A.detect:
        tree = os88build.plain().apply()
        sysimg, apps = tree.img("os8088-720.img"), tree.img("apps720.img")
    else:
        tree = os88build.tree("VIDEO=mcga").apply()
        sysimg, apps = tree.img("os8088-360.img"), tree.img("apps360.img")
    bad = 0
    with os88marty.launch(sysimg, apps=apps, machine=A.machine,
                          boot=bool(A.detect)) as m:
        cards = {c["idx"]: c for c in m.cards()}
        vga = [i for i, c in cards.items() if c["type"] == "vga"][0]
        mda = [i for i, c in cards.items() if c["type"] == "mda"][0]
        if not A.detect:
            m.run()
        os88marty.settle(m, gate=os88marty.desktop_up)
        mo = os88mouse.Mouse(marty=m)

        st = state(m)
        show("boot (%s)" % ("detected" if A.detect else "forced mode 11h"), st)
        avail = rd(m, "vid_avail")
        print("  vid_avail=%#04x" % avail)
        bad += check(st["kind"] == VID_MCGA and (st["w"], st["h"]) == (640, 480),
                     "boots as VID_MCGA, 640x480 (%s)"
                     % ("vid_detect's DCC" if A.detect else "the knob worked"))
        if A.detect:
            nv, nm = glass_lit(m, vga), glass_lit(m, mda)
            print("    glass lit: MCGA %d, Hercules %d" % (nv, nm))
            bad += check(nv > 50000 and m.fbuf(card=vga)[:2] == (640, 480),
                         "0. the desktop is ON THE MCGA's glass (640x480 "
                         "raster, lit) - the 11h mode set took")
            bad += check(nm < 500, "0. ...and the Hercules is dark (Single)")
        bad += check(avail & A_MCGA and avail & A_HERC,
                     "MCGA and the Hercules both in [vid_avail] (the probe ran)")
        bad += check(st["ndisp"] == 1, "single by default (39.19.1)")

        # 1. MCGA primary, Hercules to the right -----------------------------
        dispcp.open_panel(m, mo, S, os88marty.settle, card=vga)
        dispcp.set_mode(m, mo, S, os88marty.settle, "right", card=vga)
        st = state(m)
        show("1. MCGA + Hercules, Right", st)
        bad += check(st["ndisp"] == 2, "vid_dual_ok accepted: two displays")
        bad += check(st["d"][0]["kind"] == VID_MCGA and st["d"][1]["kind"] == VID_HERC,
                     "display 0 is the MCGA, display 1 the Hercules")
        bad += check((st["d"][1]["vx"], st["d"][1]["vy"]) == (640, MBAR_H),
                     "the Hercules sits at (640, MBAR_H)")
        bad += check(st["w"] == 640 + st["d"][1]["w"],
                     "the desktop is both widths (%d)" % st["w"])
        os88marty.settle(m, card=vga)
        os88marty.settle(m, card=mda)
        nv, nm = lit(m, vga), lit(m, mda)
        print("    lit pixels: VGA(MCGA) %d, Hercules %d" % (nv, nm))
        bad += check(nv > 50000, "the MCGA carries a desktop")
        bad += check(nm > 50000, "the Hercules carries a desktop")
        if A.detect:
            # 1b. the seam: the pointer walks off the MCGA onto the Hercules
            mo.to(600, 200)
            os88marty.settle(m, card=mda)
            hb = m.fbuf(card=mda)[2]
            mo.to(640 + 200, 200)
            os88marty.settle(m, card=mda)
            mx = u16(rd(m, "mouse_x", 2))
            moved = glass_diff(m, mda, hb, (190, 170, 230, 210))
            print("    mouse_x=%d, Hercules pixels changed under it: %d"
                  % (mx, moved))
            bad += check(mx >= 640 and moved > 10,
                         "1b. the pointer crosses the seam: on the Hercules, "
                         "drawn on its glass")
            mo.to(320, 240)
            # 1c. Below
            dispcp.set_mode(m, mo, S, os88marty.settle, "below", card=vga)
            st = state(m)
            show("1c. MCGA + Hercules, Below", st)
            bad += check(st["ndisp"] == 2 and (st["d"][1]["vx"],
                         st["d"][1]["vy"]) == (0, 480),
                         "1c. Below: the Hercules at (0, 480)")
            os88marty.settle(m, card=mda)
            nv, nm = glass_lit(m, vga), glass_lit(m, mda)
            bad += check(nv > 50000 and nm > 50000,
                         "1c. ...both glasses lit (MCGA %d, Hercules %d)"
                         % (nv, nm))
            dispcp.set_mode(m, mo, S, os88marty.settle, "right", card=vga)

        # 2. Hercules primary: the other display is the MCGA, mode 11h --------
        slot = dispcp.adapter_row(avail, VID_HERC)
        dispcp.set_primary(m, mo, S, os88marty.settle, slot, card=vga)
        st = state(m)
        show("2. Hercules primary", st)
        bad += check(st["kind"] == VID_HERC and st["ndisp"] == 2,
                     "the Hercules is primary and the desktop stays extended")
        bad += check(st["d"][1]["kind"] == VID_MCGA,
                     "display 1 is the MCGA in mode 11h, not its CGA row")
        bad += check((st["d"][1]["w"], st["d"][1]["h"]) == (640, 480),
                     "...640x480")
        bad += check(st["d"][1]["vx"] == st["d"][0]["w"],
                     "...placed right of the Hercules")
        os88marty.settle(m, card=vga)
        os88marty.settle(m, card=mda)
        nv, nm = lit(m, vga), lit(m, mda)
        print("    lit pixels: MCGA %d, Hercules %d" % (nv, nm))
        bad += check(nv > 50000 and nm > 50000, "both cards carry a picture")

        # 3. the MCGA as mode 6, with the Hercules: the HERC+CGA pair --------
        slot = dispcp.adapter_row(rd(m, "vid_avail"), VID_CGA)
        dispcp.set_primary(m, mo, S, os88marty.settle, slot, card=mda)
        st = state(m)
        show("3. MCGA in mode 6 + Hercules", st)
        bad += check(st["kind"] == VID_CGA, "the primary is VID_CGA (mode 6)")
        bad += check(st["ndisp"] == 2 and st["d"][1]["kind"] == VID_HERC,
                     "Hercules+CGA pair OFFERED, not refused")
        bad += check((st["d"][0]["w"], st["d"][0]["h"]) == (640, 200),
                     "...640x200, the CGA row")
        if A.detect:
            # 4. Single again, from the MCGA as primary
            slot = dispcp.adapter_row(rd(m, "vid_avail"), VID_MCGA)
            dispcp.set_primary(m, mo, S, os88marty.settle, slot, card=vga)
            dispcp.set_mode(m, mo, S, os88marty.settle, "single", card=vga)
            st = state(m)
            show("4. MCGA, Single again", st)
            os88marty.settle(m, card=vga)
            os88marty.settle(m, card=mda)
            nv, nm = glass_lit(m, vga), glass_lit(m, mda)
            print("    glass lit: MCGA %d, Hercules %d" % (nv, nm))
            bad += check(st["kind"] == VID_MCGA and st["ndisp"] == 1 and
                         (st["w"], st["h"]) == (640, 480),
                         "4. Single: the MCGA alone, 640x480")
            bad += check(nv > 50000 and nm < 500,
                         "4. ...on the MCGA's glass, the Hercules dark")
        dispcp.close_panel(m, mo, S, os88marty.settle, card=vga)
    print("mcgaext: %s" % ("ok" if not bad else "%d FAILURE(S)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
