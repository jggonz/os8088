#!/usr/bin/env python3
"""win16skihole - a child inside a WS_CLIPCHILDREN window is a hole in the
window's DC (SPEC.md 124.35.1, docs/plans/WIN16-SKIFREE-PLAN.md wall 1).

    python3 tests/win16skihole.py            (row win16skihole)
    python3 tests/win16skihole.py --keep     leave the QEMU for a look

SKIHOLE.EXE (tests/win16/skihole.c, `make win16fixtures`) shows two
WS_CLIPCHILDREN windows one at a time, SKIHOLEA (a CS_OWNDC class) and then,
on Enter, SKIHOLEB (the shared DC), each with a white child framed in black
in the middle of its client. Outside WM_PAINT and through GetDC it draws each
over: PatBlt BLACKNESS on the whole client, a BitBlt of a black bitmap, a
TextOut and a LineTo across the child. On Windows the children stay white.
The row reads the screen: in each window, the child's inside is white and
the client around it black.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
os.chdir(ROOT)
from win16mines import QDrive, b                              # noqa: E402
import win16fpu as F                                          # noqa: E402
import shot                                                   # noqa: E402

NAME = "SKIHOLE.EXE"


def look(d, work):
    ppm = os.path.join(work, "look.ppm")
    subprocess.run([sys.executable, "tools/qmp.py", d.sock,
                    'screendump "%s"' % ppm], check=True,
                   capture_output=True)
    w, h, pix = shot.read_ppm(ppm)
    return w, pix


def count(px, w, x0, y0, x1, y1):
    """(dark, light) pixels of the box x0..x1, y0..y1"""
    n = m = 0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            o = (y * w + x) * 3
            if px[o] + px[o + 1] + px[o + 2] < 300:
                n += 1
            else:
                m += 1
    return n, m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16skihole: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16h-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        p = F.Prog(d, ui, xmcheck.sym, S, NAME)
        p.launch(dw)

        def win(t):
            for w in ui.windows():
                if w.title == t and w.visible:
                    return w
            return None
        for i, t in enumerate(("SKIHOLEA DRAWN", "SKIHOLEB DRAWN")):
            if i:
                d.key("Enter")              # SKIHOLEA closes, SKIHOLEB opens
            d.wait(lambda: win(t) is not None, 300,
                   "%s's title after it drew over itself" % t[:8])
            d.idle(3.0)
            w, pix = look(d, work)
            wd = win(t)
            cl, ct, cr, cb = wd.content
            # the child: client 80,40 80x60, framed; its inside 4 in
            n, m = count(pix, w, cl + 84, ct + 44, cl + 155, ct + 95)
            print("%s: the child's inside: %d dark of %d" % (t, n, n + m))
            if n > 20:
                bad.append("%s: %d dark pixels inside the child - the parent's "
                           "drawing went over it" % (t, n))
            # the parent's client around it, left of the child
            n, m = count(pix, w, cl + 8, ct + 8, cl + 70, ct + 30)
            print("%s: the client beside it: %d dark of %d" % (t, n, n + m))
            if m > 20:
                bad.append("%s: the parent's client was not drawn black (%d "
                           "light)" % (t, m))
        if not a.keep:
            d.p.close()
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        else:
            print("kept: %s (QMP %s)" % (work, os.path.join(work, "qmp.sock")))
    for f in bad:
        print("FAIL: " + f)
    if not bad:
        print("win16skihole: both children stayed white under their "
              "parents' PatBlt, BitBlt, TextOut and LineTo")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
