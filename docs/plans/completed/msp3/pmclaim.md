# msp3 agent "pmclaim" - claims, regions and OSAPI_SEG above 1MB

kern_mega size pass 3 (BRIEF.md), agent **pmclaim**: `kernel/mega.inc` lines
12952-end at the base `33356f648`. That range covers claims and regrow,
module and region ownership, the `.mega` bodies low code calls, and the
video and VESA arms at the file's end. Branch `msp3-pmclaim`.

Every line touched is inside mega.inc's `%ifdef KERN_MEGA`, so no other
kernel assembles any of it. The saving is almost all `.mega`. The largest
single item is OSAPI_SEG's dispatch. The base's compare ladder had bodies
past a short jump's reach, so ten of its tests were relaxed to five bytes
each.

## BASE AND TIP

Per section, `tools/os88rdiff.py kernel 33356f648 . -D KERN_MEGA`. Its build
number is pinned on both sides, so these are exact.

| kern_mega | `.text` | `.bss` | `.cold` | `.lowbss` | `.vgabuf` | `.mega` | `.boot2` | `.ovl` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `33356f648` | 45,231 | 5,217 | 52,576 | 5,602 | 336 | 24,848 | 3,354 | 3,274 |
| tip | 45,231 | 5,217 | 52,568 | 5,602 | 336 | 24,384 | 3,354 | 3,274 |
| **delta** | 0 | 0 | **-8** | 0 | 0 | **-464** | 0 | 0 |

* **The resident sum** (`/tmp/msp3/secs.py`: `.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`.mega`)
  is **-472**. None of it is conventional memory once the machine has
  switched, because `.cold` and `.mega` both go above 1MB there.
* **`tools/kernsize.py --json`**, base against tip:
  * `ksize` (`KERN_SIZE` at boot) is 141,312 -> 140,800, which is -512, one
    rung.
  * `megapara` is -32 paragraphs.
  * `mres` (conventional memory after the switch) stays at 61,952.
  * `mscr` stays at 1,510.
  * `text` differs by +12 in that table only because the two trees have
    different build numbers. rdiff pins the build number and says 0.
* **Incidental, in shvid's `fsx.inc` `.mega`.** `fsx_rlist` is 194 -> 191 and
  `fsx_rupf` is 187 -> 184. Each had a near jump that became short because
  this range shrank. They are counted in the -464 and are not this agent's
  edits.
* **`os88megaseg` overhead** stays at 3,704, inside the 3,763 that
  `tests/megaseg.txt` allows. That file is not edited.
* **The other kernels are byte-identical.** rdiff reports 4,674 routines the
  same for kern_big, 2,639 for kern_small and 4,674 for kern_emu, with 0
  changed in each.
* **Module images** (`/tmp/msp3/mods.py`): every `.drv` image is the same
  size. Two packed files move by a few bytes because the kernel addresses
  they fix up moved: `diskops.drv` is +3 and `extd.drv` is +1.
* **`MEGA_DIAG` knob**: it assembles. rdiff with `-D KERN_MEGA -D MEGA_DIAG`
  gives `.cold` -8 and `.mega` -464.
* **Gates**, all passed:
  * `nice make -j1 mega`;
  * `nice make -j1`, where the fast tier passed 56, failed 0 and skipped 4
    for want of cc (`stkbalance`, `ovlchk` and `hotpar` among the passes);
  * `python3 tools/os88ovlchk.py`;
  * `python3 tools/checkdocs.py`;
  * `tools/stkbalance.py kernel/*.inc`, where the tip's 79 findings are the
    base's 79, line for line.

## TAKEN

All bytes below are kern_mega `.mega` unless marked. rdiff measured each
routine's size; the cycle figures are 286 clocks.

1. **OSAPI_SEG's dispatch through a table (`mega_segf`): -135.**
   * **Before:** `mega_segf` was a 535-byte ladder of compares, and its far
     bodies made ten of the tests relaxed `jncc +3 / jmp near`. `mega_segbw`
     was a 63-byte separate routine.
   * **After:** a 25-byte dispatcher indexes `mega_segtab`, which is 15 words
     in verb order. `%error` lines pin that order. The bodies are
     `mega_segfv` (392 bytes), with SEG_BWIN's body (`.bw`) written in.
   * **The new pieces:**
     * One SKIPF2 reason chain (`.snone`/`.spast`/`.sno`/`.sn3`, then `cbw`)
       serves every refusal.
     * SEG_WIN and SEG_WINL share one body.
     * SEG_SUB and SEG_SUBC derive their access byte from the verb. An
       `%if` checks the 9Ah.
     * `.free` shares one unwind.
     * `.lin` lost a save of CX that `mega_selbase` keeps.
   * **`mega_padd`** (16 bytes): DX:AX += SI paragraphs. It replaces four
     open-coded sums in SEG_AT, SEG_SUB, SEG_TILE and SEG_HND.
   * **SEG_AIM** (the rate hook's verb, `mega_segaim`) is about 25 clocks
     faster at the dispatch. SEG_SUB, verb 3, early in the old ladder, is
     about 18 clocks slower, and it is not on a hot path.
   * **`stkbalance`:** the dispatch's `ret` into a body is marked
     `STKBALANCE-OK` with its reason. The bodies are a global of their own
     (`mega_segfv`), so the gate walks every arm from `mega_segtab`'s `dw`
     rows instead of skipping them.
2. **`mega_segaim` (hot, legal in the rate hook): 146 -> 128, -18.**
   * The owner-and-unbound test is one word compare, `mov bh, 1 / cmp
     [es:di+2], bx`, where there were two compares. That is -5 bytes and
     about 7 clocks faster.
   * The reach test is `or dx, dx / mov cx, 0xFFFF / jnz / xchg ax, cx /
     jcxz / dec cx`. That is -3 bytes and cycle-neutral.
   * One unwind serves both ends, `xor ax, ax / CLC_OR_STC`. That costs +1
     clock on the success path.
   * The reasons are a `.past`/`.not` SKIPF2 chain.
   * **Net on SEG_AIM: about -31 clocks.**
3. **`mega_segtile` 237 -> 202 (-35) and `mega_segh` 203 -> 167 (-36).**
   * Both use `mega_padd`.
   * The reason chains sit where their jumps stay short.
   * `mega_segh` loads ES = LDTD once. Its free path pops the caller's ES
     before `mega_ldt_free`, which keeps the 14.46 behaviour.
4. **Package regions above 1MB: -59 net.**
   * `mega_imghuge` (141 bytes) had one caller. Its body is now
     `mega_pkghif`'s, sharing `mega_imghif`'s frame and failure ends:
     `.b`, `.nol`, `.free`, `.no` and `.done`.
   * `mega_imgsrc` (11 bytes, `STKBALANCE-NET: +1`) sets `[mega_xsrc]` and
     banks the pair under its return for `.done`.
   * A dead `push bx / mov bx, ax / pop bx` around `mega_ldt_alloc2` goes,
     because that routine keeps BX.
   * imghif + pkghif + imghuge was 274 bytes and is now 215, with the new
     `mega_imgsrc` counted in the 215.
5. **`mega_pkghifree`, two routines written in: -17.**
   * `mega_rgnsubfree` (95 bytes) and `mega_imghifree` (28 bytes) are each
     written in at their one call.
   * `mega_drvhifree` is now a 5-byte `jmp short` into its tail.
   * The pair is freed data half first. `mega_ldt_free` keeps AX, so the
     order needs no save, and the free order is not observable.
   * Was 14 + 95 + 28 + 6 = 143 bytes; is now 121 + 5 = 126.
6. **`mega_subsegf` with `mega_rgnconv` written in: -39** (201 + 47 = 248
   bytes, now 209).
   * The failure tail moved up so the early jumps stay short.
   * Success and failure share `CLC_OR_STC / dec byte [sch_lock] / pop es /
     popa / retf`. `dec` keeps CF.
7. **`mega_mvblk` rewritten: 129 -> 92, -37.**
   * The rebase walk calls `mega_cdin`. That routine already excludes
     windows (14.80), exactly as the old in-line `iswin` test did.
   * The drop is BL:SI, computed once, and each entry is
     `sub [es:di+2], si / sbb [es:di+4], bl`.
8. **`mega_seglow` 184 -> 165 (-19) and `mega_xdstset` (+8, new).**
   * `mega_xdstset` sets `[mega_xdst]` from DX:AX. It is beside
     `mega_xsrcset` in spirit and has five callers: imghif, pkghif, seglow,
     drvlow and drvup.
   * Two of those, drvlow and drvup, also use `mega_xsrcset` now.
   * seglow drops a save of BX around `mega_selbase` and shares one tail
     through SKIPAL1.
9. **The lent driver: `mega_drvlow` -8, `mega_drvup` -11, `mega_drvivt` -2.**
   * drvlow's unwind is CLC_OR_STC.
   * drvup reads its banked row as `pop si / push si`.
   * drvivt loads ES with `push word MEGA_SEL_LOW0 / pop es`.
10. **The claim pair (KERN-MEGA-MEMORY-PLAN MC7.4): -15 in all.**
    * **`mega_mpnewf` (-1):** its `clc` goes, because both ways in leave
      CF = 0: the compare against 0, and the `add ax, 8` (the data half
      exists).
    * **`mega_mpfreef` (-2):** frees the data half and then the code half,
      with no save.
    * **`mega_mpmovef` (-6):** carries the move's high byte in DH, which
      `mega_cdin` never reads. That drops BP and a push/mov/pop per rebased
      descriptor, about 10 clocks each in the compactor's walk.
    * **`mega_cdin` (-6):** compares in whole paragraphs,
      `(DH:BX) >> 4 < CX`, which equals the old byte compare for any CX. It
      leaves through SKIPAL1. Each in-range descriptor costs about 14 fewer
      clocks.
11. **`mega_ishif` (-6), `mega_imgnf` (-5) and `mega_dklibf` (-2).**
    * All three drop saves of CX around `mega_selbase`, which keeps CX.
    * ishif answers straight off the compare through SKIPAL1. Its success
      path is about 9 clocks faster.
    * imgnf ends `SKIPF2` / `CLC_OR_STC`, and AX on its refusal is now spent.
      Its one caller, osapi_img_name in kernel.asm, banks AX and pops it.
12. **Small tails: -21 together.** The items are `mx_inblk` (-3), `mega_dfind`
    (-3), `mega_wfind` (-4), `mega_wset` (-4), `mega_bfmap` (-2),
    `mega_useg` (-4) and `mega_rgnblk` (-2).
    * mx_inblk and dfind leave both ways through one `cmc`, because their CF
      is inverted on both paths.
    * wfind does `mov bh, 0`, then compares owner and unbound in one word.
    * wset's `.own` path pops DI.
    * bfmap's unwind is CLC_OR_STC.
    * useg's new-row path falls into `.hit`. Its hit path keeps `clc`,
      because the hit is the reflection's back half (`mega_rseg`).
    * rgnblk has one unwind.
13. **`.cold`: `mega_segty` (-6) and `mega_npx` (-2).**
    * segty loads ES with `push word MEGA_SEL_LDTD / pop es`, and SEG_TYPE's
      register arm has one store.
    * npx tests the selector as `test al, 3 / jnz / test al, 4 / jz`.
14. **`mega_subsegf` matches through `mega_dfind`: 209 -> 155, -54
    (TAKEN, owner-approved, after the pass; agent `subseg`, branch
    `msp3-subseg`).** Was WANTS THE OWNER below, estimated -25.
    * **Behaviour.** OSAPI_MEM_SUBSEG no longer answers an existing
      descriptor that is a window (a `mega_wtab` row: SEG_WIN, SEG_WINL,
      SEG_AT, bound or not) or a SEG_HND handle merely because it has the
      same base, type and limit; it makes a fresh one, as SEG_SUB has since
      KERN-MEGA-PLAN 14.128. SPEC.md 50.3.6 says so, written before the
      code. The register contract is unchanged. This is the fix for DEFECTS
      FOUND's latent defect below.
    * **The code.** The 40-byte `.s` scan and `.got`'s `xchg ax, di / sub
      di, 4` go: `call mega_dfind` answers the selector in AX, and `.hit`
      is `xchg ax, dx`. The allocation picks its routine with one `je` and
      one `jmp short` where it had `jne`/`jnc`/`jmp short` (-2). The early
      refusal `.no` is `jmp short .no2`, the one tail at the end, where it
      was a second 8-byte copy of it (-6; a refusal pays one `jmp`, SUBSEG
      is not hot). `.no2` is still `stc / dec byte [sch_lock] / pop es /
      popa / retf`, so no flag write follows the `stc` (the fixxm shape).
    * **Figures** (`os88rdiff kernel 9dbc23508 . -D KERN_MEGA`): `.mega`
      23,063 -> 23,009, **-54**; no other section moves. One run of -54
      from `mega_segf` to `mega_modhi`, even, "0 identical ones at an ODD
      shift"; `rms_lo..` moves -6 inside its paragraph, even. kernsize
      (base assembled at `9dbc23508`): `mega` 21,558 -> 21,504, `megapara`
      -32, `ksize` 135,680 -> 135,168 (-512, one rung), `mres` 61,952
      unchanged. kern_big 4,709, kern_small 2,639 and kern_emu 4,709
      routines the same, 0 changed.
    * **The row sees it.** MEGAXM gained steps 67-6B: a SEG_WINL window
      over its own region's paragraph 1, 32 bytes, then SUBSEG of that
      paragraph with BL bit 1 and CX = 2 must answer a selector that is NOT
      the window (68), over the same bytes (69); the window is freed (6A),
      and a SUBSEG past the region's end must refuse with CF = 1 and DX
      kept (6B). `megaxmove` at `9dbc23508`'s kernel with the new MEGAXM:
      **`MEGAXM: bad 68`**; with this change: `MEGAXM: ok`.
    * **Gates:** `make mega`, `make` (fast tier 59 passed, 0 failed, 1
      skipped), `make small`, `make emu`, `checkdocs`, `os88ovlchk`;
      `stkbalance` 93, the base's count, its kernel findings the base's
      line for line.
    * **Rows**, once, at the end (`os88test.py soak -k ...`): `megaxmove`,
      `megarsq`, `megaown`, `megatree`, `megahuge`, `megahpk`, `x3mega`,
      and the rows that run OSAPI_MEM_SUBSEG's callers - `megarehome`
      (Clear Skies' `cs_xpand`, PIXELSTEIN's parts), `pxsmega` (PIXELSTEIN
      played) and `megasweep` (every shipped package opened). 10 passed, 0
      failed.

None of these items is on a disk path, and none adds an int 13h call or a
reflected interrupt.

## REFUSED

* **`mega_wfind` and `mega_dfind` written into `mega_segf`.** Each relaxed
  three or four of the body's short jumps, so each came out larger. Both stay
  routines.
* **One chunk loop for `mega_imghif` and the old huge copy.** The 64KB
  region's copy would move two extra bytes past its `0xFFFE` ceiling.
* **`mega_rgnsubfree`'s walk through `mega_cdin`.** cdin spares windows, so
  a region's bound or unbound window would outlive the region, where today it
  is freed with it. That is a behaviour change.
* **`mega_rseg`'s tail as `xchg ax, dx / pop dx / jnc`.** It is -1 byte, but
  it adds a taken `jnc` (about 3 clocks) to the reflection's success path.
* **`mega_useg`'s hit path through CLC_OR_STC.** It is size-neutral and 1
  clock slower on the reflection. Reverted to `clc`.
* **`mega_bown`'s tail as CLC_OR_STC.** It was built and measured, came out
  0 bytes, and was reverted.
* **`mega_mselset`'s final `clc`.** It is -1 byte, but it is correct only
  while `mega_ldt_free` cannot fail on a fresh pair. That is an invariant
  rather than a contract, so it stays.

## DEFERRED

Estimates are labelled; this is pass 4's list.

1. ~~**`mega_subsegf`'s descriptor match through `mega_dfind`.** Est. -25
   `.mega`.~~ TAKEN after the pass with the owner's approval: TAKEN 14,
   -54.
2. **`mega_vwalk`'s live block as one more context turn.** Est. -15. This
   needs `vid_seg`/`vid_rseg`/`vid_tseg` laid out as a context record just
   before `vid_ctx`. Today they are initialised `.text` data and `vid_ctx` is
   `.bss`, so it is shvid's layout to change first.
3. **The `mov reg, SEL / mov es, reg` pairs left in the range.** There is -1
   byte at each. The pairs inside `mega_segaim`'s path (hot) were left
   alone, because `push imm / pop es` costs clocks there.
4. **`mega_blkof`'s and `mega_wnew`'s tails.** Every form tried came out
   equal. A reorder that lets one arm fall through might give -2.
5. **`mega_mpix`'s `div`.** `MC_SIZE` = 10, so the index is
   `(SI - mem_tab) / 5`. A 286 `div r16` is 22 clocks on a claim-path
   routine. No shorter form was found; speed only.
6. **The doors** (`mega_bownf`, `mega_tellf`, ...) are 4 bytes each. A door
   whose far callers are all `.cold` code of this range could become a
   `retf` entry of the body, if the body's near callers were changed to a
   far call. Est. -4 each. Not surveyed.

## WANTS THE OWNER

None now. The one item, `mega_subsegf` matching through `mega_dfind`, was
approved by the owner and is TAKEN 14 (-54 `.mega`, where -25 was
estimated).

## WANTS AN ABI BREAK

None found in this range.

## CROSS-FILE

* **pmfd** (`mega_selbase`, base line 8241): this range now relies on its
  "keeps CX and BX". The routines that do are `mega_ishif`, `mega_imgnf`'s
  `.is`, `mega_dklibf`, `mega_imgsrc` and `mega_segfv.lin`. Keep that
  contract.
* **pmmem**:
  * `mega_ldt_alloc2` must keep BX: imghif's `.free` path frees with BL
    after it.
  * `mega_ldt_free` must keep AX: `mega_mpfreef` and `mega_pkghifree.t`
    rely on it.
  * `mx_free` must keep every register.
  * `call mega_xdstset` (`.mega`, mine) replaces the 7-byte `[mega_xdst]`
    store pair at base lines 10433, 11387, 11394, 11808 and 11966. That is
    -4 each where the site is `.mega` and not boot-once. 11387 and 11394 are
    `mega_coldupf`'s, which bootonce owns.
* **megados**:
  * `megados.inc` 1199 ends with the same store pair and a `ret`;
    `jmp mega_xdstset` there is -4.
  * `mega_xdstset` could also move beside `mega_xsrcset` (`megados.inc`
    1227) if megados prefers the pair together.
* **bootonce**:
  * `mega_vword` is boot-once, the step of `mega_vfixall`. Making its two
    arms share one store (`xchg ax, dx / jc / mov [di], ax`) is -3.
  * `mega_vxpm`, `mega_mpall`, `mega_mxtinit` and `mega_pmtail` are left
    alone as boot-once code.
* **coordinator**: SPEC.md still names routines this pass removed:
  * `mega_imghuge` at about line 52845;
  * `mega_rgnconv` at about line 106141;
  * `mega_rgnsubfree` at about line 106145.

  Each body is now in `mega_pkghif`, `mega_subsegf` and `mega_pkghifree`
  respectively. docs/HOW-WIN16-WAS-BUILT.md's `mega_segbw` is history and
  should stay as it is.

## ROWS TO RUN

Named, not run. These are Bochs rows unless marked.

* **OSAPI_SEG, every verb** (the dispatch, SEG_AIM/TILE/HND/LOW/BWIN/TYPE/
  AT/SUB/WIN/WINL/FREE/LEND):
  * `megaown`, `megabrdg`, `megabrdg86`, `megavidring`, `megarmbref`,
    `megarmb`, `megarmb286`, `megapar`;
  * `megaparvb`, `megaparvp`, `megapixel`, `megapxhuge`, `megapxhugez`;
  * `x3mega`, `vbtmega`, `vbtmega86`, `rdgmega`, `waverackmega`,
    `waverackmega-arm`, `zbig`;
  * the WIN16 rows `win16megabigbmp`, `win16megactlproc`,
    `win16megadgroup`, `win16megahugega`, `win16megamemdc`, `win16megamenu`
    and `win16megatrap`;
  * `mega-c64part`, `mega-c64move`, `mega-a2move`.
* **Regions above 1MB and SUBSEG** (pkghif, pkghifree, subsegf):
  * `megahigh`, `megapkg`, `megahuge`;
  * `mega-multiseg`, `mega-msegw`, `mega-msegb`, `mega-msegbz`,
    `mega-mseglazy`, `mega-msegz`, `mega-mseglzslack`;
  * `mega-pkgmax`, `mega-pkgbig`, `mega-pkgmove-texpad`,
    `mega-pkgmove-browser`.
* **SEG_LOW / rehome** (seglow, mvblk): `megarehome`, `mega-rehome`,
  `mega-rehomeabort`, `mega-rehomemove`.
* **The lent driver** (drvlow, drvup, drvivt, ishif):
  * `megasndup`, `megasndword`, `megavidbig`, `megavidtier`, `megavidv2`;
  * `mega-vidvga4`, `mega-vidmodex`, `mega-vidclose`, `mega-drvmove`,
    `mega-sndmove`.
* **Claim pairs and compaction** (mpnewf, mpfreef, mpmovef, cdin, mpgap):
  * `megashed`, `megaxmove`, `megatmmem`, `megamod`, `megainst`, `megaflt`,
    `megatrap0`;
  * `mega-heapmap`, `mega-heapcheck`, `mega-heaphi`, `mega-heapdrv`;
  * `mega-regmove`, `mega-editmove`, `mega-wdheapmove`, `mega-ringmove-audio`.
* **`mega_useg`/`mega_rseg`, the VESA desktop and fonts:** `megafont`,
  `mega-vesa`, `mega-vesa8`, `mega-vesafsx`.
* **`mega_ishif` on the font block:** `megahiber`, `megahibfull`.
* **`mega_dklibf` (DESK.DRV's library above 1MB):** `mega-stikboot`,
  `mega-stikmenu`, `mega-deskdock`.
* **`osapi_img_name` (`mega_imgnf`):** `megaovl`, `megamodcache`.
* **86Box (`vm/286-mega`):** the 286 reset route. Boot to the desktop, play
  a Video Player clip (a driver lent low and taken back up), start the C64
  and open Paint. The reflections run `mega_rseg` -> `mega_useg` on every
  BIOS call that hands back a segment at or above A000h. Any FAULT line is
  this change.

## DEFECTS FOUND

* **Latent: OSAPI_MEM_SUBSEG can answer with somebody's WINDOW or HANDLE**
  (`mega_subsegf`'s `.s` loop). Unlike `mega_dfind` (14.128), the loop
  matches any present descriptor with the same access byte, base and limit.
  It does not check for a `mega_wtab` window or a `MEGA_HAVL` handle.
  * **What goes wrong:** a SUB answered that way is the window's owner's.
    It is freed by that owner's SEG_FREE or end, and re-aimed by its
    SEG_AIM, under the region's program. A compaction also does not rebase
    it with the region (`mega_iswin`).
  * **When it happens:** only when a window or handle exists at exactly
    that base with exactly that limit, which is rare.
  * **The fix** is TAKEN 14 (owner-approved): SUBSEG matches through
    `mega_dfind`, which passes windows and handles by. FIXED, and a saving
    of 54 bytes. `megaxmove`'s step 68 is red at `9dbc23508` and green
    with the fix.

## DEFECT FOUND IN THE FINAL PASS

The pass's final verification ran `megaxmove` red at `3640a7fe2`:
`MEGAXM: bad 5B`. It was green at the base `33356f648` and at `849f84847`,
the merge before this branch's, and red at `73da0e6c1`, the merge of this
branch (one code commit, `8b52b3a02`). The fixer (`msp3-fixxm`) found it
and its sibling.

* **What broke.** Two of this branch's "one unwind for both arms" tails set
  the answer's CF and THEN ran an `add sp`, which writes CF.
  * **`mega_segaim` (TAKEN 2).** `xor ax, ax / CLC_OR_STC .no / pop es /
    pop dx / add sp, 2 / ...retf`, the refusals jumping to `.no` (the
    `stc`). `add sp, 2` cleared the `stc`, so SEG_AIM's refusals answered
    **CF = 0** with AX = 4 (not a bound window of the caller's) or 5 (at or
    past the block's end). MEGAXM's step 5B, SEG_AIM 64KB into its 64KB
    block, read that as an aim that succeeded. Bochs, stepping the
    refusal, showed CF = 1 after the `stc` and CF = 0 after the `add`.
  * **`mega_seglow` (TAKEN 8), the same shape.** `stc / SKIPAL1 / .ok: clc
    / add sp, 6 / pop es / popa / retf`: SEG_LOW's refusals (AX = 1 no
    conventional room, 3 not the caller's own region) answered CF = 0,
    which a package reads as "my region is conventional" (VBattle's
    `vb_low`, the Video Player's `vp_low`). No row reached that arm.
* **Why it was not seen.** The base's tails discarded the slot before the
  `stc`/`clc`. Merging the two arms moved the flag write above the `add`;
  every success path still answered CF = 0, as `add sp` leaves it.
* **The fix** keeps the shared tails, with flag-free discards:
  * **`mega_segaim`:** the AX slot goes by `pop di`, and the next `pop di`
    restores DI. The refusals `stc` themselves and `jmp short .u`, so the
    success path loses the `CLC_OR_STC`: its `xor ax, ax` clears CF. The
    descriptor's base byte is written through `xchg ax, di`, not `mov ax,
    di`, because the unwind restores DI.
    * Size: 128 -> 124 bytes, -4.
    * Success path (the rate hook's verb), in 286 clocks: `mov` (2),
      `test` (3) and `add sp, 2` (3) are out; `xchg` (3) and `pop di` (5)
      are in. That is 8 against 8, neutral, with four fewer bytes to
      fetch. The refusal path is +2 (`stc`).
  * **`mega_seglow`:** the frame keeps one scratch word where it kept
    three. The proc is read from pusha's AX slot (`[bp+16]`, which only a
    refusal overwrites). The KB goes in pusha's SP slot (`[bp+8]`), which
    `popa` discards. The pool entry is the one pushed word, so the tail
    drops it with `pop ax` where `add sp, 6` was.
    * Size: 165 -> 161 bytes, -4. Not hot.
    * `mov sp, bp` was tried first. It is -1, but `stkbalance` does not
      model it and reads +3.
  * **kern_mega `.mega` -8** (`MEGA_SIZE` -8). No other section and no
    other kernel moves.
    * `os88rdiff --hot-file` finds all 65 hot routines identical, at an
      even shift.
    * The runs are 0 to `mega_seglow`, -4 from `mega_mvblk` to
      `mega_segaim`, and -8 after. So `rms_lo..` stays at an even shift,
      as pmsvc kept it.
    * `stkbalance` reads 93, the base's count.
* **The row now sees both.** MEGAXM gained step 66: SEG_LOW of a
  selector that is not its region must refuse with CF = 1 and AX = 3.
  Broken on purpose, the row goes red for each:
  * `add sp, 2` for `mega_segaim`'s junk `pop di` gives `bad 5B`;
  * `add sp, 2` for `mega_seglow`'s `pop ax` gives `bad 66`. So did the
    tip's own `add sp, 6`, tried before the frame was reshaped.
* **Siblings searched.** Every `CLC_OR_STC`/`stc`/`clc` in `kernel/`
  walked forward to its return, and every `add sp`/`sub sp` that is the
  last flag write before a return, against the base. Only these two are
  new. pmclaim's other merged tails (`mega_segfv`'s chain, `mega_segtile`,
  `mega_segh`, `mega_subsegf`, `mega_drvlow`, `mega_bfmap`, `mega_imgnf`)
  set CF after their `add sp`, or have none.
