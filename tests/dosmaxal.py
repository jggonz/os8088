#!/usr/bin/env python3
"""An .EXE's block is what its header asks for (SPEC.md 96.8.4).

IBM DOS 3.30's SORT.EXE declares MINALLOC = MAXALLOC = 1 and asks AH=48h for
64KB as its first act. os8088's DOS gave every .EXE the whole arena, so the
48h found nothing free and SORT printed `Insufficient memory` with 467KB in
the window.

`tests/dostrap/maxal.asm` is that header built by hand (MINALLOC = MAXALLOC =
40h): it asks 48h for 64KB, and reads PSP:0002 to check its block was cut to
a few hundred paragraphs. IBM DOS 3.30 prints two OK lines, measured. With
`dos_exe_fit` left 0 both read BAD.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import os88marty                                               # noqa: E402
import os88ui                                                  # noqa: E402

SYS = "build/os8088-360.img"
GATE = "build/dosmaxal360.img"

WANT = ["AL", "TP"]
ROW = re.compile(r"\b(AL|TP)=([0-9A-F]+) (OK|BAD)")


def fail(msg):
    print("dosmaxal: FAIL: %s" % msg)
    sys.exit(1)


def main():
    for p in (SYS, GATE):
        if not os.path.exists(p):
            fail("%s is missing - `make doscom` builds the gate disks" % p)

    with os88ui.boot(SYS, apps=GATE, quick=True) as ui:
        m = ui.m
        if not ui.path("B:/MAXAL.EXE"):
            fail("double-clicking MAXAL.EXE opened no window")
        rows = []

        def ready(_m):
            rows[:] = m.screen() or []
            return any("MAXAL READY" in r for r in rows)
        try:
            os88marty.until(m, ready, "MAXAL READY", poll=0.05, limit=120)
        except os88marty.MartyError:
            fail("the program never finished; the last text screen was %r"
                 % ([r.rstrip() for r in rows if r.strip()][:14],))
        print("dosmaxal: the bracket's text screen:")
        for r in rows:
            if r.strip():
                print("      | %s" % r.rstrip())

    got = [ROW.search(r) for r in rows]
    got = [g.groups() for g in got if g]
    if [g[0] for g in got] != WANT:
        fail("the probe printed %r and IBM DOS 3.30 prints %r"
             % ([g[0] for g in got], WANT))
    why = {
        "AL": "AH=48h for 64KB failed beside a MAXALLOC=40h program - its "
              "block was not cut to the header (SPEC.md 96.8.4)",
        "TP": "PSP:0002 is the whole arena above the PSP, not PSP + image "
              "+ MAXALLOC",
    }
    for name, val, verdict in got:
        if verdict != "OK":
            fail("%s=%s: %s" % (name, val, why[name]))
        print("dosmaxal: ok  - %s=%s" % (name, val))
    print("dosmaxal: PASS")


if __name__ == "__main__":
    main()
