#!/usr/bin/env python3
"""win16wptask - cross-task focus and MessageBox as WordPerfect 5.2 for
Windows needs them (SPEC.md 124.34.5, docs/plans/WIN16-WPWIN-PLAN.md).

    python3 tests/win16wptask.py            (row win16wptask)
    python3 tests/win16wptask.py --keep     leave the QEMU for a look

*As a user, WordPerfect's second task shows its window and its message boxes
open on it.* WPTASK.EXE (tests/win16/wptask.c, `make win16fixtures`) starts
WPTASKB.EXE, which shows its own window and finds GetFocus and
GetActiveWindow its own at once; WPTASK checks the same system-wide, takes
them back and puts up a MessageBox with a long line and a caption while WPTASKB
brings its window over it. The row presses Enter, which closes the box only when
a key goes to a modal dialog that has the focus.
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

NAME = "WPTASK.EXE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wptask: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16m-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME, "WPTASKB.EXE"])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        F.run_prog(d, ui, xmcheck.sym, S, dw, NAME, bad, "QEMU",
                   want={NAME: "WPTASK OK\nThis second line is made long on purpose: the box has to be wide enough for it and still on the screen."})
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
        print("win16wptask: WPUSR's checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
