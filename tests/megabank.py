#!/usr/bin/env python3
"""kern_mega: A CIRRUS'S BANK SWITCH IS ITS OWN REGISTER, AND THE PICTURE IS THE
BIOS'S (SPEC.md 120.20, plan M6 / refusal R17).

    python3 tests/megabank.py [--chip cirrus|trident|tvga9000|tgui|s3|w32|mach64] [--mode 16|8]
                              [--red formula|both] [--keep]

On kern_mega a card that is not Bochs/QEMU's `dispi` banks by a REFLECTED
`4F05h` (187 us on a 386, 468 us on a 286: docs/reports/VESA-MEGA-BANK-2026-
12-05.md). VESA.DRV's kern_mega arm (-DPKG_MEGA) identifies a Cirrus GD542x at
attach, proves at `VXV_PM`'s arming that GR09 is what the BIOS's own `4F05h`
writes, and from then on writes the register itself. This row boots 86Box's
386DX-25 (vm/386-mega-cdrom) with an ISA CL-GD5428 (a VBE 1.2 BIOS, no LFB) and
the VESA desktop twice, at the same moments of guest time:

  ARM     the tree's build/megak/vesa.drv. Read out of the driver's own data
          (above 1MB, through the LDT selector vx_ep names): vx_chip = 1 and
          vx_dispi = 2 - the DIRECT path is the one in use
  BIOS    the same driver built -DVXNOBANK (what make VXNOBANK=1 builds): chip
          0, dispi 0 - the reflected 4F05h

then drives each the same way - the B: icon double-clicked, its Disk window
dragged from the top of the screen to the bottom, across a dozen 64KB windows
- and asserts the two screenshots are PIXEL-IDENTICAL below the menu bar's
clock (the BIOS's picture is the reference: a register that is not the BIOS's
is a wrong picture, never a slow one) and that the window really arrived.

ONE ROW PER FAMILY (SPEC.md 120.20's table): `--chip` names the card 86Box is
given and what the arm must make of it - CHIPS below. The picture compared is
the card's own largest mode (Auto): `--mode 8` is the Cirrus's 800x600x8 only.

THE FAILING CASES (docs/WRITING-TESTS.md 1), both patched into the ARM's
bytes at the sites below - each patch must match EXACTLY ONE place or the row
refuses, so a stale patch cannot make it look healthy:

  --red formula   `sub ah, [vx_wsh]` -> `add ah, [vx_wsh]` in vx_bkchk: the
                  shift is wrong, the self-check compares the BIOS's byte with
                  it, finds them different and FALLS BACK: the row goes red on
                  "the arm is not direct" (vx_dispi 0)
  --red both      the same, and the self-check's `cmp al, bl / jne` made nops:
                  the wrong register is trusted, windows land in the wrong
                  64KB, and the row goes red on the pictures
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ["OS88_MEGA"] = "1"
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import dispcp           # noqa: E402
import os88box          # noqa: E402
import os88qmpmega      # noqa: E402
from os88fixture import need  # noqa: E402

VM = os.environ.get("OS88_BANK_VM", "386-mega-cdrom")
# the families (SPEC.md 120.20): the 86Box device and its --set options, the
# chip id vx_ident must leave in vx_chip, and the red patch that spoils the
# FORMULA - (what to find, what to put, the symbol the find is anchored on)
CHIPS = {
    "cirrus": ("cl_gd5428_isa", [], 1, None),
    # Trident TVGA 8900CL/D: GR0F bit 2 set, the BIOS writes the page port 3D8h
    "trident": ("tvga8900", ["Trident TVGA 8900.bios=tvga8900d"], 2,
                (b"\x88\xD0\x8B\x16", b"\xB0\x00\x8B\x16", "vx_crtp")),
    # Trident TVGA 9000B: GR0F bit 2 clear, SR0E in the new mode, bit 1 flipped
    "tvga9000": ("tvga9000b", [], 2,
                 (b"\x08\xD8\x34\x02\xEE", b"\x08\xD8\x34\x00\xEE",
                  None)),
    # Trident TGUI 9440AGi (a VLB card: 86Box does not enforce the bus)
    "tgui": ("tgui9440_vlb", [], 2,
             (b"\x88\xD0\x8B\x16", b"\xB0\x00\x8B\x16", "vx_crtp")),
    # S3 86C928 ISA, 4MB: a 1024x768x16 screen reaches bank 24, so CRTC 51h's
    # bits 3..2 are exercised too
    "s3": ("s3_86c928_isa", [], 3,
           (b"\xD0\xEC\xD0\xEC\x80\xE4\x0C", b"\x90\x90\x90\x90\x80\xE4\x0C",
            None)),
    # the SPLIT-WINDOW cards (SPEC.md 120.11.1: window A write-only, B read-only,
    # both at A000h - the driver sets both banks, and the direct register
    # writes both halves). Tseng ET4000/W32: 3CDh = write nibble | read nibble
    # << 4 (3CBh adds bit 4 of each). The red patch writes the same nibble to
    # one half only (`mov ah,11h / mul ah` -> `mov ah,01h`): the read bank
    # never follows, the BIOS pair's register differs from the formula
    "w32": ("et4000w32", [], 4,
            (b"\xB4\x11\xF6\xE4\xBA\xCD\x03", b"\xB4\x01\xF6\xE4\xBA\xCD\x03",
             None)),
    # ATI Mach64GX: MEM_VGA_WP_SEL/RP_SEL (I/O 56ECh/56EEh and 5AECh/5AEEh),
    # a 64KB window W = the 32KB pages 2W and 2W+1 for the write halves and the
    # read halves. The red patch leaves the read pair's second half at 2W
    "mach64": ("mach64gx_isa", [], 5,
               (b"\xBA\xEC\x5A\xEE\xB2\xEE\xFE\xC0\xEE\xC3",
                b"\xBA\xEC\x5A\xEE\xB2\xEE\x90\x90\xEE\xC3", None)),
}
GFX = "cl_gd5428_isa"
SETS = []
EXPECT = 1
CHIP = "cirrus"
ENV = dict(os.environ, MTOOLS_SKIP_CHECK="1")


def fail(msg):
    print("megabank: FAIL: " + msg)
    sys.exit(1)


def build_driver(tmp, nobank, red):
    """The mega arm of VESA.DRV, assembled here (so the knob and the patches
    cost no change to build/), packed as make does; and its symbol offsets."""
    mp = os.path.join(tmp, "vesa.map")
    binp = os.path.join(tmp, "vesa.bin")
    cmd = ["nasm", "-f", "bin", "-w+error", "-DPKG_MEGA",
           "--before", "[map all %s]" % mp, "-I", "drivers/", "-I", "apps/",
           "-I", "kernel/", "-o", binp, "drivers/vesa/vesa.asm"]
    if nobank:
        cmd[5:5] = ["-DVXNOBANK"]
    subprocess.check_call(cmd)
    syms = {}
    for ln in open(mp):
        p = ln.split()
        if len(p) == 3 and re.fullmatch(r"[0-9A-Fa-f]+", p[0]):
            syms[p[2]] = int(p[0], 16)
    img = bytearray(open(binp, "rb").read())

    def patch(old, new, what):
        n = img.count(old)
        if n != 1:
            fail("the red patch for %s matches %d places, not 1 (the driver "
                 "moved under it)" % (what, n))
        i = img.find(old)
        img[i:i + len(old)] = new
    if red:
        if CHIP == "cirrus":
            w = syms["vx_wsh"].to_bytes(2, "little")
            patch(b"\x2A\x26" + w, b"\x02\x26" + w, "sub ah,[vx_wsh]")
        else:
            find, put, anchor = CHIPS[CHIP][3]
            if anchor:
                at = syms[anchor].to_bytes(2, "little")
                find, put = find + at, put + at
            patch(find, put, "the %s formula" % CHIP)
        if red == "both":
            # the proof's three compares (`cmp ax,dx / jne`, `cmp ax,bx /
            # jne` and `cmp ax,dx / je`) in vx_bkone, made nops: the wrong register is trusted
            lo = syms["vx_bkone"]
            seg = bytes(img[lo:lo + 120])
            for pat in (b"\x39\xD0\x75", b"\x39\xD8\x75", b"\x39\xD0\x74"):
                if seg.count(pat) != 1:
                    fail("the red patch for %r matches %d places in vx_bkone"
                         % (pat, seg.count(pat)))
                i = lo + seg.index(pat)
                img[i:i + 4] = b"\x90\x90\x90\x90"
    if red == "arming":
        # the fix reverted: the self-check back at VXV_PM's arming
        dm = syms["vx_moded"].to_bytes(2, "little")
        old = b"\x80\x3E" + dm + b"\x00\x74\x03\xE8"
        i = img.find(old)
        if i < 0 or img.count(old) != 1:
            fail("the arming patch matches %d places" % img.count(old))
        img[i:i + 5] = b"\x90" * 5       # the flag test gone: it checks
        img[i + 5:i + 7] = b"\x90\x90"  # ...unconditionally
    open(binp, "wb").write(bytes(img))
    drv = os.path.join(tmp, "vesa.drv")
    subprocess.check_call(["python3", "tools/os88drv.py",
                           "--compress-if=lz4", binp, "-o", drv],
                          stdout=subprocess.DEVNULL)
    return drv, syms


def twin(img, drv, out):
    tw = os88qmpmega.mega_twin(os.path.abspath(img))
    shutil.copyfile(tw, out)
    subprocess.check_call(["mcopy", "-o", "-i", out, drv, "::VESA.DRV"],
                          env=ENV)


def boot_and_drive(tag, a_img, w, tmp, syms, keep_shots):
    """One boot: the desktop, the state of the driver, B: opened and its
    window dragged. Returns (state, shots)."""
    b_img = "build/megaapps.img"
    kmap = os.path.join(ROOT, "build/megak/kernel.map")
    bx = os88box.launch(VM, name="megabank-" + tag, a=a_img, b=b_img,
                        sets=["Video.gfxcard=" + GFX] + SETS, hold=True, fresh=True,
                        turbo=True, kmap=kmap)
    shots = {}
    try:
        t = 0
        # the desktop is up when the kernel has a pointer to drive and the
        # driver's far pointer names a selector (kern_mega armed it)
        def up():
            ep = bx.memr(bx.sym("vx_ep"), 4)
            return (ep[2] | ep[3] << 8) > 0x40 and t >= 60000
        while True:
            bx.cmd("step 5000")
            t += 5000
            tx = bx.screen_text() or ""
            if "F1" in tx and "Press" in tx:
                bx.tap("f1")
            if up():
                break
            if t > 240000:
                fail("%s: no VESA desktop in 240 emulated s" % tag)
        bx.cmd("step 20000")                    # the first paint settles
        ep = bx.memr(bx.sym("vx_ep"), 4)
        base = bx.lin((ep[2] | ep[3] << 8) + 8)   # the image's DATA half
        st = {k: bx.memr(base + syms[k], 1)[0]
              for k in ("vx_chip", "vx_dispi", "vx_wsh", "vx_depth")}
        shots["desk"] = os.path.join(tmp, tag + "-desk.png")
        bx.shot(shots["desk"])
        from PIL import Image
        w = Image.open(shots["desk"]).size[0]
        icon = w - 48
        bx.to(icon, 106)
        bx.cmd("step 300")
        bx.click(2, gap_ms=150)
        bx.cmd("step 8000")
        shots["open"] = os.path.join(tmp, tag + "-open.png")
        bx.shot(shots["open"])
        bx.to(250, 88)
        bx.cmd("step 200")
        bx.mouse(0, 0, 1)
        bx.cmd("step 200")
        hh = Image.open(shots["desk"]).size[1]
        for (x, y) in [(300, 150), (400, 260), (520, 380), (640, 470),
                       (700, 560)]:
            bx.to(min(x, w - 8), min(y, hh - 8), buttons=1)
            bx.cmd("step 150")
        bx.mouse(0, 0, 0)
        bx.cmd("step 8000")
        shots["drag"] = os.path.join(tmp, tag + "-drag.png")
        bx.shot(shots["drag"])
        return st, shots
    finally:
        bx.quit()


def attach_case(red, tmp):
    """A RUN-TIME tick of VESA Display on the Drivers page (SPEC.md 120.21):
    the driver is attached and armed while the display is still VGA mode 12h.
    The self-check must NOT run then (no VBE mode of ours is up: its BIOS call
    and register writes would leave mode 12h writing off-screen): the glass
    must keep changing, and vx_dispi must be 0 until a mode set proves it."""
    drv, syms = build_driver(_mk(tmp, "att"), False, red)
    a = os.path.join(tmp, "a-att.img")
    twin("build/mega.img", drv, a)
    bx = os88box.launch(VM, name="megabank-att", a=a, b="build/megaapps.img",
                        sets=["Video.gfxcard=" + GFX], hold=True, fresh=True,
                        turbo=True, kmap=os.path.join(ROOT, "build/megak/kernel.map"))
    def click(x, y):
        bx.to(x, y); bx.pause(100); bx.click(1); bx.pause(400)
    try:
        t = 0
        while True:
            bx.pause(3000); t += 3000
            tx = bx.screen_text() or ""
            if "F1" in tx and "Press" in tx:
                bx.tap("f1")
            try:
                if bx.memr(bx.sym("ticks"), 2) != b"\0\0" and t >= 40000:
                    break
            except Exception:
                pass
            if t > 200000:
                fail("no desktop")
        bx.cmd("memw 0x%X 00" % bx.sym("mod_f_cpw"))
        bx.to(12, 8); bx.pause(150); bx.mouse(0, 0, 1); bx.pause(300)
        bx.to(40, 44, buttons=1); bx.pause(300); bx.mouse(0, 0, 0); bx.pause(500)
        bx.pause(3000)
        # the panel's own controls, as offsets from its frame read out of the
        # guest (dispcp._cp_win: matched on the title) rather than the screen
        # coordinates a QA script once saw it at (159, 130)
        org = dispcp._cp_win(_Mem(bx), bx.sym)
        if org is None:
            fail("the Control Panel did not open")
        px, py = org
        click(px + 31, py + 57); bx.pause(800)      # the Drivers row
        for i in range(6):
            click(px + 304, py + 133)               # the page's list arrow
        click(px + 107, py + 126); bx.pause(6000)   # the VESA Display tick
        p1 = os.path.join(tmp, "att-ticked.png")
        bx.shot(p1)
        click(px + 31, py + 72); bx.pause(1500)       # the Display row
        p2 = os.path.join(tmp, "att-display.png")
        bx.shot(p2)
        ep = bx.memr(bx.sym("vx_ep"), 4)
        sel = ep[2] | ep[3] << 8
        dispi = -1
        if sel > 0x40:
            base = bx.lin(sel + 8)
            dispi = bx.memr(base + syms["vx_dispi"], 1)[0]
        n, _, _ = below_bar_diff(p1, p2)
        print("megabank: attach: vx_dispi %d, %d pixels changed after the "
              "click on the Display page" % (dispi, n))
        fails = []
        if dispi != 0:
            fails.append("the direct arm is on (vx_dispi %d) before any VBE "
                         "mode was set" % dispi)
        if n < 500:
            fails.append("the glass is FROZEN after the run-time tick (%d "
                         "pixels changed)" % n)
        return fails
    finally:
        bx.quit()


class _Mem(object):
    """dispcp's guest reader over an os88box instance: read(linear, n)."""
    def __init__(self, bx):
        self.bx = bx
        self.sym = bx.sym

    def read(self, linear, n):
        return bytes(self.bx.memr(linear, n))


def below_bar_diff(pa, pb):
    from PIL import Image, ImageChops
    a = Image.open(pa).convert("RGB")
    b = Image.open(pb).convert("RGB")
    if a.size != b.size:
        return -1, a.size, b.size
    d = ImageChops.difference(a, b).crop((0, 20, a.size[0], a.size[1]))
    h = d.convert("L").point(lambda v: 255 if v else 0).histogram()
    return h[255], a.size, b.size


def main():
    args = sys.argv[1:]
    global CHIP, GFX, SETS, EXPECT
    CHIP = args[args.index("--chip") + 1] if "--chip" in args else "cirrus"
    GFX, SETS, EXPECT, _ = CHIPS[CHIP]
    global VM
    if CHIP == "tgui" and "OS88_BANK_VM" not in os.environ:
        VM = "486-vlb"                  # a VLB card on a VLB board (vm/486-vlb)
    mode = int(args[args.index("--mode") + 1]) if "--mode" in args else 16
    red = args[args.index("--red") + 1] if "--red" in args else None
    keep = "--keep" in args
    if "--attach" in args:
        for p in ("build/mega.img", "build/megaapps.img",
                  "build/megak/kernel.map", "build/megak/vesa.drv"):
            need(p)
        tmp = tempfile.mkdtemp(prefix="megabank-")
        try:
            fails = attach_case(red, tmp)
        finally:
            if not keep:
                shutil.rmtree(tmp, True)
        for f in fails:
            print("megabank: FAIL: " + f)
        if not fails:
            print("megabank: ok - a run-time tick on VGA leaves the glass "
                  "alive and the BIOS's 4F05h in use")
        return 1 if fails else 0
    img = "build/vesa.img" if mode == 16 else "build/vesa8.img"
    w = 1024 if mode == 16 else 800     # (the width is read off the picture)
    for p in (img, "build/megaapps.img", "build/megak/kernel.map",
              "build/megak/vesa.drv", "build/mega.img"):
        need(p)
    tmp = tempfile.mkdtemp(prefix="megabank-")
    try:
        d_arm, syms = build_driver(os.path.join(_mk(tmp, "arm")), False, red)
        d_bio, _ = build_driver(os.path.join(_mk(tmp, "bio")), True, None)
        a_arm = os.path.join(tmp, "a-arm.img")
        a_bio = os.path.join(tmp, "a-bio.img")
        twin(img, d_arm, a_arm)
        twin(img, d_bio, a_bio)
        s_arm, sh_arm = boot_and_drive("arm", a_arm, w, tmp, syms, keep)
        s_bio, sh_bio = boot_and_drive("bio", a_bio, w, tmp, syms, keep)
        print("megabank: %s: arm chip=%d dispi=%d wsh=%d depth=%d | bios "
              "chip=%d dispi=%d wsh=%d" % (
                  CHIP, s_arm["vx_chip"], s_arm["vx_dispi"], s_arm["vx_wsh"],
                  s_arm["vx_depth"], s_bio["vx_chip"], s_bio["vx_dispi"],
                  s_bio["vx_wsh"]))
        fails = []
        if s_bio["vx_dispi"] != 0 or s_bio["vx_chip"] != 0:
            fails.append("the VXNOBANK driver still has a direct path "
                         "(chip %d dispi %d)" % (s_bio["vx_chip"],
                                                 s_bio["vx_dispi"]))
        if s_arm["vx_chip"] != EXPECT:
            fails.append("the arm did not identify the %s (vx_chip %d, "
                         "wanted %d)" % (CHIP, s_arm["vx_chip"], EXPECT))
        if s_arm["vx_dispi"] != 2:
            fails.append("the arm is NOT DIRECT: vx_dispi %d, not 2 - the "
                         "bank is still the reflected 4F05h"
                         % s_arm["vx_dispi"])
        for stage in ("open", "drag"):
            n, sa, sb = below_bar_diff(sh_arm[stage], sh_bio[stage])
            print("megabank: %s: %s vs %s, %d differing pixels below the "
                  "menu bar" % (stage, sa, sb, n))
            if n != 0:
                fails.append("the %s picture differs from the BIOS's in %d "
                             "pixels" % (stage, n))
        n, _, _ = below_bar_diff(sh_bio["open"], sh_bio["drag"])
        if n < 5000:
            fails.append("the window did not move (only %d pixels changed "
                         "between open and drag)" % n)
        if keep:
            for k, v in list(sh_arm.items()) + list(sh_bio.items()):
                print("megabank: kept", v)
        if fails:
            for f in fails:
                print("megabank: FAIL: " + f)
            if keep:
                tmp_keep = tmp
                print("megabank: left", tmp_keep)
                return 1
            return 1
        print("megabank: ok - the direct register is in use and the picture "
              "is the BIOS's (%s, depth %d)" % (CHIP, s_arm["vx_depth"]))
        return 0
    finally:
        if not keep:
            shutil.rmtree(tmp, True)


def _mk(tmp, name):
    p = os.path.join(tmp, name)
    os.makedirs(p, exist_ok=True)
    return p


if __name__ == "__main__":
    sys.exit(main())
