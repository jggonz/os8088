#!/usr/bin/env python3
"""THE WIRE, end to end over a real card (SPEC.md 92.12).

    make && make thewiretest && python3 tests/thewire.py

**THIS ONE IS QEMU'S, AND THAT IS NOT A LAPSE.** CLAUDE.md's rule is MartyPC
first with a short list of exceptions, and this is on it for tests/ethernet.py's
reason exactly: MartyPC has no network card of any kind, so `ETHER.DRV` cannot
be hosted on it at all. QEMU's `ne2k_isa` on `-netdev user` is the only harness
there is - a gateway at 10.0.2.2, DHCP handing out 10.0.2.15.

What QEMU costs is what it always costs: the machine is not an 8088 and no
timing here means anything. Every assertion below is about BEHAVIOUR and none
is about speed, so there is no number in this file for PERFORMANCE.md to want
off the 5150.

THE HOST SERVES A FIXTURE CATALOG, packed by `tools/os88wire.py` out of
`build/hello.o88`, `build/mines.o88`, a tier-3 `WF_DISK` entry with one
sidecar and a `WF_ARC` one whose `.WPK` this file packs with `--archive` out
of a fixture tree it writes, on **port 8092** - tests/ethernet.py's is 8090, and the two gates may
be run side by side; a bound port is a gate reading the other one's answers.
`make thewiretest`'s `SYSTEM/APPDATA/WIRE.CFG` names `10.0.2.2:8092/wire/`, so
the machine asks the host for it and every byte under test is a byte this file
chose.

TWENTY ASSERTIONS.

1. THE CATALOG ARRIVES AND IS UNDERSTOOD. `wr_n` is 5, `wr_state` is WS_DONE
   and `wr_nodrv` is 0 - which is the whole stack under it (ARP, a handshake,
   a GET, a windowed drain, a close) plus wr_catck having accepted every field.
2. THE HOST SAW THE REQUEST IT EXPECTED, `GET /wire/catalog.bin HTTP/1.0` with
   a Host: header, so the path composition and WIRE.CFG both worked, and
   `Connection: keep-alive` (92.4). The host plays os8088.com's edge: an
   answer to a request asking to close is followed by a FIN and, 0.5 s
   later, a reset, which under slirp drops what the guest had not read.
3. THE LIST IS THE CATALOG. The scroll block's `total` - which is the machine's
   own `wr_count`, written by the painter - is 5.
4. THE FILTER FILTERS. Clicking `8088/8086` leaves `wr_filter` = 1 and that
   same count at 3, because the fixture's third and fifth entries are tier 3.
5. THE PREDICATE GREYS THE RIGHT BUTTON. Selecting the tier-3 `WF_DISK` entry
   leaves `wr_grey` bit 0 set and bit 1 clear: Load Program refuses (its files
   must be on a disk) and Add to Disk does not.
6. THE PICTURE IS DRAWN, AND THE RIGHT WAY UP. HELLO carries a `.PIC` with a
   pattern this file chose; selecting it fetches the picture and the 128 x 64
   block on the glass is compared PIXEL FOR PIXEL against the file's bits.
   That is the one assertion nothing else can make: SPEC.md 92.3 stores the
   band INVERTED so that one `gfx_blit1` is correct on all three adapters, and
   an inversion that went the wrong way draws a perfectly plausible picture in
   negative.
7. ADD TO DISK WRITES BOTH FILES, BYTE-IDENTICAL. The Save chooser's default
   button is clicked, the chain runs, and after `quit` the B: image is read on
   the HOST by an independent FAT12 reader (`tools/os88disk.py --verify`, then
   the directory walked here) and both files are compared with what the server
   sent.

8. LOAD PROGRAM RUNS ONE OUT OF MEMORY. HELLO is selected and the button
   clicked; `OSAPI_PKG_START` (SPEC.md 21.5) copies the fetched image into a
   region of the kernel's own and a window titled HELLO appears. Nothing was
   written to a disk and nothing was read from one - the bytes came off the
   host's socket, through a claim, into a running instance.

9. AN ARCHIVE, ADDED TO DISK (SPEC.md 92.13, 92.14). The fourth record is a
   `.WPK` this file packs with `tools/os88wire.py --archive` out of a tree
   with a `home`, three folders, entries at depths 0, 1 and 2, a STORED
   entry, an LZSS entry of ~40KB, an EMPTY file, `build/hello.o88` and
   `build/mseg.o88` last with WAH_PROGRAM. Add to Disk, walked to B: exactly
   as assertion 7 walks
   it, and after `quit` every file under `TREE/` on the B: image is compared
   byte for byte with the source it was packed from - folders included, by
   the FAT12 reader in this file. That is the LZSS decoder, the folder
   banking, the grouping rule and the empty-file case in one assertion, and
   nothing on the host can make it: the decoder that matters is the 8086's.

10. AN ARCHIVE, RUN FROM RAM (SPEC.md 92.14). Load Program on the same
   record - or, with `--xms` (the `thewirexms` row), on BIGTREE, assertion
   13's version 2 record, whose 150,000-byte `DATA/HUGE.BIN` is past the
   65,024 a RAM disk file once stopped at (62.9.10). That machine boots
   `thewirexms.img`, whose SYSTEM.CFG puts the RAM disk in XMS, the one place
   a version 2 tree may go (92.13.1); the big entry lands on the store as a
   write and appends, and a refused append ends the chain in `WS_FAIL`.
   `RDPV_MOUNT` puts a store up, the instance stands on its root, the
   tree lands there and the last entry - the file this chain has just written
   - is handed to `OSAPI_PKG_START` BY NAME (92.14.2). Asserted: a THIRD live
   volume appears in `dsk_vtab` and it is `DVK_FILE` - RAMDISK.DRV serves
   FILES and not sectors (SPEC.md 62.9), and nothing else on this machine
   registers a volume - the status cell says `Loaded`, and a window titled
   `MSEG n/n OK` opens, which is the PARTED program's own verdict on its
   parts having read every one of them back out of its file on the store.

12. THE FORM THE LAUNCH TOOK (SPEC.md 92.14.2), read off the Wire's own bss
   at the same moment. `[wr_rlen]` is 0 and `[wr_fseg]` is 0: the first says
   the by-name arm was taken rather than the image one - which refuses a
   parted package outright (21.5.1) - and the second says the decode claim
   went back BEFORE `ld_alloc` asked for a region rather than after it, which
   is what stops the package being in the heap twice at the one moment it
   must not be. Assertion 10's title cannot see the ordering and this can.

11. THE CLIP ASSERTION (SPEC.md 92.6.1). The Wire's two buttons are drawn at
   absolute coordinates from the WAKE handler, and Load Program has just put
   a window on top of them: the Wire's content is x 61..444 and its button
   column x 217..440 at y ~194..232, while HELLO's window is 240 x 90 at
   (200, 150) - so the buttons land INSIDE HELLO's content and the overlap is
   not incidental. What the fix does is arm `OSAPI_WM_CLIP_SET` and test each
   button's rect against it, so the launched window keeps its own pixels.
   The assertion is a REPAINT COMPARISON rather than a picture of what the
   defect looks like: HELLO's content is captured as it stands after the
   launch, then HELLO is dragged 8px and back - which is a clean full repaint
   from its own W_PAINT - and captured again. The two must agree pixel for
   pixel. Without the fix the first capture carries two button-shaped blocks
   of grey frame and lettering over HELLO's white ground and the second does
   not, so the count of dark pixels in the button column alone separates
   them; with it the region is white in both. The old kernel cannot be built
   here to show the other arm, so this is stated rather than demonstrated.

13. A VERSION 2 ARCHIVE, ADDED TO DISK (SPEC.md 92.13.1). The fifth record
   is a `.WPK` whose `DATA/HUGE.BIN` is 150,000 bytes - past `WIRE_FILEMAX`,
   so the writer stores it and makes the archive version 2, and the record
   carries `WF_DISK`. On this 360KB machine, with no XMS, Load Program is
   greyed and clicking it says `Needs an XMS RAM disk - use Add to Disk`
   (`--xms` ran it from RAM at assertion 10 instead); Add to Disk is not
   greyed, and the chain writes the big file as a piece through the claim and two pieces
   appended onto it, then goes on to `ZZ/AFTER.TXT` and `MSEG.O88`; and after
   `quit` all four files under `BIG/` are compared byte for byte on the host.
   B: has 2KB clusters, a hard disk's and not a floppy's (Makefile,
   `thewiredata.img`), so the pieces are 63,488 bytes - the claim rounded
   down to a cluster - and not the claim's 64,512: an append is refused
   unless the file's size is a cluster multiple, and a 64,512-byte first
   piece was the 63KB stub and `Could not write` of issue #381.

14-16. A PACKAGE FOR ANOTHER os8088 (SPEC.md 92.2, 20.2.0). NEWHELLO's
   catalog byte claims the next package format: both buttons grey, the click
   says `Needs a newer os8088`, and nothing is fetched. OLDHELLO's bytes are
   the previous format under a catalog byte of 0, so the Wire offers it: Load
   Program reaches the loader, which answers LD_EVER, and the Wire says `Made
   for another os8088 version`; Add to Disk reads the header it downloaded
   and refuses before writing, so OLDHELLO.O88 is on no disk afterwards.

17-18. THE CATALOG AND THE TRANSFER CLAIM MOVE (NO-PINNING, SPEC.md 66).
   A compaction is POSTED from outside - `[mem_cpq]` and `[mem_cpq_lvl]`,
   written through QEMU's GDB stub (`os88qemu.poke`; the monitor has no
   memory write) - once with the catalog on the glass and every half second
   while the archive chain of assertion 9 holds its claim. Each claim is
   read back DECLARED, the catalog MOVED with its bytes and the list counted
   again out of it, the transfer claim moved at least once - and everything
   after runs against the moved claims, so a relocation proc that left a word
   behind fails there too. The red run is `wr_reloc` made a bare `ret`.

19. LOAD PROGRAM RUNS A PACKED PACKAGE (SPEC.md 21.5.1.2). MINES is the
   shipped build/mines.o88, LZ4-packed as every release .O88 is (PKGZ=lz4),
   where HELLO is too small to gain and ships plain - so assertion 8 alone
   loaded the one kind of file a release never serves. Load Program on it
   must open a window titled `Minesweeper`: OSAPI_PKG_START's image arm
   copied the image's (unpacked) length out of a buffer holding the shorter
   packed file, and kern_big halted on `STACK OVERFLOW TASK` while kern_mega
   faulted. tests/pkgrun.py holds the byte-level half (the region IS the
   unpacked image) on MartyPC; this is the user's path to it. LAST, because
   a kernel that gets it wrong takes the machine with it.

20. THE OTHER CATALOGS (SPEC.md 92.16). Until here the host answers
   `/wire/wire.idx` with a 404, so every assertion above is also the proof
   that a failed index leaves catalog.bin alone (92.16.4 step 2) - and
   assertion 1 checks the machine asked for it. Then the host starts serving
   an index of two catalogs, XTRA (caps `big` and `huge`, so level 11) and
   FUTURE (whose entry says the level one past this Wire's), and a Refresh
   lists both HEADINGS above
   catalog.bin's records without fetching either `.CAT`. Selecting FUTURE says
   `Needs a newer Wire - update the system disk` and fetches nothing;
   selecting XTRA fetches `/wire/XTRA.CAT` and no other file, and its three
   records appear under its heading - XHELLO, a plain package, HUGE, a
   version 2 archive of 1.1MB, past the WIRE_ARCMAX no catalog.bin may
   carry, and VCLIP, a 72MB media archive past WIRE_BIGMAX that only
   WXC_HUGE lets wr_catck take (92.16.9). VCLIP's row shows its size as a
   17-bit K figure (`20-video`), and Load Program on it is greyed and says
   `Needs its files on a disk - use Add to Disk` with or without --xms:
   no stream past 16MB is run from RAM. It is never fetched. Load Program on XHELLO opens HELLO's window, so a record out of an
   extra catalog is fetched from /wire/pkg/ like any other; Add to Disk on
   HUGE writes its tree to B:, compared byte for byte on the host after
   `quit` - the reader bounding that archive by WIRE_BIGMAX because XTRA's
   entry says so, where catalog.bin's are bounded by WIRE_ARCMAX. (Not run
   from RAM: the store assertion 10 mounted is reused and never resized,
   92.14 step 2, so it has no room for a second tree that size.) Then the index
   goes back to a 404 and a Refresh drops the headings and every extra
   catalog with them, which is where assertion 19 finds the list it knows.

**THE LAUNCH IS THE DESKTOP ZONE** (SPEC.md 26.7). `ETHER.DRV` registers it,
so the ethertest-shaped disk that already asks for the driver has the icon on
it, and this file double-clicks the icon rather than a row in a Disk window.
Three things follow from that and all three are handled below: the zone
launches out of the BOOT volume's `SYSTEM/`, so the instance's current
directory is **A:** and `WIRE.CFG` is read off A:; and the Save chooser
therefore opens on A: and has to be walked to B: with its Drive button before
the write.
"""
import argparse
import json
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import dispcp                                              # noqa: E402
import os88sym                                             # noqa: E402
import os88qemu                                            # noqa: E402
import os88geom                                            # noqa: E402
import os88wire                                            # noqa: E402
import os88build                                       # noqa: E402
import os88parts                                       # noqa: E402
import os88fixture                                    # noqa: E402
import shutil                                          # noqa: E402

S = os88sym.linear
# THIS PROCESS'S socket (tests/os88qemu.py RUNDIR) - main() points it at the
# machine os88qemu.make_test launches, and every helper reads it at call time
SOCK = os88qemu.SOCK
PORT = 8092
SYSIMG = "build/thewire360.img"
XMS = False                             # --xms: thewirexms.img, RAM disk in XMS
# ...and the scratch B: is THIS RUN'S COPY of the built blank disk, booted in
# place and read back on the host after (docs/plans/SOAK-PARALLEL.md 17)
DATIMG = os.path.join(os88qemu.RUNDIR, "thewiredata.img")

WS_DONE, WS_FAIL = 7, 8                 # thewire.asm's WS_*, and WS_PAUSE
                                        # (SPEC.md 92.14) went in at 6 between
                                        # WS_BODY and these two, so both moved
                                        # up. Named here rather than read out
                                        # of the source, so the reason travels
TITLE_H = 18
CH_SAVE, CH_DRIVE = 0, 2                # the chooser's button column, top
                                        # down: Save, Cancel, Drive (SPEC.md
                                        # 38.3) - os88ui's CH_OPEN/CH_DRIVE
VOL_B = ord("B") - ord("A")             # a VOLUME INDEX, which is what
                                        # [disk_drive] holds since SPEC.md 52
DVK_FILE = 2                            # kernel/disk.inc: a REDIRECTED volume,
                                        # which is what a mounted RAM disk is -
                                        # os88geom mirrors DVK_BIOS and DVK_DRV
                                        # and not this one

FIXTURE = {
    "date": "20260904",
    "entries": [
        {"stem": "HELLO", "title": "Hello", "kind": 0, "tier": 0,
         "flags": {"new": True}, "files": ["hello.o88"],
         "description": "The smallest os8088 package."},
        {"stem": "MINES", "title": "Minesweeper", "kind": "game", "tier": 0,
         "files": ["mines.o88"],
         "description": "The 1990 game, in assembly."},
        # ELEVEN SIDECARS, which is more than the eight WIRE_SCMAX was until
        # v1.0.20261002.1 (SPEC.md 92.2) - so the Add chain is walked past the
        # old bound on the machine and not only in the host's packer. The ten
        # extra names are TWELVE characters, a full 8.3 with no NUL in its
        # slot (SPEC.md 92.2), so assertion 7's byte-for-byte compare is the
        # machine's proof that the Add chain takes one.
        {"stem": "BIGONE", "title": "Needs a disk", "kind": 0, "tier": 3,
         "files": ["hello.o88", "mines.o88"] + ["wiresc%02d.dat" % j
                                               for j in range(1, 11)],
         "description": "Twelve files, so Load Program refuses it."},
        # THE ARCHIVE (SPEC.md 92.13). Tier 0 so the 8088/8086 filter keeps
        # it: assertion 4 counts what that filter shows, and a tier-3 archive
        # would leave the two assertions reading each other's fixture.
        # needs_wire 7: the tree carries build/mseg.o88, whose parts library
        # calls OSAPI_MEM_P (a door cell) and OSAPI_FS_OP (a door cell, SPEC.md 12.8.10)
        # - the cell fence (SPEC.md 92.2), declared as the site's own entries
        # declare it, and within what this tree's Wire (WIRE_LEVEL 9) installs
        {"stem": "TREEONE", "title": "A whole tree", "kind": 0, "tier": 0,
         "needs_wire": 7,
         "archive": {"file": "TREEONE.WPK"},
         "description": "Folders, in one stream."},
        # A VERSION 2 ARCHIVE (SPEC.md 92.13.1): one file past the claim, so
        # it comes through in PIECES and every one after the first is an
        # OSAPI_FILE_APPEND. Tier 3 so the 8088/8086 filter still shows three
        # rows - assertion 4 counts them.
        {"stem": "BIGTREE", "title": "A big file", "kind": 0, "tier": 3,
         "archive": {"file": "BIGTREE.WPK"},
         "description": "One file past the claim."},
        # TWO PACKAGES FOR ANOTHER os8088 (SPEC.md 92.2, 20.2.0). NEWHELLO's
        # catalog byte claims the NEXT format, so the Wire greys it before
        # fetching anything; OLDHELLO's bytes ARE the previous format and its
        # catalog byte is 0 - a catalog from before the byte existed - so the
        # Wire offers it and the second line has to catch it: the loader's
        # LD_EVER on Load Program, and the Wire's own look at the header
        # before Add to Disk writes it. Tier 3 for assertion 4's reason.
        {"stem": "NEWHELLO", "title": "For a newer os8088", "kind": 0,
         "tier": 3, "files": ["hello.o88"],
         "description": "Built for the next format."},
        {"stem": "OLDHELLO", "title": "For an older os8088", "kind": 0,
         "tier": 3, "files": ["oldhello.o88"],
         "description": "Built for the last format."},
    ],
}
NEW_ROW, OLD_ROW = 5, 6                 # their rows in the unfiltered list
NREC = len(FIXTURE["entries"])
ARC_STEM = "TREEONE"
ARC_HOME = "TREE"                       # the folder the whole tree lands under
ARC_ROW = 3                             # ...and its row in the unfiltered list
ARC_PROG = "MSEG.O88"                   # ...and the entry that carries
                                        # WAH_PROGRAM: a package with PARTS,
                                        # which is what SPEC.md 92.14.2 is
                                        # about (see fixture_tree)
BIG_STEM = "BIGTREE"                    # the version 2 archive (92.13.1)
BIG_HOME = "BIG"
BIG_ROW = 4
RUN_ROW, RUN_STEM = ARC_ROW, ARC_STEM    # what assertion 10 runs from RAM
BIG_SIZE = 150000                       # three pieces through a 63KB claim:
                                        # a write and two appends
SIDECAR = "MINES.O88"                   # what BIGONE's second file is called
                                        # in /wire/pkg/ and on the disk
XSIDE = {"WIRESC%02d.DAT" % j: (b"sidecar %02d " % j) * (20 + 7 * j)
         for j in range(1, 11)}         # BIGONE's other ten, distinct bytes
# THE OTHER CATALOGS (SPEC.md 92.16, assertion 20): served only from that
# assertion on. XTRA is a `big` catalog - an archive in it may pass
# WIRE_ARCMAX - and FUTURE's entry is poked to the level after this Wire's
XCATS = [
    {"key": "xtra", "title": "Extra programs", "caps": ["big", "huge"],
     "new": True,
     "description": "A catalog the old Wires never see."},
    {"key": "future", "title": "From the future", "caps": [],
     "description": "Needs a Wire newer than this one."},
]
XENTRIES = [
    {"stem": "XHELLO", "title": "Hello, again", "kind": 0, "tier": 0,
     "catalog": "xtra", "files": ["hello.o88"],
     "description": "A package out of XTRA.CAT."},
    {"stem": "HUGE", "title": "A huge tree", "kind": 0, "tier": 0,
     "catalog": "xtra", "archive": {"file": "HUGE.WPK"},
     "description": "Past 1MB, in one stream."},
    {"stem": "VCLIP", "title": "A long video", "kind": "media", "tier": 0,
     "catalog": "xtra", "archive": {"file": "VCLIP.WPK"},
     "description": "Past 64MB, in one stream."},
    {"stem": "FHELLO", "title": "Never listed", "kind": 0, "tier": 0,
     "catalog": "future", "files": ["hello.o88"],
     "description": "Its catalog is refused."},
]
HUGE_HOME = "HUGE"
VCLIP_SIZE = 72 << 20                   # VCLIP's clip: past WIRE_BIGMAX, and
                                        # past the 65,535K a 16-bit K figure
                                        # could show (wr_kfig, 92.16.9)
HUGE_SIZE = 1050000                     # one stored entry: with MSEG.O88 the
                                        # archive is past WIRE_ARCMAX
                                        # (0x100000), and the tree still fits
                                        # what B: has left after 7, 9 and 13
PICX, PICY = 208, 21                    # WR_PICX and the picture's y in the
                                        # detail pane, both content-relative


def fixture_pic():
    """A 128 x 64 band with a pattern that cannot look right upside down.

    SPEC.md 92.3's polarity: 1 = INK. Diagonal stripes plus a solid block in
    one corner - a symmetric pattern (a checkerboard, a border) is exactly
    what an inverted blit still passes.
    """
    out = bytearray(os88wire.WIRE_PICSZ)
    for y in range(os88wire.WIRE_PICH):
        for x in range(os88wire.WIRE_PICW):
            ink = ((x + y) % 16) < 5 or (x < 24 and y < 12)
            if ink:
                out[y * os88wire.WIRE_PICB + (x >> 3)] |= 0x80 >> (x & 7)
    return bytes(out)


def fixture_pic2():
    """MINES's, which shares no row with HELLO's: whose is it, by bytes."""
    return bytes(b ^ 0x5A for b in fixture_pic())


def fixture_tree(root):
    """The tree the .WPK is packed from, and what every file in it must hold.

    Four things are being covered and each is a different failure:
      DOCS/README.TXT   depth 1, and STORED - the method that is not a decoder
      A/0/BIG.BIN       depth 2 and ~40KB of a pattern LZSS eats, so the
                        decoder runs across forty of the worker's 1,024-byte
                        drains and pauses inside pairs
      A/1/X.COM         depth 2 again but a DIFFERENT folder, which is the
                        folder-banking path (SPEC.md 92.14)
      A/1/EMPTY.DAT     zero bytes, which completes on its entry HEADER with
                        no body at all - the one entry that never reaches the
                        decoder
      A/1/CONSOLE7.COM  a TWELVE-character name, which fills its slot with no
                        NUL (SPEC.md 92.13's late clarification)
      A/0/RANDOM[12].BIN  34,000 bytes each of INCOMPRESSIBLE noise, which
                        the writer stores - and which put the whole stream
                        over 65,536 bytes, so the dword Content-Length and
                        the 32-bit byte count are read with a non-zero high
                        word
    plus build/hello.o88 at depth 0 as a plain file, and build/mseg.o88 at
    depth 0 LAST and WAH_PROGRAM.

    **THE PROGRAM ENTRY IS THE PARTED PACKAGE ON PURPOSE** (SPEC.md 92.14.2).
    An archive's launch used to be handed the decode claim as an IMAGE, and
    the image arm refuses a package with parts for want of a file to read them
    out of (21.5.1) - so this fixture is what an `LD_EBAD` at the very last
    step of a chain that worked looks like. MSEG rewrites its own window title
    to `MSEG n/n OK` once it has checked every part three ways, so assertion
    10 reads the difference between `a window appeared` and `the parts came
    off the RAM disk` out of the window record. HELLO.O88 stays in the tree as
    an ordinary depth-0 file: the read-back at the bottom still wants one.
    """
    want = {}

    def put(rel, data):
        path = os.path.join(root, *rel.split("/"))
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        open(path, "wb").write(data)
        want[rel] = data

    put("DOCS/README.TXT", b"The Wire moves a tree in one stream.\r\n" * 40)
    # A RUN AND A LITERAL RUN, deliberately: a pattern with long repeats
    # exercises the pair whose distance is SHORTER than its length (92.13's
    # run), and the counter bytes between them stop the whole thing being one
    # match a broken decoder could also get right.
    big = bytearray()
    n = 0
    while len(big) < 40000:
        big += b"os8088 " * 11 + bytes([n & 0xFF, (n >> 8) & 0xFF])
        n += 1
    put("A/0/BIG.BIN", bytes(big[:40000]))
    put("A/1/X.COM", bytes(range(256)) * 3)
    # A TWELVE-CHARACTER NAME, which SPEC.md 92.13 stores with NO NUL after
    # it - `CONSOLE7.COM` is one of the five in RunCPM's master disk. The
    # slot after it is another NAME, so a reader that copied to a terminator
    # would write the file under `CONSOLE7.COM` plus whatever followed, and
    # at depth 2 the entry after this one is what follows.
    put("A/1/CONSOLE7.COM", b"MSX-DOS CONSOLE\r\n" * 7)
    # **TWO INCOMPRESSIBLE ENTRIES, TO PUT THE STREAM OVER 64KB.** LZSS makes
    # these bigger, so the writer stores them (tools/os88wire.py), and the
    # .WPK then passes 65,536 bytes on the wire - which is the only way to
    # exercise the DWORD Content-Length and the 32-bit running count with a
    # NON-ZERO HIGH WORD. A word there laps into a small plausible number
    # rather than failing, which is PERFORMANCE.md rule 3's failure mode and
    # invisible in any shorter fixture. They are 34,000 each rather than one
    # of 68,000 because an entry past WIRE_FILEMAX makes the archive
    # VERSION 2 (SPEC.md 92.13.1) - BIGTREE's subject - and this one has to
    # stay version 1, the version every Wire in the field reads.
    # The generator is an LCG so the fixture is byte-for-byte reproducible.
    for which in (1, 2):
        buf, x = bytearray(), 0x1234 + which
        while len(buf) < 34000:
            x = (x * 1103515245 + 12345) & 0xFFFFFFFF
            buf.append((x >> 16) & 0xFF)
        put("A/0/RANDOM%d.BIN" % which, bytes(buf))
    put("A/1/EMPTY.DAT", b"")
    hello = open(os88build.at("build/hello.o88"), "rb").read()
    put("HELLO.O88", hello)
    put(ARC_PROG, open(os88build.at("build/mseg.o88"), "rb").read())
    return want


def fixture_big(root):
    """The version 2 archive's tree (SPEC.md 92.13.1), and what it must hold.

      README.TXT     depth 0, LZSS - an ordinary entry BEFORE the big one
      DATA/HUGE.BIN  150,000 bytes of noise: past WIRE_FILEMAX, so the writer
                     stores it and makes the archive version 2, and the
                     machine writes it as a piece of 63,488 bytes (the
                     claim rounded down to B:'s 2KB cluster), a second
                     appended, and the last 23,024 appended
      ZZ/AFTER.TXT   an ordinary entry AFTER it, in a folder of its own - the
                     proof that the stream picks up at the next entry header
                     once the pieces are done, and that the folder walk still
                     works after a write that never moved
      MSEG.O88       the program, last (WAH_PROGRAM): step 10 runs it from
                     the RAM disk this tree lands on
    """
    want = {}

    def put(rel, data):
        path = os.path.join(root, *rel.split("/"))
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        open(path, "wb").write(data)
        want[rel] = data

    put("README.TXT", b"A file larger than the claim, in pieces.\r\n" * 30)
    buf, x = bytearray(), 0x9213
    while len(buf) < BIG_SIZE:
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        buf.append((x >> 16) & 0xFF)
    put("DATA/HUGE.BIN", bytes(buf))
    put("ZZ/AFTER.TXT", b"after the pieces\r\n" * 50)
    # ...and a PROGRAM last, so Load Program has something to run from RAM:
    # with --xms step 10 loads THIS archive, whose HUGE.BIN is past the old
    # RD_FILEMAX - the proof that a version 2 tree goes to an XMS RAM disk
    # (SPEC.md 92.13.1, 62.9.10)
    put(ARC_PROG, open(os88build.at("build/mseg.o88"), "rb").read())
    return want


def say(*a):
    print(*a)
    sys.stdout.flush()


# =============================================================================
# THE PACKAGE'S OWN BSS OFFSETS, out of its source
#
# apps/thewire declares them as `name equ os88_image_end + <expr>`, which is
# the convention every package here uses (tests/wirefps.py reads apps/wire's
# the same way) - and this evaluates the expressions rather than hard-coding
# the numbers, because a hard-coded offset is PLAUSIBLE after the bss moves and
# reads whatever landed there.
# =============================================================================
def bss_offsets():
    # THE FORMAT HEADERS COME FIRST, and they have to: the bss block sizes its
    # archive buffers out of warc.inc's WARC_* and wcat.inc's WIRE_*, so a
    # parse that read only thewire.asm evaluated every offset after the first
    # of them to nothing and dropped it - silently, which is what the guard
    # list at the bottom of this function is for.
    files = [os.path.join(ROOT, "apps", "os88api.inc")] + [
        os.path.join(ROOT, "apps", "thewire", n)
        for n in ("wcat.inc", "warc.inc", "thewire.asm")]
    consts, out = {}, {}
    equ = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+([^;]+?)\s*(?:;.*)?$")
    lines = []
    for f in files:
        lines += list(open(f))
    for line in lines:
        m = equ.match(line)
        if not m:
            continue
        name, expr = m.group(1), m.group(2).strip()
        if expr.startswith("os88_image_end"):
            e = expr[len("os88_image_end"):].strip().lstrip("+").strip() or "0"
            try:
                out[name] = int(eval(e, {"__builtins__": {}}, dict(consts)))
            except Exception:
                pass
        else:
            try:
                consts[name] = int(eval(expr, {"__builtins__": {}},
                                        dict(consts)))
            except Exception:
                pass
    for want in ("wr_n", "wr_xn", "wr_cn", "wr_cseg", "wr_state",
                 "wr_nodrv", "wr_filter", "wr_sel",
                 "wr_grey", "wr_ox", "wr_oy", "wr_sb", "wr_catseg",
                 "wr_adone", "wr_an", "wr_aph", "wr_ramjob", "wr_msg",
                 "wr_fseg", "wr_rlen", "wr_catpara"):
        if want not in out:
            sys.exit("thewire: %s is not in apps/thewire/thewire.asm's bss "
                     "block - the block moved and every offset this file "
                     "would read is plausible and wrong" % want)
    return out


# =============================================================================
# THE DESKTOP SERVICE ITEM (SPEC.md 26.7, 26.9)
#
# Its CELL is its byte of `desk_zslot` - the service item is zone DVOL_MAX -
# which the kernel wrote when it placed it after the volumes. Read, not
# re-derived: dispcp.drive_xy then turns the cell into a point.
# =============================================================================
def svc_ordinal(m):
    v = m.read(S("desk_zslot") + dispcp.DVOL_MAX, 1)[0]
    if v == 0xFF:                       # DSL_NONE: not shown (26.9.2)
        raise RuntimeError("the Wire's service item has no cell (%#x)" % v)
    return v


def live_vols(m):
    """Every LIVE volume in dsk_vtab, as (index, kind).

    A mounted RAM disk is one more of these and it is **DVK_FILE**, not
    DVK_DRV: RAMDISK.DRV serves FILES rather than sectors (SPEC.md 62.9), so
    its volume is redirected exactly as NET.DRV's is. Nothing else on this
    machine can be one - A: and B: are the BIOS floppies and the gate disk
    mounts no hard disk - so a third live volume of that kind IS the store.
    Reading the kernel's own table is what makes assertion 10 independent of
    the driver's internals: RDPV_STATE is the thing under test, so asking it
    would be asking the defendant.
    """
    t = m.read(S("dsk_vtab"), dispcp.DVOL_MAX * dispcp.DV_SIZE)
    out = []
    for v in range(dispcp.DVOL_MAX):
        r = t[v * dispcp.DV_SIZE:(v + 1) * dispcp.DV_SIZE]
        if r[dispcp.DV_KIND] == dispcp.DVK_FREE or not (r[dispcp.DV_FLAGS] & 1):
            continue
        out.append((v, r[dispcp.DV_KIND]))
    return out


def win_title(m, slot):
    """The title string of window `slot`, out of its own package's segment."""
    r = m.read(S("wm_wins") + slot * dispcp.WIN_SIZE, dispcp.WIN_SIZE)
    return (m.readseg(u16(r, W_SEG), u16(r, dispcp.W_TITLE), 16)
            .split(b"\0")[0].decode("latin1", "replace"))


def clip_check(m, mo, slot, shot, no, say):
    """SPEC.md 92.6.1: does the launched window keep its own pixels?

    `wr_onwake` draws the list, the pane, the two buttons and the status cell
    from the UI task's WAKE, and after Load Program it does so with the
    launched program's window on top of ours. Drawn at absolute coordinates
    with no region armed, the buttons landed inside that window's content and
    stayed there until it was next repainted - which the field reported as the
    Wire's buttons corrupting the program it had just loaded.

    The overlap is not incidental on this machine: the Wire's content runs to
    x 444 and its button column is x 217..440 at about y 194..232, while
    HELLO's window is 240 x 90 at (200, 150). The buttons land inside HELLO's
    content, so a Wire that draws them unclipped draws them THERE.

    What is compared is HELLO's content as it stands after the launch against
    the same content after a clean full repaint, which is what dragging the
    window 8px and back produces (SPEC.md 11.94 snaps a content origin to a
    multiple of 8, so the two positions are exact and the window comes home).
    Equal is the fix working. THE OTHER ARM CANNOT BE BUILT HERE - the kernel
    before the fix is not a knob - so what it would look like is stated: two
    button-shaped blocks of frame and lettering over HELLO's white ground in
    the first capture and not in the second, which the dark-pixel count in
    the button column alone separates.
    """
    def content(sl):
        x, y, wd, ht = dispcp.win_rect(m, S, sl)
        return x + 1, y + TITLE_H, wd - 2, ht - TITLE_H - 1

    def grab(tag):
        # **PARK THE POINTER FIRST, AT THE SAME PLACE BOTH TIMES.** The arrow
        # is drawn INTO the framebuffer (SPEC.md 7), so a screendump carries
        # it, and the drag below leaves it somewhere else - which read as 47
        # differing pixels in the shape of an arrow and was reported by the
        # first version of this assertion as the defect it exists to catch.
        # (300, 440) is desktop: below the Wire's frame and left of the zone
        # column.
        mo.run("to", "300", "440")
        # every UI paint below: ui_done CAPPED at the old pace (SOAK-SPEED 14)
        os88qemu.ui_done(m, S, cap=0.6)
        png = os.path.join(tempfile.mkdtemp(), tag + ".png")
        subprocess.run(["python3", "tools/shot.py", SOCK, png],
                       check=True, capture_output=True)
        return os88wire.png_read(png)[2]

    cx, cy, cw, ch = content(slot)
    say("the launched window's content is %dx%d at (%d, %d)"
        % (cw, ch, cx, cy))
    px0 = grab("clip-a")
    shot("09-clip-a")

    tx, ty, tw, _ = dispcp.win_rect(m, S, slot)
    bar = (tx + tw // 2, ty + TITLE_H // 2)
    for dx in (8, -8):                  # out and back: two clean W_PAINTs
        mo.run("to", str(bar[0]), str(bar[1]))
        subprocess.run(["python3", "tools/qmp.py", SOCK, "mouse_button 1",
                        "gsleep 0.15"], check=True, capture_output=True)
        mo.run("to", str(bar[0] + dx), str(bar[1]))
        os88qemu.ui_done(m, S, cap=0.4)
        wx0 = dispcp.win_rect(m, S, slot)[0]
        subprocess.run(["python3", "tools/qmp.py", SOCK, "mouse_button 0"],
                       check=True, capture_output=True)
        # the drop is the window MOVING, which is the guest's own answer;
        # then the repaint it owes, in guest time
        os88qemu.acted(m, lambda: dispcp.win_rect(m, S, slot)[0] != wx0,
                       secs=5, what="the window moving", poll=0.1)
        os88qemu.ui_done(m, S, cap=1.5)
        bar = (bar[0] + dx, bar[1])
    os88qemu.ui_done(m, S, cap=1.5)
    nx, ny, nw, nh = content(slot)
    px1 = grab("clip-b")
    shot("09-clip-b")
    if (nx, ny, nw, nh) != (cx, cy, cw, ch):
        say("the window came back to (%d, %d) %dx%d and went from (%d, %d) "
            "%dx%d - comparing them by their own origins"
            % (nx, ny, nw, nh, cx, cy, cw, ch))
        cw, ch = min(cw, nw), min(ch, nh)

    def dark(px, x, y):
        r, g, b = px(x, y)
        return (r * 299 + g * 587 + b * 114) // 1000 < 128

    bad = ink0 = ink1 = 0
    for yy in range(ch):
        for xx in range(cw):
            d0 = dark(px0, cx + xx, cy + yy)
            d1 = dark(px1, nx + xx, ny + yy)
            if d0:
                ink0 += 1
            if d1:
                ink1 += 1
            if d0 != d1:
                bad += 1
    say("the launched window's content: %d dark pixels after the launch, %d "
        "after a clean repaint, %d of %d differ"
        % (ink0, ink1, bad, cw * ch))
    if bad:
        no("%d of %d pixels inside the launched window differ between the "
           "state Load Program left and a clean repaint. That is SPEC.md "
           "92.6.1: wr_onwake drew something into a window that is not ours. "
           "The dark counts are %d and %d - a surplus of a few hundred in the "
           "first is the two buttons, which land at x 217..440 inside this "
           "window's content" % (bad, cw * ch, ink0, ink1))


def zstr(m, sym, n):
    return m.read(S(sym), n).split(b"\0")[0].decode("latin1", "replace")


W_SEG = 18                              # the package's own segment, and
                                        # os88geom stops at W_TITLE


# =============================================================================
# QEMU over QMP - tests/ethernet.py's class, one connection at a time
# =============================================================================
class Qemu:
    def __init__(self, path=None):
        path = path or SOCK
        self.path = path
        self.tmp = tempfile.mkdtemp()
        for _ in range(150):
            try:
                self.hmp("info status")
                return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("no QMP socket at %s" % path)

    def hmp(self, cmd):
        # a plain `sendkey` is CONFIRMED by tools/qmp.py (its `key`): HMP's
        # release follows 100 ms of HOST time later and a starved guest
        # lost the key (docs/plans/SOAK-PARALLEL.md 17.5)
        if re.match(r"^sendkey \S+$", cmd):
            import qmp as _qmpc
            _o, _e, _rc = _qmpc.run(self.path, [cmd])
            if _rc:
                raise RuntimeError("sendkey: " + _e)
            return ""
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(self.path)
        f = s.makefile("rw")

        def send(obj):
            f.write(json.dumps(obj) + "\n")
            f.flush()
            while True:
                line = f.readline()
                if not line:
                    raise RuntimeError("QMP closed")
                msg = json.loads(line)
                if "event" in msg:
                    continue
                return msg
        try:
            json.loads(f.readline())
            send({"execute": "qmp_capabilities"})
            r = send({"execute": "human-monitor-command",
                      "arguments": {"command-line": cmd}})
            return r.get("return", "")
        finally:
            f.close()
            s.close()

    def read(self, linear, n):
        p = os.path.join(self.tmp, "m.bin")
        # THE FILENAME IS QUOTED: HMP parses an unquoted /tmp/... as an
        # EXPRESSION and answers "invalid char 't'", which reads as a bad
        # address rather than a bad argument.
        self.hmp('pmemsave 0x%X %d "%s"' % (linear, n, p))
        return open(p, "rb").read()

    def readseg(self, seg, off, n):
        return self.read(os88qemu.lin(seg, off), n)

    def lin(self, seg, off=0):
        """SEG:OFF's linear address (os88qemu.lin: a selector's base under
        kern_mega) - tests/dispcp.py and os88ui read through it"""
        return os88qemu.lin(seg, off)

    # dispcp.scroll_to drives the Disk window with ARROW KEYS, and it names
    # them the way MartyPC's harness does. QMP's `sendkey` has its own names,
    # so this is the two-entry translation that lets a QEMU row use the same
    # navigation helpers every MartyPC row uses - which is the point of them.
    KEYS = {"ArrowUp": "up", "ArrowDown": "down", "Return": "ret",
            "Escape": "esc"}

    def key(self, name):
        self.hmp("sendkey " + self.KEYS.get(name, name.lower()))

    def quit(self):
        try:
            self.hmp("quit")
        except Exception:
            pass


class Mouse(object):
    """tests/ethernet.py's Mouse - CLOSED LOOP on the kernel's mouse_x and
    mouse_btn, tools/mouse.py only where they cannot be read - on THIS
    row's socket. It was a copy of the dead-reckoned one, which pins against
    the clamp and walks back on paced moves (docs/plans/SOAK-PARALLEL.md
    17.5, 17.9)."""

    def __new__(cls):
        import ethernet as _eth

        class _Wire(_eth.Mouse):
            def _sock(self):
                return SOCK
        return _Wire()


def gsleep(secs):
    """`secs` of the GUEST's clock for a caller holding no Qemu: tools/qmp.py's
    `gsleep`, which counts BIOS ticks (tests/os88qemu.py's reason - a loaded
    box cannot shorten it the way it shortens a host sleep). The spacing
    INSIDE a double-click stays host time: it is well inside the 9-tick
    window either way, and tick rounding would eat into it."""
    subprocess.run(["python3", "tools/qmp.py", SOCK, "gsleep %s" % secs],
                   check=True, capture_output=True)


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


# =============================================================================
# THE HEAP, read from outside, and a compaction POSTED from outside
# (tests/pkgmove.py's two halves, on QEMU)
# =============================================================================
def claims(m):
    """{base: (paragraphs, MC_RLOC)} for every live record of mem_tab."""
    raw = m.read(S("mem_tab"), os88geom.MEM_MAX * os88geom.MC_SIZE)
    z = os88geom.MC_SIZE
    return {u16(raw, i * z): (u16(raw, i * z + 2), u16(raw, i * z + 8))
            for i in range(os88geom.MEM_MAX) if u16(raw, i * z)}


def heapmap(m):
    """The claims, each with its OWNER - the record's MC_OWN word as
    tools/heapmap.py names it - since a pinned claim in the way is the usual
    reason a move gate proves nothing, and its size alone does not say whose"""
    import heapmap as _hm
    raw = m.read(S("mem_tab"), os88geom.MEM_MAX * os88geom.MC_SIZE)
    z = os88geom.MC_SIZE
    own = {u16(raw, i * z): u16(raw, i * z + _hm.MC_OWN)
           for i in range(os88geom.MEM_MAX) if u16(raw, i * z)}
    for base, (para, rloc) in sorted(claims(m).items()):
        say("     %04X %4dKB %-8s %s" % (base, para // 64,
                                         "MOVABLE" if rloc else "",
                                         _hm.owner(own.get(base, 0))))


def post(m, win):
    """Post a compaction at MEM_PG_HIGH and wait until ui_task has spent it.
    [mem_cpq_lvl] first and [mem_cpq] LAST: the second is what ui_task
    tests, so it must not see a post with a stale rank. QEMU's monitor writes
    no memory, so both go through its GDB stub (os88qemu.poke).

    HIGH, because a PURGEABLE claim is shed and never moved (SPEC.md 18.8.4)
    and a posted pass sheds only what is CHEAPER than the poster's rank
    (66.4.3.3), so one beneath The Wire's claims walls them in at any rank
    that keeps it - DOS posts at HIGH for the same FAT window. It was 0xFC (MEM_PG_LOW) until 9bbf5612 moved asc_use's claim after
    the root walk, and B:'s FAT window - a MED cache - landed directly under
    the catalog: nothing could move and assertions 17 and 18 proved nothing.
    What they prove is the relocation procs, which this rank still drives."""
    os88geom.post_compact(m, win, 0xFE, S,
                          poke=lambda a, d: os88qemu.poke(m.hmp, a, d))
    return os88qemu.acted(m, lambda: u16(m.read(S("mem_cpq"), 2)) == 0,
                          secs=10, what="the posted compaction", poll=0.1)


# =============================================================================
# THE HOST'S WIRE - one catalog, two packages, and it remembers what was asked
# =============================================================================
class Server(threading.Thread):
    def __init__(self, files):
        threading.Thread.__init__(self, daemon=True)
        self.files = files              # path -> bytes
        self.asked = []
        self.slow = {}                  # path -> an Event its body waits for
        self.fuse = 0.5                 # hangup(): the edge's reset, shorter
        self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        os88qemu.lease_port(PORT)       # (SOAK-PARALLEL.md 17.3)
        self.s.bind(("0.0.0.0", PORT))
        self.s.listen(4)

    def run(self):
        # A THREAD PER CONNECTION, as any real web server is. Served one at a
        # time, a client that stops reading mid-body - a reader refusing an
        # archive it does not understand, which is what 92.13.1's version 2
        # is FOR on an older Wire - holds this loop in sendall() for the whole
        # timeout, and the machine's NEXT request is then a failure the
        # harness made rather than one the machine did.
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(c,),
                             daemon=True).start()

    def serve(self, c):
        c.settimeout(60)
        try:
            req = b""
            while b"\r\n\r\n" not in req and len(req) < 4096:
                b = c.recv(1024)
                if not b:
                    break
                req += b
            self.asked.append(req)
            line = req.split(b"\r\n")[0].decode("latin1", "replace")
            path = line.split(" ")[1] if " " in line else ""
            body = self.files.get(path)
            if path in self.slow:
                self.slow[path].wait(60)
            if body is None:
                c.sendall(b"HTTP/1.0 404 Not Found\r\n"
                          b"Content-Length: 0\r\n\r\n")
            else:
                c.sendall(b"HTTP/1.0 200 OK\r\n"
                          b"Content-Type: application/octet-stream\r\n"
                          b"Content-Length: %d\r\n\r\n" % len(body) + body)
                self.hangup(c, req)
        except OSError:
            pass
        finally:
            c.close()

    def hangup(self, c, req):
        """The END os8088.com gives an answer (SPEC.md 92.4): the Cloudflare
        edge sends its FIN as soon as the body is out, and RESETS the
        connection about 8.5 s later if the client has not closed its side.
        Under QEMU's and 86Box's libslirp that reset drops whatever slirp has
        not yet handed the guest, so a machine slower than the reset loses
        an archive's tail. `Connection: keep-alive` is the answer: the edge
        keeps the socket open and the machine closes it after Content-Length.
        This does the same, on a shorter fuse so the gate's fast guest is
        still slower than it. tests/muswire.py's host is the same."""
        if b"\r\nconnection: keep-alive\r\n" in req.lower():
            c.settimeout(60)
            while c.recv(4096):         # the machine closes: then we do
                pass
            return
        c.shutdown(socket.SHUT_WR)
        c.settimeout(self.fuse)
        try:
            while c.recv(4096):
                pass
            return                      # it closed in time
        except socket.timeout:
            pass
        c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                     struct.pack("ii", 1, 0))  # the close is a RESET


# =============================================================================
# AN INDEPENDENT FAT12 READER for the write-back check
#
# `tools/os88disk.py --verify` is the STRUCTURAL fsck and is run first; this
# walks the root directory for the two names and pulls their cluster chains,
# so what the assertion compares is bytes off the image and not the guest's
# opinion of them.
# =============================================================================
def fat12_files(path):
    img = open(path, "rb").read()
    bps = u16(img, 11)
    spc = img[13]
    res = u16(img, 14)
    nfat = img[16]
    nroot = u16(img, 17)
    spf = u16(img, 22)
    root = (res + nfat * spf) * bps
    data = root + nroot * 32
    fat = img[res * bps:(res + spf) * bps]

    def nxt(c):
        o = c + (c >> 1)
        v = u16(fat, o)
        return (v >> 4) if (c & 1) else (v & 0xFFF)

    def chain(c, size=None):
        blob = b""
        while 2 <= c < 0xFF8 and (size is None or len(blob) < size):
            off = data + (c - 2) * spc * bps
            blob += img[off:off + spc * bps]
            c = nxt(c)
        return blob if size is None else blob[:size]

    out = {}

    def walk(entries, prefix):
        for i in range(0, len(entries) - 31, 32):
            e = entries[i:i + 32]
            if e[0] in (0x00, 0xE5) or e[11] & 0x08:
                continue
            name = e[0:8].decode("latin1").rstrip()
            ext = e[8:11].decode("latin1").rstrip()
            if name in (".", ".."):
                continue
            nm = prefix + name + ("." + ext if ext else "")
            c = u16(e, 26)
            if e[11] & 0x10:            # a folder, and the Save dialog OPENS
                                        # IN ONE: SPEC.md 38.10 starts it in
                                        # MEDIA, so the write lands there and
                                        # a reader that only knew the root
                                        # would report it as never written.
                                        # **AND IT RECURSES ALL THE WAY** now:
                                        # an archive's tree is three deep
                                        # (SPEC.md 92.13's WARC_DEPTH) and a
                                        # one-level walk would report every
                                        # file under A/0/ as missing
                if nm.count("/") <= 4:
                    walk(chain(c), nm + "/")
                continue
            out[nm.upper()] = chain(c, struct.unpack_from("<I", e, 28)[0])

    walk(img[root:root + nroot * 32], "")
    return out


# =============================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true",
                    help="leave QEMU running for a look afterwards")
    ap.add_argument("--shots", metavar="DIR", default=None,
                    help="write a screenshot per step into DIR")
    ap.add_argument("--xms", action="store_true",
                    help="boot build/thewirexms.img, whose RAM disk is in "
                         "XMS, and run the version 2 archive from it at "
                         "assertion 10 (SPEC.md 92.13.1)")
    a = ap.parse_args()
    global SYSIMG, XMS, RUN_ROW, RUN_STEM
    if a.xms:
        SYSIMG, XMS = "build/thewirexms.img", True
        RUN_ROW, RUN_STEM = BIG_ROW, BIG_STEM
    fails = []

    def no(msg):
        fails.append(msg)
        say("FAIL: " + msg)

    off = bss_offsets()

    # **THE DISKS ARE FRESH COPIES, NOT REBUILT.** QEMU mounts both writable
    # and assertion 6 WRITES to the data disk, so a run that inherited the last
    # run's B: would find the two files already there and pass having proved
    # nothing. That used to be answered by deleting both built images and
    # running `make thewiretest` here, under every row beside it; now the
    # built images are this row's `wants=`, make_test boots a COPY of the
    # system disk, and the data disk is copied into this process's directory
    # (docs/plans/SOAK-PARALLEL.md 17) - fresher than a rebuild, and nothing
    # the next row reads is ever dirtied.
    os88fixture.need(SYSIMG, "build/thewiredata.img", "build/mseg.o88")
    shutil.copyfile(os88build.at("build/thewiredata.img"), DATIMG)
    # THE PACKER'S DIRECTORY IS THIS RUN'S TOO: it read the fixture archives,
    # the sidecars and a format-7 .o88 out of build/, written there by this
    # row and deleted again - three kinds of file in the shared tree, one of
    # which t_pkg's sweep of build/*.o88 rightly refuses
    pkgdir = os.path.join(os88qemu.RUNDIR, "pkg")
    os.makedirs(pkgdir, exist_ok=True)
    for f in ("hello.o88", "mines.o88"):
        shutil.copyfile(os88build.at("build/" + f), os.path.join(pkgdir, f))

    # --- the fixture the host will serve ------------------------------------
    tmp = tempfile.mkdtemp()
    man = os.path.join(tmp, "wire.json")
    json.dump(FIXTURE, open(man, "w"))
    pics = os.path.join(tmp, "pic")
    os.makedirs(pics, exist_ok=True)
    pic = fixture_pic()
    open(os.path.join(pics, "HELLO.PIC"), "wb").write(pic)
    pic2 = fixture_pic2()
    open(os.path.join(pics, "MINES.PIC"), "wb").write(pic2)
    # THE ARCHIVE IS PACKED BEFORE THE CATALOG IS, and it has to be: every
    # figure in a WF_ARC record - WC_SIZE, WC_TOTAL, WC_NEEDKB and the icon -
    # comes out of the .WPK's own header rather than out of the manifest
    # (tools/os88wire.py), which is the same rule the machine checks the other
    # way round in wr_ahdrck.
    src = os.path.join(tmp, "tree")
    os.makedirs(src, exist_ok=True)
    tree = fixture_tree(src)
    try:
        wpk = os88wire.archive(src, home=ARC_HOME, program=ARC_PROG)
    except os88wire.Refused as e:
        sys.exit("thewire: the fixture tree will not pack: %s" % e)
    open(os.path.join(pkgdir, ARC_STEM + ".WPK"), "wb").write(wpk)
    bsrc = os.path.join(tmp, "bigtree")
    os.makedirs(bsrc, exist_ok=True)
    bigtree = fixture_big(bsrc)
    try:
        bwpk = os88wire.archive(bsrc, home=BIG_HOME, program=ARC_PROG)
    except os88wire.Refused as e:
        sys.exit("thewire: the version 2 fixture will not pack: %s" % e)
    if bwpk[os88wire.WA_VER] != os88wire.WARC_VER2:
        sys.exit("thewire: the big fixture packed as version %d and not 2 - "
                 "its HUGE.BIN is past WIRE_FILEMAX, so the writer has to "
                 "make it version 2 (SPEC.md 92.13.1)" % bwpk[os88wire.WA_VER])
    open(os.path.join(pkgdir, BIG_STEM + ".WPK"), "wb").write(bwpk)
    say("archive %s: %d bytes on the wire, version 2, %d entries"
        % (BIG_STEM + ".WPK", len(bwpk), len(bigtree)))
    say("archive %s: %d bytes on the wire, %d entries, %d files unpacked"
        % (ARC_STEM + ".WPK", len(wpk), len(tree), len(tree)))
    if len(wpk) <= 0xFFFF:
        sys.exit("thewire: the fixture archive is %d bytes and the whole "
                 "point of the two incompressible entries is to pass 65,536 "
                 "- without that the dword Content-Length and the 32-bit "
                 "byte count are never read with a high word in them"
                 % len(wpk))
    for name, data in XSIDE.items():    # the packer sizes them out of pkgdir
        open(os.path.join(pkgdir, name.lower()), "wb").write(data)
    # HUGE (assertion 20): one incompressible entry the writer stores, so the
    # .WPK is past WIRE_ARCMAX and only a `big` catalog may carry it
    hsrc = os.path.join(tmp, "huge")
    os.makedirs(os.path.join(hsrc, "DATA"))
    hbuf, x = bytearray(), 0x1616
    while len(hbuf) < HUGE_SIZE:
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        hbuf.append((x >> 16) & 0xFF)
    open(os.path.join(hsrc, "DATA", "HUGE.BIN"), "wb").write(hbuf)
    open(os.path.join(hsrc, ARC_PROG), "wb").write(
        open(os88build.at("build/mseg.o88"), "rb").read())
    hugetree = {"DATA/HUGE.BIN": bytes(hbuf),
                ARC_PROG: open(os88build.at("build/mseg.o88"), "rb").read()}
    hwpk = os88wire.archive(hsrc, home=HUGE_HOME, program=ARC_PROG, big=True)
    if len(hwpk) < os88wire.WIRE_ARCMAX:
        sys.exit("thewire: HUGE.WPK is %d bytes and has to be past "
                 "WIRE_ARCMAX for assertion 20 to mean anything" % len(hwpk))
    open(os.path.join(pkgdir, "HUGE.WPK"), "wb").write(hwpk)
    del hbuf
    # VCLIP (assertion 20): the Videos catalog's shape at 72MB - packed and
    # verified here, listed there, never served
    vsrc = os.path.join(tmp, "vclip")
    os.makedirs(os.path.join(vsrc, "CGA"))
    open(os.path.join(vsrc, "CGA", "00-VIDS.TXT"), "wb").write(
        b"CGA DEMO VIDEOS\r\n")
    with open(os.path.join(vsrc, "CGA", "01-CLIP.V88"), "wb") as f:
        f.truncate(VCLIP_SIZE)
    vwpk = os88wire.archive(vsrc, home="VIDEOS",
                            big=os88wire.WXC_BIG | os88wire.WXC_HUGE)
    open(os.path.join(pkgdir, "VCLIP.WPK"), "wb").write(vwpk)
    vlen = len(vwpk)
    del vwpk
    try:
        hello0 = open(os88build.at("build/hello.o88"), "rb").read()
        oldhello = hello0[:2] + bytes([hello0[2] - 1]) + hello0[3:]
        # in the packer's private directory, never in build/: a format-7
        # .o88 there is one t_pkg's sweep of build/*.o88 rightly refuses
        oldpath = os.path.join(pkgdir, "oldhello.o88")
        open(oldpath, "wb").write(oldhello)
        try:
            cat = bytearray(os88wire.pack(json.load(open(man)), pkgdir,
                                          pics))
            # ...and the same entries again WITH the other catalogs: the
            # catalog.bin out of that must be the same bytes (SPEC.md
            # 92.16.1 - adding a catalog changes nothing an old Wire reads)
            xman = dict(FIXTURE, catalogs=XCATS,
                        entries=FIXTURE["entries"] + XENTRIES)
            xset = os88wire.pack_all(xman, pkgdir, pics)
        finally:
            os.remove(oldpath)
        if xset["catalog.bin"] != bytes(cat):
            sys.exit("thewire: catalog.bin packed with the other catalogs "
                     "differs from the one packed without them - SPEC.md "
                     "92.16.1 says adding one changes no byte of it")
    except os88wire.Refused as e:
        sys.exit("thewire: the fixture will not pack: %s" % e)
    # THE TWO POKES (see FIXTURE): NEWHELLO claims the next format, OLDHELLO
    # claims nothing - the writer derived 7 from its bytes, and 0 is what a
    # catalog from before WC_PKGFMT carries
    sdkfmt = os88wire.sdk_pkgfmt()
    cat[os88wire.WIRE_HDR + NEW_ROW * os88wire.WIRE_REC
        + os88wire.WC_PKGFMT] = sdkfmt + 1
    cat[os88wire.WIRE_HDR + OLD_ROW * os88wire.WIRE_REC
        + os88wire.WC_PKGFMT] = 0
    cat = bytes(cat)
    # FUTURE's entry claims the level after this Wire's: the writer refuses
    # to say that (it is the bytes of a release that does not exist yet), so
    # it is poked, as NEWHELLO's format is
    widx = bytearray(xset["wire.idx"])
    widx[os88wire.WIRE_HDR + 1 * os88wire.WIRE_REC + os88wire.WX_LEVEL] = \
        os88wire.WIRE_LEVEL + 1
    widx = bytes(widx)
    xcat = xset["XTRA.CAT"]
    hello = open(os88build.at("build/hello.o88"), "rb").read()
    mines = open(os88build.at("build/mines.o88"), "rb").read()
    served = {"/wire/catalog.bin": cat,
              "/wire/pkg/HELLO.O88": hello,
              "/wire/pkg/MINES.O88": mines,
              "/wire/pkg/BIGONE.O88": hello,
              "/wire/pkg/NEWHELLO.O88": hello,
              "/wire/pkg/OLDHELLO.O88": oldhello,
              **{"/wire/pkg/" + n: d for n, d in XSIDE.items()},
              "/wire/pkg/%s.WPK" % ARC_STEM: wpk,
              "/wire/pkg/%s.WPK" % BIG_STEM: bwpk,
              "/wire/pic/HELLO.PIC": pic,
              "/wire/pic/MINES.PIC": pic2,
              # assertion 20's, ready but not yet in the map the server
              # answers from: /wire/wire.idx is a 404 until then
              "/wire/pkg/XHELLO.O88": hello,
              "/wire/pkg/HUGE.WPK": hwpk,
              "/wire/XTRA.CAT": xcat,
              "/wire/FUTURE.CAT": xset["FUTURE.CAT"]}
    srv = Server(served)
    srv.start()
    say("http server on 10.0.2.2:%d, catalog %d bytes, %d records"
        % (PORT, len(cat), len(FIXTURE["entries"])))

    # A PRIVATE MACHINE (tests/os88qemu.py make_test): its own socket and
    # pidfile, so there is no survivor of an earlier run to kill first; the
    # system disk copied, and DATIMG - already this run's - booted in place
    global SOCK
    inst = os88qemu.make_test("ETHER=1", "TESTIMG=" + SYSIMG,
                              "TESTAPPS=" + DATIMG)
    SOCK = inst.sock

    m = Qemu()
    mo = Mouse()
    # THE IMAGE'S SIZE, out of the header (+8), which is where the bss starts
    # (the .bin carried a cold module after the image until SPEC.md 92.17.1's
    # size pass, so the header is still the one to trust)
    img = u16(open(os88build.at("build/thewire.bin"), "rb").read(10), 8)

    def shot(tag):
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
            subprocess.run(["python3", "tools/shot.py", SOCK,
                            os.path.join(a.shots, tag + ".png")], check=True)

    try:
        # --- 0: the zone exists, and it is the Wire's ----------------------
        # ETHER.DRV registers it (SPEC.md 26.7), so a non-zero desk_svc_seg is
        # also the proof that the driver attached at all - and the caption and
        # the file are read back because a zone that launched something else
        # would open a window this test would then measure.
        #
        # EVERY WAIT BELOW IS ON THE GUEST'S CLOCK (tests/os88qemu.py) - the
        # BIOS tick count - and on the bss byte the next line reads wherever
        # there is one. The budgets are what the host loops allowed idle.
        # (the kernel up first: [desk_svc_seg] read mid-boot can be
        # leftover bytes - wireshort, 2026-12-20)
        os88qemu.kernel_up(m, S, secs=120)
        os88qemu.acted(m, lambda: u16(m.read(S("desk_svc_seg"), 2)) != 0,
                       secs=30, what="[desk_svc_seg]", poll=0.5)
        seg = u16(m.read(S("desk_svc_seg"), 2))
        cap = zstr(m, "desk_svc_cap", 12)
        fil = zstr(m, "desk_svc_file", 13)
        say("service zone: driver %04X, caption %r, launches %r"
            % (seg, cap, fil))
        if not seg:
            m.quit()
            sys.exit("thewire: no desktop service zone - ETHER.DRV never "
                     "attached, or SYSTEM.CFG did not ask for it")
        if cap != "Wire":
            no("the zone's caption is %r and the brand is 'Wire'" % cap)
        if fil != "THEWIRE.O88":
            no("the zone launches %r" % fil)

        wins = dispcp.win_list(m, S)
        zx, zy = dispcp.drive_xy(m, S, svc_ordinal(m))
        say("double-clicking the Wire zone at (%d, %d)" % (zx, zy))
        mo.dblclick(zx, zy)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                       secs=15, what="the Wire's window", poll=0.25)
        wins2 = dispcp.win_list(m, S)
        if len(wins2) <= len(wins):
            shot("00-zone")
            m.quit()
            sys.exit("thewire: the Wire zone opened no window")
        ww = wins2[-1]
        rec = m.read(S("wm_wins") + ww * dispcp.WIN_SIZE, dispcp.WIN_SIZE)
        pseg = u16(rec, dispcp.W_SEG)
        say("The Wire at %04X, image %d bytes" % (pseg, img))

        def wseg():
            """The Wire's segment NOW, out of its window record's W_SEG.

            **NOT `pseg`, READ ONCE.** The Wire's region is declared movable
            (OS88_REGION_MOVABLE_NOKEEP, and its worker restartable - SPEC.md
            66.6.1, 66.6.2), and assertions 17 and 18 POST compactions at
            MEM_PG_HIGH, which move it. A segment banked at launch then reads
            the bytes the region left behind: wr_sel, wr_grey and wr_msg came
            back as plausible junk (wr_sel 13961, wr_grey 255, a status cell
            of bitmap bytes) and every assertion after the archive chain
            failed about the Wire rather than about the row."""
            return u16(m.read(S("wm_wins") + ww * dispcp.WIN_SIZE
                              + dispcp.W_SEG, 2))

        def b(name, n=1):
            return m.readseg(wseg(), img + off[name], n)

        def w(name):
            return u16(b(name, 2))

        # --- 1: the catalog arrives and is understood -----------------------
        def asked_for(path, since=0):
            return any(r.startswith(b"GET %s HTTP/1.0\r\n" % path.encode())
                       for r in srv.asked[since:])

        def index_done(since=0):
            """catalog.bin landed, the index was ASKED FOR after it and has
            answered - a 404 ends quietly in WS_DONE (SPEC.md 92.16.4) - and
            no transfer is in flight. Waiting on [wr_n] alone stopped in the
            middle of the index fetch, which reads as the catalog's state"""
            return (w("wr_n") and asked_for("/wire/wire.idx", since)
                    and b("wr_state")[0] in (WS_DONE, WS_FAIL)
                    and b("wr_job")[0] == 0)

        os88qemu.acted(m, lambda: index_done()
                       or b("wr_state")[0] == WS_FAIL,
                       secs=40, what="the catalog and the index", poll=0.5)
        state, n = b("wr_state")[0], w("wr_n")
        say("wr_state = %d, wr_n = %d, wr_nodrv = %d, wr_catseg = %04X"
            % (state, n, b("wr_nodrv")[0], w("wr_catseg")))
        shot("01-catalog")
        if b("wr_nodrv")[0]:
            no("wr_nodrv is set: net_find or NETV_STATE refused, so the card "
               "or the driver never came up and nothing below is about the "
               "Wire")
        if state == WS_FAIL:
            no("wr_state is WS_FAIL: the fetch failed and the package knows")
        elif state != WS_DONE:
            no("wr_state is %d and not WS_DONE - the fetch never completed"
               % state)
        if n != NREC:
            no("wr_n is %d and the fixture catalog has %d records: either it "
               "did not arrive or wr_catck refused a field. **THE FOURTH IS "
               "AN ARCHIVE OF %d BYTES**, and a reader that bounds every "
               "record's WC_SIZE to 16 bits and WIRE_FILEMAX refuses it and "
               "takes the WHOLE CATALOG down with it - which is how the "
               "site's own catalog was found broken (SPEC.md 92.2's "
               "WIRE_ARCMAX)" % (n, NREC, len(wpk)))

        # --- 2: what the host was actually asked for ------------------------
        first = srv.asked[0] if srv.asked else None
        say("server saw: %r" % (first.split(b"\r\n")[0] if first else None))
        if first is None:
            no("nothing reached the host at all")
        else:
            if not first.startswith(b"GET /wire/catalog.bin HTTP/1.0\r\n"):
                no("the first request line is %r, and WIRE.CFG named "
                   "10.0.2.2:8092/wire/" % first.split(b"\r\n")[0])
            if b"Host: 10.0.2.2" not in first:
                no("no Host: header in the request")
            if b"User-Agent: os8088 Wire 1.0" not in first:
                no("no User-Agent: the Wire identifies itself (SPEC.md 92.4)")
            if b"\r\nConnection: keep-alive\r\n" not in first:
                no("the request does not ask to be kept alive (SPEC.md 92.4): "
                   "os8088.com's edge resets a slow reader ~8.5 s after its "
                   "FIN, and slirp drops the archive's tail with it")
        # --- 2b: ...then the index, whose 404 changes nothing (92.16.4) ----
        second = srv.asked[1] if len(srv.asked) > 1 else b""
        say("then: %r, wr_xn = %d" % (second.split(b"\r\n")[0], w("wr_xn")))
        if not second.startswith(b"GET /wire/wire.idx HTTP/1.0\r\n"):
            no("the second request is %r and SPEC.md 92.16.4 asks for "
               "/wire/wire.idx straight after catalog.bin"
               % second.split(b"\r\n")[0])
        if w("wr_xn"):
            no("the index was a 404 and wr_xn is %d" % w("wr_xn"))

        # --- 3: the list is the catalog -------------------------------------
        # [wr_sb+8] is the scroll block's `total`, which the painter fills from
        # the machine's own wr_count. Reading it is reading what the LIST says
        # rather than what the catalog holds.
        def shown():
            return u16(m.readseg(wseg(), img + off["wr_sb"] + 8, 2))

        say("the list shows %d of %d" % (shown(), n))
        if shown() != NREC:
            no("the list shows %d rows over a %d-record catalog"
               % (shown(), NREC))

        # --- 3b: the catalog claim is the catalog's size, and Refresh -------
        # SPEC.md 92.2: the claim is made at WIRE_CATMAX before the length is
        # known and shrunk to the catalog's own paragraphs once it is accepted
        # (SPEC.md 50.3.7), so a Refresh has to GROW it back before the next
        # fetch - a REGROW that may move it. The fixture catalog is a few KB,
        # so [wr_catpara] must read under 1024 now, and a Refresh through the
        # real File menu must ask the host again and land the same four
        # records.
        kb0 = w("wr_catpara")
        say("catalog claim: %d paragraphs (the ceiling is %d)"
            % (kb0, os88wire.WIRE_CATMAX // 16))
        if not 0 < kb0 < os88wire.WIRE_CATMAX // 16:
            no("[wr_catpara] is %d: the accepted catalog's claim was not "
               "shrunk to the catalog" % kb0)
        def refresh():
            """File > Refresh through the real menu; the Wire must be in front.
            Answers the menu cell's x and how many requests the host had."""
            cell = m.read(S("menu_bar") + 1 * os88geom.MB_ENTSZ,
                          os88geom.MB_ENTSZ)
            fx = (u16(cell, os88geom.MB_XL)
                  + u16(cell, os88geom.MB_XL + 2)) // 2
            nasked = len(srv.asked)
            # a menu is press, drag, release - each step WAITED FOR on the
            # kernel's own menu state (tools/os88ui.py's gesture), where it
            # was two host sleeps between three dead-reckoned edges
            mo.run("down", str(fx), "8")
            os88qemu.acted(m, lambda: m.read(S("menu_dropd"), 1)[0],
                           secs=10, what="the File pull-down", poll=0.05)
            mo.run("to", str(fx), "26")     # File > Refresh, item 0
            os88qemu.acted(m, lambda: u16(m.read(S("menu_sel"), 2)) == 0,
                           secs=10, what="Refresh highlighted", poll=0.05)
            mo.run("up")
            os88qemu.acted(m, lambda: index_done(nasked)
                           and w("wr_n") == NREC
                           and b("wr_state")[0] == WS_DONE,
                           secs=40, what="the refreshed catalog", poll=0.5)
            return fx, nasked

        fx, nasked = refresh()
        kb1 = w("wr_catpara")
        say("after Refresh: asked %d -> %d, wr_n = %d, claim %d paragraphs"
            % (nasked, len(srv.asked), w("wr_n"), kb1))
        if len(srv.asked) <= nasked:
            no("File > Refresh asked the host for nothing (menu cell x %d)"
               % fx)
        elif w("wr_n") != NREC or kb1 != kb0:
            no("Refresh did not land the same catalog in the same-size claim "
               "(wr_n %d, %d paragraphs against %d)" % (w("wr_n"), kb1, kb0))

        ox, oy = w("wr_ox"), w("wr_oy")
        say("content origin (%d, %d)" % (ox, oy))
        if ox % 8:
            no("the content origin's x is %d, which is not a multiple of 8 - "
               "SPEC.md 11.94 snaps it, and every 8-aligned pen in the "
               "package is derived from that" % ox)

        # --- 4: the filter filters ------------------------------------------
        mo.click(ox + 96 + 6, oy + 2 + 6)        # the `8088/8086` radio
        os88qemu.acted(m, lambda: b("wr_filter")[0] == 1 and shown() == 3,
                       secs=3, what="the filter", poll=0.1)
        shot("02-filter")
        say("wr_filter = %d, the list shows %d" % (b("wr_filter")[0], shown()))
        if b("wr_filter")[0] != 1:
            no("wr_filter is %d after clicking the 8088/8086 radio"
               % b("wr_filter")[0])
        if shown() != 3:
            no("the 8088/8086 filter shows %d rows and the fixture has three "
               "tier-0 entries" % shown())

        mo.click(ox + 48 + 6, oy + 2 + 6)        # ...and back to All
        os88qemu.acted(m, lambda: shown() == NREC, secs=3, what="All",
                       poll=0.1)
        if shown() != NREC:
            no("back on All the list shows %d rows" % shown())

        def rect(name):
            """One of the Wire's own button rects, absolute, out of its bss.

            **NOT A COORDINATE THIS FILE COMPUTES.** wr_geom fills wr_ra and
            wr_rb and os88ui_btn draws from them, so reading them is reading
            the four words the painter used - os88ui.inc's own "GEOMETRY IS A
            POINTER" discipline, from the outside. A y derived here instead
            missed the Load Program button by nothing visible and reported
            OSAPI_PKG_START as broken.
            """
            return [u16(m.readseg(wseg(), img + off[name] + i * 2, 2))
                    for i in range(4)]

        def press(name):
            r = rect(name)
            mo.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

        def settled():
            """Wait until no transfer is in flight and no chain is running.

            A selection change starts a PICTURE fetch of its own (SPEC.md
            92.8), and the predicate refuses both buttons while one is in
            flight - correctly. A gate that clicks before it lands is testing
            the refusal, and quietly.
            """
            return os88qemu.acted(
                m, lambda: (b("wr_state")[0] in (0, WS_DONE, WS_FAIL)
                            and b("wr_job")[0] == 0),
                secs=40, what="no transfer in flight", poll=0.5)

        # --- 6: the picture, pixel for pixel --------------------------------
        # HELLO is row 0 and carries WF_PIC, so selecting it starts a second
        # transfer of its own - which is also the one place the generation
        # counter is exercised by an ordinary click (SPEC.md 92.5).
        mo.click(ox + 40, oy + 19 + 8)
        os88qemu.acted(m, lambda: b("wr_picok")[0], secs=20,
                       what="[wr_picok]", poll=0.5)
        say("wr_picok = %d after selecting HELLO" % b("wr_picok")[0])
        if not b("wr_picok")[0]:
            no("the picture never arrived: WF_PIC is set on HELLO and "
               "/wire/pic/HELLO.PIC was served")
        elif "/wire/pic/HELLO.PIC" not in b"".join(srv.asked).decode(
                "latin1", "replace"):
            no("the host was never asked for /wire/pic/HELLO.PIC")
        else:
            os88qemu.pace(m, 1.0)           # ...and drawn: nothing says so
            shot("06-picture")
            png = os.path.join(tempfile.mkdtemp(), "pic.png")
            subprocess.run(["python3", "tools/shot.py", SOCK, png],
                           check=True, capture_output=True)
            _, _, px = os88wire.png_read(png)
            bad = 0
            for y in range(os88wire.WIRE_PICH):
                for x in range(os88wire.WIRE_PICW):
                    bit = (pic[y * os88wire.WIRE_PICB + (x >> 3)]
                           >> (7 - (x & 7))) & 1
                    r, g, bl = px(ox + PICX + x, oy + PICY + y)
                    dark = (r * 299 + g * 587 + bl * 114) // 1000 < 128
                    if dark != bool(bit):
                        bad += 1
            say("the picture on the glass differs from the file in %d of %d "
                "pixels" % (bad, os88wire.WIRE_PICW * os88wire.WIRE_PICH))
            if bad:
                no("%d of %d picture pixels are wrong. All 8,192 wrong is the "
                   "INVERSION going the other way (SPEC.md 92.3), which draws "
                   "a plausible picture in negative; a few hundred is the "
                   "block landing at the wrong x or y" % (bad, 8192))

        # --- 6b: a picture that arrives late is not the next program's -------
        # SPEC.md 92.5: HELLO's is held at the host, the selection moves on to
        # MINES, and only then is it let go. Before the fix the machine drew
        # HELLO's beside MINES and never asked for MINES's at all.
        def picbuf():
            return bytes(m.readseg(wseg(), img + off["wr_pic"],
                                   os88wire.WIRE_PICSZ))
        inv = lambda p: bytes(x ^ 0xFF for x in p)           # noqa: E731
        settled()
        mo.click(ox + 40, oy + 19 + 1 * 16 + 8)     # off HELLO first, so the
        os88qemu.acted(m, lambda: w("wr_sel") == 1       # click back asks again
                       and b("wr_picok")[0] == 1, secs=20,
                       what="MINES's picture", poll=0.2)
        if picbuf() != inv(pic2):
            no("MINES's picture, fetched on its own, is not MINES.PIC")
        hold = srv.slow["/wire/pic/HELLO.PIC"] = threading.Event()
        n0 = len(srv.asked)
        mo.click(ox + 40, oy + 19 + 8)
        os88qemu.acted(m, lambda: len(srv.asked) > n0, secs=20,
                       what="HELLO's picture asked for", poll=0.1)
        mo.click(ox + 40, oy + 19 + 1 * 16 + 8)
        os88qemu.acted(m, lambda: w("wr_sel") == 1, secs=4,
                       what="[wr_sel] = 1", poll=0.1)
        os88qemu.ui_done(m, S, cap=1.0)
        if b("wr_picok")[0] == 1:
            no("a picture is claimed for MINES while HELLO's is on its way")
        hold.set()
        os88qemu.acted(m, lambda: b("wr_picok")[0] == 1, secs=20,
                       what="the owed picture", poll=0.1)
        got = picbuf()
        whose = ("MINES's" if got == inv(pic2) else
                 "HELLO's" if got == inv(pic) else "nobody's")
        late = b"".join(srv.asked[n0 + 1:]).decode("latin1", "replace")
        say("moved on while HELLO's picture was on its way: the pane has %s"
            % whose)
        if whose != "MINES's" or "/wire/pic/MINES.PIC" not in late:
            no("MINES is selected and the pane has %s picture (MINES.PIC %s "
               "asked for after HELLO's): SPEC.md 92.5" % (
                   whose, "was" if "/wire/pic/MINES.PIC" in late else "never"))
        shot("06b-moved-on")
        del srv.slow["/wire/pic/HELLO.PIC"]

        # --- 5: the predicate greys the right button ------------------------
        # Row 2 is BIGONE: tier 3, two files, so WF_DISK. Load Program must
        # refuse with 'Needs its files on a disk' and Add to Disk must not.
        mo.click(ox + 40, oy + 19 + 2 * 16 + 8)
        os88qemu.acted(m, lambda: w("wr_sel") == 2, secs=4, what="[wr_sel]",
                       poll=0.1)
        os88qemu.ui_done(m, S, cap=1.0)               # ...and the predicate behind it
        shot("03-selected")
        sel, grey = w("wr_sel"), b("wr_grey")[0]
        say("wr_sel = %d, wr_grey = %d" % (sel, grey))
        if sel != 2:
            no("wr_sel is %d after clicking the third row" % sel)
        if not grey & 1:
            no("Load Program is NOT greyed on a WF_DISK record: SPEC.md 92.7 "
               "refuses it because OSAPI_PKG_START would run it with its "
               "overlay nowhere (wr_grey = %d)" % grey)
        if grey & 2:
            no("Add to Disk is greyed on a WF_DISK record, and Add to Disk is "
               "exactly what such a record is FOR (wr_grey = %d)" % grey)

        def chooser_slot():
            """The chooser's window SLOT, or None. [fdlg_win] is its window
            pointer (SPEC.md 38.1) - 0 when none, 0FFFFh while it launches."""
            ptr = u16(m.read(S("fdlg_win"), 2))
            if ptr in (0, 0xFFFF):
                return None
            return (ptr + (os88geom.KERNEL_SEG << 4) - S("wm_wins")) \
                // dispcp.WIN_SIZE

        def chooser_drv():
            """The volume the CHOOSER lists: its own pool block's FS_DRV. The
            globals are put back where it stood only at a commit (SPEC.md
            38.7), so [disk_drive] is not the question while it is up."""
            blk = u16(m.read(S("fdlg_blk"), 2))
            return m.read((os88geom.KERNEL_SEG << 4) + blk
                          + os88geom.FS_DRV, 1)[0]

        def chooser_btn(slot, k):
            """The centre of column button k - os88ui.chooser_button_xy's
            arithmetic, which this QEMU row cannot import: fm_rgt + 5, 20px
            apart, the list's content being the window's less FM_CHCOLW."""
            x, y, wd = dispcp.win_rect(m, S, slot)[:3]
            cx, cy = x + 1, y + TITLE_H + 1
            rgt = cx + (wd - 2 - os88geom.FM_CHCOLW) - 1
            return (rgt + 5 + os88geom.FM_BTN_W // 2,
                    cy + 2 + 20 * k + os88geom.FM_BTN_H // 2)

        def save_to_b(tag, base, churn=None):
            """Add to Disk..., walk the Save chooser to B:, and press Save.

            The chooser is a Disk window in a chooser role (SPEC.md 38.1), and
            where it OPENS is SPEC.md 38.10's: MEDIA on the volume The Wire
            was launched from - A:, the boot disk, whose SYSTEM/ the zone
            reads the package out of - the first time, and where the user
            left it after that. Its Drive button steps to the next LIVE
            volume and wraps (SPEC.md 38.11), so this walks rather than
            assuming one click is enough: a machine that mounted a hard disk
            would need two, and the chooser's own FS_DRV is the machine's
            answer. The second call finds it already on B:, which the loop
            reads and leaves alone.
            """
            settled()
            press("wr_rb")                       # Add to Disk...
            if os88qemu.acted(m, lambda: chooser_slot() is not None,
                              secs=10, what="the Save chooser", poll=0.25):
                os88qemu.ui_done(m, S, cap=1.0)           # ...and its first paint
            shot(tag + "-savedlg")
            slot = chooser_slot()
            if slot is None:
                no("Add to Disk... put up no Save chooser")
                return False
            for _ in range(dispcp.DVOL_MAX):
                was = chooser_drv()
                if was == VOL_B:
                    break
                mo.click(*chooser_btn(slot, CH_DRIVE))
                if os88qemu.acted(m, lambda: chooser_drv() != was, secs=6,
                                  what="the chooser's FS_DRV", poll=0.2):
                    os88qemu.ui_done(m, S, cap=0.5)       # ...and the listing behind it
            vol = chooser_drv()
            say("the Save chooser is on volume %d (B: is %d)" % (vol, VOL_B))
            shot(tag + "-onB")
            if vol != VOL_B:
                no("the Save chooser would not walk to B:, so the write below "
                   "is about the wrong disk")
                return False
            nasked = len(srv.asked)
            mo.click(*chooser_btn(slot, CH_SAVE))
            # Save POSTS the answer (SPEC.md 38.6): the chooser closes on the
            # next UI pass and its completion starts the chain, so the
            # chooser going is the first answer; the chain GETTING GOING is
            # the second, before "settled" can mean FINISHED rather than NOT
            # YET STARTED - [wr_state] reads WS_DONE either way. Its first
            # act is a request to the host, which the server saw or did not;
            # the two guest seconds this used to sleep are the bound.
            os88qemu.acted(m, lambda: chooser_slot() is None
                           and u16(m.read(S("fdlg_win"), 2)) == 0,
                           secs=10, what="the Save chooser closing",
                           poll=0.25)
            os88qemu.acted(m, lambda: len(srv.asked) > nasked
                           or b("wr_job")[0] != 0, secs=2.0,
                           what="the Add chain to start", poll=0.1)
            def ended():
                if churn is not None:           # assertion 18's compactions
                    f = w("wr_fseg")
                    if f and (not churn or churn[-1][0] != f):
                        churn.append((f, claims(m).get(f, (0, 0))[1]))
                    if f and u16(m.read(S("mem_cpq"), 2)) == 0:
                        post(m, ww)
                return b("wr_job")[0] == 0 \
                    and b("wr_state")[0] in (WS_DONE, WS_FAIL)
            os88qemu.acted(m, ended, secs=120, what="the Add chain",
                           poll=0.5)
            shot(tag + "-added")
            say("after the chain: wr_job = %d, wr_state = %d, wr_msg = %04X"
                % (b("wr_job")[0], b("wr_state")[0], w("wr_msg")))
            return b("wr_state")[0] != WS_FAIL

        def raise_wire():
            """Click a dead spot in the Wire's content, which raises it.

            Everything after a Load Program has ANOTHER window on top, and a
            click that lands on that window is a click the Wire never sees -
            which reads as the button doing nothing. (ox + 4, oy + 4) is
            inside the filter row's band and to the left of every radio, so
            wr_filhit finds no hit and the whole of the click is the raise.
            It is also outside HELLO's 240 x 90 at (200, 150), so it cannot
            be swallowed by the very window it exists to get out from under.
            """
            mo.click(ox + 4, oy + 4)
            wptr = S("wm_wins") + ww * dispcp.WIN_SIZE
            os88qemu.acted(m, lambda: os88geom.top(m, S) == wptr, secs=3,
                           what="the Wire raised", poll=0.1)
            os88qemu.ui_done(m, S, cap=0.5)               # ...and repainted on top

        def pick(row):
            raise_wire()
            mo.click(ox + 40, oy + 19 + row * 16 + 8)
            # the selection is the guest's answer; the second after it is
            # what a picture fetch the change starts has to get going, so
            # settled() is not satisfied by the state BEFORE it
            os88qemu.acted(m, lambda: w("wr_sel") == row, secs=4,
                           what="[wr_sel] = %d" % row, poll=0.1)
            os88qemu.ui_done(m, S, cap=1.0)
            settled()

        # --- 6: Add to Disk writes both files -------------------------------
        save_to_b("04", wins2)

        # --- 8: Load Program, out of memory (SPEC.md 21.5, 92.8) -----------
        if have_pkg_run():
            mo.click(ox + 40, oy + 19 + 0 * 16 + 8)   # HELLO: tier 0, one
            os88qemu.acted(m, lambda: w("wr_sel") == 0, secs=4,   # file, so
                           what="[wr_sel] = 0", poll=0.1)          # both allowed
            os88qemu.pace(m, 1.0)       # ...and the picture fetch it starts
            if not settled():
                no("the picture fetch that selecting HELLO starts never "
                   "settled, so Load Program would refuse with 'A transfer "
                   "is already running' and this would be testing that")
            say("before Load: sel=%d grey=%d state=%d job=%d"
                % (w("wr_sel"), b("wr_grey")[0], b("wr_state")[0],
                   b("wr_job")[0]))
            if b("wr_grey")[0] & 1:
                no("Load Program is greyed on HELLO, which is tier 0 with one "
                   "file and no WF_DISK - the click below would be refused")
            before = dispcp.win_list(m, S)
            press("wr_ra")                            # Load Program
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S))
                           > len(before), secs=30, what="HELLO's window",
                           poll=0.5)
            after = dispcp.win_list(m, S)
            # **AND SAY WHICH SIDE FAILED.** [wr_job] still WJ_LOAD with the
            # transfer settled and the claim still held means the UI task went
            # into OSAPI_PKG_START and did not come out - the Wire has done its
            # whole half and the loader has the machine. Reported as that,
            # with the CPU's own registers, rather than as "no window
            # appeared", which reads as the package's fault.
            if (b("wr_job")[0] == 1 and b("wr_fseg", 2) != b"\0\0"
                    and b("wr_state")[0] in (WS_DONE, WS_FAIL)):
                say("WEDGED INSIDE OSAPI_PKG_START - wr_job is still WJ_LOAD, "
                    "the transfer settled at state %d and the claim %04X is "
                    "still held, so wr_pkgrun never returned."
                    % (b("wr_state")[0], w("wr_fseg")))
                for ln in m.hmp("info registers").splitlines()[:5]:
                    say("    " + ln.strip())
            shot("06-loaded")
            titles = []
            for slot in after:
                r = m.read(S("wm_wins") + slot * dispcp.WIN_SIZE,
                           dispcp.WIN_SIZE)
                ttl = u16(r, dispcp.W_TITLE)
                titles.append(m.readseg(u16(r, W_SEG), ttl, 16)
                              .split(b"\0")[0].decode("latin1", "replace"))
            say("windows now: %r, wr_msg = %04X"
                % (titles, w("wr_msg")))
            asked = b"".join(srv.asked).decode("latin1", "replace")
            if "/wire/pkg/HELLO.O88" not in asked:
                no("the host was never asked for /wire/pkg/HELLO.O88, so "
                   "Load Program never started a transfer at all")
            if len(after) <= len(before):
                no("Load Program opened no window: OSAPI_PKG_START refused, or "
                   "the wake never ran the image")
            elif "HELLO" not in [t.upper() for t in titles]:
                no("Load Program opened a window and it is not HELLO's: %r"
                   % titles)
            else:
                say("HELLO is running, and nothing it needs was ever on a "
                    "disk: the image came off the host's socket, through a "
                    "claim, into OSAPI_PKG_START")
                # --- 11: THE CLIP ASSERTION (SPEC.md 92.6.1) ---------------
                # HERE rather than after the archive's launch, and it is the
                # same code path: what 92.6.1 is about is `wr_onwake` drawing
                # from the UI task's WAKE with the launched window on top of
                # ours, which is what has just happened. Doing it on the
                # PLAIN Load Program also keeps the assertion standing when
                # the archive's own launch cannot run.
                clip_check(m, mo, after[-1], shot, no, say)
        else:
            no("apps/os88api.inc carries no OSAPI_PKG_START, so this build has "
               "no kernel half - the assertion above cannot run and its "
               "absence must not read as a pass")

        # --- 9: AN ARCHIVE, ADDED TO DISK (SPEC.md 92.13, 92.14) ------------
        # The read-back is at the bottom of this file with assertion 7's; what
        # is asserted here is that the machine got through the whole chain -
        # one transfer, an unpacker paused at every entry boundary, and five
        # files written into three folders it made as it met them.
        pick(ARC_ROW)
        say("archive row: wr_sel = %d, wr_grey = %d" % (w("wr_sel"),
                                                        b("wr_grey")[0]))
        if w("wr_sel") != ARC_ROW:
            no("wr_sel is %d after clicking the archive's row" % w("wr_sel"))
        if b("wr_grey")[0] & 2:
            no("Add to Disk is greyed on a WF_ARC record. The writer sets "
               "WF_FLOPPY with WF_ARC on purpose (SPEC.md 92.2) and a reader "
               "that knows bit 4 must ignore bit 3 on it - this is that "
               "reader failing to (wr_grey = %d)" % b("wr_grey")[0])
        # --- 18: ...AND THE TRANSFER CLAIM MOVES UNDER IT (NO-PINNING) -----
        # The archive's one claim is held for the whole chain, across every
        # entry's pause, so the chain is run with a compaction POSTED every
        # half second while the claim exists: [wr_fseg] must be declared
        # (MC_RLOC) each time it is read, and must have MOVED at least once -
        # every move after that is the worker's next pass re-reading
        # [wr_dseg], and the host-side read-back of the whole tree at the
        # bottom of this file is what says no byte went to the old place
        # (the red run: wr_reloc made a bare `ret`)
        moves = []
        arc_added = save_to_b("07", dispcp.win_list(m, S), churn=moves)
        say("the archive's claim while the chain ran: %s"
            % " -> ".join("%04X%s" % (f, "" if r else " PINNED")
                          for f, r in moves))
        if not any(r for f, r in moves):
            no("the transfer claim was never declared movable while the "
               "chain held it (MC_RLOC = 0 at every reading; one taken "
               "inside a file call's pin is expected, all of them is not)")
        if len(moves) < 2:
            no("the transfer claim never moved under the archive chain, so "
               "assertion 18 proved nothing - the heap map follows")
            heapmap(m)
        if not arc_added:
            no("the archive chain ended in WS_FAIL: wr_msg = %04X, and the "
               "candidates are wr_s_badarc (a field wr_ahdrck or wr_aentck "
               "refused), wr_s_lost (the stream ended short of its N "
               "entries) or wr_s_wrote (a file or a folder the disk refused)"
               % w("wr_msg"))

        # --- 13: A VERSION 2 ARCHIVE, ADDED TO DISK (SPEC.md 92.13.1) -------
        # Without --xms: Load Program greyed (WF_DISK, and this machine's RAM
        # disk is not in XMS), and clicking it says so. With --xms step 10 ran
        # this archive from RAM and its store is full of it, so Load is not
        # asked about. Add to Disk not greyed either way; then the chain,
        # whose big entry is three pieces - an OSAPI_FILE_WRITE and two
        # OSAPI_FILE_APPENDs. The bytes are compared at the bottom of this
        # file.
        pick(BIG_ROW)
        grey = b("wr_grey")[0]
        say("version 2 row: wr_sel = %d, wr_grey = %d" % (w("wr_sel"), grey))
        if w("wr_sel") != BIG_ROW:
            no("wr_sel is %d after clicking the version 2 archive's row"
               % w("wr_sel"))
        if not XMS:
            if not grey & 1:
                no("Load Program is NOT greyed on a version 2 archive on a "
                   "machine with no XMS RAM disk: the record carries WF_DISK "
                   "and wr_ramck must require RDL_XMS for it (SPEC.md "
                   "92.13.1) - wr_grey = %d" % grey)
            press("wr_ra")                        # the greyed Load Program:
            os88qemu.ui_done(m, S, cap=1.0)       # its reason, in the cell
            shot("13-xmsreason")
            why = m.readseg(wseg(), w("wr_msg"), 40).split(b"\0")[0]
            say("Load Program on the version 2 archive says %r" % why)
            if why != b"Needs an XMS RAM disk - use Add to Disk":
                no("Load Program on the version 2 archive says %r, and with "
                   "no XMS RAM disk it must name that (wrtxt.inc's "
                   "wr_r_rdxms, SPEC.md 92.13.1)" % why)
        if grey & 2:
            no("Add to Disk is greyed on the version 2 archive, and Add to "
               "Disk is its only path (wr_grey = %d)" % grey)
        if not save_to_b("09", dispcp.win_list(m, S)):
            no("the version 2 archive's chain ended in WS_FAIL: wr_msg = %04X. "
               "wr_s_badarc is the reader refusing version 2 or the big entry "
               "(wr_ahdrck, wr_aentck); wr_s_wrote is a piece the disk "
               "refused - the first is OSAPI_FILE_WRITE, the rest "
               "OSAPI_FILE_APPEND" % w("wr_msg"))

        # --- 17: THE CATALOG MOVES (NO-PINNING, SPEC.md 66) ----------------
        # TAKEN HERE AND NOT AT THE FIRST CATALOG, because there it cannot
        # move: it is claimed straight after the boot's own claims, and
        # nothing below it is ever freed. By now the chains have put claims
        # directly ABOVE it, so this Refresh's REGROW to the ceiling cannot
        # extend in place and lands it high (mem_regrow's path 3) - and the
        # shrink after the fetch leaves it there, over a hole.
        # Its claim is held for as long as the window is open, so it is
        # declared movable (wr_reloc). A compaction is POSTED from outside at
        # the TRIVIAL rank - [mem_cpq] and [mem_cpq_lvl], the door
        # OSAPI_MEM_COMPACT posts through (SPEC.md 66.4.3), written through
        # QEMU's GDB stub because its monitor has no memory write
        # (os88qemu.poke) - and the claim must be DECLARED (MC_RLOC, read
        # from the kernel's own table), have MOVED, be named by [wr_catseg]
        # afterwards and hold the same bytes. Everything below then runs
        # against the MOVED catalog: the filter's count, the picture's
        # record, the names Add to Disk writes and the image Load Program
        # runs are all read through [wr_catseg], so a proc that left the
        # word behind (the red run: wr_reloc made a bare `ret`) fails here
        # and again at every one of them.
        raise_wire()
        refresh()
        c0 = w("wr_catseg")
        held = claims(m)
        rloc = held.get(c0, (0, 0))[1]
        kb2 = w("wr_catpara")
        cbytes = m.read(c0 * 16, kb2 * 16)
        post(m, ww)
        os88qemu.poke(m.hmp, S("cp_dirty"), b"\x01")  # repaint it all, so the
        os88qemu.ui_done(m, S, cap=1.5)          # list is counted again out of the claim
        c1 = w("wr_catseg")
        held = claims(m)
        say("catalog claim: %04X -> %04X after a posted compaction, MC_RLOC "
            "%04X, %s" % (c0, c1, rloc, "live" if c1 in held else "STALE"))
        if not rloc:
            no("the catalog claim is not declared movable (MC_RLOC = 0)")
        if c1 not in held:
            no("[wr_catseg] = %04X names no claim after the compaction: the "
               "relocation proc left the word behind" % c1)
        elif c1 == c0:
            no("the catalog did not move, so assertion 17 proved nothing - "
               "the heap map follows")
            heapmap(m)
        elif m.read(c1 * 16, kb2 * 16) != cbytes:
            no("the catalog's bytes changed in the move")
        os88qemu.acted(m, lambda: shown() == NREC, secs=3,
                       what="the list after the move", poll=0.1)
        if shown() != NREC:
            no("after the move the list shows %d rows" % shown())

        # --- 10: AN ARCHIVE, RUN FROM RAM (SPEC.md 92.14) -------------------
        vols0 = live_vols(m)
        say("live volumes before Load Program: %r" % (vols0,))
        # --xms: THE VERSION 2 ARCHIVE (SPEC.md 92.13.1). Its 150,000-byte
        # HUGE.BIN is past the RD_FILEMAX a RAM disk file once stopped at, and
        # this machine's RAM disk is in XMS, so Load Program is open, the big
        # entry lands on the store as a write and appends, and MSEG runs from
        # there. Without --xms it is TREEONE, version 1
        pick(RUN_ROW)
        if b("wr_grey")[0] & 1:
            no("Load Program is greyed on the archive: the predicate refused "
               "the RAM disk (SPEC.md 92.7's three reasons), so either "
               "RAMDISK.DRV is not up - build/wirecfg/SYSTEM.CFG asks for it "
               "with BIT_RAM - or RDPV_STATE answered a store it could not "
               "make. wr_grey = %d" % b("wr_grey")[0])
        before = dispcp.win_list(m, S)
        nasked0 = len(srv.asked)        # what the host had been asked BEFORE
                                        # this step - see the check below
        press("wr_ra")                            # Load Program
        # GUEST seconds from here (tests/os88qemu.py), and the half-second
        # first is the old loop's own: [wr_state] reads WS_DONE before the
        # chain has started as well as after it has finished
        clk = os88qemu.Clock(m)
        os88qemu.pace(m, 0.5)
        arc_done = os88qemu.acted(
            m, lambda: (b("wr_job")[0] == 0
                        and b("wr_state")[0] in (WS_DONE, WS_FAIL)),
            secs=120, what="the archive chain", poll=0.5)
        # ...and the LAUNCH at its end: a window, if there is going to be one
        if arc_done and os88qemu.acted(
                m, lambda: len(dispcp.win_list(m, S)) > len(before), secs=10,
                what="the archive's window", poll=0.25):
            os88qemu.ui_done(m, S, cap=1.0)       # ...and the status cell behind it
        shot("08-fromram")
        after = dispcp.win_list(m, S)
        vols1 = live_vols(m)
        say("live volumes after: %r, windows %d -> %d, wr_state = %d"
            % (vols1, len(before), len(after), b("wr_state")[0]))
        # **A WAIT THAT RAN OUT IS NOT A LAUNCH THAT FAILED**, and saying so
        # here is what stops every assertion below blaming the loader for a
        # transfer that never got off the ground. This loop used to fall
        # STRAIGHT THROUGH on a timeout, so a chain still in WS_WAIT was
        # reported as "Load Program opened no window" - which reads as the
        # package refusing, and sent a session through SPEC.md 21.5's four
        # LD_* codes for a machine that had not yet sent a byte.
        #
        # The host's own count is what separates the two halves, and it is
        # the only witness that can: `srv.asked` growing means the guest
        # asked and the answer is the problem; `srv.asked` STANDING STILL
        # with the server thread alive means the guest never asked, so
        # neither the loader nor the host is in it.
        if not arc_done and os.environ.get("WIRE_SOCKDUMP"):
            # **`WIRE_SOCKDUMP=1` IS WHY THIS ROW'S LAST FAILURE WAS FOUND**,
            # and it is kept because taking the readings was most of the work:
            # the socket the Wire is waiting on out of ETHER.DRV's own bss,
            # the stack's four state bytes, the kernel's task table and the
            # gfx lock, all at the moment of the timeout.
            #
            # What it settled, when this hung for 903 seconds in WS_WAIT: the
            # SYN WAS on the wire (SKO_TS = TS_SYNSENT to 10.0.2.2:8092 with
            # its connect deadline armed and a million ticks past), the stack
            # was innocent (eth_busy 00, eth_raw 00, eth_up 1, dns_sk FF,
            # inst_parkreq 00, gfx_lock free) - and the Wire's worker was in
            # the task table as READY and still never reached `wr_nstep`,
            # which is a machine whose SCHEDULER has stopped. It had: mounting
            # the RAM disk this very step mounts was writing 0xFF over
            # interrupt vectors 0..15, and 8..15 are IRQ0..IRQ7.
            #
            # The lesson worth keeping is the shape. Every reading above is a
            # byte of guest state; the diagnosis before them was inferred, and
            # named `tcp_syn`, which had run correctly all along.
            #
            # It runs only on a failure and only when asked, so the green path
            # pays nothing; `ether_syms` refuses a map that is not
            # byte-for-byte build/ether.bin, so every offset it names is this
            # driver's.
            try:
                import ethernet as _eth
                es = _eth.ether_syms()
                NETROW = 2
                dseg = u16(m.read(S("drv_tab") + NETROW * 16 + 2, 2))
                say("   ETHER.DRV at %04X  wr_hnd=%d"
                    % (dseg, b("wr_hnd")[0]))
                say("   dns_sk=%02X  eth_lasterr=%02X  eth_up=%d  "
                    "eth_raw=%02X  eth_nrx=%d"
                    % (m.readseg(dseg, es["dns_sk"], 1)[0],
                       m.readseg(dseg, es["eth_lasterr"], 1)[0],
                       m.readseg(dseg, es["eth_up"], 1)[0],
                       m.readseg(dseg, es["eth_raw"], 1)[0],
                       u16(m.readseg(dseg, es["eth_nrx"], 2))))
                SK_SZ = 128

                def _tick():
                    q = m.read(0x46C, 4)
                    return q[0] | (q[1] << 8) | (q[2] << 16) | (q[3] << 24)

                # **IS THE WORKER IN THE TASK TABLE AT ALL?** T_STATE is
                # 0 free / 1 ready / 2 sleeping and T_INST names the owning
                # instance - so a worker that DIED and one that is parked
                # for ever look different here, which is the whole question.
                T_SIZE = 8
                tt = m.read(S("sch_tasks"), T_SIZE * 12)
                rows = []
                for i in range(12):
                    st, inst = tt[i * T_SIZE], tt[i * T_SIZE + 6]
                    if st:
                        rows.append("%d:st%d/inst%02X" % (i, st, inst))
                say("   tasks: %s" % " ".join(rows))
                # WHERE is the ready-but-idle worker? T_SP is its saved SP and
                # task stacks live at LOW_SEG, so its frame names the routine.
                sp4 = tt[4 * T_SIZE + 2] | (tt[4 * T_SIZE + 3] << 8)
                say("   task4 T_SP=%04X frame=%s"
                    % (sp4, m.read((0x1940 << 4) + sp4, 32).hex()))
                say("   gfx_lock_flag=%02X own=%02X want=%02X last=%02X"
                    % (m.read(S("gfx_lock_flag"), 1)[0],
                       m.read(S("gfx_lock_own"), 1)[0],
                       m.read(S("gfx_lock_want"), 1)[0],
                       m.read(S("gfx_lock_last"), 1)[0]))
                say("   eth_busy=%02X  inst_parkreq=%02X  sch_parked=%s"
                    % (m.readseg(dseg, es["eth_busy"], 1)[0],
                       m.read(S("inst_parkreq"), 1)[0],
                       m.read(S("sch_parked"), 12).hex()))
                own = m.read(S("wm_owner") + ww, 1)[0]
                say("   wr_hired=%02X wr_gen=%02X wr_gen0=%02X  "
                    "the Wire's window %d is owned by instance %02X"
                    % (b("wr_hired")[0], b("wr_gen")[0], b("wr_gen0")[0],
                       ww, own))
                for pas in (0, 1):
                    if pas:
                        # TIME, on purpose: pass 1 asks whether the socket's
                        # timer MOVES over 30 guest seconds, so nothing ends it
                        os88qemu.pace(m, 30)
                    r = m.readseg(dseg, es["sk_tab"], 48)
                    tmo = r[34] | (r[35] << 8)
                    suna = r[10] | (r[11] << 8) | (r[12] << 16) | (r[13] << 24)
                    say("   pass %d tick=%d  ST=%02X TS=%02X TMO=%d "
                        "(tick-TMO=%d) TRY=%d FL=%02X ISN=%08X nrx=%d"
                        % (pas, _tick(), r[0], r[1], tmo, _tick() - tmo,
                           r[36], r[37], suna,
                           u16(m.readseg(dseg, es["eth_nrx"], 2))))
            except Exception as _e:          # noqa: BLE001
                say("   (socket dump failed: %r)" % (_e,))
        if not arc_done:
            no("the archive chain never finished: %.0f s after Load Program "
               "[wr_state] is %d and [wr_job] %d, where this step wants "
               "WS_DONE (%d) or WS_FAIL (%d) with the job cleared. The host "
               "was asked %d time(s) during the wait (server thread alive: "
               "%s), so a count of 0 means THE GUEST NEVER SENT A REQUEST - "
               "with the socket opened and sitting in the connect (WS_WAIT = "
               "%d), which is the wire and not the launch. Nothing below "
               "this line is evidence about OSAPI_PKG_START."
               % (clk.secs(), b("wr_state")[0], b("wr_job")[0],
                  WS_DONE, WS_FAIL, len(srv.asked) - nasked0,
                  srv.is_alive(), 2))
        # **A NEW REQUEST, not any request.** This asserted that the path
        # appeared ANYWHERE in `srv.asked`, and the Add chain a few steps up
        # fetched the very same `.WPK` - so it was satisfied by that one and
        # could never fail, whatever this step did. It is the count that has
        # to move.
        if len(srv.asked) == nasked0:
            no("the host was asked for nothing at all during Load Program - "
               "it had seen %d request(s) before and has seen %d since, so "
               "no archive transfer started. (The Add chain's own fetch of "
               "/wire/pkg/%s.WPK is why a plain `is it in srv.asked` check "
               "passes here no matter what happens.)"
               % (nasked0, len(srv.asked) - nasked0, RUN_STEM))
        elif ("/wire/pkg/%s.WPK" % RUN_STEM
              not in b"".join(srv.asked[nasked0:]).decode("latin1",
                                                          "replace")):
            no("the host was asked %d time(s) during Load Program and none "
               "of them was for /wire/pkg/%s.WPK"
               % (len(srv.asked) - nasked0, RUN_STEM))
        new_vols = [v for v in vols1 if v not in vols0]
        if not new_vols:
            no("no new volume appeared: RDPV_MOUNT never put a store up, so "
               "the tree went nowhere (SPEC.md 92.14 step 3)")
        elif new_vols[0][1] != DVK_FILE:
            no("the new volume is kind %d and a RAM disk is DVK_FILE = %d - "
               "nothing else on this machine registers a volume"
               % (new_vols[0][1], DVK_FILE))
        else:
            say("a store is mounted: volume %d, DVK_FILE" % new_vols[0][0])
        # --- 12: THE FORM THE LAUNCH TOOK (SPEC.md 92.14.2) ----------------
        # Read BEFORE the window, because it says which of the two failures
        # below to expect. [wr_rlen] picks the form (21.5) and the archive arm
        # writes ZERO into it - so a non-zero here is the image form, which
        # refuses a parted package outright and holds the decode claim across
        # ld_alloc while it does. [wr_fseg] is the claim itself, and it is
        # zero because the arm gives it back BEFORE the launch rather than
        # after: that ordering is the whole of what 92.14.2 buys on a 640KB
        # machine, and it is the one thing here that a passing window title
        # would otherwise hide.
        say("after the launch: wr_rlen = %d, wr_fseg = %04X"
            % (w("wr_rlen"), w("wr_fseg")))
        if w("wr_rlen") != 0:
            no("wr_rlen is %d after the archive's launch and SPEC.md 92.14.2 "
               "writes 0 - a non-zero length is the IMAGE form (21.5), which "
               "cannot run a package with parts and holds the decode claim "
               "across ld_alloc" % w("wr_rlen"))
        if w("wr_fseg") != 0:
            no("wr_fseg is %04X after the archive's launch: the decode claim "
               "was still held when OSAPI_PKG_START asked for a region, which "
               "puts the package in the heap TWICE at the one moment it must "
               "not be (SPEC.md 92.14.2)" % w("wr_fseg"))

        # THE STATUS CELL IS READ ON BOTH ARMS, and the failing one needs it
        # more: wr_pkgrun writes the LD_* code into it in words, because `it
        # did not start` with no number is a bug report nobody can act on.
        msg = m.readseg(wseg(), w("wr_msg"), 48).split(b"\0")[0]
        say("the status cell says %r" % msg.decode("latin1", "replace"))
        if len(after) <= len(before):
            no("Load Program on the archive opened no window, and the tree "
               "carries %s last with WAH_PROGRAM (SPEC.md 92.14). A chain "
               "that wrote every file and then opened nothing is the LAUNCH "
               "and not the transfer, and the status cell above carries the "
               "LD_* code (kernel/loader.inc): 1 is LD_EDISK - the name did "
               "not resolve on the store - 2 is LD_EBAD, which is the IMAGE "
               "form refusing a parted package (SPEC.md 92.14.2), 4 is "
               "LD_EABORT, the package's own entry proc refusing, and 5 is "
               "LD_ENOMEM, no room for the region" % ARC_PROG)
        else:
            ttl = win_title(m, after[-1])
            say("the launched window is %r, wr_msg = %04X" % (ttl, w("wr_msg")))
            # **THE TITLE IS MSEG'S OWN VERDICT ON ITS PARTS**, rewritten in
            # its entry proc before OSAPI_WM_CREATE - so it is final the
            # moment the window exists, and it is the difference between `a
            # window appeared` and `the parts came off the RAM disk`. The
            # count comes out of the package's own part table rather than
            # being typed here, so adding a part to the fixture cannot leave
            # this reading an old number (tests/pkgrun.py does the same walk).
            blob = open(os88build.at("build/mseg.o88"), "rb").read()
            nparts = len(os88parts.image_rows(blob))
            wantttl = "MSEG %d/%d OK" % (nparts, nparts)
            if ttl != wantttl:
                no("the archive launched %r and its program entry is %s, "
                   "whose own verdict on its %d parts should read %r. A "
                   "window that is not MSEG's at all is the wrong entry "
                   "launched; an `MSEG n/%d` short of %d is the package "
                   "running with its parts NOT read back out of the file on "
                   "the store, which is the only thing the by-name form is "
                   "for here (SPEC.md 92.14.2, 20.12)"
                   % (ttl, ARC_PROG, nparts, wantttl, nparts, nparts))
            else:
                say("the parted program came up off the RAM disk with all "
                    "%d parts read back out of its own file - the file this "
                    "chain wrote seconds ago" % nparts)
            if not msg.startswith(b"Loaded"):
                no("the status cell says %r and SPEC.md 92.14 says `Loaded "
                   "<title> from the Wire`" % msg)

        def cell():
            return m.readseg(wseg(), w("wr_msg"), 48).split(b"\0")[0]

        # --- 14: A PACKAGE FOR A NEWER os8088, GREYED (SPEC.md 92.2) -------
        # The catalog's WC_PKGFMT is one past ours, so both buttons grey on
        # it and a click says why - and nothing is fetched.
        pick(NEW_ROW)
        grey = b("wr_grey")[0]
        nasked = len(srv.asked)
        press("wr_ra")
        os88qemu.pace(m, 1.0)
        say("NEWHELLO: wr_grey = %d, the click says %r" % (grey, cell()))
        if grey != 3:
            no("a record for the NEXT package format leaves wr_grey = %d and "
               "both buttons must grey on WC_PKGFMT (SPEC.md 92.7)" % grey)
        if not cell().startswith(b"Needs a newer os8088"):
            no("Load Program on it says %r and the reason is `Needs a newer "
               "os8088 - update the system disk`" % cell())
        if len(srv.asked) != nasked:
            no("the refused click still fetched something - the check is "
               "BEFORE any transfer, which is its whole point")

        # --- 15: AN OLDER PACKAGE, REFUSED BY THE LOADER (SPEC.md 20.2.0) -
        # OLDHELLO's catalog claims nothing, so the Wire offers it; its BYTES
        # are the previous format, so OSAPI_PKG_START answers LD_EVER and the
        # Wire says it in words instead of `(6)`.
        pick(OLD_ROW)
        if b("wr_grey")[0] & 1:
            no("Load Program is greyed on OLDHELLO, whose catalog byte is 0 "
               "and claims nothing - the loader's half is not being reached")
        before = dispcp.win_list(m, S)
        press("wr_ra")
        os88qemu.pace(m, 0.5)
        settled()
        os88qemu.ui_done(m, S, cap=1.0)
        say("OLDHELLO Load: the status cell says %r" % cell())
        if len(dispcp.win_list(m, S)) > len(before):
            no("a package of the previous format OPENED A WINDOW: the loader "
               "must refuse it before a byte of it runs (SPEC.md 20.2.0)")
        if cell() != b"Made for another os8088 version":
            no("the status cell says %r, and the loader's LD_EVER reads `Made "
               "for another os8088 version` in the Wire" % cell())

        # --- 16: ...AND NOT WRITTEN BY ADD TO DISK (SPEC.md 92.8) ---------
        pick(OLD_ROW)
        save_to_b("10", dispcp.win_list(m, S))
        say("OLDHELLO Add: wr_state = %d, the status cell says %r"
            % (b("wr_state")[0], cell()))
        if cell() != b"Made for another os8088 version":
            no("Add to Disk on a package of the previous format says %r - the "
               "Wire reads the header it downloaded and refuses before "
               "writing it" % cell())

        # --- 20: THE OTHER CATALOGS (SPEC.md 92.16) -----------------------
        catalogs(m, mo, srv, widx, w, b, shown, refresh, raise_wire,
                 settled, press, cell, shot, no, len(hwpk), save_to_b, vlen)

        # --- 19: LOAD PROGRAM ON A PACKED PACKAGE (SPEC.md 21.5.1.2) -------
        if not mines[3] & 0x18:
            no("build/mines.o88 is not compressed (flags %02X) - a PKGZ= "
               "build? Assertion 19 is about a packed image and would be "
               "about nothing" % mines[3])
        pick(1)                                   # MINES: tier 0, one file
        if b("wr_grey")[0] & 1:
            no("Load Program is greyed on MINES, which is tier 0 with one "
               "file and no WF_DISK")
        before = dispcp.win_list(m, S)
        press("wr_ra")
        try:
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S))
                           > len(before), secs=30, what="MINES's window",
                           poll=0.5)
        except Exception as e:                    # noqa: BLE001
            say("no new window: %s" % e)
        shot("11-loaded-packed")
        titles = []
        for slot in dispcp.win_list(m, S):
            r = m.read(S("wm_wins") + slot * dispcp.WIN_SIZE,
                       dispcp.WIN_SIZE)
            titles.append(m.readseg(u16(r, W_SEG), u16(r, dispcp.W_TITLE), 16)
                          .split(b"\0")[0].decode("latin1", "replace"))
        say("MINES Load: windows %r, the status cell says %r"
            % (titles, cell()))
        if "Minesweeper" not in titles:
            no("Load Program on the PACKED MINES.O88 opened no Minesweeper "
               "window (windows %r, status %r): OSAPI_PKG_START has to expand "
               "a compressed image the way the disk path does, and copying "
               "[ld_img] bytes of a shorter file runs LZ4 bytes as code "
               "(SPEC.md 21.5.1.2)" % (titles, cell()))
    finally:
        if not a.keep:
            # ...and QEMU GONE before the data disk is read back on the host:
            # a host wait, on the process, rather than a second and a half
            try:
                qpid = int(open(os88qemu.PIDFILE).read().strip())
            except (OSError, ValueError):
                qpid = None
            m.quit()
            if qpid:
                os88qemu.gone(qpid, 1.5)

    # --- assertion 6's other half, on the host ------------------------------
    r = subprocess.run(["python3", "tools/os88disk.py", "--verify", DATIMG],
                       capture_output=True, text=True)
    say((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr)
        else "")
    if r.returncode:
        no("the data disk does not pass os88disk.py --verify after the write")
    got = fat12_files(DATIMG)
    say("B: now holds %r" % sorted(got))
    # THE PATH IS NOT ASSERTED, only the NAME. The Standard File dialog opens
    # in MEDIA (SPEC.md 38.10) and the user can walk anywhere from there, so
    # where a file lands is the DIALOG's answer and not the Wire's - what the
    # Wire owes is that both files went to the SAME folder under the right
    # names with the right bytes.
    where = None
    for name, want in [("BIGONE.O88", hello), (SIDECAR, mines)] + \
            sorted(XSIDE.items()):
        hit = [k for k in got if k.split("/")[-1] == name]
        if not hit:
            no("%s is nowhere on B: - Add to Disk did not write it" % name)
            continue
        k = hit[0]
        if where is None:
            where = k.rsplit("/", 1)[0] if "/" in k else ""
        elif (k.rsplit("/", 1)[0] if "/" in k else "") != where:
            no("%s landed in %r and the .O88 landed in %r - a sidecar has to "
               "go beside its package or the package cannot find it" % (k, where))
        if got[k] != want:
            no("%s on B: is %d bytes and the host sent %d, or the bytes differ"
               % (k, len(got[k]), len(want)))
        else:
            say("%s: %d bytes, byte-identical to what the host sent"
                % (k, len(want)))

    # --- assertion 9's other half: the whole tree, off the image -----------
    # THE PATH IS MATCHED FROM `TREE/` DOWN and not from the root, for
    # assertion 7's reason one level deeper: the Save dialog decides where the
    # home folder lands and the archive decides everything under it, so what
    # the Wire owes is the SHAPE of the tree and the bytes in it.
    got_tree = {}
    for k, v in got.items():
        parts = k.split("/")
        if ARC_HOME in parts:
            got_tree["/".join(parts[parts.index(ARC_HOME) + 1:])] = v
    say("%s/ on B: holds %r" % (ARC_HOME, sorted(got_tree)))
    if not got_tree:
        no("nothing landed under %s/ on B: - Add to Disk on the archive wrote "
           "no tree at all (SPEC.md 92.13's home folder)" % ARC_HOME)
    for rel, want in sorted(tree.items()):
        blob = got_tree.get(rel.upper())
        if blob is None:
            no("%s/%s is nowhere on B:. Its folders are made as the entries "
               "are met (SPEC.md 92.14), so a missing file at depth 2 is the "
               "folder walk and a missing one at depth 0 is the chain ending "
               "early" % (ARC_HOME, rel))
        elif blob != want:
            first = next((i for i in range(min(len(blob), len(want)))
                          if blob[i] != want[i]), min(len(blob), len(want)))
            no("%s/%s is %d bytes on B: and the source is %d; they first "
               "differ at byte %d. A length that is right with bytes that are "
               "wrong is the LZSS decoder (SPEC.md 92.13's distance, length "
               "or the one-byte-at-a-time copy that makes a run); a length "
               "that is short is the entry ending early"
               % (ARC_HOME, rel, len(blob), len(want), first))
        else:
            say("%s/%s: %d bytes, byte-identical to what was packed"
                % (ARC_HOME, rel, len(want)))

    # --- assertion 13's other half: the version 2 tree --------------------
    got_big = {}
    for k, v in got.items():
        parts = k.split("/")
        if BIG_HOME in parts:
            got_big["/".join(parts[parts.index(BIG_HOME) + 1:])] = v
    say("%s/ on B: holds %r" % (BIG_HOME, sorted(got_big)))
    for rel, want in sorted(bigtree.items()):
        blob = got_big.get(rel.upper())
        if blob is None:
            no("%s/%s is nowhere on B: - the version 2 chain did not write it"
               % (BIG_HOME, rel))
        elif blob != want:
            first = next((i for i in range(min(len(blob), len(want)))
                          if blob[i] != want[i]), min(len(blob), len(want)))
            no("%s/%s is %d bytes on B: and the source is %d; they first "
               "differ at byte %d. The pieces are 63,488 bytes on B:'s 2KB "
               "clusters, so a first difference at a multiple of that is a "
               "piece boundary: an append that rewrote instead of extending, "
               "or a counter not reset by wr_anext; a file 63,488 or 64,512 "
               "bytes long is the second piece refused, a piece that was not "
               "whole clusters (SPEC.md 92.13.1, issue #381)"
               % (BIG_HOME, rel, len(blob), len(want), first))
        else:
            say("%s/%s: %d bytes, byte-identical to what was packed"
                % (BIG_HOME, rel, len(want)))

    # --- assertion 20's other half: the tree past WIRE_ARCMAX --------------
    got_huge = {}
    for k, v in got.items():
        parts = k.split("/")
        if HUGE_HOME in parts:
            got_huge["/".join(parts[parts.index(HUGE_HOME) + 1:])] = v
    say("%s/ on B: holds %r" % (HUGE_HOME, sorted(got_huge)))
    for rel, want in sorted(hugetree.items()):
        blob = got_huge.get(rel.upper())
        if blob is None:
            no("%s/%s is nowhere on B: - the chain of a %d-byte archive out "
               "of XTRA.CAT did not write it (SPEC.md 92.16.3)"
               % (HUGE_HOME, rel, len(hwpk)))
        elif blob != want:
            first = next((i for i in range(min(len(blob), len(want)))
                          if blob[i] != want[i]), min(len(blob), len(want)))
            no("%s/%s is %d bytes on B: and the source is %d; they first "
               "differ at byte %d" % (HUGE_HOME, rel, len(blob), len(want),
                                      first))
        else:
            say("%s/%s: %d bytes, byte-identical to what was packed"
                % (HUGE_HOME, rel, len(want)))

    # --- assertion 16's other half: OLDHELLO is on no disk ----------------
    if any(k.split("/")[-1] == "OLDHELLO.O88" for k in got):
        no("OLDHELLO.O88 is on B: - Add to Disk wrote a package this "
           "machine's loader refuses (SPEC.md 92.8)")
    else:
        say("OLDHELLO.O88 is on no disk: refused before it was written")

    say("thewire: %s" % ("FAILED" if fails else "ok"))
    return 1 if fails else 0


def catalogs(m, mo, srv, widx, w, b, shown, refresh, raise_wire, settled,
             press, cell, shot, no, hugelen, save_to_b, vlen):
    """Assertion 20 (SPEC.md 92.16): headings, a lazy .CAT, a level fence."""
    ox, oy = w("wr_ox"), w("wr_oy")

    def click_row(row, want):
        raise_wire()
        mo.click(ox + 40, oy + 19 + row * 16 + 8)
        ok = os88qemu.acted(m, lambda: w("wr_sel") == want, secs=4,
                            what="[wr_sel] = %04X" % want)
        os88qemu.ui_done(m, S, cap=1.0)
        return ok

    def asked_since(n):
        return [r.split(b"\r\n")[0].decode("latin1", "replace")
                for r in srv.asked[n:]]

    srv.files["/wire/wire.idx"] = widx  # the server reads its map per GET
    raise_wire()
    n0 = len(srv.asked)
    refresh()
    os88qemu.acted(m, lambda: w("wr_xn") == 2, secs=10, what="[wr_xn] = 2")
    os88qemu.ui_done(m, S, cap=1.0)
    shot("20-headings")
    got = asked_since(n0)
    say("index served: wr_xn = %d, the list shows %d, the host was asked %r"
        % (w("wr_xn"), shown(), got))
    if w("wr_xn") != 2:
        no("the index lists two catalogs and wr_xn is %d" % w("wr_xn"))
    if shown() != NREC + 2:
        no("the list shows %d rows and should be catalog.bin's %d plus two "
           "HEADINGS - no .CAT is fetched until its heading is selected "
           "(SPEC.md 92.16.4)" % (shown(), NREC))
    if any(".CAT " in g for g in got):
        no("a Refresh fetched a .CAT on its own (%r): extra catalogs are "
           "fetched when the user opens one, and not before" % got)
    if w("wr_n") != NREC:
        no("catalog.bin's count is %d beside the index" % w("wr_n"))

    # --- FUTURE: one level past ours, refused before anything is fetched ---
    # its heading is row 1 while XTRA is shut: H(XTRA), H(FUTURE), catalog.bin
    n1 = len(srv.asked)
    if click_row(1, 0x02FF):
        os88qemu.pace(m, 1.0)
        shot("20-future")
        say("FUTURE: the status cell says %r, asked %r"
            % (cell(), asked_since(n1)))
        if cell() != b"Needs a newer Wire - update the system disk":
            no("selecting a catalog whose entry says level %d says %r"
               % (os88wire.WIRE_LEVEL + 1, cell()))
        if len(srv.asked) != n1:
            no("selecting the level-%d catalog fetched %r - the level is "
               "checked BEFORE the fetch" % (os88wire.WIRE_LEVEL + 1,
                                             asked_since(n1)))
    else:
        no("clicking FUTURE's heading left wr_sel = %04X" % w("wr_sel"))

    # --- XTRA: opened, fetched once, listed under its heading --------------
    n2 = len(srv.asked)
    if not click_row(0, 0x01FF):
        no("clicking XTRA's heading left wr_sel = %04X" % w("wr_sel"))
        return
    xcn = lambda: u16(b("wr_cn", 4), 2)                     # noqa: E731
    os88qemu.acted(m, lambda: xcn() == 3 and b("wr_state")[0] == WS_DONE,
                   secs=20, what="XTRA.CAT")
    os88qemu.ui_done(m, S, cap=1.0)
    shot("20-xtra")
    got = asked_since(n2)
    say("XTRA: %d records, the list shows %d, the host was asked %r, "
        "the claim %04X" % (xcn(), shown(), got, u16(b("wr_cseg", 4), 2)))
    if got != ["GET /wire/XTRA.CAT HTTP/1.0"]:
        no("opening XTRA asked the host for %r and SPEC.md 92.16.4 asks for "
           "/wire/XTRA.CAT and nothing else" % got)
    if xcn() != 3:
        no("XTRA.CAT holds three records and the Wire counts %d - wr_catck "
           "refused it? The second is %d bytes, past WIRE_ARCMAX, which only "
           "WXC_BIG allows, and the third %d, past WIRE_BIGMAX, which only "
           "WXC_HUGE allows (wr_arcmaxh)" % (xcn(), hugelen, vlen))
    if shown() != NREC + 5:
        no("with XTRA open the list shows %d and should show %d"
           % (shown(), NREC + 5))
    claim = u16(b("wr_cseg", 4), 2)
    if claim and claims(m).get(claim, (0, 0))[1] == 0:
        no("XTRA's claim %04X is not declared movable (MC_RLOC = 0)" % claim)

    # --- a record out of XTRA, run ------------------------------------------
    # rows now: H(XTRA) 0, XHELLO 1, HUGE 2, VCLIP 3, H(FUTURE) 4, then
    # catalog.bin's
    if not click_row(1, 0x0100):
        no("clicking XHELLO's row left wr_sel = %04X" % w("wr_sel"))
        return
    settled()
    if b("wr_grey")[0] & 1:
        no("Load Program is greyed on XHELLO (wr_grey = %d)"
           % b("wr_grey")[0])
    before = dispcp.win_list(m, S)
    n3 = len(srv.asked)
    press("wr_ra")
    os88qemu.pace(m, 0.5)
    os88qemu.acted(m, lambda: (b("wr_job")[0] == 0
                               and b("wr_state")[0] in (WS_DONE, WS_FAIL)),
                   secs=30, what="XHELLO's Load Program")
    os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(before),
                   secs=15, what="XHELLO's window")
    os88qemu.ui_done(m, S, cap=1.0)
    shot("20-loaded")
    after = dispcp.win_list(m, S)
    ttl = win_title(m, after[-1]) if len(after) > len(before) else None
    got = asked_since(n3)
    say("XHELLO Load: window %r, the status cell says %r, asked %r"
        % (ttl, cell(), got))
    if "GET /wire/pkg/XHELLO.O88 HTTP/1.0" not in got:
        no("Load Program on XHELLO never asked for /wire/pkg/XHELLO.O88 - a "
           "record out of an extra catalog is fetched from /wire/pkg/ like "
           "any other")
    if (ttl or "").upper() != "HELLO":
        no("Load Program on XHELLO opened %r and should open HELLO (the "
           "status cell says %r)" % (ttl, cell()))

    # --- ...and the one no catalog.bin may carry, added to B: --------------
    # HUGE.WPK is past WIRE_ARCMAX: XTRA's entry carries WXC_BIG, so
    # wr_aentck bounds it by WIRE_BIGMAX (wr_abmax). Its bytes are compared
    # on the host after `quit`, with the other trees
    if not click_row(2, 0x0101):
        no("clicking HUGE's row left wr_sel = %04X" % w("wr_sel"))
        return
    settled()
    say("HUGE: wr_grey = %d, %d bytes on the wire" % (b("wr_grey")[0],
                                                      hugelen))
    if b("wr_grey")[0] & 2:
        no("Add to Disk is greyed on HUGE (wr_grey = %d)" % b("wr_grey")[0])
    if not save_to_b("20-huge", dispcp.win_list(m, S)):
        no("HUGE's chain ended in WS_FAIL: wr_msg = %04X - wr_s_badarc is "
           "the reader bounding an archive of %d bytes by WIRE_ARCMAX where "
           "its catalog's WXC_BIG says WIRE_BIGMAX (wr_arcmaxh, wr_aentck)"
           % (w("wr_msg"), hugelen))

    # --- ...and one past WIRE_BIGMAX: listed, sized, never run from RAM ----
    # (SPEC.md 92.16.9). Its row's size is a K figure past 65,535K, which
    # the screenshot shows; Load Program is greyed on it whatever RAM disk
    # this machine has, and says the disk reason, not the XMS one
    if not click_row(3, 0x0102):
        no("clicking VCLIP's row left wr_sel = %04X" % w("wr_sel"))
        return
    settled()
    shot("20-video")
    grey = b("wr_grey")[0]
    n4 = len(srv.asked)
    press("wr_ra")
    os88qemu.ui_done(m, S, cap=1.0)
    shot("20-videoload")
    say("VCLIP: wr_grey = %d, %d bytes, Load says %r, asked %r"
        % (grey, vlen, cell(), asked_since(n4)))
    if not grey & 1:
        no("Load Program is NOT greyed on a %d-byte stream: wr_may must "
           "refuse it past 16MB, which no RAM disk is asked for (92.16.9) - "
           "wr_grey = %d" % (vlen, grey))
    if grey & 2:
        no("Add to Disk is greyed on VCLIP (wr_grey = %d), and it is the "
           "one way to have it" % grey)
    if cell() != b"Needs its files on a disk - use Add to Disk":
        no("Load Program on VCLIP says %r and must say wr_r_disk's reason "
           "(92.16.9)" % cell())
    if len(srv.asked) != n4:
        no("the greyed Load Program on VCLIP fetched %r" % asked_since(n4))

    # --- the index goes away again: so do the headings ---------------------
    del srv.files["/wire/wire.idx"]
    raise_wire()
    refresh()
    os88qemu.ui_done(m, S, cap=1.0)
    say("index 404 again: wr_xn = %d, the list shows %d, XTRA's claim %04X"
        % (w("wr_xn"), shown(), u16(b("wr_cseg", 4), 2)))
    if w("wr_xn") or shown() != NREC:
        no("a Refresh whose index is a 404 left wr_xn = %d and %d rows - the "
           "extra catalogs are given back with the old index (SPEC.md "
           "92.16.4) and catalog.bin's %d rows are the list"
           % (w("wr_xn"), shown(), NREC))
    if u16(b("wr_cseg", 4), 2):
        no("XTRA's claim %04X is still held after a Refresh dropped it"
           % u16(b("wr_cseg", 4), 2))


def have_pkg_run():
    """Has the kernel half landed? The SDK is the one place that says so."""
    src = open(os.path.join(ROOT, "apps", "os88api.inc")).read()
    return "%define OSAPI_PKG_START" in src


if __name__ == "__main__":
    sys.exit(main())
