# msp3 / shdiskw - the disk WRITE path, the loader, the Disk windows, the copy engine, the file dialog, associations

kern_mega size pass 3 (BRIEF.md). Owned: `kernel/diskw.inc` (outside
`.modf`), `diskmut.inc` (outside `.modl`), `loader.inc`, `files.inc`,
`assoc.inc`, `dskwin.inc`, `filecp.inc` (outside `.modp`), `fdlg.inc`
(outside `.modd`). Branch `msp3-shdiskw`, base `33356f648`, three code
commits (`7bf27b824`, `e504c7a6a`, `6ba3c861b`) and this note.

Every figure is ASSEMBLED: `tools/os88rdiff.py kernel 33356f648 .` per
kernel (equal build number), `/tmp/msp3/secs.py` on each map,
`tools/kernsize.py --build build/megak --json`, `/tmp/msp3/mods.py`.

## BASE AND TIP

### kern_mega

| section | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,219 | 45,231 | **0** at equal build number (rdiff; the 12 is the build-number artefact every untouched worktree's map shows - 45,231 at 407) |
| `.bss` | 5,217 | 5,213 | **-4** |
| `.cold` | 52,576 | 52,071 | **-505** |
| `.lowbss` | 5,602 | 5,602 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.mega` (+scratch) | 24,848 (+1,510) | 24,848 (+1,510) | 0 |
| **resident** | **133,798** | **133,301** (133,289 at the base's build number) | **-509** |
| `.boot2` / `.boot3` / `.ovl` | 3,156 / 6,689 / 3,274 | same | 0 |
| `KERN_SIZE` | 141,312 | 140,800 | -512 (one rung) |
| footprint after the switch (`mres`) | 61,952 | 61,952 | 0 (`.cold` goes above 1MB) |

`.cold` by file (rdiff, routine by routine, new and gone included):
diskw.inc -359, filecp.inc -51, files.inc -42, assoc.inc -21, loader.inc
-16, fdlg.inc -16. `.bss`: diskw.inc -4 (`dskw_fch`, `dws_cwdh`).

**Module images: every one byte-identical** (FORMAT.DRV 3,470, DISKOPS.DRV
12,107 and the other twelve; kern_small's FILECP.DRV 1,874 and FDLG.DRV
1,523 too). The PACKED files move by a byte or two as kernel addresses
they carry move (DISKOPS 10,025 -> 10,027, EXTD 2,413 -> 2,414, FSCHECK
5,237 -> 5,236, STIKMENU 3,722 -> 3,721; disk only, nothing resident).

### The other kernels (rdiff at equal build number)

| kernel | `.cold` | everything else |
|---|---:|---|
| kern_big | 37,376 -> 37,371 (**-5**) | identical |
| kern_emu | 37,240 -> 37,235 (**-5**) | identical |
| kern_small | 20,477 -> 20,472 (**-5**) | identical, modules too |

The -5 is the shared non-FAT32 arms: `dskw_rbody`'s paragraph sum -2,
`dskw_wbody` -1, `dskw_read_at_x` -1, `ld_take` -1 (`CLU_ST` out of AX).
It leaves the `.cold` tail from `dskw_flushrun` on at an ODD shift
(-1/-3/-5) on kern_big, kern_emu and kern_small. `hotpar` passes (it
gates the listed hot routines, and none of them is in that tail); the
coordinator may want to know the tail is odd if another agent's -1 lands
behind it.

## TAKEN

kern_mega unless said. Cycles are 8088 estimates (PERFORMANCE.md Part 2);
**no int 13h call is added or removed on any path**, and no decision about
whether one is made moved.

**Commit 1 (`7bf27b824`, .cold -326, .bss -4; big/emu/small .cold -3)**
* `dskw_wsel` / `dskw_lsel`: DSKW_LD / DSKW_WSEG's 26-byte inline body at
  seven diskw.inc sites becomes one routine (+21) and a 3-byte call per
  site. Cost: a near call/ret per staged sector on kern_mega (~26 cycles
  against a sector's int 13h share). `dskw_hiseg` takes ES itself and
  keeps every register.
* `dskw_wone` / `dskw_rone` -45 each, `dskw_wabody` -85 (with
  `dskw_firstdx` +13 shared by its two arms), `dskw_czexp` -33,
  `dskw_flushrun` -25, `dskw_rbody` -18 (high-size arm), `dskw_runmax` -9
  (its high arm's clamp was dead: `dskw_hileft` already bounds it),
  `dskw_alloc32` -23, `dskw_free_chain` -24 (count in BX:CX, `dskw_fch`
  gone: .bss -2, and faster - no memory counter), `dskw_flush_x` -2,
  `dskw_dirgrow` -8, `dskw_dotents` -2, `dskw_read_at_x` -3,
  `dws_commit` -12 (`dws_cwdh` gone: .bss -2), `dwr_seed32` / `dwr_hot32`
  -9 each with `dwr_shset` +13 shared, `dskw_commit` -18.
* CLU_HI0 after a register just zeroed is `mov [dsk_ch], reg` (files,
  filecp, assoc, fdlg, diskw sites).
* `ld_unreserve`'s high arm, `ld_take`'s FAT32 cluster check (`xchg`
  round `dskw_clok`, which keeps AX) and `.clusok`'s store through AX
  (`CLU_ST`, the shared -1 on every kernel).

**Commit 2 (`e504c7a6a`, .cold -148; big/emu/small .cold -2)**
* filecp: `fcp_door`'s far/near folder forms (-12), `fcp_run2`'s
  self-check walk (-10), the four `fcp_go*` doors through one BX-pointer
  tail (`fcp_gos` gone; net -15), `fcp_claim` -4, and push/pop memory
  pairs through a dead AX or CX in `fcp_run`, `fcp_mksub`, `fcp_scan`,
  `fcp_relink`.
* files: `fm_kinit_x`, `files_open_x`, `files_open_drive_x`, `fm_seed`,
  `fm_mount`, `fm_dgdrop`, `fmv_load` (-7), `fm_c_root`: the high word
  moved through a dead register (-2..-3 each). `fm_measure`'s FAT32 free
  KB by doubling on `[dsk_spc]`'s bits (a validated power of two, <=64)
  instead of two `mul`s: -3, and FASTER (at most six shift pairs, ~16
  cycles each, against two 16-bit `mul`s at 118-133 each).
* fdlg: `fdlg_home_dir` -1, `fdlg_reap_x` -10, `fdlg_open_x` -5.
* assoc: `assoc_try_ix`, `assoc_tryfold`, `assoc_tryvol`, `assoc_tryext`,
  `assoc_locate`, `assoc_run_x`, `assoc_back`: -21 together.
* loader: `ld_hifree` (+19) is `ld_unreserve`'s and the re-home's one
  high-region free (`ld_unreserve` -17, `ld_start` -13); `ld_hisi`'s dead
  push/pop round `mem_free_x` (which clobbers nothing but flags) -2.
* diskw: `dwf_dskw_vstat`'s FAT32 scaling -6 (the clamp by `neg`/`sbb`),
  `dskw_hisubb` (+22) shared by `dskw_hisub` (-17) and `dskw_subsrc`
  (-13), `dskw_tolo` -2, `dskw_offdiv` (+19) for `dskw_wabody`'s two
  divisions, `dskw_setfat`'s FAT32 entry by xor-masking -16 (its dirty
  mark now on one path: one extra `dskw_dirty` call per FAT32 link,
  ~80 cycles, idempotent, no disk access - it marks, the flush writes).
* every kernel: `dskw_rbody`'s paragraph sum - DX is under 10h there, so
  `shl dl, cl` / `or ah, dl` replaces `mov cl, 12` / `shl dx, cl` /
  `or ax, dx` (-2, and faster by the 12-place shift's 4 cycles a bit).

**Commit 3 (`6ba3c861b`, .cold -31; other kernels identical)**
* `fm_settitle`, `fm_fmt_home`, `fm_c_up`: FS_CWD_TST's push/pop through
  a register the routine banks or never reads, -4 each.
* `fm_szfig_kb` (17) folded into `fm_szfig_k` behind CF: the KB entry
  sets CF and joins after the bytes entry's `clc`; `push`, `mov cx`,
  `inc dx`, `dec dx` keep CF, and `jnc` after `mov cl, 'K'-2` splits the
  arms. Net -5. SPEC.md 19.12.7 now names "fm_szfig_free's KB arm of
  fm_szfig_k". One `clc` (2 cycles) on the bytes path.
* `fcp_room`'s FAT32 goal: `neg dl` / `sbb dx, dx` / `or ax, dx` for the
  branch and `mov ax, 0FFFFh` (-1; DX is documented clobbered).
* `dskw_czexp`'s `.czhz`: the two hz words zeroed through AX (-6).
* `dskw_hinext` falls into `dskw_wsel` (moved after it): -7 (its `ret`
  and both callers' `call dskw_wsel`). `dskw_wsel`'s `cmp` with 0 leaves
  CF = 0 and `mega_kaimf` keeps FLAGS, so the callers' `jc` reads the
  same; the CF = 1 exit is a `jc` to a `ret`; the CX = 0 exit still loads
  AX for the caller's `mov ds/es, ax`. Faster by a call/ret per straddled
  sector.

**Equivalence**, proven by reading, rests on these contracts: `dsk_farok`
keeps every register; `mem_free_x` clobbers only flags;
`mega_pkghifree` and `mega_kaimf` clobber nothing (FLAGS kept);
`mem_ishidx` DX in, CF = 0 a pool selector; `dskw_hzwalk` does not read AX
on entry; `dskw_dirty` is idempotent; `dskw_div32` returns AX = CX =
quotient low, `[dskw_skh]` high, DX remainder; KENT frames bank AX..DI.
`tools/stkbalance.py` on all six touched files at base and tip: the same
findings (line numbers aside).

**286 instructions (the coordinator's review note)**: none added. The
one `cpu 286` block my code passes near is `dskw_hinext`'s `lsl`, which
is the base's: it is reached only with BX (the rest) non-zero, which
`dskw_hin1` makes only when `[dskw_hi]` is non-zero - a window that is a
protected-mode selector. The CX = 0 exit, taken on an 8086 kern_mega in
real mode, is still the routine's first branch, ahead of the `lsl`.

## REFUSED

* `dskw_commit`'s double time/date load (est. -4): the two loads are not
  proven to see the same clock reading, and folding them could stamp a
  different time or date than the base did - behaviour is held
  byte-identical, so not taken.
* `ld_hisi`: `xchg [ld_base], ax` (-1) changes the order of the store
  and the conventional free, which the slot walk would then see in a
  different state - not proven safe, and not worth one byte.
* `dskw_dotents`: unconditional high-word stores (-4) would write a stale
  `[dsk_ch]` into FstClusHI on a FAT16 dot entry on one path.
* `fcp_relink`'s `..` FstClusHI write on FAT16 (-3): could change byte 20
  of a FAT16 entry that is not 0 on a foreign disk.
* `fcp_selfh` held in SI (-6): a redirected volume's door clobbers SI.
* `dskw_alloc`'s `je dskw_alloc32` (-1): out of short reach.
* `fmv_here` reorder (-1): AH out of it could change for callers that
  read AX whole.
* `fm_pthseed`'s FS_CWD_TST through AX (-4): AX's contract to its callers
  is not written down; not taken without it.
* `mega_hz*`'s SS prefixes in diskw (~25): the words must stay in
  `.lowbss` for mega.inc's decoder, which owns them.

## DEFERRED (pass 4's list; generous)

* `CLU_LD` emitting `mov ax, [%1+2]` / `mov [dsk_ch], ax` / `mov ax, [%1]`
  instead of `mov ax, [%1]` / `push [%1+2]` / `pop [dsk_ch]`: -2 a direct
  site, 30 sites (19 in my files), **~-55** (clu.inc is shdisk's - see
  CROSS-FILE).
* `FS_CWD_LD` with %1 = ax reordered the same way: -1 a site, ~8 sites.
* My `CLU_TAX` sites onto shdisk's `CLU_TAXC` / `dsk_cltax` once both
  are merged: **-6 a site**, ~6 sites in diskw/files/filecp (~-36).
* `dskw_wabody` / `dskw_rbody`'s FAT32 size arms share one dword
  compare-and-clamp: est. -20.
* `dwr_seed32` / `dwr_hot32` folded further (their FLG byte differs, so a
  parameter byte): est. -15.
* `fcp_*`'s six remaining `push [x+2]` / `pop [dsk_ch]` pairs where AX is
  live: only by banking AX first, est. -6.
* assoc's `assoc_cluh` (32 `.text`) and `asc_reloc` (11 `.text`) - shmem
  territory if the claim model changes, est. -20.
* `files.inc`'s three FAT32 path-seed copies (`fm_pthseed`, `fm_seed`,
  `files_open_x`): one helper, est. -12, once `fm_pthseed`'s AX contract
  is written.

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

* **shdisk** (`kernel/clu.inc`): `CLU_LD` through AX (above), ~-55 on
  kern_mega `.cold`/`.text`, big/small unchanged (the macro is
  FAT32-only). `FS_CWD_LD %1=ax` reorder, ~-8.
* **shdisk** (`CLU_TAXC` / `dsk_cltax`): my CLU_TAX sites convert after
  the merge, ~-36.
* **coordinator**: kern_big/emu/small `.cold` tail at an odd shift (-5)
  from `dskw_flushrun` on; `hotpar` passes.

## ROWS TO RUN (named, not run)

* FAT32 and huge: `fat32`, `fat32big`, `megahuge`, `megahpk`, `megagbpk`,
  `megacz`, `megacurdisk`, `megahddtick`, `megapxhuge`, `megapxhugez`,
  `x3huge`, `os88huge`, `brhuge`, `audhuge`, `waverackhuge`, `megabrdg`,
  `megabrdg86`, `megapaint`, `megasheet`, `chuge-mega`, `chuge-big`,
  `megarehome`, `megahigh`, `megapkg`, `megainst`, `megadosroom`,
  `megasweep`.
* loader: `pkgrun`, `pkgbig`, `rehome`, `rehomemove`, `rehomemove360`,
  `rehomeabort`, `ldcost`, `lzload`, `lzload-lz4`.
* copy engine: `fcpapi`, `fcpcopy`, `fcpsmall`, `fcproom`, `hddcp`.
* file dialog: `fdlggrey`, `fdlgsmall`, `fdlgdrop`, `fdlgup`,
  `fdlgchoose`, `fdlgchsmall`.
* associations: `assocpage`, `assocwake`, `assocopen`, `assocstale`,
  `assocfind`, `assocflush`, `assocvol`, `assocsweep`, `instassoc`.
* Disk windows and the write path: `dirwsize`, `dirwshed`, `bigvol`,
  `appdata`, `diskmut`, `imgswap`, `dosfull`, `dosdir`, `wseq`,
  `wseqheld`, `wsequnclosed`, `wseqinter`, `wseqdeleted`, `wseqcut`,
  `wseqioerr`, `wseqfull`; `hotpar`, `stkbalance`, `small128`.
* kern_mega ports: `mega-fcpapi`, `mega-fcpcopy`, `mega-diskclone`,
  `mega-fdlgchoose`, `mega-fdlggrey`, `mega-assocopen`, `mega-assocwake`,
  `mega-assocfind`, `mega-assocflush`, `mega-assocvol`, `mega-bigvol`,
  `mega-hddcp`, `mega-wseqfull`, `mega-wseqcut`, `mega-wseqioerr`,
  `mega-pkgrun`, `mega-pkgbig`, `mega-lzload`, `mega-lzfile`,
  `mega-rehome`, `mega-rehomemove`, `mega-dosfull`, `mega-dosdir`,
  `mega-imgswap`.

The status line's KB figure (`fm_szfig_k`'s KB arm) is the one
user-visible string this pass re-routed: `bigvol` / `mega-bigvol` read
the status line (FAT32's KB arm itself wants a FAT32 volume's Disk
window - `fat32big`).

## DEFECTS FOUND

None. (`dskw_runmax`'s high-arm clamp was dead code, not a defect:
`dskw_hileft` already bounds the run.)
