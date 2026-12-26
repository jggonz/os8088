#!/usr/bin/env python3
"""A table's code, linkable to whatever engine it is launched on (FLIPPER-SPEC 85).

    python3 tools/fftlink.py --names build/ffeng.map -d build   what a table is
        assembled against (fftlink.inc) and what the spine's linker puts in the
        places (ffexpt.inc), from one engine's map
    python3 tools/fftlink.py --code apps/flipper/ffeh.asm -I build -o build/ffeh.bin
        the image, and behind it its fixups

THE FIXUPS ARE FOUND, not written: the source uses the engine's names as if it
were part of it. It is assembled three times - as the engine is, and twice with
every name of apps/flipper/ffexp.inc (and the image's own place) moved by an
amount of its own - and a word that differs is a place that holds one: by how
much says which. The two moved copies must agree, or the source has made
something of a name that no loader can follow (a difference of two of them, half
of one) and the build stops, saying where.

The image as stored holds at each such place what is to be ADDED to the
name's address. Behind it (little-endian): three words, how many places of each
kind - an address of its own, an engine's, a call or jump to an engine's - then
the places, kind after kind: the bytes from the last place's word's end (0FFh:
255 more and go on), and for an engine's name its number (over 127: 80h + high,
low).
"""
import argparse
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/flipper"


def exports(test=False):
    """The engine's names a table may use, in their numbers' order (the test
    build's own behind them: FFXT)."""
    out = []
    for line in (SRC / "ffexp.inc").read_text().splitlines():
        m = re.match(r"^\s+FFX%s\s+([\w, ]+?)\s*(;.*)?$" % ("T?" if test else ""), line)
        if m:
            out += m.group(1).replace(" ", "").split(",")
    dup = {n for n in out if out.count(n) > 1}
    if dup:
        raise SystemExit("fftlink: ffexp.inc has twice: " + ", ".join(sorted(dup)))
    return out


def symbols(path):
    s = {}
    for line in Path(path).read_text().splitlines():
        m = re.match(r"^\s*[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)\s*$", line)
        if m:
            s[m.group(2)] = int(m.group(1), 16)
    return s


def names(mapfile, out):
    s = symbols(mapfile)
    ex = exports("ffe_tlist" in s)
    gone = [n for n in ex if n not in s]
    if gone:
        raise SystemExit("fftlink: the engine has no more: %s (FF_EXPORTS is append-only: a name stays)" % ", ".join(gone))
    low = [n for n in ex if s[n] < 256]
    if low:
        raise SystemExit("fftlink: under 256, where an address may be a byte: " + ", ".join(low))
    head = "; written by tools/fftlink.py from the engine's map\n"
    (out / "fftlink.inc").write_text(head + "FFX_COUNT equ %d\nFFT_ORG equ %d\n" % (len(ex), s["ffe_tab"]) + "".join(
        "%s equ %d\n" % (n, s[n]) for n in ex))
    (out / "ffexpt.inc").write_text(head + "FFX_COUNT equ %d\n" % len(ex) + "".join(
        "FFX_%s equ %d\n" % (n, s[n]) for n in ("ffth", "ffe_nfl2", "ffe_hi", "ffe_tab")) + "ffl_exp:\n" + "".join(
        "    dw %s\n" % ", ".join(str(s[n]) for n in ex[i:i + 12]) for i in range(0, len(ex), 12)))


def assemble(src, inc, defs, link):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "fftlink.inc").write_text(link)
        out, mp = Path(d) / "t.bin", Path(d) / "t.map"
        r = subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", d + "/", "-I", str(ROOT / "apps") + "/", "-I", str(SRC) + "/"]
                           + [v for i in inc for v in ("-I", i + "/")] + defs + ["--before", "[map symbols %s]" % mp,
                            "-o", str(out), str(src)], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr)
        return out.read_bytes(), mp.read_text()


def code(src, inc, defs, out, mapout):
    link = next(Path(i) / "fftlink.inc" for i in inc if (Path(i) / "fftlink.inc").exists()).read_text()
    val = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\w+) equ (\d+)$", link, re.M)}
    ex = exports("ffe_tlist" in val)
    assert val["FFX_COUNT"] == len(ex), "fftlink.inc is older than ffexp.inc"

    def moved(own, step):
        v = dict(val, FFT_ORG=val["FFT_ORG"] + own)
        for i, n in enumerate(ex):
            v[n] = (val[n] + step(i)) & 0xFFFF
        return "".join("%s equ %d\n" % q for q in v.items())
    own1, one = 0x1002, lambda i: 2 * i + 1
    own2, two = 0x1806, lambda i: 2 * (len(ex) - i) + 1
    a, mp = assemble(src, inc, defs, link)
    b, _ = assemble(src, inc, defs, moved(own1, one))
    c, _ = assemble(src, inc, defs, moved(own2, two))
    if not len(a) == len(b) == len(c):
        raise SystemExit("fftlink: %s is another length when the engine's names move" % src)
    kinds = {}
    for k, (o, f) in ((0, (own1, one)), (1, (own2, two))):
        t = {o & 0xFFFF: ("own", 0)}
        for i in range(len(ex)):
            t[f(i)] = ("abs", i)
            t[(f(i) - o) & 0xFFFF] = ("rel", i)
        assert len(t) == 1 + 2 * len(ex)
        kinds[k] = t
    W = lambda v, p: struct.unpack_from("<H", v, p)[0]           # noqa: E731
    img, found, p = bytearray(a), dict(own=[], abs=[], rel=[]), 0
    lines = sorted((int(m.group(1), 16), m.group(2)) for m in re.finditer(r"^\s*[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)\s*$", mp, re.M))

    def where(p):
        n = [q for q in lines if q[0] <= p + val["FFT_ORG"] and "." not in q[1]]
        return "%s + %d" % (n[-1][1], p + val["FFT_ORG"] - n[-1][0]) if n else str(p)
    while p < len(a):
        if a[p] == b[p] and a[p] == c[p]:
            p += 1
            continue
        got = [kinds[k].get((W(v, p) - W(a, p)) & 0xFFFF) if p + 1 < len(a) else None for k, v in ((0, b), (1, c))]
        if got[0] is None or got[0] != got[1]:
            raise SystemExit("fftlink: %s: at %s something is made of an engine's address that no loader can follow"
                             % (src, where(p)))
        kind, i = got[0]
        base = val["FFT_ORG"] if kind == "own" else val[ex[i]] - (val["FFT_ORG"] if kind == "rel" else 0)
        struct.pack_into("<H", img, p, (W(a, p) - base) & 0xFFFF)
        found[kind].append((p, i))
        p += 2
    fix = bytearray(struct.pack("<HHH", *(len(found[k]) for k in ("own", "abs", "rel"))))
    for k in ("own", "abs", "rel"):
        at = 0
        for p, i in found[k]:
            d = p - at
            fix += b"\xff" * (d // 255) + bytes([d % 255])
            if k != "own":
                fix += bytes([i]) if i < 128 else bytes([0x80 | i >> 8, i & 0xFF])
            at = p + 2
    Path(out).write_bytes(bytes(img) + bytes(fix))
    if mapout:
        Path(mapout).write_text(mp)
    print("fftlink: %s: %d bytes, %d fixups (%d its own, %d the engine's, %d calls) in %d" % (
        Path(src).name, len(img), sum(map(len, found.values())), *(len(found[k]) for k in ("own", "abs", "rel")), len(fix)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--names", metavar="MAP")
    ap.add_argument("-d", type=Path, default=ROOT / "build")
    ap.add_argument("--code", metavar="SRC")
    ap.add_argument("-I", action="append", default=[], dest="inc")
    ap.add_argument("-D", action="append", default=[], dest="defs")
    ap.add_argument("-o")
    ap.add_argument("--map")
    a = ap.parse_args()
    if a.names:
        names(a.names, a.d)
    if a.code:
        code(a.code, a.inc, ["-D" + v for v in a.defs], a.o, a.map)
    if not (a.names or a.code):
        ap.print_help()
        sys.exit(2)
