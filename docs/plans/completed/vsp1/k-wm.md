# vsp1 / k-wm: wm, menu, toast, events, clip, dskwin, desk*/dock outside their modules (resident)

Base `15e31dc81` (the brief's commit on `5a9028e81`). Tip: the branch
`vsp1-k-wm`. Every figure below was assembled (`kernsize --json` through
`secs.py`, `tools/os88rdiff.py kernel <base> . [-D ...]`), never estimated.

## BASE AND TIP

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_big | `.text` | 39,946 | 39,916 | **-30** |
| kern_big | `.bss` / `.cold` / `.vga` | 5,006 / 37,396 / 2,213 | same | 0 |
| kern_emu | `.text` (rdiff) | 40,121 | 40,091 | **-30** |
| kern_mega | `.text` | 45,330 | 45,300 | **-30** |
| kern_mega | `.bss` / `.cold` / `.mega` | 5,229 / 50,198 / - | same | 0 |
| kern_small | `.text` | 28,955 | 28,929 | **-26** |

`KERN_SIZE` is unmoved on every kernel (95,744 big, 56,832 small, 135,680
mega; the saving fell into the rung's pad - bytes, not rungs), kern_mega's
footprint after the switch 61,952 (unmoved, same pad). `tests/megaseg.txt`
reading **3,394, the base's** (every item is shared code, so kern_mega and
kern_big lost the same bytes). EXTD.DRV's image is unchanged in size (one
`jc` became `jnc`). kern_emu could not be measured by `secs.py` at the base
or the tip; `os88rdiff -D KERN_EMU` is its figure.

## TAKEN

All in `.text` (resident on every kernel). Not hot: the band walk runs once
per raise-cache take and once per restore, ahead of a `gfx_save` /
`gfx_restore` of the whole band; the menu sites once per menu and once per
item crossed.

1. **`wm_su_bes` written into `wm_su_band`'s tail** (its one caller): the
   window's ES built in SI and the two words that are dead there (AX, CX),
   so no bank, no call, no `ret` - **-10** big/emu/small, -10 mega (its
   protected-mode `shr` arm moves with it). SPEC.md 11.96.19 updated.
2. **`wm_su_b0` through AX** (-3): every caller calls `wm_su_band` next,
   which answers in AX..DX, so AX is dead at all three sites.
3. **`[wm_su_bry]`'s "fragment's own top" sentinel 0 rather than 8000h**
   (-2: one in `wm_su_b0`, one at `.nextf`). Equivalence: the test is
   `cmp bry, y1 / jl` (take y1); 0 < y1 takes y1 as 8000h did, and 0 = y1
   takes 0 = y1. It needs every fragment row >= 0: a cache is wholly on one
   display (`vid_span_one`, and `wm_su_ck` refuses a cache whose header
   disagrees), whose VY is 0, MBAR_H or the primary's height. A
   continuation `bry` is a band's last row + 1, >= 1, as before.
4. **The room left in a window as `mov ax, [bo] / not ax`** (-2 against
   `mov ax, 0FFFFh / sub`): `0FFFFh - n` IS `not n`.
5. **`wm_su_take`'s KB as one 32-bit divide**: `([bw]:[bo] - 1) / 1024 + 1`
   with `div cx` instead of a shifted window count added to a shifted
   remainder (-5). The `dec` cannot borrow (n >= 1, the argument the
   comment it replaces already made), and the quotient fits 16 bits for
   any claim under 64MB. Speed: ~+90 clocks once per take (an 8088 `div`
   against two shift ladders), against the `gfx_save` of every row of the
   window that follows - far under 1% of the take.
6. **`wm_su_edge` adds `[wm_su_fbase]` into `[wm_su_rofs]` once** (-4): both
   merges added the two; `wm_su_rofs` has no other reader. Faster (one
   memory add where there were two).
7. **`menu_drop`'s 16bpp refusal (the VESA/MCGA work's +9)** from `mul`'s CF
   (set exactly when DX is not 0) and `cmp ax, 0FC01h / jae`, then the
   shared `call mem_bytes_kb` (-2 against `add`/`adc`/`jnz`/`mov cl`/`shr`).
   Same refusal set (product > 64,512); `mem_bytes_kb`'s `inc` for 0 is
   unreachable (rows >= 1, bytes >= 2).
8. **`EXT_MENU`'s selector flipped** (the VESA/MCGA work's +7/+7): CF = 1 in
   is `menu_popup`'s clamp (`stc`, was `clc`), CF = 0 in is
   `menu_item_xor`'s highlight - which needs no instruction, because the
   `add ax, [menu_y1]` of the cell's row (index*16 + y1, no carry) leaves CF
   = 0 and nothing after it writes CF (**-1**). Both sides in one commit:
   `extmod.inc`'s `ext_e_menu` reads `jnc .xor` (EXTD.DRV, m-wall's file:
   image unchanged, CROSS-FILE below); kernel.asm's `EXT_MENU` comment
   (k-core's file, comment only) and SPEC.md 12.4 / the EXTD entry table
   updated. `mod_gone`'s CF = 1 out is still "one display" for both.

Sum: kern_big -30, kern_emu -30, kern_mega -30, kern_small -26 (no
`menu_drop` VID_EXT arm and no `EXT_MENU` on kern_small).

Gates at the tip: `nice make -j1` (fast tier: 59 passed incl. hotpar,
stkbalance, ovlchk, asmrules), `make small`, `make mega` (red only on
megaseg at the base's 3,394), `checkdocs`.

## REFUSED

* **`wm_su_band` without its SI/DI bank** (-4 in it): `wm_su_take`'s sizing
  loop needs DI (the window, for `wm_su_slot_di`) and its save loop SI (the
  `wm_su_segs` word), so each would bank its own: +4, net 0.
* **`wm_su_bw` kept pre-shifted (x1000h)** (-3 at the ES build): refused for
  item 5, which needs `[wm_su_bw]` as the divide's high word (-5).
* **`wm_su_b0` returning the first band** (b0 falling into `.nextf` with
  fn = -1): -4 there, +2 at each of three loop heads: +2.
* **A `wm_su_b0s` entry that also zeroes `[wm_su_cseg]`** for the take's
  sizing walk: +5 for the -5 of `and word [wm_su_cseg], 0`. Zero.
* **`mem_bytes_kb` entered past its `add`** for `menu_drop` (-1 more):
  `memory.inc` is k-core's and `mem_bytes_kb` pushes CX before the `add`;
  item 7's shape is smaller anyway.
* **`wm_su_dol`/`wm_su_dor` as bytes**: `cmp byte [m], 0` is as long as the
  word form.

## DEFERRED

1. **The zero-initialised band words in `.text`** (`wm_su_fn`, `_bry`,
   `_bw`, `_bo`, `_cseg`, `_fbase`, `wm_su_x1..y2`, ~20 bytes): a section
   move, so not a resident saving; it is ~20 bytes of `kernel.sys` on disk
   if they go to `.bss` (check each is written before it is read; `wm_su_x1`
   and the header run are copied with `rep movsw` as one block - keep that
   order).
2. **`fprog.inc`'s FS_FPG work** (aff48404f, +37 resident on big and small,
   never size-passed; fprog.inc is in no row): `fpg_finish`'s `.lent` bed
   fill (14 bytes + its 5-byte test) may share `fpg_paint`'s bed; `fpg_arm`'s
   `cmp byte [wm_fsfpg], FS_FPG` (5) could be a `test` if `wm_fsfpg` stored
   only the lend bit. Est. -3 to -8. Not read to the end.
3. **`wm_su_try`'s two four-word copies** (`wm_su_s*` <-> `wm_su_b*`,
   24 bytes each): passes 18-20 refused `wm_cpy4` there; with the band walk
   the occlusion block changed - re-price, est. -10 if a `rep movsw` with
   ES = DS can be afforded (ES is the band's window across the walk).
4. **`wm_su_edge`'s `.col` pair** (`mov ax, [x]; mov di, [wm_su_scr];
   [add di, [wm_su_nrow]]; call .col`): `.col` could load DI from
   `[wm_su_scr]` itself (-3), if `wm_su_merge`'s callers keep their SI.
5. The rest of wm.inc (~8.4KB `.text`), menu.inc and dock.inc were NOT read
   routine by routine in this pass beyond the added code and the band walk;
   they were swept by ksp21 (wm/ui/desk) and msp3 (shvid/shmem/shdiskw).

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

* **`kernel/extmod.inc` (m-wall, EXTD.DRV)**: `ext_e_menu`'s first
  instruction `jc .xor` -> `jnc .xor` and its header's two CF lines - the
  module half of item 8, image size unchanged. If m-wall rewrites
  `ext_e_menu`, keep the flipped selector (or revert item 8 whole).
* **`kernel/kernel.asm` (k-core)**: `EXT_MENU`'s comment, CF values only.
* **`memory.inc`'s `mem_bytes_kb` (k-core)**: `add ax, 1023` before
  `push cx` would let a caller that has already range-checked enter past it
  (-1 at `menu_drop`, more if `clip_put` or others want it).

## ROWS TO RUN

The raise cache's band walk (items 1-6): `bigsave`, `mega-bigsave`
(`tests/megaport.txt`: `bigsave`, `bigsave@1m`), `vesasu`, `dispsave`,
`dispband`, `su1bpp`, `paintsu`, `tpsaveu`, `zoomsave`, `wdmenusu`,
`tmselfsu`, `atmenusu`. The menus (items 7-8): `vesaext2` (leg 4b, the
popup on display 1), `vesaext`, `vesamenu2`, `extdmod`, `megaext`,
`boratypemenus`, `gorillasmenu`, `vbtmenu`, `win16megamenu`, `sheetmmenu`.

## DEFECTS FOUND

None.
