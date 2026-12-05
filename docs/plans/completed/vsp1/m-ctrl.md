# vsp1 agent "m-ctrl" - CTRL.DRV (and why it ships plain), KEYBOARD.DRV

Size pass vsp1, MODULES, branch `vsp1-m-ctrl`, cut from `15e31dc81` (the
brief) on base `5a9028e81`. Scope (BRIEF.md section 2): `ctrl.inc` and every
`.modc`/`.modu` hunk (`desksc.inc`'s `.modc`, `clockw.inc` as `ctrl.inc`
includes it), and KEYBOARD.DRV (`.modq`). One code commit, `1f58e095c`.

**No resident byte moved on any kernel.** Every change is inside CTRL.DRV's
image.

## BASE AND TIP

Resident sections (`/home/user/vc-logs/vsp1/secs.py`, after the builds)
are identical to the base table in BRIEF.md 0.1 on kern_big, kern_small and
kern_mega. `KERN_SIZE` big 95,744, small 56,832, mega 135,680 and `mres`
61,952 are unchanged. kern_emu: `make emu` fails AT THE BASE (DEFECTS FOUND),
so it was measured with `os88rdiff -D KERN_BIG -D KERN_EMU` against the
base. Its result is kern_big's, section for section.

Module sections (`os88rdiff kernel HEAD .`, each arm):

| section | big | emu | mega | small |
|---|---:|---:|---:|---:|
| `.modc` (settings core) | 3,344 -> 3,339 (-5) | -5 | 3,506 -> 3,501 (-5) | 257, unchanged |
| `.modu` (panel) | 15,476 -> 15,435 (-41) | -41 | 15,697 -> 15,659 (-38) | 6,109 -> 6,106 (-3) |
| `.modq` (KEYBOARD) | unchanged | unchanged | unchanged | unchanged |

**CTRL.DRV, the file on the disk** (`mods.py`). On big, emu and mega the
file IS the image (it ships plain, see Q1):

| kernel | image | file | sectors | clusters moved |
|---|---:|---:|---:|---|
| kern_big | 18,820 -> **18,774** (-46) | same as image | 37 -> 37 | none |
| kern_emu | -46 (assembled, not built: see DEFECTS) | same as image | 37 | none |
| kern_mega | 19,203 -> **19,160** (-43) | same as image | 38 -> 38 | none |
| kern_small | 6,366 -> **6,363** (-3) | 5,935 -> **5,933** (-2, lz4) | 12 | none |

KEYBOARD.DRV: unchanged everywhere (3,879/2,502 big and small, 3,895/2,510
mega). No disk's cluster count moves: the CTRL.DRV savings sit inside its
last sector on every geometry. The `mod_need` claim granule (512) does not
move either: big 18,944 and mega 19,456, bss included.

The megaseg gate reads 3,394, which is the base reading (BRIEF 1). Nothing
here is in the kernel segment.

## Q1. Why CTRL.DRV ships UNPACKED, and what packing it would take

**Why.** SPEC.md 2.8.7 covers it, along with the Makefile comment at
`KMODARGS += --plain 0` (`tools/os88mod.py --plain 0`, set by kern_big's
non-small arm). A desktop gesture (the shortcut drag-out, SPEC.md 26.9.5)
loads only the SETTINGS CORE. That is the row `MOD_SETS`, the same file as
`MOD_CTRL`. The read is truncated to its first `MODS_SIZE` bytes, which is
`.modc` (3,339 bytes, 7 sectors on big now).

The truncation is in `dskw_rbody`'s `.toobig` arm (`kernel/diskw.inc`,
under `OS88_SHORTCUTS`). It answers a file's first `[dskw_cap]` bytes ONLY
when the file is plain (`U = P`). A packed stream is refused there, because
its prefix cannot be decoded in place without the whole stream, so the
settings core could not load. `mod_need` (`kernel/mod.inc`) sets
`[dskw_trunc]` and sizes the read from `MODS_SIZE` and the claim from
`MODC_SIZE`. The commit that set it is upstream's squash `343cb176d` (#214);
`git log -S'--plain 0'` and `-S'dskw_trunc'` both land there.

The trade SPEC.md 2.8.7 measured on a 4.77 MHz XT from 360KB:

- the gesture's module-in fell from 1,847-1,992 ms (5 reads, 29 sectors) to
  1,123-1,156 ms (4 reads, 11 sectors);
- the panel open moved within noise (median ~1,450 to ~1,520 ms);
- it cost +103 resident bytes on kern_big (`.text` +6, `.bss` +9, `.cold`
  +88).

kern_small has no shortcuts and its CTRL.DRV is packed.

**What packing would save.** This is the tree's own packer
(`os88lz.cz_wrap(LZ4, filt=True)`, what `os88mod.py --wrap lz4` writes) on
the base images:

| kernel | plain | lz4 | saved | 512-B clusters (1.44, 1.2, 360) | 1 KB clusters (720) |
|---|---:|---:|---:|---|---|
| big | 18,820 | 16,863 | **-1,957** | 37 -> 33 (**-4**) | 19 -> 17 (**-2**) |
| emu | 18,909 | 16,907 | -2,002 | 37 -> 34 (-3) | 19 -> 17 (-2) |
| mega | 19,203 | 17,190 | -2,013 | 38 -> 34 (-4) | 19 -> 17 (-2) |

The disks that carry it, from `os88fat.py ls`:

- `os8088`, `os8088-120`, `os8088-360`, `os8088-720`;
- `setup`, `setup-120`, `setup-360`, `setup-720`;
- `emu.img`, `mega.img`, `mega120.img`, `megasetup*`.

`os8088-360.img` has 26 clusters free and `setup-360.img` has 10, so 4
clusters there is real room. A "plain core + packed panel" container would
be big 3,344 + 13,817 = **17,161** (-1,659, 34 sectors: -3), and mega
17,532 (-1,671, -3). LZB, which the kernel also decodes: 15,192 big.
§20.13.5 rules LZB out for anything that must open quickly, so it is noted
only.

**What it would cost.** It cannot be had for free, because the core-only
read needs `U = P`. There are three routes:

1. **Pack it and retire the core-only load.** `MOD_SETS` would read the
   whole packed image.
   - It gives back the truncation's resident code: `mod.inc`'s `MOD_SETS`
     arm (~17 bytes) and its two `dskw_trunc` clears (10), `diskw.inc`'s
     `.toobig` arm (~29), and `dskw_trunc` (1 bss). That is an estimated
     ~57 bytes, with SPEC.md 2.8.7's +103 the ceiling.
   - Every first gesture after boot (kern_big keeps the row afterwards,
     §2.8.3) goes back to reading 33 sectors plus an 18.8 KB decode. That
     is SPEC.md 2.8.7's "before", ~1.9 s against ~1.15 s, so **about +0.75 s
     a gesture on the XT**.
   - This is a behaviour regression the owner bought back deliberately.
2. **Pack it in two streams**: a plain or packed core, then the packed
   panel, with a kernel that decodes the second part into the claim after
   the first.
   - That is new resident decoder plumbing in `dskw_rbody`/`mod_need`
     (`.cold`). It is NOT built, but estimated at +30..60 bytes.
   - It is also a CTRL-only file shape the `CZ` container (SPEC.md 20.14)
     does not have.
   - It saves 1,659 bytes / 3 sectors on big.
3. **Leave it plain** (the base).

**The panel's own open, if it were packed.** On 360KB, CTRL.DRV starts at
LBA 332, the 9th sector of a track:

- 37 sectors = 1 + 4 full tracks, so **5 int 13h calls**;
- 33 sectors = 1 + 3 tracks + 5, so **also 5 calls**;
- 4 fewer sectors is ~89 ms of rotation (22.2 ms a sector at 300 rpm, 9
  sectors a track);
- the lz4 decode of 18.8 KB costs ~100-155 ms. That rate is taken from the
  Makefile's "~6KB, ~50 ms on the 8088" and SPEC.md 2.8.7's "~85 ms". It is
  PREDICTED, not measured.

So a packed panel opens within ~+10..65 ms of today, on a ~1.5 s open. The
cost is the gesture's (route 1) or resident bytes (route 2).

**Verdict: WANTS THE OWNER, not taken** (both routes trade something the
owner weighed in SPEC.md 2.8.7).

## TAKEN

One commit, `1f58e095c`. "VID_EXT kernels" means big, emu and mega.

| item | big/emu | mega | small |
|---|---:|---:|---:|
| `cp_vx_attach` (both arms): KENT frame (`call kentm_bp` / `push es` ... `pop es` / `jmp kretm_bp`, BX comes back as the vesa_row it went in as) | -7 | -7 | - |
| `cp_vx_attach`: dead `clc` after `or byte [vid_avail], VID_A_VESA` (OR clears CF) | -1 | -1 | - |
| `cp_vx_attach`: `.refuse`'s `mov bx, vesa_row`. Every way in already holds it: the input (`cp_drv_on` compares it), the reload moved above the first `jc`, the `push`/`pop bx` round the claim, `mega_useg`'s own bank, and the explicit reloads | -3 | -3 | - |
| `cp_vx_fsx` (one caller per kernel) written in as the macro `CP_VX_FSX` | -4 | -1 (one `jc .refuse` relaxes to near across it, +3) | - |
| `cp_vx_rearr`: `kentm_bp`/`kretm_bp` for six pushes and pops (AX is now kept too; both callers tolerate that, one banks it itself) | -6 | -6 | - |
| `cpg_open`'s predicate: `dec ax` for `dec al`. AH borrows only on VGA's 0, which goes on to reload AX; the refusals keep AH = 0 for `app_launch` | -1 | -1 | - |
| `cp_vid_inkcap`: the ink caption (`inkrec` / `inc si` / `cp_stage`) shared by `cp_vid_btn` and `cpg_ink`. `cpg_ink` falls into it, its refusal `jne`s to `cp_vid_inkr`'s `ret`, and its CF = 0 is `cp_stage`'s (last flag write `or al, al`, both exits). kern_small keeps the inline three | -6 | -6 | - |
| `cp_vid_paint`: `jmp short .done` to a `ret` becomes `ret` | -1 | -1 | - |
| `cp_wal_probe`: KENT frame (`kentm_si` + `push di` ... `jmp kretm_di`) | -6 | -6 | - |
| `cp_divider`: `kentm_si` ... `jmp kretm_si` | -3 | -3 | -3 |
| `clockw.inc` `clk_bios_write`: the same (the RTC ladder's rung 4) | -3 | -3 | - |
| **`.modu` total** | **-41** | **-38** | **-3** |
| `desksc.inc` `sc_m_kb` (`.modc`, the settings core): KENT frame (`kentm_si` + `push di` + `push es` ... `pop es` / `jmp kretm_di`), and the dead `clc` at `.ok` (only `jae` reaches it) | -5 | -5 | - |

**Speed.** No hot path is touched; KEYBOARD.DRV is byte-identical. The
KENT frames cost `kentm_*`'s extra few dozen cycles once per call. They are
on panel paints (`cp_divider`, each paint already making `gfx_*` calls at
~756 µs), a Drivers-page tick or untick (`cp_vx_*`), a Wallpaper page probe
that already does int 13h, an RTC write at close, and a desktop gesture's
claim resize. Each is far under 1% of its operation. The stack grows by one
word in `cp_vx_attach` and `cp_vx_rearr` (BX/AX banked), and by one in
`sc_m_kb` and `cp_wal_probe` (SI). **No int 13h call is added or removed.**

**8086.** Nothing new beyond 8086. `cpm_tr`'s `push imm` (286, kern_mega
only) is untouched.

**Equivalence by reading:**

- `cp_vx_attach`'s BX on every `.refuse` entry, listed above.
  `mega_useg`'s banking is at `kernel/mega.inc` `mega_useg:` (`push bx` ...
  "Clobbers nothing else").
- `cp_stage`'s CF out.
- `sc_m_kb`'s `.ok` is reached only by `jae`.
- The `cpg_open` AH argument.
- `kentm_bp`/`kentm_si` keep flags, so CF outputs (`cp_vx_attach`,
  `sc_m_kb`) survive `kretm_*`.

## REFUSED

- **`cp_page` on the KENT ladder** (-2 on every kernel) **and
  `clk_fld_adj`'s entry** (-1). Together they make kern_small's PACKED
  CTRL.DRV +2: measured 5,933 without them and 5,935 with them, against the
  base's 5,935. Packed is the judge, so they would be wanted on VID_EXT
  kernels only. An `%ifdef KERN_BIG` arm split is not possible either:
  `tools/stkbalance.py` evaluates only `KHP_*` conditionals and reads every
  other `%if` linearly, so a `kentm_si` arm beside a `push` arm reads as
  +9/+12 (it went red in the fast tier). Hiding kern_small's arm in a macro
  would get past the gate rather than satisfy it. Not taken: -3 on
  big/emu/mega forgone.
- **Inlining `cp_vx_attach` into `cp_drv_on`** (-4 call/ret). Its 109- or
  ~250-byte body would push `cp_drv_on`'s `jc`/`jne cp_drv_ans` out of
  short reach (+3 each, two or three of them). Net 0 or worse.
- **`vid_disp_other` (VSW_DISP)**: the three `test byte [vid_avail]` reads
  could share a register load, but AH is the caller's (`vid_disp_init`
  banks the primary's kind in it), and no free register exists without a
  push/pop pair. 0 net.
- **`modc_e_shutdown`'s VESA arm**: `mov byte [vid_kind], VID_VGA` against
  `xor al, al / mov [vid_kind], al` is the same 5 bytes.
- **4-register-plus-ES push runs** (`cpg_line`, `cp_drv_name`, `cp_dtick`,
  desksc's `sc_m_ser`/`ovl_sc_load`): `kentm_si` + `push di` + `push es` is
  5 bytes against 4, and the exit saves 1. Net 0.
- msp3's REFUSED list stands as written; nothing in it changed.

## DEFERRED (estimates, labelled)

- **CTRL.DRV packing**: WANTS THE OWNER (Q1). If the owner takes route 2,
  the work is kernel-side: `k-disk`/`k-core` files plus SPEC.md 2.8.7 and
  20.14. Est. -1,659 file bytes / -3 sectors (big) for +30..60 resident.
- **CTRL is 342 bytes into its 37th sector on big** (18,774 against
  18,432 = 36 × 512: -342 to drop a sector and a cluster on every 512-byte
  geometry; mega -728 to 37 sectors). None of the items below reaches it
  alone. Together with msp3's deferred table-driven button painter (-60..-120)
  and CPKRECT register-base sites (~-20) it is still short. Worth knowing
  before anybody prices a one-sector win.
- **`cp_dfseg`/`cpg_line`/`cp_drv_name`/`cp_dtick`'s `ES` banking**: a
  `kentm_es` rung on the ladder (`push es` folded in) would make each of the
  4+ES runs -2. Est. -6..-10 for a +8-byte rung. Measure packed on small.
- **`cp_vgc_tog`**: the `xor` then `test` of the same byte could become
  `mov al, [..] / xor al, CFG_VGCB / mov [..], al` with ZF from the `xor`.
  Same length (10 bytes); listed so it is not re-tried.
- **KEYBOARD.DRV `keymaps.inc`** (msp3's DEFERRED, still open). Read this
  pass: the four layouts' first 26 SHIFT bytes are `base - 20h` for every
  letter key in all four, and the AltGr planes are mostly zeros. A shift
  plane derived for the first N Caps keys would save ~100 image bytes but
  costs cycles on the keystroke path (`klm_*` is per key). lz4 already
  matches the repeated rows across layouts, so the packed gain is probably
  under 40. Needs a `kbdlayouts` A/B and the speed rule's count, so it is
  not a size-pass item.
- msp3's DEFERRED items not reached this pass, carried as written:
  `cp_brw_done` tail (-1), CPKRECT register-base sites (~-20), the
  table-driven button painter (-60..-120), CSDO runs across calls on mega
  (-40..-80 mega), `keyfont-data.inc` rows shared with the system font
  (-100..-200, unverified).

## WANTS THE OWNER

- **Pack CTRL.DRV** (Q1): -1,957 file bytes and 4 clusters on each 512-byte
  system disk (2 on 720KB). Mega: -2,013 / 4. The price is either ~+0.75 s
  on a desktop gesture's first load on the XT (route 1, which also returns
  ~57 resident bytes) or ~+30..60 resident bytes of new loader code
  (route 2: -1,659 / 3 clusters). The panel's own open is within ~+10..65 ms
  either way (predicted).

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- **`kernel/mod.inc`, `kernel/diskw.inc`** (k-core, k-disk): the
  `OS88_SHORTCUTS` truncation is what any CTRL packing route touches (Q1).
  Nothing was edited there.
- **CPWIDE.DRV on kern_emu is over `MOD_MAX_KB` at the base** (m-cpw):
  DEFECTS FOUND.
- The `VSW_DISP` macro body also expands as `bvs_` in `.boot3` (k-core).
  It is unchanged.

## ROWS TO RUN (named, not run)

| what changed | rows |
|---|---|
| `cp_vx_attach`, `CP_VX_FSX`, `cp_vx_rearr` (the Drivers page's VESA tick/untick) | `vesatick`, `vesacp`, `vesaext`, `vesaext2`, `vesafsx`, `vesafsx8`, `vesa`, `vidext`, `dualcheck`, `extdmod`, `drvup`; kern_mega's `megaport` entries `vesatick` and `vesacp`; `megabank-attach` |
| `cpg_open`'s predicate, `cpg_ink`/`cp_vid_inkcap` | `cpwide`, `cpwmcga`, `vesafc`, `mcgaink`, `monoink`, `inktab` |
| `cp_vid_btn`, `cp_vid_paint`, `cp_divider` | `cpup`, `cpnames`, `cpnameshdd`, `btncp`, `cplistrow`, `cppromise`, `pc1video` |
| `cp_wal_probe` | `wall`, `wallbrowse`, `wall360`, `deskwall` |
| `clk_bios_write` (rung 4) | `rtcladder`, `dtwrite` (+ its `megaport` and `box86port` entries), `dtfield` |
| `sc_m_kb` (settings core) | `desksc` (+ its `megaport` entry) |
| kern_small's arm (`cp_divider` only) | `small128`, `kbdsettings-small`, `cpup` on small |
| host gates (the fast tier ran them) | `ovlchk`, `stkbalance`, `moddrop`, `kernmods`, `lzmod`, `megamod` |

## GATES RUN

All gates ran at the commit:

- `nice make -j1`: the fast tier, 59 passed, 0 failed, 1 skipped.
- `nice make -j1 mega`: everything built. It ends red on megaseg 3,394,
  which is the base's reading.
- `nice make -j1 small`.
- `tools/stkbalance.py` over `ctrl.inc`, `desksc.inc` and `clockw.inc`,
  base against tip: the same single pre-existing finding (`stik_boot`).
- `python3 tools/checkdocs.py`.

`make emu` was not run to completion: DEFECTS FOUND.

## DEFECTS FOUND

- **`make emu` fails at the base** (`5a9028e81`), not because of this
  branch: `kernel/kernel.asm:9487: CPWIDE.DRV is over MOD_MAX_KB - mod_need
  would refuse it at run time`. It was reproduced on an untouched
  `git archive` of the base with the same nasm line, and it matches BRIEF
  0.1's "kern_emu could not measure". It is m-cpw's file: their tree's
  `build/emuk/kernel.map` is dated after the base, so they may have cleared
  it.
- **The failed `make emu` truncates `build/emuk/kernel.map` to 0 bytes.**
  The fast tier's `bootfence` and `canary` then go red on a tree that is
  otherwise green; they read that map. Every worktree that tries `make emu`
  meets this: m-desk's and m-wall's maps are 0 bytes too. This tree's map
  was restored from the seed (`/home/user/os8088/build/emuk/kernel.map`).
  The coordinator should expect it in the merge tree until CPWIDE fits.
