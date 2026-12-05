# msp3 / shmem - the heap, modules, drivers' resident half, kernel.asm's doors

kern_mega size pass 3, agent `shmem`. Files: `kernel/memory.inc`, `mod.inc`,
`instance.inc`, `sched.inc`, `events.inc`, `clip.inc`, `apps.inc`,
`driver.inc` (outside module sections), `xmem.inc`, `xmabi.inc`,
`desksc.inc` (outside `.modc`), `keyboard.inc` (outside `.modq`),
`kernel.asm` (bar kmain's order), `clock.inc`, `clockw.inc`, `cpudet.inc`,
the knob-only diag includes and `.lowbss` as a whole. Branch `msp3-shmem`,
base `33356f648`.

## BASE AND TIP

Tip: `658aab4d8`, plus `aa2166fd0` (the protected-mode proofs for every
286 site, below: no byte or parity moved).

Measured ASSEMBLED with `tools/os88rdiff.py kernel 33356f648 .` (same build
number both sides) and `/tmp/msp3/secs.py` on the gate builds.

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_mega | `.cold` | 52,576 | 52,282 | **-294** |
| kern_mega | `.text` | 45,231 | 45,203 | **-28** |
| kern_mega | `.lowbss` | 5,602 | 5,600 | **-2** |
| kern_mega | `.bss`, `.mega`, `.vgabuf`, `.boot2`, `.boot3`, `.ovl` | | | 0 |
| kern_mega | every module image (`.modX`) | | | 0 |
| kern_mega | resident (`.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`.mega`) | | | **-324** |
| kern_big | `.cold` | 37,376 | 37,367 | **-9** |
| kern_emu | `.cold` | 37,240 | 37,231 | **-9** |
| kern_small | `.cold` | 20,477 | 20,469 | **-8** |

Every other section of kern_big, kern_small and kern_emu is unchanged, and
so is every module image on all four (the `.modX` lengths in `secs.py` are
the base's to the byte). `KERN_SIZE` and the footprint stay on their rungs
(kernsize: 141,312 and 61,952).

**`.text` reads -16 against the brief's table and -28 by os88rdiff.** The
tip map says 45,203 either way; the brief's base (45,219, `base-mega.json`)
was assembled in the coordinator's tree, while os88rdiff assembles the base
here at the SAME build number (405, its own `bn/`) and reads 45,231. The
same-build-number figure is the change's: -28. `.cold` and `.lowbss` agree
both ways.

HOT PARITY (`os88rdiff --hot-file`, the t_hotpar lists, by hand for
kern_mega): kern_big 23/23, kern_small 15/15 identical at an even shift.
kern_mega: every hot routine identical at an even shift except `sch_rhook`
and `wm_pkgcall`, which CHANGED - each holds a MEGA_PCALL, whose CSELTOP lost
two redundant `ss:` prefixes (TAKEN 1): two bytes and two prefix fetches
shorter, no instruction added. Nothing fell into a pad: the routine deltas
sum to the section deltas (`.text`: osapi_segr -8, mem_ivt_relocf -9,
mem_region_reloc -1, xm_copy, sch_rhook, wm_pkgcall and drv_pkg_disp -2
each, inst_where and inst_fhome_here -1 each).

## TAKEN

kern_mega unless a kernel is named. "286" means an instruction only a 286
has (`pusha`/`popa`, an immediate shift count). It is in code that only
kern_mega assembles (every site is under `%ifdef KERN_MEGA`) and that runs
only after the switch to protected mode. **kern_mega also boots on an 8086
and stays in real mode there** (mega_t86, "No PM: 8086-class CPU"), so
"kern_mega needs a 286" is NOT the proof. Each site's comment names its
own proof: `[mega_on]`/`[mega_pm]` tested on every path that reaches it, or
its only callers run in protected mode. Both flags are set by
mega_enter's switch alone and never cleared. Every one runs at least as fast
as what it replaced on a 286.

1. **MEGA_CSELTOP: `[bp+2]`, not `[ss:bp+2]`** (kernel.asm, the macro). A BP
   base addresses SS by default and NASM emits an explicit override anyway:
   two prefix bytes per expansion. Sites: wm.inc's wm_pkgcall, sched.inc's
   sch_rhook, driver.inc's drv_pkg_disp - `.text` -6 - and the `.cold` arm's
   one expansion, in mem_hiclaims (bootonce's routine, my macro: -2). HOT (wm_pkgcall, sch_rhook): two prefixes fewer, faster.
   **mem_cselc** (`.cold`, MEGA_PCALLC's near body) the same: -2.
2. **mem_val by a byte divide** (`.cold`): the record's index from SI by
   `div bl` (MC_SIZE / 2, asserted even with the quotient under 256).
3. **mem_val in place of hand-rolled selector reads**: mem_fatw_dirty,
   mem_in_xfer (whose pin arm is KPARA now), mem_claim_1, mem_regrowp. The
   last **deletes `mem_rgv`**: the value the caller named the claim by is
   exactly mem_val (mem_find_own matched DX against it), and in real mode
   the base, which DX already is. `.cold` -16, `.lowbss` -2.
4. **mem_ringtop: one walk for two** (-24). An overlap moves the candidate
   under it and restarts; a claim at or above the candidate's end must be a
   ring or the kernel's own. Equivalent given live records have MC_PARA > 0
   (every claim door refuses 0, regrow refuses 0, mem_reown_x's CX is the
   loader's keep). **And pusha/popa** (286), DI the answer written after the
   popa: -6 more; a LEAF six bytes deeper.
5. **mem_claim_x's pool arm**: the 1..63KB test is `dec / cmp 63 / inc /
   jae` (inc keeps CF, -2); `shl ax, 10` (286, -1); the pool's answer read
   by a `jc` after the `pop cx`, which writes no flag (the `clc` went).
6. **osapi_mem_p's KB conversions** (286): `.mkb` and `.kb` take immediate
   shifts and no CX bank (-3 each); mem_claimp_x reaches `.kb` rather than a
   copy. The arm used to run on every call, real mode included, so `.kb`
   was reachable on an 8086. It now tests `[mega_on]` once at its head and
   goes to `.gen` (+7): every real-mode path already ended there with AX,
   CX and BL unchanged. `.mconv`'s own `[mega_on]` test went (-7). Real mode
   skips the far call mega_claimhf used to refuse.
7. **mem_hrecf**: `inc cx / jz / dec cx` for the FFFFh read; `shr ax, 6`
   (286).
8. **osapi_mem_regrow_x's move**: `shl cx, 9` (286) for KB -> words (-5).
9. **mmf_osapi_mem_huge**: the two asks share one mem_rank_top /
   mem_avail_lvl_x, the verb's ZF banked across it with pushf/popf (the
   helpers keep IF themselves) (-3).
10. **mmf_osapi_mem_free's bridge**: COLDCALL its own `.conv` body (-6).
11. **COLDCALL for every `.cold` -> `.cold` far call in memory.inc** I own
    (18 sites, -18): `push cs` + a near call, os88ovlchk's declared far
    frame - and in protected mode no descriptor load on the call.
12. **KCOLD** (kernel.asm): KPARA, KSEG and DSKW_LD emit COLDCALL where the
    site is in `.cold` (a byte each) and the far call elsewhere. Reaches
    diskw.inc's `.cold` DSKW_LD sites too (shdiskw's file, my macro:
    dskw_flushrun, dskw_wabody, dskw_commit -1, dskw_wone, dskw_rone -2);
    the module (`.modl`) expansions are unchanged.
13. **mem_hipool**: mem_ishidx then mem_hitag, five bytes in front of
    mem_hitag, for mem_free_x and mem_regrow (-5).
14. **mem_pg_forget's kept-module arm** asked after the row sum it shares
    with the generic arm (-4). kern_big and kern_small assemble byte for
    byte as before.
15. **mem_reown_x**: mem_val into [mega_rhval] through AX, which `.whole`
    pops (MEM_VAL's own bank, -2).
16. **mem_own, mem_free_rec_x, mem_claim_x, mem_claimp_x** restructured
    (shared pops, one `.conv` label, the KB helper shared).
17. **mx_shedf**: `mul` for KB -> linear (-5); pusha/popa (286, -10; four
    bytes deeper, over mem_pg_forget).
18. **mem_ivt_relocf** (`.text`): pusha/popa (-6, a leaf eight deeper) and
    a far tail jump into mega_ivt_syncf (-3); its other caller TEXTCALLs it
    (-1).
19. **mod.inc**: mod_free_row's DESK library free hoisted once for both arms
    (-11); mod_hi's census shift `shr cx, 2` (286) and the CL+1 trick (-3);
    mod_live's KEPT test `sub / cmp ax, 1` (-1).
20. **driver.inc**: drv_fs_hi rewritten (-34: one "write owed" byte
    replaces dfh_first's two-way use, one tail for the answers); drv_hi_ivt
    by KPARA (-12); drv_hi tail-jumps drv_hi_move (-3); drv_hi_move's bss
    paragraphs by a byte `mul` (-2). **kern_big and kern_emu**:
    drv_blk_call_x's HMA offset through AX, not push/pop (-1).
21. **keyboard.inc**: kl_rfp's offset is a constant (`dw klm_scan, 0`) and
    its segment KPARA (SEG_REAL's answer for a conventional claim, which the
    module is by the file's own assertion) (-12).
22. **instance.inc**: inst_fhome_here and inst_where take FAT32's high word
    through AX (-1 each).
23. **xmem.inc**: xm_copy's mega_selbasef needs no CX bank (-2 `.text`).
24. **kernel.asm doors**: osapi_seg's DX x 16 by one `mul` (**every
    kernel**: -7, then -8 with `test bl, bl` on big/emu and CLC_OR_STC on
    small/mega, the parity t_hotpar pins); far tail jumps to `.mega` in
    osapi_xmem_selc (with `stc` for the parity `cmp`, -2), osapi_mem_subseg
    and osapi_mem_codeselc (-1 each).

## REFUSED

* **osapi_seg / osapi_xmem_walkc far tail jumps** (-1 each): os88ovlchk
  proves a body far by a `retf` in its extent, and both would have none.
* **MEGA_CSELTOP's real-mode test on `[ss:mega_pm]`** (-1 a site): SS is
  not guaranteed LOW_SEG at every MEGA_PCALL (an IRQ on a program's stack is
  why `.cold`'s arm reads SMSW).
* **mem_hitag as a table** (no gain: the loop costs what the compares do).
* **inst_vol_enter's FAT32 compare** through DX (DH's contract at
  dsk_chdir_q unproved).
* **osapi_mem_regrow_x's / drv_fs_hi's pushes as pusha**: DX (and AX) are
  answers, popa would undo them.
* **drv_stamped call sites as tail jumps**: the pushed segment sits under
  the return address by design.

## DEFERRED (pass 4)

* **mem_cpq_run_x: `jmp KERNEL_SEG:apic_wm_wake`** (-1 big/emu/mega): its
  extent then has no retf (os88ovlchk), and the byte is odd before the hot
  disk routines on kern_big.
* **A shared MEGA_PCALL helper** (`push cs / call mega_pcallw`): ~-35
  `.text`, +~4 cycles per callback and rate-hook period - WANTS THE OWNER.
* **mem_ishidx inline in the allocator's common paths** (~-16 if a helper
  `mem_ispm` replaced the open-coded tests at the cold sites only).
* **mx_shedf -> an `mx_killf` far door in `.mega`** (pmmem) to skip the KB
  -> linear conversion and mx_free's rescan: ~-7 net.
* **drv_fs_hi in a BP frame**: ~-22 `.cold`, but +22 bytes on the UI
  task's 512-byte STK0 - needs stkdiag/stkwater first.
* **More 286 in kern_mega-only code** wherever a `mov cl, n / shr` or a
  run of four or more pushes remains (the bootonce routines below hold most
  of what is left in my files).

## WANTS THE OWNER

* The shared MEGA_PCALL helper above: about 35 resident bytes against ~4
  cycles on every package callback and FSXF_RATE hook period on kern_mega.

## WANTS AN ABI BREAK

None found.

## CROSS-FILE

* **Every `[ss:bp...]` operand is a redundant prefix** (BP addresses SS by
  default; NASM keeps an explicit override): mega.inc 186 sites (pmcore /
  pmclaim / pmmem / pmsvc / pmsw / pmfd by range), megados.inc 13
  (megados), winmod.inc 3, wm.inc 1 (shvid), fsx.inc 1 (shvid), mouse.inc 1
  (shvid) - about **-205 bytes**, a byte and a prefix fetch each.
* **COLDCALL for `.cold` -> `.cold` far calls**: mega.inc 19, lz.inc 6,
  loader.inc 4, diskw.inc 3 (-1 each, faster in protected mode).
* **bootonce**: as_bootc's `mov ax, imm / push ax` x 9 as 286 `push imm`
  (~-10, `'d'` as an imm8); mem_hicaches_f's and mem_hiclaims' `shl cx, 1`
  runs as immediate shifts (-8, -3); mem_hiclaims' `mov cl, 6 / shr`;
  mem_hicaches_f / mem_hiclaims / mod_hiboot / drv_hiboot_f / mem_xlatf
  push runs as pusha where no register is an answer; kmain_hic's and
  kl_boot_x's `call COLD_SEG:` from `.cold` as COLDCALL (-1 each); and
  msp2's note that mem_hicaches_f / mem_hiclaims could use mem_ishidx,
  MEGA_PCALLC and KDATAR_CA (~-80).
* **shdisk**: CLU_LD as `mov ax, [%1+2] / mov [dsk_ch], ax / mov ax, [%1]`
  (-2 x ~41 sites, kern_mega only; no flag written either way).
* **pmclaim**: mega_mpix by the same byte divide as mem_val (~-5, faster).
* **mega_selbasef + shifts to a paragraph** -> KPARA where a paragraph is
  what is wanted: disk.inc, diskw.inc (x4), hiber.inc (x2), snd.inc.

## ROWS TO RUN

The claim heap and its pool: `megacaps`, `megaxmove`, `megashed`,
`megahuge`, `megargw`, `megaown`, `megarehome`, `megahigh`, `megatmmem`,
`mega-heapcheck`, `mega-heaphi`, `mega-heapdrv`, `mega-regmove`,
`mega-drvmove`, `mega-sndmove`, `mega-rehomemove`, `mega-rehome`,
`mega-ringmove-audio`, `mega-tmselfsu`, `mega-tmselfsu-16m`,
`mega-heapscrl`, `regrowshed`, `heapgran`, `heaphi`, `heapcheck`,
`ringmove-audio`, `ringmove-tracker`. Modules: `megamod`, `megamodcache`,
`moddrop`, `modcache`, `mega-lzmod`, `mega-dockmodule`. Drivers and file
redirectors: `mega-drvcall`, `mega-httpmount`, `mega-ethernet`,
`mega-bigvol`, `mega-rdxms`, `megapkg`, `mega-pkgrun`, `drvcall`,
`drvmove`, `hmadrv`, `drvmem`. The keyboard module: `mega-kbdburst`,
`kbdlayouts`, `kbdlayoutreal`, `kbdlayouthiber`, `megakbcodes`. OSAPI_SEG
on every kernel: `seg0`, `multiseg`, `mega-multiseg`, `mega-msegw`,
`mega-msegb`. Stacks (items 4, 17, 18 go deeper): `stk0water`,
`mega-stk0water`, `stkpanel`. And `hotpar`, `megaseg`.

## DEFECTS FOUND

* **Found by the coordinator's review, fixed in `aa2166fd0` before merge:**
  osapi_mem_p's `.kb` (a 286 `shr ax, 6`) was reachable in REAL mode,
  from the kern_mega arm, on an 8086 running kern_mega. An 8088 does not
  fault on it: it decodes `C1` as `RET` (and `60h`, pusha, as a `JO`), so
  the claim would have crashed silently. **The check that caught it, for any later pass that adds a
  `cpu 286` block:** kern_mega runs in real mode on an 8086 (mega_t86), so
  every 286 instruction needs a reachability proof, not "kern_mega needs a
  286". Read every path to the site: every jump to its labels, every caller
  of the far entry. Each must pass a `[mega_on]`/`[mega_pm]` test, or a
  helper that is CF = 1 in real mode (mem_ishidx), or come only from
  `.mega`. Write the reason in the comment. Verdicts: mem_claim_x, mem_ringtop,
  mod_hi ([mega_pm] above); mx_shedf (one caller, in `.mega`);
  mem_ivt_relocf (after [mega_on]); osapi_mem_regrow_x's move (past
  mem_ishidx); mem_hrecf (mega.inc's huge regrow only); `.mkb` and `.kb`
  (the arm's new head test). I found no row that boots kern_mega on an 8088
  and drives OSAPI_MEM_P, so the real-mode arm stands on reading.
