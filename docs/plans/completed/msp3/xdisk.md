# msp3 / xdisk - the cross-file sweep of the disk, file, loader and module family

kern_mega size pass 3 (BRIEF.md), the sweep agent that runs after the
fourteen per-area agents were merged. Owned: every file except
`kernel/mega.inc`, `megainit.inc`, `memory.inc`, `mod.inc`, `driver.inc` and
`kernel.asm` (rewritten in parallel by another agent), and nothing under
`apps/` or the SDK. Leads: shdiskw's and shdisk's CROSS-FILE and DEFERRED
lists (`CLU_LD` through AX, `CLU_TAXC` sites), moddisk's CROSS-FILE 1 (the
global `[CSEG x]` prefix), and any other repeated idiom in the family.

Branch `msp3-xdisk`, base **`80e250ccb`** (the merged pass branch), four
code commits (`8f165ecec`, `e98ba27a1`, `c5e43d9e7` and the one with this
note; `c5e43d9e7`'s message measures against `15a49bab6`, which is
`e98ba27a1` before its message was corrected). Every figure is ASSEMBLED: `tools/os88rdiff.py kernel 80e250ccb .`
per kernel at equal build number, `tools/kernsize.py --build build/megak
--json` run in this tree and in a `git worktree` of the base, and the
module files split and packed by `tools/os88mod.py --wrap lz4 --plain 0`
out of rdiff's own base and tip assemblies. (The pre-seeded `build/` was
not quite `80e250ccb` - its CPWIDE.DRV was 29,190, from before modcpw's
second round - so no figure here is read off it.)

## BASE AND TIP

### kern_mega

| section | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,087 | 45,077 | **-10** |
| `.bss` | 5,213 | 5,213 | 0 |
| `.cold` | 51,054 | 50,891 | **-163** |
| `.lowbss` | 5,600 | 5,600 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.mega` (+scratch) | 22,598 (+1,520) | 22,598 (+1,520) | 0 |
| **resident** | **129,888** (+1,520) | **129,715** (+1,520) | **-173** |
| `.boot3` (map) | 6,203 | 6,200 | -3 (transient: `hb_probe_x`'s volume root, item 4) |
| `.boot2` / `.ovl` | 3,156 / 3,274 | same | 0 |
| `KERN_SIZE` | 137,728 | 137,728 | 0 (no rung crossed, which is not the point) |
| footprint after the switch (`mres`) | 61,952 | 61,952 | 0 (`.cold` goes above 1MB) |

`os88megaseg`: overhead 3,546 of the 3,763 `tests/megaseg.txt` allows
(unchanged: nothing here touched kern_big's window).

### kern_mega's module images (unpacked image, then the packed file)

| module | image | file |
|---|---:|---:|
| CTRL.DRV (`.modc` + `.modu`, ships plain) | 18,668 -> 18,610 (**-58**) | 18,668 -> 18,610 (-58) |
| DISKOPS.DRV (`.modl`) | 11,805 -> 11,785 (**-20**) | 9,974 -> 9,968 (-6) |
| SERIAL.DRV (`.mods`) | 1,084 -> 1,066 (**-18**) | 974 -> 964 (-10) |
| WALL.DRV (`.modg`) | 7,949 -> 7,933 (**-16**) | 2,314 -> 2,306 (-8) |
| DOCK.DRV (`.modk`) | 2,298 -> 2,289 (**-9**) | 2,054 -> 2,051 (-3) |
| WIN95.DRV (`.modw`) | 1,624 -> 1,616 (**-8**) | 1,356 -> 1,350 (-6) |
| STIKMENU.DRV (`.modn`) | 8,147 -> 8,140 (**-7**) | 3,646 -> 3,640 (-6) |
| HIBER.DRV (`.modh`) | 11,300 -> 11,296 (**-4**) | 9,153 -> 9,151 (-2) |
| EXTD.DRV (`.modx`) | 2,613 -> 2,609 (**-4**) | 2,414 -> 2,411 (-3) |
| CPWIDE.DRV (`.modv`) | 28,930 -> 28,926 (**-4**) | 19,089 -> 19,103 (**+14**) |
| FSCHECK.DRV | 6,239 (same) | 5,236 -> 5,235 (-1) |
| FORMAT, DESK, KEYBOARD | same | same |
| **all fourteen** | **-148** | **-89** |

CPWIDE's packed file grows 14 while its image shrinks 4: lz4's matches moved
round `cpl_cd`. It is 38 clusters of 512 bytes either way (and 19 of 1KB),
so no disk holds a cluster more; the image is what the heap claim is sized
from. Reported, taken (RAM is the product, section 0).

### The other kernels

kern_big, kern_small and kern_emu are **byte-identical** (rdiff at equal
build number: 4,708 / 2,639 / 4,708 routines `same`, modules included).
Every change sits in an `OS88_FAT32` arm, a `KERN_MEGA` override, or a
macro whose non-FAT32 spelling is the instruction it replaced.

## TAKEN

Cycles in 8088 terms (`max(clocks, 4.34 x bytes)`, PERFORMANCE.md Part 2).
**No int 13h call is added or removed on any path**, and no change decides
differently whether one is made.

### 1. `CLU_LD` and `FS_CWD_LD ax` through AX (`clu.inc`; shdiskw's lead)

`CLU_LD` loads the high word through AX, its own destination:
`mov ax,[%1+2] / mov [dsk_ch],ax / mov ax,[%1]` for `mov ax,[%1] / push
word [%1+2] / pop word [dsk_ch]`. 9 bytes against 11 at a direct site.
`FS_CWD_LD` takes the same shape when its register is AX (3 sites), and
keeps push/pop for DX/BX, where the `mov [dsk_ch],reg` form is not shorter.
Safe at every site by construction: AX is the macro's destination, no
16-bit address can be based on AX, flags are untouched either way, and no
site names `dsk_ch` itself (checked: 29 sites, all named cells). Faster:
three 14-clock moves for a 26-clock push and a 29-clock pop.
**`.cold` -39, `.text` -4, `.modl` -8** (with `FS_CWD_LD`).

### 2. `[CSEG x]` bare in six module files (moddisk's CROSS-FILE 1)

Where the prefix comes from: kernel.asm's `%define CSEG ds:` on kern_mega.
Turning it off globally (probed, reverted - kernel.asm is reserved) moves
`.modc` -18, `.modu` -36, `.mods` -18, `.modk` -9, `.modw` -8, `.modx` -4,
**and `.modf` (ascw.inc), which is WRONG**: ascw.inc's 126 `[CSEG
bp+asw_*]` operands would fall to SS. CPWIDE gets nothing (its one `CSEG` is
in a non-mega arm) - moddisk's "~97 across CTRL and CPWIDE" was really CTRL,
SERIAL, DOCK, WIN95 and EXTD. So it is done per file, hiber.inc's shape (a
bare `%define CSEG` at the head under `KERN_MEGA`, kernel.asm's back at the
foot) in `ctrl.inc` (with `shutdown.inc` and its other includes),
`desksc.inc`, `dockmod.inc`, `extmod.inc`, `serial.inc` and `winmod.inc`.
None holds a BP-based `[CSEG ...]`, and `tests/unit/t_cswrite.py` fails the
build's `cswrite` row if one ever appears after the bare define. Semantics
identical: `ds:` is a non-BP operand's default. A byte and 2 clocks faster
per operand. **`.modc` -15, `.modu` -36, `.mods` -18, `.modk` -9, `.modw`
-8, `.modx` -4.** driver.inc's `.modc` share (-3) is CROSS-FILE.

### 3. `CLU_TAXC` at the remaining `.cold` sites (shdisk's lead)

`fmv_load` (files.inc) and `dskw_wabody` (diskw.inc): `CLU_TAX or` -> the
3-byte `call dsk_cltax`. Both routines are `.cold` in megak's map; the
other sites the leads named are not convertible - `ui.inc`'s is `.text`,
`stikmenu`/`ctrl`/`wallmod`/`cpw_wal` are modules (item 7 instead),
`filecp.inc:707` is a `CLU_ST`. **`.cold` -12.** +35 clocks a call, once a
file load / once an append.

### 4. New macros where AX is dead or a zero register is in hand (`clu.inc`, `diskw.inc`)

* `CLU_STX var` - `CLU_ST` when AX dies after it: the high word through AX
  (9 bytes for 11). Sites: `ui_sys_open` (`ui_tm_cwd`; AX is zeroed two
  instructions on), `dskw_wdata` (.lba reloads AX), `dskw_wabody` twice
  (`pop ax` / `xor ax,ax` next), `fcp_run2`'s self-test walk (`.selfup`
  reloads AX; `.loop_err` sets the AL fcp_stop reads, and fcp_stop's
  contract is AL).
* `CLU_CP dst, src` - `CLU_LD src` and `CLU_ST dst` as one: each word moved
  once through AX (15 bytes for 20). `dskw_wdata`'s `.lba`, `dws_commit`'s
  held head. AX and `[dsk_ch]` end exactly as before.
* `CLU_HI0R reg` - the high word zeroed from a register that is 0: `mov
  [dsk_ch], reg` (3/4 bytes for 6). After `xor ax,ax`: `ui_sys_open`,
  HIBER's `hbm_root` (`.modh`), `hb_probe_x`'s volume root (`.boot3`),
  `drv_mounted`'s boot root (drvvol.inc). After `xor bx,bx`:
  `stm_gohome`, `sc_walk` and `ovl_sc_load`'s two roots (desksc.inc),
  `wl_cd`.
* `CLU_STV var` (diskw.inc) - `CLU_ST` plus `DX:[dsk_vh]` = the same
  cluster, AX kept: `dskw_mkbody`'s and `dskw_wdata`'s `.haveclus` (-5
  each; on kern_big it is the `mov [x],ax / mov dx,ax` it was).
* `CLU_TSTX var` - `CLU_TST` with AX dead: the two words OR'd (7 bytes for
  12). `disk_mount_x`'s sort (BIGDIR on mega: AX reloaded before it is
  read) and `dsk_up_open` (contract: clobbers AX; at the root AX is now 0,
  which `.fslist`'s FSV_LIST call does not take - SPEC.md 62.9's FSV_LIST
  has no register input). `dskw_wdata`'s `.haveclus` folds `CLU_STV` and
  `CLU_TST dskw_first` into one run (-5).
* `CLU_HI0` itself is `and word [dsk_ch], 0` now (5 bytes for 6). Its three
  sites (`dkf_dsk_chdir16`, `dskf_dsk_goto16`, HIBER's DOS.O88 folder) each
  write the flags again before reading any; the macro says it writes them.

All flag-neutral where the old form was. Each is faster than the push/pop it
replaces except `and` (+11 clocks, at three once-a-call sites).

### 5. Open-coded `push word [x] / pop word [dsk_ch]` through AX where AX is dead

`disk_mount_x`'s icon peek (disk.inc, the listing's high word read
before the low word, -1), `dsk_free_clus_x`'s `.f32s` (-2) and `.f32n` (`.counted`
reloads AX, -2), `dmo_rt_byclus` (the cluster's high word to `[dsk_vh]`
before `CLU_LD` loads AX, -2), `dwr_hot32` (contract: clobbers AX, -2),
`fm_c_up`'s `LST_HI` (-1), and **seven sites in front of `dsk_goto`**
(`cmz_jstart`, `cmz_jrmtmp`, `cmz_gosrc`, `cmz_godst`, `sc_m_go`,
`fcp_gosrc`, `clo_imgrun`): the high word goes through AX first and AL is
loaded after, which leaves AH different going in - and `dsk_goto` never
reads AH (DL = AL at its head; `dsk_media_ok` takes DL, `dsk_chdir_q_x`
AX = BX). -2 each.

### 6. `dsk_is32` (disk.inc, `.cold`)

`cmp byte [dsk_fattype], 2 / ret`, called (3 bytes) at the 23 `.cold`
sites that ask once an operation: `dsk_bpb_bank`, `disk_mount_x` (2),
`dsk_synth_x`, `dsk_free_clus_x`, `dsk_f32_fsi`, `dsk_dirw_start_x`,
`dsk_find_x` (2), `dsk_goto`, `dsk_byclus_x`, `dsk_up_x`, `dskw_dfree_x`,
`dwf_dskw_vstat`, `dskw_dotents`, `dskw_czlget`, `dwr_hot32`,
`dwf_dskw_read_seq`, `dskw_commit`, `dskw_czknow`, `dskw_czhdr`,
`dskw_free_chain`, `fm_measure`. **The per-cluster routines keep the
compare inline** (`dsk_next_clus_x`, `dsk_clus2lba_x`, `dsk_read_chain_x`,
`dskw_clok`, `dskw_alloc`, `dskw_setfat`, `dskw_rawhi`/`rawsthi`), and
filecp.inc's two stay too - `os88ovlchk` reads that file's text as `.modp`
(kern_small's FILECP.DRV) and refuses a near call from it. Flags are the
compare's own. **`.cold` -42** (23 x 2, less the 4-byte helper). Cost: +39
clocks (~8 us) once a mount, find, stat or commit - under 1% of any of them.

### 7. The module folder tests' `CLU_TAX` as one OR

`stm_gohome`, `cp_wal_cd` (CTRL), `cpl_cd` (CPWIDE), `wl_cd0` (WALL): `mov
ax,bx / CLU_TAX / jz .no` -> `mov ax,bx / or ax,[dsk_ch] / jz .no`. On the
refusal AX is 0 either way (both words 0); otherwise AL is reloaded and
`dsk_goto` reads no AH. **-5 each** (`.modn` -5, `.modu` -5, `.modv` -4
after a pad, `.modg` -16: `wl_kgo`'s alignment gives back 11 more).

### 8. Two FAT12/16 zero stores from a zero register or by `and`

`dsk_free_clus_x .w16`: `mov [dsk_ch], di` (DI = 0 from `.fat`, -2);
`dsk_read_chain_x`: `xor cx, cx` moved above the FAT-type test so the
FAT12/16 arm stores CX (-2, and the `.w32` label goes); `dsk_up_x .u16`:
`and` (the `cmp` after writes the flags, -1). `dsk_next_clus_x .w16`
**keeps its `mov`** - it runs per cluster, and `and` is the slower store.

### 9. tests/cswrites.txt: fsx.inc 7 -> 6

Not a size item: the merged fsx work (`9288e518c`) left fsx.inc with six
counted pairs against a registered seven (`rms_spk` now loads DS with a
286 `push KERNEL_SEG / pop ds`, which the gate does not count), so the
`cswrite` row (full tier) failed on the merged base. The line and its
reason are corrected.

## REFUSED

* **A global `%define CSEG` (empty)** - wrong for ascw.inc (126 BP-based
  operands, FORMAT.DRV). Done per file instead (item 2).
* **ascw.inc's BP-based `ds:` prefixes** (moddisk DEFERRED 6): `[ds:bp+d8]`
  is 3 bytes and the bare `[disp16]` it would become is also 3, so a bare
  CSEG buys nothing there; only a BX/SI/DI base (2 bytes) would, and the
  routine has none free.
* **`loader.inc`'s `ld_take` site** (`push [si+14] / pop [dsk_ch]`, -1 by
  AX): `ld_take`'s `xchg` pair hands the caller's AX out in BX, so the
  value BX leaves with would change. loader_run_x banks BX, so it is very
  likely dead - not worth one byte's proof.
* **`CLU_STV`-style folds at `disk.inc` `.level` and `dsk_read_chain_x`'s
  `.nr32`/`.ex32`/`.fn32`**: AX is live and the AX-and-restore form is the
  same length as push/pop.
* **`fdlg.inc`'s two pairs and `fcp_god.ld`**: AL is live (the drive) and
  no other register is free; same length otherwise.
* **`dsk_next_clus_x .w16` by `and`**: -1 byte, +11 clocks per cluster on a
  khp1 H1-inside-H4 routine (the speed rule).
* **`ui.inc`'s `CLU_TAX`** (`.text`, AX live for `dsk_chdir_q`): no near
  `dsk_cltax` from `.text`, and the OR form spends AX.

## DEFERRED (estimates, labelled - pass 4's list)

1. **`dsk_goto`'s FAT32 arm** (disk.inc): drop `push ax / pop ax` round
   `dsk_f32_cl0` and move `[dsk_ch]` to `[dsk_cwd+2]` through AX: **-4**.
   Its contract already says "clobbers AX" and its `.full` arm returns
   another AX, but its quiet FAT32 arm returns the caller's - so the ~30
   callers (list: `grep -n 'dsk_goto' kernel/*.inc`) each want a read of
   what follows a successful return. Several `ret` straight out, so it is
   their callers too. Estimate a session.
2. **The remaining `CLU_ST` sites with a deep liveness question**:
   `dsk_chdir_x` (AX through `disk_mount_x`'s KENT frame), `dskw_*`'s
   `dskw_oldclus` before `dsk_dirw_start_x`/`dskw_fpgb`/`delent`,
   `dskw_cur` before `dskw_rdata`, `dws_hlink` before `.stamp`,
   `dmo_rt_scan`'s `dskw_rt_clus`, `dmo_rmbody_n83`. -2 each where AX
   proves dead, est. -8.
3. **`LST_HI` with AX dead** (files.inc 4633, 6243, 7312): -1 each once AX
   and AH are proved dead at each; est. -3.
4. shdiskw's and shdisk's other items, untouched and still standing:
   `dskw_wabody`/`dskw_rbody`'s FAT32 dword clamp (-20), `dwr_seed32` /
   `dwr_hot32` (-15), files.inc's three FAT32 path seeds (-12, needs
   `fm_pthseed`'s AX contract), `dsk_f32_win`'s exit (-1 measured by hand:
   `.ok` falls through `SKIPF1` into a shared pop/`jc`/`sub`/`clc`, not the
   -3 estimated), "1 shl drive" in `dsk_f32_fsi` / `dsk_farok` (-4, two
   sites, not three), `dsk_runcap`'s 32-bit tests (-8, hot: needs a count).
5. **`dsk_is32` at the per-cluster sites**: -2 each (7 sites, -14), refused
   this pass for the speed rule; a pass that counts the cost against a FAT
   walk on kern_mega's floppy might take the once-a-chain ones
   (`dsk_read_chain_x` is called per read, not per cluster - est. -2 alone).
6. **filecp.inc's two `dsk_is32` sites** (-4): os88ovlchk reads filecp.inc
   as `.modp` from its `section` line inside `%ifdef KERN_SMALL`; a
   per-build reading in ovlchk would free them.
7. **`mov word [x], 0` -> `and word [x], 0` where flags are dead** across
   `.cold` (-1 each): not swept; dozens of sites, each needs a flag read.

## WANTS THE OWNER

Nothing. (CPWIDE.DRV's packed file +14 against its image -4 is reported in
BASE AND TIP; it costs no cluster on any geometry.)

## WANTS AN ABI BREAK

Nothing.

## CROSS-FILE (the six reserved files)

1. **kernel.asm** (the mega.inc/kernel.asm agent): `%define CSEG` bare on
   kern_mega (line ~620), **together with** an `%xdefine ASW_CSEGK CSEG /
   %define CSEG ds:` override at ascw.inc's head and its restore at the
   foot (ascw.inc is mine; the pair has to land as one, or FORMAT.DRV's
   association writer reads its scratch through SS). Then the six per-file
   overrides of item 2 (and hiber/compress/stikmenu/diskops/wallmod's
   older five) are redundant and can go, at zero bytes. What it buys beyond
   them today: **driver.inc's `.modc` -3** (VGC_FORCE's image code) and any
   future module file for free.
2. **driver.inc**, if item 1 is not taken: the same per-file override, -3
   `.modc`.
3. **kernel.asm `osapi_file_goto_q`'s dsk_goto, and `fdlg.inc:289` /
   `kernel.asm:6334`'s `push word [api_coldseg] / pop word [bp+4]`**: -1
   each through a dead AX (`mov ax,[api_coldseg] / mov [bp+4],ax`), if AX
   is dead at kernel.asm's site (fdlg's is mine and was not checked).
4. **mega.inc 3081 / 3099** (`push [ss:bx+mega_pcj] / pop [bp+10]` and
   back): the package-call path, hot (MEGA_PCALL) - a register form is
   faster as well as a byte shorter if one is free; for pmsvc's owner.

## ROWS TO RUN (named, not run)

The FAT32 and module paths, kern_mega's:

* `fat32`, `fat32big`, `fsckmega`, `megacz`, `megamod`, `megamodcache`,
  `megahiber`, `megahibfull`, `megap2hiber`, `megacurdisk`, `megafdnat`,
  `megainst` (suite.py, soak);
* megaport twins (`tests/megaport.txt`, `mega-<row>`): `mega-modstr`
  (DISKOPS/FORMAT), `mega-rdcz`, `mega-shutdown` (CTRL's shutdown.inc,
  CSEG), `mega-cpnames` (CTRL), `mega-dockmodule`, `mega-dockpos`,
  `mega-dockmark` (DOCK), `mega-stikmenu`, `mega-stiknodesk` (STIKMENU),
  `mega-desksc` (desksc.inc's shortcuts, CSEG and the roots),
  `mega-disptitle` (WIN95's title), `mega-fdswap`, `mega-fcpcopy`,
  `mega-hddcp` (the copy engine's `fcp_gosrc`/`.selfup`), `mega-diskclone`
  (DISKOPS `clo_imgrun`), `mega-fdlgchoose`, `mega-assocopen`,
  `mega-assocflush`, `mega-kbdlayouthiber` (HIBER);
* SERIAL.DRV, EXTD.DRV, WALL.DRV and CPWIDE.DRV have no mega twin I could
  find: `serlease`, `extdmod`, `wall`/`deskwall`/`swallow`, `cpwide` are
  kern_big's rows and their kern_big bytes did not move, so a kern_mega
  boot that opens the Control Panel's Wallpaper and Display pages, an
  Extend desktop and a serial lease is the check those want;
* `cswrite` (full tier) for item 9, and `hotpar` (fast; green at every
  gate here).

kern_big, kern_small and kern_emu are byte-identical: no row of theirs can
see this branch.

## DEFECTS FOUND

* **`tests/cswrites.txt` vs fsx.inc** on the merged base (item 9): the
  `cswrite` row was red at `80e250ccb`. Fixed here.
* None in the code read. The `dsk_goto` AX question (DEFERRED 1) is a
  contract that is looser than the quiet arm's behaviour, not a defect.
