#!/usr/bin/env python3
"""INT 21h AH=0Ah reads a line; an extended key is two reads (SPEC.md 96.7.4).

Infocom's Zork I reads every command with `AH=0Ah`. os8088's DOS had that
slot as `.bad`, so the buffer's count byte stayed as it was and Zork answered
"I beg your pardon?" to a line nobody had typed, as fast as the screen would
scroll. And an arrow key read with `AH=08h` answered 0 and then BLOCKED for a
new key, because the scan the ROM gave with the 0 was thrown away.

And `AH=3Fh` on handle 0 answered end of file at once, so `gets()`,
`scanf()` and Turbo Pascal's `Readln` saw EOF before a key was pressed.

`tests/dostrap/linein.asm` is typed `a b z BS c Enter`, then Up, then `x`,
then `hello Enter`. IBM DOS 3.30 prints the five OK lines, measured. With `.bufin` back to
`.bad` in the table, LN reads `00` with no text; with `dos_trykey` not keeping
the scan, the third read takes the `x` and EX and NX both read BAD.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import os88marty                                               # noqa: E402
import os88ui                                                  # noqa: E402

SYS = "build/os8088-360.img"
GATE = "build/doslinein360.img"

WANT = ["LN", "EX", "NX", "S1", "S2"]
ROW = re.compile(r"\b(LN|EX|NX|S1|S2)=([0-9A-F]+)[^\n]*? (OK|BAD)")


def fail(msg):
    print("doslinein: FAIL: %s" % msg)
    sys.exit(1)


def main():
    for p in (SYS, GATE):
        if not os.path.exists(p):
            fail("%s is missing - `make doscom` builds the gate disks" % p)

    with os88ui.boot(SYS, apps=GATE, quick=True) as ui:
        m = ui.m
        if not ui.path("B:/LINEIN.COM"):
            fail("double-clicking LINEIN.COM opened no window")
        rows = []

        def seen(text):
            def f(_m):
                rows[:] = m.screen() or []
                return any(text in r for r in rows)
            return f

        def wait(text):
            try:
                os88marty.until(m, seen(text), text, poll=0.05, limit=120)
            except os88marty.MartyError:
                fail("%s never appeared; the last text screen was %r"
                     % (text, [r.rstrip() for r in rows if r.strip()][:14]))
        wait("LINE?")
        for k in ("KeyA", "KeyB", "KeyZ", "Backspace", "KeyC", "Enter"):
            m.key(k)
        wait("KEY?")
        m.key("ArrowUp")
        wait("EX=")
        m.key("KeyX")
        wait("STDIN?")
        m.type_text("hello\n")
        wait("LINEIN READY")
        print("doslinein: the bracket's text screen:")
        for r in rows:
            if r.strip():
                print("      | %s" % r.rstrip())

    got = [ROW.search(r) for r in rows]
    got = [g.groups() for g in got if g]
    if [g[0] for g in got] != WANT:
        fail("the probe printed %r and IBM DOS 3.30 prints %r"
             % ([g[0] for g in got], WANT))
    why = {
        "LN": "AH=0Ah did not return `abc` with a count of 3 and the CR "
              "stored - the line editor or its BS (SPEC.md 96.7.4)",
        "EX": "an arrow key did not read as 0, then AH=0Bh FF, then its scan "
              "48h - the extended key's second half was lost",
        "NX": "the key after the arrow did not arrive as itself",
        "S1": "AH=3Fh on handle 0 did not read a line and hand back 3 bytes "
              "of it - stdin is CON in cooked mode (SPEC.md 96.7.4.1)",
        "S2": "the second stdin read did not get the rest of the SAME line, "
              "CR LF included",
    }
    for name, val, verdict in got:
        if verdict != "OK":
            fail("%s=%s: %s" % (name, val, why[name]))
        print("doslinein: ok  - %s=%s" % (name, val))
    print("doslinein: PASS")


if __name__ == "__main__":
    main()
