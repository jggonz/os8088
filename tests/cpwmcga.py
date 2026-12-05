#!/usr/bin/env python3
"""cpwmcga - the wide Control Panel on an MCGA desktop (SPEC.md 39.35.3).

    python3 tests/cpwmcga.py [--shots DIR]

An MCGA is a 640x480 display at ONE bit a pixel, and until 39.35.3 it was
refused the wide face (`cpg_open`'s predicate) although 616x408 fits. This
row boots a `make VIDEO=mcga` kernel (a private tree, tools/os88build.py) on
QEMU's VGA - whose mode 11h is the MCGA's framebuffer, SPEC.md 39.35 *Testing*
- and checks the three things the change is:

  1. the predicate: vid_kind is 5 (VID_MCGA), vid_mono 1, and the panel opens
     WIDE (a 618x408 frame);
  2. the Display page lists the MCGA: its adapter row is the SELECTED one,
     white words on a black bar (an MCGA's running adapter has a row);
  3. the kit is LEGIBLE in black and white: a group's title band and the
     panel's status line carry both colours. Before the cpw_run paper rule
     a black-ink run on a grey paper was black on black - the band was a
     solid bar with no glyph in it, and the status line vanished.

WHY QEMU (docs/TESTING.md): the shipped 1bpp renderer on a VGA's mode 11h,
nothing here is a time. Every page is clicked and must select (cp_sel).
"""
import atexit
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.chdir(ROOT)

import cpwide as W                                                # noqa: E402
import dispcp                                                     # noqa: E402
import os88build                                                  # noqa: E402
import os88qemu                                                   # noqa: E402
import os88sym                                                    # noqa: E402
import shot                                                       # noqa: E402
from os88geom import TITLE_H                                      # noqa: E402

CPV_L = W.CPW_PX + 4        # kernel/cpw_vid.inc: the page's left
CPV_AY = 48                 # ...the Adapter group's top
BAND = 12                   # kernel/cpwkit.inc CPK_BANDH
PAGES = [(W.CP_ISCH, "Scheduler"), (W.CP_ITIME, "Date/Time"),
         (W.CP_IKEY, "Keyboard"), (W.CP_IFDD, "Floppy"),
         (W.CP_IDRV, "Drivers"), (W.CP_IVID, "Display"),
         (W.CP_ISND, "Sound"), (W.CP_ITHM, "Theme"),
         (W.CP_IWAL, "Wallpaper"), (W.CP_IDOCK, "Dock")]


def frac(pix, w, x0, y0, x1, y1):
    """(white, black) fractions of the region, a pixel white when its green
    byte is set - the 1bpp desktop is pure black and white."""
    n = wh = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            n += 1
            wh += pix[(y * w + x) * 3 + 1] > 127
    return wh / n, 1 - wh / n


def main():
    shots = None
    if "--shots" in sys.argv:
        shots = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(shots, exist_ok=True)
    tree = os88build.tree("VIDEO=mcga",
                          targets=("os8088.img", "apps.img")).apply()
    S = os88sym.linear
    tmp = tempfile.mkdtemp(dir=os.path.join(ROOT, "build"))
    atexit.register(shutil.rmtree, tmp, True)
    sock, _ = os88qemu.launch_test(tmp, sysimg=tree.img("os8088.img"),
                                   apps=tree.img("apps.img"))
    q = W.Q(sock)
    hmp = lambda *c: [q.hmp(x) for x in c]                  # noqa: E731
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)

    def zone():
        try:
            return dispcp.drive_ordinal(q, S, "B") is not None
        except Exception:                                   # noqa: BLE001
            return False
    if not (os88qemu.kernel_up(q, S)
            and os88qemu.acted(q, zone, secs=90, what="the desktop",
                               poll=0.05)):
        raise SystemExit("cpwmcga: no desktop")
    os88qemu.ui_done(q, S, cap=1.0)

    def click(x, y):
        os88qemu.mouse_click(q, S, hmp, x, y)
        os88qemu.ui_done(q, S, cap=2.0)

    def dump(name):
        ppm = os.path.join(tmp, name + ".ppm")
        q.hmp('screendump "%s"' % ppm)
        w, h, pix = shot.read_ppm(ppm)
        if shots:
            shot.png(os.path.join(shots, name + ".png"), w, h, pix)
        return w, h, pix

    W.check("the kernel is the MCGA's (vid_kind 5, 1bpp)",
            q.read(S("vid_kind"), 1)[0] == 5 and q.read(S("vid_mono"), 1)[0] == 1,
            "kind %d" % q.read(S("vid_kind"), 1)[0])
    import hmacold
    ui = hmacold.QUI(q, mouse=hmacold.QMouse(q), sym=S, verbose=False)
    ui.menu_pick("Apple", "Control Panel")
    os88qemu.acted(q, lambda: W.cp_win(q, S) is not None, secs=20,
                   what="the Control Panel window")
    os88qemu.ui_done(q, S, cap=2.0)
    win = W.cp_win(q, S)
    W.check("the panel opens", win is not None)
    if win is None:
        dump("00-no-panel")
        return 1
    W.check("...WIDE: a %dx%d frame on the MCGA's 640x480" % W.WIDE,
            win[2:] == W.WIDE, "got %dx%d" % win[2:])
    if win[2:] != W.WIDE:
        return 1
    ox, oy = win[0] + 1, win[1] + TITLE_H + 1
    tops = W.list_tops(q.read(S("cp_hide"), 1)[0])
    sel = lambda: q.read(S("cp_sel"), 1)[0]                 # noqa: E731

    for rec, name in PAGES:
        if rec not in tops:
            continue
        click(ox + W.CPW_LW // 2, oy + tops[rec] + W.CPW_RH // 2)
        os88qemu.acted(q, lambda: sel() == rec, secs=10, what=name)
        W.check("the list selects %s (cp_sel %d)" % (name, rec),
                sel() == rec, "cp_sel %d" % sel())
        w, h, pix = dump("mcga-%02d-%s" % (rec, name.lower().replace("/", "")))
        if rec != W.CP_IVID:
            continue
        # --- 2. the Display page: the MCGA is the selected adapter -------
        wh, bk = frac(pix, w, ox + CPV_L + 1, oy + CPV_AY + BAND,
                      ox + CPV_L + 150, oy + CPV_AY + BAND + 12)
        W.check("Display: the MCGA row is the selected one (black bar, "
                "white words: %.0f%% white, %.0f%% black)"
                % (wh * 100, bk * 100), bk > 0.5 and wh > 0.04)
        # --- 3. the band's title is legible ------------------------------
        wh, bk = frac(pix, w, ox + CPV_L + 2, oy + CPV_AY + 2,
                      ox + CPV_L + 58, oy + CPV_AY + 10)
        W.check("Display: the group title is legible, black words on white "
                "(%.0f%% white, %.0f%% black)" % (wh * 100, bk * 100),
                wh > 0.2 and bk > 0.1)
        # --- ...and so is the status line --------------------------------
        wh, bk = frac(pix, w, ox + 4, win[1] + win[3] - 14,
                      ox + 100, win[1] + win[3] - 5)
        W.check("the status line is legible (%.0f%% white, %.0f%% black)"
                % (wh * 100, bk * 100), wh > 0.2 and bk > 0.1)

    q.hmp("quit")
    if W.fails:
        print("cpwmcga: FAIL (%d): %s" % (len(W.fails), ", ".join(W.fails)))
        return 1
    print("cpwmcga: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
