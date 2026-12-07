# vsp1 k-mega: mega.inc, megados.inc, megapark.inc, megares.inc, megainit.inc

Size pass vsp1 (BRIEF.md), RESIDENT pass, agent `k-mega`. Base `15e31dc81`
(the brief's commit on `5a9028e81`).

## What the VESA/MCGA work added in these files

Exactly one hunk: `mega_vrm` +7 `.mega` (the packed test reads `[vid_kind]`
instead of `[vid_planes]`, and a Hercules primary's display 1 is asked too,
SPEC.md 120.12.3 / 120.22). Read whole; nothing came out of it at the same
behaviour - the two record conversions as a local helper are 30 bytes
against 30, and the test is on the service reflection's path, so no slower
form was taken. The `vx_int10`/VIDEXT/`.vga`-in-`.text` growth that
`rdiff-mega.txt` lists is in `vidext.inc`/`vga12.inc`/`fsx.inc` (k-vid's).
Everything below is therefore from the rest of the files.

## BASE AND TIP (assembled, `kernsize --json` and `os88rdiff ... -D KERN_MEGA`)

| kern_mega | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,330 | 45,330 | 0 |
| `.bss` | 5,229 | 5,229 | 0 |
| `.cold` | 50,198 | 50,182 | **-16** |
| `.mega` (kernsize, code to the scratch) | 21,352 | 21,304 | **-48** |
| `.mega` init tail (megainit.inc, under the scratch) | - | - | **-6** |
| `.mega` section as rdiff counts it (both) | 22,862 | 22,808 | -54 |
| scratch (`mscr`) | 1,518 | 1,518 | 0 |
| `.boot2` / `.boot3` / `.ovl` | 3,163 / 6,705 / 3,270 | same | 0 |
| `KERN_SIZE` / footprint after the switch | 135,680 / 61,952 | same | 0 |

**Resident above 1MB: -64 bytes** (`.cold` -16, `.mega` -48), plus 6 of the
init tail (freed after the switch either way). No module image moved.
`os88megaseg` reads 3,394, the base's figure (the 12-byte overage is
`fsx.inc`/`toast.inc`, k-vid's and k-wm's): this pass moved no byte of the
kernel segment. **Every shift run is EVEN** (`os88rdiff`: 0 identical
routines at an odd shift) - three of the items were shaped to keep it so.

kern_big: byte-identical (`os88rdiff kernel 5a9028e81 .` - 4,733 same).
kern_small, kern_emu: do not assemble these files (`mega.inc` and
`megainit.inc` are included under `KERN_MEGA` alone). Gates: `make mega`
(everything built; only `os88megaseg`'s base red), `make` (fast tier 59
passed), `os88ovlchk` (in the build), `stkbalance` 0 unbalanced, a
`MEGADIAG=1` kern_mega built in a private tree.

## TAKEN

1. **Segment loads by `push imm` / `pop sreg`** where the register the
   `mov` went through is dead after it (each read to its next write): 2
   bytes each for a selector under 80h (`6A ib`), 1 above. Only cold paths,
   never the reflection, the IRQ halves, `mega_segaim`, `mega_ldt2ds` or
   `mx_lcopy`/`mega_xdescf`:
   `mega_enterf .boot` (KDATA to DS, WIN to ES: in protected mode before SS
   is reloaded - the push goes through SS's real-mode cache, as every push
   in that stretch already did) -4 `.cold`; `mega_mdesc` -2, `mega_coldupf`
   -2 `.cold`; `mega_m33go` -2, `mega_fkill .ret` -2 and `.wnl` -2,
   `mega_fkclose` -2, `mega_ivt_sync` x3 -6 `.mega`; `mega_strcal` x3 -6
   (init tail). Refused where the register is read after (`mega_fkill .ul`,
   `.pm`), where there is no stack (`mega_dwake`, `mega_hbwake`,
   `mega_dropr`), where the code may run before the CPU test (`.refuse`),
   and `mega_xmsel`'s LDTD load (-1, odd: it put `mx_lcopy` on an odd
   shift). **Total -8 `.cold`, -14 `.mega`, -6 tail.**
2. **`mega_dosparkf .rc`** (msp3 megados DEFERRED 2, est. -6): the per-run
   copy reads its record by `MOVSW`/`LODSW` with DS = the scratch for six
   words (ES = the kernel's data, set once before the loop by `push ds /
   pop es` in place of the PSCR load), `xchg`/`lodsw` for the byte count so
   SI steps the 12-byte record itself (`%error` pins `MPK_CPYSZ` = 12), and
   the loop's test is the `sub`'s ZF and a `dec`/`jnz` bottom. DF = 0 as the
   loop's own `mx_lcopy` already required; DI is restored by the frame's
   `popa` and read by nothing between. **-17 `.mega`** (that loop is a few
   iterations per DOS trip; ~4 segment loads more per run, against a 32KB
   copy per piece).
3. **`mega_dosparkf .nohcp`**: the HMA copy's record written from one zeroed
   AX (+4, +8 zero, `inc ax` for +10's 1): **-3 `.mega`** (and what makes
   item 2's odd total even).
4. **`mega_hgcnt` / `mega_hgcntx`** (msp3 pmsvc DEFERRED, est. -4): one
   rounded divide with halvings in front - ceil(ceil(x/2)/32) = ceil(x/64),
   and RCR takes the ADD's carry back so 65,535 KB stays whole (checked
   exhaustively for every 16-bit KB against the three old forms). The 16KB
   and 32KB asks enter at `.c16`/`.c32`, no call added, no stack added.
   `mega_hgcntx.c32`'s one caller now names `mega_hgcnt.c32`. **-8 `.cold`**;
   +10 clocks on a 64KB count (claim paths: per claim, not per byte).
5. **The doors whose body had no other caller** (msp3 pmclaim DEFERRED 6):
   `mega_xmsel` (its only caller is `mega_claimregrowf`'s far call, and
   kernel.asm's OSAPI_XMEM_SEL far jump) and `mega_xmwalk` (OSAPI_XMEM_WALK's
   far call) end in `retf` under the door's name: **-8 `.mega`**, 2 bytes of
   stack and a near call+ret less each.
6. **`mx_maxrun` / `mega_ownerof`**: one near caller each (`mega_availf`),
   which now far-calls `MEGA_SEL_CODE:` the body; the bodies end in `retf`
   (`mega_ownerof`'s three exits). **-4 `.mega`** (door 4, far call +2,
   each). `push cs` + near call would be -3 each but `os88ovlchk` refuses CS
   in `.mega`/`.cold` (SPEC.md 2.6 rule 2) - see REFUSED.

## REFUSED

- `mega_idt_gate` / `mega_irqrom` doors (-3 each with `push cs`): refused by
  `os88ovlchk`, and a `call COLD_SEG:` cannot replace it there - the gate
  loop in `mega_enterf` runs under the bootstrap GDT, CS = `MEGA_SEL_BCODE`,
  where `COLD_SEG` is no selector.
- `mega_vrm`'s record conversions as a helper: 30 against 30.
- `mega_dreg_mx` reading `[mega_dsnap]` once (megados DEFERRED 4, est. -4):
  only BP is free across it, and holding one word there is 2 + 2 against
  4 - zero.
- `mega_dosparkf .fallb` (megados DEFERRED 3): every layout tried is 17 or
  19 against 17.
- `push imm` in `mega_fault`, `mega_rmaskf`, `mega_svc`, `mega_t08`,
  `mega_i16`, `mega_kwd`, `mega_nmi`, `mega_segaim`, `mega_ldt2ds`,
  `mega_xdescf`: hot (a 286 `pop sreg` in protected mode is ~3 clocks over
  `mov sreg`, and `push imm` 1 over `mov`).

## DEFERRED (pass 4's list, estimates)

1. `mega_hdesc`'s three calls as a table (megados DEFERRED 5), est. -4.
2. `mx_pcut`/`mx_pcutr` as one routine with a direction (pmmem DEFERRED 4),
   est. -20; the two loops mirror each other but every bound differs.
3. `mega_bgdt` into the low rung's scratch (pmsw DEFERRED 1), est. -24
   `.text` / +30 `.boot2`.
4. Doors with more near callers (`mega_cs2ds` 3, `mega_bown` 2 and a jump
   in from `mega_fattr`, `mega_p2d` 7): a body made far costs +2 per near
   caller, so each is -4 + 2n; `mega_cs2ds` would be ~-1 if one caller can
   take the far form for free.
5. `mega_xmsel`'s LDTD `push imm` (-1): take it together with any other odd
   byte in `.mega` between it and `mx_lcopy`, so the hot copy keeps its
   parity.
6. `mega_wrprobe .mv` (megados DEFERRED 6, est. -6 `.boot3`), `mrs_stub`'s
   clamp (DEFERRED 7, `.modh`: m-wall's).

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- `tests/megaseg.txt` red at the base by 12 (`fsx.inc` +10, k-vid;
  `toast.inc` +2, k-wm). Nothing here moves it.
- The VESA/MCGA growth `rdiff-mega.txt` names under kern_mega's video hooks
  (`vx_boot_x` +60, `vx_blk` +2: `.boot3`; `.text`'s `vid_*`/`gfx_*`) is
  `vidext.inc`/`vga12.inc`'s - k-vid.

## ROWS TO RUN (named, not run)

- The DOS trip and its park (items 2, 3: `mega_dosparkf`): `megadosp`,
  `megadosroom`, `megahma`, `megakbtrip`, and the ported `mega-dos*` rows of
  `tests/megaport.txt` (`mega-doscom`, `mega-dosexe`, `mega-dosshell`,
  `mega-dosxms`, `mega-dosram`, `mega-dosfull`, `mega-dosshrink`,
  `mega-vesados`).
- Huge claims, the pool, the doors (items 4-6: `mega_hgcnt`, `mega_xmsel`,
  `mega_xmwalk`, `mx_maxrun`, `mega_ownerof`): `megahuge`, `megahpk`,
  `megagbpk`, `megashed`, `megakclaim`, `megakclaim1m`, `megapxhuge`,
  `megapxhugez`, `megatmmem`, `megacaps`, `megarehome`, `megahigh`,
  `megaparvb`, `megaparvp`.
- Fault close (item 1, `mega_fkill`/`mega_fkclose`): `megaflt`, `megaown`,
  `megatrap0`.
- The switch, the IDT and IVT rebuilds (item 1: `mega_enterf .boot`,
  `mega_mdesc`, `mega_coldupf`, `mega_ivt_sync`, `mega_m33go`,
  `mega_strcal`): `megatree`, `mega8088` (the refusal), `megapmmouse`,
  `megapiclose`, `megafdnat`, `mega-kdmouse`, `mega-vesafsx`, and the 286's
  own switch on 86Box (`megarmb286`, `megabrdg86`, `megargw86`, `megahw86`):
  `mega_enterf .boot` runs on every machine's switch.
- The park on hibernate (`mega_ivt_sync` at the wake): `megahiber`,
  `megahibfull`, `megap2hiber`.

## DEFECTS FOUND

None.
