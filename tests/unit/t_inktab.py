#!/usr/bin/env python3
"""Check §39.4’s five screen tones and Paint’s original one-bit brushes.

A one-bit Paint document stores solid black, white or its 50% brush. Each
non-solid screen tone maps to the brush on that canvas. Check its scalar
and unrolled decoder tables against the kernel’s classification.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KERN = os.path.join(ROOT, "kernel", "viddet.inc")
PAINT = os.path.join(ROOT, "apps", "paint", "paint.asm")


def table(label, want_rows, path=PAINT):
    """The `db` rows following `label:` in paint.asm, as lists of ints.

    `want_rows` is how many 16-byte halves the label is expected to carry -
    one for pt_cls16, two for each of the bit tables, which are laid out
    twice so pt_line_put's decoder needs no per-pixel test for the phase.
    """
    src = open(path).read()
    m = re.search(r"^%s:[^\S\n]*(?:;[^\n]*)?$" % label, src, re.M)
    if not m:
        sys.exit("t_inktab: %s has no `%s:` label" % (path, label))
    rows, cur = [], []
    for line in src[m.end():].split("\n"):
        line = line.split(";")[0].strip()
        if not line:
            continue
        if not line.startswith("db "):
            break
        cur = [int(t.strip(), 0) for t in line[3:].split(",")]
        if len(cur) != 16:
            sys.exit("t_inktab: %s has a db row of %d entries, wanted 16"
                     % (label, len(cur)))
        rows.append(cur)
        if len(rows) == want_rows:
            break
    if len(rows) != want_rows:
        sys.exit("t_inktab: %s carries %d rows of 16, wanted %d"
                 % (label, len(rows), want_rows))
    return rows


def main():
    even = table("gfx_inktab", 1, KERN)[0]
    odd = table("gfx_inkodd", 1, KERN)[0]
    expected = [(0, 0)] * 7 + [(0xAA, 0xFF), (0xAA, 0)] + [
        (0xAA, 0x55)] * 3 + [(255, 255), (0xAA, 0x55), (255, 255), (255, 255)]
    if list(zip(even, odd)) != expected:
        sys.exit("t_inktab: even/odd screen rows differ from SPEC.md 39.4")
    want_cls = [{0: 0, 0xAA: 1, 255: 2}[row] for row in even]
    want_E = [1 if c else 0 for c in want_cls]
    want_O = [1 if c == 2 else 0 for c in want_cls]

    fails = []
    got_cls = table("pt_cls16", 1)[0]
    if got_cls != want_cls:
        bad = [i for i in range(16) if got_cls[i] != want_cls[i]]
        fails.append("pt_cls16 disagrees with gfx_inktab on colour(s) %s "
                     "(it says %s, the table says %s)"
                     % (bad, [got_cls[i] for i in bad],
                        [want_cls[i] for i in bad]))

    # ...and both orders, because pt_line_put picks the base by the row's
    # parity and reads the second half through `or al, 16`
    for label, halves in (("pt_bitEO", (want_E, want_O)),
                          ("pt_bitOE", (want_O, want_E))):
        got = table(label, 2)
        for n, (g, wnt) in enumerate(zip(got, halves)):
            if g != wnt:
                bad = [i for i in range(16) if g[i] != wnt[i]]
                fails.append("%s half %d disagrees with gfx_inktab on "
                             "colour(s) %s (it says %s, wanted %s)"
                             % (label, n, bad, [g[i] for i in bad],
                                [wnt[i] for i in bad]))
    for f in fails:
        print("  FAIL: " + f)
    if fails:
        print("t_inktab: %d FAILED - Paint's tables are a MIRROR of the "
              "kernel's (SPEC.md 42.23.1); change them together" % len(fails))
        return 1
    print("t_inktab: PASS - five screen tones and all four Paint brush tables, "
          "colour for colour")
    return 0


if __name__ == "__main__":
    sys.exit(main())
