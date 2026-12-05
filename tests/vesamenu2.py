#!/usr/bin/env python3
"""A menu's save-under puts back exactly what was under it on the packed
desktop with TWO windows open (SPEC.md 5.8, 12.4, 120.3.1 selectors 3/4).
    make vesatest && python3 tests/vesamenu2.py [--png DIR]

Boots build/vesamenu2.img (1024x768x16) and then build/vesamenu2-8.img
(800x600x8) - each vesa.img/vesa8.img with Notepad (A:) and Calc (B:) opened
at boot by \\AUTOSTRT links - and on each machine drops, and closes without
a pick (press on the title, move off, release on the bare desktop):

  * every menu of the live bar, read out of menu_bar[] - the System menu,
    which lies over Notepad and the desktop, and Calc's own, of which Edit
    lies over BOTH windows;
  * the dock's pop-up (a right press on the first dock button), which lies
    over the bare desktop.

WHAT IT ASSERTS, after each: the screen equals the screen taken just before
the press, pixel for pixel, outside the menu bar's clock; and
[gfx_sub_st]/[gfx_sub_rs]/[gfx_sub_ps] are 0 - no sub-rect restore left
ARMED (SPEC.md 5.8: a sub-rect is ONE restore, disarmed by the body).

THE RED IT WAS WRITTEN AGAINST (QA's D3, 2026-12-05): VESA.DRV's VX_RESTORE
honoured an armed sub-rect but never disarmed it - the planar body's exit
does, through gfx_sub_off, and the hook replaces that body. Two overlapping
windows make the window cache restore a SUB-RECT (SPEC.md 11.96), and the
arm stood from then on: the next menu's whole restore read its buffer from
a stale offset with a stale row step, and the menu's rectangle was left as
stripes of its own buffer. One window never arms a sub-rect, which is why
tests/vesa.py and tests/vesasu.py (one package each) never saw it. QEMU by
name, vesa's reason.
"""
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
import vesa                                                 # noqa: E402

MACHINES = (("build/vesamenu2.img", 1024, 768, 16),
            ("build/vesamenu2-8.img", 800, 600, 8))
CLOCK_W = 200                       # the bar's right end: the clock ticks
MBAR_H = os88geom.MBAR_H             # the menu bar (SPEC.md 12)


def launch(img):
    os88fixture.need(img, "build/apps.img")
    em = "qemu" + "-system-i386"     # never whole on a command line: kill_stale
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), _B.at("build/apps.img"), vesa.SOCK, vesa.PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(vesa.PIDFILE, vesa.SOCK)


def run_one(img, W, H, bpp, fails, png_dir):
    tag = "%dx%dx%d" % (W, H, bpp)
    vesa.kill_stale()
    launch(img)
    q = heapmap.Qmp(vesa.SOCK)
    S = os88sym.linear
    hmp = lambda *c: [q.hmp(x) for x in c]                      # noqa: E731
    w16 = lambda a: (lambda b: b[0] | b[1] << 8)(q.read(a, 2))  # noqa: E731
    try:
        if not vesa.desk_up(q, fails, cap=12.0):
            return
        if not os88qemu.acted(q, lambda: len(os88geom.instances(q, S)) >= 2,
                              secs=60.0, what="both autostart instances",
                              poll=0.25):
            fails.append("%s: the two AUTOSTRT links did not open two "
                         "instances" % tag)
            return
        os88qemu.ui_done(q, S, cap=6.0, what="both first paints")
        sw, sh, _ = vesa.screendump(q, "vm2")
        if (sw, sh) != (W, H):
            fails.append("%s: the screen is %dx%d" % (tag, sw, sh))
            return
        rest = (W - 120, H - 70)    # the bare desktop: where every gesture ends
        os88qemu.mouse_to(q, S, hmp, *rest)
        os88qemu.ui_done(q, S, cap=2.0)

        def bar():
            n = w16(S("menu_nbar"))
            raw = q.read(S("menu_bar"), n * os88geom.MB_ENTSZ)
            out = []
            for i in range(n):
                b = i * os88geom.MB_ENTSZ
                x0 = raw[b + os88geom.MB_XL] | raw[b + os88geom.MB_XL + 1] << 8
                x1 = raw[b + os88geom.MB_XR] | raw[b + os88geom.MB_XR + 1] << 8
                out.append((x0, x1))
            return out

        def sub():
            return [w16(S("gfx_sub_st") + 2 * i) for i in range(3)]

        def gesture(name, at, btn):
            _, _, before = vesa.screendump(q, "vm2")
            os88qemu.mouse_to(q, S, hmp, *at)
            os88qemu.mouse_button(q, S, hmp, btn)
            if not os88qemu.acted(q, lambda: vesa.byte(q, "menu_dropd") == 1,
                                  secs=10.0, what=name + " down"):
                fails.append("%s: %s never dropped" % (tag, name))
                os88qemu.mouse_button(q, S, hmp, 0)
                return
            os88qemu.ui_done(q, S, cap=0.5)     # (the lock is held: a pause)
            rect = [w16(S("menu_x1") + 2 * i) for i in range(4)]
            os88qemu.mouse_to(q, S, hmp, *rest, btn=btn)
            os88qemu.mouse_button(q, S, hmp, 0)
            os88qemu.acted(q, lambda: vesa.byte(q, "menu_dropd") == 0,
                           secs=10.0, what=name + " up")
            os88qemu.ui_done(q, S, cap=3.0)
            _, _, after = vesa.screendump(q, "vm2")
            bad = []
            for y in range(H):
                n = (W - CLOCK_W) if y < MBAR_H else W   # the clock ticks
                a, b = y * W * 3, (y * W + n) * 3
                if before[a:b] != after[a:b]:
                    bad += [(x, y) for x in range(n)
                            if before[a + 3 * x:a + 3 * x + 3]
                            != after[a + 3 * x:a + 3 * x + 3]]
            if png_dir:
                shot.png(os.path.join(png_dir, "%s-%s.png" % (tag, name)),
                         W, H, after)
            armed = sub()
            print("vesamenu2: %s %-8s rect %r: %d pixel(s) differ, sub-rect "
                  "arm %r" % (tag, name, rect, len(bad), armed))
            if bad:
                xs = [p[0] for p in bad]
                ys = [p[1] for p in bad]
                fails.append("%s: after %s closed (its rect %r) %d pixels differ "
                             "from the screen before it, in (%d,%d)-(%d,%d)"
                             % (tag, name, rect, len(bad), min(xs), min(ys),
                                max(xs), max(ys)))
            if any(armed):
                fails.append("%s: after %s a sub-rect restore is still ARMED "
                             "(gfx_sub_st/rs/ps = %r)" % (tag, name, armed))

        print("vesamenu2: %s two windows up; sub-rect arm at rest %r"
              % (tag, sub()))
        cells = bar()
        if len(cells) < 3:
            fails.append("%s: the bar has %d menus, want the System menu and "
                         "Calc's" % (tag, len(cells)))
        for i, (x0, x1) in enumerate(cells):
            gesture("menu%d" % i, ((x0 + x1) // 2, 9), 1)
        # the dock's pop-up: a RIGHT press on the first button
        dy = vesa.word(q, "vid_dock_y0")
        gesture("popup", (19, dy + 12), 2)
    finally:
        vesa.kill_stale()


def main():
    png_dir = None
    if "--png" in sys.argv:
        png_dir = sys.argv[sys.argv.index("--png") + 1]
        os.makedirs(png_dir, exist_ok=True)
    fails = []
    for img, W, H, bpp in MACHINES:
        run_one(img, W, H, bpp, fails, png_dir)
    if fails:
        print("vesamenu2: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesamenu2: ok - every menu and the pop-up put back exactly what was "
          "under them with two windows open, at 16bpp and at 8bpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
