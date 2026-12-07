# msp3 / elmerge - elendilon merged into kern_mega size pass 3

The owner: *"Merge to elendilon. Some work there has touched mega's memory
system, so you may need to do some substantial/real work."*

- **OURS**: `claude/mega-size-pass-ncei1j` at `ca166d2f8`, kern_mega size
  pass 3 (SUMMARY.md and the notes beside it).
- **THEIRS**: `origin/elendilon` at `a45c52687`, sixteen commits since
  `d7793edb8` (the last elendilon commit the pass had merged, and the merge
  base). The ones in the way: `4c3de498d` (ONE pool claim body, kernel
  claims above 1MB by default, SPEC.md 50.6.14), `c4799d845` and `d35979c0f`
  (a raise cache above 1MB, off the huge claim, 11.96.19), `1ef2af511` (the
  raise cache in BANDS), `89547c846` and `b2a19fcb4` (pins), `82ef72822` and
  `1c51f4235` (the PS/2 Model 25/30's ROM-road mouse, 9.9.10), and INSTALL /
  fprog (`d4329ddb3`, `f1b9ff5d2`, `aff48404f`, `c573a0850`), whose ABI bump
  of `tools/abi.lock.json` is kept as theirs (our side never touched it).
- **The merge**: `d7b4e869b`, a real two-parent merge. This note is the
  commit after it.

## The conflicts, and how each was resolved

`git merge` stopped in `kernel/mega.inc` (12 hunks), `kernel/memory.inc`
(9) and `SPEC.md` (3); every other file merged on its own and was then
checked by hand (below). Resolved with diff3 against `d7793edb8`, so each
hunk was read as "what did each side change", never as a side to keep.

### kernel/mega.inc

| hunk | ours | theirs | resolution |
|---|---|---|---|
| `mega_hugef` / `mega_claimf` (the auto-merged body and its `.met`) | `mega_hugef` with `push word MEGA_SEL_LDTD / pop es` and `[bp+8]` without `ss:` | `mega_hugef` became `mega_claimf`, the pool's one claim, `.kc` the kernel's purgeable tag | **theirs' body, our forms**: `push word`, and `[bp+12]`, `[bp+12]` and `test byte [bp], MCL_RUN` without the `ss:` (-3). Every jump to `mega_hugef.o` (`mega_hugebf` twice) is `mega_claimf.o6` |
| `mega_hugebf`'s tail | the pass's shared `.noc`/`.no` moved up, `mega_hgcntx` placed after it | `jmp mega_claimf.o6` | **ours**, with theirs' target name |
| `mega_hiclaim(f)` | pass 3 made the body the far routine (`mega_hiclaimf`), its tag test on `.lv`'s BH, and added `mega_ldtfreenf` in front | deleted (to `mega_claimkf`), a parity `nop` in its place | **theirs' deletion; our `mega_ldtfreenf` kept; the `nop` dropped** (its parity was theirs' layout's, below) |
| `mega_hiclaim2` / `mega_hifree(f)` | `mega_hiclaim2` shortened; `mega_hifree` became the far body `mega_hifreef` | `mega_hiclaim2` deleted; `mega_hifree` frees a pair's BOTH halves and a claim's selector never a second time | **theirs' fix in our far body**: `mega_hifreef` frees the data half then the code half for a pair and nothing more for a claim (`mx_unsel` has). Theirs' new `mega_ldt_alloc2f` door kept |
| `mega_modhif` (three hunks) | `mega_hiclaim2`, `mega_xdstset`, `(CF = 0 out)` from `mx_lcopy` | the pair through `mega_claimf`'s `MCL_CODE`, the code half returned | **theirs re-expressed**: the KB as `dec / shr ax, 10 / inc` (286, PM-only: `mod_hi` tests `[mega_pm]`), `xchg ax, dx`, `mega_xdstset`, and `sub ax, 8` whose CF = 0 replaces the `clc` (the data half is 12 or more) |
| `mega_xmwalk`'s comment, `mega_kregrowf`'s comment | `mega_hiclaimf` | `mega_claimkf` | theirs' names |
| `mega_claimhf` / `mega_claimdf` | pass 3's shared `.x` tail | deleted (`mega_claimf`'s DL = 0 and `MCL_DMA`) | **theirs** (the saving is moot: the routines are gone) |
| `mega_pkghif` / `mega_imghuge` (deleted here by ours) | pass 3 FOLDED `mega_imghuge` into `mega_pkghif`, sharing `mega_imghif`'s frame (`.b`) and ends and a helper `mega_imgsrc` | both rewritten onto `mega_claimf`'s `MCL_CODE` | **ours' shape, theirs' claim**: `mega_imghif` and `mega_pkghif` share a NEW helper `mega_imgpair` (AX = the KB, SI = the pair's bytes, BL = the owner -> the pair through `mega_claimf`, `[mega_xdst]` and `[mega_xsrc]` set, the data half in AX, `[sch_lock]` raised on success). `mega_imgsrc` and `.free`/`.nol`/`.no` are gone. Theirs' `xor bx, bx` before each call is not needed (a named owner's BX is no ask: `mega_claimf.top` zeroes BH) and was not carried. The KB: `shr ax, 10` / `shr ax, 5` (286; both doors are `.mega`, reached only from `ld_hisi` after `[mega_pm]` and `drv_hi` after `[mega_on]`, or the init tail) |

A first form of `mega_imgpair` banked the data half UNDER its return, as
`mega_imgsrc` had; on the refusal path it does not, and `stkbalance` named
both callers' `.out` reached at two depths. It returns AX instead and each
caller pushes it (+1 byte, and `stkbalance` is clean: 28 banking routines,
our tip's 29 less `mega_imgsrc`).

### kernel/memory.inc

| hunk | resolution |
|---|---|
| `mem_claim_x`'s kern_mega arm (two hunks) | **theirs**: every kernel TAG to `mega_claimkf` first, conventional past 64KB a run (`mega_hugec`). Ours' arm (`mem_hitag`, the `shl ax, 10` under `cpu 286`, -3) is moot and went with it. Theirs' three-byte `mov bx, 0` (a parity byte in their layout) is `xor bx, bx`, and the far call is `COLDCALL` (both `.cold`), -2 |
| `mem_claimp_x` | **ours** (`call osapi_mem_p.kb`, pass 3's shared KB), theirs' comment |
| `mem_hitag` | **theirs' deletion** (no `nop`). Pass 3's `mem_hipool` - "a pool selector AND one of mem_hitag's tags", five bytes in front where each site spent ten - is KEPT and re-defined as theirs' test: `mem_ishidx`, then `cmp bh, MEM_PG_MIN` (a kernel tag, not an owner word). 9 bytes for two sites of 5, against theirs' two of 10 |
| the init tail's doors (`mem_tval` ... `mem_tfreec`) | **ours**: theirs' `mem_hicaches_f.one` and `mem_hiclaims` edits were made to bodies pass 3 had MOVED to `megainit.inc` (below) |
| `mem_free_x`, `mem_regrow` | `call mem_hipool / jc .conv` (ours) with theirs' meaning and comments; `mem_regrow` keeps ours' `COLDCALL mega_kregrowf` |
| `mmf_osapi_mem_huge`, `osapi_mem_p` (`.mpool`, `.mdma`) | **theirs' calls** (`mov dx, MCL_RUN`; `cwd`; `mov dx, MCL_DMA`) through **ours' `COLDCALL`** |

### SPEC.md

Three hunks, each a sentence both sides edited: §6's font copy and §26's
shortcuts table (ours had renamed `mem_hicaches_f` to `mega_hiboot`, theirs
`mega_hiclaimf` to `mega_claimkf` and "on mem_hitag's list" to "a kernel
tag") and §50.6.8's "the tag is kept" (both). Each takes both renames.
Elsewhere theirs' text named routines pass 3 had renamed, now the current
names: `mega_hiclaims` (was `mem_hiclaims`), `mega_hifreef`, `mega_hiboot`'s
(11.96.19's "the same entry is ... `mem_hicaches_f`'s"), and the
`MCL_CODE` row's `mega_imghuge` (now `mega_pkghif`'s keep over 64KB, through
`mega_imgpair`). §50.6.14 gains a paragraph, **Merged with kern_mega size
pass 3**, saying where the body lives in this tree, and that its own parity
bytes were theirs' layout's.

## elendilon's change, re-applied to code pass 3 had moved or rewritten

- **The init tail** (`kernel/megainit.inc`, bootonce's): `mega_hiboot`'s
  `.one` was `mem_hicaches_f`'s and `mega_hiclaims` was `mem_hiclaims`;
  theirs edited the old bodies in `memory.inc`, which git applied to
  nothing. Re-applied by hand: `.one` asks `mega_claimkf` for the KB that
  hold the claim, `mega_hiclaims` asks `mega_claimf` with DX = 0 (the
  driver's own ES, one selector).
  **The tail had no room**: bootonce left it 3 bytes under the park's
  scratch, and with `MEGA_SIZE` now exactly on a paragraph (0x5360, so no
  rounding slack) the plain translation came to 1,514 of 1,510. Written
  smaller it is 1,510 of 1,510: `.one` tests the KB against 63 (`cmp ax,
  imm8`, a byte under `cmp cx, 63 << 6`, and the same claims), reloads the
  low claim's paragraph from the word that names it instead of banking DX,
  and `mega_hiclaims` uses `cwd` (AX <= 64) for `xor dx, dx`. **The tail
  fits EXACTLY**; the next byte added to it needs a byte out of it, or a
  `.mega` change that leaves `MEGA_SIZE` off a paragraph.
- **`mega_imghif` / `mega_pkghif`**: above (`mega_imgpair`).
- **`mega_hifreef`**: theirs' double-free fix, in pass 3's far body.
- **`mem_hipool`**: pass 3's helper, theirs' question.
- **`mega_claimf`**: pass 3's `mega_hugef` micro-forms carried into the new
  body.

Every other file merged cleanly and was read against theirs' diff:
`disk.inc` (`dsk_rah_want` on `mem_claimp_lo_x`, `dsk_rah_wanthi` on
`mega_claimkf`), `diskw.inc` (`dskw_hzseam` on `mem_claim_lo_x`;
`dws_commit`'s `jz short .none` still reaches), `hiber.inc` (the four
`mem_claim_lo_x` sites and the Model 30's re-arm, `%ifndef KERN_MEGA`),
`driver.inc`, `compress.inc`, `diskops.inc`, `assoc.inc`
(`asc_use_x.claimed`), `kerndos/kdshim.inc` (`mem_claimp_lo_x`), `wm.inc`,
`mouse.inc`, `moudiag.inc`, `fprog.inc`. A census of every claim-door call
site (`mem_claim*_x`, `mmf_mem_claim*`, the `_lo` doors, hiber's
`mov bp, ...`) in the merged tree against theirs is the same list, but for
the two `mem_hipool` calls: no claim pass 3 added or moved goes to the pool
that theirs' census kept conventional.

`dsk_rah_wanthi` was also made smaller: the store's KB is its SECTORS halved
and rounded up (`mov cl, DSK_RAH_SECS / mul cl / inc ax / shr ax, 1`, the
guard on `DSK_RAH_RUNS * DSK_RAH_SECS * 512 < 65536` keeping the product in
AL x CL), not its bytes shifted by ten - 8086 code, -4 - and its call is
`COLDCALL`, -1.

## Savings dropped, and why

- `mem_claim_x`'s arm (`dec / cmp / inc`, `shl ax, 10` under `cpu 286`,
  no `clc`: pass 3's -3): theirs replaced the arm.
- `mega_hiclaimf`'s and `mega_hiclaim2`'s shrinks, `mega_claimhf`'s shared
  `.x` tail (pmclaim, pmmem): the routines are deleted.
- `mega_imgsrc` (the return-banking helper): folded into `mega_imgpair`,
  which costs a byte more for each caller's push than the trick did, so
  that `stkbalance` can prove the depths.
- `mem_hipool`'s FIVE bytes (`call mem_ishidx / jc mem_hitag.no` in front
  of the list) are nine now (theirs' test has no list to fall into); still
  -1 net against theirs' two inline sites.
- Kept: everything else pass 3 saved. kern_big, kern_small and kern_emu
  carry exactly pass 3's figures (`.cold` -14/-13, `.ovl` -4 against
  theirs).

## The 286 audit of elendilon's code (x286's rule)

`kernel.asm` is `cpu 8086`; `mega.inc` is `cpu 286` from its line 229 to
its end and `megainit.inc` throughout; everything else is 8086 but for
`cpu 286` blocks that each carry their proof. So elendilon's new code in
`wm.inc`, `mouse.inc`, `moudiag.inc`, `hiber.inc`, `fprog.inc`, `disk.inc`,
`diskw.inc` and `memory.inc` CANNOT hold a 286 opcode: nasm refuses one at
`cpu 8086` (and every kernel assembled). The audit is of mega.inc's and the
tail's:

| routine | 286 opcodes | reachable in real mode? |
|---|---|---|
| `mega_claimf` / `mega_claimkf` (`.cold`) | `push word MEGA_SEL_LDTD` (pass 3's form) | the routine IS reachable in real mode (`OSAPI_MEM_HUGE`, `OSAPI_MEM_P`), so nothing before `cmp byte [mega_on], 0 / je .no` may be 286: the six pushes, two more, the `cmp`. The `push word` is after it. Theirs' own body: no 286 opcode |
| `mega_ldt_alloc2f` (`.mega`) | none (its callee's, PM-only: `mega_claimf` after `[mega_on]`) | via `mega_claimf` only |
| `mega_hifreef` | none new | callers: `mem_free_x` and `mod_free_row` behind `mem_ishidx`, `dsk_rah_*` behind `[dsk_rah_hi]` |
| `mega_modhif` | `shr ax, 10` (new) | `mod_hi` only, after `cmp byte [ss:mega_pm], 0` |
| `mega_imghif`, `mega_pkghif`, `mega_imgpair` | `shr ax, 10`, `shr ax, 5` (new; theirs' had `mov cl / shr cl`) | `ld_hisi` after `[mega_pm]`; `drv_hi` after `[mega_on]`; `drv_hi_move` from those and the init tail |
| `.one`, `mega_hiclaims` (the tail) | `shr ax, 6`, `push word` (pass 3's) | the init tail: protected mode by construction |
| `mem_claim_x`'s arm, `mega_hugec` | none | behind `[ss:mega_pm]` |

**Defect found on theirs' side, by design not this merge's to change**: the
Model 25/30's ROM-road mouse (`mou_p2bi`, SPEC.md 9.9.10) is
`%ifndef KERN_MEGA`, so kern_mega on those 8086 machines - which pass 3
(fix8088) made bootable - still answers "no mouse" there. CLAUDE.md calls
"not on mega" a gap to close unless the owner agreed; flagged, not closed.

## The other rules

- **fixxm** (no flag writer between a refusal's `stc` and its `ret`):
  `mega_claimf` (`.nol: stc / dec / pop / jmp / pop / retf`, `.no: pop /
  stc`), `mega_hugebf.no`, `mega_imgpair.no` (`dec` keeps CF),
  `mem_claim_x`'s `stc / pop cx / ret` - all clean.
- **The init tail** holds only what nothing calls after `mega_hiboot`
  returns: unchanged (two bodies edited, nothing added or called into it).
- **hotpar**: kern_big and kern_small green. **kern_mega** against pass
  3's tip with t_hotpar's kern_big list (`os88rdiff kernel HEAD . -D
  KERN_BIG -D KERN_MEGA --build build/megak --hot-file`): every hot routine
  kern_mega has is `same` at an EVEN shift. The plain merge left
  `dsk_xfer`, `dsk_runcap` and `dsk_next_clus_x` (`.cold`) at +3 (with
  `xor bx, bx` already in the arm); the `COLDCALL` in `mem_claim_x`'s arm
  brought them to +2 without a pad. `dsk_rah_wanthi`'s -5 comes after them,
  and the run after it (+3, odd) holds no hot routine. Theirs' parity
  `nop`s were measured against THEIR base's layout, which this tree does
  not have, so they were not carried.
- **pins** (`t_pins`, `pinsrt`), **seg0**, **cswrite**, **toast**,
  **kernmods**, **image**: green (rows below).
- **stkbalance**: 0 unbalanced on the merge and on both parents. **ovlchk**:
  the same 22 checks green on all three.
- **Knob kernels** on kern_mega (`MEGA_TRAPLOG`, `MEGA_DIAG`,
  `BOOT_MARK`+`MEGA_DIAG`, `MEGA_E9`, `MEGA_FDMASK`, `PIC_LOSE`, `GFXAUDIT`,
  each with `KERN_KNOB`): all assemble.

## Sizes (assembled; `kernsize`, both parents built in trees of their own)

| | ours `ca166d2f8` | theirs `a45c52687` | merge |
|---|---:|---:|---:|
| kern_mega `.text` | 45,005 | 45,315 | 45,089 |
| kern_mega `.bss` | 5,213 | 5,218 | 5,214 |
| kern_mega `.cold` (above 1MB) | 50,138 | 52,582 | 50,141 |
| kern_mega `.mega` that persists | 21,504 | 24,672 | 21,344 |
| kern_mega `KERN_SIZE` at boot | 135,168 | 141,312 | 135,168 |
| kern_mega resident (`MEGA_RESIDENT`) | 61,952 | 61,952 | 61,952 of 68,096 |
| kern_big `.text` / `.cold` / `.ovl` | 39,557 / 37,362 / 2,101 | 39,733 / 37,376 / 2,105 | 39,733 / 37,362 / 2,101 |
| kern_big `KERN_SIZE` | 95,232 | 95,232 | 95,232 of 100,864 |
| kern_small `.text` / `.cold` / `.ovl` | 28,871 / 20,464 / 1,484 | 28,955 / 20,477 / 1,488 | 28,955 / 20,464 / 1,484 |
| kern_small `KERN_SIZE` | 56,832 | 56,832 | 56,832 of 64,000 |
| kern_emu `KERN_SIZE` | 95,232 | - | 95,232 of 100,864 |
| `tests/megaseg.txt` reading | 3,474 | 3,612 | **3,382** |

(SUMMARY.md's 135,680 and 21,558 are from before `subseg`; the tip's own
build reads 135,168 and 21,504.)

kern_big, kern_small and kern_emu are theirs plus pass 3's `.cold`/`.ovl`
exactly. kern_mega is pass 3's tip plus theirs' `.text` (+84: the raise
cache's bands, fprog's lent cell and the rest of the sixteen commits) and
`.bss` (+1); above 1MB, `.cold`
+3 and the persisting `.mega` -160 against pass 3's tip (theirs' one body
replacing four, against pass 3's already-shrunk four), the whole of it
above 1MB once the switch has run.

**`make budget-check`**: every kernel meets its budget exactly - kern_big
95,232 of 100,864, kern_small 56,832 of 64,000, kern_emu 95,232 of
100,864, kern_mega resident 61,952 of 68,096. Nothing was over.

**`tests/megaseg.txt`** ratcheted 3,474 -> 3,382 with its reason line:
kern_big's segment grew 177 bytes in the merge and kern_mega's 85 (the
Model 30's road is kern_big's alone).

## Gates

`nice make -j1` (the fast tier: 59 passed, 1 skipped, 0 failed - `pins` is
full-tier, `hotpar`, `image`, `stkbalance`, `ovlchk`, `toast`, `api-abi`
among the 59), `make mega`, `make small`, `make emu`, `make budget-check`,
`checkdocs` (0 problems), `docs/INDEX.md` current (os88index).

## Rows

Once, at the merge (`d7b4e869b`, rebuilt there), with QEMU 9 on PATH:
`python3 tools/os88test.py soak -k ... --marty-jobs 3`, the union of the
brief's list and what the merge can reach - elendilon's own rows
(`bigsave`, `mega-bigsave`, `mega-bigsave-1m`, `megakclaim`,
`megakclaim1m`, `ps2m30`, `paintsu`, `tmrepair`, `install`,
`setupwizard`, `setupfixed`, `megashed`, `pinsrt`), the kern_mega memory
rows, `mega8088`, `hotpar`, `cswrite`, `seg0`, `kernmods`, and every row
behind a claim shape `mega_claimf` now makes or a site this merge edited
(`OS88_HIGHMEM` ports and DMA heads, the bridge and huge rows, the module
pair rows, the init tail's moves - `megafont`, `mega-icostore`,
`mega-desksc` - the conventional-only doors - `mega-diskclone`,
`mega-czjoin`, `mega-hibsumok` - and the raise-cache rows on both kernels).

**105 passed, 0 failed, 0 skipped** (1,138 s). No row skipped: Bochs, 86Box,
MartyPC, QEMU 9, the C toolchain and rgbds were all present. Nothing went
red, so no parent A/B was needed.

`bigsave`, `clipkeep`, `cswrite`, `hotpar`, `install`, `kernmods`, `mega-a2move`, `mega-assocopen`, `mega-bigsave`, `mega-bigsave-1m`, `mega-btnmove`, `mega-c64move`, `mega-clipkeep`, `mega-czjoin`, `mega-deskclip`, `mega-desksc`, `mega-diskclone`, `mega-dmgcull`, `mega-dosxms`, `mega-dosxmsq`, `mega-drvcall`, `mega-drvmove`, `mega-editmove`, `mega-editmove-frotz`, `mega-ethernet`, `mega-fcpcopy`, `mega-heapcheck`, `mega-heapdrv`, `mega-heaphi`, `mega-heapmap`, `mega-heapscrl`, `mega-hibsumok`, `mega-icostore`, `mega-lzmod`, `mega-lzmod-dialog`, `mega-lzmod-lz4big`, `mega-paintmove`, `mega-pkgmax`, `mega-pkgmove-browser`, `mega-pkgmove-texpad`, `mega-rcmove`, `mega-rdmove`, `mega-rdxms`, `mega-regmove`, `mega-rehomemove`, `mega-ringmove-audio`, `mega-ringmove-midirack`, `mega-ringmove-tracker`, `mega-sheetmove`, `mega-sndmove`, `mega-stikmove`, `mega-trackmove`, `mega-wdheapmove`, `mega-weavemove`, `mega-zoomsave`, `mega8088`, `megabrdg`, `megabrdg86`, `megadosroom`, `megafont`, `megagbpk`, `megahiber`, `megahibfull`, `megahigh`, `megahma`, `megahpk`, `megahuge`, `megahw`, `megahw86`, `megahwbig`, `megainst`, `megakclaim`, `megakclaim1m`, `megamod`, `megamodcache`, `megaown`, `megap2hiber`, `megaparvb`, `megaparvp`, `megapixel`, `megapkg`, `megapxhuge`, `megapxhugez`, `megarehome`, `megargw`, `megargw86`, `megarsq`, `megasbhold`, `megashed`, `megasndup`, `megasndword`, `megasweep`, `megatree`, `megavidring`, `megaxmove`, `paintsu`, `pinsrt`, `ps2m30`, `seg0`, `setupfixed`, `setupwizard`, `tmrepair`, `vbtmega`, `x3mega`, `zoomsave`.

No soak tier and no `test-full` (the coordinator's). Every emulator and Xvfb
the run started was stopped, and the boot cache dropped.
