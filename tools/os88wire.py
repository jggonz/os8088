#!/usr/bin/env python3
"""The Wire's catalog and its archives: pack, verify, dump, and cut a picture.

    python3 tools/os88wire.py --pack data/wire.json --pkgdir build/ \\
                              --picdir build/wirepic --out build/catalog.bin
    python3 tools/os88wire.py --verify build/catalog.bin [--pkgdir build/]
    python3 tools/os88wire.py --dump build/catalog.bin
    python3 tools/os88wire.py --pic shot.png --crop 96,120 --out HELLO.PIC

    python3 tools/os88wire.py --archive build/RUNCPM.WPK \\
                              --srcdir build/runcpm-disk --home RUNCPM \\
                              --program RUNCPM.O88 [--order A0.list]
    python3 tools/os88wire.py --verify build/RUNCPM.WPK
    python3 tools/os88wire.py --dump build/RUNCPM.WPK

`--verify` and `--dump` take EITHER format and the magic says which.

SPEC.md 92.2, 92.3 and 92.13 are the formats. This file is the OS repo's
writer and its reader; the website's `tools/wire.py` is an INDEPENDENT SECOND
WRITER of the same bytes, and `--verify` run against the site's published
`catalog.bin` and `.WPK` files is the cross-check between them - the
arrangement `tests/unit/t_wab.py` has over a `.WAB`, one format along.

**THE VERIFIER DOES NOT COMPARE A GENERIC ICON.** A record whose package
declares an `OS88_ICON16` (header flags bit 0) must carry exactly those 64
bytes and `--verify --pkgdir` says so. A record whose package declares none
carries a generic, and SPEC.md 92.2 leaves which generic to the writer - so
two independent writers may choose differently and both be right. What is
checked there is the one thing that is a fault either way: an icon with no
pixels in it, which `icon_draw_x` accepts and draws as nothing.

**EVERY OFFSET BELOW IS MIRRORED IN apps/thewire/wcat.inc and
apps/thewire/warc.inc**, and
`tests/unit/t_wire.py` compares the files in the FAST tier. There is no
linker in this tree, so a format that lives on both sides of a wire is a
number typed out twice; the comparison is what stops the two spellings
drifting, exactly as `tests/unit/t_mirror.py` does for the constants the
kernel and the SDK share.

STDLIB ONLY, and that is a requirement rather than a habit: the website's CI
is a bare Python 3.12 and its packer has to be able to say the same bytes.
`zlib` is in the standard library, which is the whole of what a PNG reader
needs.
"""
import argparse
import json
import os
import re
import struct
import sys
import zlib

# --- the 32-byte header (SPEC.md 92.2) ---------------------------------------
WC_MAGIC = 0
WC_VER = 4
WC_RSZ = 5
WC_N = 6
WC_HSZ = 8
WC_SCOFF = 10
WC_SCN = 12
WC_DATE = 14
WIRE_HDR = 32

# --- one 256-byte record ------------------------------------------------------
WC_STEM = 0
WC_TITLE = 8
WC_KIND = 32
WC_TIER = 33
WC_FLAGS = 34
WC_NSIDE = 35
WC_SIDE0 = 36
WC_SIZE = 38
WC_TOTAL = 42
WC_NEEDKB = 46
WC_ICON = 48
WC_DESC = 112
# The package FORMAT the record's .O88 was built for, and the oldest Wire that
# can install the record (SPEC.md 92.2). Both are DERIVED - the first is the
# package header's +2 (an archive's program entry's), the second is 2 for a
# version 2 archive and 1 otherwise - and 0 in either is "no claim", which is
# what every catalog before them carries in these bytes.
WC_PKGFMT = 252
WC_NEEDW = 253
WIRE_REC = 256
WC_DESCN = 5
WC_DESCW = 28

# --- one 16-byte sidecar entry ------------------------------------------------
WC_SCNAME = 0
WC_SCSIZE = 12
WIRE_SC = 16

# --- WC_FLAGS -----------------------------------------------------------------
WF_DISK = 1
WF_PIC = 2
WF_NEW = 4
WF_FLOPPY = 8
WF_ARC = 16

# --- WC_KIND ------------------------------------------------------------------
WK_PROGRAM = 0
WK_GAME = 1
WK_UTILITY = 2
WK_DOCUMENT = 3
WK_MEDIA = 4
WK_SHARED = 5

# --- what the reader will hold ------------------------------------------------
WIRE_VER = 1
WIRE_CATMAX = 16384
WIRE_FILEMAX = 64512
WIRE_NMAX = 255
WIRE_SCMAX = 32
# What the Wire built from this tree installs (SPEC.md 92.2): 1 = plain records
# and version 1 archives, 2 = version 2 archives too (92.13.1), 3 = a package
# that far-calls a cell at or past 0x046D too (92.2's cell fence), 4 = one at
# or past 0x04A5 too, 5 = one at or past 0x04D7 too, 6 = one at or past
# 0x04E3 (OSAPI_SEG) too, 7 = one at or past 0x04E9 (OSAPI_MEM_P, SPEC.md
# 50.3.7) or 0x04EF (OSAPI_FS_OP, SPEC.md 12.8.10) too, 8 = one at or past
# 0x023C (OSAPI_KEYBOARD, SPEC.md 9.16) too - the first PKG_FMT 13 row, 9 =
# one at or past 0x0244 (OSAPI_WM_DORIGIN, SPEC.md 39.16.4.3) too, 10 = the
# index and its extra catalogs, and an archive up to WIRE_BIGMAX in a catalog
# whose entry allows it (SPEC.md 92.16) - a CAPABILITY level, as 2 was, so it
# cuts no WIRE_CELL_LEVELS row - 11 = an archive up to WIRE_HUGEMAX in a
# catalog whose entry carries WXC_HUGE (92.16.9), a capability level too: the
# next row the fence needs is level 12.
WIRE_LEVEL = 11
# THE CELL FENCE (SPEC.md 92.2): (first cell, level) rows. A record whose
# package far-calls a cell at or past a row's cell needs that row's level.
# Each row's cell is the table end of the OLDEST RELEASED kernel the level
# fences, AT THIS PKG_FMT - a new PKG_FMT starts a new generation, every older
# package refused by WC_PKGFMT anyway, so the rows describe only kernels
# released at it. PKG_FMT 13 (kernel size pass 19's flag day, which also put
# every rare cell behind the door and renumbered the table) was first
# released in v1.0.20261116 - and 20261117 and 20261118 after it - with the
# table ending at 0x023C: that release is the fence's floor, and
# OSAPI_KEYBOARD (SPEC.md 9.16), the first cell appended after it, cuts the
# first row. v1.0.20261120 and 20261123 then released the table ending at
# 0x0244, so OSAPI_WM_DORIGIN (SPEC.md 39.16.4.3), appended there, cuts the
# second.
WIRE_CELL_LEVELS = ((0x023C, 8), (0x0244, 9))
# The end of the API table the TOP level's kernel has (kernel.asm's
# osapi_table_end) - at PKG_FMT 13, the flag day's table. A call at or past it
# is newer than any Wire in the field can be told about, so --verify refuses
# it: the release that first publishes one adds a row, moves this, and raises
# WIRE_LEVEL here and in wcat.inc. 0x0236 since OSAPI_FILE_FIND_SEQ (SPEC.md
# 19.7.1.1) was appended at 0x0233: no kernel at PKG_FMT 13 has been released,
# so the flag day's table is not in the field yet and the new cell joins the
# same unreleased generation - the end moves, and no row or level is cut.
# 0x0239 since OSAPI_MOUSE_REL (SPEC.md 9.14) joined it at 0x0236, the same
# way: still no release at PKG_FMT 13. 0x023C since OSAPI_KEY_MAP (SPEC.md
# 9.7.3) joined at 0x0239, the same way again - and v1.0.20261116 then
# released that table. 0x0244 since OSAPI_KEYBOARD (SPEC.md 9.16) was
# appended at 0x023C, PAST a released end, so it is fenced: the level-8 row
# above, and WIRE_LEVEL raised here and in wcat.inc. 0x0247 since
# OSAPI_WM_DORIGIN (SPEC.md 39.16.4.3) was appended at 0x0244, past the end
# v1.0.20261120 released: the level-9 row, the same way.
WIRE_TABLE_END = 0x0247
# How far past WIRE_TABLE_END a scanned far call may land and still be read as
# a CELL. The scan reads every byte, so code whose bytes merely spell `9A lo hi
# 60 00` counts too: v1.0.20261208's Browser has `mov di, br_lattr` then
# `mov cx, 60h` (BF 9A FC B9 60 00), a "call" to 0xB9FC, and --verify refused
# it as newer than any level. No kernel has a cell anywhere near there: the
# table grows a cell or two a release (3 bytes each since 0x0233), so a package
# built for a newer kernel calls just past the end, and that is still refused.
# A target this far past the end is data, and fences nothing. Move the end, not
# this, when the table grows.
WIRE_CELL_SPAN = 0x0100
# ...and the DOOR's (SPEC.md 20.3.4): a rare cell is `int 81h` and an index
# byte, and a kernel that has no word for an index REFUSES it - CF = 1, AX =
# 1, the caller's registers kept - rather than jumping anywhere. So a package
# calling a door cell an older kernel at the same PKG_FMT lacks is told
# "refused", which it must already handle (SPEC.md 47), and no level is
# needed for it; door_top() reports the highest index for --verify's line, and
# fences nothing. (It cannot fence: images that carry data - C64's ROMs, a
# texture - spell `CD 81 FF` by chance.)
WIRE_DOOR_VEC = 0x81            # OS88_RARE (apps/os88api.inc)
# 0x100000, one megabyte: the reader's sanity bound on an ARCHIVE record's
# WC_SIZE. WIRE_FILEMAX is the wrong bound there and refusing on it is what
# the machine did to the site's real RUNCPM record at 231,463 bytes - an
# archive is a DWORD length and the first body over 64KB by design (SPEC.md
# 92.14's WK_ARC). The field still needs a ceiling, because Content-Length
# arrives before the body and the progress figure is computed from it.
#
# **IT IS THE FIRST SIZE REFUSED**, not the last accepted: `wcat.inc` says an
# archive's WC_SIZE must be BELOW it, which on the machine is one compare on
# the high word rather than three on the pair. So the tests here are `>=` and
# an archive of exactly 1,048,576 bytes is refused by both sides.
WIRE_ARCMAX = 1048576

# --- more than one catalog (SPEC.md 92.16) -----------------------------------
# /wire/wire.idx names further catalogs, /wire/<STEM>.CAT, that only a level-10
# Wire fetches; catalog.bin stays the one every Wire reads, and both writers
# REFUSE a catalog.bin a level-9 reader would refuse (old_reader, 92.16.1).
IMAGIC = b"WIDX"
WIDX_VER = 1
# one CGA list of headings (92.16.2)
WIDX_NMAX = 6
# an index entry's caps byte, its bit 0 (an archive up to WIRE_BIGMAX), its
# bit 1 WITH bit 0 (up to WIRE_HUGEMAX, 92.16.9), and the oldest Wire that can
# READ the catalog
WX_CAPS = 35
WXC_BIG = 1
WXC_HUGE = 2
WX_LEVEL = 253
# an extra catalog's ceiling (92.16.3)
WIRE_XCATMAX = 32768
# 16 MB, 0x1000000, the FIRST size refused, WXC_BIG only: RD_MAXKB, the
# largest store a tree runs from
WIRE_BIGMAX = 16777216
# the WC_NEEDW of a record past WIRE_ARCMAX, and the WX_LEVEL of a catalog
# without WXC_HUGE
WIRE_BIGLEVEL = 10
# 128 MB, 0x8000000, the FIRST size refused, WXC_HUGE (with WXC_BIG) only: a
# tree that goes to a hard disk and nowhere else, since no RAM disk store
# holds a stream of WIRE_BIGMAX or more (92.16.9)
WIRE_HUGEMAX = 134217728
# the WC_NEEDW of a record at or past WIRE_BIGMAX, and the WX_LEVEL of a
# catalog with WXC_HUGE: a level-10 reader ignores a cap bit it does not know
# (92.16.2), so the bit has to come with the level that reads it
WIRE_HUGELEVEL = 11
CAPS = {"big": WXC_BIG, "huge": WXC_HUGE}
# WA_NEEDKB and WC_NEEDKB are words: a tree needing more SATURATES there. Only
# a tree past WIRE_BIGMAX can, and the reader never asks a RAM disk for one
NEEDKB_SAT = 0xFFFF


def arc_bound(caps):
    """An archive's first size refused in a catalog with these WX_CAPS - the
    machine's wr_arcmaxh. A True/False `big` is WXC_BIG or nothing."""
    caps = int(caps)
    if caps & WXC_BIG and caps & WXC_HUGE:
        return WIRE_HUGEMAX
    return WIRE_BIGMAX if caps & WXC_BIG else WIRE_ARCMAX


def bound_name(amax):
    return {WIRE_HUGEMAX: "WIRE_HUGEMAX", WIRE_BIGMAX: "WIRE_BIGMAX"}.get(
        amax, "WIRE_ARCMAX")


def size_level(size):
    """The Wire level an archive of this many bytes needs for its size
    alone: 10 past WIRE_ARCMAX (92.16.3), 11 at or past WIRE_BIGMAX (92.16.9),
    else None."""
    if size >= WIRE_BIGMAX:
        return WIRE_HUGELEVEL
    if size >= WIRE_ARCMAX:
        return WIRE_BIGLEVEL
    return None


def pjoin(pkgdir, name):
    """`name` in a package directory - or in the first of several, joined
    with os.pathsep, that has it. The site's video archives are built into a
    scratch directory and never committed (92.16.9), so a release verifies
    public/wire/pkg and that directory together."""
    dirs = (pkgdir or "").split(os.pathsep)
    for d in dirs:
        if os.path.exists(os.path.join(d, name)):
            return os.path.join(d, name)
    return os.path.join(dirs[0], name)

# --- the picture (SPEC.md 92.3) -----------------------------------------------
WIRE_PICW = 128
WIRE_PICH = 64
WIRE_PICB = 16
WIRE_PICSZ = 1024

# --- the archive (SPEC.md 92.13), mirrored from apps/thewire/warc.inc ---------
# The 32-byte header.
WA_MAGIC = 0
WA_VER = 4
WA_FLAGS = 5
WA_N = 6
WA_TOTAL = 8
WA_NEEDKB = 12
WA_MAXENT = 14
WA_HOME = 16
WARC_HDR = 32

# One 64-byte entry header, followed at once by its body.
WA_METHOD = 0
WA_DEPTH = 1
WA_STORED = 4
WA_SIZE = 8
WA_PATH = 16
WARC_ENT = 64
WARC_SLOT = 12
WARC_SLOTS = 4
WARC_DEPTH = 3

# WA_FLAGS.
WAH_PROGRAM = 1

# WA_METHOD.
WAM_STORED = 0
WAM_LZSS = 1

# What the reader will hold.
WARC_VER = 1
# ...and the version an archive carries when an entry is past its claim
# (SPEC.md 92.13.1): a STORED entry of any size below WIRE_ARCMAX, written in
# pieces. The writer uses it ONLY then, so a Wire from before 92.13.1 refuses
# such an archive at the header, before it has written a file.
WARC_VER2 = 2
WARC_NMAX = 255
WARC_DISTMAX = 4096
WARC_LENMIN = 3
WARC_LENMAX = 18

MAGIC = b"WIRE"
AMAGIC = b"WPAK"
KINDS = {"program": WK_PROGRAM, "game": WK_GAME, "utility": WK_UTILITY,
         "document": WK_DOCUMENT, "media": WK_MEDIA, "shared": WK_SHARED}
TIERS = ("8088/8086", "286", "386", "486+")


class Refused(Exception):
    """A rule in SPEC.md 92.2 that the input broke.

    Every one of these is a sentence a person can act on. The writer refuses
    rather than emitting a catalog the machine will then refuse, because the
    machine's refusal is one line in a status cell and this one can name the
    entry, the field and the limit.
    """


# =============================================================================
# THE PACKAGE HEADER (SPEC.md 20.2) - what the writer reads out of an .o88
# =============================================================================
O88_MAGIC = b"O8"
O88_F_ICON = 1
O88_F_PARTS = 4


def pkg_fmt(blob):
    """The package format an .o88's header claims (+2), or 0 if it is none."""
    if len(blob) >= 3 and blob[0:2] == O88_MAGIC:
        return blob[2]
    return 0


def sdk_pkgfmt():
    """PKG_FMT as apps/os88api.inc defines it, or None outside an OS tree.

    The website runs a copy of this file with no SDK beside it, so the answer
    is optional; in the OS repository it is what a published package must
    have been built for (SPEC.md 92.2).
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                        "apps", "os88api.inc")
    try:
        m = re.search(r"^PKG_FMT\s+equ\s+(\d+)", open(path).read(), re.M)
    except OSError:
        return None
    return int(m.group(1)) if m else None


# The kernel's segment, which every `call OSAPI_*` names: the SDK %defines a
# cell as KERNEL_SEG:offset, so a call is `9A lo hi 60 00`.
KERNEL_SEG = 0x0060
_FARCALL = re.compile(re.escape(b"\x9a") + b"(..)" + re.escape(
    struct.pack("<H", KERNEL_SEG)), re.S)


def _pieces(blob):
    """The image and every code part of a published .O88, unpacked (the
    far-call and door scans' input), or None outside an OS tree."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import os88pkg
        import os88lz
    except ImportError:
        return None
    if pkg_fmt(blob) == 0:
        return []
    img = os88pkg.image_unwrap(blob)
    pieces = [img]
    if blob[3] & O88_F_PARTS:
        at, gran = os88pkg.part_table(img)   # either magic (SPEC.md 20.12.2)
        if at is not None:
            n = img[at + os88pkg.PARTS_HDR - 2]
            fmt = img[at + os88pkg.PART_FMT_AT]
            if fmt > os88lz.LZB:
                raise Refused("the package's parts are in a format of its own "
                              "(SPEC.md 20.12.7.8), so the API cells they "
                              "call cannot be read and its Wire level is "
                              "unknown")
            fid = os88lz.LZB if fmt else os88lz.LZ4
            for i in range(n):
                b0, pfl, off, ulen, zkb = struct.unpack_from(
                    "<BBHHH", img, at + os88pkg.PARTS_HDR + os88pkg.PART_ROW * i)
                if (os88pkg.row_kind(b0) != os88pkg.PK_SEG
                        or pfl & os88pkg.OPF_ZERO or not off):
                    continue
                ulen, pk = os88pkg.row_lens(b0, ulen, zkb, pfl)  # 20.12.15
                zkb = zkb if pk is None else pk
                start = off * gran
                z = blob[start:start + zkb]
                if pfl & os88pkg.OPF_COMP and pfl & os88pkg.OPF_ZFILL:
                    # SPEC.md 20.12.7.5: a head S1, P1, B, S2, then two
                    # streams landing at 0 and at B, the rest of the row zero
                    s1, p1, b, s2 = struct.unpack_from("<HHHH", z, 0)
                    out = bytearray(ulen)
                    out[:s1] = os88lz.decompress(z[8:8 + p1], fid, s1)
                    out[b:b + s2] = os88lz.decompress(z[8 + p1:], fid, s2)
                    pieces.append(bytes(out))
                elif pfl & os88pkg.OPF_COMP:
                    pieces.append(os88lz.decompress(z, fid, ulen))
                else:
                    pieces.append(blob[start:start + ulen])
    return pieces


def api_calls(blob):
    """Every API cell a published .O88 far-calls, or None outside an OS tree.

    The image is unpacked (SPEC.md 20.13) and so is every code part (20.12),
    because a cell called from an overlay crashes the same machine. Needs
    tools/os88pkg.py and tools/os88lz.py beside this file; the website's
    checkout has neither, which is why the manifest DECLARES the level and
    this side checks it (SPEC.md 92.2's cell fence).
    """
    pieces = _pieces(blob)
    if pieces is None:
        return None
    calls = {struct.unpack("<H", m.group(1))[0]
             for piece in pieces for m in _FARCALL.finditer(piece)}
    return {c for c in calls if c < WIRE_TABLE_END + WIRE_CELL_SPAN}


_DOORCALL = re.compile(re.escape(bytes([0xCD, WIRE_DOOR_VEC])) + b"(.)", re.S)


def door_top(blobs):
    """The highest DOOR index (SPEC.md 20.3.4) any of these packages' images
    or code parts carries - `CD 81 nn` - or None with none, or outside an OS
    tree. Like the far-call scan it reads every byte, so data that spells a
    door site counts too: an upper bound, which is why it fences nothing
    (WIRE_DOOR_VEC's note)."""
    top = None
    for b in blobs:
        for piece in _pieces(b) or ():
            for m in _DOORCALL.finditer(piece):
                v = m.group(1)[0]
                top = v if top is None or v > top else top
    return top


def cell_level(blobs):
    """(the Wire level these packages' calls need, the highest cell called).

    (None, None) outside an OS tree. Level 0 is "no claim": no call at or
    past any row's cell.
    """
    cells = set()
    for b in blobs:
        got = api_calls(b)
        if got is None:
            return None, None
        cells |= got
    level = 0
    for first, lvl in WIRE_CELL_LEVELS:
        if any(c >= first for c in cells):
            level = max(level, lvl)
    return level, (max(cells) if cells else None)


def o88_header(blob, name):
    """(flags, image_size, bss) out of an .o88, or Refused."""
    if len(blob) < 32 or blob[0:2] != O88_MAGIC:
        raise Refused("%s is not an .o88 (no O8 magic)" % name)
    flags = blob[3]
    size = struct.unpack_from("<H", blob, 8)[0]
    bss = struct.unpack_from("<H", blob, 10)[0]
    return flags, size, bss


# The icon a record gets when its package declares none, and it IS the
# kernel's own `ico_app16` (kernel/icons.inc) - a diamond outline with a
# filled square at its centre, over a solid diamond mask. That is what the
# Disk window already draws for a package with no OS88_ICON16, so a program
# looks the same in the Wire's list as it does in the folder it comes from.
#
# It is BAKED IN rather than parsed out of kernel/icons.inc, and that is
# forced: the website's packer runs in a checkout that has no kernel in it.
# `tests/unit/t_wire.py` compares these two lists against `ico_app16`'s own
# `dw` rows in the fast tier, which is this tree's standing arrangement for a
# constant that has to live in two places (t_mirror's argument).
GENERIC_ICON_MASK = [
    0x0180, 0x03C0, 0x07E0, 0x0FF0, 0x1FF8, 0x3FFC, 0x7FFE, 0xFFFF,
    0xFFFF, 0x7FFE, 0x3FFC, 0x1FF8, 0x0FF0, 0x07E0, 0x03C0, 0x0180,
]
GENERIC_ICON_DATA = [
    0x0180, 0x0240, 0x0420, 0x0810, 0x1008, 0x2004, 0x43C2, 0x83C1,
    0x83C1, 0x43C2, 0x2004, 0x1008, 0x0810, 0x0420, 0x0240, 0x0180,
]


# A STACK OF CARDS: the heading row of an extra catalog (SPEC.md 92.16.2), so a
# catalog never looks like one of the programs listed under it.
CATALOG_ICON_MASK = [
    0x0FFF, 0x0FFF, 0x3FFF, 0x3FFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
    0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFC, 0xFFFC, 0xFFF0, 0xFFF0,
]
CATALOG_ICON_DATA = [
    0x0FFF, 0x0801, 0x3FFD, 0x2005, 0xFFF5, 0x8015, 0xBFD5, 0x8015,
    0xBF15, 0x8015, 0xBFD5, 0x8017, 0xBF14, 0x801C, 0x8010, 0xFFF0,
]
CATALOG_ICON = struct.pack("<32H", *(CATALOG_ICON_MASK + CATALOG_ICON_DATA))


def icon_of(blob, name):
    """The 64 bytes a record's WC_ICON carries: 16 mask words then 16 data."""
    flags, _, _ = o88_header(blob, name)
    if flags & O88_F_ICON:
        if len(blob) < 96:
            raise Refused("%s declares an icon and is shorter than 96 bytes"
                          % name)
        return blob[32:96]
    return struct.pack("<32H", *(GENERIC_ICON_MASK + GENERIC_ICON_DATA))


# =============================================================================
# TEXT - every field is ASCII 0x20..0x7E, and the WRITER is what enforces it
# =============================================================================
def ascii_field(text, width, what, pad=b"\0"):
    b = text.encode("ascii", "strict") if isinstance(text, str) else text
    for ch in b:
        if ch < 0x20 or ch > 0x7E:
            raise Refused("%s has a byte 0x%02X in it, and the machine's font "
                          "is ASCII 0x20..0x7E (SPEC.md 92.2)" % (what, ch))
    if len(b) > width - (1 if pad == b"\0" else 0):
        raise Refused("%s is %d bytes and the field holds %d"
                      % (what, len(b), width - (1 if pad == b"\0" else 0)))
    return b + pad * (width - len(b))


def wrap(text, cols, lines, what):
    """The description, PRE-WRAPPED BY THE WRITER (SPEC.md 92.2).

    The machine wraps nothing, which is why the record is five fixed fields
    and not one string: wrapping on an 8088 is a per-paint cost for an answer
    that never changes. A summary that does not fit is REFUSED rather than
    cut - a sentence that stops mid-word is worse than an error at build time.
    """
    out, cur = [], ""
    for word in text.split():
        if len(word) > cols:
            raise Refused("%s contains the %d-character word %r and a line "
                          "holds %d" % (what, len(word), word, cols))
        trial = word if not cur else cur + " " + word
        if len(trial) <= cols:
            cur = trial
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    if len(out) > lines:
        raise Refused("%s wraps to %d lines at %d columns and the record "
                      "holds %d (SPEC.md 92.2)" % (what, len(out), cols, lines))
    return out


# =============================================================================
# PACK
# =============================================================================
ROW_CELLS = 13                  # apps/thewire/thewire.asm's WR_TXN: what a
ROW_NEW = 4                     # list row shows of a title, and what the NEW
                                # tag takes out of it (SPEC.md 92.6)


def row_text(title, flags):
    """What the machine's list row shows for this title (wr_rowtext)."""
    return title[:ROW_CELLS - (ROW_NEW if flags & WF_NEW else 0)].rstrip()


def row_twins(blob):
    """[(stem, stem, row)]: records a person cannot tell apart in the list."""
    seen, out = {}, []
    for i in range(struct.unpack_from("<H", blob, WC_N)[0]):
        r = blob[WIRE_HDR + i * WIRE_REC:][:WIRE_REC]
        stem = r[WC_STEM:WC_STEM + 8].rstrip(b" ").decode("latin1")
        title = r[WC_TITLE:WC_TITLE + 24].split(b"\0")[0].decode("latin1")
        row = row_text(title, r[WC_FLAGS])
        if row in seen:
            out.append((seen[row], stem, row))
        seen.setdefault(row, stem)
    return out


def pack(manifest, pkgdir, picdir, date=None):
    """catalog.bin's bytes, for a manifest with no "catalogs" (pack_all is
    the whole set). Refused when the manifest names any: the extra catalogs
    would be dropped without a word."""
    if manifest.get("catalogs"):
        raise Refused("the manifest lists catalogs; pack_all() writes them "
                      "(SPEC.md 92.16)")
    return pack_all(manifest, pkgdir, picdir, date)["catalog.bin"]


def pack_all(manifest, pkgdir, picdir, date=None):
    """{file name: bytes}: catalog.bin, and - when the manifest has a
    "catalogs" list - wire.idx and each <STEM>.CAT (SPEC.md 92.16.6)."""
    entries = manifest.get("entries")
    if not entries:
        raise Refused("the manifest has no entries")
    date = date or manifest.get("date") or "00000000"
    if len(date) != 8 or not date.isdigit():
        raise Refused("the catalog date is %r and the field is 'YYYYMMDD'"
                      % date)
    cats = manifest.get("catalogs") or []
    if len(cats) > WIDX_NMAX:
        raise Refused("%d catalogs, and the index lists at most WIDX_NMAX %d "
                      "(SPEC.md 92.16.2)" % (len(cats), WIDX_NMAX))
    keys = {}
    for c in cats:
        key = c.get("key") or ""
        if key in keys:
            raise Refused("catalog %r is listed twice" % key)
        keys[key] = c
    groups = {k: [] for k in keys}
    base = []
    for e in entries:
        k = e.get("catalog")
        if k is None:
            base.append(e)
        elif k not in keys:
            raise Refused("%s names catalog %r and the manifest lists %s"
                          % (e.get("stem"), k, sorted(keys) or "none"))
        else:
            groups[k].append(e)
    # COMPLEMENTARY (92.16.2): a stem is in one catalog of the set
    seen = {}
    for k, es in [(None, base)] + list(groups.items()):
        for e in es:
            st = (e.get("stem") or "").upper()
            if st in seen:
                raise Refused("%s is in %s and in %s - the catalogs are "
                              "complementary (SPEC.md 92.16.2)"
                              % (st, seen[st] or "catalog.bin",
                                 k or "catalog.bin"))
            seen[st] = k
    out = {"catalog.bin": _pack_cat(base, pkgdir, picdir, date)}
    why = old_reader(out["catalog.bin"])
    if why:
        raise Refused("catalog.bin would be refused WHOLE by every Wire "
                      "released before SPEC.md 92.16: %s. Move the record to "
                      "a catalog in the index (92.16.1)" % why[0])
    if cats:
        out["wire.idx"] = pack_index(cats, date, pkgdir)
        for c in cats:
            big = caps_of(c)
            if not groups[c["key"]]:
                raise Refused("catalog %r has no records" % c["key"])
            out[c["key"].upper() + ".CAT"] = _pack_cat(
                groups[c["key"]], pkgdir, picdir, date, big=big,
                cap=WIRE_XCATMAX, what="catalog %r" % c["key"])
    return out


def caps_of(c):
    """A manifest catalog's WX_CAPS byte. "huge" without "big" is refused:
    the reader tests WXC_HUGE only once WXC_BIG has lifted the bound."""
    caps = 0
    for cap in c.get("caps") or []:
        if cap not in CAPS:
            raise Refused("catalog %r has cap %r; %s"
                          % (c.get("key"), cap, "/".join(CAPS)))
        caps |= CAPS[cap]
    if caps & WXC_HUGE and not caps & WXC_BIG:
        raise Refused("catalog %r says caps huge without big - WXC_HUGE "
                      "lifts WXC_BIG's bound, and a reader reads it only "
                      "with WXC_BIG (SPEC.md 92.16.9)" % c.get("key"))
    return caps


def _pack_cat(entries, pkgdir, picdir, date, big=False, cap=WIRE_CATMAX,
              what="catalog.bin"):
    """One catalog's bytes (SPEC.md 92.2): catalog.bin, or an extra one,
    whose archives may reach WIRE_BIGMAX when `big` - a WX_CAPS byte, or a
    bool for WXC_BIG - has WXC_BIG, and WIRE_HUGEMAX when it has WXC_HUGE as
    well (92.16.3, 92.16.9)."""
    if len(entries) > WIRE_NMAX:
        raise Refused("%d entries; the format holds %d" % (len(entries),
                                                           WIRE_NMAX))

    recs, sides = [], []
    seen = set()
    for e in entries:
        stem = e["stem"].upper()
        if not stem or len(stem) > 8:
            raise Refused("stem %r is not 1..8 characters" % stem)
        for ch in stem:
            if not (ch.isdigit() or ("A" <= ch <= "Z") or ch in "_-"):
                raise Refused("stem %r has %r in it; A-Z 0-9 _ - only"
                              % (stem, ch))
        if stem in seen:
            raise Refused("stem %r appears twice" % stem)
        seen.add(stem)

        fl = e.get("flags") or {}
        flags = 0
        # THE CELL FENCE IS DECLARED (SPEC.md 92.2): the website's writer
        # cannot unpack a package, so the manifest says the level and this
        # writer checks the declaration against the bytes below.
        declared = e.get("needs_wire", 0)
        if not isinstance(declared, int) or not 0 <= declared <= WIRE_LEVEL:
            raise Refused("%s: needs_wire is %r; 0..%d"
                          % (stem, declared, WIRE_LEVEL))
        if fl.get("new"):
            flags |= WF_NEW
        if fl.get("floppy_only"):
            flags |= WF_FLOPPY

        # --- AN ARCHIVE RECORD (SPEC.md 92.2's WF_ARC, 92.13) ---------------
        # The manifest says `"archive": {"file": "RUNCPM.WPK"}` where a
        # program says `"files": [...]`, and every figure in the record then
        # comes out of the .WPK's own header rather than out of the manifest:
        # a second place to type WC_TOTAL is a second place for it to be
        # wrong, and Add to Disk's free-space check is decided on it.
        arc = e.get("archive")
        if arc is not None:
            if e.get("files"):
                raise Refused("%s names both files and an archive; an archive "
                              "IS the transfer (SPEC.md 92.13)" % stem)
            if fl.get("needs_disk"):
                raise Refused("%s is an archive and needs_disk: WF_DISK is "
                              "clear on every WF_ARC record (SPEC.md 92.2) - "
                              "the tree it unpacks IS its files on a disk")
            afile = arc.get("file") or (stem + ".WPK")
            apath = pjoin(pkgdir, afile)
            if not os.path.exists(apath):
                raise Refused("%s names the archive %s and it is not in %s"
                              % (stem, afile, pkgdir))
            ablob = open(apath, "rb").read()
            abad = arc_verify(ablob, afile, big=big)
            if abad:
                raise Refused("%s: %s" % (stem, abad[0]))
            ahdr, aents = arc_read(ablob, afile)
            # **THE WRITER SETS WF_FLOPPY WITH WF_ARC** (SPEC.md 92.2): a Wire
            # from before 92.13 does not know bit 4, greys both buttons with
            # the floppy reason, and never fetches a .O88 that is not there.
            flags |= WF_ARC | WF_FLOPPY
            # **AND WF_DISK ON A VERSION 2 ONE** (SPEC.md 92.13.1), derived
            # rather than declared like every other WF_DISK: an entry past
            # the claim is past what a RAM disk store holds in one file
            # (RD_FILEMAX), so Load Program refuses and Add to Disk is the path.
            if ablob[WA_VER] == WARC_VER2:
                flags |= WF_DISK
            wc_size = len(ablob)
            wc_total = ahdr["total"]
            wc_needkb = ahdr["needkb"]
            wc_pkgfmt = (pkg_fmt(aents[-1]["data"])
                         if ahdr["flags"] & WAH_PROGRAM else 0)
            wc_needw = 2 if ahdr["ver"] == WARC_VER2 else 1
            # only in a big (or huge) catalog, which an older Wire never opens
            wc_needw = size_level(wc_size) or wc_needw
            scan = [x["data"] for x in aents if pkg_fmt(x["data"])]
            icon = arc_icon(ahdr, aents, afile)
            if arc.get("icon"):
                ipath = pjoin(pkgdir, arc["icon"])
                if not os.path.exists(ipath):
                    raise Refused("%s's archive names the icon file %s and it "
                                  "is not in %s" % (stem, arc["icon"], pkgdir))
                icon = icon_of(open(ipath, "rb").read(), arc["icon"])
            files, sizes = [], []
        else:
            files = list(e.get("files") or [])
            if not files:
                raise Refused("%s names no files" % stem)
            blobs, sizes = [], []
            for f in files:
                path = pjoin(pkgdir, f)
                if not os.path.exists(path):
                    raise Refused("%s names %s and it is not in %s"
                                  % (stem, f, pkgdir))
                b = open(path, "rb").read()
                blobs.append(b)
                sizes.append(len(b))

            # WF_DISK IS DERIVED AND NOT DECLARED. It is "this program's files
            # must be on a disk", and there are exactly three ways to be that:
            # a sidecar beside the .o88, a package that carries PARTS (header
            # flags bit 2, SPEC.md 20.12 - it reads them out of its own FILE),
            # or something the manifest says outright. Deriving it is what
            # makes "a sidecar without a WF_DISK" unrepresentable rather than
            # refused.
            hflags, _, _ = o88_header(blobs[0], files[0])
            if len(files) > 1 or (hflags & O88_F_PARTS) or fl.get("needs_disk"):
                flags |= WF_DISK

            for f, n in zip(files, sizes):
                if n == 0:
                    raise Refused("%s is empty" % f)
                if n > WIRE_FILEMAX:
                    # **floppy_only DOES NOT LIFT IT** (SPEC.md 92.2): the
                    # machine's wr_catck reads WC_SIZE before any flag, so a
                    # plain record past the bound refuses the WHOLE catalog on
                    # every Wire in the field. A big file goes in a version 2
                    # archive (92.13.1), which every reader can be handed.
                    raise Refused("%s is %d bytes, over WIRE_FILEMAX (%d) - a "
                                  "plain record moves a file in ONE claim and "
                                  "ONE write, and one past the bound refuses "
                                  "the whole catalog on the machine whatever "
                                  "its flags. Publish it as an archive, which "
                                  "writes a big file in pieces (SPEC.md 92.2, "
                                  "92.13.1)" % (f, n, WIRE_FILEMAX))
            wc_size = sizes[0]
            wc_total = sum(sizes)
            wc_needkb = 0
            wc_pkgfmt = pkg_fmt(blobs[0])
            wc_needw = 1
            scan = [b for b in blobs if pkg_fmt(b)]
            icon = icon_of(blobs[0], files[0])

        try:
            lvl, top = cell_level(scan)
        except Refused as ex:
            raise Refused("%s: %s" % (stem, ex))
        if top is not None and top >= WIRE_TABLE_END:
            raise Refused("%s far-calls cell 0x%04X, at or past WIRE_TABLE_END "
                          "0x%04X - newer than any Wire level, so no machine "
                          "in the field can be told about it. Add a row to "
                          "WIRE_CELL_LEVELS (SPEC.md 92.2's cell fence)"
                          % (stem, top, WIRE_TABLE_END))
        if lvl is not None and lvl > declared:
            raise Refused("%s far-calls cell 0x%04X, which needs a level-%d "
                          "Wire, and its manifest entry declares needs_wire "
                          "%d. Declare it, or an older machine's Wire offers "
                          "a program that calls past its kernel's API table "
                          "(SPEC.md 92.2's cell fence)"
                          % (stem, top, lvl, declared))
        wc_needw = max(wc_needw, declared)

        if picdir and os.path.exists(os.path.join(picdir, stem + ".PIC")):
            pic = open(os.path.join(picdir, stem + ".PIC"), "rb").read()
            if len(pic) != WIRE_PICSZ:
                raise Refused("%s.PIC is %d bytes and a picture is %d "
                              "(SPEC.md 92.3)" % (stem, len(pic), WIRE_PICSZ))
            flags |= WF_PIC

        kind = e.get("kind", 0)
        if isinstance(kind, str):
            if kind not in KINDS:
                raise Refused("%s has kind %r; %s" % (stem, kind,
                                                      "/".join(KINDS)))
            kind = KINDS[kind]
        if not 0 <= kind <= 255:
            raise Refused("%s has kind %r" % (stem, kind))
        tier = e.get("tier", 0)
        if tier not in (0, 1, 2, 3):
            raise Refused("%s has tier %r; 0..3 (SPEC.md 92.2)" % (stem, tier))

        desc = e.get("description") or e.get("summary") or ""
        lines = wrap(desc, WC_DESCW - 1, WC_DESCN, "%s's description" % stem)

        side0 = len(sides)
        for f, n in zip(files[1:], sizes[1:]):
            sides.append((f.upper(), n))
        # An archive has NO SIDECARS - n = 0 on every WF_ARC record (SPEC.md
        # 92.2). Its extra files are entries in the stream, not a second
        # fetch, which is the whole point of the format.
        nside = max(0, len(files) - 1)
        if nside > WIRE_SCMAX:
            raise Refused("%s has %d sidecars and the record holds %d"
                          % (stem, nside, WIRE_SCMAX))

        r = bytearray(WIRE_REC)
        r[WC_STEM:WC_STEM + 8] = ascii_field(stem, 8, "%s's stem" % stem,
                                             pad=b" ")
        r[WC_TITLE:WC_TITLE + 24] = ascii_field(e["title"], 24,
                                                "%s's title" % stem)
        r[WC_KIND] = kind
        r[WC_TIER] = tier
        r[WC_FLAGS] = flags
        r[WC_NSIDE] = nside
        struct.pack_into("<H", r, WC_SIDE0, side0 if nside else 0)
        struct.pack_into("<I", r, WC_SIZE, wc_size)
        struct.pack_into("<I", r, WC_TOTAL, wc_total)
        struct.pack_into("<H", r, WC_NEEDKB, wc_needkb)
        r[WC_PKGFMT] = wc_pkgfmt
        r[WC_NEEDW] = wc_needw
        r[WC_ICON:WC_ICON + 64] = icon
        for i, line in enumerate(lines):
            off = WC_DESC + i * WC_DESCW
            r[off:off + WC_DESCW] = ascii_field(line, WC_DESCW,
                                                "%s's description" % stem)
        recs.append(bytes(r))

    if len(sides) * WIRE_SC > 0xFFFF:
        raise Refused("the sidecar table does not fit a 16-bit offset")

    scoff = WIRE_HDR + len(recs) * WIRE_REC
    hdr = bytearray(WIRE_HDR)
    hdr[WC_MAGIC:WC_MAGIC + 4] = MAGIC
    hdr[WC_VER] = WIRE_VER
    hdr[WC_RSZ] = WIRE_REC // 16
    struct.pack_into("<H", hdr, WC_N, len(recs))
    struct.pack_into("<H", hdr, WC_HSZ, WIRE_HDR)
    struct.pack_into("<H", hdr, WC_SCOFF, scoff)
    struct.pack_into("<H", hdr, WC_SCN, len(sides))
    hdr[WC_DATE:WC_DATE + 8] = date.encode("ascii")

    tab = bytearray()
    for name, n in sides:
        e = bytearray(WIRE_SC)
        # AN 8.3 NAME IN A 12-BYTE SLOT, NUL-padded when shorter and with no
        # NUL at all when it is twelve - arc_name's rule, and the reader's
        # since the first Wire: the Add chain copies at most twelve bytes and
        # stops at a NUL (wr_sputn), into a 14-byte wr_fname that it then
        # terminates itself. This writer used to keep a NUL inside the twelve,
        # which refused every full 8.3 name (MIDIRACK.GFX, ENTERTNR.MID) for
        # no reason the machine had. The name lands in a FAT directory as
        # written, so it is checked as an 8.3 name and not only for length.
        e[WC_SCNAME:WC_SCNAME + 12] = arc_name(
            name, "sidecar name %s" % name).encode("ascii").ljust(12, b"\0")
        struct.pack_into("<I", e, WC_SCSIZE, n)
        tab += e

    out = bytes(hdr) + b"".join(recs) + bytes(tab)
    for one, two, row in row_twins(out):
        raise Refused("%s and %s both read %r in the machine's list, which "
                      "shows %d cells of a title and %d beside the NEW tag "
                      "(SPEC.md 92.6): retitle one"
                      % (one, two, row, ROW_CELLS, ROW_CELLS - ROW_NEW))
    if len(out) > cap:
        if cap == WIRE_CATMAX:
            raise Refused("the catalog is %d bytes and WIRE_CATMAX is %d - "
                          "the machine claims that much before a "
                          "Content-Length exists, so it is a hard ceiling "
                          "(SPEC.md 92.2). Move records to a catalog in the "
                          "index (92.16)" % (len(out), WIRE_CATMAX))
        raise Refused("%s is %d bytes and WIRE_XCATMAX is %d (SPEC.md "
                      "92.16.3) - publish the rest as a second catalog"
                      % (what, len(out), cap))
    return out


def pack_index(cats, date, pkgdir=None):
    """wire.idx (SPEC.md 92.16.2): a catalog header with 'WIDX', and one
    entry a catalog on a record's offsets."""
    if not 1 <= len(cats) <= WIDX_NMAX:
        raise Refused("the index lists %d catalogs; 1..%d"
                      % (len(cats), WIDX_NMAX))
    hdr = bytearray(WIRE_HDR)
    hdr[WC_MAGIC:WC_MAGIC + 4] = IMAGIC
    hdr[WC_VER] = WIDX_VER
    hdr[WC_RSZ] = WIRE_REC // 16
    struct.pack_into("<H", hdr, WC_N, len(cats))
    struct.pack_into("<H", hdr, WC_HSZ, WIRE_HDR)
    hdr[WC_DATE:WC_DATE + 8] = date.encode("ascii")
    out = bytes(hdr)
    for c in cats:
        key = c.get("key") or ""
        stem = key.upper()
        if key != key.lower() or not 1 <= len(stem) <= 8 or any(
                not (ch.isdigit() or "A" <= ch <= "Z" or ch in "_-")
                for ch in stem):
            raise Refused("catalog key %r: 1..8 of a-z 0-9 _ -, lowercase "
                          "(its uppercase is the file's stem)" % key)
        caps = caps_of(c)
        floor = WIRE_HUGELEVEL if caps & WXC_HUGE else WIRE_BIGLEVEL
        level = c.get("level", floor)
        if not floor <= level <= WIRE_LEVEL:
            raise Refused("catalog %r says level %r and this writer knows "
                          "%d..%d%s" % (key, level, floor, WIRE_LEVEL,
                                        " - WXC_HUGE is a level-11 bit "
                                        "(SPEC.md 92.16.9)"
                                        if caps & WXC_HUGE else ""))
        r = bytearray(WIRE_REC)
        r[WC_STEM:WC_STEM + 8] = ascii_field(stem, 8, "%s's stem" % key,
                                             pad=b" ")
        r[WC_TITLE:WC_TITLE + 24] = ascii_field(c["title"], 24,
                                                "catalog %r's title" % key)
        r[WC_FLAGS] = WF_NEW if c.get("new") else 0
        r[WX_CAPS] = caps
        icon = CATALOG_ICON
        if c.get("icon"):
            ip = pjoin(pkgdir, c["icon"])
            if not os.path.exists(ip):
                raise Refused("catalog %r borrows the icon of %s and it is "
                              "not in %s" % (key, c["icon"], pkgdir))
            icon = icon_of(open(ip, "rb").read(), c["icon"])
        r[WC_ICON:WC_ICON + 64] = icon
        lines = wrap(c.get("description") or "", WC_DESCW - 1, WC_DESCN,
                     "catalog %r's description" % key)
        for i, line in enumerate(lines):
            off = WC_DESC + i * WC_DESCW
            r[off:off + WC_DESCW] = ascii_field(line, WC_DESCW,
                                                "catalog %r's description"
                                                % key)
        r[WX_LEVEL] = level
        out += bytes(r)
    return out


# =============================================================================
# THE OLD READER (SPEC.md 92.16.1) - wr_catck as it shipped at level 9, rule
# for rule, run on every catalog.bin both writers produce and --verify reads.
# A record it would only GREY is fine; one it would REFUSE takes the whole
# catalog down on every machine in the field, which is the thing this stops.
# =============================================================================
def old_reader(blob):
    """[why the level-9 Wire refuses blob WHOLE]; empty is accepted."""
    L = len(blob)
    if L < WIRE_HDR:
        return ["%d bytes, under the 32-byte header" % L]
    if L > WIRE_CATMAX:
        return ["%d bytes, over WIRE_CATMAX %d - it is the old reader's "
                "claim" % (L, WIRE_CATMAX)]
    if blob[0:4] != MAGIC:
        return ["the magic is %r" % blob[0:4]]
    if blob[WC_VER] != WIRE_VER or blob[WC_RSZ] != WIRE_REC // 16:
        return ["version %d, record size %d" % (blob[WC_VER], blob[WC_RSZ])]
    if struct.unpack_from("<H", blob, WC_HSZ)[0] != WIRE_HDR:
        return ["the header size is not 32"]
    n = struct.unpack_from("<H", blob, WC_N)[0]
    if not 1 <= n <= WIRE_NMAX:
        return ["%d records" % n]
    if WIRE_HDR + n * WIRE_REC > L:
        return ["%d records run past %d bytes" % (n, L)]
    scn = struct.unpack_from("<H", blob, WC_SCN)[0]
    scoff = struct.unpack_from("<H", blob, WC_SCOFF)[0]
    if scn and (scn * WIRE_SC > 0xFFFF or scoff + scn * WIRE_SC > 0xFFFF
                or scoff + scn * WIRE_SC > L):
        return ["the sidecar table runs past the file"]
    for i in range(n):
        o = WIRE_HDR + i * WIRE_REC
        stem = blob[o:o + 8].rstrip(b" ").decode("latin1")
        flags, nside = blob[o + WC_FLAGS], blob[o + WC_NSIDE]
        size = struct.unpack_from("<I", blob, o + WC_SIZE)[0]
        total = struct.unpack_from("<I", blob, o + WC_TOTAL)[0]
        if flags & WF_ARC:
            if nside:
                return ["%s: an archive with sidecars" % stem]
            if size >= WIRE_ARCMAX:
                return ["%s: an archive of %d bytes, at or past WIRE_ARCMAX "
                        "%d" % (stem, size, WIRE_ARCMAX)]
            if not size or not total:
                return ["%s: an archive with no size or no total" % stem]
            continue
        if nside > WIRE_SCMAX:
            return ["%s: %d sidecars" % (stem, nside)]
        if not 0 < size <= WIRE_FILEMAX:
            return ["%s: a plain record of %d bytes" % (stem, size)]
        if total >> 16 == 0 and total < size:
            return ["%s: WC_TOTAL under WC_SIZE" % stem]
        side0 = struct.unpack_from("<H", blob, o + WC_SIDE0)[0]
        if side0 + nside > 0xFFFF or side0 + nside > scn:
            return ["%s: its sidecars are outside the table" % stem]
    return []


# =============================================================================
# VERIFY - every rule the 8088's wr_catck enforces, and the ones only a host
# can (that a size matches the file, that an icon matches the package)
# =============================================================================
def verify(blob, pkgdir=None, extra=None):
    """[complaints] about one catalog. `extra` is None for catalog.bin -
    which the level-9 model must accept too (92.16.1) - or an extra catalog's
    WX_CAPS byte from its index entry (92.16.3)."""
    bad = []
    big = 0 if extra is None else extra & (WXC_BIG | WXC_HUGE)
    amax = arc_bound(big)
    cap = WIRE_CATMAX if extra is None else WIRE_XCATMAX
    # WITH --pkgdir THIS IS THE RELEASE'S CHECK, and the release is ALSO about
    # which kernel the packages are for: every published package must be
    # built for this tree's PKG_FMT (SPEC.md 92.2), or the Wire hands every
    # machine on this release a program its loader refuses.
    sdkfmt = sdk_pkgfmt() if pkgdir else None

    def no(msg):
        bad.append(msg)

    def fmt_check(tag, rfmt, pfmt, rneedw, needw, whose):
        """WC_PKGFMT and WC_NEEDW against what the published bytes say."""
        if rfmt != pfmt:
            no("%s: WC_PKGFMT is %d and %s is format %d - the Wire greys a "
               "record on this byte BEFORE it downloads anything, so a wrong "
               "one refuses a program that would run or offers one that will "
               "not (SPEC.md 92.2)" % (tag, rfmt, whose, pfmt))
        if pfmt and sdkfmt is not None and pfmt != sdkfmt:
            no("%s: %s is package format %d and this os8088 is %d - a STALE "
               "package: every machine on this release would download it and "
               "have its loader refuse it as the wrong os8088 version. "
               "Republish it from this build (SPEC.md 92.2)"
               % (tag, whose, pfmt, sdkfmt))
        if needw is None:
            return
        if rneedw != needw:
            no("%s: WC_NEEDW is %d and the record needs a level-%d Wire - "
               "the writer derives it (SPEC.md 92.2)" % (tag, rneedw, needw))

    def fence_need(tag, base, rneedw, pkgs):
        """The level fmt_check holds WC_NEEDW to: the container's, raised by
        what the published packages far-call (SPEC.md 92.2's cell fence).
        None, and no level check, outside an OS tree."""
        try:
            lvl, top = cell_level(pkgs)
        except Refused as ex:
            no("%s: %s" % (tag, ex))
            return None
        if lvl is None:
            if not base <= rneedw <= WIRE_LEVEL:
                no("%s: WC_NEEDW is %d, outside %d..%d"
                   % (tag, rneedw, base, WIRE_LEVEL))
            return None
        if top is not None and top >= WIRE_TABLE_END:
            no("%s: a package far-calls cell 0x%04X, at or past "
               "WIRE_TABLE_END 0x%04X - newer than any Wire level, so no "
               "machine in the field can be told about it (SPEC.md 92.2's "
               "cell fence)" % (tag, top, WIRE_TABLE_END))
        return max(base, lvl)

    def icon_check(tag, got, pkg, whose):
        """The record's 64 bytes against the package that owns them.

        `pkg` is the .o88 image the record describes - the published file, or
        an archive's program entry decoded out of the stream - or None when
        there is no program to ask.
        """
        if pkg is not None:
            try:
                hflags, _, _ = o88_header(pkg, whose)
            except Refused as ex:
                no("%s: %s" % (tag, ex))
                return
            if hflags & O88_F_ICON:
                # IT DECLARES ONE, so the record must carry THAT one:
                # anything else shows a program under another program's
                # picture, and the row is drawn from these 64 bytes alone.
                if got != pkg[32:96]:
                    no("%s: %s declares an OS88_ICON16 and the record carries "
                       "different bytes" % (tag, whose))
                return
        # IT DECLARES NONE, so the record carries a GENERIC one - and SPEC.md
        # 92.2 says "or the site's generic program icon", which is a choice
        # the writer makes rather than a value this can compare against. Two
        # writers may pick different generics and both be right, so what is
        # checked is the only thing that is actually a fault: an icon with no
        # pixels in it. icon_draw_x accepts an all-zero record and draws
        # nothing at all, so a blank one is a row that silently has no
        # picture rather than a refusal anybody sees.
        if not any(got):
            no("%s: %s declares no icon and the record's generic is 64 zero "
               "bytes - the row would draw nothing at all" % (tag, whose))
        elif not any(got[32:]):
            no("%s: the generic icon's DATA rows are all zero, so the row "
               "draws a blank white block" % tag)

    if len(blob) < WIRE_HDR:
        return ["shorter than the %d-byte header" % WIRE_HDR]
    if len(blob) > cap:
        no("%d bytes, over %s %d" % (len(blob), "WIRE_CATMAX" if extra is None
                                     else "WIRE_XCATMAX", cap))
    if extra is None:
        for m in old_reader(blob):
            no("a level-9 Wire refuses this catalog.bin WHOLE: %s (SPEC.md "
               "92.16.1)" % m)
    if blob[WC_MAGIC:WC_MAGIC + 4] != MAGIC:
        no("magic is %r and not %r" % (blob[0:4], MAGIC))
    if blob[WC_VER] != WIRE_VER:
        no("format version %d and not %d" % (blob[WC_VER], WIRE_VER))
    if blob[WC_RSZ] != WIRE_REC // 16:
        no("record size %d sixteens and not %d" % (blob[WC_RSZ],
                                                   WIRE_REC // 16))
    hsz = struct.unpack_from("<H", blob, WC_HSZ)[0]
    if hsz != WIRE_HDR:
        no("header size %d and not %d" % (hsz, WIRE_HDR))
    n = struct.unpack_from("<H", blob, WC_N)[0]
    if not 1 <= n <= WIRE_NMAX:
        no("record count %d, and it must be 1..%d" % (n, WIRE_NMAX))
        return bad
    if WIRE_HDR + n * WIRE_REC > len(blob):
        no("%d records do not fit in %d bytes" % (n, len(blob)))
        return bad
    date = blob[WC_DATE:WC_DATE + 8]
    if not date.decode("latin1").isdigit():
        no("the catalog date is %r and the field is eight digits" % date)

    scoff = struct.unpack_from("<H", blob, WC_SCOFF)[0]
    scn = struct.unpack_from("<H", blob, WC_SCN)[0]
    if scn and scoff + scn * WIRE_SC > len(blob):
        no("the %d-entry sidecar table at %d runs past the end"
           % (scn, scoff))
        scn = 0

    for one, two, row in row_twins(blob):
        no("%s and %s both read %r in the machine's list (SPEC.md 92.6)"
           % (one, two, row))

    seen = set()
    for i in range(n):
        o = WIRE_HDR + i * WIRE_REC
        stem = blob[o + WC_STEM:o + WC_STEM + 8].rstrip(b" ").decode("latin1")
        tag = "record %d (%s)" % (i, stem or "?")
        if not stem:
            no("%s has no stem" % tag)
        if stem in seen:
            no("%s: the stem appears twice" % tag)
        seen.add(stem)
        for ch in stem:
            if not (ch.isdigit() or "A" <= ch <= "Z" or ch in "_-"):
                no("%s: %r is not A-Z 0-9 _ -" % (tag, ch))
        title = blob[o + WC_TITLE:o + WC_TITLE + 24]
        if b"\0" not in title:
            no("%s: the title is not NUL-terminated inside its 24" % tag)
        for field, what in ((title, "title"),
                            (blob[o + WC_DESC:o + WC_DESC + WC_DESCN
                                  * WC_DESCW], "description")):
            for ch in field.split(b"\0")[0]:
                if ch < 0x20 or ch > 0x7E:
                    no("%s: the %s has a byte 0x%02X in it" % (tag, what, ch))
                    break
        if blob[o + WC_TIER] > 3:
            no("%s: tier %d" % (tag, blob[o + WC_TIER]))
        flags = blob[o + WC_FLAGS]
        if flags & ~(WF_DISK | WF_PIC | WF_NEW | WF_FLOPPY | WF_ARC):
            no("%s: unknown flag bits 0x%02X" % (tag, flags))
        arc = bool(flags & WF_ARC)
        needkb = struct.unpack_from("<H", blob, o + WC_NEEDKB)[0]
        rfmt, rneedw = blob[o + WC_PKGFMT], blob[o + WC_NEEDW]
        if blob[o + WC_NEEDW + 1:o + WIRE_REC] != b"\0" * (WIRE_REC - WC_NEEDW - 1):
            no("%s: the record's last bytes after WC_NEEDW are not zero" % tag)
        if arc:
            # SPEC.md 92.2's three rules for an archive record, and the third
            # is the COMPATIBILITY one: a Wire from before 92.13 does not know
            # bit 4 and would otherwise fetch a /wire/pkg/<STEM>.O88 that does
            # not exist. WF_FLOPPY beside it greys both buttons instead.
            if blob[o + WC_NSIDE]:
                no("%s: WF_ARC with %d sidecars, and an archive's n is 0 - "
                   "its extra files are entries in the stream (SPEC.md 92.2)"
                   % (tag, blob[o + WC_NSIDE]))
            if not flags & WF_FLOPPY:
                no("%s: WF_ARC without WF_FLOPPY. The writer sets bit 3 WITH "
                   "bit 4 (SPEC.md 92.2) so that a Wire from before 92.13 "
                   "greys the row with the floppy reason instead of fetching "
                   "a <STEM>.O88 that is not published" % tag)
        elif needkb:
            no("%s: WC_NEEDKB is %d on a record that is not an archive, and "
               "92.2 says zero otherwise" % (tag, needkb))
        nside = blob[o + WC_NSIDE]
        if nside > WIRE_SCMAX:
            no("%s: %d sidecars, and the record holds %d"
               % (tag, nside, WIRE_SCMAX))
        side0 = struct.unpack_from("<H", blob, o + WC_SIDE0)[0]
        if nside and side0 + nside > scn:
            no("%s: sidecars %d..%d are outside a %d-entry table"
               % (tag, side0, side0 + nside - 1, scn))
        if nside and not flags & WF_DISK:
            no("%s: it has sidecars and no WF_DISK, so Load Program would "
               "run it with its files nowhere" % tag)
        size = struct.unpack_from("<I", blob, o + WC_SIZE)[0]
        total = struct.unpack_from("<I", blob, o + WC_TOTAL)[0]
        if size == 0:
            no("%s: the package size is 0" % tag)
        if arc:
            # AN ARCHIVE IS BOUNDED BY WIRE_ARCMAX AND NOT BY WIRE_FILEMAX.
            # WC_SIZE is a dword and an archive is the first body over 64KB by
            # design, so the 63KB bound is simply the wrong one here - it is
            # what refused the site's real RUNCPM record at 231,463 bytes.
            # There is still a ceiling, because Content-Length arrives before
            # the body and the progress figure is computed from it.
            if size >= amax:
                no("%s: the archive is %d bytes and %s is %d, which "
                   "is the FIRST size refused and not the last accepted"
                   % (tag, size, bound_name(amax), amax))
        elif size > WIRE_FILEMAX:
            no("%s: %d bytes, over WIRE_FILEMAX %d - the machine's wr_catck "
               "refuses the WHOLE catalog for one such record whatever its "
               "flags, so a big file is a version 2 archive (SPEC.md 92.2, "
               "92.13.1)" % (tag, size, WIRE_FILEMAX))
        if total < size and not arc:
            # NOT ON AN ARCHIVE: WC_SIZE is the .WPK on the wire and WC_TOTAL
            # is what it unpacks to, and a tree of many small files carries
            # 96 bytes of container per entry - so the packed file really can
            # be the larger of the two, and it is not a fault.
            no("%s: WC_TOTAL %d is under WC_SIZE %d" % (tag, total, size))
        if arc and needkb < min((total + 1023) // 1024, NEEDKB_SAT):
            no("%s: WC_NEEDKB is %d and %d unpacked bytes need at least %d KB "
               "- a RAM disk sized on it would fill before the tree landed"
               % (tag, needkb, total, (total + 1023) // 1024))
        if arc and size_level(size) and rneedw < size_level(size):
            # without --pkgdir too: the site verifies a catalog whose video
            # archives are not in the repository (92.16.9)
            no("%s: an archive of %d bytes and WC_NEEDW %d - past %s it is "
               "level %d, or an older Wire offers a download it refuses "
               "(SPEC.md 92.16.3, 92.16.9)"
               % (tag, size, rneedw, "WIRE_BIGMAX" if size >= WIRE_BIGMAX
                  else "WIRE_ARCMAX", size_level(size)))
        tot = size
        side_pkgs = []
        for j in range(nside):
            e = scoff + (side0 + j) * WIRE_SC
            if e + WIRE_SC > len(blob):
                continue
            nm = blob[e:e + 12]
            # a full slot has no NUL and is a name of twelve (SPEC.md 92.2)
            sname = nm.split(b"\0")[0].decode("latin1")
            if not sname:
                no("%s: sidecar %d has no name" % (tag, j))
            sz = struct.unpack_from("<I", blob, e + WC_SCSIZE)[0]
            tot += sz
            if sz == 0 or sz > WIRE_FILEMAX:
                no("%s: sidecar %s is %d bytes" % (tag, sname, sz))
            if pkgdir:
                # THE SIDECARS ARE CROSS-CHECKED TOO, and they are the half
                # that matters more: the .O88 is fetched under the name the
                # USER chose in the Save dialog, but a sidecar is written
                # under the name in this table and its package looks for
                # exactly that. A size that disagrees with the published file
                # is a transfer wr_hdrdone refuses AFTER the .O88 has already
                # landed, which leaves half a program on somebody's disk.
                sp = pjoin(pkgdir, sname)
                if not os.path.exists(sp):
                    no("%s: sidecar %s is not in %s" % (tag, sname, pkgdir))
                elif os.path.getsize(sp) != sz:
                    no("%s: sidecar %s is %d bytes in the table and %d on "
                       "disk" % (tag, sname, sz, os.path.getsize(sp)))
                elif sname.upper().endswith(".O88"):
                    side_pkgs.append(open(sp, "rb").read())
        if total != tot and not arc:
            no("%s: WC_TOTAL is %d and the .O88 plus its sidecars is %d - "
               "Add to Disk's free-space check is decided on that figure, so "
               "a wrong one refuses a disk that would have fitted, or fills "
               "one that will not" % (tag, total, tot))

        if pkgdir and arc:
            # The published file is <STEM>.WPK and not <STEM>.O88 (SPEC.md
            # 92.2), and the three figures the record carries are all copies
            # of the archive header's - so the cross-check is against that
            # header rather than against the manifest that produced both.
            path = pjoin(pkgdir, stem + ".WPK")
            if not os.path.exists(path):
                no("%s: no %s.WPK in %s" % (tag, stem, pkgdir))
            else:
                ab = open(path, "rb").read()
                if len(ab) != size:
                    no("%s: WC_SIZE is %d and %s.WPK is %d - wr_hdrdone "
                       "checks Content-Length against it and refuses the "
                       "transfer" % (tag, size, stem, len(ab)))
                for m in arc_verify(ab, "%s.WPK" % stem, big=big):
                    no("%s: %s" % (tag, m))
                try:
                    ahdr, aents = arc_read(ab, "%s.WPK" % stem)
                except Refused:
                    ahdr = None
                if ahdr is not None:
                    if total != ahdr["total"]:
                        no("%s: WC_TOTAL is %d and the archive's own unpacked "
                           "total is %d" % (tag, total, ahdr["total"]))
                    if needkb != ahdr["needkb"]:
                        no("%s: WC_NEEDKB is %d and the archive's own figure "
                           "is %d - Load Program sizes the RAM disk store on "
                           "the record and fills it from the stream"
                           % (tag, needkb, ahdr["needkb"]))
                    v2 = ahdr["ver"] == WARC_VER2
                    pfmt = (pkg_fmt(aents[-1]["data"])
                            if ahdr["flags"] & WAH_PROGRAM else 0)
                    base = 2 if v2 else 1
                    # 92.16.3, 92.16.9: past the old bound is level 10, and
                    # at or past WIRE_BIGMAX level 11
                    base = size_level(size) or base
                    fmt_check(tag, rfmt, pfmt, rneedw,
                              fence_need(tag, base, rneedw,
                                         [x["data"] for x in aents
                                          if pkg_fmt(x["data"])]),
                              "the archive's program entry")
                    if v2 != bool(flags & WF_DISK):
                        no("%s: the archive is version %d and WF_DISK is %s - "
                           "the writer sets it on exactly the version 2 ones, "
                           "whose big entry no RAM disk store can hold, so "
                           "Load Program refuses it rather than mounting a "
                           "store that fails at the write (SPEC.md 92.13.1)"
                           % (tag, ahdr["ver"], "set" if flags & WF_DISK
                              else "clear"))
                    icon_check(tag, blob[o + WC_ICON:o + WC_ICON + 64],
                               aents[-1]["data"]
                               if ahdr["flags"] & WAH_PROGRAM else None,
                               "the archive's program entry")
        elif pkgdir:
            path = pjoin(pkgdir, stem + ".O88")
            alt = pjoin(pkgdir, stem.lower() + ".o88")
            path = path if os.path.exists(path) else alt
            if not os.path.exists(path):
                no("%s: no %s.O88 in %s" % (tag, stem, pkgdir))
            else:
                b = open(path, "rb").read()
                if len(b) != size:
                    no("%s: WC_SIZE is %d and the file is %d"
                       % (tag, size, len(b)))
                fmt_check(tag, rfmt, pkg_fmt(b), rneedw,
                          fence_need(tag, 1, rneedw, [b] + side_pkgs),
                          "the package")
                icon_check(tag, blob[o + WC_ICON:o + WC_ICON + 64], b,
                           "the package")
    return bad


def verify_index(blob, where, pkgdir=None):
    """[complaints] about wire.idx, every <STEM>.CAT it lists in `where`,
    and catalog.bin beside it, and the complementary rule across all of them
    (SPEC.md 92.16.6)."""
    bad = []

    def no(msg):
        bad.append(msg)

    if len(blob) < WIRE_HDR:
        return ["shorter than the %d-byte header" % WIRE_HDR]
    if blob[0:4] != IMAGIC:
        return ["the magic is %r and not %r" % (blob[0:4], IMAGIC)]
    if blob[WC_VER] != WIDX_VER or blob[WC_RSZ] != WIRE_REC // 16:
        no("version %d, entry size %d sixteens" % (blob[WC_VER],
                                                   blob[WC_RSZ]))
    if struct.unpack_from("<H", blob, WC_HSZ)[0] != WIRE_HDR:
        no("the header size is not %d" % WIRE_HDR)
    m = struct.unpack_from("<H", blob, WC_N)[0]
    if not 1 <= m <= WIDX_NMAX:
        return bad + ["%d entries, and an index holds 1..%d (WIDX_NMAX)"
                      % (m, WIDX_NMAX)]
    if len(blob) != WIRE_HDR + m * WIRE_REC:
        no("%d bytes for %d entries, and that is %d"
           % (len(blob), m, WIRE_HDR + m * WIRE_REC))
    if any(blob[10:14]) or any(blob[22:32]):
        no("the header's reserved bytes are not zero")
    if not blob[WC_DATE:WC_DATE + 8].decode("latin1").isdigit():
        no("the date is %r" % blob[WC_DATE:WC_DATE + 8])
    used = {}
    path = os.path.join(where, "catalog.bin")
    cats = []
    if not os.path.exists(path):
        no("no catalog.bin beside the index")
    else:
        cb = open(path, "rb").read()
        for x in verify(cb, pkgdir):
            no("catalog.bin: " + x)
        cats.append(("catalog.bin", cb))
    stems = set()
    for j in range(m):
        o = WIRE_HDR + j * WIRE_REC
        if o + WIRE_REC > len(blob):
            break
        e = blob[o:o + WIRE_REC]
        stem = e[0:8].rstrip(b" ").decode("latin1")
        tag = "index entry %d (%s)" % (j, stem or "?")
        if not stem or any(not (ch.isdigit() or "A" <= ch <= "Z"
                                or ch in "_-") for ch in stem):
            no("%s: the stem is not 1..8 of A-Z 0-9 _ -" % tag)
        if stem in stems:
            no("%s: listed twice" % tag)
        stems.add(stem)
        if b"\0" not in e[WC_TITLE:WC_TITLE + 24]:
            no("%s: the title is not NUL-terminated inside its 24" % tag)
        for field, what in ((e[WC_TITLE:WC_TITLE + 24], "title"),
                            (e[WC_DESC:WC_DESC + WC_DESCN * WC_DESCW],
                             "description")):
            for ch in field.split(b"\0")[0]:
                if ch < 0x20 or ch > 0x7E:
                    no("%s: the %s has a byte 0x%02X in it" % (tag, what, ch))
                    break
        if e[WC_FLAGS] & ~WF_NEW:
            no("%s: flag bits 0x%02X, and an entry carries WF_NEW only"
               % (tag, e[WC_FLAGS]))
        caps, level = e[WX_CAPS], e[WX_LEVEL]
        if caps & ~(WXC_BIG | WXC_HUGE):
            no("%s: caps 0x%02X - a cap bit comes WITH a level, and this "
               "tool knows WXC_BIG and WXC_HUGE" % (tag, caps))
        if caps & WXC_HUGE and not caps & WXC_BIG:
            no("%s: WXC_HUGE without WXC_BIG, and the reader tests it only "
               "once WXC_BIG has lifted the bound (SPEC.md 92.16.9)" % tag)
        floor = WIRE_HUGELEVEL if caps & WXC_HUGE else WIRE_BIGLEVEL
        if not floor <= level <= WIRE_LEVEL:
            no("%s: WX_LEVEL %d, and a catalog %sin the index is level "
               "%d..%d%s" % (tag, level, "with WXC_HUGE " if caps & WXC_HUGE
                             else "", floor, WIRE_LEVEL,
                             " - a level-10 Wire ignores the bit and would "
                             "refuse the whole catalog (SPEC.md 92.16.9)"
                             if caps & WXC_HUGE else ""))
        zero = (list(range(32, 34)) + list(range(36, 48))
                + [252, 254, 255])
        if any(e[k] for k in zero):
            no("%s: bytes that must be zero are not" % tag)
        icon = e[WC_ICON:WC_ICON + 64]
        if not any(icon[32:]):
            no("%s: the icon draws nothing" % tag)
        cpath = os.path.join(where, stem + ".CAT")
        if not os.path.exists(cpath):
            no("%s: no %s.CAT beside the index" % (tag, stem))
            continue
        cb = open(cpath, "rb").read()
        if len(cb) > WIRE_XCATMAX:
            no("%s: %s.CAT is %d bytes and WIRE_XCATMAX is %d"
               % (tag, stem, len(cb), WIRE_XCATMAX))
        for x in verify(cb, pkgdir, extra=caps):
            no("%s.CAT: %s" % (stem, x))
        cats.append((stem + ".CAT", cb))
    for name, cb in cats:
        if len(cb) < WIRE_HDR:
            continue
        n = struct.unpack_from("<H", cb, WC_N)[0]
        for i in range(n):
            o = WIRE_HDR + i * WIRE_REC
            if o + 8 > len(cb):
                break
            st = cb[o:o + 8].rstrip(b" ").decode("latin1")
            if st in used:
                no("%s is in %s and in %s - the catalogs are complementary "
                   "(SPEC.md 92.16.2)" % (st, used[st], name))
            used.setdefault(st, name)
    return bad


def dump_index(blob, out=sys.stdout):
    m = struct.unpack_from("<H", blob, WC_N)[0]
    print("WIDX v%d, %d catalogs, %s, %d bytes"
          % (blob[WC_VER], m, blob[WC_DATE:WC_DATE + 8].decode("latin1"),
             len(blob)), file=out)
    for j in range(m):
        o = WIRE_HDR + j * WIRE_REC
        e = blob[o:o + WIRE_REC]
        print("%-9s %-24s level %d caps %s%s"
              % (e[0:8].rstrip(b" ").decode("latin1"),
                 e[WC_TITLE:WC_TITLE + 24].split(b"\0")[0].decode("latin1"),
                 e[WX_LEVEL], ",".join(k for k, v in CAPS.items()
                                       if e[WX_CAPS] & v) or "-",
                 " NEW" if e[WC_FLAGS] & WF_NEW else ""), file=out)
        for k in range(WC_DESCN):
            d = e[WC_DESC + k * WC_DESCW:
                  WC_DESC + (k + 1) * WC_DESCW].split(b"\0")[0]
            if d:
                print("          | %s" % d.decode("latin1"), file=out)


# =============================================================================
# DUMP
# =============================================================================
def flagstr(f):
    return "".join(c for c, b in zip("DPNFA", (WF_DISK, WF_PIC, WF_NEW,
                                               WF_FLOPPY, WF_ARC))
                   if f & b) or "-"


def dump(blob, out=sys.stdout):
    n = struct.unpack_from("<H", blob, WC_N)[0]
    scoff = struct.unpack_from("<H", blob, WC_SCOFF)[0]
    scn = struct.unpack_from("<H", blob, WC_SCN)[0]
    print("WIRE v%d, %d records, %d sidecars, %s, %d bytes"
          % (blob[WC_VER], n, scn,
             blob[WC_DATE:WC_DATE + 8].decode("latin1"), len(blob)), file=out)
    print("%-9s %-24s %-9s %-5s %6s %7s %6s %-5s %s"
          % ("STEM", "TITLE", "TIER", "FLAGS", "SIZE", "TOTAL", "NEEDKB",
             "FMT/W", "SIDECARS"), file=out)
    for i in range(n):
        o = WIRE_HDR + i * WIRE_REC
        stem = blob[o:o + 8].rstrip(b" ").decode("latin1")
        title = blob[o + WC_TITLE:o + WC_TITLE + 24].split(b"\0")[0]
        nside = blob[o + WC_NSIDE]
        side0 = struct.unpack_from("<H", blob, o + WC_SIDE0)[0]
        names = []
        for j in range(nside):
            e = scoff + (side0 + j) * WIRE_SC
            names.append(blob[e:e + 12].split(b"\0")[0].decode("latin1"))
        print("%-9s %-24s %-9s %-5s %6d %7d %6d %-5s %s"
              % (stem, title.decode("latin1"), TIERS[blob[o + WC_TIER] & 3],
                 flagstr(blob[o + WC_FLAGS]),
                 struct.unpack_from("<I", blob, o + WC_SIZE)[0],
                 struct.unpack_from("<I", blob, o + WC_TOTAL)[0],
                 struct.unpack_from("<H", blob, o + WC_NEEDKB)[0],
                 "%d/%d" % (blob[o + WC_PKGFMT], blob[o + WC_NEEDW]),
                 ",".join(names)), file=out)
        for k in range(WC_DESCN):
            d = blob[o + WC_DESC + k * WC_DESCW:
                     o + WC_DESC + (k + 1) * WC_DESCW].split(b"\0")[0]
            if d:
                print("          | %s" % d.decode("latin1"), file=out)


# =============================================================================
# THE ARCHIVE - <STEM>.WPK, a folder tree in ONE stream (SPEC.md 92.13)
#
# The win is the CONNECTION and not the ratio. On a stop-and-wait TCP over a
# 4.77 MHz 8088, RunCPM's master disk is fifty-nine handshakes and fifty-nine
# slow starts as fifty-nine files, and one of each as an archive. Compression
# is the smaller half and is in the format because it is nearly free once the
# container exists.
#
# **METHOD 1 IS PINNED BY ITS DECODER**, not by this encoder. The website's
# `tools/wire.py` is a second writer and need not pick the same matches; what
# both owe is a stream `lzss_decode` below reproduces byte for byte, and that
# is the direction `tests/unit/t_wire.py` checks - encode, decode, compare.
# =============================================================================
def lzss_encode(src, chain=48):
    """SPEC.md 92.13's method 1: greedy matching with a one-step lazy check.

    Distance 1..WARC_DISTMAX, length WARC_LENMIN..WARC_LENMAX, groups of a
    flag byte and up to eight items, bit 0 first, a SET bit a literal. There
    is no window buffer on either side: the 8088 decodes into the whole file's
    claim and back-references are copies within it, so a distance is simply an
    offset back into what has already been written.

    `chain` bounds how many candidate positions a match search walks. It is a
    ratio-against-time knob and nothing in the format: the machine never runs
    this code, and the fast tier's budget is what it is for.
    """
    n = len(src)
    heads = {}
    items = []

    def insert(k):
        if k + WARC_LENMIN <= n:
            heads.setdefault(src[k:k + WARC_LENMIN], []).append(k)

    def match(pos):
        """(length, distance) of the best match at `pos`, or (0, 0)."""
        if pos + WARC_LENMIN > n:
            return 0, 0
        lst = heads.get(src[pos:pos + WARC_LENMIN])
        if not lst:
            return 0, 0
        limit = min(WARC_LENMAX, n - pos)
        best_l, best_d, tried = 0, 0, 0
        # Most recent first, so the distance only grows and the first one out
        # of range ends the walk.
        for cand in reversed(lst):
            d = pos - cand
            if d > WARC_DISTMAX:
                break
            tried += 1
            if tried > chain:
                break
            ln = 0
            while ln < limit and src[cand + ln] == src[pos + ln]:
                ln += 1
            if ln > best_l:
                best_l, best_d = ln, d
                if ln == limit:
                    break
        return (best_l, best_d) if best_l >= WARC_LENMIN else (0, 0)

    pos = 0
    while pos < n:
        ln, dist = match(pos)
        insert(pos)                 # AFTER the search: a distance of 0 is not
        if ln:                      # representable, so pos may not match pos
            ln2, _ = match(pos + 1)
            if ln2 > ln:
                # LAZY: a longer match one byte along pays for the literal.
                items.append((True, src[pos]))
                pos += 1
                continue
            for k in range(pos + 1, pos + ln):
                insert(k)
            items.append((False, (dist, ln)))
            pos += ln
        else:
            items.append((True, src[pos]))
            pos += 1

    out = bytearray()
    for i in range(0, len(items), 8):
        group = items[i:i + 8]
        flag = 0
        for k, (lit, _) in enumerate(group):
            if lit:
                flag |= 1 << k
        out.append(flag)
        for lit, v in group:
            if lit:
                out.append(v)
            else:
                dist, ln = v
                out.append((dist - 1) & 0xFF)
                out.append((((dist - 1) >> 8) << 4) | (ln - WARC_LENMIN))
    # NO PADDING ITEMS. The decoder stops on the output's length whatever is
    # left of the group, and then refuses stored bytes it did not consume - so
    # a padded last group is a stream that decodes and is then refused.
    return bytes(out)


def lzss_decode(body, want, what="the entry"):
    """SPEC.md 92.13's decoder, and the four refusals it pins.

    This is the REFERENCE: the 8088's unpacker is a resumable state machine
    over the same rules, and `--verify` is this one run over every entry. The
    refusals are the format's, not this file's - a distance past the start of
    the output, a copy that would pass its end, a stream that ends before the
    output is complete, and stored bytes left over when it is.
    """
    out = bytearray()
    p, n = 0, len(body)
    while len(out) < want:
        if p >= n:
            raise Refused("%s: the stream ends %d bytes short of its %d"
                          % (what, want - len(out), want))
        flag = body[p]
        p += 1
        for bit in range(8):
            if len(out) >= want:
                break
            if flag & (1 << bit):
                if p >= n:
                    raise Refused("%s: the stream ends inside a group, %d "
                                  "bytes short of its %d"
                                  % (what, want - len(out), want))
                out.append(body[p])
                p += 1
            else:
                if p + 2 > n:
                    raise Refused("%s: the stream ends inside a pair, %d "
                                  "bytes short of its %d"
                                  % (what, want - len(out), want))
                b0, b1 = body[p], body[p + 1]
                p += 2
                dist = (((b1 >> 4) << 8) | b0) + 1
                ln = (b1 & 15) + WARC_LENMIN
                if dist > len(out):
                    raise Refused("%s: a distance of %d at output byte %d "
                                  "reaches before the start of the entry"
                                  % (what, dist, len(out)))
                if len(out) + ln > want:
                    raise Refused("%s: a %d-byte copy at output byte %d would "
                                  "pass the entry's %d"
                                  % (what, ln, len(out), want))
                s = len(out) - dist
                # ONE BYTE AT A TIME, which is what makes a distance shorter
                # than the length a RUN - the decoder reads what it has just
                # written. `out[s:s+ln]` is a different format.
                for k in range(ln):
                    out.append(out[s + k])
    if p != n:
        raise Refused("%s: %d stored bytes are left over when the output is "
                      "complete" % (what, n - p))
    return bytes(out)


# --- names: an UPPERCASE 8.3, because the tree lands on a FAT12 volume --------
ARC_NAME_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
ARC_RESERVED = ({"CON", "PRN", "AUX", "NUL"}
                | {"COM%d" % i for i in range(1, 10)}
                | {"LPT%d" % i for i in range(1, 10)})


def arc_name(name, what, folder=False):
    """One path slot: 1..8 stem, 0..3 extension, A-Z 0-9 _ - and nothing else.

    **A TWELVE-CHARACTER NAME FILLS THE SLOT** (SPEC.md 92.13): the slot is
    NUL-padded when the name is shorter and carries no NUL at all when it is
    12, and the reader copies at most twelve bytes and stops at a NUL, which
    is `wr_sputn`'s rule. The first draft of 92.13 said NUL-TERMINATED, and
    five of the RunCPM master disk's 77 files are twelve characters
    (`CONSOLE7.COM`, `LEFT-OFF.TXT`), so the format's own motivating example
    would have been unpackable. The catalog's `WC_SCNAME` is the same slot
    (SPEC.md 92.2): it was kept NUL-terminated inside its 12 until
    v1.0.20261003 for no reason the reader had, and a sidecar name goes
    through this function now too.

    The writer refuses a lowercase name rather than upper-casing it, and that
    is deliberate: `readme` and `README` are one FAT12 directory entry, so a
    silent fold is two source files landing on top of each other, which the
    machine cannot see and the person who packed it cannot either. The folder
    slots take no extension, which is `tools/os88disk.py`'s `folder83` rule -
    a directory ENTRY is 8.3 at every level.
    """
    if not name:
        raise Refused("%s is empty" % what)
    if name != name.upper():
        raise Refused("%s is %r and every name in an archive is UPPERCASE - "
                      "it lands in a FAT12 directory, where a fold would put "
                      "two files on one entry (SPEC.md 92.13)" % (what, name))
    stem, dot, ext = name.partition(".")
    if folder and dot:
        raise Refused("%s is %r and a folder slot takes no extension" % (what,
                                                                        name))
    if not 1 <= len(stem) <= 8 or len(ext) > 3:
        raise Refused("%s is %r and an 8.3 name is a 1..8 stem and a 0..3 "
                      "extension" % (what, name))
    if stem in ARC_RESERVED:
        raise Refused("%s is %r and %s is a reserved DOS device name"
                      % (what, name, stem))
    for ch in stem + ext:
        if ch not in ARC_NAME_CHARS:
            raise Refused("%s is %r; A-Z 0-9 _ - only" % (what, name))
    if len(name) > WARC_SLOT:
        # Unreachable through the 8.3 check above - 8 + 1 + 3 is 12 - and here
        # because the slot's width is what the format actually pins.
        raise Refused("%s is %d bytes and a slot is %d"
                      % (what, len(name), WARC_SLOT))
    return name


def arc_slot(name):
    """A name in its 12 bytes: NUL-padded when short, FULL when it is 12."""
    return name.encode("ascii") + b"\0" * (WARC_SLOT - len(name))


def needkb_of(sizes):
    """The RAM disk KB a tree needs: the sum of ceil(size / 1024).

    PER ENTRY and not over the total, because a RAM disk store <= 2MB has a
    1KB extent (SPEC.md 62.9.10) and every file rounds up on its own. A tree
    of sixty 100-byte files needs 60KB there and 6KB of bytes.

    SATURATED at 0xFFFF, the word's top (92.16.9): only a tree past 64MB
    reaches it, which is past WIRE_BIGMAX and so never asked of a RAM disk -
    the reader refuses Load Program on it before WC_NEEDKB is read.
    """
    return min(sum((n + 1023) // 1024 for n in sizes), NEEDKB_SAT)


# =============================================================================
# THE ARCHIVE WRITER
# =============================================================================
def arc_scan(srcdir):
    """[(folders, name)] for every file under `srcdir`, sorted."""
    out = []
    for root, dirs, files in os.walk(srcdir):
        dirs.sort()
        rel = os.path.relpath(root, srcdir)
        parts = [] if rel == "." else rel.split(os.sep)
        for f in sorted(files):
            out.append((tuple(parts), f))
    return out


def arc_order_file(path):
    """A curated order: one relative path a line, '#' a comment."""
    out = []
    for raw in open(path):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.replace("\\", "/").strip("/").split("/")
        out.append((tuple(parts[:-1]), parts[-1]))
    if not out:
        raise Refused("%s names no entries" % path)
    return out


def archive(srcdir, home=None, program=None, order=None, big=False):
    bigcat = big                        # `big` is an ENTRY's, below
    """SPEC.md 92.13's writer. Deterministic: no timestamps, stable order."""
    if not os.path.isdir(srcdir):
        raise Refused("%s is not a directory" % srcdir)
    present = set(arc_scan(srcdir))
    if not present:
        raise Refused("%s has no files in it" % srcdir)

    if order:
        want = arc_order_file(order)
        seen = set()
        for key in want:
            if key in seen:
                raise Refused("%s names %s twice"
                              % (order, "/".join(key[0] + (key[1],))))
            seen.add(key)
            if key not in present:
                raise Refused("%s names %s and it is not under %s"
                              % (order, "/".join(key[0] + (key[1],)), srcdir))
        ents = want
    else:
        ents = sorted(present)

    if len(ents) > WARC_NMAX:
        raise Refused("%d entries; the format's count is 1..%d (SPEC.md 92.13)"
                      % (len(ents), WARC_NMAX))

    # --- the program entry, and why it also decides the GROUP order ----------
    prog = None
    if program:
        p = program.replace("\\", "/").strip("/").split("/")
        prog = (tuple(p[:-1]), p[-1])
        if prog not in ents:
            raise Refused("--program names %s and it is not one of the "
                          "entries" % program)
        if prog[0]:
            raise Refused("--program names %s and a program entry is at DEPTH "
                          "0: OSAPI_PKG_START runs it with the instance's "
                          "directory on the tree, which is where its overlay "
                          "and sidecars have to be (SPEC.md 92.14)" % program)
        if not prog[1].endswith(".O88"):
            raise Refused("--program names %s and a package is a .O88"
                          % program)
        if order:
            # The caller curated the order, so the caller owns this rule too -
            # moving the entry would be editing their list behind them.
            if ents[-1] != prog:
                raise Refused("--program names %s and it is entry %d of %d; "
                              "the program entry is LAST, so the claim that "
                              "holds it at the end of the transfer is what "
                              "OSAPI_PKG_START launches (SPEC.md 92.14)"
                              % (program, ents.index(prog) + 1, len(ents)))
        else:
            # SORTED puts the depth-0 group FIRST (an empty tuple sorts before
            # every other), and lifting one file out of it to the end would
            # leave that folder appearing twice - which is exactly the
            # grouping rule below. So the root group goes LAST as a whole,
            # with the program the last of it. Both of 92.13's ordering rules
            # then hold at once.
            root = [e for e in ents if not e[0] and e != prog]
            rest = [e for e in ents if e[0]]
            ents = rest + root + [prog]

    # --- GROUPED BY FOLDER (SPEC.md 92.13) ----------------------------------
    # The reader banks the folder it is standing in, so a tree in this order
    # costs one folder change per FOLDER rather than one per file - and a
    # folder change on a floppy is OSAPI_FILE_FIND walks and a GOTO, each
    # priced in int 13h calls (PERFORMANCE.md).
    groups = []
    for folders, _ in ents:
        if not groups or groups[-1] != folders:
            if folders in groups:
                raise Refused("the folder %s appears in two runs of entries; "
                              "92.13 groups by folder so the reader enters "
                              "each one once" % ("/".join(folders) or "<root>"))
            groups.append(folders)

    hometxt = ""
    if home:
        hometxt = arc_name(home, "the home folder %r" % home, folder=True)

    bodies, sizes, hdrs = [], [], []
    for folders, name in ents:
        if len(folders) > WARC_DEPTH:
            raise Refused("%s is %d folders deep and WARC_DEPTH is %d - the "
                          "path is %d slots and the last of them is the file "
                          "name" % ("/".join(folders + (name,)), len(folders),
                                    WARC_DEPTH, WARC_SLOTS))
        for f in folders:
            arc_name(f, "the folder %r in %s"
                     % (f, "/".join(folders + (name,))), folder=True)
        arc_name(name, "the file name in %s" % "/".join(folders + (name,)))

        raw = open(os.path.join(srcdir, *(folders + (name,))), "rb").read()
        # A FILE PAST WIRE_FILEMAX IS STORED, whatever LZSS would make of it
        # (SPEC.md 92.13.1): the reader passes it through the claim in pieces,
        # and an LZSS back-reference is a copy WITHIN the claim, so only a
        # stored body can be cut. It makes the archive version 2.
        big = len(raw) > WIRE_FILEMAX
        enc = lzss_encode(raw) if raw and not big else b""
        if enc and len(enc) < len(raw):
            method, body = WAM_LZSS, enc
        else:
            # NOT SMALLER IS NOT WORTH IT: a stored entry costs the reader no
            # decode at all, and an entry that grew would cost wire as well.
            method, body = WAM_STORED, raw

        e = bytearray(WARC_ENT)
        e[WA_METHOD] = method
        e[WA_DEPTH] = len(folders)
        struct.pack_into("<I", e, WA_STORED, len(body))
        struct.pack_into("<I", e, WA_SIZE, len(raw))
        for k, slot in enumerate(list(folders) + [name]):
            e[WA_PATH + k * WARC_SLOT:WA_PATH + (k + 1) * WARC_SLOT] = \
                arc_slot(slot)
        hdrs.append(bytes(e))
        bodies.append(body)
        sizes.append(len(raw))

    hdr = bytearray(WARC_HDR)
    hdr[WA_MAGIC:WA_MAGIC + 4] = AMAGIC
    v2 = max(sizes) > WIRE_FILEMAX
    hdr[WA_VER] = WARC_VER2 if v2 else WARC_VER
    hdr[WA_FLAGS] = WAH_PROGRAM if prog else 0
    struct.pack_into("<H", hdr, WA_N, len(ents))
    struct.pack_into("<I", hdr, WA_TOTAL, sum(sizes))
    struct.pack_into("<H", hdr, WA_NEEDKB, needkb_of(sizes))
    # THE CLAIM, capped: a big entry goes through it in pieces (92.13.1)
    struct.pack_into("<H", hdr, WA_MAXENT, min(max(sizes), WIRE_FILEMAX))
    hdr[WA_HOME:WA_HOME + WARC_SLOT] = arc_slot(hometxt)

    out = bytearray(hdr)
    for e, b in zip(hdrs, bodies):
        out += e
        out += b
    amax = arc_bound(bigcat)
    if len(out) >= amax:
        # The same bound `arc_verify` and the catalog's WC_SIZE check use, so
        # the writer never hands back an archive that cannot be published.
        raise Refused("the archive is %d bytes and %s is %d, the "
                      "FIRST size refused - the "
                      "record's WC_SIZE is checked against Content-Length "
                      "before the body arrives, so this one has no path "
                      "through the machine (SPEC.md 92.2%s). Split the tree, "
                      "or curate it with --order"
                      % (len(out), bound_name(amax),
                         amax, "" if bigcat else "; --big is for a catalog "
                         "whose index entry allows it, 92.16.3"))
    return bytes(out)


# =============================================================================
# THE ARCHIVE READER - SPEC.md 92.13's checks, written to REFUSE
# =============================================================================
def arc_read(blob, name="the archive", decode=True):
    """(header, entries) or Refused.

    Every check here is one the 8088's reader makes as the bytes arrive, and
    it says `That archive is not understood` for all of them at once. This
    one names the entry and the field, because a host can.
    """
    def no(msg):
        raise Refused("%s: %s" % (name, msg))

    def slot(buf, off, what, folder=False, allow_empty=False):
        # AT MOST TWELVE BYTES, STOPPING AT A NUL (SPEC.md 92.13): a slot with
        # no NUL in it is a twelve-character name and not a fault. What is
        # still a fault is a byte AFTER the NUL - the padding is zero, and a
        # reader that stops at the first NUL would never see what follows it.
        s = bytes(buf[off:off + WARC_SLOT])
        txt = s.split(b"\0")[0]
        if s[len(txt):] != b"\0" * (WARC_SLOT - len(txt)):
            no("%s has bytes after its NUL" % what)
        if not txt:
            if allow_empty:
                return ""
            no("%s is empty" % what)
        return arc_name(txt.decode("latin1"), what, folder=folder)

    if len(blob) < WARC_HDR:
        no("%d bytes, shorter than the %d-byte header" % (len(blob), WARC_HDR))
    if bytes(blob[WA_MAGIC:WA_MAGIC + 4]) != AMAGIC:
        no("magic is %r and not %r" % (bytes(blob[0:4]), AMAGIC))
    ver = blob[WA_VER]
    if ver not in (WARC_VER, WARC_VER2):
        no("format version %d and not %d or %d" % (ver, WARC_VER, WARC_VER2))
    hflags = blob[WA_FLAGS]
    if hflags & ~WAH_PROGRAM:
        no("header flag bits 0x%02X, and only WAH_PROGRAM is defined"
           % hflags)
    n = struct.unpack_from("<H", blob, WA_N)[0]
    if not 1 <= n <= WARC_NMAX:
        no("entry count %d, and it must be 1..%d" % (n, WARC_NMAX))
    if bytes(blob[28:WARC_HDR]) != b"\0" * 4:
        no("the header's +28 is not zero")
    maxent = struct.unpack_from("<H", blob, WA_MAXENT)[0]
    if maxent > WIRE_FILEMAX:
        no("the largest-entry figure is %d and WIRE_FILEMAX is %d - it is the "
           "ONE claim the reader makes for the whole transfer"
           % (maxent, WIRE_FILEMAX))
    hdr = {"flags": hflags, "n": n, "ver": ver,
           "total": struct.unpack_from("<I", blob, WA_TOTAL)[0],
           "needkb": struct.unpack_from("<H", blob, WA_NEEDKB)[0],
           "maxent": maxent,
           "home": slot(blob, WA_HOME, "%s's home folder" % name,
                        folder=True, allow_empty=True)}

    ents, p = [], WARC_HDR
    for i in range(n):
        if p + WARC_ENT > len(blob):
            no("entry %d's header runs past the end of the file" % i)
        e = blob[p:p + WARC_ENT]
        tag = "entry %d" % i
        method = e[WA_METHOD]
        if method not in (WAM_STORED, WAM_LZSS):
            no("%s has method %d" % (tag, method))
        depth = e[WA_DEPTH]
        if depth > WARC_DEPTH:
            no("%s has depth %d and WARC_DEPTH is %d" % (tag, depth,
                                                         WARC_DEPTH))
        if bytes(e[2:4]) != b"\0\0" or bytes(e[12:16]) != b"\0" * 4:
            no("%s has a reserved field that is not zero" % tag)
        stored = struct.unpack_from("<I", e, WA_STORED)[0]
        size = struct.unpack_from("<I", e, WA_SIZE)[0]
        if size > maxent and not (ver == WARC_VER2 and method == WAM_STORED):
            # PAST THE CLAIM is legal for exactly one entry: STORED, in a
            # version 2 archive, where the reader writes it in pieces of the
            # claim (SPEC.md 92.13.1). An LZSS entry's back-references are
            # copies within the claim, so the whole of it has to be there.
            no("%s is %d bytes and the header's largest-entry figure is %d - "
               "the claim was made from that figure alone, and only a STORED "
               "entry of a version 2 archive may pass it (SPEC.md 92.13.1)"
               % (tag, size, maxent))
        folders = tuple(slot(e, WA_PATH + k * WARC_SLOT,
                             "%s's folder slot %d" % (tag, k), folder=True)
                        for k in range(depth))
        fname = slot(e, WA_PATH + depth * WARC_SLOT, "%s's file name" % tag)
        for k in range(depth + 1, WARC_SLOTS):
            if bytes(e[WA_PATH + k * WARC_SLOT:
                       WA_PATH + (k + 1) * WARC_SLOT]) != b"\0" * WARC_SLOT:
                no("%s: path slot %d is past the file name and is not all-NUL"
                   % (tag, k))
        p += WARC_ENT
        if p + stored > len(blob):
            no("%s's %d-byte body runs past the end of the file"
               % (tag, stored))
        body = bytes(blob[p:p + stored])
        p += stored
        if method == WAM_STORED and stored != size:
            no("%s is stored and its body is %d bytes for an unpacked %d"
               % (tag, stored, size))
        data = None
        if decode:
            if method == WAM_STORED:
                data = body
            else:
                data = lzss_decode(body, size, "%s (%s)"
                                   % (tag, "/".join(folders + (fname,))))
        ents.append({"method": method, "depth": depth, "stored": stored,
                     "size": size, "folders": folders, "name": fname,
                     "data": data})
    if p != len(blob):
        no("%d bytes are left over after the last entry's body"
           % (len(blob) - p))
    return hdr, ents


def arc_verify(blob, name="the archive", big=False):
    """[complaints]. Empty is a good archive. `big`: it is for a catalog
    whose index entry carries WXC_BIG, bounded by WIRE_BIGMAX (92.16.3) - or
    a WX_CAPS byte, WXC_HUGE with it bounding it by WIRE_HUGEMAX (92.16.9)."""
    if big:
        amax = arc_bound(big)
        if len(blob) >= amax:
            return ["%s: %d bytes and %s is %d, the FIRST size "
                    "refused (SPEC.md %s)"
                    % (name, len(blob), bound_name(amax), amax,
                       "92.16.9" if amax == WIRE_HUGEMAX else "92.16.3")]
    elif len(blob) >= WIRE_ARCMAX:
        # FIRST, and before the structure: the whole file is what the record's
        # WC_SIZE will claim and what Content-Length is checked against, so an
        # archive over the bound cannot be published whatever is inside it.
        return ["%s: %d bytes and WIRE_ARCMAX is %d, the FIRST size refused "
                "- WC_SIZE is checked "
                "against Content-Length before the body, and the progress "
                "figure is computed from it (SPEC.md 92.2)"
                % (name, len(blob), WIRE_ARCMAX)]
    try:
        hdr, ents = arc_read(blob, name)
    except Refused as e:
        # The entries are read in sequence, so a structural fault makes
        # everything after it meaningless: one honest complaint, not fifty
        # guessed ones.
        return [str(e)]

    bad = []
    sizes = [e["size"] for e in ents]
    if hdr["total"] != sum(sizes):
        bad.append("%s: the header's unpacked total is %d and the entries add "
                   "to %d - Add to Disk's free-space check is decided on that "
                   "figure (SPEC.md 92.2's WC_TOTAL)"
                   % (name, hdr["total"], sum(sizes)))
    if hdr["needkb"] != needkb_of(sizes):
        bad.append("%s: the header's need-KB is %d and the entries need %d at "
                   "a 1KB extent - Load Program sizes the RAM disk on it "
                   "(SPEC.md 92.14)" % (name, hdr["needkb"],
                                        needkb_of(sizes)))
    if hdr["maxent"] != min(max(sizes), WIRE_FILEMAX):
        bad.append("%s: the header's largest entry is %d and the largest is "
                   "%d, capped at WIRE_FILEMAX %d (SPEC.md 92.13.1)"
                   % (name, hdr["maxent"], max(sizes), WIRE_FILEMAX))
    big = max(sizes) > WIRE_FILEMAX
    if big != (hdr["ver"] == WARC_VER2):
        # BOTH WAYS. A big entry in a version 1 archive is one a Wire from
        # before 92.13.1 lands every file BEFORE and then refuses, leaving
        # half a tree; a version 2 archive with no big entry is one those
        # Wires refuse for nothing.
        bad.append("%s: version %d with %s - the version is 2 exactly when "
                   "an entry is past WIRE_FILEMAX (SPEC.md 92.13.1)"
                   % (name, hdr["ver"], "an entry of %d bytes" % max(sizes)
                      if big else "no entry past WIRE_FILEMAX"))

    groups, seen = [], set()
    for e in ents:
        if not groups or groups[-1] != e["folders"]:
            if e["folders"] in seen:
                bad.append("%s: the folder %s appears in two runs of entries, "
                           "so the reader enters it twice - 92.13 groups by "
                           "folder" % (name,
                                       "/".join(e["folders"]) or "<root>"))
            groups.append(e["folders"])
            seen.add(e["folders"])
    paths = ["/".join(e["folders"] + (e["name"],)) for e in ents]
    for i, path in enumerate(paths):
        if path in paths[:i]:
            bad.append("%s: %s appears twice, and the second write lands on "
                       "the first" % (name, path))

    if hdr["flags"] & WAH_PROGRAM:
        last = ents[-1]
        if last["depth"] or not last["name"].endswith(".O88"):
            bad.append("%s: WAH_PROGRAM is set and the last entry is %s - it "
                       "is the .O88 at depth 0 that OSAPI_PKG_START launches "
                       "(SPEC.md 92.14)" % (name, paths[-1]))
        elif last["data"] is not None:
            try:
                o88_header(last["data"], paths[-1])
            except Refused as e:
                bad.append("%s: %s" % (name, e))
    return bad


def arc_icon(hdr, ents, name):
    """The 64 bytes a WF_ARC record's WC_ICON carries.

    An archive's picture is its PROGRAM's own OS88_ICON16 when it declares
    one, for the reason a package's is: the Disk window draws that icon for
    the file the tree lands as, and a row showing something else puts one
    program under two pictures. An archive with no WAH_PROGRAM - a CP/M game
    into RUNCPM/A/1 - has no program to ask, so it gets the generic.
    """
    if hdr["flags"] & WAH_PROGRAM and ents[-1]["data"] is not None:
        try:
            return icon_of(ents[-1]["data"], "%s's program entry" % name)
        except Refused:
            pass
    return struct.pack("<32H", *(GENERIC_ICON_MASK + GENERIC_ICON_DATA))


def arc_dump(blob, name, out=sys.stdout):
    hdr, ents = arc_read(blob, name)
    print("WPAK v%d, %d entries, %d bytes packed, %d unpacked, %d KB needed, "
          "largest %d%s%s"
          % (hdr["ver"], hdr["n"], len(blob), hdr["total"], hdr["needkb"],
             hdr["maxent"],
             ", home %s" % hdr["home"] if hdr["home"] else ", no home",
             ", WAH_PROGRAM" if hdr["flags"] & WAH_PROGRAM else ""), file=out)
    print("%-4s %-6s %8s %8s %5s  %s"
          % ("#", "METHOD", "STORED", "UNPACKED", "%", "PATH"), file=out)
    for i, e in enumerate(ents):
        pct = (100 * e["stored"] // e["size"]) if e["size"] else 100
        print("%-4d %-6s %8d %8d %4d%%  %s"
              % (i, "LZSS" if e["method"] == WAM_LZSS else "stored",
                 e["stored"], e["size"], pct,
                 "/".join(e["folders"] + (e["name"],))), file=out)


# =============================================================================
# THE PICTURE - a stdlib PNG reader, and a 1:1 CROP (SPEC.md 92.3)
#
# The site's captures are what the machine drew: 1-bit grayscale off a
# Hercules or a CGA, 4-bit palette off a VGA. So the reader handles bit depths
# 1, 2, 4 and 8 for grayscale and palette and 8-bit truecolour, which covers
# every screenshot this project produces and nothing it does not.
#
# It is a CROP and never a scale. A scaled 16-colour UI is mush; a crop is the
# program, at the pixels it was drawn with.
# =============================================================================
def png_read(path):
    """(width, height, getpixel) where getpixel(x, y) -> (r, g, b)."""
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Refused("%s is not a PNG" % path)
    pos, idat, plte, hdr, trns = 8, [], None, None, None
    while pos + 8 <= len(data):
        ln, typ = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if hdr is None:
        raise Refused("%s has no IHDR" % path)
    w, h, depth, ctype, comp, filt, interlace = hdr
    if interlace:
        raise Refused("%s is interlaced; the site's captures are not" % path)
    if ctype not in (0, 2, 3, 6):
        raise Refused("%s has colour type %d" % (path, ctype))
    chans = {0: 1, 2: 3, 3: 1, 6: 4}[ctype]
    if ctype in (2, 6) and depth != 8:
        raise Refused("%s is %d-bit truecolour; 8 only" % (path, depth))
    if depth not in (1, 2, 4, 8):
        raise Refused("%s is %d bits a sample" % (path, depth))

    raw = zlib.decompress(b"".join(idat))
    bpp = max(1, chans * depth // 8)
    stride = (w * chans * depth + 7) // 8
    rows, prev, p = [], bytearray(stride), 0
    for _ in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                b = prev[i]
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        elif ft != 0:
            raise Refused("%s uses filter %d" % (path, ft))
        rows.append(bytes(line))
        prev = line

    maxv = (1 << depth) - 1

    def sample(row, i):
        if depth == 8:
            return row[i]
        per = 8 // depth
        return (row[i // per] >> (8 - depth * (i % per + 1))) & maxv

    def getpixel(x, y):
        row = rows[y]
        if ctype == 3:
            idx = sample(row, x)
            if plte is None or idx * 3 + 3 > len(plte):
                return (0, 0, 0)
            return tuple(plte[idx * 3:idx * 3 + 3])
        if ctype == 0:
            v = sample(row, x) * 255 // maxv
            return (v, v, v)
        v = row[x * chans:x * chans + 3]
        return (v[0], v[1], v[2])

    return w, h, getpixel


def cut(path, x0, y0):
    """WIRE_PICW x WIRE_PICH at (x0, y0), 1 = ink (SPEC.md 92.3)."""
    w, h, get = png_read(path)
    if x0 < 0 or y0 < 0 or x0 + WIRE_PICW > w or y0 + WIRE_PICH > h:
        raise Refused("a %dx%d crop at (%d, %d) does not fit a %dx%d image"
                      % (WIRE_PICW, WIRE_PICH, x0, y0, w, h))
    out = bytearray(WIRE_PICSZ)
    for y in range(WIRE_PICH):
        for x in range(WIRE_PICW):
            r, g, b = get(x0 + x, y0 + y)
            # Rec. 601 luma, and the threshold is the MIDPOINT: everything
            # this reads is a two-tone or sixteen-colour UI, so there is no
            # dither to preserve and nothing in the middle to lose.
            if (r * 299 + g * 587 + b * 114) // 1000 < 128:
                out[y * WIRE_PICB + (x >> 3)] |= 0x80 >> (x & 7)
    return bytes(out)


# =============================================================================
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pack", metavar="MANIFEST.json")
    ap.add_argument("--pkgdir", metavar="DIR", action="append",
                    help="with --pack, where the .o88 files and sidecars are, "
                         "under the names the manifest gives; with --verify, "
                         "the PUBLISHED /wire/pkg/ directory, where each one "
                         "is named <STEM>.O88. Repeat it to search several, "
                         "first match winning: the site's video archives are "
                         "built outside public/ (SPEC.md 92.16.9)")
    ap.add_argument("--picdir", metavar="DIR",
                    help="where <STEM>.PIC files are; a stem with one gets "
                         "WF_PIC")
    ap.add_argument("--date", metavar="YYYYMMDD")
    ap.add_argument("--verify", metavar="FILE",
                    help="a catalog.bin, a wire.idx (with every catalog "
                         "beside it) or a .WPK; the magic says which")
    ap.add_argument("--dump", metavar="FILE",
                    help="a catalog.bin, a .CAT, a wire.idx or a .WPK")
    ap.add_argument("--archive", metavar="OUT.WPK",
                    help="pack --srcdir's tree into this archive "
                         "(SPEC.md 92.13)")
    ap.add_argument("--srcdir", metavar="DIR",
                    help="with --archive, the folder tree to pack; every file "
                         "and folder name an uppercase 8.3")
    ap.add_argument("--home", metavar="NAME",
                    help="with --archive, the folder the whole tree lands "
                         "under ('RUNCPM'). Omitted, it lands where the "
                         "dialog points")
    ap.add_argument("--program", metavar="FILE",
                    help="with --archive, the .O88 at depth 0 that Load "
                         "Program runs when the tree has landed; it is "
                         "written LAST and sets WAH_PROGRAM")
    ap.add_argument("--order", metavar="LIST.txt",
                    help="with --archive, a curated order: one relative path "
                         "a line, '#' a comment. It also SELECTS - a file "
                         "under --srcdir that it does not name is left out")
    ap.add_argument("--big", action="store_true",
                    help="with --archive or --verify of a .WPK: it is for a "
                         "catalog whose index entry carries WXC_BIG, bounded "
                         "by WIRE_BIGMAX and not WIRE_ARCMAX (SPEC.md 92.16.3)")
    ap.add_argument("--huge", action="store_true",
                    help="with --big: the catalog's entry carries WXC_HUGE "
                         "too, bounded by WIRE_HUGEMAX (SPEC.md 92.16.9)")
    ap.add_argument("--pic", metavar="IN.png")
    ap.add_argument("--crop", metavar="X,Y", default="0,0")
    ap.add_argument("-o", "--out", metavar="OUT")
    a = ap.parse_args()
    if a.pkgdir:
        a.pkgdir = os.pathsep.join(a.pkgdir)
    if a.huge:
        if not a.big:
            ap.error("--huge lifts --big's bound; give both")
        a.big = WXC_BIG | WXC_HUGE

    try:
        if a.pack:
            if not a.pkgdir or not a.out:
                sys.exit("os88wire: --pack needs --pkgdir and --out")
            m = json.load(open(a.pack))
            files = pack_all(m, a.pkgdir, a.picdir, a.date)
            blob = files["catalog.bin"]
            with open(a.out, "wb") as f:
                f.write(blob)
            n = struct.unpack_from("<H", blob, WC_N)[0]
            print("os88wire: %s - %d records, %d bytes of %d"
                  % (a.out, n, len(blob), WIRE_CATMAX))
            bad = verify(blob)          # THE WRITER CHECKS ITS OWN OUTPUT.
            caps = {}                   # ...and the index's catalogs, beside
            if "wire.idx" in files:     # it (SPEC.md 92.16.6)
                ib = files["wire.idx"]
                for j in range(struct.unpack_from("<H", ib, WC_N)[0]):
                    o = WIRE_HDR + j * WIRE_REC
                    caps[ib[o:o + 8].rstrip(b" ").decode("latin1")
                         + ".CAT"] = ib[o + WX_CAPS]
            for name, b in files.items():
                if name == "catalog.bin":
                    continue
                p = os.path.join(os.path.dirname(a.out) or ".", name)
                with open(p, "wb") as f:
                    f.write(b)
                print("os88wire: %s - %d bytes" % (p, len(b)))
                if name in caps:
                    bad += ["%s: %s" % (name, x)
                            for x in verify(b, extra=caps[name])]
            if bad:                     # A packer and a verifier that never
                for b in bad:           # meet is two readings of one format,
                    print("  FAIL: " + b)   # which is the drift this file
                return 1                    # exists to prevent.
            return 0                        #
                                            # NOT with --pkgdir: that
                                            # cross-check is against the
                                            # PUBLISHED /wire/pkg/, where a
                                            # file is named <STEM>.O88, and
                                            # --pkgdir here is the BUILD tree,
                                            # where it is named whatever the
                                            # Makefile calls it
        if a.archive:
            if not a.srcdir:
                sys.exit("os88wire: --archive needs --srcdir")
            blob = archive(a.srcdir, a.home, a.program, a.order, big=a.big)
            with open(a.archive, "wb") as f:
                f.write(blob)
            hdr, _ = arc_read(blob, a.archive)
            print("os88wire: %s - %d entries, %d bytes of %d unpacked (%d%%), "
                  "%d KB needed"
                  % (a.archive, hdr["n"], len(blob), hdr["total"],
                     100 * len(blob) // max(1, hdr["total"]), hdr["needkb"]))
            bad = arc_verify(blob, a.archive, big=a.big)  # THE WRITER CHECKS ITS OWN
            for b in bad:                       # OUTPUT, for --pack's reason
                print("  FAIL: " + b)
            return 1 if bad else 0
        if a.verify:
            blob = open(a.verify, "rb").read()
            # THE MAGIC SAYS WHICH. Both formats are this file's and both are
            # read off the same /wire/ tree, so one flag rather than two is
            # one fewer way to point the wrong reader at a file.
            if blob[:4] == AMAGIC:
                bad = arc_verify(blob, os.path.basename(a.verify), big=a.big)
            elif blob[:4] == IMAGIC:
                bad = verify_index(blob, os.path.dirname(a.verify) or ".",
                                   a.pkgdir)
            else:
                bad = verify(blob, a.pkgdir)
            for b in bad:
                print("FAIL: " + b)
            print("os88wire: %s %s" % (a.verify, "FAILED" if bad else "ok"))
            return 1 if bad else 0
        if a.dump:
            blob = open(a.dump, "rb").read()
            if blob[:4] == AMAGIC:
                arc_dump(blob, os.path.basename(a.dump))
            elif blob[:4] == IMAGIC:
                dump_index(blob)
            else:
                dump(blob)
            return 0
        if a.pic:
            if not a.out:
                sys.exit("os88wire: --pic needs --out")
            x, y = (int(v) for v in a.crop.split(","))
            with open(a.out, "wb") as f:
                f.write(cut(a.pic, x, y))
            print("os88wire: %s - %dx%d at (%d, %d), %d bytes"
                  % (a.out, WIRE_PICW, WIRE_PICH, x, y, WIRE_PICSZ))
            return 0
    except Refused as e:
        print("os88wire: refused - %s" % e, file=sys.stderr)
        return 1
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
