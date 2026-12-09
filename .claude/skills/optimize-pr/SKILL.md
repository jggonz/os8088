---
name: optimize-pr
description: Run an Elendilon-style size, memory and speed pass over one of our own pull requests (or a branch or the working tree) before it merges - measure what the change costs on every kernel and in every currency (resident bytes per section, the 64KB window, boot int 13h calls, package image+bss and runtime claims, the packed file in clusters, primitive calls, glyph cells, disk calls and cycles), find the places where the techniques from kernel size passes 1-24, kern_mega passes 1-3, driver passes 1-2, the apps passes and the PERFORMANCE.md speed work apply, check each candidate against the passes' refusal registers, apply the approved rows in measured batches with an equivalence proof per row, and record the figures in the PR. Use when the user asks to optimise, size-pass, shrink, speed up or "Elendilon" a PR, to take back the bytes a feature added, to get a kernel back under a rung or budget, or to make a new package, driver or paint path cheaper. For a PR from someone else's fork use review-fork-pr; for a stale PR that needs main merged first use refresh-stale-pr.
---

# Optimise a pull request the way the size passes did

Before starting, read the [shared runtime guide](../../../docs/AGENT-SKILLS.md)
for Claude Code and Codex tool mappings, workflow execution and session state.
Then read [TECHNIQUES.md](TECHNIQUES.md) (the catalogue: what to look for) and
[LESSONS.md](LESSONS.md) (what was already refused and which checks lie). Both
are distilled from Elendilon's pass records, which are cited throughout. Open
the record when a row matters.

The passes worked on a kernel and a package set that had already shipped. This
skill applies the same method one PR at a time, while the bytes are fresh and
the interfaces the PR adds are not yet frozen. Its rules come straight from the
passes:

- **No row grows anything, net.** A row is taken only if it is smaller in resident
  bytes on every kernel it reaches AND in the packages' total (image and packed
  file). Small package growth that buys resident bytes is fine, with both halves
  stated (ksp19 BRIEF 0.0).
- **Behaviour is byte-identical**, refusal paths included. A reworded message, a
  lowered limit, a new system-disk dependency or a changed picture is WANTS THE
  OWNER, never a row.
- **The speed rule.** Hot routines stay cycle-neutral or faster, with the count.
  Warm ones may cost under 1% of the named operation, with the figure. No row adds
  an `int 13h` call to any operation (TECHNIQUES.md Z).
- **The ABI `main` ships is frozen.** Interfaces the PR itself introduces may still
  change. Anything that would move a published one is recorded as WANTS AN ABI
  BREAK for the next flag day.
- **Assembled bytes, not estimates.** Estimates are allowed in the plan, labelled.
  Every taken row is measured.

The user is the owner. Decisions that are theirs go through `AskUserQuestion`:
functionality changes, ABI breaks, speed-for-bytes trades, budget or rung lines,
and anything a standing decline covers. Everything else you decide and record.

## 1. The target, and whether this is the right skill

The argument may be a PR number, a branch, or nothing (the current branch or
working tree). For a PR, read its state first:

```sh
gh pr view <N> --json number,title,state,isDraft,headRefName,headRepositoryOwner,baseRefName,mergeable,files
```

- A head owned by someone other than `jggonz` means a fork: use `review-fork-pr`,
  which has its own size lens.
- A base that `main` has moved far past should be refreshed first
  (`refresh-stale-pr`), or the measurement prices main's drift as the PR's.
- A merged or closed PR: stop and ask.

Then settle the scope, in one `AskUserQuestion` call unless the conversation has
already answered it:

1. **Currencies** (multi-select; default all that the diff reaches): resident
   kernel bytes, package/driver RAM and disk, kern_mega, speed (paint paths, disk,
   network).
2. **Aggressiveness**: (Recommended) the passes' default rules above; or
   "structural moves allowed", where moving code into modules, parts or the blob
   is in scope (each move still passes the on-demand test); or "measure and report
   only", with no edits.
3. **Push**: (Recommended) commit to the PR's branch and push when verified; or
   keep the commits local for review.

## 2. A worktree and two measured builds

Work in a worktree of the PR's head, never in the user's checkout (other sessions
write to it). Use short paths under `~/Repos/` (CLAUDE.local.md: `/tmp` has been
wiped, and AF_UNIX sockets die on long paths):

```sh
git fetch origin
git worktree list | grep <headRefName>      # already checked out somewhere? see below
git worktree add ~/Repos/os8088-opt<N> <headRefName>        # or: --detach ... origin/<headRefName>
BASE=$(git -C ~/Repos/os8088-opt<N> merge-base origin/main HEAD)
git worktree add --detach ~/Repos/os8088-opt<N>-base $BASE
```

If the branch is already checked out in another worktree, use that one only if it
is clean, idle and owned by this session. Otherwise take a `--detach` worktree at
`origin/<headRefName>` and push with `git push origin HEAD:<headRefName>`. Check
that the local branch is not ahead of origin before you build on origin's tip.

Build both trees fresh: `make -j2`, `make small`, `make emu`, `make mega`, plus the
PR's own on-demand targets. **Never seed a worktree with a copied `build/`**: make
skips C intermediates and links a mixed package. If MartyPC rows or timing are in
scope, stage MartyPC per worktree (copy main's `build/martypc`, then `make marty`).

Measure base and tip in absolutes. These figures are the PR's bill:

```sh
# every kernel, assembled, per section (resident = text+bss+cold+lowbss+vgabuf+vga, +mega)
python3 tools/kernsize.py --json
python3 tools/kernsize.py --json --build build/smallk --ico build/smallk -DKERN_SMALL
python3 tools/kernsize.py --json --build build/emuk   --ico build/emuk   -DKERN_BIG -DKERN_EMU
python3 tools/kernsize.py --json --build build/megak  --ico build/megak  -DKERN_BIG -DKERN_MEGA
python3 tools/kernsize.py --modules          # per-include attribution, when the kernel moved

# which routines the PR added or grew, with relaxation and parity, per kernel
python3 tools/os88rdiff.py kernel $BASE .
python3 tools/os88rdiff.py kernel $BASE . -D KERN_SMALL
python3 tools/os88rdiff.py kernel $BASE . -D KERN_BIG -D KERN_MEGA
python3 tools/os88rdiff.py apps/<pkg>/<pkg>.asm $BASE .      # a package

# packages and drivers: the build's os88pkg:/os88drv:/os88mod: lines (image, bss, file)
python3 tools/os88diskuse.py --save <scratch>/base.json      # on the base tree; --diff on the tip
python3 tools/os88pkgsize.py FULL.o88 SMALL.o88                 # an APP_SMALL arm (make smallapps)
python3 tools/incsize.py apps/<inc>.inc apps/<pkg>/<pkg>.asm     # what a shared include emits
```

kernsize's printed deltas are against the BLESSED baseline, not your base, so
read the `--json` absolutes. For speed, name the operation the PR touches and
take its Part 5 row in [PERFORMANCE.md](../../../PERFORMANCE.md). If there is no
row, count primitive calls, glyph cells and `int 13h` calls. Take one MartyPC
measurement only if a design decision depends on it
(`tools/os88hot.py time <scenario>` on each tree, then `tools/os88hot.py diff a b`),
and record it.

Write the bill into a scratch file (`<scratch>/bill.md`): for each kernel the
per-section base, tip, delta and `accrued X/512`; `KERN_SIZE` and any rung crossed;
`make budget-check` headroom; each package or driver's image, bss, file, runtime
claims and clusters per disk; and the operations and their cost. This is the brief
every later agent reads.

## 3. Map the diff to lenses

Split the diff by the currency each part spends, not by file count. Each lens
reads its sections of TECHNIQUES.md:

| the diff touches | lens | TECHNIQUES.md |
|---|---|---|
| `kernel/*.inc`, `kernel.asm` routines (new or grown per `os88rdiff`) | `kernel-bytes` | C, B, E, D, Z |
| new kernel features, boot code, `.cold`/`.ovl`/blob placement, modules (`.mod*`), API cells | `kernel-structure` | 0, K, A |
| `kernel/mega*.inc`, `%ifdef KERN_MEGA` arms, heap claims, movable regions, workers | `mega-heap` | M, H |
| `apps/`, `drivers/`, shared `apps/*.inc`, C packages, `.DRV` modules, assets and generators | `packages` | P, H, C3, C6, Z |
| anything that paints: `gfx_*`, `font_*`, `wm_*`, `W_PAINT` bodies, fullscreen loops | `speed-draw` | S1-S17, Z |
| disk, FAT, loader, network, serial, sound I/O loops | `speed-io` | S18-S24 |

A small PR (one lens, under ~300 changed lines of assembly) can be scanned inline.
Work through the lens's checklist yourself, with the same row format as below.
Otherwise run the scan workflow.

## 4. Scan: candidate rows, then an adversary per lens

```
Workflow({ scriptPath: "<repo>/.claude/skills/optimize-pr/workflows/scan.js",
           args: { wt: "<abs worktree>", base: "<merge-base sha>", pr: <N or 0>,
                   bill: "<abs path of bill.md>", reports: "<abs scratch dir>",
                   aggressiveness: "default" | "structural",
                   lenses: [ { key: "kernel-bytes", paths: "kernel/foo.inc kernel/bar.inc",
                               focus: "<the routines os88rdiff lists as new/grown, and anything specific>" },
                             ... ] } })
```

Each lens agent reads the code read-only and returns candidate ROWS. A row gives
the technique id, the exact place, the concrete change, the currency it pays in,
an estimated price per kernel or image/file (labelled est.), its speed effect and
hot tier, the proof it needs, and whether it needs the owner. Every row has
already been checked against the refusal registers (LESSONS.md section 1). A fresh
adversary per lens then tries to REFUTE each row: a register read after all, a
flag a caller tests, a refusal already on file, a jump that will relax, a parity
shift, a lifetime that overlaps. The workflow returns `confirmed`, `owner`
(sound, but the owner's call) and `refuted`.

Without the Workflow tool, follow docs/AGENT-SKILLS.md "Running a workflow
without the Workflow tool" over the same script.

## 5. The plan, for the owner

Present the rows as one table per currency, largest measured-or-estimated saving
first: id, technique, where, change, price (per kernel, or image/file/claim),
speed effect, proof. Put the decisions in a separate list:

- **WANTS THE OWNER**: functionality changes, speed-for-bytes trades with both
  figures, a module or part that changes when the disk is read, anything a standing
  decline covers.
- **WANTS AN ABI BREAK**: savings that need a published interface to move, with
  bytes and who it breaks. These go to `docs/plans/ABI-BREAK-LIST.md`, not into
  the PR.
- **DEFECTS FOUND**: real bugs the reading found. Each is fixed in its own commit
  with a regression check, whatever happens to the size rows.

Group the confirmed rows into batches by file and risk (eight or so rows a batch;
never two batches editing the same routine). Ask which to take. "Measure and report
only" stops here and posts the plan to the PR as a comment if the user wants it.

## 6. Apply, one batch at a time

```
Workflow({ scriptPath: "<repo>/.claude/skills/optimize-pr/workflows/apply.js",
           args: { wt, base, pr, bill, reports, attribution: "<session Co-Authored-By trailer>",
                   batches: [ { key: "b1", title: "diskw frames", rows: [ <confirmed rows> ],
                                extra: "<batch-specific gates and rows>" }, ... ] } })
```

Batches run sequentially in the one worktree. For each row the fixer applies the
change, rebuilds the kernels and images the row reaches, and re-reads the
ASSEMBLED figures (kernsize `--json`, `os88rdiff`, the `os88pkg:` line, the packed
file). It **reverts any row that did not shrink, grew anything else, relaxed a jump
or moved a hot routine to the wrong parity**. It proves equivalence (TECHNIQUES.md
and LESSONS.md section 3 say how: listing diff, every caller read, a unicorn or
host harness against the base bytes with a planted break, exhaustive small domains,
a pixel compare for paint paths). Then it runs the batch gate and commits only its
own paths:

```sh
make -j2 && make small && make emu && make mega        # the fast tier runs in make
python3 tools/stkbalance.py <touched files>           # base vs tip: no new unbalanced path
python3 tools/os88ovlchk.py                            # when code moved between sections
python3 tools/os88rdiff.py kernel $BASE . --hot-file <the hot list>   # parity held
python3 tools/checkdocs.py                             # after git add
```

Commit messages carry the bytes: `<area>: <what> - kern_big -N, small -M (optimize-pr)`.
Kernel-internal contract changes move SPEC.md in the same commit.

## 7. Verify once, at the end

This follows the CLAUDE.md testing schedule. During the batches, run host builds
and the fast tier only, and NAME the affected `tests/suite.py` rows. After the
last batch:

1. `python3 tools/kernsize.py --bless` (and `--bless --build build/smallk ...` for
   each variant that moved), so the baseline is blessed in the same PR as the
   change. Then `make budget-check`.
2. The deduplicated union of every named row, once:
   `python3 tools/os88test.py soak -k <row> -k <row> ...`. Include
   `buildmatrix` (run it ALONE: a concurrent make clobbers it), `hotpar`, and
   whichever of `lzbclust`, `appsmall`, `drvmem`, `moddrop`, `movable`, `pins`,
   `khpknobs` the rows reached. kern_mega rows run on Bochs, and the 286 path is
   named for 86Box. Re-run a failure alone, then at the base
   (`tools/os88bisect.py classify`) before blaming the batch.
3. `make test-full` once.
4. Every geometry (360 KB, 720 KB, 1.2 MB, 1.44 MB) when a file, layout or boot
   change moved clusters.
5. Sweep for orphans
   (`ps -axo pid,ppid,etime,%cpu,command | grep -E 'martypc_headless|qemu-system|86Box|os88test|os88soak'`)
   and stop only the ones this run started.

## 8. Record it in the PR

Add a "Size and speed pass" section to the PR body:

- One table per kernel: section, base, tip, delta, `KERN_SIZE` and accrued.
  kern_mega carries every section, `.mega` included, with `MEGA_RESIDENT` as the
  budget line. Then `make budget-check` headroom.
- Packages, drivers and modules: image, bss, packed file, runtime claims, and
  clusters per disk.
- Speed: each operation's cost before and after, labelled MEASURED, PREDICTED or
  MODELLED, with machine and emulator. Update the PERFORMANCE.md Part 5 row in the
  same PR when a paint path changed.
- Rows taken (one line each), rows refused with the reason, WANTS THE OWNER and
  WANTS AN ABI BREAK, defects found, and the rows and gates run with results.
- A paint-path change carries before/after captures per affected adapter showing
  identical pixels. Otherwise add `No visible change: size and speed pass,
  behaviour byte-identical`.

Push to the PR's own branch only if the user chose that in step 1, and never
merge. Remove the worktrees when the PR is done with them.
