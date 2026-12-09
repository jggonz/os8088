#!/usr/bin/env python3
"""rrgroup.py - Regulus Run's GROUP parts (REGULUS-SPEC 7.6, RR_ABI 87; any
size since RR_ABI 91, 7.6.6).

    python3 tools/rrgroup.py -o build/rrgf.rrg --fmt lz4 MEMBER...
    python3 tools/rrgroup.py --list build/rrgf.rrg
    python3 tools/rrgroup.py --pad-to N ...  # zeros between the table and
                                             # the streams to N bytes (a TEST
                                             # knob, `make RRGPAD=N`: never
                                             # shipped)

THE OWNER'S DISK STRUCTURE (2026-12-08, REGULUS-OPEN-QUESTIONS Q2): "We
always load everything except the individual renderer type and the cockpit
art, so we can store the rest as one 'part' on disk. Or two parts." A GROUP
is one PLAIN part of REGULUS.O88 holding several members, each its own LZ4
stream (os88lz.py, the near-call filter where it is shorter - the same
streams os88pkg.py would have written for each as a part of its own), read
by the spine - in as many OSAPI_FILE_READ_ATs as it needs, a group being
any size (7.6.6) - into the top of the group's BLOCK -
the run of carve rows that are its modules' slots - and expanded member by
member: the data members into their shared segments first, then the modules
DOWN the block in its order, each stream ending at or past where its module
ends (SPEC.md 20.13.7: a stream packed above its destination is never
overtaken - op_into's rule, for a run of slots). tools/rrbudget.py holds the
block's order and that inequality for every member, with the worst-case
sector slack.

A MEMBER is a file this tool recognises by its own first bytes:

  module   'RRM1' (a module binary, or tools/rrdelta.py's delta part, whose
           header bytes are the module's: 7.5) -> its slot, at offset 0
  'A'      'RRA', 1: THE ART (13.5)      -> TABLES, offset 0
  'T'      'RRT', 1: the panel TEXT      -> MODELS, offset 0
  'P'      'RRP', 1: THE PROPS (11.6)    -> MODELS, RRP_OFF
  'K'      'RRK', 1: a TOPIC (19.11)     -> THE TOPIC STORE, RRK_T<id>_OFF
  'Z'      'RRZ', 1: a PACKED topic (19.11.5) -> the same place: the store
           keeps it packed, the spine unpacks it into the window at its open
  'F'      'RRF', 1: THE PILOT STORE of one adapter (21.8) -> TABLES, RRF_OFF;
           its id the VID module that adapter loads (RRM_VID, RRM_VIDC,
           RRM_VP): the door expands only the one whose id is its rr_vid

THE FORMAT (little endian):

  +0   'RG', db 2, db n (members), dd the group's bytes
  +8   n x 12: db kind (0 a module, else 'A' 'T' 'P' 'K' 'Z'), db dest (the
       spine's rr_segd word: a slot 0..RR_NSLOT-1, RR_NSLOT + RRSEG_* a
       shared segment; 0FFh THE TOPIC STORE), dw its offset there in
       PARAGRAPHS, dw the member's bytes, dw its stream's bytes, dw the
       stream's offset in the group's bits 0-15, db the member's id
       (module RRM_*, topic RRK_*; 0), db the offset's bits 16-23
  then (--pad-to's zeros, a test's) the streams, in the entries' order: the
  data members first, then the modules in the order given (the block's).
  Version 1 (RR_ABI 87-90) was a word of length and a word of offset.
"""
import argparse
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88lz                   # noqa: E402

GE_SIZE = 12
GH_SIZE = 8
VER = 2
STORE = 0xFF
GMAX = 1 << 24                  # a stream's offset is 24 bits (and a group
                                # that big is no block's anyway)


def equs():
    import rrbudget
    k = rrbudget.equs()
    return k


def topic_offs(gen):
    """{topic id: its byte offset in the store} out of rrtopic.inc."""
    out = {}
    p = os.path.join(gen, "rrtopic.inc")
    for line in open(p, encoding="utf-8"):
        m = re.match(r"^RRK_T(\d+)_OFF equ (\d+)", line)
        if m:
            out[int(m.group(1))] = int(m.group(2))
    return out


def member(path, k, toffs):
    """(kind, dest, offset in paragraphs, id, bytes) of one member file."""
    b = open(path, "rb").read()
    if b[:4] == b"RRM1":
        return 0, b[6], 0, b[4], b
    if b[:2] != b"RR" or len(b) < 8 or b[3] != 1:
        raise SystemExit("rrgroup: %s is no member this tool knows" % path)
    t = chr(b[2])
    seg = k["RR_NSLOT"]
    if t == "A":
        return ord(t), seg + k["RRSEG_TABLES"], 0, 0, b
    if t == "T":
        return ord(t), seg + k["RRSEG_MODELS"], 0, 0, b
    if t == "P":
        if k["RRP_OFF"] % 16:
            raise SystemExit("rrgroup: RRP_OFF is not a paragraph")
        return ord(t), seg + k["RRSEG_MODELS"], k["RRP_OFF"] // 16, 0, b
    if t == "F":
        vid = (k["RRM_VID"], k["RRM_VIDC"], k["RRM_VP"])[b[6]]
        if k["RRF_OFF"] % 16:
            raise SystemExit("rrgroup: RRF_OFF is not a paragraph")
        return ord(t), seg + k["RRSEG_TABLES"], k["RRF_OFF"] // 16, vid, b
    if t in ("K", "Z"):
        tid = b[7]
        off = toffs.get(tid)
        if off is None or off % 16:
            raise SystemExit("rrgroup: topic %d has no paragraph in the store "
                             "(rrtopic.inc)" % tid)
        return ord(t), STORE, off // 16, tid, b
    raise SystemExit("rrgroup: %s: an 'RR%s' record is no member" % (path, t))


def build(paths, k, fmt, gen, pad=0):
    fid = os88lz.LZ4 if fmt == "lz4" else os88lz.LZB
    toffs = topic_offs(gen)
    ms = [member(p, k, toffs) + (p,) for p in paths]
    ms = [m for m in ms if m[0]] + [m for m in ms if not m[0]]
    n = len(ms)
    at = GH_SIZE + GE_SIZE * n + pad
    ents, streams = [], []
    for kind, dest, off, mid, b, p in ms:
        z = os88lz.compress(b, fid, filt=True, tight=True)
        if os88lz.decompress(z, fid, len(b)) != b:
            raise SystemExit("rrgroup: %s did not round-trip" % p)
        if os88lz.in_place_margin(b, fid, packed=z):
            raise SystemExit("rrgroup: %s's stream wants an in-place margin" % p)
        ents.append(struct.pack("<BBHHHHBB", kind, dest, off, len(b), len(z),
                                at & 0xFFFF, mid, at >> 16))
        streams.append(z)
        at += len(z)
    total = at
    if total >= GMAX:
        raise SystemExit("rrgroup: %d bytes - a stream's offset is 24 bits"
                         % total)
    out = b"RG" + bytes([VER, n]) + struct.pack("<I", total) + \
        b"".join(ents) + bytes(pad) + b"".join(streams)
    assert len(out) == total
    return out


def parse(b):
    """[(kind, dest, off, len, packed, soff, id)] of a group's bytes."""
    if b[:3] != b"RG" + bytes([VER]):
        raise ValueError("not a group")
    n = b[3]
    out = []
    for i in range(n):
        kind, dest, off, ln, pk, slo, mid, shi = struct.unpack_from(
            "<BBHHHHBB", b, GH_SIZE + GE_SIZE * i)
        out.append((kind, dest, off, ln, pk, slo | shi << 16, mid))
    return out


def unpack(b, fmt):
    """[(entry, bytes)] - each member expanded (the host's reading)."""
    fid = os88lz.LZ4 if fmt == "lz4" else os88lz.LZB
    return [(e, os88lz.decompress(b[e[5]:e[5] + e[4]], fid, e[3]))
            for e in parse(b)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", dest="out")
    ap.add_argument("--fmt", default="lz4", choices=("lz4", "lzb"))
    ap.add_argument("--gen", default=os.path.join(ROOT, "build", "rrgen"))
    ap.add_argument("--list")
    ap.add_argument("--pad-to", type=int, default=0,
                    help="zeros between the table and the streams to make "
                    "the group this many bytes (a TEST's group past 64KB: "
                    "make RRGPAD=N, never shipped)")
    ap.add_argument("members", nargs="*")
    a = ap.parse_args()
    k = equs()
    if a.list:
        b = open(a.list, "rb").read()
        for e in parse(b):
            print("kind %-3s dest %3d +%5d para  %6d -> %6d at %6d  id %d"
                  % (chr(e[0]) if e[0] else "mod", e[1], e[2], e[3], e[4],
                     e[5], e[6]))
        return 0
    out = build(a.members, k, a.fmt, a.gen)
    if a.pad_to > len(out):
        out = build(a.members, k, a.fmt, a.gen, a.pad_to - len(out))
    for e, m in unpack(out, a.fmt):
        pass                                    # (round trip, every member)
    open(a.out, "wb").write(out)
    print("rrgroup: %s: %d members, %d bytes (%s)" % (
        os.path.basename(a.out), out[3], len(out),
        ", ".join("%s%s %d->%d" % (chr(e[0]) if e[0] else "slot ", e[1] if
                                   not e[0] else "", e[3], e[4])
                  for e in parse(out))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
