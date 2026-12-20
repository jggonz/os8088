# Kernel bytes since the #457 squash, by concept — the Regulus Run round of 2026-12-20

**A measurement, not a description.** Taken 2026-12-20 on a four-core cloud
container: `nasm` 2.16.01, Python 3.13. Every figure comes from
`tools/kernsize.py --json --strict`, which RE-ASSEMBLES the kernel rather
than reading a build. Every point named below was measured in a clean tree
of its own:

- `git archive` of that commit's `kernel/`, `boot/`, `apps/`, `drivers/`,
  `tools/`, `fonts/`, `kerndos/`, `dostools/` and `Makefile`.
- That commit's `apps/stiklib.asm`, assembled into the `stiklib.bin` that
  `deskmod.inc` includes.
- That commit's `tools/cpwdat.py`, building the `cpwdat.bin` the wide
  Control Panel includes (SPEC.md 135), on every kernel but `kern_small`.
- That commit's own `kernsize`, measuring **`kern_big`, `kern_small`,
  `kern_emu` and `kern_mega`**.

`associco.inc`, `buildnum.inc` and `ksig.inc` are held at B's in every tree,
each kernel's own. The build number is the commit count (SPEC.md 14.2), so a
figure here never moves because a commit was counted.

The method was checked against B's real builds: the clean tree at B gives
every field of `kernsize --json` (each section, `KERN_SIZE`,
`MEGA_RESIDENT`, `.mega`) identical to `kernsize` on B's `make`,
`make small`, `make emu` and `make mega` trees, on all four kernels.

S is not the last report's B. That report measured `elendilon-pr` at
`98e6cd6d` against `main` at #456; the #457 squash took the PR round's last
fixes with it, and S is 26 bytes above that B on `kern_big` (90,089 against
90,063). This report did not resolve which commits those bytes are; every
figure below starts at S.

**Coverage.**
- 94 points: every commit since the squash that changes a kernel input,
  plus each parent, plus S, A and B. That covers `main`'s line (S..A), this
  round's first-parent line (A..B), the second-parent line of every merge on
  it that moves a kernel input, and the original commits of `e04e3711`, the
  squash that carried `elendilon`'s post-#457 work onto `main` at A
  (`9453c3e4..aaeca778`).
- Kernel inputs are: `kernel/`, `boot/`, `apps/stiklib.asm`, the SDK
  `apps/os88*.inc` files, `drivers/thmpal/`, `tools/cpwdat.py`,
  `drivers/catalog.toml`, `fonts/` and `tools/os88mini.py`.
- Along every line, the per-commit charges sum to the line's end minus its
  start, **in every section, on all four kernels**. The by-concept table
  below sums to B − A exactly. That was checked, not assumed.
- Every point assembles on every kernel.

It is the twenty-fourth of its family, after
`docs/reports/KERNEL-BYTES-SINCE-SQUASH-2026-12-07.md`, and is an edit of
none of them.

## The points

| | commit | what it is |
|---|---|---|
| **S** | `309fbc47` | **the #457 squash**: `main` at *Elendilon -> Main (MCGA Support, VESA Completeness, ...)*, the last time this fork's work landed |
| **A** | `20af069e` | **`main`** today: #506, *Music Wire • A Wire app with its own player*. 45 commits after S, 11 of which change a kernel input (below). This round's branch is cut here |
| **B** | `cb652b04` | `elendilon` at *PC1MOUSE.DRV: drive the Amstrad PC1512/PC1640 mouse too*: 1,798 commits on A, Regulus Run's ~1,140 among them |

The PR is **A..B**. S..A is `main`'s own work and is here so that "what the
PR costs" is read against today's `main` and not the last squash.

## On kern_mega, RAM is RAM

**`kern_mega` is a protected-mode OS, and every figure for it here counts
EVERY section a byte is kept in: `.text`, `.bss`, `.lowbss`, `.cold` and
`.mega`** (the owner, 2026-12-07; CLAUDE.md's hard rules). This round
happens to move no `.mega` byte, so its "every section" and resident
figures differ only by the `.mega` they both carry. `MEGA_RESIDENT` is
still the line the budget binds and is given beside them.

## Headline

**Against `main`, the PR spends 245 resident bytes on `kern_big`, 243 on
`kern_emu` and 237 of RAM on `kern_mega`, and saves 20 on `kern_small`.
`kern_big` and `kern_emu` cross UP one `KERN_SIZE` rung (to 95,744);
`kern_small` and `kern_mega` cross none, and `MEGA_RESIDENT` stays at
61,952.**

- **What `kern_big` buys**: `OSAPI_FS_FEED`, the loading bar a package can
  feed (+134, the one kernel change Regulus Run asked for by name, REGULUS-SPEC
  7.6.10); the full-screen API's mode 0Dh page flips and no-wait flips with a
  lone Hercules' hidden page, which Regulus's renderers stand on (+32, +23);
  Bounce Bonanza's kernel prep (+38); `OSAPI_WM_DISPLAY`'s colour-seam answer
  (+8); and the Amstrad PC1512/PC1640 mouse's resident share (+10).
- **The rung up is not the byte that crossed it.** `kern_big`'s `KERN_SIZE`
  went DOWN a rung on `main` (`dff76b0d`, *native SVGA bank-switching*, −2
  resident bytes sat on the edge) and back up at the first commit of this
  round that spent anything (`e04e3711`, +46). Measured from S, the squash
  this fork last landed at, `kern_big` is 246 bytes larger and on the same
  rung. Per CLAUDE.md's banner: bytes, not rungs.
- **`kern_small` is 20 bytes smaller.** It carries neither `OSAPI_FS_FEED`
  (`FPG_FEEDS`, kern_big/emu/mega only) nor the mode 0Dh arm, and taking Mode
  X's page arm off it - a mode none of its caps rows offers - saved 27 bytes
  more than the no-wait flip cost it (+9).

| | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---:|---:|---:|---:|
| **S** the #457 squash, resident (without `.mega`) | 90,089 | 54,989 | 90,096 | 106,425 |
| **A** `main`, resident | 90,090 | 54,962 | 90,097 | 106,426 |
| **B** this PR, resident | **90,335** | **54,942** | **90,340** | **106,663** |
| **A − S, `main` since #457** | +1 | −27 | +1 | +1 |
| **B − A, this PR** | **+245** | **−20** | **+243** | **+237** |
| **`kern_mega` in every section** (resident + `.mega`), S / A / B | | | | 129,565 / 129,578 / **129,815** |
| **B − A, every section** | **+245** | **−20** | **+243** | **+237** |
| B − A by section | `.text` +143, `.cold` +74, `.vga` +28 | `.text` −18, `.cold` −2 | `.text` +141, `.cold` +74, `.vga` +28 | `.text` +169, `.cold` +68 |
| `KERN_SIZE` S / A / B | 95,744 / 95,232 / **95,744** | 56,832 / 56,832 / **56,832** | 95,232 / 95,232 / **95,744** | 137,216 / 137,216 / **137,216** |
| `MEGA_RESIDENT` S / A / B | | | | 61,952 / 61,952 / **61,952** |
| `.mega` S / A / B (above 1MB) | | | | 23,140 / 23,152 / **23,152** |
| spare of the budget at B | 5,120 | 7,168 | 5,120 | 6,144 (61,952 of 68,096) |

"Resident" is `.text` + `.bss` + `.cold` + `.vga` + `.lowbss` + `.vgabuf`,
the same sum as the last report, and it is the measure for `kern_big`,
`kern_small` and `kern_emu`. **For `kern_mega` the measure is "every
section"**, that sum plus `.mega`. Its conventional-memory figure is
`MEGA_RESIDENT`, the line the budget binds. `kern_mega`'s `KERN_SIZE` is a
boot-time transient there.

`make budget-check` passes on all four kernels at B with no branch grace:
- kern_big and kern_emu: 95,744 of 100,864.
- kern_small: 56,832 of 64,000.
- kern_mega: 61,952 of 68,096.

## `main` since #457 (S..A), for reference

None of this is the PR's. It is the base the PR is measured against. The
eleven commits that change a kernel input, against each one's parent:

| commit | what it is | `kern_big` | `kern_small` | `kern_emu` | `kern_mega` |
|---|---|---:|---:|---:|---:|
| `dff76b0d` (#461) | VESA: native SVGA bank-switching without VBE (SPEC.md 120.28) | −2 (`.text`); `KERN_SIZE` −512 | −10 | −2 | −2 resident; **`.mega` +12** |
| `46c1df95` (#490) | SOUND.DRV remembers the mixer's levels (SPEC.md 34.15.2): drv_cfg's `SL` key | +3 (`.text` −20, `.bss` +20, `.cold` +3) | −17 | +3 | +3 |
| `f359e386` (#463), `20b15dab` (#475), `93dbcc5c` (#479), `14c54270` (#480), `6918773d` (#487), `449817b5` (#491), `9936426c` (#464), `23ce0495` (#505), `20af069e` (#506) | RobotChess, The Wire's shortcut, 386+ means every 386, screen savers, the Backup page, WIN16's WordPerfect, Music Wire: SDK constants and modules, no kernel byte | 0 | 0 | 0 | 0 |
| **A − S** | | **+1** | **−27** | **+1** | **+13** in every section (+1 without `.mega`) |

## This PR (A..B), by concept

Six commits move a kernel byte. Each merge on the first-parent line that
moves one carries exactly one such commit on its second-parent line, and
moves exactly what that commit does; `e04e3711`'s +46 is its two original
commits on the old `elendilon` line.

| concept | commit(s) | **`kern_big`** | **`kern_small`** | **`kern_emu`** | **`kern_mega`** |
|---|---|---:|---:|---:|---:|
| **`OSAPI_FS_FEED`**: a package feeds its own `OSAPI_FS_OP` progress between phases, and `OSAPI_DECOMP` reports every 4,096 source bytes (SPEC.md 12.8.12; REGULUS-SPEC 7.6.10 estimated ~80 `.text` / ~35 `.cold`) | `ec8eedfc`, in by `214a8801` | **+134** (`.text` +58, `.cold` +76) | 0 | +134 | +135 (`.text` +62, `.cold` +73) |
| **Bounce Bonanza's kernel prep**: `OSAPI_DECOMP`'s preset dictionary (SPEC.md 20.13.3), `KHP_FSXSOLO` (53.2.4) | `94308952`, in by `e04e3711` | +38 (`.text` +40, `.cold` −2); `KERN_SIZE` +512 | −2 (`.cold`) | +38; `KERN_SIZE` +512 | +35 (`.text` +40, `.cold` −5) |
| **`OSAPI_FSX_PAGE` flips mode 0Dh**, and the EGA is offered it (SPEC.md 53.4, 53.10); Mode X's arm off kern_small | `cd0533c3`, in by `58321497` | +32 (`.text` +6, `.vga` +26) | **−27** (`.text`) | +32 | +26 (`.text`) |
| **Flips without a wait** (`FSXP_NOW`) and `FSXC_PAGE1`, a lone Hercules' hidden page (SPEC.md 53.10.1-2) | `0192873a`, in by `800e0749` | +23 (`.text` +21, `.vga` +2) | +9 | +23 | +23 |
| **PC1MOUSE.DRV** drives the Amstrad PC1512/PC1640 mouse too (SPEC.md 9.15.1): the kernel's share | `cb652b04` | +10 | 0 | +10 | +12 |
| **`OSAPI_WM_DISPLAY`**: CF = 1 when a colour display is spanned too (SPEC.md 39.16.4.4) | `068e31cd`, in by `e04e3711` | +8 | 0 | +6 | +6 |
| **B − A, the PR** | | **+245** | **−20** | **+243** | **+237** |

The first four rows are Regulus Run's: `OSAPI_FS_FEED` is its loading bar
(REGULUS-SPEC 7.6.10, approved by the owner on the condition that it land
near its estimate - it landed at 134 against ~115), and the two
`OSAPI_FSX_PAGE` changes are what its EGA, VGA and Hercules renderers draw
through. Bounce Bonanza's row is not Regulus's: it is a game still on its
own branch, whose system half came in with `e04e3711` so that `elendilon`'s
disks run it. Together the game's kernel share is **+189 bytes on
`kern_big`** (+134, +32, +23), −18 on `kern_small` and +184 on `kern_mega`.

Nothing else in the round moves a kernel byte. The game itself is a package
(`REGULUS.O88` and its parts on its own 360KB disk, REGULUS-SPEC 10). The
round's size passes (`61d8c493`, `1a70acea`, `614e465f`, `806469a9` and the
Control Panel commits after them) are in `CTRL.DRV`, `CPWIDE.DRV`,
`VESA.DRV` and `SAVER.DRV`, modules read when they are asked for. The
Setup disk's `CTRL.DRV` (`d8e5d5b2`) is a module too. The DOS, Sheet, Paint
and Browser work in `e04e3711` is in packages.

## Where it lands

- **`kern_big` is one rung up on `main` and on the rung it had at S;
  `kern_emu`, which stood a rung lower than `kern_big` at S, is one rung up
  on both.** `kern_big` is 90,335 resident against the 95,744
  `KERN_SIZE` it had at S. The spare is 5,120, against 5,632 on `main`. The
  rung `main` dropped was 2 bytes of SVGA work on its edge, and the 46
  bytes of `e04e3711` that took it back are charged to whoever stood there
  (CLAUDE.md, *Rungs are temporary*); the round's 245 are the cost.
- **`kern_mega` spends 237 bytes of RAM, all conventional.** `.text` +169,
  `.cold` +68, `.mega` unchanged at 23,152. `MEGA_RESIDENT` is 61,952 at S,
  A and B.
- **`kern_small` is 20 bytes smaller than `main`** and its `KERN_SIZE` is
  unchanged at 56,832.
- **No ABI flag day.** `PKG_FMT` stays 13, `DRV_VER` 14, `VX_ABI_VER` 9
  (`main`'s), `HD_ABI_VER` 9 and `XM_ABI_VER` 2 at S, A and B. Their
  fingerprints moved for constants appended (`OSAPI_FS_FEED`, `FSXP_NOW`,
  `FSXC_PAGE1`, the preset dictionary's DI) and
  nothing a package built against A stops running on.
