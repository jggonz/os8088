#!/usr/bin/env python3
"""win16skioem - GetStockObject(OEM_FIXED_FONT) is Terminal (SPEC.md 124.35.2,
docs/plans/WIN16-SKIFREE-PLAN.md wall 2).

    python3 tests/win16skioem.py            (row win16skioem)
    python3 tests/win16skioem.py --keep     leave the QEMU for a look

SKIOEM.EXE (tests/win16/skioem.c, `make win16fixtures`) selects the stock
OEM_FIXED_FONT and puts GDI's answers in its title: tmHeight,
tmAveCharWidth, tmCharSet, tmPitchAndFamily, the extent of eight characters
and GetTextFace. Windows 3.1 on VGA answers "12 8 255 48 64 Terminal"; WIN16
answered the System font's "16 7 0 33 ... System". The row reads
the title and checks it against the display's Terminal (8 x 8 on EGA,
Hercules and CGA).
"""
import argparse
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
os.chdir(ROOT)
from win16mines import QDrive, b                              # noqa: E402
import win16fpu as F                                          # noqa: E402

NAME = "SKIOEM.EXE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16skioem: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16o-")     # short: a QMP socket path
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
        title = []

        def seen():
            for t in ui.titles():
                if t[:1].isdigit():
                    title[:] = [t]
                    return True
            return False
        d.wait(seen, 300, "SKIOEM's title")
        t = title[0]
        print("title: %r" % t)
        want = "12 8 255 48 64 Terminal"    # VGA, QEMU's display
        if t != want:
            bad.append("the title is %r, not Windows 3.1's %r" % (t, want))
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
        print("win16skioem: OEM_FIXED_FONT is Terminal, 8 x 12, OEM_CHARSET")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
