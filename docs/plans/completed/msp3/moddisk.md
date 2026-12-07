# msp3 agent "moddisk" - DISKOPS, FORMAT, FSCHECK, HIBER, STIKMENU, WALL, DESK

kern_mega size pass 3, branch `msp3-moddisk`, cut from `33356f648`. The row
(BRIEF.md 2): DISKOPS.DRV (`diskops.inc`, `compress.inc`, every `.modl`
hunk), FORMAT.DRV (`ascw.inc`, diskw.inc's `.modf`), FSCHECK.DRV (`.modfs`),
HIBER.DRV (`hiber.inc`, `hbstub.inc`, `hbstage.inc`, `hbmark.inc`, every
`.modh` hunk), STIKMENU.DRV, WALL.DRV, DESK.DRV, and kern_small's FILECP.DRV
and FDLG.DRV.

The whole pass is module images. **No resident byte moved on any kernel.**
The levers, in the order they paid: one 245-byte pad that had outlived its
reason (DESK.DRV), the `[CSEG x]` prefix where no operand needs it, folding
CSDOs into runs by reading kernel words first or writing through an ES that
already names the image, KSEG doors, and ordinary 8086 tightening
(`cs lodsb`, `stosw` chains, shared tails) that shrank kern_big too.

## BASE AND TIP

Both assembled at one moment: base in a scratch worktree of `33356f648`
(build 404), tip in this worktree (build 408). `secs.py` on all four maps;
`os88rdiff` at one build number for the per-section deltas.

**kern_mega**: `.text` 45,231, `.bss` 5,217, `.cold` 52,576, `.mega` 24,848
(+1,510 scratch), `.lowbss` 5,602, `.vgabuf` 336 - **identical base and
tip**. Resident total 133,810 = 133,810. `KERN_SIZE` 141,312 and the
footprint after the switch (`mres`) 61,952, unchanged. `.boot2` reads +1 on
every kernel between the two builds: the build number (404 -> 408), which
`os88rdiff` at one number shows as 0.

Module sections, kern_mega, base -> tip:

| section | module | base | tip | delta |
|---|---|---:|---:|---:|
| `.modl` | DISKOPS.DRV | 12,107 | 11,805 | **-302** |
| `.modh` | HIBER.DRV | 11,632 | 11,403 | **-229** |
| `.modn` | STIKMENU.DRV | 8,390 | 8,147 | **-243** |
| `.modj` | DESK.DRV | 4,719 | 4,479 | **-240** |
| `.modg` | WALL.DRV | 8,047 | 7,949 | **-98** |
| `.modgb` | WALL.DRV scratch | 5,519 | 5,517 | -2 |
| `.modf` | FORMAT.DRV | 3,470 | 3,458 | **-12** |
| `.modfs` | FSCHECK.DRV | 6,239 | 6,239 | 0 |
| | **total** | | | **-1,126** |

Files on the disk (packed, `os88mod`), kern_mega: DISKOPS 10,027 -> 9,976
(-51), HIBER 9,343 -> 9,228 (-115), STIKMENU 3,722 -> 3,647 (-75), WALL
2,395 -> 2,314 (-81), DESK 4,197 -> 4,197 (0: the pad was zeros, which
packed to nothing), FORMAT 3,044 -> 3,045 (**+1**, WANTS THE OWNER 1).

**kern_big and kern_emu** (identical deltas): `.modl` -12, `.modh` -29,
`.modn` -50, `.modg` -98, `.modgb` -2 = **-191**; every resident section
identical. Files: DISKOPS -6/-4, HIBER -8/-10, STIKMENU -20, WALL -78/-78.
**kern_small**: `.modl` -14 (DISKOPS.DRV 7,880 -> 7,866, file -3); every
resident section identical; FILECP.DRV and FDLG.DRV unchanged.

No kernel grows anywhere: every item below is <= 0 on every kernel it
reaches, in every section.

## TAKEN

Bytes are kern_mega / kern_big (= kern_emu) / kern_small, image section.
Four commits: `e41251f8d`, `c243f4067`, `7c72c261b`, and this note.

1. **`[CSEG x]` unprefixed in five files on kern_mega** (`compress.inc`,
   `diskops.inc`, `stikmenu.inc`, `hiber.inc`, `wallmod.inc`): kernel.asm's
   CSEG is `ds:` there, and NASM emits 3Eh for an explicit `ds:` at every
   site, though only a BP-based operand needs it - and none of these files
   has one. Each file overrides CSEG at its head and gives kernel.asm's back
   at its foot. `.modl` -146, `.modn` -96, `.modh` -48 / 0 / 0 (`.modg`'s 8
   fell into WALL's align-16 pad). **Gate**: `tests/unit/t_cswrite.py` now
   refuses a `[CSEG ...bp...]` operand in any file that carries the bare
   `%define CSEG`; broken on purpose with one planted in wallmod.inc (red),
   green without it.
2. **DESK.DRV's library on a paragraph on kern_mega too**: -240 / 0 / -.
   The 512-byte boundary served LIB's first protected-mode arm, an alias
   computed as `(CS & ~7) + offset / 64` (KERN-MEGA-PLAN item 41); item 52's
   `mega_dklibf` replaced it and takes ANY offset (it adds CX to the
   image's base). The real-mode arm adds `offset >> 4` to CS, which wants a
   paragraph. The pad (245 bytes of zeros) went; `.libseg`'s stale comment
   rewritten. The packed file did not move: zeros cost the packer nothing.
   This is the claim while a Sticky App runs.
3. **hbm_dosrun, the DOS handoff's launch block** (`hiber.inc`): the head's
   zero of `hbm_dosheld` moved behind the copy and written through the ES
   the copy already set; step 3c's geometry pairs, the hb_spt pair and the
   volume rows by `movsw`/`stosw` through that ES; CYLRUN and NVOL/BOOTV as
   `[es:]` stores. -80 / -25 / -. **The DOS.O88 name copy** by `cs movsb`
   one byte a turn: -2 / -2.
4. **WALL.DRV**: one register-restoring tail (`wl_pall`) shared by
   `wl_gnd`'s exits; `wl_piece` saves nothing its callers already save;
   the rectangle geometry by `movsw`/`stosb`; `wl_len`'s cell gone
   (`wl_check` keeps the length in DX); the packed-pixel loop without its
   `xor`/shifts/`or`; `.dim`'s range test shortened. -98 image, -2 scratch
   / the same on kern_big / -.
5. **STIKMENU.DRV**: `stm_scan`'s reset and `stm_open`'s pens/polarity
   save through ES = the image (`stosb`/`stosw`), restored by `cs lodsw`;
   `stm_slab` reads the highlight off its own pushed AX (`stm_hi`, a cell
   written at every slab for one read, gone) and stores `stm_bn` by
   `stosw`; `stm_cat` writes its NUL and leaves DI on it, so `stm_count`'s
   own NUL store went; `stm_loop`'s start computes the stay-up byte from
   `[mouse_btn]` first and stores everything in one run (it was a test, a
   branch and a second run); `stm_addsl`, the layout's stride/rowb/w and
   shown/paged/top each one run; the 8.3 entry's volume through the ES the
   copy sets. -243 / -50 / -.
6. **DISKOPS.DRV, compressor and cloner**:
   - `cmz_pack`, `cmz_nextp`, `cmz_sarm`, `cmz_jdisp`, the percentage
     digits: stores folded into single runs. `cmz_probe` (per POSITION):
     three far calls -> one on kern_mega, faster too (one `mega_dsimg`
     round trip instead of three, ~280 cycles a position by msp2's
     ~140-a-call estimate). `cmz_bit` (per BIT): the bit kept in CX across
     `cmz_room`, so both values share one CSDOF and one tail (-14 / -8 /
     -8, and the 1-bit path loses a `jmp`).
   - **KSEGD** (diskops.inc): a near door of the image's own for a segment
     word loaded at three or more sites - `[clo_seg]` (6 sites), `[cmz_b]`
     (5), `[cmz_jwin]` (3), `[cmz_o]` (3) - kern_mega only; elsewhere it is
     KSEG, the same `mov`. -62 / 0 / 0. The door keeps AX, DI and FLAGS as
     KSEG does.
   - **KSEGX**: KSEG with AX dead after it, the helper's call without the
     site's push/pop (msp2/modcsdo DEFERRED 3): five sites, each with the
     instruction that next writes AX named beside it. -10 / 0 / 0.
   - `clo_unmnt`'s two stores one run (a kern_mega arm, ES set first). -6.
   - `clo_cat`, `cmz_cs13`, `cmz_jmsg` by `cs lodsb`/`cs movsb`. -5 / -5 / -6.
   Total `.modl` -302 / -12 / -14.
7. **HIBER.DRV, protected mode's own paths**: `hbm_xres` writes the
   streaming resume's stage cells MR_C..MR_SUM in order by `stosw` and
   `cs movsw` and copies GDTR+IDTR as one run of six words (both asserted
   at hiber.inc's foot); `hbm_xwrite` lays the section head as six words;
   `hbm_xplan`'s run 0 by `movsw`/`stosw`. -71 / 0 / -. `hbm_sweep`'s two
   resets one run (-7). `hbm_tty`, `hbm_stage` by `cs lodsb` (-2 / -2).
8. **FORMAT.DRV**: `ascw_flush_x` reads the user's drive and folder first
   and banks them in one run on kern_mega (a mega arm: kern_big's own
   form is shorter with AX's short encodings). -12 / 0 / -.

**8086 only, on every arm** (the coordinator's review note): no item uses a
286 instruction. kern_mega's module images run in REAL mode on an 8088
("No PM: 8086-class CPU"), and everything here assembles under kernel.asm's
`cpu 8086` with `-w+error`. Every string-op site added either follows a
`cld` it adds or sits in a routine that already ran a string op on DF = 0;
no `rep` carries a segment override (the 8086 loses it to an interrupt), so
every CS-sourced copy is one `cs movsb`/`cs movsw`/`cs lodsb` a turn.

**No int 13h call added**: the disk paths touched (`cmz_*`, `clo_*`,
`hbm_x*`, `wl_cd`, `stm_kname`) issue exactly the reads and writes they did.

## REFUSED

1. **WALL.DRV's 5,519 bytes of scratch** (the brief's lead): -2 taken
   (`wl_len`). The rest is three buffers whose lifetimes overlap: the file
   as read (`wl_scr`, 2,580) is what `wl_save` writes after `wl_take` has
   converted it into the colour planes (`wl_pl`, 2,304) and the mono tile
   (`wl_mo`, 576), and the compiled row (`wl_code`) already overlays
   `wl_scr` after that. Converting in place would change the planes'
   9-byte-row layout the renderers are built on (speed) and the save path;
   not a size-pass change.
2. **More CSDO folds that cost kern_big a byte**: a direct-address load
   into AX is 3 bytes and into any other register 4, so reading a kernel
   word into BX/CX/DX to fold a run costs kern_big +1 a register. Taken only
   where a mega arm was worth its lines (ascw, clo_unmnt); refused at
   `cmz_pack`'s CMZ_STREAM fork (+1 big for -6 mega) and
   `stm_take`'s HNAME NUL (+1 big for -6 mega).
3. **`stm_take`'s `.dot` scan by `cs lodsb`**: -1 with a `cld`, but SI's
   value on the early exit changes and the caller's contract is not
   written down; not proved, not taken.

## DEFERRED

Estimates are labelled.

1. **The KSEG `.modl` arm's `ret 2`** (kernel.asm, shmem's - CROSS-FILE 2):
   the site drops its `pop ax` and the helpers' tail restores AX with
   `mov di, sp / mov ax, [ss:di+4] / pop di / ret 2`. ~-42 `.modl` on
   kern_mega (estimate, ~50 sites). Prepared as a script, not applied.
2. **The remaining single CSDO sites**: ~95 in compress.inc, ~25 in
   stikmenu.inc, ~25 in hiber.inc, ~30 in ascw.inc, each 7 bytes of far
   call on kern_mega. Most sit between calls; the folds left need a
   register (kern_big +1) or a proof that a callee does not read the cell.
   ~-100 (estimate) for a pass that reads each callee.
3. **`hbm_dosrun`'s `.snap`/`hbm_psv` runs**: one run if `hbm_psum` can be
   called before the snapshot's base is read; needs a proof that the sum
   does not cover `mega_dsnap`. -7 (estimate).
4. **HIBER.DRV's mega-only kernel-word copies** (`hbm_xwrite`'s `.run`/
   `.take`: `mega_hbs`/`mega_hbr` -> `mega_xsrc`): ~-20 (estimate) by
   DS/ES swaps; megados.inc's cells, so its layout is megados's.
5. **FSCHECK.DRV and kern_small's FILECP/FDLG**: read, not worked; they
   carry no CSDO and have been through the kernel size passes. ~-20 each
   (estimate) of ordinary tightening for whoever reads them line by line.
6. **ascw.inc's BP-based `ds:` prefixes** (52 sites, kern_mega only): a
   per-file `[CSEG x]` can not drop them (BP addresses SS); only a design
   that writes the scratch block through ES would, and ES is the claim's.

## WANTS THE OWNER

1. **A near door in FORMAT.DRV, STIKMENU.DRV, HIBER.DRV, DISKOPS.DRV**
   (msp2/modcsdo REFUSED 1, still standing): ~-600 of images for ~+430 of
   packed files. Unchanged by this pass. Related: item 8 above (FORMAT.DRV)
   is -12 image for +1 packed byte - the same trade at its smallest.
   KSEGD (item 6) is near calls too, but DISKOPS.DRV's file fell 51 bytes
   over the whole pass, so the doors did not tip it.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

1. **kernel.asm's `[CSEG x]` (shmem)**: the global definition could stop
   emitting `ds:` for non-BP operands on kern_mega; ~97 more bytes in
   CTRL.DRV's and CPWIDE.DRV's modules (modctrl's, modcpw's), estimate.
   This pass did it per file, in the five files it owns.
2. **kernel.asm's KSEG `.modl` arm (shmem)**: DEFERRED 1, ~-42 on
   DISKOPS.DRV; both halves (the macro's arm, compress.inc's helper tails)
   should land together - compress.inc's half is mine and is a one-line
   tail.
3. **msp2/megados DEFERRED 1, `mega_hbxl`** (megados): its `.text` side is
   megados's. This pass now reads `mega_hbxl` by `movsw` in `hbm_xwrite`
   (two words, adjacent, as megados.inc lays them), so a move of that cell
   must keep the dword whole.
4. **`megares.inc`'s MR_C..MR_SUM and `mrt_gdtr`/`mrt_idtr`** and
   mega.inc's `mega_gdtr`/`mega_idtr`: hiber.inc now asserts their order
   (an `%error` at its foot), so a reorder there fails the build rather
   than the resume.

## ROWS TO RUN

Not run here (no emulator rows in this pass), named as `tests/suite.py`
registers them:

- DISKOPS.DRV (compressor, cloner, joiner): `lzcomp`, `czjoin`, `czto`,
  `czdos`, `cz`, `czseq`, `czseqlose`, `czseqnone`, `rdcz`, `diskclone`,
  `modstr`, `megacz`, `megamod`, `megamodcache`.
- STIKMENU.DRV: `stikmenu`, `stikmiss`, `stikmove`, `stikmovecga`,
  `stiknodesk`, `stikhiber`, `stiksmall`.
- DESK.DRV (the library's new offset): `stik`, `stikboot`, `stikswap`,
  `stikcard`, `stiknote`, `deskclock`, `deskcalgrid` - and the same Sticky
  Apps on kern_mega, in protected mode and on the 8086 machine where
  kern_mega stays in real mode (`.libseg`).
- HIBER.DRV: `hibernate`, `hibernatedrv`, `hibernatem`, `hibsumok`,
  `hibsumbad`, `hmahiber`, `hdhiber`, `p2hiber`, `kbdlayouthiber`,
  `megahiber`, `megahibfull`, `megap2hiber`, `megakbtrip`, `megadosp`,
  `megarmb286`, `doscom`, `dosexe`, `dosfile`, `dosexec`, `dosirq`.
- WALL.DRV: `wall`, `wall360`, `wallbrowse`, `wallimp`, `wallimpxt`,
  `walljit`, `deskwall`.
- FORMAT.DRV (ascw): `assocflush`, `assocvol`, `assocsweep`, `assocwake`,
  `instassoc`.
- `hotpar`, which this pass did not touch.

## DEFECTS FOUND

None in the base. One of this pass's own, caught before commit: a draft of
`stm_open`'s save would have stored `stm_pol` from an AL that already held
`wm_clip_n`'s low byte; the shipped form stores the polarity first.
