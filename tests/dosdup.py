#!/usr/bin/env python3
"""AH=45h/46h duplicate a handle, and the copy shares the file (SPEC.md
96.11.13).

dBase, WordPerfect and a C runtime's commit() duplicate a handle and close
the copy, because the close writes the directory entry while the original
stays open. Both calls were `.bad`, so the commit failed.

`tests/dostrap/dupfh.asm` needs no reference value: it writes through a copy
and checks the original's pointer moved, closes the copy and checks a fresh
open sees the bytes, dups stdout, forces an open handle onto the file with
46h, reads the whole file back and checks a closed handle is refused with 6.
IBM DOS 3.30 prints ten OK lines; that is the table below, measured.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import os88marty                                               # noqa: E402
import os88ui                                                  # noqa: E402

SYS = "build/os8088-360.img"
GATE = "build/dosdup360.img"

WANT = ["CR", "D1", "P1", "C1", "SZ", "W1", "D2", "F1", "RD", "E6"]
ROW = re.compile(r"\b(CR|D1|P1|C1|SZ|W1|D2|F1|RD|E6)=([0-9A-F]+) (OK|BAD)")


def fail(msg):
    print("dosdup: FAIL: %s" % msg)
    sys.exit(1)


def main():
    for p in (SYS, GATE):
        if not os.path.exists(p):
            fail("%s is missing - `make doscom` builds the gate disks" % p)

    with os88ui.boot(SYS, apps=GATE, quick=True) as ui:
        m = ui.m
        if not ui.path("B:/DUPFH.COM"):
            fail("double-clicking DUPFH.COM opened no window")
        rows = []

        def ready(_m):
            rows[:] = m.screen() or []
            return any("DUPFH READY" in r for r in rows)
        try:
            os88marty.until(m, ready, "DUPFH READY", poll=0.05, limit=120)
        except os88marty.MartyError:
            fail("the program never finished; the last text screen was %r"
                 % ([r.rstrip() for r in rows if r.strip()][:14],))
        print("dosdup: the bracket's text screen:")
        for r in rows:
            if r.strip():
                print("      | %s" % r.rstrip())

    got = [ROW.search(r) for r in rows]
    got = [g.groups() for g in got if g]
    if [g[0] for g in got] != WANT:
        fail("the probe printed %r and IBM DOS 3.30 prints %r"
             % ([g[0] for g in got], WANT))
    why = {
        "CR": "AH=3Ch/40h could not make and write the scratch file",
        "D1": "AH=45h refused, or the copy would not write",
        "P1": "the original's pointer did not move with the copy's write - "
              "the copy is a second file, not an alias",
        "C1": "closing the copy failed",
        "SZ": "a fresh open does not see the bytes after the copy's close - "
              "it did not commit",
        "W1": "the original no longer writes after its copy closed",
        "D2": "AH=45h of stdout did not give a handle that prints",
        "F1": "AH=46h did not force the open handle onto the file",
        "RD": "the file read back is not ABCDEFGHI - the copy did not keep the file once the original closed",
        "E6": "AH=45h of a closed handle was not refused with 6",
    }
    for name, val, verdict in got:
        if verdict != "OK":
            fail("%s=%s: %s" % (name, val, why[name]))
        print("dosdup: ok  - %s=%s" % (name, val))
    print("dosdup: PASS")


if __name__ == "__main__":
    main()
