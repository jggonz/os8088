# Lessons from the size and speed passes

Read this before proposing a row (section 1), before measuring (section 2) and
before trusting a green gate (section 3). Every item below fired on a real
pass. The record that holds it is named so you can read the whole argument.

## 1. Already decided: do not re-derive these

"A refused item is not re-proposed unless its reason no longer holds, and then
the note says what changed" (every brief since ksp12). The registers are
[LAST-DROP-BYTES §7](../../../docs/plans/LAST-DROP-BYTES.md) ("Priced and not
taken"), [LAST-DROP-PERF](../../../docs/plans/LAST-DROP-PERF.md),
[KERNEL-BYTE-QUEUE](../../../docs/plans/KERNEL-BYTE-QUEUE.md),
[ABI-BREAK-LIST](../../../docs/plans/ABI-BREAK-LIST.md), and the REFUSED and
DEFERRED sections of the newest `docs/plans/completed/{ksp,msp,dsp}*/` notes and
`HANDOFF-KERNEL-SIZE-P*.md` records for the files your PR touches. Grep them for
the symbol before you price it.

**The owner's standing declines** (each needs the owner, not a better argument):
- `kent_di`/KENT on the damage-repaint path (`wm_draw_win`, `wm_chrome_clip`,
  `wm_covered` ...), priced per window. Built, measured, backed out.
- A 14th kern_big blob sector ("We are increasing 'time before the user sees
  anything' a bit much").
- Any change that makes a feature need the system disk where it did not before:
  the Standard File dialog, Cut/Copy/Paste, the About box, shortcut open, `.LNK`
  through CTRL.DRV.
- Moving a package-callable file operation into a module.
- `KHP_MONORECT` on kern_big (windowed games' fills got slower).
- Dropping LZB from the kernel; reordering SOUND.DRV's keep runs; the defensive
  `cld`s; five-byte rare cells (superseded by the door).
- A near door in every module on kern_mega ("no - at that rate the disk is worth
  more").
- Raising a budget or locked line (`KERN_SMALL_HEAP_SEG`: "take the bytes back,
  do not move the line").

**Measured and refused (the canonical shapes):**
- `wm_lk` + `fpg_arm` as one body: seven identical instructions whose jump
  targets ARE the semantics (a recursive `gfx_lock`). This is the canonical
  duplicate-scanner false positive.
- Grey fill + pattern fill as one function: +33% on VGA, reverted. The refusal is
  written above `gfx_fill_gray`.
- `drv_load_row` = `mod_need`: refused on its increment. `mov cl, 10` silently
  rewrites a heap owner tag and assembles cleanly.
- The `font_run` unroll (-4.74% for +267 bytes and a rung), the blit decoder's
  hybrid path for flat art, CLEAR SKIES' narrow fill (a proportional saving
  against a fixed cost) and angular skip (it changed the picture, and four gates
  reported it clean), the vector `gfx_fill` (~4%), and removing far calls (1-5.5%
  of the worst case: "the graphics layer's cost is not the boundary").
- Per-track floppy batching: predicted 9x, measured 13-15% SLOWER on the 5150.
  It was the AL bug. Two emulators agreeing is evidence, not proof.
- Package pop ladders under 6 pops, `OS88UI_CREL`, string tokenising, merging
  lazy parts, the CP437 box glyphs generated at launch, a table-indexed module
  thunk, an ES-swap `OSAPI_FILE_FIND` helper. Each grew the packed file or lost
  at most sites. See the ledger in `docs/plans/HANDOFF-APPS-SHARED.md` and the
  dsp records.
- `inst_icobuf` as `dsk_ico` (-64 every kernel): unsafe while a worker's dock
  repaint can meet a mount's staging window.
- `.cold` data of any kind ("a rule with zero exceptions is not one to bend
  inside a size pass").
- The NET.DRV cable transport rewrite (~77 file bytes): it made `doscable`
  intermittent and was reverted. Timing-sensitive transports need a harness with
  real timing and a sampled row (n >= 6).

**Refusals worth re-reading when the reason changed:** msp2 refused the
kern_mega init tail under "a conventional byte is worth more"; msp3 re-read it
under "RAM is RAM" and took -1,688 at zero mechanism cost. The E8 filter was
refused on load time, then built when disk became the binding constraint. Old
"factoring grows the file" readings predate the filter.

## 2. Measuring

- **Quote ASSEMBLED bytes, never estimates.** Estimates go only in DEFERRED rows,
  labelled. Pass 1's worst outcome was a predicted cost shipped unmeasured that
  turned out double and was reverted after release.
- **kernsize's printed deltas are against the BLESSED baseline**, not your base.
  Use `--json` absolutes for base and tip. Never bless during the work: the
  coordinator blesses once, at the close.
- **kernsize is a report and exits 0 even when it measured nothing.** It once
  reported figures for a tree that did not assemble. Use `--strict` where it gates.
- **kernsize's `boot2` figure is not the blob guard's `BOOT2_SIZE`.** An agent
  lost a build to that reading.
- **Build-number noise.** Every commit moves three bytes of `.text`. Compare at
  one commit, or compare section SIZES (`os88rdiff` shadows the build number).
- **One deterministic emulator run is one sample of the timing, not three.**
  MartyPC's Hercules wait-state phase moves ±2.5% with layout alone. A smaller
  kernel once moved a bench buffer off a 64 KB page and read +64%.
- **Price a term by ADDING it, never by NOPing its call** ("a NOPed call takes its
  consequences with it": 17.50 ms removing against 8.47 ms adding).
- **A count is not a timer.** Multiply by Part 2 and say that you did. A counter on
  `font_char` alone read 58 cells/s where the truth was 2,567.
- **A count without a location misattributes.** A 42 px "text flash" was the mouse
  pointer's bbox.
- **The estimate was 2.9x optimistic because it counted clocks and not BYTES.** On
  an 8088 the fetch floor rules.
- **Re-derive a trade after the thing it trades against has moved.** ArtfulType's
  scroll threshold was costed against a 122 ms line that had become 30 ms.
- **`.mega`'s sum is not its persisting size.** Quote `MEGA_SIZE`, not the section
  with its init tail.
- **Packed file deltas are not additive** (LZ4's context shifts). Leave-one-out
  each hunk and report the measured total.
- **A saving inside a pad is zero RAM.** Say whether it fell into an `align 512`
  pad or moved a claim's granule.

## 3. Checks that pass for the wrong reason

Pass 2 found fourteen of these and pass 3 six, several in the pass's own
instruments. "The defence that worked, every time, was to break the thing on
purpose and confirm the gate noticed. Do it for every gate you write, and write
down that you did."

- A gate script tested `tee`'s exit status. Never pipe a gate: `$?` after a
  pipeline is the last stage's.
- A duplicate scanner printed `regions: []` from a misparsed header. An empty
  answer is indistinguishable from a clean result.
- `%if SKB_DSK != DSK_WIN_BYTES` compared a symbol with itself.
- `ovlchk`'s return-kind rule was blind to 135 of 140 ladder routines.
- A gate can be green by luck of parity: `os88rom.py` hashed an empty span that
  word round-up covered only while a label was odd. "A size pass is what moves
  odd labels, so it is the pass that finds these."
- **There is no dead-routine gate.** `t_asmrules`, `ovlchk` and `stkbalance` do
  not report a whole unreached body. When you delete one, grep `kernel/ drivers/
  apps/ tests/ boot/ tools/` and say in the commit which you searched.
  `ct_cw_gfx_pen_cf` looked dead from `kernel/`, but `apps/os88ui.inc` calls it.
- **"It assembled" is not equivalence.** A reference walk misses fall-through
  entries: verify every moved entry by READING.
- A row that pattern-matches an instruction (`dirwsize` matched `div cx`) fails
  when you rewrite the arithmetic. Teach it the new spelling AND re-break it.
- A guard that only runs on a build you are not shipping is not a guard.
- **A batch is not gated until a machine has started.** One converted ladder site
  of 141 put the splash's first tick on a jump into sectors not yet delivered: a
  kernel that booted on no adapter, with make, the fast tier, stkbalance, ovlchk,
  t_asmrules and checkdocs all green. Only `make test-full` saw it.

## 4. Layout and toolchain traps

- **NASM never shrinks a jump it once made long, and an edit relaxes other jumps.**
  Inlining measured +3/+6/+9. Read `os88rdiff`'s `relaxed` column after every edit.
- **A layout-dependent failure looks exactly like an integration bug** (every
  branch green, merge red). The cheapest discriminator is a one-line padding build
  (same code, different heap floor). Pass 9 found a latent 64 KB DMA-page bug that
  way.
- A `section` directive already inside a body's span re-sections whatever follows.
  Bracket moves to the FIRST section directive in the span, not the next label.
  Moving code re-parents NASM locals.
- `MARK n` expands to `call mark_here`, so a textual call scan is blind to it.
- A shared include edit moves every includer's numbers. Build them all; one
  includer's -25 did not assemble in another.
- Gate a two-shape file INSIDE the file, not around its `%include`, or
  `kernsize --modules` breaks.
- `stkbalance` cannot evaluate `%ifdef`, learns entries from jumps, and treats an
  `%error` text naming a routine as a reason to walk it. Its `STKBALANCE-OK` pragma
  matches as a SUBSTRING of any comment, so never write it out in prose.
- `tests/megaseg.txt` and other shared allowances do not add across branches
  (+6, +3, +6 read +15 by text and +9 by the gate). Set them from the gate's own
  reading after the merge.
- On kern_mega, every knob pair must still fit the blob (BOOTMARK x MEGADIAG), and
  `buildmatrix` does not assemble every pair. Check the pairs you touch.
- A CF-only contract can be broken by a saved byte at a shared tail: an `add sp, 2`
  after the refusal's `stc` made every SEG_AIM and SEG_LOW refusal answer CF = 0.
  Check that the answer flag survives every byte you save at a tail.

## 5. Process traps (multi-agent work)

- Put the BASE COMMIT and its figures in every brief, and have each agent
  reproduce the base to the byte first. Worktrees silently started at the last
  squash in two passes, and `isolation: worktree` agents can start on a stale
  `origin/main`. Cut worktrees yourself (`git worktree add -b <branch>
  ~/Repos/os8088-<name> <base>`), never under `.claude/` or `/tmp`.
- **Never `git stash`**: it is one stack for every worktree. Give each agent a
  private scratch directory and its own scratch file names.
- `make` in a tree is single-tenant: one build at a time, `make -j2` on a shared
  box, never `pkill -f make`. Do not edit `kernel/` while a soak runs in that
  checkout ("the map describes a DIFFERENT kernel").
- Name a routine in exactly one owner's row. Two agents editing the same lines is
  "the one thing that costs the coordinator a day". Name cross-agent register
  contracts to both agents.
- Agents write their note AS THEY DECIDE and commit with each batch. Container
  restarts lost a pass's whole "not taken" list once.
- The final message is ONE message (branch tip, deltas on every kernel, owner and
  ABI items, rows, blockers). Agents flooding row by row cost a pass its
  coordinator's context.
- A second wave on what the first wave freed paid as much as any first-wave agent.
  Start a cross-file sweep from the merged tip, with every note's CROSS-FILE
  section as its brief.
- `docs/INDEX.md` conflicts at every merge. `git add` the new note first, then
  `python3 tools/os88index.py`, then `--check`, then commit. `checkdocs` reads
  tracked files only.
- **Defects are the dividend.** Every pass found real bugs by reading code for
  bytes (a 16-bit wrap in the loader's fence, an unreachable DMA staging path, a
  driver storing BACKWARDS with DF set). Fix each in its own commit with a
  regression row and a positive control, and state its bytes inside the saving
  rather than absorbing them.
