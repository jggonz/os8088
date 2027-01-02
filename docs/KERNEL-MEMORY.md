# The kernel's memory

**This document is maintained.** It is the standing account of what the
os8088 kernel spends RAM on and why, and it is updated in the same commit as
any change that moves a number in it. SPEC.md §2 is the binding contract for
the addresses; this is the reasoning behind them, and the place the guards in
`kernel/kernel.asm` send you when one fires.

The numbers come from `tools/kernsize.py`, which `make` runs on every build.
The section sizes, the rungs, the ladder, the per-module table and the theme
table are all GENERATED; `tools/kernsize.py --bless` rewrites them into this
file. Everything else here is prose, and prose goes stale: **run the tool
before quoting a figure from this page.** The figures written into the prose
below were read off the tool at the last bless.

---

## The rules — THREE sentences, THREE quantities (and kern_mega's own)

The CGA desktop defaults (§11.95 and §30.5) keep one inset word per
window so paint, hit testing and damage can read the live geometry while
the system disk is out. Against `82e81d2c5`, big adds 126 bytes of
`.text`, nine of `.cold` and 24 of window records. Small adds 142, one
and 12 bytes respectively. The resident footprints remain 95,232 bytes on
big and emu, 56,832 on small and 61,952 on mega. Initial dock selection
runs in the transient boot overlay before any windows exist. Live window
refitting on a settings change stays in the Control Panel.

NEC XT-family recognition (§60.1) adds 16 bytes to the temporary boot
overlay. Against `82e81d2c5`, `kernsize.py --json -DKERN_BIG` gives
2,082 → 2,098 overlay bytes and the same 95,232 resident bytes. The
capability uses a spare bit in the existing CPU feature byte.

The CGA window and standard button side strokes (§11.95.3 and §13.8)
share a resident four-strip painter. The displayed window owns an extra
column outside the snapped client, so drag damage and clipping need the
same geometry while the system disk is out. The button painter keeps one
word of scratch under the graphics lock. Against `79f0ab835`, the measured
allocation holds at 95,232 bytes on big and emu, 56,832 on small and
61,952 resident after the protected-mode switch on mega.

The optional CGA light pen (§9.17) occupies one 512-byte driver claim when
enabled and uses the existing driver task stack. Merged with main
`7b1a6345d` and its review fixes, `tools/os88rdiff.py kernel` measured
+63 `.text` and +54 `.cold` on kern_big and kern_emu, which crossed both
rungs (main had 81 and 96 bytes left). Kernel size pass 23
(`docs/plans/completed/ksp23/`) took 70 back on kern_big and 50 on kern_emu,
so both stay at `KERN_SIZE` 94,720, with 34 and 29 bytes left. kern_mega
carries no pen row (§9.17) and stays at 61,440 resident after the switch.
The pen is absent from kern_small.

The optional InPort bus mouse (§9.18) is a driver row on kern_big and
kern_mega and a 1KB claim when loaded, with no worker. Against main
`038f20240` `.text` grew 39 bytes on both: the row, its name, and the SS half
of `osapi_mouse_feed`'s stack switch, which kern_emu takes as well. No rung
moved. kern_small has neither.

The mode-6 desktop ink (§39.6) adds 54 bytes to resident text on each
kernel. The hardware setter must be available after fullscreen programs
return. Its chooser and colour names live in the on-demand Control Panel.
Against `7b1a6345d`, `tools/kernsize.py --json` measured one additional
settings byte in big and mega BSS. Their temporary `.boot3` grew by 48
and 32 bytes respectively. Big holds at 94,720 resident bytes and small
at 56,832. Mega's image had one byte left in its rung, so its resident
footprint steps from 61,440 to 61,952 bytes against its 68,096-byte budget.

PC1 refresh selection (SPEC.md 31.10.5) adds one staged byte to `drv_cfg`
on the big/emu/mega builds. Its executable code is shared source expanded in
the temporary boot overlay and on-demand `CTRL.DRV`; no resident driver,
interrupt hook or heap claim is introduced. Against main 34a011f7, measured
with `tools/kernsize.py --json -DKERN_BIG`, `.bss` grows from 4,950 to 4,951
bytes, `.boot3` from 7,968 to 8,096, and `.text`/`.cold` are unchanged. The
rounded resident footprint remains 94,720 bytes. `.boot3` then has 50 bytes
left before the blob's lift grows a step (178 before). The exact four-kernel
budgets pass; the 128 KB small kernel has no new settings byte.

| | rule | guard |
|---|---|---|
| 1 | **`kern_big` fully RESIDES in 100KB** once it is at the desktop | guard 1, `KERN_BUDGET` = 100,864, plus `tests/kernresident.py` |
| 2 | **`kern_small` fully RESIDES in 64KB** once it is at the desktop, **and its 128KB machine's heap stays 70.5KB** (`HEAP_SEG` <= 0x0E60, LOCKED - the owner, 2026-11-15) | guard 1, `KERN_BUDGET` = 64,000, plus `tests/small128.py`'s no-pinned-claim check (the keyboard mouse's 512 excepted, and charged); guard 1b, `KERN_SMALL_HEAP_SEG`, with **no** branch grace |
| 3 | **BOTH BOOT on 128KB** | guard 5, `MIN_RAM_KB` = 128, plus `tests/small128.py` and `tests/kernresident.py` on the 128KB machine |
| 4 | **`kern_mega` RESIDES in 68KB of CONVENTIONAL memory** once it has switched, and **BOOTS on a 1MB machine's 640KB** | guard 1's mega arm, `KERN_BUDGET` = 68,096 against `MEGA_RESIDENT`; guard 5's mega arm, `MEGA_BOOT_KB` = 640 |

**A budget is met EXACTLY at an upstream merge or a release, and branch work
may run up to 2KB over it.** Features land whole and are size-passed after, so
`KERN_GRACE` (2,048) lets any budgeted kernel sit over its budget on a feature or
integration branch: `make` still assembles, and `kernsize` prints the
footprint line as `*** N OVER, inside the 2,048 branch grace ***`. Past the
grace guard 1 refuses to assemble. **`make budget-check` is where the grace
ends** — it runs `tools/kernsize.py --release` on all four budgeted kernels
(kern_big, kern_small, kern_emu on kern_big's figure, kern_mega on its own) and
fails on a single byte over; the release skill and docs/UPSTREAM.md run it.
Over budget at that point is a size pass or a conversation with the owner and
a rework of the budgets — never a quiet raise, and never a build fix.

The two resident figures were set on 2026-10-11, when the size passes had
taken both kernels far under the old ones: kern_big from a 128KB target to
97,792 bytes and kern_small from an "impossible" 64KB target to 62,976. They
are there so those gains do not quietly regress. How the previous figures
(129,536 and 107,520) got where they were, thirty-five moves of them, is
docs/history/KERN-BUDGET-LEDGER.md.

**Booting on a machine and residing in one are different questions.** Guard 5
asks whether stage 1 can put its 512-byte sector and its 2,048-byte stack at
the top of that machine and still read the kernel **and the stage-2 blob** in
underneath (`BLOB_SEG_AT*16 + BOOT2_PAD <= MIN_RAM_KB*1024 - BOOT_SECT -
BOOT_STACK`: the blob's own end, which is the heap floor PLUS the blob's
lift - the guard read `KERNEL_SEG*16 + KERN_SIZE + BOOT2_PAD` and missed the
lift's 1,536 bytes on every ROM_COLD kernel until BOOT3-PLAN wave 0, SPEC.md
§2.9.15.3) — a *reach* at one instant of boot. Rules 1 and 2 ask
what is still occupied once the desktop is up: every non-purgeable byte, **no
drivers loaded, no XMS, on VGA** (the adapter that does not drop a rung of its
own, so the rule is stated against the configuration that costs the most).
Rule 3 stays even with the kernels far under 128KB because the boot is where
128KB machines broke: the overlays and the boot order have stopped a 128KB
boot at a resident size of 110KB, which no resident figure can see. So it is
asserted by booting, not only by guard 5's arithmetic.

**kern_mega is rule 4: a budget of its own, on a different quantity.** It was
a knob build until kern_mega size pass 1, so nothing bound it but guard 2;
the owner then made it *"a normal build with its own budget"*
(docs/plans/completed/msp1/megabudget.md) - a step towards a general release,
which came on 2026-11-07: the release zip now requires its disks
(docs/plans/MEGA-RELEASE-PLAN.md 8 and 9), though `all` does not build them. What it is held
to is **`MEGA_RESIDENT`**: `KERN_SIZE` less the `.cold` and `.mega` rungs,
which are copied above 1MB at the switch and handed to the heap, so it is
what a running kern_mega keeps of the conventional 640KB a user's programs
live in. `KERN_SIZE` itself (130,560 at the pass) is a BOOT-TIME transient
there and is not budgeted - kern_mega is meant to GROW, and its growth goes
into `.mega` above 1MB, its limits there being 64KB a segment (its `KERN_KB`
may run to 255, `osapi_sys_kb` widening that byte unsigned). 68KB is the
64,512 bytes it measured with kern_big's own headroom, 3,584 (seven steps);
`kernsize`'s mega `footprint` line and `make budget-check` read it, and
`--bless` blesses it. Its knob arms (`MEGATRAP`, `MEGADIAG`, `MEGAFDMASK`,
`PICLOSE` and every other knob built with `KERN_MEGA=1`) are still knob builds
and still unbound - `MEGADIAG=1` measured exactly 68,096 resident, the whole
budget. What a machine needs to BOOT it is guard 5's mega arm: the image read
into a 1MB machine's 640KB of conventional memory (`MEGA_BOOT_KB`), which
binds the knob arms too; it really needs about 139KB (`KERNEL_SEG*16 +
KERN_SIZE + BOOT2_PAD` plus stage 1's sector and stack). A 286 with less than
1MB has nothing above 1MB worth entering protected mode for; kern_big is its
kernel.

**Both numbers are DERIVED, not chosen.** The span starts at `KERNEL_SEG`
(0x0060) and the rule says where it ends, so `KERN_BUDGET` is
`KERN_RESIDENT_KB*1024 - KERNEL_SEG*16` on kern_big and
`KERN_SMALL_RESIDENT_KB*1024 - KERNEL_SEG*16` on kern_small, and only the KB
is a decision. `KERN_SMALL_BUDGET` names small's figure on both builds so a
big build can report it. The assembler sees only the static half of a
resident rule; a claim made at boot and never given back is the other half.
`tests/kernresident.py` boots a bare VGA desktop under MartyPC and walks
`mem_tab` for it on kern_big, and `tests/small128.py` asserts kern_small's
bare desktop holds no pinned claim but the kernel's own. That one is the
keyboard mouse's pointer half (SPEC.md §2.8.8): on a machine no pointer has
spoken on - both rows' machines, whose mouse nothing moves - it is one
512-byte `MEM_K_MOD` granule, pinned for the session at the heap's TOP, and
both rows charge it to the footprint at its SIZE rather than its address. Its
address is the 128KB machine's last 512 bytes because it has to be: when
`kbm_adopt` claims it, the heap's floor is still raised past stage 2's live
blob (`mem_init_x`, until `mem_unblob`), and the `.boot3m` image it copies
goes with the rest of the boot, so the claim cannot wait. A bottom-up claim
then would sit above the blob - a pinned island mid-heap once `mem_unblob`
hands the floor back, and on kern_big still past 100KB by address.
So on a mouseless machine the footprint is the span plus 512, and on one with
a pointer it is the span.

**None of the rules binds a KNOB build.** `make`'s `$(KNOBS)` — anything but a
bare `make`, `make KERN_SMALL=1`, `make emu`, `make mega`, the handful the
Makefile exempts because they reach no kernel byte, and `NOKZIP=1` (the
shipped image read unpacked: the blob is all it changes, BOOT3-PLAN 16.13) —
passes `-DKERN_KNOB`, and
guards 1 and 5 are skipped for it (kern_mega's 640KB boot arm excepted: that is
the only conventional memory its machine has). A knob kernel exists to answer a question
about a machine, nobody boots it, and every machine this project tests on
has 640KB or could have. Guard 2 (`KERN_CODE_MAX`, one 64KB segment, which
nobody can raise) is the whole of what bounds it, and `kernsize` reporting a
negative spare on a knob build is not an error. `make test-full`'s build
matrix used to be the only thing that built the knob kernels; it is
`soak -k 'buildmatrix'` now.

Confirmed shutdown (§12.3.2) keeps its confirmation, terminal screen and
shared startup spinner in CTRL.DRV's UI tail (`.modu`). The settings-only
loader therefore brings in no shutdown code or buffers. Compared with main
at `343cb176`, the resident change is **75 bytes**: 35 in `.text`, 36 in
`.cold`, and one 4-byte module entry pointer. Both kernels spend existing
allocation slack: the rounded big footprint stays **104,448 bytes**, and
the small footprint stays **67,584 bytes**. No budget or minimum-RAM limit
changes. Cancelling releases CTRL.DRV when no Control Panel owns it; the
shutdown screen retains the module only after the OS stops.

### The three guards

| name | what it bounds | can it be raised? |
|---|---|---|
| **`KERN_BUDGET`** (guard 1) | the **footprint** — the whole contiguous span from `KERNEL_SEG` to `KERN_END`, RAM taken from the machine; on kern_mega `MEGA_RESIDENT`, that span less the two rungs that go above 1MB | only by the owner, as a rework of rules 1, 2 and 4. `KERN_GRACE` lets branch work run 2KB over |
| **`KERN_SMALL_HEAP_SEG`** (guard 1b) | kern_small's **heap rung**: `HEAP_SEG` at or under 0x0E60, so a 128KB machine has 70.5KB of heap. `KERN_BUDGET` cannot see it - it showed 6KB spare while 44 bytes of new cells had already cost the heap a 512-byte step and broken `tests/smallfrag.py` | **no** (the owner, 2026-11-15: take the bytes back, do not move the line). No grace; a knob build is exempt |
| **`KERN_CODE_MAX`** (guard 2) | the **segment** — `.text` + `.bss` in one 64KB window | **no.** It is what a 16-bit offset reaches |
| **`MIN_RAM_KB`** (guard 5) | the smallest machine the kernels **boot** on, 128KB for both; kern_mega's arm is `MEGA_BOOT_KB`, the 640KB conventional half of its 1MB floor | only by the owner |

The footprint and the segment are relieved by different things. The boot
overlay (SPEC.md §2.5) and the cold segment (§2.6) buy room against
`KERN_CODE_MAX` and **nothing** against `KERN_BUDGET`: overlay code is read
off the disk into memory the machine reuses once it is up, cold code is
resident. Moving a module cold to fix a footprint overrun is a no-op that
looks like a fix, and because the two rungs round separately it usually costs
a 512-byte step. The only things that take bytes off BOTH are deleting kernel
code, an on-demand module (§2.8), an overlay driver, or moving a feature out
to a package (see "The levers that move both guards" below).

### Which guard binds

As blessed at an earlier commit and not re-taken since (`tools/kernsize.py`,
`-DKERN_SMALL` for the second row; the kernsize block below is the latest
bless, `ksize` 96,768 on kern_big and 59,392 on kern_small):

| | `KERN_SIZE` | of `KERN_BUDGET` | spare | `.text`+`.bss` | of `KERN_CODE_MAX` | left | before guard 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `kern_big` | 97,792 | 100,864 | 3,072 (6 steps) | 48,524 | 65,536 | 17,012 | 24,064 |
| `kern_small` | 62,976 | 64,000 | 1,024 (2 steps) | 34,897 | 65,536 | 30,639 | 58,880 |
| `kern_mega` | 64,512 resident (130,560 at boot) | 68,096 | 3,584 (7 steps) | 51,733 | 65,536 | 13,803 | 513,536 (of 640KB) |

kern_mega's row is kern_mega size pass 1's, taken when it got its budget
(`--build build/megak`); its `KERN_SIZE` column is `MEGA_RESIDENT`, what
guard 1 holds it to, with the boot-time span beside it.

**The FOOTPRINT binds on both kernels now.** Until the 2026-10-11 reset it was
the other way round on kern_big - 8KB of segment against 16KB of budget - and
on kern_small neither guard was near, which is how a loose figure stops being
read at all: kern_small was discovered broken three times when its budget was
tight because `all` never builds it. With 3KB and 1KB of footprint standing,
every resident byte is now argued against the budget first, and the segment
(17KB and 30KB left) second.

---

## The price of a byte is a byte

Every section's bytes are rounded up to a whole 512 before they enter the
ladder, so `KERN_SIZE` moves only when a **rung** crosses and most changes
move it by exactly zero. That is a true statement about the machine — no
boot takes another byte of RAM — and a false statement about the cost. The
bytes came out of the slack in that rung, and that slack belongs to whoever
comes next: over 512 bytes of additions exactly one crossing happens, so the
amortised price of a byte is one byte and the rung decides nothing but which
unlucky change is standing there when the bill lands.

Two arguments follow from confusing the two, and both are refused (CLAUDE.md's
rung rule):

- *"It adds 400 bytes and crosses no rung, so it is free."* It spent 400
  bytes of slack, and the next author pays 512 for a four-byte change.
- *"It saves 500 bytes and uncrosses no rung, so it buys nothing."* It bought
  500 bytes the next feature does not have to hold a conversation about.

Slack in this project has never gone unspent: the 35-move ledger in
docs/history/KERN-BUDGET-LEDGER.md is a list of rungs that filled,
and two merges are recorded in it where neither branch crossed a rung alone
and the union did (a size pass handed five rungs back and one was re-crossed
by an unrelated 228-byte branch before the merge landed). So report a change
as **the per-section deltas, their sum, and how much of each rung is already
spent** — which is what `kernsize`'s `sections`, `footprint` and `accrued`
lines are — and never as "crossed no rung". The `accrued` figure is printed as
the bill (`15/512`) rather than the headroom, because "497 left" invites the
next 497 bytes.

What the rung genuinely decides is *which* rung a byte lands in: four free
bytes in `.cold` bind where four hundred in `.text` do not, and a byte moved
from `.bss` to `.lowbss` helps `KERN_CODE_MAX` and can cost `KERN_BUDGET` a
whole step if the low rung is full. The rung is a fact about where the next
512 comes from, never about whether a change was free.

---

## `tools/kernsize.py` — the numbers, as a command

```
$ python3 tools/kernsize.py                 # kern_big, against the blessed baseline
$ python3 tools/kernsize.py -DKERN_SMALL    # kern_small
$ python3 tools/kernsize.py --modules       # the per-module attribution
$ python3 tools/kernsize.py --modules -DKERN_SMALL --build build/smallk
$ python3 tools/kernsize.py --json          # the raw figures
$ python3 tools/kernsize.py --bless         # rewrite the baseline and the tables in this file
```

A real run — the reading a merge gave against the blessing before it (a
size pass had landed unblessed, so the delta is that pass):

```
kernsize[big]: sections   text 50,892 -74  bss 6,389 -4  cold 39,434 -212  lowbss 9,182 +0  vgabuf 848 +0  ovl 1,417 +0  ovlw 5,037 +0   (sum -290)
kernsize[big]: rungs      image 57,344 -512 (63 left, was 497)   cold 39,936 +0 (502 left, was 290)   low 9,728 +0 (34 left, was 34)   vgabuf 1,024 +0 (176 left, was 176)
kernsize[big]: accrued    image 449/512 (87%)   cold 10/512 (1%)   low 478/512 (93%)   vgabuf 336/512 (65%)   - spent into the current rung and NOT YET BILLED
kernsize[big]: footprint  KERN_SIZE 112,640 of KERN_BUDGET 129,536 -> 16,896 spare (33 steps), was 16,384  [-512]
kernsize[big]: boot       KERN_SIZE 112,640 of 192,512 -> 79,872 before it cannot BOOT on 196KB (guard 5)
kernsize[big]: segment    .text+.bss 57,281 of KERN_CODE_MAX 65,536 -> 8,255 left
kernsize[big]: ladder     KERNEL 0x0060  COLD 0x0e60  FAT 0x1820  LOW 0x1940  VGABUF 0x1ba0  HEAP 0x1be0 = 111.5 KB   (heap KB = int 12h - 111.5)
kernsize[big]: *** the image rung UNCROSSED: 113 -> 112 steps of 512 - 512 bytes of every machine's RAM, back ***
```

Every `+n` is a delta against the baseline blessed into this file, so it reads
"since this document last told the truth": that run is the kernel compressor
and the LZ decoder (SPEC.md §20.13, §20.15) landing without a bless. Line by
line:

- **`sections`** — the raw bytes per section and the SUM. This is the PRICE.
- **`rungs`** — each section rounded to its 512-byte rung, with what is left
  inside the rung. The `image` rung is `.text` + `.bss`; `low` is `.lowbss`
  plus task 0's `STK0_SIZE`.
- **`accrued`** — how much of each current rung changes have already spent
  without crossing it. Read this before believing any spare figure.
- **`footprint`** — `KERN_SIZE` against guard 1, in bytes and 512-byte steps.
- **`boot`** — the same size against guard 5, the blob's lift counted, and
  the **boot arena** at `MIN_RAM_KB`: from the blob's top, `mem_init_x`'s
  floor (`BLOB_SEG_AT*16 + BOOT2_PAD`; it was `BOOT2_RES`, 512 bytes higher,
  while SYSTEM.CFG's buffer sat past the blob) to the top of RAM, what the
  boot's own claims have. 24,064 bytes on kern_big at 128KB and 63,488 on
  kern_small (BOOT3-PLAN wave 0; 62,464 on kern_small at wave 1, its lift
  stepping twice; 22,528 on kern_big at wave 2 and 20,480 at wave 3, until
  wave 4 gives most of it back);
  it is the host figure that stands in for a kern_big 128KB boot row, which
  the owner took out.
- **`boot3`** — the third boot-only home (SPEC.md §2.9.15): `.boot3`'s bytes,
  what is free under the blob, and how far it can grow before the derived
  lift steps (the certain bound). Boot RAM, never a resident byte.
- **`segment`** — `.text` + `.bss` against guard 2.
- **`ladder`** — every segment base, and the line every RAM figure in the
  project falls out of: **heap KB = int 12h − 110.5** on `kern_big`
  (**74.0** on `kern_small`; both move with every rung crossing — re-read
  the line rather than carrying the number, which is exactly what the two
  figures in this bullet failed at: they read 111.5 and 80.5 for a while
  after the kernel had come down under both).
  The heap figure is for a machine WITHOUT the ROM; with it, the cold rung
  is heap too (SPEC.md 2.10).
- **`rom`** — `.cold` against the 40,944 bytes the 5150's U28–U32 window
  holds before `boot/osrom.asm`'s tail (SPEC.md 2.10, ROM-PLAN 3.6). A report
  and not a gate: a `.cold` past it means no ROM can be cut, and the disks
  boot the same. `make rom` prints the exact spare once the tail is in.
- **`*** ... CROSSED`** (or `UNCROSSED`) — the BILLING EVENT: the machine's
  RAM moved.

Three things about the tool:

- **It never fails the build.** The guards in `kernel.asm` refuse an overrun;
  this says how close you came. `--strict` makes "could not measure" an
  error, for a gate.
- **The figures come out of NASM**, from `kernel.asm`'s own `KIMG_PARA` /
  `COLD_PARA` / `LOW_PARA` equations behind `%ifdef KERNSIZE`, not from a
  Python copy of them. It re-assembles the kernel in a temporary directory
  and refuses to report if that binary is not the one on disk — so **`make`
  after a commit**: the build number is the commit count and the map then
  describes a different kernel.
- **A variant is not a knob.** `KERN_BIG`, `KERN_SMALL`, `KERN_EMU` and,
  since kern_mega size pass 1, `KERN_MEGA` each produce a budgeted kernel,
  each has a baseline of its own in the block below, and each is blessed
  separately (`--bless` merges; kern_mega's is `--bless --build build/megak`,
  which supplies its defines itself). A knob build
  (`VIDEO=cga`, `DISKCNT=1`, ...) is measured as itself, its `-D` flags
  passed through, and `--bless` refuses it — a baseline should describe a
  binary that exists on a disk. The module and theme tables are the default
  variant's alone.
- **A rung crossed on one variant is not crossed on the other, and this tool
  prints ONE variant a run.** `make` prints `kern_big`'s lines and `make
  small` prints `kern_small`'s; nothing prints both, so *"it fits under the
  cold rung"* is a claim about whichever kernel was on the screen. The icon
  store's shed repair fit under `kern_big`'s with 6 bytes to spare and left
  `kern_small` **35 bytes over its own** — 512 bytes of every 128KB machine's
  RAM — and that went a whole merge before anybody typed the second command.
  **And the SECTION has to be the right one before a saving counts against a
  rung.** The byte hunt that bought it back found its largest single win,
  **24 bytes**, in `files_init` — which was in the boot overlay (`.ovl` then), the
  machine reuses once it is up, so it paid that rung exactly nothing and the
  rung moved only on the 22 bytes that were really in `.cold`. The section a
  line is in is whichever `section` directive precedes it, and `--modules`
  above attributes `.cold` per module for either variant.

**`kernsize` says how many bytes moved; `tools/os88rdiff.py kernel <base>`
says WHICH ROUTINES** - every top-level label of both kernels, base against
working tree, as same / changed / relaxed (a branch nasm assembled in the
other form) / new / gone, with its address shift in its own section and that
shift's parity. It is the instrument for a size pass that promises not to
touch a hot path (`--hot 'sch_.*'` asserts it), and PERFORMANCE.md Part 7's
item 7 is the account. It assembles the NOKZIP arm of both commits with one
build number, so neither the packed boot path nor the commit count reads as
a difference.

**Bless in the same commit as the change**, and paste the report into the
commit message. `tests/unit/t_kernbudget.py` fails the fast tier when the
blessed `budget` is not `kernel.asm`'s, because a budget move and a size
shrink of the same amount read identically in `spare` and the baseline once
sat two moves behind. Every other blessed figure is a measurement and is
meant to lag; a merge that moves a rung and does not bless is a rung charged
to whoever blesses next, which is how a size pass once had a `.lowbss`
crossing printed against its name for 384 bytes of stacks a different merge
had added.

<!-- kernsize:begin -->
```json
{
  "big": {
    "b2res": 3584,
    "b3m": 448,
    "b3ram": 6043,
    "b3res": 864,
    "blift": 576,
    "blobseg": 6656,
    "boot2": 3271,
    "boot3": 8432,
    "bootmax": 114176,
    "bss": 5017,
    "budget": 100864,
    "codemax": 65536,
    "cold": 37461,
    "coldpara": 2342,
    "colds": 3701,
    "fatpara": 288,
    "fats": 2905,
    "grace": 2048,
    "imgpara": 2809,
    "kend": 6080,
    "kseg": 96,
    "ksize": 95744,
    "lowbss": 5358,
    "lowpara": 367,
    "lows": 3193,
    "minramkb": 128,
    "ovl": 2101,
    "stk0": 512,
    "text": 39925,
    "toppara": 2887,
    "vga": 2241,
    "vgabuf": 336,
    "vgabufpara": 21,
    "vgars": 3560,
    "vgas": 6043
  },
  "emu": {
    "b2res": 3584,
    "b3m": 448,
    "b3ram": 6043,
    "b3res": 784,
    "blift": 576,
    "blobseg": 6656,
    "boot2": 3267,
    "boot3": 8512,
    "bootmax": 114176,
    "bss": 4985,
    "budget": 100864,
    "codemax": 65536,
    "cold": 37325,
    "coldpara": 2333,
    "colds": 3710,
    "fatpara": 288,
    "fats": 2914,
    "grace": 2048,
    "imgpara": 2818,
    "kend": 6080,
    "kseg": 96,
    "ksize": 95744,
    "lowbss": 5358,
    "lowpara": 367,
    "lows": 3202,
    "minramkb": 128,
    "ovl": 2073,
    "stk0": 512,
    "text": 40098,
    "toppara": 2878,
    "vga": 2241,
    "vgabuf": 336,
    "vgabufpara": 21,
    "vgars": 3569,
    "vgas": 6043
  },
  "mega": {
    "b2res": 3584,
    "b3m": 449,
    "b3ram": 8672,
    "b3res": 991,
    "blift": 672,
    "blobseg": 9344,
    "boot2": 3163,
    "boot3": 6689,
    "bootmax": 636928,
    "bss": 5240,
    "budget": 68096,
    "codemax": 65536,
    "cold": 50162,
    "coldpara": 3136,
    "colds": 3936,
    "fatpara": 288,
    "fats": 3264,
    "grace": 2048,
    "imgpara": 3168,
    "kend": 8672,
    "kseg": 96,
    "ksize": 137216,
    "lowbss": 5600,
    "lowpara": 384,
    "lows": 3552,
    "mega": 23152,
    "megapara": 1568,
    "megas": 7072,
    "minramkb": 640,
    "mres": 61952,
    "mscr": 1510,
    "ovl": 3270,
    "stk0": 512,
    "text": 45328,
    "toppara": 0,
    "vga": 0,
    "vgabuf": 336,
    "vgabufpara": 32,
    "vgars": 0,
    "vgas": 8640
  },
  "small": {
    "b2res": 3584,
    "b3m": 448,
    "b3ram": 3627,
    "b3res": 0,
    "blift": 224,
    "blobseg": 3872,
    "boot2": 3004,
    "boot3": 2400,
    "bootmax": 119808,
    "bss": 2795,
    "budget": 64000,
    "codemax": 65536,
    "cold": 20443,
    "coldpara": 1278,
    "colds": 2349,
    "fatpara": 64,
    "fats": 2073,
    "grace": 2048,
    "imgpara": 1977,
    "kend": 3648,
    "kseg": 96,
    "ksize": 56832,
    "lowbss": 2868,
    "lowpara": 212,
    "lows": 2137,
    "minramkb": 128,
    "ovl": 1484,
    "stk0": 512,
    "text": 28836,
    "toppara": 1511,
    "vga": 0,
    "vgabuf": 0,
    "vgabufpara": 0,
    "vgars": 0,
    "vgas": 3627
  }
}
```
<!-- kernsize:end -->

---

## Where it goes

The kernel is ONE contiguous span starting at linear 0x00600, buffers
included: code, read-only data, `.bss`, the cold segment, the FAT window, the
disk buffers, every task stack and the planar decoder's buffers. Every rung
is the measured size of what it holds, rounded up to a whole 512 bytes and
nothing more, so the heap starts where *this build's* kernel happens to end.
There is no growth room anywhere in the ladder: a fixed ceiling with slack
under it is memory nothing can use, which is what the old 60KB package pool
was, and a package's region is an ordinary heap claim now (SPEC.md §20.1).

**`.cold` IS RESIDENT — the name is the cold PATH, not a cold LIFETIME.** It
is in the span above, it is in `KERN_SIZE`, and `KERN_BUDGET` bills it at the
same rate as `.text`; `COLD_SEG` buys it a CS of its own and that is all it
buys, relieving `KERN_CODE_MAX`'s 64KB near-addressing window and no other
guard. The sections that genuinely disappear are **`.boot2` (the blob) and
`.ovl`**, which
are *Not in the span* below. Getting this backwards is the commonest mistake
made against this file — *"+N bytes of `.cold`, so nothing resident"* has been
written into several change records and is wrong every time. If a byte has to
stop being resident, the mechanism is an **on-demand module** (SPEC.md §2.8),
not a section move.

`kern_big`, as `kernsize` printed it on 2026-11-08 (the `.text`/`.bss`/`.vga`/`.cold`/
`.lowbss` figures are the `sections` line and the segments its `ladder` line;
run the tool for today's):

| rung | segment | size | what it is |
|---|---|---:|---|
| image (`.text` 40,328 + `.bss` 5,366) | `KERNEL_SEG` 0x0060 | 46,080 | resident code in the kernel's own segment, its read-only data and its scratch |
| FAT window | `FAT_SEG` 0x0BA0 | 4,608 | `DSK_FAT_SECS` = 9 sectors of the mounted volume's FAT (SPEC.md §18.8); 2 sectors = 1,024 bytes on `kern_small` |
| `.lowbss` (5,358) + task 0's stack (512) | `LOW_SEG` 0x0CC0 | 5,872 | the mount-owned disk buffers, every task stack, the two private ISR stacks, and the tables that left the segment |
| `.vga` (2,030) | `VGA_RAM` 0x0E2F | 2,032 | code only a VGA or an EGA runs, inside `KERNEL_SEG`'s 64KB window (SPEC.md §2.10.9); on a machine with neither, `kmain_o` slides `.cold` down over it (`cfx_slide`). 0 on `kern_small` |
| `.cold` (37,566) | `COLD_SEG` 0x0EAE | 37,568 | resident code with a CS of its own (SPEC.md §2.6): the file system, the Standard File dialog, associations, drivers, the heap, the desktop and the on-demand modules' thunks |
| `.vgabuf` (336) | `VGABUF_SEG` 0x17DA | 608 | `vga_pbuf`, SPEC.md §5.4.1.3's planar decoder's plane rows (`vga_p4tab` is a union with the mono pair tables in `.lowbss` since §39.22.1), plus the pad to `KERN_END`'s one 512-byte rounding (`LADDER_PACK`). `mem_floor_ax` seeds the heap floor UNDER it when `[vid_avail] & VID_A_VGA` is clear (§39.22). 0 on `kern_small` and on `NOPLANE` builds |
| **`KERN_SIZE`** | heap at `HEAP_SEG` 0x1800 | **96,768** | 96.0 KB on VGA; lower on a machine without one - under `.vgabuf` with no VGA, and with neither a VGA nor an EGA just past `.cold` slid down onto the VGA rung (`mem_floor_ax`) |

`kern_small`'s ladder, as `kernsize -DKERN_SMALL` printed it the same day (the
kernsize block above, at 59,392, is an older bless), is `KERNEL 0x0060  FAT 0x0880  LOW 0x08c0  COLD 0x0994
HEAP 0x0ec0` — `KERN_SIZE` **58,880 bytes**, the heap starting at 59.0 KB — so
a 128KB machine has 69.0 KB of heap by arithmetic; `tests/small128.py` boots
one under MartyPC and reads what is actually free after the boot-time claims,
and when it was last taken, at `KERN_SIZE` 71,168, the two AGREED: **58,368
bytes = 57.0 KB, with no pinned claim standing**. It was 54.0 KB at 74,240; the three kilobytes between are
kernel size pass 4 (docs/reports/KERNEL-BYTES-SINCE-SQUASH-2026-09-25.md).
A 640KB machine reporting 639KB has ~534 KB under `kern_big` before any
driver or read-ahead claim.

**Not in the span**: stage 2's blob (`.boot2`, 3,296 bytes of 3,584 in the
shipped KZIP build since BOOT3-PLAN wave 4: the loader, the splash, the first
tick's probe and the status line, and nothing else - tests/blobbodies.txt;
`kernsize` prints 3,102, because it assembles the NOKZIP arm and so leaves out
the KZIP-only loader - `kz_all`, `kz_expand`, `kz_hd`, the head loop), the
third boot-only home `.boot3` (below), and the overlay's window half
(`.ovl`, 5,119 bytes loaded onto the FAT window and `dsk_secbuf`), both
dead by the first desktop — see below; on `kern_small` the split is a BUILD
CHOICE, SPEC.md §2.5.3.2), the on-demand modules (files read
into a heap claim when asked for, §2.8), and the menu save-under, which is a
heap claim taken by `menu_drop` and released before the picked item runs,
sized from the rect actually dropped (`menu_save_kb`, §12.4; `MENU_SAVE_KB`
= 20 is only the ceiling guard 4 proves the arithmetic cannot exceed).

### What the Task Manager shows

The memory view's `System` row is `KERN_KB` = `(KERN_SIZE + 1023) / 1024`,
**95** on `kern_big`, with one indented row per span the ladder declares,
every figure from `OSAPI_SYS_KB` (SPEC.md §20.9) so that a package never
carries a copy of the ladder:

| row | constant | bytes | shown |
|---|---|---:|---:|
| `Code+data` | `SKB_IMG` = the rest | 88,832 | 87 |
| `Stacks` | `SKB_STK` + `SKB_STK0` | 2,816 + 512 | 3 |
| `FAT snap` | `SKB_FAT` = `FAT_PARA`·16 | 4,608 | 5 |
| **`System`** | **`KERN_SIZE`** | **96,768** | **95** |

The KB column is rounded **cumulatively** — each running boundary to the
nearest kilobyte, each row the difference of two boundaries — so the rows
telescope to the total whatever they are individually, and no row is a
residual anybody can dump error into. `Code+data` is accumulated last and
takes the build's own remainder; it covers the cold segment, the decoder's
rung and the kernel's own tables in `.lowbss`, all of which are code or
`.bss`-class data and not buffers. Guard 7 in `kernel.asm` proves that the
parts sum to `KERN_KB` and that none is a kilobyte from what it measures.

**There was a fourth row, `Disk bufs`, and it is gone (SPEC.md §20.9).** It
was `SKB_DSK` = `DSK_WIN_BYTES`, the mount's own buffers — and the two
changes below emptied them down to `dsk_secbuf` alone, 512 bytes. Half a
kilobyte is not a row under cumulative rounding: it drew as `-` on
`kern_big` and **1 KB on `kern_small`**, the same buffer reported two ways,
because a part that small is decided by where the running boundary happens
to fall. It is accumulated into `Code+data` with the rest of `.lowbss` now.
Deleting the row alone would not have done — the rows exist to total, so the
bytes had to move into a term, or the column would have stopped summing on
exactly the two builds where the row was *not* reading `-`.
The `HEAP` column beside `System` is the kernel's own claims, drawn in the
conventional map at their real addresses; package regions are claims too
(§20.1), at the far right because they are taken from the top of the heap
downward.

---

## What it actually takes to run

Three floors, and they are different questions:

| floor | `kern_big` | `kern_small` | where it is asserted |
|---|---:|---:|---|
| stage 1 refuses to load the kernel over itself — prints `RAM`, halts | ~118.5 KB | ~87 KB | `boot/boot.asm`'s `MEMFIT`: `HEAP_PARA` + the blob's `BOOT2_SECS` sectors + the sector and its 2,048-byte stack, derived from `kernsize`'s `kend` at build time. `make test RAMKB=<n>` makes the sector believe a smaller machine (SeaBIOS answers 639 whatever `-m` says) |
| the machine the configuration is CLAIMED to boot on | 128 KB | 128 KB | guard 5, `MIN_RAM_KB`; `kernsize`'s `boot` line says how far under it the kernel is |
| what is left for programs | 527 KB on 639 | 47.5 KB on 128 | the `ladder` line; `tests/small128.py` and `tests/kernresident.py` read the real figure off a booted machine |

The boot floor and the useful floor are not the same machine: a kernel that
can be loaded leaves a heap, and a heap has to hold a package image plus its
bss in one contiguous claim (a Note Pad instance is ~20KB, the small build
13.5KB) plus whatever the package claims after that. A 128KB machine runs
the OS and most of the packages on `kern_small`; what does not fit says so
(SPEC.md §24.5 is what is left off the small disks, and a package that only
wants heap refuses itself in its own words).

**A knob kernel is not what any of this is about.** It is measured as itself
and bound by the segment alone; a RAM-constrained test states its own
constraint instead of borrowing the shipped kernel's.

---

## Each region in detail

### The image — `.text` + `.bss`

One flat binary at `KERNEL_SEG:0000`, assembled `-f bin` with no linker.
`.bss` follows `.text` immediately and is `nobits`, so NASM emits nothing for
it - the next section's `start=` pads its range with zeros, which KZIP packs
to almost nothing on the floppy - and it costs everything in RAM; the pair is charged
rounded up to a whole 512 bytes (the alignment invariant below). **The whole
of `.bss` is zero when `kmain` runs** - no instruction clears it; the load
lands the padding - and it is NOT zero before then (under KZIP it holds the
packed stream until `kz_all`), which is why the splash's state lives in the
plain head of `.text`. That head is `max(SPL_RESIDENT, KZ_HEADMIN)` sectors,
and `SPL_RESIDENT` is DERIVED from `spw_resident_end` and `[vid_cgamode]`
(whichever ends later) at the foot of
`kernel.asm` (the big review's boot-4: 5 sectors on kern_big, kern_small and
kern_emu, 6 on kern_mega) - so a first-tick store must land below that line,
in the blob, or nowhere; `tests/unit/t_resident.py` walks the ticks for the
ones that do not, against `tests/tickrefs.txt` (SPEC.md 2.9.4, 2.9.13.1).
None of it is a resident byte: the head and the window are boot-time shapes
of the same image.

The file on disk runs past the image rung, and the section after the gap is
declared with an explicit `start=` at the rung boundary - `.ovl` at `FAT_SEG`
on every shipped kernel, `.cold` at `COLD_SEG` under `NO_ROM_COLD` - so NASM
emits the padding as zeros and the load (`kz_all` under KZIP) puts it there. Expressing it as a section start is what makes it non-circular —
padding *inside* `.text` would grow `KTEXT_SIZE`, which grows `KIMG_PARA`,
which grows the padding.

### Task stacks

Every task's stack is in `.lowbss`, addressed through SS — which is why
SS ≠ DS everywhere in the kernel (SPEC.md §1) — and the layout is:

| | bytes | what |
|---|---:|---|
| `sch_stacks` | 2,816 (`kern_small` 960) | the background slices, one per slot 1..`MAX_TASKS`−1 |
| `sch_chstack` | `SCH_CHSTK` = 128 | the ROM's `int 08h` chain runs here, not on the interrupted task (§8.5) |
| `mou_pstack` | `MOU_PSTK` = 128 | both mouse ISRs run here, not on the interrupted task (§9.10) |
| task 0 | `STK0_SIZE` = 512 | the UI task's, above the top of `.lowbss`, growing down onto it |

**The slices are a fixed partition of CLASSES, not a uniform array** (SPEC.md
§8.7). `SCH_PARTITION` in `kernel/sched.inc` is one `SCH_SLOT <bytes>` line
per background slot and the only place the layout is written; `sch_stkbase`,
`sch_stksize` and `SCH_STK_TOTAL` derive from it. `kern_big` (`MAX_TASKS` =
14) is 3 × 128, 6 × 192, 2 × 256, 2 × 384; `kern_small` (`MAX_TASKS` = 5) is
128, 192, 256, 384. A spawn takes the smallest free slice that fits
what the package declared in its header (§8.7.2), and a package that
declares nothing gets `SCH_STACK` = 384, the largest class — which is what
`CC_STACK` in `apps/cc/crt0.asm` mirrors and `tests/unit/t_mirror.py` guards.
The idle task holds one 128-byte slot for the life of the machine, so
`kern_big` has **twelve usable worker slots** and `kern_small` three. Running
out is `OSAPI_TASK_SPAWN`'s `CF=1`, which every package already degrades on;
a Timer or Bounce that cannot get a slot rolls its launch back instead.

**Every slice is checked, task 0's included.** `SCH_MAGIC` sits at the bottom
word of every slice, `task_spawn` fills the slice with `0xCC` first (§8.3),
and `sch_switch` compares the outgoing task's word through `sch_stkbase` on
every switch — slot 0 holds `STK0_BOT` and is seeded at `sched_init`, so an
overrun of the UI task's stack reaches `sch_stkdie` like any other (§8.6.1).
The 0xCC fill is also what makes the depth readable on a running machine and
not only its failure.

**What lands on a slice is the task's own chain and nothing else.** That is
the design, and it is recent: the interrupt floor on an idle slice read 82
bytes on QEMU with the ROM's `int 08h` chain and the mouse ISR on the task's
stack, and reads **32 on QEMU and 40–64 on real machines** (slot 1 of `make
stkdiag`'s panel, the design floor being 64 —
docs/plans/completed/STACK-SLOTS-PLAN.md §7.1) with both moved to the shared
stacks above. Only the six bytes the CPU pushes at an interrupt gate remain
foreign.

**Two corrections that bind anyone sizing a slice, both measured
(STACK-SLOTS-PLAN §9):**

- **SeaBIOS does NOT keep its `int 08h` frames off our stack.** Its chain
  costs 56 bytes; the IBM 5150 ROM's costs **36**. So QEMU *overstates* that
  term by 20 — while *understating* the floor (84–130 sampled, 118 on the
  machine, before the chain moved). Two errors of opposite sign, once quoted
  as one "+46" adder; anything sized off a QEMU floor plus a fixed adder is
  sized wrong. Design from the field floors, and take the deciding number on
  the 5150.
- **The mouse ISR's depth is set by the ADAPTER, not the mouse**: ~54 bytes
  on a planar adapter, 30 on Hercules, 23 on CGA, because `cur_move`'s 1bpp
  path is the shallow one. A class is cut from the deepest adapter.

**The instruments:**

| | what it says | how |
|---|---|---|
| `tools/stkwater.py` | how deep every slice HAS been | reads the 0xCC fill out of `LOW_SEG` on a live guest (`tests/ftpd.py --kfz` drives a whole FTP session first); the slice sizes come off the kernel via `os88sym` |
| `tools/stkdepth.py` | WHERE the depth comes from, statically | walks the NASM listing and prices every call chain (`--from NAME`, `--leaf NAME` to price a cut before writing it); `tests/unit/t_stkclass.py` reads its answer for every package's declared class |
| `tests/stk0water.py` | task 0's high water | the same fill, below task 0's saved SP; reads 238 against `STK0_SIZE` = 512 |
| `tests/stackprobe` | every slice while something else works, on real hardware | a package that fills and spins; `make stackprobe`, boot it in the other drive |
| `make stkdiag` | what an INTERRUPT costs a slice, by BIOS and adapter | a kernel knob (STACK-SLOTS-PLAN §10): three 90-second hands-off phases, read by `tools/stkdiagread.py` on an emulator |

Quote a QEMU reading as a lower bound, never as the margin: a worker's pass
there finishes between ticks, so the fill can carry no timer frames at all,
and three runs of one gate read 208, 202 and 178.

**Where the margins stand** (STACK-SLOTS-PLAN §12's survey of every shipped
worker): 192 is the modal class with eleven of the twenty; Frotz fixes the
top class, a 22-level chain reading **240 of 384**, the thinnest margin in
the tree at 1.26× and accepted because a slice's depth is deterministic now;
task 0 reads 238 of 512, 2.08× the heavier 246 SPEC.md §15.1 divides by. The
field once took a worker through the floor — `ETHER.DRV`'s service worker at
220 of a slice that was 256 bytes at the time, during a 300KB FTP upload
(docs/FIELD-NOTES.md §29.6) — which is what moved `SCH_STACK` to 384 and
what `tests/stackprobe` was written for.

#### The switch is a constant and a rebuild now

`SCH_STACK` and `MAX_TASKS` used to be unchangeable in practice: `sch_switch`
turned a slot index into a slice base with a byte swap that only works at
256, and `apps/taskmgr`'s bss was a hand-chained map of literal offsets. Both
are gone — the base is looked up in `sch_stkbase` (§8.6), every size must be
even (`SCH_SLOT`'s `%error`; only `SCH_STACK` is still held to a multiple of 128), and the Task Manager derives every offset — so a
class change is one line of `SCH_PARTITION` and a rebuild. `MAX_TASKS` is
mirrored in `apps/os88api.inc` at the larger of the two kernels' values (14),
because a package sizes its snapshot buffer from it and over-allocating is
the safe direction; `SS_TSTATE` is `MAX_TASKS` bytes.

### Disk buffers — one sector

`DSK_WIN_BYTES` = **512** bytes on every shipped kernel, the FIRST thing in
`.lowbss` (`kernel/dskwin.inc`, SPEC.md §2.1.2):

- `dsk_secbuf`, 512 B — one sector of scratch, written by int 13h through
  ES:BX. First, because it is the int 13h target and guard 6 proves the
  rung's first 512 bytes stay inside one 64KB page.
- `dsk_ovlpad` — **0 on `kern_big`, `kern_small` and `kern_emu` alike**, and
  non-zero only under `KERN_KNOB`, where a diagnostic joins `.ovl` and
  needs a rung to spill into. It is the boot overlay's landing ground and
  was never about the mount at all.

**It was three buffers and 3,328 bytes.** `disk_dir` (the mount-time
listing) and `disk_icons` (one harvested body per entry) were here too:
SPEC.md §25.9 took the icon bodies to one machine-wide purgeable store, and
docs/plans/LISTING-HOME-PLAN.md §13 took the entries and their reference
index into the store the mount's *caller* supplies — a Disk window's
`FS_VSEG` claim, or one the Standard File dialog holds while it is up. Both
are transient, so a machine sitting on the desktop or inside a fullscreen
game now pays nothing for either.

What sits immediately above the FAT window is therefore much smaller, and
the dead-for-the-whole-of-`kmain` region that `.ovl` is loaded into (below)
is the FAT window plus this one sector. **The Task Manager no longer has a
row for it** (SPEC.md §20.9): 512 bytes is below what its KB column can
report honestly, so the bytes are billed to `Code+data` like every other
`.lowbss` table. Guard 7 in `kernel.asm` still recomputes the window
independently of `DSK_WIN_BYTES`, so a fourth buffer or a resized one fails
the build — and it matters *more* now than it did, because with the row gone
nothing on the screen would show a mount buffer growing again.

### FAT window — `DSK_FAT_SECS` × 512

The whole FAT on any floppy, a sliding window on a hard disk (SPEC.md §18.8),
with `dsk_next_clus` its single reader and `dskw_setfat` its single writer,
both through ES only. `DSK_FAT_SECS` = 9 is not a buffer with slack, it is an
**acceptance threshold**: mount rule 10 (§18.2) refuses a volume whose
declared FAT is larger before a byte is read, and 9 is exactly the largest
any geometry this OS boots or builds declares (1.44MB = 9, 1.2MB = 7, 720KB
= 3, 360KB = 2). `kern_small` sets it to 2 and mounts nothing above a 360KB
floppy; `tools/os88disk.py --fatcap` keeps every geometry available to it
anyway by formatting with larger clusters.

Since §18.8.3 `FAT_SEG` is not a fallback but a **pin**: one volume holds it,
recorded like any claim, and the other volumes' windows are purgeable heap
claims (`MEM_P_FATW`, §18.8.4) that `mem_fatw_dirty` refuses to shed only
while FAT edits are in them. A desktop with A: mounted holds no heap FAT
claim at all.

### What is reserved on every machine, used or not

`DRV_BLOB_SZ` = 34 bytes of `.bss` plus `CFG_FBUF` for the file's record is
the hard-disk driver's settings, carried inside `SYSTEM.CFG` (SPEC.md §51.9)
rather than in a file of its own. A machine with no hard disk reserves them
anyway; the alternative was a second file, and it was measured and rejected —
a second directory search, a second read, and two full remounts around them,
because every file slot resolves in the *current* volume. `CFG_FBUF` is an
expression (`CFG_REC0 + CFG_NKEY * CFR_HDR + CFG_NB + 2`), so there is no
slack in it to spend.

The directory read-ahead (`MEM_P_DIRW`, §19.2.3) and the per-volume FAT
windows are the two places the kernel claims heap for speed rather than
capacity, and both are purgeable: given back the instant anything else wants
the room, and never asked for unless `mem_avail` reports twice their size.

---

## Two invariants that are easy to break

### No disk transfer straddles a 64KB page

int 13h moves one sector per call, which bounds a transfer to 512 bytes —
but **does not stop one from straddling a 64KB physical boundary**, and the
DMA controller answers a straddle with error 09h. The symptom is a **"Disk
error" toast on any save larger than the distance from the buffer to the
next 64KB boundary**: Paint's 63KB BMP hits it immediately, a Note Pad text
file never does.

Starting on a 512-byte boundary is the way to rule a straddle out for a base
nobody knows until run time, so `KERNEL_SEG` (where the boot reads land),
`HEAP_SEG` and every heap claim are 512-aligned: guard 6 proves the first
two, and guard 6b the heap — `mem_claim` rounds every size to `MEM_GRAN`
paragraphs (512 bytes), so every base it hands out is the floor, the top or
a claim edge — `HEAP_SEG` + n·`MEM_GRAN` paragraphs.

**The two FIXED windows are proved directly instead** (kernel size pass 19):
the FAT window at `FAT_SEG` and `dsk_secbuf` at `LOW_SEG:0` are
assembly-time constants, so guard 6 asserts that each lies inside ONE 64KB
page, which is the fact the alignment only stood in for. That let the image
stop rounding to 512 — `KIMG_PARA` is paragraphs (kern_mega: its 128-byte
selector granule) — and with `LADDER_PACK` rounding `.lowbss`, `.vga`,
`.cold` and `.vgabuf` to the paragraph too, **`KERN_END` is the ONE rounding
left on kern_big, kern_small and kern_emu**; `mem_floor_ax` rounds a lower
heap floor up at run time. The image pad it removed was 0-511 bytes a build
(208 on kern_big and 128 on kern_small the day it went), ABI-BREAK-LIST L1's
whole saving with `KERNEL_SEG` left where it was. If the image ever pushes
the FAT window across 0x10000, guard 6 says so: round `FAT_SEG` up to the
page, never the image back to 512.

### The boot sector has to get out of the way

The BIOS loads `boot/boot.asm` to 0000:7C00 and it is still executing while
the kernel's sectors arrive, and the kernel runs up through 0x7C00 long
before the last of them. So the sector's first act is to copy itself to the
**top of conventional RAM** — `int 12h`, times 64, less its own offset — and
far-jump there, keeping the same offset so every label still resolves at
`org 0x7C00`; its 2,048-byte stack grows down from the new base (SPEC.md
§2.7). That is 2,560 bytes at the ceiling, and only until handoff: `kmain`
sets `SS:SP` in its fourth instruction, after which those bytes are ordinary
heap. The address is computed, so there is no constant to keep in step and
no fixed ceiling on the footprint; guard 5 is a statement about `MIN_RAM_KB`
instead, and the sector itself refuses (`RAM`) any machine where the read
would reach it (`MEMFIT`, §2.7.1).

### What is live while stage 2 reads, and where the DMA bounce goes

The boot floor is the highest byte live at the one instant everything is: stage
2 reading the kernel, with stage 1's sector and stack still at the ceiling.
kern_big at BOOT3-PLAN 16.18, linear addresses:

```
  0x00000  IVT, BIOS data area, 0x580 the DPT copy (SPEC.md §2.9.8)     live
  0x00600  KERNEL_SEG: the plain head, 5 sectors (spl_tick runs it)      live
  0x01000  ...the packed tail's landing: what kz_all will expand into
  0x06400  the packed tail, read here, R = 21,504 up                     filling
  0x10000  ┐ THE DMA BOUNCE (SPEC.md §2.9.13.7): a run the 64KB page
  0x14800  ┘ would cut is read whole to the page's start and copied
             down - inside the read itself, never above it
  0x19600  the tail's last sector ends
  0x19A00  BLOB_SEG_AT: stage 2's blob, 7 sectors                        live
  0x1A800  ...its end: the highest live byte below the ceiling
     ...   free - 19,968 bytes of it on a 128KB machine
  top-2560 stage 1's relocated sector and its 2,048-byte stack           live
```

**The bounce adds nothing to guard 5**, on any kernel, and that is the design
rather than luck: the region a bounced run writes is the run's own top half
plus at most 35 sectors above its end, which is either the same read's
not-yet-read remainder or RAM past the read's end and **under the blob**.
`boot/boot2.asm` asserts that per read (`P + B2_BMAXSEC*512 <= BLOB_SEG_AT*16`
from the highest page boundary the read crosses) and `BLOB_LIFT` carries the
same term, so the blob's end stays the highest live byte and guard 5's sum
needs no new term. It lifted one kernel: **kern_mega's** blob, 3,072 bytes
(0x23C00 → 0x24800), whose read ends 14,848 bytes past 0x20000 - against a
640KB floor. kern_small reads nothing past its blob at 0x10000, so its bounce
never fires. The margins under 128KB's 128,512 (the top less 2,560) are
**19,968** on kern_big, **19,456** on kern_emu and **59,392** on kern_small,
all unchanged by it; `kernsize`'s `boot` line is the same figure.

`KERNEL_SEG` is the only constant `boot/boot.asm` and `kernel/kernel.asm`
share. `apps/os88api.inc` carries a third copy, baked into every package's
far-call targets — **a kernel move means rebuilding every `.o88`** —
and `tests/unit/t_mirror.py` checks every name defined in more than one file.

---

## Where the code goes

Every byte of `.text` and `.cold`, attributed to the file that emitted it.
**Both tables are generated** — `tools/kernsize.py --modules`, blessed in by
`--bless` — by bracketing every `%include` in a temporary copy of
`kernel/kernel.asm` with a bare label in each section and reading the
differences back. Bare labels emit nothing, and the tool proves it rather
than assuming it: it assembles the plain source and the instrumented one and
refuses to report unless the two binaries are byte for byte identical. The
module rows sum to the section totals, and `kernel.asm`'s own row is the
**residual**, so anything the pass failed to attribute lands there in plain
sight. Descriptions are read back out of the table itself, so a row's prose
survives regeneration; a module the table has never seen renders as
**(undescribed)**, which is a prompt to write one.

`.boot2` is a column and not a rung: the loader blob is padded to
`BOOT2_PAD` whatever is in it, so nothing is spent by growing it up to the
cliff on `BOOT2_SIZE`. It is measured per module because `splash.inc` lives
there and nowhere else.

<!-- kernsize:themes -->
| theme | bytes | share |
|---|---:|---:|
| the file system, end to end | 29,393 | 38.0% |
| the window system and its furniture | 22,455 | 29.0% |
| drawing: adapters, primitives, glyphs, icons | 10,706 | 13.8% |
| hardware: drivers, clock, mouse, sound, CPU, XMS | 7,851 | 10.1% |
| the kernel proper: API table, heap, scheduler, events | 6,327 | 8.2% |
| the About box, the one built-in kind left in apps.inc | 372 | 0.5% |
| the Control Panel | 282 | 0.4% |
| kern_mega: protected mode, the pool, the DOS park | 0 | 0.0% |
| **total** | **77,386** | |
<!-- /kernsize:themes -->

<!-- BEGIN generated table -->
| module | `.text` | `.cold` | code | `.bss` | `.lowbss` | `.boot2` |
|---|---:|---:|---:|---:|---:|---:|
| `files.inc` — the Disk window (§22) | 1,172 | 7,580 | **8,752** | 505 | — | — |
| `wm.inc` — the window manager (§11) | 8,487 | 160 | **8,647** | 881 | — | — |
| `disk.inc` — volumes, mount, the FAT read path (§18–19) | 408 | 7,112 | **7,520** | 426 | — | — |
| `vga12.inc` — the VGA planar primitives (§5) | 3,514 | 1,452 | **4,966** | 38 | 526 | — |
| `diskw.inc` — the FAT write path (§18.4–18.6) | 24 | 4,868 | **4,892** | 168 | — | — |
| `mouse.inc` — serial mouse and the cursor (§9) | 3,582 | 6 | **3,588** | 115 | 824 | — |
| `memory.inc` — the claim heap (§50) | 283 | 2,584 | **2,867** | 28 | 324 | — |
| `ui.inc` — the UI task and the event ladder (§13) | 2,797 | 9 | **2,806** | 54 | — | — |
| `assoc.inc` — file type associations (§54) | 504 | 1,929 | **2,433** | 31 | — | — |
| `menu.inc` — the menu bar and pull-downs (§12) | 2,245 | 149 | **2,394** | 205 | 84 | — |
| `driver.inc` — loadable drivers + `SYSTEM.CFG` (§51) | 580 | 1,534 | **2,114** | 242 | — | 137 |
| `fdlg.inc` — the Standard File dialog (§38) | 35 | 2,017 | **2,052** | 66 | — | — |
| `font.inc` — the 8×8 glyph renderer (§6) | 1,971 | — | **1,971** | 19 | 16 | — |
| `desk.inc` — the desktop and volume zones (§14/§26.1) | 23 | 1,748 | **1,771** | 163 | — | — |
| `fsx.inc` — fullscreen exclusive (§53) | 1,609 | 141 | **1,750** | 9 | — | 413 |
| `instance.inc` — instances and the built-in kinds (§29) | 1,618 | 121 | **1,739** | 703 | — | — |
| `filecp.inc` — Cut/Copy/Paste (§22.3–22.5) | — | 1,643 | **1,643** | 153 | — | — |
| `sched.inc` — pre-emptive scheduling (§7–8) | 1,343 | — | **1,343** | 207 | 2,944 | — |
| `loader.inc` — the package loader (§21) | 4 | 1,277 | **1,281** | 47 | — | — |
| `softgfx.inc` — the software renderer, §39.5's 1bpp driver (§32) | 1,251 | — | **1,251** | 20 | — | — |
| `boot3.inc` — **(undescribed)** | 1,122 | 110 | **1,232** | — | — | — |
| `fprog.inc` — the file-operation progress widget (§12.8) | 1,039 | — | **1,039** | — | — | — |
| `icons.inc` — the icon renderer (§10) | 901 | — | **901** | 288 | — | — |
| `dock.inc` — the dock strip (§30) | 860 | — | **860** | 59 | — | — |
| `snd.inc` — the sound layer (§34) | 783 | — | **783** | 35 | — | — |
| `lz.inc` — the LZ decoder for packages, drivers, files and the kernel itself (§20.13) | — | 731 | **731** | — | — | — |
| `mod.inc` — on-demand kernel modules (§2.8) | 212 | 506 | **718** | — | — | — |
| `viddet.inc` — adapter detection and geometry (§39) | 658 | — | **658** | — | — | 514 |
| `desksc.inc` — desktop shortcuts: the record table, the open by name, the keys and the popup (§26.8), `kern_big` only | 85 | 560 | **645** | 3 | — | — |
| `vidsel.inc` — which adapters the machine HAS, and switching between them (§39.11) | 496 | — | **496** | 74 | — | 415 |
| `clock.inc` — the clock ladder (§37) | 447 | 30 | **477** | 59 | — | — |
| `toast.inc` — the menu bar's transient message (§59) | 466 | — | **466** | 56 | — | — |
| `blank.inc` — the idle screen blanker (§64) | 197 | 229 | **426** | — | — | — |
| `apps.inc` — the three built-in kinds (§14) | 266 | 106 | **372** | — | — | — |
| `hiber.inc` — hibernate, the resident half of `HIBER.DRV` (§87) | 59 | 276 | **335** | 31 | — | — |
| `ctrl.inc` — the Control Panel (§31) | 107 | 175 | **282** | 28 | — | — |
| `xmem.inc` — memory above 1MB (§41.4–41.5) | 273 | — | **273** | 24 | — | — |
| `keyboard.inc` — **(undescribed)** | 40 | 146 | **186** | — | — | — |
| `events.inc` — the event ring (§10) | 167 | — | **167** | 3 | 128 | — |
| `clip.inc` — the system clipboard (§55) | 157 | — | **157** | 3 | — | — |
| `serial.inc` — **(undescribed)** | 30 | 63 | **93** | — | — | — |
| `deskmod.inc` — `DESK.DRV`, the desk layer's code that runs only where a widget exists (§11.103.10) - `OSAPI_WM_DESK`'s make, drag and release, a desk window's show and the widget's key arm - an on-demand module on `kern_big`, dropped with the last widget; what is resident is its doors | — | 64 | **64** | — | — | — |
| `winmod.inc` — `WIN95.DRV`, the Windows theme's five chrome doors (§76.14), an on-demand module on `kern_big` | 24 | 24 | **48** | — | — | — |
| `fsck.inc` — **(undescribed)** | — | 47 | **47** | 14 | — | — |
| `diskops.inc` — DISKOPS.DRV, the disk operations (§18.99) | 15 | 27 | **42** | — | — | — |
| `vidext.inc` — **(undescribed)** | 37 | — | **37** | — | — | — |
| `stikmenu.inc` — the Sticky Apps menu (§110.12): Locator's bar cell and its two cold thunks are resident, everything that reads a disk, draws or decides is `STIKMENU.DRV`, an on-demand module on `kern_big` | — | 37 | **37** | — | — | — |
| `wallmod.inc` — `WALL.DRV`, the desktop wallpaper (§136), an on-demand module on `kern_big`; its resident half is `thm_desk`'s arm and `gfx_wall` in vga12.inc, and what this row measures is kernel.asm's `mod_fpt` words and MODFP slot blocks, which follow its %include | 32 | — | **32** | 260 | — | — |
| `cpudet.inc` — CPU tiers and the A20 gate (§41.1–41.3) | 2 | — | **2** | — | — | — |
| `splash.inc` — the boot splash (§15) | — | — | **0** | — | — | 1,789 |
| `dskwin.inc` — the mount-owned window at the bottom of `.lowbss` (§2.1.2) | — | — | **0** | — | 512 | — |
| `band.inc` — the 1bpp band composer (§5.9), `BAND=1` | — | — | **0** | — | — | — |
| `mouproto.inc` — the Microsoft serial packet, decoded once and shared as source with `kern_dos` (§9.5) | — | — | **0** | — | — | — |
| `vmmouse.inc` — the VMware absolute pointer's resident half (§9.11), `kern_emu` only | — | — | **0** | — | — | — |
| `bootprof.inc` — the boot phase table (§15.5), `BOOTPROF=1` | — | — | **0** | — | — | — |
| `stkdiag.inc` — what an interrupt costs a task stack (STACK-SLOTS-PLAN §10), `STKDIAG=1` | — | — | **0** | — | — | — |
| `kbddiag.inc` — `KBDDIAG=1`'s keyboard record (§9.8.1), what the keyboard sent and what the BIOS made of it; a knob, so 0 in every shipped kernel | — | — | **0** | — | — | — |
| `moudiag.inc` — what the identify window saw (§9.4.6), `MOUDIAG=1` | — | — | **0** | — | — | — |
| `mega.inc` — **(undescribed)** | — | — | **0** | — | — | — |
| `ascw.inc` — the ASSOC.DAT flush (§54.7.6.4), `FORMAT.DRV`'s fifth entry: it rebuilds a volume's ASSOC.DAT from what is on it, so it is all module image and 0 resident | — | — | **0** | — | — | — |
| `compress.inc` — the LZB compressor (§20.15), an on-demand module and 0 resident | — | — | **0** | — | — | — |
| `dockmod.inc` — `DOCK.DRV`, the Advanced Dock runtime (§30.5), an on-demand module on `kern_big` | — | — | **0** | — | — | — |
| `extmod.inc` — `EXTD.DRV`, the extended desktop's placement policy (§39.19.6), an on-demand module on `kern_big` | — | — | **0** | — | — | — |
| `cpwide.inc` — `CPWIDE.DRV`, the wide Control Panel's face (§135, §136.7), an on-demand module on `kern_big` and 0 resident: its resident half is ctrl.inc's | — | — | **0** | — | — | — |
| `megainit.inc` — **(undescribed)** | — | — | **0** | — | — | — |
| `kernel.asm` — API table, entry points, `kmain`, the shims | — | — | **0** | — | — | 3 |
| **total** | **39,925** | **37,461** | **77,386** | **5,017** | **5,358** | **3,271** |
<!-- END generated table -->

### Reading it

- **The file system is the largest theme by a wide margin** — bigger than
  the whole window system and its furniture together, and `files.inc` is the
  largest single module. What `files.inc` keeps in `.text` is DATA, not code:
  the window template, the menu sets, every string and the dispatch tables,
  because cold code reads all of it through DS.
- **Nearly half the kernel's code is not in the kernel's segment**, and it is
  the file system, the dialog, associations, drivers, the heap and the
  desktop. That is what bought `KERN_CODE_MAX` its headroom, and it bought
  the footprint nothing.
- **`kernel.asm`'s row is the residual** and almost entirely tables of stubs:
  the API jump table with its X and N stubs, the `cw_*` shims and the
  resident thunks for the cold segment — the price of a package living in its
  own segment (§20.1) and of code living outside the kernel's, paid once
  rather than per call site. The counts are one grep each and not written
  here: `grep -c '^cw_' kernel/kernel.asm` and
  `grep -cE '^[a-z_0-9]+:\s+call\s+COLD_SEG:' kernel/kernel.asm`.
- **`clock.inc` is four clocks and more than half of it boots away**: each
  rung of §37.90's ladder is a different chip, only one can ever run, and the
  probe-and-read halves are in the boot overlay. What stays is the writers,
  the software calendar and the formatters.
- **`splash.inc` reads 0 and that is the truth**: it is `.boot2`'s (§2.9.4)
  and no rung charges for that section. It open-codes its own hline, vline
  and fill because it runs before `vga12.inc` is aboard.

### How to re-measure this

    tools/kernsize.py --modules          # look
    tools/kernsize.py --bless            # ...and write it back into this file

The marker block ends in `section .text` because every `%include` sits at
`.text` scope and every module must switch back before it ends (SPEC.md §4).
The theme grouping is a judgement and lives in `THEMES` in the tool; a module
in no theme stops the report and names itself. For per-routine detail there
is no tool: take each label's address from a `-l` listing and attribute by
address range, not by the listing's `<1>` include markers, because macro
expansions are marked at include depth too.

---

## Moving data out of the segment, and where that stops

`KERN_CODE_MAX` counts `.text` + `.bss`. It does **not** count `.lowbss`,
which lives in `LOW_SEG` and is reached through SS — so a table moved from
one to the other hands its whole size back to the segment guard. SS is
`LOW_SEG` from `kmain` onwards and never changes, so the access is an `ss:`
prefix with nothing to set up: one byte and about two cycles per field. It is
not free on the footprint: `.lowbss` and the image are different rungs, so a
byte that leaves the segment when the low rung is full costs a whole step
until the image falls far enough to drop one — and the low rung reads
478/512 accrued as blessed.

> **THE ESCAPE VALVE IS CLOSED, and the next table to try it pays 512.**
> `.lowbss` has **34 bytes left in its rung** (478/512 accrued, 93%). Every
> migration in the list below was taken while there was room: `vga12.inc`'s
> own comment beside `gfx_pairtab0/1` says *"the low rung had 1,258 bytes
> standing"*, and `viddet.inc:377` explains `vid_rowtab` as costing *"one
> 512-byte rung of `KERN_BUDGET` and nothing of the segment"*. Neither
> sentence is true of the next one: 35 bytes into `.lowbss` bills a whole
> step immediately. The move is still the right shape when the segment is
> what binds — it just is not the cheap trick those comments describe any
> more, so price it as 512 and say so, rather than re-deriving the trick and
> being surprised by the bill.

What decides a migration is **how many places dereference the pointer**, not
size. The objects that made the trip are the `.lowbss` column of the table
above — the glyph table (`font.inc`, 784), the claim map (`memory.inc`, 324),
the row table (`viddet.inc`, 696), the pair tables (`vga12.inc`, 526), the
event ring, the menu bar and the built-in state pools — beside the stacks and
disk buffers that were `.lowbss` by design. Three candidates on size alone
did not go, and the reasons stop them being re-proposed:

- **`fm_pool` (80 B) is a net loss.** `[fm_vp]` points into it and the Disk
  window dereferences that pointer over a hundred times; the prefixes cost
  more than the table is worth. Bytes-per-dereference is the metric.
- **`inst_tab` is entangled, not merely expensive.** `I_NAME` is handed out
  as an ordinary near string pointer — a Disk window's `W_TITLE` aims into
  the record, and the dock, the menu bar and the Task Manager all letter it
  through DS. This was tried: the build was clean and the machine booted to a
  desktop that could not launch anything.
- **`snd_xlat` (256 B) is GONE** (kernel size pass 8): the PWM clip moved
  into `apps/os88pcm.inc` (SPEC.md 34.4) and its table with it. The two rigs
  that parked an executable stub in it were re-homed: `tests/evqfull.py` to
  `fcp_stack` (36 idle `KERNEL_SEG` `.bss` bytes on kern_big) and
  `tools/os88linecost.py` to `fsx_caps` (the fullscreen bracket's resident
  code, which no line measurement reaches - the machine is thrown away after).

**`font_glyphs` needed the ABI amended, and was worth it**: `OSAPI_FONT_GLYPHS`
answers `DX:SI` now, a recorded one-time amendment to a shipped slot (§20.8
rule 4), because exactly one package reads it. The five dereferences are the
glyph-row loops, so it has a measurable run-time cost — 16–32 clocks a glyph,
0.34–0.67% of a ~4,770-clock cell on the 8088 — and no cheaper encoding
exists: `[bp]` would default to SS, but 8086 addressing has no `mod=00` form
for BP, so it is the same extra byte and a worse effective address.

**The trap to expect**: a field-offset regex finds `[di+I_STATE]`; it does not
find `add di, I_NAME` followed by a bare `[di]`, nor a `rep stosb` whose ES
was set with `push ds / pop es`. Both assemble and both write the wrong
segment. Every migration has to be checked for three shapes — field accesses,
bare dereferences of an advanced pointer, and string operations whose segment
came from DS.

**A diagnostic buffer belongs in `.lowbss` on the first day.** The disk trace
ring (`dsk_dbg_trc`, §18.94.4) is 1,600 bytes of zeros written at two sites
and read by nobody in the kernel; in `.text` it was 1,600 bytes of
`KERN_CODE_MAX` in a build no user runs, and the failure arrived as `kernel
image + bss overflows KERN_CODE_MAX` on an unrelated UI change. The footprint
guard skips knob builds; the segment guard has no way out but leaving the
segment.

---

## The boot overlay: code that costs no memory at all

Some of the kernel runs exactly once, from `kmain`, and is then unreachable.
It goes in the overlay, which is the only code in this file that costs
**nothing** — not RAM, not budget, not the segment — and since SPEC.md §2.5.3
it has two halves, because they die at different times:

| | bytes | lives until | lands on | reached by |
|---|---:|---|---|---|
| blob half, in `.boot2` | the blob is **4,751 of 5,120** with the loader and the splash, so **369** spare | `spl_finish` | stage 2's blob, ONE section with the loader (SPEC.md §2.9.14) | `[spl_fseg]`, the pair of §2.9.5.1 — or `BLOBCALL` from a caller already in the blob |
| `.ovl` | 5,075 | **the first mount** | `FAT_SEG`, off the kernel's own contiguous read, spilling into `dsk_secbuf`, the one mount-owned buffer left (4,608 + 512 = 5,120 bytes, all readable — SPEC.md §2.1.2), so **45 bytes** spare | `call FAT_SEG:`, a constant |

Those are kern_big's figures (`tools/kernsize.py --json`, build 903; kern_emu's
blob is 4,757). **Since BOOT3-PLAN wave 3 the window half is 3,161 bytes on
kern_big and kern_emu and 3,160 on kern_mega, so 1,959 and 1,960 spare**: the
clock ladder, `sch_idle_start`, `vid_ctx_init` and `mem_init_x` (1,958
bytes) moved to `.boot3` (below). On `kern_small` the window is 1,024 (a two-sector FAT) + 512 =
1,536 against a `.ovl` of 1,480, and SPEC.md §2.5.3.2 is why that build puts
more of the overlay in the blob.

**The blob used to be cut in two.** Until SPEC.md §2.9.14 the overlay's blob
half was a section of its own (then called `.ovl`; the window half was
`.ovlw`, and has the name since §2.9.14.1), at a hand-set `OVL_AT` = 2,624: the
loader had 2,624 bytes to its 2,265 and the overlay 2,496 to its 2,486, so the
overlay ran out with 359 bytes idle below the line. One section is one pool
and one guard (`BOOT2_SIZE > BOOT2_PAD`); the knob give (`OVL_KNOBGIVE`) went
with it.

**Most of `kmain` is in there too** (SPEC.md §2.5.3.3): everything from its
first far call through `spl_finish` is the blob body `kmain_o`, so the part of
`kmain` that is resident is its prologue, one gate, and the tail after the
blob's release — 87 bytes on kern_big. That is 334 resident bytes on kern_big
and 248 on kern_small, with `vid_detect`, `vid_init`, `hb_probe_x`,
`dsk_ltrtab` and two `desk_init` thunks.

**A KNOB build is given more room than a shipped one** (SPEC.md §2.5.3.3.1):
its blob is one sector longer (`BOOT2_KNOBSEC`, and the canary's memory offset
moves with it so the file sector does not), and its window has the 1,024-byte
`DSK_OVLPAD` (a kern_small knob build puts the mouse probe there, kern_big's
arrangement). Neither reaches a shipped byte.

`.ovl`'s bound is the window: docs/plans/retired/KERN-SMALL-CUT-PLAN.md §7 is why
`kern_small`'s two-sector FAT window could not be taken until the clock ladder
was gated out of that half. `tools/os88ovlchk.py` is the gate for both, and
rule 2e is the one that bit: nothing in `.ovl` may be called after the mount,
checked against `kmain`'s own order — `xm_boot_x` was, the machine far-called
into a FAT table, and `sch_switch`'s canary caught the wreckage.

**It is one assembly, and that is the whole trick.** A separate build would
not know where `cpu_tier` or the `snd_*` words live; because the overlay is a
section of the same source, every kernel symbol resolves and — because it
runs with **DS = `KERNEL_SEG`** — every data reference executes as it did in
`.text`. The contract is `CS = the blob's segment` (or `FAT_SEG`), `DS =
KERNEL_SEG`, `SS = LOW_SEG`, with one sharp edge: **the overlay may not reach
its own labels through DS** — its strings are `cs:`-addressed and NASM will
not warn about one that is not. `clock.inc`'s split was derived rather than
eyeballed: everything reachable from `clk_init`, minus everything reachable
from the six symbols called from outside the module, is movable by
construction; five helpers both halves use cannot move.

`.boot2` is declared `start=0 vstart=0`: the blob is one segment and every
label in it is an offset from its base, so `[spl_fseg]` reaches the loader,
the splash and the overlay's blob half alike. Offset 0 is a `jmp boot2_entry`
emitted at the declaration, because the overlay's blocks and `splash.inc` are
assembled ahead of `boot/boot2.asm`, which is included at the foot.

### The third boot-only home: `.boot3`

SPEC.md §2.9.15 (docs/plans/completed/BOOT3-PLAN.md). KERNEL.SYS's LAST section, read
with the kernel after the splash is up rather than ahead of it as the blob
is, landing under the blob at a constant segment (`B3_SEG`; on kern_big
`VGABUF_RAM`, over `.vgabuf`'s RAM and the lift) and given back at
`mem_unblob_x` with the blob. So it is the blob's lifetime without the
blob's price - the blob's every byte delays the first splash pixel, and on
kern_big its 13 sectors were full until wave 4 took the blob back to its
purpose and to 7 sectors on every kernel (below).

**`.boot3` is NOT `.cold`**, and the two names will be confused the way
`.cold` and `.boot2` are: it costs **boot RAM and load time, never a
resident byte**. What it costs is (a) its packed sectors in stage 2's tail,
after the bar - `t_blobruns --tail N` prices them, in the fast tier - and
(b) once it outgrows the floor of 96 paragraphs under the blob, the blob's
DERIVED lift (SPEC.md §2.9.15.3): 512 bytes of boot RAM a step, which guard
5 counts. `kernsize`'s `boot3` line is the room left before that step (523
bytes at wave 0, 16 at wave 1 on kern_big) and its `boot` line carries the
boot arena at 128KB.

**Every kernel has it since wave 1** (MEASURED, this tree's maps):

| kernel | `.boot3` | where | lift (paragraphs) | `.boot2` it took from the blob |
|---|---|---|---|---|
| kern_big, kern_emu | 1,042 bytes (wave 0's 535 + `hb_probe_x`, `as_boot` and `font_init`) | `VGABUF_RAM` 0x17DA | 96, the floor | 6,478 -> 5,974 (-504) |
| kern_small | 1,441 (`font_init` and OVBCALL's six bodies) | `.cold`'s end, 0x0EB7 | **160** | 4,745 -> 3,310 (-1,435) |
| kern_mega | 1,010 (`hb_probe_x`, `font_init`, `mega_wrprobe`, `mega_gateb`, the three `cfx_` bodies) | `KERN_END` 0x2140 | **160** | 6,709 -> 5,713 (-996) |

(`kernsize`'s figures, which leave out the KZIP-only loader.)

The big
review's canary fix, boot-7 and item E then took the shipped blob down **21
bytes on kern_big, kern_emu and kern_mega and 32 on kern_small** (MEASURED off
the maps: kern_big 6,148 -> 6,127 of 6,656; kern_small 3,495 -> 3,463 of
5,632; kern_mega 5,887 -> 5,866 of 7,168; docs/plans/completed/BOOT3-PLAN.md 16.6).

**Wave 2 took the SYSTEM.CFG reader and the boot driver loader** -
`drv_boot_x` and its cone, `bxf_sync`, a KGO pair of `.boot3`'s own - out of
the blob on kern_big, kern_emu and kern_mega, and SYSTEM.CFG's buffer
`ovc_buf` with them into `.boot3b`, the section's nobits scratch on a linear
512-byte boundary (MEASURED, the shipped KZIP maps):

| kernel | `.boot3` (+ `.boot3b`) | lift (paragraphs) | the blob (of its sectors) | boot arena | KERNEL.SYS |
|---|---|---|---|---|---|
| kern_big | 1,042 -> 2,754 (+ 926: a 414-byte pad, 512 of buffer) | 96 -> **224** | 6,127 -> **4,489** (-1,638) of 6,656 | 24,064 -> 22,528 at 128KB | 85,648 -> 87,200 (168 -> 171 sectors) |
| kern_emu | 1,042 -> 2,755 (+ 925) | 96 -> **224** | 6,244 -> 4,605 (-1,639) of 7,168 | 23,552 -> 22,016 at 128KB | 86,304 -> 87,872 (169 -> 172) |
| kern_mega | 1,010 -> 2,670 (+ 914) | 160 -> **256** | 5,866 -> 4,281 (-1,585) of 7,168 | 508,928 -> 507,904 at 640KB | 116,832 -> 118,400 (229 -> 232) |

What stays in the blob is what reads the blob's CS or what `kmain_o` also
calls (the status line and the driver titles, `xm_boot_x`, the adapter
switch's instance, two doors); SPEC.md §2.9.15 lists it. The heap's boot floor is
the blob alone now, `BOOT2_PAD`, and `BOOT2_RES` is gone: the buffer it
counted is under the blob, inside the lift. Guard 5's headroom at 128KB
falls with the lift, 2,048 bytes: kern_big 22,016 -> 19,968, kern_emu
21,504 -> 19,456 (the arena falls 512 less, the floor's 512 coming back).
Stage 2's `int 13h` count is unchanged on every disk (`blobruns`). kern_small
has no SYSTEM.CFG reader and is byte-identical.

**Wave 3 relieved `.ovl`** on kern_big, kern_emu and kern_mega: the clock
ladder whole (`clk_init` to `clk_bcd`, 1,782 bytes), `sch_idle_start` (35),
`vid_ctx_init` (63) and `mem_init_x` (78) left the window half, and `wm_init`
(34) left the blob, all for `.boot3` (MEASURED, the shipped KZIP maps):

| kernel | `.ovl` (of 5,120) | `.boot3` (+ `.boot3b`) | lift (paragraphs) | the blob | boot arena | KERNEL.SYS |
|---|---|---|---|---|---|---|
| kern_big | 5,119 -> **3,161** (1 -> 1,959 spare) | 2,754 -> 4,746 (+ 982) | 224 -> **352** | 4,489 -> 4,456 of 6,656 | 22,528 -> 20,480 at 128KB | 87,200 -> 87,248 (171 sectors, unchanged) |
| kern_emu | 5,119 -> **3,161** | 2,755 -> 4,747 (+ 981) | 224 -> **352** | 4,605 -> 4,572 of 7,168 | 22,016 -> 19,968 | 87,872 -> 87,904 (172) |
| kern_mega | 5,118 -> **3,160** (2 -> 1,960 spare) | 2,670 -> 4,662 (+ 970) | 256 -> **384** | 4,281 -> 4,248 of 7,168 | 507,904 -> 505,856 at 640KB | 118,400 -> 118,448 (232) |

KERNEL.SYS does not grow by the bytes moved: they were in the packed stream
already, and the zeros they leave in `.ovl` pack to almost nothing. What
grows is `.boot3`'s end, so the lift steps four times (2,048 bytes of boot
RAM; guard 5's headroom at 128KB 19,968 -> 17,920 on kern_big, 19,456 ->
17,408 on kern_emu), which wave 4's shorter blob is planned to give most of
back. kern_small keeps all of it in `.ovl` (`OVSCALL`, SPEC.md §2.5.3.2) and
is byte-identical.

**Wave 4 took `.boot2` back to its original purpose, on every kernel**
(SPEC.md §2.9.14.2): `kmain_o` itself, the boot's adapter switch and its KGO
pair, `xm_boot_x`, `vx_boot_x` and `vx_blk`, kern_emu's `vmm_boot_x`, the
Dock's boot geometry and kern_small's desk-grid copy moved to `.boot3`, and
`BOOT2_SECS` fell to **7** on all four. `kmain`'s call is `call
B3_SEG:kmain_o` and `dkb_geom`'s `call B3_SEG:ovl_dock_geom` - 5 bytes for
`SPLGATE1`'s 9 each - and with its last two sites `spl_gate` went: **−22
bytes of `.text`** on kern_big, kern_emu and kern_mega, −18 on kern_small,
no rung crossed on any of them (and the bytes are still real). MEASURED, the
shipped KZIP maps:

| kernel | resident | the blob | `.boot3` (+ `.boot3b`) | lift (paragraphs) | boot arena | KERNEL.SYS |
|---|---|---|---|---|---|---|
| kern_big | 96,768 (`.text` −22, no rung) | 4,456 of 6,656 -> **3,296 of 3,584** | 4,746 -> 5,847 (+ 905) | 352 -> **416** | 20,480 -> **22,528** at 128KB | 87,248 -> **84,704** (171 -> 166 sectors) |
| kern_emu | 96,768 | 4,572 of 7,168 -> **3,311 of 3,584** | 4,747 -> 5,949 (+ 803) | 352 -> **416** | 19,968 -> **22,528** | 87,904 -> **84,912** (172 -> 166) |
| kern_mega | MEGA_RESIDENT 62,976 (`.text` −22) | 4,248 of 7,168 -> **3,213 of 3,584** | 4,662 -> 5,637 (+ 1,019) | 384 -> **448** | 505,856 -> **508,416** at 640KB | 118,448 -> **115,360** (232 -> 226) |
| kern_small | 58,880 (`.text` −18) | 3,463 of 5,632 -> **3,102 of 3,584** | 1,441 -> 1,803 | 160 -> **320** (the page term) | 62,464 -> **61,952** | 55,136 -> **53,424** (108 -> 105) |

The blob's six (seven) sectors back outweigh the lift's two steps on kern_big,
kern_emu and kern_mega, so the arena GROWS by 2,048 bytes there - the blob
ends lower (kern_big 0x1B000 -> 0x1A800). On kern_small the lift's **page
term** (SPEC.md §2.9.15.3) moves the blob onto the 64KB DMA page at 0x10000,
where it is read in two calls instead of three: 512 bytes of its 128KB boot
arena for one `int 13h` before the bar. Every byte of it is boot RAM; 0 is
resident.

**Wave 5 took the keyboard mouse's pointer half out of the resident footprint**
(SPEC.md §9.6.7, §2.8.8): `kbm_tab`, `kbm_key`, `kbm_btn`, `kbm_rclick`,
`kbm_move`, `kbm_p5spend`, `kbm_ui` and `kbm_post` are `.boot3m`, a module
image after `.boot3` in KERNEL.SYS, which `kbm_adopt` copies into a 512-byte
`MEM_K_MOD` claim at `kmain_o`'s end **only when no pointer has spoken**, and
which `mou_hotplug`'s `.have` drops when one first does. This is the one
place in the boot-only homes where something OUTLIVES the drop - as a heap
claim, on one class of machine - so it is the exception to "`.boot3` costs no
resident byte" and says so: the image is never run where it lies (rule B9),
and its claim is heap, a mouseless machine's only standing cost. MEASURED,
against the commit before:

| kernel | static resident | a mouseless machine | `.boot3` + `.boot3m` | lift (paragraphs) | KERNEL.SYS |
|---|---|---|---|---|---|
| kern_big | **−346** (`.text` −364, `.bss` +12, `.cold` +6): `KERN_SIZE` 96,768 -> **96,256** | one 512-byte granule: **+166** net | 5,847 -> 6,372 | 416 -> 448 (`HEAP_SEG` fell 32, so the blob's floor stays 0x1A800) | 84,704 -> 84,864 (166 sectors either way) |
| kern_emu | −346, no rung crossed (96,768) | +166 | 5,949 -> 6,484 | 416 -> 448 (floor 0x1A800 -> 0x1AA00: 512 of the 128KB arena) | 84,912 -> 85,088 (166 -> 167; emu.img's read is 7 calls either way) |
| kern_mega | **−352 conventional**: `MEGA_RESIDENT` 62,976 -> **62,464** | 512 conventional until `mega_enter`, then above 1MB (0) | 5,637 -> 6,165 | 448 -> 480 (floor stays 0x23E00) | 115,360 -> 115,536 (226 sectors) |
| kern_small | **−346**: `KERN_SIZE` 58,880 -> **58,368** | +166, on the 128KB machine | 1,803 -> 2,388 | 320 -> 352 (the page term holds the blob at 0x10000) | 53,424 -> 53,568 (105 sectors) |

No `int 13h` call was added on any shipped disk (`t_blobruns`): kern_big's
packed tail grew 160 bytes inside the sector it already ended in, with 128 of
that sector left - the 360KB and 720KB disks still read KERNEL.SYS in 11
stage-2 calls with no sector to spare.

Resident: 0 bytes on every kernel, in every wave but wave 4's −22/−18 and wave 5's −346 (−352 on kern_mega). The lift's two steps on kern_small cost
1,024 bytes of its 128KB boot arena (63,488 -> 62,464) and of guard 5's
headroom (60,928 -> 59,904); kern_mega's 1,024 of a 640KB floor. The blob
keeps its length on every kernel until wave 4 shortens it, so the bytes are
slack inside its sectors.

A body goes there with `B3SECT` and is called with `B3CALL`; it calls back
into the blob with `B2CALL`. Rules B1-B9 of `tools/os88ovlchk.py` are the
fences (SPEC.md §2.9.15.4); the one that matters when spending is B2: **a
body the first tick reaches cannot go there** - it is still packed then.

---

## Cold code: resident, but not in the segment

The overlay works because its code is transient. Most kernel code is not:
the file manager has to be there whenever a window is clicked. `.cold` is a
second code segment, resident for the whole session, that `KERN_CODE_MAX`
cannot see — `COLD_PARA` is its size rounded to 512 with no slack (to the
PARAGRAPH on a `LADDER_PACK` kernel, SPEC.md 2.10.9, where only `KERN_END`
rounds to 512), nothing is copied and nothing is reserved. It shares the overlay's contract exactly:
**CS = `COLD_SEG`, DS = `KERNEL_SEG`**, so every data reference in a cold
module is unchanged because the data did not move. Its tenants and their
sizes are the `.cold` column of the generated table and are stated nowhere
else.

Modules went cold in sets that call each other, so a call inside the set
stays near and only the ones that leave it pay a shim; growing the set makes
what is already in it cheaper. The second round was steered by the segment
reading 65,065 of 65,536 and asked "what is cold in cadence" — a double-click,
a mount bounded by a floppy at ~24 ms a sector, a boot, a claim, a drive-zone
click — and the deliberate non-candidates matter as much: the drawing
primitives and both ISRs on cadence, `splash.inc` and `viddet.inc`
structurally, because they must be inside the image's opening sectors.

Four rules hold it up, `tools/os88ovlchk.py` refuses the build on each, and
every one describes something that assembles cleanly and runs wrong:

- **Data stays in `.text`.** DS is still `KERNEL_SEG`, so a string or table
  that moved with its code is read at the wrong segment. A module with data
  islands toggles sections around each.
- **Nothing may take a kernel segment from `CS`.** `push cs`/`pop es` and
  `[cs:x]` are the two spellings; a cold module's CS is `COLD_SEG`.
- **A `.text` table of cold pointers is fine only if cold code alone
  dispatches through it.** A table `.text` dispatches through must name the
  resident thunk, not the `_x` body.
- **A macro argument is a call site.** `OSAPI_SLOT dskw_dfree` near-calls its
  argument from inside the macro, and the checker had to be taught the cell
  macros to see it.

The wiring is `cw_*` shims outward and resident thunks inward, the thunk
keeping the public name and the body taking an `_x` suffix, so no caller
outside a cold module changed; SPEC.md §2.6.1 is where a far entry ends in
`retf` and the thunk in the middle is deleted. `wm_pkgcall` sets DS from
`W_SEG`, the wrong contract for cold code, which is why window callbacks go
through thunks rather than through the window record. A far call costs two
extra bytes of stack per crossing; the cold modules are UI-task code, so that
lands on task 0's 512 and not on a worker's slice.

### `.cold` moves, and the VGA rung under it

`.cold` names no segment of its own (SPEC.md 2.10.2), so it can run anywhere
a copy of it can be put: in a 5150's ROM, in the HMA, and - on kern_big -
**slid down over the VGA rung** (SPEC.md 2.10.9). The rung, `.vga`, is code
only a VGA or an EGA runs, placed between LOW and `.cold` and INSIDE the
kernel's 64KB window, so `.text` near-calls it as before. A machine with
neither card slides `.cold` down over it at boot and the heap floor falls by
it: 2,048 bytes at build 474. Three things follow for anybody spending
memory here:

- **The window is shared now.** `.text`, `.bss`, the FAT window, LOW and the
  rung all have to sit inside one 64KB, because the rung is near-called;
  `kernsize`'s `window` line is the headroom, and it is a tighter figure
  than `KERN_CODE_MAX`'s.
- **A VGA-only body belongs in `.vga`**, behind a run-time test that keeps
  a machine with neither card out - `tests/vgarefs.txt` registers every way
  in, and `%ifdef GFX_VGA` is not such a test (kern_big defines it on every
  machine).
- **The rung may not name `.cold`'s segment.** The slide re-points only the
  words in the kernel's own list (`cfx_tab`, in `.boot3`), and
  `tools/os88cfx.py` refuses a build with one in the rung; a `.text` shim
  makes the far call instead.

---

## The levers that move both guards

`.cold` and the overlay relieve the segment. Nothing relieves the footprint
except doing less, and there are three shapes of doing less, each with a
worked example:

**A PACKAGE on the system disk** — the Task Manager (SPEC.md §28). It read
`sch_cycles`, `sch_tasks`, `inst_tab`, `mem_tab` and seven assembly-time
constants of this ladder directly, because it was kernel code and could;
§20.9's four snapshot cells are the API that replaced that, added FIRST with
the module still built in, so the API was proved sufficient while a debugger
could still reach the code. Net: −5,380 on `KERN_CODE_MAX`, −5,120 on
`KERN_BUDGET`, and the memory it uses is spent only while the window is open.
The cost is that opening it needs a working disk and ~8KB of heap on the
machine where something is already wrong, and the failure is a notice naming
the reason rather than a silent one (§47 rule 3).

**An ON-DEMAND MODULE** (§2.8, `kernel/mod.inc`) — kernel code cut out of
`KERNEL.SYS` into a file, read into a heap claim when the feature is asked
for and freed when it is done: `CTRL.DRV`, `FORMAT.DRV`, `DISKOPS.DRV`
(which carries the compressor too, §20.15.3), on `kern_big` `HIBER.DRV`,
`DOCK.DRV` and `EXTD.DRV` (§30.5, §39.19.6 - the second held for as long as
the desktop is extended rather than for one action), and on `kern_small`
`FILECP.DRV` and `FDLG.DRV` too. What stays resident is the menu item, the greying predicate and the
thunks (one 4-byte far-pointer slot per ENTRY the module declares, SPEC.md 2.8.1). A feature qualifies
when the system disk is already required to use it, or can be required
without interrupting what the user was doing. **What the mechanism refuses**
is in docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md: `mod_need`'s own
transitive cone (assoc had to be GATED, not moved), and a layer with 33 entry
points called from everywhere (diskw) - which since SPEC.md 2.8.1 is no longer
a CAP, only 132 bytes of slots and a far call at every site. A module's DATA must stay in `.text`,
because `DS = KERNEL_SEG` is the whole of how it reaches anything.

**An OVERLAY DRIVER** — the screen saver (§79, `SAVER.DRV`, `DRVC_OVL` like
`XMEM.DRV` and `HDDTOOL.DRV`): read into a heap claim when the idle period
runs out. It is the right lever where the thing is mostly DATA — a sine
table, mode state, vertex lists, strings and shared `os88ui.inc` control code
— because an overlay owns a segment and every byte of it is on the floppy,
where a module would have charged all of it to the segment nobody can raise.
The kernel keeps 113 bytes of `.text`, 6 of `.bss` and 250 of `.cold`.

So the question to ask of a candidate is not *"is this code that need not be
resident"* but **"how much of it is data, and can it be reached through a
segment of its own?"** — and the close negotiation (§75) is the same lesson
one level down: built in the kernel it was 1,291 bytes across three rungs;
split so that the kernel keeps only what needs kernel state (`W_ONCLOSE`,
`OSAPI_WM_CLOSE`, the side table — 222 bytes) and the alert lives in
`apps/os88ui.inc` behind `%define OS88UI_ALERT`, it costs each including
package 607 bytes of its own image and the kernel no rung at all.

---

## "My buffer has to be in bss because a driver points at it" — measured

Two packages have grown their own segment to feed a driver, and the second
(`apps/ftpd`'s second staging buffer, SPEC.md §77.41) is an *optimisation*
buffer. This is the price list for lifting the rule; **it is not landed.**

**The rule is four instructions in one macro.** `OSAPI_XSTUB` is `push ds /
push es / push ds / pop es`, so ES = the caller's DS on entry to
`drv_pkg_call_x`, which never reads or writes ES itself — the segment flows
straight through to the driver. It is a *default*, not a guard; there is no
memory protection on an 8086. And only one of a package's two consumers has
the restriction: the file cells (`OSAPI_FILE_APPEND` / `WRITE` / `READ_AT`)
are N stubs that restore the caller's ES explicitly and take any segment
already; `OSAPI_DRV_CALL` is an X stub and overwrites it.

**Lifting it costs one more table slot pointing at `drv_pkg_call_x`** through
an ordinary `OSAPI_SLOT`, which does not touch ES: 8 bytes of API table, no
footprint change measured, three deliberate gates firing (the table-length
assertion, `api-abi`'s alias rule, `checkdocs` wanting a §), and zero blast
radius because it is a new cell. Drivers already cope — `ETHER.DRV` banks
`[eth_useg]` at `eth_pkg`'s door and holds nothing across calls.

**Why the default should stay.** ES on entry to every package callback is
`KERNEL_SEG` (CLAUDE.md); a package that opts into the segment-taking cell
and forgets to set ES points a receiving driver verb at the kernel, silently.
So the shape is an added cell, never a changed one, and the claim behind it
must be PINNED (§66's default) or a compaction moves it under the driver.
What it would buy is `ftpd`'s second stage as a refusable heap claim; what it
would not is Tracker's ring, which is already granted out of the driver's own
staging pool (`OSAPI_SND_STREAM` verb 7, §34.6) — the grant model is the other
answer for anything a single driver consumes.

---

## History

| change | budget | footprint |
|---|---:|---:|
| before any of this (v1.0.20260728) | — | ~107 KB |
| `.fartext` retired, the ladder derived, buffers trimmed, kernel at 0x0060 | 64 KB | 63.5 KB |
| `.lowbss` migration + 256-byte task stacks | 79 KB | 76.5 KB |
| the Task Manager becomes a package on the system disk (§28) | 79 KB | 69 KB |
| the five file modules into `.cold` (§2.6); the budget meets the fixed boot sector and the sector moves to the top of RAM (§2.7) | 80.5 KB | 78 KB |
| the kernels split, `kern_small` for the 128KB machine (docs/history/KERN-SPLIT-PLAN.md) | 92 KB each, then apart | — |
| `KERN_BUDGET` moves 1–35 | 64 → 119.5 KB (big), → 105 KB (small) | — |
| kernel size passes 2 and 3 (docs/plans/completed/HANDOFF-KERNEL-SIZE-P2.md, -P4.md) | unchanged | −5,632 (big) |
| rule 3 makes big's budget DERIVED; `MIN_RAM_KB` per configuration | big 126.5 KB | — |
| kernel size pass 4 (docs/plans/completed/HANDOFF-KERNEL-SIZE-P5.md): resident sections −4,661 big / −2,646 small, the segment −3,384 big | unchanged | −5,120 (big, 105,984), −3,072 (small, 71,168) |
| `kern_small` stops supporting VGA, on-demand `FILECP.DRV`/`FDLG.DRV`, the two-sector FAT window (docs/plans/completed/KERN-SMALL-CUT-BUILT.md) | small 105 KB | small 76.5 KB |
| the budgets reset (2026-10-11): resident 100KB big / 64KB small, both boot on 128KB, 2KB branch grace | big 98.5 KB, small 62.5 KB | big 95.5 KB, small 61.5 KB |
| Sticky Apps' kernel half (SPEC.md 110.6): `OSAPI_CLK_GET` on both, the Sticky App row's boot relaunch on kern_big - big/emu `.text` +6 `.cold` +116, small `.text` +6 `.cold` +32, no rung crossed; `CTRL.DRV`'s settings core 5 → 6 sectors | unchanged | unchanged |
| Sticky App v2's desk layer, wave 1 (SPEC.md 11.103, 110.6): big/emu `.text` +104 `.cold` +154 `.bss` 0, small `.text` +12 (the two cells) `.cold` 0, no rung crossed - kern_big image 79 / cold 197 left, kern_emu image 326 / cold **73**, kern_small image 303 / cold 65; the first MAKE crossed kern_emu's cold rung and was rewritten (SPEC.md 110.9); DOCK.DRV +24 | unchanged | unchanged |
| Sticky App v2's desk layer, wave 1's review fixes (SPEC.md 110.9): MAKE fenced by the load, IF_DESK on the returned window, a widget's show and hide promoting nobody - big/emu `.text` +28 `.cold` +18, small 0; no rung crossed - kern_big image 51 / cold 179 left, kern_emu image 298 / cold **55** | unchanged | unchanged |
| Sticky App v2's desk layer, wave 2 (SPEC.md 11.103.6-7, 110.9): the posted drag and the hover edge, big/emu `.text` +46 (`[cur_hovw]` two of them) `.cold` +54 `.bss` 0, kern_small byte for byte unchanged; no rung crossed after wave 1's review fixes - kern_big image **5** / cold 125 left, kern_emu image 252 / cold **1**: the next resident byte on either crosses a rung | unchanged | unchanged |
| Sticky App v2's desk layer, wave 2's review fixes (SPEC.md 11.103.6, 110.9): the DRAG post names its window and the pick-up honours a desk one only - big/emu `.text` +5 `.cold` -1, small 0 (`.grow_box` moved above `.mdown` to keep `je short .title_bar` in reach, for nothing); no rung crossed - kern_big image **0** / cold 126 left, kern_emu image 247 / cold **2**. `CTRL.DRV` is padded past a KB boundary when its bss would not fit its claim (SPEC.md 2.8): no resident byte, every fitting build byte-identical | unchanged | unchanged |
| Sticky App v2's widget treatment, wave 3 (SPEC.md 110.11, 5.12.8): `os88stik.inc`'s `STIK_WIDGET` and `os88gfx.inc`'s `GFXE_TEXT` / `GFXE_BITS` - package source, **0 resident bytes**: `tools/kernsize.py` byte for byte unchanged on kern_big, kern_emu and kern_small (kern_big image **0** / cold 126 left, kern_emu image 247 / cold **2**, kern_small image 303 / cold 65). What it costs a Sticky App is ~2.8 KB of its own image (SPEC.md 110.6) | unchanged | unchanged |
| Sticky App v2's Desk Calendar, wave 4 (SPEC.md 110.3, 110.9): the calendar as three cards on the include, `os88stik.inc`'s `stik_redraw` - package source, **0 resident bytes**: `tools/kernsize.py` byte for byte unchanged on kern_big, kern_emu and kern_small (kern_big image **0** / cold 126 left, kern_emu image 247 / cold **2**, kern_small image 303 / cold 65). `DESKCAL.O88` 13,168 -> 18,336 bytes of image, 16 clusters on the 360 KB system disk (11) | unchanged | unchanged |
| Sticky App v2, blessed at the completeness pass (SPEC.md 110.10's W5): the whole of v2 against the v1 baseline is big/emu `.text` **+183** `.cold` **+225** `.bss` 0 and small `.text` **+12**, no rung crossed on any kernel - kern_big image **0** / cold 126 left, kern_emu image 247 / cold **2**, kern_small image 303 / cold 65; `tools/kernsize.py --bless` run on all three. `DESKCAL.O88` 18,912 bytes of image after the v4 review, 16,117 on disk | unchanged | unchanged |
| feature/dia merged onto main `b47de145` (SPEC.md 110, 11.103), NOT blessed: the whole Sticky App kernel half against main's baseline is big/emu `.text` **+190** `.cold` **+344** `.bss` 0 and small `.text` **+18** `.cold` **+32** - main's size pass had left kern_big and kern_emu with **0** bytes of cold rung, so both CROSS it (75 -> 76 steps, footprint +512: big 98,816 -> 99,328 of 100,864, emu 99,328 -> 99,840); kern_big image 22 left, kern_emu image 275 left; kern_small no rung crossed (image 382 / cold 54 left). An owner's decision, not a build fix | unchanged | +512 (big, emu) |
| **the owner ACCEPTED one 512-byte `.cold` step on kern_big and kern_emu (2026-10-15)**, with `DESK.DRV`, the desk layer's code as an on-demand module (SPEC.md 11.103.10): `osapi_wm_desk_x`'s MAKE/DRAG/RELEASE, the hover edge's body, `wm_show_desk` and `fdlg_top_x`'s desk arm into the image (`MOD_DESK` 7, 4 slots, 235 bytes, a 1 KB claim held from the first QUERY until restart); `stik_boot` stays resident (SPEC.md 110.4, 110.9). Against the merge: big/emu `.text` **-3** `.cold` **-163** `.bss` **+16**. Against main `b47de145`: big/emu `.text` +187 `.cold` +181 `.bss` +16, small `.text` +18 `.cold` +32 (unchanged by the cut). Cold rung 75 -> 76 steps on big and emu, **331** bytes left in it; kern_big image **9** left (212 on main), kern_emu image 262; kern_small no rung crossed (image 382 / cold 54). Footprint big 98,816 -> **99,328** of 100,864 (3 steps spare), emu 99,328 -> **99,840** (2 spare). No second step, no image rung, `KERN_BUDGET`/`KERN_CODE_MAX` untouched. Blessed on all three. The 360 KB system disk: 343 of 354 clusters, 11 left (12 before) | unchanged | +512 (big, emu), accepted |
| Sticky App module-cut review fixes, INSIDE the accepted step (SPEC.md 11.103.10): `desk_need` saves and restores `drv_vol_cwd`/`drv_vol_drv` round `mod_need MOD_DESK`, because the load's bracket nests inside `sc_open`'s and the pair is one static (a relaunched widget left the machine in `STIKAPPS`, or mounted on B:); the loader's step 5 calls it for an `OS88_F_DESK` package BEFORE the region claim, so the pinned 1 KB lands above the widget, not under it; QUERY's thunk calls it. big/emu `.cold` **+23** (desk_need 24, the step-5 call 3, the thunk -4), `.text`/`.bss` 0; cold **308** left in the accepted 76th step on both; kern_big image **9** left, unchanged; kern_small byte for byte unchanged. No rung crossed on any kernel. Blessed on all three | unchanged | unchanged |
| feature/dia merged onto main `70df8a99` (#249's `OSAPI_THM_SET` at `0x0214`; the Sticky App cells move to `0x0475`/`0x047B`/`0x0481`, SPEC.md 20.3), NOT blessed: against main's own baseline the Sticky App kernel half is big/emu `.text` **+187** `.cold` **+204** `.bss` **+16**, small `.text` **+18** `.cold` **+32**. Main's #249 had left kern_big's IMAGE rung at **9** bytes (49,143 of 49,152), so kern_big CROSSES it, 96 -> 97 steps (49,346, 318 left), ON TOP of the accepted cold step (75 -> 76, 308 left): footprint 98,816 -> **99,840**, +1,024, 2 steps spare. kern_emu crosses only the accepted cold step (image 262 -> 59 left; footprint 99,328 -> 99,840). kern_small crosses nothing (image 391 -> 373, cold 86 -> 54). **The image step is the owner's decision**: 194 bytes of `.text`+`.bss` off kern_big un-cross it | unchanged | +1,024 (big), +512 (emu) |
| **the owner decided "cut first, else accept" for that image step (2026-10-15), and the cut reached it: the step was NOT taken.** SPEC.md 76.14.14.1 moves #249's theme set path - `thm_set` (158 B), `api_thm_set_x` (33) and `thmv_reap_x` (32) - into `.cold`, leaving the 6-byte `api_thm_set` thunk the 8-byte SLOT cell needs, two new 4-byte shims (`cw_dock_force`, `cw_wm_su_drop_all`) and deleting `cw_thm_set`; `menu_force`'s one store is written inline. Against the merge: big/emu `.text` **-209** `.cold` **+229**, kern_small byte for byte unchanged (no theme). Against main `70df8a99`: big/emu `.text` **-22** `.cold` **+433** `.bss` **+16**, small `.text` +18 `.cold` +32. kern_big image **15** left (main 9) - no image step; cold **79** left in the accepted 76th step on big and emu - no second cold step; kern_emu image 268; kern_small image 373 / cold 54. Footprint big 98,816 -> **99,328** (3 steps spare), emu 99,328 -> **99,840** (2 spare): the accepted cold step and nothing else. `KERN_BUDGET`/`KERN_CODE_MAX` untouched. Blessed on all three | unchanged | +512 (big, emu), accepted |
| Locator's Sticky Apps menu (SPEC.md 110.12), NOT blessed: `STIKMENU.DRV` (`MOD_STIKM` 8, 2 slots, 3,222 bytes on the disk, a 7,473-byte image and an 8 KB claim from the press to the act) - resident, the `Sticky Apps` title and its two set entries, `menu_track`'s three-instruction test, `CMD_STIK` and its handler, the module's row and name, the two cold thunks; and the Sticky App CARD's step in both clear-prefix ladders (flags bit 7, all three kernels). Against main `a123653b` built alongside: big and emu `.text` **+72** `.bss` **+8** `.cold` **+47**, small `.cold` **+8**. No rung crossed: kern_big image 352 -> **272**, cold 125 -> **78**; kern_emu image 93 -> **13**, cold 125 -> 78; kern_small image 429, cold 54 -> 46. The 360 KB system disk 345 -> 349 of 354 clusters, then 346 with Mines off it (SPEC.md 24.3.1.3) | unchanged | unchanged |
| VESA, the packed display (SPEC.md 120), NOT blessed: `VID_VESA` and the `VIDEXT` hooks at every planar body, `vx_boot_x` in `.cold`, the mouse ISR's private stack doubled to 256 for the driver's `int 10h` (120.3.3), the four-row Display page, `OSAPI_GFX_BLITD` at `0x0224` - kern_big `.text` **+562** `.cold` **+247** `.lowbss` **+128** `.bss` +5 `.boot2` 0 against main, the image rung crossed ONCE (`KERN_SIZE` 98,304 of 100,864, 2,560 spare), the cold rung at 98 bytes left; `NOVIDEXT=1` assembles the kernel without the hook at `.text` +16 `.cold` +101 against main (the class byte, Force Color's test in `vgcf_boot`, the fsx caps row), so the hook itself is `.text` 546 / `.cold` 146; kern_small assembles none of it and is byte for byte unchanged. The renderer is `VESA.DRV`, 3,712 bytes on the disk, an 8 KB claim, loaded only when `SYSTEM.CFG` asks (51.3) | unchanged | big +512 |
| Desktop wallpaper (SPEC.md 136), NOT blessed: `WALL.DRV` (`MOD_WALL` 12, one slot, 7,152 bytes, claimed while a wallpaper is shown) - resident, `thm_desk`'s eight-byte door and `OSAPI_GFX_DESK`'s carry (136.5, 136.5.1), `desk_bpat`'s slot test, the module's row, name and slot, `'WP'`. kern_big and kern_mega **+41** (big image 262 -> 221 left; mega image 210 -> 177, cold 54 -> 46), kern_small 0. kern_emu crossed its rung (16 left) and the owner chose a size pass (D6, SPEC.md 136.10.1): -46 of its own VMware pointer code, KERN_SIZE 95,232 with the ladder ending exactly on the rung. And **`MOD_MAX_KB` 17 -> 18** (the owner, D7, 2026-11-24, SPEC.md 136.10.2): a bound on a module's image + bss, so 0 resident bytes and no claim grows - it lets kern_mega's `CTRL.DRV` carry the compact Wallpaper page. **Merged with main `7befd0c6d` (2026-11-30)**: main's kernel size pass 21 left room, so D6's pass was dropped (main's `vmmouse.inc`/`sched.inc` byte for byte); against main the wallpaper is kern_big +40 (251 left, KERN_SIZE 94,720), kern_emu +64 (110 left, 94,720), kern_mega image **8 left** (50,176; cold 245, low 32 left; resident 61,440), kern_small 0 (451 left, 56,832); `MOD_MAX_KB` is main's 30 on the `KERN_BIG` builds and the owner's 18 on kern_small. **Merged with main `492027cb4` (#410 Joystick, 2026-11-30)**: kern_mega's image rung was crossed by 11 (50,187 of 50,176; main alone 22 left) and the owner chose a size pass (D10, SPEC.md 136.10.1): -16 in `mega.inc` (`mega_dsimg`/`mega_csdata` share their tails, `mega_capon` stores `DS`, `mega_capoff`'s tail), image 50,171 with **5 left**; kern_big 190 left, kern_emu 110, kern_small 451; and `MOD_MAX_KB` **30 -> 31** on the `KERN_BIG` builds (the owner, D11, SPEC.md 136.10.2) for `CPWIDE.DRV`'s 31,116 / 31,112 / 31,146 (the joystick's driver pages and icons with the wide Wallpaper page): a bound, 0 resident bytes. **Merged with main `aa8551d8b` (#413 PC1 refresh, 2026-11-30)**: main's one `CFG_PC1` byte, no rung crossed - kern_big 189 left, kern_emu 109, kern_mega image **4 left** (50,172), kern_small 451; kern_big's `.boot3` lift steps 8,704 -> 9,216 (0 resident; SPEC.md 136.10.1) | unchanged | unchanged |

**The 35-move ledger of the old `KERN_BUDGET` figures is
docs/history/KERN-BUDGET-LEDGER.md** - per move, what was asked for, what was
granted, what spent the previous step and which kernel moved. It lived in
`kernel/kernel.asm`'s comments until the 2026-10-11 reset retired it. Every
move was a rung that filled, and the moves worth knowing the shape of are the
merges — 26, 27, 28, 30, 31, 33 and 34 — where two branches were each measured
against the guard alone and the union crossed it. docs/plans/completed/MEMORY-PLAN.md
is the narrative of how the ladder got here and what was rejected on the way.

### Size pass 2 gave five rungs back

Two size passes handed bytes back rather than spending them (the ledger has
no mechanism for that direction), and the pair of lessons is why they are
still here. Pass 2 uncrossed five rungs on big, and one was re-crossed by an
unrelated 228-byte branch against the 174 bytes the pass had left in that
rung before the merge landed — the amortised price of a byte, with real
numbers on it. Pass 3's bless then printed a `.lowbss` crossing for
`kern_small` that the pass had nothing to do with: 384 bytes the
worker-stack-slots merge had added without blessing. A merge that moves a
rung and does not bless is a rung charged to whoever blesses next. After the
two passes the SEGMENT bound on `kern_big` for the first time; the 2026-10-11
budget reset put the footprint back in front ("Which guard binds" above).

## Optional international keyboards

[The four-kernel comparison](reports/INTERNATIONAL-KEYBOARD-SIZE.md) records
the exact core and resident baseline for §9.16. `KEYBOARD.DRV` owns its
translator, layout tables, mutable state and CP850 provider in an optional
claim; no layout payload is part of the permanent kernel. Directory
mutations moved to the existing disk module (§18.5.3) to pay for the hooks.
Final integrated measurements, rather than allocation slack, decide the
no-growth gate.

**Three of them came back (2026-11-26, the owner's rule):** Rename, New
Folder and empty-folder removal are resident again on `kern_big`, `kern_emu`
and `kern_mega` - +282 bytes of `.cold` on big/emu, +306 on mega (above 1MB,
so `MEGA_RESIDENT` +0) - because a module is for the File Manager's UI-sized
jobs, not for a few bytes of file operation any package calls. The recursive
removal stays in the module, and `kern_small` keeps all four there: its heap
rung is locked and the three would be 250 bytes against 136 left (§18.5.3
has the per-body table).
