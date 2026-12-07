# REGULUS RUN - the overall plan

**Status (re-synced 2026-12-07, at `6ac33bb75`, `RR_ABI` 36, `RR_SIMVER`
21): Phases 0 to 3 are BUILT and playable, each with open remainders;
Phases 4 to 8 are PROPOSED and not started.** *Where we are* and *Owed*,
just below, are the state of the game today; sections 1 to 16 are the plan
as written on 2026-12-05, corrected in place where it is now built or was
decided differently (each correction names the REGULUS-SPEC section that is
now the authority). What is still future in them is future, and is being
reviewed with the owner separately: this re-sync changes no future design.

This is the plan for the whole game. Its phase plans:
[REGULUS-COMBAT-PLAN.md](REGULUS-COMBAT-PLAN.md) (Phases 0 and 1, space
combat and the 3D engine), [REGULUS-NAV-PLAN.md](REGULUS-NAV-PLAN.md)
(Phase 2, systems and subspace), [REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md)
(Phase 3, system generation, the galaxy and the run) and the model catalogue
[REGULUS-PROPS.md](REGULUS-PROPS.md). They are plans, not contracts: the
contract is [../REGULUS-SPEC.md](../REGULUS-SPEC.md) (cited `SPEC n`), and
where a plan and the SPEC differ the SPEC is right. The diary is
[../HOW-REGULUS-WAS-BUILT.md](../HOW-REGULUS-WAS-BUILT.md).

Every figure in this document is one of three kinds and says which:
**measured** (quoted from a section of SPEC.md or a plan that measured it on
MartyPC's 4.77 MHz 8088), **predicted** (arithmetic from those figures, not
yet run), or **a budget** (a limit we choose and gate). Nothing anywhere in
this game has been measured on a real 5150 yet: "measured" means MartyPC's
cycle counter (or QEMU, Bochs, 86Box where it says so).

---

## Where we are (2026-12-07)

### What is built and playable today

From the desktop, `REGULUS.O88` on its own disk (`make regulusdisk`), on
Hercules, CGA, and VGA or EGA in sixteen colours (mode 0Dh), on kern_big
and on kern_mega (where Phases 2 and 3 have run only in part: *Owed*);
kern_small refuses at launch in words (`Needs kern_big or mega`):

- **The title** (SPEC 15): the three ships turning, the title song, the
  RUN row (`C CONTINUE   N NEW RUN`), O for the OPTIONS page (F1-F3), the
  attract demo after 20 s (a recorded Skirmish fight).
- **Skirmish** (Phase 1, SPEC 12, 15): pick your ship, the enemy and an
  area; one enemy, up to four backdrops with one in view, beams and bolts
  that are seen to miss, a tracking missile and flares, shields and hull,
  the hit flash, an explosion that leaves a debris field, a result. The
  cockpit (SPEC 13): instruments, portraits that glance, grimace and speak,
  taunts and comms on the message line, S scans the enemy.
- **A system** (Phase 2, SPEC 17): the authored KESTREL, or `SYS <seed>`
  from SETUP's area row (SPEC 18.10). Points of interest you fly between by
  SUBSPACE jumps (N the overlay, Tab, J; 4-10 s; the jump can be
  intercepted and escaped); planets with a lit phase, stations you approach
  and dock at (a placeholder screen), belts, beacons, wrecks and lanegates
  drawn as props (SPEC 11.6); the system map (M), scans and hails in two
  panel forms (SPEC 17.12).
- **Generated systems** (Phase 3 stage 1, SPEC 18.1-18.16): a system from
  a 16-bit seed, held to KESTREL's proofs, with generated names and panel
  text and stations chosen among the props (SPEC 18.7).
- **NEW RUN** (SPEC 18.17): a generated galaxy of 26-30 systems from a
  16-bit seed, home at the left edge, REGULUS at the right.
- **Gates that lead to their own system** (SPEC 18.25.1): one lanegate per
  lane, placed and facing along the lane's bearing; flying through the ring
  enters that lane. **The lane** (SPEC 18.20, 18.25.2, 18.25.5): 6-9 s in a
  bending tunnel of squares with a clean entrance and exit, the `lane`
  song, while the destination system is generated in slices. **The
  arrival** at the far system's gate, behind you.
- **The galaxy map** (G; SPEC 18.19): for PLANNING only - every node and
  lane, scans for where you are, your neighbours and what you visited.
- **The run's save** (SPEC 18.22): `SYSTEM\APPDATA\REGULUS.RUN` v2 (172
  bytes: the run, the ship record, META), written on Esc and on F10;
  CONTINUE restores the system and the ship. **Death** ends the run in the
  save and pays the **META** store its merit (`10 x systems + 5 x lanes + 3
  x kills + 100 for REGULUS`); merit buys nothing yet (Phase 6).
  **REGULUS**, reached by real lanes, is a win stub on RESULT.
- **Sound and songs** (SPEC 14): the PC speaker or AdLib (through
  `SOUND.DRV`), effects and eleven pieces - the songs `title`, `combat`,
  `system`, `jump`, `lane`, `station` and the stings `arrive`,
  `intercept`, `hail`, `victory`, `death` (`apps/regulus/music/*.rrs`,
  compiled by `tools/rrsong.py`).
- **For the developer**: the black box (F9 writes `FLIGHTnn.RRC`, which
  `rrsim.py play` replays tick for tick), the debugger overlay (Shift+F10,
  SPEC 16), the debug block and mailbox (`rrprobe.py`, SPEC 9).

### Each phase's real state

| phase | state (2026-12-07) | open remainders (all in *Owed* below) |
|---|---|---|
| **0 Foundations** | **BUILT.** The spine, the module ABI, slots, the budget gate, VID on four adapters, the debug block, `rrprobe`, K2 (`op_into`, `apps/os88pinto.inc`), K3a (`fea3325f8`) | REC (slot X2) never built - the recorder lives in FLT (SPEC 15.4); K1 not built as a shared tool; the EGA path never run on an EGA |
| **1 Combat** | **BUILT** (combat plan Waves 0-5 and 7): Skirmish, sound, the black box, DBG | Wave 6, the final pass; the frame-rate acceptance not met with a backdrop (below); locked playback, the script file and `RRBENCH.TXT` not built; the manual |
| **2 Areas and subspace** | **BUILT** (nav plan N0-N7); N8 MEASURED and its waste fixed (SPEC 17.9.4) | the N8 design levers undecided; the dock's launch; kern_mega's session |
| **3 Galaxy and the run** | **BUILT** (galaxy plan G0-G7, the owner's three of 2026-12-07, the follow-ups) | G-S5's guest half; G-S12's memorial; G8's pass |
| 4 Stations | not started (a docking STUB exists: SPEC 17.10) | - |
| 5 Missions and story | not started (REGULUS is a stub) | - |
| 6 Meta | the META STORE and the award exist (SPEC 18.22); nothing spends merit | - |
| 7 Tier B | not started | - |
| 8 Surface | undecided | - |

### The numbers that changed the plan's assumptions

**Memory: the model is the build's, not this plan's** (SPEC 2, 7.4; the
owner, 2026-12-07: *"Take what it needs, only, and when we need more, grow
it - and if we start getting close to a 'this 64k segment is actually
getting full and it NEEDs to be 64k' then we plan how to break it up ahead
of time."*). This replaces 4.3's fixed slot budgets, its 448KB ceiling,
4.2's 12KB spine gate and 4.6's 75%/90% lines:

- **Every slot is DERIVED** at each build from its largest occupant, rounded
  up to a KB (`rrbudget.py --emit` writes `rrlayout.inc`); a module that
  grows gets a bigger slot at the next build and the launch claim moves
  with it. The shared segments stay hand-sized (STATE 10KB, SCENE 2,
  COMPOSE 16, TABLES 8, MODELS 28).
- **The PIN modules live in their slots** across doors (VID or its
  alternates, FLT, SND, SHL and, since `RR_ABI` 36, R3D's four builds);
  the module cache holds only the KEEP modules (NAV, SCR, DBG).
- **The gate fails only at a real limit** (a 64KB segment, the ceiling),
  and WATCHES anything past 40KB of a segment so a split can be planned.
- **Today, measured by the build** (`make regulus`, `RR_ABI` 36): slots
  140KB (the largest occupant R3DK at 35,647 bytes, under the WATCH line),
  shared segments 64KB, the cache 38 + 1KB: **a launch claim of 243KB plus
  a 10KB spine (9,842 bytes) = 253KB of the 454KB ceiling, 201KB of
  headroom.** The ceiling is MEASURED free heap (504KB on 640KB kern_big
  with four drivers) less 18KB for the four read-ahead chunks the door
  commands and a 32KB margin (SPEC 2.3). Free heap at the door on
  MartyPC's 640KB machines, measured at `RR_ABI` 34: 274.5KB (125 at
  `RR_ABI` 31).

**The frame rate against pillar 1's "about 15 fps"** (a budget of 318k
cycles a frame at 15 fps on CGA and VGA, 398k at 12 on Hercules; all
MEASURED, MartyPC, mean frame unless said; frames a second are 4.77M / the
mean):

| scene | Hercules | CGA | VGA | verdict |
|---|---|---|---|---|
| Skirmish bad scene, no backdrop (SPEC 6.5, `74d9dd556`) | 365k, 13.1 fps | 325k, 14.7 | 294k, 16.2 | meets on Hercules and VGA; CGA 2% short |
| Skirmish bad scene, a planet | 414k, 11.5 | 367k, 13.0 | 332k, 14.4 | **misses** everywhere |
| Skirmish bad scene, a nebula | 444k, 10.7 | 396k, 12.1 | 359k, 13.3 | **misses** everywhere |
| A, the overlay, turning (SPEC 17.9.4) | 254k, 18.8 | 263k, 18.2 | 240k, 19.9 | meets at the mean; the worst tenth is over (401-481k) |
| B, the jump's streaks | 250k, 19.1 | 260k, 18.4 | 238k, 20.1 | meets |
| B, the jump's growing disc | 380k, 12.6 | 326k, 14.6 | 290k, 16.5 | CGA short |
| C, arrived at a planet | 421k, 11.3 | 359k, 13.3 | 302k, 15.8 | VGA only |
| D, the dock approach | 435k, 11.0 | 377k, 12.7 | 366k, 13.0 | **misses** |
| E, a fight in a system before a planet | 714k, 6.7 | 597k, 8.0 | 514k, 9.3 | **misses by half**; no three levers fit it (SPEC 17.9.3) |
| F, the debris field near | 470k, 10.2 | 411k, 11.6 | 346k, 13.8 | **misses** |
| G, the viewfinder's first two frames | 934k (1.6M worst) | 798k (1.4M) | 854k (1.5M) | a one-off of over a million cycles |
| G, the viewfinder turning a prop | 272k, 17.5 | 221k, 21.6 | 211k, 22.6 | meets |
| the lane's tunnel (SPEC 18.21) | 174-193k | 225-246k | 156-175k | meets (19-31 fps), every frame in budget |
| the gate passage (SPEC 11.3.3.1, mean / worst tenth) | 559k / 1,190k | 487k / 966k | 424k / 815k | **about 5 fps** for the second or two of a passage (the owner: *"Its still fine as it is, probably"*) |

The later re-takes (the eye-line turn, 11.3.4; R3D resident, 7.4; the lane,
18.21) moved the seven scenes by a few thousand cycles at most. So pillar 1
holds for the OPEN-SPACE frames (the overlay, the jump, the lane, the
viewfinder) and is **not met wherever a large body and a ship or a station
fill the view** - which is the decision 17.9.3 leaves the owner (the design
levers, *Owed* below).

**Door times** (MEASURED, MartyPC's 5150 twins and the XT's VGA, the 360KB
disk, `RR_ABI` 36, SPEC 7.4): the first door (Enter at the window to the
title's first frame) **12.2-12.5 s**, nine part reads; a later door **1.5-2.5
s**, no disk; a return door (a module evicted and read back) **3.0-4.0 s**.
NEW RUN's galaxy: **1.35 s** for a two-attempt galaxy, about 0.86 s
predicted for a one-attempt one (SPEC 18.18; the plan had predicted 0.19
s). A run's save 0.3 s in place, 1.2 s the first time; its load 0.4 s
(SPEC 18.22).

**Disk** (MEASURED, `make regulusdisk`, 2026-12-07): `REGULUS.O88` is
184,501 bytes (the spine, 13 module parts, the ART, the panel TEXT and the
PROPS, every part LZ4-packed), **184 of the 360KB disk's 354 clusters**. No
data pack (`*.RRD`) ships: KESTREL rides in NAV's image and every other
system is generated (SPEC 17.13, galaxy plan 3.10).

*Later the same day the file was 221,192 bytes, 220 of 354 clusters; the
disk and RAM study of that tree - the parts by packed size, the renderers as
one build plus deltas (-48KB measured), the module cache held twice, and the
forecast against 360KB and the 454KB ceiling - is
[docs/reports/REGULUS-DISK-RAM-2026-12-07.md](../reports/REGULUS-DISK-RAM-2026-12-07.md).*

*`RR_ABI` 49 (2026-12-07) built its #1, #2 and #3 and more (SPEC 7.5): R3D's
and VID's other builds and SCR ship as listing-aligned DELTAS (VIDC, VP
against VIDH; R3DC, R3DP, R3DH against R3D; SCR against NAV), NAV and SCR
are PIN, and DBG is in a debug package only (`make regulusdebug`).
`REGULUS.O88` 223,788 -> 163,228 bytes, **222 -> 163 of the 360KB disk's
354 clusters**; the launch claim and the spine 314 -> 275KB.*

## Owed (2026-12-07)

Everything the five plans, the SPEC and the diary's latest entries leave
open, deduplicated, each with where it is written. This is the list the
owner reviews next; it is NOT a plan and orders nothing.

### Performance

- **The N8 design levers**, none pulled: interlace by default, the planet
  ceiling 900, `BIG_SCALE`, the body held at the fight band's ceiling in
  contact (scene E fits no three levers), NAV's marks on alternate frames,
  the face set-up (SPEC 17.9.3's lever table, 17.9.4; nav plan 10.3, N8).
- **The Skirmish bad scene with a backdrop** misses 12/15 fps on every
  adapter (SPEC 6.5); its next levers are 6.5's (the declined gunship
  economy among them).
- **The viewfinder's opening frame**: 1.4-1.6M cycles; more wants a view
  not drawn whole when it opens - "a design question, not waste" (SPEC
  17.9.4).
- **The prop conversion frame**: a prop's first frame converts it into
  R3D's guest slot, ~170-325k cycles when S opens the viewfinder on it,
  60-75k at an arrival; moving it earlier needs the model id before any
  packet names it, an `RR_ABI` step (SPEC 17.9.4, 11.6).
- **The gate passage**: 0.72-0.98M cycles a frame on CGA, ~5 fps for a
  second or two; accepted for now; old-minus-new erasing and span coherence
  weighed and not built (SPEC 11.3.3, 11.3.3.1; diary 2026-12-07).
- **The eye-line turn's cost**: 3.75k cycles an object (2.9k average in a
  fight) against the 1.5k the owner had in mind, which is under the floor
  of an exact turn - accepted, pending the owner (SPEC 11.3.4).
- **The debris field near**: 24.5k on CGA against a 20k target, accepted
  (galaxy plan 13.5; SPEC 12.10.7).
- **The worst tick**: the owner accepted "~14.2k" against a 13,000 budget,
  but that was a model that saw only the fighter; the honest worst is
  15,984 in the model and ~20,400 MEASURED on the guest (SPEC 12.5.3) - the
  acceptance was given for a smaller number.
- **COMPOSE per machine**: weighed, not built - 15KB of free heap on VGA,
  EGA and a lone Hercules, nothing under the ceiling (SPEC 2.2.1).
- **NAV's and SCR's tables held twice** (`rrnav.inc`, 2,085 bytes): left,
  because a shared copy puts a segment override in NAV's tick (SPEC 2.2).

### Presentation and features

- **The demo inside the title's view** (SPEC 15.9.4): the owner, *"Demo in
  the view leaves the player not needing to press a key just to get back
  to the menu; record it as an option for later, we may do it or not."*
  Not built: the demo is the cockpit's, as before.
- **The front screen's open costs 519 / 726 / 691 ms** (CGA / Hercules /
  VGA) against 235 / 377 / 214 before Layout A: most of its 268-310 cells
  are runs of one or two; the lever is a run of several attributes built
  and written once a scanline (SPEC 15.9.5, ~400 bytes, predicted ~300 ms).
  And on a lone Hercules the idle title is 6.8k cycles a frame dearer than
  the ship alone (the dust's four boxes; SPEC 11.3.5's per-band union).

- **The attract demo plays a recorded Skirmish fight**, not a system or a
  generated system: G-S5's guest half (galaxy plan G-S5; SPEC 15.3).
- **The memorial**: META's award is a `MERIT +n` line on RESULT; the stub
  META screen G-S12 asked for is not built (galaxy plan G-S12, SPEC 18.22).
- **The dock's launch**: leaving the dock screen does not move the ship
  (`LAUNCH_HU`, NOT built: SPEC 17.10, 17.16; nav plan S9). The owner: a
  normal station will probably be a menu in the viewscreen (16.1 below).
- **A choice's outcome that changes the run** (the hail's options are data
  with no effect yet; SPEC 17.16, 17.12).
- **The galaxy map on Hercules has no KNOWN SYSTEMS column**, and VGA's map
  has no tier colours (galaxy plan 5.1; SPEC 18.19: *"the plan's tier
  colours are not built"*).
- **The spool's destination marker** while the overlay is off: proposed,
  not built (diary, the owner's eleven).
- **Salvage, loot records, the cargo pod and towing**: specified, NOT built
  (SPEC 12.10.4; 9 below); the cargo canister's draw room is checked (diary,
  the debris field as wreckage).
- **Five props shipped and drawn by nothing**: freighter, lancer, corvette
  and pod (no traffic, no new enemies, no cargo) and rock3 (over the cost
  ceiling, as rock1 is outside KESTREL) - 2,754 bytes of the PROPS part
  (REGULUS-PROPS 1, 8).
- **The joystick** (section 3): not built.
- **The keyboard layout** is to be reworked later (the owner, galaxy plan
  13.5); F9 is the recording's save and F10 the run's until then.
- **The manual page** (combat plan Wave 6; Phase 6).
- **Locked playback, the debug script file `REGULUS.DBS` and its
  `RRBENCH.TXT`, the frame dump beside a saved flight**: planned (6.2, 6.3,
  7), not built; DBG has two mailbox commands of its own (SPEC 16.3).

### Housekeeping

- **R3D and rrrender disagree on one respawned dust particle** after a
  YAW of -1800 or -2600 on the Hercules' 448 x 208 view from one dust state,
  with no new flag (found by `rrexact ... keep`, 2026-12-07; the packets
  are reproducible: SPEC 11.3.5). Not investigated.
- **`rrship.box_lines`** no longer describes the guest's card (SPEC 15.9.1:
  `rrtitle.licence_lines` does); remove it at the merge.

- **`rrsongguest.py modes` FAILS**: its expectations predate a mailbox
  `SYSTEM` that brings an interception and the doors of 7.4; nobody has
  reconciled it (SPEC 14.6; diary 2026-12-07).
- **The final pass**: the deduplicated soak union of the regulus rows,
  `test-full`, frame rates, flicker and pacing per adapter - once, before
  the merge (10.1; combat plan Wave 6, nav plan N8, galaxy plan G8).
- **kern_mega's session**: Phase 2 and 3 in a PROTECTED-MODE bracket never
  run; `regulus-lane` never run on kern_mega's disks; `regulusmega` flies
  one poked lane in a real-mode bracket (SPEC 17.15, 18.20, 18.23.5).
- **REC and slot X2**: the slot is 1KB with no module; the recorder lives
  in FLT. Retire the slot or give it a job (SPEC 2, 15.4).
- **K1**, a shared host helper resolving a package's parts' symbols: not
  built; each regulus tool reads its listings itself (section 11).
- **K3a's kernel bytes** on the four budgeted kernels were never reported
  (diary, *What the record does not say*).
- **The D1-D5 decision measurements** are not reported under those names
  (combat plan 2.1; diary).
- **The suite rows named in the plans** (combat plan 11, nav plan 11.1,
  galaxy plan 11.1) were written under other names; the plans' lists are
  stale against `tests/suite.py`'s regulus rows.
- **Diary pictures**: none is in the repository (diary, *Pictures*).
- **Whether `REGULUS.O88` joins `$(SHIPIMGS)`**: the owner's call (13);
  today it is an on-demand disk.

### Never run on real hardware, or never run at all

- **No real 5150, nor any physical machine**, has run any of it; a field
  run is still to be asked for (combat plan 12; docs/FIELD-MACHINES.md).
- **An EGA**: MartyPC models none; its path was run on a VGA (SPEC 8.3).
- **A 286 with 640KB alone** under kern_mega (SPEC 6.3).
- **A miss on a machine whose disk is really out** (K5's prompt, built at
  the door: SPEC 6.1, 17.13).
- **The game on the QEMU machine the ceiling's free heap was measured on**,
  and a mounted hard-disk volume (SPEC 2.3).
- **A whole 15-minute bracket played through** without setting SND's clock
  (diary, the note that hung).

---

## 1. What the game is

**Regulus Run** is a roguelite space game for the IBM 5150. You fly one ship
from a starting system toward Regulus through a galaxy of systems joined by
lanes. You fight, trade, take missions and outfit the ship, making real
trade-offs between weapons, shields, drive, cargo and range. Then you die.
A run's death earns starting perks, hulls and upgrades that let the next run
get further. A short storyline runs through an otherwise open galaxy.

The layers, outermost first:

| layer | what the player does | first built in | as built (2026-12-07) |
|---|---|---|---|
| **Meta** | spends what past runs earned on starting perks, hulls and unlocks | Phase 6 | the META store and its merit award are Phase 3's (SPEC 18.22); spending it is Phase 6, not built |
| **Galaxy** | picks the next system on a lane map; not every system connects | Phase 3 | BUILT (SPEC 18.17-18.25), but the player does not pick on the map: **a gate leads to its own system and the map is for planning** (SPEC 18.25.1) |
| **System** | a 3D space with limited verticality; aims the Subspace drive at a point of interest and jumps | Phase 2 | BUILT (SPEC 17); generated systems from Phase 3 stage 1 (SPEC 18) |
| **Area** | flies near one point of interest: a station, a planet's orbit, a deep-space encounter | Phase 2 | BUILT (SPEC 17.4) |
| **Encounter** | combat with one ship, in front of one backdrop | **Phase 1** | BUILT (SPEC 12) |
| **Station** | docks: trade, outfitting and ship design, missions, story | Phase 4 | a docking STUB: a placeholder screen, no launch (SPEC 17.10). The owner: a normal station is probably a menu in the viewscreen (16.1) |
| **Surface** (undecided) | a second 3D engine for vehicles or station interiors | Phase 8, if at all | undecided; the owner has also named a FIRST-PERSON combat mode lifted from Wire Arena, as a module with its own memory set (16.1) |

### 1.1 The five pillars

1. **About 15 frames a second on a 4.77 MHz 8088**, on Hercules and CGA.
   Clear Skies, the closest existing game, measures 3.5 to 8.0 fps on
   Hercules in flight (SPEC.md 88, *measured*). We get the rest by drawing
   far less, not by drawing faster: at most two major objects, no ground or
   sky, no near-plane clipping, and a partial-screen view.
   *As built:* met in open space and missed where a large body and a ship
   or station fill the view (*Where we are*). "No near-plane clipping" no
   longer holds everywhere: the lanegate's ring is drawn in TRUE
   perspective, clipped by a near plane and the view's sides
   (`RRSOL_PERSP`, SPEC 11.3.3), and every mesh is turned to its eye line
   (SPEC 11.3.4). "At most two major objects" is now the owner's rule of
   ONE big item per area (16.1).
2. **Never out of room.** The program is many segments from the first
   commit, each with a byte budget the build enforces. Growth is a new
   module, never a rescue.
   *As built (`RR_ABI` 34):* no byte budget is kept by hand any more - each
   slot is derived from its occupant and the gate fails only at a real
   limit, warning past 40KB of a segment (SPEC 2.1; *Where we are*).
3. **Deterministic simulation.** The same inputs give the same fight on
   every machine and adapter. Recordings, attract demos, regression tests
   and benchmarks all stand on that.
4. **Debuggable by an agent.** A debug module that is not in the first
   segment, a fixed block a host tool can find without symbols, and a
   command mailbox. *As built:* all three (SPEC 9, 16), and the guest is
   held to a host reference for every rule it runs (`rrsim`, `rrnav`,
   `rrgal`, `rrrender`).
5. **No small coordinate box.** Each layer has its own coordinates and
   explicit transitions between layers. Nothing ever needs one large fine
   coordinate.

---

## 2. What the predecessors teach (all measured, all in this tree)

| lesson | source |
|---|---|
| Everything costs about twice what the instruction count says. An `imul` is ~180 cycles, a memory-operand instruction 25-30, and a polygon has a ~5,000-cycle floor before a pixel is written | SPEC.md 88, the closing frame account |
| Frame cost follows the area that changes. Clear Skies' first Hercules build blitted its whole view: 37 ms of blit and 26 ms of fill out of an 83 ms budget | SPEC.md 88 |
| A banked horizon costs 1.7x a level one because sky and ground refill every row. **We have no horizon** | SPEC.md 88 |
| A cull is worth more than a fill; the remaining levers are content (fewer objects, simpler models, shorter ranges) | SPEC.md 88 |
| Lookup tables lost to `imul` three times, because index arithmetic costs as much as the multiply | SPEC.md 88 |
| Clear Skies reached 61,100 of its 61,440 bytes with 340 free; diagnostic builds no longer fitted. *"The next time Clear Skies runs out, the answer is another part - not another address"* | SPEC.md 88 |
| Wire Arena split its renderer into a part at one segment of 52,609 bytes. The split cost +0.96% of a frame; a far call is ~280 cycles; glue for a frame is ~2,100 cycles. Its renderer part later reached 64,066 bytes anyway | docs/plans/completed/WIREARENA-PARTS-PLAN.md |
| Hot arrays stay in the DS of the code that loops over them. Data crosses a segment boundary by being copied once, not by segment overrides in a loop | the same plan |
| Kernel calls, the bracket and callbacks stay in the primary segment | SPEC.md 20.12.5 (binding) |
| A pixel A/B between two runs of Clear Skies is not reproducible (~900 px of noise), because the scene depends on wall-clock tick phase | docs/plans/SKIES-FRAME-PLAN.md |
| isoTron's seeded rules are mirrored by a host simulator and compared after every round | docs/plans/ISOTRON-PLAN.md |
| RealDMG records a save state plus RLE'd buttons per frame, with an end hash that reports "out of step" | apps/realdmg/rwreplay.inc |

Three of these decide the architecture: budgets per segment from day one
(section 4), a simulation that never reads the wall clock (section 6), and a
frame built from very few primitives (the combat plan).

---

## 3. Target machines and tiers

| tier | machine | video | status |
|---|---|---|---|
| **A** | 8088 4.77 MHz, 640KB, kern_big | **Hercules** 720x348 mono | Phase 1, the hardest and the reference |
| **A** | the same | **CGA** 320x200, 4 colours | Phase 1 |
| **A** | the same, VGA or EGA card | **320x200 in 16 colours**, planar (mode 0Dh), page-flipped | Phase 1, if its measurement holds (below); needs kernel item K3a. *BUILT: D6 held (the planar raster within 4% of CGA's with no copy, SPEC 8.3) and K3a landed (`fea3325f8`); the EGA path has run only on a VGA* |
| **B** | 286 or better | VGA at VGA resolution, 16 colours | Phase 7; the Phase 1 planar renderer at a wider geometry, and kernel item K3b |
| - | 128KB machine, kern_small | - | **refused at launch, in words.** kern_small has no `FSXF_RATE` (SPEC.md 53.2.2) and a 70.5KB heap |
| **A/B** | kern_mega | as above | shipped and correct from Phase 1 (section 12) |

The owner's 5150 has a Hercules **and** a CGA card. On a two-card machine the
Hercules second page is refused (SPEC.md 53.10: it lives at B8000, the colour
card's address), so **both of that machine's adapters are single-page**.
The design therefore does not depend on page flipping anywhere in Tier A.

**Colour is planned at 16 from the start** (the owner's rule: colour added
later ends up as four colours and a few add-ons). So:

- Every model face carries a **material**, never a colour. Art is authored
  against one master palette of 16 roles, **Regulus-16**.
- `tools/rrtables.py` derives each adapter's inks from that one definition:
  a DAC colour on a VGA, the nearest of the fixed 16 on an EGA, a
  two-colour dither on CGA, a dither level on Hercules. CGA and Hercules
  are *reductions* of the 16-colour game, not the game with colour added.
- Planar 16-colour fill is 8 pixels a byte, the cheapest fill of any
  adapter here, and page flipping replaces the blit. *Predicted*, so it is
  measured in Wave 1 (combat plan, D6). **If it does not hold on an 8088**,
  a VGA or EGA in Tier A runs the CGA renderer with a reprogrammed 4-colour
  palette instead, and 16 colours arrive with Tier B. The content is
  16-colour either way. *It held (measured, SPEC 8.3): Tier A's colour is
  sixteen; the fallback was never needed.*

Input: keyboard first; the joystick through `apps/os88joy.inc`
(SPEC.md 137) adds a control and never replaces the keys. Sound: the PC
speaker **and AdLib** from Phase 1, with music where the budget allows
(section 5.1). *As built: the keyboard only - the joystick is not built;
the speaker and AdLib with music on both (SPEC 14). The owner will rework
the key layout later (16.1).*

---

## 4. The segment architecture

This is the part of the plan that exists so that we never write *"it does
not fit"* again.

### 4.1 What the OS gives us

- A package may carry **parts**: separately assembled segments in the same
  `.O88`, loaded eagerly into one claim or lazily on demand
  (SPEC.md 20.12, `apps/os88parts.inc`).
- **Segment 0 owns the identity** (SPEC.md 20.12.5, binding): the entry
  proc, the fullscreen bracket, every kernel call that asks "who is
  calling". Parts are code and data reached by far call.
- A package owns at most `MEM_OWNER_MAX` = 8 heap claims (12 on kern_mega).
  Every lazy part fetched with `op_fetch` is one of them.
- File slots are legal inside the fullscreen bracket (SPEC.md 53.7), so a
  module can be read from disk in the middle of the game.
- One part is at most 65,024 bytes; the eager carve may total 960KB
  (SPEC.md 20.12.11).

### 4.2 The shape: a spine, modules and shared data

```
                       +------------------------------+
   kernel  <---------> |  SPINE  (segment 0, primary) |
   (every OSAPI call)  |  identity, bracket, loop,    |
                       |  module manager, services,   |
                       |  input tap, debug block      |
                       +--+-----+-----+-----+-----+---+
                far call  |     |     |     |     |      (star: modules
                          v     v     v     v     v       never call
                        VID    R3D   FLT   mode   aux     each other)
                                           slot   slot
   shared DATA segments, no code:
     STATE (the run and the meta)   SCENE (sim -> renderer packet)
     COMPOSE (the frame buffer)     TABLES (sine, reciprocals, inks)
     MODELS (ship and station meshes)
```

**The spine** is small and permanent. It holds the package header and
identity, the one fullscreen bracket the whole game runs inside, the frame
loop skeleton, the module manager, the service table, the input sampler with
the recorder's tap, the mode scheduler, and the debug block. **Budget: 12KB
of image plus bss. The build fails at 12KB.** Nothing game-specific goes in
it; if a routine knows what a ship is, it is in the wrong segment.
*As built:* the 12KB gate became 16KB at `RR_ABI` 31 and was retired at 34:
the spine is counted at its own size (9,842 bytes today) and fails only
past its 64KB segment (SPEC 2.1). It also does the run's save
(`RRSV_RUN`, SPEC 18.22) and K5's disk prompt, because both are kernel
calls. The modules are the ones above plus `NAV` (slot M2, SPEC 17.11) and
its screens `SCR` (slot M3, SPEC 17.21); slot X2 (`REC`) has no module:
the recorder is FLT's (SPEC 15.4).

**A module** is one separately assembled part: code plus the private data
its loops run over. It has a standard header, a table of verbs, and its own
byte budget. Modules are loaded into **slots**.

**A shared data segment** has no code. Its layout is one include
(`apps/regulus/rrabi.inc`) assembled into every module that reads it.

### 4.3 Slots, not claims: memory is granted once

*As built: the principle stands - one launch claim, nothing asked of the
kernel after it. The numbers below are the plan's of 2026-12-05 and are
SUPERSEDED: slots and cache rows are derived by the build, the PIN modules
live in their slots, the ceiling is 454KB (measured free heap less the
read-ahead and a margin) and the claim is 243KB + the spine. SPEC 2 and 7.4
are the authority; *Where we are* has today's figures.*

At launch the spine sizes and claims everything through the parts standard's
eager carve: the resident modules, the shared data segments, and one
zero-filled **module arena**. Lazy modules are then read from the `.O88`
into fixed **slots inside the arena** by the spine's own reader. After
launch the game asks the kernel for no memory at all.

What that buys:

- **A refusal is instant and at launch**, before a sector of the parts is
  read (SPEC.md 20.12.3), and never in the middle of a fight.
- `MEM_OWNER_MAX` stops being a design constraint: the game holds one or
  two claims however many modules exist.
- The heap cannot fragment under the game, and the game's memory need is one
  number a test can assert.

**The memory assumption (the owner's): a 640KB machine, about 480KB for
us.** The game's own ceiling is **448KB** (a budget), which leaves room for
the sound and joystick drivers. *Replaced by a measured one: 454KB (SPEC
2.3; 440KB until `RR_ABI` 34).*

Slot classes (sizes are budgets, tuned in one table in the spine - **as
planned; since `RR_ABI` 34 no slot is a budget: each is DERIVED from its
largest occupant at every build, the cache holds only the KEEP modules and
R3D, and REGULUS-SPEC 2 is the current map. The KB below are the plan's**):

| slot | occupants (one at a time) | budget |
|---|---|---|
| **V** | `VID`: mode set, palette, present, panel art, text | 16KB |
| **W1** world sim | `FLT` space flight and combat; later a surface sim | 28KB |
| **W2** world render | `R3D` space renderer; later a surface renderer | 32KB |
| **M1**, later **M2** | `SHL` title and menus, `NAV` subspace, `GAL` galaxy map, `STN` station screens, `OUT` outfitting, `MIS` mission and story engine | 24KB each |
| **S** | `SND`: effects and music sequencer, speaker and AdLib | 12KB |
| **X1** | `DBG` debugger | 16KB |
| **X2** | `REC` recorder, always loaded | 8KB |

Loading a module into an occupied slot calls the occupant's `EXIT` verb
first. A module that outgrows its slot is **split**, and the playbook is
fixed in advance (4.7).

**The module cache.** With this much memory, a lazy module's packed bytes
are kept in RAM after its first read. Swapping a module back in is then a
decompress and no disk access, which matters on a floppy where one
`int 13h` is ~400 ms. The cache is a budgeted region filled on first use.
*As built (SPEC 7.4): the cache holds EXPANDED images, filled at the door
(kern_mega's real-mode bracket may not read the disk, so no load inside any
bracket does), with a miss answered by the "return door"; since `RR_ABI` 34
it holds only the KEEP modules (NAV, SCR, DBG), the PIN modules living in
their slots, and its two rows are sized by the build (38 + 1KB today).*

Phase 1 memory, predicted: spine 12 + slots 136 + STATE 8 + SCENE 2 +
COMPOSE 16 + TABLES 8 + MODELS 16 + module cache 64 = **262KB**. Later
phases add a second mode slot, a data-pack cache for the current system,
and song data, inside the 448KB ceiling.
*What happened (SPEC 2): the hand-kept budgets, re-tuned upward four
times, reached a 410KB claim 20.5KB under a 440KB ceiling at `RR_ABI` 31;
the memory rework (`RR_ABI` 34) and R3D's residency (36) brought it to 243KB
+ a 10KB spine of 454KB. Two more mode slots arrived (M2, M3); no data-pack
cache was needed (systems are generated).*

**This needs one SDK addition** (section 11, K2): the parts standard's
self-read (`apps/os88pself.inc`) expands a lazy row into a claim of its own;
the arena needs the same read expanded into a segment the caller names.
*BUILT: `op_into`, `apps/os88pinto.inc` (SPEC 7.2; SPEC.md 20.12.9.1).*

### 4.4 The module ABI

*As built: this header, byte for byte, is SPEC 4.1; `rr_mcall` takes a
SLOT and a verb rather than a module id (SPEC 4.4); `RR_ABI` is 36 and is
bumped at every contract change (nothing is kept until the merge, 10.1).*

Every module begins:

```
+0   db 'RRM1'            magic
+4   db id                RRM_VID, RRM_R3D, RRM_FLT, ...
+5   db abi               RR_ABI: the spine refuses a mismatch by name
+6   db slot              the slot class it must be loaded into
+7   db nverbs
+8   dw image, bss        bytes; the loader zeroes bss; image+bss <= slot
+12  dw ds_cell           written by the spine: the module's own data segment
+14  dw ctx               offset of the context block the spine fills
+16  dw verb offsets ...  verbs 0-3 are INIT, EXIT, INFO, SELFTEST
```

- **Spine to module**: one routine, `rr_mcall` (module id, verb). It builds
  the far transfer on the stack and loads the module's DS, the way Wire
  Arena's `wa_rcall` does, so nothing is read or written through CS.
- **Module to spine**: a far call through a vector in the module's own
  context block. Services: file read and write, module load requests, tone,
  cosmetic random, trace, panic.
- **Module to kernel: never.** Every `OSAPI_*` call is made by the spine.
  That is SPEC.md 20.12.5's identity rule made total, and it gives the
  recorder, the debugger and kern_mega one choke point.
- **Module to module: never.** The spine sequences them and they meet only
  in shared data. So any module can be absent or replaced, which is what
  lets a second 3D engine take the W slots later.
- **The context block** carries the segments of STATE, SCENE, COMPOSE,
  TABLES and MODELS and the service vector. The spine rewrites every bound
  module's block whenever a segment could have changed.
- **No writes through CS, anywhere, from the first commit.** It costs
  nothing now and is what kern_mega needs (section 12).

### 4.5 The performance rule for boundaries

A far call across a module boundary is ~280 cycles (derived in Wire Arena's
parts plan; its *measured* glue is ~2,100 cycles a frame).
The frame budget at 15 fps is 318,182 cycles. So:

- **At most 16 boundary crossings a frame** (a budget, counted by the debug
  module): about 4,500 cycles, 1.4% of a frame.
- **No boundary inside a loop.** Anything called per vertex, per face, per
  span or per tick-object lives in the module that loops.
- **Shared code is shared as SOURCE**, the way WEAVE and LOOM share
  (WEAVE-SPEC 1.2): a small include assembled into each module that needs
  it. Fixed-point macros, the sine lookup, the small-angle rotation. Tables
  are read from the TABLES segment or included where they are tiny.
- **Hot data lives in the looping module's own DS.** The renderer's vertex
  and edge arrays are private bss of `R3D`. The frame buffer is reached
  through ES by string instructions, which is free.

### 4.6 Budget gates (the mechanism that replaces hope)

*As built: the gate is `tools/rrbudget.py`, run by every `make regulus`
before the package is stitched; `t_regulus_budget` is its second reader,
registered in the SOAK tier (not fast). Since `RR_ABI` 34 it has no 75% or
90% line and no 12KB spine line: it fails only at a real limit (a module, a
shared segment, a cache row or the spine past its 64KB segment; the claim
past the ceiling; a stale derived layout; a bad header or ABI; a direct
kernel call in a module's listing; a PIN module sharing its slot) and
prints a WATCH past 40KB of a segment (SPEC 2.1, 7.4). The table was not
written into the diary at each wave (diary, its opening note).*

`tests/unit/t_regulus_budget.py`, in the fast tier, reads every module's
header out of the build and fails when:

- a module's image plus bss exceeds **90%** of its slot (red);
- the spine exceeds 12KB;
- the arena, the carve or the launch total exceeds its budget;
- a module's `abi` differs from the spine's.

It prints a table with every module's size and percentage on every build,
and warns from **75%**. The table is also written into the How It Was Built
diary at each wave, so growth is visible weeks before a wall.

A debug or probe build of a module is built into the **same slot**. If the
instrumented build does not fit, the gate is red, which is precisely the
failure Clear Skies met with 340 bytes free.

### 4.7 The split playbook

*As built: the trigger is now the WATCH line - a segment's contents past
40KB of its 64KB (SPEC 2.1) - not 75% of a slot. The playbook was used
once, by subject: NAV's screens became SCR in a new slot M3 (`RR_ABI` 17,
SPEC 17.21); R3D became four builds of one source (SPEC 11.5).*

When a module passes 75%, a split is scheduled, in this order:

1. **Data out**: tables and static records move to an asset part.
2. **Cold out**: init, table builders, one-time transitions move to the
   mode-slot module or a `*C` companion loaded only when needed.
3. **By frequency** (SPEC.md 73.14's rule): what runs every frame stays,
   what runs on an event goes.
4. **By subject**: the module becomes two that occupy the slot in turn, or
   a new slot class is added to the table.

No step touches another module, because modules never call each other.

### 4.8 What ships in the file

`REGULUS.O88` holds the spine as the image and every module and core asset
as a part, compressed (`OP_COMP`). **Content that will grow without bound
is not in the `.O88`**: galaxy data, mission and story text, extra ship
models and station art are data packs (`*.RRD`) read through the file API,
so the game can span more than one floppy. Section 13 has the disks.
*As built: no data pack ships. The ART (portraits), the panel TEXT and the
PROPS are asset parts of the `.O88` read at the door (SPEC 2, 11.6, 13.5,
17.13); KESTREL rides in NAV's image and every other system is generated
from a seed (SPEC 18), so `SYSTEMS.RRD` was dropped for Phase 3 (galaxy
plan 3.10).*

---

## 5. The frame loop and the modes

One fullscreen bracket (`OSAPI_FSX_RUN`, SPEC.md 53) runs from launch to
quit, title screen included. It asks for `FSXF_RATE` with divisor 32,768, so
the rate hook fires at **36.41 Hz**, exactly twice the system tick, and the
hook does one thing: count periods.

```
frame:
    n = periods since the last frame            (capped at 4: slow, never spiral)
    repeat n times:                             (one SIM TICK each)
        input = sample keys   -- or the recording's next input
        recorder tap, debug tap
        world.TICK(input)                       -> W1
    world.FRAME                                 -> W1 writes the SCENE packet
    render.DRAW (a verb per object)             -> W2 fills COMPOSE, lists dirty rects
    video.PRESENT, video.HUD                    -> V
    debug tap; run queued mode and module requests

    between stages: if a sound tick is owed, sound.SERVICE   -> S
```

A **mode** is a row in the spine's mode table: which module occupies each
slot, and which verbs the loop calls. Space flight, the galaxy map, a station
screen and (later) the surface are rows. A mode change is a queued request
carried out between frames, never from inside a module's own call.

*As built (SPEC 6.2, 15.1): this loop, with the cap at 4 ticks
(`RR_TICKCAP`) - so a frame dearer than four ticks slows the game rather
than skipping, which the gate passage does (0.53x at its worst frame); the
owner keeps the cap at 4 (16.1). The mode table has eleven rows: `TITLE`,
`SETUP`, `FLIGHT`, `RESULT`, `DEMO`, `SYSTEM`, `JUMP`, `MAP` (the system
map and the galaxy map), `DOCK`, `PANEL` and `LANE` (SPEC 15.1, 18.20).
The sound service is polled between stages and inside long draws
(`RR_SNDPOLL`, SPEC 14.2).*

### 5.1 Sound and music

- **Two backends from Phase 1: the PC speaker and AdLib.** The simulation
  raises *sound events* (beam, bolt, shield hit, hull hit, explosion, lock,
  alarm, jump) as flags in the SCENE packet. `SND` turns each into a speaker
  tone table or an FM patch and notes. Sound never feeds the simulation.
- **AdLib** goes through `SOUND.DRV` (SPEC.md 34.12): claim the chip's
  melodic channels, then write register pairs in one batched driver call a
  tick. Gorillas' FM sequencer (`apps/gorillas/grbgm.inc`) and MIDIRack are
  the worked examples. No port is touched directly (SPEC.md 34.1).
- **Music** is a small pattern sequencer in `SND` with song data as assets:
  title and combat tracks in Phase 1 if the budget allows, station and
  travel tracks later. On AdLib, music takes some channels and effects the
  rest. On the speaker there is one voice, so effects win and music plays
  only where there are none (title, menus, stations).
- **Timing.** The rate hook may not call the kernel (SPEC.md 53.2.2), so
  the sequencer is serviced from the frame loop: the spine checks between
  stages whether a sound tick is owed and calls `SND` only then. The
  renderer's work is split into a verb per object so that no gap is longer
  than about 25 ms (a budget). If that jitter is audible, K6 (section 11)
  moves the sequencing into the driver.
- **Cost, predicted**: a driver call is about 2,000 cycles (Clear Skies'
  measured tone call), and music is a handful of calls a second: well under
  1% of the machine.

*As built (SPEC 14): both backends from Phase 1, as planned - on the
speaker music plays only in the modes that allow it (`RRMF_SPKMUS`: the
title, setup, result, the maps, the dock) and never over an effect. Eleven
pieces (*Where we are*), NAV's tones (`RR_ABI` 21)
and the stings NAV raises (the hail, the interception). MEASURED: the
combat song is 1.51% of the machine on AdLib and 0.69% on the speaker; a
heavy fight about 5% (SPEC 14.6). No jitter was heard, so K6 was not
taken. Two defects came from SND's own clock and polling, not the driver:
a note held at the 16-bit clock's turn at 8000h (`SN_DIFF`, diary
2026-12-07) and a waiting hail replacing the jump's song (SPEC 14.3, *the
departure*). `rrsongguest.py modes` fails and is owed (*Owed*).*

---

## 6. Determinism, recordings and the reference simulator

### 6.1 The rule

The simulation is a pure function of **(start state, the input word of each
tick)**. It may read STATE, its own tick input and the simulation's own
random generator (a private LCG in STATE, as isoTron's is). It may never
read the frame counter, the wall clock, `OSAPI_RAND`, anything the renderer
produced, or anything measured in pixels. **The simulation works in
normalised view units; only the renderer knows the adapter.** A recording
made on Hercules therefore plays identically on CGA.

Cosmetics (dust positions, explosion sparks, the level-of-detail governor)
use a second generator and never write STATE.

### 6.2 Recordings (`.RRC`)

- A 32-byte head: magic, format, the simulation version `RR_SIMVER`, the
  scenario or seed, the start-state length and sum, the tick count, and the
  final state checksum.
- The start state: the simulation block of STATE.
- A stream of `(hold ticks, input word)` records, and a **checkpoint**
  every 256 ticks carrying a CRC-16 of the simulation block.

Playback verifies each checkpoint, so a divergence is reported at the first
256-tick window where it happens, not at the end. The stream is tiny
(*predicted*: about 12 bytes a second of play), so it is buffered in RAM and
written only at a safe point; a disk write is ~400 ms a call on a floppy.

**The black box is always on, from Phase 1.** Every flight is recorded
from its start, in `REC`'s buffer, at no cost the player can feel. One key
saves the flight so far as `FLIGHTnn.RRC` in the folder the game was
started from, with a dump of the frame on screen beside it. When something
breaks on the owner's machine, the file is the bug report: it replays the
same fight, tick for tick, under the debugger. When the buffer fills, the
recorder takes a fresh start state at a checkpoint and carries on, keeping
the previous segment.

Other uses: attract-mode demos on the title screen (shipped as assets),
regression tests (*replay X must end with checksum Y*) and field
benchmarks.

*As built (SPEC 15.4, 17.14, 18.11, 18.20, 18.25.4): `.RRC` format 2 (the
head carries `RR_SIMVER`, the scenario and, for a system, its record); the
recorder is FLT's, in STATE's ring of 1,024 records (no `REC` module); F9
writes `FLIGHTnn.RRC` beside the game - no frame dump is written with it.
A full ring stops recording and a FRESH SEGMENT begins at the end of the
next tick that leaves the sim's tick a multiple of 256 (`RRSRF_MID`, SPEC
18.25.4: between ticks, never inside one). Events in the stream: the map's
jump selection (`EVT_SELECT`, `RR_SIMVER` 11), a lane taken (`EVT_LANE`)
and the new system's whole record at a lane (`EVT_SYSREC`), so a recording
replays across systems without the generator (the owner's Q3, galaxy plan
13.5). One attract demo ships: a Skirmish fight (SPEC 15.3); six
recordings in `tests/regulus/` are the regression set (`t_regulus_sim`).*

### 6.3 Locked playback: reproducible frames

Normal playback renders whatever frames the machine has time for. **Locked
playback** renders one frame every N ticks regardless of real time and pins
the level-of-detail governor. Both the simulation and every frame's pixels
are then reproducible, on any host load, so a compose-buffer checksum at
frame K is a golden value and cycles per frame on MartyPC are exact. That
removes the noise Clear Skies' A/B measurements fight.

*Not built. The noise was answered another way: the benches HOST-STEP the
game through the mailbox (`RRMB_HOST`, `RRMB_STEP`, two ticks a frame),
with the guest's blocks checked against the reference every frame
(`rrbench.py`, SPEC 6.5, 17.9.3).*

### 6.4 The reference simulator and renderer (host side)

- `tools/rrsim.py` is the **reference implementation of the simulation
  tick**, in integer Python. The assembly must match it checksum for
  checksum on every recording. Rules are developed and tested on the host in
  milliseconds, and the guest row only proves the two agree.
- `tools/rrrender.py` is the reference for the integer rasteriser: scene
  packet in, compose buffer out, compared byte for byte.

Two independent implementations is the WEAVE precedent
(`tools/weavesim.py`) and isoTron's (`tools/isotronsim.py`).

*As built, and grown: `rrsim.py` (the tick), `rrrender.py` (the
rasteriser, byte for byte on all four raster cores through `rrexact.py`),
`rrnav.py` (Phase 2's rules: the sky, the nudge, the selection, the jump,
interception) and `rrgal.py` (system and galaxy generation, the lane, the
save and META); each has a `--selfcheck`, and the guest is held to each by
MartyPC rows and by unicorn on the host (section 14).*

---

## 7. The debug module (`DBG`, slot X1)

Nothing below is in the spine except the **debug block** and the **taps**.

- **The debug block**: a fixed record at a known offset in the spine,
  magic `RRDB`. It names the segments of STATE, SCENE, COMPOSE and every
  loaded module, the tick and frame counters, the last error, the mode, and
  a command mailbox. A host tool finds it through the package's window and
  needs no symbol map. Budget: 64 bytes.
- **Taps**: at six points in the frame loop, `test byte [rr_dbg], 1` and a
  far call when the module is loaded. Absent, a tap is a not-taken branch.
- **The mailbox**: the host writes a command record; `DBG` executes it at
  the next tap and writes a result. Commands: pause, step N ticks, run to
  tick T, set a STATE field, load a scenario, spawn or replace the enemy,
  pin the camera and both objects' poses, start and stop recording, play a
  recording (normal or locked), pin the level-of-detail bias, dump the
  compose buffer or STATE to a file, report stage timings, quit.
- **A script file** (`REGULUS.DBS`) carries the same commands for a machine
  with no host attached. A run on the real 5150 writes `RRBENCH.TXT`: stage
  times from `apps/os88pit.inc`'s `pit_now`, frames, ticks and checksums.
  That is a field set in docs/FIELD-MACHINES.md's sense.
- **Invariants** checked every tick while loaded: basis vectors near unit
  length, range inside the envelope, no slot over budget, boundary
  crossings within 12.
- **An overlay** in the panel: frames per second, ticks per frame, stage
  milliseconds, the enemy's state.

`DBG` is loaded by a launch parameter (`OSAPI_ARG_TEXT`, a link's
parameter), by the script file's presence, or by a key chord on the title
screen. A player who never asks never loads it.

`tools/rrprobe.py` is the host side: find the block, read state, send
commands, wait on the guest's own tick counter. Suite rows are written on
it, over `tools/os88ui.py` for the launch.

*As built (SPEC 9, 16): the debug block, the taps and the mailbox are the
spine's; the mailbox's commands are the SPINE's (ping, quit, load, unload,
mode, host stepping, step, option, evict - SPEC 9) and DBG adds two (its
version, an input fuzz: SPEC 16.3). DBG itself is the OVERLAY - seven rows:
the adapter, the mode, fps, the stages in thousands of cycles, the
checkpoint, the black box, the slots - loaded only by **Shift+F10** (F10
until G4; plain F10 is now the run's SAVE NOW, SPEC 18.17) or the host.
NOT built: the script file `REGULUS.DBS` and its `RRBENCH.TXT`, locked
playback, the per-tick invariant checks, a launch parameter or title chord
to load DBG (*Owed*); poses and scenarios are pinned by the host writing
STATE and SCENE directly, not by mailbox commands.*

---

## 8. Space without a coordinate box

Each layer has its own coordinates. Nothing converts a fine local position
into a galaxy-wide one, because nothing ever needs to.

| layer | coordinates | you move by |
|---|---|---|
| Galaxy | systems are nodes with a map position; lanes are edges | choosing a lane on the galaxy map |
| System | signed 16-bit x and y, a signed 8-bit scaled z (limited verticality) | the Subspace drive, between any two points |
| Area | an anchor at any system position, plus a local frame around it | sublight flight inside a bubble |
| Encounter | positions **relative to the player, in the player's own frame** | flying |

- **The universe moves around the player.** In an area, every object is
  stored relative to the player's ship in the player's frame. Turning
  rotates those vectors; thrust shifts them along z. The renderer needs no
  camera transform at all, and no coordinate can overflow because nothing
  is far from the origin.
- **An area is an instance, not a place in a list.** A point of interest is
  a *named* anchor. A pirate interdiction halfway through a jump creates an
  area at the interpolated system position. Open space between points is
  simply the area with no local object.
- **The sphere.** Suns, planets and nebulae are direction vectors with an
  angular size, computed from the system's geometry and the player's
  system position. They rotate with the view and never translate.
- **Subspace** (Phase 2, outside combat only): an overlay of squares marks
  each point of interest by projecting its direction. Aim at one and
  engage. The jump moves the system position along the line; the sphere's
  directions and angular sizes are recomputed a few times a second, so
  bodies swing and grow as they are approached and keep their size on
  arrival. The dust becomes streaks.
- **Two major objects on screen at most, and up to four backdrops in an
  area.** One *primary* (the ship you are fighting or approaching) and one
  *backdrop* in view at a time. An area may hold up to four backdrops (a
  sun, a planet, a nebula, a station, a background ship), placed so that no
  two can be on screen together: the sun this way, the nebula off to the
  side, the station at a third angle. The rule is checked on the host for
  authored and generated areas alike: every pair is separated by more than
  the view's circumscribed cone plus both angular sizes, which also makes
  it hold under any roll. At run time "is it on screen" is a few compares
  per body on a vector that is being rotated anyway. A station is a local
  object whose direction can drift as you fly, so an arbiter with
  hysteresis remains as the safety net: it draws one backdrop and shows any
  suppressed body as a few-pixel glare, so nothing pops out of existence.
- **Everything on the sphere is built to turn and roll.** Backdrops are
  discs, offset discs and clusters of discs positioned by direction
  vectors, never bitmaps with a fixed up.
- **Distance is fuzzy on purpose**, and the combat plan (section 5 there)
  is the design: positions keep their true bearing, a locked target's
  apparent size is clamped between a floor and a ceiling, and ships cannot
  overlap. That bounds both the believable range of a fight and the cost of
  drawing it.

*As built (SPEC 17, 18): the layers and their coordinates are as above
(the system unit is nominally 100 km, x and y s16, z an s8 scaled by 32;
the area in half-metre `hu`, SPEC 17.1), the universe moves round the
player, an area is an instance anywhere (SPEC 17.4), and subspace is the
overlay (N), the selection (aim or Tab) and the jump (J, 4-10 s, the ship
turning itself onto the line, no steering, J aborts; SPEC 17.5-17.8). The
owner's rules since: the overlay goes off at EVERY subspace exit (galaxy
plan 13.5); points of interest come in two CLASSES, planet-like and
station-like (SPEC 17.1); **one big item per area** (the owner, 16.1) in
place of "two major objects"; out of combat the station is the contact and
its RANGE is shown (SPEC 13.5.1). The GALAXY layer is built (SPEC 18.17):
a lane is entered by flying through a gate's ring, and **a gate leads only
to its own system - the galaxy map is for planning** (SPEC 18.25.1), not
for choosing; a lane is 6-9 s (SPEC 18.25.2) with no abort (galaxy plan
13.1, Q7).*

---

## 9. The roguelite structure

Planned in detail in Phases 3 to 6; the parts the first phase must not
block:

- **Two kinds of state.** RUN is one run: the ship, its loadout, cargo,
  credits, the galaxy seed and what has happened in it, missions. META
  survives death: unlocked hulls, starting perks, story progress,
  statistics. They are separate blocks of STATE with separate files in
  `SYSTEM/APPDATA` (SPEC.md 19.9).
- **A seeded galaxy.** A run's galaxy is generated from a seed: systems,
  lanes, factions, points of interest, prices. Story beats are placed onto
  the generated graph by a director, with Regulus at the far end.
- **Ship design and outfitting.** A hull has a slot layout, a mass limit
  and a power budget. Modules (weapons, shields, drive, subspace range,
  cargo, sensors, armour) trade against each other. **The loadout never
  reaches the simulation directly**: outfitting derives a fixed
  **ship stat block**, and combat reads only that. The stat block is
  defined in Phase 1 (combat plan, section 6.2), so Phase 4 fills in what
  Phase 1 already consumes.
- **Salvage and towed cargo** (the owner, 2026-12-06; the hooks are
  REGULUS-SPEC 12.10.4). A kill already leaves a debris FIELD in the area
  (`RR_SIMVER` 10) with two rolled bits, has-salvage and has-cargo, and a
  contents handle. Phase 3 adds the RUN block's LOOT RECORDS (what the
  field holds, rolled from the run's generator at the first salvage) and
  the SALVAGE interaction (stop inside the field, Enter, a panel); Phase 4
  adds the CARGO POD (its own area thing, towed behind the ship, its mass
  slowing the ship through the derived stat block, delivered into the hold
  at a dock if there is room; a towed pod crosses a jump, a field does not)
  with the cargo hold and outfitting. The renderer pass of 12.10.7 (a FRAG
  mark, a FIELD record, a pod prop) makes the field cheap to draw.
- **Death** ends the run, shows what it earned, and banks it in META.
- **Factions, trade and missions** live in the `STN`, `MIS` and `GAL`
  modules and in data packs. Missions and story are **data run by a small
  interpreter**, not code, so content does not eat code segments.

*As built (Phase 3, SPEC 18.17-18.25):*

- *RUN is STATE's RUN block (`RRST_RUN`, 1,690 bytes: the galaxy seed,
  where you are and came from, the run's clock, kills, lanes crossed, the
  visited mask, the SHIP RECORD `run_ship`, the galaxy regenerated from the
  seed). RUN and META are ONE file, `SYSTEM\APPDATA\REGULUS.RUN` version
  2, 172 bytes, fenced by a checksum and the GALVER/GENVER the build emits
  (SPEC 18.22) - not two files.*
- *The galaxy: 26-30 systems from a 16-bit seed on an 8 x 4 grid, Prim's
  tree plus loops, four sectors with placeholder factions, the danger tier
  from the map COLUMN, REGULUS at the far edge (SPEC 18.17; galaxy plan
  4.1). No story director yet: REGULUS's name is the one authored
  override.*
- *META: merit (the currency), runs, deaths, wins, the best run's systems
  and jumps, the last award - paid once at a run's end, `10 x systems
  visited + 5 x lanes + 3 x kills + 100 for REGULUS`. Death ENDS the run in
  the save and pays META; the save is never deleted (the owner, galaxy
  plan 13.4). CONTINUE restores the system and the ship.*
- *NOT built: the RUN block's loot records (`run_loot` is reserved, 64
  bytes), SALVAGE, the cargo pod and towing (the hooks are SPEC 12.10.4),
  credits, trade, the ship stat block's outfitting (combat reads the
  presets), missions, factions that do anything, the story, and anything
  that spends merit.*

---

## 10. Phases

Each phase ends with something playable and is delivered in waves on one
draft PR, by CLAUDE.md's *Building an app or game in waves*.

| phase | delivers | new modules | status (2026-12-07) |
|---|---|---|---|
| **0 Foundations** | the spine, the module ABI, the arena, the build and budget gates, video bring-up on Hercules, CGA, VGA and EGA, the debug block and `rrprobe`, the recording skeleton, kernel items K1, K2 and K3a. Ends with a ship model turning in the view | spine, `VID`, `DBG`, `REC` | **BUILT** (combat plan Wave 0); `REC` and K1 not built; VID became VIDH, VIDC and VP |
| **1 Combat** | **Skirmish**: pick a ship and an enemy, fight among backdrops, with speaker and AdLib sound and the black box. The combat plan | `R3D`, `FLT`, `SHL`, `SND` | **BUILT** (Waves 1-5, 7); Wave 6's final pass open; R3D is four builds |
| **2 Areas and subspace** | a system of points of interest, the subspace overlay and jump, stations as backdrops and a docking stub. Planned in [REGULUS-NAV-PLAN.md](REGULUS-NAV-PLAN.md) | `NAV` | **BUILT** (N0-N7) with `SCR` (slot M3) and the PROPS; N8 measured, its levers open; the dock's launch not built |
| **3 Galaxy and the run** ([REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md): system generation first, then the galaxy) | the lane map, the seeded galaxy, the run loop from start to death | `GAL` | **BUILT** (G0-G7 and the owner's changes of 2026-12-07) with NO `GAL` module: the generators ride in NAV, the map in SCR; G-S5's guest half, G-S12's memorial and G8 open |
| **4 Stations** | trade, outfitting and ship design, the economy, factions | `STN`, `OUT` | not started |
| **5 Missions and story** | the mission interpreter, events and encounters, the storyline | `MIS` | not started |
| **6 Meta** | perks, unlocks, balance, attract demos, the manual | - | the META store and award built in Phase 3; one attract demo; nothing else |
| **7 Tier B** | VGA resolution on a 286: the planar renderer at a wider geometry | a geometry row, K3b | not started |
| **8 Surface** (undecided) | a second 3D engine in the W slots | `SRF`, `S3D` | undecided |

Phase 0 and Phase 1 are planned in the combat plan's waves. Later phases
each get a plan of their own before work starts.

### 10.1 How we work until the merge (the owner's pattern, 2026-12-05)

**Nothing is shipped until the game merges.** Until then:

- No old format, old test or old content is maintained. A recording
  format, a model format or a module ABI that is superseded is deleted, not
  versioned, and whatever depended on it is regenerated or dropped.
- Agents doing the work do **not** write a long-running row for every bug
  they fix. They verify on the host, with the reference tools, and by one
  boot to look. Soaks and emulator rows are not part of an iteration.
- Test work is done by **a separate agent that trails the work by a step or
  two**, so it tests what has settled rather than baking in a prototype.
  The rows named in the combat plan's section 11 are that agent's list, and
  it may drop or reshape any of them as the design moves.
- The fast budget gate (4.6) is the exception: it is the wall this
  architecture exists to avoid, and it runs from the first build.
  *As built: `rrbudget.py` runs in every `make regulus`; the regulus
  rows, `t_regulus_*` included, are all registered in the soak tier.*
- The full pass (soak union, `test-full`, the measurements) still happens
  once, before the merge.
- Fable agents take the short, critical pieces (contracts, the spine,
  kernel changes); Opus 5.5 agents take the rest, in parallel where the
  files do not overlap.

---

## 11. Kernel and SDK work (we own it, and resident bytes are still forever)

Nothing here is assumed. Each item is taken only when its need is shown, and
each is weighed by CLAUDE.md's memory rules: bytes, not rungs, and a module
before a resident byte.

| id | item | when | resident cost |
|---|---|---|---|
| **K1** | a host helper that resolves symbols in a package **and its parts** (`tools/os88map.py` covers one assembly; Wire Arena's tests each carry their own copy) | Phase 0 | none (host tool) |
| **K2** | the parts standard's self-read into a caller's segment, for the arena (4.3) | Phase 0 | none (package code) |
| **K3a** | 16 colours in Tier A: `OSAPI_FSX_PAGE` accepts `FSXM_VGA0D` (today it flips Mode X and Hercules only, SPEC.md 53.10), and the EGA is offered that mode (SPEC.md 53.4 calls it a safe later addition) | Phase 0 | to be measured; VGA and EGA code goes in `.vga` behind its run-time door (SPEC.md 2.10.9); nothing on kern_small, which has no ids 5-8 |
| **K3b** | Tier B: a two-page 640-wide 16-colour mode | Phase 7 | to be measured, as K3a |
| **K4** | kern_mega: reading our own `.O88` and writing a recording from inside a real-mode bracket (SPEC.md 53.2.3's list is read-only streams) | Phase 0 decides, section 12 | to be measured |
| **K5** | a floppy-only machine with the program disk out when a module is wanted: the spine's own "insert the Regulus disk" and retry | Phase 2 | none expected |
| **K6** | music sequenced inside `SOUND.DRV` from a queued score, if frame-loop servicing jitters audibly (5.1) | only if heard | none resident: driver code |

*Where each stands (2026-12-07):* **K1** not built as a shared helper -
`rrprobe` needs no symbols (the debug block) and each regulus tool reads
its own listings; **K2** BUILT, `op_into` (`apps/os88pinto.inc`, SPEC 7.2);
**K3a** BUILT (`fea3325f8`, SPEC.md 53.4, 53.10), its kernel bytes never
reported; **K3b** not started; **K4** SETTLED - no load inside any bracket
reads the disk, the module cache and the return door on every kernel
(SPEC 6.3, 7.4); **K5** BUILT at the door (`Insert the Regulus disk`,
SPEC 6.1, 17.13), never run with the disk really out; **K6** not needed -
no jitter was heard (SND's two music defects were its own, 5.1).

---

## 12. kern_mega

kern_mega is a shipped kernel and the design includes it.

- The bracket asks for `FSXF_REAL` (SPEC.md 53.2.3), so on kern_mega it
  normally runs in real mode, through `apps/os88real.inc`.
- Where real mode cannot be had the same bracket runs in protected mode, so
  the game must be correct there too: every segment word is a selector, a
  module's code is far-called through its code selector (`op_cseg`,
  SPEC.md 20.12.13), sub-segments inside the arena come from
  `OSAPI_MEM_SUBSEG` or `OSAPI_SEG`, and nothing is written through CS.
- Module loads and recording writes inside a real-mode bracket are the open
  question (K4). Phase 0 reads SPEC.md 53.2.3 in full and settles it before
  the module manager is written. The fallback that always works is the
  protected-mode bracket.
- kern_mega's rows are named beside kern_big's in every wave.

*As built (SPEC 6.3, 17.15, 18.14, 18.23.5): K4 was settled by making the
door the only place anything is read - a real-mode bracket refuses a part
read, so the module cache is filled at the door and a miss goes out
through the return door on every kernel. Run on kern_mega: Phase 1 on
Bochs in real-mode and protected-mode brackets (flight, F9's save replayed,
the deferred write) and on 86Box's mr286 in real mode (CGA, Hercules, VGA,
the FM chip inside the bracket); Phase 2's spine on Bochs in a real-mode
bracket; and `regulusmega` (Bochs, real mode), whose second door does a
NEW RUN, flies one poked lane, checks the arrival's record and saves the
run with Esc - the first check of the DEFERRED run save. Never run: a
protected-mode bracket for Phases 2 and 3, 86Box for any Phase 2 or 3
wave, a 286 with 640KB alone (*Owed*). No `PKG_MEGA` arm exists or is
needed so far.*

---

## 13. Disks and shipping

- **Regulus Run lives on a disk of its own, permanently.** It will be too
  big for a games disk. `make regulusdisk` builds `REGULUS.O88` and its
  data packs in all four geometries. At 360KB it is expected to become a
  set: a program disk, then data disks as content grows. Data packs exist
  so that the set can grow without the program file growing.
- It stays an on-demand target until Phase 1 is playable; then the owner
  decides whether it joins `$(SHIPIMGS)` the way WIN16's and ARCADE's own
  disks did. Until then, a commit that changes the game sends its disk
  images with the usual set (fork rule 3's "the disk the work ships on").
- It is left off kern_small's disks.
- **A hard disk is the comfortable way to play.** On floppy the program
  disk stays in the drive. The module cache (4.3) means a module is read
  from disk once; loads are still placed where a pause is natural: the
  jump, docking, opening the map.
- Saves and META go in `SYSTEM/APPDATA` through `apps/os88data.inc`. A
  flight the player saves goes beside the game, where it is easy to find
  and send.

*As built: `make regulusdisk` builds `build/regulus.img`, `regulus720`,
`regulus120` and `regulus360`, each with `REGULUS.O88` and an empty
`SYSTEM\APPDATA`; it is still an on-demand target, not in `$(SHIPIMGS)`.
One 360KB disk holds the whole game: 184 of 354 clusters (MEASURED,
2026-12-07), because no content has grown into data packs yet.
`REGULUS.RUN` and `REGULUS.CFG` (the options) go in `SYSTEM\APPDATA`; the
game does not create the folder - a volume without one says `NO
SYSTEM\APPDATA` (SPEC 18.22, SPEC.md 19.9). The first door reads nine
parts, 12.2-12.5 s on the 5150 twins (*Where we are*).*

---

## 14. Documents and tools this plan creates

| | |
|---|---|
| `docs/REGULUS-SPEC.md` | the binding contract, outside SPEC.md on the C64 and WEAVE precedent; SPEC.md gets a short section pointing at it |
| [`docs/HOW-REGULUS-WAS-BUILT.md`](../HOW-REGULUS-WAS-BUILT.md) | the diary, kept as the work happens |
| `apps/regulus/` | `regulus.asm` (spine), one directory entry per module, `rrabi.inc` |
| `tools/rrsim.py`, `tools/rrrender.py` | the reference simulation and rasteriser |
| `tools/rrmodel.py` | the model compiler and validator |
| `tools/rrtables.py` | sine, reciprocal, range and ink tables |
| `tools/rrprobe.py` | the host side of the debug block |
| `tests/regulus/` | recordings, golden checksums, scenario files |

*As built (2026-12-07).* The documents: `docs/REGULUS-SPEC.md` (SPEC.md
has no Regulus section yet; it cites REGULUS-SPEC where the kernel serves
the game), the diary, this plan and its four companions (the header). The
code: `apps/regulus/` - the spine `regulus.asm`; the modules `rrvid.asm`
(VIDH, VIDC), `rrvp.asm` (VP), `rr3d.asm` (R3DK, R3DH, R3DC, R3DP),
`rrflt.asm`, `rrsnd.asm`, `rrshl.asm`, `rrdbg.asm`, `rrnav.asm` (with the
generators `rrgen.inc`, `rrgalg.inc` and the lane `rrlane.inc`) and
`rrscr.asm` (with the galaxy map `rrgmap.inc`); `rrabi.inc`; the art,
models, props and music as SOURCE under `art/`, `models/` and `music/`.
The host tools, every one with its own docstring:

| tool | what it is |
|---|---|
| `tools/rrsim.py` | the reference simulation tick, `.RRC` play and record |
| `tools/rrrender.py` | the reference renderer, SCENE packet to pixels |
| `tools/rrnav.py` | Phase 2's reference: systems, the sky, the overlay, the jump, interception |
| `tools/rrgal.py` | Phase 3's reference: system and galaxy generation, the lane, the save, META |
| `tools/rrtables.py` | sine, reciprocal, range and ink tables, Regulus-16 |
| `tools/rrmodel.py` | the model compiler and its proofs (cull, hull order) |
| `tools/rrprops.py` | the props' costs, contact sheets and turntables |
| `tools/rrpanel.py`, `tools/rrface.py`, `tools/rrtext.py` | the cockpit art, the portraits and comms, the panel text: source to assets |
| `tools/rrsong.py` | the song and effect compiler, and the host `Player` |
| `tools/rrbudget.py` | the memory layout's derivation and its gate (SPEC 2, 7.4) |
| `tools/rrsites.py` | R3D's self-patched sites, for its EXIT (SPEC 7.4) |
| `tools/rrprobe.py` | the debug block and mailbox on MartyPC |
| `tools/rrexact.py` | R3D against `rrrender`, byte for byte, on the guest |
| `tools/rrbench.py` | the bad scenes, the seven scenes, the lane, the gate: per stage on MartyPC's three machines |
| `tools/rrnavbench.py`, `tools/rrnavcost.py` | the navigation scenes' script; the NAV extension's cost |
| `tools/rrsongguest.py` | the music in the guest against `Player` (a measurement, not a row) |
| `tools/rrscanproto.py` | the panels' prototype (nav plan 17) |

The suite's regulus rows (`grep -n regulus tests/suite.py`), every one in
the soak tier: the host rows `t_regulus_budget`, `_sim`, `_model`, `_nav`,
`_gal`, `_navmod` and `regulus-gen-exact`, `-gal-exact`, `-save-exact`,
`-lane-exact`, `-gal-mapx`; the MartyPC rows `regulusflight`,
`regulusframe`, `reguluscockpit`, `regulussong`, `regulusexact`,
`regulusmods`, `regulusprops`, `regulusnav`, `regulusnavkeys`,
`regulus-gen-setup`, `-gen-replay`, `-run-new`, `-run-save`, `-gal-map`,
`-lane`; and `regulusmega` on Bochs.

---

## 15. Risks

| risk | answer |
|---|---|
| 15 fps is not reached on Hercules | the levers are data, not code: the apparent-size ceiling, the view size, level-of-detail thresholds, face budgets. The combat plan names them and measures early |
| the spine grows | a 12KB hard gate, and the rule that it knows nothing about the game |
| a module load on a floppy feels slow | loads happen at natural pauses; slots keep the common set resident |
| the arena wastes memory | the owner's assumption is 480KB for us; the Phase 1 total is 262KB, and what the arena buys is no mid-game refusal |
| 16 colours cost too much on an 8088 | D6 measures the planar renderer in Wave 1; the fallback is the CGA renderer with a better palette, and the content stays 16-colour |
| roll costs the tick budget | a third rotation only on ticks that roll; low-priority vectors rotate on alternate ticks; D4 measures it |
| weak perspective looks flat on a large station close up | a true-perspective path is a reserved story; stations keep a larger minimum range |
| kern_mega's real-mode bracket cannot load modules | the protected-mode bracket is the fallback; settled in Phase 0 |
| the plan is too big | every phase is playable alone, and Phase 1 is a complete small game |

*How each turned out (2026-12-07):*

| risk | outcome |
|---|---|
| 15 fps not reached on Hercules | **came true where a body fills the view** (*Where we are*): the Skirmish bad scene with a backdrop and scenes C-F miss on every adapter; the data levers are measured and priced (SPEC 17.9.3) and none is pulled - the owner's decision is owed |
| the spine grows | answered: 9,842 bytes, nothing game-specific; the 12KB gate was retired for the real 64KB limit (SPEC 2.1) |
| a module load on a floppy feels slow | partly: a later door 1.5-2.5 s, a return door 3-4 s, the first door 12.2-12.5 s on a 360KB floppy (SPEC 7.4); never judged on a real drive |
| the arena wastes memory | **came true, then answered**: by `RR_ABI` 31 the hand-kept slots were 30-40% idle and the claim 410KB of 440; the derived layout and the PIN residency took it to 243KB of 454 (SPEC 2, 7.4) |
| 16 colours cost too much on an 8088 | answered: D6 measured the planar raster within 4% of CGA's (SPEC 8.3); never run on a real EGA |
| roll costs the tick budget | answered: roll is in, held axes turned round robin in half steps (SPEC 12.5, 12.5.1); the worst tick is ~20.4k on the guest against a 13,000 budget (SPEC 12.5.3, *Owed*) |
| weak perspective looks flat on a large station close up | **came true in another form**: weak perspective turned stations, fields and planets' lit sides as the view swung, and froze then popped the lanegate. Answered by the TRUE-perspective path for the gate (SPEC 11.3.3) and the eye-line turn for every model (11.3.4), the lit side and the field read in their own frame (17.9, 12.10.7) |
| kern_mega's real-mode bracket cannot load modules | it cannot read a part, so nothing reads inside any bracket: the cache and the return door on every kernel (SPEC 6.3, 7.4) |
| the plan is too big | holding: each phase was playable alone; Phases 4-8 remain |

---

## 16. Decided by the owner (2026-12-05)

| question | answer | where it landed |
|---|---|---|
| Roll | wanted, if it does not tank performance | in the design; measured by D4 (combat plan 6.1) |
| Colour in Tier A | 16 colours if performance allows, and **planned at 16 from the start** either way | section 3; combat plan 3 and D6; kernel item K3a |
| Memory | assume 640KB with about 480KB for us; arenas or claims as suits | the arena stays, ceiling 448KB, plus a module cache (4.3) |
| Disk | its own disk, permanently | section 13 |
| Recordings for the player | early, so a broken fight can be recorded and sent | the always-on black box, Phase 1 (6.2) |
| Backdrops | several per area, at most four, never two on screen | section 8; combat plan 4.11 |
| Sound | AdLib as well as the speaker; music if the budget allows | section 5.1; combat plan 7 |
| Kernel | ours to change when the game needs it | section 11 |

*The "Memory" row's ceiling (448KB) is now a measured 454KB; the
"Backdrops" row's "never two on screen" stands, and is joined by the one
big item per area below.*

### 16.1 Decided by the owner since (2026-12-05 to 2026-12-07)

Gathered from the nav plan (18), the galaxy plan (13.4, 13.5), the SPEC and
the diary; each row says where the decision is written and where it
landed. Rows marked *(relayed)* were given for this re-sync (2026-12-07)
and are written down here for the first time.

| decided | the owner's words, where the record has them | written in | landed |
|---|---|---|---|
| Phase 2's ten questions: jumps 4-10 s by distance, no steering (J aborts), the map after the overlay, six squares every POI reachable, latched selection, escape beyond 2.5 km, planet phases, more backdrop kinds later | "point to point, not live fly" | nav plan 18.1, 18.2 | SPEC 17, its 17.16 the constants |
| Scans and comms in BOTH forms, console and viewfinder, by situation | - | nav plan 18.2 | SPEC 17.12 |
| "Use memory smartly, but claim it as needed"; the machine to assume: 640KB, kern_big, four drivers | "use memory smartly, but claim it as needed" | nav plan 18.2 | SPEC 2.3 (the measured ceiling) |
| The worst tick: the restructure, not a visible cut | "Optimizing for 14.2k seems fine for now" | diary (Waves N0-N5) | SPEC 12.5.3 (the guest's worst is ~20.4k: *Owed*) |
| The speed stops at zero on the way to reverse | "the speed should always hit '0' on the way by to negative" | diary | `RR_SIMVER` 9, SPEC 12.9 |
| A kill leaves an explosion and a debris field; salvage and towed cargo later, planned for now | "Eventually the goal will be to be able to 'salvage' from the field ... We can implement those later along" | diary, plan 9 | SPEC 12.10 (built), 12.10.4 (hooks, NOT built) |
| 16 debris pieces, and keep draw room for a future cargo canister | "16 pieces is fine, though keep in mind we will add a dropped cargo polygon canister" | diary (the debris field as wreckage) | SPEC 12.10.7; the canister's room checked |
| Size the memory for growth rather than scrimp | "I specifically asked for a design so we were not constantly skipping features and scrimping for space" | diary (`RR_ABI` 17) | slot M3 and SCR (SPEC 17.21); later superseded by the next row |
| Then: take what it needs, grow automatically, warn early about a 64KB segment | "Take what it needs, only, and when we need more, grow it - and if we start getting close to a 'this 64k segment is actually getting full and it NEEDs to be 64k' then we plan how to break it up ahead of time" | SPEC 2.1 | `RR_ABI` 34: derived slots, the WATCH line (SPEC 2.1, 7.4) |
| "Fail at a real limit" | "fail at 52KB just means it's a 52KB limit instead of a 64KB one" | SPEC 2.1 | `rrbudget.py` |
| COMPOSE per machine: not now | "not really getting us total RAM to develop with" | SPEC 2.2.1 | weighed, not built |
| The read-ahead: use what helps the game's own reads | "would we be using a read method that is sped up by the read ahead cache? If not, that is room we can also end up using" | SPEC 2.3 | the door commands 4 chunks (the measured knee); the ceiling 440 -> 454KB |
| R3D resident, if it costs no real performance | "If we can do it without losing performance, or more than trivial performance, then yes" | SPEC 7.4 | `RR_ABI` 36 |
| No authored second system; system GENERATION before the galaxy | "we'll implement the random system generation work before we move to galaxy" | nav plan 18.4 | galaxy plan stage 1; SPEC 18.1-18.16 |
| The fog: every node and lane visible, scans for here and one lane out | "They can see the map, but only scan systems on a lane they are connected to" | galaxy plan 13.1 (Q2) | SPEC 18.12, 18.19 |
| Visited systems keep their scan | (confirmed) | galaxy plan 13.4 | SPEC 18.19 |
| M and G are each their own toggle | "m/g themselves can be the toggle" | galaxy plan 13.1 (Q4) | SPEC 18.19 |
| No abort in a lane | "No, not needed." | galaxy plan 13.1 (Q7) | SPEC 18.20 |
| Save on exit and on demand; savescumming allowed | "On exit and on demand, if they really want to savescum the system they can" | galaxy plan 13.1 (Q5) | SPEC 18.22 (Esc and F10) |
| Death UPDATES the save; currency for a meta store | "Death ends the current galaxy run. It shouldn't delete a save, just update it. They earn currency to spend in a meta store" | galaxy plan 13.4 | SPEC 18.22 (META, merit) |
| F9 stays the recording's save; save-now is F10; the debugger moves | "F9 is save replay"; "We will rework the keyboard layout later anyway" | galaxy plan 13.4, 13.5 | SPEC 18.17 (Shift+F10), 18.22 (F10) |
| The keyboard layout is reworked later | "We will rework the keyboard layout later anyway" | galaxy plan 13.5 | not yet |
| The galaxy seed is 16 bits | "This doesn't need to be world class random." | galaxy plan 13.5 (Q1) | SPEC 18.17 |
| A lane in a recording carries the whole system record | "mostly for debugging" (left to us) | galaxy plan 13.5 (Q3) | `EVT_SYSREC`, SPEC 18.20 |
| The danger tier comes from the map column | "and we'll add more info to the scan as well when we get to actual gameplay" | galaxy plan 13.5 (Q8) | SPEC 18.17 |
| Generated names, if half decent | "Generated is fine, if they come out half decent." | galaxy plan 13.1 (Q9) | SPEC 18.6 |
| The lane looks like W1, a bending tunnel bent less | "The bending tunnel of squares looks good. W1. Maybe bend slightly less" | galaxy plan 13.1 (Q6) | SPEC 18.20 |
| The debris field's near cost (24.5k on CGA) is accepted | - | galaxy plan 13.5 | SPEC 12.10.7 |
| The overlay goes off at EVERY subspace exit | (confirmed) | galaxy plan 13.5 | SPEC 17.6 |
| Out of combat the station is the contact: its name in the TGT well and its RANGE | (said yes to the station's name) | diary (`RR_ABI` 22) | SPEC 13.5.1 |
| A gate leads only to its own system; the galaxy map is for planning | "Since we have multiple lanegates per system, lets have flying through one go only to the system it goes to. The galaxy map, then, becomes for planning." | SPEC 18.25.1 | the choosing form deleted (`RR_SIMVER` 21) |
| A lane of 6-9 s with a clean entrance and exit | "16 is probably too long. Lets say 6-9 seconds"; "stop spawning new squares (so they 'fly out' at the end)"; "make the squares start appearing far away at first, then fly through. Aka, a clean 'entrance' and 'exit'" | SPEC 18.25.2, 18.25.5 | built |
| No taunt at a system's door | "Upon entering a system, a Taunt is shown before anything else" (the report) | SPEC 18.25.3 | built |
| The tick cap stays 4 (the game slows near a gate rather than skipping) | "Its still fine as it is, probably." | diary (the gate frame measured) | `RR_TICKCAP` 4, SPEC 6.2 |
| Models turned to their eye line, optimised as far as it goes; the cost is accepted pending the owner | "optimize as much as possible" (1.5k in mind); a 1KB table approved, then measured slower and not built | SPEC 11.3.4 | built at 3.75k an object (2.9k average) |
| ONE big item per area | *(relayed)* | this table | the rule today is NAV's "one large thing" out of combat (nav plan 6.5); not yet written into the SPEC |
| Future first-person combat lifted from Wire Arena, as its own module with its own memory set | *(relayed)* | this table | not planned yet |
| A normal station is probably a menu in the viewscreen | *(relayed)* | this table | not planned yet; today's dock is a placeholder screen (SPEC 17.10) |
| The gunship's two side faces kept (the model economy declined) | - | diary (the frame-rate fight) | SPEC 6.5 |
| An interception's START line reuses the Skirmish lines; lines will belong to the enemy PILOT | "They can reuse skirmish lines (skirmish is just a fight); these lines will eventually belong to the enemy pilot, though (one or two pilots per faction, a handful of lines per pilot, and ~6 factions)." | SPEC 12.8.1, 13.5.2 | START reused today; pilot tables per faction not built |
| START means COMBAT ENGAGED, not "an area spawned": some pilots will hail and demand payment first | "we plan to have some pilots negotiate - hail you, and demand payment to let you go. So the start line is 'combat engaged' not 'area spawned'." | this table | not planned yet |
| The player's portrait is the pilot/backstory picked at RUN setup (per run, not per slot) | "during run setup, that you can pick from pilots/backstories. That will become the portrait. Per run, not per save slot, though; so when you don't have an active run, its the last one's pick, or the default for a brand new slot." | ships plan H5 | not built: VANCE for everyone today |
| FPS is on F7 | "F7 does work. Thats fine for now." (F12 is not on the 83-key keyboard) | SPEC 13 | built |
| The whole game, first-person missions included, on ONE 360KB disk | "I'd like to fit this on a single 360k disk. Swapping back and forth every time they want to do a mission won't be practical." | docs/reports/REGULUS-DISK-RAM-2026-12-07.md; SPEC 7.5 | the R3D and VID builds and SCR as deltas BUILT (`RR_ABI` 49): 222 -> 163 clusters; the first-person mode not planned yet |
| DBG is not a release feature | "it doesn't have to fit on the release disk (you can test debug builds off a 720k disk), or in ram" | the report's item 6; SPEC 16 | BUILT (`RR_ABI` 49): `make RRDEBUG=1` / `make regulusdebug`; the release package has no DBG row, part or slot use |
| "Draw each pixel once" means once to the SCREEN, not to a hidden buffer or page; a visible draw-in on a slow page is accepted as progress | "the 'draw each pixel once' normally means 'to the screen', not 'to a hidden buffer/page' - so if we are doing other things non-speed-optimally to fit this rule, we can refactor those"; "instead of a 1s+ pause, we get 'stuff is rendering'" | SPEC 19.14 | the hold's hull filled whole, cells on top: in progress |
| The two fuels' instruments: placement C, either side of the message line, every cockpit's art reworked round them; B kept on record; pips for jump fuel to the ship's capacity; a bar without a number for subspace | "C, but then we also need to rework the art for all the cockpits so it doesn't look out of place. And we could move them down a bit if the art works better that way. Keep B documented, for if we find we need more things in the cockpit area (B would leave those other areas free for that future finding). Pips is fine for jump fuel, empty pips limited to that ship (at its upgrade level)'s capacity. We'll try no number for subspace for now." | SPEC 13.3.2, 13.3.3 | the instruments and the eight cockpits built (`RR_ABI` 50), full tanks until the fuel wave F1 |
| NON-COMBAT ships are a situation the game needs: a ship in the area that is not (yet) a fight | "We will eventually need some civilian encounters (a ship that sells you something, a distress signal ship you can sell fuel to where the ship doesn't move unless you do sell it fuel, etc etc). Also, even pirates will be able to hail you before attacking, and if you pay them they will then jump away. So 'non-combat but there is a ship here' is a situation we need." | this table | not planned yet: needs an NPC state besides attack (idle / hailing / trading / leaving) and the hail dialogue; the civil hull rows exist |
| Spawns will be reworked: what spawns comes from what the system generates, and danger is scanned for | "we'll need to rework spawns in general, and tiers will be something you scan for, and while they generally rise there will be more/less dangerous route spawns. And 'what spawns' is going to depend on what the system generates - the factions in it, the area dangers/their factions, etc. So for now its fine" | SPEC 19.9.1 | today: class promoted by faction and tier (cutter, picket at tier 2, frigate at 3) - a placeholder |
| The run's first save happens during LOADING | "can this happen during 'Loading' so it isn't as jarring a pause? Right now everything draws, then it just pauses." | SPEC 13.2.1 | built: SHL's RRDF_VHOLD, the save in the system's first frame under LOADING... (`RR_ABI` 50) |
