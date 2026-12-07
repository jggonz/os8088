# msp3 agent "megados" - the DOS park, its stub and the streaming resume

kern_mega size pass 3 (`docs/plans/completed/msp3/BRIEF.md`). Scope:
`kernel/megados.inc`, `kernel/megapark.inc`, `kernel/megares.inc`. Branch
`msp3-megados`, base `33356f648`, brief `1246e1a31`. Two commits:
`1c36a775d` (batch 1) and `d19a28110` (batch 2).

The base and tip figures were ASSEMBLED at ONE build number. Both trees were
assembled with the real build's defines (`-DKERN_BIG -DKERN_MEGA` plus the
`KZIP` four from `build/megak/kernel.kz.json`) against the same
`build/megak/` include directory, and `/tmp/msp3/secs.py` read the two maps.
`tools/os88rdiff.py kernel 33356f648 . -D KERN_MEGA` agrees to the byte on
every section. The pre-seeded `/tmp/msp3/base-mega.json` was taken at
another build number, so its `.text` reads 45,219 where the base at this
build number reads 45,231. Use the figures below, not that file.

## BASE AND TIP

| kern_mega | base `33356f648` | tip `d19a28110` | delta |
|---|---:|---:|---:|
| `.text` | 45,231 | 45,217 | **-14** |
| `.bss` | 5,217 | 5,217 | 0 |
| `.lowbss` | 5,602 | 5,602 | 0 |
| `.vgabuf` | 336 | 336 | 0 |
| `.cold` | 52,576 | 52,574 | **-2** |
| `.mega` | 24,848 | 24,496 | **-352** |
| **resident** (`.text+.bss+.cold+.lowbss+.vgabuf+.mega`) | **133,810** | **133,442** | **-368** |
| `.boot3` (given back at boot) | 6,230 | 6,203 | -27 |
| `.boot2`, `.ovl` | 3,354, 3,274 | same | 0 |
| `KERN_SIZE` (`kernsize --json` `ksize`) | 141,312 | 140,800 | **-512** (one rung) |
| `megapara` | 1,664 | 1,632 | -32 |
| footprint after the switch (`mres`) | 61,952 | 61,952 | 0 |
| `HIBER.DRV` image (`.modh`, unpacked) | 11,632 | 11,529 | **-103** |

`HIBER.DRV`'s packed file is 9,268 at the tip. It is the only module image
these files reach.

**kern_big, kern_small and kern_emu are not assembled from these files.**
`megados.inc` is included through `mega.inc`, and the other two through
`hiber.inc`'s `%ifdef KERN_MEGA` block (`hiber.inc:6023-6026`).
`kernsize --build build --json` for kern_big equals
`/tmp/msp3/base-big.json` field for field. `make`'s `KERN_BUDGET` lines
read `[+0]`.

Every commit was gated with:

* `nice make -j1 mega`, which was OK and kept `os88megaseg` within
  `tests/megaseg.txt`'s 3,763 (it reads 3,690). That file was not edited.
* `nice make -j1`, the fast tier: 56 passed, 0 failed, 4 skipped. `hotpar`
  was included and is unaffected.
* `tools/stkbalance.py` over the three files. At the tip and at the base it
  reports only the `mega_dtell` tail jump, which the base has too.
* `python3 tools/checkdocs.py`.

The knob arms the files name were assembled directly with `nasm -w+error`
and the knob defines, and each was OK:

* `MEGA_DIAG` (`MEGADIAG=1`, which also brings `MEGA_E9`)
* `DOSR_MARK`
* `MEGA_TRAPLOG` (`MEGATRAP=1`)

`make megadiag` itself was not run.

**Speed.** No kern_mega hot path is in these files. The park, the wake and
the resume each run once per DOS trip or resume. Two loops got cheaper:

* `mega_dmapb.bt` is called once per KB in the count loop, and no longer
  loads ES.
* `mega_dprime` now uses a near `call` with a three-word frame in place of
  `int n` through the IDT.

**No `int 13h` call was added.** `mr_read` and its callers make the same
calls as before.

## TAKEN

Batch 1 (`1c36a775d`): `.mega` -320, `.text` -12, `.modh` -73.

1. **`mega_drom_scan` walks the IVT with one `rcr` loop**, AL 22h..27h and
   then 70h..77h. It still calls `COLD_SEG:mega_irqromc` per line, and the
   result is the same bit per IRQ. 72 -> 51, `.mega` -21.
2. **`mega_dprime` enters the IRQ stubs directly.** It pushes FLAGS (IF = 0
   here, as `int` would leave it), `MEGA_SEL_CODE` and the return address,
   then calls `mega_irv + 6*n`. That is the stub the IDT gate holds: the
   gate is the one `mega_idt_gate` builds for every line `mega_irqrom`
   accepts, and `mega_drom_scan` applies the same test to the same restored
   IVT. The stub leaves through `mega_svc`'s `iret`. The 48-byte
   `int n / ret` table `mega_dpt` is gone. `.mega` 29+48 -> 36, -41. It
   carries a `STKBALANCE-OK` line in `task_yield`'s shape.
3. **`mega_ivtrom` moves six words by `movsw`** (`mega_old08` -> 20h, four
   words; `mega_old15` -> 54h, two words) and now keeps every register.
   52 -> 29.
4. **`mega_dhcfill` is inlined into `mega_dosgo`**, its only caller, as an
   out-of-line `.hdr` block:
   * The KDL clock, tick and stage are written as one run (asserted:
     `KDL_TICK - KDL_CLK = 10`, `KDL_STAGE - KDL_TICK = 4`).
   * The masks are read as a word (`HS_MASKS` follows `HS_MASKM`, asserted).
   * The name is padded by `lodsb`/`stosb`.

   `mega_dosgo` + `mega_dhcfill`: 305 + 93 -> 304.
5. **`mega_dkmask`** (15) is shared by `mega_dosgo` and `mega_hbgor`, which
   goes 29 -> 18.
6. **`mega_dosclaimf`** goes 307 -> 267:
   * One exit.
   * ES is set once, before `.hma`.
   * `[mega_dhkb]` is computed after the loop from BP (`cmp / sbb / and`).
     Each block in the HMA takes at least 1KB and `xm_kb` <= 65535, so the
     sum cannot overflow.
   * The two-byte cell `mega_dhfree` is deleted (`.text` -2). This was
     msp2/megados.md DEFERRED 3.
   * **`mega_dzero`** (16) zeroes the five words `mega_dxbase..dpbase+2` and
     is shared with `mega_dosfreef` (49 -> 38).

   The callees whose register preservation this relies on are documented
   as keeping ES: `dsk_rah_dropf`, `mx_alloc`, `mx_caps`, `mega_dzero` and
   `mega_dmapb`.
7. **`mega_dmapb` runs with ES = PSCR for its whole body**, and `.bt` and
   `.mark` no longer load it. `mega_dosparkf`'s `.k0` sets ES first.
   167 -> 151. This was msp2/megados.md DEFERRED 4.
8. **`mega_dosparkf`** goes 891 -> 823:
   * `.xfer` is one copier that moves DX:AX bytes in 32KB chunks, used by
     the prefix copy and by every run.
   * `.tbl`, `.tbll` and `.tlin` are one linear-address helper for the
     regions in the tables' block.
   * `.mxa` calls `mx_kblin`.
   * `mega_dsave`'s IDT row is first, with a `from` of 100h, and `.sv` adds
     `[mega_ldtend]` to that row alone.
9. **`mega_dsumall`** keeps its state in a BP frame and uses `cwd`, `jcxz`
   and `loop`. 148 -> 134.
10. **`mega_dwake`** clears the anchor with `rep stosw` through
    `MEGA_SEL_WIN`. 80 -> 69.
11. **`mega_dropr`** (`.text`) goes 75 -> 64, `.text` -11:
    * The clear of `[mega_drop]` is gone. It was dead: the park restore and
      the resume image both write `.text`, where that cell is 0, before
      anything reads it.
    * The early `mov es, [mega_dstg]` now sits under `DOSR_MARK` only.
    * The stage copy loads ES and DS directly and needs no `pop ds`.

    **This is the 286 reset landing**, proved by reading:
    `mega_down` -> reset or CR0 -> `mega_rland` -> `mega_dropr` reads
    `[mega_dsto]` and `[mega_dstg]`, which `mega_dstgs` wrote. The 286 reset
    keeps RAM.
12. **`mpk_stub` (the park stub, HIBER.DRV)** goes 629 -> 556, `.modh` -73:
    * The cells check is one `repe cmpsw` against the five words pushed in
      the cells' order.
    * The sum loop uses `jcxz`/`loop` and `cwd`.
    * `.cpy` reuses SI, which the sum leaves at the list's end.
    * The two restore moves (IVT 400h bytes; 500h..P) are copy entries built
      on the stack and taken by `.xcopy`, so `.move` is deleted.
      `mega_dkm2 - mega_dkm1 = 1` is asserted.

    The order of the two restores does not matter, because IF = 0 and NMI is
    off.

Batch 2 (`d19a28110`): `.mega` -32, `.modh` -30, `.boot3` -27, `.cold` -2,
`.text` -2 (rounding in batch 1's figure).

13. **`mega_dimr1/2` and `mega_dkm1/2` are read and written as words**
    (asserted adjacent): at the snapshot, in `mega_dkbup` and in
    `mega_dropr`.
14. **`mega_hdesc` writes its descriptor by `stosw` at ES:DI** and keeps AX,
    24 -> 18. `mega_dosgo`'s second call relies on 10h following 08h.
    DF = 0 there, because the same block's `rep movsw` already relied on it.
15. **Smaller `.mega` items:**
    * `mega_dstubup` writes the magic by `stosw` (87 -> 81).
    * `.sv` and `.rc` use `pusha`/`popa` and `mega_xsrcset`.
    * `mega_d8042get` and `mega_d8042put` share tails, and
      `mega_d8042put` keeps AX across `mm_kbw` with a push.
    * `mega_dkobf` returns the CF its `test` leaves (23 -> 20).
    * `mega_dacc` loads ES by `push imm / pop es` (-1: `MEGA_SEL_LDTD` is
      above 7Fh).
16. **`mega_wrprobe` (`.boot3`, W7) goes 479 -> 452:**
    * BP is already in `pusha`'s frame, so the extra `push bp`/`pop bp` is
      gone.
    * `.mvp` reads CX words at the park's offset AX.
    * `.dsc` writes each `int 15h AH=87h` descriptor by `stosw`; ES = SS and
      DF = 0 inside `.mv`.
17. **`mega_pkgok` (`.cold`)** has one exit for both answers. 74 -> 72.
18. **`megares.inc` (HIBER.DRV)** goes `mrs_stub` 459 -> 442, `mr_move`
    81 -> 74, `mr_a20` 101 -> 99, `mrt` 99 -> 95:
    * The sum is checked by `cmpsw`.
    * The IVT sectors and the stage sectors share one address computation.
      ES = CS still holds from `.one`'s read.
    * `mr_move` stores word pairs.
    * The refusal prints by `lodsb`.
    * `mrt`'s swap walks one index.

After the pass, **owner-approved** (agent `w7`, branch `msp3-w7`):
`.modh` -7.

19. **`mpk_stub`'s `MPK_SAVE` check is live** (DEFECTS FOUND, WANTS THE
    OWNER). A park's wake (`mega_dwake`) now goes to the compares and a
    resume's (`mega_hbwake`) straight to `.cells`, and the `MPK_NREG` test
    that told the two apart is gone: 556 -> 549. Which wake runs it:
    * `mega_dwake` is the only wake `mega_dosgo` writes into a park
      header's `MPK_C_WAKE`, so a DOS program's return through `kd_unpark`
      runs the check, and so does a Ctrl-Alt-Del inside it, which reaches
      the stub through `mega_wrprobe`'s `.mvp`/`.dsc` with the header's own
      KB and base.
    * `mega_hbwake` has no park header to check: nothing banks `MPS_PCHK`
      for it, and since megares.inc no resume comes through `mpk_stub` at
      all (`MPK_C_WAKE`'s comment, `mrt_wake`).

    The copy it compares against is right whenever it fires:
    `mega_dosparkf` writes `[mega_dpkb]` and `[mega_dpbase]` to `MPS_PCHK`
    after the last write to either, copies them to `MPK_SAVE` + 0..5 (GDT
    entry 0's slot in the bank, which no `mega_dsave` row fills), and sums
    them with the bank; `mega_dosgo`'s `.hdr` then writes the cells from the
    same two words. A refusal is the stub's own: `jne .badc` to `.bad`, the
    anchor cleared, the sentence, a key and a restart.

    **Red on purpose** (Bochs, `/tmp/msp3/w7/redpark.py`, KBTRIP.COM; trip
    1 untouched in every leg, and home):
    * Stopped at the stub's first instruction (`lb` at the park's base, read
      off W7's anchor), header `MPK_C_PKB` and the CX `kd_unpark` passed both
      63 -> 47. The tip refuses: *"os8088: kbtrip.COM wrote over the parked
      session. Press a key to restart."* The base passes the stub, restores
      47KB and faults (`#GP` at `1018:3C68`).
    * W7's own case: header `MPK_C_PKB` 63 -> 47 while KBTRIP runs, then
      Ctrl-Alt-Del. The tip refuses in the same sentence; the base wakes the
      short park and faults (`#GP` at `1018:3C69`).
    * Untouched, Ctrl-Alt-Del brings the session back at the tip: DOS says
      *"The machine was restarted while it ran."*

    Rows, once (`os88test.py soak -k`): `megadosroom`, `megahiber`,
    `megahibfull`, `megap2hiber`, `megadosp`, `megakbtrip`, `megahma`,
    `megapiclose` and `megarmb286` (86Box), 9 of 9 ok. `mega8088` was not
    run: on an 8088 kern_mega stays in real mode, `mega_wrprobe` returns
    below `CPU_286` and nothing parks, so `mpk_stub` is never reached. No
    row runs a DOS program on 86Box's `vm/286-mega`; the 286 route through
    the stub stays the 86Box check named under ROWS TO RUN. kern_big,
    kern_small and kern_emu assemble identical (`os88rdiff`); `MEGADIAG=1`,
    `MEGATRAP=1` and `DOSRMARK=1` kern_mega kernels build; `hotpar` green;
    `stkbalance` 93.
    * `mr_a20.t` returns the CF its `cmp` leaves.

## REFUSED

* **`jcxz .secd` in `mrs_stub`'s section loop**: `.secd` is out of short
  range, so the `jnz` / `jmp` pair stays (+0).
* **`db 0xB0` (`mov al, imm8`) over `mega_pkgok`'s `clc`**: the trick would
  save a further 1. `os88ovlchk` rule 1 refuses a data directive in `.cold`,
  so it is a `jmp short` instead.
* **`.mv` taking its CX from the `pusha` frame**: still +2, as in pass 2.

## DEFERRED (pass 4's list, estimates)

1. ~~**`megapark.inc`'s cells check**~~ TAKEN (item 19, owner-approved):
   -7 `.modh` against the -5 estimated.
2. **`mega_dosparkf .rc`**: swap DS and ES once per entry and fill
   `[mega_xsrc]` and `[mega_xdst]` by `movsw`. est. -6 `.mega`.
3. **`mega_dosparkf .fallb` / `.pfx`**: `.fallb` reloads `[mega_dpkb]`
   right after storing it. est. -1..-3 `.mega`.
4. **`mega_dreg_mx`**: `[mega_dsnap]` is loaded twice. est. -4 `.mega`.
5. **`mega_hdesc`'s three calls** in `mega_dosgo` could become a small table
   of (offset, access) pairs. est. -4 `.mega`.
6. **`mega_wrprobe .mv`**: both descriptor addresses are chosen by
   `lea`/`or bl`/`jz` twice. A swap of two pre-computed pointers would do.
   est. -6 `.boot3`.
7. **`mrs_stub`'s `.cnv` clamp** (`.c1`/`.c2`) and `mr_read`'s `.more`
   bookkeeping. est. -10 `.modh`.
8. **Cells that must stay in `.text`**: `mega_dmsw`, `mega_dss`/`dsp`,
   `mega_d8042`, `mega_dimr*`, `mega_dkm*`, `mega_dsto`/`dstg`,
   `mega_drop`. Each must survive the trip or be read by the real-mode
   landing, so none of them can move.
9. **Carried over from pass 2:**
   * DEFERRED 1 (`mega_hbxl`..`mega_hbf`, 22 `.text` in `hiber.inc`): this
     pass's owner is moddisk.
   * DEFERRED 6 (`mega_down` / `mega_svc_lo`'s 386 arms): this pass's
     owner is pmsw.
   * DEFERRED 2 is moot: `mega_dsidt` was already gone at the base, and
     `.sv`'s IDT row now adds `[mega_ldtend]` itself (item 8).

## WANTS THE OWNER

* ~~**W7's "header shrunk in both places" check never runs**~~
  **Owner: yes, the smaller form.** TAKEN (item 19): live, `.modh` -7.
* Pass 2's question is still open: should `mega_parkcap` (2 `.text`, ~9
  `.mega`), the test's cap on the park that only a debugger writes, go
  behind MEGADIAG=1?

## WANTS AN ABI BREAK

None. The park header, the launch block, the scratch and the hibernate stub
are kernel-internal and versioned with the kernel. Nothing this pass changed
alters their layout.

## CROSS-FILE

* **pmsw (`mega.inc` 1-3062):**
  * `mega_dprime` now calls `mega_irv`'s stubs (`mega.inc:1041`) directly
    with an interrupt frame, so `mega_irv` must stay 14 six-byte stubs in
    IRQ 2..15 order, each leaving by `mega_svc`'s `iret`. `mega.inc`
    asserts the size, but not the order.
  * `mega_idt_gate` and `mega_irqrom` must keep giving a vector its
    `mega_irv` gate exactly when `mega_irqrom` says yes. `mega_drom_scan`
    applies the same test through `COLD_SEG:mega_irqromc`.
* **pmmem (`mx_lcopy`):** the park relies on `mx_lcopy` keeping DS, ES and
  BP and ending with `cld`. `.xfer`, `.sv` and `mega_dstubup`'s `stosw`
  depend on all three.
* **moddisk (`hiber.inc`):** pass 2's DEFERRED 1 (`mega_hbxl`.., 22
  `.text`).
* **Pass 2's two `mega.inc` leftovers** (`mega_irqromf` with no caller,
  `mega_lincopyf` with one) are already gone at the base.

## ROWS TO RUN (named, not run)

* **Bochs/QEMU kern_mega rows:**
  * `megadosp`, `megadosroom`, `megakbtrip` (`mega_d8042get`/`put`,
    `mega_dkbup`, `mega_dkobf`), `megahma` (`mega_dosclaimf`'s HMA KB),
    `megapiclose`, `mega-dosirq` (`mega_drom_scan`, `mega_dprime`).
  * `megahiber`, `megahibfull`, `megap2hiber` (`mega_hbgor` and all of
    `megares.inc`).
  * `megafont`, `megarmb`, `megarmbext`, `megarmbref`, `megatrap0`.
  * `buildmatrix` for the MEGADIAG=1 and MEGATRAP=1 arms. Those arms were
    assembled here; the matrix row was not run.
* **86Box, the 286 route** (proved by reading here):
  * `megarmb286`.
  * On `vm/286-mega`, **a DOS program run and returned**. This covers
    `mega_dosgo`'s header, `mega_down`'s reset, `mega_dropr` with the word
    masks and the stage copy, `mpk_stub`'s `cmpsw` check and stack-built
    restores, `mega_dwake`, and `mega_dprime`.
  * On the same machine, **a Ctrl-Alt-Del inside the DOS program**. This
    covers `mega_wrprobe`'s `.mvp`/`.dsc`, which is W7.

## DEFECTS FOUND

* **`mpk_stub`'s `MPK_SAVE` check is never reached** (`megapark.inc`, the
  cells check). The code is:

  ```
  cmp ax, mega_dwake / je .cells
  cmp ax, mega_hbwake / je .cells0
  ```

  `.cells0` then skips the check when `[MPK_NREG]` = 0.
  * A park's wake is `mega_dwake`, so it jumps past the check.
  * A resume's wake is `mega_hbwake`, and a resume sums nothing (NREG = 0).

  So the compare of `MPK_C_PKB` and `MPK_C_PBASE` against the summed copy
  `mega_dosparkf` writes at `MPK_SAVE` (`MPS_PCHK`) never runs. W7's
  protection against a header shrunk in both places is therefore inert. The
  sum alone is still checked. **FIXED after the pass, owner-approved**
  (TAKEN item 19): the branch-target swap with the `MPK_NREG` test dropped,
  `.modh` -7, red on purpose under Bochs at the base and green at the fix.
