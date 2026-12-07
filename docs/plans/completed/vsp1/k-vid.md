# Size pass vsp1: k-vid

The RESIDENT pass's agent for `fsx.inc`, `vga12.inc`, `softgfx.inc`,
`viddet.inc`, `vidsel.inc` outside `.modu`, `vidext.inc`, `vxabi.inc`,
`mouse.inc`, `mouproto.inc`, `icons.inc`, `snd.inc` and `font*.inc` (the
brief's section 2). Branch `vsp1-k-vid`, base `15e31dc81` (the brief's
commit, on `5a9028e81`). The brief is [BRIEF.md](BRIEF.md).

The first item was `tests/megaseg.txt`, 12 bytes over at the base (3,394
against 3,382). **It reads 3,380 at the tip**, two under the allowance, out
of this branch's own files alone - so `make mega` is green here whatever
becomes of `toast.inc`'s +2 (k-wm's). The file was not edited.

## BASE AND TIP

Assembled (`tools/kernsize.py --json`; `tools/os88megaseg.py` off the two
maps; `tools/os88rdiff.py kernel` at one build number per kernel).

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_big | `.text` | 39,946 | 39,920 | **-26** |
| kern_big | `.cold` | 37,396 | 37,388 | **-8** |
| kern_big | `.bss`, `.vga`, `.lowbss`, `.vgabuf`, `.ovl`, `.boot2`, `.boot3` | | | 0 |
| kern_big | resident (`.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`.vga`) | 90,255 | 90,221 | **-34** |
| kern_big | `KERN_SIZE` | 95,744 | 95,744 | 0 (no rung; 34 bytes nearer the next) |
| kern_mega | `.text` | 45,330 | 45,290 | **-40** |
| kern_mega | `.cold` | 50,198 | 50,190 | **-8** |
| kern_mega | `.bss`, `.lowbss`, `.vgabuf`, `.mega` (22,862 from its rung), `.ovl`, `.boot2`, `.boot3` | | | 0 |
| kern_mega | resident | | | **-48** |
| kern_mega | `KERN_SIZE` / `MEGA_RESIDENT` | 135,680 / 61,952 | 135,680 / 61,952 | 0 / 0 (-40 conventional, no rung) |
| kern_mega | **`os88megaseg`** | **3,394** | **3,380** | **-14** (allowance 3,382) |
| kern_mega | `.text`+`.bss` window used | 50,559 | 50,519 | -40 |
| kern_small | every section | | | **byte-identical** (`os88rdiff`: 2,642 same) |
| kern_emu | | | | the kern_big arms (VID_EXT, not KERN_MEGA): -26 `.text`, -8 `.cold` by the source; **not assembled at the base or the tip** - `make emu` stops at `kernel.asm:9487`, "CPWIDE.DRV is over MOD_MAX_KB" (the brief's base table: "kern_emu could not measure"). DEFECTS FOUND |

No module image changed (no `.mod*` hunk touched). Parity: kern_big's every
run is at an even shift (`os88rdiff`: "0 identical ones at an ODD shift"),
the `.vga` rung moved -32 with it (`.text` -26 and the rung's paragraph
start), and `hotpar` passed in the fast tier. kern_mega's runs are at even
shifts but for two routines that are not hot (`mou_isr3`'s entry, -29, the
IRQ3 door, and `fsx_vbeok`/`fsx_mode`, -29); everything from `fsx_surf` on,
`fsx_rtick` included, is at -40.

Gates run: `nice make -j1` (the fast tier: 59 passed, `stkbalance`,
`hotpar`, `ovlchk` among them), `nice make -j1 mega` (`os88megaseg` green),
`python3 tools/checkdocs.py`.

## TAKEN

1. **kern_mega's mouse doors load the data alias once an IRQ** (`mouse.inc`,
   kern_mega `.text` -8). `mou_isr`/`mou_isr3` each pushed DS, loaded the
   alias, stamped `[mou_lfired]`, popped DS - and `MOUPRIV_ENTER` at once
   pushed DS and loaded the alias again. The doors now keep theirs: the body
   enters at `MOUPRIV_BANKM` (the three bank stores), `pop ds`,
   `MOUPRIV_SWAP` (SS:SP), which is `MOUPRIV_ENTER` split in two with the
   `pop` visible in the source so `stkbalance` walks it (it read the first
   spelling, the `pop` inside a macro, as an `iret` at +1). The SP banked is
   the same (the door's `push ds` is the word `add [mou_psave], 2` skips, as
   before). Per IRQ: `pop ds`, `push ds`, `mov ds, [cs:k_dsel]` fewer - on a
   286 in protected mode a segment load is 17+ clocks, so ~-40 clocks a
   mouse byte. `NO_MOUPRIV` assembles (the two macros empty, the `pop`
   balancing the door). kern_big's ISRs: byte-identical. SPEC.md 9.5.2's
   sentence about kern_mega's stamp says so.
2. **`fsx_vbeokm`** (`fsx.inc`, kern_mega `.text` -3). kern_mega's
   real-mode-bracket refusal of `FSXM_VBE8` (7 bytes) moved from inside
   `fsx_mode` to a second entry ahead of `fsx_vbeok` that falls into it; the
   7 it had added to `fsx_mode` were what put the `.vbe` arm's `jc
   fsx_mfail` out of rel8 (relaxed to 5). Same refusal, same order of
   questions (both CF = 1); `fsx_caps` still calls `fsx_vbeok` (unchanged
   answer). This and item 3 were the 10 bytes the brief named.
3. **`fsx_mode`'s Hercules row on kern_mega** (`.text` -1): `mov ax,
   [k_vsb]` through DS for `VSEG ax, 0xB000`'s `[cs:k_vsb]`. DS is the
   kernel's there (the `mov al, [vid_kind]` above it); VSEG's CS form is for
   the splash and the ISRs, which this is not.
4. **`vid_cga_equip`'s dead `xor ax, ax` on kern_mega** (`viddet.inc`,
   `.text` -2): kern_mega loads DS with `MEGA_SEG0`, AL is loaded from 40:10
   next, AH is read by nobody, AX is popped.
5. **`gfx_blitd` banks nothing round the walk** (`vga12.inc`, kern_big and
   kern_mega `.text` -18). The VESA work's clip walk pushed and popped all
   eight registers round `call COLD_SEG:gfx_bdwalk`. The walk gives every one
   back: `.frags` pushes AX, CX, SI, DI, BX, DX at its head and pops them at
   `.pcout`; it never writes BP or ES, and a piece must keep them
   (`gfx_bdpiece`'s `api_gfx_blitd` keeps everything, the slot's contract);
   `gfx_bdwalk`'s own writes are memory; the nested refusal (CF = 1) touches
   no register. Plus `jcxz .go` for `or cx, cx / jz .go` (-2). Faster:
   sixteen stack operations fewer a clipped depth blit. SPEC.md 120.11.3
   says it.
6. **`vid_bk`'s packed-display arm** (`vidsel.inc`, kern_big and kern_mega
   `.text` -6). `.seq` (SR01's screen-off, 120.12.4) branched off the
   dispatch with a `cmp/je` of its own, re-did `pushf/cli`, and returned
   through `.pf` past a `jmp short .out` the planar arm then needed, plus a
   parity pad. Now `.planar` asks `cmp al, VID_VESA - 1` (AL still the
   `dec`'d kind), loads AL = DH, `pushf/cli` (none writes ZF), `je .seq`;
   `.seq` sits above `.planar` and computes AH from AL (= DH) as it did from
   DH; `.pf: popf` falls into `.out`. Same port writes in the same order
   under the same IF = 0 window. Not a hot path (blank/unblank at a switch).
7. **`vid_reboot`'s `jmp vid_blank_kind` was `EB 00`** (`vidsel.inc`, -2 on
   kern_big and kern_mega): `vid_blank_kind` is the next `.text` byte (the
   source between assembles into `.boot2`, `.modu` or nothing). The fall is
   asserted at `vid_blank_kind` (`%error` if anything ever assembles between,
   GFX_VGA kernels).
8. **`gfx_bdwalk` and `gfx_b4walk` share one nesting test** (`vga12.inc`,
   kern_big and kern_mega `.cold` -8). Each entry now sets `[gfx_bpfn]` to
   its piece FIRST (`gfx_bdwalk` then jumps to `gfx_b4walk.nest`); the
   nested refusal leaves through `gfx_walk.back`, the walk's own restore of
   `[gfx_bpfn]` (a `mov`: CF = 1 kept). The word is read only inside
   `.frags` and by `gfx_blitp`'s piece test, and neither can run between the
   two writes: no walk is running when an entry is called (a piece's region
   is disarmed, so it never reaches one), no ISR blits, and drawing is under
   the gfx lock.

**Taken in files outside my row: none.** SPEC.md edits: 9.5.2 (item 1),
120.11.3 (item 5, and its stale `[vid_planes]`: DEFECTS FOUND 2).

**Speed (THE SPEED RULE).** Items 1 and 5 are on hot paths (a mouse byte,
H2; a clipped `OSAPI_GFX_BLITD`, H2) and both are FASTER, by whole
instructions removed and none added. No khp1 pick touched, no `int 13h`
added anywhere, no disk path touched. kern_big's hot entries keep their
parity (`hotpar` green); `gfx_blitd`'s own `db 0` pad stays, the cut being
even.

## REFUSED

1. **`VSEGS`, `mov sreg, [cs:k_vs*]` for `VSEG reg / mov sreg, reg` on
   kern_mega** - built, measured and taken out again. Seventeen sites in my
   files (`font_char`, `ico_core_v`, `cur_saveu`/`cur_restoreu`,
   `vga_blit_span`, `gfx_blitp_v`, `vga_prow_emit`, `vga_solid_rect`, the
   gray and pattern fills, KHP_VGASAVE's save/restore, `GFX_SCROLL_PLANAR`,
   `vid_text`'s Hercules clear) where the register is dead after the pair;
   -1 byte each, kern_mega only (-16 `.text` and -16 megaseg). Refused
   because eleven of them sit at the HEAD of an H1 routine, so each one moves
   the routine's own inner loop by one byte - an odd shift of a per-row or
   per-column loop on a 16-bit-bus 286 - and the cumulative shift left a run
   of 803 routines (`cur_vspan` .. `toast_owner_gone`) odd. Every site was
   read and AX/CX is dead at all seventeen; the reading stands for whoever
   pairs them (DEFERRED 1).
2. **`osapi_snd_stream`'s kern_mega ring test into `snd_ringhif`**
   (`.mega`): -9 `.text` / -9 megaseg, +9 `.mega` - a section MOVE, zero
   RAM, and a far call (~60 clocks in protected mode) added to every
   stream verb that today skips it. Not needed once megaseg was under.
3. **`gfx_blitp_v`'s VX_BLITP `jmp .out` -> `jmp short .exit`** (-1 `.vga`):
   odd, in front of four pinned `.vga` hot entries; with a pad, 0.
4. **`vid_setmode`'s VESA arm `jmp .done`**: 180 bytes to `.done`, and no
   `jmp .done` in rel8 to share (the nearest is `.nowipe`, past it).
5. **`fsx_mode`'s `.vbe` arm `push cx / pop cx`** for `mov ch, FSXM_VBE8`
   after the call: 2 bytes against 2.

## DEFERRED

1. **VSEGS in pairs** (REFUSED 1): at the two sites in one routine
   (KHP_VGASAVE's `vga_save_vram`/`vga_restore_vram` are one site each, so
   none), or two adjacent non-hot sites with no hot entry between, or with
   the H1 loop's parity restored inside the routine. Up to ~16 kern_mega
   `.text`, megaseg -16. Needs a 286 count of the loops it moves.
2. **`fsx_vbe` straight into `fsx_mtab`'s row 9** (kernel-internal, two
   owners): `vx_boot_x` (`.boot3`) and CTRL.DRV's `cp_vx_fsx` (`.modu`,
   m-ctrl's) would write stride, bank step and pages into the row itself;
   `fsx_mode`'s 28-byte `.f1` VBE8 block goes and `fsx_vbe` shrinks to its
   mode word (-5 `.bss`). Est. -28 `.text`, -5 `.bss`, +~6 in each writer.
   Not taken: the writer in CTRL.DRV is not mine (CROSS-FILE 2).
3. **`fsx_capstab`'s bit 9 written live** (attach/detach set and clear it)
   instead of `fsx_caps`' strike (12) and `fsx_vbe`/`fsx_vbeok` (15) -
   writers in `.boot3`, CTRL.DRV and the detach path. Est. -20 resident.
4. **`vx_boot_x` (`.boot3`) through `drv_call_ent`** - its three
   (kern_mega: four) `mov bp, [bx+DRVR_ENT]` before `call b3_cgo / dw
   drv_call` go if the hop names `drv_call_ent` (which loads BP from the
   row and falls into `drv_call`). -9 / -12 `.boot3`, transient. `.boot3`
   is k-core's section (CROSS-FILE 1).
5. **`FONT_PICK`'s kern_mega `FONT_F000 ax / mov es, ax`** -> `mov es,
   [k_vsf]`: -1 in `font_init` (`.boot3`) and -1 in HIBER.DRV (`hbf`, m-wall's
   image); AX is reloaded from ES before it is read.
6. **msp3/shvid.md DEFERRED 2-4** (`.mega`, fsx_rdownf/fsx_rupf's two
   copies, the `.km`/`.keep` stub loops, the twins' push lists): est. 8, 6-10,
   4-8 kern_mega `.mega`. Unchanged since that note.
7. **`mou_isr3` and `fsx_vbeok`/`fsx_mode` are at odd shifts on kern_mega**
   (not hot); a byte in either region turns them even.
8. **The rest of my files, routine by routine** - this pass read the VESA
   and MCGA work's code in full and kern_mega's `.text` arms of `fsx.inc`,
   `mouse.inc`, `viddet.inc`, `snd.inc` and `font.inc`; `softgfx.inc`,
   `icons.inc`, `snd.inc`'s shared code and `vga12.inc`'s non-VESA body
   were not re-read here (ksp21's draw/input/hw and msp3's shvid swept
   them days ago).

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

1. **k-core (`.boot3`)**: `vx_boot_x`'s `mov bp, [bx+DRVR_ENT]` x3 (x4 on
   kern_mega) through `dw drv_call_ent` (DEFERRED 4): -9 / -12 `.boot3`. The
   lines are in `vidext.inc` (mine by file, `.boot3` by section): left to
   avoid a two-agent hunk.
2. **m-ctrl (`.modu`)**: `cp_vx_fsx` and the row-9 write (DEFERRED 2); and
   `vid_disp_other` (`vidsel.inc`'s `.modu`): `cmp byte [vid_kind],
   VID_HERC` is `cmp [vid_kind], al` with AL = VID_HERC already (-1), and its
   three `test byte [vid_avail], ...` could read the byte once into AH
   (-4..-6 image).
3. **m-wall (HIBER.DRV)**: DEFERRED 5's -1 in `hbf`'s FONT_PICK expansion
   comes through my macro; taking it changes their image.
4. **k-wm (`toast.inc`)**: its +2 megaseg placement is still theirs; were
   it taken out as well, the gate would read 3,378.

## ROWS TO RUN

Named, not run (brief section 1).

- **kern_mega's mouse doors (item 1)**: `mega-mouseup`, `mega-kdmouse`,
  `megapmmouse`, `megarmb` (the real-mode bracket's mouse), `mega-dosmouse`
  if registered; MOUSEPORT=com1irq3 / com2irq4 on kern_mega if a row builds
  one; `stkbalance` (fast, passed). kern_big's ISR is byte-identical
  (`mousess`, `mouseup` need not re-run for this).
- **`fsx_mode` / `fsx_vbeokm` (items 2, 3)**: `vesafsx8`, `mega-vesafsx8`
  (protected-mode bracket: id 9 set), `megarmb`, `megarmb286` (real-mode
  bracket: id 9 refused), `vesafsx`, `mega-vesafsx`, `dispfsxherc` and a
  kern_mega Hercules `FSXM_TEXT80`/`FSXM_HERC` bracket (`mega-dispfsxherc`
  if registered) for the `k_vsb` word.
- **`vid_cga_equip` (item 4)**: `dispreboot`, `vesaext2`, `megaext`.
- **`gfx_blitd` and the walk heads (items 5, 8)**: `vesaclip`,
  `mega-vesaclip`, `vesablitd`, `vesablit4`, `mega-vesablit4`, `b4walk`,
  `blitpwalk`, `paintwalk`, `gfxewalk`, `xmhwalk`.
- **`vid_bk` / `vid_reboot` (items 6, 7)**: `dispsaver`, `dispherc1`,
  `dispreboot`, `vesaext2`, `vesashut`, `mega-vesashut`, `mcga`,
  `paintblank`, `hdtakeblank`, `dualcheck`.
- `buildmatrix` (the knob kernels: `NO_MOUPRIV` on kern_mega is the arm
  item 1 must keep assembling).

## DEFECTS FOUND

1. **kern_emu does not assemble** at the base or the tip:
   `kernel/kernel.asm:9487: error: CPWIDE.DRV is over MOD_MAX_KB - mod_need
   would refuse it at run time` (`make emu`). The brief's base table already
   reads "kern_emu could not measure". CPWIDE.DRV is m-cpw's; the cap is
   k-core's (`kernel.asm`).
2. **SPEC.md 120.11.3 said `gfx_bdpiece` reads `[vid_planes]`**; it reads
   `[vx_bpp]` (120.22 changed it, the SPEC did not follow). Fixed in the
   same paragraph as item 5.
