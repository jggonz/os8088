#!/usr/bin/env python3
"""win16wpdisc - the discard sweep reads a program's resource block in the
program's own resource table (SPEC.md 124.34.4.22, WIN16-WPWIN-PLAN U10).

    python3 tests/win16wpdisc.py            (row win16wpdisc)
    python3 tests/win16wpdisc.py --keep     leave the QEMU for a look

*As a user, WordPerfect's Tools menu does not close WordPerfect.* Its pick
started the Speller, and while that task loaded with the heap full WIN16 read
WordPerfect's cached resource blocks through the half-made table of the task
being loaded (kern_mega: `WPWIN 0D`). WPDISC.EXE (tests/win16/wpdisc.c, `make
win16fixtures`) makes the same wrong table current the other way WIN16 has:
it fills the global heap but for one 8 KB hole, has WIN16 cache its menu's
4.7 KB resource block in it, and asks WPDISCD.DLL for a string, whose 4 KB
block fits only once the menu's block is discarded - while the LIBRARY's
table is the current one. Its MessageBox, read off the program's stack, is
"WPDISC OK" or names each check that failed (the old WIN16: "dllstr").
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

NAME = "WPDISC.EXE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wpdisc: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16m-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME, "WPDISCD.DLL"])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        F.run_prog(d, ui, xmcheck.sym, S, dw, NAME, bad, "QEMU",
                   want={NAME: "WPDISC OK"})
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
        print("win16wpdisc: WPDISC's checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
