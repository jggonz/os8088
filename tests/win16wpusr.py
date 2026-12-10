#!/usr/bin/env python3
"""win16wpusr - the USER, KEYBOARD, KERNEL and spooler calls WordPerfect 5.2
for Windows imports (SPEC.md 124.34.3, docs/plans/WIN16-WPWIN-PLAN.md).

    python3 tests/win16wpusr.py            (row win16wpusr)
    python3 tests/win16wpusr.py --keep     leave the QEMU for a look

*As a user, WordPerfect and its DLLs bind SetParent, UnregisterClass,
ToAscii and the spooler instead of missing-import stubs.*

WPUSR.EXE (tests/win16/wpusr.c, `make win16fixtures`) calls each function and
checks its answer: GetSysModalWindow, IsCharLower, GetMenuCheckMarkDimensions,
SetMenuItemBitmaps, ToAscii (Shift, Caps Lock, Ctrl, punctuation, keypad,
function keys), LocalFlags, FindAtom, GetAtomHandle, UnregisterClass (busy,
free, again), SetParent (old parent, loop, self, NULL, top-level) and the
spooler's SP_ERROR / IDCANCEL answers. Its MessageBox, read off the program's
stack, is "WPUSR OK" or names each check that failed.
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

NAME = "WPUSR.EXE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wpusr: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16m-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        F.run_prog(d, ui, xmcheck.sym, S, dw, NAME, bad, "QEMU",
                   want={NAME: "WPUSR OK"})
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
        print("win16wpusr: WPUSR's checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
