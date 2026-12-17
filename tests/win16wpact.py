#!/usr/bin/env python3
"""win16wpact - the window a cancelled message box leaves active, and the
focus (SPEC.md 124.34.4.20, docs/plans/WIN16-WPWIN-PLAN.md Q9).

    python3 tests/win16wpact.py            (row win16wpact)
    python3 tests/win16wpact.py --keep     leave the QEMU for a look

*As a user, when I cancel WordPerfect's "Save changes?" box, my next keys
go into the document.* WPACT.EXE (tests/win16/wpact.c, `make
win16fixtures`) puts up four boxes with the focus in its edit control,
each cancelled by a timer the box's own loop runs: two over a frame the
program disabled itself (enabled after the box returns, then before the box
ends: WordPerfect's way), one over a frame MessageBox disables, and an
MB_TASKMODAL one with no owner. After each its frame must be the active
window again, and after the last three the focus back in the edit control,
as on Windows 3.1. Its last MessageBox, read off the program's stack, is
"WPACT OK" or names each check that failed. No keys are typed until then.
"""
import argparse
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
os.chdir(ROOT)
from win16mines import QDrive, b                              # noqa: E402
import win16fpu as F                                          # noqa: E402

NAME = "WPACT.EXE"
FINAL = re.compile(r"WPACT OK|( (act|foc|nobox)[0-9])+")


def final_box(orig):
    """Prog.waiting_msgbox, passing over the "Save changes?" boxes WPACT's
    timer cancels: only the last box's text - WPACT OK, or the checks that
    failed - ends the wait. A read taken while a box comes or goes is
    neither, and the wait goes on."""
    def wm(self, row):
        if not orig(self, row):
            return False
        return self.pb("w16_state") in (F.W16S_REFUSED, F.W16S_ENDED) \
            or FINAL.fullmatch(self.msgtext()) is not None
    return wm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wpact: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16a-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        F.Prog.waiting_msgbox = final_box(F.Prog.waiting_msgbox)
        F.run_prog(d, ui, xmcheck.sym, S, dw, NAME, bad, "QEMU",
                   want={NAME: "WPACT OK"})
        if not a.keep:
            d.p.close()
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        else:
            print("win16wpact: kept %s" % work)
    for m in bad:
        print("FAIL " + m)
    print("win16wpact: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
