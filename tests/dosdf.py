#!/usr/bin/env python3
"""INT 21h runs FORWARDS whatever the caller's DF (SPEC.md 96.7.2.3).

Lotus 1-2-3 Release 2's loader calls `AH=4Eh` on `123.cnf` with the
direction flag SET. A real DOS clears DF at its own entry; this one did not,
so the name parser's `lodsb`/`stosb` ran backwards, built a name out of the
bytes below the program's string, and answered 18 for a file that was on the
disk. 1-2-3 then ran without its configuration file.

`tests/dostrap/dfflag.asm` needs no reference value: it looks for ITSELF by a
lower-case name, with DF set before each call, and checks that DF is still
set when each call comes back (the program's flags are its own). IBM DOS
3.30 prints three OK lines; that is the table below, measured.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import os88marty                                               # noqa: E402
import os88ui                                                  # noqa: E402

SYS = "build/os8088-360.img"
GATE = "build/dosdf360.img"

WANT = ["FF", "OP", "DF"]
ROW = re.compile(r"\b(FF|OP|DF)=([0-9A-F]+) (OK|BAD)")


def fail(msg):
    print("dosdf: FAIL: %s" % msg)
    sys.exit(1)


def main():
    for p in (SYS, GATE):
        if not os.path.exists(p):
            fail("%s is missing - `make doscom` builds the gate disks" % p)

    with os88ui.boot(SYS, apps=GATE, quick=True) as ui:
        m = ui.m
        if not ui.path("B:/DFFLAG.COM"):
            fail("double-clicking DFFLAG.COM opened no window")
        rows = []

        def ready(_m):
            rows[:] = m.screen() or []
            return any("DFFLAG READY" in r for r in rows)
        try:
            os88marty.until(m, ready, "DFFLAG READY", poll=0.05, limit=120)
        except os88marty.MartyError:
            fail("the program never finished; the last text screen was %r"
                 % ([r.rstrip() for r in rows if r.strip()][:14],))
        print("dosdf: the bracket's text screen:")
        for r in rows:
            if r.strip():
                print("      | %s" % r.rstrip())

    got = [ROW.search(r) for r in rows]
    got = [g.groups() for g in got if g]
    if [g[0] for g in got] != WANT:
        fail("the probe printed %r and IBM DOS 3.30 prints %r"
             % ([g[0] for g in got], WANT))
    why = {
        "FF": "AH=4Eh with DF set did not find the probe by its lower-case "
              "name - the parser ran backwards (SPEC.md 96.7.2.3)",
        "OP": "AH=3Dh with DF set did not open it",
        "DF": "DF came back CLEAR - DOS must return the caller's flags, not "
              "its own",
    }
    for name, val, verdict in got:
        if verdict != "OK":
            fail("%s=%s: %s" % (name, val, why[name]))
        print("dosdf: ok  - %s=%s" % (name, val))
    print("dosdf: PASS")


if __name__ == "__main__":
    main()
