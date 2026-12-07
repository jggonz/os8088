# REGULUS-SPEC - Regulus Run's binding contract

**Status: Phases 0 to 3 built - combat (sections 8-16), the system and
subspace (17), system generation, the galaxy and the run (18); now `RR_ABI`
36 and `RR_SIMVER` 22 (`rrabi.inc`, `tools/rrsim.py`). Section 19 (ships,
the hold, credits, the save slots: Phase 4a) is a CONTRACT with host
references and no guest code yet; the references keep the guest's bytes
until its waves switch them (19.16). Each section names
the `RR_ABI` or `RR_SIMVER` at which it last changed; the plans' state is
docs/plans/REGULUS-PLAN.md, *Where we are*.** This is the contract between the spine and its
modules. `apps/regulus/rrabi.inc` is the same contract as
constants and macros; the two change together, and `RR_ABI` is bumped when
they do. Until the game merges nothing old is kept: a bump means "rebuild
everything" (docs/plans/REGULUS-PLAN.md 10.1).

The plans say why: [REGULUS-PLAN.md](plans/REGULUS-PLAN.md) (the whole game,
section 4 for this architecture) and
[REGULUS-COMBAT-PLAN.md](plans/REGULUS-COMBAT-PLAN.md) (Phase 1). This file
says only what is pinned. Cited as `REGULUS-SPEC N`. SPEC.md has no section
for the game yet.

What is NOT pinned yet, and is reserved for the agents that own it: the
interiors of TABLES and MODELS (SCENE is section 11, STATE and the input word
section 12) and Regulus-16's values. The recording's file is tools/rrsim.py's .RRC (section 15.4).

---

## 1. The pieces

| piece | file | what it is |
|---|---|---|
| the SPINE | `apps/regulus/regulus.asm` | segment 0 of `REGULUS.O88`: the identity, the launch claim, the module manager, the services, the one fullscreen bracket and its frame loop, the debug block. The only code that calls the kernel |
| a MODULE | `apps/regulus/rr*.asm` | one separately assembled part: code and the private data its loops run over, with a header and a verb table. Loaded into a SLOT |
| a SHARED SEGMENT | - | data only: STATE, SCENE, COMPOSE, TABLES, MODELS |
| the contract | `apps/regulus/rrabi.inc` | assembled into the spine and every module |
| the loader | `apps/os88pinto.inc` | `op_into`: one lazy part read and expanded into a segment the caller names (an SDK include, new with this game) |
| the budget gate | `tools/rrbudget.py` | run by `make regulus` before the package is stitched |
| the host probe | `tools/rrprobe.py` | reads the debug block and drives its mailbox on MartyPC |
| the bad-scene benchmark | `tools/rrbench.py` | 6.5's measurement: snapshots a build, runs the host-stepped fight on MartyPC's three machines, reports per stage |
| the exactness harness | `tools/rrexact.py` | 11.3's check: pins packets through SCENE and diffs what R3D drew against `rrrender` |
| the cockpit's art | `tools/rrpanel.py` | the cockpit's art SOURCE and its converter to per-adapter assets (section 13) |
| the system's reference | `tools/rrnav.py` | Phase 2's rules in the 8086's integer arithmetic (section 17): the system record, the sky, the nudge, the selection, the jump, interception; `--selfcheck` proves them |
| the portraits and comms | `tools/rrface.py` | the pilots' art (`apps/regulus/art/pilots/*.face`) and the comms (`apps/regulus/art/comms.txt`) into the ART, the package's last part, read into TABLES at the door (13.5) |

The modules so far: `rrvid.asm` (VID, slot V: two builds of the one source,
VIDH for Hercules - a lone Hercules's two pages, section 8.4 - and VIDC for
the CGA, section 13), `rrvp.asm`
(VP, slot V on a VGA or an EGA: section 8.3), `rr3d.asm` (R3D, slot W2:
section 11; four builds of the one source, R3D, R3DC, R3DP and R3DH, one a
format or a target - section 11.5), `rrflt.asm` (FLT, slot W1: section 12), `rrsnd.asm` (SND, slot
S: section 14), `rrshl.asm` (SHL, slot M1: section 15), `rrdbg.asm` (DBG,
slot X1: section 16), which is loaded only when it is asked for, and
`rrnav.asm` (NAV, slot M2: section 17), a STUB until Wave N4 (17.11).

## 2. Memory: slots and budgets

Everything is granted **once, at launch**, as the parts standard's carve
(SPEC.md 20.12): ten slots and five shared segments (and the topic store,
19.11.2, the table's last row; the module cache's rows until `RR_ABI` 70),
every one an `OP_ZERO` row of the spine's part table, so launch
reads no part and a refusal costs no disk and is said in a toast. After
launch the game asks the kernel for no memory. Rows, in order:

| row | what | KB | constant |
|---|---|---|---|
| 0 | slot **V** - `VID` (and its alternates VP, VIDC) | derived | `RRS_V` |
| 1 | slot **W1** - world simulation (`FLT`) | derived | `RRS_W1` |
| 2 | slot **W2** - world renderer (`R3D`, four builds) | derived | `RRS_W2` |
| 3 | slot **M1** - mode module (`SHL`); at a door, the scratch a DELTA's base is read into (7.5) | derived | `RRS_M1` |
| 4 | slot **S** - `SND` | derived | `RRS_S` |
| 5 | slot **X1** - `DBG`, in a DEBUG package only (16; 1KB, `OP_ZERO`'s least, in a release one) | derived | `RRS_X1` |
| 6 | slot **X2** - `REC` (not built: 1KB, `OP_ZERO`'s least) | derived | `RRS_X2` |
| 7 | slot **M2** - a mode module that runs BESIDE the world and M1 (`NAV`; later `MIS`) | derived | `RRS_M2` |
| 8 | slot **M3** - NAV's SCREENS (`SCR`, section 17.21) | derived | `RRS_M3` |
| 9 | slot **M4** - the hold's and the station's screens (`STN`, section 19.13; `RR_ABI` 39) - and the cockpit composer's at a door (13.2.1) | derived | `RRS_M4` |
| 10 | STATE | 10 (8 until `RR_ABI` 34) | `RRSEG_STATE` |
| 11 | SCENE | 2 | `RRSEG_SCENE` |
| 12 | COMPOSE | 16 | `RRSEG_COMPOSE` |
| 13 | TABLES | 8 | `RRSEG_TABLES` |
| 14 | MODELS | 37 | `RRSEG_MODELS` |
| 15..27 | the modules, `OP_SEG, OP_LAZY \| OP_COMP \| OP_SELF`, in the directory's order (`RR_ABI` 49): VIDC, VP (deltas), VID; R3DC, R3DP, R3DH (deltas), R3D; FLT, SND, SHL, NAV, SCR (a delta against NAV), STN - and DBG at 28 in a debug package (16). (Row 15 was the MODULE CACHE's until `RR_ABI` 70, 7.4; two rows until 49) | - | - |
| next | the ART (13.5), `OP_ASSET, OP_LAZY \| OP_COMP \| OP_SELF`: read into TABLES at the door | - | - |
| next | the panel TEXT (17.12, Wave N6), the same kind: read into MODELS at the door | - | - |
| next | the PROPS (11.6, Wave N7, `RR_ABI` 23), the same kind: read into MODELS at `RRP_OFF` (16KB) at the door | - | - |
| next two | the cockpit composers (13.2.1), the same kind: read into slot M4 at the door | - | - |
| next four | the TOPICS (19.11), the same kind: read at a door into the topic store | - | - |
| last | THE TOPIC STORE (19.11.2), `OP_ASSET, OP_ZERO` | derived | `RR_TOPICS_KB` |

Slots M2, M3 and M4 are the last slots (numbers 7, 8 and 9) so that no
other slot's number moved when each arrived; the shared segments follow the
slots in the part table (and moved a row each time: no module names a row).

**`RR_ABI` 49** (7.4, 7.5, 16): the launch claim **298 -> 259KB** and claim +
spine **314 -> 275KB of the 454KB ceiling**, 179KB of headroom (MEASURED,
`make regulus`, the same tree before and after): the cache's row 0 (NAV, SCR
and DBG, 38KB) gone - NAV and SCR are PIN in their own slots, DBG is a debug
package's - slot M1 +2KB (28 -> 30: the R3D base it holds at a door, 29,781
bytes with the loader's room, 7.5), X1 4 -> 1KB (no DBG). The spine +111
bytes (image +119, bss -8). A debug package (`make RRDEBUG=1`) is 3KB more:
262 + 16 = 278KB.

**`RR_ABI` 70** (7.4): **the module cache is gone** - its one row (24KB)
held a second copy of STN, there only because the cockpit composer is read
into STN's slot M4. STN is resident in M4 like every other module, read
back there at a run's entry (kern_big) or by its first load's return door.
MEASURED, `make regulus`, the same tree before and after: **the launch
claim 291 -> 267KB and claim + spine 308 -> 284KB of the 454KB ceiling, 170KB
of headroom**; the spine's image 11,707 -> 11,191 bytes (-516: the cache's
directory, fill, room, eviction and copy gone, `rr_ckstn` +51) and its bss
5,330 -> 5,204 (-126).

### 2.1 The layout is DERIVED, not kept (`RR_ABI` 34)

The owner (2026-12-07): *"Take what it needs, only, and when we need more,
grow it - and if we start getting close to a 'this 64k segment is actually
getting full and it NEEDs to be 64k' then we plan how to break it up ahead
of time."* So no number in the layout is a budget somebody keeps:

- **A slot is its largest occupant's NEED, rounded up to the next KB.** The
  need is the larger of the module's image + bss and its image +
  `RR_LOAD_ROOM` (1,536: the slot is `op_into`'s read buffer, 7.2). The KB
  is the carve's own unit (an `OP_ZERO` row is whole KB), so the margin is
  the rounding and nothing more - 0 to 1,023 bytes, and an edit that
  crosses no KB line does not even reassemble the spine. A slot no module
  is built for (X2) is 1KB, `OP_ZERO`'s least. `tools/rrbudget.py --emit`
  reads the modules' headers and writes `build/rrgen/rrlayout.inc`
  (`RRS_*_KB`), only when it changes; **only the spine includes it**. No
  module may depend on its own slot's size (rule: a module reaches nothing
  past its own bss), so a size change is not an ABI change and bumps
  nothing; the gate refuses a spine assembled with a table these modules
  disagree with (a stale `rrlayout.inc`).
- **A module that grows gets a bigger slot at the next build**, and the
  launch claim moves with it. The table below is what `make regulus` prints
  every build, so the growth is visible.
- **Shared segments stay hand-sized** (their interiors are contracts, in
  `rrabi.inc`), and get the same line: used, size, idle, and what is in
  them - **but STATE** (`RR_ABI` 53): its interior offsets are contracts,
  its SIZE is derived like a slot's - FLT's scratch end (which follows the
  RUN block: `RRST_PRIV` is derived in `rrabi.inc`) rounded up to a KB,
  written as `RR_STATE_KB` into `rrlayout.inc` (12.3).

**The gate fails only at a REAL limit** (the owner: *"fail at 52KB just
means it's a 52KB limit instead of a 64KB one"*): a module's need, a shared
segment's contents, a cache row or the spine no longer fitting its 64KB
segment; the launch claim and the spine over the ceiling (2.3); a stale
layout; and the correctness checks it always made (a module's header and
ABI, a direct far call - a kernel cell - in its listing, the cache's fill
for every machine, 7.4; the ART and the PROPS). **It WATCHES** - a `WATCH`
mark in the table and a line under it naming what would have to be split -
any one segment's worth past **40KB**: a module's image + bss, a shared
segment, a cache row, the spine. 40KB of 64 leaves 24KB, four times what
R3D, the largest module, grew between `RR_ABI` 11 and 34 (25,967 -> 31,482
bytes): years of notice to plan a split (the overall plan's 4.7 playbook) at
a time of the owner's choosing, never a refusal. The 75%/90% per-slot lines
and `RR_SPINE_MAX` (16KB) are gone: the spine is counted at its own size and
fails only past its segment.

`RR_ABI` 34 history in one line: the slots were hand-kept budgets sized for
growth (220KB of them at `RR_ABI` 31, every one 30-40% idle; the re-tunes of
`RR_ABI` 17, 27, 28 and 31 grew W2, V, M1, M2, M3 and the cache by hand).

### 2.2 The table, and the memory map (`make regulus`, `RR_ABI` 34)

*The tables below are `RR_ABI` 34's. Since then 11.3.3's true perspective
grew R3D and `RR_ABI` 36 made it resident (7.4): today `make regulus`
prints slot W2 35KB (R3DK 35,647 bytes, the largest), slots 140KB, the
cache 38 + 1KB, and **a launch claim of 243KB + the spine's 10 = 253KB of
the 454KB ceiling** - the build's own print is the current table.*

| slot | KB | occupant(s): need (image + bss, or image + 1,536) | idle at the largest |
|---|---|---|---|
| V | 14 (20 at `RR_ABI` 31) | VID 14,265; VP 12,927; VIDC 11,171 | 71 |
| W1 | 18 (28) | FLT 17,719 (image 16,183 + the loader's room) | 713 |
| W2 | 31 (44) | R3DK 31,482; R3DH 30,674; R3DP 30,529; R3DC 28,882 | 262 |
| M1 | 19 (32) | SHL 18,623 | 833 |
| S | 10 (12) | SND 9,700 | 540 |
| X1 | 4 (16) | DBG 3,722 | 374 |
| X2 | 1 (8) | (nothing: REC is not built) | 1,024 |
| M2 | 21 (32) | NAV 21,441 | 63 |
| M3 | 18 (28) | SCR 17,752 | 680 |
| **slots** | **136** (220) | | |

**The map, machine by machine** (bytes in use of each block as that machine
runs it - a slot's occupant's image + bss, COMPOSE's frame or its 256-byte
header, the cache's images; the launch claim is one shape on every machine,
2.2.1):

| block | KB | CGA | VGA, EGA | a lone Hercules | Hercules + colour |
|---|---|---|---|---|---|
| slot V | 14 | VIDC 11,171 | VP 12,927 | VIDH 14,265 | VIDH 14,265 |
| slot W1 | 18 | FLT 16,699 | FLT 16,699 | FLT 16,699 | FLT 16,699 |
| slot W2 | 31 | R3DC 28,882 | R3DP 30,529 | R3DK 31,482 | R3DH 30,674 |
| slot M1 | 19 | SHL 18,623 | = | = | = |
| slot S | 10 | SND 8,493 | = | = | = |
| slot X1 | 4 | DBG 3,657 (when loaded) | = | = | = |
| slot X2 | 1 | - | - | - | - |
| slot M2 | 21 | NAV 20,002 | = | = | = |
| slot M3 | 18 | SCR 17,752 | = | = | = |
| **slots, used of 139,264** | 136 | 125,279 | 128,682 | 130,973 | 130,165 |
| STATE | 10 | 7,130 + FLT's scratch | = | = | = |
| SCENE | 2 | 1,550 | = | = | = |
| COMPOSE | 16 | 15,356 | 256 | 256 | 15,356 |
| TABLES | 8 | the ART 6,303, the glyphs 512 | = | = | = |
| MODELS | 28 | the TEXT to 6,144, the PROPS 8,162 at 16,384 | = | = | = |
| cache row 0 | 40 | R3DC, DBG, SCR: 39,968 | R3DP, DBG, SCR: 40,720 | R3DK, DBG, SCR: 40,352 | R3DH, DBG, SCR: 40,448 |
| cache row 1 | 20 | NAV 19,920 | = | = | = |
| **the launch claim** | **260** | | | | |
| the spine's region (image + bss) | 10 | 9,842 | = | = | = |
| **claim + spine** | **270 of the 454 ceiling: 184KB of headroom** | | | | |
| free heap at the door, MartyPC's 640KB machines, no driver (`RRI_FREE`) | | **274.5KB** (125.0 at `RR_ABI` 31) | 274.5 (125.0; the XT's VGA) | 277.0 (127.5) | - |

What the claim spends idle, the largest occupant of each slot counted: 4,560
bytes of slots in KB rounding and X2's 1KB; about 15KB of COMPOSE on a VGA, an
EGA and a lone Hercules (2.2.1); 752 to 1,568 bytes of the cache's rows;
STATE's 3,110 beyond the run block before FLT's scratch; SCENE's 498; MODELS'
4,126; TABLES' 1,377 between the ART and the glyphs. From `RR_ABI` 31: slots
220 -> 136KB (2.1, and 2KB of D's glyphs), the cache 128 -> 60KB (7.4),
STATE +2KB, the ceiling 440 -> 454 (2.3) - **the claim 410 -> 260KB and the
headroom 20.5 -> 184KB**.

| shared segment | size | used | what |
|---|---|---|---|
| STATE | 10,240 | 7,130 + FLT's scratch from `RRST_PRIV` 9,216 | the sim block, the scenario, the recording ring and its start state, the system record, NAV's scratch, the RUN block (5,440..7,129: 2,086 bytes free before FLT's scratch; 38 at `RR_ABI` 31, when `RRST_PRIV` was 7,168 and STATE 8KB) |
| SCENE | 2,048 | 1,550 | the packet, the instruments, the panel, the link (`RRSL`, its last region) |
| COMPOSE | 16,384 | 15,356 | the dirty lists and the 1bpp/2bpp frame (8.2) |
| TABLES | 8,192 | 6,303 | the ART |
| MODELS | 28,672 | 24,546 | the panel TEXT (to 6,144), the console form's save-under, the PROPS (8,162 at 16,384) |

STATE grew by 2KB for the galaxy plan's next stories: Phase 3 left the RUN
block (`RRRN_SIZE` 1,690) 38 bytes short of FLT's scratch, and the RUN
block's `run_hooks` (factions, missions, meta: Phases 4-6) are 32 bytes. FLT's
scratch moved up with `RRST_PRIV`, which FLT places itself (`SCV`); nothing
saved or recorded holds an offset at or past it (`REGULUS.RUN` saves the
block up to `run_nodes`; `.RRC` holds no STATE offset).

**Two things held twice** (found 2026-12-06; `RR_ABI` 34 did the first):

- **The kernel's 8x8 glyphs: held ONCE now** (13.4). They were copied by
  `RRSV_GLYPHS` into the bss of the video module, SHL, SCR and DBG, 512
  bytes each; the door now copies them once into TABLES' last 512 bytes
  (`RR_GLYPH_OFF`, after the ART, which needs that room only while its read
  runs) and the service is retired. 2,030 bytes of bss gone (VID, VIDC, VP
  504 each, SHL 512, SCR 512, DBG 502) for 41 bytes of code in the video
  module, 13 in DBG, none in SHL or SCR (their reads got shorter): slot V 15
  -> 14KB, X1 5 -> 4KB, M1 and M3 under a KB each but no line crossed. The
  price: VID and DBG fetch a character's eight rows through `rr_glyph8`
  (rrabi.inc's `RR_GLYPH8`: DS to TABLES, `rep movsw` of four words into an
  8-byte buffer of their own - about 250 cycles, ~50 us a character
  against a cell's ~900 us, PREDICTED from the instruction counts, not
  measured), SHL swaps DS for each row's byte of its title letters, SCR
  reads through ES.
- **`rrnav.py`'s tables (`rrnav.inc`, 2,085 bytes) in both NAV's and SCR's
  images: LEFT, and why.** As a part read into a shared segment they would
  save about 2KB of SCR's slot and the cache, but every table read in NAV's
  tick (`nv_cosq`, `nv_atan`, `nv_ease`) is DS-relative today and would pay a
  segment override (2 cycles and a byte) and a segment load per routine -
  not free in the tick, which is what the owner's bar was. The shared
  arithmetic (`rrnavm.inc`, 845) and R3D's geometry (`rrgeom.inc`, 54) stay
  duplicated as code is (section 3, rule 5).

### 2.2.1 COMPOSE per machine: weighed, NOT built (`RR_ABI` 34)

COMPOSE's frame (`RR_COMP_PIX` 256 to `RRD_LRECT` + 1,020: about 15KB) is
drawn only where R3D composes: CGA (R3DC) and a Hercules beside a colour
card (R3DH). A VGA or an EGA (R3DP, VP's pages) and a lone Hercules (R3DK,
the hidden page) use its first 256 bytes alone - the dirty list, `RRD_HSEG`,
`RRD_DREW`. So 15KB of the claim is idle on those two machines. **What
stands in the way is the order of events**: the carve is granted when the
package LOADS, before its window exists, and the adapter is known only at a
door (`OSAPI_FSX_CAPS` on the window's display) and can change between two
doors (a window moved to another display: `rr_cfor`). The part table cannot
size a row after that, by the standard's own rule (SPEC.md 20.12.4: no
`OP_LAZY | OP_ZERO` - a lazy scratch part is `OSAPI_MEM_CLAIM` with extra
steps; `OP_OPT` is refused or granted at launch, not by adapter).

What it would take: COMPOSE's frame as an `OSAPI_MEM_CLAIM` made at the door
on a machine that composes (and given back at a door that does not), its
256-byte header kept in the carve; the claim's word in `rr_segd` and
`rr_rlist` (a selector on kern_mega, its paragraph in a real-mode bracket),
declared movable with a `ret` proc (nothing holds a word inside it between
doors), and a refusal at the door - a machine that launched may not find
16KB at a later door, a failure the game has not had since everything moved
into the launch claim. About 60-100 spine bytes. What it buys: 15KB of free
heap on a VGA, an EGA and a lone Hercules - and **nothing under the ceiling**,
which the composing machines bind (the owner: "not really getting us total
RAM to develop with"). Left for the day the VGA machine's free heap is the
question.

### 2.3 The ceiling

**The ceiling is 454KB** (440 until `RR_ABI` 34), on a free heap MEASURED
(2026-12-06) on the machine the owner named as the one to assume: 640KB,
kern_big, with SOUND.DRV (no Sound Blaster buffers), the hard-disk driver,
ETHER.DRV (no active buffers) and the joystick driver loaded.

| | KB |
|---|---|
| the arena (the heap, `mem_base`..`mem_top`), VGA | 544.0 |
| JOYSTICK.DRV 11.0, ETHER.DRV 18.5, SOUND.DRV 6.0, HDD.DRV 4.5, a kernel module's stub 0.5 | 40.5 |
| **free with the kernel's purgeable caches shed** | **503.5** |
| the directory read-ahead window (`MEM_P_DIRW`), as that boot took it | 31.5 |
| free with the read-ahead kept whole | 472.5 |
| the read-ahead the game COMMANDS at its door: `RR_RAHW` = 4 chunks of 4.5KB (below) | 18 |
| **the ceiling**: 504 less that read-ahead (18) and a margin (32) | **454** (440 = 504 - 32 - 32 while the whole read-ahead was kept) |

How it was taken: QEMU's `pc` (MartyPC has no network card), `-m 1M`, an
OPL2, an NE2000 at 300h, a blank 32MB IDE disk, a 1.44MB system disk whose
`SYSTEM.CFG` wants the four drivers (the `DW` record, bits 0, 1, 4 and 13:
SPEC.md 51.5), read with `tools/heapmap.py` once the desktop was up. All
four drivers were resident (QEMU has no game port; JOYSTICK.DRV stays
loaded). What the kernel holds beside them is PURGEABLE: the read-ahead is
given back the moment a claim wants its room and is asked for again only
when twice its size is free (docs/KERNEL-MEMORY.md), so it SHRINKS UNDER
PRESSURE to nothing - which is why the ceiling keeps 32KB back for it
rather than counting on it. The margin is for what that boot did not have: a
mounted hard-disk volume's FAT window, a Sound Blaster's buffers. The same
arena on MartyPC's 640KB machines with no driver: 544 to 546KB.

`tools/rrbudget.py` holds the ceiling (`CEILING_KB`, written as `FREE_KB -
READAHEAD_KB - MARGIN_KB`, `READAHEAD_KB` from its `RAH_CHUNKS`) and fails
the build when the launch claim and the spine pass it, or when the spine's
`RR_RAHW` is not the width it keeps room for. It counts the spine at its own
size rounded up to a KB.

**The read-ahead: does the game's own reading gain from it?** (the owner,
2026-12-07: *"When we do a read in fullscreen (say to swap out a module)
would we be using a read method that is sped up by the read ahead cache? If
not, that is room we can also end up using."*) **Yes - up to four chunks.**
A part is read whole by `op_into` (`OSAPI_FILE_READ_AT`), and SPEC.md
18.95.1 sends a request that covers a whole chunk past the cache; but the
parts are packed back to back and begin and end mid-sector, so each read's
first and last sectors, the next part's head on the same track, the FAT and
the directory are exactly the short probes the cache serves. Measured
(MartyPC's 5150, CGA, the 360KB disk, the FDC's read commands - each an
`int 13h`, about 400 ms - with the door commanding the width through
`OSAPI_DSK_CACHE`, a build a width, 2026-12-07):

| chunks at the door | 0 | 1 | 2 | 3 | **4** | 5 | 7 | AUTO |
|---|---|---|---|---|---|---|---|---|
| the first door (the fill: 8 module parts, the ART, the TEXT, the PROPS) | 33 reads, 15.8 s | 33, 16.1 s | 25, 13.9 s | 19, 11.1 s | **19, 11.1 s** | 19, 11.2 s | 19, 11.2 s | 18, 10.7 s |
| a return door (one module part: NAV) | 7, 4.5 s | 7, 4.4 s | 5, 3.7 s | 6, 4.3 s | **5, 3.8 s** | 5, 4.0 s | 5, 3.6 s | 5, 3.9 s |
| F10: `REGULUS.RUN` saved (4 sectors written) | 5 | 5 | 2 | 2 | **2** | 2 | 2 | 2 |
| F9: the recording written (5 sectors) | 3 | 3 | 0 | 0 | **0** | 0 | 0 | 1 |

(Every write is the same 4 or 5 sectors at every width; the reads around it
are the FAT and the directory. The run's LOAD is at launch, before any door
has commanded anything: 2 reads, 18 sectors, with the package's own.) AUTO
is one read better at the first door only because it does not RE-SOLVE: a
commanded width drops the cache and takes it again (18.95.8), losing what
the package's launch had just read. So the door commands **4** (`RR_RAHW`,
18KB): the knee, every operation at its best but for that one read, and the
ceiling keeps 18KB for it rather than the whole 32 - **13.5KB the game may
now claim**, 14 under the KB-rounded ceiling. At `.out` the door puts the
width back to `DSK_RAH_AUTO`: the caller owns that (18.95.8).

**At `RR_ABI` 34**, step by step: the slots derived (2.1) 410 -> 330KB; the
PIN modules resident in their slots and the cache derived (7.4) -> 262KB;
the glyphs once (2.2) -> **260KB** (slots 136, shared segments 64, the cache
40 + 20) **and the spine 10: 270 of the 454KB ceiling, 184KB of headroom**
(20.5 at `RR_ABI` 31, when the claim was 410, the ceiling 440 and the spine
counted at its 16KB budget). NOT run: the game on the QEMU machine the free
heap was measured on (a `SYSTEM.CFG` wanting the four drivers is a disk this
tree has no tool to write); the door's `RRI_FREE` on MartyPC's machines is
the map's last row.

## 3. The five rules a module lives by

1. **No `OSAPI_*`.** Every kernel call is the spine's. A module asks the
   spine (section 5). `os88api.inc` may be included for constants.
2. **No module-to-module call.** The spine sequences modules; they meet only
   in the shared segments. Any module can therefore be absent or replaced.
3. **Nothing through CS.** No `cs:` override, read or write, anywhere. Under
   kern_mega's protected mode a module's code and data are two selectors.
4. **No banked segment.** A segment is read from the context block at the
   moment of use (`mov es, [rr_ctx + RRC_COMPOSE]`). The spine rewrites
   every loaded module's block whenever a segment could have changed, and a
   real-mode bracket on kern_mega changes all of them (section 6).
5. **No boundary in a loop.** A far call across a boundary is ~280 cycles
   (derived in docs/plans/completed/WIREARENA-PARTS-PLAN.md). The budget is
   16 crossings a frame; `RRDB_CROSS` counts them.

## 4. A module

### 4.1 The header (`RRH_*`), at offset 0 of the module's segment

```
+0   db 'RRM1'      magic
+4   db id          RRM_*
+5   db abi         RR_ABI
+6   db slot        RRS_*: the slot it must be loaded into
+7   db nverbs
+8   dw image       bytes of image: exactly the part's length
+10  dw bss         bytes the loader zeroes after the image
+12  dw ds_cell     WRITTEN BY THE SPINE: the module's own data segment
+14  dw ctx         offset of the context block
+16  dw verb...     near offsets, nverbs of them
```

A module is assembled with `org 0` and no relocation. Its source:

```nasm
    cpu 8086                        ; in the file itself: t_asmrules reads it
%include "rrabi.inc"
    RR_MODULE RRM_VID, RRS_V        ; id, slot
        RR_VERB vid_init            ; 0 INIT
        RR_VERB vid_exit            ; 1 EXIT
        RR_VERB vid_info            ; 2 INFO
        RR_VERB vid_selftest        ; 3 SELFTEST
        RR_VERB vid_present         ; 4.. the slot class's verbs
    RR_VERBS_END                    ; emits rr_ctx, the context block
    ...code and data...
my_var  equ rr_image_end + 0        ; bss: an equ chain off rr_image_end
    RR_MODULE_END 2                 ; bytes of bss
```

### 4.2 Verbs

Verbs 0-3 are every module's: `RRV_INIT` (after every load; CF=1 refuses and
the slot is emptied - with AX = `RRE_READ` when a file it needs could not be
read, which the door says as "insert the disk": 6.1; while `RRDF_RESUME` is
set an INIT LEAVES shared state as it stands: 7.4), `RRV_EXIT` (before the slot is reused and when the
bracket ends), `RRV_INFO` (AX = the module's version word), `RRV_SELFTEST`
(CF=0 passed).

Verbs from `RRV_FIRST` (4) belong to the **slot class**, not to a module:
whichever module occupies the slot answers them.

| slot | verb | in | out |
|---|---|---|---|
| V | `RRV_V_PRESENT` 4 | - | COMPOSE's dirty list copied to the card |
| V | `RRV_V_HUD` 5 | - | at most one instrument redrawn (section 13.3) |
| V | `RRV_V_PICK` 6 | AX = FSX caps mask, DX = `VID_*` kind, CX = attempt | AL = an `FSXM_*` to try; CF=1 no more |
| V | `RRV_V_SETUP` 7 | DX:SI -> the kernel's `FSI_*` block, CX = the mode's `RRMF_VSET` (8.1) | `RRC_GEOM` of its own context filled, and the cockpit drawn when CX is not 0; CF=1 cannot |
| V | `RRV_V_OPTS` 8 | - | the options record changed: apply it (5.4; `RRO_NOFACE`, 13.5) |
| W1 | `RRV_W1_TICK` 4 | AX = the input word | one simulation tick |
| W1 | `RRV_W1_FRAME` 5 | - | the SCENE packet written |
| W2 | `RRV_W2_DRAW` 4 | - | COMPOSE and its dirty list written |
| M1, M2 | `RRV_M_TICK` 4, `RRV_M_FRAME` 5 | as W1's | a mode module's tick and its frame: M1's a menu or the shell's part of a flight, M2's the system (section 17) |
| V | `RRV_V_PANEL` 9 | - | RESERVED (17.12): no V answers it |
| S | `RRV_S_SERVICE` 4 | AX = rate periods since its last call, every one (1 .. any) | AX = periods it may sleep through (section 14.2) |
| S | `RRV_S_HUSH` 5 | - | every voice keyed off now: a gap the spine cannot service through follows (section 14.2) |
| W1 | `RRV_W1_OPTS` 6 | - | the options record changed: apply it (5.4) |
| S | `RRV_S_OPTS` 6 | - | the same, SND's |
| X1, X2 | `RRV_X1_TAP`, `RRV_X2_TAP` 4 | AL = an `RRT_*`, AH = the stage (section 9) | - |

Every verb the frame loop calls also receives **DX = the tick counter (low
word) and CX = the frame counter (low word)**.

### 4.3 The register contract of a verb (binding)

On entry, by FAR call from the spine:

- **DS = the module's own data segment** (its image at DS:0, its bss after).
- **CS = the module's code segment.** In real mode it equals DS. Under
  kern_mega's protected mode it is a different selector with the same base.
- **SS:SP = the UI task's stack, and SS is not DS.** `[bp+n]` addresses the
  stack; a stack address is never dereferenced through DS. Keep frames
  small: the stack is the kernel's task stack with the bracket on it.
- **ES is undefined.** Load it from the context block.
- AX, CX, DX, SI and DI are the verb's arguments. **BX and BP are not
  passed** and are undefined.
- DF = 0, interrupts on.

On exit: `RETF`, with SS:SP as entered and DF = 0. AX and the flags are the
verb's answer. Every other register, ES included, is the module's to
clobber; the spine restores its own DS.

A verb never calls a verb, and never changes the mode or loads a module
itself: it queues a request (`RRSV_MODREQ`, `RRSV_MODEREQ`) that the spine
carries out between frames.

### 4.4 Calling a module: `rr_mcall` (spine only)

`BL` = a slot, `BH` = a verb; AX, CX, DX, SI, DI pass through. Out: the
verb's AX and flags; BX, CX, DX, SI, DI, BP and ES are clobbered; DS is the
spine's again. **CF=1 with AX = `RRE_NOVERB`** when the slot is empty or has
no such verb, so a stage whose module is absent costs a compare.

It is addressed by SLOT, not by module id (a deviation from the plan's
wording): the loop's stages are slot-class verbs, and a module id is only
what the loader is asked for.

The transfer is built as push/push/`RETF`, Wire Arena's `wa_rcall`: the
verb's offset is read through the module's own DS, the code segment through
the spine's DS, and nothing through CS.

## 5. The context block and the services

### 5.1 The context block (`RRC_*`, `RRC_SIZE` bytes at `rr_ctx`)

Zeros in the module's image; filled by the spine after a load, after the
mode set, and first thing inside the bracket.

| offset | field |
|---|---|
| `RRC_STATE` 0, `RRC_SCENE` 2, `RRC_COMPOSE` 4, `RRC_TABLES` 6, `RRC_MODELS` 8 | dw: the shared segments |
| `RRC_SVC` 10 | dd: the spine's service entry (offset, segment) |
| `RRC_SDS` 14 | dw: the spine's data segment |
| `RRC_GEOM` 16 | `RRG_SIZE` (32) bytes: the adapter geometry record |

`RRC_SDS` is also how DBG reaches the debug block: `RR_DBG_OFF` in that
segment.

### 5.2 Services

```nasm
    RR_SVC RRSV_TONE        ; mov ah, n / push [rr_ctx+RRC_SDS] / call far [rr_ctx+RRC_SVC]
```

DS must be the module's own at the call. AH is the service number, so a
byte argument rides in AL. **A service keeps every register but AX and the
flags.** A service never calls a module - but slot S, which is a LEAF: the
sound poll (`RRSV_SNDPOLL`) runs its `SERVICE`, and the two disk services
run its `HUSH` before they reach the kernel (section 14.2). SND itself
calls neither, so the nesting is one deep.

| n | service | in | out |
|---|---|---|---|
| 0 | `RRSV_FREAD` | DS:SI = a NUL 8.3 name, ES:DI = a buffer, CX = its bytes | CF=0 AX = bytes read (the whole file); CF=1 AX = `FERR_*` |
| 1 | `RRSV_FWRITE` | DS:SI = a name, ES:DI = bytes, CX = count | creates or replaces; CF=1 AX = `FERR_*` |
| 2 | `RRSV_MODREQ` | AL = a module id, or `RRQ_UNLOAD` \| a slot | queued for the frame's end; CF=1 queue full. A module already in its slot is no request, CF=0 (`RR_ABI` 19: a load re-INITs it) |
| 3 | `RRSV_MODEREQ` | AL = a mode row | queued likewise |
| 4 | `RRSV_TONE` | BX = Hz (0 off), CX = ticks | CF=1 refused |
| 5 | `RRSV_RAND` | - | AX = a COSMETIC random word (the spine's own generator; never feeds STATE) |
| 6 | `RRSV_TRACE` | BX = a word | left in `RRDB_TRACE` |
| 7 | `RRSV_PANIC` | AL = an error | recorded in `RRDB_ERR`; the game leaves the bracket |
| 8 | `RRSV_QUIT` | - | the game leaves the bracket after this frame |
| 9 | `RRSV_GLYPHS` | ES:DI = `RR_GLYPH_BYTES` (512) | RETIRED at `RR_ABI` 34: answers CF=1. The glyphs are copied once a door into TABLES at `RR_GLYPH_OFF` (13.4); until then this copied the kernel's 8x8 glyphs for 32..95 (`OSAPI_FONT_GLYPHS`) at INIT |
| 10 | `RRSV_SNDINFO` | - | AL = `RRSNI_*`, AH = the chip (section 14.1). No kernel call |
| 11 | `RRSV_FMCLAIM` | - | the FM chip's channels 0..7 (OPL2 mode); CF=1 refused |
| 12 | `RRSV_FMREL` | - | every channel off, the chip given back |
| 13 | `RRSV_OPLW` | DS:SI = CX `{register, value}` pairs | ONE `SNDV_OPLW`; AX = pairs written, CF=1 AX = `SNDE_*` |
| 14 | `RRSV_SNDWAKE` | BL = an `RRSEG_*` (0FFh none), DI = an offset | slot S's wake word (section 14.2) |
| 15 | `RRSV_KEY` | - | AX = the caller's next key of the key queue (int 16h's AX), 0 none: slot M3 (M2 until `RR_ABI` 17) has a place of its own in the queue and every other caller M1's, told by the caller's DS (section 6.2) |
| 16 | `RRSV_SETINP` | BX = an input word | every later TICK stage of this tick receives it (the demo, 15.3) |
| 17 | `RRSV_INFO` | - | AX = the offset of the spine's INFO record (`RRI_*`, below) in its data segment (`RRC_SDS`). No kernel call |
| 18 | `RRSV_PAGE` | AL = a display page, `\| RRP_NOW` (80h) for no wait | `OSAPI_FSX_PAGE`: that page on the glass once the retrace has latched it (SPEC.md 53.10); with `RRP_NOW` (`FSXP_NOW`, SPEC.md 53.10.1) selected and returned at once - a Hercules shows it then, a CRTC at the next retrace, which `RRSV_LATCH` waits for. CF=1 refused (sections 8.3, 8.4) |
| 19 | `RRSV_SEGAT` | BX = a segment (the card's), CX = paragraphs | AX = a segment based there: the sum on a real-mode kernel and in a real-mode bracket, `OSAPI_SEG` `SEG_AT` re-aiming the spine's ONE window under kern_mega's protected mode, where a sum names another descriptor (rule 4) - so one such segment is live at a time; CF=1 none. VP's page 1 (8.3) |
| 20 | `RRSV_SNDPOLL` | - | the sound service point (section 14.2), from inside a module's long loop. No kernel call. Called through `RR_SNDPOLL`, never bare |
| 21 | `RRSV_OPTSET` | BX = an option (`RRO_*`), AL = its value | the options record (5.3) changed: `RRO_GEN` bumped, `RRO_DIRTY` set, `RRO_DEFS` cleared, and the slot classes' options verbs called once at this frame's end (5.4); CF=1 BX out of range. No kernel call: the file is written after the bracket |
| 22 | `RRSV_LATCH` | - | the last `RRP_NOW` flip has LATCHED: at once when no flip is pending or the spine's prediction says its retrace has passed, else `FSXW_VSYNC` - which returns as that retrace begins (section 8.3). A module calls it before its first write into the page a flip left |
| 23 | `RRSV_SNDCUE` | AL = a cue, `RRCUE_*` (NAV's `RF_*`: 1..7) | SND's control block's `RRSNC_CUE` = AL and SND's sleep ended, so its next service plays the cue's tone (section 14.3); nothing when slot S is empty. No kernel call (`RR_ABI` 21) |
| 24 | `RRSV_RUN` | AL = `RRRQ_SAVE`, `RRRQ_END` (ES:DI = the record's new META, 16 bytes) or `RRRQ_CONT` | the RUN RECORD at `RR_RUN_OFF` and `SYSTEM\APPDATA\REGULUS.RUN` (18.22): SAVE packs STATE's RUN block into it and writes the file, END takes the META SHL worked out and saves, CONT puts a LIVE record's run into STATE. A file write inside the bracket (`RRSV_DEFER` in a real-mode bracket on kern_mega: written after it). `RR_ABI` 29 |

**`RR_SNDPOLL`** (rrabi.inc) is the one-line poll a module puts in a loop
that can run longer than a rate period - a screen drawn whole, the
cockpit's art, the renderer between its objects. It reads the spine's
SOUND-DUE word (`RR_SDUE_OFF` in `RRC_SDS`, section 9) and calls
`RRSV_SNDPOLL` only when a period is owed, so it costs ~100 cycles when
nothing is and keeps EVERY register (the flags excepted). DS must be the
module's own there, as for any service. A poll that calls is a crossing
(rule 5); there is one a rate period at most.

The INFO record is what the spine learnt at the door and what it keeps for
the debugger, read in place (`RRI_SIZE` 24 bytes; a host finds it through
the debug block's `RRDB_INFO`):

| offset | field |
|---|---|
| 0 `RRI_FREE`, 2 `RRI_LARGE` | dw the heap's total free and its largest claim, paragraphs (`OSAPI_MEM_P` `MEMP_AVAIL` at the door; 0 if refused). The game claims nothing after launch, so they hold for the bracket |
| 4 `RRI_KIND` | db the `VID_*` kind `OSAPI_FSX_CAPS` answered |
| 5 `RRI_SND`, 6 `RRI_FM` | db `rr_sndf` (`RRSNI_*` less `SPKMUS`) and the chip, as `RRSV_SNDINFO` |
| 7 | db 0 |
| 8 `RRI_TDBG` | dd PIT counts spent inside X1's tap verb, added by the spine after every call; X1 clears it when it reads it (section 9) |
| 12 `RRI_CPARA` | dw 0 (the module cache's paragraphs filled until `RR_ABI` 70) |
| 14 `RRI_CREAD` | dw module parts read off the DISK since launch: at a door, and STN's at a run's entry on kern_big (7.4) |
| 16 `RRI_CLOAD` | dw 0 (loads the module cache answered, a copy, until `RR_ABI` 70) |
| 18 `RRI_CMISS` | dw loads of a module not resident, inside a bracket: each a return door (7.4) |
| 20 `RRI_CEVICT` | dw resident images forgotten (`RRMB_EVICT`) |
| 22 `RRI_DOORS` | dw brackets entered since launch |
| 24 `RRI_CRES` | dw loads a RESIDENT image answered (7.4) |
| 26 `RRI_TOPIC` | db the TOPIC the window holds, 0 none (19.11, `RR_ABI` 55) |
| 27 `RRI_TREAD` | db topic parts read since launch (wraps) |

Files resolve in the folder the game was started from. Files and the tone
are refused inside a real-mode bracket on kern_mega (section 6), except that
`RRSV_FWRITE` there answers CF=0 with AX = `RRSV_DEFER` (0FFFFh): the
request is kept - its bytes stay in the slot or shared segment they are in -
and the spine writes it after `OSAPI_FSX_RUN` returns, with a toast. One is
kept; a second replaces it. The spine knows the case without a kernel call:
CS and DS were two selectors at the door (the kernel runs protected) and are
one paragraph inside the bracket.

### 5.3 The options record and its file

The player's choices are ONE record the spine owns, `RRO_SIZE` (12) bytes at
**`RR_OPT_OFF` (178) of the spine's segment** - right after the sound-due
word (9), so a module reaches it through `RRC_SDS` as it reaches the debug
block, and a host tool finds it with no symbol map. Only the spine WRITES
it, through `RRSV_OPTSET` (a host: the mailbox's `RRMB_OPT`, 9). A module
reads it **when it changes, never in a frame** - at its INIT and at its
class's options verb - and APPLIES it to its own code and tables (5.4), so a
change takes effect on the next frame and an option that is off costs a
frame nothing.

| offset | field | values | read by |
|---|---|---|---|
| 0 `RRO_ILACE` | the backdrop interlaced (11.3.1) | 0 off, 1 on | FLT (`fl_optap`: `RRSF_ILACE` in the packet's flags), SHL's options page |
| 1 `RRO_DUST` | star dust particles | 0 = 16, 1 = 12 | FLT (`fl_optap`: `RRSC_NDUST`) |
| 2 `RRO_SOUND` | sound | 0 off (every voice keyed off, SND silent), 1 on | SND (`sn_optap`, 14.3) |
| 3 `RRO_MUSIC` | the songs | 0 off, 1 on | SND (`sn_optap`) |
| 4 `RRO_NOFACE` | the portraits' animation and the comms (13.5) | 0 ON (an older file's byte: its 0 changes nothing), 1 off | VID, VP (`vid_optap`) |
| 5 `RRO_FACET` | a backdrop prop's discs with fewer sides: a NEBULA's blobs only, an N-gon of 8/12/16 sides from ry 24/48 rather than 10/24 (`DISC_NRY_FACET`); a planet and a sun never (their limbs are the look) | 0 off (an older file's byte: its 0 changes nothing), 1 on | FLT (`fl_optap`: `RRSF_FACET` in the packet's flags), R3D (`r3_bddrawil`: patches `r3_dverts`'s two limits round the disc of a kind `r3_fckind` opts in; a future backdrop prop opts in by its byte there and in rrrender's `FACET_KINDS`), SHL's options page and in flight its F4 (`FAST NEBULA`, `sh_otab`) |
| 6..7 | room for more options | 0 | - |
| 8 `RRO_GEN` | bumped by every `RRSV_OPTSET` and `RRMB_OPT` | | a host, to see a change land |
| 9 `RRO_DIRTY` | changed since the file was read or written | | the spine, after the bracket |
| 10 `RRO_DEFS` | no file was read: the door sets the adapter's defaults | | the door |

**Every option is COSMETIC.** None reaches STATE's simulation block, its CRC
or a recording: the dust is R3D's to advance in SCENE from its own cosmetic
generator (11.3), FLT only asks for 16 or 12 of the packet's 32 particles,
and the backdrop and the sound read no tick. A recording made with any
options replays the same with any others (`rrsim.py play` has no notion of
them).

**The defaults**, with no file: the image's - interlace off, 16 particles,
the nebula's full sides (`RRO_FACET` 0, on every adapter), sound and music on, `RRO_DEFS` 1 - and the door, once, makes **the
interlace ON when the machine draws 1bpp** (the R3D build is `RRM_R3D`:
Hercules) and clears `RRO_DEFS`. A default is not a change: it marks
nothing for the file. A file, once written, holds the player's choice for
every adapter the game later meets.

**The file** is `SYSTEM\APPDATA\REGULUS.CFG` on the instance's own volume
(SPEC.md 19.9), through `apps/os88data.inc` - Clear Skies' shape
(`apps/skies/csset.inc`, SPEC.md 88.13.9): 12 bytes, `'RRO', 1` and the
eight option bytes. **Read once, in the entry proc** (`rr_oload`): a file of
another size or magic leaves the defaults standing, a value over 1 is
clamped to 1, and a good file clears `RRO_DEFS`. **Written after
`OSAPI_FSX_RUN` returns** (`rr_osave`, the door's way out, beside the
deferred flight save) when `RRO_DIRTY` is set: never inside the bracket, so
a real-mode bracket on kern_mega, which has no file write, needs nothing of
its own, and a flight never pauses for a disk. The first write is a full
one, every later one a single sector in place (os88data.inc). The game's
disks carry the folder (`make regulusdisk`: `$(APPDATAFOLDER)`).

**Where Clear Skies differs, and why this does not.** Its F-key settings are
deliberately temporary and only its Settings page's answer is kept (SPEC.md
88.13.9). Here the F keys and the options page change the one record and
both are kept: the options are few, each a toggle, and the owner asked for
options that persist. A machine switched off in flight loses that
bracket's changes: the file is written when the bracket ends.

### 5.4 Adding an option, and what an option costs when it is off

**The cost rule (binding).** An option that is OFF costs a frame NOTHING:
no instruction a row, a rectangle, a particle, a line or a sound service,
and no test a frame either - the frame an option's off state runs is the
frame there was before the option, instruction for instruction. The one
allowance, for a module that cannot do better, is ONE test a frame; none of
the four options takes it. An option is **applied when it changes**, by the
module it concerns, and what "applied" means is one of the mechanisms
below. The rule is kept by measurement, not by reading: `tools/rrbench.py
offcost` (the recipe at this section's end).

Why it is a rule: the options commit read the record where it was used and
carried a flag through the renderer, and with every option off a frame paid
1.8-2.0k cycles on Hercules and the CGA and 1.4-3.6k on VGA (6.5) - 0.5%,
for nothing on the glass, and each further option would have added its own.
Clear Skies' rule is the same (SPEC.md 88.13.5: *a key that changes what is
drawn costs the next frame and nothing after it ... carrying the options
costs a flight nothing*); it meets it with one store a key because its
settings are bytes its frame already read. Here a module reaches the record
only through another segment, so the store became a verb.

**How a change reaches a module.** `RRSV_OPTSET` (and the host's
`RRMB_OPT`) writes the record and queues ONE request (`rr_optset`: its own
place past the queue's `RR_NREQ`, so it is never dropped, and one however
many options a frame sets). At the frame's end the spine's request loop -
which every frame already runs - reaches `rr_optgo`, which calls the
options verb of each slot class in `rr_optv` (`RRV_W1_OPTS`, `RRV_S_OPTS`:
4.2; an empty slot or a module without the verb costs `rr_mcall`'s
compare). The verb, and the module's INIT (a module loaded later applies
the record as it stands), call the module's `*_optap`, which reads the
record once and patches. **A module that never hears the verb reads no
option**: R3D and VID are told by the data they are handed (below), SHL
writes the record itself.

**The mechanisms** - each a change a module makes to ITSELF, through DS
(its image; nothing through CS, so kern_mega's protected mode is the same),
long before the patched instruction runs:

| mechanism | the worked example | off-cost |
|---|---|---|
| **a patched immediate** | FLT: FRAME's `mov byte [es:RRSC_FLAGS], RRSF_EXT` and `mov byte [es:RRSC_NDUST], FL_NDUST` are the instructions there were before the options; `fl_optap` writes `RRSF_EXT | RRSF_ILACE` or `FL_NDUST12` into their last byte (`fl_oflg`, `fl_ondu`) | 0 |
| **a verb-table entry** | SND, sound off: `sn_optap` puts `sn_svmute` (the clock kept, `SN_SLEEPMAX` answered) in its own header's `RRV_S_SERVICE` entry - the spine reads the entry at every call - after keying every voice off once; on again, `sn_service` back and the mode's song from its top. VID and VP, `RRO_NOFACE` (13.5): `vid_optap` puts the plain HUD verb in their `RRV_V_HUD` entry, or `vid_ahud` / `vp_ahud` (the faces' look, then the plain verb) - or, for the one HUD verb after the option changed, `vid_pfix`, which draws the wells on every page (the portraits, or OFF the dark panels) and puts the frame's verb back | 0 a service, 0 a frame |
| **a patched operand address** | SND, music off: `sn_target`'s `mov al, [sn_want]` reads `sn_ff` (a byte holding "no song") instead; `sn_optap` then makes the next service poll | 0 |
| **a patch table, in and out** | R3D, the interlace (11.3.1): `r3_iltab` lists every word that differs between the code with no interlace and the interlace-aware code - a `CALL`'s operand (`r3_fillbox` / `r3_fillbd`, `r3_inprv` / `r3_inprvil`, `r3_bddraw` / `r3_bddrawil`, `r3_pair` / `r3_pairil`, `r3_pair` / `r3_pairend`), a `MOV CX`'s count (the histories' flag byte carried or not), `r3_lput`'s five bytes - and `r3_ilset` writes one column or the other. A build that draws a page (R3DP, R3DH: 8.3, 8.4) has no list, so no list rows, and has `r3_hswap`'s count instead: the parked page's flag is traded with the live one's only while aware, and `r3_ilframe` stays aware while EITHER page's history holds an interlaced box | 0 |
| **an existing branch as the door** | R3D learns of the interlace from the packet, not the record (the options page's preview, the exactness harness and a recording all hand it packets): `r3_draw`'s test for a producer's packet became `cmp byte [es:RRSC_FLAGS], RRSF_EXT` / `je` - the same bytes and cycles - so a packet with an option's flag FAILS it and falls to `r3_ilframe`, which patches in; while aware the compare's operand is 0FFh so every frame comes that way, and when no packet asks and no history holds an interlaced box `r3_ilframe` patches out. VID learns from the list: `RRDN_ILACE` (80h) in `RRD_NRECT` fails the cap test `vid_present` always made (`cmp al, RRD_MAXRECT` / `jbe`), and the cap's arm, `vid_over`, runs the interlaced pass | 0 |
| **a patched jump** | R3DP's planar cores: the row ends in the `jne .p` it always did (an EGA's `je` / `jmp .p`); `r3_lace` aims it (`.pj`) at the row-skip `.k`, and an odd row's entry in `r3_cvtt` there too, only while an interlaced backdrop is drawn | 0 a row (it was 13) |
| **the common case first** | SHL in flight: `or ax, ax` / `jz` on the frame's key before any key is looked at, so the F keys are searched only in a frame that has a key | -32 a frame (cheaper than before the options) |

What is NOT a mechanism: a flag byte tested where the work is done; a
count or a pointer loaded through another segment each frame; a second
pass called with nothing to do; a jump added to a row so that it can be
re-aimed.

**Adding an option**, in order:

1. **The record** (`rrabi.inc`): the next free `RRO_*` byte under
   `RRO_NOPT`, 0 or 1; `RRO_NUSED` up. The file grows nothing (it holds all
   eight bytes) and an old file reads the new option as 0, so **0 is the
   value that changes nothing** - unless the image's `rr_opt` says 1 (sound,
   music), which an old file overrides with 0: give such an option a file
   version (`rr_omagic`'s fourth byte) or make 0 its default.
2. **The default**: `rr_opt` in the spine's image; an adapter's own in the
   door (`rr_fly`, under `RRO_DEFS`), as the interlace's.
3. **The page row and the key** (15.7): a row of SHL's `sh_otab` - the
   `RRO_*`, its F key or none, its label, its NOTE's words, its two values.
   `SH_NOPT` and the page's layout follow the table.
4. **The module that acts on it**: an `*_optap` reached from its INIT and
   its class's options verb (a class without one gains `RRV_x_OPTS` after
   its last verb and a pair in the spine's `rr_optv`), using a mechanism
   above. If the module is told by data instead (a packet flag, a list
   flag), the flag must fail a test the frame already made.
5. **The reference** (`tools/rrrender.py`, `rrsim.py` if it could ever
   reach a tick - it must not: every option is cosmetic) and
   `tools/rrexact.py`'s scenes for both states and the change between them.
6. **The off-cost, measured** - before the commit:

```
python3 tools/rrbench.py snapref HEAD base     # the last commit's game, built under $RRBENCH
python3 tools/rrbench.py snap new              # this tree's
python3 tools/rrbench.py offcost base new      # frames 20-23 of the planet scene, every option off
```

   `offcost` steps those four frames INSTRUCTION BY INSTRUCTION on the
   three machines (MartyPC's cycle counter after every one; a minute) and
   prints every routine in which a frame ran a source line only one of the
   two trees has, with the lines that ran another number of times and their
   cycles a frame; it exits 1 when a routine costs 20 cycles a frame more
   than the base's, and names beside them the routines both trees have
   whole in which only one ran some line (the scene's as a rule - a
   re-orthonormalisation, an effect - but also where a helper now called
   every frame shows). Against the tree before the options it prints, on each
   machine, `SHL sh_flight -30` and nothing else over 3 cycles (the fetch
   queue's state after an instruction of another length). **With the
   pages of 8.4** (a lone Hercules runs R3DH and VID's flip; merged after
   this rule) the check was made again on the tree that has both: against
   the pages' tree, whose options were still read in place (`offcost ...
   -b poke`), every routine with an option's line in it nets LESS - a
   frame -0.7k to -0.9k on the lone Hercules, -1.5k to -1.9k on the CGA,
   -3.3k on VGA (two passes; what moves between them is the sound's phase) - and
   of the lines those four frames ran on each machine none belongs to an
   option or to the interlace (no `r3_il*`, `r3_fillbd`, `r3_inprvil`,
   `r3_pairil`, `vid_over`, `*_optap`, no read of the record or of a
   history's flag byte); against the tree before the options the CGA shows
   the pages' own three lines (`vid_vpresent`, `vid_vhud`: +115 cycles a
   frame, VID choosing its present) and nothing of an option's. `rrbench.py base
   TAG` then holds a full run's per-stage means against the stored
   `tools/rrbench.base.json`. **The bench is not cycle-exact from boot to
   boot** (the dust's seed, the sound's phase and the HUD's instrument
   differ with the host-timed walk to the game): two runs of one build
   differ by up to 130 cycles a frame at the mean on Hercules and the CGA
   and by 2.6k on VGA, whose present is the wait for the flip - so a
   plumbing cost of a few hundred cycles is INVISIBLE in the stage tables
   and plain in `offcost`, which is why the rule is held there.

## 6. The bracket, the loop, and kern_mega

### 6.1 The door and the bracket

The window's Enter key and the Game menu's Fly reach `rr_fly`, **the door**,
which does before `OSAPI_FSX_RUN` everything a real-mode bracket could not:

1. asks the parts standard for every slot's and shared segment's word
   (`op_seg`) and every slot's code selector (`op_cseg`);
2. asks `OSAPI_FSX_CAPS` for the adapter;
3. chooses each slot's ALTERNATE (7.1) and fills the MODULE CACHE with what
   it does not hold yet (section 7.4), then reads the ART into TABLES
   unless it is there (`rr_artld`, 13.5) - the only disk the door reads, and
   all of it parts of `REGULUS.O88` - then loads the entry mode's modules
   out of the cache and calls their INIT;
4. `os88real_prep`: every one of those words' real-mode twin, banked.

**The door is a loop.** A bracket that wanted a module the cache does not
hold LEAVES (7.4's return door): `OSAPI_FSX_RUN` returns, the door fills
the cache for it, sets `RRDF_RESUME`, loads the mode the bracket was in (or
going to) and runs the bracket again. The entry mode is `TITLE` for the
first bracket of an Enter and that mode for a return.

**K5, the disk out.** A door whose read fails (`RRE_READ`: a part, or a
module's INIT that could not read its file) empties the slots, toasts
`Insert the Regulus disk` and ends at the window. Nothing is lost: the cache
keeps what it holds, STATE and SCENE stand, and when the failed door was a
return door `RRDF_RESUME` and the mode are KEPT, so the next Enter goes
straight back into the flight. Any other failure toasts `A game module
failed` and the next Enter starts at the title. Run on MartyPC's three
machines (17.17).

Then one bracket: `OSAPI_FSX_RUN` with `FSXF_RATE` (divisor 32,768, 36.41
Hz) and `FSXF_REAL`, no `FSXL_` list. The rate hook adds its period count to
one word and does nothing else. Inside, `rr_main`:

1. `os88real_swap`; takes its own CS and DS afresh (SPEC.md 53.2.3);
   rewrites every loaded module's cells;
2. video: VID's `PICK` names a mode, the spine sets it with
   `OSAPI_FSX_MODE`, VID's `SETUP` fills the geometry record and draws; the
   spine copies that record into every context block;
3. the frame loop;
4. on the way out: every loaded module's EXIT, `os88real_swap`, return.
   **Every slot's occupant has EXITed outside the bracket**; a PIN slot keeps
   its image for the next door (7.4).

### 6.2 The frame loop

```
frame:
    n = rate periods since the last frame      (none: FSXW_FRAME and retry)
    n = min(n, RR_TICKCAP = 4)
    n times:  sample input; tap RRT_TICK_IN; ticks += 1;
              the mode's TICK stages; tap RRT_TICK_OUT
    the mode's FRAME stages, tap RRT_STAGE + i after the i'th
    frames += 1; tap RRT_FRAME_END
    the mailbox; the queued module and mode requests
    until quit
```

A **mode** is a row of the spine's mode table: an occupant per slot (0 =
leave the slot as it is), a list of TICK stages and a list of FRAME stages,
each stage a (slot, verb) pair, and a flag byte (`rr_modeflg`, `RRMF_*` in
`rrabi.inc`). The rows are section 15's ten (`RRMO_*`); between any two
stages SND's `SERVICE` runs when a rate period is owed (section 14.2).

**The key queue.** In a mode with `RRMF_KEYS` (all ten) whose OWNER slot is
occupied, the spine DRAINS the BIOS key ring every frame into a queue of 8
(the rest dropped), Esc included - what a key does is a mode module's.
Otherwise the ring carries the spine's one key: **Esc** leaves. The queue
has TWO READERS: `RRSV_KEY` gives its caller the next key it has not had,
slot M3 (NAV's screens, 17.21) from a place of its own (the caller is told
by its DS) and everyone else from M1's. (Slot M2's until `RR_ABI` 17, when
the keys went with the screens.) The OWNER is M1, or M3 in a mode with
`RRMF_KEYM3` (`RRMF_KEYM2` until `RR_ABI` 17: the map, a docked screen,
the panel): each frame the keys the owner has read are taken off the
queue; the other slot sees what is there when its own stage runs, so it
reads to the queue's end each frame, and its stage is before the owner's
in the row (`M3.FRAME` before `M1.FRAME` in `SYSTEM` and `JUMP`). At a
mode change a key EITHER slot has read counts as read by both - the new
owner must not take the Esc that left the old owner's screen. So in a
system SHL keeps Esc, F9 and the F keys exactly as in a fight, and the
screens take M, S and C from the same queue.

**Shift+F10** (F10 until 18.17 gave plain F10 to the run's SAVE NOW; the
spine queues plain F10 since G7, 18.22, and SHL saves the run with it) is the spine's in EVERY mode and is never
queued: it loads DBG into
slot X1, or unloads it and sets the video mode afresh (`rr_video`), so VID's
cockpit and its caches and SHL's screen start true again (section 16). The
HELD keys are sampled once a FRAME with `OSAPI_KEY_MAP` into the input word
every `TICK` of that frame receives (section 12.1): a frame's catch-up ticks
run back to back, so a sample each would read the same keys and cost a
kernel call apiece. A press shorter than a frame can therefore fall between
two samples; a module that acts on a PRESS (NAV's three bits) acts on the
bit's rising edge, and a held key is one press.

### 6.3 kern_mega (the K4 decision)

kern_mega is a shipped kernel and the design includes it. What is decided,
and (last bullet) what has been run:

- **The bracket asks for real mode** and runs correctly in either. In a
  real-mode bracket the spine runs in a copy of its region and every claim's
  word is exchanged for its paragraph by `apps/os88real.inc`; that is why
  rule 4 forbids a module banking a segment. Where real mode cannot be had
  (or a word has no real-mode twin) the same bracket runs in protected mode:
  segments are selectors, a slot's code is entered through its code
  selector, and nothing is read or written through CS.
- **A part READ inside a real-mode bracket is refused by the kernel**
  (SPEC.md 53.2.3: `OSAPI_FILE_READ_AT` and `OSAPI_DECOMP` are not in the
  real-mode table), so **no load inside the bracket reads the disk, on any
  kernel**: the door fills the MODULE CACHE (section 7.4), and a load is a
  copy out of it, or for a PIN module the image already in its slot - F10's DBG, a mode's module, the host's `RRMB_LOAD`. A
  load the cache cannot answer is THE RETURN DOOR (7.4): the game leaves
  the bracket, reads the part at the door and comes back. It is the one
  path on every kernel - kern_big does not read inside the bracket either -
  so the path kern_mega depends on is the path every test of a miss runs.
- **Also refused in a real-mode bracket**: `RRSV_FREAD`, `RRSV_FWRITE` (the
  spine keeps the write and makes it after the bracket: section 5.2), `RRSV_TONE`
  (`OSAPI_SND_TONE` is not in the real-mode table), and `RRSV_FMCLAIM` and
  `RRSV_FMREL` (`OSAPI_SND_FM` is not either). **What works there is the FM
  chip**, decided with SND (section 14.6): the claim is taken at the door,
  `RRSV_OPLW` is `OSAPI_DRV_CALL_AT`, which the real-mode table keeps for a
  driver the door carried low, and the spine names `DRVC_SOUND` in the
  bracket's `FSXL_` list whenever it holds the chip. A speaker-only machine
  on kern_mega is silent in a real-mode bracket.
- The package declares `OS88_HIGH | OS88_HIGHMEM`. The launch claim is over
  64KB, so it is conventional memory.
- **Nothing segment-shaped is a sum.** A segment past a claim's or a
  card's base is asked for: the slots and shared segments are the parts
  standard's (`op_seg`, `op_cseg`), and the planar mode's second page is the
  spine's `RRSV_SEGAT` (`RRG_VSEG1`, 8.1) - it was `RRG_VSEG` plus a step
  in SHL, R3D, DBG and VP, which a protected-mode bracket closed the package for
  (`#GP` at SHL's `mov es, ax`). And no module reads or writes through CS:
  VID's present did, 14 times; kern_mega completes such a write with a
  fault and a trampoline (`mega_gpfix`), so it ran - a fault per write.
  It now sets a rectangle up with DS its own and copies it with DS =
  COMPOSE, and flips ES between its tables and the card for the dust: on a
  pinned scene (MartyPC's 5150 twins) `V.PRESENT` costs 582 cycles a frame
  more on Hercules and 639 more on CGA (2.4% and 3.3% of it, 0.2% of a
  frame) - the price of the rule on the kernel that never needed it.
- **What has run** (the module cache, `RRSV_SEGAT` and VID without CS in
  this tree): **Bochs** (a 386 at 4 MHz, its VGA, 16MB; `fsx_rmode` 1, the
  spine at `[fsx_rseg]`): from C: and from a 1.44MB B:, with and without an
  SB16 - the door, TITLE, SETUP, FLIGHT with keys held, a mailbox ping, F9
  (`SAVED AT EXIT`, then `FLIGHT00.RRC` on the disk replayed by `rrsim.py
  play`), F10 in and out, Esc to the title and out, a second door reading
  no part, the window closed, no fault; VP's pages alternating (`RRD_HSEG`
  A000h and A1F4h). The same in a PROTECTED-mode bracket (a test build
  without `FSXF_REAL`; `RRD_HSEG` two selectors) and with VID on the VGA's
  mode 4 in both kinds of bracket (test builds). **86Box**'s mr286 (the
  286's CMOS-reset way in and out; `vm/at286-port` through the port, docs/
  86BOX.md) with a CGA, a Hercules and a VGA: the same session through
  `os88ui`, every bracket real mode; with a Sound Blaster the FM chip
  claimed at the door and SND writing it through `RRSV_OPLW` inside the
  bracket (55 services and 288 register pairs by a flight's 60th tick); and
  `tests/regulusflight.py herc` under `OS88_MEGA_EMU=86box`, the block equal
  to `rrsim` for 300 stepped ticks. `tools/rrprobe.py` reads the block in
  the real-mode copy while one runs. Not run: a 286 at 640KB alone (the
  machines had 4MB), an EGA, the speaker in a real-mode bracket (silent by
  design). With the W2 split (11.5) the Bochs session from C: was run
  again and nothing else: the cache held VP and R3DP alone (44,752 bytes,
  six parts read), the second door read none.
- **Phase 2's spine (`RR_ABI` 10), run on Bochs** (from C:, a real-mode
  bracket; nothing else): the session above, and then `SYSTEM` by the
  mailbox with NAV copied out of the cache into slot M2 inside the
  bracket, `JUMP`, `MAP`, `DOCK` and back, the M key, and A MISS - NAV
  unloaded and evicted (`RRMB_EVICT`), `SYSTEM` asked for again: the
  bracket left, ONE part was read at the door, and a second REAL-MODE
  bracket came up in `SYSTEM` with NAV loaded; then F9's file (written at
  the first bracket's end, before the return door's loads reuse the slot it
  lies in) replayed by `rrsim.py play`. The first run of it closed the
  package with a `#GP` in NAV's INIT: the return door bound the modules
  with the bracket's real-mode paragraphs for the spine's own segments,
  which a real-mode bracket had left in `rr_scs` and `rr_sds`. The door
  takes them afresh before every bracket now - the kind of fault only
  kern_mega's protected mode shows. Not run: a protected-mode bracket,
  86Box's 286, a floppy.

### 6.4 What a frame costs (measured once, at the integration)

MartyPC's cycle counter on the 5150 twins (4.77 MHz), over one recorded
fight - fighter against gunship, seed 7, rrsim's bot, 1,199 ticks - with the
host stepping two ticks a frame through the mailbox so both adapters fly the
same input; the guest's block equalled `rrsim` after the last tick on both.
The bot holds the enemy close and in view, so this is the heavy case; a
free run with no input (the enemy mostly out of the view) presents 24 frames
a second on either card. Mean cycles a frame:

| stage | CGA | Hercules |
|---|---|---|
| two simulation ticks | 15,047 | 15,058 |
| `W1.FRAME` | 7,197 | 7,243 |
| `W2.DRAW`: transform | 33,573 | 33,532 |
| dust step (16 particles) | 24,410 | 24,626 |
| erase | 19,602 | 28,923 |
| dust plot | 10,802 | 10,780 |
| raster | 144,630 | 193,889 |
| lines | 11,965 | 17,065 |
| dirty list | 5,503 | 5,500 |
| `V.PRESENT` | 64,483 | 92,653 |
| `V.HUD` | 7,094 | 7,340 |
| sound (speaker) | 1,771 | 2,543 |
| the spine, the keys, the mailbox | 11,175 | 11,554 |
| **a frame** | **357,315** | **450,775** |
| frames a second at the clock's 36.4 ticks a second | 13.1 | 10.3 |

The tenth of frames that cost most (the enemy filling the view) run at 10.2
and 7.7. The target is 15 and 12; the raster and the present are what stand
between, and the dust is 45,000 cycles of either.

**Again with mode 0Dh (8.3)**, the same fight and the same host-stepped
input on MartyPC's `os8088_xt_vga` (an XT at 4.77 MHz with a VGA), against
the 5150 twins re-measured by the same script on the same tree (the CGA and
Hercules columns moved since the table above: the frame-cost pass). VGA is
VP's write-mode-3 path; "EGA" is its bit-mask path run on the same VGA
(`RR_EGATEST`), which an EGA runs - MartyPC models no EGA:

| stage | CGA | Hercules | VGA | EGA path |
|---|---|---|---|---|
| two simulation ticks | 15,143 | 15,167 | 15,098 | 15,144 |
| `W1.FRAME` | 7,229 | 7,245 | 7,216 | 7,239 |
| `W2.DRAW`: transform | 30,842 | 30,803 | 30,774 | 30,887 |
| dust step | 19,707 | 19,864 | 19,758 | 19,550 |
| erase | 16,027 | 23,263 | 14,257 | 14,212 |
| dust plot | 2,464 | 2,499 | 3,028 | 3,531 |
| raster | 144,959 | 194,108 | 139,209 | 160,351 |
| lines | 16,986 | 23,263 | 16,630 | 19,289 |
| dirty list (planar: the controller at rest) | 8,422 | 9,668 | 915 | 908 |
| `V.PRESENT` (planar: the flip's retrace wait) | 37,172 | 56,551 | 36,458 | 35,633 |
| `V.HUD` | 7,393 | 7,701 | 11,405 | 11,390 |
| sound | 1,876 | 1,880 | 1,686 | 1,895 |
| the spine, the keys, the mailbox | 13,436 | 13,845 | 13,395 | 13,564 |
| **a frame** | **321,721** | **405,928** | **309,897** | **333,657** |
| frames a second (mean frame; median; the heaviest tenth) | 14.7; 14.8; 11.9 | 11.5; 11.6; 8.9 | 15.3; 14.8; 13.3 | 14.1; 13.9; 11.4 |

The CGA and Hercules frames are the base tree's to within 0.13% (321,652
and 405,423 there): the planar path costs them four per-frame tests. The
planar frame has no copy, and spends what the copy cost waiting for the
retrace the flip latches on (a 70 Hz refresh: half of 14.3 ms on average);
that wait is the lever left (a flip that did not wait, with the wait moved
to R3D's first write, would buy it back: most of a frame's first 70,000
cycles touch no page).

**Again after the W2 split (11.5) and the raster pass**, the same fight,
script and machines (the VGA column is VP's write-mode-3 path; the base's
VGA run is the 309,897 above - the door's VP test was reading the wrong
register, so a run could land in CGA's mode, which the split fixed):

| stage | CGA before | after | Hercules before | after | VGA after |
|---|---|---|---|---|---|
| `W2.DRAW` | 239,482 | 231,104 | 303,585 | 286,547 | 222,975 |
| raster | 144,965 | 138,950 | 194,263 | 181,447 | 139,229 |
| lines | 17,020 | 14,511 | 23,216 | 18,759 | 14,972 |
| **a frame** | **321,978** | **313,662** | **405,998** | **389,071** | **308,515** |
| frames a second (mean; median; the heaviest tenth) | 14.7; 14.8; 11.9 | 15.1; 15.1; 12.4 | 11.5; 11.6; 8.9 | 12.0; 12.1; 9.4 | 15.3; 16.4; 13.4 |

What bought it, all output byte-exact against `rrrender`: the 1bpp and 2bpp
cores are TWO rows (row & 1 - every ink's pattern repeats every two rows,
and `tools/rrtables.py` refuses one that does not), so an ink patches ten
sites; a span of two bytes is one word read and written; the row's end and
both edges' slopes are immediates patched into the object's core alone (four
stores an edge, against some 46 cycles a row: with four phases and both
cores patched this was sixteen stores and lost); the no-clamp core indexes
its tables from the edges directly; a line is view-tested a chunk at a time,
and a chunk wholly in the view runs a loop with the minor step in registers,
a lit line's plot one OR. A gunship's mean is 245 rows of 8 faces a frame on
Hercules, 150 on CGA; a row is still some 430 cycles, most of it the
8088's fetch of the row's 80-odd bytes of code.

### 6.5 The bad scene: the benchmark the frame rate is judged by

A frame rate is not an average: it is the BAD SCENE - a backdrop in the
view, the player turning, the enemy on screen at its normal fighting range
(the owner's two recorded flights hold the enemy inside 1 km for 96-97% of
ticks, median 250-400 m, so the near-detail ship at close to its largest is
the normal case). The benchmark is deterministic and host-stepped
(`RRMB_HOST`, `RRMB_STEP`, two ticks a frame, 240 frames): before every
step the host writes the ENEMY into STATE - a gunship, the costliest model,
AI frozen (`FS_flags` bit 0), speed 0, its range swept 500-800 hu (250-400
m), swayed round the crosshair and turning - while the player's input yaws
right throughout, pitches up and down in turn, rolls now and then, and
fires both mounts (bolts in the air, hits, effects; SND's `RRSNCF_SPKMUS`
lets the speaker play the combat song). FLT's own FRAME builds the packet,
so its dust, lines and backdrop are the game's; the area is one of the four
benchmark areas (12.6: one kind on all four horizon axes) or EMPTY. Every
frame the guest's orientation and published backdrop are checked against
`rrsim.Orient` / `area_packet` (equal on every run). MartyPC's cycle counter
at every stage boundary; a frame's whole work is from the input sample to
the end of the mailbox. The tables count only the frames that drew a
backdrop (EMPTY: all of them); "worst 10%" is the mean of the costliest
tenth of frames. The targets: 318,182 cycles (15 a second) on CGA and VGA,
397,727 (12) on Hercules - with two ticks a frame in the figure.

**The harness is `tools/rrbench.py`** (`snap` freezes a build's listings
and 360KB disks into `$RRBENCH`, default `build/rrbench/`; `all TAG -a
0,6,7` runs the three machines over those areas, `-j` at a time; `report`
and `summary` print the tables below; `-o il=1,dust=1` sets the options
(5.3) through the mailbox's `RRMB_OPT` before the fight, and with no `-o`
both are OFF whatever the adapter's default; `diff A B` is two runs stage
by stage, `offcost` and `base` the options' off-cost check (5.4); `-s SNAP` runs a snapshot under another tag; `SHOTS`
with `SHOTWHEN=beams` writes the glass of frames that drew a player's beam,
with `SHOTWHEN=cross` frames whose enemy is over the backdrop). It is a
measurement, not a suite row: a run is 240 frames, some two to four
minutes. **`tools/rrexact.py`** is 11.3's byte-for-byte check against
`rrrender` (93 pinned scenes, 21 of them interlaced: 11.3.1) and, on 1bpp
and 2bpp, of the GLASS: once VID has presented a pinned frame, the card's
view is COMPOSE's byte for byte (VID's copy, interlaced rectangles
included); both run on MartyPC's 5150 twins and `os8088_xt_vga`. Since 8.4
the lone Hercules twin draws R3DH, pinned as `hercpage` (the hidden page's
bytes, both pages); R3D's COMPOSE path is pinned on `os8088_5150_both_gla`
with `RRPRIMARY=herc` (the Hercules made the primary, so the window is on
it), and rrbench picks the listing by the build slot W2 holds.

The scene as measured now: the size curve's third tuning (the gunship 0.45
of the view's height at 250 m, 0.41 at 400 m). "Before" is that tree;
"after" is the unrolled line walks of 11.3 (the lever (f) below):

| adapter | backdrop | before: mean | worst 10% | after: mean | worst 10% | target |
|---|---|---|---|---|---|---|
| Hercules | none | 395k | 490k | 390k | 471k | 398k |
| Hercules | planet | 444k | 595k | 440k | 581k | 398k |
| Hercules | nebula | 473k | 659k | 468k | 647k | 398k |
| CGA | none | 319k | 384k | 316k | 375k | 318k |
| CGA | planet | 359k | 458k | 356k | 452k | 318k |
| CGA | nebula | 388k | 509k | 385k | 504k | 318k |
| VGA | none | 317k | 365k | 316k | 357k | 318k |
| VGA | planet | 353k | 426k | 348k | 423k | 318k |
| VGA | nebula | 379k | 487k | 375k | 481k | 318k |

Where the cycles go, after (thousands a frame, mean / worst 10%; the dust
plot is 2.5-3.2k and the dirty list 8-10k on CGA and Hercules, under 1k on
VGA, in every row):

| adapter | backdrop | 2 ticks | W1.FRAME | transform | dust | erase | backdrop raster | meshes | lines | V.PRESENT |
|---|---|---|---|---|---|---|---|---|---|---|
| Hercules | none | 16.2/16.0 | 7.6/8.8 | 31.0/31.1 | 22.8/22.9 | 20.8/31.1 | - | 187/212 | 13.7/26.6 | 54.9/77.9 |
| Hercules | planet | 16.0/16.9 | 11.8/12.9 | 35.8/36.8 | 23.0/25.3 | 23.6/36.3 | 32.6/91.8 | 184/198 | 13.7/22.5 | 62.1/95.0 |
| Hercules | nebula | 15.9/16.7 | 17.4/18.2 | 45.4/46.5 | 22.7/25.4 | 22.8/32.9 | 49.3/153 | 185/200 | 13.5/23.1 | 59.3/85.1 |
| CGA | none | 16.2/16.3 | 7.7/9.4 | 30.9/31.2 | 22.5/23.3 | 14.5/23.6 | - | 142/159 | 11.6/18.7 | 36.3/52.8 |
| CGA | planet | 16.1/17.3 | 11.9/13.7 | 35.7/36.6 | 22.8/26.0 | 16.6/24.2 | 25.3/65.4 | 140/149 | 11.4/17.9 | 41.1/61.2 |
| CGA | nebula | 15.9/16.4 | 17.4/19.5 | 45.5/46.8 | 22.7/24.6 | 16.0/22.1 | 41.2/108 | 140/150 | 11.4/19.7 | 39.8/56.5 |
| VGA | none | 16.3/17.3 | 7.7/9.0 | 31.1/31.4 | 22.3/23.1 | 14.8/17.1 | - | 142/157 | 12.3/14.5 | 38.9/51.6 |
| VGA | planet | 16.0/17.5 | 11.8/12.8 | 35.8/36.2 | 22.8/26.1 | 16.5/21.0 | 24.7/69.5 | 140/143 | 12.1/14.2 | 37.6/48.1 |
| VGA | nebula | 16.1/17.0 | 17.3/17.2 | 45.6/47.0 | 22.8/25.8 | 16.0/20.3 | 39.5/108 | 140/154 | 12.0/11.5 | 34.9/43.6 |

**How far off**: with NO backdrop the mean now meets the target on all
three (Hercules 2% under, CGA and VGA at it) and the worst tenth misses by
18% (Hercules), 18% (CGA) and 12% (VGA). A planet adds 50k on Hercules at
the mean (11% over) and 110k in the worst tenth (46% over); CGA 12% and
42%, VGA 9% and 33%. The nebula is the dearest kind: 18-21% over at the
mean, 51-63% in the worst tenth. The worst tenth was the beam frames (a
player's beam is drawn in 15% of the scene's frames, and a two-beam frame
cost 466k on Hercules before this pass, 438k after): with no backdrop 19
of the 24 costliest Hercules frames drew a beam before, 12 after - the
other 12 are the frames that follow one, erasing it and copying its pieces
to the card again. The gunship's raster (140-212k) is still the
largest item of every frame: a row is ~430 cycles (the 8088's fetch of its
~87 bytes of code), a face's set-up ~6,400 (an edge ~950, a segment ~660,
the polygon ~960), and a gunship draws 7.8 faces and 241 rows a frame on
Hercules, 144 on CGA. The levers, each measured in this scene:

| lever | saving in the bad scene | visual cost | status |
|---|---|---|---|
| discs as polygons through the mesh cores (11.3) | planet raster -49% Hercules (64k -> 33k mean, 189k -> 90k worst), -42% CGA, -46% VGA; a sun +2k (its edges cost more than its 20 rows did) | a 16-gon outline at most 2% of the radius off the circle; a planet's terminator straight | ADOPTED |
| 4 nebula blobs, not 6, shifted once in FLT | W1.FRAME -7k, transform -5k on a nebula frame | a smaller cluster | ADOPTED |
| W's re-orthonormalisation every 4th frame | W1.FRAME -1.7k on every frame | none (drift is cosmetic and slow) | ADOPTED |
| (a) a hard size cap | the separation rule (12.6) already caps a planet at 7.2 degrees: 66 x 102 px on Hercules, 40 x 48 on CGA; the polygon path costs ~1,000 an edge plus ~430-800 a row and VID ~45 a row + 40 a word for its rectangle, so each 10 rows off a planet are ~10k on Hercules | smaller bodies | the rule is the cap; `DISC_RMAX` 127 is the structural one |
| (b) interlace: even rows only (11.3.1) | measured (the options table below): the frame -9.1k at the mean and -28k in the worst tenth on Hercules in a planet frame (raster -3.8k / -15k, erase -1.8k / -9k, present -3.8k / -10k), -7.0k / -23k in a nebula frame; CGA -5.8k / -15k and -3.9k / -14k; VGA -9.3k / -20k and -6.4k / -7k (its present is the flip's wait). About half the prediction at the mean: the rows are a quarter of the backdrop's raster there, not three quarters - the discs' set-up (the N-gon's vertices, a planet's two polygons, their edges) is the rest, and a skipped row still costs its ~60-cycle step | scan-lined bodies: a dotted grid on Hercules' dither, stripes on the colour cards' solid colours | ADOPTED as an OPTION (5.3, F1): on by default on Hercules, off on CGA, EGA and VGA |
| (c) scroll-friendly spans | the interior a moving disc keeps saves bytes, not rows; a row costs ~430+ while a byte costs 28-41, so two edge spans cost MORE than the one span they replace | none | REJECTED by the arithmetic |
| (d) no backdrop under the ship | the same: rows split, bytes saved, ~3-5k at best | none | REJECTED |
| (e) 12 dust particles, not 16 (`FL_NDUST12`) | measured (the options table below): -8.0k Hercules, -7.8k CGA, -4.6k VGA at the mean with no backdrop (the dust step -4.8k, its plot -0.6k, the rest in erase, list and present), -7.2k to -7.6k on a planet frame; the worst tenth -5k to -11k | fewer stars | ADOPTED as an OPTION (5.3, F2): 16 by default everywhere |
| (f) the beams: lines wholly in the view walked UNROLLED, pieces reckoned (11.3) | a two-beam frame's lines -40% on Hercules (67k -> 41k), -34% CGA (48k -> 32k), -30% VGA (48k -> 34k); the frame -27k, -18k, -13k; the lines' worst tenth 58k -> 27k, 38k -> 19k, 23k -> 15k; the scene's worst tenth -19k, -9k, -8k with no backdrop. A beam pixel ~55-70 cycles (was ~115), a piece's box ~550 (was ~850) | none: byte-exact | ADOPTED |
| (g) the gunship's body without its two side faces (model economy) | measured (a throwaway `gunship.rrm`, the body's four other faces explicit): meshes -24k Hercules (187k -> 164k), -18k CGA, -17k VGA at the mean; the frame -24k / -25k worst on Hercules, -18k / -19k CGA, -21k / -7k VGA - 31 rows and one face a frame | the side shows between the body and a pod only from above or below at an angle: no pixel differs in half the frames, a mean 26 and at most 209 on Hercules (a black slot where a steel-blue strip was) | DECLINED by the owner (2026-12-05, from the pictures): the ship looks odd without them. Kept on record as a last resort if the other levers do not reach the target |
| (h) skip a face a nearer hull covers (the body's sides behind the pods) | exact only as a run-time test (the face's projected corners inside the pod's projected face, 16 cross products ~6k a test): it skips 35% of the side faces drawn, ~6.9k a frame on Hercules, so it nets about nothing; a test on the normal alone (no projection) has no safe threshold: the enemy sits up to 27 degrees off the view axis on Hercules and the rear of the side is covered only within 18 degrees | none | REJECTED by the arithmetic |
| (i) a cheaper row where neither edge changed its byte or mask | 9.6% of the gunship's rows on Hercules (11.9% CGA) repeat the row above's x0 and x1, so the test a row would cost more than it saves | none | REJECTED by the arithmetic |

**With the options** (5.3), the same scene on the tree that has them,
`tools/rrbench.py all TAG -o il=1,dust=1` (unnamed options off, whatever
the adapter's default). "Base" is the tree before the options, measured
again by the same script (the table above predates `RR_SIMVER` 6's +3k a
frame, 12.5.1). **With every option off a frame is the base's** (5.4): the
"options off" column differs from "base" by the bench's own noise - two
runs of one build differ by up to 130 cycles a frame at the mean on
Hercules and the CGA, 2.6k on VGA (its present waits for the flip) - and,
instruction by instruction (`rrbench.py offcost`), by -32 cycles a frame
(SHL's key test) and nothing else. Thousands of cycles a frame, mean /
worst 10%:

| adapter | backdrop | base | options off | interlace | 12 dust | both | target |
|---|---|---|---|---|---|---|---|
| Hercules | none | 392 / 475 | 392 / 473 | - | 385 / 466 | - | 398 |
| Hercules | planet | 443 / 584 | 443 / 585 | 436 / 561 | 435 / 579 | 427 / 548 | 398 |
| Hercules | nebula | 472 / 650 | 472 / 648 | 467 / 628 | 464 / 643 | 459 / 619 | 398 |
| CGA | none | 319 / 376 | 319 / 378 | - | 311 / 370 | - | 318 |
| CGA | planet | 360 / 454 | 360 / 453 | 356 / 440 | 352 / 447 | 349 / 432 | 318 |
| CGA | nebula | 389 / 509 | 389 / 510 | 386 / 498 | 381 / 502 | 378 / 490 | 318 |
| VGA | none | 317 / 355 | 319 / 366 | - | 311 / 352 | - | 318 |
| VGA | planet | 355 / 434 | 352 / 424 | 349 / 424 | 348 / 418 | 344 / 417 | 318 |
| VGA | nebula | 380 / 486 | 380 / 486 | 379 / 480 | 373 / 479 | 372 / 477 | 318 |

**What the options cost when they were read in place** (the commit that
added them; every option off, cycles a frame, from `rrbench.py`'s
per-instruction trace of the planet scene - all of it gone now, 5.4):

| site | Hercules | CGA | VGA | why |
|---|---|---|---|---|
| VID `vid_present`: three `vid_pass` set-ups, the interlaced rectangles counted | 785 | 770 | - (VP flips) | a second pass prepared and called with nothing to copy |
| VID `vid_rects`: the flag masked out of every rectangle's width | 75 | 60 | - | a test a rectangle |
| R3DP's cores: `je .e` / `jmp near .p` where `jne .p` was | - | - | 2,470 | 13 cycles a row, 193 rows a frame |
| R3D `r3_dirty`, `r3_pair`, `r3_put`: the flags set, carried and tested; the union through memory | 360 | 400 | - (no list) | a flag carried to where it was tested |
| R3D `r3_inprv`: the history's flag, a line's piece | 130 | 110 | 185 | a test a piece |
| R3D `r3_bdprep`, `r3_bddraw`, `r3_erase`: the packet's and the history's flag | 215 | 215 | 215 | three tests a frame |
| R3D the histories a word longer (`r3_draw`, `r3_dswap`, `r3_hswap`) | 45 | 40 | 137 | the flag byte cleared, copied, swapped |
| FLT `fl_frame`: the record through another segment, two values chosen | 135 | 140 | 135 | read in place |
| SHL `sh_flight`: `sh_fkey` called with no key | 100 | 100 | 100 | a search a frame |
| SND `sn_service`: the record read, two compares | 139 a service | 139 | 139 | read in place, a service (one in one to four frames here) |
| **a frame** | **~1.9k** | **~1.9k** | **~3.3k** | the bench's means said +1.8-2.0k, +1.8-1.9k, +1.4-3.6k |

Where the interlace saves, a planet frame (thousands, mean / worst 10%,
off -> on):

| adapter | backdrop raster | erase | `V.PRESENT` | a frame |
|---|---|---|---|---|
| Hercules | 33.4/93.9 -> 30.0/78.8 | 23.6/36.1 -> 22.1/31.8 | 60.4/93.9 -> 57.1/86.0 | 443.0/584.8 -> 435.6/560.8 |
| CGA | 26.1/66.6 -> 24.3/56.4 | 16.7/22.9 -> 15.7/20.2 | 40.5/59.4 -> 38.3/55.5 | 359.5/453.4 -> 355.6/439.8 |
| VGA | 25.9/64.6 -> 22.9/53.9 | 16.6/21.9 -> 15.9/20.6 | (the flip's wait) | 352.2/424.1 -> 348.8/423.5 |

And the dust (12 for 16): the dust step 22.4 -> 17.6 (Hercules, no
backdrop), its plot 2.5 -> 1.9, a frame -8k. Hercules' DEFAULT (the
interlace on, 16 particles) is 436k / 561k in a planet frame - 10% over its
target at the mean, 41% in the worst tenth; both options together take a
planet frame 16k at the mean and 37k in the worst tenth below options off
(427k / 548k). No backdrop and 12 particles meets the
target at the mean on all three (Hercules 385k, CGA 311k, VGA 311k).
(These three tables are the tree before the pages of 8.4: its Hercules is
R3D into COMPOSE, which a Hercules beside a colour card still runs. A lone
Hercules and the VGA as they stand are in "both together", below.)

**The pages without a wait** (8.3, 8.4; SPEC.md 53.10.1): a lone Hercules
draws the hidden page and flips (R3DH, no COMPOSE copy, no dirty list), and
a VGA flips without the retrace wait, waiting only when its latch has not
passed by the erase (`RRSV_LATCH`). Options off, the same 240 frames, before
(the tree without them) and after, measured in one pass with the same
kernel; thousands of cycles a frame, mean / worst 10%:

| adapter | backdrop | before | after | saved | target |
|---|---|---|---|---|---|
| Hercules (lone) | none | 395 / 477 | **362 / 427** | 33 / 50 | 398 |
| Hercules (lone) | planet | 445 / 588 | **409 / 528** | 36 / 60 | 398 |
| Hercules (lone) | nebula | 474 / 653 | **440 / 603** | 34 / 50 | 398 |
| VGA | none | 322 / 368 | **291 / 346** | 31 / 22 | 318 |
| VGA | planet | 356 / 435 | **325 / 403** | 31 / 32 | 318 |
| VGA | nebula | 386 / 486 | **356 / 465** | 30 / 21 | 318 |

Where it moved (mean, before -> after): Hercules' `V.PRESENT` 54-61k -> 2.2k
(the flip) and the dirty list 10k -> 0.7k; against them the card is dearer
to write than COMPOSE - the erase 21-24k -> 34-39k (to the byte, the bank
wrap, the card's memory), the lines 13.7k -> 16k, the meshes and the
backdrop +2-6k where they moved at all. VGA's `V.PRESENT` 37-38k -> 2.6k,
and the latch's wait 3.3-4.4k at the mean (5-24k in the worst tenth: the
frames whose erase came before the retrace). With no backdrop both now meet
their targets at the mean (Hercules 9% under, VGA 8% under); a planet is 3%
over on Hercules and 2% on VGA, a nebula 11% and 12%. A Hercules beside a
colour card, and the CGA, are unchanged (R3D and R3DC are their old images).

**Both together: where the bad scene stands** (the tree with the pages AND
5.4's options, `rrbench.py all`, the same 240 frames; one pass, one kernel).
Thousands of cycles a frame, mean / worst 10%; **bold** is the adapter's
DEFAULT (the interlace on a Hercules, every option off on the colour cards):

| adapter | backdrop | options off | interlace | 12 dust | both | target |
|---|---|---|---|---|---|---|
| Hercules (lone) | none | 362 / 426 | **363 / 426** | 356 / 421 | 357 / 421 | 398 |
| Hercules (lone) | planet | 409 / 529 | **401 / 505** | 402 / 522 | 396 / 499 | 398 |
| Hercules (lone) | nebula | 439 / 599 | **434 / 581** | 434 / 595 | 428 / 572 | 398 |
| CGA | none | **319 / 379** | 320 / 381 | 312 / 372 | 312 / 372 | 318 |
| CGA | planet | **360 / 454** | 356 / 441 | 352 / 446 | 348 / 432 | 318 |
| CGA | nebula | **389 / 511** | 386 / 498 | 381 / 501 | 379 / 489 | 318 |
| VGA | none | **288 / 336** | 289 / 338 | 282 / 332 | 283 / 326 | 318 |
| VGA | planet | **323 / 406** | 319 / 392 | 317 / 396 | 313 / 386 | 318 |
| VGA | nebula | **352 / 455** | 350 / 446 | 347 / 457 | 344 / 439 | 318 |

A second run of the options-off column on the same build gave the same
figures to 1k at the mean on every row (3k in VGA's worst tenth). Against
the pages' own table above, options off is that table's "after" less the
options' plumbing: Hercules to within 1k, VGA 2-4k under (its cores' 13
cycles a row, 5.4). At its default a lone Hercules is 9% under its target
with no backdrop, 1% over in a planet frame (27% in the worst tenth) and 9%
over in a nebula's; with 12 particles as well a planet frame meets it at
the mean (396k). The CGA is where it was (R3DC and VID's copy: 0.3% over
with no backdrop, 13% in a planet frame, 22% in a nebula's); VGA is 10%
under, 1% over and 11% over. On the page paths the interlace saves the
raster and the erase and nothing in the present, which is a flip: a planet
frame on the lone Hercules -7.2k at the mean and -24k in the worst tenth
(raster 35.5k -> 31.0k, erase 38.9k -> 36.4k), VGA -3.2k / -14k. **What the
interlace costs when it is ON and nothing is interlaced** (no backdrop in
the view): the interlace-aware frame, some 1k cycles (`r3_ilframe` and the
aware arms of the erase and the list every frame) - the price of on, which
5.4 does not bound; off it is nothing.

**What the glass shows** (MartyPC, the glass sampled once per displayed
frame - `m.advance(frames=1)`, PERFORMANCE.md Part 3.1 - across 30 pinned
frame changes each; every sampled pixel classed as the old picture's, the
new one's, or neither): on the lone Hercules BEFORE (VID's copy, not synced)
28 of 30 changes were seen half-copied in some frame (31 frames), 27 of them
with more than one boundary - the rectangles copied in turn; AFTER (the
flip) 16 of 30 were torn in one frame, each by ONE line between the two
complete pictures, and 14 changed whole. On the VGA, before and after, none
was ever mixed. No sample on either machine, before or after, held a pixel
of neither picture. The same with scenes pinned back to back, so the frame
after a flip starts at once and its erase races the latch - in it: on the
VGA RRSV_LATCH waited in 11 of 24 such frames, every erase came after a
displayed frame had ended since its flip, and no sampled row of the glass
was any scene's but a whole one's; with the wait taken out on purpose (a
scratch build) 8 of the 24 erases started before the frame did - the race is
real - though the glass hid it here: the view is the screen's top two thirds
and the beam was below it. On the lone Hercules one sampled row in 98 frames
was split mid-row, the tear.

**Wave 7's drawing: the flash, the marks and the cockpit** (11.3.2, 13.3 -
13.5; measured before the merge onto Phase 2's spine). The same 240 frames, the tree before them ("base") and
after, one pass each, options off but `RRO_NOFACE` (the portraits ON, the
game's default). The bad scene fires both mounts, so with `RR_SIMVER` 7 it
launches the fighter's three missiles (marks in 62 of the 239 frames) and
hits the gunship (a flash in 86); the cockpit's lock readout counts, the
warning lamp lights, the faces grimace and the comms speak. Thousands of
cycles a frame, mean / worst 10%:

| adapter | backdrop | base | after | target |
|---|---|---|---|---|
| Hercules (lone) | none | 363 / 430 | 363 / 428 | 398 |
| Hercules (lone) | planet | 411 / 538 | 412 / 537 | 398 |
| CGA | none | 320 / 385 | 319 / 381 | 318 |
| CGA | planet | 363 / 468 | 362 / 465 | 318 |
| VGA | none | 291 / 346 | 291 / 343 | 318 |
| VGA | planet | 327 / 414 | 328 / 414 | 318 |

By the packet's extension (the bench keeps `RRSC_XEND` bytes a frame now),
the mean frame of each kind, base -> after (thousands; the bench is not
cycle-exact from boot to boot - 0.1k on Hercules and the CGA, 2.6k on VGA,
which waits on its latch):

| adapter | backdrop | a missile in flight (62) | a flash (86) | neither (116) | `V.HUD`, all frames |
|---|---|---|---|---|---|
| Hercules | none | 399.1 -> 396.6 | 371.5 -> 370.2 | 346.0 -> 347.9 | 8.0 -> 10.1 |
| Hercules | planet | 459.4 -> 458.1 | 413.5 -> 411.0 | 377.3 -> 380.1 | 8.2 -> 10.4 |
| CGA | none | 347.8 -> 346.9 | 351.4 -> 349.0 | 293.2 -> 294.1 | 7.7 -> 8.6 |
| CGA | planet | 402.4 -> 401.9 | 387.0 -> 385.0 | 320.2 -> 320.3 | 7.6 -> 8.7 |
| VGA | none | 317.8 -> 318.8 | 296.1 -> 295.4 | 278.2 -> 280.3 | 12.1 -> 13.9 |
| VGA | planet | 361.4 -> 364.9 | 324.9 -> 328.4 | 303.0 -> 302.2 | 12.0 -> 13.6 |

A missile's frame is CHEAPER on the 5150 twins (the lines' stage -3.2k on
Hercules, -0.4k on the CGA: the mark replaced the missile's line, 13.6), a
flash's frame no dearer (two immediates for two loads a face, one ink an
object: the meshes' stage moved by the scene's noise), and the frame with
neither pays the cockpit's: `V.HUD` +0.9k to +2.1k at the mean in this
scene - the lock readout's letters as the seeker counts, the grimaces on
every hull hit, the lines up - which a quiet frame does not (13.6: ~0.3k
of fixed looks, ~0.15k of them the portraits' option). Over the 239
frames the mean frame moved by -1k to +1k, inside the bench's noise.

**The merged tree** (Wave 7's cockpit on Phase 2's spine, `RR_ABI` 11; the
ART a part read at the door, 13.5; one pass, 2026-12-06) - the bench's
stored base (`tools/rrbench.base.json`) from here on. Thousands of cycles
a frame, mean / worst 10%:

| adapter | backdrop | merged | target |
|---|---|---|---|
| Hercules (lone) | none | 364 / 429 | 398 |
| Hercules (lone) | planet | 412 / 537 | 398 |
| CGA | none | 320 / 382 | 318 |
| CGA | planet | 363 / 467 | 318 |
| VGA | none | 292 / 345 | 318 |
| VGA | planet | 329 / 416 | 318 |

Within the bench's noise of the "after" column above: the spine's changes
are the door's and no frame runs a line of them (`offcost` against Phase
2's spine before the merge lists R3D's and VID's routines alone, 13.6).

**The next levers**, in order: (g) the body's side faces (~20k, the
owner's look); then the face set-up (~6,400 a face: the edges' IMUL and
the four slope immediates patched into the core, the segment's end
immediates, the vertex scan) - some 50k of a Hercules frame, the one large
item left that changes no pixel; and the lines' pieces as VID copies them
(a two-beam frame still adds ~22k to Hercules' present: a diagonal piece's
box is two words a row where the line touches one).

**Measured (2026-12-06, merged tree)** - the bad scene re-taken on
`74d9dd556` (`RR_ABI` 20, `RR_SIMVER` 12: everything since the base above -
the area things and the debris field, the wreck, NAV, the screens, the
songs), options off, every frame EXACT against the reference (`rrbench.py
all m74d9 -a 0,6,7`). Thousands of cycles a frame, mean / worst 10%, the
base being the merged tree's row above:

| adapter | none | planet | nebula | target |
|---|---|---|---|---|
| Hercules (lone, two pages) | 365 / 434 (base 364 / 429) | 414 / 547 (412 / 537) | 444 / 615 | 398 |
| CGA | 325 / 388 (320 / 382) | 367 / 474 (363 / 467) | 396 / 524 | 318 |
| VGA (mode 0Dh) | 294 / 345 (292 / 345) | 332 / 424 (329 / 416) | 359 / 472 | 318 |

Hercules beside a colour card is not in the bench (its machines are the
three above): `rrexact.py`'s two-card arm is a check of the glass, not a
timing, and adding a fourth machine is one row in `MACH` when it is wanted.
**Every stage that moved** against the stored base (`base`'s per-stage
means, the noise 300 cycles): the TICKS +1.5 to +2.0k on every run and
W1.FRAME +1.4 to +1.6k on every run (`RR_SIMVER` 8-12's things, the
local object, the field and its turn with the roll: 12.10), the HUD -2.0
to -2.7k on Hercules and VGA (two pages: the leader draws, the follower
replays, 13.3), the backdrop's raster +0.6k with a planet (the phase, 18),
VGA's latch +0.3 to +0.4k, CGA's sound +0.3k; the mesh moved -11 to +10k
and R3D's draw with it, which is the SCENE, not the code - the
simulation's later versions put the bolts and hits elsewhere, so the
enemy shows other faces (both signs, area by area, on one adapter: a
change of code would move every area one way).
The whole frame: CGA +4.6 to +5.1k, Hercules +1.8 to +2.5k, VGA +1.3 to
+2.8k. Nothing is new in the frame's shape; it is two ticks' and a FRAME's
worth of simulation (~3k) and the noise. The store is
`tools/rrbench.base-74d9dd556.json` (`RRBASEF` names the file `base`
reads and `--store` writes; `tools/rrbench.base.json` is left as the
merged tree's). The navigation and system scenes on the same tree are
17.9.3.

**The speed pass (2026-12-07)** - five agents in worktrees, one subject
each (PIXELS: what is written; PLANAR: R3DP's row and the VGA/EGA
present; RASTER: the 1bpp/2bpp mesh cores; GEOMETRY: transform, dust,
mirror pairs, the nebula's simulation; LOOK: proposals that change the
picture), merged onto `claude/space-combat-sim-plan-ghcnlx` with the
owner's own optimisations up to `fbef85dcd`. No agent ran a suite row; the
scoped soak after the last merge (`soak -k 'regulus*' -k 't_regulus*'`,
run `20261207-075413`, tree `59b9d1eed`) was 27/27 ok, `regulusexact` and
`regulusmega` among them. What went in:

- **Mesh cores (1bpp/2bpp)**: the edge registers index byte tables
  (`r3_lbB`/`lmB`/`rbB`/`rmB`, `R3_XM` margins either side so the clamp
  needs no compare); the row step two to six bytes shorter (one-byte slope
  immediates, a biased end test on COMPOSE); **white-ink cores**
  (`r3_lmN`/`rmN` OR-mask ends, `r3_kp0..3` switching by ink, the
  `rr_wht_*`/`rr_whf_*` tables) and a clamp core with no stack traffic,
  which also cured the one regression the first cut had (the open-gate
  scene's `r3_setgeom` table build, h 614 -> 518k).
- **Planar row (R3DP)**: read mode 1 and end bytes on VGA, OR on EGA,
  take-masks, step immediates patched (`r3_pstv`/`r3_pste`), the erase
  box's parity once a box; VP's `vid_combo` takes planes only for shifted
  labels and `vid_text`'s glyph cell is unrolled.
- **The night half of a planet is not drawn** (1bpp/2bpp and planar,
  `r3_phalf`): its ink is all zero on every format, so when the box was
  erased whole and interlace was off this frame and last, the half is
  skipped. Exact except the crescent, which is still drawn.
- **Geometry**: `r3_xform`'s axis scaling and `r3_xlo` unrolled; the dust
  step's roll and conversion out of line behind patched sites; **mirror
  vertex pairs** (`rrmodel.mirror_pairs`, model header byte 8 = the pair
  count; the reference renders the renumbered models identically); FLT's
  nebula terms (`fl_anebula`/`fl_nterm`) cheaper.
- **Input**: `RRKEY` stores the map byte and bit at assembly time.
- **FAST NEBULA** (F4, `RRO_FACET`, options byte 5, `RR_ABI` 37, 5.3 and
  15.7): the owner's choice of LOOK's second proposal, opt-in for the
  nebula only - a faceted disc (`DISC_NRY_FACET`, fewer sides). Off adds
  no line. Area 7 on against off: Hercules -9 / -25k, CGA -1 / -8k, VGA
  -3 / -10k.

The bad scene, options off, every frame EXACT (`rrbench.py all`, tags
`base0` -> `fin1`), thousands of cycles a frame, mean / worst 10%:

| adapter | none | planet | nebula | target |
|---|---|---|---|---|
| Hercules (lone) | 370 / 434 -> **346 / 404** | 420 / 549 -> **381 / 476** | 449 / 618 -> **422 / 584** | 398 |
| CGA | 329 / 390 -> **310 / 365** | 375 / 481 -> **344 / 427** | 400 / 527 -> **378 / 498** | 318 |
| VGA (mode 0Dh) | 297 / 342 -> **274 / 326** | 337 / 426 -> **301 / 368** | 363 / 478 -> **337 / 447** | 318 |

Stages (Hercules, no backdrop): mesh 202.2 -> 185.3k, xform 35.2 -> 31.1k,
dust 22.6 -> 21.4k; mesh on CGA 143.1 -> 130.7k, VGA 143.5 -> 129.2k; the
planet's backdrop Hercules 36.7 -> 20.3k, CGA 27.3 -> 15.2k, VGA 26.9 ->
14.7k. The scenes (`rrbench.py scenes`, blocks EQUAL every frame), mean
frame h / c / v:

| scene | base0 | fin1 |
|---|---|---|
| A | 258 / 267 / 245 | 235 / 249 / 225 |
| B disc | 380 / 325 / 302 | 312 / 281 / 247 |
| C | 421 / 356 / 296 | 317 / 291 / 228 |
| D | 428 / 381 / 366 | 400 / 360 / 337 |
| E | 721 / 600 / 517 | 594 / 517 / 423 |
| F | 472 / 411 / 347 | 367 / 345 / 277 |
| G open | 589 / 436 / 377 | 518 / 413 / 369 |
| G turning | 272 / 222 / 211 | 256 / 207 / 193 |

The props flight (`RRNAVPLAN=props rrbench.py nav`, tags `fin1p-*`), the
gate flown through, mean / worst: Hercules 523 / 1064k, CGA 457 / 877k,
VGA 373 / 657k; the refinery at 450 hu 789 / 985k, 728 / 843k, 543 / 636k.
Against `fbef85dcd` alone (RASTER's own A/B, the white cores and the
clamp fix): gate Hercules 545 / 1113 -> 527 / 1065k, CGA 472 / 910 ->
460 / 880k; refinery 817 -> 794k, 752 -> 732k. A `base0` props run on the
pre-pass snapshot was not taken (that snapshot's tree no longer boots
under the current bench's boot cache), so the props' base is RASTER's.

**Bytes**: the W2 slot 37 -> 41KB (rr3dk's need 41,523: the budget's
40KB WATCH line, which the owner keeps as a warning and not a limit);
R3D 1bpp/2bpp ~+720-780 image and +1.5-2.7KB bss for the white cores and
tables, `R3_NSITE` 208 (203 sites in R3DH/R3DC, 191 R3DK) and 168 on R3DP
(143); R3DP -127; rrvp +79; rrflt +42; rrshl +40; the spine +3.

**Proposed and declined** (LOOK, with screenshots, the owner's answers):
interlace on by default (it is an option already, F1); ships at 7/8 size
(the ships are the game); meshes interlaced (see-through). **Rejected on
measurement**: a whole-box backdrop writer (+120k), long-row `rep stosw`
(+2.7k), a four-phase Hercules unroll and a four-row unroll, an
address-table dispatch, port-only GC writes. **Left as leads**: CGA's
present (`vid_rce`, ~36k, card wait states on `rep movsw`: an 8KB shadow
with `repe cmpsw`, unmeasured); diagonal line pieces (needs `rrrender`
and R3D to change together, since `rrexact` compares the pieces); R3DP's
`r3p_seg` set-up (~760 cycles a segment, 25-40 a disc frame). Not run:
`test-full` (a feature branch), the whole soak tier, real hardware.

## 7. The module manager

### 7.1 Loading, the directory and the alternates

**The module directory** (`rr_mdir`, four bytes a module: id, slot, the
part's row, its class) is the one table that says what a module is. The
class byte is `RRMC_PIN` or `RRMC_KEEP` (7.4), `| RRMC_ALT` for a module
that is one of its slot's **alternates**: modules of which a machine loads
ONE (slot V's VID, VIDC and VP - 13; slot W2's R3D, R3DC, R3DP, R3DH -
11.5). The door
chooses each such slot's (`rr_alt`, a byte a slot: `rr_vid`, `rr_r3id`),
and `rr_mapid` turns any member of a set into the chosen one, so a mode row
names the set by any member (`RRM_VID`, `RRM_R3D`). **Adding an alternate
is a row of `rr_mdir`, a part row, and the door's line that picks it** -
nothing else in the spine knows the set's members. `| RRMC_DELTA` (`RR_ABI`
49) marks a module whose part is a DELTA against another module (7.5). A host reads the
directory through the debug block (`RRDB_MDIR`, `RRDB_NMOD`); the budget
gate does.

`rr_mload` (AL = a module id) maps the id, EXITs the slot's occupant and,
for a module RESIDENT in its slot (`rr_sres`, 7.4), moves nothing. A module
that is not: at the door its part is read into the slot with `op_into` and
it is resident from then on; inside the bracket nothing is read - the load
answers `RRE_AGAIN` and the game goes by the return door (7.4). Then it checks, in this order: the magic, the id, the
slot, `image` = the part's length (`RRE_MAGIC`); the abi (`RRE_ABI`); image
+ bss within the slot (`RRE_SIZE`). It zeroes the bss, writes `ds_cell` and
the context block, and calls INIT (`RRE_INIT` if that refuses; `RRE_READ`
if it refused with that). A failure leaves the slot empty and the code in
`RRDB_ERR`; `RRE_AGAIN` is not a failure and is not left there.

### 7.2 `op_into` (`apps/os88pinto.inc`)

`op_self`'s read (SPEC.md 20.12.9.1) without a claim: DS:SI = the part's
row, DS:DI = the file's name, AL = the table's format, ES = the destination
segment, DX = its capacity in bytes; out CX = the part's length at ES:0, or
CF=1 with AX = `OPI_E_*`. The packed stream is read into the top of the
destination and expanded down onto offset 0, so the destination must hold
the part's length plus 1,536 bytes. It reads whole sectors (SPEC.md
18.4.4.2), so it is for kern_big and kern_mega; kern_small is refused at
launch in words.

**A part read into the MIDDLE of a shared segment** (the PROPS, 11.6:
MODELS at `RRP_OFF`, `RR_ABI` 23) goes through a DERIVED segment, never a
sum: `rr_artld` asks `OSAPI_SEG` `SEG_SUB` for MODELS + `RRP_OFF / 16`
paragraphs, `RRP_KB * 64` long (a selector on kern_mega, the plain sum
elsewhere - SPEC.md 50.6.11), and hands that to `op_into` as ES with DX =
`RRP_KB * 1024`, the part and the loader's 1,536 bytes of room. The TEXT
below it is read first, into MODELS' own offset 0; neither can reach the
other's bytes (`rrbudget.py --props` holds the offsets).

### 7.3 Adding a module

1. `apps/regulus/rr<name>.asm`, with `RR_MODULE`; an id in `rrabi.inc` if
   it is new.
2. `regulus.asm`: a lazy row at the end of the part table (and the count in
   `OS88_PARTS_BEGIN`), and a line in `rr_mdir` naming its slot, its row
   and its CLASS: `RRMC_PIN` - every module is resident in a slot of its
   own and its INIT takes the image its EXIT left (7.4's PIN rule) - or
   `RRMC_KEEP` for the one whose slot the cockpit composer shares (STN's
   M4); `| RRMC_ALT` and the door's line if it is an alternate (7.1).
3. `Makefile`: its name in `$(RRMODS)`, **in the part table's order**. (A
   module built more than once from one source, as R3D is - 11.5 - has a
   rule of its own and is left out of the pattern rule.)
4. A mode row that names it, or a request that loads it. A new SLOT is a
   row of the carve, `RRS_*` in `rrabi.inc` and its name in `rrbudget.py`'s
   `SLOT_NAMES` (its size is derived, 2.1), `rr_slotkb`, a
   word of the debug block (and a byte of `RRDB_SLOTID`: every field after
   them moves, so the debug block's `RRDB_*` from `RRDB_SLOTID` on are
   renumbered and `RR_ABI` bumps), the occupant macros' width (`RR_ALL`,
   `RR_ALLN`), and the slot's name in `tools/rrbudget.py`,
   `tools/rrprobe.py`, DBG's `dg_slotn` and `dg_vch`, and
   `t_regulus_budget` (its `SLOTS` and `CLASS_VERBS`). Slot M3 (17.21) is
   the worked example.
5. Nothing for its size: its slot is derived (2.1). A module's slot must
   be its own and its alternates' (7.4): a module that would share one is
   a new slot, never a cache (there is none since `RR_ABI` 70).

Nothing else changes, because modules never call each other.

### 7.4 The resident modules (the module cache, `RR_ABI` 34-69)

**No load inside the bracket reads the disk, on any kernel** (6.3). What a
load needs is where it lives before the bracket starts: **every module in
its own SLOT**, RESIDENT there from the read that put it there to the
window's close (`rr_sres`, a byte a slot: the module whose image the slot
holds as its last EXIT left it; a host reads it through `RRDB_SRES`).
**There is no module cache since `RR_ABI` 70.** From `RR_ABI` 34 to 69 the
modules that shared a slot were held a second time in OP_ZERO cache rows
and COPIED into the slot at a load (until 34 every module was: 101 to
104KB, about 68KB of them held twice for no purpose - the owner,
2026-12-07); at the end the one row (24KB) held a second STN, there only
because the cockpit composer takes STN's slot (below).

**The classes** (`rr_mdir`'s fourth byte):

| class | modules | where it lives | rule |
|---|---|---|---|
| `RRMC_PIN` | VID (VP, VIDC), FLT, SND, SHL, R3D's four builds (since `RR_ABI` 36), NAV and SCR (since 49) - and DBG in a debug package (16) | its SLOT, read by the door's fill (`rr_cfill`) when it is not resident there (the first door; a window moved to a display with other alternates) | a load is the checks, the bss zeroed and INIT on the image its last EXIT left |
| `RRMC_KEEP` | STN alone (since `RR_ABI` 70; the cache's class from 34 to 69, STN's and NAV, SCR and DBG's until 49) | its SLOT, M4 - which the cockpit composer shares (13.2.1): the composer's read DISPLACES it | the PIN rule; NOT read by the door's fill (a door that reads the composer would read STN first only to overwrite it): read back at a run's entry on kern_big (below), else by its first load - the return door inside a bracket; `RRMB_EVICT` forgets its image (a test's miss) |

(`RRMC_FRESH`, a module whose INIT needs a PRISTINE image, kept in the cache
and copied at every load, was R3D's until `RR_ABI` 36 and nobody's after; it
went with the cache.)

**The PIN rule: INIT takes the image its EXIT left.** A module that patches
its own code (11.3, 5.4's applied options) or keeps state in initialised data
is resident only if its INIT, run on the image a used EXIT left, gives what
it gives on a pristine one. Two modules needed a line for it: SND's INIT
writes its control block (`sn_ctl`, 14.4) back as assembled - the host's
request, the flags, the counters - and VID's EXIT (`vid_rest`, rrvidhud.inc:
VID, VIDC and VP) puts back the three sites it patches in its own code (the
message line's two doors, which its INIT saves "as assembled", the hit
lamp's `JNE` and the first pass's `CALL`). FLT and SHL needed nothing: FLT's
INIT applies the options afresh and SHL patches nothing. **R3D is PIN
since `RR_ABI` 36** (it was FRESH, a pristine copy in the cache, 23-24KB):

- its INIT is split: the models are CONVERTED once an image (`r3_conv`, a
  byte of the image, set at the first INIT and never put back), and every
  load WALKS them for the hull words `r3_hfp` alone (`r3_cvon` off); the
  ink sites (`r3_fsv`), `r3_pcvk` and `r3_gen` are made every load. A
  guest prop is converted at each copy, as before (its slot is bss);
- its EXIT, `r3_exit`, walks `r3_sites` - every site R3D patches in its
  own image, with its value as assembled - and writes them back: the
  cores' inks, slopes, ends, view and stride, the dust's, the field's and
  the lines' immediates, the doors a frame patches (`r3_xtra`, NAVX, the
  PERSP object's, the interlace's `r3_iltab` and `r3_lctab`, the walks'
  `r3_ppat`), and the words that cache what the code holds (`r3_fdks`,
  `r3_fska`, `r3_fskb`, `r3_gen`). The table is GENERATED
  (`tools/rrsites.py`): R3D is assembled TWICE (the Makefile), the first
  pass's listing read for every `MOV` whose destination is a direct address
  inside the image and for the three tables R3D patches through, the
  second pass assembling the table in at a fixed capacity (`R3_NSITE`, 168;
  158, 158, 150 and 121 sites in R3DH, R3DC, R3DK, R3DP - 137 in R3DP since
  its cores' slopes are patched, 11.3.3.2) so the layout
  does not move, and `--check` holding the second pass to the first. A new
  patched site therefore needs nothing but its `MOV`; one reached through
  a NEW table needs a line in `rrsites.py`.
- what it costs: +748 bytes of image a build - the table 674 (4 bytes a
  site, the terminator), `r3_exit` and INIT's split the rest - and 1 of
  bss; W2 34 -> 35KB; and NOTHING at draw time - the frame runs the same code as
  before. The cache loses R3D's image: its rows re-derive from 26 + 36 to
  38 + 1KB (row 0 NAV, SCR and DBG; row 1 empty, the constant's second
  row), the launch claim 265 -> 243KB and claim + spine 275 -> 253KB of
  the 454 ceiling.
- proved: `regulusmods` holds R3D's image at the bracket's entry, first
  door against a later door after a flight, byte for byte on CGA, a lone
  Hercules and (since this) VGA - red with `r3_exit` skipped (R3DC's image
  differs at 0841h, 17F7h, ...); and every byte R3D's slot held
  differently from its built image after ALL of `rrexact`'s scenes (every
  group, all four cores: the dust, the fields, the marks, interlace, NAV's
  markers and sub-window, the lane, the props and the ring) was a site of
  the table, the models or the spine's header words.
- **Measured** (MartyPC, the 360KB disks; `RR_ABI` 35's tree with 11.3.3.1
  against 36's, each run twice, guest seconds - the first door Enter to the
  title's first frame, a later door Esc and Enter, a return door NAV
  unloaded and evicted and `SYSTEM` asked for, to its next frame):

  | | CGA 35 | CGA 36 | Hercules 35 | Hercules 36 | VGA 35 | VGA 36 |
  |---|---|---|---|---|---|---|
  | first door | 11.87, 11.92 | 12.37, 12.33 | 12.27, 12.48 | 12.45, 12.52 | 11.63, 11.58 | 12.18, 12.18 |
  | later door | 2.12, 1.75 | 1.60, 1.50 | 2.60, 2.45 | 2.52, 2.35 | 2.05, 1.93 | 2.05, 1.88 |
  | return door | 2.87, 2.88 | 2.95, 3.02 | 3.78, 3.70 | 3.98, 3.92 | 3.77, 3.72 | 4.05, 4.03 |

  The same nine parts read in each. A later door no longer copies R3D's
  24KB out of the cache (0.1 to 0.4 s), and the EXIT's walk is ~5k cycles;
  the first and return doors' +0.1 to +0.55 s are their READS - the part
  file's layout moved (each R3D build +748 bytes ahead of NAV's part) and
  nothing else in them did - which the next layout change can move either
  way. At draw time it is the same code: the gate passage (11.3.3.1's
  script) 486.6 / 966k -> 486.8 / 966k on CGA, 559.0 / 1,190k -> 558.8 /
  1,190k on Hercules, 423.1 / 811k -> 424.0 / 815k on VGA (mean / worst
  tenth), and the seven scenes A-G within a few k of the base on all three
  (17.9.4's script; the one- and two-frame cells of G, which wait on the
  card's retrace, within 30k). `regulusmods` holds every PIN
module to the rule: the PIN slots' images at the bracket's entry (a
breakpoint on `rr_main`, every INIT done, no frame run) at the first door and
at a later door after a flight, a return door and the title must be equal
byte for byte, the spine's `ds_cell` and context block aside - which SND
failed with its control block unwritten (`0054`, `0058`: the flags and the
service counter) and passes with it.

**NAV, SCR resident (`RR_ABI` 49).** The cache was a second copy of the
KEEP modules, sized to hold every one on every machine, so nothing was ever
evicted in a session (the disk and RAM report, 3): 38KB of RAM held twice
for no purpose. NAV and SCR are PIN in their own slots M2 and M3 now; DBG
left the release package (16). Neither NAV nor SCR writes into its own
image - not by a direct or indexed address (their listings: 0 places, the
report's scan) and not through a pointer (`regulusmods` holds each image,
after a flight, every EXIT and a door, to its BUILT image byte for byte, the
spine's `ds_cell` and context block aside) - so INIT on the image EXIT left
is INIT on a pristine one with nothing to put back. (STN stayed KEEP, in the
cache, until `RR_ABI` 70: below.) A later door that changed nothing reads
nothing, and SYSTEM's entry no longer copies 36KB out of the cache (about
0.1 s on the 5150, PREDICTED from `rep movsw` - the measured doors are in
7.5).

**STN resident (`RR_ABI` 70).** The owner wants RAM kept for features
still to come (a first-person mode among them) and "the module cache ... to
get more judicious": the cache's 24KB row was a second STN. STN writes
nothing into its own image (its listing: no `MOV`, `INC`, `ADD`, ... to a
direct or label-indexed address inside the image - 0 places, the scan done
for NAV and SCR, against 23 in VID and 19 in SND - and `regulusmods` holds
its image in M4, after an inventory session, a station session and a
return door, to its BUILT image byte for byte, the spine's `ds_cell` and
context block aside), so it is PIN by the rule and resident in M4. What
stands between it and M4 is the COMPOSER (13.2.1): read into M4 at a door
when the art buffer lacks this machine's format (the first door) or a
bracket asked for it (a ship changed after STN came), it runs inside the
bracket at a cockpit mode set, so it must be in RAM there; every other slot
is a resident module's then. Three ways were weighed:

- the composer in a slot (or above STN's image in a grown M4) of its own:
  M4 30 -> 41KB (STN's image, then the composer over STN's bss, 17.5KB with
  its 2.3KB and the loader's room): **-13KB** for no time;
- **STN read back by its load** (a return door at the first I after each
  composition): **-24KB**; MEASURED (MartyPC, NEW RUN by keys, I in its
  flight) the first I 0.63 -> 3.28 s on CGA, 0.78 -> 3.60 on Hercules,
  0.62 -> 3.95 on VGA: 3 reads, 38 sectors and a door (the desktop shown
  between the brackets);
- **the same, and at a RUN's entry STN read back into M4 right after the
  composer, under the same `LOADING...`** (`rr_ckstn`, inside `rr_ckpose`):
  **-24KB**, the first I as before, the run's entry the 3 reads longer -
  the run's first save already holds the user under that message (13.2.1).
  **Built.** Only in a RUN (`RRSNF_RUN`: the only flight that has a HOLD -
  a Skirmish's composition reads nothing more) and only on kern_big
  (`rr_dpm` 0): **this is the one read inside a bracket**, a PREFETCH and
  not a load - it is no module's INIT, and if it is not made (kern_mega,
  whose real-mode bracket has no file read, 6.3) or fails, STN is simply not
  resident and its first load is the return door, the path every load has
  and the one `regulusmods` and `regulusmega` exercise. The voices are
  hushed before it (`rr_cread`, 14.2).

**A module's slot is its own** (and its alternates'): another occupant
would overwrite the resident image at a mode change and make the next load
a disk read. `rrbudget.py` refuses a directory where a module shares a slot
with anything but its alternates, and a KEEP module anywhere but M4 (the
composer, not a module, is the one other occupant it allows, 13.2.1). GAL,
OUT and MIS are planned for slot M1 beside SHL: when the first of them is
built it takes a slot of its own, or SHL becomes the composer-like case -
the gate says so the day it happens.

**The fill** (`rr_cfill`, at every door, before the mode's loads; every
slot's occupant has EXITed at a door): every PIN directory row that is this
machine's (`rr_mine`: no alternate, or its slot's chosen one) and is not
resident in its slot (`rr_sres`), in the directory's order - the file's, so
the reads walk it forwards - read into its slot with `op_into` (a DELTA's
base added, 7.5) and marked resident. A KEEP module is not filled: its load
reads it. A window moved to a display with other alternates finds `rr_sres`
naming the other build and reads this one. Otherwise a later door reads
nothing.

**A load** (`rr_mload`): a module resident in its slot - nothing moved;
then 7.1's checks, the bss zeroed and INIT. A load that fails leaves its
slot holding no resident image, so the next door reads the module again.

**A MISS, and the return door.** A load inside the bracket of a module that
is not resident (STN after the composer, without the run's prefetch; one
the host evicted; in principle a PIN module whose slot holds another
alternate, which no bracket asks for):

1. `rr_mload` notes the module (`rr_want`), counts the miss
   (`RRI_CMISS`), asks for the bracket's end and answers CF=1, AL =
   `RRE_AGAIN`. The frame finishes; the mode byte already says where the
   game was going.
2. `rr_main` EXITs every module and returns; the kernel restores the
   desktop.
3. The door (6.1) writes a file write the bracket deferred (its bytes are
   in a slot about to be reused), takes its own segments afresh, sets
   `RRDF_RESUME`, runs `rr_cfill`, then loads the mode's modules - the
   missed one read into its slot by its load - and `rr_want` if the mode
   does not name it (F10's DBG), and enters the bracket again.

STATE, SCENE and the rest of the launch claim are untouched, so the flight
is where it was; what a module kept in its own bss is not, which is what
`RRDF_RESUME` is for: **an INIT that would set shared state up afresh
leaves it when the flag is set** (it is clear again once the bracket runs).

**A request in flight across the door** (`RR_ABI` 78). A door can fall
between a request and the frame that carries it out, so neither half may
live only in a module's bss, and the shared state the request was written
into may not be reset by an INIT under `RRDF_RESUME`. Two broke the rule
until 78: SHL kept NEW RUN's owed first save, the docked start's countdown
and the pilot in its bss (18.22's 78 amendment: the run held `LOADING...`
for ever), and **SCR's INIT zeroed the LINK** (SCENE's `RRSL_*`) at every
load - so a dock that missed STN (kern_mega, STN not resident since the
run's composition; on kern_big too, a CONTINUE whose ship the art buffer
already held, so that nothing read STN back) opened the record's FIRST
station, not the one docked at or saved at (`RRSL_STN` 0), and any other
request in the link at a door was lost with it. SCR keeps the link under `RRDF_RESUME` now (at a first door it is
cleared as before); 19.13.1's `RRST_PGREQ` went into STATE for this very
reason and stays there. **Checked and not of this class**: SHL's F10 and
Esc saves (`sh_rsq`) - a flying mode's entry drops them anyway, door or
not; the result pages, ABANDON and a slot's delete - the title and RESULT
load nothing, so no door can fall in them; SETUP's choices (`sh_pl`,
`sh_ar`) - every door resets them, the first included, by design (they are
no request); NAV - its INIT under the flag keeps the record and block, its
state is STATE's NAV block; STN - nothing of it is pending before its own
load; FLT - nothing under the flag (the flight goes on). `regulusmega` 9
holds the link (`RRSL_STN` REFINERY's through the miss) and 10b NEW RUN
through the composer's door; `regulus-run-new`'s second run (a KITE, STN in
M4 after the first run's entry) holds kern_big's.

**It is the ONE path for a load, on every kernel.** On kern_big a miss could
read the part from inside the bracket; it does not (the run's prefetch above
is not a load). A real-mode bracket on kern_mega cannot (6.3), so that path
would be a second one, exercised only on the kernel the tests run least. On
kern_mega the slots are claims (LDT selectors at the door, their paragraphs
in a real-mode bracket through `rr_rlist`), so a resident image is reached
the same way in either kind of bracket; nothing about residency is a
segment sum.

**The gate** (`tools/rrbudget.py`, every `make regulus`): it reads the
directory out of the assembled spine (and holds it to the source's) and
fails when a module shares its slot with anything but its alternates, when
a KEEP module is outside M4 and when a class is neither PIN nor KEEP; it
prints `no module cache` and which slot the composer shares.
`t_regulus_budget` is its second reader: no cache row in the carve (the row
after MODELS is the first module's part), every module's slot its own.

**Measured at `RR_ABI` 70** (MartyPC, the 360KB disks, one boot each, guest
seconds off the cycle counter and the FDC's read commands; the first door
Enter at the window to the title's first frame; the run's entry NEW RUN's
last Enter, a fresh slot's WREN, to the world's third frame with
`RRDF_VHOLD` clear; the first I from the key to the HOLD's second frame;
the tree before is origin's with the faster composer merged, `2e4da4ab3`):

| | CGA | a lone Hercules | VGA (mode 0Dh) |
|---|---|---|---|
| the first door | 16.65 -> **15.48** s, 32 -> 31 reads, 314 -> 281 sectors | 16.48 -> **15.78** s, 31 -> 32, 305 -> 270 | 16.65 -> **16.20** s, 31 -> 33, 310 -> 282 |
| the run's entry (NEW RUN, WREN) | 4.33 -> **6.22** s, 2 -> 5 reads, 5 -> 43 sectors | 6.57 -> **8.43** s, 2 -> 5, 5 -> 43 | 6.23 -> **7.72** s, 2 -> 5, 5 -> 43 |
| the first I | 0.63 -> **0.58** s, no read | 0.78 -> **0.82** s | 0.63 -> **0.65** s |
| a second I | 0.55 -> 0.57 s | 0.73 -> 0.65 | 0.52 -> 0.52 |

The first door reads STN no more (the composer took M4 at once): 25 to 35
fewer sectors and 0.45 to 1.2 s. The run's entry pays the 3 reads of STN's
part, 38 sectors - 1.5 to 1.9 s - under `LOADING...` (on the glass at the
read's first command on all three); the first I is the copy-free load it
was. The variant without the prefetch (the return door at the first I) was
measured on the tree before the composer's speed-up merged: the first I
0.63 -> 3.28 s (CGA), 0.78 -> 3.60 (Hercules), 0.62 -> 3.95 (VGA), the
run's entry unchanged. Few tenths are frame alignment (one run each).

**At `RR_ABI` 36 R3D lived in its slot**: the cache rows were 38 + 1KB -
row 0 NAV, SCR and DBG (38,192 bytes), row 1 empty - and the launch claim
243KB, claim + spine 253KB of the 454 ceiling (265 and 275 at 35).

**What each machine held at `RR_ABI` 35** (`rrbudget`, rows 26 + 36KB):

| machine | slot V (resident) | slot W2 (cached) | row 0 | row 1 | spare |
|---|---|---|---|---|---|
| a lone Hercules (8.4) | VIDH | R3DK | 26,032 | 36,096 | 1,360 |
| a Hercules beside a colour card | VIDH | R3DH | 26,144 | 36,096 | 1,248 |
| CGA | VIDC | R3DC | 25,664 | 36,096 | 1,728 |
| VGA, EGA (mode 0Dh) | VP | R3DP | 26,400 | 36,096 | 992 |

Row 0: R3D's build and DBG; row 1: NAV and SCR. 11.3.3's true perspective
(+1,769 bytes an R3D image) put R3D, DBG and SCR past the 40KB WATCH, so
the first fit re-derived the rows: 62KB where `RR_ABI` 34's were 40 + 20
(row 0 R3D, DBG and SCR, 39,952 to 40,704; row 1 NAV, 19,920). (At `RR_ABI` 31 the rows were
64 + 64KB and held 103,424 to 106,496 bytes, 24KB kept spare.)

**Measured on the 5150** (MartyPC's twins, the 360KB disk, the same system
disk, guest seconds off the cycle counter and the FDC's own counts; the
first door is Enter at the window to the title's first frame, a later door
out and in again, a return door NAV unloaded and evicted and `SYSTEM` asked
for; 2026-12-07, `RR_ABI` 31's tree against this one):

| | CGA, `RR_ABI` 31 | CGA, 34 | Hercules, 31 | Hercules, 34 |
|---|---|---|---|---|
| the first door | 11.53 s: 20 reads, 198 sectors | **10.85 s**: 18 reads, 197 sectors | 11.90 s: 20 reads, 202 sectors | **11.68 s**: 19 reads, 202 sectors |
| a later door | 1.68 s, none | **1.43 s**, none | 2.25 s, none | **2.20 s**, none |
| a return door | 3.18 s, 3 reads, 30 sectors | **2.83 s**, 2 reads, 30 sectors | 4.08 s, 3 reads, 36 sectors | **3.88 s**, 3 reads, 36 sectors |

Residency costs no door anything: a PIN module's later load moves nothing
where it was a `rep movsw` of 8 to 16KB, which is the 0.05 to 0.35 s the
later and return doors gained; the first door no longer copies the PIN
images into the cache. (The figures of 2026-12-06 - first doors of 8.6 and
9.7 s - were taken with the art and the modules a third smaller and the FDC
counted differently; the comparison here is the two trees on one harness.)

### 7.5 The deltas: one build whole, the others as what differs (`RR_ABI` 49)

The owner (2026-12-07): *"Could the different renderers share most of their
code once, and only need to load the differences? They could still end up
in one 'slot' in ram for performance."* R3D is one source built four times
(11.5), VID one source built three times (13, 8.3) and SCR shares NAV's
tables and arithmetic as source (17.21); a byte diff of two builds sees
little of what they share because nearly every common routine names an
address that moved, but the ASSEMBLER's listings say which source line
emitted which bytes. So:

- **The format** (`tools/rrdelta.py`, one file a delta, `build/<name>.rrd`):
  `[0, L)` the module with every byte under an ALIGNED RUN its own minus the
  base's (mod 256: mostly 0, or one repeated address step - what LZ4 packs)
  and every other byte its own; then `n` runs of `dw` target offset, `dw`
  base offset, `dw` length, in target order, non-overlapping, never over the
  base's header and context block (the bytes the spine writes in a loaded
  module); then `dw` the BASE's module id, `dw L`. A run is a stretch of
  listing lines with the same source text and the same byte count in both
  (difflib over the two listings). The file is a part like any other,
  packed by `os88pkg.py` (LZ4, or LZ4 + E8 where shorter).
- **The build** fails unless the delta applied to its base IS the module
  byte for byte (`rrdelta.py` asserts it writing the file, `rrbudget.py`
  again over the stitched set, `t_regulus_delta` a third time with an
  applier of its own walking as the guest walks). A new build of R3D or VID
  is one more name on its base's line of the Makefile's `RRDELTA` and a
  directory row `| RRMC_DELTA`: nothing else.
- **The deltas, and the bases**: VIDC and VP against VIDH (`rrvid`); R3DC,
  R3DP and R3DH (`rr3dk`) against R3D (`rr3dh`) - the Hercules beside a
  colour card, the owner's 5150, which pays nothing; SCR against NAV.
  Measured over every choice of base (packed bytes of the set): R3D 39,985
  (base `rr3dh`), 40,986 (`rr3dc`), 42,358 (`rr3dk`), 45,765 (`rr3dp`); VID
  13,802 (`rrvid`), 13,921 (`rrvidc`), 15,092 (`rrvp`). The composers
  (`rrckh` against `rrckl`: 8,060 -> 6,442 packed) are NOT a delta: their base
  would be read at a door into M1 while SHL is resident there, a 13KB
  re-read for 1.6KB of disk.
- **At the door** (`rr_cread`, `rr_dbase`, `rr_dapply`): the delta part is
  read into the module's slot exactly as a module part is (`op_into`, the
  slot its read buffer); the base named by its trailer is either RESIDENT in
  a slot of its own (SCR's NAV: the directory reads NAV just before SCR) and
  used there, or its own part is read into slot **M1** (`RR_DSLOT`: an
  alternate's base, the slot's other build - empty at the first door, since
  every alternate comes before SHL in the directory; at a later door that
  reads an alternate, the window moved to another display, SHL is marked not
  resident and read again after it); then one pass adds the base's bytes
  under every run, a word a step (each byte mod 256: `lodsw`, two `add`s,
  `stosw`), and the module's checks, bss and INIT follow as for any load.
  The voices are hushed before the reads as before any part read (14.2).
  `rrbudget.py` sizes M1 for the largest base and its loader's room and
  FAILS a delta after M1's occupant (that read would be paid twice), a
  delta whose base is itself a delta, and a resident base that is not a
  PIN, non-alternate module earlier in the directory.
- **What it costs**: nothing at draw time - the slot holds the image nasm
  assembled, at the same addresses. The spine +111 bytes (`rr_dbase`,
  `rr_into`, `rr_dapply`: 113 of code, `rr_into` shared with the plain read).
  Slot M1 +2KB for the R3D base. On the disk:

  | part | before (whole) | as a delta | saved |
  |---|---:|---:|---:|
  | VIDC | 7,094 | 2,637 | 4,457 |
  | VP | 7,383 | 4,002 | 3,381 |
  | R3DC | 22,265 | 4,682 | 17,583 |
  | R3DP | 21,196 | 6,995 | 14,201 |
  | R3DH (`rr3dk`) | 22,111 | 5,902 | 16,209 |
  | SCR | 13,567 | 11,046 | 2,521 |
  | DBG (out of the release package, 16) | 2,056 | - | 2,056 |

  (Packed bytes; "before" is the tree the work started from. With origin's
  work merged the same day, MEASURED on one tree each side: `REGULUS.O88`
  **223,788 -> 163,228 bytes, 222 -> 163 of the 360KB disk's 354
  clusters**; 720KB 165 of 713.)
- **The doors** (MEASURED, MartyPC, the 360KB disks, guest seconds off the
  cycle counter and the FDC's read commands; first door Enter to the
  title's first frame; later door Esc and Enter; SETUP -> SYSTEM inside the
  bracket; return door STN unloaded and evicted and the HOLD asked for; one
  run each, the same system disk, the package of the tree before (origin
  merged) against this one's - so a few tenths are frame alignment):

  | | CGA | a lone Hercules | VGA (mode 0Dh) | Hercules + colour (the base) |
  |---|---|---|---|---|
  | first door | 14.35 -> **15.47** s, 28 -> 32 reads | 15.57 -> **15.82** s, 29 -> 32 | 14.38 -> **15.55** s, 27 -> 32 | 14.90 -> **14.10** s, 29 -> 29 |
  | later door | 1.28 -> 1.23 s | 1.95 -> 1.70 | 1.62 -> 1.58 | 1.43 -> 1.55 |
  | SETUP -> SYSTEM | 0.22 -> 0.23 s | 0.22 -> 0.22 | 0.20 -> 0.08 | 0.17 -> 0.08 |
  | return door (STN) | 2.95 -> 2.70 s, 2 reads | 3.92 -> 3.67 | 3.57 -> 3.40 | 3.53 -> 3.30 |

  The first door of the three machines that read deltas is about 1.1 s
  longer on CGA and VGA (the base's part, 22KB more read and expanded, and
  the add pass; the report predicted 1.0-1.4 s) and 0.25 s on a lone
  Hercules; on the base machine it is 0.8 s SHORTER (SCR's smaller part,
  DBG gone, nothing copied into the cache). Later and return doors move by
  frame alignment only: they read no delta (every PIN module is resident).

## 8. Video

### 8.1 The geometry record (`RRG_*`, 32 bytes)

Filled by VID at `RRV_V_SETUP`, copied to every module. The simulation
never reads it.

**The cockpit at the mode set is the mode's** (2026-12-06): the spine
passes CX = the entered mode's `RRMF_VSET` to `RRV_V_SETUP`, and VID
(`vid_panel`, VP's `vp_panel`) draws its cockpit - or the plain frame -
only when it is not 0. The door's mode set is for `TITLE`, whose screen
is the shell's: it used to draw the whole cockpit (the art stream, every
label, the HUD's caches) and the title then painted over it, a flash of
cockpit on every start-up on the 5150. A `VSET` mode entered after it
sets the video mode afresh (15.1) and gets the cockpit then. Cost: VIDH
4 bytes and VIDC 7 SMALLER (the `vid_fast` test rewritten round DX paid for the
`push`/`pop cx` and the `jcxz`), VP +5, the spine +13.

| offset | field |
|---|---|
| 0 `RRG_MODE` | db the `FSXM_*` id; `RRG_NOMODE` (FFh) before a mode is set |
| 1 `RRG_FMT` | db `RRF_1BPP` 1, `RRF_2BPP` 2, `RRF_PLANAR16` 4 |
| 2 `RRG_FLAGS` | db `RRGF_FLIP` 1 = presents by page flip; `RRGF_VGA` 2 = the card has write mode 3 and a DAC (clear on an EGA) |
| 3 `RRG_GEN` | db bumped at every mode set |
| 4 `RRG_VSEG` | dw the card's frame buffer segment |
| 6 `RRG_SW`, 8 `RRG_SH`, 10 `RRG_SSTRIDE` | dw the screen in pixels, card bytes a row |
| 12 `RRG_VX`, 14 `RRG_VY` | dw the 3D view's origin on the screen, pixels |
| 16 `RRG_VW`, 18 `RRG_VH` | dw the view, pixels and rows |
| 20 `RRG_VSTRIDE` | dw COMPOSE bytes a view row |
| 22 `RRG_FX`, 24 `RRG_FY` | dw focal lengths in pixels; FY/FX is the pixel aspect |
| 26 `RRG_VXB` | dw the view's origin in card bytes from a row's start |
| 28 `RRG_BANKS`, 29 `RRG_PAGES` | db |
| 30 `RRG_VSEG1` | dw the SECOND display page's segment when `RRGF_FLIP` (mode 0Dh: page 4, 32,000 bytes on, on a VGA and page 1, 8,000 on, on an EGA - 8.3; a lone Hercules' page 1, B800h - 8.4; each asked of the spine with `RRSV_SEGAT`); 0 = one page. Never `RRG_VSEG` + a step: under kern_mega's protected mode a segment is a selector |

Wave 0's rows (start values; the combat plan's D3 tunes them):

| adapter | mode | format | view | VSTRIDE | FX, FY |
|---|---|---|---|---|---|
| Hercules | `FSXM_HERC` | 1bpp | 448x208 at (136, 16) | 56 | 448, 289 |
| CGA, EGA | `FSXM_CGA320` | 2bpp | 256x128 at (32, 8) | 64 | 256, 213 |
| VGA, EGA | `FSXM_VGA0D` | planar | 256x128 at (32, 8) | 40 (the card's) | 256, 213 |

The first two rows are VID's; the third is VP's (8.3), which the door loads
into slot V in VID's place on a VGA or an EGA that offers mode 0Dh. On that
row `RRF_PLANAR16` means **no COMPOSE pixels**: `RRG_VSTRIDE` is the card's
stride and `RRG_VXB` the view's first byte in a row, because R3D draws
straight onto the card. VID's Hercules row on a LONE Hercules (8.4) is the
same row with `RRGF_FLIP` and `RRG_VSEG1` set: R3DH draws straight onto the
card too, and reads `RRG_VSTRIDE` (56) only as the row's check.

### 8.2 COMPOSE and the dirty list

```
+0       db nrect                 RRD_NRECT, 0..22
+1       db ndust                 RRD_NDUST, 0..80
+2       22 x (db xb, y, wb, h)   RRD_RECT: x and width in COMPOSE BYTES, y and h in rows
+90      80 x (db xb, y)          RRD_DUST: single bytes
+250     db nlrect                RRD_NLRECT, 0..136
+256     the pixels               RR_COMP_PIX: row y at 256 + y * RRG_VSTRIDE
+0x3800  136 x (db xb, y, wb, h)  RRD_LRECT: the lines' and the marks' pieces, after the pixels
```

The renderer **rewrites** the list every frame. VID copies each listed
rectangle (both lists) and byte from COMPOSE to the card through a table of
card row offsets (the bank interleave lives there and nowhere else) and
leaves the list alone. Coordinates are in the view and are trusted: the
renderer is ours. VID copies whole WORDS: a rectangle of odd width takes the
byte on its left as well (on its right at the view's left edge - the stride
is even). That is harmless because COMPOSE holds the whole frame, so any
byte of the view copies true; and VID steps the CGA's and the Hercules'
interleave a bank cycle at a time, with no test a line.

**An INTERLACED rectangle** (11.3.1: the backdrop's, under `RRSF_ILACE`) has
`RRDR_ILACE` (80h) set in its `wb`, an EVEN `y`, and `h` the number of rows
it copies: `y`, `y + 2`, ... `y + 2(h - 1)`. They are the list's LAST, and a
list that holds any has **`RRDN_ILACE` (80h) set in `RRD_NRECT`** - the count
is the other seven bits. That is VID's door (5.4): `vid_present` always
compared the count with `RRD_MAXRECT`, a flagged count fails it, and the
arm it falls to (`vid_over`) copies the interlaced rectangles - their row
loop, COMPOSE's step two rows, the flag out of each width for the copy and
back after it - and hands the whole ones back. A list with none takes the
path there was before the option, test for test. The view's `VY` is even on
both of VID's rows, so those are screen rows of one parity: on the CGA all
in bank 0, a card line apart (`vid_rci`: one `add` a row); on Hercules banks
0 and 2 in turn (`vid_rhi`: `+4000h`, and past 8000h back by `8000h - 90`).
COMPOSE's step is a row more. The row table's generic loop (a card neither
interleave describes) copies all `2h - 1` rows instead, which is as true.
Nothing else in the list is interlaced. The interlaced rectangles are listed
LAST, after every other one (R3D keeps them aside, `r3_ilr`), and a line's
piece inside one is still listed (`r3_lput` looks at the first `r3_nfull`
rectangles alone): its odd rows are not in that copy.

### 8.3 The planar present (VP, mode 0Dh)

Mode 0Dh has eight 8,000-byte pages on a VGA and two on an EGA (SPEC.md
53.4, 53.10). The game uses two: pages 0 and 4 on a VGA, pages 0 and 1 on an
EGA - segments `RRG_VSEG` and `RRG_VSEG1` (32,000 or 8,000 bytes on, VP's
`vid_pg1`). One is on the glass, the other is HIDDEN.

- **COMPOSE carries no pixels and no list.** Its header holds VP's
  `RRD_HSEG` (dw at 252: the hidden page's segment) and `RRD_DREW` (db at
  254). R3D's `DRAW` draws the frame into `RRD_HSEG` and sets `RRD_DREW`;
  VP's `PRESENT` then calls `RRSV_PAGE` for that page, makes the other page
  the hidden one and clears `RRD_DREW`. A frame R3D did not draw (a pinned
  packet already drawn, 11.2) is not flipped to, so the glass never goes
  back a frame. The present and the two pages are rrvidhud.inc's
  (`vid_fpresent`, `vid_single`, `vid_fhud`), shared with VID's Hercules
  pages (8.4).
- **ON A VGA THE FLIP DOES NOT WAIT** (`RRP_NOW`, SPEC.md 53.10.1). The flip's
  wait was the whole of the present - 37-38k cycles of a frame, half a
  70 Hz refresh - and a CRTC latches the start address at the next vertical
  retrace whatever the caller does meanwhile. So `PRESENT` writes it and
  returns, and **the first write into the page left** - R3DP's erase, at
  `r3_t_latch` - asks `RRSV_LATCH` first, which waits only when the latch
  has not happened yet. The spine PREDICTS it (`rr_sv_latch`): the retrace's
  period, measured once a bracket over 8 retraces (`FSXW_VSYNC` returns as
  one begins) and refined over the span of every later wait, and the time
  of the last retrace it saw put the latch at the first retrace after the
  flip; the page is free when the clock (`rr_clock`, the PIT) is past that
  by 0.5 ms. The prediction errs late - its anchor is read after the poll
  that saw the retrace - so it can wait when it need not and never the
  reverse; a span past 0.9 s since the last anchor is not trusted, and a
  card with no steady retrace (a measured period outside 6.7-25 ms) waits
  every time. Measured (6.5): the wait is 3-4k cycles a frame at the mean,
  where the flip's was 37-38k. **Page 4, not page 1**: its start address is
  7D00h, whose low byte is page 0's, so the kernel's two `out`s (high, then
  low) cannot be latched half written; page 1's (1F40h) could, for one
  refresh. **An EGA keeps the waiting flip on pages 0 and 1** (two pages is
  what it is promised). VP's HUD runs BEFORE the present (the mode table,
  15) so it draws the hidden page, never the one just left; in a frame R3D
  did not draw it asks `RRSV_LATCH` itself.
- **One page, when the flip is refused.** VP's `SETUP` asks `RRSV_PAGE` for
  page 0, which is already on the glass; a kernel that does not flip mode
  0Dh refuses (one older than SPEC.md 53.10's mode 0Dh arm did, and the view
  stayed black: every frame went to a page nobody saw), and so does
  `FSI_PAGES` < 2. VP then makes the page ON THE GLASS the one `RRD_HSEG`
  names, for good, and `PRESENT` only clears `RRD_DREW`; a flip refused
  later does the same and loses that one frame. R3D and the HUD need
  nothing: each swaps its history only when the page it is handed changes,
  so a page that never changes is one set, true of the last frame. The
  sixteen colours stay; the erase and the draw are visible on the glass
  (no retrace pacing), which is the price of a fallback and not a mode the
  game chooses. `RR_FLIPTEST=n` builds a VP (or a VID) whose flip is
  refused after n.
- **Each page keeps its own history** (CLAUDE.md, *Damage history belongs to
  each VRAM page*): R3D erases on the hidden page what IT showed - its
  boxes, line pieces and dust from two frames ago - not last frame's. R3D
  keeps two sets of that history and swaps them when `RRD_HSEG` is not the
  page the live set belongs to. VP's instruments keep a cache set a page in
  the same way, and redraw on the hidden page before the flip (13.3).
- **Everything outside the view is on both pages.** VP puts the cockpit art
  on page 0 and copies it to the other page with write mode 1 at the mode
  set; SHL draws its screens at `RRG_VSEG` and again at `RRG_VSEG1` (15.2),
  and DBG's overlay likewise (16) - on the page on the glass as well, with
  the same bytes on each, which is a drawing in progress on the glass as it
  always was on every adapter, never the hidden page's frame.
- **The graphics controller's resting state** between verbs is write mode
  0, read mode 0, set/reset disabled, bit mask FFh, map mask 0Fh, so a byte
  written to the card is colour 15 (white) where its bits are set: SHL's
  1bpp drawing needs nothing more. A verb that changes the state restores
  it before it returns.
- **Colour.** A pixel is a Regulus-16 role (`tools/rrtables.py`); white is
  role 15 and black 0. On a VGA, VP sets the attribute controller's sixteen
  palette registers to 0..15 and the DAC's first sixteen entries to
  Regulus-16; on an EGA the palette registers take each role's nearest of
  the card's sixteen (`rr_pal_ega`). A face's ink (material x 8 + shade) is
  the role `rrtables.INK_P16` names: the models' materials ARE their 16-colour
  palette, so no model carries a second one.
- **The span.** A solid span's middle bytes are one `REP STOSB` with the
  colour in set/reset: one write covers eight pixels in all four planes. Its
  end bytes are masked: on a VGA in write mode 3 (the byte written is the
  mask; the colour is set/reset), on an EGA through the bit mask register
  (write mode 0). `RRGF_VGA` picks the path; the EGA one runs on a VGA too.
- **D6, measured** (COMBAT-PLAN 2.1; MartyPC's cycle counter, 72 pinned
  poses of the four ships at 150 m to 6 km, the raster stage fitted to
  rrrender's counts): a VGA's row costs **476 cycles**, a middle byte 41, a
  polygon 5,000 and an object's set-up 18,800; the EGA path's row **621**
  (its three port writes) and its middle byte 57. The CGA core's row,
  writing COMPOSE in RAM, is 472 and its middle byte 28 (over three times
  as many). So the planar core's raster is the CGA one's within 4%, with no
  copy after it, and **Tier A's colour is 16** (the 4-colour fallback is
  not needed): a mean frame of 15.3 a second on the VGA, 14.1 on the EGA
  path (6.4).
- **On kern_mega** (6.3): `RRSV_PAGE` is `OSAPI_FSX_PAGE`, which the
  real-mode bracket's table keeps (SPEC.md 53.2.3), and the pages flip there
  and in a protected-mode bracket, where page 1 is the spine's window
  (`RRSV_SEGAT`). R3DP (11.5) patches its own cores' immediates, its call
  sites and its line walks' table through DS (11.3): in a real-mode bracket
  DS is CS's paragraph, in a protected-mode one the slot's data selector, a
  writable alias of its code. `RRP_NOW` is `FSXP_NOW` in either bracket, and
  `RRSV_LATCH`'s clock is the spine's own (`rr_clock`, the rate hook's
  periods and channel 0's count), which a real-mode bracket keeps.

### 8.4 The Hercules pages (VID and R3DH, a lone Hercules)

A Hercules has two 32KB pages, B000h and B800h, and **a lone one flips to
page 1** (SPEC.md 53.10: the kernel refuses it beside a colour card, whose
memory B800h is). On that machine the game draws the way VP does: **R3DH
(11.5) rasterises straight into the HIDDEN page and PRESENT is a flip** - no
COMPOSE pixels, no dirty list, no copy. On every other Hercules (one beside
a colour card: os8088_5150_both, a VGA with a Hercules beside it) the door
loads R3D and VID copies COMPOSE to the card, as before.

- **The door's choice is the kernel's answer.** `OSAPI_FSX_CAPS` sets
  `FSXC_PAGE1` (SPEC.md 53.10.2) for a Hercules whose page 1 `fsx_page` will
  grant; the door loads R3DH (`rr_r3id`) on that bit, R3D without it, and
  VID's `PICK` keeps the same bit (`vid_p1`) and presents by flipping on it.
  The module cache holds the build the door picked (7.4).
- **Page 1 is a segment of its own** (`RRSV_SEGAT`: B000h + 800h paragraphs,
  a sum in real mode, the spine's window under kern_mega's protected mode),
  so both pages have the same OFFSETS, 0..7FFFh, and the row arithmetic
  below needs no page in it. VID turns page 1's decode on (a flip to page 0,
  which is on the glass: the kernel writes 3BFh = 3) BEFORE it copies the
  cockpit there - the mode set clears page 0 alone and decodes page 1 not at
  all, so a copy before it goes nowhere - then copies all 32KB of page 0 to
  page 1 (eight 4KB pieces, a sound poll between).
- **The flip does not wait** (`RRP_NOW`): bit 7 of 3B8h is an address line,
  not a latched register, so the new page is scanned from the next
  character on. A flip in mid-refresh shows one tear line between two
  COMPLETE pictures for one 50 Hz frame; nothing is ever drawn on the page
  on the glass. The wait would buy only that line's place, at a spin of
  half a refresh on average (~48k cycles). Measured (6.5): of 30 pinned
  frame changes on MartyPC's lone Hercules, 16 were torn in one displayed
  frame (one tear line each) and the other 14 changed whole; no pixel of
  any sampled frame showed anything but the old picture or the new one.
- **R3DH's row step.** A screen row Y is at (Y & 3) x 2000h + (Y >> 2) x 90:
  a row down is a BANK, 2000h, except from bank 3, where it is 2000h -
  8000h + 90. With both pages at offsets 0..7FFFh, adding the bank to a
  bank-3 row is the one way to reach 8000h, so the SIGN says when to wrap:
  `add` then `jns`, a `sub` of 7FA6h on one row in four (`R3HSTEP`). The
  view's VY is 0 mod 4 (16; R3DH refuses another), so a view row's bank is
  its own y & 3 and the raster cores' even phase never wraps; the odd phase,
  the interlace's skip stub (11.3.1), the erase (`r3_fillbox`, a bank a row
  or two interlaced), the vertical line and the untested and unrolled line
  walks (whose rows are on the screen) take the sign test. A TESTED walk
  may run off the screen, where the sign means nothing, so it steps by the
  new row's bank out of a table (`R3YT`, `r3_hstdn` / `r3_hstup`): modular,
  true for any row. A walk's first byte and an unrolled walk's last are
  reckoned from the row (`r3_hrow`), not by a multiple of a stride.
- **The rest is VP's shape** (8.3): R3DH keeps its history by page
  (`rr3dp.inc`'s `r3_pbeg`, `r3_hswap`, `r3_pend`), erases exactly to the
  byte (the byte after the view's last is the cockpit's), keeps no list,
  and marks `RRD_DREW`; VID's HUD draws the hidden page BEFORE the flip
  with that page's caches (`vid_fhud`, 13.3); SHL and DBG draw on both pages
  (`RRG_VSEG1`); a flip refused - at the start or later - is ONE PAGE
  (`vid_single`), the view drawn on the glass. **EXIT puts page 0 back**
  (`vid_fexit`, VID's and VP's EXIT verb, reached while the bracket stands):
  the kernel restores the desktop's mode, not the page a package left
  selected (SPEC.md 53.10), and a lone Hercules that left on page 1 - one
  exit in two - came back to a desktop showing the game's last frame. The interlace (11.3.1) is the
  cores' skip as on 1bpp COMPOSE: an odd row is not drawn, an even box is
  erased on its even rows. Its code is patched in and out as everywhere
  (5.4: `r3_iltab`, the page builds' rows), each page's history carrying its
  own flag; VID's flip reads no list, so `RRDN_ILACE` (8.2) never reaches
  it, and a frame with every option off runs no instruction of either.
- **What it costs where it draws** (6.5): writing the card is dearer than
  writing COMPOSE in RAM - the erase +13-15k cycles a frame (to the byte,
  the wrap, the card's memory), the raster +2-6k, the lines +2k - against
  the copy (-52k to -59k) and the dirty list (-9k) it removes: -33k to -36k
  a frame at the mean.
- **Exact**: `tools/rrexact.py MACHINE hercpage` pins every scene of 11.3 on
  the lone Hercules and compares the hidden page's view rows, B000h's and
  B800h's alike, with `rrrender`'s `Frame.card()` - the 1bpp frame as the
  card holds it - byte for byte, interlaced scenes included, and fails if
  either page went undrawn.

## 9. The debug block, the taps and the mailbox

**80 bytes at offset `RR_DBG_OFF` (96) of the spine's segment**, right after
the header and the icon, so a host tool finds it through the package's
window with no symbol map.

| offset | field |
|---|---|
| 0 | db `'RRDB'` |
| 4 `RRDB_ABI`, 5 `RRDB_MODE`, 6 `RRDB_FLAGS`, 7 `RRDB_ERR` | db; flags are `RRDF_BRACKET` 1, `RRDF_DBG` 2, `RRDF_REC` 4, `RRDF_PM` 8, `RRDF_HOST` 16, `RRDF_RESUME` 32 (a return door's loads: 7.4); the error is the last `RRE_*` |
| 8 `RRDB_TICKS`, 12 `RRDB_FRAMES` | dd, since the bracket began |
| 16 `RRDB_SPINE` | dw the spine's data segment |
| 18 `RRDB_SEGS` | 5 x dw: STATE, SCENE, COMPOSE, TABLES, MODELS |
| 28 `RRDB_SLOTSEG` | `RR_NSLOT` (10) x dw: a slot's data segment, 0 when empty |
| 48 `RRDB_SLOTID` | 10 x db: its occupant's id |
| 58 `RRDB_FSXM` | db the mode, FFh outside the bracket |
| 59 `RRDB_CROSS`, 60 `RRDB_NTICK` | db: crossings and ticks of the last frame |
| 61 `RRDB_NMOD` | db rows of the module directory |
| 62 `RRMB_CMD`, 63 `RRMB_SEQ`, 64 `RRMB_ARG0`, 66 `RRMB_ARG1`, 68 `RRMB_RES0`, 70 `RRMB_RES1` | the mailbox |
| 72 `RRDB_TRACE` | dw |
| 74 `RRDB_INFO` | dw the offset in this segment of the INFO record (5.2) |
| 76 `RRDB_SRES` | dw the offset of `rr_sres`: `RR_NSLOT` x db, by slot, the module whose image it holds RESIDENT as its last EXIT left it, 0 none (7.4; `RR_ABI` 70 - it was `RRDB_CDIR`, the cache directory's) |
| 78 | 4 bytes spare (`RRDB_CTOP`, the cache rows' tops, until `RR_ABI` 70) |
| 82 `RRDB_MDIR` | dw the module directory's offset (7.1) |

(`RR_ABI` 17 renumbered everything from `RRDB_SLOTID` on for the ninth
slot and `RR_ABI` 39 for the tenth; `rrabi.inc` fails the assembly when the
arrays overlap the fields after them. Host tools read the offsets from
`rrabi.inc`, never a number.)

**The sound-due word** (`RR_SDUE_OFF` = `RR_DBG_OFF` + `RRDB_SIZE`, 180,
a dw right after the block): the rate periods the hook has counted that the
sound service point has not yet taken (section 14.2). The hook adds to it;
the service point zeroes it; a module reads it (`RR_SNDPOLL`) and never
writes it.

**Taps.** While slot X1 or X2 is occupied the loop calls their tap verb with
AL = `RRT_TICK_IN` 0, `RRT_TICK_OUT` 1, `RRT_STAGE` + i (2..) after the i'th
frame stage, `RRT_FRAME_END` 15, and AH = the stage just run, `slot << 4 |
verb`, after a stage (0 for the other taps). With both empty a tap is a test
and a not-taken branch.

**The clock.** While X1 is occupied the spine TIMES the loop for it. The rate
hook counts its periods into a word of its own, and `rr_clock` makes a 32-bit
count of PIT counts (838 ns; four 4.77 MHz cycles) out of that word and
channel 0, which the bracket's `FSXF_RATE` runs in mode 2 at `RR_RATE_DIV`:
`periods * 32768 + (32768 - count)`, read the way `apps/os88pit.inc` reads
its pair (the word before and after the latch, and the PIC's IRR for a reload
not yet counted). `os88pit.inc`'s `pit_now` itself is wrong inside an
`FSXF_RATE` bracket (its own header says so). X1's tap verb then receives,
besides AX and DX, **SI = the low and DI = the high word of the counts since
the previous X1 tap RETURNED, less the sound service's**, and **CX = the
sound service's counts** in that interval (`rr_sndpt` is timed around its
call). So the debugger's own time is in no stage: the spine adds it to
`RRI_TDBG`. A tap's interval is the stage it follows (`RRT_STAGE` + i), the
simulation tick (`RRT_TICK_OUT`), or the spine: the mailbox, the requests,
the wait for a rate period and the key sample (`RRT_TICK_IN`,
`RRT_FRAME_END`). The interval before X1's first tap is meaningless.
With X1 empty none of this runs. With it home, the two reads around a tap are
in `RRI_TDBG` with the rest of DBG's cost, and one of the two around a sound
service is in `SND`'s figure.

**The mailbox.** The host writes the arguments, then a non-zero `RRMB_CMD`.
The guest runs it at the frame's end, writes the results, zeroes `RRMB_CMD`
and increments `RRMB_SEQ`; the host waits for `RRMB_SEQ` to change, on the
guest's tick counter. It answers inside the bracket only. Commands below
`RRMB_DBG0` (16) are the spine's: `RRMB_PING` 1 (RES0 = ARG0 + 1, RES1 =
ticks), `RRMB_QUIT` 2, `RRMB_LOAD` 3 (ARG0 = a module id; RES0 = 0 or an
`RRE_*`), `RRMB_UNLOAD` 4 (ARG0 = a slot; slot X1 is unloaded as F10 does,
the video set afresh), `RRMB_MODE` 5, `RRMB_HOST` 6 (ARG0
= 1: the host drives the simulation - `RRDF_HOST` is set and the loop runs no
tick off the clock; 0: the clock again) and `RRMB_STEP` 7 (ARG0 = an input
word, ARG1 = n: n ticks with that input, now; RES1 = ticks) and `RRMB_OPT` 8
(ARG0 = an option, ARG1 = its value: `RRSV_OPTSET`'s change, not marked for
the file - **a host never pokes the options record**, whose modules would
not hear of it, 5.4) and `RRMB_EVICT` 9 (ARG0 = a module id: a KEEP
module's RESIDENT image forgotten, a test's way to a miss - RES0 = 0, or
`RRE_NOMOD` when it is not a KEEP module resident in its slot; the module
cache's eviction until `RR_ABI` 70). `RRMB_LOAD` and `RRMB_MODE` answer
`RRE_AGAIN` (13) when the load went by the return door (7.4): the bracket
then leaves and comes back. The rest are
DBG's to answer at its own tap (section 16.3); with X1 empty they answer
`RRMB_NONE` (FFFFh).

`tools/rrprobe.py` is the host side: `Probe(m).block()`, `.text()`,
`.wait_ticks(n)`, `.command("ping", 41)`, `.cache()` and `.cache_text()`
(the directory, which slot holds which module resident, and the counters -
the names are the module cache's, gone at `RR_ABI` 70), `.mode("SYSTEM")` (through the
return door when there is one), and the same from a shell.

## 10. Building

`make regulus` assembles the spine and each module separately, runs
`tools/rrbudget.py`, and stitches `build/regulus.o88` with
`tools/os88pkg.py --part`, compressed. `make regulusdisk` puts it on a disk
of its own in the four geometries (`build/regulus{,720,120,360}.img`). The
package is on demand: it is not in `all` and on no shipped disk.

## 11. SCENE and the renderer (R3D)

### 11.1 The packet (`RRSC_*`, at offset 0 of SCENE)

`tools/rrrender.py`'s scene dict as bytes. `rrrender.pack_scene` and
`unpack_scene` read the layout out of `rrabi.inc`, so it is written once.
View space: x right, y down, z forward; lengths in half-metres, unit vectors
in s2.14; an ink is `material * 8 + shade` (`tools/rrtables.py`).

| offset | field |
|---|---|
| 0 `RRSC_FLAGS` | db `RRSF_EXT` 1: a producer owns the packet; `RRSF_ILACE` 2: the backdrop INTERLACED (11.3.1); `RRSF_NAVX` 4: the NAV extension (17.9); `RRSF_FIELD` 8: DEBRIS FIELDS at `RRSC_FIELD` (12.10.7, `RR_ABI` 16); `RRSF_FACET` 16 (5.3); `RRSF_BDKEEP` 32 and `RRSF_DUSTX` 64 (11.3.5, `RR_ABI` 42) |
| 1 `RRSC_NOBJ` | db objects, 0..`RRSC_MAXOBJ` (2) |
| 2 `RRSC_SEQ` | dw the producer bumps it with every packet it writes |
| 4 `RRSC_DRAWN` | dw R3D writes the `RRSC_SEQ` it drew |
| 6 `RRSC_LIGHT` | 3 x dw, s2.14, toward the light |
| 12 `RRSC_OBJ` | 2 x `RRSO_SIZE` (28): db `RRSO_MODEL` (`RRMDL_*`; any other value holds the place and is not drawn), db `RRSO_LEVEL` (0 near, 1 mid, 2 far), 3 x dw `RRSO_CENTRE`, 9 x dw `RRSO_BASIS` (the model's X axis x, y, z in view space, then Y, then Z), dw `RRSO_RANGE` (u16) |
| 68 `RRSC_BD` | the backdrop, `RRSB_SIZE` (68): db `RRSB_KIND` (`RRBD_NONE`, `_SUN`, `_PLANET`, `_NEBULA`), db `RRSB_NBLOB`, db `RRSB_NIGHTX`/`NIGHTY` (a planet's night side: its DIRECTION on the screen, away from the light, s.7), db `RRSB_NIGHTINK`, then 6 blobs of `RRSD_SIZE` (10): 3 x dw direction, dw radius (tangent 4.12), db ink |
| 136 `RRSC_NDUST`, 137 `RRSC_NLINE` | db counts: the dust the producer wants (0..32), the lines |
| 138 `RRSC_DUST` | 32 x (dw x, dw y, db layer, db 0): the dust's STATE, R3D's to advance - x, y in 1/64 view pixel from the view's centre, layer 0..7 far to near |
| 330 `RRSC_LINE` | 8 x (dw x0, y0, x1, y1 view pixels, db ink, db 0) |
| 410 `RRSC_MOVE` | dw half-metres flown forward since the producer's previous packet (negative: backward) |
| 412 `RRSC_YAW`, 414 `RRSC_PITCH`, 416 `RRSC_ROLL` | dw turned since then, 1/65536 turn: nose right, nose up, right wing down (R3D clamps each to +-2048) |
| 418 `RRSC_DSEED` | dw the dust's cosmetic generator, R3D's to keep; 0 = scatter the field afresh |

`RRSC_SIZE` is 420 of SCENE's 2KB: what R3D copies. **The extension**
(`RR_ABI` 7) follows it, so nothing above moves; FLT writes it (12.4) and
R3D draws it (11.3.2):

| offset | field |
|---|---|
| 420 `RRSC_FLASH` | db x 2, by object: frames left to draw the object in its FLASH ink (a hit on it, `FL_FLASHN` = 2 frames); 0 = lit as usual. The renderer's half is an ink swap, never a second draw |
| 422 `RRSC_NMARK` | db marks, 0..4 |
| 424 `RRSC_MARK` | 4 x `RRSM_SIZE` (10): dw `RRSM_X0`, `Y0` (the head), dw `X1`, `Y1` (a missile's tail two ticks back; a flare's point again), view pixels; db `RRSM_KIND` (`RRMK_MSL` 1, `RRMK_FLARE` 2, `RRMK_ENEMY` 80h), db `RRSM_INK` |
| 464 `RRSC_NFIELD` | db debris fields, 0..`RRSC_MAXFIELD` (2); read only under `RRSF_FIELD` (`RR_ABI` 16) |
| 466 `RRSC_FIELD` | 2 x `RRSFD_SIZE` (14; 12 at `RR_ABI` 16): dw `RRSFD_CX`, `CY` (its centre, view pixels, signed: off the view is fine), db `RRSFD_RX`, `RY` (its radii, pixels, <= 127), dw `RRSFD_SEED` (the run of points and the mirror), db `RRSFD_N` (points, 0..`RRSFD_MAXN` 16), db `RRSFD_TICK` (the tick's low byte: the shards' and plates' tumble), db x 2 `RRSFD_INK` (ink0: the dots and the plates' bodies; ink1: the shards and the plates' top rows), db `RRSFD_HOT` (the embers' ink, `RRSFD_COLD` 0FFh none; `RR_ABI` 18), db `RRSFD_ROLL` (the view's roll, 0..255 a turn: where the world's up is on the view at the field, in its own frame; the pad byte until `RR_ABI` 19) - 12.10.7 |

`RRSC_XEND` is 502 (494 until `RR_ABI` 42 put `RRSC_DUSTX` at 494, 11.3.5; 490 at `RR_ABI` 16, 464 before; `rrrender.pack_scene` writes
up to it: the scene dict's `flash`, `marks`, `seq` and `fields`). The models R3D carries are
`RRMDL_FIGHTER` 0, `GUNSHIP` 1, `RAIDER` 2, `STATION` 3.

### 11.2 Who writes it

- **With `RRSF_EXT` clear** nobody has claimed the packet, and R3D's draw
  verb writes it itself from the tick counter before drawing it (the
  DEMO: a model turning on two axes, its range sweeping 150 m to 2.5 km and
  back, the model changing every 512 ticks).
- **With `RRSF_EXT` set** (FLT, or a host through the debugger) R3D draws the
  packet when `RRSC_SEQ` differs from `RRSC_DRAWN`, and otherwise writes an
  empty dirty list and draws nothing: COMPOSE then stands still, which is how
  a host pins a pose and reads COMPOSE back.

### 11.3 What R3D guarantees

- For the same packet, COMPOSE's pixels and its dirty list are
  **byte-identical** to `rrrender.render(scene, adapter, prev)` on the
  1bpp (Hercules) and 2bpp (CGA) formats. On the planar format the VIEW of
  the page R3D drew - four planes, 32 bytes a row, at `RRG_VXB` of each of
  the view's rows - is byte-identical to `rrrender.planes(render(...))`
  (there is no list: 8.3).
- For a drawn packet R3D first ADVANCES its dust in place
  (`rrrender.advance`: the forward push, the roll, the turn, respawns from
  `RRSC_DSEED`, all integer and R3D's exactly) and writes the new dust and
  seed back into SCENE; `render` is given the advanced packet. A host that
  pins a packet gets the advanced dust back in it. The forward push is
  SHIFTS, not a multiply a particle (`rrrender.dust_shift`: x SAR a, plus
  that SAR 1, by layer, from the top three bits of |move| * LAYK - within
  20% of x * move * LAYK / 65536).
- **Flying BACKWARD the dust is forward's mirror** (2026-12-06; the owner:
  *"when backing up, the dust clusters in the center far away, instead of
  disappearing and spawning new dust from the sides"*). Forward, a particle
  is born anywhere and pushed out at its layer's rate k, which keeps the
  field EVEN; backward it was pulled in at k and reborn anywhere, so it
  piled up at the centre (31% of the particles inside a tenth of the
  half-view backing up at `move` -60 on CGA, against 1.7% flying forward,
  `rrrender.advance` on the host). Now, while `move` < 0, a particle in
  the view steps the generator once and is RETIRED when the result is under
  its layer's `dust_retire` threshold - `2^(17 - a)` (x 1.5 when b) of
  65536, twice its pull, the rate that keeps an inward flow even - or when
  it reaches the centre's box (`DUST_CEN`, as before); it comes back at an
  EDGE: `r2` bit 7 picks top/bottom (y in from the edge by `r1 & 63`) or
  left/right (x by `r2 & 63`), bit 6 the far side - half on each pair, the
  flux an even field has through a rectangle's sides. 0.2-1.0% inside a
  tenth then, and no packet retires more than a few: a speed taken through
  0 and back pops nothing at once. Forward and stopped run no byte of it
  (the patched jump over `.conv`; the thresholds are made with the shift
  table, and only backward); the dust step is 17.9k forward and 14.4k
  stopped before and after on all three adapters, and backward 17.5k ->
  22.0k (mean; worst 25.5k), the generator stepped inline a particle (~150
  cycles) and the edge respawns. The dust's generator is R3D's cosmetic
  `RRSC_DSEED`, never the simulation's: `RR_SIMVER` and the recordings do
  not move. `rrexact dust`: nineteen backward scenes (scattered, then
  packets at -80, -255, -20, with a yaw, a pitch, a roll, through 0 and
  back, and a turn carrying particles out) ALL OK on all four paths. The bad scene (6.5's fight, areas EMPTY and PLANET, 120 frames) is unchanged: CGA 326k / 379k mean before and after, Hercules 366k / 427k, VGA 296k / 340k. +173 bytes of image in each R3D build (the backward test and the edge respawn, the thresholds' loop), +16 of bss (`r3_dret`).
- Every drawn item has an ANALYTIC dirty box, known before its first span:
  a mesh the bounding box of ALL its projected vertices widened by
  `rrrender.BOX_MARGIN` (3) pixels (`rrrender.mesh_box`); a disc its centre
  +- its radii (a sun's twice that, for the flare), widened across by
  `rrrender.DISC_MARGIN` (2).
- **A disc is a polygon** (`rrrender.disc_verts`): a regular N-gon, N 8, 12
  or 16 by its radius in rows (`rrtables.DISC_N`), its vertices a quarter
  turn of `MUL`s (`DISC_SIN8`) mirrored, drawn by the mesh's `polygon()` -
  so R3D draws it with the mesh's cores, a face's speed (a disc row through
  the old span path was ~2,500 cycles, 6.5). Radii are capped at
  `DISC_RMAX` (127) pixels and rows. A planet is HALF LIT
  (`rrrender.draw_planet`): the N-gon cut by a straight terminator through
  its centre at right angles to the night direction - two polygons, the lit
  half and the night half, every pixel drawn once. **A planet's N-gon is
  TURNED to its light** (`rrrender.planet_turn`, `planet_quarter`,
  `planet_SC`; R3D's `r3_pverts`): the light's angle `a =
  rrtables.disc_ang(nx, ny)` (0..255 a turn: the smaller of |nx|, |ny|
  over the larger, << 6 and ROUNDED, one `DIV`, `DISC_ATAN`, then the
  octant), and `(a N) >> 4 = 16 k_s + d` - vertex k_s points at the light
  and every vertex sits at 2 pi (k + d/16) / N, a sixteenth of a vertex's
  step (2.8 degrees at N 8, 1.9 at 12, 1.4 at 16). It was the light SNAPPED
  to the untouched N-gon's nearest vertex until the owner rolled past a
  non-full planet: the terminator stood still and then jumped 45 / 30 /
  22.5 degrees while stations and nebulae turned smoothly. Rolling at 2.5
  degrees a frame the terminator now steps at most 2.8 / 3.8 / 2.8 degrees
  a frame (N 8 / 12 / 16; `disc_ang`'s q floored instead of rounded, the s.7
  vector's own jitter and the floor together made it 5.6). Turned, the
  N-gon has no mirror, only its quarter turn: a quarter of products `A =
  (SINQ[j] rx) >> 4, B = (SINQ[NQ/4 - j] ry) >> 4, C` and `D` likewise with
  rx and ry swapped, j = 16 i + d (`DISC_SINQ`, `rr_dsinq8/12/16`; `DISC_SIN8`
  is every 16th entry, so d = 0 is `disc_verts` exactly), vertex k of
  quadrant u = k / (N/4) at (A, B), (C, -D), (-A, -B), (-C, D) - four MULs a
  quarter vertex, two when rx = ry. The angle is made again only when the
  night word moves and the quarter only when rx, ry or d moves: a planet AT
  REST costs ~2k cycles a frame LESS than the old nearest-vertex search
  (its 2 (N/4 + 1) MULs a frame are gone), a ROLLING one +3.2k (CGA), +6.7k
  (Hercules), +3.5k (VGA) a frame, medians, the quarter's MULs and a
  turned outline's edges - one draw, no second pass. +693 bytes an R3D
  build, 359 of them the tables (`DISC_SINQ`'s three, `DISC_ATAN`); N 8's
  table is every other entry of N 16's, 66 bytes a stride would save. Each is clamped to the
  view and held in card bytes, in a SLOT: the backdrop, objects 0 and 1
  (packet order). A line's are its PIECES (`rrrender.line_pieces`): its walk
  cut every K = max(16, ceil(n / 8)) steps, each piece the box of its two
  boundary points - a diagonal's box is mostly black, and a shot's moves,
  so a box and its union with last frame's copied several times the bytes
  the line touches. A walk that may leave the view records its boundary
  points as it goes; a line WHOLLY IN THE VIEW (both ends: the walk is
  monotone between them) whose plot is an OR - a lit dot in COMPOSE - or
  a VGA's latch write is walked UNROLLED (R3UX, R3UY: every pixel of a
  byte its own step with its mask an immediate, no test and no count a
  step; x major forward a byte at a time to the end's byte and backward
  from the end to it - Bresenham run backward from the end with err'' =
  e0 - dmaj is exact - y major a column a block) and its boundary points
  are RECKONED (`r3_lapc`: the minor coordinate at step i gains
  floor((i dmin + dmaj - 1 - e0) / dmaj), carried from piece to piece by a
  remainder, one MUL and one DIV a line). Each frame
  blacks out last frame's boxes, pieces and dust bytes (whole words and
  whole bytes: once the erase is done every byte of COMPOSE is black, so
  more is harmless - but R3DP, whose rows are the CARD's, blacks a box to
  the byte: the byte after the view's last is the cockpit's, and a word
  there was a notch in the panel beside a ship leaving the view); the list is `rrrender.dirty_list` - slot by slot, this
  frame's box and last frame's, their union when both exist and touch,
  else both - then `line_dirty` in RRD_LRECT - line by line, this frame's
  pieces, then last frame's but one equal to this frame's at its place,
  and none inside a slot's rectangle - then this frame's dust bytes and
  last frame's.
- The draw order is COMBAT-PLAN 4.10's: dust (a particle inside the
  backdrop's or an object's box is not plotted), the backdrop, the objects
  far to near, the lines. Dust and lines are drawn in the ink's DOT colour
  (`rrtables.DOT_*`).
- The view R3D draws is the `tools/rrtables.py` geometry row of the
  format, and it refuses to draw (no list written) when the geometry
  record's view or stride differ from that row. **VID's `RRG_FX`/`RRG_FY` are
  not used**: the tables' `fx16`/`fy16` are the focal lengths (D3 tunes them
  there).
- **R3D writes its own code.** A face's four ink pattern bytes and the view
  width and stride are patched into the raster cores' immediates through
  DS (and, in R3DP at the mode set, which card's line walks it takes)
  (a table operand instead costs about 15% of the row loop). That is
  correct wherever DS addresses the bytes CS runs - every real-mode
  bracket, which 6.3 asks for - and is the one thing R3D needs of a
  protected-mode bracket beyond the rest of the spine: a DS that is a
  writable alias of its code.

### 11.3.1 Interlaced backdrops (`RRSF_ILACE`)

The owner's graphics option (5.3, `RRO_ILACE`; F1 in flight, 15.7): with
`RRSF_ILACE` in the packet the backdrop's DISCS - a sun's, a planet's two
halves, every nebula blob - are drawn on the EVEN view rows only
(`rrrender.draw_backdrop(..., lace)`: a span on an odd row is not written).
What it saves is real in all three stages:

- **Raster: half the rows.** One on, one off on every format, because that
  is what the cores make free. The 1bpp and 2bpp cores are two rows already
  (row & 1, 6.4): while the backdrop is drawn (`r3_lace`, round
  `r3_bddraw` in `r3_bddrawil`) each core's PHASE-1 entry - its first three bytes, kept in
  `r3_lsv` - is a `JMP` to a skip stub (`.k1`) that steps both edges a row
  and the row offset a stride and goes to phase 0: an odd row costs some 60
  cycles where a drawn one is ~430, and the meshes after it run the cores
  untouched. The planar cores are one row, ending in the `jne .p` back to
  itself that it always had (an EGA's long row: `je` / `jmp .p`); `r3_lace`
  re-aims that jump (`.pj`) at the skip (`.k`, just past the row) and an
  odd row's entry in `r3_cvtt` there too, for the card's two cores, and
  puts both back after the discs - a row with no interlaced backdrop pays
  nothing (it was 13 cycles when the row ended in a jump of its own to be
  re-aimed: 5.4). Two on,
  two off was not taken: every ink's pattern repeats every two rows (6.4),
  so on Hercules it would keep the dither and lose the saving's shape for
  nothing, and on the CGA its even rows are ONE bank (below).
- **Erase: only the rows drawn.** The backdrop's box (slot 0) carries the
  flag into the history (`r3_cur`/`r3_prv` + `R3_IL`; where a page is drawn
  - planar, and R3DH on a lone Hercules - each page's set, 8.3 and 8.4), and
  the erase blacks a box drawn interlaced on its
  even rows (`r3_fillil`: the box from its first even row, its even rows'
  count, through `r3_fillbox` with a row step of two strides, `r3_fst`; a
  box drawn whole takes `r3_fillbox` as it always did, no test inside it). A box drawn whole is erased whole, so
  a toggle between two frames is exact with no full redraw: each box is
  erased as it was drawn.
- **Present: only the rows drawn** (8.2): the list's rectangle for slot 0 is
  interlaced when this frame's box and last frame's both were (a union of
  one of each is copied whole), as `rrrender.lace_box` lists it: its first
  even row and the count, after every other rectangle.

**None of it is in a frame that has no interlaced backdrop** (5.4). The
flag byte, its tests and the interlaced list are the INTERLACE-AWARE code,
reached only through `r3_iltab`'s patches: `r3_draw`'s compare of the
packet's flags fails for a packet with `RRSF_ILACE` and `r3_ilframe`
patches them in (the erase's `r3_fillbd` and `r3_inprvil`, the raster's
`r3_bddrawil`, the list's `r3_pairil` and `r3_pairend`, `r3_lput`'s count
from `r3_nfull`, the histories a word longer); while aware every frame
comes through `r3_ilframe`, which notes whether this frame's box is
interlaced (`r3_ilc`; `r3_bddrawil` gives it to slot 0) and, once no packet
asks and no history - EITHER PAGE's, where a page is drawn (`R3_PG`: R3DP
and R3DH; the parked set, `r3_kprv`, counts) - holds an interlaced box,
patches them out again. A page build's table has `r3_hswap`'s count where
a COMPOSE build's has the list's rows: the two sets trade their flag bytes
only while aware, and when the patches go out both flags are 0, so no
parked box is ever erased as the other kind. `r3_setgeom`, which empties the histories, patches
them out too. A list that ends in interlaced rectangles says so in its
count (`RRDN_ILACE`, 8.2), which is how VID's whole pass never looks for
one.

**A sun is the exception**: its disc is interlaced but its FLARE (two lines)
is drawn whole, through every row, so its box is erased and listed whole -
the saving there is the disc's raster alone, which is small.

**What overlaps the backdrop is unaffected.** The ship, the lines and the
dust are drawn after it on every row and erased by their own boxes, pieces
and bytes; a line's piece inside an interlaced box is not taken as covered
by it, neither at the erase (`r3_inprv`) nor in the list (`r3_lput`,
`rrrender.render`'s `ldirty`). Once the erase is done every byte of COMPOSE
is still black (the backdrop never wrote an odd row), so 11.3's whole-word
erase stays harmless.

Pinned by `tools/rrexact.py`'s 21 `IL` scenes on all three formats and on
the Hercules page (`hercpage`: both pages' views, 8.4) (the
planet under each ship, lines through it, the view's four edges, the big
planet, the nebula with and without a ship, the sun, the areas, the flag
toggled frame to frame and the backdrop gone) - on 1bpp and 2bpp the glass
too, VID's interlaced copy included - and by `rrrender --selfcheck` (8: the
interlaced disc is the whole disc's even rows, its listed box holds every
pixel, a sun's flare and box whole). The cost in code: R3D +687 bytes on
1bpp and 2bpp and +472 on planar over the tree before the options
(the cores' stubs, `r3_lace`, `r3_fillil`, the interlace-aware list beside
the plain one, `r3_iltab` and its patcher); VID +215 (the interlaced pass
and its two row loops, the row table's for a card neither interleave
describes, `vid_over`). With every option off a frame pays nothing for
them (5.4, 6.5).

**VID was at 75.9% of its slot** with this (12,431 of 16,384 bytes; it was
74.5%), **and at 82.6% with a lone Hercules's pages** (8.4: 13,531 bytes - the
flip, the 32KB page copy, a second page's instrument caches, 512 bytes of
bss, and rrvidhud.inc's two-page code, which VP shares): over the 75% line
where section 2 says a module is split. **It is split now** (13: VIDH and
VIDC, the W2 split's shape), each build with one format's art and code.

### 11.3.2 The hit flash and the marks (the extension, `RR_ABI` 7)

The owner's two (COMBAT-PLAN Wave 7): *a hit flashes the enemy at next to
no cost*, and missiles and flares *drawn simply*. `tools/rrrender.py` is
the rule (`draw_mesh(..., flash)`, `MARK_SHAPES`, `mark_shape`,
`mark_box`, `draw_mark`), and `tools/rrexact.py`'s 13 `FX` scenes pin both
on all four paths (`MACHINE ADAPTER fx` runs them alone).

- **The flash is an ink swap at draw time.** An object whose `RRSC_FLASH`
  byte is not 0 has EVERY visible face drawn in `FLASH_INK` - hull, shade
  7: solid white on all three formats - the same polygons, the same
  order, the same rows; never a second draw. R3D does it by patching the
  two instructions that make a face's ink (`mov ah, [rr_shade + bx]`, `mov
  al, [si]`, at `..@r3_fka` and `..@r3_fkb`) into `mov ah, 7` / NOPs and
  `mov al, 0` for that object (`r3_drawfx`) and back after it (the bytes as
  assembled kept at INIT, `r3_fsv`). A flashing face is CHEAPER than a lit
  one: two immediates for two loads, and one ink, so the cores' patterns
  are patched once an object instead of once an ink.
- **A mark is a few pixels in its ink's DOT colour**, after the lines, by
  shape - yours a 2 x 2 block from the head, the enemy's a three-pixel bar
  with a dot under its middle, so the two read apart on Hercules where both
  inks are lit; a missile adds two tail dots toward its tail point (the
  delta clamped to 4 pixels each way, at half and whole); a flare TWINKLES
  between `+` and `x` by `((RRSC_SEQ >> 1) + its index) & 1`. R3D draws a
  mark's spans with the format's line span (`R3_LSPAN`: COMPOSE's, the
  card's, the planar latch path), clamped to the view.
- **A mark is a line's PIECE.** Its pixels' box (px_box-clamped; none off
  the view) is the one piece of the line slot after the lines' (`r3_nln`,
  counted on: twelve slots, `R3_NLE`), so last frame's marks are erased,
  listed and kept per page exactly as lines' pieces are, by the code that
  always ran - no mark-specific erase, list or page history. The lines'
  piece list grew to 136 (`RRD_MAXLRECT`, 8.2: 8 x 8 + 4 a frame, two
  frames).
- **None of it runs in a frame that has neither** (the same discipline as
  5.4's, though neither is an option). `r3_draw` makes ONE test a frame -
  `mov ax, [es:RRSC_FLASH]` / `or ax, [es:RRSC_NMARK]` / `jnz`, the
  extension's two flash bytes and its count in two words - and only a
  frame with a flash or a mark goes to `r3_xtra`, which copies them and
  patches two CALLs: the mesh loop's (`..@r3_mcall`) to `r3_drawfx` when an
  object flashes, the lines' (`..@r3_lcall`) to `r3_lndrawx`, which every
  frame reaches after the meshes, puts both back and draws the marks.
  Measured with the bench (6.5).
- With R3D drawing them, `FL_MKLINES` is 0 in `rrflt.asm` (12.4): a missile
  is a mark alone and a flare no longer a three-pixel bar (`rrsim.py
  frame_publish(..., mklines=False)` is the packet FLT writes now).

### 11.3.3 True perspective: the ring flown through (`RRSOL_PERSP`, `RR_ABI` 35)

The owner's (2026-12-07): *the lanegate cannot be flown through cleanly*.
Every other model is drawn by WEAK perspective - its centre projected, its
vertices placed round it at the size curve's scale for its range - and
that rule has three ways to fail a model the eye flies INTO, all three
seen at the gate: the size curve's ceiling at `R_BUMP` (150 m) froze its
drawn size, so the ring stopped growing and slid away to the side as if
pushed back; the centre's test (`Z_MIN`, `project_centre`) dropped the
WHOLE model the moment its centre passed the eye, with half the frame
still ahead - the pop; and inside `DOCK_HU` NAV made it LARGE (17.9), and
with an enemy present FLT clamped its range to `R_FIGHT`. The sim was
never the obstacle: `ring_bump` (12.11) already lets a ship through the
aperture without a bump, so `RR_SIMVER` stands.

**`RRSOL_PERSP`** (40h in `RRSO_LEVEL`, WITHOUT `RRSOL_BIG`; read in every
packet, not under `RRSF_NAVX`) draws an object in TRUE perspective, every
vertex placed and projected on its own. `tools/rrrender.py` is the rule
(`persp_transform`, `persp_poly`, `draw_mesh`), R3D's `rr3dpp.inc` its
word-for-word copy on all four builds. Units are 1/64 lattice, so a ring
2 km off and one about the eye both fit a word:

- **kk** = max(`PERSP_K`, (S r) >> 13), S the range table's (11.3): the
  size curve's own hu a lattice unit x 64 at the centre, until that falls
  under `PERSP_K` = 1129 (300/17 hu a lattice unit, x 64 - the scale at
  which `prop_bump` makes every model meet the ceiling, 12.11) near 1 km,
  and `PERSP_K` inside it. So the ring is drawn at its TRUE size as the sim
  flies through it, and where the rule hands over nothing jumps: kk steps
  no more than the range table's own steps (`rrrender --selfcheck` 4c).
- **The centre** cl = IDIV(c << 12, kk) a component; culled when |c| >=
  4 kk, so |cl| < 16384 and every place below is a word (the selfcheck
  proves no ring nearer than `RING_PERSP` is culled so).
- **A vertex's place** V = cl + (sum_i v_i (B[i] SAR 6)) SAR 2, by the
  multiples tables `r3_mult` makes (x into `r3_mx*`, y `r3_my*`, z
  `r3_zt*`, which `r3_drawobj` rebuilds after); its OUT mask the planes it
  fails - the NEAR plane z >= `PERSP_ZN` (16, about 4 hu) and the view's
  four sides with a pixel's margin, TX z >= |x << 12| and TY z >= |y <<
  12|, TX = ((w8 + 16) << 12) DIV fx16 (TY likewise) - and the object
  culled only when ONE plane fails EVERY vertex: while any part of it is
  ahead and in view, it is drawn.
- **The eye's line** zt[i] = (B[i] . cl) >> 18, 1/4 lattice, in 32 bits:
  a face is visible when cn . zt + 4 (cn . v0) < 0 (v0 its first corner -
  the line to the FACE, not to the centre), and the hull order's plane
  bits read zt against the model's split planes as they read the view's
  axis for any other model. That is right only because a PERSP model's
  split planes pass through its origin: the selfcheck proves every hull of
  `PERSP_MODELS` (the lanegate) on one side of every plane.
- **A face** with no corner out is its corners' projections; with every
  corner past ONE plane it is not drawn; else its places are clipped, in
  the planes' order, by each plane SOME corner fails - the rest cannot cut
  it, and skipping them is most of a face's cost - (Sutherland-Hodgman; a
  cut at t = (|a| << 14) DIV (|a| + |b|), both shifted until the sum is
  under 32768, each component P + ((Q - P) t) >> 14) and projected.
- **A projection** is vx16 = IDIV(x fx16, z), ONE IMUL and one IDIV an
  axis, CLAMPED to +-(w8 + 16), the side plane's own extent: a cut point
  can lie a unit outside its plane, and near the near plane a unit is
  pixels; a vertex inside every plane is never moved, and no quotient
  leaves a word (asserted). vy16 likewise; row = ((vy16 + 8) SAR 4) + h/2.
  Then every edge is cut in n = (|dx16| >> 11) + 1 pieces, so each is an
  `edge_slope` operand (|dx16| < 4096), and the polygon goes to the mesh
  rasteriser as any face does (`r3_ppoly` -> `r3_poly`, through a vertex
  buffer of its own).
- **Its box** is the vertices' (`mesh_box`, `mesh_noclamp`) when none is
  out; with one out it is the WHOLE view. Every PERSP face is drawn by the
  CLAMP-FREE core, on every build (the by-x tables' margins, 11.3.3.2).
- **One PERSP object a frame** (`rrrender._render`; R3D's state for it is
  module-wide, not the object record's): a second after one drawn is not
  drawn.

R3D reaches it through three patched sites, so a frame with no PERSP
object runs none of it: `r3_xform` tests the level byte (one compare) and
jumps to `r3_pxf`; `r3_drawobj` tests the record's `O_PP` and goes to
`r3_pdraw`, which patches the face test (`..@r3_fvis` -> `r3_pvis`), the
hull order (`..@r3_ford` -> `r3_pord`) and the polygon's CALL (`..@r3_pcl`
-> `r3_ppoly`), draws, and puts all three back. The ordinary path gained
two CALLs (`r3_rix`, the range's index, and `r3_xlo`, the light's, both
factored out for the PERSP path to share) and the two compares: rrbench
scenes C and D, which hold no ring, stayed within +-3k cycles a frame on
all three adapters (C 421/356/298k, D 437/380/369k, Hercules/CGA/VGA, from
423/358/301k and 437/380/370k).

**Who sets it**: FLT, for the local object when its `lbump` is a RING
(`LB_RING`, the lanegate) nearer than `RING_PERSP` (4096 hu; `rrsim
frame_objects`, `fl_alocal`) - and then at its TRUE range whatever the
fight (no `R_FIGHT` clamp). Farther, the weak path draws it within a pixel,
and stays the cheaper one. NAV never makes a ring LARGE (`big_level`,
`nv_big`).

**Cost** (symbol spans, each raster core alike): `rr3dpp.inc` 1,721 bytes
(`r3_pxf` 570, `r3_ppoly` 458, `r3_pvis` 152, `r3_pcut` 122, `r3_pdraw`
86, `r3_pord` 85, `r3_pproj` 57, `r3_pfv` 57, the offset table 48,
`r3_pside` 40, the rest 46), `r3_rix` 45 and `r3_xlo` 78 moved out of
`r3_xform` (913 -> 826) and `r3_drawobj`'s door 9: +1,769 bytes an image
(+1,766 on R3DK), and 558 bytes of bss (the vertices' places and masks, two
clip buffers, the pieces' 48-point buffer); FLT's `fl_alocal` +17, NAV's
`nv_big` +7.

**What a gate frame costs** (CGA, MartyPC, `regulusprops`' flight, the
whole frame between two mailbox stops, PERSP against the same tree with
FLT's flag off): 300 to 1000 hu ahead 724k to 980k cycles a frame where
the frozen weak ring cost 310k; inside 300 hu 505k to 687k; behind, 202k
against 152k. A profile of the dearest band (CS:IP every 1,013 cycles,
47 frames) puts some 60% in the raster cores, the whole-view erase and
the page's copy - a ring that FILLS the view costs what a view-filling
mesh costs - and about a quarter in this section's arithmetic (clip,
project, the face test). Skipping the planes no corner fails took 10 to
25% off, the single-IDIV projection 2 to 3% more. Some 5 frames a second
on a 4.77 MHz XT for the second or two of a passage; measured, not yet
judged. The derived layout (`RR_ABI` 34, 2) took it with no edit:
slot W2 34KB, and the cache's rows re-derived from 40 + 20 to 26 + 36KB
(7.4), 2KB more of the launch claim.

Proved by `rrexact` (its `props` group's 25 `PR persp` scenes - three
passages from 3 km to behind the eye, beside a ship, a flash, two PERSP
objects, one beside the view - exact on all four cores, the glass too),
`rrrender --selfcheck` 4c (884 passages on every adapter: every word, every
edge operand, every row inside the view's margin, the spans in the box)
and `regulusprops` (the guest's packet carries `RRSOL_PERSP` on every gate
frame under `RING_PERSP`, at its true range, never LARGE; six passage
frames of each gate replayed exact).

#### 11.3.3.1 The gate frame's waste (2026-12-07)

A gate frame was profiled (`RRNAVPLAN=props rrbench nav`, frames 560 and
577 of the passage single-stepped, by linear address, by routine). Frame
577 on CGA, 1,065k cycles: the span cores 31%, the erase 6.5%, VID's copy
of COMPOSE 15.5%, this section's arithmetic (clip, project, face test,
edge set-up) 34%, the rest 13%; Hercules 1,265k: 45%, 13.5%, -, 30%; VGA
875k: 38%, 4.9%, -, 41%. The cores cost about 600 cycles a face-row over
540-880 rows whose spans average 3-9 bytes. SPAN COHERENCE (drawing only a
face's change from the frame its page last held) was weighed and NOT built:
on the host, 0-9% of a face's rows are unchanged even at the bench's two
ticks a frame, so it saves only the middles' bytes and its bookkeeping costs
as much. What was built is waste taken out, the pixels unchanged:

- **The arithmetic** (the first round): `r3_pvis`'s constant half, 4 (cn
  . v0), is the MODEL's - made once into `r3_pcv` by `r3_pcvfill` and
  made again only when the level or the guest slot's prop changes
  (`r3_pcvk`); c << 12 in `r3_pside` and `r3_pfv` by shifts (`R3SHL12`),
  not `IMUL` by 4096; `r3_pcut`'s normalisation a byte at a time while the
  sum is 2^23 or more, and its `>> 14` two shifts left instead of a shift by
  CL 14. (Each unclipped vertex was already projected once a frame, into
  `O_VB`.)
- **The clamp-free core a face at a time** (1bpp and 2bpp; SUPERSEDED by
  11.3.3.2's margins, which put every PERSP face on the clamp-free core): an object with a vertex out is drawn by the clamping core, but a
  face whose every corner is `NOCLAMP_MARGIN` pixels inside the view's sides
  cannot leave them (`rrrender.persp_noclamp`, which `draw_mesh` asserts
  under the selfcheck's raw spans), so `r3_pcore` switches the core, and its
  ink, for that face.

+240 bytes an image (R3DP +121) and +53 of bss. Measured (the same script,
89 passage frames, mean / worst tenth): CGA 533 / 1,007k -> 516 / 964k,
Hercules 600 / 1,231k -> 581 / 1,184k, VGA 437 / 825k -> 424 / 798k - some
4%. `rrexact` props (its 25 `PR persp` scenes) exact on all four cores and
the glass.

- **The box** (the second round): a CLIPPED PERSP object's box - the
  erase's and the list's - is what its DRAWN faces cover: their corners'
  px and rows (`r3_pface`, the corners each face hands the rasteriser),
  `BOX_MARGIN` wider, clamped (`r3_pboxset`, after the faces; none when no
  face is drawn), where it was the whole view whenever one vertex was out.
  `rrrender.draw_mesh` sets `t["box"]` so and `_render` puts it in the slot
  after the faces; the dust, plotted before them, still skips the
  transform's box (the whole view), so not a pixel moves - only what is
  erased and, on COMPOSE, listed. An unclipped one keeps its vertices'
  box. The debris field's pieces and the dust are erased by their own
  records, as before. `rrexact props` gained a SEQUENCE - 33 frames of a
  passage 45 hu apart (so each page erases its own frame two back) and
  eleven of the ring leaving the view to the side, coming back, leaving
  below, and the frames just past it: exact on all four cores; with the
  box's right margin cut by six pixels it went red (CGA 42 scenes, the
  Hercules page 2). +260 bytes an image (R3DP +285: the box there, no core), +8 of bss. Measured
  (mean / worst tenth): CGA 516 / 964k -> 487 / 966k, Hercules 581 /
  1,184k -> 559 / 1,190k, VGA 424 / 798k -> 423 / 811k: the means fall
  where the ring does not fill the view (the approach, the frames past
  it: CGA's copy 89k -> 65k, Hercules' erase 96k -> 70k); the worst
  frames are those where it does, and the box is the view there. The
  bookkeeping is ~10k a frame where nothing is saved (VGA, `r3_pface` in
  frame 577's trace: 1.2%).
- **Erasing only old-minus-new was weighed and NOT built**: knowing the new
  frame's cover before the erase means a span pass of its own (some 80
  cycles a face-row, 40-70k a frame) or spans recorded a frame late; an
  erase by recorded spans costs ~100 cycles a span over 540-880 spans
  where the whole view's erase is 69k (CGA) to 172k (Hercules, the card's
  writes); per-row extents are the whole width when the ring fills the
  view. At best a few percent, at worst a loss.

#### 11.3.3.2 The face-row and the clip (2026-12-07)

The owner: *"Any optimization is good. 1 doesn't break anything? Then do
it. And look into the clipping."* A gate frame was traced again before
anything was built: the cores and their set-up, line by line, on frame 577
of `RRNAVPLAN=props rrbench nav` (`TRACE=577 TRACESEQ=1`), and the
perspective arithmetic by routine. Tools in the session's scratch, not the
tree: per category of the row, per routine of the clip, calls and cycles.

**Where a face-row goes** (frame 577, cycles a row; 540 rows on CGA and
VGA, 882 on Hercules; the cores, then `r3_poly`, `r3p_seg`,
`r3p_segend` and the two edges' set-up):

| | CGA | Hercules | VGA |
|---|---|---|---|
| x clamp (the clipping core) | 60 | 59 | 94 |
| empty test, index, the three table reads | 127 | 126 | 124 |
| classify (two bytes, one, more) | 40 | 39 | 30 |
| the first byte's read/modify/write | 54 | 68 | 51 |
| the middle (its set-up, the REP's bytes) | 102 | 113 | 45 + |
| the last byte | 52 | 58 | 69 |
| the two edges' steps | 57 | 56 | **111** |
| the row's advance and end | 50 | 66 | 52 |
| face and edge set-up | 107 | 74 | 98 |
| **a face-row** | **657** | **669** | **685** |

The bytes written are the small part, as 11.3.3.1 found; the rest is
not slack either. A free row is some 86 bytes of code and 7 transfers on
an 8088 whose queue is empty after every jump: an `add dh, imm8` costs
12.5 cycles where the book says 4. The best re-encoding found by hand
(byte tables indexed by the edges, the row base in BP, the count's `dec`
folded into the table) saves three bytes and one transfer, some 15 cycles
a row, and moves every register the segments, the edges and the
interlace stubs share: NOT built. REP STOSW middles (5 bytes a row on
average: 18 cycles saved against ~35 of odd-count handling) and four
phases a core (a jump every four rows, twice the patched slopes a face)
were weighed and NOT built: neither pays at these spans.

**Built: the row (A).**

- **The margins.** The by-x tables carry `R3_XM` (4) entries past each
  side of the view, the clamp made in the tables: an x0 left of the view
  is 0's (byte 0, every bit taken), an x1 at or left of 0 keeps every bit
  of byte 0, an x0 at or right of w keeps every bit of the last byte, an
  x1 right of w is w's. A PERSP face's corners are clamped a pixel past
  the sides (`persp_proj`) and an edge walks under 1.5 px past a corner
  (`mesh_box`), so every PERSP span lies within 4 px of the sides
  (`rrrender.PERSP_XM`, asserted on every raw span by `draw_mesh` and by
  `--selfcheck` 4c: green down to 1, red at 0) and EVERY PERSP face is
  drawn by the clamp-free core - on R3DP too, whose free core no PERSP face
  used. A row that clamps to nothing (wholly in the margin) is ONE byte of
  the view's own row - byte 0 or the last - written back as it was: the
  one-byte path ORs the two kept masks to 0FFh, and on R3DP the bit mask
  is then 0, so the latches go back unchanged (a VGA's write mode 3 and an
  EGA's `out`). No byte outside the view's rows and columns is touched on
  any core (the rows are `r3p_seg`'s, unchanged), and COMPOSE, the
  Hercules pages and the planar page are each memory a byte written as it
  was cannot disturb. `r3_pface`'s per-face core switch (11.3.3.1) is gone.
- **R3DP's slopes patched.** The planar cores stepped the edges from
  `r3_le`/`r3_re` in memory; `r3_lnext`/`r3_rnext` now patch the slopes
  into the card's and the object's core (`R3PSLOPE`, as `R3SLOPE` does on
  1bpp and 2bpp): 16 self-patched sites, put back at EXIT from `rrsites`'
  table like every other (137 sites in R3DP; `R3_NSITE` stays 168). The
  free planar cores index the tables by SI and BP straight.

**Where a clipped face goes** (frame 577, CGA; Hercules and VGA within 2%:
it is arithmetic): 8 faces reach `r3_ppoly`, all clipped, about 68 rows
each - large faces, not slivers. The PERSP arithmetic is 274k, 34.2k a
face: `r3_ppoly`'s own moves 77k (9.6k a face: word copies at ~22 cycles,
no hotspot), `r3_pcut` 54k (24 cuts at 2.25k: three IMULs 0.4k, the MUL
and DIV 0.28k, the normalisation a bit at a time 0.6k), `r3_pfv` 33k (68
calls at 480), `r3_pxf` 33k (once an object), `r3_pproj` 19k (28 at 670)
with `r3_pclamp` 15k, `r3_pvis` 15k (16 faces at 910), `r3_pface` 13k,
`r3_pside` 9k.

**Built: the clip (B).** Waste taken out:

- **A vertex's plane values once a frame**: `r3_pside` keeps the four
  side planes' 32-bit values as `r3_pxf` makes the masks (`r3_pfV`, 16
  bytes a vertex), and a clipped corner is 8 bytes naming its model vertex
  (its offset, or 8000h for a cut point; `r3_pV` holds the mask in its
  fourth word). A model corner's value is READ and the duplicate of corner
  0 copied; only a cut point's is computed (`r3_pfv` 68 -> 22 calls).
- **A model corner's projection copied** from `O_VB`: a corner left after
  the cuts is inside every plane, and `r3_pxf` projected it already
  (`r3_pproj` 28 -> 20).
- **An edge shared by two faces is cut once** (`r3_pcutc`): between two
  model vertices it is cut FROM THE ONE WITH THE LOWER INDEX and the cut
  kept for the frame (`r3_pck`/`r3_pcd`, 24 entries, keyed by the two
  offsets and the plane; `r3_pdraw` empties it), its projection made once
  too. **The reference changed with it** (`rrrender.persp_poly`): each
  face cut the edge in its own direction, and `persp_cut`'s rounding put
  the two cuts up to a unit or two apart - near the near plane a unit is
  pixels. Against the old rule, on 884 host passage frames (rrexact's 74
  PERSP passage scenes and four passages at 5 units a frame): 36 differ on
  CGA (1,761 pixels in all, the worst frame 956), 59 on Hercules (822,
  worst 120), 37 on VGA (2,363, worst 1,452). The worst is one face's top
  edge where its corner meets the near plane. Frame to frame the NEW rule
  is the smoother: through that frame the pixels changed from the frame
  before are 760 against 1,716 (CGA), and at the next such frame 237
  against 279 - the old rule's frame was the outlier, a one-frame step of
  that edge. No seam: the two faces now meet at one point by construction.
- **The normalisation in one step**: after the byte steps the sum is
  under 2^23, and n = 1 + bitlen(its high byte) (`r3_nsh`); both 32-bit
  values are shifted n with CL (~200 cycles) where they were shifted a bit
  at a time (~90 cycles a bit, 6.8 bits a cut).
- **No split when none is needed**: when the corners' `V_X16` span is
  under 2^`R3_PSPLIT` every edge is one piece, and `r3_poly` reads the
  corners where they are (`r3_pcC`) - no copy into `r3_pvb`; the split's
  `>> 11` is a byte move.
- **`r3_pvis` reads cn as words** kept beside 4 (cn . v0) (`r3_pcvfill`,
  once a model).

Weighed and NOT built: merging the plane-value and the keep/cut passes
(~150 cycles a corner-pass, ~1% of the frame); caching the cuts between a
cut point and a model vertex (14 of the 24 cuts in frame 577: the second
face cuts a different cut point); `r3_pxf`'s transform (16 vertices at
~2k: tables, 2 IMULs a vertex, the zt's nine) - real work.

#### 11.3.3.3 Measured (2026-12-07)

Traced (frame 577, thousands of cycles; before = `630049168`, after =
this tree):

| | CGA | Hercules | VGA |
|---|---|---|---|
| a face-row (cores + set-up) | 657 -> 607 | 669 -> 617 | 685 -> 571 |
| the PERSP arithmetic | 274 -> 237 | 280 -> 244 | 271 -> 237 |
| ...a clipped face | 34.2 -> 29.7 | 35.0 -> 30.5 | 33.9 -> 29.7 |
| the frame | 1,033 -> 969 | 1,226 -> 1,144 | 852 -> 806 |

The clip came down 13%, under a quarter: what is left of it is the cuts'
products, the projections' IMUL and IDIV and moves at the 8088's price.

Whole frames, the same script (`RRNAVPLAN=props rrbench nav`, frame 577
traced and left out of every run), thousands of cycles: mean / worst tenth
/ worst frame; A = the row's commits alone:

| scene | | CGA (318) | Hercules (398) | VGA (318) |
|---|---|---|---|---|
| gate, flown through (87 frames) | before | 476 / 946 / 1,010 | 544 / 1,151 / 1,220 | 414 / 789 / 830 |
| | A | 470 / 924 / 976 | 536 / 1,122 / 1,175 | 397 / 736 / 767 |
| | after | 462 / 891 / 933 | 531 / 1,086 / 1,141 | 387 / 702 / 727 |
| refinery, 450 hu, turning (31) | before | 800 / 939 / 942 | 863 / 1,102 / 1,122 | 643 / 772 / 783 |
| | A | 781 / 910 / 913 | 837 / 1,052 / 1,067 | 606 / 710 / 717 |
| | after | 752 / 876 / 878 | 816 / 1,023 / 1,039 | 579 / 696 / 736 |

The passage on the guest's own time: 8.67 -> 8.42 s (CGA), 9.91 -> 9.67 s
(Hercules), 7.54 -> 7.05 s (VGA) of drawing for its 87 frames.

**The refinery at 450 hu** (17.9.5) is PERSP too - it is a RING prop - and
took the same: -6% mean on CGA and Hercules, -10% on VGA.

Bytes (symbol spans, R3DC; R3D, R3DH alike):
- A: `r3_setgeom` +67 (the margins), `r3_xform` +6, `r3_pface` -97 (the
  switch gone): -24 of code; bss +48 (the three tables' 4 entries on each
  side, 8 bytes a side). R3DP: `r3_lnext`/`r3_rnext` +55 each (R3PSLOPE), the cores
  -15, +168 of code in all.
- B: `r3_pcutc` 212, `r3_ppoly` +187, `r3_nsh` 128, `r3_pcut` +24,
  `r3_pside` +14, `r3_pcvfill` +13, `r3_pdraw` +6, `r3_pvis` -12, `r3_pxf`
  -5: +567; bss +973 (`r3_pcd` 384, `r3_pfV` 320, `r3_pcv` +144,
  `r3_pck` 48, the corners' 8-byte buffers +60, the rest 17).
- The images: R3DC 25,199 -> 25,742 (+543), R3DP 25,845 -> 26,580
  (+735); bss 7,851 -> 8,872, 8,755 -> 9,776. W2 35 -> 37 KB; the launch
  claim 243 -> 245 KB of the 454 ceiling.

Exactness: `rrexact props` (its 98 scenes: the 33-frame gate sequence
and the eleven out and in) exact on all four cores after each step;
`regulusexact` in the final pass. Red on purpose: the margins' left
entries kept as 0C0h instead of 0 - 20 scenes BAD on CGA, the glass too.

### 11.3.4 A model seen along its eye line (2026-12-07)

The owner: *"I have noticed stations rotating oddly. Ships ... sometimes
'shift' weirdly."* A mesh is drawn in WEAK perspective (11.3): its centre
projected, its axes scaled by the size curve and laid on the view as they
are - which is the model seen along the view's AXIS, not along the line
from the eye to it. So a model fixed in the world, yawed or pitched across
the view, turned with the view: in depth by its angle off the axis (up to
~38 degrees in a corner) and in the plane by up to 17-21 degrees (the
debris field's and the planet's fault again, 12.10.7, 17.9). Now R3D turns
the basis the shortest way that brings the model to the view's centre (the
frame `night_vec` and `fd_roll` use) before it scales it -
`rrrender.mesh_turn`, `r3_turn`:

    p = (tx, ty) / 4096 (project_centre's quotients), w = sqrt(1 + |p|^2)
    u = (p f, (1 + w) f), f = 1 / sqrt(2 w (w + 1))   the unit bisector of
        the eye line and the view's axis: TURN_F (f, s.8) and TURN_G
        ((1 + w) f, s.7) by q = (m + (n >> 2) + (n >> 3)) >> 7, m and n the
        larger and smaller of |tx|, |ty| (|p| to 3%, 1/32 a bin, 64 bins);
        u.x = (tx f) >> 13, u.y likewise, bytes s.7
    each axis B:  d = u . (B's high bytes) (three byte IMULs, s.13, clamped
        to -8192..8191) >> 6;  B' = B - 2 u d (x and y), B'z = 2 u.z d - B.z

- two reflections, a rotation; six byte `IMUL`s an axis. B' feeds the
scaling (`sx`, `sy`) and the faces' view direction (`zt`); the LIGHT is
not turned and `lo` is the packet's basis: a turn keeps every dot product,
so the shading is the world's as before. **Skipped** - the basis as it is -
when `max(|tx|, |ty|) rx16 < 65536`, i.e. no vertex moves a pixel (half a
pixel until the measurement below): a
model at the centre draws byte for byte as before, and so does every
`rrexact` pin with its model on the axis (the off-centre ones - left,
right, top, bottom, mid, far, two, two2 - move by design). The PERSP path
(11.3.3) projects every vertex truly and is not turned; at the hand-over
(`RING_PERSP`) the weak drawing is now 1-8 pixels rms from the true one off
the axis, where it was 3-22 (`handover`, the lanegate at 2 km, 8 to 30
degrees off the axis).

`rrrender.models_hold` (in `rrrender --selfcheck`): 18,144 views - three
noses pitched and rolled against the world; a station at 150 m, 1 km and
3 km and a gunship at 250 m, 750 m and 2.5 km fixed in the world; yaw and
pitch through the whole CGA and Hercules views at four rolls. The drawn
vertices, fitted to the centred drawing by a turn, a scale and a shift,
are turned by no more than 2.4 degrees past the turn's holonomy (`TOL`
2.5) with a residual of at most 1.9 px rms on a 161-pixel station (`RES`
2.0; an exact float turn gives 2.2 degrees and 0.9 px - pixels), and a
roll turns them one for one. The view's axis (the red arm) fails it by
17 degrees and 28 px. The simulation never projects: hits, the bump and
the aim cone are 3D and unchanged (`RR_SIMVER` stands); the drawing is now
nearer the 3D shape the hits use, not further. Packet unchanged: `RR_ABI`
stands. R3D: +505 bytes (`r3_turn`, its three axes unrolled, and 128
bytes of tables) and 28 of bss; nothing kept between frames (no INIT
reset owed), no self-patched site.

**What it costs**, traced (`rrbench offcost`, the bad scene's frames 20-23,
instruction by instruction, against the tree without it): `r3_turn` is
**3.75k cycles an object turned** on CGA, Hercules and VGA alike (3,750 /
3,756 / 3,762; +0.07k in `r3_proj` and `r3_xform` for the hand-over of
`tx`, `ty` and `rx16`); an object inside the dead zone pays ~0.4k (the
test and a 9-word copy). Of the 3.75k, the 18 byte `IMUL`s are 1.8k and the
two word ones for `u` 0.3k - a general turn of three axes is 18 products
at the least (nine for `d`, nine for the corrections); the rest is moving
bytes. Scenes with no model (the jump, the arrival, a planet alone) do not
move (`rrbench scenes`/`nav`: `r3.mesh` +0 frame by frame).

**Taken as low as it goes** (2026-12-07, the owner: "optimize as much as
possible", 1.5k in mind; each step traced the same way against the tip
without it, cycles a frame for the one turned object, CGA / Hercules / VGA):

| step | r3_turn | verdict |
|---|---|---|
| the tip (byte `IMUL`s, axes unrolled) | 3,756 / 3,750 / 3,762 | - |
| a quarter-square table for the 18 products (Q[n] = n^2/4, 513 words), `a b = Q[a+b] - Q[a-b]`, operands doubled | +498 / +502 / +493 | **worse, not built** |
| the same with `b` as `SI = 2b`, `DI = -2b` and the reads `[Q + bx + si]`, `[Q + bx + di]` | +480 (CGA) | **worse, not built** |
| `q >> 7` by a byte move, `f` in a register | -48 / -82 / -62 | taken |
| `u` from byte products (`tx >> 6` by `f`) | - | refused: the sweep's residual 2.17 px past `RES` |
| the dead zone 1 px instead of 0.5 | fights' object-frames skipped 8% -> 24% | taken |

A table product is two reads at 28-30 cycles each (`[Q + bx + si]`'s
address alone is 11-12) plus the index's preparation - 80 cycles against
the byte `IMUL`'s 92 - and doubling and negating each `b` takes the rest
back: on the 8088 the table does not pay, here or in `r3_xform`'s own
scaling (word products, which it cannot do) or the face test. Nothing the
turn's structure gives is free: the reflection needs `u . B` (nine
products) and `2 u d` (nine) and every row it writes is read - `sx`, `sy`
and `zt`, which the face test and the hull order use, not only its sign; a
third axis as the cross product of two turned ones is six word products
for the three a byte reflection makes; a zero component of `u` (a model
on a centre line to under half a degree) is too rare in a fight to pay its
test. **The dead zone** (`models_hold` unchanged: 2.37 degrees, 1.73 px): a
model inside it is drawn unturned and the snap where the turn engages
(a model stepped a pixel at a time across the edge) is 1.3 px median,
1.8 at the 95th percentile, 3.1 at worst, against 1.1 / 1.7 / 2.2 at half
a pixel - most of it the byte turn's own rounding, which is there at any
threshold; at 2 px it would skip 52% and snap 1.75 / 3.1 / 4.1. In bot
fights (four, CGA and Hercules, 8,790 object-frames) the 1-pixel zone
skips 24% of them, so a fight's ship costs ~2.9k a frame on average and
3.7k at worst. That is where it stops: 18 byte products are 1.7k before
anything is moved, so 1.5k is under the floor of an exact turn on an
8088; under it the choice is a coarser rule, not a faster one.

### 11.3.5 The backdrop KEPT and the dust's EXCLUSION box (`RR_ABI` 42, 2026-12-07)

**Why.** The front screen's planet (15.9) never meets the turning ship's
box, yet 11.3 erases, re-rasters, lists and (on COMPOSE's modes) copies the
backdrop's whole box every frame: a limb along the view's foot cost 63-90k
cycles a frame for pixels that never change. And the title's NAME PLATE is
art SHL draws inside the view: R3D's dust, which skips only live boxes,
would punch holes in it. The owner agreed both small rules (*"Layout A looks
good, with the renderer change"*). Reference first: `tools/rrrender.py`
(`keep_rule`, `kept_copy`, the live list), then R3D equal to it.

**`RRSF_BDKEEP` (32).** A packet with it asks that a backdrop its page
already holds is neither erased, drawn nor listed. It is KEPT when ALL of:

- it is a SUN or a PLANET (one disc), not interlaced (`RRSF_ILACE` clear),
  in a packet with no `RRSF_NAVX` and no `RRSF_FIELD`;
- its record - `RRSC_BD`'s first 18 bytes (`KEEP_REC`: kind, blobs, night,
  phase, the blob) - is the one THIS PAGE's last frame drew or kept with
  the flag (R3D: `r3_bdrc`, one a page; rrrender: `Frame.bdrec`);
- its box is that frame's slot-0 box, byte for byte;
- neither frame has a line or a mark (`r3_nln`, `r3_pnln`, `RRSC_NMARK`:
  their pieces may cross it), and no object's box of either frame touches
  it (`_touch`, as `r3_pair` tests).

A frame without the flag leaves nothing to keep; a mode set and any change
of interlace-awareness forget every kept record (`r3_ilset`). Kept, the box
stays in the page's history (`r3_cur` slot 0 -> `r3_prv`), so the dust
still keeps out of it and the next frame can keep it again.

**`RRSF_DUSTX` (64), `RRSC_DUSTX`** (4 x dw at 494: x0, y0, x1, y1, view
pixels, exclusive ends; `RRSC_XEND` 502). The dust keeps out of that box
(`px_box`'d to card bytes) exactly as out of a live box.

**Neutral in flight, by construction.** Both flags make a frame
INTERLACE-AWARE (`r3_ilframe`'s mask), and everything of both rules hangs off
`r3_iltab`'s patches: the erase of slot 0 (`r3_fillbd` -> `r3_kdecide`), the
raster (`r3_bddrawil`: skipped, or the record kept, `r3_krec`), the list
(`r3_pairil`), the backdrop's box (`r3_bdprepk`: a record seen before copies
its disc and box back rather than projecting again - they are the record's
and the geometry's alone) and the dust's live test (`r3_inliva`: the
exclusion box too, rows first, straight through). A packet with neither
flag runs none of it: FLT and NAV never set them. `tools/rrbench.py
offcost` (the planet scene, area 6, every adapter, instruction by
instruction, base 951da0474): *"no routine adds 20 cycles a frame with the
options off"* (Hercules -4, CGA 0, VGA -21 in the routines only one tree
has). A frame that is already aware for its interlace (a Hercules' flight
with BACKDROP INTERLACE on) runs `r3_ilframe`'s two new instructions (a
test and a store, ~25 cycles) and an exclusion box that is none (one more
box in the union, ~30): not measured as a rise, predicted under 60 cycles.

**Measured** (`tools/rrtitlebench.py`, MartyPC: SHL and FLT unloaded, the
title's own packets pinned a frame at a time - the same 24-32 yaws and the
same dust in each variant; R3D's draw and the whole frame, mean):

| | CGA | lone Hercules | VGA |
|---|---|---|---|
| the ship alone (the title before 15.9), R3D | 195,103 | 255,702 | 191,885 |
| ship + planet KEPT + the plate's DUSTX (as built), R3D | 198,595 | 264,471 | 196,537 |
| ship + planet, no keep (drawn every frame), R3D | 282,381 | 381,917 | 259,023 |
| as built less the ship alone: R3D / the whole frame | +3.5k / **-1.2k** | +8.8k / **+6.8k** | +4.7k / **-0.7k** |

The keep saves 84k / 117k / 62k cycles a frame against drawing the limb
every frame. What it does not quite reach is the owner's bar *"the ship
turning with the limb and plate present must cost what the ship alone
costs"*: R3D pays the planet's bookkeeping (~2.7k: the record copied into
`r3_sc`, `r3_kdecide`'s tests) and a dust test against four boxes rather
than one (~4k: the title's boxes cover the whole view between them, so
the union pre-test passes every particle). On CGA and VGA the frame is
CHEAPER all the same - fewer dust bytes are drawn, erased and copied - but
on a lone Hercules the frame is 6.8k (1.8%) dearer. Where that goes next:
a per-band union for the dust (a row's boxes, not all of them), ~3k.

**The per-band union, built and measured, not kept (2026-12-07).** While
aware, `r3_dstep`'s union start became a CALL to a band builder (the four
boxes' union for each band of rows, `rrrender.dust_bands` first) and the
union's first JB a JMP to a band test ahead of `r3_inliva` - flight
untouched by construction (two more `r3_iltab` words). It worked as
designed: on the lone Hercules' title 10 of the 16 particles a frame were
turned away by their band (the guest's breakpoints; rrrender's dust over 60
frames predicted 570 of 896, and showed 4 bands turning away as many as 8
or 16). It bought nothing: R3D's dust stage was 20,834 cycles a frame before
and **22,565** with 16-row bands, **21,410** with four (CGA 20,850 ->
23,185 -> 23,129), for +158 bytes in R3DH. `r3_inliva` already tests a
box's rows first, so a particle the band turns away cost it only ~130
cycles; the band test is ~90 on every particle, and the table ~800 a frame
to make. The +4k is the call into the test at all: the ship alone turns
most particles away in the inline union's four compares (~30 cycles), and
nothing that indexes by row does that for less. The code was taken out;
what would reach the ship-alone figure is a per-ROW span table (416 bytes
of bss on the Hercules' 208 rows - R3DH is 871 bytes from its slot's edge),
or no dust in the title's view at all.

**Rows.** `rrexact.py MACHINE ADAPTER keep` (the KEEP RULE's scenes: the
title frame after frame, the ship into the planet's box and out, a line
across it, the record changed, the flag off and on, another class; the
dust against an exclusion box in flight): every scene exact on CGA, both
Hercules, VGA (both pages); every older group exact on all four (pixels
and lists). Red on purpose, once each: the touch test skipped (the ship's
erase cuts the kept limb: 265 bytes wrong from "KP ship down 6"), the
exclusion box never set (a dust dot in the plate from the first frame).
**Found on the way, not ours:** a flight with a YAW of -1800 or -2600
(clamped to -2048) on the Hercules' 448 x 208 view, after one particular
dust state, has R3D and rrrender disagree on one respawned particle - with
neither new flag (`rrexact ... file` on the same packets without
`dustx`); the keep group steers round it and it is filed under Owed.

### 11.4 Where the tables and models live

In R3D's own image, generated at build time into `build/rrgen/` by
`tools/rrtables.py --emit` and `tools/rrmodel.py build --emit` and never
committed; TABLES holds the ART (13.5) and MODELS the panel TEXT and the
console form's save-under (17.12, Wave N6), and from `RRP_OFF` (16KB) the
PROPS (11.6, Wave N7): the props are NOT R3D's own models - R3D copies
one at a time into its guest slot. R3D is the only reader of its own, and
DS-relative tables keep every hot read free of an override. INIT converts the
model blobs in place into ready indices, once an IMAGE (R3D is resident,
7.4: a later load walks them for the hull words alone).

### 11.5 One source, four builds (the W2 split)

A machine draws one format, so R3D is assembled four times from
`rr3d.asm`, each build carrying ONE format's cores, line walks, spans, inks,
list and by-x tables (`R3_FMT`, the Makefile's `-D`, is its `RRF_*`), and
one target - COMPOSE, or a hidden page (`R3_PG`):

| build | id | file | format | adapter |
|---|---|---|---|---|
| R3D | `RRM_R3D` 3 | `build/rr3dh.bin` | `RRF_1BPP` into COMPOSE | a Hercules beside a colour card |
| R3DC | `RRM_R3DC` 14 | `build/rr3dc.bin` | `RRF_2BPP` | CGA (and an EGA without mode 0Dh) |
| R3DP | `RRM_R3DP` 15 | `build/rr3dp.bin` | `RRF_PLANAR16` | VP's mode 0Dh, a VGA's or an EGA's (`rr3dp.inc`) |
| R3DH | `RRM_R3DH` 16 | `build/rr3dk.bin` | `RRF_1BPP` into the hidden Hercules page (`-DR3_CARD`) | a lone Hercules (8.4) |

R3DH is R3D's source with `R3_HC`: COMPOSE's cores, spans and walks with
the card's row step at the places a row is stepped (`R3HSTEP`, 8.4), and
from `rr3dp.inc` only what every page needs (`R3_PG`: the clear, the history
by page, the frame's start and end, an erase exact to the byte, no list) and
the card's row arithmetic (`r3_hgeom`, `r3_hrow`). R3D's and R3DC's images
are byte for byte what they were before it, but for the ABI byte.

What every build shares (the transform, the polygon set-up, the dust, the
backdrop, the lines' rules, the erase, the tables and the models) is the
same source, `%if`s round what one format alone needs; nothing is copied.
**On the disk only R3D (`rr3dh`) is whole since `RR_ABI` 49**: R3DC, R3DP
and R3DH are DELTAS against it, aligned by the listings (7.5), 4.7-7.0KB
packed each where they were 21-22KB; the slot holds each build byte for
byte, so nothing here changes at draw time.
The mode rows name `RRM_R3D`; the door decides which build that is
(`rr_r3id`, read by `rr_mapid` as VID becomes VP): R3DP where it loads VP,
else R3DH where the kernel says `FSXC_PAGE1` (a lone Hercules), else R3D
where it offers `FSXM_HERC` (VID's first choice, `vid_cand`), else R3DC. A build handed another format's geometry draws
nothing (11.3: the geometry row is checked), so the door's choice and VID's
pick must agree, and do while `vid_cand` is the order they both read.

The split was made at 88.5% of the slot (28,992 bytes, past 2's 75% line).
After it (image + bss of W2's 32KB):

| build | image | bss | total | of the slot |
|---|---|---|---|---|
| R3D | 16,712 | 6,059 | 22,771 | 69.5% |
| R3DC | 16,296 | 4,747 | 21,043 | 64.2% |
| R3DP | 17,398 | 5,240 | 22,638 | 69.1% |
| R3DH | 16,653 | 6,545 | 23,198 | 70.8% |

(Wave 7's flash and marks, 11.3.2, as they stand: R3D 17,261 + 6,383 =
72.2%, R3DC 16,845 + 5,071 = 66.9%, R3DP 17,961 + 5,696 = 72.2%, R3DH
17,202 + 7,001 = 73.9% - some 550 bytes of image each, `r3_xtra`,
`r3_drawfx`, `r3_lndrawx`, `r3_mkdraw` and the shapes, and 330-460 of bss,
the four line slots the marks take and the extension's copy.)

(Phase 2's NAV extension, 17.9 - Wave N3 - as it stands: R3D 19,137 +
7,597 = 81.6%, R3DC 18,721 + 6,285 = 76.3%, R3DP 19,784 + 7,339 = 82.8%,
R3DH 19,030 + 8,648 = 84.5% - 1,823 to 1,876 bytes of image each
(`rr3dnav.inc`: the door and the patches 340, the markers 370, the
streaks 310, the phase 470, the large object 130, the sub-window 140-220) and
1,210 of bss (1,640 on a page: its third buffers), most of it the thirteen
line slots the streaks and the markers take (33 bytes each, x2, x3 on a
page). Over 2's 75% line on every build, under the gate's 90%: the next
grower here is the split's second step - the sub-window and the phase
could leave R3D for the panel's own module, but they draw with R3D's cores
and its history, so moving them copies the cores; the props' guest slot
(N7) is the one that should not land in R3D as it stands. It landed in
Wave N7 AFTER `RR_ABI` 17 grew W2 to 44KB: about 210 bytes of image and
1,052 of bss a build, every build under 70% of the slot, 11.6.)

(The markers' edges and the streaks' piece, 17.9.2, as they stand: R3D
19,688 + 7,210 = 82.1%, R3DC 19,276 + 5,898 = 76.8%, R3DP 20,132 + 6,754 =
82.0%, R3DH 19,609 + 8,065 = 84.5% - image +348 to +579 (the pieces of a
large marker, the two sides in one pass, the streaks' own walk on all but
the planar card), bss -387 (-585 on a page) - six fewer line slots, 33
bytes each and x3 on a page: twelve streaks of four pieces held twelve. So
R3D and R3DC +164 and +168 bytes, R3DP -237, R3DH -4. CORNER TICKS,
`R3_MKTICK` 1, are some 190 bytes more of image, which R3DH has not got.)

(The debris field, 12.10.7, `RR_ABI` 16, as it stands: R3D 20,362 + 7,334 =
84.5%, R3DC 19,945 + 6,022 = 79.2%, R3DP 20,674 + 6,926 = 84.2%, R3DH
20,261 + 8,237 = 87.0% - +647 to +674 bytes of image (`r3_fddraw`,
`r3_fdone`, the points, masks and scale tables) and +124 to +172 of bss,
the byte records grown from 32 to 40 a frame. As the wreck, `RR_ABI` 18:
rr3dh 20,687 + 7,336 = 85.5%, rr3dc 20,207 + 6,024 = 80.1%, rr3dp 20,952 +
6,928 = 85.1%, rr3dk 20,586 + 8,239 = 88.0%.)

(R3DH carries the second page's history - 486 bytes of bss, as R3DP does - and
the card's row arithmetic, and not the dirty list. R3DP grew 14 bytes for
`RRSV_LATCH` and a one-page clear.)

(The interlaced backdrops of 11.3.1 spent 687, 687 and 472 bytes of image
and 34, 34 and 36 of bss - about 2.2% of the slot - 285, 285 and 182 of
them the interlace-aware code kept apart from the plain frame's, 5.4;
R3DH, which keeps no list, 150 of it. The split alone left them at 69.9%, 65.9% and 67.4%; the raster pass of 6.4
spent 1-3%; the polygon discs of 11.3 gave back 8%: 16,786, 16,812 and
17,516 bytes of image before them; the unrolled line walks of 11.3 spent
741, 287 and 889 bytes of image - 15,255, 15,293 and 15,994 before them -
2.3%, 0.9% and 2.7% of the slot.) On the disk the three are some 12KB each packed, so
`REGULUS.O88` went from 44,386 bytes to 66,541 (66,764 with kern_mega's
work, 6.3): 66 of a 360KB disk's 354
clusters, from 44.

Most of what a build carries is shared: the tables (2.9KB; the disc
half-widths went with 11.3's polygon discs), the models (2.4KB) and the
transform. The by-x tables are the
format's view (448 entries on Hercules, 256 on the others), and a pixel's
own bits live in the odd bytes of the kept-bits table (`r3_pix`), so the
dust and the walks read no table of their own.

### 11.6 The PROPS and R3D's guest slot (Wave N7, `RR_ABI` 23)

A system's props - the belt's rocks, the lanegate, the beacon, the second
station's refinery, the ships - are fourteen models (ids 16 to 29,
`rrmodel.PROP_IDS`; R3D's own are 0 to 3), compiled from
`apps/regulus/models/props/*.rrm` by the same compiler and proofs as R3D's
own (`tools/rrmodel.py`) and shipped as ONE part:

**The PROPS part** (`rrmodel.py props`, `build/rrgen/rrprops.bin`; row 31
of the spine's part table, `OP_ASSET, OP_LAZY | OP_COMP | OP_SELF`): an
8-byte header (`'RRP', 1`, dw the part's size `RRP_SIZE`, db the count
`RRP_COUNT`, db the first id `RRP_ID0`) and a DIRECTORY of `RRPD_SIZE` (8)
bytes a prop, by id from `RRP_ID0`: dw the blob's offset in the part
(`RRPD_OFF`), dw its length (`RRPD_LEN`), db its class (`RRPD_CLASS`:
`RRPC_STATION`, `_GATE`, `_ROCK`, `_SHIP`, `_SMALL` - the `# prop:` line of
its source), db its lattice radius (`RRPD_RADIUS`), dw its bump
(`RRPD_BUMP`, rrsim's `MODEL_BUMP`, 12.11) - then the blobs, each exactly
`rrmodel.model_bytes`. Today 8,162 bytes (5,535 packed; 14 props, the
largest the lanegate's 717). It is read at the door into MODELS at
`RRP_OFF` (16,384), in `RRP_KB` (12) KB with the loader's 1,536 of room
(7.2), so MODELS is 28KB (2). `rrbudget.py --props` checks the mark, the
first id, the fit, the largest blob against the guest slot and that the
part ends MODELS. `t_regulus_model` reads it a second way.

**The guest slot** (all four builds, 11.5): `r3_guest`, `RRP_GUEST`
(1,024) bytes of R3D's bss, and a fifth row of `r3_hfp` and `r3_mdl`.
`r3_xform` meets a model id past `RRMDL_COUNT` and calls `r3_gload`: the
id already in the slot (`r3_gid`) costs a compare; otherwise its
directory row is read out of MODELS (the mark checked, the id inside the
directory, the length within the slot - else the object is CULLED: no such
prop is drawn, and an id the directory refuses - the empty object's 0FFh -
leaves the slot as it was), the blob COPIED into `r3_guest`, checked as a
model (`'RM'`, 1, 3 levels, each level inside the blob) and CONVERTED in
place exactly as INIT converts R3D's own (`r3_convlevel`, three levels).
From there it draws by every path a model takes - levels, the size curve,
`RRSOL_BIG`, the sub-window. `r3_gloads` counts loads for a host.

**Once an id, on the first frame that names it**: a system's local object
is one prop at a time, so the slot loads at an ARRIVAL (or a viewfinder's
turntable, 17.21, which names a prop) and is held while that prop stays.
Measured (MartyPC, `tools/rrbench.py nav` with `RRNAVPLAN=props`,
2026-12-06): the load lands on the first frame R3D DRAWS the prop - the
frame after the arrival's (whose packet first names it) - and costs that
ONE frame 60 to 75k cycles: R3D's xform stage 85-111k on it against 25-37k
on the next (the copy, under 1KB, is the small part; three
`r3_convlevel`s are the rest). That frame came to 321-437k on the three
machines (CGA 322, 421 at the gate; Hercules 306-437; VGA 297-393) against
257-368k the frame after: ONE frame over the 318k budget on CGA and VGA at
every POI, and over Hercules' 398k at the gate. It is a dropped frame at an
arrival, not a rate. (Lever, not taken: convert at the arrival frame,
which draws no local object and costs 150-270k - it needs the id before
the packet names it.) The image cost is about 210 bytes of each build and
1,052 of bss.

The scenes themselves, the whole frame, mean / worst tenth, thousands of
cycles (`navreport`; the built-in station at dock scale, `nav`'s C, for
scale: CGA 369/391, Hercules 431/467, VGA 361/425):

| scene | CGA (318) | Hercules (398) | VGA (318) |
|---|---|---|---|
| belt (rock1): arrived, turning | 223/289 | 223/299 | 217/295 |
| belt: 450 hu ahead, turning | 294/348 | 311/390 | 283/347 |
| gate: arrived, turning | 313/388 | 337/406 | 292/372 |
| gate: flown THROUGH (89 frames) | 248/344 | 281/404 | 226/313 |
| beacon: arrived, turning | 225/299 | 215/288 | 216/293 |
| beacon: 450 hu ahead, turning | 274/293 | 259/303 | 259/295 |
| REFINERY: arrived, turning | 237/303 | 239/288 | 232/318 |
| REFINERY: 450 hu ahead, turning | 315/343 | 352/385 | 303/364 |

Every mean is under its budget; the worst tenths of the near and the
gate's scenes are over on CGA and VGA, as the built-in station's dock
scale is (and by less). The gate filling the view is the dearest: its
frame is the most rows of any prop (lattice radius 21, the largest but the
lancer).

**Proved like R3D's own**: `rrrender.py`'s selfcheck renders and box-proves
every prop at every level, and its DX16 bound holds for props grown with
`BIG_G` except ship-class (the lancer, radius 22, would exceed it on
Hercules: a ship-class prop is never drawn grown). `rrexact.py props` draws
29 scenes - every prop, the gate's levels and its way through, a large
station-class prop, a prop beside a ship, held, an id past the directory,
the empty object before a prop, the viewfinder - on all four cores, R3D's
load count checked per scene (`regulusexact`); `regulusprops` flies to
KESTREL's props and replays the flight's own packets.

### 11.6.1 The ship hulls (`RR_ABI` 58, `RR_SIMVER` 26, 2026-12-07)

The eight hulls of [REGULUS-SHIPS-ART](plans/REGULUS-SHIPS-ART.md)
(`apps/regulus/models/ships/`) are PROPS: ids **30 to 37**, after the
fourteen of 11.6, in `rrmodel.PROP_IDS` - `wren` 30, `pilgrim` 31, `atlas`
32, `lantern` 33, `magpie` 34 (the player classes' own hulls), `cutter`
35, `picket` 36, `frigate` 37 (enemy-only). `rrmodel.SHIP_FIRST` (30) is
where the files move from `models/props/` to `models/ships/`
(`rrmodel.prop_path`); their directory class is `RRPC_SHIP` (never grown,
11.6), their bump `prop_bump` of the radius (`rrsim.MODEL_BUMP`, which no
local object reads: no POI names a ship, NAV's `MDL_MAX` stays 29).
`rrabi.inc`'s `RRP_SHIP0` 30 and `RRP_NSHIP` 8 name them for VID.

**Memory: all eight resident, one part.** The PROPS part is 13,062 bytes
(8,162 + 4,836 of blobs + 64 of directory; 8,374 packed), so its room
`RRP_KB` 12 -> **15** (13,062 + the loader's 1,536 in 15,360: 762 spare).
The scan text grew too (three enemy entries, 4,455 -> 5,144 bytes, past
its 4,608), so the text's 6KB became 7KB: `RR_TEXT_MAX` and `NVP_SAVE`
6,144 -> **7,168** (the console form's save-under keeps its 10,240 above
it), `RRP_OFF` 16,384 -> **17,408**, `rrtext.MAXSIZE` 5,632. **MODELS 33
-> 37KB, +4KB of the launch claim** (285KB of the 454 ceiling on the
merged layout of `RR_ABI` 58: the PROPS 13,062 bytes in their 15,360, the
cockpit's art buffer's 5KB after them). The
cheaper scheme - only the models a system's spawn set can use, loaded at
system entry - was weighed and NOT built: the eight are 4,836 bytes, the
loader's room has to be there for the part anyway, and a per-system load
would put a part read in a door that has none today for a saving of
about 3KB. R3D is unchanged: one guest slot (11.6), a ship hull costs a
copy and a conversion the first frame that names it (60-75k cycles, as a
prop's).

**One guest slot is enough** because a ship-hull enemy is only spawned
by an INTERCEPTION, which is in open space with no local object (18.25),
and a Skirmish has no prop (its area's station is R3D's own); a ship hull
as a POI's local object is refused by NAV (`MDL_MAX`). The day a prop
ENEMY meets a prop LOCAL OBJECT (a guard at a station), the second slot of
19.9 is owed first.

**Drawn as a target** (VID, the three builds): `vid_names` holds a
7-cell name for each (12 names, 84 bytes; a model past them '-------'),
and the scan text has CUTTER, PICKET and FRIGATE (`rrtext.SHIPS` by
model id). A civil hull has no scan entry: S on one answers NO REPLY.

**What each costs in flight** is 19.9.1's table.

## 12. The simulation (FLT) and STATE

### 12.1 The input word

`TICK`'s AX. The spine fills it once a frame from `OSAPI_KEY_MAP` through its
table `rr_keys`; `tools/rrsim.py`'s `IN_*` are the same bits.

| bit | `RRIN_*` | key |
|---|---|---|
| 0, 1 | `PITCH_UP`, `PITCH_DN` | Down arrow (the stick pulled back: nose up), Up arrow |
| 2, 3 | `YAW_L`, `YAW_R` | Left, Right arrows |
| 4, 5 | `ROLL_L`, `ROLL_R` | Q, E |
| 6, 7 | `THR_UP`, `THR_DN` | A, Z: thrust up, down. The speed stops at 0 on the way through, and a new press goes on (12.9) |
| 8, 9 | `FIRE1`, `FIRE2` | Space: the PRIMARY mount; Ctrl or X: the ALT mount (12.7) |
| 10 | `NEXT` | Tab (no effect with one enemy) |
| 11 | `FLARE` | F: drop a flare (12.7) |
| 12 | `NAV` | N: Subspace Navigation on and off (17.6) |
| 13 | `JUMP` | J: engage the drive; in a jump, abort (17.8) |
| 14 | `ACT` | Enter: the interaction on offer (17.10) |
| 15 | `BURN` | B held: COURSER burns (12.7.12, `RR_ABI` 69; for now - the key rework is coming) |

FLT's tick masks bits 12-14 off (`IN_MASK` 8FFFh since `RR_SIMVER` 31); NAV's tick reads 12-14
and acts on a RISING EDGE (6.2). A recording's input word is the whole u16,
so the .RRC carries every key as it is: a skirmish recorded with Enter held
across its first ticks has bit 14 in them and replays the same (run:
17.17). The whole key map is 17.5.

### 12.2 The tick is `tools/rrsim.py`

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* `RR_SIMVER` 22 - the stat block 22 (`plant`, `armour`, `drive`), the power rule and its routing (`proute`), armour on the hull after the shields, events 5-9 (19.2, 19.8). The reference kept today's bytes (`rrsim.LAYOUT` 21) until H2 switched FLT (19.16): the guest is at `RR_SIMVER` 23 since.

FLT's `TICK` is `rrsim.tick()` step for step, and leaves STATE's simulation
block identical to `rrsim.pack()` after every tick: the CRC-16 checkpoints
of a recording agree. The block's layout, the constants, the range table
and the ship and AI presets are written once, in rrsim.py: `rrsim.py emit`
generates `build/rrgen/rrsim.inc` for the assembler (never committed).
`RR_SIMVER` 10: the AREA THINGS - a kill leaves a debris FIELD in the
block (turned, moved, measured, aged, cleared by a jump), two loot draws at
the kill, and FRAME's explosion and field (12.10).
`RR_SIMVER` 9: the player's speed stops at 0 on the way through, and a new
press goes on (12.9: one byte, `thold`, in what was a spare).
`RR_SIMVER` 8 (Phase 2's state, 17.7): `W` in the block and re-squared by
the tick, the enemy-present flag and NO-ENEMY FLIGHT, the local object,
the SPAWN from the NAV block, the checkpoint over both blocks (12.8).
`RR_SIMVER` 7: the ALT mount, ammunition, missiles and flares in the bolt
slots, the beam's targeting area and the enemy's beam fired in its cone
(12.7); one missile's steer a cycle, in two halves; reortho in eleven stages
of at most three multiplies (12.5.2). (6: the player's turn of 12.5.1 - one
turn a tick at most, to a HELD axis, round robin, in half steps owed by the
ship's `turn_rate`. 5:
4 and the size curve's third tuning, merged. 4: the rules of 12.5 - 3: the
enemy's work spread over the three phases of a cycle, a bolt moving on
every other tick, and turns that are three shears on 16 bits - and the
four backdrop directions OUT of the block: they were never turned or read
by a tick, and the backdrops are cosmetic, 12.6. 2: four bolts, the
backdrop directions not turned by the tick, one loop that moves each bolt
and then tests its hit.)

### 12.3 STATE's map (`RRST_*`)

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* the RUN block grows to 1,824 bytes and `RRST_DSTAT` (44) follows `run_work` (19.6); H1 and H4.

| offset | what |
|---|---|
| 0 `RRST_SIM` | rrsim's state block (380 bytes at `RR_SIMVER` 31 - A3u's `putil`, `utim`; 377 at 30 - A3's `pheat`; 375 at 25, 360 at 10; room for **768**, up to the NAV block: `rrsim.py emit` refuses more) |
| 768 `RRST_NAV` | THE NAV BLOCK (17.7): NAV's simulation state, `RRNV_MAX` **256** bytes, inside the **1,024** the start state holds (`RRST_SIMMAX`). (384 and 128 inside 512 until `RR_ABI` 53: REGULUS-WEAPONS-PLAN 9.4) |
| 1024 `RRST_SCEN` | the scenario INIT sets up: db player ship, db enemy ship (0 fighter, 1 gunship, 2 raider), dw seed, db `RRSNF_SET`, db `RRSN_AREA` (12.6; cosmetic, in no recording). Clear (a zeroed STATE): fighter v fighter, seed 1, the default area. `RRSNF_NEW`: FLT's next TICK sets it up afresh and ticks nothing; `RRSNF_LOAD`: the same, then the blocks are the 1,024 bytes at `RRST_RSTART` (15.3); `RRSNF_SYS` (8): the set-up is a SYSTEM flight, `rrsim.new_system` - no enemy, the station `ARRIVE_HU` ahead, the NAV block left as NAV has it (12.8; the enemy byte is not read) |
| 1032 `RRST_CKTICK`, 1034 `RRST_CKCRC`, 1036 `RRST_CKN` | the checkpoint: every 256 ticks the sim's tick and rrsim's `checksum()` of the simulation block and then the NAV block (17.7), and a count. FLT copies the USED bytes of the two blocks at the tick and works the CRC out 16 bytes a tick |
| 1038 `RRST_FIGHTS`, 1040 `RRST_RESTART`, 1042 `RRST_SETUPS` | fights (spawns) begun since INIT; ticks until a finished fight restarts; setups (12.8.1) |
| 1056 `RRST_REC` | the input ring: dw records, db flags (`RRSRF_FULL`, `RRSRF_MID`), db player, db enemy, dw the seed `new_state` was given, dw ticks, dw `RRSR_T0` (the sim's tick at the segment's start), dw `RRSR_NCK` (checkpoints in `RRST_RCK`), then up to 1,024 records of (db hold 1..255, dw input word) from the segment's first tick. `rrsim.py ring DUMP` replays a ring from a fight's start |
| 4160 `RRST_RSTART` | the segment's START STATE: `STATE[0 .. 1024)` at `RRSR_T0`, both blocks where they lie (section 15.4, 17.14) |
| 5184 `RRST_RCK` | 128 x dw: the CRC of the block after 256 n ticks of the segment, n = 1.. |
| 5440 `RRST_SYS` | THE SYSTEM RECORD (17.2): the current system's, `RRSY_MAX` 512 bytes, constant while in it |
| 5952 `RRST_NPRIV` | NAV's derived scratch, 512 bytes: outside every CRC, rebuilt after any load (17.7) |
| 6464 `RRST_RUN` | the RUN block (18.17, 19.6): 1,860 bytes at `RR_ABI` 53, to 8,324 |
| 8336 `RRST_PRIV` | FLT's scratch, from the RUN block's end rounded up to 16 (`RR_ABI` 53: **derived**, `(RRST_RUN + RRRN_SIZE + 15) & ~15`), to STATE's end: 1,409 bytes, to 9,745 |

**STATE's size is DERIVED** (`RR_ABI` 53, 2.1): `tools/rrbudget.py --emit`
writes `RR_STATE_KB` into the spine's `rrlayout.inc` - FLT's scratch end
(rrflt.asm's `SCV` lines, read with `rrsim.inc`'s names) rounded up to the
next KB: **10KB** at `RR_ABI` 53 (9,745 used). The RUN block grows (missions,
factions: Phase 4b-5) and FLT's scratch and STATE follow it, with no number
kept; the gate fails only a STATE past its 64KB segment, WATCHES one past
40KB, and refuses a spine assembled with a stale `RR_STATE_KB`. (The plan's
9.4 proposed a fixed 12KB and `RRST_PRIV` 11,264; the owner's rule - take
what it needs, grow it when needed - replaced the reservation.)

A host that wants exact ticks sends `RRMB_HOST` 1, pokes `RRST_SCEN`,
reloads FLT (`RRMB_LOAD` `RRM_FLT`: INIT sets the scenario up) and steps
with `RRMB_STEP`, reading the block between steps.

### 12.4 What FRAME publishes

Every frame: `RRSF_EXT` set, `RRSC_SEQ` bumped, the light, the AREA's
backdrop (12.6: `RRSC_BD`, or a station as the object after the enemy), the
LOCAL OBJECT (12.8), the dust's motion, and the INSTRUMENT block (13.1).
Object 0 is the enemy (none while no enemy is present, and once it is
destroyed or has jumped out): its model, a level of detail by
range (near below `FL_LOD0` = 2,000 hu, which is 1 km; mid below 8,000), its
centre `(x, -y, z)` and basis `(X.x, -X.y, X.z)`, `-(Y.x, -Y.y, Y.z)`,
`(Z.x, -Z.y, Z.z)` - the simulation's frame is y UP and view space and a
compiled model's frame are y DOWN - and the range.

**With no enemy present** (12.8) the INSTRUMENT block says NO TARGET:
`RRSI_FLAGS` = `RRSIF_LIVE | RRSIF_NOTGT` (`RR_ABI` 11), `RRSI_MODEL`
0FFh, `RRSI_AI` 0, and every enemy field - its shields and hull and their
maxima, the range, the position, the far timer - 0, so the cockpit's
target side has nothing to show and can blank on the one bit; the RRSX
block's enemy rounds and flares are its stale preset's and are to be
ignored then. The E_SHDOWN comm needs an enemy present.

**The options** (5.3), applied by `fl_optap` at INIT and at `RRV_W1_OPTS`
(5.4) - FRAME reads none: `RRSC_FLAGS` is `RRSF_EXT`, with `RRSF_ILACE` when
`RRO_ILACE` is set (11.3.1), an immediate of FRAME's own that `fl_optap`
writes; `RRSC_NDUST` likewise.

**The dust.** `RRSC_NDUST` is 16, or 12 when `RRO_DUST` is set (`FL_NDUST`,
`FL_NDUST12`: the packet's first 12 of R3D's particles; the other four keep
their places in SCENE and come back where they were), and each packet carries what the ticks
since the last one did: `RRSC_MOVE` = the sum of `pspeed` over those ticks
>> 8 (half-metres), and `RRSC_YAW`, `RRSC_PITCH`, `RRSC_ROLL` = the turns
the player made, each `10430 >> k` for the shift `k` that turn used
(`turn_k` for a whole step, `turn_k + 1` for a half, 12.5.1: a radian in
1/65536 turn, shifted like the turn itself), positive for nose right, nose up and right wing down.
The tick accumulates them in FLT's scratch (`SC_dmov`, `SC_dyaw`, ...),
OUTSIDE the simulation block and its CRC; FRAME publishes and clears them,
and leaves `RRSC_DUST` and `RRSC_DSEED` alone.

**The lines** (at most `RRSC_MAXLINE`), projected with VID's focal lengths:
the crosshair (two, at the view's centre, ink hull 7); each live bolt inside
the view from its head to where it was two ticks before; and the beams fired
since the last packet (the tick ORs its events into `SC_fev`) - the
player's as two lines from the lower edge at a quarter and three quarters of
the view to the enemy when the beam LOCKED (`EV_P_BEAM_HIT`) and the enemy
is on the view, else to the crosshair: the true aim line is the nose, whose
far end is the view's centre, so a miss converges beside the ship and is
seen to miss; the enemy's (when it is on the view) from itself to the lower
edge's centre when it hit, else along its own nose `Z`: 4,096 hu, or to the
plane z = 16 when it comes at the viewer, projected (saturated at eight
focal lengths) and clipped to the view - it passes the cockpit by
(`rrsim.frame_ebeam`, `fl_ebeam`). Up to `RR_SIMVER` 6 every beam ended on
the enemy or on the cockpit's centre, hit or miss. A line is drawn in its
ink's DOT colour, and red's on CGA is colour 2, the wings' magenta, so shots
take inks whose dot is white on CGA and lit on Hercules: `beam` shade 0 for
the player's (cyan on a 16-colour card), `glow` shade 0 for the enemy's
(orange). The player's bolts leave the origin along the view axis, which
projects onto the crosshair, so FRAME draws them from a gun mount (24 hu to
a side by slot, 16 below the eye; cosmetic), and a tail still behind the
glass runs down the ray from the crosshair through the head to the lower
edge - a converging tracer.

**`RR_SIMVER` 10** (12.10): object 0 is also the hull of a ship just
killed, white, for its explosion's first ticks; the lines and marks gain
the explosions' fragments, the fields' pieces and the player's death
burst, after everything else; and the RRSA record (12.10.5).

**`RR_SIMVER` 7: the rest of the packet** (`rrsim.py frame_publish` is the
rule, word for word, and `FrameState` what FLT keeps between FRAMEs): a
missile is a MARK and a flare a mark at its point (`sun` shade 7), and R3D
draws them (11.3.2) - `FL_MKLINES` is 0 in `rrflt.asm`, `frame_publish`'s
`mklines=False`. (With 1 a missile was also drawn as a bolt's line and a
flare as a three-pixel bar: the stand-in until R3D drew the marks.) `RRSC_FLASH` (11.1): object 0 flashes
`FL_FLASHN` frames after a hit on it (`EV_E_SHIELD` or `EV_E_HULL` since
the last packet), counting down a frame. The cockpit's extras are the RRSX
block (13.1.1). Measured exact against the rule on MartyPC, CGA and
Hercules, bot-driven fights of every kind in lockstep: the block, the lines,
the marks, the flash and RRSX equal after every FRAME.

### 12.5 What a tick costs, and the rules that buy it

The tick runs about 2.4 times a displayed frame, and a frame has some
318,000 cycles of a 4.77 MHz 8088 for everything, so the budget is a
typical tick of 7,000 cycles, a turning one of 9,000 and a worst one of
13,000. **The worst tick is 16,020 in the model** (15,984 before 12.9's
thrust latch, which the measurements below predate) (`rrsim.py ops`:
gunship v gunship, four missiles in the slots, phase 1), **about 20,400
measured** of FLT's own (12.5.3): ~14.2k accepted, 2026-12-06 (the owner,
on 17.18's estimate; 12.5.3 found the estimate low); under 13,000 would
need a visible cut. MartyPC's cycle counter, fighter v gunship seed 5 driven by the host
(the median and 95th percentile over every tick of the run):

| | `RR_SIMVER` 2 | 3 |
|---|---|---|
| no input | 9,954 (p95 21,220) | 6,521 (p95 9,350) |
| pitch held | 13,745 (20,946) | 6,945 (10,875) |
| all three axes held | 18,922 (27,659) | 9,767 (12,618) |
| three axes and both mounts | 20,748 (30,026) | 10,807 (14,251) |
| a bot's fight, seed 7 | 13,805 (21,860) | 7,533 (10,998) |
| the worst tick seen | 53,737 (the checkpoint CRC) | 17,817 |

The scenario keeps four of the gunship's bolts in the air most of the time,
so it is near the worst a bolt can cost; in the bots' fights one or two are
live. The turning and worst rows are still over budget by some 8%: what is
left is the player's turn (four rotations and two a live bolt) and a hit
test that runs its four samples.

`RR_SIMVER` 3 changed these rules for it, each checked against `rrsim.py
sweep` (fight lengths, results, the fight band, bumps, the AI states) so
that fights keep their character and a passive player still loses:

- **Turns are three shears, with no fourth term** (`rot3`), and a bolt's
  velocity turns by two (`rot2`). The 48-tick re-orthonormalisation absorbs
  the basis's slow drift.
- **The enemy's position turns on its integer words**, as a bolt's does;
  the fence that keeps those words inside s16 is the range (`FENCE`, 29,000
  by `rlen`), one compare instead of three.
- **The enemy's work is spread over the cycle**: phase 0 turns its pitch,
  works out its velocity `E` for the cycle and fires; phase 1 turns its yaw
  and takes its view of the player, `T`, into the block; phase 2 decides,
  steering by `T`, and runs the timers and the re-orthonormalisation (now
  five stages of at most six multiplies; eleven of three since `RR_SIMVER` 7, 12.5.2). `E` is not turned by a player turn
  in between.
- **The enemy steers and aims its cone at the player itself**, not at a
  lead point in its own frame (four multiplies a decision); its turrets
  still lead their shot.
- **A bolt moves on every other tick** (bolts 0 and 2 on even ticks, 1 and
  3 on odd), two ticks' worth, testing its hit over the two-tick step, and
  **lives until a little past the range it was fired at** (`(range >> 5) +
  BOLT_SPARE`, never past the weapon's life).
- **The enemy's cooldowns, `hit_age` and `bump_cool` count on phase 2 by
  3**; the player's cooldowns still count every tick.

What FLT adds without changing a rule: every turn is inline code with its
addresses as immediates, one copy per pair of components; an aim with no
free bolt is not worked out; a bolt whose four samples are all past the hit
radius on one axis is ruled out without them; the checkpoint CRC is spread
over 18 ticks (12.3).

### 12.5.1 The player's turn (`RR_SIMVER` 6)

The owner's report: holding a turn, the dust "jumps, jumps, pauses,
jumps". Up to `RR_SIMVER` 5 an axis turned only on its own phase - pitch on
phase 0, yaw on 1, roll on 2 - in whole steps (`2^-turn_k` rad), so a held
axis turned on a third of the ticks, and a frame of two or three ticks held
one step or none: measured on CGA at 15.2 frames a second (the real 2-3
tick mix), a held yaw published 2,2,2,2,0 half steps frame after frame, a
zero every fifth frame.

The rule now (rrsim.py's header and `turn_rule()` are the authority):

- An axis is HELD when exactly one of its two bits is; `n` axes are held.
  With none, `tacc` = 0.
- The ship OWES `n x turn_rate / 256` half steps a tick: `owed = tacc + n
  x turn_rate`; it PAYS `min(owed >> 8, 2)` - one half step (shift
  `turn_k + 1`) or, with two owed, one whole step (shift `turn_k`) - and
  keeps `tacc = min(owed - pay x 256, 255)`.
- A paid turn goes to the first held axis at or after `tnext`, and `tnext`
  becomes the axis after it: a round robin among the held axes.

So there is still at most ONE player turn a tick - the worst case (all
three held) is the turn every tick it always was - and the enemy's phase
spread is untouched. A single held axis turns in half steps on two ticks
of three (the fighter, the gunship) or one of two (the raider), evenly
spread; two held axes owe 4/3 half steps a tick between them (the raider
1) and are paid in half and whole steps alternately; three are paid whole
steps every tick (the raider 1.5 half steps). Every held axis turns at the
ship's rate however many are held, as before. `turn_rate` is 64/3 x the
bits the old duty had set: the same rate.

| ship (player) | `turn_k` | was: duty | deg/s per axis | now: `turn_rate` | deg/s per axis |
|---|---|---|---|---|---|
| fighter | 4 | `FFh` | 43.45 | 171 | 43.54 |
| gunship | 5 | `FFh` | 21.73 | 171 | 21.77 |
| raider | 4 | `EEh` | 32.59 | 128 | 32.59 |

`turn_duty` is the ENEMY's rule only (a player preset leaves it 0); an
enemy preset carries the `turn_rate` its duty equals (128, 107, 107) for
SHL's bar. The two state bytes are the old spares: `tnext` at 15, `tacc` at
27; `turn_rate` is the stat block's last byte.

Measured on MartyPC (os8088_5150_cga_gla, fighter v gunship, the 6.5 bench
host-stepping 2-3 ticks a frame as the game's 15.2 frames a second do, a
held yaw, 120 frames; half steps a frame):

| | frames of 0 / 1 / 2 / 3 half steps | per tick of the frame: mean, spread |
|---|---|---|
| `RR_SIMVER` 5 | 24 / 0 / 96 / 0 (2,2,2,2,0 ...) | 0.668, 55% |
| `RR_SIMVER` 6 | 0 / 48 / 71 / 1 (2,2,1,2,1 ...) | 0.669, 28% |

Pitch and yaw held together: no zero frames on either axis (before: one in
five on each), spread 34-39% (55%). What it costs, the 6.5 bench on CGA
with the EMPTY area, two ticks a frame (thousands of cycles a frame, mean /
worst tenth):

| input | 2 ticks: before | after | a frame: before | after |
|---|---|---|---|---|
| yaw held, both mounts | 14.4 | 17.5 | 312.4 / 380.2 | 315.4 / 386.7 |
| three axes, both mounts | 18.9 | 19.6 | 321.9 / 383.4 | 322.5 / 385.7 |
| the bad scene's input (6.5) | 16.2 | 19.2 | 318.7 / 382.9 | 320.2 / 388.3 |

A single held axis now turns on twice as many ticks (+1.6k cycles a tick
while it is held: the turns themselves, inherent in turning more often);
the rule's own code is ~370 cycles a tick with any axis held (three axes,
which turned every tick before too: +0.7k a frame). About 1% of a frame at
the mean, under 2% in the worst tenth. `rrsim.py ops`' worst-case tick
estimate: 12,928 -> 13,288.

### 12.5.2 `RR_SIMVER` 7's cost

What Wave 7 adds to a tick: the ALT mount's and the flare key's tests, the
second event word, the player's seeker (a cone test on phase 2), the
missile's steer (one a cycle: an aim of a DIV on phase 0, a turn of three
multiplies on phase 1), a slot's kind tests, and on phase 2 the enemy's
seeker and flare. To pay for it, the rules moved:

- **reortho in eleven stages of at most three multiplies** (12.2; five of six
  before), carrying a dot product or a norm in `rtmp`; the whole set every
  16 cycles still. The world's orientation `SC_W` (12.6) followed: a stage
  every fourth FRAME, (count >> 2) & 15 < 11, its carry beside it
  (`SC_wrt`) - until `RR_SIMVER` 8 put `W` in the block (12.8).
- **the steer in two halves** on phases 0 and 1, never on phase 2 (where
  the enemy decides, seeks and flares), one missile a cycle;
- **the player's seeker on phase 2 by 3**, the enemy's beside it;
- `rrsim.py ops` no longer bills three multiplies to step 8's motion: they
  moved to phase 0's `E` in `RR_SIMVER` 3 and the model kept both (-540 a
  tick, a model correction, not a saving on the guest).

`rrsim.py ops`, the worst case (all three axes turning, both mounts and the
flare key held, the enemy turning and deciding, four live slots):

| four live slots | `RR_SIMVER` 6 | 7 |
|---|---|---|
| four bolts (the old worst case) | 13,288 (phase 0) | **12,932** (phase 0) |
| two bolts, two missiles | - | 14,492 (phase 2: an enemy flare, its decoy draws and a bolt replaced, beside the seekers) |
| four missiles | - | 14,492 (phase 1: a steer's turn beside the view) |

So the old worst case is back under the 13,000 budget, and a tick with
missiles in the air and a flare dropped is some 11% over it. The ticks
that carry missiles are few (two to four rounds a side a fight).

MartyPC, the 6.5 bench on CGA, the EMPTY area, two ticks a frame, 237
frames (thousands of cycles; the bench's input holds the ALT key on half
the frames, which fires the fighter's missiles now and fired its bolt
before):

| | `RR_SIMVER` 6 | 7 |
|---|---|---|
| 2 sim ticks, mean / worst tenth | 19.1 / 19.7 | 20.0 / 21.2 |
| W1.FRAME | 7.7 / 10.0 | 9.3 / 13.0 |
| a frame | 321.3 / 381.3 | 321.2 / 384.7 |

The cost is the missiles': over the first 80 frames, while the three the
fighter launches are in the air, the two ticks cost 2.9k to 4.4k more and
FRAME 1.2k to 5.8k more (a missile is a line AND a mark); after them the two
ticks cost 0.3k to 1.4k LESS than `RR_SIMVER` 6's (the reortho split, no
bolt in the air). Before the terminal rule (12.7) the bench's missiles
orbited its pinned target for 280 ticks and the two ticks cost 22.4k.

### 12.5.3 The worst tick (2026-12-06)

17.18 left the worst tick at 15,608 in the model and offered the owner (a)
a restructure that changes nothing the player sees or feels, estimated at
~14,200, or (b) under 13,000 by a visible cut (three live slots, or a
slower three-axis turn). **The owner chose (a): "Optimizing for 14.2k
seems fine for now."** What (a) turned out to be:

**The model's worst was not the worst.** `ops` quoted the fighter only; it
now runs every pair of ships (the player's `turn_k` sets the turn's shift
bits, its mounts what it spawns) and names the tick: before this work the
worst was **16,556** (gunship v gunship, four missiles, phase 1), not
15,608. MartyPC, the same state driven tick by tick on CGA (FLT's own
cycles, single-stepped so an interrupt is not counted): **22,857** (phase
2) - the model underbills the guest by about a third, most of it on the
spawn paths and phase 2's inline code.

**What was done - every change is a COST rule, no bit moves** (`RR_SIMVER`
stays 8; the four recordings replay unchanged; `sweep` is identical):

| change | model, worst tick | measured, worst tick (CGA, FLT's own) | the mean | risk |
|---|---|---|---|---|
| the tick's SLOT MEMO (`SLOTS_FULL`, FLT's `SC_full`): between a tick's first spawn and its last nothing frees a slot, so a search that found none is remembered for the tick - a held key failing on four live slots costs a test from its second try on | -536 (with the next row) | -2,750 (with the next two) | +0 (cleared by `SC_dbit`'s word store) | none: the memo is negative only and dies with the tick |
| `spawn_special` in ONE pass (the first free slot, else the least-life bolt seen) | (above) | (above) | -21 a tick in a bot's fight | none: the same slot (the first of equals) |
| `fl_zero` stops re-zeroing `SC_zero` (zeroed by `fl_setup`, written by nothing) | not billed | ~-250 a spawn | small | none |
| the model bills the enemy turret's aim only when a slot is free (FLT's order since `RR_SIMVER` 3) | phase 0 -1,356 | - (a model correction) | - | none |

Model: **16,556 -> 15,984** (phase 1: the player's turn with four live
slots, the view, a missile's turn and a failed spawn; phase 0 14,096,
phase 2 15,304). Measured, CGA, FLT's own cycles, worst of 30 ticks of each
slot mix (gunship v gunship, the `ops` state written before every tick):

| slots | before | after |
|---|---|---|
| four missiles | 22,857 | 20,108 |
| two and two | 21,159 | 20,208 |
| four bolts | 20,727 | 20,448 |

The whole tick verb with interrupts and the spine's dispatch: 23-24k;
Hercules the same to a percent. A natural fight (gunship v gunship, all
three axes, both mounts and the flare key held from the first tick, 400
ticks): mean 16.2k -> 15.9k a tick, worst 25.8k -> 23.5k (the tick that
starts the 256-tick checkpoint's copy, with an interrupt in it). The 6.5
bench (CGA, area 6, two ticks a frame), where the slots are rarely full:
21.68k -> 21.71k mean, 25.44k -> 25.05k worst tenth: unchanged.

**What was evaluated and NOT done** (17.18's levers, each measured
against the model and the frame):

- **`W` as two vectors**, `WZ = WX x WY` worked out where read: -300 a
  turning tick (one `rot3` of three), but FRAME needs `WZ` every frame
  for the area pick and NAV for its view (6 multiplies each, ~1,200
  cycles): a turning frame (2.4 ticks) saves ~700 in the tick and pays
  ~2,400 outside it - the frame gets SLOWER - and the block changes under
  NAV. Rejected.
- **`W` turned by `rot2`**: -64 a vector. Over 20,000 ticks of three-axis
  turning `W` strays from the orientation the enemy and the slots are
  turned by - 2.5 degrees (gunship) to 90 (fighter) - and from unit length
  by 2.5% to 7% between re-squarings (`rrsim.py drift` holds 1%): the
  backdrop would slide off the enemy. Rejected (visible).
- **The slots in the WORLD frame**: a turn no longer turns them (-2,300 a
  turning tick, four slots), but every moving slot then needs the player's
  displacement in the world (3 multiplies a tick), every hit test and
  missile aim against the enemy its place in the world (9 a tick), every
  enemy shot its place and aim turned out of the player's frame (18), and
  FRAME every live slot turned in (9 to 18 a slot): the worst tick gains
  ~2,000 back and more, FRAME ~10k a frame. A net loss. Rejected.
- **Moving work between phases**: the model says phase 1 is the worst, the
  guest phase 2 (decide's code and the timers cost more than they are
  billed); a move that helps one hurts the other. Not done.

So the honest worst is **15,984 in the model, ~20,400 on the guest** (both
before 12.9's thrust latch: +36 in the model, not re-measured); the
~14.2k the owner accepted was 17.18's estimate of a model that saw only the
fighter. Under 13,000 still needs (b), and against the guest's own count
more than (b): the model's 13,000 is about 17,000 measured.

### 12.6 Areas and their backdrops

An AREA (COMBAT-PLAN 4.11) holds up to four backdrops at fixed directions on
the sky. They are COSMETIC: nothing in the simulation reads them, so they
are not in the block (`RR_SIMVER` 4) and no recording carries the area
(`RRSN_AREA` is the scenario's, 12.3). `tools/rrsim.py`'s `AREAS`,
`Orient` and `area_packet` are the rule, word for word, and `rrsim.py emit`
writes FLT's table (`fa_tab`, `fa_neb`) and SHL's names (`fa_names`).

- **The orientation.** `W`: the world's x, y and z axes in the player's
  frame, s2.14 - IN THE BLOCK since `RR_SIMVER` 8 (`WX`, `WY`, `WZ`; 12.8),
  FRAME reading it as `SC_W`. It is the identity at every setup, and every
  player turn turns it exactly as it turns the enemy's X, Y and Z
  (`FL_TURN`'s last loop: three `rot3`s), and the TICK re-squares it (12.8).
  Up to `RR_SIMVER` 7 it was FLT's scratch and every fourth FRAME ran a
  stage of the re-orthonormalisation on it - a frame count, which differs
  between machines, so it could not decide anything.
- **An item** is a kind (sun, planet, nebula, station), an AXIS of the
  world (+x, -x, +y, -y, +z, -z) optionally tilted toward a second axis by a
  shift, a radius (tangent 4.12) and inks. Its direction is a column of W
  plus a shifted column: **no multiply places a backdrop**.
- **FRAME's pick**: the item with the greatest view z; published when that
  z is at least `FA_ZMIN` (10,240, some 51 degrees off the nose), else
  nothing. A sun or a planet is one blob; a planet's night direction is
  away from the area's light axis L ACROSS THE EYE LINE d, in the disc's
  own frame (`rrsim.night_vec`, s = `(L . d) >> 14`; *The lit side is the
  world's*, 17.9 - it was `-L.x`, `L.y`, `SAR 7` until 2026-12-07); a nebula is its
  template's four blobs, each the item's direction plus shifted multiples of
  the two other axes (shifted once a frame); a STATION is an object after
  the enemy (the station model at its level, the world's axes as its basis,
  its range word setting the scale, `0FFFFh` the floor size), and with no
  enemy object 0 holds the place (model `0FFh`, z 0, so SND locks on
  nothing).
- **The rule that only one is ever in view** (`rrsim.area_check`, run at
  emit): every pair of an area's items is further apart than twice the
  widest view's circumscribed half-angle (37.9 degrees, CGA's) plus both
  angular radii (a sun's flare doubles its own; a nebula's is its blobs'
  spread; a station's is taken as 6 degrees). It is why a planet's radius
  is 520 (7.2 degrees) and a sun's 170.
- **The areas**: SHL offers the first five - `EMPTY`, `PLANET` (a planet
  and its sun), `STATION` (a station and a planet), `SUN+NEB`, `SYSTEM`
  (all four kinds; the default, and a zeroed STATE's) - and four more exist
  for the frame benchmark (6.5): one kind on the four horizon axes, so one
  is in view most of the time while the player yaws (they break the rule
  above on purpose and are not offered).

What FRAME's part costs, measured (6.5): W1.FRAME rose from 7,700 cycles a
frame (EMPTY) to some 10,800 (a sun or planet), 11,700 (a station) and
17,300 (a nebula).

### 12.7 Weapons, ammunition, missiles and flares (`RR_SIMVER` 7)

The owner's Wave 7 (COMBAT-PLAN 10): a beam that misses is SEEN to miss, a
primary and an ALT weapon on every ship, a tracking missile, flares.
`tools/rrsim.py`'s header is the rule word for word; this is its summary.

**Mounts.** A ship's `w[0]` is its PRIMARY (Space, `IN_FIRE1`), `w[1]` its
ALT (Ctrl or X, `IN_FIRE2`). A mount whose preset `ammo` is 0 draws on the
ship's ENERGY (the one pool, `energy` a shot); one whose `ammo` is not 0
starts a fight with that many ROUNDS (`pammo[n]`, `eammo[n]`, in the block)
and spends one a shot, refusing at 0 (`EV2_DRY`). A missile sits on the alt
mount only (`rrsim.py emit` asserts it).

**The beam's TARGETING AREA.** A beam LOCKS - and a lock is a hit - when the
target's centre is within its apparent radius PLUS the weapon's `area` of
the aim axis, in normalised view units (u = x / z x 1024; the view's
half-height is 512): `d x 1024 <= (((A(r) x hit_radius) SAR 5) + area) x z`.
The area JOINS the ship's own size (an upgrade that widens it is one byte of
the weapon record); 0 is the old rule, the crosshair on the ship's disc. A
lock is drawn to the ship, a miss along the true aim line (12.4). The
player's beam fires on its key whatever it aims at; the ENEMY's now fires
when the player is inside its profile's cone (`fire_tol`, the bolt's) and
hits only inside its lock, so it too misses (up to `RR_SIMVER` 6 it fired
only on a hit).

**The LOCK.** The player's seeker, on phase 2, counts `plock` up by 3 to
`LOCK_T` (18: six cycles, half a second) while the enemy - as step 9 saw it
- is inside the alt missile's cone (`max(|x|, |y|) < z SAR lead`, `lead` 3:
about 7 degrees), inside its `range` and while a round is left; anywhere
else `plock` is 0 (`EV2_LOCK` on the tick it locks). On phase 2 because a
test every tick cost a third of a cone test a tick for nothing a player can
feel (12.5.2). Chosen over "instant inside the
targeting area" because a lock that takes holding is a skill and a thing a
cockpit can show (RRSX's lock and count), and it costs one cone test a tick.
The enemy's `elock` is the same test on T, on phase 2, counting by 3
(`EV2_ELOCK`).

**The MISSILE.** The alt key with the lock: a missile at the origin flying
the nose at `(speed << 8) + pspeed`, a round spent, `plock` 0 (no lock:
`EV2_NOLOCK`, nothing spent). The enemy's: in a FIRING state on phase 0,
mount 0 not having fired, `elock` = `LOCK_T`, then ONE DRAW below the
profile's `msl_ch` (sparing: 24, 40, 16 of 256 a decision), flying at the
player itself (the turret's aim without a lead). In flight it moves as a
bolt and steers: ONE missile a cycle, in two halves - on phase 0 the first
live missile at or after `mnext` (a round robin) takes its AIM, `aux` = q =
`(speed << 14) DIV rlen(D)` for D its target less its position; on phase 1
that slot TURNS: `vel[c] += clamp((D[c] x q) SAR 6 - vel[c], +-((speed <<
8) SAR MSL_TURN))` - pure pursuit, its turn limited per axis (one missile
in the air steers every 3 ticks, two every 6) - and TERMINAL, unlimited
(`+-(speed << 8)`, a full re-aim) once `q >= MSL_QTERM` (1,024: the target
within `speed x 16` hu), so a missile that overshoots a slow target turns
back onto it rather than orbiting it at its turning circle (it did, on the
6.5 bench's pinned target, until this rule). Its target is the opponent,
or a flare (below). Its hit is a bolt's test with `MSL_FUSE` (24 hu) for
the bolt's 16, `dmg` to shields then hull (`EV2_MSL_E`, `EV2_MSL_P`); its
life out, `EV2_FIZZLE`. An enemy missile chasing the player within
`MSL_NEAR` on every axis after its move: `EV2_NEAR`.

**FLARES.** F with a flare left and `pfcool` 0: a flare at the origin with
velocity 0 - it stays where it was dropped in the world, so the ship flies
on from it - life `FLARE_LIFE`, `pfcool` = `FLARE_COOL`. The enemy drops one
on phase 2 (after its seeker, unless frozen) when it has one, `efcool` is 0
and a player missile chasing it is within `FLARE_R` of it on every axis. A
dropped flare DECOYS: every live missile chasing the dropper, slot 0..3 in
order, takes ONE DRAW; under `DECOY_CH` it chases the flare from then on (its
flags' bits 3-5), spends itself on it within `FLARE_FUSE` (`EV2_FIZZLE`) or,
the flare gone, flies straight.

**The slots.** Missiles and flares live in the four bolt slots (`flags`:
bit 0 the owner, bit 1 a missile, bit 2 a flare, bit 3 decoyed, bits 4-5
the flare's slot; `aux` the steer's q), so a player turn costs what four
live bolts always did. A missile or a flare with no free slot takes the
BOLT slot with the least life (the first of equals; never a missile's or a
flare's); with none it is not launched and nothing is spent.

**The second event word** `events2` (`EV2_*`): `P_MSL`, `E_MSL`,
`P_FLARE`, `E_FLARE`, `MSL_E`, `MSL_P`, `DECOY`, `FIZZLE`, `LOCK`, `ELOCK`,
`NEAR`, `NOLOCK`, `DRY` - in the block, and ORed between FRAMEs into RRSX.

**The numbers** - ONE table, `rrsim.py`'s weapons table, first numbers and
not a balance pass:

| | player | enemy |
|---|---|---|
| beam `area` | 16 (two CGA pixels) | 24 |
| missile: dmg, cool, range, speed, life, cone, rounds | 40, 36 ticks, 4,096 hu, 24 hu/tick, 200 ticks, `lead` 3, 3 (the gunship 4) | 32, 120 ticks, 4,096 hu, 22 hu/tick, 200 ticks, `lead` 3, 2 |
| who carries one | fighter, gunship (the gunship's beam is gone) | fighter, gunship |
| the raider's alt | its bolt gun, on energy | the same |
| flares | fighter 3, gunship 4, raider 5 | 2, 3, 3 |
| `msl_ch` (/256 a decision, locked) | - | fighter 24, gunship 40, raider 16 |
| `LOCK_T` 18, `MSL_TURN` 2, `MSL_QTERM` 1,024, `MSL_FUSE` 24, `MSL_NEAR` 1,536, `FLARE_LIFE` 72, `FLARE_COOL` 18, `FLARE_FUSE` 32, `FLARE_R` 1,280, `DECOY_CH` 160 | | |

What it did to the fights (`rrsim.py sweep`, 8 seeds, the bot now using the
alt mount and flares): every pairing ends as it did (the passive player
still loses every fight; the raider still escapes the fighter and the
raider), the fighter's fights run longer (its bolt became three missiles:
fighter v fighter 40 s -> 67 s, v gunship 33 s -> 80 s), the raider's are as
they were.

### 12.7.1 ARMS A0: the contract for eighteen weapons and seventeen utilities (`RR_SIMVER` 25, `RR_ABI` 53)

The owner's picks (REGULUS-WEAPONS-PLAN sections 9-12; the later section
wins) written down before any of their mechanics is built. **What A0 BUILT**:
the STATE re-layout (12.3), the weapon record's `split` byte and kind bits
(12.7.2), the ONE weapon table with the three weapons that existed as its
rows (12.7.3), the slot's MOUNT bit and the per-weapon fuse, lock, turn and
pierce read from the record (12.7.2), the class fits of plan 9.3 for the
weapons that exist (12.7.3), the fitted-ship record v4 and the ARMOURY
(12.7.4, 19.6), the save v4 (19.7), the utility table (12.7.6), the guest's
generated table (12.7.7), the fence's fit rules. **What A0 did NOT build**
(each named with its wave): SPLIT's damage rule (A1), every `fx` (A2, A3,
A6), the guns' tracer dots (A2), HEAT and DRAW and the gauge's weapon source
(A3; the gauge field is the cockpit wave's, `RR_ABI` 45), the racks' refill
from the reserve, `EVT_RELOAD` (A3), every utility's effect (A3u, A4), the
PARTS screen, swaps, upgrades bought and the ARMOURY's items (A4), fuel
(F1, F2).

### 12.7.2 The weapon record (`WEAPON22` + `split`, 12 bytes, `FSW_*`)

| at | field | meaning |
|---|---|---|
| 0 | `kind` | bits 0-1 the ENGINE kind (`WK_NONE` 0, `WK_BEAM` 1, `WK_BOLT` 2, `WK_MSL` 3); bits 2-4 the **FX** (below); bit 5 **`WK_GUN`** (hitscan on rounds, drawn as tracer dots: A2); bits 6-7 0. Every reader masks `WK_MASK` 3 |
| 1 | `dmg` | damage a hit |
| 2 | `cool` | ticks between two |
| 3 | `energy` | a shot's energy (ARBALEST: a drawing tick's; CORONA: the least it fires on) |
| 4 | `range` | x 128 hu: no fire, no lock at or past it |
| 5 | `speed` | a bolt's or a missile's, hu a tick |
| 6 | `life` | a bolt's or a missile's, ticks (a missile's EVEN: it moves two ticks at a time) |
| 7 | `lead` | a bolt: the turret's lead shift; a missile: **high nibble its TURN shift** (was `MSL_TURN` 2), **low nibble its seeker cone**; a beam with an fx: the fx's parameter (HEAT a shot, DRAW's full draw in ticks, ARC's arc: 0 the front hemisphere, 255 all round, n a cone `|x|,|y| < z >> (n - 1)`) |
| 8 | `ammo` | the **RACK**: rounds ready at a fight's start (0: on energy) |
| 9 | `area` | a beam's targeting area (view units); **a bolt's FUSE** (hu added to the target's radius, was `BOLT_FUSE` 16); **a missile's LOCK** (ticks of the cone to a lock, was `LOCK_T` 18) |
| 10 | `pierce` | /256 of the target's armour a hit ignores (19.2.1) |
| 11 | **`split`** | two signed nibbles: high vs SHIELDS, low vs HULL - that part of a hit x (8 + v) / 8; **applied since A1** (`RR_SIMVER` 27, 12.7.9) |

**FX**, by engine kind (0 none): a beam or gun - 1 HEAT (VIGIL, CRESSET),
2 DRAW (ARBALEST), 3 ARC (WARDEN, SCEPTRE), 4 NOVA (CORONA), 5 BURST
(FOWLER); a missile - 1 PAIR (STARLING), 2 EMP (PALL), 3 TRUE (LODESTONE).
An fx is read by the wave that builds it and by nothing before: ARC and
BURST since A2 (12.7.10; WARDEN, the ATLAS's stock gun, is self-aimed).

**The slot's MOUNT** (`FK_MOUNT1`, a slot's flags bit 6): set on a bolt or
a missile fired by mount 1. A slot's PIERCE is its mount's (`slot_pierce`;
`RR_SIMVER` 23 took the first mount of its kind) and a bolt's FUSE its
mount's `area`. A missile's LOCK and TURN are its owner's alt mount's (a
missile sits on the ALT only); `RRSX_LOCKT` is the player's alt's own lock
(`rrsim.lock_t`: `LOCK_T` for an alt that is not a missile). `MSL_FUSE`
stays a constant. FLT reads every one of these from the stat block's
record; the constants `LOCK_T`, `MSL_TURN` and `BOLT_FUSE` survive only as
the values the table gives today's three.

### 12.7.3 THE WEAPON TABLE (`rrship.WEAPONS`, ids 1..18)

One row a weapon: name (10), label (3), FORM (`WT_BEAM`, `WT_GUN`,
`WT_BOLT`, `WT_MSL`, `WT_AUTO`), mount SIZE (L 0, M 1, H 2), mass (t, in
the hold), value (CR), the engine record (12.7.2), its RACK (= the record's
`ammo`) and its RESERVE in racks, flags (`WF_GAUGE` 1 heat or draw, at most
one fitted; `WF_RARE` 2 a chain's; `WF_LOOT` 4 wrecks only; `WF_LARGE` 8),
the shop tier, a round's price. Numbers are the plan's first pass (its 2.x,
9.2, 9.6, 10.3, 12.5) unless the row says otherwise.

| id | weapon | form, size | dmg / cool / energy / range, the rest | rack x (1 + racks) | fx |
|---|---|---|---|---|---|
| 1 | FLINT | beam L | 2/14/9/20, area 14 (the WREN's beam, exactly) | - | |
| 2 | SAKER | bolt M | 18/24/20/40, speed 32, life 150, lead 5, fuse 16 (the MASTIFF's bolt, exactly) | - | |
| 3 | LURCHER | missile L | 40/36/0/32, speed 24, life 200, turn 2, cone 3, lock 18 (today's missile, exactly) | 3 x 4 (a class's stock rack is its own) | |
| 4 | VIGIL | beam M | 2/4/3/16, area 10, heat 8, split +2/-2 | - | HEAT |
| 5 | LONGSHANKS | beam M | 18/72/30/40, area 6, pierce 32 | - | |
| 6 | THRESHER | gun M | 2/4/0/20, area 20, pierce 32, split -2/+2 | 240 x 4 | |
| 7 | FOWLER | gun M | 10/24/0/8, cone lead 2, pierce 16, split -2/+2 | 40 x 4 | BURST |
| 8 | WARDEN | gun M | 2/6/0/18, the front hemisphere | 240 x 5 | ARC |
| 9 | SERPENTINE | bolt M | 22/30/30/32, speed 28, life 140, fuse 16, split +4/-3 | - | |
| 10 | STARLING | missile M | 14/54/0/24, speed 30, life 120, turn 1, cone 2, lock 9 | 8 (four salvos) x 3 | PAIR |
| 11 | ROOK | missile H | 120/144/0/40, speed 14, life 254, turn 3, cone 3, lock 36, pierce 128, split -4/+4 | 2 x 3 | |
| 12 | PALL | missile M | 30/72/0/32, speed 26, life 200, lock 18, split +7/-8 | 2 x 4 | EMP |
| 13 | CRESSET | beam M | 3/6/4/8, area 40, heat 12, split +2/0 | - | HEAT |
| 14 | ARBALEST | beam M | 6/18/1/32, area 10, full draw 64, pierce cap 128 (cool and area first-pass, no plan figure) | - | DRAW |
| 15 | CORONA | beam M, rare | -/180/200/16 | - | NOVA |
| 16 | SCEPTRE | beam M, loot | 3/8/10/20, all round | - | ARC |
| 17 | LODESTONE | missile M, rare | 50/48/0/40, speed 26, life 254, lock 18 | 3, no reserve (a round back a jump) | TRUE |
| 18 | THISTLE | auto L | 1 to a ship inside 800 hu (`area` x 16), a missile inside `range` x 128 killed under `lead` 208/256, cool 18, 6 energy | - | (the UTILITY's numbers) |

ROOK's and LODESTONE's life is 254, not the plan's 255 (a missile's life is
even). STARLING's rack is 8 missiles (four salvos) and its reserve two
racks: the plan's "rack 4 salvos, reserve 8" read in rounds.

**A mount's record** is `rrship.weapon_rec(id, upgrades, tuning, rack)`:
the row, an enemy's tuning, the rack, then the two upgrades in order
(12.7.5), then the class's `dmg_bonus` and the caps (19.3). **The ENEMIES**
(`ENEMY_FITS`) are rows too: the fighter FLINT (5/9/8/22, area 24) and
LURCHER (32/120, speed 22, rack 2); the gunship SAKER (19/21) and that
LURCHER; the raider FLINT (5/9/8/20, area 24) and SAKER (16/32/26/36, speed
38, life 120). FLT's `fs_eship` blobs are generated from them; `rrsim`'s
`ENEMY_SHIPS` are held equal to them byte for byte.

**The class fits** (plan 9.3, 10.3, 11.1; the class table's `fit`, `mounts`,
`uslots`, `large`, `util`):

| class | mounts (GUN, ALT) | GUN | ALT | utility slots: stock |
|---|---|---|---|---|
| WREN | M, L | FLINT | LURCHER, rack 2 | 1: empty |
| KITE | L, L | FLINT + RATE 1 | LURCHER, rack 2 (was a bolt) | 1: COURSER |
| CORSAIR | M, M | FLINT + RATE 1 + RANGE 1 | LURCHER, rack 3 | 1: empty |
| MASTIFF | H, M | SAKER | LURCHER, rack 3 (was 4) | 1: empty |
| PILGRIM | M, L | FLINT | LURCHER, rack 2 (was a bolt) | 2: THISTLE, empty |
| ATLAS | M, H | WARDEN (self-aimed since A2) | EMPTY (was a bolt) | 2: THISTLE, empty |
| LANTERN | L, L | FLINT (was its own beam) | LURCHER, rack 2 (was a bolt) | 2: FETCH, COURSER |
| MAGPIE | M, M | FLINT (was its own beam) | LURCHER, rack 2 | 2: GLEANER, empty |

So the WREN flies exactly as before; the CORSAIR's and KITE's beams differ
from their tuned beams by FLINT's energy 9 and area 14; the MASTIFF's rack
is 3; KITE, PILGRIM, LANTERN, MAGPIE, ATLAS fly the plan's fits. The
utilities do nothing yet (A3u, A4). Flares are unchanged (plan 10.3's flare
counts are A3's).

**The fit rules** (`rrship.mount_ok`, `util_ok`, `gauge_ok`; the spine's
fence holds the first two): a weapon sits on a mount of its size or larger;
a missile on the ALT only; an AUTO on no mount; a utility in a slot the
class has, THISTLE (`UF_LARGE`) only on a large hull (PILGRIM, ATLAS); at
most ONE gauge weapon fitted (the PARTS wave refuses a second).

### 12.7.4 The FITTED SHIP: the ship record v4 (40 bytes, `RRSH_*`)

`RRRN_SHIP` (26) in the RUN block, saved. Offsets 0..23 are v3's.

| at | field | |
|---|---|---|
| 0 | db `set` | 1 written by a save; 0 a fresh ship |
| 1 | db `class` | |
| 2, 4, 6 | dw hull, shield, energy | |
| 8 | db x 2 **racks** | rounds ready, by mount (v3's `ammo`) |
| 10, 11 | db flares, db route | |
| 12 | db x 6 `parts` | **0 GUN, 1 ALT: a WEAPON id** - 0 the class's STOCK fit (its weapon, its stock upgrades and rack: the record's upgrade bytes for that mount are NOT read), `0FFh` EMPTY, else that weapon with its own two upgrade bytes and the weapon's rack; 2 PLANT, 3 DRIVE, 4 ARMOUR, 5 SHIELD: a PART id (0 stock) |
| 18 | db `brk` | breach thresholds taken |
| 19 | db **`jfuel`** | JUMP fuel (wave F1; 0 until it lands) |
| 20 | dd `hdmg` | the breached cells |
| 24 | db x 2 **`util`** | the UTILITY slots: 0 the class's stock, `0FFh` EMPTY, else a utility id |
| 26 | db x 8 **`upg`** | UPGRADES (12.7.5), two each: the GUN mount's (26, 27), the ALT's (28, 29), the SHIELD part's (30, 31), the PLANT part's (32, 33) |
| 34 | dw x 2 **`rsv`** | the RESERVES: rounds by mount |
| 38 | db **`sfuel`** | SUBSPACE fuel (F1) |
| 39 | db 0 | |

**What writes it on the guest at A0**: SHL's `sh_ship` as before, and at the
FIRST save of a run (`set` 0) the stock fit's reserves (`rrshp_rsv`,
generated): so a fresh ship's record names its stock (0s) and its reserves.
Nothing writes a weapon id, an upgrade or a utility id yet (A4). The fence
(19.7.2) checks the mounts and the utilities by the fit rules; it reads no
upgrade byte and no reserve (A4 fences them where it reads them: a reader
clamps a reserve to its weapon's).

**What the PARTS rows read** (for the STN screens, A4): the mounts at 12
and 13 (a `WEAPONS` id; 0 means the class's `fit` entry, `0FFh` EMPTY), the
mount's upgrades at 26 + 2n, its rack at 8 + n and its reserve at 34 + 2n;
the four parts at 14..17 with the SHIELD's upgrades at 30, 31 and the
PLANT's at 32, 33; the utilities at 24, 25. The names, sizes, forms and
values are `rrarms.inc`'s (12.7.7).

### 12.7.5 Upgrades, items, the ARMOURY and the swap fee (plan 12.3)

**An upgrade** is a byte, `(stat << 4) | grade` (grade 1..3; 0 none), and
BELONGS to the weapon or part it was bought onto - two stats each, a
higher grade of a stat it has replacing the lower; never an item once
installed, never moved. A weapon's stats (`UP_*`): 1 RATE (`cool x (8 - g)
/ 8`), 2 POWER (`dmg x (8 + g) / 8`), 3 SHIELD-BREAKER (split's high nibble
+ 2g), 4 HULL-BREAKER (low nibble + 2g; neither on PALL), 5 EFFICIENCY
(`energy x (8 - 2g) / 8`), 6 MAGAZINE (the RESERVE + g racks, never the
rack), 7 PIERCING (+ 32g), 8 RANGE (`x (8 + g) / 8`), 9 VELOCITY (`speed x
(8 + g) / 8`, a bolt to 64), 10 SEEKER (lock `x (4 - g) / 4`, the cone one
step wider at 3), 11 FOCUS (a beam's or gun's area + 4g, a bolt's fuse +
8g; **grade 2 at most**, plan 11.6), 12 COOLANT (heat a shot - g). The
SHIELD part's: 1 CAPACITY (`shield_max + 25g`), 2 REGULATOR (`shield_delay x
(8 - g) / 8`); the PLANT part's: 1 OUTPUT (+1 at grades 2 and 3), 2 STORE
(`energy_max x (8 + 2g) / 8`). Integers, floors, in the record's order,
before the class bonus. A part's value is 200 x grade squared CR.

**Items.** Every weapon but the AUTO is an ITEM (`ITF_WEAPON` 10h, its
`part` byte the weapon id) and every utility one (`ITF_UTIL` 20h); the
PULSE LS and HV BOLT parts are gone (the GUN and ALT slots hold weapons).
Item ids: 1..8 goods, 9..12 the four parts, 13..29 the seventeen weapons,
30..46 the seventeen utilities (`rrship.ITEMS`, ITEM_N 47). **An UPGRADED
INSTANCE** in the hold is item **240 + n**, n an entry of the RUN block's
**ARMOURY** (`RRRN_ARMOURY` 236, saved: 8 x (db the weapon's id, or 80h + a
part's id; db db its two upgrades)); a bare one is its ITEMS row. Wave A4
writes them; the fence refuses an item past ITEM_N until then. Sold, an
instance adds half its upgrades' value.

**Fitting and swapping** happen at a station, from the hold: **10% of the
item's value (an instance's with its upgrades), at least 25 CR**
(`SWAP_PCT`, `SWAP_MIN`); a looted upgrade KIT installs for 10% of its
value. A4 builds it.

### 12.7.6 THE UTILITY TABLE (`rrship.UTILITIES`, ids 1..17)

One row a utility: name, label, MODE (`UM_PASSIVE`, `UM_AUTO`,
`UM_ACTIVE`, `UM_TOGGLE`, `UM_HELD`), TICK KIND (the nibble FLT's `putil`
will key on: 1 MANTLE, 2 PORTCULLIS, 3 COURSER, 4 FETCH, 5 THISTLE, 6 TUSK,
7 GOVERNOR, 8 REPRIEVE; 0 a derive or out-of-tick term), size, mass, value,
flags (`UF_LARGE` 1, `UF_LATER` 2 not sold until its phase - GLEANER,
MASTHEAD; `UF_ONCE` 4 REPRIEVE; `UF_LOOT` 8), tier, THISTLE's weapon row,
and its terms (plan 8.3-8.5, 11.1, 12.6): MANTLE +40 shield for 160 energy,
546 ticks; PORTCULLIS reach 8,000 hu (4 km), 2 energy a phase-2 tick, the
runner's 9/8 rule, your own drive jammed; GLEANER +64 salvage; PANNIER +2
cells (+4 MAGPIE); PRIESTHOLE; WARHORN odds x5/4; HUSH x3/4; HAUBERK +40
hull; GOVERNOR; COURSER x3/2 speed, 3 energy a tick; FETCH decoy 255, life
x2; QUIVER +4 flares; THISTLE; TUSK a ram of 30; SQUIRE +12 area; REPRIEVE;
MASTHEAD +1 sensor. **No utility does anything in A0.** The block's
`putil`/`utim` (8.2) and an enemy's active (+2) are A3u's bytes: the
re-laid block has the room (12.3).

### 12.7.7 The guest's table (`rrarms.inc`, generated)

`tools/rrship.py emit-fence` writes `build/rrgen/rrarms.inc` beside
`rrshipf.inc` from the same tables, never committed: the ids and enums
(`RRW_*`, `RRU_*`, `RRUP_*`, `RRFX_*`, `RRWT_*`, `RRWF_*`, `RRUF_*`,
`RRUM_*`, `RRUT_*`, `RRSZ_*`), and four tables - `rrw_rec` (the engine
record of every weapon id, 12 bytes, row 0 zero), `rrw_row` (23 bytes: db
kind, form, size, flags, tier, racks, mass, a round's price; dw value; 3
label; 10 name - `RRWR_*`), `rru_row` (22: db mode, tick, size, flags,
tier, weapon, mass; dw value; 3 label; 10 name - `RRUR_*`), `rrc_fit` (13
bytes a class: GUN id, its two upgrades, its rack; the ALT's four; two
utilities; the two mount sizes; db slots | large << 7). No module includes
it at A0 (the PARTS wave does); `t_regulus_ship` assembles it and holds it
to `rrship.arms_bytes()`. FLT's presets (`fs_pship`, `fs_eship`) are
derived from the same rows by `rrsim.py emit`. The spine's fence gets
`rrshp_fwfit`/`rrshp_fufit` (a word a weapon and a utility: the bit
`class x 2 + k` where it fits) and SHL `rrshp_rsv` in `rrshipf.inc`.

### 12.7.8 The rest of the contract, for the waves that build it

- **The GAUGE's weapon side** (plan 12.5; the field is `RR_ABI` 45's
  `RRSX_GAUGE`/`RRSX_GVAL`): the gauge weapon is the one mount whose row has
  `WF_GAUGE`; FRAME publishes source 2 (`DRW`, `draw x 4`) for a DRAW
  weapon with the key held and a draw, 3 (`HOT`) or 4 (`HOT` locked,
  flashing) for a HEAT weapon with heat above 0 (`heat`, 255 at the lock),
  under the drive's spool (1 `JMP`) and over its recharge (5 `CHG`). The
  heat or draw is the block's per-mount `pheat` (A3: a byte a mount, both
  ships, +4).
- **Ammunition** (plan 10.3): the rack is the record's `ammo` and the
  block's `pammo`; the reserve the ship record's `rsv`. When an encounter
  ends, SCR moves rounds from the reserve to the rack (`EVT_RELOAD` 11, 3
  bytes: the two racks and the flares) - A3.
- **Fuel** (plan 12.2; F1, F2): the record's `jfuel` (19) and `sfuel` (38),
  the NAV block's copies (F1 adds them: `RRNV_MAX` 256 has the room), the
  class's `jtank`/`stank` (F1). The slot states **6 STRANDED** and **7
  ADRIFT** (`SS_STRANDED`, `SS_ADRIFT`): refused by the fence until F1 and
  F2 write them.
- **Keys** (plan 10.5): U and V the utility slots, B held for COURSER (the
  input word's bit 15), ARBALEST's release edge on its own key - all on the
  key rework's list.
- **The 8 km scan** (plan 11.3): beyond 16,000 hu S shows CONTACT, the class
  and the tier; inside, the weapons by name (`rrw_row`'s), the utility,
  hull and shields - A4 (SCR).
- **Weight** (plan 12.7): only cargo weighs - BUILT (`RR_ABI` 72, 12.7.13):
  a part's mass left the derivation and STN's `st_fit` together.

### 12.7.9 ARMS A1: the SPLIT and the data weapons (`RR_SIMVER` 27, `RR_ABI` 60)

**The SPLIT is applied** (`rrsim.damage`, FLT's `fl_dsplit` under
`fl_dmgp`/`fl_dmge`). A hit carries its weapon's pierce and split - a
beam's its own record's, a slot's its MOUNT's (`slot_pierce`,
`slot_split`: the flags' `FK_MOUNT1`) - and with s = 8 + the high nibble,
h = 8 + the low (each signed, -8..7):

| case | the shields | the hull |
|---|---|---|
| split 0 | the rule as it was, byte for byte: shields take `dmg` while they hold it, else the rest less armour | |
| the shields hold it: shield not 0 and `shield >= ds`, ds = (dmg x s) >> 3 | `shield - ds` | nothing (`EV_*_SHIELD`) |
| else | 0 | ((dmg x s - 8 x shield) x h) DIV (8 x s) - the raw damage the shields did not stop, at the hull's scale; with shield 0 that is (dmg x h) >> 3 - then armour less pierce (19.2.1) on a share of 1 or more; a share of 0 (PALL's x0) takes nothing (`EV_*_HULL`) |

Every product stays under 64K (dmg 255, s and h 15), so FLT does it in
16 bits: one MUL on a held hit, two and a DIV on a broken one; s 0 (no
table row has it) takes nothing at all. A shield of 0 never "holds" a hit
whose scaled part rounds to 0 (THRESHER's 1 x 6 >> 3): it goes to the hull.
`rrsim.py --selfcheck` carries eight worked hits.

**The data weapons** - a row of the table on an engine kind that already
existed, no mechanic of their own - are REAL from A1: **LONGSHANKS** (a
beam: range 40, area 6, pierce 32), **SERPENTINE** (a bolt: split +4/-3)
and **ROOK** (a missile: lock 36, turn shift 3, cone 3, pierce 128, split
-4/+4 - its lock and turn read from the record since A0, so only the split
was owed). FLINT, SAKER and LURCHER were real at A0. Nothing else in the
roster is data alone: VIGIL and CRESSET need HEAT, ARBALEST DRAW, THRESHER,
FOWLER and WARDEN the gun's dots (and WARDEN the ARC, FOWLER the BURST),
STARLING PAIR, PALL EMP, LODESTONE TRUE, CORONA NOVA, SCEPTRE the ARC.

**Where they are fitted**: no class's STOCK fit carries one (plan 9.3 -
LONGSHANKS and SERPENTINE are bought, ROOK looted onto the ATLAS's heavy
alt) and no enemy row does before A5 (enemies by tier). A ship record
names one with a mount's weapon id (12.7.4), which the host's derivation
(`rrship.fitted`) flies today; the guest's own derivation of a fitted
mount is A4's (`rrderive.inc`, the PARTS screen). So on the guest A1's
weapons fly whenever the stat block carries them - a LOADed start, an
`EVT_PSTAT` - and FLT's rules are exact against `rrsim` for them
(`regulusflight` 3d).

**The FITTED recordings.** A player name may be FITTED
(`rrsim.player_fit`): the class, then a WEAPONS label a mount, `x` the
stock - `corsair.lsh` (a CORSAIR with LONGSHANKS), `atlas.x.rok` (an ATLAS
with ROOK on its alt). `tests/regulus/` carries `corsair.lsh-raider-s2`,
`mastiff.srp-gunship-s2` and `atlas.x.rok-fighter-s3`, flown by the host
bot (which aims and fires any engine kind from its record: a beam inside
twice its lock, a bolt at its lead, a missile on its own lock count);
`t_regulus_sim` checks each start's mounts against the fit and, where a
fitted weapon has a split, that the reference without it parts from the
recording. The bench takes the same names (`rrbench.py run`, `RRBFIT=`).

**What it costs** (FLT, against `RR_ABI` 58's (the hulls)): +84 bytes of image, +1
byte of FLT's scratch (`SC_split`, beside `SC_pierce`), no block byte (the
split was in the record since A0). The tick: nothing on a tick with no
hit; a hit with split 0 pays the call and a test (~60 cycles); a split hit
one 16-bit MUL held (~250 cycles) or two MULs and a DIV broken (~550) -
predicted from the instructions, a few hits a second. Measured on CGA
below (12.7.9.1).

#### 12.7.9.1 What A1 measured (MartyPC, CGA, 2026-12-07)

`rrbench.py run c` on the planet scene (area 6, the bad scene of 6.5), 237
frames of two ticks, the player a MASTIFF with SERPENTINE (`RRBFIT=
mastiff.srp`: bolts every 30 ticks into the pinned gunship, split hits on
its shields and, as they fall, its hull), the tree against `RR_ABI` 58's
(`snapref`) flying the same fit with no split rule:

| stage (cycles a frame) | `RR_ABI` 58 (no split) mean / worst 10% | A1 mean / worst 10% |
|---|---|---|
| 2 sim ticks | 27,944 / 29,092 | 28,015 / 28,925 |
| W1.FRAME | 24,194 / 26,554 | 24,095 / 26,380 |
| A FRAME | 384,944 / 438,227 | 384,942 / 437,534 |

The split costs **+71 cycles a frame** on the mean of the ticks (0.02% of
a frame) and nothing measurable at the worst tenth: the hits are rare
events, as 1.3 of the plan predicted.

### 12.7.10 ARMS A2: the guns, the ARC, the BURST and the tracer dots (`RR_SIMVER` 28, `RR_ABI` 61)

**A GUN is a beam on rounds** (`WK_GUN`, the record's kind bit 5): hitscan,
a round a shot, its hit test the beam's (12.7) unless its FX says
otherwise. What A2 adds is in the tick (two FX of a beam) and in FRAME (how
a gun is drawn). The enemy's fire path reads no FX yet: no enemy row carries
a gun before A5.

**The ARC** (`fx` 3, WARDEN and SCEPTRE; `rrsim.player_fire`, FLT's
`fl_pfire`): the mount is SELF-AIMED. With its key held, cool 0, the energy
and a round, it fires **only when the target is inside its arc and range**
(`in_arc`: `lead` 0 the front hemisphere, z > 0; 255 all round; n a cone
`|x|, |y| < z >> (n - 1)`; and `r < range x 128`) - nothing is spent, no
event, when it is not - and a shot that fires HITS (`beam_damage`, the
record's pierce and split). WARDEN is a gun (dots), SCEPTRE a beam (its two
lines to the target).

**The BURST** (`fx` 5, FOWLER): fired on its key like any beam (cool, a
round, `EV_P_BEAM`), it hits when the target is inside its CONE and range
at that moment (`in_arc` with FOWLER's `lead` 2: +-26 degrees, 1 km) - no
projectile, nothing after the tick.

**The host bot** fires an ARC or a BURST whenever its target is inside the
arc (or cone) and range; everything else as before.

**The tracer DOTS** (FRAME, cosmetic: `rrsim.frame_dots`, FLT's `fl_fdots`,
scratch `SC_dots`..`SC_dep`): a gun draws **no beam lines** - the player's
two beam lines are drawn only when a beam that is not a gun is fitted. Each
gun shot is a DOT, a 2-pixel line of the player's beam ink, in one of
`FL_DOTN` 4 slots: it walks from a gun mount (the beam's lower corners, the
side alternating shot by shot) to its target - the enemy when the shot hit
and the enemy is on the view, else the crosshair - a quarter of the way
every two TICKS, `x = mount + ((target - mount) x k) SAR 2` with k = (age >>
1) + 1, and is gone after `FL_DOTT` 8 ticks. A BURST is a SPRAY: five dots
(`FL_SPRAY`) about a point walking from the lower edge's centre toward its
target, spread by the same k (1, 2), for `FL_BURSTT` 4 ticks. Ages are in
TICKS - the block's tick less the last packet's (`SC_dtick`), at most 255 -
so a FRAME that ran no tick moves nothing (a fast machine's extra frames, a
host-stepped pause). A mount FIRED since the last packet when the events say
a beam fired and its cool is within those ticks of its record's (`pcool +
dt >= cool`) - a cosmetic rule both sides compute alike; several shots
between two packets are one dot.
The dots are lines: they share `RRSC_MAXLINE` 8 with the crosshair (2), the
bolts and the beams, after the beams and before the explosions - **no packet
field moved and R3D is unchanged**.

**How they look**: a dot is drawn in the player's beam ink, which on CGA
and Hercules is the beam's white - a 2-pixel dash much like a star; on VGA
cyan (`rrsim INK_PB`). A distinct gun ink is a one-constant change if the
owner's look pass asks for it.

**Why four, and lines rather than marks** (plan 9.5, Q-W4; the owner's 10 #4
"four dots unless a look pass says otherwise"): a 2-pixel line is one piece
in R3D's line slots, priced as a mark is (a piece's box and two pixels), and
the four mark slots stay the missiles' and flares'. EIGHT dots would need
`RRSC_MAXLINE` 12 (the packet's `RRSC_MOVE` and everything after it moved,
R3D's piece history four line slots larger a page, in four builds) - not
done; at THRESHER's cool 4 and 2.4 ticks a frame, two or three of the four
are live at once anyway.

**The fitted recordings** add `corsair.thr-gunship-s1`,
`corsair.fwl-raider-s3`, `corsair.scp-fighter-s1`,
`corsair.x.stl-fighter-s2` and the stock `atlas-fighter-s1` (WARDEN's arc);
`t_regulus_sim`'s red arms take the ARC and BURST rules out of the
reference and the recordings must part from it. **STARLING** flies as ONE
missile a press with its own lock 9, turn shift 1 and cone 2 (A0 reads them
from the record): its PAIR is A3's.

**What it costs** (FLT against A1's): +675 bytes of image (`fl_fdots` and
its spray table about 500, the ARC and BURST in the fire path ~95, the gun
test before the beam lines and the scratch's setup ~80) - 18,745 bytes, slot
W1 still 20KB with 199 idle - +19 bytes of FLT's scratch, no block byte. The
plan's 9.7 guessed ~80 bytes for the dots: the walk, the burst's spray and
the per-mount fired rule are the difference. The tick: an ARC's test (~60-150 cycles: a compare
of the range and two of the arc) on a tick its key is held, a BURST's on a
tick it fires. Measured on CGA in 12.7.10.1.

#### 12.7.10.1 What A2 measured (MartyPC, CGA, 2026-12-07)

`rrbench.py run c`, the planet scene (area 6), 178 frames of two ticks
analysed, the enemy pinned in view; the player FITTED by `RRBFIT` and the
A1 tree (`snap` before A2) flying the same fit as its control - there a
THRESHER fires as a plain beam (two lines a shot) and a FOWLER as a beam
with FOWLER's area:

| cycles a frame, mean / worst 10% | THRESHER, A1 (lines) | THRESHER, A2 (dots) | FOWLER, A1 | FOWLER, A2 (burst) |
|---|---|---|---|---|
| 2 sim ticks | 26,196 / 27,530 | 26,208 / 27,718 | 25,036 / 26,424 | 24,917 / 26,357 |
| W1.FRAME | 20,653 / 23,341 | 26,034 / 28,300 | 19,424 / 22,374 | 21,770 / 26,904 |
| R3D's lines | 21,184 / 24,481 | 14,477 / 16,484 | 11,578 / 19,905 | 11,570 / 18,479 |
| W2.DRAW | 256,833 / 305,894 | 240,216 / 290,541 | 241,268 / 295,426 | 241,159 / 295,544 |
| A FRAME | 388,581 / 449,980 | 358,188 / 422,674 | 351,883 / 427,236 | 352,211 / 424,143 |

**The dots are CHEAPER than the lines they replace**: FRAME pays +5.4k
cycles a frame (the enemy projected for the dots, four walks) and R3D's
lines -6.7k, and the whole frame came out 30.4k lower on the mean (the two
long beam lines a shot also cost their erase and the dirty list). The
BURST: +2.3k in FRAME on the mean, its spray two frames in every 24 ticks;
the frame unchanged within noise (+0.3k). The tick: THRESHER +12 cycles a
frame on the mean (an ARC or BURST test is not on its path; the split's
MULs are), FOWLER -119 (the burst's cone test replaces the beam's rlen).

#### 12.7.10.2 The ATLAS re-swept (host, the bot; plan 9.8's A2 item)

Eight seeds, the ATLAS's stock fit (WARDEN on its arc, no alt; THISTLE is
A3u's) against the CORSAIR's: wins of 8 and mean length.

| | v fighter t0 / t4 | v gunship t0 / t4 | v raider t0 / t4 |
|---|---|---|---|
| ATLAS (WARDEN) | 8, 38 s / 0 (rounds out) | 0 / 0 (rounds out) | escapes / escapes |
| CORSAIR stock | 8, 66 s / 8, 105 s | 8, 78 s / 8, 119 s | escapes / escapes |

The plan's own hook (9.3: "ATLAS WARDEN alone: 8, 36 s / 0 | 0 / 0 |
escapes") is reproduced by the built rule: the arc wins the small fight
fast and the 240-round rack runs out against anything bigger. THISTLE (A3u)
is the rest of the ATLAS's answer, as 9.3 found.

### 12.7.11 ARMS A3: HEAT, DRAW, NOVA, PAIR, EMP, TRUE, the racks' refill (`RR_SIMVER` 30, `RR_ABI` 67)

**The block grows by `pheat`** (db x 2, appended after `epilot`: 377 bytes
of the 768): a byte for each of the PLAYER's mounts - a HEAT weapon's heat,
a DRAW weapon's draw. The enemy's two are A5's (no enemy row carries a gauge
weapon before enemies by tier); A3u's utility bytes follow these.

**HEAT** (`fx` 1, VIGIL and CRESSET; `rrsim.player_fire`, `tick_end`;
FLT's `fl_pfire`, `fl_cool`). A shot adds the record's `lead` (VIGIL 8,
CRESSET 12; COOLANT takes `g` off it) and at `HEAT_MAX` 192 or past it the
byte is **255: LOCKED** - the mount fires nothing, no event. Every tick an
unlocked heat falls by 1; a LOCKED one falls by 1 on PHASE 2 only and is
**cold (0)** the moment it would pass under `HEAT_MAX` - 64 phase-2 ticks,
192 ticks, 5.3 s - so VIGIL fires 192 ticks (48 shots) to the lock and
rests 5.3 s, CRESSET the same in 32 shots. The byte is touched only for a
HEAT beam (a refit leaves a stale byte alone).

**DRAW** (`fx` 2, ARBALEST). HELD, its cool 0 and `energy` (1) in hand, the
byte grows by 1 a tick to `lead` (64, 1.8 s), each growing tick spending
`energy`; a full draw holds free. **The tick the key is up with a draw in
the byte the bolt is LOOSED**: cool set, `EV_P_BEAM`, the byte 0, and the
beam's hit test (12.7: range, then the lock) with `dmg + draw / 3` (to 255;
falling off with range as any beam), PIERCE `min(record's pierce, draw x
2)` (the cap 128 at a full draw) and the record's split. A tap is a weak,
plain shot. FLT's `fl_sim` enters the fire path while a heat byte is not 0
even with no key down (the release).

**NOVA** (`fx` 4, CORONA). On its key with at least `energy` (200) and
cool 0: ALL the energy is spent, the damage `energy / 8` (to 255) to the
enemy when it is inside `range x 128` (2 km) in ANY direction (no aim, no
fall-off; the record's pierce and split), and every ENEMY MISSILE whose
position is inside `range x 128` on each axis is spent (`EV2_FIZZLE`;
`rrsim.nova`, FLT's `fl_nova`). Drawn, for now, as a beam's two lines (the
plan's burst of lines is a look for A6, when CORONA is given).

**PAIR** (a missile's `fx` 1, STARLING): a launch that succeeded launches a
SECOND missile `PAIR_DX` (32 hu) to the right, the same velocity, life and
damage, while a round is left and a slot can be had (`spawn_special`'s
rule, its memo included); a round each. Each draws its own decoy chance (12.7).

**EMP** (`fx` 2, PALL): a missile HIT whose owner's alt is EMP sets the
target's shield DELAY counter to `EMP_DELAY` 255 (after `damage` set it:
7 s, the recharge stalled) and takes `EMP_DRAIN` 100 of its energy (to 0) -
symmetric (`rrsim.emp`, FLT's `fl_emp`), though no enemy row carries a PALL
before A5. Its split +7/-8 is A1's: shields only.

**TRUE** (`fx` 3, LODESTONE): a missile whose owner's alt is TRUE takes NO
decoy draw when a flare is dropped - no flare decoys it, and the generator
moves one draw less. LODESTONE's other rule, a round back each jump, is
NAV's and A6's (given with the chain).

**The racks' refill** (plan 10.3; `rrsim.reload`, FLT's `fl_reload`): at
the END of a tick (FLT's link, after the checkpoint copy, as `EVT_ROUTE`),
in a RUN's SYSTEM flight (`RRSNF_RUN`, `SF_SYS`) with no enemy and no
result, the run's ship record written (`RRSH_SET` 1, its class the one
flown), each mount whose rack is SHORT of its record's `ammo` takes rounds
from its RESERVE (`RRSH_RSV`, the record's - decremented there) and the
ring records **`EVT_RELOAD`** (11, 3 bytes: the two racks, the flares) as
two records `(0, 11 | rack0 << 8)`, `(0, rack1 | flares << 8)`; SHL's F9
and `rrsim.ring_events` read it back. Applied as the racks and the flares
set (`apply_event`). So an encounter's end refills the racks once the
contact is gone, and a run fights about four times between stations (10.3:
a reserve of three racks). Flares have no reserve: the event carries them
unchanged.

**The classes' flares** are plan 10.3's: WREN 4, KITE 6, CORSAIR 4,
MASTIFF 5, PILGRIM 5, ATLAS 12, LANTERN 8, MAGPIE 4 (the recordings of the
classes regenerated; FLT's presets follow the table). The class FITS were
A0's (12.7.3) and are unchanged.

**The gauge's weapon side** (13.3.1): FLT's FRAME writes `RRSX_GAUGE` /
`RRSX_GVAL` from the first mount whose byte is not 0 - a DRAW `RRGA_DRW`
(draw x 4, to 255), a HEAT `RRGA_HOT` (the heat) or, locked, `RRGA_HOTL`
((heat - 192) x 4 + 3: full at the lock, falling as it cools) - else 0
(`rrsim.frame_gauge`; `regulusframe` compares it). VID blinks the `HOT`
label while locked: blank while the value's bit 3 is set, a toggle every 6
ticks.

**The host bot** draws an ARBALEST to the full and looses it on a target
inside twice its lock zone, fires a NOVA whenever the enemy is in range,
and fires VIGIL and CRESSET as any beam (the lock refuses them).

**Fitted recordings**: `corsair.vgl-fighter-s1`, `corsair.cst-fighter-s1`
(HEAT to the lock), `corsair.arb-gunship-s1` (DRAW), `corsair.cor-fighter-s2`
(NOVA), `corsair.x.pal-gunship-s3` (EMP), `corsair.x.lod-raider-s4` (TRUE
against the raider's flares), and `corsair.x.stl-fighter-s2` regenerated
(now in pairs); `t_regulus_sim` takes each rule out of the reference (the
switches `WK_FX_HEAT`, `DRAW_RULE`, `WK_FX_NOVA`, `WK_MFX_PAIR`,
`EMP_RULE`, `TRUE_RULE`) and the recording must part from it.
`regulusflight` 3d adds VIGIL, CRESSET, ARBALEST (a script that lets the
key go), PALL, and CORONA and LODESTONE against a LIVE enemy (the bot's
script, so its missiles and flares come) - each with its rule out as a red
arm, CORONA's missile kill as a second (`NOVA_MSL_RULE`).

**Found on the way**: CRESSET's split +2/0 does nothing at its 3 damage -
`(3 x 10) >> 3` is 3, and the broken-shield share rounds the same - so it
is a shield-stripper only with a POWER upgrade or the MASTIFF's bonus (the
unit's split arm skips a split that cannot move a hit). A balance item for
the owner's pass.

**What it costs**: see 12.7.11.1.

#### 12.7.11.1 What A3 measured (MartyPC, CGA, 2026-12-07)

**Bytes**: FLT 18,745 -> **19,496 (+751)**: the DRAW and its loosing ~150,
NOVA ~110 (`fl_nova` and the spend), HEAT's add, lock and `fl_cool` ~100,
PAIR ~50, EMP ~50, TRUE ~20, the gauge (`fl_gauge`) ~80, the refill
(`fl_reload`) ~110, the fire path's per-mount head ~40. SHL +37 (F9's
`EVT_RELOAD`), VID +14 (the blink). The block +2. FLT's scratch +10
(`SC_ppos`). Slot W1 stays 20KB (`rrbudget` derives it).

`rrbench.py run c`, the planet scene (area 6), 178 frames of two ticks,
`RRBFIT=corsair.vgl` (VIGIL on the CORSAIR's gun, the enemy pinned in
view): A2's tree (`snapref`, where VIGIL fires as a plain beam every 4
ticks) against A3's (heat to the lock, 5.3 s rests):

| cycles a frame, mean / worst 10% | A2 (no heat) | A3 (HEAT) |
|---|---|---|
| 2 sim ticks | 26,070 / 27,627 | 27,456 / 29,823 |
| W1.FRAME | 21,857 / 23,958 | 21,649 / 25,232 |
| R3D's lines | 21,066 / 23,216 | 17,278 / 26,668 |
| V.HUD | 13,783 / 14,661 | 13,730 / 18,462 |
| A FRAME | 391,354 / 452,125 | 379,551 / 459,797 |

**HEAT costs +1,386 cycles a frame in the ticks** (about 690 a tick: the
fire path entered every tick a heat byte is not 0, `fl_cool` twice, the
lock's test and the add) - more than the plan's ~25 a tick, which priced the
cooling alone; it is 0.4% of a frame. The frame came out 11.8k LOWER on the
mean because a locked VIGIL draws no lines for 5.3 s in every 10; its worst
tenth is +7.7k (R3D's lines +3.5k and the HUD +3.8k: the gauge's bar and
label redrawn as the heat moves). DRAW, NOVA, PAIR, EMP and TRUE are events
(a release, a shot every 5 s, a launch, a hit, a flare): not measured apart.

### 12.7.12 ARMS A3u: the utilities' effects (`RR_SIMVER` 31, `RR_ABI` 69)

**The block** grows by three bytes after `pheat` (380 of 768): **`putil`**
(the two utility slots' TICK KINDS, `rrship.UT_*` = `rrsim.UK_*`, slot 0 the
low nibble) and **`utim`** x 2 (a cooldown in PHASE-2 ticks, or a toggle's
bit 7 `UT_ON`). A start's `putil` is its utilities' kinds: the class's stock
(FLT's `fs_putil`, generated; a Skirmish and a run fly the stock until A4's
`rrderive.inc` flies the record's), or a fitted name's (`rrsim.
player_utils`: `class.gun.alt.u0.u1`, `x` the stock). The enemy's one
active utility is A5's. Every number is a row of `rrship.UTILITIES` (and
THISTLE's `WEAPONS` row), read once (`rrsim.uterms`, emitted `FUT_*`).

| utility | rule (the tick's step) |
|---|---|
| MANTLE (U or V) | `EVT_UTIL` (10, 1 byte: the slot), applied at the end of a tick as `EVT_ROUTE`: ready (`utim` 0) and 160 energy - the shield + 40 to its max, `pdelay` 0, `utim` 182 (546 ticks) |
| PORTCULLIS (U or V, toggle) | `EVT_UTIL` toggles `UT_ON`; ON it drains 2 energy a phase-2 tick (OFF without them). In `decide`, the enemy inside 8,000 hu (4 km) is JAMMED: one whose `speed_max x 8 <= yours x 9` TURNS - it does not enter FLEE, and a fleeing one goes back to APPROACH; a faster one keeps fleeing with its jump countdown PAUSED (not reset) while inside. NAV refuses your own J and stops a spool while it is ON (`DRIVE JAMMED`; `rrnav`, `nv_jammer`) |
| COURSER (B held: input bit 15, `IN_BURN`) | step 3: with 3 energy it BURNS - the energy spent, the speed + accel up to `speed_max x 3 / 2`, the thrust latch cleared, the thrust keys not read and NO mount touched (nothing fires, a draw is held; a flare still drops); not burning, a speed above `speed_max` falls by accel to it |
| FETCH (auto) | your flare lives `FLARE_LIFE x 2` and decoys a chasing missile on a draw under 255 (`DECOY_CH` 160); a TRUE missile still takes none |
| THISTLE (auto; PILGRIM, ATLAS) | step 10b, phase 0, with an enemy: ready and with 6 energy, a BURST when an enemy missile chasing you (not decoyed) is inside 1,024 hu on every axis or the enemy inside 800 hu - the energy, `utim` 6 (18 ticks), the first such missile killed on a draw under 208, and 1 damage to the enemy inside 800 hu |
| TUSK (passive) | an ENEMY bump (not a local object's): the enemy takes 30 (`damage`: shields, then hull, armour); you take the bump's 4 from your shields while they hold, else 15 on the hull |
| GOVERNOR (passive) | the routing's split `ROUTE_QG` (2, 4, 0): SHD all to the shields, WPN all to the guns |
| REPRIEVE (auto, once) | the hull reaching 0: it is 1, the result `RES_P_ESCAPED` (`EV_LOST`) and the slot's kind cleared in `putil`. The ship record's slot going EMPTY is A4's (nothing flies the record's utilities before it) |

**The passives that are only numbers** (`rrship`): HAUBERK `hull_max + 40`,
QUIVER `flares + 4`, SQUIRE every hitscan mount's `area + 12` (after the
weapon's FOCUS, itself capped at grade 2: +20 at most) are DERIVE terms
(`derive_fields(utils=)`); PANNIER's cells (+2, the MAGPIE +4, none on the
WREN, PILGRIM and ATLAS), GLEANER's salvage (+64 to the class's, to 255),
WARHORN's x5/4 and HUSH's x3/4 interception odds, PRIESTHOLE and MASTHEAD's
sensor are `rrship.util_terms` - numbers for the waves that read them (A4's
STN and NAV, the salvage wave, the map). No tick reads them.

**Keys** (for now, plan 10.5; the key rework is coming): SHL's U and V set
the link's **`RRSL_UTIL`** (bit 0, bit 1; `RRSL_SIZE` 24), which FLT's link
takes at the end of a tick (`fl_ulink`); B is the spine's `rr_keys` row for
`RRIN_BURN` (rrtext names it). The HUD's lamps (`RRSX_UTIL`: `MNT`, `JAM`,
`BRN`, `THS`, `RPV`) and the NOTEs (`MANTLE UP`, `JAMMER ON`, `THEY TURN TO
FIGHT`, ...) are A4's (`RR_ABI` 79, 13.3.4).

**The host bot** presses MANTLE under a quarter of its shields, turns
PORTCULLIS ON when the enemy flees (OFF with none), holds B past 1.25 km
with a quarter of its store, and routes a GOVERNOR's ship to SHD at the
start - as events and input bits in the recording.

**Recordings**: `wren.x.x.mnt-gunship-s1`, `kite.x.x.prt-raider-s2` (the
raider turns: won), `corsair.x.x.prt-raider-s2` (it outranges: escaped at
143 s, 60 s without), `kite-raider-s3` (COURSER), `lantern-fighter-s3`
(FETCH), `pilgrim-fighter-s1` (THISTLE), `atlas.x.x.x.tsk-fighter-s1`,
`magpie.x.x.x.gov-fighter-s4`, `wren.x.x.rpv-gunship-s2-passive`,
`corsair.x.x.sqr-fighter-s1`; the stock classes' recordings regenerated
(their utilities work now). `t_regulus_sim` checks each start's stat terms
and kinds and takes each kind's rule out (`UK_*` 99): every kind must part
SOME recording. `regulusflight` 3d adds MANTLE (U through the link),
PORTCULLIS, THISTLE, COURSER and FETCH, TUSK and GOVERNOR, each with its
red arm (REPRIEVE ends the fight, which SHL's result screen takes: the
host's recording is its test).

#### 12.7.12.1 What A3u measured (MartyPC, CGA, 2026-12-07)

**Bytes**: FLT 19,496 -> **20,304 (+808)**: the keys' link and the press
(~110), the slot lookup (~35), COURSER (~75), THISTLE (~120), the phase-2
timers and drain (~65), TUSK (~60), the jammer in `decide` (~85), GOVERNOR,
FETCH and REPRIEVE (~110), the setup's `putil` (~10). NAV +50
(`nv_jammer`), SHL +43 (U and V), the spine +4 (B). A3 and A3u together
add **1,559 bytes to FLT** - under the 4KB at which the plan's 4.7 split
(a second module for the arms' tick) was to be made, so FLT stays ONE
module; slot W1 is still 20KB (`rrbudget`). The block +3, FLT's scratch +3.

`rrbench.py run c`, the planet scene, 231 frames, `RRBFIT=pilgrim.x` (the
PILGRIM's stock fit, the gunship pinned 650 hu off - inside THISTLE's 800,
so it BURSTS every 18 ticks): A3's tree (THISTLE inert) against A3u's:

| cycles a frame, mean / worst 10% | A3 | A3u (THISTLE) |
|---|---|---|
| 2 sim ticks | 25,453 / 26,265 | 26,758 / 27,418 |
| W1.FRAME | 20,918 / 22,836 | 20,819 / 21,916 |
| V.HUD | 13,156 / 19,795 | 13,224 / 19,823 |
| A FRAME | 368,179 / 435,277 | 370,116 / 440,352 |

THISTLE costs **+1.3k cycles a frame** in the ticks against a target inside
its reach (a burst's `damage` every 18 ticks, the slots scanned each phase
0) - 0.35% of a frame; the frame's own +1.9k is within the scene's noise.
The other utilities are a test of `putil` on the ticks they would act
(~20-40 cycles), and events.

### 12.7.13 THE DERIVED SHIP: the ship record flown (`RR_ABI` 72 (built as 66), `RR_SIMVER` 32)

**What the PARTS tab shows is what flies.** FLT's stat block for a run's
ship is DERIVED from the RUN block's ship record and its hold -
`rrship.derive_ship(sh, cargo)`, NORMATIVE, which is `derive()` (19.3) of
the record's class, its cleaned fit and its upgrades, one derivation that
`rrsim.player_fit` (the fitted recordings) also goes through. The guest's is
**`apps/regulus/rrderive.inc`'s `rd_derive`**, one source assembled into
FLT (a CONTINUE's setup, `fl_shipin`) and STN (`st_pstat`: every eject,
sale, buy and fit, and the dock's LEAVE), held to the reference by
`t_regulus_save` (FLT, every class, fits, upgrades, parts and holds good and
hostile, with red arms) and `t_regulus_stn` (STN). Its tables are
`build/rrgen/rrdtab.inc` (`rrship.dtab_bytes`, generated by `emit-fence`):
a class's mass and damage bonus, a part's slot and effects, an item's,
a weapon's and a part's mass, a weapon's upgrade stats; the stock blocks are
the includer's (`fs_pship0`, `stn_stats`), the engine records `rrarms.inc`'s
`rrw_rec` (`RRARMS_RECONLY` in FLT).

The steps, in order: the class's STOCK block (`derive(class)`: its stock
mounts with their stock upgrades and the class's bonus); a mount whose id is
not 0 the weapon's own engine record (`rrw_rec`, its own rack) with its two
upgrades (`weapon_rec`'s rules, 12.7.5) and then the class's damage bonus -
`0FFh`, an id past the table or the AUTO an EMPTY mount; the four parts
(one of `PARTS` in its own slot, else stock) adding plant, armour and shield
and replacing the drive; the SHIELD's and the PLANT's upgrades; armour to
`ARMOUR_MAX`; then THE LOAD - the hold's cargo (an ARMOURY instance weighs
its bare thing; an id that is no item and no entry weighs 0) against the
CLASS'S OWN MASS. **Only cargo weighs** (plan 12.7): a part's or a weapon's
mass is not the hull's any more, in the derivation and in STN's panel
(`st_fit`) alike. **The file is hostile** (`ship_clean`): a mount's upgrade
counts only when its stat is one the weapon takes (`up_fits`) at a grade 1..3
within its cap (FOCUS 2); a part's or the SHIELD's and PLANT's only as
`up_clean` takes them.

**Where it is applied.** At a CONTINUE (`fl_shipin` on a SET record of the
flight's class, RRSNF_SYS | RUN | CONT; `rrgal.ship_derive` then
`ship_apply`): the derived block with its start values full, then each
saved value the least of the record's and the derived maximum. At the
dock's LEAVE (19.18.6). After every change STN makes to the hold or the
fit (`RRSL_PSTAT`, FLT's next tick, `EVT_PSTAT`). A NEW RUN's first setup
flies the class's stock block (the record is not SET until its first save).

**THE UTILITIES the record names are flown** (merged with A3u, `RR_ABI`
72): a slot's 0 is the class's stock, `0FFh` or an id past the table none
(`rrship.util_ids`, `ship_clean`); their stat terms (HAUBERK hull +40,
QUIVER flares +4, SQUIRE a beam mount's area +12) are `derive_fields`'
and `rd_derive`'s, and `rd_derive` answers AL = their tick kinds, the
block's `putil` (`rrship.ship_putil`), which FLT's CONTINUE (`fl_shipin`,
`rrgal.ship_derive`) and STN's LEAVE (`EVT_REFIT`) put on the block. No
class's STOCK utility carries a stat term (`rrship` asserts it), so the
stock block the guest starts from holds none to undo. **REPRIEVE spent**
(`UF_ONCE`: FLT clears its slot's kind in `putil`) empties the RECORD's
slot at a save (`sh_ship`) and at the dock (`st_dock`): `rd_reprieve`,
`rrship.reprieve_spent`.

**For a re-derivation IN FLIGHT** (a pod picked up, a section lost: the
hold's load changes while flying): FLT calls `rd_derive` with ES = STATE
and DI = `RRST_DSTAT` - it writes the 48-byte block there and nothing else
(hull, shield, energy, heat, racks and the utilities' timers stand) - and
then takes it as the link's `RRSL_PSTAT` does (`fl_link`: the block copied,
hull, shield, energy and racks clamped to its maxima, `EVT_PSTAT`
recorded). It clobbers AX BX CX DX SI BP (BP is pushed by the caller in
FLT) and uses 6 bytes of stack.

**Bytes.** Measured on the A2 tree (`RR_ABI` 65) before the merges: FLT
18,745 -> 20,068 image (+1,323: the derivation's code, `rrw_rec`'s 228
bytes, `rrdtab`'s tables), STN 23,951 -> 25,552 (+1,601: the derivation,
`rrw_rec`, the LEAVE, the dock's sync), NAV +280 (the launch), SCR +63 (the
dock's redirect), SHL +169 (the docked start, the tanks, F9's `EVT_REFIT`).
The utilities' terms, `putil` and REPRIEVE (after A3u's merge) add about 140
to FLT, 270 to STN and 260 to SHL (`rd_reprieve` and the `rrdtab` tables it
reads). As merged (`RR_ABI` 72): FLT 21,812 (slot W1 23KB), STN 25,820 (M4
32KB), SHL 21,297 (M1 32KB, 36 bytes idle), NAV 20,592, SCR 16,547; the
game's disk 187 of 354 clusters.

### 12.7.14 ARMS A5: the enemies' arms by tier (`RR_SIMVER` 36, `RR_ABI` 81)

**The block grows by five bytes** after `utim` (385 of 768): **`eheat`** x 2
(the enemy's HEAT a mount, as `pheat`), **`eutil`** and **`eutim`** (its ONE
active utility's tick kind and its timer in phase-2 ticks: plan 9.4's two
bytes) and **`etier`** (the danger tier it was spawned at, kept for its kill
pod: 19.10.3). Every recording was regenerated (the start state packs the
block); six new ones fly a CORSAIR against an enemy at a tier
(`corsair-fighter.t2-s1`, `corsair-fighter.t5-s1`, `corsair-cutter.t4-s1`, `corsair-picket.t4-s1`,
`corsair-gunship.t4-s1`, `corsair-raider.t3-s1`: an enemy name's `.tN` is
its tier, `rrsim.new_state`).

**The fit by tier** (19.9.2): at the spawn (`rrsim.spawn_enemy`, FLT's
`fl_tspawn` -> `fl_etfit`) a row's mounts are replaced by `rrship.ENEMY_TIERS`
from their tiers on, THEN the tier rule scales them as before; `eheat` 0,
`eutil` the row's `ENEMY_UTIL` kind at its tier, `etier` the tier. FLT's
table is `rr_etier` (166 bytes: db class, tier, mount and the 12-byte record,
11 rows) and `rr_eutil` (22), emitted into `rrarms.inc` under
`RRARMS_ETIER`.

**The enemy's fire reads the FX** (plan 6.4; `rrsim.enemy_try_fire`, FLT's
`fl_efire`), as far as the tier fits need - `rrship.ENEMY_FX` asserts no row
carries more:

| fx | the enemy's rule |
|---|---|
| HEAT (VIGIL) | LOCKED (255, at `HEAT_MAX`) fires nothing; a shot adds `lead`; it cools on PHASE 2 only - its mounts fire on phase 0 alone - by 3 under `HEAT_MAX`, a lock by 1 and cold once under |
| ARC (WARDEN) | the turret's arc (`in_arc` on T, the record's `lead`) in place of the profile's cone, and it HITS (as the player's ARC) |
| GUN (THRESHER) | a beam with rounds, as before (drawn as the enemy's beam line) |
| PAIR (STARLING) | a launch that succeeded launches a second `PAIR_DX` to the side while a round and a slot are left |
| EMP (PALL) | A3's rule was symmetric already (`rrsim.emp`) |
| lock and turn (ROOK, STARLING) | read from the record since A0 |

**The enemy's MANTLE** (`rrsim.enemy_util`, FLT's `fl_eutil`; tick_end's
phase 2, after the recharge): its timer counts down; ready, with its shields
under a quarter and the energy, it is pressed with the player's terms
(+40 to its max, the recharge resumed, 182 phase-2 ticks' cooldown).

**Red arms** (`rrsim.TIER_FITS`, `EHEAT_RULE`, `EARC_RULE`, `EPAIR_RULE`,
`EUTIL_RULE`): `t_regulus_sim` takes each out and some tiered recording
must part; `regulusflight` 3d's five A5 legs (the enemy live) must part from
the reference without the HEAT, ARC, PAIR and utility rules, and its
promotion leg (a fighter at tier 7, a frigate at 3) holds FLT's `fl_etfit`.

### 12.8 `RR_SIMVER` 8: Phase 2's state, no-enemy flight, the local object, the spawn

Wave N2 (17.7, 17.16); `tools/rrsim.py`'s header is the rule word for word.

**The block** is 320 bytes (287 at `RR_SIMVER` 7): after `E`, 18 bytes of
`W` and 15 of the local object, and two bits of `flags`:

| offset | field | |
|---|---|---|
| 5 | db flags | bit 0 the AI frozen (DBG); `SF_ENEMY` 2, an enemy is PRESENT; `SF_SYS` 4, a SYSTEM flight |
| 104 | 3 x 3 dw `WX`, `WY`, `WZ` | `W`, the world's axes in the player's frame (s2.14) |
| 122 | db `lkind` | the LOCAL OBJECT's POI kind (17.1, `CL_LOCAL`); 0 none |
| 123 | db `lmodel` | its model (`RRMDL_*`, or a prop's id: plan 9.5) |
| 124 | 3 x p24 `L` | its position, hu, the player's frame (as the enemy's `P`) |
| 133 | dw `lbump` | its bump radius, hu (`LOCAL_BUMP` by kind: a station 300, the size curve's ceiling) |
| 135 | dw `lrange` | `rlen(L)` this tick |
| 137 | the four slots | (then the stat blocks and the profile, as before) |

**`W` is re-squared by the TICK**: stage 13's reortho runs on `W` in the
cycles with `cyc & 16` and on the enemy's X, Y, Z in the others, so each
whole set every 96 ticks (the enemy's every 48 before) and the carry
`rtmp` shared - a run of eleven stages never mixes the two. `rrsim.py
drift` over 20,000 ticks of all three axes turning: the enemy's basis
within 0.62% of unit length and 0.0055 of orthogonal (0.29%, 0.0039 at
every 48), `W` within 0.12% and 0.0018. No tick pays more for it: a stage
a phase-2 tick, as before.

**No-enemy flight.** With `SF_ENEMY` clear the tick skips every enemy
stage - 5 (the decision, the seekers, the enemy's flare), 6 (its turns,
view, velocity and fire), 7, its half of 8 and 9, the player's seeker
(9b), a missile's steer (11a), every hit test against it, its half of 12
and its reortho - and flies: the turn (W, the slots, the local object),
thrust, the slots' motion, the player's timers and recharge, the local
object. A beam fires at nothing; the alt missile has no lock (`EV2_NOLOCK`);
a flare drops. `SYSTEM` and `JUMP` run FLT so (15.1, 17.7).

**The local object** (17.4): turned by a player turn as `P` is (`rot_pos`
on its integer words), moved by the player's speed alone (`L.z -= pspeed`:
it is still in the world), measured each tick (`lrange`); at or past
`FENCE` it is GONE (`lkind` 0: the encounter does not know it; NAV knows
the POI); under `lbump` the ship BUMPS it - pushed out along the line as
the enemy is (`L[c] += (L int[c] SAR 2) << 8`; under 8 hu `L.z` + 64), the
ship STOPPED (`pspeed` 0: you cannot fly through it), and once an episode
(`bump_cool`) `EV_BUMP` and `BUMP_DMG` off the player's shield.
`bump_cool` counts down on phase 2 with or without an enemy.

**The spawn.** An enemy is set up by ONE routine (`rrsim.spawn_enemy`,
`fl_tspawn`) from a SPAWN RECORD in the NAV block (17.7: offset 76, db 1
pending, db ship, db AI profile, db faction, 3 x dw its place in hu, the
player's frame; since `RR_SIMVER` 24 db its PILOT, 12.8.1): every enemy
field afresh, flying along -z at its cruise,
`SF_ENEMY` set, the record's first byte cleared. The tick takes a pending
one at its start (step 0b, after the result test), so NAV's at an
interception is FLT's next tick's; a Skirmish's set-up writes its own -
SETUP's ships, the preset's profile, draw 0's place - and takes it at once:
the same path, and the same block as before less the new fields (a
ship or a profile out of the presets is 0). The faction byte is carried
for NAV and read by no tick.

**A SYSTEM flight** (`SF_SYS`, set up by `RRSNF_SYS`: `rrsim.new_system`):
no enemy, the station (kind 4, `RRMDL_STATION`) `ARRIVE_HU` (3 km) dead
ahead, the NAV block NAV's. When its encounter ends any way but the
player's death, the next tick DISSOLVES it (step 0: `despawn` - no enemy,
none of its slots, `plock`, `elock`, the range and the far timer 0 - and
the result 0), and FLT counts no restart; the player's death stands as a
Skirmish's (FLT's restart sets the system flight up afresh). In N2 the
station is FLT's own default: NAV's arrival writing the area's real local
object (its POI's kind and model) is N4's.

**What FRAME publishes for it** (`rrsim.frame_objects`, word for word):
the local object is OBJECT 1 - with no enemy object, object 0 holds the
place (model 0FFh, z 0, as for an area station) - its model, centre (L.x,
-L.y, L.z), `W` as its basis (an area station's), its range `lrange` (it
sets the size curve's scale; with an enemy present no nearer than
`R_FIGHT`: the fight band's size at most - not the x1.25 dock scale nor
`RRSOL_BIG`, which are N3's; a RING nearer than `RING_PERSP` is the
exception, drawn in true perspective at its true range, `RRSOL_PERSP`,
11.3.3) and the level by that range. It is a
candidate always with no enemy, and with one only inside `LOCAL_DRAW_HU`
(12 km); drawn, it takes object 1 from an area's station item. With no
enemy it is the one mesh and one sphere backdrop may share the view. THE
ARBITER (17.4, plan 4.6), with an enemy present and both it and the
area's pick published: `lz` = (L.z << 14) IDIV max(`lrange`, 1), its
cosine off the nose (+-16384 when |L.z| >= that: `rlen` can be under
|L.z|, and no IDIV may overflow whatever the block holds); the one drawn
last frame is kept while it is in view
(the local object: `lz` >= `FA_ZMIN`; the backdrop: published at all),
else the one nearer the nose; the other is not drawn (a glare point is
N3's). `SC_arb` carries the choice between frames.

**What it costs.** `rrsim.py ops`, the worst case of 12.5.2 (a Skirmish):
**15,608** cycles (phase 1, four missiles, and phase 2 mixed) where
12.5.2 says 14,492 - but **the guest's tick did not grow**: FLT turned its
scratch `W` inside every player turn since `RR_SIMVER` 4 (three `rot3`s,
`FL_TURN`'s last loop) and the model never billed it; it does now, +1,116
on every turning tick. What N2 adds to a Skirmish's tick on the guest is
the enemy-present and local-object tests - a dozen `test`s and jumps on
the tick's path, and the spawn byte's: **+1,089 cycles the two ticks of a
frame** measured (17.18), and FRAME -354 (W's stage left it); the W reortho
displaces the enemy's (alternate blocks of 16 cycles), so no tick carries
both. A local object
adds its motion, `rlen` and bump test to every tick and one `rot3` to a
turning one: +340 cycles a tick, +630 turning (the model). NO-ENEMY
FLIGHT, with the station, against a Skirmish's tick (the model, mean /
worst over 240 ticks): no input 2,633 / 3,720 (6,121 / 7,860); turning on
three axes 4,493 / 5,596 (9,289 / 10,812); turning with four live slots
and both mounts and the flare key held 7,932 / 9,156 (12,704 / 14,048) -
and `W1.FRAME` drops the enemy's object and its beams (17.18: measured).
**Item 6 of N2 - the missile and flare worst tick back under 13,000 - is
not done**: 17.18 says what it would take, and 12.5.3 what the owner
decided and what the restructure bought.

### 12.8.1 The flight kinds, the fights and the pilot (`RR_SIMVER` 24, `RR_ABI` 43)

*The owner (2026-12-07): "an enemy pilot picture popped up then
disappeared ... modes are not 'skirmish but then overwrite with this other
thing'."* The cause, seen on MartyPC frame by frame (`HOW-REGULUS-WAS-BUILT`,
*A flight is what it is*): no flight was set up as a fight and then
corrected, but the game assumed a Skirmish around every setup - FLT's INIT
with no scenario flew "fighter v fighter, seed 1"; the instrument block's
negative `RRSIF_NOTGT` made a block nobody had written read "an enemy is
there"; and VID's mode set, which runs BEFORE the tick that sets the new
flight up (`RRSNF_NEW`), drew the TGT well from it - KRAG on the glass from
the mode set to the first frame's HUD, at every NEW RUN and CONTINUE from a
fresh door (since G4) and every SETUP `SYS` flight (since N6). The same root
keyed SND's song to `combat` for the run's first service, spoke a START line
at a run begun after a Skirmish (FLT's setup resets the COMM serial; VID read
`RRSX_COMM` 0 as START), and counted every setup in `RRST_FIGHTS`, which is
why 18.25.3's guard existed and why an interception never spoke its START.

**The kinds.** A flight is set up as what it is, by the scenario's flags
(`rrsim` THE FLIGHT KINDS, FLT's `fl_setup`):

| kind | scenario | set up |
|---|---|---|
| EMPTY | `RRSNF_SET` clear (the door's INIT) | `rrsim.new_empty`: the player's ship, no enemy, no local object, no fight, the ring's head enemy 0FFh |
| SKIRMISH | `SET` | `new_state`: SETUP's enemy through the spawn path, `PILOT_SKIRMISH` - a fight begun |
| SYSTEM | `SET \| SYS` (`RUN`, `CONT`, `GEN` its variants) | `new_system`: no enemy until a spawn record, the local object ahead, the head's enemy 0FFh |
| a recording | `LOAD` | the recording's start state |

**A fight is a spawn.** `RRST_FIGHTS` counts SPAWNS (`fl_tspawn`: a
Skirmish's setup and restart, an interception), and nothing else;
`RRST_SETUPS` (530, new) counts setups and is NAV's segment epoch
(`RRLN_SETUPS`, renamed from `RRLN_FIGHTS`: the same value NAV read
before). A recording's head (17.14) carries the Skirmish's enemy ship or
0FFh: FLT writes it so at the setup, and SHL's F9 and `rrsim.ring_to_rrc`
no longer patch it.

**A flight asked for and not yet set up is NO flight.** Between the
request (`RRSNF_NEW` / `LOAD` written) and FLT's next tick, STATE and SCENE
are the last flight's: VID's mode set shows nobody in the TGT well, SND's
song key ignores `FS_flags`' enemy (`sn_poll0`).

**The pilot.** Who flies an enemy is a property of the spawned enemy:
the spawn record is 11 bytes (byte 10 its PILOT id; `EVT_SPAWN` 11 bytes),
`spawn_enemy` keeps it in the block's `epilot` (offset 370, the block 371
bytes) and `despawn` clears it - so a segment begun mid-fight knows who
flies the enemy. The run's generator picks it from the enemy's faction and
the node's tier (`rrnav.pilot_for`, no draw: adding pilots moves no tick);
a Skirmish flies `PILOT_SKIRMISH`. Ids: 0 nobody, 1 KRAG (`RRPL_*`,
`rrsim PILOT_*`). No tick reads it.

**Numbers.** `RR_SIMVER` **24**: the start state moved - the block grew by
`epilot`; the NAV block is 121 bytes, `zs` at 87, `lane` and `llen` a byte
on; checkpoint CRCs follow. No tick rule changed: the ten `tests/regulus/*.rrc`
regenerated with the same inputs, events and tick counts (lengths equal but
`system-fighter-gunship-s5.rrc` 2,423 -> 2,424, its `EVT_SPAWN` a byte
longer). `RR_ABI` **43**: `RRSX_TPILOT`, `RRST_SETUPS`, the counters'
meaning, `RRLN_SETUPS`, `RRPL_*`.

**Bytes** (the images, against 951da0474): FLT 17,319 -> 17,362 (+43: the
three kinds in `fl_setup`, the spawn's pilot and fight count, the despawn's
pilot, INIT's second counter, FRAME's pilot byte); NAV 19,993 -> 20,001 (+8:
the interception's pilot, and `nv_depart` - NAV's own copy of `despawn`
at a departure - clearing it too: `regulusnav`'s long spool parted the
blocks at `epilot` until it did); SND 8,222 -> 8,230 (+8: the pending test); SHL
14,015 -> 14,006 (-9: F9's head patch out). VID: 13.5.2.

**Tests.** `regulus-run-new` (13.5.2's row).

### 12.9 `RR_SIMVER` 9: the speed stops at zero

The owner, off the first flights: *"the speed should always hit '0' on the
way by to negative (right now I go straight from moving forward to moving
backward with a single keypress)."* `rrsim.thrust_rule` is the rule word for
word; FLT's stage 4 is it bit for bit.

- **The thrust keys as before**: `THR_UP` alone adds `accel` a tick, up to
  `speed_max`; `THR_DN` alone takes it off, down to `-rev_max`; neither, or
  both, leave the speed alone - so letting go mid-deceleration keeps the
  speed it had.
- **A hold stops at 0.** A tick whose step would take a moving ship to 0 or
  past it (down: old > 0 >= new; up: old < 0 <= new) leaves the speed at
  EXACTLY 0 - never the remainder past it - and sets `thold` to that key's
  input bit (40h or 80h). While `thold`'s key stays down the hold is spent:
  the ship stays stopped, for as long as the key is held.
- **A new press goes on.** Each tick `thold` is ANDed with the word's two
  thrust bits before anything else, so one tick's word with the key up
  clears it, and the next press moves the ship from 0 at once - into reverse
  with Z, forward with A. There is NO dwell: the first tick of the new press
  is a full `accel`. Pressing the OTHER key alone clears the latch too and
  moves the ship that key's way (from a stop made with Z, A goes forward).
  With both held nothing moves and the latch waits for its key.
- **A stop made any other way has no latch**: a bump's stop (12.8, and the
  enemy's), or a start at 0. A key held then goes on from 0, as it did.
- **`thold`** is one byte of the block, at offset 44 - the byte after the
  enemy's position that was spare, so the block is still 320 bytes and no
  other field moved. It is the simulation's own state and not a property of
  the input's history, which is what makes it the same rule under a
  recording, the bot and NAV: a `.RRC` replays word by word and never needs
  the word before it; NAV's substituted word (17.7, 17.8) changes only the
  turn bits in a spool-up and carries no thrust bit at all in a jump or a
  drop-out - which lets go of the key as far as the latch is concerned, so a
  hold carried across a jump is a new press after it; the bot
  (`rrsim.bot_input`) slows to half speed and never asks for less than that,
  so no fight of its crosses 0 and `rrsim.py sweep --seeds 8` is the same
  table, line for line, as at `RR_SIMVER` 8.
- **The key is seen once a frame** (12.1): a release and a press that both
  fall inside one frame's time are not a release to the simulation. A frame
  is one to four ticks (27 to 110 ms), so a deliberate tap is seen and a
  flutter may not be.
- **Cost**: one AND to memory and a branch on every tick, and on a tick
  that thrusts a copy and a sign test: +36 cycles on the model's worst tick
  (15,984 to 16,020), 32 bytes of FLT.
- **The cockpit**: `RRSI_SPEED` (13's instrument block) already carries the
  speed SIGNED, with `speed_max` beside it, and `RRSC_MOVE` is negative in
  reverse; FLT publishes nothing new for this.

### 12.10 `RR_SIMVER` 10: the explosion, the debris field and the area things

The owner (2026-12-06): *"when a ship is killed, can it have an explosion
animation, and leave a debris field? Eventually the goal will be to be able
to 'salvage' from the field, and for sometimes cargo to be dropped that can
be towed into your ship (if it has room). We can implement those later
along, but I want to mention it so we plan for it in the way we write the
code."* `tools/rrsim.py` is the rule word for word (`THING`, `things_tick`,
`thing_drop`, `field_born`; FRAME's `fx_hull`, `fx_scale`, `fx_pt`,
`fx_burst`, `fd_field`, `frame_things`); FLT is it bit for bit, measured in
lockstep on all three machines (12.10.6).

**What was decided, and why.** The FIELD is SIMULATION: it is a thing in
the world - turned by the player's turns, moved by the player's speed,
measured, aged and removed by rules - and later salvage and towing read it,
so it lives in the block, in every checkpoint and in every recording's
start state. The EXPLOSION is COSMETIC: every piece of it is a function of
the field's own bytes (its place, `tage`, `tseed`) and the tick, so a
recording replays it exactly with nothing recorded for it, and FRAME keeps
nothing between packets for it but the tick it saw the player die. The
LOOT is simulation and the one thing that takes the generator: two draws at
the kill (12.10.2) - which changes every fight after a kill in a system
flight, and a Skirmish's next seed, so `RR_SIMVER` is 10 and the four
recordings are regenerated.

#### 12.10.1 The area things (the block grows 320 -> 360 bytes)

A small table of `TH_N` (2) records at the END of the block (offset 320, so
no field before it moved and NAV, which writes the local object, needs no
change), each `FST_SIZE` 20 bytes:

| offset | field | |
|---|---|---|
| 0 | db `tkind` | `TK_NONE` 0, `TK_FIELD` 1 (a debris field); reserved: `TK_POD` 2 (a towable cargo pod), `TK_WRECK` 3 |
| 1 | db `tflags` | `TF_SALV` 1 has salvage, `TF_CARGO` 2 has a cargo pod (both rolled at the kill), `TF_IN` 4 the player is inside it (phase 0's measure); bits 3-7 reserved (`TF_TOWED`, later) |
| 2 | db `tsrc` | what made it: the dead ship's `RRMDL_*` |
| 3 | db `tage` | ticks since it was born, to 255 |
| 4 | dw `tseed` | its pieces' cosmetic seed: the block's seed after the loot draws (no draw of its own) |
| 6 | 3 x p24 `T` | its place, hu, the player's frame (as the enemy's `P`) |
| 15 | db `trad` | its radius, 16 hu (`FIELD_RAD` by model: 8, 12, 10 - 64 to 96 m) |
| 16 | db `tloot` | its CONTENTS HANDLE: a loot record in the RUN block (12.10.4); 0FFh none - Phase 3 assigns it |
| 17 | dw `trange` | `rlen(T)` at the last phase 0 |
| 19 | db `tmodel` | a prop's model (a pod, a wreck: 12.10.7); 0FFh none |

**The table is PACKED**: the live things are 0 .. n-1, so thing 0's `tkind`
says whether there are any, and one compare is the whole of a tick's or a
turn's cost while there are none.

**Why a table beside the local object, not the local object generalised.**
The local object (12.8) is NAV's: NAV writes it at an arrival, clears it
at a departure and reads `lrange` for the interaction offer. Folding it
into the table would move bytes NAV and its reference read and save no
tick: the station is one turn and one `rlen` whichever record holds it.
The table is its sibling for the things a FIGHT makes (or later a mission
drops); a Phase 3 rework may fold the local object in as thing 0 once NAV
moves with it. One record per POINT, never per piece: a field is its CENTRE
in the simulation and its pieces are derived at draw time from its seed, so
a turn costs one `rot3` of three words a thing, not one a piece.

**The rules** (the tick's step 9c, after the local object's envelope; and
step 0, where a finished fight's tick ages them):

- **Born** at the kill (step 14, `EV_E_DEAD`): into the first empty record,
  else over the OLDEST (the greatest `tage`, the first of equals) - at most
  two fields an area instance, the newest replacing the oldest. `T = P` (all
  24 bits), `trange` the enemy's range, `tage` 0, `tloot` and `tmodel`
  0FFh, the loot rolled (12.10.2); `EV2_FIELD` (2000h) in `events2`.
- **Turned** by every player turn, after the local object (`rot_pos` on its
  integer words, as `P` and `L`).
- **Moved** by the player's speed alone every tick (`T.z -= pspeed`: it is
  still in the world). The dead ship's velocity is dropped: 6 bytes and two
  `rot2`s a turn would buy under 65 m of movement over the explosion; the
  pieces drift cosmetically.
- **Aged** every tick, to 255 - also on a FINISHED fight's frozen ticks and
  the dissolving tick (step 0), so an explosion plays on while a Skirmish
  stands frozen at its result.
- **Measured** on PHASE 0 only (`trange = rlen(T)`; `TF_IN` = `trange <
  trad << 4`): phase 0 is the model's cheapest phase (14,220 against phase
  1's 16,108), so the measure adds nothing to the worst tick. At or past
  `FENCE` (14.5 km) the thing is GONE: dropped, the ones after it moving
  down a place.
- **Cleared by a jump**: a tick whose NAV block says `NM_JUMP` (its mode
  byte, offset 0: NAV ticks first and set it at the departure) clears the
  table. A field does not cross a jump; an interception (mode AREA or DROP)
  leaves it where it is.
- **Persists** otherwise: for the life of the area instance, out of view
  and back (drawn to 12 km, kept to 14.5 km), through the encounter
  dissolving in a SYSTEM flight (12.8: `despawn` does not touch the
  table), until the fence, a jump, a newer field over it, or a new setup
  (the block is zeroed).
- **No collision**: flying into a field touches nothing and pushes nothing;
  `TF_IN` is published (12.10.5) for the SALVAGE interaction and a later
  hazard rule.

#### 12.10.2 The loot roll (built now: two bits)

At the kill, ONE DRAW A DECISION (the sim's rule): `draw < SALV_CH[model]`
sets `TF_SALV`, then `draw < CARGO_CH[model]` sets `TF_CARGO` - fighter 160
and 32, gunship 224 and 64, raider 192 and 128 of 256 (raiders carry
cargo): first numbers, not a balance pass. What the salvage IS and which
commodity a pod carries are NOT rolled here: they are the RUN block's loot
record's (12.10.4), resolved when the player salvages, from the run's own
generator - so the simulation's stream carries exactly two draws a kill
however rich the loot tables grow, and a loot table can change without
`RR_SIMVER` moving.

*`RR_SIMVER` 33 (Wave H6, 19.10.1): a field born with `TF_CARGO` also
leaves a CARGO POD (`TK_POD`, `tloot` `LOOT_KILL`, the field's seed and
place) in the first EMPTY thing, no draw; and FRAME draws a pod as object 0
while no enemy or hull holds it.*

#### 12.10.3 What FRAME draws now (cosmetic, from what FLT can publish)

Every piece is a function of the block (the thing's `T`, `tage`, `tseed`,
`trad`, `trange`, and `tick`); a direction is `FX_DIR`, sixteen unit
vectors in s.6 (a Fibonacci sphere), copied with `FD_SHARD` into FLT's
scratch at setup because FRAME reads STATE, not the module. **A burst or a
field is a BILLBOARD**: its centre is projected once (`fx_scale`: drawn only
when it projects and is at least `FX_ZMIN` = 64 hu ahead), the scale `kx =
(fx << 6) / z`, `ky = (fy << 6) / z` is two divides, and a piece `r` hu
along `d` is at `(cx + mulhi(d.x kx, r << 4), cy - mulhi(d.y ky, r << 4))`,
kept only on the view - an IMUL's DX, no divide a piece. (Projecting every
piece was built first and measured: W1.FRAME +30k cycles a frame on CGA.)

| stage | `tage` | what |
|---|---|---|
| the hull | 0..5 (`EX_HULL`) | the dead ship stays as OBJECT 0 at `T`, its last attitude, its model (`tsrc`), its level by `trange`, with `RRSC_FLASH`[0] = 2: drawn WHITE by R3D's flash (11.3.2) - the same faces, never a second draw. While an enemy is alive object 0 is the enemy's and no hull is drawn |
| the fragments | 0..47 (`EXPL_T`, 1.32 s) | `FX_NFRAG` (6) LINES: fragment i along `FX_DIR[((tseed >> 4) + 5i) & 15]` at `v = 4 + ((tseed >> 2i) & 3)` hu a tick; its head `v x a` out, its tail `v x max(0, (5a - 48) >> 2)` - a starburst from the hull that detaches at a ~10 and shortens to nothing; both ends on the view or the fragment is not drawn; ink `INK_FX[a >> 4]`: sun 7, glow 0, red 3 (white, white, magenta on CGA; lit on Hercules) |
| the fireball | 0..15 (`FX_CORE`) | a flare-kind MARK at the centre in sun 7, which R3D twinkles |
| the field | 48 on | under 12 km (`FD_DRAW` 24,000 hu): ONE `RRSC_FIELD` record (`RR_ABI` 18, 12.10.7) - its centre projected once (`fx_scale`), its radius `rad = (trad << 4) + (tage >> FD_DRIFT 2)` (the pieces drift out), `rx = min(127, (rad kx) >> 6)`, `ry` likewise by `ky`, `n = min(FD_N 16, FD_N0 1 + (rx >> 2))` points, `tseed`, the tick, inks red 0 (rust: the dots and the plates' bodies) and hull 4 (the shards and the plates' lit edges), the embers' ink `INK_FD_HOT[tage >> 5]`, the view's roll `fd_roll` (`RR_ABI` 19) - and `RRSF_FIELD`; R3D makes the pieces. Past 12 km: nothing. (Before `RR_ABI` 16 FLT drew a stand-in here: three shard LINES and a glint MARK under 1.5 km, one glint to 12 km - 12.10.6's "before" rows) |

**The player's own death** has no field and no hull: FRAME notes the tick
it first sees `EV_P_DEAD` (`SC_pdt`, FrameState `pdt`), and while the
result is `RES_LOST` and `(tick - pdt) & 0FFFFh < EXPL_T` it draws the same
burst at (0, 0, `PD_Z` = 200 hu) with the block's seed - fragments flying
out past the glass - and holds `RRSX_PFLASH` at 2: the cockpit flashes for
the 1.3 s. The comm is `RRCM_DEATH` as before.

**Sharing the packet's slots.** Lines are the crosshair (2), the live
slots' bolts, the beams, then the things in table order, then the death
burst - each refused past `RRSC_MAXLINE` (8). Marks are the slots'
missiles and flares, then the things', then the burst's, cut at 4. A shot
or a missile is never displaced by debris; debris loses pieces in a heavy
frame (the killing frame, with two beam lines, draws four fragments). FLT
stops working out fragments once the lines are full.

**Timing in a Skirmish.** The tick freezes at the result as before and the
things still age, so the explosion plays in a frozen world. SHL shows
RESULT `SH_RESWAIT` (55) ticks after it sees the result (15.1) and the
explosion is 48: **it plays whole before the result screen, with no change
to SHL**, and the field is on the glass for the last 7 ticks. FLT's restart
(109 ticks) zeroes the block, the field with it. In a SYSTEM flight the
encounter dissolves on the next tick and the field stays: the hull is drawn
from the THING, not the enemy, so it survives `despawn`.

**Sound**: `EV_E_DEAD` and `EV_P_DEAD` already start SND's `boom` effect
(group 2, priority 9: 14.3) and the victory and death stings; nothing new is
asked of SND. `EV2_FIELD` is there for a later "debris settles" cue.

**The radar**: the cockpit's scope plots the enemy from `RRSI_POS` and no
object 1; a field is published in RRSA (12.10.5) and is not on the scope
today - 12.10.8 proposes the change.

#### 12.10.4 The hooks for later (specified, NOT built)

**The loot record** (Phase 3's RUN block, `RRST_RUN`; never the simulation
block): a ring of 8 records of 8 bytes -

```
db kind      0 none, 1 salvage, 2 a cargo pod
db src       the dead ship's RRMDL_* (the field's tsrc) and, high nibble, its
             faction (NAV's spawn record)
db class     salvage: SCRAP, PARTS, WEAPON, MODULE (by a draw of the RUN's
             generator at the SALVAGE screen); a pod: its commodity id
db qty       units (salvage) or mass in tonnes (a pod)
dw seed      the RUN generator's state that rolled it (a reopened screen
             is the same screen)
db area      the area instance it belongs to (dropped at the next jump,
             with its field)
db state     0 untouched, 1 partly taken, 2 empty
```

The field's `tloot` is that record's index. Phase 3 assigns it at the kill
(an EVENT in a recording, 17.14, as a screen's outcome is) and fills
`class`/`qty` at the first salvage - the simulation's two bits say THAT
there is loot and the RUN block says WHAT.

**SALVAGE** is an interaction row (17.10's table; prompt 5, `SALVAGE`, is
already in it): the condition `IC_IN_FIELD` (new: a thing's `TF_IN` with
`TF_SALV`, the ship under `DOCK_SPEED`), the prompt `ENTER: SALVAGE`, the
screen a panel (17.12's `PF_VIEW`, pausing): the loot record, take or
leave, the hold's room. Taking writes the RUN block and clears `TF_SALV`
through an EVENT (17.14), as a dock's outcome does. No tick runs on the
screen.

*Superseded for the pod (19.10, Wave H6, `RR_ABI` 73): there is no tow - a
pod is taken INTO the hold - and a kill's pod is born with its field, not at
a salvage; the loot record is 19.10's four bytes, not the eight below.*

**TOWABLE CARGO** is its own thing: at the first salvage of a field with
`TF_CARGO`, the RUN block's pod record is made and a `TK_POD` thing spawned
at the field's centre plus a seeded offset (`tmodel` the pod prop, `trad`
its tow range, `tloot` its record) and `TF_CARGO` cleared. **The tow**:
Enter inside `trad << 4` of a pod under the tow speed sets `TF_TOWED`; the
tick then holds the pod at a fixed offset behind the ship (its `T` written,
not moved by speed), and its MASS slows the ship through the stat block
(`accel` and `speed_max` reduced by mass over the hull's tow rating -
outfitting's derived block, REGULUS-PLAN 9, so the simulation reads only
the block it always read). Docking with a towed pod delivers it into the
hold if there is room (Phase 4's cargo module), else it stays towed. A tow
is cut by Enter, a bump, or a hull hit past a threshold: the pod becomes a
free `TK_POD` where it is. **A TOWED pod crosses a jump; nothing else in
the table does**: at the departure the tow is the RUN block's (the pod's
record says towed) and the arrival re-spawns it behind the ship. An
INTERCEPTION does not touch it (its encounter is in the same area).

**What a recording carries.** The things are in the block, so a recording's
start state and every checkpoint carry them; a salvage or a tow's outcome
is an EVENT (17.14). A recording never carries a loot record's contents:
those are the RUN block's, outside the simulation's CRC.

**Memory**: 40 bytes of the block an area (two things; the block may grow
to `RRST_NAV` = 384, so a third thing fits and a fourth does not), the loot
ring 64 bytes of RUN, RRSA 26 bytes of SCENE.

#### 12.10.5 RRSA: the things for the cockpit (`RR_ABI` 14)

A NEW record after RRSX in SCENE, `RRSA` = 592 (`RRSX + RRSX_SIZE`; the gap
to `RRSNX` at 640 was RRSX's to grow into), written raw by FLT's FRAME
every frame; nothing reads it yet:

| offset | field |
|---|---|
| 0 `RRSA_FLAGS` | db `RRSIF_LIVE` |
| 1 `RRSA_N` | db the live things (the first N records) |
| 2 `RRSA_THING` | 2 x `RRSAT_SIZE` (12): db `RRSAT_KIND` (`TK_*`), db `RRSAT_FLAGS` (`RRSAF_SALV` 1, `RRSAF_CARGO` 2, `RRSAF_IN` 4), dw `RRSAT_RANGE` (hu), 3 x dw `RRSAT_POS` (the sim's frame, y UP, hu), db `RRSAT_AGE` (an explosion plays while < 48), db `RRSAT_LOOT` (0FFh none) |

`RRSA_SIZE` 26. Nothing above it moved, so RRSX and the NAV extension are
where they were; `RR_ABI` is 14 because STATE's block and SCENE's map grew.
The cockpit's later uses: a SALVAGE/CARGO readout off the flags, a field on
the scope off `RRSAT_POS`, "IN DEBRIS" off `RRSAF_IN`.

#### 12.10.6 What it costs (measured, MartyPC, the host stepping FLT)

`rrsim.py ops`, the worst tick: **16,020 -> 16,108** (+88, phase 1): the
two new guards - the turn's thing test and step 9c's - billed on every tick
of the worst case, which has no thing; no other line moved. On the guest
those are two `cmp byte [mem], 0` / `je` (about 50 cycles), the price of the
feature with no thing alive. A thing's own cost is a `rot3` of three words
on a turning tick, the `T.z` subtraction and the age every tick, and an
`rlen` every third: a SYSTEM flight, a field 350 m ahead, no input: W1.TICK
4,470 mean a tick against 3,910 with the field cleared (CGA; Hercules and
VGA the same to 2%). A frozen Skirmish tick during its explosion: 1,640.

W1.FRAME and W2.DRAW, thousands of cycles a frame (mean / worst), a SYSTEM
flight (area PLANET, NAV's station 3 km off), a gunship 350 m ahead, two or
three ticks a frame:

| | CGA FRAME | CGA DRAW | CGA both | Hercules both | VGA both |
|---|---|---|---|---|---|
| the gunship alive | 12.0 / 12.1 | 278 / 337 | 290 / 349 | 292 / 429 | 293 / 345 |
| the hull, white (`tage` < 6) | 31.5 / 34.4 | 244 / 267 | 276 / 295 | 271 / 295 | 272 / 276 |
| the fragments (6..47) | 31.5 / 35.2 | 201 / 252 | 233 / 284 | 269 / 325 | 234 / 279 |
| the field, 350 m | 25.3 / 28.3 | 237 / 260 | 263 / 286 | 292 / 317 | 256 / 334 |
| the field, 2 km (one glint) | 14.9 / 18.3 | 223 / 244 | 238 / 258 | 269 / 289 | 248 / 277 |
| no field (cleared) | 11.5 / 15.0 | 215 / 230 | 226 / 241 | 261 / 279 | 237 / 268 |

So **the explosion costs less than the ship it replaces**: W1.FRAME +20k for
the fragments, R3D's mesh gone - the frame is 25-60k cycles cheaper while
it plays, on all three. **The field afterwards** costs ~37k a frame near on
CGA (FRAME +14k, R3D +23k: three short lines and a mark, whose fixed costs
in R3D dwarf their pixels), about 12% of the CGA target, and ~11k far (one
glint). That is the price of drawing it with lines and marks, and the
renderer pass (12.10.7) is what cuts it - built: 15.4k near on CGA, ~12k
far, as ten points (`RR_ABI` 16); as the sixteen-piece wreck (`RR_ABI`
17) 24.5k near and 11.6k far (12.10.7's tables).

**Lockstep**: the guest's blocks and its packet - object 0, the lines, the
marks, the flash, RRSX's `PFLASH` and RRSA - equal `frame_objects` +
`frame_publish` after EVERY frame: a Skirmish from the kill through the
explosion to the RESULT screen (27 frames), a SYSTEM flight from the kill
through ~380 ticks of the field (pulled to 300 m, pushed to 2 km, then
cleared), on CGA, Hercules and VGA. `tests/regulusflight.py` still steps its
own fights in lockstep (none of its scripts kills).

**FLT** is 15,659 bytes of image (+~1,000: the things in the tick, the
bursts, the fields, RRSA), 56.4% of its 28KB slot.

#### 12.10.7 The debris field, drawn by the renderer (`RR_ABI` 16, built 2026-12-06; the wreck, `RR_ABI` 18, the same day; turning with the roll, `RR_ABI` 19, the same day)

FLT publishes a field as ONE record and R3D makes its pieces. Nothing in
the simulation moved: `RR_SIMVER` is 10 still, the tick is byte for byte
the same, and `tests/regulus/*.rrc` replay as before (`rrsim.py
--selfcheck`). `tools/rrrender.py`'s `field_pieces` and `draw_fields` are
the rule; `tools/rrexact.py MACHINE ADAPTER fd` pins it with 24 scenes (a
near field over a planet and a ship with the dust and the records full, the
tick moving it five frames running, two fields, a far one, the view's four
corners, centred off it, the largest and a point, plates cut at the view's
bottom, with the marks and a flash, under NAV markers moved frame to frame,
with streaks, in a sub-window, fewer, gone; the embers' ink and the seed
varied scene to scene) - ALL OK on all four paths: CGA, Hercules into
COMPOSE beside a colour card, the lone Hercules' two pages (`hercpage`:
each page's history erasing its own; both pages drawn) and the planar card.

**The record** (`RRSC_FIELD`, 11.1): after the marks, `RRSC_NFIELD` (0..2)
then two 14-byte records (`RRSFD_SIZE`; 12 at `RR_ABI` 16) - centre `cx,
cy` (view pixels, signed), radii `rx, ry` (pixels, saturated at 127),
`seed`, `n` (points, 0..16), the tick's low byte, two inks, and at
`RRSFD_HOT` (12) the EMBERS' ink (`RRSFD_COLD` 0FFh: none), at
`RRSFD_ROLL` (13, the pad byte until `RR_ABI` 20) the view's ROLL -
read only when `RRSC_FLAGS` has `RRSF_FIELD` (8). `RRSC_XEND` 464 -> 490 ->
494. FLT's `fl_fdfield` (`rrsim.fd_field`): drawn under 12 km (`FD_DRAW`)
when the centre projects (`fx_scale`); `rad = (trad << 4) + (tage >>
FD_DRIFT)` (`FD_DRIFT` 2: the pieces drift out ~63 hu over the field's
first seven seconds, then stop - `tage` saturates at 255), `rx = min(127,
(rad kx) >> 6)`, `ry` by `ky`; `n = min(FD_N 16, FD_N0 1 + (rx >> 2))` - 16
near, 8 at 1 km and 4 at 2 km on CGA and VGA, one point from 6 km on; inks
red 0 (`INK_FD`: rust - magenta on CGA, dark red on VGA) and hull 4 (white,
VGA's light grey); the embers' `INK_FD_HOT[tage >> 5]` - sun 2 (yellow) to
`tage` 95, sun 0 (orange) to 127, red 3 to 191, then cold. FRAME projects
nothing more: no lines, no glint.

**The pieces (the WRECK, `RR_ABI` 18)** come from a FIXED TABLE of 32
points (`r3_fpts` = `FIELD_PTS`; the selfcheck reads the assembly's copy):
bins of a radius in 16 by their centres, and since `RR_ABI` 17 not a disc
but a CLUSTER - most points inside half the radius, denser toward the
centre, two outliers at 0.7..0.9 (points 7 and 23) - so a field reads as
one broken thing and not as a scatter the dust could make. A point is `ex =
kx | sx << 7 | shard << 6 | phase << 5 | ember << 4`, `ey = (16 + ky) | sy
<< 7 | plate << 5`. The seed picks the run - points `st, st + 1, ...`, `st
= (seed & 7) * 2`, at most 16, so the run ends in the table - and the
mirror: seed bit 15 flips x's sign, bit 8 y's (the ink swap of `RR_ABI` 16
is gone: the inks have roles now). Until `RR_ABI` 19 the radii made two
tables of 16, `TX[k] = ((2k + 1) rx) >> 5` and `TY` by `ry`, and a piece
was `x = cx -+ TX[kx]`, `y = cy -+ TY[ky]` - screen-upright whatever the
view's roll; since then the same points are kept POLAR and turned with the
roll (below). Off the view, not drawn. What a point draws:

| kind | where in the table | what |
|---|---|---|
| PLATE | 0, 5, 10, 16, 21, 26 (any run of 16 holds three, any run of 6 one) | a chunk of hull: `FIELD_PLATE_LO`'s 2 rows (CGA, the planar card) or `FIELD_PLATE_HI`'s 3 (Hercules), one of four tumble shapes by `((tick >> 3) + 2 phase) & 3`, its top row in ink1 (a lit edge) over its body in ink0, PLACED in the point's card byte (left pixel `(x & -ppb) + min(x & pm, ppb - width)`) so a row is one byte; rows past the view's bottom not drawn |
| SHARD | `ex` bit 6 | `TUMBLE[((tick >> 2) + 2 phase) & 3]` = 3, 2, 1, 2 pixels in ink1, cut at the byte's end |
| EMBER | 2, 9, 18, 25 (near the centre) | a dot in the hot ink while there is one, then a dot |
| DOT | the rest | two pixels in ink0, cut at the byte's end |

So on CGA the wreck is magenta chips and white-topped magenta slabs where
the dust is single white pixels; on VGA dark-rust chips and grey-on-rust
slabs; on Hercules, with one ink, the SHAPES carry it - six-pixel slabs and
tumbling shards against one-pixel dust. Embers glow yellow, orange, red and
go out over the field's first seven seconds.

**Each piece is ONE BYTE of the dust's kind**: a byte record after the
dust's (`r3_dkc`, `R3_DKMAX` = 40 a frame between them, `RRD_MAXDUST` 80),
so last frame's are erased by `r3_erase`, listed by `r3_dirty` and kept per
page by `r3_hswap` - the code that always ran for the dust, so no
field-specific erase, list or page history. A plate is a record a ROW, so
a point is taken only while a plate's rows of records are left (`R3_FPLR`:
no piece is ever cut by the records); sixteen points near are 19 records
on CGA and VGA (22 on Hercules), of the 24 the dust leaves. The pieces are drawn LAST, after
the marks and the markers (a ship or a planet never hides debris in front
of it): `r3_lndrawx` and `r3_lndrawn` end in `r3_fddraw`. In R3D, a piece
reads no variable: the field's constants (its centre, the view, the last
point, the inks, the shards' and plates' masks; since `RR_ABI` 19 the
mirror and roll as the turn's patched `NEG`/`ADD`) are PATCHED into the loop - the inks, the mirror and the
last point only when the record's seed, `n`, inks or embers' ink moved
(`r3_fdks`: a field at rest patches them once) - so a dot or a shard is two
`XLAT`s, its row's offset, one more `XLAT` for its pixels (`r3_ftab`'s mask
runs by `x & pm`) and the byte (the planar card's plotted after by
`r3_dplotp0`); a plate leaves the loop for its rows (`r3_fplm`'s masks by
shape, row and `x & pm`).

**Turning with the roll (`RR_ABI` 20).** The owner, of the wreck as first
built: *"Spacing and style looks good. It does not rotate with the ship,
though."* The pieces were laid out in SCREEN space about the projected
centre, so a roll turned the stars, the ships and the planet and left the
wreck upright. Now FLT publishes the view's roll in the record
(`RRSFD_ROLL`, `rrsim.fd_roll`): the angle, 0..255 a turn, of `(-WY.x,
WY.y)` - where the world's up lies on the view, `WY` being the world's y
axis in the player's frame (`RR_SIMVER` 8's W, kept always) - by an octant
and a 65-byte arctangent table (`fd_atan`): ONE `DIV`, no `MUL`, and made
again only when `WY` moved. Turning about the CENTRE, the pattern cannot
swim against it under pitch or yaw - but that angle was the world's up
at the VIEW'S centre, which is the field's only when the field is there.
**At the field (2026-12-07; the planet's fault, 17.9's *The lit side is
the world's*).** The owner, still 60 m from a field, yawed it across the
view with no roll: the cluster tilted one way at the left, stood upright
at the centre and tilted the other way at the right. Pitched against the
world, a yaw alone mixes `WY.z` into `WY.x`, so the old angle swung by up
to 140 degrees across the view (`rrsim.field_holds`' red arm). The roll is
now where the world's up lies on the view AT THE FIELD, read in the
field's own frame - the view turned the shortest way that brings the
field to the centre, `night_vec`'s frame, which is the rotation part of
the true projection there (its rest, a stretch along the radius, is the
perspective a billboard leaves out). With `L` = `WY` and `c` the centre
(`SC_fc`) and `r` its `trange` (~`|c|`: a turn does not change it), no
unit vector and no square root (`rrsim.fd_roll`):

    ux = (L.x c.z - c.x L.z) >> 14,   uy = (L.y c.z - c.y L.z) >> 14
    w  = (L.x c.y - L.y c.x) >> 14,   D  = r + c.z  (unsigned)
    q  = +-((|w| << 14) / D)  (a DIV; w's sign)
    X  = ux + ((c.y q) >> 14),         Y  = uy - ((c.x q) >> 14)
    roll = the angle of (-X, Y), as before (octant, fd_atan)

(`(X, Y)` is the turned up times `|c|`; at the centre it is `(L.x, L.y)`
scaled. Every word fits for any field drawn: `field_holds` throws 20,000
far ones at the views' corners.) Eight `IMUL`s and a `DIV`, made again
only when `WY`, the centre or `D` moved (`SC_fwy`, now 12 bytes, and
`SC_fd`; at rest seven compares). `field_holds` (in `rrsim --selfcheck`):
16,640 views - four noses pitched and rolled against the world, the field
60 m and 1 km ahead, yawed and pitched through the whole CGA and Hercules
views at four rolls - the record's roll and the pieces' fitted pattern
hold within 2.6 degrees past the turn's own holonomy (two of the table's
1.4-degree steps allowed), and a roll turns them one for one; the old rule
fails it (by up to 140 degrees). Publish only: `RR_ABI` and `RR_SIMVER`
stand, R3D is unchanged; `fl_fdfield` +230 bytes. What it costs (`rrbench scenes`, scene F - the
field near, swinging - FLT's FRAME stage frame by frame against the base,
80 frames): CGA +1.46k cycles mean (+2.1k median: a frame that turns with
the field in view), Hercules +1.51k, VGA +1.57k, on a FRAME stage of
19.6-19.8k; scenes C and E (no field) +-0.2k. The old rule's one `DIV`
was ~0.5k when `WY` moved.
Looking along the world's y axis `X, Y` are short and the angle coarse
(`(0, 0)`: 0) - the one place the wreck's turn is not the stars'. The table (`r3_fpts` =
`rrrender.FIELD_POLAR`, 96 bytes) holds each point as `(flags, r, a)`:
`r` 0..127 of the unit disc and `a` 0..255 a turn from the view's right
toward its up, the same 32 positions as the bins (an upright field draws
within 2 pixels of `RR_ABI` 18's, the selfcheck's test). A piece is:

    a' = 128 - a (seed bit 15), -a' (seed bit 8)   the mirror
    b  = (a' + roll) & 255
    X  = (((r rx) >> 7) COS[b]) >> 7,   Y = (((r ry) >> 7) COS[b - 64]) >> 7
    x  = cx + X,   y = cy - Y

(`COS[k]` = 127 cos(2 pi k / 256) rounded, `r3_fcos`, 256 bytes; every
shift floored). 256 steps a turn is 1.4 degrees, so nothing snaps: at the
game's highest roll rate a frame turns 1 to 3 steps (~2.5 degrees). R3D keeps two caches,
each keyed by what it depends on: `r3_frr` the points' `(r rx) >> 7`,
`(r ry) >> 7` (two `MUL`s a point) while the radii, `n` and the run hold
(`r3_fska`), and `r3_frot` the turned `(flags, X, Y)` (two `IMUL`s a point,
two `XLAT`s) while the roll and the mirror hold too (`r3_fskb`). So a field
at REST - radii and roll unchanged - turns nothing, and its per-frame loop
reads one byte and a word a point, no `XLAT`, no sign test (cheaper than
`RR_ABI` 18's); a ROLLING field turns every frame; an approaching one
scales and turns. The plates and shards are not turned: they are byte rows
of a card, and a turned plate would be a mask a roll step (16 a shape x 4
shapes x 2..3 rows x `x & pm` - ~2-6 KB of tables for R3D's planar and
Hercules builds) or a per-pixel plot; at their two or three rows by six
pixels the eye reads the PATTERN's turn, not the chips'. The burst (12.10.6)
does not turn either: its `FX_DIR` directions are the view's, so a roll
during the half-second burst leaves its streaks upright (folding `roll >>
4` into the `FX_DIR` index would turn it in 22.5-degree steps for one add).
`rrexact fd`'s eleven roll scenes (a field at rest under the view's roll
0 -> 1 -> 2, across a step, then 37, 64, 128, 200, 255 and back to 0, each
mirror; then the roll and the radii moving together three frames running)
are ALL OK on all four paths.

What the turn costs, the same bench at rest (no key held) and ROLLING (E
held: the game's highest roll rate, 1 to 3 steps a frame), W1.FRAME + W2.DRAW
above the same flight with no field, thousands of cycles, mean / worst
frame of 47 (frame by frame against the no-field run), `RR_ABI` 18 -> 19:

| | CGA | Hercules | VGA |
|---|---|---|---|
| at rest, 350 m | 23.5 / 26.0 -> **22.8 / 24.0** | 22.8 / 26.4 -> 22.1 / 24.4 | 25.7 / 90.7 -> 23.3 / 79.0 |
| at rest, 1 km | 15.1 / 16.3 -> 14.9 / 17.3 | 21.3 / 24.9 -> 20.8 / 24.4 | 12.9 / 45.7 -> 15.8 / 67.3 |
| at rest, 2 km | 11.5 / 15.2 -> 11.6 / 14.0 | 13.9 / 17.4 -> 13.8 / 18.4 | 9.8 / 64.9 -> 10.2 / 24.1 |
| rolling, 350 m | 23.9 / 27.3 -> **33.5 / 35.8** | 22.9 / 26.5 -> 30.0 / 33.6 | 22.6 / 58.5 -> 32.6 / 99.0 |
| rolling, 1 km | 15.4 / 18.8 -> 19.9 / 23.1 | 21.6 / 26.1 -> 28.2 / 31.6 | 15.0 / 75.0 -> 20.3 / 76.2 |
| rolling, 2 km | 11.6 / 13.9 -> 14.4 / 16.8 | 13.7 / 15.0 -> 17.9 / 21.3 | 10.8 / 54.2 -> 18.4 / 82.7 |

(VGA's worst frames are the planar card's own outliers, there with no field
too.) At rest FLT pays +0.15k (the `WY` compare, the roll byte) and R3D
saves 0.1-0.9k (the loop's lost `XLAT`s and sign tests). Rolling, FLT pays
the `DIV` (+0.9-1.4k) and R3D turns every point every frame: ~510 cycles a
point, sixteen near, +8.2k on CGA. The lever not taken: a quarter-square
product table (512 bytes of words) in place of the two `IMUL`s, ~80 cycles
a point. Bytes, image: rr3dc 20,207 -> 20,603, rr3dh 20,687 -> 21,083,
rr3dp 20,952 -> 21,346, rr3dk 20,586 -> 20,982 (+394 to +396: the points
64 -> 96, the cosine 256, the turn's code and the caches' keys, the bins'
32-byte dot run gone) and 80 bytes of bss (`r3_frr`, `r3_frot`); FLT
15,561 -> 15,761 (the 65-byte `fd_atan`, the roll's code, its cache in
`SC_fwy`/`SC_frl`).

**The plain frame pays nothing**: the field's door is behind the
extension's (`RRSF_EXT` then `RRSF_FIELD` and a new `RRSC_SEQ`), and the
Skirmish bad scene (6.5's bench, 120 frames, areas EMPTY and PLANET) is the
same to the noise on all three adapters: CGA 326k / 388k mean before and
after, Hercules 369k / 443k, VGA 298k / 353k.

**Held in a fight** (2026-12-06): `tests/regulusframe.py` compares, every
frame of its two fights on CGA and Hercules, `RRSF_FIELD` (set exactly when
`frame_publish` has a field) and `RRSC_NFIELD`'s 14-byte records against
`fd_field`'s. A field is born only at a kill, so the second fight's enemy
is left a hull of 1 and no shields at frame 60, in the guest's block and
the reference's alike, and the compare runs past the result - the
explosion, then the field - until SHL's result screen takes the mode (the
row fails if no frame had a field). Red: the flag not set (frame 183,
`RRSF_FIELD 0, rrsim 1 fields`), the record's tick one out (its record).

**What it costs** (MartyPC, `rrbench`'s fight with the enemy cleared and
thing 0 pinned as a field each frame - trad 12, `tage` 255, 700 hu ahead
(350 m), 2,000 (1 km), 4,000 (2 km) - the guest's record checked against
`fd_field` every frame; W1.FRAME + W2.DRAW above the same flight with no
field, thousands of cycles a frame, mean over 45 frames, `RR_ABI` 15 -> 16):

| | CGA | Hercules | VGA |
|---|---|---|---|
| the field 350 m (10 points; 16 before) | 40.4 -> **15.4** | 35.2 -> 14.8 | 36.2 -> 15.0 |
| the field 1 km (9 points) | 40.8 -> 14.5 | 35.3 -> 14.5 | 33.7 -> 15.7 |
| the field 2 km (6 points; one glint before) | 9.5 -> 12.2 | 8.5 -> 13.1 | 8.5 -> 11.8 |
| the burst (`tage` swept 0..47: the lines, unchanged) | 70.3 -> 69.9 | 80.0 -> 73.0 | 63.9 -> 59.5 |

and V.PRESENT on CGA +7.2k -> +4.0k near (the pieces' bytes, VIDC's copy).
Of the near field's 15.4k on CGA, FLT's FRAME is +3.8k (the thing, its one
projection, the record) and R3D +11.6k: some 3.8k fixed - the extension's
copy, the door, the patches, the counts - and about 780 cycles a POINT, of
which ~640 make and plot the byte and ~140 are its erase and list next
frame. A field approaching or receding rebuilds TX and TY every frame:
+1.1k. Two near fields at once take the 40 records between them (the dust
first). **The target was 15k near on CGA, from 37k; it is 15.4k.** The
levers left, each measured or counted: `FD_N` 9 (-0.8k a point, and the
field reads thinner); the per-point list copy folded into the loop (~55 a
point, needs a register the loop has not got); the fixed `MUL`/`DIV`s of
`r3_fddraw` and `r3_fdone` (~330); a 4x unrolled loop with no flag tests
(~50 a point for ~300 bytes of image). The far field is dearer than the one
glint it replaces (+3k at 2 km): six pieces against a single mark.

**What the wreck costs (`RR_ABI` 18)**, the same bench (area EMPTY, the
guest's record checked against `fd_field` every frame; W1.FRAME + W2.DRAW
above the same flight with no field, thousands of cycles, mean over 47
frames), `RR_ABI` 16's ten points -> the wreck's sixteen:

| | CGA | Hercules | VGA |
|---|---|---|---|
| the field 350 m (16 points, 3 plates; 10 before) | 15.5 -> **24.5** | 14.9 -> 23.0 | 15.3 -> 22.6 |
| the field 1 km (CGA, VGA 8 points; Hercules 14) | 14.7 -> 15.0 | 14.5 -> 21.0 | 13.6 -> 14.4 |
| the field 2 km (CGA, VGA 4 points; Hercules 7) | 12.1 -> **11.6** | 13.3 -> 13.6 | 11.6 -> 12.2 |
| no field | 48.7 -> 48.6 | 46.5 -> 46.7 | 50.7 -> 50.2 |

and V.PRESENT on CGA +4.0k -> +7.7k near, +2.4k -> +2.1k far (VIDC's copy
of the bytes; the planar card and the Hercules pay none here: they draw the
hidden page). With no field nothing of it runs (the field's code is behind
`RRSF_FIELD`): the whole frame over the planet (area PLANET, enemy cleared)
is the same before and after - CGA 158k -> 159k mean, Hercules 165k ->
165k, VGA 147k -> 147k (one VGA frame of the 47 at 262k worst, against
194k before, is a single outlier in a run that draws no field). Hercules'
focal length is larger, so its field is bigger at
the same range and keeps more points. **The targets were 20k near and 10k
far on CGA; it is 24.5k and 11.6k, and neither is met.** Where the cycles
go (one near CGA frame traced instruction by instruction): FLT ~3.4k (the
centre's projection, `fl_proj` + `fl_fxsc`, which the burst shares, ~1.8k;
`fl_fdfield` ~1.5k: two `MUL`s and the record), R3D's fixed part ~2.4k
(`r3_xtra`'s copy and door, `r3_fddraw`'s counts and list, the patches),
then ~700 cycles a RECORD in `r3_fdone` - nineteen records near - and ~190
more for its erase, list and list copy next frame. Sixteen points are at
least sixteen records, so sixteen pieces near cost ~20k at the very least
with this loop; the levers that would close the gap, none taken: plates of
one row (they stop reading as chunks); a signed TX/TY table (the per-point
sign tests, ~40 a point, the table built twice as long while the range
changes); a short loop-closing branch (~14 a point, needs ~20 bytes out of
the loop body); the per-point record check hoisted (~11 a point, net ~110
after the test that hoists it). Folding the list copy into the loop (~55 a
point) needs a register the loop has not got, and a pointer in memory costs
what it saves. The fixed `MUL`s of `fl_fdfield`'s record index and the
extension's copy of both records went (~250), and the inks', mirror's and
last point's patches are skipped while the record's seed, `n`, inks and
embers' ink are unchanged.

**Room for the cargo pod** (REGULUS-PROPS' pod, not built: near 3 hulls,
14 faces, 559 bytes, predicted 73k mean / 82k worst on CGA and VGA, 89k /
102k on Hercules; its mid and far levels 10 and 6 faces, ~57k and ~40k by
the props' cost model) dropped where the enemy died: object 0 is freed
(the hull gone), and the frame is the flight, the field and the pod. The
bench's whole frame (W1 TICK, FRAME, W2 DRAW, the HUD, PRESENT; enemy
cleared, mean / worst over 47 frames), plus the pod's near prediction:

| frame, k cycles | CGA (target 318) | Hercules (398) | VGA (318) |
|---|---|---|---|
| area EMPTY, no field | 86 / 103 | 78 / 94 | 87 / 150 |
| EMPTY, field 350 m + pod | 194 / 223 | 192 / 220 | 185 / 234 |
| EMPTY, field 2 km + pod | 175 / 202 | 183 / 209 | 175 / 243 |
| area PLANET, no field | 159 / 203 | 165 / 228 | 147 / 262 |
| PLANET, field 350 m + pod | 266 / **318** | 280 / 353 | 245 / 295 |
| PLANET, field 1 km + pod | 253 / 301 | 278 / 353 | 237 / 303 |
| PLANET, field 2 km + pod | 247 / 302 | 270 / 347 | 233 / 298 |

So the pod FITS beside the field: on the mean everywhere, with 50k or more
to spare on CGA, and on the worst frame everywhere but the CGA's planet
scene with the field near, which lands ON the target (318k of 318k) at the
pod's near level. Drawn at its mid level from ~300 m (~57k) the CGA's
worst there is ~300k; a pod whose near level is held to 150 m or under is
where it costs its 73k.

**Why not one box** (the proposal's item 2): the field's pieces drawn
inside its box, erased and listed as ONE piece. Near, the box is the
field's whole extent - rx 69, ry 57 at 350 m, 35 bytes by 116 rows on CGA -
and erasing it and VIDC's copy of it are each ~4,000 bytes a frame - tens of
thousands of cycles each - against one byte a piece for the single-byte
pieces.
A box is the cheap shape only when the field is small, and then the pieces
are few anyway.

**`RRMK_FRAG` was not built**: the field's shards are the byte records'
mask runs and need no mark kind, and the burst stays lines (below).

**The burst's fragments stay LINES.** Drawn by the same record (a field
whose radius grows `(FX_V0 + 2) x a`), the burst is cheaper only in its
late frames and does not look as good: six radial streaks that detach and
fly out read as an explosion, a ring of specks reads as dust
(the wave's look sheets, made with `rrrender` and not committed: lines
above, the field below, ages 4 to 40). And the burst already costs less than the ship
it replaces (12.10.6), so there is nothing to buy back.

**Bytes**: R3D 19,688 + 7,210 -> 20,362 + 7,334 (82.1% -> 84.5%), R3DC
19,276 + 5,898 -> 19,945 + 6,022 (76.8% -> 79.2%), R3DP 20,027 + 6,754 ->
20,674 + 6,926 (81.7% -> 84.2%), R3DH 19,609 + 8,065 -> 20,261 + 8,237
(84.5% -> 87.0%): +647 to +674 bytes of image (`r3_fddraw`, `r3_fdone`,
the tables: points 64, masks 24, scales 32) and +124 to +172 of bss (the
byte records grew from 32 to 40 a frame, x3 on a page). FLT 15,659 ->
15,511 (56.4% -> 55.9%): the stand-in's shards and glint gone.
The wreck (`RR_ABI` 18), image + bss: rr3dh 20,362 + 7,334 -> 20,687 +
7,336 (85.5%), rr3dc 19,945 + 6,022 -> 20,207 + 6,024 (80.1%), rr3dp
20,674 + 6,926 -> 20,952 + 6,928 (85.1%), rr3dk (the lone Hercules) 20,261
+ 8,237 -> 20,586 + 8,239 (88.0%, under `rrbudget`'s 90% gate at 29,491):
+262 to +325 bytes of image (the plates' loop and masks - 32 bytes on CGA,
64 on the planar card, 96 on Hercules - the embers' and patch-cache tests)
and the field records' 2 more bytes of bss. FLT 15,511 -> 15,558 (the
embers' table and the drift).

#### 12.10.7.1 The proposal it came from (2026-12-05)

The items as proposed, kept for the record; item 2 is built as above (not
in one box: 12.10.7's *Why not one box*), item 1 was not needed, item 3 is
still to come:

1. **`RRMK_FRAG` 3, a mark kind**: a 3-pixel bent shard - `x0, y0` its
   pixel, `x1` its tumble (0..3), `y1` unused - one piece like any mark;
   `frag_shape(k)` is `[(0,0), (1,0), (2,1)]` turned a quarter turn per
   `k`. FLT's shards and a burst's late fragments become FRAG marks, and
   `RRSC_MAXMARK` grows from 4 to 8 so debris never contends with missiles.
2. **`RRSC_FIELD`, a packet record** (in the extension's gap): `db n`
   (0..2), then per field `dw cx, cy` (its centre on the view), `db rpx` (its
   radius in pixels, saturated at 127), `dw seed`, `db count` (pieces, up to
   32), `db tick`, `db inks`. R3D draws `count` pieces off its own LCG on
   `seed` - piece j an angle in 16 steps and a radius `(draw x rpx) >> 8`, a
   dot when j is even and a FRAG shard when odd, nudged a pixel every eighth
   tick - inside the field's box, which is ONE piece for the erase and the
   list. FLT then publishes a field as one record (one projection, no
   lines), and a near field becomes ~20 dot plots and one box in R3D,
   against the 37k it costs now.
3. **A cargo pod prop** (`RRMDL_POD`, the prop pipeline's: NAV-PLAN 9.5): a
   six-line box with a band; at mid and far LOD a 3x2 block and a glint. A
   `TK_POD` thing is published as object 1's alternative (the arbiter's third
   candidate) when nearer than the local object.

The wave's pictures include `mock-renderer-pass-{cga,herc}.png`, all three
drawn with `rrrender`'s own primitives.

#### 12.10.8 The field on the radar (BUILT 2026-12-06, `RR_ABI` 22 - as 13.5.1's contact rule's third source, not as proposed here)

**As built** (13.5.1, *THE FIELD*): the PRODUCER chooses, as for the
local object - FLT's instrument publish writes thing 0's range and place
into `RRSI_RANGE` / `RRSI_POS` with `RRSIF_FIELD` when there is no enemy
and no local object, NAV's `nv_scanpos` defers to it, and VID's change is
the flag in one immediate. Decided by bytes and cycles against the
proposal below: FLT +16 bytes and NAV +7, VIDH and VP 0 bytes; the
proposal's VIDH -7 to +5 bytes and +14 of bss, but +~260 cycles on EVERY
frame of every mode (the wider compare-and-copy runs in a Skirmish too),
where the producer's branch costs a Skirmish nothing. Kept for the record:

The cockpit's scope (`vid_kscan`, 13.3) plots ONE contact: the enemy from
`RRSI_POS` and `RRSI_RANGE`, or NAV's selection when there is no enemy
(`RRSIF_NOTGT` with a range) - or, since `RR_ABI` 19, the area's local
object (`RRSIF_LOCAL`, 13.5.1's CONTACT RULE, which this proposal now
slots into: the field would be the next source after the local object,
chosen by the producer). The proposal puts the nearest debris field on
it when there is neither - the same dot, so the scope shows where the
wreck you just made, or the salvage you are flying to, lies.

**What FLT publishes: nothing new.** RRSA (12.10.5) already carries each
live thing - `RRSAT_KIND` (`TK_FIELD` 1), `RRSAT_RANGE` (hu, phase 0's) and
`RRSAT_POS` (3 x dw, the sim's frame, y UP, hu) - in the SAME conventions
as `RRSI_POS` and `RRSI_RANGE`, which is what the scope's arithmetic eats.
FLT writes RRSA every frame now and no `RR_ABI` change is needed.

**What VID draws** (rrvidhud.inc, VIDH and VP alike):

1. `vid_iv`'s copied span grows to take RRSA's first thing: RRSA follows
   RRSX in SCENE (592 = 574 + 18), so `VIV_N` moves from `VIV_X +
   RRSX_SIZE` to `VIV_X + RRSX_SIZE + RRSA_THING + RRSAT_SIZE` (+14 bytes,
   even) and the existing compare-and-copy reads it with no new code. bss
   +14; cycles about +200 a frame (seven words compared).
2. `vid_kscan` picks its SOURCE once, into a register: the enemy's (or NAV's)
   `RRSI_POS` / `RRSI_RANGE` as today; else, when `RRSA_N` > 0, thing 0's
   kind is `TK_FIELD` and its range is 16 or more, `RRSAT_POS` /
   `RRSAT_RANGE`; else no dot. The nine `[vid_iv + RRSI_POS + k]` reads
   become `[di + k]` reads off that register, and the three-word key's
   compare and copy become `repe cmpsw` / `rep movsw` - the dot, its
   ahead/behind shape (`RPH_DOT`, +8 for a ring), `vid_clamp`, `vid_dmask`
   and `vid_dbox` are unchanged. The enemy wins over a field, as the fight
   is what the scope is for.

**Predicted bytes**: the source selection is about +22 bytes (three tests
and two `mov di`); the register form of the nine reads saves about 9 (4- to
3-byte encodings) and the string compare and copy about 20 (six
`mov`/`cmp` pairs of 4 bytes each become two 3-byte `mov cx` and two string
instructions), so VIDH moves by about **-7 to +5 bytes**: the change pays
for itself out of `vid_kscan`, which is where VIDH's ~20 bytes under its
line come from. **Predicted cycles**: +~200 a frame for the wider copy,
+~60 for the source test; the dot's redraw only when its pixel moves, as
today (a dot change, traced on CGA in this wave, is `vid_kscan` ~0.8k plus a
`vid_dbox` ~1.3k on CGA).

**Not in this step**: a field's own glyph (a hollow cluster, so a field and
a ship read apart on the scope) is two more 8-byte sprites a panel in VIDH's
art; and the enemy AND a field at once need a second scanner instrument -
an `RPI` row, its 32-byte cache and its share of `VID_CHECKS` - some 60-80
bytes of VIDH that are not there: they would come from moving the scanner's
arithmetic (`vid_kscan`'s `imul`/`idiv` pair and `vid_clamp`) into FLT,
which would publish the dot's scope position in RRSA instead of the
position (two bytes a thing, an `RR_ABI` change).

### 12.11 `RR_SIMVER` 13: a prop's own bump, and the ring (Wave N7)

**A local object's bump is its MODEL's where the model is a prop**
(`rrsim.MODEL_BUMP`, `local_bump(kind, model)`): `prop_bump(radius)` =
300 x the lattice radius / 17, rounded to 10 hu (every model meets the
size curve's ceiling at 150 m; the built-in station, radius 17, at 300),
so what you see is what you bump. A model not in the table - R3D's own -
keeps its KIND's (`LOCAL_BUMP`). NAV sets it at the arrival: rrnav emits
`nv_mbump` (a word a prop id from `NV_MBUMP0`) beside `nv_lbump`, and
`nv_t_jump`'s arrival reads the model's row for a prop, the kind's
otherwise. `t_regulus_model` holds the table to the compiled radii.

**The LANEGATE is a RING**: its bump is `LB_RING` (8000h) | its bounding
radius (370 hu). Inside that sphere `ring_bump` (FLT's `fl_ring`, nine
IMULs, run only there) takes the player's place in the gate's own frame,
d[n] = (W[n] . L) >> 14 - x the way through (the model's x, which is the
world's x: the gate lies in the system plane), y and z the frame's plane:

| where | |d0| | max(|d1|, |d2|) | result |
|---|---|---|---|
| beyond the slab | >= `RING_D` (70) | - | no bump |
| in the aperture | < 70 | < `RING_IN` (160) | no bump, `EV2_GATE` (4000h) |
| on the frame | < 70 | < `RING_OUT` (250) | a bump, as any |
| past the frame | < 70 | >= 250 | no bump |

**Flown through, drawn so** (`RR_ABI` 35, 11.3.3): nearer than
`RING_PERSP` the ring is drawn in TRUE perspective, so its frame passes
round the view and behind as the ship goes through - no freeze of its
size, no push-back, no pop.

`EV2_GATE` is raised on every tick in the aperture and ORed into the
packet's `RRSX_FEV2`: the hook for a gate's crossing (the lane's
accounting is Phase 3's). The gate's FACING: KESTREL's (authored) lies
along the world's x; **a generated gate faces along its bearing**
(`RR_SIMVER` 19, 18.23) - the block's `lfc`, `lfs` turn the model's axes
about the system's z before `ring_bump` and the frame's basis read them.
`regulusprops` flies through it on the guest, in lockstep with rrsim.

The four `.rrc` recordings were regenerated (`RR_SIMVER` 12 -> 13 and
KESTREL's REFINERY now model 24).

## 13. The cockpit and its instruments (VID)

*Amended by the cockpits' part 1 (`RR_ABI` 41, 13.2.1): the art is the picked
ship's, composed at run entry into MODELS' art buffer; the layout is the
owner's approved mock-ups'; ARMOUR is a third gauge; the routing is one
URGENT field of three words; the status strip carries credits, the system
and the place, and cargo; FPS is on demand (F7).*

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* a three-cell text instrument `TS_ROUTE` (`BAL`, `SHD`, `WPN`) from a byte FLT's FRAME publishes, placed by `tools/rrpanel.py` beside the energy gauge (19.2, 19.12); H2.

The 3D view is a rectangle of the screen (8.1); the rest is the cockpit: a
canopy frame round the view with struts, side consoles, and a console below
it. It is mostly static ART put on the card once at the mode set, and
INSTRUMENTS that redraw only when what they show changes. VID draws it on
Hercules and CGA, VP in mode 0Dh (8.3) - the same instruments, the same
source (`rrvidhud.inc`, assembled into both with `VID_P16` for VP).

**VID is two builds of `rrvid.asm`** (Wave 7; the W2 split's shape, 11.5),
because a machine draws one format: **VIDH** (`RRM_VID`, `build/rrvid.bin`:
Hercules, its two pages on a lone card, 8.4) and **VIDC** (`RRM_VIDC` 17,
`build/rrvidc.bin`, `-DVIDB_CGA`: the CGA's 320x200), each with ONE
format's art, layout, row loops, text and present (`%ifdef VIDB_HERC` /
`VIDB_CGA`; `rrpanel.inc` emits `rp_herc` or `rp_cga` by the same define).
The door (`rr_fly`) picks slot V's occupant - `rr_vid`: VP on a VGA or an
EGA with mode 0Dh, VIDC where it picks the CGA's R3DC, else VIDH - and the
three are slot V's alternates in the module directory (`RRMC_PIN |
RRMC_ALT` rows, 7.1), so the module cache holds the one this machine loads
(7.4). The split took VID from 9,485
bytes of image to 7,990 (VIDH) and 5,153 (VIDC) before Wave 7's cockpit
was added to them (13.6).

### 13.1 The INSTRUMENT block (`RRSI_*`, at `RRSI` = 512 of SCENE)

The simulation's FRAME copies its values here, RAW: no pixels, no strings,
no scaling. VID owns every decision about how a value looks. A zeroed block
(`RRSIF_LIVE` clear: no FLT) shows empty bars and no target.

| offset | field |
|---|---|
| 0 `RRSI_FLAGS` | db `RRSIF_LIVE` 1: a producer wrote it |
| 1 `RRSI_RESULT` | db rrsim's `RES_*`: 0 fighting, 1 won, 2 lost, 3 the enemy escaped, 4 the player did |
| 2 `RRSI_MODEL` | db the enemy's `RRMDL_*` |
| 3 `RRSI_AI` | db the enemy's AI state (rrsim `AI_*`; 5 is FLEE) |
| 4 `RRSI_SPEED` | dw the player's speed (signed), dw its maximum |
| 8 `RRSI_ENERGY`, 12 `RRSI_SHIELD`, 16 `RRSI_HULL` | the player's: dw value, dw maximum |
| 20 `RRSI_ESHIELD`, 24 `RRSI_EHULL` | the enemy's: dw value, dw maximum |
| 28 `RRSI_RANGE` | dw the TRUE range, half-metres (u16) |
| 30 `RRSI_POS` | 3 x dw the enemy from the player, the sim's frame (x right, y UP, z forward), half-metres |
| 36 `RRSI_FAR` | dw rrsim's `far_timer` |
| 38 `RRSI_EVENTS` | dw the last tick's `EV_*` word |

`RRSI_SIZE` is 40. FLT writes it at the end of its FRAME, a list of copies
(`fl_frame`, `FL_I`), and nothing else depends on it.

What VID derives from it: there is a TARGET unless the result is 1 or 3. The
message line shows, in this priority: the result (TARGET DESTROYED, SHIP
DESTROYED, TARGET JUMPED OUT, CONTACT BROKEN), HULL CRITICAL (hull under a
quarter), SHIELDS DOWN, ENERGY LOW (under an eighth), TARGET SHIELDS DOWN,
TARGET RUNNING (AI FLEE), CONTACT FADING (`RRSI_FAR` > 0), or nothing.

### 13.1.1 The combat extras (`RRSX_*`, at `RRSX` = 574 of SCENE, `RR_ABI` 7)

After the NOTE, so VID's copy of the block and the note is unchanged: FLT's
FRAME writes it, RAW, for what the cockpit will show - the ammunition
readout, the lock, the player's hit flash, the portraits and the taunts
(13.3, 13.5 draw them).

| offset | field |
|---|---|
| 0 `RRSX_FLAGS` | db `RRSIF_LIVE` |
| 1 `RRSX_LOCK` | db the player's missile lock: 0 none, 1 locking, 2 locked |
| 2 `RRSX_PAMMO` | db x 2: the player's rounds by mount (0 the primary, 1 the alt); 0FFh: the mount draws on energy |
| 4 `RRSX_PFLARE`, 5 `RRSX_EFLARE` | db the player's flares, the enemy's |
| 6 `RRSX_EAMMO` | db x 2: the enemy's rounds, as `RRSX_PAMMO` |
| 8 `RRSX_FEV`, 10 `RRSX_FEV2` | dw rrsim `EV_*` and `EV2_*` of every tick since the last packet, ORed - a one-tick event (a launch, a lock, a decoy) is never lost between frames |
| 12 `RRSX_COMM`, 13 `RRSX_COMMN` | db the last COMM (`RRCM_*`), db its serial, bumped with every new one |
| 14 `RRSX_PFLASH` | db frames left to flash the cockpit: the player was hit (`EV_P_SHIELD` or `EV_P_HULL`), `FL_FLASHN` frames - the player's flash is the cockpit's, not the view's. Two frames is a flash's length, not a lamp's: VID holds its HIT lamp lit `VID_THIT` ticks longer (13.3) |
| 15 `RRSX_WARN` | db `RRSXW_MSL` 1: an enemy missile is chasing you; `RRSXW_LOCK` 2: the enemy has locked on you |
| 16 `RRSX_PLOCK`, 17 `RRSX_LOCKT` | db the lock's count and `LOCK_T`: a progress bar |
| 18 .. 21 | `RRSX_ROUTE`, `RRSX_PARM`, `RRSX_EARM`, `RRSX_TPILOT` (19.2, 13.2.1, 13.5.2) |
| 22 `RRSX_GAUGE`, 23 `RRSX_GVAL` | db THE SHARED GAUGE's source (`RRGA_*`) and its value 0..255 (`RR_ABI` 45, 13.3.1) |
| 24 `RRSX_JFUEL`, 25 `RRSX_JCAP` | db THE JUMP TANK in LANES: what it holds and its capacity (`RR_ABI` 50, 13.3.2) |
| 26 `RRSX_SFUEL`, 27 `RRSX_FUELF` | db THE SUBSPACE TANK, 0..255 of its capacity; db `RRFU_*`, the LOW states (reserved, 13.3.2) |
| 28 `RRSX_LNAME` | 8 cells under `RRSIF_LOCAL`: the local object's NAME, space-padded - NAV writes it, the TGT well and the strip's SYSTEM - PLACE show it (13.5.1). Until `RR_ABI` 50 it was `RRSI_LNAME`, the enemy's shield and hull words, blamed for the strip's `KESKESKESK` with an enemy in contact beside a station. That was not the cause - FLT zeroes those words with no enemy, NAV writes the name over them in the same frame, and with an enemy there is no `RRSIF_LOCAL` and the name is not read - but `vid_fstrip`'s centring: the SYSTEM alone, a short text whose centred place lay after where it was built, copied FORWARDS over itself (fixed 2026-12-07; `reguluscockpit`'s contact leg waits for the strip's redraw and reads it, at HIGHDOCK with an enemy and at MERIDIAN) |

`RRSX_SIZE` was 18 (24 since `RR_ABI` 45: `RRSA` 594 -> 596; 36 since
`RR_ABI` 50, the fuel cells and the place's name: `RRSA` 596 -> 608), and VID's copy of the block (13.3) takes it: the
readout, the HIT lamp, the warning and the lock read it there, the faces and
the comms in SCENE itself (13.5). **A COMM** is a taunt's trigger, not its text: FRAME
publishes the first of these that happened since the last packet, in this
order - `RRCM_DEATH` 1 (your ship destroyed), `KILL` 2 (the enemy), `E_JUMP`
3 (it jumped out), `MSL_IN` 4 (it launched a missile at you), `E_FLEE` 5
(it broke off), `P_SHDOWN` 6 (your shields went down), `E_SHDOWN` 7 (its),
`P_HURT` 8 (you took a hull hit or a missile), `E_HURT` 9 (it did),
`DECOY` 10 (a flare took a missile). Who says what, and how often, is the
taunt's agent's.

### 13.2 The art: source, conversion, asset

`tools/rrpanel.py` is the art. Each layout (HERC 720x348; LO 320x200 for CGA
and mode 0Dh) is a short list of drawing calls - rectangles, bevels,
polygons, lines, ellipses - in MATERIALS. A material names a Regulus-16 ROLE
(the colour truth, `tools/rrtables.py`), a HERCULES pattern chosen by hand
(the monochrome face is designed, not a dither of the colour) and optionally
a CGA pin (two colours and a level); otherwise CGA takes rrtables' role
reduction, the one the inks use. Mode 0Dh's asset is the role itself.

`rrpanel.py --emit` writes `build/rrgen/rrpanel.inc` (never committed): per
format a header (`RPH_*`), the instrument records (`RPI_*`, 12 bytes), the
static labels, the bar patterns, the text colour combinations, the
scanner's two dot sprites, and the art STREAM; and
the planar format's records and art: four plane streams, each
expanded with the map mask and read map select on its plane, so UP and ROW
read the plane they write. The instruments' resting state (empty bars on their tracks,
blank fields, no dot) is part of the art, so VID's caches start true.
`--png` writes previews with sample values; `--selfcheck` decodes every
stream again.

The stream is expanded straight onto the card at the mode set, in screen
row order (`vid_art`); no op crosses a row's end, and the 3D view is always
skipped:

| op | bytes | meaning |
|---|---|---|
| LIT | `00nnnnnn` + n+1 bytes | literal bytes |
| FILL | `01nnnnnn` b | n+1 copies of b |
| SKIP | `10nnnnnn` | n+1 bytes left as the mode set cleared them |
| UP | `11nnnnnn` r (n+1 <= 63) | n+1 bytes copied from the same columns r rows up |
| ROW | `FF` r | at a row's start: the whole row is the row r up |

The assets rode INSIDE the module's image until the cockpits' part 1 (VIDH:
Hercules' 3,347 bytes, VIDC: the CGA's 1,064; VP: mode 0Dh's four planes,
2,764). Since then the stream is the picked SHIP's, composed at run entry
into MODELS' art buffer (13.2.1), and VID's images carry no art. The
PORTRAITS are data too, the ART in TABLES (13.5).

#### 13.2.1 The ships' cockpits, composed at run entry (part 1, `RR_ABI` 41)

The owner (2026-12-07): *"start the cockpit build with the recommended
scheme"* - one LAYOUT for all eight ships (WREN, KITE, CORSAIR, MASTIFF,
PILGRIM, ATLAS, LANTERN, MAGPIE: rrship's class order), each ship its own
ART only: its panel faces and canopy metal (`P.<ship>`, `F.<ship>`, its
canopy dither on every adapter: factions colour NPC ships, never the
cockpit) and its shapes in the free places (`ship_lo`, `strip_lo`,
`ship_herc`, the bow wells' shapes). The approved layout (the mock-ups'
revision 2, "combined3"): the strip's white top line gone and its text
centred (rows 1-5) on CGA and VGA; Hercules' bevelled bow wells (credits,
SYSTEM - PLACE, cargo); the message line's text a row up and the lower
panels two rows down; the lower panels 8 px in (16 on Hercules); OWN's
gauges down 4 and the HIT lamp three rows under a gap; TGT's gauges one
CGA byte right (OWN mirrored); ARMOUR a third gauge in each well (S A H);
the routing one field of three words; FPS off the panel.

**THE 8x8 TILE RULE.** A material's pixel at (x, y) is its pixel at
(x & 7, y & 7) on every adapter (`rrpanel._pv` is handed nothing else):
the Hercules' 8x4 patterns, the CGA's Bayer levels, mode 0Dh's roles, and
each ship's SEAM textures over its surfaces (`_tex`: WREN's drips, MASTIFF's
plates and MAGPIE's patchwork redrawn on the 8x8 grid, revision 5). A
material IS eight rows of card bytes (`tile`: Hercules 8, the CGA 16, mode
0Dh 32, plane by plane).

**THE OPS.** `rrpanel.Canvas` records every outermost drawing call as it
draws (a guard - ship art lands on surfaces only - clips the record too);
`compile_ops` turns each into the composer's ops, whichever is fewer bytes:

| op | bytes | draws |
|---|---|---|
| 00 END | | |
| 01 RECT | dw x, y, w, h, db m | a rectangle |
| 05 RECTS | db m, dw x, y, db w-1, h-1 | one of 256 at most |
| 02 SPANS | db m, dw y0, db n, dw x0, x1, (n-1) x db dx0, dx1 | a run a row, its ends moved by signed bytes |
| 03 RUNS | db m, dw y, db k, k x (dw x0, db len-1) | k runs on a row |
| 04 PATH | db m, dw x, y, db n, nibbles | a pixel, then n steps to a neighbour, two a byte |
| 07 TRAP | db m, dw y0, db n, dd x0, x1, dx0, dx1 | n rows whose ends are 16.16 lines (a polygon's edges) |
| 06 REPEAT | db k, dx, dy | the op before, k more times, a step on each |
| 08 MIRROR | dw back | the ops from `back` bytes before, again, every span mirrored (x -> w - 1 - x): the Hercules' side glass and struts are one side's ops |

`m` is the part's material number (254 / 255 the ship's panel and frame
slots). THE CHECK, every build: for every ship and adapter, the ops drawn
as the guest draws them (`ck_draw`) are the Canvas's picture - so nothing
in the art is outside a material's tile - and each stream decodes to its
card; `--emit` prints each ship's RESIDENT bytes (its stream) per adapter.

**THE PARTS.** `apps/regulus/rrckp.asm`, assembled twice - `rrckl.bin` (the
CGA and mode 0Dh: one layout list) and `rrckh.bin` (Hercules) - is the
part table's rows 34 and 35: a header ('RR', 'L'/'H', 1, its size, the
entry), the code (the raster and the encoder, about 1.9KB), the eight ships'
tiles, layout and ops (`build/rrgen/rrckl.inc`, `rrckh.inc`). NOT a module:
at the door (`rr_ckld`, after the ART) the spine reads this machine's into
SLOT M4 - STN's, idle in every mode that shows the cockpit - when the art
buffer is not this format's or the bracket asked (`rr_ckreq`), STN unloaded
first if it is there and its image FORGOTTEN (`rr_sres`: since `RR_ABI` 70
STN lives only in M4, 7.4, so a mode that wants it reads it again). The
slot is sized for it (`rrbudget.layout`: the composers are M4's occupants
too).

**COMPOSING.** At a mode set that shows the cockpit (`RRMF_VSET`), between
the kernel's mode set and VID's SETUP, `rr_ckpose` compares MODELS' art
buffer key (80h | the format << 3 | the ship) with the ship flown
(`RRSN_PLAYER`: a run's `RRSH_CLASS`, Quick Skirmish's YOU row, the attract
demo's recording); a different one has the composer (far-called through
slot M4's own code segment, the pointer on the stack: CS is never read)
draw the ship - on the card (Hercules) or in a RAM canvas a plane at a time
(the CGA and mode 0Dh: COMPOSE's frame, idle before a mode's first frame,
left black) - and encode it into the buffer, the key written last. VID's
SETUP then expands it as at any mode set. No composer in slot M4 (STN came
and went: a ship bought at a station) - the RETURN DOOR reads it. **In a
RUN, STN back** (`rr_ckstn`, `RR_ABI` 70, 7.4): the composer done and
`LOADING...` still on the glass, a run's STN part is read back into M4 on
kern_big (3 reads, 38 sectors, 1.5-1.9 s MEASURED on the 5150: the run's
entry's own wait, before its first save under the same message), so the
first I finds it resident; on kern_mega it is the first I's return door.
The
encoder is `rrpanel.encode` decision for decision: UP and ROW look at the
twelve rows up of `RSET` (1-8, 12, 16, 24, 32 - 1-5% more bytes than 1..32
for a shorter run entry), and ROWS (`FF 80h|r n`: the next n rows each
the row r up) is new in VID's and VP's decoders.

**THE FAST COMPOSER** (the run-entry follow-up, 2026-12-07; no format
change, every stream byte for byte what it was). THE ROW MASKS: for each
band of `UBAND` (8) rows, and each plane, the bits of `RSET` that any of
the eight ships' ROW or UP chose there (`ck_umask_<adapter>`, a word a
band, in the part: 25 / 100 / 44 words for the CGA / mode 0Dh / Hercules);
ROW and UP look at those rows alone. Since every ship's choice is in its
band's mask, the longest match (and the nearest of equals) and the first
equal row are what they were over all twelve - `rrpanel.ck_family` encodes
every ship with and without the masks and asserts the streams equal. The
guest HASHES every row once (a word sum with a rotate) and compares whole
rows only on an equal pair; works out each bank's candidate offsets once a
plane (`ck_dtab`: on a RAM canvas the row r up is always r strides back, on
a Hercules it depends on y & 3); counts FILL first, so a candidate must be
longer than max(2, f - 1) to count, and is passed over by one word compare
(its first two bytes) or one byte compare (its byte at x + the best so
far); builds a row's stream in a buffer (`ck_obuf`) and copies it out at
the row's end, the buffer's bound there (`ck_rowout`: what does not fit is
dropped, `ck_ovf`, CF=1, as `ck_emit` did). The raster: mode 0Dh draws TWO
PLANES A PASS (the 16,000-byte canvas holds both, the second's rows
`ck_po` on: the ops are walked twice, not four times - and the card path
for mode 0Dh is gone, the spine never took it); a rectangle's rows of one
byte (the lines down: 2,293 of 3,951 rect rows on the CGA) have a loop of
their own, the wider ones a shared span store (`ck_wst`) and their tile
pairs built once a rectangle for the pass's planes; a path's step comes out
of a table (no `DIV`), a pixel's mask too (no shifts). The bss grew to
2,094 bytes (the hashes, the row buffer, the tables; `rrbudget.py`'s
`CK_BSS` 2,304, `%error` in the part): slot M4 holds it under STN's need.

**WHILE IT WORKS** (the owner, 2026-12-07: *"we need to tell the user what
we are doing, and not freeze the music"*). The spine puts `LOADING...` in the
middle of the 3D view before the far call and takes it off after it
(`rr_ckon`, `rr_ckoff`, `rr_ckmsg`: the 8x8 glyphs out of TABLES, white on
the mode set's black, one pass). The CGA and mode 0Dh compose in RAM, so the
message goes on page 0. A Hercules composes ON page 0 and its encoder reads
all of it (a ROW compares whole rows, and a SKIP in the view expects zeros:
a message there sent the encoder round one byte for ever), so there page 1
is cleared and written while hidden and shown for the while - the kernel's
page call is what turns page 1's decode on, so page 0 is selected once
first - and page 0 shown again after; with no page 1 of ours (`FSXC_PAGE1`
clear) there is no message. And the composer keeps the music going: the
spine writes `RRCK_POLL` into its header before each call (dw the sound-due
word's offset and segment, dd RRSV's entry) and the composer's `ck_poll` -
`RR_SNDPOLL`'s shape - runs before every op and every encoded row; with the
words 0 (`tools/rrckemu.py`) it is a compare. Measured on MartyPC (PILGRIM,
the title to 40 ticks of flight, the gaps between `rr_sndpt` services):

| | CGA | VGA (mode 0Dh) | Hercules |
|---|---|---|---|
| the longest gap, before | 2,005 ms (the composer) | 5,076 ms (the composer) | 4,278 ms (the composer) |
| the longest gap, after | 116 ms | 188 ms | 195 ms |
| the longest gap inside the composer, after | 70 ms | 63 ms | 78 ms |
| the composer's run, before / after | 1.99 / 2.03 s | 5.07 / 5.20 s | 4.25 / 4.33 s |

The longest gaps after are outside the composer (the mode set, the first
frames). The polls cost the composer 2-3%. A NEW RUN from the title (CGA,
the same count) had two more: NAV's galaxy and home system, generated at
its INIT, 1,004 ms with no service, now polled once an attempt, a node of
the tree, a row of candidate pairs and a candidate tried
(`RG_SNDPOLL`: rrgen.inc and rrgalg.inc run with DS = STATE, so the macro
takes the module's DS out of ES) - 133 ms at most since; and the run's
first save, 1.9 s, a disk write the voices are keyed off for (`rr_hush`,
14.2), which stands. A module or a part READ from the disk (`rr_cread`,
`rr_assld`) now keys the voices off first too, as a file transfer did.

**NEW RUN's first save is LOADING's** (`RR_ABI` 50; the owner: *"For the
initial 'Run Saved' - can this happen during 'Loading' so it isn't as
jarring a pause? Right now everything draws, then it just pauses."*). It
was written in the third flying frame, after the world was on the glass.
Now SHL sets `RRDF_VHOLD` with the run's request; while it stands the
spine runs no W2 and no V verb of a frame (`rr_run`) and puts LOADING...
in the view after VID's SETUP (`rr_video`, page 0 on every adapter, the
composer's own message having gone); SHL writes the save in the system's
FIRST frame (`sh_rsq` 1, after FLT's and NAV's FRAME, as the old third
frame's was: the same content, the same place in the sim's order) and
clears the bit (`sh_vfree`, also at RESULT, CONTINUE and the title's
entry, so a run that never flew holds nothing); the spine takes the
message off the view nothing has drawn yet, and the next frame is the
world's. RUN SAVED is the message line's once it shows. CONTINUE owes no
save at its arrival (`sh_rnq` 0), so it is unchanged. Measured on MartyPC
(NEW RUN, every frame's end against the guest's cycles): LOADING... on the
glass at the save's entry on all three adapters; the write 1.56 s on a
lone Hercules; from the first world frame on, the longest gap between
frames is 165 ms (CGA), 187 ms (VGA) and 264 ms (Hercules) - the first
world frame's own - where it was the save's ~1.9 s after the world showed.

**THE BUFFER** is MODELS from `RR_ARTB_OFF` (past the PROPS' room, 28,672),
`RR_ARTB_KB` 5: one ship's stream, this format's. MODELS grew 28 -> 33KB;
no module owns it, so no load zeroes it and a return door keeps the
cockpit. Caching all eight later is a data change: the buffer's size and
the key's lookup, not the scheme.

**The instruments** (13.3): ARMOUR (`SRC` `RP_DV+4` / `+8`: `RRSX_PARM`,
`RRSX_EARM` against `ARMOUR_MAX` 192, fixed - a degrading armour would move
it as hull does; the target's empty with no target); `TS_ROUTE` all three
words with the routed one INVERSE (bit 7 of a cell, 13.4), URGENT (the
fourth, `NURGENT` 4: `vid_ukey` compares `RRSX_ROUTE` too, so a press is
drawn in the next pass) - the second urgent one since the cockpit's part 2
(17.12.2: the compact scan takes the right block alone, so the routing is
never under it; WARN and LOCK, the last two, are, and the urgent pass counts
them out while it stands); `TS_CRED` (the run's
credits: seven digits, then `12.5M`), `TS_SYS` (the system record's name,
` - ` and the local object's under `RRSIF_LOCAL`, centred in 20 cells),
`TS_CARGO` (the hold's cells used / the class's cells); `TS_FPS` at the top
right while `RRDF_FPS` (F7, the spine, off the key map's press; F7 because
an IBM 83-key keyboard has no F11 or F12, and the F12 binding is gone) - the
metal under its cells saved before its first draw and put back when it goes
off (`vid_fpsio`, every page).

**Measured** (part 1's tree; MartyPC 5150 CGA, 5150 lone Hercules and the
XT's VGA, all 4.77 MHz; disk and bytes from the build):

| | CGA | VGA (mode 0Dh) | Hercules |
|---|---|---|---|
| resident art, worst ship / average (`rrpanel --emit`) | 2,115 / 1,645 | 4,192 / 2,880 | 4,565 / 3,843 |
| the same before (one cockpit, in VID's image) | 1,064 | 2,764 | 3,347 |
| the composer part, packed on disk (lz4) | 5.7 KB (with VGA) | | 7.6 KB |
| run entry: the composer, CORSAIR / PILGRIM (part 1) | 1.92 / 2.81 s | 5.73 s / - | 4.61 / 5.86 s |
| ...after the follow-up (a rectangle's row loop, one-pixel paths, the UP candidates once a row, the view culled on the host) | 1.34 / 1.99 s | 3.82 / 5.08 s | 3.48 / 4.25 s |
| THE FAST COMPOSER, measured: the composer's far call, WREN / PILGRIM, before -> after | 1.76 / 2.10 -> 1.28 / 1.46 s | 4.28 / 5.34 -> 2.76 / 3.25 s | 4.13 / 4.45 -> 2.91 / 3.27 s |
| ...the mailbox's FLIGHT request to the first flight frame's end, before -> after | 2.21 / 2.54 -> 1.71 / 1.87 s | 5.08 / 6.19 -> 3.55 / 4.07 s | 5.21 / 5.53 -> 4.01 / 4.36 s |
| ...the parts, packed (lz4), before -> after | 6,092 -> 6,729 bytes (CGA and VGA) | | 8,859 -> 9,372 bytes |
| the predicted run entry (the mock-ups' revision 5) | 0.4 s | 0.7 s | 1.3-1.5 s |
| the follow-up's target (the owner's) | under 1 s | under 1.5 s | under 1.5 s |

THE FAST COMPOSER's profile (Unicorn, instructions priced on the 8088 as
bytes x 4 or the instruction's clocks, an ESTIMATE that read 0.74-0.81 of
MartyPC's measured time; PILGRIM): before, the encoder was 56 / 43 / 51%
(CGA / VGA / Hercules) of the composer and the raster's rectangle rows
17 / 26 / 14%; after, the encoder is 39 / 33 / 38% (its candidates' word
compares the largest single loop: 5-6 of the twelve rows a position on
the Hercules after the masks), and the raster's rows and span stores 21 /
29 / 17%, the Hercules' paths' pixels 17%. The targets are NOT met: what
is left is spread over the encoder's per-position path (about 30
instructions a position before the candidates), the span store's per-row
setup on the 8088's memory operands, and the Hercules card's wait states
(its measured/estimated ratio is 1.36 where the RAM canvases' are 1.25).

The run entry is 4-5x the prediction: the raster's span loop (a row of a
rectangle is ~40 instructions of setup before its stores, and the layout
paints the console whole before the panels cover it) and the encoder's UP
search are the time; a rectangle's own row loop and occlusion culling on
the host are the next steps (not done). Slot V 15 -> 12KB (VIDH 10,673 ->
7,526 bytes of image, VIDC 8,058 -> 7,192, VP 9,995 -> 7,429; bss +518 /
+262 / +518: eight more instruments' caches), MODELS +5KB: the launch claim
+2KB (281 -> 283KB with the merged spine). All 24 streams byte for byte
the host's under Unicorn (`tools/rrckemu.py`) and on MartyPC
(`regulusckart`).

**The portraits' edges on mode 0Dh** (the owner, 2026-12-07: *"something
bleeding into the viewscreen's white outline bar; the pilots maybe?"*). A
LO portrait is 24 pixels at x 4 and 292: half a byte in at 8 pixels a byte,
so its four bytes a row (0..31, 288..319) take in the well's metal beside it
and, since the panels moved 8 px in, the view's white outline at x 31 and
288. VP's `vid_pblit` wrote all four whole, and the outline was black for
the portraits' 28 rows on both sides. It now merges the first and last
byte of a row under a mask from the portraits' phase (the plane's byte read
back: the read map is the plane's), and `rrpanel.py` asserts the two
portraits share it. On the CGA (4 pixels a byte, x 4 a byte boundary) and
Hercules (x 48 and 624) a portrait is whole bytes and nothing bled; checked
on all eight ships on each.

**Wave 7's layout** (both layouts, the owner's approved mock-ups): a
PORTRAIT above each side's pair of gauges in a well with a frame round it -
24 x 28 at (4, 22) and (292, 22) on 320x200, the gauges 63 rows where they
were 97; 48 x 44 at (48, 120) and (624, 120) on Hercules, the gauges 51 rows
where they were 101 (`PORTRAIT_AT`; `tools/rrface.py`'s assets are shifted
to those byte phases) - the OWN side's HIT lamp a 4-row bar under its
portrait (26 x 4 at row 51, 50 x 4 at row 166; it was 2 rows, which read as
the frame's edge, and the gauges gave it the two more), and the READOUT where the target block's warning stripes were
(13.3). The header grew `RPH_NURG`, the portraits' places (`RPH_PX0` ..
`RPH_PY1`) and `RPH_SFONT` (40 bytes).

### 13.3 The instruments and the HUD verb

| kind | draws |
|---|---|
| `IT_HBAR` | a horizontal bar: length = value x len / maximum, the FILL pattern left of it, the TRACK right |
| `IT_VBAR` | a vertical gauge filling from the bottom: byte aligned on VID; on VP a span a row like a bar's, its width in pixels (`RPI_AUX`) |
| `IT_TEXT` | a field: `TS_RANGE` ("1.23KM" below 10 km, "12.3KM" above), `TS_NAME`, `TS_MSG` (centred, 20 cells), `TS_FPS` ("nn.n", frames in the last 73 ticks x 5) |
| `IT_SCAN` | the scanner: the enemy's unit direction (x, y) scaled to the disc, Elite's compass; a solid dot ahead, a ring behind |

Wave 7's instruments (`tools/rrpanel.py`):

| instrument | kind | shows |
|---|---|---|
| the HIT lamp | `IT_HBAR` of `RP_DV` (a word VID derives: 1 from the first frame `RRSX_PFLASH` is not 0 until `VID_THIT` = 5 ticks after the last, of 1), `lampon` / `lampoff` | the player was hit - the player's flash is the cockpit's (13.1.1), never the view's. FLT's `FL_FLASHN` is 2 frames, 110-170 ms at 12-18 frames a second and less than that on the glass of a mode that flips (a page shows the lamp in one frame of two), so VID holds it: measured in a flight by keys, lit on the glass for three frames on the CGA and four on a lone Hercules and in mode 0Dh, 7-9 ticks (0.4-0.5 s) from the hit, where it was two frames of a 2-row strip; under a beam that hits every 14 ticks it blinks |
| `TS_WARN` | text, 4 cells | `MSL!` an enemy missile on you (`RRSXW_MSL`), else `LKD!` the enemy's seeker locked on you (`RRSXW_LOCK`), else blank |
| `TS_LOCK` | text, 4 cells | your missile lock: blank, `LOCK` locked, and while locking its letters lit as the count rises - `L...`, `LO..`, `LOC.` (`RRSX_PLOCK` x 4 / `RRSX_LOCKT`) |
| `TS_AMMO` | text, 5 cells | `M3 F2`: the ALT mount's rounds (`-` when it draws on energy) and the flares, a digit each (9 at most) |

The texts are `IT_STEXT` on 320x200 - the SMALL FONT (13.4) - and plain
`IT_TEXT` on Hercules, whose 8x8 glyphs are its own small size. The first
three are URGENT (`RPH_NURG` 3, listed first): a lamp that lights for two
frames cannot wait for the round robin (16 instruments, three a frame), so
in every pass whose PFLASH, WARN, PLOCK and LOCKT bytes (`vid_ukey`) moved
within the last seven passes (`vid_upend`: each of three on each of two
pages) they are looked at first, and a redraw of one ends the pass. A pass
whose four bytes stood still for seven passes spends two compares on them.

**The lamp's hold costs a frame nothing** (5.4's patched jump): `vid_derive`
tests `RRSX_PFLASH` and `jne`s - never taken in a frame with no hit, which
is two instructions fewer than deriving the word every pass was. A hit takes
the jump (`vid_dhit`): the word 1, `vid_hitu` the tick it is held until, and
the `jne` made a `jmp`, so every deriving pass comes that way while the lamp
is lit; the pass that finds the time spent writes 0 and the `jne` back. Both
edges set `vid_upend`, so each page's lamp is drawn in its next pass.

Each instrument has a 32-byte cache: its RAW key (the values it reads), its
DISPLAY key (a bar's length in pixels, a field's characters, a dot's place
and shape) and its card row. `RRV_V_HUD` draws nothing at all while slot X1 is occupied
(`RRDF_DBG`): the debugger's overlay owns the console then (section 16), and
unloading it sets the mode afresh, so the art and every cache start true.
Otherwise:

0. **THE FIRST PASS** after the caches were reset (`vid_hreset`: every mode
   set - a flight's start, a return door, a shell screen or a panel left):
   EVERY instrument is looked at and drawn, on each page in its own first
   pass, so a flight starts with its cockpit whole. The round robin took a
   frame an instrument and a page: measured from the first HUD pass of a
   flight by keys until no instrument was unlooked-at on any page, **14
   passes on the CGA, 28 on a lone Hercules, 30 in mode 0Dh** (38, 70 and
   77 ticks: the reviewer's blank TARGET and RANGE two seconds into a
   fight) - now **1, 2 and 2** (the first frame; each page's first). It is
   `vid_hud`'s `call vid_derive`: `vid_hreset` aims the call at `vid_dfill`
   (the derive, then every instrument through `vid_k1` with a sound poll
   between them, 14.2) and leaves the frame-rate key stale so the next pass
   takes it; `vid_fill` holds a bit a page still owed, and the last page's
   pass aims the call at `vid_derive` again. After that a frame runs the
   instructions it always ran;
1. compares the block - with the NOTE and RRSX after it (`VIV_N`, 80
   bytes) - with the copy the last pass took. Unchanged, the
   frame rate unchanged, and every instrument checked since the copy last
   moved: return - **the IDLE pass**;
2. otherwise looks at the next `VID_CHECKS` (3) instruments in ROUND ROBIN.
   An unchanged raw key costs a compare; a changed one computes the display
   key, and only a changed display key redraws - and **the first redraw
   ends the pass**. At most one instrument a frame, every one looked at
   within N / 3 frames.
3. **THE CONTACT moved** (G7's follow-ups): every deriving pass keys who
   TARGET and RANGE name - `vid_tgt` with `RRSI_FLAGS`' NOTGT, LOCAL and
   FIELD (`vid_ckey`) - and when it moves (a lane's start, an arrival's
   gate, an enemy come or gone) `vid_contact` aims the round robin at
   TARGET, RANGE after it (`rrpanel.py` asserts the layouts list them so),
   so the next two redraws are those two. Until then a lane's start kept
   the system's last target named, and its range, until the round robin
   came round: the reviewer's "old target name" - **4 frames on VGA**, the
   page shown lagging the one drawn, by `regulus-lane`'s count of VID's
   caches; now **1 frame on CGA, Hercules and VGA** (every page's cache
   right at the end of the lane's first frame). Cost: 73 bytes in each of
   VIDH, VIDC and VP (`vid_contact` and `vid_aimnm` 70, the call 3) and a
   byte of bss. The "range 0.00 on the first GO frame" was not seen on any
   adapter, by the link or by the choosing form's GO out of the dock: the
   lane's first frame's block has NOTGT and no LOCAL, so RANGE's key is
   `-------`, never 0.00.

A redraw writes each pixel once: a bar only the pixels between its old and
new length (masked end bytes), a field only the cells whose character
changed, from the glyphs in TABLES (13.4; `RRSV_GLYPHS`' copy until `RR_ABI` 34), opaque; the scanner
the saved background with the new dot over the old dot's box, then over the
new one's (bytes both share are written the same value twice).

Measured on MartyPC's cycle counter (the 5150, Hercules and CGA, a fight with
keys held, about 380 frames each): the idle pass **1,034 cycles**; a pass
that redraws nothing about 4,400; a frame's average **5,800 to 7,500** (the
budget is 8,000). A redraw, including the pass around it: a gauge 5,000-7,000, a
horizontal bar 8,000-10,000, the range 6,500-9,500, the scanner
10,000-12,000, the 20-cell message about 25,000 (a field changes a few
cells; the message changes rarely).

**VP (mode 0Dh), and VID on a lone Hercules (8.4),** run the same pass on the
HIDDEN page, right before the flip (15.1), with that page's caches
(rrvidhud.inc's `vid_fhud`, `vid_hswap`, `vid_pgcache`): two sets of the
32-byte caches, traded when the hidden page changes - and **the two pages in
step** (2026-12-06). One page's pass is the LEADER: steps 1-2 above (the
copy, the derive, the round robin, at most one redraw), and it records the
instrument it redrew (`vid_fdo`). The other page's pass, the next frame, is
its FOLLOWER (`vid_follow`): that one instrument through `vid_k1` from the
SAME copy and derived words - nothing compared, nothing newer - and the
FIRST PASS's every instrument while that page owes one. A frame that did not
flip while a follower is owed draws no HUD. The message line moves only
before a leader: `vid_anim` leaves a new COMM line or a line's end for the
next frame while a follower is owed (`vid_fdue`). So the round robin's place
and the clean count are ONE (no longer a page's each), a changed value is
drawn once on each page, one frame apart, and **the glass never goes from a
newer reading back to an older one**. Until then each page had its own round
robin and drew whatever IT found changed: with a value moving (the speed bar
under A or Z, the range, the scanner, a new message) the pages held
different readings for up to 50 frames and the glass alternated between
them every frame - the owner's "the HUD flickers ... back and forth for a
while before they get in sync". Measured by keys in a Skirmish (A held 40
frames, Z held 40, 160 completed frames, both pages read out of card
memory each frame): frames whose instruments differed between the pages
147 -> 50 on a lone Hercules and 139 -> 44 in mode 0Dh, every one of them
now the single frame between a leader and its follower; frames where the
glass showed an A-B-A alternation 140 -> **0** and 130 -> **0**. A pixel is
still written once a page - two pages are two copies - but the compare,
derive and round robin run once a pair, so `V.HUD` in the bad scene (6.5,
area 6) went **10,545 -> 7,853** cycles a frame on Hercules and **14,737 ->
11,715** on VGA; VIDH +20 bytes (image +24, bss -4), VP +20 (+24, -4). A bar is a colour a row (`rp_p16_pat`: a role by
row & 3) through set/reset and the bit mask, a field a plane at a time
through the map mask (each plane's byte is `(glyph AND fg^bg) XOR bg` of
that plane), the scanner's background saved per plane. The cockpit is laid
out by the LO layout, which places an INSTRUMENT's text on 8-pixel bytes
there (4 on CGA) and its wells round it; a static LABEL is at any pixel -
VP's `vid_text` shifts a label's cell across two bytes (`vp_tsh`, at the
mode set only), so `OWN`, `SPD` and the rest sit inside their panels as on
CGA. Measured with
the frame (6.4): **11,400 cycles a frame** on average over the recorded
fight, against VID's 7,400 on CGA - the second page's redraws.

### 13.3.1 The shared gauge (`RR_ABI` 45)

The weapons plan's 12.5: ONE gauge in the cockpit showing one source at a
time - a three-letter LABEL and a BAR of 0..255. On the CGA and mode 0Dh it
is on the readout row between `LOCK` and the warning (the label in the small
font at x 248, the bar 16 x 4 at x 262); on Hercules in the 232 x 12 well
under the readout (the label at x 456, the bar 176 x 6 at x 488). Two
instruments (`TS_GAUGE`, `IT_STEXT` / `IT_TEXT`, and an `IT_HBAR` of source
`RP_DV` + 12), so each is drawn only when it changes; both are BLOCK
instruments (`RP_NBLOCK` 5), counted out while the console form covers the
block - and the layout's LAST TWO, label then bar (`rrpanel.blocks_last`
asserts it), because VID finds them by place.

**Looked at when the word moves, not when the round robin comes round**
(2026-12-07, the weapons agent's "on Hercules VID did not draw the gauge
during ARBALEST's draw"). The value moves every tick through a draw, a heat,
a spool or a recharge, and the round robin (25 instruments, a pass ends at
its first redraw; on two pages a leader pass every other frame) came round
to the bar once in 25 passes - up to 50 frames, longer than a draw. So
every pass whose `RRSX_GAUGE` / `RRSX_GVAL` word differs from the last
look's (`vid_gwait`, `vid_gkey`; not under the console form) looks at the
gauge (`vid_gk`, `vid_kgauge`: the bar always, the label only when the
source moved or, locked HOT, the blink's bit 3) - in TURNS with the round
robin: a pass the gauge redrew in ends there, as any redraw does, and the
next pass is the round robin's (`vid_gturn`); a round-robin pass that
redrew nothing gives the gauge its look at the end. So a pass still
redraws ONE instrument at most and nothing is starved. On two pages the
follower replays the gauge from the same copy when the leader looked at it
(`vid_fgd`, beside `vid_fdo`). Measured in a host-stepped Skirmish
(an ARBALEST CORSAIR, the draw held 24 frames of 28, 300 frames, a page's
bar against the block's last three frames): frames with a page's bar
behind 159 -> **0** on the CGA, 170 -> **1** with the Hercules primary
beside a colour card, 248 -> 62 on a lone Hercules and 240 -> 45 in mode
0Dh (the two pages: the glass steps every two leader passes, at most 6 and
7 frames behind, where it was 20 and 22 - and before that, during a draw,
not at all). The cost is the gauge's own redraws, which the old order
mostly never made: `V.HUD` a frame **10.6k -> 11.1k** cycles on the CGA,
**10.3k -> 13.2k** on a lone Hercules (a 176-pixel bar moving every frame,
redrawn on both pages: ~6k a redraw), 11.0k -> 13.4k with the Hercules
primary, 12.0k -> 13.3k in mode 0Dh; no frame redraws two instruments. VID
+193 bytes on Hercules and in VP, +173 on the CGA (with vid_fstrip's
centring below), bss +4.

| `RRSX_GAUGE` | label | source | who writes it | priority |
|---|---|---|---|---|
| 0 `RRGA_NONE` | blank, the bar empty | - | FLT's FRAME, every frame | - |
| 1 `RRGA_JMP` | `JMP` | the drive SPOOLING: (ticks in all - ticks left) x 255 / ticks in all | NAV's FRAME | 1 |
| 2 `RRGA_DRW` | `DRW` | ARBALEST's draw (draw x 4, to 255) | FLT's FRAME (A3, `RR_ABI` 67, 12.7.11) | 2 |
| 3 `RRGA_HOT`, 4 `RRGA_HOTL` | `HOT` | VIGIL's or CRESSET's heat; 4 LOCKED, the value (heat - 192) x 4 + 3 falling as it cools, the label BLINKING (VID: blank while the value's bit 3 is set) | FLT's FRAME (A3) | 2 |
| 5 `RRGA_CHG` | `CHG` | the drive RECHARGING after a jump: (drive - `NVB_CHARGE`) x 255 / drive | NAV's FRAME | 3 |

FLT's FRAME writes the word `RRSX_GAUGE` / `RRSX_GVAL` every frame - its
gauge weapon's since A3 (`rrsim.frame_gauge`), else 0. In a SYSTEM's rows NAV's
FRAME runs after it (W1, M3, then M2) and `nv_gauge` puts the drive's over
it: the spool always, the recharge unless the word holds 2..4. In a JUMP
FLT's FRAME does not run and NAV's writes the word alone. The spool's
length is not stored, so `nv_gauge` works it out again as `nv_engage` did:
`(drive >> 2) + 9` ticks, or the escape spool's `drive` (`NVF_LONG`); a hit
that restarts the escape spool restarts the bar. VID reads the value
against 255 straight out of RRSX (`vid_kbar`, as the armour gauges), empty
with no source. Measured on MartyPC (a NEW RUN, Tab and J held, the CGA,
the VGA and a lone Hercules): `JMP` rose 12..37 -> 255 over the spool,
the gauge was empty through the jump, and `CHG` rose 0 -> 241 over the
recharge after the arrival, then went blank.

### 13.3.2 The fuel instruments (`RR_ABI` 50)

The weapons plan's 12.2 gives a run TWO tanks - JUMP fuel, spent by the
lane, and SUBSPACE fuel, spent by the in-system jump - and the owner placed
their instruments (2026-12-07, the mock-ups' placement C): *"C, but then we
also need to rework the art for all the cockpits so it doesn't look out of
place ... Pips is fine for jump fuel, empty pips limited to that ship (at
its upgrade level)'s capacity. We'll try no number for subspace for now."*

**Where.** Either side of the message line, ON ITS ROWS, so the line reads
as one strip of three wells: `JMP` and the jump tank's PIPS on the left,
`SUB` and a BAR on the right. The form fixes the instruments
(`rrpanel.FUEL`); the WELLS are the ship's (`fuel_lo`, `fuel_herc`): each
ship's in the shapes of its own status-strip or bow wells - CORSAIR's
plain and riveted, WREN's welded on with patch plates, KITE's wedges,
MASTIFF's bolted into an armour band, PILGRIM's cut-cornered in its stencil
violet, ATLAS's with hazard collars, LANTERN's cyan lens rims, MAGPIE's one
of each salvaged panel - and the ship's trim (the shoulders' rust, wings,
stripes, ribs and plates) goes round them, never under them.

| | 320 x 200 (CGA, mode 0Dh) | Hercules |
|---|---|---|
| the wells | x 4-73 and 246-315, rows 141-151 (the message well's) | x 120-263 and 456-599, rows 244-257 (the message well's) |
| `JMP` | small-font stencil at x 8, art | a label at x 128, `IT_TEXT` cells |
| the pips | `TS_JUMP`, `IT_STEXT` at x 24, row 144: 12 small-font cells | `TS_JUMP`, `IT_TEXT` at x 160, row 247: 12 8x8 cells |
| `SUB` | small-font stencil at x 250, art | a label at x 464 |
| the bar | `IT_HBAR` of source `RP_DV` + 16 at x 266, row 144, 46 x 5 | at x 496, row 248, 96 x 6 |

On Hercules the lower console's blocks moved DOWN so the wells could have
the message well's rows: the left block 2 rows (its bevel from row 258),
the right 6 (from 258); NAV's console form follows (`nv_lyh`'s `LY_CL`,
`LY_CR`).

**The pips.** `TS_JUMP`'s key is the word `RRSX_JFUEL` / `RRSX_JCAP`; its
cells are `RRSX_JCAP` pips, the first `RRSX_JFUEL` of them FILLED
(`RP_PIPF`, 7Bh) and the rest EMPTY outlines (`RP_PIPE`, 7Ch), and NOTHING
past the capacity - a WREN shows three, an ATLAS eight. The two codes are
past `z`, so no letter is one: the small font carries them as its entries
64 and 65 (`rrpanel.SFONT_PIPS`, 3 x 3 in the 4 x 6 cell), VIDH as glyphs
of its own (`vid_pipg`, 6 x 6 in the 8 x 8: the kernel's glyphs stop at
95). **The layout's maximum is 12 pips** on every adapter (`rrpanel.JPIPS`,
the field's cells) - ATLAS's 8 lanes with the four CROWNS upgrades of 12.4
(`rrship.JPIPS_MAX`, asserted); a capacity past 12 draws 12.

**The bar** is `RRSX_SFUEL` against 255, read straight out of RRSX by
`vid_kbar` as the shared gauge's is; no number (the owner: "no number for
subspace for now").

**Drawn when they change.** Two instruments, each with its cache: the pips
redraw only the cells whose character moved (a lane spent: one cell), the
bar only when its length in pixels moves. Neither is URGENT nor a BLOCK
instrument (the console form leaves the message line's rows alone), so they
are looked at by the round robin; VID's instrument caches grew to 26
(`RP_MAXINST`, 64 bytes of bss a page).

**The contract the fuel wave fills in** (*filled: F1, `RR_ABI` 77 - see
the end of this section*). Until F1 (the weapons plan 12.2,
11/12's wave table) nothing spends fuel, so FLT's FRAME writes FULL tanks
every frame - `RRSX_JFUEL` = `RRSX_JCAP` = the class's planned jump tank in
lanes (`rrship.JTANK` / `LANE_FUEL`: WREN 3, KITE 3, CORSAIR 4, MASTIFF 4,
PILGRIM 6, ATLAS 8, LANTERN 5, MAGPIE 5; the table `fl_jcap`, generated as
`FS_PJCAP`), `RRSX_SFUEL` 255, `RRSX_FUELF` 0 - for the class the cockpit is composed for
(`RRSN_PLAYER` as `rr_ckpose` reads it: the first with no scenario set,
CORSAIR past the classes). F1 makes NAV's FRAME, which runs after
FLT's in a SYSTEM's rows (13.3.1), write the real tanks over them: the
NAV block's `jfuel` / `LANE_FUEL` and the derived `jtank` / `LANE_FUEL`
(with the CROWNS levels), `sfuel` x 255 / `stank`. The units stay NAV's;
the cells are the instrument's units.

| `RRSX_FUELF` bit | the LOW state (RESERVED: F1 sets it, nothing draws it yet) |
|---|---|
| `RRFU_JLOW` 1 | jump fuel for one lane or none: the next lane is the LAST (12.2's `LAST LANE`) |
| `RRFU_SLOW` 2 | subspace fuel short of the SELECTED jump |

**Built (F1, `RR_ABI` 77).** In a RUN's flight (the NAV block's
`NVF_FUEL`, 17.8.1) NAV's FRAME (`nv_fuel`, after `nv_gauge`, in the
SYSTEM, JUMP and LANE rows) writes the four cells over FLT's full ones,
exactly `rrnav.fuel_inst`: `RRSX_JFUEL` = `jfuel` / `LANE_FUEL`,
`RRSX_JCAP` = `jcap` / `LANE_FUEL`, `RRSX_SFUEL` = `sfuel` x 255 / `scap`,
and `RRSX_FUELF` - `RRFU_JLOW` when `jfuel` < 2 lanes (one lane or none:
the next lane is the last), `RRFU_SLOW` when, in an AREA, the tank is short
of the SELECTED jump (a station's too). The selection's cost is
`nv_fcost`'s, remembered against (the POI, P): `nv_stop` on the block's P0,
Ps and jn put back, so a frame moves no block byte and a frame whose
selection and place did not change pays a compare. Out of a run nothing
moved: FLT's full tanks stand. **The LOW states are drawn**, inside the
instruments' change rule: `RRFU_JLOW` is bit 7 of `TS_JUMP`'s key and a
`'!'` in the cell after the last pip (when the field has one: 12 cells,
a WREN's 3 pips - `rrpanel.pips_cells`); `RRFU_SLOW` draws the SUB bar as a
REVERSE speed is drawn, in the pattern after the bar's fill (the value's
sign in the bar's key - `vid_kbar`), so either change redraws its
instrument once and nothing else. No blink: nothing moves while nothing
changes.

### 13.3.3 The fuel instruments' reserved alternative: the console's outer strips

Placement B of the same mock-ups, KEPT for when the cockpit needs more
places (the owner: *"Keep B documented, for if we find we need more things
in the cockpit area (B would leave those other areas free for that future
finding)"*). The lower console's outer strips - 8 px either side of the
blocks on 320 x 200 (x 0-7 and 312-319, rows 154-194), 16 px on Hercules -
are plain bolted metal today (each ship's trim: `ship_lo`'s insets). B puts
`J` over a COLUMN of pips on the left and `S` over a VERTICAL bar on the
right. Pictures: the mock-ups' `fuel/sheet-{cga,vga,herc}.png` (the B
column) and `fuel/{cga,vga,herc}-B-{wren,atlas}.png` (native) with `-x3` /
`-x2` (enlarged), painted over MartyPC captures.

Predicted, not measured (the per-call figures of CLAUDE.md's table and
13.3): a change costs one small fill a pip (~0.8 ms) and one span for the
bar, as C; it displaces only the strips' bolts; but the columns are thin
and at the screen's edge, the labels a single letter on 320 x 200, and the
pips a column holds is capped by its height - **6** at 5 rows a pip on 320
x 200 and at 10 on Hercules, short of ATLAS's 8 lanes and C's 12. Taking B
means a smaller pip or a number past 6, and the strips' trim moving to the
rows C uses today.

### 13.3.4 The utility lamps and notes (`RR_ABI` 79, ARMS A4's flight half)

The weapons plan's 8.2 and 11.7: a LAMP for each utility slot and a NOTE on
the message line for a utility's events. Both are FRAME's (cosmetic): FLT's
FRAME writes them into RRSX from the block, exactly `rrsim.frame_util`
(`regulusframe` compares every frame); no tick reads them, so `RR_SIMVER`
did not move.

**`RRSX_UTIL`** (byte 36): a nibble a slot, slot 0 the low - bits 0-2 the
lamp's LABEL (`RRUL_*`, 0 dark), bit 3 LIT (drawn INVERSE, as the routing's
choice is: 13.4):

| utility | lamp | dark | plain | LIT |
|---|---|---|---|---|
| MANTLE | `MNT` | cooling (`utim` > 0) | ready | - |
| PORTCULLIS | `JAM` | - | OFF | ON, the enemy inside the reach (or none); FLASHING (lit while the block's tick & 8, about 0.22 s on and off) with it outside: its countdown runs again |
| COURSER | `BRN` | - | ready | the speed over `speed_max` (burning, or slowing from a burn) |
| THISTLE | `THS` | cooling (18 ticks: a wink at each burst) | ready | - |
| REPRIEVE | `RPV` | spent (its kind is gone from `putil`) | armed | - |

FETCH, TUSK, GOVERNOR and the passives have no lamp (plan 11.7: nothing to
show that the fight does not).

**`RRSX_UNOTE`** (byte 37; `RRSX_SIZE` 38, RRSA 608 -> 610): a NOTE,
`RRUN_*`, held `FL_UNOTEN` (24) frames - 1.3 to 2 s at 12-18 frames a
second: `MANTLE UP` (the slot's `utim` rose since the last FRAME), `JAMMER
ON` / `JAMMER OFF` (`UT_ON` moved: a press, or the drain putting it out),
the last of them in a frame winning; and the jammed runner's CHOICE (plan
10.2) - `THEY TURN TO FIGHT` or `THEY OUTRANGE YOU` (the plan's `THEY RUN FOR
THE EDGE` is 21 cells) - when `rrsim.jam_choice` (your PORTCULLIS ON, the
enemy inside the reach, a profile that flees and the enemy fleeing or hurt
enough to; decide's 9/8 rule) is made or changes, said once no other note is
held, so `JAMMER ON` is seen first. A pure function of the block: no byte
of the block holds the choice. VID's `vid_derive` shows a held note OVER
every other line, the mode module's NOTE included (a moment's note in a
SYSTEM's flight, where NAV's selection line is nearly always up), the texts
`vid_m11`..`vid_m15`. **Why not NAV's refusal ids**: NAV's notes (17.6,
`RF_*` under 0020h) exist only where NAV ticks - a SYSTEM's rows - and a
Skirmish has none; a utility is pressed in both. The note expires by FRAME's
count, so it can stand stale only where FLT's FRAME stops with one held (a
JUMP begun within 1.3 s of a press; the jammer forbids the jump, so a
MANTLE press during the spool is the one case).

**Where the lamps are** (`rrpanel.ULAMP_AT`): in the bay between the lower
console's blocks, either side of the scanner's top - the one free place
every ship's art leaves alone, outside the fuel wells, the shared gauge and
the compact scan's box. On 320 x 200 a well 13 x 7 at x 127 and 183, row 154
(the small font's three cells at x 128 and 184: mode 0Dh's text is on its
8-pixel bytes); on Hercules a sunken bevel 30 x 12 at x 277 and 405, row 260
(the 8x8 cells at x 280 and 408, row 262). The wells are the layout's, not a
ship's (every ship's art grows 12-80 bytes; the largest stream, the
PILGRIM's on Hercules, 4,732 of the 5,120-byte ART buffer).

**Drawn when they change, at once.** `TS_UTIL0` and `TS_UTIL1` are text
instruments of three cells, URGENT (13.3: `RPH_NURG` 6 - HIT, the two lamps,
ROUTE, WARN, LOCK), keyed by their nibble: `vid_ukey`'s last word is ROUTE
and `RRSX_UTIL` (it was ROUTE and a spare byte), so a lamp that moves is
looked at in the next pass and redrawn there, three cells at most. VID's
caches grew to 28 instruments (`RP_MAXINST`). `regulusckart` step 8 holds
VID's lamp cells to `RRSX_UTIL` (`rrpanel.util_cells`) frame by frame, within
two frames of each change, and the JAM lamp seen LIT.

**The look of two shots** (plan 1.4 and the hand-over's THISTLE cue, both
FRAME's lines, no R3D code): a player beam whose non-gun beams are all HEAT
(VIGIL, CRESSET) draws ONE line, its lower corner alternating shot by shot
(`FrameState.vside`), where every other beam draws two; THISTLE's burst (its
`utim` rose since the last FRAME) starts the BURST SPRAY of FOWLER (12.7.10),
toward the enemy when it was inside `tnear` (hit), else the crosshair.
`regulusframe` takes each of the four rules out (`HEAT_ONE`,
`THISTLE_SPRAY`, `LAMP_RULE`, `UNOTE_RULE`) on the same block and must see
the frame differ.

### 13.4 The glyphs

A module may not call the kernel, and the desktop's drawing slots are
illegal in a foreign mode (SPEC.md 53.7), so the spine copies
`OSAPI_FONT_GLYPHS`' table for 32..95 at every door (`rr_glyld`, after the
ART) into TABLES' last 512 bytes, `RR_GLYPH_OFF` - ONE copy every module
reads (`RR_ABI` 34; until then `RRSV_GLYPHS` copied it into the bss of VID,
SHL, SCR and DBG at each one's INIT, four copies; the service answers CF=1
now). A kernel with no table leaves zeros there: blank text. VID and DBG
take a character's eight rows with `rr_glyph8` (`RR_GLYPH8` in rrabi.inc,
an 8-byte buffer of the module's own: their loops hold DS for their tables
and ES for the card), SHL reads a row with DS swapped, SCR through ES.
Lower case is drawn as upper case; anything else as `?`.

**The SMALL FONT** (Wave 7; the owner: *full-size text is huge on CGA*):
a 3 x 5 glyph in a 4 x 6 cell for 32..95, authored in `tools/rrpanel.py`
(`SFONT`, as rows of `#` and `.`) and emitted as `rp_sfont` - 64 glyphs x 3
bytes, rows 0/1, 2/3, 4/5 as a byte's high and low nibbles (bit 3 the
cell's left pixel) - into the 320x200 builds alone (VIDC, VP). A cell is a
CGA byte: VIDC's `vid_stext` puts a nibble a row through the combination's
nibble table, as `vid_text` does a glyph's two. On mode 0Dh a cell is half
a byte: VP's `vid_stext` draws a PAIR of cells a byte (either changed), its
six rows a plane at a time through the map mask - `(row AND tx) XOR tb`, as
`vid_text`'s glyphs. A small field's x is on a CGA byte and on a mode 0Dh
byte (the LO layout's 216, 240, 288). Hercules keeps the 8x8 glyphs.

### 13.5 The portraits and the comms

The owner's Wave 7 (COMBAT-PLAN Wave 7, its *prototypes* section is the art's
and the comms' source): a portrait of each pilot above the shortened bars,
animated a couple of times a second, and taunts on the message line.

**The data is not in a module.** THE ART is the portraits of the two
pilots in use - for now VANCE the player's and KRAG every enemy's - in all
three renditions, a BLANK for each rendition (below), and the comms' table
and text: 5,185 bytes, written by
`tools/rrface.py --art` from `apps/regulus/art/pilots/*.face` and
`apps/regulus/art/comms.txt` (deterministic; `--selfcheck` decodes every
frame and every line again; its docstring is the format, `RRA_*` and
`RRFA_*` in `rrabi.inc`). **It is a PART of `REGULUS.O88`** - the part
table's last row (27, `OP_ASSET, OP_LAZY | OP_COMP | OP_SELF`; 2,939 bytes
packed), so there is one file on the game's disks - and **the spine reads
it AT THE DOOR** (`rr_artld`, after the cache's fill: it is the file's last
part, so the reads still walk forwards) with `op_into` whole into the
shared **TABLES** segment (8KB, unused until now - R3D keeps its tables in
its own image, 11.4), which is its read buffer: `tools/rrbudget.py --art`
fails the build when the ART and the loader's 1,536 bytes pass it, or the
file is not the ART. TABLES holding it already (its `'RRA', 1` mark) reads
nothing, so the first door reads it and none after does - a return door
(7.4) included - and no bracket reads a file for it on any kernel (6.3).
Slot V's INIT (VIDH, VIDC, VP: `vid_artld`) only LOOKS for the mark. So it
costs no slot, no module cache (7.4) and nothing of a module's image; a
machine uses 2 x 368 (CGA), 570 + 594 (Hercules) or 2 x 840 (mode 0Dh)
bytes of it, its blank's 168, 264 or 448, and the comms' 699.

**A failed read fails nothing.** `rr_artld` answers no error: a part that
could not be read or expanded leaves TABLES without its mark, the cockpit
has empty portrait wells and no comms and runs as before (the option's
line greys nothing; F3 has nothing to turn on), and the next door tries
again. Tested for real (MartyPC, the CGA twin: the door stopped at
`rr_artld`'s return and the mark wiped, as a failed read leaves it): slot
V's INIT found no ART (`vid_artok` 0), the mode sets drew no portrait
(`vid_aok` 0, the art's black wells), the HUD verb stayed the plain one
through F3 off and on, 300 ticks of a fight with hits spoke no line, the
HIT lamp and the readout worked, and nothing was drawn in the wells or on
the options page. A disk that is OUT fails the cache's fill first, which is K5's
"Insert the Regulus disk" and Enter again (6.1). (Until the merge onto
Phase 2's spine it was a file, `REGULUS.ART`, beside the package, read by
slot V's INIT through `RRSV_FREAD`.)

**A portrait** is a BASE and OVERLAYS - an eyes box and a mouth box - and a
FRAME is one overlay a box (`neutral left right blink grimace talka talkb
taunt`); in the runtime asset each box's base pixels are an overlay of
their own, so a frame change is one copy of whole card bytes a box, at most
two a side (`vid_aov`, through the build's `vid_pblit`: a row at a time down
the banks on VIDH and VIDC, a plane at a time through the map mask on VP).
The bases are drawn at the mode set onto the art's page (`vid_pinit`), so a
lone Hercules' and mode 0Dh's page copy carries them to the other page.

**The faces** (`vid_anim`, `vid_aface`): a blink or a glance aside on a
slow schedule (every 1.6-5 s, VID's own COSMETIC xorshift16, `vid_rng` - not
the simulation's generator); a GRIMACE for 1 s when that side is hit hard
(`EV_P_HULL` or `EV2_MSL_P`, `EV_E_HULL` or `EV2_MSL_E`, the packet's
`RRSX_FEV`/`FEV2`); the PLEASED face (`taunt`) for 3 s on a kill
(`EV_E_DEAD`: yours; `EV_P_DEAD`: the enemy's); and while that side
SPEAKS a line, its mouth `talka` and `talkb` in turn, 8 ticks each (2.3
Hz). A face wants a frame; what differs from what THIS page shows is copied
(`vid_adraw`), and on a flipping mode the other page next frame. The
debugger's overlay (16) stops the drawing, as it stops the HUD.

**The comms** (`vid_comm`; `comms.txt`'s proposal in its simplest form): on
a new `RRSX_COMMN` serial - or a new fight (`RRST_FIGHTS` moved: the code 0,
START) - the code's CANDIDATES (`tools/rrface.py COMM_MAP`: the speaker - 0
the own pilot, VANCE's `PILOT` pool; 1 the target's, KRAG's `RAIDER` pool;
2 the ship's `COMPUTER` - a trigger of `comms.txt` and a chance of 256)
give one by the line's HASH (the fight's seed `RRSN_SEED`, the COMM serial
and the code, through one multiply - so the same fight, frame for frame,
says the same lines; nothing of it reaches STATE or a recording), its
chance is tested, and a line of its pool is picked, never the pool's last
again. The rules: START, DEATH and KILL always speak, over any line; the
rest only with no line up, not within 4 s of the last line (`VID_CGAP`)
nor 10 s of their own code's last (`VID_CCOOL`), and by their chance (1 in
2.7 for a hull hit, 5 in 8 for most). A line is up 2.5 s (`VID_CLINE`).

**The message line keeps its priorities**: a line goes out through
`vid_derive`'s two DOORS - `..@vid_dpa`, a two-byte `or al, al` that a
START, DEATH or KILL line patches into a `JMP` to `vid_dcm` (message
0FEh: the line, over everything but a NOTE), and `..@vid_dpb`, the `inc ax`
before ENERGY LOW (and a byte of the next instruction) that any line
patches likewise - so the results, HULL CRITICAL and SHIELDS DOWN keep the
line over an ordinary taunt, and the lower statuses (ENERGY LOW, TARGET
SHIELDS DOWN, TARGET RUNNING, CONTACT FADING) give way to it. With no line
up both doors hold the bytes they were assembled with (`vid_dpsv`): the
message is derived by the instructions it always was. A NOTE (15.5) is over
all of them, as before.

**The option** (5.3, 15.7): `RRO_NOFACE`, F3 `PORTRAITS, COMMS`, 0 (on) by
default. `vid_optap` - at INIT, at the mode set and at `RRV_V_OPTS` - puts
the plain HUD verb (VIDH `vid_vhud`, VIDC `vid_hud`, VP `vp_hud`) in its own
header's `RRV_V_HUD` entry when the option is off or there is no ART, and
`vid_ahud` / `vp_ahud` - `vid_acheck`, then the plain verb - when it is on.
Off, a frame runs the HUD verb there was, instruction for instruction;
turned off with a line up, the line is taken down.

**OFF is off the glass.** When the option CHANGES (`vid_optap` compares it
with `vid_pfs`, what the wells show) the NEXT HUD verb is `vid_pfix`, once:
it draws the wells again on every page (`vid_pall`: page 0, and page 1
where there is one - written straight to both, the one on the glass
included), puts the verb the option asks for in the table and runs it. The
HUD verb and not the options verb, because the option changes on the
shell's OPTIONS page too, whose screen has no cockpit to draw a well in: a
mode calls the HUD verb only with the cockpit up. OFF, each well takes THE
BLANK - the ART's dark panel for this rendition (`RRA_BLANK`, 3 x dw by
adapter: black with a dotted bezel in the dimmest ink, `rrface.py
art_blank`; a base's bytes, both sides' bases being one size at one byte
phase) through the same `vid_pblit` a base takes; ON, the bases again, and
every page's shown overlays (`vid_psh`) are the bases' own, so the faces'
next look draws what differs. The mode set draws by the option too
(`vid_pinit`), so a flight entered with the portraits off has dark panels
from its first frame. Nothing of it is in a frame: the blank is data, the
draw is one verb-table entry for one call. (It was: the animation stopped
and the two faces stood in their wells for as long as the option was off.)
Not drawn while the debugger's overlay is up (16): its unload sets the
mode afresh.

`vid_acheck` is the faces' whole cost in a frame with nothing new: the
packet's FEV words, the COMM serial, the fight count and the clock
(`vid_adue`, the next tick anything moves) - **384-386 cycles** on an 8088
(13.6), not the 100-150 first written here: it is nineteen instructions
and 62 bytes with two segment loads (SCENE's, STATE's), and an 8088 pays
some 4.3 cycles to fetch a byte whatever the instruction costs
(PERFORMANCE.md Part 2), so 62 bytes are 270 cycles before one of them
executes. It is a POLL, and stays one: three of its four questions are
events FLT leaves in the packet for one frame (`RRSX_FEV`, `FEV2`), so a
clock alone would lose them. What would make it a single compare is FLT's:
one serial byte in RRSX bumped with any event a face answers (a hull hit,
a missile, a death, a COMM, a new fight), read from VID's copy of the
block - not done here, FLT being another wave's.

### 13.5.1 Wave N6's cockpit items

- **No target, a dark TGT well.** With no enemy present (`RRSIF_NOTGT`)
  the target side's portrait is the ART's BLANK PORTRAIT (`RRA_BLANKP`, an
  RFA by adapter whose base and two overlays are the dark panel: the faces'
  animation draws nothing on it); `vid_derive` compares the flag with what
  the wells show (`vid_ptg`) and on a change puts the asset in `vid_ast` and
  draws both wells (`vid_pall`); the mode set picks by the flag too, so a
  SYSTEM flight's cockpit never shows KRAG before it goes dark. (It did:
  the flag the mode set read was the last flight's, or nobody's - 12.8.1.
  Since `RR_ABI` 43 the well follows `RRSX_TPILOT`, 13.5.2.) The target's
  bars read empty as before (`vid_kbar`), its name `-------`.
- **REVERSE.** `RRSI_SPEED` is signed (12.9: the thrust stops at 0, a new
  press goes on into reverse). A NEGATIVE value is drawn in the pattern
  after the bar's fill (`rrpanel.py` puts `rev` there: checked white on the
  CGA, a 50% check on Hercules, red in mode 0Dh), its length |v| x len /
  maximum - scaled against `speed_max`, as FLT publishes no `rev_max`, so a
  full reverse is about a quarter of the bar. The display key keeps the
  sign in bit 15; a sign change draws [0, L) in the new pattern and the
  track over [L, old), each pixel once.
- **The panel's console form** (17.12): `RRSI_CONS` counts the last
  `RP_NBLOCK` instruments (`rrpanel.blocks_last`) out of the round robin
  and the last `RP_NUNDER` urgent ones out of the urgent pass (`vid_cons`,
  a compare in a pass that saw the block move); since the cockpit's part 2
  (17.12.2) they are the RIGHT block's - `RP_NBLOCK` 5, `RP_NUNDER` 2
  (WARN, LOCK) - counted by where they lie (`rrpanel.in_block`), not by name.
- **The scanner with no enemy** shows NAV's selection (17.6): `vid_kscan`'s
  no-target arm takes the dot when `RRSIF_NOTGT` and a RANGE are there.
- **THE CONTACT RULE** (the owner, 2026-12-06: *"when approaching a station
  (aka not in combat) have RNG be to the station"*; `RR_ABI` 19). The
  instruments' one contact - the RNG readout, `RRSI_RANGE`, and the
  scanner's dot, `RRSI_POS` - is, in order: **the enemy** (always wins);
  else **the area's LOCAL OBJECT** - STATE's `FS_lkind` not 0 (a station),
  its true range `FS_lrange` and position `FS_L`, published by FLT with
  `RRSIF_NOTGT | RRSIF_LOCAL`; else **NAV's selection** (direction only,
  RANGE 16384 - the scale - and RNG dark, its thousands of km being the
  message line's). One source, chosen ONCE, by the producer: FLT writes
  the local object in its instrument publish's no-enemy branch
  (`fl_frame`, after the block's `rep stosw` and before `.tx` - not
  `fl_fdfield`), and NAV's `nv_scanpos` leaves the block alone when
  `FS_lkind` is set, so a station's RANGE is never overwritten by the
  selection's. VID's only change is that `TS_RANGE` is drawn under
  `RRSIF_LOCAL` as under an enemy - a SOURCE SELECT, one flag test; the
  scope already took any POS with a RANGE. The RANGE is in the enemy's
  units (hu, 0.5 m) and is the very word NAV's DOCK offer tests
  (`NV_DOCK_HU`), so RNG and the DOCK prompt agree. The TGT well stays DARK
  with a local object: it is the ENEMY's portrait and a station is not a
  target. Cost: a Skirmish has no local object - its publish takes the
  enemy branch and never reaches the test - and a SYSTEM frame with no
  enemy one compare (plus three words copied where there is a station).
  12.10.8's field would slot in as the next source in the same order, after
  the local object and before the selection, in the producer, so VID stays
  a flag test. Checked by keys on the CGA and VGA (`regulusnavkeys`'s
  `station_legs`: at HIGHDOCK RANGE = `FS_lrange`, RNG lit, counting down
  under thrust; `fight_music`: in an interception the contact is the
  enemy's, after the kill the local object's iff the area has one).
- **THE FIELD, the rule's third source** (12.10.8 as built, `RR_ABI` 22,
  2026-12-06). With no enemy and no local object, a DEBRIS FIELD - RRSA's
  thing 0 when its kind is `TK_FIELD` - is the contact: FLT's same
  no-enemy branch publishes `RRSIF_NOTGT | RRSIF_FIELD` (8), RANGE its
  `trange` (hu, the phase-0 range the tick keeps) and POS its `T`, in the
  enemy's units. The order is now **enemy > local object > field > NAV's
  selection (direction only)**. "Within scanner range" is every live thing:
  a field past `FENCE` (29,000 hu, 14.5 km) is dropped by the tick, so a
  live field is always in range, and the scope needs none of its own (it
  takes a direction; RNG reads to 65 km). Thing 0 is the one looked at:
  things are PACKED (12.10.1), so thing 0 is a field whenever any is, and
  a second field is the older one's neighbour - the wreck you just made is
  thing 0 only until a second kill, after which the scope shows the first
  (the next refinement, if it matters: the nearer of the two, a compare).
  **The producer chooses; VID tests a flag**: `vid_ktext` draws `TS_RANGE`
  under `RRSIF_LOCAL | RRSIF_FIELD` - the same instruction with a wider
  immediate (0 bytes, 0 cycles) - and the scanner already plots any POS
  with a RANGE under `RRSIF_NOTGT`. **NAV defers as it does to a station**:
  `nv_scanpos` leaves the block alone when `FS_lkind` is set OR thing 0 is
  a field (one compare and a branch, +7 bytes of NAV: NAV's FRAME runs
  after FLT's in `SYSTEM`'s row, so without it the selection's direction
  would overwrite the field's). The local object's copy and the field's
  are ONE copy off a source register: `FS_L` and `FST_T` both have their
  range 11 bytes on (`FS_lrange`, `FST_trange`, an `%error` if either
  moves), so FLT's branch grew by **+16 bytes**, not by a second list of
  copies (+43). **Cycles**: a Skirmish with an enemy alive never reaches
  the branch (the enemy arm jumps over it: `offcost` 0); a SYSTEM frame
  with neither an enemy, a station nor a field, two compares where it was
  one (~+25 cycles); with a field, the four copies (~+120). **The dot's
  style** stays the enemy's (a solid dot ahead, a ring behind): a hollow
  or slow-blinking field glyph is two more 8-byte sprites a panel in VIDH's
  art and its selection, and VIDH is at 88.9% of its slot - not free, so
  not built (12.10.8's *Not in this step*, unchanged). RNG says which it
  is: a field's range counts DOWN as you fly in and stops at 0 inside it.
- **THE TGT WELL NAMES THE CONTACT** (the owner, 2026-12-06, asked whether
  the well should show the station's name when RNG shows a station: *"yes
  that would be good"*; `RR_ABI` 22). Where an enemy's class goes
  (`TS_NAME`, now **8 cells**: a planet's or a station's name is up to 8,
  18.6, where a ship's class is 7), under `RRSIF_LOCAL` the LOCAL OBJECT'S
  NAME - `HIGHDOCK` - and under `RRSIF_FIELD` `DEBRIS`. The portrait well
  stays dark and the bars empty: a station is not a target. **The source**
  is the block VID already copies: `RRSX_LNAME` (8 cells of its own since
  `RR_ABI` 50; it was `RRSI_LNAME` = `RRSI_ESHIELD`, the enemy's shield and
  hull words, which an enemy beside a station showed as the place) holds the name, space-padded, written by NAV in `nv_scanpos`'s
  local-object arm off the system record (`nv_snad`: the record's name
  cells for `NVB_HERE`, the POI the local object is - the routine
  `nv_sname` already used, split so both share it), so a GENERATED
  system's names work as KESTREL's do, and VID learns no record layout.
  `DEBRIS` is VID's own 7-cell constant. **VID's key**: a model's or
  `DEBRIS`'s name is a constant, so its key is a byte as before (0FDh for
  `DEBRIS`); a local object's is not, so under `RRSIF_LOCAL` the field is
  FORMATTED each time the round robin looks at it (the key forced stale)
  and `vid_text` draws only the cells whose character changed - nothing,
  while the name stands. **Costs**: a Skirmish, nothing (the target arm
  takes the field's key before the new tests; NAV is not loaded); a
  SYSTEM frame with a station NAV's eight-byte copy (~250 cycles) and,
  one pass in five or six, the name's format and compare (~700); with a
  field one more test. **Bytes**: NAV +49 (with the field's +7), VIDH,
  VIDC and VP +51 each (with 0 for the field), FLT +16. (The two bytes
  over a `dec cx` are `vid_format`'s `.c7` keeping `mov cx, 7`: TS_RANGE's
  `-------` arrives there with CX unset, and the first build's `dec cx`
  ran `rep movsb` across the segment on a jump's first frame.) Both pages agree
  (the name is drawn by the leader and replayed by the follower, 13.3).
  Checked by `reguluscockpit`'s contact leg on CGA, a lone Hercules and
  mode 0Dh: VID's own caches, every page, read `HIGHDOCK` at the start and
  `DEBRIS` beside a field at MERIDIAN.

VIDH 10,358 bytes of image, 14,558 with its bss: **88.9% of its slot**
(+151 bytes for the four; the owner's line for this wave was 89%). VIDC
70.1%, VP 79.9%.

### 13.5.2 The pilots: who is in a well (`RR_ABI` 43)

**The TGT well shows a PILOT, by id.** FLT's FRAME publishes
`RRSX_TPILOT` (RRSX byte 21, the spare): the present enemy's pilot (12.8.1,
the block's `epilot`), 0 NOBODY - positive, so a block nobody wrote shows
nobody. VID keeps who the well shows in `vid_ptg` (a pilot id, no longer the
`NOTGT` bit): `vid_derive` compares the copy's byte with it and on a change
picks the asset (`vid_ptsel`: nobody the blank portrait `RRA_BLANKP`, a
pilot the ART's target portrait) and draws both wells. AT THE MODE SET
(`vid_pinit`) the well shows nobody while the scenario has `RRSNF_NEW` or
`LOAD` pending - the block is the last flight's then (12.8.1) - and
otherwise the block's pilot (a return door, the debugger's unload: the
same flight). So a flight with no enemy shows nobody from its first frame,
the mode set's draw included, and an enemy's ARRIVAL - a Skirmish's setup,
a restart, an interception - is the one event that brings its pilot, its
class (`RRSI_MODEL`, no `NOTGT`) and its START line onto the cockpit, on one
frame; its death or departure the one that takes them off. (On a two-page
mode the cockpit may take a packet a frame late - the follower replays the
leader's copy, 13.3 - but all of it on one frame.)

**The START line is a spawn's.** `RRST_FIGHTS` moves only at a spawn
(12.8.1), so `vid_anim` speaks START whenever it moves - 18.25.3's test of
`NOTGT` beside it is gone, dead. And `RRSX_COMM` 0 is "none yet" (a setup
resets the serial), never a COMM: `vid_anim` skips it - it spoke START at a
run begun after a Skirmish.

**The lookup and the art: the contract.** A pilot id names a PORTRAIT (the
eight frames of 13.5, per adapter) and a LINE SET (the target voice's pools
of `comms.txt`). Ids are assigned in `rrsim.PILOT_*` / `rrabi.inc RRPL_*`,
1 KRAG (every enemy today); 0 is nobody and has no art. The run's generator
chooses (`rrnav.pilot_for(faction, tier)`: a table by faction, banded by
tier, one row today); a Skirmish flies `PILOT_SKIRMISH`. What this wave
built is the id and the lookup; the ART still holds one target portrait per
adapter (`RRA_DIR`'s side 1, KRAG's), so `vid_ptsel` maps every id to it
and an id past the table reads as the first entry, never as nobody. **What
the art route owes** (the cockpit's part rows, 13.2, read at run entry): a
PILOT TABLE in the art - per adapter, an RFA per pilot id - 1, and per id a
comm table (or a voice index into one), replacing `RRA_DIR`'s fixed target
side; `vid_ptsel` then indexes it by `[vid_ptg] - 1`, clamped to the
table's count, and `vid_comm` takes the target speaker's pool from the
pilot's set. One portrait in memory at a time is enough (the well shows
one): the art route may read the pilot's portrait into the well's buffer
at the arrival rather than keep them all. The OWN well's pilot is the same
shape and is not done: VANCE is hard-wired (`rrface.OWN_PILOT`, `RRA_DIR`'s
side 0), whatever slot or class flies; the save slots' pilot card (19.7)
has no portrait id yet. FACTIONS, the selector's other half, are the spawn
record's faction byte today (5 bits, read by no tick); colouring an NPC
model by faction is a later wave's, and leaves the pilot table keyed the
same way.

**Bytes** (the images, against 951da0474): VIDH 8,248 -> 8,252, VIDC 7,918
-> 7,922, VP 8,177 -> 8,181 (**+4** each: `vid_pinit`'s pending test +12,
`vid_anim` -8 - the `NOTGT` guard's 12 out, the COMM 0 skip's 4 in -
`vid_derive` one instruction shorter, the TS_ROUTE key a byte longer). FLT,
NAV, SND and SHL: 12.8.1.

**Tests.** `regulus-run-new` (`tests/regulusgen.py run`, CGA, Hercules,
VGA): from NEW RUN's mode set, a stop before and after every frame's ticks,
24 frames - nobody in the well (`vid_ptg` 0, the blank asset, card memory
on every page of CGA and Hercules against `rrface.blank_pixels`, no lit ink
in VGA's glass), `RRSX_TPILOT` 0, `NOTGT`, no COMM line; then a gunship's
spawn record written (NAV's way in): the first cockpit frame with its pilot
has the portrait, the class (`vid_tgt` 1) and the START line, the frame
before none of them, at most one frame after the packet's; pinned and shot,
the frame the pilot leaves has the well dark and the fields gone. The same
frame-by-frame watch runs at CONTINUE's first frames (`regulus-run-save`)
and inside `comms_quiet` at every lane's and jump's arrival
(`regulus-gal-map`). Red: VID's mode set reading the unwritten block's
`NOTGT` (KRAG at the mode set's stop, CGA), and FLT counting setups as fights
with the spawn's count taken out (a START line at the run's empty start,
none at the interception).

### 13.6 What the Wave 7 cockpit costs

Measured (`tools/rrbench.py offcost` against the tree before Wave 7's
drawing, frames 100-103 of the bad scene with no mount fired - `RRQUIET=1
RRTRF=100,101,102,103`, the enemy in the view and the seeker counting -
MartyPC, instruction by instruction; cycles a frame):

| site | Hercules | CGA | VGA | why |
|---|---|---|---|---|
| R3D `r3_draw`: the extension's door | 67 | 67 | 73 | one test a frame: two words of SCENE, `jnz` not taken |
| VID `vid_derive`: the HIT lamp's test | 42 | 43 | 48 | two instructions and a `jne` not taken a pass that sees the block move; it was 68, 68 and 71 with the word derived and stored every pass - `offcost` against the tree before the hold: `vid_derive` -26, -25 and -23 cycles a frame (the word is written only at a hit and at the hold's end, 13.3) |
| VID `vid_k1`: `IT_STEXT`'s dispatch | 31 | 157 | 80 | a compare a text instrument looked at |
| VID `vid_hud`: the urgent gate, 9 more words compared | (in the pass's noise) | | | two compares and a test a pass |
| VID `vid_acheck`, `vid_ahud` / `vp_ahud` - the option ON | 436 | 443 | 603 | the faces' look a frame: `vid_acheck` 384-386 on each (a poll of 62 bytes, 13.5 - the ~150 first written in this row was an estimate by instruction count, not a measurement), `vid_ahud` 52 and 57, `vp_ahud` 217 with its latch; OFF: none (5.4). Measured on the merged tree, the same frames against Phase 2's spine before the merge; the other four rows re-measured there at 67, 66-72, 60-161 and in the noise |

and with `RRO_NOFACE` 1 (portraits off) no line of `vid_acheck`, `vid_ahud`
or the faces ran on any machine. The rest of those frames' differences was
what moved on the cockpit: the LOCK readout's letters as the seeker counted
(`vid_ktext`, `vid_format`, `vid_stext`: 1-3k a frame while it changes,
nothing while it stands), a glance's overlays. Measured costs of what is
drawn, from the same traces:

| item | cost (cycles) |
|---|---|
| a portrait's frame change, one box | ~2.4k on Hercules (`vid_aov` and `vid_pblit`: 7 rows of the box), ~3k on mode 0Dh (3 rows, four planes), ~1k on the CGA (3 rows) - and the decision round it, when the clock fires (`vid_anim`, `vid_aface` for both sides, `vid_adraw`), ~1.5-2k |
| a small-font field's changed cell | ~0.2k (CGA, a byte); a mode 0Dh pair of cells ~0.8k (four planes) |
| a frame with one missile's mark | ~3.2k (`r3_xtra` 0.6k, `r3_mkdraw` 2.3k with its three spans, `r3_lndrawx`): where the same missile as a line cost 4-5.5k (`r3_lapc`, `r3_line`, `r3_hrow`, `r3_lkof` - the base's trace of the same frames) |
| a flashing object | cheaper than a lit one: two immediates for two loads a face, and one ink |

## 14. Sound (SND, slot S)

The overall plan's 5.1 is the design and the combat plan's 7 Phase 1's
share. `apps/regulus/rrsnd.asm` is the module, `tools/rrsong.py` compiles
its data out of `apps/regulus/music/*.rrs`, and sound is COSMETIC: SND reads
STATE's event word and SCENE and writes nothing another module reads.

### 14.1 Backends, and who claims what

At the DOOR the spine asks what sound there is (`rr_sndprobe`):
`OSAPI_SND_CAPS`' `SND_CAP_FM`, then `SOUND.DRV`'s `SNDV_IDENT` and
`SND_FM_INFO` (SPEC.md 34.12). `RRSV_SNDINFO` answers that without a kernel
call: `RRSNI_TONE` 1 (always), `RRSNI_FM` 2 (a chip), `RRSNI_FMUP` 4 (the game
holds it), `RRSNI_SPKMUS` 8 (the mode in force lets the speaker play music:
the mode table's `rr_modeflg`; flight's is clear), AH = `SND_OPL2`/`SND_OPL3`.

SND's INIT, which runs at the door, picks the backend: `RRSV_FMCLAIM` (FM
verb 5, OPL2 mode: channels 0..7, the tone voice 8 never) and the FM chip
when it is granted, else the speaker. The spine gives the chip back after
the bracket returns (`rr_fmoff`, FM verb 3) whether or not SND's EXIT could.

### 14.2 The service point

**The sound's clock is the rate hook's period count, never the frame.**
The hook counts its periods twice: into the frame loop's word and into the
SOUND-DUE word (section 9). `rr_sndpt`, the service point, takes ALL of
them at once: when slot S is occupied it calls `RRV_S_SERVICE` with AX =
every period since its last call, unless SERVICE's last answer said it may
SLEEP that many and the WAKE WORD is zero. The wake word is a word of a
shared segment SND names at INIT with `RRSV_SNDWAKE` - STATE's event word -
so an event always wakes it: one a simulation tick raised since the last
call (`RRDB_TICKS` moved), because a fight that is not ticking - over, or
held by the host - leaves its last events standing, and those would wake it
every period for nothing. A service makes at most ONE `RRSV_OPLW` (or
tone calls on the speaker), however many periods it covers.

**The service point runs at every opportunity**, which is what bounds how
late a note can be: after every stage of both lists (so every simulation
tick is followed by a service that reads its events); around the mode set
(`rr_video`); and wherever a module's loop runs longer than a period, through
`RR_SNDPOLL` (5.2): SHL's rows (`sh_put1`, `sh_clr1`, so a screen drawn whole
and the setup's ship change), VID's and VP's cockpit art (a row at a time),
R3D's raster (before each visible face), the run-entry cockpit composer
(`ck_poll`, an op and an encoded row at a time: 13.2.1) and NAV's galaxy and
system generators (`RG_SNDPOLL`, an attempt, a node, a candidate). A check that finds nothing owed is a compare.

**SND keeps time by periods, not by calls.** Every due - a note's, a
pattern's, an effect step's - is an absolute count of periods on SND's own
clock (`sn_now`, advanced by AX), and the next due is the last one plus the
event's length. So a service that comes two periods late plays what fell due
two periods late, and the NEXT note is on the grid: lateness never
accumulates, and the tempo is the rate's whatever the frame rate. In one
service a channel moves straight to what is sounding NOW: an event whose
whole length is already over is not keyed (only its patch and volume are
applied), so a catch-up plays at most one note a channel, and a long gap
skips the time it missed rather than playing it late - the music never lags
behind the action. An effect's steps are applied in order up to now (their
register writes are deltas, so none is dropped, and they go out in the one
batch); after a gap of more than `SN_GAP` (16) periods - twice the longest
sleep - a sounding effect is
dropped instead.

**Before a gap nothing can service, the voices are keyed off**: the spine
calls `RRV_S_HUSH` before `RRSV_FREAD` and `RRSV_FWRITE` reach the kernel,
and before it reads a module or a part off the disk (`rr_cread`, `rr_assld`) (a
disk transfer: F9's save is ~0.8 s on a 5150), so a note is silent through
the gap rather than stuck. The next service skips the missed time and
re-keys each music channel whose note still has `SN_REKEY` (4) periods to
run, so the music resumes in tempo.

**THE CLOCK is 16 bits and wraps, and only DIFFERENCES are compared.**
`sn_now` counts periods from 0 at a door (SND's bss is zeroed at every
load, the resident one's too: 7.4), so it passes 8000h **15 min 0 s** into
a bracket and wraps at 30 min, and every due on it - a note's, a
pattern's, an effect step's, the next service's - is asked "still to come?"
as the SIGN of due - NOW (`SN_DIFF`: the subtraction, then `or reg, reg`,
so a `JG`/`JLE` reads the difference alone). The owner's report, 2026-12-07:
*"after sitting still for a couple minutes, the music 'hung up' on a note,
and stopped"* (a system flight after an interception's kill, the AdLib): a
bare `sub reg, bp` left OF set whenever the due and NOW straddled 8000h,
and the `JG`/`JLE` after it then compared the two as SIGNED NUMBERS - a due
just past 8000h read as already over while NOW was just short of it. From
the first such due to NOW's own crossing every service started the next
pattern and read all of it as past, keying nothing off and nothing on: the
notes sounding held and two to four bars went by unplayed. `system` across
the turn held its sub and pads **494 periods (13.6 s)** on MartyPC's 5150
with its AdLib, and `rrsong.py idle` with the old compare finds keys held
up to 1,536 periods (42 s); on the speaker, whose tones end themselves,
it was silence. It happened at 15 min into any bracket and again every
30 min - sitting still is when nothing else covers it. Since `SN_DIFF` (8
sites, 16 bytes) the music crosses 8000h and 0 as anywhere else, and
`Player` keeps the same 16-bit clock (`d16`, `Player.later`), so the host
model wraps where the module does.

### 14.3 What plays

| | FM chip | speaker |
|---|---|---|
| music | channels 0..4, both songs | the song's `spk` channel, its `spk2` where that rests; only where `RRSNI_SPKMUS` (or the host's `RRSNCF_SPKMUS`) allows, and never over an effect |
| effects | channels 5..7, the three GROUPS (0 guns, 1 hits, 2 big); in a group the higher or equal priority replaces | one voice; the higher or equal priority replaces |

The effects and what starts them, in rising priority: enemy bolt, player
bolt, enemy beam, player beam (`EV_*_BOLT`, `EV_*_BEAM`), enemy shield hit,
enemy hull hit, player shield hit, player hull hit, bump, the enemy's jump
out (`EV_E_JUMP`), an explosion (`EV_E_DEAD`/`EV_P_DEAD`); the LOW-SHIELD
ALARM (shield under a quarter, or rrsim's `EV_ALARM`, every 1.5 s) and the
TARGET LOCK (SCENE's object 0 inside |x|, |y| < z/8 of the crosshair, kept to
z/4) are looked at every 6th simulation tick. A finished fight's frozen
events are heard once.

**The song follows the mode** (`sn_msong`, the song column of 15.1): the
title, setup and the result play `title` (on the speaker too: their
`RRMF_SPKMUS`), flight and the demo `combat`, a system `system`, a jump
`jump`, a dock `station`; the map and the panel want `system` - the same
song number, so it goes on across `SYSTEM`, `MAP` and `PANEL` where it
stands rather than restarting (a song is started from its top only when
the song wanted CHANGES). The map's own ambient was weighed and not built:
`system` is already the sparsest song (2 notes a second) and a second one
would be ~400 bytes for less continuity.

**THE STINGS**: a song played ONCE (`order ... end`; its header's third
byte is 1, and stings are numbered after every looping song,
`SNDG_NLOOP`). Started (`sn_stplay`), it replaces the song sounding - the
voices keyed off where they stand, their release ringing on - and plays to
its end whatever the mode wants meanwhile (`sn_target` waits; only the
MUSIC option turned off cuts it); at its end (the order list's loop byte
`LOOP_ONESHOT`, 0FEh, in `mus_tick`) the voices are keyed off and the song
the mode wants starts from its top. On the speaker a sting plays in ANY
mode, flight included (it is a few seconds, and an effect still has the
voice over it); the song after it only where the mode allows. What starts
one:

| sting | started by | then |
|---|---|---|
| `arrive` | a mode TRANSITION, `sn_trans`: `JUMP` -> `SYSTEM` (the arrival, or the abort) | `system` (the same five voices: no patch write) |
| `victory`, `death` | the fight's RESULT, on the tick it appears (`FS_result` = won / destroyed; an escape has none) | the mode's song: in `FLIGHT` that is `title` by then (`RESULT` comes 55 ticks on and the stings are 3.1 and 4.4 s); in `SYSTEM`, `system` |
| `intercept`, `hail` | NAV (Wave N6): an enemy coming into contact, a hail raised (17.12) - `RRSP_STING` (SCENE, 1 the interception's, 2 the hail's), which `sn_poll` takes after a transition's own sting and zeroes, so the interception's plays over `arrive` (both are `JUMP` -> `SYSTEM`). Every service compares the byte, a SCENE read and a compare, and polls at once when it is set (until 2026-12-07 it waited for the next poll, seconds: below, *the departure*); in a JUMP or LANE row it is dropped. The host's `RRSNC_REQ` plays them too | the mode's song |

**The departure is the jump's own song** (2026-12-07; `regulussong`'s
AdLib key walk found `hail` playing where `jump` belonged, four times in
three agents' runs). A sting asked by NAV (`RRSP_STING`) is read at the
**next service**, not at the next poll. The poll came only every `SN_POLLT`
(31) services, seconds apart when the music sleeps, and the first look
was often the one at the JUMP row change. There the station's hail,
raised 2 s after the walk's start, replaced the `jump` song just started.
Into a DEPARTURE's row, JUMP or LANE (`sn_depart`), **a sting already
sounding ends** and the row's song starts at once. A NAV sting asked for
in such a row is **dropped**: NAV drops a pending hail at the spool, so the
hail does not follow you through the jump. So at most a hail rings over
the 1 s spool. The jump always starts on `jump` (nothing, on the speaker,
whose JUMP row plays no music). The other stings keep the rule above: they
play to their end. `Player.service(depart=True)` is the same rule on the
host. `regulussong` sweeps a hail then the jump at 0 to 90 periods on the
host, and at 0, 4, 18, 40 and 80 periods on the AdLib guest
(`rrsongguest.py departure`: a hail poked into SCENE, then the mailbox's
JUMP). Before the fix the guest played `hail` at 0 to 40.

**The jump's end** is that mechanism and nothing else: `jump` is cut where
it stands - its phrase and its drive can end on any tick - and the sting
covers the cut. **Owed to NAV** (N5/N6) is the trigger the stings above
cannot take from a mode change alone, because an interception and an
arrival are both `JUMP` -> `SYSTEM`: the proposal is that SND, which already
reads STATE, reads the NAV block (17.7) at the transition - its `mode` byte
`NM_DROP` with the `spawn` record pending is the interception, a POI's
interaction on offer (`NVF_OFFER`) rising is a hail - once `rrnav.py emit`'s
equates are in `make regulus` (N4). That is one more row of `sn_trans`'s
kind and no new interface.

**A FIGHT IN A SYSTEM PLAYS `combat`** (the owner's report, 2026-12-06:
*"combat music is not playing when I am interdicted"* - `sn_msong` gave
`SYSTEM` its song whatever was in it, and nothing else was asked). The
rule: on an interception the `intercept` sting plays (above), then
`combat` for as long as an enemy is PRESENT - STATE's `FSF_ENEMY`, which
the simulation sets at the spawn and clears at the despawn (a kill, or an
escape by jump: 17.11) - and when the fight ends the mode's own song comes
back: `system`, or during a resumed jump `jump`. The song SND follows is
a KEY, `sn_key`: the mode row, OR `SN_FIGHT` (80h) when that row's song is
`system` and `FSF_ENEMY` is set; a change of KEY is what changes the song
(and looks up `sn_trans`), so the map and the panel opened mid-fight go on
playing `combat` where it stands, as `system` goes on across them. The KEY
is made in `sn_poll0` and nowhere else. Music is not the
simulation's: no `RR_SIMVER` moves for it. `combat` is written at the
jump's 136.5 BPM, so an interception runs straight into it.

**ONE TABLE: the song each state plays**, and the rule that makes every
exit right without a case per exit:

| state | the KEY's inputs | song |
|---|---|---|
| title, setup, result | mode row `TITLE`/`SETUP`/`RESULT` | `title` |
| a Skirmish's fight, the demo | `FLIGHT`/`DEMO` | `combat` |
| system flight, no enemy | `SYSTEM`, `FSF_ENEMY` clear | `system` |
| the jump (spool, subspace) | `JUMP` | `jump` |
| an interception | `JUMP` -> `SYSTEM` with `RRSP_STING` 1 | `intercept` (a sting), then the next row |
| a fight in a system, the map or panel over it | `SYSTEM`/`MAP`/`PANEL`, `FSF_ENEMY` set | `combat` |
| a station's hail; the panel over a planet or station | `PANEL`, `FSF_ENEMY` clear | `system` (the `hail` sting first where NAV raised one) |
| docked (the dock screen) | `DOCK` | `station` |
| the map, no enemy | `MAP` | `system` |
| wormspace (Phase 3 stage 2) | - (no row yet: UNUSED) | `lane`, looping; it ends in the `arrive` sting |

**`lane`** is written now and asked for by nothing: it is the wormspace
lane's piece for Phase 3 stage 2, in the table so that the row that will
play it has its song. E minor at `jump`'s 136.5 BPM with `jump`'s five
voices (drive, lead, sync, pad, noise), so `arrive` takes it over with no
patch written and in key, as it takes `jump`: four bars climbing - the
bass E G A B, the lead G4 to G5, the arpeggio rising - then a fifth bar,
the B7 dominant in eighths, that LOOPS (`order la1 la2 la3 la4 | la5`).
The head is 7.0 s and a loop 1.8 s, so a lane run of 6 to 9 s (18.25.2;
3 to 8 s until then) is cut inside the climb or on the dominant, and the dominant is what `arrive`'s
E resolves. Cut anywhere, it is the jump's end's mechanism and nothing
else (above).

**NAV'S TONES** (Wave N6's owed item; the owner: *fewer sounds is
better, nothing that repeats every tick*). Each is an effect in
`sfx.rrs` - data, both backends - in group 2 on the chip (channel 7, the
"big" group: an effect there replaces one of no higher priority), on the
speaker's one voice. All are in E minor, the system songs' key, and none
is longer than 310 ms keyed:

| what | effect, priority | FM (Hz/periods; 27.5 ms a period) | speaker | keyed | raised by |
|---|---|---|---|---|---|
| a jump asked for with no destination (`NO DESTINATION`) | `nodest`, 5 | 659/4, 494/6: a falling fourth, "uh-uh" | 659/4, a gap, 494/5 | 275 ms | the cue `RRCUE_NODEST` |
| the drive jammed (`DRIVE JAMMED`) | `jammed`, 5 | the klaxon patch, 175/165 Hz warbled twice | 147/110 Hz twice | 247 ms | `RRCUE_JAMMED` |
| the drive still charging (`DRIVE CHARGING`) | `charge`, 5 | 988/2, a gap, 988/3: two short pips | the same | 192 ms | `RRCUE_CHARGE` |
| the jump asked for where you are (`ALREADY THERE`) | `there`, 5 | 494/3, 659/6: a rising fourth, the answer to `nodest`'s | 494/3, a gap, 659/5 | 247 ms | `RRCUE_THERE` |
| any other refusal (offline, no credit, no reply) | `refuse`, 5 | 220/8, the tone NAV played itself until now | 220/8 | 220 ms | `RRCUE_OFFLINE`, `_NOCRED`, `_NOREPLY` |
| the drive spooling (`J` with a destination) | `spool`, 4 | the drive patch, E3 B3 E4 B4 E5 rising | the same notes | 302 ms | SND: NAV's mode `AREA` -> `SPOOL` |
| the spool given up (`J` again; or jammed, whose cue then replaces it) | `spooldn`, 4 | the same falling | the same | 302 ms | SND: `SPOOL` -> `AREA` |
| the departure | `jump`, 7 (the effect a Skirmish's enemy jumps out with) | - (the `jump` SONG is the departure on the chip) | its slide, 200 to 2,400 Hz in 10 calls | 275 ms | SND: `SPOOL` -> `JUMP`, on the speaker only |
| the selection moved (Tab, the overlay's cursor) | `select`, 1 | 1319/2, a tick | 1319/2 | 55 ms | SND: NAV's `sel` byte, overlay on, mode `AREA`; at most one a `SN_SELGAP` (9) periods, 247 ms |

**How they are raised.** The four refusals and the rest are a CUE:
`nv_nput`, where NAV has always made the refusal's tone, now hands its
refusal code (`RF_*`, which `RRCUE_*` equals) to the spine's
`RRSV_SNDCUE`, which writes it into SND's control block (`RRSNC_CUE`) and
clears SND's sleep, so the next service - within a period - plays
`sn_cuefx`'s effect and zeroes the byte. NO tick state: a refusal is not
in the simulation and `RR_SIMVER` does not move; a cue is not kept across
a muted service. Everything else SND WORKS OUT for itself from the NAV
block (17.7) it can already read in STATE, at a new simulation tick in a
NAV row (`sn_nav`, called by `sn_events`): the mode byte moving is the
spool, the spool given up and the departure; the selection byte moving
with the overlay on and the drive idle is the tick. A sweep through a
cluster inside the gap is ONE tick, sounded for the selection that stands
when the gap ends; a selection lost (0FFh) is none; the first look after
another mode row records the block and sounds nothing (`sn_poll0` forgets
it outside the NAV rows), so entering a system is silent. These lag by
SND's sleep - up to `SN_SLEEPMAX` periods (220 ms) with no music - which
for a spool and a tick is below what the ear sorts from the keypress.

**What is NOT sounded, and why**: the overlay switched on or off (`N`:
the tick covers what it changes, and the overlay is on the glass at
once); a station's docking offer (`NVF_OFFER` - it rises and falls at the
range and speed threshold, so a tone there would chatter; the message line
says it); the map, the panel and the dock screen opening or closing, and a
panel choice made (the screen changing is the answer, and a tone would be
an edit to SCR and SHL); the arrival, the interception and a hail (their
stings, above); the jump's abort (`arrive`, the same transition); the
drive's charge running down (a countdown would be a sound a tick). On the
chip a tone is on channel 7 and never touches a song's 0..4, so it lands
over `arrive`, `intercept` or `hail` without cutting them; on the speaker
it takes the voice for its 55-302 ms and the sting's next note takes it
back (the stings have the speaker in every mode, an effect over them, as
in a fight).

**THE RULE**: the song is a FUNCTION of the KEY, and the KEY's inputs are
exactly two - the mode row and the enemy bit - and **SND compares BOTH on
every service** (`sn_service`'s `.poll` test: the mode against `sn_mode`,
`FSF_ENEMY` against `sn_lfe`, the bit as the last poll saw it). Neither is
remembered as a state of SND's own, so no exit has anything to undo: every
way OUT of a state - the panel's LEAVE, Esc, a choice that docks, a choice
that ends in a fight; the dock screen's Esc and launch; the map's M; a
kill or an escape - lands in a mode row and an enemy bit, and the next
service makes that pair's song. The state underneath is restored because
it is recomputed, not because it was saved. The cost is the second
compare, a STATE byte and an `and`, on every service in every mode (in a
Skirmish the bit moves at the spawn and the kill and nowhere else, so it
costs two extra polls a fight, and the key it makes is the `FLIGHT` row's
either way); `SN_POLLT` remains for what no compare sees - the hail and
interception stings' `RRSP_STING` and the events' bookkeeping.

The owner's report that this table answers, *"accepting a station's hail
then selecting LEAVE leaves the station music playing"* (2026-12-06), was
**not reproduced**: LEAVE, the dock screen's Esc and REQUEST DOCKING were
traced service by service on a 5150 CGA (speaker, with `RRSNCF_SPKMUS`), a
Hercules with and without an AdLib, and an XT VGA with a Sound Blaster, and
the song was `system`, `station`, `system` each time. What the trace found
instead was the same family: the enemy bit was looked at only at a poll,
and polls come every `SN_POLLT` services - sparse when the music sleeps,
~3 a second - so a SYSTEM start, whose first poll saw the previous fight's
stale `FSF_ENEMY`, played `combat` for **about 10 seconds** (the "second
or less" this section claimed was wrong), and a fight's end was as late.
With the bit compared every service the start corrects at the first
service after the simulation's first tick. `regulusnavkeys` asserts the
song after the start, LEAVE, REQUEST DOCKING and the dock screen's Esc,
and after an interception and its kill (`station_legs`, `fight_music`).

On the chip a patch is written only where it differs from what the channel
holds, and every A0h, B0h and level is shadowed, so nothing is written
twice: a note is a key-off, its A0h if it moved and its B0h; a slurred note
(`~`) is its B0h alone. On the speaker a music tone is asked for only when
the note changes, for what is left of it plus a margin (`(left + 1) / 2 + 1`
kernel ticks, so it is never cut short of the next note by the kernel's
18.2 Hz clock), and a rest that follows it ends it with an "off" call at
its due: the gap between two notes is the service's latency, not a kernel
tick's phase. An effect's tone runs its step's `(ticks + 1) / 2` kernel
ticks as before.

**The chatter rule** (FM): an effect's ONE-TICK step that is neither its first
nor its last is POSTPONED when the last service sent a batch - its registers
go out on the next tick, in front of the step due then, in one batch. A
glide's run of one-tick steps (the beams' slides, the bolts' chirp) is then
heard at every other step, 55 ms apart instead of 27, and costs half its
batches; nothing is dropped, because a step holds only the registers that
changed. `tools/rrsong.py`'s `Player` applies the same rule, so `rrsong.py
wav` renders what the chip plays.

**The options** (5.3), applied by `sn_optap` at INIT and at `RRV_S_OPTS`
(5.4) - no service reads one. `RRO_MUSIC` 0: `sn_target`'s read of the
wanted song is aimed at `sn_ff` ("none"), and the next service polls, so
the one playing stops and none starts; 1 again, the read is `sn_want`'s and
the mode's song starts from its top. `RRO_SOUND` 0: `sn_optap` stops the
song and keys every voice off once (`sn_play` 0FFh, `sn_hushn`) and makes
SND's own `RRV_S_SERVICE` entry `sn_svmute`, which keeps SND's clock and
answers `SN_SLEEPMAX` and nothing else - no events, no effects, no register
written; 1 again, the entry is `sn_service` and the mode it saw is
forgotten, so the next service
starts the mode's song. The chip stays claimed either way.

### 14.4 The control block

`RRSNC_SIZE` (14) bytes right after SND's context block - at
`RRDB_SLOTSEG[S]` : `RRH_CTX` + `RRC_SIZE`, no symbol map needed:
`RRSNC_REQ` (a song, 0FEh none: the host's), `RRSNC_FXREQ` (an effect, alone:
the host's), `RRSNC_FLAGS` (`RRSNCF_SPKMUS`), `RRSNC_BE` (`RRSNB_NONE`/`_SPK`/
`_FM`), `RRSNC_SONG`, `RRSNC_LAST`, and the counters `RRSNC_NSVC` (calls),
`RRSNC_NPAIR` (register pairs), `RRSNC_NCALL` (OPLW batches and tones),
`RRSNC_NFX` (effects started), and `RRSNC_CUE` (byte 13, the pad it was
until RR_ABI 21: a NAV tone's cue, `RRCUE_*`, written by the spine's
`RRSV_SNDCUE` and zeroed by the service that plays it; 14.3).

### 14.5 The data: `tools/rrsong.py` and the `.rrs` source

`rrsong.py emit` writes `build/rrgen/rrsnd.inc` (never committed); `rrsong.py
wav` renders a song or an effect on the host through `Player`, the module's
sequencer written again in Python, and a small OPL2 approximation (or, with
`--spk`, the speaker's square wave); `rrsong.py stats` prints what each costs.
The source, a line at a time (`#` comments):

- `patch NAME fb=F con=C m:mult=..,tl=..,ar=..,dr=..,sl=..,rr=..,wave=..,egt=..,vib=.. c:...` - one OPL2 voice;
- `sfx NAME prio=P group=G patch=NAME`, then `fm: HZ/TICKS ...` (glided with the key held; `!` retriggers, `@n` the carrier's attenuation, `~n` the modulator's) and `spk: HZ/TICKS ...` (0 a gap); `slide(F0,F1,N,T)` and `noise(LO,HI,N,T,SEED)` expand to steps;
- `song NAME`, `unit TICKS` (a duration unit), `channel N PATCH [spk|spk2] [fixed]`, `def NAME tokens` (`$NAME` expands it), `pattern NAME` then `N: tokens` lines, and `order NAME[+T] ... [|] [end]` (`+T` transposes all but `fixed` channels; `|` is the loop point, else the top; `end` makes the song a STING, played once: 14.3);
- `key NAME PCS...` (the pitch classes the song's notes keep to) and `meter UNITS BEAT` (units a bar, units a beat) - for `rrsong.py check` alone, no byte;
- a token is a note (`c4`, `f#3`, `bb2`, `/D` its duration in units, sticky), `~note` slurred, `r` a rest, `-` a hold, `vN` a volume, `p:NAME` a patch; `( ... )xN` repeats.

Compiled: a patch is 11 bytes (modulator 20h 40h 60h 80h E0h, carrier the
same, C0h); an effect `db prio, group, patch, 0 / dw fm, spk`, an FM step
`db ticks, n, n x {code, value}` (a code is a channel register A0h/B0h/C0h
or an operator's, +1 the carrier), a speaker step `db ticks / dw Hz`; a song
`db spk, spk2, sting, 0 / db 5 patches, 0 / dw order, patterns`, a pattern `dw
ticks, 5 x track`, a track `{note, ticks}`, `{60h rest | 61h hold, ticks}`,
`{62h, patch}`, `{63h, level}`, `{64h}` before a slurred note, `0FFh` the end.
The order list is `db pattern ..., 0FFh, loop`, `loop` 0FEh for a sting.

**Every song loops or is a sting that hands over to one.** A song with no
`|` loops to its top; `rrsong.py` refuses an order list whose `|` has no
pattern after it (the end mark would loop to itself, and `mus_tick` with
it, for ever), one with both `|` and `end`, a pattern after `end`, and a
song with no order list. SND refuses at assembly a mode's song (`sn_msong`)
that is a sting or a transition's, NAV's or a result's that is not one, so
a sting's end always starts a looping song (or none, where the speaker may
not play music). As built, what every piece does and what comes after it:

| piece | length | loops | its loop | after it |
|---|---|---|---|---|
| `title` | 43.9 s, 20 bars | yes | the top, 43.9 s | itself |
| `combat` | 35.2 s, 20 bars | yes | the top, 35.2 s | itself |
| `system` | 70.3 s, 20 bars | yes | the top, 70.3 s | itself |
| `jump` | 11.4 s, 7 bars | yes | bar 4 (4.4 s in): the 7.0 s drive | itself (cut by `arrive`) |
| `lane` | 8.8 s, 5 bars | yes | bar 5 (7.0 s in): the 1.8 s B7 bar | itself (cut by `arrive`) |
| `station` | 55.4 s, 28 bars | yes | the top, 55.4 s | itself |
| `arrive` | 2.6 s, 1 bar | once | - | `system` |
| `intercept` | 1.8 s, 1 bar | once | - | `combat` (the fight it announces) |
| `hail` | 1.8 s, 1 bar | once | - | `system` (the panel's) |
| `victory` | 3.1 s, 1.75 bars | once | - | `system` (an interception's kill); a Skirmish's: `title` (RESULT comes 1.5 s into it) |
| `death` | 4.4 s, 2 bars | once | - | `title` (RESULT) |

**THE LONG IDLE RUN** (`rrsong.py idle`, run by `regulussong`): every
piece left alone for ten minutes of song time on both backends - a sting
with the song after it above - serviced as the spine services it (the next
call when the last one's sleep is over), from SND's clock at 0, 7C18h and
FC18h (27 s before each of its turns). Each must still be playing at the
end, hold no key longer than its longest written chain, end on the song it
should, and play the SAME, service for service, from all three clocks -
which is what the 8000h defect broke (14.2, THE CLOCK). Its red arm is
`Player` with the old compare.

The tracks, all original to this game (`rrsong.py check`: tempo, key,
bars, ranges, density, stuck notes; `stats`: bytes and cost; the nominal
schedule, one service a period, the song's patches at INIT not counted):

| song | key, tempo | bars, length | character | notes/s | FM pairs/s, batches/s | speaker calls/s | bytes |
|---|---|---|---|---|---|---|---|
| `title` | A minor, 109.2 BPM | 20, 43.9 s | a horn over a plucked arpeggio | 6.4 | 18.4, 3.7 | 1.8 | 581 |
| `combat` | D minor, 136.5 BPM | 20, 35.2 s | bass octaves, lead, snare and hat | 10.3 | 21.7, 4.6 | 2.6 | 611 |
| `system` | E minor, 68.3 BPM | 20, 70.3 s (A, B with the flute, A') | a glass bell's slow arpeggio, swelling pads, a sub bass; the flute in B | 2.0 | 5.9, 1.1 | 1.1 | 499 |
| `jump` | E minor, 136.5 BPM | a 4.4 s phrase (2 bars and a 2/4), then a 7.0 s drive that loops | the lead climbs B-C-D-F# slurred over a slurred eighth arpeggio | 10.5 | 23.2, 4.6 | 1.8 | 446 |
| `lane` (unused until Phase 3 stage 2) | E minor, 136.5 BPM | 5 bars: a 7.0 s climb, then a 1.8 s B7 bar that loops | `jump`'s voices: the bass E-G-A-B, the lead G4 to G5, the arpeggio rising onto the dominant | 11.5 | 24.4, 4.7 | 1.5 | 316 |
| `station` | F major, a shuffle at 121.4 BPM | 28, 55.4 s (A, A, B, turnaround) | a walking upright, electric-piano stabs, a marimba tune, a shaker | 7.3 | 19.5, 3.5 | 2.3 | 698 |
| `arrive` | E minor (Em9) | a 6/4 bar, 2.6 s | the bell climbing into a swell | 3.4 | 10.2, 2.3 | 2.3 | 54 |
| `intercept` | E (the tritone) | 1 bar, 1.8 s | three stabs, a semitone clash | 7.4 | 18.8, 3.4 | 3.4 | 73 |
| `hail` | C major | 1 bar, 1.8 s | a two-tone chime over a pad | 4.0 | 11.9, 2.8 | 2.8 | 41 |
| `victory` | D major | 1.75 bars, 3.1 s | a fanfare, the horn and the lead in thirds | 10.4 | 28.3, 3.9 | 3.6 | 120 |
| `death` | D minor | 2 bars, 4.4 s | a slow descent, A7 to Dm | 3.2 | 8.6, 1.6 | 1.4 | 87 |

Songs 3,526 bytes, patches (25) 275, effects (21) 976, the note tables 384:
5,161 bytes of SND's 8,220-byte image, which with its bss (329) is 69.6%
of the 12KB slot (`rrbudget`, after NAV's tones and `lane`, from 7,328: +316
the song, +310 the eight tones and their patch, +188 the code and tables
that raise them; bss +5; then 8,164 to 8,180 for `SN_DIFF`, 14.2, and to
8,220 for the departure's rule, 14.3). Every song stays resident: a per-mode load would save ~2KB the
slot does not need and cost a read at a mode change. The speaker's
arrangement is the `spk` channel, its `spk2` where that rests: every
melody line kept between A3 and A5 (880 Hz), no arpeggio on the speaker
faster than a note a beat (the jump's eighths stay on the chip). `SYSTEM`
and `JUMP` have no `RRMF_SPKMUS` (the spine's mode table), so on the speaker
their songs are heard only where the host allows (`RRSNCF_SPKMUS`); the
stings are heard everywhere.

### 14.6 What it costs (measured, MartyPC's 5150 at 4.77 MHz)

One `RRSV_OPLW` batch is **3,185 cycles plus 1,077 a register pair**
(fitted over 23 batches of 1 to 11 pairs): almost all of it is
`SOUND.DRV`'s write delays, which count 6 and 35 status reads an OPL2 write
(SPEC.md 34.12.1) - ~210 us on this machine where the chip asks 23. A
SERVICE costs ~1,000 cycles of SND and ~800 of crossing and bookkeeping; a
tick SND sleeps through costs the spine a few compares. The whole service
point, a second of guest time, as a share of the machine:

| | speaker | FM chip |
|---|---|---|
| no music, nothing happening | 0.37% | - |
| the title song alone | 0.86% (host-allowed) | 1.33% |
| the combat song alone | - (not in flight) | 1.63% |
| combat song, the enemy firing | 1.35% | 4.8% |
| both mounts held, fighting | 3.1% | 9.2% |

The budget is 1% (overall plan 5.1 predicted "well under"). The speaker
meets it at rest; the FM chip's music is over it, and about half of that is the
driver's delays: a delay sized to the CPU (an XT's `in` is ~6 us, not 1)
is the change that would bring the songs under it. Until then the songs are
arranged to the price (`combat.rrs` slurs its octaves and keeps its second
pad for the break) and effects in a heavy exchange cost what they cost.

**The chatter rule, measured** (DBG's totals, 16.3: the service point timed
by the PIT, over a whole fight - fighter v gunship, seed 7, Space and X held
from the first tick, 1,070 ticks to the player's death, the Hercules 5150
twin with its AdLib, `os8088_5150_herc_sb_gla`, DBG loaded):

| | before | after |
|---|---|---|
| services | 700 | 722 |
| OPLW batches | 673 | 568 (-16%) |
| register pairs | 2,262 | 2,204 |
| effects started | 137 | 133 |
| the service point's share of the machine | 6.52% | 6.38% |

The host model (rrsim's events of the same fight through `Player`) predicted
729 -> 576 batches. The batches it saved were worth ~3,600 cycles each, as
the fit above says; but **the batches are not where most of the service
point's time goes in a fight**: fitting this run, a service costs some 6,800
cycles before its batch, four times the ~1,800 the table above was built on.
That is the next thing to look at, on the cycle counter.

**Looked at** (an instruction trace of 40 services of the attract demo,
every instruction's cycles by routine, kernel and driver apart): SND's own
part of a service averaged 6,800 cycles. Of it, an effect's start reloaded
its group's patch through the 11-register compare loop every shot, ~3,500
cycles for a patch that had not changed; the walk of the 11-entry event
table ~950 whatever the tick raised; the sleep computation over every group
~600; the music's note writes the rest. Beside it, every BATCH costs the
spine's crossing and service (~1,300), the kernel's `OSAPI_DRV_CALL_AT`
(~1,850) and the driver (~570) before its first pair - fixed prices a
service with fewer batches pays less often. Now the same patch again is two
level compares (`fm_patch`), the event walk ends when the tick's events are
started (`SN_EVALL`), the sleep is the minimum the effect and music walks
leave behind (`sn_fxn`, `sn_next`), and a service covering several periods
sends ONE batch where each period sent its own. A frozen fight's standing
events no longer wake SND every period (14.2).

**The timing, before and after** (MartyPC, the Hercules 5150 twins: the
AdLib's `os8088_5150_herc_sb_gla` and the speaker-only `os8088_5150_herc_gla`,
the speaker's music forced on in flight by `RRSNCF_SPKMUS`). Every music
key-on stamped off the guest's cycle counter and matched to `Player`'s
nominal tick; jitter is a note's offset from the median of its neighbours
within 1.5 s, in steady play (the first 1.5 s after a mode change apart):

| scene, frames a second | FM before: p5 / p95 (worst) | FM after | speaker before | speaker after |
|---|---|---|---|---|
| title, one ship turning, 17 | -21 / +25 (36) ms | -3 / +11 (13) ms | -27 / +15 (34) ms | -5 / +10 (11) ms |
| flight, the enemy near, 16 | -22 / +27 (33) | -3 / +12 (12) | - | - |
| the demo, the gunship close, 11.6 | -41 / +26 (44) | -4 / +14 (20) | -34 / +23 (39) | -4 / +7 (7) |
| empty space, 36 | -1 / +1 (2) | -1 / +1 (2) | - | - |

A note held longer than its length (a stuck note), the worst anywhere:
**746 ms before, 99 ms after** - 99 at the demo's entry, the BIOS mode set
(`OSAPI_FSX_MODE`, ~86 ms on Hercules) being the one gap no poll reaches.
Before, every mode change and every setup ship change held the notes
sounding for the length of a shell screen's draw (SHL's `M1.FRAME` 455-794
ms, VID's cockpit 380 ms) and the backlog cap then dropped all but 8
periods of it, so the music fell behind the action at each one and stayed
there (0.5 s at a setup screen, 0.1 s at a ship change, 0.6 s at a save);
after, the services run inside those draws, a
note is never more than ~45 ms longer than written, and the music stays on
its grid. F9's save (an 820 ms disk transfer): before, the notes hung for
it (622-746 ms); after, they are keyed off before it and the song comes
back in tempo, the notes still sounding re-keyed. On the speaker the
kernel's 18.2 Hz clock no longer ends a note before the next one starts
(it did, by 7-34 ms, every note).

**The price** (the service point whole, from `rr_sndpt`'s call to its way
out - nested polls included, the interrupts that land inside included -
over 8 to 10 guest seconds; the demo is the same recorded fight both times):

| | before: a frame; the machine | after |
|---|---|---|
| combat song alone (the host holds the simulation), 23 fps | 3,135; 1.51% | 3,028; 1.44% |
| a heavy fight, both mounts held, 18 fps | 13,550; 5.28% | 12,691; 4.97% |
| the demo, 11 fps | 20,183; 4.65% | 17,027; 3.85% |

An idle `RR_SNDPOLL` is ~100 cycles; R3D makes one a visible face (8 to 25
a frame), SHL and VID one a row while they draw a screen whole (a shell
screen's draw is 6% longer for its polls and the music it now plays).

**The songs of the system round, measured** (`tools/rrsongguest.py`,
2026-12-06, the Hercules 5150 twins: `os8088_5150_herc_sb_gla` for the
chip, `os8088_5150_herc_gla` for the speaker). PARITY first: at SETUP (the
title would start the demo's fight), the title song stopped by the host,
`Player` set to SND's own clock and shadows out of its bss, then every song
requested in turn, each for a whole loop (a sting: to its end and 1.5 s
on) with breakpoints on SERVICE's entry and on the batch (`..@sn_oplw`; the
speaker: `sp_tk`): every one of the guest's services was made again by
`Player` with the same periods, and its register pairs (tone calls) were
the guest's, pair for pair - all ten songs, both backends, and each sting's
end handing over to no song. Then the modes: `SYSTEM` plays `system`,
`JUMP` `jump`, `JUMP` -> `SYSTEM` `arrive` and then `system`, `MAP`,
`PANEL` and `SYSTEM` again go on with `system` where it stood (its order
list did not go back to the top), `DOCK` `station`, and a fight's result
`victory` and `death`. **That `modes` pass is the 2026-12-06 tree's, and it
FAILS today** (re-run 2026-12-07, the AdLib Hercules 5150): `JUMP`, `DOCK`,
`FLIGHT` and both results still pass, but the mailbox's `SYSTEM` rows read
`title` or `combat` where it wants `system` and `arrive`, and `MAP` and
`SYSTEM` restart the song - its expectations predate a mailbox `SYSTEM`
that brings an interception (`combat`, 14.3's fight rule) and the doors of
7.4, and nobody has reconciled it; it is a measurement, not a row. Then
THE COST: DBG loaded, each song alone at SETUP
for 20 guest seconds (~15 frames a second); the service point's share of
the machine by DBG's PIT-timed totals (DBG's own time in the whole):

| song | FM: the machine; a frame | FM: pairs/s, batches/s | speaker: the machine; a frame | tone calls/s |
|---|---|---|---|---|
| none (the service point idle) | 0.18%; 591 | 0, 0 | 0.17%; 559 | 0 |
| `title` | 1.26%; 4,078 | 18.3, 3.8 | 0.65%; 2,068 | 2.2 |
| `combat` | 1.51%; 4,924 | 21.3, 4.5 | 0.69%; 2,196 | 2.5 |
| `system` | **0.53%**; 1,687 | 4.8, 1.1 | 0.34%; 1,099 | 1.2 |
| `jump` | 1.55%; 5,039 | 22.8, 4.5 | 0.66%; 2,110 | 2.0 |
| `station` | 1.33%; 4,316 | 19.4, 3.4 | 0.63%; 2,028 | 2.2 |

`system` - the song under the 3D view for most of a run - costs a third of
`combat` (0.34% of the machine over the idle service point, against
1.33%). `jump`'s drive is 3% over `combat` (the same 4.5 batches a second,
7% more pairs: its eighths are slurred, two writes a note), for the 4 to
10 s of a jump, in a mode with no simulation tick. `station` plays where
the simulation stands still. The stings are seconds long and between 8.6
and 28 pairs a second (14.5's table).

**NAV's tones and `lane`, measured** (2026-12-06, the same twins and the
same tool; `rrsongguest.py` now measures `lane` too). `lane` at SETUP for
20 guest seconds: on the chip **1.88% of the machine, 6,289 cycles a
frame** (31.0 pairs, 4.5 batches a second), on the speaker (host-allowed)
0.73%, 2,352 a frame - `jump`'s class, as its 24.4 nominal pairs a second
against `jump`'s 23.2 said, and like every song but `system` over the 1%
budget on the chip, for a lane's 6 to 9 seconds (18.25.2); parity EQUAL on both
backends over 20 s (91 services). The idle service point, re-measured
with the tones' code in: **0.195%, 638 a frame (FM; 0.199%, 631 on a
second run) and 0.188%, 594 (speaker)**, against 0.18%/591 and
0.17%/559 above - inside the run-to-run spread of a measurement whose
frame rate is 14 to 15 fps, because at SETUP the tones' code costs ONE
compare a service (the cue byte, ~45 cycles: zero, so nothing more) and
`sn_nav` returns at its first compare outside the NAV rows. In a NAV row,
`sn_nav` is **212 cycles at a new simulation tick** (breakpoints on the
call and its return, 40 samples, overlay off and on alike: the
nothing-moved path is two compares), ~2,400 cycles a second at 11.4 Hz,
0.05% of the machine; the cue compare is the same ~45 a service. A tone
when it sounds is an effect's start and its steps: 3 to 12 FM pairs or 1
to 5 speaker tones over its 55-302 ms, a refusal's or a spool's - once a
keypress, never a tick.

### 14.7 kern_mega

In protected mode every sound service is legal (SPEC.md 53.7); in a
real-mode bracket the FM chip works (section 6.3; run on 86Box's mr286 with
a Sound Blaster) and the speaker does not, because `OSAPI_SND_TONE` is not
in the real-mode table.

## 15. The shell (SHL, slot M1), the modes and the black box

`apps/regulus/rrshl.asm`: the title, Skirmish setup, the result, the attract
demo and the save. It draws nothing inside the 3D view but the title's NAME
PLATE (15.9: R3D's dust keeps out of it, `RRSF_DUSTX`) and calls no other
module: it hands R3D a SCENE packet, FLT a scenario, VID a note, and the
spine mode requests.

### 15.1 The modes

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* rows 11 `HOLD`, 12 `STATION` and 13 `PAGES` in slot M4 (STN), with `RRMF_KEYM4` and a `topic` byte a row (19.13, 19.11); the title's slot box, 1-9, D, the two choices and ABANDON RUN (19.7, 19.12); H1 and H4.

| row | `RRMO_*` | TICK stages | FRAME stages | flags | song (14.3) |
|---|---|---|---|---|---|
| 0 | `TITLE` | - | `M1.FRAME`, `W2.DRAW`, `V.PRESENT` | `SPKMUS`, `KEYS` | `title` |
| 1 | `SETUP` | - | the same | `SPKMUS`, `KEYS` | `title` |
| 2 | `FLIGHT` | `W1.TICK` | `W1.FRAME`, `W2.DRAW`, `V.HUD`, `V.PRESENT`, `M1.FRAME` | `KEYS`, `VSET` | `combat`; its result: `victory` / `death` |
| 3 | `RESULT` | - | `M1.FRAME` | `SPKMUS`, `KEYS` | `title` |
| 4 | `DEMO` | `M1.TICK`, `W1.TICK` | as `FLIGHT` | `KEYS`, `VSET` | `combat` |
| 5 | `SYSTEM` | `M2.TICK`, `W1.TICK` | `W1.FRAME`, `M3.FRAME`, `M2.FRAME`, `W2.DRAW`, `V.HUD`, `V.PRESENT`, `M1.FRAME` | `KEYS`, `VSET` | `system`; from `JUMP`: `arrive` first; an enemy present: `combat` (14.3) |
| 6 | `JUMP` | `M2.TICK` | `M3.FRAME`, `M2.FRAME`, `W2.DRAW`, `V.HUD`, `V.PRESENT`, `M1.FRAME` | `KEYS` | `jump` |
| 7 | `MAP` | - | `M3.FRAME` | `SPKMUS`, `KEYS`, `KEYM3` | `system`, not restarted (`combat` mid-fight) |
| 8 | `DOCK` | - | `M3.FRAME` | `SPKMUS`, `KEYS`, `KEYM3` | `station` |
| 9 | `PANEL` | - | `M3.FRAME`, `M2.FRAME`, `W2.DRAW`, `V.PRESENT` | `KEYS`, `KEYM3` | `system`, not restarted (`combat` mid-fight) |

**Occupants.** Rows 0-4 (a Skirmish's) name VID, FLT, R3D, SHL and SND and
leave slots X1, X2, M2 and M3 as they are: a Skirmish never names NAV or
its screens, so it never loads them and never runs a stage of them. Rows
5-9 (a system's) name the same five, NAV in slot M2 and its screens (SCR,
17.21) in slot M3. Every row names every module a flight
needs, so a mode change inside a bracket is at most a copy out of the
cache.

**What stays true in every flying mode** (`FLIGHT`, `DEMO`, `SYSTEM`,
`JUMP`): SHL's FRAME is a stage, so F9 saves, F1..F8 change an option and
say so in the NOTE, and Esc is SHL's; Shift+F10 is the spine's in every
mode (18.17).
Run in `SYSTEM` and `JUMP` on the three machines (17.17). `MAP`, `DOCK` and
`PANEL` tick nothing and have no SHL stage: their keys are the screens'
(`RRMF_KEYM3`), Esc included, and a flight saved on leaving them is the
same flight.

**`SYSTEM`'s order.** NAV ticks BEFORE FLT: its spool's autopilot
substitutes the input word (`RRSV_SETINP`) FLT then flies by. `M2.FRAME` is
after `W1.FRAME` - FLT writes the packet, NAV adds its markers and its flag
(17.9) - and `M3.FRAME` is just before it (the screens' keys and hails go
into the link NAV's frame reads, 17.21) and before `M1.FRAME` (the key
queue: 6.2). In `JUMP` NAV writes
the whole packet. `JUMP` has no `VSET`: it is entered from `SYSTEM` and the
cockpit stands. `PANEL` is the row for a panel that takes the VIEW (17.12):
its owner writes the packet - an object in a sub-window, or nothing - and
there is no HUD stage, so the console stands as it was.

`RRMF_VSET`: entered inside the bracket, the mode set is made afresh
(`rr_video`: VID's `PICK` and `SETUP`), so VID's cockpit art and its caches
start true after a shell screen. The door enters `TITLE` (a return door:
the mode the bracket left, 6.1).

**`V.HUD` runs BEFORE `V.PRESENT`** (it ran after it until the pages of 8.3
and 8.4 stopped waiting): on a mode that flips, the HUD draws the hidden
page R3D just drew, with that page's caches, and the flip shows both - it
never draws the page just left, which on a VGA is still on the glass until
its retrace. On COMPOSE's modes the order changes nothing: the HUD draws
the card outside the view and the present copies the view.

| in | key | goes to |
|---|---|---|
| `TITLE` | Enter / O / Esc / 20 s (728 ticks) with no key | `SETUP` / the OPTIONS page (15.7) / quits / `DEMO` |
| `SETUP` | Up, Down: the row (you, the enemy, the AREA); Left, Right: its choice; Enter / Esc | -, -, `FLIGHT` / `TITLE` |
| `FLIGHT` | Esc / F9 / F1, F2 (a graphics option, 15.7); the fight's result, 55 ticks on and every checkpoint worked out | `SETUP` / the save / - / `RESULT` |
| `RESULT` | Enter or Esc / F9 | `SETUP` / the save |
| `DEMO` | any key; the recording's end, 72 ticks on | `TITLE` |
| `SYSTEM`, `JUMP` | as `FLIGHT` for SHL; NAV's keys are 17.5 | |

**How `SYSTEM` is entered**: from SETUP's area row (KESTREL, or `SYS
<seed>`: 17.19, 18.10), from the title's NEW RUN and CONTINUE (18.17,
18.22), and by the mailbox (`RRMB_MODE` 5; `tools/rrprobe.py ... mode 5`).
(Until Wave N4 the mailbox was the only way in.)

Enter in `SETUP` writes `RRST_SCEN` (the two ships, a seed off the tick
counter, `RRSNF_SET | RRSNF_NEW`, the area: 12.6) and asks for `FLIGHT`: FLT's next tick sets
the fight up. SHL learns the mode from the debug block's `RRDB_MODE` through
`RRC_SDS`, as SND does; a mode it has not seen (or a geometry generation it
has not seen) is a screen drawn whole. In `FLIGHT`, `DEMO`, `SYSTEM` and
`JUMP` it drains the key queue each frame (Esc over F9 over an option's F
key over the first other): a held key's repeats are in it too.

### 15.2 The screens

Drawn straight onto the card round the view, never inside it, opaque.
**Every screen is a PAGE, a table of rows (15.8)**: it opens by blacking
everything round the view but its rows' own rectangles, drawing a
one-pixel frame outside the view and then its rows, each pixel once; and
afterwards a key, the blink or a message draws only the CELLS that changed
(15.8's rule). Text is the kernel's 8x8 glyphs (TABLES' copy, 13.4;
`RRSV_GLYPHS` at INIT until `RR_ABI` 34), scaled whole pixels across and
down (the title 2x2 on 200 lines, 4x3 on Hercules' 348), a cell one ink on
one paper, greyed by a checkerboard (18.22). Mode 0Dh is taken as 1bpp with
one bank: the graphics controller's resting state (8.3) writes the byte to
all four planes, white on black - so a mode 0Dh shell screen is white on
black and a write is a byte for four planes, the latch path's single write
without its port writes; and with `RRGF_FLIP` every byte is written on both
pages. The layout is a table by screen height (`sh_lcga`, `sh_lherc`). On 320 pixels the stat bars are two columns of 17
cells (a 6-cell label, an 11-cell bar) at cells 2 and 21: two cells of
margin either side and between.

The SCENE in `TITLE` and `SETUP`: `RRSF_EXT`, one object 270 hu
(`SH_DIST`) ahead, level 0, yaw by the tick counter (a turn in 512 ticks)
and a fixed tilt of 14/256 turn that shows its back, no backdrop, no lines,
16 dust drifting forward 3 hu a packet. The title shows the selected
slot's class's ship over a planet's limb, kept (15.9: until then the three
ships in turn, 512 ticks each, and no backdrop); `SETUP` the selected row's. Its bars come from
rrsim's presets (`rrsim.inc`'s `fs_pship*`, `fs_eship*`): speed
(`speed_max`, of 3,800), turn (`turn_rate` x 3 >> (`turn_k` + 1), of 26: the scale the duty's bits
<< (5 - `turn_k`) had before 12.5.1, the same bar for every preset),
shield and hull (of 280), guns (the two mounts' `dmg` x 256 / `cool`, of
360; an energy mount's only - `RR_SIMVER` 7's missile, a mount with rounds,
is not counted).

### 15.3 The attract demo

`tests/regulus/fighter-gunship-s7.rrc` rides inside SHL's image (`.RRC`
format 2 since `RR_SIMVER` 8: 17.14). Its start state - both blocks, 512
bytes - goes to `RRST_RSTART` and `RRSNF_LOAD` is set; FLT's next tick
takes it, and from the tick after SHL's `TICK` hands each record's input
to `RRSV_SETINP`, checkpoints skipped (SHL reads no EVENT: the demo has
none). At the stream's end SHL works out the blocks' CRC against the
file's final one and leaves `600Dh` (agrees) or
`BAD0h` in `RRDB_TRACE`. VID's message slot says DEMO - PRESS A KEY (15.5).

### 15.4 The black box

FLT records every tick's input into `RRST_REC` (12.3). For a save the ring
is a SEGMENT: a start state (`RRST_RSTART`), the sim's tick it was taken at
(`RRSR_T0`, always a multiple of 256) and the checkpoint CRCs since
(`RRST_RCK`, appended as FLT's spread checkpoint finishes: index =
(`SC_cktick` - `RRSR_T0`) >> 8). FLT takes the start state at a new fight;
when the ring fills (1,024 records, or 128 checkpoints) it stops recording,
and at the END of the next tick that leaves the sim's tick a multiple of
256 it takes a FRESH segment there (`RRSRF_MID`, `fl_fresh`; 18.25.4): the
last segment is what a save keeps (overall plan 6.2).

F9 (`FLIGHT`, `RESULT`) writes `FLIGHTnn.RRC`, nn the first free 00..99 (a
`RRSV_FREAD` that answers `FERR_NOENT`; the first is found at INIT, at the
door), in the folder the game was started from, in `tools/rrsim.py`'s .RRC
format: the head, the segment's start state, the ring's records cut at
every 256th tick with a checkpoint after each, the final CRC. The final CRC
is the blocks' own (both: 17.7) when every checkpoint is in; in `FLIGHT` a save with one
still being worked out (18 ticks) waits a frame; a FULL ring (whatever the
mode: its recording has stopped while the simulation runs on, so the block
is past its last record), or `RESULT`, writes up to the last checkpoint and
takes its CRC as the final one. The file
is built in SHL's bss (at most ~4.3KB) and written by one `RRSV_FWRITE`
(SPEC.md 53.7: a UI-task write inside the bracket). Inside a real-mode
bracket on kern_mega the write is the spine's to make at the exit (5.2). The
cockpit's message slot (`FLIGHT`) or the result's message line says FLIGHT
SAVED nn, SAVED AT EXIT nn, NOTHING TO SAVE, NO FREE NAME or SAVE FAILED Enn.

Checked: a save mid-fight and one from the result, on the Hercules, CGA and
VGA twins under MartyPC, read off the guest's B: (`tools/os88flush.py`) and
replayed by `rrsim.py play` to the guest's own block CRC; and the ring
FILLING (DBG's input fuzz, 16.3: a new input every tick), a save while it is
full, the fresh segment at the next 256th tick, and a save from that segment,
each replayed by `rrsim.py play` (section 16.4 has the run). On kern_mega
(Bochs), a save from FLIGHT inside a real-mode bracket: SAVED AT EXIT, the
file written by the spine after `OSAPI_FSX_RUN` returned, on C: and on B:,
replayed by `rrsim.py play`.

A segment that starts mid-fight (`RRSRF_MID`) is replayed from
`RRST_RSTART`, not from `new_state`: `rrsim.py ring DUMP` reads the flag and
takes the start state from the dump, as a save does.

### 15.5 The NOTE

`RRSI_NOTE` (SCENE, right after the instrument block): db a serial, db 0,
`RRSI_NOTEN` (20) characters, NUL-padded. While the serial is not zero
VID's message slot shows the text over every message it derives (13.1); a
new serial redraws it. SHL clears it after 110 ticks and at every mode
change.

### 15.6 What it costs

SHL was 6,852 bytes of image and 5,632 of bss when this was written (51% of
M1; the options page and the F keys of 15.7 took 719 and 16); grown since,
it is 11,266 and 7,397 at `RR_ABI` 37 and 12,637 and 9,503 with 15.8's
pages (the row cache 1,632 of the bss), its slot derived (2.1): 22 KB. A shell frame is
SHL's packet (four multiplies), R3D's draw of one ship and VID's present;
the screens are drawn when a page opens (the black round the view is
~16KB of card on CGA, ~30KB a page on Hercules) and otherwise only the
cells that changed (15.8, which has the cycle counter's figures).

### 15.7 The options: the page and the F keys

Clear Skies' convention (SPEC.md 88.13.5, 88.13.10) as far as it applies:
**the F keys are the GRAPHICS options**, one key an option, each a toggle;
the page shows every option with its key beside it; F9 (the save), F10
(the run's SAVE NOW, 18.17) and Shift+F10 (the debugger, the spine's in
every mode) are taken. Sound and music are not
graphics options and have no key.

| key | option (5.3) | values | default |
|---|---|---|---|
| F1 | `RRO_ILACE`: BACKDROP INTERLACE (11.3.1) | OFF, ON | ON on Hercules, OFF on CGA, EGA and VGA |
| F2 | `RRO_DUST`: STAR DUST | 16, 12 | 16 |
| - | `RRO_SOUND`: SOUND | OFF, ON | ON |
| - | `RRO_MUSIC`: MUSIC | OFF, ON | ON |
| F3 | `RRO_NOFACE`: PORTRAITS, COMMS (13.5) - the two portraits and the taunts; OFF, each well is a dark panel, drawn once when the option changes | ON, OFF (0 is ON) | ON |
| F4 | `RRO_FACET`: FAST NEBULA - a nebula's blobs with fewer sides (5.3) | OFF, ON | OFF |
| F5-F8 | free: the next graphics options | | |

**In flight** (`FLIGHT`) an option's F key flips it through `RRSV_OPTSET`
and says where it landed on the cockpit's message line - the NOTE (15.5),
which VID already shows over its own messages for 110 ticks: `INTERLACE
ON`, `INTERLACE OFF`, `STAR DUST 16`, `STAR DUST 12`, `PORTRAITS ON`,
`PORTRAITS OFF`, `FAST NEBULA ON`, `FAST NEBULA OFF`. It takes effect on the
next frame: the spine calls FLT's options verb at this frame's end (5.4),
and R3D erases and lists each box as it was drawn (11.3.1), so no full
redraw is needed and none is made. FLIGHT looks for an option's key only in
a frame that has a key (`or ax, ax` first).
`sh_keys` keeps an option's F key over an arrow's repeat in the frame's
queue (Esc over F9 over an F key over the first other).

**The OPTIONS page** is the title's second page: **O** on the title
(`O OPTIONS  ESC QUITS` says so), drawn round the view like every shell
screen (15.2), with the gunship turning over a planet in the view (the
PLANET area's, interlaced as the option says), so the interlace is seen as
it is set. A line an option - `F1 BACKDROP INTERLACE  < ON  >`, the key,
the label, the value, the selected line black on cyan with its arrows - and
`ARROWS CHANGE  ESC BACK`. Up and Down choose the line, Left, Right or Enter
flip its value, an option's F key flips that option, Esc is the title again
(and the title's 20 s to the demo start over). Laid out by the screen's
height like the setup (`L_C0`, `L_CP`, `L_CHY`): on 320 pixels (CGA, and
VP's mode 0Dh) five lines of 30 cells at rows 140 to 176 - 40 pixels of
margin either side - and the hint at 189; on Hercules the header OPTIONS
above the view (setup's place), the lines 16 rows apart from 238, the hint
at 324. Adding an option is 5.4's list. The table of options (`sh_otab`: the `RRO_*`, its key, its label,
its NOTE's words, its two values) is the one place an option is added.

Measured (a boot on each of `os8088_5150_herc_gla`, `os8088_5150_cga_gla`
and `os8088_xt_vga`, keys typed into the bracket): O to the page, Right
flipped the interlace, Down and Right set 12 particles, Esc, Enter, Enter
to a fight, F1 flipped the interlace again with its NOTE on the glass; Esc
out of the bracket (`REGULUS.CFG` written), the window closed and the game
opened again: the record read back from the file was the one left.

### 15.8 The pages: a table of rows, drawn by what changed (2026-12-07)

**Why.** The owner, of the options screen and the front screens: *"it
seems to update VERY slowly. And it redraws far more than it needs to."*
Measured (15.8.4): an arrow on OPTIONS redrew all six option lines, 174
glyph cells, in 878 ms on the CGA 5150; a cell cost about 24,000 cycles
(5 ms). The next phase adds many more pages (a nine-slot front screen, a
new-run flow, tutorial and story pages, an inventory grid, a station
menu), so the page path was rebuilt as one mechanism they are table rows
of. `apps/regulus/rrshlpg.inc` (included by `rrshl.asm`).

#### 15.8.1 A page

A PAGE is data: `SHPAGE` the address of its SELECTION byte (`sh_nosel`
when it has none), a row each, `SHEND`. A ROW (`SHROW`, `SHR_SIZE` 10
bytes) is one LINE of the screen:

| byte | field | |
|---|---|---|
| 0 `SHR_Y` | L_* | the layout word of its y (15.2's `sh_lcga` / `sh_lherc`); 0FFFFh there: the row is not on this screen (the Hercules-only headers) |
| 1 `SHR_P` | L_* or `SH_NO` | a layout BYTE, a pitch... |
| 2 `SHR_N` | n | ...y + n x the pitch (OPTIONS' lines, SETUP's bar lines) |
| 3 `SHR_K` | `SHK_FN`, `SHK_SEL` | `SHR_T` is a routine; the row is a menu item |
| 4 `SHR_A` | attribute | ink + paper x `SHA_PAP` (+ `SHA_DIM`, greyed 18.22; `SHA_SKIP`, a cell not the line's) |
| 5 `SHR_S` | L_* or `SH_NO` | a layout word: the scale, db across (1, 2 or 4), db down (any); `SH_NO` 1 x 1 |
| 6 `SHR_X` | L_* or `SH_NO` | a layout word: the first cell; `SH_NO` centred on the screen |
| 7 `SHR_I` | item | a menu row's number: the selected one when the page's selection byte equals it |
| 8 `SHR_T` | dw | a NUL-ended string, or (`SHK_FN`) a routine that writes the line |

A routine row is called with BX -> the row, AL and `sh_lat` = its
attribute (`SHA_SEL`, black on cyan, when it is the selected item), DI ->
the line buffer and ES = DS; it appends glyphs with `sh_lstr` (a string),
`sh_lstrn` (CX of them), `sh_lsp` (CX blanks) and, for a menu's value,
`sh_lopen` / `sh_lclose` ("< " and " >" when selected, blanks when not), AL
the attribute of each - so a line may change colour along its length
(CONTINUE greyed beside NEW RUN). It may clobber anything but BP. A line
is at most `SH_LMAX` (64) glyphs, a page at most `SH_NLINE` (12) rows
(`SHEND` fails the build past it), and **no two rows' scanlines overlap**:
two things side by side are one row (SETUP's bar lines: the labels, the
bars' cells `SHA_SKIP` - `sh_bar` draws there - and whose they are).

**Adding a page** is a table and, if a line is not a fixed string, a
routine of a few lines; its mode's code calls `sh_popen` once (SI -> the
page) and `sh_pdraw` after anything that may change what it shows (a key,
a timer's state, a message). SHL's pages: `sh_pg_title`, `sh_pg_opts`,
`sh_pg_setup`, `sh_pg_newrun`, `sh_pg_res`, `sh_pg_rrun`.

#### 15.8.2 The rule

- **A page is drawn ONCE when it opens** (`sh_popen`): every row is
  placed first (`sh_pplace`: its y, first cell, length and scale), then
  everything round the view is blacked BUT those rectangles (`sh_band`:
  full-width bands between rows, the cells either side of a row in its
  band), the view's frame drawn, and every row drawn. Each pixel is written
  once: no fill under text.
- **Afterwards only what changed is drawn** (`sh_pdraw`). Every row's line
  is written again into the buffer (`sh_lrow`) and compared with the row's
  CACHE - its place, scale, characters and attributes as the card shows
  them (`SHC_*`, `sh_cache`): an unchanged line costs two `REPE CMPSB`; a
  changed one draws the cells that differ, a RUN per stretch of one
  attribute (`sh_line`), and a line that moved or shrank blacks the cells
  it left. So a selection that moves draws the two lines whose colours
  changed, a value its changed characters, the blink its ten lit cells,
  and a key that changes nothing draws nothing. SETUP's bars are cached
  apart (`sh_bkey`: length and colour), a bar drawn only when either moved.
- **Two-page modes** (VP's mode 0Dh, a lone Hercules: 8.3, 13.3) get every
  byte on both pages from the one buffer (`sh_wput0`): the pages are equal
  round the view, so one cache serves both and the leader/follower
  question of 13.3 does not arise - nothing round the view is drawn per
  flip.

#### 15.8.3 A run of glyphs (`sh_run`)

AX = the scanline, DX = the first cell, CX glyphs at DS:SI, BL the
attribute, the scale `sh_lsc`. In one pass, opaque:

1. the colours once: 1bpp the glyph byte's (AND X) XOR P (X = ink XOR
   paper, P = paper, each lit or not); CGA a 16-entry nibble table (a
   nibble's four pixels -> a card byte) made when ink or paper change;
2. the glyphs' offsets in TABLES (13.4) once a run (`sh_goff`);
3. each of the 8 glyph rows built ONCE into card bytes - at its own size a
   byte a glyph (CGA: straight through the nibble table, two bytes), twice
   across through a nibble-doubling table (`sh_dbl`), four times (the
   Hercules title's 4 x 3) doubled twice; greyed by the 55h / AAh
   checkerboard by glyph row - and written as many scanlines as the scale
   down, on every page, with `REP MOVSW`;
4. the scanlines walked by ADDITION through the banks (`sh_wset` once a
   run - its one MUL - then `sh_wnext`: + 2000h, or + the stride less the
   banks at the last), the sound polled a scanline (14.2).

On mode 0Dh a shell screen is white on black (15.2): the controller at
rest writes a byte to all four planes, which is the VGA HUD text's
one-write-a-row (13.4, `vp_latch`) without its port writes, so `sh_run`
needs no planar path. Blacking is `REP STOSW` (`sh_fill`), and the frame
and the bars go through `sh_cvt` (two inks and a paper, the CGA's nibbles
doubled by `sh_dbl`).

**Where it lives, and why not shared.** `sh_run` is SHL's alone. SCR draws
its screens through its own path of the same shape (17.21: a line built
as a 1-bit mask, `nv_put` with the row's kind chosen once and the banks
walked by addition, N8), VID and DBG have theirs. A module calls no other
module and the spine's services are a far call each (rule 5); one copy
for all would be a spine service (`RR_ABI` 38) and spine bytes in every
mode, for a routine that is ~550 bytes in SHL. Not done: the next phase's
pages are SHL's, and what they share is this table and these routines.

**SCR's screens, checked against the rule.** The system map's Down redraws
the old row and the new one (`nv_mrow` twice), the selection's info
panel and the marker: 302,786 cycles (63 ms) in one frame on the CGA twin,
then 2,216 a frame idle. The galaxy map's arrows XOR the marker off and on
and redraw the info. The one place left as it was is the VIEWFINDER's hail
choice (17.12): Up and Down redraw the paragraph box (`nv_vpara`, LY_QN
lines) where only two option lines changed colour, because the options are
the last lines of a word-wrapped flow and nothing records where each
landed; the flow would have to keep its lines' places, or the options
become rows of their own, to draw two.

#### 15.8.4 Measured

On MartyPC (`tools/rrshlbench.py MACHINE`: breakpoints round SHL's FRAME
verb, its cycles and the glyph cells `sh_run` put, the step's key typed
into a stopped guest; then the glass outside the view frame by frame),
the 5150 twins `os8088_5150_cga_gla` and `os8088_5150_herc_gla` (a lone
Hercules: two pages) and `os8088_xt_vga` (mode 0Dh: two pages), before
(the commit before this one) and after. Cycles are SHL's whole FRAME for
the frame that drew; ms at 4.77 MHz.

| step | | CGA | Hercules | VGA |
|---|---|---|---|---|
| OPTIONS opens | cells | 197 -> 197 | 204 -> 204 | 197 -> 197 |
|  | cycles | 5,744,249 -> 1,187,475 | 6,453,596 -> 1,854,509 | 4,998,041 -> 1,080,579 |
|  | ms | 1204 -> 249 | 1352 -> 389 | 1047 -> 226 |
|  | glass frames | 57 -> 9 | 41 -> 10 | 52 -> 8 |
| OPTIONS: an arrow (Down) | cells | 174 -> 58 | 174 -> 58 | 174 -> 58 |
|  | cycles | 4,190,489 -> 210,641 | 3,335,970 -> 173,788 | 3,308,595 -> 163,634 |
|  | ms | 878 -> 44.1 | 699 -> 36.4 | 693 -> 34.3 |
|  | glass frames | 18 -> 2 | 12 -> 2 | 16 -> 3 |
| OPTIONS: a value (Right) | cells | 174 -> 1 | 174 -> 1 | 174 -> 1 |
|  | cycles | 4,195,467 -> 74,883 | 3,331,651 -> 75,234 | 3,306,819 -> 74,187 |
|  | ms | 879 -> 15.7 | 698 -> 15.8 | 693 -> 15.5 |
|  | glass frames | 6 -> 1 | 5 -> 1 | 6 -> 1 |
| TITLE opens (Esc from OPTIONS) | cells | 127 -> 126 | 127 -> 126 | 116 -> 126 |
|  | cycles | 4,503,106 -> 1,123,004 | 5,799,699 -> 1,800,765 | 3,723,989 -> 1,019,996 |
|  | ms | 944 -> 235 | 1215 -> 377 | 780 -> 214 |
|  | glass frames | 48 -> 12 | 36 -> 13 | 40 -> 11 |
| TITLE: the blink | cells | 11 -> 10 | 11 -> 10 | 11 -> 10 |
|  | cycles | 281,669 -> 75,909 | 228,397 -> 74,568 | 224,941 -> 75,793 |
|  | ms | 59.0 -> 15.9 | 47.9 -> 15.6 | 47.1 -> 15.9 |
| SETUP opens | cells | 129 -> 141 | 143 -> 179 | 129 -> 141 |
|  | cycles | 4,769,719 -> 1,336,131 | 5,946,127 -> 2,050,928 | 4,157,791 -> 1,201,493 |
|  | ms | 999 -> 280 | 1246 -> 430 | 871 -> 252 |
|  | glass frames | 50 -> 12 | 37 -> 11 | 43 -> 11 |
| SETUP: an arrow (Down) | cells | 95 -> 45 | 95 -> 45 | 95 -> 45 |
|  | cycles | 2,947,491 -> 332,628 | 2,500,964 -> 312,751 | 2,261,120 -> 256,413 |
|  | ms | 618 -> 69.7 | 524 -> 65.5 | 474 -> 53.7 |
|  | glass frames | 23 -> 5 | 19 -> 3 | 23 -> 4 |
| SETUP: a ship (Right) | cells | 95 -> 7 | 95 -> 7 | 95 -> 7 |
|  | cycles | 2,952,345 -> 207,044 | 2,504,881 -> 223,135 | 2,264,648 -> 173,253 |
|  | ms | 619 -> 43.4 | 525 -> 46.8 | 474 -> 36.3 |
|  | glass frames | 14 -> 3 | 12 -> 3 | 12 -> 2 |
| NEW RUN opens | cells | 53 -> 53 | 53 -> 53 | 53 -> 53 |
|  | cycles | 2,291,835 -> 752,068 | 3,564,288 -> 1,448,639 | 2,276,235 -> 741,340 |
|  | ms | 480 -> 158 | 747 -> 304 | 477 -> 155 |
|  | glass frames | 17 -> 5 | 15 -> 6 | 16 -> 5 |
| NEW RUN: a seed digit | cells | 15 -> 4 | 15 -> 4 | 15 -> 4 |
|  | cycles | 369,916 -> 44,191 | 307,277 -> 40,275 | 295,839 -> 42,656 |
|  | ms | 77.5 -> 9.3 | 64.4 -> 8.4 | 62.0 -> 8.9 |
|  | glass frames | 4 -> 2 | 3 -> 1 | 5 -> 1 |
| RESULT opens | cells | 57 -> 77 | 57 -> 77 | 57 -> 77 |
|  | cycles | 2,753,008 -> 886,120 | 4,372,880 -> 1,603,872 | 2,562,247 -> 825,654 |
|  | ms | 577 -> 186 | 916 -> 336 | 537 -> 173 |
|  | glass frames | 21 -> 7 | 22 -> 7 | 18 -> 5 |

"cells" is what was drawn: before, the characters handed to the text
routine; after, the glyphs `sh_run` put, which counts the blank cells a
row's line draws (the bar lines' gaps on Hercules, a message's padding).
"glass frames" is the displayed frames outside the view that changed in
the 90 after the key (CGA 60 Hz, Hercules 50, VGA 70): before, an arrow's
six lines arrived on the glass one after another over 12-18 frames. The
TITLE's transient pixels after (574 on CGA) are its PRESS ENTER blinking
inside the 90 frames; every other step's transient count is 0 after (the
old pages opened with up to 3,920: text drawn over a fill).

A glyph CELL, the putter alone (the run, its writes and its walk; traced
instruction by instruction on OPTIONS' Down, 58 cells after and 174
before):

| | CGA | Hercules (2 pages) | VGA (2 pages) |
|---|---|---|---|
| before, cycles | 23,124 | 18,323 | 18,194 |
| after, cycles | 2,498 | 1,783 | 1,686 |
| after, us at 4.77 MHz | 523 | 374 | 353 |

The cell was 24,000 cycles because each glyph row of each line was built
bit by bit (a loop a pixel, the scale a loop inside it), then put with a
MUL and a sound poll a row and, on CGA, a loop a pixel again; and every
key redrew the page. The project's figure for a kernel glyph cell is
~900 us on the real 5150 (CLAUDE.md); a Regulus cell is now 520 us on CGA and
350-375 us on the two-page modes, both pages written (4.8 and 3.8 ms
before). What is left of a page's cost is the black round the view (~16KB
of card on CGA, twice ~30KB on a lone Hercules) and, for a key, writing and
comparing every row of the page (~70,000 cycles, 15 ms, for OPTIONS' eight).

The glass (outside the view; the ship turns inside it): before, an arrow
on OPTIONS changed the screen over 17-18 CGA frames as the six lines were
redrawn one after another; after, over 3 (the two rows), a value over 1,
with no transient pixel - nothing on the glass is ever neither the old
picture nor the new one - on any adapter. Every page and state is pixel
for pixel the old one on all three adapters (the screenshots compared
round the view, both pages on the two-page modes: the blink's phase and
the Hercules raster's edge pixels at the view aside).

**Bytes** (symbol spans): the mechanism (`rrshlpg.inc`, `sh_run` 543 and
`sh_line` 333 of it) 2,023 bytes of image, the row routines and the six
page tables 836, the stats and bars 396 - against 1,499 of the drawing it
replaces (`sh_screen`, `sh_text`, `sh_ctext`, `sh_clr`, `sh_put`,
`sh_rows`, `sh_orows`, `sh_trun`, `sh_rmline`, the old `sh_stats` and
`sh_bar`), while the pages' own code shrank by 590 (`sh_title` 255 -> 186,
`sh_result` 217 -> 136, ...). SHL 11,266 + 7,397 bss -> 12,637 + 9,503 (the
row cache 1,632 of it): +1,371 image, +2,106 bss; slot M1 19 -> 22 KB
(derived, 2.1). `RR_ABI` unchanged: no module interface moved.

**The row**: `regulusnavkeys` (CGA, VGA) reads SHL's counter `sh_ncell`
round each key - a dw in the bss, zeroed at INIT, `sh_nrun` beside it
counting runs; the word at `sh_ncnt` in the image says where (a counter in
the image broke `regulusmods`: a resident module's image must be the one
INIT found, 7.4): OPTIONS' Down and Up 58 cells, a value 1, an idle page none; SETUP's
Down and Up 45 (two rows of 18 and the nine changed characters of whose
the bars are). Seen red twice: a page redrawn whole per key (197 cells
for every key), and a changed row redrawn whole (29 for a value, 61 for
SETUP's Down).

### 15.9 The front screen, Layout A (as built, 2026-12-07, `RR_ABI` 42)

**Why.** The owner, of the front screen on VGA: *"we can use a color for
the bottom row and view, like CGA does; keep it a bit more visually
interesting"*; of the mock-ups' R2 "LICENCE": *"R2, but vertically center
the Regulus Run text between the view and the text below, and add crowns to
the sides... I like the planet background... The ship stats could go in the
upper corner, or fit into the lower right in the view. Once a demo playback
starts, that is its own thing (no planet/stats in the view)"*; then *"Layout
A looks good, with the renderer change."* Built on CGA, VGA (and an EGA's
colours), a lone Hercules and a Hercules beside a colour card. Every key,
state and question of 19.7.1 works as built in H1; what the box SAYS moved
into the licence card (below).

#### 15.9.1 The page

`sh_pg_title`, fifteen rows (`SH_NLINE` is now 16), a colour MAP page
(15.9.2). Laid out by the screen's height (`sh_lcga`, `sh_lherc`; cells of
8 pixels):

| row | 320 x 200 (CGA, VGA, EGA) | 720 x 348 (Hercules) |
|---|---|---|
| the view's frame | 31..288 x 7..136 | 135..584 x 15..224 |
| REGULUS RUN, 2 x 2 (4 x 3), a CROWN a cell clear each side | y 139..154: **two blank rows above, two below** | y 237..260: 12 above, 11 below |
| the licence card's top, one scanline (`SH_TALL` + 1) | y 157, cells 1..20 | y 272, cells 24..46 |
| the card's four rows and the choices beside rows 0, 1 | y 158 + 8 n, cells 1..38 | y 273 + 11 n, TALL rows of 11 |
| the card's foot, one scanline | y 190 | y 317 |
| the FOOT BAR (`SHK_BAR`: its band its paper) | y 192..199, 40 cells, the screen's width - one blank row under the card (the owner: "1px breathing room") | y 320..327, 64 cells, the bar the screen's width |
| the PLATE's name, black on cyan (inverse) | view y 1, 9 cells at the view's left | view y 4 |
| the plate's six bars, a row each | view y 10 + 8 n | view y 14 + 8 n |

**The licence card** (`sh_f_slot`, `sh_tbox`; `tools/rrtitle.py
licence_lines` is the reference): its left side, the PORTRAIT's cells (3 x
4, 24 x 32 px; Hercules 6 x 4, 48 x 44 - `rrface.py`'s OWN_PILOT, VANCE, his
`neutral` frame, read through rrface's public `frame_pixels`), fifteen cells
of text in colour slots, its right side. The four lines:

| state | line 0 | line 1 | line 2 | line 3 |
|---|---|---|---|---|
| EMPTY | `SLOT 1` | `EMPTY` | `NO PILOT` (greyed) | - |
| SLOT DAMAGED / SAVE NOT READ | `SLOT 7` | `SLOT DAMAGED` / `SAVE NOT READ` | - | - |
| FRESH | `SLOT 2 VANCE` | `NEW PILOT` | `SHIPS 1/8` | coin `0` |
| LIVE | `SLOT 3 VANCE` | `CORSAIR FIGHTER` (the class, its role) | `AT NOMAR  J4` (two blanks while they fit) | coin `35` |
| KILLED / WON / ABANDONED | `SLOT 9 VANCE` | the last class, its role | `RUN: KILLED` / `RUN: REGULUS` / `RUN: ABANDONED` | coin and CROWNS |

With no pilot the portrait's cells are a frame of SHL's glyphs with a `?`.
The choices (`< CONTINUE >`, `QUICK SKIRMISH`, ...) are 19.7.1's.
`rrship.box_lines` (H1's text) is no longer what the guest shows: the rows
hold SHL to `licence_lines` (it lives in rrtitle.py so the inventory's file
was not touched; box_lines may go at the merge).

**The foot bar** (`sh_f_thint`): `1-9 SLOT  D DELETE  O OPTIONS  ESC QUIT`
centred, the keys in their own slot (a `|` toggles in the string), or the
question or a message (19.7.1's words, unchanged) or `GENERATING...`.

**In the view**: the selected slot's ship (a live run's class, else META's
last class, else WREN; `sh_cmdl` by class), turning as before (`sh_scene`);
a PLANET's limb along the view's foot (steel shade 5, a dark steel night
side down and right: `rrtitle.PLANET`, the mock-up's Layout A) with
`RRSF_BDKEEP` - drawn once a page, then kept (11.3.5); and the PLATE: the
class's name and SPD, TRN, SHD, HUL, ARM, HLD, each four cells of two
segments, `rrship.bars` 0..8 (TURN from `turn_rate` AND `turn_k`: the
degrees a second, KITE 8, CORSAIR 4, MASTIFF 2 - not `turn_rate` alone,
which ranked MASTIFF with CORSAIR). `RRSF_DUSTX` keeps the dust out of it.
`tools/rrtitle.py --check` proves, with rrrender's boxes, that the ship's
box - the three models the eight classes fly, every one of the 256 yaws -
never touches the plate's or the planet's (CGA: ship bytes 20..45 x rows
41..87, planet rows 92..128, plate 0..18 x 0..58; Hercules ship rows
67..141, planet 149..208, plate rows 0..64), so no erase reaches them.

A page's rows INSIDE the view are art R3D never erases and COMPOSE never
holds, so: they wait, at EVERY opening of the title, until R3D has drawn
every page with the title's own packet - the frame that published it and
the next (`sh_vredo`, counted to 4) - and the next page to open blacks
them (`sh_pgone`: OPTIONS, SETUP and NEW RUN after the title). Why every
opening and two frames (the owner's report, 2026-12-07: *"after letting a
demo run, there was a flashing line beside WREN in the upper stats box"*):
whatever a page last held there is erased at that page's next draw. The
mode set back from the demo draws one frame of the DEMO's packet into the
title's view (its dust, its crosshair, a station's boxes), and OPTIONS'
frames draw dust where the plate goes; with the plate drawn one frame after
a mode set (and at once from OPTIONS), that erase cut lines out of it on
one page - SPD's P, HUL's U, HLD's dashes - for good, the two pages
alternating. A page drawn with the title's packet holds nothing inside
the plate (its dust keeps out, `RRSF_DUSTX`; the ship and the planet never
reach it, `rrtitle.py --check`), so once both have been the plate is safe.
Back from QUICK SKIRMISH and from a run the title opens the same way.

#### 15.9.2 What the pages gained (rrshlpg.inc, general)

- **A page's FLAGS** (`SHPAGE sel, flags`): `SHPF_MAP` - its attributes' low
  nibble is a COLOUR SLOT 0..15 and each card has a map (`sh_cmcga`,
  `sh_cmherc`, `sh_cmvga`, `sh_cmega`, generated); the frame is slot 8's
  ink. Pages without it are as they were (white on black on mode 0Dh).
- **Mode 0Dh in colour** (`sh_acol`, `sh_pgset`, `sh_wpg`): SHL's own small
  coloured path, not VP's (a module calls no other module, 15.8.3): a run's
  scanline is the glyph's mask, written in up to four PLANE GROUPS through
  the sequencer's map mask - the planes the ink alone has (the mask), the
  paper alone (its complement), both (FFh), neither (00h) - then the
  sequencer at rest. White on black is still one write a byte. No site of
  SHL is patched; the controller is left as VP keeps it.
- **`SHA_RAMP`**: the ink by glyph row out of the map's ramp (the title:
  white, yellow, orange, red; CGA white, cyan, magenta; a Hercules greys
  rows 5-7 by the checkerboard).
- **`SHA_OWN`**: SHL's own GLYPHS (a character under 80h: the bars'
  segments, the coin, the card's edges, NO PILOT's frame) drawn by
  `sh_run` like the kernel's, and TILES (80h up: the crowns, the
  portrait's cells) in each card's own format, a cell at the row's scale
  and height (`sh_tile`; mode 0Dh plane by plane).
- **TALL rows** (`SH_TALL` + n in a scale's down byte): a row n scanlines
  tall at 1 down - a glyph's last row repeated past 8, or its first n rows
  (the card's one-scanline edges; Hercules' rows of 11, so the portrait's 44
  rows are unbroken).
- **`SHK_BAR`**: the row's band - its scanlines either side of its cells -
  is its paper (`sh_fground`), so a bar spans the screen whatever its line.
- CGA's nibble tables, all sixteen, made once a mode set and kept
  (`sh_cgats`): a page in colour changes them run by run.

#### 15.9.3 The colours, by card

| slot | CGA (palette 1) | Hercules | VGA (Regulus-16) | EGA (its own row: violet1 and steel1 would be dark grey 8) |
|---|---|---|---|---|
| frame (8) | cyan | lit | cyan | cyan (light cyan) |
| foot bar's words / keys | black / white on cyan | inverse / plain | grey3 / cyan on violet1 | black / white on violet2 (light magenta) |
| card labels / values / name / node | cyan / white / white / cyan | lit | grey3 / white / cyan / green2 | the same (grey3 -> light grey, green2 -> light green) |
| card's edges | cyan | lit | steel2 | steel2 (light grey) |
| selection, plate name | black on cyan | inverse | black on cyan | black on cyan |
| coin | white | lit | yellow | yellow |
| bars lit, by cell / unlit | cyan / magenta dashes | lit | green2, yellow, orange, red2 / grey1 | light green, yellow, light red, light red / dark grey |

`RRGF_VGA` chooses VGA's or the EGA's row (VP sets it on a VGA alone). An EGA
was not on any emulator here: `title-built/ega-*.png` are the VGA guest's
own pixel values through the EGA's palette (`EGA_INDEX`), the colours an EGA
shows for those bytes, with the EGA map's slots.

#### 15.9.4 The demo, and an option for later

The attract demo is as it was (15.3): `RRMO_DEMO` hands the machine to FLT
and VID draws the full cockpit with DEMO - PRESS A KEY; the title, its
planet and its plate are simply part of the title page's open when it
returns. **An option the owner may take later, in his words:** *"Demo in the
view leaves the player not needing to press a key just to get back to the
menu; record it as an option for later, we may do it or not."* (FLT's frame
drawn into SHL's view geometry instead of the cockpit's: the mock-ups'
`r2-*-A-demo`.)

#### 15.9.5 Measured

MartyPC (`tools/rrshlbench.py MACHINE` with `RRSHLSTEPS=title`: SHL's FRAME
for the frame that drew; `tools/rrtitlebench.py`: R3D and the frame).

| step | | CGA | Hercules (2 pages) | VGA (2 pages) |
|---|---|---|---|---|
| TITLE opens (Esc from OPTIONS) | cells | 268 | 310 | 268 |
| | ms (was, 15.8.4) | **519** (235) | **726** (377) | **691** (214) |
| Down / Up (the two choices) | cells, ms | 36, 45 / 44 | 36, 45 / 46 | 36, 43 / 44 |
| a slot key, empty to empty (1 -> 2) | cells, ms | 1, 26.5 | 1, 30.4 | 1, 28.2 |
| D on an empty slot / the hint back | cells, ms | 30, 57 / 61 | 30, 58 / 62 | 30, 76 / 82 |
| transient pixels on a key | | 0 | 0 | 0 |
| the idle title's frame, as built less the ship alone (11.3.5) | cycles | -1.2k | +6.8k | -0.7k |
| the planet at the open (drawn once on each page) | predicted 15-27 ms | in R3D's first two frames: 84k / 117k / 62k cycles a frame are what keeping it saves after |

**What the new art adds to the open**: 2.2-3.2 times the old page's time.
The page is now 268-310 glyph cells (126 before) and most of them are runs
of one or two cells - each slot of colour, each bar cell, each card edge,
each tile its own run - and a run's fixed cost (its walk, its colours, its
eight glyph rows' set-up: ~4.5k cycles) is what dominates, not the pixels.
VGA pays most: a coloured scanline is up to four plane-group writes. The
title open on VGA also shows 128 transient pixels (a scanline caught
between its plane groups; on a key, none). **Not met**, and the lever is
known: a run of SEVERAL attributes, each glyph row's bytes built for the
whole stretch with each cell's colours and written once (mode 0Dh: four
planes a scanline) - the 15.8.3 putter widened, ~400 bytes, predicted to
bring the open back to ~300 ms. A slot key costs ~27 ms where H1's cost
one cell's 15: every row of the page is written and compared (fifteen now).

**Bytes** (rrbudget, against 951da0474): SHL **+3,490** image (14,015 ->
17,505: the art and tables `rrtitle.inc` 1,650 - the tiles 1,230 (crowns,
portraits: CGA 282, Hercules 410, mode 0Dh 538 with their pointers), SHL's
glyphs 136, maps and ramps 88, bars/roles/models/labels 144, the planets
and plate boxes 52 - the page mechanism's colours, own glyphs, tiles, tall
rows and bars ~840, the title's rows ~1,000) and **+879** bss (9,757 ->
10,636: the row cache's four more rows 548, CGA's sixteen tables 256);
its slot 24 -> 28 KB. R3D **+521 / +521 / +509 / +525** image (R3DH,
R3DC, R3DP, R3DK) and **+73** bss each; slot W2 41 -> 42 KB. The launch
claim 287 -> 292 KB (303 -> 308 with the spine) of the ceiling 454.

The lever above was then built and measured: 15.9.7. The open is now
**417 / 584 / 623 ms** - not the ~300 predicted.

#### 15.9.7 A run of several colours (`sh_mrun`, 2026-12-07)

`sh_line` hands `sh_run` a stretch of changed cells of MORE THAN ONE
attribute with BL = `SHA_SKIP`, each cell's own attribute beside its
character (`sh_la`): `sh_mrun`. A cell may join when `sh_mok` takes it -
the line at 1 across, not `SHA_RAMP` (its ink is the glyph row's), not a
TILE (`sh_tile`'s own format) - up to `[sh_mrmx]` cells (by card, set in
`sh_pmap`: CGA 32, 1bpp 64, mode 0Dh in colour 16 - `sh_mo`'s row of
`SH_MOS` 64 bytes). A cell at a time, its eight glyph rows go STRAIGHT into
card bytes through its own colours (`sh_mcol`, made again only when the
attribute changes from the last cell's): CGA through its nibble table,
1bpp (AND X) XOR P, mode 0Dh a byte for each plane (X and P a plane, 0 or
FFh); greyed cells by the checkerboard as they are read. Then each glyph
row is written once a scanline - `sh_wput`, or on mode 0Dh `sh_wp4`: a
page's four planes one after another, one OUT and one write each. A short
TALL row builds only the glyph rows it shows. The pixels are `sh_run0`'s,
cell for cell. `sh_mo` (512 bytes) is the old `sh_goff`, `sh_mrow`,
`sh_crow`, `sh_bcA` and `sh_bcB`, which are never in use at once.

**A run of ONE attribute stays `sh_run0`'s**, by measurement: with every
stretch through `sh_mrun` the title opened in 386 ms on CGA but OPTIONS'
long lines cost 291 ms (272) and its keys 3-7% more, and mode 0Dh's keys
80 ms (44): a cell of `sh_mrun` costs ~190 cycles more than one of
`sh_run0` (its glyph found and its colours checked a cell, not a run),
which a run's fixed cost repays only when the run is short and its colour
changes. Nor do short runs of one attribute go to it (tried below 8 cells:
no gain on CGA, VGA's foot bar 93 ms against 77).

**Measured** (`tools/rrshlbench.py MACHINE`, `RRSHLSTEPS=title` and the new
`RRSHLSTEPS=pages` - the other pages reached from the front screen as it
is now; base 83d845b12; ms of SHL's FRAME, cells; the glass's worst
transient pixels outside the view):

| step | CGA | Hercules | VGA |
|---|---|---|---|
| TITLE opens (Esc from OPTIONS) | 519.7 -> **417.1** | 726.2 -> **584.3** | 690.0 -> **623.1** |
| TITLE: Down / Up | 44.8 / 44.3 -> 44.4 / 44.9 | 44.8 / 45.3 -> 45.0 / 46.3 | 44.0 / 43.7 -> 44.2 / 43.4 |
| TITLE: a slot key (1 -> 2, 2 -> 1) | 26.5 / 26.9 -> 26.6 / 26.6 | 29.7 / 30.4 -> 30.6 / 29.9 | 28.0 / 28.2 -> 28.2 / 28.5 |
| TITLE: D / the hint back | 57.4 / 61.3 -> 57.5 / 58.1 | 59.5 / 61.2 -> 58.0 / 58.2 | 76.6 / 82.2 -> 76.9 / 81.2 |
| OPTIONS opens | 271.9 -> 273.4 | 427.5 -> 426.0 | 255.3 -> 255.8 |
| OPTIONS: Down / a value | 43.8 / 16.1 -> 43.9 / 16.4 | 37.5 / 16.1 -> 36.6 / 16.3 | 35.4 / 16.5 -> 35.0 / 19.1 |
| NEW RUN opens / a digit | 180.9 / 9.2 -> 181.2 / 9.3 | 338.4 / 8.8 -> 338.5 / 8.8 | 181.8 / 8.7 -> 181.9 / 8.8 |
| SETUP opens / Down / a ship | 296.7 / 66.1 / 45.3 -> 288.4 / 66.0 / 44.9 | 471.2 / 67.5 / 47.5 -> 464.6 / 68.5 / 47.6 | 284.1 / 55.0 / 37.3 -> 275.1 / 55.1 / 36.7 |
| RESULT opens | 193.8 -> 195.5 | 359.0 -> 359.1 | 188.2 -> 187.5 |
| transient px, TITLE opens | 0 -> 0 | 0 -> 0 | 0-128 -> 222-226 |

The title's open is 20% faster on CGA and on a Hercules, 10% on VGA; every
key and every other page as before (within the bench's few-tenths-of-a-ms
scatter; OPTIONS' VGA value 16.5 -> 19.1 is one sample, its Left back
18.9 -> 16.5). The title opens in two frames now (the plate waits, 15.9.1).
The ~300 ms predicted was not reached because the run's fixed cost was not
what dominated: the CGA open, traced instruction by instruction (1.65M
cycles in the frame that drew all but the plate), is `sh_mrun` 19%, the
scanline writes `sh_wput0` 15%, the black round the view `sh_fill` 13% and
`sh_wnext` 7%, `sh_run0` 12% (the title's RAMP row, the choices, the card's
edges), `sh_cgatab` 4%, the rest the rows' building and comparing. What is
left is spread: a scanline's write costs ~600 cycles of which ~300 are
its walk, the sound's poll and the page test, and the fill's per-scanline
calls the same - the next lever, ~150k on CGA, is a fill and a walk with
those hoisted out of the scanline.

**VGA's transient pixels** were not removed. The 128 seen at 15.9.5 are a
matter of where the raster is: four base runs measured 0, 24, 40, 72 and
128 on the same open, and a key that draws through the unchanged
`sh_run0` measured 0 and once 156. With `sh_mrun` the open measures 222-226
(three runs): a scanline of up to 16 cells is between colours while its
four planes are written. Writing a page's four planes one after another
(not plane 0 on both pages, then plane 1...) halved the window on the
displayed page; making a coloured scanline atomic needs the latches or
set/reset, a read and an OUT a byte - not cheap.

**Bytes**: SHL 17,496 -> **18,254** image (+758: `sh_mrun` and `sh_wp4`,
`sh_mcol`, `sh_mok`, the stretch's choice in `sh_line`, the plate's wait)
and 10,636 -> **10,651** bss (+15; `sh_mo` reuses 512 bytes that were
there); its slot M1 **28 -> 29 KB** (rrbudget, derived; 787 bytes spare).
R3D unchanged. `RR_ABI` unchanged.

#### 15.9.6 Rows

`regulus-title` (`tests/regulustitle.py`, new): the page against
`rrtitle.render_page` PIXEL FOR PIXEL - every pixel outside the view's
interior and the plate's - in the guest's own glyphs (read out of TABLES),
on CGA, a lone Hercules and VGA (both pages each) and a Hercules beside a
colour card: a fresh disk, D on an empty slot, the hint back, nine records
put into the spine's image (a LIVE run of each of the eight classes, a
KILLED one) slot by slot, the D question, N, Right (ABANDON RUN), Down.
All exact (17 states, 34 pages on each page mode). Red on purpose: the
EGA's map taken on a VGA (34 of 34 VGA pages), a TALL row's last glyph row
not repeated (every Hercules page; CGA's one-scanline edges too). The
older rows changed with it: `regulus-save-exact` holds `sh_tbox` to
`licence_lines` cell by cell with each cell's slot, the pilot and the
class; `regulus-slots`' box check likewise; `regulusnavkeys`' D and its
next key draw the foot bar's 30 changed cells (15 and 39 before: the bar is
centred and always 40 wide).

**The title reached again (15.9.1, 2026-12-07)**: after the hint back, O
then Esc (back from OPTIONS) and the attract demo left to start then Esc
(back from the demo), both compared like every other state, both pages -
21 states now. Red before the plate's wait, on VGA: 17 failures - OPTIONS'
dust cut 4 pixels out of the plate on both pages, the demo's frame 28 on
one, and the cut stayed through every later state (each key redraws only
what changed). QUICK SKIRMISH there and back (fight, Esc to SETUP, Esc)
was checked once on VGA and the lone Hercules, the plate box exact on both
pages; it is not in the row (a fight is minutes on three machines).

### 15.10 NEW RUN's pages (as built, Wave H5, `RR_ABI` 56)

*Supersedes the seed page of 18.17 and REGULUS-SHIPS-PLAN H-S6 to H-S11's
page list; 19.7.1's NEW RUN's save is amended below.* Enter on the title's
NEW RUN opens **one row-table page, `sh_pg_nr`, of five STEPS** (so a step
changes only the cells that differ, 15.8): **THE EXCHANGE** (the Crown
Exchange, a stub: the coin and the slot's CROWNS, its two lines), **YOUR
SHIP** (the eight classes in CLASS order by Left and Right; a class the
slot's META has not unlocked shows `LOCKED 300 CROWNS` - the price
`rrship.CLASSES`' `unlock`, `rrshp_unlock` - and its Enter says `THE
EXCHANGE UNLOCKS IT` on the foot bar), **YOUR PILOT** (the pilots,
`rrship.BACKGROUNDS`, and one more card that waits for art: NO PILOT's
frame, `NO PILOT YET`, whose Enter says `NO PILOT HERE YET`), **PERKS** (a
stub: `PERK SLOTS 0`) and **THE GALAXY** (the seed). Enter goes on, **Esc
steps back one, Esc on THE EXCHANGE is the title**. It starts on the slot's
last class if unlocked (else WREN) and its last pilot.

**The page** is Layout A's (15.9): the step's heading where the title is
(at its scale, a crown each side; centred, so a shorter heading blacks
the ends the longer one before it left - `sh_line`'s `.ends`, measured
clean on both of a lone Hercules' pages, so the 12-cell padding H5 put on
every heading is gone, Wave H7), FOUR CARD ROWS where the licence card is - each the
portrait's column (`L_TPC`: VANCE's tiles on the pilot step, NO PILOT's
frame for the empty card, blank elsewhere), a blank, then the line: row 0
the step's HEADER (the coin and CROWNS; the class's name and its role, or
LOCKED and the price; the pilot's name and his line; `GALAXY 2A17`), rows
1-3 the entry's first three lines - the FOOT BAR (the step's keys, a
message, or `GENERATING...`) and the PLATE in the view, the chosen class's
name and bars, the class turning behind it. The words are the SHIPS topic's
(19.11), copied at each step out of MODELS' window (`sh_nrprep`, through
`RRSV_TOPIC`, a copy out of the store) in the card's form: narrow 34 on
320-wide cards, wide 57 on Hercules - 6 + 1 + 57 cells is SHL's line buffer
(`SH_LMAX` 64; at 58 the 65th glyph overwrote the first cell's attribute,
which the row's Hercules check found). `rrtext.py` holds every SHIPS entry
to the page: title, two blanks and sub inside the narrow width, at most
three narrow lines. `tools/rrtitle.py`'s `newrun_rows` is the model.

**The seed** is ROLLED off the tick counter as the pages open (SETUP's R
rule, `sh_hexkey`); in **DEBUG mode** (`RRO_DEBUG`, read as the pages open)
it is not rolled - SHL's last seed stays - and 0-F type it on THE GALAXY
(its keys line `0-F SEED  ENTER LAUNCH  ESC BACK`), and a locked class may
be taken. Not built of H-S11: the title's `DEBUG` corner and Shift+F10
turning it on.

**Enter on THE GALAXY** starts the run as before (`GENERATING...`, the
view held under LOADING, `RRSNF_RUN`) flying the chosen class
(`RRSN_PLAYER`). **NEW RUN's save** (19.7.1, the system's first frame) now
writes, before the slot's META is marked (`sh_nrun3`, `rrship.new_run`):
`run_bg` the pilot, `run_credits` the pilot's (500, `rrshp_bgcr`),
`run_intro` 1 (the tutorial due) or 2 once META has shown it, the pilot's
cargo in the class's hold (`rrshp_bghold`: `hold_put`'s cells, FOOD 4 and
EFFECTS 1 for VANCE), and `RRRNF_DEBUG` when a locked class was taken in
debug mode - *moved from 19.6*: the flag marks a run that NEEDS the pass,
not every run begun in debug mode, so the fence's rule is what it guards.
META's `last_class` and `last_bg` follow, as before. The licence card names
the one pilot there is; with a second pilot's art it reads `last_bg`.

**Measured** (`tools/rrshlbench.py`, `RRSHLSTEPS=newrun`, MartyPC, a fresh
slot): the page opened from the title **405 ms CGA, 602 ms Hercules, 605
ms VGA** (one frame drawing; the plan's budget 0.6 s); a step or a choice
**115-165 ms CGA, 132-207 Hercules, 123-243 VGA**; Esc to the title 428 /
598 / 640 ms. Transient pixels outside the view: **0 on CGA and Hercules**
at every step; on VGA (mode 0Dh, plane by plane) 124 at the open, 0-76 at a
step, 178 back to the title - the title's own open's kind (15.9.5).

**Rows**: `regulus-newrun` (every step on three adapters pixel for pixel,
the refusals, the run and its first save), and the NEW RUN paths of
`regulusgen.py`'s rows and `regulusmega` re-pathed: `nr_pages` turns debug
mode on (the seed stays 2A17) and Enters through the four steps.

## 16. The debugger (DBG, slot X1)

`apps/regulus/rrdbg.asm`. **It is a DEBUG package's, not a release
feature** (the owner, 2026-12-07: *"it doesn't have to fit on the release
disk (you can test debug builds off a 720k disk), or in ram"*; `RR_ABI` 49):
the shipped package (`make regulus regulusdisk`) has no DBG part, no
directory row and nothing in slot X1 (1KB, `OP_ZERO`'s least), and
Shift+F10 there is nothing. `make RRDEBUG=1` (the knob: the spine with
`-DRR_DEBUG`, DBG the last module row) builds one that has it -
`make regulusdebug` into a tree of its own, `build/rrdebug/regulus720.img`
and `regulus360.img`; its 3KB more of launch claim comes out of the
ceiling's margin. The rows that load DBG boot that package:
`regulus-run-new-debug` and `regulusmods-debug` (`rrprobe.debug_package`).

In a debug package nothing loads it but **Shift+F10** (any mode, section
6.2; F10 until 18.17) and the host's `RRMB_LOAD` `RRM_DBG`, and Shift+F10
again (or `RRMB_UNLOAD` 5) takes it out. Absent, it costs the frame loop
nothing but the taps' not-taken branches it always cost. It is PIN (7.4):
read into X1 at the first door and resident there, so loading it works in
every bracket and reads no disk.

### 16.1 The overlay

A band of 40 x 7 cells of the kernel's 8x8 glyphs (TABLES' copy, 13.4; until `RR_ABI` 34
`RRSV_GLYPHS` at INIT, legal inside a bracket: SPEC.md 53.7), white on black, opaque, at
the BOTTOM of the screen and centred across it: on CGA it is the whole
console under the view (rows 144..199), on Hercules a 320-pixel band in the
console's lower half (rows 292..347). It is drawn straight onto the card at
`RRT_FRAME_END`, when every stage of the frame is done, never inside the
view, so R3D's and VID's dirty lists are untouched. While it is up VID's HUD
draws nothing (13.3). It is refreshed once a WINDOW - 36 ticks (about a
second) or 64 frames, whichever comes first - and only cells whose
character changed are drawn; in a mode with no HUD (title, setup, result:
SHL draws round the view there) and after a mode or geometry change the
whole band is drawn again. VP's mode 0Dh is taken as 1bpp, one bank: the
graphics controller at rest (8.3) writes the byte to every plane, white on
black, and every cell drawn is drawn on both pages (`RRG_VSEG` and
`RRG_VSEG1`, a segment each: 8.3), so
the band is on the glass whichever page VP shows. Row 0 names the adapter by
its mode: `HERC`, `CGA`, and for mode 0Dh `VGA` (`RRGF_VGA`) or `EGA`.

| row | shows |
|---|---|
| 0 | the adapter and screen (`HERC 720X348`), the sound backend (`FM`, `SPK`), the heap's free KB at the door (`RRI_FREE`), the last `RRE_*` |
| 1 | the mode, the tick counter, frames a second (tenths) and ticks a frame over the window |
| 2, 3 | THE STAGES, in thousands of 4.77 MHz cycles a frame (PIT counts x 4), over the window: `SIM` (every tick of the frame), each FRAME stage by name (`W1F`, `W2D`, `V.P`, `M1F`, `V.H`: slot and verb), `SND` (the service point), `SPN` (the spine, the requests and the WAIT for a rate period: a machine with time to spare shows it here) |
| 4 | the last checkpoint: `CRC` and the tick it is of, the checkpoints so far, the boundary crossings of the last frame, and DBG's own share of the window (`RRI_TDBG`) |
| 5 | the black box (12.3): records used of 1,024, ticks recorded, `T0`, checkpoints in the segment, `F` full and `M` a mid-fight segment |
| 6 | the slots: each occupant's image + bss in KB (`-` empty); X2 is left out (REC is not built, and eight slots do not fit 40 cells) |

### 16.2 What it reads

The debug block through `RRC_SDS` (`RR_DBG_OFF`), the INFO record
(`RRSV_INFO`), STATE's checkpoint and ring words, each loaded slot's header
(`RRH_IMAGE` + `RRH_BSS` through `RRDB_SLOTSEG`), and its own geometry
record. It writes the card's band and nothing another module reads, except
the input word when the host fuzzes (16.3).

### 16.3 Its mailbox commands (`RRMB_DBG0` on)

| n | command | in | out |
|---|---|---|---|
| 16 | `RRMB_DBG_INFO` | - | RES0 = DBG's version word, RES1 = fuzzed ticks still to come |
| 17 | `RRMB_DBG_FUZZ` | ARG0 = a seed, ARG1 = ticks | for the next ARG1 ticks every tick's input is `(lcg >> 8) & 0Fh` - the four steering bits - of the spine's LCG (25173, 13849) from ARG0, given with `RRSV_SETINP` at `RRT_TICK_IN`. It is how the ring is filled on purpose: a new record nearly every tick |

Any other number answers `RRMB_NONE`.

**The totals**, for a host that wants more than one window: DBG's bss starts
at its image's end (`RRH_IMAGE`, through `RRDB_SLOTSEG[X1]`) with dd
counters that only grow - the eight accumulators of row 2 and 3 in their
order (`SIM`, five stages, `SND`, `SPN`), then DBG's own counts, frames and
ticks - summed over every whole window since the load. Two reads of them a
minute apart are that minute measured.

### 16.4 Measured

On the 5150 twins under MartyPC, in flight (a fresh fight, Space held; the
overlay as photographed is in this wave's report): Hercules 12.2 frames a
second with `W2D` 265.7, `V.P` 35.8 and `SIM` 26.2 thousand cycles a frame
and DBG 7% of the machine; CGA 17.5 frames a second, `W2D` 171.0, `V.P`
24.7, DBG 9%. Over a whole heavy fight on the Hercules twin (14.6) DBG took
11.3% of the machine: its taps (about nine a frame at 25 frames a second)
and the once-a-second refresh. The stages it shows exclude all of it.

## 17. The system: navigation, the jump and interception (NAV, slot M2)

**Phase 2's contract** (Wave N0; the plan is
[REGULUS-NAV-PLAN.md](plans/REGULUS-NAV-PLAN.md), whose open questions the
owner answered on 2026-12-06: its section 18). `tools/rrnav.py` is to this
section what `rrsim.py` is to section 12 and `rrrender.py` to section 11:
the functions named below are NORMATIVE, in the 8086's integer arithmetic,
and `python3 tools/rrnav.py --selfcheck` proves what is marked *(checked)*.
Every number the owner may still change is a named constant of that file
(`rrnav.py tunables`: 17.16) and reaches the assembler through `rrnav.py
emit` (`build/rrgen/rrnav.inc`), so a different answer is a constant and
never a redesign.

**What exists** (Wave N1, measured in 17.17): slot M2, the cache
directory, the mode rows, the keys, the return door and the STUB NAV of
17.11. **Wave N2** (17.18): `RR_SIMVER` 8 - the simulation's half of 17.7
(12.8: `W` in the block, no-enemy flight, the local object, the spawn read
from the NAV block, the checkpoint over both blocks), FLT's INIT honouring
`RRDF_RESUME`, and `.RRC` format 2 (17.14). **Wave N3**: R3D's half of
17.9. **Wave N4, with N5's interception** (17.19): THE TICK as one
reference function, `rrnav.nav_tick` - its docstring is the ORDER of the
steps of 17.5 to 17.8 inside a tick, and every other routine of `rrnav.py`
that ticks calls into it (`jump_step` is the jump's step for it and for
`Jump.tick`; `select_z` the selection's for it and `select`) - and the real
NAV equal to it tick for tick: the overlay, the selection, Tab, the spool and
its autopilot, the jump, arrival, abort, interception and escape, the area
built at every drop-out, NAV's packet (`rrnav.nav_packet`), the message
line, SETUP's SYSTEM choice. **Not built**: the map and the dock screens
(N6: the N1 stubs stand), the panel (17.12), NAV's sounds (N6), props and a
second system (N7). Each subsection says which wave builds what it does not.

### 17.1 Units, and the two classes of thing

| unit | what | range |
|---|---|---|
| **su**, the system unit | nominally 100 km | x, y are s16 and use +-16,000 only, so the difference of two positions is an s16; z is an s8 scaled by 32 (`ZSH` 5): +-4,064 su |
| **hu**, the encounter unit | half a metre (section 12's) | the enemy and an area's local object, relative to the player |
| a direction | a unit vector, s2.14, in the WORLD frame | |
| an angular radius | a tangent, 4.12: `rrrender`'s disc radius | |

The two layers never mix: a system position changes only in a jump, and
nothing converts hu to su. The scale is compressed on purpose (a system is
3.2 million km across with bodies too large for it): bearing is true, size
is clamped between a floor and a ceiling (17.3), and it is a first pass the
owner judges by seeing it - every size is a tunable.

**A kind has a CLASS, and there are two** (`rrnav.KIND_CLASS`; the owner:
"station-like and planet-like classes of prop rather than two special
cases"):

| class | kinds today | what it is |
|---|---|---|
| `CL_BODY`, planet-like | SUN 1, PLANET 2, NEBULA 3 | on the SPHERE: a direction and an angular size, derived from the geometry each time it is needed (17.3); a backdrop when it is a disc, else a point of interest only |
| `CL_LOCAL`, station-like | STATION 4, GATE 5, BELT 6, BEACON 7, WRECK 8 | a LOCAL OBJECT in hu when you are there (a position, a range, a bump radius: the simulation's second object), a square from anywhere else |

A later kind is a row of that table and nothing else: a large trading ship
is `CL_LOCAL`, a small asteroid `CL_BODY`. No code tests a kind where a
class will do.

**No point of interest is hard-coded, and open space is not a special
place**: an AREA is built at any position in the system (17.4), with the
bodies where the geometry puts them from there. A position that is a
`CL_LOCAL` POI's has that POI as its local object; any other position -
where an abort or an interception left you - has none. Open space and "at
a POI" differ only in the coordinates.

### 17.2 The system record and a point of interest

`rrnav.system_bytes` is the record, byte for byte. `RRSY_MAX` is 512 bytes
a system (16 POIs, 8 zones, 4 tables is 528: the compiler refuses a record
over 512); KESTREL, the sample, is 368 *(checked)*. Authored and generated
systems are the same record: nothing in the tick can tell them apart. The
current system's record lies at `RRST_SYS` of STATE (12.3), constant while
in the system.

```
head, 16:  db 'RS', db version (1), db POIs (<= 16), db zones (<= 8), db tables (<= 4),
           db the light's POI, db the system's own danger, db its encounter table, db 0,
           dw seed, db the POI whose name is the system's, 3 x db 0
POIs, 16 each (below)
zones, 8 each (17.8)
tables, 16 each: four rows of db weight, faction, ship, AI profile; a table's weights sum to 256
names, 8 each, one a POI, NUL-padded, upper case (13.4's glyphs)
```

A point of interest:

```
+0   dw x, y        su
+4   db z           s8, x 32 su
+5   db kind        17.1
+6   dw radius      su: a body's radius; 0 for a local kind
+8   db ink         a body: material * 8 + shade; a local kind: its MODEL id
                    (0..15 R3D's own, 16..29 a prop: 11.6)
+9   db aux         a planet's night ink, a nebula's template, a model's variant
+10  db faction     0 none
+11  db zone        the zone it lies in (derived by the compiler; 0FFh none)
+12  db action      the interaction it offers (17.10): 0 none
+13  db parent      the POI it orbits, 0FFh none (the map and a generator use it)
+14  db name        the index of its name
+15  db flags       0; reserved: hidden until scanned, mission-marked
```

### 17.3 The sky from any position (normative: `rrnav.body_sky`, `disp_tan`)

For a body at B and the player at P, both su, z already shifted:

```
v      = B - P                              three s16 subtractions
L      = isqrt32(v.x^2 + v.y^2 + v.z^2)     three IMULs summed in 32 bits (3 x 32767^2 < 2^32),
                                            the bit-by-bit root, 16 rounds, floor
if L < L_HERE (4):  the body is HERE - it is not on the sphere
d      = trunc((v << 14) / L)               three 32/16 divides, toward zero: a unit vector
t_true = 0FFFFh if (radius << 12) >> 16 >= L, else trunc((radius << 12) / L)
```

The length is exact, not section 12's `rlen`: a selection cone is a cosine,
and a 4% error in a unit vector is the whole cone. Directions agree with
floating point to 0.005 degrees over every POI seen from every POI and 600
mid-jump points *(checked)*. 2,700 cycles a body (predicted).

**The tangent a body is DRAWN at** (`disp_tan(kind, t_true, near)`; `near`
is true for the one body allowed the close-up ceiling, the destination):

| kind | floor | ceiling, `near` false | ceiling, `near` true |
|---|---|---|---|
| sun | `T_SUN_MIN` 64 | `T_SUN_AREA` 170 | `T_SUN_NEAR` 300 |
| planet | below `T_GLARE` 56 it is a glare point, not a disc | `T_PLANET_AREA` 520 | `T_PLANET_NEAR` 1,024 (14 degrees) |
| nebula | `T_NEB` 520 always: its template | | |

A body is a DISC when it is a sun, a nebula, or a planet at `T_GLARE` or
more; everything else in the system is a point of interest only. **In the
player's frame** a world direction d is `sum d[a] * W[a][c] >> 14` (nine
IMULs; three for z alone, the cosine off the nose: `rrnav.view_z`), W the
simulation's orientation (17.7).

Its tables, emitted by `rrnav.py`: `COS_Q`, a quarter cosine of 257 entries
in s2.14 by 1/1024 turn (`cos10`, `sin10`), and `ATAN_T`, 64 entries, the
arctangent of a 4.12 tangent in 1/1024 turn, ROUNDED UP, indexed by `t >> 6`.

### 17.4 An area, and the nudge (normative: `rrnav.make_area`, `push`)

**12.6's rule is kept**: no two of an area's backdrops can be in the view
together, under any roll - every pair is further apart than twice the
widest view's circumscribed half-angle (`CONE10`, 37.9 degrees rounded up
in 1/1024 turn) plus both angular radii (`rule_angle`: `atan10(t)`; a sun's
is `atan10(2 t)`, its flare).

An AREA INSTANCE is built whenever the player comes to rest: at the
system's start, on arrival, at an interception, at an abort. Its
candidates are the bodies that are discs from here, in this order: the
PINNED body (the destination, when it is a body: it keeps its true
direction, always); the sun; planets, the largest first; nebulae; ties by
index. At most `AREA_ITEMS` (4) are kept. Each candidate is placed in turn:

```
need(i, j) = 2 * CONE10 + a_i + a_j                      1/1024 turn
violated   when  dot14(d_i, d_j) > cos10(need)
if need + NUDGE_MARGIN > 512: the candidate cannot be placed
else, up to NUDGE_PASSES (6) times: find the kept body it violates MOST (the largest
     dot14 - cos10) and push it away from that one:
       c   = dot14(d_k, d_j)
       u   = d_k - (c * d_j >> 14)          (|u| under 512 in the 1-norm: the unit axis
                                             d_j is smallest along, less its part on d_j)
       u   = unit14(u)
       d_k = (cos10(need + NUDGE_MARGIN) * d_j + sin10(need + NUDGE_MARGIN) * u) >> 14
```

A candidate that cannot be placed or does not settle is not kept: it is a
point of interest like any other. Kept bodies are drawn, selected and
marked at their NUDGED directions; everything else at its true one
(`displayed_dirs`). Over KESTREL's 11 arrivals and 600 drop-out points: 611
areas, the rule proved on each in exact arithmetic, the pinned body never
moved, the sun kept 610 times and moved 0, and no turn at any arrival shows
two items at once *(checked)*. Built once an area, in the drop-out's ticks:
45,000 cycles mean, 84,000 worst (predicted).

**The swap is out of sight - by not swapping the destination** (Wave N6,
the owner: "fake it is fine here ... keeping the box, and the background
art, in place - and just actually ending up at the new place"). A jump
shows the DESTINATION where the area it left showed it - its kept item's
(nudged) direction when it was one, its true one otherwise
(`rrnav.jump_dir`) - and every other POI at its true one; the drop-out
draws it there too, and the area built at the drop-out PINS it at that
direction (`make_area`'s `pin_d`; `drop_pin`: here when it is a body, else
the destination when it is one - an abort or an interception keep it as
well). The place you end up is the real one; the picture never hops. The
rule still puts every other kept body more than a view away from the
pinned one. W is NOT re-based at a departure any more (17.8).

**The local object** (a `CL_LOCAL` POI you are at) is not on the sphere: it
is in hu, turned and moved by the tick as the enemy is. With no enemy it
is the primary object and one sphere backdrop may share the view. With an
enemy it is drawn only inside `LOCAL_DRAW_HU` (12 km) and no larger than
the fight band's size, and the arbiter of the overall plan's section 8
applies between it and the sphere backdrop (the one nearer the nose is
drawn, with hysteresis). On arrival it is dead ahead, `ARRIVE_HU` (3 km)
out. Wave N2 built it in FLT (12.8): its state, its motion, the bump, the
fence, and FRAME's object 1 and arbiter (`rrsim.frame_objects`); `SYSTEM`'s
set-up puts a station there. Writing the area's own local object at an
arrival (its POI's kind and model, `here`) is NAV's, N4; the x1.25 dock
scale and `RRSOL_BIG` are N3's.

### 17.5 The keys - the whole map

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* P, I, H, Tab in the view screens, and the front screen's 1-9, D, Y and arrows, with every conflict resolved, are 19.12.

Nothing that existed before Phase 2 moved. **Held keys** go to the input
word (12.1), sampled once a frame from the key map; they are simulation
and are in a recording. **Typed keys** come from the BIOS ring through the
key queue (6.2); they change no simulation state and are in no recording.

| key | held or typed | does | whose |
|---|---|---|---|
| Down, Up arrows | held, bits 0, 1 | pitch up, down | FLT |
| Left, Right arrows | held, bits 2, 3 | yaw | FLT |
| Q, E | held, bits 4, 5 | roll | FLT |
| A, Z | held, bits 6, 7 | thrust up, down; a hold stops at 0, a new press goes on into reverse or forward (12.9) | FLT |
| Space | held, bit 8 | the primary mount | FLT |
| Ctrl, X | held, bit 9 | the alt mount | FLT |
| Tab | held, bit 10 | next target; with no enemy in contact and the overlay on, the next POI (17.6) | FLT; NAV |
| F | held, bit 11 | a flare | FLT |
| **N** | held, bit 12 | Subspace Navigation on and off | NAV's tick, on the press |
| **J** | held, bit 13 | engage the drive; in a jump, abort | NAV's tick, on the press |
| **Enter** | held, bit 14 | the interaction on offer (the overlay off: 17.10) | NAV's tick, on the press |
| **M** | typed | the system map (out of contact; NAV OFFLINE in it), and back; on the map **J** or **Enter** engages its choice (17.12.1) | SCR (17.21) |
| **S** | typed | SCAN (17.12.2, the owner's S rule): a COMPACT scan up by itself (a POI's) - the FULL scan in the VIEWFINDER over it; in contact with none up - the enemy's COMPACT scan (the right block), and the next S its FULL scan; out of contact with none up - the selection's FULL scan; in the viewfinder: closes it, and a compact scan that stood under it is the panel again | NAV |
| **C** | typed | answer the raised hail; with none, hail here's station - the panel (17.12); a hail's console form or the viewfinder: closes it | NAV |
| Up, Down, PgUp, PgDn (Left, Right) | typed | in the map: move the choice; in a viewfinder panel: page the text - or, with options, Up and Down move the choice and **Enter** takes it | NAV, only where no tick runs |
| Esc | typed | in a fight or a system: back to SETUP - a RUN's system saves the run and goes to the TITLE (18.22); in the map, a docked screen or a panel: closes it first (a console form's Esc is NAV's: `RRSP_HOLD` keeps it from SHL) | SHL; NAV where the queue is its own |
| F1, F2 (F3..F8 free) | typed | a graphics option (15.7) | SHL |
| F9 | typed | save the flight | SHL |
| F10 | typed | a run's SAVE NOW (18.22): queued by the spine, taken in a run's `SYSTEM` and `JUMP` | SHL |
| Shift+F10 | typed | the debugger, in every mode (18.17) | the spine |
| O | typed, title | the options page | SHL |
| N | typed, title | the NEW RUN page (18.17) | SHL |

**Collisions, checked.** Scancodes in `rr_keys`: 50h 48h 4Bh 4Dh 10h 12h
1Eh 2Ch 39h 1Dh 2Dh 0Fh 21h 31h 24h 1Ch - sixteen entries, all different.
N, J, M, S and C are no flight key (the letters taken are Q, E, A, Z, X,
F). Enter is held as bit 14 AND typed as the menus' key: it starts a
flight from SETUP and is usually still down when the flight begins, so
**NAV's tick starts with all three of its bits "held"** and a key that was
down at the load is not a press (`nav_init`; Tab's bit is held with them:
NAV keeps the edges of bits 10, 12, 13 and 14 in the block's `keys`). The arrows
are held (flight) and typed (the map, a panel) - never both at once, since
the modes where they are typed tick nothing. Bit 15 is free.

### 17.6 The overlay and the selection (normative: `rrnav.select`, `markers`)

**Selection is simulation**: aiming decides where a jump goes, so it runs
in the tick on integer state and replays.

- Each tick with the overlay on, NAV refreshes the cosine off the nose
  (`view_z`) of 3 POIs, round robin (the block's `sweep` and `zs`), so each
  is fresh within 6 ticks of 16 POIs.
- With no selection: the POI nearest the nose (the largest cosine, ties by
  the lower index) is selected when it is inside `COS_PICK` (10 degrees).
- The selection is kept while it is inside `COS_KEEP` (14 degrees), unless
  another POI is inside `COS_STEAL` (5 degrees) and nearer the nose; outside
  the keep cone, a POI inside the pick cone takes it; otherwise it STAYS -
  **it is latched**: looking away keeps it, and J turns the ship onto it.
  Sweeping the nose across two POIs 12 degrees apart changes the selection
  once, and once on the way back *(checked)*.
- Tab (bit 10, with the overlay on and no enemy in contact) steps to the
  next POI in the record's order that has a direction (`tab_skip`) and
  LATCHES it (Wave N4): `NVF_TAB`, and `tbest` = the POI nearest the nose at
  that moment. While the latch holds the rule above does not run; it ends
  when the nearest POI inside the pick cone is another than `tbest` - you
  aimed at something else. (Without it Tab could never take a selection
  away from a POI the nose is on, and a twin would steal straight back.)
- The cosines refreshed are the DISPLAYED directions; every POI's at once on
  the tick the overlay comes into effect (N, a contact ended, an area
  built); a POI that is HERE has `zs` = 8000h and is never selected.
- N is refused in words (`NAV OFFLINE`) while an enemy is in contact, and
  the overlay goes off when one arrives: a fight draws no squares.
- **OUT OF SUBSPACE THE OVERLAY GOES OFF** (the owner, 2026-12-06: *"when
  coming out of subspace, turn subspace nav mode off"*; `RR_SIMVER` 12):
  every drop-out - the arrival, an interception and a J abort, all three
  through `nav_tick`'s `drop` (`nv_dropout` in the asm) - clears
  `NVF_OVERLAY`. The SELECTION stays latched (the destination arrived at is
  HERE and never selectable, so it is the POI selected next that the
  overlay shows when N brings it back). With the overlay off nothing draws
  a square and there is no POI console form (17.12; the cockpit's message
  line still names the selection), and the scanner's dot is the contact
  rule's (13.3): the local object's at a station, else the selection's
  direction. It is a flag in the NAV block, so the recordings moved
  (17.14); `rrnav.py selfcheck` asserts it at every arrival leg and at an
  abort, and `regulusnavkeys` on the guest after an arrival and an
  interception.

**The squares** (the marker list, 17.9), `MAX_MARK` (6) at most: the
SELECTION first, then **the POIs nearest the crosshair** - by cosine off
the nose, ahead of the player only - until six are marked. A POI in view is
a square `MARK_HALF` (4) rows in half-height, 9 pixels high, drawn round a
kept body's disc when that is larger; the selection is a doubled square
`SEL_HALF` (6), 13 high; a selection out of view is an EDGE mark pinned to
the view's border. **Six at a time reach every POI** (the owner's
condition): with the nose turned onto any POI that POI is first in the
list, so it has a square, and the selection rule takes it - or, where
another POI lies in the same direction to within the steal cone (a station
against its own planet, seen from across the system), that twin does and
Tab steps between them. Proved at every arrival of KESTREL on the three
adapters: 348 views, a square every time, the selection direct 3,411 times
and by a twin and Tab 267; up to 7 POIs are in one view, so the cap does
bite *(checked: `rrnav.py reach`)*. Proved LIVE on the guest too (17.19):
the nose put on each of KESTREL's ten POIs from HIGHDOCK, the selection that
POI every time and its square in NAV's packet. A POI over 51 degrees off the
nose (`FA_ZMIN`) is no candidate unless it is the selection: no square can
be in a view there, and dropping them changes no list (25,245 views, Wave
N4) while sparing the frame their projections.

**What is shown for the POI under the crosshair** (the selection): the
cockpit's 20-cell message line, below every combat message - its name,
kind, range in thousands of km and one or two marks of danger on the way -
and, with the overlay on, the panel's CONSOLE form with its info (17.12).
With no enemy and no local object (13.3's contact rule) the scanner's dot points at the selection - in a jump at
the destination (N6, built: NAV writes the instrument block's POS, the
direction in the player's frame, with RANGE 16384, which VID scales by;
the range FIELD stays the target's - its kilometres cannot say thousands
of km - and the message line's range is the selection's), and in a jump
the message line's range COUNTS DOWN (made again every 9 ticks, written
when it reads otherwise). **Built in N4** (the
cockpit's note, REGULUS-SPEC 15.5, with NAV's own serials 80h..FFh - SHL's
are 1..7Fh and SHL expires only its own): a refusal or `INTERCEPTED` for 3
s, else `ENTER:<prompt> <name>` while an interaction is on offer, else the
selection's line (`rrnav.sel_text`: name, the kind in three letters, the
range in thousands of km, `!` or `!!` for the danger of the zone the POI
lies in), else nothing; rewritten only when what it says changes, and
said again when another mode's entry cleared the line. Nothing is written inside the 3D view; the marker
record keeps a byte for a tag.

**Refusals**, each a tone (SND's, by a cue: 14.3) and a 20-cell note: `NO DESTINATION` (nothing
selected), `DRIVE JAMMED` (an enemy inside `ESCAPE_HU`, or a hit on you in
the last `JAM_T` ticks), `DRIVE CHARGING` (`CHARGE_T` ticks after any
drop-out), `ALREADY THERE`, `NAV OFFLINE`.

### 17.7 State: the NAV block, the run, and what `RR_SIMVER` 8 changes

**The NAV block** is NAV's simulation state: `RRNV_MAX` 128 bytes at
`RRST_NAV` (384) of STATE, inside the 512 bytes the simulation has. Its
layout is written once, in `rrnav.py` (`NAV_BLOCK`; `rrnav.py block` prints
it, `emit` gives the assembler `NVB_*`): 118 bytes today.

| offset | field | |
|---|---|---|
| 0 | db mode | `NM_AREA` 0 (flying in an area), `NM_SPOOL` 1, `NM_JUMP` 2, `NM_DROP` 3 |
| 1 | db flags | `NVF_OVERLAY` 1, `NVF_CONTACT` 2 (an enemy in contact), `NVF_OFFER` 4 (an interaction on offer), `NVF_LONG` 8 (the long spool), `NVF_START` 16 (the flight's first tick: the nose turned onto here's parent), `NVF_TAB` 32 (Tab's latch, 17.6), `NVF_FUEL` 64 (F1: the tanks count - a run's flight), `NVF_STRAND` 128 (F1: the run is STRANDED, 18.20.1) |
| 2 | db keys | last tick's bits 10, 12-14 (the word's high byte & 74h) |
| 3, 4, 5 | db sel, here, dest | POIs; 0FFh none (`here`: open space) |
| 6, 7 | db sweep, grace | the round robin's next POI; decision points still to skip |
| 8 | dw timer | the spool's or the drop-out's ticks left |
| 10, 11 | db charge, jam | ticks until the drive may be engaged; ticks since a hit, counting down |
| 12, 18, 24 | 3 x dw each: P, P0, Ps | where we are; the jump's start; its stop point (su) |
| 30, 32 | dw jt, jn | ticks into the jump, of this many |
| 34 | db nitem, db tbest | the AREA INSTANCE: items kept; the POI nearest the nose when Tab latched the selection (N4; FFh none) |
| 36 | 4 x 10 | an item: db POI, db kind, dw tangent, 3 x dw its (nudged) direction |
| 76 | 11 | a pending SPAWN for FLT: db 1, db ship, db profile, db faction, 3 x dw hu, db pilot (`RR_SIMVER` 24, 12.8.1; 10 bytes before) |
| 87 | 16 x dw | `zs`: each POI's cosine off the nose, as last refreshed (86 before `RR_SIMVER` 24; `lane`, `llen` follow it, 119 and 120) |
| 121 | 7 db | (`RR_SIMVER` 35, F1: 17.8.1) `jfuel`, `sfuel` - the two TANKS; `jcap`, `scap` - their capacities; `scost`, `s0` - the jump under way's subspace cost and the tank at its J; `hnode` - the run's home node. The block is 128 bytes |

**What joined the simulation block at `RR_SIMVER` 8** (Wave N2, built:
12.8 is the table and the rules):

- **`W`, the orientation** (`WX`, `WY`, `WZ`, 18 bytes at 104): it was
  FLT's scratch, re-squared by every fourth FRAME. Where the nose points
  now decides a jump, so it is in the block, turned by the tick and
  re-squared by it - its reortho alternates with the enemy's in blocks of
  16 cycles (12.8), so no tick pays for both.
- the ENEMY-PRESENT flag (`flags` bit 1, `SF_ENEMY`) and the SYSTEM-flight
  flag (bit 2, `SF_SYS`); the LOCAL OBJECT (db kind, db model, 3 x p24
  position in hu - a p24 as the enemy's, so a slow approach moves it - dw
  bump radius, dw its range this tick: 15 bytes at 122; "14 with its
  flags" was the estimate);
- the block stays under `RRST_NAV`: `rrsim.py emit` asserts `FSIM_SIZE <=
  384` and FLT's assembly that the NAV block fits: 320 bytes.

**The checkpoint CRC** covers the simulation block and then the NAV block
as one run of bytes: `STATE[0 .. FSIM_SIZE)` followed by `STATE[RRST_NAV ..
RRST_NAV + NVB_SIZE)`. **The start state** of a segment is the whole 512
bytes at `RRST_RSTART`, as it always had room for. Derived and outside
every CRC, rebuilt from the two blocks and the record after any load: each
POI's displayed direction and whatever else NAV caches, in `RRST_NPRIV`.

**The spawn record** (offset 76, 10 bytes) is read by FLT's tick: a
pending one (byte 0 = 1) at the start of a tick sets the enemy up and its
first byte is cleared (12.8); a Skirmish's set-up writes its own and
takes it at once, so there is one path for an enemy. A Skirmish zeroes the
rest of the NAV block (no NAV runs there); a SYSTEM flight's set-up leaves
it as NAV has it.

**RUN and the simulation.** The simulation block is one encounter's: it is
set up afresh at a fight or an arrival. The NAV block and the system
record are the RUN's "where am I": by nature they outlive an encounter.
Phase 2 keeps no run - `SYSTEM` starts at the first `CL_LOCAL` POI every
time and quitting loses the place; `RRST_RUN` (12.3) is reserved for the
block Phase 3 gives a file.

**Who ticks**, and so who records (exactly one module appends a tick's
record: FLT's `fl_rec`):

| mode | TICK stages | records |
|---|---|---|
| `FLIGHT`, `DEMO` | `W1.TICK` | FLT |
| `SYSTEM` | `M2.TICK`, `W1.TICK` | FLT |
| `JUMP` | `M2.TICK`, `W1.TICK` (Wave N4) | FLT |
| `MAP`, `DOCK`, `PANEL` | none | nobody: the simulation stands still |

**Wave N4 changed `JUMP`'s row, and dropped `rrring.inc`.** A mode request
(`RRSV_MODEREQ`) is carried out BETWEEN FRAMES, and a frame runs one to
four ticks: had who-ticks followed the row, the ticks left in a frame after
NAV's mode byte changed would run the old row's stages - FLT ticking into a
jump, or not ticking after an arrival - by how many ticks the frame
happened to have, which no recording can replay. So FLT ticks in every
flying row, NAV before it, and what a tick DOES follows the NAV block's
mode byte, never the row: in a jump or a drop-out NAV hands FLT a word
holding only its own bits (`IN_KEEP`: Tab, N, J, Enter - FLT masks them),
so FLT turns, fires and thrusts nothing, and records as it always did - one
recorder, its checkpoints every 256 ticks of FLT's own counter, and no
second ring to keep in step. The row is presentation: NAV asks for `JUMP`
at the departure and `SYSTEM` at a drop-out, and a frame of either row
draws from the block whatever its mode byte says. At a departure NAV
leaves the encounter behind (`rrnav.depart`: the enemy despawned as
`rrsim.despawn`, the local object cleared), so nothing of the place it left
flies on in hu.

**The word FLT flies by** is nav_tick's step 9: the autopilot's bits for
0-3 in a spool, `IN_KEEP` in a jump or a drop-out, else the word as it
came (`RRSV_SETINP`; a substituted word stays the spine's `rr_inp` for the
rest of the frame's ticks, `rrnav.spine_step`). Every bit a tick reads
survives its own substitution, so nav_tick handed the word it handed out
gives that word back and the same state *(checked: 6,000 ticks)* - which
is what makes a recording of FLT's words replay through the pair.

`rrnav.system_tick` is a row's tick on the host (nav_tick, then
`rrsim.tick` with the word out); `rrsim.py` is not changed by it.

### 17.8 The jump and interception (normative: `rrnav.nav_tick`, `stop_point`, `jump_pos`, `jump_step`, `zone_of`, `intercept_spawn`)

**No steering: a jump is point to point, not live flying** (the owner).
The view is locked on the line; J aborts.

**The spool.** J with a selection, the drive charged and not jammed starts
it: `JT_SPOOL` (36 ticks, one second); `ESCAPE_SPOOL` (109, three seconds)
with an enemy in contact beyond `ESCAPE_HU` (2.5 km), and then a hit on
shields or hull restarts it. NAV ticks before FLT and substitutes the input
word (`RRSV_SETINP`) with the pitch and yaw bits that turn the nose toward
the selection (`rrnav.autopilot`), so the turn is FLT's own, by its own
rule and rate; a target far astern takes longer and the spool waits. Any
direction is reached *(checked)*. When the selection is inside the turn's
last step the jump begins - with NO re-base of `W` (Wave N6: the nose stays
where the autopilot left it, within that step of the line, so nothing on
the glass jumps at the departure; a CL_LOCAL destination's local object is
placed at the arrival ARRIVE_HU along the LINE in the player's frame, where
the jump showed it, `rrnav.local_object`).
As built (N4, `rrnav.ap_bits`, `rebase`): the line is `unit14(Ps - P0)`,
P0 and Ps worked out at the J; "inside the turn's last step" is |x| and
|y| in the player's frame within `z >> turn_k` of the ship (its largest
step, so a step cannot jump the window); the spool ends at its timer's 0
AND on the line. `rebase` (now the flight's first tick's alone, onto here's
parent) is `r = unit14(up x d)`, `u = d x r`: a RIGHT-handed basis, the
simulation's. Until Wave N6 it was `d x up` and `r x d` - LEFT-handed: the
view was mirrored left for right after it, and FLT's re-square of `W`
(12.8), which builds a right-handed one, flipped the nose's world z a few
dozen ticks later - in a jump, a hop of 100 to 220 pixels of the
destination on the glass (17.20).
J during a spool gives it up (no refusal); in contact, the enemy inside
`ESCAPE_HU` gives it up with `DRIVE JAMMED`.

**The nose in a map-engaged spool** (measured 2026-12-06, the owner's
report that a jump engaged from the map "snaps the nose"). The map's J
(`RRSL_MJUMP`) starts the SAME spool on the next SYSTEM tick, and the
autopilot turns by FLT's rule at the ship's own `turn_rate`: on the
emulated 5150 with CGA, a map J to a POI 127 degrees off the nose spooled
85 ticks and its largest step was **3.60 degrees a tick, 6.4 a frame**; a
cockpit J from the same kind of heading, 3.58 a tick and 7.6 a frame. The
host model (`rrnav.nav_tick`, every KESTREL POI from four headings, fighter
and gunship) never exceeds one tick's `turn_rate` either. No snap was
reproduced; what was seen is that the turn shows only as dust and the
scanner's dot - the overlay is off on the way back from the map, so the
destination's marker first appears at the departure, and that reads as
the nose arriving all at once. **The cap is already the ship's
`turn_rate`** (a separate autopilot cap would be a tunable in
`rrnav.py`, not added), and **no maximum time is needed**: the turn
converges (any direction is reached, *checked*). Proposed, not built:
the selection's marker shown through a SPOOL whatever the overlay.

**The line.**

```
v    = B - P0;  L = isqrt32(|v|^2)
run  = L                                         to a CL_LOCAL POI
     = max(L - (trunc((radius << 12) / ceil) + 1), 0)   to a body: short of it, where its
                                                 disc is at the ceiling (sun 300, planet 1,024,
                                                 nebula 4,096)
Ps   = P0 + trunc(v * run / max(L, 1))           the stop point
n    = clamp(JT_MIN + (run >> JT_SH), JT_MIN, JT_MAX)    146 .. 364 ticks: 4 s .. 10 s
at tick t = 1 .. n:
f    = EASE[min((t << 8) / n, 256)]              a 257-entry smootherstep, 0 .. 65,535
P    = P0 + (((Ps - P0) * (f >> 1)) >> 15)       and exactly Ps at t = n
```

Progress is monotone and the last tick lands on the stop point *(checked)*.
A body in the forward half is never receding, so nothing in view during a
jump shrinks *(checked over every pair of POIs)*. During a jump one body's
sky (17.3) is recomputed a tick, round robin, the destination on alternate
ticks. J again ABORTS: the jump ends where it is, in open space.

**Zones.** Up to 8, tested in order, the first match wins, on x and y only;
a position in none takes the system's own danger and table. Eight bytes,
the first `shape | table << 4`:

| shape | record | holds P when |
|---|---|---|
| 0 disc | dw cx, cy, r; db danger | abs(dx) <= r and abs(dy) <= r and dx^2 + dy^2 <= r^2 |
| 1 ring round a POI | db poi; dw r0, r1; db danger; db 0 | r0 <= isqrt32(dx^2 + dy^2) <= r1 |
| 2 lane between two POIs | db a, b; db 0; dw half width; db danger; db 0 | with `ll` = max(isqrt32(\|b - a\|^2), 1): 0 <= floor((p - a) . (b - a) / ll) <= ll and floor(abs((p - a) x (b - a)) / ll) <= half width |

**The rolls.** A decision point is every `SEG_TICKS` (64) ticks of a jump,
never in its last `DROP_LOCK` (32). At one: if `grace` is not zero it is
decremented and nothing happens; else the zone at P, then ONE draw of the
simulation's generator (`seed = seed * 25173 + 13849`; the draw is `seed >>
8`) - an interception when the draw is below the zone's danger; then one
draw picks the table's row by cumulative weight, and one places the ship:

```
x = (((r3 >> 4) & 15) - 8) * 800;   y = ((r3 & 15) - 8) * 500;   z = ENEMY_HU - (abs(x) >> 2) - (abs(y) >> 2)
```

in the player's frame, hu: about 10 km out, inside 20 degrees of the nose,
inside `FENCE`. The same seed gives the same decisions, draws and result,
and the odds a route shows are its zones' own *(checked over 1,500 seeds a
route)*. After an interception or an abort the next `SEG_GRACE` (2)
decision points are skipped; an arrival skips none (`RR_SIMVER` 14: until
then every drop-out set it, so every jump after the first lost its first
two decisions - 4 interceptions measured in 44 jumps where the zones give
about 13).

**The drop-out** - arrival, abort or interception - is `JT_DROP` (18)
ticks: the area is built at P (17.4), the nose stays where it is, and at an
interception NAV writes the spawn into its block for FLT's next tick. At a
body the area pins it; at a `CL_LOCAL` POI the object is `ARRIVE_HU`
ahead. Afterwards the selection is still latched, and a jump to it is a new
jump from here: its time is the remaining distance's.

**Escape.** With the enemy beyond `ESCAPE_HU` the drive spools (the long
spool); inside it, or within `JAM_T` of a hit, `DRIVE JAMMED`. Section 12's
contact-lost rule still ends an encounter on its own. The numbers are
tunables on purpose: ships and AI will be tuned so that escape is possible
in some situations and not in others.

### 17.8.1 Fuel: the tanks, a jump's cost and its refusal (the fuel wave F1, `RR_SIMVER` 35, `RR_ABI` 77; normative: `rrnav.fuel_set`, `sub_engage`, `sub_spend`, `sub_dry`, `fuel_inst`)

The owner's design (the weapons plan 12.2): TWO fuels in two tanks, no hold
space and no mass ("weight is cargo only"). JUMP fuel is spent by lanes
(18.20.1); SUBSPACE fuel by the distance flown in subspace inside a
system. **Every number is `rrship.FUEL`'s, one table, the owner's to tune**:
`lane` 10, the tanks by class `jtank` (WREN 30, KITE 30, CORSAIR 40, MASTIFF
40, PILGRIM 60, ATLAS 80, LANTERN 50, MAGPIE 50) and `stank` (40, 30, 40,
40, 60, 80, 60, 50), `jcrown` 10 a CROWNS level and `jlevels` 4 (the
capacity is `rrship.jtank_of(class, level)` / `stank_of`; level 0 until
the meta-store), `sub_sh` 11 and `sub_add` 1 (a jump's cost), `price_j` 5
and `price_s` 2 CR, the stocking odds `jstock` (224, 224, 176, 176, 128,
128, 80, 80 by tier).

**The tanks are NAV's state** (17.7: the block's bytes 121-127, in the CRC
and every start state). In a RUN's flight (`RRSNF_RUN`, the block's 'RN')
`nv_reinit`'s `nv_tanks` sets `NVF_FUEL`, the capacities by class
(`nv_ftank`), the home node, and the fuel the SHIP RECORD's (`RRSH_JFUEL`
19, `RRSH_SFUEL` 38: set and of this class) at most the capacity - else
FULL: a new run starts docked with full tanks. The record is the truth at
rest: SHL's `sh_ship` writes the block's tanks into it at every save, STN's
`st_dock` at the dock (REFUEL buys into the record, 19.18.4), and STN's
LEAVE puts the record's back into the block (each at most its capacity)
and records them as `EVT_REFIT`'s two last bytes (19.18.6). Outside a run
the block's tanks are 0, `NVF_FUEL` is off and nothing in this section
happens - KESTREL, SETUP's systems and the Skirmish fly as before.

**A jump's cost** is `rrship.sub_cost(run)` = `(run >> 11) + 1` units (at
most 255), `run` the line's length to its stop point (17.8): about 16
across a system, 1 to 3 a hop. At J, after 17.8's refusals, NAV writes
dest, P0, Ps and jn as the engage does, then (`sub_engage`, the guest's
`nv_engage`): **short of the cost the J is REFUSED, `NO SUB FUEL`**, and the
spool does not start (dest, P0, Ps and jn stay as written; nothing reads
them in AREA) - **except TO A STATION**, the interim guard of the weapons
plan 12.8 (Q-F5): an empty or short tank still reaches a station of the
system, so a run cannot soft-lock in a system it can buy fuel in. Taken,
the block's `scost` is the cost and `s0` the tank.

**The spend** (`sub_spend`, `nv_spend`): every jump tick before its
decision point, the tank is `s0` less `(scost x (f >> 1)) >> 15` (`f` the
ease's value, as P's), never under 0, and all of the cost at the arrival.
An abort or an interception leaves the share spent so far. **F2's hook**:
the tank reaching 0 short of the arrival (or a jump's first tick on an
empty one) calls `sub_dry` / `nv_sdry` - THE ONE PLACE the subspace roll
(DRIFT, DISTRESS, the GAS CLOUD: the plan 12.2) will be made. F1's interim
rule there: only a jump to a station gets that far, and it goes on to the
station; the note `SUB FUEL EMPTY`, no draw, no state. The event is NAV's
tick's own (`NavEv.dry`), so a replay meets it at the same tick.

**What the player sees before committing**: the system map's list (17.12.1)
gives every place's cost in cells 10-11 (`rrnav.map_row_fuel`), the row in
the warning ink when the tank is short of it and it is no station - a J
there is refused; the cockpit's SUB bar turns to its reverse pattern while
the selection is past the tank (`RRFU_SLOW`, 13.3.2). The refusals' notes
(`rrnav.RF_TEXT`): `NO SUB FUEL` (12), `SUB FUEL EMPTY` (13).

**Tests**: `rrnav.py --selfcheck` group 17 (`fuel_proofs`: the spend along
the ease and its red arm, the refusal and the guard-off red, the guard to
a station and its red, out of a run nothing); `t_regulus_navmod`'s fuel
sessions (the module against the reference, the instruments every frame,
`SLOW`; red: a reference with no refusal parts); `tests/regulus/fuel-0003-s1.rrc`
(`rrgal.run_fuel`, replayed by `t_regulus_sim`, red arms by rule); the
row `regulus-fuel` (MartyPC, three adapters).

### 17.9 What the renderer receives (SCENE; R3D from Wave N3, `rrrender.py` first)

**A packet with `RRSF_NAVX` (4) in `RRSC_FLAGS` carries the NAV extension**
at `RRSNX` (640) of SCENE. The flag is how R3D learns of it at no cost to a
packet without it: the flags byte fails the compare `r3_draw` always made
(5.4's "existing branch as the door"), so a Skirmish frame runs the code it
ran before. In `SYSTEM` FLT writes the packet and NAV, whose FRAME is the
next stage, ORs the flag in and writes the extension; in `JUMP` NAV writes
the whole packet; in `PANEL` the viewfinder's owner writes it (17.12).
`tools/rrrender.py` is the rule for all of it (the scene dict's `navx`:
`marker_lines`, `marker_pieces`, `streak_lines`, `sub_geom`, `phase_vtx`,
`mesh_transform`'s `big`; `pack_navx`/`unpack_navx` are the bytes), and
`tools/rrexact.py`'s 58 `NV` scenes (47 in N3) pin it on all four paths
(`MACHINE ADAPTER nav` runs them alone).

| offset from `RRSNX` | field |
|---|---|
| 0 `RRSNX_NMARK` | db markers, 0..`RRSNX_MAXMARK` (8; NAV sends 6 at most) |
| 1 `RRSNX_FLAGS` | db `RRSNXF_STREAK` 1: the dust is STREAKS |
| 4 `RRSNX_SUBX`, `SUBY`, `SUBW`, `SUBH` | db each: a SUB-WINDOW of the view the packet is drawn in - x and w in view bytes, y and h in rows; w or h 0: the whole view (the viewfinder panel, 17.12) |
| 8 `RRSNX_MARK` | 8 x `RRSNM_SIZE` (8): dw x, y - the marker's CENTRE, view pixels; db half - its half-height in rows; db style; db ink; db tag (0, or a POI's index + 1 for a label: reserved, not drawn) |

**How R3D takes it (5.4).** Only a packet that is not the plain frame's
reaches `r3_draw.exo`, and there ONE test sends a NAVX packet to
`r3_nvdoor` (`apps/regulus/rr3dnav.inc`, every build). Everything else is
PATCHED in for that frame and out by its end: the extension's door
(11.3.2) is made a JMP to `r3_nvxtra`, which copies the extension, keeps
each large object's bits aside, sets the planet's phase and re-aims the
dust's CALL (`r3_nvdust`), which re-aims the dust plot's (streaks), the
transform's (`r3_xformn`, a large object), a planet's sun-vertex search's
end (`r3_phx`) and the lines' (`r3_lndrawn`, which puts every patch back
and draws the markers). `tools/rrbench.py offcost` over the bad scene on
the three machines finds no line of R3D that a flight frame runs and the
tree before had not.

**Markers** (`rrrender.marker_lines`), after the lines and the marks, each
a row or a column in its ink's DOT colour through the format's span and a
column walk of OR'd pixels (no boundary points, no Bresenham), clamped to
the view. `hw = (half * HWQ) >> 8`, `HWQ = (fx16 << 8) // fy16` (the
tables' focal lengths, 11.3: square on the glass):

| style | drawn as | its box (view pixels, exclusive) |
|---|---|---|
| `RRNM_GLARE` 0 | a 5-pixel plus: the row x-1..x+1 and the column y-1..y+1 (half unused) | (x-1, y-1, x+2, y+2) |
| `RRNM_SQUARE` 1 (and any style past 3) | the outline of [x-hw, x+hw] x [y-half, y+half]: its top and bottom rows and, when half >= 2, its two sides between them | (x-hw, y-half, x+hw+1, y+half+1) |
| `RRNM_SELECT` 2 | SQUARE, and inside it (half >= 4) the square of hw-d, half-2, d = (2 HWQ) >> 8: doubled | the outer square's |
| `RRNM_EDGE` 3 | SQUARE and its centre pixel - NAV pins the centre inside the view's border (`rrnav.markers`) | the square's |

**A marker's PIECES** (`rrrender.marker_pieces`; R3D's `r3_marker`) are
what it is erased, listed and kept by, per page, by the code that already
did it for lines (11.3.2's rule for a mark): a GLARE, and any marker of
half under `MARK_EDGE_HALF` (24, `R3_MKEH`), is ONE piece, its box -
four pieces' fixed costs (an erase, a list entry, VID's copy, each a few
hundred cycles a row and a call) are dearer than a small box's bytes; a
LARGE one is its EDGES, never its box: its top and bottom rows (three rows
for SELECT's doubled square), its two sides between them (one pixel wide,
`d + 1` for SELECT), and EDGE's centre - so a square round a disc costs the
disc nothing (the disc is erased, drawn and copied in its own slot; a piece
inside a slot's box is neither erased nor listed apart, 11.3), and what is
under an edge - the backdrop, a ship, the dust - is drawn again by the
frame as everything is, since the erase leaves the view black (11.3). Off
the view a piece is empty and keeps its place. The pieces of all the
markers are packed eight to a line slot after the streaks' (`_slots`): an
EDGE is five pieces at most, so eight markers take `R3_MKSL` = 5 slots.
**CORNER TICKS** are a build's choice (`R3_MKTICK`, `MARK_TICK`; off): a
large square drawn as its four corners - at each, its row `aw` pixels in
and its column `a - 1` rows in, `a = (half >> 2) + 1`, `aw = (a HWQ) >> 8`,
SELECT's inner square likewise - and its pieces the four corners' boxes.
The slots are `R3_NLE` = 8 lines + 4 marks + 2 streaks' + 5 markers' = 19
(25 before: twelve slots for twelve streaks of four pieces); the lines'
piece list holds 255 (`RRD_MAXLRECT`; `RRD_NLRECT` is a byte), and a frame
lists 8 x 8 + 4 + 12 + 8 x 5 = 120 at most, two frames 240
(`rrrender --selfcheck` asserts it).

**Streaks** (`rrrender.streak_lines`). With `RRSNXF_STREAK` the dust is
stepped as always (11.3: `advance`, R3D's own) but only its first
`STREAK_MAX` (12) particles, and no dot is plotted: each particle that kept
its LAYER (a respawn draws a new one: 7 in 8 are told so), moved OUTWARD on
both axes (`x0 >= 0 ? x1 >= x0 : x1 <= x0`, y likewise, 1/64 pixel) and no
farther than `STREAK_LMAX` (64) pixels either way is a LINE in its layer's
dust colour from where it was to where it is, drawn where the dust is drawn
(the backdrop and the meshes over it), WALKED FROM ITS LEFT END (`x0 <=
x1`: R3D's streak walk only steps right) and its PIECE ONE, its two ends'
box (`line_box`), packed eight to a line slot after the marks': a jump's
streaks average 3 to 24 pixels (the move 40 .. 252, CGA and Hercules), so a
piece's fixed costs, not its bytes, were what a streak cost. Into COMPOSE
R3D draws one by its own walk (`r3_stkln`: `line`'s pixels, its err from
`major >> 1`, each set to the dot colour, with no walk table, no pieces and
no multiply; a streak with an end outside the view goes by `R3_LINE`, which
clips); on a page `R3_LINE` draws it, with `r3_lapc` - which reckons an
unrolled walk's pieces - made a RET for the streaks. A scattered field
(`RRSC_DSEED` 0) draws none. **A streak's length
is the dust push of `RRSC_MOVE`** (11.3's `dust_shift`, capped at 255): the
producer chooses its speed through the move it reports; at 255 the near
layers leave the view in a frame or two, so only 4 to 12 of the 12 are
drawn (`rrnav.jump_move` is the prototype's choice, speed x 4).

**A LARGE object** (`RRSO_LEVEL`: `RRSOL_BIG` 80h, its GROWTH g in bits 2-6,
`RRSOL_GROW`, the level in bits 0-1; bit 6 WITHOUT `RRSOL_BIG` is
`RRSOL_PERSP`, 11.3.3): its scale S (11.3's range table) is
grown, `S += (S >> 5) * g` - x1.25 is g = 8, `BIG_SCALE` - and its
vertices' x is kept in 1/128 pixel (`hi16(B, Px >> 1)`, the vertex SAR 3 not
4) so it may pass 127 pixels from its centre, which on Hercules x1.13 did
not. Its y stays 1/256: a station is under 128 rows high on every view up to
x1.5 (`rrrender --selfcheck` proves every model at g 8 and 12, off every
edge). R3D patches three instructions of `r3_xform` for that object alone
(the range read a CALL to `r3_sbig`, the x multiplier's operand, the vertex
loop's shift) and puts them back. A large object overflowing the view is
clipped as any object is (the clamping core, rows off the view skipped).

**A planet's PHASE** (`RRSB_PHASE`, s.7, read as a signed byte;
`rrrender.draw_planet`, `phase_vtx`): 0 is the half disc of 11.3, byte for
byte; +127 FULL, the whole N-gon lit, one polygon; else the TERMINATOR is a
half-ellipse through the ends of the chord that cuts the TURNED N-gon (11.3)
at its sun vertex's quarter-turn neighbours, its other semi-axis |phase| / 128 of the
radius: vertex k (on the side being covered) becomes `((128 + t) S(k) +
(128 - t) S(m)) SAR 8` and likewise C, m = 2 k_s + N/2 - k its mirror across
the chord, t = |phase|. GIBBOUS (phase > 0): the night half as before, then
the LIT side over it - the sun's arc and the half-ellipse, one convex
polygon of N corners; a CRESCENT (< 0) the other way round: the lit half,
then the dark side over it. Every pixel of the disc is drawn once, but the
half-ellipse's twice. **A new planet keeps a hairline limb**: a phase under
-108 (`PHASE_RIM`) is drawn as -108, because a dark disc on a black sky is
no disc at all - the night ink is black on the CGA and a sparse dither on
Hercules - and the limb is what shows the planet is there (pictures:
`phases_*.png`, Wave N3's report). Interlaced (11.3.1) it stays interlaced:
both polygons go through the patched cores.

**The SUB-WINDOW** (`rrrender.sub_geom`, `render`). A window that fits -
x + w within the view's bytes, y + h within its rows, y a multiple of 4
(the Hercules card's banks and the interlace's parity), x and w even
(a page is cleared in words) - is drawn as a VIEW of w bytes and h rows
whose row 0 is the view's row y and byte 0 its byte x: the same focal
lengths (11.3's tables), its own centre, its own clipping, the dust, the
lines and the markers in it too. Any other is the whole view. It is
GEOMETRY: when a NAVX packet names another window than the one drawn
(`r3_sub`), R3D makes its geometry afresh (`r3_setgeom1`) - every history,
both pages', FORGOTTEN (nothing is erased: the view's pixels are the
panel's), COMPOSE cleared black, a page's window rectangle cleared black
on both pages - and the dirty list's every rectangle, piece and dust byte
moved to the window's place (`r3_dirtys`, patched for as long as the window
stands); on the Hercules card `r3_hrow`'s VY and VXB are the window's. A
mode set ends a window (`r3_setgeom`), and so does a NAVX packet with w 0.
**The panel owner's form**: in mode `PANEL` its FRAME writes the packet -
`RRSF_EXT | RRSF_NAVX`, a new `RRSC_SEQ`, the object (or the planet as the
backdrop, its phase) and its pose, no dust, no lines - and the window
(17.12's sizes: 176 x 120 on Hercules, 22 bytes at byte 16 or 18 and row
44; 96 x 72 on the CGA and the planar card, 24 or 12 bytes and row 28);
R3D's DRAW verb does the rest. No verb is added. The model turns by its
basis; it is drawn at the size curve's ceiling (range 300) and fits both
windows without a zoom.

**What reads under the flag alone.** `RRSOL_BIG` and its growth, and
`RRSB_PHASE`, are read only in a packet with `RRSF_NAVX`; elsewhere they
must be 0 (a Skirmish packet's level byte with bit 7 set is culled, as any
level past 2 always was). A `SYSTEM` packet whose backdrop NAV wrote as a
PLANET always carries the flag (2026-12-06; `rrnav.nav_packet`, `nv_fsys`'s
no-overlay exit), its marker list empty when there is no overlay: before,
the flag came only with the overlay or a large station, so a DROP-OUT's
packets - and an area's with the overlay off or in contact - drew the
planet's phase 0, the half disc, between the jump's and the area's phase
(the owner's "briefly flash half phase"; 7 frames from HIGHDOCK to GORSE,
phase 114 -> half -> 114).

**A planet's phase does not change at an arrival** (2026-12-06, the owner:
*"keeping the phase from jumping is good; if it is technically correct is of
secondary concern, do pick a method and keep them from flashing between
phases"*). Both vectors of the phase and the night are taken off the
SYSTEM'S places, never off a displayed direction, which the nudge moves and
the drop-out pins: `light` = `unit14(sun - planet)`, the light FROM THE
PLANET'S OWN PLACE (one vector a planet, `null` when the system has no
light), and `e` = `unit14(planet - eye)`, the eye line, the eye being `P` -
or, for a jump's DESTINATION while NAV's mode is `JUMP`, the stop point `Ps`,
so the jump already shows the phase its arrival will (`rrnav.eye_dir`,
`eye_at`; `nv_bdw`). It is the correct phase (the sun-planet-eye angle) as
well as a steady one. Before, the light came from the frame's table (seen
from the player) and the phase from the displayed direction, and the last
jump tick, the drop-out and the area differed by up to 142 of 254
(`--selfcheck` group 14's red arm). **Group 14** flies every KESTREL route
into a planet (40) and asserts one phase and one night from the last JUMP
frame through every DROP frame to the first AREA frame; NAV's guest is held
to the same frames by `t_regulus_navmod`. It is PUBLISH ONLY - the packet's
`RRSB` fields, nothing in a block - so `RR_SIMVER` and `RR_ABI` stand. The
viewfinder's planet (`nv_vpserve`) is the same `nv_bdw`, so it shows the
area's phase. Two routes (HIGHDOCK to MERIDIAN, REFINERY to GORSE) have a
first AREA frame whose pick is another POI: that frame draws no planet, which
is no phase change.

**The lit side is the world's** (2026-12-07, the owner: parked at a
planet he yawed it from the right of the view to the left without rolling,
and its crescent, lit on the RIGHT limb there, was lit along the BOTTOM at
the left edge). The night was `((-L.x) >> 7, L.y >> 7)` - the light in the
player's frame with its z DROPPED, which is the light's direction across
the eye line only for a disc at the CENTRE: off it, a yaw mixes L.z into
L.x and the terminator swung by up to 77 degrees across the view (`rrnav
--selfcheck` group 15's red arm). Now (`rrsim.night_vec`, both FLT's area
planet and NAV's `bd_fields` / `nv_bdw`) it is the light read in the
DISC'S OWN FRAME - the view turned the shortest way that brings the disc to
the centre: with E = (vx, -vy, vz) the eye line in the player's frame and
s = L . E, the turned light is L - E (s + L.z) / (1 + E.z), scaled by
1 + E.z and halved so every factor is a word:

    g = 8192 + (vz SAR 1),  h = (s SAR 1) + (L.z SAR 1)
    nx = (vx h - L.x g) >> 21,  ny = (L.y g + vy h) >> 21

four IMULs, 32-bit sums, the high word SAR 5; at the centre (vz 16384)
exactly the old vector. NAV's E is the TRUE eye line (the phase's, so the
night holds across an arrival as the phase does: group 14) and s the
phase's dot; FLT's E is the pick's d and s `(L . d) >> 14`. A yaw alone or
a pitch alone leaves it EXACTLY where it is (along the view's centre
lines); off them a yaw-then-pitch is itself a small roll of the sky about
the eye line (at most 0.6 |yaw x pitch| radians: 8 degrees in the view's
very corner), and a roll turns it one for one; the PHASE never depended on
the view. **Group 15** puts the view on each KESTREL planet from four
places at four rolls and yaws and pitches it through the whole view: one
phase, the night's angle held to the s.7 vector's own steps plus that
holonomy, a roll one for one - 7,020 views; the old rule fails it (by
77 degrees). Cost: NAV three `nv_wcol`s for the eye in view space, the
light's z and four IMULs (`nv_bdw` 387 -> 488 bytes); FLT three IMULs for
s and four (`fl_area` 336 -> 435 bytes). Measured (`rrbench scenes`
against the commit before): scene C's NAV frame stage +0.3k / +0.2k /
0.0k cycles (Hercules / CGA / VGA, means), the frame unchanged within the
noise. PUBLISH ONLY: `RR_SIMVER` and `RR_ABI` stand. Pictures:
the diary's `phase-{cga,herc,planar16}.png`.

**More backdrop kinds will come; none is added.** `RRSB_KIND` 0..3 are
today's; 4..15 (`RRBD_SPHERE_MAX`) are for kinds drawn from the same blob
list (a new kind is a draw routine in `rrrender.py` and R3D and no change
to the record); 16 up (`RRBD_MODEL`) are for a MODEL as a backdrop - a
background ship, its direction in blob 0 and its model id in
`RRSB_NIGHTINK`. A renderer draws nothing for a kind it does not know.

**Not R3D's in Wave N3**: the guest model slot for props (the plan's 9.5:
model ids 16 and up copied from MODELS) - built in Wave N7, 11.6: a packet
object's model 16..29 is a prop, drawn by every path above once R3D has
copied it into its guest slot; and a marker's TAG (the small font is
VID's, and no text is drawn in the view).

#### 17.9.1 Measured (Wave N3)

MartyPC (`os8088_5150_cga_gla`, `os8088_5150_both_gla` with the Hercules
primary - R3D into COMPOSE - `os8088_5150_herc_gla` - R3DH, the card's
page - and `os8088_xt_vga`, mode 0Dh), `tools/rrnavcost.py`: FLT and SHL
unloaded, the host writing a new packet at every entry to R3D's DRAW, 16
frames a scene, the first two dropped; thousands of cycles a frame, the
mean (the worst in brackets where it decides). Every figure below is a
measurement of the scene named, not of a NAV frame - NAV writes none yet.

**Exact.** `tools/rrexact.py`'s 47 `NV` scenes - and its 105 others,
unchanged - ALL OK on all four paths, the glass too where there is one
(COMPOSE's two; a sub-window's glass compared in the rectangles VID
copied). They found one fault that was not Wave N3's: R3UX's one-byte
path (an x-major line wholly in the view whose two ends share a byte)
jumped to the tested walk with AH, the pixel, overwritten, so such a line
drew nothing; a streak is often one. Fixed (11.3's walks keep AH).

**The cost rule (5.4).** `rrbench.py offcost` over the bad scene (area 6)
against the tree before, with this tree's `rrabi.inc` in both (its
comments renumber the macro lines every listing carries): no line of R3D
that one tree has and the other has not ran in a flight frame on any of
the three machines (Hercules 0, CGA 0; VGA's one row, +22 in VP at a line
of `rrabi.inc`'s macros, is the HUD's text varying between runs - VP is
byte-identical in both trees). `rrbench.py base` over areas 0, 6 and 7:
eight of nine runs inside the stored noise, CGA area 6 +338 against 300
with its sound +123 (outside R3D, whose stages moved under 100 in every
run): the bad scene of 6.5 is unchanged.

| R3D draw (+ present) | Hercules (COMPOSE) | Hercules page | CGA | VGA |
|---|---|---|---|---|
| a station at 350 m, a planet, turning: no markers | 406 + 64 | 444 + 10 | 308 + 45 | 317 + 10 |
| ...and 6 markers (one SELECT) | 458 + 72 | 494 + 11 | 362 + 58 | 362 + 10 |
| 6 markers, the difference | **+52, +8** | **+50** | **+54, +14** | **+46** |
| 12 dust, nothing else | 26 | 25 | 26 | 28 |
| 12 streaks (move 60 .. 255) and 2 glare marks | 123 - 126 | 116 - 121 | 109 - 115 | 100 - 118 |
| streaks, the difference | **+97 to +100** | **+91 to +96** | **+83 to +89** | **+72 to +90** |
| the dock scene (station 150 m, a large planet behind) x1.00 | 446 + 88 | 505 + 10 | 332 + 59 | 338 + 11 |
| ...x1.125 (g 4), the difference | **+26, +8** | **+31** | **+16, +5** | **+15 to +28** |
| ...x1.25 (g 8), the difference | **+51, +15** | **+60** | **+31, +10** | **+38** |
| a planet at 14 degrees, phase 0 (as before; no NAVX 221/265/157/192) | 224 + 81 | 268 + 10 | 160 + 52 | 192 + 10 |
| ...phase +60 / +120 / -60 / -108, the difference | **+39 / +48 / +39 / +47** | **+41 / +53 / +42 / +51** | **+36 / +44 / +37 / +42** | **+33 to +37** of raster (the draw's total moves with VP's latch wait) |
| ...phase -60, interlaced | 207 + 50 | 230 + 10 | 165 + 31 | 191 + 11 |

Against the plan's predictions (its 10.2): **markers cost twice the
prediction** - some 9,000 cycles of R3D a marker (a square's two spans and
two OR'd columns, its box erased and listed) and 1,500-2,500 of VID's
copy, where 4,700 in all was predicted; six are 46-54 thousand of R3D,
about 15% of a frame. **Streaks cost two to three times it**: the twelve
lines with their pieces 38-57 thousand, their list 16-19, their erase
15-25, the step 9 more than the dust's, so a frame of streaks is 72-100
thousand more than one of dots, where 34-39 were predicted; their length
barely moves it (a line's set-up and its pieces dominate: 4-5 thousand a
streak). **A large object is as predicted**: x1.25 costs 31 (CGA) to 60
(the Hercules page) thousand more than x1.00, the plan said 50 and 80; so
from the plan's own D at x1.00 (CGA 284, Hercules 363, VGA 277), x1.125 is
inside the budget on all three (CGA 300, Hercules 397 - at it - VGA 305)
and x1.25 on VGA alone (316): **`BIG_SCALE` g 4 (x1.125) on CGA and
Hercules, g 8 on VGA**. **The phase costs its half-ellipse drawn twice**:
+36 to +53 thousand over the half disc on a 14-degree planet (23-25%),
+33 to +37 of raster on VGA; interlaced it is half.

What that does to the plan's bad scenes, read with 10.2's other columns:
**B (the jump's last half-second)** is over the budget with streaks while
the disc is near its ceiling (CGA about 362 of 318, Hercules 465 of 398 -
417 interlaced) - so the jump should draw its dust as streaks only while
the destination's disc is small, and as dots once it is large (the dots
cost 26), or 8 streaks; **A (the overlay with the station)** is 10-15%
over on CGA and Hercules with six squares (+60-70 on 10.2's start); the
levers of 10.3 that remain - four corner ticks, fewer squares, the
unselected squares on alternate frames - are N4's and N8's to take.

**The sub-window** (the viewfinder of 17.12, at its prototype sizes; the
whole frame, draw to draw - no tick runs in `PANEL`): a station turning at
the size ceiling **229 thousand on CGA (20.8 frames a second, worst 19.5),
311 on Hercules beside a colour card (15.3), 304 on a lone Hercules (15.7),
218 on VGA (21.9)**; the gunship 228, 307, 304 and 218; a phase-lit planet
188, 242, 232 and 204. The prototype estimated 203-211, 238-242 and
173-181 (23, 20 and 27 frames a second): the turning model fills more of
its window than it assumed. A turn of 4-8 s needs nothing like that rate.

Bytes, from the listings: `rr3dnav.inc` is 1,680-1,730 bytes of image a
build - the door, its patches and their undoing 340; the markers 370; the
streaks 310; the phase 470; the large object 130; the sub-window 140-220 -
and R3D's other files some 150 more (labels cost nothing; `r3_setgeom`'s
window and HWQ, R3UX's fix). 11.5 has the totals.
**What NAV writes** (Wave N4; `rrnav.nav_packet` is the rule, and a host
checks the guest's bytes against it - 17.19):

- **`SYSTEM`'s row**, after FLT's FRAME. A packet FLT left without a
  backdrop (SETUP's SYSTEM sets the scenario's area EMPTY: the sky is
  NAV's) gets the AREA'S PICK - the item furthest ahead, inside `FA_ZMIN`,
  not in a drop-out - as its backdrop (`rrnav.bd_fields`): a sun or a
  planet one blob (its direction in view space, its drawn tangent, its
  ink); a planet's night offset from the light ACROSS THE TRUE EYE LINE,
  in the disc's own frame (`rrnav.night_vec`, *The lit side is the
  world's* below; L the light in the player's frame; (57, 95) under 8 or
  with none), `RRSB_NIGHTINK` the night's shade 1, and its PHASE `-((dot14(light,
  e) * 127) >> 14)`, clamped to +-127; a nebula its four blobs off `U =
  unit14(e x d)`, `V = d x U` (e the axis d is least along). FLT's light
  and objects stand. With the overlay in effect (on, no contact, AREA or
  SPOOL): `RRSF_NAVX`, `RRSNX_NMARK`, `RRSNX_FLAGS` 0, the sub-window 0,
  and the marker list (`navx_markers`: x, y, half, style, ink, tag = the
  POI + 1). **The local object close up**: no enemy and `lrange` under
  `DOCK_HU`, object 1's level ORs `RRSOL_BIG | g << RRSOL_GSH`, g = gmax
  (`DOCK_HU` - lrange) / `DOCK_HU` - growing as you close, no pop - gmax 4
  on CGA and Hercules (x1.125) and 8 on the planar card (x1.25), N3's
  measured fit (`rrnav.big_level`); and `RRSF_NAVX` (R3D reads the flag).
  Never a RING (`LB_RING`, the lanegate): it is flown through, in true
  perspective (11.3.3), and a LARGE ring froze its size and popped.
- **`JUMP`'s row**, the whole packet: `RRSF_EXT | RRSF_NAVX` (and
  `RRSF_ILACE` by the option), SEQ + 1, the default light, no object, the
  DESTINATION as the backdrop once it is a disc (its true sky at P, the
  near ceiling: from the tick's table, a body a tick), 12 particles, no
  line, `RRSC_MOVE` = `min(63, df >> 3) * 4` with df the ease's progress
  since the last packet (`rrnav.jump_move`'s scale), no turn, no flash, no
  combat mark; `RRSNXF_STREAK` while the destination's drawn tangent is
  under `NV_STREAK_T` (256, 3.6 degrees) and dots after - the streaks over a
  near-full disc are the frame N3 measured over budget (17.9.1) - and the
  marks: the destination's SELECT (or EDGE) mark while it is no disc, then
  GLARE plusses for the POIs ahead, six at most. `RRSC_DSEED` is R3D's and
  is not written.

#### 17.9.2 Measured: the markers' edges, the streaks' piece, the navigation bad scenes (2026-12-06)

**What changed** (17.9's rules as they now read). A large marker's pieces
are its EDGES (four rows and one-pixel columns; three rows and `d + 1`
columns for SELECT's doubled square), a small one's - and every marker's
on the planar card - its box; the markers' pieces flow eight to a slot
(`R3_MKSL` 5). A streak is ONE piece, its two ends' box, and is drawn from
its left end by its own walk (`r3_stkln`, COMPOSE and the card: no table,
no pieces, no multiply); both its ends must be in the view. The slots went
from 25 to 19. Bytes: 11.5. Exact: `tools/rrexact.py`, 163 scenes (58 `NV`,
the markers round a disc, over a ship, at the view's edges and moving among
them, streaks into a sub-window), ALL OK on all four paths and the glass.

**What a marker costs** (`tools/rrnavcost.py marks bigmarks`, R3D's draw,
thousands of cycles at the mean; the FRAME, draw to draw with VID's copy,
where that is what moved). Six markers are the N3 scene (five squares of
half 4, a SELECT of 6: boxes, as before); "round it" is the planet's SELECT
enclosing its disc (half 38 on the CGA, 60 on Hercules) and five squares:

| | CGA | Hercules (COMPOSE) | Hercules page | VGA |
|---|---|---|---|---|
| six markers, the difference | +55.2 -> **+51.9** | +50.3 -> **+47.6** | +51.1 -> **+48.7** | +48.1 -> **+49.7** (the latch's noise) |
| a big planet, its SELECT half 16 inside its box | +63.0 -> +58.8 | +55.9 -> +52.7 | +59.5 -> +55.2 | +62.7 -> +60.6 |
| ...its SELECT round its disc: draw | +98.5 -> +95.1 | +117.3 -> +109.0 | +153.3 -> **+129.4** | +83.4 -> +89.1 (box both) |
| ...the same: the FRAME | +160.4 -> **+134.6** | +202.0 -> **+149.0** | (a page: no copy) | - |

The edges took the disc's area out of the frame: what a square round a
disc costs is now its perimeter's rows - its two columns drawn, erased and
copied a row at a time, some 2.5 thousand cycles of the frame per row of
half on the CGA and 2 on Hercules - and the box of a SMALL marker stays the
cheaper (four pieces of an 8-pixel square cost more than its few bytes:
`MARK_EDGE_HALF` 24 measured against 12 and 255). On the planar card a box
was cheaper at every size (a page erased a byte for eight pixels, nothing
copied: four pieces cost 4 to 10 thousand more than the box), so it keeps
boxes. **CORNER TICKS** (`R3_MKTICK` 1; pictures `markers_*_{full,ticks}.png`,
`rrrender`, the selection still doubled) were measured with the edges from
half 12, CGA: the SELECT round the disc +105 thousand of the FRAME against
the full square's +134 and the box's +156 (the three builds measured side
by side); at half 22 the three are within 5 thousand. They are some 190 bytes, which R3DH has not got:
**full squares stay**, ticks a build's choice.

**What a streak costs** (`streaks`: twelve particles, moves 60 .. 255, the
two GLARE marks with them; R3D's draw over twelve dots'):

| | CGA | Hercules (COMPOSE) | Hercules page | VGA |
|---|---|---|---|---|
| before (N3, measured again) | +84 to +89 | +96 to +100 | +90 to +95 | +70 to +95 |
| now | **+63 to +67** | **+72 to +76** | **+65 to +76** | **+63 to +77** (the latch's noise) |

Per streak drawn (7 to 11 of the 12), some 6 thousand cycles where it was 9:
one piece (the
list's, the erase's and the copy's fixed costs once, not four times), no
DIV and MUL reckoning pieces, no walk table - but 12 at once is not the 40
thousand asked: a streak's step and pixels (`r3_nvdust`, 1 thousand a
particle; the walk, 70 to 140 cycles a pixel) are what is left. In the
game's own jump (below) the streak frames are 15 to 28 thousand cheaper
and inside the budget on every adapter with 12.

**The navigation bad scenes** (`tools/rrnavbench.py`'s script, `rrbench.py
nav MACHINE TAG`, the real NAV and FLT stepped by the host two ticks a
frame, the reference (`rrnav.spine_step`) beside it - the guest's blocks
EQUAL it at all 763 frames on all three machines; `navreport` per phase,
`navbase` against `tools/rrbench.navbase.json`, the tree before stored):
A the overlay on, turning past MERIDIAN; C the station at dock scale (200 m,
`RRSOL_BIG`), turning; B Tab to GORSE, J: the spool, the jump (streaks, then
the disc and dots), the arrival; D Tab to SHOALS, J, the seed's
interception, the drop-out, the fight's first frames at 10 km. The whole
frame, thousands of cycles, mean / worst tenth, before -> now:

| phase | CGA (318) | Hercules (398) | VGA (318) |
|---|---|---|---|
| A overlay, turning | 238/413 -> 237/**409** | 236/461 -> 235/**457** | 220/381 -> 221/**384** |
| C dock scale | 369/391 -> **370/393** | 431/467 -> **429/462** | 361/425 -> **359/408** |
| B spool | 296/397 -> 295/**412** | 313/490 -> 313/**458** | 285/426 -> 290/**426** |
| B jump, streaks | 264/297 -> 239/269 | 242/283 -> 224/268 | 226/259 -> 216/249 |
| B jump, the disc (dots) | 278/336 -> 278/**337** | 315/401 -> 314/397 | 252/294 -> 251/293 |
| B arrival frame | **331 -> 333** | 395 -> 397 | 289 -> 285 |
| D jump (glare marks, streaks) | 269/313 -> 245/288 | 238/274 -> 220/257 | 226/267 -> 217/263 |
| D interception frame | 246 -> 218 | 221 -> 192 | 208 -> 205 |
| D fight's first frames | **337/350 -> 335/353** | 321/337 -> 322/337 | 318/364 -> **321/370** |

(One spool's worst tenth is two frames: its rows move 15 to 30 thousand
from run to run with the latch and the sound.) **What meets the budget**:
every jump frame of streaks, the interception, the drop-outs and the
arrival's turning on all three; the disc's approach on Hercules and VGA;
the fight on Hercules. **What does not**, and its lever - none of them the
markers', whose part of A is one or two small squares (17 thousand of R3D's
lines at the mean, the reticle's with them):
- **A's worst tenth** (MERIDIAN's disc and HIGHDOCK in view together):
  the planet's raster 80 (CGA) to 129 (Hercules) thousand, the station's
  mesh 63 to 73, NAV's FRAME 41 to 42 (`nv_fsys`: the backdrop it writes
  and the marker list's projections); the levers are the interlaced
  backdrop (11.3.1, half the planet's raster) and NAV's frame.
- **C, the station at dock scale**: the grown mesh is 125 (CGA) to 164
  (Hercules) thousand; `BIG_SCALE`'s g lower on CGA (4 is x1.125; 0 drops
  the growth and some 16 thousand), or the station's level of detail.
- **B's disc at the end of the jump and the arrival**: the near-full disc's
  raster 150 to 228 thousand with dots; the interlaced backdrop is the lever.
- **D's fight** (a planet behind the raider at 10 km, CGA and VGA): the
  planet's raster again - the bad scene of 6.5 with NAV's frame added.

**Tunables recommended for NAV** (`rrnav.py` and `rrnav.asm`, not this
wave's to edit):
- the marker shape: **full squares** (`R3_MKTICK` 0); `MAX_MARK` 6 stands.
- **`MARK_DISC_MAX`**: the pathology it capped is gone (a square round a
  disc no longer copies the disc), so it is a pure cost now - 2 to 2.5
  thousand cycles of the frame per row of half over 16. **16** stays right
  while A is over the budget on all three; with corner ticks 40 would cost
  about 24 thousand more than 16 on the CGA.
- **`NV_STREAK_T`**: in the game's jump a frame of streaks costs some 40
  thousand more than one of dots at the same tangent (CGA and Hercules; 15
  to 25 on VGA), and the disc's own cost grows with its tangent; the
  largest tangent whose dot frames leave that much inside the budget:
  **CGA 600, Hercules 840, VGA 950** (256 now: 3.6 degrees; 600 is 8.4).
- **the streak count**: 12 stands - the jump's streak frames' worst tenth is
  269 (CGA), 268 (Hercules), 249 (VGA).

**A Skirmish pays no navigation** (5.4). `rrbench.py offcost` against the
tree before (c1cc50646, `snapref`), frames 20-23 of the planet scene
instruction by instruction on the three machines: no routine with a line
only one tree has ran in a flight frame (+0 on all three; VID's lines that
ran another number of times are the HUD's text, as in N3). The bad scene
over areas 0, 6 and 7, `all` both trees then `diff`: the whole frame -148
to +605 cycles at the mean, inside the stored noise but for Hercules' area
7, +443, of which the sound is +371; R3D's stages swing with the spine's
by up to 12 thousand either way, which is the bench's attribution and not
a change (no run of the two trees drew the same packet twice).

#### 17.9.3 Measured (2026-12-06, merged tree): the seven scenes

**The harness.** `tools/rrbench.py scenes M TAG` (`M` h, c or v) steps
`tools/rrnavbench.py --scenes`' script through the mailbox, two ticks a
frame, the reference beside the guest - their blocks EQUAL every frame on
all three machines - and `scenereport TAG-h TAG-c TAG-v` prints the
stages and the table below (`--store FILE` keeps it:
`tools/rrbench.scenebase-9ddc787aa.json`, this tree, job 1's commit of
13.5.1 on `74d9dd556`; `rrbench.navbase.json` is untouched). A frame is
the input sample to the mailbox's end, as 6.5; G is the exception: mode
`PANEL` has no tick, so the script releases the stepping, presses S and
times the loop from one mailbox poll to the next - the period the glass
sees. The scenes, one flight from HIGHDOCK (the nav plan's 10.1 as this
pass named them; each one turning, as a bad scene must):

- **A** the overlay on, turning right, twice round (MERIDIAN and its station
  cross the view among up to six markers);
- **B** Tab to GORSE, J: the spool, the streaks, the growing disc (the
  frames split by what the packet drew);
- **C** arrived at MERIDIAN (a second jump: GORSE meets the arrival on its
  night side, a dark disc that costs nothing), the planet at the
  destination ceiling, a lit phase, swinging +-15 degrees;
- **D** the dock approach: the station put 200 m ahead (`DOCK_L`), the large
  model, swinging;
- **E** a fight in SYSTEM, NAV and SCR loaded: a gunship by the spawn record
  (NAV's way in at an interception), held at 6.5's pose (250-400 m) in
  front of MERIDIAN, both mounts firing, its hull kept up;
- **F** the kill (hull 1, the player's fire) and the debris field 300 m
  ahead with MERIDIAN behind it, swinging;
- **G** the VIEWFINDER (S, REFINERY selected): its first two frames, then the
  station model turning.

**Thousands of cycles a frame: mean / worst 10% / worst frame, and the
frames a second the mean allows** (OVER: the worst tenth past the budget,
398k Hercules, 318k CGA and VGA):

| scene | Hercules (lone, two pages) | CGA | VGA (mode 0Dh) |
|---|---|---|---|
| A overlay, turning among the markers | 256 / **491** / 510, 18.6 | 266 / **452** / 486, 18.0 | 245 / **425** / 482, 19.5 |
| B the jump: streaks | 263 / **402** / 450, 18.1 | 274 / **353** / 421, 17.4 | 253 / **350** / 383, 18.8 |
| B the jump: the growing disc | 401 / **450** / 450, 11.9 | 348 / **391** / 391, 13.7 | 330 / **429** / 429, 14.5 |
| C arrived at MERIDIAN, a phase | 434 / **451** / 462, 11.0 | 371 / **385** / 415, 12.9 | 314 / **369** / 448, 15.2 |
| D the dock approach, the large station | 435 / **460** / 464, 11.0 | 376 / **394** / 396, 12.7 | 366 / **398** / 416, 13.0 |
| E a fight in SYSTEM before a planet | 727 / **776** / 791, 6.6 | 609 / **661** / 671, 7.8 | 534 / **606** / 695, 8.9 |
| F the field near, the planet behind | 483 / **628** / 814, 9.9 | 424 / **542** / 694, 11.3 | 363 / **492** / 677, 13.1 |
| G the viewfinder, first two frames | 1,584 / **2,841**, 3.0 | 258 / 259, 18.5 | 283 / **319**, 16.9 |
| G the viewfinder, a station turning | 332 / 345 / 347, 14.4 | 250 / 263 / 266, 19.1 | 241 / 274 / 307, 19.8 |

**Every scene but the turning viewfinder is over at its worst tenth on
every adapter.** Where the worst tenth goes (R3D's stages, and the verbs
over ~10k; thousands):

| scene | Hercules | CGA | VGA |
|---|---|---|---|
| A | raster 121, mesh 113, NAV.F 59, xform 38, erase 33, lines 30 | mesh 86, raster 86, NAV.F 58, xform 37, present 36 | mesh 84, raster 83, NAV.F 59, xform 37, HUD 25 |
| B streaks | raster 157, NAV.F 61, erase 39, dust plot 36, dust 33 | raster 84, NAV.F 64, present 39, dust 32, dust plot 25 | raster 120, NAV.F 56, dust plot 36, dust 33 |
| B disc | raster 227, NAV.F 79, erase 54 | raster 151, NAV.F 79, present 42 | raster 143, NAV.F 78, **HUD 69** |
| C | raster 252, erase 59, NAV.F 31, HUD 20 | raster 168, present 52, NAV.F 30, erase 22 | raster 164, latch 32, HUD 32, NAV.F 31 |
| D | mesh 241, xform 40, NAV.F 38, erase 28 | mesh 158, xform 40, NAV.F 38, present 29 | mesh 165, xform 39, NAV.F 38, latch 22 |
| E | raster 251, mesh 224, erase 91, lines 40, xform 39 | raster 169, mesh 152, present 90, xform 39, erase 36 | raster 165, mesh 160, HUD 45, xform 39, erase 29 |
| F | raster 250, erase 67, lines 44, FLT.F 30, HUD 22 | raster 169, present 55, lines 37, FLT.F 32 | raster 165, lines 38, HUD 34, FLT.F 30 |

**Plainly wasteful, first** (measured, causes not yet found - each a
look before a lever):

1. **The viewfinder's opening on Hercules: 2.84 million cycles in one
   frame** (0.6 s; 1.58 million the mean of the two), against 259k on the
   CGA and 319k on VGA for the same two frames. R3D's draw is ~0.3 million
   of it: more than a million cycles run outside every timed verb (the
   mode set and VID's redraw of the cockpit round the window are the
   suspects; nothing is drawn that the CGA does not draw).
2. **NAV's FRAME with the overlay OFF: 27 to 31k** in C, E and F (the
   overlay goes off out of subspace, 17.6), and **56 to 79k in a jump**,
   against 8k and 17k predicted in the nav plan's 10.2. With the overlay
   on (A, D) it is 38k at the mean and 58k at the worst tenth.
3. **VGA's HUD: 69k in B's disc frames and 45k in E**, three to five times
   Hercules' (also two pages, 13.3) in the same frames.
4. (The bench's, not the game's) R3D's draw is lost from the stage columns
   in frames where the sound verb runs inside it (`navrun` keeps one open
   stage; about half of E's frames): the whole frame is right, and the
   breakdowns above use only the frames whose draw was seen.

**The three cheapest levers per over-budget scene** (savings out of the
stage figures; PREDICTED unless marked; none is pulled):

| scene | lever 1 | lever 2 | lever 3 |
|---|---|---|---|
| A | NAV.F's projection of unselected marks on alternate frames: ~20k (the mean 39 to the worst 58 is the marks' share) | the backdrop interlace (5.3; MEASURED in 6.5 to halve the raster on Hercules): ~60k H, ~43k C, ~41k V | with the overlay on, the local object held at the fight band's ceiling: ~40-60k of mesh (10.3's estimate, ~55k) |
| B streaks | NAV.F in a jump down to its predicted 17k (item 2): ~40k | interlace: ~78k H, ~42k C, ~60k V | streaks 8 for 12: ~10k |
| B disc | NAV.F (item 2): ~60k | the planet ceiling 900 for 1,024 (area 0.77): ~52k H, ~35k C, ~33k V | interlace: ~110k H, ~75k C, ~70k V |
| C | interlace: ~125k H, ~84k C, ~82k V | the planet ceiling 900: ~58k H, ~39k C, ~38k V | NAV.F at 8k (item 2): ~22k |
| D | `BIG_SCALE` 1.12 for 1.25 (area 0.80): ~48k H, ~32k C, ~33k V | NAV.F (item 2): ~20k | the face set-up (6.5's next lever, ~6,400 a face): ~20-30k |
| E | in contact, the body held at the fight band's ceiling (a third of the view: raster ~250k to ~60k on H): ~190k H, ~125k C, ~120k V | interlace: ~125k H, ~84k C, ~82k V | the face set-up: ~20-30k |
| F | interlace: ~125k H, ~84k C, ~82k V | the planet ceiling 900: ~58k H, ~39k C, ~38k V | the field's lines (40k: its particles drawn as lines): ~15-20k at half the count |

E does not fit with any three: a gunship over a planet at the destination
ceiling is two of the largest things the renderer draws at once, and on
Hercules even the first two levers leave ~460k. Holding the body small in
contact is a design decision (the planet visibly shrinks when a fight
starts) and is the owner's.

#### 17.9.4 Measured (2026-12-06, N8's waste items): the seven scenes again

17.9.3's table stands as it was taken; this is a second one, on a later
tree. It is the merge of `adda96210` (the grace fix, `RR_SIMVER` 15, and
the props pipeline, `RR_ABI` 23) with N8's four waste items, commit
`9058d488d`, kept in `tools/rrbench.scenebase-9058d488d.json`. No
simulation rule, `RR_SIMVER`, `RR_ABI` or design lever moved. The
"before" figures below are NOT 17.9.3's: the grace fix changes the RNG
stream from frame 633 on, and since the props, G's viewfinder turns the
REFINERY prop rather than the built-in station. So the before is
`adda96210` itself, built with `rrbench.py snapref` and run through the
same script and the same bench. The guest's blocks equal the reference's
every frame, in both runs, on all three machines.

**The bench (item 4, and what finding item 1 needed).**

- `rrbench.py`'s verb clock is a STACK now (`Stages`). The SND verb runs
  INSIDE other verbs: `RR_SNDPOLL` polls it inside R3D's draw and inside
  SCR's whole-screen draw. A nested verb used to close the outer one, which
  dropped R3D from the stage columns in about half of E's frames. Each verb
  is now matched to its own `rr_mret` by the stack pointer. A stage's
  figure is exclusive of the verbs nested inside it, and so are R3D's
  sub-stages. In E, all 81 frames now carry their draw (44 of them with a
  nested sound verb).
- The viewfinder is timed from the key on. Its breakpoints are armed
  before S goes down, which is what hid item 1's cause: the old bench
  armed them late and the nested sound verb closed SCR's stage. G's phases
  are now:
  - `G.key`: the frame S is pressed in, which draws the first model packet;
  - `G.open`: the first two frames in `PANEL`; the first of them is SCR's
    whole-view draw;
  - `G`: the turning.
- Three switches, for diagnosis only:
  - `RRSCENES=G` goes straight to G;
  - `TRACEG=k` traces the k-th frame after the key, and `TRACESEQ=1`
    writes the call sequence beside a trace;
  - `VFDUMP=k` with `VFKIND=h|c|v` dumps the card after the k-th frame.
  The dumps are how the picture was proved unchanged. Base and new are
  byte-equal outside the turning model on all three cards, both pages,
  except the range readout's last digit. That digit is the distance at
  the dump's moment, and the moment moves with the frame's cost.

**Item 1: the viewfinder's opening** (SCR, `nv_vdraw` on the second frame).

- **Cause.** The whole view goes on the card about 1,500 times as a
  rectangle `nv_put`. Every put chose its row kind per ROW: a fill, a copy,
  a mask, the CGA's nibbles or the planes, each by a format test. It also
  found each row's card offset with a MUL (`nv_crow`, `nv_rnext`) and kept
  a dozen words of row state in memory. Every put was then made again for
  page 1, on both two-page cards.
- **Fix.** The row kind is chosen once a put (`nv_prow`). The rows are
  walked through the banks by addition, with source, offset, bank and
  count in registers (`nv_pwrap`).
- **Fix.** The view is drawn on page 0 alone (`nv_p1x`), then copied to
  page 1 a row at a time (`nv_vcopy`). Hercules copies in words. Mode 0Dh
  copies in write mode 1: a byte read and written moves all four planes
  through the latches, and stays a byte at a time because a word would
  write its first byte through latches its second read had loaded. Traced
  on Hercules before the copy went to words, it cost ~400k against ~530k
  for drawing page 1 again.
- **Fix.** The band's three black fills (a gap, the picture's box, a gap)
  are one fill.
- **Fix.** The fills and the 1bpp copies run in words.
- **Fix.** A glyph's mask rows are stepped by a register. There is no MUL a
  glyph now: the line's first row, 0 to 2, is added in.

**Item 2: NAV's FRAME** (and its TICK).

- **Cause.** Two exact square roots every frame:
  - `nv_bdw`'s two `nv_unit` calls, the light at a planet and the eye line
    from P or the jump's Ps. Their inputs stand while P does.
  - `nv_isqrt` was a 16-round bit loop, ~4.6k cycles a call. The jump's
    sky (`nv_sky`) and the tick call it more than once a frame.
- **Fix.** `nv_unit` remembers its last two vectors and their answers
  (`nv_um`, 28 bytes of NAV's bss): a pure function, met again, is copied.
- **Fix.** `nv_isqrt` is Newton from above. x0 is 2^ceil(bits/2), then
  x = (x + n/x) / 2 while x falls. That gives floor(sqrt n) exactly in at
  most six DIVs, ~1.2k cycles. It was checked against every square's
  neighbours, the 32-bit edges and 300,000 random n; n's high word 0FFFEh
  and up is answered directly, so no DIV can overflow.
- **What remains is real work.** The marks' projection is the overlay's
  ~20k in a jump, and alternate frames are a lever, untouched. Then the
  frame's direction transforms: `nv_wcol`, three IMULs a component, ~6k.
  Then `nv_bdw`'s own ~2.6k.

**Item 3: VGA's HUD** (`rrvp.asm`).

- **Cause.** Text was drawn a plane at a time, 4 passes x 8 rows a glyph,
  ~3k cycles a cell. The portraits' blit (`vid_pblit`) kept a row's state
  in memory. The bars and gauges (`vp_bars`) found every row's offset with
  a MUL.
- **Fix.** Text writes all four planes with ONE write a row. Set/reset
  holds the ink; the latches hold the paper, loaded from an off-screen
  byte past the last page (`vp_scr`); the row's bits go in the bit mask.
  That is exactly `(glyph AND tx) XOR tb` per plane. `vp_latch` sets this
  up once a run of cells and `vp_unlatch` puts the controller at rest.
- **Fix.** The portrait's rows are a REP and three instructions, with the
  row state in registers.
- **Fix.** The bars step a stride a row.

**Before and after, the same script, thousands of cycles: mean / worst
tenth** (`adda96210` -> `9058d488d`):

| item | scene, stage | Hercules | CGA | VGA |
|---|---|---|---|---|
| 1 | G.open: SCR (the opening frame is the worst) | 1,272 / 2,538 -> 686 / 1,366 | 734 / 1,461 -> 581 / 1,155 | 1,196 / 2,385 -> 657 / 1,308 |
| 1 | G.open: the frame | 1,530 / 2,778 -> 934 / 1,604 | 954 / 1,693 -> 798 / 1,382 | 1,412 / 2,617 -> 854 / 1,510 |
| 2 | NAV.F, overlay off: C / E / F (Hercules; CGA and VGA alike) | 30.9 / 27.3 / 27.2 -> 17.9 / 14.5 / 14.6 | 30.9 / 27.4 / 27.5 -> 18.0 / 14.4 / 14.7 | 31.1 / 27.4 / 27.6 -> 17.9 / 14.4 / 14.6 |
| 2 | NAV.F, B streaks / B disc (worst tenth) | 58.7 / 75.0 -> 43.0 / 55.4 | 59.4 / 73.6 -> 45.0 / 51.8 | 57.8 / 73.6 -> 42.8 / 54.1 |
| 2 | NAV.T in the jump (mean) | 23.1 -> 16.6 | 23.3 -> 16.5 | 23.3 -> 16.6 |
| 2 | NAV.F, overlay on: A (mean / worst tenth) | 38.9 / 58.4 -> 35.3 / 44.8 | 39.0 / 58.3 -> 35.4 / 45.0 | 39.0 / 58.4 -> 35.6 / 45.9 |
| 3 | HUD, E | 13.3 / 27.5 (unchanged) | 13.0 / 15.8 (unchanged) | 22.2 / 55.6 -> 15.5 / 16.4 |
| 3 | HUD, B disc / C / F (worst tenth) | | | 71.1 / 32.5 / 46.8 -> 1.8 / 18.8 / 35.4 |

The bytes these cost, as module images plus bss against `adda96210`'s:

- **Item 1 (SCR):** +198 image (the walk and the copy +151, the row
  routines split out, `nv_vdraw` -35) and +11 bss.
- **Item 2 (NAV):** +144 image (`nv_unit`'s memo +137, `nv_isqrt` +7; SCR
  carries the same +7) and +30 bss.
- **Item 3 (VP):** +119 image (`vp_latch` and `vp_unlatch` +72) and +5 bss.

The tightest machine's cache spare goes from 19,184 to 18,832 bytes, still
under `rrbudget`'s 24KB warning line, as it was before this pass.

**The seven scenes, `9058d488d`** (thousands of cycles: mean / worst 10% /
worst frame, frames a second; **bold** = the worst tenth past the budget,
397k Hercules, 318k CGA and VGA):

| scene | Hercules (lone, two pages) | CGA | VGA (mode 0Dh) |
|---|---|---|---|
| A overlay, turning among the markers | 254 / **481** / 501, 18.8 | 263 / **440** / 474, 18.2 | 240 / **401** / 459, 19.9 |
| B the jump: streaks | 250 / 382 / 443, 19.1 | 260 / **326** / 389, 18.4 | 238 / **327** / 352, 20.1 |
| B the jump: the growing disc | 380 / **414** / 414, 12.6 | 326 / **352** / 352, 14.6 | 290 / 307 / 307, 16.5 |
| C arrived at MERIDIAN, a phase | 421 / **438** / 455, 11.3 | 359 / **371** / 392, 13.3 | 302 / **348** / 371, 15.8 |
| D the dock approach, the large station | 435 / **457** / 463, 11.0 | 377 / **395** / 400, 12.7 | 366 / **406** / 429, 13.0 |
| E a fight in SYSTEM before a planet | 714 / **774** / 792, 6.7 | 597 / **649** / 670, 8.0 | 514 / **560** / 591, 9.3 |
| F the field near, the planet behind | 470 / **616** / 830, 10.2 | 411 / **535** / 700, 11.6 | 346 / **468** / 613, 13.8 |
| G the frame S opens the viewfinder in | **591**, 8.1 | **440**, 10.8 | **365**, 13.1 |
| G the viewfinder, first two frames | 934 / **1,604**, 5.1 | 798 / **1,382**, 6.0 | 854 / **1,510**, 5.6 |
| G the viewfinder, a prop turning | 272 / 292 / 295, 17.5 | 221 / 234 / 237, 21.6 | 211 / 267 / 283, 22.6 |

25 cells are over, against 27 at `adda96210`. Two left the list: B's
streaks on Hercules and B's disc on VGA.

**Still over, and by how much** (the worst tenth against the budget):

- **A:** Hercules +84k, CGA +122k, VGA +83k.
- **B streaks:** CGA +8k, VGA +9k.
- **B disc:** Hercules +17k, CGA +34k.
- **C:** Hercules +41k, CGA +53k, VGA +30k.
- **D:** Hercules +60k, CGA +77k, VGA +88k.
- **E:** Hercules +377k, CGA +331k, VGA +242k.
- **F:** Hercules +219k, CGA +217k, VGA +150k.
- **G's first two frames, at their worst frame:** Hercules +1,207k, CGA
  +1,064k, VGA +1,192k. This is still a frame of more than a million
  cycles. What is left in it on Hercules (per routine, traced before the
  last step, the word moves, took ~80k more out):
  - the page copy, ~400k;
  - page 0's puts, ~530k;
  - the glyph masks (`nv_gput`, `nv_mclr`), ~280k;
  - R3D's ~220k.

  More would want a view that is not drawn whole when it opens. That is a
  design question, not waste.
- **The frame S is pressed in:** Hercules +194k, CGA +122k, VGA +47k.
  This frame is not SCR's. It is R3D's first frame of the REFINERY prop:
  - xform is 360k on Hercules, 248k on CGA and 201k on VGA, against 32k
    on the frames after;
  - so the prop's guest-slot conversion (`r3_gload`, 11.6) costs ~325k,
    ~215k and ~170k here, far above the 60-75k measured at an arrival.

  Moving the conversion earlier needs the model id before any packet
  names it. That means a field in the packet or NAV's record, so an
  `RR_ABI` step and the reference's packet builder (`rrrender`/`rrsim`)
  with it. This pass did not take it.

#### 17.9.5 Measured (2026-12-07, the face-row and the clip): the scenes again, the gate and the refinery

A third table, on the tree after 11.3.3.2 (the row and the clip), against
`630049168` built with `rrbench.py snapref` and run through the same
scripts (`rrbench scenes`, and `RRNAVPLAN=props rrbench nav` for the props'
two rows, frame 577 traced and left out of both). The guest's blocks equal
the reference's every frame in every run. Thousands of cycles: mean /
worst tenth / worst frame; before -> after; **bold** = the worst tenth over
the budget (397k Hercules, 318k CGA and VGA).

| scene | Hercules (lone, two pages) | CGA | VGA (mode 0Dh) |
|---|---|---|---|
| A overlay, turning among the markers | 258 / **488** / 511 -> 258 / **488** / 512 | 267 / **451** / 486 -> 267 / **450** / 484 | 245 / **413** / 443 -> 245 / **417** / 472 |
| B the jump: streaks | 253 / 380 / 425 -> 253 / 376 / 414 | 262 / **333** / 397 -> 263 / **332** / 397 | 241 / **329** / 364 -> 241 / **326** / 368 |
| B the jump: the growing disc | 380 / **414** / 414 -> 378 / **407** / 407 | 325 / **355** / 355 -> 325 / **350** / 350 | 295 / **331** / 331 -> 290 / **324** / 324 |
| C arrived at MERIDIAN, a phase | 421 / **439** / 450 -> 420 / **439** / 456 | 355 / **370** / 400 -> 355 / **369** / 399 | 298 / **340** / 366 -> 293 / **323** / 353 |
| D the dock approach, the large station | 428 / **445** / 447 -> 428 / **442** / 443 | 382 / **396** / 400 -> 381 / **396** / 401 | 365 / **401** / 416 -> 356 / **398** / 431 |
| E a fight in SYSTEM before a planet | 720 / **764** / 776 -> 720 / **777** / 816 | 598 / **656** / 680 -> 599 / **657** / 687 | 517 / **570** / 608 -> 506 / **546** / 580 |
| F the field near, the planet behind | 472 / **630** / 834 -> 471 / **629** / 861 | 409 / **532** / 689 -> 410 / **534** / 696 | 347 / **468** / 646 -> 344 / **463** / 626 |
| G the frame S opens the viewfinder in | **595** -> **582** | **431** -> **442** | **362** -> **380** |
| G the viewfinder, first two frames | 944 / **1,624** -> 942 / **1,621** | 816 / **1,402** -> 796 / **1,376** | 857 / **1,500** -> 863 / **1,537** |
| G the viewfinder, a prop turning | 273 / 292 / 295 -> 273 / 293 / 295 | 220 / 235 / 239 -> 222 / 235 / 237 | 213 / 273 / 278 -> 212 / 271 / 278 |
| the gate, flown through (props) | 544 / **1,151** / 1,220 -> 531 / **1,086** / 1,141 | 476 / **946** / 1,010 -> 462 / **891** / 933 | 414 / **789** / 830 -> 387 / **702** / 727 |
| the refinery, 450 hu, turning (props) | 863 / **1,102** / 1,122 -> 816 / **1,023** / 1,039 | 800 / **939** / 942 -> 752 / **876** / 878 | 643 / **772** / 783 -> 579 / **696** / 736 |

No scene without a PERSP object drew more than before: R3D's own stages
are equal or lower frame for frame. Where a worst tenth or a worst frame
rose (E and F on Hercules, A and G on VGA) it is the HUD's or SND's frame
moving by a frame - E's dearest Hercules frame, 815k after and 756k
before, is the same R3D draw (653k, 649k) with the HUD's refresh (10k
before, 73k after) landing in it. VGA's C, D and E fell 3-24k at the worst
tenth: the planar cores' patched slopes, which every mesh takes.

**The refinery at 450 hu** (new in this table: the props' "refinery, 450
hu, turning", 31 frames, the second station's ring-shaped prop - a RING, so
FLT draws it PERSP like the lanegate, 11.3.3). Its frame on CGA, traced
(frame 1266, 942k before -> 876k after):

| stage | before | after |
|---|---|---|
| R3D's raster cores (433 face-rows, 567 -> 514 cycles a row) | 242k | 222k |
| R3D's PERSP arithmetic (6 clipped faces, 36.8k -> 30.8k each) | 221k | 185k |
| R3D's erase (`r3_fillbox`: its box is most of the view) | 65k | 65k |
| R3D's face and edge set-up, the rest of R3D (dust, xform, list) | 120k | 115k |
| VID's copy of COMPOSE to the card | 211k | 211k |
| FLT, the spine, NAV, SCR, SND, SHL, other | 83k | 78k |

So it is the gate's frame again: a clipped PERSP prop close enough to
fill most of the view, its cores, its clip, a whole-view erase and copy.
Over the budget by 558k (CGA), 626k (Hercules) and 378k (VGA) at the worst
tenth after this pass; the arithmetic and the row took 6-10% of it.

**Still over** (the worst tenth against the budget, after): A Hercules
+91k, CGA +132k, VGA +99k; B streaks CGA +14k, VGA +8k; B disc Hercules
+10k, CGA +32k, VGA +6k; C Hercules +42k, CGA +51k, VGA +5k; D Hercules
+45k, CGA +78k, VGA +80k; E Hercules +380k, CGA +339k, VGA +228k; F
Hercules +232k, CGA +216k, VGA +145k; the gate Hercules +689k, CGA +573k,
VGA +384k; the refinery as above.

### 17.10 Interactions

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* docking at a STATION by the offer opens the STATION screen (19.14), and LAUNCH leaves by `rrnav.launch` (`EVT_LAUNCH`, 19.8); H4 and H7.

**BUILT (`RR_ABI` 72, H7's dock and launch).** In a RUN, docking at a
STATION - the offer's Enter or a hail's REQUEST DOCKING, both through mode
`DOCK` - opens STN's STATION screen for THAT station: SCR's `nv_fdock`, on
the dock's first frame and before it draws anything, finds HERE a station
(`nv_dstn`), writes the link's `RRSL_STN` (its POI + 1) and `RRSL_HOLD` 2
and asks for mode `STATION` (paused: no row ticks; the cockpit kept, CKPT).
STN's open then brings the ship record up to the flight (`st_dock`, 19.18.6)
and writes the run's DOCK byte. Outside a run, and at a gate, the placeholder
screen stays. **LEAVE** (the menu's, or Esc) is the LAUNCH: STN applies a
refit (19.18.6), writes the link's **`RRSL_LAUNCH`** (the station's POI + 1),
clears the run's DOCK byte and asks for the save on the way out (`RRSL_SAVE`:
SHL's next `SYSTEM` frame, `RUN SAVED`); NAV's next TICK takes `RRSL_LAUNCH`
before its steps - `EVT_LAUNCH` (0, 7 | POI << 8) in FLT's ring, then
`rrnav.launch`: P the station's place, the nose turned along the line from
the light through it, the station the local object `LAUNCH_HU` (1 km) dead
BEHIND, half the top speed, `NM_AREA` with the station HERE, nothing
selected, the drive charged (`nv_launch`; NAV +280 bytes, SCR +63, SHL
+169 with 18.22's docked start). `regulus-dock` holds it on three adapters.

A POI's `action` byte indexes a table (`rrnav.INTERACTIONS`), six bytes a
row:

```
db cond       IC_NEVER 0, IC_AT_BODY 1 (arrived at the body), IC_NEAR_OBJ 2 (the local object
              inside `range` and the ship under `speed`), IC_ALWAYS 3
db range      hu / 16         db speed    the simulation's speed / 16
db prompt     the index of its word: DOCK, LAND, ENTER GATE, SCAN, SALVAGE
db screen     the screen it opens (0: none, it acts at once)
db handler    what the tick does when it is taken
```

While a row's condition holds, no enemy is in contact and the OVERLAY IS
OFF (Wave N6, the owner: with the overlay on the selection has the message
line, and Enter takes no offer), `NVF_OFFER` is set and the message line
shows `ENTER: DOCK HIGHDOCK`. Enter (bit 14, a
press) takes it. In Phase 2 every handler is one stub: the mode becomes
`DOCK`, NAV draws a placeholder screen in the view (17.12.1: the POI's
name, kind and faction, the interaction's own text), and Enter or Esc
there leaves - the simulation is to put the ship `LAUNCH_HU` (1 km) from
the object, facing away, at half speed (BUILT for a run's station, above;
the placeholder's own leave is where it was). `DOCK` is
offered inside `DOCK_HU` (300 m) under `DOCK_SPEED`. No tick runs on a
screen, so a recording does not see it; one that changes the run is an
EVENT in the recording (17.14). **A screen entered by a held key must not
leave by the same key's repeat**: it takes no key until it has seen a frame
with the queue empty.

### 17.11 NAV, the module (`apps/regulus/rrnav.asm`)

Id `RRM_NAV` 8, slot M2, class `RRMC_KEEP`. Six verbs: INIT, EXIT, INFO,
SELFTEST, `RRV_M_TICK` (AX = the input word) and `RRV_M_FRAME`. It lives by
the five rules of section 3.

**The services it needs - all exist**: `RRSV_MODEREQ` (a mode change at a
tick), `RRSV_SETINP` (the autopilot), `RRSV_KEY` (its own place in the
queue: 6.2), `RRSV_FREAD` at INIT (the data pack: 17.13; INIT answers
`RRE_READ` when it cannot), the glyphs in TABLES (its screens' text, 13.4; `RRSV_GLYPHS` at INIT until `RR_ABI` 34),
`RRSV_SEGAT` never (its map draws at `RRG_VSEG` and `RRG_VSEG1`, VP's own
second page), `RRSV_SNDCUE` for its refusals' tones (14.3; the rest SND reads off the NAV block itself),
`RR_SNDPOLL` inside a screen drawn whole. What is reserved and not built:
an offset file read (a pack over one read, Phase 3).

**Budget**: predicted 10.7KB of image and 1.5KB of bss, 50% of the slot
(tick 2.6, sky and nudge 1.4, frame 1.2, map 1.8, interaction 0.6, text
cells 1.2, tables and two systems 1.9).

**Wave N4's module** (9,685 bytes of image and 63 of bss: 39.7% of the
slot; the plan's 10.7KB counted the map, the dock screen and their text,
not built). DS is STATE throughout the tick and the frame - the blocks,
the system record and NAV's derived scratch `RRST_NPRIV` all lie there -
and ES this module's own segment for its tables (or SCENE while a packet is
written); the module's segment is taken from the verb's DS at entry
(`NP_OWN`), never through CS.

| verb | Wave N4 |
|---|---|
| INIT | `RRSV_TRACE` 'NV'; the pack's first record (KESTREL) to `RRST_SYS` and `nav_init`'s block, the area built whole - unless `RRDF_RESUME` finds a valid record ('RS'): the record, the block and the derived scratch stand |
| TICK | `nav_tick`, its steps in its order (17.7, 17.8 and its docstring), and the jump's sky a body a tick (cosmetic: a POI round robin, the destination on alternate ticks, into `RRST_NPRIV`); RRSNF_NEW with RRSNF_SYS pending: `nav_init` again and nothing else (FLT's setup, the same tick, then takes the block into the start state) |
| FRAME | the stub's keys (M, S, Esc, Enter as 17.11 of N1: the map, the dock and the panel are N6's); in `SYSTEM` and `JUMP` NAV's packet (`rrnav.nav_packet`, 17.9) and the message line (17.6) |

**Derived scratch, `RRST_NPRIV`** (512 bytes, outside every CRC): each
POI's TRUE sky from P (d, L, t: 10 bytes), its DISPLAYED direction (6), a
has-a-direction byte, valid for the P stored beside them (rebuilt from the
block and the record whenever P differs: any load); the AREA BUILD in
flight (the candidates, their drawn tangents and sort keys, the items as
placed, the candidate being placed and its passes left), valid for its own
P; the marker list a frame makes; the note's key, serial and clock.
**The area is built a STEP A TICK through the drop-out** (two POIs' skies a
step, then the candidates sorted, then one PASS - a check against the kept
bodies and at most one push - a step) and the rest at its last tick; the
block changes only there, so how the work is spread is invisible to the
state and to `nav_tick` *(checked: the guest equal to it tick for tick)*.
A load in the middle of a drop-out starts the build again.

**The report block** stays: 16 bytes at the image's end (the first of its
bss, as DBG's totals are), read by a host at `RRDB_SLOTSEG[M2]` :
`RRH_IMAGE` - dw TICKs, dw FRAMEs, dw keys taken, dw the last key, db INIT
ran, db `RRDF_RESUME` as INIT saw it, db the overlay flag, db last tick's
bits, db the mode at its last FRAME. N4's NAV keeps these (its "last
tick's bits" is the block's `keys`); its own bss follows them.

**Since `RR_ABI` 17 the screens are not NAV's** (17.21): NAV keeps the
tick, the packet and its markers, the message line and the backdrops
(10,674 bytes of image and 67 of bss, 43.7% of M2); the keys, the panel,
the hails, the map and the dock screen are SCR's, in slot M3. SCR keeps a
report block of the same layout at its own image's end (its FRAMEs, its
keys, the last key, INIT, `RRDF_RESUME`, the mode), and NAV's keys and
last-key words stay 0.

### 17.12 The panel: scans and communications

A PANEL shows more than the 20-cell message line can: a scan, a long
hail, later a mission's text. **There are two forms, and which one a
situation uses is a table** (the owner, 2026-12-06, from the prototype of
the plan's section 17: `tools/rrscanproto.py`, `apps/regulus/art/scantext.txt`).

| form | takes | while it is open |
|---|---|---|
| `RRPF_CONSOLE` 1 | the cockpit's lower console, compact | the 3D view runs; the scanner, the message line, the side bars and the portraits stay live; the simulation runs |
| `RRPF_VIEW` 2, the VIEWFINDER | the 3D view | no scene is drawn; beside the text a turning model, a phase-lit planet or a large portrait; the console stands as it was; the simulation is PAUSED (mode `PANEL`, 15.1) |

**Situation -> form** (`rrnav.SITUATIONS`, `RRPS_*`; a new situation is a
row, never a test in code):

| situation | form | flags |
|---|---|---|
| `RRPS_POI` 1: the overlay is on and the crosshair is over a POI - its info | CONSOLE | |
| `RRPS_SCAN_FIGHT` 2: a scan during combat - the enemy's class, pilot, hull, shield, weapons, cargo | CONSOLE | closes itself after 8 s, or at the next threat event |
| `RRPS_SCAN_DEEP` 3: a deep scan out of combat | VIEWFINDER | pauses |
| `RRPS_HAIL_STN` 4: hailing a station | VIEWFINDER | pauses |
| `RRPS_HAIL_TAKEN` 5: a hail the player ACCEPTED (C) - a pirate offering to be paid to go away | VIEWFINDER | pauses; may end in a CHOICE |

A hail never takes the screen unasked: it arrives as the message line and
a talking portrait, and C opens it. In combat the viewfinder is never used:
a scan or a comm cannot blind the player.

**One text source.** An entry is stored once, unwrapped, upper case in
13.4's glyphs: a name byte, then fields - a key byte and a NUL-terminated
value (at most 40 characters) - then one NUL-terminated paragraph (at most
240), then an end byte. Whoever draws it wraps it to its own box; the
console form chooses which fields to show. An entry is 140 to 230 bytes;
a system's POI text rides with its system record in the data pack (17.13),
never in VID.

**A choice** is data in the entry, not code: after the paragraph, up to
four OPTIONS, each a key byte with bit 7 set, its label, a NUL and one byte
naming its OUTCOME - an interaction handler's id (17.10). `RRSPF_CHOICE`
says an answer is owed; the answer is written to `RRSP_ANSWER`, the handler
runs at the next tick, and because it changes the run it is an EVENT in
the recording (17.14). **Built in Wave N6** as far as the panel goes: the
options are drawn as a list, Up and Down move the choice, Enter takes it,
`RRSP_ANSWER` is written and the OUTCOME byte acted on by NAV's FRAME -
`CLOSE` 0 (the panel down), `DOCK` 1 (the dock screen, 17.10), `PAY` 2 (not
built: `NO CREDITS YET` on the message line). No outcome changes the run
yet, so none is an event; the first that does owes 17.14 its event.

**The panel record** (`RRSP`, 1024 of SCENE): the OPEN entry and how to
show it. Its opener writes it and bumps the serial; serial 0 closes.

| offset | field |
|---|---|
| 0 `RRSP_SERIAL` | db 0: no panel |
| 1 `RRSP_FORM`, 2 `RRSP_SIT`, 3 `RRSP_FLAGS` | db the form, the situation, `RRSPF_CHOICE` |
| 4 `RRSP_LEN` | dw bytes of text |
| 6 `RRSP_PIC`, 7 `RRSP_PICID` | db what stands beside the text in the viewfinder: 0 nothing, 1 the packet's object (in `RRSNX_SUB*`), 2 a planet (the packet's backdrop), 3 a portrait; db the pilot |
| 8 `RRSP_COLS`, 9 `RRSP_ROWS` | db each, WRITTEN BY SLOT V at its SETUP: the console form's box in characters (0: this V draws none) |
| 10 `RRSP_ANSWER` | db the option taken, 0 none |
| 16 `RRSP_TEXT` | the entry, at most `RRSP_MAXTEXT` (496) bytes |

**Who draws - NAV, both forms (Wave N6; the owner's brief left it open).**
The panel is NAV's (slot M2, `apps/regulus/rrnavp*.inc`): it opens a form,
fills the record, draws it and takes it down; VID only stays out of its
way. VID had about 400 bytes left (VIDH at 87.4% of its slot), and a VID
that drew the console form would have needed its text engine, the wrap,
the options and the save in all three of its builds. So:

- **The CONSOLE form** (*the cockpit's part 2, 2026-12-07: the COMPACT
  SCAN, over the RIGHT block alone - 17.12.2 supersedes the places, sizes
  and counts in this paragraph and the boxes' table below*) is drawn by
  NAV's FRAME straight onto the card over
  the lower console's LEFT and RIGHT blocks (the layout's `LY_CL`, `LY_CR`:
  320x200 the blocks at bytes 0-13 and 25-39 of rows 152-192; Hercules
  bytes 1-32 of rows 256-327 and 56-87 of rows 252-337), on every page of a
  mode that flips. Before it draws, NAV **saves the blocks' card bytes** in
  MODELS above the text (`NVP_SAVE`, 6144: CGA 2,378 bytes, mode 0Dh 9,512
  for two pages of four planes, Hercules 10,112 for two pages; 10,240 there
  are) and sets **`RRSI_CONS`** (the byte after the NOTE's serial, inside the
  block VID compares). VID's instruments in those blocks are the LAST
  `RP_NBLOCK` (6) of its list (`rrpanel.blocks_last`: the speed and energy
  bars, the frame rate, the target's name and range, the rounds); while
  `RRSI_CONS` is set its round robin counts them out (`vid_cons`), so their
  pixels and caches stand still under the form. A mode set's FIRST PASS
  (`vid_dfill`, every instrument on each page) counts them out too, reading
  `RRSI_CONS` LIVE from SCENE when its round robin has not yet seen the form
  (2026-12-06, the owner's "if a scan is up, the speed indicator is drawn
  over it" after M and M back): the second page's first pass is the
  FOLLOWER's (`vid_follow`), which replays the leader's copy of the block -
  taken before NAV's frame put the form back up - and drew SPD, NRG, the
  frame rate and the target's fields over the form on every other frame,
  on VGA and Hercules (one page on CGA: never seen there).
  `tests/regulusnavkeys.py` (`form_round_map`) holds it on VGA: six frame
  ends after M and M back, both pages, all the form as it stood. At the close NAV puts the
  saved bytes back and clears the byte: card and caches agree again, and
  **no VID verb was added** - `RRV_V_PANEL` stays reserved, `RRSP_COLS` and
  `RRSP_ROWS` unwritten. The scanner, the message line, the side gauges and
  the portraits stay live: they are not in the blocks. The urgent WARN and
  LOCK texts lie in the right block, so any change of theirs - a lock, a
  missile - closes the form first (below). A mode set (F10's debugger, a
  return door) draws the cockpit afresh: NAV notices the geometry's
  generation and forgets the form without putting anything back.
- **The VIEWFINDER** is the mode `PANEL` (no tick): its first frame writes
  the picture's packet (`RRSF_EXT | RRSF_NAVX`, a new `RRSC_SEQ`, the
  window) - a model's, or an EMPTY one for a planet, a portrait or nothing,
  so R3D makes the window geometry and forgets the view's last frame and
  presents none of it again; its second frame draws the whole view - every
  row once, the gaps black - and, for a planet, the one packet R3D draws it
  from; then a model's packet every frame (a turn in 256 ticks, 7 s, SHL's
  title pose, at the size ceiling's 300 hu), the teletype and the talking
  mouth. The 20-cell message slot under the view (no HUD stage runs in
  `PANEL`) is written by NAV: `S:CLOSE  PGDN:MORE`, or `UP/DN  ENTER:CHOOSE`
  with options. S, C or Esc close it: the mode `SYSTEM` again, whose mode
  set puts the cockpit and the view back.
- **The window** (17.9's sub-window, as built - the prototype's places):
  320x200 view bytes 4 (CGA) or 2 (mode 0Dh) wide 24 or 12, rows 16-87 of
  the view (screen x 48-143, y 24-95); Hercules view byte 2 wide 22, rows
  16-135 (screen x 152-327, y 32-151).

**The boxes as built** (`nv_lyh`, `nv_lylo`; x in 8-pixel bytes):

| | Hercules (8x8 glyphs, 10-row lines) | CGA and mode 0Dh (the small font, 6-row lines) |
|---|---|---|
| viewfinder title bar | bytes 17-72, rows 16-27, 8x8 | bytes 4-35, rows 8-17, 8x8 |
| the fields, beside the picture | bytes 43-71: 29 cells x 12 lines = **348** | bytes 19-34: 32 cells x 12 lines = **384** |
| the paragraph and the options, paged | bytes 17-72: 56 x 6 = **336** a page | bytes 4-35: 64 x 6 = **384** a page |
| console form, left block | a title bar, then 30 cells x 6 lines | a title bar, then 28 cells x 5 lines |
| console form, right block | 32 cells x 8 lines | 30 cells x 6 lines |
| console form, in all | **436** characters | **320** |

The prototype's capacities were 805 (viewfinder) and 516 (console) on
Hercules, 630 and 248 in the small font: the built boxes keep the
prototype's places and give the paragraph its own full-width region, and
every entry of KESTREL fits one page. Labels are 9 or 10 cells
(`LY_LW`); a field's value wraps under its own column. The console form
shows the fields first and the paragraph after, to what fits; it has no
paging.

**The situation table, as built** (`rrnav.SITUATIONS` -> `nv_sit`: the form
of each `RRPS_*`; the code tests no situation for a form):

| situation | opened by | form | closes |
|---|---|---|---|
| `POI` 1 | itself: the overlay in effect (on, no contact, AREA) and the selection inside `COS_PICK` of the nose | CONSOLE | the selection leaves `COS_KEEP`, another is selected, the overlay goes; S or Esc put it away until the selection changes |
| `SCAN_FIGHT` 2 | S with an enemy in contact, in a system or a Skirmish (17.21): the enemy's CLASS entry, its HULL and SHIELD live | CONSOLE | the NEXT threat - a hit (`RRSX_PFLASH`), a missile or a lock on you (`RRSX_WARN`), your own lock (`RRSX_PLOCK`) that was not standing the frame before (one standing when S was pressed does not: in a fight one nearly always is, and the form closed the frame it opened, `RR_ABI` 19); the contact gone, 8 s (`NVP_CTIME` 291 ticks), S, Esc (in a system) |
| `SCAN_DEEP` 3 | S with a selection, out of contact: the POI's entry, its RANGE and DANGER live | VIEWFINDER | S, C, Esc |
| `HAIL_STN` 4 | C with no hail raised, here a station with a hail entry | VIEWFINDER | S, C, Esc, a choice |
| `HAIL_TAKEN` 5 | C with a hail raised | VIEWFINDER | S, C, Esc, a choice |

**"In combat" for the panel** is the drive's own JAMMED test - an enemy in
contact inside `ESCAPE_HU`, or a hit within `JAM_T` (`nv_engaged`): a
VIEWFINDER situation then opens as the CONSOLE form. The plan said "an
enemy in contact"; the owner's own example - a pirate offering to be paid
to go away, answered in the viewfinder - is in contact from the moment of
the interception (the enemy spawns 10 km out), and the simulation stands
still while the viewfinder is open, so it cannot blind a player who is not
yet fighting. S in contact is always `SCAN_FIGHT` (the console form) -
and, since 17.12.2, a SECOND S the enemy's full scan in the viewfinder,
asked for (`nv_pfull`): the simulation paused, the owner's S rule.

**The hails** (`nv_hupd`, cosmetic, NAV's bss): arriving at a POI with a
`TK_HAIL` entry - the flight's start counts as one - raises the station's
hail 2 s later (`NVP_HDELAY`); an enemy coming into contact (an
interception) plays the INTERCEPTION sting at once and raises the pirate's
hail (`KRAG_HAIL`) 1 s later. A raised hail is the HAIL sting and the
message line `<NAME> C:ANSWER` (NAV's note, over the offer and the
selection, under a refusal); it stands 15 s, or until answered, or until a
spool begins. A hail with a pilot shows the pilot's portrait - the ART's
`RRA_LARGE` record for the adapter and side when it has one, drawn 1:1,
else the small one DOUBLED (none is drawn yet: every `RRA_LARGE` entry is
0) - with its mouth talking (`talka`, `talkb`, 4 frames each) while the
text comes in as a TELETYPE (3 characters a frame, its options after it;
Enter shows all of it at once); a station's hail shows the station's
model turning. A scan appears at once.

**The text**: the TEXT part (17.13), an entry copied into `RRSP_TEXT`
with its LIVE fields first - a POI's RANGE (`nnnnK KM`, su / 10) and
DANGER (LOW to 24, MODERATE to 64, HIGH: its zone's), a ship's HULL and
SHIELD as `value/maximum` in a fight. The picture: a scan's from what it
is - a body's disc (`nv_vplanet`: the backdrop NAV's SYSTEM frame would
make of it, its phase from where you are, dead ahead in the window at a
tangent that fills it), a local POI's or a ship's model, a nebula none; a
hail's as its entry says.

**Fonts.** Hercules uses its 8x8 glyphs everywhere - on its pixels that is
already the small font. CGA and VGA use the cockpit's small font (NAV's
copy, `nv_sfont`, emitted from `rrpanel.SFONT` by `rrtext.py`) in every
panel and 8x8 for titles and the message slot. Colours by role (`nv_colh`,
`nv_colc`, `nv_colp`): labels cyan, values white, the title black on cyan,
the chosen option black on white, a risk in magenta (CGA) or orange.

**Large portraits** are DOUBLED from the small faces for now. The asset
format and the draw path let a purpose-drawn one replace a doubled one
per pilot with no engine change: the ART's header has a `RRA_LARGE`
directory, 6 words by [adapter][side], 0 absent (13.5); `nv_face` asks for
"the large portrait of side n", draws a present one 1:1 and doubles the
small one otherwise, and never knows which it got.

**How a pixel is written** (PERFORMANCE rule 2): a line of text is built
as a 1-bit mask in NAV's bss and put opaque, its blank cells with it - a
byte on Hercules, two through a nibble table on the CGA, a plane at a time
through the map mask in mode 0Dh; the gaps between lines and boxes are
black fills; nothing is filled under text. A teletype frame redraws only
the line its new characters are in. The two double writes are the
window's: its box is filled black before a planet or a portrait is drawn
in it (once, at the open).

**What it costs** - 17.20.

#### 17.12.2 The compact scan and the S rule (the cockpit's part 2, 2026-12-07)

The owner, in the cockpit's design rounds: *"nav/non-viewfinder scans only
take the right panel"*; the S key - *"First S if the smaller panel is
autodrawn... Second S if the first S brings up the smaller scan"*; and
*"we should be able to scan at 8km anyway"*. And his report on the
Hercules build (2026-12-07): *"Shield/Balance/Weapon on herc is drawing
over the scan after returning from the full scan. Also, that is redrawing
the whole screen - not just the viewfinder and mini-scan."*

**THE COMPACT SCAN** is the CONSOLE form, in the lower console's RIGHT block
alone: the TGT block (the target's name and range, the readout row: the
rounds, LOCK, the warning, the shared gauge). SPD, NRG and the routing - the
left block - stay live under every scan. Its box is rrpanel's own: the
right block's bevel is recorded as `formbox` where the layout draws it,
`rrpanel.form_box` asserts it is one box on every ship and adapter of a
layout (the eight cockpits' art differs, never the layout: 13.2.1), and
`form_bytes` (every 8-pixel byte the bevel touches) reaches NAV as
`rrnav.inc`'s `NV_CR*` - the message slot's one-source rule, so the box
moves with the panel. Part 1 moved the blocks 8 px in (16 on Hercules) and
2 down; NAV's boxes had stood at the old places (bytes 0-13 and 25-39 of
rows 152-192), a defect of `LY_MY`'s class. `LY_CL` is gone.

| | 320x200 (CGA, mode 0Dh) | Hercules |
|---|---|---|
| the box: 8-px bytes, rows | 24-38 (x 192-311), 154-194 | 54-85 (x 432-687), 252-337 |
| the title bar | 10 rows, 8x8 glyphs, 15 cells | 12 rows, 8x8, 32 cells |
| the lines | 4 x 30 cells (the small font, 6 rows) | 6 x 32 cells (10 rows) |
| the foot (the last line) | `S:FULL SCAN  ESC:CLOSE` (a Skirmish's `S:CLOSE`), the labels' colour | the same |
| cells drawn at the open | 15 + 150 = 165 | 32 + 224 = 256 |
| the save-under (`NVP_SAVE`) | CGA 1,230 bytes, mode 0Dh 4,920 (2 pages x 4 planes) | 5,504 (2 pages) |
| it was (both blocks) | 320 cells; CGA 2,378, mode 0Dh 9,512 bytes | 436 cells; 10,112 bytes |

`RRSI_CONS` counts the block's instruments out of VID's round robin
(`RP_NBLOCK` 5, was 7: SPD and NRG are live) and **WARN and LOCK** out of its
urgent pass (`RP_NUNDER` 2): the urgent order is HIT, ROUTE, WARN, LOCK
(`rrpanel.blocks_last` sorts by `in_block` - the instrument's first pixel in
the box - and asserts it, so a field the art adds to the block is counted
out with it). A fight's form still closes at the next threat (a lock, a
missile, a hit): the mock-ups' Form B, the readout row live under a
four-line form, is not built.

**What it shows.** A POI's: its fields, live RANGE and DANGER first, then
the paragraph, to what fits. A SHIP's (`nv_fsel`, `NVP_FSHIP`): HULL and
SHIELD live (value/maximum), WEAPONS, SPEED, THREAT - what the simulation
knows today; the class, faction and pilot are the full scan's. No field key
is shown twice in any flow (`nv_fseen`): the entry's own HULL and SHIELD
after the live ones are passed over, in the viewfinder too. Scanning has no
range gate - any ship in contact (an interception spawns 10 km out; the
checks scan at 8 km and at 200 m) - and the detail tiers beyond that are
not decided.

**THE S RULE** (`nv_kscan`):

| what is up | S |
|---|---|
| a compact scan that came by itself (a POI's: the overlay, the crosshair on it) | the FULL scan, in the viewfinder; the compact one STANDS under it |
| nothing, in contact (a fight) | the enemy's COMPACT scan (`SCAN_FIGHT`) |
| the fight's compact scan | the enemy's FULL scan (`SCAN_DEEP` of the ship, asked for by `nv_pfull`: a viewfinder in contact, the simulation paused in mode `PANEL`), the compact one standing under it |
| nothing, out of contact | the selection's FULL scan (`NO DESTINATION` without one) |
| a hail's console form | down |
| the viewfinder | closes it: SYSTEM, and the compact scan that stood under it is the panel again |
| a Skirmish (mode FLIGHT: no viewfinder there) | the compact scan; again: down |

Esc puts a compact scan away (a POI's until the selection moves). **The
compact scan STANDS through the full one** (`nv_chold`, `nv_hold`): its
pixels never leave the card, `RRSI_CONS` stays 1, the viewfinder's message
slot is saved past its save-under (`NVP_MSAVE` = `NVP_SAVE` + 5,632), and
the viewfinder's close (`nv_hrest`) makes it the panel again - its
situation, its record, a fight's 8 s counted from the close. A mode set
since (a DOCK outcome, F10) takes it: `RRSI_CONS` 0 and the block VID's
again (`nv_hdrop2`).

**THE HERCULES DEFECT, and the whole screen.** Two causes, both found by
driving it on MartyPC:

1. **The return was a MODE SET.** S in the viewfinder closed it
   (`nv_kpanel` -> `nv_vclose`: a SYSTEM request), and the same frame's
   `nv_fpanel` - the mode still PANEL, the form gone - closed it AGAIN: a
   second SYSTEM request, SYSTEM after SYSTEM, which `rr_setmode` takes as a
   mode entered from one that did not keep the cockpit (`RRMF_CKPT` is
   PANEL's, not SYSTEM's) and sets the video mode afresh. Every adapter,
   every return: the screen black, the cockpit composed and expanded, every
   instrument's first pass. `nv_vclose` now asks once a frame (the link's
   `RRSL_VBACK`, which it sets, is the token). With no mode set the CGA's
   view was left as the viewfinder drew it - R3D on one page composes and
   copies only what it draws - so `nv_vclose` puts the view black on a
   one-page card first, STN's `st_close` rule; on a paged card R3D makes
   both views black and whole itself (`r3_nvdoor`). That black is the one
   place a pixel of the view is written twice, once, at the close.
2. **PWR over the scan: the FOLLOWER.** After that mode set the POI form
   came back at once (the dwell held), and on a mode that flips VID's
   follower page replays the instrument its leader redrew the frame before
   (`vid_follow`, `vid_fdo`) - the routing, redrawn on one page before NAV's
   frame put the form up, was replayed onto the other over it. The CGA has
   one page (no follower); VGA's first frames did not meet it in the runs
   looked at. `vid_follow` now reads `RRSI_CONS` LIVE and replays nothing
   that lies under the form (an index in the last `RP_NBLOCK`, or the
   urgent ones' last `RP_NUNDER`) - and PWR is under no form now.

**Measured** (MartyPC 4.77 MHz, `flicker` over the 40 frames after S, a
POI's compact scan up and the full scan open; the 3D view runs throughout,
so its pixels are in every count - "changed px" is the sum over the frames):

| the full scan's return | frames that changed | changed px | worst transient | the transient pixels' box |
|---|---|---|---|---|
| CGA (WREN), before | 27 | 55,694 | 14,674 | the whole screen (0-639 x 0-198) |
| CGA (WREN), after | 11 | 11,720 | 32 | the view and the message slot (66-567 x 14-135) |
| VGA (ATLAS), before | 30 | 363,954 | 64,180 | the whole screen (0-639 x 0-397) |
| VGA (ATLAS), after | 7 | 25,420 | 52 | the view and the message slot (108-573 x 42-251) |
| Hercules (CORSAIR), before | 24 (rows 6-29 of the capture) | | 22,382 | the whole screen (0-703 x 2-349) |
| Hercules (CORSAIR), after | 9 | 15,509 | 523 | the view and the message slot (126-509 x 18-221) |

(The captures' x and y are the rendered raster's: 640 wide on 320x200, 400
rows on VGA.) The compact scan itself is never redrawn on the return. Bytes:
SCR +341 of image and +10 of bss (16,131 -> 16,472), VIDH +54 (8,349 ->
8,403), VP +54 (8,330 -> 8,384), VIDC +10 (8,019 -> 8,029: one page, no
follower); NAV 0.

`tests/regulusnavkeys.py` (`scan_return`: CGA, VGA - a POI's) and
`tests/reguluscockpit.py` (`scan_fight`: CGA, Hercules, VGA - a pinned
gunship 200 m ahead) hold the S rule and the return: no mode set (the
geometry's generation, `RRG_GEN`, as it was), the compact scan the panel
again, the lower console (navkeys) or the right block on every page at six
frame ends (cockpit, CGA and Hercules) as the compact scan drew it. With
`nv_vclose`'s once-a-frame test broken on purpose the generation moves and
both go red (CGA 6 -> 7, Hercules 2 -> 3, and the right block differs on
both pages at every frame end).

#### 17.12.1 The map and the dock screen (Wave N6)

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* a station's dock screen becomes STN's STATION screen (19.14); a gate's keeps this one. S on a near pod is the pod's scan (19.10).

**The MAP** (M in `SYSTEM`, out of contact; mode `MAP`, no tick): the
screen black, then the system from above - the zones whose danger is not 0
as dotted circles (a disc, a ring's two edges; a lane is left out), the
POIs by kind (the sun a star, a planet a block, a nebula a ring, a local
POI a hollow square), where you are a cross - beside a list of the POIs
(`+` here, `>` the choice) and, for the choice, its range in thousands of
km, the jump's time and the RISK of an interception on the way: the product
of the misses at its decision points (`rrnav.risk_pct`), worked out by
NAV's own `nv_stop`, `nv_jpos` and `nv_zone` on a copy of the block that is
put back. The choice is XORed onto the plot - a bracket and a dotted line
from you - so Up and Down redraw two list lines, the info and the
bracket. **J or Enter engages from the map** (Enter since 2026-12-06, the owner's ask; the key line says `J,ENTER:ENGAGE`): the choice becomes the block's
selection and the first tick back in `SYSTEM` gets a J in its input word
(the link's `RRSL_MJUMP` and `RRSL_MCHO`, 17.21, read by NAV's tick;
`RRSV_SETINP`: FLT records it). The choice becomes the
selection IN that tick, not in the map's frame, and as an EVENT
(`EVT_SELECT`, 17.14) written into FLT's ring ahead of the J'd word, so a
map-engaged flight replays (2026-12-06; `tests/regulusnavkeys.py` saves
one by keys and replays it); nothing else of the map touches a block. M or Esc go back
(the mode set puts the cockpit back). Every adapter, both pages of a mode
that flips; mode 0Dh's pixels through set/reset and the bit mask, the
controller put back at rest after.

**THE DOCK SCREEN** (17.10): the interaction's screen in the viewfinder's
frame - `DOCK <name>`, the POI's KIND and FACTION, and the interaction's
own text (`rrnav.IA_TEXT`: `DOCKING NOT YET AVAILABLE`, `LANDING ...`,
`GATE TRANSIT NOT YET OPEN`, `SALVAGE ...`) through the interaction table
(the POI's action -> its prompt -> its text); Enter or Esc leave, once a
frame with no key has gone by. Entered by the offer's Enter (17.10) and by
a hail's `REQUEST DOCKING`. The launch (`LAUNCH_HU`, facing away) is not
built: the ship is where it was.

### 17.13 Data on the disk, and the disk out

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* text beyond flight's goes in TOPIC parts read at a door into MODELS [6,144, 16,384), shared with the console form's save-under (19.11); H3.

**`SYSTEMS.RRD`** (`rrnav.pack_systems`, `rrnav.py pack`): a 16-byte head -
db 'RRSY', db version (1), db systems, dw the record's size (512), dw the
first record's offset, 6 x 0 - a 16-byte directory entry a system (its
8-character name, dw seed, db POIs, 5 x 0) and then 512 bytes a record,
zero-padded. `PACK_MAX` is 7 systems while a pack is read whole (4KB).
A system's panel text follows the records in a later version of the pack.

**The panel TEXT** (Wave N6, 17.12): `apps/regulus/art/scantext.txt`, every
POI of KESTREL, the three ship classes and the hails, converted by
`tools/rrtext.py` (its docstring is the format: `'RRT', 1`, an index by
(kind, id) - a POI's scan, a ship class, a station's hail, the pirates' -
then the entries; `--selfcheck` reads every entry back and checks every POI
and class has one) into the package's LAST part (28), which the spine reads
AT THE DOOR into MODELS (`rr_artld`'s second asset; a failed read leaves
no mark, and NAV opens no panel - nothing else fails). 2,997 bytes today,
4,608 at most (6KB less the loader's room); the console form's save-under
lies above it. Per-system text: the index's POI ids are KESTREL's; a
second system's text is a second part or a longer one, read at the same
door. NAV's labels and the small font ride in NAV's image (`rrtext.inc`).
*As built (G3, 18.9):* the index's POI ids are still KESTREL's alone, and
they are looked up only while the record's head byte 9 (GENVER) is 0. A
GENERATED system's scans and station hails are no index rows: they are
built from the `TK_TPL` rows the same part now carries (4,455 bytes of
4,608), and the part's 6KB in MODELS (`RR_TEXT_MAX` 6,144 with the
loader's room) ends where the console form's save-under begins.

**It is read at the door, never inside a bracket** (6.3). As built (Wave
N4) the pack RIDES IN NAV'S IMAGE (`rrnav.py emit` packs KESTREL into
`build/rrgen/rrnav.inc`, 544 bytes): the image is read at the door as a
part of the package, so its read is the door's, K5 included, and INIT
copies the current system's record to `RRST_SYS` with no file of its own -
no read inside any bracket on any kernel. A pack too large for the image,
or one a generator writes, is `RRSV_FREAD` at INIT (`RRE_READ` when it
cannot); the pack is the format either way. Changing system (Phase
3) is at a gate, where a return door is natural.

**Loading can fail, and that is K5** (6.1): INIT answers `RRE_READ`, the
door says `Insert the Regulus disk`, and the next Enter tries again - into
the same flight when it was a return door. With `RRDF_RESUME` set NAV's
INIT reads nothing it already has: the record at `RRST_SYS` is valid (its
'RS' and version) and stands.

### 17.14 Recordings: `.RRC` format 2 (Wave N2)

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* events 5 `EVT_ROUTE`, 6 `EVT_PSTAT`, 7 `EVT_LAUNCH`, 8 `EVT_POD`, 9 `EVT_PICK` (19.8).

Nothing old is kept: the demo recording and the tests' are regenerated.

Built in Wave N2: `rrsim.record`, `parse_rrc` and `play` are the format
and the reference reader; SHL's F9 writer and its attract demo the guest's.

- **One stream across every mode.** A record is still (db hold 1..255, dw
  input word); FLT appends it in `SYSTEM` and in `JUMP` (Wave N4: FLT ticks
  in both rows, 17.7) - the word FLT flew by, after NAV's substitution.
- **The head** is format 1's 32 bytes with `fmt` 2 (the magic stays
  `RRC1`), `RR_SIMVER` (8 then, 14 now: 10 the area things, 12.10; 11
  Wave N6's SYSTEM rules - 10 was written in this document but never set
  in `rrsim.py` until 2026-12-06; 12 the overlay off out of subspace,
  17.6; 14 the grace after an interception or an abort only, 17.8), the start state's length 512, and in its six
  spare bytes: dw the system record's length (0: a Skirmish), dw its
  CRC-16, 2 x 0. The scenario word is player << 8 | enemy, the enemy 0FFh
  for a flight begun with no enemy (a `SYSTEM` flight).
- **The start state** is 512 bytes: `STATE[0 .. 512)` at the segment's
  start, the simulation block and the NAV block where they lie and the
  gaps 0 (`rrsim.pack_start`).
- **The system record** follows it when its length is not zero, so a file
  replays with nothing else. Wave N4: `rrnav.record_system` writes a
  SYSTEM flight's (from FLT's words: the recorder's ring) and
  `rrnav.play_system` replays it, every tick NAV's and then FLT's - and
  asserts that NAV hands each recorded word back unchanged. **SHL's F9
  writes it** since Wave N6 (`sh_save`: a scenario whose enemy is 0FFh,
  `RRST_SYS` with its 'RS', 16 + 24 POIs + 8 zones + 16 tables bytes, its
  CRC-16 in the head; `sh_sbuf` grew `RRSY_MAX`).
- **A checkpoint** is the record (0, CRC) after every 256th tick, the CRC
  of 17.7 - the FIRST hold-0 record once the tick count reaches a
  multiple of 256.
- **An EVENT** is a record of hold 0 that is NOT that checkpoint - at a
  tick that is no multiple of 256, or after the checkpoint at one that
  is: (db 0, db id, db length) and then `length` bytes, applied before the
  next tick. (The plan said hold 0 was free; it is format 1's checkpoint.)
  Two ids are defined. **`EVT_SPAWN` 1**, 10 bytes, a spawn record
  written into the NAV block - what NAV's tick will write at an
  interception (N5), recorded so by a HOST that injects one (the tests;
  `rrsim.py system`). **`EVT_SELECT` 2**, 1 byte, a POI made the NAV
  block's selection - THE MAP's J (17.12.1): the choice is made in a frame,
  so the stream carries it. The guest writes it: NAV's tick, at
  `nv_mjump`, sets `NVB_SEL` and puts a record of hold 0 and word
  `EVT_SELECT | POI << 8` in FLT's ring (none when the ring is full: a
  fresh segment's start state then has the choice); FLT's `fl_rec` never
  merges a tick into a hold-0 record; SHL's F9 writes one as (0, 2, 1,
  POI) - four bytes for the ring's three, so `sh_sbuf` grew `RRSR_MAX`.
  Music is not an event: SND's song is no part of the simulation. SHL's
  demo player skips no event (its recordings are Skirmishes and have
  none).
- F9 works in `SYSTEM` and `JUMP` because SHL's FRAME is a stage of both
  (run: 17.17); the larger start state rides in SHL's file buffer
  (`sh_sbuf` already had `RRST_SIMMAX` for it).

### 17.15 kern_mega

| item | on kern_mega |
|---|---|
| slot M2, the cache's second row | rows of the one launch carve: no new claim; their words are in `rr_segd` and `rr_rlist`, and M2's code selector in `rr_segc`, as every row's |
| NAV | section 3's five rules: no kernel call, nothing through CS, segments from the context block at the moment of use; its screens draw through `RRG_VSEG` and `RRG_VSEG1`, never a sum |
| loading NAV | a copy out of the cache in every kind of bracket |
| a cache miss | the return door (7.4), the one path on every kernel |
| the directory, eviction, closing a row up | at the door and by `RRMB_EVICT`: copies inside the cache's own rows through their words as they are then - selectors at the door, paragraphs in a real-mode bracket |
| the system's record, the data pack | read at the door (INIT), never inside the bracket |
| the key queue's two readers | told apart by the caller's DS against slot M2's word, which is M2's selector or its paragraph as the bracket is |
| the save | the deferred write (5.2); a return door writes it before its loads reuse the slot |
| the door's own segments | taken afresh before every bracket: a real-mode bracket leaves its copy's paragraphs in them (6.3) |
| verified | Bochs, a real-mode bracket: 6.3's last bullet. Not yet: a protected-mode bracket, 86Box's 286, the session through a real jump (there is none) |

### 17.16 The tunables, the decisions, and what each wave owes

`python3 tools/rrnav.py tunables` prints every constant with the decision
it carries. The owner's answers of 2026-12-06 (the plan's section 18) and
where each is a constant:

| decided | constant |
|---|---|
| a jump is 4 to 10 s by distance | `JT_MIN`, `JT_MAX`, `JT_SH` |
| no steering; J aborts | the rule of 17.8 (no constant: the view is locked) |
| the full-screen map on M: wanted, after the overlay, the jump and interception | mode `MAP`; Wave N6 |
| six squares, every POI reachable | `MAX_MARK`; the proof of 17.6 |
| the POI under the crosshair shows its info; a scan key; two panel forms by situation | 17.12, `rrnav.SITUATIONS` |
| latched selection, the ship turns itself | `COS_PICK`, `COS_KEEP`, `COS_STEAL`, `JT_SPOOL` |
| escape beyond 2.5 km with a 3 s spool - and tunable | `ESCAPE_HU`, `ESCAPE_SPOOL`, `JAM_T`, `CHARGE_T` |
| scale: a first pass, judged by seeing it | `T_*`, `ZSH`, `ARRIVE_HU`, `BIG_SCALE` |
| planet phases | `RRSB_PHASE` (17.9) |
| more backdrop kinds later, none now | `RRBD_SPHERE_MAX`, `RRBD_MODEL` |
| the disk-out prompt in this round | 6.1 (built), 17.13 |
| open space is an area anywhere; stations are local objects; two classes of prop | 17.1, 17.4 |

**What this section hard-codes that a later answer could touch**: `J`,
`N`, `M`, `S`, `C` and Enter as the keys (a row of `rr_keys` or of NAV's
key table each); the input word's bits 12-14; three POIs a tick in the
selection's round robin (the `zs` cache is 16 words: a 17th POI is a
format change); `MAX_MARK` under `RRSNX_MAXMARK` (8); one local object an
area; the system record's 512 bytes and 16 POIs.

**Owed by the waves that follow** (found while building N1):

- **N2 (FLT, `rrsim.py`)**: DONE (17.18) - INIT honours `RRDF_RESUME`;
  `W`, the enemy-present flag and the local object in the block (320
  bytes); the checkpoint over both blocks; the spawn read from the NAV
  block; `.RRC` format 2; bits 12-14 masked. NOT done: `rrring.inc` (one
  user until N4: 17.7), area items as general directions (plan 4.7: the
  area instance is NAV's, N4, and FLT reads its `item`s then), the worst
  tick under 13,000 (17.18; the owner accepted ~14.2k, 12.5.3).
- **N3 (`rrrender.py`, R3D)** - DONE (17.9, 17.9.1): `RRSF_NAVX` through
  `r3_draw.exo`'s door, the marker primitive, streaks, `RRSOL_BIG` with its
  growth, `RRSB_PHASE`, the sub-window; `rrrender.pack_navx`. Owed to N4:
  NAV writes the extension (`rrnav.navx_markers` is the marker list's form,
  `rrnav.jump_move` a first choice of a jump's `RRSC_MOVE`) and a SYSTEM
  packet's planet phase (`rrnav.backdrop_of`); to N6 or the panel's owner:
  the viewfinder's packet (17.9's form). The guest model slot for props
  (the plan's 9.5) is N7's.
- **N4 (NAV, SHL), with N5's interception** - DONE (17.19): `nav_tick` as
  ONE reference function (its docstring the order), the guest equal to it;
  the local object written at an arrival from the POI (a prop's model id
  drawn as the station until N7's props, 11.6: `MDL_MAX`, 29 since); SETUP's SYSTEM choice;
  `rrnav.py emit` (and the packed systems) in `make regulus`; the zones,
  the decision points, the spawn, the long spool and its reset, the resumed
  jump. `rrring.inc` is NOT made and not needed: FLT ticks and records in
  `JUMP` too (17.7). Owed onward: SHL's F9 writing the system record
  (17.14); the map, the dock screen and the interaction's launch (17.10:
  the mode `DOCK` is entered and left, the ship is not moved); NAV's tones
  beyond the refusal's (N6; done since, 14.3); the scanner's dot on the selection (N6); the
  marker box (17.19's finding, N3's): a square round a large disc is
  erased and presented as its whole box.
- **N6** - DONE (17.12, 17.12.1, 17.20): the panel, both forms, by
  situation, with its text (the TEXT part), its choices and hails; the map;
  the dock screen; the INTERCEPTION's and the HAIL's stings raised by NAV;
  the scanner's dot on the selection; the jump's countdown; F9's system
  record; the cockpit's TGT well dark with no target and the SPD bar's
  REVERSE; the owner's first-look items (the offer with the overlay off;
  nothing hops at a jump's ends). NAV's tones (DONE 2026-12-06, 14.3: a
  tone a refusal, the spool, its giving up, the speaker's departure and
  a rate-limited selection tick, `RR_ABI` 21). NOT done: the dock's launch; a choice's outcome that
  changes the run (and its event); the map's selection in a recording (an
  event); NAV over 75% of its slot - the screens (8.9KB) should move to a
  module of their own (X2 grown, or a split) before N7 adds to NAV.
- **N7, the props** - BUILT (11.6, 12.11; `RR_ABI` 23, `RR_SIMVER` 13):
  the PROPS part read into MODELS at the door, R3D's guest slot in all
  four builds, the props' own bumps and the lanegate's ring, KESTREL's
  belt, gate, beacon and REFINERY drawn as their props; `regulusprops`.
  NOT done: a generated system's STATION variants (18.7, GENVER); the
  gate's facing from a lane and its crossing's accounting (Phase 3); a
  wreck POI in KESTREL (none is authored). *Since: the station variants
  are GENVER 2's (18.7) and the gate faces its lane (18.23.1); K5's
  "insert the Regulus disk", once listed here, was built in N1 at the door
  (6.1, 17.13).*
- **DBG**: its stage table times five FRAME stages one by one and `SYSTEM`
  has six: the sixth is added to the fifth's figure.

### 17.17 Measured (Wave N1, 2026-12-06)

MartyPC, the 360KB disk, `os8088_5150_cga_gla`, `os8088_5150_herc_gla` and
`os8088_xt_vga` (mode 0Dh), one session each, every wait on the guest's
own counters, the same on all three:

- the door: `TITLE`, `RR_ABI` 10, seven parts read, the cache holding this
  machine's modules in row 0 (7.4's table), slot M2 empty on the title and
  in `FLIGHT`;
- `SYSTEM` by the mailbox: NAV copied into slot M2, its INIT's trace, its
  TICK and FRAME counting, 10 crossings a frame at 3 ticks a frame (the
  budget for the row is 20), no part read;
- the keys: N flips NAV's flag and again (bit 12); J to `JUMP`, where NAV
  ticks alone, **F9 saves** (`FLIGHT SAVED 00`) and **F1 flips the
  interlace** with its NOTE; J back; M to `MAP` and back (the cockpit set
  afresh); Enter to `DOCK`, Esc back (and SHL does not take that Esc); S to
  `PANEL` and back; every new mode entered and left by the mailbox as
  well; F10 in and out in `SYSTEM`;
- a forced miss: NAV unloaded and evicted (a PIN module's eviction is
  refused), `SYSTEM` asked for - `RRE_AGAIN`, one part read, the second
  bracket in `SYSTEM` with NAV's INIT having seen `RRDF_RESUME`: 1.57 s on
  CGA, 1.85 s on Hercules, 1.90 s on VGA;
- K5: the same miss with the package's file name made wrong in memory - the
  door fails with `RRE_READ`, the toast, the window, `RRDF_RESUME` kept; the
  name put back and Enter: straight into `SYSTEM`, 1.4 to 1.8 s;
- Esc from `SYSTEM` to SETUP (SHL's), out, every slot empty; the second
  door reads nothing.

The cache under pressure and the door's times are 7.4's; kern_mega is
6.3's. Host: `rrnav.py --selfcheck` (11 groups), `t_regulus_budget` (the
gate's second reader, with the cache's red arms). **Also found**: at
`RR_SIMVER` 7 the block is 287 bytes, an odd number, and SHL copied it as
`FSIM_SIZE / 2` words in two places - F9's file lost its last state byte
and its stream began a byte early (every save failed to replay), and the
attract demo's start state lost a byte. Both copy bytes now; a save made
after Enter was held into the flight (bit 14 in its first records) replays
(`381 ticks, 1 checkpoints: OK`).

**Not run**: any of 17.3 to 17.10 on a guest (none is built); a
protected-mode bracket; 86Box; an EGA; a miss on a machine whose disk
really is out; the return door in the middle of a real flight that
continues (FLT restarts: N2).

### 17.18 Measured (Wave N2, 2026-12-06)

MartyPC, the 360KB disks, `tests/regulusflight.py` on `os8088_5150_herc_gla`
and `os8088_5150_cga_gla`, every wait on the guest's own counters, the host
stepping the simulation (`RRMB_HOST`, `RRMB_STEP`), the same on both:

- a Skirmish (fighter v gunship, seed 7), 300 scripted ticks: both blocks
  equal to `rrsim` after every step, FLT's tick-256 checkpoint (now over
  both blocks, 28 ticks to work out) equal to `rrsim.checksum()`;
- `SYSTEM` by the mailbox, a SYSTEM flight set up (`RRSNF_SYS`): both
  blocks equal to `rrsim.new_system`; NO-ENEMY FLIGHT, the station pulled
  to 350 m, 175 ticks of thrust, turns, a beam at nothing and a flare - the
  BUMP (pushed out, stopped) asserted, the blocks equal after every step,
  FRAME's packet equal to `rrsim.frame_objects` (object 0 the held place,
  object 1 the station, the PLANET area's backdrop) and `RRSIF_NOTGT` set;
- THE RETURN DOOR mid-flight: slot M2 unloaded, NAV evicted, `SYSTEM`
  asked for - `RRE_AGAIN`, the bracket left and entered again - and the
  flight CONTINUED: the guest's blocks equal to the reference advanced by
  the 4 (Hercules) and 4 to 8 (CGA) ticks the clock ran with no key in
  between (before N2 FLT's INIT set a new fight up there);
- a spawn record poked into the NAV block (a gunship, `intercept_spawn`'s
  place 9.3 km out): taken by the next tick, the fight stepped 190 ticks
  equal; then the ARBITER walked through its states packet for packet
  (`LLLLLBB---------`: the station drawn at the fight band's size, the
  backdrop, neither in view), each packet equal to `frame_objects`.

The glass (`RFSHOTS`): the station and the planet behind it in no-enemy
flight, the gunship spawned ahead with the TGT side lit. **Found**: VID's
derived message line says TARGET SHIELDS DOWN in no-enemy flight - it reads
the enemy's shield (0) and not `RRSIF_NOTGT`; the cockpit's is the fix
(13.1). **Also found**: a test that pokes `L` without `lrange` gave FRAME an
L its range did not describe, and the arbiter's IDIV overflowed (a divide
fault on an 8086); the cosine is clamped since (12.8) and the test writes
the two together.

**What it costs** - `tools/rrbench.py`, the 6.5 bench on CGA, the `4
PLNTS` area (6), two ticks a frame, the base commit's tree against N2's
(thousands of cycles, mean / worst tenth):

| | before N2 | N2, a Skirmish | N2, no enemy | N2, no enemy, the station at the enemy's place |
|---|---|---|---|---|
| 2 sim ticks | 20.3 / 23.9 | 21.5 / 24.4 | 11.7 / 11.7 | 13.5 / 13.9 |
| W1.FRAME | 13.7 / 18.3 | 13.4 / 18.1 | 10.9 / 12.2 | 12.1 / 13.0 |
| W2.DRAW | 190.5 / 263.9 | 203.0 / 223.4 | 82.4 / 145.4 | 182.7 / 198.5 |
| a frame | 363.7 / 469.7 | 363.9 / 470.2 | 149.5 / 242.8 | 311.0 / 403.8 |

Frame by frame (the same deterministic fight) N2 costs a Skirmish +1,089
cycles the two ticks (median +1,101): the tests of 12.8, not a rule. No
enemy saves 45% of the tick (9.7k a frame) and 2.5k of FRAME; the rest of
the frame's saving is R3D's, with no mesh to draw. `rrsim.py ops` (the
model, 12.8): no enemy, the station ahead, 2,633 cycles a tick mean, 5,596
turning, 9,156 at worst.

**The worst tick is NOT under 13,000** (N2's item 6). The model's worst is
15,608 (phase 1, four missiles; phase 2 mixed, 15,448): 12.5.2's 14,492
plus the W turn FLT always paid and the model never billed (+1,116). All
three phases are within 200 cycles of each other, so moving work between
phases buys nothing; what dominates is ONE player turn with four live
slots - twelve rotations, three more for `W` - beside the enemy's view or
seekers. What it would take (2,600 cycles):

| lever | saves (the model) | costs |
|---|---|---|
| `W` as two vectors, `WZ` = `WX` x `WY` worked out by FRAME and NAV | ~370 a turning tick | 6 multiplies a FRAME; NAV's `view_z` 3 more a POI |
| `W` turned by `rot2` (two shears, as a slot's velocity) | ~370 | a 1-degree wobble of every backdrop against the enemy |
| the slots kept in the WORLD frame, never turned | ~2,300 a turning tick | every hit test and FRAME line turned into the player's frame: ~1,600 a tick with two slots moving - net ~700 |
| three live slots, not four | ~800 | a fight with fewer shots in the air (a rule the owner sees) |
| three held axes paid on two ticks of three | ~1,500 on one tick of three | the three-axis turn rate falls by a third (a rule the owner feels) |

The first three are honest and together ~1,400: about 14,200. Under
13,000 needs one of the last two, which change what the player sees or
feels - the owner's decision, not a wave's.

**The decision and what came of it** (2026-12-06): the owner chose the
restructure ("Optimizing for 14.2k seems fine for now"). 12.5.3 is the
account: the first three levers do not pay (the first two cost FRAME and
NAV more than they save, or move the backdrop; the third costs more
multiplies than it removes), the model's worst was really 16,556 (a
gunship player), and the cost rules that changed no bit took it to
**15,984** - 20,108 to 20,448 measured, from 20,727 to 22,857.

**Not run**: a protected-mode bracket; 86Box; VGA (VP, mode 0Dh) - the
packet is VID-independent and the planar R3D draws the same object list,
but no N2 row ran there; F9 in `SYSTEM` (17.14's writer is unchanged but
for its sizes - the demo, its reader, replays: `t_regulus_sim`); NAV's
arrival writing the local object (N4).

### 17.19 Measured (Wave N4 with N5's interception, 2026-12-06)

**Equal to the reference.** Three instruments, every one against
`rrnav.nav_tick` (and `rrsim.tick` for FLT) and `rrnav.nav_packet`:

- **The module under an 8086 on the host** (unicorn, FLT's tick taken from
  `rrsim`, a host harness of the wave's): 48,000 fuzzed ticks over twelve
  seeds - turns, thrust, fire, N, Tab, J, Enter at random - the blocks and
  the word out equal after every tick, and NAV's FRAME's backdrop and marker
  list equal to `nav_packet` after every tick (39,000 SYSTEM frames, 8,700
  JUMP frames, 59,000 markers); departures, aborts, arrivals,
  interceptions, refusals and a dock among them.
- **The game on MartyPC** (`os8088_5150_cga_gla`, `os8088_5150_herc_gla`,
  the 360KB disks, the host stepping by the mailbox): one session through
  every scenario - the overlay on; the nose put on each of KESTREL's ten
  POIs from HIGHDOCK in turn, the selection that POI ten times of ten and
  its square in NAV's packet each time (the reach proof, live); Tab to
  GORSE, J, a 40-tick spool, a 276-tick jump, the arrival with GORSE pinned
  at its drawn tangent 1,021; REFINERY: the local object a station 3 km
  ahead; SHOALS with the generator's seed set so a decision point
  intercepts: the drop-out, a fighter 19,630 hu (9.8 km) out, N refused
  (`NAV OFFLINE`), thrust away, J's long spool (109 ticks) to the end, the
  jump resumed toward SHOALS and the arrival; LANEGATE aborted 100 ticks
  in, open space with an area of two items. 374 steps, the two blocks equal
  after each, and 17 of NAV's packets equal on both adapters.
- **A recording**: the recorder's ring of that session from the seed on
  (1,155 ticks: flying, the spool, the jump, the interception, the fight,
  the escape, the resumed jump, the abort) written as an `.RRC` format 2
  with KESTREL's record (`rrnav.record_system`): `rrnav.py play` replays
  it, four checkpoints and the final CRC, on both adapters' files; its last
  state is the guest's.

**By keys** (the owner's way in, on CGA, Hercules and VGA - mode 0Dh):
the title, SETUP's area row to KESTREL, Enter: the station ahead, MERIDIAN
behind it; N: the squares, the selection doubled, its line on the message
line; a turn; Tab to GORSE; J: the spool, the streaks, the planet growing to
a full disc; the arrival with `ENTER:SCAN GORSE`. On VGA and Hercules the
real clock's generator INTERCEPTED that jump (a raider 8 km out, the TGT
side lit, the overlay off) - the game's own odds, by keys.

**What it costs** - MartyPC's cycle counter at breakpoints round NAV's two
verbs and at every frame's end, the game running on its own clock (CGA;
VGA and Hercules within 5% of it for NAV's verbs), thousands of cycles:

| | NAV tick | NAV frame | a frame (its ticks) |
|---|---|---|---|
| SYSTEM, overlay off | 2.3 | 12.8 | 317 (2.4) |
| SYSTEM, overlay on, still, MERIDIAN filling the view | 8.5 | 43.0 | 420 (3.2) |
| SYSTEM, overlay on, turning | 8.6 (12.2 at worst) | 56.0 (71.0) | 313 (2.5) |
| the spool | 11.5 | 62.3 | 264 (2.0) |
| a jump, streaks | 11.5 (20.7) | 50.0 (65.2) | 256 (2.0) |
| a jump, the disc large | 12.0 (21.0) | 22.5 (44.3) | 265 (2.0) |
| a drop-out (the area a step a tick) | 8.7 (9.7) | - | - |

Against the plan's predictions (10.2): the selection sweep is 6.2k a tick
over the overlay-off tick, not 2.4k (three cosines are 2k of it; the best
of eleven, the rule and Tab's latch the rest); a jump tick 11.5k with
FLT's own tick in it (NAV's part about 7k, against 6.0k); the area build's
worst TICK 9.7k - the build is spread a pass a tick (17.11), where one
candidate's seven pushes in one tick were 97k (measured, then split); the
overlay's frame 43-56k against 26k predicted (the marker list's six
projections and the backdrop NAV now writes, 12.8k of it with the overlay
off). **The bad scene is over**: the overlay on with MERIDIAN filling the
view is 420k on CGA (318k a frame at 15 fps), turning 313k. Of the 103k
the overlay adds, R3D's markers are about half - and **a square round a
large disc costs its whole box**: R3D erases and presents a marker as ONE
rectangle (`rrrender.marker_lines`'s box), so a doubled square of half
40 round a planet copied the planet's area twice a frame. `MARK_DISC_MAX`
(16, was 40) caps it (a tunable: the square no longer encloses a disc
larger than that), and N3's renderer could list a square as its four edges
instead. The other levers are the plan's 10.3 (fewer squares; squares on
alternate frames) - the owner's choice: six squares stand.

**Also changed by the measurement**: an ARRIVAL set the video mode afresh
(`SYSTEM` is a `RRMF_VSET` row): a 1.7-million-cycle frame, a third of a
second, at every arrival. `RRMF_CKPT` (16) on `JUMP`'s row - its frame kept
the cockpit - skips that; an arrival's worst frame is now 439k, the drop-out
and the area.

**Found, and fixed in the cockpit**: VID said TARGET SHIELDS DOWN in
no-enemy flight (17.18); it now honours `RRSIF_NOTGT` - no target, none of
the target's lines (rrvidhud.inc, +11 bytes of VIDH: 87.4% of its slot).

**Not run**: kern_mega (a real-mode or a protected-mode bracket: nothing
in NAV reads a file or adds to a segment, its pack rides in its image -
17.13 - and its tables are read through its DS, but no session ran there);
86Box; an EGA; the map, the dock screen and the launch (N6); SHL's F9 with
the system record (17.14).

**A Skirmish pays no navigation** (5.4; `rrbench.py offcost`, this tree
against the N3 merge f95718ff6, frames 20-23 of the planet scene stepped
instruction by instruction on CGA, Hercules and VGA): NAV runs not one
instruction there (no Skirmish row names slot M2; `JUMP`'s row and the
spine's `RRMF_CKPT` test are not reached). The gate names three routines
over its 20-cycle line, all the COCKPIT's and SHL's fixes of this wave, not
navigation: VID's `vid_derive` +52 to +58 cycles a frame (the
`RRSIF_NOTGT` test and the target lines' skip, 17.18's finding) and SHL's
`sh_notet` -4 (its own serial's compare). A Skirmish frame is 300,000
cycles and more; those 60 are VID's to keep or to move behind its JNE.

### 17.20 Measured (Wave N6, 2026-12-06)

MartyPC (`os8088_5150_cga_gla`, `os8088_5150_herc_gla`, `os8088_xt_vga`
mode 0Dh), the 360KB disks, BY KEYS from the title (SETUP's area row to
KESTREL, Enter), the game on its own clock, cycles at breakpoints round
NAV's verbs and at every frame's end. Thousands of cycles.

| | CGA | Hercules | VGA |
|---|---|---|---|
| the viewfinder's OPEN (its second frame: the view drawn whole; NAV's FRAME) | 1,220 - 1,470 | 2,290 - 2,550 | 2,070 - 2,350 |
| ...a station turning in it, a frame (no tick runs) | 244 mean: **19.6 frames a second** | 330: **14.5** | 244: **19.6** |
| ...a planet in it (drawn once), a frame | 128 - 132 | - | - |
| its CLOSE (the frame back in SYSTEM: R3D's whole view; with RRMF_CKPT on PANEL's row, no mode set) | 2,000 (3,050 with the mode set) | 4,300 - 7,500 with the mode set | 3,550 - 6,400 with the mode set |
| the console form's OPEN, a fight (save, draw) | 903 | 1,800 | 1,790 |
| ...its close (put back) | ~150 | ~600 | ~600 |
| ...a frame with it up (NAV's FRAME) | 13 - 17 | 13 - 17 | 13 - 17 |
| the dock screen's open | 1,220 | 2,290 | 2,110 |
| the map's draw | 2,010 | 3,310 | 2,610 |

(The Hercules and VGA closes were measured before `RRMF_CKPT` was put on
`PANEL`'s row; the CGA's after, 2.0 million against 3.05.) The prototype
estimated 150-480 thousand to open and 80-230 to close; the open is three
to six times that - the text is built glyph by glyph into a mask and put a
row at a time, mode 0Dh a plane at a time - and is a pause of 0.25 to 0.5 s
on a 4.77 MHz machine at a moment the simulation stands still anyway. The
puts copy (`rep movsb`) wherever a plane or a page is ink on black. Turning
station: the prototype's 21/15/22 frames a second, N3's 20.8/15.7/21.9 -
**19.6/14.5/19.6**.

**The POI console form waits for the crosshair** (`NVP_DWELL`, 27 ticks):
`rrbench.py nav` (`tools/rrnavbench.py`'s script) found its open - a
million cycles and more - in the worst tenth of "overlay on, turning" (732
to 1,363 thousand) as the nose swept past POIs; with the dwell that phase
is 243 / 233 / 220 at worst against the base's 250 / 239 / 261.

**`rrbench.py navbase`** (this tree against the stored c1cc50646 base,
mean / worst tenth, the difference): A overlay turning +17/+3 (CGA),
+16/+20 (Hercules), +17/+10 (VGA) - NAV's frame grew by the hails' and the
console's look and the scanner's dot (which now MOVES with the selection:
VID redraws the scanner); the jump with the disc, dots, +38 to +58 mean -
the renderer's per-adapter `NV_STREAK_T` (600/840/950), streaks for longer;
the fight's first frames -83 to -114 (not studied: the script's spawned
fight begins with the TGT well dark - `RRA_BLANKP` - and its other cockpit
work moved; a measurement, not an explanation). The other
phases inside the noise. The guest's blocks equal the reference every frame
of all three runs.

**Equal to the reference** (the fuzz harness of 17.19, NAV under unicorn
beside `nav_tick` and `nav_packet` with FLT from `rrsim`): the final tick
(the offer with the overlay off, no departure re-base, the right-handed
`rebase`, `jump_dir`, `drop_pin` and `pin_d`, the local object along the
line, the drop-out's disc - `nav_packet`'s `tables` in a drop-out) on 3
seeds x 4,000 ticks, every tick and every frame's packet equal (3
arrivals, an interception, 26 aborts among them); the steps before it on 12
more seeds (4 arrivals, 3 docks, 3 interceptions).
`rrnav.py --selfcheck`'s 12 groups pass. The panel's, the map's and the
dock's frames touch no block: a viewfinder opened and closed leaves both
blocks as they were (no tick runs in `PANEL`); the map's J is the one
change, and it is a selection, not in a recording (17.12.1).

**The destination on the glass across a jump** (`rrnav`'s rules, which
the guest equals: its projected place and radius every tick, BEFORE
3ccaaea5d and AFTER, CGA and Hercules; `jumplog2.py` in the wave's
scratch): before, at the departure the destination moved by the nudge
(THE VEIL: 890 pixels, off-screen to the centre), the nose snapped onto
the line by up to the turn's step, the disc VANISHED for the 18 ticks of
the drop-out and a destination that was no `here` (an abort, an
interception) was placed afresh; and **mid-jump the whole sky hopped 100 to
220 pixels** (MERIDIAN from HIGHDOCK: 128 -> 22 px on CGA), the re-square of
a left-handed `W` (17.8). After: **0.0 pixels at the departure, 0.4 - 0.8
at the drop-out (its true direction recomputed at P), 0.0 at the area,
and the largest step between two ticks of a jump 0.9 pixels**; the larger
steps that remain are the spool's own turn (the autopilot, a smooth
rotation) while the destination is off the view.

**A Skirmish's off-cost** (`rrbench.py offcost`, this tree against
3ccaaea5d, frames 20-23 of the planet scene, instruction by instruction):
VID `vid_hud` +60 (the `RRSI_CONS` compare, in a pass that saw the block
move), `vid_derive` +54 (the `RRSIF_NOTGT` compare for the dark well),
`vid_kbar` +40 on CGA (the reverse's sign, a bar that changed), SHL's
`sh_keys` +46 (the Esc check - since moved to Esc's own path, 0), and a
VID line the listing does not resolve, +20 to +44: about 150 to 200 cycles
of a 300,000-cycle frame, every one of them the cockpit's new items, none
NAV's (a Skirmish never loads it).

**Bytes** (`rrbudget.py`): NAV 18,841 of image + 1,950 of bss, **84.6% of
slot M2** - over the 75% the plan asks of a module (90% fails the build):
the screens are 8.9KB of it (the text engine and the two forms 5.3KB, the
map 2.0KB, the dock 0.4KB, the layouts, the small font and the labels
1.0KB). The panel's text is not in it (the TEXT part, 2,997 bytes in
MODELS). The module cache's row 1 is 40KB (was 32): NAV no longer fitted
beside a lone Hercules' or a VGA's R3D; the launch claim 306KB of the 440KB
ceiling, the tightest machine 17.5KB of cache spare. VIDH 88.9%, VIDC 70.1%,
VP 79.9%, SHL 59.8% (`sh_sbuf` + 512 for F9's system record), SND 61.6%,
the spine 71.4%. **Owed**: NAV's screens into a module of their own - X2
grown to about 12KB, or a third mode slot - before N7 adds to NAV.

**By keys, the screenshots** (the wave's scratch `n6/look/run1/`): the
station's hail raised at the start (`HIGHDOCK C:ANSWER`, the TGT well
dark), C, the teletype, the choices, `REQUEST DOCKING` -> the dock screen,
Esc; N, the nose on CINDER and its console form; Tab to REFINERY, S: the
station turning; MERIDIAN: the phase-lit planet; M: the map, Down twice to
GORSE, J: the spool and the jump from the map, the arrival; a spawned
gunship: `KRAG C:ANSWER`, the fight's console form for 8 s, the console
put back - on all three adapters.

**Not run**: kern_mega; 86Box; an EGA; a Skirmish S (NAV is not loaded in
a Skirmish: the fight's console form is a SYSTEM fight's - built since, 17.21, `RR_ABI` 19); the pirate's
hail answered in the viewfinder on the glass after this round's changes
(it was, CGA, before the drop-out pin); paging (every KESTREL entry is one
page); a recording made with F9 in a SYSTEM flight replayed by
`rrnav.play_system` (the writer is built; no run saved one); the dock's
launch (not built).

Since then (2026-12-06): F9 in a SYSTEM flight writes the system record
and `rrnav.play_system` replays it (`regulusnavkeys`, CGA leg, 17.14); a
map jump's choice is a recorded EVENT (17.14, `RR_SIMVER` 11).

#### 17.20.1 NAV's screens: first measured for the move (2026-12-06)

The screens were measured for a move out of NAV, found not to be a leaf
NAV calls into, and the move was first refused under the slot sizes of the
day: they run inside SYSTEM's own frame (the console form and the hails),
NAV's core called twelve of their entry points, about 160 NAV symbols were
named across the line, the key queue's second reader was NAV's, and slot
X2 (8KB) could not hold their 8.2KB with their bss, beside a cache whose
tightest machine had 15,264 bytes spare. NAV then stood at 85.9% of M2.
The owner's direction the same day (17.21's head) changed the sizes, and
17.21 is the move as made.

### 17.21 SCR: NAV's screens in slot M3 (`RR_ABI` 17)

**Why.** The owner, 2026-12-06: *"I specifically asked for a design so we
were not constantly skipping features and scrimping for space."* NAV at
85.9% of its slot left no room for the system generator (18), and a
Skirmish's S scan (17.12) waited on the viewfinder being somewhere a
Skirmish could load. So the screens got a slot of their own, NAV stays
in M2 with room to grow, and section 2's sizes were reworked for growth.

**The module.** `apps/regulus/rrscr.asm`, id `RRM_SCR` 18, slot **M3**
(the ninth, number 8, added at the end so no other slot's number moved),
class `RRMC_KEEP`, 20KB. Six verbs: INIT, EXIT, INFO, SELFTEST,
`RRV_M_TICK` (nothing: no row ticks it) and `RRV_M_FRAME`. 11,935 bytes
of image and 1,882 of bss: 67.5% of the slot (`RR_ABI` 19; 11,773 and
1,881 before a Skirmish's S). It is NAV's Wave N6 code
moved whole - `rrnavp.inc`, `rrnavp2.inc`, `rrnavp3.inc` are included by
SCR now, not by NAV - with:

| SCR's | what |
|---|---|
| INIT | `RRSV_TRACE` 'SC'; the 8x8 glyphs (TABLES' copy since `RR_ABI` 34, 13.4; `RRSV_GLYPHS` before); the panel (`RRSI_CONS`, `RRSP_SERIAL`, `RRSP_STING`) and the LINK cleared |
| EXIT | the panel put away (`RRSI_CONS`, `RRSP_SERIAL` 0) |
| FRAME | the page geometry; the keys (its own place in the queue, 6.2: SYSTEM's, the map's, the dock screen's, the panel's); then by the mode - `MAP` the map, `DOCK` the dock screen, `PANEL` the viewfinder, `SYSTEM` and `JUMP` the hails and the console form, `FLIGHT` a Skirmish's S (below); last, the hail it holds into the link |

**What NAV keeps**: INIT's pack read and block, the tick, the packet and
the markers, the note and the message line, the backdrops, and in `PANEL`
the viewfinder's planet's DIRECTION (`nv_vpserve`, below), because the
packet is NAV's.

**Shared as SOURCE, never as a call** (section 3): `rrnavq.inc` NAV's
equates (the block, the record, the scratch, the report block), `rrnavm.inc`
the arithmetic both draw with (`nv_poi`, `nv_class`, `nv_isqrt`, `nv_sq3`,
`nv_dot`, `nv_cos`, `nv_stop`, `nv_jpos`, `nv_zone` and its three shapes,
`nv_sdec`), `rrnav.inc` (`tools/rrnav.py`'s tables: the generated data is
in both images). NAV's core includes `rrtexteq.inc`, the TEXT part's
labels without its bytes (grep'd out of `rrtext.inc` by the Makefile, as
`rrsimeq.inc` is out of the simulation's).

**THE LINK** (`RRSL_*`, SCENE + 1536, `RRSL_SIZE` 14 bytes (10 until `RR_ABI` 27, 12 until 31), outside every
CRC: cosmetic or consumed the next tick):

| offset | what | written by | read by |
|---|---|---|---|
| 0 `RRSL_HK` | dw the hail held: kind, entry (0: none) | SCR's FRAME, every frame | NAV's note (the message line's `<NAME> C:ANSWER`; a pirate hail's check) |
| 2 `RRSL_HSAID` | db the hail has been answered | SCR's FRAME | NAV's note |
| 3 `RRSL_MJUMP` | db the map's J, for the next SYSTEM tick | SCR (the map) | NAV's tick (cleared there) |
| 4 `RRSL_MCHO` | db the map's choice (a POI) | SCR (the map) | NAV's tick: the selection, and `EVT_SELECT` (17.14) |
| 5 `RRSL_VBACK` | db a viewfinder just closed: NAV's next SYSTEM frame redraws the backdrop | SCR (`nv_vclose`) | NAV's frame (cleared there) |
| 6 `RRSL_VPOI` | db the viewfinder's planet (0FFh: none asked) | SCR (`nv_vplanet`) | NAV's `PANEL` frame, which takes it (0FFh back) |
| 7 `RRSL_SSCAN` | db a Skirmish's S (`RR_ABI` 19) | SHL (S in `FLIGHT`) | SCR's `FLIGHT` frame, which takes it (0 back); SCR's INIT keeps it |
| 8 `RRSL_VTAN` | dw its tangent, for the direction | SCR | NAV's `PANEL` frame |
| 10 `RRSL_LANE` | db a gate's choice: the node + 1 (0: none; `RR_ABI` 27, 18.19) | SCR's choosing form (18.19); a test host | NAV's tick, which takes it (0 back) and flies it in a run's AREA (the lane, 18.20) |
| 11 `RRSL_SAVE` | db F10 on a map or in the dock, in a run (`RR_ABI` 31, 18.22) | SCR's keys (`MAP`, `DOCK`), with its request for `SYSTEM` | SHL's first `SYSTEM` frame, which takes it (0 back) as an F10 |
| 12 `RRSL_NHOLD` | db a run's save note holds the message line (`RR_ABI` 31, 18.22) | SHL: 1 with `SAVING RUN` and its answer, 0 when that note's time (`SH_NOTET`) is up, at any other note of SHL's and at a flying mode's entry | NAV's note: none of its untimed lines (a hail, an offer, the selection, the lane's) is written while it is 1 |

**The stage order** (15.1): in every row with both, `M3.FRAME` runs just
before `M2.FRAME`, so a hail SCR raises reaches NAV's message line the same
frame, and a viewfinder's planet asked for in `PANEL` is in NAV's packet
the same frame. `MAP` and `DOCK` run SCR alone. The key queue's second
reader is M3's (`RRMF_KEYM3`, 6.2).

**The cache**: SCR is `RRMC_KEEP` and every machine holds it beside NAV
at the door (7.4's table), so entering a system is no miss.

**A Skirmish's S scan** (17.12; `RR_ABI` 19, 2026-12-06). A Skirmish's
rows still name neither NAV nor SCR, so a Skirmish starts with M3 as the
title left it - empty after the door - and pays nothing for the screens.
S in mode `FLIGHT` is SHL's key: it sets the link's **`RRSL_SSCAN`** (7,
the byte that was padding) and asks `RRSV_MODREQ RRM_SCR`. The spine
loads SCR between frames from the cache (`RRMC_KEEP`: every machine holds
it from the door, so this is no disk read; a miss is a RETURN DOOR, 7.4,
like any load the bracket cannot make). SCR's INIT keeps `RRSL_SSCAN` (the
load it asked for) and its first `FLIGHT` frame takes it: with the enemy
in contact (`FSF_ENEMY`) the enemy's CLASS entry (`RRT_TK_SHIP`, the
packet's model) opens in the CONSOLE form as `SCAN_FIGHT`, the same form
and text a SYSTEM fight's S shows; with the form up, S puts it down. The
form then lives as in a system (`nv_cupd`): 8 s, the next threat, the
enemy gone. Esc stays SHL's (the Skirmish's own Esc, to SETUP). SCR stays
in M3 after that - a SYSTEM's rows name it anyway - and a second S is no
load: **a module already in its slot is no request** (`RRSV_MODREQ`,
5.2), because a load re-INITs and would forget the form on the screen.

**The cost when S is never pressed.** `FLIGHT`'s row has the stage
`M3.FRAME` between `W1.FRAME` and `W2.DRAW` (before the present, so the
form is on the page that is shown). With M3 empty it is `rr_mcall`'s
refusal, **69 cycles a frame** on all three adapters (`rrbench offcost`
against the commit before, 2026-12-06: no other routine of any module
moved - VID's image differs from the base's only in its `RR_ABI` byte, and
VGA's flagged +33 in VID is the scene's). With SCR loaded and no form up,
SCR's FRAME returns after one compare of the mode, `RRSL_SSCAN` and the
form (`sc_frame`'s first lines). `tests/regulusnavkeys.py`
(`skirmish_scan`) holds it: M3 empty in a Skirmish, S, SCR in M3 and the
gunship's class in the form, S, the form down - on CGA and VGA.

## 18. System generation (GEN): a system from a seed (Phase 3, stage 1)

**This section is the contract for stage 1** (Wave G0, 2026-12-06). The
plan is [REGULUS-GALAXY-PLAN.md](plans/REGULUS-GALAXY-PLAN.md). The owner
answered its questions the same day, and section 13 of the plan records
the answers. The owner's brief: "we'll implement the random system
generation work before we move to galaxy. This will cover all future
systems, without needing to store them one by one."

`tools/rrgal.py` stands to this section as `rrnav.py` stands to section
17. The functions named below are NORMATIVE, written in the 8086's
integer arithmetic. `python3 tools/rrgal.py --selfcheck` proves each
claim marked *(checked)*. Every number the owner may change is a named
constant (`rrgal.py tunables` lists them).

**None of this section is built yet.** Three waves build it:

- G1: the generator in NAV;
- G2: SETUP's SYSTEM row;
- G3: panel text and recordings.

This section does not edit other sections while other agents are editing
them. A line that begins **"amends n.m:"** is a change to that section.
The wave that builds the code makes the change, in the same diff.

### 18.1 What it produces, and what it must keep

A generated system is a 17.2 record, in the same byte format as
KESTREL's. Nothing that reads `RRST_SYS` can tell the two apart: not the
sky, the nudge, the overlay, the jump, interception, the map, scans,
panels or recordings.

Over 5,120 seeds of five tiers *(`rrgal.py stats --seeds 1024`)* a
system has:

- 4 to 14 POIs;
- 3 to 6 zones;
- 3 encounter tables;
- a record of 328 bytes on average and 448 at worst (`RRSY_MAX` is 512).

NAV relies on three conventions and does not check them. A generated
record keeps all three:

- the SUN is POI 0, and is the light (head byte 6 = 0);
- the first `CL_LOCAL` POI is the HOME STATION (`nav_init` starts there);
- a STATION comes directly after its planet. Tab steps through the record
  in order, and `reach_report`'s twins rely on this.

### 18.2 The input: a generation CONTEXT (normative: `rrgal.context`)

| field | SETUP's "SYSTEM <seed>" (stage 1) | a galaxy node (stage 2, 18.12) |
|---|---|---|
| seed | the row's 16-bit seed, `sysseed` (18.3) | `mix(gseed, node)` |
| tier | **1** | the node's column |
| faction | **0**: each station draws its owner | the faction of the node's sector |
| name | **none**: drawn from the stream | the node's name |
| gates | **none**: one LANEGATE, plus a FARGATE one time in four | one per lane: (bearing, `'>'` + the lane's destination) |
| rule set | **0** | 0 |

### 18.3 The bytes: the record's head, `sysseed`, `RRSNF_GEN`

**amends 17.2:** four head bytes that are zero today get a meaning.

| byte | 17.2 today | becomes |
|---|---|---|
| 9 | db 0 | **db GENVER**: 0 for an AUTHORED record (KESTREL); otherwise the version of the generator that made it |
| 10, 11 | dw seed | dw seed: the CONTEXT's seed (KESTREL keeps 4B53h) |
| 12 | db the name's POI | unchanged: 0 |
| 13 | db 0 | **db tier**, 0..7 (the row of `TIERS`) |
| 14 | db 0 | **db faction**: the context's (0 means the stations drew their own) |
| 15 | db 0 | **db rule set** (18.5) |

- KESTREL is unchanged byte for byte, because all four bytes are 0 in it
  *(checked: group 1)*.
- Seed 1234h's head is `52 53 01 0D 06 03 00 12 00 02 34 12 00 01 00 00` (GENVER 2; 01 under GENVER 1).
- A POI's byte 15 (its flags) stays 0 in rule set 0. It is reserved as
  the mission hook (18.5).

**amends 12.3:** two additions to `RRST_SCEN`.

- **`RRSN_SYSSEED` equ 6**: a dw at STATE offset 518, free today (520 is
  `RRST_CKTICK`).
- **`RRSNF_GEN` equ 10h** in `RRSN_FLAGS`. It means something only
  together with `RRSNF_SYS`: the SYSTEM flight flies the system generated
  from `RRSN_SYSSEED`, in the context of 18.2's first column, instead of
  the pack's first record.

Both lie outside the start state (`STATE[0..512)`), so no recording
carries them. A recording carries the record itself instead (18.11).

**Where it runs** (amends 17.11's INIT and TICK rows). NAV sets up a
SYSTEM flight in two places: at INIT, and at a TICK that finds
`RRSNF_NEW | RRSNF_SYS` pending. In both places it now fills `RRST_SYS`
first:

- if `RRSNF_GEN` is set, `rg_gen` generates the record into `RRST_SYS`;
- if it is clear, NAV copies the pack's first record. INIT does this
  already; the TICK did not need to while KESTREL was the only system.

*As built (G1):* the TICK that follows INIT finds `RRSNF_NEW` still
pending, so a generated record would be made twice on the way in. NAV
skips the second: when `RRST_SYS` already holds 'RS' with this GENVER,
this seed and SETUP's context (tier 1, faction 0) in its head, the record
is the one the seed makes and only the block is reset. The
`regulus-gen-setup` row counts the generations on the way in: one.
`NAV`'s `SELFTEST` verb (AX = seed, DL = tier, the faction 0) is the
generator's door for a host (`t_regulus_genmod`); the spine never calls
it.

Then NAV calls `nav_init`. With `RRDF_RESUME` and a valid record ('RS',
version 1), NAV leaves the record as it is and generates nothing.

Generation runs inside the bracket, on every kernel. It reads no disk and
names no segment (18.14).

Its cost, predicted on the 5150 over 5,120 seeds:

- 83k cycles on average;
- 186k at the 99th percentile;
- **303k at worst, which is 64 ms**.

That is one tick, at the start of a flight, hidden behind `SYSTEM`'s
mode set.

*Measured (G1, MartyPC, the 5150 and the XT):* the prediction is low by
about 2.2x - rrgal's `C()` prices the draws and the arithmetic but not
the record addressing, the name checks' scans or the zone bytes. SYS
1234h (one attempt) takes **341k cycles, 71 ms**; F2F4h, tier 1's deepest
refusal (five attempts), **980k cycles, 205 ms**, against rrgal's 456k
for the same seed. Still one pause, once, between SETUP's Enter and the
first frame of the flight. 18.16 has the figures.

**`GENVER`** is 2 (1 until 18.7's props, 2026-12-06).

- **Any change to the generator's output for ANY seed needs a new
  GENVER, in the same diff.** That covers a table row, a word list, a
  step, and a draw's place in the stream.
- The host's replay (18.11) refuses a record that its own GENVER does not
  reproduce.
- A change that moves no byte of any record (a faster routine, a comment)
  does not need a new GENVER.
- GENVER 1 is defined by this section together with `rrgal.py` as
  committed with it. The tuning before it shipped nowhere: the owner's
  names, the faction byte and the wreck's model id.

### 18.4 The algorithm (normative: `rrgal.generate`, `attempt`, `check`, `make_name`, `pick_word`, `polar`)

**There is one random stream**: rrsim's LCG, `seed = seed * 25173 +
13849` (16 bits). A DRAW is the new seed's high byte (`rrgal.Stream`,
`rrnav.lcg`).

**Each random decision takes exactly one draw**, in the order below.
Nothing draws unless it is listed, and no listed draw is skipped. This
holds even where the answer is then ignored: the fallback still draws
its odds.

The forms below each take one MUL and no DIV:

```
range(n)      = (draw * n) >> 8                 0 .. n-1
span(lo, hi)  = lo + ((draw * (hi - lo + 1)) >> 8)
chance(odds)  = draw < odds                     odds of 256
polar(r, a)   = ((r * C) >> 14, (r * S) >> 14)  floor (SAR over 32 bits), a in 1/1024 turn
                with a &= 1023; C, S = cos10(a), sin10(a) for a <= 512,
                else cos10(1024 - a), -sin10(1024 - a)   (rrnav's quarter table, 17.3)
```

`rrgal.poi` clamps a POI's x and y to +-16,000 and its z to +-127.

#### 18.4.1 One attempt

`T` is the tier's row of `TIERS` (18.5).

0. **The number of gates.** It is the number of lanes in the context, or
   `1 + chance(64)` for a standalone system.
1. **The star.** Its name is the context's, or `make_name(7)`. Its radius
   is `span(120, 170)` and its shade `span(5, 7)`. It is POI 0, of kind
   SUN and material `sun`.
2. **The counts**, drawn in this order:
   - planets: `span(T.pl)`;
   - belt: `chance(T.belt)`;
   - nebula: `chance(T.neb)`;
   - beacon: `chance(T.beacon)`;
   - wreck: `chance(T.wreck)`;
   - stations: `min(span(T.st), planets)`.

   In the FALLBACK (18.4.3) the four chances are still drawn, but all
   four are taken as false. Planets are then 2 and stations 1.

   **The cap**: while planets + stations + the four flags exceed
   `16 - 1 - gates`, remove one thing, taking the first that applies:
   1. the wreck;
   2. else the beacon;
   3. else the nebula;
   4. else a station, while there is more than one;
   5. else a planet.
3. **The bands.** `BANDS` has five, in su: 3000-3800, 4600-6400,
   7400-9200, 10200-12000 and 12800-13800.
   - If there is a belt, it takes band `1 + range(4)`.
   - Then planets = min(planets, the bands left), and stations =
     min(stations, planets).
   - Each planet takes `free[range(len(free))]` from the bands left, kept
     in ascending order, and removes it.
   - Finally the planets' bands are sorted into ascending order.
4. **The planets**, in band order.
   - Once, before the first planet: `a = draw << 2`.
   - For each planet, in this order:
     - the angle: `a = (a + 391 + span(0, 127) - 64) & 1023`;
     - the orbit: `span(lo >> 4, hi >> 4) << 4`, then `(x, y) =
       polar(orbit, a)`;
     - the class: take the rows of `PLANET_CLASSES` whose band mask holds
       the band, in table order, and pick one with `range(count)`;
     - the radius: `span(class.r)`;
     - the material: `class.mats[range(3)]`;
     - z: `span(0, 40) - 20`;
     - the name: `make_name(8)`;
     - the shade: `span(class.shade)`;
     - the action: `IA_SCAN` when the radius is 80 or more, with NO draw.
       Otherwise `chance(128)` gives `IA_SCAN`, and a failed chance gives
       `IA_LAND`.
5. **The stations.**
   - Order the planets by `abs(band - 1)`, breaking ties by the lower
     index (a stable sort).
   - The first `stations` planets in that order are the HOSTS. The very
     first is the HOME host.
   - For each host, in ascending planet index:
     - the offset: `(r * 5 >> 1) + span(40, 120)`, then `(dx, dy) =
       polar(offset, draw << 2)`;
     - the name: `pick_word(STATION_WORDS)`;
     - the faction: the context's, or `OWN_FACTIONS[range(2)]` when the
       context's is 0;
     - z: the planet's z `+ span(0, 4) - 2`;
     - the action is `IA_DOCK`, the model `KIND_MODEL[STATION][0]`, and
       the parent its planet.
6. **The record's order**:
   1. the sun;
   2. the home planet, then its station;
   3. every other planet in band order, each followed by its station.
7. **The belt.**
   - Its position: `polar((lo + hi) >> 1, draw << 2)`, in its band.
   - Its name: `pick_word(BELT_WORDS)`.
   - Its z is 0, its action `IA_SALVAGE` and its model
     `KIND_MODEL[BELT][0]`.
8. **The beacon, then the wreck**, each only if its flag holds.
   - The gap: `range(4)`.
   - The position: `polar((BANDS[gap].hi + BANDS[gap + 1].lo) >> 1, draw
     << 2)`.
   - The name: `'BEACON ' + span(1, 9)` for the beacon,
     `pick_word(WRECK_WORDS)` for the wreck.
   - z: `span(0, 20) - 10`.
   - The action is `IA_SCAN` for the beacon and `IA_SALVAGE` for the
     wreck.
   - The model: `KIND_MODEL[kind][range(4)]`.
9. **The nebula**, only if its flag holds.
   - Its position: `polar(span(273, 312) << 6, draw << 2)`.
   - Its name: `pick_word(NEB_WORDS)`.
   - z: `span(20, 80)`.
   - Its radius is 6000, and its aux byte (its template) is `range(4)`.
10. **The gates.**
    - Standalone: `b0 = draw << 2`. A LANEGATE goes at `b0`. Then
      `b1 = (b0 + 256 + (draw << 1)) & 1023` is drawn **always**, and a
      FARGATE goes at `b1` when there are two gates. (As built, G1: the
      text said the draw was taken only for two gates; `rrgal.py` - the
      reference, 18.3 - evaluates it either way, so the draw is part of
      every standalone stream and NAV's rrgen takes it too.)
    - In a galaxy context: sort the lanes by bearing. A lane closer than
      `GATE_SEP` (40) to the one before it moves to that one + 40. The
      first lane is checked the same way against the last, across 0.
    - For each gate:
      - the orbit: `span(912, 962) << 4`;
      - the position: `polar(orbit, bearing + span(0, 8) - 4)`;
      - z: `span(0, 60) - 30`;
      - the action is `IA_GATE` and the model `KIND_MODEL[GATE][0]`.
11. **The zones.** These take no draws, and the first zone that matches
    wins:
    1. the home planet's patrol: a disc of 1500, danger `T.d_patrol`,
       table 0;
    2. the belt's ring round POI 0: the belt's band +-300, danger
       `T.d_ring`, table 1;
    3. the GATE LANE from the home station to the first gate: half-width
       900, danger `T.d_lane`, table 2;
    4. the patrol of each other station's planet: a disc of 1800, danger
       `T.d_patrol + 12`, table 0, added only while there are fewer than
       5 zones;
    5. the INNER disc: 3000 round POI 0, danger `T.d_inner`, table 0.

    The record's own danger is `T.d_open`, and its table is 0.
12. **The tables.** These take no draws.
    - There are three, from `ENC_BASE`.
    - Each moves `min(8 * T.shift, w0 - 32)` of weight from row 0 to
      row 1.
    - Every table still sums to 256 *(checked)*.

#### 18.4.2 `check`: the cheap checks

NAV runs these on every attempt. Only pass or fail matters, so the pairs
may be checked in any order. An attempt passes when:

- **every name is unique**;
- **the record is within 512 bytes**: `16 + 24 n + 8 zones + 16 tables`;
- **every pair of POIs is far enough apart.** A NEBULA is skipped, and so
  is a station paired with its own planet. The distances are:

  | pair | at least |
  |---|---|
  | two bodies | their `stand`s + 500 su |
  | two local objects | 1,500 su |
  | a body and a local object | the body's stand + 400 su |

  A sun's stand is `(r << 12) / T_SUN_NEAR + 1`, and a planet's is
  `(r << 12) / T_PLANET_NEAR + 1`. The test is a box test on x and y
  first, then `dx^2 + dy^2 + dz^2 < need^2` in 32 bits, with `dz = (z1 -
  z2) << ZSH`.

#### 18.4.3 Generate and reject (`generate`)

- The generator runs an attempt. If `check` refuses it, the next attempt
  continues FROM THE STREAM AS IT STANDS, so a seed's system is still a
  pure function of the seed.
- After `MAX_TRIES` (8) refused attempts, it runs one FALLBACK attempt:
  2 planets, 1 station and nothing optional. Its bands are apart
  radially, and its only local objects are the home station and the
  gates, so it passes by construction. `rrgal` asserts that it passes.

Measured on the host:

- 4.0% of attempts are refused;
- **no tier-1 seed of the 65,536 needs more than 5 attempts**, so the
  fallback never runs in SETUP *(every seed generated)*;
- a system takes 63 to 278 draws.

#### 18.4.4 `make_name` and `pick_word`

- **`make_name(maxlen)`** is in 18.6.
- **`pick_word(words)`**:
  1. `i = range(len)`.
  2. Take the first of `words[i], words[i + 1], ...` (wrapping round)
     that is not taken.
  3. If all are taken, use the first six letters of `words[i]` followed
     by `draw mod 100` in two digits. Rule set 0 never reaches this
     case: it has at most three stations to 16 words.

### 18.5 The rule tables and the extension point

**Every number in 18.4 is a row of `rrgal.py`, and the tables are
assembled from those rows.** In G1, `rrgal.py` gains an `emit` of the
tables beside `rrnav.py emit`'s, writing into `build/rrgen/`. The tables
are:

| table | what it holds |
|---|---|
| `BANDS`, `GATE_R`, `GATE_SEP`, `NEB_R`, `SUN_R`, `SUN_SHADE` | the geometry |
| `PLANET_CLASSES` | three rows: a radius range, three materials, a shade range, a band mask |
| `TIERS` | eight rows: planets lo-hi, stations lo-hi, the four odds, five dangers, the shift |
| `ENC_BASE` | 3 x 16 |
| `OWN_FACTIONS` | the station owners |
| `KIND_MODEL` | 5 x 4 |
| the name tables | the syllables and `BLOCK` (18.6) |
| the word lists | the four of them |

**All of these are NEUTRAL PLACEHOLDERS within KESTREL's range.** Rule
set 0 means "what exists today".

**The extension point is head byte 15, the RULE SET.**

- A rule set is a block of these tables, and the code reads them through
  one base pointer.
- Rule set 0 is assembled into NAV.
- When the rule sets grow past about 700 bytes, they become a `RULES`
  asset part. It is read at the door into NAV's bss; only the pointer
  changes.

What the story, mission and progression work will fill in later (none of
it is in this stage):

- **faction rules**: who owns a sector's stations, and a faction's
  encounter rows. A row's faction 0 means "the system's own".
- **POI rules** by tier and sector.
- **AUTHORED story systems**: a node names a record in `SYSTEMS.RRD`
  (17.13), read at the door. This is the override hook.
- **mission marks**: a POI's flags byte, written after generation.
- **loot**: the wreck's aux byte as a loot seed.

### 18.6 Names (normative: `rrgal.make_name`, `name_ok`)

The owner (2026-12-06): "Generated is fine, if they come out half
decent."

**A name is a HEAD, a MIDDLE one time in four, and a TAIL.** It takes its
draws in this order:

1. `chance(NAME_MID_ODDS = 64)`;
2. `SYL_HEAD[draw >> 3]` (32 entries);
3. `SYL_MID[draw >> 4]` (16 entries), only if the chance fell;
4. `SYL_TAIL[draw >> 3]` (32 entries).

Heads end in a vowel or are vowel-consonant. Middles are
consonant-vowel. Tails begin with a consonant. So no junction runs two
vowels, or three consonants, together.

**A name is refused** when:

- it is longer than `maxlen` (7 for a star, 8 for a planet);
- it is already taken in this system;
- it holds a `BLOCK` word (there are 30);
- a letter is doubled (TALLA);
- a two-letter pair is repeated at once (DUDUS).

A refused name is followed by the next draws, up to 16 times. After
that the name is `'X'` and the stream's state in four hex digits.

2,000 draws obey the rules *(checked)*.

A sample, from seeds `s * 331 + 7`: SEVOMOR ELTIS ZADOR TAMAVOS ARLIS
TRITEL DUSORUS SARIC ALMAR VELANA. **Seed 1234h's star is TERUS.**

The name generator costs about 150 bytes of code and 200 of tables.

### 18.7 Models: the kind -> model table (normative: `rrgal.KIND_MODEL`, `station_model`)

**A local POI's model is `KIND_MODEL[kind][variant]`**, except a
STATION's (below). The variant is a draw for a beacon and a wreck (18.4.1
step 8), and 0 otherwise.

`MDL_MAX` is 29 (17.11; 3 until Wave N7), so every id below draws as
its prop (11.6), its bump its own (12.11). The authored KESTREL names its
own: BELT -> rock1, GATE -> lanegate, BEACON -> beacon, and the second
station, REFINERY, the refinery (24) - HIGHDOCK keeps R3D's station.

**GENVER 2 (2026-12-06): generated systems use the props.** No draw was
added or moved: only the model bytes of stations and belts changed.

- **A STATION's model is `station_model(word, faction)`**: the faction's
  (`FACTION_STATION`: the LANE GUARD, faction 4, builds only bastions),
  else its WORD's role (`STATION_MODEL`, in `STATION_WORDS`' order - the
  word `pick_word` copied last, so its every-word-taken case takes
  `words[i]`'s): trade - hub (DEPOT, HAVEN, MARKET, TERMINUS... see the
  table), port - spindle, works - refinery, fort - bastion, and HIGHDOCK
  R3D's own station, as KESTREL's HIGHDOCK is. The station row of
  `KIND_MODEL` is not read.
- **THE CEILING: only a prop that draws at or under the built-in
  station's cost at the dock may be picked** - rrprops' cost model (the
  catalogue's, REGULUS-PROPS 1), its MEAN and its WORST pose of 48, on
  CGA, Hercules and the planar card, each at the distance it is judged at
  (a station at the dock, grown; anything else at 150 m). `rrgal.pickable`
  computes it and `--selfcheck` (group 1b) refuses a pick over it; rock1
  is the check's red arm. The lanegate is over it and EXEMPT: it is the
  only gate there is, and 11.6 measured its frames.
- So a generated BELT is **rock2**: rock1's worst pose is 162k on CGA and
  rock3's 166k, against the station's 161k (both under it on the
  measured whole frame, 11.6, but the rule reads the draw's cost).

| kind | generated | rule |
|---|---|---|
| STATION | 3, 22, 23, 24, 25 | `FACTION_STATION[faction]` or `STATION_MODEL[word]` |
| BELT | 19 rock2 | `KIND_MODEL` (rock1 16 and rock3 20: over the ceiling) |
| GATE | 17 lanegate | `KIND_MODEL` (exempt from the ceiling) |
| BEACON | 18 beacon | `KIND_MODEL` |
| WRECK | 21 wreck | `KIND_MODEL` |

`STATION_MODEL`, by word: HIGHDOCK 3; REFINERY, FOUNDRY, YARDS 24;
OUTPOST, BASTION, WATCH, HOLDFAST 25; DEPOT, HAVEN, MARKET, COURT 22;
ANCHOR, SPINDLE, LOCKSIDE, TERMINUS 23.

What the rule can pick, near level and drawn cost (`rrgal.py picks`;
thousands of cycles, mean / worst pose):

| id | model | near hulls / faces / edges / vertices | CGA | Hercules | planar |
|---|---|---|---|---|---|
| - | **the ceiling**: R3D's station at the dock | 3 / 12 / 26 / 20 | 134/161 | 189/230 | 143/173 |
| 3 | station | 3 / 12 / 26 / 20 | 134/161 | 189/230 | 143/173 |
| 22 | hub | 2 / 15 / 28 / 16 | 132/148 | 182/204 | 140/156 |
| 23 | spindle | 3 / 16 / 30 / 18 | 133/158 | 184/222 | 141/168 |
| 24 | refinery | 3 / 17 / 30 / 18 | 116/133 | 153/178 | 122/139 |
| 25 | bastion | 3 / 14 / 30 / 20 | 98/160 | 128/215 | 103/169 |
| 19 | rock2 | 1 / 20 / 30 / 12 | 121/155 | 158/212 | 121/155 |
| 18 | beacon | 4 / 18 / 27 / 17 | 106/129 | 138/170 | 106/129 |
| 21 | wreck | 3 / 18 / 27 / 15 | 110/127 | 142/168 | 110/127 |
| 17 | lanegate (exempt) | 4 / 16 / 32 / 16 | 172/189 | 247/271 | 172/189 |

Over 4,000 systems of every tier (`s * 331 + 7`): stations hub 1,708,
spindle 1,714, bastion 1,694, refinery 1,219, R3D's station 387.

*As built:* NAV's `rg_pick` keeps the word it copied last (`RG_PW`) and
the station step reads `rg_facst` then `rg_stmdl` (`rrgal.py --emit`,
37 bytes of tables and code together); `regulus-gen-exact` holds 2,051
generations to `rrgal` and doctors `rg_stmdl` as its red arm. The panels
are unchanged (no template names a model) and the viewfinder turns the
record's model: looked at on CGA, Hercules and VGA for SYS 1234 (OUTPOST,
a bastion), 0004 (MARKET, a hub) and 0001 (LOCKSIDE, a spindle).

### 18.8 The proofs a generated system must pass

#### 18.8.1 Which proofs, and where they run

| proof | where | normative |
|---|---|---|
| `check` (names, size, separations) | **guest**, every attempt | 18.4.2 |
| the conventions of 18.1 | by construction (18.4.1 steps 1, 5, 6) | - |
| 17.2's caps and the size formula | host, every seed (`prove_system`) | rrnav group 1 |
| the nudge proved on every arrival and on sample drop-outs; the pinned body unmoved; the area build under `AREA_CYC_MAX` | host | rrnav group 3, 18.8.2 |
| one area item in view at every POI, while turning | host | rrnav group 4 |
| every jump: monotone, ending on its stop point, a planet's arrival at `T_PLANET_NEAR` +-10%, no body ahead recedes | host | rrnav group 6, 18.8.2 |
| interception deterministic; the odds within 7% of the zones' | host, every 8th system | rrnav group 7 |
| six squares reach every POI | host | rrnav group 10 |
| a `nav_tick` session idempotent, recorded with its record and replayed | host, deep systems | rrnav group 12 |
| determinism: the same bytes twice, read back through `parse_record` | host | rrgal group 2 |
| **the guest's `RRST_SYS` = `rrgal.py emit SEED`** | the `regulus-gen-exact` row (G1): 64 seeds, every tier (as built: 2,051, 18.16) | 18.15 |

The host proves the generator's OUTPUT. The guest only refuses a bad
attempt, and the byte diff holds the guest's generator to the host's.

Over 200 seeds *(checked)*:

- the worst area build is 143k cycles;
- up to 11 POIs are in one view (KESTREL has 7);
- the six squares still reach every POI.

#### 18.8.2 The two checks where rrgal departed from rrnav: decided

rrgal's `prove_system` runs rrnav's groups unchanged except for two
bounds. Both were examined over **2,449 generated systems**:

- 2,000 SETUP-style seeds, `s * 331 + 7`, across all eight tiers;
- every node of 16 galaxies: 449 systems.

For each system the measurement covered every arrival, 100 drop-out
points, and every jump between two of its POIs, sampled at rrnav's own
step (every 8th tick).

**(a) The area build.** rrnav asserts that KESTREL's build takes under
120,000 cycles.

The generated systems measured:

| systems | worst | 99th percentile | over 120k | over 160k |
|---|---|---|---|---|
| 2,000 SETUP seeds | 140,352 | 100,348 | 7 | 0 |
| 449 galaxy nodes | 108,412 | 97,192 | 0 | 0 |

**The total is not what one tick pays.** The guest builds the area one
STEP per tick through the 18-tick drop-out (17.11: two skies, the sort,
then one pass per step), and the worst single tick measured is 9.7k
cycles. So 120k was KESTREL's own figure plus a margin, not a budget.
Holding the generator to 120k would have meant capping planets because
of a total that no tick ever sees.

**Decided: the reference check moves to one bound for both,
`AREA_CYC_MAX` = 160,000.**

- rrgal now asserts it.
- rrnav group 3 asserts `st['cyc_max'] < AREA_CYC_MAX`, the named
  constant in `tools/rrnav.py` (done 2026-12-06). KESTREL takes 84k and
  passes.

**What the step model found, for G1.** A build takes `ceil(n / 2) + 1 +`
the passes, in steps; KESTREL's worst is 17. The build passes `JT_DROP`
(18):

- in 95 of 218,609 areas of the SETUP seeds;
- in 111 of 49,774 areas of the galaxy nodes;
- at worst, after 26 steps.

17.11 puts the remaining steps on the drop-out's last tick. That is at
worst 9 passes, about 87k cycles, once, at an arrival *(predicted)*. If
a measurement objects, there are two levers:

- three skies per step when the record has more than 12 POIs;
- `JT_DROP` 20.

*Measured (G1), and decided: neither lever.* The assembled NAV under
unicorn, every arrival of 2,000 SETUP seeds' generated systems (21,298
drop-outs, each from `rrnav.stop_point`), counting `nv_bstep` calls a
tick: **17 arrivals** need more than the 18 ticks, by **at most 7**
steps, all on the last tick. That last tick runs **at most 6,273
instructions**, while the worst ORDINARY drop-out tick (any arrival, any
tick before the last) is 9,607. The catch-up tick is therefore cheaper
than ticks the drop-out already pays everywhere: the step model's 87k was
a worst case no generated system reaches. `JT_DROP` stays 18, and the
build's rule stays 17.11's.

**(b) "No body ahead recedes"** (rrnav group 6). rrnav allows `d1 <= d0
+ 2 sqrt(d0) + 4`, with distances in su squared and one su of error.

`jump_pos` floors each axis, so both points can be off the line by up to
one su on each of three axes. For a body ahead, `d1 - d0 <= 2 b.(e0 -
e1) + |e1|^2 - (2 b.s + s^2)`. With `|e0 - e1| <= sqrt(3)` that gives
`2 sqrt(3) sqrt(d0) + 3`. **So the bound a floor allows is `2 sqrt(3)
sqrt(d0) + 4`.**

Measured:

- **samples that fail rrnav's bound:** 321, in 209 of the SETUP systems,
  and 133, in 90 of the galaxy-node systems;
- **samples that fail the floor's bound:** none. The worst seen is
  `2.81 sqrt(d0)`, against 3.46;
- **where the offenders are:** every one is **71.6 degrees or more off
  the line**, so out of every view. 17.4's widest cone is 37.9 degrees;
- **the size of the excess:** under two su, at distances of thousands of
  su.

KESTREL passes rrnav's bound only because none of its bodies lies abeam
of any jump.

**Decided: the reference check moves.**

- rrnav's group 6 test is `d1 <= d0 + 2 * math.sqrt(3) *
  math.sqrt(d0) + 4` (done 2026-12-06). KESTREL passes, because the
  bound is looser.
- rrgal already uses that bound.
- The alternative, constraining the generator so that no body is abeam
  of any jump, cannot be written as a cheap rule. It would also forbid
  ordinary layouts.

Neither change touches the guest: NAV does exactly the arithmetic the
reference does.

### 18.9 Panel text for a generated POI (normative: `rrgal.template_rows`, `expand`)

KESTREL's text is authored and indexed by (kind, POI id). A generated POI
(GENVER not 0) has no entry, **so NAV builds one when the panel opens.**

- The entry has the ENTRY shape that `rrtext.entry` writes (17.12,
  17.13):
  - db pic 0;
  - db picid 0;
  - the title;
  - the fields, each a key byte and a NUL-terminated value;
  - a 0;
  - the paragraph, NUL-terminated;
  - a 0, for no options.
- NAV hands it to `nv_popen` just as it hands an authored entry.
  `nv_popen` then lays the title, the LIVE fields (RANGE, DANGER) and the
  rest into `RRSP_TEXT` as it does today.
- Hails and ship classes stay authored and keyed by class.

**amends 17.13 (the TEXT part):** a new index kind, **`TK_TPL` 5**.

- Row id 0 holds the WORD LISTS.
- Row id `(POI kind << 2) | v` is template `v` of that kind. There are 12
  today: two each for SUN, PLANET and STATION, and one each for GATE,
  BELT, NEBULA, BEACON and WRECK.
- A template is an entry whose strings may hold **substitution codes,
  bytes 01h..0Eh**. No glyph lies below 20h (13.4). A template's title is
  always code 01h.
- The word lists are each `db count` followed by NUL-terminated words, in
  this order:

  | list | words |
  |---|---|
  | HUE | 6 |
  | CLASS | 6 |
  | BAND | 5 |
  | SIZE | 3 |
  | FACTION | 5; index 0 is `NOBODY` |
  | DEST's default | 1: `THE DARK` |

- **The templates and word lists take 1,330 bytes**, with their index
  rows. That brings the TEXT part from 2,997 to 4,327 bytes of its 4,608
  *(checked: group 8)*, leaving 281 to spare.

**amends `rrtext.FIELDS`/`LABELS`:** five keys are appended:

| key | label |
|---|---|
| 13 | `ORBIT` |
| 14 | `SIZE` |
| 15 | `LEADS TO` |
| 16 | `TRANSIT` |
| 17 | `PLANETS` |

NAV's `nv_tlab` grows by these, about 40 bytes.

**The expander** (`rrgal.expand`):

1. Pick template `v = (h >> 8) mod count`, where `h = mix(seed, i + 1)`.
   `mix(a, b)` is three LCG steps of `a ^ (b * 40503)` (`rrgal.mix`).
2. Copy pic and picid.
3. Copy the title, each field's value and the paragraph, replacing each
   substitution code with its value. Key bytes are copied as they are.

The codes:

| code | name | value |
|---|---|---|
| 01 | NAME | the POI's name |
| 02 | STAR | POI 0's name |
| 03 | PARENT | the parent's name; with no parent, the star's |
| 04 | FACTION | FACTION list [the POI's faction] |
| 05 | BAND | BAND list [the first band whose range +-400 su holds `isqrt32(x^2 + y^2)`; otherwise the last band] |
| 06 | SIZE | SIZE list [0 if the radius is under 30; 1 if under 80; otherwise 2] |
| 07 | DEST | the lane's destination in stage 2; otherwise DEST's default |
| 08 | SECS | the lane's transit time in stage 2; otherwise 5 |
| 09, 0A | HUE, CLS | the HUE and CLASS lists [`(mix(seed, 1) >> 8) mod 6`]: the star's, the same in every panel |
| 0B, 0C | NPL, NGATE | the number of planets and of gates in the record |
| 0D | SPAN | radius / 10 |
| 0E | AGE | 40 + (h & 127) |

Numbers are unsigned decimal without leading zeros.

**Limits and storage:**

- Every expansion stays within 17.12's limits: a title of 8, a value of
  40, a paragraph of 240. `expand` asserts these on every POI it builds.
- Over the 2,000 SETUP seeds, the largest expanded entry is 149 bytes.
- The entry is built in a **192-byte buffer** in the bss of the module
  that owns the panel **[split]**. After the split, that is NAV's screens
  module.
- For a `TK_POI` lookup when head byte 9 is not 0, `nv_tfind` returns
  that buffer and its segment.
- The expander is about 350 bytes **[split]**. It costs one frame's work
  when the panel opens.

**The host reference:** `rrgal.py panel SEED` prints every POI's expanded
entry, both in hex and as text. The guest's `RRSP_TEXT` is diffed
against it, after the host strips its LIVE fields (keys 9 and 10).

A sample, seed 1, POI 0:

`SERA | KIND STAR; CLASS K; PLANETS 4 | THE STAR BURNS ORANGE. THE LANE
CHARTS NAME IT SERA; THE CREWS WHO WORK HERE DO NOT CALL IT ANYTHING.`

*As built (G3).* `rrgal.py` is the reference and these notes follow it
where the text above says otherwise:

- **A generated station's HAIL is generated too** (it was "stays
  authored" above). KESTREL's hails stay authored and keyed by POI; a
  generated system has no such rows, so its stations hailed with nothing.
  `rrgal.HAIL_TEMPLATE` is `TK_TPL` row **1** (`TPL_HAIL_ID`; row 1 is no
  kind's, because `(kind << 2) | v` starts at 4): title `{NAME} CONTROL`
  (16 cells at most, as `HIGHDOCK CONTROL`), the paragraph `{NAME}
  CONTROL. A {FACTION} STATION IN THE {BAND} BAND OF {STAR}. DOCKING IS
  OPEN AND THE FEES ARE POSTED.`, and the options `REQUEST DOCKING` (DOCK)
  and `LEAVE` (CLOSE), copied as they are; pic 1. `rrgal.expand(...,
  hail=True)` and `hail_text` are its reference; `rrgal.py panel` prints
  it under each station. The hail is not part of the record, so no
  GENVER moved.
- **The templates take 1,458 bytes** with their index rows (1,330 before
  the hail row): the TEXT part is **4,455 of 4,608**, 153 to spare
  (`rrtext.py --selfcheck`).
- **The buffer is not bss.** It is `RRT_EXPBUF` = 5,952 in MODELS: the
  last 192 bytes of the loader's 1,536-byte room above the part, free
  once the door has read it (`RR_TEXT_MAX` 6,144 = 4,608 + 1,536). The
  console form's save-under (`NVP_SAVE`) moved up to 6,144 with it.
- **The expander is SCR's `nv_texp`** (the screens module, slot M3):
  `nv_tfind` sends `TK_POI` and `TK_HAIL` there when head byte 9 is not 0
  and returns `RRT_EXPBUF` in MODELS; otherwise `nv_trow` is the index
  lookup it always was. 711 bytes and 64 of bss.
- **SCR's `SELFTEST` verb is the expander's host door** (`sc_door`: BL
  the kind, BH the POI -> AX the entry's offset in MODELS);
  `t_regulus_genmod` drives it under unicorn for every scan and hail of
  204 systems (2,711 entries) against `rrgal.expand`.
- Over 2,000 SETUP seeds the largest scan entry is 151 bytes and the
  largest hail 156: both inside 192, which `expand` asserts.

### 18.10 SETUP's "SYSTEM <seed>" (G2)

**amends 15.1, 15.2 (the SETUP screen, the AREA row):**

- The row's values are the public areas, then KESTREL, then **`SYS
  1A2B`**: the generated system, with its seed in four hex digits.
  *As built (G2):* SHL's `sh_ar` is `FA_NPUBLIC + 1` on SYS; the seed is
  SHL's `sh_gseed`. KESTREL's attract demo shows a public area for the
  row's KESTREL and SYS alike (`FA_NPUBLIC`, as before).
- Every value's field is 8 cells wide. `sh_names`' entries are 7 cells
  today and are padded.
- The seed starts at 1234h. SHL keeps it in its bss between visits to
  SETUP; it is not saved.

The keys, with the AREA row on `SYS`:

| key | does |
|---|---|
| Left, Right | step through the row's values, as today |
| 0-9, A-F (typed) | shift the seed one hex digit left and put the typed digit in the low digit |
| R (typed) | a new seed, from the tick counter (*as built:* one LCG step of SHL's `sh_now`, `x * 25173 + 13849`, so presses a tick apart land far apart) |
| Enter | sets `RRST_SCEN` as today's SYSTEM choice does (`RRSNF_SET \| RRSNF_NEW \| RRSNF_SYS`, `RRSN_AREA` 0), plus **`\| RRSNF_GEN`** and `RRSN_SYSSEED` = the seed; mode `SYSTEM` |
| Esc | back to the title, as today |

- Every seed is legal, 0 included.
- A, E and F are flight keys elsewhere. In SETUP no tick runs, so they
  are typed as digits (6.2).
- The stat bars still show the enemy ship of the row, as for every area.
- You start at the home station, as you do at HIGHDOCK.

### 18.11 Recordings (G3)

**amends 17.14:** nothing in the format changes.

- A SYSTEM flight's `.RRC` already carries the whole record after the
  start state, with its length and CRC in the head. A generated record is
  just such a record.
- **So the generator is not part of the replay's trusted base.** A
  recording replays from the record it carries, under any later GENVER.
  `rrgal.play_generated` replays its deep systems' recordings this way.
- **The host's replay also CHECKS the generator.** When the record's head
  byte 9 equals the GENVER the host knows, and its gates are standalone
  (LANEGATE, FARGATE), the host regenerates the record from bytes 10-15.
  It refuses a record that differs. This is a check on the generator,
  never a dependency on it.
- `rrsim play` gains that check in G3, through `rrgal.play_generated` or
  the same few lines.

*As built (G3):* `rrnav.play_system` plays a GENVER 0 record as before and
hands any other to `rrgal.play_generated`, which regenerates the record
from head bytes 10-15 and refuses a mismatch with a message naming
GENVER; `rrsim.py play` routes every recording that carries a record
through `play_system`. `rrgal.py record SEED --out` writes one
(`record_session`): `tests/regulus/gen-1234-s11.rrc` (SYS 1234, flight 11,
2,500 ticks) is replayed and regenerated by `t_regulus_sim`, which also
refuses a copy with one record byte doctored. In the guest, F9 in a
generated system writes the same format; `regulus-gen-replay` replays it
on the host (an EVT_SELECT from the map's J inside it).

Stage 2's events are in 18.12.

### 18.12 Stage 2: what is pinned now, and what is not

**Pinned now.** These are the owner's answers (REGULUS-GALAXY-PLAN 13).
The plan is the design; this subsection is the frame.

- **The galaxy seed is 16 bits** (Q1: as recommended, not explicitly
  confirmed).
  - A node's system seed is `mix(gseed, node)`.
  - A node's name comes from its own stream, so the map can name a node
    without generating it (`rrgal.galaxy`, `node_context`).
- **The RUN block** is `RRST_RUN`, STATE offsets 5,440 to 7,167 (12.3's
  reservation), laid out as `rrgal.RUN_LAYOUT`.
  - It uses 1,178 of its 1,728 bytes.
  - The save holds the block up to `run_nodes`, plus the start state and
    the current record.
  - The former KNOWN mask (4 bytes) is reserved, because the fog derives
    what is scanned.
- **Keys** (Q4):
  - **M** opens and closes the system map;
  - **G** opens and closes the galaxy map;
  - pressing the other key while one map is open switches to the other.

  G is typed and free today (17.5).
- **The fog** (Q2):
  - Every node and lane is drawn from the start.
  - A node's SCAN shows its name, tier and owner, and the lane's length
    and transit time.
  - Scanned nodes are the current system, the systems one lane from it
    (`FOG_SCAN_LANES` 1), and the visited systems.
  - REGULUS is always named.
  - An unscanned node is a dim dot (a 3-pixel plus on CGA). Its info
    lines say how many lanes away it is (`rrgal.scanned`, `node_info`).
- **No abort in a lane** (Q7), and no control there.
- **Saves** (Q5):
  - The game saves at the return door when you leave mid-run.
  - It also saves ON DEMAND. **Proposed: F9 on the galaxy map.** F9 ends
    the bracket through a return door, writes `REGULUS.RUN` at the door
    through the deferred write path (5.2), and comes back to the map.
  - A save is never written inside the bracket, so it is legal on
    kern_mega.
  - Reloading does not delete the save. The owner: "if they really want
    to savescum the system they can".
  - **Death deletes the save: proposed, and still open for the owner.**
- **A lane in a recording** (Q3: as recommended, not explicitly
  confirmed):
  - `EVT_SYSREC` **4** carries the new system's record, in parts of at
    most 254 bytes, applied at the arrival (*corrected at G6*: this line
    said 2, which is `EVT_SELECT`, the map's J since N6; 18.20).
  - `EVT_LANE` 3 carries the gate's choice (the destination node, and
    from G6 the lane's length: 18.20).
- **The tier is the node's column** (Q8: as recommended, not explicitly
  confirmed).
- **The transit is W1, bent less** (Q6). The pick is `rrgal.LANE_PICK`,
  `W1c`:
  - 7 SQUARE markers and a GLARE in the NAVX packet (17.9 allows 8);
  - the bend is `LANE_BEND`, 192/256 of the nesting limit;
  - every square stays inside the one before it *(checked:
    `lane_nested`, on all three adapters)*;
  - the predicted worst frame is 240k cycles on CGA (75%), 271k on
    Hercules (68%) and 253k on VGA (79%).

**Deliberately not pinned.** The stage 2 waves (G4 to G7) contract these
when they start:

- the galaxy map's layout and draw path;
- the `NM_LANE` mode byte and its tick;
- the arrival's placement;
- the save file's format, beyond its parts;
- CONTINUE's checks;
- the title's RUN row;
- META and the Regulus stub;
- lane events.

### 18.13 Where the code lives, and its bytes

**The generator lives in NAV (slot M2), as `apps/regulus/rrgen.inc`.**

- It is pure computation on the record NAV owns.
- It uses NAV's `isqrt32`, its quarter-cosine table and `zone_of`.
- No other module calls it.
- A module of its own would need a third mode slot (24KB of the claim)
  for 3KB of code.

| part | bytes *(predicted)* | where |
|---|---|---|
| `rg_gen`: 18.4's steps and the retry loop | 1,500 - 1,800 | NAV |
| `rg_check` | 250 | NAV |
| `rg_name` (18.6) | 150 code + 200 tables | NAV |
| the rule tables (18.5) | 700 | NAV |
| **stage 1 in NAV** | **about 2.8 - 3.1KB** | |
| the expander, and its 192-byte buffer (18.9) | 350 + 192 bss | NAV's screens module **[split]** |
| the templates (18.9) | 1,330 | the TEXT part (MODELS at the door) |
| SETUP's row (18.10) | about 250 | SHL (51% of M1 today) |

**[split]: G1 waits for the NAV screens split**, which is in flight, or
makes the split itself.

- Today NAV is 19,121 bytes of image and 1,930 of bss: 85.7% of its 24KB
  (`make regulus` at 165df63). Its screens are about 8.9KB of that.
- Adding stage 1 without the split would pass `rrbudget`'s 90% line.
- After the split, NAV is about 10.2KB of image, and about 13KB with
  stage 1 *(predicted)*.
- The module cache must be rechecked at G1: its tightest machine has
  15,392 bytes to spare today, and the gate rechecks it.

*As built (G1-G3):* the split had landed before G1 (SCR, slot M3), so G1
did not make it. Measured off the listings (symbol spans, not a padded
image):

| part | bytes, as built | predicted |
|---|---|---|
| `rrgen.inc` (`rg_gen` to its end: steps, retry, `rg_check`, `rg_name`) | 3,004 | 1,900 - 2,200 |
| the rule tables (`build/rrgen/rrgent.inc`, `rrgal.py --emit`) | 919 | 900 |
| **stage 1 in NAV** | **3,923** | 2.8 - 3.1KB |
| the expander `nv_texp` in SCR, plus `nv_tfind`'s 74 | 711 + 64 bss | 350 + 192 bss |
| the templates in the TEXT part | 1,458 | 1,330 |

The modules after G3 (`rrbudget`): NAV 14,822 + 67 bss, **60.6%** of M2;
SCR 12,770 + 1,948, **71.9%** of M3; SHL 8,873 + 7,170, **65.3%** of M1.
Every one is under 75%. The module cache's tightest machine (Hercules
with a colour card) has 20,512 bytes to spare (19,696 once the sound
work's SND merged after G3); `rrbudget` warns because
that is under the 24KB it keeps for the modules still to come - a
warning, not a failure, and not moved by stage 1 (the cache holds the
video and 3D modules, not NAV, SCR or SHL).

### 18.14 kern_mega

**The generator needs no `PKG_MEGA` arm.**

- It reads no disk, makes no kernel call, and names no segment or adds
  to one.
- It works on STATE (`RRST_SYS`) and NAV's own bss, through the context
  block's segments, as every NAV routine does (section 3).
- So it runs the same inside a real-mode bracket and a protected-mode
  bracket.

The rest of stage 1 also needs nothing extra on kern_mega:

- the templates come in with the TEXT part, through the existing door
  read;
- SETUP's row is SHL's keys;
- the save (stage 2) is written at the return door.

The rows in 18.15 run on kern_mega as well as on kern_big.

*As built (G3):* checked by INSPECTION, not run. `rrgen.inc`, `nv_texp`
and SHL's row make no kernel call, no file access and no segment
arithmetic: the generator writes `RRST_SYS` through the STATE segment the
context block names, the expander reads the TEXT part and writes
`RRT_EXPBUF` through MODELS' segment from the same block, and the seed
row is keys and SHL's own bss. No `PKG_MEGA` arm was added and none of
`tests/megapkg.txt`'s markers moved. The three G rows boot kern_big
(MartyPC, an 8088); none was run on kern_mega (Bochs or 86Box) in
G1-G3 - that is a gap, owed with the first stage 2 wave that touches a
door.

### 18.15 Tests, and what each wave owes

| row | tier | asserts | wave |
|---|---|---|---|
| `t_regulus_gal` (`tests/unit/t_regulus_gal.py`, written in G0, about 9 s; not yet registered) | fast | `rrgal.py --selfcheck --seeds 16 --galaxies 8`; `emit` is the record; the head's bytes; determinism. Red arms: a tunnel bent past the nesting limit fails `lane_nested`; a doubled pair fails `name_ok` | G0 |
| `regulus-gen-exact` | soak | the guest's `RRST_SYS` after `RRSNF_GEN` equals `rrgal.py emit`, for 64 seeds across every tier | G1 |
| `regulus-gen-setup` | soak | SETUP -> `SYS 1234` -> Enter puts TERUS's home station ahead, on each adapter | G2 |
| `regulus-gen-replay` | soak | a recording made with F9 in a generated system replays to the live checksum in the guest and on the host, and the host's regeneration agrees | G3 |
| `regulus-nav-*` (existing) | soak | unchanged: they cover KESTREL's GENVER 0 path | - |

**What each wave owes:**

- **G1**:
  - `rrgen.inc`, equal to `rrgal.attempt`, `check` and `generate`;
  - the tables, emitted from `rrgal.py`;
  - 18.3's INIT and TICK changes;
  - the NAV owner's two rrnav changes from 18.8.2.
- **G2**: 18.10.
- **G3**: 18.9, in rrtext and in NAV; and 18.11.

*As built (G1-G3)*, each row red-tested by breaking the thing on purpose,
secs measured on this container:

| row | secs | what it covers as built | red |
|---|---|---|---|
| `regulus-gen-exact` (`t_regulus_genmod`) | 20 | 2,051 generations (256 seeds a tier, all eight tiers, plus the refusal path's deepest seeds) equal to `rrgal`; the FALLBACK layout with the limit lowered to 1 in image and reference; INIT and TICK with and without `RRSNF_GEN`; 2,711 expanded scan and hail entries of 204 systems through SCR's door; KESTREL's authored entries still the index's | TIERS' tier-1 planet count doctored in the image; a doctored sun template |
| `regulus-gen-setup` (`regulusgen.py`) | 50 | by keys on CGA, Hercules and VGA: the AREA row to SYS 1234, R, F2F4 typed, Enter, `RRST_SYS` = `rrgal.py emit` and the cycles at the door, 1234 typed back | SHL's Enter without `RRSNF_GEN` (KESTREL flies) |
| `regulus-gen-replay` (`regulusgen.py use`) | 45 | by keys on CGA and VGA in TERUS: hail, dock, four deep scans equal to `rrgal.py panel`, Tab round every POI, the map's J (an EVT_SELECT), F9's recording replayed and its record regenerated on the host (and a doctored one refused), a fight and its music | `nv_tfind` skipping `nv_texp` (no hail text) |
| `t_regulus_sim` | 10 | gains `gen-1234-s11.rrc`: replayed, regenerated from its name, a doctored record refused | the doctored record itself |

`t_regulus_gal` is registered as a soak row (9 s), not fast as planned;
the full `rrgal.py --selfcheck` (102 s) is run by hand.

### 18.16 Measured (G1-G3)

Measured on this tree's G3 build (`worktree-agent-ad6344653fdd44a49`),
2026-12-06. *Predicted* figures are `rrgal`'s and 18.13's.

**Byte-exact (unicorn, the assembled modules):**

- the generator: **2,051 records** equal to `rrgal.py emit` - 256 seeds
  in each of the eight tiers plus the refusal path's deepest seeds. An
  exhaustive search of 8 x 65,536 contexts found that **no seed reaches
  the fallback** and that **five attempts** is the most any takes; the
  fallback layout is proved by lowering the attempt limit to 1 in image
  and reference alike;
- the expander: **2,711 entries** (every scan and every station hail of
  204 systems) equal to `rrgal.expand`, through SCR's door;
- on the glass, by keys (MartyPC): `RRST_SYS` after SETUP's Enter equals
  `rrgal.py emit` for 1234h and F2F4h on CGA, Hercules and VGA, and four
  deep scans and the hail of TERUS equal `rrgal.py panel` on CGA and VGA.

**The generation's cost at the door** (MartyPC's cycle counter at
`rg_gen` and at its return, the 5150 and the XT alike):

| seed | attempts | measured | *predicted* (`rrgal` `C()`) |
|---|---|---|---|
| 1234h (TERUS) | 1 | **341k cycles, 71 ms** | - |
| F2F4h (tier 1's deepest) | 5 | **980k cycles, 205 ms** | 456k |
| `rrgal`'s worst over 5,120 seeds | - | - | 303k, 64 ms |

`rrgal`'s model is about 2.2x low (the guest ran about 18 cycles for
each instruction unicorn counts on the same seed): it counts the draws and arithmetic, not the record
addressing, the name checks' scans or the zone bytes. The pause is paid
**once**, between SETUP's Enter and the flight's first frame (the TICK
after INIT finds the record made, 18.3). A fifth of a second on the worst
seed is accepted; the lever, if one is wanted, is the name scan.

**`JT_DROP`:** 17 of 21,298 arrivals need a catch-up last tick, which
runs at most 6,273 instructions against the drop-out's 9,607 elsewhere;
no change (18.8.2).

**The off-cost of stage 1** (`rrbench.py snapref` at the pre-G1 commit,
`snap`, `offcost`, frames 20-23 of the planet scene on each machine):
Skirmish frames ran no new routine. The one line over 20 cycles (+31 a
frame, VGA, in VID) is in a module whose code is byte-identical between
the two trees (its listing differs only in `rrabi.inc`'s line numbers);
it is the scene's run, not stage 1's. Hercules -11 and CGA -2 cycles a
frame in the routines one tree has. KESTREL's flight pays one byte test
(`[SY+9]`) a panel open and nothing a frame.

**Bytes:** 18.13's as-built table; the TEXT part 4,455 of 4,608; NAV
60.6%, SCR 71.9%, SHL 65.3%.

**`GENVER`** stays 1: G1-G3 moved no record byte (the hail template and
the TEXT rows are not part of the record). Stage 1 bumps neither
**`RR_ABI`** (20 when G1 began; 21 and 22 are the sound and field work's,
merged after) nor **`RR_SIMVER`** for itself (12; 14 is 17.8's grace fix,
carried on the same branch): `RRSN_SYSSEED` and `RRSNF_GEN` lie outside the start
state, and no tick rule changed.

**Interceptions after 17.8's grace fix** (`RR_SIMVER` 14), one host
harness for both (a chain of jumps POI to POI from each arrival, an
interception re-flown under the next seed): KESTREL **12 in 60** jumps,
twenty generated systems **60 in 400**. Generated systems run a little
cooler than KESTREL, so their zone dangers were not retuned (the belt's
90 and the lane's 48 remain the levers).

### 18.17 Stage 2's first wave: the RUN block, the galaxy in NAV, NEW RUN (G4)

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* the RUN block v3 - the saved part 228 bytes with the ship record v3, credits, the background, the arrival's step, the hold, the perks (19.6); NEW RUN by `rrship.new_run(class, bg, gseed)`; `RUNF_DEBUG` 8.

Written before the code (2026-12-06), as 18.12 left these points for "the
stage 2 waves". `rrgal.py` stays the reference: `galaxy`, `node_context`,
`galaxy_bytes`, and **`new_run(gseed)`**, which G4 adds - the RUN block's
bytes as NAV leaves them and the home system's record. `rrgal.py newrun
GSEED` prints both.

**amends 18.12 (the RUN block):** `rrgal.RUN_LAYOUT` changes in two
places, and nothing else moves. In `rrabi.inc` the block's fields are
`RRRN_*`, offsets from `RRST_RUN` (5,440); `t_regulus_genmod` holds them to
`rrgal.run_layout`.

| at | bytes | field | G4 |
|---|---|---|---|
| 0 | 2 | `run_magic` 'RN' | written |
| 2, 3 | 1, 1 | `run_ver` GALVER (1), `run_genver` GENVER (1) | written |
| 4 | 2 | `run_gseed` | written |
| 6, 7 | 1, 1 | `run_node` (home at NEW RUN), `run_from` (0FFh) | written |
| 8 | 2 | `run_flags`: `RUNF_ALIVE` 1, `RUNF_REGULUS` 2, `RUNF_SAVE` 4 | ALIVE |
| 10 | 4 | `run_clock` | 0; nothing advances it yet (G6, G7) |
| 14, 16 | 2, 2 | `run_kills`, `run_jumps` | 0 |
| 18 | 4 | `run_visited`, a bit a node | home's bit |
| **22** | 4 | **`run_gal`** (was `run_resv`, the former KNOWN mask): db the nodes, db home, db REGULUS, db the galaxy's attempts | written; regenerated, never trusted from a save |
| 26 | 16 | `run_ship` | 0; the SHIP RECORD, written by every save (18.22, `RR_ABI` 31) |
| 42, 106 | 64, 32 | `run_loot`, `run_hooks` | 0 |
| 138 | 256 | `run_nodes`: `galaxy_bytes`' 8-byte node records, node 0 first; zeros past the last node | written |
| 394 | 256 | `run_names`: the names, 8 bytes each, NUL-padded; zeros past the last | written |
| 650 | 16 | `run_lane` | scratch (G6) |
| 666 | 512 | `run_stage` | scratch at NEW RUN: the galaxy's candidate lanes |
| **1,178** | **512** | **`run_work`** (new): the galaxy generator's work area | scratch |

The block is now **1,690 of its 1,728 bytes**. `RUN_KEPT` (`run_lane`,
650) is where what NEW RUN writes ends: the guest's bytes `[0, 650)` equal
`new_run`'s, and the rest is scratch. The galaxy cache splits
`galaxy_bytes` (node records, then names, `8 n` bytes each) at the two
fields' fixed offsets, so a node's name is `run_names + 8 i` whatever `n`
is. A node record is `db x, y, tier | sector << 4, faction, nb[4]` (0FFh:
no lane), its lanes in the order `rrgal` appends them (the tree's in Prim's
order, then the extra lanes').

**The galaxy generator in NAV** (`apps/regulus/rrgalg.inc`, %included by
`rrnav.asm` beside `rrgen.inc`) equals `rrgal.galaxy` byte for byte: the
same stream (`gseed ^ 5247h`), one draw a decision in the reference's
order, refusals continuing the stream. Where the reference uses wide
integers the guest uses exact narrower forms:

- squared map distances are 32-bit (up to 250^2 + 122^2), compared as
  such in Prim's tree and the sectors' nearest centre (ties: the lower
  index, as Python's `min`);
- `_seg_dist2(p, a, b) < 36` is `Ex^2 + Ey^2 < 36 ll^2`, with `E = (p - a)
  ll - (b - a) t` - the same floor comparison without a 64-bit product (a
  coordinate of `E` at `6 ll` or more fails at once, so the squares stay
  in 32 bits);
- the extra lanes' candidates (pairs at most 60 apart that are no tree
  lane, by `(d^2, i, j)`) are collected and sorted in **bands of squared
  length**: as many as fit `run_stage` (128 of 4 bytes) at once, a band
  halved when it overflows. The order they are tried in is the
  reference's; the bands only bound the memory;
- a name is `rrgen`'s `make_name` on the node's own stream (`mix(gseed, i)
  ^ 4E4Dh`, 7 letters), the names taken being the nodes' before it -
  generated once the attempt is accepted, since no name draws from the
  galaxy's stream.

**A node's system** (`rrgal.node_context`) is `rrgen` with a GALAXY
CONTEXT: the seed `mix(gseed, i)`, the tier the node's column, the faction
its sector's, the star named for the node (no draws), and one gate a lane -
its bearing `atan2_10` of the lane on the map (NAV's quarter atan table),
named `'>'` and the far node's name (8 bytes), the gates sorted by (bearing,
name) and fanned `GATE_SEP` apart as 18.4.1 step 10 says. 18.4's every
other step is unchanged; the standalone path (SETUP's `SYS`) is byte for
byte what it was, and **GENVER stays 1** (no seed's record moved).

**NEW RUN** (the flow):

1. The title's **N** opens the NEW RUN page: `NEW RUN`, `GALAXY < 2A17 >`
   and its hint. The seed is SHL's (`sh_rseed`, 2A17h at the door, kept
   between visits, not saved); 0-9 and A-F type it and R rolls it exactly
   as SETUP's `SYS` row does (18.10). Esc goes back to the title.
2. **Enter** sets `RRST_SCEN` as `SYS` does - `RRSNF_SET | RRSNF_NEW |
   RRSNF_SYS`, `RRSN_AREA` 0, the ship SETUP's YOU row last chose - plus
   **`RRSNF_RUN` (20h)** and `RRSN_SYSSEED` = the galaxy seed; mode
   `SYSTEM`.
3. NAV, where it sets a SYSTEM flight up (INIT, or the TICK with
   `RRSNF_NEW` pending; 18.3), tests `RRSNF_RUN` before `RRSNF_GEN`: it
   zeroes the block to `RUN_KEPT`, generates the galaxy into it, writes the
   run's fields (the table above), and generates the HOME node's system
   into `RRST_SYS`. Then the block build, as for any system: you start at
   the home station.
4. As in 18.3, the TICK after INIT does not make it all twice: when the
   block is this seed's fresh run ('RN', the seed, at home, ALIVE, no lane
   crossed, no tick on the clock) and `RRST_SYS` is the home system's head
   (GENVER, `mix(gseed, home)`, its tier and faction), only NAV's block is
   reset.

**The cost lands at the same place as SYS's**: once, between the page's
Enter and the flight's first frame, inside the bracket - in NAV's INIT,
which runs before the cockpit's first draw because NEW RUN empties slot M2
first (`sh_rungo`, 18.18; `RR_ABI` 31). The prediction
was the galaxy's 0.19 s mean and 0.54 s worst plus a system (18.16's
71-205 ms); 18.18 has what MartyPC measured - about seven times that.

**The SELFTEST door** (18.3's) grows a selector in DH: 0 a standalone
system (AX the seed, DL the tier: as before); **1 NEW RUN** (AX the galaxy
seed: the block and `RRST_SYS`, step 3 above); **2 a node's system** (DL
the node, of the galaxy in the block) into `RRST_SYS`.

**Where a run is** is the block's `run_node` (STATE 5,446), read by a host
through the debug block's segments; G5's map is the player's view of it.

**amends 6.2, 16 and 17.5 (the debugger's key):** the owner's decision
(REGULUS-GALAXY-PLAN 13.5) makes **F10 the run's SAVE NOW** (G7 builds
it). So the debugger moves to **Shift+F10** (5D00h: a chord every PC
keyboard sends, the 83-key XT's included; Shift is no flight key, and F1
to F8 stay the options' range). The spine takes Shift+F10 in every mode,
never queued, as it took F10. **Plain F10 is reserved**: the spine drops it
(never queued, so no mode reads it) until G7 gives it the save. F9 stays
the recording's save.

**What G4 does not do** (G5-G7): the galaxy map, `G`, the gates' choosing
form; the lane and arrival; the save, CONTINUE, death, REGULUS. A run's
gate is still `IA_GATE`'s `GATE NOT YET AVAILABLE`, and its panel's DEST
and SECS are 18.9's defaults (`THE DARK`, 5 s) until G5 hands the expander
the lane.

**`RR_ABI` 25** (the RUN block's `RRRN_*`, `RRSNF_RUN`, the spine's keys;
23 is the props', 24 unused). **`RR_SIMVER`** does not move (15, the props'
and the grace fix's): the block lies outside the start state, and no tick
rule changed. **GALVER** stays 1 and **GENVER** 1.

### 18.18 Measured (G4)

**The cost of NEW RUN, on MartyPC** (`regulus-run-new`: MartyPC's cycle
counter at NAV's `rg_newrun` and its return in `nv_reinit`, a 4.77 MHz
8088): galaxy **C0DEh** (28 nodes, two attempts, home CYKOS) takes
**6,448,334 cycles, 1.35 s**, the same to a few cycles on CGA, Hercules
and VGA, once - the TICK after INIT finds the run made (`rg_runok`). The
pause lands between the NEW RUN page's Enter and the flight's first frame,
inside the bracket, **with the page and its `GENERATING...` still on the
glass** - which, as G4 and G5 built it, was true only of a window's FIRST
run. NAV made the run in its INIT when the mode change LOADED it (the
spine's `rr_setmode`: the slots' loads, each INITed, then `rr_video`'s mode
set and VID's cockpit); a NAV still in slot M2 from an earlier flight (the
title's rows leave M2 as it is) was not loaded again, so the run was made in
its first TICK (`RRSNF_NEW` pending, `nv_reinit`), after `rr_video` - 0.8
to 2.2 s of an EMPTY cockpit (18.19's finding). **G7's follow-ups
(`RR_ABI` 31)**: SHL's `sh_rungo`, NEW RUN's and CONTINUE's way in, queues
`RRSV_MODREQ` with `RRQ_UNLOAD | RRS_M2` before it asks for `SYSTEM`; the
requests run in order between frames, so the mode change always LOADS NAV
(a copy out of the module cache, no disk) and its INIT makes the galaxy and
the node's system before the cockpit is drawn. Nothing the simulation does
moved: INIT made the first run of a window this way already and the TICK
after it finds it made, so **`RR_SIMVER` does not move** and no recording
changed. `regulus-run-new` (a second NEW RUN, NAV resident) and
`regulus-run-save` (CONTINUE with NAV resident) hold the order: a
breakpoint at NAV's `rg_newrun` / `rg_cont` is reached BEFORE one at the
spine's `rr_video`.

That is **about seven times the plan's prediction** (0.19 s mean for the
galaxy, from `rrgal.py`'s cost model): the model priced the decisions, not
the 32-bit distance arithmetic and the lane tests the 8086 does for each.
By unicorn's instruction counts (`regulus-gal-exact`), at C0DEh's 17.7
cycles an instruction:

| galaxy | attempts | instructions (NEW RUN) | of which the home system | at 4.77 MHz |
|---|---|---|---|---|
| 2A17h | 1 | 230,874 | 16,284 | ~0.86 s (predicted from C0DEh's ratio) |
| C0DEh | 2 | 363,350 | 18,428 | **1.35 s measured** |
| 2169h | 3 | 602,506 | 17,988 | ~2.2 s (predicted; three attempts is rare) |

The mean over `regulus-gal-exact`'s sixteen seeds is 215,227 instructions,
about **0.8 s**. Where the time goes (C0DEh, by routine): the attempt's
loops 25%, the cells' and nodes' points 17%, the node records 11%, the
crossing test 11%, squared distances 10%, the near-node test 6%, the
degree and hops check 6%; the names 4%. Nothing dominates, so a faster
galaxy is a different algorithm (a grid for the candidates, a cached
distance table), not a hot loop; G4 leaves it, since it is paid once a
run. A first optimisation pass (direct record loads in the distance, the
tree test by Prim's parent) took about an eighth off (2A17h and 1234h:
260,000 instructions a run to 227,000).

**Bytes** (`rrbudget`, after the merge with the props): NAV **17,754** +
67 bss = **72.5%** of M2's 24 KB (60.8% before G4: the galaxy generator,
`rrgalg.inc`, is about 2.9 KB); SHL 9,154 + 7,170 = 66.4% of M1 (65.3%
before: the NEW RUN page); the spine 8,358 + 595 = 72.9%. No slot crosses
the 75% warning. The module cache's spare on the tightest machine is
16,064 bytes, under rrbudget's 24 KB line - a warning that stood before G4
(NAV's growth takes about 2.9 KB of it).

### 18.19 The galaxy map, the gate's choosing form, `EVT_LANE` (G5)

**Superseded in part by 18.25.1 (2026-12-07): a gate leads to its own
system.** The CHOOSING form below - mode `DOCK` at a run's gate, GO, the
arrows among the lanes, `nv_gcho`, `nv_gpend` - is gone; the ring's
aperture enters the gate's own lane at once, the offer's Enter shows the
gate's page, and the map is the looking form only, for planning. What is
said here of the looking form, the fog, the screen, `EVT_LANE`, the link's
`RRSL_LANE` and the gate's scan stands.

Written before the code (2026-12-06), as 18.12 left "the galaxy map's
layout and draw path" to the stage 2 waves, and corrected AS BUILT (GO's
frame of delay, the tests, the `GENERATING...` finding, Measured below). `rrgal.py` stays the
reference: `node_info` (the info lines), **`gmap_top`**, **`gmap_foot`**,
**`gmap_step`** (the arrows and Tab), **`gate_node`** (the node a gate
leads to) and **`gmap_start`** (where the selection starts), which G5 adds;
`galaxy_map` draws the picture the guest is held to by eye.

**Where it lives.** SCR (slot M3), `apps/regulus/rrgmap.inc`, %included by
`rrscr.asm` after the system map, whose primitives it uses (`nv_pset`,
`nv_tline`, the small font). It reads the RUN block (18.17: `run_gseed`,
`run_node`, `run_visited`, `run_gal`, `run_nodes`, `run_names`,
`run_jumps`) and never the galaxy generator. No new mode: the LOOKING form
is mode `MAP` with SCR's bss byte `nv_gal` 1 (the system map is `nv_gal`
0); the CHOOSING form is mode `DOCK` at a gate in a run.

**A run's flight** is one whose `RRSN_FLAGS` has `RRSNF_RUN` and whose
block has 'RN': only then is there a galaxy. Elsewhere (KESTREL, SETUP's
`SYS`, a Skirmish) G answers `NO GALAXY CHART` on the message line, the map
says nothing of a galaxy, and a gate is 17.10's placeholder as before.

**The keys (amends 17.5).**

| key | where | does |
|---|---|---|
| **G** | SYSTEM, out of contact, in a run | the galaxy map (LOOKING form); in contact `NAV OFFLINE`; not in a run `NO GALAXY CHART` |
| G, Esc | the galaxy map (looking) | back to SYSTEM |
| M | the galaxy map (looking) | the system map (switches; M there closes it) |
| G | the system map, in a run | the galaxy map (switches) |
| arrows, Tab | the galaxy map | the selection: `gmap_step` |
| Enter | the CHOOSING form | GO: the lane to the selection (below) |
| Esc | the CHOOSING form | stay: back to SYSTEM, nothing recorded |

**`gmap_step(g, at, sel, key, choosing)`** - the candidates are `at`'s
neighbours in their record order (choosing) or every node in index order
(looking). Tab: the candidate after `sel` in that order, wrapping (the
first when `sel` is none of them). An arrow: of the candidates other than
`sel`, with `(dx, dy)` = the candidate's map place less `sel`'s (y down),
`along` = dx (Right), -dx (Left), dy (Down), -dy (Up) and `across` the other
axis's absolute value, those with `along > 0`; the least `along + 2
across`, ties to the earlier candidate; none: `sel` stays.

**Where the selection starts** (`gmap_start`): looking, `at`; choosing, the
node the gate HERE leads to (`gate_node`: the neighbour whose name is the
gate's name after its '>', 7 letters at most), else the first neighbour.

**The screen** (drawn once whole, then only what a step changes):

| | CGA, VGA/EGA (320 x 200) | Hercules (720 x 348) |
|---|---|---|
| the map | 256 x 128 at (4, 11), a map unit a pixel | 512 x 256 at (8, 22), a unit 2 pixels |
| text | the small font, 6-row lines | the 8x8 font |
| top line, row 2 | `gmap_top`: `GALAXY 2A17  NOMAR  JUMPS 0` - **the run's seed** (G-S15) | the same |
| info lines | three, under the map: `node_info`'s | the same |
| foot | `gmap_foot`: `ARROWS PICK  ENTER GO  ESC STAY` (choosing) or `ARROWS LOOK  M SYSTEM  G BACK` | the same |

In order: the screen black; every lane (the current system's solid, a
lane both of whose ends were visited dotted 1 in 2, every other dotted 1
in 4 - dim); the names (opaque, the small font or 8x8, a byte column right
of the node: every SCANNED node's and REGULUS's); the nodes over them
(REGULUS a star; a visited node filled 3 x 3; another scanned node a
hollow 3 x 3; an unscanned one a 3-pixel plus, dim; home ringed; where you
are a cross); then the selection, a 9 x 9 square drawn by XOR, so a step
takes the old one away with the same call and draws the new one, and the
info lines again (opaque, whole). Sizes double on Hercules. Colours are the
system map's roles (`NVC_VAL` bright, `NVC_LAB` dim, `NVC_HOT` REGULUS and
the selection); VGA keeps them, so the plan's tier colours are not built.

**On two pages** (13.3: mode 0Dh and a lone Hercules) the whole screen is
drawn on page 0 alone and copied to page 1 (`nv_p1x`, `nv_scopy`, the
viewfinder's N8 pattern); a step's few changes are drawn on both.

**The fog** is 18.12's: scanned = the current node, its neighbours
(`FOG_SCAN_LANES` 1) and `run_visited`. An unscanned node's info lines are
`> UNSCANNED  N LANES AWAY` / `NO SCAN: NOT ON A LANE FROM HERE`; REGULUS
is always named. Hops are breadth-first over `run_nodes` (`rrgal.hops`).

**The choosing form** (*gone: 18.25.1*). At a gate in a run - HERE's action `IA_GATE` - the
gate's two ways in both end in mode `DOCK` with that gate HERE:

1. **the offer**: Enter at the gate (17.10: inside 300 m, under the
   docking speed): NAV's tick asks for `DOCK` as it does today;
2. **the ring**: a SYSTEM frame whose packet carries `EV2_GATE` (12.11: the
   ship in the aperture) - SCR asks for `DOCK`, once per passage (its latch
   `nv_gringl` clears on the first SYSTEM frame without `EV2_GATE`).

SCR's `DOCK` frame then draws the galaxy map in its choosing form instead of
17.10's placeholder (`GATE TRANSIT NOT YET OPEN` stays the text of a gate
outside a run). Neither way into it is a tick; neither is recorded.

**GO** (Enter in the choosing form) holds the chosen node + 1 in SCR's
`nv_gpend` and asks for `SYSTEM`; SCR's **first SYSTEM frame** writes it to
the link's new cell **`RRSL_LANE`** (SCENE + 1536 + 10: db the node + 1, 0
none; `RRSL_SIZE` 12), and **NAV's next TICK takes it**, as it takes the
map's J (17.14). The frame of delay is for the note: SHL empties the
message line on a flying mode's first frame (`sh_flight`'s entry), after
NAV's FRAME, so a note NAV said on that frame was gone before it was seen
(found by `regulus-gal-map`). The tick takes:

- the NAV block's new byte **`lane`** (`NVB_LANE`, block offset 118, then a
  pad byte; `rrnav.NAV_BLOCK`) = the node: **the published choice**. It is
  0FFh in every block `nav_init` makes and nothing in G5 clears it;
- a record of hold 0 and word **`EVT_LANE` 3** | node << 8 in FLT's ring
  (none when the ring is full), which SHL's F9 writes as (0, 3, 1, node)
  and `rrsim.apply_event` applies by setting the block's `lane` - so a
  recording replays the choice;
- the message line's `LANE NOT YET OPEN` (`RF_LANE` 9; `RF_NOCHART` 8 is
  `NO GALAXY CHART`). **That note is G5's stand-in for the lane**: the ship
  stays where it is.

**As G6 merged** (18.20): the take is the lane's (`nv_lpre` in
`rrlane.inc`; G5's block after `.nj:` is gone), the pad byte is `llen`, the
ring's word is `(80h | llen) | node << 8`, F9 writes it as (0, 3, 2, node,
llen) and `apply_event` sets both bytes; the tick that takes the choice
starts the lane, and `lane` holds the destination until the arrival writes
0FFh. `LANE NOT YET OPEN` and `RF_LANE` are gone.

**THE JOIN FOR G6.** The choice is the NAV block's `lane` byte, set by the
TICK (guest) and by `EVT_LANE` (host and replay) before the tick runs; G6's
tick reads it (and clears it when it starts `NM_LANE`) in place of G5's
note, which is the one `mov byte [es:NP_RF], NVRF_LANE` in `nv_tick`'s take
of `RRSL_LANE` (`rrnav.asm`, the block after `.nj:`, before `.nl:`); the
ring record beside it stays. The RUN block is not written by G5: `run_lane` and `run_from`
stay G6's. (*As joined*: the paragraph above, and 18.20's "A gate's
choice".)

**The gate's panel (amends 18.9, 18.17).** In a run, a gate's scan shows
its lane: DEST = the far node's name and SECS = `lane_secs` of the lane's
length (`isqrt` of the squared map distance) - the expander finds the node
by `gate_node`. Outside a run, 18.9's defaults (`THE DARK`, 5 s) stand.

**`GENERATING...`** (amends 18.17's flow, step 2): the NEW RUN page's Enter
writes `GENERATING...` over the page's hint line (SHL draws both pages
where there are two; padded to the hint's 31 cells, so it is one opaque
pass) before it asks for `SYSTEM`. **As G5 built it the line covered the
mode change, not the generation** whenever NAV was still in slot M2 (a
second run in one window): the run was made in NAV's first TICK, after
VID's cockpit, and the 0.9 to 1.35 s showed an empty cockpit. **Fixed in
G7's follow-ups (`RR_ABI` 31)**: NEW RUN empties slot M2 before it asks
for `SYSTEM`, so NAV is loaded and its INIT makes the run before the
cockpit is drawn - the page and this line stay up through it (18.18).

**Numbers.** `RR_ABI` **27** (the link's `RRSL_LANE`, `RRSL_SIZE` 12, slot
M3 28 KB). `RR_SIMVER` **17** (the block's `lane` byte, 0FFh in the start
state, and `EVT_LANE`): the recordings are regenerated. GALVER and GENVER
stay 1. (26 and 16 were left for G6, which merged after G5 and took **28**
and **18**: 18.20.)

**Slot M3** grows from 20 to **28 KB** (2's table), the way `RR_ABI` 17
made it: SCR is **18,237** bytes (16,055 image + 2,182 bss) - 89.0% of a
20 KB slot, just under `rrbudget`'s 90% failure and over its 75% warning;
**63.6%** of 28 KB. The galaxy map cost SCR about 4.4 KB (13,817 at
`RR_ABI` 17; the N8 merge's drawing changes are in the difference too). The
launch claim grows by 8 KB, to 378 KB (2; 53.5 KB under the ceiling).

**Tests** (as built: no SELFTEST selector was spent on it).
`regulus-gal-mapx` (`tests/unit/t_regulus_galmap.py`, host, unicorn): the
map's routines entered NEAR at their listing offsets in a copy of the
private tree's `rrscr.bin` whose drawing procs are a `ret` and whose
`nv_gtext` - the one way a line reaches the glass - is hooked to read
`nv_gtb`: over 12 galaxies and five run states each, `nv_gopen` looking and
choosing at every gate (the top line, the three info lines, the foot, the
start) and `nv_gstep` for every key from every node equal `gmap_top`,
`node_info`, `gmap_foot`, `gmap_start` and `gmap_step` (12,196 cases);
the expander's gates in and out of a run equal `rrgal.expand` with and
without DEST and SECS (414 entries); `EVT_LANE` recorded and replayed by
`rrsim`. Red arms: the arrow score's `shl cx, 1` and `lane_secs`' divisor
doctored in the image. `regulus-gal-map` (`tests/regulusgen.py map`,
MartyPC, by keys on CGA, Hercules and VGA): G, eight arrows and Tab equal
to `gmap_step`, M and G, G out; the system map's J to the LANEGATE (the
home's dangers poked to 0 so no interception lands on the keys' timing), Z
held, L poked 225 m ahead: the offer's Enter opens the choosing form at
`gmap_start`; arrows; Esc stays (no lane); W and L poked onto the ring's
way through, A held: the aperture opens it again; Enter: `lane`, the
ring's record (0, 3, node), the link taken, `LANE NOT YET OPEN` still said
2 s on; SETUP's `SYS` 1234: G is `NO GALAXY CHART`. Red: GO's node + 2.
*From G6* Enter flies the lane: the row checks NM_LANE, `lane` and `llen`,
the record (0, 80h | llen, node), the arrival's RUN block (node, from,
JUMPS 1, both visited bits) and that G then opens the map on the new node
with the old one visited (18.20).

**Measured** (MartyPC, a 4.77 MHz 8088 / the XT's VGA; galaxy 2A17h at
NOMAR, 30 nodes): the map's OPENING - `nv_gopen` to its last call, the
selection's XOR - **2,155,388 cycles, 452 ms on CGA; 4,223,642, 885 ms on
Hercules; 2,232,648, 468 ms on VGA**: the whole picture is drawn once and
copied, so this is the price of G and of a gate's choosing form, paid once
each; Hercules pays the x2 map's lanes and the 8x8 text on 64-byte lines.
An arrow's step up to `nv_ginfo` (the candidates, the scores, the XOR off
and on) is **48,483 cycles (10.2 ms) on CGA, 55,351 (11.6 ms) Hercules,
49,329 (10.3 ms) VGA**; the three info lines follow it. Both pages read
back from VRAM equal after the opening and after every step, on Hercules
(B000h, B800h) and VGA (A000h, page 4 at 7D00h).

### 18.20 The lane and the arrival (G6)

Written before the code (2026-12-06) and corrected AS BUILT after the merge
with G5 (18.19): the way in is G5's choosing form, the temporary rule is
gone, the numbers are `RR_ABI` 28 and `RR_SIMVER` 18, and 18.21 is what was
measured. G6 starts from "a destination node has been chosen" and ends with
the player flying in the destination's system. `rrnav.py` and `rrgal.py`
stay the reference: `rrnav.nav_tick` grows the mode **`NM_LANE`** (4),
`rrgal.lane_packet` is the tunnel's packet, `rrgal.Run` flies a run
through lanes on the host and `rrgal.run_lanes` records one.

**A GATE'S CHOICE, TAKEN** (the one way in): the link byte **`RRSL_LANE`**
(SCENE `RRSL` + 10, 18.19) = the destination NODE + 1 (0: none). G5's
choosing form wrote it in a FRAME - since 18.25.1 SCR's `nv_gring` does, as
the ship enters a run's gate's ring, for that gate's own node (a test host
may poke it); NAV's next
TICK takes it - `nv_lpre`, at the tick's start, writes 0 back whatever it
then does. It is acted on only in a RUN (the RUN block's `run_magic` 'RN'
and `RUNF_ALIVE`), in mode `NM_AREA` and for a NEIGHBOUR of the node the
player is in (one of `run_node`'s four cache bytes; so never `run_node`
itself and never a node off the galaxy - 18.23.3); anywhere else - in a
lane, in a drop-out, out of a run, a non-neighbour - it is dropped and
nothing is recorded (there is no abort: the owner). Taken,
NAV's `nv_lreq`:

1. writes the NAV block's **`lane`** (18.19's byte: the node) and
   **`llen`** (the byte after it, G5's pad: the lane's MAP LENGTH,
   `isqrt(dx^2 + dy^2)` of the two nodes' cache records, at least 1 -
   `rrgal.lane_len`) - the REQUEST;
2. puts **`EVT_LANE`** in FLT's ring: hold 0, word `(80h | llen) | lane
   << 8` (a length is under 128: the map is 256 x 128 and no lane is near
   128 long); SHL's F9 writes it as `(0, 3, 2, lane, llen)`, and the
   reference's `apply_event` writes the two bytes into the block - so a
   recording replays the request whoever made it;
3. ticks on: step 7 sees the request (below), the same tick.

NAV does not check that the node is a neighbour: the form offers only the
system's own lanes (a host that pokes another node gets a lane to it, and
its arrival finds no gate named for the system left - `regulus-lane`'s red
arm).

*The temporary rule* (flying through a gate's aperture, `FEV2_GATE`,
entered the lane to the node the gate names) carried G6 until G5's form
existed; it was REMOVED at the merge, with its test path, and no code
names it.

**The NAV block** (`RR_SIMVER` 18): G5's `lane` (block offset 118, 0FFh
none) and **`llen`** (119, 0 none) - 120 of its 128 bytes. `nav_init`
writes `lane` 0FFh. `lane` holds the destination for the whole lane and
is 0FFh again from the arrival.

**`NM_LANE` in `nav_tick`** (17.8's step 7; every other step as it is):

- **AREA** with `llen` (a request): ENTER THE LANE, before N, J and the
  offer: `depart` (the encounter and the local object left), mode
  `NM_LANE`, `jt` 0, `jn` = `lane_ticks(llen)` (6 s at 16 map units, 9 s
  at 64: 218..328 ticks since 18.25.2; 3 to 8 s, 109..291, until then), `here`, `sel`, `dest`, `tbest` 0FFh, the flags
  `OVERLAY`, `CONTACT`, `OFFER`, `LONG`, `TAB` cleared, no area item
  (`nitem` 0), `grace` 0; the row **`LANE`**. Nothing else this tick.
- **LANE**: no key does anything (the owner: no abort in a lane). `jt`
  += 1; when `jt` reaches `jn`, THE ARRIVAL:
  1. the system record is replaced IN PLACE by the destination's (the
     reference: `st.lane_sys`, the bytes a host or `EVT_SYSREC` gave; the
     guest: the record it generated during the lane, below);
  2. the ARRIVAL GATE: the POI of kind GATE named `'>'` and the name of
     the system left (its light's name: a node's star is named for it);
  3. `P` = `P0` = `Ps` = the gate's place; `W` = `rebase(W, unit14(the
     light's place - P))` - the nose on the sun, the up kept as near as
     it can be;
  4. `here` = the gate, and the local object the GATE (`local_object`
     with no line), **behind**: `L` = (0, 0, -`ARRIVE_HU`);
  5. `dest` = the light, so the drop-out pins the SUN (`drop_pin`: `here`
     when it is a body, else `dest`), at its true direction (no item) -
     the tunnel's vanishing point is the view's centre, where the sun is
     then drawn: nothing hops;
  6. `lane` 0FFh, `llen` 0; the drop-out as a jump's arrival: mode
     `NM_DROP`, `timer` `JT_DROP`, `charge` `CHARGE_T`, `grace` 0 (an
     arrival earns none: `RR_SIMVER` 14), the OVERLAY OFF (the owner: at
     every subspace exit); the row `SYSTEM`.
- **Step 9**: a lane's word is `IN_KEEP`'s, as a jump's.
- **FLT's things** (`rrsim.things_tick`, `RR_SIMVER` 18): `NM_LANE` empties
  the area things' table as `NM_JUMP` does - a lane leaves everything
  behind.

The danger tier of the new system is its node's column (18.12, Q8: the
generator's `node_context`). A planet's PHASE needs nothing new: it is the
light's direction from the planet's own place (17.9), the same in the
drop-out and the area, so it cannot jump across the arrival; the lane
draws no planet.

**THE RECORD, `EVT_SYSREC` 4**: a recording carries the WHOLE destination
record at the arrival, so a replay needs no generator and no galaxy: the
record's bytes (its length as 17.14's head counts it) in parts of at most
254, `(0, 4, n + 1, part, n bytes)`, part 0 first, all before the arrival
tick; `apply_event` collects them into `st.lane_sys`. The guest's ring
holds one hold-0 record, word `4`, at the arrival tick; SHL's F9 writes the
parts from `RRST_SYS` (`sh_sysrec`; SHL's save buffer grows by
`RRSY_MAX` + 16). **`EVT_SELECT` is 2 and `EVT_LANE` 3** (18.12's
"EVT_SYSREC 2" is corrected there).

**The guest generates during the lane, in slices**: at the lane's entry
NAV copies `RRST_SYS` (the system left) to **`run_stage`**; from the
lane's first tick it generates the destination (`rg_node`) INTO
`RRST_SYS`. The generator is a COROUTINE (`nv_gstep`, `rg_yield`):
`rg_yield`, called at three loop points of `rrgen.inc` (a POI placed, a
zone, a retry), counts a budget down and at 0 saves the generator's stack
between the slice's base and SP (its registers and flags on top) to
`run_work` and unwinds to the tick; the next lane tick copies the bytes
back under its own SP and returns into the generator. The budget is
**`NV_GSLICE` = 2** yields a tick in the lane's first half and
**`NV_GSLICE2` = 8** in its second; a frame deeper than `RW_MAX` (256
bytes) does not yield there. Nothing the generator keeps names a stack
address (no BP frame, no pointer to a local), so the frames may land at
another SP; DS and ES are taken from the tick, never from the saved
frames, so a module or STATE that MOVED between ticks (66) is harmless. A
generation not finished at the arrival tick is finished there whole (a
stall - never seen: 18.21). During the lane `RRST_SYS` is half made and
nothing reads it: NAV's lane tick and frame touch no POI, SCR's frame in
`LANE` takes the keys and draws no screen, SHL takes its record from
`run_stage`.

**F9 across a lane** (15.4, 17.14): the head's record is the system the
SEGMENT began in. **`RRLN_HDR`** (`run_lane` + 0) says which: 1
`run_stage`, 0 `RRST_SYS`. NAV sets it at a lane's entry, and at every
tick's start compares the ring's (`RRST_FIGHTS`, `RRSR_T0`) with the pair
it saw last (`RRLN_FIGHTS`, `RRLN_T0`): a FRESH segment begun outside a
lane sets it 0; one begun inside a lane leaves it 1. So a saved segment
holds at most ONE arrival, its record in `RRST_SYS`. A lane entered while
the segment already holds one (`RRLN_HDR` 1 out of a lane) would need two
records: NAV sets **`RRSRF_LOST` (4)** and `RRSRF_FULL` on the ring -
nothing is recorded until the next 256th tick's fresh segment, and F9
meanwhile answers that there is no recording (at most 255 ticks). SHL
refuses a LOST ring like an empty one. `fl_rec`'s fresh segment writes the
flags anew.

**A fresh segment's start state** (*superseded by 18.25.4*: FLT now begins
it at the END of its tick, so the start state is the state before the next
tick whole, and NAV's `nv_rpre`/`nv_rfix` and their kept block are gone)
(found by `regulus-lane`, fixed in NAV):
FLT begins a fresh segment in ITS tick, after NAV's, so the start state it
copies (`FSIM_START`: the simulation block and NAV's) held NAV's block one
tick ON - a replay from it ran NAV a tick ahead, and a lane's events landed
a tick late. NAV now keeps its block as the tick BEGAN whenever FLT will
begin a segment in that tick (`nv_rpre`: the ring FULL and the tick a
multiple of 256; the copy in `run_work` + 266), and once FLT has run
(`nv_rfix`, at the next tick's start or the next frame, before SHL's F9)
puts it in `RRST_RSTART`'s NAV block if FLT did begin there (`RRSR_T0`
that tick, the ring no longer FULL). It is a fix to every segment, not to
lanes only; a segment that began without a lane replayed before only
because nothing in NAV's block had changed in that tick.

**The tunnel** (W1c, the owner's "bend slightly less so they stay more
visually inside the tunnel"): NAV's FRAME in mode `LANE` (`nv_flane`)
writes the WHOLE packet, as a jump's: no object, no backdrop, 12 dust
particles at `RRSC_MOVE` 120, no streak, and the NAV extension's markers -
exactly `rrgal.lane_packet(jt, jn, g)`:

- `ph` = `(jt * 16) & 255`: a square travels a sixteenth of its slot a
  tick (an eighth a frame);
- the bend `(ax, ay)` = `lane_bend_max(g)` (the nesting limit) times
  `LANE_BEND` / 256 (192: three quarters of it), `rg_lbend` by `RRG_FMT`;
  its direction `a` = `(40 + ((jt * LANE_TURN) >> 1)) & 255` of 256,
  through `sin10(4 a)` and `cos10(4 a)`; its envelope `env` = `min(256,
  ((jn - jt) << 10) // jn)`, straightening over the lane's last quarter so
  the glare ends on the nose; `bx` = `(((sin * ax) >> 14) * env) >> 8`,
  `by` the same with cos and `ay` (arithmetic shifts);
- square `s` = 0..6 (`LANE_SQ` 7): depth `u` = `((s + 1) << 8) - ph`,
  `half` = `(LANE_FAR_HALF << 8) * LANE_SQ // u`, left out when over
  `hmax` = `h // 2 - 2` or under 2; `far` = `((hmax - half) << 8) //
  hmax`, squared `>> 8`; centre `(w // 2 + ((bx * far) >> 8), h // 2 +
  ((by * far) >> 8))`; style SQUARE, ink `LANE_INK` (violet 6) when `(s +
  (jt >> 4)) & 1` is 0, else `LANE_INK2` (beam 2), so a square keeps its
  ink as it comes; tag 0;
- THE MOUTH (18.25.2): square `s` is left out when `s + (jt >> 4)` >=
  `jn >> 4` - none is born after the (`jn >> 4`)th, so the last ones pass
  the ship by the lane's end and it flies out of the tunnel's mouth;
- THE ENTRANCE (18.25.5): ... and when `s + (jt >> 4)` < `LANE_SQ - 1`
  - none before the farthest of the lane's first tick, so the tunnel
  begins as one square at the far end and comes toward and past the ship;
- last, the GLARE at `(w // 2 + bx, h // 2 + by)`, half 1, `INK_GLARE`.

At most 8 markers (7 and the glare), the packet's limit, written straight
into SCENE's `RRSNX_MARK`. `rrgal.py lanecheck` proves every frame NESTED -
each square inside the one before it, the glare inside the last, as R3D
draws them - for the shortest and longest lane on every adapter; R3D draws
these packets exactly as `rrrender` does (`rrexact.py ... lane`, 18.21).
The message line is **`LANE TO <NAME>`** (`nv_lnote`, said as the lane
starts; it survives SHL's first-frame clear, 18.19, because the lane's
first frame comes a tick after the row is asked for). On CGA, a one-page
card, a frame of the tunnel can be seen half drawn (the squares' old and
new edges together) - as every scene there; the two-page cards show only
finished frames.

**The mode row `LANE`** (`RRMO_LANE` 10, `RR_NMODE` 11; 15.1): the stages
of `JUMP` - NAV's TICK, then FLT's (by the word NAV hands it, which FLT
records); the frame M3, M2, W2, V's HUD and present, M1. Flags `RRMF_KEYS
| RRMF_CKPT` (entered from SYSTEM - GO asks for SYSTEM first and the link
is written on its first frame, 18.19 - so the cockpit stands). SHL treats it as `JUMP` (F9, Esc, the notes); DBG names it `LANE`.
**The song** (14.3): `lane` (`SONG_LANE`, `music/jump.rrs`), and `LANE` ->
`SYSTEM` is the ARRIVE sting, which ends it.

**The RUN block at the arrival** (the guest's, outside every CRC):
`run_from` = `run_node`, `run_node` = the destination, `run_jumps` + 1,
its `run_visited` bit - which is what G5's map reads, so after an arrival
G opens on the new node, `JUMPS` counts it and the old node is drawn
visited. `run_lane`: `RRLN_HDR` (db), `RRLN_GEN` (db: 0 idle, 1
generating, 2 made), `RRLN_FIGHTS` (dw), `RRLN_T0` (dw). The coroutine's
bytes (`RW_*`) and the fresh segment's kept block (`NV_FIXT`, `NV_FIXB`)
are in `run_work`, free in a flight: the galaxy generator uses it at NEW
RUN and CONTINUE, and `rg_node` only past its 432nd byte (an assembly-time
`%error` holds both under it).

**kern_mega**: the lane adds no segment arithmetic and no new segment. It
is computation on STATE and NAV's own image through the selectors the
spine handed NAV, with the same overrides the rest of NAV's tick uses; the
coroutine moves stack BYTES (return offsets and register values, never a
segment) between SS and STATE, and takes DS and ES from the tick at every
resume, so a STATE that is an LDT selector - or a block that moved between
ticks - is harmless; the tunnel is a marker packet R3D draws as it draws
any other. No `PKG_MEGA` arm is needed and the lane behaves on kern_mega as
on kern_big (`regulus-lane` is not yet run on kern_mega's disks: 18.21).

**Space** (`rrbudget`; bytes by symbol span, the merged tree against G5's
50221b251): NAV **19,620** + 97 bss (18,012 before: **+1,608**) -
`rrlane.inc` 1,583 (`nv_flane` 464, `nv_larrive` 405, `nv_t_lane0` 131,
`nv_lreq` 111, `nv_gstep` 97, `nv_lpre` 95, `rg_yield` 80, `nv_rfix` 42,
`nv_ring0` 37, `nv_t_lane` 35, `nv_lnote` 35, `nv_rpre` 27, `nv_lcos` 13,
`nv_cpnav` 11), the tables `rg_lbend` and `rg_slane` 21, `rrgen.inc`'s
three `rg_yield` calls 9, the rest the tick's calls, less G5's take
(gone). **Slot M2 grows to 32 KB** (`RRS_M2_KB`; the owner: "do not
scrimp"): NAV is **60.2%** of it (73.7% of 24 KB before). SHL 9,351 +
7,698 bss (+143 image: F9's EVT_LANE and EVT_SYSREC; +528 bss: the save
buffer); FLT +10, SND +4, DBG +11, the spine +3; SCR -18 (G5's note text
gone). The launch claim 378 -> **386 KB**, 45.5 KB under the 440 KB
ceiling. **The module cache** holds NAV (a KEEP module, 7.4), so NAV's
growth is the cache's too: the tightest machine (Hercules with a colour
card) has **10,720** bytes to spare (12,496 at G5) - `rrbudget`'s warning
(under its 24 KB) stood before and stands. That margin is the room for the
KEEP modules still to come (GAL, STN, OUT, MIS) beside the PIN set; at
zero a KEEP module no longer fits at the door, is not read, and its first
load in the bracket is a MISS: the bracket ends, the desktop is restored,
the door reads the part off the disk and comes back (7.4's return door) -
seconds on an XT, visible, every time that module is next wanted after an
eviction.

**`RR_ABI` 28** (the mode row, `RRSRF_LOST`, EVT_LANE's word and M2's
size; 26 was left for G6 and is unused); **`RR_SIMVER` 18** (`llen`,
EVT_LANE's second byte, `NM_LANE` and its arrival, EVT_SYSREC, FLT's
things in a lane): every `tests/regulus/*.rrc` regenerated, and
`lane-2a17-s1.rrc` - a run through three lanes - added. GALVER and GENVER
stay 1.

**Tests.** `regulus-lane-exact` (`tests/unit/t_regulus_lanemod.py`, host,
unicorn): a run of galaxy 2A17h on Hercules, CGA and the planar card,
three lanes by the link (the third back the way it came, a choice poked
mid-lane ignored), every tick's word, mode row and blocks and every lane
frame's packet against `rrnav`/`rrgal`, each arrival's record and RUN
block, the ring's EVT_LANE, EVT_SYSREC and FULL | LOST; the coroutine over
every node of eight galaxies. Red arms: `rg_lbend` doctored parts a FRAME,
the shortest transit (`mov cx, 109`) a TICK. `regulus-lane`
(`tests/regulusgen.py lane`, MartyPC by keys on CGA, Hercules and VGA):
three lanes, each arrival's record byte for byte, the gate, the RUN block,
the overlay off, and F9's recording replayed by `rrnav.play_system` with
its EVT_SYSREC the arrived record; red: the poke's node + 2.
`regulus-gal-map` drives the real way in (18.19's GO) through a lane to
the map after it. `t_regulus_sim` replays `lane-2a17-s1.rrc`.
`rrexact.py MACHINE ADAPTER lane` pins 27 tunnel packets on R3D against
`rrrender`.

### 18.20.1 Jump fuel: the lane's cost, the refusal and STRANDED (the fuel wave F1, `RR_ABI` 77; normative: `rrnav.nav_tick`'s lane, `stranded`, `rrship.sys_stocks`, `rrgal.node_info`, `gate_dock_text`)

**A lane costs `LANE_FUEL` (10) of the jump tank, at its entry**: NAV's tick
that takes the request (`nv_t_lane0`) - with the tanks counting (17.8.1) -
subtracts it; **short of it the request is REFUSED, `NO JUMP FUEL`** (the
block's lane and llen cleared, nothing else that tick: the ring passage
does nothing). The request was recorded (`EVT_LANE`), so a replay refuses
at the same tick.

**STRANDED** (the owner: "jump fuel game over when none available"): at a
lane's ARRIVAL (`nv_strand`, after the record is in place) NAV tests, purely
- the tanks counting, the jump tank short of a lane, and **no station of the
system arrived in stocks jump fuel** (`rrship.sys_stocks`: each station's
`station_jstock` - `rrgal.mix(seed, poi)`, four of the station record's
draws skipped and the fifth under its tier's `jstock` odds, or a
REFINERY; never a pirate's - and the home node's first station always;
the guest's `fu_sys` / `fu_stock`, `apps/regulus/rrfuel.inc`, SOURCE shared
by NAV and SCR). Credits do not enter it (a stocking station sells to a
player who can sell cargo there). Stranded, NAV sets `NVF_STRAND`; SHL's
next SYSTEM frame (`sh_runtk`) ends the run: RESULT with `sh_rend` 3, the
head `STRANDED`, the first summary line `NO JUMP FUEL AT <node>  JUMPS n`
(`rrgal.result_lines(stranded=True)`), the run's flags `RRRNF_STRANDED`
(16), the slot written in state **STRANDED (6)** (`RRS_STRANDED`; the
spine's fence takes 1..6), paid as a death (`deaths` counted, 18.22's
award). The front screen's box reads `LAST RUN: STRANDED`.

**What the player sees before committing.** The GALAXY MAP's third info
line for any node but here ends `  JUMP FUEL c/h` - the route's cost (a
lane's for each lane of the shortest way, `rrgal.route_fuel`) and the tank
- in the warning ink when the tank is short of it (`nv_ginfo`). The
GATE's page (18.25.1) adds `IT TAKES 10 JUMP FUEL OF YOUR n.`, then `THE
LAST LANE YOUR TANK HOLDS.` when the lane leaves less than a lane, or
`YOU HAVE NOT THE JUMP FUEL: THE RING WILL NOT TAKE YOU.` (`gate_fuel_text`,
`nv_dfuel`). A STATION's scan (18.9) has a `FUEL` field, `JUMP + SUB` or
`SUB ONLY` (substitution 15, word list 6: `rrgal.FUEL_WORDS`; SCR's
`nv_xfuel`). The cockpit's pips say `!` with one lane or none (13.3.2).

**Not built (F2's, after shops)**: a known destination's stock on the map
(`NO JUMP FUEL THERE` - a system's stock is known once visited or scanned),
the subspace roll and its outcomes (DRIFT and ADRIFT, the DISTRESS beacon,
the TANKER, the PIRATE's fuel drop, the GAS CLOUD), `EVT_FUEL` (the
tanker's sale: a purchase in space; STN's purchases ride `EVT_REFIT`).

**Tests**: `fuel_proofs` groups d and e (the lane's cost, its refusal and
red arm, the stranded test over galaxies until a stranding, a stocked
arrival and a lane's fuel are met; station_jstock equal to station_rec's
draw over 4,000+ stations); `t_regulus_lanemod`'s fuel sessions (one
lane's fuel over galaxies, the module against rrgal's Run tick for tick:
the spend, STRANDED and stocked arrivals, NO JUMP FUEL; red: every
station stocking parts the stranding galaxy); `t_regulus_galmap`'s fuel
cases (the map's lines and the gate's page for tanks of 0, 15 and 40, red:
a reference without the fuel; a station's FUEL line over galaxies);
`regulus-fuel` (MartyPC).

### 18.21 Measured (G6)

MartyPC, a 4.77 MHz 8088 (the XT's VGA for VGA), the merged tree; the HUD
on. **The tunnel's frames** (`rrbench.py lane`: a run of 2A17h, the door
to the home's first neighbour, the lane, the arrival and its drop-out;
whole frame, thousands of cycles, mean / worst tenth / worst):

| | Hercules (lone, 398k) | CGA (318k) | VGA (318k) |
|---|---|---|---|
| the tunnel, the system being made (30 frames) | 193 / 232 / 242 | 246 / 292 / 306 | 175 / 202 / 205 |
| the tunnel, made (29) | 174 / 200 / 201 | 225 / 266 / 270 | 156 / 170 / 172 |
| the arrival frame (1) | 213 | 286 | 203 |
| the drop-out at the gate (8) | 163 / 283 / 283 | 181 / **338** / 338 | 168 / 252 / 252 |
| arrived, the sun ahead (33) | 137 / 149 / 156 | 147 / 156 / 157 | 137 / 156 / 164 |

Every tunnel frame is inside the budget on every adapter, with the
generation running: 19-31 frames a second. The generation's slices cost a
tunnel frame about 20k on average and 30-45k at worst (NAV's tick: 21k
mean, 44k worst tenth on Hercules, against 5k once the record is made).
The one cell over is the drop-out's FIRST frame on CGA (338k, one frame
of eight; 308k in the run before the G5 merge): it is a jump's arrival
frame - the new system's backdrop and the cockpit's refresh - not the
tunnel's, and the jump's own drop-out stands over budget in 17.9.4's table
(B's growing disc, 327 / 360 on CGA).

**The generation's spread** (`regulus-lane-exact`, unicorn instructions):
a whole system costs **13,336 to 55,209** instructions over 223 systems of
eight galaxies; in slices it is made in **48 lane ticks at the median and
74 at most** (of the shortest lane's 109), its worst tick 4,898
instructions - about 2.5% of a frame's budget; in the guest's real lanes
the record was made by tick 55-64. No lane reached its arrival with the
record unmade, so the stall path never ran.

**The seven scenes** (17.9.4) on the merged tree, against the stored base
(`tools/rrbench.scenebase-9058d488d.json`): every cell within a few
thousand cycles of it - the lane adds about 30 instructions to a run's
tick out of a lane (`nv_lpre`, `nv_rpre`, `nv_rfix`) and nothing to a
frame - the largest moves CGA's growing disc's worst tenth, 352 -> 360k,
and VGA's C, 348 -> 334k, both frame-placement noise in scenes of 8-30
frames. The new base, with the lane's five phases, is
`tools/rrbench.scenebase-3e374dc25.json`.

**Exactness**: `rrexact.py` with `lane` - 27 tunnel packets (a short
lane's start, middle and straightening end, a long lane's ticks, then the
markers gone), R3D's pixels, dirty list and dust equal `rrrender`'s on
CGA, the lone Hercules' page, the planar card and the Hercules beside a colour card (R3D into COMPOSE, `RRPRIMARY=herc` on `os8088_5150_both_gla`).

**The scoped soak** (`os88test.py soak -k 'regulus*' -k 't_regulus*'`, 25
rows, the merged tree): 24 passed and `regulusmega` failed once on "VP
flips: the hidden page alternates" (one hidden page seen in a Skirmish's
flight under Bochs, where NAV is not loaded) and passed when re-run alone -
an intermittent of the sample, not the lane's. No row runs a lane on
kern_mega yet.

### 18.22 Death, the save, CONTINUE, the title's RUN row (G7)

*Amended by 19 (Phase 4a; contract of Wave H0, guest from the wave named):* `REGULUS.SAV` (nine 512-byte slots, each fenced alone, META per slot with `unlocked` and the CROWNS) replaces `REGULUS.RUN`, written a slot at a time through `OSAPI_FILE_WRITE_AT` (19.7); RESULT's `MERIT +n` reads `CROWNS +n` (19.15); H1 - BUILT (`RR_ABI` 40; 19.7.1 to 19.7.3 as built: the title's C and N are retired, the RUN row is the slot box, `RR_RUN_OFF` holds the save directory).

*Amended by the dock (`RR_ABI` 72, H7's H-S26):* **A RUN SAVES WHERE IT IS
DOCKED.** `run_flags`' HIGH BYTE (`RRRN_DOCK`, 9) is the station's POI + 1
the run is docked at, 0 in flight: STN writes it at the STATION's open and
clears it at LEAVE (17.10). **NEW RUN starts DOCKED** at the home system's
first station: SHL writes the byte at NEW RUN's save (`sh_dock1`; the save
is still made under `LOADING...`, `RRDF_VHOLD`, as 19.7 has it) and then
asks for the STATION screen on it (`sh_dockgo`, the link's `RRSL_STN` and
`RRSL_HOLD` 2); `rrship.new_run` writes the same byte, and its fresh ship
has full TANKS. **CONTINUE resumes where the save says**: a record saved
docked opens the STATION screen on that station once FLT has set the flight
up (`sh_dkq`); a byte that names no station of the node's system record is
ignored (the file is hostile) and the run resumes in flight. **LEAVE saves**
on the way out (19.18.6), so a run left docked and then flown has a record
in flight. The fence ignores the byte (`rrship.run_ok`: it reads the low
byte's flags).

*Amended by `RR_ABI` 78 (a run's start through a RETURN DOOR, 7.4):* **what
a run's start still owes survives a door.** Between NEW RUN's Enter and its
first save, or CONTINUE's Enter and its docked start, the cockpit's mode set
can leave by the return door - the composer wanted while STN holds M4 (13.2.1:
on kern_mega after any STN visit; on kern_big after a run's entry read STN
back, `rr_ckstn`, and the next run is another class) - and the door INITs SHL
again, its bss zeroed. Until 78 NEW RUN's owed save (`sh_rnq`), the docked
start's countdown (`sh_dkq`) and the pilot (`sh_npil`) were SHL's bss: the
save was never made, `RRDF_VHOLD` held `LOADING...` in the view for ever and
the run never docked (`regulusmega` 10b, Bochs: SHL's `rnq` 1 / `dkq` 8 went
to 0 / 0 across the door). Now NOTHING of it is SHL's bss alone:

- **the save owed** is the spine's `RRDF_VHOLD` (the debug block's flags,
  which no door touches): SHL's INIT finds it set under `RRDF_RESUME` and
  owes the save again (`sh_rnq` 1) - the flag already WAS the request, so
  this costs no byte of state (it is set at NEW RUN and cleared only by the
  save, `sh_vfree`, or by CONTINUE and RESULT, which owe none);
- **the docked start** is `RRRN_DOCK` in STATE (above): SHL's INIT arms the
  countdown at every load (`sh_dkq` `SH_DKWAIT`) and `sh_dockgo` refuses a
  byte of 0 - in flight it is non-zero only at a run's start (STN clears it
  at LEAVE), so the countdown is a no-op everywhere else;
- **the pilot** is STATE's `RRST_NPIL` (1045, beside `RRST_PGREQ`, its
  precedent): written at NEW RUN, read by the save (`sh_nrun3`);
- **a locked class taken** (`RRRNF_DEBUG`) is worked out at the save from
  META, which the save loads anyway (`sh_nlocked` on `RRSN_PLAYER`): only
  debug mode takes a locked class, so it is the same answer - `sh_nlk` is
  gone.

STATE rather than more spine flags for the pilot because it is the RUN's
datum (the save writes it into the block); `RRDF_VHOLD` rather than a STATE
byte for the save owed because the spine already keeps it and a second copy
could disagree with it. SHL's image +26 bytes (21,457 -> 21,483), its bss
-1 (M1 idle 900 -> 875); SCR's link kept under the flag (7.4) +6.

Written before the code (2026-12-06), as 18.12 left "the save file's
format, beyond its parts", "CONTINUE's checks", "the title's RUN row" and
"META and the Regulus stub" to the stage 2 waves; corrected AS BUILT.
**18.20 and 18.21 are G6's** (the lane and its measurements), built
beside this wave and merged into it before its last pass. The owner's
decisions (REGULUS-GALAXY-PLAN 13.4, 13.5) win over the older text of
18.12 and the plan's 7.2 and 7.3: **death does not delete the save, it
ENDS the run in it and pays the META store; save-now is F10; F9 stays
the recording's.** `rrgal.py` is the reference: **`RS_*`, `RW_*`,
`META_*`, `save_bytes`, `load_save`, `run_end`, `meta_award`,
`continue_block`** (G7 adds them); `rrgal.py save FILE` reads a
`REGULUS.RUN` the way the spine does.

**The file** is `SYSTEM\APPDATA\REGULUS.RUN` on the instance's own volume
(SPEC.md 19.9), through `apps/os88data.inc`, beside `REGULUS.CFG` (5.3).
**172 bytes, one sector**, little-endian, one format version (nothing is
shipped: no legacy reader):

| at | bytes | field |
|---|---|---|
| 0 | 4 | `'RRUN'` |
| 4 | 1 | `RRRS_VER`: **2** (`RRRS_V`; 1 until `RR_ABI` 31 defined `run_ship`: a version-1 file is refused, no legacy reader) |
| 5 | 1 | `RRRS_STATE`: **1 `RS_LIVE`** (a run to continue), **2 `RS_KILLED`**, **3 `RS_WON`** (it reached REGULUS). 0 is never written |
| 6 | 2 | `RRRS_BYTES`: 172 |
| 8 | 8 | `RRRS_NAME`: the node the run is at, NUL-padded (the title's line, so the title needs no galaxy) |
| 16 | 16 | `RRRS_META`, the META store (below) |
| 32 | 138 | `RRRS_RUN`: the RUN block `[0, run_nodes)` (18.17's `RUN_SAVED`) |
| 170 | 2 | `RRRS_SUM`: over the 85 words before it, `s = rol(s, 1) + w` from 0, 16 bits |

**The galaxy cache is never saved**: `run_nodes`, `run_names`, the lane
and the scratch regenerate from `run_gseed` (18.17); `run_gal`, the
galaxy's head inside the saved part, is written but never trusted - the
regeneration replaces it.

**The META store** (`RRRS_META`, 8 words, `RRMS_*`): `merit` (the
currency, saturating at 65,535), `runs` ended, `deaths`, `wins`, the best
run's `systems` visited and `jumps`, the `last` award, and a word
reserved (0). **What merit buys is Phase 6's**; G7 keeps the store and the
award. **The award** (`rrgal.meta_award`; the constants `META_SYS`,
`META_JUMP`, `META_KILL`, `META_WIN` in `rrgal.py` and `RRMT_*` in
`rrabi.inc`, so a change of mind is a constant):

    award = 10 x systems visited + 5 x lanes crossed + 3 x kills + (100 if REGULUS)

"Systems visited" is the bits of `run_visited` (the home system counts).
It is paid ONCE, at the run's end - death or REGULUS - by SHL entering
`RESULT` (`sh_rrun`, `sh_award`; `rrgal.run_end` is the reference), keyed
on the block's `RRRNF_ALIVE`: SHL clears it (and sets `RRRNF_REGULUS` for
a win), pays the award into its copy of META - merit (saturating), runs,
deaths or wins, the two bests, `last` - and hands that META to
`RRSV_RUN`'s END, so a second end of the same run pays nothing and is a
plain SAVE. **What a number MEANS is SHL's; the spine keeps bytes.**

**Where it lives in memory.** The spine owns the one copy: **the RUN
RECORD at `RR_RUN_OFF` (192) of its segment**, right after the options
record - `db why`, `db 0`, then the file's 172 bytes - so SHL reads it
through `RRC_SDS` as it reads the options, and a host finds it with no
symbol map. `why` (`RRRW_*`): 0 the record holds a file's bytes; **1
`RRRW_NONE`** no file; **2 `RRRW_BAD`** a file the fence refused; **3
`RRRW_ERR`** the read failed (a disk error). With any `why` but 0 the
record is zero, its META zero.

**THE FENCE** (`rr_rfence`; `rrgal.load_save`). The file is read off a
disk, so it is hostile (SPEC.md 19). It is read ONCE, in the entry proc
(beside `rr_oload`), into the record, and refused - `why` 2, the record
zeroed - unless ALL of: exactly 172 bytes read; the magic; version 2;
`RRRS_BYTES` 172; a state 1, 2 or 3; the checksum; the RUN part's
`'RN'`, GALVER 1 and GENVER 1 (ours: a file of another generator is
foreign, not upgraded); `run_node` under 32; `run_from` under 32 or
0FFh; and `RRRNF_ALIVE` set exactly when the state is `RS_LIVE`. A
refused file is "no run": CONTINUE greyed, META zero, and the next save
replaces it. Nothing else inside the RUN part is trusted: `run_gal` is
regenerated and NAV holds the node to the regenerated galaxy (below).

**`RRSV_RUN` 24** (`RR_ABI` 29). AL an operation:

| AL | does | out |
|---|---|---|
| 0 `RRRQ_SAVE` | STATE's RUN block `[0, 138)` into the record; the state from its flags (`ALIVE`: LIVE; else `REGULUS`: WON, else KILLED); the node's name from `run_names`; META as it stands; `why` 0; the checksum; the file written | CF=0 AX 0; AX `RRSV_DEFER` in a real-mode bracket on kern_mega; CF=1 AX `FERR_*`, `FERR_NAME` when the block is not a run's (`'RN'`) |
| 1 `RRRQ_END` | the caller's ES:DI -> 16 bytes: the record's new META, as SHL worked it out (below), copied in. Then as SAVE | as SAVE |
| 2 `RRRQ_CONT` | a LIVE record (`why` 0): its RUN part into STATE's block `[0, 138)` with `run_gal` zeroed (the cache unmade: NAV regenerates it) | CF=0 AX = the galaxy seed; CF=1 no run to continue |

The write is `od_write` with the record's own in-place stamp: the first
save of a session is a full `OSAPI_FILE_WRITE`, every later one ONE
sector in place (os88data.inc). It is made INSIDE the bracket - a bracket
is the UI task (SPEC.md 53.7) - with the voices hushed first (14.2), as
F9's `RRSV_FWRITE` is. **kern_mega**: in a REAL-MODE bracket the kernel
has no file write (6.3), so `RRSV_RUN` updates the record and answers
`RRSV_DEFER`; the spine writes the record after `OSAPI_FSX_RUN` returns
(at a return door and on the way out), from its own segment - the
bracket's copy of the region is copied back over the window's, so the
record carries out (apps/os88real.inc). In a protected-mode bracket the
write is made at once. The READ is in the entry proc, outside every
bracket, on every kernel. Nothing here needs a `PKG_MEGA` arm.

**The keys (amends 6.2, 15.1, 17.5).** The spine queues plain **F10**
(4400h) like any key now (Shift+F10 stays the spine's). SHL takes it:

| key | where | does |
|---|---|---|
| **F10** | `SYSTEM`, `JUMP`, in a run, alive; **`MAP` and `DOCK`** (`RR_ABI` 31: SCR's key - back to `SYSTEM`, whose first frame saves) | SAVE NOW: the note `SAVING RUN`; two frames later (the note on the glass before the disk stalls a frame) `RRRQ_SAVE`; then `RUN SAVED`, `RUN SAVED AT EXIT` (deferred) or `RUN SAVE FAILED Enn` |
| F10 | `SYSTEM`, `JUMP`, not in a run | the note `NOT IN A RUN` |
| F10 | `LANE`, in a run | the note `SAVE AFTER THE LANE` (below: Esc saves there) |
| **Esc** | `SYSTEM`, `JUMP`, `LANE`, in a run, alive | SAVE AND LEAVE: as F10, then mode `TITLE` (the Esc of a Skirmish and of SETUP's SYS flight is `SETUP`, as before) |
| F10, Esc | a run whose player is dead (the result pending) | ignored: the death is on its way to RESULT and must not be saved alive |
| Enter, Esc | `RESULT` of a run | `TITLE` |
| **C** | `TITLE`, a LIVE record | CONTINUE (below); greyed, nothing |
| N | `TITLE` | the NEW RUN page (18.17), as before |

**F10 on the maps and in the dock** (G7's follow-ups, `RR_ABI` 31). SCR
owns the keys in `MAP` (the system map and the galaxy's, looking) and
`DOCK` (the dock, and the galaxy's choosing form), and SCR does not save:
SHL does, and a save needs the cockpit's note. So SCR's F10 (4400h), in a
run (`RRSNF_RUN`), writes the link's **`RRSL_SAVE`** 1 and asks for
`SYSTEM` - what Esc there does - and **SHL's first `SYSTEM` frame takes
it** (0 back) as an F10: `SAVING RUN`, the save two frames later, `RUN
SAVED`. F10 is a way OUT of those screens that saves on the way, the
choosing form's lane not chosen; the next M or G opens them again. Outside
a run SCR ignores it (a SYSTEM flight's map stays up rather than leaving
to say `NOT IN A RUN`). `PANEL` (a hail's viewfinder, the console form)
does not take it: answer or close it first. Cost: SCR +51 bytes, SHL +17
(the take).

**The title's RUN row.** Under REGULUS RUN, two lines; the hint becomes
`ENTER SKIRMISH  O OPTIONS  ESC QUITS`:

- the RUN row, `C CONTINUE   N NEW RUN`. **CONTINUE is GREYED** - its
  glyph rows ANDed with a checkerboard (55h, AAh alternately), on every
  adapter since a 1bpp card has no grey (SPEC.md 39.4) - **when the
  record holds no LIVE run**;
- under it, the FACT, dim: with a live run `GALAXY 2A17  AT NOMAR  JUMPS
  3` (the record's seed, name and lanes); otherwise why not - `NO SAVED
  RUN` (`why` 1), `SAVED RUN REFUSED` (2), `SAVED RUN NOT READ` (3),
  `LAST RUN: KILLED`, `LAST RUN: REGULUS REACHED`.

| | CGA, mode 0Dh (320 x 200) | Hercules (720 x 348) |
|---|---|---|
| REGULUS RUN | y 140, 2 x 2 | y 236, 3 x 4 |
| the RUN row | y 158 | y 274 |
| the fact | y 167 | y 286 |
| PRESS ENTER | y 177 | y 300 |
| the hint | y 189 | y 318 |

**CONTINUE** (C with a live run): `RRRQ_CONT` puts the saved part in
STATE; the fact line says `GENERATING...`; SHL sets `RRST_SCEN` as NEW
RUN does with the saved seed - `RRSNF_SET | NEW | SYS | RUN` - **plus
`RRSNF_CONT` (40h)**, and asks for `SYSTEM` as NEW RUN does (`sh_rungo`:
slot M2 emptied first, so NAV's INIT makes the galaxy with the title and
its `GENERATING...` still on the glass, 18.18). NAV (`nv_reinit`; `rg_cont`
in `rrgalg.inc`) on `RRSNF_RUN` with `RRSNF_CONT`:

1. `run_gal`'s node count 0 (the cache unmade): the galaxy of `run_gseed`
   into the cache (`rg_galaxy`) and `run_gal` written; a `run_node` not
   under the regenerated count becomes home (the fence's other half);
2. the node's system into `RRST_SYS` (`rg_node`) - unless the TICK after
   INIT finds it there (the cache made and `RRST_SYS` that node's head:
   18.17 step 4's rule, so the way in makes it once);
3. the block build, as for any system: **you start at that system's
   station** (its first local POI), with the SAVED SHIP (below).

**The SHIP RECORD** (`run_ship`, the RUN block's 16 bytes at 26, `RRSH_*`;
`rrgal.ship_record`, `ship_class`, `ship_apply`; `RR_ABI` 31, G7's
follow-ups):

| at | bytes | field |
|---|---|---|
| 0 | 1 | `RRSH_SET`: 1 written by a save; 0 none (a fresh ship) |
| 1 | 1 | `RRSH_CLASS`: the flight's `RRSN_PLAYER` (0 fighter, 1 gunship, 2 raider) |
| 2, 4, 6 | 2, 2, 2 | `RRSH_HULL`, `RRSH_SHIELD`, `RRSH_ENERGY`: FLT's `phull`, `pshield`, `penergy` |
| 8 | 2 | `RRSH_AMMO`: FLT's `pammo`, the two mounts' rounds |
| 10 | 1 | `RRSH_FLARES`: FLT's `pflare` |
| 11 | 5 | zero |

- **Kept current where the save reads it**: SHL's `sh_ship` copies FLT's
  block into it before EVERY `RRSV_RUN` - F10's and Esc's SAVE
  (`sh_runtk`) and RESULT's END or SAVE (`sh_rrun`). Nothing else writes
  it; a block between saves may hold an older ship, and nothing reads it
  then.
- **Across a lane** the ship is FLT's block, which the lane does not touch
  (NAV ticks FLT with its own word; the arrival replaces the SYSTEM record
  and NAV's block, 18.20): it arrives as it left. `regulus-run-save` wears
  the ship before a lane and finds it unchanged at the far end. So there is
  nothing to apply at an arrival, and nothing is.
- **Applied at CONTINUE**: SHL's `sh_cont` sets `RRSN_PLAYER` to the
  record's class (`ship_class`: when SET and under the class count, else
  SETUP's YOU row), and FLT's `fl_setup`, whose scenario has `RRSNF_SYS |
  RUN | CONT`, applies the rest to the fresh ship (`fl_shipin`,
  `ship_apply`): only a SET record of the flight's class, each value the
  LEAST of the saved and the fresh ship's - the fresh is the class's
  maximum, and the file is hostile: the fence keeps bytes, not meaning -
  the hull at least 1. It is applied before the segment's start state is
  taken, so a recording of a CONTINUE'd flight starts from the saved ship
  and replays (the start state is the whole block).

**What CONTINUE restores, and what it does not.** Restored: the galaxy
(regenerated), the node you were in and the one you came from, the
visited systems (so they keep their scan, 18.12), lanes crossed, kills,
the clock, the flags, **the ship - its class, hull, shield, energy, rounds
and flares** (the record above), and `run_loot` and `run_hooks` as bytes
(nothing reads them yet). Not restored: the place in the system, speed
and heading, a fight in progress (you start at the station with no
enemy), the recording's ring, and NAV's block (the overlay, a jump in
progress, a LANE in flight).

**A save and a lane (merged with G6).** G6 changes the saved part only
at the ARRIVAL - `run_from`, `run_node`, `run_jumps` and the visited bit,
in one tick (18.20) - and keeps the lane itself in `run_lane` and the
generator's coroutine stack in `run_work`, both past `run_nodes`, so
never saved. Inside a lane the saved part is therefore exactly the run as
it LEFT the node: **Esc in a lane saves that and goes to the title**, and
CONTINUE puts you at the station of the node you left, the lane not
crossed. **F10 in a lane is refused** with the note `SAVE AFTER THE
LANE`: a save there would stall the tunnel and the destination's slices
for 0.4-1.3 s while you keep flying, for a record Esc writes anyway.

**Death** (amends 18.12's "death deletes the save"). A run's SYSTEM
flight that ends `FRES_LOST` goes to `RESULT` as before (1.5 s on, every
checkpoint worked out); entering `RESULT`, SHL ends the run and calls `RRRQ_END`:
the run is ended in the block (SHL), META is paid, the record and the
file are written. The record stays; CONTINUE greys with `LAST RUN: KILLED`.
**REGULUS** (the stub, G-S13): a run's SYSTEM frame that finds `run_node`
equal to `run_gal`'s REGULUS while ALIVE asks for `RESULT` at once and
ends the run as a WIN (`RRRNF_REGULUS` set in the block). No content beyond the screen.

**RESULT for a run** (the rest of G-S15): the title `KILLED` or
`REGULUS`, two summary lines and the message line:

    GALAXY 2A17  SYSTEMS 3  JUMPS 2
    KILLS 1  TIME 4:12  MERIT +35
    RUN SAVED

`SYSTEMS` is the visited bits, `TIME` the run's clock (minutes and
seconds at 36.41 ticks a second, the minutes not padded; the clock is
capped at 2166 x 65536 ticks, about 1,083 hours, so the minutes stay a
word - `rrgal.result_lines`), `MERIT +n` the award just paid (META's
`last`). The hint is `ENTER TITLE  F9 SAVE FLIGHT`; F9 still writes the
fight's recording. CGA and 0Dh: the title at 144 (2 x 2), the lines at
162 and 171, the message at 180, the hint at 190; Hercules: 240 (3 x 4),
278, 290, 302, 318.

**The run's counters, kept by SHL** (NAV's tick is not touched): in a
run's `SYSTEM` frame, `FEV_E_DEAD` in the packet's `RRSX_FEV` (every tick
since the last packet, ORed - a kill is never missed between frames) adds
one to `run_kills`; in a live run's `SYSTEM` and `JUMP` frames the
spine's ticks since SHL's previous frame are added to the 32-bit
`run_clock` (a mode's first frame adds nothing, so time on the maps and
in the dock is not flown time). Neither is in the start state or a CRC:
replay is untouched.

**Numbers.** `RR_ABI` **29** (`RRSV_RUN`, `RR_RUN_OFF`, `RRRS_*`,
`RRMS_*`, `RRRW_*`, `RRRQ_*`, `RRMT_*`, `RRSNF_CONT`; 28 is G6's).
`RR_SIMVER` stays G6's **18** (no tick rule, nothing the simulation
reads: the recordings in `tests/regulus/` still equal their regeneration,
`t_regulus_sim`).
GALVER and GENVER stay 1.

**As built (2026-12-06).** Three things differ from the text written
first, and the text above now says them: END takes the META SHL worked
out (the award is SHL's, the spine keeps bytes); the record is at 192, not
190; the time is not zero-padded (`4:12`). One defect was found by the
guest row and not by the host one: `sh_rlines` read the block through
whatever ES RESULT's drawing had left, and printed `GALAXY 0000  JUMPS
21845`; it loads STATE itself now, and `t_regulus_save` calls it with ES
0 so the host row would catch it too. On Hercules the cockpit's message
box shows the COMMS line over the note, so `RUN SAVED` is hidden while
one is up (the flight's first, `COMBAT MODE ENGAGED`, is up for its first
seconds) and a hail prompt may replace it a frame later; on CGA and VGA
the note shows at once. Nothing else waits on the note: the save is made
and the record and file written whether it is seen or not.

**A volume with no `SYSTEM\APPDATA`** (G7's follow-ups). The save
refused there as any refused write does, and said `RUN SAVE FAILED E04`.
SPEC.md 19.9 has the folder BUILT, never made on demand (the disk-full
path nobody tests), so the save does not create it; it says so plainly:
`od_write`'s `FERR_NOENT` (no folder) gives SHL's note `NO SYSTEM\APPDATA`
and, for a save kept for the bracket's exit (kern_mega's real-mode
bracket), the toast `No SYSTEM\APPDATA folder` in place of `Run not saved`.
`regulus-save-exact` holds `sh_rsmsg`'s answers (red: the test against
FERR 7). Cost: SHL +26 bytes, the spine +33 (the toast and its test).

**Corrected in G7's follow-ups (`RR_ABI` 31): it was NAV's line, on every
adapter, not the COMMS on Hercules.** VID's `vid_derive` puts any NOTE
over a COMM line (15.5) on all three cards. What replaced `RUN SAVED` was
NAV's message line: NAV writes its line into the same note whenever what
it would say CHANGES (17.6), whoever's note stands - so a station's hail
raised under the save note (`<NAME> C:ANSWER`, 73 ticks after the
arrival), an offer or a new selection took the line at once, and in a
JUMP the range's count-down every 9 ticks. MartyPC on Hercules, F10 ten
ticks after NEW RUN's flight: `SAVING RUN` (serial 01), and two ticks
later `LOCKSIDE C:ANSWER` (81h) for good - `RUN SAVED` was never written
over it to be seen. **The change**: the link's **`RRSL_NHOLD`** (17.21).
SHL's `sh_nhold` puts `SAVING RUN` and the save's answer with it set;
SHL's `sh_notet` clears it when the note's time (`SH_NOTET`, 110 ticks,
3 s) is up, `sh_note` (any other note of SHL's) and `sh_note0` (a flying
mode's entry) clear it too; and NAV's `nv_note` writes none of its UNTIMED
lines while it is set - one test at the head of its "what it should show
now" (`.k`), so what it would show is worked out again when the hold has
gone and the hail's line comes back then (the line is a state, re-derived
each frame, so nothing is lost). NAV's timed notes (a refusal, INTERCEPTED:
a key's answer) still write. Why NAV and not SHL alone: SHL's FRAME is the
row's LAST stage and NAV's runs before VID's HUD, so SHL writing its note
back would put NAV's line on the glass for one frame each time - a flash,
and every 9 ticks in a JUMP. Cost: NAV +15 bytes, SHL +33 (the hold's
three writes and `sh_nhold`), `RRSL_SIZE` 12 to 14. `regulus-run-save`
holds it on every adapter: F10 on the system map, the station's hail
raised under the note (SCR's `nv_hdue` moved 18 ticks on), `RUN SAVED`
kept while the hold stands and `<NAME> C:ANSWER` back after it.

**Measured** (MartyPC, the row `regulus-run-save`, 360KB disks; cycles of
a 4.77 MHz 8088 from `rr_rwrite` to `RRSV_RUN`'s return, and from
`rr_rload` to its return; FDC commands, each one `int 13h` call, counted
from outside):

| | CGA | Hercules | VGA | the FDC |
|---|---|---|---|---|
| F10, the session's first save (a full `OSAPI_FILE_WRITE`) | 1.18-1.23 s | 1.16-1.29 s | 1.20-1.32 s | 2 reads (5 sectors), 4 writes (4 sectors), 3 seeks: **6 calls** |
| Esc, a later save (one sector in place) | 0.33-0.38 s | 0.36-0.46 s | 0.31-0.44 s | 1 read (2 sectors), 1 write: **2 calls** |
| the load, in the entry proc (the window opened) | 0.40 s | 0.40 s | 0.40 s | 1 read (6-8 sectors), no write: **1 call** |

(The ranges are the runs before and after G6's merge; the spread is
where the head and the rotation happen to be, not the game.) The save's
0.3-1.3 s is the disk and not the game: the voices are hushed
and the frame stalls for it, with `SAVING RUN` on the glass first. The
load is paid once, when the window opens, outside every bracket. The
two frames between the note and the write are not in these figures.

**Bytes** (symbol spans of the built images, against G5's 50221b251):
the spine **+697** image (9,055 after the merge; bss unchanged at 595): the record 174,
`rr_rload` 75, `rr_rfence` 104, `rr_rsum` 17, `rr_sv_run` 232, `rr_rwrite`
17, `rr_rflush` 31, the file name, two toasts and a service-table word -
78.5% of `RR_SPINE_MAX` (12,288), rrbudget's warn, 2,638 bytes still
free. SHL **+1,688** image (10,896) and **+211** bss (7,381): `sh_rrun`
267, `sh_rlines` 186, `sh_fact` 179, `sh_runtk` 160, `sh_trun` 84,
`sh_award` 82, `sh_cont` 67, `sh_rsmsg` 43, `sh_inrun` 33, `sh_live` 24,
`sh_dec` 22, the rest the strings, the two layouts' six rows and the
key and death hooks - 74.4% of its slot before G6's merge; with G6's
528 bss bytes (`sh_sbuf`) and the lane's note SHL is 11,072 + 7,909 =
77.2% of its 24 KB slot, rrbudget's warn, 5.6 KB free. NAV **+131**:
`rg_cont` 109 and SELFTEST's selector 3. No slot or segment grew in G7:
the launch claim is G6's 386 KB of 440, and the module cache's spare
(8.9 KB on the Hercules + colour machine, rrvid + rr3dh) is untouched -
neither module changed.

**kern_mega.** The READ is in the entry proc, outside every bracket, so
it is the same on every kernel. A protected-mode bracket writes at once.
A real-mode bracket answers `RRSV_DEFER`: the note says `RUN SAVED AT
EXIT`, and the spine writes the record after `OSAPI_FSX_RUN` returns
(`rr_rflush`, at a return door and on the way out, with a toast `Run
saved` or `Run not saved`). `t_regulus_save` runs `rr_sv_run` in exactly
that state (`rr_dpm`, `RRDF_BRACKET` without `RRDF_PM`). The kern_mega
boot row is `regulusmega` (not run for this wave: it boots the game and
the door, and reaches none of this unless a run is flown).

**Rows.** `regulus-save-exact` (host, unicorn, 8 s): the spine's fence
and sum against `load_save` and `run_sum` on 36 good records, every
single-bit flip of three (4,128) and 12 field refusals; `rr_sv_run` SAVE,
END and CONT deferred; SHL's `sh_award` and `sh_rlines`; NAV's CONTINUE
over 12 seeds x 4 nodes. Red: `rr_rsum` with ROR, `sh_award` with
`RRMT_SYS` + 1, the fence's node limit 33. `regulus-run-save` (MartyPC,
CGA, Hercules and VGA, 140 s): every step of the save, the load, CONTINUE,
death and REGULUS by keys against `rrgal` - the F10 save AFTER a lane
flown (F10 inside it refused), so CONTINUE puts you at the lane's far
end, and an Esc inside a second lane saved as the node it left - and a
doctored file refused off a scratch copy of B:. Red: `sh_rlines` on the caller's ES.
**REGULUS is reached by REAL lanes since G7's follow-ups**: until then the
row POKED `run_node` to REGULUS's node; now a NEW RUN of 2A17 flies the
fewest lanes there, eight (3, 6, 8, 13, 12, 17, 21, 25, 28), each by a
gate's choice in the link (`RRSL_LANE`, as `regulus-lane` gives it; the
choosing form's GO by keys is `regulus-gal-map`'s), each lane and its
arrival flown by NAV, the hull put back between lanes - and the RESULT
block's node is REGULUS, `run_from` the last lane's start and JUMPS 8,
the win saved and paid as before. The row's guest time per adapter is
about 45 s of host with the eight lanes in it.

### 18.23 Owed after G6: the gates' bearing and facing, the song, kern_mega, NAV's refusal

Written as built (2026-12-06), on top of G6 (657594009). Five owed items;
the first, generated systems drawing the props, is 18.7 (GENVER 2).

#### 18.23.1 A gate at its lane's bearing, facing along it (G-S7)

**Placement** was right and is now checked. `node_context` gives each
lane's map bearing (`atan2_10(dx, -dy)`: the map's y is down, the system's
up, and SCR's system map draws +y up), `attempt` places the gate at
`polar(orbit, bearing + span(0, 8) - 4)`, fanned `GATE_SEP` apart where two
lanes are closer. `rrgal.gate_placement` / `check_placement` hold every
node of a galaxy to it: one gate a lane, named for the neighbour the lane
leads to, its place within `GATE_AIM` (8/1024 of a turn: the jitter and
`polar`'s rounding) of the bearing it was placed at, and moved off its
lane's own bearing only beside another lane. Over 64 galaxies (5,152
gates) the place is off by -7..+7, and 8 gates were fanned.
`--selfcheck` runs it (group 1c); `t_regulus_gal` mirrors the bearings as
its red arm. Looked at on VGA in galaxy 2A17h at NOMAR: >ARDEKOS east,
>VATIS north on both maps.

**Facing** was not: the ring's way through was the world's x for every
gate, so a gate at bearing 74 degrees (NOMAR's >VATIS) was flown through
nearly edge on from its lane. Now (`RR_SIMVER` 19):

- **the block grows two words at its end, `lfc`, `lfs`** (s2.14; the sim
  block 360 -> 364 bytes, still under the NAV block at 384): the local
  object's model x axis is `(lfc, lfs, 0)` in the world; (0, 0) is none.
- **NAV writes them with `lkind`** (`rrnav.local_facing`, NAV's
  `nv_lface`, at a jump's arrival and a lane's): a GATE of a GENERATED
  record (head byte 9 not 0) gets `unit14((x, y, 0))` of its place - its
  bearing from the sun, which is its lane's; anything else, and KESTREL's
  authored gate, (0, 0). `depart` clears them.
- **FLT turns the axes** (`rrsim.local_rows`, FLT's `fl_lrows`): x' = (c
  WX + s WY) >> 14, y' = (c WY - s WX) >> 14 a component (floor), z' = WZ;
  `ring_bump` (`fl_ring`) and the local object's basis in the frame
  (`fl_alocal`) read x', y', z' instead of W. Twelve IMULs, only with a
  facing.

A lane's arrival (18.20) puts the player at the gate with the nose on the
sun: with the facing, that is along the ring's axis, so the player leaves
the ring it came through.

**Tests.** `regulusprops` flies KESTREL's gate a second time TURNED (a
host's write of the facing KESTREL's gate's own bearing would give, W
turned to it, L 900 ahead and 140 OFF the axis - inside the turned aperture
only), every frame's blocks against the reference, `EV2_GATE`, no bump,
through, and the packet's basis the turned axes'; red: the reference's
`local_rows` unturned bumps on that path. `regulus-gal-map` reads NAV's
`lfc`, `lfs` at the run's first gate against `local_facing` and flies
through its ring by the same off-axis poke. `regulus-lane-exact` holds
NAV's facing at every lane arrival (the sim block is compared whole).
Looked at on VGA: at >VATIS, the nose along the facing sees the ring face
on, the nose along the world's x sees it at 74 degrees.

**Numbers:** `RR_SIMVER` **19**; every `tests/regulus/*.rrc` regenerated.


#### 18.23.2 A row reads which song plays (G-S10)

SND's playing song is the control block's byte `RRSNC_SONG`, and
`regulusnavkeys.song_now` reads it (`SONG_*` from `build/rrgen/rrsnd.inc`,
by name). No byte of the guest changed; `regulus-lane` now reads it at
every one of its three lanes:

- **in the lane**, within 3 s of the mode row `LANE`: `lane` (`sn_msong`'s
  `RRMO_LANE` row);
- **at its end**: the `arrive` sting with the mode `SYSTEM` (`sn_trans`'s
  `LANE` -> `SYSTEM` row; the sting is 2.6 s; polled for up to 12 s of guest
  time), then `system`;
- **then a fight** in the system the third lane made: regulusnavkeys'
  `fight_music` (an intercepting seed poked before a J, as
  `regulus-gen-replay` does it): `system` before, `combat` while the enemy
  is present, the mode's song once it is won. Its "Tab to the gate" takes
  the POI named `LANEGATE` where there is one and the system's first gate
  where there is not (a galaxy's gates are named for their nodes).

On the speaker the row sets `RRSNCF_SPKMUS` first, as `fight_music` does,
so the mode's music sounds and its song is there to read. Red: SND's
`RRMO_LANE` row made `SONG_JUMP` fails the lane's read; the `LANE` ->
`SYSTEM` sting row taken out fails the arrival's.

#### 18.23.3 NAV refuses a lane to a non-neighbour or to here

G5's choosing form only ever writes a gate's own node, but `nv_lpre`
took any node of the galaxy (`node < run_gal`): a test host's poke, or a
stale link, flew a lane between two nodes no lane joins, or from a node
to itself (`llen` 1, the shortest transit). Now the choice is acted on
only for one of `run_node`'s four neighbour bytes in the galaxy cache
(18.20's GN record, bytes 4..7, 0FFh none) - which also excludes
`run_node` itself (a node is never its own neighbour, `rrgal.galaxy`) and
every node off the galaxy (a neighbour byte is a node or 0FFh, and 0FFh
is no choice's node: the link holds node + 1, at most 255). Refused, it
is dropped as any other: the link 0, nothing recorded, no cue (no key
asked for it). The reference is `rrgal.Run.lane`, which answers False
for either. No ABI or SIMVER moves: a recording made by a guest that took
such a choice still replays (its EVT_LANE is applied as recorded).

**Test:** `regulus-lane-exact` pokes, before its first lane on every
adapter, the current node and a node that is not a neighbour; each tick
compares the blocks with `rrgal.Run`, which refused both, and the link
must be 0 after it. Red arm: the neighbour compare (`cmp al, [si + 4]`)
made `cmp al, al` takes the poke and parts the blocks at that tick.

#### 18.23.4 GENVER 2 and the save's fence (the merge with G7)

18.22's fence refuses a save whose RUN block was started under another
`GALVER` or `GENVER` (a run's systems are regenerated from its seeds, so
a run made under GENVER 1 would come back to different systems). The
spine's `rr_rfence` compared the version word with a literal written
under GENVER 1, while NAV's `rg_new` stamps `RG_GENVER` (2 since 18.7's
props): every new save was refused. The literal is now `1 | (2 << 8)`;
`regulus-save-exact` (`t_regulus_save`) failed on the merged tree (36
good records refused) and passes with it, and it now also refuses a
GENVER 1 save by name - an old `REGULUS.RUN` says SAVED RUN REFUSED on
the title, as any fenced-out file does. **No longer a literal** (G7's
follow-ups): `rrgal.py --emit` writes `build/rrgen/rrgalv.inc`
(`RG_GALVER_S`, `RG_GENVER_S`, its `GALVER` and `GENVER`) beside
`rrgent.inc`, the spine `%include`s it and the fence compares with
`RG_GALVER_S | (RG_GENVER_S << 8)` - so a bump of either moves the
fence with it on the next `make regulus` (`regulus.bin` depends on the
generated file). The same version bump still refuses every save made
before it, which is the fence's purpose.

#### 18.23.5 A lane on kern_mega, and the VP flip check that raced

**A lane on kern_mega.** `regulusmega` (Bochs, 16MB, a REAL-MODE bracket)
now flies one: in its second door, from the title, NEW RUN (N, Enter: galaxy
2A17h), a gate's choice poked into SCENE's `RRSL_LANE` for the home node's
first neighbour (as G5's choosing form writes it, and as `regulus-lane`
does on MartyPC), the mode row `LANE`, the arrival - `RRST_SYS` the
destination's record byte for byte against `rrgal`, the RUN block's node
and from, NAV here at the gate named for the node left - then Esc, which
saves the run (18.22) and comes back to the TITLE with no RRE and no
kern_mega fault; after the session `REGULUS.RUN` is read off C: (the
row gives C: a `SYSTEM\APPDATA`, as an installed system has: `od_write`
refuses a volume without one, and the bare staged disk had none) and
passes `rrgal.load_save`'s fence, LIVE, at the node the lane arrived at -
the first check of kern_mega's DEFERRED save (`RRSV_DEFER`, written after a
real-mode bracket), which G7 left untested. Nothing in the guest changed for it: the lane's code and
its coroutine are NAV's, in slot M2, read through the same real-mode
bracket as the rest.

**"VP flips: the hidden page alternates (RRD_HSEG ['A000'])" was the
ROW.** It read `RRD_HSEG` eight times, 0.15 guest seconds apart - three
ticks, every time. Bochs's clock is its instruction count (docs/BOCHS.md,
*The clock*), so a skirmish frame costs nearly the same number of ticks
from one frame to the next, and three ticks spanning an EVEN number of
frames sees the same hidden page eight times while VP flips every frame.
Whether three ticks are an even number of frames depends on the scene
on the screen at that moment, so the failure came and went. VP's present
gives the same answer: a refused flip makes VP draw one page for good
(8.3), but `OSAPI_FSX_PAGE` refuses only outside the package's own
bracket or for a page index past `FSI_PAGES`. A retrace wait that times
out returns CF = 0 (`fsx_wait`'s phase A and phase B), so it is not a
refusal. Nothing that happens during a skirmish frame meets any of
those. The row now reads the debug block's frame count and `RRD_HSEG`
in ONE stop and at a cadence of 1, 2, then 3 ticks. It keeps sampling,
up to 40 samples, until two samples an ODD number of frames apart have
been seen. Then both pages must have been seen. On a failure it prints
the frame deltas, so a VP that really stops flipping can be told apart
from the sampling. Measured on the green run: three-tick steps of 8 and 9
frames - an even step is exactly the alias. Red: VP built with
`RR_FLIPTEST` 3 (one page after three flips) fails the check (one page
over twelve samples, odd steps among them); the lane's poke made a
non-neighbour never flies (NAV refuses it, 18.23.3), and the row fails.

### 18.25 The owner's three changes after G7: a gate goes where it goes, a longer lane, no taunt at the door

Written before the code and corrected as built (2026-12-07). The owner's
words: *"Since we have multiple lanegates per system, lets have flying
through one go only to the system it goes to. The galaxy map, then,
becomes for planning, scanning (when we get to that), not for actually
making the jumps."* - *"For the lane gate animation, lets double the length
they are inside it - and then, when they are going to exit, stop spawning
new squares (so they 'fly out' at the end, instead of there being a ton
more squares in front that just disappear)"*, then *"16 is probably too
long. Lets say 6-9 seconds"* - and a bug: *"Upon entering a system, a
Taunt is shown before anything else."* (18.24 is left to the fix built
beside this one: the planet's lit side in the backdrop, 17.9, and the gate
ring drawn in true perspective, 11.3.3 - `RR_ABI` 35, `RR_SIMVER`
unchanged.)

#### 18.25.1 A gate leads to its own system (supersedes 18.19's choosing form)

Every gate of a run's system already belonged to ONE lane: placed at that
lane's bearing, facing along it (18.23.1), named `'>'` and the far node's
name, its scan's DEST and SECS that lane's (18.19). Now it is also the
only way down that lane:

- **The RING** (12.11's aperture, the packet's `EV2_GATE`): SCR's
  `nv_gring`, in a run's `SYSTEM` frame with HERE a gate, writes the
  link's **`RRSL_LANE`** = the gate's node + 1 (`rrgal.gate_node`: the
  neighbour of `run_node` whose name follows the `'>'`), once a passage
  (the latch `nv_gringl`, cleared by a frame without `EV2_GATE`). NAV's
  next TICK takes it exactly as 18.20 says - the block's `lane` and `llen`,
  `EVT_LANE` in FLT's ring (so a recording carries the lane taken), and
  that tick the lane. There is no form, no choice and no mode change
  before the lane: the ship is in the lane a tick after it is in the ring.
  NAV's rules stand (18.20, 18.23.3): only in `NM_AREA`, only to a
  neighbour; so a passage during a drop-out is nothing. In contact the
  lane is taken too - flying through a gate is a way out of a fight
  (a decision taken for the owner: no rule refused it before, and the
  form could be reached from the ring in contact).
- **The OFFER** (17.10: Enter at the gate, inside 300 m, under the docking
  speed) still opens mode `DOCK`, but its page is the gate's: the
  placeholder entry (name, KIND, FACTION) whose text, in a run, is
  `rrgal.gate_dock_text` - `THIS GATE LEADS TO VATIS, A 6 S LANE. FLY
  THROUGH ITS RING TO ENTER IT.` - and Enter or Esc leave it. Outside a
  run it is 17.10's `GATE TRANSIT NOT YET OPEN`, as before. The gate's
  SCAN (S) is unchanged.
- **The GALAXY MAP** (G, 18.19) keeps its looking form whole - every node,
  the fog, the arrows and Tab over every node, the three info lines, M
  and G - for planning (and scanning, when that comes). Nothing on it
  starts a jump: Enter does nothing there. The CHOOSING form is gone:
  `nv_gcho`, `nv_gpend`, GO, the foot `ARROWS PICK  ENTER GO  ESC STAY`,
  the neighbours-only candidates of `nv_gstep`, the start at the gate's
  node, and in the reference `gmap_step`'s and `gmap_foot`'s `choosing`
  and `gmap_start`'s gate (`gmap_start(g, at)` is `at`).
- **The arrival** is 18.20's, unchanged: the ship comes out at the far
  system's gate named for the system it left - the gate FOR THE LANE IT
  CAME BY - with that gate 3 km BEHIND (L = (0, 0, -`ARRIVE_HU`)) and the
  nose on the sun, which with 18.23.1's facing is along the ring's axis,
  away from it. Flying straight on does not re-enter it; turning round
  and flying back through its ring is the lane back to where you came
  from.
- **Outside a run** (KESTREL, SETUP's `SYS`, a Skirmish) nothing moved: a
  ring passage asks for nothing (`nv_ggate` fails), and `regulusprops`
  flies KESTREL's lanegate through as before.

**The reference.** `rrgal.gate_dock_text(g, at, gate)` (the page's text),
`check_gate_lanes(g)` - every node's gates lead to DISTINCT neighbours,
every lane has its gate, and the far system holds exactly one gate named
for this node, leading back (the gate a lane arrives at) - run by
`--selfcheck`'s group 1c beside `check_placement`, and by `t_regulus_gal`
over 64 galaxies (1,8xx nodes; red: a home with a lane and no gate).

**Numbers.** No `RR_ABI` move: the link's `RRSL_LANE` keeps its place and
meaning (a node + 1 that NAV's tick takes); SCR is the only module that
changed. `RR_SIMVER` does not move for this item (no tick rule changed:
the lane is entered by the link, as before).

**Bytes** (symbol spans, `rrscr.lst` against b671e69a9): SCR's image
16,088 -> **16,054 (-34)** and its bss 2 bytes less (`nv_gcho`,
`nv_gpend`). Returned: `nv_gopen` -49, `nv_gstep` -38, `nv_kgal` -31,
`nv_gring` -17, `nv_kdock` -10, `sc_init` -10, `nv_fmap` -5 and the
choosing foot's 32-byte string - 192 bytes; spent: `nv_dgate` 52 (the
gate's node, its name and its lane's seconds), `nv_fdock` +38 (the page's
text) and its three strings 68 - 158.

**Tests.** `regulus-gal-mapx` (`t_regulus_galmap`, unicorn): over 8
galaxies, every POI of every node's system in a run and out of one -
`nv_gring` with `EV2_GATE` writes `gate_node` + 1 once and 0 elsewhere,
the latch clears without it - and `nv_fdock`'s page at every gate equals
`gate_dock_text` (out of a run 17.10's); the map's opening and every key
from every node equal the looking reference. Red: `nv_gring`'s `inc ax`
made a `nop` (the node, not the node + 1). `regulus-gal-map` (MartyPC, by
keys): the map's steps and Enter on it starting nothing; the system map's
J to the home's gate to VATIS (a node of three lanes), the offer's Enter:
the gate's page, Esc: no lane; through its RING (W and L poked onto the
turned axis, A held): the lane to VATIS at once (`lane`, `llen`, the
ring's `EVT_LANE`, the link taken); the arrival at `>NOMAR`, BEHIND; A
held 80 ticks straight on: still SYSTEM, AREA, no lane; G opens on VATIS;
then turned round through `>NOMAR`'s ring: the lane home, arriving at
`>VATIS` behind. On the first adapter, every gate of VATIS out and back:
`>ARDEKOS` to ARDEKOS and back, `>RIDUS` to RIDUS and back - VATIS's
three gates to its three distinct neighbours. Red: the `nop` above.

#### 18.25.2 A longer lane, and its mouth

*"Lets double the length they are inside it"*, then *"16 is probably too
long. Lets say 6-9 seconds"*: a lane's transit is **6 s at 16 map units
and 9 s at 64**, linear in the length between and clamped outside -
`rrgal.lane_ticks(L)` = `max(218, min(328, 218 + ((L - 16) * 110) // 48))`
ticks (`LANE_T0`, `LANE_T1`; 36.41 a second), and `lane_secs(L)` = `max(6,
min(9, 6 + (L - 16) * 3 // 48))` for the gate's scan and page. Until now
109..291 ticks, 3 to 8 s. NAV's `nv_lreq` computes `jn` with the same
formula (`NV_LANE_T0`, `NV_LANE_T1`), SCR's `nv_gsecs` the seconds;
`rrnav.lane_ticks` is the reference's copy. The shortest lane on galaxy
2A17 (length 19, its home's first neighbour) is now 224 ticks, the longest
on the map (127) 328.

**The mouth** (*"when they are going to exit, stop spawning new squares
(so they 'fly out' at the end)"*): a tunnel square's identity is `s + (jt
>> 4)` - one is born at the far end every 16 ticks and keeps that number
as it comes - and NAV's `nv_flane` (and `rrgal.lane_packet`) draws none
whose identity is `jn >> 4` or more. The last ones born come on as before
and pass the ship by the lane's end, so the ship flies out of the
tunnel's mouth into the arrival instead of a full tunnel ahead vanishing.
The bend rule is unchanged (the envelope still straightens over the last
quarter, the glare ending on the nose), and so is the nesting proof
(`rrgal.py lanecheck`: every frame of the shortest and longest lane on
every adapter NESTED).

**The generation** is still the coroutine of 18.20, spread over the early
ticks: `NV_GSLICE` 2 of `rg_yield`'s calls a tick in the lane's first
half, `NV_GSLICE2` 8 after it. The first half is now 109 ticks at least,
so the slices run longer at the small size: over every node of eight
galaxies (223 systems) the median system is made in 48 lane ticks (as
before) and the slowest in **114** (galaxy 006A node 18) - 3.1 s, inside
three quarters of the shortest lane (163); the test's cap on a system's
ticks, 108 while the shortest lane was 109, is `LANE_T0` now.

**The song**: `lane` rises 7.0 s and then loops its 1.8 s dominant (14.6),
so a 6 s lane cuts it in the climb and a 9 s lane on the dominant, and
`arrive` resolves either (as before). `regulus-lane` now also reads SND
24 ticks before each lane's end: still `lane`.

**Numbers.** `RR_SIMVER` **21** (20 is 18.24's): a lane's arrival falls on
another tick, so a run recorded under 19 replays differently; the six
`tests/regulus/*.rrc` recordings regenerated (`lane-2a17-s1.rrc` 2,316 ->
2,322 bytes; the other five the same lengths with the version byte). No
`RR_ABI` move (no cell, offset or contract changed), no `GENVER` move (the
generator is untouched), no save version (`REGULUS.RUN`'s bytes are the
same: a run is saved between lanes).

**Bytes** (symbol spans against b671e69a9): NAV's `nv_flane` 464 -> **486
(+22)**, the mouth's test; `rrnav.bin` 19,905 -> 19,927. `nv_lreq`'s and
`nv_gsecs`' constants changed in place (0 bytes).

**Measured** (`tools/rrbench.py lane` on MartyPC, the 2A17 run's first
lane - length 19, 224 ticks, the SHORTEST, 6.2 s; k cycles mean / worst
tenth / worst frame, against `rrbench.scenebase-3e374dc25.json`; budget
318k CGA and VGA, 398k Hercules):

| | Hercules | CGA | VGA |
|---|---|---|---|
| L the tunnel, the system made | 193/231/237 (was 193/232/242) | 246/283/296 (246/292/306) | 176/198/200 (175/202/205) |
| L the tunnel, made (80 frames, was 29) | 157/198/205 (174/200/201) | 200/261/277 (225/266/270) | 142/187/221 (156/170/172) |
| L the arrival frame | 158 (213) | 131 (286) | 123 (203) |
| L the drop-out at the gate | 158/252/252 (163/283/283) | 176/277/277 (181/**338**/338) | 164/236/236 (168/252/252) |
| L arrived | 142/157/159 (137/149/156) | 151/160/162 (147/156/157) | 140/157/164 (137/156/164) |

No cell over the budget at the worst tenth. The FIRST FRAME AFTER THE
TUNNEL - the drop-out's worst, 338k on CGA (over 318k) - is **277k**: the
mouth leaves the last tunnel frames nearly empty, so the arrival's frame
erases little (CGA's arrival frame 286k -> 131k). The guest's blocks
equal `rrnav`'s every frame on all three. Videos of a whole transit per
adapter were taken from `LANESHOTS` (`regulus-lane`).

**Tests.** `regulus-lane-exact` (`t_regulus_lanemod`, unicorn): three lanes
on three adapters tick for tick and frame for frame with `rrnav`/`rrgal`,
223 systems' coroutine against rrgal's record; red arms: the shortest
transit's `mov cx, NV_LANE_T0` doctored a tick short parts a TICK, and the
mouth's `jb` over the `jmp` made a `jmp` (squares born past the mouth)
parts a FRAME. `regulusexact`'s `lane` scenes re-pinned (31 tunnel packets:
the length-19 lane through its start, middle, the mouth and its last
quarter; the 127 one at 5..327) - EXACT on CGA. `t_regulus_sim` replays the
regenerated recordings; `regulus-gal-mapx`'s `lane_secs` red arm still
diverges.

#### 18.25.3 No taunt at a system's door

*"Upon entering a system, a Taunt is shown before anything else."* **The
cause** (seen on MartyPC at NEW RUN: the pilot's `HERE WE GO.` on CGA,
`CUT ENGINES, GRUB.` on VGA, a tick after the mode set): FLT's
`fl_setup` counts EVERY flight it sets up in `RRST_FIGHTS` (12.6's "fights
begun since INIT") - a run's SYSTEM flight too, which has no enemy - and
VID's comms (13.5) speak a fight's START (code 0) whenever `RRST_FIGHTS`
moves. `vid_cinit` reads the counter at the cockpit's mode set; FLT's
`RRSNF_NEW` tick sets the flight up a tick later; VID's next look sees the
counter moved and speaks START, for 2.5 s, with nobody to say it to. Seen
at NEW RUN's start (CGA, VGA) and at CONTINUE's (Hercules); at a lane's
arrival and an in-system jump's the counter had moved before VID's mode
set read it, so those entries were quiet already (and the check below
holds them so).

**The rule.** A fight's START is spoken only with an enemy THERE: VID's
`vid_anim`, on `RRST_FIGHTS` moved, takes the new count and speaks START
only when the INSTRUMENT block's `RRSI_FLAGS` has no `RRSIF_NOTGT` (13.1:
FLT writes it every frame from `FSF_ENEMY`). A Skirmish's START is as
before (`NICE SHIP. MINE NOW.` on CGA, frame 23); a SYSTEM flight's setup
says nothing, and the message line at a system's door is the note's - NAV's
or the station's hail - or empty. `RRST_FIGHTS` itself is unchanged
(recordings, the save and the META count it as before): no `RR_ABI`, no
`RR_SIMVER`, no save version.

*Superseded by 12.8.1 (`RR_ABI` 43), which fixed the cause: `RRST_FIGHTS`
counts spawns, so START needs no test of `NOTGT` and the test is gone;
the same root also spoke START at a run begun after a Skirmish (a COMM 0
read as START), which this guard did not catch. The rule above - START only
with an enemy there - stands, held by the counter now.*

**Bytes**: `vid_anim` 179 -> **191 (+12)** in each VID (`rrvidc` 7,952 ->
7,964, `rrvid` 10,531 -> 10,543, `rrvp` 9,811 -> 9,823), the two-instruction
test of the scene's flags; nothing returned.

**Tests.** `regulusgen.comms_quiet`: from an entry, 48 ticks of VID's
`vid_cspk` read each tick - no portrait speaks while no enemy is there (a
line with an interceptor there is the fight's own and passes). Called at
NEW RUN's start, the in-system jump's arrival and every lane's arrival in
`regulus-gal-map`, and at CONTINUE in `regulus-run-save` - each on CGA,
Hercules and VGA. Red: with VID as it was, `regulus-gal-map` fails at NEW
RUN's start (VGA: `CUT ENGINES, GRUB.`) and `regulus-run-save` at CONTINUE
(Hercules: `NICE SHIP. MINE NOW.`).

#### 18.25.4 A fresh segment begins between ticks

*Found by `regulus-lane` (once, Hercules, the third lane's F9: the replay
reached the arrival with no `EVT_SYSREC` - `AttributeError: lane_sys` in
`rrnav.lane_arrive`) and reproduced on the host, deterministically, by
`rrgal.check_segments`.* **The cause**: FLT began a fresh segment of the
black box in `fl_rec`, at the START of its tick - after NAV's tick of the
same tick (NAV ticks first, 17.7). The start state was the block as FLT
found it: the simulation's a tick on wherever NAV's tick had moved it (an
arrival re-bases W, places the ship, makes the gate the local object), and
NAV's put back as the tick began (`nv_rpre`/`nv_rfix`, kept only when the
ring was FULL at the tick's start). And an event NAV wrote in that tick
went into the ring while it was still FULL - lost - though the tick was the
new segment's first. So a cut on a lane's **arrival tick** gave a segment
whose replay arrived with no record (the row's failure), and a cut on a
second lane's **entry tick** (the entry itself sets FULL | LOST, so no block
was kept) one that started a tick on and never entered the lane. Before
18.25.2 a lane under 256 ticks met it rarely; at 6 to 9 s nearly every
LOST lane holds a 256th tick.

**The rule**: FLT begins the fresh segment at the **END** of its tick
(`fl_fresh`, from `fl_tick`'s checkpoint step): the ring FULL, and this
tick has left the sim's tick a multiple of 256. Its start state is the
block as that tick LEFT it - NAV's and the simulation's alike, exactly the
state before the next tick - and every event NAV writes in the next tick
goes into the fresh ring. `fl_rec` with the ring FULL records nothing and
cuts nothing. NAV's `nv_rpre`, `nv_rfix`, `nv_cpnav` and the kept block in
`run_work` (`NV_FIXT`, `NV_FIXB`) are gone; `RRLN_HDR`'s rule is as 18.20
says (NAV's next tick sees the fresh segment and the mode the start state
has). Neither of the other shapes weighed was needed: the segment's
head is the system it began in as before (a segment that begins inside a
lane replays from its start state, whose lane carries on, and holds the
arrival's `EVT_SYSREC`), and the cut is not deferred (the ring's capacity
is unchanged: a LOST segment still waits at most 255 ticks).

**Numbers**: no `RR_SIMVER`, `RR_ABI` or format move - the .RRC and its
replay are unchanged; what changes is that the guest's segments are now
what `rrsim.record` would write. **Bytes**: FLT 16,183 -> 16,187 (`fl_rec`
120 -> 76, `fl_tick` 326 -> 336, `fl_fresh` 38); NAV 19,927 -> 19,832
(-95: `nv_rfix` 42, `nv_rpre` 27, `nv_cpnav` 11 and their calls).

**Tests**: `rrgal.BlackBox` is the reference of the guest's black box -
FLT's ring, NAV's hold-0 records, `RRLN_HDR`, `RRSRF_LOST`, the cut, and
F9's `sh_save`/`sh_sysrec` - and `check_segments` the sweep: lane 1 out of
home, then lane 2 (VATIS to NOMAR, 224 ticks) entered so a second-lane
cut falls on every one of the 256 offsets from its entry (its entry and
arrival ticks among them), F9 in the generation, mid-lane, on the arrival
tick, just after and 300 ticks on - 831 saves, each replayed by
`rrnav.play_system` to the state saved on. `regulus-lane-exact`
(`t_regulus_lanemod`) runs it, and under the old cut (`cut='start'`) it
fails at offsets 0 and 224 - the row's AttributeError among them (red
arm); FLT as assembled (unicorn) cuts at `fl_tick`'s end and not in
`fl_rec`, red with the `call fl_fresh` a NOP. `regulus-lane`'s replay now
names the cause instead of raising, and `regulus-gal-map`'s ring check
reads the ring across a cut (a fresh segment between its two reads).

#### 18.25.5 The tunnel's entrance

*"After they fly through the gate, make the squares start appearing far
away at first, then fly through. Aka, a clean 'entrance' and 'exit', with
the goal of a seamless full experience."* The mouth's mirror (18.25.2):
`rrgal.lane_packet` and NAV's `nv_flane` draw no square whose identity
`s + (jt >> 4)` is under **`LANE_SQ - 1`** (6) - the farthest square of
the lane's first tick. So the lane's first frame holds that one square at
the far end and the glare; the next is born at the far end at tick 16,
the next at 32, each coming toward and past the ship; the tunnel is full
(seven squares) only while both ends are out of sight, and empties at the
mouth as before. Identities 6 to `(jn >> 4) - 1` are drawn: seven on the
shortest lane (218 ticks: 6..12, full for one 16-tick slot at its middle),
fourteen on the longest (328: 6..19). The bend, the glare, the nesting
proof (`lanecheck`: removing squares keeps the rest nested) and the
generation's slices are unchanged; drawing only, no `RR_SIMVER`.

**Bytes**: `nv_flane` 486 -> **494 (+8)**: `cmp ax, LANE_SQ - 1` and its
branch.

**Measured** (`rrbench lane`, the 224-tick lane; k cycles mean / worst
tenth / worst frame; 18.25.2's in brackets): the tunnel while the system
is made - its first 31 frames, where the entrance is - Hercules
115/153/158 (193/231/237), CGA 129/174/186 (246/283/296), VGA 119/156/162
(176/198/200); the tunnel after it Hercules 147/188/203 (157/198/205), CGA
187/249/266 (200/261/277), VGA 139/199/229 (142/187/221); the arrival and
the drop-out as before. The lane's first frame: 121k, 186k, 111k.

**Tests**: `regulus-lane-exact`: every lane frame of three lanes on three
adapters equals `lane_packet` under unicorn; red arm: the entrance's
branch made to draw (`jnb` over the `jmp` made `jmp`) parts a FRAME.
`rrexact`'s lane scenes add jt 16 and 32 (the first two squares born) - 33
tunnel packets, EXACT on CGA.

**One gate, no enemy** (asked, not built): the simulation already keeps an
enemy and a gate (or a station) out of one area in a run. An enemy is made
in a run only by an INTERCEPTION, inside a jump (`nav_tick`'s `NM_JUMP`:
`spawn_record`), and a jump has already left the local object behind
(`depart`: `lkind` 0, `here` 0FFh) - so the fight is in open space. Every
way out of that area to a gate or station is a jump or a lane, and both
begin with `depart`, which despawns the enemy (`rrsim.despawn`); a jump in
contact is refused inside `ESCAPE_HU` and otherwise takes the long spool,
then departs. A lane is entered only from `NM_AREA` at a gate (the ring is
the gate's local object), which no enemy reaches. So "a gate flown through
with an enemy present" is unreachable in the shipped game. The exceptions
are HOSTS: `EVT_SPAWN` is written only by a test host (17.14: `rrsim.py
system`'s recordings fight beside the station; `reguluscockpit` pins a
gunship), and a Skirmish's `RRSN_AREA` station is a backdrop scenario with
no gates.

---

## 19. Ships, the hold, credits and the save slots (Phase 4a)

**Status (2026-12-07): CONTRACT, written in Wave H0 of
[REGULUS-SHIPS-PLAN](plans/REGULUS-SHIPS-PLAN.md) before any guest code;
19.6 and 19.7 BUILT in Wave H1 (`RR_ABI` 40: the RUN block v3, the nine
slots, the front screen - 19.7.1 to 19.7.3 are as built and measured).
The host references are built: `tools/rrship.py` (new, NORMATIVE for this
section's tables, the derivation, the hold, breach, repair, the slot file
and NEW RUN), `tools/rrsim.py` at `RR_SIMVER` 22 (the stat block, power,
armour, events 5-9), `tools/rrnav.py` (the drive, the launch) and
`tools/rrgal.py` (the RUN block v3). The GUEST is unchanged: 19.16 says
how the references keep its bytes until Waves H1, H2 and H4 switch them.**
**AS BUILT (Wave H2, 2026-12-07): the guest flies 19.2's stat block, power,
routing, armour, the drive and the tier rule at `RR_SIMVER` 23 and
`RR_ABI` 38, equal to the reference tick for tick (`regulusflight`,
`regulusframe`, `regulus-route`); the classes are EIGHT (the owner: "no
reason not to have all we plan to in"), and the weapon record carries a
reserved PIERCE (19.2.1).** Each subsection's *As built (H2)* line says
what differs from the contract written in H0.
Every number here not marked measured is PROPOSED for balance, and each
lives in one place in `rrship.py` or `rrsim.py`. The ship art (hulls,
outlines, masks) is [REGULUS-SHIPS-ART](plans/REGULUS-SHIPS-ART.md) and
`tools/rrshipart.py`.

### 19.1 The classes

Six flyable classes, in CLASS order (`rrship.CLASSES`, `CLASS_NAMES`):
**WREN** 0 (the starter, the only class unlocked in a new slot), **KITE**
1, **CORSAIR** 2, **MASTIFF** 3, **PILGRIM** 4, **ATLAS** 5. Ids 6 and 7
are reserved for **LANTERN** (the sensor scout) and **MAGPIE** (the
salvager, which salvages more), named and not built; META's `unlocked`
word (19.7, since H1; it was a byte) has their bits and room for eight more.

*As built (H2):* LANTERN 6 and MAGPIE 7 are BUILT as classes (the owner,
2026-12-07): `CLASS_N` 8, META's `unlocked` holds them (a WORD since H1). Two class fields the
simulation never reads: **`sensor`** (LANTERN 2: a lane's danger seen
before the jump, and a scan two lanes out on the galaxy map - consumed by
the map's later wave; 0 every other class) and **`salvage`** (/256 added to
a salvage's yield; MAGPIE 128, +50% - consumed when salvage into SCRAP is
built). Proposed stats (REGULUS-SHIPS-PLAN 3.2): LANTERN 3800/900, accel
60, turn 3/144 (73 deg/s), shield 100, hull 90, armour 13 (5%), plant 5,
energy 380, a weak beam W(2, 16, 9, 18, area 12) and bolt W(8, 40, 22, 30,
36, 110, 5), 8 flares, drive 70 (1.9 s), 30 t, 4 cells, 450 CROWNS; MAGPIE
2900/750, accel 40, turn 4/150 (38 deg/s), shield 140, hull 160, armour 38
(15%), plant 5, energy 420, beam W(2, 12, 8, 20, area 14) and 2 missiles,
3 flares, drive 120, 60 t, 12 cells, 400 CROWNS. Their holds are the art's proved masks (LANTERN 2 x 2, `00000303h`;
MAGPIE 4 x 3, `000F0F0Fh`); their hulls are finished
(`models/ships/lantern.rrm`, `magpie.rrm`), not yet wired.
**The hulls are wired (`RR_SIMVER` 26, `RR_ABI` 58, 11.6.1):** WREN,
PILGRIM, ATLAS, LANTERN and MAGPIE carry their own hulls' PROPS ids 30-34
(`rrship.MDL_HULL`; the block's `model` byte), drawn on SETUP from R3D's
guest slot. (From H2 until then they showed a PLACEHOLDER of R3D's own:
WREN and MAGPIE the FIGHTER, PILGRIM and ATLAS the GUNSHIP, LANTERN the
RAIDER.) No class colour
is baked anywhere (colours will be per faction). A class row holds its preset stat fields
(19.2's names), its two mounts (`rrsim.W`), `dmg_bonus` (/256), `mass`
(t), its hold `mask` (19.4) and its `unlock` cost in CROWNS. The table is
REGULUS-SHIPS-PLAN 3.2's; `rrship.py table` prints it derived.

**Models.** CORSAIR, MASTIFF and KITE fly R3D's own fighter, gunship and
raider. WREN, PILGRIM, ATLAS, LANTERN and MAGPIE fly their own hulls
(`apps/regulus/models/ships/`, REGULUS-SHIPS-ART 1), PROPS ids 30-34
since `RR_SIMVER` 26 (11.6.1). **A player's own model is never drawn in the cockpit
view**: the view is first person, and the player's hull appears only on
the title, on ship select (R3D's guest slot, one object, one load a class
change) and as the inventory's OUTLINE (polygons, 19.14 - no R3D). So in
flight R3D's one guest slot (11.6) belongs to the WORLD: the area's local
object or the enemy (19.9). The KITE and CORSAIR wear the pirates' colours
today; a player livery is an open ART question, not a contract.

### 19.2 The stat block 22, power, routing, armour and the drive (`RR_SIMVER` 22)

**`STAT22`** (44 bytes; was 43): `shield_rech` and `energy_rech` are gone;
`plant` takes `shield_rech`'s byte (10), `armour` takes `energy_rech`'s
(16), and **`drive`** is appended (43). Every other field keeps its offset:

| at | field | | at | field |
|---|---|---|---|---|
| 0 | dw `speed_max` | | 16 | db **`armour`** (/256 of hull damage removed) |
| 2 | dw `rev_max` | | 17 | db `hit_radius` |
| 4 | dw `accel` | | 18 | 2 x 10: `w` (the mounts, `WEAPON`) |
| 6 | db `turn_k` | | 38 | db `bump` |
| 7 | db `turn_duty` | | 39 | db `model` |
| 8 | dw `shield_max` | | 40 | db `profile` |
| 10 | db **`plant`** (units a phase-2 tick) | | 41 | db `turn_rate` |
| 11 | db `shield_delay` | | 42 | db `flares` |
| 12 | dw `hull_max` | | 43 | db **`drive`** (the escape spool, ticks) |
| 14 | dw `energy_max` | | | |

The simulation block grows 364 -> **366** (the two STATs); its spare byte
`espare2` (offset 82) becomes **`proute`**, the player's ROUTING (0
BALANCED, 1 SHIELDS, 2 WEAPONS: a zeroed block is balanced). No field
before `pstat` (217) moves; `estat` is 261, `thing` 322, `lfc` 362.

**The power rule** (`rrsim.power_split`): on phase 2, with `P = plant`
and `q = ROUTE_Q[proute]` = (2, 3, 1):

    s = (P x q) >> 2      shield points, added on phase 2 of a cycle with
                          (cyc & 3) == 0 while the delay is 0 (today's place)
    w = P - s             energy, added every phase 2 (today's place)

It is today's two adds with the amounts computed: at BALANCED a plant of 5
splits 2 / 3 and 7 splits 3 / 4, which are today's fighter's and raider's
`shield_rech` / `energy_rech` and the gunship's. So **no accumulator, no
spill** (the plan's earlier `psacc`/`esacc` are not built), and today's
three ships fly identically - proved, 19.16. The enemy flies BALANCED
(its own `estat.plant`, no routing field). FLT may compute `s` and `w`
once a routing change and an `EVT_PSTAT` rather than every tick; the
values are the rule's.

**Armour** (`rrsim.armour_cut`): in `damage()`, on a hit that reaches the
hull, `rem = dmg - shield; rem -= (rem x armour) >> 8; rem at least 1`.
Both sides, every shot; a bump's shield loss is untouched. One MUL on a
hull hit. `ARMOUR_MAX` 192 (75%), enforced by the derivation and the tier
rule, not by the tick.

**The drive** (`rrsim.drive_timers`, read by NAV's tick from the
player's `pstat`): `JT_SPOOL` = (`drive` >> 2) + 9, `ESCAPE_SPOOL` =
`drive`, `CHARGE_T` = `drive` (36, 109, 109 at `DRIVE_STD` 109, today's
constants). The jam (`JAM_T`) and the lanes are unchanged.

*As built (H2):* the block is **46 bytes** - each mount's record gains the
PIERCE byte (19.2.1), so `w` is 2 x 11 at 18, and `bump` 40, `model` 41,
`profile` 42, `turn_rate` 43, `flares` 44, `drive` 45; the simulation block
is **370** (`pstat` 217, `estat` 263, `thing` 326, `lfc` 366). FLT works the
split out every phase-2 tick (one 8-bit MUL); the enemy's BALANCED split is
`plant >> 1`, no MUL. The routing changes by the link (`RRSL_ROUTE`, P's
presses) at the END of a tick, after its checkpoint copy, so it is applied
before the next tick, NAV's included - as `rrsim.record` applies an event.

#### 19.2.1 PIERCE (reserved, `RR_SIMVER` 23)

The owner (2026-12-07): *"We can have weapons that negate/pierce some
amount of armor to balance it out, also; ballistics that have their own
ammo count, for example."* So the weapon record (`rrsim.WEAPON22`) gains
**`pierce`** (db, /256, at its offset 10): the share of the target's
armour a hit IGNORES - `armour_cut(rem, max(0, armour - pierce))`. **0 on
every weapon today**, which is today's rule exactly. A beam's hit takes
its own weapon's pierce; a SLOT carries no mount, so a missile takes its
owner's first missile mount's and a bolt its first bolt mount's
(`rrsim.slot_pierce`; no ship has two bolt mounts). **Ballistic weapons**
- a future `WK_*` kind with rounds of its own, the missile's `ammo` the
precedent - are the first expected users; they may carry their own pierce
in the slot then. Host checks: `layout_selfcheck` (pierce 0 neutral, 32 of
64 cuts half, 90 on an enemy bolt parts a fight); guest: `regulusflight`
3c gives the MASTIFF's enemy a pierce of 64 and compares every tick, with
a red arm.

### 19.3 The derivation and the parts

**`rrship.derive(class, parts, cargo) -> STAT22`** is the ONE way a
player's stat block is made in a run (the loadout never reaches the
simulation directly). In order:

1. the class's preset (`turn_duty` 0, `profile` 0);
2. the fitted PARTS (below): a mount replaced, or `plant`, `armour`,
   `shield_max` added, or `drive` set; each part's mass added to the hull's;
3. the damage bonus on each mount: `dmg + ((dmg x dmg_bonus) >> 8)`, at
   most 255; `armour` at most `ARMOUR_MAX`;
4. the LOAD: `f = (mass << 8) / (mass + (cargo >> LOAD_SH))`, at least
   `F_MIN` 128 (`LOAD_SH` 2; the hull's mass at most 255, so one 16-bit
   DIV), and `speed_max`, `rev_max`, `turn_rate` `x f >> 8`, `turn_rate`
   at least `TURN_MIN` 32. Acceleration is not loaded (the owner: "turn rate
   and top speed").

`derive(class, stock, 0)` is the class (no load): Quick Skirmish flies
that, locked classes too. On the guest it is `rrderive.inc`, shared as
SOURCE by SHL and STN (rule 5), about 250 bytes predicted.

**PARTS.** A ship has six PART SLOTS: GUN 0, ALT 1, PLANT 2, DRIVE 3,
ARMOUR 4, SHIELD 5 (`rrship.PS_*`). The ship record (19.6) holds a part
id a slot; **0 is the class's STOCK part**. A part (`rrship.PARTS`)
names its slot and its effect - a mount (`w`), `plant +n`, `armour +n`,
`shield_max +n` or `drive = n` - and its mass. **A part is also an ITEM**
(`ITF_PART`, stack 1, `part` its id), so a looted, bought or unfitted
part sits in the hold. Swapping parts is the station's **PARTS** screen (a
tab, 19.14), read-only in this phase and live in Phase 4b; buying is 4b's
MARKET. Six starter parts are in the table (proposed).

*As built (H2):* `derive` makes the 46-byte block. On the guest the
derivation is not built yet (H4/H5's `rrderive.inc`): FLT's presets
`fs_pship0..7` are `rrship.derive_fields(k)` emitted by `rrsim.py emit`, and
a cargo-laden block reaches FLT only by the link (`RRSL_PSTAT`, the block
at `RRST_DSTAT`, 19.8) - proved with a poked mass in `regulusflight` 3c.

### 19.4 The hold and the items

**The lattice** is **8 columns x 4 rows**, 32 cells, cell = row x 8 +
col; a class's **mask** is a dword of usable cells (REGULUS-SHIPS-ART 3,
proved inside each hull's outline by `rrshipart.py`): WREN `00000707h`
(6), KITE `00000103h` (3, its claws), CORSAIR `00000303h` (4), MASTIFF
`00000707h` (6), PILGRIM `001F3F1Fh` (16), **ATLAS `7F7F7F7Fh` (28)**.

**Why ATLAS is 28.** The screens draw inside the cockpit's viewscreen
(19.14). A legible cell is 24 x 18 inside a shared one-pixel frame, a
pitch of 25 x 19 (an 8x8 icon with its count in the small font, over a
3-letter label). The grid area is 185 x 104 on CGA, EGA and VGA and 320
x 160 on Hercules, so **seven columns fit there and eight (201 px) do
not**; Hercules fits all eight. Seven by four is the most the format
holds legibly on every adapter, and ATLAS takes all of it. A later hold
upgrade sets more mask bits on the same lattice without moving a format.

**A cell** is two bytes: db the ITEM, db the COUNT (1 to the item's
STACK; 0 with item 0). One item type a cell. `run_hold` is 64 bytes.

**The ITEM table** (`rrship.ITEMS`, ids stable, later phases append; 20
bytes an item):

| at | field |
|---|---|
| 0 | db x 10: the name, NUL-padded (the detail line) |
| 10 | db x 3: the cell's label |
| 13 | db mass, tonnes a unit |
| 14 | db stack, units a cell at most |
| 15 | db flags: `ITF_MISSION` 1, `ITF_KEEP` 2, `ITF_CONTRA` 4 (reserved), `ITF_PART` 8 |
| 16 | db glyph, the item's 8x8 icon |
| 17 | db part, a PART id (0 none) |
| 18 | dw base value, credits a unit (nothing reads it in 4a) |

Ids 1-8: SCRAP (debris salvages into it: later), ORE, FOOD, MEDICINE,
MACHINES, LUXURIES, EFFECTS (the background's, `ITF_KEEP`), CRATE (mission
cargo, `ITF_MISSION`); 9-14 the starter parts.

**The rules** (`rrship`): `hold_put(item, n)` is the ONE way anything
enters the hold - it tops up usable cells of that item in index order to
the stack, then fills the first usable empty cells; what does not fit is
returned (a pick-up then says `HOLD FULL`). `eject(cells)` empties whole
cells. The **cargo mass** is the sum of count x item mass. A breached cell
(19.5) is unusable. Ejecting an `ITF_KEEP` or `ITF_MISSION` cell asks a
second time; **ejecting mission cargo CANCELS its mission** (the owner),
which Phase 5 applies to the mission record in `run_hooks`.

### 19.5 Hull breach and repair

**Breach** (`rrship.breach_*`). `BREACH_AT` = (171, 85) /256: each time the
hull falls below `(hull_max x t) >> 8` for one more of them, ONE hold
SECTION is breached. The section is the `(key mod n)`th of the `n` usable,
unbreached cells in index order, `key = gseed ^ ((jumps & 0FFFh) << 4) ^
(k x 9E37h)`, `k` the breach's number - a pure function of the run, so the
same run breaches the same cell. What the cell held is LOST, the cell is
marked in the ship record's `hdmg` and `brk` counts the thresholds taken.
**It is applied outside the tick**, by SCR at the frame after FLT
publishes a hull below a threshold (in a run only; Skirmish has no hold):
SCR changes the hold and the ship record, writes the derived block through
`RRSL_PSTAT`, and FLT records `EVT_PSTAT` (19.8), so a recording replays
the mass change without the hold. The NOTE says `HULL BREACH - 4 ORE
LOST`; the inventory draws a breached cell as a checker hatch with `DMG`.

**Repair** (`rrship.repair`): the station's REPAIR buys hull points at
`REPAIR_HULL_CR` 2 credits each, as many as the credits buy, then, once
the hull is whole, breached sections at `REPAIR_CELL_CR` 40 each; `brk`
re-arms to what the new hull is below. **Shields recharge free; hull costs
credits** - which is what makes armour (19.2) worth flying.

#### 19.5.1 The breach as built (`RR_ABI` 75)

`rrship.breach_run` (the run's hold and ship record, the flight's hull and
`hull_max`, the run's `gseed` and `jumps`) is normative; SCR's `nv_breach`
(`rrpod.inc`) applies it every SYSTEM frame of a run, FIRST, while the link
holds no request FLT has not taken: a section lost empties its cell, sets
its `hdmg` bit and counts in `brk`; any lost - `RRSL_PSTAT` 2 (FLT re-derives
the load with `rd_derive` and records `EVT_PSTAT`) and NAV's note 13 `HULL
BREACH` (the 20-cell line has no room for `- 4 ORE LOST`; the inventory
shows the `DMG` cell). A breached section is chosen among the usable
unbreached cells, empty or not (Q3's recommendation). The tick is unchanged:
`RR_SIMVER` stays 33 - the recording carries the `EVT_PSTAT`.
`tests/regulus/breach-wren-gunship-s1.rrc` (`rrship.breach_flight`: a laden
WREN in a fight the passive bot loses; an empty section at the first
threshold, the ORE's at the second) and its red arm (`BREACH_RULE` off: the
flight differs); the row `regulus-pod`'s second half pokes the hull under
each threshold on three adapters. SCR +~230 bytes.

### 19.6 The RUN block v3 and the ship record v3 (amends 18.17, 18.22)

*Amended by 12.7.4 (`RR_ABI` 53, ARMS A0):* the ship record is **v4, 40
bytes** (the fitted ship: weapon ids on the mounts, two utility slots, eight
upgrades, two reserves, two fuel bytes - 12.7.4's table; offsets 0..23 as
below), and the saved part gains **`run_armoury`** (24 bytes at 236, after
`run_hooks`, 12.7.5): the saved part is **260** bytes - `run_credits` 66,
`run_bg` 70, `run_intro` 71, `run_hold` 72, `run_perks` 136, `run_loot` 140,
`run_hooks` 204, `run_armoury` 236, `run_nodes` 260 - and the block
**1,860** (`run_lane` 772, `run_stage` 788, `run_work` 1,300, `RRST_DSTAT`
1,812, **48** bytes: the stat block with the weapon records' `split`). The
table below is v3's.

The saved part `[0, run_nodes)` grows **138 -> 228** bytes; everything
after it moves up 90; the block is **1,824** bytes (was 1,690), ending at
STATE 7,264, under `RRST_PRIV` 9,216. The head (0..25) is 18.17's.

| at | bytes | field |
|---|---|---|
| 0 .. 25 | | magic, GALVER, GENVER, gseed, node, from, flags (`RUNF_DEBUG` **8**: begun in debug mode), clock, kills, jumps, visited, `run_gal` - as 18.17 |
| 26 | 32 | **`run_ship`**, the ship record v3 (below) |
| 58 | 4 | **`run_credits`** (dd, at most 9,999,999) |
| 62 | 1 | **`run_bg`**, the background |
| 63 | 1 | **`run_intro`**: 0 done, 1 the tutorial due, 2 the story due |
| 64 | 64 | **`run_hold`** (19.4) |
| 128 | 4 | `run_perks` (reserved, 0) |
| 132 | 64 | `run_loot`: 16 records of (db node, db item, db count, db flags: 1 LIVE, 2 POD) |
| 196 | 32 | `run_hooks` (as today) |
| 228 | ... | `run_nodes` 256, `run_names` 256, `run_lane` 16, `run_stage` 512, `run_work` 512 (moved) |
| 1780 | 44 | **`RRST_DSTAT`**: the derived STAT22 (19.3), unsaved scratch |

**The ship record v3** (32 bytes, `rrship.SHIP3`): db set (1), db class,
dw hull, dw shield, dw energy, db x 2 rounds by mount, db flares, db
**route**, db x 6 **parts**, db **brk**, db 0, dd **hdmg** (the breached
cells), 8 x 0. CONTINUE applies it as 18.22 does (each value the least of
the saved and the fresh derived ship's, the hull at least 1) and restores
the routing and the parts.

`run_credits`, `run_hold`, `run_loot` and `run_ship` are written by STN,
SCR (breach, pick-up) and SHL (NEW RUN, the save) only; NAV's tick touches
none of them.

### 19.7 The save file v3: nine slots (replaces 18.22's file)

*Amended (`RR_ABI` 53):* the slot record is **version 4** (`SL_VER`,
`RRRS_V`): its RUN part holds the 260-byte saved part (19.6's amendment) at
96; version 3 is refused as BAD (nothing is shipped). The fence (19.7.2)
adds the FIT rules (12.7.3): mount k is 0, `0FFh` or a weapon whose fit mask
(`rrshp_fwfit`) has the bit class x 2 + k; utility slot k is 0, `0FFh` or a
utility whose mask (`rrshp_fufit`) has it; the four parts as before. States
6 STRANDED and 7 ADRIFT (12.7.8) are refused until their waves.

**`SYSTEM\APPDATA\REGULUS.SAV`**, exactly **4,608** bytes: nine slot
records of 512, slot n at `(n - 1) x 512`, no file head (each record
fences itself). An all-zero record is an EMPTY slot. `REGULUS.RUN` is
neither read nor written once H1 lands (nothing is shipped).

| at | bytes | field |
|---|---|---|
| 0 | 4 | `'RRSL'` |
| 4 | 1 | version 3 |
| 5 | 1 | the slot, 1-9: must equal its position |
| 6 | 1 | state: 1 LIVE, 2 KILLED, 3 WON, **4 FRESH** (a pilot, no run), **5 ABANDONED** |
| 7 | 1 | flags (reserved, 0) |
| 8 | 2 | 512 |
| 10 | 8 | the node's name (the box's line) |
| 18 | 14 | reserved |
| 32 | 64 | **META** (below) |
| 96 | 228 | the RUN block's saved part (19.6) |
| 324 | 186 | reserved |
| 510 | 2 | the checksum: 18.22's `rol` sum over the 255 words before it |

**META, per slot** (64 bytes, `rrship.META`): dw `pts` (the **CROWNS**,
saturating), `runs`, `deaths`, `wins`, `abandons`, `best_sys`,
`best_jumps`, `last` (the last award); db `mflags` (bit 0: the tutorial
shown), db `last_class`, dw **`unlocked`** (offset 18: a bit a class, bit 0
WREN always - a WORD since H1: eight player classes in Phase 4a, the owner
2026-12-07, and room for sixteen; `rrship.CLASS_MAX`), db `last_bg`, db
`perk_slots`, dw `bg_unlocked`; dd `perks_owned`; 16 bytes `store` (Phase
6); 20 reserved. "Unlocks are per
slot - a slot is a save, and a save has its own progression" (the owner).

**The fence, per record** (`rrship.load_slot`): 18.22's checks (magic,
version, size, state, checksum; the RUN part's 'RN', GALVER, GENVER, node,
from, ALIVE iff LIVE); the slot equal to its position; META's bit 0 set;
FRESH with an all-zero RUN part; the class under the class count
(`rrship.CLASS_N`, the build's `RRSHP_CLASSES`: nothing assumes six) and set in `unlocked`
unless `RUNF_DEBUG`; parts in their own slots; `hdmg` inside the mask;
credits at most 9,999,999; `run_bg` under the background count;
`run_intro` at most 2; the routing under 3; every hold cell's item known,
its count 1..stack, item 0 with count 0, nothing outside the mask or in a
breached cell. **A refused record is its slot's alone**: `SLOT DAMAGED`,
treated as empty and written over by its next use; the other eight load.
A file of another length refuses all nine.

**The life of a slot.** Created at its first NEW RUN (written LIVE, META a
new pilot's with the tutorial marked); browsing writes nothing. D and Y
zero it (its META and unlocks with it). A run's end - death, REGULUS, or
**ABANDON RUN** (paid as a death, counted in `abandons`) - pays the award
(18.22's `meta_award`) into the slot's META (`rrship.run_end`).
`rrship.box_lines` and `run_choices` are the front screen's text.

**In memory.** The spine holds the whole file (4,608 + 2 bytes of its
bss) at `RR_RUN_OFF`, replacing the 174-byte record; read ONCE in the entry
proc, outside every bracket (one `od_read`). The selected slot is
`RRO_SLOT` and debug mode `RRO_DEBUG` (two of the options record's spare
bytes).

**`RRSV_RUN`** keeps AL 0-2 (SAVE, END, CONT) on the SELECTED slot and
adds AL 3 `RRRQ_SEL` (DL the slot: selected, no write), AL 4 `RRRQ_DEL`
(zeroed and written), AL 5 `RRRQ_NEW` (ES:DI the new META: the slot
written LIVE from the RUN block) and AL 6 `RRRQ_ABANDON` (END as
ABANDONED).

**The write: `OSAPI_FILE_WRITE_AT`** (door 0x5E, SPEC.md 18.4.7) - the
facility DOS's write window already uses (SPEC.md 96.11.6). Its OFFSET must
be a multiple of the volume's CLUSTER and its COUNT a multiple of 512 or
reach the file's end, so a slot is written as **the cluster(s) that hold
it**, from the in-memory image (`rrship.write_window(n, cluster)`; the
cluster from `OSAPI_VOL_STAT`): on a 360KB or 720KB floppy (1KB clusters)
slot 3 is bytes 1,024..2,047, one call. It is the INSIDE arm: no FAT, no
directory entry. The SDK gains one ENTRY in the shared include,
**`od_write_at`** in `apps/os88data.inc` (SI the name, ES:BX the whole
image, CX its length, DX:AX the changed bytes' offset, DI the state
byte), behind `%define OD_WRITE_AT` so the five other packages assemble
byte-identical; no kernel cell, no `os88api.inc` change, so no ABI lock
moves. It keeps `od_write`'s rules: the first write of a session is a
full `od_write`, a banked folder that refuses falls back to a walk and a
full write, and kern_small (no WRITE_AT, SPEC.md 18.4.7.4) writes the
whole file. On kern_mega a real-mode bracket keeps `RRSV_DEFER`: the
whole file at the exit.

#### 19.7.1 The front screen (as built, Wave H1, `RR_ABI` 40)

*Amended by 15.9 (Layout A, `RR_ABI` 42):* the slot box is the LICENCE
CARD (its lines are `rrtitle.licence_lines`, not `rrship.box_lines`), the
hint row the FOOT BAR (centred, 40 cells; its keys in their own colour),
the rows' places 15.9.1's; the keys, states, questions and messages below
are as built here.

SHL's title is a row-table page (15.8, `sh_pg_title`): the title large,
then FOUR rows of 38 cells, centred - the SLOT BOX's line (20 cells, a
margin and `rrship.box_lines`' text, `BOX_W` 19) and beside the first two
the CHOICES (18 cells: `< `, a value of 14, ` >`) - then the HINT ROW.
CGA/VGA: the rows at y 158, 166, 174, 182 (pitch 8), the hint at 191;
Hercules: 274 + 11 n, the hint at 318 (`L_T0`, `L_TP`, `L_HY`).

| row | the box (left) | the choice (right) |
|---|---|---|
| 0 | `SLOT 3` (cyan) | `NEW RUN`, or on a live slot `< CONTINUE >` / `< ABANDON RUN >` |
| 1 | `RUN AT NOMAR` / `NEW PILOT` / `LAST RUN: KILLED` / `LAST RUN: REGULUS` / `LAST RUN: ABANDONED` / `EMPTY` / `SLOT DAMAGED` / `SAVE NOT READ` | `QUICK SKIRMISH` |
| 2 | a live run: `JUMPS 3  WREN` (the class, `rrshipf.inc`'s names: eight and more, never six); else `SHIPS 1/8` (the unlocked bits of the class count) | - |
| 3 | `CROWNS 140` | - |

The selected choice is drawn black on cyan (`SHA_SEL`), its arrows only
where Left and Right do something (a live slot's first choice). The HINT
ROW is `1-9 SLOT  D DELETE  O OPTIONS  ESC QUIT`, or a confirmation or a
message in cyan: `DELETE SLOT 3?  Y DELETES  ANY KEY KEEPS` (40 cells, the
CGA's width: H-S3's `ANY OTHER KEY` does not fit), `ABANDON THE RUN AT
NOMAR?  Y/N`, `SLOT 3 IS EMPTY`, `SLOT 3 DELETED`, `RUN ABANDONED  CROWNS
+35`, `NO SYSTEM\APPDATA` or `RUN SAVE FAILED Enn` (`sh_rsmsg`); a message
goes with the next key; `GENERATING...` once CONTINUE is taken.

**Keys** (19.12 as built): 1-9 `RRRQ_SEL` (no disk: the box is redrawn out
of the spine's image); D on a slot with a record asks (on an EMPTY one:
`SLOT 3 IS EMPTY`); a confirmation is MODAL - Y does it, any other key
keeps and is not acted on; Up and Down flip the two choices; Left and
Right flip CONTINUE and ABANDON RUN on a live slot; Enter takes the choice
- CONTINUE (`sh_cont`), ABANDON RUN (asks), NEW RUN (today's seed page;
H5's pages come before it), QUICK SKIRMISH (today's SETUP); O options; Esc
quits; no key for 20 s the demo. **The title's C and N are retired**;
Enter is no longer SETUP (every row that went title -> SETUP presses Down
first). A slot change resets the choice to the first.

**NEW RUN's save.** The slot needs the RUN block NAV makes at the run's
door, so the slot is written in the run's FIRST SYSTEM FRAMES: SHL's
`sh_rnq` (set by the seed page's Enter, armed again at every flying mode's entry until it is made: a map opened in the first frames does not lose it) becomes the save F10 makes
(`SAVING RUN`, two frames, `RUN SAVED`) as `RRRQ_NEW` with the slot's META
(a new pilot's on an empty or damaged slot: WREN and the one background
unlocked) with the tutorial marked and the class and background
remembered (`rrship.new_slot`). Until H5's ship select **a NEW RUN flies
class 0, WREN** - the only class a new pilot has unlocked - whatever
SETUP's YOU row says (CORSAIR by default since H2); CONTINUE flies the
record's class. **The power routing** is saved in the ship record
(`RRSH_ROUTE`, written with the flares by `sh_ship`) and restored at
CONTINUE by FLT's `fl_shipin` when it is under 3 (`rrgal.ship_record`,
`ship_apply`; merged with H2, which left it unsaved).

**ABANDON RUN** (`sh_abandon`): `RRRQ_CONT` puts the slot's run in STATE,
SHL clears ALIVE there, works out the award (`sh_award`) and pays it AS A
DEATH counted in `abandons` (`sh_pay`, `rrship.run_end`), and
`RRRQ_ABANDON` writes the slot ABANDONED - the record's node name and
galaxy head kept (CONT zeroed STATE's), so the record is `run_end`'s byte
for byte. The award and the box's CROWNS show at once.

**RESULT's award line** reads `CROWNS +n` (`sh_s_crowns`, 19.15);
`rrgal.result_lines` says the same.

#### 19.7.2 The spine, as built

- **In memory**: the image is `rr_sav`, 4,608 bytes of the spine's bss.
  At `RR_RUN_OFF` (192) a 14-byte SAVE DIRECTORY (`RRSAV_*`): db the
  FILE's why (`RRRW_OK` read, `NONE` no file: nine EMPTY, `BAD` another
  length: nine refused, `ERR` the read failed: nine refused), db 0, dw the
  image's offset in the spine's segment (`RRSAV_IMG`: a host needs no
  symbol map), db x 9 each slot's `RRSW_*` (0 OK, 1 EMPTY, 2 BAD = rrship's
  `SW_*`). A refused record is ZEROED in memory, so the session's first
  write (the whole file) replaces it: "written over by its next use".
- **The fence** (`rr_sfence`, `rr_scheck`, `rr_ssum`) is 19.7's list rule
  for rule; its tables are GENERATED (`rrship.py emit-fence` ->
  `build/rrgen/rrshipf.inc`: the class count and masks, each part's slot,
  each item's stack, the limits), so a class, part or item added to
  `rrship.py` moves the guest's fence with it.
- **`RRSV_RUN`** acts on the slot in `RRO_SLOT` (0..8; `rr_oload` clamps
  any other value to 0, so a pre-H1 `REGULUS.CFG` selects slot 1).
  `RRRQ_SEL` (the caller's DL 1..9) sets it and marks the options dirty:
  the selection is written with `REGULUS.CFG` after the bracket, as any
  option. A SAVE onto a slot with no kept record starts from zero with a
  new pilot's META.
- **The write** is `od_write_at` (apps/os88data.inc, behind `%define
  OD_WRITE_AT`): the stamp of the last whole write and the volume's
  cluster, asked once at it with `OSAPI_VOL_STAT` and kept against the
  walk's generation, decide; a refused WRITE_AT falls back to the whole
  file. With the define off the other packages that include the file
  (PIXELSTEIN 3D, WIRECHAT, REALDMG, STICKY NOTES, the browser, ...)
  assemble byte-identical.
- **kern_mega**: a real-mode bracket's SEL, NEW, SAVE, END, ABANDON and
  DEL update the image and answer `RRSV_DEFER`; after `OSAPI_FSX_RUN`
  returns, `rr_rflush` writes the WHOLE file once (the stamp made stale:
  a bracket may have touched several slots), with the toast `Game saved`,
  `Game not saved` or `No SYSTEM\APPDATA folder`.
- **A volume with no `SYSTEM\APPDATA`**: every write answers `FERR_NOENT`,
  said plainly - the note `NO SYSTEM\APPDATA` in flight, the same words in
  the title's hint row after a delete or an abandon, the toast after a
  deferred bracket. The folder is never made (SPEC.md 19.9).
- **`REGULUS.RUN`** (18.22's file) is neither read nor written: an old one
  left on a disk is IGNORED (it is not deleted either).
- **The join with STN (H4's first half, merged into H1):** STN staged the
  v3 fields at `RRST_RUN3` (past `RRST_DSTAT`) until the block was v3.
  Now `RRST_RUN3` IS `RRST_RUN` and every `RRR3_*`/`RRS3_*` is the
  `RRRN_*`/`RRSH_*` of the same value (aliases in `rrabi.inc`, so STN's
  source did not change); the staging area is gone. The inventory opens on
  the run's REAL ship record, credits, hold and loot, and every save
  carries what STN wrote: the slot holds the block's whole saved part, and
  `sh_ship` rewrites only set, class, hull, shield, energy, rounds, flares
  and the routing.

**Measured** (MartyPC, the row `regulus-slots`, 360KB disks - 1KB
clusters, so a slot is ONE cluster at `(n - 1) x 512` rounded down; cycles
of a 4.77 MHz 8088 from `rr_rwrite` to `RRSV_RUN`'s return and from
`rr_rload` to its return; the FDC counted from outside, each command one
`int 13h` call):

| | CGA | Hercules | VGA | the FDC |
|---|---|---|---|---|
| NEW RUN's save, the session's first write (the whole 4,608-byte file) | 1.40-1.53 s | 1.53 s | 1.49 s | 2 reads (5 sectors), 4 writes (12 sectors), 3 seeks: **6 calls** |
| a later save (F10, Esc, END, NEW, ABANDON): the slot's cluster in place | 0.55-0.69 s | 0.63 s | 0.53 s | 2 reads (3 sectors), 1 write (2 sectors), 1 seek: **3 calls** |
| D and Y: the slot zeroed, its cluster in place | 0.61-0.72 s | 0.59 s | 0.66 s | 1 read (1 sector), 1 write (2 sectors), 2 seeks: **2 calls** |
| the load, in the entry proc | 0.44 s | 0.44 s | 0.44 s | 1 read (9 sectors): **1 call** |

Against 18.22's one-record file the first write costs about 0.2 s more
(nine sectors, not one) and a later one about 0.2 s more (a 1KB cluster,
and the kernel's walk to it reads one more time); the load the same. The
ranges are runs on different sessions (where the head is); a selection
by 1-9 makes no call at all (the row counts it).

**Bytes** (rrbudget and symbol spans, against f732e3213): the spine
**+637** image (9,239 -> 9,876: the save's code 1,076 where 18.22's was
476 - `rr_scheck` 430, `rr_sfence` 45, `rr_ssum` 16, `rr_sptr` 16,
`rr_rload` 98, `rr_sv_run` 364, `rr_swrite` and `rr_rwrite` 61,
`rr_rflush` 46 - `od_write_at` 140 with its 3 bytes of state, the fence's
tables 46, and the 174-byte record replaced by the 14-byte directory) and **+4,616** bss (606 -> 5,222: the image and
its walk's words); SHL **+881** image (12,637 -> 13,518: `sh_tbox` 281,
`sh_tkey` 236, `sh_f_slot` 133, `sh_title` 116, `sh_tconf` 79, `sh_pay`
59, `sh_mload` 56, `sh_abandon` 54, `sh_f_thint` 33 and the strings and
class names; the RUN row's `sh_fact`, `sh_live`, `sh_f_run`, `sh_f_fact`,
PRESS ENTER and its blink gone) and **+255** bss
(9,503 -> 9,758) - its derived slot 22 -> 23 KB. The launch claim and the
spine: 262 -> 268 KB of 454. The RUN block 1,690 -> 1,824 bytes (STATE
7,264 of `RRST_PRIV` 9,216).

**Rows.** `regulus-save-exact` (host, unicorn) holds the spine's fence,
load, requests and `od_write_at` and SHL's box, award and pay to
`rrship.py`; `regulus-slots` (MartyPC, CGA, Hercules, VGA) the front
screen by keys; `regulus-run-save` 18.22's whole run in slot 1;
`regulusnavkeys` the title's cell counts (15.8); `regulusmega` kern_mega's
deferred write in a real-mode bracket (19.7.3).

#### 19.7.3 kern_mega (H1)

`regulusmega` (Bochs, a REAL-MODE bracket) selects SLOT 2 by its key,
flies NEW RUN 2A17 and a lane, Esc saves; after the session `REGULUS.SAV`
off C: holds slot 2 LIVE at the lane's far node by `rrship.load_save`,
the other eight EMPTY, and `REGULUS.CFG`'s `RRO_SLOT` is 1: the
selection, NEW RUN's save and Esc's save all deferred in one bracket and
written as ONE whole file at its exit. **Passed** in H1's final pass
(after the merges with H2 and STN): the bracket REAL mode, no fault.


### 19.8 Events (amends 17.14)

| id | name | bytes | written by | applied before the next tick |
|---|---|---|---|---|
| 5 | `EVT_ROUTE` | 1: the routing | FLT's tick taking `RRSL_ROUTE` (P) | `proute` |
| 6 | `EVT_PSTAT` | 44: a STAT22 | FLT's tick taking `RRSL_PSTAT` (eject, pick-up, breach, repair, a part) | `pstat`; hull, shield, energy and rounds clamped to the new maxima (`rrsim.apply_stat`) |
| 7 | `EVT_LAUNCH` | 1: the station's POI | NAV's tick taking `RRSL_LAUNCH` | `rrnav.launch` |
| 8 | `EVT_POD` | 1: a loot record | FLT's tick taking `RRSL_POD` (eject) | `rrsim.pod_born` (19.10) |
| 9 | `EVT_PICK` | 1: an area thing | FLT's tick taking `RRSL_PICK` (a pick-up) | the pod's `thing_drop` |

`EVT_PSTAT` carries the WHOLE block, so a recording never depends on the
derivation's version (as `EVT_SYSREC` never depends on the generator's).
`rrsim.play` applies 5, 6, 8 and 9; `rrnav.play_system` installs 7's
hook. In LAYOUT 21 (19.16) `apply_event` refuses 5-9. Opening the
inventory, the station, the tutorial or the story ticks and records
nothing.

*As built (H2):* FLT takes `RRSL_ROUTE` (P's presses: the routing
advanced by their count mod 3) and `RRSL_PSTAT` (the block at
`RRST_DSTAT`, STATE `RRST_RUN` + 1,780, the v3 position) at the END of a
tick and records each in its ring as a hold-0 record: EVT_ROUTE as (0, 5
| route << 8); EVT_PSTAT as (0, 6) and then 23 records of (0, two bytes) -
hold 0, so `fl_rec` never extends them. A ring without the room goes FULL
(nothing recorded until a fresh segment, whose start state has the
choice). SHL's F9 writes (0, 6, 46, the block); `rrsim.ring_events` reads
the ring the same way. Events 7-9 stay H4/H6/H7's. *H6 (`RR_ABI` 73):
8 and 9 are built - FLT's link takes `RRSL_PICK` and `RRSL_POD` and records
each as (0, 9 | thing << 8) and (0, 8 | group << 8); `EVT_POD`'s byte is the
loot GROUP (19.10.1), not a record's index.*

**The launch** (`rrnav.launch`): the ship at the station's POI, the
station `LAUNCH_HU` (1 km) dead behind, the nose along the line from the
system's light through the station, at half `speed_max`, `NM_AREA`, the
station HERE, no selection, the drive charged. `rrnav --selfcheck` group
16 proves it from every KESTREL station (leaving, no bump), records and
replays `EVT_LAUNCH`, and its red arm (the station put ahead) closes on
the station.

### 19.9 The enemy table and the danger tier

**The ENEMY table** (`rrship.ENEMIES`, `RRSN_ENEMY` order) is its own and
will be the larger: its first rows are today's enemy fighter, gunship and
raider (`rrsim.ENEMY_SHIPS`); more rows arrive with their models (the
authored `cutter`, `picket` and `frigate`, and the props `corvette`,
`freighter` and `lancer`: nine hulls to draw from). Player classes are not
enemies by rule.

**The tier rule** (`rrship.enemy_stat(e, tier)`, tier the node's danger
tier 0..7, rrgal's `TIERS`), applied ONCE when the enemy is spawned
(*as built, H2:* the spawn record's FACTION byte carries it in bits 5-7,
`faction | tier << 5`, `rrsim.SPAWN_TSH`; NAV writes the system record's
byte 13 - 0 for KESTREL, the node's tier for a generated system, 1 for
SETUP's SYS - and FLT's `fl_tier` scales `estat`; the rule itself is
`rrsim.enemy_tier`, which `rrship.enemy_stat` calls):
`hull_max` and `shield_max` `v + ((v x tier) >> 3)`; each mount's `dmg`
`d + ((d x tier) >> 4)` (at most 255); `armour + 8 x tier` (at most
`ARMOUR_MAX`). Tier 0 is the table unchanged. One rule rather than
per-tier rows: one place to tune, eight times fewer bytes. **H2 builds
it**: NAV's `spawn_record` carries the node's tier in a spare byte of the
spawn record and FLT's `take_spawn` scales `estat` by it (a recording's
`EVT_SPAWN` then carries the tier; a Skirmish is tier 0).

**R3D's one guest slot.** One prop-class model can be converted at a time
(11.6). The contract: **the guest slot belongs to the world** - the area's
local object, or the enemy - since the player's own hull is never drawn in
the cockpit (19.1). An interception happens in open space (a jump has left
the local object behind, 18.25), so an enemy with a prop hull is alone in
the slot even when the PLAYER flies a prop-class hull. A prop-hull enemy
beside a prop station or gate (a guard, traffic) is the case that needs
the slot lifted first. Lifting it costs a **second guest slot** (about 1KB
of R3D bss and 150 bytes of code in each of its four builds: recommended)
or moving the hulls into R3D's own models (about 560 bytes each in all
four builds, past 39KB for R3DK). *As built (`RR_SIMVER` 26):* the slot
is still one - the three new enemies are spawned only by interceptions,
in open space (11.6.1).

**The PILOT** (`RR_SIMVER` 24, 12.8.1, 13.5.2): beside the row's ship,
profile and faction and the node's tier, the spawn record carries who flies
it - `rrnav.pilot_for(faction, tier)`, a table by faction banded by tier
(one row today: KRAG), chosen without a draw. The pilot is a property of the
spawned enemy, not of its class or profile: two gunships may have two
pilots, and adding a pilot changes no tick.

### 19.9.1 The new enemies, the promotion, the civil rows (`RR_SIMVER` 26)

**The table** (`rrsim.SHIP_NAMES`, the spawn record's ship byte; FLT's
`fs_eship0..10`, SHL's copy for its bars): rows 0-2 today's fighter,
gunship, raider; **3 CUTTER, 4 PICKET, 5 FRIGATE**, the enemies on the
art's three enemy hulls (`rrsim.ENEMY_N` 6: SETUP's ENEMY row offers the
six, `FS_NENEMY`); then **6-10 the CIVIL rows** - `wren`, `pilgrim`,
`atlas`, `lantern`, `magpie` on the player classes' hulls (`rrsim._civil`:
a trader's beam, the raider's AI profile, which flees below half hull).
No table spawns a civil row yet (REGULUS-SHIPS-PLAN has no trader NPC); a
spawn record CAN name one, and a Skirmish's FLT flies it if poked. KITE,
CORSAIR and MASTIFF's hulls are rows 2, 0 and 1. Tier 0 numbers (the tier
rule scales them like every row):

| row | hull | speed | accel | turn (duty) | shield | hull | armour | mounts | flares | hit r | AI profile |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 fighter | R3D 0 | 3100 | 48 | `EE` 128 | 200 | 160 | 0 | beam 5 / missile x2 | 2 | 20 | 0 |
| 1 gunship | R3D 1 | 2000 | 24 | `B6` 107 | 260 | 260 | 0 | bolt 19 / missile x2 | 3 | 30 | 1 |
| 2 raider | R3D 2 | 3600 | 60 | `B6` 107 | 150 | 130 | 0 | beam 5 / bolt 16 | 3 | 18 | 2 |
| **3 cutter** | 35 | 3400 | 56 | `EE` 128 | 180 | 170 | 16 | beam 6 / missile x2 | 3 | 20 | 0 |
| **4 picket** | 36 | 3800 | 64 | `FF` 171 | 240 | 110 | 24 | beam 4 / bolt 14 | 1 | 16 | 0 |
| **5 frigate** | 37 | 1800 | 20 | `92` 64 | 340 | 340 | 40 | bolt 22 / missile x3 | 4 | 32 | 1 |

The mounts are rows of the one weapon table, tuned: `rrship.ENEMY_FITS`
rows 3-10 (FLINT, SAKER and LURCHER with the enemy's tuning over them, as
the first three rows are), from which FLT's and SHL's presets are built;
`rrsim.EWEAPON` is the host's copy, held equal by rrship's selfcheck. At tier 7
a frigate is hull and shield 637, armour 96 and a 31-point bolt.

**The promotion** (`rrsim.ENEMY_UP`, `enemy_class`; FLT's `fl_tspawn`
and `fs_eup`): an encounter row still names fighter, gunship or raider;
when the spawn is TAKEN, the record's faction and tier promote it - no
draw, so an interception's three draws and every recording below the
thresholds are what they were:

| faction | row | from tier | becomes |
|---|---|---|---|
| PIRATES (3) | fighter | 2 | CUTTER |
| LANE GUARD (4) | fighter | 2 | PICKET |
| LANE GUARD (4) | gunship | 3 | FRIGATE |

KESTREL (tier 0) and SETUP's SYS (tier 1) spawn exactly what they did; a
Skirmish's record has faction 0. FLT's table is `FUP_NFAC` (5) x 3 rows
of (db from tier, db class), 30 bytes, and the code 38 bytes. The AI
PROFILE stays the encounter row's.

**The kill's field and loot** (12.10) are read by the dead ship's
**profile** byte (`FSS_profile`), not its model: rows 0-2's model and
profile are equal, so nothing flown before moves, and a hull of the PROPS
reads its own kind's.

**What changed in recordings:** `RR_SIMVER` 26 rewrote every
`tests/regulus/*.rrc` header; the bodies of `wren-fighter-s6`,
`lantern-raider-s8` and `magpie-gunship-s5` changed (the player's block
carries its class's new `model` byte, so every checkpoint does), the
other seven only in their version byte.

**Measured** (MartyPC, `rrbench run` with `RRBENEMY` the row and
`RRBRANGE` the sweep's centre - 650 hu near, 3,000 mid, 10,000 far - area
0, 48 frames, the model swaying round the crosshair and turning,
2026-12-07; 43 frames a run after the first four, which carry the guest
slot's load; 99 runs). R3D's **`r3.mesh`** stage - the one object's faces
and rows, thousands of cycles a frame, mean / worst tenth:

| model | CGA near | CGA mid | CGA far | Herc near | Herc mid | Herc far | VGA near | VGA mid | VGA far |
|---|---|---|---|---|---|---|---|---|---|
| fighter | 116 / 136 | 77 / 85 | 35 / 45 | 158 / 191 | 102 / 112 | 44 / 57 | 115 / 134 | 75 / 83 | 35 / 45 |
| gunship | 134 / 145 | 88 / 95 | 48 / 51 | 195 / 211 | 121 / 128 | 61 / 65 | 132 / 139 | 85 / 93 | 47 / 50 |
| raider | 100 / 115 | 64 / 74 | 40 / 46 | 132 / 153 | 78 / 90 | 50 / 56 | 98 / 112 | 62 / 72 | 39 / 45 |
| cutter | 100 / 113 | 55 / 67 | 43 / 49 | 133 / 154 | 71 / 88 | 55 / 62 | 99 / 110 | 54 / 66 | 43 / 50 |
| picket | 97 / 107 | 78 / 82 | 32 / 38 | 128 / 137 | 99 / 102 | 39 / 44 | 97 / 104 | 77 / 81 | 31 / 38 |
| frigate | 126 / 138 | 73 / 78 | 32 / 37 | 172 / 189 | 98 / 103 | 41 / 45 | 125 / 134 | 72 / 77 | 32 / 36 |
| wren | 114 / 122 | 69 / 72 | 43 / 54 | 148 / 160 | 86 / 89 | 51 / 64 | 113 / 120 | 67 / 70 | 42 / 51 |
| pilgrim | 112 / 128 | 71 / 78 | 46 / 56 | 151 / 172 | 91 / 102 | 56 / 68 | 110 / 126 | 70 / 76 | 45 / 54 |
| atlas | 124 / 132 | 90 / 94 | 48 / 51 | 170 / 182 | 116 / 122 | 59 / 62 | 122 / 128 | 86 / 91 | 47 / 50 |
| lantern | 98 / 111 | 64 / 80 | 41 / 49 | 125 / 141 | 80 / 101 | 50 / 60 | 97 / 108 | 63 / 80 | 40 / 48 |
| magpie | 123 / 132 | 79 / 85 | 45 / 50 | 168 / 180 | 106 / 114 | 56 / 60 | 123 / 129 | 77 / 84 | 45 / 49 |

`r3.xform` (the transform, `r3_turn` included) is 21-35k for every model
at every range on every adapter - 2-3k more near than far, nothing by
hull. The whole frame (`work`: the tick, FRAME, R3D, VID, SND; the bad
scene's beams and bolts in it), mean / worst tenth:

| model | CGA near | CGA mid | CGA far | Herc near | Herc mid | Herc far | VGA near | VGA mid | VGA far |
|---|---|---|---|---|---|---|---|---|---|
| fighter | 302 / 347 | 254 / 311 | 184 / 228 | 326 / 375 | 261 / 308 | 177 / 212 | 268 / 311 | 223 / 265 | 160 / 189 |
| gunship | 330 / 377 | 270 / 327 | 198 / 244 | 370 / 410 | 281 / 319 | 196 / 233 | 288 / 325 | 237 / 280 | 173 / 198 |
| raider | 281 / 332 | 239 / 301 | 187 / 236 | 294 / 335 | 231 / 274 | 181 / 223 | 251 / 290 | 210 / 245 | 165 / 193 |
| cutter | 287 / 341 | 228 / 283 | 191 / 240 | 301 / 350 | 226 / 265 | 187 / 226 | 252 / 281 | 202 / 237 | 170 / 217 |
| picket | 279 / 326 | 255 / 312 | 179 / 225 | 290 / 328 | 255 / 298 | 170 / 202 | 251 / 282 | 226 / 265 | 153 / 175 |
| frigate | 317 / 365 | 252 / 299 | 181 / 224 | 342 / 384 | 259 / 304 | 172 / 203 | 280 / 320 | 224 / 272 | 158 / 192 |
| wren | 294 / 335 | 242 / 294 | 189 / 239 | 313 / 354 | 241 / 285 | 186 / 222 | 265 / 309 | 214 / 248 | 166 / 202 |
| pilgrim | 297 / 346 | 247 / 302 | 194 / 239 | 318 / 356 | 246 / 290 | 188 / 221 | 264 / 296 | 218 / 258 | 169 / 200 |
| atlas | 315 / 359 | 269 / 319 | 198 / 241 | 340 / 376 | 277 / 322 | 193 / 225 | 280 / 326 | 238 / 279 | 177 / 210 |
| lantern | 281 / 330 | 243 / 295 | 187 / 234 | 288 / 331 | 237 / 270 | 181 / 215 | 250 / 291 | 214 / 247 | 163 / 195 |
| magpie | 316 / 366 | 257 / 307 | 193 / 239 | 341 / 379 | 264 / 300 | 188 / 226 | 278 / 315 | 227 / 271 | 172 / 202 |

**Against the budget** - the dearest hull flying before, the gunship, at
the same level: every new hull's mesh mean and worst tenth are at or
under it on every adapter, but the ATLAS at mid range (CGA 90 / 94
against 88 / 95, VGA 86 / 91 against 85 / 93: its mean 1-2k over, its
worst tenth under), and every new hull's whole frame is at or under the
gunship's (the ATLAS mid on VGA 238 against 237 mean, 279 against 280
worst). No hull was cut. The FRIGATE near is the dearest new one (126k on
CGA, 172k on Hercules: the gunship 134k, 195k). Of the eight, only the
LANTERN mid's worst tenth (80k CGA) stands out from its mean (64k): the
dish face-on. (The near frame's whole is over the 318k CGA budget for
every model, the gunship too: the bad scene's beams and bolts, 6.5.)

### 19.9.2 The enemies by tier (`RR_SIMVER` 36, ARMS A5)

The weapons plan's 3.3 and 4.4: deeper systems meet better-armed ships. A
TABLE - class x tier -> fit, no draw (the owner: spawns will be reworked
later from what a system generates) - `rrship.ENEMY_TIERS`, rows applied in
tier order (the last for a mount wins), before the tier rule (19.9) scales
them:

| row | from tier | mount | becomes |
|---|---|---|---|
| fighter | 2 | gun | VIGIL (area 24) |
| fighter | 5 | alt | STARLING (cool 120, rack 4) |
| gunship | 4 | gun | SERPENTINE (cool 24) |
| gunship | 5 | alt | ROOK (dmg 64, rack 2) |
| raider | 3 | alt | PALL (rack 1) |
| raider | 6 | gun | THRESHER (area 24) |
| cutter | 4 | gun | VIGIL |
| cutter | 6 | alt | STARLING |
| picket | 4 | gun | WARDEN |
| frigate | 5 | alt | ROOK (dmg 64, rack 3) |
| frigate | 6 | gun | THRESHER |

**The one active utility** (`rrship.ENEMY_UTIL`): MANTLE on the gunship
from tier 4 and the frigate from tier 3. The weapons and tiers follow plan
3.3 (CULVERIN not taken: the gunship's tier-4 bolt is SERPENTINE); the
TUNING, the racks and which rows carry MANTLE are INVENTED, for the owner's
play test. Measured on the host (the bot's CORSAIR, seed 1, 6,000 ticks):
the fighter at tier 2 and 5 lost (57 and 76 s), the raider at 3 and 6
escaped, the picket at 4 lost; the gunship at 4 and 5 and the frigate at 5,
pressing MANTLE about eight times, outlasted 6,000 ticks.

### 19.10 The pod

A **POD** is an area THING (12.10) of kind `TK_POD` (2): small, not the
area's one big item; the debris FIELD is still always spawned at a kill.
`rrsim.pod_born` puts it `POD_BACK` (120 hu, 60 m) behind the ship in the
first empty thing (else over the oldest), `trad` `POD_RAD` 4 (`TF_IN`
inside 64 hu), `tloot` a `run_loot` record holding what it carries (node,
item, count, `LF_POD`). It moves, ages and is fenced as a field is, and is
cleared by a jump; **its loot record outlives the area** (the dead drops
of Phase 5).

**Eject** (STN; **replaced 2026-12-07** by the owner's answer - "If they
eject multiple things in one area, just put them in the existing pod,
unless we can afford to draw multiple pods at once"): **ONE POD AN AREA,
holding several stacks.** E ejects the cursor's stack (one cell: "Yes,
this is probably fine"). A pod is a GROUP of loot records: a record's flags
are `LF_LIVE` 1, `LF_POD` 2, **`LF_HERE` 4** (the pod is in the area the ship
is in) and **bits 4-7 the group, 1..15**. An eject's stack joins the group of
the `LIVE | POD | HERE` records - the area's pod - or, with none, a NEW
group (the lowest no LIVE record has); it is written as a record of its own
(node, item, count, `LIVE | POD | HERE | group << 4`) in the first record that
is not LIVE, the cell empties, `RRSL_POD` = the group and `RRSL_PSTAT` hands
FLT the lighter block. A pod holds **`POD_STACKS` 4** stacks: a fifth eject
into it, or one with no record or no group free, is **REFUSED** and nothing
changes - the detail line says `THE POD IS FULL` or `NO LOOT RECORD FREE`.
`rrship.eject_request` is normative (`t_regulus_stn` exercises the refusal).
**What H6 owes**: FLT's tick takes `RRSL_POD` (a group) - the area's pod
thing made for that group if none stands (its `tloot` the group), nothing
new if it does (one pod an area, its stacks the group's records); HERE is
cleared on every record of the group as the ship leaves the area (the loot
records outlive it: the dead drops) and set again if a later wave puts the
pod back on a return; a pick-up takes the group's stacks that fit by
`hold_put`, record by record (a partial take leaves the rest in the pod).
H0's "one pod an eject, the largest stack kept, the rest lost" is gone.

**Pick-up** (SCR): while a pod's `TF_IN` is set, the ship under
`DOCK_SPEED` and out of contact, SCR puts its loot into the hold with
`hold_put` - when all of it fits: `RRSL_PICK` = the thing + 1, the record
freed, `RRSL_PSTAT`; else the NOTE `HOLD FULL` and the pod stays. **"Tow it
into the cargo hold"** (the owner): there is no towed-behind pod.

**Scan** (SCR): **S** with no POI selected and a pod inside 2 km shows the
pod's panel: `CARGO POD`, `4 ORE  8T`, from its loot record.

#### 19.10.1 As built (Wave H6, `RR_ABI` 73, `RR_SIMVER` 33)

The reference is `rrsim.pod_born`, `rrsim.kill_pod` and `frame_objects`
(the tick and FRAME) and `rrship.pod_take`, `here_sweep`, `pod_lines`,
`kill_cargo` and `rederive` (outside the tick); `tests/regulus/pod-wren-s3.rrc`
is `rrship.pod_flight`'s recording of an eject, a second eject into the
same pod and the pick-up.

- **The thing.** A pod is `TK_POD` with `tmodel` `MDL_POD` (4), trad
  `POD_RAD`. An EJECT's pod carries its GROUP in `tloot` (1..15); `EVT_POD`
  takes the group and `pod_born` makes nothing when a `TK_POD` of that
  group stands - one pod an area. A KILL's pod: a field born with
  `TF_CARGO` (12.10.2's roll) leaves a pod at the field's centre in the first
  EMPTY thing only (an eject's pod is never displaced; with none empty there
  is no pod), `tloot` `LOOT_KILL` (80h), the field's `tseed`, `tsrc`, `T` and
  `trange` - no draw. What it holds is `rrship.kill_cargo(tseed)`: an item of
  `KILL_ITEMS[tseed & 7]` (ORE, FOOD, MEDICINE, MACHINES, LUXURIES, SCRAP),
  `1 + ((tseed >> 3) & 3)` units - no loot record, and gone with the pod.
  Pods move, age, are fenced and are cleared by a jump as every thing is
  (12.10).
- **Drawn.** With no enemy object and no hull shown, FRAME publishes the
  first `TK_POD` inside `POD_DRAW` (8,000 hu, 4 km) as OBJECT 0: its `T`, its
  level by `trange` (`FL_LOD0`, `FL_LOD1`), the basis `W` (an area station's:
  a pod does not turn), the model `RRMDL_POD`. The pod is **R3D's own model
  4** (the prop `pod.rrm`, 559 bytes, compiled into every R3D build;
  `RRMDL_OWN` 5, the guest's index after it), so it never contends with a
  prop station for the one guest slot (11.6). SND's target lock ignores
  object 0 while no enemy is present (`RRSI_MODEL` 0FFh). While an enemy is
  alive object 0 is the enemy's and the pod is not drawn.
- **The link.** FLT's tick takes `RRSL_PICK` (a thing + 1: `thing_drop`,
  `EVT_PICK`) and then `RRSL_POD` (a group: `pod_born`, `EVT_POD`) at the end
  of a tick, before `RRSL_PSTAT`. `RRSL_PSTAT` 2 makes the block FIRST - the
  docking wave's `rd_derive` (`rrderive.inc`: the ship record and the hold's
  cargo) into `RRST_DSTAT` (`fl_derive`) - and then applies it as 1 does.
- **SCR, every SYSTEM frame of a run** (`rrpod.inc`), and only while the link
  holds no request FLT has not taken (`RRSL_POD`, `RRSL_PICK`, `RRSL_PSTAT`
  all 0): HERE follows the pod (`here_sweep`: a `LIVE | POD | HERE` record
  whose group has no `TK_POD` thing standing loses HERE - the area left, the
  pod fenced or lost; the record stays LIVE for the dead drops), then the
  PICK-UP: the first `TK_POD` with `TF_IN`, `|pspeed|` under `DOCK_SPEED`,
  out of contact - its stacks into the hold, ONE STACK AT A TIME and only
  WHOLE (`hold_put` into the usable cells: the class's mask less the
  breached), each taken record freed (four bytes 0); some taken:
  `RRSL_PSTAT` 2; all taken: `RRSL_PICK` and the note `CARGO TAKEN`; any
  left: `HOLD FULL` and the pod stays. One answer a pod a visit: a latch
  re-arms when the ship is inside no pod. The notes are NAV's refusals 11
  `CARGO TAKEN` and 12 `HOLD FULL` (`rrnav.RF_TEXT`; no tone).
- **S** with no POI selected: the nearest pod inside `POD_SCAN_HU` (4,000 hu,
  2 km) in the CONSOLE form - the TEXT part's built-in entry (`TK_POD`, 0)
  `CARGO POD` with its paragraph, its LIVE `CARGO` fields one a stack
  (`4 FOD  4T`: count, label, tonnes); S puts it away; it closes after the
  console form's time or when the pod is gone.
- **Saved.** A pod is a thing of the block and is not saved; its loot
  records are the RUN block's (`run_loot`, saved). No pod is put back on a
  return (Q7: Phase 5).
- **What it costs**: 19.10.2.

#### 19.10.2 What the pods cost (measured, MartyPC, 2026-12-07)

**The frame** (`rrbench.py scenes c` with `RRPOD=1`, the 5150's CGA, 61
frames a stage, mean / worst 10%): stage D (the station at dock scale,
swinging) against stage H (the same swing with a pod 150 m ahead,
`rrnavbench._pod_poke`): R3D's transform 40.3k -> 63.0k, its mesh 128.0k ->
226.5k, the whole frame's work 366k / 376k -> 501k / 508k cycles - **+134k
cycles a frame (28 ms at 4.77 MHz) with a pod 150 m ahead**, nearly all of
it the pod's faces filled at near range (the pod at the dock's own scale is
a large object); FLT's FRAME +1.2k (the pod's branch). Further off a pod is
a few pixels. Not measured: Hercules and VGA.

**Bytes** (against `dcd0031b5`): FLT +316 (`fl_plink`, `fl_podborn`,
`fl_derive`'s call of `rd_derive`, the kill's pod, FRAME's pod branch); SCR
+1,339 (`rrpod.inc` 1,202 of it: 275 of tables - item masses, stacks and
labels, the class masks, the kill pod's items - and 927 of code; the scan's
and the form's 137); R3D +561 in each of its four builds (the pod model
559 and its row); SND +8; NAV +34 (the three notes' text); the TEXT part
+77 (the CARGO POD entry, the CARGO label). STN 0. The disk: 185 -> 188 of
354 clusters on the 360KB (with the dock's).

#### 19.10.3 The kill's weapon drop (`RR_SIMVER` 36, ARMS A5)

The weapons plan's 3.3 and the owner's #2 of its section 10: a kill may
drop one of its weapons, and SCEPTRE is a rare late drop. A kill's pod now
carries the tier it died at - `tloot` is `LOOT_KILL | etier` (80h..87h; an
eject's groups are 1..15, so bit 7 still says "a kill") - beside its hull's
model in `tsrc`, and what it holds stays a pure function of the pod, worked
out outside the tick (`rrship.kill_drop`, SCR's `nv_kcargo`): with `d =
(tseed >> 5) & 31`,

- SCEPTRE when the tier is 5 or more and `d` is 31 (1 in 32);
- else ONE of the dead row's two weapons at its tier (`enemy_fit`, the mount
  `tseed` bit 10) when `d < 4 + ((tier + 1) >> 1)` - 1 in 8 at tier 0, 1 in 4
  at tier 7 (plan 3.3's proposal);
- else the cargo as before (`KILL_ITEMS`, 19.10).

A weapon is one item (`weapon_item`, `RL_IW0 + id`) in the hold, fitted at a
station's OUTFIT like any. These odds are on top of the field's cargo draw
(only a field that rolled cargo leaves a pod). SCR's tables are `rrloadt.inc`'s
`rl_kmodel` (a model's row, 38 bytes) and `rl_kdrop` (row x tier x mount,
176 bytes). `t_regulus_drop` runs the assembled `nv_kcargo` under unicorn
against `rrship.kill_cargo` for every hull row and tier, with a red arm
(`rl_kdrop` zeroed); `t_regulus_sim` checks the odds and `DROP_RULE`.

### 19.11 The text store by topic (amends 17.13; MODELS' size unchanged)

- The resident **TEXT** part (17.13) stays what flight needs: scans, hails,
  templates, read at the door into MODELS `[0, 6,144)`.
- Every other text is a **TOPIC** part - one package part a subject, the
  same entry form (`rrtext.py`), each at most 8,704 bytes: `TUTOR` (the
  tutorial's five pages), `STORY` (backgrounds, backstories), `SHIPS` (the
  classes' intents, the store's lines), `STATION` (menus, stubs, repair);
  later `FACTION`, `TAUNT`, `MISSION`.
- A topic is read **at a DOOR** into the **TOPIC WINDOW**, MODELS `[6,144,
  16,384)` - the console form's save-under's region - by the module
  manager: a mode row names a `topic` byte as it names its modules (19.13),
  and the spine reads nothing when `rr_topic` already holds it. The window
  and the save-under are exclusive by construction: the console form exists
  only in the flight rows, and only rows without it name a topic; opening
  the console form sets `rr_topic` to none. A topic that cannot be read is
  K5's prompt, as a module's.
- Costs: **0 bytes of MODELS**, about 120 bytes of the spine, one part read
  at a door whose topic changed.

#### 19.11.1 As built (Wave H3, `RR_ABI` 55)

**The parts.** `tools/rrtext.py` packs `apps/regulus/art/topics/<name>.txt`
into four parts after the cockpit composers (`RR_ROW_TOPIC` + id - 1):
**1 TUTOR** (the tutorial pages, kind `PAGE`: five, six since H7's
`STATIONS`; `{TALK}` is T), **2 STORY** (the
backstory conversation, kind `TALK`, id = background << 4 | step),
**3 SHIPS** (the NEW RUN pages' words, kinds `STORE`, `CLASS` by class,
`PILOT` by pilot, `PERKS`, `SEED`) and **4 STATION** (kinds `GREET`, `STUB`
by menu row). *Moved from the contract:* the background's (pilot's) card is
in SHIPS, not STORY - every word the NEW RUN pages draw is in the one topic
their row names, so the flow is one read; STORY holds only the conversation
at the station. The format is the docstring's: `'RRK', 1`, dw size, db
entries, db the id, db the NARROW and WIDE widths (each topic's file names
its two: the 40-cell box and Hercules' wider one), an index of (kind, id,
offset), then entries of pic, picid, title, sub, and paragraphs **wrapped
on the host**: the text once, then a line-length list for each width (a
line is the next n characters; the one space after it is the break). So a
guest page draws lines and never wraps; `rrtext.unpack_topic` is the
reference reader (the guest's walk) and `topic_page` an entry's lines.
**Key names** in a topic are `{NAME}`s out of `rrtext.keys()`: the held
keys read out of the spine's own `rr_keys` (a key moved there moves the
words), the typed ones out of `TYPED` until the keyboard rework.
**Measured sizes** (first draft): TUTOR 1,303 bytes (1,076 packed), STORY
702 (577), SHIPS 2,872 (2,107), STATION 550 (495); each under
`TOPIC_MAX` 8,704. On the disk: `REGULUS.O88` 164,460 -> 168,911 bytes
(+4,451 packed: the four parts on their paragraphs and the spine's +250),
**164 -> 168 of the 360KB disk's 354 clusters**.

**The rows' topic byte** (`rr_modetop`, a byte by `RRMO_*`; `RRTP_*` in
`rrabi.inc`): the low nibble a topic (0 none); **`RRTP_SOFT`** (40h) the
row reads it at a door only - inside the bracket it goes without, no
return door; **`RRTP_CLOB`** (80h) the row's frames may write the window
(SCR's save-under, `NVP_SAVE`), so setting it leaves the window holding
none. As built: TITLE `SHIPS | SOFT` (the first door, and every later
door, reads it; the NEW RUN pages of H5 have their words with no read of
their own unless a flight has used the window since), FLIGHT, SYSTEM,
JUMP, MAP, DOCK, PANEL and LANE `CLOB`, every other row 0. HOLD and
STATION name none yet: STN draws no topic text until H4/H7, and naming
STATION there would make the first HOLD after any scan a return door for
nothing.

**The spine** (`rr_tpset` at the end of every `rr_setmode`, `rr_tpld`): a
row naming a topic the window does not hold (`RRI_TOPIC`) reads it at a
door - the part with `op_into` into `OSAPI_SEG`'s `SEG_SUB` of MODELS at
`RRK_WIN` (6,144), room `RRK_ROOM` 10,240, after `rr_hush`; checked
`'RRK'`, 1, its id and its own size - and inside the bracket either goes
without (SOFT) or asks THE RETURN DOOR (counted in `RRI_CMISS`, `rr_redo`,
`rr_quit`), which reads it as a module's miss does. **A read that fails
fails nothing** (*moved from the contract*, which said K5): `RRI_TOPIC` 0,
the page goes without its words as the panels go without the TEXT part,
and `rr_tfail` keeps this door's bracket from coming back for the same
topic (no door loop with the disk out). `RRI_TREAD` counts the reads.
**What a miss costs** is a return door - 2.8-4.1 s measured (7.4) - not
the contract's 0.4 s: the window is shared, so a topic read inside the
bracket is a bracket left and entered again. The design keeps misses off
the common paths (SOFT rows; one topic per screen family); a cache of the
topics in RAM (about 5.4KB, the four unpacked) would make every topic a
copy instead, at the owner's word (REGULUS-SHIPS-PLAN 7, Q14).

Rows: `t_regulus_text` (the host reference, its red arms) and
`regulus-topic` (19.11.2's store and the window on the CGA 5150).

#### 19.11.2 The TOPIC STORE (Wave H5's first step, `RR_ABI` 56)

*Supersedes 19.11.1's misses* - the manager's decision of 2026-12-07,
PROVISIONAL until the owner answers REGULUS-SHIPS-PLAN Q14: **the topics
are held in RAM**, so a topic change inside the game is a memory copy,
never a return door. The store is the part table's LAST row, an `OP_ZERO`
scratch row of `RR_TOPICS_KB`, DERIVED by `tools/rrbudget.py` from
`rrtext.py`'s `RRK_STORE` (every topic part on its paragraph, at
`RRK_T<id>_OFF`; no fixed cap) and counted in the launch claim; rrbudget
WARNS (a `WATCH` line) when the topics pass **12KB**, so the choice is
revisited before mission and story text grows it. Its segment is
`rr_tsseg` (a word of `rr_rlist`, so a real-mode bracket reaches it at
its paragraph; `RRI_TSSEG` for a host).

- **Filled at a door** (`rr_tsfill`, after `rr_artld`): every topic the
  store lacks (`RRI_TOK`, a bit a topic) is read through the window by
  `rr_tpld` and copied in - the first door reads all four (+4 reads), a
  later door none. The door read stays the way the words get there.
- **A mode set** (`rr_tpset`) or `RRSV_TOPIC` wanting a topic the window
  does not hold copies it out of the store (`rr_tpcopy`, `rep movsw`,
  `RRI_TCOPY` counted) - inside any bracket, on any kernel. Only a topic
  the store could not read (the disk out at the door) is still a miss:
  a SOFT row goes without, any other row asks the return door once
  (`rr_tfail`).
- **HOLD and STATION name STATION now** (a 550-byte copy at the open).
- Measured: `RR_TOPICS_KB` 5 (4,336 bytes), the launch claim 263 -> 268KB
  and with the spine 285 of the 454 ceiling (headroom 169KB);
  `regulus-topic` holds the store byte for byte at the first door (four
  reads, `RRI_TOK` 0Fh), the window none after a FLIGHT, SHIPS by a copy
  on the title inside the bracket (no read, no miss, no door), and no read
  at a later door.

**`RRSV_TOPIC`** (25, `RR_ABI` 56): AL = a topic - CF=0 the window holds
it (a copy out of the store first if need be); CF=1 not, and with DL a
non-zero LANDING byte inside the bracket the return door is asked (it
reads the topic, `rr_twant`) and DL kept for the caller; AL = 0 returns the
landing kept and clears it. SHL's NEW RUN pages use it (15.10).

### 19.12 Keys (amends 17.5)

| key | where | does | conflict, and its answer |
|---|---|---|---|
| 1-9 | the front screen | select a slot | the title takes no digits today; 0-9 and A-F stay the seed page's (debug) and SETUP's `SYS` row's, other pages |
| D | the front screen | delete the slot, after Y | a hex digit on the seed page in debug mode, another page |
| Y | a confirmation (delete, abandon, eject) | confirms; any other key cancels | the confirmation is modal; the title's C and N hotkeys are RETIRED |
| Up, Down, Enter | the front screen | the two choices, "as on the options screen" | Enter was SETUP; it now takes the choice |
| Left, Right | the front screen, a live slot | CONTINUE / ABANDON RUN | - |
| P | `FLIGHT`, `SYSTEM`, `JUMP`, `LANE` | routing BAL -> SHD -> WPN (typed; `EVT_ROUTE`) | in no `rr_keys` entry, no typed key anywhere |
| I | `SYSTEM`, a run, out of contact | the inventory | free; in contact or a Skirmish it says why not |
| H | `SYSTEM` in a run, out of contact (in contact too in debug mode); the hold; the station | the tutorial pages (19.13.1); outside a run `HELP IN A RUN ONLY` (`RF_NOHELP` 14) | free |
| T | the station's menu | the pilot's backstory talk again (19.13.1) | free |
| arrows, Enter, E, Y | `HOLD` | cursor, mark, eject, confirm | E is ROLL and Enter bit 14 (held), but `HOLD` ticks nothing (17.5's rule); a screen entered by a held key does not leave by its repeat |
| Tab | `HOLD`, `STATION` | the next tab (19.14) | Tab is NAV's in flight; these rows tick nothing |
| I, Esc | `HOLD` | back | - |
| Up, Down, Enter, Esc | `STATION` | the menu; Esc = LAUNCH | - |
| F10 | `HOLD`, `STATION` | save on the way out (`RRSL_SAVE`, 18.22) | - |
| S | `SYSTEM`, a pod near and no POI selected | the pod's scan (19.10) | S is the scan already |
| Shift+F10 | everywhere | the debugger; turns debug mode on for the session | as today |

Flight's held letters stay Q, E, A, Z, X, F; the typed ones N, J, M, S, C,
G, and now P, I, H - all listed for the keyboard rework.

### 19.13 Modes, the slot M4, the link (amends 2, 15.1, 17.21)

| row | `RRMO_*` | TICK | FRAME | flags | song | topic |
|---|---|---|---|---|---|---|
| 11 | `HOLD` | - | `M4.FRAME` | `SPKMUS`, `KEYS`, `KEYM4`, `CKPT` | `system`, not restarted | `STATION` |
| 12 | `STATION` | - | `M4.FRAME` | `SPKMUS`, `KEYS`, `KEYM4`, `CKPT` | `station` | `STATION` |
| 13 | `PAGES` | - | `M4.FRAME` | `SPKMUS`, `KEYS`, `KEYM4`, `CKPT` | as entered | `TUTOR` or `STORY` |

- These rows **pause** as a dialog does (the owner): no TICK and no world
  drawn; `CKPT` keeps the cockpit as it was, and the screens draw INSIDE
  the viewscreen only.
- **Slot M4** (number 9, appended so no slot's number moves) holds **STN**
  (`RRM_STN` 10, reserved since Phase 4), class `RRMC_KEEP` (resident in
  M4, which the cockpit composer shares, since `RR_ABI` 70: 7.4), named only by
  rows 11-13: a Skirmish, and a run that never presses I, loads nothing
  more. `RRMF_KEYM4` (32) makes M4 the key queue's owner.
- **The link** (`RRSL`) gains `RRSL_ROUTE` (14), `RRSL_PSTAT` (15, the block
  in `RRST_DSTAT`), `RRSL_LAUNCH` (16), `RRSL_HOLD` (17: what STN opens -
  1 HOLD, 2 STATION, 3 TUTOR, 4 STORY), `RRSL_POD` (18), `RRSL_PICK` (19):
  `RRSL_SIZE` 14 -> 20 (`RR_ABI`, H2 and H4). *Then `RRSL_SVC` (20, `RR_ABI`
  44, `RRSL_SIZE` 21): the services the station STN opens on does NOT
  offer, a bit each - `RRSS_REPAIR` 1, `RRSS_REARM` 2, `RRSS_REFUEL` 4; 0
  is every one, today's. The owner: repair, rearm and refuel are a
  STATION's only, never flight's, and stations will offer varying sets; a
  station record of a later wave writes it, STN greys the entry with the
  fact (`NO REPAIRS HERE`) and its Enter does nothing (19.14.1).* *Then
  (`RR_ABI` 62, 19.18) the STATION RECORD is STN's own, made from the
  system record and **`RRSL_STN`** (21: the station's POI + 1); `RRSL_SVC`
  is ORed into it and gains `RRSS_JFUEL` 8, `RRSS_OUTFIT` 16, `RRSS_MARKET`
  32; **`RRSL_REFIT`** (22) says the ship record is ahead of FLT's block
  (19.18.6); `RRSL_SIZE` 23.* *As built (H2):* all six
  offsets defined and `RRSL_SIZE` 20 at `RR_ABI` **38** (37 had gone to
  `RRO_FACET`); FLT reads 14 and 15, 16-19 are reserved for H4, H6, H7.
  The cockpit's routing field reads **`RRSX_ROUTE`** (18; `RRSX_SIZE` 20,
  `RRSA` at 594): `TS_ROUTE` (`rrpanel.py`), three cells `BAL`/`SHD`/`WPN` -
  on 320x200 beside the frame rate under the energy gauge, on Hercules
  under the energy gauge with a `PWR` label; both in the left block the
  console form covered (`RP_NBLOCK` 7) until the cockpit's part 2 (17.12.2:
  the compact scan takes the right block alone, and PWR stays live). It is a round-robin instrument
  (13.3): measured 1-10 frames to redraw on CGA, 1-55 on VGA, 25-81 card
  frames on Hercules after a press; the NOTE (`POWER TO SHIELDS`, ...)
  says it at once.

*As built (H4's first half, `RR_ABI` **39**, 2026-12-07):* slot M4 (`RRS_M4`
9, `RR_NSLOT` 10: the carve's row 9, every shared segment's row one on, the
debug block's `RRDB_*` from `RRDB_SLOTID` renumbered, `RRDB_SIZE` 84) holds
**STN** (`apps/regulus/rrstn.asm`), `RRMC_KEEP`. Rows **11 `HOLD`** and **12
`STATION`** are built (13 `PAGES` is H7's): both `rr_mhold`, the flight's
modules and STN, one FRAME stage (`M4.FRAME`), flags `SPKMUS | KEYS |
KEYM4 | CKPT`. **The cheap close** (2026-12-07, the owner's go-ahead):
leaving sets NO video mode. STN sets the link's **`RRSLH_VIEW`** (bit 7 of
`RRSL_HOLD`) as it closes; R3D's `r3_draw` takes it from the NEXT PACKET
OF ANY KIND (the door is before the packet's kind is read): `r3_setgeom1`,
the geometry afresh (the sub-window kept), a paged card's two views black
and drawn whole (`r3_pclear`), the packet drawn even if it was drawn
before, and the bit cleared. *(Until 2026-12-07's fix the door was
`r3_nvdoor`, the NAVX packets' only: a flight whose packet carried no NAV
extension - a run's, docked or undocked with no enemy, no large station and
no planet - left the bit set and both pages as STN left them, so on VGA and
a lone Hercules the inventory, the station screen or the tutorial stayed in
the view and came back with every flip; CGA hid it because STN blacks a
one-page card's view itself. `regulus-arrival` and `regulus-hold` now
compare the view on EVERY page after each close, 19.14.3.)* On a card of
one page (CGA; Hercules beside a colour card) R3D composes and copies only
what it draws, so STN puts the view black first (`st_vclear`, a REP STOSW a
row). STN saves the cockpit's foot strip (SCR's message slot) at the open
and puts it back at the close, both pages (`st_fxfer`); `RRSL_HOLD`'s low
bits (SCR's I, a dock, a test) mean "a screen afresh". Measured, `st_close`
to the end of the first whole SYSTEM frame: **CGA 472 -> 213 ms, Hercules
1,030 -> 316, VGA 846 -> 215** (WREN; ATLAS alike); `regulusmods` holds
R3D's resident image byte for byte across the doors. SND plays
`system` in HOLD and `station` in STATION; SHL and DBG name both rows.
**The key queue has a third place**: `rr_kc` is three counts (M1, M3, M4),
the owner by `RRMF_KEYM3` / `RRMF_KEYM4`, every other place moved down by
what the owner took, and a mode change makes all three the largest.
**The link**: STN writes `RRSL_POD` (an eject's request), SCR's I writes
`RRSL_HOLD` 1, and STN hands FLT the LOAD through H2's door - the derived
block at `RRST_DSTAT` and `RRSL_PSTAT` 1 after every eject and sale
(`rrship.derive(class, stock, cargo)`: the class's stock block, its
`speed_max`, `rev_max` and `turn_rate` loaded; a fitted part's other
effects are the join's `rrderive.inc`). **I** is SCR's (`rrscri.inc`, one
line in `nv_ksys`): in a run and out of contact mode HOLD; in contact `NOT
IN CONTACT`, outside a run `NO HOLD` (NAV's refusals `RF_CONTACT` 10,
`RF_NOHOLD` 9, `rrnav.py`; no tone: past `RRCUE_N`).

**H4's staging of the RUN block v3** (`rrabi.inc`, until Wave H1): the v2
block has no v3 ship record, credits or hold, so STN reads those at their
v3 offsets (`RRR3_*`, `RRS3_*`) from **`RRST_RUN3`** = `RRST_DSTAT` + 46, a
228-byte image of the v3 saved part that a test pokes (zero at launch: I in
a run's flight today opens on a WREN with an empty hold and no credits);
the head (seed, node, kills, jumps) it reads at `RRST_RUN`. ARMOUR and the
routing it reads from FLT's LIVE block (`FS_pstat`'s armour, `FS_proute`),
the class's name from rrsim's generated `FS_PNAMES` (SHL's `sh_pnames`'
table). **The join** (H1): `RRST_RUN3` becomes `RRST_RUN` and the `RRR3_*`
the `RRRN_*` of the same values - no STN code changes.

#### 19.13.1 THE ARRIVAL'S PAGES: the tutorial and the backstory talk (as built, Wave H7's screen half, `RR_ABI` 76)

*Amends the row 13 `PAGES` of the table above, which is not built:* the
pages are a **third screen of STN's two rows** (`st_scr` 2, `ST_PAGES`;
`apps/regulus/rrstnpg.inc`) - HOLD from the flight and the hold, STATION
at the station - so they pause as those rows do and cost the spine
nothing (no mode row, no song change, no door). **Where they live, by
bytes**: STN already holds the view's text-run path (19.14.3), the foot
strip's save and the cheap close, and SHL's slot M1 had 34 bytes idle
beside R3D's base; STN +2,125 bytes of image (25,820 -> 27,945) and +55 of
bss, slot M4 32 -> 34KB (rrbudget, derived), the package 188 -> 189 of the
360KB disk's 354 clusters with the sixth tutorial page; SCR +84, SHL +14.
A module of their own would have duplicated that path.

**The two kinds** (`st_pgk`): the TUTORIAL - the TUTOR topic's `PAGE`
entries, six now (H-S24's five and `STATIONS`), and the BACKSTORY TALK -
the STORY topic's `TALK` entries of the run's pilot (`run_bg` << 4 | step).
The words come out of the topic store through `RRSV_TOPIC` (19.11.2: a
copy into the window, never a door), wrapped on the host.

**A page** fills the whole view, a text row each 8 pixel rows (16 on the
320-wide cards, 26 on Hercules: the detail line's row + 1; 32 and 56
cells): row 0 a blank and the entry's title (`AT_LAB`), row 1 blank, then
the paragraphs' lines at the indent (1 cell, Hercules 2) in the topic's
narrow or wide form, a blank row between paragraphs, after the last a blank
and `> ` with the first option's label (`AT_TTL`). The talk's rows 2 ..
2 + the box's rows are THE BAND - the speaker's box (4 x 4 cells; Hercules
8 x 6) at the player's side (left) for an entry whose pic is a portrait,
else at the right - and one blank row under it. The keys are the cockpit's
foot strip's (`ENTER:NEXT ESC:BACK`, the last page `ENTER:DONE ESC:BACK`,
the talk `ENTER:ON  ESC:SKIP`). `tools/rrship.py`'s **`page_rows`** is the
model, row for row (NORMATIVE).

**Drawn once, then what changed** (15.8's rule): an opening puts every row
whole, blanks as paper (`st_tput` with no cache, a run per row), so each
pixel of the view is written once; a page step puts each row over the
cells it held or holds now, the larger (`st_plen`, a byte a row: its length
on the card). The band is drawn when the speaker's side changes: paper
round the box (two runs a row), the box black round its contents in four
spans (`st_pring`) and then the contents once - **a portrait** is the
ART's (13.5) own-side asset for this card, its base and frame 0's eyes and
mouth put in the card's own format (`st_fbl`, plane by plane on mode 0Dh;
centred on a byte), **the dockmaster** (no art yet) a 1-pixel frame and a
`?` cell, which takes art later as a portrait entry (`pic face`).

**Keys**: Enter the next page (past the last: done), Right and Left page,
Esc done (the talk: SKIP), H done (the tutorial). **Done** goes back where
the pages were opened: the flight (`st_close`, as I's close), the hold, or
the station screen (`st_open`: drawn afresh).

**The arrival** (H-S24, H-S25): a STATION screen opening in a run reads the
RUN block's **`run_intro`** (`st_intro`): 1 opens the TUTORIAL first, 2 the
TALK, 0 the screen. Done with the tutorial writes 2 and opens the talk;
done with the talk writes 0 and opens the station screen - saved with the
run at LEAVE, so the talk is once a run and the tutorial once a slot (NEW
RUN writes 1 only while META's `RRMF_TUTOR` is clear, 19.7.1, and sets it).
**What the docked start must call: nothing.** NEW RUN's docked start (the
mode STATION with `RRSL_HOLD` 2, `RR_ABI` 72) is the entry point: STN's
`st_oprep` (the run, the record, `st_dock`) runs first, then `st_intro`
decides; a CONTINUE that resumes docked with `run_intro` still owed shows
what is owed. **Elsewhere**: T on the station's menu opens the talk and H
the tutorial (back to the station); H in the hold the tutorial (back to the
hold); **H in SYSTEM** (SCR's `nv_khelp`, `rrscri.inc`): in a run and out
of contact (in contact `NOT IN CONTACT`, but anywhere in debug mode),
STATE's **`RRST_PGREQ`** 1 and mode HOLD - in STATE, not the link, because
a mode whose module is not in its slot is a door and the link did not
outlive one (SCR's INIT cleared it; since `RR_ABI` 78 it keeps it under
`RRDF_RESUME`, 7.4, and the request stays in STATE all the same); outside a run `HELP IN A RUN ONLY` (`RF_NOHELP` 14): a Skirmish's STN
would be loaded at a door, and the cockpit is lost under a HOLD entered
that way (the composer shares M4: 7.4) - the same is true of the mailbox's
HOLD in a Skirmish, which no key reaches.

**STN's page on the glass** is chosen once an opening (`st_gkeep`): the
pages and the screen they go back to are drawn on one page of a two-page
card - choosing again at each `st_geo` put a lone Hercules' talk on the
page not shown.

**Measured** (`regulus-arrival`, MartyPC, a NEW RUN's first station, WREN;
breakpoints round `st_key` and round `st_pgo` in `st_frame`): a PAGE STEP
(Enter, the tutorial's page 0 to 1) **141.7 ms CGA, 114.4 Hercules, 110.5
VGA** (676,384 / 545,818 / 527,344 cycles); **H in flight to the tutorial
drawn 203.5 / 362.6 / 181.3 ms** (971,444 / 1,730,523 / 865,361), against
the inventory's open of 375 / 514 / 368 ms (19.14.3). The way back to the
flight is I's close (`st_close`, 213 / 316 / 215 ms: 19.13); back to the
station is the station's open.

Rows: `regulus-arrival` (new); `regulusgen.intro_past` steps a NEW RUN's
rows past the arrival's pages (`undock`, `regulus-dock`).

### 19.14 The view screens: inventory, station, tabs

**Geometry** (the owner chose layout A inside the viewscreen: "it lets us
redraw less to get in/out of the screen"): the viewscreen is 256 x 128 on
CGA, EGA and VGA and 448 x 208 on Hercules (`rrpanel.ADAPTERS`). Its row 0
is the title or the TAB strip (`HOLD  SHIP  PARTS`, Tab cycles; the class
and `HOLD 5/6` beside); the right three quarters hold the outline and the
cells (the grid area, 19.4); the left quarter is **the ship status panel**
(8 cells wide on the 320-pixel screens, 14 on Hercules); the last row of
the view is the detail line (the cursor cell's name, mass, value; `TO
<node>` for mission cargo); the keys go in the cockpit's foot strip.

**The ship status panel** (in flight) shows what the cockpit's own gauges
do not - its rows as built are 19.14.1's (the name plate, the role, ARM,
PWR, HULL, FIX, DRV, SPD, TRN, GUN, ALT, FLR; the credits and the cargo are
the cockpit strip's, the run line SHIP's detail line). Hull, shields,
energy and speed are the cockpit's. **Docked** the same quarter is the
STATION MENU, 19.18.3's (`BUY`, `SELL`, `REPAIR`, `REARM`, `REFUEL`,
`OUTFIT`, `MISSIONS`, `LEAVE`, then CR, NEW, HULL and the tanks). *(The
first plan's menu - HOLD, REPAIR, PARTS, MARKET, MISSIONS, PILOT, LAUNCH -
was replaced by the approved concept's.)*

**The OUTLINES are per adapter form, in pixels** (REGULUS-SHIPS-ART 3: a
single 2:1 lattice stretched a hull 35% on CGA and 55% on Hercules). For
each class and each of the two forms (320 x 200: CGA, EGA, VGA; 720 x
348: Hercules): db gx, gy (the grid's origin in the area), db pw, ph (the
cell pitch), db npoly, then each polygon db npts and npts x (db x, db y)
in the grid area's pixels - x halved on Hercules (its area is 320 wide).
At most 48 points a class a form; the six classes use 10-13 segments, so
about 60 bytes a class a form, **about 720 bytes in all**, generated by
`tools/rrshipart.py outline` into STN's image (never committed): read with
STN, not resident.

**Costs** (predicted, REGULUS-SHIPS-PLAN 5): opening the inventory about
0.2 s CGA, 0.25 VGA, 0.4 Hercules (budgets 0.3 / 0.3 / 0.5 s); a cursor
move two cells and the detail line, about 32 ms, no flash; closing it is
the next frame's view.

**As built (H4's first half, 2026-12-07; `rrstn.asm`, `rrship.py`'s
`inv_*`/`stn_*`, NORMATIVE for the words).** The layout, view pixels, 'lo'
(320 x 200) / Hercules: the title row 0 (32 / 56 cells: ` HOLD  SHIP
PARTS` or ` STATION` left, `<CLASS> n/m` right - the cells holding
something of the usable ones); the panel cells 0-7 / 0-13, text rows 1-15
/ 1-25; the right part x 64 / 112, 192 / 336 wide, rows 8-119 / 8-199, the
grid area 185 x 104 at (68, 12) / 320 x 160 at (120, 24); the detail line
at row 120 / 200 from x 64 / 112, 24 / 42 cells, a cell in; the keys in
SCR's message slot (20 cells). **The panel in flight** (`inv_panel`): a
label left in the label ink, the value right-aligned - the rows are
19.14.1's (the first build's `CGO`, `CREDITS`, `RUN`, `JUMPS` and `KILLS`
rows are gone: the cockpit's strip and SHIP's detail line carry them), GUN
and ALT the weapons' own words since 19.18.5. **The station's menu, its
greying (a checker of the text on CGA and Hercules, grey on mode 0Dh, the
fact on the detail line), its services and prices are 19.18** (`stn_panel`,
`stn_entry`): the first build's seven entries with BUY, REARM, OUTFIT and
MISSIONS greyed "YET" and its `BREACH` row are replaced there. **A
cell** is its item's 3-letter label over its count (the mission ink for
mission cargo), `-` empty, a breach a checker hatch with `DMG`; the cursor's
cell inverted on the hot paper. No icons: no icon font exists yet. **The
tabs** (Tab): HOLD the grid; SHIP the fitted ship's numbers
(`ship_page`); PARTS the six part slots read-only (`parts_page`). **E**
asks `EJECT n LBL? Y/N`, a second question for mission cargo (`CANCELS ITS
MISSION! Y/N`) or the pilot's effects; Y puts the stack in the area's pod
(19.10: one pod an area, 4 stacks, a group of loot records; `RRSL_POD` the
group; refused when it is full) and empties the cell (`eject_request`; the
pod in the world is H6's). I or
Esc close; in the station Enter takes the entry, Esc leaves (SELL: Esc back
to the menu).

**The drawing** is STN's own: neither SHL's row putter (`rrshlpg.inc`,
15.8, which reads SHL's layout and bss) nor SCR's (`nv_put`, which reads
NAV's layouts and flow) assembles outside its module. It takes their idea:
a text row is a CACHE of what the card shows and a redraw puts only the
cells that changed, as runs of one attribute (`st_tput`); one put
(`st_blit`) is opaque, every pixel of its rectangle once, from a 1-bit
source at any pixel x, the format's row routine chosen once (1bpp: AND/XOR;
CGA: a nibble's mask by table, AND/XOR; mode 0Dh: SET/RESET through two
disjoint bit masks, the paper's and the ink's, all four planes a write).
The grid area is put a ROW at a time as RUNS straight from intervals
(`st_hrow`: the hull's pattern - 25% dots on Hercules, a checker on CGA,
flat navy on mode 0Dh - on black, the cells' rectangles left unwritten; a
lattice band's runs made once, `st_band`; the row's hull intervals merged
and split into them; each run's end columns read, modified and written by
mask, the columns between stored whole - `st_put`); the hull's polygons
are walked as EDGES by addition (`st_edges`); the frames' lines (in the
rows on CGA and Hercules, where their ink is the hull's) and the cells'
interiors are puts of their own. Everything is drawn
on page 0 and the DIRTY RECTANGLE copied to page 1 (a cursor move copies
its two cells and its line). **At the join** STN adopts nothing of SHL's
code (it is not shared); a shared row-table putter would replace `st_tput`
and `st_run1`, and the page bookkeeping (`st_copyall`) stays.

**The outlines as built**: `rrship.py stn` writes `rrstn.inc` from
`rrshipart.py`'s layouts (`stn_layout`: its own `prove_mask`, `pixel_outline`
and `grid`, the class's mask, x and gx halved on Hercules) - **586 bytes**
for the eight classes' two forms; with them the item table, the parts, a
record a class and its stock stat block (368 bytes): 1,645 bytes of data in
STN's image, read with it, never resident.

**Costs as measured** (MartyPC, 4.77 MHz guest cycles, `tests/regulushold.py`,
WREN 6 cells / ATLAS 28; the open is `st_open`, a cursor move `st_key` on
an arrow, the close `st_close` to the end of the first whole SYSTEM frame,
sound service included). First build -> after the speed pass of
2026-12-07 -> with the hull's rows as runs (the same day, `meas` of the
same scenario; the station open was not re-taken):

| | CGA | Hercules | VGA |
|---|---|---|---|
| inventory open, WREN | 764 -> 671 -> **628** ms | 1,312 -> 1,268 -> **1,087** | 865 -> 871 -> **723** |
| inventory open, ATLAS | 1,148 -> 944 -> **942** | 1,686 -> 1,534 -> **1,475** | 1,173 -> 1,179 -> **1,079** |
| station open, WREN / ATLAS | 746 / 1,128 -> **648 / 918** | 1,296 / 1,671 -> **1,254 / 1,516** | 843 / 1,149 -> **846 / 1,156** |
| a cursor move, WREN / ATLAS | 48 / 33 -> **43 / 28** | 89 / 39 -> 89 / 39 | 67 / 34 -> 71 / 34 |
| the close, WREN | 472 -> **208** | 1,030 -> **310** | 846 -> **214** |

The speed pass: CGA's source byte to its two card bytes through a word table
(`st_e16`); on CGA and Hercules the frames' lines and columns in the hull's
rows (their ink is the hull's there), no put of their own; a run of spaces
a solid put; then the hull's rows as RUNS (`st_band`, `st_hrow`, `st_put`:
no bit buffers, no row template, no pending rows - 19 bytes more image than
the bit-buffer rows it replaced, 158 fewer of bss). **One put a lattice row**
for the cells was not taken: a row's cells carry up to five inks (an item,
mission cargo, the cursor's, a breach's, an empty cell's), and a 1-bit put
is two colours.

**What each part of an open costs** (an ablation, 2026-12-07, before the
runs: each part's drawing skipped, the rest kept; ms, WREN / ATLAS):

| part | CGA | Hercules | VGA |
|---|---|---|---|
| the hull's rows (edges, bands, puts) | 358 / 428 | 667 / 702 | 454 / 536 |
| the text rows | 192 / 192 | 378 / 376 | 253 / 254 |
| the cells | 80 / 280 | 126 / 350 | 97 / 322 |
| nothing drawn | 37 - 46 | 37 - 46 | 37 - 46 |

**Byte-aligned cells were measured, not taken** (the owner's question,
2026-12-07). WREN's hold IS the aligned layout already - a 32-pixel pitch
whose frames start on a byte on all three adapters (64 on Hercules) - and
its cells cost 13 / 21 / 16 ms each against ATLAS's unaligned 25-pixel
ones at 10 / 12.5 / 11.5: a cell's cost follows its pixels, not its
alignment. An aligned ATLAS (five columns at 32: 5 x 4 = 20 cells, or
5 x 5 = 25 at a 20-pixel row pitch, which needs a fifth lattice row) saves
at most what its fewer cells cost, about 40 - 110 ms of an ATLAS open,
under a tenth; and it cuts ATLAS's lead over a PANNIER'd MAGPIE (16) and
PILGRIM (16, or 15) from 1.75x to 1.25x (20) or 1.56x (25). The holds stay
as they are. **The text straight from tables** was bounded the same way: a
free canvas (no glyph composed at all) saves 35 / 83 / 39 ms of a WREN
open, so it was not built.

A cursor move draws with ZERO transient pixels (MartyPC's flicker,
settled) on all three. **The opens are still two to four times the budgets**
(0.3 / 0.5 / 0.3 s); the cursor moves are inside "tens of milliseconds".
Nothing left in STN's drawing is large enough alone to close that: the
hull's rows (the edge walk and the runs, every row recomputed at every
open) and the text are each a third, the cells the rest. What would: the
hold drawn once and KEPT (a page of its own, which a card with one page
has not got), or a cheaper picture (the outline's edges only, no fill).

**The panel's rows** (the owner, 2026-12-07: credits and the cargo load are
in the cockpit's top strip always, since the cockpit wave): the panel does
not repeat them. Where CGO, CREDITS and the bank were, three rows show what
nothing else does: `HULL` (the hull's points), `FIX` (the full repair's
price) and `DRV` (the drive's escape, seconds) - `rrship.inv_panel`. (An
assembly-time switch kept the totals until the strip existed; it is gone.)
**ARM is the fitted ship's armour** (`rrship.fit_view`, STN's `st_fit`), the
SHIP tab's ARMOUR figure exactly: FLT's live block lags a fit until its next
tick, and a panel that read it said ARM 10% on an ATLAS whose SHIP tab said
35% - `t_regulus_stn` now reads both off the guest, with the live block
poked apart from the fitted ship, and holds them equal. The routing is the
live block's (one of three fixed states, as the cockpit's own field shows
it). **The foot strip's key line** is `rrship.foot`: `E:EJECT TAB I:CLOSE`
on the HOLD tab only, `TAB I:CLOSE` on SHIP and PARTS (nothing to eject
there), the station's own two lines in the station.

#### 19.14.1 The tabs as built (the owner's "recommended set", 2026-12-07)

**The frame** (all three tabs and the station): a 1-pixel GUTTER rule in
the column between the panel and the right part (view x 66, 114 on
Hercules), a rule over the detail line (its row 7, from the gutter to the
right edge) and the tab strip's rule (the title's row 7, the front tab a
block in the title's ink sitting on it), all put once by `st_rules` at the
open and never again. **No pixel is written twice for them**: the rows that
carry a rule put their glyphs' rows 0-6 only (`st_th` 7: the title, a
page's last row, PARTS' last slot), the grid's spans and runs start three
columns right of the panel (`st_band`'s first run is not the row's) and
end a row above the detail line, and a page clears only the five columns
between the gutter and its text. The body's text starts a cell in: a page
is `rrship.body_w` cells (23 on the 320-pixel screens, 41 on Hercules).

**ONE panel** for HOLD, SHIP and PARTS - a Tab never redraws it
(`rrship.inv_panel`): the NAME PLATE (the class, inverted), the role, ARM
(the fitted ship's), PWR (the live routing's letter inverted), HULL, FIX,
DRV, SPD and TRN (warning ink when the cargo costs), GUN, ALT (with a
missile's rounds) and FLR. The credits and the cargo are the cockpit
strip's; RUN, JUMPS and KILLS are SHIP's detail line. **The cargo load is
back on the HOLD tab** (the strip's CGO is expected to become fuel): the
title's right reads `used/usable nT` on HOLD and at a station.

**SHIP (design B, the schematic)**: GUN and ALT rows (the part, or STOCK;
the mount's kind at the right, a missile's rounds); the class's outline at
HALF size as LINES only (`st_outl`: the HOLD's polygons through the same
edge walk, each row's bits a hull pixel with a 4-neighbour outside the
hull, put a canvas of rows at a time - every pixel once); SHD and NRG as
bars (the value's ink filled, the hull's ink empty; `rrship.ship_bars`);
PLANT, the routing and DRV; ARMOUR and FLR; the detail line `RUN n J n K
n`. No call-outs with leaders yet: the mounts' rows are text above the
picture, and utility slots, upgrades and the fuels add rows there and
under the bars when their waves land (nothing is invented today).

**PARTS (design A, the list and its pane)**: *(since 19.18.5 the rows are
the SLOTS - GUN, ALT, the utility slots, SHIELD, PLANT, DRIVE, ARMOUR - by
name, with their upgrades, and the pane is `slot_pane`'s; as first built:)*
a row a part slot (GUN, ALT, PLANT, DRIVE, ARMOUR, SHIELD - `ST_PSLOTS`;
utilities will be rows of their own), the cursor's label inverted (Up/Down; the foot `ARROWS TAB
I:CLOSE`); a hairline under the slots; the PANE for the cursor's slot -
the part (or STOCK, a mount's kind at the right), then MASS and each of
PLANT, ARMOUR, SHIELD, DRIVE it changes, or `NO PART FITTED`. The detail
line says `FITTED AT A STATION`. A page's rows go through a CACHE
(`st_cpg`), so a cursor move puts only the cells that change.

**The station's services** are the station's (19.13 `RRSL_SVC`, 19.18's
station record): every entry greys with its fact where the station lacks
it, and its Enter does nothing; repair, rearm and refuel are never offered
in flight.

**The foot strip IS the cockpit's message slot**: its place is
`rrship.msg_slot` - rrpanel's `TS_MSG` text, every adapter of the form and
every ship's cockpit asserted equal - emitted into `rrstn.inc`
(`STN_MSGX0/Y0`, `X1/Y1`); STN has no constant of its own for it. (The
cockpit wave moved the slot a row up on the 320-pixel screens: STN's own
constant left the cockpit's top pixel row showing under the keys.)
`t_regulus_stn` holds STN's layout tables to `msg_slot`. NAV's and SCR's
message slot (`LY_MX`, `LY_MY` in `rrnavp.inc`'s layouts) had the same
fault - a constant of its own, row 143 on 320x200 against the cockpit's 142
- and is now `NV_MSGX_LO` / `NV_MSGY_LO` (`_HERC`), emitted into `rrnav.inc`
by `rrnav.py emit` from the same `msg_slot`, which asserts it on an 8-pixel
byte.

**The page STN draws is the one ON THE GLASS**, every open, on every
adapter: an open or a Tab costs more than a quarter second everywhere
(below), so its progress is better seen than hidden. With two pages
(Hercules, mode 0Dh) STN asks `RRSV_LATCH`, reads the flight's HIDDEN page
(`RRD_HSEG`) and draws on the other, copying to the hidden one at the end
(`st_copyall`; *no copy since 19.14.3*); CGA has one page. Until now it always drew page 0, which
the flight's flip parity left shown one open in two (Hercules: the owner's
report; mode 0Dh: never shown). `regulushold` opens and closes four times
at once, the class alternating, and holds the glass's panel a frame after
`st_right`'s entry to the open's own.

**Costs as measured** (MartyPC, ms, the same scenario before -> after
this wave, WREN / ATLAS; "before" is the build at `8c632b61b`):

| | CGA | Hercules | VGA |
|---|---|---|---|
| open | 633 / 946 -> 662 / 978 | 1,089 / 1,479 -> 1,131 / 1,521 | 726 / 1,084 -> 756 / 1,118 |
| a HOLD cursor move | 44 / 28 -> 44 / 29 | 89 / 39 -> 89 / 39 | 67 / 34 -> 68 / 34 |
| Tab to SHIP | 301 / 311 -> 423 / 445 | 780 / 787 -> 895 / 921 | 444 / 453 -> 561 / 584 |
| Tab to PARTS | 254 / 258 -> 323 / 324 | 716 / 717 -> 817 / 818 | 381 / 381 -> 460 / 461 |
| a PARTS cursor move | - -> 48 / 48 | - -> 114 / 112 | - -> 62 / 62 |
| Tab back to HOLD | 449 / 763 -> 458 / 773 | 749 / 1,137 -> 761 / 1,150 | 497 / 856 -> 506 / 867 |
| the close | 210 / 212 -> 211 / 212 | 313 / 314 -> 317 / 314 | 219 / 211 -> 218 / 221 |

A Tab is TEXT: a page's rows of glyphs (`st_tput`) at about 0.9 ms a cell
on CGA, 2 on Hercules, are most of it; SHIP adds its outline and bars.

**Why one filled hull costs 0.3-0.7 s here and a ship in flight ~15 times
a second** (the owner's question, measured): the hold's hull is 104 rows
(160 on Hercules) and 9,470 pixels for the WREN (18,466 the ATLAS; 29,682
and 47,338 on Hercules) - several times a ship in flight - but the pixels
are not the cost. **With the fill switched off** (`ST_NOFILL`: every hull
run put black, the walk unchanged) the opens are 663 / 978, 1,138 / 1,523
and 772 / 1,142 ms - the same as filled. A sampled profile of the WREN's
open on CGA prices a hull row at about 12,000 cycles: the EDGE WALK about
3,400 (`st_hint` visits every edge of every polygon, 30-48, at every row;
R3D steps only an active edge's), the RUN bookkeeping about 4,300 (the
row's intervals merged and split round the lattice's cells and frame
columns, 8-20 runs a row), the card writes about 2,800, the row's address
about 900. R3D's raster cores are 514 cycles a face-row into COMPOSE (the
refinery table above), and VID copies the view to the card once (211k a
frame on CGA): the WREN's 104 rows at R3D's price and a copy of the grid
area would be about 53k + 124k cycles, **about 37 ms** against today's
~270. **STN cannot simply call R3D's filler**: R3D is a module reached
through its verbs, with no service that fills a polygon for another, and
it writes COMPOSE, which VID copies over the whole view - over STN's text
and cells - at a present. The price is reachable by STN's own code: an
active edge list (a row steps 2-6 edges, not all) and the row's runs
without the lattice split (the cells' rectangles drawn after, which is the
one double draw the design forbids today). Neither was built in this wave;
the outline-only HOLD was not either, since dropping the fill saves
nothing measurable.

#### 19.14.2 The hull at the renderer's shape (the owner, 2026-12-07)

The owner's ruling: draw-each-pixel-once is about what reaches the SCREEN,
and the open's visible draw-in is accepted as its progress ("instead of a
1s+ pause, we get 'stuff is rendering'"). So the grid area's rows are now
FILLED WHOLE - the hull's intervals and black, the gutter's columns left -
with no splitting round the cells; the frames' lines (`st_hfr` the
horizontal, the vertical as before, on every adapter now) and the cells
go on top after: the user watches hull, then grid, then cells. The edges
are SORTED by their first row once (`st_edges`) and a row walks only the
ACTIVE ones (`st_hint`: those beginning by the row join, those ended
leave); a row's card address is STEPPED from the last (a bank on, a line
on), not worked out. The lattice's per-row walk (`st_lat`, `st_band`,
`st_tmpl`) is gone.

Measured (MartyPC, ms, WREN / ATLAS, the tabs wave -> this):

| | CGA | Hercules | VGA |
|---|---|---|---|
| open | 662 / 978 -> 620 / 945 | 1,131 / 1,521 -> 1,054 / 1,413 | 756 / 1,118 -> 710 / 1,076 |
| Tab back to HOLD | 458 / 773 -> 417 / 738 | 761 / 1,150 -> 683 / 1,044 | 506 / 867 -> 460 / 814 |

**Not the ~37 ms a WREN hull the renderer's price predicted.** A sampled
profile of the WREN's open on CGA puts the hull rows at about 8,500 cycles
a row (from ~12,000): the run put about 3,500 (`st_pu2` and `st_pum`:
three runs a row, each with its end words read and masked), the row's
bookkeeping about 2,900 (`st_hrow`: its intervals sorted and merged, the
row's value, the band walked) and the active-edge walk about 2,700
(`st_hint` still clears and scans every polygon's interval a row). What is
left is per-ROW and per-RUN overhead in STN's general run writer, not the
fill: R3D's cores are one loop over a span list made for them. The text
is now the open's largest part (`st_r2`, `st_blit`, `st_run1`: about 290 ms
of the WREN's 620 on CGA).

#### 19.14.3 The inventory's speed pass: renderer-shaped rows, text in one pass

Five changes, every screen pixel-identical to the build before (a unicorn
harness that runs STN's real drawing for every class on CGA, a lone
Hercules and a modelled mode 0Dh - set/reset, bit mask, map mask, latches
- and compares the card's page 0 after an open, a cursor, each Tab, a
PARTS cursor and the station's keys):

- **The hull's rows** (`st_hint`, `st_hrow`): the active edges are kept
  SORTED by x - an edge joins in its x's place, and after a row each is
  stepped by addition and sifted back (the list is nearly sorted), the
  ended dropped - so ONE sweep makes the row's spans merged: a polygon's
  two edges toggle its bit (rrship's outlines are convex in y, two edges a
  polygon a row; checked over all eight classes and both forms), a span
  opens where the first polygon is entered and closes where the last is
  left. No polygon interval, no per-row sort, no merge. The row is filled
  whole from the spans by a filler of its own: the columns between a span's
  ends `REP STOS`, a column two spans share or a span shares with black
  made from the first/last-pixel tables and written once, only the row's
  first column READ (the gutter's pixels). Mode 0Dh writes the row as a
  1-bit mask with set/reset 0 on the planes the hull's ink has not
  (`ST_PAPER0`: the paper is colour 0 in all three formats, asserted).
  CGA's byte table is two byte tables (`st_e16l`, `st_e16h`: BX the value,
  no shift).
- **The text** (`st_run1`, `st_tatt`, `st_tblt`): a run's cells are made
  into CARD bytes once - the glyph's row through the format's table and the
  attribute's AND and XOR, a space its paper, eight rows unrolled - into a
  canvas of rows (`st_cv`, `ST_TSTR` 64 bytes a row), and each row is put
  with one `REP MOVS`: a text cell is a whole card column, so no mask and no
  read. On 1bpp and CGA a run takes ANY attributes (the AND/XOR made again
  where the attribute changes), so a panel line is one run, not a label
  and a value; mode 0Dh's run is one attribute: the planes ink and paper
  share by set/reset, the ink's own take the glyph, the paper's own the
  inverse (a second pass only for an ink and paper each with a plane the
  other lacks - no attribute STN has). SHL's `sh_mrun` (15.9.7) is the same
  idea for its pages; the two stay separate (STN's canvas is per card
  format and its cache per cell; neither module may assemble the other's).
- **The puts** (`st_blit`): a SOLID source - a fill, the hull's pattern -
  is a value a row (`st_bsol`: the ends read and masked, the rest `REP
  STOS`); a source in whole card columns (SHIP's outline) has no masks
  (`st_balg`; 1bpp's ink on black and mode 0Dh's ink-only planes a `REP
  MOVSB`). A frame's VERTICAL line is a pixel a row stepped down the banks
  (`st_vln`). A CELL is put in bands: its paper solid above and below the
  text's rows, the canvas only for those.
- **SHIP's outline** from the rows' SPANS, not bit rows: an outline pixel
  is a span's pixel unless it lies in the span shrunk by one and in a span
  of the row above and of the row below (`st_orow`, `st_oedge`; touching
  spans merged first, so the 4-neighbour rule is the bitwise one exactly).
- **No page copy.** STN draws on the page on the glass (19.14.1), nothing
  flips while its rows run (`rr_mhold`: STN's FRAME alone) and R3D makes
  both pages' views afresh at the close (`RRSLH_VIEW`), so copying each
  open, Tab and key to the hidden page bought nothing: gone, with the dirty
  rectangle. The close still copies the foot strip it put back.
  **The views are made afresh by EVERY packet's door** (`r3_draw`, not the
  NAVX door alone - the cheap close above): an STN screen leaves nothing on
  either page, the one out of sight while it was up included. The rows'
  `ViewWatch` (`tests/regulushold.py`) reads the view's card units on every
  page before an open, while it is up and 6 and 30 ticks after the close: of
  the units the screen changed at most 1 in 20 may still hold its value, the
  two pages' views may differ only by a frame's motion, and `RRSLH_VIEW` is 0.
  `regulus-hold` runs it after two of a Skirmish's closes and in a RUN's
  flight (`run_view`: docked start, LEAVE, then I, H, I, the close timed);
  `regulus-arrival` after its tutorial's close in flight, an I's and an
  H's. On the NAVX-only door's build both rows fail every one of those
  closes on VGA (the stuck bit, 1,800-2,400 units of the screen still on a
  page, the pages 1,200-2,400 units apart).

Also fixed: `st_cell`'s count took AH from the last glyph row it drew (a
glyph with a lit eighth row would print a 5-digit count over `st_vb`'s
start into the panel's cache); and `regulushold`'s page check read the
Hercules panel at the card's x 136 where MartyPC's picture puts it at 120,
so its region ran past the gutter into an ATLAS's hull, drawn after
`st_right` - the "76 pixels" it allowed. It is exact again (0 pixels).

Measured (MartyPC guest cycles, ms at 4.77 MHz, WREN / ATLAS, the
`regulushold` scenario; "before" is `8d73a7398`):

| | CGA | Hercules | VGA |
|---|---|---|---|
| open | 620 / 943 -> **375 / 652** | 1,051 / 1,413 -> **514 / 796** | 711 / 1,066 -> **368 / 650** |
| ... the hull's rows (`st_edges`..`st_hfr`) | 214 / 228 -> 124 / 149 | 305 / 317 -> 178 / 211 | 197 / 215 -> 118 / 145 |
| ... before them (geometry, rules, title, panel) | 231 / 237 -> 126 / 134 | 420 / 427 -> 188 / 195 | 279 / 286 -> 125 / 131 |
| ... after them (frames, cells, detail, foot) | 175 / 478 -> 124 / 370 | 327 / 669 -> 148 / 390 | 236 / 565 -> 126 / 374 |
| a HOLD cursor move | 44 / 28 -> 38 / 30 | 88 / 38 -> 43 / 33 | 71 / 34 -> 39 / 34 |
| Tab to SHIP | 422 / 447 -> **284 / 297** | 887 / 922 -> **366 / 380** | 561 / 586 -> **231 / 241** |
| Tab to PARTS | 322 / 324 -> **180 / 180** | 817 / 818 -> **324 / 326** | 462 / 461 -> **155 / 155** |
| a PARTS cursor move | 48 / 47 -> 40 / 40 | 113 / 113 -> 87 / 88 | 63 / 63 -> 39 / 39 |
| Tab back to HOLD | 417 / 736 -> 264 / 539 | 682 / 1,042 -> 346 / 627 | 461 / 815 -> 258 / 536 |
| station open | 600 / 918 -> 365 / 637 | 1,041 / 1,397 -> 503 / 783 | 696 / 1,048 -> 364 / 632 |
| the close | 211 / 209 -> 213 / 211 | 320 / 317 -> 324 / 317 | 223 / 214 -> 227 / 223 |

Both Tabs are now under the pre-tabs figures (SHIP 301 / 780 / 444, PARTS
254 / 716 / 381). The WREN opens meet none of the budgets (0.3 / 0.5 /
0.3 s) yet - CGA 375, Hercules 514, VGA 368 - and the ATLAS's are about
twice them. **Where it goes now** (unicorn's instruction profile of an
ATLAS open on CGA, MartyPC's split above): the hull's rows a quarter
(`st_hint` about 220 instructions a row: the active edges' 32-bit steps
and the sweep, four to eight edges; R3D's cores step two), the 28 cells
nearly half (`st_cvg` placing each glyph at a pixel x, `st_r2` and the
band puts), the text a sixth. The renderer's ~37 ms WREN hull is not
reached: the walk still costs about 2,000 cycles a row against the fill's
~1,500. The next steps, unbuilt: the sweep and the step in one pass with
the x beside each pointer in the list, and a cell's text through the
aligned path where its x allows it.

**Bytes**: STN's image 13,770 -> 15,392 (+1,622: the unrolled text loops
576, the solid and whole-column puts 533, the text's put and attributes
411, the hull's filler 369, the frame line 208, the banded cells 179, the
span outline 130; the old run writer, row puts, sort, dirty rectangle and
page copy -950), bss 6,298 -> 6,175. Slot M4 (STN's need,
image + bss) 20 -> 22 KB and the module cache's one row 14 -> 16 KB
(`rrbudget`): the launch claim +4 KB, headroom 175 KB. No `RR_ABI` change.

### 19.15 Currency and names

**CROWNS** are the currency OUTSIDE a run (the owner: "Crowns is perfect,
yes, fits the theme" - Regulus means "little king"): earned at a run's end
(18.22's award), spent between runs on unlocks (Phase 6's store); META's
`pts`, a number, so the name moves no format. It is ONE text constant:
`rrship.CURRENCY` on the host; on the guest SHL's `sh_s_merit` (`'  MERIT
+'`, RESULT's award line) became **`sh_s_crowns`** (`'  CROWNS +'`) in
**Wave H1** (built), with the slot box's `CROWNS 140`. **Credits** (`CR`) are the
run's bank and are lost with it.

### 19.16 How the tree stays green until the guest catches up

The guest is unchanged in H0, and every exact row compares it to the
references. So the references carry the new rules behind switches whose
defaults are TODAY'S BYTES:

- **`rrsim.LAYOUT`** (`use_layout`, or `RR_LAYOUT=22` in the environment):
  21 by default - `STAT21` (43 bytes), the 364-byte block, `emit`'s
  `FSS_*`/`FS_*` and every recording are today's, and the same rules are
  computed from `shield_rech`/`energy_rech` (the power split at BALANCED),
  armour 0 and `DRIVE_STD`. 22 is 19.2's bytes. `rrsim --selfcheck`
  (`layout_selfcheck`) flies today's nine pairings 1,200 ticks in both
  layouts and requires every common field equal every tick; its red arms
  (today's fighter with plant 6, or armour 128) part them. The whole
  selfcheck passes in either layout. `RR_SIMVER` is 22 in both: every
  `tests/regulus/*.rrc` was regenerated with `t_regulus_sim.regenerate`
  and differs from its 21 file in the version byte ALONE (byte 6) -
  today's behaviour, measured identical. FLT's `FL_VER` takes 22 from
  `FSIM_VER`.
- **`rrgal.RUN_V`** (`use_run`): 2 by default (today's RUN block,
  `REGULUS.RUN`, its fence); `run_layout(3)`/`run_at(f, 3)` are 19.6's,
  and `rrship` and `rrgal.save_slot`/`load_slots` use them explicitly.
- **What flips.** **H2** sets `rrsim.LAYOUT` 22 in the same commit as FLT
  (STAT22, power, routing, armour, events 5-6, the tier), NAV (the drive)
  and VID (`TS_ROUTE`), regenerates the recordings and the attract demo,
  and bumps `RR_SIMVER` to **23** so an H0-era recording (22 in the old
  bytes) is refused rather than misread. **H1** sets `rrgal.RUN_V` 3 with
  the spine's slot file and `rrabi.inc`'s `RRRN_*`/`RRRS_*` (and H4/H5 write
  the new fields). Until then no row can see 19's bytes, by design.
  **As built (H1):** `RUN_V` is 3; `rrgal`'s REGULUS.RUN functions
  (`save_bytes`, `load_save`, `run_sum`, `title_fact`, the v2 `run_end`)
  are gone - the file is `rrship.py`'s - and `meta_award`,
  `continue_block`, `continue_run`, the ship record and `result_lines`
  read the v3 block. NAV, SCR and FLT reach the block only through
  `RRRN_*`, so they moved with the constants: `regulus-gal-exact`,
  `regulus-lane-exact` and `regulus-gal-mapx` pass unchanged.
- **As built (H2, `RR_SIMVER` 23):** `rrsim.LAYOUT` is 22 by default (21
  stays for `layout_selfcheck` and `RR_LAYOUT=21`). The player is a CLASS
  (`rrsim.player_class`: index or name; `RRSN_PLAYER` 0..7); SHIPS' three
  host presets stay, by name, for the selfcheck and the recordings named
  after them (`fighter-gunship-s7.rrc`, the attract demo, flies today's
  fighter preset in 23's bytes). Every `tests/regulus/*.rrc` was
  regenerated, and four class recordings added (`mastiff-gunship-s4`,
  `wren-fighter-s6`, `lantern-raider-s8`, `magpie-gunship-s5`). The host's
  default player (`rrnav.new_flight`, `rrgal.Run`) is CORSAIR, SETUP's
  default; `rrgal.ship_class` bounds by `rrship.CLASS_N`.
  **The tick's cost** (the 6.5 bench, CGA, area 6, two ticks a frame,
  CORSAIR now where the fighter was): 22,727 -> 23,219 cycles mean (+246 a
  tick), 25,162 -> 26,456 worst tenth; the model's worst tick 16,108.

### 19.17 Tests

*As built (H2):* `regulusflight` 3c (the eight classes against tiered
enemies, routing and a cargo mass mid-fight, the ring replayed, five red
arms), `regulusframe` (classes, RRSX_ROUTE compared every frame after a
press), **`regulus-route`** (`tests/regulusroute.py`: P by keys on CGA,
lone Hercules and VGA, the field on six consecutive frames, F9 replayed
with its EVT_ROUTE events).

`t_regulus_ship` (`tests/unit/t_regulus_ship.py`, soak): `rrship.py
--selfcheck` - the classes and their stock derivation (CORSAIR equal to
today's player fighter but its armour), the masks equal `rrshipart`'s and
the lattice the viewscreen's legible most, the bonus and the load, each
part's effect, the hold rules, breach and repair, the tier rule's tier 0,
nine slots round-tripped, every third single-bit flip of three records
refused alone, the meaning fence's red arms (a locked class without
`RUNF_DEBUG`, a cell outside the mask, a count past the stack, routing 3,
a part in the wrong slot, ...), ABANDON paid as a death, the box, and the
write window on 512-, 1,024-, 2,048- and 4,096-byte clusters - plus `rrsim
--selfcheck` in layout 22 (the whole of it). The guest rows are
REGULUS-SHIPS-PLAN 6.2's, for the waves that build the guest.

### 19.18 Stations in general: the record, the services, OUTFIT, the market (`RR_ABI` 62)

The owner: *"Stations will offer varying sets of services; and you
shouldn't have these options when not at a station, so only on a
station's screen."* A normal station is a menu in the viewscreen, the
menu in the left quarter (layout A). Everything here is STN's (slot M4),
reached by the STATION row (19.13); `rrship.py` is NORMATIVE for every
rule and number below, and `t_regulus_stn` holds STN to it.

#### 19.18.1 The station record

A station is the same every visit: its record is a pure function of the
SYSTEM RECORD (17.2; STATE's `RRST_SYS`) and the station's POI, made again
by STN at every open (`st_srec`; `rrship.sys_station`, `station_rec`) -
nothing new is stored, no generator module is called and no `GENVER`
moves. The inputs: the record's seed (bytes 10-11) and danger tier (byte
13, at most 7); the station's POI - **the link's `RRSL_STN`** (byte 21,
`RR_ABI` 62: the POI + 1, written by whoever opens STATION; 0 the record's
first `K_STATION`), its model (POI byte 8) and faction (byte 10), its name
(the record's name table); and HOME - the run's node is its home node
(`RRRN_GAL` + 1) and this is the record's first station. A POI that is not
a station, or a record with none, makes the record of POI `0FFh` named
`STATION` (a test's, the mailbox's).

The draws, in order, from `rrgal.mix(seed, poi)` and NAV's LCG (`seed x
25173 + 13849`, a draw its high byte), every one taken whatever it
decides: REPAIR, REARM, OUTFIT and MARKET each OFFERED when the draw is
under its odds; JUMP FUEL stocked under the tier's odds (WEAPONS-PLAN
12.2's 88 / 69 / 50 / 31%), always at a REFINERY (`M_REFINERY`), never at
a pirate's (faction 3); then the five goods (ORE, FOOD, MEDICINE,
MACHINES, LUXURIES) each in the market's stock under its odds; then two
draws for the weapons and two for the utilities - a row of the tier's SHOP
(`shop_weapons`: not `WF_LOOT` or `WF_RARE`, not an AUTO, its shop tier at
most the station's; `shop_utils`: not `UF_LOOT` or `UF_LATER`) by `d x n >>
8`, and a second distinct one at tier 2 and up (weapons) or 3 and up
(utilities). The home's first station offers everything and stocks jump
fuel. Every station sells SUBSPACE fuel.

The record's services are the bits of what it does NOT offer (`RRSS_*`, the
link's `RRSL_SVC` widened): `REPAIR` 1, `REARM` 2, `REFUEL` 4 (only ever
the link's: a test's, a later TANKER's), `JFUEL` 8 (no jump fuel), `OUTFIT`
16, `MARKET` 32. **STN ORs the link's `RRSL_SVC` into the record's** (so a
TANKER, plan 12.2's F2, opens STATION with every bit but REFUEL's).

**The price LEVEL** is the tier's (`STN_NUM['level']`: 100% at tier 0 to
130% at tier 7). A service's unit is `max(1, base x level / 100)`; an
item's price at a station is its value x (the level + its own variation,
one LCG step of `seed ^ item x 40503`, -12..+12%) / 100, at least 1; the
station pays `sell`% (75) of its own price for an item.

#### 19.18.2 THE ONE TABLE: every number the owner tunes

`rrship.STN_NUM` (the guest's are `rrstn.inc`'s `STN_N*`, generated):

| what | value | from |
|---|---|---|
| a hull point / a breached section | 2 / 40 CR at the level | SHIPS-PLAN Q4 |
| a flare (REARM) | 30 CR | proposed |
| a round | its weapon's `rnd` (LURCHER 60, THRESHER 1, ...) | 12.7.3 |
| jump / subspace fuel, a unit | 5 / 2 CR | WEAPONS-PLAN 12.2 |
| jump fuel stocked, by tier 0-7 | draw under 224, 224, 176, 176, 128, 128, 80, 80 | 12.2 (Q-F3) |
| REPAIR / REARM / OUTFIT / MARKET offered | draw under 240 / 208 / 160 / 224 (94 / 81 / 63 / 88%) | proposed |
| the price level, tier 0-7 | 100, 104, 108, 112, 116, 120, 125, 130% | proposed |
| an item's variation at one station | +-12% | proposed |
| what a station pays | 75% of its own price | proposed |
| a good in a market's stock | draw under 176 (69%) | proposed |
| a fit or a swap | 10% of the value, at least 25 CR | 12.3 (Q-S1) |
| an upgrade's grade g | 200 x (2g - 1) CR at the level (so grade g in all is 200 g^2, 12.7.5's value) | 12.3, plan 4.4 |
| the two tanks | `JTANK`, `STANK` (WREN 30/40 ... ATLAS 80/80) | 12.2 |

#### 19.18.3 The menu and the panel

`BUY`, `SELL`, `REPAIR`, `REARM`, `REFUEL`, `OUTFIT`, `MISSIONS`, `LEAVE`
(`rrship.STN_MENU`), then `CR` and the bank, `NEW` and the bank after the
choice under the cursor (blank: none), `HULL`, `JMP` and `SUB` (the
tanks) - fifteen lines, the 320-pixel panel's every row (`stn_panel`).
The title row is the station's NAME at the left and the hold's load at
the right (`stn_title`). Each entry is LIVE or GREYED with a FACT on the
detail line (`stn_entry`; CLAUDE.md, SPEC.md 47: grey a fact, never a
guess) - the station's (`NO MARKET HERE`, `NO REPAIRS HERE`, `NO
MUNITIONS HERE`, `NO FUEL HERE`, `NO OUTFITTER HERE`, `NO JUMP FUEL
HERE`), nothing to do (`NOTHING TO REPAIR`, `RACKS FULL`, `TANKS FULL`) or
the bank's (`NO CREDITS`: not one unit); a live service's line is its whole
price (`REPAIR ALL 300CR`, `REARM ALL 150CR`, `REFUEL ALL 230CR`, `SUB ONLY
80CR`). Enter on a greyed entry does nothing.

#### 19.18.4 REPAIR, REARM, REFUEL

Each buys, in its order, as many units as the bank buys (`rrship.afford`,
`_buy`), so a short bank buys part of it: **REPAIR** hull points, then the
breached sections in index order (19.5, at the station's units); **REARM**
(`rearm_list`) the GUN mount's rack, its reserve, the ALT's rack and
reserve, then the flares to the class's count - a rack's full is its
fit's (a stock fit's own rack, plan 10.3), a reserve's is `reserve()` of
it (`racks` plus the MAGAZINE grades), a mount on energy or empty buys
nothing, a round costs its weapon's `rnd`; **REFUEL** (`refuel_list`) the
JUMP tank where the station stocks it, then the SUBSPACE tank, to the
class's `JTANK` and `STANK`. They write the SHIP RECORD (`RRSH_AMMO`,
`RRSH_RSV`, `RRSH_FLARES`, `RRSH_JFUEL`, `RRSH_SFUEL`) and the credits, and
set the link's **`RRSL_REFIT`** (byte 22). (F1, `RR_ABI` 77) The record's
tanks are the flight's: `st_dock` copies NAV's block's tanks into it at the
dock, and LEAVE's refit puts the record's back into the block, each at most
its capacity, recorded as `EVT_REFIT`'s bytes 11 and 12 (17.8.1).

#### 19.18.5 OUTFIT and the PARTS tab: the slots by name (WEAPONS-PLAN 12.3, A4's STN half)

**The slots** (`rrship.slot_list`): GUN, ALT, a row a UTILITY slot the
class has (UTIL1, UTIL2), SHIELD and PLANT (the two parts that take
upgrades, 11.2) and, in flight only, DRIVE and ARMOUR. A slot's row
(`slot_row`) is its label (7 cells), what is in it (10: the WEAPON's or
UTILITY's name out of `rrarms.inc`'s `rrw_row` / `rru_row`, a part's name
or `STOCK`, `NONE` for an empty mount or slot - a STOCK mount shows the
class's stock weapon, never "STOCK"), then its upgrades - on the 320-pixel
screens a short word and the grade (`RT2PW1`), on Hercules, which has the
room, the word and PIPS (`RT##. PW#..`). The cursor's label is inverted.
**An upgrade byte is taken as the file is hostile** (`up_clean`): a stat
the slot's kind has (1..12 a weapon's, 1..2 a part's) and a grade 1..3,
else no upgrade.

**In flight the PARTS tab is READ-ONLY** (`parts_page`): the slots, then
the PANE for the cursor's slot (`slot_pane`) - a mount's name with its
form and size (`BEAM M`), `RACK a/b  RSV c/d`, each upgrade `RATE 2/3`; a
utility's name and mode (`PASSIVE`); a part's name, `MASS` and its
effects, the SHIELD's and PLANT's upgrades. The panel's GUN and ALT are the
weapons' own words (`mount_word`: the LABEL and the rack's rounds, `LRC2`,
on 320 pixels; the NAME on Hercules, `LURCHER 2`), the SHIP tab's GUN and
ALT rows their names. The fitted ship's numbers on every page are
`fit_view` with the upgrades: CAPACITY's shield, OUTPUT's plant, STORE's
energy (11.2).

**At a station, OUTFIT** (the menu's entry, live where the station has an
outfitter) puts its page on the right: the slots (GUN, ALT, the utility
slots, SHIELD, PLANT), a hairline, and the FORM for the cursor's slot
(`outfit_rows`) - `UPGRADES` and a row a stat it can buy a grade of (a
mount's owned stats first, then, with a stat free, every stat its weapon
takes, `up_fits`; the SHIELD's CAPACITY and REGULATOR, the PLANT's OUTPUT
and STORE), each with pips (`##+.`: owned, the next, the rest to the cap)
and the next grade's price or `MAX`; then `FIT FROM THE HOLD` and a row a
hold cell holding what the slot's kind takes (a weapon for a mount, a
utility for a utility slot; an UPGRADED INSTANCE with its upgrades'
words), each with its fee; `NOTHING TO FIT`. The form scrolls so its
cursor's row shows (the 320-pixel ATLAS has eight rows for it). Up and Down
move over the slots, Enter goes into the form (`>` and the name inverted),
Enter there takes the row, Esc steps back. The detail line is the row's
FACT (`outfit_entry`): `RATE 2 FOR 672CR`, `RATE AT ITS MAX`, `NEED
1120CR`, `FLINT TO THE HOLD` (or `FIT FOR 25CR` onto an empty mount),
`MISSILES GO ON THE ALT`, `TOO BIG FOR THIS MOUNT`, `ONE GAUGE WEAPON
ONLY`, `LARGE HULLS ONLY`, `ARMOURY FULL`; NEW the bank after it; the foot
`ENTER:PICK ESC:MENU`, `ENTER:BUY ESC:BACK`, `ENTER:FIT ESC:BACK`.

**Taking a row** (`outfit_take`): an UPGRADE's next grade at `upg x (2g -
1)` at the level is bought onto the slot's weapon or part and belongs to
it - a STOCK mount becomes its weapon (the record's id, the stock's
upgrades kept, and from then on the weapon's own rack: a WREN's stock
LURCHER rack of 2 becomes 3 - for the owner, *Questions*); a stat it has is
raised, a new one goes in the first free byte. A FIT puts the cell's weapon
or utility on the slot for the fee (10% of its value - an instance's with
its upgrades whole - at least 25 CR) and **what was there goes into THAT
cell** (one in, one out: a swap never meets a full hold): bare, or, with
upgrades, an UPGRADED INSTANCE in the first free ARMOURY entry (item 240 +
n, 12.7.5); an instance fitted frees its entry; a weapon fitted arrives
with an empty rack and reserve (REARM fills them; its old rounds are
lost). Every take writes the RUN block, sets `RRSL_REFIT` and hands FLT the
hold's load (`RRSL_PSTAT`). Parts (PLANT, DRIVE, ARMOUR, SHIELD) are not
swapped in this wave.

**Instances everywhere**: an UPGRADED INSTANCE in the hold is its bare
item's row (`rrship.item`; STN's `st_item` copies it to `st_irec`), stack
1, worth its bare value and HALF its upgrades' when SOLD (which frees its
entry); the spine's FENCE (19.7.2) admits item 240 + n with a count of 1
whose entry names a weapon a mount takes (`rrshp_fwfit` not 0) or a part
(`80h` + its id). An instance EJECTED keeps its entry in its loot record's
pod (H6's to resolve).

#### 19.18.6 The ship record is ahead of the flight: `RRSL_REFIT` (BUILT, `RR_ABI` 72)

STN writes the RUN block's ship record; FLT's live block (`FS_phull`,
`FS_pammo`, `FS_pflare`, ...) is what the SAVE copies back (`sh_ship`,
19.6) and what a fight flies. Until `RR_ABI` 72 a repair, a rearm, a refuel
or a fit made docked was LOST at the next save, which copied FLT's stale
block over it (`regulus-dock` was written red first: REPAIR, LEAVE, F10 saved
the worn hull). The contract, as built:

- **Docking brings the record up to the flight** (`st_dock`, at STN's open
  in mode STATION, in a run, a SET record of the flight's class): hull,
  shield, energy, the racks, the flares and the routing out of FLT's block,
  as a save's `sh_ship` writes them - so every service is priced and bought
  on the ship as it docked, never on the last save's. No disk is written.
- **`RRSL_REFIT` 1** means STN changed the ship record while docked. STN's
  **LEAVE** (`st_leave`) applies it at once, in the frame: THE DERIVED SHIP
  (12.7.13) at `RRST_DSTAT` and onto FLT's stat block, then each value the
  least of the record's and the new maximum, the hull at least 1
  (`rrship.refit_data`) - and records both in FLT's ring before the next
  tick: **`EVT_PSTAT`** (0, 6, then 24 records of the 48-byte block) and
  **`EVT_REFIT`** (`RR_SIMVER` 32: id 12, 10 bytes - dw hull, shield, energy,
  db the two racks, the flares, `putil` - the record's utilities flown
  (`rrship.ship_putil`), their two cooldowns `utim` cleared; 0, 12, then 5
  records; SHL's F9 writes it (0, 12, 10, the bytes); `rrsim.apply_event`
  sets them). *`RR_SIMVER` 35 (F1): 12 bytes, 6 records - the last two the
  NAV block's TANKS as LEAVE left them (the record's, each at most its
  capacity, with the tanks counting; else the block's as they are), set
  into the block clamped the same way (17.8.1).* Id 10 is A3u's `EVT_UTIL`: the dock's took 12 at the merge. A ring
  without the room for all of it is FULL (`fl_evroom`'s rule). Then
  `RRSL_REFIT` and `RRSL_PSTAT` 0. `rrship.launch_refit` is the reference;
  `t_regulus_stn` holds `st_leave` to it (the block, the ring, the link)
  with a red arm.
- **The save on the way out**: LEAVE in a run sets `RRSL_SAVE`; SHL takes it
  on ANY flying frame (the STATION's rows keep the cockpit, so the return to
  `SYSTEM` is no first frame) - by then FLT's block holds the refit, so the
  record saved is what STN wrote.
- **A fitted weapon's rack** (item 5 of the dock's brief): an ARMOURY
  instance records the weapon and its upgrades, not its rounds, so a weapon
  fitted at a station arrives with an EMPTY rack and reserve, and REARM is
  offered (`RACKS FULL` greys it only when they are full). The launch takes
  the record's rack - 0 - as it is.
- **The fuels** (`RRSH_JFUEL`, `RRSH_SFUEL`): a NEW RUN's record has both
  tanks FULL (the class's `JTANK`, `STANK`: `rrship.ship_fresh`, SHL's first
  save); F1 copies them into the NAV block at the launch and spends them;
  until F1 nothing spends them.
- **STN writes no disk** (a transfer is ~400 ms an `int 13h` call).

#### 19.18.7 The market: BUY and SELL

No supply or demand (the owner's "keep the model small"): an item's price
at a station is its VALUE (the item table's, 19.4) at the station's level
and its own variation (19.18.1, `item_price`), and what the station pays
is `sell`% of that (`sell_price`; an UPGRADED INSTANCE priced as its bare
item at its value - the bare one's and half its upgrades'). Selling the
same goods at another station is the trade there is.

**BUY** (live where the station has a market and stocks something; `NO
MARKET HERE`, `NOTHING FOR SALE` greyed) puts the MARKET's page on the
right (`market_page`): `FOR SALE` and `CR`, then a row an item of the
station's stock - the goods, a weapon or two, a utility or two (19.18.1) -
its name and its price here, the cursor's marked. Enter buys ONE unit
(`market_take`) into the hold by `hold_put` (a stack of it with room,
else the first usable empty cell); refused with the fact `NEED 312CR` or
`HOLD FULL` (`market_entry`). NEW is the bank after it; the foot
`ENTER:BUY ESC:MENU`; Esc back to the menu. A weapon or utility bought is
an item in the hold, fitted by OUTFIT for its fee. A buy hands FLT the
hold's load (`RRSL_PSTAT`); it writes no ship record, so no `RRSL_REFIT`.

**SELL** (19.14's, now at the station's price): the hold's grid, a stack
at a time, `SELL 4 ORE 96CR`; mission cargo and the pilot's own `NOT FOR
SALE`; an instance sold frees its ARMOURY entry. In flight the detail
line's value is the item's own (no station there).

#### 19.18.8 Costs as measured

MartyPC guest cycles at 4.77 MHz, `regulus-hold` (19.14.3's method: STN's
`st_open` or `st_key` entry to its return, `cycles_of`), ms, WREN / ATLAS,
one run at `3e3ae696e`:

| | CGA | Hercules | VGA |
|---|---|---|---|
| station open (19.14.3: 365 / 637, 503 / 783, 364 / 632) | 376 / 651 | 516 / 795 | 364 / 641 |
| the menu's cursor | 29-32 / 27-31 | 29-34 / 28-31 | 23-29 / 23-27 |
| REFUEL, a purchase | 43 / 43 | 64 / 62 | 42 / 40 |
| OUTFIT's page open | 297 / 296 | 496 / 505 | 266 / 268 |
| OUTFIT's slot move * | 106 / 135 | 183 / 190 | 105 / 127 |
| into OUTFIT's form * | 115 / 114 | 167 / 170 | 113 / 110 |
| OUTFIT's form cursor * | 111 / 111 | 164 / 167 | 109 / 110 |
| OUTFIT's take, a purchase | 162 / 159 | 239 / 239 | 161 / 157 |
| the market's page open | 209 / 211 | 401 / 403 | 187 / 187 |
| the market's cursor | 78 / 65 | 124 / 115 | 75 / 64 |
| a buy | 110 / - | 181 / - | 110 / - |

The inventory's open, cursor and close are 19.14.3's to the millisecond
(375 / 651, 39 / 30, 216 / 215 on CGA): nothing there is slower. The
station's open is ~11 ms slower on CGA and Hercules (the station record
and its market: `st_srec`). A page's text is its cost (about 0.9 ms a cell
on CGA, 2 on Hercules, 19.14.1). **\*** Measured with every row of the page
recomputed through its cache; after the run the slot move draws only its
two slot rows and the form's, and the form's keys only the form's rows
(`st_slmove`, `st_frow0`) - the PARTS tab's cursor in flight is its first
build's shape again (two slot rows and the pane: 40 / 87 / 39 ms in
19.14.3). Those three rows are not re-measured here (one run of a row, the
owner's rule); expect them lower by the slot rows' share.
