#!/usr/bin/env python3
"""File > Compress, and the machine's stream against the host's, BYTE FOR BYTE.

docs/plans/O88-COMPRESSION-PLAN.md wave 6; SPEC.md 20.15 is the module and 22.22 the
verb. `os88lz.lzb_compress_machine` is a mirror of `kernel/compress.inc`
statement for statement rather than a model of its output, so the assertion
here is equality of the whole file - the 'CZ' header and every byte of the
stream - and not a ratio or a round trip.

THAT DISTINCTION IS THE ROW'S VALUE. A round-trip test passes on any encoder
that emits a decodable stream, which is every parse anybody could write; it
would have said nothing about the two bugs the first draft of the module had
(a lookahead that poisoned the slot it had just read, and a write bound tested
once a symbol rather than once a pass). Equality with a reference implementation
fails on the first byte that differs and says where.

Four subjects, and each is a different half of the verb:

  PLAIN.TXT   a plain file: read, compress, write. The result must be exactly
              'CZ' + LZB + the machine model's stream
  PACKED.TXT  the SAME bytes already wrapped LZ4 - what a shipped floppy
              carries. dskw_read_x hands back the unpacked bytes, so LZ4 -> LZB
              is the same code path and the result must be the same file
  RECORDER.O88  a PACKAGE (SPEC.md 22.22.1), which is not a 'CZ' file at all: the
              clear prefix stays in front, flags bits 3 and 4 go on, and the
              expected bytes come from os88pkg.compress_image with the machine
              encoder passed in - so the refusals, the prefix and the in-place
              arithmetic are stated ONCE and this test carries no copy of them.
              **And then it is double-clicked**, because the only thing that
              proves a package is still a package is the machine's own loader
              running it. The subject is pkg_fixture()'s pick - the first
              of PKG_CANDIDATES the HOST compresses, RECORDER.O88 today; it
              was CALC.O88 until Calculator grew past the in-place layout
  TELNET.O88  ...one the BUILD already compressed: refused, and untouched
  (again)     PLAIN.TXT once it is LZB: refused as already compressed, and the
              file untouched

...and then UNCOMPRESS (SPEC.md 22.23), where a ROUND TRIP is the strongest
assertion available rather than the weakest one: PLAIN.TXT and the package both
went in as bytes this run knows exactly, so coming back byte for byte is a
statement about the pair that no ratio could make. The package is then opened
again, because the only thing that proves a package is a package is the
machine's loader running it - and the last leg picks Uncompress off the
RIGHT-CLICK menu instead of the bar, `fm_cxi_file`/`fm_cxc_file` being a
parallel pair of arrays that can be one item out and look perfectly right.

...and one thing that is not about the verb at all. **COPY/PASTE MUST NOT
EXPAND** (SPEC.md 20.14.3): the file manager's copy engine reads raw clusters
and takes its size from `dskw_stat`, so it moves a compressed file as it sits
and `dskw_czstamp` re-derives the hint at the other end - which nothing in the
tree asserted until this row did. The installer had the same job and got it
wrong (SPEC.md 52.10.13); `tests/instdeep.py` is that half.

The disk is read back with os88flush rather than by asking os8088 - the writer
and the reader here are one FAT12 implementation, so the one bug a write can
have that matters is the one that cannot be seen from inside (docs/FIELD-NOTES.md
4's rule).

`--glyph` IS A SECOND ROW (`lzglyph`), and its subject is the CLEAR PREFIX.
A package's prefix is the header, the icon, the association block and - when
flags bit 5 says so - the 16-byte DOCUMENT GLYPH (SPEC.md 54.3.2), and
Compress and Uncompress must agree on it to the byte: the stream starts where
the prefix ends. The package above has no glyph (flags 0x09), so the main row
cannot reach the glyph rung of the ladder at all. DOS.O88 is the shipped
package that has one with no parts (flags 0x2B), and it goes on a scratch B:
EXACTLY AS THE BUILD SHIPS IT - LZ4, which is what a user has - and is taken
round the whole loop:

  unz    Uncompress the shipped file: the result must be
         os88pkg.image_unwrap() of it, byte for byte, and say `Uncompressed`
  run1   ...and it must LAUNCH: a window opens, and is closed again
  cz     Compress it: byte for byte what pkg_want() says - LZB, the same
         prefix, flags bits 3 and 4
  unz2   Uncompress that: the image again
  run2   ...and it launches again

VIDEO.O88 WAS THE SECOND SUBJECT until it gained PARTS (its block decoder,
flags 0x2F), and a parted package is one neither verb takes: cmz_pkg refuses
it at Compress, and at Uncompress the stream does not end at the file's end
(SPEC.md 20.13.8's link word, which only the loader reads) so it does not
decode. Neither is a defect - Compress of a parted image is os88pkg's
fixed-point loop, which is host-side only - but a verb that WROTE something
there would write the image without its parts, so it stays on the row for
that: both verbs must answer `Cannot ...`, the file must be byte-identical to
what shipped, and it must still launch. pkg_want is never asked about it,
os88pkg.compress_image refusing a parted image by design.

RED (docs/WRITING-TESTS.md 1). `cmz_cpre` is the ONE ladder both verbs ask
(kernel/compress.inc, which rides in DISKOPS.DRV), and Uncompress once carried a
copy of it that stopped at the association block. To put that back: in a copy
of the tree, give Uncompress's call site (the one under `.rplain`, beside the
comment naming DOS.O88 and VIDEO.O88) `and al, 0xDF` in front of its `call
cmz_cpre`, so that one ask sees no glyph bit; `make os8088-360.img` there, and
run `python3 <copy>/tests/lzcomp.py --glyph` FROM that tree, so the kernel, the
module and the symbol map all agree. DOS.O88 then answers `Cannot expand
this one` at `unz` with the file left as it was, `cz` answers `Already
compressed` over the same LZ4 file, and `unz2` fails as `unz` did - three byte
legs red (six, measured, while VIDEO.O88 was a second unparted subject). The
launch legs stay GREEN, and must: the file is left exactly as it shipped,
which runs; so do VIDEO.O88's refusal legs, which never reach cmz_cpre.
Measured: 34s red, 63s green with two subjects; 57s green with DOS.O88 and
VIDEO.O88's refusals.
"""
import argparse
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
import os88flush                                       # noqa: E402
import os88lz                                          # noqa: E402
import os88pkg                                         # noqa: E402
import os88build                                       # noqa: E402
import os88marty                                       # noqa: E402
import os88ui                                          # noqa: E402
import os88mouse                                       # noqa: E402
import os88sym                                         # noqa: E402
import dispcp                                          # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, MB_ENTSZ      # noqa: E402

S = os88sym.linear
HERE = os.path.dirname(os.path.abspath(__file__))
MACHINE = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla"}

MB_XL = 6                       # menu.inc's bar entry: the cell's left edge
_EQU = os88sym.equates()        # the kernel's own constants, so an item that
FM_ICOMP = _EQU["FM_ICOMP"]     # moves moves here too (SPEC.md 22.22/22.23)
FM_IUNCOMP = _EQU["FM_IUNCOMP"]
CX_IUNCOMP = 6                  # fm_cxi_file's seventh item: Open, Cut, Copy,
                                # Rename, Delete, Compress, Uncompress
TOAST_MAX = 24


def say(*a):
    print(*a, flush=True)


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


_UI = {}


def menu_pick(m, mo, cell, item):
    """Drop menu-bar cell `cell` and pick item `item`, CONFIRMED.

    **IT WAS FOUR NUMBERS AND A DRAG**, and that is what made this row
    intermittent. A menu cannot be opened with a click - `menu_track` draws
    the pull-down and then polls a LEVEL - so the gesture is press, move,
    release, and a release over the wrong item activates it while a release
    over no item activates nothing. Neither says anything afterwards: the
    verb simply never runs, and this row reports `nothing was said in 30
    guest seconds` about a machine that was never asked.

    That is how it failed a four-lane soak on `PACKED.TXT`, and it reproduces
    1 in 4 with four copies of this row at once - `lz4tolzb BAD ''`, an EMPTY
    toast, on a file still 6,945 bytes.

    `os88ui.UI.menu_pick` is the same gesture with the two confirmations in
    the middle of it, both off the guest's own tables: `menu_y1` that the
    pull-down is on the screen after the press, and `menu_sel` that the item
    we meant is the highlighted one BEFORE the release. A slow box cannot
    then release into a menu that has not been drawn yet, and a mis-aimed
    pick raises here instead of running the wrong command somewhere else.

    The signature is unchanged because ten call sites use it; what changes is
    that the coordinates come from the library that resolves them by name
    (CLAUDE.md, Testing: start at tools/os88ui.py, not at the mouse).
    """
    ui = _UI.get(id(m))
    if ui is None:
        ui = _UI[id(m)] = os88ui.UI(m, mouse=mo, sym=S)
    ui.menu_pick(cell, item)



def close_new(m, mo, before):
    """CLOSE what a "does it still run" leg opened, the moment it has said so.

    The subject is the first of PKG_CANDIDATES the host compresses, and one
    of them is TIMER.O88 - a stopwatch that STARTS when it opens (SPEC.md
    111) and redraws its digits every guest second. Left on the glass it
    makes every later `settle` a race between three captures and the next
    second, won or lost on how much guest time the HOST spends between two
    looks: Bochs's pace leaves the guest running while the harness reads
    the screen, so a loaded box loses it. `mega-lzcomp` did, in a soak: leg
    4's settle saw the digits change for 300 guest seconds, the saver came
    up, and the row failed naming the saver. A window that is not this
    row's subject any more has no business animating under its waits - so
    each one is closed through os88ui (a confirmed close, off the guest's
    own tables), and the later legs see the screen the earlier ones did."""
    ui = _UI.get(id(m))
    if ui is None:
        ui = _UI[id(m)] = os88ui.UI(m, mouse=mo, sym=S)
    for slot in [s for s in dispcp.win_list(m, S) if s not in before]:
        ui.close(slot)


def toast(m):
    """What the last verdict said. Empty when nothing is up."""
    raw = m.read(S("toast_buf"), TOAST_MAX + 1)
    return raw.split(b"\0")[0].decode("latin-1")


BUSY = "Compressing"            # the toast Compress raises FIRST and leaves up
                                # for the whole operation (SPEC.md 22.22.6) -
                                # which is not the verdict this waits for


def verdict(m):
    """The toast, unless it is only Compress saying it has started."""
    t = toast(m)
    return "" if t.startswith(BUSY) else t


def cz(body, u):
    """The 'CZ' container the verb must write (SPEC.md 20.14)."""
    return (b"CZ" + bytes([os88lz.LZB, 0])
            + u.to_bytes(4, "little") + body)


def stage(d, name, data):
    """One staged file, written only when its bytes CHANGE.

    os88disk names a file by its BASENAME, so the staging directory is what
    gives PACKED.TXT its name - and rewriting it every run would defeat
    scratch_disk's mtime test and rebuild the image forty times for nothing.
    """
    path = os.path.join(d, name)
    try:
        same = open(path, "rb").read() == data
    except OSError:
        same = False
    if not same:
        open(path, "wb").write(data)
    return path


def pkg_want(image, strict=True):
    """What the verb must write over an UNCOMPRESSED package.

    os88pkg.compress_image with the machine's encoder passed in: the clear
    prefix, the flag bits, the "did it get smaller" test and the in-place
    layout arithmetic are all that function's, so this test states none of
    them (SPEC.md 22.22.1). None back means the host would refuse it too,
    which makes the fixture the wrong one rather than the machine wrong.
    """
    image = bytearray(image)
    img = int.from_bytes(image[8:10], "little")
    bss = int.from_bytes(image[10:12], "little")
    out = os88pkg.compress_image(bytearray(image), img, bss, image[3], "lzb",
                                 soft=True,
                                 packer=os88lz.lzb_compress_machine)
    if out is None and not strict:
        return None
    if out is None:
        sys.exit("lzcomp: the host refuses to compress the package fixture, "
                 "so there is nothing for the machine to be compared against")
    return bytes(out)


PKG_CANDIDATES = ("RECORDER.O88", "TIMER.O88", "MINES.O88")
PKG_FLAGS = 0x01                # an icon and nothing else in the clear prefix:
                                # no association block, no glyph (lzglyph's
                                # subject), no parts (refused by both verbs),
                                # no Sticky card - 96 bytes clear, which is the
                                # off-granule body kern_mega's leg is about


def pkg_fixture():
    """The uncompressed PACKAGE subject: the first candidate whose image the
    HOST compresses, as (disk name, image).

    IT WAS CALC.O88, AND THE ROW WENT RED FOR A REASON THAT WAS NOT THE
    MACHINE'S. Calculator grew until os88pkg.compress_image refused it at the
    in-place layout check (LZB saved 519 bytes and the layout wanted 5,125 of
    a 5,120-byte region), and pkg_want rightly stops when the host refuses -
    there is then nothing to compare the machine against. A fixed name
    makes the row a hostage to one package's size; so the subject is chosen
    here, out of a short list of small shipped packages with the property
    the legs rely on (PKG_FLAGS, and a window that opens with nothing else
    attached), and the row stops loudly when none of them qualifies rather
    than quietly testing a refusal.

    RED with RECORDER.O88 (2026-11-11): byte 200 of pwant flipped, and both
    `lzcomp` and `mega-lzcomp` fail `package` at byte 200 and nowhere else;
    put back, both are green (52s on MartyPC, 193s on Bochs).
    """
    tried = []
    for name in PKG_CANDIDATES:
        path = os88build.at("build/%s" % name.lower())
        if not os.path.exists(path):
            tried.append("%s missing" % name)
            continue
        image = os88pkg.image_unwrap(open(path, "rb").read())
        if image[3] != PKG_FLAGS or len(image) != u16(image, 8):
            tried.append("%s flags %#x" % (name, image[3]))
            continue
        if pkg_want(image, strict=False) is None:
            tried.append("%s refused by the host" % name)
            continue
        return name, image
    sys.exit("lzcomp: no package fixture the host compresses (%s) - the "
             "package legs would compare the machine against nothing"
             % ", ".join(tried))


def build_disk(path):
    plain = open(os.path.join(HERE, "lzcomp", "plain.txt"), "rb").read()
    packed, did = os88lz.cz_wrap(plain, os88lz.LZ4)
    if not did:
        sys.exit("lzcomp: the fixture does not compress under LZ4 - PACKED.TXT "
                 "would be the plain file and the LZ4 -> LZB leg would test "
                 "nothing")
    # The shipped .o88 files are LZ4 by default (PKGZ), so the package fixture
    # is the IMAGE back out of one - what nasm emitted, which is what an
    # uncompressed package on somebody's disk looks like.
    # `at` on both, because under a frozen run the shipped packages are in
    # the run's own tree and not in build/ (docs/plans/SOAK-PARALLEL.md 14.2) -
    # and these two ARE the fixture, so reading them out of a directory
    # somebody may be building in is a torn fixture rather than a missing one.
    name, pkg = pkg_fixture()
    telnet = open(os88build.at("build/telnet.o88"), "rb").read()
    if len(telnet) >= int.from_bytes(telnet[8:10], "little"):
        sys.exit("lzcomp: build/telnet.o88 is not compressed, so the "
                 "'already compressed' package leg would test nothing - "
                 "this needs a default (PKGZ=lz4) build")
    d = os.path.join(os.path.dirname(path), "lzcomp")
    os.makedirs(d, exist_ok=True)
    sub = os.path.join(d, "sub")
    os.makedirs(sub, exist_ok=True)
    return os88marty.scratch_disk(
        path,
        stage(d, "PLAIN.TXT", plain),
        stage(d, "PACKED.TXT", packed),
        stage(d, name, pkg),
        stage(d, "TELNET.O88", telnet),
        "SUB:" + stage(sub, "RAWCOPY.TXT", packed),
        size=360), plain, packed, name, pkg, telnet


def compress(m, mo, wx, wy, name, fails, quiet=30, item=FM_ICOMP):
    """Select `name`, pick File > Compress, and wait for the verb to finish.

    THE WAIT IS ON THE TOAST and not on a fixed sleep: the pack is seconds of
    8088 at ~1,600 cycles a byte and the disk write is more, and a sleep long
    enough for the slowest subject is dead time on every other row. Every exit
    from the verb says something (SPEC.md 22.22.1), including the refusals, so
    a toast IS the completion signal.

    ...AND THE BUDGET IS THE GUEST'S CLOCK. `quiet` counts GUEST seconds, so
    what the verb is allowed is the same on a loaded box as an idle one -
    which for this row is the difference between a slow subject finishing and
    a row that reports "nothing was said" about a machine that was simply
    given a third less CPU (docs/plans/SOAK-PARALLEL.md 1).
    """
    # **THE PREVIOUS VERB HAS ONLY JUST STOPPED**, and this used to read the
    # listing and click a row without asking. The call before this one ended
    # the moment its toast APPEARED - which is before the toast is taken down
    # and before the window has finished re-listing a file whose size just
    # changed - so `row_of` could be read off a stale listing and the click
    # could land on a toast rather than on a row. Neither says anything: the
    # verb runs on the wrong selection or not at all, and the wait below
    # reports `nothing was said` about a machine nobody asked.
    #
    # `settle` is the right wait because the question is STILLNESS and not a
    # duration - a fixed pause is either waste or a lie at some guest speed,
    # which is the same lesson as os88mouse's `_sep`. Measured: this row went
    # from 3 failures in 4 with four copies at once to 4 of 4 green.
    os88marty.settle(m)
    if getattr(m, "bochs", False):
        # kern_mega's glass is 640x480, where the Calculator legs 3a and 7a
        # open lands OVER the Disk window's rows: a row click then raises
        # the Calculator, and File > Compress ran on the selection the Disk
        # window still held - leg 4 compressed CALC.O88 a second time and
        # reported it as TELNET's verdict. The Disk window's title bar is
        # clear of it: raise the window first
        mo.click(wx + 60, wy + 9)
        os88marty.settle(m)
    m.write(S("toast_buf"), b"\0")          # ...so the previous verdict cannot
    row = dispcp.row_of(m, S, name)         # be read as this one's
    # ...AND row_of IS AN ENTRY, NOT A ROW ON THE GLASS. Once the Calculator
    # has opened over the Disk window the list is scrolled by one, and this
    # used to click the entry's index as a screen row: leg 4 compressed
    # CALC.O88 (which happened to be packed already, so it read as a pass)
    # and leg 5 compressed RAWCOPY.TXT. Folders-first (SPEC.md 19.4) put SUB
    # at the top and made it reachable. scroll_to brings the entry into view
    # and answers its VISIBLE row.
    row = dispcp.scroll_to(m, mo, S, os88marty.settle, wx, wy, row)
    x, y = dispcp.row_xy(m, S, wx, wy, row)
    # **AND THE PREVIOUS CALL ALSO CLICKED IN THIS WINDOW.** Two selections
    # inside the kernel's double-click window are a DOUBLE-CLICK, which opens
    # the file instead of selecting it - after which the menu bar belongs to
    # whatever opened and `File > Compress` is a different menu's item. The
    # verb never runs, nothing is said, and this row reports `nothing was said
    # in 30 guest seconds` about a machine nobody asked.
    #
    # Load sensitive in the usual direction: the gap between the two clicks is
    # a fixed amount of HOST work, so on a busy box it is less GUEST time and
    # falls inside the window more often. Four of this row at once failed 3 in
    # 4 on `PACKED.TXT` and `CALC.O88` - different files each time, which is
    # what says it is the gesture and not the subject. Everything that DID
    # complete took 2 to 14 guest seconds of its 8 or 30, so the budget was
    # never the question.
    #
    # `os88mouse.Mouse._sep` is where that is fixed - the separation is taken
    # on the guest's own tick, once, for every verb in the module - so this
    # call site has nothing to add.
    mo.click(x, y)
    os88marty.settle(m)
    menu_pick(m, mo, 1, item)               # cell 0 is the chip, 1 is File
    c0 = int(m.status()["cycles"])
    try:
        os88marty.until(m, lambda mm: verdict(mm),
                        "File > %s on %s to say something"
                        % ("Uncompress" if item == FM_IUNCOMP else "Compress",
                           name),
                        poll=0.1, guest=float(quiet))
        if os.environ.get("LZCOMP_TIME"):
            say("   [%s took %.1f guest s of %d]"
                % (name, (int(m.status()["cycles"]) - c0) / 4772727.0, quiet))
        t = verdict(m)
        # **THE VERDICT IS NOT THE END OF THE VERB.** The module says its
        # ratio (cmz_pct) and returns, and only THEN does fm_c_compress
        # re-list the folder (fmv_bcast) - a mount that writes straight into
        # the acting window's own cache, entry by entry as the directory is
        # scanned (dsk_put_dir), with FS_N still the old count and
        # dsk_sortdir after. So for that whole re-list the listing is the new
        # scan laid over the old sorted list. The base's 1-in-4 failure is
        # exactly ONE entry in: the scan puts the folder first, so slot 0's
        # CALC.O88 becomes SUB and the rest is still the old list - "'CALC.O88'
        # is not in this folder. It holds ['SUB', ..., 'SUB', 'TELNET.O88']",
        # which step 3a's open_named read the moment the toast was up.
        # Reproduced on demand by stopping at the second dsk_put_dir after the
        # toast (`ui_idle` is False at the verdict): the same message, word
        # for word. The machine is right - it paints after the sort - and the
        # wait is the row's.
        os88marty.ui_done(m, "File > %s on %s to re-list the folder"
                          % ("Uncompress" if item == FM_IUNCOMP
                             else "Compress", name))
        return t
    except os88marty.MartyError:
        pass
    fails.append("%s: nothing was said in %d guest seconds - the verb never "
                 "finished, or it returned without a verdict" % (name, quiet))
    return ""


GLYPHS = ("DOS.O88",)                 # the shipped packages whose flags
                                        # carry LD_HF_GLYPH (0x2B) - checked
                                        # in glyph(), so a build that drops
                                        # the glyph from one stops the row
PARTED = ("VIDEO.O88",)                 # ...and the ones that carry it WITH
                                        # PARTS (0x2F): both verbs refuse a
                                        # parted package (cmz_pkg; SPEC.md
                                        # 20.13.8 is os88pkg's alone), so these
                                        # are asked for the REFUSAL and an
                                        # untouched file, and launched after
                                        # rather than quietly testing the
                                        # ladder's other rungs
LD_HF_GLYPH, LD_HF_LZ = 0x20, 0x08


def first_diff(a, b):
    return next((k for k in range(min(len(a), len(b))) if a[k] != b[k]),
                min(len(a), len(b)))


def launches(ui, wx, wy, name, tag, fails):
    """Double-click `name` and require a window; then close it, so the Disk
    window is the one the next leg's row click lands in.

    `os88ui.open` reads the entry's TYPE first, waits for the window a
    package opens and RAISES with `ld_status`'s refusal in words when none
    comes - which is the diagnosis this leg wants when the bytes are wrong:
    SPEC.md 21's header checks are what a bad expansion trips."""
    named = next((w for w in os88ui.geom.windows(ui.m, S)
                  if (w.x, w.y) == (wx, wy) and w.visible), None)
    try:
        w = ui.open(name, expect="window", win=named)
    except os88ui.UIError as e:
        say("  %-10s BAD  %s opened no window" % (tag, name))
        fails.append("%s: %s opened no window - %s" % (tag, name, e))
        return
    say("  %-10s ok   %s opened %r" % (tag, name, w.title))
    try:
        ui.close(w)
    except os88ui.UIError as e:
        fails.append("%s: %s's window would not close - %s" % (tag, name, e))


def glyph(a):
    """The `lzglyph` row: Uncompress, launch, Compress, Uncompress, launch,
    on both shipped flags-0x2B packages (the docstring's last section)."""
    ship = {n: open(os88build.at("build/%s" % n.lower()), "rb").read()
            for n in GLYPHS + PARTED}
    for n in GLYPHS + PARTED:
        want_flags = LD_HF_GLYPH | LD_HF_LZ
        parts = 4 if n in PARTED else 0
        if ship[n][3] & (want_flags | 4) != want_flags | parts:
            sys.exit("lzglyph: build/%s has flags %#x - it must carry the "
                     "document glyph (0x20) AND be compressed (0x08), %s "
                     "parts (0x04), or the leg it is here for tests nothing"
                     % (n.lower(), ship[n][3],
                        "WITH" if parts else "WITHOUT"))
    image = {n: os88pkg.image_unwrap(f) for n, f in ship.items()}
    want = {n: pkg_want(image[n]) for n in GLYPHS}
    for n in GLYPHS:
        say("lzglyph: %s shipped %d bytes (flags %#x), image %d, clear prefix "
            "%d, LZB re-pack expected %d"
            % (n, len(ship[n]), ship[n][3], len(image[n]),
               os88pkg.clear_prefix(image[n][3]), len(want[n])))

    fails = []
    work = tempfile.mkdtemp(prefix="lzglyph-")     # per-run: this row WRITES
    try:                                           # its disk (main's reason)
        disk = os88marty.scratch_disk(
            os.path.join(work, "b.img"),
            *[stage(work, n, ship[n]) for n in GLYPHS + PARTED], size=360)
        with os88ui.boot(os88build.at("build/os8088-360.img"), apps=disk,
                         machine=MACHINE[a.adapter], verbose=False) as ui:
            m, mo = ui.m, ui.mo
            _UI[id(m)] = ui
            fl = os88flush.Flush(marty=m)
            bw = ui.open_drive("B")
            wx, wy = bw.x, bw.y
            for n in GLYPHS:
                tag = n.split(".")[0].lower()

                def leg(sub, item, quiet, expect, said):
                    t = compress(m, mo, wx, wy, n, fails, quiet=quiet,
                                 item=item)
                    got = fl.volume(1).read(n)
                    ok = t.startswith(said) and got == expect
                    say("  %-10s %s  %r (%d bytes, wanted %d%s)"
                        % (tag + "-" + sub, "ok " if ok else "BAD", t,
                           len(got), len(expect), "" if ok else
                           ", first difference at %d" % first_diff(got,
                                                                   expect)))
                    if not ok:
                        fails.append(
                            "%s %s: %r and %d bytes against %d, first "
                            "difference at byte %d - the clear prefix is %d "
                            "bytes and the glyph block is its last 16"
                            % (n, sub, t, len(got), len(expect),
                               first_diff(got, expect),
                               os88pkg.clear_prefix(image[n][3])))

                leg("unz", FM_IUNCOMP, 120, image[n], "Uncompressed")
                launches(ui, wx, wy, n, tag + "-run1", fails)
                leg("cz", FM_ICOMP, 180, want[n], "")
                leg("unz2", FM_IUNCOMP, 120, image[n], "Uncompressed")
                launches(ui, wx, wy, n, tag + "-run2", fails)
            for n in PARTED:
                tag = n.split(".")[0].lower()
                for sub, item, quiet, said in (
                        ("unz", FM_IUNCOMP, 120, "Cannot expand"),
                        ("cz", FM_ICOMP, 120, "Cannot compress")):
                    t = compress(m, mo, wx, wy, n, fails, quiet=quiet,
                                 item=item)
                    got = fl.volume(1).read(n)
                    ok = t.startswith(said) and got == ship[n]
                    say("  %-10s %s  %r (%d bytes, shipped %d - a refusal "
                        "and the file untouched)"
                        % (tag + "-" + sub, "ok " if ok else "BAD", t,
                           len(got), len(ship[n])))
                    if not ok:
                        fails.append(
                            "%s %s: %r and %d bytes against the shipped %d "
                            "- a parted package must be REFUSED and left "
                            "exactly as it was, or its parts are lost"
                            % (n, sub, t, len(got), len(ship[n])))
                launches(ui, wx, wy, n, tag + "-run", fails)
            rc, why = fl.verify(1)
            say("  fsck       %s  %s" % ("ok " if rc == 0 else "BAD", why))
            if rc:
                fails.append("B: does not fsck clean: %s" % why)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for f in fails:
        say("  FAIL: " + f)
    say("lzglyph: %s" % ("FAILED" if fails else "ok"))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="cga", choices=sorted(MACHINE))
    ap.add_argument("--glyph", action="store_true",
                    help="the lzglyph row: Uncompress/Compress round trips "
                         "on the shipped flags-0x2B packages")
    a = ap.parse_args()
    if a.glyph:
        return glyph(a)

    for f in ("build/os8088-360.img", "build/hello.o88"):
        if not os.path.exists(os88build.at(f)):
            sys.exit("lzcomp: %s is missing - run `make` first" % f)

    # **A ROW THAT WRITES ITS DISK MAY NOT SHARE A CACHED ONE.**
    # `scratch_disk` keeps an image and rebuilds it only when an INPUT moves,
    # which is sound for a row that READS: the image is a pure function of
    # its inputs. This row COMPRESSES files on it, so what it leaves behind
    # is not what it was given - and the next run with the same inputs gets
    # the MUTATED one, where PACKED.TXT is already LZB and the verb under
    # test answers `Already compressed` instead of doing the work.
    #
    # That is a false green, and it hid this row's real failure completely:
    # it failed a soak on `PACKED.TXT: nothing was said in 30 guest seconds`
    # and every re-run afterwards passed - not because the failure was
    # contention, but because the re-runs never attempted the step that
    # failed. Deleting the image by hand made it fail again on demand
    # (docs/WRITING-TESTS.md 1: a green row that tests nothing is worse than
    # no row).
    #
    # Per-run and removed on the way out, so two of this row at once do not
    # meet either.
    img = tempfile.gettempdir() + "/lzcomp360-%d.img" % os.getpid()
    disk, plain, packed, pname, pkg, telnet = build_disk(img)
    want = cz(os88lz.lzb_compress_machine(plain), len(plain))
    pwant = pkg_want(pkg)
    say("lzcomp: %d bytes of prose -> %d expected (%.1f%%), LZ4 on the disk "
        "is %d" % (len(plain), len(want), 100.0 * len(want) / len(plain),
                   len(packed)))
    say("lzcomp: %s %d -> %d expected (%.1f%%), %d bytes clear"
        % (pname, len(pkg), len(pwant), 100.0 * len(pwant) / len(pkg),
           os88pkg.clear_prefix(pkg[3])))
    fails = []

    with os88marty.launch(os88build.at("build/os8088-360.img"),
                          apps=disk, machine=MACHINE[a.adapter]) as m:
        os88marty.settle(m, gate=os88marty.desktop_up)
        # THE SAVER IS NOT THIS ROW'S SUBJECT, and a run long in guest time
        # (Bochs, kern_mega) can reach its five idle minutes inside one wait
        # - after which nothing settles (os88marty.no_saver)
        os88marty.no_saver(m)
        mo = os88mouse.Mouse(marty=m)
        fl = os88flush.Flush(marty=m)

        dispcp.open_drive(m, mo, S, os88marty.settle, "B")
        wins = dispcp.win_list(m, S)
        if not wins:
            sys.exit("lzcomp: no Disk window after double-clicking B:")
        wx, wy = dispcp.win_rect(m, S, wins[-1])[:2]

        # --- 0. COPY/PASTE MOVES A COMPRESSED FILE AS IT SITS ---------------
        # Before anything is modified, and it is not the verb's: the copy
        # engine reads raw clusters (dsk_read_chain) and sizes itself from
        # dskw_stat's RAW answer, so a compressed file crosses whole and
        # dskw_czstamp re-derives the hint from the bytes at the other end.
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, "SUB")
        row = dispcp.row_of(m, S, "RAWCOPY.TXT")
        rx, ry = dispcp.row_xy(m, S, wx, wy, row)
        mo.click(rx, ry)
        os88marty.settle(m)
        menu_pick(m, mo, 2, 1)                  # Edit > Copy
        os88marty.settle(m)
        menu_pick(m, mo, 3, 3)                  # Nav > Up One Folder
        os88marty.settle(m)
        menu_pick(m, mo, 2, 2)                  # Edit > Paste
        # ...and the LISTING is what says the paste landed - the file
        # appearing in the folder, on the guest's clock.
        try:
            os88marty.until(
                m, lambda mm: any(n == "RAWCOPY.TXT"
                                  for n, _ in dispcp.listing(mm, S)),
                "the pasted RAWCOPY.TXT to appear", poll=0.2, guest=40.0)
        except os88marty.MartyError:
            pass
        got = fl.volume(1).read("RAWCOPY.TXT")
        ok = got == packed
        say("  copypaste  %s  (%d bytes, the source is %d, expanded is %d)"
            % ("ok " if ok else "BAD", len(got), len(packed), len(plain)))
        if not ok:
            fails.append("RAWCOPY.TXT came out of Copy/Paste at %d bytes and "
                         "the source is %d - a copy that EXPANDS is a copy "
                         "that used the transparent read (SPEC.md 20.14.3)"
                         % (len(got), len(packed)))

        # --- 1. a plain file ------------------------------------------------
        t = compress(m, mo, wx, wy, "PLAIN.TXT", fails)
        got = fl.volume(1).read("PLAIN.TXT")
        ok = got == want
        say("  plain      %s  %r  (%d bytes, wanted %d)"
            % ("ok " if ok else "BAD", t, len(got), len(want)))
        if not ok:
            i = next((k for k in range(min(len(got), len(want)))
                      if got[k] != want[k]), min(len(got), len(want)))
            fails.append("PLAIN.TXT: the machine's file and "
                         "lzb_compress_machine's first differ at byte %d "
                         "(%d bytes against %d)" % (i, len(got), len(want)))

        # --- 2. the SAME bytes, arriving LZ4 --------------------------------
        t = compress(m, mo, wx, wy, "PACKED.TXT", fails)
        got = fl.volume(1).read("PACKED.TXT")
        ok = got == want
        say("  lz4tolzb   %s  %r  (%d bytes, wanted %d)"
            % ("ok " if ok else "BAD", t, len(got), len(want)))
        if not ok:
            fails.append("PACKED.TXT: LZ4 -> LZB did not produce the same "
                         "file as plain -> LZB, and dskw_read_x hands both "
                         "paths the identical bytes (%d against %d)"
                         % (len(got), len(want)))

        # --- 3. a PACKAGE, which is not a 'CZ' file (SPEC.md 22.22.1) -------
        # ...the same bytes on kern_mega in protected mode too: the fixture's
        # clear prefix is 96 bytes (PKG_FLAGS), so its body starts OFF the 128-byte
        # granule the encoder slides by, and the verb refused it there until
        # KERN-MEGA-PLAN 14.116 - every segment it computes is a REAL
        # paragraph aimed through a K scratch (KSEG), which takes any one
        t = compress(m, mo, wx, wy, pname, fails)
        got = fl.volume(1).read(pname)
        ok = got == pwant
        say("  package    %s  %r  (%d bytes, wanted %d)"
            % ("ok " if ok else "BAD", t, len(got), len(pwant)))
        if not ok:
            i = next((k for k in range(min(len(got), len(pwant)))
                      if got[k] != pwant[k]), min(len(got), len(pwant)))
            fails.append("%s: the machine's package and "
                         "os88pkg.compress_image's first differ at byte %d "
                         "(%d bytes against %d) - byte 3 is the flags and "
                         "%d bytes should be clear in front"
                         % (pname, i, len(got), len(pwant),
                            os88pkg.clear_prefix(pkg[3])))

        # --- 3a. ...and it still LOADS, which is the only proof that counts --
        before = dispcp.win_list(m, S)
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, pname)
        try:
            os88marty.until(m,
                            lambda mm: len(dispcp.win_list(mm, S)) > len(before),
                            "the re-compressed %s to open a window" % pname,
                            poll=0.2, guest=30.0)
        except os88marty.MartyError:
            pass
        after = dispcp.win_list(m, S)
        ok = len(after) > len(before)
        say("  runs       %s  (%d windows, was %d)"
            % ("ok " if ok else "BAD", len(after), len(before)))
        close_new(m, mo, before)
        if not ok:
            fails.append("the compressed %s opened no window - "
                         % pname +
                         "ld_check_hdr or ld_expand refused a package this "
                         "machine had just written")

        # --- 4. one the BUILD already compressed ----------------------------
        before = fl.volume(1).read("TELNET.O88")
        t = compress(m, mo, wx, wy, "TELNET.O88", fails, quiet=8)
        after = fl.volume(1).read("TELNET.O88")
        ok = t.startswith("Already") and after == before
        say("  pkgalready %s  %r  (%d bytes, was %d)"
            % ("ok " if ok else "BAD", t, len(after), len(before)))
        if not ok:
            fails.append("TELNET.O88: expected 'Already compressed' and an "
                         "untouched file, got %r and %d bytes of %d"
                         % (t, len(after), len(before)))

        # --- 5. ...and the plain file again, now LZB ------------------------
        t = compress(m, mo, wx, wy, "PLAIN.TXT", fails, quiet=8)
        again = fl.volume(1).read("PLAIN.TXT")
        ok = t.startswith("Already") and again == want
        say("  already    %s  %r  (%d bytes)"
            % ("ok " if ok else "BAD", t, len(again)))
        if not ok:
            fails.append("PLAIN.TXT a second time: expected 'Already "
                         "compressed' and the same file, got %r and %d bytes"
                         % (t, len(again)))

        # --- 6. UNCOMPRESS a 'CZ' file, and it must be the ORIGINAL bytes ---
        # A round trip is a weak assertion about an ENCODER and the strongest
        # available one about this verb: PLAIN.TXT went in as prose, came back
        # as LZB, and has to come back again byte for byte. Anything the pair
        # loses - a length, the last symbol, the eight-byte container left on
        # the front - shows up here and nowhere else.
        t = compress(m, mo, wx, wy, "PLAIN.TXT", fails, item=FM_IUNCOMP)
        back = fl.volume(1).read("PLAIN.TXT")
        ok = t.startswith("Uncompressed") and back == plain
        say("  uncz       %s  %r  (%d bytes, the original is %d)"
            % ("ok " if ok else "BAD", t, len(back), len(plain)))
        if not ok:
            i = next((k for k in range(min(len(back), len(plain)))
                      if back[k] != plain[k]), min(len(back), len(plain)))
            fails.append("PLAIN.TXT did not survive compress -> uncompress: "
                         "%r, %d bytes against %d, first differing byte %d"
                         % (t, len(back), len(plain), i))

        # --- 7. ...and a PACKAGE, which is the other container -------------
        t = compress(m, mo, wx, wy, pname, fails, item=FM_IUNCOMP)
        back = fl.volume(1).read(pname)
        ok = t.startswith("Uncompressed") and back == pkg
        say("  unpkg      %s  %r  (%d bytes, the original is %d)"
            % ("ok " if ok else "BAD", t, len(back), len(pkg)))
        if not ok:
            i = next((k for k in range(min(len(back), len(pkg)))
                      if back[k] != pkg[k]), min(len(back), len(pkg)))
            fails.append("%s did not survive the round trip: %r, %d "
                         "bytes against %d, first differing byte %d - byte 3 "
                         "is the flags, and bits 3 and 4 must be OFF"
                         % (pname, t, len(back), len(pkg), i))

        # --- 7a. ...and the expanded package still runs --------------------
        before = dispcp.win_list(m, S)
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, pname)
        try:                    # the WINDOW APPEARING is the event, on the
            os88marty.until(    # guest's clock and not the host's
                m, lambda mm: len(dispcp.win_list(mm, S)) > len(before),
                "the expanded %s to open a window" % pname, poll=0.2,
                guest=20.0)
        except os88marty.MartyError:
            pass
        after = dispcp.win_list(m, S)
        ok = len(after) > len(before)
        say("  unruns     %s  (%d windows, was %d)"
            % ("ok " if ok else "BAD", len(after), len(before)))
        close_new(m, mo, before)
        if not ok:
            fails.append("the EXPANDED %s opened no window - the round "
                         % pname +
                         "trip produced bytes ld_check_hdr will not start")

        # --- 8. a file that is not compressed at all ------------------------
        t = compress(m, mo, wx, wy, "PLAIN.TXT", fails, quiet=8,
                     item=FM_IUNCOMP)
        again = fl.volume(1).read("PLAIN.TXT")
        ok = t.startswith("Not compressed") and again == plain
        say("  unplain    %s  %r  (%d bytes)"
            % ("ok " if ok else "BAD", t, len(again)))
        if not ok:
            fails.append("PLAIN.TXT is plain now: expected 'Not compressed' "
                         "and an untouched file, got %r and %d bytes"
                         % (t, len(again)))

        # --- 9. THE RIGHT-CLICK MENU IS THE OTHER SURFACE (SPEC.md 22.23) --
        # Not a duplicate of leg 6. Under WF_FULL a file-manager window has no
        # menu bar at all (SPEC.md 11.2), so `fm_ctx_file` is the ONLY surface
        # either verb has there - and it is a separate descriptor with its own
        # parallel array of FMC_* bytes, which is exactly the kind of table
        # that can be one item out and look right.
        m.write(S("toast_buf"), b"\0")
        row = dispcp.row_of(m, S, "PACKED.TXT")
        row = dispcp.scroll_to(m, mo, S, os88marty.settle, wx, wy, row)
        rx, ry = dispcp.row_xy(m, S, wx, wy, row)     # (a VISIBLE row: compress's)
        mo.click(rx, ry)        # RAISE THE DISK WINDOW FIRST. Two package
        os88marty.settle(m)     # instances were on screen here (3a and 7a)
                                # before close_new, and a click is cheap
                                # insurance: a right-press goes to whatever is under
                                # the pointer - which was this leg's whole
                                # failure the first time it ran: an empty
                                # toast and an untouched file, reported
                                # against the context menu and caused by the
                                # z-order

        def aim(_mo):           # ...and the item comes off the popup's OWN
            try:                # rect, because menu_popup SHIFTS rather than
                os88marty.until(m,      # clips near an edge - and menu_btn
                                lambda mm: mm.read(S("menu_btn"), 1)[0] == 3,
                                "the context menu to be up", poll=0.05,
                                guest=10.0)     # saying 3 is that rect being
            except os88marty.MartyError:        # written (SPEC.md 12.4: it
                                                # was 2 until 31.14 made
                                                # either button hold it)
                pass
            x = u16(m.read(S("menu_x1"), 2))
            y = u16(m.read(S("menu_y1"), 2))
            return x + 8, y + 1 + CX_IUNCOMP * MENU_ITEM_H + 8

        mo.rmenu(rx, ry, 0, 0, aim=aim)
        try:
            os88marty.until(m, lambda mm: verdict(mm),
                            "the context menu's Uncompress to say something",
                            poll=0.1, guest=30.0)
        except os88marty.MartyError:
            pass
        t = toast(m)
        back = fl.volume(1).read("PACKED.TXT")
        ok = t.startswith("Uncompressed") and back == plain
        say("  ctxuncomp  %s  %r  (%d bytes, the original is %d)"
            % ("ok " if ok else "BAD", t, len(back), len(plain)))
        if not ok:
            fails.append("the context menu's Uncompress said %r and left "
                         "PACKED.TXT at %d bytes (the original is %d) - "
                         "fm_cxi_file and fm_cxc_file are a PAIR and an item "
                         "index out by one dispatches the wrong command"
                         % (t, len(back), len(plain)))

    os88marty.scratch_drop(img)         # per-run, so nothing inherits it -
                                        # the sidecar included
    for f in fails:
        say("  FAIL: " + f)
    say("lzcomp: %s" % ("FAILED" if fails else "ok"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
