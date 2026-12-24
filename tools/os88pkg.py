#!/usr/bin/env python3
"""os88pkg: validate a .o88 v3 package and write it.

    python3 tools/os88pkg.py IN.bin -o OUT.o88 [--part P.bin ...]

IN.bin is the package assembled at org 0 (the only assembly there is).

**PARTS (SPEC.md 20.12).** `--part` appends a separately assembled binary
after the image on a 16-byte PARAGRAPH (SPEC.md 20.12.2), and fills in the row the package reserved for
it in its OWN PART TABLE - which lives in the image, at a label the package
named, found here by an eight-byte magic. The kernel never sees that table:
all it learns is flags bit 2, which says the file is longer than the image on
purpose. Everything else is `apps/os88parts.inc`'s and the package's.

**v3 has no relocation table.** Since SPEC.md 20.1 a package owns a SEGMENT:
it links at zero, the loader puts it on a paragraph boundary and hands it its
own CS/DS, so nothing in the image depends on where it landed. That retires
the whole v2 machinery - the dual assembly at 0xB000/0xB800, the diff scan,
the byte-exact reconstruction check and the author rule about whole-word
package addresses - and with it the class of bug where an address folded into
a constant assembled cleanly and relocated wrong.

What is left is validation, which matters more than it used to: the header
now carries the three-byte DISPATCHER the kernel far-calls to reach any
callback (SPEC.md 20.2), and a package that does not carry it would send the
kernel into its data on the first paint. Any failure exits 1 with a message
on stderr; OUT.o88 is not written on failure.
"""
import argparse
import importlib
import os
import struct
import sys

HEADER_SIZE = 32
MAGIC = 0x384F            # 'O','8' little-endian
PKG_FMT = 13              # the format byte, and it is the API TABLE'S
                          # (SPEC.md 20.2.0): mirrors kernel/loader.inc and
                          # apps/os88api.inc, held by tests/unit/t_mirror.py
VERSION = PKG_FMT
ENTRY_MIN = 0x20          # first byte after the header
ENTRY_MIN_ICON = 0x60     # first byte after the embedded icon (flags bit 0)
ICON_END = 96             # header (32) + icon block (64)
ASSOC_SIZE = 16           # the association block (SPEC.md 54.6), flags bit 1
ASSOC_MAXN = 5            # ...holding a count byte and up to five extensions
GLYPH_SIZE = 16           # the document-glyph block (SPEC.md 54.3.2), flags
GLYPH_ROWS = 8            # bit 5: eight glyph bytes, one a row, then eight
                          # reserved - sixteen so the clear prefix stays a
                          # multiple of 16 (SPEC.md 20.13.1)
PKG_GLYPH_BIT = 0x20      # ...and the bit itself
STIK_SIZE = 192           # the STICKY APP CARD (SPEC.md 110.12), flags bit 7:
STIK_BIT = 0x80           # 'SA', version, 0, a 24-byte name, a 36-byte
STIK_MAGIC = b"SA"        # description and a 32x32 picture (128 bytes),
STIK_VER = 1              # after the rest of the clear prefix
STIK_NAME = (4, 24)       # (offset, field size) - NUL-padded, so the text is
STIK_DESC = (28, 36)      # at most one byte shorter than the field
OP_SECMAX = 1920          # apps/os88parts.inc's: the carve's ceiling in
                          # sectors, packed and unpacked (SPEC.md 20.12.11)
OP_PARTMAX = 0xFE00       # ...and ONE part's: op_size rounds a row's length
                          # up to a sector in a word and refuses the carry
APP_MAX_SIZE = 0xFE00     # image + bss budget: 63.5KB (SPEC.md 20.1.1 -
                          # one segment, less what roundup512 in a word
                          # cannot hold; the region is a heap claim, so the
                          # real limit is also whatever the heap has
                          # contiguous)
DISPATCH = bytes((0xFF, 0xD5, 0xCB))         # call bp / retf, at +12..+14
STK_CLASS_MAX = 4                            # ...and +15 is the STACK CLASS
                                             # (SPEC.md 8.7), an index into the
                                             # kernel's sch_clsbytes. It was the
                                             # dispatcher's PAD and this check
                                             # required it to be 0, which is
                                             # exactly why the field could be
                                             # given a meaning without moving
                                             # the header version - and exactly
                                             # why this line had to move with it
PARTS_MAGIC = b"O88PARTP"  # the part table's head, INSIDE the image (20.12.3),
                           # with `off` in 16-byte PARAGRAPHS (20.12.2.1)
PARTS_MAGIC_512 = b"O88PARTS"   # ...the table before SPEC.md 20.12.2.1, `off`
                                # in 512-byte sectors. READ (part_table) so a
                                # file packed before still decodes; never
                                # PACKED - a package that carries it was
                                # assembled against an older os88parts.inc
PARTS_GRAN = {PARTS_MAGIC: 16, PARTS_MAGIC_512: 512}
PARTS_HDR = 10             # magic(8) + count(1) + format(1)
PART_ROW = 8               # kind(1) flags(1) off(2, 16-byte units)
                           # len(2) zkb(2)
PART_ALIGN = 16            # every part starts on a PARAGRAPH of the file
                           # (SPEC.md 20.12.2) - see the layout comment in
                           # main(). It was 512 until 20.12.2.1
PK_SEG, PK_ASSET = 0, 1
OPF_XMS, OPF_ZERO, OPF_OPT, OPF_LAZY, OPF_COMP = 1, 2, 4, 8, 16
OPF_FETCHED = 32                # RUNTIME ONLY (SPEC.md 20.12.7.4): op_fetch
                                # sets it and op_drop clears it, so a row that
                                # arrived with it set would read as a part
                                # already in memory. It is deliberately NOT in
                                # OPF_ALL, which is what refuses it here.
OPF_ZFILL = 64                  # an EAGER OP_COMP row stored as TWO streams
                                # and a head saying where each lands, every
                                # byte they do not write being ZERO (SPEC.md
                                # 20.12.7.5): op_unpack fills it and this tool
                                # cuts the streams round the zeros
OPF_ARENA = 64                  # ...THE SAME BIT, on an OP_LAZY row: the
                                # part is fetched into the package's ONE arena
                                # claim rather than one of its own (SPEC.md
                                # 20.12.16). OP_ZFILL is an EAGER row's and
                                # OP_ARENA a lazy row's, so OP_LAZY says which
                                # the bit means - bit 7 is OP_BIG's. The arena
                                # is the standard's business at run time, so
                                # this tool only keeps OP_ZFILL off a lazy row
OPF_BIG = 128                   # the row's lengths are 20 BITS, their high
                                # bits in its `kind` byte: bits 4-7 `len`'s
                                # 16-19, bits 1-3 the packed length's 16-18
                                # (SPEC.md 20.12.15)
OP_BIGMAX = 983040              # ...an OP_BIG row's `len` at most
                                # (OP_SECMAX sectors; t_mirror holds it to
                                # the include's)
OP_BIGPK = 0x80000              # ...and its packed length under this
OP_SPENT = 0xFFFF               # os88parts.inc's: what op_drop leaves in zkb
OPF_ALL = (OPF_XMS | OPF_ZERO | OPF_OPT | OPF_LAZY | OPF_COMP | OPF_ZFILL |
           OPF_BIG)


def row_kind(b: int) -> int:
    """A row's `kind`, out of its byte - bit 0 (SPEC.md 20.12.15)"""
    return b & 1


def row_lens(b0: int, plen: int, pzkb: int, pflags: int):
    """(unpacked, packed-or-None) of a FILED row, 20 bits where OP_BIG says
    so (SPEC.md 20.12.15). `packed` is None on a plain row"""
    if pflags & OPF_BIG:
        plen |= (b0 >> 4) << 16
        pzkb |= ((b0 >> 1) & 7) << 16
    return plen, (pzkb if pflags & OPF_COMP else None)
PART_FMT_AT = PARTS_HDR - 1     # the table's reserved byte, which is the
                                # FORMAT the OP_COMP rows use (SPEC.md
                                # 20.12.7). It is the package's own scope, so
                                # a compressed PART needs nothing of the
                                # header's flags and nothing of the kernel's


def fail(msg: str) -> None:
    print(f"os88pkg: error: {msg}", file=sys.stderr)
    sys.exit(1)


def parse_name(raw: bytes) -> str:
    """16 name bytes: printable ASCII, NUL padding, at least one char."""
    for b in raw:
        if b != 0 and not (0x20 <= b <= 0x7E):
            fail(f"name contains non-printable byte 0x{b:02X}")
    name = raw.split(b"\0", 1)[0]
    if not name:
        fail("name field is empty")
    if len(name) > 15:
        fail("name is 16 bytes with no NUL; the field is NUL-padded, max 15 chars")
    if any(b for b in raw[len(name):]):
        fail("name field has non-NUL bytes after the terminator")
    return name.decode("ascii")


def read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        fail(f"cannot read {path}: {e}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Validate an os8088 v3 package and write the .o88 file.")
    ap.add_argument("input", metavar="IN.bin",
                    help="flat binary assembled at org 0")
    ap.add_argument("-o", "--output", metavar="OUT.o88", required=True,
                    help="package file to write on success")
    ap.add_argument("--compress", metavar="FMT", nargs="?", const="lz4",
                    choices=("lz4", "lzb", "none"), default=None,
                    help="compress the image, unpacked by the loader "
                         "(docs/plans/O88-COMPRESSION-PLAN.md 7). The header, icon "
                         "and association block stay in the CLEAR - the mount "
                         "reads them from the first sector and must not have "
                         "to decompress to harvest an icon. `image` keeps "
                         "meaning the UNPACKED size, which is what the loader "
                         "sizes the region from; the file becomes shorter "
                         "than it, which flags bit 3 is what permits")
    ap.add_argument("--compress-if", metavar="FMT", dest="compress_if",
                    choices=("lz4", "lzb", "none"), default=None,
                    help="...the same thing, SOFTLY: compress when it pays "
                         "and is safe, and write the package PLAIN with a "
                         "line saying why when it does not. This is what a "
                         "FLEET-WIDE flag needs - `make PKGZ=lz4` compresses "
                         "two dozen packages and a few of them are legitimately "
                         "better off plain - where --compress above stays "
                         "strict, because there the refusal is the answer to a "
                         "question somebody asked")
    ap.add_argument("--part-compress", metavar="FMT", dest="part_compress",
                    choices=("lz4", "lzb"), default="lz4",
                    help="the format an OP_COMP part uses (SPEC.md 20.12.7), "
                         "default lz4. WHICH parts is the package's own "
                         "decision - the flag is on the row - and this only "
                         "says how. It is written into the part table's own "
                         "format byte, so a compressed PART is independent of "
                         "whether the IMAGE is compressed - and both may be: "
                         "the image's packed length then rides the link word "
                         "(SPEC.md 20.13.8)")
    ap.add_argument("--part-packer", metavar="TOOL.py", dest="part_packer",
                    default=None,
                    help="pack every OP_COMP part with a packer of the "
                         "package's OWN, whose decoder it carries "
                         "(OP_UNPACKER, SPEC.md 20.12.7.8): TOOL.py has "
                         "part(bytes, a directory it may keep things in), "
                         "unpack(stream, length) and ahead(stream, length), "
                         "which must be 0. In place of --part-compress; no "
                         "row may be OP_ZFILL")
    ap.add_argument("--part-deep", dest="part_deep", action="store_true",
                    help="pack every OP_COMP part with LZB's FRONTIER parse "
                         "(tools/os88lz.py lzb_compress's `deep`, at "
                         "os88lz.LZB_DEEP candidates a position; SPEC.md "
                         "20.12.7.6): the same format and the same decoder, a "
                         "smaller stream. With --part-compress lzb only. Not "
                         "given, a package's parts are packed as they always "
                         "were, byte for byte")
    ap.add_argument("--part-nofilter", metavar="ROW", dest="part_nofilter",
                    type=int, action="append", default=[],
                    help="never give OP_COMP row ROW the near-call filter "
                         "(SPEC.md 20.13.9). Every compressed row takes it "
                         "when it makes the stream shorter, because every "
                         "decoder that reads a part knows it; this is the "
                         "door for one that does not")
    ap.add_argument("--part-dict", metavar="ROW=FILE", dest="part_dict",
                    action="append", default=[],
                    help="pack OP_COMP row ROW against FILE's bytes as a "
                         "PRESET DICTIONARY (SPEC.md 20.12.7.7): LZB, never "
                         "filtered, decoded with the dictionary in front "
                         "(OSAPI_DECOMP's DI, SPEC.md 20.13.3) - which the "
                         "package's own op_fetch puts there (OP_WANT_DICT). "
                         "Every other row is packed as before")
    ap.add_argument("--part-data", metavar="PART.bin", dest="part_data",
                    action="append", default=[],
                    help="PART.bin, also given with --part, holds DATA and no "
                         "code: the surviving-far-call gate passes it over, "
                         "since data can spell `9A lo hi <KERNEL_SEG>` by "
                         "chance (SPEC.md 20.3.3). Name only a part no CPU "
                         "executes")
    ap.add_argument("--part-alias", dest="part_alias", action="store_true",
                    help="a LAZY row whose payload equals an earlier lazy "
                         "row's - the same bytes, the same flags - takes that "
                         "row's paragraphs instead of its own: its off, len "
                         "and zkb are the earlier row's (SPEC.md 20.12.17). "
                         "A carved row never shares, the carve being one "
                         "contiguous read. Not given, every row has bytes of "
                         "its own, as it always had")
    ap.add_argument("--part", metavar="PART.bin", action="append", default=[],
                    help="append a part after the image, 16-aligned, and "
                         "fill its row in the package's own part table. One "
                         "per FILE-BACKED row, in table order; a row with no "
                         "file bytes (OP_ZERO) takes none (SPEC.md 20.12)")
    args = ap.parse_args()

    a = read_file(args.input)
    if len(a) < HEADER_SIZE:
        fail(f"file is {len(a)} bytes; header alone is {HEADER_SIZE}")

    (magic, version, flags, link, entry, image, bss) = \
        struct.unpack_from("<HBBHHHH", a, 0)
    name = parse_name(a[16:32])

    if magic != MAGIC:
        fail(f"bad magic 0x{magic:04X} (want 0x{MAGIC:04X} 'O8')")
    if version != VERSION:
        fail(f"bad version {version} (want {VERSION}; rebuild against the "
             "v3 os88api.inc)")
    if flags & 0x18:
        fail(f"flags 0x{flags:02X} has reserved bits set (bits 3-4 are this "
             f"tool's to set; bit 6 is OS88_F_DESK, SPEC.md 11.103.9, and "
             f"bit 7 OS88_F_STIK, SPEC.md 110.12)")
    if link != 0:
        fail(f"bad link base 0x{link:04X}: a v3 package links at org 0")
    if a[12:15] != DISPATCH:
        fail("header offset 12 is not the dispatcher `call bp / retf` - "
             "the OS88_HEADER macro emits it, so this image was built "
             "against an older os88api.inc")
    if a[15] & 0x3F > STK_CLASS_MAX:      # bits 7, 6: OS88_HIGH, OS88_HIGHMEM
        fail(f"header offset 15 is stack class {a[15]}, and the kernel "
             f"publishes {STK_CLASS_MAX + 1} of them (0..{STK_CLASS_MAX}, "
             "SPEC.md 8.7). The kernel answers an unknown index with the "
             "largest class rather than refusing the launch, so this is a "
             "BUILD-time complaint about a package that means something by "
             "the byte - not a load-time one")
    if flags & 4:
        if image > len(a):
            fail(f"image size field {image} is past the file's {len(a)} bytes")
    elif image != len(a):
        fail(f"image size field {image} != actual file size {len(a)}")
    if args.part and not flags & 4:
        fail(f"{len(args.part)} --part argument(s) but flags bit 2 is clear - "
             "OS88_PARTS_BEGIN sets it, so this image has no part table "
             "(SPEC.md 20.12)")
    # The association block (SPEC.md 54.6) follows the icon, or the header when
    # there is none - so it moves where the code can start. This is the whole
    # of the format change and it needs NO version bump: everything an older
    # kernel reads is unmoved, and LD_H_ENTRY is absolute, so where the code
    # begins is told rather than derived.
    assoc_base = ICON_END if flags & 1 else HEADER_SIZE
    entry_min = ICON_END if flags & 1 else ENTRY_MIN
    if flags & 2:
        entry_min = assoc_base + ASSOC_SIZE
        if image < entry_min:
            fail(f"flags bit 1 set but the image is {image} bytes; the "
                 f"association block needs at least {entry_min}")
        n = a[assoc_base]
        if n > ASSOC_MAXN:
            fail(f"association block declares {n} extensions, at most "
                 f"{ASSOC_MAXN} fit")
        for i in range(n):
            ext = a[assoc_base + 1 + 3 * i:assoc_base + 4 + 3 * i]
            if any(not 0x20 <= b <= 0x7E for b in ext):
                fail(f"association {i}: extension bytes must be printable")
            if ext.decode("ascii") != ext.decode("ascii").upper():
                fail(f"association {i}: {ext!r} must be uppercase - the mount "
                     f"compares exactly (SPEC.md 19.1)")
            if ext == b"O88":
                fail("association: O88 cannot be declared - a package is "
                     "never opened through an association")
    # The document glyph (SPEC.md 54.3.2) follows the association block: the
    # 8x8 a document of this program wears, shipped rather than reduced out
    # of the icon. It wants BOTH bits in front of it - a glyph for the
    # documents of a program with no icon, or one that declares nothing,
    # has no consumer - and it may not be blank, because all-zero is the
    # kernel's UNRESOLVED sentinel and would silently mean 'reduce after all'.
    if flags & PKG_GLYPH_BIT:
        if flags & 3 != 3:
            fail(f"flags 0x{flags:02X}: bit 5 (a shipped document glyph) needs "
                 f"bits 0 and 1 beside it - an icon to stand in for and a "
                 f"declaration to name the documents (SPEC.md 54.3.2)")
        glyph_base = entry_min
        entry_min = glyph_base + GLYPH_SIZE
        if image < entry_min:
            fail(f"flags bit 5 set but the image is {image} bytes; the "
                 f"document-glyph block needs at least {entry_min}")
        if not any(a[glyph_base:glyph_base + GLYPH_ROWS]):
            fail("the document glyph is all zero - that is the UNRESOLVED "
                 "sentinel (SPEC.md 54.2), so the kernel would reduce the icon "
                 "after all. Draw one, or clear flags bit 5")
        if any(a[glyph_base + GLYPH_ROWS:glyph_base + GLYPH_SIZE]):
            fail("the document-glyph block's eight reserved bytes must be 0")
    # The Sticky App card (SPEC.md 110.12) follows whatever of the above the
    # flags declare - so it is the LAST block of the clear prefix, and every
    # reader that already knew the prefix finds its own blocks where they were.
    if flags & STIK_BIT:
        stik_base = entry_min
        entry_min = stik_base + STIK_SIZE
        if image < entry_min:
            fail(f"flags bit 7 set but the image is {image} bytes; the "
                 f"Sticky App card needs at least {entry_min}")
        msg = stik_card_problem(a[stik_base:entry_min])
        if msg:
            fail(f"the Sticky App card at +{stik_base}: {msg}")
    if not (entry_min <= entry < image):
        fail(f"entry +0x{entry:04X} outside [0x{entry_min:04X}, "
             f"0x{image:04X})")
    if image + bss > APP_MAX_SIZE:
        fail(f"image {image} + bss {bss} = {image + bss} exceeds "
             f"budget 0x{APP_MAX_SIZE:04X} ({APP_MAX_SIZE})")
    if flags & 1 and image < ICON_END:
        fail(f"flags bit 0 set but image is {image} bytes; the embedded "
             f"icon needs at least {ICON_END}")

    # THE SURVIVING-FAR-CALL GATE (SPEC.md 20.3.3): every far call into
    # KERNEL_SEG in the image and its parts lands on a published cell, and -
    # once T5's door is switched on - on no rare one.
    data = {os.path.normpath(p) for p in args.part_data}
    stray = data - {os.path.normpath(p) for p in args.part}
    if stray:
        fail("--part-data %s is no --part of this package" % ", ".join(sorted(stray)))
    code = [p for p in args.part if os.path.normpath(p) not in data]
    farcall_gate([args.input] + code, [a] + [read_file(p) for p in code])

    out = bytearray(a)
    if args.compress and args.compress_if:
        fail("--compress and --compress-if are the same decision taken two "
             "ways; give one")
    zfmt, zsoft = None, False
    if args.compress and args.compress != "none":
        zfmt = args.compress
    elif args.compress_if and args.compress_if != "none":
        zfmt, zsoft = args.compress_if, True
    table, rows = find_parts(a, image, flags)
    timage = out                            # where report_parts reads the table
    if table is None:
        if args.part:
            fail("--part given but the image carries no 'O88PARTP' table - "
                 "bracket one with OS88_PARTS_BEGIN (SPEC.md 20.12.3)")
        if zfmt:
            z = compress_image(out, image, bss, flags, zfmt, soft=zsoft)
            if z is not None:
                out = z
    else:
        if args.part_deep and args.part_compress != "lzb":
            fail("--part-deep is LZB's parse and --part-compress is "
                 f"{args.part_compress} (SPEC.md 20.12.7.6)")
        pdict = {}
        for spec in args.part_dict:
            row, eq, path = spec.partition("=")
            if not eq or not row.isdigit() or not path:
                fail(f"--part-dict {spec!r}: ROW=FILE (SPEC.md 20.12.7.7)")
            if args.part_compress != "lzb":
                fail("--part-dict is an LZB stream's and --part-compress is "
                     f"{args.part_compress} (SPEC.md 20.12.7.7)")
            d = read_file(path)
            if not d or len(d) % 16 or len(d) >= 0x10000:
                fail(f"--part-dict {spec!r}: {len(d)} bytes - a dictionary "
                     "is whole paragraphs, under 64KB (SPEC.md 20.12.7.7)")
            pdict[int(row)] = d
        if args.part_packer and (args.part_deep or pdict):
            fail("--part-packer with --part-deep or --part-dict, which are "
                 "LZB's (SPEC.md 20.12.7.8)")
        lay_out_parts(out, table, rows, args.part,
                      own_packer(args.part_packer, args.output) if args.part_packer
                      else args.part_compress,
                      args.part_nofilter, args.part_deep, pdict, args.part_alias)
        if zfmt:
            z = compress_parted(out, image, bss, flags, table, rows, zfmt,
                                soft=zsoft)
            if z is not None:
                out, timage = z

    try:
        with open(args.output, "wb") as f:
            f.write(out)
    except OSError as e:
        fail(f"cannot write {args.output}: {e}")

    flags = out[3]                          # compress_image may have set bits
    icon = "yes" if flags & 1 else "no"
    assoc = a[assoc_base] if flags & 2 else 0
    glyph = "shipped" if flags & PKG_GLYPH_BIT else "reduced"
    print(f"os88pkg: {name!r} entry=+0x{entry:04X} image={image} bss={bss} "
          f"icon={icon} assoc={assoc} glyph={glyph} -> {args.output}")
    if table is not None:
        report_parts(timage, table, rows, args.part)
    return 0


# --- compression (docs/plans/O88-COMPRESSION-PLAN.md 7, 12.5) ----------------------
# The bytes the MOUNT reads stay in the clear. SPEC.md 18.3 step 4 harvests an
# icon out of a file's first sector and SPEC.md 54.6's association block sits
# beside it, so a compressed package still answers both without a decoder -
# which is what makes this change invisible to disk_mount, dsk_synth and the
# Disk window all at once.
PKG_COMP_BIT   = 0x08           # flags bit 3: the image is compressed
PKG_COMP_FMT   = 0x10           # flags bit 4: 0 = LZ4, 1 = LZB
                                # ...and NO MARGIN CONSTANT any more: the
                                # loader reads the file at roundup512(image -
                                # file) and the stream's own raw tail is what
                                # makes that enough (SPEC.md 20.13.7).
                                # os88lz.in_place_margin asserts it below


def farcall_gate(labels, blobs) -> None:
    """Refuse a far call tools/os88cells.py's gate refuses (SPEC.md 20.3.3).
    Outside an OS tree - no os88cells beside this file, no apps/os88api.inc -
    there is nothing to check against, and nothing is refused."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        # importlib, not `import`: os88vbundle.closure follows every import
        # statement, and os88cells reaches os88build and the emulator tools
        # behind it - which the encoder, battle-builder and precompiler
        # bundles must not carry. The gate needs apps/os88api.inc anyway.
        os88cells = importlib.import_module("os88cells")
        bad = os88cells.farcall_problems(dict(zip(labels, blobs)))
    except (ImportError, OSError):
        return
    if bad:
        fail("; ".join(bad))


def roundup(v: int, n: int) -> int:
    return (v + n - 1) // n * n


def clear_prefix(flags: int) -> int:
    """bytes at the front that must NOT be compressed - everything the mount
    reads out of the first sector without opening the file."""
    n = ICON_END if flags & 1 else HEADER_SIZE
    if flags & 2:
        n += ASSOC_SIZE
    if flags & PKG_GLYPH_BIT:
        n += GLYPH_SIZE         # SPEC.md 54.3.2: the mount reads it too
    if flags & STIK_BIT:
        n += STIK_SIZE          # SPEC.md 110.12: and so does the Sticky Apps
    return n                    # menu


def stik_card_at(flags: int) -> int:
    """where the Sticky App card starts: the clear prefix WITHOUT it."""
    return clear_prefix(flags & ~STIK_BIT)


def stik_card_problem(card: bytes):
    """None when `card` (192 bytes) is a card the kernel's menu takes, else
    why not - the SAME tests kernel/stikmenu.inc makes, so a package this
    passes is listed and one it refuses would have been skipped."""
    if len(card) != STIK_SIZE:
        return f"{len(card)} bytes, not {STIK_SIZE}"
    if card[0:2] != STIK_MAGIC or card[2] != STIK_VER or card[3] != 0:
        return "it does not start 'SA', 1, 0"
    for what, (off, size) in (("name", STIK_NAME), ("description", STIK_DESC)):
        field = card[off:off + size]
        if 0 not in field:
            return f"the {what} fills its {size} bytes with no NUL"
        text = field[:field.index(0)]
        if any(not 0x20 <= b <= 0x7E for b in text):
            return f"the {what} has a byte that is not printable ASCII"
        if any(field[len(text):]):
            return f"the {what} has bytes after its NUL"
        if what == "name" and not text:
            return "the name is empty"
    return None


def compress_image(out: bytearray, image: int, bss: int, flags: int,
                   fmt: str, soft: bool = False, packer=None):
    """Compress a package's image in place, or answer None.

    `soft` is what a FLEET-WIDE flag needs and `--compress` deliberately does
    not have: `make PKGZ=lz4` compresses two dozen packages and three of them
    are legitimately better off plain (parts, a file that grows, a layout that
    would make the loader claim more), so a refusal there has to be a line of
    output and not a stopped build. A per-package `--compress` stays STRICT,
    because there the refusal is the answer to a question somebody asked.

    `packer` swaps the ENCODER and nothing else - the refusals, the clear
    prefix, the flag bits and the in-place arithmetic all stay this function's.
    tests/lzcomp.py passes `os88lz.lzb_compress_machine` so that what the 8088
    is expected to write is derived from ONE statement of the rule rather than
    from a second copy of it in a test (SPEC.md 22.22.1).
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import os88lz

    def refuse(msg):
        if soft:
            print(f"os88pkg: NOT compressed: {msg}")
            return None
        fail(msg)

    if flags & 4:
        fail("internal: a package with parts is packed by compress_parted, "
             "which lays the parts out first (SPEC.md 20.13.8)")
    if flags & (PKG_COMP_BIT | PKG_COMP_FMT):
        return refuse(f"flags 0x{flags:02X} already has a compression bit set")
    if len(out) != image:
        fail(f"internal: file is {len(out)} bytes and image is {image}")

    fid = os88lz.LZ4 if fmt == "lz4" else os88lz.LZB
    pre = clear_prefix(flags)
    body = bytes(out[pre:])
    z = packer(body) if packer else os88lz.compress(body, fid, filt=True,
                                                     tight=True)
    if z is None:
        return refuse("the packer made nothing smaller of this image")
    if os88lz.decompress(z, fid, len(body)) != body:
        fail(f"{fmt} did not round-trip this image - tools/os88lz.py is the "
             "reference the kernel copies, so this is a bug there, not here")

    packed = pre + len(z)
    if packed >= image:
        return refuse(
            f"{fmt} makes this image LARGER ({packed} vs {image} bytes). "
            "Ship it uncompressed: the loader would spend cycles to read "
            "more sectors, which is the trade upside down")
    margin = os88lz.in_place_margin(body, fid, packed=z)
    if margin:
        fail(f"{fmt} needs {margin} bytes of in-place margin - a stream with "
             "a tail needs none (SPEC.md 20.13.7), so os88lz.py's cut is "
             "wrong and this is a bug there")

    # THE IN-PLACE LAYOUT HAS TO FIT THE REGION THE LOADER WAS GOING TO CLAIM
    # ANYWAY, and this side is what guarantees it - which is the whole reason
    # SPEC.md 21 step 4 needs no change at all. The loader reads the file at
    # R = roundup512(image - file) so it can expand downwards; if that does
    # not fit, the answer is to ship this package UNCOMPRESSED rather than to
    # make every launch on the machine claim a bigger region.
    r = roundup(image - packed, 512)
    if r + packed > roundup(image + bss, 512):
        return refuse(
            f"{fmt} saves {image - packed} bytes but its in-place layout "
            f"needs {r + packed} of the {roundup(image + bss, 512)}-byte "
            "region, so the loader would have to claim more. Ship it "
            "uncompressed - a package this marginal was not going to save a "
            "sector anyway")

    new = bytearray(out[:pre]) + z
    new[3] = flags | PKG_COMP_BIT | (PKG_COMP_FMT if fid == os88lz.LZB else 0)
    print(f"os88pkg: compressed {fmt}"
          f"{'+E8' if os88lz.is_filtered(z) else ''}: image {image} -> file {packed} bytes "
          f"({packed / image:.1%}), {pre} clear")
    return new


def compress_parted(out: bytearray, image: int, bss: int, flags: int,
                    table: int, rows: int, fmt: str, soft: bool = False):
    """Pack the IMAGE of a package with parts (SPEC.md 20.13.8), or answer None.

    `out` is the image with its parts already laid out behind it by
    lay_out_parts, the first at roundup512(image). Packing the image moves
    where the parts can start - and their offsets live in the table INSIDE
    the image being packed, which is the circularity that kept this refused.
    It is a fixed point and not a paradox: only the TABLE's `off` words move,
    every part moves by the same whole number of paragraphs, so the parts' bytes
    never change and a packed table differs from the last guess by a few
    bytes. So: guess the base off one pack, then pack again at each base
    until the packed image fits in front of it. The base only ever RISES, so
    it stops; where it would oscillate it settles on the larger, which fits
    by construction (the stream is then followed by padding).

    THE KERNEL HAS TO BE TOLD THE PACKED LENGTH, because with parts the file
    is not the image: it rides the LINK word (+4), which is zero on every
    other package and which ld_hdr_ok lets through only beside flags bits 2
    AND 3. Everything else is compress_image's rule - the clear prefix, the
    format bits, the in-place margin and the region it must fit - and a
    pack that saves no PARAGRAPH is declined: the parts would not move, so the
    file would not shrink, and every launch would pay the decode for nothing.
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import os88lz

    def refuse(msg):
        if soft:
            print(f"os88pkg: NOT compressed: {msg}")
            return None
        fail(msg)

    if flags & (PKG_COMP_BIT | PKG_COMP_FMT):
        return refuse(f"flags 0x{flags:02X} already has a compression bit set")
    fid = os88lz.LZ4 if fmt == "lz4" else os88lz.LZB
    pre = clear_prefix(flags)
    base0 = roundup(image, PART_ALIGN)
    filed = []
    for i in range(rows):
        o = table + PARTS_HDR + PART_ROW * i + 2
        poff = struct.unpack_from("<H", out, o)[0]
        if poff:
            filed.append((o, poff))

    def pack(delta):
        img = bytearray(out[:image])
        for o, poff in filed:
            struct.pack_into("<H", img, o, poff + delta)
        body = bytes(img[pre:])
        z = os88lz.compress(body, fid, filt=True, tight=True)
        if os88lz.decompress(z, fid, len(body)) != body:
            fail(f"{fmt} did not round-trip this image - tools/os88lz.py is "
                 "the reference the kernel copies, so this is a bug there")
        return img, body, z

    img, body, z = pack(0)
    if pre + len(z) >= image:
        return refuse(f"{fmt} makes this image no smaller")
    delta = (roundup(pre + len(z), PART_ALIGN) - base0) // PART_ALIGN
    if delta >= 0:
        return refuse(f"{fmt} packs this image to {pre + len(z)} bytes, which "
                      f"still starts the parts at paragraph {base0 // PART_ALIGN}: "
                      "the file would not shrink and every launch would pay "
                      "the decode")
    while True:
        img, body, z = pack(delta)
        packed = pre + len(z)
        if roundup(packed, PART_ALIGN) <= base0 + delta * PART_ALIGN:
            break
        delta += 1
        if delta >= 0:
            return refuse(f"{fmt} saves no paragraph of this image once its "
                          "part table is packed with it")
    margin = os88lz.in_place_margin(body, fid, packed=z)
    if margin:
        fail(f"{fmt} needs {margin} bytes of in-place margin - a stream with "
             "a tail needs none (SPEC.md 20.13.7), so os88lz.py's cut is "
             "wrong and this is a bug there")
    r = roundup(image - packed, 512)
    if r + packed > roundup(image + bss, 512):
        return refuse(
            f"{fmt} saves {image - packed} bytes but its in-place layout "
            f"needs {r + packed} of the {roundup(image + bss, 512)}-byte "
            "region, so the loader would have to claim more")
    base = base0 + delta * PART_ALIGN
    new = bytearray(img[:pre]) + z
    new[3] = flags | PKG_COMP_BIT | (PKG_COMP_FMT if fid == os88lz.LZB else 0)
    struct.pack_into("<H", new, 4, packed)        # LD_H_LINK: the packed image
    new.extend(b"\xE5" * (base - len(new)))       # padding is poison (above)
    new.extend(out[base0:])
    print(f"os88pkg: compressed {fmt}: image {image} -> {packed} bytes "
          f"({packed / image:.1%}), {pre} clear; parts {-delta} paragraph(s) "
          f"earlier, file {len(out)} -> {len(new)}")
    return new, img


def image_unwrap(blob: bytes) -> bytes:
    """A shipped `.o88` back to the IMAGE the loader will run.

    THE FILE STOPPED BEING THE IMAGE when compression shipped (SPEC.md 20.13),
    and every host-side gate that reads `build/*.o88` has to say which of the
    two it means. A gate comparing what is on a floppy against what the build
    produced wants the FILE; one checking a size field, a layout or an
    assembly against its source wants the IMAGE, and this is how it gets it.
    Returns `blob` unchanged when the package is not compressed, so a caller
    never has to ask first.
    """
    if len(blob) < HEADER_SIZE:
        return blob
    flags = blob[3]
    if not flags & PKG_COMP_BIT:
        return blob
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import os88lz
    image = struct.unpack_from("<H", blob, 8)[0]
    pre = clear_prefix(flags & ~(PKG_COMP_BIT | PKG_COMP_FMT))
    fid = os88lz.LZB if flags & PKG_COMP_FMT else os88lz.LZ4
    end = len(blob)
    out = bytearray(blob[:pre])
    out[3] = flags & ~(PKG_COMP_BIT | PKG_COMP_FMT)
    if flags & 4:
        # WITH PARTS the stream ends where the LINK word says (SPEC.md
        # 20.13.8), and what is returned is the IMAGE alone: the parts are
        # still read out of the FILE at the table's offsets, which name
        # paragraphs of the packed file. The link word goes back to zero, so the
        # header is a plain parted image's - which is what it describes now.
        end = struct.unpack_from("<H", blob, 4)[0]
        out[4:6] = b"\0\0"
    return bytes(out) + os88lz.decompress(blob[pre:end], fid, image - pre)


# --- parts (SPEC.md 20.12) ---------------------------------------------------
def part_table(img: bytes, end: int = None):
    """(offset of the part table in `img`, the granule its `off` counts in),
    or (None, None) - for a READER. Either magic: 'O88PARTP' (16, SPEC.md
    20.12.2) or 'O88PARTS' (512, a file packed before 20.12.2.1). Exactly one
    table, as find_parts insists at pack time; two is as bad as none."""
    end = len(img) if end is None else end
    hits = []
    for magic, gran in PARTS_GRAN.items():
        at = img.find(magic, 0, end)
        while at != -1:
            hits.append((at, gran))
            at = img.find(magic, at + 1, end)
    if len(hits) != 1:
        return None, None
    return hits[0]


def find_parts(a: bytes, image: int, flags: int):
    """Locate the package's own part table INSIDE the image.

    By a magic and not by a derived offset, so a package puts its table
    wherever it likes and there is no interaction with the icon or the
    association block. Exactly one occurrence, or this is not a table.
    """
    if not flags & 4:
        return None, 0
    if a.find(PARTS_MAGIC_512, 0, image) != -1:
        fail("the image carries an 'O88PARTS' table - `off` in 512-byte "
             "sectors, the layout before SPEC.md 20.12.2.1. This package was "
             "assembled against an older apps/os88parts.inc, whose reader "
             "expects that layout; rebuild it against the tree's, which lays "
             "parts on paragraphs and says so with 'O88PARTP'")
    hits = []
    at = a.find(PARTS_MAGIC, 0, image)
    while at != -1:
        hits.append(at)
        at = a.find(PARTS_MAGIC, at + 1, image)
    if not hits:
        fail("flags bit 2 is set but the image carries no 'O88PARTP' table. "
             "The flag and the table are one thing: the flag tells the KERNEL "
             "the file is longer than the image, and the table tells this "
             "tool where to write what it appends (SPEC.md 20.12)")
    if len(hits) > 1:
        fail(f"the image carries {len(hits)} 'O88PARTP' magics, at "
             f"{', '.join(hex(h) for h in hits)}. One package, one table - "
             "a second is either a copy or a literal that collided, and "
             "neither is safe to fill in")
    at = hits[0]
    n = a[at + PARTS_HDR - 2]
    if a[at + PART_FMT_AT] != 0:
        fail("the part table's format byte is not 0 - this tool writes it "
             "(SPEC.md 20.12.7) and a package lays it out as zero")
    if not 1 <= n <= 255:               # (the count is a byte; nothing past this tool
        fail(f"the part table declares {n} parts; 1..255")   # caps it - SPEC.md 20.12.4, 142.60.6)
    end = at + PARTS_HDR + PART_ROW * n
    if end > image:
        fail(f"the part table runs to {end}, past the image's {image} bytes")
    return at, n


def zfill_cut(body: bytes):
    """(S1, B, U) for an OP_ZFILL row (SPEC.md 20.12.7.5): stream 1 is
    body[:S1], stream 2 is body[B:U], and everything else is zero.

    U is where the trailing zeros start; B is the paragraph boundary at or
    below the END of the longest run of zeros before it, and S1 where that
    run starts - so the run is the HOLE and what follows U the TAIL. With no
    run that crosses a paragraph the hole is empty and B is 16: the row still
    drops its tail, which is the common case (a bss)."""
    u = len(body.rstrip(b"\0"))
    best, at = (0, 0, 0), 0
    while at < u:
        if body[at]:
            at += 1
            continue
        end = at
        while body[end] == 0:       # u ends on a non-zero byte, so this stops
            end += 1
        if end - at > best[0]:
            best = (end - at, at, end)
        at = end
    b = best[2] // 16 * 16
    if not best[0] or b <= best[1]:
        b = 16                      # no hole worth a stream: the tail alone
    s1 = len(body[:b].rstrip(b"\0"))
    return max(1, s1), b, u


def own_packer(path: str, where: str):
    """--part-packer's module (SPEC.md 20.12.7.8), and the directory the
    package is written to."""
    import importlib.util
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec = importlib.util.spec_from_file_location(
        os.path.splitext(os.path.basename(path))[0], path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.where = os.path.dirname(os.path.abspath(where))
    return m


def compress_own(i: int, body: bytes, packer):
    """compress_part with the package's own format: the same three refusals."""
    z = packer.part(body, packer.where)
    if z is None or len(z) >= len(body):
        fail(f"part {i}: {packer.__name__} makes it no smaller. Take OP_COMP "
             "off the row")
    if packer.unpack(z, len(body)) != body:
        fail(f"part {i}: {packer.__name__} did not round-trip")
    if packer.ahead(z, len(body)):
        fail(f"part {i}: the stream cannot be expanded over itself, which is "
             "how a part's claim is sized (SPEC.md 20.12.7.4)")
    print(f"os88pkg: part {i} packed by {packer.__name__}: {len(body)} -> "
          f"{len(z)} bytes ({len(z) / len(body):.1%})")
    return z, len(z)


def compress_part(i: int, body: bytes, fmt: str, filt: bool = True,
                  zfill: bool = False, deep: bool = False,
                  prefix: bytes = b""):
    """(the stream, its length) for an OP_COMP row - or a hard refusal.

    STRICT, like --compress and unlike --compress-if: the flag is on a row the
    package's author wrote, so a part that does not pay is an error rather than
    a line of output. The two refusals are the image's (SPEC.md 20.13.4)
    measured against a PART: it has to get smaller, and it has to round-trip
    through the reference decoder. It expands in place with no margin, as
    every stream does (SPEC.md 20.13.7), and that is asserted rather than
    measured.

    `filt`: the near-call filter is taken when it makes the stream shorter
    (SPEC.md 20.13.9). False only for a row whose reader has not learned the
    filter - none today; `--part-nofilter` is the door for one.

    `prefix`: `--part-dict`'s dictionary (SPEC.md 20.12.7.7): the stream is
    packed against it, never filtered, and round-trips WITH it in front.

    `deep`: LZB's frontier parse (`--part-deep`, SPEC.md 20.12.7.6), at
    os88lz.LZB_DEEP candidates a position. It changes the encoder's choices
    and nothing a decoder reads, so every check below is the same check.
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import os88lz
    if not isinstance(fmt, str):
        if zfill:
            fail(f"part {i}: --part-packer on an OP_ZFILL row, whose two "
                 "streams are the standard's (SPEC.md 20.12.7.8)")
        return compress_own(i, body, fmt)
    fid = os88lz.LZ4 if fmt == "lz4" else os88lz.LZB
    deep = os88lz.LZB_DEEP if deep else 0
    if zfill:
        if prefix:
            fail(f"part {i}: --part-dict on an OP_ZFILL row, whose two "
                 "streams land apart (SPEC.md 20.12.7.7)")
        return compress_zfill(i, body, fmt, fid, filt, deep)
    if prefix:
        if fid != os88lz.LZB:
            fail(f"part {i}: --part-dict with {fmt}: a dictionary is an LZB "
                 "stream's (SPEC.md 20.12.7.7)")
        z = os88lz.compress(body, fid, deep=deep, prefix=prefix)
    else:
        z = os88lz.compress(body, fid, filt=filt, deep=deep, tight=True)
    if os88lz.decompress(z, fid, len(body), prefix=prefix) != body:
        fail(f"part {i}: {fmt} did not round-trip - tools/os88lz.py is the "
             "reference the kernel copies, so this is a bug there, not here")
    if len(z) >= len(body):
        fail(f"part {i}: {fmt} makes it LARGER ({len(z)} vs {len(body)} "
             "bytes). Take OP_COMP off the row: the launch would spend cycles "
             "to read more sectors, which is the trade upside down")
    if os88lz.in_place_margin(body, fid, packed=z):
        fail(f"part {i}: the stream needs an in-place margin, which a stream "
             "with a tail cannot (SPEC.md 20.13.7) - a bug in os88lz.py")
    print(f"os88pkg: part {i} compressed {fmt}"
          f"{'+E8' if os88lz.is_filtered(z) else ''}"
          f"{' deep' if deep else ''}"
          f"{f' dict {len(prefix)}' if prefix else ''}: {len(body)} -> "
          f"{len(z)} bytes ({len(z) / len(body):.1%})")
    return z, len(z)


def compress_zfill(i: int, body: bytes, fmt: str, fid, filt: bool = False,
                   deep: int = 0):
    """An OP_ZFILL row's stored bytes (SPEC.md 20.12.7.5): the head
    S1, P1, B, S2, then stream 1 (body[:S1], landing at 0) and stream 2
    (body[B:B+S2], landing at B), every other byte of the row being zero."""
    import os88lz
    s1, b, u = zfill_cut(body)
    if u <= b:
        fail(f"part {i}: OP_ZFILL on {len(body)} bytes that end {len(body) - u} "
             "zeros early leaves no second stream - take the flag off, a part "
             "this small gains nothing from it (SPEC.md 20.12.7.5)")
    zs = []
    for piece in (body[:s1], body[b:u]):
        # each stream lands at offset 0 of its own window, and the near-call
        # filter counts positions from there on both sides (SPEC.md 20.13.9),
        # so each takes it on its own merits
        z = os88lz.compress(piece, fid, filt=filt, deep=deep, tight=True)
        if os88lz.decompress(z, fid, len(piece)) != piece:
            fail(f"part {i}: {fmt} did not round-trip - tools/os88lz.py is "
                 "the reference the kernel copies, so this is a bug there")
        if os88lz.in_place_margin(piece, fid, packed=z):
            fail(f"part {i}: a stream needs an in-place margin, which a "
                 "stream with a tail cannot (SPEC.md 20.13.7) - a bug in "
                 "os88lz.py")
        zs.append(z)
    # THE SECOND STREAM IS READ IN PLACE, from above where it is written: the
    # carve puts this row's stored bytes at least len - zkb + 1 bytes above
    # its landing (SPEC.md 20.12.7.1), so stream 2's input begins at or above
    # len - P2 + 1. The hole's fill and stream 1 end at B, so B + P2 <= len
    # is what keeps them off it - and stream 2's own input then ends past
    # len, beyond everything it writes.
    if b + len(zs[1]) > len(body):
        fail(f"part {i}: OP_ZFILL's second stream lands at {b} and packs to "
             f"{len(zs[1])}, past the row's {len(body)} - the fill below it "
             "would overrun its own input (SPEC.md 20.12.7.5)")
    out = (struct.pack("<HHHH", s1, len(zs[0]), b, u - b) + zs[0] + zs[1])
    if len(out) >= len(body):
        fail(f"part {i}: {fmt} makes it LARGER ({len(out)} vs {len(body)} "
             "bytes). Take OP_COMP off the row")
    print(f"os88pkg: part {i} compressed {fmt}: {len(body)} -> {len(out)} "
          f"bytes ({len(out) / len(body):.1%}): streams of {s1} and {u - b} "
          f"at 0 and {b}, and {len(body) - s1 - (u - b)} zero-filled")
    return out, len(out)


def lay_out_parts(out: bytearray, table: int, rows: int, parts,
                  part_fmt: str = "lz4", nofilt=(),
                  deep: bool = False, pdict=None, alias: bool = False) -> None:
    """Append each part on a paragraph (SPEC.md 20.12.2) and fill its row.

    THE ROWS AND THE PAYLOADS ARE NOT ONE LIST: a row with no file bytes
    (OP_ZERO) takes no --part, so the i'th --part is the i'th FILE-BACKED
    row and not the i'th row.
    """
    filed = []
    seen_xms = seen_lazy = seen_comp = False
    for i in range(rows):
        off = table + PARTS_HDR + PART_ROW * i
        kind, pflags, poff, plen, pzkb = struct.unpack_from("<BBHHH", out, off)
        if kind not in (PK_SEG, PK_ASSET):
            fail(f"part {i}: kind {kind}; 0 = SEGMENT, 1 = ASSET - and the "
                 "byte's other bits are this tool's to fill (SPEC.md "
                 "20.12.15)")
        if pflags & OPF_BIG and pflags & (OPF_ZERO | OPF_XMS | OPF_ZFILL):
            fail(f"part {i}: OP_BIG with OP_ZERO, OP_XMS, OP_ZFILL or "
                 "OP_ARENA (SPEC.md 20.12.15, 20.12.16)")
        if pflags & ~OPF_ALL:
            fail(f"part {i}: flags 0x{pflags:02X}; this toolchain writes "
                 "OP_XMS, OP_ZERO, OP_OPT and OP_LAZY (SPEC.md 20.12.4)")
        if pflags & OPF_XMS and kind != PK_ASSET:
            fail(f"part {i}: OP_XMS on a SEGMENT. Code has to be addressable "
                 "and extended memory is not (SPEC.md 41)")
        if (poff, plen) != (0, 0):
            fail(f"part {i}: off/len must be laid out as zeros - this tool "
                 "fills them in, because the assembler cannot know a "
                 "separately assembled module's length (SPEC.md 20.12.3)")
        if pflags & OPF_ZERO:
            if not pzkb:
                fail(f"part {i}: OP_ZERO with 0 KB is not a part")
        else:
            if pzkb:
                fail(f"part {i}: {pzkb} KB on a FILE-BACKED part. The carve is "
                     "contiguous - each part's bytes are followed by the next "
                     "part's - so a part that wants scratch beside it declares "
                     "a second, OP_ZERO part (SPEC.md 20.12.4)")
            if pflags & OPF_OPT:
                fail(f"part {i}: OP_OPT on a file-backed part. It sits inside "
                     "the carved run, and dropping it would split the one read "
                     "the carve exists to be (SPEC.md 20.12.4)")
        if pflags & OPF_LAZY:
            if pflags & OPF_ZERO:
                fail(f"part {i}: OP_LAZY on a scratch part. A scratch part is "
                     "worth declaring because it is SIZED before a sector is "
                     "read and refused before one is spent; a lazy part is "
                     "outside that sizing by definition, so all a lazy "
                     "scratch part would be is OSAPI_MEM_CLAIM with extra "
                     "steps - and its zkb word is where a fetched part banks "
                     "its segment (SPEC.md 20.12.4)")
            if pflags & OPF_OPT:
                fail(f"part {i}: OP_LAZY with OP_OPT. Lazy already means "
                     "`you may not get it` - op_fetch refuses and op_lazyok "
                     "answers in advance - so OP_OPT adds a second way to say "
                     "the same thing (SPEC.md 20.12.4)")
            if pflags & OPF_XMS:
                fail(f"part {i}: OP_LAZY with OP_XMS. The parts that go above "
                     "1MB are ONE block claimed and filled at load, so a lazy "
                     "member of that span would either force the block to be "
                     "claimed anyway - which is not lazy - or need a block of "
                     "its own, which is a different mechanism (SPEC.md "
                     "20.12.4)")
            seen_lazy = True
        elif not pflags & OPF_ZERO and seen_lazy:
            fail(f"part {i} is file-backed and follows an OP_LAZY part. A "
                 "lazy part is one op_size steps over, so every lazy row "
                 "comes after every part of the carve - otherwise stepping "
                 "over one leaves a hole in the MIDDLE of the run, and the "
                 "one read the carve exists to be reads it anyway (SPEC.md "
                 "20.12.4)")

        if (pflags & OPF_ZFILL and not pflags & OPF_LAZY
                and not pflags & OPF_COMP):
            fail(f"part {i}: OP_ZFILL off an EAGER OP_COMP row. It is "
                 "op_unpack's, which expands the carve: a plain row has no "
                 "stream to cut (on a LAZY row the bit is OP_ARENA, SPEC.md "
                 "20.12.16) (SPEC.md 20.12.7.5)")
        if pflags & OPF_COMP:
            if pflags & OPF_ZERO:
                fail(f"part {i}: OP_COMP on a scratch part. There are no file "
                     "bytes to compress, and its zkb word is the KB it asks "
                     "for (SPEC.md 20.12.7)")
            # OP_COMP with OP_LAZY was REFUSED here and is the common case
            # (SPEC.md 20.12.7.4). Every lazy row in the tree is a compressed
            # stream; the ones that shipped before this each grew a packer and
            # an expander outside the standard. The zkb word is shared in TIME
            # now - the packed length until op_fetch runs, the segment after -
            # and op_drop puts the packed length back out of the row's shadow
            # word (SPEC.md 20.12.7.4.1: words after the rows, which this tool
            # never walks), so a dropped part can be fetched again.
            if pflags & OPF_XMS:
                fail(f"part {i}: OP_COMP with OP_XMS. The span above 1MB is "
                     "staged through a transient conventional buffer a chunk "
                     "at a time, and a stream cannot be expanded a chunk at a "
                     "time - the parts up there are stored plain (SPEC.md "
                     "20.12.7)")
            seen_comp = True

        if pflags & OPF_XMS:
            seen_xms = True
        elif not pflags & OPF_ZERO and not pflags & OPF_LAZY and seen_xms:
            fail(f"part {i} is file-backed and follows an OP_XMS part. The "
                 "parts that go above 1MB are read as ONE contiguous span "
                 "into ONE block, so they come after every conventional filed "
                 "part - and when there is no store they simply extend the "
                 "carve, which is what makes OP_XMS a hint rather than a mode "
                 "(SPEC.md 20.12.4)")
        filed.append(not pflags & OPF_ZERO)

    pdict = pdict or {}
    for r in sorted(pdict):
        if r >= rows or not out[table + PARTS_HDR + PART_ROW * r + 1] & OPF_COMP:
            fail(f"--part-dict {r}=...: row {r} is not an OP_COMP row of the "
                 f"{rows} (SPEC.md 20.12.7.7)")
    want = sum(filed)
    if want != len(parts):
        fail(f"the table declares {want} file-backed part(s) of {rows} and "
             f"{len(parts)} --part argument(s) were given; each file-backed "
             "row takes the next --part on the command line, and a row with "
             "no file bytes takes none (SPEC.md 20.12)")

    it = iter(parts)
    laid = []                   # (row, flags, first granule, granule count)
    shared = {}                 # --part-alias: (kind byte, flags, payload, dictionary) -> row
    dz = {"deep": True} if deep else {}     # (named only when asked for: a
                                            # caller's compress_part without
                                            # it is called as it always was)
    for i, has_file in enumerate(filed):
        if not has_file:
            continue
        pflags = out[table + PARTS_HDR + PART_ROW * i + 1]
        body = read_file(next(it))
        if not body:
            fail(f"part {i}: the payload is empty")
        big = bool(pflags & OPF_BIG)
        if len(body) > OP_PARTMAX and not big:
            fail(f"part {i}: {len(body)} bytes. A row's lengths are words "
                 "and op_size rounds them up to a sector, so "
                 f"{OP_PARTMAX:,} is the ceiling for a row without OP_BIG. "
                 "Put OP_BIG on the row (SPEC.md 20.12.15) - its lengths are "
                 "then 20 bits - or split it into two adjacent rows")
        if len(body) > OP_BIGMAX:
            fail(f"part {i}: {len(body)} bytes, past OP_BIGMAX's "
                 f"{OP_BIGMAX:,} (SPEC.md 20.12.15)")
        # A PART THAT IS ITSELF A PACKAGE IMAGE has one extra rule, and it is
        # checked here rather than left to fail at launch. SPEC.md 20.12.10's
        # re-home hands the kernel `image + bss` as the bytes available at the
        # part, and the kernel refuses the part's own header fields past that
        # (20.12.10.4) - so the bss has to SHIP INSIDE the part, exactly as a
        # driver's does (51.1.2), because ld_start jumps to step 8 and never
        # to step 7 on that path and so never zeroes it. An unpadded part is a
        # package that loads and then writes its bss over whatever follows it
        # in the carve.
        #
        # RECOGNISED, NOT DECLARED: nothing on the command line says "this
        # part is a program", and nothing needs to - a part beginning 'O8'
        # with version 3 is one, and a part that is not one matches neither
        # byte. So the rule reaches every future consumer for free, and the
        # one shape it cannot help is a part that is compressed (its length
        # here is the UNPACKED figure, which is the one the rule is about, so
        # it works there too).
        #
        # A PART MAY RUN ON PAST ITS PROGRAM, and that is not this failure: a
        # TAIL the program reaches for itself - DOS.O88's window when it rides
        # in part 0 (SPEC.md 96.44.19) - is bytes after the image + bss, kept
        # by the re-home's KEEP form and outside I_SIZE on purpose. Only a part
        # that stops SHORT of its own image + bss is the unpadded one.
        if len(body) >= 12 and body[:2] == b"O8" and body[2] == PKG_FMT:
            pimg, pbss = struct.unpack_from("<HH", body, 8)
            if pimg + pbss > len(body):
                fail(f"part {i} is a v3 package image (SPEC.md 20.12.10) and "
                     f"its header says image {pimg} + bss {pbss} = "
                     f"{pimg + pbss}, but the file is {len(body)} bytes. A "
                     "part is not zeroed by the loader - ld_start jumps to "
                     "step 8 and not step 7 - so its bss must SHIP INSIDE it "
                     "(SPEC.md 51.1.2's rule, one format along). Pad the "
                     "source with `times OS88_BSS_SIZE db 0` after "
                     "OS88_IMAGE_END" + ("" if pimg + pbss <= len(body) else
                     ", or the part is TRUNCATED"))
        # ...and OP_COMP is where the disk bytes stop being the memory bytes.
        # STRICT, like --compress and unlike --compress-if: a row carrying the
        # flag is a decision the package's author wrote down, so a part that
        # does not pay is an error and not a line of output (SPEC.md 20.12.7).
        unpacked, packed = len(body), len(body)
        unpacked_body = body
        if pflags & OPF_COMP:
            dk = dict(dz, prefix=pdict[i]) if i in pdict else dz
            body, packed = compress_part(i, body, part_fmt,
                                         filt=i not in nofilt,
                                         zfill=bool(pflags & OPF_ZFILL and
                                                    not pflags & OPF_LAZY),
                                         **dk)
            # A LAZY COMPRESSED ROW'S zkb IS ALSO A SENTINEL (SPEC.md
            # 20.12.15): a low word of OP_SPENT reads as dropped before the
            # first fetch, and one of 0 leaves op_drop no shadow, so it
            # writes OP_SPENT. Only an OP_BIG row can land on either; the
            # other filter setting gives a different stream length
            if big and pflags & OPF_LAZY and packed & 0xFFFF in (0, OP_SPENT):
                if i in nofilt or i in pdict:
                    fail(f"part {i}: packs to {packed:,} bytes, whose low "
                         "word reads as OP_SPENT or as no shadow, and "
                         "--part-nofilter leaves no other encoding to try "
                         "(SPEC.md 20.12.15)")
                body, packed = compress_part(i, unpacked_body, part_fmt,
                                             filt=False, **dz)
                if packed & 0xFFFF in (0, OP_SPENT):
                    fail(f"part {i}: packs to {packed:,} bytes either way, "
                         "and that low word reads as OP_SPENT or as no "
                         "shadow on a lazy row - change a byte of the part "
                         "(SPEC.md 20.12.15)")
            if big and packed >= OP_BIGPK:
                fail(f"part {i}: packs to {packed:,} bytes; an OP_BIG row's "
                     "packed length is 19 bits (SPEC.md 20.12.15)")
        # A LAZY ROW MAY SHARE AN EARLIER LAZY ROW'S BYTES (--part-alias,
        # SPEC.md 20.12.17): the same kind and flags and the same payload, so
        # the same stream, and every word of the row - off, len, zkb and an
        # OP_BIG row's high bits - is the earlier row's. Every reader of a
        # lazy row reads ITS row alone (op_fetch, op_drop, op_seg), so two
        # rows naming one span are two parts that happen to hold the same
        # bytes. A carved row never shares: the carve is one contiguous read.
        if alias and pflags & OPF_LAZY:
            off = table + PARTS_HDR + PART_ROW * i
            key = (out[off], pflags, unpacked_body, pdict.get(i))   # (a dictionary row packs
                                                                    # against ITS dictionary)
            if key in shared:
                j = table + PARTS_HDR + PART_ROW * shared[key]
                out[off:off + PART_ROW] = out[j:j + PART_ROW]
                continue
            shared[key] = i
        # PADDING IS POISON, NOT ZERO. These are bytes no part declares and
        # nothing is meant to read, so a stub that strays into one - a length
        # rounded up to a granule, a run started a cluster early - has to
        # produce something a test can SEE. Zero padding makes every one of
        # those look exactly like a byte that was correctly zeroed.
        pad = (-len(out)) % PART_ALIGN
        out.extend(b"\xE5" * pad)
        off = table + PARTS_HDR + PART_ROW * i
        if len(out) // PART_ALIGN > 0xFFFF:
            fail(f"part {i} starts at byte {len(out)}, past what a word of "
                 f"{PART_ALIGN}-byte granules can name")
        # `len` STAYS THE UNPACKED FIGURE. It is what op_size cuts the claim
        # from, so a machine that cannot fit the part is still told before a
        # sector is read - which is the third thing the whole parts design
        # exists for. `zkb` takes the packed one.
        struct.pack_into("<HH", out, off + 2, len(out) // PART_ALIGN,
                         unpacked & 0xFFFF)
        if pflags & OPF_COMP:
            struct.pack_into("<H", out, off + 6, packed & 0xFFFF)
        if big:                 # the high bits, in the kind byte (20.12.15)
            out[off] |= ((unpacked >> 16) << 4) | (
                ((packed >> 16) << 1) if pflags & OPF_COMP else 0)
        laid.append((i, pflags, len(out) // PART_ALIGN,
                     (len(body) + PART_ALIGN - 1) // PART_ALIGN))
        out.extend(body)

    # THE RUN AND THE SPAN ARE EACH BOUNDED, and each bound is the standard's
    # own arithmetic rather than any machine's memory. op_size refuses a carve
    # of OP_SECMAX sectors or more ("Parts do not fit", everywhere) because
    # op_cap counts the read in a word of PARAGRAPHS with the head slack in
    # it (SPEC.md 20.12.11 - it was a word of BYTES, and the bound was 128).
    # op_xload still climbs the OP_XMS span through `shl ax, 9` in a word, so
    # a span of 128 sectors reads as 0 bytes and 180 as 26,624. A package past
    # either bound builds, ships, and fails at launch with a toast that blames
    # the machine - so refuse it HERE, where the author is. The OP_XMS rows
    # are counted in the carve too: where there is no store they fall back
    # into it (SPEC.md 20.12.4), which is every 8088.
    def extent(rows_):
        return rows_[-1][2] + rows_[-1][3] - rows_[0][2] if rows_ else 0
    carve = [r for r in laid if not r[1] & OPF_LAZY]
    span = [r for r in laid if r[1] & OPF_XMS]
    runmax = OP_SECMAX * 512 // PART_ALIGN     # in the table's own granules
    if extent(carve) >= runmax:
        fail(f"the carved run is {extent(carve)} paragraphs (parts "
             f"{carve[0][0]}..{carve[-1][0]}, OP_XMS rows included - they "
             "fall back into the carve on a machine with no store). op_size "
             f"refuses {runmax} or more ({OP_SECMAX} sectors): the carve plus a cluster has to "
             "fit one WORD of paragraphs (SPEC.md 20.12.11)")
    if extent(span) >= 65536 // PART_ALIGN:
        fail(f"the OP_XMS span is {extent(span)} paragraphs (parts "
             f"{span[0][0]}..{span[-1][0]}). op_xload walks it in a WORD of "
             "bytes, so 64KB is its ceiling too (SPEC.md 20.12.4)")

    # ...AND THE UNPACKED CARVE IS BOUNDED THE SAME WAY, on the other side.
    # op_size cuts the CLAIM from the unpacked lengths and refuses OP_SECMAX
    # sectors there too - so a package whose parts compress from 70KB to 40KB passes
    # the disk bound above and fails at launch without this (SPEC.md 20.12.7).
    if seen_comp:
        usecs = 0
        for i in range(rows):
            off = table + PARTS_HDR + PART_ROW * i
            b0, pf, po, pl, pz = struct.unpack_from("<BBHHH", out, off)
            if po and not pf & OPF_LAZY:
                pl = row_lens(b0, pl, pz, pf)[0]
                usecs += (pl + PART_ALIGN - 1) // PART_ALIGN
        if usecs >= runmax:
            fail(f"the carve UNPACKS to {usecs} paragraphs. op_size refuses "
                 f"{runmax} or more on that side too - the claim is cut from the "
                 "unpacked lengths, and compressing a part makes the file "
                 "smaller without making the memory smaller (SPEC.md 20.12.7)")
        out[table + PART_FMT_AT] = (2 if not isinstance(part_fmt, str)
                                    else 0 if part_fmt == "lz4" else 1)


def report_parts(out: bytes, table: int, rows: int, parts) -> None:
    fi = 0
    for i in range(rows):
        off = table + PARTS_HDR + PART_ROW * i
        b0, pflags, poff, plen, pzkb = struct.unpack_from("<BBHHH", out, off)
        kind = row_kind(b0)
        if not pflags & OPF_ZERO:
            plen, pk = row_lens(b0, plen, pzkb, pflags)
            pzkb = pzkb if pk is None else pk
        what = "SEGMENT" if kind == PK_SEG else "ASSET  "
        tag = "".join(c for c, b in (("X", OPF_XMS), ("Z", OPF_ZERO),
                                     ("O", OPF_OPT), ("L", OPF_LAZY),
                                     ("C", OPF_COMP),
                                     ("A" if pflags & OPF_LAZY else "F",
                                      OPF_ZFILL), ("B", OPF_BIG))
                      if pflags & b) or "-"
        if pflags & OPF_ZERO:
            print(f"os88pkg:   part {i} {what} {tag:4} scratch {pzkb}K, "
                  f"no file bytes")
        elif pflags & OPF_COMP:
            print(f"os88pkg:   part {i} {what} {tag:5} para {poff} "
                  f"len {plen} from {pzkb} packed  <- {parts[fi]}")
            fi += 1
        else:
            print(f"os88pkg:   part {i} {what} {tag:4} para {poff} "
                  f"len {plen}  <- {parts[fi]}")
            fi += 1


if __name__ == "__main__":
    sys.exit(main())
