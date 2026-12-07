# Size pass vsp1: k-disk (the resident disk code)

Branch `vsp1-k-disk`, cut from the brief's commit `15e31dc81` (base tree
`5a9028e81`). Files: `disk.inc`, `diskw.inc` outside `.modf`, `diskmut.inc`
outside `.modl`, `drvvol.inc`, `lz.inc`, `files.inc`, `filecp.inc`, `fdlg.inc`
outside `.modd`, `assoc.inc`, `clu.inc`. Every figure is ASSEMBLED:
`tools/os88rdiff.py kernel HEAD . [-D KERN_SMALL|KERN_MEGA|KERN_EMU]` at one
build number, and `/home/user/vc-logs/vsp1/secs.py` after `make`, `make small`
and `make mega`.

The VESA/MCGA work added nothing in these files (`rdiff-big.txt`,
`rdiff-mega.txt`: two `equ`s that moved, `dmo_rt_byclus` and
`api_fdlg_open`), so this is the OFFSET half of the brief only.

## BASE AND TIP

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_big | `.cold` | 37,396 | 37,387 | **-9** |
| kern_big | `.bss` | 5,006 | 5,004 | **-2** |
| kern_small | `.cold` | 20,464 | 20,452 | **-12** |
| kern_small | `.bss` | 2,798 | 2,795 | **-3** |
| kern_mega | `.cold` | 50,198 | 50,180 | **-18** |
| kern_mega | `.bss` | 5,229 | 5,227 | **-2** |
| kern_emu (rdiff) | `.cold` / `.bss` | 37,260 / 4,974 | 37,251 / 4,972 | -9 / -2 |

Every other section on every kernel is byte-identical (`.text`, `.vga`,
`.lowbss`, `.ovl`, the boot sections, every module image: `os88rdiff` shows
no `.mod*` line). `KERN_SIZE` is unchanged on all of them (95,744 / 56,832 /
135,680), kern_mega's footprint 61,952: no rung crossed, and per the banner
that is not the point. `os88megaseg` reads 3,394, the base's figure (this
work touches no kern_mega segment byte; the 12 over is k-vid's item).

**Hot parity**: every pinned routine is at an EVEN shift on all four
kernels - kern_big `lz_lz4`/`lz_lzb`/`dsk_xfer`/`dsk_runcap` -2 and
`dsk_next_clus_x` -4; kern_small `dsk_xfer`/`dsk_runcap` 0 and
`dsk_next_clus_x` -8; kern_mega -4 / -4 / -6; kern_emu as kern_big. No pad
was added: the items were chosen so the odd ones pair up ahead of each hot
routine (assoc's two ahead of the lz/disk run on kern_big; `dsk_fat_window`
and `dsk_fatw_home` between `dsk_runcap` and `dsk_next_clus_x` on both).
`hotpar` passes (`make`'s fast tier: 59 passed, 0 failed).

## TAKEN (one commit, `36143dad5`)

| item | file | kern_big | kern_small | kern_mega | how |
|---|---|---:|---:|---:|---|
| `fm_ch` deleted | files.inc | -1 `.cold`, -2 `.bss` | -1, -2 | -1, -2 | a layout word `fm_layout` stored and NOTHING read (no kernel, module, tool or test names it, no block copy spans it). The `xchg` pair that stored `fm_rgt` after it now brackets that one store; the order `%if` is re-pinned without it |
| `[dsk_vkind]` only where it is read | disk.inc | 0 | -6 `.cold`, -1 `.bss` | 0 | read only under `OS88_DRIVERS` and `OS88_REDIR`, neither of which kern_small defines; its two stores in `disk_mount_x` and the cell now assemble under `DSK_VKIND` (defined from those two), so a future reader that forgets the gate fails to ASSEMBLE rather than reading an unwritten byte. `mov al, [bx+DV_KIND]` stays: the floppy test reads AL |
| `dsk_fat_window` 0FFFFh test | disk.inc | -1 | -1 | -1 | `cmp ax, 0xFFFF / je` -> `inc ax / jz / dec ax`; `.load` reloads AX from DX. On the per-cluster path (`dsk_fat_ofs_x` calls it): 2 bytes / ~6 clocks against 3 bytes / 4 clocks, so on the 8088's fetch floor (4.34 x bytes) 8.7 against 13 - **no slower**, and it is not a pinned routine |
| `dskw_flush_x` two 0FFFFh tests | diskw.inc | -2 | -2 | -2 | the same, on `[dsk_fatd0]` and `[dsk_fatw0]`: `.done` and `.stale` load AX themselves and read no BX; the kern_mega arm after them sees AX and BX restored |
| `dsk_fatw_home`'s 0xFFFF store as `or` | disk.inc | -1 | -1 | -1 | its flags are nobody's: `dsk_fatw_drop`'s next instruction is a `cmp`, and the fall-through from `dsk_fatw_demote` returns to `mem_pg_forget`, which ends in `popf`. `or` leaves IF alone (it runs inside `mem_shed_one`'s cli) |
| `dskw_sync_x`'s `[disk_nfiles]` | diskw.inc | -1 | 0 | -1 | kern_small's `and word [..], 0` on every kernel: the flags it leaves (ZF 1, CF 0) are the `cmp` above's, which is what the comment already argued for kern_small |
| `assoc_tryvol` tail call | assoc.inc | -1 | - | -1 | `call assoc_tryfold / .out: ret` -> `jmp short assoc_tryfold` (86 bytes back); `.out` stays for the `jnc`/`jb` above it |
| `assoc_locate`'s NUL from CH | assoc.inc | -1 | - | -1 | the stem loop counts CX down from 8 and leaves at 0..8, so CH is 0 out of it: `mov [di+4], ch` for `mov byte [di+4], 0` |
| `fm_fmt_go` tail call | files.inc | -1 | -1 | -1 | `.bad: call fm_sayerr / .no: ret` -> `jmp fm_sayerr` (124 bytes on: short on all three) |
| `lz_dbump`'s 0FFFFh test | lz.inc | - | - | -1 | kern_mega's arm: `inc ax / jz .stay / add ax, 0x1000 - 1` (`.stay` reads no AX). Once per 64KB crossing, not per byte |
| `dkf_dsk_chdir16`'s refusal | disk.inc | - | - | -1 | `inc ax / jz dsk_no16 / dec ax`: `dsk_no16` writes AX itself |
| `fcp_door`'s 0FFFFh rule | filecp.inc | - | - | -2 | `inc dx / jz .bad / dec dx`, the same for CX: `.bad` leaves through `fcp_x5`, which pops DX and CX |
| FAT32 window clamp's `+1` | disk.inc | - | - | -4 | `add si, 1 / adc di, 0` under `cmp si, 0xFFFF / jne` is exactly `inc si / inc di` (SI becomes 0, the carry is DI's +1); `.rd` writes every flag it reads |

**No change adds an int 13h call, a disk transfer or a reflected interrupt**:
none of the changed instructions is a call, and every branch target is the
one it was. `dsk_fat_window` and `dskw_flush_x` decide exactly as before
(the same compare, spelt `inc`/`dec`).

Gates run on this commit: `nice make -j1` (all images, doc gates, fast
tier incl. `hotpar`, `stkbalance`, `ovlchk`, `asmrules`), `make small`,
`make mega` (red only at `os88megaseg`'s 3,394, the base's reading).
`make emu` stops at `CPWIDE.DRV is over MOD_MAX_KB` - the base's own state
(BRIEF 0.1: "kern_emu could not measure"), in m-cpw's module and not reached
by this work; kern_emu was measured by `os88rdiff -D KERN_EMU` instead.

## REFUSED

* **`dsk_vol_row_x`'s free-row refusal as `cmc`** (-2 every kernel, and
  faster): the flags would be identical, but the refusal would no longer
  leave BX = 0, and `dsk_vol_rmv`'s `.gone` reads exactly that (`dec bx`
  for BL = 0FFh). Behaviour; not taken.
* **`dskf_dsk_goto16`'s 0FFFFh test by `inc bx`** (-1 kern_mega): the
  refusal would hand back BX = 0 where it handed 0FFFFh, through a door.
* **`lz_lz4` / `lz_lzb`'s shared match copy** (a 15-byte run, the same 11
  instructions in both): KHP_LZ's per-match path; a shared body costs a
  call/ret or a jump pair per MATCH. The speed rule.
* **`dsk_ent_zero` by byte with CH = 0** (-3, CH is 0 for the whole loop):
  twice the iterations, ~+24 clocks a word, 16 words per listing entry -
  ksp21 refused `and word [di], 0` at +11 a word for the same reason.
* **`fm_onkey_x`'s editor copy of `.redraw`/`.out`** (6 bytes, also in the
  routine 179 bytes on): its own comment prices the relaxed jumps; a near
  `jmp` saves 3 and the four relaxed jumps into it would cost more.
* **`dsk_vol_slot_x`'s x16 as `xchg ax, bx / mov ah, 16 / mul ah / xchg`**
  (-2): ~+45 clocks on every volume lookup, `dsk_xfer`'s included.
* The `cmp word [mem], 0FFFFh` sites (5 bytes) have no register-free shorter
  form; the `mov word [mem], 0`/`0FFFFh` sites left in these files keep CF
  on purpose (each says so) or are `.lowbss` words mega.inc owns.

## DEFERRED (estimates, labelled - the next pass's list)

1. **Single-caller routines on kern_small only** (`ico_find` 8, `ico_put`
   19, `ico_body` 24, `dsk_icopass` 16, `drv_vol_bank`/`drv_vol_back`,
   `dsk_up_open` 44, `dsk_fatw_park` 36): ~-4 each written in at the call,
   but each has a second caller on kern_big, so it is an `%ifdef` per site;
   est. -20 kern_small, needs `stkbalance` read per routine.
2. **`dws_hload`** (6 bytes, one caller, disk.inc 6505): written in, -1.
3. **`disk_mount_x`'s kern_small selection sort** (`.sd_*`): the swap is a
   byte loop over 22 bytes; the word form kern_big's shell sort uses is
   larger as written - a `cmpsb`-free compare and a word swap together may
   net ~-4; not measured.
4. **`assoc.inc`'s zero-filled `.text` tables** (stems 80, glyphs 88, ext
   padding, `assoc_clus` 32 bytes of `dw 0`): progbits zeros. A move to
   `.bss` is a section move (0 resident) but would shrink `kernel.sys` on
   disk; lz4 already packs runs of zero, so measure the packed file first.
5. **kern_mega**: msp3's shdisk/shdiskw DEFERRED lists stand untouched
   (`dsk_runcap`'s 32-bit tests ~-8 hot, `dskw_wabody`/`dskw_rbody` dword
   clamp ~-20, `dwr_seed32`/`dwr_hot32` ~-15, the three FAT32 path seeds
   ~-12, `CLU_LD` through AX ~-55 in clu.inc, `dsk_goto`'s FAT32 arm -4).
   The FAT32 window's `.st` arm (`cmp si, 0FFFFh / jne / dec si`) beside
   this pass's `.clamp` change might fold into it, ~-3.
6. **A mechanical `inc/jz/dec` sweep beyond these files**: every
   `cmp reg16, 0FFFFh / je|jne` where the register is restored or dead at
   the target is -1. This pass found 7 in its own files; the rest of the
   kernel was not swept (CROSS-FILE).

## WANTS THE OWNER

None. Nothing user-visible changed.

## WANTS AN ABI BREAK

None found in these files.

## CROSS-FILE

* **k-vid** (`vidsel.inc:542`): `jmp vid_blank_kind` assembles as `EB 00`
  - a jump to the next instruction, 2 bytes - on kern_big (listing line
  `542 00000722 EB00`). Check which section and whether every build has
  the target next; -2 where it does.
* **all `k-*`**: the `inc reg / jz / dec reg` spelling of `cmp reg, 0FFFFh
  / je` is -1 wherever the register is dead or restored at the target and
  the path is not pinned (DEFERRED 6).
* **m-desk** (`diskmut.inc`'s `.modl`, DISKOPS.DRV): `dmo_rtbody` and
  `dmo_rmbody_n83` / `dmo_mkbody` repeat `call COLD_SEG:wm_cbd` tails (6-9
  bytes each) that one shared tail might serve.
* **coordinator**: this branch's `.cold` cut is ODD past `assoc_locate` and
  again past `dsk_fat_window` on kern_big; merged with another branch's
  `.cold` bytes ahead of `lz.inc`/`disk.inc`, the hot parity is the
  merge's to re-check (`t_hotpar`, `os88rdiff --hot`).

## ROWS TO RUN (named, not run)

The mount and FAT window (`dsk_fat_window`, `dsk_fatw_home`,
`dskw_flush_x`): `fatwpin`, `dirwsize`, `bigvol`, `bigsave`, `stikswap`,
`small128`, `lzship`, `hotpar`; kern_small's mount without `dsk_vkind`:
`small128`, `dispclose-small`; the Disk window layout (`fm_layout`) and the
format refusal toast (`fm_fmt_go`): `fmarrows`, `fmbtn`, `fmcommit`,
`fmrefuse`, `fmthumb`, `fmtlow`, `fmtpair`, `fmtreach`, `dispfit`;
associations (`assoc_tryvol`, `assoc_locate`): `assocfind`, `assocopen`,
`assocvol`, `assocsweep`, `assocstale`, `assocglyph`; the copy door
(kern_mega `fcp_door`) and `dskw_sync_x`: `fcpapi`, `fcpcopy`; kern_mega's
lz and FAT32 arms: `megahuge`, `fat32`, `fat32big`, `megacurdisk`. Their
86Box twins in `tests/box86port.txt` where registered.

## DEFECTS FOUND

None in the shipped code. `make emu` fails at the base on CPWIDE.DRV's size
(`MOD_MAX_KB`), m-cpw's - recorded, not caused here.
