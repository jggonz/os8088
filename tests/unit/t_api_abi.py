#!/usr/bin/env python3
"""The API table IS the ABI - so check it against the assembled bytes.

    python3 tests/unit/t_api_abi.py

WHAT BREAKS, AND WHY NOTHING CATCHES IT TODAY.  SPEC.md 20.3's table is cells of
several lengths packed from 0060:0010, and `apps/os88api.inc` turns each address into a
`%define` a package FAR-CALLS.  The two halves live in different files, so
they can disagree, and when they do nothing anywhere says so: the package
assembles, loads, runs, and calls the wrong kernel routine.

CLAUDE.md already names the exact way it happens and asks for it to be done by
hand after every merge - *"sort the %defines by address and look for a
duplicate"* - because it has happened: this branch and `main` both appended to
the same tail at the same time, `main`'s OSAPI_GFX_BLIT1/OSAPI_VOL_SYS landing
on this branch's OSAPI_KEY_DOWN/OSAPI_FSX_SURF.  **The merge did not
conflict.**  Two sides adding different NAMES merge clean, and the result is
two cells pointing at one another's addresses with nothing to say so until a
package calls one and gets the other.  A check performed by remembering to
perform it is not a check, so this is that comparison as a gate.

IT READS THE BINARY, NOT THE SOURCE.  `build/kernel.bin` is a flat image whose
`.text` is loaded at KERNEL_SEG:0000 - BOOT2_PAD bytes into the file since
SPEC.md 2.9 put stage 2 in front of it, which tools/os88layout.py is the one
place that knows - so a slot's address is its file offset plus that, and the cell
can simply be decoded:

    OSAPI_SLOT   1E 0E 1F  E8 lo hi  1F CB     push ds/push cs/pop ds/
                                               call near/pop ds/retf (hot, 8)
    (YSLOT)      9C FA 0E  E8 lo hi  CB 90     pushf/cli/push cs/call near
                                               task_yield.save/retf/nop - the
                                               yield cell (V2, 8)
    OSAPI_XCELL  55 BD tt tt E9 lo hi          push bp/mov bp,<target>/
                                               jmp near api_x   (hot, 7)
    OSAPI_R*     55 E8 lo hi tt tt             push bp/call api_r<kind>/
                                               dw <target>      (rare, 6)
    OSAPI_JCELL  E9 lo hi                      jmp near <stub>  (3)
    OSAPI_FCELL  9A tt tt ss ss CB             call COLD_SEG:<target>/retf (6)
    (FJSLOT)     1E 0E 1F  EA tt tt ss ss      push ds/push cs/pop ds/
                                               jmp COLD_SEG:<target> (8) - the
                                               .cold body pops DS and retf's
    OSAPI_ICELL  2E <mov with one memory operand> [98] CB
                                               the INLINE cell: the routine
                                               itself, through CS (5 or 6)
    (FIXED)      B8 01 00 3C 02 CB | 89 D0 83 F8 01 CB
                                               an inline cell with NO memory
                                               operand - kern_mega's protected-
                                               mode questions, answered in
                                               registers off kern_mega (6)

AN INLINE CELL HAS NO TARGET, AND THAT IS WHAT CHECK 6 HAS TO GET ROUND.
Since kernel size pass 4's C3 (SPEC.md 20.3) fifteen cells whose routine was
one `mov` and a `ret` ARE that routine: `mov ax, [cs:ticks] / retf`.  There
is no label to compare the published name against, so the ledger is INLINE
below - one row per cell saying which way the one access goes, in which
register, and at what: a kernel VARIABLE, resolved through os88sym exactly as
a routine is (in `.text` or `.bss`, the two sections KERNEL_SEG:offset can
name), or a WINDOW-RECORD field `[bx+W_*]`, whose displacement must equal the
equate.  So `OSAPI_GET_TICKS` must still reach `ticks` and nothing else, and
a cell that loads AL where its contract says AX, or stores where it should
load, fails as loudly as a SLOT calling the wrong routine.  An inline-shaped
cell with no row fails too, and so does a row whose cell is not inline - the
ledger cannot rot in either direction.

The cells are VARIABLE LENGTH since kernel size pass 4 (SPEC.md 20.3), so
the table is walked by each cell's decoded length and never by a stride.
For a rare cell the `E8` displacement names WHICH body (api_rs, api_rx,
api_rxc, api_rn, api_rsc), and the body decides the section the `dw` target
is resolved in.

THE BP FAMILY'S TARGET IS THE `BD` IMMEDIATE, NOT THE `E9` DISPLACEMENT.
The jump goes to the family's ONE shared body, which is the same address for
every cell of it; decoding it as the target would make check 6 fail on every
one of them and check 4 pass for the wrong reason.  What the `E9` DOES say
is WHICH body, and that decides the segment the target lives in: `api_x`
near-calls a `.text` routine, `api_rxc` and `api_rn` far-call a `.cold` one
through `api_far` (SPEC.md 20.3.2).  An FCELL's offset is `.cold` by
construction, and its segment word must BE COLD_SEG -
a cell that far-calls anywhere else is a cell somebody has mistyped.

So a target is resolved in the section its shape names, never "somewhere in
the kernel": a `.cold` offset is a perfectly good `.text` offset too, and
resolving it against the wrong table gives a plausible wrong name, which is
the trap docs/plans/DISK-CPU-PLAN.md 1 records for the profiler.

The `call`'s displacement is resolved against `tools/os88sym.py`'s map, which
asserts byte-identity with the kernel this tree just built - so a symbol here
can never describe a different binary.  That is the whole point of going to
the bytes: a source-level scan of `kernel.asm` re-derives what NASM already
decided, and the failure being defended against is precisely a disagreement
between what the source says and what got assembled.

SIX THINGS ARE CHECKED, and the last is the one worth the file.

  1. No two published names share an address, and no name is published twice.
  2. Every address is a real cell boundary, walking the table by each
     cell's decoded length (8, 7, 6 or 3 bytes, or an INLINE cell's own
     5 or 6 - SPEC.md 20.3).
  3. Every cell decodes to one of the shapes above - a cell that is none
     of them is a table somebody has written data into.
  4. Every call target lands on a real `.text` symbol.  A displacement into
     the middle of a routine assembles and runs.
  5. Every cell inside the table's extent is accounted for: published here,
     published to DRIVERS (`drivers/os88drv.inc` owns OSAPI_DRV_TASK, 0x01C7), or on the
     COMPAT list below.
  6. THE NAME AGREES WITH THE ROUTINE.  `OSAPI_GFX_LOCK` must reach
     `gfx_lock`.  Most match by the naming convention (`x`, `osapi_x`,
     `api_x` for a stub); the rest are in ALIAS, which makes that list an
     ABI ledger - moving one of those slots onto a different routine now
     costs a deliberate edit here, where a reviewer sees it.

     THE X/N REWORK MADE THIS CHECK WEAKER, and that is worth saying rather
     than pretending otherwise.  Fifteen slots used to be verified by the
     `api_<stem>` convention - a rule nobody can forget - and now name their
     real routine, so they need a ledger row a reviewer has to maintain.
     What was bought is that check 4 lands on the BODY rather than on a stub
     that trivially exists.  A real gain, and a small one against thirteen
     new exemptions.

     A cell that names a COLD body (SPEC.md 20.3.2) names the far ENTRY,
     which carries a module tag and a suffix the resident thunk it replaced
     did not: `dwf_dskw_read` where the thunk was `dskw_read`,
     `osapi_vol_at_x` where it was `osapi_vol_at`.  Those decorations say
     where the routine lives and nothing about what it is, so for a `.cold`
     target the comparison is ALSO made on the stem - the label with one
     leading `<tag>f_`/`<tag>z_` and one trailing `_x` removed - and every
     ALIAS row that named the thunk still holds.  The two whose stem is a
     different word (`ldf_ld_pkg_start`, `fcpf_fcp_door`) are rows below.
"""
import argparse
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88layout                                            # noqa: E402
sys.path.insert(0, HERE)

import os88sym                                            # noqa: E402
from harness import check as _check, eq, done            # noqa: E402,F401

# Which kernel's table is being read: "" for kern_big, the tree's name
# otherwise, prefixed to every line a check prints.
KTAG = [""]


def check(cond, what, *a, **k):
    return _check(cond, KTAG[0] + what, *a, **k)
import os88build                                       # noqa: E402
# The SHAPES live in tools/os88cells.py since kernel size pass 19 (T6): the
# generator of the SDK's CELL KINDS blocks reads the table with the same
# decoder this gate checks it with, so the two cannot disagree about what a
# rare cell is.
import os88cells                                         # noqa: E402
from os88cells import (TABLE_BASE, CELL, SHAPES, FIXED, LEN,  # noqa: E402,F401
                       fixed, inline, decode)

# Cells that exist in the kernel and are deliberately NOT published by this
# branch's SDK go in COMPAT, which is EMPTY. COMPAT_OLD is its record and
# nothing reads it: every cell on it is gone and kernel size pass 4 renumbered
# the table (SPEC.md 20.3.1), so none of these numbers names its contract any more.
COMPAT_OLD = {0x01B8: "main's OSAPI_MEM_ALLOC (paragraphs)",
          0x01C0: "main's OSAPI_MEM_FREE (paragraphs)",
          0x01C8: "main's OSAPI_MEM_AVAIL (paragraphs)",
          # SPEC.md 20.3.1's free list: it was OSAPI_FILE_MOVE, folded into
          # 0x0578's verb byte (22.25). stc/ret, no SDK name.
          0x0580: "RETIRED OSAPI_FILE_MOVE (SPEC.md 22.25)",
          # SPEC.md 50.6.6.1: OSAPI_MEM_CLAIM_LVL, a claim carrying the purge
          # floor as an argument, retired the day the floor became a thing a
          # task SETS (OSAPI_MEM_FLOOR, 0x0560). stc/ret, not published.
          0x0568: "OSAPI_MEM_CLAIM_LVL, retired (SPEC.md 50.6.6.1)"}
COMPAT = {}

# Slots whose published name is not its routine's name. Every entry is a
# deliberate ABI decision; adding one means the SDK and the kernel have
# parted on purpose. Keep the reason short and true.
ALIAS = {
    # SPEC.md 29.6: the slot is wm-shaped because a package names its own
    # WINDOW, and the routine is instance.inc's because minimizing is a fact
    # about the INSTANCE - I_FLAGS bit 0, the dock tile, the zoom.  The two
    # modules were always going to disagree about the name; what matters is
    # that OSAPI_WM_HIDE and this are different cells, since a plain hide
    # leaves a tile that does nothing (the slot's own comment has the account).
    "OSAPI_WM_MINIMIZE":  "inst_minimize",
    # SPEC.md 5.7.3: the three LINE cells clobber AX..DX and enter their
    # non-preserving shims above gfx_fill; gfx_hline and gfx_vline are the
    # kernel's own preserving pair, and the preserving gfx_pixel is gone.
    "OSAPI_GFX_PIXEL":    "gfx_pixel_n",
    "OSAPI_GFX_HLINE":    "gfx_hline_n",
    "OSAPI_GFX_VLINE":    "gfx_vline_n",
    # SPEC.md 11.103.9: a package asks for the DESKTOP'S GROUND and the
    # kernel's routine for it is the theme's, thm_desk (SPEC.md 76.2) - which
    # on a build with no themes (kern_small) is gfx_fill_gray itself, the
    # cell then naming that body. The SDK name says what it is FOR.
    "OSAPI_GFX_DESK":     "thm_desk",
    # SPEC.md 12.8.12: the CELL has its own far entry beside lzf_decomp, so
    # that its decodes - and only its - may feed an owner's progress bar; the
    # kernel's far callers keep lzf_decomp. kern_small has no feed, and its
    # cell is lzf_decomp itself (KERNEL_ALIAS)
    "OSAPI_DECOMP":       "lzf_decompc",
    # Two cells, one routine, on purpose: the difference is the STUB, not the
    # body - 0x0448 goes through OSAPI_XSTUB and overwrites ES, 0x04A0 through
    # the ordinary SLOT and does not (SPEC.md 20.11.2).
    "OSAPI_DRV_CALL_AT":  "drv_pkg_call_x",
    # SPEC.md 6.6.4: the SDK spelling says what the call COSTS and the kernel
    # routine keeps the name SPEC.md 6 documents it under. The slot numbers did
    # not move - 0x0060 and 0x0068 are what they always were - so this is a
    # rename of a %define and its call sites and nothing about the ABI changed.
    "OSAPI_FONT_CHAR_XPARENT": "font_char",
    "OSAPI_FONT_STR_XPARENT":  "font_str_x",
    "OSAPI_KEY_DOWN":     "kbd_down",
    "OSAPI_FULLSCREEN":   "wm_fullscreen",
    "OSAPI_WM_GROW":      "wm_grow_paint",
    "OSAPI_MENU_SET":     "menu_win_set",
    "OSAPI_FILE_DLG":     "api_fdlg_open",   # still a hand-written JSLOT stub
    # SPEC.md 20.3.2: the cell names the cold far entry, and these two entries
    # are named for the ROUTINE they front rather than for the slot.
    "OSAPI_PKG_START":    "ldf_ld_pkg_start",   # loader.inc's ld_pkg_start_x
    "OSAPI_FILE_COPY":    "fcpf_fcp_door",      # filecp.inc's one door, AL = the verb
    # SPEC.md 20.3's X and N cells name their target directly since the two
    # families became one body each, so a slot whose SDK spelling differs from
    # its routine's needs a row here. Fifteen of them do; these thirteen are
    # the ones the convention used to cover through an `api_<stem>` stub.
    "OSAPI_ICON_DRAW":    "icon_draw_x",
    "OSAPI_FONT_RUN":     "font_run_x",
    "OSAPI_FONT_WIDTH":   "font_width_x",
    "OSAPI_MEM_PARKSAFE": "inst_parksafe_set",
    # ...and its stronger sibling (SPEC.md 66.6.2). Both live in
    # instance.inc because both are a fact about an INSTANCE, and the
    # SDK names them for what the package is declaring rather than for
    # where the kernel keeps it.
    "OSAPI_TASK_RESTARTABLE": "inst_restart_set",
    "OSAPI_SND_FM":       "osapi_snd_fm_x",
    "OSAPI_DRV_CALL":     "drv_pkg_call_x",   # beside DRV_CALL_AT above: two
                                              # cells, one routine, on purpose
    "OSAPI_FILE_WRITE":   "dskw_write",
    "OSAPI_FILE_READ":    "dskw_read",
    "OSAPI_FILE_DELETE":  "dskw_delete",
    "OSAPI_FILE_READ_AT": "dskw_read_at",
    "OSAPI_FILE_WRITE_AT": "dskw_write_at",   # ...and its other half (18.4.7)
    "OSAPI_FILE_READ_SEQ": "dskw_read_seq",   # ...and READ_AT with a cursor (18.4.8)
    "OSAPI_FILE_WRITE_SEQ": "dskw_write_seq", # ...and APPEND with one (18.4.9)
    "OSAPI_FILE_MKDIR":   "dskw_mkdir",
    "OSAPI_FILE_RMDIR":   "dskw_rmany",
    "OSAPI_TASK_SPAWN":   "inst_pkg_spawn",
    "OSAPI_TASK_ALIVE":   "inst_pkg_alive",
    "OSAPI_FS_PROG":      "fpg_stepb",
    "OSAPI_XMEM_CAPS":    "xm_caps",
    "OSAPI_XMEM_ALLOC":   "xm_alloc",
    "OSAPI_XMEM_FREE":    "xm_free",
    "OSAPI_XMEM_COPY":    "xm_copy",
    "OSAPI_WM_TIMER":     "wm_timer_c",
    "OSAPI_TASK_PARK":    "inst_task_park",
    "OSAPI_WM_TITLE":     "wm_title_set",
    "OSAPI_GFX_PEN":      "gfx_pen_cf",
    "OSAPI_TOAST":        "toast_show",
    "OSAPI_BATCH_BEGIN":  "dsk_batch_begin",
    "OSAPI_BATCH_END":    "dsk_batch_end",
    "OSAPI_REBOOT":       "ui_reboot_post",
    # ...and SPEC.md 75.2's, where the divergence IS the contract: the slot
    # does not close the window, it REQUESTS a close that the next UI pass
    # spends - because the caller is standing in the segment the close is
    # about to free. A cell named for the routine would be the honest name
    # for the wrong promise.
    "OSAPI_WM_CLOSE":     "wm_close_req",
}

SDK_FILES = os88cells.SDK_FILES


def slots():
    """[(name, address, file)] for every published cell, both SDKs."""
    return os88cells.sdk_cells(ROOT)


# The INLINE cells (SPEC.md 20.3): published name -> (direction, register,
# operand, trailing ops). The operand is a kernel variable's label, or
# "[bx+W_*]" for a window-record word. Every row is a register contract as
# well as a name: evq_pending's is "AL, widened to AX by cbw".
INLINE = {
    "OSAPI_GET_TICKS":     ("load",  "ax", "ticks", ()),
    "OSAPI_SET_COLOR":     ("store", "al", "gfx_color", ()),
    "OSAPI_SRAND":         ("store", "ax", "osapi_seed", ()),
    "OSAPI_CPU_INFO":      ("load",  "ax", "cpu_tier", ()),   # AH = [cpu_feat], the byte after
    "OSAPI_MENU_OWNER":    ("load",  "bx", "menu_win", ()),
    "OSAPI_BOOT_TICKS":    ("load",  "ax", "boot_ticks", ()),
    "OSAPI_EVQ_PENDING":   ("load",  "al", "evq_count", ("cbw",)),
    "OSAPI_VOL_SYS":       ("load",  "bl", "dsk_bootvol", ()),
    "OSAPI_GFX_BLIT1_PEN": ("store", "ax", "gfx_b1ink", ()),  # AH -> gfx_b1pap, adjacent
    "OSAPI_ICON_PEN":      ("store", "ax", "ico_c1", ()),     # AH -> ico_c2, adjacent
    # (the ten window-handler setters that were rows here left the table with
    # kernel size pass 19's window class, SPEC.md 11.104)
}


# ...and the INLINE cells with NO memory operand (kernel size pass 14) are
# os88cells.FIXED: the ledger is the BYTES themselves, so it lives with the
# decoder that recognises them.


# PER-KERNEL DOOR ROWS (SPEC.md 20.3.4, kernel size pass 19's T5): a door cell
# a kernel has no body for holds its INDEX with a refusal entry (RDREF, or an
# RDPUB naming a refusal by equ), so one package binary reaches the same
# index on every kernel. The value is the routine the entry must name there.
# OSAPI_FILE_PLACE (SPEC.md 19.12.8) has a body on kern_mega alone: kern_big
# and kern_emu hold its index with `.cold`'s api_refusec (an RN refusal must
# far-return; there it is an equ for OSAPI_VOL_STAT's no-volume exit,
# dwf_dskw_vstat.bad, the same CF = 1 / AX = 1), kern_small ends its table
# before it (20.3.4), and kern_mega's body is disk.inc's dsk_fpl_door
DOOR_OWN = {
    "big": {"OSAPI_XMEM_SEL": "api_refuse", "OSAPI_XMEM_RUN": "api_refuse",
            "OSAPI_FILE_PLACE": "api_refusec"},
    "emu": {"OSAPI_XMEM_SEL": "api_refuse", "OSAPI_XMEM_RUN": "api_refuse",
            "OSAPI_FILE_PLACE": "api_refusec"},
    "mega": {"OSAPI_FILE_PLACE": "dsk_fpl_door"},
    # kern_small's api_refuse IS xm_copy (`mov ax, 1 / stc / ret`), and its
    # OSAPI_FS_OP body is that refusal too (no file-list engine ops); the one
    # RCS refusal is `.cold`'s api_refusec (no volume check)
    "small": {"OSAPI_XMEM_SEL": "xm_copy", "OSAPI_XMEM_RUN": "xm_copy",
              "OSAPI_FS_OP": "xm_copy", "OSAPI_VOL_CHECK": "api_refusec"},
}


# ...and the cells a kernel deliberately spends as NOPs and a `retf`: the
# call succeeds and does nothing, which is the contract there.
KERNEL_NOP = {
    "small": {"OSAPI_GFX_BLIT1_PEN",    # no pen on kern_small (kernel.asm)
              "OSAPI_THM_SET",          # no themes to set (SPEC.md 76)
              "OSAPI_WM_ONWHEEL"},      # no wheel dispatch (SPEC.md 13.18)
}

# ...and a routine a kernel names differently (ALIAS above, per kernel).
KERNEL_ALIAS = {
    "small": {"OSAPI_GFX_DESK": "gfx_fill_gray",   # no themes: the ground IS
              "OSAPI_DECOMP": "lzf_decomp"},       # (no feed, SPEC.md 12.8.12)
                                                   # gfx_fill_gray (ALIAS's note)
}


# The stem of a cold far entry: `dwf_dskw_read` -> `dskw_read`,
# `osapi_vol_at_x` -> `osapi_vol_at`, `lzf_decomp` -> `decomp`.  One tag,
# one suffix, and only for a target the shape says is `.cold`.
COLD_TAG = re.compile(r"^[a-z]{2,4}[fz]_(?=[a-z])")


def stem(name):
    name = COLD_TAG.sub("", name, count=1)
    return name[:-2] if name.endswith("_x") else name


def check_inline(name, addr, got, label_at, equ):
    """Check 6 for an INLINE cell: the access is the one the ledger names."""
    d, reg, opd, extra = got
    if not check(name in INLINE, "%s (0x%04X) is an INLINE cell with no INLINE row" % (name, addr),
                 "an inline cell has no routine to check the name against, so it needs a "
                 "ledger row saying what it reads or writes", got="%s %s %r" % (d, reg, opd)):
        return
    wd, wreg, wopd, wextra = INLINE[name]
    check((d, reg, extra) == (wd, wreg, wextra),
          "%s (0x%04X) is a %s of %s%s" % (name, addr, d, reg, "".join(" + " + e for e in extra)),
          "the cell's access disagrees with its contract", got="%s %s %s" % (d, reg, extra),
          want="%s %s %s" % (wd, wreg, wextra))
    if wopd.startswith("[bx+"):
        field = wopd[4:-1]
        check(opd[0] == "bx" and opd[1] == equ.get(field),
              "%s (0x%04X) addresses %r, not %s" % (name, addr, opd, wopd),
              "a window-record setter writing the wrong word of the record",
              got=repr(opd), want="bx+%s = %r" % (field, equ.get(field)))
        return
    here = [] if opd[0] != "abs" else \
        label_at.get((".text", opd[1]), []) + label_at.get((".bss", opd[1]), [])
    check(wopd in here,
          "%s (0x%04X) addresses %s" % (name, addr,
                                        "/".join(here) or "0x%04X" % opd[1] if opd[0] == "abs" else repr(opd)),
          "the SDK name and the variable the cell touches have parted",
          got="/".join(here) or repr(opd), want=wopd)


# THE FOUR KERNELS (abi-3, gkm-2: kernel size pass 19). One SDK serves every
# kernel, so the table must decode, and every published name agree with its
# routine, on each of them - and the per-kernel exceptions are LEDGER rows
# below, never a skipped kernel. kern_big, kern_small and kern_emu are read
# through os88sym's PROVEN map (re-assembled with the tree's own defines and
# compared byte for byte with its kernel.bin); kern_mega through the map its
# own build wrote in the same nasm run as the image, which is how os88sym
# itself reads kern_mega (_mega_map) - and which is refused here when it is
# older than the image or the sources.
TREES = {"big": ("", ()), "small": ("smallk", ("KERN_SMALL",)),
         "emu": ("emuk", ("KERN_BIG", "KERN_EMU")), "mega": ("megak", None)}


def newest_source():
    t = 0.0
    for d in ("kernel", "boot"):
        for p in glob.glob(os.path.join(ROOT, d, "*.inc")) + \
                glob.glob(os.path.join(ROOT, d, "*.asm")):
            t = max(t, os.path.getmtime(p))
    return t


def tree_map(kernel):
    """(kernel.bin path, (off, sect, equ)) for `kernel`, or (why, None)."""
    sub, defines = TREES[kernel]
    bdir = os88build.at(os.path.join("build", sub)) if sub else os88build.at("build")
    kbin = os.path.join(bdir, "kernel.bin")
    rel = os.path.relpath(bdir, ROOT)
    if not os.path.isfile(kbin):
        return "no kernel.bin in %s (`make %s`)" % (rel, kernel), None
    if kernel == "big":
        return kbin, (os88sym.syms(), os88sym.sections(), os88sym.equates())
    if os.path.getmtime(kbin) + 1 < newest_source():
        return "%s is older than the kernel sources (`make %s`)" % (rel, kernel), None
    if defines is None:                         # kern_mega: its build's own map
        full = os.path.join(bdir, "kernel-full.bin")
        mapf = os.path.join(bdir, "kernel.map")
        if not os.path.isfile(mapf) or \
                os.path.getmtime(mapf) + 1 < os.path.getmtime(full if os.path.isfile(full) else kbin):
            return "%s has no map as new as its image (`make %s`)" % (rel, kernel), None
        return kbin, os88sym._parse_map(mapf)
    was = os.environ.get("OS88_BUILD")
    os.environ["OS88_BUILD"] = rel
    try:
        return kbin, (os88sym.syms(defines), os88sym.sections(defines),
                      os88sym.equates(defines))
    except RuntimeError as e:
        return "%s: %s" % (rel, str(e).split(".")[0]), None
    finally:
        if was is None:
            os.environ.pop("OS88_BUILD", None)
        else:
            os.environ["OS88_BUILD"] = was


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kernel", action="append", choices=sorted(TREES),
                    help="check this kernel's table (repeatable). Default: "
                         "kern_big, and every other tree whose build is "
                         "current - a missing or stale one is NAMED, not failed")
    ap.add_argument("--all", action="store_true",
                    help="all four, and a missing or stale tree FAILS")
    a = ap.parse_args()
    want = sorted(TREES) if a.all else (a.kernel or [])
    for k in ("big", "small", "emu", "mega"):
        if want and k not in want:
            continue
        kbin, maps = tree_map(k)
        if maps is None:
            if want:
                _check(False, "kern_%s's table can be read" % k, kbin)
            else:
                print("  not checked: kern_%s - %s" % (k, kbin))
            continue
        KTAG[0] = "" if k == "big" else "[kern_%s] " % k
        check_kernel(k, kbin, maps)
    KTAG[0] = ""
    done("t_api_abi")


def check_kernel(kernel, kbin, maps):
    blob = open(os.path.join(ROOT, kbin), "rb").read()
    # ...and drop stage 2, so every address below is an offset into `.text`
    # exactly as it was before SPEC.md 2.9 (tools/os88layout.py)
    blob = blob[os88layout.boot2_pad(ROOT):]
    off, sect, equ = maps
    cold_seg = equ["COLD_SEG"]
    # (section, offset) -> the labels there, for the two sections a cell can
    # name. Several labels can share an offset (an entry point and its
    # fallthrough alias), so this is a list.
    label_at = {}
    for n, o in off.items():
        if sect.get(n) in (".text", ".cold", ".bss", ".mega"):
            label_at.setdefault((sect[n], o), []).append(n)
    bodies = {b: off[b] for b in os88cells.BODIES if b in off}
    tend = off["osapi_table_end"]
    starts = []
    a = TABLE_BASE
    while a < tend:
        k, t, w = decode(blob, a, bodies, cold_seg)
        if not check(k is not None, "the table does not decode at 0x%04X" % a, "a cell of no known shape", got=t):
            break
        starts.append(a)
        a += os88cells.cell_len(k, t)
    check(a == tend, "the table walk ends at 0x%04X, not osapi_table_end 0x%04X" % (a, tend), "cell lengths disagree")
    startset = set(starts)

    pub = slots()

    # 1. one name per address, one address per name
    by_addr, by_name = {}, {}
    for name, addr, src in pub:
        if addr in by_addr:
            check(False, "slot 0x%04X is published TWICE" % addr,
                  "two branches appended to the same tail and the merge did not "
                  "conflict - one of these packages calls the other's routine",
                  got="%s (%s) and %s (%s)" % (name, src, by_addr[addr][0], by_addr[addr][1]),
                  want="one name per cell")
        else:
            by_addr[addr] = (name, src)
        if name in by_name:
            check(False, "%s is published twice (0x%04X and 0x%04X)"
                  % (name, by_name[name], addr), "the later %define silently wins")
        else:
            by_name[name] = addr

    # 2. every address is a real cell
    top = max(by_addr)
    for addr, (name, _) in sorted(by_addr.items()):
        check(addr in startset,
              "%s at 0x%04X is not a cell boundary" % (name, addr),
              "cells are walked by length from 0x%04X; a misaligned address lands "
              "mid-cell and far-calls into the middle of a DS switch" % TABLE_BASE)

    # 3/4/6. shape, target, and the name/routine agreement
    for addr, (name, src) in sorted(by_addr.items()):
        kind, tgt, where = decode(blob, addr, bodies, cold_seg)
        if not check(kind is not None,
                     "%s (0x%04X) is not a slot cell" % (name, addr),
                     "the cell is none of the known shapes - the table has "
                     "been overwritten, a cell reaches the wrong body, or "
                     "the address is past the table's end",
                     got=tgt, want=SHAPES):
            continue
        if kind == "INLINE":
            check_inline(name, addr, tgt[1], label_at, equ)
            continue
        if kind == "NOP":
            check(name in KERNEL_NOP.get(kernel, ()),
                  "%s (0x%04X) is a do-nothing cell on kern_%s" % (name, addr, kernel),
                  "a cell spent as NOPs answers nothing; KERNEL_NOP names the "
                  "ones a kernel deliberately does not implement",
                  got=tgt[1], want="a KERNEL_NOP row")
            continue
        if name in KERNEL_NOP.get(kernel, ()):
            check(False, "%s (0x%04X) is in KERNEL_NOP but its cell is a %s" % (name, addr, kind),
                  "a stale exception silently exempts nothing")
        if kind == "FIXED":
            fx = dict(FIXED)
            check(fx.get(name) == tgt[1],
                  "%s (0x%04X) is the fixed cell %s" % (name, addr, tgt[1]),
                  "an inline cell of no memory operand that is not this name's "
                  "own bytes - the answer the SDK publishes for it has changed",
                  got=tgt[1], want=fx.get(name, "no FIXED row"))
            continue
        own = {}
        if name in INLINE or name in FIXED:
            check(False, "%s (0x%04X) is in INLINE but its cell is a %s" % (name, addr, kind),
                  "the ledger names an inline cell that is not one - remove the row, "
                  "or the cell lost its inline body")
        names = label_at.get((where, tgt), [])
        if not check(bool(names),
                     "%s (0x%04X, %s) reaches %s:0x%04X, which is not a label there"
                     % (name, addr, kind, where, tgt),
                     "a displacement into the middle of a routine assembles "
                     "cleanly and runs wrong - and a .cold offset resolved "
                     "against .text is a plausible wrong name"):
            continue
        s = name[len("OSAPI_"):].lower()
        want = {ALIAS[name]} if name in ALIAS else {s, "osapi_" + s, "api_" + s}
        if own.get(name):
            want = {own[name]}
        elif name in KERNEL_ALIAS.get(kernel, {}):
            want = {KERNEL_ALIAS[kernel][name]}
        seen = set(names)
        if kind == "YSLOT":                   # task_yield.save: the routine
            seen |= {n.split(".")[0] for n in names}
        if where == ".cold":
            seen |= {stem(n) for n in names}
        check(bool(seen & want),
              "%s (0x%04X) reaches %s" % (name, addr, "/".join(names)),
              "the SDK name and the kernel routine have parted. If this is "
              "deliberate, add it to ALIAS in this file so a reviewer sees it",
              got="/".join(names), want=" or ".join(sorted(want)))

    # 5. nothing unaccounted for inside the table
    for addr in starts:
        if addr in by_addr or addr in COMPAT:
            continue
        kind, tgt, where = decode(blob, addr, bodies, cold_seg)
        names = label_at.get((where, tgt), []) if kind else []
        check(False, "cell 0x%04X is in the table and published nowhere" % addr,
              "either it is a new slot whose %define was forgotten - packages "
              "cannot reach it - or a retired one that needs a COMPAT entry here",
              got="%s -> %s" % (kind, "/".join(names) or tgt), want="a %define or a COMPAT row")

    # ...and the ledger must not rot: an ALIAS naming a slot nobody publishes
    # any more is a line that will never be read again.
    dnames = {n for n, _ in os88cells.sdk_doors(ROOT)}
    for name in ALIAS:
        check(name in by_name or name in dnames, "ALIAS names %s, which no SDK publishes" % name,
              "remove the row - a stale exception silently exempts nothing")
    for name in list(INLINE) + list(FIXED):
        check(name in by_name, "INLINE names %s, which no SDK publishes" % name,
              "remove the row - a stale exception silently exempts nothing")

    # 7. THE DOOR (SPEC.md 20.3.3, 20.3.4). Every published door cell is an
    # index into rd_tab, the SAME index on every kernel - one package binary
    # serves all four - and the SDK's CELL KINDS blocks carry it. Each
    # index's word must reach the routine its name promises (the rules of
    # check 6, plus DOOR_OWN's refusal entries), in the section its kind's
    # range names; and the block must match this kernel's rdp_ equates.
    doors = os88cells.kernel_doors(blob, off, equ)
    if kernel == "big":
        for bad in os88cells.stale(doors, ROOT):
            check(False, "the SDK's CELL KINDS blocks match the door", bad)
    block = {}
    for rel in SDK_FILES:
        block.update(os88cells.block_rare(rel, root=ROOT) or {})
    dpub = {n for n, _ in os88cells.sdk_doors(ROOT)}
    downs = DOOR_OWN.get(kernel, {})
    for name in sorted(dpub):
        # PAST THIS KERNEL'S TABLE is a refusal too (SPEC.md 20.3.4): the
        # door's limit compare (`.lim`, `jae .ref`) answers an index at or
        # past RD_N - RD_P with RDREF's CF = 1, AX = 1, so a kernel with no
        # room for a refusal entry (kern_small's locked rung) may simply end
        # its table before a cell it refuses - never MID-table, where the
        # next cell's index would move
        bix = block.get(name)
        if name not in doors and bix and "RD_N" in equ and "RD_P" in equ \
                and bix[0] >= equ["RD_N"] - equ["RD_P"]:
            check(True, "%s is past this kernel's door, which refuses it" % name)
            continue
        if not check(name in doors, "%s is in this kernel's door" % name,
                     "the SDK says OS88_DOOR and rd_tab has no RDPUB/RDREF for it - "
                     "a package's site reaches whatever index it was given"):
            continue
        ix, kind, tgt, where = doors[name]
        check(block.get(name) == (ix, kind),
              "%s is door index 0x%02X (%s) here, as the SDK's block says" % (name, ix, kind),
              "ONE package binary serves every kernel, so an index may not differ "
              "between kernels (SPEC.md 20.3.4)", got="0x%02X %s" % (ix, kind),
              want=repr(block.get(name)))
        names = label_at.get((where, tgt), [])
        if not check(bool(names), "%s (door 0x%02X, %s) reaches %s:0x%04X, which is not a label there"
                     % (name, ix, kind, where, tgt),
                     "a word into the middle of a routine"):
            continue
        s_ = name[len("OSAPI_"):].lower()
        want = {ALIAS[name]} if name in ALIAS else {s_, "osapi_" + s_, "api_" + s_}
        if name in downs:
            want = {downs[name]}
        seen = set(names)
        if where == ".cold":
            seen |= {stem(n) for n in names}
        check(bool(seen & want), "%s (door 0x%02X) reaches %s" % (name, ix, "/".join(names)),
              "the SDK name and the kernel routine have parted. If this is "
              "deliberate, add it to ALIAS (or DOOR_OWN for one kernel)",
              got="/".join(names), want=" or ".join(sorted(want)))
    for name in sorted(set(doors) - dpub):
        check(False, "the door's %s is published" % name,
              "rd_tab has an RDPUB the SDK does not say OS88_DOOR for")
    for name in downs:
        check(name in dpub, "DOOR_OWN names %s, a published door cell" % name,
              "remove the row - a stale exception silently exempts nothing")
    rare_here = set(doors)

    print("t_api_abi: %s%d published slots (%d aliased, %d inline, %d compat, "
          "%d door), table 0x%04X..0x%04X"
          % (KTAG[0], len(by_addr), len(ALIAS), len(INLINE), len(COMPAT),
             len(rare_here), TABLE_BASE, top))


if __name__ == "__main__":
    main()
