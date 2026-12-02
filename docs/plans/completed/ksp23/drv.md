# Kernel size pass 23: drv

The drv agent's record. Files: `kernel/driver.inc`, `kernel/mouse.inc`,
`kernel/sched.inc`, `kernel/fsx.inc` and `kernel/kernel.asm`. Branch
`ksp23-drv`, cut from `a7b4c7b50` (PR #423, the CGA light pen, with main
merged and its review fixes). TAKEN edits are in those files, plus `SPEC.md`
(137.5, 138.x, 51.9.2's fence paragraph, the HMA driver note) and this note.

WHY: merged with main, #423 put kern_big's `KERN_SIZE` 36 bytes over the
95,232 rung and kern_emu 21 over. The team target was >= 45 on kern_big and
>= 30 on kern_emu across three agents; this agent's share was >= 20 on
kern_big.

Every figure is ASSEMBLED: `tools/os88rdiff.py kernel a7b4c7b50 .` per
variant (`-D KERN_EMU`, `-D KERN_MEGA`, `-D KERN_SMALL`) and
`tools/kernsize.py` for kern_big. No estimate is quoted as a saving.

## BASE AND TIP

Resident is `.text` + `.bss` + `.cold` + `.lowbss` + `.vgabuf` + `.vga`.
`.bss`, `.lowbss`, `.vgabuf`, `.vga`, `.boot2`, `.boot3`, `.ovl` and every
module image are unchanged on every kernel.

| kernel | `.text` | `.cold` | resident | where |
|---|---:|---:|---:|---|
| **kern_big** | 0 | -34 | **-34** | 89,636 -> 89,602 (`kernsize`: `.text` 39,335, `.cold` 37,451 -> 37,417) |
| **kern_emu** | -3 | -24 | **-27** | `.text` 39,511 -> 39,508, `.cold` 37,292 -> 37,268 |
| kern_mega | 0 | -32 | -32 | `.cold` 52,649 -> 52,617 (`.mega` unchanged) |
| kern_small | -2 | - | -2 | `.text` 28,721 -> 28,719 (no `.cold`; only item 6 reaches it) |

Per item (kern_big / emu / mega / small): 1 -7/0/-7/0, 2 -6/-6/-6/0,
3 -6/-6/-6/0, 4 -6/-6/-6/0, 5 -6/-6/-4/0, 6 -2/-2/-2/-2, 7 -1/-1/-1/0.
Items 1 and 5's pen arm are absent where their defines are (OS88_ZIP: big
and mega; DRV_PEN: big and emu).

## TAKEN

1. **`drv_blob_of`'s game-port row by the map** (driver.inc; big and mega
   -7: `.cold` -10, `.text` +3). The stick's blob was a named compare of its
   own (`mov di` / `mov dx` / `cmp al, joy_row` / `je`, 10 bytes) in front of
   the Zip arm's renumbering. `drv_blob_map` gains the stick's entry (3
   bytes) ahead of the Zip pin's, and the Zip arm's `cmp al, DRV_MAX - 1 /
   jne / mov al, DRV_NBLOB` becomes `sub al, DRV_MAX - 2 / jc / add al,
   DRV_NBLOB`, which renumbers both rows: the stick's (`DRV_MAX - 2`) to
   `DRV_NBLOB`, the Zip drive's (`DRV_MAX - 1`) to `DRV_NBLOB + 1`. Any row
   from `DRV_NBLOB` to `DRV_MAX - 3` borrows: CF = 1, no blob, as before.
   The assertion at `zip_row` now holds both rows last, and one in the
   non-Zip arm refuses a build with the game port and no Zip arm (none
   exists: OS88_ZIP implies DRV_JOY). Safe: same (DI, DX) for every row; on
   CF = 1 DI and DX are now untouched where the old code had loaded the
   stick's values before the compare - both are documented clobbers, and the
   one caller reads neither on CF = 1.
2. **`drv_blob_of` written in at its one caller, `osapi_drv_cfg_x`**
   (driver.inc; big, emu, mega -6 `.cold`). The cell pushes AX LAST, so the
   lookup's AL (the row) is put back with `pop ax / push ax`, and every
   refusal still leaves through `.no` with the frame intact; `.out` pops AX
   first. The `call`, its `jc`, the routine's `push ax` / `pop ax` / `ret`
   go. Same registers out, same CF, same bytes copied.
3. **`drv_bss` falls out of `drv_check`** (driver.inc; big, emu, mega -6
   `.cold`). `drv_load_at` called the two back to back with the same
   `jc .badfree` after each, and `drv_bss` already refused through
   `drv_check.bad`. `drv_check`'s `ret` and the caller's second `call` /
   `jc` go (`DDG 6` moves with it, a flags-free store between the two
   halves, so a DRVDIAG=1 build marks the same step). Writing both in at the
   call was priced and refused (REFUSED 1). `drv_hma_door` (HMA builds)
   moved below the merged body, unchanged.
4. **`drv_unload_x`'s worker wait** (driver.inc; big, emu, mega -6
   `.cold`), #423's own inline scan:
   - the tag in DL and the tick in AX (`mov ax, [moffs]` is a byte under
     DX's, twice) and the tag built by one `sub dx, drv_tab - 3` from the
     row pointer, the `or` folded into the immediate (-3);
   - the match as `or dh, TF_FSX / cmp dh, dl` against `tag | 3`, so the
     `.live` arm stores DL (`mov [di+T_FLAGS], dl`, 3 bytes) where it ORed
     TF_FSX in (4). Safe: drv_task_x is the only writer of a non-zero
     T_FLAGS, and it writes `tag | 3` or `tag | 1`, so the byte after the
     store is `tag | 3` either way - exactly the old `or` (-1);
   - the wait arm moved below the tail, so the scan's exit falls into
     `.free` and its `jmp short .free` goes (-2).
   The bound (91 tick changes), the IF=0 scan and the yield are unchanged.
5. **`drv_task_x`'s stamp** (driver.inc; big and emu -6, mega -4 `.cold`),
   #423's own code:
   - `mov bx, es` before `drv_row_ix_of` went: BX is still ES there -
     `drv_pub_seg` (kentc_di) and the rare door (it pops the caller's BX)
     both keep it (-2);
   - the pen's arm compares the TAG (`cmp al, (pen_row - drv_tab) | 3`)
     instead of `cmp bx, [pen_row+DRVR_SEG]` (-2, DRV_PEN only). Safe: BX is
     non-zero and a loaded row's segment names no other row (HMA drivers
     too: HMA-PLAN's segment is FFFF - (E000 - b)/16, per block), so "this
     row's segment is BX" and "the row drv_row_ix_of found is the pen's" are
     the same test; a segment no row has answers tag DRV_MAX, which is no
     row's, where the old compare also failed;
   - the slot as the word: `mov bx, dx` for `mov bl, dl / xor bh, bh`.
     task_spawn's answer has AH = 0 (`xchg ax, cx / shr ax, 1` on slot x 2),
     now written into its header as an output (-2).
6. **fsx_run's restore: the zero the disarm decrements** (fsx.inc; every
   kernel -2 `.text`). `mov byte [kbd_ae], 0` (5) and `mov ax, 0xFFFF` (3)
   become `xor ax, ax / mov [kbd_ae], al` and `dec ax` after `evq_drain`,
   which keeps AX (evq_mup/evq_pop: flags only). The order of the clear,
   the drain and the disarm is unchanged.
7. **`cw_kretf` is `cw_clk_snapshot`'s `retf`** on kern_big, kern_emu and
   kern_mega (kernel.asm; -1 `.text`), as it was cw_app_close_win's tail
   before pass 19. A label, not an equ, so the map (and tests/thm95.py's
   symbol) still names it. kern_small keeps the byte of its own: with it,
   kern_small's `.text` change is even and the door keeps its parity there.

## PARITY

`tests/unit/t_hotpar.py`: green - kern_big 23 and kern_small 15 hot routines at their measured parity. No pinned routine moves:
every kern_big hot routine is ahead of `drv_blob_map` in `.text` or ahead
of `osapi_drv_cfg_x` in `.cold`. Unpinned, but kept (`os88rdiff`, per run of identical routines):

- kern_big and kern_mega `.text`: +0 to `drv_blob_map`; +3 (ODD) from
  `drv_f_sound` to `fsx_run` (the drv strings and rows, `drv_pkg_call_x`,
  snd.inc's `snd_tick` among them); +1 (ODD) from `fsx_mfail` to `fsx_cur`;
  `cw_kretf` +4 (the label moved); **+0 from `cw_clk_snapshot` to
  `kbld_blob`**, so `os88_door`, `rd_tab` and the KENT ladder are where they
  were. `.cold`: odd from `drv_row_ix_of` (+29, the cell's body moved ahead
  of it) and `drv_check` (-21); every pinned `.cold` routine is ahead of
  both.
- kern_small: -2 (even) from `fsx_mfail` on, door included. Item 7 is held
  off kern_small for exactly this.
- kern_emu: -2 (even) from `fsx_mfail`, then -3 (ODD) from
  `cw_clk_snapshot` on, the door included. kern_emu is not gated
  (`t_hotpar` pins kern_big and kern_small) and is the emulator build;
  dropping item 7 there would make it -2 even at the cost of 1 byte on the
  kernel this pass most needs. Left as the owner's call, ksp22's practice
  for unpinned odd shifts.

## REFUSED

1. **`drv_check` and its bss tail written in at `drv_load_at`'s call**
   (about -8 more): the error stubs `.bad`/`.ioerr`/`.badfree`/`.nomem`
   sit after the attach, and `je .bad` at the head of drv_load_at already
   reaches them with 7 bytes to spare. Seventy bytes in front of them puts
   six short `jcc`s out of reach (+3 each as `jncc / jmp near` on the 8086);
   moving the stub block up puts the inlined checks out of reach instead.
2. **sch_diepanel's `sch_dphex4` written in** (one caller): 10 bytes either
   way.
3. **`osapi_mouse_feed`'s pen arm** (#423, 28 bytes): the arm before the
   `push ax` in DL instead of AL is +1 (`mov [mou_ptr], dl` has no moffs
   form); `mov al, 1 / and al, cl` for `mov al, cl / and al, 1` is the same
   size; the jump back to `.apply` is owed on either arm.
4. **`osapi_mouse`'s `[mou_seen]` re-arm gate** (#423): already a register
   compare (`cmp [mou_seen], bh`, 4); moving it ahead of the four pushes
   needs `cmp byte [mou_seen], 0` (5).
5. **drv_unload_x's scan counted by CX / backwards**: CX is the tick bound,
   and a slot-offset index costs a 16-bit displacement on each of the three
   record reads: 0 either way.
6. **`mouse_unhook` written in at `sched_stop`** (-13 if it had one
   caller): HIBER.DRV calls it too (`mov bp, mouse_unhook`, hiber.inc), and
   tools/os88intguide.py anchors `^mouse_unhook:`.
7. **The 22 resident `'.DRV', 0` file names as stem + suffix**: pass 18's
   design item (sys.md 11) still holds.
8. Pass 21's hw and input refusals in these files still hold and were not
   re-proposed.

## WANTS THE OWNER

None. No message, limit, refusal or disk requirement changed.

## WANTS AN ABI BREAK

None. `tools/abi.lock.json`, `apps/os88api.inc`, `drivers/os88drv.inc` and
the C SDK are untouched; OSAPI_DRV_CFG answers as before for every row,
task_spawn's widened `out:` is kernel-internal.

## CROSS-FILE

None found that pays.

## ROWS (named, not run)

| rows | what of this pass they reach |
|---|---|
| `lightpen`, `usbmouse`, `pc1mouse`, `drvmove`, `sndmove`, `megapmmouse`, `vesashut` | drv_unload_x's per-row wait and drv_task_x's tag (4, 5) |
| `joystick`, `joycal`, `zipimg`, `zipfree`, `mpupin`, `regpin`, `netcoexist` | OSAPI_DRV_CFG's blob per row: the stick, the Zip pin, the port pins, the RAM disk (1, 2) |
| `lzdrv`, `lzdrv-nohint`, `hmadrv`, `hmahiber`, `hma286`, `drvclaim` | drv_check and its bss tail on every load (3) |
| `altenter`, `dosaltenter`, `vesagor`, `kbd4f`, `vesafsx`, `dispfsx`, `fsxdisp`, `fsxclip` | fsx_run's restore (6) |
| `thm95`, `dockmodule`, `extdmod`, `cpwide`, `deskdock` | cw_kretf's new address (7) |
| fast tier (`make`): `hotpar`, `drvverb`, `drvmem`, `heapgran`, `api-abi`, `abilock`, `ovlchk`, `stkbalance` | all |
