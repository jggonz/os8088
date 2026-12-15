#!/usr/bin/env python3
"""win16wpctl - the controls of WordPerfect 5.2's Open File dialog and document
window draw as Windows 3.1 drew them (SPEC.md 124.34.7, docs/plans/
WIN16-WPWIN-PLAN.md QA run Q4-Q6).

    python3 tests/win16wpctl.py            (row win16wpctl)
    python3 tests/win16wpctl.py --keep     leave the QEMU for a look

WPCTL.EXE (tests/win16/wpctl.c, `make win16fixtures`) is one WS_CLIPCHILDREN
window with an EDIT whose text is all selected and has the focus, two
LISTBOXes with WS_VSCROLL and more items than show, and a child window with
WS_VSCROLL and WS_CLIPCHILDREN, a STATIC child, and TextOut lines far wider
than it. The row reads the screen:
  - the edit's selection is inverted text: a dark block with light glyphs in it
    (Q4);
  - the gap between the two list boxes is empty - a list box draws ONE scroll
    bar, inside its own client, not a second one beside it (Q5);
  - the document window's scroll bar track has no text over it, its text is
    cut at the bar, and its STATIC child's corners are clean (Q6).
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

NAME = "WPCTL.EXE"


def dark(px, w, x, y):
    o = (y * w + x) * 3
    return px[o] + px[o + 1] + px[o + 2] < 300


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
            if dark(px, w, x, y):
                n += 1
            else:
                m += 1
    return n, m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wpctl: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16c-")     # short: a QMP socket path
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

        def win():
            for w in ui.windows():
                if w.title == "WPCTL" and w.visible:
                    return w
            return None
        d.wait(lambda: win() is not None, 300, "the WPCTL window")
        d.idle(4.0)
        wd = win()
        w, pix = look(d, work)
        cl, ct, cr, cb = wd.content
        # Q4: the edit (client 8,8 200x24, border 1) - the selection is a dark
        # block (all of "SELECTED") with the glyphs lit in it
        n, m = count(pix, w, cl + 8 + 8, ct + 8 + 6, cl + 8 + 60, ct + 8 + 17)
        tot = n + m
        print("edit selection: %d dark, %d light of %d" % (n, m, tot))
        if n * 10 < tot * 4:
            bad.append("Q4: the edit's selection is not a dark block (%d of "
                       "%d dark)" % (n, tot))
        if m * 100 < tot * 8:
            bad.append("Q4: no lit glyphs in the selection (%d of %d light): "
                       "a solid block, not inverted text" % (m, tot))
        # Q5: the 12 pixels between the two list boxes (x 108..128, y 44..140)
        n, m = count(pix, w, cl + 8 + 103, ct + 44 + 6, cl + 8 + 115,
                     ct + 44 + 90)
        print("list gap: %d dark" % n)
        if n > 4:
            bad.append("Q5: %d dark pixels between the list boxes - a second "
                       "scroll bar beside the first one's" % n)
        # Q6: the document window (client 8,150 200x110, border 1, bar 17 wide
        # at its right inside the border); its track has no text over it
        bx1 = cl + 8 + 200 - 2
        n, m = count(pix, w, bx1 - 13, ct + 150 + 42, bx1 - 3, ct + 150 + 80)
        print("document bar track: %d dark" % n)
        if n > 8:
            bad.append("Q6: %d dark pixels on the document's scroll bar track: "
                       "its text is painted over the bar" % n)
        n, m = count(pix, w, cl + 8 + 4, ct + 150 + 4, bx1 - 19, ct + 150 + 50)
        if n < 100:
            bad.append("Q6: the document's text is not drawn (%d dark)" % n)
        # ...and the STATIC child's (client 20,60 40x16) left edge columns
        n, m = count(pix, w, cl + 8 + 1 + 20, ct + 150 + 1 + 61,
                     cl + 8 + 1 + 21, ct + 150 + 1 + 74)
        print("static child edge: %d dark" % n)
        if n > 2:
            bad.append("Q6: %d dark pixels on the child's edge: the parent's "
                       "text is painted over it" % n)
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
        print("win16wpctl: edit selection inverted, one scroll bar per list, "
              "document text clipped at its bar")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
