#!/usr/bin/env python3
"""rrgroup.py - Regulus Run's two door parts: THE EVERYTHING PART and THE
KITS (REGULUS-SPEC 7.6, RR_ABI 135).

    python3 tools/rrgroup.py every -o build/rrev.rrg --fmt lzb \\
        --layout build/rrgen/rrlayout.inc --emit build/rrgen/rrev.inc \\
        --base VID.bin --base R3D.bin DATA... MODULE...
    python3 tools/rrgroup.py kits -o build/rrkit.rrg --fmt lzb \\
        --emit build/rrgen/rrkits.inc MEMBER...      # in the file's order
    python3 tools/rrgroup.py --list build/rrev.rrg [--fmt lzb]
    ... every --pad-to N                    # zeros between the table and the
                                            # streams to N bytes (a TEST knob,
                                            # `make RRGPAD=N`: never shipped)

THE EVERYTHING PART is what every machine loads (the owner, 2026-12-08:
"we always load everything except the individual renderer type and the
cockpit art, so we can store the rest as one 'part' on disk"), in TWO
SECTIONS a door reads in that order:

  SECTION A - the header, the table, then a stream each for the BASES (VID's
  and R3D's whole builds, 7.5: the alternates' deltas are added to them) and
  the DATA (the panel TEXT, the ART, the PROPS, the topics - each its own
  stream, near-call filter where it is shorter). Read into the top of the
  module block; the bases expand into their slot (the machine's alternate IS
  the base) or into the block's BOTTOM as scratch (a delta waits for it in
  its slot), the data into their shared segments.
  THE IMAGE - ONE stream of the module block W1 M2 M3 M1 M4 S exactly
  as the carve lays it (each module at its slot's offset, ZEROS between: a
  module's bss and its slot's idle room), each module near-call FILTERED
  first where that makes its own stream shorter (the kernel undoes a filter
  only for an output under 64KB, SPEC.md 20.13.9.4: the spine undoes these,
  a module at a time - the entry's flag). Read into the top of the block
  and expanded IN PLACE from W1's first byte (SPEC.md 20.13.7: a stream
  ending at or above its output's end is never overtaken - rrbudget holds
  it with the worst sector slack).

THE KITS are what a machine loads ONE of: its R3D delta, its VID delta, its
PILOT STORE and its cockpit composer, each its own stream, PARAGRAPH-aligned
(a member read alone is an op_into row: the composer's re-read), in an
order where every machine's members lie TOGETHER - one READ_AT a door:

  3dk F0 ckh | 3dp vp F2 ckl F1 3dc vidc   (lone Hercules 0-2; Hercules +
  colour 1-2; VGA/EGA 3-6; CGA 6-9)

The pilot stores are members of their own between the kits that share
them, so a store two adapters need is one copy. With the CGA DERIVATION
built in (make RRCGAD=1, off as shipped: REGULUS-SPEC 21.8.2, RR_ABI 137)
there is no F1: CGA's run is 5-8, reading mode 0Dh's F2 with VGA's and
EGA's, and VIDC's INIT derives the CGA's out of it in TABLES. --gen's
rrcgadsw.inc says which (rrbudget.cgad).

A MEMBER is a file this tool recognises by its own first bytes:

  module   'RRM1' (a module binary; a DELTA part - tools/rrdelta.py's, whose
           header bytes are the module's: 7.5 - is kind 'D' in a kit)
  'A' 'T' 'P' 'K' 'Z'  the ART, the panel TEXT, the PROPS, a topic, a packed
           topic -> TABLES 0, MODELS 0, MODELS RRP_OFF, THE TOPIC STORE
  'F'      'RRF', 1: THE PILOT STORE of one adapter (21.8) -> TABLES,
           RRF_OFF; its id the VID module that adapter loads (under
           RRCGAD mode 0Dh's VP's, which VIDC reads too: 21.8.2)
  'C'      a cockpit composer ('RR', its letter 'H' or 'L', 1: rrckp.asm)

THE EVERYTHING PART'S FORMAT (little endian):

  +0   'RG', db 3, db n (entries), dd the part's bytes
  +8   n x 12: db kind (0 a module, 'B' a base, 'I' THE IMAGE, else a data
       letter), db dest (rr_segd's word: a slot, RR_NSLOT + RRSEG_* a shared
       segment, 0FFh THE TOPIC STORE), dw X, dw the member's bytes (bits
       0-15), dw its stream's (0-15), dw the stream's offset in the part
       (0-15), db the module's, base's or topic's id, db the offset's bits
       16-23. X is a data member's paragraph in its segment; a module's
       FLAGS (bit 0: near-call filtered); THE IMAGE's length bits 16-23 (low
       byte) and its stream's (high byte).
  The entries: the bases, the data, THE IMAGE, then its modules in the
  block's order (the spine copies THE IMAGE's entry and its modules' before
  the image's read overwrites the table). A module entry's offset is its
  slot's in the block (no stream of its own).
  then (--pad-to's zeros) the streams: the bases', the data's, THE IMAGE.
  Version 2 (RR_ABI 91-133) was the GROUPS', a stream a member.

THE KITS' FORMAT: the members' streams, each from a paragraph; their table
is the spine's (--emit writes rrkits.inc: RR_KTAB, RR_KRUN).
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
VER = 3
STORE = 0xFF
GMAX = 1 << 24                  # a stream's offset is 24 bits
FL_E8 = 1                       # a module entry's flag: near-call filtered
BLOCK = ("W1", "M2", "M3", "M1", "M4", "S")   # THE MODULE BLOCK,
                                # the carve's order (rrbudget.CARVE less X1)


def equs():
    import rrbudget
    return rrbudget.equs()


def fid_of(fmt):
    return os88lz.LZ4 if fmt == "lz4" else os88lz.LZB


def topic_offs(gen):
    """{topic id: its byte offset in the store} out of rrtopic.inc."""
    out = {}
    p = os.path.join(gen, "rrtopic.inc")
    for line in open(p, encoding="utf-8"):
        m = re.match(r"^RRK_T(\d+)_OFF equ (\d+)", line)
        if m:
            out[int(m.group(1))] = int(m.group(2))
    return out


def slot_kb(layout):
    """{slot name: bytes} out of rrlayout.inc (RRS_*_N: THE CARVE is cut at
    paragraphs since the size pass, 2026-12-12, REGULUS-SPEC 2.5)."""
    out = {}
    for line in open(layout, encoding="utf-8"):
        m = re.match(r"^RRS_(\w+?)_N\s+equ (\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def block_offs(kb):
    """{slot name: its byte offset in THE MODULE BLOCK}, and its bytes."""
    at, out = 0, {}
    for s in BLOCK:
        out[s] = at
        at += kb[s]
    return out, at


def member(path, k, toffs):
    """(kind, dest, X, id, bytes) of one data member file."""
    b = open(path, "rb").read()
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
    if t in ("K", "Z"):
        tid = b[7]
        off = toffs.get(tid)
        if off is None or off % 16:
            raise SystemExit("rrgroup: topic %d has no paragraph in the store "
                             "(rrtopic.inc)" % tid)
        return ord(t), STORE, off // 16, tid, b
    raise SystemExit("rrgroup: %s: an 'RR%s' record is no member of the "
                     "everything part" % (path, t))


def pack(b, fid, what):
    z = os88lz.compress(b, fid, filt=True, tight=True)
    if os88lz.decompress(z, fid, len(b)) != b:
        raise SystemExit("rrgroup: %s did not round-trip" % what)
    if os88lz.in_place_margin(b, fid, packed=z):
        raise SystemExit("rrgroup: %s's stream wants an in-place margin" % what)
    return z


def image(mods, offs, fid):
    """THE IMAGE: [(slot, id, flags, bytes)] and the block's bytes up to the
    last module's end - each module filtered where its own stream is
    shorter so."""
    out, img = [], bytearray()
    for s in BLOCK:
        m = mods.get(s)
        if m is None:
            continue
        mid, b = m
        f = os88lz.bcj_encode(b)
        fl = 0
        if f != b and len(os88lz.compress(f, fid, tight=True)) < \
                len(os88lz.compress(b, fid, tight=True)):
            fl, b = FL_E8, f
        if len(img) > offs[s]:
            raise SystemExit("rrgroup: the module in slot %s starts inside "
                             "the one before it" % s)
        img += bytes(offs[s] - len(img)) + b
        out.append((s, mid, fl, len(b)))
    return out, bytes(img)


def build_every(bases, datas, modpaths, k, fmt, gen, layout, pad=0):
    fid = fid_of(fmt)
    toffs = topic_offs(gen)
    kb = slot_kb(layout)
    offs, _blk = block_offs(kb)
    sidx = {s: k["RRS_" + s] for s in BLOCK}
    ents = []                   # (kind, dest, X, len, id, bytes or None)
    for p in bases:
        b = open(p, "rb").read()
        if b[:4] != b"RRM1":
            raise SystemExit("rrgroup: --base %s is no module" % p)
        ents.append((ord("B"), b[6], 0, b[4], b, p))
    for p in datas:
        kind, dest, x, mid, b = member(p, k, toffs)
        ents.append((kind, dest, x, mid, b, p))
    mods = {}
    for p in modpaths:
        b = open(p, "rb").read()
        if b[:4] != b"RRM1":
            raise SystemExit("rrgroup: %s is no module" % p)
        name = [s for s in BLOCK if sidx[s] == b[6]]
        if not name:
            raise SystemExit("rrgroup: %s's slot %d is not in the module "
                             "block" % (p, b[6]))
        if name[0] in mods:
            raise SystemExit("rrgroup: two modules for slot %s" % name[0])
        mods[name[0]] = (b[4], b)
    ms, img = image(mods, offs, fid)
    zi = os88lz.compress(img, fid, tight=True)
    if os88lz.decompress(zi, fid, len(img)) != img:
        raise SystemExit("rrgroup: THE IMAGE did not round-trip")
    if os88lz.in_place_margin(img, fid, packed=zi):
        raise SystemExit("rrgroup: THE IMAGE's stream wants an in-place margin")
    n = len(ents) + 1 + len(ms)
    at = GH_SIZE + GE_SIZE * n + pad
    tab, streams = [], []
    for kind, dest, x, mid, b, p in ents:
        z = pack(b, fid, p)
        tab.append(struct.pack("<BBHHHHBB", kind, dest, x, len(b), len(z),
                               at & 0xFFFF, mid, at >> 16))
        streams.append(z)
        at += len(z)
    ioff = at
    tab.append(struct.pack("<BBHHHHBB", ord("I"), k["RRS_W1"],
                           (len(img) >> 16) | (len(zi) >> 16) << 8,
                           len(img) & 0xFFFF, len(zi) & 0xFFFF,
                           at & 0xFFFF, 0, at >> 16))
    for s, mid, fl, ln in ms:
        tab.append(struct.pack("<BBHHHHBB", 0, sidx[s], fl, ln, 0,
                               offs[s] & 0xFFFF, mid, offs[s] >> 16))
    streams.append(zi)
    total = at + len(zi)
    if total >= GMAX:
        raise SystemExit("rrgroup: %d bytes - an offset is 24 bits" % total)
    out = b"RG" + bytes([VER, n]) + struct.pack("<I", total) + \
        b"".join(tab) + bytes(pad) + b"".join(streams)
    assert len(out) == total
    return out, ioff


def parse(b):
    """[(kind, dest, X, len, packed, soff, id)] of the everything part,
    THE IMAGE's length and packed bytes whole (24 bits)."""
    if b[:3] != b"RG" + bytes([VER]):
        raise ValueError("not the everything part (v%d)" % VER)
    n = b[3]
    out = []
    for i in range(n):
        kind, dest, x, ln, pk, slo, mid, shi = struct.unpack_from(
            "<BBHHHHBB", b, GH_SIZE + GE_SIZE * i)
        if kind == ord("I"):
            ln |= (x & 0xFF) << 16
            pk |= (x >> 8) << 16
        out.append((kind, dest, x, ln, pk, slo | shi << 16, mid))
    return out


def unpack(b, fmt):
    """[(entry, bytes)] - every stream expanded (the host's reading); a
    module entry's bytes are its image out of THE IMAGE, filter undone."""
    fid = fid_of(fmt)
    es = parse(b)
    out, img = [], None
    for e in es:
        if e[0] == ord("I"):
            img = os88lz.decompress(b[e[5]:e[5] + e[4]], fid, e[3])
            out.append((e, img))
        elif e[0] == 0:
            m = img[e[5]:e[5] + e[3]]
            out.append((e, os88lz.bcj_decode(m) if e[2] & FL_E8 else m))
        else:
            out.append((e, os88lz.decompress(b[e[5]:e[5] + e[4]], fid, e[3])))
    return out


# --- THE KITS ----------------------------------------------------------------
def kit_member(path, k):
    """(key, kind letter, id, bytes) of one kit member."""
    b = open(path, "rb").read()
    if b[:4] == b"RRM1":
        return "D:%d" % b[4], "D", b[4], b
    if b[:2] == b"RR" and len(b) > 6 and b[3] == 1 and chr(b[2]) == "F":
        return "F:%d" % b[6], "F", (k["RRM_VID"], k["RRM_VIDC"],
                                    k["RRM_VP"])[b[6]], b
    if b[:2] == b"RR" and len(b) > 6 and b[3] == 1 and chr(b[2]) in "HL":
        return "C:" + chr(b[2]), "C", b[2], b
    raise SystemExit("rrgroup: %s is no kit member (a delta, a pilot store, "
                     "a composer)" % path)


def kit_runs(keys, k, gen=None):
    """[(label, R3D id, first, count)] - each machine's members, which must
    lie together in the file (rrbudget.MACHINES, MACHINE_BLK; the CGA's store
    by the build's RRCGAD, rrbudget.cgad)."""
    import rrbudget
    rrbudget.cgad(gen)
    out = []
    for label, (vn, rn) in rrbudget.MACHINES:
        _c, letter, st = rrbudget.MACHINE_BLK[label]
        want = {"F:%d" % st, "C:" + letter}
        if k[vn] != k["RRM_VID"]:
            want.add("D:%d" % k[vn])
        if k[rn] != k["RRM_R3D"]:
            want.add("D:%d" % k[rn])
        at = [i for i, key in enumerate(keys) if key in want]
        if len(at) != len(want):
            raise SystemExit("rrgroup: kits: %s needs %s and the kits hold %s"
                             % (label, sorted(want), keys))
        if at[-1] - at[0] + 1 != len(at):
            raise SystemExit("rrgroup: kits: %s's members do not lie together "
                             "(%s) - one read a door" % (label, at))
        out.append((label, k[rn], at[0], len(at)))
    return out


def build_kits(paths, k, fmt, gen=None):
    fid = fid_of(fmt)
    ms = [kit_member(p, k) + (p,) for p in paths]
    keys = [m[0] for m in ms]
    runs = kit_runs(keys, k, gen)
    out, tab = bytearray(), []
    for key, kind, mid, b, p in ms:
        z = pack(b, fid, p)
        out += bytes(-len(out) % 16)
        tab.append((key, kind, mid, len(b), len(z), len(out) // 16, p))
        out += z
    if len(out) >= 0x100000:
        raise SystemExit("rrgroup: kits: %d bytes - a member's paragraph is a "
                         "word" % len(out))
    return bytes(out), tab, runs


def kits_inc(tab, runs, fmt):
    lines = ["; GENERATED by tools/rrgroup.py kits: never edit, never commit.",
             "; THE KITS (REGULUS-SPEC 7.6): a member each its own stream from "
             "a paragraph of the",
             "; part; a machine's members lie together and are ONE read.",
             "RRKIT_FMT equ %d ; the door's streams' format (make RRZ=)"
             % fid_of(fmt),
             "RRKIT_N equ %d" % len(tab)]
    for i, (key, kind, mid, ln, pk, para, p) in enumerate(tab):
        if kind == "C":
            lines.append("RRKIT_CK%s equ %d ; the composer '%s', alone "
                         "(rr_ckld)" % (chr(mid), i, chr(mid)))
    lines.append("%macro RR_KTAB 0 ; db kind, id; dw bytes, packed, "
                 "paragraph")
    for key, kind, mid, ln, pk, para, p in tab:
        lines.append("    db '%s', %d\n    dw %d, %d, %d ; %s" % (
            kind, mid, ln, pk, para, os.path.basename(p)))
    lines.append("%endmacro")
    lines.append("%macro RR_KRUN 0 ; db the machine's R3D id, its first "
                 "member, their count, 0")
    for label, rid, first, n in runs:
        lines.append("    db %d, %d, %d, 0 ; %s" % (rid, first, n, label))
    lines.append("%endmacro")
    lines.append("RRKIT_NRUN equ %d" % len(runs))
    return "\n".join(lines) + "\n"


def every_inc(b, ioff):
    es = parse(b)
    ii = [i for i, e in enumerate(es) if e[0] == ord("I")][0]
    ni = len(es) - ii
    return ("; GENERATED by tools/rrgroup.py every: never edit, never commit.\n"
            "; THE EVERYTHING PART (REGULUS-SPEC 7.6): SECTION A - the table, "
            "the bases'\n; and the data's streams - is its first RREV_ALEN "
            "bytes; THE IMAGE follows.\n"
            "RREV_ALEN equ %d\nRREV_N equ %d\nRREV_NI equ %d ; THE IMAGE's "
            "entry and its modules', the table's last\n"
            "RREV_IPK equ %d ; THE IMAGE's stream, bytes (at RREV_ALEN): the "
            "door's one bar\n; is sized off it before section A's table is "
            "read (7.6.10)\n"
            "RREV_APK equ %d ; SECTION A's members' streams, bytes: what "
            "their OSAPI_DECOMPs\n; report to that bar (7.6.10)\n"
            "RREV_IE8 equ %d ; a sixteenth of every filtered module of THE "
            "IMAGE: what rr_gread\n; feeds that bar as it undoes each one's "
            "filter (7.6.10)\n"
            % (ioff, len(es), ni, es[ii][4], sum(e[4] for e in es[:ii]),
               sum(e[3] >> 4 for e in es[ii + 1:] if e[2] & 1)))


def write_if(path, txt):
    """(always written: the part and its include are one make target)"""
    open(path, "w", encoding="utf-8").write(txt)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", nargs="?", choices=("every", "kits"))
    ap.add_argument("-o", dest="out")
    ap.add_argument("--fmt", default="lzb", choices=("lz4", "lzb"))
    ap.add_argument("--gen", default=os.path.join(ROOT, "build", "rrgen"))
    ap.add_argument("--layout")
    ap.add_argument("--emit")
    ap.add_argument("--base", action="append", default=[])
    ap.add_argument("--list")
    ap.add_argument("--pad-to", type=int, default=0,
                    help="zeros between the table and the streams to make "
                    "the part this many bytes (a TEST's section A past "
                    "64KB: make RRGPAD=N, never shipped)")
    ap.add_argument("members", nargs="*")
    a = ap.parse_args()
    k = equs()
    if a.list:
        b = open(a.list, "rb").read()
        for e, m in unpack(b, a.fmt):
            print("kind %-3s dest %3d X %5d  %6d -> %6d at %6d  id %d" % (
                chr(e[0]) if e[0] else "mod", e[1], e[2], e[3], e[4], e[5],
                e[6]))
        return 0
    if a.what == "kits":
        out, tab, runs = build_kits(a.members, k, a.fmt, a.gen)
        open(a.out, "wb").write(out)
        if a.emit:
            write_if(a.emit, kits_inc(tab, runs, a.fmt))
        print("rrgroup: %s: %d members, %d bytes; %s" % (
            os.path.basename(a.out), len(tab), len(out), "; ".join(
                "%s %d" % (lb, (tab[f + n - 1][5] * 16 + tab[f + n - 1][4])
                           - tab[f][5] * 16) for lb, _r, f, n in runs)))
        return 0
    mods = [p for p in a.members if open(p, "rb").read(4) == b"RRM1"]
    datas = [p for p in a.members if p not in mods]
    out, ioff = build_every(a.base, datas, mods, k, a.fmt, a.gen, a.layout)
    if a.pad_to > len(out):
        out, ioff = build_every(a.base, datas, mods, k, a.fmt, a.gen,
                                a.layout, a.pad_to - len(out))
    unpack(out, a.fmt)                          # (the round trip, every member)
    open(a.out, "wb").write(out)
    if a.emit:
        write_if(a.emit, every_inc(out, ioff))
    es = parse(out)
    im = [e for e in es if e[0] == ord("I")][0]
    print("rrgroup: %s: %d bytes - section A %d (%s), THE IMAGE %d -> %d" % (
        os.path.basename(a.out), len(out), ioff,
        ", ".join("%s %d->%d" % (chr(e[0]), e[3], e[4]) for e in es
                  if e[0] not in (0, ord("I"))), im[3], im[4]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
