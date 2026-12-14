#!/usr/bin/env python3
"""win16wpmbox - a system-modal MessageBox stays in front, whole, as Windows
3.1 kept it (SPEC.md 124.34.6, docs/plans/WIN16-WPWIN-PLAN.md).

    python3 tests/win16wpmbox.py            (row win16wpmbox)
    python3 tests/win16wpmbox.py --keep     leave the QEMU for a look

*As a user, WordPerfect's error box shows its text and its OK button, over
the program's own windows.* WPMBOX.EXE (tests/win16/wpmbox.c, `make
win16fixtures`) is the frame: it brings its window to the front on a timer.
It starts WPMBOXB.EXE (wpmboxb.c), a second task that sets a WH_MSGFILTER
hook and puts up MessageBox(NULL, a long text, "Error", MB_SYSTEMMODAL |
MB_ICONHAND). After the frame has come to the front a few times:
  - the box is the frontmost window (it was under the frame and the splash:
    only its stop icon showed);
  - its text is on the screen to the right edge of the widest line - the
    text control wraps where the box measured it, so no word of the widest
    line moves to a line the box has no room for;
  - its OK button is drawn (ink in the button row);
  - Enter closes the box, and both programs end.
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

NAME = "WPMBOX.EXE"
ICONX = 68          # w16dlg.inc W16D_MBTX: the text's left beside an icon
MARGIN = 16         # W16D_MBM: the margin right of the text and above it
LINE = 16           # one text line's rows


def ink(px, w, x, y):
    o = (y * w + x) * 3
    return px[o] + px[o + 1] + px[o + 2] < 300


def look(d, work):
    """the screen: (w, rgb bytes)"""
    ppm = os.path.join(work, "look.ppm")
    subprocess.run([sys.executable, "tools/qmp.py", d.sock,
                    'screendump "%s"' % ppm], check=True,
                   capture_output=True)
    w, h, pix = shot.read_ppm(ppm)
    return w, pix


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))) or \
            not os.path.exists(b(os.path.join("win16", "WPMBOXB.EXE"))):
        print("win16wpmbox: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16b-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME, "WPMBOXB.EXE"])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        p = F.Prog(d, ui, xmcheck.sym, S, NAME)
        p.launch(dw)

        def box():
            for w in ui.windows():
                if w.title == "Error" and w.visible:
                    return w
            return None
        d.wait(lambda: box() is not None, 300, "the error box")
        d.idle(6.0)                     # the frame's timer fires about 20 times
        bw = box()
        if bw is None:
            bad.append("the error box is gone before Enter")
        else:
            front = ui.front()
            if front is None or front.i != bw.i:
                bad.append("the error box is not in front: %r is" %
                           (getattr(front, "title", None),))
            w, pix = look(d, work)
            cl, ct, cr, cb = bw.content
            # the text: the first line is the widest the box measured, so its
            # ink must reach the text control's right edge (cr - MARGIN)
            # within a few pixels; one word short of it (16+ pixels) is the
            # control wrapping where the box did not
            band = range(ct + MARGIN, ct + MARGIN + LINE - 2)
            xs = [x for y in band for x in range(cl + ICONX, cr)
                  if ink(pix, w, x, y)]
            if not xs:
                bad.append("no text in the box's first line")
            elif max(xs) < cr - MARGIN - 8:
                bad.append("the first line ends %d pixels short of the text "
                           "control's edge: the text wrapped narrower than "
                           "the box measured" % (cr - MARGIN - max(xs)))
            # three lines of text, each a few rows of ink
            rows = sum(1 for y in range(ct + MARGIN, ct + MARGIN + 3 * LINE)
                       if any(ink(pix, w, x, y)
                              for x in range(cl + ICONX, cr - MARGIN)))
            if rows < 24:
                bad.append("only %d rows of text ink in the box" % rows)
            # the OK button: its frame is ink in a row near the bottom
            cx = (cl + cr) // 2
            btn = sum(1 for y in range(cb - 44, cb - 6)
                      for x in range(cx - 20, cx + 20) if ink(pix, w, x, y))
            if btn < 120:
                bad.append("no OK button in the box's button row (%d ink)" % btn)
            print("box %r at %d,%d %dx%d: first line to x=%s of %d, %d text "
                  "rows, %d button ink" % (bw.title, bw.x, bw.y, bw.w, bw.h,
                                           max(xs) if xs else None,
                                           cr - MARGIN, rows, btn))
        # a press on the frame is dropped while the box is up: the frame's
        # WM_LBUTTONDOWN would retitle it, and the box stays in front
        fr = [w for w in ui.windows() if w.title.startswith("WPMBOX")
              and w.visible and w.title != "WPMBOXB"]
        if bw is not None and fr:
            f = fr[0]
            px_, py_ = f.x + f.w - 12, f.y + f.h - 12      # past the box
            d.click(px_, py_)
            d.idle(3.0)
            titles = [w.title for w in ui.windows() if w.visible]
            if "WPMBOX CLICK" in titles:
                bad.append("a press on the frame reached it under the box")
            front = ui.front()
            if front is None or front.title != "Error":
                bad.append("the box is not in front after a click on the frame")
        d.key("Enter")
        d.wait(lambda: box() is None, 60, "Enter to close the box")
        d.idle(2.0)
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
        print("win16wpmbox: the system-modal box stayed in front, whole")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
