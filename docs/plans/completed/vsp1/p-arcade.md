# vsp1 / p-arcade - ARCADE, RealDMG and the other emulators (packages pass)

Branch `vsp1-p-arcade`, base `15e31dc81` (the brief on `5a9028e81`). Judge:
the PACKED `.o88` and the clusters of the disks it rides
(`/home/user/vc-logs/vsp1/pkgs.py`, `disks.py`), both measured off this
tree's own `nice make -j1` and `nice make -j1 mega` after the commit's edits.
No kernel, module, driver, shared include or ABI file is touched: every
kernel, module and the other packages are byte-identical but for the build
number.

## BASE AND TIP

| package | arm | image | bss | packed image | FILE (packed) |
|---|---|---|---|---|---|
| ARCADE.O88 | shipped | 42,270 -> **42,040** (-230) | 17,557 -> **17,548** (-9) | 29,878 -> **29,799** (-79) | 198,440 -> **198,360** (-80) |
| ARCADE.O88 | `-DPKG_MEGA` | 42,400 -> **42,170** (-230) | -> 17,550 (the same AR_VARs, -9) | -> 29,891 | 198,552 -> **198,456** (-96) |
| REALDMG.O88 | shipped | 38,300 (same); recompiler part 24,112 -> 24,107, packed 13,459 -> 13,455 | 1,655 | 30,381 | 52,723 -> **52,719** (-4) |
| REALDMG.O88 | `-DPKG_MEGA` | 39,522 (same); part -> 24,287, packed -> 13,602 | 1,655 | 31,273 | 53,766 -> **53,762** (-4) |
| 2BASIC.O88 | - | 27,838 -> **27,822** (-16) | 23,401 | - | 20,077 -> **20,057** (-20) |
| FROTZ, RUNCPM, C64 | - | unchanged (built here for the LZB figures below: 20,709, 27,974, 126,576) | | | |

**Disks: no cluster moved.** `arcrel360.img` 203/354, `arcrel720` 203,
`arcrel`/`arcrel120` 403, `emu360` 223, `apps.img` 2,844/2,847, `apps120`
2,359, `more720` 711 - every one as at the base (`disks.py`, identical
diff). The savings fell inside each file's last cluster; RealDMG needs -499
packed to give one back on `apps.img` and on the 1KB disks alike (52,224 is
both boundaries) and nothing short of LZB reaches that (WANTS THE OWNER 2).

`make` green (fast tier 59 passed, 0 failed). `make mega` builds everything
and ends red ONLY on `os88megaseg` at **3,394** - the base's reading (brief
section 1), no kernel byte here. `checkdocs` clean.

**LZ4 is noisy at this scale** and the note says so rather than hiding it:
removing bytes moves the near-call filter's targets and the optimal parse, so
a 1-4-byte edit lands at -7..+12 packed. Items were judged in batches on the
packed image; one item that measured larger is REFUSED below.

## TAKEN

ARCADE (all `apps/arcade/`; behaviour identical, by reading):

1. **`ar_mode`** (arcade.asm): Invaders' `.bymode`, `pm_setup` and
   `qb_setup` each tested `[ar_fscaps]` mode by mode, then called
   `OSAPI_FSX_MODE` with its own error tail. Now one walk of a per-board list
   (`inv_modes`, `pm_modes`, `qb_modes`: the refusal's toast, then the
   FSXM_* ids in the same order of preference, 0FFh last). Same refusal
   strings, same order (VGA12 > HERC > CGA640; VGA12 > VGA13), same
   `ar_s_nomode` on a failed set, CF=1 on both. `pm_setup`'s WSG-table init
   moves after the mode set (it is plain memory; a refused set returns
   before the game runs either way).
2. **`ar_m13` gone** (1 bss byte, two stores a setup): every 13h test is
   `cmp byte [ar_fsi+FSI_BPP], 8` - the test `ar_ovbox` already made; only
   `FSXM_VGA13` gives a BPP of 8 in either game's list. Same size per test,
   and `pm_put`/`qb_put`'s VGA path now falls through (not-taken `je`)
   instead of taking a `je`: **faster on VGA**, the 13h path's `je` is
   short to a put13 placed just above.
3. **`a13_box`** (arc13.inc): `pm_put13`/`qb_put13` (55 bytes each, 11
   moves) are now 15 bytes each - SI = the game's ctx/cty/ctw/cth, BX its
   planes, AX its shadow, DL/DH tiles across and the glass column - and
   `a13_box` copies the box in one run into `a13_bx`, `a13_t`, `a13_bw`,
   `a13_tleft` (laid out in that order) so `a13_by`, `a13_bh`, `a13_pl` and
   their three re-copies go (6 bss bytes). `a13_put`'s 16 pushes/pops are
   gone: it was only ever the TAIL of the game's put, whose contract spends
   every register but DS. **`a13_group` is inline** at its one call (no
   call/ret), and each half's first lookup is a `mov` instead of `xor` +
   `or` (-8 bytes). Per changed group: -1 call/ret pair and -4 `xor`s,
   **fewer cycles**; per unchanged group identical code.
4. **`a13_init`**: the period as a countdown, `lodsb`/`cbw` for the row
   count, and the nibble table's plane bit as a shifting AH instead of
   `mov cl,dl / shl al,cl` (-12 bytes, run once at a 13h setup).
5. **Shared tile pattern**: Pac-Man's 6-row tile IS Q*bert's first, so
   `a13_qbset` starts there (-13 bytes of table).
6. **`ar_play`'s MCGA same-mode test**: `test al, 1 << FSXM_VGA13` instead
   of re-reading the board's setup proc (`fsxw_pick` returns the mask ANDed
   with the display's modes, non-zero: only Invaders' mask lacks 13h, and on
   an MCGA Pac-Man's and Q*bert's answer IS 13h); one `push cx`/`pop cx`
   round both kernel calls; `ar_m11seg` merged into `ar_m11win` (always the
   same value: written together, read alone) (-2 bss).
7. **`inv_m11fsi`**: the mode-11h FSI block as a 14-byte template copied
   after its SEG word, not seven `mov ax, imm / stosw`.
8. **Tail calls**: nine `call X / ret` as `jmp X` (`af_paint`, `af_row`,
   `af_screen`, `af_card`, `af_door`, the button's `.out`, the options'
   setup, `af_setm`'s card, `ar_datwrite`'s `od_write`), `ar_repaint` an
   `equ` of `ar_paint`, two `jmp` to a lone `ret` as `ret` (`af_snap`'s
   black-screen exit, `ar_sound`'s hold).

`docs/ARCADE-SPEC.md` 4.7's table, 7.7.1 and 10.4.1 name `ar_mode`,
`a13_box` and the BPP test instead of `ar_m13`/`a13_put` (no SPEC.md text
named them).

RealDMG: `rdgsys.inc` `.tima` (`call rdg_tima / ret` -> `jmp`, shipped
image: its length did not move - 38,300 either way, a pad downstream takes the
byte); `rdgjit.inc` (the recompiler part): `.jr`'s `call rt_jrt / ret` as a
jump and `.yes` falling into `.emit_yes` (-5 image bytes of the part, -4
packed). The translator's OUTPUT is unchanged (`tools/gbaot.py` assembles
the same source: its images are built from it, and carry their own part).

2BASIC: eleven `call X / ret` as `jmp X` and `.text_done` falling into
`bas_worker_redraw` (-16 image, -20 packed).

## REFUSED

- **2BASIC `jmp .out` -> `ret`** at the view-due test: -1 image byte, +2
  packed (20,057 -> 20,059). Reverted.
- **`OP_ZFILL` on ARCADE's six aux parts** (the PC tables: 10-19KB of tail
  zeros each): would save 336 packed bytes, but the format refuses a LAZY row
  (`op_fetch` expands those, SPEC.md 20.12.7.5) and every ARCADE part is
  lazy; making them eager loads 300KB of parts at launch, and the row type
  costs 152 bytes of `op_unpack`. See CROSS-FILE.
- **Synthesising INVSFX.PRT at run time** (`arcsfx.py`'s filters): floating
  exp/sin per sample, and the bytes would have to match the host's to the
  bit to be lossless. Not a table a routine can compute at this size.
- **A per-pixel `test cl,7` loop for `rw_dconv`** (RealDMG's 16bpp ramp):
  -5 bytes, +~15 cycles a pixel on the frame path. Speed rule.
- **A shift-free nibble index in `a13_box`'s group** (`and bl,0F0h / shr
  bl,1 x2`, freeing CX as an accumulator): faster, but +2 bytes net.

## DEFERRED (pass 2's work list - estimates labelled)

1. **ARCADE beyond the added code** - 42KB, largest first: `qbb_sprites`
   763, `ar_impmake` 581, `pm_sprrow` 557, `ar_loop` 495, `pm_compose` 442,
   `af_snap` 409, `ar_cell` 407, `pm_overlay` 351, `ar_impdone` 333,
   `inv_fmframe` 321, `ar_romtry` 320, `ar_ovbox` 312. Read for shapes only
   to the extent above; est. -100..-300 image, ~70% of that packed (LZ4
   already eats the repeats: item 3's -80 image bytes packed to -40).
2. **`a13_tr` at 4 bytes a tile** (est. -144 bss, -7 code): the glass offset
   computed in `a13_box` per tile row (`mul` by 320) instead of stored.
   Costs one `mul` (~120 cycles) per tile row of a box - under 1% of a box's
   put, but the put is the 13h frame path; take it with a count.
3. **`a13_per` on the stack** (-2 bss, -4 code).
4. **RealDMG's image** (38,300, packs to 79%): unswept beyond the added code
   (`rw_present`/`rw_blitd`/`rw_dband`/`rw_dconv` read and left - a prior
   pass already took their pair moves). est. -50..-150 packed.
5. **Frotz** (`apps/frotz/`, asm, 20,709 packed): no call/ret or jmp-to-ret
   shapes found by scan; a reading pass not done.
6. **C64, Apple II, RunCPM** (C packages, §73): not read. Apple II was not
   built (its ROM is fetched). C64 126,576 and RunCPM 27,974 packed here.
7. **INVSFX.PRT delta-coded** (59,364 bytes, 33,896 packed): -2,034 packed
   (31,862) as first differences, undone in place after the part's fetch.
   The undo is ~40-50 clocks a byte on an 8088 = 0.5-0.6 s per pick of an
   8080 board (PREDICTED), well over 1% of the pick - so it is WANTS THE
   OWNER 3 rather than an item.

## WANTS THE OWNER

1. **ARCADE on LZB** (SPEC.md 20.13.5's per-package choice, `OS88PKGB` and
   `LZBPKGS`): parts LZB, image LZ4 **198,360 -> 171,198 (-27,162)**; image
   and parts **-> 167,774 (-30,586)**; image alone -> 194,936 (-3,424).
   arcrel360 203 -> ~177 / ~173 clusters (it has 151 free - no disk needs
   it). Cost at SPEC's measured +26 ms net per KB on an XT (PREDICTED):
   a Pac-Man pick (113 KB of parts) +2.9 s, an Invaders pick (125 KB with
   the sounds) +3.3 s, the launch (42 KB image) +1.1 s if the image goes
   too. Note `--part-compress` takes one format for every row, so "only the
   big parts" needs a per-row format in `os88pkg.py` (p-sdk's).
2. **RealDMG on LZB**: 52,719 -> **46,725 (-5,994)** - **-11 clusters on
   `apps.img` (3 free at the base) and on `apps120.img` (12 free)**, -6 on
   `emu360` and on `more720.img` (2 free). Launch +~2.6 s on an XT (image
   38 KB + the 64 KB core, PREDICTED at the same rate). The only item in
   this pass that relieves a TIGHT disk, which is why it is first here and
   not under ARCADE.
3. **ARCADE's INVSFX delta coding** (DEFERRED 7): -2,034 for ~0.5 s a pick.
4. **Frotz, RunCPM, 2BASIC on LZB** (none on a tight shipped disk; their own
   on-demand disks): Frotz 20,709 -> 18,099 (-2,610), RunCPM 27,974 ->
   23,665 (-4,309), 2BASIC 20,057 -> 17,061 (-2,996). `t_lzbclust`
   (`soak -k lzbclust`) gates whichever is listed.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- **p-sdk (`tools/os88pkg.py`, `apps/os88partsbody.inc`)**: `OP_ZFILL` on a
  LAZY row would let ARCADE drop 336 packed bytes of aux-part zeros (and any
  other lazy part with a zero tail); today `op_fetch` cannot expand it and
  the row type is `op_unpack`'s 152 bytes. A per-row `--part-compress`
  format would let a package put only its rarely-picked parts on LZB.
- No other agent's file edited.

## ROWS TO RUN (named, not run)

- ARCADE: `arcademcga` (the 13h and mode-11h paths - all of TAKEN 1-7),
  `arcface`, `arcfacecga`, `arcfaceherc` (the face's tail calls, the NEEDS
  tags), `arcopt` (pause box, options' re-setup), `arcmove`, `arcglass`,
  `qbglass`, `pmbox`, `pmbox2`, `arcspeed`, `arcspeedqb`, `arclockpm`,
  `arclock`, `arcsound` (`ar_sound`'s hold), `arcimport`, `arcbuilt`,
  `arcprebuilt-stamp`; the kern_mega arm is built (`make mega`) and has no
  arcade row of its own.
- RealDMG: `gbcpu`, `gbdemo`, `gbacid` (TIMA reads: `rdgsys`'s `.tima`),
  `rdgmega`, `rdgaotmega`, `megabrdg`, `megabrdg86` (the recompiler part on
  a 286), `gbaot`, `gbaotpkg` (the translator source), `gbspeed`; megaport
  `gbsave`, `gbship`, `gbkeys`, `gbstate`.
- 2BASIC: no registered row; host build only (the change is eleven tail
  calls and one fall-through, checked by reading).

## DEFECTS FOUND

None in the shipped behaviour. One documentation note: `a13_put` was
documented "every register kept" and pushed eight registers for callers that
only ever JUMPED to it - not a defect, but the reason TAKEN 3 could drop them.
