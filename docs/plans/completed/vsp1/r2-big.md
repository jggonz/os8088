# vsp1 round 2 / r2-big: kern_big's resident bytes outside the VESA/MCGA files

Branch `vsp1-r2-big`, base `0a98cf033` (round 2's brief on `96b485bc2`, round
1 merged). Files: every resident file outside r2-move's row (ROUND2.md). Every
figure below is ASSEMBLED: `tools/os88rdiff.py kernel <base> . [-D ...]` at
one build number while iterating, and `/home/user/vc-logs/vsp1/secs.py` after
`nice make -j1`, `make small`, `make mega` and `make emu` at the tip.

## BASE AND TIP

| kernel | `.text` | `.bss` | `.cold` | `.vga` | `.lowbss` | resident delta | `KERN_SIZE` |
|---|---:|---:|---:|---:|---:|---:|---:|
| kern_big base | 39,890 | 5,004 | 37,377 | 2,213 | 5,358 | | 95,744 |
| kern_big tip | 39,846 | 5,004 | 37,369 | 2,213 | 5,358 | **-52** | 95,744 |
| kern_emu base | 40,065 | 4,972 | 37,241 | 2,213 | 5,358 | | 95,744 |
| kern_emu tip | 40,021 | 4,972 | 37,233 | 2,213 | 5,358 | **-52** | 95,744 |
| kern_small base | 28,929 | 2,795 | 20,452 | - | 2,868 | | 56,832 |
| kern_small tip | 28,883 | 2,795 | 20,444 | - | 2,868 | **-54** | 56,832 |
| kern_mega base | 45,248 | 5,227 | 50,076 | - | 5,602 | | 135,168 |
| kern_mega tip | 45,210 | 5,227 | 50,068 | - | 5,602 | **-46** | 135,168 (`mres` 61,952) |

`.vgabuf`, `.ovl`, `.boot2`, `.boot3`, `.mega` and every module image are
byte-identical on every kernel (`os88rdiff` shows no `.mod*` size line; the
module headers listed as "changed" differ only by `MOD_STAMP`/layout equs).
No rung moved on any kernel - bytes, not rungs.

**megaseg reads 3,374** (base 3,368, allowance 3,382: `make mega` green). It
ROSE by 6 because kern_mega saves 6 bytes fewer than kern_big here (TAKEN 2
stays a routine on kern_mega, see there: 4; the auto parity pads fall
differently: 2) - the overhead is a difference, so a saving taken on both
kernels but smaller on kern_mega raises it without kern_mega growing. Flagged
for the coordinator (CROSS-FILE).

**Hot parity**: `t_hotpar` green on kern_big and kern_small at the tip (the
fast tier of both gate builds); `os88rdiff --hot-file` with kern_big's list
shows every pinned routine `same` at an even shift but `kbm_isr` (changed on
purpose, TAKEN 2: a call/ret fewer, so faster) and `ui_task` (changed on
purpose, TAKEN 7: a call/ret fewer, the insertion EVEN so its body's own
parity is kept past the site). kern_mega's `kbm_isr` is byte-identical.

## TAKEN

Two commits: `9f1d91c8e` (items 1-6) and `59e845f8d` (items 7-9).

| # | item | file(s) | big | emu | small | mega |
|---|---|---|---:|---:|---:|---:|
| 1 | `fm_dgxor` and the chevron fill call `ct_cw_mem_disp` (the `.cold` door) instead of `call KERNEL_SEG:cw_mem_disp` - k-core's CROSS-FILE | files.inc | `.cold` -4 | -4 | -4 | -4 |
| 2 | `kbm_shf` written in at `KBM_SCAN`'s keypad-5 test, its one resident caller (`.boot3m` has its own `kbmi_shf`). On kern_mega the selector load makes the body 3 bytes longer and `kbm_isr`'s own branches past it relax (+3), so kern_mega keeps the routine (byte-identical there). SPEC.md 9.6.x table rows and two sentences follow | mouse.inc, SPEC.md | `.text` -4 | -4 | -4 | 0 |
| 3 | `ui_bill` moved from ui.inc to just above `inst_charge` in instance.inc: its `call inst_charge / .out: ret` becomes a fall-through, and the unowned exit is `inst_win_owner.out`'s `ret` just above. Moved as a whole (54 -> 50 bytes) so every hot routine moves by an even amount | instance.inc, ui.inc | `.text` -4 | -4 | -4 | -4 |
| 4 | `wm_su_edge`'s edge columns: DI = `[wm_su_scr]` loaded once (`.col` keeps DI: gfx_save keeps every register), each column read off its own `sub`'s ZF (`mov` keeps it) instead of `cmp word [..], 0` later, the right column `add di, [wm_su_nrow]` - k-wm DEFERRED 4, wider | wm.inc | `.text` -12 | -12 | -12 | -12 |
| 5 | `fpg_bed`: `fpg_finish`'s lent-cell bed and `fpg_paint`'s bed were the same five instructions; one routine, `.lent` IS it (`jc fpg_bed`) - k-wm DEFERRED 2 | fprog.inc | `.text` -11 | -11 | -11 | -11 |
| 6 | `and word [m], 0` for `mov word [m], 0` where the flags are dead: `wm_dmg_fs`, `wm_dmg_j`, `wm_dmg_stwin` (each followed by a call or a compare), and the watchdog's `wm_clip_n` (sched.inc) | wm.inc, sched.inc | `.text` -4 | -4 | -4 | -4 |
| 7 | `ui_loc_gate` written in at its one call (`.locgate`, ui_task's bar press). 19 bytes for a 3-byte call: +16, EVEN, so `ui_task`'s own loops keep their parity past the site; faster by a call/ret on every bar press | ui.inc | `.text` -4 | -4 | -4 | -4 |
| 8 | `wm_dc_done` written in at its one call, `ui_drag`'s tail: `ui_drag` clobbers every register and `.yield` reads no flag, so the `pushf`/`push bx` bank goes with the call (27 -> 19) | wm.inc, ui.inc | `.text` -8 | -8 | -8 | -8 |
| 9 | `fm_staty2` loads DI first and FALLS INTO `fm_stat_row`, its one caller (`fm_stat_row` reads no DI and keeps it, `kentc_di`) | files.inc | `.cold` -4 | -4 | -4 | -4 |
| | auto parity pads (`times (($-$$) & 1) nop` in `toast_owner_gone` / `dsk_img16` and their kin) | | +3 | +3 | +1 | +5 |
| | **sum** | | **-52** | **-52** | **-54** | **-46** |

Speed: every item removes instructions from its path or is off any hot path
(items 1, 5, 9 are once per drag frame / widget paint / prompt). Items 2, 3,
7, 8 remove a near call and a `ret` each (~30 clocks) from IRQ1's keypad-5
test, every billed callback, every bar press and every drag drop. Item 6:
`and m16, imm8` is a byte shorter than `mov m16, imm16` and on the 8088's
fetch floor no slower. No `int 13h` call added, no disk path touched (item 9
is a prompt painter). Stack: items 2 and 8 are shallower (no call frame);
`stkbalance` green.

## REFUSED

* **`dws_hload` written in** (k-disk DEFERRED 2, -1 `.cold`): built; it puts
  an odd +5 in `dsk_fatw_pick` ahead of `dsk_next_clus_x` (hot, pinned), so
  it costs a pad: 0.
* **`wm_dmg_shadowed` written in at `wm_dmg_wins`** (-8 by size): built;
  two `jz/je .mnext` branches above it then relax (+6), leaving -2, and the
  common "not visible / mine" skip of the per-window damage loop gains a
  jump. Taken back out.
* **`wm_su_try`'s two four-word copies** (k-wm DEFERRED 3): through
  `wm_cpy4` it is -26, through an inline `rep movsw` ~-20 - both are
  LAST-DROP-BYTES 7.10's S3 set, HELD BY THE OWNER for cycles (ksp17, ksp20
  refused it the same way). Not re-proposed.
* **`inst_icon_ptr`'s row fill as `rep stosw`** (k-core DEFERRED 4, -3): ES
  is not DS at either entry (DOCK.DRV's `dkk_inst_icon_ptr` far door, and
  `db_tile` in the middle of a draw), so it needs `push ds / pop es` and an
  ES bank: +1 net.
* **`kl_release_inst` written in at `inst_rel_rec`** (-4): `tests/
  kbdlayoutabort.py` breaks on the symbol; a global label at the site would
  end `inst_rel_rec`'s locals. Not worth a test change.
* **`fm_brect` banking AX itself** for its two callers' `push ax/pop ax`: 4
  against 4 (two exits).
* **`fpg_arm`'s `cmp byte [wm_fsfpg], FS_FPG` as `test`** (k-wm DEFERRED 2):
  both are 5 bytes.
* **`fnt_unlazy`'s `call cur_unlazy / ret` as a tail jump**: `cur_unlazy` is
  out of short reach and `.out` is shared, so 0.
* The `cmp reg16, 0FFFFh` sweep (k-disk DEFERRED 6) over every resident
  section: no site left - round 1 took them; the one `cmp ax, LZ_ESC` reads
  AX at both targets.
* `wm_clip_clear`'s `mov word [wm_clip_n], 0`: its header requires it to be
  flag-free (a kern_small caller sits between a veto and its `jc`).

## DEFERRED (estimates, labelled)

1. **The single-caller routines** - 201 near-called-once labels in
   `.text`/`.cold`/`.vga` on kern_big (my scan's list, false positives
   included: fall-through entries and second labels are counted as one
   caller). Read and taken or refused here: 12. The rest are each ~-4 where
   the callee ends in a `ret` and nothing falls into it; many sit in
   files.inc/disk.inc `.cold`, where an odd change in front of the pinned
   `dsk_*` hot routines needs pairing. Est. -40..-80 over all kernels.
2. **`dws_hload` paired** with any other odd `.cold` byte in disk.inc ahead
   of `dsk_next_clus_x` (-1, then no pad).
3. **The two auto parity pads** (`toast_owner_gone`, `dsk_img16`) each come
   back for one more odd byte saved in front of them in `.text` (-1 each).
4. **`wm_dmg_shadowed` written in with `.mnext` reachable** - if `wm_dmg_wins`
   is re-laid out so the two skips keep rel8 (-8).
5. k-wm DEFERRED 1 (zero-initialised band words in `.text` -> `.bss`) is a
   section move: 0 resident, ~20 bytes of `kernel.sys` - for a disk pass.

## WANTS THE OWNER

* **REFUSED BY THE OWNER, and not new** (2026-12-06: *"its been declined
  many times. The user can't have to put in a disk, in order to do disk
  operations, on any system where we expect them to be using more than one
  disk"* - kern_small's exception alone; CLAUDE.md's module rule now says
  so). As it was written:
* **`FILECP.DRV` and `FDLG.DRV` on kern_big too** (kern_small's shape,
  SPEC.md 22.3.0, 38.0): kern_big carries the file copy (`fcp_*`, ~1,653
  `.cold` + ~153 `.bss`) and the chooser (`fdlg_*`, ~973 `.cold`, 38
  `.text`, 28 `.bss`) resident - about **2.8KB**, by the map's symbol spans.
  The price is kern_small's: a module read off the SYSTEM disk on the first
  copy / chooser of a session, and on a one-drive machine a swap to the
  system disk while the user's disk is the one in the drive - which is why
  SPEC.md 2.8 keeps them resident on kern_big. Not built.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

* **coordinator / megaseg**: 3,374 at this tip against 3,368 at the base
  (allowance 3,382; green). Rises by 6 with no kern_mega growth (BASE AND
  TIP). If round 2's merge needs it back under 3,368, TAKEN 2's kern_mega arm
  is +4 of it.
* **r2-move (`vga12.inc`)**: `gfx_blit1`'s `.cemit` (the 1-px run fill in
  `.cold`) far-calls `KERNEL_SEG:cw_gfx_fill` where `ct_cw_gfx_fill` exists:
  -2 `.cold`, every kernel (k-core's note named it too).
* **r2-move (`menu.inc`)**: k-wm's `mem_bytes_kb` idea stands - entered past
  its `add ax, 1023` from `menu_drop` (-1); `memory.inc` is mine, the call
  site theirs.
* **m-ctrl2**: no edit in `mod.inc`'s module load path or `diskw.inc`'s
  `dskw_rbody` on this branch (the `dws_hload` trial touched `diskw.inc`
  elsewhere and was reverted before any commit).

## ROWS TO RUN (named, not run)

* Disk window drag outline and chevrons (1, 9): `fmthumb`, `fmarrows`,
  `fmbtn`, `fmcommit`, `fmrefuse`, `fmtlow`, `fmtpair`, `fmtreach`,
  `dragui`, `fdlgdrop`, `dispfit`.
* Keyboard pointer / keypad 5 (2): `kbmadopt`, `kbdburst`, `kbdpreempt`,
  `kbd4f`, `vesakbd`, `kdkbd`.
* Billed callbacks (3): `tmload`, `tmowner`, `tmgraph`, `tmdmg`, `cpup`,
  `gbcpu`, `cycpu`.
* Raise-cache edges and drag cache (4, 8): `bigsave`, `dispsave`,
  `dispband`, `su1bpp`, `paintsu`, `tpsaveu`, `zoomsave`, `tmselfsu`,
  `wdmenusu`, `atmenusu`, `vesasu`, `dispdrag`, `deskdrag`, `wddrag`,
  `skiesdrag`, `mega-bigsave` (megaport).
* File widget (5): `fpgnotch`, `fpgcold`, `fpgop`, `toastfpg`, `toastbar`,
  `sbar`.
* Damage repaint (6): `dispclose`, `dispclose-small`, `dispdrag`,
  `tmrepair`, `tmdmg`.
* Locator bar press (7): `boratypemenus`, `gorillasmenu`, `hibernate`,
  `hibernatem`, `hdboot`.
* `hotpar`, `stkbalance` (fast, passed); `buildmatrix` (the `NODRAGCACHE`
  and `NOCURDISK` knobs pass through items 8 and 5).

## DEFECTS FOUND

None.
