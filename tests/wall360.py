#!/usr/bin/env python3
"""wall360: the wallpaper survives a reboot on the 360KB system disk
(SPEC.md 136.10.3, the owner's D17, 136.11).

That disk had 6 free 512-byte clusters before D17 and the wallpaper's file
takes all 6 (`WL_FMAX`) - so SYSTEM.CFG's first write, which the Control Panel
makes on close and which is where 'WP' lives, found no cluster, the panel
said "Not saved" and the next boot showed the theme's ground. D17 moved
README.TXT to util360.img and the disk has ~22 free. Nobody had SEEN it work
(brk's reboot look ran before D17), so this row does, on a FRESH copy of
build/os8088-360.img, MartyPC CGA, four boots each from the floppy the one
before left:

  boot 0   choose Bricks, close the panel      -> Bricks on the desktop
  boot 1   (remembered?) choose Weave, close   -> Weave
  boot 2   (remembered?) Browse... a .WAL from B:, close -> that tile
  boot 3   (remembered?)

and, each step, no "Not saved" toast, the free clusters recorded and above
zero, DESKWALL.WAL on the host-read floppy equal to what is on the glass.

RED ARM: WALL360_FULL=1 fills the disk down to 6 free clusters first (a file
copied in on the host), which is the pre-D17 disk; the row must then see
the refusal (no 'WP', or the toast) and FAIL.
"""
import os
import subprocess
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88marty                                            # noqa: E402
import os88ui                                               # noqa: E402
import wallui                                               # noqa: E402

MACHINE = os88marty.machine("os8088_5150_cga")
fails = []


def check(name, ok, got=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


def main():
    tag = "wall360-%d" % os.getpid()
    bd = os88marty._build.at("build/%s" % tag)
    os.makedirs(bd, exist_ok=True)
    mine = wallui.wal_named(wallui.builtin("WAVES"), "MYTILE",
                            os.path.join(bd, "MYTILE.WAL"))
    bdisk = wallui.data_disk(tag, [mine])
    imgs = [os.path.join(bd, "sys%d.img" % i) for i in range(5)]
    shutil.copy("build/os8088-360.img", imgs[0])
    if os.environ.get("WALL360_FULL"):
        # the pre-D17 disk: no room for DESKWALL.WAL's six AND SYSTEM.CFG's two
        pad = os.path.join(bd, "PAD.BIN")
        free = wallui.free_bytes(imgs[0])
        open(pad, "wb").write(b"\0" * (free - 6 * 512))
        subprocess.check_call(["mcopy", "-i", imgs[0], pad, "::PAD.BIN"])
    print("fresh disk: %d free clusters"
          % (wallui.free_bytes(imgs[0]) // 512))
    steps = [("Bricks", wallui.builtin("BRICKS"), lambda ui:
              wallui.pick_radio(ui, 1)),
             ("Weave", wallui.builtin("WEAVE"), lambda ui:
              wallui.pick_radio(ui, 2)),
             ("MYTILE", wallui.Wal(open(mine, "rb").read()), lambda ui:
              wallui.browse_pick(ui, "MYTILE.WAL"))]
    prev = None
    for k in range(4):
        print("== boot %d" % k)
        with os88ui.boot(imgs[k], apps=bdisk, machine=MACHINE,
                         quick=True) as ui:
            ui.still()
            wallui.park(ui)
            if prev is not None:
                c, bad, first, share = wallui.ground_check(ui, prev[1])
                check("   remembered: the desktop is %s (first miss %s)"
                      % (prev[0], first), bad == 0 and
                      share >= wallui.GROUND_MIN, "%d bad, first %s"
                      % (bad, first))
            if k == 3:
                break
            nm, wal, act = steps[k]
            wallui.open_compact(ui)
            act(ui)
            check("%d. %s: no refusal toast" % (k, nm), "unavailable" not in
                  wallui.toast_now(ui).lower() and "can't write" not in
                  wallui.toast_now(ui).lower(), wallui.toast_now(ui))
            try:
                wallui.close_panel(ui)
            except Exception as e:                          # noqa: BLE001
                check("   the panel closes (a 'Not saved' alert holds it "
                      "open when SYSTEM.CFG has no cluster)", False,
                      str(e).splitlines()[0][:90])
                break
            t = wallui.toast_now(ui)
            check("   panel closed: no 'Not saved' toast (saw %r)" % t,
                  "not saved" not in t.lower(), t)
            wallui.park(ui)
            c, bad, first, share = wallui.ground_check(ui, wal)
            check("   the desktop is %s (first miss %s)" % (nm, first),
                  bad == 0 and share >= wallui.GROUND_MIN,
                  "%d bad, first %s" % (bad, first))
            st = wallui.disk_state(ui)
            print("      free clusters: %d" % st["free"])
            check("   free clusters left (%d, SYSTEM.CFG needs 2)" % st["free"],
                  st["free"] >= 2,
                  st["free"])
            check("   DESKWALL.WAL on the floppy is %s" % nm,
                  st["wal"] is not None and st["wal"][:wal.size] == wal.raw)
            check("   SYSTEM.CFG saved with 'WP'", st["wp"] is not None,
                  "wp=%r" % (st["wp"],))
            wallui.save_disk(ui, imgs[k + 1])
            prev = (nm, wal)
    for p in imgs + [bdisk]:
        try:
            os.remove(p)
        except OSError:
            pass
    shutil.rmtree(bd, ignore_errors=True)
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
