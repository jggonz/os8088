#!/usr/bin/env python3
"""VID_MCGA (SPEC.md 39.35): the desktop in mode 11h, on MartyPC's VGA.

    python3 tests/mcga.py [--break kind|mono|vram]

Registered as `mcga` (soak).  MCGA had NO row at all (docs/plans/
VIDEO-COMPLETE-PLAN.md D1).  This is the host-visible half: a private
`VIDEO=mcga` kern_big tree (tools/os88build.py - never `build/`) booted on
`os8088_xt_vga`, whose VGA BIOS sets mode 11h as the same single-plane
640x480 framebuffer at A000 an MCGA has (39.35 *Testing*).  What it does NOT
exercise, because a VGA is not an MCGA, is DCC detection (0Ah..0Ch) and the
3D8h blank: those are `box-mcga` on 86Box's PS/2 Model 30 (tests/box86port.txt).

ASSERTED, each off the guest or off the glass and never off a remembered
coordinate:

  1. THE KIND: [vid_kind] = VID_MCGA (5, read from the kernel's own
     equates), [vid_mono] = 1, [vid_planes] = 1, [vid_w] x [vid_h] =
     640 x 480, [vid_avail] holds VID_A_MCGA.
  2. OSAPI_VIDEO'S BODY (`osapi_video`, run as a guest routine): AX = 640,
     BX = 480, DL = 5, DH = 1 - the registers a package reads.
  3. THE GLASS IS THE FRAMEBUFFER: MartyPC's rendered 640x480 equals the
     38,400 bytes at A000:0000 bit for bit (one bit a pixel, stride 80), so
     the 1bpp renderer drew straight into mode 11h's framebuffer and the card
     displays it.  The menu bar (rows 0..MBAR_H-1) carries both colours.
  4. A WINDOW: B/A:'s Disk window is opened, and its frame (the outline of
     [x, y, w, h] out of wm_wins) is ink all the way round, with both colours
     inside.
  5. A MENU, AND NO GHOST: the first menu title is pressed (`menu_dropd`,
     the pull-down's rectangle from `menu_x1/y1`), the screen differs from
     the closed desktop INSIDE that rectangle, the pointer goes back to where
     it was and the button is released over no item - after which the
     framebuffer is byte-identical to the one taken before the press.

--break (docs/WRITING-TESTS.md 1), each of which must turn the row red:
  kind   boots the SHIPPED VGA kernel (no VIDEO=mcga): [vid_kind] is 0
  mono   pokes [vid_mono] = 0 after the boot: the depth check fails
  vram   flips a byte of the framebuffer before the glass compare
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
import os88ui                                              # noqa: E402

MACHINE = "os8088_xt_vga"
FBSEG = 0xA0000
FBLEN = 80 * 480
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# pictures for the eye; $MCGA_SHOTS puts them somewhere kept
SHOTS = os.environ.get("MCGA_SHOTS") or os.path.join(_ROOT, "build", "mcga-shots")

ap = argparse.ArgumentParser()
ap.add_argument("--break", dest="brk",
                choices=("kind", "mono", "vram", "blank"))
ap.add_argument("--machine", default=MACHINE)
ap.add_argument("--detect", action="store_true",
                help="the SHIPPED kern_big, NOT a VIDEO=mcga tree: [vid_kind] "
                     "must come out of vid_detect's DCC query (box-mcga, "
                     "86Box's PS/2 Model 30, whose BIOS is the MCGA's own)")
A = ap.parse_args()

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


def u8(m, name):
    return m.read(m.sym(name), 1)[0]


def u16(m, name):
    return struct.unpack("<H", m.read(m.sym(name), 2))[0]


def vram(m):
    return m.read(FBSEG, FBLEN)


def bit(buf, x, y):
    return (buf[y * 80 + (x >> 3)] >> (7 - (x & 7))) & 1


def lit_of_glass(m):
    """The rendered frame as a bytearray of 0/1 per pixel (non-black = 1)."""
    w, h, rgb = m.fbuf()
    assert (w, h) >= (640, 480), (w, h)
    return w, h, rgb


def glass_equals_vram(m, v):
    """Every pixel of the card's rendering against the framebuffer's bit."""
    w, h, rgb = lit_of_glass(m)
    bad = 0
    pol = {0: 0, 1: 0}                      # glass-lit when the bit is...
    first = None
    for y in range(480):
        base = y * w * 3
        for x in range(640):
            i = base + x * 3
            lit = 1 if (rgb[i] | rgb[i + 1] | rgb[i + 2]) else 0
            b = bit(v, x, y)
            pol[b] += lit
            if lit != b:
                bad += 1
                first = first or (x, y)
    return bad, first, pol


def call_osapi_video(m):
    return call_near(m, "osapi_video")


def call_near(m, name, **in_regs):
    """Run kernel routine NAME (a near routine ending in `ret`) as a guest call
    and answer the registers it returned with."""
    m.pause()
    saved = m.regs()
    regs = ("ax", "bx", "cx", "dx", "si", "di", "bp", "sp", "ss", "ds", "es",
            "flags")
    m.cmd(cmd="park", cs=geom.KERNEL_SEG, ip=m.sym(name) - (geom.KERNEL_SEG << 4))
    for r in regs:
        m.setreg(r, in_regs.get(r, saved[r] & ~0x200 if r == "flags" else saved[r]))
    m.setreg("ds", geom.KERNEL_SEG)
    sp = (saved["sp"] - 2) & 0xFFFF
    m.setreg("sp", sp)
    m.write((saved["ss"] << 4) + sp, struct.pack("<H", saved["ip"]))
    m.bp_exec((saved["cs"] << 4) + saved["ip"])
    m.run()
    assert m.wait_stop(30) == "breakpoint", name + " never returned"
    out = m.regs()
    for r in regs:                      # the stop IS the return address, so
        m.setreg(r, saved[r])           # CS:IP is already where we left it
    m.bp_exec()                         # ...and the set is cleared, or the
    m.run()                             # next stop reads as a hang
    return out


def avail_slot(avail, kind):
    """The Display page's row for VID_* KIND: the position among the set bits
    of [vid_avail], in kind order (cp_vid_slot) - dispcp.adapter_kind's
    inverse, over the six kinds now that VID_MCGA is bit 5."""
    n = 0
    for k in range(6):
        if avail & (1 << k):
            if k == kind:
                return n
            n += 1
    raise AssertionError("kind %d is not in [vid_avail] = %#x" % (kind, avail))


def blank(ui, eq, VID_MCGA):
    """7. THE 3D8h BLANK on a real MCGA (SPEC.md 39.35, 64): with no saver mode
    ticked the idle period lands on the BLANKER, vid_blank_kind, which for
    VID_MCGA clears 3D8h's video-enable bit out of [vid_cgamode]; the tube goes
    dark and [blk_on] says so. A mouse packet wakes it (vid_unblank_kind forces
    the bit back) and the desktop is on the glass again. A VGA does not decode
    3D8h, so this half is 86Box's Model 30 alone."""
    m = ui.m
    print("7. the idle blank (3D8h bit 3)", flush=True)
    lit0 = glass_ink(m)
    check(lit0 > 2000, "the glass has the desktop before the blank", ink=lit0)
    check(u8(m, "blk_on") == 0, "[blk_on] = 0 before")
    m.write(m.sym("ss_modes"), b"\x00")          # no mode: the blanker, not SAVER.DRV
    # ...a short idle period (40 ticks, ~2.2 s); the break leaves the saver OFF
    m.write(m.sym("ss_idle"), struct.pack("<H", 0 if A.brk == "blank" else 40))
    try:
        M.until(m, lambda mm: u8(mm, "blk_on") == 1, "the idle blank",
                poll=0.05, guest=20.0)
    except M.MartyError:
        pass
    check(u8(m, "blk_on") == 1, "the idle period ran out: [blk_on] = 1")
    M.guest_sleep(m, 0.5)
    dark = glass_ink(m)
    check(dark == 0, "...and the glass is BLACK (3D8h bit 3 clear on the MCGA)",
          lit=dark)
    shot(m, os.path.join(SHOTS, "mcga-blanked.png"))
    m.mouse(dx=6, dy=0)
    try:
        M.until(m, lambda mm: u8(mm, "blk_on") == 0, "the wake", poll=0.05,
                guest=10.0)
    except M.MartyError:
        pass
    check(u8(m, "blk_on") == 0, "a mouse packet wakes it: [blk_on] = 0")
    M.guest_sleep(m, 0.5)
    lit1 = glass_ink(m)
    check(lit1 > 2000, "...and the desktop is back on the glass (3D8h bit 3 set "
          "again)", lit=lit1)
    shot(m, os.path.join(SHOTS, "mcga-unblanked.png"))
    m.write(m.sym("ss_idle"), b"\x00\x00")       # and the saver off again


def glass_ink(m):
    w, h, rgb = m.fbuf()
    return sum(1 for i in range(0, w * h * 3, 3)
               if rgb[i] | rgb[i + 1] | rgb[i + 2])


def mode6_and_back(ui, eq, VID_MCGA):
    """6. The Display page's Set Primary: MCGA -> CGA (mode 6, 640x200) and
    back (SPEC.md 39.35: an MCGA is MCGA + CGA, and mode 6 is a mode its BIOS
    sets).  The desktop must be redrawn each way, glass == framebuffer."""
    import dispcp
    m, mo = ui.m, ui.mo
    S = os88sym.linear
    VID_CGA = eq["VID_CGA"]

    def settle(mm, **k):
        return M.ui_done(mm)
    print("6. Display page: MCGA -> mode 6 -> MCGA", flush=True)
    dispcp.open_panel(m, mo, S, settle, page=dispcp.CP_IVID)
    avail = u8(m, "vid_avail")
    slot = avail_slot(avail, VID_CGA)
    check(avail == (eq["VID_A_MCGA"] | eq["VID_A_CGA"]),
          "the machine is MCGA + CGA (39.35: mode 6 is the other adapter)",
          vid_avail=avail)
    for _ in range(3):
        dispcp.set_primary(m, mo, S, settle, slot)
        if u8(m, "vid_kind") == VID_CGA:
            break
    check(u8(m, "vid_kind") == VID_CGA, "Set Primary on the CGA row: [vid_kind] = 2",
          got=u8(m, "vid_kind"))
    ui.still()
    check((u16(m, "vid_w"), u16(m, "vid_h")) == (640, 200),
          "...mode 6 is 640 x 200", got=(u16(m, "vid_w"), u16(m, "vid_h")))
    check(u8(m, "vid_mono") == 1, "...and 1bpp")
    shot(m, os.path.join(SHOTS, "mcga-mode6.png"))
    slot = avail_slot(u8(m, "vid_avail"), VID_MCGA)
    for _ in range(3):
        dispcp.set_primary(m, mo, S, settle, slot)
        if u8(m, "vid_kind") == VID_MCGA:
            break
    check(u8(m, "vid_kind") == VID_MCGA, "Set Primary on the MCGA row: back to "
          "[vid_kind] = 5", got=u8(m, "vid_kind"))
    ui.still()
    check((u16(m, "vid_w"), u16(m, "vid_h")) == (640, 480),
          "...640 x 480 again", got=(u16(m, "vid_w"), u16(m, "vid_h")))
    check(u8(m, "vid_planes") == 1, "...[vid_planes] = 1")
    marty = M.emulator() == "marty"
    if marty:
        lines = M.vga_lines(m)
        check(lines == (480, 480), "...and the card is PROGRAMMED for 480 "
              "lines: Misc Output's sync polarity and the CRTC's Vertical "
              "Display End", got=lines)

    # the card re-times at the mode set and its rendered frame follows by a
    # frame or two: wait for the raster to be 640x480 again, then compare
    def raster(guest):
        try:
            M.until(m, lambda mm: mm.fbuf()[:2] == (640, 480),
                    "the card's raster to be 640x480 again", poll=0.05,
                    guest=guest)
        except M.MartyError:
            pass
    raster(1.0)
    if marty and m.fbuf()[:2] != (640, 480):
        # MartyPC's aperture RATCHET, not the kernel (os88marty.vga_relatch:
        # the VGA BIOS writes the Sequencer before Misc Output, and a vsync
        # between them leaves the emulator's aperture clamped to mode 6's
        # 400 lines with every register saying 480)
        r = M.vga_relatch(m)
        if r:
            print("  NOTE MartyPC's VGA aperture ratchet: programmed for %d "
                  "lines, raster stuck at %d - re-latched (an emulator "
                  "defect; a real card follows the sync)" % r, flush=True)
            raster(1.0)
    check(m.fbuf()[:2] == (640, 480), "the card's raster is 640x480 again",
          got=m.fbuf()[:2])
    v = vram(m)
    bad, first, pol = glass_equals_vram(m, v)
    check(bad == 0, "the desktop is redrawn: the glass equals the framebuffer "
          "again", differing=bad, first=first)
    check(sum(bin(b).count("1") for b in v) > 2000,
          "...and it is not blank")
    dispcp.close_panel(m, mo, S, settle)
    shot(m, os.path.join(SHOTS, "mcga-back.png"))


def main():
    flop = "os8088-720.img" if A.detect else "os8088-360.img"
    if A.brk == "kind" or A.detect:
        tree = os88build.plain().apply()
        sysimg = tree.img(flop)
        print("== the SHIPPED kern_big (%s) on %s: [vid_kind] must come from "
              "detection" % (flop, A.machine) if A.detect else
              "== --break kind: the SHIPPED VGA kernel", flush=True)
    else:
        tree = os88build.tree("VIDEO=mcga").apply()
        sysimg = tree.img(flop)
        print("== VIDEO=mcga private tree %s on %s" % (tree.dir, A.machine),
              flush=True)
    eq = os88sym.equates()
    VID_MCGA = eq["VID_MCGA"]
    MBAR_H = geom.MBAR_H
    os.makedirs(SHOTS, exist_ok=True)

    with os88ui.boot(sysimg, machine=A.machine,
                     quick=not A.detect) as ui:   # a BIOS prompt wants launch's own boot
        m = ui.m
        ui.still()
        if A.brk == "mono":
            m.write(m.sym("vid_mono"), b"\x00")

        # ---- 1. the kind
        print("1. the kind", flush=True)
        check(u8(m, "vid_kind") == VID_MCGA, "[vid_kind] = VID_MCGA (%d)" % VID_MCGA,
              got=u8(m, "vid_kind"))
        check(u8(m, "vid_mono") == 1, "[vid_mono] = 1", got=u8(m, "vid_mono"))
        check(u8(m, "vid_planes") == 1, "[vid_planes] = 1",
              got=u8(m, "vid_planes"))
        check((u16(m, "vid_w"), u16(m, "vid_h")) == (640, 480),
              "[vid_w] x [vid_h] = 640 x 480", got=(u16(m, "vid_w"), u16(m, "vid_h")))
        check(bool(u8(m, "vid_avail") & eq["VID_A_MCGA"]),
              "[vid_avail] holds VID_A_MCGA", got=u8(m, "vid_avail"))

        # ---- 2. OSAPI_VIDEO's body
        print("2. OSAPI_VIDEO", flush=True)
        if M.emulator() == "86box":
            # the 86Box backend cannot run a guest routine to its return; the
            # body is `mov` of four kernel cells, so read the cells it reads
            r = {"ax": u16(m, "vid_pw"), "bx": u16(m, "vid_ph"),
                 "dx": u8(m, "vid_kind") | u8(m, "vid_planes") << 8}
            print("   (86Box: osapi_video's four cells read, not run)")
        else:
            r = call_osapi_video(m)
        check((r["ax"], r["bx"]) == (640, 480), "OSAPI_VIDEO: AX x BX = 640 x 480",
              got=(r["ax"], r["bx"]))
        check((r["dx"] & 255, r["dx"] >> 8) == (VID_MCGA, 1),
              "OSAPI_VIDEO: DL = 5 (VID_MCGA), DH = 1 (bits per pixel)",
              got=(r["dx"] & 255, r["dx"] >> 8))
        ui.still()

        # ---- 3. the glass is the framebuffer
        print("3. glass == framebuffer", flush=True)
        v = vram(m)
        if A.brk == "vram":
            v = bytearray(v)
            v[40 * 80 + 10] ^= 0xFF
        bad, first, pol = glass_equals_vram(m, v)
        check(bad == 0, "the card's 640x480 rendering equals A000:0000 bit for "
              "bit (one bit a pixel, stride 80)", differing=bad, first=first,
              lit_when_bit=pol)
        bar = v[:MBAR_H * 80]
        check(any(b for b in bar) and any(b != 0xFF for b in bar),
              "the menu bar (rows 0..%d) carries both colours" % (MBAR_H - 1))
        check(sum(bin(b).count("1") for b in v) > 2000,
              "the desktop is not blank (ink in the framebuffer)")
        shot(m, os.path.join(SHOTS, "mcga-desktop.png"))

        # ---- 4. a window
        print("4. a Disk window", flush=True)
        w = ui.open_drive("A")
        ui.still()
        x, y, ww, hh = ui._rect(w.i)
        v = vram(m)
        # mode 11h: a SET bit is white, so the frame's black ink is bit 0
        top = [bit(v, xx, y) for xx in range(x, x + ww)]
        left = [bit(v, x, yy) for yy in range(y, y + hh)]
        check(sum(top) <= 2,
              "the window's top edge is black ink all along %d px" % ww,
              rect=(x, y, ww, hh), white=sum(top))
        check(sum(left) <= 2, "...and its left edge, %d rows" % hh,
              white=sum(left))
        inner = [bit(v, xx, yy) for yy in range(y + 24, y + hh - 2)
                 for xx in range(x + 2, x + ww - 2)]
        check(0 < sum(inner) < len(inner),
              "the content area has both colours (icons and ground)",
              ink=sum(inner), of=len(inner))
        shot(m, os.path.join(SHOTS, "mcga-disk.png"))

        # ---- 5. a menu, and no ghost
        print("5. a menu dropped and closed", flush=True)
        park = (320, 440)               # bare desktop: no item, no window
        ui.mo.to(*park)
        ui.still()
        before = vram(m)
        cells = ui.menus()
        title, x0, x1, items = cells[1] if len(cells) > 1 else cells[0]
        bx, by = (x0 + x1) // 2, MBAR_H // 2
        ui.mo.to(bx, by)
        ui.mo._edge(True)
        try:
            M.until(m, lambda mm: u16(mm, "menu_y1") and u8(mm, "menu_dropd"),
                    "the %s menu to drop" % title, poll=0.05, guest=10.0)
            mx0, my0 = u16(m, "menu_x1"), u16(m, "menu_y1")
            # menu_track polls the button, so the UI is never idle while the
            # menu is down: wait on the framebuffer itself to stop changing
            M.quiesce(m, lambda: vram(m), guest=0.2,
                      what="the pull-down to finish drawing")
            down = vram(m)
            changed = [i for i in range(FBLEN) if before[i] != down[i]]
            # the pointer moved from the park to the bar, so the two ends of
            # the picture differ by it: the pull-down is the part under the bar
            ph = geom.MENU_ITEM_H * max(len(items), 1) + 4
            under = [i for i in changed if my0 <= i // 80 < my0 + ph]
            rows = sorted({i // 80 for i in under})
            check(len(under) > 100,
                  "...and the pull-down's own rows (from menu_y1 = %d, %d "
                  "items) carry it" % (my0, len(items)), differing=len(under))
            shot(m, os.path.join(SHOTS, "mcga-menu.png"))
            ui.mo.to(*park, l=True)     # off every item
        finally:
            ui.mo._edge(False)
        M.until(m, lambda mm: not u8(mm, "menu_dropd"), "the menu to close",
                poll=0.05, guest=10.0)
        ui.still()
        after = vram(m)
        ghost = [i for i in range(FBLEN) if before[i] != after[i]]
        check(not ghost, "no ghost: the framebuffer after the menu closed is "
              "byte-identical to the one before it opened",
              differing=len(ghost),
              rows=(ghost[0] // 80, ghost[-1] // 80) if ghost else None)
        bad, first, pol = glass_equals_vram(m, after)
        check(bad == 0, "...and the glass still equals the framebuffer",
              differing=bad)
        shot(m, os.path.join(SHOTS, "mcga-after-menu.png"))

        mode6_and_back(ui, eq, VID_MCGA)
        if A.detect:
            blank(ui, eq, VID_MCGA)

    if fails:
        print("mcga: %d FAILED: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("mcga: VIDEO=mcga boots mode 11h, 640x480 at 1bpp (kind 5, mono, one "
          "plane), OSAPI_VIDEO says DL 5 / DH 1, the glass is the framebuffer, a "
          "window and a menu draw, and the menu leaves no ghost%s"
          % (" - WITH THE RED ARM APPLIED, WHICH SHOULD HAVE FAILED IT"
             if A.brk else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
