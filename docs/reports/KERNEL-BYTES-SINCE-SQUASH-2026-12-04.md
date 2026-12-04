# Kernel bytes since the #415 squash, by concept — the elendilon-pr round of 2026-12-04

**A measurement, not a description.** Taken 2026-12-04 on a four-core cloud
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
`make mega` trees, on all four kernels. It was also checked against the last
report: at that report's A (`f2318e0f`) it gives `kern_big` **89,850**,
`kern_small` **55,672**, `kern_emu` **90,096** and `kern_mega` **109,096**,
that report's figures exactly.

S is not that report's B. `main` took #412 (`f84fc4b6`, *ZIP.DRV: Iomega Zip
drives on the parallel port*) between the two, at **+99** on `kern_big`, 0
on `kern_small` and `kern_emu`, and +97 on `kern_mega`, and the squash
merged the PR over it. Against `f84fc4b6` the squash is −640 / −827 / −648 /
−638, so S sits at 89,309 / 54,845 / 89,448 / 108,555: `kern_small` is the
last report's B exactly, and the other three are that B plus #412 plus 24,
22 and 24 bytes: the PR measured −664 / −670 / −662 against `f2318e0f` and
lands −640 / −648 / −638 over #412. This report did not resolve which lines
of the merge those bytes are.

**Coverage.**
- 26 points: every commit since the squash that changes a kernel input,
  plus its first parent, plus S, A and B.
- Kernel inputs are: `kernel/`, `boot/`, `apps/stiklib.asm`, the SDK
  `apps/os88*.inc` files, `drivers/thmpal/`, `tools/cpwdat.py`,
  `drivers/catalog.toml` and `fonts/`.
- `main` is linear since the squash, and this round's `elendilon` is one
  first-parent line cut from A, so every commit lies on a measured line.
- Along both lines, the per-commit charges sum to the line's end minus its
  start, **in every section, on all four kernels**. The script checks that;
  it is not assumed.
- Every point assembles on every kernel.

It is the twenty-second of its family, after
`docs/reports/KERNEL-BYTES-SINCE-SQUASH-2026-11-28.md`, and is an edit of
none of them.

## The points

| | commit | what it is |
|---|---|---|
| **S** | `7befd0c6` | **the #415 squash**: `main` at *Elendilon -> Main (Kernel -660b, ...)*, the last time this fork's work landed |
| **A** | `82e81d2c` | **`main`** today: #434, *Give CGA window frames and standard buttons even edge weights*. 22 commits after S, eleven of which change a kernel input and eight of which move a resident byte (below) |
| **B** | `850d23a5` | **`elendilon-pr`** at this report: `elendilon` (`803451d4`), cut fresh from `main` at A (`04b2bf39`) and lived in for one round, with the fork-only guidance taken out |

The PR is **A..B**. S..A is `main`'s own work and is here so that "what
the PR saves" is read against today's `main` and not the last squash.

## Headline

**Against `main`, the PR saves 19 resident bytes on `kern_big`, `kern_emu`
and `kern_mega`, and leaves `kern_small` byte-identical. No rung moves on
any kernel.** All of it is `.text` in `kernel/driver.inc`: the Control
Panel's PCI Ethernet row is retired, because `ETHER.DRV` now finds the
RTL8139 itself (SPEC.md 72.25).

The round's real work is in two drivers, `HDD.DRV` and `ETHER.DRV`, which
are not kernel bytes.

| | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---:|---:|---:|---:|
| **S** the #415 squash, resident | 89,309 | 54,845 | 89,448 | 108,555 |
| **A** `main`, resident | 89,607 | 54,890 | 89,614 | 108,733 |
| **B** this PR, resident | **89,588** | **54,890** | **89,595** | **108,714** |
| **A − S, `main` since #415** | +298 | +45 | +166 | +178 |
| **B − A, this PR** | **−19** | **0** | **−19** | **−19** |
| `KERN_SIZE` S / A / B | 94,720 / 95,232 / **95,232** | 56,832 / 56,832 / **56,832** | 94,720 / 95,232 / **95,232** | 140,800 / 141,312 / **141,312** |
| `MEGA_RESIDENT` S / A / B | | | | 61,440 / 61,952 / **61,952** |
| spare of the budget at B | 5,632 | 7,168 | 5,632 | 6,144 (61,952 of 68,096) |

"Resident" is `.text` + `.bss` + `.cold` + `.vga` + `.lowbss` + `.vgabuf`,
the same sum as the last report. On `kern_mega` that sum includes `.cold`,
which rides above 1MB once the kernel has switched. Its conventional-memory
figure is `MEGA_RESIDENT`, the line the budget binds.

`make budget-check` passes on all four kernels at B with no branch grace:
- kern_big and kern_emu: 95,232 of 100,864.
- kern_small: 56,832 of 64,000.
- kern_mega: 61,952 of 68,096.

## `main` since #415 (S..A), for reference

None of this is the PR's. It is the base the PR is measured against.

| commit | what it is | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---|---:|---:|---:|---:|
| `492027cb` (#410) | Joystick: one game-port driver for every game (SPEC.md 137) | +59 (`.text` +29, `.bss` +20, `.cold` +10) | 0 | +2 (the driver is `%ifdef DRV_JOY`, which is not `kern_emu`) | +27 |
| `aa8551d8` (#413) | Olivetti PC1 50/60 Hz refresh rate (SPEC.md 31.10.5) | +1 | 0 | +1 | +1 |
| `143b09e7` (#417) | RTC: the later SixPakPlus's clocks (SPEC.md 37.90.1-2) | 0 | 0 | 0 | 0 |
| `08597e80` (#411) | **Desktop wallpaper** (SPEC.md 136) | +55 | 0 | +53 | +39 |
| `2c5195f5` (#420) | Wallpaper page preview (SPEC.md 136.7.2) | 0 | 0 | 0 | 0 |
| `7b1a6345` (#421) | **FAT16 free count kept across writes** (SPEC.md 18.4.10.1) | +95 (`.cold` +92) | 0 | 0 (`%ifndef KERN_EMU`: its rung had 96 bytes) | +92 |
| `88071364` (#423) | CGA light pen support | +47 (`.text` +63, `.cold` −16) | −13 | +67 | −24 |
| `8d2313f4` (#425) | Light and dark grey on CGA and Hercules | +56, **`KERN_SIZE` 94,720 -> 95,232** | +36 | +56, **`KERN_SIZE` +512** | +56, **`MEGA_RESIDENT` 61,440 -> 61,952**, `KERN_SIZE` +512 |
| `011ac397` (#426) | The 640×200 CGA desktop's foreground ink | +55 | +54 | +55 | +55 |
| `810cd44c` (#432) | Physical shape geometry in Paint, pie charts, CGA ball games | 0 | 0 | 0 | 0 |
| `82e81d2c` (#434) | Even edge weights for CGA window frames and buttons | −70 | −32 | −68 | −68 |
| **A − S** | | **+298** | **+45** | **+166** | **+178** |

## This PR (A..B), by concept

| concept | commit(s) | **`kern_big`** | **`kern_small`** | **`kern_emu`** | **`kern_mega`** |
|---|---|---:|---:|---:|---:|
| **`ETHER.DRV`: one driver, every card a backend** (SPEC.md 72.25): `PCIETHER.DRV` retired as a file, the kernel's PCI row loads `ETHER.DRV` | `a5215baf` | −3 (`.text`) | 0 | −3 | −3 |
| **The PCI Ethernet row retired** (SPEC.md 72.25): its `drv_tab` row, title, `drv_memk` word, class and string; `CFG_BOOT` still reads `SYSTEM.CFG` bit 11 as the Ethernet row's | `48550021` | **−16** (`.text`; `.boot2` −4, nothing resident) | 0 | −16 | −16 |
| `HDD.DRV`: IDENTIFY's cylinders past 1,024, typed C/H/S fields, Detect (SPEC.md 52.1.7, 52.13.5.1-2) | `a8d7c0e5`, `6a5a2c89` | 0 | 0 | 0 | 0 |
| `ETHER.DRV`'s `ETHDIAG=1` / `EL3NOSPLIT=1` knobs, the plan's close, the guide, the guidance | `b4e225e7`..`850d23a5` | 0 | 0 | 0 | 0 |
| **B − A, the PR** | | **−19** | **0** | **−19** | **−19** |

`kern_small` is untouched: it carries no Ethernet row (it loads no
drivers).

## The drivers, for scale

The round's bytes are in its two drivers, which are loaded on demand and
are not part of any kernel budget. Their own figures are in the commits:

- **`ETHER.DRV`** is 12,987 bytes on the floppy against 11,098 +
  10,867 = 21,965 for `ETHER.DRV` and `PCIETHER.DRV` at A: one copy of the
  TCP/IP stack where there were two, with two more card families (3Com
  3c503, 3c509/3c509B). Loaded, the backend slot holds the largest backend
  (1,728 bytes), about +650 bytes on an NE2000, accepted for the combined
  driver (`docs/plans/completed/ETHER-3COM-PLAN.md`, O2).
- **`HDD.DRV`**'s resident grows +68 bytes (3,212 -> 3,280 of the 3,584 its
  4KB claim allows) for the probe's banked geometry and `HSV_DETECT`;
  `HDDTOOL.DRV`, the page's image, +431 bytes of span, which crossed one
  `align 512` step (16,350 -> 16,862). `HD_ABI_VER` 7 -> 8.

## Where it lands

- **`KERN_SIZE` moved on one commit, and it is `main`'s.** #425 crossed
  94,720 -> 95,232 on `kern_big` and `kern_emu`, and `kern_mega`'s
  `MEGA_RESIDENT` 61,440 -> 61,952. The PR's 19 bytes cross nothing back:
  `kern_big` is 89,588 resident against a rung that `KERN_SIZE` reaches
  from below, and the spare stands at 5,632.
- **`kern_small` is byte-identical to `main`.** `main`'s +45 there is
  #425 and #426's CGA greys and ink, less #423 and #434.
- **No ABI flag day.** `PKG_FMT` stays 13 and `DRV_VER` 14: their
  fingerprints moved for a constant re-derived (`DRVM_CEIL_NET`, the
  RTL8139 now a backend of `ETHER.DRV`) and for nothing that a package
  built against A stops running on. `HD_ABI_VER` 8 is between `HDD.DRV`
  and `HDDTOOL.DRV`, which ship together.
