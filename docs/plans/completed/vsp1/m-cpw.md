# vsp1 agent "m-cpw" - CPWIDE.DRV, the wide Control Panel

Size pass vsp1, MODULES pass. The [brief](BRIEF.md) gave this agent
CPWIDE.DRV: `kernel/cpwide.inc`, `cpw_drv.inc`, `cpw_thm.inc`,
`cpw_vid.inc`, `cpw_wal.inc`, `cpwkit.inc`, `cpwfmt.inc` and CPWIDE.DAT.
The PACKED file is this pass's judge, so every item was measured packed (lz4,
the near-call filter, as `os88mod.py --wrap lz4` writes it) on kern_big and
kern_mega, and an item that packed larger on either was refused even where it
saved image bytes.

## BASE AND TIP

Assembled, never estimated: the module images out of the built kernels
(`/home/user/vc-logs/vsp1/mods.py`) and, for kern_emu's base, an assembly of
`15e31dc81` with a fresh `cpwdat.bin`.

| CPWIDE.DRV | kern_big | kern_mega | kern_emu |
|---|---:|---:|---:|
| image, base `15e31dc81` | 28,912 | 28,942 | 28,908 |
| image, tip | **28,846** (-66) | **28,866** (-76) | **28,842** (-66) |
| packed file, base | 19,114 | 19,136 | 19,109 |
| packed file, tip | **19,061** (-53) | **19,079** (-57) | **19,057** (-52) |
| scratch (`.modvb`, zeros in the file) | 1,140 throughout | 1,140 | 1,140 |

Of the image, CPWIDE.DAT is unchanged (11,979 bytes; `t_cpwdat` green);
every byte saved is code. The image ends in `align 2` before the DAT, so a
saving can show one byte smaller or larger than its sum.

**Resident kernels: no byte moved.** `secs.py` at the tip reads kern_big
39,946 / 5,006 / 37,396 / 2,213 (text, bss, cold, vga), kern_small and
kern_mega exactly as BRIEF 0.1's base; kern_small assembles none of SPEC.md
135. `make` (fast tier: 59 passed, 0 failed), `make mega` (everything built;
it ends at `os88megaseg`'s 3,394 against 3,382 - the base's reading, not
moved) and `make emu` are green on the tip. `tools/stkbalance.py` over the
six files: 0 unbalanced paths.

**The guard and its headroom.** The guard on CPWIDE.DRV is kernel.asm's
`MODV_SIZE > MOD_MAX_KB*1024` (`MOD_MAX_KB` 31 on KERN_BIG, so 31,744;
`mod_need` refuses a bigger image at run time). At the tip the headroom is
**2,898 bytes on kern_big, 2,878 on kern_mega, 2,902 on kern_emu** (2,802
on kern_mega at the base). No guard with 6 bytes left exists on this
branch: the "12 spare" figure (LEAD-NOTES, `cpwmcga-report.md`) was the
31,732-byte image from before the CPWIDE size rounds. What DID trip the
guard here is a stale `build/emuk/cpwdat.bin` (15,244 bytes, the pre-msp3
format) in the pre-seeded tree: the seeding dated the tracked sources older,
so make did not rebuild it, and the kern_emu assembly came to about 31.7KB
and failed the guard. Deleting that file let `make emu` regenerate it (the
real file is 11,979). Not a defect of the tree; see DEFECTS FOUND.

## TAKEN

Bytes are image / packed, kern_big then kern_mega, measured per item (or per
group where the group was measured as one).

1. **The catalog's two dead range checks** (`cpw_drv.inc`). `cpd_row`
   clamped a record's icon to `CWI16_N` and `cpd_det` its category to
   `CWC_N`. Both fields are this image's own bytes: `tools/cpwdat.py`
   refuses an icon outside 0..`CWI16_N`-1 and a category that is no `CWC_*`
   below `CWC_N`, and `cpd_build` already trusts the category (`shl` by it).
   `cpd_det` also loads the category straight off DI. **-6 / -10 and -6 / -5
   (`cpd_row`); -8 / -10 and -8 / -6 (`cpd_det`).**
2. **`cbw` for small zero-extensions** (`cpw_vid.inc`): the VBE version's
   two halves in `cpv_rbox` (-2 / -4, -2 / -1); `cpv_geo .planar`, a kind,
   `cbw / xchg ax, bx` (-2 / -3, -2 / 0); `cpv_arect`, a radio, and its
   `xor cx, cx / xchg cl, ah` (-4 / -8, -4 / -5). The VBE halves are the
   major and minor numbers (1..3, 0..2): under 128, so `cbw` is exact.
3. **`CLC_OR_STC` tails** in `cpw_dclip` and `cpw_dhit` (`cpwide.inc`), and
   `cpw_close` putting the compact template back with four `stosw` through ES
   = DS (cpw_ev restores ES and DI; DF = 0 as everywhere in the module).
   Group: **-6 / -5, -6 / -5.**
4. **No CSDO, no `mega_csdata` where ES already is the view**: `cpw_open`
   stores `cpw_dseg` through ES (`mov [es:cpw_dseg], es`, the same 5 bytes as
   `[cs:]` on kern_big, and no `CSDO_ENTER` far call on kern_mega), and
   `cpl_toast` drops its `PUSH_CSDATA / pop es` - both its callers come
   straight from `cpw_gate`, which hands the view back. Group: **-2 / -3
   kern_big, -14 / -7 kern_mega.**
5. **`cpw_utoa` with a 0 under the digits** (`cpwide.inc`): the sentinel is
   the NUL, so no digit count and no BX banked (BX still kept, the contract
   unchanged; DI ends at the NUL as before). Marked `STKBALANCE-OK`: the
   pops end on a VALUE, which no static walk follows. **-2 / -3, -4 / -3**
   (the rest of its 5 bytes fell into the align pad).
6. **`cpw_iplan`'s masks two at a time** (`cpwide.inc`): D's two bytes as one
   word store, then G's, with BH free once AL and AH hold the ground - two
   stores where there were four, same values at the same offsets. Once per
   icon, and faster (two fewer memory writes). **-8 / -3, -8 / -5.**
7. **The kit** (`cpwkit.inc`): `cpk_tabhit`'s and `cpk_tbclick`'s exits as
   `CLC_OR_STC` (the row path jumps to the `test`), and `cpk_ds` as one exit
   (`cmp bl, 1 / je / push cs / jb / pop ds / push es / pop ds`). Group:
   **-12 / -14, -10 / -13.**
8. **`cpl_stg`'s solid ground as `mov ah, 11h / mul ah`** (`cpw_wal.inc`):
   the colour in both nibbles, AH = 0, as `cpw_icond` already makes its key
   (a desktop colour is under 16 - THM_DITHER is the one value over it, and
   it takes the other arm). **-6 / -4, -6 / -6.**
9. **`cpl_wtab` stores each run's WIDTH** (`cpw_wal.inc`, the `CPLW` macro
   computes it at assembly) so `cpl_preview` loses a `sub` and an `inc` per
   run. **-6 / -8, -6 / -6.**
10. **`cpt_lit` as `sbb al, al / inc al`** (`cpw_thm.inc`). **-2 / -2 on
    kern_big; 0 / 0 on kern_mega**, where the byte fell into the align pad:
    taken as not larger anywhere, and the pad byte is the next item's.

**Speed** (ksp18 BRIEF 1). No `cpw*` routine is on khp1's hot lists. Item 6
is the owner's measured planar-icon path and is faster (two stores fewer per
icon, the per-pixel loop untouched). Item 7's `cpk_ds` runs once per text run:
the same instruction count on the CS and ES paths, one fewer on DS. Item 9
removes work per preview run. The rest are paths a press or a page change
takes once. No `int 13h` call was added or moved.

## REFUSED

All measured, and refused because the PACKED file grew on at least one
kernel (lz4 already prices a repeated instruction sequence at a few bytes, so
a byte-saving dedupe often loses):

1. **`cpl_es`: a 6-byte routine for the eleven `mov es, [cs:cpw_dseg]`** in
   the Wallpaper page. Image -16, packed **+6 kern_big, +8 kern_mega**.
2. **`cpv_name` as `cbw / mov bx, ax`** (-1 image): packed +2 on kern_mega
   (its image byte fell in the pad).
3. **`cpv_ctlok`'s Force Color arm handing the gate's CF straight to the
   pops** (-2 image): packed +1 on kern_mega.
4. **`cpd_btn`'s index as `cbw / xchg ax, bx`** (-2 image): packed +2 on
   kern_big.
5. **`cpt_hit`'s exit as `CLC_OR_STC`** (-2 image on kern_big, 0 on
   kern_mega): packed +1 on kern_mega.
6. **A shared "content-relative to screen" routine for the three
   four-`add` sites** (`cpw_fill`, `cpk_btns`, `cpt_elems .gray`): about -30
   image, but `cpw_fill` is every page's primitive and a call there is ~1.4%
   of a fill (over the 1% the speed rule allows), and the three runs are
   identical bytes lz4 already matches. Not built.
7. **Re-ordering CPWIDE.DAT's blocks** (measured with the packer, not
   built): the 16x16 or 32x32 icons as a sheet (+56 / +94 packed), column
   major (+93 / +86), the 16x16 block first (+94), the catalog first (+4).
   The owner's order stands.

## DEFERRED

1. **`cpv_rect`'s four table lookups** (~42 bytes, ~-4 possible) as `lodsw`
   pairs: needs a register DI/SI must keep. Measure packed.
2. **`cpw_edge`'s `cmp byte [cp_sel], X` chain** with `[cp_sel]` in BL in
   the drag arm (~-2 image; likely 0 packed: identical 5-byte runs).
3. **`cpt_card`'s `cpt_nm` / `cpt_ntw` tables** (16 bytes) computed from the
   four consecutive names by a walk (~-4 at best).
4. **`cpw_recicon`'s class chain** (25 bytes) as a three-row table (~-5,
   with the `OS88_ZIP` arm kept).
5. **The `cld`s in `cpl_getent`, `cpl_match`, `cpl_preview` and
   `cpv_page`** (1 byte each) once someone confirms DF = 0 at every CPWIDE
   entry (cpw_ev does not `cld`).
6. **A better lz4 parse** for the module (p-sdk's `os88mod.py` / `os88lz`):
   the code is 15.8KB at 89% packed; the DAT 11,979 at 43%.

## WANTS THE OWNER

Nothing. Every pixel and behaviour is the base's.

## WANTS AN ABI BREAK

Nothing. CPWIDE.DAT's format and the module's entry are unchanged.

## CROSS-FILE

None edited outside the seven files. `MOD_MAX_KB` (`kernel/mod.inc`, k-core)
is 31 and CPWIDE.DRV sits 2.9KB under it: no change asked.

## ROWS TO RUN

None run here (the brief allows none). Every change is inside CPWIDE.DRV's
image, on kern_big, kern_emu and kern_mega:

* **The Drivers page** (items 1, 7: the catalog's icon and category, the
  tabs, the table and its bar, the text runs): `cpwdat` (fast, green),
  `cpwide`, `drvcall`, `hddcp`, `lzdrv`, `lzdrv-nohint`, `cpnames`,
  `cpnameshdd`.
* **The Display page** (item 2: the VBE line, the preview's geometry, the
  desktop radios): `vesacp`, `vesafc`, `cpwmcga`, `dispthm`.
* **The shell** (items 3-6: damage clipping, the close, the status line's
  numbers, the icons' planar path): `cpwide`, `cpface` rows, `colorpresets`,
  and a look at the page list's and header's icons on VGA.
* **The Theme page** (item 10): `colorpresets`, `dispthm`.
* **The Wallpaper page** (items 4, 8, 9: the toast, None's solid ground, the
  preview's window): `deskwall`, `wall360`, `wallbrowse`, `wallimp`,
  `wallimpxt`, `walljit`, `wallui`.
* **kern_mega** (item 4's open without CSDO): `megamodcache` and the
  kern_mega rows that open the wide panel.
* **A pixel check**: the Wallpaper preview with None selected on a solid
  theme, and the preview's miniature window, before and after.

## DEFECTS FOUND

None in the tree. One in the pre-seeded worktree: `build/emuk/cpwdat.bin`
was the pre-msp3 15,244-byte file, newer than the (back-dated) sources, so
`make emu` kept it and the kern_emu assembly failed `MOD_MAX_KB`'s guard.
Any seeded tree should drop `build/*/cpwdat.bin` (or touch
`tools/cpwdat.py`) before building kern_emu; the coordinator's base
`base-secs.txt` "kern_emu could not measure" is likely the same file.
