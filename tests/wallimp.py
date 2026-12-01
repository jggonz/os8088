#!/usr/bin/env python3
"""wallimp: Browse... turns a PNG or a JPEG into the wallpaper (SPEC.md
136.12.6-136.12.9, 136.11), and the tile on the floppy is the REFERENCE's.

`tools/os88wimp.py` is the host's spelling of 136.12.7's rule (the decoders'
own reference, the additive box filter, PiXEL's cube and plans, the shipped
tiles' mono rule). wimp verified six pictures against it by hand; this row
holds the guest to it every run:

    python3 tests/wallimp.py [vga|cga]

  vga  MartyPC VGA, the 1.44MB system disk (WALLIMP.O88 in SYSTEM\\), the wide
       page's Browse... -> P1.JPG then P2.PNG (host-made, 128x96, the same
       picture twice over): after each the toast says "Wallpaper set", the
       desktop around the panel is the reference tile in colour, and
       SYSTEM\\APPDATA\\DESKWALL.WAL read back off the floppy on the host is
       the reference's bytes then zeros out to WL_FMAX (136.4.1).
  cga  MartyPC CGA, the 360KB system disk with B: a scratch floppy carrying
       WALLIMP.O88 beside the pictures (the way util360.img carries it, D15):
       the same two imports through the compact page, judged on the 1bpp tile.

  then Esc mid-decode (vga): a large picture is picked, the import window is
  up, Esc is pressed a guest second in - the window goes, no toast says the
  wallpaper was set, the desktop and DESKWALL.WAL are still the PNG's tile.

RED ARMS (VERIFIED TO FAIL): WALLIMP_RED=ref compares with the reference of
the OTHER picture, so the byte compare and the desktop go red; WALLIMP_RED=esc
expects the Esc to change DESKWALL.WAL.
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

RED = os.environ.get("WALLIMP_RED", "")
ROOT = os.path.join(HERE, "..")
fails = []
T_IMPORT = 300.0        # GUEST seconds for one small picture on the XT


def check(name, ok, got=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


def reference(pic, out):
    """What tools/os88wimp.py makes of `pic`."""
    subprocess.check_call([sys.executable,
                           os.path.join(ROOT, "tools", "os88wimp.py"), pic,
                           "-o", out], stdout=subprocess.DEVNULL)
    return wallui.Wal(open(out, "rb").read())


def import_one(ui, face, pic, ref, other, least):
    nm = os.path.basename(pic)
    wallui.browse_pick(ui, nm, face)
    try:
        got = wallui.wait_toast_up(ui, "Wallpaper set", T_IMPORT)
    except Exception as e:                                  # noqa: BLE001
        got = "<%s>" % str(e).splitlines()[0][:70]
    check("   %s: the toast says 'Wallpaper set'" % nm,
          got == "Wallpaper set", got)
    ui.still()
    want = other if RED == "ref" else ref
    wallui.park(ui)
    c, bad, first, share = wallui.ground_check(ui, want)
    check("   the desktop is the reference tile (%d px, first miss %s)"
          % (c, first), bad == 0 and share >= least,
          "%d bad, first %s, share %.2f" % (bad, first, share))
    st = wallui.disk_state(ui)
    w = st["wal"]
    check("   DESKWALL.WAL's tile is os88wimp.py's, byte for byte (%d B)"
          % ref.size, w is not None and w[:ref.size] == want.raw,
          "%r vs %r" % (w and w[:24], want.raw[:24]))
    check("   ...padded with zeros to WL_FMAX (%d B)" % wallui.WL_FMAX,
          w is not None and len(w) == wallui.WL_FMAX and
          not any(w[ref.size:]), len(w or b""))
    # the toast's window waits out its toast and then goes (136.12.6 step 9)
    return st


def esc_leg(ui, face, pic, keep, st0):
    nm = os.path.basename(pic)
    before = ui.windows()
    wallui.browse_pick(ui, nm, face)
    n0 = len([w for w in before if w.visible])
    try:
        ui._wait(lambda: len([w for w in ui.windows() if w.visible]) > n0,
                 "the import window", 60.0)
        up = True
    except Exception:                                       # noqa: BLE001
        up = False
    check("5. %s: the import window is up" % nm, up)
    os88marty.guest_sleep(ui.m, 1.0)
    check("   ...and the decode is still running (no toast yet)",
          "set" not in ui.toast()[0].lower() or not ui.toast()[1],
          ui.toast())
    ui.m.key("Escape")
    try:
        ui._wait(lambda: len([w for w in ui.windows() if w.visible]) <= n0,
                 "the import window to go", 30.0)
        gone = True
    except Exception:                                       # noqa: BLE001
        gone = False
    check("   Esc: the import window goes", gone)
    os88marty.ui_done(ui.m)
    ui.still()
    wallui.park(ui)
    c, bad, first, share = wallui.ground_check(ui, keep)
    check("   the desktop is still the last tile (first miss %s)" % (first,),
          bad == 0 and share >= 0.03, "%d bad, first %s" % (bad, first))
    st = wallui.disk_state(ui)
    if RED == "esc":
        check("   (red arm) expects Esc to have changed DESKWALL.WAL",
              st["wal"] != st0["wal"])
    else:
        check("   DESKWALL.WAL is unchanged", st["wal"] == st0["wal"])


def run(arm, bd):
    jpg = wallui.make_jpg(os.path.join(bd, "P1.JPG"))
    png = wallui.make_png(os.path.join(bd, "P2.PNG"))
    r1 = reference(jpg, os.path.join(bd, "r1.wal"))
    r2 = reference(png, os.path.join(bd, "r2.wal"))
    check("0. the two references differ (the compare can tell them apart)",
          r1.mono != r2.mono and r1.colour != r2.colour)
    if arm == "vga":
        big = wallui.make_png(os.path.join(bd, "BIG.PNG"), 480, 360)
        bdisk = wallui.data_disk("wi" + arm, [jpg, png, big], size=1440)
        sysimg, machine, apps = "build/os8088.img", "os8088_xt_vga_144", bdisk
        least, face = 0.03, "wide"
    else:
        bdisk = wallui.data_disk("wi" + arm, [os.path.join(
            ROOT, "build", "wallimp.o88"), jpg, png])
        sysimg, machine, apps = "build/os8088-360.img", "os8088_5150_cga", \
            bdisk
        least, face = 0.2, "compact"
    img = os.path.join(bd, "sys-%s.img" % arm)
    shutil.copy(sysimg, img)
    print("== %s" % arm)
    with os88ui.boot(img, apps=apps, machine=machine, quick=True) as ui:
        ui.still()
        wallui.open_wide(ui) if face == "wide" else wallui.open_compact(ui)
        print("1. JPEG")
        st = import_one(ui, face, jpg, r1, r2, least)
        # the import window lingers with its toast: let it go before the next
        ui._wait(lambda: not ui.toast()[1], "the toast to go", 30.0)
        print("2. PNG")
        st = import_one(ui, face, png, r2, r1, least)
        if arm == "vga":
            esc_leg(ui, face, big, r2, st)
    os.remove(bdisk)


def main():
    arms = sys.argv[1:] or ["vga", "cga"]
    bd = os88marty._build.at("build/wallimp-%d" % os.getpid())
    os.makedirs(bd, exist_ok=True)
    try:
        for a in arms:
            run(a, bd)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
