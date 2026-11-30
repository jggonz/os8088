#!/usr/bin/env python3
"""No NASM source line ends in a backslash that would swallow code.

    python3 tests/unit/t_backslash.py

NASM treats a line ending in `\\` as a CONTINUATION, and it does so inside a
comment too: `; run it out of SYSTEM\\` joins the NEXT source line into the
comment, and that line silently vanishes from the output. kernel/desk.inc's
`.svc` lost its `ret` this way (on main from 2026-10-02) and fell through into
desk_draw_zone; WALL.DRV's boot apply hit the same trap. Assembly is clean and
nothing warns.

The gate: in every tracked *.asm / *.inc, a line whose COMMENT ends in a
backslash (trailing whitespace stripped) must be followed by a blank line or a
comment-only line - then the join is harmless. A CODE line ending in a
backslash (OS88_CLASS and table macros, several hundred of them) is a
deliberate continuation and is not this gate's business. Anything else fails with
file:line. A deliberate macro continuation is allowed only through
tests/backslash.txt, one line per exemption: `<file>:<line>  # <reason>`
(a stale entry - one that no longer matches a continuation - fails too, so the
list can only shrink). Reword the comment so it does not end in `\\`.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import check, done                           # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                         text=True).stdout.split("\n")
    return [f for f in out if f.endswith((".asm", ".inc"))
            and not os.path.basename(f).startswith("Makefile")]


def allowlist():
    allowed = {}
    p = os.path.join(ROOT, "tests", "backslash.txt")
    for raw in open(p):
        s = raw.split("#", 1)
        if not s[0].strip():
            continue
        allowed[s[0].strip()] = s[1].strip() if len(s) > 1 else ""
    return allowed


def in_comment(line):
    """True when the line's `;` comment (outside quotes) holds its end."""
    q = None
    for ch in line:
        if q:
            if ch == q:
                q = None
        elif ch in "\"'`":
            q = ch
        elif ch == ";":
            return True
    return False


def main():
    files = tracked()
    check(len(files) > 100, "the tree's assembly sources were found",
          why="an empty list passes every check below", got=len(files),
          want="> 100")
    allowed = allowlist()
    bad, used = [], set()
    for f in files:
        try:
            lines = open(os.path.join(ROOT, f), errors="replace").read() \
                .split("\n")
        except OSError:
            continue
        for i, ln in enumerate(lines[:-1]):
            if not ln.rstrip().endswith("\\") or not in_comment(ln):
                continue
            nxt = lines[i + 1].strip()
            if not nxt or nxt.startswith(";"):
                continue
            key = "%s:%d" % (f, i + 1)
            if key in allowed:
                used.add(key)
                continue
            bad.append("%s: ends in a backslash; the next line (%s) is "
                       "swallowed" % (key, nxt[:40]))
    check(not bad, "no backslash line-continuation swallows code",
          why="NASM joins the next line into a line ending in `\\`, comment "
              "or not, and the joined line silently vanishes (desk.inc's "
              "lost `ret`); reword the comment",
          got=bad[:8], want="[]")
    stale = sorted(set(allowed) - used)
    check(not stale, "every tests/backslash.txt entry is still a continuation",
          why="a stale exemption would hide a future swallowed line at that "
              "position", got=stale[:8], want="[]")
    done("t_backslash")


if __name__ == "__main__":
    main()
