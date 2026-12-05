# msp3 agent "modctrl" - CTRL.DRV, KEYBOARD.DRV, SERIAL.DRV, WIN95.DRV, EXTD.DRV, DOCK.DRV

kern_mega size pass 3, branch `msp3-modctrl`, cut from `33356f648` (the
brief is `1246e1a31`). Scope (BRIEF.md): `ctrl.inc` and every `.modc`/`.modu`
hunk of `driver.inc`, `desksc.inc`, `desk.inc`, `dock.inc`, `fdlg.inc`,
`shutdown.inc`, `vidsel.inc` and `wm.inc`; `cpwlay.inc` and `pc1video.inc`;
KEYBOARD.DRV (`keyboard.inc`'s `.modq` half, `keyfont.inc`,
`keyfont-data.inc` and `keymaps.inc`); SERIAL.DRV (`serial.inc`); WIN95.DRV
(`winmod.inc`); EXTD.DRV (`extmod.inc`); DOCK.DRV (`dockmod.inc`).

All of this pass is in module images. No resident byte moved on any kernel.

## BASE AND TIP

**Resident kernels.** Measured with `tools/kernsize.py --json --build <dir>`
against `/tmp/msp3/base-<k>.json`, with `/tmp/msp3/secs.py` on each
`kernel.map`, and with `os88rdiff` on each arm:

- **kern_big, kern_emu:** every field is identical to the base.
- **kern_small:** every section is identical to the base (`secs.py`). Its
  only changes are inside CTRL.DRV and SERIAL.DRV, which are listed below.
- **kern_mega:** every field is identical to the base, except that the built
  map's `.text` reads 45,231 where the recorded base reads 45,219. That +12
  is not this branch's:
  - `os88rdiff kernel 33356f648 . -D KERN_MEGA` finds no `.text` routine
    changed. It assembles both sides itself, with the same generated
    includes (`--build build/megak`) and the same pass-2 `KZ_*` defines.
  - Its BASE side assembles to `.text` 45,231 as well.
  - The recorded 45,219 therefore came from a different input. It is not a
    byte this diff adds, but the coordinator should re-measure the base in
    the merge tree.

kern_mega's figures that do not move:

| quantity | value |
|---|---:|
| `.bss` | 5,217 |
| `.cold` | 52,576 |
| `.lowbss` | 5,602 |
| `.vgabuf` | 336 |
| `.mega` | 24,848 (+1,510 scratch) |
| `.boot2` | 3,156 |
| `.ovl` | 3,274 |
| `KERN_SIZE` | 141,312 |
| `mres` | 61,952 of 68,096 |

**Module sections** (`os88rdiff`, `secs.py`):

| section | mega | big | emu | small |
|---|---:|---:|---:|---:|
| `.modc` (CTRL settings core) | 3,554 -> 3,525 (-29) | 3,366 -> 3,343 (-23) | 3,355 -> 3,332 (-23) | 258 -> 257 (-1) |
| `.modu` (CTRL panel) | 15,271 -> 15,135 (-136) | 15,226 -> 15,110 (-116) | 15,191 -> 15,075 (-116) | 6,135 -> 6,113 (-22) |
| `.mods` (SERIAL) | 1,152 -> 1,084 (-68) | 1,062 -> 1,042 (-20) | same as big | 1,062 -> 1,042 (-20) |
| `.modw` (WIN95) | 1,640 -> 1,624 (-16) | 1,599 -> 1,590 (-9) | same as big | - |
| `.modk` (DOCK) | 2,303 -> 2,298 (-5) | 2,232 -> 2,227 (-5) | same as big | - |
| `.modx` (EXTD) | 2,622 -> 2,613 (-9) | 2,681 -> 2,679 (-2) | same as big | - |
| `.modq` (KEYBOARD) | 3,943, unchanged | 3,879, unchanged | 3,879, unchanged | 3,879, unchanged |

**Module images and files.** Each cell is the unpacked image, then the packed
file, measured with `/tmp/msp3/mods.py`. CTRL.DRV ships plain on
mega, big and emu (SPEC.md 2.8.7), so on those kernels its file is the image.

| module | mega | big | emu | small |
|---|---|---|---|---|
| CTRL.DRV | 18,825 -> **18,660** (-165) / plain | 18,592 -> **18,453** (-139) / plain | 18,546 -> **18,407** (-139) / plain | 6,393/5,966 -> **6,370/5,944** (-23/-22) |
| SERIAL.DRV | 1,152/991 -> **1,084/974** (-68/-17) | 1,062/962 -> **1,042/951** (-20/-11) | same as big | same as big |
| WIN95.DRV | 1,640/1,358 -> **1,624/1,356** (-16/-2) | 1,599/1,340 -> **1,590/1,340** (-9/0) | same as big | - |
| DOCK.DRV | 2,303/2,063 -> **2,298/2,050** (-5/-13) | 2,232/2,030 -> **2,227/2,017** (-5/-13) | 2,232/2,029 -> **2,227/2,016** (-5/-13) | - |
| EXTD.DRV | 2,622/2,414 -> **2,613/2,415** (-9/**+1**) | 2,681/2,450 -> **2,679/2,452** (-2/**+2**) | 2,681/2,459 -> **2,679/2,461** (-2/**+2**) | - |
| KEYBOARD.DRV | 3,943/2,534, unchanged | 3,879/2,502, unchanged | same as big | same as big |
| **total** | **-263 / -31 packed** | **-175 / -22 packed** | **-175 / -22 packed** | **-43 / -33** |

In the totals, CTRL.DRV's change counts in both columns on mega, big and emu,
because its file is its image.

No module's 512-byte `mod_need` claim granule moved. On mega, for example,
CTRL stays at 18,944 and EXTD at 3,072.

## TAKEN

Four code commits. Byte counts are image bytes per kernel; "all" means
mega, big, emu and, where the code exists there, small.

### `d23fdae42` CTRL.DRV: twenty-one small reads in the panel image

mega -95, big/emu -89, small -20 (packed -17).

- `cp_drv_linex`: dropped four push/pop pairs around `cp_brun` and
  `font_width`, which keep every register the line needs. `font_run`
  clobbers only flags and `gfx_color`; `font_width` clobbers only AX.
  -8, all kernels.
- `cp_time_click`: the `cmp byte [clk_h12],0` is now the preceding `xor`'s
  ZF. -5.
- `cp_pc1_glyphs`: `cmp [drv_cfg+CFG_PC1],60 / mov ax,OS88UI_GRADIO / call
  cp_gnz`. -8.
- `cp_v2r`: loads `cp_hide` into CL once and walks it with `shr cl,1 / jc`.
  -4.
- `cp_key_sample`: a dead `xor cx,cx`. -2.
- `cp_sched_click`: `dec ax` in place of `mov al,0`. -1.
- `cp_onup_x`: dropped a bx save around `cp_setdown`, which preserves all
  registers. -2.
- `cp_dwide` and `cp_lscroll`: SKIPCY1 tails. -1 each.
- `cp_pick`: a new skip byte, `CP_SKIPNC1` (0x72, `jc` where CF=0 is
  proved). -2.
- `cp_lvis`: a `cmc` form. -2.
- `cp_lfix`: a signed clamp. -5.
- `cp_fdstg`: the count stays in AL. -3.
- `cp_drv_mem1` and `cp_drv_mempar`: reuse `cpg_drvmem`. -9.
- `desksc.inc` `sc_m_new`: its tail joins `sc_m_move.place`. -15.
- `desksc.inc`: three `lea reg,[cs:cpc_buf..]` become `CPOFF`, which is
  `mov reg, imm`. -3.
- `driver.inc` `CFG_SAVE _ser`: the signature copy uses `cs lodsb`, and
  `%%rec` reads with `cs lodsw` (relies on CH=0, which is proved). -8.
- `cpc_fdtest`: its four KSEG sites on mega share `cpc_k1dx`, `cpc_k0di`
  and `cpc_kgo`, which are mega-only. Off mega, `CPC_KSEG` is a plain
  `mov sreg,reg`. -27 mega.

### `e7769ea0b` CTRL.DRV: CPKRECT and CPSTAGEN, `cp_dfseg`, three CSDO runs

mega -70, big/emu -50, small -3/-5.

- `CPKRECT` / `cp_krecti`: `call cp_krecti / dw l,t,r,b` falls into
  `cp_krect`. Six sites. On KERN_BIG only; small keeps the explicit movs.
- `CPSTAGEN` / `cp_stagen`: `call cp_stagen / dw table` with AL as the
  index, falling into `cp_stage`. Six sites: `cp_wal_path`, `cp_vid_rows`,
  `cp_vid_mode`, `cp_time_paint`, `cp_snd_paint` and `drv_errstg`. Small
  expands it inline.
- `cp_stage`: `cs lodsb`.
- `cp_dfseg`: shared by `cpg_line` and `cp_drv_name`. `cpg_line` also gets
  a `CP_SKIPNC1` tail.
- One CSDO run each in `cp_key_key .put`, `modc_e_shutdown` (DX is loaded
  before the run) and `sd_confirm`.
- `cp_vid_vxlabel .decx`, `clk_fld_str .mer` (`mov ah,'M' / mov [bx],ax`)
  and `cp_time_fld .box` (`lea ax,[si-2]`).

### `c3f9df248` SERIAL.DRV and WIN95.DRV: refusal chains, CSDO runs, `wn_mark`

SERIAL mega -68, others -20. WIN95 mega -16, big/emu -9.

- `srl_body` and `srl_open`: the refusals become `mov al,N / SKIPF2` chains
  ending in one `cbw / stc / ret`.
- `srl_open .take`: the lease's eight stores and the PIC read-modify-write
  are one CSDO run. `mou_seen` and the mask are read before the run. The
  routine already holds `cli` (`srl_api`).
- The UART save is one run.
- `.wblk` and `.rblk` use `push es / pop ds`.
- `wn_by`: the `+1` moves into the constant, which drops two `inc bx`.
- `wn_blit`: `cs lodsw / xchg al,ah`.
- `wn_mark`: one CSDO run replacing two, in `wn_stick` and `wn_track`.

### `3508b7283` DOCK.DRV and EXTD.DRV

- DOCK: `dkx_px_hit` ends `stc / SKIPCY1 / clc`. `dkx_rect_ab` and
  `dkx_draw_tile` each use one `lea`. -5 all.
- EXTD: `ext_lfset` is one CSDO run replacing the two in `ext_zarm` and
  `ui_drag_size`. mega -9, big/emu -2. **The packed file grows +1 on mega
  and +2 on big/emu.** This is msp2's near-door finding: lz4 had stored the
  repeated stores for nothing. It is kept because RAM is what mega asked
  for, and no claim granule or disk cluster moves. A reviewer who weights
  the file is free to revert it, at +9/+2 image, -1/-2 file.

### Free file

**TAKEN (free file):** `tools/os88ovlchk.py`, which is in no row. I
registered `CPOFF` and `CPSTAGEN` as MODSTAGE `use` macros so the gate reads
their operands.

### Speed and safety

- **Speed:** no hot path changed. `kbm_isr`, the rest of KEYBOARD.DRV and
  SERIAL's `srl_pump` IRQ are byte-identical. Four paths pay about one near
  `call`+`ret` (≈11 µs on the 8088):
  - `wn_track` (`wn_mark`): once per drag motion event under the Win95
    theme.
  - `ext_zarm` and `ui_drag_size` (`ext_lfset`): once per arm or drag
    step.
  - `cp_krecti` and `cp_stagen`: on panel paints, which already make
    `gfx_*` calls costing ~756 µs each.
- **Disk:** no int 13h call was added or removed.
- **8086:** no 286 instruction anywhere in the diff (coordinator's review
  finding). None of these files switches `cpu`, so every byte assembles
  under `kernel.asm`'s `cpu 8086` with `-w+error`. That includes the
  mega-only `cpc_k*` helpers, so the 8088 real-mode run of kern_mega and its
  CTRL.DRV is covered by the assembler.

## REFUSED

- **`desksc.inc` `sc_m_ser` / `sc_m_lnk` `lodsb`** (-2): `os88ovlchk`
  refuses a bare `lods` in `.modc` because DS is the kernel. `cs lodsb` has
  no gain there.
- **A near door (a CSDO helper) in packed modules for one-site runs**: msp2's
  arithmetic stands. The 6-byte `push ds / call far` packs for nothing, and
  a near call's displacement does not. Two-site runs were taken (`wn_mark`,
  `ext_lfset`) where the image gain was 9-16 bytes on mega.
- **`cp_ctl0` helper**: two sites, net 0.
- **`klm_eaten2` tail merge (KEYBOARD)**: beyond short reach on the
  keystroke path. A near `jmp` costs a byte and cycles on the hottest
  module path. 0 net.
- **`klm_control_key` restructure**: no gain, and hot.
- **`VSW_EQUIP` read-modify-write (`vidsel`, .modu)** (-1): it would expose
  an intermediate BDA equipment state to an ISR. Behaviour is not
  provably identical.
- **`EXF_SYNC` (extmod/ctrl)**: no shorter form.
- **`wn_hit` and `dkx_live_hit` refusal chains**: 0 net. Their refusals are
  already one byte each.
- **`DRV_ATTACH` `rep movsw`** (-2 per expansion, x3): the expansions are
  cross-owner (bootonce, moddisk), ES is not proven, and string instructions
  are banned inside a CSDO run.
- **`wnx_set` `stosw`**: ES is unknown at that site.

## DEFERRED (pass 4's list, estimates)

- **CTRL.DRV `cp_brw_done` `jmp short .out` tail** (-1): the pattern differs
  per arm. Each arm needs its own edit.
- **CTRL paint paths: more `CPKRECT` sites** whose operands are not all
  constants (`cp_vid_*` and `cp_snd_*` frames). Needs an inline-word form
  with a register base, about -3 per site and maybe -20 in all. Weigh the
  helper's cost.
- **`.modu` constant `os88ui_*` button rectangles**: one table-driven
  painter in place of per-button `mov`/`call` blocks. Estimated -60 to -120
  on every kernel. Layout must stay pixel-identical, so this needs a
  `btncp` / `cpup` / `cpnames` A/B before it is taken.
- **CSDO runs across `call`s in CTRL**: several routines open and close two
  or three runs around a call (`cp_time_*`, `cp_snd_*`, `cp_key_*`). Loading
  DS once per routine (msp1/shared.md DEFERRED 1) would need the called
  kernel routines to be proven not to read DS-relative kernel data. Est.
  -4 per merged pair on mega, -40 to -80 total. Off mega it is 0.
- **KEYBOARD.DRV `keymaps.inc` tables**: the layout tables are
  byte-for-byte data. A run-length or delta form of the shared ASCII rows
  could save an estimated ~150-300 image bytes (unverified) per kernel at the cost of a small expander
  in the layout-switch path (not the ISR). It changes the KEYBOARD.DRV image
  layout, but no ABI, because the tables are private. Needs a
  `kbdlayouts` / `kbdlayoutfont` A/B.
- **`keyfont-data.inc` glyph strips**: they could share rows with the
  system font. Est. -100 to -200 (unverified). Same A/B.
- **SERIAL.DRV `srl_close`**: mirrors `.take`'s stores. A shared "write
  lease" run with a flag would save ~-10 on mega, 0 off mega.
- **WIN95.DRV `wn_stick` / `wn_band` geometry**: three near-identical
  rectangle computations, -6 to -12.
- **DOCK.DRV `dkx_hit` / `dock_timer_tick`**: the auto-hide timer's
  compares against `[CSEG ...]` could load one register first. -4 to -8 on
  mega.
- **EXTD.DRV `exk_*` entry bodies**: CSDO runs split by
  `vid_*`/`wm_*` calls. -6 to -10 on mega if a run can span them (same
  proof as above).

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

These are CTRL/EXTD code expanded in files this agent does not own:

- **`pc1video.inc`'s `clc / jmp / stc` -> a skip byte** (-1 per expansion).
  The macro also expands as `bpc1` in `driver.inc`'s `.boot3b` (bootonce),
  which needs a `db` form there. Owners: bootonce and me, together.
- **`DRV_ATTACH` `bdl` / `hdl` expansions** (bootonce, moddisk): -2 each,
  if ES can be proven there and `rep movsw` used.
- **`CFG_SHARED` `ovc`** (bootonce): the same `cs lodsw` copy I took in
  `CFG_SAVE _ser`. -4 to -8.
- **Macro bodies of `VSW_*`, `VID_APPLY`, `DOCK_APPLY`, `DESK_ROWCALC`,
  `WM_REFIT` and `OS88UI_BTN_BODY`** (shvid and the others that own their
  `.text` arms): every `.modu` expansion shrinks with the body.
  Not estimated per site.
- **`clockw.inc`** (shmem): `clk_fld_str`'s sibling formatter has the same
  `mov ah,'M' / mov [bx],ax` shape. -2.
- **`tests/megaseg.txt`, kernsize baseline**: not edited, per the brief.

## ROWS TO RUN (named, not run)

The rows were checked against `tests/suite.py`. They are grouped by what
changed.

| group | rows |
|---|---|
| CTRL panel and settings core | `cpup`, `cpnames`, `cpnameshdd`, `btncp`, `cplistrow`, `cpwide`, `vesacp`, `dtwrite`, `dtfield`, `rtcladder` (QEMU: the RTC write half), `fddpage`, `cylrun`, `drvscroll`, `drvmem`, `drvup`, `sndmove`, `covoxcp`, `pc1video`, `wall`, `wallbrowse`, `kbdsettings`, `kbdsettings-small`, `vidext`, `dualcheck` |
| desk shortcuts | `desksc` |
| shutdown | `shutdown`, `vesashut` |
| SERIAL | `serlease`, `mousess` |
| WIN95 | `thm95`, `dispthm` |
| DOCK | `dockmodule`, `dockpos`, `dockmark`, `deskdock` |
| EXTD | `extdmod` |
| host gates (`make` already ran the fast ones) | `cswrite`, `ovlchk`, `stkbalance`, `moddrop`, `kernmods`, `lzmod`, `megamod` |
| kern_mega's ports | the `megaport` entries of `shutdown`, `cpup`, `cpnames`, `dtwrite`, `dockmodule`, `thm95`, `btncp` and `desksc` |
| small's arm | `small128`, `kbdsettings-small` |

`buildmatrix` is not needed: no knob arm was touched.

## GATES RUN (per commit)

- `nice make -j1 mega`, `nice make -j1` (fast tier, 56 passed / 0 failed),
  `nice make -j1 emu`, and `small` where it was touched (batches 1-3).
- `os88ovlchk`, inside `make`.
- `tools/stkbalance.py` over the touched files, base against tip: the same
  pre-existing paths on both (`drv_owns_seg_x`, `stik_boot`, `wn_title`'s
  tail `jmp`). Nothing new.
- `python3 tools/checkdocs.py` after `git add`.

## DEFECTS FOUND

None in the code.

One measurement discrepancy, already stated in BASE AND TIP: the recorded
kern_mega base `.text` 45,219 does not reproduce. `os88rdiff` assembles base
`33356f648` to 45,231 with this tree's generated includes and the same
`KZ_*` defines.
