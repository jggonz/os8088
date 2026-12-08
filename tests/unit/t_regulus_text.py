#!/usr/bin/env python3
"""t_regulus_text - Regulus Run's TEXT TOPICS (docs/REGULUS-SPEC.md 19.11,
Wave H3): the host reference every guest page is held to.

Host only:

  * `rrtext.py --selfcheck` passes: the TEXT part as before, and each of the
    four topics loaded, packed, read back by the reference reader
    (unpack_topic: the guest's walk) and equal to its source - every title,
    sub, paragraph and option; every line of both wrap widths inside its
    width and the lines joined giving the paragraph; every class has its
    SHIPS page, every background its STORY talk, five TUTOR pages; each
    topic under the window's TOPIC_MAX;
  * the KEY NAMES come out of the spine's own rr_keys: every held name
    rrtext.py shows is the scancode regulus.asm binds to that bit;
  * what the build packed (build/rrgen/rrtopic<id>.bin, when built) is the
    reference's bytes;
  * RED ARMS: a length list one short (a corrupted part) is refused by the
    reader; a key moved in rr_keys moves the tutorial's words; a wrap that
    overruns its width is seen.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrtext as X                                          # noqa: E402


def main():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrtext.py"), "--selfcheck"],
                       capture_output=True, text=True)
    check(r.returncode == 0 and "%d topics" % len(X.TOPICS) in r.stdout,
          "rrtext.py --selfcheck (rc %d)" % r.returncode, r.stdout + r.stderr)
    # the key names against the spine's table, line by line
    src = open(X.SPINE).read()
    for name, bits in X.HELD.items():
        scs = [int(m.group(1), 0) for b in bits for m in
               re.finditer(r"RRKEY\s+(0x[0-9A-Fa-f]+)\s*,\s*RRIN_%s\b" % b, src)]
        check(scs and all(X.SCAN_NAME[sc] in X.keys()[name] for sc in scs),
              "%s reads %r: rr_keys' %s" % (name, X.keys()[name], [hex(s) for s in scs]))
    # the build's parts are the reference's
    for name in X.TOPIC_ORDER:
        tid = X.TOPICS[name][0]
        f = os.path.join(ROOT, "build", "rrgen", "rrtopic%d.bin" % tid)
        if os.path.exists(f):
            eq(open(f, "rb").read(), X.topic_bytes(name), "build's topic %d is %s's pack" % (tid, name))
    # red arm 1: a part whose first length list is one short is refused
    b = bytearray(X.topic_bytes("TUTOR"))
    t = X.unpack_topic(bytes(b))
    off = X.struct.unpack_from("<H", b, X.TOPIC_HEAD + 2)[0]
    at = b.index(0, off + 2) + 1          # the title's NUL...
    at = b.index(0, at) + 1               # ...the sub's
    at = b.index(0, at + 1) + 1           # the first paragraph's text
    b[at + 1] = max(0, b[at + 1] - 1)     # its first narrow line one short
    try:
        X.unpack_topic(bytes(b))
        refused = False
    except AssertionError:
        refused = True
    check(refused and t["entries"], "red arm: a corrupted length list is refused by the reader")
    # red arm 2: a key moved in the spine's table moves the words
    keep = X.spine_keys
    X.spine_keys = lambda path=X.SPINE: [(0x2D if sc == 0x1E else sc, bit) for sc, bit in keep()]
    try:
        moved = X.keys()["THRUST"]
    finally:
        X.spine_keys = keep
    eq(moved, "X AND Z", "red arm: THR_UP moved to X reads 'X AND Z'")
    # red arm 3: a wrap that overruns is seen by the width check
    keepw = X.wrap
    X.wrap = lambda text, width: [len(text)] if text else [0]
    try:
        try:
            X.topic_selfcheck()
            seen = False
        except AssertionError:
            seen = True
    finally:
        X.wrap = keepw
    check(seen, "red arm: a wrap past its width fails the selfcheck")
    done("t_regulus_text")


if __name__ == "__main__":
    main()
