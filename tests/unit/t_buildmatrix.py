#!/usr/bin/env python3
"""Every build configuration `make all` does not build.

    python3 tests/unit/t_buildmatrix.py [-j N]

`all` builds ONE kernel.  The tree has several dozen more - the ROSTER is the
Makefile's own $(KNOBS) list, read by makefile_knobs() rather than kept here,
and KNOBS below is the hand table of the VALUE each one needs; a knob in the
Makefile with no row here fails this file - and nothing builds them until
somebody types the knob by hand:

  * `kern_small` - the 128-256KB machine's kernel (SPEC.md 62.9.15), a
    genuinely different binary with its own `KERN_BUDGET`, its own driver set
    and whole features compiled out behind `%ifdef KERN_BIG`. `make small` is
    a separate target and `all` does not depend on it, so a change that breaks
    it is invisible until a release.
  * the testing knobs - `VIDEO=`, `RTC=`,
    `RAMKB=`, `FLOPPY1=`, `DISKCNT=`, `DIRTYRAM=`, `FSNOSTAMP=`, `DISKAL=`,
    `BOOTDIAG=`,
    `REDRAWFULL=`, `HEAPCOMPACT=`, `FDDPROBE=`, `SNAPAUDIT=`, `BOOTPROF=`,
    `MOUIDSLOW=`, `TRACKRUN=`, `QUANTUM=`,
    `SBDRAGOFF=`/`SBRATE=`/`SBRATE286=`/`SBIDLE=`,
    `DIRW1=`, `NOPICOMEM=`, `BOOTMARK=`/`BOOTHALT=`/`BOOTSTOP=`, `NOPS2=`,
    `BAND=`, `TITLESNAP=`, `SPLSTARS=`, `NOUNAL=`,
    `NOFLUSHR=`, `FATWGATE=`, `FDDSLOW=`.
    Each one is
    `%ifdef`'d code that no ordinary build compiles, so it rots in silence -
    and every one of them is the A/B half of a gate somewhere in `tests/`.
    A knob that no longer assembles takes its gate with it, and the gate is
    what proves the fix still works.

The C toolchain is the other thing `all` does not build and is NOT in here:
it needs a compiler that is not in the tree, so it is a capability rather than
a knob and it has a row of its own (tests/unit/t_ctoolchain.py). Do not read
this file's title as covering it - that assumption is how it went two releases
without assembling.

This only ASSEMBLES them.  That is deliberate and it is most of the value for
almost none of the time: a `%ifdef` arm that has fallen behind a rename fails
at `nasm`, not at run time.  What a knob DOES is the job of the gate that uses
it.

A ROW PAYS FOR ITS OWN ASSEMBLY AND NOTHING ELSE, and three make variables are
what hold it to that.  Each row used to be a whole cold build in a directory of
its own, of which the assembly under test was under a third: it also rebuilt
four application packages to arrive at a byte-identical associco.inc, ran
os88ovlchk.py over source no knob can change, and re-assembled the finished
kernel a second time for a size report this file captures and throws away.  At
43 rows that was ~230 seconds of a 4-core box per run, none of it about a knob.

  ICODIR=<shared>  take the four packages and associco.inc from the shared
                   build.  NOT passed for a row whose knob reaches a PACKAGE
                   and not only the kernel - PKG_VARS below is that list, read
                   out of the Makefile's own $(PKGSBDEF) rather than copied
                   here, so a knob added to it stops sharing without anybody
                   remembering to edit this file.
                   **`<shared>` IS `os88build.at("build")`, NOT `build/`**
                   (docs/plans/SOAK-PARALLEL.md 14.2): under a frozen run the shared
                   directory is the RUN'S tree, and `build/` is the operator's
                   to `make` in. This was the one row left reaching out of the
                   run - it read four packages and associco.inc out of a
                   directory somebody else was rebuilding, and three of its
                   rows duly failed a soak and passed standalone. Its OUTPUT
                   goes in the tree for the same reason
  NOOVLCHK=1       do not run the overlay gate per row.  It takes no argument
                   and expands no %ifdef, so its answer is a function of
                   kernel/ alone and 43 runs are one answer 43 times.  THE GATE
                   STILL RUNS: once, here, as a check of this file's own, and
                   the matrix fails on it exactly as a build would
  NOKERNSIZE=1     skip the size REPORT, which re-assembles the kernel to
                   measure it and whose output never leaves this process

None of the three changes a byte of any kernel this file builds, which is the
property that makes them safe and the one tests/unit/t_bmshare.py asserts.

EVERY BUILD IS OUT OF TREE, in `build/bm-<name>/`, and that is not tidiness.
CLAUDE.md's `cgak` note is the reason: a knob build landing in `build/` puts
a kernel that boots the wrong adapter - or counts disk sectors, or restores a
removed bug - on top of the shipped one, and nothing afterwards says so.
Verified here rather than assumed: `build/kernel.bin`'s md5 is taken before
the matrix and again after, and a change is a failure.
"""
import argparse
import concurrent.futures
import hashlib
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                          # noqa: E402
import os88fixture                                        # noqa: E402
from harness import check, done                           # noqa: E402


def pkg_vars():
    """The make variables that reach a PACKAGE build and not only the kernel.

    DERIVED, from the Makefile's own $(PKGSBDEF) line, because a list of knob
    names kept here is a list that goes stale silently: the failure it would
    cause is a row sharing the default build's notepad.o88 and so no longer
    assembling `apps/notepad` under the knob it exists for - green, and one
    gate poorer.  Reading the definition means a knob added to PKGSBDEF stops
    sharing on the next run.  An empty answer is a FAILURE below, not a
    default: it means the definition has moved and this can no longer tell.
    """
    txt = open(os.path.join(ROOT, "Makefile"), encoding="utf-8").read()
    m = re.search(r'^PKGSBDEF\s*:?=\s*(.*)$', txt, re.M)
    return set(re.findall(r'\$\(if\s+\$\((\w+)\)', m.group(1))) if m else set()


PKG_VARS = pkg_vars()


def makefile_knobs():
    """Every knob the Makefile stamps - its own $(KNOBS) list, read out.

    THE ROSTER IS DERIVED AND THE VALUES ARE THE HAND TABLE. The list below
    used to be the roster as well, and it covered 43 of the Makefile's 78:
    sixteen knobs were assembled by NO tier at all (ANIMOFF, CURFIX, FONT,
    STRAD, ...), fifteen only by a soak row that builds the knob for its own
    A/B (NOUIBLOCK, NOBLITCUT, NOCURDISK, DLJUNK, ...), three only by `make
    stkdiag` - and CLAUDE.md says of four of those that the knob is "the only
    thing keeping ... assembling", while none of them was in test-full. A
    hand roster is a list that goes stale silently; this reads $(KNOBS) so a
    knob added to the Makefile FAILS the matrix below until it has a row,
    rather than joining the unbuilt list.
    """
    txt = open(os.path.join(ROOT, "Makefile"), encoding="utf-8").read()
    m = re.search(r'^KNOBS\s*:=\s*\$\(strip\s+\$\(foreach\s+k,(.*?),\s*\\?'
                  r'\s*\$\(if\b', txt, re.M | re.S)
    if not m:
        return []
    return re.findall(r'[A-Z][A-Z0-9_]*', m.group(1).replace('\\', ' '))


# What every row passes: see the module docstring. Held here rather than spelt
# into build() so that the one place it is decided is the one place it reads.
NOWASTE = ["NOOVLCHK=1", "NOKERNSIZE=1"]

# (name, [make variables]) or (name, [make variables], target). The target is
# that build's own kernel unless the row names another - `small` has a target of
# its own because it is a whole second tree (its own drivers, its own Control
# Panel), and the rows below that say `boot360.bin` are the ones whose %ifdef
# arms are in the BOOT SECTOR. A knob that reaches only a DRIVER or a PACKAGE
# names that file: a `kernel.bin` row for PICOMEM (now NOPICOMEM) assembled a kernel the knob
# never touches and reported the sound driver's arm alive.
#
# THIS TABLE IS THE VALUE EACH KNOB NEEDS, not the roster: main() reads the
# roster out of the Makefile's $(KNOBS) and fails on any knob with no row here.
#
# A boot-sector row is not the same question as a kernel row and asking the
# kernel one is how four broken knobs shipped: `make FLOPPY1=1 kernel.bin`
# succeeds while `make FLOPPY1=1 boot360.bin` dies with `TIMES value -3 is
# negative`, because 510 bytes is a budget and every one of these spends some of
# it. boot360.bin DEPENDS on kernel.bin, so a boot row still covers the kernel
# and costs nothing extra.
KNOBS = [
    ("video-cga",   ["VIDEO=cga"]),
    ("video-herc",  ["VIDEO=herc", "HERCSEG=0x7000"]),
    ("video-ega",   ["VIDEO=ega"]),
    # VIDEO=mcga forces VID_MCGA (SPEC.md 39.35): mode 11h at 1bpp through the
    # mono renderer. It had no row until the plan's T1; tests/mcga.py boots it.
    ("video-mcga",  ["VIDEO=mcga"]),
    ("rtc-bios",    ["RTC=bios"]),
    ("rtc-none",    ["RTC=none"]),
    ("rtc-ns",      ["RTC=ns"]),
    ("rtc-at",      ["RTC=at"]),
    ("rtc-rp",      ["RTC=rp"]),
    ("ramkb-128",   ["RAMKB=128"], "boot360.bin"),   # RAM_KB reaches the SECTOR
    ("ramkb-104",   ["RAMKB=104"], "boot360.bin"),   # RAM_KB reaches the SECTOR
    ("floppy1",     ["FLOPPY1=1"], "boot360.bin"),
    ("diskcnt",     ["DISKCNT=1"]),
    ("diskal",      ["DISKAL=1"], "boot360.bin"),
    ("dirtyram",    ["DIRTYRAM=1"]),
    ("fsnostamp",   ["FSNOSTAMP=1"]),
    ("redrawfull",  ["REDRAWFULL=1"]),
    ("heapcompact", ["HEAPCOMPACT=0"]),
    ("fddprobe",    ["FDDPROBE=0"]),
    ("snapaudit",   ["SNAPAUDIT=1"]),
    ("dirw1",       ["DIRW1=1"]),
    # NOPICOMEM= reaches SOUND.DRV and nothing else (SNDDEF), so the target
    # is the driver: the row built kernel.bin for a year and assembled no arm.
    # The tier is the DEFAULT now (SPEC.md 34.10.3), so the arm this keeps
    # assembling is the driver WITHOUT it. PM_BASE/PM_SB_PORT are read only
    # with the tier in, which is the plain build, so their row sets nothing
    # else.
    ("nopicomem",   ["NOPICOMEM=1"], "sound.drv"),
    ("picomem-ports", ["PM_BASE=0x2A0", "PM_SB_PORT=0x220"],
     "sound.drv"),
    ("bootprof",    ["BOOTPROF=1"]),
    ("mouidslow",   ["MOUIDSLOW=1"]),
    ("trackrun",    ["TRACKRUN=1"], "boot360.bin"),
    # NOHDCYL= and HDCYLPROBE= reach HDD.DRV as well as the kernel (DRVDEF
    # and VIDDEF both), and the driver's arms (hdd.asm, mount.inc) are the
    # ones nothing else assembles - so the target is hdd.bin, which hangs
    # off KERNEL.SYS through hddtool.bin and boothd.bin and so builds the
    # knob's kernel on the way
    ("nohdcyl",     ["NOHDCYL=1"], "hdd.bin"),
    ("hdcylprobe",  ["HDCYLPROBE=1"], "hdd.bin"),
    # SPEC.md 18.93.1/18.93.2's instruments. BOOTMARK= puts a MARK expansion
    # into ~60 places in kmain that expand to NOTHING in every other build, so
    # nothing else assembles them; BOOTHALT= is the arm inside that macro;
    # BOOTSTOP= and NOPS2= are the boot sector's and mouse_init's own %ifdefs.
    # A boot that stops is exactly when these get reached for, which is the
    # worst moment to find out one of them no longer assembles.
    #
    # BOOTSTOP takes BOTH its arms, because they are not the same build: =2
    # defines BOOT_NOSPLASH and so compiles the splash call OUT, which pays for
    # itself, while =1 is pure addition to a sector that is already nearly full.
    # BOOTDIAG= is the diagnostic disk's (`make field`), and it is the largest
    # single spender in the sector.
    ("bootmark",    ["BOOTMARK=1"]),
    ("boothalt",    ["BOOTMARK=1", "BOOTHALT=20"]),
    # ...and BOOTMARK= with a knob that grows the LOADER: the MARKW sites and
    # DISKAL=1's 2,491-byte loader both draw on the blob. They were balanced
    # against kernel.asm's OVL_KNOBGIVE until SPEC.md 2.9.14 made the blob one
    # section; now they share one pool and this row is its fullest knob pair. boot360.bin, so pass 2's decoder arguments are what is
    # measured - the loader is one byte longer with them than with pass 1's.
    ("bootmark-diskal", ["BOOTMARK=1", "DISKAL=1"], "boot360.bin"),
    # ...and on kern_small, which is a different blob: SPEC.md 2.5.3.3 put
    # kmain's boot half in it, so every MARKW site is blob bytes, and the
    # shipped kern_small leaves the blob ~40 of them. What keeps these arms
    # assembling is 2.5.3.3.1's knob-only room (the mouse probe in the padded
    # window, the split 96 bytes lower) - and these rows are the only thing
    # that builds them: `make small` is the product, `covered()` counts
    # KERN_SMALL as built by it, and no other row pairs it with a knob.
    # BOOTPROF and MOUDIAG are here for the same reason: both were 14 and 1
    # bytes over the blob before that room existed.
    ("bootmark-small", ["KERN_SMALL=1", "BOOTMARK=1"]),
    ("boothalt-small", ["KERN_SMALL=1", "BOOTMARK=1", "BOOTHALT=20"]),
    ("bootprof-small", ["KERN_SMALL=1", "BOOTPROF=1"]),
    ("moudiag-small",  ["KERN_SMALL=1", "MOUDIAG=1"]),
    ("bootstop",    ["BOOTSTOP=2"], "boot360.bin"),
    ("bootstop1",   ["BOOTSTOP=1"], "boot360.bin"),
    ("bootdiag",    ["BOOTDIAG=1"], "boot360.bin"),
    ("nops2",       ["NOPS2=1"]),
    # QUANTUM= is stamp-tracked (SPEC.md 53.2.1's sub-tick) and its
    # %ifdef SCH_QUANTUM arm compiles in no other configuration - the same
    # sentence as every row above. 4 is the deepest setting, so it is the
    # one that keeps the divider arithmetic honest too.
    ("quantum",     ["QUANTUM=4"]),
    # SPEC.md 13.10.5's thumb drag SHIPS, so what needs keeping alive is the
    # configuration nobody builds: the reference kernel WITHOUT it, and the
    # rate constant, which only the second of these reaches.
    #
    # SINCE 13.10.5.4.1 THE RATE IS A PAIR, so there are two constants and
    # each knob reaches one: SBRATE= is the 8086 half (0 in every shipped
    # build) and SBRATE286= the 286 half (2 in every shipped build). The
    # reference arm is therefore `SBRATE286=0` and NOT `SBRATE=0` - that
    # second spelling builds what already ships and would report a pass for
    # a path nothing assembled, which is the failure the NOBAND row below
    # records at length.
    ("sbdragoff",   ["SBDRAGOFF=1"]),
    ("sbrate",      ["SBRATE=2"]),
    ("sbrate286",   ["SBRATE286=0"]),
    # ...and 13.10.5.4.2's PAUSE commit off, which is a third TRIGGER and not a
    # third value: SBIDLE=0 is the only build in which a hand that stops draws
    # nothing, so it is the only one that keeps that arm assembling.
    ("sbidle",      ["SBIDLE=0"]),
    # --- the four this table had no row for, which the soak found -----------
    # `MOUROUND=1` is MOUDIAG=1 plus SPEC.md 9.4.6.5's ROUND: the mouse's wire
    # counters go round a lap instead of saturating, so it is the kernel's and
    # the default target is right.
    ("mouround",    ["MOUROUND=1"]),
    # `KBDDIAG=1` (SPEC.md 9.8.1) records every IRQ1 and draws the ring on the
    # desktop; kernel-only, so the default target is right.
    ("kbddiag",     ["KBDDIAG=1"]),
    # `DPTROM=1` (SPEC.md 18.92) TAKES BOTH ARMS, for BOOTSTOP's reason: it
    # appends -DDPT_ROM to $(VIDDEF) *and* to $(BOOTDEF), so one target
    # assembles half of it. The kernel arm is the default and the sector arm
    # is boot360.bin, exactly as `trackrun` above.
    ("dptrom",      ["DPTROM=1"]),
    ("dptrom-boot", ["DPTROM=1"], "boot360.bin"),
    # ...and the two that reach **kern_dos** rather than the kernel, so their
    # target is `kerndos.bin` - the default would build a kernel the knob
    # never touched and report a pass for an arm nothing assembled, which is
    # PICOMEM's lesson above, one image along.
    # `NOKDKBD=1` is $(KDKBDDEF) = -DKD_NO_KBGUARD (SPEC.md 9.8): kern_dos's
    # int 09h left exactly as DOS leaves it.
    ("nokdkbd",     ["NOKDKBD=1"], "kerndos.bin"),
    # `DOSRMARK=1` (SPEC.md 96.49) reaches BOTH assemblies and the Makefile
    # says so in capitals: kernel/hbstub.inc is staged once by
    # kernel/hiber.inc and once by kerndos/kdresume.inc, and neither host can
    # reach the other's copy - so -DDOSR_MARK goes into $(VIDDEF) at
    # Makefile:555 and into $(KDSTKDIAGDEF) at 4939. Two rows, one per
    # assembly, or half the trace goes unassembled.
    ("dosrmark",    ["DOSRMARK=1"]),
    ("dosrmark-kd", ["DOSRMARK=1"], "kerndos.bin"),
    # `PICLOSE=` (docs/plans/KERN-MEGA-PLAN.md 14.64) is kern_mega's alone -
    # the reflection's real-mode window loses every pending 8259 edge - so
    # both of its arms are assembled ON kern_mega: 1 with the tick's lost-edge
    # watchdog (mega_kwd), 2 with it compiled out. tests/megapiclose.py is
    # the gate that uses them; these rows also assemble KERN_MEGA itself
    ("piclose",     ["KERN_MEGA=1", "PICLOSE=1"]),
    ("piclose-nowd", ["KERN_MEGA=1", "PICLOSE=2"]),
    # `MEGATRAP=1` is kern_mega's trap census (KERN-MEGA-PLAN 10.3, track 4;
    # `make megatrap` builds its tree, megatrap0 is its row) - here so the
    # arm keeps assembling.
    ("megatrap",    ["KERN_MEGA=1", "MEGATRAP=1"]),
    # `MEGADIAG=1` is kern_mega's field readings on the menu bar (KERN-MEGA-
    # PLAN 14.65; `make megadiag` builds its disks) - the NMI, RST, FDC
    # RESET, RFL, Q and DOSP lines, the native floppy's toasts and the
    # handoff record's hex, none of which a shipped kern_mega shows. Nothing
    # else assembles that arm. The kernel and HIBER.DRV both carry it
    # (hbm_d1why is hiber.inc's), so both are built.
    ("megadiag",    ["KERN_MEGA=1", "MEGADIAG=1"]),
    ("megadiag-hb", ["KERN_MEGA=1", "MEGADIAG=1"], "hiber.drv"),
    # `MEGAFDMASK=1` is kern_mega's A/B for the empty-drive freeze (KERN-
    # MEGA-PLAN 14.125; `make megafdmask` builds its disks): the native
    # floppy call with the option ROMs' IRQ lines masked. Nothing else
    # assembles that arm.
    ("megafdmask",  ["KERN_MEGA=1", "MEGAFDMASK=1"]),
    # The LOOK/measurement knobs, which nothing else builds at all. Each
    # switches a whole path in or out - and BAND is now the only thing that
    # assembles the COMPOSED title bar at all, because SPEC.md 5.9.6 sent it
    # back to a knob and no shipped kernel carries it. This row is therefore
    # the whole of what keeps kernel/band.inc, wm_title_band and wm_tsend
    # assembling; the fifteen-call path it replaces needs no row of its own,
    # being what every other build in this table draws.
    #
    # THE ROW FLIPPED WITH THE DEFAULT and had to: while the composer shipped,
    # `NOBAND=1` was what kept the fifteen calls alive here. A row left naming
    # the retired knob would have gone on passing - `make NOBAND=1` is a make
    # variable nothing reads, so it builds the DEFAULT kernel and reports a
    # pass for a configuration nobody assembled.
    ("band",        ["BAND=1"]),
    ("titlesnap",   ["TITLESNAP=1"]),
    ("fontslow",    ["FONTSLOW=1"]),     # SPEC.md 6.0.1: the copy verdict forced
    # SPLSTARS= is TITLESNAP's sentence one screen along - the loading screen's
    # animation A/B (SPEC.md 15.3.7) - and it carries a second reason this
    # roster is the only thing watching: its `.boot2` loader is the LARGEST in
    # the tree (the twinkle's tables and renderer, plus the compressed kernel's
    # decoder), so it is the build nearest the blob's one ceiling. It used to
    # need an OVL_AT of its own, then a blob sector of its own, then NOKZIP=1,
    # each because the blob was cut in two at a hand-set line (SPEC.md
    # 15.3.8.5, 15.3.8.5.2). SPEC.md 2.9.14 made the blob one section and the
    # knob's is a sector longer, so it builds with the compressed kernel like
    # every other knob and this row is the arm that keeps `BOOT2_SIZE >
    # BOOT2_PAD` honest at the top of its range.
    ("splstars",    ["SPLSTARS=1"]),
    # NOHEDGE= is the first knob in this table that reaches a DRIVER and not
    # the kernel, so it names a target of its own - SAVER.DRV - and the row
    # costs two files instead of a tree. It is SPEC.md 79.5.10's A/B: the
    # shipped sea reserves eight pixels at the right edge on Hercules so
    # 86Box's plain renderer has nothing to copy onto column 0, and this is the
    # only thing that assembles the unreserved arm. The behaviour half is
    # tests/fishedge.py, which pokes [sv_hlim] at RUNTIME rather than
    # rebuilding - so what is left for a build row is exactly what a build row
    # is for: does the other arm still assemble.
    ("nohedge",     ["NOHEDGE=1"], "saver.drv"),
    # ...and thirteen that reach a PACKAGE, all of them ArtfulType's
    # (SPEC.md 46.3, 46.4). Each is the A/B of one performance wave and, like
    # NOHEDGE above, THE ONLY THING THAT ASSEMBLES THE OTHER ARM: nothing
    # shipped compiles them, and the arms they keep alive are not dead code
    # but the version the wave replaced, which is what a soak row rebuilds to
    # compare pixels against. A row is half a second here because the target
    # is one package and not a tree, so they get one each rather than being
    # bundled: a bundle assembles every arm at once and then says only that
    # SOME arm broke.
    ("noatblit1",   ["NOATBLIT1=1"], "artful.o88"),
    ("noatfast",    ["NOATFAST=1"], "artful.o88"),
    ("noatwalk",    ["NOATWALK=1"], "artful.o88"),
    ("noatsbar",    ["NOATSBAR=1"], "artful.o88"),
    ("noatrow",     ["NOATROW=1"], "artful.o88"),
    ("noatblank",   ["NOATBLANK=1"], "artful.o88"),
    ("noatplain",   ["NOATPLAIN=1"], "artful.o88"),
    ("noatcx",      ["NOATCX=1"], "artful.o88"),
    ("noatrespan",  ["NOATRESPAN=1"], "artful.o88"),
    ("noatfetch",   ["NOATFETCH=1"], "artful.o88"),
    ("noatcell",    ["NOATCELL=1"], "artful.o88"),
    ("noattail",    ["NOATTAIL=1"], "artful.o88"),
    ("noatone",     ["NOATONE=1"], "artful.o88"),
    ("noatsu",      ["NOATSU=1"], "artful.o88"),
    # NOLIVESND= is the Video Player's (SPEC.md 98.3.10.1): Live with sound is
    # built in and this is the only thing that assembles the silent arm, which
    # tests/vidsound.py runs as its negative control. A package row, for
    # ArtfulType's reason.
    ("nolivesnd",   ["NOLIVESND=1"], "video.o88"),
    # ...and VPDIAG=, the player's field diagnostic on the info card (SPEC.md
    # 98.3): four lines a shipped player does not carry, so this is the only
    # thing that assembles them.
    ("vpdiag",      ["VPDIAG=1"], "video.o88"),
    # HFDIAG= and HFTRACE= are HTTPFS.DRV's field instruments (SPEC.md
    # 122.2.1): the read log, which reaches the page image as well - the
    # target builds httppage.bin on the way, with the define - and the verb
    # ring. Nothing shipped assembles either, and the read log is what a
    # report from a server this tree cannot reach is answered with.
    ("hfdiag",      ["HFDIAG=1"], "httpfs.drv"),
    ("hftrace",     ["HFTRACE=1"], "httpfs.drv"),
    # MOUDIAG= is SPEC.md 9.9.6's identify-window table drawn on the finished
    # desktop, and it had NO ROW HERE AT ALL until SPEC.md 2.9.12 - which is
    # how a short jump out of range inside the moved mouse cluster went
    # unfound. It is a knob exactly like the ones above: `%ifdef MOU_DIAG` code
    # in mouse.inc and ui.inc plus the whole of kernel/moudiag.inc, which no
    # ordinary build assembles, and it spends `.boot2` bytes as well as `.text`
    # ones - so it is a blob configuration too, not only a code one.
    #
    # `knobhd` (soak) builds it paired with BOOTPROF=1 and is not the pre-merge
    # gate; this row is, and it costs seconds.
    ("moudiag",     ["MOUDIAG=1"]),
    ("nounal",      ["NOUNAL=1"]),
    # NOVIDEXT= is SPEC.md 120.3's A/B: kern_big with no external renderer
    # hook, no VID_VESA kind and no VESA.DRV row - the kernel the hook's
    # resident cost is measured against, and the only build of its arms
    ("novidext",    ["NOVIDEXT=1"]),
    ("memgran256",  ["MEMGRAN=16"]),    # SPEC.md 50.2.1.1's DISK class
    ("lddiag",      ["LDDIAG=1"]),
    ("drvdiag",     ["DRVDIAG=1"]),
    # The three this PR added and nothing else names: NOFLUSHR is SPEC.md
    # 11.95.3's A/B for the right border alone, FATWGATE moves 18.8.2's heap
    # gate, FDDSLOW puts the pre-18.92 floppy timing back. None of them has a
    # gate in tests/ the way NOBLITCUT and FATWNONE do, so this roster is the
    # ONLY thing keeping them assembling - which is what this file is for.
    ("noflushr",    ["NOFLUSHR=1"]),
    ("fatwgate",    ["FATWGATE=64"]),
    ("fddslow",     ["FDDSLOW=1"]),
    # NOPLANE= is the same sentence as BAND one polarity over, and the
    # Makefile says so at its definition: it is "the only thing keeping the
    # run-only path assembling",
    # and that path is not dead code either - a FLAT row, a clipped blit and a
    # block hanging off the screen edge all take it. The A/B PERFORMANCE.md
    # Set 107 comes off is the other reason, and neither survives a build
    # failure nobody sees until they reach for it.
    ("noplane",     ["NOPLANE=1"]),
    # GFXAUDIT= is vga12.inc's gfx_aud counters - a whole %ifdef path, four
    # words of bss and a bump in every drawing primitive. Only a SOAK row
    # builds it (tests/gfxlk.py runs `make GFXAUDIT=1` itself), which is not
    # the pre-merge gate, and an instrument that stopped assembling is found
    # at the moment somebody needs it to answer a question.
    ("gfxaudit",    ["GFXAUDIT=1"]),
    # RARECNT= is the rare door's per-index and per-cell counters (SPEC.md
    # 20.3.4, kernel size pass 19's V7) - the reading that drew T5's hot/rare
    # line. No gate builds it at all, so it is GFXAUDIT's sentence with nobody
    # behind it: the instrument somebody reaches for the next time a cell
    # moves across the door, found broken at that moment.
    ("rarecnt",     ["RARECNT=1"]),
    # NOSEAMCUT= is SPEC.md 39.14.11's A/B: font_char's whole-cell drop at a
    # display seam, which the cut replaced. Its gate (tests/dispseam.py) builds
    # it - and that gate is on SOAK, which is not the pre-merge one, so this is
    # NOPLANE's sentence exactly: an A/B that stopped assembling is found at
    # the moment somebody reaches for it to tell a real fix from a null run.
    ("noseamcut",   ["NOSEAMCUT=1"]),
    # NOFDMEDIA= takes SPEC.md 38.10's MEDIA default out of the Standard File
    # chooser - kept assembling so the bytes stay one flag away.
    ("nofdmedia",   ["NOFDMEDIA=1"]),
    # COMPRESS= picks which decompressors the kernel carries
    # (docs/plans/O88-COMPRESSION-PLAN.md 12.7, SPEC.md 20.13.6). `both` SHIPS now,
    # so the rows here are the two SINGLE-format arms, and neither is the same
    # build: with one format assembled the dispatch is not there at all, and
    # the dispatch is where the first version had its bug - it never checked
    # AL, so a file in the other format would have been run through the wrong
    # decoder instead of refused. lz4-only is also what shipped for one cycle
    # and is what a size or speed A/B measures against.
    ("compress-lz4",  ["COMPRESS=lz4"]),
    ("compress-lzb",  ["COMPRESS=lzb"]),
    # NOKZIP=1 UNCOMPRESSES THE KERNEL (SPEC.md 2.9.13), which ships packed -
    # so this row is the arm nothing else builds, and its target is
    # `boothd.bin` because that is where the unpacked arm has code of its own
    # (2.9.13.5's %else). The PACKED arm needs no row at all: it is what every
    # other row in this matrix, and `all`, already builds.
    ("nokzip",        ["NOKZIP=1"], "boothd.bin"),
    # --- the thirty-five $(KNOBS) no tier assembled (see makefile_knobs) ---
    # Each value is the one its gate or its Makefile block documents; a knob
    # that takes a NUMBER is given the one the A/B uses (DLJUNK=0x61 is the
    # Packard Bell 286, FDDABSENT has an =2 arm of its own, THEMEDARK is 1
    # Dark and 2 Colour), and a knob that reaches a driver or a package names
    # that file for PICOMEM's reason above.
    ("kfz",         ["KFZ=1"]),
    ("instro",      ["INSTRO=1"]),
    ("keeph",       ["KEEPH=0"]),
    ("strad",       ["STRAD=all"]),
    ("heappark",    ["HEAPPARK=0"]),
    ("heapparklk",  ["HEAPPARKLK=0"]),
    ("fddabsent",   ["FDDABSENT=1"]),
    ("fddabsent2",  ["FDDABSENT=2"]),
    ("nosplit",     ["NOSPLIT=1"]),
    ("nosuoccl",    ["NOSUOCCL=1"]),
    ("sndsniff",    ["SNDSNIFF=sb"]),
    ("dragcache",   ["DRAGCACHE=0"]),
    ("fatwnone",    ["FATWNONE=1"]),
    ("scrollrow",   ["SCROLLROW=1"]),
    ("curfix",      ["CURFIX=1"]),
    ("font",        ["FONT=tallx"]),
    ("instchunk",   ["INSTCHUNK=1"], "hdd.drv"),
    ("instchunk-tool", ["INSTCHUNK=1"], "hddtool.drv"),
    ("animoff",     ["ANIMOFF=1"]),
    ("disink0",     ["DISINK0=1"]),
    ("themedark",   ["THEMEDARK=1"]),
    ("themedark2",  ["THEMEDARK=2"]),
    ("themedark3",  ["THEMEDARK=3"]),       # Windows (SPEC.md 76.14)
    # STKDIAG=1 refuses QUANTUM= (the Makefile's $(error)), so it is a row of
    # its own and never paired; NOMOUPRIV/NOCHAINPRIV are `make stkdiag`'s
    # arms 2 and 3 and were built by nothing in the suite.
    ("stkdiag",     ["STKDIAG=1"]),
    ("nomoupriv",   ["NOMOUPRIV=1"]),
    ("nochainpriv", ["NOCHAINPRIV=1"]),
    ("ethprof",     ["ETHPROF=1"], "ether.drv"),
    ("ftpdslow",    ["FTPDSLOW=1"], "ftpd.o88"),
    ("ftpdbg",      ["FTPDBG=1"], "ftpd.o88"),
    ("nosizesnap",  ["NOSIZESNAP=1"]),
    ("nocolfast",   ["NOCOLFAST=1"]),
    ("noblitcut",   ["NOBLITCUT=1"]),
    ("nouiblock",   ["NOUIBLOCK=1"]),
    ("nocurdisk",   ["NOCURDISK=1"]),
    ("nofddpark",   ["NOFDDPARK=1"]),
    ("mseloff",     ["MSELOFF=1"]),
    ("vgadirty",    ["VGADIRTY=1"]),
    # BOOT3-PLAN 4.2's runtime fence: tests/b3poison.py boots both
    ("b3poison",    ["B3POISON=1"]),
    ("b3poison-small", ["KERN_SMALL=1", "B3POISON=1"]),
    ("dljunk",      ["DLJUNK=0x61"], "boot360.bin"),
    # VXNOBANK= is kern_mega's VESA.DRV WITHOUT the direct bank registers
    # (SPEC.md 120.20): `vx_ident` is not assembled, so every card banks by the
    # reflected 4F05h as before - the switch for a field report that a card
    # misbehaves, and the A/B of the speed-up. A DRIVER target: the arm is
    # built into $(MEGADIR), which is megak/ under the private tree
    ("vxnobank",    ["VXNOBANK=1"], "megak/vesa.drv"),
]


# WIN16's -DW16_TRACE arm (SPEC.md 124.17.4), BOTH arms, packed. W16DEFS is a
# test define and not a $(KNOBS) knob (it has a stamp of its own,
# W16STAMP), so it rides in `extra` - which is why
# these are not KNOBS rows (t_nasm3 passes its own `extra`). The arm stopped
# assembling once without a word - its default ring outgrew the real-mode
# data segment and kern_mega's APP_MAX_SIZE - and the measure run of
# 2026-11-04 found it by needing it. Nothing else builds it.
W16ROWS = [
    ("w16trace",     [], "win16.o88", None, ["W16DEFS=-DW16_TRACE"]),
    ("w16tracemega", ["KERN_MEGA=1"], "megak/apps/win16.o88", None,
     ["W16DEFS=-DW16_TRACE"]),
]


def covered(knob):
    """Does some row build this knob? The two PRODUCT builds are their own
    targets below - `make small` and `make emu` - because each is a whole
    second tree with a disk of its own rather than a %ifdef arm, and building
    only their kernels would leave the Makefile machinery that assembles the
    disk uncovered. That machinery is exactly where kern_emu broke first: its
    build directory is named by a target-specific `:=`, which reads empty if
    the variable is defined further down the file."""
    if knob in ("KERN_SMALL", "KERN_EMU"):
        return True
    return any(v.split("=")[0] == knob for row in KNOBS for v in row[1])


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def shares(variables):
    """...and whether THIS row may take the default build's packages."""
    return not ({v.split("=")[0] for v in variables} & PKG_VARS)


def build(name, variables, target="kernel.bin", shared=None, extra=()):
    """Assemble ONE knob arm, out of tree, and say whether nasm took it.

    `shared` is the directory the sharing rows take their four packages and
    associco.inc from, and the directory the `bm-<name>` build lands beside.
    It defaults to the RUN'S TREE, which is what every row here wants; a
    caller passes its own when the packages it must share are not that tree's
    - `tests/unit/t_nasm3.py` builds the whole shipped set with a DIFFERENT
    ASSEMBLER first and then has to share ITS packages, or the sharing rows
    would take nasm 2's and the arm under test would be half-answered.

    `extra` goes on the make line ahead of the knob, for a variable that is
    not one - `NASM=` is the only caller today. It is deliberately not folded
    into `variables`: that list is what `shares()` and the stale-knob check
    read, and a make variable the Makefile does not stamp in $(KNOBS) would
    fail both.
    """
    # INSIDE THE RUN'S TREE, both ways (see ICODIR in the header). `at` is the
    # identity function with $OS88_TREE unset, so an interactive run is
    # exactly as it was.
    if shared is None:
        shared = os.path.relpath(os88build.at("build"), ROOT)
    out = os.path.join(ROOT, shared, "bm-" + name)
    cmd = ["make", "BUILD=" + os.path.relpath(out, ROOT)] + NOWASTE + \
          list(extra) + \
          (["ICODIR=" + shared] if shares(variables) else []) + variables + \
          [os.path.relpath(os.path.join(out, target), ROOT)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    ok = r.returncode == 0 and os.path.exists(os.path.join(out, target))
    size = os.path.getsize(os.path.join(out, target)) if ok else 0
    # THE LINES THAT SAY WHY, not the last six. A knob build ENDS with
    # kernsize's "BUILT WITH A KNOB" banner and os88mod's five-line module
    # table, so a tail capture returns those and the actual error has scrolled
    # past - this row reported three failures whose whole message was advice
    # about rebuilding. os88build._why picks make's and nasm's own error
    # forms out; it is shared so that the next capture does not learn this
    # again (tools/os88build.py, docs/plans/SOAK-PARALLEL.md 14.3).
    err = "" if ok else os88build._why(r.stdout, r.stderr)
    shutil.rmtree(out, ignore_errors=True)
    return name, ok, size, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=min(4, os.cpu_count() or 2))
    a = ap.parse_args()

    # THE KERNEL THE RUN READS, which under a frozen soak is the tree's and
    # not `build/`'s (docs/plans/SOAK-PARALLEL.md 14.2). Guarding the operator's
    # copy would be guarding the one directory this row is no longer allowed
    # to touch, and leaving the one it could actually clobber unwatched.
    shipped = os88build.at("build/kernel.bin")
    before = md5(shipped) if os.path.exists(shipped) else None

    # The sharing above is only as good as the list it is withheld for, and
    # that list is READ rather than kept - so an empty read is the failure,
    # long before a row can quietly stop assembling a package arm.
    check(bool(PKG_VARS), "the package-knob list still reads out of the Makefile",
          "PKG_VARS is derived from $(PKGSBDEF); an empty answer means that "
          "definition has moved, and every row would then share the default "
          "build's packages - including the ones whose knob reaches one",
          got=repr(sorted(PKG_VARS)), want="a non-empty set of make variables")

    # THE ROSTER, read out of the Makefile. Every knob it stamps must have a
    # row in KNOBS above (or be kern_small, built below), so a knob added to
    # $(KNOBS) fails here on the day it is added rather than rotting unbuilt.
    roster = makefile_knobs()
    check(len(roster) >= 60,
          "the knob roster still reads out of the Makefile's $(KNOBS) (%d)"
          % len(roster),
          "the regex over `KNOBS := $(strip $(foreach k,...` found nothing or "
          "next to nothing; the definition has moved, and every knob would "
          "then be 'covered' by an empty list", got=roster, want=">= 60 knobs")
    unbuilt = [k for k in roster if not covered(k)]
    check(not unbuilt, "every knob in $(KNOBS) has a row in this matrix",
          "a knob with no row is a %ifdef arm nothing assembles - give it a "
          "row in KNOBS with the value its gate uses, and the target it "
          "reaches if that is a driver or a package rather than the kernel",
          got=unbuilt, want="[]")
    stale = sorted({v.split("=")[0] for row in KNOBS for v in row[1]}
                   - set(roster))
    check(not stale, "no row names a variable the Makefile no longer stamps",
          "`make NOBAND=1` is a make variable nothing reads - it builds the "
          "DEFAULT kernel and reports a pass for a configuration nobody "
          "assembled, which is how that row once went green for a retired "
          "knob", got=stale, want="[]")

    # THE OVERLAY GATE, ONCE. Every row is built with NOOVLCHK=1, and this is
    # the other half of that bargain: the gate runs over exactly the source all
    # 43 of them assemble, and a failure here fails the matrix the same way a
    # failure inside one of the builds used to.
    r = subprocess.run(["python3", "tools/os88ovlchk.py"], cwd=ROOT,
                       capture_output=True, text=True, timeout=300)
    check(r.returncode == 0, "os88ovlchk passes over the source every row assembles",
          "the rows are built with NOOVLCHK=1, so this run is the gate for all "
          "of them - it reads tracked source and expands no %ifdef, which is "
          "what makes one run cover every knob",
          got="\n".join((r.stdout + r.stderr).strip().splitlines()[-8:]), want="exit 0")

    # ...and the packages the sharing rows are about to name. `all` has usually
    # built these already and this is then a no-op; asking for them by name is
    # what stops a row dying with "No rule to make target build/paint.o88" on a
    # tree where it has not.
    #
    # DECLARED, NOT BUILT HERE (docs/plans/SOAK-PARALLEL.md 17.4): it was a
    # `make -j build/associco.inc` in the SHARED tree, which under a frozen
    # soak rebuilt the operator's build/ while every row read the run's own -
    # and the ICODIR above already points at the run's. The row's `wants=`
    # has the runner build it into the right tree before any row starts, and
    # standalone os88fixture builds it here as before.
    os88fixture.need("build/associco.inc")
    check(os.path.exists(os88build.at("build/associco.inc")),
          "the shared packages and associco.inc are present",
          "every row that does not touch a package build takes these from "
          "build/ instead of rebuilding four byte-identical packages of its own",
          got="absent", want="present")

    sizes = {}
    # ONE pool for the knob rows and WIN16's trace rows, so the two package
    # builds overlap the knob kernels rather than queueing behind them.
    rows = [(kv, False) for kv in KNOBS] + [(kv, True) for kv in W16ROWS]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.j) as ex:
        for (name, ok, size, err), w16 in ex.map(
                lambda r: (build(*r[0]), r[1]), rows):
            if w16:
                check(ok, "make %s (WIN16 -DW16_TRACE) assembles and packs" % name,
                      "the trace arm is the only way to see what a Win16 "
                      "program asked for last; its ring shares the package's "
                      "one data segment (real mode) / APP_MAX_SIZE (kern_mega) "
                      "with everything WIN16 grows by, and overflows without a "
                      "default build noticing - lower W16_TRN's default "
                      "(SPEC.md 124.17.4)", got=err or "no package produced",
                      want="a package")
                continue
            check(ok, "make %s assembles" % name,
                  "a %ifdef arm that no ordinary build compiles has fallen behind "
                  "a rename - and it takes the gate that uses it with it",
                  got=err or "no kernel produced", want="a kernel")
            if ok:
                sizes[name] = size

    # kern_small is a whole second tree, so it gets the real target - IN A
    # PRIVATE BUILD DIRECTORY, which is what removed the restore build that
    # used to follow it.
    #
    # The paragraph here used to explain why: `make small` shares build/ with
    # the default build - SMALLDRIVERS are the same `build/*.drv` paths - and
    # it is a target-specific `KMODDIR` away from restamping one of them for
    # the SMALL kernel. Measured at the time: it left `build/hddtool.drv`
    # disagreeing with the copy already on the shipped images, and a later
    # plain `make` did not put it back, because the file was newer than its
    # sources. The matrix therefore ran a whole second `make -j` afterwards to
    # put the tree back.
    #
    # `make BUILD=<dir> small` writes NONE of that - verified, hddtool.drv
    # included - so there is nothing to restore, the restore build is gone,
    # and this file no longer dirties the tree at all. That last part is what
    # lets the row drop `builds=True` and run beside the emulator rows.
    try:
        small = os88build.tree(targets=("small",))
        ok, err = True, ""
    except RuntimeError as e:
        ok, err = False, str(e)[-800:]
    check(ok, "make small (kern_small) builds",
          "SPEC.md 62.9.15: the 128-256KB machine's kernel is a different binary "
          "with its own budget and whole features compiled out. `all` does not "
          "build it, so nothing catches this until a release",
          got=err, want="exit 0")
    if ok:
        check(os.path.exists(small.img("small360.img")),
              "...and it produced its floppy",
              "a `small` that exits 0 and writes no image is a target whose "
              "prerequisites have moved",
              got=small.dir, want="small360.img")

    # ...and kern_emu is the third product (SPEC.md 9.11.7): kern_big PLUS the
    # VMware absolute pointer, for v86 in a browser and for a desktop
    # hypervisor. `all` does not build it either, and it is the only thing
    # that assembles vmmouse.inc, vmmabi.inc's kernel half and every
    # %ifdef KERN_EMU arm in driver.inc, sched.inc and kernel.asm - which is
    # the whole resident half of a feature whose gate NOTHING ELSE COMPILES.
    # It builds the DISK and not just the kernel, because build/emu.img is
    # what a browser boots and because the sub-make, $(EMUDRIVERS) and the
    # target-specific $(KMODDIR) that cuts the on-demand modules out of the
    # emu kernel are all machinery no other target exercises.
    #
    # IN A PRIVATE TREE, like `small` above and for its reason: `emu:` is
    # `$(BUILD)/emu.img`, so run in ROOT it writes the shared build/ - which
    # is what the restore build under it used to exist for, and what this
    # file no longer does at all. `_key` includes the targets, so this gets a
    # directory of its own rather than sharing `small`'s.
    try:
        emu = os88build.tree(targets=("emu",))
        eok, eerr = True, ""
    except RuntimeError as e:
        eok, eerr = False, str(e)[-800:]
    check(eok, "make emu (kern_emu) builds",
          "SPEC.md 9.11.7: the emulator kernel is kern_big plus SPEC.md 9.11's "
          "absolute pointer, and it is the only build that compiles that "
          "feature at all. `all` does not build it, so nothing catches a "
          "rename inside %ifdef KERN_EMU until somebody boots the browser",
          got=eerr, want="exit 0")
    if eok:
        check(os.path.exists(emu.img("emu.img")),
              "...and it produced its floppy",
              "build/emu.img is what a browser boots; a target that exits 0 "
              "and writes no image has lost a prerequisite",
              got=emu.dir, want="emu.img")

    if before:
        check(md5(shipped) == before, "the shipped kernel was not clobbered",
              "a knob build landing in build/ puts a kernel that boots the wrong "
              "adapter on top of the shipped one, and nothing afterwards says so "
              "(CLAUDE.md's cgak note)")

    print("t_buildmatrix: %d knob builds + kern_small + kern_emu (%d shared "
          "the default "
          "build's packages, %d built their own: %s)"
          % (len(sizes), sum(1 for k in KNOBS if shares(k[1])),
             sum(1 for k in KNOBS if not shares(k[1])),
             ", ".join(sorted(k[0] for k in KNOBS if not shares(k[1]))) or "none"))
    done("t_buildmatrix")


if __name__ == "__main__":
    main()
