#!/usr/bin/env python3
"""Do the packages that ADOPTED SPEC.md 39.16.4.4 draw colour on the colour
half of a straddle, a legible face on the mono half, and their own mono face
once wholly on the mono card?

    make && python3 tests/dispcolseam.py              # the row: three packages
    python3 tests/dispcolseam.py --all                # every adopter in TABLE
    python3 tests/dispcolseam.py --shots DIR          # ...and keep the pictures

A 4.77 MHz XT with a VGA and a Hercules, the desktop extended RIGHT. Each
package is launched on the VGA, dragged so the seam cuts its window, then
dragged wholly onto the Hercules. The adoption is `OS88_WM_DISPLAY`
(apps/os88api.inc): the cell's CF folded into DH, DL left alone.

THREE FACTS A LEG, and each one is what a different way of getting it wrong
breaks:

  colour   the VGA part of the straddling window holds COLOURED pixels. A
           package that dropped the CF (or a kernel that stopped setting it)
           draws its mono face there, which is black and white - so this is
           the leg that goes red when the adoption is taken out.
  legible  the Hercules part holds both black and white: the kernel's
           reduction (39.4) drew the colour face there, and a planar blit
           refused across the seam fell back to a path that draws (Gorillas'
           BLIT4 band, 5.4.3.2's probe).
  depth    the package's OWN depth byte: 4 across the seam, 1 wholly on the
           Hercules (CF = 0 there, so the macro leaves the cell's DH - the
           wholly-on-mono face is the one it always had). Where the package
           keys METRICS on the kind, that metric must equal its wholly-on-
           Hercules value: DL is still the restrictive display's
           (39.16.4.2), and only the depth moved.

The pictures are captured off MartyPC's two framebuffers. **ITS HERCULES
RASTER STARTS 16 PX INTO THE CARD'S ROW** - a frame at local x 15 reads at
-1 - so the mono part is measured 16 px left of where the window manager
put it, and the seam column a picture shows blank is that, not a lost cell.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import os88build                                            # noqa: E402
import os88fixture                                          # noqa: E402
import os88marty                                            # noqa: E402
import os88sym                                              # noqa: E402
import os88ui                                               # noqa: E402
import dispapps                                             # noqa: E402
import dispcp                                               # noqa: E402
from os88geom import VID_CTX_SZ, VID_CTX_VX, VID_CTX_VY     # noqa: E402

S = os88sym.linear
MACHINE = "os8088_xt_vga_herc"
HX = 16             # MartyPC's Hercules raster offset (the docstring)
MIN_COLOUR = 100    # coloured px on the VGA part: a colour face has thousands
MIN_INK = 500       # black AND white px on the Hercules part

# package file, app (its apps/ dir), depth byte, metric word kept by DL (or
# None). The ROW is the first three: the kind-keyed metric record (Arkanoid),
# the planar blit refused at the seam with a BLIT4 fallback (Gorillas), and
# an os88ui includer with its own palette (Tracker). --all is the survey.
TABLE = [
    ("ARKANOID.O88", "arkanoid", "ark_bpp", "ark_bw"),
    ("GORILLAS.O88", "gorillas", "gr_depth", None),
    ("TRACKER.O88", "tracker", "tw_bpp", None),
    ("PACMAN.O88", "pacman", "pm_bpp", None),
    ("TANK.O88", "tank", "tk_vidk", None),
    ("CYCLONE.O88", "cyclone", None, None),
    ("WIREBALL.O88", "wireball", None, None),
    ("MODPLUG.O88", "modplug", None, None),
    ("CDRACK.O88", "cdrack", None, None),
    ("INPUTCHK.O88", "inputchk", None, None),
]
ROW = 3
for _a in ("ark_bpp", "gr_depth", "tw_bpp", "pm_bpp", "tk_vidk"):
    dispapps.BYTES.add(_a)


def guest(m, secs):
    """Run SECS of GUEST time - a repaint after a drag is guest work."""
    c0 = m.status()["cycles"]
    while (m.status()["cycles"] - c0) / os88marty.GUEST_HZ < secs:
        time.sleep(0.05)


def counts(img, x0, y0, x1, y1):
    """(coloured, black, white) pixels of IMG inside the rect, clipped."""
    W, H = img.size
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return 0, 0, 0
    col = blk = wht = 0
    for r, g, b in img.crop((x0, y0, x1, y1)).getdata():
        if max(r, g, b) - min(r, g, b) > 40:
            col += 1
        s = r + g + b
        if s < 120:
            blk += 1
        elif s > 600:
            wht += 1
    return col, blk, wht


def depth(m, app, names):
    """NAMES out of the newest package window's bss (the Disk window is the
    kernel's, so the newest package is the one under test)."""
    last, i = None, 0
    while True:
        p = dispapps.pkg_seg(m, i)
        if p is None:
            break
        last, i = p, i + 1
    return dispapps.words(m, last[1], app, names) if last else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--shots", default=None)
    a = ap.parse_args()
    rows = TABLE if a.all else TABLE[:ROW]
    from PIL import Image
    pk = ["build/%s.o88" % app for f, app, _, _ in rows]
    os88fixture.need(*pk)
    disk = os.path.join(tempfile.gettempdir(), "dispcolseam-%d.img" % os.getpid())
    r = subprocess.run([sys.executable, "tools/os88disk.py", "-o", disk,
                        "--size", "360"] + [os88build.at(p) for p in pk],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit("dispcolseam: the fixture disk: " + r.stdout + r.stderr)
    bad = []
    try:
        with os88ui.boot(os88build.at("build/os8088-360.img"), apps=disk,
                         machine=MACHINE, quick=True) as ui:
            m, mo = ui.m, ui.mo
            cards = {c["idx"]: c for c in m.cards()}
            vga = [i for i, c in cards.items() if c["type"] == "vga"][0]
            mono = [i for i in cards if i != vga][0]
            dispcp.open_panel(m, mo, S, os88marty.settle)
            dispcp.set_mode(m, mo, S, os88marty.settle, "right")
            dispcp.close_panel(m, mo, S, os88marty.settle)
            ctx = m.read(S("vid_ctx"), 2 * VID_CTX_SZ)
            seam = int.from_bytes(ctx[VID_CTX_SZ + VID_CTX_VX:][:2], "little")
            vy = int.from_bytes(ctx[VID_CTX_SZ + VID_CTX_VY:][:2], "little",
                                signed=True)
            print("   seam at x=%d, the Hercules' y origin %d" % (seam, vy))
            ui.move_window(ui.open_drive("B"), 8, 300)
            for f, app, dvar, metric in rows:
                before = {w.i for w in ui.windows()}
                ui.open(f, win=ui.disk_window())
                guest(m, 3)
                new = [w for w in ui.windows() if w.i not in before]
                if not new:
                    bad.append("%s: no window" % f)
                    continue
                w = new[-1]
                names = [n for n in (dvar, metric) if n]
                seen = {}
                for leg, x in (("straddle", seam - w.w // 2),
                               ("mono", seam + 16)):
                    try:
                        ui.move_window(w, x, max(w.y, 30))
                    except os88ui.UIError as e:
                        # a landing the window manager adjusted (wm_land_fit)
                        # is fine: what is asserted is where it IS
                        print("      (%s)" % str(e).split(".")[0])
                    guest(m, 4)
                    w = [o for o in ui.windows() if o.i == w.i][0]
                    imgs = {}
                    for c in (vga, mono):
                        fw, fh, fb = m.fbuf(card=c)
                        imgs[c] = Image.frombytes("RGB", (fw, fh), fb)
                        if a.shots:
                            imgs[c].save(os.path.join(
                                a.shots, "%s-%s-card%d.png" % (app, leg, c)))
                    cv = counts(imgs[vga], w.x, w.y, min(w.x + w.w, seam),
                                w.y + w.h)
                    cm = counts(imgs[mono], w.x - seam - HX, w.y - vy,
                                w.x + w.w - seam - HX, w.y + w.h - vy)
                    d = depth(m, app, names) if names else {}
                    seen[leg] = d
                    print("   %-12s %-8s at (%d,%d) %dx%d  VGA part %5d coloured"
                          "  mono part %5d black %5d white  %s"
                          % (f, leg, w.x, w.y, w.w, w.h, cv[0], cm[1], cm[2],
                             d or ""))
                    if leg == "straddle":
                        if w.x >= seam or w.x + w.w <= seam:
                            bad.append("%s: did not straddle" % f)
                        if cv[0] < MIN_COLOUR:
                            bad.append("%s straddling: %d coloured px on the "
                                       "VGA part - the mono face" % (f, cv[0]))
                        if dvar and d and d[dvar] < 4:
                            bad.append("%s straddling: %s = %d, not colour"
                                       % (f, dvar, d[dvar]))
                    else:
                        if w.x < seam:
                            bad.append("%s: not wholly on the Hercules" % f)
                        if dvar and d and d[dvar] != 1:
                            bad.append("%s on the Hercules: %s = %d, not 1"
                                       % (f, dvar, d[dvar]))
                    if cm[1] < MIN_INK or cm[2] < MIN_INK:
                        bad.append("%s %s: the mono part is not legible "
                                   "(%d black, %d white)"
                                   % (f, leg, cm[1], cm[2]))
                if metric and seen.get("straddle") and seen.get("mono") and \
                        seen["straddle"][metric] != seen["mono"][metric]:
                    bad.append("%s: %s = %d straddling but %d on the Hercules "
                               "- the kind moved with the depth"
                               % (f, metric, seen["straddle"][metric],
                                  seen["mono"][metric]))
                ui.close(w)
                guest(m, 2)
    finally:
        if os.path.exists(disk):
            os.remove(disk)
    if bad:
        print("FAIL:\n   " + "\n   ".join(bad))
        return 1
    print("PASS: %d package(s) colour across the seam, legible on the mono "
          "half, mono wholly on it" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
