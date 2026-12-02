# Kernel size pass 23: disk (the kept FAT16 free count, the write path, the Disk window)

The **disk** agent's record. Owned: `disk.inc`, `diskw.inc`, `hiber.inc`,
`drvvol.inc`, `files.inc`. Branch `ksp23-disk`, cut from `a7b4c7b50` (PR
#423, CGA light pen, with main merged). Why: merged with main, #423 put
kern_big's `KERN_SIZE` over its 512-byte rung by 36 bytes (95,232) and
kern_emu over by 21; the owner wants no rung crossed. This agent's share was
>= 20 bytes of kern_big.

No ABI moved: `apps/os88api.inc`, `drivers/os88drv.inc`, the C SDK and
`tools/abi.lock.json` are untouched; no module or driver image changed
(kern_mega's module headers differ by the build stamp alone). No `int 13h`
was added or removed. SPEC.md pins none of the bytes changed (18.4.10.1
names the routines that keep, move and forget the free count; every one
still does exactly that).

## RESULT

`tools/os88rdiff.py kernel a7b4c7b50 .` (with `-D KERN_EMU`, `-D KERN_SMALL`,
`-D KERN_MEGA`). Only `.cold` moved, on every kernel.

| kernel | `.cold` base -> tip | resident delta |
|---|---:|---:|
| **kern_big** | 37,451 -> 37,415 | **-36** |
| kern_emu | 37,292 -> 37,269 | **-23** |
| kern_small | 20,473 -> 20,462 | **-11** |
| kern_mega | 52,649 -> 52,611 | **-38** (`.cold`, above 1MB) |

`tools/kernsize.py` (kern_big): `KERN_SIZE` 95,232, "512 left" in the rung
(was 476). `tests/unit/t_hotpar.py`: kern_big's 23 hot routines at their
measured parity. On kern_small nothing before `dskw_wbody` moved (rdiff's
first run is +0 through it), so `dsk_xfer`, `dsk_runcap` and
`dsk_next_clus_x` are where they were.

## TAKEN

Figures are big / emu / small / mega.

### #421's kept FAT16 free count (DSK_FCC: kern_big and kern_mega only)

1. **`dsk_bpb_bank_zap` forgets the count by `xor ax, ax / mov [dsk_fcvol],
   al / inc ax`** (-2 / 0 / 0 / -2). AX and the flags are banked by its own
   `pushf / push ax`; AH is read by nothing in `dsk_bpb_zap`'s loop. The
   insertion is +4 over the non-FCC `mov al, 1` - even, as #421's +6 was -
   so `dsk_xfer` and the runs behind keep their parity.
2. **`dsk_free_clus_x`'s cache hit is `mov ax, [dsk_fcnt] / je .fsok`**
   (-4 / 0 / 0 / -4). The `mov` writes no flag, so the `cmp` with
   `[dsk_fcvol]` is still what the `je` reads; the walk writes AX before it
   reads it. `.fsok` (the redirected arm's `mov di, ax`, then `.jcounted`'s
   jump to `.counted`) is assembled wherever DSK_FCC is (both are
   `!KERN_SMALL`; DSK_FCC also `!KD_BUILD`, OS88_REDIR `KERN_BIG`). The hit
   pays a `mov` and a near jump more than the `jmp near .counted` it
   replaces - on a path whose alternative is the whole FAT read again.
   Even, so `dsk_next_clus_x` keeps its parity.
3. **`dsk_free_clus_x`'s keep reads the volume through AL**
   (-2 / 0 / 0 / -2): `mov al, [disk_drive] / cmp al, DVOL_MAX / jae /
   cbw / xchg bx, ax` for `mov bl / mov bh, 0 / cmp bl`. Below DVOL_MAX (8)
   `cbw` is BH = 0; `.counted` reloads AX from DI. Same stores, same
   refusals. (Items 1-3 sum to -8 before `dsk_next_clus_x`: even.)
4. **`dskw_setfat` moves the count with one `adc [dsk_fcnt], ax`**
   (-3 / 0 / 0 / -3), for `adc ax, 0 / add [dsk_fcnt], ax`: fcnt + (-old
   free) + (new free, the CF of `cmp si, 1`). AX is still spent (`.dirty`
   reloads it). Per FAT16 entry written on the kept volume, faster.

### The write path (diskw.inc)

5. **`dws_hlose` stores its 0 and 0FFFFh out of AX, banked**
   (-3 / -1 / 0 / -5): `push ax / xor ax, ax / mov [dsk_fcvol], al /
   mov [dws_hd1], ax / dec ax / mov [dws_hd0], ax / mov [dws_hlink], ax
   (/ +2 on kern_mega) / add ... / pop ax`, for five-byte `or`/`and`/`mov`
   immediates. Its contract (clobbers: flags) is kept: `.rbfree`'s caller
   holds the FERR_* in AX across it. The same stores, in a different order
   inside a routine nothing interrupts mid-way into these cells.
   kern_small has no DSKW_WSEQ.
6. **`dskw_last_p` answers in the `jne`'s or the `sbb`'s own ZF**
   (-6 all). `cmp word [dskw_tail], 1 / sbb ax, ax`: AX = 0 and ZF = 1 for
   a partial last sector, -1 and ZF = 0 for none; the `jne` (more clusters)
   already leaves ZF = 0. The old `cmp ax, ax` / `or ax, 1` and a second
   `ret` go. **The header's "CF = 0" goes with them**, and no caller read
   it: the take's `dskw_runadd` starts `jcxz .done` (`.done: clc`, which
   pass 21 kept) or `cmp`, and `.tail`'s `.advance` starts `mov / sub`.
   AX was already a clobber nothing reads. Two calls a cluster, faster.
7. **`dskw_wbody.rbret` is `.out`'s `ret`** (-1 all): `dskw_wdata`'s
   `je dskw_wbody.rbret` reaches it short (4 bytes further back), and
   nothing fell into the second `ret` - `.rollback`'s `jmp` is
   unconditional.

### The Disk window (files.inc)

8. **`fm_onkey_x.selmove`'s view follow has no second test**
   (-6 / -6 / 0 / -6; `KERN_BIG` arm only). `sub ax, [fm_fit] / jle .sbar`
   for `jg .sfol / xor ax, ax / .sfol: or ax, ax / jz .sbar`: both ways
   into `.sfol` (`jl` and the fall from `jle`) carry a non-zero AX, and
   `.sbar` reads no AX and no flag (`cmp byte [di+FS_EDIT]` under FM_MSEL;
   `mov ax, [di+FS_SEL]` without it). The same rows reach `fm_scroll_by`
   with the same AX. An arrow key, a few clocks faster.
9. **`fmv_owner` (kern_big's arm) works in DI alone** (-5 / -5 / 0 / -5):
   `push di / mov bx, MEM_P_MSAVE / mov di, [fm_vinst] / or di, di / jz /
   call ld_slot / pop di / ret`. `ld_slot` reads DI and writes BX, keeping
   AX and CX, so AX needs no bank; one way out. Same BX on both answers,
   flags clobbered as before.
10. **`fm_saycl` and `fm_sayerr` bank CX and load the bound after the join**
    (-4 all): CLO_NERR = FM_NERR = 11, asserted beside them with `%error`.
    `fm_saycl` is `push bx / mov bx, fm_clotab / jmp short fm_sayerr.tab`;
    `fm_sayerr.tab` (a local, so t_stkbalance walks it from both entries) is now `push cx / mov cx, FM_NERR / call ct_toast_say /
    pop cx / pop bx / ret`. DISKOPS.DRV's `CLO_KCALL fm_saycl` enters at the
    same label with the same contract (BX, CX preserved).

## REFUSED / NOT TAKEN

* **`[dsk_fcvol]` as the volume with 0FFh = "none", in `.text`** (about -2
  big and mega): drops the `inc` at the two readers and the keep, but the
  zap and `hbm_wake` then need a non-zero store (+1 resident, +2 in
  HIBER's image), the byte moves from `.bss` to `.text` (an odd `.text`
  shift ahead of `ui_task` and the other `.text` hot routines, so a pad),
  and #421 chose `.bss` on purpose for kern_mega's image rung. Not worth it.
* **Dropping `dsk_free_clus_x`'s `cmp al, DVOL_MAX`** (-4): a mounted FAT16
  volume's `[disk_drive]` is a row index, but `dsk_bpb_bank` guards the same
  index and nothing here proves every writer of `[disk_drive]` in range.
* **Moving `dws_hlose`'s forget into `dws_hload` alone** (`.rbfree`'s caller
  forgets through `dskw_refat` anyway): -1 against item 5's -3.
* **`dskw_refat`'s `mov byte [dsk_fcvol], 0` from a register**: its
  contract is every register AND flag preserved (`dskw_fatclean`'s CF
  comes back as sent).
* **The `OS88_ZIP` parity `nop` after `dsk_vol_rmv`'s caller (disk.inc
  ~3479)**: removable only with another odd byte between it and
  `dsk_next_clus_x`; none was found (disk_mount_x and `.fail` were read).
* **`dsk_fdd_retire`'s three row stores out of AL** (-6) and the
  `mov bh, al / mov al, bh` in `dsk_fdd_probe` (-2): both are `.ovl`, the
  boot overlay, not resident.
* **The FAT32 arms' `clc / jmp short` exits** (`dskw_norm`/`dskw_tolo`,
  `dsk_fpl_door`, the FAT32 window, `dskw_alloc32`): kern_mega only, in
  `.cold` above 1MB, and not this pass's problem; left for a mega pass.
* `hiber.inc`'s resident half (`hb_ok_x`, `hb_pick_x`, `hbf_*`,
  `drv_suspend_x`) and `drvvol.inc` were read; nothing found that is net
  smaller. `hbm_wake` is HIBER.DRV's image, not resident.

## WANTS THE OWNER

None.

## ROWS (named, not run: soak waits for the end of the pass)

* The kept count (1-5): `zipfree` (its own row, on MartyPC's
  os8088_xt_vga_zip0), `hddcp`, `fcproom`, `cpnameshdd`, `kdhdd`.
* The write path (5-7): `wseq`, `wseqheld`, `wsequnclosed`, `wseqinter`,
  `wseqdeleted`, `wseqcut`, `wseqioerr`, `wseqfull`, `dskwstage`
  (it breakpoints `dskw_xclus.stg` by name: unchanged), `dirwsize`,
  `appdata`, `diskmut`, `fcpcopy`, `fcpsmall`, `stiknotesmall`.
* The Disk window (8-10): `fmarrows` (arrows and PgUp/PgDn moving a
  selection and the view following), `fcproom`, `diskclone` (a clone
  refusal says through `fm_saycl`), `diskmut` (`fm_sayerr`'s verdicts).

Host checks run: `tests/unit/t_hotpar.py`, `t_api_abi`, `t_asmrules`,
`t_assocpage`, `t_btnrules`, `t_dosbss`, `t_dirwsize`, `t_kdfar`,
`t_kernmods`, `t_lzfmt`, `t_pgrank`, `t_stkbalance`. `t_buildmatrix` is the
coordinator's (it builds every knob tree and clobbers under a concurrent
make).
