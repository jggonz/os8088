#!/usr/bin/env python3
"""os88sym - where a kernel symbol actually lives, for the debugger.

Reading a kernel flag over MartyPC or QMP means naming an address, and every
session so far has guessed one out of `nasm -l`'s listing. **That listing is
wrong for anything in `.bss`.** The address column and the bracketed operand
bytes are both SECTION-RELATIVE and are fixed up afterwards, so `menu_bovr`
reads as 0x0879 in the listing and is at 0xCBA4 in the binary - a plausible
small number, inside `.text`, that a script will happily read a byte from
forever. Two sessions have lost time to exactly that, one of them concluding
a feature was broken from a flag that was never the flag.

`nasm`'s `bin` backend has a `[map]` directive that answers properly, and it
is used here the way `kernsize.py` uses its markers: on a TEMPORARY COPY of
`kernel/kernel.asm`, with the result asserted byte-identical to the kernel
this tree just built. So the shipped source carries nothing, and a map that
described a different binary is an error rather than a subtle wrong answer.

    python3 tools/os88sym.py fpg_on menu_bovr        # offset AND linear
    python3 tools/os88sym.py --all | grep ^dock_

    from os88sym import syms, linear
    m.read(linear("fpg_on"), 1)                     # ...or m.sym() in os88marty

Knob builds (`VIDEO=`, `DISKCNT=1`, ...) move everything: pass the same
`-D`s with `--define`, or the addresses will be a different kernel's.

**AND THE SECTION DECIDES THE SEGMENT.** This answered `KERNEL_SEG:offset` for
every symbol for as long as it existed, which is right for `.text` and `.bss`
and wrong for the others: `.cold` runs at COLD_SEG and `.lowbss` lives at
LOW_SEG (SPEC.md 2.1/2.6), while `.boot2` (the blob) has no fixed segment at
all - stage 2 chooses it and publishes it in `[spl_fseg]`. That is 25KB of resident
code and every task stack, disk buffer and claim record - and the wrong answer
is a small plausible address INSIDE the kernel image that reads back happily
and means nothing, which is the exact failure this file was written to stop,
one section over. It cost a session: `mem_tab` resolved into `.text`, the
claim map read as 32 rows of noise, and a heap with 505KB free looked full.
So the map is parsed with `[map all]` now, symbols are attributed to their
section, and the four segment bases are read out of the map's own equates -
so a rung that moves cannot desync them.
"""

import os
import re
import subprocess
import sys
import shutil
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _src():
    """Where the kernel's SOURCE is read from: `$OS88_SRC`, else the checkout.

    **A FROZEN SOAK FREEZES THE SOURCE TOO** (tools/os88soak.py). The run's
    tree holds the kernel.bin it built, and this reader re-assembles
    kernel.asm to prove its map describes that file - from the LIVE checkout,
    until 2026-11-06. One commit to kernel/ mid-run (two messages shortened)
    and every emulator row after it died on "the map describes a DIFFERENT
    kernel": fifteen in a quarter of an hour, none of them about anything the
    row tested. os88soak now copies kernel/, boot/, drivers/ and apps/*.inc
    into the tree as it builds it and names the copy here; nasm runs there,
    so the copy's relative includes (`../boot/`, `drivers/thmpal/`) resolve
    inside it."""
    return os.environ.get("OS88_SRC") or ROOT
KERNEL_SEG = 0x0060                      # SPEC.md 2 - one place, one meaning

# Which segment each section is addressed through at run time. The VALUES come
# out of the map's own equates, so only this mapping lives here - and a section
# nobody has named is an error, not a guess at KERNEL_SEG (which is how the
# bug in the header went unnoticed: the wrong answer was always plausible).
SECTION_SEG = {".text": "KERNEL_SEG", ".bss": "KERNEL_SEG",
               ".cold": "COLD_SEG", ".lowbss": "LOW_SEG",
               # STAGE 2's BLOB (SPEC.md 2.9.5/2.9.6): the loader, the loading
               # screen and the boot overlay, one image at one address - which
               # stage 2 CHOOSES, copying itself to HEAP_SEG and publishing the
               # segment in [spl_fseg]. It is a kernel constant in the map, but
               # a kernel started some other way never wrote the word, so the
               # honest answer is the same one the on-demand modules get: read
               # [spl_fseg] out of the guest first. The overlay's blob half
               # is part of `.boot2` (SPEC.md 2.9.14); it was `.ovl`, and
               # before that FAT_SEG.
               ".boot2": None,
               # ...and the overlay's OTHER half (SPEC.md 2.5.2): `.ovl` is
               # emitted at the FAT window's file offset, so stage 2's one
               # contiguous read lands it at FAT_SEG - a ladder constant, and
               # the kernel reaches it as `call FAT_SEG:`. Fixed until the
               # first mount overwrites it, which is the same caveat `.cold`
               # carries and does not change the answer
               ".ovl": "FAT_SEG",
               # the planar decoder's buffers, a rung of their own above
               # .lowbss so a mono machine's heap can start under them
               # (SPEC.md 39.22)
               ".vgabuf": "VGABUF_SEG",
               # ...and the VGA RUNG (MOVABLE-COLD-PLAN 2, SPEC.md 2.10.9):
               # code, at a vstart that is an offset into KERNEL_SEG's own
               # window (kernel.asm's VGA_VSTART), so calls into it stay near.
               # Missing, every `.vga` label - vga_solid_rect_v, the span
               # writer, the planar decoder - raised here instead of
               # resolving (kernel hot-paths pass 1). On a machine with
               # neither card `.cold` slides over it and these addresses
               # name `.cold`'s bytes, which is m.sym()'s problem, not this
               ".vga": "KERNEL_SEG",
               # ...and the third boot-only home (SPEC.md 2.9.15): the file's
               # last section, at a constant segment from the moment kz_all
               # expands it until mem_unblob gives it back - so a label in it
               # names live code only during kmain_o, as `.ovl`'s do until the
               # mount. It was `.cfx` and missing here, which filed cfx_slide
               # nowhere
               ".boot3": "B3_RAM",
               # ...and its nobits scratch (BOOT3-PLAN wave 2): SYSTEM.CFG's
               # buffer ovc_buf, whose vstart is B3_SEG-relative (B3B_AT)
               ".boot3b": "B3_RAM",
               # ...and the keyboard mouse's pointer half after it (SPEC.md
               # 2.8.8, BOOT3-PLAN wave 5): a MODULE IMAGE, never run where
               # it lies (B3M_SEG) but in a heap claim kbm_adopt makes -
               # mod_r_kbm's segment, the two-step read the modules below
               # need - so it has no fixed segment either
               ".boot3m": None,
               # kern_mega's own segment (docs/plans/completed/KERN-MEGA-SEGMENTS-PLAN.md):
               # its RUNG, which is where it is until mega_enter copies it
               # above 1MB with `.cold` and where it stays on a machine with
               # too little extended memory. After the switch it runs under
               # MEGA_SEL_CODE at the code area mega_layoutf placed (mega_coldlin
               # + COLD_PARA * 16, KERN-MEGA-MEMORY-PLAN MC2), which no real-mode linear
               # address names - the same caveat `.cold` carries there
               ".mega": "MEGA_RAM",
               # ...and the on-demand modules (SPEC.md 2.8), which have NO
               # fixed segment and never will: each is split out of the image
               # into a file of its own and loaded into a HEAP CLAIM when its
               # feature is asked for, so its base is different every boot.
               # `None` is the honest answer and is not the same as "nobody
               # has named this section yet" - segment_of says which of the
               # two it is hit, and `--all` prints the row with a dash instead
               # of dying on it. Finding one of these at run time is a
               # two-step read the caller has to do for itself: the kernel's
               # own row says where the claim went (tests/xmcheck.py does
               # exactly that for XMEM.DRV, SPEC.md 41.12).
               ".modc": None, ".modf": None, ".modl": None, ".modh": None,
               ".modp": None, ".modd": None, ".modk": None, ".modx": None,
               ".modw": None, ".modj": None, ".modn": None,
               ".modq": None, ".modqb": None,
               ".modmap": None,
               # ...and the module halves and bss sections that grew after
               # the list was written (CTRL.DRV's panel half and buffer,
               # SPEC.md 2.8.7; HIBER.DRV's and FDLG.DRV's bss): `--all` died
               # on the first of them, quietly, until SPEC.md 110's wave 1
               # ran it - the "instruments break silently" pattern - and
               # kernel size pass 13's two (FDLG.DRV's bss, WIN95.DRV's title
               # scratch) did it again
               ".modu": None, ".modcb": None, ".modhb": None, ".modpb": None,
               ".moddb": None, ".modwb": None,
               ".modg": None, ".modgb": None}   # WALL.DRV (SPEC.md 136)
# Every section either kernel emits, and the list is the UNION of both builds:
# `.modh` is hibernate's (SPEC.md 87) and `.modp`/`.modd` are kern_small's
# (SPEC.md 22.3.0, 38.0), so no kernel emits all six module sections and each
# build's assembly simply never produces the rows it has no section for. A
# section MISSING here is not silently wrong, it is `segment_of` raising "add
# it rather than assuming KERNEL_SEG" - loud rather than wrong, which is why
# `.modp`/`.modd` went unnoticed from the day the module split created them,
# and `.ovl` from the day SPEC.md 2.5.2 split the overlay: `--all` died on
# the first `.ovl` symbol of EITHER kernel, and `linear()` on any of the 246
# boot-overlay labels (`mouse_init`, `desk_init`, `wm_init`...) raised too.

_cache = {}


def _parse_map(path):
    """-> ({name: virtual offset}, {name: section}, {equate: value})

    nasm's `[map all]` groups the symbol listing under `---- Section .x ----`
    headers and lists every EQU under `---- No Section ----`. Two columns
    precede the name, real and virtual; virtual is the one an offset within
    the section's own segment.
    """
    off, sect, equ = {}, {}, {}
    cur = None
    insyms = False
    for line in open(path):
        s = line.strip()
        if s.startswith("-- Symbols"):
            insyms, cur = True, None
            continue
        if not insyms:
            # THE SECTION TABLE: each section's FILE offset (`start:`), kept
            # as the pseudo-equate "start:<section>" - the image offset of a
            # label is its section's start plus its virtual offset (`.text`
            # starts at E00, after the boot blob: file_offset())
            if s.startswith("---- Section "):
                cur = s.split()[2]
            elif s.startswith("start:") and cur:
                try:
                    equ["start:" + cur] = int(s.split()[1], 16)
                except (IndexError, ValueError):
                    pass
            continue
        if s.startswith("---- Section "):
            cur = s.split()[2]
            continue
        if s.startswith("---- No Section"):
            cur = None
            continue
        parts = s.split()
        if len(parts) == 2 and parts[1][0].isalpha():        # "Value  NAME"
            try:
                equ[parts[1]] = int(parts[0], 16)
            except ValueError:
                pass
        elif len(parts) == 3 and cur and parts[2][0].isalpha():
            try:
                off[parts[2]] = int(parts[1], 16)
                sect[parts[2]] = cur
            except ValueError:
                pass
    return off, sect, equ


_DEFAULT = ()


def default_defines(*names):
    """The --define set every call below falls back to when given none.

    A knob kernel in `build/` is a DIFFERENT kernel, and this module refuses an
    address unless the map it built matches it byte for byte - so a harness
    driving a `KFZ=1` or `VIDEO=` build has to pass that knob to every lookup
    it makes, and there are dozens of them scattered across the test tree. One
    call here is what stops each of those being a place to forget it: set it
    once beside the knob that built the image, and the refusal stays exact
    rather than being worked around.
    """
    global _DEFAULT
    _DEFAULT = tuple(names)


def syms(defines=(), check=True):
    """{name: offset within its OWN segment} for every label in the kernel.

    Unchanged for `.text` and `.bss`, which are KERNEL_SEG's; `linear()` is
    what turns any of them into an address, because only it knows the segment.

    `check` compares the temporary build against `build/kernel.bin` and
    raises if they differ - which means the tree has been edited since the
    last `make`, and every address below would describe a kernel that is not
    the one running.
    """
    return _load(defines or _DEFAULT, check)[0]


def sections(defines=(), check=True):
    """{name: the section it is in}, for anything that needs to know."""
    return _load(defines or _DEFAULT, check)[1]


def equates(defines=(), check=True):
    """{name: value} for every `equ` - the CONSTANTS, not the addresses.

    `syms()` answers labels and nothing else, so a tool that wanted SCH_STACK
    got its own default back and quietly reported a 256-byte slice whatever the
    kernel had been built with. A constant a tool mirrors is a constant that
    goes stale; this is the one that cannot.
    """
    return _load(defines or _DEFAULT, check)[2]


def segment_of(name, defines=(), check=True):
    """The segment `name` is addressed through at run time."""
    off, sect, equ = _load(defines or _DEFAULT, check)
    if name not in off:
        raise KeyError("no kernel symbol %r" % name)
    s = sect[name]
    if s not in SECTION_SEG:
        raise RuntimeError("section %s has no segment in SECTION_SEG - add it "
                           "rather than assuming KERNEL_SEG" % s)
    nm = SECTION_SEG[s]
    if nm is None:
        raise RuntimeError(
            "%s is in %s, which has NO FIXED SEGMENT. An on-demand module "
            "(SPEC.md 2.8) is loaded into a heap claim; `.boot2` "
            "is stage 2's blob, which puts itself where it likes (2.9.5). "
            "Either way this offset is only meaningful against a base the "
            "kernel chose at run time - read it out of the guest first "
            "([spl_fseg] for the blob)." % (name, s))
    if nm == "KERNEL_SEG":
        return KERNEL_SEG
    if nm not in equ:
        raise RuntimeError("the map has no %s equate to place section %s"
                           % (nm, s))
    return equ[nm]


def _modcut(blob):
    """Where the on-demand modules begin, out of the image's own trailer.

    SPEC.md 2.8: the kernel assembles whole and tools/os88mod.py splits it, so
    an assembly done here is longer than the shipped build/kernel.bin by
    however much module code the tree currently carries.  Returns len(blob)
    when there is no trailer, so a kernel built before this existed - or one
    built with the sections empty - still compares whole.
    """
    if len(blob) < 16 or int.from_bytes(blob[-2:], "little") != 0x384F:
        return len(blob)
    off = int.from_bytes(blob[-6:-2], "little")
    if off + 6 > len(blob) or blob[off:off + 4] != b"O8MM":
        return len(blob)
    n = blob[off + 4]
    if n == 0:
        return off
    return int.from_bytes(blob[off + 6:off + 10], "little")


# The defines that name a SHIPPED PRODUCT rather than a diagnostic. A knob
# kernel skips guard 1 and says so with -DKERN_KNOB (below); these four must
# not, because each is a configuration somebody boots and each stays inside a
# budget of its own. KERN_EMU is the third product (SPEC.md 9.11.7) and is
# here for KERN_SMALL's exact reason - it is kern_big plus the absolute
# pointer, measured against kern_big's budget, so adding KERN_KNOB for it
# would assemble a map of a kernel `make emu` never built and the
# byte-identity check below would refuse it. KERN_MEGA joined them at kern_mega
# size pass 1, when it stopped being a knob build and took a budget of its own
# (docs/plans/completed/msp1/megabudget.md); its knob arms - MEGA_TRAPLOG,
# MEGA_DIAG, MEGA_FDMASK, PIC_LOSE - are not here and still pull KERN_KNOB in.
_SHIPPED_DEFS = ("KERN_BIG", "KERN_SMALL", "KERN_EMU", "KERN_MEGA", "KERNSIZE",
                 "KERN_KNOB")


# The About box's first line (SPEC.md 14.2), and the only place the build
# number is VISIBLE in the image - `dw BUILD_NUM` appears five more times in
# module headers, but those are fixed-width values at offsets that move with
# the code, while this is a unique byte string with the digits right after it.
_ABOUT = b"os8088 1.0  Build "


def image_build_num(path):
    """The build number `path` was BUILT with, read out of the image itself.

    Returns None when it cannot be had - a shallow clone builds with
    BUILD_NUM 0 and then the About line has no number in it at all, which is
    `%if BUILD_NUM` working as designed.
    """
    try:
        with open(path, "rb") as f:
            b = f.read()
    except OSError:
        return None
    if b.count(_ABOUT) != 1:            # not exactly one: do not guess
        return None
    i = b.find(_ABOUT) + len(_ABOUT)
    m = re.match(rb"(\d{1,9})\x00", b[i:i + 12])
    return int(m.group(1)) if m else None


def _in_tree(bdir):
    """`$OS88_BUILD`, resolved inside the run's own tree when there is one.

    **THE TWO VARIABLES MEAN DIFFERENT THINGS** (tools/os88build.py's
    `tree_root`): `$OS88_BUILD` says which kernel this map describes and has
    named a SUB-directory since long before the soak froze anything -
    `build/smallk` in three registry rows, `build/emuk` in tests/vmmouse.py -
    while `$OS88_TREE` says where the run's artefacts live. Under a frozen run
    `build/smallk` has to become `<tree>/smallk`, or the row drives the tree's
    kern_small disks with a map of the SHARED tree's kern_small kernel. Both
    build fine, and after a commit they differ.

    An absolute `$OS88_BUILD` is left alone: it is somebody naming a directory
    outright, which is not a claim about this run's tree.
    """
    if not bdir:
        return ""
    import os88build
    return os88build.at(bdir) if not os.path.isabs(bdir) else bdir


def file_offset(name, defines=()):
    """Where label `name`'s bytes are in kernel.bin: its section's file
    start (the map's section table) plus its offset in that section."""
    return (equates(defines)["start:" + sections(defines)[name]]
            + syms(defines)[name])


def kernel_image():
    """The `kernel.bin` this map is checked against - `_load`'s own choice of
    build directory - for a caller that wants to ask whether a RUNNING
    machine is that kernel (linear 0x600 onward is this file's bytes, apart
    from writable state: os88marty's `verify`)."""
    bdir = _in_tree(os.environ.get("OS88_BUILD", "")) \
        or os.path.join(ROOT, "build")
    if not os.path.isabs(bdir):
        bdir = os.path.join(ROOT, bdir)
    return os.path.join(bdir, "kernel.bin")


def kz_defines(bdir, defines=()):
    """The defines a PACKED kernel assembled with, added to `defines` unless
    the caller already named KZIP (SPEC.md 2.9.13.4). tools/os88kz.py writes
    the four numbers beside the kernel it packed, as kernel.kz.json, because
    they are properties of a file that did not exist when the kernel was
    assembled; pass 2 of the build assembles with them, so anything that
    re-assembles kernel.asm to compare against build/kernel-full.bin -
    this reader, tools/os88boot.py's listing - has to say the same four or
    it describes pass 1's placeholders and refuses a kernel that is fine.
    """
    kz = os.path.join(bdir, "kernel.kz.json")
    if os.path.exists(kz) and not any(d.split("=")[0] == "KZIP"
                                      for d in defines):
        import json
        n = json.load(open(kz))
        defines = tuple(defines) + (
            "KZIP", "KZ_SECS=%d" % n["ksecs"], "KZ_RPARA=%d" % n["rpara"],
            "KZ_HEADSEC=%d" % n["headsecs"], "KZ_NBLK=%d" % n["nblk"])
    return tuple(defines)


def _mega_map():
    """$OS88_MEGA: kern_mega's own map, as its build wrote it.

    A row ported to kern_mega (tools/os88megabochs.py) asks every question
    a MartyPC row asks, and this is where its symbols come from: the map
    `make mega` wrote beside the kernel it built, `megak/kernel.map` in
    $OS88_MEGA_BUILD (build/ by default). Nothing is re-assembled, because
    nothing need be - that map IS the build's own, written in the same nasm
    run as the image, so it cannot describe a different kernel the way a
    re-assembly from today's sources can."""
    import os88build
    bdir = os88build.mega_build()       # the run's tree under a soak
    mapf = os.path.join(bdir, "megak", "kernel.map")
    key = ("mega", mapf, os.path.getmtime(mapf))
    if key not in _cache:
        _cache[key] = _parse_map(mapf)
    return _cache[key]


def _load(defines=(), check=True):
    if os.environ.get("OS88_MEGA"):
        return _mega_map()
    # $OS88_DEFINES is how a tool that never asked for a knob still finds the
    # right map. Every helper here takes `defines`, and the ones layered above
    # it - os88geom.word, sucheck.fb, Marty.sym - do not thread it through, so
    # driving a knob-built kernel meant the byte-identity check below refusing
    # and the whole session dying at the first symbol. The check is RIGHT (a
    # map of a different kernel is a wrong answer, not a missing one); what was
    # missing was a way to tell it. Comma or space separated, e.g.
    #   OS88_DEFINES=NODRAGCACHE python3 tools/winmove.py sol
    env = os.environ.get("OS88_DEFINES", "")
    if env:
        defines = tuple(defines) + tuple(
            d for d in env.replace(",", " ").split() if d)
    # ...and $OS88_BUILD is the same idea for WHICH BUILD, because both the
    # generated includes and the image this map is checked against live in a
    # build directory, and `build/` is only one of them. A sub-make with
    # BUILD= set - `make field`, `make small`, any knob built into a directory
    # of its own - has its own associco.inc and its own kernel.bin, and
    # hardcoding build/ here meant the check compared a knob's map against the
    # PLAIN kernel and refused. That refusal is right and the map was right;
    # what was missing was a way to say which pair to use.
    bdir = _in_tree(os.environ.get("OS88_BUILD", "")) \
        or os.path.join(ROOT, "build")
    # ...and $OS88_ICODIR the same idea one file along: since the Makefile's
    # ICODIR, associco.inc need not be in $(BUILD) at all - a build that wants
    # only a knob KERNEL takes it from the default build rather than rebuilding
    # four byte-identical packages to make its own. Added to the include path,
    # never replacing $bdir, and empty on every ordinary build.
    idir = os.environ.get("OS88_ICODIR", "")
    if not os.path.isabs(bdir):
        bdir = os.path.join(ROOT, bdir)
    # ...resolved against ROOT and not the cwd, exactly as $bdir is: the
    # Makefile passes it relative ("build") and a caller with a different
    # working directory would otherwise get an include path pointing at a
    # directory that does not exist, and nasm would report a missing file.
    if idir and not os.path.isabs(idir):
        idir = os.path.join(ROOT, idir)
    # ...AND A COMPRESSED KERNEL DESCRIBES ITSELF (SPEC.md 2.9.13.4). KZIP is
    # not a knob a caller can be expected to name: it is a two-pass build, so
    # the kernel in $bdir was assembled with FOUR defines that are properties
    # of a file that did not exist when it was assembled. Nobody could pass
    # those by hand and no test should have to - and with KZIP the default,
    # every caller that did not would meet the byte-identity refusal below,
    # about a kernel that is perfectly fine. os88kz.py writes them beside the
    # kernel it packed, so they are read from there and never guessed: the
    # json IS the build, and if it is absent this kernel is not packed.
    # A KNOB KERNEL IS NOT BOUND BY KERN_BUDGET (kernel.asm guard 1), and the
    # Makefile says so with -DKERN_KNOB. A tool re-assembling one for its
    # symbol map has to say the same thing or nasm refuses a kernel that
    # `make` built happily - which reads as "the map is broken" rather than as
    # a missing define. KERN_SMALL and KERN_EMU are not knobs for this
    # purpose: each is a shipped configuration with a budget of its own.
    #
    # **DECIDED ON THE CALLER'S DEFINES, BEFORE THE PACKER'S JOIN THEM.** This
    # test used to run AFTER kz_defines, and KZIP's four numbers are not in
    # _SHIPPED_DEFS - so every PLAIN build, which is packed by default
    # (SPEC.md 2.9.13), was re-assembled with a -DKERN_KNOB that `make` never
    # passed. It was invisible for as long as KERN_KNOB emitted no byte: all
    # it did was skip guard 1, which is an assertion. The moment the define
    # reached anything with a SIZE - kernel/dskwin.inc's DSK_OVLPAD, the boot
    # overlay's landing ground on a diagnostic build - the map stopped
    # matching build/kernel.bin on an ordinary tree, and the refusal named the
    # kernel rather than this line. A packing number is a property of the
    # FILE, not a knob, and this is now the only place that has to know it.
    if any(d.split("=")[0] not in _SHIPPED_DEFS for d in defines):
        defines = tuple(defines) + ("KERN_KNOB",)
    defines = kz_defines(bdir, defines)
    key = (bdir,) + tuple(defines)   # ...and the DIRECTORY, or two builds
                                     # share one map and the second gets the
                                     # first's addresses
    if key in _cache:
        return _cache[key]

    # **A MAP ALREADY PROVEN AGAINST THIS IMAGE IS NOT PROVEN AGAIN** - see
    # _disk_key. Every row that resolves a symbol used to re-assemble the
    # whole kernel (3.6s of CPU), which made api-abi a 3.7s fast row whose own
    # work is 0.05s, and charged the same 3.6s to every emulator row in a
    # soak. Only a map that passed the byte-identity check below is stored.
    dkey = _disk_key(bdir, idir, defines) if check else None
    hit = _disk_get(bdir, dkey)
    if hit is not None:
        _cache[key] = hit
        return hit

    src = os.path.join(_src(), "kernel", "kernel.asm")
    with open(src) as f:
        body = f.read()
    tmp = tempfile.mkdtemp(prefix="os88sym")
    mapf = os.path.join(tmp, "k.map")
    asm = os.path.join(tmp, "kernel.asm")
    binf = os.path.join(tmp, "k.bin")
    with open(asm, "w") as f:            # the directive emits no bytes, which
        f.write("[map all %s]\n" % mapf)         # is what `check` proves
        f.write(body)

    # **A COMMIT MUST NOT INVALIDATE THIS MAP, and it used to.** BUILD_NUM is
    # the commit count and it reaches the kernel through a GENERATED include
    # (tools/buildnum.py -> $(BUILD)/buildnum.inc), which every `make` rewrites
    # at PARSE time - so between a commit and the next relink, this
    # re-assembly used a number the image was not built with and the byte
    # comparison below refused a kernel that was perfectly current. Every
    # emulator row in the tree then died on its first symbol lookup, several
    # frames from the cause, and the standing advice was "run `make` after
    # committing" - which every agent forgets, and which does not help at all
    # while a suite is running (docs/plans/SOAK-PARALLEL.md 12: nine rows lost to a
    # 4m54s window).
    #
    # So the number is READ OUT OF THE IMAGE being checked, and a shadow
    # buildnum.inc carrying it goes FIRST on the include path. The comparison
    # stays EXACT - a genuinely stale kernel still differs in the bytes that
    # matter - and it simply stops failing on the one difference that is never
    # a real one. Measured: forcing the image's own number reproduces the
    # plain assembly byte for byte, and a different number changes the bytes.
    #
    # It needs no kernel change, which is the reason for doing it this way
    # rather than pinning a field: nasm's `%define` in an included file beats
    # a command-line `-D`, and shadowing the file beats both.
    shadow = []
    built0 = os.path.join(bdir, "kernel.bin")
    bn = image_build_num(built0)
    if bn is not None:
        sdir = os.path.join(tmp, "bn")
        os.makedirs(sdir, exist_ok=True)
        with open(os.path.join(sdir, "buildnum.inc"), "w") as f:
            f.write("; SHADOW, written by tools/os88sym.py: the number the\n"
                    "; image under test was built with (see _load).\n"
                    "%%define BUILD_NUM %d\n%%define BUILD_STR '%d'\n"
                    % (bn, bn))
        shadow = ["-I", sdir + os.sep]

    # **THE ASSEMBLER IS $NASM AND NOT `nasm`.** This line read `["nasm", ...]`
    # and the identity check below then compared THIS assembly against a
    # `kernel.bin` that something else may have built with a DIFFERENT
    # assembler. `tests/unit/t_nasm3.py` builds a whole private tree with
    # `make NASM=<nasm3>` and then reads symbols out of it, and make exports a
    # command-line variable to its recipes - so the map came from nasm 2.16
    # and the image from nasm 3.02, and the row died on "the map describes a
    # DIFFERENT kernel" with a traceback in $(BUILD)/boothd.bin's recipe,
    # pointing at the kernel instead of at the assembler.
    #
    # The two really do differ, and harmlessly: on this tree it is exactly TWO
    # bytes, at `kernel/disk.inc`'s `rep es movsb` - nasm 2 emits `F3 26` and
    # nasm 3 `26 F3`, the REP and the ES override in the other order, which
    # the 8086 decodes identically. So there was nothing wrong with the tree
    # and nothing for a kernel change to fix; the reader simply has to use the
    # assembler the image was built with.
    cmd = [os.environ.get("NASM", "nasm"), "-f", "bin", "-w+error"] + shadow + [
           "-I", os.path.join(_src(), "kernel") + os.sep,
           "-I", os.path.join(_src(), "apps") + os.sep,
           "-I", bdir + os.sep] + \
          (["-I", idir + os.sep]
           if idir and os.path.normpath(idir) != os.path.normpath(bdir) else [])
    for d in defines:
        cmd += ["-D" + d]
    cmd += ["-o", binf, asm]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       cwd=os.environ.get("OS88_SRC") or None)
    if r.returncode:
        raise RuntimeError("nasm failed:\n" + r.stderr)

    built = os.path.join(bdir, "kernel.bin")
    if check and os.path.exists(built):
        # build/kernel.bin is the assembled image with the on-demand modules
        # CUT OFF (SPEC.md 2.8), so compare against the same prefix rather
        # than the whole thing.  The trailer os88mod.py reads is what says
        # where that cut falls, and reusing it here is what stops this file
        # growing a second opinion about the layout.
        mine = open(binf, "rb").read()
        mine = mine[:_modcut(mine)]
        theirs = open(built, "rb").read()
        # ...less `.boot3`'s cfx_tab, which tools/os88cfx.py stamps AFTER the
        # assembly (docs/plans/MOVABLE-COLD-PLAN.md 4): zeros in this one
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import os88cfx
        with open(mapf) as mf:
            theirs = os88cfx.blank(theirs, mf.read())
        if mine != theirs:
            # **SAY WHAT DIFFERS, AND HOW OLD THE FILE IS.** This message used
            # to end at "a DIFFERENT kernel", and its advice - run `make` - is
            # the right answer for the case it was written for and useless for
            # the one that actually keeps happening: three soak rows in two
            # runs (msegnomem twice, paintpack once) have died here against a
            # PRIVATE TREE that os88build had just built, every one of them
            # passing when run alone. A tree rebuilt underneath a reader and a
            # tree that is genuinely stale are the same sentence today, and
            # they are not the same bug.
            #
            # The three readings that tell them apart cost nothing: the two
            # lengths (a truncated file is a build that was interrupted), the
            # first differing offset (near the front is a define or an
            # include; deep in .cold is a different source), and the age of
            # the file (seconds means somebody rewrote it while this ran,
            # which no amount of `make` will fix).
            n = min(len(mine), len(theirs))
            at = next((i for i in range(n) if mine[i] != theirs[i]), n)
            try:
                age = time.time() - os.path.getmtime(built)
            except OSError:
                age = float("nan")
            raise RuntimeError(
                "the map describes a DIFFERENT kernel from %s: the map is %d "
                "bytes and the file is %d, first difference at %#x, and the "
                "file was written %.1f s ago. A file only SECONDS old was "
                "rewritten while this was reading it - another row building "
                "the same private tree - and `make` is not the fix for that; "
                "otherwise run `make` (or pass the knob's --define, or "
                "$OS88_DEFINES, and $OS88_BUILD for a sub-make's own "
                "directory) before trusting any address from it."
                % (os.path.relpath(built, ROOT), len(mine), len(theirs), at,
                   age))

    out, sect, equ = _parse_map(mapf)
    if not out:
        raise RuntimeError("nasm produced an empty symbol map (%s)" % mapf)

    # **AND THE SCRATCH TREE GOES**, which it never did: this function
    # re-assembles the whole kernel into a fresh mkdtemp and every caller
    # leaves one behind - 5.8MB of kernel.asm, k.bin, k.map and the shadow
    # buildnum.inc.  ONE CALL PER EMULATOR ROW plus one per os88sym import,
    # so a session that runs the suite a few times leaks thousands: measured
    # on this container, **13,167 directories and 29GB**, which filled a 252GB
    # filesystem and began failing rows with ENOSPC far from the cause.
    #
    # It is removed HERE and not in a `finally`, on purpose: every raise above
    # is a diagnosis - a nasm failure, an empty map, a kernel that does not
    # match the image - and each one NAMES A FILE IN THIS DIRECTORY for the
    # reader to go and look at.  Only the success path has nothing left to
    # say, and by this line the map is parsed into memory.
    shutil.rmtree(tmp, ignore_errors=True)

    _cache[key] = (out, sect, equ)
    if check and os.path.exists(built):
        _disk_put(bdir, dkey, _cache[key])
    return _cache[key]


# --- the map, kept beside the build it was proven against --------------------
# The byte-identity check above is the whole proof that a map describes an
# image: assembling THESE sources with THESE defines gives exactly the bytes in
# kernel.bin. Nothing in that proof changes until one of its inputs does, so
# its answer is kept on disk under a key made of every input:
#
#   * the image itself (kernel.bin), which is what the proof is against;
#   * the defines this call assembled with, the KZ numbers included;
#   * every file the assembly can read - kernel/, boot/ (kernel.asm includes
#     ../boot/boot2.asm), apps/*.inc, and the build's and icon directory's
#     generated *.inc - because a renamed label changes the MAP and not one
#     byte of the image, so the image alone is not a sufficient key;
#   * this file, whose parse is what the entry holds.
#
# 90 files and ~8MB, hashed in ~30ms. $OS88_NOSYMCACHE=1 turns it off - every
# call proves its map from scratch, as it always used to.
_DISK = ".os88sym"
_DISK_KEEP = 8


def _disk_key(bdir, idir, defines):
    import hashlib
    if os.environ.get("OS88_NOSYMCACHE"):
        return None
    built = os.path.join(bdir, "kernel.bin")
    h = hashlib.sha256()
    try:
        with open(built, "rb") as f:
            h.update(f.read())
        h.update(("\0".join(defines)).encode())
        sr = _src()
        dirs = [(os.path.join(sr, "kernel"), None), (os.path.join(sr, "boot"), None),
                (os.path.join(sr, "apps"), ".inc"), (bdir, ".inc")]
        if idir:
            dirs.append((idir, ".inc"))
        files = [os.path.abspath(__file__)]
        for d, ext in dirs:
            if os.path.isdir(d):
                files += [os.path.join(d, n) for n in sorted(os.listdir(d))
                          if ext is None or n.endswith(ext)]
        for p in files:
            if os.path.isfile(p):
                h.update(p.encode() + b"\0")
                with open(p, "rb") as f:
                    h.update(f.read())
    except OSError:
        return None
    return h.hexdigest()[:32]


def _disk_get(bdir, dkey):
    if not dkey:
        return None
    import json
    try:
        with open(os.path.join(bdir, _DISK, dkey + ".json")) as f:
            out, sect, equ = json.load(f)
    except (OSError, ValueError):
        return None
    return out, sect, equ


def _disk_put(bdir, dkey, val):
    if not dkey:
        return
    import json
    d = os.path.join(bdir, _DISK)
    try:
        os.makedirs(d, exist_ok=True)
        fd, tmpf = tempfile.mkstemp(dir=d, suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(val, f)
        os.replace(tmpf, os.path.join(d, dkey + ".json"))   # atomic: a
        # parallel row reads the old entry or the new one, never half of one
        old = sorted((os.path.getmtime(os.path.join(d, n)), n)
                     for n in os.listdir(d) if n.endswith(".json"))
        for _, n in old[:-_DISK_KEEP]:
            os.unlink(os.path.join(d, n))
    except OSError:
        pass


def linear(name, defines=()):
    """The 20-bit address a debugger wants: <this symbol's segment>:offset.

    NOT always KERNEL_SEG - see the header. `.cold` and `.lowbss` each
    run somewhere else, and getting that wrong yields a readable address in
    the wrong place rather than an error.
    """
    s = syms(defines)
    if name not in s:
        raise KeyError("no kernel symbol %r (a package's symbols are in its "
                       "own segment and are not here)" % name)
    return segment_of(name, defines) * 16 + s[name]


# kern_mega's TABLES' TAIL (kern_mega size pass 2, kernel/mega.inc): the four
# tables only protected mode reads live past the IDT's last gate in the
# tables' block - above 1MB, wherever mega_layoutf put it on THIS machine -
# so their names are `equ` OFFSETS into the tail, not labels, and linear()
# refuses them (KeyError). tail() is the one place that knows where they are.
TAIL = ("mx_tab", "mem_sel", "mega_wtab", "mega_ustab")


def tail(name, read, sym, equ):
    """The LINEAR address of tail table NAME on the running machine.

    READ(addr, n) -> bytes reads guest memory, SYM(label) -> a label's linear
    address (the harness's own), EQU the map's equates. The tail starts at
    [mega_tbllin] + [mega_ldtend] + MEGA_IDT_SIZE: the GDT's base, the LDT on
    it, the IDT after. Before the switch (or on a refused machine) there is
    no tail and [mega_tbllin] says so (0): ValueError.
    """
    if name not in TAIL:
        raise KeyError("%r is not in kern_mega's tables' tail" % name)
    tb = int.from_bytes(bytes(read(sym("mega_tbllin"), 4)), "little")
    if not tb:
        raise ValueError("kern_mega has no tables yet (mega_tbllin is 0)")
    le = int.from_bytes(bytes(read(sym("mega_ldtend"), 2)), "little")
    return tb + le + equ["MEGA_IDT_SIZE"] + equ[name]


def wfield(slot, field, defines=()):
    """The linear address of window SLOT's record field FIELD (a W_* equate).

    The per-slot window state (W_ONSZ, W_MINW, W_NATR, W_ZOOMR, W_SUEXT,
    W_PKIND, ...) lives IN the record since kernel size pass 4, so a reader
    strides wm_wins by the kernel's own WIN_SIZE rather than indexing a side
    table - and takes both numbers from the map rather than mirroring them.
    """
    e = equates(defines)
    return linear("wm_wins", defines) + slot * e["WIN_SIZE"] + e[field]


def main(argv):
    defines, names, want_all = [], [], False
    it = iter(argv)
    for a in it:
        if a == "--define":
            defines.append(next(it))
        elif a == "--all":
            want_all = True
        else:
            names.append(a)
    s = syms(defines)
    sect = sections(defines)

    def row(n):
        # An on-demand module's symbol has no fixed segment (see SECTION_SEG),
        # and `--all` listing every symbol must not die on the 576 of them:
        # it prints the OFFSET, which is the only true thing about them, and a
        # dash where a segment would be. It was an unhandled RuntimeError, so
        # `--all` had been dead since SPEC.md 2.8 landed and every caller of
        # it - tests/xmcheck.py among them - died with it.
        try:
            seg = segment_of(n, defines)
        except RuntimeError:
            if SECTION_SEG.get(sect[n], "") is not None:
                raise
            print("%-28s %-8s %5s:%04X  %5s" % (n, sect[n], "-", s[n], "-"))
            return
        print("%-28s %-8s %04X:%04X  %05X"
              % (n, sect[n], seg, s[n], seg * 16 + s[n]))

    if want_all:
        for n in sorted(s, key=lambda k: (sections(defines)[k], s[k])):
            row(n)
        return 0
    if not names:
        print(__doc__.strip())
        return 2
    for n in names:
        if n not in s:
            print("%-28s ?" % n)
            continue
        row(n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
