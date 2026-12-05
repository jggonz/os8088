# kern_mega size pass 3: bootonce

Owner of the code that runs ONCE: `.boot2`, `.boot3`, `.ovl`, `kmain`'s
order and the boot-once protected-mode code wherever it lives (`kmain_hic`
and its far calls, `mega_layoutf`, `mega_coldupf`, `mega_tset`,
`mega_rung`, the gate's halves). Branch `msp3-bootonce`. The brief is
[BRIEF.md](BRIEF.md); the work list was msp2/bootonce's REFUSED init tail
and its DEFERRED 2-6 ([../msp2/bootonce.md](../msp2/bootonce.md)).

**The headline is the init tail pass 2 refused.** Pass 2 priced it as a
second pool run or a low-rung trick, ~100-200 bytes of mechanism for ~1KB
of extended memory. Pass 3 found a mechanism that costs no code: the DOS
park's scratch (`MPS_SIZE`, 1,510 bytes past `.mega`'s end) is written by
nothing before the first DOS trip, hibernate or FSX bracket - all of them
from the UI task, after `kmain`'s last boot call - so `.mega`'s boot-once
code can sit UNDER it. `kernel/megainit.inc` is `.mega`'s last bytes;
`MEGA_SIZE` is what persists, `MEGA_ALL` the whole section, and the scratch
starts at `MEGA_SIZE` rounded to a paragraph. Then `kmain_hic`'s
protected-mode halves moved into the tail as well, filling it to 1,507 of
1,510 bytes.

## BASE AND TIP

Base `33356f648` (BRIEF 0.1). Tip: `a2988485a` plus this note. kern_mega
from `build/megak`, measured with `tools/kernsize.py --json`,
`/tmp/msp3/secs.py`, `tools/os88megaseg.py` (in `make mega`) and
`tools/os88rdiff.py`.

| kern_mega | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,219 | 45,193 | **-26** |
| `.bss` | 5,217 | 5,217 | 0 |
| `.cold` | 52,576 | 51,882 | **-694** |
| `.lowbss` | 5,602 | 5,602 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.mega`, the part that persists (`MEGA_SIZE`) | 24,848 | 23,888 | **-960** |
| `.mega`, the whole section (`MEGA_ALL`; the tail is 1,507 of it, under the scratch) | 24,848 | 25,395 | +547 |
| `.boot2` | 3,354 | 3,354 | 0 |
| `.boot3` / `.ovl` | 6,230 / 3,274 | 6,230 / 3,274 | 0 |
| every `.mod*` section | | | 0 |
| **resident, the bytes that persist** (`.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`MEGA_SIZE`) | | | **-1,680** |
| `secs.py`'s resident sum (counts all of `.mega`, tail included) | 133,798 | 133,625 | -173 |
| code area above 1MB (`os88megaseg`: `COLD_PARA` x 16 + `MEGA_SCR_OFF` + `MPS_SIZE`) | 78,934 | 77,622 | **-1,312** |
| `MEGA_CODE_KB` (1KB pool granules) | 78 | 76 | **-2: 2KB more pool** |
| `KERN_SIZE` at boot | 141,312 | 139,776 | **-1,536** |
| `MEGA_RESIDENT` (conventional, 512-byte rungs) | 61,952 | 61,952 | 0 (-26 bytes inside the rung) |
| `.text`+`.bss` of the 64KB window | | | -26 |

What is GIVEN BACK, with its granularity: **2KB of extended memory to the
pool** (the code area is counted in whole KB; 1,312 bytes moved it two
steps because the base was 22 bytes past a step). At boot, **1,536 bytes of
conventional memory** during the boot (`KERN_SIZE`, 512-byte steps).
`.cold` counts in 512-byte steps inside the code area (`COLD_PARA`), so its
last 16 bytes (batch 3) move the code area by nothing yet. `.cold` needs
51,712 or less for its next step (170 bytes off). The code area's next KB
is at 76,800 (822 bytes off).

**On a machine that refuses protected mode** (8086/8088, no table room, A20
will not open, an older task), `.cold` stays conventional for ever. There
it is -694 resident and `.text` -26. `.mega`'s rung goes to the heap
whichever way it is laid out.

**kern_big, kern_small, kern_emu: byte-identical** (`os88rdiff kernel HEAD
.` with no define, `-D KERN_SMALL` and `-D KERN_EMU`: every routine the
same, no section moved, at every commit). Every change is in `mega.inc`,
`megainit.inc`, or `%ifdef KERN_MEGA` hunks of `kernel.asm`, `memory.inc`,
`driver.inc` and `mod.inc`. **Module images: unchanged.** No `.mod*`
section moved; only `MOD_STAMP` follows `MEGA_SIZE`.

## TAKEN

1. **The init tail** (`a2c0f23eb`). Into `kernel/megainit.inc`, all of it
   protected-mode, boot-once code:
   - `mega_pmtail` and everything only it calls: `mega_mxtinit`,
     `mega_frames_fix`, `mega_xminit`, `mega_mpall`, `mega_mods_fix` with
     `mega_vfix`, `mega_vfixall`, `mega_vword`, `mega_vxpm`, `mega_fkvec`;
   - the switch's toast and the four refusal lines (out of `.text`);
   - `mega_strcal`.

   `mega_strcal` now takes its two calibration faults by swapping IDT gate
   0Dh for the probes' length. So `mega_gpw` loses its per-#GP test, and
   `.text` loses six calibration variables. `mega_strfix` keeps the
   MOVS/STOS flag in AL instead of in `mega_sdtmp`.

   Parity: one never-executed `db 0` in `.mega` (before `mega_gpfix`), and
   one in `.text` (where the toast was).

   An assembly check (`kernel.asm`) holds `MEGA_ALL <= MEGA_SCR_OFF +
   MPS_SIZE`. SPEC.md 50.6.9 says where the tail lies.

   Figures: **`.text` -34, `.mega` kept -912, code area 78,934 -> 78,182
   (`MEGA_CODE_KB` 78 -> 77), `KERN_SIZE` -1,024.**

   Cycles: `mega_gpw` (hot) runs `mov al,[mega_scal] / test al,7Fh / jnz`
   no more, so every #GP is 11 cycles faster on a 286 (5+3+3). In
   `mega_strfix` the flag's store and its `cmp byte [mem],0` become
   `cmp al,0A4h`, and one `jmp short` goes. That path is faster too.

2. **`kmain_hic`'s boot-once halves into the tail** (`994572997`).
   `mem_xlatf`, `drv_hiboot_f`, `mem_hiclaims`, `mod_hiboot`,
   `mega_modvfixf` and `mem_hicaches_f` became `mega_xlat` (`mega_pmtail`'s
   last step: `kmain` called `mem_xlatf` straight after `mega_enter`, with
   nothing in between) and `mega_hiboot`. `mega_hiboot` is one far call
   from `kmain_hic`, behind `[mega_on]`.

   What they call in `.cold` is near:
   - through four `call/retf` doors in `memory.inc` (`mem_tnext`,
     `mem_tval`, `mem_tfown`, `mem_tfree`/`mem_tfreec`);
   - or, for a body called once, through `MIT_CNEAR`: a pushed far return
     over `mem_tretf`'s bare `retf`, then a far jump.

   `mem_hiclaims`' `MEGA_PCALL` is `MIT_PCALL` (no `push cs` in `.mega`),
   with FLAGS and registers as before.

   The order is unchanged: drivers, their claims, modules, caches, then the
   keyboard, the Sticky Apps and AUTOSTART (`stik_boot`, `as_bootc` and
   `kl_boot_x` stay in `.cold`: they run in both modes).

   On a KNOB kernel whose tail outgrows the scratch (MEGA_E9's lines), the
   scratch starts past the tail instead (`MEGA_SCR_OFF` under
   `KERN_KNOB`). The shipped kernel's check still refuses that.

   Figures: **`.cold` -678, `.mega` kept -48, `.text` -4** (the 5-byte call
   less a parity pad); code area -> 77,622 (`MEGA_CODE_KB` 76); `KERN_SIZE`
   -512.

3. **`mega_rung` is `mega_coldupf`'s tail** (`a2988485a`; msp2 DEFERRED 4).
   - `mega_coldupf`'s CF was never read, so its `stc`/`clc` go. Its no-room
     exit is `mega_rung`'s `retf`, and its last step falls into
     `mega_rung`, which ends in `retf` now.
   - `mega_enterf`'s refusal sets `[mega_mfree]` first, then jumps there
     (`mega_vbaimf` reads neither flag; the stack at the jump is the one
     its own `retf` had).
   - `mega_rung` reaches `mega_vbaimf` by `COLDCALL`: `push cs` pushes the
     same COLD_SEG value in both modes.
   - The `.cold` descriptor's base is `mega_hilin`'s sum less one constant
     (`COLD_PARA` x 16 + `COLD_VSTART`), instead of a second read of
     `[mega_coldlin]`: `mega_mdesc` and `mega_xdesc` clobber nothing.

   Figures: **`.cold` -16.**

4. **The bootstrap GDT holds the LDT's, ODD's and the IDT's entries**
   (`7b758135e`, after the merges below; msp2 DEFERRED 2's variant, taken
   once pmsw had finished and its note had left it).
   - `mega_bgdt` is the real GDT's 08h-38h in order: `mega_ldtd` at 18h
     (the bootstrap never loads it), `mega_bz8`'s zeros at 30h (ODD's,
     past lgdt's limit; pmsw's `mega_nullidt` still reads six of them) and
     `mega_idtd` at 38h.
   - `mega_enterf` copies the seven entries in one `rep movsw`, so the
     LDT's and the IDT's separate copies go. `mega_zero8` had been dead
     since pmsw's GDT rewrite.
   - `mega_extkb` sits in the pseudo-descriptor's two bytes that lgdt does
     not read.
   - An assembly check pins the offsets.

   Figures: **`.text` -10, `.cold` -20.**

## THE MERGES

The pass branch was merged twice: `0b46a5f39` (pmmem, pmsvc, pmfd, megados,
pmclaim, shdisk, shvid, pmsw, the owner's CPWIDE round) as `ba997a96f`, then
`80e250ccb` (shmem, shdiskw, modcpw2) as `9f905609e`.
- In pmsvc's range, pmsvc's smaller `mega_gpw`, `mega_strfix` and fault
  paths win. The init tail's moves are applied around them: `mega_gpw`
  loses `mega_strcal`'s test, and `mega_strcal_gp` goes. `mega_strfix`
  keeps the MOVS/STOS flag in AL instead of pmsvc's AH (-4 more).
- pmmem's `mega_xminit` (DI over `xm_svc`) is carried into the tail's
  copy. Its door-less `mega_hiclaimf` is far-called from the tail.
- pmsw's refusal keeps AX = `MEGA_RAM` over `toast_show`, so it jumps into
  `mega_rung` after setting `[mega_mfree]`.
- Three never-executed parity pads keep every hot routine even (`mega_gpw`
  itself changed, and is 11 cycles a #GP faster).
- shmem's edits to `mem_free_x`, `drv_hi_move`, `mod_hi` and
  `mem_region_reloc` keep the contracts the tail's doors rely on.

**On top of `80e250ccb`, at `7b758135e` (kern_mega):**

| measure | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,087 | 45,041 | -46 |
| `.cold` | 51,054 | 50,342 | -712 |
| `.mega` that persists | 22,598 | 21,668 | -930 |
| resident bytes that persist | | | **-1,688** |
| code area | 75,318 | 73,878 | -1,440 (`MEGA_CODE_KB` 74 -> 73: 1KB more pool) |
| `KERN_SIZE` at boot | 137,728 | 136,192 | -1,536 |
| `MEGA_RESIDENT` | 61,952 | 61,952 | 0 |

The base's code area and `KERN_SIZE` are derived from its section sizes by
the same formulas (`COLD_PARA`, `MEGA_PARA`); the tip's are measured.
kern_big, kern_small and kern_emu are byte-identical to `80e250ccb`
(`os88rdiff`).

**Parity**: at every commit, `os88rdiff ... -D KERN_MEGA --hot-file` over
the 73 hot routines (`mega_svc*`, `mega_t08`, `mega_k09`, `mega_i16`,
`wm_pkgcall`, `sch_rhook`, `mega_lincopy`, `mx_*copy*`, `mega_fd*`,
`mega_gpw`, `mega_gpfix`, `mega_null0`, `mega_fault`, `mega_xs` and
kern_big's hot list) finds them identical, at an even shift. No disk path
was touched, and no `int 13h` was added.

**286 forms added (the coordinator's 8086 rule).** Every `pusha`/`popa`,
`push imm` and multi-bit shift added by this pass is in
`kernel/megainit.inc`, in `.mega` under `cpu 286`. Every one is reached
only through `MEGA_SEL_CODE`, a selector that exists only in protected
mode:
- `mega_pmtail` is far-called from `mega_enterf` after the switch, and
  everything else in the tail is called only from there (`mega_xlat`
  included).
- `mega_hiboot` (with `mega_hiclaims` and `mega_modhi`) is far-called from
  `kmain_hic` only behind `cmp byte [mega_on],0 / je`.

On an 8086 the switch refuses before any of it, and `.mega`'s rung goes to
the heap unexecuted. The `.cold` code changed in batch 3 adds no 286 form.

**The 286 reset path**, by reading: `mega_r286` re-enters through
`mega_gdtr`/`mega_idtr`. It uses neither `.mega`'s tail nor the park's
scratch (`MEGA_SEL_PSCR`/`MPS_*` are used only in `megados.inc`,
`hiber.inc` and `fsx.inc`, plus `mega_mdesc`'s descriptor). A reset taken
while the tail runs (a reflected IRQ after `mega_pmtail`'s `sti`) returns
into the tail, which is still intact: nothing writes the scratch before the
UI task. Batch 3 touches only code that runs before `mega_pmtail`. The
86Box check: see ROWS TO RUN.

**Hibernate**: kern_mega's resume is posted to `ui_task`'s first pass,
after `kmain_hic`. The park's sum covers `COLD` + `MEGA_SIZE` (the
persistent part only), so a resume never reads the tail. The cross-build
rule holds: the image's build stamp moves with the kernel, as before.

## REFUSED

* **msp2 DEFERRED 5, `mega_tset`'s store pairs through a helper.** There
  are five `mov [x+2],ax / mov [x+4],dl` pairs. A `stosw`/`mov [di],dl`
  helper with ES = DS costs about 1 byte per site in `mov di,x` plus the
  helper's ~6 and its call. That comes to -2 at best and 0 more likely, so
  msp2's ~10 was the stores without the setup. Not built.
* **`stik_boot`, `as_bootc`, `kl_boot_x` into the tail**: they run in real
  mode too (`kmain_hic` calls them on a refused machine), and the tail is
  heap there.
* **Inlining `mega_rung` at both callers** (msp2 DEFERRED 4 as written):
  -4 at most. The fall-through (TAKEN 3) is the same idea and smaller.

## DEFERRED

Estimates, labelled; pass 4's list.

1. **A second tail for the switch's own real-mode body, BEYOND the
   scratch** (estimate ~-700 conventional on every refused machine, 0 above
   1MB).
   - What would move: `mega_enterf`'s `.room` (the bootstrap, the GDT/LDT
     build, `mega_idt_build`), `mega_coldupf`, `mega_mdesc`, `mega_hilin`.
     That is ~700 `.cold` bytes that run once, from the LOW rung, before
     the copy-up.
   - Why it could work: `.mega`'s rung is in conventional memory at
     `MEGA_RAM` during the switch, so real-mode code there can be
     far-called as `MEGA_RAM:x`.
   - Above 1MB it is a move (`.cold` -> `.mega`, code area unchanged unless
     it lands under the scratch, which is full). But on a REFUSED machine
     the `.mega` rung goes to the heap and `.cold` does not, so those bytes
     come back there.
   - The catch: the part that runs before the CPU test on an 8086 must
     assemble `cpu 8086` inside `.mega`. And `mega_coldupf`'s
     "runs in the `.cold` it copies" argument (SPEC.md 50.6.9) would have
     to be rewritten for `.mega`.
2. **`wm_su_drop_allf`** (`wm.inc`, 4 bytes of `.text`): its only caller
   now is `mega_hiboot`. A `.text` twin of `mem_tretf` (a bare `retf`) lets
   the tail reach `wm_su_drop_all` by a `MIT_CNEAR`-style frame, so the
   door goes. That is -4 `.text`, +~4 tail, and the tail has 3 free: it
   wants another byte out of the tail first. CROSS-FILE (shvid owns
   `wm.inc`).
3. **More tail room**: the scratch is the ceiling (1,510 bytes, 3 free).
   Anything else that runs once in protected mode after the switch
   (`mega_ivt_sync`'s first build is the obvious one, if it can be split
   from its runtime callers) only pays if something already in the tail
   shrinks. `mega_hiboot`'s FAT-window loop and `.one` are the largest
   bodies there (~200 bytes).
4. *(taken - TAKEN 4.)*
5. **msp2 DEFERRED 6** (`mega_wrprobe`'s MEGA_E9 `.said` out of the blob,
   -53 blob on the diag builds only): megados's.

## WANTS THE OWNER

None. No message, limit or diagnostic changed. MEGATRAP=1 builds no longer
log `mega_strcal`'s two calibration "(boot)" traps, because those faults
never reach `mega_gpw` now. That is a knob build's E9 log, not a shipped
diagnostic.

## WANTS AN ABI BREAK

None. Everything here is kernel-internal: `kmain`, the switch, the tail,
the doors and the boot's own words. No cell, header or format is near it.

## CROSS-FILE

* **pmsw**: TAKEN 4 is in pmsw's range, taken after pmsw finished, at the
  coordinator's word. TAKEN 3 also changed `mega_enterf`'s refusal tail.
* **pmsvc**: merged (THE MERGES): `mega_strfix` holds the flag in AL now.
* **shvid**: DEFERRED 2 (`wm_su_drop_allf`, `wm.inc` ~9619). Its comment
  still names `mem_hicaches_f`.
* **all**: comments outside my files still name the routines that moved:
  - `disk.inc` 9194/9196/9217/11788 and `mod.inc` 605/966/975: shdisk,
    shmem;
  - `mouse.inc` 3583/4021: shvid;
  - `wallmod.inc` 19: moddisk;
  - `memory.inc` 3938: shmem.

  In each, read `mem_xlatf` / `mem_hicaches_f` / `drv_hiboot_f` /
  `mod_hiboot` / `mega_modvfixf` as `mega_xlat` / `mega_hiboot` /
  `mega_modhi`.
* **coordinator**: `tests/megaseg.txt` is not edited (overhead 3,666 of
  3,763 allowed). The blob is unchanged, so its room is as pass 2 left it
  for every knob. MEGATRAP, MEGADIAG and MEGADIAG+BOOTMARK were assembled
  (with `-DKERN_KNOB`) at every commit.

## ROWS TO RUN (named, not run)

Bochs (`tests/megaport.txt`, suite `mega*`):
* `megainst`, `megahma`, `megaxmove`, `megahuge`, `megatbl`: the switch,
  the tail, the copy-up and the pool right after it.
* `megahigh`, `megaown`, `megamod`, `megamodcache`, `megaovl`, `megarehome`:
  `mega_hiboot`, which carries drivers, modules and caches up and owns the
  claims.
* `megafont`, `megacdrom`, `megafdnat`, `megapmmouse`, `megakbtrip`:
  `mega_mods_fix`/`mega_vfix*`/`mega_fkvec` and the read-ahead store.
* `megaflt`, `megatrap0`: `mega_gpw`/`mega_strfix` without the strcal
  test, and the calibration by gate swap.
* `megadosp`, `megadosroom`, `megahiber`, `megahibfull`, `megap2hiber`:
  the park's scratch over the tail, and the resume.
* `stiknodesk`, `stikhiber` (kern_mega legs) and `rdboot`: `kmain_hic`'s
  order.
* the build matrix's `megadiag`/`megatrap` rows (`soak -k buildmatrix`):
  `MEGA_SCR_OFF`'s knob arm.

86Box (the 286 reset path and an AT BIOS; docs/86BOX.md):
* `megahw86`, `megabrdg86`, `megargw86`, `megarmb286`;
* `vm/286-mega` through `tools/os88box.py`: boot to a desktop with `faults`
  empty, then a DOS program out and back (the park's scratch over the
  tail, then a reset-path reflection);
* the refused arm on a 286 with too little extended memory, which no Bochs
  row reaches (pass 2's note): the refusal now jumps into `mega_rung`.

## DEFECTS FOUND

* None in behaviour.
* Pass 2's note's comment defect (`mega_enter` "keeps BX") still stands.
* The brief's ownership is ambiguous: bootonce's row names "the gate's
  halves", and pmsw's row names `mega_enter*` and msp2/bootonce DEFERRED 2.
  This branch read `mega_bgdt` as pmsw's and edited only the refusal tail
  of `mega_enterf` (CROSS-FILE).
