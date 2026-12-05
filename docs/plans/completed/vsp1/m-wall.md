# vsp1 agent "m-wall" - WALL.DRV, HIBER.DRV, EXTD.DRV

Size pass vsp1, branch `vsp1-m-wall`, cut from the brief's commit on
`5a9028e81`. MODULES pass: `wallmod.inc` (`.modg`/`.modgb`), `hiber.inc` and
`hb*.inc` (`.modh`), `extmod.inc` (`.modx`). One code commit, `e5712153b`,
and this note. **No resident byte moved on any kernel.**

## BASE AND TIP

Assembled, not estimated: `os88rdiff kernel 5a9028e81 .` (no flags, then
`-D KERN_MEGA`, then `-D KERN_SMALL`) and `mods.py build build/megak` after
full builds of the tip.

Module sections (image + bss tail, as `os88drv.image_unwrap` reports):

| module | kernel | base image | tip image | delta | base packed | tip packed | delta |
|---|---|---:|---:|---:|---:|---:|---:|
| WALL.DRV | kern_big (= emu) | 8,030 | 7,934 | **-96** | 2,399 | 2,330 | **-69** |
| WALL.DRV | kern_mega | 8,094 | 7,998 | **-96** | 2,449 | 2,379 | **-70** |
| HIBER.DRV | kern_big | 7,860 | 7,851 | **-9** | 6,314 | 6,310 | **-4** |
| HIBER.DRV | kern_mega | 11,375 | 11,366 | **-9** | 9,245 | 9,242 | **-3** |
| EXTD.DRV | kern_big | 2,784 | 2,778 | **-6** | 2,550 | 2,550 | 0 |
| EXTD.DRV | kern_mega | 2,716 | 2,710 | **-6** | 2,508 | 2,508 | 0 |

WALL.DRV's code fell 99 bytes. 3 of them went into the align-16 pad before
the bss, so the image falls 96. The scratch tail (`.modgb`) is unchanged.

**WALL.DRV's guard on kern_mega** is `kernel.asm`'s `%if MODG_SIZE > 8192`
(SPEC.md 136.10), and `MODG_SIZE` is the image and bss together. At this
pass's base it was 8,094, which left 98 bytes. msp3/moddisk's -98 had
already given back the zero that wallmega reported. **At the tip it is
7,998, which leaves 194 bytes.** The owner's extra 512 bytes are not needed
and the guard is unchanged. kern_big is at 7,934, which leaves 258.

The resident sections are identical on kern_big, kern_mega and kern_small:
`os88rdiff` reports only the three module sections. kern_small does not
change at all, because it assembles none of the touched code. kern_emu
assembles the same module code as kern_big. **`make emu` is red at the base
and at the tip:** `CPWIDE.DRV is over MOD_MAX_KB`, which is m-cpw's module
and the brief's "kern_emu could not measure". **`make mega` ends in
megaseg's 3,394**, which is the base's own reading and not this pass's.
`make` (fast tier 59 ok) and `make small` are green.

## TAKEN

Each delta is code bytes, kern_big / kern_mega. All of it is cold code (the
verbs, the wake, the cut set-up), apart from the WALL renderer entry noted
below.

1. **`wl_ent`/`wl_gnd`: one register save**: -21 / -21. `wl_gnd` had its
   own nine pushes, and `wl_ent`'s `.frag` now serves thm_desk's call as
   well. Phase 0 is checked with a `jb` after the shared save. `wl_gnd`
   swaps AX and SI with `xchg` instead of two `mov`s (-2). The paint entry
   adds one `cmp`/`jb` (~20 clocks), which is under 0.1% of a ground rect.
2. **`wl_piece`'s tails**: -8. `ja wl_vesa` is now a tail jump, `.out`'s
   `jmp`s are plain `ret`s, and the mono arm ends `jmp wl_pass`.
3. **`wl_jint`'s four loads by `lodsw`** (DS is the image there, as
   `wl_jedge`'s `rep movsb` already relies on; ovlchk's waiver is on the
   line): -4. **`wl_jit`'s far jump** reuses the rel8 it has just computed
   (`lea ax, [si-3]`): -3. Both run once per piece, at compile time and not
   per row.
4. **`wl_cmd`'s index**: `cbw / add ax, ax / xchg bx, ax`, -2. No verb
   reads AX in.
5. **`wl_read`/`wl_save` share one tail** (`wl_bback` / `wl_back`).
   FERR_BIG now sets DL = 1, so `wl_check`'s own `or dx, dx` gives
   WLR_BAD. `wl_check` runs before `drv_vol_back`, which keeps every
   register and the flags. -20. **No int 13h call is added or moved.**
6. **`wl_check` and `wl_take` run with DS = ES = the image**, so no reads
   need `cs:` and no writes need `es:`. Each pushes and pops DS. `wl_check`
   reads the header off SI (it now clobbers SI, and every caller sets or
   restores SI afterwards, as its header records). `wl_take` copies with
   `rep movsb`/`rep movsw` and widens with `cbw`. `[wl_rot]`/`[wl_mrot]`
   being one word is now asserted. -37.
7. **`wl_mem`**: an over-length buffer now goes through `wl_check`'s
   DX != 0 refusal, so it has no `.bad` of its own. -2. **`wl_vdrow`**
   keeps the width on the stack instead of re-reading it, and drops a
   redundant `cld`. -3.
8. **HIBER.DRV**: `hbm_vxchk`'s two VXV_INFO questions share one `.info`
   body (-3). `hbm_vxoff` derives VID_VGA as `vid_kind - VID_VESA`, with an
   `%error` asserting that VID_VGA is 0 (-2). `hbm_wake`'s clock copy uses
   `es lodsb`, one byte a turn with no `rep` under the override (-2).
   `hbm_dosrun`'s `.hbclk` uses `lodsb` with the waiver; DF is 0 after the
   routine's own `cld` (-1, kern_big only: that loop is off kern_mega's
   arm). The section falls 9 on both kernels after branch relaxation.
9. **EXTD.DRV, `ext_bcut`**: `[gfx_blit_fd]` is counted up (`inc`) instead
   of stored. It is 0 on entry, because gfx_blit4's `.cut` is past its own
   `jne .hkforce`, and gfx_blit4 never writes it. So `.cutd1` is
   0 -> 2, `.cutd0` is 0 -> 1, and a two-pass second half goes
   1 -> 2 through `.cutd0`. -6. The packed file does not change.

`tools/os88ovlchk.py` passes (it runs in every build), and so does
`stkbalance` (fast tier). Everything is 8086: no new string op carries a
`rep` with an override.

## REFUSED

1. **Dropping `cs:` from `wl_jint`'s `mov al, [cs:wl_t_xchg+si]`** (-1):
   ovlchk refuses a read of `.modg` data through DS without a registered
   stager. The rule is worth more than the byte.
2. **`WL_ES` inline on kern_mega** (a far call at each of 7 sites instead of
   the `wl_ces` door): it might pack smaller, because identical far calls
   compress, but it grows the image by about 20. This pass refuses any
   growth.
3. **A CSDO door for `.modg` on kern_mega** (CSDO_SDOOR is 22 bytes and
   saves 3 per site, across 6 sites): -18 + 22 = +4, so refused.
4. **`hbm_ptrfix_set`'s VESA-to-VGA fold by `and`**: VID_MCGA = 5 would map
   to HERC. The existing 6 bytes are the shortest correct form.
5. **Sharing `ext_e_menu`'s `call ext_one` between both arms**: CF has to
   be read first, and a `pushf`/`popf` costs what it saves.

## DEFERRED

These are estimates, labelled as such.

1. **WALL.DRV scratch**: `wl_hp` (1 byte) could sit in one of the two pad
   bytes after `wl_mrot` or `wl_cm`, which nothing writes. -1 scratch. The
   claim is 8,192 either way.
2. **`ext_e_menu`'s two clamps through one helper** (lo, extent and size in
   registers): ~-5, but SI has to stay the width on output.
3. **`wl_query`'s copy and trim as one backwards walk**: ~-4.
4. **`wl_vdrow`'s nibble lookup** (`aam 16`, then two indexed loads):
   ~-2 at most by restructuring. It is per row on a 16bpp wallpaper, so
   count it first.
5. **msp3/moddisk's HIBER items still stand**: DEFERRED 3 (`hbm_dosrun`'s
   `.snap`/`hbm_psv`, ~-7) and 4 (`hbm_xwrite`'s kernel-word copies, ~-20,
   megados's cells), and the single CSDO sites (~25 in hiber.inc).
6. **Other `mov al, [si] / inc si` copy loops in hiber.inc**: the MEGA_DIAG
   ones (`.b`, `.r` near line 1250) are knob-only and are not targets. No
   shipped one is left.

## WANTS THE OWNER

None new. msp3/moddisk's near-door item for HIBER.DRV (the image shrinks,
the packed file grows) is unchanged.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

1. **CPWIDE.DRV over MOD_MAX_KB on kern_emu** (m-cpw's file): `make emu`
   fails at the base and at the tip, at kernel.asm's `%if MODV_SIZE >
   MOD_MAX_KB*1024`. kern_emu builds no image until that is fixed.
2. **megaseg 3,394 against 3,382** (k-vid's): unchanged by this pass.

## ROWS TO RUN

Named here, not run:

- **WALL.DRV**: `wall`, `wall360`, `wallbrowse`, `wallimp`, `wallimpxt`,
  `walljit`, `deskwall`, `walldepth`, `mega-walldepth`, `vesablit4`,
  `vesablitd`, `swallow`, and `dispseam`/`dispstrad` (a ground across two
  displays goes through `wl_split`).
- **HIBER.DRV**: `hibernate`, `hibernatedrv`, `hibernatem`, `hmahiber`,
  `hdhiber`, `p2hiber`, `kbdlayouthiber`, `stikhiber`, `win16hiber`,
  `vesahiber`, `mcgahiber`, `boxhiberext`, `megahiber`, `megap2hiber`,
  `doscom`, `dosexec`, `dosext` (the DOS handoff's `.hbclk`), and
  `megadosp`.
- **EXTD.DRV**: `blitcut`, `extdmod`, `mcgaext`, `vesaext`, `vesaext2`,
  `megaext`, `megarmbext`, `vidext`, `vidlivext`, `dispseam`, `vbtseam`.

## DEFECTS FOUND

None in the base. Two of this pass's own drafts never reached a commit,
because ovlchk refused them at assembly: a `lodsw` without the waiver, and
a DS read of `.modg` data.
