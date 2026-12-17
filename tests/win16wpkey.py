#!/usr/bin/env python3
"""win16wpkey - WordPerfect 5.2 for Windows' input path: filtered PeekMessage,
a folded key's modifier and GetKeyState's state (SPEC.md 124.34.4.18-19,
docs/plans/WIN16-WPWIN-PLAN.md Q1, Q2 and Q7).

    python3 tests/win16wpkey.py            (row win16wpkey)
    python3 tests/win16wpkey.py --keep     leave the QEMU for a look

*As a user, every key I type reaches WordPerfect, its status bar follows the
caret, and Alt+F4 exits.* WPKEY.EXE (tests/win16/wpkey.c, `make
win16fixtures`) first checks PeekMessage's filters on messages it posts
itself: a WM_KEYDOWN filter is FALSE with only a WM_CHAR and a WM_KEYUP
waiting, a WM_KEYUP filter takes the key-up from behind the WM_CHAR, and a
window filter passes another window's message by. Then this script types:
'a' once WPKEY waits for a message - WPKEY is then busy for three seconds -
and Alt+F4 a second into that, so the BIOS holds the key and its shift
flags have let Alt go by the time WIN16 reads it. WPKEY must get
WM_SYSKEYDOWN VK_F4 with the Alt context bit, and GetKeyState(VK_MENU) must
answer down while GetAsyncKeyState(VK_MENU) answers up. Its MessageBox, read
off the program's stack, is "WPKEY OK" or names each check that failed.
"""
import argparse
import os
import shutil
import struct
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
os.chdir(ROOT)
from win16mines import QDrive, b                              # noqa: E402
import win16fpu as F                                          # noqa: E402

NAME = "WPKEY.EXE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(b(os.path.join("win16", NAME))):
        print("win16wpkey: SKIP - no build/win16/%s (`make win16fixtures`)" % NAME)
        return 77
    import os88ui
    import xmcheck
    bad = []
    work = tempfile.mkdtemp(prefix="w16k-")     # short: a QMP socket path
    try:
        bimg = os.path.join(work, "src.img")
        F.bdisk(bimg, 1440, [NAME])
        d = QDrive(work, bimg, a.keep)
        d.key = lambda n: d.hmp("sendkey %s" % {"Enter": "ret"}.get(n, n))
        ui = os88ui.UI(d, mouse=object(), sym=xmcheck.sym, verbose=False)
        S = F.pkg_syms()
        dw = F.open_b(d, ui, xmcheck.sym)
        st = {"step": 0, "t": 0}

        def gticks():
            # the guest's BIOS tick count (0040:006C, 18.2 a second)
            return struct.unpack("<I", d.read(0x46C, 4))[0]

        def pump(p):
            # 'a' once WPKEY waits in GetMessage; Alt+F4 (QEMU holds it
            # 100 ms) a guest second into the three-second wait 'a' starts
            if st["step"] == 0 and p.pb("w16_inget") == 1:
                d.hmp("sendkey a")
                st["step"], st["t"] = 1, gticks()
            elif st["step"] == 1 and gticks() - st["t"] > 18 \
                    and p.pb("w16_inprog") == 1:
                d.hmp("sendkey alt-f4")
                st["step"] = 2
            return False
        F.run_prog(d, ui, xmcheck.sym, S, dw, NAME, bad, "QEMU",
                   want={NAME: "WPKEY OK"}, pump=pump)
        if st["step"] != 2:
            bad.append("the keys were not all sent (step %d)" % st["step"])
        if not a.keep:
            d.p.close()
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        else:
            print("win16wpkey: kept %s" % work)
    for m in bad:
        print("FAIL " + m)
    print("win16wpkey: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
