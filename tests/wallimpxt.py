#!/usr/bin/env python3
"""wallimpxt: what one JPEG import COSTS on the XT (SPEC.md 136.12.8, 136.11).

QEMU is exact about how much work the guest does and silent on how long it
takes (CLAUDE.md, Performance); MartyPC's cycle counter is the XT's. This row
imports ONE photograph-sized JPEG (a host-made 640x480, ~100 KB: seeded noise
over a gradient, so the entropy decoder has work) on the 8088 at 4.77 MHz,
VGA, the 360KB system disk with WALLIMP.O88 on B: beside the picture, and
times it in GUEST cycles from the file chosen in the dialog to the "Wallpaper
set" toast showing. Then it holds the result to os88wimp.py's bytes, so a
fast import that is a wrong one is red.

    python3 tests/wallimpxt.py

The budget is BUDGET_S = 50 guest seconds: measured 33.2 s twice (158.7 and
158.4 million cycles) for this 80,872-byte picture, with margin. wimp measured VACATION.JPG
(87 KB, 640x480) at 27.4 s with no door; this picture, with the door, is the
number the suite row names.

RED ARM (VERIFIED TO FAIL): WALLIMPXT_BUDGET=5 sets a 5 s budget, which the
import cannot meet.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88marty                                            # noqa: E402
import os88ui                                               # noqa: E402
import wallui                                               # noqa: E402

BUDGET_S = float(os.environ.get("WALLIMPXT_BUDGET", "50"))
HZ = 4772727.0                  # the 5160's 4.77 MHz: cycles -> guest seconds
ROOT = os.path.join(HERE, "..")
fails = []


def check(name, ok, got=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


def main():
    bd = os88marty._build.at("build/wallimpxt-%d" % os.getpid())
    os.makedirs(bd, exist_ok=True)
    try:
        pic = wallui.make_photo_jpg(os.path.join(bd, "PHOTO.JPG"))
        ref_p = os.path.join(bd, "ref.wal")
        info = subprocess.check_output(
            [sys.executable, os.path.join(ROOT, "tools", "os88wimp.py"), pic,
             "-o", ref_p, "--info"]).decode().strip()
        ref = wallui.Wal(open(ref_p, "rb").read())
        print("picture: %d bytes; reference: %s" % (os.path.getsize(pic),
                                                   info))
        bdisk = wallui.data_disk("wixt", [os.path.join(
            ROOT, "build", "wallimp.o88"), pic])
        img = os.path.join(bd, "sys.img")
        shutil.copy("build/os8088-360.img", img)
        with os88ui.boot(img, apps=bdisk, machine="os8088_xt_vga",
                         quick=True) as ui:
            ui.still()
            wallui.open_compact(ui)
            w = wallui.press_browse_compact(ui)
            wallui.to_drive_with(ui, w, "PHOTO.JPG")
            t0 = ui.m.status()["cycles"]
            ui.chooser_open("PHOTO.JPG")
            got = "<none>"
            try:
                got = wallui.wait_toast_up(ui, "Wallpaper set",
                                           BUDGET_S)
                ok = True
            except Exception as e:                          # noqa: BLE001
                ok = False
                got = str(e).splitlines()[0][:80]
            secs = (ui.m.status()["cycles"] - t0) / HZ
            print("import: %.1f guest seconds (%d cycles) from the file "
                  "chosen to the toast" % (secs, ui.m.status()["cycles"] - t0))
            check("the import finishes inside %.0f guest seconds" % BUDGET_S,
                  ok, got)
            if ok:
                os88marty.ui_done(ui.m)
                ui.still()
                wallui.park(ui)
                st = wallui.disk_state(ui)
                wl = st["wal"]
                check("DESKWALL.WAL is os88wimp.py's tile, byte for byte",
                      wl is not None and wl[:ref.size] == ref.raw,
                      wl and wl[:24])
                c, bad, first, share = wallui.ground_check(ui, ref)
                check("the desktop is that tile (first miss %s)" % (first,),
                      bad == 0 and share >= 0.1,
                      "%d bad, %.2f" % (bad, share))
    finally:
        shutil.rmtree(bd, ignore_errors=True)
        try:
            os.remove(bdisk)
        except (OSError, NameError):
            pass
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
