#!/usr/bin/env python3
"""kernsize - what this change cost the kernel, per section and in rungs.

Run by `make` after the kernel assembles. It prints five lines and NEVER
fails the build: the guards in kernel/kernel.asm are what refuse an overrun,
and this is the thing that tells you how close you came.

WHY IT EXISTS.  docs/KERNEL-MEMORY.md's numbers went three budget moves stale
once, and one step stale again while this tool was being written - because
every one of them had to be produced by hand, by bisecting a constant or by
injecting a %warning probe into a copy of kernel.asm.  A number nobody can
produce in one command is a number that stops being produced.

WHAT IT REPORTS, and why it is not just "the total".  The footprint moves in
512-byte RUNGS: .text and .bss share one, .cold has its own, .lowbss and task
0's stack a third.  A change that adds 90 bytes to .text usually moves the
footprint by ZERO - and that is not the same thing as costing nothing.  It
spends 90 bytes of the rung's remaining slack, and the next feature is the
one that finds the rung full and pays the whole 512.  So the report leads
with the per-section bytes and the SUM, and names the slack left in each
rung; a crossing is called out separately because it is the moment the
machine's RAM actually changes.

A KNOB BUILD measures the kernel that knob produces, so `make VIDEO=cga` and
friends pass their own -D flags straight through - a report that described a
different binary from the one on disk would be worse than none.  --bless
refuses them for the same reason: the baseline is the shipped kernel.

PER-MODULE (--modules) is the same measurement one level down: 33 includes,
bracketed with bare labels in each of the five sections, so every byte of
`.text` and `.cold` is attributed to the file that emitted it.  It costs the
SHIPPED KERNEL NOTHING and does not merely claim so - the markers go into a
temporary copy, never into kernel/kernel.asm, and the tool assembles BOTH and
refuses to report unless the two binaries are byte-for-byte identical.  A
measurement that can perturb what it measures is not one.

USAGE
    tools/kernsize.py                  report against the baseline
    tools/kernsize.py --modules        the per-module attribution
    tools/kernsize.py --bless          rewrite baseline AND tables to match
    tools/kernsize.py --json           machine-readable, no baseline needed

A BUDGET MOVE IS REPORTED SEPARATELY from a size move, and that is not a
formatting choice.  `KERN_BUDGET` is a decision somebody takes with whoever
asked for the feature (CLAUDE.md's memory rule); `KERN_SIZE` is what the
assembler answered.  This report compared only their difference until
tests/unit/t_kernbudget.py went looking, so a raise read as the kernel having
got smaller, and docs/KERNEL-MEMORY.md fell two moves behind with every run
saying nothing.

The baseline lives in docs/KERNEL-MEMORY.md between the kernsize markers, so
that the document's headline figures cannot drift from the build without the
next `make` saying so.  Bless it in the same commit as the change.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNEL = os.path.join(ROOT, "kernel", "kernel.asm")

# The build directory, which is NOT always build/: `make small` and the
# per-typeface targets (SPEC.md 6.2) run a sub-make with BUILD= pointed
# somewhere else, and the generated includes the kernel needs - associco.inc
# always, font8x8.inc under FONT= - are in THAT directory.  Assuming build/
# measured the wrong kernel for `small` silently and could not assemble a
# baked-font one at all.  --build is how the Makefile says which.
BUILDDIR = os.path.join(ROOT, "build")
# ...and where associco.inc is, which since the Makefile's ICODIR need not be
# the same directory: a knob build that only wants a knob KERNEL takes that
# include from the default build rather than rebuilding four byte-identical
# packages for it. This tool RE-ASSEMBLES the kernel to measure it, so it needs
# the same include path the Makefile used or nasm cannot find the file - which
# arrives here as a JSON decode error in whoever called --json.
ICODIR = None
DOC = os.path.join(ROOT, "docs", "KERNEL-MEMORY.md")
BEGIN = "<!-- kernsize:begin -->"
END = "<!-- kernsize:end -->"

# --- the two builds (docs/history/KERN-SPLIT-PLAN.md) --------------------------------
# kern_big and kern_small are two kernels off one tree, and BOTH ARE SHIPPED
# PRODUCTS - big by default, small for the 128KB floor. That makes the variant
# a different kind of flag from every other -D this script forwards:
#
#   VIDEO=cga, DISKCNT=1, REDRAWFULL=1 ... are KNOBS. They produce a kernel
#   nobody ships, so blessing one would write a baseline describing a binary
#   that does not exist on any disk, and --bless refuses them.
#
#   KERN_BIG / KERN_SMALL / KERN_EMU are VARIANTS. Each has a baseline of its
#   own, and each is blessable, because each IS a shipped kernel.
#
# Conflating the two is the bug this section exists to prevent: with one flat
# baseline, `make KERN_SMALL=1` reported small's sections against big's
# figures and every line was a delta of the difference between the products -
# noise that looks exactly like a regression, in the build that is supposed to
# be defended byte by byte.
# ...and kern_emu is the THIRD (SPEC.md 9.11.7): kern_big plus SPEC.md 9.11's
# absolute pointer, for v86 in a browser and for a desktop hypervisor. It is a
# shipped product on the same terms - somebody boots it, it has a baseline and
# it is blessable - so it is a VARIANT and not a knob.
#
# **ITS COMMAND LINE CARRIES BOTH -DKERN_BIG AND -DKERN_EMU**, because the
# build is additive (Makefile, kernel.asm): kern_emu IS kern_big with a file
# switched on. So the order of this dict is load-bearing in a way the two-way
# version never had to be - a plain left-to-right scan over nasm_args would
# answer "big" for a kern_emu line, report its sections against kern_big's
# baseline, and show the absolute pointer as a +384 regression in the shipped
# kernel. variant_of therefore checks the NARROWEST name first, which is
# what the sorted-by-specificity tuple below is for.
# ...and kern_mega is a FOURTH: the 286+ protected-mode kernel
# (docs/plans/KERN-MEGA-PLAN.md), built by `make mega` with -DKERN_BIG
# -DKERN_MEGA into build/megak/. Its line carries KERN_BIG too (it is
# kern_big's tree plus mega.inc), so -DKERN_MEGA is checked FIRST for
# -DKERN_EMU's reason. It was a KERN_KNOB build until kern_mega size pass 1
# and is a budgeted, blessable variant now (docs/plans/completed/msp1/
# megabudget.md) - but its budget is on a different quantity: not KERN_SIZE,
# which is a boot-time transient there, but `mres`, what stays resident in
# CONVENTIONAL memory once `.cold` and `.mega` are above 1MB (kernel.asm rule
# 4, MEGA_RESIDENT). So its report keeps a shape of its own: the 64KB
# segment, the resident figure against KERN_BUDGET, and the boot ceiling
# (KERN-MEGA-HANDOFF Track 6, KERN-MEGA-PLAN 14.45: this tool used to print
# kern_big's sizes for `--build build/megak`, labelled as kern_big's)
VARIANTS = ("big", "small", "emu", "mega")
VARIANT_DEFS = {"-DKERN_BIG": "big", "-DKERN_SMALL": "small",
                "-DKERN_EMU": "emu", "-DKERN_MEGA": "mega"}
MEGA_DEFS = ["-DKERN_BIG", "-DKERN_MEGA"]   # the Makefile's
# most specific first: -DKERN_EMU implies -DKERN_BIG and must win over it
VARIANT_ORDER = ("-DKERN_MEGA", "-DKERN_EMU", "-DKERN_SMALL", "-DKERN_BIG")


def variant_of(nasm_args):
    """Which product is this? Defaults to big, as the Makefile does."""
    for want in VARIANT_ORDER:
        if want in nasm_args:
            return VARIANT_DEFS[want]
    return "big"


def knob_args(nasm_args):
    """The args that make this a KNOB build rather than a shipped variant."""
    return [x for x in nasm_args if x not in VARIANT_DEFS]


def is_mega_tree(build):
    """Whether BUILD's kernel is kern_mega's: its map names mega_enter."""
    try:
        with open(os.path.join(build, "kernel.map"), errors="replace") as f:
            return any(re.search(r"\bmega_enter\s*$", line) for line in f)
    except OSError:
        return False

# The sections an author can actually move a byte into, in the order the
# ladder lays them out.  The two overlay halves are here because they have to
# be watched, not because they cost anything: `boot2` is the whole boot blob -
# the loader, the splash and the overlay's blob half, one section since SPEC.md
# 2.9.14 - and is given back at spl_finish; `ovl` lands in the FAT window and
# is overwritten by the first mount (SPEC.md 2.5, 2.5.3), so neither has a rung
# of its own. Each still has a ceiling - see the guards on BOOT2_SIZE and
# OVL_SIZE.
SECTIONS = ("text", "bss", "cold", "vga", "lowbss", "vgabuf", "boot2", "ovl")

# Which rung each section rounds into.  .text and .bss share one; that is why
# a byte moved from .bss to .lowbss can cost 512 rather than saving anything
# (docs/KERNEL-MEMORY.md, "Which guard binds").
RUNGS = (
    ("image", ("text", "bss"), "imgpara"),
    ("cold", ("cold",), "coldpara"),
    ("low", ("lowbss", "stk0"), "lowpara"),
    ("vgabuf", ("vgabuf",), "vgabufpara"),
)

# ...and a LADDER_PACK kernel's (docs/plans/MOVABLE-COLD-PLAN.md 5): the top
# of the ladder - LOW, `.cold` and `.vgabuf` - is packed to the paragraph and
# rounds to 512 ONCE, at KERN_END, so it is one rung and not three. The kernel
# says which with `toppara` (0 on a kernel with rungs, and absent from a
# baseline taken before it, which then reads as the three rungs' sum).
#
# ...and since kernel size pass 19 the IMAGE is not a rung either: KIMG_PARA
# rounds `.text` + `.bss` to the paragraph, because the two fixed disk buffers
# above it need only not straddle a 64KB DMA page (SPEC.md 2.1.1, guard 6)
# rather than a 512-byte base. So a LADDER_PACK kernel is ONE rung, KERNEL_SEG
# to KERN_END, and the FAT window (a fixed size) is a member of it.
RUNGS_PACK = (
    ("kernel", ("text", "bss", "fat", "lowbss", "stk0", "vga", "cold",
                "vgabuf"), "kernpara"),
)

# ...and therefore the sections a rung CHARGES for, which is not SECTIONS:
# neither overlay half is charged to a rung at all (SPEC.md 2.5, 2.5.3), so
# counting `.boot2` or `.ovl` in the spend would price a change that only moved
# overlay code as if it had eaten the image rung's slack.  Derived
# from RUNGS rather than written out, so the two cannot drift apart.
RUNG_SECTIONS = tuple(dict.fromkeys(
    s for _, members, _ in RUNGS for s in members))

# --- the per-module pass ------------------------------------------------------
MODS_BEGIN = "<!-- BEGIN generated table -->"
MODS_END = "<!-- END generated table -->"
THEMES_BEGIN = "<!-- kernsize:themes -->"
THEMES_END = "<!-- /kernsize:themes -->"
# The same, per module, plus `.boot2`: splash.inc has no section directive
# of its own and takes the `.boot2` it is included at (SPEC.md 2.9.4), so
# without it here a 967-byte module reports as costing nothing.
MOD_SECTIONS = ("text", "bss", "lowbss", "vgabuf", "cold", "ovl", "boot2")
# ...AND `kernel.asm`'s OWN `.boot2` FIGURE IS ALMOST ALL boot/boot2.asm.
# Stage 2 is `%include`d at the FOOT of kernel.asm, below the last module this
# brackets, so it lands in the residual: of kernel.asm's `.boot2` row, all but
# a three-byte `jmp` is the loader.  That is not a defect to fix here - the
# bracketing is by kernel.asm's %include lines and boot2.asm has none of its
# own - but it is worth knowing before quoting the row, because boot/boot2.asm
# is the one file in the tree where a byte is genuinely delicate (SPEC.md
# 2.9.6's blob ceiling) and it has no row.
INCLUDE = re.compile(r'^%include\s+"([\w.]+)"')
# Column 0 only, which is where every one of kernel.asm's own switches sits -
# a `section` inside a module is that module's business and it has to hand
# .text back (SPEC.md 4).  None of kernel.asm's is inside a %if, and the
# binary compare in measure_modules() is what says so on every run.
SECTION = re.compile(r'^section\s+\.(\w+)')
RESIDUAL = "kernel.asm"

# How the modules group, for the theme table.  This lives here rather than in
# the document because it is a JUDGEMENT and the numbers are not: a module
# with no theme stops the report and names itself, which is the right amount
# of friction for something that happens once every few years.
#
# `fprog.inc` is window furniture and not the file system, even though it
# exists entirely for file operations: it is a widget in the menu bar
# (SPEC.md 12.8), and the theme is about where the code lives in the design.
THEMES = (
    # diskops.inc (SPEC.md 18.99) is the file system's and not hardware's for
    # fprog.inc's reason turned around: it drives int 13h directly and knows
    # nothing about FAT, but what it IS to a reader is a File Manager command
    # on a volume, which is where disk.inc and diskw.inc already live.
    # dskwin.inc (SPEC.md 2.1.2) is the file system's too, and it is worth
    # saying why it is a file at all: it holds no code, only the mount-owned
    # `.lowbss` window and the four constants that size it, and it exists
    # because that window's ADDRESS is load-bearing - a reservation is placed
    # by the order its file is included, so it has to be the first one. So
    # 3,584 bytes of `.lowbss` moved off disk.inc's row and onto this one
    # without a byte moving in the machine.
    # lz.inc (docs/plans/O88-COMPRESSION-PLAN.md) is the file system's, and it is
    # worth saying why rather than putting it under "the machine": what it is
    # to a reader is a step in READING A FILE. Every caller it has is a loader
    # - loader.inc for a package image, driver.inc for a .DRV, diskw.inc for
    # an ordinary file - and the only thing it does for a package is arrive
    # between the sectors and the bytes.
    # compress.inc (SPEC.md 20.15) is here with lz.inc and for the same
    # reading: it is a step in WRITING a file. Its row is 0 in every section
    # this report tracks, and correctly - the whole file is `.modl`, part of
    # the cloner's image, which os88mod.py cuts out of kernel.bin into
    # DISKOPS.DRV, so the only thing it costs a machine is files.inc's thunk.
    # ascw.inc (SPEC.md 54.7.6.4) is compress.inc's shape beside assoc.inc:
    # the ASSOC.DAT flush is FORMAT.DRV's fifth entry, all of it image, and
    # its resident half is the one `dw` on diskw.inc's row.
    # fsck.inc (SPEC.md 118.14) is System Check: FSCHECK.DRV's image is cut
    # out, and what stays is `osapi_vol_check`'s door and its `.bss`.
    ("the file system, end to end",
     ("disk.inc", "dskwin.inc", "diskw.inc", "files.inc", "filecp.inc",
      "fdlg.inc", "loader.inc", "assoc.inc", "ascw.inc", "diskops.inc",
      "lz.inc", "compress.inc", "fsck.inc")),
    # deskmod.inc (SPEC.md 11.103.10) is the same shape: DESK.DRV's image is
    # cut out, and what stays is the 16-byte QUERY thunk in `.cold`.
    # extmod.inc (SPEC.md 39.19.6) goes beside dockmod.inc for dockmod's
    # reason: nearly all of it is EXTD.DRV's image, cut out of kernel.bin, and
    # what it is to a reader is where a WINDOW lands on a second display. Its
    # row is not zero - exf_sync, the load/drop reconciler, is 35 bytes of
    # `.cold` - so it is not IMAGE_ONLY in tests/unit/t_kernmods.py either.
    # stikmenu.inc (SPEC.md 110.12) is the Sticky Apps menu: STIKMENU.DRV's
    # image is cut out, and its two `.cold` thunks are what stays - a MENU,
    # so it goes beside menu.inc. wallmod.inc (SPEC.md 136) is WALL.DRV, the
    # desktop's wallpaper - the DESK's ground, so it goes beside desk.inc. Its
    # image is cut out too; what its row measures is kernel.asm's `mod_fpt`
    # words and MODFP slot blocks, which follow it and so are charged to it
    # (cpwide.inc's row carried them until wallmod.inc's %include came last).
    ("the window system and its furniture",
     ("wm.inc", "ui.inc", "menu.inc", "stikmenu.inc", "instance.inc", "desk.inc", "wallmod.inc", "desksc.inc", "dock.inc", "dockmod.inc",
      "extmod.inc", "winmod.inc", "deskmod.inc", "fsx.inc", "clip.inc",
      "fprog.inc", "toast.inc")),
    # moudiag.inc (SPEC.md 9.4.4) goes with the mouse and NOT with
    # bootprof.inc below, although both are knob-only: what it records is what
    # mouse_init's identify window saw, so a byte it grows is the mouse's
    # question. It is 0 in a shipped build either way.
    # vmmouse.inc (SPEC.md 9.11) goes with the mouse and not with driver.inc,
    # although it is a row, a dispatch and a boot attach: what a byte it grows
    # is is the POINTER's question, and its other half - the 386 protocol
    # itself - is VMMOUSE.DRV and weighs nothing here at all. xmem.inc is the
    # same shape one subject over, and is already on this row.
    # SINCE SPEC.md 9.11.7 IT IS 0 IN TWO OF THE THREE PRODUCTS, moudiag.inc's
    # shape rather than xmem.inc's: the whole file is inside %ifdef KERN_EMU,
    # so it weighs nothing on kern_big or kern_small and its bytes appear on
    # the emu variant's row alone.
    # kbddiag.inc (SPEC.md 9.8.1) is moudiag.inc's shape for the keyboard:
    # knob-only (`make KBDDIAG=1`), 0 in every shipped build, and what a byte
    # it grows is is the input hardware's question.
    ("hardware: drivers, clock, mouse, sound, CPU, XMS",
     ("mouse.inc", "keyboard.inc", "mouproto.inc", "moudiag.inc", "kbddiag.inc", "vmmouse.inc", "clock.inc",
      "driver.inc", "hiber.inc", "snd.inc", "serial.inc", "cpudet.inc", "xmem.inc")),
    # mouproto.inc (SPEC.md 9.5) goes beside mouse.inc, and it always MEASURES
    # ZERO: it is the serial packet's arithmetic as a macro, so its bytes are
    # charged to the expansion site inside mou_byte. It is listed anyway
    # because render_themes DROPS what it cannot place, so a module missing
    # from this table makes the theme total stop agreeing with the module
    # table - which is what tests/unit/t_kernmods.py's last check is for.
    # blank.inc (SPEC.md 64) is here and not under hardware, although all it
    # does is write a video port: what it owns is whether the SIGNAL is on,
    # which is a property of the adapter the rest of this group programs.
    ("drawing: adapters, primitives, glyphs, icons",
     ("vga12.inc", "softgfx.inc", "font.inc", "band.inc", "icons.inc",
      "viddet.inc", "vidsel.inc", "vidext.inc", "splash.inc", "blank.inc")),
    # bootprof.inc (SPEC.md 15.5) is here because what it measures is kmain's
    # own phase sequence, which lives in kernel.asm - and because it is not in
    # a shipped build at all (`make BOOTPROF=1`), so no other theme's figure
    # should move when it is compiled in. stkdiag.inc
    # (docs/plans/completed/STACK-SLOTS-PLAN.md 10) is here for both halves of that: what it
    # measures is sch_isr's own chain to the ROM, and `make STKDIAG=1` is the
    # only build that has it. boot3.inc (SPEC.md 2.9.15) is here because it is
    # kernel.asm's own boot ladder moved into `.boot3`: what it leaves in the
    # resident sections is the frame round bodies kernel.asm used to hold, and
    # the two trade bytes with each other on every BOOT3 change.
    ("the kernel proper: API table, heap, scheduler, events",
     (RESIDUAL, "memory.inc", "sched.inc", "events.inc", "mod.inc",
      "bootprof.inc", "stkdiag.inc", "boot3.inc")),
    ("the Control Panel", ("ctrl.inc", "cpwlay.inc", "cpwide.inc", "cpwkit.inc",
                           "cpw_drv.inc", "cpw_vid.inc", "cpw_thm.inc")),
    # mega.inc is 0 in every variant but kern_mega's, where it is the whole of
    # what that kernel adds (megados.inc, the DOS park, is %include'd from it
    # and lands on its row). Listed so `--modules -DKERN_MEGA` places it
    ("kern_mega: protected mode, the pool, the DOS park",
     ("mega.inc", "megainit.inc")),
    ("the About box, the one built-in kind left in apps.inc", ("apps.inc",)),
)


def icoinc():
    """`-I <ICODIR>`, and only when it is not $(BUILD) already."""
    return ["-I", ICODIR + os.sep] if ICODIR and ICODIR != BUILDDIR else []


def measure(nasm_args=()):
    """The ladder, out of NASM, from kernel.asm's own equations.

    Not re-implemented in Python on purpose: a second opinion about how
    KIMG_PARA rounds is a second opinion that can drift, and this file would
    be the last place anyone looked when it did.
    """
    out_fd, out_path = tempfile.mkstemp(suffix=".bin")
    os.close(out_fd)
    try:
        # $NASM, not `nasm`: this re-assembles the kernel to MEASURE it, and
        # a measurement taken with a different assembler than built the
        # image is a measurement of something else (tools/os88sym.py has
        # the worked example - two assemblers, two bytes apart).
        cmd = [os.environ.get("NASM", "nasm"), "-f", "bin", "-w+error",
               "-w-error=user", "-DKERNSIZE",
               "-I", os.path.join(ROOT, "kernel") + os.sep,
               "-I", os.path.join(ROOT, "apps") + os.sep,
               "-I", BUILDDIR + os.sep,
               *icoinc(),
               *nasm_args, "-o", out_path, KERNEL]
        r = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass
    # NASM EMITS `ks:` AND THEN CAN STILL FAIL.  The line comes from a
    # `%warning` late in kernel.asm, but the guards below it - and any error in
    # a module - fire afterwards, so a tree that does NOT ASSEMBLE still leaves
    # a complete, plausible ks: line in stderr.  Grepping for it without
    # checking the exit status therefore prints a confident full report for a
    # build that does not exist, which is the worst failure mode a measurement
    # tool has: it is not wrong loudly, it is wrong quietly and in detail.
    #
    # Demonstrated rather than assumed: a `%error` appended after the ks: line
    # gives nasm rc=1 and still yields "text 52,916 cold 38,927 ksize 114,176".
    # Found during size pass 2, where it nearly let a KERN_SMALL finding ship on
    # numbers from a build that failed.  measure_modules() already checks.
    if r.returncode != 0:
        tail = (r.stderr.strip().splitlines() or ["(no stderr)"])[-1]
        return None, ("nasm FAILED (exit %d) - any ks: line in its output "
                      "describes a build that does not assemble: %s"
                      % (r.returncode, tail[:160]))
    m = re.search(r"\bks: (.*?)(?: \[|$)", r.stderr, re.M)
    if not m:
        return None, (r.stderr.strip() or "nasm produced no ks: line")
    vals = {}
    for pair in m.group(1).split():
        k, _, v = pair.partition("=")
        vals[k] = int(v)
    m = re.search(r"\bksb: (.*?)(?: \[|$)", r.stderr, re.M)
    if m:                               # the third boot-only home and the
        for pair in m.group(1).split():  # blob's floor (SPEC.md 2.9.15)
            k, _, v = pair.partition("=")
            vals[k] = int(v)
    m = re.search(r"\bksm: (.*?)(?: \[|$)", r.stderr, re.M)
    if m:                               # kern_mega's own rung (kernel.asm)
        for pair in m.group(1).split():
            k, _, v = pair.partition("=")
            vals[k] = int(v)
    return vals, None


def _markers(i, back):
    """A bare label in each section, then back to the one we were HANDED.

    Bare labels emit nothing, which is the whole reason this measurement is
    allowed to exist - but see measure_modules(), which proves it rather than
    asserting it.

    Handing back the right section is the load-bearing half, and this used to
    do it by ending in `section .text` on the reasoning that "every %include
    in kernel.asm sits at .text scope".  THAT STOPPED BEING TRUE: SPEC.md
    2.9.4 moved the loading screen into stage 2, so kernel.asm now reads
    `section .boot2` / `%include "splash.inc"` / `section .text`, and
    splash.inc carries no section directive of its own - it takes the one it
    is included at.  A marker set ending in .text therefore assembled 967
    bytes into the wrong section and moved every byte after them.  The binary
    compare caught it and refused to report, which is exactly what it is for;
    what it could not do is fix it, so `--bless` returned 1 without writing
    and t_kernbudget's advice - "one command, tools/kernsize.py --bless" -
    was false for as long as that lasted.

    NASM CAN ANSWER THIS AND THE ANSWER RACES.  `__?SECT?__` is the smacro
    holding the current section's directive, and `%xdefine BACK __?SECT?__`
    captures it correctly in a file on its own.  In kernel.asm it does not:
    the SECTION directive is the assembler's and %xdefine is the
    preprocessor's, the preprocessor runs ahead, and the capture lands on
    whichever section the assembler had reached rather than the one the text
    is in.  It fails in a different place for every trailing section - .bss
    gives "attempt to initialize memory in a nobits section" in the module's
    first data line, .cold assembles and moves bytes, .boot2 overflows the boot
    blob - and none of them names the marker.  So the section is tracked in
    PYTHON, over kernel.asm's own text, where there is no second reader to
    disagree with.
    """
    out = [f"section .{s}\nKSM{i}_{s}:\n" for s in MOD_SECTIONS]
    return "".join(out) + f"section {back}\n"


def instrument(src):
    """kernel.asm with a marker set around every %include, and a %warning
    per module at the end reporting the differences.

    The report block goes at the very END of the file, after the last label
    exists: %assign takes a critical expression, so a label it names has to
    have been seen already.
    """
    mods, out, last_at, sect, at = [], [], None, ".text", ".text"
    declared = False
    for line in src.splitlines(keepends=True):
        d = SECTION.match(line)
        if d:
            sect = "." + d.group(1)
            declared = True
        m = INCLUDE.match(line)
        # An %include ABOVE kernel.asm's first `section` line is a header
        # (clu.inc: macros and equates) met before the sections are
        # declared, and a marker there would be the first mention of
        # `.lowbss` - as progbits, so its `nobits` declaration later is an
        # error. It is left unbracketed; were it ever to emit a byte, that
        # byte lands in the residual and the binary compare still holds.
        if m and declared:
            out.append(_markers(len(mods), sect))
            mods.append(m.group(1))
            last_at = len(out) + 1        # ...after the include line itself
            at = sect
        out.append(line)
    if not mods:
        return None, []
    out.insert(last_at, _markers(len(mods), at))

    rep = []
    for j in range(len(mods)):
        for s in MOD_SECTIONS:
            rep.append(f"%assign KV{j}_{s} (KSM{j+1}_{s} - KSM{j}_{s})\n")
        rep.append(f"%warning km: {j} "
                   + " ".join(f"{s}=KV{j}_{s}" for s in MOD_SECTIONS) + "\n")
    return "".join(out) + "\n" + "".join(rep), mods


def _nasm(path, out_path, nasm_args=()):
    return subprocess.run(
        [os.environ.get("NASM", "nasm"), "-f", "bin", "-w+error", "-w-error=user",
         "-I", os.path.join(ROOT, "kernel") + os.sep,
         "-I", os.path.join(ROOT, "apps") + os.sep,
         "-I", BUILDDIR + os.sep,
         *icoinc(),
         *nasm_args, "-o", out_path, path],
        capture_output=True, text=True)


def measure_modules(nasm_args=()):
    """Per-module sizes, or (None, why).

    The instrumented source is a TEMPORARY COPY - kernel/kernel.asm is never
    written to - and the two binaries are compared byte for byte before a
    single number is believed.  If a marker ever did emit something, this is
    what says so instead of quietly attributing it to a module.
    """
    src = open(KERNEL).read()
    inst, mods = instrument(src)
    if inst is None:
        return None, "no %include found in kernel.asm"
    tmp = tempfile.mkdtemp(prefix="kernsize.")
    try:
        asm = os.path.join(tmp, "kernel.asm")
        open(asm, "w").write(inst)
        a, b = os.path.join(tmp, "a.bin"), os.path.join(tmp, "b.bin")
        r_plain = _nasm(KERNEL, a, nasm_args)
        r_inst = _nasm(asm, b, nasm_args)
        if r_inst.returncode or not os.path.exists(b):
            tail = (r_inst.stderr.strip().splitlines() or ["?"])[-1]
            return None, f"the instrumented build failed: {tail[:120]}"
        if r_plain.returncode or not os.path.exists(a):
            return None, "the plain build failed"
        if open(a, "rb").read() != open(b, "rb").read():
            # Never reached so far, and it is a hard refusal rather than a
            # warning: an instrumented kernel that differs from the shipped
            # one is measuring something else.
            return None, ("THE MARKERS CHANGED THE BINARY - refusing to "
                          "report (nothing was written to kernel.asm)")
        per, seen = {}, set()
        for line in r_inst.stderr.splitlines():
            m = re.search(r"\bkm: (\d+) (.*?)(?: \[|$)", line)
            if not m:
                continue
            vals = {}
            for pair in m.group(2).split():
                k, _, v = pair.partition("=")
                vals[k] = int(v)
            # A file %included more than once (boot3.inc: BOOT3's head and
            # its declarations, BOOT3-PLAN wave 1) is ONE row: its marker
            # pairs are summed, so the table still adds up to the sections
            seen.add(int(m.group(1)))
            row = per.setdefault(mods[int(m.group(1))], {})
            for kk, vv in vals.items():
                row[kk] = row.get(kk, 0) + vv
        if len(seen) != len(mods):
            return None, f"{len(seen)} of {len(mods)} includes reported"
        return per, None
    finally:
        for f in os.listdir(tmp):
            os.unlink(os.path.join(tmp, f))
        os.rmdir(tmp)


def rung_bytes(v, para_key):
    # `.get`, because a BASELINE taken before a rung existed has no key for it
    # (SPEC.md 39.22's `.vgabuf` is the case that arrived): a rung nobody had
    # measured was 0 bytes, which is the honest reading and makes the first
    # report after it lands price the whole thing rather than crashing.
    if para_key == "kernpara":
        return (v.get("kend", 0) - v.get("kseg", 0)) * 16
    if para_key == "toppara" and not v.get("toppara"):
        return sum(v.get(k, 0) for k in ("lowpara", "coldpara",
                                          "vgabufpara")) * 16
    return v.get(para_key, 0) * 16


def rung_used(v, parts):
    return sum(v.get("fatpara", 0) * 16 if p == "fat" else v.get(p, 0)
               for p in parts)


def rung_accrued(size, used):
    """How far into the CURRENT rung a build already is, in bytes.

    A rung is `ceil(used/512)*512`, so `used` sits in `(size-512, size]` and
    the bytes already spent into a rung nobody has been billed for are simply
    `512 - slack`.  DERIVED, never stored, and that is deliberate: a floor
    kept in the baseline would be one more figure that can go stale (this
    file's whole reason for existing), and this one cannot - it is arithmetic
    on two numbers the report already had.
    """
    return 0 if size <= 0 else 512 - (size - used)


ROM_WINDOW = 40960              # U28-U32, F4000-FDFFF (ROM-PLAN 1.3)
ROM_HEADER = 16                 # ...less tools/os88rom.py's header paragraph


def kb(n):
    return f"{n:,}"


def delta(n):
    return f"{n:+,}" if n else "+0"


def report(cur, base, variant="big", out=sys.stdout):
    """Six lines. The sum first, because that is the number an author
    controls; the rungs second, because that is what the machine feels; the
    ACCRUAL third, because that is the one an author gets wrong.

    The accrual line is the rungs' `left` figure inverted, and the inversion
    is the whole of it.  "4 left" reads as headroom and invites the next four
    bytes; "508/512 spent" reads as a bill nobody has been handed yet, which
    is what it is.  A rung decides WHEN the machine pays and never what a
    change cost (CLAUDE.md's rung rule): every byte in that line was added by
    some change that crossed nothing and was called free for it.

    EVERY LINE NAMES ITS VARIANT, and that is not decoration: the two builds
    have separate baselines and separate budgets, and a run of figures with no
    label is a run of figures somebody will compare against the other build's.
    """
    p = lambda s: print(s, file=out)
    tag = "kernsize[%s]:" % variant
    if variant == "mega":
        return report_mega(cur, base, p, tag)

    # `.get` on BOTH sides, for `rung_bytes`'s reason one level up: a section
    # a build does not declare is 0 bytes of it, which is the honest reading
    # and is what lets this report on a kernel from either side of the commit
    # that added one (SPEC.md 39.22's `.vgabuf` is the case that arrived).
    def d(key):
        return (None if base is None
                else cur.get(key, 0) - base.get(key, cur.get(key, 0)))

    parts = []
    total = 0
    for s in SECTIONS:
        dv = d(s)
        if dv is not None:
            total += dv
            parts.append(f"{s} {kb(cur.get(s, 0))} {delta(dv)}")
        else:
            parts.append(f"{s} {kb(cur.get(s, 0))}")
    p(tag + " sections   " + "  ".join(parts)
      + (f"   (sum {delta(total)})" if base is not None else ""))

    # NOT `total`: see RUNG_SECTIONS. This is what the change took out of the
    # rungs, which is the number the verdict at the bottom prices.
    charged = (None if base is None
               else sum(d(s) or 0 for s in RUNG_SECTIONS))
    rungs = RUNGS_PACK if cur.get("toppara") else RUNGS

    crossed = []
    cells = []
    for name, members, para in rungs:
        size = rung_bytes(cur, para)
        used = rung_used(cur, members)
        slack = size - used
        cell = f"{name} {kb(size)}"
        if base is not None:
            dsz = size - rung_bytes(base, para)
            was = rung_bytes(base, para) - rung_used(base, members)
            cell += f" {delta(dsz)} ({kb(slack)} left, was {kb(was)})"
            if dsz:
                crossed.append((name, rung_bytes(base, para) // 512,
                                size // 512))
        else:
            cell += f" ({kb(slack)} left)"
        cells.append(cell)
    p(tag + " rungs      " + "   ".join(cells))

    acc = []
    for name, members, para in rungs:
        size = rung_bytes(cur, para)
        spent = rung_accrued(size, rung_used(cur, members))
        acc.append(f"{name} {spent}/512 ({spent * 100 // 512}%)")
    p(tag + " accrued    " + "   ".join(acc)
      + "   - spent into the current rung and NOT YET BILLED")

    spare = cur["budget"] - cur["ksize"]
    if spare >= 0:
        line = (f"{tag} footprint  KERN_SIZE {kb(cur['ksize'])}"
                f" of KERN_BUDGET {kb(cur['budget'])} -> {kb(spare)} spare"
                f" ({spare // 512} step{'' if spare // 512 == 1 else 's'})")
    else:
        # INSIDE THE GRACE, not past it - past it the kernel did not assemble
        # and this line is never reached. Branch and integration work may sit
        # here; an upstream merge or a release may not, and `make
        # budget-check` (`--release`) is what says so.
        line = (f"{tag} footprint  KERN_SIZE {kb(cur['ksize'])}"
                f" of KERN_BUDGET {kb(cur['budget'])} -> *** {kb(-spare)}"
                f" OVER, inside the {kb(cur.get('grace', 0))} branch grace"
                f" - size-pass it back under before an upstream merge or a"
                f" release ***")
    if base is not None:
        line += (f", was {kb(base['budget'] - base['ksize'])}"
                 f"  [{delta(cur['ksize'] - base['ksize'])}]")
    p(line)

    # ...AND THE BOOT CEILING BESIDE IT, because for a long time this printed
    # only the line above and the line above was not the binding guard.
    # kernel.asm's guard 5 asks whether stage 1 can put its sector and its
    # stack at the top of MIN_RAM_KB and still read the kernel AND its stage-2
    # blob underneath - a different question from "does it reside in", with a
    # different and, at one point, TIGHTER answer. Measured the day this line
    # was added: 3,584 bytes spare against KERN_BUDGET and 1,670 against guard
    # 5, so a ~5KB recovery read as slack under a ceiling that could not be
    # reached. A report that names one guard teaches everybody to steer by it.
    boot = cur.get("bootmax")
    if boot:
        room = boot - cur["ksize"]
        p(f"{tag} boot       KERN_SIZE {kb(cur['ksize'])} of {kb(boot)}"
          f" -> {kb(room)} before it cannot BOOT on"
          f" {cur['minramkb']}KB (guard 5, the blob's lift counted)"
          + arena(cur))
    boot3_line(p, tag, cur)

    # THE BUDGET MOVING IS THE ONE THING HERE THAT IS A DECISION, and it was
    # the one thing this report could not see: it compared SPARE, which is
    # budget minus size, so a raise and a shrink of the same amount read
    # identically and a raise on its own read as "the kernel got smaller".
    # docs/KERNEL-MEMORY.md went two moves stale behind exactly that, because
    # nothing in the output ever said the baseline was describing a different
    # KERN_BUDGET from the one that had just been assembled.
    budged = base is not None and base["budget"] != cur["budget"]
    if budged:
        steps = (cur["budget"] - base["budget"]) // 512
        p(f"{tag} *** KERN_BUDGET MOVED: {kb(base['budget'])} ->"
          f" {kb(cur['budget'])}, {delta(steps)} rung"
          f"{'' if abs(steps) == 1 else 's'} of 512 - the machine's RAM"
          f" moved, and this baseline is stale until `--bless` ***")

    seg = cur["text"] + cur["bss"]
    p(f"{tag} segment    .text+.bss {kb(seg)} of KERN_CODE_MAX"
      f" {kb(cur['codemax'])} -> {kb(cur['codemax'] - seg)} left")
    if cur.get("vgars"):
        # ...and the BINDING form of it once the VGA rung exists
        # (docs/plans/MOVABLE-COLD-PLAN.md 3): `.text` near-calls the rung, so
        # its last byte must be a KERNEL_SEG offset - and the image, the FAT
        # window and LOW all sit under it, so this is what `.text` can grow by
        top = (cur["vgars"] - cur["kseg"]) * 16 + cur.get("vga", 0)
        p(f"{tag} window     the VGA rung ends at KERNEL_SEG:{top:#06x}"
          f" -> {kb(0x10000 - top)} of the 64KB window left"
          f" (`.text` near-calls it)")

    # The ladder, because every base in it moves whenever a rung does - and
    # the heap's start is the figure every RAM number in this project falls
    # out of (docs/KERNEL-MEMORY.md, "heap KB = int 12h - this").
    ks = cur["kseg"]
    # the bases as the kernel computed them, in ADDRESS order - ROM_COLD puts
    # COLD under VGABUF rather than under FAT (docs/plans/ROM-PLAN.md 3.4.2);
    # a kernel older than the four `%assign`s falls back to the old order
    if "colds" in cur:
        rungs = sorted((cur[k], n) for k, n in (("colds", "COLD"),
                       ("fats", "FAT"), ("lows", "LOW"), ("vgas", "VGABUF"),
                       ("vgars", "VGA")) if cur.get(k))
    else:
        cold = ks + cur["imgpara"]
        fat = cold + cur["coldpara"]
        low = fat + cur["fatpara"]
        rungs = [(cold, "COLD"), (fat, "FAT"), (low, "LOW"),
                 (low + cur["lowpara"], "VGABUF")]
    p(f"{tag} ladder     KERNEL {ks:#06x}  "
      + "  ".join(f"{n} {v:#06x}" for v, n in rungs)
      + f"  HEAP {cur['kend']:#06x}"
      f" = {cur['kend'] * 16 / 1024:.1f} KB   (heap KB = int 12h"
      f" - {cur['kend'] * 16 / 1024:.1f})")

    # THE ROM WINDOW (docs/plans/ROM-PLAN.md 3.6): every kernel finds a ROM
    # in a 5150's U28-U32 and runs `.cold` from it, and `.cold` has been
    # bigger than the window on 8 of 21 days. A REPORT, like everything
    # here - a `.cold` that outgrows it means no ROM can be cut, and the disks
    # still boot. 40,960 less the 16-byte header; boot/osrom.asm's tail
    # (~1.2-1.3KB, two bytes a fixup) comes off what is left, and `make rom`
    # prints that exact spare.
    win = ROM_WINDOW - ROM_HEADER
    p(f"{tag} rom        .cold {kb(cur['cold'])} of the {kb(win)} the 40KB"
      f" window holds before its tail -> {kb(win - cur['cold'])} for the"
      f" tail and spare (`make rom` says exactly)")

    if base is None:
        p(tag + " no baseline for this variant in docs/KERNEL-MEMORY.md"
                       " - run `--bless` on it")
    elif budged:
        pass                            # already said, and louder
    elif crossed:
        # A CROSSING GOES BOTH WAYS, and the down direction used to read as
        # the up one. A saving that clears a rung hands 512 bytes back to
        # every machine, which is the largest single thing an optimisation
        # pass in this kernel can do, and the report called it "the machine's
        # RAM moved" in the same words it used for a regression.
        for name, a, b in crossed:
            # ...and it can move more than one step, which is why the byte
            # figure is computed rather than written as 512.
            moved = abs(b - a) * 512
            if b > a:
                p(f"{tag} *** the {name} rung CROSSED: {a} -> {b}"
                  f" steps of 512 - {kb(moved)} bytes of every machine's"
                  f" RAM, gone ***")
            else:
                p(f"{tag} *** the {name} rung UNCROSSED: {a} -> {b}"
                  f" steps of 512 - {kb(moved)} bytes of every machine's"
                  f" RAM, back ***")
    # THE TWO SENTENCES BELOW ARE THE POINT OF THIS TOOL, and for a long time
    # the first of them said the opposite. It read "the machine pays nothing
    # YET, and the slack above is what the next feature has left" - which is
    # true and lands as "this was free, and here is more free", the exact
    # argument CLAUDE.md's rung rule now refuses. The rung says WHEN the
    # machine pays. It never said what the change cost.
    elif charged > 0:
        p(f"{tag} no rung crossed - AND THIS CHANGE WAS NOT FREE: it spent"
          f" {kb(charged)} bytes of rung slack that belonged to whoever comes"
          f" next, and the 512 it did not pay is now theirs to pay. A byte"
          f" costs a byte (CLAUDE.md's rung rule)")
    elif charged < 0:
        p(f"{tag} no rung uncrossed - AND THE SAVING IS STILL REAL:"
          f" {kb(-charged)} bytes bought back is {kb(-charged)} the next"
          f" feature does not have to ask for. A saving is priced in bytes,"
          f" not in steps (CLAUDE.md's rung rule)")
    elif total:
        p(f"{tag} the boot blob or the overlay moved and no rung did - .boot2"
          f" is the blob and .ovl lands in the FAT window, and neither is"
          f" charged to a rung at all (SPEC.md 2.5.3, 2.9.14)")
    else:
        p(f"{tag} unchanged")
    return crossed


def mega_resident(cur):
    """kern_mega's binding figure: KERN_SIZE less the `.cold` and `.mega`
    rungs, which go above 1MB at the switch. kernel.asm emits it as `mres`
    (MEGA_RESIDENT, guard 1); a measurement from before it did is derived
    the same way, so both sides of the commit that added it agree."""
    if "mres" in cur:
        return cur["mres"]
    return cur["ksize"] - rung_bytes(cur, "coldpara") - rung_bytes(cur, "megapara")


def report_mega(cur, base, p, tag):
    """kern_mega's report: no ROM, two rungs that leave conventional memory at
    the switch (KERN-MEGA-SEGMENTS-PLAN 3.3) - and since kern_mega size pass 1
    a baseline and a KERN_BUDGET, held against what it keeps resident in
    conventional memory once they have (kernel.asm rule 4) and not against
    KERN_SIZE, which is the boot-time transient guard 5 bounds."""
    def d(key):
        if base is None:
            return ""
        return " " + delta(cur.get(key, 0) - base.get(key, cur.get(key, 0)))
    p(tag + " sections   " + "  ".join(
        f"{s} {kb(cur.get(s, 0))}{d(s)}" for s in SECTIONS)
      + f"  mega {kb(cur.get('mega', 0))}{d('mega')} + its scratch"
        f" {kb(cur.get('mscr', 0))}{d('mscr')}")
    cells = []
    for name, members, para in RUNGS + (("mega", ("mega", "mscr"), "megapara"),):
        size = rung_bytes(cur, para)
        cells.append(f"{name} {kb(size)} ({kb(size - rung_used(cur, members))} left)")
    p(tag + " rungs      " + "   ".join(cells))
    seg = cur["text"] + cur["bss"]
    p(f"{tag} segment    .text+.bss {kb(seg)} of KERN_CODE_MAX"
      f" {kb(cur['codemax'])} -> {kb(cur['codemax'] - seg)} left"
      f"   (tools/os88megaseg.py: what kern_mega carries beyond kern_big)")
    res = mega_resident(cur)
    hi = cur["ksize"] - res
    spare = cur["budget"] - res
    if spare >= 0:
        line = (f"{tag} footprint  resident {kb(res)} once `.cold` and `.mega`"
                f" are above 1MB, of KERN_BUDGET {kb(cur['budget'])} -> "
                f"{kb(spare)} spare ({spare // 512} step"
                f"{'' if spare // 512 == 1 else 's'})")
    else:
        line = (f"{tag} footprint  resident {kb(res)} once `.cold` and `.mega`"
                f" are above 1MB, of KERN_BUDGET {kb(cur['budget'])} -> ***"
                f" {kb(-spare)} OVER, inside the {kb(cur.get('grace', 0))}"
                f" branch grace - size-pass it back under before an upstream"
                f" merge or a release ***")
    if base is not None and "budget" in base:
        line += (f", was {kb(base['budget'] - mega_resident(base))}"
                 f"  [{delta(res - mega_resident(base))}]")
    p(line)
    p(f"{tag} boot       KERN_SIZE {kb(cur['ksize'])} at boot (the `.cold` and"
      f" `.mega` rungs, {kb(hi)}, go to the heap at the switch)"
      + (f" of {kb(cur['bootmax'])} -> {kb(cur['bootmax'] - cur['ksize'])}"
         f" before it cannot BOOT in {cur['minramkb']}KB of conventional"
         f" memory (guard 5)" if cur.get("bootmax") else "") + arena(cur))
    boot3_line(p, tag, cur)
    if base is not None and base.get("budget") not in (None, cur["budget"]):
        steps = (cur["budget"] - base["budget"]) // 512
        p(f"{tag} *** KERN_BUDGET MOVED: {kb(base['budget'])} ->"
          f" {kb(cur['budget'])}, {delta(steps)} rung"
          f"{'' if abs(steps) == 1 else 's'} of 512 - and this baseline is"
          f" stale until `--bless` ***")
    ks = cur["kseg"]
    rungs = sorted((cur[k], n) for k, n in (("colds", "COLD"), ("fats", "FAT"),
                   ("lows", "LOW"), ("vgas", "VGABUF"), ("megas", "MEGA"))
                   if k in cur)
    p(f"{tag} ladder     KERNEL {ks:#06x}  "
      + "  ".join(f"{n} {v:#06x}" for v, n in rungs)
      + f"  HEAP {cur['kend']:#06x} at boot, {cur.get('colds', 0):#06x}"
      f" after the switch (+ the VGABUF rung on VGA)")
    if base is None:
        p(tag + " no baseline for this variant in docs/KERNEL-MEMORY.md"
                " - run `--bless` on it")
    return []


def arena(cur):
    """`; boot arena N` - what the boot's own claims have at MIN_RAM_KB:
    from the blob's top (BLOB_SEG_AT + BOOT2_PAD, mem_init_x's floor; the
    `b2res=` field, which was BOOT2_RES until BOOT3-PLAN wave 2)
    to the top of RAM. The boot sector and its stack are dead by kmain_o.
    The host figure that stands in for a kern_big 128KB boot row (the
    owner's, 2026-11-08; BOOT3-PLAN 13)."""
    if not (cur.get("blobseg") and cur.get("b2res") and cur.get("minramkb")):
        return ""
    top = cur["blobseg"] * 16 + cur["b2res"]
    return (f"; boot arena {kb(cur['minramkb'] * 1024 - top)} at"
            f" {cur['minramkb']}KB (blob's floor {top:#07x})")


def boot3_line(p, tag, cur):
    """The third boot-only home (SPEC.md 2.9.15): `.boot3`'s bytes, what is
    left under the blob, and how far it can grow before the derived lift
    steps - the CERTAIN bound, `blob - KZ_MARGIN - 1,022 - B3_RAM*16`
    (BOOT3-PLAN 3.3). Boot RAM and load time, never a resident byte."""
    if not cur.get("b3ram"):
        if "b3ram" in cur:
            p(f"{tag} boot3      no `.boot3` on this kernel yet (BOOT3-PLAN"
              f" 5); blob lift {cur.get('blift', 0) * 16:,} bytes")
        return
    start = cur["b3ram"] * 16
    end = start + cur["boot3"] + cur["b3res"]
    blob = cur["blobseg"] * 16
    margin = blob - 64 - 1022 - start - cur["boot3"]
    p(f"{tag} boot3      .boot3 {kb(cur['boot3'])}"
      + (f" (the keyboard mouse's image `.boot3m` {kb(cur['b3m'])} of it)"
         if cur.get("b3m") else "")
      + (f" + {kb(cur['b3res'])} nobits" if cur["b3res"] else "")
      + f" at {cur['b3ram']:#06x} -> {kb(blob - end)} free under the blob,"
      f" {kb(margin)} before the derived lift steps"
      f" (lift {cur['blift'] * 16:,} bytes; 0 resident)")


def read_descriptions():
    """The editorial half of each row, recovered from the table in the doc.

    Descriptions live in the document because they are prose; only the
    numbers are generated. A module the table has never seen comes back
    undescribed and the report says so.
    """
    try:
        doc = open(DOC).read()
    except OSError:
        return {}
    m = re.search(re.escape(MODS_BEGIN) + r"(.*?)" + re.escape(MODS_END),
                  doc, re.S)
    if not m:
        return {}
    out = {}
    for row in m.group(1).splitlines():
        r = re.match(r"\|\s*`([\w.]+)`\s*(?:—\s*)?(.*?)\s*\|", row)
        if r and "(undescribed)" not in r.group(2):
            # ...never round-trip the placeholder: it is a prompt to write
            # prose, and reading it back as prose would silence the prompt.
            out[r.group(1)] = r.group(2)
    return out


def module_rows(per, totals):
    """[(name, description, text, cold, code, bss, lowbss)], biggest first,
    with kernel.asm's own contribution as the residual and a total row that
    is the section totals - which is what proves the attribution complete."""
    desc = read_descriptions()
    rows = []
    for name, v in per.items():
        rows.append([name, desc.get(name, ""), v["text"], v["cold"],
                     v["text"] + v["cold"], v["bss"], v["lowbss"], v["boot2"]])
    rows.sort(key=lambda r: (-r[4], -r[7]))
    resid = [RESIDUAL, desc.get(RESIDUAL, "")]
    for i, key in enumerate(("text", "cold", None, "bss", "lowbss", "boot2")):
        if key is None:
            resid.append(resid[2] + resid[3])
        else:
            resid.append(totals[key] - sum(r[2 + i] for r in rows))
    rows.append(resid)
    return rows


def render_modules(rows, totals):
    def cell(n):
        return f"{n:,}" if n else "—"
    out = [MODS_BEGIN,
           "| module | `.text` | `.cold` | code | `.bss` | `.lowbss` | `.boot2` |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for name, d, t, c, code, b, lb, b2 in rows:
        label = f"`{name}`" + (f" — {d}" if d else " — **(undescribed)**")
        out.append(f"| {label} | {cell(t)} | {cell(c)} | **{code:,}** |"
                   f" {cell(b)} | {cell(lb)} | {cell(b2)} |")
    out.append(f"| **total** | **{totals['text']:,}** | **{totals['cold']:,}**"
               f" | **{totals['text'] + totals['cold']:,}** |"
               f" **{totals['bss']:,}** | **{totals['lowbss']:,}** |"
               f" **{totals['boot2']:,}** |")
    out.append(MODS_END)
    return "\n".join(out)


def render_themes(rows):
    code = {r[0]: r[4] for r in rows}
    total = sum(code.values())
    known = set()
    lines = [THEMES_BEGIN,
             "| theme | bytes | share |", "|---|---:|---:|"]
    body = []
    for name, members in THEMES:
        known |= set(members)
        n = sum(code.get(m, 0) for m in members)
        body.append((name, n))
    for name, n in sorted(body, key=lambda x: -x[1]):
        lines.append(f"| {name} | {n:,} | {100.0 * n / total:.1f}% |")
    lines.append(f"| **total** | **{total:,}** | |")
    lines.append(THEMES_END)
    missing = sorted(set(code) - known)
    return "\n".join(lines), missing


def read_baseline(variant):
    try:
        doc = open(DOC).read()
    except OSError:
        return None
    m = re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), doc, re.S)
    if not m:
        return None
    try:
        blob = json.loads(re.sub(r"^```\w*$", "", m.group(1).strip(),
                                 flags=re.M).strip())
    except ValueError:
        return None
    return baseline_pick(blob, variant)


def baseline_pick(blob, variant):
    """One variant out of the block, tolerating the pre-split flat form.

    The old baseline was the figures themselves, with no variant above them.
    That form is read as BIG - which is what it described, big being the
    default and the split having removed nothing - so an un-blessed tree keeps
    reporting instead of going quiet the moment this landed. A missing variant
    answers None and `report` prints the absolute numbers with no deltas, which
    is the honest thing to say about a build nobody has blessed yet.
    """
    if not isinstance(blob, dict):
        return None
    if any(k in blob for k in VARIANTS):
        v = blob.get(variant)
        return v if isinstance(v, dict) else None
    return blob if variant == "big" else None


def write_block(begin, end, body, what):
    doc = open(DOC).read()
    new, n = re.subn(re.escape(begin) + r".*?" + re.escape(end), lambda _: body,
                     doc, flags=re.S)
    if not n:
        print(f"kernsize: no {what} markers in docs/KERNEL-MEMORY.md",
              file=sys.stderr)
        return 1
    if new != doc:
        open(DOC, "w").write(new)
        print(f"kernsize: {what} regenerated in docs/KERNEL-MEMORY.md")
    return 0


def write_baseline(v, variant):
    doc = open(DOC).read()
    # MERGE, never replace: blessing big must not delete small's figures, and
    # the two are blessed by two different commands minutes apart.
    m = re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), doc, re.S)
    blob = {}
    if m:
        try:
            old = json.loads(re.sub(r"^```\w*$", "", m.group(1).strip(),
                                    flags=re.M).strip())
            if isinstance(old, dict):
                blob = old if any(k in old for k in VARIANTS) else {"big": old}
        except ValueError:
            blob = {}
    blob[variant] = {k: v[k] for k in sorted(v)}
    body = json.dumps({k: blob[k] for k in sorted(blob)}, indent=2)
    block = f"{BEGIN}\n```json\n{body}\n```\n{END}"
    new, n = re.subn(re.escape(BEGIN) + r".*?" + re.escape(END), block, doc,
                     flags=re.S)
    if not n:
        print("kernsize: no kernsize markers in docs/KERNEL-MEMORY.md",
              file=sys.stderr)
        return 1
    open(DOC, "w").write(new)
    print("kernsize: baseline blessed in docs/KERNEL-MEMORY.md")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bless", action="store_true",
                    help="rewrite the baseline and the tables in "
                         "docs/KERNEL-MEMORY.md")
    ap.add_argument("--modules", action="store_true",
                    help="the per-module attribution")
    ap.add_argument("--json", action="store_true", help="the raw figures")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 when the size cannot be measured. This tool "
                         "is a REPORT and exits 0 by default even when it "
                         "measured nothing; a gate wants the opposite.")
    ap.add_argument("--release", action="store_true",
                    help="exit 1 unless KERN_SIZE fits KERN_BUDGET EXACTLY - "
                         "the branch grace does not apply at an upstream "
                         "merge or a release. `make budget-check` runs it "
                         "on both kernels")
    ap.add_argument("--build", metavar="DIR",
                    help="where the generated includes are (default build/); "
                         "a sub-make with BUILD= set needs this")
    ap.add_argument("--ico", metavar="DIR",
                    help="where associco.inc is, when the Makefile's ICODIR "
                         "points it somewhere other than --build. Added to "
                         "the include path, never replacing it")
    # Anything else is handed to NASM verbatim - parse_known_args rather than
    # a positional, because the knobs arrive looking like options
    # (-DVID_FORCE=3) and argparse would claim them.
    a, nasm_args = ap.parse_known_args()
    if a.build:
        global BUILDDIR
        BUILDDIR = os.path.abspath(a.build)
        # A kern_mega tree measured without kern_mega's defines is kern_big
        # assembled against kern_mega's includes - a plausible report of the
        # wrong kernel, which is what this used to print
        if is_mega_tree(BUILDDIR) and "-DKERN_MEGA" not in nasm_args:
            print(f"kernsize: {a.build} is a kern_mega tree - measuring it with"
                  f" {' '.join(MEGA_DEFS)}", file=sys.stderr)
            nasm_args = MEGA_DEFS + [x for x in nasm_args if x not in MEGA_DEFS]
    if a.ico:
        global ICODIR
        ICODIR = os.path.abspath(a.ico)
    variant = variant_of(nasm_args)
    knobs = knob_args(nasm_args)

    cur, err = measure(nasm_args)
    if cur is None:
        # NEVER fail the build: an overrun is the guards' job to refuse, and a
        # reporter that can break `make` is a reporter someone will delete.
        print(f"kernsize: could not measure ({err.splitlines()[-1][:120]})",
              file=sys.stderr)
        # EXIT 0 IS DELIBERATE, and it is also a trap for a GATE.  This tool is
        # a report - the Makefile runs it with `|| true` and the guards inside
        # kernel.asm are what refuse an overrun - so failing the build here
        # would be wrong.  But a script that checks $? would sail straight past
        # "could not measure" and conclude the size was fine, which is the same
        # class of quiet wrongness as the ks:-after-a-failed-assembly bug above.
        # --strict is how a gate asks for the other contract.
        return 1 if a.strict or a.release else 0

    if a.json:
        print(json.dumps({k: cur[k] for k in sorted(cur)}, indent=2))
        return 0

    if a.release:
        # kern_mega is held to what it keeps in CONVENTIONAL memory after the
        # switch, not to KERN_SIZE (kernel.asm rule 4, guard 1)
        size = mega_resident(cur) if variant == "mega" else cur["ksize"]
        what = ("resident" if variant == "mega" else "KERN_SIZE")
        over = size - cur["budget"]
        name = "kern_" + variant
        if knobs:
            print(f"budget-check: refusing to judge a knob build"
                  f" ({' '.join(knobs)}) - a knob kernel has no budget",
                  file=sys.stderr)
            return 1
        if over > 0:
            print(f"budget-check: {name} {what} {kb(size)} is"
                  f" {kb(over)} OVER KERN_BUDGET {kb(cur['budget'])}. The"
                  f" branch grace ends at an upstream merge or a release:"
                  f" size-pass it back, or take the overrun to the owner"
                  f" (docs/KERNEL-MEMORY.md)", file=sys.stderr)
            return 1
        print(f"budget-check: {name} {what} {kb(size)} of"
              f" KERN_BUDGET {kb(cur['budget'])} - {kb(-over)} spare")
        return 0

    if a.modules or a.bless:
        per, err = measure_modules(nasm_args)
        if per is None:
            print(f"kernsize: per-module pass: {err}", file=sys.stderr)
            if a.bless:
                return 1
            per = None
        else:
            rows = module_rows(per, cur)
            table = render_modules(rows, cur)
            themes, missing = render_themes(rows)
            if a.modules:
                print(table)
                print()
                print(themes)
            if missing:
                print("kernsize: no theme for " + ", ".join(missing)
                      + " - add it to THEMES in tools/kernsize.py",
                      file=sys.stderr)

    if a.bless:
        if knobs:
            print("kernsize: refusing to bless a knob build (%s) - a baseline"
                  " describes a SHIPPED kernel, and no disk carries this one"
                  % " ".join(knobs), file=sys.stderr)
            return 1
        report(cur, read_baseline(variant), variant)
        rc = write_baseline(cur, variant)
        # THE MODULE AND THEME TABLES ARE THE DEFAULT VARIANT'S, and there is
        # one of each rather than one per variant. Written by whichever bless
        # ran LAST they would silently describe kern_small on a document whose
        # every other figure is the shipped kernel's - an ordering dependency
        # nobody would think to preserve, producing a table that is wrong in a
        # way no gate can see. So only big writes them; `--modules
        # -DKERN_SMALL` prints small's on demand.
        if per is not None and variant == "big":
            rc = write_block(MODS_BEGIN, MODS_END, table, "module table") or rc
            rc = write_block(THEMES_BEGIN, THEMES_END, themes,
                             "theme table") or rc
        return rc

    report(cur, read_baseline(variant), variant)
    return 0


if __name__ == "__main__":
    # `kernsize.py | head` closes the pipe under us; an unhandled
    # BrokenPipeError buries the report under a traceback.  Same cure as
    # tools/os88soak.py's `status`: die quietly the way `cat` does.
    try:
        import signal
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    except (ImportError, AttributeError, ValueError):
        pass
    try:
        sys.exit(main())
    except BrokenPipeError:
        try:
            sys.stderr.close()
        except Exception:
            pass
        os._exit(0)
