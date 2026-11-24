#!/usr/bin/env python3
"""The built-in wallpapers (.WAL files) against SPEC.md 136.2 and their art.

    python3 tests/unit/t_wall.py

SPEC.md 136.3. What goes wrong here without a compiler noticing:

  * A FILE IS MALFORMED or stale: the kernel's reader refuses it (136.2: the
    length must be the header's sum exactly) and the wallpaper silently never
    shows, so every field is checked on build/wall/*.WAL, packed or not.
  * THE CONVERTER AND THE FORMAT DISAGREE: the colour tile is read back here
    by a SECOND reader written from 136.2's table (not tools/os88wall.py's
    parse) and compared pixel by pixel with the PNG, and so is the mono tile
    (1 = white).
  * A READER IS TOLD A LIE: a corrupted header must be refused.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                        # noqa: E402
import os88wall                                            # noqa: E402

BUILD = os.environ.get("OS88_BUILD") or os.path.join(ROOT, "build")


def second_reader(raw):
    """136.2 read straight off its table: (name, colour rows, mono rows)."""
    assert raw[:4] == b"WALP" and raw[4] == 1 and raw[5] == 0
    cw, ch, mw, mh = raw[6], raw[7], raw[8], raw[9]
    name = raw[10:18].decode("ascii").rstrip()
    pos = 20
    crows = []
    for y in range(ch):
        row = []
        for x in range(cw // 2):
            b = raw[pos + y * (cw // 2) + x]
            row += [b >> 4, b & 15]
        crows.append(row)
    pos += ch * cw // 2
    mrows = []
    for y in range(mh):
        row = []
        for x in range(mw // 8):
            b = raw[pos + y * (mw // 8) + x]
            row += [(b >> (7 - k)) & 1 for k in range(8)]
        mrows.append(row)
    return name, crows, mrows


def png_centres(path, w, h):
    from PIL import Image
    px = Image.open(path).convert("RGB").load()
    return [[(lambda c: (c[0] << 16) | (c[1] << 8) | c[2])(px[x * 8 + 4, y * 8 + 4])
             for x in range(w)] for y in range(h)]


def main():
    wd = os.path.join(BUILD, "wall")
    for stem, name, fn in os88wall.DESIGNS:
        path = os.path.join(wd, fn)
        ok = os.path.exists(path)
        check(ok, "%s was built" % fn,
              "make builds build/wall/*.WAL from kernel/wallart/ (SPEC.md 136.3)")
        if not ok:
            continue
        raw = open(path, "rb").read()
        try:
            os88wall.check(path)
            good = True
        except os88wall.WallError as e:
            good = False
            why = str(e)
        check(good, "%s passes --check" % fn, "" if good else why)
        data = os88wall.unwrap(raw)
        eq(len(data), 20 + 64 * 32 + 32 * 8, "%s is 2324 bytes unpacked" % fn,
           "SPEC.md 136.2: 20 + ch*cw/2 + mh*mw/8")
        if len(data) != 2324 or not good:
            continue
        nm, crows, mrows = second_reader(data)
        eq(nm, name, "%s display name" % fn)
        c = png_centres(os.path.join(os88wall.ART, stem + "-c.png"), 64, 64)
        m = png_centres(os.path.join(os88wall.ART, stem + "-m.png"), 64, 32)
        want_c = [[os88wall.PALETTE.index(v) for v in r] for r in c]
        want_m = [[1 if v == 0xFFFFFF else 0 for v in r] for r in m]
        check(crows == want_c, "%s colour tile equals its PNG" % fn,
              "the converter and SPEC.md 136.2's nibble order disagree")
        check(mrows == want_m, "%s mono tile equals its PNG (1 = white)" % fn,
              "136.2: a set bit is a LIT pixel, the framebuffer's sense")
        # deterministic and current
        check(os88wall.build(stem, name) == data,
              "%s is what tools/os88wall.py writes now" % fn,
              "the art or the tool changed and build/wall/ did not")

        # a corrupted file is refused
        for what, bad in (
                ("magic", b"XALP" + data[4:]),
                ("version", data[:4] + b"\x02" + data[5:]),
                ("flags", data[:5] + b"\x01" + data[6:]),
                ("width", data[:6] + b"\x07" + data[7:]),
                ("reserved", data[:18] + b"\x01" + data[19:]),
                ("name byte", data[:10] + b"\x07" + data[11:]),
                ("truncated", data[:-1]),
                ("long", data + b"\0")):
            try:
                os88wall.parse(bad)
                refused = False
            except os88wall.WallError:
                refused = True
            check(refused, "%s with a corrupted %s is refused" % (fn, what),
                  "136.2: a reader refuses any file that is not exactly the "
                  "header's sum with its fields in range")
    done("wall")


if __name__ == "__main__":
    main()
