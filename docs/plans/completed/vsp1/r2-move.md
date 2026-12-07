# Size pass vsp1, round 2: r2-move

The RESIDENT agent for `vga12.inc`, `vidext.inc`, `vxabi.inc`, `viddet.inc`,
`vidsel.inc`, `fsx.inc`, `menu.inc`, `extmod.inc`, `drivers/vesa/` and
`kernel.asm`'s `VID_EXT`/MCGA blocks ([ROUND2.md](ROUND2.md)). Branch
`vsp1-r2-move`, base `0a98cf033` (round 2's brief, on round 1's merge
`96b485bc2`). Rules: [BRIEF.md](BRIEF.md).

**The question: which of the resident bytes the VESA/MCGA work added can
stop being resident on a machine with no VESA card?** Answered routine by
routine below. One move was big enough to build and paid on every kernel:
**`FSXM_VBE8`'s row, its fixup and its fact leave the kernel for VESA.DRV**
(kern_big -61 resident, kern_mega -59, kern_emu -61, kern_small identical).
A second (`vid_bk`'s SR01 arm into VESA.DRV, -14 on kern_big) was built,
measured and REFUSED: it pushes `os88megaseg` past its allowance.

## BASE AND TIP

Assembled: `tools/kernsize.py` lines out of `nice make -j1`, `make mega`,
`make emu`, `make small` at the tip; `tools/os88rdiff.py kernel HEAD .` per
kernel at one build number; module files by `os88drv.image_unwrap`.

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_big | `.text` | 39,890 | 39,836 | **-54** |
| kern_big | `.bss` | 5,004 | 4,997 | **-7** |
| kern_big | `.cold`, `.vga`, `.lowbss`, `.vgabuf`, `.ovl`, `.boot2` | | | 0 |
| kern_big | `.boot3` (transient) | 7,981 | 7,967 | -14 |
| kern_big | **resident** | | | **-61** |
| kern_big | `KERN_SIZE` | 95,744 | 95,744 | 0 (no rung; 61 bytes nearer the next) |
| kern_emu | `.text` / `.bss` / `.boot3` | 40,065 / 4,972 / 8,071 | 40,011 / 4,965 / 8,057 | **-54 / -7** / -14 |
| kern_mega | `.text` | 45,248 | 45,198 | **-50** |
| kern_mega | `.bss` | 5,227 | 5,220 | **-7** |
| kern_mega | `.lowbss` | 5,602 | 5,600 | **-2** (`fsx_rbank`, one row fewer to bank) |
| kern_mega | `.cold`, `.mega`, `.vgabuf`, `.ovl`, `.boot2` | | | 0 |
| kern_mega | `.boot3` (transient) | 6,239 | 6,225 | -14 |
| kern_mega | **resident** (all RAM) | | | **-59** |
| kern_mega | `KERN_SIZE` / `MEGA_RESIDENT` | 135,168 / 61,952 | 135,168 / 61,952 | 0 / 0 |
| kern_mega | **`os88megaseg`** | **3,368** | **3,372** | **+4** (allowance 3,382: green) |
| kern_small | every section | | | **byte-identical** (`os88rdiff -D KERN_SMALL`: 2,642 same) |

megaseg is kern_mega's low segment MINUS kern_big's: both fell, kern_big by
four more (kern_mega keeps a real-mode-bracket refusal for id 9 and a parity
byte that kern_big does not need), so the difference rose by 4 while
kern_mega's own window fell 57.

**Modules and drivers** (the receiving halves):

| file | arm | bin / image | packed file | delta | clusters |
|---|---|---|---:|---|---|
| VESA.DRV | shipped (`build/vesa.drv`) | 7,890 -> 7,896 bin, 7,682 -> 7,688 image | 3,994 -> **4,002** | **+6 / +8 packed** | 8 of 512 B, 4 of 1 KB: unchanged |
| VESA.DRV | kern_mega (`build/megak/vesa.drv`) | 8,777 -> 8,783 bin, 8,713 -> 8,719 image | 4,997 -> **5,009** | **+6 / +12 packed** | 10 of 512 B, 5 of 1 KB: unchanged (claim 9,216, unchanged) |
| CTRL.DRV (`.modu`, ships unpacked on big/emu/mega) | kern_big / kern_emu / kern_mega | 18,773 -> 18,757 / 18,727 -> 18,711 / 19,159 -> 19,140 | = image | **-16 / -16 / -19** | 37 / 37 / 38 of 512 B: unchanged |

So the move is -61 resident and -8 bytes of disk on kern_big (CTRL -16,
VESA +8), -59 resident and -7 on kern_mega.

Gates: `nice make -j1` (fast tier: 59 passed incl. `hotpar`, `stkbalance`,
`ovlchk`, `asmrules`, `t_vidext`), `make mega` (megaseg 3,372 within
3,382), `make emu`, `make small`, `python3 tools/abilock.py` (green after the
recorded bump), `python3 tools/checkdocs.py`. Parity: kern_big and kern_emu
`0 identical ones at an ODD shift` against the base; kern_mega's `.text` runs
are even from `fsx_surf` on (`fsx_rtick` included, as k-vid left it) - the
six routines `fsx_kcard`..`fsx_mode` are at -21, which puts them EVEN against
k-vid's base, where they were odd (k-vid DEFERRED 7). `tools/stkbalance.py`
on `fsx.inc`: the same two pre-existing tail jumps at base and tip; on
`vesa.asm`: 0.

## THE TABLE: every routine or cell the VESA/MCGA work added or grew in a resident section of kern_big

"added" is `33356f648` (the old base) to this round's base, from
`/home/user/vc-logs/rdiff-big.txt` re-derived at `0a98cf033`
(`os88rdiff kernel 33356f648 .`, `.text`/`.cold`/`.bss`/`.vga` only, the
VESA/MCGA routines; elendilon's own changes in that diff are left out).
"tip" is this branch against the same old base.

| routine / cell | section | added | runs on | verdict | tip |
|---|---|---:|---|---|---:|
| `fsx_mode` (`FSXM_VBE8`: the `.fact` test, the dispatch, the `.vbe` arm, the 28-byte fixup from `fsx_vbe`) | `.text` | +61 | VESA only | **SHRUNK / MOVED to VESA.DRV**: the fixup and the row copy are the driver's (`VXV_FSX` SET writes FSI bytes 0..13 at DX:DI); the arm keeps CX through the driver (push/pop cx gone); the `.fact` test is one bit. What stays is the door: the bit test, the id dispatch, the far call | **+35** (-26) |
| `fsx_mtab` row 9 | `.text` | +14 | VESA only | **MOVED to VESA.DRV** (the row's bytes are `vx_fsx`'s stosws) | **0** (-14) |
| `fsx_vbeok` | `.text` | +15 | VESA only | **MOVED**: the fact is `VID_A_VBE8`, `[vid_avail]` bit 6, lit by `.boot3`/CTRL.DRV's ask and cleared by VESA.DRV's own detach | **0** (-15) |
| `fsx_vbe` | `.bss` | +7 | VESA only | **MOVED** (gone: the driver has the record) | **0** (-7) |
| `fsx_caps` (bit 9's strike) | `.text` | +12 | VESA only | STAYS, the door: `test [vid_avail],VID_A_VBE8 / jnz / mov ah,1` (+1 against the `call`, the `mov ah` for an `and` -1) | +13 (+1) |
| `drvf_vx_call` | `.cold` | +4 | VESA only | STAYS: the `.text` -> `.cold` bridge to `drv_call_ent`, the far call itself | +4 |
| `gfx_blitd` (the clip walk's head, the two-display dispatch, `.gpal`, `.gtest`) | `.text` | +64 | VESA only (one packed display, or a Hercules primary's packed display 1) | STAYS. Every line calls a near kernel routine (`cur_unlazy`, `CLIPQ`, the `.cold` walk, `gfx_disp_enter`, `vid_ctx_act`, `gfx_dleave`) and VESA.DRV has no way back into the kernel. Two-display half into EXTD.DRV: DEFERRED 1. The `.vga` rung: refused (below) | +64 |
| `gfx_bdwalk` | `.cold` | +8 | VESA only | STAYS: an entry into the shared region walk (`gfx_b4walk.nest`) | +8 |
| `gfx_bdpiece` | `.cold` | +24 | VESA only | STAYS: the walk's piece, far-calling `api_gfx_blitd` back; goes with `gfx_blitd` | +24 |
| `api_gfx_blitd` | `.text` | 0 | - | a label on the slot that existed (rdiff calls it new) | 0 |
| `vid_bk` (`.seq`, SR01's screen-off) | `.text` | +26 | VESA only | **REFUSED move to VESA.DRV** (built: `VX_BK`, selector 18; -14 on kern_big with a parity byte, VESA.DRV +23 bin / +26 packed) - kern_mega must keep it in line (its real-mode bracket points the hook at `vx_null`, and an fsx bracket on a Hercules primary darks a VESA display 1 from inside one), so kern_big alone shrinks and megaseg reads 3,386 > 3,382. WANTS THE OWNER 1 | +26 |
| `vid_reboot` (`.other`: a colour primary with a Hercules beside it; the MCGA bit) | `.text` | +8 | any colour+Hercules pair, MCGA - not VESA | STAYS (not VESA's) | +8 |
| `vid_setmode` (`call vid_cga_equip` in the VESA arm, a parity `nop`) | `.text` | +4 | VESA (a Hercules primary's display 1) | STAYS: 3 bytes is a call - the driver doing 40:10 itself would be bigger | +4 |
| `vid_dual_ok` (MCGA's refusal out) | `.text` | -6 | - | the work's own saving | -6 |
| `menu_popup` (`stc / EXTCALL EXT_MENU / jnc`) | `.text` | +7 | the extended desktop | STAYS: it IS the door into EXTD.DRV | +7 |
| `menu_item_xor` (`EXTCALL EXT_MENU / jnc`) | `.text` | +6 | the extended desktop | STAYS: the door | +6 |
| `EXFP` (`EXT_MENU`'s slot) | `.bss` | +4 | the extended desktop | STAYS: a module entry's slot (SPEC.md 2.8.1); no existing EXT slot can carry a selector for these callers (AX, BX, DX, SI are all arguments) | +4 |
| `menu_drop` (16bpp: the product past 64,512) | `.text` | +7 | VESA at 16bpp | STAYS: `jc / cmp ax,0FC01h / jae`, k-wm's minimum - the refusal is the door | +7 |
| `menu_s_hibervx` | `.text` | -18 | - | the work's own move to HIBER.DRV | -18 |
| `fsx_surf` | `.text` | -15 | - | the work's own saving | -15 |
| `gfx_blitp_v` (`jb` for `jne`; the `VX_BLITP` hook) | `.vga` | +16 | VESA; a CGA/Hercules/MDA machine slides the rung away | STAYS: the hook is the door; already on the rung | +16 |
| `hb_ok_x` | `.cold` | -10 | - | the work's own saving (HIBER's file) | -10 |
| `vid_detect` (the DCC arm), `vx_boot_x`, `vx_blk`, `bvs_disp_other` | `.boot2`/`.boot3` | | boot only | not resident; `vx_boot_x` -10 and `vx_blk` -4 here | |
| **resident total, VESA/MCGA rows above** | | **+250** | | | **+189 (-61)** |

(`+250` is the table's own sum: `.text` +199 incl. the work's -39 of
savings, `.vga` +16, `.cold` +26, `.bss` +11; `rdiff`'s section lines for
the whole span also carry elendilon's changes, which is why they differ.)

**The `.vga` rung as a verdict, refused for every row**: a VESA-only body on
the rung would leave a CGA/Hercules/MDA machine, but a plain VGA (the budget's
machine) still carries it AND the door (`.text` cannot short-jump into the
rung, so a `je` becomes a `jne` over a 3-byte `jmp`, and an API slot needs a
`[vid_avail]` test) - net +3..+8 on `KERN_BUDGET` per body. `gfx_blitd`'s
VESA half (64) and `vid_bk.seq` (20) are the two candidates; see DEFERRED 3.

## TAKEN

1. **`FSXM_VBE8`'s row is VESA.DRV's** (`fsx.inc`, `vidext.inc`, `vxabi.inc`,
   `vidsel.inc`, `ctrl.inc`'s `CP_VX_FSX`, `mega.inc`'s walk count,
   `drivers/vesa/vesa.asm`'s `vx_fsx` and detach; SPEC.md 120.16, 53.8's id-9
   note, 120.3.2).
   - `VXV_FSX` CL = 1 SETS and **writes the row**: FSI bytes 0..13 at DX:DI
     (DX the caller's segment - `drv_call` hands an image ES = `KERNEL_SEG`),
     DI left past it: `[vx_wsel]` (A000h, or on kern_mega the selector
     `VXV_PM` handed it, which is `mega_useg`'s - the one `mega_vwalk` made
     of row 9's A000h before), 640, 480, BytesPerScanLine, `VXR_FSXF`, 8,
     the pages, one display page, `1 << VM_WSH`. CL = 0 ASKS and answers CF
     alone. BX, CX, BP, ES kept (CX new: `fsx_mode`'s CH survives the call).
   - The fact is **`VID_A_VBE8` (`[vid_avail]` bit 6, which no kind owns)**:
     `vx_boot_x` and `CP_VX_FSX` light it when the ask answers CF = 0; the
     driver's detach clears it with `VID_A_VESA` in the one `and` it already
     made (`~(VXA_BIT | VXA_VBE8)`). `fsx_caps` and `fsx_mode` test the bit;
     `fsx_vbeok` and `fsx_vbe` are gone; `fsx_mtab` stops at row 8
     (`FSXR_ROWS`, which `mega_vwalk` and `FSX_RBN` now count - kern_mega
     `.lowbss` -2). Every reader of `[vid_avail]` checked: kinds are bits
     0..5 (`vid_avail_test`, `cpv_slot`, EXTD's pairing test, the boot's
     single-adapter test runs before any attach).
   - `fsx_mode`'s `.vbe` arm jumps to `.filled` (the FSI_MODE stosw) past
     `.fill`'s row copy; kern_mega keeps its real-mode-bracket refusal in
     line (`cmp [fsx_rmode] / jne fsx_mfail`, the `fsx_vbeokm` it was) and a
     never-executed parity byte after the arm.
   - **`VX_ABI_VER` 6 -> 7** (`tools/abilock.py --update`, reason recorded):
     the SET's contract and the detach's mask changed, so a version-6 image
     is refused at attach. With the step, **`VXB_KIND` and `VXB_CFGVE` leave
     `vx_blk`** (d-vesa's CROSS-FILE / DEFERRED 5, k-vid's): the driver
     never read either. `vx_blk` 62 -> 58 (`.boot3` -4), `cp_vx_blk` -4
     (CTRL.DRV), the driver's pointer bank -4.
   - kern_big: `.text` -54 (`fsx_mode` -26, `fsx_vbeok` -15, `fsx_mtab` -14,
     `fsx_caps` +1), `.bss` -7. kern_mega: `.text` -50, `.bss` -7, `.lowbss`
     -2. VESA.DRV +6 bin on each arm. CTRL.DRV -16/-19. `.boot3` -14.
   - **Equivalence**: a unicorn A/B (`/tmp/vsp1/r2-move/h/fsx.py`, scratch,
     not a row) runs the BASE image's `vx_fsx` on `tests/vesamodel.py`'s BIOS
     and builds the row the base kernel wrote (`fsx_mtab` row 9 with
     `fsx_vbe`'s three fixups, `[vx_wsel]` for the segment the base's
     `mega_vwalk` put there), then the TIP image's SET into a buffer: on both
     arms and seven mode lists (Cirrus's, 64/32/16/4KB granularity, a list
     with no 640x480x8, an empty one) the 14 bytes, DI + 14, the two
     untouched bytes after, the ASK's and SET's CF, `vx_win`, `vx_cursaved`
     and BX/CX/BP/ES agree - all 14 cases. A failing `4F02h` writes nothing
     (the stosws follow the `cmp ax, VBE_OK`: by reading).
   - **Speed**: `fsx_mode` id 9 runs once a bracket; the driver's stosws
     replace the kernel's `rep movsw` and fixup - fewer instructions. No hot
     path touched, no `int 13h` anywhere.
2. **`fsx_caps`' strike by `mov ah, 1`** (-1, inside item 1's figure): AH is
   the VGA row's high byte whatever DL named there (VESA maps to VGA first),
   `FSX_CAPS_VGA >> 8 & 0FDh`, the constant shared with the table; `test`
   left CF = 0 and `mov` keeps it. This is what keeps kern_big's shift even.

**Taken in files outside my row**: `kernel/ctrl.inc` (`CP_VX_FSX` - the
module half of item 1, `.modu`; no owner this round), `kernel/mega.inc` (one
operand: `mega_vwalk`'s `FSXM_COUNT` -> `FSXR_ROWS`; r2-big's by file), and
the rows' scripts (`tests/vesafsx8.py`, `tests/vesatick.py` read
`VID_A_VBE8` where they read `fsx_vbe`; `tests/suite.py`,
`tests/megaport.txt` descriptions).

## REFUSED

1. **`vid_bk`'s SR01 arm into VESA.DRV (`VX_BK`, selector 18)** - built and
   measured: kern_big/emu `.text` -14 (`.seq` 20 bytes -> the hook's 5, a
   jump and a parity byte), VESA.DRV +23 bin / +26 packed (no cluster
   moved). kern_mega must keep the arm in line: its real-mode bracket points
   `[vx_ep]` at `vx_null`, and `fsx_mode`'s `EXTF_ENTER` darks a VESA display
   1 of a Hercules primary from inside that bracket (EXTD.DRV runs low), so
   through the hook the display would stay lit. kern_big alone shrinking
   moves megaseg +14: 3,386 against 3,382. WANTS THE OWNER 1.
2. **The `.vga` rung for `gfx_blitd`'s VESA half or `vid_bk.seq`** - zero on
   the budget's VGA machine plus the door, so net +3..+8 there (see the
   table's note). It would free 64 / 20 bytes on a CGA, Hercules or MDA
   machine only.
3. **kern_mega's id-9 real-mode test folded into `VID_A_VBE8`** (the drop
   clears the bit into `fsx_rmode`'s spare bits, the rise puts it back): -7
   low on kern_mega (megaseg -7) but +15 `.mega` - net +8 bytes of kern_mega
   RAM, and `fsx_caps` would then strike id 9 inside a real-mode bracket (a
   behaviour change, though the one `fsx_caps`' own header promises).
4. **The FSI segment passed in a register for kern_mega** (`mov si,
   [k_vsa]`): superseded by `[vx_wsel]`, which is the same selector and
   costs nothing.

## DEFERRED (round 3's list)

1. **`gfx_blitd`'s two-display half into EXTD.DRV** (`.go`'s dispatch and
   `.gpal`, 34 bytes, run only when `[vid_ndisp]` > 1, i.e. with EXTD.DRV
   loaded): an `EXT_BLITD` slot (+4 `.bss`), `EXTCALL` + a branch at `.go`
   (6), the handler in `.modx` through four `EXK`s (~45). Est. **-24
   resident on kern_big and kern_mega alike** (megaseg 0), EXTD.DRV ~+45.
   The catch to design: the slot must tell "drawn, CF the answer" from "one
   display, carry on" - `mod_gone`'s CF = 1 is the latter, so the handler
   needs a second flag (ZF) or a return-address skip.
2. **`gfx_blitd`'s clip walk in VESA.DRV**: the driver would walk
   `wm_clip_tab` itself (a `VXB_CLIP` pointer, `VX_ABI_VER` 8) - est. -50
   resident (`cur_unlazy` stays), +90..+120 driver. Or a kernel far-call
   trampoline in the VXB block (`VXB_KCALL`) for the walk's four near calls.
3. **`vid_bk.seq` on kern_mega's real-mode bracket** (REFUSED 1): if the
   real-mode bracket's `vx_null` grew a real-mode `VX_BK` answer (11
   instructions in `.text`, which is where it is today), both kernels could
   take the hook: kern_big -14, kern_mega 0, megaseg +14 again - only worth
   it once megaseg has 14 to spare.
4. **k-vid DEFERRED 1 (VSEGS in pairs, kern_mega -16 low)**: the only
   mega-only low bytes in my files of that size; it would also buy back
   megaseg's +4 here. Needs the 286 count of the H1 loops it moves.
5. **k-vid DEFERRED 4-6** (`vx_boot_x` through `drv_call_ent` is DONE at the
   base; `FONT_PICK`'s `mov es,[k_vsf]` -1 `.boot3` and -1 HIBER.DRV; msp3
   shvid DEFERRED 2-4 in `.mega`) - unchanged.
6. **d-vesa DEFERRED 1-4, 6-7** (the mega arm 79 bytes above the 8,704 rung
   now: 8,783; `VX_BLITD`'s depth test a row; the font run hoist) -
   unchanged. d-vesa DEFERRED 5 (`VXB_KIND`/`VXB_CFGVE`) is TAKEN here.
7. **`menu_drop`'s 16bpp refusal into `mem_bytes_kb`** with CF in (k-wm's
   CROSS-FILE): -1..-2, `memory.inc` is r2-big's.

## WANTS THE OWNER

1. **`vid_bk`'s SR01 arm (20 bytes) resident on every kern_big for VESA's
   sake**, or kern_big -14 with megaseg's allowance raised to 3,386 (the
   `VX_BK` build is described in REFUSED 1; it is a revert of nothing - the
   diff was taken out whole).

## WANTS AN ABI BREAK

None. (`VX_ABI_VER` 6 -> 7 is kernel-internal - VESA.DRV and the kernel in
one commit, the attach refusing a mismatch - recorded in
`tools/abi.lock.json` with its reason, as the brief allows. No SDK file
moved.)

## CROSS-FILE

- **r2-big (`kernel/mega.inc`)**: the one operand in `mega_vwalk`
  (`FSXR_ROWS`), part of item 1.
- **r2-big / k-core (`kernel/memory.inc`)**: DEFERRED 7.
- **m-wall (`kernel/extmod.inc`)**: DEFERRED 1's handler would live there.
- **CTRL.DRV (`kernel/ctrl.inc`)**: `CP_VX_FSX` shrank 16/19 bytes with item
  1; m-ctrl's REFUSED "inlining `cp_vx_attach`" may be worth re-measuring now
  that the body is shorter.

## ROWS TO RUN

Named, not run (BRIEF section 1).

- **FSXM_VBE8 (item 1)**: `vesafsx8`, `mega-vesafsx8` (the PM bracket, the
  real-mode `r` arm's refusal), `vesatick`, `mega-vesatick` (the bit lit by
  the tick, dark after the untick), `vesafsx`, `mega-vesafsx`, `megarmb`,
  `megarmb286`, `vesamodel` (unicorn on the shipped image; `vx_fsx` is in the
  map), `megabank-attach`, `vesa`, `mega-vesa`, `vesashut`, `mega-vesashut`,
  `vesahiber` (the detach's new mask), `vesaext`, `vesaext2`, `megaext`
  (VID_A_VBE8 beside a Hercules primary's display 1), `drvup`, `vidext`.
- The rest of the brief's list for completeness (nothing else moved):
  `vesa*`, `mega-vesa*`, `megabank*`, `vesamenu2`, `realdmgdepth`,
  `extdmod`, `mcgaext`.
- Host: `t_vidext`, `hotpar`, `stkbalance`, `ovlchk`, `abilock`, `megaseg`
  (fast tier and `make mega`, green here); `buildmatrix` (the knob kernels:
  `NOVIDEXT=1` assembles `fsx.inc` without `VID_EXT` - `FSXR_ROWS` is
  defined on both arms).

## DEFECTS FOUND

None new. (`vx_info`'s header about BX - d-vesa's - is unchanged.)
