#!/usr/bin/env python3
"""One place for the kernel geometry the harness mirrors - and a guard that
fails LOUDLY when the kernel moves under it.

    python3 tools/os88geom.py          # check every mirrored constant, print

A LOCAL COPY REPORTED STALE IS A BUG WAITING, not noise, and the cost of one
is not the wrong number - it is the DAY spent believing the feature under test
is broken. `scan` reported four for as long as it had no caller: `MBAR_H` was
19 in tests/dispcorner.py, dispfsx.py and dispmcfs.py and 18 in
tests/tpdraw.py, against a kernel that has said 20 since the first commit in
the repository. All four are corrected, and what they changed was looked at:

  * dispcorner.py slices its comparison at `MBAR_H*pw*3` and re-adds `MBAR_H`
    to every coordinate it reports, the SAME constant, so it cancelled
    exactly and no reported coordinate was ever off. Its `room` calculation
    at :729 is the one place it bit - one row too much of drag room, which
    `(min(40,room)//8)*8` usually rounded away but could flip a CGA
    "no vertical room - SKIPPED" branch;
  * tpdraw.py, dispfsx.py and dispmcfs.py use it as a FILTER rather than as a
    cancelling pair, so menu-bar rows 18-19 survived it. Static today, one
    repaint away from a false failure.

`scan` HAS A CALLER NOW - tests/unit/t_mirror.py, in the fast tier, which
fails on any stale copy. That is what turns this module from a thing you can
run into a thing that runs. The four above are the argument for it: they were
sitting in this docstring, correctly described, for as long as nothing read
it.

WHY THIS EXISTS. Nine scripts had their own copy of the window record's
stride, the desktop's zone pitch and the Disk window's row height, and the
kernel moved four times: WIN_SIZE went 26 -> 28 when SPEC.md 13.7 added
W_ONMOUSEUP, 28 -> 30 for 13.8.2's W_ONDRAG and 30 -> 34 for 13.9's timer
pair - this guard caught the last two on the next run, which is exactly what
it is for - and SPEC.md 26.4's square CGA icon took the zone pitch 60 -> 34
and its width 48 -> 32. Every copy that did not follow went on returning
NUMBERS - a stride that decodes window 1 as garbage and reads it as unused, a
double-click 22px below a 14-row zone that lands on bare desktop - and both
failures look exactly like the FEATURE UNDER TEST being broken:

  * `tools/sucheck.py` and `tools/callfront.py` saw one window where there
    were two, so every "the newest window" pick was the older one;
  * `tests/dispcp.py`'s own `_cp_win` walked the table at 26 while the rest
    of that file used 28, so finding the Control Panel was luck;
  * a session lost an afternoon to "the second Disk window never opens",
    which was this and not the window manager.

IT HAS NOW HAPPENED A SECOND TIME, to a constant this module was not yet
covering. Nine harness scripts each wrote down `VID_CTX_SZ = 42` - SPEC.md
39.14's per-display context stride - and the record grew twice under them:
39.18's adapter kind, then 6.1.10's `vid_tseg`, which took `VID_CTX_W` from 18
to 19 and the stride from 42 to 44. Every copy went on reading display 1's
record TWO BYTES EARLY and returning numbers: a secondary card "32858 px
wide", an origin at x=340. `dispsave`, `dispnp` and `dockmark` all failed as
though the WINDOW SYSTEM were broken, which cost a bisect across 27 commits to
disbelieve.

What let it hide is worth stating on its own: **the constant that moved was a
DERIVED one** (`VID_CTX_SZ` is `VID_CTX_W*2+5` in vidsel.inc, an expression
`_equs` deliberately refuses to evaluate), and `scan` was comparing local
copies against `_MIRROR` alone. So the guard was watching the inputs and not
the answer. It compares against `_KNOWN` now - mirrored AND derived.

AND A FOURTH TIME, one level down from any of them: **the tree builds TWO
kernels off one source**, and this module mirrored ONE of them without saying
so. `WIN_SIZE` was 34 on kern_big and 28 on kern_small (72 / 65 since size
pass 4 folded the side tables in; SPEC.md 13.7's
W_ONMOUSEUP pair and 13.9's timers are kern_big's), the parser below took the
FIRST `equ` it saw, and `verify` compared it against that same first `equ` -
so the guard agreed with itself and every script pointed at kern_small
decoded the window table at the wrong stride. It returns NUMBERS, which is
the founding failure exactly: a Disk window at (103, 20, 322, 155) followed
by a second "window" at (60, 552, 93, 0), read as a package that failed to
launch. It cost a session of looking at the on-demand module that had just
been built, which was fine.

So this module now knows WHICH KERNEL, off `$OS88_DEFINES` - os88sym.py's own
knob, and the one every script pointed at kern_small already sets. A mirrored
constant may carry a value per arm, and one that exists on only one arm
(vidsel.inc's extended-desktop record is kern_big's whole) is REFUSED on the
other rather than answered with the big number: a script reading `VID_CTX_SZ`
on kern_small has no such record to read, and a plausible integer is how the
last three of these hid.

The lesson is the tree's own (SPEC.md 22's `fm_hit` discipline): the drawn
thing and the tested thing must come from ONE place. So this module is that
place, and it does two things no per-file copy can.

**It reads the guest wherever the kernel does.** `desk_rows`, `desk_zstep`,
`desk_zh1` and `vid_desk_zx` are live words - the adapter decides them at
boot and SPEC.md 39.11.2's Display page can change them while the machine
runs - so nothing here writes them down. Only assembly-time constants with
no published copy are mirrored.

**And every mirrored constant is CHECKED against the kernel source at
import**, by parsing the `equ`s out of the .inc files. A constant that moves
is then an error with the old and new values in it, on the next run of any
script, rather than a wrong coordinate nobody attributes for a day. That is
the whole point: this file cannot go stale quietly, which is the property the
nine copies lacked.
"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class GeomError(Exception):
    pass


# --- WHICH KERNEL -----------------------------------------------------------
#
# `make` sends -DKERN_BIG and `make small` sends -DKERN_SMALL, and the two
# disagree about the window record's stride - so a harness that does not know
# which one it is driving cannot decode wm_wins at all. $OS88_DEFINES is
# os88sym.py's knob for exactly this and every script pointed at kern_small
# already sets it (with $OS88_BUILD, for the map), so nothing new has to be
# threaded through and a plain run is unchanged.
_DEFINES = tuple(d for d in os.environ.get("OS88_DEFINES", "")
                 .replace(",", " ").split() if d)
ARM = "small" if "KERN_SMALL" in _DEFINES else "big"


# --- the mirrored constants -------------------------------------------------
#
# name -> (kernel file, value). The value is what this module uses; the file
# is where `verify` goes to find out whether it is still true. Anything the
# kernel computes at run time is NOT here - see the module docstring.

_MIRROR = {
    # kernel/wm.inc - the window record (SPEC.md 11)
    #
    # PER ARM, and the first constant here that is: kern_small stops the
    # record where SPEC.md 13.7 starts, so it is 28 there and 34 on kern_big.
    # A dict value means "this is not one number", and `verify` then reads the
    # kernel with the OTHER arm's %ifdef folded out rather than taking the
    # first `equ` in the file - which is what it did, and which made the guard
    # agree with itself while every kern_small script decoded garbage.
    "WIN_SIZE": ("kernel/wm.inc", {"big": 52, "small": 49}),
    "MAX_WIN": ("kernel/wm.inc", {"big": 12, "small": 6}),
    # kernel/driver.inc - "No hardware found", the refusal a driver row shows
    # when its attach finds no device: tests/netcoexist.py and tests/zipnone.py
    # both read it off the row (SPEC.md 51.3, 138.5).
    "DRVE_HW": ("kernel/driver.inc", 5),
    # kernel/driver.inc - a driver row (SPEC.md 51.2). DRVR_SEG is "is it
    # loaded", which is the only way a host-side script can SEE a driver
    # come and go - tests/xmcheck.py watches XMEM.DRV arrive and
    # tests/dossnd.py watches SOUND.DRV get out of a DOS program's way
    # (SPEC.md 51.11).
    # kernel/hiber.inc - where kern_dos lands (SPEC.md 96.40.2), mirrored in
    # kerndos/kdlayout.inc because the kernel STAGES the handoff and kern_dos
    # IS the handoff. Two host scripts read it now: tests/kdos.py builds the
    # gate blob at it, and tests/unit/t_kdapi.py scans the assembled images
    # for far calls carrying it as a segment (SPEC.md 96.44.6).
    "KD_SEG": ("kernel/hiber.inc", 0x0060),
    # kernel/diskw.inc - the copy engine's "it will not fit" (SPEC.md 22.5.2),
    # read back out of [fcp_err] by tests/fcpcopy.py and tests/fcproom.py.
    "FERR_FULL": ("kernel/diskw.inc", 6),
    "DRVR_SEG": ("kernel/driver.inc", 2),
    "DRVR_SIZE": ("kernel/driver.inc", 16),     # os88marty.drv_read's stride
    "W_FLAGS": ("kernel/wm.inc", 0),
    "W_X": ("kernel/wm.inc", 2),
    "W_Y": ("kernel/wm.inc", 4),
    "W_W": ("kernel/wm.inc", 6),
    "W_H": ("kernel/wm.inc", 8),
    "W_TITLE": ("kernel/wm.inc", 10),
    # ...and the title bar's two boxes, which a scripted click has to land
    # INSIDE. Mirrored the day tests/xmcheck.py was found aiming at a
    # hard-coded (W_X+14, W_Y+5) for a window it assumed sat at x=180: the
    # window came up at 175, the click hit the title bar, and the gate
    # reported an extended-memory leak for a window that never closed.
    "WM_BOX_X0": ("kernel/wm.inc", 8),
    "WM_BOX_W": ("kernel/wm.inc", 10),
    "WM_BOX_Y0": ("kernel/wm.inc", 4),
    "WM_BOX_Y1": ("kernel/wm.inc", 14),
    # ...and the WINDOWS theme's three buttons (SPEC.md 76.14.3), which stand
    # at the RIGHT of every window's title bar and are measured from its right
    # edge: a button's left column is W_X + W_W - WN_*. close_xy and os88ui's
    # raise point read these when the theme is live.
    "WN_CLOSE": ("kernel/winmod.inc", 19),
    "WN_MAX": ("kernel/winmod.inc", 37),
    "WN_MIN": ("kernel/winmod.inc", 53),
    "WN_BTY": ("kernel/winmod.inc", 2),
    "WN_BTH": ("kernel/winmod.inc", 14),
    "THM_WIN": ("kernel/vga12.inc", 3),
    "W_MENUS": ("kernel/wm.inc", 14),
    "W_SEG": ("kernel/wm.inc", 18),
    "WF_SIZABLE": ("kernel/wm.inc", 4),
    "WF_FULL": ("kernel/wm.inc", 8),
    "WF_NOSNAP": ("kernel/wm.inc", 16),
    "WF_SAVEU": ("kernel/wm.inc", 32),
    "WF_OWNBG": ("kernel/wm.inc", 64),
    "WF_KEEPH": ("kernel/wm.inc", 128),
    "WF_1BPP": ("kernel/wm.inc", 0x2000),
    "WF_USRSZ": ("kernel/wm.inc", 0x0200),
    # ...and the other two bits sharing the shape byte, mirrored for
    # WF_HIBITS' sake - see the derivation below.
    "WF_NOANIM": ("kernel/wm.inc", 0x4000),
    "WF_STALE": ("kernel/wm.inc", 0x8000),
    # ...and the desk layer's two (SPEC.md 11.103), in the same byte
    "WF_DESK": ("kernel/wm.inc", 0x0400),
    "WF_HOVER": ("kernel/wm.inc", 0x0800),
    # kernel/instance.inc - the instance record (SPEC.md 29)
    "I_STATE": ("kernel/instance.inc", 0),
    "I_FLAGS": ("kernel/instance.inc", 1),
    "IF_DESK": ("kernel/instance.inc", 4),
    "I_KIND": ("kernel/instance.inc", 2),
    "I_TASK": ("kernel/instance.inc", 3),
    "I_WIN": ("kernel/instance.inc", 4),
    "I_SPTR": ("kernel/instance.inc", 6),
    "I_SIZE": ("kernel/instance.inc", 8),
    "KIND_FILES": ("kernel/instance.inc", 1),
    "KIND_PKG": ("kernel/instance.inc", 0x80),
    "I_ICON": ("kernel/instance.inc", 10),
    "I_NAME": ("kernel/instance.inc", 12),
    "I_CYC": ("kernel/instance.inc", 28),
    "I_RECSZ": ("kernel/instance.inc", 32),
    "INST_MAX": ("kernel/instance.inc", {"big": 12, "small": 6}),
    # kernel/dock.inc - the strip (SPEC.md 30)
    "DOCK_H": ("kernel/dock.inc", 24),
    "DOCK_X0": ("kernel/dock.inc", 8),
    "DOCK_STEP": ("kernel/dock.inc", 28),
    "DOCK_TILE_W": ("kernel/dock.inc", 24),
    "DOCK_TILE_H": ("kernel/dock.inc", 20),
    # kernel/desk.inc - the drive column (SPEC.md 26.1/26.4)
    "DESK_ZY0": ("kernel/desk.inc", 32),
    "DESK_ZW": ("kernel/desk.inc", 32),
    "DESK_COLW": ("kernel/desk.inc", 44),
    "DESK_ZOVER": ("kernel/desk.inc", 2),
    # ...and the ONE CELL every desktop item sits in (SPEC.md 26.9), per arm:
    # kern_small's is the drive zone it always was, kern_big's a shortcut's
    # twelve-glyph caption wide
    "DESK_CW": ("kernel/desk.inc", {"big": 96, "small": 32}),
    "DESK_PX": ("kernel/desk.inc", {"big": 102, "small": 44}),
    # desk_zslot / desk_zpin: one whole byte, the cell, or DSL_NONE (26.9.2)
    "DSL_NONE": ("kernel/desk.inc", 0xFF),
    # kernel/desksc.inc - one LINK row, which is OSAPI_DESK_ITEM's record too
    "SC_REC": ("kernel/desksc.inc", {"big": 128}),   # OS88_SHORTCUTS: big only
    # ...and the rows the table never exceeds - tests/desksc.py's and
    # tools/os88stik.py's (SPEC.md 110) copies are checked against it
    "SC_MAX": ("kernel/desk.inc", {"big": 15}),
    # kernel/disk.inc - the volume table (SPEC.md 18.7)
    # PER ARM (SPEC.md 51.0): kern_small can load no driver, so it can have no
    # DVK_DRV volume, so every volume it will ever have is one of the four
    # BIOS floppies SPEC.md 18.98 allows.
    "DVOL_MAX": ("kernel/disk.inc", {"big": 8, "small": 4}),
    "DV_KIND": ("kernel/disk.inc", 0),
    "DV_FLAGS": ("kernel/disk.inc", 2),
    "DV_SIZE": ("kernel/disk.inc", 16),
    "DVK_BIOS": ("kernel/disk.inc", 0),
    "DVK_DRV": ("kernel/disk.inc", 1),
    "DVK_FREE": ("kernel/disk.inc", 0xFF),
    "DRVC_IMG": ("kernel/disk.inc", {"big": 0x41}),  # a mounted image's row (18.101): OS88_IMG, big only
    # kernel/files.inc - a Disk window's list (SPEC.md 22)
    "FM_ROW_Y0": ("kernel/files.inc", 22),
    "FM_ROW_H": ("kernel/files.inc", 16),
    "FM_CGA_ROW_H": ("kernel/files.inc", 7),
    "VID_CGA": ("kernel/viddet.inc", 2),
    # ...and two fields of its per-window state block, which is what lets a
    # harness ask WHERE THE LIST IS SCROLLED TO instead of assuming row 0 is
    # entry 0. That assumption is the one dispcp.open_named exists to end.
    "FS_SEL": ("kernel/files.inc", 0),
    "FS_SCRL": ("kernel/files.inc", 2),
    # ...and WHICH VOLUME, AT WHICH FOLDER, which is what makes "open drive B"
    # confirmable. FS_CWD == 0 is a ROOT (files.inc says so at its only clear
    # site), so the pair IS the post-condition of desk_click_x's double-click:
    # "it fronts a window already showing that drive's root, OR opens one, OR
    # at the cap moves the front one" - three outcomes, one statement.
    "FS_CWD": ("kernel/files.inc", 8),
    "FS_DRV": ("kernel/files.inc", 10),
    # ...and WHETHER IT HAS LISTED, which is the half a first version left
    # out. FS_DRV and FS_CWD are recorded by dsk_chdir before the listing
    # exists, so a wait on those two alone returns with an EMPTY window and
    # the next line says "'MEDIA' is not in this folder. It holds []" about a
    # folder that has one. FS_MOK is files.inc's own "that listing came from
    # a good mount", and it is what an EMPTY VOLUME would still set - which
    # FS_N would not.
    "FS_MOK": ("kernel/files.inc", 11),
    "FS_N": ("kernel/files.inc", 6),
    "FS_VIEW": ("kernel/files.inc", 12),
    "FS_VSEG": ("kernel/files.inc", 16),
    # ...and the pair that locates the ICON REFERENCE INDEX inside that view
    # cache, which is how a host script asks "does this entry name a row in
    # the store, or the 0xFF blank?" without judging pixels. Two rows read it
    # - tests/icoshed.py and tests/rdicon.py - which is the second copy
    # t_mirror exists to catch. The offset is
    # `(FS_IOFH << FV_IOSH) + FV_ICOIX + entry` - FV_IOSH below.
    "FS_IOFH": ("kernel/files.inc", 15),
    "FV_ICOIX": ("kernel/files.inc", 0),
    # ...and where ENTRY 0 is in that cache (SPEC.md 22.6.4): past the
    # multi-selection's bitmap, which kern_big keeps at the head of the claim.
    # kern_small has no bitmap and its entries start at 0.
    "FV_DOFF": ("kernel/files.inc", {"big": 128}),
    # ...and the index's base is FS_IOFH << FV_IOSH: 128-byte units on
    # kern_big (22.6.4), 256 on kern_small (22.6.1), where it is 8
    "FV_IOSH": ("kernel/files.inc", {"big": 7}),
    # kernel/kernel.asm - the chrome
    "MBAR_H": ("kernel/kernel.asm", 20),
    "TITLE_H": ("kernel/kernel.asm", 18),
    "MENU_ITEM_H": ("kernel/menu.inc", 16),
    # ...and the bar cell's STRIDE, which four harness scripts wrote down by
    # hand and which moved 14 -> 12 the day MB_TX was dropped (SPEC.md 12.2).
    # Two of the four are registered rows and two are not, so without this the
    # unregistered pair would have gone on reading cell 2 as cell 1's tail.
    "MB_ENTSZ": ("kernel/menu.inc", 12),
    # ...and the cell's FIELDS, so a menu can be picked BY NAME. Reading them
    # is what lets tools/os88ui.py aim at the title the bar is actually
    # showing - menu_layout rebuilds this table on every raise, so a menu
    # picked by remembered coordinate lands on the PREVIOUS window's bar, and
    # nothing about the picture afterwards says the wrong command ran.
    "MB_TITLE": ("kernel/menu.inc", 0),
    "MB_ITEMS": ("kernel/menu.inc", 2),
    "MB_NITEM": ("kernel/menu.inc", 4),
    "MB_XL": ("kernel/menu.inc", 6),
    "MB_XR": ("kernel/menu.inc", 8),
    "MB_SEG": ("kernel/menu.inc", 10),
    "MENU_DIS": ("kernel/menu.inc", 1),
    # kernel/loader.inc - the staged directory entry (SPEC.md 19.1)
    # The TYPE word is the only thing a consumer branches on: 1 = loadable
    # package, 2 = subdirectory, 3 = the synthesized parent link, 0 = inert.
    # A harness that does not read it waits out its whole budget on a type-0
    # entry, which does nothing at all when double-clicked.
    "LD_DE_TYPE": ("kernel/loader.inc", 16),
    # kernel/mouse.inc - the pointer's CELL and the worst hot spot in it
    # (SPEC.md 7.1/7.2.2). A shape's cell starts at (pointer - hot), so a
    # harness masking the arrow's 8x12 at the published position misses the
    # part of a hot-spotted shape that sits ABOVE and LEFT of it.
    "CUR_GW": ("kernel/mouse.inc", 8),
    "CUR_GH": ("kernel/mouse.inc", 12),
    "CUR_XHX": ("kernel/mouse.inc", 3),
    "CUR_XHY": ("kernel/mouse.inc", 5),
    # kernel/files.inc - the Standard File chooser's button column (SPEC.md
    # 38.3): the chooser is a Disk window whose content is FM_CHCOLW narrower,
    # its three buttons FM_BTN_W x FM_BTN_H at fm_rgt+5, 20px apart.
    # tools/os88ui.py's chooser verbs aim at them.
    "FM_CHCOLW": ("kernel/files.inc", 72),
    "FM_BTN_W": ("kernel/files.inc", 63),
    "FM_BTN_H": ("kernel/files.inc", 14),
    # kernel/kernel.asm, beside TOASTSTR - the strip's message (SPEC.md 59.10)
    # TOAST_MAX is the TIGHT one by its own comment, so a local copy that is
    # one short truncates exactly the message it was added to read.
    "TOAST_MAX": ("kernel/kernel.asm", 24),
    "KERNEL_SEG": ("kernel/kernel.asm", 0x0060),
    # kernel/memory.inc - the claim table (SPEC.md 50)
    # PER ARM (docs/plans/retired/KERN-SMALL-CUT-PLAN.md D1/D7): kern_small holds TWENTY claim records. The SDK
    # keeps the LARGER value, so a package over-allocates rather than
    # the kernel overflowing what it was handed (SPEC.md 51.0.0).
    "MEM_MAX": ("kernel/memory.inc", {"big": 32, "small": 16}),
    "MC_SEG": ("kernel/memory.inc", 0),
    "MC_PARA": ("kernel/memory.inc", 2),
    "MC_OWN": ("kernel/memory.inc", 4),
    "MC_DMA": ("kernel/memory.inc", 6),
    "MC_RLOC": ("kernel/memory.inc", 8),
    # MC_HI was a byte of its own and is now MC_DMA's top bit: both halves of
    # the word say WHERE a claim may land, and the head is capped at 0x1000 by
    # mem_claim_1, so the bit is free by a check and not by hope.
    "MC_DMA_HI": ("kernel/memory.inc", 0x8000),
    "MC_DMA_HEAD": ("kernel/memory.inc", 0x3FFF),
    "MC_DISK": ("kernel/memory.inc", 0x4000),
    # ...and the heap's GRANULE, in paragraphs (SPEC.md 50.2.1): every claim's
    # size is a multiple of it. MEMGRAN=16 is a knob build, not an arm
    "MEM_GRAN": ("kernel/memory.inc", 32),
    "MC_SIZE": ("kernel/memory.inc", 10),
    # ...and the one OWNER WORD a host script has to spell, because it is the
    # only tag that is not a segment: a loaded driver's IMAGE. Its own claims
    # carry the driver's segment instead (mem_own's `mov bx, es`), so a walk
    # that wants everything one driver holds needs this and that base.
    "MEM_K_DRV": ("kernel/memory.inc", 0xFF03),
    # kernel/vidsel.inc - the PER-DISPLAY CONTEXT record (SPEC.md 39.14)
    #
    # Nine harness scripts each wrote `VID_CTX_SZ = 42` down by hand, and the
    # record has now grown TWICE under them: SPEC.md 39.18's adapter kind, and
    # then 6.1.10's `vid_tseg`, which took VID_CTX_W from 18 to 19 and the
    # stride from 42 to 44. Every copy that did not follow went on reading
    # display 1's record TWO BYTES EARLY and returning numbers - a secondary
    # "32858 px wide", an origin at x=340 - and dispsave, dispnp and dockmark
    # all failed as though the WINDOW SYSTEM were broken. That is this
    # module's own founding story happening a second time, so the record joins
    # it rather than being fixed nine times.
    #
    # It has since SHRUNK, 19 -> 16, which is the same hazard the other way
    # up: [vid_strm1], [vid_rpara] and [vid_rend] were written every
    # vid_apply and read by nothing, so they left the run and took six bytes
    # of every record with them. VID_CTX_VX/VY/KIND/SZ are derived from this
    # number below, so the thirty scripts that import them followed with no
    # edit at all - which is what this module is for.
    #
    # ...and the whole record is KERN_BIG's: the extended desktop (SPEC.md
    # 39.12) is gated out of kern_small, so there is no vid_ctx there and no
    # `equ` to check against. A dict with one arm in it says so, and reading
    # one of these on the other arm RAISES - a script that wants a display
    # record on kern_small is asking about a thing that does not exist, and
    # answering it with 16 is how the three incidents above stayed hidden.
    "VID_CTX_W": ("kernel/vidsel.inc", {"big": 16}),
    "VID_CTX_CW": ("kernel/vidsel.inc", {"big": 14}),
    "VID_CTX_CH": ("kernel/vidsel.inc", {"big": 16}),
    "VID_NDISP_MAX": ("kernel/vidsel.inc", {"big": 2}),
    # kernel/viddet.inc - the packed display's kind (SPEC.md 120), kern_big
    # only: VESA.DRV's renderer is assembled out of kern_small, so the enum
    # stops at EGA there. The three VESA rows (tests/vesa.py, vesa8.py,
    # vesacp.py) wait on [vid_kind] reaching it
    "VID_VESA": ("kernel/viddet.inc", {"big": 4}),

    # --- found by the unmirrored() audit, not by anyone noticing -------------
    #
    # This record only ever held what somebody THOUGHT to add to it, and
    # `scan` only guards a name once it is here - so a constant with seven
    # local copies and no entry was invisible to both. These seven were
    # exactly that: 23 copies across 15 scripts, all agreeing, none guarded.
    #
    # `CP_RX` is the one that says why they are here now. Seven copies is the
    # shape of the VID_CTX_SZ incident above, which was nine - and that record
    # did not drift until the kernel grew a field, which is not a thing a
    # reviewer of the kernel change would think to look for.
    #
    # `APP_MAX_SIZE` is the one with teeth. It lives in `tools/os88pkg.py`,
    # which is one of the five host tools that WRITE SHIPPED BYTES, so a drift
    # there does not fail a test - it stamps a package against the wrong
    # ceiling.
    "APP_MAX_SIZE": ("kernel/kernel.asm", 65024),
    "WCR_SZ": ("kernel/kernel.asm", 8),
    "CP_RX": ("kernel/ctrl.inc", 96),
    "CP_IDRV": ("kernel/ctrl.inc", {"big": 2}),   # no Drivers page on small
    # ...and CP_ITHM is BIG-ONLY, one level further out than it looks: the
    # Theme (SPEC.md 76) is `%ifdef OS88_THEME`, which kernel.asm defines
    # under KERN_BIG - so the row does not exist on kern_small at all, and
    # ctrl.inc's `equ 4` in the no-drivers arm is the value it WOULD take.
    "CP_ITHM": ("kernel/ctrl.inc", {"big": 5}),
    "CP_ITIME": ("kernel/ctrl.inc", 1),
    "DSK_DE_SIZE": ("kernel/dskwin.inc", 32),
    # ...and the STAGED LISTING's stride, which is a different constant with a
    # different value (SPEC.md 19.1). A harness that walks `disk_dir` or a
    # window's view cache wants THIS one; DSK_DE_SIZE is the on-disk FAT
    # stride and the width of the record a DRVC_FILE driver hands over. Two
    # scripts were reading the listing at 32 and would have decoded garbage
    # from entry 1 onward the moment they diverged.
    "DSK_DE_STRIDE": ("kernel/dskwin.inc", 24),
    # kernel/disk.inc - the two REFERENCE BYTES that are not rows (SPEC.md
    # 25.9). `dsk_icoix` holds one byte per listing entry: a row index, or one
    # of these. Any harness that reads that array has to know them to tell a
    # folder and the generic icon apart from body 254 and body 255 - which
    # ICO_NROW makes unreachable today and which is exactly the kind of thing
    # that stops being true quietly. Two scripts had their own copies, which
    # is the threshold this table exists for.
    "ICO_R_FOLDER": ("kernel/disk.inc", 0xFE),
    "ICO_R_NONE": ("kernel/disk.inc", 0xFF),
    # kernel/sched.inc - the scheduler's slot count (SPEC.md 8). It went 8 ->
    # 14 with docs/plans/completed/STACK-SLOTS-PLAN.md and tests/saverate.py's copy did not,
    # so sch_cycles was read six slots short; the test reads os88sym now and
    # this entry is what makes the next copy a t_mirror failure.
    # PER ARM (docs/plans/retired/KERN-SMALL-CUT-PLAN.md D1/D7): kern_small has SIX worker slices and the UI task. The SDK
    # keeps the LARGER value, so a package over-allocates rather than
    # the kernel overflowing what it was handed (SPEC.md 51.0.0).
    "MAX_TASKS": ("kernel/sched.inc", {"big": 14, "small": 5}),
    # kernel/ui.inc - the Restart request's "do not go near a disk" value,
    # which a gate writes to [ui_rebootq] to reach the last instruction before
    # int 19h (tests/fddpark.py, tests/usbmouse.py's detach leg)
    "UI_RBQ_NOFLUSH": ("kernel/ui.inc", 2),
    # kernel/kernel.asm - where a DRIVER's offsets start when it runs from the
    # HMA (SPEC.md 2.10.8): a drv_tab row naming a segment at or above
    # DRV_HMA_SEG has its header at SEG:DRV_HMA_ORG, never SEG:0. A harness
    # that reads a driver's variables wants drv_base() below, not seg << 4
    "DRV_HMA_ORG": ("kernel/kernel.asm", 0xC000),
    "DRV_HMA_SEG": ("kernel/kernel.asm", 0xF000),
}


def drv_base(seg):
    """The linear address a driver's org-0 offsets are relative to, for the
    segment its drv_tab row names: SEG:0 in the heap, SEG:DRV_HMA_ORG in the
    HMA (SPEC.md 2.10.8). Add a symbol's offset from the driver's map."""
    return (seg << 4) + (DRV_HMA_ORG if seg >= DRV_HMA_SEG else 0)

def _armval(name):
    """This arm's value for a mirrored constant, or None if it has none."""
    v = _MIRROR[name][1]
    return v.get(ARM) if isinstance(v, dict) else v


# Only the names this arm HAS. The rest are left undefined on purpose, so that
# `__getattr__` below can refuse them by name instead of handing back the other
# kernel's number.
globals().update({k: v for k in _MIRROR for v in (_armval(k),)
                  if v is not None})


def __getattr__(name):
    """A constant the OTHER arm has is a refusal, not an answer (PEP 562)."""
    if name in _MIRROR or name in _BIGONLY_DERIVED:
        raise GeomError(
            "os88geom: %s is not a constant of kern_%s - it is defined only "
            "under %s. This module is mirroring kern_%s because $OS88_DEFINES "
            "is %r; if that is wrong, set it (os88sym.py's knob). If it is "
            "right, the script asking for %s wants a kernel feature this one "
            "does not have."
            % (name, ARM,
               " and ".join("KERN_" + a.upper()
                            for a in sorted(_MIRROR.get(name, (None, {}))[1]))
               if name in _MIRROR else "KERN_BIG",
               ARM, ",".join(_DEFINES), name))
    raise AttributeError(name)

# Derived, and not mirrored: W_FLAGS bits 0 and 1 have no names in wm.inc.
WF_USED, WF_VIS = 1, 2
# WF_STALE|WF_NOANIM|WF_1BPP|WF_USRSZ|WF_DESK|WF_HOVER: the kernel's bits in
# the shape byte (SPEC.md 11.96.17, 11.103), and `WF_HIBITS equ (...) >> 8` in
# wm.inc is an EXPRESSION, which _equs deliberately refuses to evaluate. So it
# is derived here from three values that ARE checked, rather than written down
# as a literal - which is what it was, with only WF_1BPP of the three mirrored,
# so two of its three inputs could move without a word from the guard. That is
# VID_CTX_SZ's failure exactly: watching some of the inputs and none of the
# answer. Getting this wrong reads a kernel bit as a cursor shape, which is the
# defect WF_STALE's own banner records having shipped once.
WF_HIBITS = (WF_STALE | WF_NOANIM | WF_1BPP | WF_USRSZ | WF_DESK | WF_HOVER) >> 8

# ...and the FOUR the kernel derives from VID_CTX_W the same way. They are
# EXPRESSIONS in vidsel.inc (`VID_CTX_W*2`, `VID_CTX_W*2+5`), which _equs
# deliberately refuses to evaluate - so they are computed here from the word
# count above, which IS checked. A change to the record moves all four on the
# next run of any script, which is the whole point.
# They follow VID_CTX_W onto kern_big alone, for its reason - there is no
# vid_ctx on kern_small to have a stride.
if ARM == "big":
    VID_CTX_VX = VID_CTX_W * 2      # the display's origin in the virtual desktop
    VID_CTX_VY = VID_CTX_W * 2 + 2
    VID_CTX_KIND = VID_CTX_W * 2 + 4  # ...WHICH ADAPTER, and not a segment
    VID_CTX_SZ = VID_CTX_W * 2 + 5  # ...the run, both origin words, and the kind
                                    # byte, which is the record's true END: the
                                    # +6 form left byte W*2+5 unused in every
                                    # row, and nothing indexes past the kind

# VID_CTX_KIND WAS THE ONE LEFT OUT, and leaving it out is what let the record
# go stale a THIRD time. `scan` compares a local copy against `_KNOWN`, so a
# name absent from `_KNOWN` is a copy the scanner walks straight past:
# tests/dispthm.py:42 said `VID_CTX_KIND = 40` in as many words, against a
# kernel that has said 42 since 6.1.10, and every run of the guard reported
# "0 stale" while looking directly at it. The kind byte is the worst field to
# read two bytes early, too, because what sits there is `vid_tseg` - so the
# reader gets 0xB000 or 0xB800, a FRAMEBUFFER SEGMENT, which is a plausible
# number rather than an obvious one and printed as an adapter kind or an
# x-coordinate for a cycle (tests/dispmode.py's "put display 1 at (45056,640)").

# Everything `scan` compares a local copy against: the mirrored constants AND
# the derived ones. It used to be _MIRROR alone, and that is exactly how nine
# copies of `VID_CTX_SZ = 42` went stale unseen - the constant that MOVED was
# the derived one, and the scanner was not looking at it.

# The purgeable ranks (SPEC.md 50.6.4), by the high byte of the owner word.
RANK = {0xFB: "trivial", 0xFC: "low", 0xFD: "medium", 0xFE: "high"}


_BIGONLY_DERIVED = ("VID_CTX_VX", "VID_CTX_VY", "VID_CTX_KIND", "VID_CTX_SZ")

_KNOWN = dict({k: v for k in _MIRROR for v in (_armval(k),) if v is not None},
              WF_USED=WF_USED, WF_VIS=WF_VIS, WF_HIBITS=WF_HIBITS)
if ARM == "big":
    _KNOWN.update(VID_CTX_VX=VID_CTX_VX, VID_CTX_VY=VID_CTX_VY,
                  VID_CTX_KIND=VID_CTX_KIND, VID_CTX_SZ=VID_CTX_SZ)


# --- the guard --------------------------------------------------------------

_EQU = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s+equ\s+"
                  r"(0[xX][0-9a-fA-F]+|[0-9]+)\s*(?:;.*)?$")


_COND = re.compile(r"^\s*%(\w+)\s*(\S*)")


def _karm(root=None):
    """{symbol: arm} for every conditional this parser can resolve.

    The two kernels are chosen by `KERN_BIG` / `KERN_SMALL`, but no kernel
    source tests those directly for a FEATURE - kernel.asm turns each one into
    a named symbol first (`OS88_DRIVERS`, `OS88_ASSOC`, `FCP_MOD`, ...) so that
    a call site cannot disagree with the body it guards. A constant gated on
    one of those names is per-arm just as surely as one gated on the arm
    itself, and `DVOL_MAX` is the first: it is 4 under `KERN_SMALL` and 8
    otherwise, and mirroring the wrong one puts a harness back to reading a
    table at the wrong stride.

    So the map is READ OUT OF kernel.asm rather than written down - every
    `%define NAME` that sits inside a bare `%ifdef KERN_BIG` or
    `%ifdef KERN_SMALL`. A feature symbol added tomorrow is covered on the
    next run of any script, which is the property this whole module exists
    to have.
    """
    out = {"KERN_BIG": "big", "KERN_SMALL": "small"}
    path = os.path.join(root or ROOT, "kernel", "kernel.asm")
    if not os.path.exists(path):
        return out
    arm, depth = None, 0
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            mo = _COND.match(line)
            if mo:
                d, a = mo.group(1).lower(), mo.group(2)
                if d == "ifdef" and a in ("KERN_BIG", "KERN_SMALL") and not depth:
                    arm, depth = out[a], 1
                elif d.startswith("if"):
                    depth += 1 if depth else 0
                elif d == "endif" and depth:
                    depth -= 1
                    if not depth:
                        arm = None
                elif d in ("else", "elif") and depth == 1:
                    arm = None      # the other side of an arm test: unresolved
                elif d == "define" and arm and depth == 1 and a:
                    # HERE and not below: `%define` matches _COND too (it is a
                    # directive), so a second pass over the same line never ran
                    # and this map came back with only the two arms in it.
                    out[a] = arm
                continue
    return out


_KARM = _karm()


def _equs(path, arm=None):
    """{NAME: int} for every `NAME equ <plain integer>` in a kernel source.

    Deliberately only PLAIN integers: several constants here are expressions
    over others (desk_zh1 is 32 + DESK_ZGAP + DESK_LBLH - 1), and a half
    evaluator that silently got one wrong would be worse than not checking it
    - so an expression is reported as unverifiable rather than guessed at.

    And deliberately only TWO conditionals: `%ifdef KERN_BIG` and
    `%ifdef KERN_SMALL`, whose inactive arm is folded out when `arm` is given.
    Every other `%if` is OPAQUE and both of its arms are scanned, which is
    what this did to all of them - so a knob is still first-wins and only the
    kernel this module claims to describe is resolved. Half an evaluator is
    exactly what the docstring above refuses; this is not one, because it
    evaluates only the two symbols it is told the answer to.
    """
    out = {}
    stack = []                  # one [kind, live] per open %if, kind 'k'|'?'
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            mo = _COND.match(line)
            if mo:
                d, arg = mo.group(1).lower(), mo.group(2)
                if d in ("ifdef", "ifndef") and arm and arg in _KARM:
                    live = (_KARM[arg] == arm) == (d == "ifdef")
                    stack.append(["k", live])
                elif d.startswith("if"):
                    stack.append(["?", True])
                elif d.startswith("eli") and stack:
                    stack[-1] = ["?", True]     # not understood -> scan it
                elif d == "else" and stack:
                    if stack[-1][0] == "k":
                        stack[-1][1] = not stack[-1][1]
                elif d == "endif" and stack:
                    stack.pop()
                continue
            if not all(e[1] for e in stack):
                continue
            mo = _EQU.match(line)
            if mo:
                out.setdefault(mo.group(1), int(mo.group(2), 0))
    return out


def verify(root=None):
    """Every mirrored constant against the kernel. Returns a list of strings,
    empty when they all still agree."""
    root = root or ROOT
    problems, cache = [], {}
    for name, (rel, _) in sorted(_MIRROR.items()):
        mine = _armval(name)
        if mine is None:
            continue            # the other arm's constant - nothing to check
        path = os.path.join(root, rel)
        if rel not in cache:
            if not os.path.exists(path):
                problems.append("%s: %s is missing" % (name, rel))
                cache[rel] = {}
                continue
            cache[rel] = _equs(path, ARM)
        theirs = cache[rel].get(name)
        if theirs is None:
            problems.append(
                "%s: no plain `%s equ <int>` in %s under kern_%s - it was "
                "renamed, removed, turned into an expression, or gated onto "
                "the other kernel. Check it by hand and update "
                "tools/os88geom.py." % (name, name, rel, ARM))
        elif theirs != mine:
            problems.append(
                "%s: this module says %d for kern_%s and %s says %d - the "
                "kernel moved. Fix the value here; every script reads it from "
                "this one place." % (name, mine, ARM, rel, theirs))
    return problems


def _check_at_import():
    # A source tree is not always there (a wheel, a copied script), and a
    # missing kernel is not a mismatch - only an ANSWERED disagreement is.
    if not os.path.isdir(os.path.join(ROOT, "kernel")):
        return
    problems = verify()
    if problems:
        raise GeomError(
            "tools/os88geom.py has gone stale against kern_%s:\n  " % ARM
            + "\n  ".join(problems)
            + "\n\nEvery scripted coordinate in the harness comes from here, "
              "so this is stopping now rather than aiming clicks at the wrong "
              "pixels and reporting the feature under test as broken.")


_check_at_import()


# --- reading the guest ------------------------------------------------------
#
# `sym` is the symbol resolver. It defaults to the Marty's own `m.sym`; the
# display tests pass their cached `S` because they resolve against a kernel
# built with -D knobs (os88sym.py --define).

def _sym(m, sym):
    return sym if sym is not None else m.sym


def word(m, name, sym=None):
    """One live kernel word, by symbol."""
    b = m.read(_sym(m, sym)(name), 2)
    return b[0] | (b[1] << 8)


class Win(object):
    """One window record, decoded at the CURRENT stride."""

    def __init__(self, m, i, raw, sym=None):
        b = i * WIN_SIZE
        self.i = i
        self.title_h = struct.unpack_from("<H", raw, b + WIN_SIZE - 2)[0]
        self._m, self._sym = m, sym
        self._pkind = raw[b + WIN_SIZE - 3] if ARM == "big" else None
        self.flags = struct.unpack_from("<H", raw, b + W_FLAGS)[0]
        self.x, self.y, self.w, self.h = struct.unpack_from("<HHHH", raw,
                                                            b + W_X)
        tp = struct.unpack_from("<H", raw, b + W_TITLE)[0]
        seg = struct.unpack_from("<H", raw, b + W_SEG)[0]
        self.title = bytes(m.readseg(seg or KERNEL_SEG, tp, 24)) \
            .split(b"\0")[0].decode("latin-1")

    @property
    def list_pitch(self):
        """The list pitch for this frame, including the standard chooser."""
        if winoff(self._m, self, self._sym) == word(self._m, "fdlg_win", self._sym):
            return FM_ROW_H
        kind = self._pkind
        if kind is None:
            kind = self._m.read(_sym(self._m, self._sym)("vid_kind"), 1)[0]
        return FM_CGA_ROW_H if kind == VID_CGA else FM_ROW_H

    @property
    def used(self):
        return bool(self.flags & WF_USED)

    @property
    def visible(self):
        return bool(self.flags & WF_VIS)

    @property
    def promises(self):
        return bool(self.flags & WF_SAVEU)

    @property
    def mono(self):
        """SPEC.md 11.96.17: it claims its content is colour 0 or 15 only."""
        return bool(self.flags & WF_1BPP)

    @property
    def shape(self):
        """SPEC.md 7.2.1's cursor shape - the high byte MINUS the kernel's.

        Three flags share that byte and the mask is WF_HIBITS in the kernel;
        getting it wrong here reads a kernel bit as a shape, which is the
        exact defect WF_STALE's banner records having shipped once.
        """
        return (self.flags >> 8) & ~(WF_HIBITS) & 0xFF

    @property
    def content(self):
        """The content rect - what wm_su_rect answers and the cache holds."""
        return (self.x + 1, self.y + self.title_h,
                self.x + self.w - 2, self.y + self.h - 2)

    def covers(self, x, y):
        return (self.x <= x < self.x + self.w
                and self.y <= y < self.y + self.h)

    def __repr__(self):
        return "%s@%d(%d,%d,%d,%d)%s%s" % (
            self.title, self.i, self.x, self.y, self.w, self.h,
            "" if self.visible else " HIDDEN",
            "+saveu" if self.promises else "")


def snapw(w, flush=False, x=None, screen=None):
    """A template frame width as SPEC.md 11.94.5's size snap leaves it.

    wm_snap_w rounds a frame so its CONTENT is a whole number of framebuffer
    bytes - W_W - 2 with a left border, W_W - 1 without one - so a window does
    not come up the width its template asked for. Mirrored here rather than
    retyped at each call site because three tests identify a window BY its
    size, and a literal is what turned all three into failures the day the
    snap landed: dispcorner's hl_tpl 240 is 242, dispclose's os88ui_ask 288 is
    290, fdlggrey's dialog 300 is 306.

    UP WHERE IT FITS, DOWN WHERE IT DOES NOT, and this function had it
    unconditionally down for a cycle because the kernel did (SPEC.md
    11.94.5.1): rounding down hands a package less content than its template
    asked for, and a layout drawn from `template_w - 2` then runs over the
    window's own right border.

    `x` and `screen` are what decides the direction, and they are optional
    because every caller here is a window narrow enough that UP fits. Pass
    them for a window near the right edge - TeXPad at x = 7 on a 640 screen
    is the one in the tree that takes the DOWN branch.

    It does NOT model the other two refusals - a frame spanning the screen,
    and a DOWN result under the window's declared minimum - because no test
    subject is either. Read the record rather than this function if that
    changes.
    """
    c = 1 if flush else 2
    up = ((w - c + 7) & ~7) + c
    if x is None or screen is None or x + up <= screen:
        return up
    down = ((w - c) & ~7) + c
    return down if down > c else w


def snapx(x, nosnap=False, span=False, vx1=None):
    """Where a frame asked to sit at `x` ACTUALLY lands (SPEC.md 11.94).

    `span` IS THE CASE snapw's docstring said no test subject was. SPEC.md
    96.32's DOS window is one now: 80 columns is 640 pixels of content and VGA
    and CGA are 640 wide, so its frame spans the screen and 11.95.2 gives it no
    left border - which makes its CONTENT origin W_X itself rather than W_X+1,
    so the snap is `x & ~7` and an x of 0 is already where it belongs. Model it
    with the +7 form and a drag to 0 is predicted to land at 7, the window
    correctly lands at 0, and the harness calls the window manager wrong.

    `wm_snap_win` rounds a window's CONTENT origin down to a multiple of 8 -
    content left is W_X + 1, so the frame x it hands back is
    `((x + 1) & ~7) - 1`, and an x of 0..6 goes UP to 7 because the round-down
    would be negative.

    A HARNESS THAT DOES NOT MODEL THIS READS ITS OWN DRAG AS A FAILURE. Ask
    for 195 and the window sits at 191, every time, deterministically - so a
    check written as `rect == (195, 50)` fails on a window manager doing
    exactly what SPEC.md says. Measured: Calculator dragged +20 moved +16.

    It is the ORIGIN's half of the pair `snapw` above models for the width,
    and it does NOT model the refusal: `wm_snap_ax` leaves x alone when the
    snapped rect would run past `wm_zoom_xmax` on the window's own display, so
    a window near the right edge can keep an unaligned x. That case is rare
    enough that no caller here has met it and modelling it would need the
    display table; a caller that lands somewhere else should read the record
    rather than trust this.

    `nosnap` is W_FLAGS bit 4 (WF_NOSNAP), whose sense is inverted - a window
    that OPTS OUT is not snapped at all.

    `vx1` is display 1's VX on an EXTENDED desktop (None otherwise). Its left
    edge is the x = 0 case again (SPEC.md 11.94): a round-down to VX - 1 goes
    RIGHT to VX + 7 instead, as the 0..6 arm does - the refusal caveat above
    applying to it the same way.
    """
    if nosnap:
        return x
    if span:
        return x & 0xFFF8           # no left border: the content origin IS
                                    # the frame's, so 0 stays 0
    c = ((x + 1) & 0xFFF8) - 1
    if vx1 is not None and c + 1 == vx1:
        c += 8
    return c if c >= 0 else c + 8


def win95(m, sym=None):
    """Is the WINDOWS theme live (SPEC.md 76.14)? Its buttons are on the
    RIGHT, so every helper that aims at one has to ask - the Mac close box's
    position is a TITLE DRAG there, which closes nothing."""
    return m.read(_sym(m, sym)("thm_kind"), 1)[0] == THM_WIN


def button_xy(wx, wy, ww, which):
    """The centre of a Windows-theme caption button (SPEC.md 76.14.3):
    `which` is "close", "max" or "min"."""
    off = {"close": WN_CLOSE, "max": WN_MAX, "min": WN_MIN}[which]
    return (wx + ww - off + 8, wy + WN_BTY + WN_BTH // 2)


def close_xy(wx, wy, ww=None, m=None, sym=None):
    """The close box's centre for a window whose frame starts at (wx, wy).

    Pass the window's width and the Marty (`ww=`, `m=`) and the answer follows
    the THEME: under Windows (SPEC.md 76.14) the close button is at the right
    and this is its centre instead. Without them it is the Mac box, which is
    every caller written before the theme existed.

    wm_hit accepts columns W_X+WM_BOX_X0 .. +WM_BOX_X0+WM_BOX_W and rows
    W_Y+WM_BOX_Y0 .. +WM_BOX_Y1, so the centre is the safe aim - a click one
    column past the box is a click on the TITLE BAR, which starts a drag and
    closes nothing. The minimize box is the same span mirrored at
    W_X+W_W-1-WM_BOX_X0, and is not written out here because nothing asks for
    it yet; the four constants above are what an asker would need.
    """
    if ww is not None and m is not None and win95(m, sym):
        return button_xy(wx, wy, ww, "close")
    return (wx + WM_BOX_X0 + WM_BOX_W // 2,
            wy + (WM_BOX_Y0 + WM_BOX_Y1) // 2)


def _segs(raw):
    return [struct.unpack_from("<H", raw, i * WIN_SIZE + W_SEG)[0]
            for i in range(MAX_WIN)]


def windows(m, sym=None):
    """Every USED window record.

    A PACKAGE window's title lives in the package's own segment, which the
    compactor moves (SPEC.md 66) - bytes first, W_SEG after - so a title read
    through W_SEG as a second round trip can be the old base's shifted bytes.
    The table is checked again afterwards with [mem_cp_busy]: unchanged and
    idle is a consistent read (os88marty.seg_snap's argument, one table at a
    time), and otherwise it is taken again off a paused guest. One extra
    round trip, and only when some window has a package segment.
    """
    at, n = _sym(m, sym)("wm_wins"), MAX_WIN * WIN_SIZE

    def take(mm, raw):
        return [Win(mm, i, raw, sym) for i in range(MAX_WIN)
                if struct.unpack_from("<H", raw, i * WIN_SIZE)[0] & WF_USED]
    raw = m.read(at, n)
    if not any(_segs(raw)):             # kernel windows only: nothing moves
        return take(m, raw)
    import os88marty
    return os88marty.table_snap(m, at, n, take, _segs,
                                "the window table's titles", first=raw,
                                sym=sym, step=False)


def winptr(m, win, sym=None):
    """The LINEAR address of a window record, to READ it by - what top()
    answers with. NOT what the kernel holds: hand the guest kptr()/winoff()."""
    i = win.i if hasattr(win, "i") else win
    return _sym(m, sym)("wm_wins") + i * WIN_SIZE


def kptr(lin):
    """A linear address in KERNEL_SEG as the kernel holds it: the DS offset."""
    return (lin - KERNEL_SEG * 16) & 0xFFFF


def winoff(m, win, sym=None):
    """The window pointer AS THE KERNEL HOLDS IT (SI/BX in wm_*, [mem_cpq])."""
    return kptr(winptr(m, win, sym))


def post_compact(m, win, lvl=0xFC, sym=None, poke=None):
    """Post OSAPI_MEM_COMPACT's request from outside (SPEC.md 66.4.3): the
    rank into [mem_cpq_lvl], then the window to WAKE into [mem_cpq] - its
    OFFSET. wm_wake_disp takes that word as SI, and the linear winptr() woke
    a 'window' 0x600 past the record: a .bss word that was no window until a
    one-byte .bss shift made it one, and the UI task far-called 2020:2020
    (rdgmove, 1a42e398). Fifteen rows posted it that way. `poke(addr, data)`
    for a machine that is not a Marty (QEMU's HMP); `win` is a slot or a Win.
    """
    S = _sym(m, sym)
    w = poke or m.write
    p = winoff(m, win, sym)
    w(S("mem_cpq_lvl"), bytes([lvl]))
    w(S("mem_cpq"), bytes([p & 0xFF, p >> 8]))


def win_rect(m, slot, sym=None):
    """(x, y, w, h) of one window slot, by index."""
    r = m.read(_sym(m, sym)("wm_wins") + slot * WIN_SIZE, WIN_SIZE)
    return struct.unpack_from("<HHHH", r, W_X)


def win_list(m, sym=None, check=True):
    """The slots that are used - and visible too, unless check is False."""
    want = (WF_USED | WF_VIS) if check else WF_USED
    raw = m.read(_sym(m, sym)("wm_wins"), MAX_WIN * WIN_SIZE)
    return [i for i in range(MAX_WIN)
            if struct.unpack_from("<H", raw, i * WIN_SIZE)[0] & want == want]


def zorder(m, sym=None):
    """The z-order, BOTTOM first - slot indices, as wm_zord holds them.

    `top` answers only the frontmost. This is what a caller needs to ask
    WHAT IS COVERING a window, which is the question behind every title-bar
    click that lands on the wrong window: the record says where the bar is
    and says nothing about whether that point is on the glass.
    """
    S = _sym(m, sym)
    n = m.read(S("wm_zn"), 1)[0]
    if not n:
        return []
    return list(m.read(S("wm_zord"), n))


def top(m, sym=None):
    """wm_top's answer - the address of the frontmost VISIBLE window, or 0.

    Taken the way wm_top takes it, off the back of wm_zord, so a z-order bug
    cannot hide behind a re-derivation from the window table.
    """
    S = _sym(m, sym)
    n = m.read(S("wm_zn"), 1)[0]
    if not n:
        return 0
    zord = m.read(S("wm_zord"), n)
    raw = m.read(S("wm_wins"), MAX_WIN * WIN_SIZE)
    for k in range(n - 1, -1, -1):
        i = zord[k]
        f = struct.unpack_from("<H", raw, i * WIN_SIZE)[0]
        if f & (WF_VIS | WF_DESK) == WF_VIS:    # SPEC.md 11.103.2: a desk
            return S("wm_wins") + i * WIN_SIZE  # window is never wm_top's
    return 0


def instances(m, sym=None):
    """{slot: {state, flags, win, minimized}} for every LIVE instance."""
    raw = m.read(_sym(m, sym)("inst_tab"), INST_MAX * I_RECSZ)
    out = {}
    for i in range(INST_MAX):
        b = i * I_RECSZ
        if raw[b + I_STATE] != 1:
            continue
        out[i] = {"state": raw[b + I_STATE], "flags": raw[b + I_FLAGS],
                  "win": struct.unpack_from("<H", raw, b + I_WIN)[0],
                  "minimized": bool(raw[b + I_FLAGS] & 1)}
    return out


def tile_xy(m, win, sym=None):
    """The centre of the dock tile of the instance owning a window.

    Through wm_owner (window slot -> instance slot) rather than counted off by
    eye: tile position i belongs to instance-table record i, holes included,
    so the Nth tile on screen is not the Nth instance (SPEC.md 30).
    """
    S = _sym(m, sym)
    i = win.i if hasattr(win, "i") else win
    inst = m.read(S("wm_owner"), MAX_WIN)[i]
    if inst == 0xFF:
        raise GeomError("window slot %d has no instance, so no dock tile" % i)
    return (DOCK_X0 + inst * DOCK_STEP + DOCK_TILE_W // 2,
            word(m, "vid_ph", sym) - DOCK_H + DOCK_TILE_H // 2)


def drive_ordinal(m, letter="B", sym=None):
    """Which desktop CELL is drive `letter` shown in? None if it is not shown.

    NOT the drive number, and since SPEC.md 26.9 not a position you can count
    either: every desktop item - volume, service item, shortcut - is a zone
    with one byte of `desk_zslot` naming the cell it is shown in, and a drive packs round
    whatever is placed in the grid. So the table is read, which also turns
    "no window opened" into "B: has no cell", the difference between a test
    that fails and a test that says why. The name stays for its callers.
    """
    want = ord(letter.upper()) - ord("A") if isinstance(letter, str) else letter
    if not 0 <= want < DVOL_MAX:        # a letter no volume row can have: the
        return None                     # byte past the volumes is the Wire's
    # NO LAYOUT, NO CELL. A guest still booting has `desk_zslot` as zeroed
    # RAM, and a zero byte reads as "cell 0" - so a wait for a drive's zone
    # passed before the kernel had run at all, and drive_xy then divided by
    # a [desk_rows] of 0. desk_layout writes that word before any zone can
    # be drawn (the kernel's own desk_cell_xy divides by it), so a zero there
    # is the machine saying no cell exists yet. Loaded boxes hit it: QEMU
    # spends longer in the window the first read can land in.
    if not word(m, "desk_rows", sym):
        return None
    v = m.read(_sym(m, sym)("desk_zslot") + want, 1)[0]
    return None if v == DSL_NONE else v


def drive_xy(m, ordinal, sym=None):
    """The centre of cell `ordinal`'s PICTURE, in virtual screen coordinates.

    desk_cell_xy's arithmetic (SPEC.md 26.9): cell 0 is the top of the
    rightmost column, [vid_desk_zx]; cells fill a column downwards and then
    the next column to the LEFT, DESK_PX apart, [desk_rows] to a column. The
    picture is the 32-wide column in the middle of a DESK_CW cell.
    """
    rows = word(m, "desk_rows", sym)
    step = word(m, "desk_zstep", sym)
    zh1 = word(m, "desk_zh1", sym)
    zx = word(m, "vid_desk_zx", sym)
    col, row = divmod(ordinal, rows)
    # the column on the byte grid (SPEC.md 26.9.9's DESKPIC: the centred x
    # rounded to the nearest multiple of 8)
    return (((zx - col * DESK_PX + (DESK_CW - DESK_ZW) // 2 + 4) & ~7)
            + DESK_ZW // 2,
            DESK_ZY0 + row * step + zh1 // 2)


def drive_pt(m, letter="B", sym=None):
    """drive_xy for a LETTER, refusing a drive with no zone by name."""
    ordinal = drive_ordinal(m, letter, sym)
    if ordinal is None:
        raise GeomError("drive %s: has no desktop zone on this machine "
                        "(dsk_vtab says it is free or hidden)" % letter)
    return drive_xy(m, ordinal, sym)


def row_xy(win, row=0, x=60):
    """fm_layout's list geometry (SPEC.md 22): row `row`'s middle, in the
    content of a Disk window. Takes a Win, or an (x, y) frame origin."""
    wx, wy = (win.x, win.y) if hasattr(win, "x") else win
    pitch = getattr(win, "list_pitch", FM_ROW_H)
    return (wx + x, wy + getattr(win, "title_h", TITLE_H) + FM_ROW_Y0 + row * pitch + pitch // 2)


# --- and the same question asked of the harness itself ----------------------

# A name a host script defines that the kernel also defines, where the two
# mean DIFFERENT things. `unmirrored` would otherwise nominate them for ever.
#
# BAND_KB is the worked example and the reason this list is by NAME and not by
# value: kernel/band.inc's is the 1bpp title-bar composer's buffer (2 KB, and
# no shipped build even compiles that file), while tests/paintsu.py's is a
# threshold about PAINT's band cache - "the band cache measures 3 KB, the whole
# content 9". Same name, unrelated things, and the values differ, so a check
# that trusted the match would report a drift that is not one.
_COLLISIONS = {
    "BAND_KB": "kernel/band.inc's title-bar composer buffer vs Paint's own "
               "band-cache threshold in tests/paintsu.py - unrelated",
}


# Parsed once per (path, mtime) and shared by `scan` and `unmirrored`: t_mirror
# runs the pair three times over ~800 host scripts, and parsing every one each
# time - then visiting every EXPRESSION node of it with ast.walk, when an
# assignment is a statement - was 16 of the fast tier's 30 seconds.
_ASSIGNS = {}


_TARGETISH = re.compile(r"\b([A-Za-z_]\w*)[ \t\\\r\n]*[,=)]")


def _named(names):
    """The names a file must spell as a target before it is worth parsing.

    Every assignment target the callers count is a bare Name, so its spelling
    is in the source followed by `=`, by the `,` of a tuple or by the `)` that
    closes one. Most host scripts mention none of the constants that way, and
    one regex pass over the text is far cheaper than ast.parse."""
    return frozenset(names)


def _assigns(path, named=None):
    """[(lineno, targets, value)] for every `Assign` statement in `path` - or
    [] at once when `named` is given and the text cannot hold one of them."""
    import ast
    import warnings

    try:
        key = (path, os.stat(path).st_mtime_ns)
    except OSError:
        return []
    got = _ASSIGNS.get(key)
    if got is None:
        try:
            text = open(path, "r", errors="replace").read()
        except OSError:
            return []
        disk = _disk_assigns()
        sha = _sha(text)
        ent = disk.get(path)
        if ent and ent[0] == sha:
            got = [text, frozenset(ent[1]),
                   None if ent[2] is None else [(ln, [_dec(t) for t in tg], _dec(v))
                                                for ln, tg, v in ent[2]]]
        else:
            got = [text, frozenset(_TARGETISH.findall(text)), None]
            disk[path] = [sha, sorted(got[1]), None]
            _DISKA_DIRTY[0] = True
        _ASSIGNS[key] = got
    text, words, found = got
    if found is None:
        if named is not None and named.isdisjoint(words):
            return []
        try:
            with warnings.catch_warnings():
                # Somebody's invalid escape in a docstring is not this
                # module's business, and printing it is half of a parse.
                warnings.simplefilter("ignore")
                tree = ast.parse(text)
        except SyntaxError:
            tree = None
        found = []
        # Statements only: an Assign is a statement, so nothing below an
        # expression can hold one, and skipping them is most of the tree.
        todo = [tree] if tree is not None else []
        while todo:
            node = todo.pop()
            if isinstance(node, ast.Assign):
                found.append((node.lineno, node.targets, node.value))
            for _, val in ast.iter_fields(node):
                if isinstance(val, list):
                    todo.extend(v for v in val
                                if isinstance(v, (ast.stmt, ast.excepthandler,
                                                  getattr(ast, "match_case",
                                                          ()))))
        found.sort(key=lambda r: r[0])
        got[2] = found
        ent = _disk_assigns().get(path)
        if ent is not None and ent[0] == _sha(text):
            ent[2] = [(ln, [_enc(t) for t in tg], _enc(v)) for ln, tg, v in found]
            _DISKA_DIRTY[0] = True
    return found


# --- ...and kept between RUNS, by content -----------------------------------
# A script's assignments are a function of its text, and the ~900 host
# scripts this reads change one or two at a time, so the answer is kept on
# disk (build/.os88geom-assigns.json) under each file's SHA-1. Only the
# shapes the callers test survive the round trip - a Name, a Tuple of them,
# an int (or bool) Constant - and anything else comes back as a bare ast.expr
# that no caller's isinstance() accepts, exactly as before. Cold, t_mirror
# parses as it always did (~5s); warm it is a hash per file.
# $OS88_NOGEOMCACHE=1 skips the disk.
_DISKA = None
_DISKA_DIRTY = [False]


def _sha(text):
    import hashlib
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()


def _disk_path():
    b = os.path.join(ROOT, "build")
    return os.path.join(b, ".os88geom-assigns.json") if os.path.isdir(b) else None


def _disk_assigns():
    global _DISKA
    if _DISKA is None:
        _DISKA = {}
        p = _disk_path()
        if p and not os.environ.get("OS88_NOGEOMCACHE"):
            import json
            try:
                with open(p) as f:
                    _DISKA = json.load(f)
            except (OSError, ValueError):
                _DISKA = {}
            import atexit
            atexit.register(_disk_save)
    return _DISKA


def _disk_save():
    p = _disk_path()
    if not (p and _DISKA_DIRTY[0]):
        return
    import json
    import tempfile
    try:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(_DISKA, f)
        os.replace(tmp, p)          # atomic for a parallel reader
    except OSError:
        pass


def _enc(node):
    import ast
    if isinstance(node, ast.Name):
        return ["N", node.id]
    if isinstance(node, ast.Tuple):
        return ["T", [_enc(e) for e in node.elts]]
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return ["C", node.value]
    return ["X"]


def _dec(e):
    import ast
    if e[0] == "N":
        return ast.Name(id=e[1])
    if e[0] == "T":
        return ast.Tuple(elts=[_dec(x) for x in e[1]])
    if e[0] == "C":
        return ast.Constant(value=e[1])
    return ast.expr()


def unmirrored(root=None, least=2):
    """Kernel constants host scripts hard-code that this record does NOT hold.

    `scan` is the wrong way round to catch the next VID_CTX_SZ: it only looks
    at names ALREADY in `_MIRROR`, so a constant with seven local copies and no
    entry is invisible to it, and the record only ever held what somebody
    thought to add. This is the other direction - every `NAME equ <int>` the
    kernel defines, against every `NAME = <int>` a host script defines.

    Returns [(name, kernel_file, kernel_value, [(script, line, value), ...])]
    for names with at least `least` copies, worst first. `least` defaults to 2
    because ONE copy is a script naming a thing, and two is the beginning of
    the drift that took nine scripts down.
    """
    import ast

    root = root or ROOT
    kern = {}
    equ = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+(.+?)\s*$", re.I)
    kdir = os.path.join(root, "kernel")
    if os.path.isdir(kdir):
        for fn in sorted(os.listdir(kdir)):
            if not (fn.endswith(".inc") or fn.endswith(".asm")):
                continue
            rel = os.path.join("kernel", fn)
            for line in open(os.path.join(kdir, fn), "r", errors="replace"):
                m = equ.match(line.split(";")[0])
                if not m:
                    continue
                try:
                    kern.setdefault(m.group(1), (rel, int(m.group(2).strip(), 0)))
                except ValueError:
                    pass

    hits = {}
    named = _named([k for k in kern if len(k) >= 4 and k.isupper()
                    and k not in _MIRROR and k not in _COLLISIONS])
    for sub in ("tools", "tests", os.path.join("tests", "unit")):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".py") or fn == "os88geom.py":
                continue
            for lineno, targets, value in _assigns(os.path.join(d, fn), named):
                for tgt in targets:
                    if (isinstance(tgt, ast.Name)
                            and isinstance(value, ast.Constant)
                            and isinstance(value.value, int)):
                        hits.setdefault(tgt.id, []).append(
                            (os.path.join(sub, fn), lineno, value.value))

    out = []
    for name, places in hits.items():
        if name in _MIRROR or name in _COLLISIONS or name not in kern:
            continue
        # A short or mixed-case name matching a kernel equ is a coincidence far
        # more often than it is a copy.
        if len(name) < 4 or not name.isupper() or len(places) < least:
            continue
        rel, val = kern[name]
        out.append((name, rel, val, sorted(places)))
    return sorted(out, key=lambda r: (-len(r[3]), r[0]))


def scan(root=None):
    """Every LOCAL copy of a mirrored constant in tools/ and tests/.

    Returns [(path, line, name, value, kernel_value)], stale ones first. This
    module fixes the copies that had already gone wrong; `scan` is what stops
    the next one going wrong quietly, because a copy that is correct today is
    only the seed of the next occurrence - and several are left deliberately,
    where converting a working test would be more churn than the copy is
    worth. One command names them all and says which have drifted.
    """
    import ast

    root = root or ROOT
    out = []
    named = _named(_KNOWN)
    for sub in ("tools", "tests"):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".py") or fn == "os88geom.py":
                continue
            path = os.path.join(d, fn)
            for lineno, targets, value in _assigns(path, named):
                for tgt in targets:
                    # NAME = 18, and NAME, OTHER = 18, 20 - the two spellings
                    # the harness actually uses.
                    pairs = []
                    if isinstance(tgt, ast.Name):
                        pairs = [(tgt, value)]
                    elif (isinstance(tgt, ast.Tuple)
                          and isinstance(value, ast.Tuple)
                          and len(tgt.elts) == len(value.elts)):
                        pairs = list(zip(tgt.elts, value.elts))
                    for nm, val in pairs:
                        if not isinstance(nm, ast.Name) or nm.id not in _KNOWN:
                            continue
                        if not isinstance(val, ast.Constant) \
                                or not isinstance(val.value, int):
                            continue
                        out.append((os.path.join(sub, fn), lineno, nm.id,
                                    val.value, _KNOWN[nm.id]))
    return sorted(out, key=lambda r: (r[3] == r[4], r[0], r[1]))


def _main():
    problems = verify()
    for p in problems:
        print("os88geom: %s" % p)

    copies = scan()
    stale = [c for c in copies if c[3] != c[4]]
    for path, line, name, mine, theirs in copies:
        print("os88geom: %-22s %s:%d = %d%s"
              % (name, path, line, mine,
                 "" if mine == theirs else "  ** STALE, kernel says %d **"
                 % theirs))
    print("os88geom: kern_%s: %d constants (%d on this arm), %d problem(s); "
          "%d local copies, %d stale"
          % (ARM, len(_MIRROR),
             sum(1 for k in _MIRROR if _armval(k) is not None),
             len(problems), len(copies), len(stale)))
    return 1 if problems or stale else 0


if __name__ == "__main__":
    sys.exit(_main())
