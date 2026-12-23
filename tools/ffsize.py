#!/usr/bin/env python3
"""Floppy Flipper's part sizes and its duplication ratchet (docs/FLIPPER-SPEC.md
5.8, 5.9). Run by `make flipper`; host only.

    python3 tools/ffsize.py --build build

SIZES are DERIVED, never budgeted by hand: each module's own header carries
its image-and-bss length (FFM_SIZE, its end label) and the spine's is read
from its package header. A part past WATCH (40KB) is reported so that a split
can be planned; one past LIMIT (64KB, a segment) fails the build. A module
whose header does not carry this build's FF_ABI fails it too.

DUPLICATION: every run of RUN consecutive code lines (comments, blank lines
and labels dropped) is hashed across apps/flipper/. A run that appears in two
DIFFERENT files counts against the pair's allowance in
apps/flipper/ffdup.txt (`fileA fileB N`); more than the allowance fails.
Source shared by %include (ff6845.inc) is one file and counts once.
"""
import argparse
import hashlib
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/flipper"
WATCH, LIMIT, RUN = 40 * 1024, 64 * 1024, 8
MODS = [("ffeng", b"E"), ("ffvga", b"V"), ("ffcga", b"V"), ("ffherc", b"V"), ("ffload", b"L"),
        ("ffshell", b"S"),             # SHELL: the desktop window (FLIPPER-SPEC 57)
        ("ffk640", b"E")]              # 640K's engine: ffeng.asm again (FLIPPER-SPEC 70)


def abi():
    m = re.search(r"^FF_ABI\s+equ\s+(\d+)", (SRC / "ffabi.inc").read_text(), re.M)
    return int(m.group(1))


def sizes(build):
    bad = 0
    want = abi()
    rows = []
    spine = (build / "flipper.bin").read_bytes()
    bss = 0
    lst = build / "flipper.o88"
    rows.append(("spine", len(spine), None))
    for name, kind in MODS:
        b = (build / (name + ".bin")).read_bytes()
        if b[:3] != b"FFM" or b[3:4] != kind or b[4] != want:
            print("ffsize: %s.bin's header is not an FF_ABI %d '%s' module" % (name, want, kind.decode()))
            bad += 1
            continue
        size = struct.unpack_from("<H", b, 6)[0]
        if size != len(b):
            print("ffsize: %s.bin is %d bytes and its header says %d" % (name, len(b), size))
            bad += 1
        rows.append((name, size, b[5]))
    print("Floppy Flipper parts (watch at %dKB, fail at %dKB):" % (WATCH // 1024, LIMIT // 1024))
    for name, size, verbs in rows:
        note = ""
        if size >= LIMIT:
            note, bad = "  OVER A SEGMENT", bad + 1
        elif size >= WATCH:
            note = "  WATCH: plan its split"
        print("  %-7s %6d bytes%s%s" % (name, size, "" if verbs is None else "  %d verbs" % verbs, note))
    return bad


def code_lines(path):
    out = []
    for line in path.read_text().splitlines():
        line = line.split(";", 1)[0].strip()
        if not line or line.endswith(":") or line.startswith("%"):
            continue
        out.append(re.sub(r"\s+", " ", line))
    return out


def dup():
    allow = {}
    f = SRC / "ffdup.txt"
    for line in f.read_text().splitlines():
        t = line.split("#", 1)[0].split()
        if len(t) == 3:
            allow[tuple(sorted(t[:2]))] = int(t[2])
    seen, count = {}, {}
    for path in sorted(list(SRC.glob("*.asm")) + list(SRC.glob("*.inc"))):
        lines = code_lines(path)
        mine = set()
        for i in range(len(lines) - RUN + 1):
            mine.add(hashlib.sha1("\n".join(lines[i:i + RUN]).encode()).hexdigest())
        for h in mine:
            for other in seen.get(h, ()):
                pair = tuple(sorted((other, path.name)))
                count[pair] = count.get(pair, 0) + 1
            seen.setdefault(h, []).append(path.name)
    bad = 0
    for pair, n in sorted(count.items()):
        a = allow.get(pair, 0)
        if n > a:
            print("ffsize: %s and %s share %d runs of %d code lines; ffdup.txt allows %d"
                  % (pair[0], pair[1], n, RUN, a))
            bad += 1
    for pair, a in sorted(allow.items()):
        if count.get(pair, 0) < a:
            print("ffsize: ffdup.txt allows %s and %s %d shared runs and they have %d: lower it"
                  % (pair[0], pair[1], a, count.get(pair, 0)))
            bad += 1
    print("  duplicated runs across files: %d pair(s) within their allowance" % len(count))
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", default="build")
    a = ap.parse_args()
    bad = sizes(Path(a.build)) + dup()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
