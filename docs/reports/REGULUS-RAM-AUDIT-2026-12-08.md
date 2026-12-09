# Regulus Run: a RAM audit - where every byte of the launch claim goes, and what would give it back

**A measurement and design study, not a description.** Taken 2026-12-08 on
`54e864539` (the Regulus branch `claude/space-combat-sim-plan-ghcnlx`,
`RR_ABI` 115), in a Linux container, by building `make && make regulusdisk`
and measuring the built parts on the host: `tools/rrbudget.py`'s own table
(the layout is DERIVED from the modules, REGULUS-SPEC 2.1, so it is the
claim byte for byte), every module and the spine assembled a second time
with a NASM symbol map (each checked byte-identical to `build/`), every
symbol's span read off the maps, every shared include's bytes per module,
a byte-level search for runs of 48+ identical bytes across every image and
data member one machine holds, and every candidate member packed again with
`tools/os88lz.py` (the packer the kernel's decoder copies). **No emulator
was run**: `RRI_FREE` was not re-read, and every time below is PREDICTED
from the owner's ~400 ms an `int 13h` call and REGULUS-SPEC 7.6.2's 50.6
cycles an output byte of `OSAPI_DECOMP`, and says so. One experiment build
was made to prove a saving's size (B1, below) and was not kept. True of
that tree; not maintained. Two other agents were splitting STN and changing
the flight sim on the branch while this was taken: STN's and FLT's numbers
will move.

It answers the owner, 2026-12-08: *"Ram is starting to get tight. Put an
agent on ram. First priority is 'what can we save with no user visible game
change?'. Anything we're loading twice, any caches that could be shared as
they don't overlap use, anything we can make smaller, any innovative ideas.
Then, what could we unload that doesn't cause a disk read during a run?
Give a list and the cost."*

## The short answer

- **Today** (MEASURED, `make regulus`): **launch claim 385KB + the spine 23KB
  = 408KB of the 454KB ceiling, 46KB of headroom.** Slots 249KB, shared
  segments 96KB, the topic store 22KB, the composer's home 18KB.
- **One fact shapes everything else: the claim is ONE shape on every
  machine and everything in it is resident for the whole session.** Every
  module stays in its slot from the first door to the window's close, and
  once a module is loaded inside a bracket it stays loaded (and keeps its
  bss) until the bracket ends - which for a run is usually the whole run. So
  "dead time" inside the claim is almost never a whole region: it is a
  region's slack (sized for an adapter not running, or rounded up), or a
  piece of one module's bss, or a title-only part of one module's image.
- **Part B (no new disk read, no slower frame, same pictures): about 31KB**,
  25KB of it MEASURED or exact arithmetic on measured sizes, 6KB ESTIMATED.
  The three largest are one carve row for everything that depends on the
  adapter (**8KB**), SHL's black-box buffer laid over its title-only bss
  (**6KB**, proved by an experiment build) and the topic store kept packed
  (**6KB**).
- **Part C (unloaded or reloaded only at a run's start or end, or riding a
  disk moment that exists today): about 34KB more off the claim**, plus
  about 44KB that could be freed DURING a run for a future in-run feature
  without growing the claim. The single largest is the cockpit composer's
  home (**18KB**), which a run uses only at its start and when a hull is
  bought.
- **Nothing is loaded twice in the sense of a whole store held twice.**
  What is held twice is SOURCE: about 9.7KB of the same tables and routines
  assembled into two or three resident modules (NAV/SCR 4.7KB, FLT/SHL/STN
  4KB, the rest small), and 0.6KB of exact duplicates in the data.

| | headroom under 454KB |
|---|---:|
| today | 46KB |
| + Part B | ~77KB |
| + Part B + Part C | ~111KB |

## 0. How the numbers were taken

- `make regulus`'s table (`tools/rrbudget.py`, printed every build) for every
  slot's need, the shared segments, the groups and the claim.
- Every module re-assembled with `--before "[map all ...]"` using the
  Makefile's own defines (R3D's four builds with their `R3_SITES`, VIDC's
  `VIDB_CGA`, the composers' `CK_HERC`), each output compared with `cmp`
  against `build/` - all sixteen identical - and each symbol's span (the gap
  to the next symbol) read off the map, image and bss apart.
- The bytes each SHARED include puts in each module: the labels the include
  defines, their spans in each module's map.
- Duplicates: every run of 48 or more identical bytes (runs of one byte
  value skipped) between the images and data members CGA holds at once -
  the spine, VIDC, R3DC, FLT, NAV, SCR, SHL, SND, STN, the LO composer, the
  ART, the TEXT, the PROPS, the CGA pilot store and the six topics.
- Packing: `os88lz.compress` (LZ4 tight, and LZB) on each candidate.
- An experiment build of `rrshl.asm` for B1 (the bss header read back);
  the file restored, nothing kept.

## Part A - where every byte of the claim goes

### A.1 The claim, row by row (MEASURED)

| row | carve | holds | used (largest occupant) | idle |
|---|---:|---|---:|---:|
| slot V | 14,336 | VID (Hercules) / VIDC (CGA) / VP (VGA, EGA): image + bss | 14,301 / 12,884 / 13,625 | 35 / 1,452 / 711 |
| slot W2 | 46,080 | R3DK (lone Herc) / R3DH (Herc + colour) / R3DC / R3DP | 45,169 / 44,304 / 41,360 / 40,105 | 911 / 1,776 / 4,720 / 5,975 |
| slot X1 | 1,024 | nothing in a release package (DBG in a debug one) | 0 | **1,024** |
| slot W1 | 25,600 | FLT 25,077 + 516 | 25,593 | 7 |
| slot M2 | 27,648 | NAV 27,254 + 155 | 27,409 | 239 |
| slot M3 | 29,696 | SCR 26,842 + 2,123 | 28,965 | 731 |
| slot M1 | 50,176 | SHL 33,995 + 15,244 (and, at the first door, a renderer delta's base: R3DH 32,737 with the loader's room) | 49,239 | 937 |
| slot S | 9,216 | SND 8,238 + 329 | 8,567 | 649 |
| slot M4 | 51,200 | STN 40,660 + 10,238 | 50,898 | 302 |
| STATE | 10,240 | sim block, scenario, black-box ring 3,104, its start state, system record, NAV scratch, RUN block 2,250, FLT's scratch | 10,170 | 70 |
| SCENE | 2,048 | packet, instruments, panel, link | 1,589 | 459 |
| COMPOSE | 16,384 | dirty lists + 1bpp/2bpp frame (CGA, Herc + colour); the composer's 16,000-byte canvas at a composition (CGA, VGA) | 15,356 frame, 16,256 canvas | 128 at a composition; **~16,100 on a lone Hercules** |
| TABLES | 8,192 | the ART 7,413, 267 free, the glyphs 512 | 8,192 | 0 (267 inside) |
| THE PILOT STORE (TABLES' second part) | 15,360 | this adapter's store: Hercules 9,769, CGA 6,560, mode 0Dh 14,862 | 14,862 | 498 / **5,591 / 8,800** |
| MODELS | 46,080 | TEXT [0, 7,168) (4,388 + the scan buffers); topic WINDOW / console SAVE-UNDER [6,144, 17,408); PROPS 21,991 in 23,552; the cockpit ART BUFFER 5,120 | 46,080 | 1,561 (PROPS' vestigial loader room) + 386 (art buffer) + the window's slack (A.4) |
| THE TOPIC STORE | 22,528 | six topics unpacked: TUTOR 2,404, STORY 2,815, SHIPS 4,816, STATION 550, HAILS 8,094, PARLEY 2,995 | 21,712 | 816 |
| THE COMPOSER'S HOME | 18,432 | this adapter's composer and its bss: Hercules 15,876 + 2,304; LO 13,370 + 2,304 | 18,180 | 252 / 2,758 |
| **launch claim** | **394,240 (385KB)** | | | |
| the spine | 23,344 | image 13,334, bss 10,010 (of which `rr_sav`, REGULUS.SAV whole, 9,216) | | |
| **claim + spine** | **408KB** | ceiling 454 | | **headroom 46KB** |

**Outside the claim**: the window's picture (`rr_wtget`: colour 30,736 /
tall mono 7,696 / short mono 3,536 bytes, a claim of the WINDOW's, held only
while the window is on the desktop and given back at the door, so never
during play); the kernel's read-ahead the door commands (`RR_RAHW`, 18KB,
counted in the ceiling); the task's stack (the kernel's, in `LOW_SEG`). The
game asks the kernel for nothing else after launch.

### A.2 The same claim by machine (bytes in use, MEASURED)

| region | CGA | VGA / EGA | lone Hercules | Hercules + colour (the owner's 5150) |
|---|---:|---:|---:|---:|
| slot V (14,336) | 12,884 | 13,625 | 14,301 | 14,301 |
| slot W2 (46,080) | 41,360 | 40,105 | 45,169 | 44,304 |
| COMPOSE (16,384) | 16,256 (canvas) | 16,256 (canvas) | 256 | 15,356 |
| pilot store (15,360) | 6,560 | 14,862 | 9,769 | 9,769 |
| composer's home (18,432) | 15,674 | 15,674 | 18,180 | 18,180 |
| art buffer (5,120) | 2,200 | 4,318 | 4,734 | 4,734 |
| **these six, carve 115,712** | 94,934 | 104,840 | 92,409 | 106,644 |
| **idle in them** | 20,778 | 10,872 | 23,303 | 9,068 |

Every machine has 9-23KB of the claim that only some OTHER adapter would
use - because each row is sized for its own worst adapter, and no adapter
is the worst at all six. (Part B, B2.)

### A.3 The liveness table - who writes each region, when it is live

"Loaded" means INIT has run and the bss is the module's; a module loaded
inside a bracket stays loaded until the bracket ends (`rr_setmode` skips a
slot whose occupant is already the one asked, `rr_main` EXITs every module
at the bracket's end). "Image live" means its code or tables RUN in that
phase. Phases: **T** the title and its pages (front screen, OPTIONS, SETUP,
RESULT, the attract demo), **N** NEW RUN's pages, **E** a run's ENTRY (the
mode set that composes the cockpit), **S** in flight in a system, **F** a
fight, **D** docked (HOLD, STATION, a talk), **G** the galaxy map, **J** a
jump or a lane.

| region | written by | T | N | E | S | F | D | G | J | dead when |
|---|---|---|---|---|---|---|---|---|---|---|
| slot V (VID) | door; VID | present | present | **VSET**: art expanded | yes | yes | HELD | - | yes | the title barely uses it |
| slot W2 (R3D) | door; R3D | turning ship, demo | the class's ship | yes | yes | yes | made whole at exit | sub-window | lane | never |
| slot X1 | - | - | - | - | - | - | - | - | - | **always (release)** |
| slot W1 (FLT) | group 1 | demo, SETUP flights | - | set-up | tick | tick | - | - | tick | never in a run |
| slot M2 (NAV) | group 1 | **dead** | galaxy made at the run's first SYSTEM load | yes | tick | tick | - | yes | tick | the whole title |
| slot M3 (SCR) | group 1 (a delta on NAV) | **dead** | - | - | screens | scans | link | map | screens | the whole title |
| slot M1 (SHL) image | group 2 | front screen, pages, demo | NEW RUN pages | first frame set-up | keys, notes, saves | same | F keys | F keys | same | the title half (~18KB, C2) is dead from E to the run's end |
| SHL bss `sh_sbuf` 7,024 | SHL | - | - | - | **only from F9 to its write** | same | - | - | same | almost always |
| SHL bss title/pages block 6,194 (`sh_nst`..`sh_ncell`) | SHL | yes | yes | - | - | - | - | - | - | every flying row |
| slot S (SND) | group 2 | music | music | music | music | music | music | music | music | never |
| slot M4 (STN) | group 2 | **dead** | - | - | - | - | yes | - | - | title, flight |
| STATE sim / ring / start state | FLT, SHL | demo, SETUP | - | yes | yes | yes | held | held | yes | the title between demos |
| STATE RUN block 2,250 | NAV, SHL, STN, spine (CONT) | - | - | yes | yes | yes | yes | yes | yes | the title |
| ...its `RRRN_STAGE` 512 | NAV | - | - | - | - | - | - | - | **lane** | outside a lane |
| ...its `RRRN_WORK` 512 | NAV (galaxy generator) | - | - | **generation** | - | - | - | - | - | after generation |
| SCENE | everyone | yes | yes | yes | yes | yes | yes | yes | yes | never |
| COMPOSE frame | R3DC, R3DH | demo | - | - | yes | yes | - | - | yes | VGA, EGA, lone Herc: always but the composition |
| COMPOSE canvas | the composer | demo entry | - | **yes** | - | - | - | - | - | all but a composition |
| TABLES ART (voices, icons) | group 0 | - | - | - | comms | comms | icons | - | comms | - |
| TABLES glyphs | door | yes | yes | yes | yes | yes | yes | yes | yes | never |
| pilot store | group 0 (this adapter's) | NEW RUN cards | cards | own face | faces | faces | talk faces | - | faces | the 5 player cards not chosen, in a run (C4) |
| MODELS TEXT | group 0 | - | - | - | scans, hails | scans | - | - | - | the title |
| MODELS window / save-under | spine (topic copy), SCR (save-under) | SHIPS | SHIPS | - | save-under while a form is up | same | STATION, talks | - | save-under | between forms in flight |
| MODELS PROPS | group 0 | - | - | - | yes | yes | - | - | - | the title |
| MODELS art buffer | the composer | the demo's ship | - | **written** | read at every VSET mode set | same | same | same | same | never (VID re-expands it at every mode set) |
| TOPIC STORE | group 0 | SHIPS | SHIPS | - | SHIPS (scans) | SHIPS | STATION, STORY, TUTOR, HAILS, PARLEY | - | - | TUTOR, STORY after the intro |
| COMPOSER'S HOME | door (its part) | demo entry, SETUP | - | **yes** | - | - | - | - | - | all but a composition: **>99% of a run** |
| spine `rr_sav` 9,216 | launch; RRSV_RUN | **all nine slots** | the chosen | the chosen | the chosen | the chosen | the chosen | the chosen | the chosen | eight slots of nine in a run |

### A.4 The interiors that matter (MEASURED spans)

- **SHL** (49,239): image 33,995 - the title and NEW RUN half
  (`rrshlnr.inc` 6,048, `rrtitle.inc` 4,116, `rrnewrun.inc` 2,075, the
  attract demo's recording `sh_rrc` 2,775, the front screen's and SETUP's
  code in `rrshl.asm` roughly 3KB), the pages engine (`rrshlpg.inc` 4,916,
  used by RESULT too), `rrsim.inc` 1,942 (FLT's tables, a second copy) -
  and bss 15,244: `sh_sbuf` 7,024 (the black box's file image), the pages'
  row caches `sh_cache` 3,562, NEW RUN's grid `sh_grid` 1,920.
- **STN** (50,898): bss 10,238 - `st_psv` 2,784 (the inventory popup's
  save-under, CGA only: Hercules and mode 0Dh save to the card's other
  page), `st_cpg` 1,968, `st_cpan` 700, `st_edg` 672, `st_fsv` 640, `st_cv`
  616. Being split as this is written.
- **R3D** (40-45KB): bss 9.9-14.0KB of span buffers and edge tables (frame
  path), `r3_guest` 1,024 (the prop slot); tables `rrtables.inc` 4,330, its
  own models 2,916.
- **The spine** (23,344): bss `rr_sav` 9,216 = nine 1,024-byte slot records,
  of which a record uses 96 (head) + 586 (the RUN block's saved part) + 2
  (sum): **340 bytes of every record are zero**.
- **MODELS' window**: the topic window is `RRK_ROOM` 10,240 from 6,144, the
  console form's save-under 10,240 from 7,168 (`NVP_SAVEMAX`). What they
  need: the largest topic 8,094 (`RRK_MAX` caps one at 8,704), the
  save-under at most `NVP_CMAX` 5,632 + the message slot 1,280 = 6,912
  (17.12's table: CGA 1,230, mode 0Dh 4,920, Hercules 5,504). The region
  ends at 14,848 with the cap; it is laid out to 17,408.
- **The PROPS** in MODELS: 21,991 in a room of 23,552 whose last 1,536 are
  `op_into`'s loader room - but the PROPS have arrived as a GROUP member
  (decoded straight into MODELS) since `RR_ABI` 87, so that room is
  vestigial.

### A.5 What is held twice

**No store is held twice.** Each data member is expanded once (the pilot
store: only this adapter's of the three; the deltas' bases only
transiently, in M1 at the first door; the data group transiently, in the
shell half's block). The topic WINDOW does hold a COPY of one topic of the
store, but the window's room is also the console form's save-under and is
needed anyway (A.4); its size is the saving (B4).

**Source held twice** - the same include assembled into two or three
resident modules (bytes in each, MEASURED from the maps):

| include | NAV | SCR | FLT | SHL | STN | a second copy costs |
|---|---:|---:|---:|---:|---:|---:|
| `rrnav.inc` (rrnav.py's tables and strings) | 2,736 | 2,997 | | | | 2,736 |
| `rrnavm.inc` (the shared arithmetic) | 1,044 | 1,044 | | | | 1,044 |
| `rrsim.inc` (rrsim's tables) | | | 2,550 | 1,942 | | 1,942 |
| `rrderive.inc` (the derived ship) | | | 1,069 | 72 | 1,141 | 1,213 |
| `rrintel.inc` | | 930 | | | 1,192 | 930 |
| `rrarms.inc` | | | 648 | | 1,165 | 648 |
| `rrsitet.inc`, `rrdtab.inc`, `rrfuel.inc`, `rrstnrec.inc`, `rrgeom.inc` | small | small | 185 | 185 | 347 | ~1,200 |
| **total** | | | | | | **~9.7KB** |

REGULUS-SPEC 2.2 left `rrnav.inc` in both NAV and SCR on purpose: NAV's
tick reads `nv_cosq`, `nv_atan`, `nv_ease` DS-relative. The byte search
agrees with the include table (NAV/SCR 4,021 bytes of identical runs,
FLT/SHL 2,226, FLT/STN 1,626) and finds the one exact duplicate in DATA:
**the cargo pod's model, 559 bytes, both in R3D's own models
(`rrmdl_pod`, `RRMDL_POD`) and in the PROPS (id 29)** - 19.10 says the pod
is always R3D's own, so the PROPS' copy is dead unless a system record
names prop 29 (to verify before removing it).

## Part B - savings with NO user-visible change

Each: bytes off the claim (in the carve's whole KB), where it applies, what
it costs at run time, the effort and the files, the risk, and whether it
meets the station split or the sim work in flight.

### B1. SHL's black-box buffer laid over SHL's title-only bss - **6KB, MEASURED**

`sh_sbuf` (7,024 bytes) is the `.RRC` file image F9 builds out of STATE's
ring and writes; it is live only from F9 to its write, and F9 is a flying
row's key. The block from `sh_nst` to `sh_ncell` (6,194 bytes: NEW RUN's
pages' state and grid, the pages engine's caches, the run's colour tables)
is live only on the title's and RESULT's pages, which no flying row draws.
**Proved by an experiment build** (`sh_sbuf` made an `equ` at the block's
16-aligned start, the bss extended to cover the longer of the two): SHL's
bss **15,244 -> 9,054** (-6,190), its need 49,239 -> 43,049, **slot M1 49
-> 43KB**. The image is byte for byte the same.

- Run time: nothing (two names at one address).
- Effort: small - `rrshl.asm`'s bss block, and one rule (below).
- **Risk: kern_mega's deferred write.** In a real-mode bracket on
  kern_mega, F9's write is DEFERRED to the door (`RRSV_DEFER`), and the run
  can reach RESULT (whose pages would overwrite the buffer) before that
  door. Fix: on kern_mega an F9 that is deferred asks for the return door at
  once (the bytes written there, then the bracket again) - visible as a door
  on F9, on kern_mega only; or SHL refuses to open a page while a deferred
  write is pending. Also to verify: no flying row draws a page (LEAVE? and
  the notes are the message line's, SCENE's).
- Conflicts: none with the station split; SHL is not in the sim work.

### B2. One carve row for everything that depends on the ADAPTER - **8KB, exact arithmetic on MEASURED needs**

Slot V, slot W2, COMPOSE, the pilot store and the composer's home are each
sized for their own worst adapter (A.2). Made ONE `OP_ZERO` row - "the
adapter's block" - and cut into the five segments AT THE DOOR, when the
adapter is known (the door already picks the alternates there), each
machine needs only its own sum:

| | CGA | VGA, EGA | lone Hercules | Hercules + colour |
|---|---:|---:|---:|---:|
| V + W2 + COMPOSE + pilot store + composer's home | 92,734 | 100,522 | 87,675 | **101,910** |

The block is the largest, 101,910 bytes -> **100KB against the 108KB the
five rows carve today: -8KB.** (The canvas a composition paints into on CGA
and VGA is counted: it is what makes VGA nearly bind.) Hercules beside a
colour card - the owner's 5150 - is the machine that binds.

- Run time: nothing. A segment is a segment: every module gets its segment
  from `rr_segd` as today; on kern_mega `OSAPI_SEG` `SEG_SUB` derives each
  (as the groups' reads already do), with its paragraph in `rr_rlist` for a
  real-mode bracket.
- At a door that moves the window to another adapter (rare; it already
  re-reads the alternates there): the block is re-cut, so the pilot store
  must be expanded again - which today means the DATA group (landing in the
  shell half's block, so the shell half is re-read too: 2 more group reads
  at that door), or better a small part per adapter read on its own.
- Effort: large - the spine's carve and `rr_segs`, `rr_srow`, `rr_rlist`,
  the debug block's slot words, `rrbudget.py` (`CARVE`, the layout),
  `t_regulus_budget`, `regulusmods`/`regulusmega`.
- Risk: medium (every segment of five changes where it comes from; each
  adapter has to be booted).
- Conflicts: none with STN; none with FLT.

### B3. The topic store kept PACKED, a topic decoded at a screen's open - **6KB, MEASURED compression**

The store holds six topics unpacked (21,712). Every reader but one takes a
topic WHOLE into the window at a mode set or `RRSV_TOPIC` (`rr_tpcopy`, a
`rep movsw` today); the one that does not, `RRSV_TENTRY` (SCR's scans in a
fight), reads SHIPS. So: SHIPS stays unpacked, the other five are kept
packed and DECODED into the window instead of copied.

| topic | bytes | LZ4 | LZB |
|---|---:|---:|---:|
| TUTOR | 2,404 | 1,847 | 1,497 |
| STORY | 2,815 | 2,144 | 1,716 |
| STATION | 550 | 495 | 418 |
| HAILS | 8,094 | 4,634 | 3,728 |
| PARLEY | 2,995 | 2,089 | 1,695 |
| SHIPS (kept unpacked) | 4,816 | - | - |
| **the store** | **21,712 -> 22KB** | **16,225 -> 16KB (-6KB)** | **13,870 -> 14KB (-8KB)** |

- Run time: at a talk's, a page's or the title's open, a decode instead of
  a copy: HAILS, the largest, ~8,094 x 50.6 = 410k cycles, **~86 ms
  PREDICTED** on the 5150, against a copy's ~10 ms. Not on the frame path;
  inside a screen opening that already takes a mode set or a talk's
  set-up. A scan in a fight is unchanged.
- The decoder must run inside a real-mode bracket on kern_mega (where
  `rr_tpcopy` runs today), so the spine carries its own (LZ4: ~150 bytes,
  counted above as noise; LZB more).
- Effort: small-medium - `rrgroup.py` (a topic member's stream kept as
  it is rather than expanded: a new member kind), `rrbudget.py`'s store
  size, the spine's `rr_tpcopy`. Readers unchanged.
- Risk: low. Conflicts: none (STN still reads the window).

### B4. MODELS sized to what it holds - **4KB, exact arithmetic**

MODELS is laid out by hand (`RRP_OFF` 17,408, `RRP_KB` 23, `RR_ARTB_KB` 5)
and is at 45KB. What it holds: the window/save-under region needs to
`RRK_WIN` + `RRK_MAX` = 14,848 (the save-under needs 7,168 + 6,912 =
14,080, A.4); the PROPS 21,991 with no loader's room (a group member,
A.4); the art buffer the worst stream + its key, 4,734. **14,848 + 21,991
+ 4,734 = 41,573 -> 41KB, -4KB.** Derived the way the slots are (2.1), so a
new prop or a longer topic grows it again by itself.

- Run time: nothing.
- Effort: small - `RRP_OFF` and `RR_ARTB_OFF` generated into
  `rrlayout.inc` (they are contract offsets: R3D, VID and the spine
  reassemble; an `RR_ABI` bump), `RRP_KB`, `rrbudget --props`.
- Risk: low. Conflicts: none.

### B5. Slot X1's empty row - **1KB, exact**

A release package carves X1 at `OP_ZERO`'s least, 1KB, for nothing (DBG is
a debug package's). Drop the row from the release part table (the spine
names rows through `rr_srow` and `RR_ROW_*`), as X2's was at `RR_ABI` 108.
Effort small; risk low; no conflict.

### B6. NAV and SCR as ONE module - **~4KB, ESTIMATED**

NAV and SCR are always loaded together (every row naming one names the
other) and split only because they once grew; their duplicated source is
~4.7KB (A.5) plus a second header and verb dispatch. One module would be
~51.7KB of a 64KB segment (inside the 40KB WATCH: it is a call to make with
the owner, since it brings that segment nearer its limit) and one slot:
27 + 29 = 56KB -> 52KB. The tick keeps its DS-relative tables (there is
one copy and it is the module's own). The disk gains too (SCR's delta
against NAV disappears with SCR). Effort large (the rows name one slot,
SCR's FRAME becomes a verb of NAV's, `RR_NSLOT`, the tools); risk medium;
**conflicts with the sim work only where NAV is touched**.

A smaller form, if the merge is not wanted: the NON-tick part of
`rrnav.inc` (the strings `nv_rftext`, `nv_prompt`, `nv_iatext`, `nv_kname`,
`nv_fname`, the galaxy-scan tables) moved into the TEXT member and read
through ES by both, ~1-1.5KB, off the tick.

### B7. The attract demo's recording kept packed - **~2KB, MEASURED compression**

`sh_rrc` is 2,775 bytes of SHL's image, used only by the attract demo; LZ4
packs it to 953. Decoded at the demo's start into B1's union (dead in the
demo) - which costs F9 during the demo, if it is allowed there. After B1,
SHL's need 43,049 - 1,822 + ~150 of decoder = ~41,380 -> **M1 41KB**.
Effort small; risk low; the decode is ~140k cycles (~30 ms) at the demo's
start.

### B8. Small items (not counted in the total)

- The PROPS' copy of the pod (559 bytes, A.5) if prop 29 is never named.
- The ART's per-adapter blank portraits (`RRA_BLANKP`, three adapters'),
  moved into each adapter's pilot store as its id 0: a few hundred bytes of
  TABLES, a KB only if TABLES' ART then fits 7KB.
- One carve row per GROUP's block (W1 M2 M3, M1 S M4) recovers the KB
  rounding between its slots: 0-1KB today.
- STATE: `RRRN_WORK` (generation) and `RRRN_STAGE` (a lane) are never live
  together (to verify: is a system generated in a lane?), 512 bytes - but
  STATE is 70 bytes from its KB line, so it buys nothing until STATE grows.
- `rr_sav`'s 340 zero bytes a record (A.4): ~2KB, but the record was
  doubled for growth at `RR_ABI` 113; C1 is the better lever.
- STN: `st_psv` (2,784, CGA only) could use COMPOSE's frame, which no
  station row draws (R3D makes its view whole on the way out) - to verify,
  and for the station split to weigh, not for now.

**Not proposed (looked at and refused)**: the PROPS kept packed per blob
(21,638 -> 16,449, -5KB) - a prop is decoded at its first frame, which
would add ~36k cycles to a frame that already costs 60-75k (11.6): a
slower frame. FLT's six unrolled turns (2.4KB), R3D's span buffers, VID's
scanner save: frame path, bought for speed. Code that runs once at launch
in the spine (the parts standard's launch half, ~1.3KB): the kernel zeroes
a package's bss at load, so it cannot be overlapped by bss.

### B total

| item | KB | |
|---|---:|---|
| B1 SHL bss union | 6 | measured (experiment build) |
| B2 the adapter's block | 8 | arithmetic on measured needs |
| B3 topics packed (LZ4) | 6 | measured compression (8 with LZB) |
| B4 MODELS derived | 4 | arithmetic on measured sizes |
| B5 X1's row | 1 | exact |
| B6 NAV + SCR one module | 4 | ESTIMATED |
| B7 the demo's recording packed | 2 | measured compression, KB estimated |
| **Part B** | **31** | 25 measured / exact, 6 estimated |

## Part C - what could be UNLOADED without a disk read during a run

### C.0 What touches the disk TODAY

| moment | reads and writes (int 13h calls; ~400 ms each on the target) |
|---|---|
| launch | the package, REGULUS.CFG, REGULUS.SAV whole: 2 reads, 18 sectors (2.3) |
| the first door (Enter at the window) | ~29 calls, ~334 sectors, ~16.3 s: the alternates and their bases, the three groups, the composer (7.6.6) |
| a later door | none - unless the window moved to another adapter (the alternates again) |
| a return door (a miss) | the missed group/part: 2-3 calls, 2.8-4.1 s with the desktop shown between brackets |
| **a run's start** (NEW RUN, CONTINUE) | **none** (18.22.1: no save at the start; CONTINUE reads `rr_sav` in RAM; the composition is CPU, 1.3-3.3 s) |
| **in a run** | **LEAVE (undocking) saves** (a write: ~2 calls with the FAT and directory, 2.3); **F10** (the same); **F9** (the black box: a write); **Esc** (save, then the title); **death, REGULUS** (END: a write). Docking, buying, jumps, lanes, arrivals, the map, scans, hails, trading: **nothing** |
| the window's exit | REGULUS.CFG |

So the only disk moments inside a run are WRITES at LEAVE, F10, F9 and the
run's end. A read inside a bracket is not allowed (6.3) except as a kern_big
PREFETCH (the precedent: `rr_ckstn`, `RR_ABI` 70-86); on kern_mega a read
there is a return door. "Riding" one of those writes on kern_big adds the
read's own calls (~1-2, ~0.4-0.8 s) while the drive is already turning.

### C.1 The table

| item | freed | dropped | comes back | its cost when it comes back | what the user notices | off the claim |
|---|---:|---|---|---|---|---:|
| **C1 the other eight save slots** (`rr_sav` keeps the CHOSEN slot whole and every slot's 162-byte head for the title's box) | 6,734 | for good | never: CONTINUE reads its slot | 1 read at CONTINUE (~0.4-0.5 s, a run's start); NEW RUN and DELETE read nothing; kern_mega writes the slot (`OSAPI_FILE_WRITE_AT` at the door) instead of the whole file | CONTINUE ~0.5 s longer | **6KB** (spine 23,344 -> ~16,600) |
| **C2 SHL's title half** (`rrshlnr`, `rrtitle`, `rrnewrun`, `sh_rrc`, front screen and SETUP code: ~18KB) | ~18KB in a run | at a run's entry | at the run's end, riding the END / Esc save | kern_big: +1-2 calls (~0.4-0.8 s) after the save, in the bracket; kern_mega: a return door (2.8-4.1 s) | RESULT / the title ~0.5 s later | 0 by itself; **~10KB** if the title half lives in M4 (or M2+M3) at the title - all three are DEAD there - at the price of reading that half back at the run's entry (+2-3 s) and a floor: M1 must still hold the first door's R3DH base (32,737) |
| **C3a the composer's home** kept, but counted FREE in a run | 18,432 in a run | at the run's entry (after it composes) | at a HULL PURCHASE, read at LEAVE riding its save | kern_big +2 calls (~0.8 s) at that LEAVE, then the composition (1.3-3.3 s, as today); kern_mega: a return door | the undock after buying a hull is ~1 s longer | 0 by itself: room for a future in-run module |
| **C3b no composer: the 24 cockpits PRE-COMPOSED on the host**, the run's one read into the art buffer | the whole home | for good | at a run's entry, a demo's, a SETUP flight's and a hull purchase's LEAVE | kern_big: 1 read (~0.4 s) INSTEAD of the 1.3-3.3 s composition - **faster**; kern_mega: a return door at a run's entry (~3-4 s, the desktop between brackets) | kern_big: the run starts sooner; kern_mega: a door at the run's start | **18KB**, and +32KB on the disk (24 streams LZB-packed 48,167 against the composers' 16,158: 275 -> ~307 of 354 clusters) |
| C4 the five player cards not chosen (pilot store) | 2.6KB (Hercules) - 3.9KB (mode 0Dh) | at a run's entry | at the title (a small part per adapter) | 1 call at the title | nothing | ~2KB with B2 (the store's slot fixed for "the chosen card") |
| C5 TUTOR and STORY after the intro (topic store) | 5,219 raw / 3,213 LZB | when `RRRN_INTRO` is done | at the title | 1 call at the title | nothing | room in the store only |
| C6 the galaxy generator (`rrgalg.inc`, NAV) | 3,127 | after the run's generation | the next run's start (the flight half re-read) | ~3 s at the start: **not worth it** for 3KB | - | 0 |

C1 and C3b are the two that take bytes off the claim by themselves. C2 is
the largest freed DURING a run, and the one that ties to a planned module
(GAL, OUT, MIS are planned for slot M1 beside SHL, 7.4: they could take the
title half's room in a run instead of a slot of their own). C3a and C3b are
alternatives.

**Part C total off the claim: C1 6 + C2 10 + C3b 18 = 34KB** (C1 and C3b
by arithmetic on measured sizes; C2's 10KB ESTIMATED from the include spans
and the M1 floor). **Freed in a run without shrinking the claim: C2 ~18KB,
C3a 18KB (if C3b is not taken), C4 and C5 ~5-8KB.**

## Part D - the recommendation

### D.1 Ranked by KB per effort

| rank | item | KB | effort | measured? | meets the in-flight work? |
|---:|---|---:|---|---|---|
| 1 | B1 SHL's black-box buffer over its title bss | 6 | small | measured | no |
| 2 | B4 MODELS derived | 4 | small | exact | no |
| 3 | B3 topics packed | 6 (8 LZB) | small-medium | measured | no |
| 4 | B5 X1's row | 1 | small | exact | no |
| 5 | B7 the demo's recording packed | 2 | small | measured / est. | no |
| 6 | C1 the chosen save slot and the heads | 6 | medium | arithmetic | no |
| 7 | B2 the adapter's block | 8 | large | arithmetic | no |
| 8 | C3b pre-composed cockpits | 18 | medium-large | arithmetic | no (VID reads the art buffer as before) |
| 9 | B6 NAV + SCR one module | 4 | large | estimated | yes: NAV (sim work) |
| 10 | C2 the title half out of M1 | 10 (18 in a run) | large | estimated | yes, if it lives in M4 (station split) |

### D.2 An order that does not collide

1. **Now, beside the station split**: B1, B4, B5, B7 (SHL, the spine,
   `rrbudget.py`, the MODELS offsets) - **13KB**, none touching STN or FLT.
2. **Then**: B3 (`rrgroup.py`, the spine's topic copy) and C1 (the spine's
   save slots, SHL's title box) - **12KB more**.
3. **After the station split lands**: B2 (the carve) and C3b if the owner
   accepts the disk cost and kern_mega's door at a run's start - **26KB**.
4. **After the sim work**: B6, and C2 only with a module waiting for the
   room.

### D.3 Totals

- **Part B alone: about 31KB** (25 MEASURED or exact, 6 ESTIMATED):
  headroom **46 -> ~77KB**.
- **With Part C's claim-shrinking items (C1, C2, C3b): about 65KB**:
  headroom **~111KB**, at the price of +0.5 s at CONTINUE, +2-3 s at a
  run's entry and +0.5 s at its end (C2), a door at a run's start on
  kern_mega (C3b) and 32 more clusters of the 360KB disk (C3b).
- **The first three to do**: B1 (6KB, a small edit to SHL's bss, proved),
  B4 (4KB, MODELS derived like the slots already are) and B3 (6KB, the
  topics kept packed) - 16KB with no change anyone can see or time.

### D.4 What was not done

No row of the suite was run and no emulator was booted: `RRI_FREE` and the
door times are the spec's, not re-measured. The B1 experiment proved bytes,
not behaviour. B2, B3, C1 and C3b are sized by arithmetic on this build's
measured members, not built.
