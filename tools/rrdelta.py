#!/usr/bin/env python3
"""rrdelta.py - a Regulus Run module as a DELTA against another module that
shares its source (docs/REGULUS-SPEC.md 7.5, `RR_ABI` 49).

    python3 tools/rrdelta.py BASE.bin TARGET.bin -o TARGET.rrd
    python3 tools/rrdelta.py --check TARGET.rrd BASE.bin TARGET.bin
    python3 tools/rrdelta.py --measure BASE.bin TARGET.bin [...]
    python3 tools/rrdelta.py --bss0 BASE.bin         # the base's image end

R3D is one source assembled once a format, VID one source once an adapter
(REGULUS-SPEC 11.5, 13), SCR shares NAV's tables and arithmetic as source
(17.21), and most of each is the same SOURCE LINES as its base - but at
moved addresses, so a byte diff sees little of it. The
assembler knows the alignment: its listings say, line by line, which source
text emitted which bytes. This tool lines the two listings up (difflib over
each emitting line's source text and byte count, the `.lst` beside each
`.bin`), and writes the TARGET in its own order:

    [0, L)            the DELTA IMAGE: L = the target's length. Every byte
                      under an aligned run is target - base (mod 256: mostly
                      0, or one repeated address step - what LZ4 packs); every
                      other byte is the target's own
    [L, L + 6n)       n RUNS, in target order: dw target offset, dw base
                      offset, dw length - non-overlapping, inside both images,
                      and never over the base's header and context block
                      (what the spine writes in a loaded module: a RESIDENT
                      base is read where it lives)
    then              dw the BASE's module id, dw L

That file is a part like any other (os88pkg packs it, LZ4 or LZ4 + E8). The
spine reads it into the target's slot exactly as a module is read (op_into:
CX = the part's length), finds the base by the id - RESIDENT in a slot of
its own (SCR's NAV), or its own part read into scratch, slot M1 (an
alternate's base: the slot's other build) - then walks the runs adding the
base's bytes, one pass, 2 bytes a step, and the slot holds the target byte
for byte (rr_dbase, rr_dapply, regulus.asm). The module then loads as any
other: nothing at draw time knows.

The build FAILS here unless applying the delta to the base reproduces the
target exactly (and --check says the same of a file already written), so a
delta that would load a wrong image cannot ship. A future build of the same
source is one more delta: a row, a `--part`, a Makefile line.

--bss0 prints the BASE's image end (its header's RRH_IMAGE word): the
Makefile hands it to the other builds of R3D and VID as R3_BSS0 / VID_BSS0,
and they lay their SHARED bss from there, so a shared var has one address
in every build and the delta under it is 0 (REGULUS-SPEC 7.5.1).
"""
import argparse
import difflib
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

# a listing line that emitted bytes: line number, address, the bytes (a
# continuation line has no source and is folded into the line before it)
# (a `times` line lists its pattern once and `<rep N>`: N copies of it)
LINE = re.compile(r"^\s*(\d+)\s+([0-9A-F]{8})\s+([0-9A-F\[\]()]+(?:<rep [0-9A-F]+h>)?)(-?)\s*(<\d+>)?\s?(.*)$")
REP = re.compile(r"<rep ([0-9A-F]+)h>$")
RUN = 6
TRAIL = 4                       # dw the base's id, dw L
RRH_CTX, RRC_SIZE = 14, None    # (rrabi.inc: the header's context word)


def ctx_end(img):
    """Where a module's header and context block end (the bytes the spine
    writes at a load): RRH_CTX's word plus RRC_SIZE (rrabi.inc)."""
    global RRC_SIZE
    if RRC_SIZE is None:
        import rrbudget
        RRC_SIZE = rrbudget.equs()["RRC_SIZE"]
    if img[:4] != b"RRM1":
        return 0
    return struct.unpack_from("<H", img, RRH_CTX)[0] + RRC_SIZE


def lines(path):
    """[((source text, nbytes), address, nbytes)] of every emitting line."""
    out, prev = [], None
    for raw in open(path, encoding="latin-1"):
        m = LINE.match(raw.rstrip("\n"))
        if not m:
            prev = None
            continue
        rep = REP.search(m.group(3))
        n = len(re.sub(r"[^0-9A-F]", "", REP.sub("", m.group(3)))) // 2
        n *= int(rep.group(1), 16) if rep else 1
        src = m.group(6).strip()
        a = int(m.group(2), 16)
        if not src and prev == m.group(1) and out:
            s, a0, n0 = out[-1]
            out[-1] = (s, a0, n0 + n)
            continue
        out.append((src, a, n))
        prev = m.group(1)
    return [((s, n), a, n) for s, a, n in out if n]


def runs_of(base_lst, tgt_lst, blen, tlen, bfrom=0):
    """The aligned runs [(target off, base off, length)], target order -
    none over the base's first `bfrom` bytes."""
    H, X = lines(base_lst), lines(tgt_lst)
    sm = difflib.SequenceMatcher(None, [k for k, _a, _n in H],
                                 [k for k, _a, _n in X], autojunk=False)
    runs = []
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            ha, xa, n = H[a + k][1], X[b + k][1], X[b + k][2]
            if xa + n > tlen or ha + n > blen or ha < bfrom:
                continue
            if runs and runs[-1][0] + runs[-1][2] == xa \
                    and runs[-1][1] + runs[-1][2] == ha:
                runs[-1] = (runs[-1][0], runs[-1][1], runs[-1][2] + n)
            else:
                runs.append((xa, ha, n))
    runs.sort()
    return runs


def make(base, tgt, runs):
    d = bytearray(tgt)
    for xa, ha, n in runs:
        for j in range(n):
            d[xa + j] = (tgt[xa + j] - base[ha + j]) & 255
    ctl = b"".join(struct.pack("<HHH", *r) for r in runs)
    return bytes(d) + ctl + struct.pack("<HH", base[4], len(tgt))


def base_id(delta):
    """The module id the delta is against."""
    return struct.unpack_from("<H", delta, len(delta) - 4)[0]


def parse(delta):
    """-> (L, runs), or raise ValueError: the layout the guest walks."""
    if len(delta) < TRAIL:
        raise ValueError("shorter than its trailer")
    L, = struct.unpack_from("<H", delta, len(delta) - 2)
    body = len(delta) - TRAIL - L
    if L < 16 or body < 0 or body % RUN:
        raise ValueError("trailer L = %d does not fit a part of %d bytes"
                         % (L, len(delta)))
    runs = [struct.unpack_from("<HHH", delta, L + RUN * i)
            for i in range(body // RUN)]
    end = 0
    for xa, ha, n in runs:
        if n == 0 or xa < end or xa + n > L:
            raise ValueError("run (%d, %d, %d) out of order or past L"
                             % (xa, ha, n))
        end = xa + n
    return L, runs


def apply(delta, base):
    """The guest's pass, on the host: the target image."""
    L, runs = parse(delta)
    if len(base) > 4 and base_id(delta) != base[4]:
        raise ValueError("the delta is against module %d, not %d"
                         % (base_id(delta), base[4]))
    y = bytearray(delta[:L])
    for xa, ha, n in runs:
        if ha + n > len(base):
            raise ValueError("run (%d, %d, %d) past the base's %d bytes"
                             % (xa, ha, n, len(base)))
        for j in range(n):
            y[xa + j] = (y[xa + j] + base[ha + j]) & 255
    return bytes(y)


def lst(path):
    return os.path.splitext(path)[0] + ".lst"


def build(base_p, tgt_p):
    base, tgt = open(base_p, "rb").read(), open(tgt_p, "rb").read()
    runs = runs_of(lst(base_p), lst(tgt_p), len(base), len(tgt),
                   ctx_end(base))
    d = make(base, tgt, runs)
    if apply(d, base) != tgt:
        raise SystemExit("rrdelta: FAIL %s against %s does not round-trip"
                         % (tgt_p, base_p))
    return d, runs, base, tgt


def packed(b, filt=True):
    import os88lz
    return len(os88lz.compress(b, os88lz.LZ4, filt=filt, tight=True))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", metavar="RRD")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--bss0", action="store_true")
    ap.add_argument("-o", dest="out")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    if a.bss0:
        img = open(a.files[0], "rb").read()
        if img[:4] != b"RRM1":
            raise SystemExit("rrdelta: %s is not a module" % a.files[0])
        print(struct.unpack_from("<H", img, 8)[0])
        return 0
    if a.check:
        base, tgt = (open(p, "rb").read() for p in a.files[:2])
        d = open(a.check, "rb").read()
        try:
            ok = apply(d, base) == tgt
        except ValueError as e:
            raise SystemExit("rrdelta: FAIL %s: %s" % (a.check, e))
        if not ok:
            raise SystemExit("rrdelta: FAIL %s applied to %s is not %s"
                             % (a.check, a.files[0], a.files[1]))
        print("rrdelta: %s + %s = %s, byte for byte" % (
            os.path.basename(a.files[0]), os.path.basename(a.check),
            os.path.basename(a.files[1])))
        return 0
    if a.measure:
        bp = a.files[0]
        tot = packed(open(bp, "rb").read())
        print("rrdelta: base %-10s %6d packed" % (os.path.basename(bp), tot))
        for tp in a.files[1:]:
            d, runs, base, tgt = build(bp, tp)
            z, alone = packed(d), packed(tgt)
            tot += z
            print("rrdelta:   %-10s %3d runs cover %5d of %5d; delta %6d "
                  "packed (alone %6d)" % (os.path.basename(tp), len(runs),
                                          sum(r[2] for r in runs), len(tgt),
                                          z, alone))
        print("rrdelta: total %d" % tot)
        return 0
    base_p, tgt_p = a.files[:2]
    d, runs, base, tgt = build(base_p, tgt_p)
    open(a.out, "wb").write(d)
    print("rrdelta: %s against %s: %d runs cover %d of %d bytes, %d bytes "
          "with the runs - round trip exact" % (
              os.path.basename(tgt_p), os.path.basename(base_p), len(runs),
              sum(r[2] for r in runs), len(tgt), len(d)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
