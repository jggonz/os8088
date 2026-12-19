#!/usr/bin/env python3
"""Every package and driver, validated again - and the images proved fresh.

    python3 tests/unit/t_pkg.py

`tools/os88pkg.py` and `tools/os88drv.py` validate a package as they stamp it,
and they are thorough.  What neither can answer is a question about the
FLOPPY, because by then their job is over:

  1. IS THE FILE ON THE DISK THE ONE THIS TREE JUST BUILT?  CLAUDE.md is
     blunt about why that matters - *"a stale image is indistinguishable from
     a change that did nothing"* - and it has really happened here: the repo
     used to force-add 41 built artifacts, `make check-images` existed
     precisely to catch them going stale, and it caught two "Rebuild the
     shipped images" commits and a merge that shipped a Paint two fixes out
     of date.  That check went away with the committed binaries.  This is the
     half worth keeping: every file on every image must be byte-identical to
     the artifact in `build/` it was made from.

  2. IS THE HEADER STILL A HEADER once it is on the volume?  A package is
     read off the disk and FAR-CALLED at `PKG_DISP` (+12) with no further
     checking beyond the loader's own, so a wrong byte there sends the kernel
     into the package's data on the first paint (SPEC.md 20.2).  The
     validation is re-done here from the SPEC rather than by importing
     os88pkg, for the reason t_image.py gives at length: a writer and a
     reader that share code agree with each other about the same wrong thing.

  3. DOES THE VERSION BYTE STILL SEPARATE THE TWO SPECIES?  An application is
     v3 and a driver is v4, and that is load-bearing rather than cosmetic
     (SPEC.md 51): `ld_check_hdr` refuses a v4, which is the second of the two
     independent gates stopping a `.DRV` being double-clicked into the
     application loader - the first being that the mount only types `*.O88`.
"""
import glob
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from harness import check, eq, done                       # noqa: E402
from t_image import Vol, read, SYSTEM_IMAGES, DATA_IMAGES  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88drv                                            # noqa: E402
import os88pkg                                            # noqa: E402

MAGIC = 0x384F                       # 'O','8'
V_APP, V_DRV, V_MOD = os88pkg.PKG_FMT, os88drv.DRV_VER, 5  # package / driver / module
                                     # (SPEC.md 20.2.0: the first two move with the API table)
DISPATCH = bytes((0xFF, 0xD5, 0xCB))  # call bp / retf, at +12
HEADER = 32
ICON_END = 96
APP_MAX_SIZE = 0xFE00                # kernel/kernel.asm, apps/os88api.inc
DRV_MAX = 40 * 1024                  # DRV_MAX_KB in kernel/driver.inc
# tools/os88drv.py's own list. 0x40 is NOT a kernel driver class: it is a
# driver's own loadable half (OS88_OVERLAY, SPEC.md 52.11), which the kernel
# never loads - its OWNER does - and which is stamped here because the header,
# the dispatcher and the one-claim load discipline are identical.
DRV_CLASSES = {1: "sound", 2: "disk", 3: "debug", 4: "net", 5: "file", 6: "point", 7: "ems",
               8: "file2", 9: "cd", 10: "http", 11: "joy",
               12: "zip", 0x40: "overlay"}
MAP_MAGIC = b"O8MM"
MOD_H_IMG, MOD_H_NENT = 8, 10




def app(blob, nm, flags, entry, image, bss):
    """SPEC.md 20.2 - a v3 application package."""
    # Every bit of the flags byte has a meaning now: 0 an embedded icon, 1 an
    # association block (SPEC.md 54.6), 2 the FILE longer than the image on
    # purpose (SPEC.md 20.12), 3-4 SHORTER because compressed and in which
    # format (SPEC.md 20.13), 5 a shipped document glyph (SPEC.md 54.3.2), 6
    # OS88_F_DESK (SPEC.md 11.103.9) and 7 OS88_F_STIK, the Sticky App card
    # (SPEC.md 110.12) - which, being in the clear prefix, is checked here off
    # the FILE as the menu reads it, compressed or not.
    if flags & 0x80:
        at = (96 if flags & 1 else 32) + (16 if flags & 2 else 0) + \
            (16 if flags & 0x20 else 0)     # the card follows the prefix,
        card = blob[at:at + 192]            # counted here rather than asked
        ok = (len(card) == 192 and card[0:4] == b"SA\x01\x00"
              and 0 in card[4:28] and card[4] != 0 and 0 in card[28:64])
        check(ok, "%s: its Sticky App card is where bit 7 says" % nm,
              got=card[:28],
              why="flags bit 7 promises a card the Sticky Apps menu reads "
                  "out of the first sector (SPEC.md 110.12)")
    if flags & 0x20:
        check(flags & 3 == 3, "%s: the shipped glyph has an icon and a "
              "declaration in front of it" % nm, got=hex(flags),
              why="SPEC.md 54.3.2: the block sits at 112, after both")
        check(entry >= 128, "%s: entry is past the document-glyph block" % nm,
              got=hex(entry), want=">= 0x80")
        check(any(blob[112:120]), "%s: the shipped glyph is not blank" % nm,
              why="all-zero is the UNRESOLVED sentinel (SPEC.md 54.2), so the "
                  "kernel would reduce the icon after all")
        check(not any(blob[120:128]), "%s: the glyph block's reserved bytes are 0" % nm)
    if flags & 0x0C == 0x0C:
        # PARTS AND A PACKED IMAGE (SPEC.md 20.13.8): the image's own stream
        # ends at the link word, and it has to unpack to the image exactly -
        # what the kernel's step 6a will do with those bytes
        plen = struct.unpack_from("<H", blob, 4)[0]
        if check(32 < plen < image and plen <= len(blob),
                 "%s: the packed image's length lies inside the image and "
                 "the file" % nm, got=plen, want="33..%d" % (image - 1)):
            check(len(os88pkg.image_unwrap(blob)) == image,
                  "%s: the packed image unpacks to %d bytes" % (nm, image))
    lo = ICON_END if flags & 1 else HEADER
    check(lo <= entry < image, "%s: entry +0x%04X is inside the image" % (nm, entry),
          got=hex(entry), want="0x%04X..0x%04X" % (lo, image))
    check(image + bss <= APP_MAX_SIZE, "%s: image + bss fits APP_MAX_SIZE" % nm,
          "image and bss share one 64KB segment (SPEC.md 33)",
          got=image + bss, want="<= %d" % APP_MAX_SIZE)


def driver(blob, nm, cls, entry, image):
    """SPEC.md 51 - a v4 driver. Offset +3 is the CLASS, not flags, and its
    bss ships INSIDE the image, which is what lets drv_load make exactly one
    claim at the size the directory entry already reported."""
    check(cls in DRV_CLASSES, "%s: class %d is one the kernel knows" % (nm, cls),
          got=cls, want=sorted(DRV_CLASSES))
    check(HEADER <= entry < image, "%s: entry +0x%04X is inside the image" % (nm, entry),
          got=hex(entry), want="0x%04X..0x%04X" % (HEADER, image))
    check(image <= DRV_MAX, "%s: fits the kernel's driver claim" % nm,
          got=image, want="<= %d" % DRV_MAX)


def module(blob, nm):
    """SPEC.md 2.8 - an on-demand module: code that ships BESIDE a package.

    The `.drv` on the floppy is the module image ALREADY EXTRACTED from the
    kernel, so it carries the v5 header and no `O8MM` trailer - that map
    lives in `build/kernel.bin`, which is what `tools/os88mod.py` reads to cut
    these out. Looking for a trailer here was this file's second wrong
    assumption about a format it had not read.
    """
    ver, ident, img, nent = blob[2], blob[3], struct.unpack_from("<H", blob, MOD_H_IMG)[0], blob[MOD_H_NENT]
    # There is no MOD_NENT (SPEC.md 2.8.1): the KERNEL's count for this
    # module rides in kernel.bin's O8MM map and tools/os88mod.py demands
    # equality there. What is checkable from the file alone is that it has
    # an entry and that its entry table fits inside it.
    check(nent >= 1 and 12 + 2 * nent <= img,
          "%s: declares at least one entry, and its table fits" % nm,
          "mod_check refuses anything else at run time, and a module the kernel "
          "refuses is a Control Panel page that does not open", got=nent)
    check(img <= len(blob), "%s: header image size is inside the file" % nm,
          got=img, want="<= %d" % len(blob))


def header(blob, nm):
    """The 32-byte header, checked from SPEC.md 20.2/51/2.8. Returns the version.

    THREE SPECIES SHARE THE MAGIC and they are not the same record: offset +3
    is `flags` in an application, the CLASS in a driver, and part of a module
    id - so a single struct read that "works" for all of them is reading
    different fields and calling them one name. That was this file's first
    version, and it reported nine failures on a perfectly good tree.
    """
    if not check(len(blob) >= HEADER, "%s: shorter than a header" % nm, got=len(blob)):
        return None
    magic, ver, b3, link, entry, image, b6 = struct.unpack_from("<HBBHHHH", blob, 0)
    eq(magic, MAGIC, "%s: magic is 'O8'" % nm)
    if not check(ver in (V_APP, V_DRV, V_MOD),
                 "%s: version is %d (app), %d (driver) or %d (module)"
                 % (nm, V_APP, V_DRV, V_MOD), got=ver):
        return None
    if ver == V_MOD:
        module(blob, nm)
        return ver
    if not (ver == V_APP and b3 & 0x0C == 0x0C):
        eq(link, 0, "%s: links at org 0" % nm,
           "a v3/v4 package owns a segment and is loaded on a paragraph "
           "boundary (SPEC.md 20.1) - a non-zero link base is a v2 image, and "
           "the one package whose link word is not zero is a parted one with "
           "a packed image (SPEC.md 20.13.8)")
    eq(blob[12:15], DISPATCH, "%s: carries the dispatcher at +12" % nm,
       "the kernel far-calls +12 to reach every callback (SPEC.md 20.2); a "
       "package without it sends the kernel into its own data on the first paint")
    if ver == V_APP and b3 & 0x0C == 0x0C:
        # PARTS AND A PACKED IMAGE (SPEC.md 20.13.8): the bound the kernel
        # takes is the LINK WORD - the packed stream's length, which
        # ld_check_hdr puts in [ld_fsz] in place of the file's - and app()
        # holds it inside the image and the file. The FILE may be shorter
        # than the image: MIDIRack's 36,490-byte image packs to 29,141 and
        # its one part is 772, so the file is 29,956 (SPEC.md 105.9.5)
        check(32 <= image <= 0xFFFF,
              "%s: image %d fits the 16-bit field" % (nm, image), got=image)
    elif ver == V_APP and b3 & 4:
        # FLAGS BIT 2: the file is longer than the image ON PURPOSE, and the
        # tail is the package's own to read (SPEC.md 20.12). The truncation
        # guard becomes image <= file, which is still exact about the half
        # the kernel loads - and it is the ONLY thing the kernel learns about
        # parts, so this is where that has to be said.
        check(32 <= image <= len(blob),
              "%s: image %d is inside its %d-byte file" % (nm, image, len(blob)),
              got=image, want="32..%d" % len(blob),
              why="flags bit 2 lifts `image == file size`, not the bound - a "
                  "package whose image runs past its own file is a truncated "
                  "copy however the flag reads")
    elif ver == V_APP and b3 & 8:
        # COMPRESSED (SPEC.md 20.13.2): `image` keeps meaning the UNPACKED
        # bytes, so the file is SHORTER than it - which is the case the
        # truncated-file guard refuses without the bit, and the reason a
        # compressed package needs no version bump to be refused by an older
        # kernel.
        check(image > len(blob),
              "%s: compressed, so the image %d is bigger than its %d-byte file"
              % (nm, image, len(blob)), got=image, want=">%d" % len(blob),
              why="a compressed package that saved nothing should have been "
                  "shipped uncompressed - os88pkg.py refuses to write one")
        check(32 <= image <= 0xFFFF,
              "%s: image %d fits the 16-bit field" % (nm, image), got=image)
    else:
        eq(image, len(blob), "%s: image size field matches the file" % nm)
    if ver == V_APP:
        app(blob, nm, b3, entry, image, b6)
    else:
        driver(blob, nm, b3, entry, image)
    return ver


def op_big_refusals():
    """SPEC.md 20.12.15 - the bounds os88pkg's lay_out_parts REFUSES on an
    OP_BIG row, each one run in-process against a one-row table. The only
    package that builds an OP_BIG row is a soak row's fixture, and it takes
    the accepting path alone, so without these a refusal deleted from the
    packer leaves every fast and full row green. The part's bytes and its
    compressor are stubbed: what is under test is the packer's arithmetic on
    the lengths, not lz4 - and a stream of 0x10000 bytes is the sentinel case
    no honest input could be searched for."""
    import contextlib
    import io
    P = os88pkg

    def lay(flags, body=b"\x01" * 64, packs=None, nofilt=(), zkb=0):
        out = bytearray(P.PARTS_HDR + P.PART_ROW)
        struct.pack_into("<BBHHH", out, P.PARTS_HDR, P.PK_SEG, flags, 0, 0, zkb)
        it = iter(packs or ())
        saved = P.read_file, P.compress_part
        P.read_file = lambda path: body
        P.compress_part = lambda i, b, fmt, filt=True, zfill=False: (
            lambda n: (b"\0" * n, n))(next(it))
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err), \
                    contextlib.redirect_stdout(io.StringIO()):
                P.lay_out_parts(out, 0, 1, [] if flags & P.OPF_ZERO
                                else ["part0"], "lz4", nofilt)
            code = 0
        except SystemExit as e:
            code = e.code
        finally:
            P.read_file, P.compress_part = saved
        return code, err.getvalue(), out

    BIG, COMP, LAZY = P.OPF_BIG, P.OPF_COMP, P.OPF_LAZY
    cases = (
        ("OP_BIG with OP_ZERO", dict(flags=BIG | P.OPF_ZERO, zkb=1),
         "OP_BIG with OP_ZERO, OP_XMS, OP_ZFILL or OP_ARENA"),
        ("a body past OP_BIGMAX", dict(flags=BIG, body=bytes(P.OP_BIGMAX + 1)),
         "past OP_BIGMAX"),
        ("a packed length at OP_BIGPK", dict(flags=BIG | COMP,
                                             packs=(P.OP_BIGPK,)),
         "packed length is 19 bits"),
        ("a lazy row packing to a low word of 0, both ways",
         dict(flags=BIG | COMP | LAZY, packs=(0x10000, 0x10000)),
         "either way"),
        ("a lazy row packing to a low word of OP_SPENT, no filter to drop",
         dict(flags=BIG | COMP | LAZY, packs=(0x1FFFF,), nofilt=(0,)),
         "--part-nofilter leaves no other encoding"),
    )
    for what, kw, says in cases:
        code, err, _ = lay(**kw)
        check(code not in (0, None) and says in err,
              "os88pkg refuses %s (SPEC.md 20.12.15)" % what,
              "the refusal is the only thing between that row and a part "
              "the package's op_fetch misreads at launch",
              got=(code, err.strip()), want="exit 1, %r" % says)

    # ...and the NEGATIVE CONTROLS, so a refusal that fires on everything is
    # not a pass: the sentinel retry takes the other filter's length, and a
    # sentinel low word on an EAGER row is no sentinel at all
    code, err, out = lay(flags=BIG | COMP | LAZY, packs=(0x10000, 0x10001))
    eq((code, out[P.PARTS_HDR + 6], out[P.PARTS_HDR] >> 1 & 7), (0, 1, 1),
       "a lazy OP_BIG row off the sentinel takes the unfiltered stream "
       "(SPEC.md 20.12.15)", err.strip())
    code, err, _ = lay(flags=BIG | COMP, packs=(0x10000,))
    eq(code, 0, "an EAGER OP_BIG row may pack to a low word of 0", err.strip())


def part_alias():
    """--part-alias (SPEC.md 20.12.17): a LAZY row whose payload equals an earlier lazy row's takes that row's
    paragraphs - its off, len and zkb words the earlier row's, no bytes of its own; a CARVED row never shares;
    and without the flag every row has bytes of its own.  Red: the same table laid with alias=False."""
    import contextlib
    import io
    P = os88pkg
    LAZY, COMP = P.OPF_LAZY, P.OPF_COMP
    bodies = {"a": b"\x01" * 40, "b": b"\x02" * 40}

    def lay(rows, names, alias):
        out = bytearray(P.PARTS_HDR + P.PART_ROW * len(rows))
        for i, f in enumerate(rows):
            struct.pack_into("<BBHHH", out, P.PARTS_HDR + P.PART_ROW * i, P.PK_ASSET, f, 0, 0, 0)
        saved = P.read_file
        P.read_file = lambda path: bodies[path]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                P.lay_out_parts(out, 0, len(rows), names, "lzb", (), False, alias=alias)
        finally:
            P.read_file = saved
        rws = [struct.unpack_from("<BBHHH", out, P.PARTS_HDR + P.PART_ROW * i) for i in range(len(rows))]
        return out, rws
    rows = (0, LAZY | COMP, LAZY | COMP, LAZY, LAZY | COMP)
    names = ["a", "a", "a", "a", "b"]
    out, r = lay(rows, names, True)
    _o, r0 = lay(rows, names, False)
    eq((r[2][2:], r[2][1]), (r[1][2:], r[1][1]),
       "--part-alias: a lazy row of an earlier lazy row's bytes and flags is that row's off, len and zkb "
       "(SPEC.md 20.12.17)")
    check(r[1][2] != r[0][2] and r[3][2] not in (r[1][2], r[0][2]) and r[4][2] != r[1][2],
          "--part-alias shares only a LAZY row with a lazy row of the same flags and bytes",
          "a carved row is one contiguous read, a plain row's bytes are not a packed row's, and another "
          "payload is another part", got=[x[2] for x in r])
    check(len({x[2] for x in r0}) == len(rows) and len(_o) > len(out),
          "without --part-alias every row has bytes of its own (the red arm: the alias's paragraphs are back)",
          "a package that did not ask must lay out as it always did", got=[x[2] for x in r0])


def main():
    op_big_refusals()
    part_alias()
    build = os.path.join(ROOT, "build")
    arts, apps, drvs, mods, drvs_cz = {}, 0, 0, 0, 0
    for f in sorted(os.listdir(build)):
        p = os.path.join(build, f)
        if not os.path.isfile(p) or not f.endswith((".o88", ".drv")):
            continue
        blob = read(p)
        arts[f.upper()] = blob
        if f.endswith(".drv") and blob[:2] == b"CZ":
            # A COMPRESSED DRIVER IS A 'CZ' FILE (SPEC.md 20.13.3.1): the header
            # is inside the stream with everything else, so what the loader
            # will check is the IMAGE the read delivers, and that is what the
            # header tests below have to be made on. The file itself is what
            # the freshness check further down compares against a floppy
            drvs_cz += 1
            blob = os88drv.image_unwrap(blob)
        elif f.endswith(".drv") and os88drv.mod_two_part(blob) is not None:
            # ...AND kern_big's CTRL.DRV IS A MODULE IN TWO PARTS (SPEC.md
            # 2.8.7): a plain core, then the rest of the image as one raw LZ4
            # stream the core expands. The file is SHORTER than the image its
            # header names, so the header tests are made on the image too
            blob = os88drv.mod_two_part(blob)
        ver = header(blob, f)
        if ver == V_APP:
            apps += 1
            eq(f.endswith(".o88"), True, "%s: a v3 package is a .o88" % f)
        elif ver == V_DRV:
            drvs += 1
            eq(f.endswith(".drv"), True, "%s: a v4 driver is a .drv" % f,
               "the mount only types *.O88 into the loader and ld_check_hdr "
               "refuses a v4 - two independent gates, and this is the file half")
        elif ver == V_MOD:
            mods += 1

    # HDDTOOL.DRV IS COMPRESSED WITH THE REST (SPEC.md 20.13.5.1) - and it was
    # the one artefact that must NOT be, for a reason worth keeping: it is read
    # by HDD.DRV with OSAPI_FILE_READ rather than by a loader, and under the v4
    # body format that read handed back what was on the disk, the 32-byte
    # header crossing compression VERBATIM, so all seven of hd_tool_check's
    # tests passed and the driver far-called [es:6] into a stream - a crash on
    # Format or Install, on a machine with a hard disk. Since 20.13.3.1 a
    # compressed driver is a 'CZ' file and that read is the transparent one,
    # so the tool arrives expanded into a claim cut from its image, and the
    # loop above has already checked what it expands to as a driver.
    #
    # What THIS asserts is that the rule did not quietly fall back: when the
    # build is compressing - any OTHER .drv is a 'CZ' file - the tool is one
    # too. `make PKGZ=` packs nothing and asserts nothing here.
    tool = arts.get("HDDTOOL.DRV")
    if tool is not None:
        others = drvs_cz - (1 if tool[:2] == b"CZ" else 0)
        if others:
            eq(tool[:2], b"CZ", "HDDTOOL.DRV is compressed with the rest",
               "its Makefile rule takes $(OS88DRV) like every other driver, "
               "and a plain tool beside %d compressed drivers is that rule "
               "falling back (SPEC.md 20.13.5.1)" % others)

    # Everything else in build/ that an image can carry, so the freshness
    # check below covers the kernel, the fonts, the logo and README.TXT too.
    for f in sorted(os.listdir(build)):
        p = os.path.join(build, f)
        if os.path.isfile(p) and not f.endswith((".o88", ".drv")):
            arts.setdefault(f.upper(), read(p))
    # ...except the faces, which ship PACKED out of build/faces/ under the
    # same basename (SPEC.md 6.4.1, 20.13.5) - the plain build/*.f88 is what
    # os88face wrote and what the host reads; the disk gets the container.
    faces = os.path.join(build, "faces")
    if os.path.isdir(faces):
        for f in sorted(os.listdir(faces)):
            p = os.path.join(faces, f)
            if os.path.isfile(p) and f.endswith(".f88"):
                arts[f.upper()] = read(p)
    # ...and the OVERLAYS, same shape and the same reason (SPEC.md 20.13.5,
    # 73.14.1): build/ovlz/<NAME>.OVL is what CC_OVLZ_RULE wrapped and what a
    # disk carries, so it OVERRIDES the top-level cut of the same basename,
    # which is what tools/os88ovl.py wrote and what the size checks read.
    # SCRIBE.OVL never needed this because it rides no floppy; SHEET's
    # CHART.OVL and MACRO.OVL are the first packed overlays on a shipped
    # image, and without this the row reported every disk carrying them stale
    # - naming the one failure mode it exists to catch, about a current build.
    ovlz = os.path.join(build, "ovlz")
    if os.path.isdir(ovlz):
        for f in sorted(os.listdir(ovlz)):
            q = os.path.join(ovlz, f)
            if os.path.isfile(q):
                arts[f.upper()] = read(q)
    # ...and the DATA files, same shape and a sharper reason (SPEC.md 20.13.5):
    # build/zdata-<fmt>/ is what os88lz wrapped and what the disk carries, and
    # it OVERRIDES a top-level file of the same basename. That is not a tidy
    # preference, it is a false failure fixed: `make browsertest` writes an
    # UNCOMPRESSED build/DEMO.HTM as its own fixture, and with only the
    # top-level scan the next plain `make` compared the shipped compressed
    # DEMO.HTM against it and reported every apps image stale - naming the one
    # failure mode this row exists to catch, about a build that was current.
    # It also widens the row: without this the four data files were compared
    # against nothing at all unless something else had left a copy in build/.
    for zd in sorted(glob.glob(os.path.join(build, "zdata*"))):
        if not os.path.isdir(zd):
            continue
        for f in sorted(os.listdir(zd)):
            p = os.path.join(zd, f)
            if os.path.isfile(p):
                arts[f.upper()] = read(p)

    # ...and DOS.O88 is TWO artifacts with one name (SPEC.md 96.40).  The APPS
    # disks carry build/dos.o88, the plain compressed package; the SYSTEM
    # disks carry build/kdos/DOS.O88, the same package with kern_dos as a
    # PART, which is what makes the Memory page's third arm live rather than
    # greyed.  A parted image cannot be compressed, so the two differ in every
    # byte from offset 3 - which is exactly what this row said, about a build
    # that was current, until it was taught that the SYSTEM disk's copy has a
    # source of its own.
    # WHICH ONE THE SYSTEM DISK CARRIES IS THE MAKEFILE'S ANSWER and not this
    # row's guess: $(SYSROOTARG) names it, and it has been both.  Reading the
    # variable keeps the row right on either setting, where a hard-coded
    # preference would report a current build stale the day it is flipped -
    # which is the one failure mode this row exists to catch.
    parted = os.path.join(build, "kdos", "DOS.O88")
    sysarts = dict(arts)
    mk = os.path.join(ROOT, "Makefile")
    if os.path.exists(parted) and os.path.exists(mk):
        for ln in open(mk):
            if ln.startswith("SYSROOT :=") and "kdos/DOS.O88" in ln:
                sysarts["DOS.O88"] = read(parted)
                break
    # ...and the 360KB system disks carry a THIRD build of it, the same parts
    # packed LZB (SPEC.md 96.44.18), named by $(SYSROOT360) the same way.
    sys360 = dict(sysarts)
    lzb360 = os.path.join(build, "kdos360", "DOS.O88")
    if os.path.exists(lzb360) and os.path.exists(mk):
        for ln in open(mk):
            if ln.startswith("SYSROOT360 :=") and "kdos360/DOS.O88" in ln:
                sys360["DOS.O88"] = read(lzb360)
                break

    # ...and SAVER.DRV is two builds as well: the 360KB system disks carry
    # the five-mode one, build/sv360/saver.drv (SPEC.md 79.5.15), named by
    # $(SAVER360) the same way.
    sv360 = os.path.join(build, "sv360", "saver.drv")
    if os.path.exists(sv360) and os.path.exists(mk):
        for ln in open(mk):
            if ln.startswith("SAVER360 :=") and "sv360/saver.drv" in ln:
                sys360["SAVER.DRV"] = read(sv360)
                break

    # ...and every file on every image must BE one of them.
    compared = 0
    for img in SYSTEM_IMAGES + DATA_IMAGES:
        p = os.path.join(build, img)
        if not os.path.exists(p):
            continue
        v = Vol(read(p), img)
        for path, name11, attr, clus, size in v.walk():
            if attr & 0x10:                        # a directory
                continue
            stem, ext = name11[:8].strip().decode(), name11[8:].strip().decode()
            fname = ("%s.%s" % (stem, ext)) if ext else stem
            table = sysarts if img in SYSTEM_IMAGES else arts
            if img in SYSTEM_IMAGES and "360" in img:
                table = sys360
            if fname.upper() not in table:
                continue                            # generated on the volume
            want = table[fname.upper()]
            chain, _ = v.chain(clus) if clus else ([], 0)
            got = b"".join(v.blob[v.cluster_lba(c) * v.byts:
                                  v.cluster_lba(c) * v.byts + v.spc * v.byts]
                           for c in chain)[:size]
            eq(got, want, "%s: %s is the artifact this tree built" % (img, fname),
               "a stale image is indistinguishable from a change that did "
               "nothing - it boots, it looks right, and it is the previous build")
            compared += 1

    print("t_pkg: %d packages, %d drivers, %d modules (%d of the .drv files are "
          "'CZ' containers), %d files compared against build/"
          % (apps, drvs, mods, drvs_cz, compared))
    done("t_pkg")


if __name__ == "__main__":
    main()
