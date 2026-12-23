#!/usr/bin/env python3
"""Floppy Flipper's part sizes and its duplication ratchet (docs/FLIPPER-SPEC.md
5.8, 5.9). Run by `make flipper`; host only.

    python3 tools/ffsize.py --build build

SIZES are DERIVED, never budgeted by hand: each module's own header carries
its image-and-bss length (FFM_SIZE, its end label) and the spine's is read
from its package header. A part past WATCH (40KB) is reported so that a split
can be planned; one past LIMIT (64KB, a segment) fails the build. A module
whose header does not carry this build's FF_ABI fails it too.

NO TABLE IN THE PACKAGE (FLIPPER-SPEC 85). A table's own source is what its
program (a .asm that defines FF_TABINC) includes and the engine does not; when a
part of the package includes one of those files, or holds a table's name as its
file has it, the build fails. --tables prints each table's code beside the parts.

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
MODS = [("ffeng", b"E"), ("ffvga", b"V"), ("ffcga", b"V"), ("ffherc", b"V"),
        ("ffshell", b"S")]             # SHELL: the desktop window (FLIPPER-SPEC 57)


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
        elif name == "ffeng":         # (the room it keeps for a table is no code of its own)
            room = int(re.search(r"^FFE_TABSZ\s+equ\s+(\d+)", (SRC / "ffabi.inc").read_text(), re.M).group(1))
            note = "  %d and a table's room" % (size - room) + ("  WATCH: plan its split" if size - room >= WATCH else "")
        elif size >= WATCH:
            note = "  WATCH: plan its split"
        print("  %-7s %6d bytes%s%s" % (name, size, "" if verbs is None else "  %d verbs" % verbs, note))
    return bad


def closure(path, seen=None):
    """The apps/flipper files a source includes, itself with them."""
    seen = set() if seen is None else seen
    if path.name in seen:
        return seen
    seen.add(path.name)
    text = path.read_text()
    names = re.findall(r'^\s*%include\s+"([^"]+)"', text, re.M) + re.findall(r'^%define FF_TABINC "([^"]+)"', text, re.M)
    for n in names:
        if (SRC / n).exists():
            closure(SRC / n, seen)
    return seen


def programs():
    """Every table's program, and the name its file is known by."""
    out = {}
    for p in sorted(SRC.glob("*.asm")):
        if re.search(r"^%define FF_TABINC", p.read_text(), re.M):
            m = re.search(r"([A-Z0-9][A-Z0-9 ]*)'S OWN CODE", p.read_text())
            if not m:
                sys.exit("ffsize: %s does not say in its head WHOSE OWN CODE it is" % p.name)
            out[p] = m.group(1)
    return out


def tables(build, show):
    """The guard, and with `show` each table's code. -> how many wrongs."""
    bad, parts = 0, [SRC / (n + ".asm") for n, _ in MODS] + [SRC / "flipper.asm"]
    engine, own = closure(SRC / "ffeng.asm"), {}
    for p, name in programs().items():
        for f in closure(p) - engine:
            if not f.startswith("fft"):           # (the interface's: fftbegin, ffthead, fftend)
                own.setdefault(f, name)
    for p in parts:
        for f in sorted(closure(p) & set(own)):
            print("ffsize: %s includes %s, which is %s's: a table's code goes in its file" % (p.name, f, own[f]))
            bad += 1
        b = (build / (p.stem + ".bin")).read_bytes().upper()
        for name in programs().values():
            if name.encode() in b:
                print("ffsize: %s.bin has the name of a table in it: %s" % (p.stem, name))
                bad += 1
        for name in re.findall(rb"[A-Z0-9_]{1,8}\.FFT", b):
            print("ffsize: %s.bin has a table's file name in it: %s" % (p.stem, name.decode()))
            bad += 1
    if show:
        print("The tables' code (in their files; behind the engine when one is played):")
        for p in programs():
            b = (build / (p.stem + ".bin")).read_bytes()
            n, z = struct.unpack_from("<HH", b, 4)
            print("  %-7s %6d bytes, %d of zeros, %d of fixups; %d as stored" % (p.stem, n, z, len(b) - n, len(
                __import__("os88lz").compress(b, __import__("os88lz").LZ4))))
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


def sums(build, out):
    """ff_psums: a word a part, in the parts' order. A part that the window has read
    while the player looked at it, or once the disk may have been changed, is added
    up before it is used (FLIPPER-SPEC 93.4)."""
    lines = ["; tools/ffsize.py --sums: each part's bytes as words, added", "ff_psums:"]
    for name, _ in MODS:
        b = (build / (name + ".bin")).read_bytes()
        b += bytes(len(b) & 1)
        lines.append("    dw %5d%s; %s" % (sum(struct.unpack("<%dH" % (len(b) // 2), b)) & 0xFFFF, " " * 19, name))
    out.write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", default="build")
    ap.add_argument("--tables", action="store_true", help="each table's code too (they are built after the package)")
    ap.add_argument("--sums", metavar="FILE", help="write each part's words, added, for the spine (ffkeep.inc ff_psum), and no more")
    a = ap.parse_args()
    if a.sums:
        return sums(Path(a.build), Path(a.sums))
    bad = sizes(Path(a.build)) + tables(Path(a.build), a.tables) + dup()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
