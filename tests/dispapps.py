#!/usr/bin/env python3
"""Do the apps that lay out ONCE re-derive when the adapter changes?
(SPEC.md 11.98)

    make && python3 tests/dispapps.py

Five packages compute a layout from the geometry once and keep the answer:
`taskmgr` (row and column counts), `arkanoid` and `solitaire` and `missile`
(whole metric records picked on screen height - brick widths, card sizes,
rail widths, ball speed, the adapter facts), and `piano` (SPEC.md 11.98.1's
scaled keyboard). Everything else in `apps/` either re-reads its box every
frame or has no second layout to move to - `apps/fractal` is the one worth
naming, because it re-derives per paint and `tests/dispfrac.py` is the gate
for what it caches instead.

IT READS THE PACKAGE'S OWN BSS, which is the only place the answer lives. A
screenshot cannot show this: the Task Manager's list is three rows long on a
quiet machine, so a stale row COUNT draws nothing wrong until enough apps are
open, and a game's metric record is numbers rather than pixels. The offsets
come out of each source's `os88_image_end +` block and are checked against the
package header's image size, so a moved word is an error here rather than a
plausible number nobody attributes.
"""
import argparse
import tempfile
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os88build                                            # noqa: E402
import os88marty                                            # noqa: E402
import os88fixture                                          # noqa: E402
import os88mouse                                            # noqa: E402
import os88pkg
import os88parts                                              # noqa: E402
import os88sym                                              # noqa: E402
import dispcp                                               # noqa: E402
import os88geom                                             # noqa: E402
import dispfit                                              # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os88sym.linear
VID_VGA, VID_CGA = 0, 2
CHIP, MI_TASKS = (12, 8), (60, 60)
TITLE_H = 18
PN_KB_Y1, PN_KB_Y2_FULL = 88, 155   # apps/piano's own constants


_MAPS = {}


def mega_arm(app):
    """True when a kern_mega row (OS88_MEGA, docs/BOCHS.md) is reading the
    package's kern_mega ARM rather than its shipped build: the arm is what
    build/mega.img and build/megaapps.img carry (SPEC.md 20.18, $(MEGAPKGS) -
    the Task Manager in SYSTEM/, Audio, Tracker, ...), assembled -DPKG_MEGA
    into build/megak/apps/, and its bss is a different layout. A row that
    boots a SCRATCH disk carrying the shipped build of an armed package
    names it in $OS88_MEGA_SHIPPED (comma separated)."""
    if not os.environ.get("OS88_MEGA"):
        return False
    if app in os.environ.get("OS88_MEGA_SHIPPED", "").split(","):
        return False
    return os.path.exists(os.path.join(ROOT, "build", "megak", "apps",
                                       app + ".o88"))


def _map(app, defines=()):
    """Every equate in a package, from nasm's own `[map]` on a temp copy.

    NOT a regex over the source: apps/arkanoid and apps/solitaire declare their
    bss through a macro (`%1 equ os88_image_end + ARK_BSS`), so there is no
    `name equ os88_image_end + N` line to read - and a survey that silently
    skipped the two games would be a gate that passes because it tested
    nothing. The map is also what tools/os88sym.py uses, for the same reason.
    """
    if mega_arm(app) and "-DAPP_SMALL" not in defines:
        defines = tuple(defines) + ("-DPKG_MEGA",)
    key = (app, tuple(defines))
    if key in _MAPS:
        return _MAPS[key]
    src = os.path.join(ROOT, "apps", app, app + ".asm")
    if not os.path.exists(src):
        # ...or a package under tests/, which is where everything that does
        # NOT ship lives (CLAUDE.md's Layout). tests/facetest is the first
        # such caller: it asks apps/os88type.inc what typefaces the machine
        # has, and the answer is four bytes of its bss rather than anything a
        # screendump can be read for.
        src = os.path.join(ROOT, "tests", app, app + ".asm")
    # PER PROCESS, and that is not tidiness. These were "/tmp/os88_<app>.map"
    # flat, so two rows of the suite mapping the same package at once wrote
    # each other's file - and `os88test.py --marty-jobs 3` runs exactly that.
    # What it looked like was not a race: one row said "could not map paint"
    # with an EMPTY nasm stderr, and the others read plausible-looking rubbish
    # out of the guest - [pt_planar] = 60, a 14337x28673 canvas - because the
    # offsets came from a half-written map. Every one of those points at the
    # package under test rather than at the harness.
    tag = app + "".join("_" + d.lstrip("-D") for d in defines)
    tmp = tempfile.gettempdir() + "/os88_%s_map_%d.asm" % (tag, os.getpid())
    mp = tempfile.gettempdir() + "/os88_%s_%d.map" % (tag, os.getpid())
    open(tmp, "w").write(open(src).read() + "\n[map all %s]\n" % mp)
    inc = ["-I", os.path.join(ROOT, "apps") + os.sep,
           "-I", os.path.join(ROOT, "apps", app) + os.sep,
           "-I", os.path.join(ROOT, "tests") + os.sep,
           "-I", os.path.join(ROOT, "drivers", "net") + os.sep,
                                        # apps/telnet and apps/ftpd include
                                        # netpkg.inc from the driver that
                                        # publishes the socket surface, which
                                        # is what their Makefile lines pass
                                        # too. Harmless for every other app -
                                        # nasm only reaches a -I when an
                                        # %include misses
           "-I", os.path.join(ROOT, "drivers", "sound") + os.sep,
                                        # ...and apps/realdmg sndpkg.inc from
                                        # SOUND.DRV, on the same argument
                                        # (tests/rdgmove.py maps its bss)
           "-I", os.path.join(ROOT, "build") + os.sep]
                                        # A C PACKAGE'S SHIM %includes THE
                                        # COMPILED C out of build/ (SPEC.md
                                        # 73.1: `%include "paccman.gen.asm"`),
                                        # so without this every C package -
                                        # paccman, cword, runcpm, weave, c64 -
                                        # fails to map at all. tests/paccman.py
                                        # is the row that needs it; it calls
                                        # _map('paccman') directly, the way
                                        # tests/alertbtn.py calls _map('paint').
                                        # The generated file is a build
                                        # product, so a tree that has not run
                                        # `make <pkg>` still cannot map it and
                                        # the caller gets nasm's own message
                                        # saying which file is missing.
                                        #
                                        # LAST OF THE FOUR, deliberately: it
                                        # is the only search path that holds
                                        # BUILD PRODUCTS, so a generated file
                                        # that happened to share a name with a
                                        # source include must never be the one
                                        # nasm finds first.
    bn = tempfile.gettempdir() + "/os88_%s_%d.bin" % (tag, os.getpid())
    r = subprocess.run(["nasm", "-f", "bin", "-w+error"] + inc + list(defines) +
                       ["-o", bn, tmp],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit("dispapps: could not map %s:\n%s" % (app, r.stderr[:400]))
    out = {}
    for line in open(mp):
        p = line.split()                    # "<vaddr> <raddr> <name>", HEX
        if len(p) == 3:
            try:
                out[p[2]] = int(p[0], 16)
            except ValueError:
                pass
    for f in (tmp, mp):                 # unique names, so they must be swept
        try:
            os.unlink(f)
        except OSError:
            pass
    if "os88_image_end" not in out and "cc_image_end" not in out:
        sys.exit("dispapps: %s's map has no os88_image_end" % app)
    if "os88_image_end" not in out:     # a C package: apps/cc/crt0.asm names
        out["os88_image_end"] = out["cc_image_end"]     # the same byte this
    # **THE MAP DESCRIBES THE SOURCE; THE GUEST IS RUNNING THE IMAGE.** If
    # build/ is behind the tree, every offset below is right for a layout the
    # machine does not have - and what comes back is not an error, it is
    # plausible rubbish. It cost two rows: `canvas 0 wide, [pt_planar] = 0`
    # and `Paint reports a 0x0 canvas`, both of which name the PACKAGE and
    # neither of which is about it.
    #
    # tools/os88test.py already makes this check for the KERNEL - os88sym
    # refuses an address unless a re-assembly is byte-identical to
    # build/kernel.bin - and packages had no equivalent. This is it.
    # os88pkg.py validates and stamps without changing a byte, so the
    # comparison is exact rather than a size test.
    # **THE FILE IS NO LONGER THE IMAGE** (SPEC.md 20.13.5,
    # docs/plans/O88-COMPRESSION-PLAN.md): `PKGZ ?= lz4`, so every shipped
    # `.o88` on disk is
    # a compressed CONTAINER and the bytes nasm emitted are inside it.
    # Comparing the file against a fresh assembly therefore compares 11,758
    # bytes with 14,935 and reports "build/ is BEHIND THE TREE" about a
    # perfectly current one - which is a WRONG DIAGNOSIS of a right check, and
    # it took 41 rows down in one soak because every graphical row imports
    # this. `image_unwrap` is the rule that plan states for exactly this
    # shape: a host-side check about a size, the bss arithmetic or an
    # assembly wants the IMAGE, never the file.
    #
    # ...and through `os88build.at`, because under a frozen run the shipped
    # packages are in the run's own tree (docs/plans/SOAK-PARALLEL.md 14.2) and
    # `build/` may hold another build's.
    sub = (os.path.join("build", "megak", "apps") if "-DPKG_MEGA" in defines
           else os.path.join("build", "smallapp") if defines else "build")
    o88 = os88build.at("%s/%s.o88"
                       % (sub, {"solitaire": "solitair", "wirefleet": "wireflet",
                               "wiregames": "wiregame"}.get(app, app)))
    if not os.path.isabs(o88):
        o88 = os.path.join(ROOT, o88)
    if "-DPKG_MEGA" in defines:
        o88 = _mega(app)            # the kern_mega arm (`_mega` above)
    #
    # ...AND A PART IS NOT THE IMAGE EITHER (SPEC.md 88.10.4). Clear Skies'
    # image is a LOADER now: it reads the parts and hands its identity to
    # part 0, which is what `apps/skies/skies.asm` assembles to. So a package
    # whose image declares parts is compared against the PART, or this reports
    # "build/ is BEHIND THE TREE" about a current tree for the second time in
    # this routine's life - the same wrong diagnosis of the same right check,
    # one container further in. RECOGNISED AND NOT DECLARED: the image says so
    # itself, so nothing here holds a list of which packages are parted.
    try:
        raw = open(o88, "rb").read()
        built = os88pkg.image_unwrap(raw)
        fresh = open(bn, "rb").read()
        # ...UNLESS THE IMAGE IS THE PROGRAM and its parts are assets
        # (WireFleet's stamps and samples, SPEC.md 114.11): then the image is
        # compared, less the bytes the packer fills in - the table's format
        # byte and each row's off, len and zkb - which nasm leaves zero.
        if os88parts.table_at(built) is not None:
            part0 = os88parts.part_bytes(raw, 0)
            if part0 == fresh:
                built = part0
            else:
                built, fresh = _unfilled(built), _unfilled(fresh)
    except OSError as e:
        sys.exit("dispapps: cannot compare %s against the tree (%s) - run "
                 "`make`%s" % (o88, e, " && make smallapps" if defines else ""))
    finally:
        for f in (tmp, mp, bn):
            try:
                os.unlink(f)
            except OSError:
                pass
    if built != fresh:
        sys.exit("dispapps: %s holds a %d-byte image and %s assembles to %d - "
                 "build/ is BEHIND THE TREE, so every bss offset this returns "
                 "describes a layout the guest does not have. Run `make%s`."
                 % (o88, len(built), os.path.relpath(src, ROOT), len(fresh),
                    " && make smallapps" if defines else ""))
    _MAPS[key] = out
    return out


def _unfilled(image):
    """`image` with what os88pkg.py writes into its part table zeroed."""
    at = os88parts.table_at(image)
    if at is None:
        return image
    out = bytearray(image)
    out[at + 9] = 0
    for row in range(out[at + 8]):
        base = at + 10 + 8 * row
        out[base + 2:base + 8] = bytes(6)
    return bytes(out)


def skies_port(m, seg, mp, want):
    """The ROW in Clear Skies' location list whose name contains `want`.

    A location's RECORD lives in the world overlay now (SPEC.md 88.10.5), so
    only the loaded world has one and walking `cs_ports` for a name finds
    exactly one place. `cs_apnames` is the resident half - nine name pointers,
    which is what the launcher's own drop-down reads - so that is what a row
    looking for NYC-JFK asks.

    POKE `cs_apnow` WITH THE ANSWER, not `cs_airport`: picking a place is
    setting the row, and cs_cmd_fly turns the row into a world on its way into
    the bracket. A poked `cs_airport` names a record the overlay does not hold.
    """
    n = int.from_bytes(m.readseg(seg, mp["cs_drport"] + 10, 2), "little")
    for i in range(n):
        at = int.from_bytes(m.readseg(seg, mp["cs_apnames"] + 2 * i, 2),
                            "little")
        nm = ""
        while True:
            c = m.readseg(seg, at + len(nm), 1)[0]
            if not c:
                break
            nm += chr(c)
        if want in nm:
            return i, nm
    return None, None


def colour_gif(src="build/OS8088.GIF", dst=tempfile.gettempdir() + "/OS88COL.GIF"):
    """`src` with a FOUR-entry colour table, so SPEC.md 42.23.6 keeps it 4bpp.

    **Every pixel INDEX is identical, and what the indices mean is not** - the
    two new entries go in FIRST, so the picture's own pair moves to 2 and 3
    and every pixel is drawn in one of the two new colours. That is what makes
    the file colour, and the file has to be colour or `pt_fmtpick` takes a
    1bpp canvas and the planar rows have no subject. What it reads is one bit:
    42.23.6 opens a picture whose colour table has two entries ONE BIT DEEP,
    on any adapter, and `build/OS8088.GIF` turns out to have exactly two.

    **A row whose oracle is "the 1bpp canvas equals the file's own bitmap"
    therefore CANNOT use this** - see the note at the insertion below, which
    is what `blitpair` cost. Those rows want `build/OS8088.GIF` itself.

    That is correct for that file and it left the tree with no COLOUR picture
    at all - so `paintrow` and `paintback`, whose whole subject is the
    four-plane canvas, stopped being able to get one. Deriving the fixture
    rather than committing a second image keeps them pinned to the same
    picture the rest of the paint rows use, and keeps the repo free of a
    binary (CONTRIBUTING.md 6).

    Returns `dst`, whose basename is deliberately already a legal 8.3 name in
    upper case: the row has to find it in a file window by the name os88disk
    put on the disk, and a stem of nine characters would be silently truncated
    to something neither end agrees on.
    """
    import os
    import shutil
    sp = os.path.join(ROOT, src) if not os.path.isabs(src) else src
    if (os.path.exists(dst)
            and os.path.getmtime(dst) >= os.path.getmtime(sp)):
        return dst
    d = bytearray(open(sp, "rb").read())
    if d[:3] != b"GIF":
        sys.exit("dispapps: %s is not a GIF" % sp)
    pk = d[10]
    if not pk & 0x80:
        sys.exit("dispapps: %s has no global colour table to widen" % sp)
    n = 2 << (pk & 7)
    if n != 2:
        shutil.copyfile(sp, dst)            # already colour: nothing to do
        return dst
    d[10] = (pk & 0xF8) | 1                 # 2 << 1 = four entries
    # **PREPENDED, AND THAT IS THE POINT, so the paragraph above is wrong in
    # the one way that matters and is corrected here rather than tidied.** The
    # table starts at offset 13, so this inserts BEFORE the two entries the
    # image uses: indices 0 and 1 - the only ones any pixel carries - become
    # the two new colours, and the picture's own pair moves to 2 and 3. The
    # INDICES are untouched; what they mean is not.
    #
    # That is what makes the file colour, which is the whole purpose: with the
    # original black and white still at 0 and 1 the picture reduces to one bit
    # again, `pt_fmtpick` calls it colourless and Paint takes a 1bpp canvas -
    # measured, `paintrow` and `paintplan` then report *"no gfx_blitp - the
    # canvas is not planar"*, which is those rows losing their subject.
    #
    # **SO IT IS NOT A DROP-IN FOR OS8088.GIF, and a row whose oracle is "the
    # 1bpp canvas equals the file's own bitmap" must not use it**: on a 1bpp
    # adapter SPEC.md 39.4 reduces 0xAA0000 and 0x0000AA to the SAME class, so
    # the canvas is solid where the file alternates. `tests/blitpair.py` was
    # pointed here and read 20,327 differing pixels of 51,260 - which looks
    # exactly like the decoder bug it exists to catch, and was filed as a
    # pre-existing failure. It takes
    # build/OS8088.GIF itself now, and says why.
    d[13:13] = bytes([0xAA, 0x00, 0x00,     # ...two of them unused by the
                      0x00, 0x00, 0xAA])    # image, and genuinely colours
    open(dst, "wb").write(bytes(d))
    return dst


def _mega(app, small=False):
    """The kern_mega ARM of APP, when the row runs on kern_mega
    (OS88_MEGA, tests/megaport.txt) and APP has one ($(MEGAPKGS), built
    -DPKG_MEGA into build/megak/apps/) - the image build/megaapps.img
    carries. ITS LAYOUT IS NOT THE SHIPPED BUILD'S: the Task Manager's
    `tm_cx` read 0x3B03 off the shipped map (dmgcull)."""
    if small or not os.environ.get("OS88_MEGA"):
        return None
    bld = os88build.mega_build()        # the run's tree under a soak
    p = os.path.join(bld, "megak", "apps", "%s.o88" % app)
    return p if os.path.exists(p) else None


def _defs(app, small):
    return (("-DAPP_SMALL",) if small else
            ("-DPKG_MEGA",) if _mega(app) else ())


def bss_off(app, name, small=False):
    """The offset of a bss word from the start of the package's bss.

    `small=True` maps the `-DAPP_SMALL` build, WHICH IS A DIFFERENT LAYOUT.
    Without it a row reading a small-built package's bss gets the shipped
    build's offsets applied to the wrong image, and what comes back is not an
    error - it is plausible rubbish. That cost a wrong reading once already:
    a 0x258-wide canvas with a stride of 0 and a claim "1.8 KB" out of a Paint
    holding 15.
    """
    m = _map(app, _defs(app, small))
    if name not in m:
        sys.exit("dispapps: %s has no symbol %s%s"
                 % (app, name, " in the APP_SMALL build" if small else ""))
    return m[name] - m["os88_image_end"]


def sym(app, name, small=False):
    """A package symbol's NEAR offset inside its own segment.

    Packages are assembled at org 0 and never relocated (§20), so the map
    value IS the offset - which is exactly what `Marty.readseg(pseg, ...)`
    wants, where `bss_off` above answers the bss-RELATIVE one for callers
    that go through `img_size`. Both are here because a row reaching for the
    wrong one gets plausible rubbish rather than an error.

    `small=True` maps the `-DAPP_SMALL` build, WHICH IS A DIFFERENT LAYOUT.
    """
    m = _map(app, _defs(app, small))
    if name not in m:
        sys.exit("dispapps: %s has no symbol %s%s"
                 % (app, name, " in the APP_SMALL build" if small else ""))
    return m[name]


def img_size(app, small=False):
    """The package's image size, which is where its bss starts.

    **`image` AT +8 IS THE UNPACKED SIZE ON BOTH CONTAINERS** (SPEC.md
    20.13.5), so `n != len(d)` is not a layout check any more - it is how a
    COMPRESSED package looks, and `PKGZ ?= lz4` makes that every shipped one.
    The check is kept, against the unwrapped image, because it is still worth
    something: a header whose +8 disagrees with the bytes it describes is a
    layout that has moved. It just has to be told what the bytes are first.
    """
    sub = os.path.join("build", "smallapp") if small else (
        os.path.join("build", "megak", "apps") if mega_arm(app) else "build")
    p = os88build.at("%s/%s.o88" % (sub.replace(os.sep, "/"),
                                    {"solitaire": "solitair"}.get(app, app)))
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    p = _mega(app, small) or p
    raw = open(p, "rb").read()
    if raw[:2] != b"O8":
        sys.exit("dispapps: %s is not a package image" % p)
    d = os88pkg.image_unwrap(raw)
    n = int.from_bytes(d[8:10], "little")       # +8 = image size (SPEC.md 20.2)
    if n != len(d):
        sys.exit("dispapps: %s says image=%d and unwraps to %d bytes - the "
                 "header layout has moved" % (p, n, len(d)))
    return n


def pkg_seg(m, want):
    """(slot, seg) of a visible PACKAGE window, newest last - or None.

    `seg` is an os88marty.LiveSeg: an int with the value W_SEG held when this
    was asked, which also carries the kernel word it came from. words() and
    dosmap.rect() read THROUGH that word in one compactor-safe snapshot
    (os88marty.seg_snap), so a seg banked here and read after a compaction
    reads the region where it is now. Doing `seg << 4` yourself gets the old
    snapshot and the torn pair with it - read through a helper, or through
    os88marty.pkg_read(m, slot, off, n).
    """
    b = m.read(S("wm_wins"), os88geom.MAX_WIN * os88geom.WIN_SIZE)
    out = []
    for i in range(os88geom.MAX_WIN):
        o = i * os88geom.WIN_SIZE
        fl = int.from_bytes(b[o + os88geom.W_FLAGS:o + os88geom.W_FLAGS + 2], "little")
        seg = int.from_bytes(b[o + os88geom.W_SEG:o + os88geom.W_SEG + 2], "little")
        if fl & 3 == 3 and seg:
            out.append((i, os88marty.LiveSeg(
                seg, m, S("wm_wins") + o + os88geom.W_SEG)))
    return out[want] if len(out) > want else None


# The ones the app declares as a BYTE. Read as a word they pick up whatever
# is declared next, which is not wrong so much as unreadable - mc_mono came
# back as 3840 and 3841 for 0 and 1.
BYTES = set(["mc_mono", "mc_ecoarse", "mc_expfr", "ark_bpp", "sol_bpp",
             "mn_mode", "mn_revealed", "mn_flags"])


def words(m, seg, app, names):
    """{name: value} of the package's bss words (or BYTES), all from ONE
    snapshot - re-resolved through the window record when `seg` is
    pkg_seg's LiveSeg (os88marty.live_reads)."""
    base = img_size(app)
    spans = [(base + bss_off(app, n), 1 if n in BYTES else 2) for n in names]
    raw = os88marty.live_reads(m, seg, spans)
    return {n: int.from_bytes(r, "little") for n, r in zip(names, raw)}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga")
    ap.add_argument("--image", default="build/os8088-360.img")
    ap.add_argument("--apps", default=None,
                    help="default: apps360.img plus PIANO.O88, MISSILE.O88 (SPEC.md 24.6.1 "
                    "took it off), on a disk of this run's own")
    a = ap.parse_args(argv)
    if a.apps is None:
        a.apps = os88fixture.apps360_plus(
            "APPS:build/piano.o88", "GAMES:build/missile.o88", tag="dispapps")

    fail = []
    say = lambda s: print("  " + s)
    # EVERY ASSERTION IS A PACKAGE'S BSS OR A WINDOW RECORD, with three games
    # drawing on their own clocks the whole time - so the wait after an
    # action is ui_task's pass ending, lock not asked (ui_done lock=False),
    # and the facts a switch changes are QUIESCED where they are read.
    settle = lambda m, card=None, gate=None: os88marty.ui_done(m, lock=False)
    watch = {"taskmgr": ["tm_cols", "tm_colrows", "tm_col2rows", "tm_maxrow"],
             "arkanoid": ["ark_bw", "ark_bh", "ark_rows", "ark_pw0",
                          "ark_bpp"],
             "solitaire": ["sol_cw", "sol_ch", "sol_pitch", "sol_taby",
                           "sol_bpp"],
             "missile": ["mc_mono", "mc_ecoarse", "mc_expfr", "mc_caps"],
             "piano": ["pn_kby2", "pn_bky2"]}
    with os88marty.launch(a.image, apps=a.apps, machine=a.machine,
                          boot=False) as m:
        m.run()
        os88marty.kernel_up(m)          # the first act is a click
        mo = os88mouse.Mouse(marty=m)
        if dispfit.kind(m) != VID_VGA:
            sys.exit("dispapps: %s did not come up on the VGA" % a.machine)

        mo.menu(CHIP[0], CHIP[1], *MI_TASKS)        # the chip menu's item 3
        m.advance(frames=150)       # NOT settle: the Task Manager repaints
        m.run()                     # twice a second, so the screen never stops
        got = pkg_seg(m, 0)
        if got is None:
            sys.exit("dispapps: the Task Manager did not open")
        slot, seg = got
        say("Task Manager: window %d, segment %04x, rect %r"
            % (slot, seg, dispcp.win_rect(m, S, slot)))
        segs = {"taskmgr": seg}
        slots = {"taskmgr": slot}

        # ...and the two games, out of B:\GAMES
        dispcp.open_drive(m, mo, S, settle, "B")
        disk = dispcp.win_list(m, S)[-1]        # BANKED: once a game opens on
        wx, wy = dispcp.win_rect(m, S, disk)[:2]    # top of it, win_list's
        # ...and apps/piano, out of B:\APPS - the fixed-layout case, whose
        # keyboard is the only part of its content with any slack in it
        wx, wy, ww, wh = dispcp.win_rect(m, S, disk)
        dispcp.open_named(m, mo, S, settle, wx, wy, "APPS")
        for _ in range(3):
            wx, wy, ww, wh = dispcp.win_rect(m, S, disk)
            mo.click(wx + 40, wy + TITLE_H // 2)
            settle(m)
            dispcp.open_named(m, mo, S, settle, wx, wy, "PIANO.O88")
            m.advance(frames=120)
            m.run()
            got = pkg_seg(m, len(segs))
            if got is not None:
                break
        if got is None:
            sys.exit("dispapps: piano did not open")
        segs["piano"] = got[1]
        slots["piano"] = got[0]
        say("piano: segment %04x" % got[1])

        wx, wy, ww, wh = dispcp.win_rect(m, S, disk)        # ...back to B:\ and
        mo.click(wx + 40, wy + TITLE_H // 2)                # on into GAMES
        settle(m)
        dispcp.open_named(m, mo, S, settle, wx, wy, "..")
        wx, wy, ww, wh = dispcp.win_rect(m, S, disk)
        dispcp.open_named(m, mo, S, settle, wx, wy, "GAMES")
        for pkg, app in (("ARKANOID.O88", "arkanoid"),
                         ("SOLITAIR.O88", "solitaire"),
                         ("MISSILE.O88", "missile")):
            got = None
            for _ in range(3):      # a dropped double-click SELECTS the row and
                                    # launches nothing (SPEC.md 9.4.3) - and a
                                    # retry on an already-selected row is just
                                    # another double-click, so it costs nothing
                wx, wy, ww, wh = dispcp.win_rect(m, S, disk)
                mo.click(wx + 40, wy + TITLE_H // 2)   # raise it back over
                settle(m)                                   # whatever opened
                dispcp.open_named(m, mo, S, settle, wx, wy, pkg)
                m.advance(frames=120)
                m.run()
                got = pkg_seg(m, len(segs))
                if got is not None:
                    break
            if got is None:
                w, h, d = m.fbuf()
                stuck = os.path.join(tempfile.gettempdir(),
                                     "dispapps-stuck.png")
                os88marty.write_png_rgb(stuck, w, h, d)
                sys.exit("dispapps: %s did not open - windows %r, see %s"
                         % (app, [(i, dispcp.win_rect(m, S, i))
                                  for i in dispcp.win_list(m, S)], stuck))
            segs[app] = got[1]
            slots[app] = got[0]
            say("%s: segment %04x" % (app, got[1]))

        before = dict((a, words(m, segs[a], a, watch[a])) for a in segs)
        for a in sorted(before):
            say("VGA  %-10s %r" % (a, before[a]))

        dispcp.open_panel(m, mo, S, settle)
        dispfit.switch_to(m, mo, settle, 1, VID_CGA)
        allw = lambda: [words(m, segs[a], a, watch[a]) for a in sorted(segs)]
        os88marty.quiesce(m, allw, guest=0.5, what="the packages' facts")
        after = dict((a, words(m, segs[a], a, watch[a])) for a in segs)
        for a in sorted(after):
            say("CGA  %-10s %r" % (a, after[a]))
            if after[a] == before[a]:
                fail.append("%s did not re-derive anything across a 480-row "
                            "to 200-row change (SPEC.md 11.98)" % a)
        if after["taskmgr"]["tm_colrows"] >= before["taskmgr"]["tm_colrows"]:
            fail.append("tm_colrows went %d -> %d on a SHORTER screen"
                        % (before["taskmgr"]["tm_colrows"],
                           after["taskmgr"]["tm_colrows"]))
        for a, k in (("arkanoid", "ark_bw"), ("solitaire", "sol_cw")):
            if after[a][k] >= before[a][k]:
                fail.append("%s's %s went %d -> %d on a SHORTER screen - it "
                            "should have taken the small metric record"
                            % (a, k, before[a][k], after[a][k]))
        # apps/missile is the ADAPTER-FACTS case and not a box one: on 1bpp it
        # must be on SPEC.md 48.8's coarse ramp, and off it again afterwards.
        if not after["missile"]["mc_ecoarse"]:
            fail.append("missile is still on the FINE explosion ramp on a 1bpp "
                        "adapter - SPEC.md 48.8's unplayable case")
        if not after["missile"]["mc_mono"]:
            fail.append("missile still thinks it is on a colour adapter")
        # apps/piano's keyboard must END INSIDE the content box on both
        # adapters, and be untouched at full height - the constants it came
        # from are a ceiling now, not a layout.
        for tag, vals in (("VGA", before), ("CGA", after)):
            ch = dispcp.win_rect(m, S, slots["piano"])[3] - TITLE_H - 1
            if vals is before:
                ch = 177 - TITLE_H - 1          # its template, before the switch
            if vals["piano"]["pn_kby2"] > ch - 1:
                fail.append("piano's keyboard ends at row %d of a %d-row "
                            "content box on %s - it is drawing through the "
                            "bottom of its own frame"
                            % (vals["piano"]["pn_kby2"], ch, tag))
            if not (PN_KB_Y1 < vals["piano"]["pn_bky2"]
                    < vals["piano"]["pn_kby2"]):
                fail.append("piano's black keys (%d) are not inside its white "
                            "ones (%d..%d) on %s"
                            % (vals["piano"]["pn_bky2"], PN_KB_Y1,
                               vals["piano"]["pn_kby2"], tag))
        if before["piano"]["pn_kby2"] != PN_KB_Y2_FULL:
            fail.append("piano's keyboard is %d at FULL height and the layout "
                        "it was drawn for is %d - a VGA must be untouched"
                        % (before["piano"]["pn_kby2"], PN_KB_Y2_FULL))

        dispfit.switch_to(m, mo, settle, 0, VID_VGA)
        os88marty.quiesce(m, allw, guest=0.5, what="the packages' facts")
        back = dict((a, words(m, segs[a], a, watch[a])) for a in segs)
        for a in sorted(back):
            say("VGA  %-10s %r" % (a, back[a]))
            if back[a] != before[a]:
                fail.append("%s did not come back: %r against %r - launch and "
                            "resize must agree about an identical frame"
                            % (a, back[a], before[a]))

    print()
    for f in fail:
        print("dispapps: FAIL: %s" % f)
    if fail:
        return 1
    print("dispapps: taskmgr, arkanoid, solitaire, missile and piano all "
          "re-derive on an adapter change and come back - PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


# --- Paint's TABLE CLAIM (SPEC.md 42.6.7) -----------------------------------
# The row table, the inked table and the undo mask are a heap claim now, not
# bss: [pt_tabseg] names it, entry y of the row table is the four bytes at
# y*4 (offset, then segment), and the inked table is [pt_tbnb] (x1, x2) pairs
# at [pt_tbib]. `bss` is the caller's own "linear address of a Paint bss word"
# function, so this serves every row's way of finding Paint's segment. Real
# mode only: a segment is shifted, not looked up as a selector.

def _pt_word(m, bss, name):
    return int.from_bytes(m.read(bss(name), 2), "little")


def pt_row(m, bss, y):
    """(offset, segment) of canvas row y, out of the row table."""
    tab = _pt_word(m, bss, "pt_tabseg")
    e = m.read((tab << 4) + y * 4, 4)
    return (int.from_bytes(e[0:2], "little"), int.from_bytes(e[2:4], "little"))


def pt_rowsegs(m, bss, n):
    """The segment half of the first n row-table entries."""
    tab = _pt_word(m, bss, "pt_tabseg")
    raw = m.read(tab << 4, n * 4)
    return [int.from_bytes(raw[i * 4 + 2:i * 4 + 4], "little") for i in range(n)]


def pt_bands(m, bss, n=None):
    """[(x1, x2)] for the inked table's first n bands (all it holds if None)."""
    tab = _pt_word(m, bss, "pt_tabseg")
    ib = _pt_word(m, bss, "pt_tbib")
    nb = _pt_word(m, bss, "pt_tbnb")
    if n is None or n > nb:
        n = nb
    raw = m.read((tab << 4) + ib, n * 4)
    return [(int.from_bytes(raw[i * 4:i * 4 + 2], "little"),
             int.from_bytes(raw[i * 4 + 2:i * 4 + 4], "little"))
            for i in range(n)]
