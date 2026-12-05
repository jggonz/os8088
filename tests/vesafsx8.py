#!/usr/bin/env python3
"""FSXM_VBE8: a fullscreen bracket in a VBE mode, from the packed desktop and
back (SPEC.md 120.16, 53.4).

    make vesatest && python3 tests/vesafsx8.py [--png out.png] [--img sys] [--apps B]

Boots build/vesafsx8.img - vesa.img's disk plus an AUTOSTRT link to
VESAFSX8.O88 on B: (build/vxfsx8.img) - so the machine comes up on the
1024x768x16 VESA desktop with the gate package's window. Key `g` takes the
bracket: OSAPI_FSX_MODE FSXM_VBE8 (VESA.DRV's VXV_FSX sets VBE mode 0101h),
a DAC load, and 640x480 pixels written ONLY through the FSI block, the 64KB
window moved with int 10h AX=4F05h and FSI_BSTEP so the picture crosses all
five windows.

WHAT IT ASSERTS
  the fact   fsx_vbe (the kernel's cell, vx_boot_x's publish of the driver's
             answer): mode 0101h, stride 640, five 64KB pages
  the mode   fsx_cur = 9 and the screendump is 640x480
  the glass  every sampled pixel (a bar centre in every 7th row, so every
             window and the seams between them) is the colour the package's
             own formula and DAC ramp say - bar b in band y/96 is index
             b*6 + band, and the DAC maps an index to a distinct triple. A
             window that did not switch repeats the wrong rows: the bands are
             what tell
  F1         key `s`: a same-mode bracket asks OSAPI_FSX_SURF on the packed
             desktop and blacks the rect it is given: all of 1024x768
  the way    out: fsx_cur = FFh, vid_kind VID_VESA, the screen 1024x768 again
             and the desktop's left margin the checkerboard

  `r`        SPEC.md 120.16's FSXF_REAL arm: the gate package asks
             OSAPI_FSX_RUN with FSXF_REAL and OSAPI_FSX_MODE FSXM_VBE8 inside
             it, and records the answer (f8_r1). kern_big and kern_small
             ignore FSXF_REAL, so id 9 is ACCEPTED there and the picture is
             that bracket's; on kern_mega a bracket that ran in real mode
             (f8_rsi = FSXR_REAL) DECLINES id 9 (CF = 1) and the package
             retries without the flag, whose picture is then the one on the
             glass - and a bracket that fell back to protected mode
             (f8_rsi != 0, the reason FSXR_*) must have been ACCEPTED. The
             row asserts whichever pair the guest says it got, and the
             picture's glass either way

RED, recorded in the agents' reports: the package assembled with
-DF8_NOBANK (no 4F05h call) fails the glass check (on kern_big and, with the
DAC compared EXACTLY, on kern_mega), -DF8_NORETRY (the package gives up at
id 9's first refusal) fails the `r` leg's picture on kern_mega only, and the
kernel with fsx_surf's old VID_VESA refusal put back fails the same-mode leg.
QEMU by name, vesa's reason.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88build as _B                                      # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import os88geom                                             # noqa: E402
from os88geom import VID_VESA                               # noqa: E402

BAR, BANDH = 16, 96


def launch(sysimg, bimg):
    if os88qemu.MEGA:       # kern_mega on Bochs's VBE: tests/vesa.py's launch
        vesa.launch(sysimg, bimg)           # (the gate disk rebuilt on mega.img)
        return
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(sysimg), _B.at(bimg), vesa.SOCK, vesa.PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(vesa.PIDFILE, vesa.SOCK)


def f8_syms():
    """{name: offset} of the gate package as this tree assembles it (the
    bss equs are in the map): the 'r' leg reads f8_r1, f8_r2 and f8_rsi out of
    the live instance"""
    with tempfile.TemporaryDirectory() as d:
        cp, mp = os.path.join(d, "f.asm"), os.path.join(d, "f.map")
        open(cp, "w").write(open(os.path.join(
            ROOT, "tests/vesafsx8/vesafsx8.asm")).read()
            + "\n[map symbols %s]\n" % mp)
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/",
                        "-o", os.path.join(d, "f.bin"), cp], cwd=ROOT,
                       check=True)
        out = {}
        for L in open(mp):
            f = L.split()
            if len(f) == 3 and all(c in "0123456789ABCDEF" for c in f[0]):
                out[f[2]] = int(f[1], 16)
        return out


def f8_seg(q):
    """The live VESAFSX8 instance's segment (a selector under kern_mega) -
    the header carries the package's name, NUL-padded to 16 bytes"""
    S = os88sym.linear
    for i in range(os88geom.INST_MAX):
        r = q.read(S("inst_tab") + i * os88geom.I_RECSZ, os88geom.I_RECSZ)
        c = r[os88geom.I_SPTR] | r[os88geom.I_SPTR + 1] << 8
        if r[os88geom.I_STATE] == 1 and c and \
                b"VESAFSX8" in q.read(os88qemu.lin(c), 32):
            return c
    return None


def dac(i):
    """The package's DAC for index i: 6-bit R, G, B, as it loads them."""
    return (i & 63, (i >> 6) * 21, (i * 37) & 63)


def e8(v):
    """A 6-bit DAC component as the emulator's glass shows it, ONE form each:
    QEMU shifts (v << 2: 63 is 252 - the compare below allows 3 either way, as
    it always did); Bochs replicates the high bits (v << 2 | v >> 4: 63 is
    255, 12 is 48, 60 is 243), and under kern_mega that is asserted EXACTLY -
    a tolerance wide enough to take the other scaling would hide a DAC load
    that was a gun off by one."""
    return (v << 2 | v >> 4) if os88qemu.MEGA else v << 2


TOL = 0 if os88qemu.MEGA else 3


def same(a, b):
    return all(abs(p - q) <= TOL for p, q in zip(a, b))


def glass(pix, w, x, y):
    """The raw 888 triple. NOT vesa.px: under kern_mega that re-expands a
    565 word's low bits (Bochs fills them with ones), and a 256-colour
    glass is a DAC's output, not a 565 word"""
    i = (y * w + x) * 3
    return pix[i], pix[i + 1], pix[i + 2]


def expect(x, y):
    i = ((x // BAR) * 6 + (y // BANDH)) & 0xFF
    return tuple(e8(v) for v in dac(i))


def main():
    out_png = None
    sysimg, bimg = "build/vesafsx8.img", "build/vxfsx8.img"
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--img":
            sysimg = args.pop(0)
        elif a == "--apps":
            bimg = args.pop(0)
    for f in (sysimg, bimg):
        if not os.path.exists(os.path.join(ROOT, f)):
            print("vesafsx8: SKIP - %s not built (make vesatest)" % f)
            return 0
    vesa.kill_stale()
    launch(sysimg, bimg)
    fails = []
    got = (0, 0)
    try:
        q = heapmap.Qmp(vesa.SOCK)
        if not vesa.desk_up(q, fails):
            return report(fails, got)
        sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if (sw, sh) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("before: screen is %dx%d, want %dx%d"
                         % (sw, sh, vesa.WANT_W, vesa.WANT_H))
        vbe = q.read(os88sym.linear("fsx_vbe"), 7)
        mode = vbe[0] | (vbe[1] << 8)
        stride = vbe[2] | (vbe[3] << 8)
        step = vbe[4] | (vbe[5] << 8)
        pages = vbe[6]
        if mode != 0x0101 or stride != 640 or pages != 5 or step not in (1, 2):
            fails.append("fsx_vbe = mode %04X stride %d step %d pages %d: want "
                         "0101h, 640, 1 or 2, 5 - VXV_FSX's answer was not "
                         "published at attach" % (mode, stride, step, pages))
        fsx_cur = os88sym.linear("fsx_cur")
        q.hmp("sendkey g")
        os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 9, secs=30.0,
                       what="the FSXM_VBE8 bracket")
        # the last pixel of the picture is the last thing the package draws:
        # wait on it, on the glass (the package then blocks on a key)
        lx, ly = 40 * BAR - BAR // 2, 479
        dims = []

        def last_drawn():
            d = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            dims[:] = [d]
            w, h, p = d
            return (w, h) == (640, 480) and same(glass(p, w, lx, ly), expect(lx, ly))
        # host: the package blocks on a key once drawn, so the picture's last pixel on the glass is the only sign it finished; a look is a 640x480 dump
        os88qemu.acted(q, last_drawn, secs=60.0,
                       what="the picture's last pixel", poll=0.5)
        sw2, sh2, pix2 = dims[0]
        got = (sw2, sh2)
        if out_png:
            shot.png(out_png.replace(".png", "-full.png"), sw2, sh2, pix2)
        if (sw2, sh2) != (640, 480):
            fails.append("in the bracket: the screen is %dx%d, want 640x480"
                         % (sw2, sh2))
        else:
            check_glass(pix2, sw2, fails, "the glass")
        q.hmp("sendkey ret")
        os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 0xFF and
                       vesa.byte(q, "vid_kind") == VID_VESA, secs=30.0,
                       what="the bracket's end")
        os88qemu.ui_done(q, os88sym.linear, cap=5.0, what="the desktop's repaint")
        sw3, sh3, pix3 = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png.replace(".png", "-back.png"), sw3, sh3, pix3)
        if (sw3, sh3) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("after the key: the screen is %dx%d, want the VESA mode "
                         "back" % (sw3, sh3))
        else:
            bad = 0
            for y in range(24, sh3 - 40, 2):
                if not vesa.checker_at(pix3, sw3, 2, y):
                    bad += 1
            if bad:
                fails.append("after the key: the desktop's left margin is not the "
                             "checkerboard on %d row pairs" % bad)
        # F1: a SAME-MODE bracket on the packed desktop (120.16) asks
        # OSAPI_FSX_SURF, which used to answer CF = 1 here, and blacks the
        # rect it is given: the WHOLE 1024x768 screen must go black
        fsx_task = os88sym.linear("fsx_task")
        q.hmp("sendkey s")
        os88qemu.acted(q, lambda: q.read(fsx_task, 1)[0] != 0xFF, secs=30.0,
                       what="the same-mode bracket")
        nonblack = []

        def all_black():
            w, h, p = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if (w, h) != (vesa.WANT_W, vesa.WANT_H):
                return False
            nonblack[:] = [(x, y) for y in range(0, h, 8) for x in range(0, w, 8)
                           if vesa.px(p, w, x, y) != (0, 0, 0)
                           and not (abs(x - 512) <= 40 and abs(y - 384) <= 40)]
            return not nonblack
        # host: the surf rect must be black on the GLASS (SURF's whole contract); a look is a 1024x768 dump sampled every 8 px
        if not os88qemu.acted(q, all_black, secs=30.0, what="the surf rect blacked",
                              poll=0.5):
            fails.append("the same-mode bracket's OSAPI_FSX_SURF rect did not "
                         "cover the screen: %d sampled pixels not black (first "
                         "%s) - SURF refused or answered the window"
                         % (len(nonblack), nonblack[:1]))
        if out_png:
            w, h, p = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            shot.png(out_png.replace(".png", "-surf.png"), w, h, p)
        q.hmp("sendkey ret")
        os88qemu.acted(q, lambda: q.read(fsx_task, 1)[0] == 0xFF, secs=30.0,
                       what="the same-mode bracket's end")
        os88qemu.ui_done(q, os88sym.linear, cap=5.0, what="the desktop's repaint")
        real_leg(q, fails, f8_syms(), out_png)
    finally:
        vesa.kill_stale()
    return report(fails, got)


def check_glass(pix, sw, fails, what):
    bad = []
    for y in range(0, 480, 7):
        for b in range(40):
            x = b * BAR + BAR // 2
            g = glass(pix, sw, x, y)
            if not same(g, expect(x, y)):
                bad.append((x, y, g, expect(x, y)))
    if bad:
        rows = sorted(set(y for _, y, _, _ in bad))
        fails.append("%s: %d of %d samples differ (first %s; rows %d..%d) - a "
                     "window that was not switched" %
                     (what, len(bad), 69 * 40, bad[0], rows[0], rows[-1]))


def real_leg(q, fails, syms, out_png):
    """Key `r`: FSXF_REAL asked first (SPEC.md 120.16), then without it where
    id 9 was declined. Reads the package's own record of both"""
    fsx_cur = os88sym.linear("fsx_cur")
    seg = f8_seg(q)
    if seg is None:
        fails.append("r: no VESAFSX8 instance")
        return
    base = os88qemu.lin(seg)
    rd = lambda n: q.read(base + syms[n], 1)[0]             # noqa: E731
    q.hmp("sendkey r")
    os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 9, secs=60.0,
                   what="the FSXM_VBE8 bracket (r)")
    lx, ly = 40 * BAR - BAR // 2, 479
    dims = []

    def last_drawn():
        d = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        dims[:] = [d]
        w, h, p = d
        return (w, h) == (640, 480) and same(glass(p, w, lx, ly), expect(lx, ly))
    # host: the r leg's picture, as the g leg's: its last pixel on the glass is the only end signal; a look is a 640x480 dump
    os88qemu.acted(q, last_drawn, secs=60.0, what="the picture's last pixel (r)",
                   poll=0.5)
    sw2, sh2, pix2 = dims[0]
    if out_png:
        shot.png(out_png.replace(".png", "-real.png"), sw2, sh2, pix2)
    if (sw2, sh2) != (640, 480):
        fails.append("r: in the bracket the screen is %dx%d, want 640x480"
                     % (sw2, sh2))
    else:
        check_glass(pix2, sw2, fails, "r: the glass")
    r1, rsi = chr(rd("f8_r1")), rd("f8_rsi")
    print("vesafsx8: r - id 9 inside the FSXF_REAL bracket answered %r, "
          "FSXR %d" % (r1, rsi))
    if os88qemu.MEGA and rsi == 0:
        # the bracket ran in REAL mode: SPEC.md 120.16 refuses id 9 there
        if r1 != "D":
            fails.append("r: kern_mega's real-mode bracket answered %r to "
                         "id 9, want 'D' (CF = 1, 120.16)" % r1)
    elif r1 != "A":
        # kern_big (FSXF_REAL stripped at the door), or a kern_mega bracket
        # that fell back to protected mode (FSXR %d) - id 9 is offered there
        fails.append("r: id 9 was %r inside the FSXF_REAL bracket (FSXR %d), "
                     "want 'A' (accepted)" % (r1, rsi))
    q.hmp("sendkey ret")
    os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 0xFF and
                   vesa.byte(q, "vid_kind") == VID_VESA, secs=30.0,
                   what="the bracket's end (r)")
    if r1 == "D":
        # the package writes f8_r2 when the retry's OSAPI_FSX_RUN returns,
        # a moment after the kernel has restored the desktop
        os88qemu.acted(q, lambda: rd("f8_r2") != ord("-"), secs=10.0,
                       what="the retry's record (f8_r2)")
        if chr(rd("f8_r2")) != "K":
            fails.append("r: the retry without FSXF_REAL ran %r, want 'K'"
                         % chr(rd("f8_r2")))
    elif rd("f8_r2") != ord("-"):
        fails.append("r: a retry ran (%r) though id 9 was accepted"
                     % chr(rd("f8_r2")))


def report(fails, got):
    if fails:
        print("vesafsx8: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesafsx8: ok - FSXM_VBE8 (%dx%d, five windows) from the VESA desktop "
          "and back" % got)
    return 0


if __name__ == "__main__":
    sys.exit(main())
