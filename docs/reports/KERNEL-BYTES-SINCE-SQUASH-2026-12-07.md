# Kernel bytes since the #446 squash, by concept — the elendilon-pr round of 2026-12-07

**A measurement, not a description.** Taken 2026-12-07 on a four-core cloud
container: `nasm` 2.16.01, Python 3.13. Every figure comes from
`tools/kernsize.py --json --strict`, which RE-ASSEMBLES the kernel rather
than reading a build. Every point named below was measured in a clean tree
of its own:

- `git archive` of that commit's `kernel/`, `boot/`, `apps/`, `drivers/`,
  `tools/`, `fonts/`, `kerndos/`, `dostools/` and `Makefile`.
- That commit's `apps/stiklib.asm`, assembled into the `stiklib.bin` that
  `deskmod.inc` includes.
- That commit's `tools/cpwdat.py`, building the `cpwdat.bin` the wide
  Control Panel includes (SPEC.md 135).
- That commit's own `kernsize`, measuring **`kern_big`, `kern_small`,
  `kern_emu` and `kern_mega`**.

`associco.inc`, `buildnum.inc` and `ksig.inc` are held at B's in every tree,
each kernel's own. The build number is the commit count (SPEC.md 14.2), so a
figure here never moves because a commit was counted.

The method was checked against B's real builds: the clean tree at B gives
`.text`, `.bss`, `.cold`, `.vga`, `.lowbss`, `.vgabuf` and `KERN_SIZE`
identical to `kernsize` on B's `make`, `make small`, `make emu` and
`make mega` trees, on all four kernels.

S is not the last report's B. That report measured `elendilon-pr` against
`main` at #434; `main` took more work (#435 onward) before the squash merged
the PR, and S is 109 bytes above that B on `kern_big`. This report did not
resolve which commits those bytes are; every figure below starts at S.

**Coverage.**
- 112 points: every commit since the squash that changes a kernel input,
  plus its first parent, plus S, A and B. That covers `main`'s line (S..A),
  this round's first-parent line (C..B), and the second-parent lines of the
  two merges that carry most of the round: `d7b4e869` (`elendilon` into
  kern_mega size pass 3) and `05aec66c` (the VESA and MCGA branch).
- Kernel inputs are: `kernel/`, `boot/`, `apps/stiklib.asm`, the SDK
  `apps/os88*.inc` files, `drivers/thmpal/`, `tools/cpwdat.py`,
  `drivers/catalog.toml` and `fonts/`.
- Along every line, the per-commit charges sum to the line's end minus its
  start, **in every section, on all four kernels**. The by-concept table
  below sums to B − A exactly. The script checks that; it is not assumed.
- **Two points do not assemble on `kern_mega`**: `478cf73b` (*MCGA: detect
  it and run the desktop in mode 11h*) and `e78f9a91` (*Setup on an MCGA*)
  stop at `CPWIDE.DRV is over MOD_MAX_KB`. The next commit, `33356f64`
  (*CPWIDE.DRV: no MCGA row*), fixes it. Those three commits are charged as
  one step on `kern_mega`. Every other point assembles on every kernel.

It is the twenty-third of its family, after
`docs/reports/KERNEL-BYTES-SINCE-SQUASH-2026-12-04.md`, and is an edit of
none of them.

## The points

| | commit | what it is |
|---|---|---|
| **S** | `45a13a34` | **the #446 squash**: `main` at *Elendilon -> Main (3Com 3c503/3c509 Driver Support, ...)*, the last time this fork's work landed |
| **C** | `2e226714` | `main` at #448, where this round's `elendilon` was cut. The same kernel as S |
| **A** | `58aa5cdb` | **`main`** today: #456, *Add DOOM port for kern_mega on 386+*. Six commits after S, one of which changes a kernel input (below) |
| **B** | `elendilon-pr` | `elendilon` at `98e6cd6d` (with `main` merged in at A), plus `main`'s `CLAUDE.md`/`AGENTS.md`, this report and the PR pictures. No kernel input differs from `98e6cd6d` |

The PR is **A..B**. S..A is `main`'s own work and is here so that "what the
PR costs" is read against today's `main` and not the last squash.

## On kern_mega, RAM is RAM

**`kern_mega` is a protected-mode OS, and every figure for it here counts
EVERY section a byte is kept in: `.text`, `.bss`, `.lowbss`, `.cold` and
`.mega`** (the owner, 2026-12-07; CLAUDE.md's hard rules). Its `.cold` and
`.mega` run from above 1MB, and so can packages, so a byte gained above
640KB is worth almost exactly what a byte gained below it is. On
`kern_big`, a real-mode OS, memory above 640KB really is special, and its
figures keep the resident sum the earlier reports used (`kern_big`,
`kern_small` and `kern_emu` carry no `.mega`, so for them the two sums are
the same). `MEGA_RESIDENT` is still the line the budget binds and is given
beside it, but it is not the measure of what a change costs.

The first version of this report summed `kern_mega` without `.mega` and
headlined **−2,419**, which made kern_mega size pass 3 read as 2.4KB. It
saved about 6KB (its own record, `docs/plans/completed/msp3/SUMMARY.md`:
≈ −5,960 in every section). That is the mistake the rule exists to stop.

## Headline

**Against `main`, the PR saves 5,983 bytes of RAM on `kern_mega`, spends 366
resident bytes on `kern_big` and 368 on `kern_emu`, and saves 25 on
`kern_small`. No `KERN_SIZE` rung moves on `kern_big`, `kern_small` or
`kern_emu`, and `kern_mega`'s `MEGA_RESIDENT` stays at 61,952.**

- **What `kern_big` buys**: MCGA as a desktop kind (+117), the VESA and MCGA
  completeness round (+278), and the PS/2 Model 25/30 mouse, raise caches
  laid out in bands and Setup's edition split (+177, together). Size pass
  vsp1 pays back 192 and kern_mega size pass 3 another 14.
- **`kern_mega`'s 5,983 are kern_mega size pass 3** (−6,014: `.mega`
  −3,344, `.cold` −2,438, `.text` −226, `.bss` −4, `.lowbss` −2) and size
  pass vsp1 (−339), less what the round spent there (MCGA +139, the VESA
  round +313). Most of it is above 1MB, which on kern_mega is RAM like any
  other. Its conventional sections (`.text`, `.bss`, `.lowbss`) grow by 61
  bytes and cross no rung.
- **`kern_small` is 25 bytes smaller.** It carries no VESA and no MCGA
  (both `VID_EXT`/kern_big), so it pays only for the raise cache's bands and
  Setup's split (+85), and size pass vsp1 (−97) and size pass 3 (−13)
  outweigh them.

| | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---:|---:|---:|---:|
| **S** the #446 squash, resident (without `.mega`) | 89,697 | 55,013 | 89,702 | 108,823 |
| **A** `main`, resident | 89,697 | 55,013 | 89,702 | 108,823 |
| **B** this PR, resident | **90,063** | **54,988** | **90,070** | **106,404** |
| **A − S, `main` since #446** | 0 | 0 | 0 | 0 |
| **B − A, this PR** | **+366** | **−25** | **+368** | **−2,419** |
| **`kern_mega` in every section** (resident + `.mega`), S / A / B | | | | 133,671 / 135,527 / **129,544** |
| **B − A, every section** | **+366** | **−25** | **+368** | **−5,983** |
| B − A by section | `.text` +330, `.bss` +7, `.cold` +13, `.vga` +16 | `.text` +12, `.bss` −2, `.cold` −35 | `.text` +332, `.bss` +7, `.cold` +13, `.vga` +16 | `.text` +58, `.bss` +3, `.cold` −2,480 |
| `KERN_SIZE` S / A / B | 95,232 / 95,232 / **95,232** | 56,832 / 56,832 / **56,832** | 95,232 / 95,232 / **95,232** | 141,312 / 143,360 / **137,216** |
| `MEGA_RESIDENT` S / A / B | | | | 61,952 / 61,952 / **61,952** |
| `.mega` S / A / B (above 1MB) | | | | 24,848 / 26,704 / **23,140** |
| spare of the budget at B | 5,632 | 7,168 | 5,632 | 6,144 (61,952 of 68,096) |

"Resident" is `.text` + `.bss` + `.cold` + `.vga` + `.lowbss` + `.vgabuf`,
the same sum as the last report, and it is the measure for `kern_big`,
`kern_small` and `kern_emu`. **For `kern_mega` the measure is "every
section"**, that sum plus `.mega` (above). Its conventional-memory figure is
`MEGA_RESIDENT`, the line the budget binds. `kern_mega`'s `KERN_SIZE` is a
boot-time transient there.

`make budget-check` passes on all four kernels at B with no branch grace:
- kern_big and kern_emu: 95,232 of 100,864.
- kern_small: 56,832 of 64,000.
- kern_mega: 61,952 of 68,096.

## `main` since #446 (S..A), for reference

None of this is the PR's. It is the base the PR is measured against.

| commit | what it is | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---|---:|---:|---:|---:|
| `14eec957` (#447), `2e226714` (#448) | Release 20261205's INSTALL, the Wallpaper page's note | 0 | 0 | 0 | 0 |
| `c2696fef` (#453) | Telnet: COM1/COM2 serial connections | 0 | 0 | 0 | 0 |
| `53f8dad7` (#454) | PrintWorks XT | 0 | 0 | 0 | 0 |
| `7762a02d` (#455) | SAVER.DRV's Flying Coffee mode (`kernel/blank.inc`'s names only) | 0 | 0 | 0 | 0 |
| `58aa5cdb` (#456) | **DOOM for kern_mega on 386+**: `SEG_FLAT32`, `SEG_CALL32` (SPEC.md 141.2) | 0 | 0 | 0 | 0 resident; **`.mega` +1,856**, `KERN_SIZE` +2,048 |
| **A − S** | | **0** | **0** | **0** | **+1,856** in every section (all `.mega`; 0 without it) |

DOOM's kernel half lives entirely in `.mega` and in the MXT tail above 1MB,
as its SPEC section says: no conventional byte on any kernel, and 1,856
bytes of kern_mega's RAM.

## This PR (A..B), by concept

| concept | commit(s) | **`kern_big`** | **`kern_small`** | **`kern_emu`** | **`kern_mega`** |
|---|---|---:|---:|---:|---:|
| **MCGA as a desktop kind**: detected, mode 11h 640x480 mono (SPEC.md 39.35); Setup names it; CPWIDE's MCGA row dropped to fit | `478cf73b`, `e78f9a91`, `33356f64` | **+117** (`.text` +109, `.cold` +8) | 0 | +117 | +139 (`.text` +129, `.cold` +8, `.lowbss` +2) |
| **FSX on a packed desktop**: `OSAPI_FSX_SURF`, `FSXM_VBE8` 640x480x256 (SPEC.md 120.11) | `c64bea8e` (vc/fsx) | +98 (`.text` +87, `.bss` +7, `.cold` +4) | 0 | +98 | +110 |
| **VESA.DRV attaches at run time** from the Drivers page tick (SPEC.md 120.14, 120.21) | `18404d53` (vc/drv) | +90 (`.text` +34, `.cold` +40, `.vga` +16) | 0 | +90 | +90 |
| **VESA as the other display** of a Hercules primary (SPEC.md 120.22) | `5995d5ea` (vc/e3) | +52 | 0 | +52 | +52 |
| **Extended desktop on a VESA primary** (SPEC.md 120.12) | `6300cd5e` (vc/extvesa) | +32 | 0 | +32 | +32 |
| Extended desktop fixes: the pop-up's display, wake re-sets display 1 of any kind | `5f0d89e6` (vc/fix-ext) | +18 (`.text` +14, `.bss` +4) | 0 | +18 | +18 |
| MCGA and kern_mega fix rounds | `253f436a`, `eee84764` | +18 | 0 | +20 | +18 |
| kern_mega: VESA.DRV above 1MB | `63a39f75` (vc/mega) | 0 | 0 | 0 | +23 (`.cold`) |
| Hibernate and the DOS handoff carry a VESA desktop (SPEC.md 120.13) | `4448ec92` (vc/park) | −24 | 0 | −24 | −24 |
| Extended desktop on an MCGA with a Hercules beside it | `1e105cba` (vc/extmcga) | −6 | 0 | −6 | −6 |
| *VESA and MCGA completeness, subtotal* | | *+278* | *0* | *+280* | *+313* |
| **PS/2 Model 25/30 (8086): the mouse through int 15h C2xx** (SPEC.md 9.9.10, FIELD-NOTES 73) | `7b2d8ab8` | +104 (`.text`) | 0 | +104 | 0 |
| **Raise caches in bands**, no 64KB ceiling; on kern_mega above 1MB first (SPEC.md 11.96.19) | `51a6dd9b`, `a45c5268` | +36 | +48 | +36 | +54 (`.text` +48, `.cold` +6) |
| Setup's edition split (the Setup disks' own INSTALL) | `9e05677f` | +37 | +37 | +37 | +37 |
| merge residue, `d7b4e869` | | 0 | 0 | 0 | −3 |
| **kern_mega size pass 3** (msp3) | `0054e775`..`96836f15` | −14 (`.cold`) | −13 (`.cold`) | −14 | **−2,670** (`.text` −226, `.bss` −4, `.cold` −2,438, `.lowbss` −2) |
| merge residue, `70e15a2e` (`elendilon` into the VESA and MCGA branch) | | 0 | 0 | 0 | +2 |
| **Size pass vsp1** | `ee99b6cc`..`7c7adf31` | **−192** | **−97** | **−192** | **−291** |
| `main` merged in at A (#453-#456) | `98e6cd6d` | 0 | 0 | 0 | 0 |
| **B − A, the PR** | | **+366** | **−25** | **+368** | **−2,419** |

The `kern_mega` column above leaves `.mega` out, as the first version of
this report did. **In every section**, which is the measure for kern_mega:

| concept | **`kern_mega`, every section** | of which `.mega` |
|---|---:|---:|
| MCGA as a desktop kind | +139 | 0 |
| VESA and MCGA completeness | +313 | 0 |
| PS/2 Model 25/30 mouse | 0 | 0 |
| Raise caches in bands | **−122** | −176 |
| Setup's edition split | +37 | 0 |
| merge residue, `d7b4e869` | +13 | +16 |
| **kern_mega size pass 3** | **−6,014** | **−3,344** |
| merge residue, `70e15a2e` | +10 | +8 |
| **Size pass vsp1** | **−339** | −48 |
| `main` merged in at A: DOOM as merged, against A's | −20 | −20 |
| **B − A, the PR** | **−5,983** | **−3,564** |

The raise caches cost 54 resident bytes on kern_mega and save 176 of
`.mega`, so in RAM they are a saving. Size pass vsp1's `k-mega` merge is −16
resident and −48 of `.mega`.

Size pass vsp1 by merge, `kern_big` / `kern_small` / `kern_emu` /
`kern_mega`:

| vsp1 merge | | | | |
|---|---:|---:|---:|---:|
| `ee99b6cc` k-wm (the band walk, the menu's KB by one divide) | −30 | −26 | −30 | −30 |
| `30fbbc08` k-vid (the VESA arms' own bytes) | −34 | 0 | −34 | −48 |
| `0073c470` k-core (the resident core's share) | −2 | 0 | −2 | −92 |
| `301dad23` k-disk (the resident disk code) | −11 | −15 | −11 | −20 |
| `0dd88fc3` k-mega | 0 | 0 | 0 | −16 |
| `6ec17a61` r2-big (round 2: the resident bytes still owed) | −52 | −54 | −52 | −46 |
| `dd2458c1` r2-move (`FSXM_VBE8`'s row, fixup and fact leave for VESA.DRV) | −61 | 0 | −61 | −59 |
| `b428ff49` m-ctrl2 (CTRL.DRV in two parts on kern_big) | +12 | −2 | +12 | +20 |
| `7c7adf31` bk2 (`vid_bk`'s VESA blank arm into VESA.DRV as `VX_BK`) | −14 | 0 | −14 | 0 |
| **vsp1** | **−192** | **−97** | **−192** | **−291** |

Nothing else in the round moves a kernel byte. The DOS work (fifteen
handles, the direction flag, MAXALLOC, line input, handle duplication) is in
the DOS core and `kern_dos`, not the kernel. The Ethernet work (word moves
on a 16-bit NE2000, the 3c509's window updates) is in `ETHER.DRV`. The test
suite's adaptation to `main`'s #435 (CGA's zoomed windows and hidden Dock)
is host-side.

## Where it lands

- **No rung moves on `kern_big`, `kern_small` or `kern_emu`.** `kern_big`
  is 90,063 resident against the same 95,232 `KERN_SIZE` it had at S, and
  the spare stands at 5,632, as at the last report.
- **`kern_mega` has 5,983 bytes more RAM than on `main`**, and its
  conventional memory is unchanged. `MEGA_RESIDENT` is
  61,952 at S, A and B. Inside the round it crossed up one rung in the MCGA
  fix round (`253f436a`) and back down when size pass 3 merged in
  (`70e15a2e`). Its boot-time `KERN_SIZE` falls 6,144 bytes against `main`,
  because size pass 3 took 2,438 of `.cold` and 3,344 of `.mega`.
- **`kern_small` is 25 bytes smaller than `main`** and its `KERN_SIZE` is
  unchanged at 56,832.
- **No ABI flag day.** `PKG_FMT` stays 13 and `DRV_VER` 14. Their
  fingerprints moved for constants appended (`SEG_FLAT32`, `SEG_CALL32` from
  `main`; the branch's VESA and MCGA constants) and nothing a package built
  against A stops running on. `VX_ABI_VER` moves 6 -> 8 between the kernel
  and VESA.DRV, which ship together.
