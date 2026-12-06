#!/usr/bin/env python3
"""kern_big, REAL MODE: A SPLIT-WINDOW VBE CARD IS SERVED, AND ITS READS COME
BACK RIGHT (SPEC.md 120.2.2, 120.11.1; plan T3's leftover).

    python3 tests/vesasplit.py [--red pair] [--card w32|mach64] [--keep]

Tseng ET4000/W32 and ATI Mach64GX (86Box `et4000w32`, `mach64gx_isa`) carry a
VBE 1.2 BIOS that reports window A write-only (05h) and window B read-only
(03h), BOTH at A000h. Round 1's filter refused them; VESA.DRV now offers the
modes (vx_offer) and sets BOTH windows to the same page on every switch
(vx_setwin: `4F05h` with BL = 0, then BL = 1), so the one aperture reads and
writes the same bank.

The row boots the shipped kernel and driver (build/vesa8.img) on each card,
asserts the driver took the split path (vid_kind = VID_VESA, vx_split = 1,
modes offered) and drives the bodies that READ the framebuffer. Nothing is
compared with another card (a card's BIOS carries its own 8x8 font, so two
cards differ in glyph pixels with no bank involved); every comparison is the
SAME boot against itself, which a stale read window cannot satisfy:

  ARROW   the pointer swept down a column across every 64KB window edge and
          parked where it started: the cursor's save-under READS the rows
          under it at each step and writes them back on the next one, so a
          read from the wrong bank leaves a trail. The parked picture must
          equal the first
  MENU    the File menu dropped (its save-under read) and closed: equal again
  SCROLL  a folder of 23 files scrolled down 22 rows and back up (gfx_scroll
          reads each row through the window): the list must come back

THE FAILING CASE (docs/WRITING-TESTS.md 1): `--red pair` patches the shipped
driver so vx_setwin never makes its second `4F05h` (the `je .done` after
`cmp byte [vx_split], 0` becomes a `jmp`). The read window stays on the page
it had, and the arrow trail / the menu / the scroll come back wrong. The patch
must match exactly one place or the row refuses.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import os88box          # noqa: E402
from os88fixture import need  # noqa: E402

VM = "386-mega-cdrom"
CARDS = {"w32": "et4000w32", "mach64": "mach64gx_isa"}
ENV = dict(os.environ, MTOOLS_SKIP_CHECK="1")
VID_VESA = 4


def fail(msg):
    print("vesasplit: FAIL: " + msg)
    sys.exit(1)


def driver(tmp, red):
    """The shipped driver, assembled here for its symbols (and, for --red, the
    patched copy, packed as make packs it)."""
    mp = os.path.join(tmp, "vesa.map")
    binp = os.path.join(tmp, "vesa.bin")
    subprocess.check_call(["nasm", "-f", "bin", "-w+error", "--before",
                           "[map all %s]" % mp, "-I", "drivers/", "-I",
                           "apps/", "-I", "kernel/", "-o", binp,
                           "drivers/vesa/vesa.asm"])
    syms = {}
    for ln in open(mp):
        p = ln.split()
        if len(p) == 3 and re.fullmatch(r"[0-9A-Fa-f]+", p[0]):
            syms[p[2]] = int(p[0], 16)
    drv = None
    if red:
        img = bytearray(open(binp, "rb").read())
        pat = b"\x80\x3E" + syms["vx_split"].to_bytes(2, "little") + b"\x00\x74"
        lo = syms["vx_setwin"]
        i = img.find(pat, lo, lo + 200)
        if i < 0 or img.count(pat, lo, lo + 200) != 1:
            fail("the red patch matches no single place in vx_setwin")
        img[i + 5] = 0xEB                       # je .done -> jmp .done
        open(binp, "wb").write(bytes(img))
        drv = os.path.join(tmp, "vesa.drv")
        subprocess.check_call(["python3", "tools/os88drv.py",
                               "--compress-if=lz4", binp, "-o", drv],
                              stdout=subprocess.DEVNULL)
    return drv, syms


def diff(pa, pb):
    from PIL import Image, ImageChops
    a = Image.open(pa).convert("RGB")
    b = Image.open(pb).convert("RGB")
    if a.size != b.size:
        return -1
    d = ImageChops.difference(a, b).crop((0, 20, a.size[0], a.size[1]))
    return d.convert("L").point(lambda v: 255 if v else 0).histogram()[255]


def one_card(tag, gfx, img, syms, tmp):
    bx = os88box.launch(VM, name="vesasplit-" + tag, a=img,
                        b="build/apps.img", sets=["Video.gfxcard=" + gfx],
                        hold=True, fresh=True, turbo=True,
                        kmap=os.path.join(ROOT, "build/kernel.map"))
    shots = {}

    def shot(n):
        shots[n] = os.path.join(tmp, "%s-%s.png" % (tag, n))
        bx.shot(shots[n])
        return shots[n]
    try:
        t = 0
        while True:                             # the desktop is up on VESA
            bx.cmd("step 5000")
            t += 5000
            tx = bx.screen_text() or ""
            if "F1" in tx and "Press" in tx:
                bx.tap("f1")
            if t >= 40000 and bx.memr(bx.sym("vid_kind"), 1)[0] == VID_VESA:
                break
            if t > 200000:
                fail("%s: never reached a VESA desktop (vid_kind %d)" %
                     (tag, bx.memr(bx.sym("vid_kind"), 1)[0]))
        bx.cmd("step 20000")
        ep = bx.memr(bx.sym("vx_ep"), 4)
        base = (ep[2] | ep[3] << 8) * 16        # the image: org 0 at seg:0
        st = {k: bx.memr(base + syms[k], 1)[0]
              for k in ("vx_split", "vx_nmodes", "vx_wsh")}
        from PIL import Image
        first = shot("a")
        w, h = Image.open(first).size
        print("vesasplit: %s: %dx%d, vx_split=%d, %d modes offered" %
              (tag, w, h, st["vx_split"], st["vx_nmodes"]))
        fails = []
        if st["vx_split"] != 1:
            fails.append("%s: vx_split is %d, not 1: the card was not taken "
                         "as a split-window pair" % (tag, st["vx_split"]))
        px, py = w // 2 + 130, 300              # the parking place
        bx.to(px, py)
        bx.cmd("step 1500")
        shot("a")                               # (re-taken, arrow parked)
        # ARROW: down a column across every window edge, back to the start
        for y in range(40, h - 24, 6):
            bx.to(px - 90, y)
            bx.cmd("step 30")
        for x in range(px - 90, px + 120, 15):
            bx.to(x, h - 30)
            bx.cmd("step 30")
        bx.to(px, py)
        bx.cmd("step 2500")
        shot("b")
        # MENU: File dropped and closed over the same ground
        bx.to(135, 9)
        bx.cmd("step 300")
        bx.mouse(0, 0, 1)
        bx.cmd("step 600")
        bx.to(px, py, buttons=1)
        bx.cmd("step 400")
        bx.mouse(0, 0, 0)
        bx.cmd("step 2500")
        shot("c")
        # SCROLL: B: opened, APPS opened, 22 rows down and 22 up
        bx.to(w - 48, 106)
        bx.cmd("step 300")
        bx.click(2, gap_ms=150)
        bx.cmd("step 8000")
        bx.to(150, 127)
        bx.cmd("step 300")
        bx.click(2, gap_ms=150)
        bx.cmd("step 8000")
        bx.to(px + 150, py + 100)
        bx.cmd("step 3000")
        shot("d")
        for key in ("down",) * 22:
            bx.tap(key)
            bx.cmd("step 150")
        bx.cmd("step 3000")
        shot("scrolled")
        for key in ("up",) * 22:
            bx.tap(key)
            bx.cmd("step 150")
        bx.cmd("step 3000")
        shot("e")
        for name, (p, q) in {"arrow sweep": ("a", "b"),
                             "menu drop and close": ("a", "c"),
                             "scroll down and back": ("d", "e")}.items():
            n = diff(shots[p], shots[q])
            print("vesasplit: %s: %s: %d differing pixels below the bar" %
                  (tag, name, n))
            if n != 0:
                fails.append("%s: after the %s the picture differs from "
                             "before in %d pixels" % (tag, name, n))
        n = diff(shots["d"], shots["scrolled"])
        if n < 500:
            fails.append("%s: the list did not scroll (%d pixels changed)" %
                         (tag, n))
        return fails, shots
    finally:
        bx.cmd("quit")


def main():
    args = sys.argv[1:]
    red = args[args.index("--red") + 1] if "--red" in args else None
    only = args[args.index("--card") + 1] if "--card" in args else None
    keep = "--keep" in args
    if red not in (None, "pair"):
        fail("--red takes: pair")
    for p in ("build/vesa8.img", "build/apps.img", "build/kernel.map"):
        need(p)
    tmp = tempfile.mkdtemp(prefix="vesasplit-")
    try:
        drv, syms = driver(tmp, red)
        img = os.path.join(tmp, "a.img")
        shutil.copyfile("build/vesa8.img", img)
        if drv:
            subprocess.check_call(["mcopy", "-o", "-i", img, drv,
                                   "::VESA.DRV"], env=ENV)
        fails = []
        for tag, gfx in CARDS.items():
            if only and only != tag:
                continue
            f, _ = one_card(tag, gfx, img, syms, tmp)
            fails += f
        if fails:
            for f in fails:
                print("vesasplit: FAIL: " + f)
            return 1
        print("vesasplit: ok - both split-window cards were served and every "
              "read came back from the page it was written to")
        return 0
    finally:
        if not keep:
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    sys.exit(main())
