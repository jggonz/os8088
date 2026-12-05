# msp3 agent "modcpw" - CPWIDE.DRV, the wide Control Panel

kern_mega size pass 3. The [brief](BRIEF.md) gave this agent `CPWIDE.DRV`:
`kernel/cpwide.inc`, `cpw_drv.inc`, `cpw_thm.inc`, `cpw_vid.inc`,
`cpw_wal.inc`, `cpwkit.inc` and `cpwfmt.inc` (`.modv`). At the base
`33356f648` that was 31,718 bytes of image plus 874 of scratch on kern_mega.
The same source assembles the module for kern_big, kern_emu and kern_mega,
so a byte saved here is saved on all three.

**This pass ran twice, and the second run is what ships.** The first run is
branch `msp3-modcpw`: `5f5babcf5`, `6197a946a`, `112200ed7` and its note,
`19206af40`. It took the module from 31,718 to 28,222 bytes of image on
kern_mega. During that run, the owner's own session made a parallel
CPWIDE speed and size round, which is now on `elendilon`. The coordinator
merged it into the pass branch at `211e3fdee`. The owner's instruction was:
*"Carry over the size optimizations if you can, or pick between the best
one from each side."* So this branch, `msp3-modcpw2`, is cut from
`211e3fdee`, keeps everything the owner's round did, and ports onto it the
first run's items that still save bytes. The first run's commits stay on
`msp3-modcpw` for reference only.

## FIGURES

Measured with `/tmp/msp3/mods.py` (the image and the packed file),
`/tmp/msp3/secs.py` (each kernel's map) and `tools/os88rdiff.py kernel
211e3fdee . [-D KERN_MEGA | -D KERN_EMU | -D KERN_SMALL]`. Every figure
below is assembled bytes.

| CPWIDE.DRV | kern_mega | kern_big | kern_emu |
|---|---:|---:|---:|
| image, `33356f648` | 31,718 | 31,688 | 31,684 |
| image, `211e3fdee` (the owner's round) | 29,190 (-2,528) | 29,160 (-2,528) | 29,156 (-2,528) |
| image, tip (this round) | **28,930** (-260) | **28,900** (-260) | **28,896** (-260) |
| packed file, `33356f648` | 19,251 | 19,231 | 19,221 |
| packed file, `211e3fdee` | 19,174 (-77) | 19,154 (-77) | 19,144 (-77) |
| packed file, tip | **19,088** (-86) | **19,069** (-85) | **19,058** (-86) |
| scratch (`.modvb`) | 874 throughout | 874 | 874 |

Of this round's -260: **-232 is CPWIDE.DAT** (12,211 -> 11,979 bytes) and
**-28 is code**. `rdiff` sees only the code, because it assembles both
sides against the one `build/cpwdat.bin`. Over the two rounds the
module's file is 162 to 163 bytes smaller and its image 2,788 smaller.

For comparison, the first run on its own reached 28,222 / 18,610 on
kern_mega: a smaller image and file than either round here. That figure
cannot be had on top of the owner's round, because most of the difference is
the owner's planar icon path and its key table. See KEPT FROM THE OWNER'S
ROUND.

**Resident kernels: no byte moved.** Against `211e3fdee`, `rdiff` reports
only `.modv` on kern_mega (28,958 -> 28,930 code side), kern_big
(28,928 -> 28,900) and kern_emu (28,924 -> 28,896). On kern_small it
reports nothing, because kern_small assembles none of SPEC.md 135. The
tip's resident totals from `secs.py` are 132,748 on kern_mega, 89,814 on
kern_big and 89,819 on kern_emu, the same as the merged base's.

## KEPT FROM THE OWNER'S ROUND, and why

The owner's round wins on behaviour and speed. Every feature, the
damage and band paths, the controls and their speed numbers
(SPEC.md 135.3.3) are as `211e3fdee` has them.

* **Icons: the owner's key colours, not the first run's.** Both rounds
  dropped the masks for a key colour per icon. The owner's encoding stores
  every nibble XORed with the key, so a transparent nibble is 0, and keeps
  a 39-byte key table. The first run stored the key as itself and read it
  off the icon's top-left pixel, with no table. The table costs 39 bytes,
  but the planar path (`cpw_iplan`, `cpw_tp`, one `OSAPI_GFX_BLITP`)
  depends on "a 0 nibble is transparent". That path is the owner's measured
  speed work. The owner's file also packs well: the large block first and
  the lowest-free key, which beat a greedy search. So the icon blocks are
  kept byte for byte.
* **The first run's code items that the owner's round already had, in its
  own form.** Pen-setting fill entries (`cpw_wfill` / `cpw_wfillr`),
  `cpw_run` through `cpk_ds`, the `cs lodsb` copies in the shell, and the
  shared strings. The owner's code was rewritten around bands, so those
  items have no site left to port.
* **The first run's `112200ed7` items were not ported** (`cpw_run0`,
  `cpw_orgb`, `cpw_lhead`, `cpv_rx`/`cpv_r9` at more sites). The first run
  measured them at -70 bytes of image and +12 to +25 of packed file. The
  owner's diary sets the file on the disk as the first goal, so the
  smaller image does not buy them back.

## TAKEN (this round, on top of `211e3fdee`)

1. **CPWIDE.DAT: no header, and 16-byte catalog records** (`cpwfmt.inc`,
   `tools/cpwdat.py`, `tests/unit/t_cpwdat.py`, `cpw_cat`, `cpd_name`,
   `cpd_det`; SPEC.md 135.6, 135.7). **-232 bytes.**
   * **The header.** It was 16 bytes. The module reads every block at an
     assembled constant, and the only header field it read was the
     catalog count. The file now begins with the key table, at
     `CWD_OFFKEY` = 0.
   * **The catalog.** Each record is now FILE[12], cat, icon and one TEXT
     word, 16 bytes instead of 44. TEXT is the offset of three NUL strings:
     the long name, line 1 and line 2, where an empty line 2 means none. A 0
     byte after the last record replaces the count.
   * **`cpw_cat`.** It stops at that 0 byte and finds the row through
     `cpd_rowp`, so it no longer saves CX.
   * **`cpd_name` and the description lines.** `cpd_name` reads TEXT. The
     description lines step past one or two NULs. An empty line 2 draws the
     same blank as before through `cpd_sp`, because `cpk_text` draws
     nothing at all for an empty string.
   * **The test.** `t_cpwdat`'s second reader was rewritten for the new
     layout. To prove it can fail, the writer's TEXT offsets were moved
     by one: the row went red with 18 failures, and green again once
     restored.
2. **`cpw_page` and `cpw_tick` load `[cp_sel]` into AL once**, then compare
   AL with each page. No page paint and no tick reads AL as an input, and
   `cpl_free` keeps it. **-12.**
3. **Four Wallpaper copy loops use `es lodsb`** (`cpl_info`, `cpl_apply`,
   `cpl_load` x2). **-8.**
4. **`cpl_slot` zero-extends with `cbw`**: n is at most `CPL_NMAX` (11).
   **-1.** This byte also realigns the code: the 168 routines from
   `cpl_sysd` to the blob, including the planar icon path `cpw_iplan`,
   shift by an EVEN amount (-28). Without it they shifted by -27 and gained
   an alignment pad.

**Speed** (ksp18 BRIEF 1). No `cpw*` routine is on khp1's hot lists, so
these are H3/H4 paths, and none touches the owner's measured paths: the
bands, the planar icons and the damage. The icon path's shift is even.

* `cpw_page` and `cpw_tick` are faster. `cmp al, imm8` replaces
  `cmp byte [mem], imm8`.
* `cpw_cat` costs about 17 cycles more per record skipped, because the
  end check replaced `loop`, plus about 60 cycles for `cpd_rowp`'s `mul`.
  There are 15 records. Across `cpd_build`'s 15 lookups that is about 3k
  cycles, 0.6 ms, against a table build and paint of hundreds of ms.
* A description line now steps past one or two strings, at most about
  1,500 cycles per details paint. One details text line is a ~95-cell run
  of tens of ms.
* The `es lodsb` loops cost the same or less than the loads they replace.

No `int 13h` call was added.

The odd shift `rdiff` still reports covers the Drivers-page and Wallpaper
routines between `cpd_paint` and `cpl_slot`. It is irrelevant on the
8088, which has an 8-bit bus. On a 286 it changes the parity of their branch
targets in both directions, in UI code that is not timed.

## REFUSED

1. **The first run's top-left-pixel key with no key table** (-39 bytes).
   It conflicts with the owner's XOR encoding, which the planar path is
   built on. See KEPT.
2. **Variable-length catalog records** (about 52 bytes more). `cpw_cat`
   would have to step through every earlier record's strings byte by byte.
   The first run built and measured them: an estimated 170-400 ms on each
   Drivers page switch.
3. **The `112200ed7` helpers.** They grow the packed file. See KEPT.
4. **`[cp_sel]` into AL in `cpw_edge`, `cpw_click` and `cpw_key`.** AX is
   live in all three: it holds the armed control, the press point or the
   key.

## DEFERRED

1. **`MOD_MAX_KB`.** CPWIDE.DRV sets it, and is now 28,930 + 874 bytes on
   kern_mega, about 29.1KB. A smaller bound saves no byte, and the bound
   belongs to the module loader's owner. See CROSS-FILE.
2. **The rest of the owner's code.** `cpd_row`, the Display page's
   `cpv_build` / `cpv_click`, and `cpl_info` are the largest routines left.
   A sweep for repeated pairs found nothing more worth a call.

## WANTS THE OWNER

Nothing. With the panel open, the module's claim is 260 bytes smaller,
which the status line's "K free" figure can show. Every pixel is
unchanged.

## WANTS AN ABI BREAK

Nothing. `CPWIDE.DAT` is assembled into the module, and no package or
driver reads it (SPEC.md 135.6).

## CROSS-FILE

1. `kernel/mod.inc` / `kernel.asm`: `MOD_MAX_KB` (DEFERRED 1).

**Files touched outside the seven named in the brief**, which had to
change with `cpwfmt.inc`: `tools/cpwdat.py` (the writer),
`tests/unit/t_cpwdat.py` (its second reader), SPEC.md 135.6 and 135.7, and a
paragraph in `docs/HOW-CPWIDE-WAS-BUILT.md`.

## ROWS TO RUN

None were run here, because the brief allows no emulator rows. Every change
is inside CPWIDE.DRV's image, so the rows to run are those that open the
wide panel, on each kernel that carries it:

* **The catalog** (lookups, long names, both description lines, the
  blank line 2): `cpwdat` (fast tier, green here), then `cpwide`,
  `drvcall`, `hddcp`, `lzdrv` and `lzdrv-nohint`.
* **Page dispatch and tick** (`cpw_page`, `cpw_tick`): `cpwide`,
  `colorpresets`, `dispthm`, and a Display-page Test countdown.
* **The Wallpaper page** (the `es lodsb` loops, `cpl_slot`): `deskwall`,
  `wall360`, `wallbrowse`, `wallimp`, `wallimpxt` and `walljit`.
* **kern_mega**: `megamodcache`, and the kern_mega rows that open the panel.
* **A pixel check**: the Drivers page with a selected row that has a
  one-line description, then one with a two-line description, before and
  after, on VGA and on one 1bpp adapter.

## DEFECTS FOUND

None at the base.
