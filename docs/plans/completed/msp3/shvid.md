# kern_mega size pass 3: shvid

Owner of `fsx.inc` (all of it, its `.mega` included), the video, mouse,
sound, font and window-manager files and the kernel's use of
`apps/os88la.inc` / `os88ub.inc` (the brief's section 2). Branch
`msp3-shvid`. The brief is [BRIEF.md](BRIEF.md). The work list was
`fsx.inc`'s 4,800 bytes of `.mega` (never sized as a whole), the `.text`
kern_mega arms of the files above, and msp2/shared.md DEFERRED 7
(`font_rn_*`, hot).

**The real-mode bracket's `.mega` was the whole of it.** Two thirds of what
came out are the twins' DATA: the service area's zero-initialised block
(`rms_nstr` .. `rms_xbn`, 198 bytes) and LA_DATA's zeroes (128) were
`.mega` bytes copied into the conventional claim at every bracket, and now
are an `absolute` block behind `rms_hi` that the copy zeroes with one
`rep stosw`. The rest is code: 33 routines, shared tails, the relaxed jumps
NASM turns into five bytes on a CPU with no near jcc, registers reloaded
that a callee keeps, two pairs of routines with one body between them.
`.mega` lands on a 16-byte boundary (24,320), so all 528 bytes show in
`MEGA_SCR_OFF` and none fell into a pad.

## BASE AND TIP

Base `33356f648`, tip this note's commit (code at `9288e518c`). Section
lengths from `os88rdiff` at ONE build number (the tip's), which is the
like-for-like figure; the map at each commit's own build number reads `.text`
45,219 -> 45,207 (-12) because the base's build number assembles 12 bytes
shorter. `KERN_SIZE`, `megapara` and the footprint from `kernsize --json`
(`/tmp/msp3/base-mega.json` against the tip's).

| kern_mega | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,231 | 45,207 | **-24** |
| `.bss` | 5,217 | 5,217 | 0 |
| `.cold` | 52,576 | 52,560 | **-16** |
| `.lowbss` | 5,602 | 5,602 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.mega` | 24,848 | 24,320 | **-528** (code -202, data -326) |
| `.mega` + scratch (`MEGA_SCR_OFF` + `MPS_SIZE`) | 26,358 | 25,830 | **-528** (no pad either side) |
| resident (`.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`.mega`) | 133,810 | 133,242 | **-568** |
| `KERN_SIZE` at boot | 141,312 | 140,800 | **-512** (`megapara` 1,664 -> 1,632) |
| `MEGA_RESIDENT` (conventional after the switch) | 61,952 | 61,952 | 0 (-24 of `.text`, no rung) |
| `.text`+`.bss` window | | | -24 |
| the bracket's service-area claim (`rms_strm - rms_lo`) | | | -16 (the `align 16` before the twins; the claim is whole KB) |

**Module images**: none touched; every `.mod*` section equal to the base
table.

**kern_big, kern_small, kern_emu: byte-identical.** `os88rdiff` against
`33356f648`: "4674 same", "2639 same", "4674 same", no identical routine at
an odd shift. Every change is under `%ifdef KERN_MEGA` (font.inc's three
through `FRN_LODSB` and an `%ifndef KERN_MEGA` round one `mov`).

## TAKEN

Every `.mega` item runs at a bracket's door, drop, return or inside the
twins (real mode, one package's own file reads): none is a hot path in the
brief's list, and none adds an `int 13h` call or a reflected interrupt.

1. **The twins' zero data is not `.mega`'s bytes** (-326 `.mega`, fsx.inc
   + LA_DATA). The block from `rms_nstr` to `rms_xbn` and LA_DATA's zeroes
   (`la_save`, `la_msw`, `la_idt`, `la_gdt`, `la_dsc`/`_esc`/`_dsv`/`_esv`)
   moved to `absolute rms_hi` (`resb`/`resw`), `rms_strm` after them;
   `la_csacc` (93h) and `la_fault` stay in the code area, followed by
   `UB_DATA`, and `LA_ORDER` still checks the order. `fsx_rsvcf` copies
   `rms_hi - rms_lo` and zeroes the rest (`xor ax,ax / mov cl,n / rep
   stosw`, CH = 0 from the copy's `rep`; +20 of code). An `%error` keeps the
   block under 510 bytes. `os88la.inc` is unchanged: the brief lets the
   caller place LA_DATA, and no package's view moved. Faster: ~163 word
   stores replace ~326 byte moves at each bracket.
2. **`rms_lo` from the code's own start** (`rms_code`, `rms_lo equ $$ +
   ((rms_code - $$) & ~15)`) for the `align 16` pad; `align 2` at `rms_hi`.
   The claim 16 bytes shorter.
3. **`push word SEL / pop seg`** for `mov reg,SEL / mov seg,reg` at 17
   `.mega` sites (`cpu 286`; each register checked dead): fsx_rdrvprep,
   fsx_rmvck, fsx_rlist x5, fsx_rsvcf x2, fsx_rsvcsz, fsx_rdownf x3,
   fsx_rsnddn, fsx_rsndup, fsx_rserdn, fsx_rupf; snd.inc's spk_gate0 and
   snd_ringhif (-4, `cpu 286` round snd.inc's `.mega`).
4. **Relaxed jumps** (each a 5-byte inverted jcc + near jmp): trampolines and
   shared tails in rms_rseq (-21), rms_xfer (-6), rms_xcopy, rms_xchk,
   rms_xcaps (`xor cx,cx` hoisted), rms_drvb/rms_sstr (`.nax`), fsx_rlist
   (tail ahead of `.drv`, -17), fsx_rdrvf (the list's class test moved into
   `.nx`'s reach); fsx_rsnddn placed after fsx_rsndup so its no-row exit is
   their shared tail.
5. **Callee-kept registers reloaded or saved again**: fsx_rprepf's second
   slot derivation (fsx_rmvck stored it, -14); fsx_rlowclaim's `.fr` owner
   reload (mem_claim and mega_selbase keep BX); fsx_rdlow's `push cx` round
   mega_selbase and `push bx` round fsx_rlowclaim; fsx_rmvck derives the slot
   from DI on both calls (fsx_rprepf restores DI with `popa/pusha` before the
   AL = 1 check: fsx_rdrvf spent it) instead of reloading `[fsx_rown]` (-10).
6. **One body for two**: `fsx_rvfnt` - fsx_rdownf's and fsx_rupf's bank walk
   and glyph-table mark, the held provider's `[font_last]` handed in BX
   (94<<8|126 at the drop, 223<<8|255 at the return, as before; net -32 for
   +20); `fsx_rkbax` (fsx_rkb and fsx_rlowclaim's KB rounding); `fsx_rsndrow`
   (fsx_rsnddn's and fsx_rsndup's head); `fsx_rfill`/`fsx_rret` inside
   fsx_rexfill (fsx_rserdn's and fsx_rserup's slot fills, fsx_rserdn's
   nothing-to-do).
7. **Smaller shapes**: fsx_rserdn/fsx_rserup `pusha/popa` for seven pushes
   and seven pops (fsx_rserdn's BX answer `and`ed into the frame; +6 bytes of
   stack each, at the drop and the return); fsx_rxrows' `rms_xrow`/`rms_xend`
   aimed by fsx_rsvcf, its one BP = 1 caller (-24 for +16); fsx_rdrvf's class
   ladder as `fsx_rdcls`; fsx_rcopyf's two driver rows unrolled (-3, RMD_NA
   asserted 2); `loop` for `dec cx / jmp` in fsx_rsndq, fsx_rsnddn and
   fsx_rsndup; rms_lend rewritten (-7); rms_spk's DS through `push word`
   (-17 with item 3); snd_ringhif's pinned answer past `.r`'s inversion.
8. **fsx_rtick** (`.text`, the real-mode tick ISR): its `.tskip/.eoi/.out`
   tail moved ahead of `.rate`, two relaxed jumps short. -6 `.text`, and
   fewer clocks on both paths (a short jcc is 7/3 clocks on a 286 against
   the relaxed pair's 3 + 7).
9. **fsx_rwalkf** (`.cold`, the door's walk): its tail ahead of `.new`,
   `.tono` for three head sites, `mov [es:di+RMS_ERR],al` after `xor ax,ax`.
   -16 `.cold`, an even shift.
10. **font_run_x's unaligned run on kern_mega** (msp2/shared.md DEFERRED 7,
    HOT): the 16 edge bytes the row pass builds in `.lowbss` were copied into
    the `.bss` pair after every unaligned run for fnt_rn_edge to read through
    DS (a 17-byte loop). fnt_rn_edge now reads them where they were built
    (`FRN_LODSB` = `ss lodsb` on kern_mega, `lodsb` elsewhere: kern_big and
    kern_small assemble the same bytes), and the right column's `mov si,
    FRN_RE` goes - the left column's eight `lodsb` leave SI there
    (`%ifndef KERN_MEGA` round it: true on every kernel, kept elsewhere for
    hot-routine parity). -18 `.text` (font_run_x -20, fnt_rn_edge +2), an
    EVEN shift for font_run_cell and everything after it. Cycles per
    unaligned run on a 286: the loop was 16 x (`mov al,[ss:bx+d]` 5+, `mov
    [bx+d],al` 3, `dec` 2, `jns` 7) plus push/pop/mov, ~290; the sixteen
    `ss:` prefixes cost at most 2 each, and `mov si` 2 more is gone: ~-260
    clocks a run, the aligned path untouched.

## REFUSED

1. **fsx_rprepf's relaxed `jnz .out` (KEEPWORKER)** and **fsx_rsvcf's `jc
   .o`**: every shape (a trampoline after the first `retf`, the tail moved
   ahead, an early-exit copy of the epilogue) is 5 bytes against 5, or +1
   once the fall-through into `.out` becomes a jump. 0.
2. **rms_rseq `pusha`**: AX and DX are outputs; writing both into the frame
   (`mov bp,sp` + two stores, 8) against seven pushes and pops saved (14 -
   6): 0.
3. **fsx_rcp1 through `movsw`** (four loads and stores into
   `mega_xsrc`/`mega_xdst`): swapping DS/ES and saving ES for the caller
   costs what the string moves save. 0.
4. **fsx_rdrvf as a rotated loop** (`.nx` at the top so `jb .c` is short):
   the body is 143 bytes, so the loop-back and three exits relax instead.
   Net +1 or worse; item 4's moved test is what was taken.
5. **fsx_rsvcf's `clc` at `.nf`**: CF there is mx_caps's, which leaves it
   clear (`xor cx,cx`) but does not say so - mega.inc is pmcore's, and a
   byte resting on another owner's undocumented flag is refused (CROSS-FILE).
6. **ui_task's two relaxed jumps, vga12's `jb sw_*` family, font_run_x's five
   relaxed jumps**: kern_big's bytes too, hot or hot-adjacent and already
   worked by ksp1-23; not kern_mega arms. Not attempted as kern_mega work.

## DEFERRED

1. **`font_rn_lem`, 16 `.lowbss`**: kern_mega's edge rows, reached through
   SS. A union with a `.lowbss` scratch not live across font_run would give
   it back; the `.bss` pair `font_rn_le`/`_re` is now unread on kern_mega but
   is an `equ` into a union already, so costs nothing. Est. 16.
2. **fsx_rdownf / fsx_rupf's EXFP and `vx_ep` banks** (two 14-byte
   load/store pairs each way): a two-word copy helper through SS. Est. 8.
3. **fsx_rdownf's `.km`/`.keep` loops** write the same `0CBh`/`0EAh` stub
   shape; one body with the segment in a register. Est. 6-10.
4. **The rms_* twins' push lists** (rms_rseq's seven, rms_drvb's) against a
   frame helper shared with rms_xfer's `pusha`. Est. 4-8.
5. **fsx_rwalkf's per-run loop check** duplicated with fsx_rlist's: only by
   calling `next_clus` from both, a disk-path change; not attempted. Est. 10.
6. **la_*/ub_* code** (os88la.inc 404, os88ub.inc 121 in `.mega`): shared
   with packages, so any change is the SDK's; left alone. A kernel-only
   variant behind a define would be an SDK decision. Est. 20-40.
7. **.mega now sits on a 16-byte step (24,320)**: the next 16 shows only
   when all of it is found; items 2-4 together reach it.

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

1. **mega.inc (pmcore): mx_caps' CF.** It returns CF = 0 every time (`xor
   cx,cx` last) but its header does not say so. Written into the contract,
   fsx_rsvcf's `clc` at `.nf` goes: -1 `.mega`.
2. **stkbalance's "names defined twice" reads 112 against the base's 110**:
   `la_csacc` and `la_fault` are defined in fsx.inc and in os88la.inc's
   LA_DATA body (which the kernel no longer expands). The finding set is
   otherwise identical, base against tip, both knob arms.

## ROWS TO RUN

Not run here (brief section 3). The bracket, every arm:
`megarmb`, `megarmb286`, `megarmbref` (the SERIAL.DRV lease: fsx_rserdn /
fsx_rserup), `megarmbext` (EXTD.DRV's row), `megarsq` (rms_rseq),
`megacaps` (rms_xcaps), `megaxmove` (rms_xcopy, rms_xchk, fsx_rxrows),
`megasndup`, `megasndword`, `megasbhold`, `megasbgap` (fsx_rsnddn/up,
snd_ringhif, spk_gate0), `vidrmbtwice`, `vidrmbfrag`, `vidrmbhdd`,
`vidrmb286`, `vidrmbsnd`, `vidrmbems`, `vidrmbplay`, `vidrmbsnd286`,
`vidrmbsndpm`, `megavidring`, `megafont` (fsx_rvfnt's provider path, the
glyph copy). The font run on kern_mega: `megavidtier`, `megapixel`,
`mega-fontview`, `mega-vidvga4`. The fast tier's `hotpar` passed (kern_big
and kern_small unchanged). The 286 reset path is not touched: no 86Box check
is owed by this branch.

## DEFECTS FOUND

None. (Two things read as defects and were not: fsx_rupf and fsx_rdownf
write DIFFERENT `[font_last]` values for a held provider - ASCII only at the
drop, the whole range at the return - which is why fsx_rvfnt takes the value
in BX rather than holding one; and `la_capture` reads as size 0 in
`os88rdiff`, a map artefact of `rms_code` sharing its address.)
