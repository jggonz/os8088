# vsp1 agent "m-desk" - DESK, STIKMENU, DOCK, WIN95, SERIAL, DISKOPS, FORMAT, FSCHECK, FILECP, FDLG

Size pass vsp1 (BRIEF.md), MODULES half, branch `vsp1-m-desk` cut from
`15e31dc81` (the brief on `5a9028e81`). The VESA/MCGA work barely touched
these modules (DISKOPS `clo_mhost`'s shared return), so this was the
OFFSET half: msp3's moddisk/xdisk/modctrl DEFERRED lists first, then a
read of every routine, with a repeated-sequence finder over the module
listings to point at candidates. **The packed file is the judge**, and
it decided most of this pass: see REFUSED 1.

## BASE AND TIP

Every figure ASSEMBLED: `tools/os88rdiff.py kernel <base> . [-D ...]
--keep` per kernel, its two assemblies split by `tools/os88mod.py --wrap
lz4 --plain 0` and each module unwrapped by `os88drv.image_unwrap`
(image) and measured as the file (packed). Same build number both sides.

**No resident byte moves on any kernel.** rdiff's `changed` lists on all
four kernels name only module routines (`fsk_*`, `srl_*`, `asw_*`);
`.text`, `.bss`, `.cold`, `.vga`, `.mega`, `.lowbss`, `.ovl`, `.boot*`
are identical, `KERN_SIZE` and kern_mega's `mres` unchanged.

Modules, image -> image (packed file -> file):

| module | kern_mega | kern_big | kern_emu | kern_small |
|---|---|---|---|---|
| FSCHECK.DRV | 6,239 -> 6,165 **-74** (5,236 -> 5,217 **-19**) | 6,241 -> 6,167 **-74** (5,237 -> 5,220 **-17**) | 6,230 -> 6,156 -74 (5,227 -> 5,209 -18) | - |
| SERIAL.DRV | 1,066 -> 1,050 **-16** (964 -> 961 **-3**) | 1,042 -> 1,026 **-16** (951 -> 947 **-4**) | -16 (-4) | 1,042 -> 1,026 **-16** (951 -> 947 **-4**) |
| FORMAT.DRV | 3,427 -> 3,415 **-12** (3,014 -> 3,010 **-4**) | 3,157 -> 3,145 **-12** (2,923 -> 2,919 **-4**) | -12 (-4) | unchanged (ascw is not in it) |
| DISKOPS, STIKMENU, DESK, DOCK, WIN95, FILECP, FDLG | unchanged | unchanged | unchanged | unchanged |
| **total** | **-102 image, -26 file** | **-102, -25** | **-102, -26** | **-16, -4** |

Disks: no cluster moves that I can claim - the three files shrink by
4-19 bytes each, and none crossed a cluster boundary I measured (the
coordinator's `disks.py` after the merge is the figure).

Gates at the tip commit: `make` (kern_big, fast tier 59 passed / 0 failed),
`make small` green. `make mega` builds everything and stops at
`os88megaseg` with **3,394** - the base's reading (BRIEF 1), not mine.
`make emu` stops at the base's own `CPWIDE.DRV is over MOD_MAX_KB`
(kernel.asm:9487, the KZIP pass; the brief's table says "kern_emu could
not measure") - m-cpw's, not this branch's; rdiff's plain kern_emu
assembly measured the figures above. `tools/stkbalance.py` over the three
touched files: 0 unbalanced paths, base and tip.

## TAKEN

One code commit (`fe237eb5a`) and this note. Bytes are image / packed per
kernel as in the table.

1. **FSCHECK.DRV, the three 8.3 compares by `cs cmpsb`** (`fsck.inc`):
   `fsk_nameis` (ES:SI against CS:DI) swaps SI/DI once and compares with
   `cs cmpsb` one byte a turn (no `rep` under an override: the 8086 loses
   it to an interrupt); ZF comes off the last `cmpsb` because `loop`
   writes no flag, which retires the `cmp al, al` that pass 17's fsckhd
   bug put there. `fsk_delsys`'s retired-list walk and its COLDHMA.SYS
   test now CALL `fsk_nameis` (both compare against `dskw_n83` with ES =
   DS); the `OS88ROM` id compare is the same `cs cmpsb` loop inline.
   DF = 0 from `fsk_entry`'s `cld`; the module has no `std`. Faster per
   byte too (`cs cmpsb` against mov/cmp/inc/inc). **-38 image, -16/-15
   packed.**
2. **FSCHECK.DRV, `fsk_unfree` / `fsk_freefl`** placed to fall into
   `fsk_flush`: "CX clusters unmarked in BM1, the chain freed, the FAT
   flushed" was written out at four sites (`fsk_filent` twice,
   `fsk_save`'s `.full`, `fsk_link`'s step 4). **-36 image, -3 packed.**
   This also fixes DEFECTS FOUND 1, which is a behaviour change on one
   refusal path - read it.
3. **SERIAL.DRV**: the ring's byte addressed as `[bx+di+SER_RX/TX]` off
   `mov di, dx` (the `mov di, bx / add di, dx` pair gone at `.read` and
   `.other`), the block copies' pointers by `lea` (`.wrun`, `.rrun`), and
   `srl_ierw` (IER = AL) shared by the two "RX+THRE and kick" sites and
   the pump's `.idle`, which falls into it. `[bx+di+d]` is 2 clocks of EA
   more and an `add` (3 clocks, 2 bytes of fetch) less: faster on the
   8088. The ISR's own pump is untouched (`[si+di]` is not an 8086 mode).
   **-16 image, -3/-4 packed, on every kernel including kern_small.**
4. **FORMAT.DRV, `asw_blk`** (`ascw.inc`): "CX = the declarations in
   ASW_BLK and SI its first, 0 with no block or a corrupt count" was
   written out in `asw_emit` and `asw_ndecl`. Neither caller reads SI on
   its CX = 0 exit (`asw_emit` returns to `asw_pkgs`, which reloads every
   register it uses; `asw_ndecl` pops SI). **-12 image, -4 packed.**

No `int 13h` call is added or removed anywhere: the disk paths touched
(`fsk_*` free/flush) issue exactly the FAT writes they did, except the
defect fix's one path, which now writes what its comment always said it
did (one FAT flush, as before; the chain's entries are now actually
zeroed in the window it flushes).

## REFUSED

1. **Sharing code that lz4 had already shared.** The packed file is the
   judge, and lz4 encodes a repeated 6-20 byte sequence as a ~3-byte match,
   so folding repeats into a helper buys a few packed bytes at best and
   often LOSES them (the match structure around it shifts). Measured:
   - FSCHECK `fsk_phase2`/`fsk_sweep2` (the five "phase AL / sweep N /
     P_IDX = 2" tails): **-39 image, +6 packed** on kern_mega. Refused.
   - STIKMENU `stm_athx` (four `mov ah, [cs:si+LY_HDRX] / call stm_at`):
     **-12 image, +1 packed mega / +2 big**. Refused.
   - STIKMENU `stm_acol` (Arrange's two "new column" store runs) with
     `stm_athx`: **-27/-21 image, -2 mega / +5 big packed**. Refused.
   Each is a RAM saving while the module is loaded and a disk loss, which
   the brief rules against; listed so nobody re-measures them.
2. **DESK.DRV**: its own code (`dkd_*`, ~270 bytes) has nothing left I
   could take, and any saving there lands in the 16-byte pad before the
   library. The other ~4.2KB is `stiklib.bin` (`apps/stiklib.asm` over
   `apps/os88stik.inc`/`os88gfx.inc`, shared SDK includes): CROSS-FILE 1.
3. **FILECP.DRV / FDLG.DRV (kern_small)**: their bodies are the SAME text
   that kern_big assembles resident (`filecp.inc` / `fdlg.inc` switch
   section under `FCP_MOD`/`KERN_SMALL`), so every edit there moves
   kern_big's `.cold` too, and those files are k-disk's outside the module
   sections. Left for k-disk (CROSS-FILE 2).
4. **Moving the modules' zeroed scratch tails out of the files** (DISKOPS
   from `cmz_ovl`, STIKMENU from `stm_cellx`, DOCK, SERIAL): they ship as
   zeros, which lz4 already packs to a few bytes; making them nobits needs
   `mod_need` to size the claim past the file (mod.inc, k-core's, and the
   2.8.3 header contract). Not worth the contract for a handful of packed
   bytes.

## DEFERRED (estimates, labelled)

1. **DISKOPS `CL_NEXT`/`CL_TOT` test** after `clo_fput`/`clo_wr` (three
   sites, 10 bytes each): a helper is ~-10 image, ~0 packed (REFUSED 1's
   shape) - only worth it folded into `clo_wr`'s own tail, which needs a
   flag the `jc .out` does not collide with. Estimate -10 image.
2. **WIN95 `wn_stick`**: `mov cx,[mouse_x] / mov dx,[mouse_y]` x3, the
   four `call wn_take` in the key ladder (hoistable only if `kbm_pollm`
   is proved to take the key the same way). ~-10 image, packed unknown.
3. **SERIAL `srl_close`'s `.put`** reads five CS bytes in a non-adjacent
   order; reordering the cells (dll, dlm, lcr, mcr, ier) to the out order
   would allow `cs lodsb`, but `srl_release` keeps only AX/DX, so it would
   need SI saved there (+2). Est. -6 image.
4. **msp3/moddisk's DEFERRED 1-4 and xdisk's DEFERRED stand unchanged**
   (KSEG `.modl` `ret 2` ~-42 mega image; the single CSDO sites ~-100
   mega image; `hbm_*` items are m-wall's now). All of them are kern_mega
   IMAGE savings in repeated far-call shapes, which REFUSED 1 says will
   pack to little; measure packed before building them.
5. **The near CSDO door** (msp2/modcsdo REFUSED 1, msp3 WANTS THE OWNER 1)
   is the same arithmetic as REFUSED 1 at scale: ~-600 image for ~+430
   packed. Still the owner's call; this pass's measurements only confirm
   the direction.

## WANTS THE OWNER

None new. (msp3's near-door trade, DEFERRED 5, is still standing.)

## WANTS AN ABI BREAK

None.

## CROSS-FILE

1. **p-sdk - `apps/stiklib.asm` over `os88stik.inc`/`os88gfx.inc`** is
   ~4.2KB of DESK.DRV's 4.5KB image and ~4KB of its packed file (the
   library packs poorly: DESK 4,479 -> 4,197). Any saving there is DESK.DRV
   disk bytes one for one (less lz4), and the jump table's STKE_* order is
   ABI.
2. **k-disk - `filecp.inc` / `fdlg.inc` bodies**: msp3/moddisk DEFERRED 5's
   ~-20 each of ordinary tightening applies to kern_small's FILECP.DRV /
   FDLG.DRV and kern_big's `.cold` together; xdisk DEFERRED 6 (filecp's two
   `dsk_is32` sites, -4, needs a per-build reading in os88ovlchk).
3. **m-cpw - kern_emu's KZIP build fails at the base** with "CPWIDE.DRV is
   over MOD_MAX_KB" (kernel.asm:9487), so `make emu` is red before any
   vsp1 change.

## ROWS TO RUN (named, not run)

- FSCHECK.DRV (`fsck.inc`): `fsckdisk`, `fsckhd` (the KERNEL.SYS name test
  `fsk_nameis` serves), `fsckmega`, and kern_mega's twin `mega-fsckhd`;
  `syscheck` and `syscheckmono` for FSK_DELSYS (the retired list and
  COLDHMA.SYS). **No row I could find drives lost chains into a FULL
  root** (DEFECTS FOUND 1): that path has no row and wants one
  (WRITING-TESTS: break it back to the base's form and watch it go red).
- SERIAL.DRV: `serial`, `serlease` (kern_big; the same image bytes on
  kern_small), and the link rows of the packages that lease the port
  (`grep -n OSAPI_SERIAL\|serial tests/suite.py`).
- FORMAT.DRV (ascw): `assocflush`, `assocvol`, `assocsweep`, `assocwake`,
  `assocfind`, `assocstale`, `instassoc`; kern_mega twins `mega-modstr`,
  `mega-assocflush`, `mega-assocwake`, `mega-assocfind`, `mega-instassoc`.
- `hotpar` (fast; nothing hot touched, green at the gate).

## DEFECTS FOUND

1. **FSCHECK left a lost chain ALLOCATED when the root directory was full**
   (`fsk_save`'s `.full`, in the base). It popped the head into AX, called
   `fsk_unmark` - which walks AX down the chain, `fsk_fat` a link at a
   time - and then handed `dskw_free_chain` the END MARK it ended on;
   `dsk_next_clus_x` refuses that (CF = 1), so nothing was freed, while
   `[P_FREED]` counted the clusters as freed and BM1 lost their marks. The
   next check would find the same chain lost again. Fixed here at no cost
   by routing it through `fsk_unfree`, which banks AX round the unmark as
   the three other sites always did - the routine's own comment ("give the
   lost chain a root entry, or free it") is the intended behaviour. This
   IS a behaviour change on that path: flag it to the owner with the
   merge, and see ROWS TO RUN.
