#!/usr/bin/env python3
"""deskwall: a wallpaper is ON THE DESKTOP, on every adapter (SPEC.md 136.11).

`wall` (fast) checks the files, `cpwide`/`dispcp`/`cpnames` the Control Panel's
pages. Nothing else looked at the glass: a wallpaper the gate accepted and
`WALL.DRV` armed but that no pixel showed would pass all of them. This is the
row that compares the desktop with the .WAL, one adapter at a time:

    python3 tests/deskwall.py            # cga, herc, vga
    python3 tests/deskwall.py cga

Per adapter (MartyPC, the 360KB system disk, a FRESH copy):

  1. the theme's own ground is NOT the tile (a positive control: a compare
     that passes on the unchanged desktop proves nothing);
  2. choose Bricks on the compact Wallpaper page, close the panel: every
     ground pixel is the tile at (x mod cw, y mod ch) - 4bpp colour on VGA,
     the mono tile on CGA and Hercules (136.2, 136.5);
  3. open a window over it and drag it away: the area it uncovered, and the
     whole ground once it is closed, are the tile again (136.5: a wallpaper
     redraws exactly what the dither would have, phased on the absolute
     position);
  4. the floppy the guest wrote holds DESKWALL.WAL (the Bricks tile, fixed
     size) and a 'WP' byte, and a REBOOT from that floppy shows the tile
     again with no Control Panel opened;
  5. choose None, close: the ground is byte-for-byte the theme's own ground
     from step 1.

RED ARMS (VERIFIED TO FAIL, tests/suite.py's `why`): DESKWALL_SKEW=1 compares
against the tile shifted one pixel; that must report the picture as wrong.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88marty                                            # noqa: E402
import os88ui                                               # noqa: E402
import wallui                                               # noqa: E402

ARMS = {"cga": os88marty.machine("os8088_5150_cga"),
        "herc": os88marty.machine("os8088_5150_herc"),
        "vga": "os8088_xt_vga"}
fails = []


def check(name, ok, got=""):
    print("  %-66s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


def area(r):
    return max(0, r[2]) * max(0, r[3])


def inter(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1 = min(a[0] + a[2], b[0] + b[2])
    y1 = min(a[1] + a[3], b[1] + b[3])
    return (x0, y0, x1 - x0, y1 - y0)


def skewed(wal):
    """The red arm: the tile one pixel to the right of where it belongs."""
    class W(wallui.Wal):
        def idx(self, x, y):
            return wallui.Wal.idx(self, x + 1, y)

        def lit(self, x, y):
            return wallui.Wal.lit(self, x + 1, y)
    return W(wal.raw)


def run_arm(arm):
    machine = ARMS[arm]
    wal = wallui.builtin("BRICKS")
    shown = skewed(wal) if os.environ.get("DESKWALL_SKEW") else wal
    print("== %s (%s)" % (arm, machine))
    img = os88marty._build.at("build/deskwall-%s-%d.img" % (arm, os.getpid()))
    img1 = os88marty._build.at("build/deskwall-%s-%d-r.img"
                               % (arm, os.getpid()))
    shutil.copy("build/os8088-360.img", img)
    try:
        with os88ui.boot(img, apps="build/apps360.img", machine=machine,
                         quick=True) as ui:
            ui.still()
            wallui.park(ui)
            base = wallui.ground_signature(ui)
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("1. the theme's ground is not the tile (%d of %d differ)"
                  % (bad, c), bad >= c // 20, "%d bad of %d" % (bad, c))
            check("   ...and the check covers the ground (%.0f%% of the "
                  "screen)" % (share * 100), share >= wallui.GROUND_MIN,
                  "%.2f" % share)

            wallui.open_compact(ui)
            wallui.pick_radio(ui, 1)
            check("2. the panel says Bricks is chosen (no radio refusal)",
                  "unavailable" not in wallui.toast_now(ui).lower(),
                  wallui.toast_now(ui))
            wallui.close_panel(ui)
            wallui.park(ui)
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("   every ground pixel is the Bricks tile (%d of %d, "
                  "first miss %s)" % (c - bad, c, first), bad == 0 and
                  share >= wallui.GROUND_MIN, "%d bad, first %s, %.2f"
                  % (bad, first, share))

            w = ui.open_drive("B")
            vw = ui._word("vid_w")
            if w.x == 0 and w.w >= vw:      # SPEC.md 11.95: CGA opens it
                w = ui.unzoom(w)            # zoomed, with nowhere to move
            r0 = (w.x, w.y, w.w, w.h)
            tx = 8 if w.x > vw // 2 else vw - wallui.ICON_COL - w.w - 8
            ui.move_window(w, tx, w.y)
            w = [x for x in ui.windows() if x.i == w.i][0]
            r1 = (w.x, w.y, w.w, w.h)
            wallui.park(ui)
            uncovered = area(r0) - area(inter(r0, r1))
            check("3. a window dragged (%d,%d) -> (%d,%d) uncovers %d px of "
                  "its old place" % (r0[0], r0[1], r1[0], r1[1], uncovered),
                  uncovered >= area(r0) // 4, "%d of %d" % (uncovered,
                                                             area(r0)))
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("   the ground around it is the tile (%d px, first miss %s)"
                  % (c, first), bad == 0, "%d bad, first %s" % (bad, first))
            ui.close(w)
            wallui.park(ui)
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("   window closed: the whole ground is the tile (first "
                  "miss %s)" % (first,), bad == 0 and
                  share >= wallui.GROUND_MIN, "%d bad, first %s" % (bad,
                                                                    first))

            st = wallui.disk_state(ui)
            check("4. DESKWALL.WAL on the flushed floppy is the Bricks tile",
                  st["wal"] is not None and
                  st["wal"][:wal.size] == wal.raw, "%r"
                  % (st["wal"] and st["wal"][:20],))
            check("   ...fixed size (136.4.1: %d bytes)" % wallui.WL_FMAX,
                  st["wal"] is not None and len(st["wal"]) == wallui.WL_FMAX,
                  len(st["wal"] or b""))
            check("   SYSTEM.CFG carries 'WP'", st["wp"] is not None,
                  "wp=%r" % (st["wp"],))
            wallui.save_disk(ui, img1)

        with os88ui.boot(img1, apps="build/apps360.img", machine=machine,
                         quick=True) as ui:
            ui.still()
            wallui.park(ui)
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("   REBOOT: the desktop is the Bricks tile with the panel "
                  "never opened (first miss %s)" % (first,),
                  bad == 0 and share >= wallui.GROUND_MIN,
                  "%d bad, first %s" % (bad, first))
            wallui.open_compact(ui)
            wallui.pick_radio(ui, 0)
            wallui.close_panel(ui)
            wallui.park(ui)
            c, bad, first, share = wallui.ground_check(ui, shown)
            check("5. None: the tile is gone (%d of %d differ)" % (bad, c),
                  bad >= c // 20, "%d bad of %d" % (bad, c))
            check("   ...and the ground is the theme's own again, byte for "
                  "byte", wallui.ground_signature(ui) == base)
    finally:
        for p in (img, img1):
            try:
                os.remove(p)
            except OSError:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arms", nargs="*", default=list(ARMS))
    for a in ap.parse_args().arms:
        run_arm(a)
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
