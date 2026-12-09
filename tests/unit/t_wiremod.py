#!/usr/bin/env python3
"""THEWIRE.O88's cold module (SPEC.md 92.17.1), checked off the built file.

    python3 tests/unit/t_wiremod.py

The shortcut question and WIRE.CFG's walk are assembled into `.modc` at an
address in the package's own bss, cut off the image by tools/os88ovl.py and
put back as part 0 by os88pkg.py; wr_cfgload reads them into the bss at the
first wake. Every claim here is about the FILE the floppy carries:

  1  the image is under its 12,288-byte ceiling (92.11) - the assert in
     thewire.asm says so too, but this is the shipped file's header;
  2  ONE part: a segment, LAZY, stored plain - wr_cfgload copies the bytes as
     they lie, so a row os88pkg.py compressed would be run as a stream;
  3  its bytes are the cut (build/thewire.mod.bin) and the assembly's tail
     past the image (build/thewire.bin), byte for byte;
  4  it ENDS THE FILE, so the loader's sector-rounded read past it reads
     nothing that is not the package's;
  5  the header's bss covers it: the module lives in the bss, and a bss
     shorter than it would be run over by its own copy;
  6  the question is in the module and NOT in the image - the cut is real.

BREAK IT ON PURPOSE: drop `--part` from the Makefile's thewire.o88 rule and
2 fails; put OP_COMP on the row in wrsc.inc and 2 fails; move wr_s_scq back
into wrtxt.inc and 6 fails.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                       # noqa: E402
import os88parts                                          # noqa: E402
import os88pkg                                            # noqa: E402

BUILD = os.path.join(ROOT, os.environ.get("OS88_BUILD", "build"))
CEILING = 12288
QUESTION = b"Do you want a shortcut on your desktop?"


def u16(b, i):
    return b[i] | (b[i + 1] << 8)


def main():
    paths = {k: os.path.join(BUILD, k)
             for k in ("thewire.o88", "thewire.mod.bin", "thewire.bin")}
    for p in paths.values():
        if not os.path.exists(p):
            print("t_wiremod: no %s - run `make build/thewire.o88` first" % p)
            sys.exit(1)
    raw = open(paths["thewire.o88"], "rb").read()
    cut = open(paths["thewire.mod.bin"], "rb").read()
    asm = open(paths["thewire.bin"], "rb").read()
    image = os88pkg.image_unwrap(raw)
    isz, bss = u16(image, 8), u16(image, 10)

    check(isz <= CEILING, "the image is under its ceiling",
          "SPEC.md 92.11", got=isz, want="<= %d" % CEILING)
    rows = os88parts.image_rows(raw)
    eq(len(rows), 1, "THEWIRE.O88 carries one part")
    if rows:
        r = rows[0]
        E = os88parts.EQU
        eq(r["kind"], E["OP_SEG"], "part 0 is a segment")
        eq(r["flags"], E["OP_LAZY"],
           "part 0 is lazy and stored plain (no OP_COMP)",
           "wr_cfgload copies it as it lies")
        eq(r["len"], len(cut), "the row's length is the cut's")
        body = os88parts.part_bytes(raw, 0)
        check(body == cut, "part 0 is build/thewire.mod.bin byte for byte")
        check(asm[isz:] == cut, "...which is the assembly past the image")
        at = os88parts.byte_off(r)
        eq(at + r["len"], len(raw), "the part ends the file")
        check(bss >= r["len"], "the header's bss covers the module",
              got=bss, want=">= %d" % r["len"])
    check(QUESTION in cut, "the question is in the module")
    check(QUESTION not in asm[:isz], "...and not in the image")
    done("t_wiremod")


if __name__ == "__main__":
    main()
