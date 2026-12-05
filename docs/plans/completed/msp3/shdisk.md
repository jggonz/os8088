# kern_mega size pass 3: shdisk (disk.inc, drvvol.inc, lz.inc, lzfilt.inc, clu.inc, fsck.inc's resident part)

Branch `msp3-shdisk`, cut from the brief's commit `1246e1a31` (base tree
`33356f648`). Every figure below is ASSEMBLED: `tools/os88rdiff.py kernel
33356f648 . [-D KERN_MEGA|-D KERN_SMALL|-D KERN_EMU]` at one build number,
`tools/kernsize.py --json`, `/tmp/msp3/secs.py`, `/tmp/msp3/mods.py`.

## BASE AND TIP

The headline the brief named - **disk.inc's kern_mega `.cold` is +2,400 over
kern_big** - is FAT32 (`OS88_FAT32` is defined only on kern_mega, in
`clu.inc`) and the protected-mode bounce. Per routine against kern_big at the
base: `dsk_bpb_check` +368, `dsk_f32_win` 192, `dsk_read_chain_x` +180,
`dsk_free_clus_x` +177, `dsk_fpl_door` 144, `dsk_f32_fsi` 141, `dsk_xfer` +109,
`disk_mount_x` +91, `dsk_rah_wanthi` 70, `dsk_up_x` +64, `dsk_rah_want` +56,
`dsk_find_x` +52, `dsk_dirw_start_x` +64, then a tail of 20-50-byte arms.
None of it is dead; it is two-word cluster arithmetic written as banks
through `[dsk_ch]`, and a second walk beside the first.

| kern_mega section | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,231 | 45,231 | 0 |
| `.bss` | 5,217 | 5,217 | 0 |
| `.lowbss` | 5,602 | 5,602 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.cold` | 52,576 | 52,260 | **-316** |
| `.mega` (+ scratch 1,510) | 24,848 | 24,848 | 0 |
| **resident** (secs.py) | 133,810 | 133,494 | **-316** |

(`.text` reads 45,219 in `/tmp/msp3/base-mega.json` and 45,231 here: that is
the build number's digits, not this work - both sides of `os88rdiff` at one
build number read 45,231.) `KERN_SIZE` 141,312 and `MEGA_RESIDENT`'s rung
61,952 are unchanged: no rung crossed, and per the banner that is not the
point. `os88megaseg` overhead 3,704, within `tests/megaseg.txt`'s 3,763
(untouched).

- **Module images**: 0. No `.mod*` section moved (`os88rdiff`); megak's
  driver images total 116,807 unpacked (`mods.py`).
- **kern_big, kern_small, kern_emu**: byte-identical (`os88rdiff`: 4,674 /
  2,639 / 4,674 routines same, none at an odd shift).
- **kern_dos** (`kerndos/kdos.asm`, which includes `disk.inc`): assembled
  against the base's three files and against the tip's, plain and with
  `-DKD_MEGA -DDOS_MEGA` - byte-identical both ways.
- **Hot parity on kern_mega**: every shift inside `dsk_xfer` is even, and so
  is the shift of `dsk_runcap` (-30), `dsk_next_clus_x` / `dsk_f32_next` /
  `dsk_f32_ent` (-146), `dsk_rah_find` (-176) and `dsk_copy_seg_x` and
  everything behind it (-316). lz is ahead of `dsk_xfer` in `.cold` and does
  not move. The three remaining odd stretches are `dkf_dsk_chdir16 ..
  dsk_dirw_start_x`, `dsk_dest_0 .. dsk_path_x` and `dsk_byclus_x ..
  dsk_up_x`: no hot routine in them.

## TAKEN

Two commits, both kern_mega `.cold` only (every arm is under `OS88_FAT32` /
`KERN_MEGA`). Each changed routine was run against the base on unicorn
(harnesses below) with 0 differences in registers, flags and memory.

### 69353f37b - disk.inc's FAT32 and bounce arms, -301

| routine | base | tip | delta | how |
|---|---:|---:|---:|---|
| `dsk_read_chain_x` | 392 | 298 | -94 | ONE 32-bit walk (SI:[dsk_ch] current, BP:[dsk_rcph] previous, DI:[dsk_rcdh] the run's first) instead of FAT12/16's and FAT32's side by side; a FAT12/16 entry zeroes [dsk_ch], the range test is `dskw_clok`'s. The shared tail is the `DRC_TAIL` macro, placed between the redirected arm and the walk on kern_mega so both reach it short (defined inside the routine, so `t_asmrules` scopes its labels to it) |
| `dsk_bpb_check` | 795 | 747 | -48 | FAT32 recognised in ONE place (FATSz16 = 0, then not a floppy, RootEntCnt 0, FSVer 0) and `.f32` starts at its own rules; rule 10's FATSz16 = 0 refusal is not assembled where FAT32 exists; `.f32` keeps BH = 0 from rule 13 and zeroes RootSecs with `and` |
| `dsk_xfer` | 1,134 | 1,104 | -30 | the PM bounce: `[dsk_bnc_n]` stored once from BP, `.bcp` loads its count into CH, `.unbounce` adds `n*2` to BH from AL; the driver-selector arm (`.drvhi`) calls through a local `.dhcl` that banks the six registers the driver may spend |
| `dsk_free_clus_x` | 450 | 428 | -22 | `.f32`: the batch count and cap without the 32-bit bank, the free test as `and ah,0Fh / or ax,[es:bx]`, the count's high word straight into [dsk_ch] |
| `dsk_dirw_start_x` | 84 | 55 | -29 | the high word in DX, banked, instead of [dsk_ch] banked, rewritten and restored |
| `dsk_dirw_next_x` | 132 | 122 | -10 | `xchg` stores the new link and banks the old one a word at a time |
| `dsk_up_x` | 92 | 75 | -17 | the parent's high word from CZL into [dsk_ch], the root test against [dsk_rclus] in registers, then `dsk_f32_cl0` |
| `dsk_up_open` | 82 | 72 | -10 | the high word copied by push/pop once, on one path |
| `disk_mount_x` | 918 | 904 | -14 | the first FAT window's 32-bit start as `xor ax,ax / cwd`; the cwd's high word decided once; `CLU_TAXC` |
| `dsk_goto` | 122 | 111 | -11 | `dsk_f32_cl0` (cluster 0 is RootClus) |
| `dsk_fpgdata` | 32 | 16 | -16 | one 32-bit compare against [dsk_datalba]:[dsk_datalbh]; `disk_mount_x` zeroes [dsk_datalbh] at the top, `dsk_bpb_check` sets it on FAT32 |
| `dsk_f32_fsi` | 141 | 134 | -7 | the "all four 0FFFFh" test as `repe scasw`, the fill as `rep stosw` |
| `dsk_path_x` | 135 | 129 | -6 | `CLU_TAXC` |
| `dsk_synth_x` | 111 | 107 | -4 | the high word in DX |
| `dsk_vol_add` | 121 | 119 | -2 | both mask bits cleared with one `rol`/`and` word (`%error` if the two bytes stop being adjacent) |
| `dsk_cltax`, `dsk_f32_cl0` | - | 16 | +16 | new: the 32-bit zero test (`CLU_TAXC`, clu.inc) and "zero is RootClus, then `dsk_f32_clok`" |

### 5f0378877 - the volume bracket, -12 (-15 of section: 3 bytes of padding)

| routine | base | tip | delta | how |
|---|---:|---:|---:|---|
| `drv_vol_back` (drvvol.inc) | 56 | 49 | -7 | the folder's high word compared FIRST, while it is in AX for [dsk_ch] (`mov` writes no flag) |
| `drv_vol_bank` (drvvol.inc) | 39 | 36 | -3 | the high word stored under the same compare as the low |
| `dsk_f32_win` | 192 | 190 | -2 | DX is not banked round `dskw_flush_x`, which preserves it |

### Cycles and int 13h

**No change adds an `int 13h` call, a reflected interrupt or a disk
transfer**: every harness above counts the stubbed `disk_read_x` /
`disk_write_x` / `drv_blk_call_x` calls and compares their arguments, and
the counts are identical on every trial.

- `dsk_xfer` (H4 with H1 inside; kern_mega's PM bounce only): `.unbounce`
  is 2 instructions shorter per bounced run; the bounce head stores
  [dsk_bnc_n] once instead of twice. The driver-selector arm (`.drvhi`, a
  block driver's buffer above 1MB) costs a near call and return per run,
  about **+34 clocks on a 286 per run**, against a driver call per run -
  well under 1% of the operation. Real-mode and native transfers do not
  pass through any changed instruction.
- `dsk_read_chain_x` (H4, per file operation), counted on unicorn over a
  200-cluster chain, instructions per cluster base -> tip:
  FAT12/16 contiguous **38.4 -> 37.4**; FAT32 contiguous **49.5 -> 46.5**;
  FAT32 fragmented 125.1 -> 126.2; **FAT12/16 fragmented 88.2 -> 94.2**.
  The last is the one slower case: +6 instructions (~26 bytes, ~+30 clocks
  on a 286) per RUN BREAK, and a run break is by definition one `dsk_xfer`
  call (thousands of clocks even when the cache serves it) plus the
  `dsk_next_clus_x` it already makes per cluster - under 1% of the
  operation, inside the H4 allowance. Transfers: identical in number and
  arguments.
- `dsk_free_clus_x .f32` (per mount on FAT32): fewer instructions per entry
  (the 32-bit bank went); same `dsk_f32_ent` calls.
- `dsk_next_clus_x`, `dsk_runcap`, `dsk_copy_seg_x`, the read-ahead and the
  lz decoders: untouched, and at even shifts.

### The harnesses (`/tmp/msp3/shdisk/h/`, unicorn 2.1.4, not shipped)

`kh.py` loads an `os88rdiff --keep` tree in real mode (`.text` at 1000h,
`.cold` at 2000h, SS at 4000h) and calls a label. `bpb.py`: 6,000 BPBs
(floppy, FAT16, FAT32, mutated) through `dsk_bpb_check`, 1,384 passing, 175
of them FAT32 - 0 differences. `rchain.py`: 1,000 chains, FAT12/16/32, every
spc, contiguous / fragmented / corrupt / looped, transfer failures, 1,566
transfers compared - 0 differences (a planted defect produced 22).
`fclus.py`: 30 FAT32 volumes up to 0x20005 clusters with a failing FAT
sector - 0. `dirw.py`: 500 `dsk_dirw_start_x` states - 0. `dvol.py`: 2,000
`drv_vol_bank` / `drv_vol_back` states with `dsk_goto` stubbed - 0.
`rcycles.py`: the instruction counts above.

## REFUSED

- **`lz_slide` / `lz_back` / `lz_bkaim` as one dispatcher** (three 15-byte
  bodies, ~-12): the far targets (`mega_slidec`, `mega_backf`,
  `mega_bkaimf`) end in `retf`, so a shared near body needs a selector in a
  register the decoder is using, or a `push`ed target the 8086 cannot spell
  without a scratch register. On the huge-read path every byte saved is a
  per-64KB motion's instruction or two more; refused at that price, and it is
  pmsvc's targets anyway (CROSS-FILE 3).
- **`dsk_find_x`'s FAT32 FAR test without the `fattype` compare** (-5):
  [dsk_ent+14] is only written on FAT32, so on FAT12/16 a stale high word
  would mark a near entry FAR. Behaviour, refused.

## DEFERRED (generous estimates; pass 4's list)

1. **`dsk_runcap`, kern_mega's +34** - hot (H1 inside H4); not attempted.
   ~-8 if the 32-bit LBA tests share `dsk_fpgdata`'s new shape; needs a
   cycle count first.
2. **`lz_decomp_big`'s two kern_mega arms (+68)** - `.esok`'s selector test
   and `.nhz`'s huge-read test run once per decode, not per byte: ~-8.
3. **`dsk_bpb_check .f32`** still re-derives what rule 13/14 compute for
   FAT12/16 (the 32-bit count, the RootClus range): ~-12.
4. **`dsk_f32_fsi` / `dsk_farok` / `dsk_vol_add`** all build "1 shl drive"
   with a `cmp cl,8 / jae` fence: one helper, ~-6.
5. **`dsk_f32_win`**: `.ok` and `.bad` each pop DX/AX; one exit ~-3.
6. **`dsk_rah_want` / `dsk_rah_wanthi` / `dsk_bnc_want`** (171 mega-only
   bytes): `.hgone`'s free and `dsk_rah_land` share their claim shape, ~-6.
7. **`dsk_fpl_door` (144)** and **`dsk_here16f`**: the `.here` arm and
   `dsk_here16f` both build "drive + folder, FAR if the high word is not 0"
   through `ct_cw_mem_disp`, ~-8.
8. **`dsk_byclus_x` (+37), `dsk_find_x` (+52), `dsk_up_x`, `dsk_synth_x`**:
   the remaining `[dsk_ch]` banks, ~-4 each.
9. **fsck.inc's resident part**: read, nothing taken; its kern_mega cost is
   small and the shapes it shares with disk.inc are the CROSS-FILE macros.
10. **lzfilt.inc**: 80 lines, nothing kern_mega-specific; nothing found.

## WANTS THE OWNER

None. Nothing user-visible changed; one internal reading changed and is
recorded here rather than hidden: after a FAILED FAT32 `dsk_bpb_check`,
[dsk_datalbh] keeps the value it computed until the next mount's top
zeroes it (it used to be cleared by the FAT32 detection). Nothing reads it
between those two points - `dsk_fpgdata` runs only on a mounted volume, and
every mount passes `disk_mount_x`'s top first.

## WANTS AN ABI BREAK

None found in these files.

## CROSS-FILE

1. **`CLU_TAXC` / `dsk_cltax`** (clu.inc, disk.inc's `.cold`): any `CLU_TAX`
   site in kern_mega's `.cold` becomes 3 bytes instead of 9 (-6 each, -5 for
   the `or` form). Sites: `diskw.inc:4912` (shdiskw), `filecp.inc:707`,
   `files.inc:1734`, `ui.inc:2957`, `cpw_wal.inc:1286` - each owner checks
   the site is `.cold` (a `.text` or module site cannot near-call it:
   `ctrl.inc`, `stikmenu.inc` and `wallmod.inc` are modules).
2. **`FS_CWD_LD` / `FS_CWD_ST`** (clu.inc) move the high word through
   `push`/`pop word [dsk_ch]` (8 bytes a site). Where the site has a free
   register, `mov ax,[..]` / `mov [dsk_ch],ax` is 6. files' owner, ~-2 a site.
3. **pmsvc** (`mega.inc`): a near entry for `mega_slidec` / `mega_backf` /
   `mega_bkaimf` would let lz.inc's three dispatchers become one (~-12 in
   `.text`, REFUSED above until it exists).

## ROWS TO RUN (named, not run)

kern_mega, the changed paths: `fat32`, `fat32big`, `bigvol`, `megahuge`
(the PM bounce and huge read), `megahigh`, `megahiber`, `megarsq`,
`megafdnat`, `megacz`, `megacurdisk`, `megahddtick`, `megacdrom`,
`fsckmega`, `rdmount` (a block driver: `.drvhi`), `imgmount`, `dirwsize`,
`dirwshed`, `hdauto`, `lzship`, `lzship-lzb`, `megapkg`.
The volume bracket (`drv_vol_*`): `stikmenu`, `stikswap`, `stikhiber`.
Their 86Box twins in `tests/box86port.txt` where registered. kern_big /
kern_small / kern_emu are byte-identical and need nothing.

## DEFECTS FOUND

None in the shipped code. One in this branch's own first draft, caught by
the fast tier before commit: `DRC_TAIL`'s labels, defined after another
routine, read as `dsk_up_x.fail1` with no way in to `t_asmrules`; the macro
is now defined inside `dsk_read_chain_x`.
