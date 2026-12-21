# REGULUS RUN - the overall plan

**STATUS: FIRST RELEASE (2026-12-18).** Regulus Run goes out in its
first release with Phases 0 to 4 built - combat and the 3D engine,
navigation, generated systems and the galaxy, ships and the hold,
factions and pilots, encounters, missions, trade and contraband, fuel in
units, perks and the Crown Store, the pilots' end missions and the END
fights (REGULUS-SPEC is the contract for all of it). The phase plans are
in [completed/](completed/); **everything left for the next development
round is ONE list, [REGULUS-NEXT-ROUND.md](REGULUS-NEXT-ROUND.md)**, and
what the release itself still owes is
[REGULUS-OUTSTANDING.md](REGULUS-OUTSTANDING.md). This plan stays in
`docs/plans/` as the whole game's design record: the status, *Where we
are*, *Owed*, *Open work* and *Not built* below are the record of
2026-12-08 (`RR_ABI` 111), superseded where they differ by NEXT-ROUND and
the SPEC; sections 1-16 remain the design as written and decided.

**Status (re-synced 2026-12-08, at `7bd0f1d6f`, `RR_ABI` 111,
`RR_SIMVER` 48): Phases 0 to 3 are BUILT and playable; Phase 4a (ships,
the hold, credits, the slots) and the arms before shops are BUILT but for
A4's rest; Phase 4b is PARTLY in (the factions, the station's hail by
faction); the owner is PLAY-TESTING. Phases 5 to 8 are not started (Phase
5's conversation ops are in; the first-person mode is deferred).** *Where
we are*, just below, is the state of the game today; *Owed* and *Open
work, in order* are the work lists, re-marked on 2026-12-08; sections 1 to
16 are the plan as written on 2026-12-05, corrected in place where it is
now built or was decided differently (each correction names the
REGULUS-SPEC section that is now the authority), and 16.1 is every
decision the owner has made since. **Every question still open for the
owner is in [REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md)** (146
entries, Q1-Q184; its *Open now* lists the 84 still open). **Everything
still outstanding to a finished game, costed in RAM, disk and waves, and
whether it fits, is [REGULUS-OUTSTANDING.md](REGULUS-OUTSTANDING.md)**
(2026-12-09).

This is the plan for the whole game. Its phase plans:
[REGULUS-COMBAT-PLAN.md](completed/REGULUS-COMBAT-PLAN.md) (Phases 0 and 1, space
combat and the 3D engine), [REGULUS-NAV-PLAN.md](completed/REGULUS-NAV-PLAN.md)
(Phase 2, systems and subspace), [REGULUS-GALAXY-PLAN.md](completed/REGULUS-GALAXY-PLAN.md)
(Phase 3, system generation, the galaxy and the run),
[REGULUS-SHIPS-PLAN.md](completed/REGULUS-SHIPS-PLAN.md) (Phase 4a, ships, the hold,
credits and the save slots) with its art
[REGULUS-SHIPS-ART.md](completed/REGULUS-SHIPS-ART.md),
[REGULUS-WEAPONS-PLAN.md](completed/REGULUS-WEAPONS-PLAN.md) (the weapons, utilities,
upgrades and fuel that come before shops) and the model catalogue
[REGULUS-PROPS.md](completed/REGULUS-PROPS.md). They are plans, not contracts: the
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

## Where we are (re-synced 2026-12-08)

*Re-written for `7bd0f1d6f` (`RR_ABI` 111, `RR_SIMVER` 48, REGULUS.SAV v8,
`GENVER` 7, `GALVER` 3). The re-sync before it (2026-12-07, `9fba4e30b`,
`RR_ABI` 81) had the arms A0-A5, the stations, pods, the breach, the
arrival's pages and fuel F1 in. Since then, from the owner's play test and
two sessions working on this branch: run entry as two group parts, NEW
RUN's redesigned pages, the conversation engine, earning credits (pods,
salvage by key, wrecks and belts, the recycling yard), the station's detail
panel and the inventory's popup, the factions with their pilots, hulls,
areas and the galaxy scan, eleven new backdrop kinds, kern_mega checked in
both brackets, the windowed title, the save at launch and CONTINUE at the
saved place, the system's pods, the keymap, and the disks in the shipped
set. The owner is still play-testing; what he has not answered is
[REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md)'s* Open now.

### What is built and playable today

From the desktop, `REGULUS.O88` on its own disk (`make regulusdisk`; one
360KB disk holds the whole game; the four `regulus*.img` are in the
shipped set since Q70), on Hercules, CGA, and VGA or EGA in sixteen
colours (mode 0Dh), on kern_big and on kern_mega (on VGA, in both
brackets: *Owed* has the rest); kern_small refuses at launch in words
(`Needs kern_big or mega`):

- **The launch window** (SPEC 15.11): a picture (composition A, the
  CORSAIR over a planet's limb), the name and PRESS ENTER; the About is the
  system's card, *"Contributed by Elendilon"*. The picture is given back at
  every door and read again on the way back (Q140-Q143).
- **The front screen** (SPEC 15.9, 19.7.1; Layout A): the title, the
  turning ship of the selected slot's class, its stat bars and the slot's
  pilot licence card; NEW RUN (or CONTINUE and ABANDON RUN), QUICK
  SKIRMISH; 1-9 pick a slot, D deletes one, O the options; after 20 s the
  attract demo.
- **NEW RUN's pages and hub** (SPEC 15.10, `RR_ABI` 93): SHIPS, PILOT,
  UPGRADES, PERKS, then the HUB with START RUN; each page buys for CROWNS
  and picks for this run, the ship turning in a sub-window. The catalogue
  (`rrship.CATALOGUE`) is a PLACEHOLDER framework (Q1, deferred). A run
  starts DOCKED at the home station and writes nothing until its launch.
- **Nine save slots** (SPEC 19.6, 19.7, 18.22.1): `REGULUS.SAV` v8, one
  pilot a slot with its META and its run. Written at every LEAVE (the
  run's first save is its first launch), on F10 IN PLACE from any mode of
  a run (docked too), at Esc's `LEAVE? Y/N`, at death, at STRANDED and at
  REGULUS. **CONTINUE resumes at the saved place** - that POI, or that
  point in open space, docked if saved docked; a lane's save at the gate
  it was entered by.
- **Quick Skirmish** (SPEC 12, 15; 19.2): any of the eight classes against
  an enemy scaled by the danger tier.
- **The cockpit** (SPEC 13): each class its own art in one layout; the
  gauges, the routing, the top strip, the shared gauge, the two fuels'
  instruments, the utility lamps and notes, portraits that glance and
  speak (every pilot his own face and voice), FPS on F7; the compact and
  full scans; the message line's missile warning (13.3.5).
- **The weapons and utilities** (SPEC 12.7; WEAPONS-PLAN 13): eighteen
  weapons, seventeen utilities, the guns' tracer streaks (the enemy's
  too), heat, draw, pair, EMP, the racks' refill; the utilities on 1 and
  2, COURSER on B, the routing on Z; the enemies armed by tier; a kill's
  weapon drop.
- **A system** (Phase 2, SPEC 17): points of interest and subspace jumps
  on subspace fuel; planets, stations, belts, beacons, wrecks, lanegates
  and **eleven new backdrop kinds** (ringed giant to dyson swarm, SPEC
  11.7, `RR_ABI` 100); the system map (M); scans on X - a POI, a pod's
  contents, a debris field, what is HERE at its real range (17.12.3-17.12.5).
- **The galaxy and the run** (Phase 3, SPEC 18, 21): a generated galaxy of
  six faction sectors, FACTION AREAS in each system (21.5), the GALAXY
  SCAN's lines (21.11) and the FACTS of systems seen (21.14); lanes on
  jump fuel; STRANDED; REGULUS a win stub.
- **Stations** (SPEC 19.18): BUY, SELL, REPAIR, REARM, REFUEL (jump fuel
  LIMITED and selling out, 19.18.10), OUTFIT (upgrades, fits, SELL and
  REMOVE, a bought weapon's first rack free), the DETAIL PANEL under every
  list (19.18.13), a RECYCLING YARD's 150% for scrap; MISSIONS greyed;
  the station's HAIL by its faction (20.7, 21.3); LEAVE launches and saves.
- **The hold** (SPEC 19.13, 19.14): I opens it; Enter shows an item's
  popup (19.18.14); E ejects a stack into a pod; the HULL BREACH says
  `HULL BREACH`, then what it lost (19.5.2).
- **Earning credits** (SPEC 12.10.9-12.10.10, 19.10): PODS on the
  scanner (in a fight too) and towed in; **SALVAGE by R** - every kill's
  field holds at least one load of SCRAP, a WRECK salvaged for SCRAP and a
  BELT mined for ROCK once a run each (36 records shared with the
  stations); **the system's pods** - six listed, saved, put back when you
  return (19.10.5, 19.10.6).
- **Conversations** (SPEC 20): the station's hail and the pirate's
  PARLEY (pay, hand over cargo, fight; every faction's fighters and
  raiders), choices with requirements and things granted (20.13 - the ops
  missions will use).
- **Factions and pilots** (SPEC 21; REGULUS-FACTIONS-PLAN): six factions,
  eighteen pilots with their own portraits and lines (THE PILOT STORE,
  21.8), every faction's hulls and liveries (11.6.2), the pilot picked by
  faction and seed.
- **The keymap** (SPEC 19.12.1-19.12.3; [REGULUS-KEYMAP.md](completed/REGULUS-KEYMAP.md)):
  W/S throttle, A/D to 0 and full, X scan, Ctrl the alt mount, F1 help,
  F2-F5 the graphics options, F6 sound, F7 FPS, F8 or P PAUSE, F9 the
  recording, F10 save in place, Esc `LEAVE? Y/N`, one answer rule, typed
  keys by scancode; a save's note on every screen with a text line.
- **Sound and songs** (SPEC 14): the PC speaker or AdLib.
- **For the developer**: the black box (F9, `rrsim.py play`), the debug
  block and mailbox (`rrprobe.py`); the debugger (Shift+F10) in a debug
  package only (`make regulusdebug`, SPEC 16).

**Not built** (and where it waits): **MISSIONS** (Phase 5; the
conversation ops they need, 20.13, are in); **TRADING as a system** -
supply and demand, prices known ahead (the INTEL contract, SPEC 21.15, and
the SITES contract, SPEC 22, are written, not built); **non-combat
encounters beyond the parley** (a seller, a stranded ship: row 22);
**fuel's outcomes, F2** (drift, ADRIFT, the tanker); **the rare weapons,
A6** (BUILT 2026-12-18, `RR_SIMVER` 85: CORONA and LODESTONE rare kill
loot, LODESTONE's round back a jump, CORONA's burst - SPEC 19.10.3.3,
12.7.11.2-3); **the Crown Store's
real catalogue and the perks** (Q1, after missions); A4's rest (kits,
parts swapped, the passives' readers but GLEANER's, the 8 km scan's
tiers); the memorial screen; the full manual page (Q184). **The
first-person mode**: the owner puts the space game first - the mode may
not exist at all, and is unlikely to fit (Q8, deferred).

### Each phase's real state

| phase | state (2026-12-08, `7bd0f1d6f`) | open remainders |
|---|---|---|
| **0 Foundations** | **BUILT.** The spine, the module ABI, nine slots (X2 retired, `RR_ABI` 108), the budget gate, VID on four adapters, the debug block, `rrprobe`, K2, K3a | K1 not built as a shared tool; the EGA path never run on an EGA (*Owed*) |
| **1 Combat** | **BUILT** (combat plan Waves 0-5 and 7) | Wave 6, the final pass; the frame rate with a backdrop on CGA; locked playback, the script file and `RRBENCH.TXT` (Q82) |
| **2 Areas and subspace** | **BUILT** (nav plan N0-N7; N8 measured, its waste fixed; interlace on by default on an 8088, SPEC 5.3) | the rest of the N8 levers (Q71-Q77) |
| **3 Galaxy and the run** | **BUILT**, and grown by the factions (sectors, areas, the galaxy scan, the facts of systems seen) | G-S5's guest half; the memorial (Q83); G8's pass |
| **4a Ships, the hold, credits, the slots, and the arms before shops** | **BUILT but for A4's rest**; the owner is play-testing. H0-H7, the breach, the stations, the dock and launch, the arms A0-A5, fuel F1, NEW RUN's redesigned pages, earning credits, the detail panel and popup, the keymap, the save's place | A4's kits, parts swapped, the passives' readers, the 8 km scan's tiers; the screens' times (Q47-Q53); H9's final pass |
| 4b Stations proper | **PARTLY**: the factions (SPEC 21) and the station's hail by faction are in; the market is 4a's simple one | the market's depth (supply and demand), parts swapped, MISSIONS' entry; INTEL (21.15) and SITES (22) are contracts only |
| 5 Missions and story | not started (REGULUS is a stub); the conversation ops a mission uses are BUILT (20.13) | missions, dead drops, mission cargo, A6 |
| 6 Meta | CROWNS earned and spent on NEW RUN's pages; the catalogue a placeholder | the CROWN STORE's real stock and the perks (Q1, deferred), the memorial, the manual |
| 7 Tier B | not started | - |
| 8 Surface | the first-person mode: deferred (Q8; the space game first, unlikely to fit) | - |

### The numbers today (MEASURED, `make regulus regulusdisk` at `7bd0f1d6f`)

- **Versions**: `RR_ABI` 111 (`apps/regulus/rrabi.inc`), `RR_SIMVER` 48
  (`tools/rrsim.py`), REGULUS.SAV v8 (`RRRS_V`, `rrship.SL_VER`), `GENVER`
  7 and `GALVER` 3 (`tools/rrgal.py`).
- **The disk**: `REGULUS.O88` is 269,822 bytes, **264 of the 360KB disk's
  354 clusters** (267 used on `regulus360.img` with its folders) - 249 at
  the four small asks, 193 at `RR_ABI` 81.
- **RAM**: the launch claim **374KB** (slots 242, shared segments 96, the
  topic store 18, the composer's home 18) + the spine 19 = **393KB of the
  454KB ceiling: 61KB of headroom** (155KB at `RR_ABI` 81).
- **Each slot's idle bytes** (`rrbudget`; a slot is sized from its largest
  occupant): V 14KB, idle 56 (VIDH; VP 732, VIDC 1,473); W1 25KB (FLT),
  idle **7**; W2 45KB, idle 911 (R3DK; R3DH 1,776, R3DC 4,720, R3DP
  5,975); M1 49KB (SHL), idle 941; S 9KB (SND), idle 649; X1 1KB (DBG, a
  debug package's only); M2 24KB (NAV), idle 101; M3 27KB (SCR), idle 898;
  M4 48KB (STN), idle **7**. The shared segments: STATE 10KB idle 310,
  SCENE 2KB idle 462, COMPOSE 16KB idle 1,028, TABLES 8KB idle 0, MODELS
  45KB idle 0. The topic store 17,440 bytes in 6 topics (of one segment,
  8 topics).
- **What `rrbudget` WATCHES**: R3D's three larger builds (40-44KB of their
  64KB), SHL and STN (48KB each), MODELS (45KB), and both group halves -
  the flight half 59,697 bytes packed (4,816 short of a second read at the
  door), the shell half 63,060 (1,453 short).
- **The spine**: 13,330 bytes of image, 5,402 of bss.

### The numbers that changed the plan's assumptions (history, to 2026-12-07)

*Kept as the record of what moved the plan; today's figures are under
"The numbers today", above. Where a figure below says "today", it means
`RR_ABI` 81's tree.*

**Memory: the model is the build's, not this plan's** (SPEC 2, 7.4, 7.5;
the owner, 2026-12-07: *"Take what it needs, only, and when we need more,
grow it - and if we start getting close to a 'this 64k segment is actually
getting full and it NEEDs to be 64k' then we plan how to break it up ahead
of time."*). This replaces 4.3's fixed slot budgets, its 448KB ceiling,
4.2's 12KB spine gate and 4.6's 75%/90% lines:

- **Every slot is DERIVED** at each build from its largest occupant, rounded
  up to a KB (`rrbudget.py --emit` writes `rrlayout.inc`); a module that
  grows gets a bigger slot at the next build and the launch claim moves
  with it. The shared segments stay hand-sized (STATE 10KB, SCENE 2,
  COMPOSE 16, TABLES 8, MODELS 37 - MODELS grew for the cockpit art) and
  STATE's size is derived since arms A0 (10KB).
- **Every module is resident in its own slot, and there is no module
  cache** (`RR_ABI` 70, SPEC 7.4): VID or its alternates, R3D's four
  builds, FLT, SND, SHL, NAV, SCR and STN. **Since `RR_ABI` 87 (SPEC 7.6)
  what every machine loads is TWO parts** - the flight half (FLT, NAV, SCR,
  the panel TEXT, the ART) and the shell half (SHL, SND, STN, the PROPS,
  the topics) - each ONE read into the top of its block of slots; the
  cockpit composer has a home of its own (+18KB), so STN is never
  displaced and a run's entry reads nothing but its save. MEASURED on the
  5150's three adapters: the first door 30-31 -> 26-27 reads at the same
  ~16 s (it reads STN now), a run's entry 6.9 / 8.9 / 8.7 -> **4.0 / 6.1 /
  6.0 s** (CGA / Hercules / VGA, a WREN), the launch claim 283 -> 297KB.
  Slot M1 also holds, at a door, the base a DELTA is built from (SPEC 7.5).
- **The gate fails only at a real limit** (a 64KB segment, the ceiling),
  and WATCHES anything past 40KB of a segment so a split can be planned;
  R3D's slot W2 is past that line since the speed pass, which the owner
  keeps as a gauge, not a cap.
- **Today** (`make regulus`'s print at `RR_ABI` 81, as relayed by the A5
  wave; SPEC 2 last quotes `RR_ABI` 70's 284KB): **the launch claim and the
  spine about 299KB of the 454KB ceiling, about 155KB of headroom** -
  284KB when the module cache went (`RR_ABI` 70: its 24KB row held a
  second STN, 308KB before), then the arrival's pages, F1, A4 and A5 grew
  STN, FLT, NAV, SCR and VID; a debug package is 3KB more. The ceiling is
  MEASURED free heap (504KB on 640KB kern_big with four drivers) less 18KB
  for the four read-ahead chunks the door commands and a 32KB margin (SPEC
  2.3). Free heap at the door on MartyPC's 640KB machines, measured at
  `RR_ABI` 34: 274.5KB.

**The frame rate against pillar 1's "about 15 fps"** (a budget of 318k
cycles a frame at 15 fps on CGA and VGA, 398k at 12 on Hercules; all
MEASURED, MartyPC, mean frame unless said; frames a second are 4.77M / the
mean). The rows are the speed pass's (SPEC 6.5, `fin1`, 2026-12-07), which
cut the morning's figures by 5-25%; the jump's streaks and the lane were
not re-taken and keep their earlier figures:

| scene | Hercules | CGA | VGA | verdict |
|---|---|---|---|---|
| Skirmish bad scene, no backdrop (SPEC 6.5) | 346k, 13.8 fps | 310k, 15.4 | 274k, 17.4 | **meets** on all three |
| Skirmish bad scene, a planet | 381k, 12.5 | 344k, 13.9 | 301k, 15.8 | CGA short |
| Skirmish bad scene, a nebula (F4 FAST NEBULA is an opt-in cut) | 422k, 11.3 | 378k, 12.6 | 337k, 14.2 | **misses** everywhere |
| A, the overlay, turning (SPEC 17.9.4) | 235k, 20.3 | 249k, 19.2 | 225k, 21.2 | meets at the mean |
| B, the jump's streaks (not re-taken) | 250k, 19.1 | 260k, 18.4 | 238k, 20.1 | meets |
| B, the jump's growing disc | 312k, 15.3 | 281k, 17.0 | 247k, 19.3 | meets |
| C, arrived at a planet | 317k, 15.0 | 291k, 16.4 | 228k, 20.9 | meets |
| D, the dock approach | 400k, 11.9 | 360k, 13.3 | 337k, 14.2 | **misses** (Hercules by 2k) |
| E, a fight in a system before a planet | 594k, 8.0 | 517k, 9.2 | 423k, 11.3 | **misses**; no three levers fit it (SPEC 17.9.3) |
| F, the debris field near | 367k, 13.0 | 345k, 13.8 | 277k, 17.2 | CGA short |
| G, the viewfinder opening (the bench's scene, mean) | 518k | 413k | 369k | a one-off; its first frame alone was 1.4-1.6M before the pass (SPEC 17.9.4) |
| G, the viewfinder turning a prop | 256k, 18.6 | 207k, 23.0 | 193k, 24.7 | meets |
| the lane's tunnel (SPEC 18.21, not re-taken) | 174-193k | 225-246k | 156-175k | meets (19-31 fps), every frame in budget |
| the gate passage (mean / worst tenth) | 523k / 1,064k | 457k / 877k | 373k / 657k | **about 5-7 fps** for the second or two of a passage (the owner: *"Its still fine as it is, probably"*) |

So pillar 1 now holds for the open-space frames, the bad scene with no
backdrop and an arrival at a planet, and is **not met** with a nebula, at
the dock, in a fight before a planet, and on CGA with a planet or near
debris - which is still the decision 17.9.3 leaves the owner (the design
levers, *Owed* below; questions Q71-Q77). The new hulls' frame costs are
SPEC 19.9.1's; the weapons' (A1-A5) are 12.7.9.1-12.7.14 - none moved a
frame by more than noise, the guns' dots made one cheaper.

**Door times** (MEASURED, MartyPC's 5150 twins and the XT's VGA, the 360KB
disk, `RR_ABI` 49, SPEC 7.5): the first door (Enter at the window to the
title's first frame) **14.1-15.8 s**, 29-32 reads - up from 12.2-12.5 s at
`RR_ABI` 36 as the game grew, and about 1.1 s of it the deltas' base read
on the three machines that are not the base (the Hercules beside a colour
card is 0.8 s shorter); a later door **1.2-1.7 s**, no disk; a return door
(STN evicted and read back) **2.7-3.7 s**. **Run entry**: the composer
alone **1.28-1.46 s on CGA, 2.76-3.25 on VGA, 2.91-3.27 on Hercules** after
the fast composer (SPEC 13.2.1; predicted 0.4-1.5, target under 1-1.5 s),
and since the module cache went (`RR_ABI` 70) STN is read back under the
same `LOADING...` (1.5-1.9 s more): the whole entry about **6.2 / 8.4 /
7.7 s** on CGA / Hercules / VGA for a WREN (relayed by the waves; question
Q2). NEW RUN's galaxy **1.35 s** (SPEC 18.18). A
slot's save **0.53-0.69 s** in place, **1.40-1.53 s** the session's first
(the whole file); the load **0.44 s** (SPEC 19.7.2). The front screen's
open **417 / 584 / 623 ms** (CGA / Hercules / VGA, SPEC 15.9.7). The
inventory's open, WREN / ATLAS, **375 / 652 ms on CGA, 514 / 796 on
Hercules, 368 / 650 on VGA** against budgets of 300 / 500 / 300 ms (it was
620-1,413 before the third speed round); a Tab 155-380 ms; its close
213-324 ms (SPEC 19.13, 19.14.3).

**Disk** (MEASURED, `make regulusdisk`): `REGULUS.O88` is **193 of the
360KB disk's 354 clusters** at `RR_ABI` 81 (WEAPONS-PLAN 13: 192 -> 193 with
A4's flight half; 163 at the deltas' merge, `RR_ABI` 49; the topics, the
stations, the arms, the pages and F1 since) - the spine, the module parts with R3D's and VID's other builds and
SCR as DELTAS (SPEC 7.5), the ART, the panel TEXT, the PROPS and the
cockpit composers, every part LZ4-packed; DBG is in a debug package only.
It was 184 clusters in the morning, 222 at its largest the same afternoon.
No data pack (`*.RRD`) ships: KESTREL rides in NAV's image and every other
system is generated (SPEC 17.13, galaxy plan 3.10). The owner's goal is
the whole game, first-person missions included, on this one disk (16.1);
the disk and RAM study's forecast for the rest of the plan is
[docs/reports/REGULUS-DISK-RAM-2026-12-07.md](../reports/REGULUS-DISK-RAM-2026-12-07.md)
(written at 220 clusters, before the deltas).

## Owed (2026-12-07; re-marked 2026-12-08)

Everything the plans, the SPEC and the diary's latest entries leave open
from **Phases 0 to 3, and what belongs to no phase**, deduplicated, each
with where it is written. It is NOT a plan and orders nothing. **What is
open in the current phase (4a and the arms before shops) is not here**: it
is *Open work, in order*, after this list, and the items that moved there
(the dock's launch, the pod, the keyboard rework, the front screen's open)
are named there once. **The items here that wait on the owner's word are
questions in [REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md)**
(Q71-Q83 mostly, and Q130-Q131); this list keeps the work.

### Performance

- **The N8 design levers**: interlace by default PULLED on an 8088, every
  adapter (2026-12-08, SPEC 5.3); the rest not pulled - the planet
  ceiling 900, `BIG_SCALE`, the body held at the fight band's ceiling in
  contact (scene E fits no three levers), NAV's marks on alternate frames,
  the face set-up (SPEC 17.9.3's lever table, 17.9.4; nav plan 10.3, N8).
- **The Skirmish bad scene with a backdrop**: after the speed pass a
  planet misses only on CGA and a nebula on all three adapters (SPEC 6.5;
  F5 FAST BACKDROPS, F4 until the keymap, is the owner's opt-in cut); its next levers are 6.5's
  (the declined gunship economy among them).
- **The viewfinder's opening frame**: 1.4-1.6M cycles; more wants a view
  not drawn whole when it opens - "a design question, not waste" (SPEC
  17.9.4).
- **The prop conversion frame**: a prop's first frame converts it into
  R3D's guest slot, ~170-325k cycles when S opens the viewfinder on it,
  60-75k at an arrival; moving it earlier needs the model id before any
  packet names it, an `RR_ABI` step (SPEC 17.9.4, 11.6).
- **The gate passage**: 0.46M mean and 0.88M worst a frame on CGA after
  the speed pass, ~5-7 fps for a second or two; accepted for now; old-minus-new erasing and span coherence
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
- **The attract demo plays a recorded Skirmish fight**, not a system or a
  generated system: G-S5's guest half (galaxy plan G-S5; SPEC 15.3).
- **The memorial**: META's award is a `CROWNS +n` line on RESULT (19.15);
  the stub META screen G-S12 asked for is not built (galaxy plan G-S12,
  SPEC 18.22). The CROWN exchange itself is Phase 6 (*Open work*).
- **A choice's outcome that changes the run** (the hail's options are data
  with no effect yet; SPEC 17.16, 17.12) - the non-combat encounters of
  *Open work* are where it gets one.
- **The galaxy map on Hercules has no KNOWN SYSTEMS column**, and VGA's map
  has no tier colours (galaxy plan 5.1; SPEC 18.19: *"the plan's tier
  colours are not built"*).
- **The spool's destination marker** while the overlay is off: proposed,
  not built (diary, the owner's eleven).
- ~~**Salvage into SCRAP**~~: BUILT (`RR_ABI` 95-97, SPEC 12.10.9,
  12.10.10): a kill's field, a wreck and a belt, by R; *Open work* row 26.
- **Five props shipped and drawn by nothing**: freighter, lancer, corvette
  and pod (no traffic; H6's pod is R3D's own model 4, not the prop) and
  rock3 (over the cost ceiling, as rock1 is outside KESTREL) - 2,754 bytes
  of the PROPS part (REGULUS-PROPS 1, 8). The ship hulls (CUTTER, PICKET,
  FRIGATE and the eight classes, PROPS ids 30-37) are other models, wired
  since `RR_ABI` 58.
- **The joystick** (section 3): not built.
- **The manual page**: a SHORT page ships (`tools/guide/manuals/REGULUS_O88.md`,
  for the guide gate); the full page is owed before the release (Q184).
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
- **kern_mega's session**: `regulusmega`'s session (Phases 2 to 4a: the
  HOLD and a STATION with STN in M4, NEW RUN, a lane, the deferred saves)
  RAN in a protected-mode bracket as well as a real-mode one on Bochs,
  2026-12-08 (SPEC 6.3; Q80) - kern_mega runs the game on VGA. Still
  owed: those phases on 86Box's mr286 (CGA, Hercules, EGA), `regulus-lane`
  on kern_mega's disks, a 286 with 640KB alone.
- ~~**REC and slot X2**~~: RETIRED (Q69, `RR_ABI` 108, SPEC 2).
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
- ~~**Whether `REGULUS.O88` joins `$(SHIPIMGS)`**~~: it does (Q70, Q121):
  the four `regulus*.img`, the live media, the release zip's inventory and
  so every Setup disk's catalog - not the everything floppies. Never
  exercised: the Setup wizard's install of it and the release zip.

### Never run on real hardware, or never run at all

- **No real 5150, nor any physical machine**, has run any of it; a field
  run is still to be asked for (combat plan 12; docs/FIELD-MACHINES.md).
- **An EGA**: MartyPC models none; its path was run on a VGA (SPEC 8.3),
  and the front screen's EGA colours only as a VGA's bytes through an
  EGA's palette (diary, the front screen).
- **A 286 with 640KB alone** under kern_mega (SPEC 6.3).
- **A miss on a machine whose disk is really out** (K5's prompt, built at
  the door: SPEC 6.1, 17.13).
- **The game on the QEMU machine the ceiling's free heap was measured on**,
  and a mounted hard-disk volume (SPEC 2.3).
- **A whole 15-minute bracket played through** without setting SND's clock
  (diary, the note that hung).

## Open work, in order (2026-12-07; statuses re-marked 2026-12-08)

*Re-marked at `7bd0f1d6f` (`RR_ABI` 111): a status cell that says
"2026-12-08:" is the change since `9fba4e30b`; the rest of each row is as
written. Rows 28-31 are new.*

**The owner's order for the stretch now done** (2026-12-07, in his words):
*"Work though weapons, new run pages, pods, station docking/stations in
general (shops, services), fuel, utilities, hull breach. I'll be mostly
away, and will give feedback when I get back. You can work in your
preferred order, and a reasonable level of parallelizing agents. Handle
issues and followons as they come up. Keep doc up to date."* Every item
of that list is BUILT at `9fba4e30b` (the table's rows 1-17 and 24), except
the parts of weapons wave A4 that need content nobody has made (kits) or a
later wave (the 8 km scan's tiers, the passives' readers) and F2, which
the weapons plan puts after shops. **The owner is now play-testing**, has
asked for the New Run screens to be redesigned (row 25), and has a list of
questions to answer ([REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md)).

The current phase is **4a** ([REGULUS-SHIPS-PLAN.md](completed/REGULUS-SHIPS-PLAN.md):
ships, the hold, credits, the slots, and the cockpit and front-screen work
that grew out of it) together with **the arms that come before shops**
([REGULUS-WEAPONS-PLAN.md](completed/REGULUS-WEAPONS-PLAN.md) 12.8: "Before shops:
A0-A4 and F1"). Phases 0-3's remainders are *Owed*, above. A status is one
of **BUILT** (merged at `9fba4e30b`), **IN PROGRESS** (on a branch, not
merged), **PARTLY** (part merged; the rest named), **NOT STARTED**
(planned, a contract or a story exists) and **NOT PLANNED** (decided by
the owner, no plan or contract yet). SHIPS-PLAN 6.3 says the same per
story, WEAPONS-PLAN 13 per arms wave.

### The current phase

| # | what | where | status | waits on |
|---|---|---|---|---|
| 1 | Weapons A0: STATE re-laid, the weapon and utility table (18 weapons, 17 utilities, upgrades, enemy fits), the fitted ship v4 with the ARMOURY, `REGULUS.SAV` v4 | WEAPONS-PLAN 9.4, 12.8, 13; SPEC 12.7.1-12.7.8 | **BUILT** (`RR_SIMVER` 25, `RR_ABI` 53) | - |
| 2 | The hulls wired: the five classes fly their own models, CUTTER, PICKET and FRIGATE as enemies, the civil hull rows | SHIPS-PLAN H-S27, 3.5; SPEC 11.6.1, 19.9.1 | **BUILT** (`RR_SIMVER` 26, `RR_ABI` 58) | - |
| 3 | The fuel instruments (placement C, every cockpit's art reworked round them), NEW RUN's first save under `LOADING...`, the top strip's place name | 16.1; SPEC 13.3.2, 13.2.1 | **BUILT** (`RR_ABI` 50); live since F1 (row 16) | - |
| 4 | The scans' remainders (part 2 is BUILT, SPEC 17.12.2): the combat FORM B (a four-line form that leaves the readout row live, so a lock or a missile does not close the small scan); the S rule's two questions | SPEC 17.12.2; SHIPS-PLAN 7 | 2026-12-08: **BUILT another way** (Q3's design B3): no threat closes the fight's compact scan, the missile warning is the message line's (SPEC 17.12.2, 13.3.5); Form B itself not chosen, not built. The strip's `KESKESKESK` is FIXED (SPEC 13.1.1) | the owner: Q45, Q46 |
| 5 | The inventory's remaining speed (the third round is BUILT, SPEC 19.14.3: WREN opens 375 / 514 / 368 ms, ATLAS about twice the budgets): the sweep and the edge step in one pass, a cell's text through the aligned path; SHIP's call-outs (not built) | SHIPS-PLAN H-S18; SPEC 19.14.3 | PARTLY | the owner: Q49, Q50 |
| 6 | H3, the TEXT TOPICS (TUTOR, STORY, SHIPS, STATION) and THE TOPIC STORE (held in RAM, 5KB) | SHIPS-PLAN H3; SPEC 19.11.1, 19.11.2 | **BUILT** (`RR_ABI` 55, 56); every word a first draft | the owner: Q54, Q61 |
| 7 | H5, the NEW RUN pages: the Exchange (stub), ship select with locks, the pilot, perks (stub), the seed (typed in debug mode); `rrderive.inc` and CONTINUE's derived block; the starter credits (500) | SHIPS-PLAN H-S6 to H-S11, H-S17; SPEC 15.10, 12.7.13 | **BUILT** (`RR_ABI` 56; the derived ship 72; the licence card's pilot, Shift+F10 debug mode, 76); 2026-12-08: REDESIGNED and BUILT (row 25). Not built: the title's DEBUG corner, SETUP's KESTREL | - |
| 8 | H6, PODS: drawn (R3D's model 4), scanned, flown into and taken into the hold; a kill's pod | SHIPS-PLAN H-S19, H-S20; SPEC 19.10.1, 19.10.2 | **BUILT** (`RR_ABI` 73, `RR_SIMVER` 33); 2026-12-08: the system's pods - six listed, saved, PUT BACK on a return, two spread apart, unseen pods' records freed (`RR_ABI` 106, `RR_SIMVER` 45-48, SPEC 19.10.5, 19.10.6); a pod on the scanner in a fight (17.12.4); salvage (row 26). Not drawn during a fight (Q5: keep) | the owner: Q64 |
| 9 | The hull breach APPLIED (SCR, `HULL BREACH`, the re-derive) | SHIPS-PLAN H-S21; SPEC 19.5.1 | **BUILT** (`RR_ABI` 75); 2026-12-08: the note names what was lost after `HULL BREACH`, 1 s and 4 s (Q65, Q120; `RR_ABI` 107, SPEC 19.5.2) | the owner: Q67 |
| 10 | H7, THE ARRIVAL: NEW RUN and CONTINUE docked, LAUNCH, the dock opening STN's station screen; the tutorial (once a slot) and the backstory talk (once a run), H and T | SHIPS-PLAN H-S22, H-S24 to H-S26; SPEC 17.10, 18.22, 19.13.1, 19.18.6 | **BUILT** (`RR_ABI` 72, 76, 78). Not built: H on the title, the owner's own words for the talk (the dockmaster's portrait: BUILT 2026-12-09, SPEC 21.8.1) | the owner: Q56-Q61 |
| 11 | Weapons A1: the SPLIT; LONGSHANKS, SERPENTINE, ROOK | WEAPONS-PLAN 13; SPEC 12.7.9 | **BUILT** (`RR_SIMVER` 27, `RR_ABI` 60) | - |
| 12 | Weapons A2: the guns (tracer dots), WARDEN's and SCEPTRE's arcs, FOWLER's burst, STARLING's lock and turn | WEAPONS-PLAN 13; SPEC 12.7.10 | **BUILT** (`RR_SIMVER` 28, `RR_ABI` 61) | the owner: Q6, Q10 |
| 13 | Weapons A3: HEAT, DRAW, PAIR, EMP, TRUE, NOVA, the racks' refill, the flares; `DRW` and `HOT` on the gauge | WEAPONS-PLAN 13; SPEC 12.7.11 | **BUILT** (`RR_SIMVER` 30, `RR_ABI` 67); LODESTONE's round back a jump and CORONA's own look BUILT at `RR_SIMVER` 85 (SPEC 12.7.11.2-3) | the owner: Q11, Q12 |
| 14 | Utilities' EFFECTS (A3u), the keys U, V, B; the HUD's lamps and NOTEs | WEAPONS-PLAN 13; SPEC 12.7.12, 13.3.4 | **BUILT** (`RR_SIMVER` 31, `RR_ABI` 69; the lamps and notes `RR_ABI` 79) | the owner: Q13-Q16 |
| 15 | Weapons A4, the PARTS: upgrades bought, weapons and utilities fitted for the fee, the ARMOURY, REARM, the derived ship flown; kits, parts swapped, the passives' readers (PANNIER, GLEANER, WARHORN, HUSH, PRIESTHOLE), the 8 km scan's tiers | WEAPONS-PLAN 11.8, 12.3, 12.8, 13; SPEC 19.18.5, 12.7.13 | PARTLY: STN's half and the flight's half BUILT (`RR_ABI` 62, 72, 79); weight as cargo only BUILT. Not built: kits (no kit items exist), parts swapped, the passives' readers, the 8 km scan's tiers | the owner: Q7, Q19, Q30 |
| 16 | F1, FUEL: two tanks, a lane's and a jump's costs, the refusals, STRANDED, the interim guard, the instruments live, the maps' and pages' fuel lines | WEAPONS-PLAN 12.2, 13; SPEC 13.3.2, 17.8.1, 18.20.1, 19.18.4 | **BUILT** (`RR_ABI` 77, `RR_SIMVER` 35); the owner's bug (the SUB bar not refilled until LEAVE) FIXED (`RR_ABI` 82, SPEC 19.18.9); jump fuel's STOCK limited (`RR_ABI` 83, 19.18.10); 2026-12-08: the galaxy scan's `FUEL SOLD` and the tank in lanes (21.14). Not built: F2 | the owner: Q4, Q38-Q43 |
| 17 | The STATIONS: the record (services, stock, prices), REPAIR, REARM, REFUEL, OUTFIT, BUY, SELL, the dock syncing the record and the launch applying it | SHIPS-PLAN H-S22; SPEC 19.18 | **BUILT** (`RR_ABI` 62, 72). Missing: MISSIONS (Phase 5) | the owner: Q29-Q37 |
| 18 | The SCREENS' TIMES: run entry about 6.2 / 8.4 / 7.7 s (the composer 1.3-3.3 s of it, the faster composer BUILT, and STN read back since the module cache went); the front screen's open 417 / 584 / 623 ms against ~300; ~222 transient pixels on VGA's title open; a New Run page 0.4-0.6 s; a lone Hercules' idle title 6.8k cycles over the ship alone; the inventory's open (row 5) | SPEC 13.2.1, 15.9.5, 15.9.7, 15.10, 11.3.5, 7.4 | PARTLY: each cut once or twice, none at its budget; the module cache removed (`RR_ABI` 70); 2026-12-08: run entry **4.0 / 6.1 / 6.0 s** as two group parts (Q2, `RR_ABI` 87, SPEC 7.6); NEW RUN's redesigned pages 0.70-0.75 s CGA, 0.87-1.11 VGA, 1.06-1.28 Hercules | the owner: Q47, Q51-Q53 |
| 19 | The inventory's remainders: Enter's marking of several cells, item icons (no icon font) | SHIPS-PLAN H-S16, H-S18 | PARTLY (the cargo slowing is BUILT, `RR_ABI` 72); 2026-12-08: item ICONS BUILT (16 x 16, the detail panel and the popup, SPEC 19.18.13, 19.18.14). Not built: marking several cells | nothing |
| 20 | The KEY REBINDING rework: the whole key map, F9/F10, P, I, H, T, the utilities' U, V and B, ARBALEST's release | 16.1; WEAPONS-PLAN 10.5; SPEC 19.12 | 2026-12-08: **BUILT** (`RR_ABI` 111, SPEC 19.12.1-19.12.3, [REGULUS-KEYMAP.md](completed/REGULUS-KEYMAP.md)): WASD, X scan, F1 help, F2-F6, F8/P pause, F10 in place, `LEAVE? Y/N`, utilities 1 and 2, routing Z, scancodes | the owner: Q171-Q174 |
| 21 | PILOTS per faction: one or two a faction, about six factions, a handful of lines each, their portraits; START means combat engaged | 16.1; SPEC 13.5.2 | PARTLY: the pilot id per spawned enemy and its lookup; the player's pilot per run (row 7); START counted when combat is ENGAGED (a parley's end, SPEC 20.8); the pilot SPEAKS in a conversation (`who pilot`, SPEC 20.2). `RR_SIMVER` 41 (SPEC 21): SIX FACTIONS and EIGHTEEN pilots (`tools/rrfac.py`), two a faction picked by the row, their names on the hail and in the parley, the stations' hails and the parleys by faction, sixteen new portraits drawn. `RR_ABI` 101, `RR_SIMVER` 43: THE PILOT STORE (SPEC 21.8) - each pilot's own face and lines in the cockpit, the hail and the conversation, the player's by the run's card - and the pick by the seed, so every faction's both pilots are met. 2026-12-08: **the factions' plan is BUILT but the met talks' `unlock`** - faction AREAS and the second faction (`GENVER` 6, `GALVER` 3, `RR_ABI` 104, SPEC 21.5), the hulls and liveries (`RR_ABI` 99), the galaxy scan (21.11), the facts of systems seen (`RR_ABI` 110, 21.14) | the owner: Q108-Q110 |
| 22 | NON-COMBAT ENCOUNTERS: an NPC state besides attack (idle, hailing, trading, leaving), the hail with outcomes, a pirate paid off, a seller, a stranded ship that buys fuel; spawns reworked from what the system generates | 16.1; SPEC 19.9.1 | STARTED (`RR_SIMVER` 38): the CONVERSATION engine with outcomes (SPEC 20), the first non-attack NPC state `AI_HOLD` (a parley: steers to you, stops, fires nothing, engages when its patience runs out or it is hit), the pirate paid off (`leave`: it jumps away) or handed the hold. NOT YET: a ship present with no fight at all (a seller, the stranded ship), spawns from what the system generates - the ops they need are RESERVED (SPEC 20.10). `RR_ABI` 98 (SPEC 21.3): a parley per faction, the player pilots' meetings drafted (`unlock` reserved); `RR_ABI` 101: every faction's fighter and raider rows parley | Q28: the plan of its own; the civil spawn rule |
| 23 | H9, THE FINAL PASS: the regulus soak union, `test-full`, kern_mega (a slot saved in a real-mode bracket, STN), every screen's cost on three adapters, the owner's look | SHIPS-PLAN H9; 10.1 | NOT STARTED. The owner's rule meanwhile: an agent runs no soak it did not just write; soaks find regressions every few rounds (16.1) | everything above that is to merge with Phase 4a |
| 24 | Weapons A5: the enemies by tier, their HEAT, ARC and PAIR, MANTLE on the heavy hulls, a kill's weapon drop | WEAPONS-PLAN 10.6, 13; SPEC 12.7.14, 19.9.2, 19.10.3 | **BUILT** (`RR_SIMVER` 36, `RR_ABI` 81): every number INVENTED for the play test | the owner: Q22-Q26 |
| 26 | **EARNING CREDITS, the basic ways** (the owner, 16.1): PODS on the scanner (out of a fight: their own blip, `POD`, RNG) and towed into the hold (the pick-up); SALVAGE - near a debris field, slow, out of contact: a load of SCRAP into the hold with the pieces flying into the hatch, one to three loads, the field consumed; SCRAP sold at any market and for 150% at a RECYCLING YARD (a station named YARDS: its title, its hail's services); `rrship.py earn` the scale | SPEC 12.10.9, 13.5.1, 19.10.4, 19.18.12 | **BUILT** (`RR_ABI` 95, `RR_SIMVER` 39); 2026-12-08: a pod on the scanner DURING a fight (17.12.4), SALVAGE BY R with WRECKS (SCRAP) and BELTS (ROCK) once a run (`RR_ABI` 97, 12.10.10), every kill's field at least one load and the drawn reach (`RR_SIMVER` 46-47, 12.10.10.1-2), the debris field's scan (17.12.5). Not built: the scan's BUYS SCRAP line, a salvage sound; every number a first pass | the owner: Q87, Q88, Q102, Q103, Q105 (balance) |
| 25 | **THE NEW RUN SCREENS, REDESIGNED** (the owner, 16.1): a **New Run hub** that moves between the other screens and shows the current choices; a **Crown Store** with items as tiles, not a list of text; a **pilot picker**; a **perk select** (the perks owned, the ones chosen for this run); the ship select keeps the ship in view | 16.1; SPEC 15.10 (today's pages) | 2026-12-08: **BUILT** (`RR_ABI` 93, SPEC 15.10): the hub, the combined buy-and-pick pages, the ship in a sub-window, a PLACEHOLDER catalogue (`rrship.CATALOGUE`) | the owner: Q1 (deferred: what the store sells, what a perk is), Q53 (the opens) |
| 27 | **NEW BACKDROP KINDS** (the owner's pick of eleven from [REGULUS-BACKDROPS.md](completed/REGULUS-BACKDROPS.md)): ringed giant, moon system, binary star, pulsar, black hole, shattered planet, spiral galaxy, comet, rock field, three derelicts, the dyson swarm; F4 FAST BACKDROPS | SPEC 11.7, 17.1.1-17.1.3, 18.4.1 steps 10b-10c, 6.5.1, 12.6, 18.8.2 (c) | DONE (`RR_ABI` 100, `GENVER` 5): all eleven DRAWN, FULL and FAST, exact on all four R3D cores; the star and planet kinds a body's FORM; the comet, rock field and derelicts LOCAL things with a backdrop from afar and a prop up close (props 49-52, each under the station's ceiling at 150 m); the galaxy a decoration; the dyson REGULUS' own (never generated). Six kinds' FAST still over the nebula's worst tenth: the cheapest cut for each is proposed in 6.5.1, none applied | the owner: whether to take the six FAST cuts; whether the dear FULL kinds ship as they are |
| 28 | **CONVERSATIONS' mission ops**: a choice's REQUIREMENT (N of a resource), things granted, installs and ship upgrades a talk grants | SPEC 20.13, 20.13.1, 20.13.2 | **BUILT** (`RR_ABI` 103, 105, 109) - for missions, which are not started | - |
| 29 | **THE SAVE AT LAUNCH, CONTINUE AT THE SAVED PLACE** (the owner's Q31, Q34) | SPEC 18.22.1 | **BUILT** (`RR_ABI` 106, built as 103, `RR_SIMVER` 45, REGULUS.SAV v7 then v8) | - |
| 30 | **THE WINDOWED TITLE** (a picture, the name, PRESS ENTER; the system's About card) and **the disks SHIPPED** (`$(SHIPIMGS)`, the live media, the release zip and the Setup catalog) | SPEC 15.11, 10 | **BUILT** (Q70, Q121, Q140-Q143); the Setup wizard's install and the zip never exercised; the full manual page owed (Q184) | - |
| 31 | **INTEL** (what the run learns of systems not seen) and **SITES** (encounter locations and high-value points of interest): the knowledge missions, encounters and trading need | SPEC 21.15, 22 | NOT STARTED: CONTRACTS written (2026-12-08, for `RR_ABI` 112 and 113, REGULUS.SAV v9 and v10) | their waves |

### What belongs to later phases

| what | phase | where | what is already in place |
|---|---|---|---|
| Factions and the market's depth (supply and demand), parts bought and swapped, MISSIONS at a station | 4b | SHIPS-PLAN 9 | the station record, prices by tier, BUY and SELL, OUTFIT (SPEC 19.18) |
| F2, running out of subspace fuel: drift and ADRIFT, the distress beacon, the TANKER, the pirate's fuel drop, the gas cloud | after shops | WEAPONS-PLAN 12.2, 12.8 | F1's `nv_sdry` hook, the pods, `EVT_FUEL` reserved |
| A6, the rare weapons (CORONA's own look, LODESTONE's round back a jump) - **BUILT 2026-12-18** (`RR_SIMVER` 85: rare KILL LOOT rather than a chain's, the owner's; SPEC 19.10.3.3, 12.7.11.2-3) | with Phase 5 | WEAPONS-PLAN 10.6 | both in the table and in the simulation (A3) |
| Salvage's next steps: the loot record's PARTS / WEAPON / MODULE classes, missions, trade routes and bounties as further ways to earn (a WRECK or BELT worked is BUILT, row 26) | 4b, 5 | SHIPS-PLAN 8, 9; SPEC 12.10.4, 12.10.9 | row 26: salvage of a kill's field into SCRAP, MAGPIE and GLEANER's bonus, the recycling yard |
| DEAD-DROP missions (a pod's loot record kept by node and put back on a return) | 5 | SHIPS-PLAN 9; SPEC 19.10 | the loot record outlives the area |
| MISSION CARGO (an eject asks twice and cancels its mission) | 5 | SPEC 19.4 | STN's second question is built; the mission record is Phase 5's |
| The CROWN STORE's purchases: unlocks, perk slots and perks, jump-fuel capacity first, a third utility slot, WEAPONS-PLAN 12.4's other candidates | 6 (its screens are row 25's) | WEAPONS-PLAN 12.4; SHIPS-PLAN H-S6 | META's `unlocked`, `perk_slots`, `perks_owned`, `store`; the class unlock costs |
| MASTHEAD and LANTERN's sensor with the galaxy map's scan phase; a known destination's jump fuel on the map | later | WEAPONS-PLAN 11.4; SPEC 18.20.1 | - |
| The demo inside the title's view | an option, maybe never | SPEC 15.9.4 | - |
| A first-person mode lifted from Wire Arena, its own module and memory, on the same 360KB disk - DEFERRED: the owner puts the space game first; it may not exist at all, and is unlikely to fit (Q8) | 8 or its own | 16.1; the disk and RAM study; [../reports/REGULUS-FPS-MEMORY-2026-12-08.md](../reports/REGULUS-FPS-MEMORY-2026-12-08.md) | 90 clusters free (264 of 354); 61KB of RAM headroom (2026-12-08) |
| Tier B (VGA resolution on a 286) | 7 | 10 | the deltas make a new R3D build ~14KB on the disk (the study's item 5) |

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
| **2 Areas and subspace** | a system of points of interest, the subspace overlay and jump, stations as backdrops and a docking stub. Planned in [REGULUS-NAV-PLAN.md](completed/REGULUS-NAV-PLAN.md) | `NAV` | **BUILT** (N0-N7) with `SCR` (slot M3) and the PROPS; N8 measured, its levers open; the dock's launch BUILT with Phase 4a (`RR_ABI` 72) |
| **3 Galaxy and the run** ([REGULUS-GALAXY-PLAN.md](completed/REGULUS-GALAXY-PLAN.md): system generation first, then the galaxy) | the lane map, the seeded galaxy, the run loop from start to death | `GAL` | **BUILT** (G0-G7 and the owner's changes of 2026-12-07) with NO `GAL` module: the generators ride in NAV, the map in SCR; G-S5's guest half, G-S12's memorial and G8 open |
| **4 Stations** | trade, outfitting and ship design, the economy, factions | `STN`, `OUT` | split in two (SHIPS-PLAN 9): **4a** ships, the hold, credits and the save slots, with the arms before shops (WEAPONS-PLAN) - **NEARLY BUILT** (H0-H7, the stations, the arms A0-A5 and fuel F1, `STN` in slot M4; the owner is play-testing; the rest is *Open work, in order*); **4b** stations proper (the market, prices, parts bought, factions) - not started |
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
2026-12-07), because no content has grown into data packs yet. *At
`RR_ABI` 49 it is 163 of 354, with R3D's and VID's other builds and SCR
as deltas (SPEC 7.5), and the owner has made one 360KB disk the goal for
the whole game, first-person missions included (16.1); the first door is
14.1-15.8 s (*Where we are*). At `RR_ABI` 81 it is 193 of 354 (the topics,
the stations, the arms, the pages and F1 since).*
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
the game), the diary, this plan and its six companions (the header). The
code: `apps/regulus/` - the spine `regulus.asm`; the modules `rrvid.asm`
(VIDH, VIDC), `rrvp.asm` (VP), `rr3d.asm` (R3DK, R3DH, R3DC, R3DP),
`rrflt.asm`, `rrsnd.asm`, `rrshl.asm`, `rrdbg.asm`, `rrnav.asm` (with the
generators `rrgen.inc`, `rrgalg.inc` and the lane `rrlane.inc`) and
`rrscr.asm` (with the galaxy map `rrgmap.inc`), `rrstn.asm` (STN: the
inventory and the station screen, slot M4); `rrabi.inc`; the art,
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
| `tools/rrship.py`, `tools/rrshipart.py` | Phase 4a's reference: the classes, derivation, hold, breach, repair, the slot file, the inventory's and station's words; the hulls' outlines and masks (SPEC 19) |
| `tools/rrtitle.py`, `tools/rrshlbench.py`, `tools/rrtitlebench.py` | the front screen's licence text; SHL's pages and the title measured on MartyPC (SPEC 15.9) |
| `tools/rrckemu.py` | the cockpit composer's streams under Unicorn (SPEC 13.2.1) |
| `tools/rrdelta.py` | a module stored as a delta against its base, proved byte for byte (SPEC 7.5) |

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
| the arena wastes memory | **came true, then answered**: by `RR_ABI` 31 the hand-kept slots were 30-40% idle and the claim 410KB of 440; the derived layout and the PIN residency took it to 243KB of 454 (SPEC 2, 7.4); Phase 4a's growth (STN in a slot and in the cache, the cockpit art) took claim and spine to 314KB, and NAV and SCR resident in their own slots with no cache copy brought it back to 275KB (`RR_ABI` 49, SPEC 2, 7.5) |
| 16 colours cost too much on an 8088 | answered: D6 measured the planar raster within 4% of CGA's (SPEC 8.3); never run on a real EGA |
| roll costs the tick budget | answered: roll is in, held axes turned round robin in half steps (SPEC 12.5, 12.5.1); the worst tick is ~20.4k on the guest against a 13,000 budget (SPEC 12.5.3, *Owed*) |
| weak perspective looks flat on a large station close up | **came true in another form**: weak perspective turned stations, fields and planets' lit sides as the view swung, and froze then popped the lanegate. Answered by the TRUE-perspective path for the gate (SPEC 11.3.3) and the eye-line turn for every model (11.3.4), the lit side and the field read in their own frame (17.9, 12.10.7) |
| kern_mega's real-mode bracket cannot load modules | it cannot read a part, so nothing reads inside any bracket: the cache and the return door on every kernel (SPEC 6.3, 7.4) |
| the plan is too big | holding: each phase was playable alone; Phase 4a is in progress and 4b-8 remain |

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
landed. Rows marked *(relayed)* were given for a re-sync (2026-12-07)
and are written down here for the first time. **Phase 4a's own answers
are not repeated here**: the ships, the hold, the slots and the inventory
are REGULUS-SHIPS-PLAN 8, and the weapons, utilities, upgrades and fuel are
REGULUS-WEAPONS-PLAN 9.0, 10, 11 and 12.0, each in the owner's words; the
first two rows below point at them. *Where it landed* is as of
`9fba4e30b`; "in progress" means on a branch not merged yet. What the
owner has NOT decided yet is
[REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md).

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
| The keyboard layout is reworked later | "We will rework the keyboard layout later anyway" | galaxy plan 13.5 | BUILT 2026-12-08 (SPEC 19.12.2, `RR_ABI` 111) |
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
| Run entry: neither time nor memory as asked - everything but the renderer and the cockpit art as ONE part, or two (open question Q2, 2026-12-08) | "I have what I think is a better disk structure to solve many problems. Right now we do, if I'm counting my bars on game load right, ~14 individual disk reads. We always load everything except the individual renderer type and the cockpit art, so we can store the rest as one 'part' on disk. Or two parts (if FPS only needs half our ram, see below). Inventory isn't some special consideration is it? It can load along with everything else." And: "my guess is we're going to need to free and reload that 'everything part' - or the 'half of everything part' at least." | REGULUS-OPEN-QUESTIONS Q2 | `RR_ABI` 87, SPEC 7.6: the flight half and the shell half, a read each; the composer's home; the reload seam (7.6.3) |
| Models turned to their eye line, optimised as far as it goes; the cost is accepted pending the owner | "optimize as much as possible" (1.5k in mind); a 1KB table approved, then measured slower and not built | SPEC 11.3.4 | built at 3.75k an object (2.9k average) |
| ONE big item per area | *(relayed)* | this table | the rule today is NAV's "one large thing" out of combat (nav plan 6.5); not yet written into the SPEC |
| Future first-person combat lifted from Wire Arena, as its own module with its own memory set | *(relayed)* | this table | not planned yet |
| A normal station is probably a menu in the viewscreen | *(relayed)* | this table | not planned yet; today's dock is a placeholder screen (SPEC 17.10) |
| The gunship's two side faces kept (the model economy declined) | - | diary (the frame-rate fight) | SPEC 6.5 |
| An interception's START line reuses the Skirmish lines; lines will belong to the enemy PILOT | "They can reuse skirmish lines (skirmish is just a fight); these lines will eventually belong to the enemy pilot, though (one or two pilots per faction, a handful of lines per pilot, and ~6 factions)." | SPEC 12.8.1, 13.5.2 | START reused today; pilot tables per faction not built |
| The pirate's parley: SOMETIMES, not every pirate interception; the demands balanced later; no memory of a paid pirate; HAND OVER CARGO takes trade goods only, no selection | "Yes, only sometimes the hail and offer when interdicted by a pirate." - "Given current prices this is probably too high, but we'll balance when we get some form of economy running." - "Each interdiction is its own event; they are not actually 'the same pirate'." - "Only cargo; we can keep this simple and not provide a 'what cargo' selection." (2026-12-08) | SPEC 20.8, 20.12 | **BUILT**: `rrnav.PARLEY_ODDS` 128 of 256 on the recorded seed; `takecargo` items 1-8; `rrnav.DEMAND` unchanged (the economy pass, Q28) |
| START means COMBAT ENGAGED, not "an area spawned": some pilots will hail and demand payment first | "we plan to have some pilots negotiate - hail you, and demand payment to let you go. So the start line is 'combat engaged' not 'area spawned'." | SPEC 20.8 | **BUILT** (`RR_SIMVER` 38): a PARLEY spawn holds (`AI_HOLD`) and hails; pay and it jumps away, refuse and it engages - the fight is counted, and START spoken, then |
| The player's portrait is the pilot/backstory picked at RUN setup (per run, not per slot) | "during run setup, that you can pick from pilots/backstories. That will become the portrait. Per run, not per save slot, though; so when you don't have an active run, its the last one's pick, or the default for a brand new slot." | ships plan H5 | BUILT (`RR_ABI` 56, 76): NEW RUN's pilot page, the licence card shows the last run's pick (META's `last_bg`); one pilot, VANCE, and a card waiting for art |
| FPS is on F7 | "F7 does work. Thats fine for now." (F12 is not on the 83-key keyboard) | SPEC 13 | built |
| Phase 4a: the class names WREN, KITE, CORSAIR, MASTIFF, PILGRIM, ATLAS (then LANTERN, MAGPIE); CROWNS the currency outside a run, credits a run's; unlocks per slot; ARMOUR a stat that does not wear, hull costing credits to repair; routing in three states; the hold, the pod, the tabs, the breach | "Crowns is perfect, yes, fits the theme"; "Unlocks are per slot - a slot is a save, and a save has its own progression." - the rest in SHIPS-PLAN 8 | REGULUS-SHIPS-PLAN 8 | SPEC 19; what is built per story is SHIPS-PLAN 6.3 |
| The weapons (eighteen), the utilities (seventeen), upgrades that belong, slots swapped for a fee, ammunition for four fights, two fuels and running out, one shared gauge, the jammer at 4 km, weight only cargo, every ship scans at 8 km | the four rounds in the owner's words | REGULUS-WEAPONS-PLAN 9.0, 10, 11, 12.0 | BUILT: A0-A3u, A4's two halves (not kits, parts swapped, the passives' readers, the 8 km tiers), A5, F1 (WEAPONS-PLAN 13); the shared gauge's four sources (SPEC 13.3.1) |
| Every ship its own cockpit, ONE layout for all eight, as long as the ships stay distinct in mono and on CGA | "if we can make it distinct in mono/cga, then we can go with same positions" | SPEC 13.2.1; diary (the cockpits, part 1) | built (`RR_ABI` 41) |
| The cockpit art stored small (rectangles, lines, paths) and composed once, at run entry, for the picked ship | "start the cockpit build with the recommended scheme" | SPEC 13.2.1 | built; run entry 1.3-5.1 s against 0.4-1.5 predicted (*Open work* 18) |
| The cockpit layout approved picture by picture: the top strip's white line gone and its text where it was; ARMOUR a third gauge; the routing as three fixed states shown at once | "I do like the three gauge look" | SPEC 13.2.1 | built |
| Factions colour NPC ships, never the player's cockpit: no faction badge, no canopy tint | *(relayed)* | SPEC 13.2.1 | the cockpits carry no faction mark; NPC faction colours BUILT as the livery on a shared hull (SPEC 11.6.3, 19.9.4) |
| Run entry says what it is doing and the music does not freeze | "We can afford to load here, but we need to tell the user what we are doing, and not freeze the music. 'Loading ...' is fine." | SPEC 13.2.1; diary (run entry) | built: `LOADING...` in the view, the composer and NAV's generators service the sound |
| Compact scans take the RIGHT PANEL only, and the S rule: a compact scan that came up by itself takes S to the full scan; otherwise the first S brings up the compact scan and the second the full one | "nav/non-viewfinder scans only take the right panel"; "First S if the smaller panel is autodrawn... Second S if the first S brings up the smaller scan" | SPEC 17.12.2 | built (the cockpit's part 2); Form B and two questions open (REGULUS-OPEN-QUESTIONS Q3, Q45, Q46) |
| The front screen: R2 "LICENCE", the title centred with a crown each side, the planet behind, the ship's stats in the view; colour on VGA | "R2, but vertically center the Regulus Run text between the view and the text below, and add crowns to the sides... I like the planet background... The ship stats could go in the upper corner, or fit into the lower right in the view."; "keep it a bit more visually interesting"; "Layout A looks good, with the renderer change." | SPEC 15.9 | built (`RR_ABI` 42); its open time is *Open work* 18 |
| A blank row under the pilot's licence card | "1px breathing room" | SPEC 15.9.1 | built |
| The demo inside the title's view: an option for later | "Demo in the view leaves the player not needing to press a key just to get back to the menu; record it as an option for later, we may do it or not." | SPEC 15.9.4 | not built (*Open work*, later phases) |
| The renderers share their code once and load only the differences | "Could the different renderers share most of their code once, and only need to load the differences? They could still end up in one 'slot' in ram for performance." | SPEC 7.5 | built (`RR_ABI` 49): R3D's and VID's other builds and SCR as deltas |
| The whole game, first-person missions included, on ONE 360KB disk | "I'd like to fit this on a single 360k disk. Swapping back and forth every time they want to do a mission won't be practical." | docs/reports/REGULUS-DISK-RAM-2026-12-07.md; SPEC 7.5 | the R3D and VID builds and SCR as deltas BUILT (`RR_ABI` 49): 222 -> 163 clusters; the first-person mode not planned yet |
| DBG is not a release feature | "it doesn't have to fit on the release disk (you can test debug builds off a 720k disk), or in ram" | the report's item 6; SPEC 16 | BUILT (`RR_ABI` 49): `make RRDEBUG=1` / `make regulusdebug`; the release package has no DBG row, part or slot use |
| "Draw each pixel once" means once to the SCREEN, not to a hidden buffer or page; a visible draw-in on a slow page is accepted as progress | "the 'draw each pixel once' normally means 'to the screen', not 'to a hidden buffer/page' - so if we are doing other things non-speed-optimally to fit this rule, we can refactor those"; "instead of a 1s+ pause, we get 'stuff is rendering'" | SPEC 19.14, 19.14.2 | built: the hold's hull filled whole, cells on top, the open drawn on the page on the glass |
| The two fuels' instruments: placement C, either side of the message line, every cockpit's art reworked round them; B kept on record; pips for jump fuel to the ship's capacity; a bar without a number for subspace | "C, but then we also need to rework the art for all the cockpits so it doesn't look out of place. And we could move them down a bit if the art works better that way. Keep B documented, for if we find we need more things in the cockpit area (B would leave those other areas free for that future finding). Pips is fine for jump fuel, empty pips limited to that ship (at its upgrade level)'s capacity. We'll try no number for subspace for now." | SPEC 13.3.2, 13.3.3 | BUILT (`RR_ABI` 50; live with F1, `RR_ABI` 77) |
| NON-COMBAT ships are a situation the game needs: a ship in the area that is not (yet) a fight | "We will eventually need some civilian encounters (a ship that sells you something, a distress signal ship you can sell fuel to where the ship doesn't move unless you do sell it fuel, etc etc). Also, even pirates will be able to hail you before attacking, and if you pay them they will then jump away. So 'non-combat but there is a ship here' is a situation we need." | this table | not planned yet: needs an NPC state besides attack (idle / hailing / trading / leaving) and the hail dialogue; the civil hull rows exist (*Open work* row 22; Q28) |
| Spawns will be reworked: what spawns comes from what the system generates, and danger is scanned for | "we'll need to rework spawns in general, and tiers will be something you scan for, and while they generally rise there will be more/less dangerous route spawns. And 'what spawns' is going to depend on what the system generates - the factions in it, the area dangers/their factions, etc. So for now its fine" | SPEC 19.9.1, 19.9.4 | today: a per-faction LADDER by tier picks the hull (19.9.4; 19.9.1's promotion retired) - what the system generates still does not feed it |
| The run's first save happens during LOADING | "can this happen during 'Loading' so it isn't as jarring a pause? Right now everything draws, then it just pauses." | SPEC 13.2.1 | built: SHL's RRDF_VHOLD, the save in the system's first frame under LOADING... (`RR_ABI` 50); superseded (`RR_ABI` 104, SPEC 18.22.1): no save at a run's start, the launch's is the first |
| The owner's order for the stretch: weapons, new run pages, pods, docking and stations (shops, services), fuel, utilities, hull breach | "Work though weapons, new run pages, pods, station docking/stations in general (shops, services), fuel, utilities, hull breach. I'll be mostly away, and will give feedback when I get back. You can work in your preferred order, and a reasonable level of parallelizing agents. Handle issues and followons as they come up. Keep doc up to date." | *Open work, in order* | BUILT but A4's kits, swaps and passives' readers; F2 after shops |
| Agents do not run soaks they did not just write; soaks find regressions, and those are fixed every few rounds | "agents should not be running soaks they didn't just write ... Soaks find regressions, and those can be fixed every few rounds" | this table; 10.1 | the rule the waves work to; when the rounds fall is Q81 |
| The play test has started; the questions hit go to the owner as one list | "Started testing ... please compile a list of questions you hit" | [REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md) | Q1-Q83 then; 146 entries by 2026-12-08, its *Open now* first |
| A bug: the subspace bar does not refill on a purchase until the station is left | "Buying Sub fuel doesn't refill the meter bar until I exit the station" | *Open work* row 16 | IN PROGRESS (a fix) |
| The NEW RUN and Crown Store screens redesigned, with more screen estate: a New Run hub showing the current choices and moving between the Crown Store, Ship Select, Pilot Select and Perk Select; a store of items, not a list of text; a pilot picker; a perk select showing the perks owned and letting the player pick this run's | "The ship selection having the ship in view for a new run is very good. The rest of the new run/crown store screens will need more screen estate ... a 'New Run' screen that lets you move between the other screens and shows your current choices (Crown Store, Ship Select, Pilot Select, Perk Select). A Store with items (not just a list of text), A pilot picker, and a perk select screen (showing what perks you own, and letting you select the ones you want for this run)." | *Open work* row 25 | IN PROGRESS: prototypes; what the store sells is Q1 |
| The Crown Store's stock and the perks are their own design and balance work, after missions and encounters (Q1) | "This will be its own set of design and balance work; not ready for it quite yet (likely comes after missions/encounters)." | [REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md) Q1 | DEFERRED; the New Run screens are built round a PLACEHOLDER catalogue as the framework |
| Run entry (Q2): neither choice - a new disk structure, everything but the renderer build and the cockpit art as ONE part (or two halves), the inventory (STN) read with the rest | "I have what I think is a better disk structure to solve many problems. Right now we do, if I'm counting my bars on game load right, ~14 individual disk reads. We always load everything except the individual renderer type and the cockpit art, so we can store the rest as one 'part' on disk. Or two parts (if FPS only needs half our ram, see below). Inventory isn't some special consideration is it? It can load along with everything else." | Q2 | IN PROGRESS (an agent is building it) |
| The small scan stays up through a missile lock (Q3, Form B); prototype art first for anything that LOOKS different | "Having the scan not close because you got a missile lock would be good. Get me prototype art if we are changing the way anything looks and not just behavior, though." | Q3; SPEC 17.12.2 | IN PROGRESS: mock-ups |
| Fuel balance waits for missions, salvage and encounters (Q4) | "We don't have missions/salvage/encounters with outcomes yet. Current balance of getting to regulus thus barely matters, until we have those systems." | Q4 | DEFERRED; today's numbers stand |
| A pod stays hidden during a fight (Q5) | "This is fine, pods can hide themselves during a fight." | Q5; SPEC 19.10.1 | as built: no third object place |
| The tracer dots (Q6): videos of the options first | "Get me videos of options; the game isn't really in a state I can acquire these naturally to test." | Q6 | IN PROGRESS: videos |
| The tracer dots (Q6), from the videos: cyan streaks on CGA, streaks on Hercules, if fast enough | "Cyan plus streak on CGA, streak on Hercules looks best, if that is performant enough." | Q6; SPEC 12.7.10.3 | BUILT (FRAME only): the eighth-of-the-path streak, the tracer ink cyan on CGA, mode 0Dh's dots kept; measured +12.4k (CGA) / +11.2k (Hercules) cycles a frame with THRESHER, over the 10k line - a sixteenth (+8.0k / +7.4k) offered (Q6) |
| The scan in a fight (Q3), design B3: a lock or a missile no longer closes it; the missile warning in the message line, everywhere | "B3 will help make a missile more noticeable everywhere, so lets do that. For their own lock - they can take the scan down to see that. With the scan up they are reading about them, knowingly covering their own panel." | Q3; SPEC 17.12.2, 13.3.5 | BUILT: SCR's close rule a hit (8 s, the contact, S, Esc as before); VID's `MSL! MISSILE ON YOU` over every other line while it stands |
| The scan in a fight: the enemy's lock stays off the message line, and a HIT no longer closes the scan either (Q3's leftovers) | "No, they can close the scan to get more data back." (the enemy's lock); "No" (should a hit still close it) | Q3; SPEC 17.12.2 | BUILT: no threat closes the fight's compact scan; 8 s (kept, not a threat), the contact gone, a mode set, S, Esc do |
| The tracers' leftovers (Q6): the sixteenth-of-the-path streak shown first; enemy guns as tracers costed | "Show me the 16th in a video please"; "Cost it; probably yes." | Q6; SPEC 12.7.10.3 | behind switches (`FL_STREAK16`, `FL_ETRACE`), recorded and measured; the defaults unchanged until he chooses |
| The tracers, final (Q6): the sixteenth-of-the-path streak ships; enemy guns ship as tracers; the fight scan's 8 s timer stays | "The 16th is cheaper right? They look just fine."; "Yes" (enemy guns as tracers); "That is fine, lets it close after a decent amount of time if they just start fighting and forget it" (the 8 s) | Q6, Q3; SPEC 12.7.10.4, 17.12.2 | BUILT: the switches gone, `regulusframe` holds the enemy's tracers exact |
| A weapon bought or fitted comes with its first rack of ammunition, free (Q7) | "Buying a weapon should include its first set of ammo (no extra charge)" | Q7; SPEC 19.18.6 | NOT BUILT: the fit fills the rack, no charge for the rounds |
| The first-person mode's memory (Q8): a study of "our" Wire Arena (no network, no multiplayer, no desktop interface) in RAM; the mode is still a maybe | "Set an agent to do a study on what our version of wire arena (aka no network, multiplier, desktop interface) would take in ram. FPS is still a 'maybe' - but my guess is we're going to need to free and reload that 'everything part' - or the 'half of everything part' at least. Wire Arena may be 60k on disk with some amount of that not applying to us, but its not 60k in ram." | [../reports/REGULUS-FPS-MEMORY-2026-12-08.md](../reports/REGULUS-FPS-MEMORY-2026-12-08.md); Q8 | STUDY DONE: 99-121KB of RAM and 45-61KB packed; the space half freed holds it (7-12 s back, PREDICTED); the 360KB disk -26 to +20 clusters; Wire Arena draws in TEXT mode. Decision open |
| Refuel chooses how much of each fuel (a sub-screen of REFUEL); jump fuel is STOCKED per station, can sell out, and spawns limited; the stock stored as cheaply as possible | "We'll need the ability to select how much of each fuel; that can be a sub screen of Refuel. Also, stock - stations will need to sell out of jump fuel, and spawn with limited stock amounts (per station, not per system). We can store that as cheaply as possible." | this table; SPEC 19.18.4 | NOT BUILT |
| Conversations: a station HAILS on the first docking (a redock stays "Enter to dock"); one standard screen, the text typed out over time, then a choice (with discussion CHAINS), outcomes tied in as generically as possible so each discussion is cheap to build | "When approaching a station, they should hail you (for the first docking only, redocks can stay 'Enter to dock') ... that screen, with the text typing out over time as it did before, then a choice selection (with support for a discussion 'chain') - should be standardized ... We'll need to tie outcomes into them as well, which should again be as generic as possible so that building any individual discussion is as cheap as possible." | SPEC 20 | **BUILT** (`RR_ABI` 90, `RR_SIMVER` 38): the engine in STN (20.6, 20.11), talks as text compiled into the STORY topic (20.3), ops for conditions and outcomes (20.5); the backstory, the station's first-dock hail (20.7) and the pirate's parley (20.8) run on it |
| The New Run screens: Hub B; Crown Store B with the text kept inside its boxes, and the hub's "crowns" renamed "Upgrades"; Pilot A; perks and ship select combined with the store's pages (perks get checkmarks, a fitting section in the right panel), each both "buy for crowns" and "pick for this run"; SEQUENTIAL - start at the first screen, work through, drop at the Hub, with a way to start once everything needed is picked | "Hub B gives the most detail ... Lets go with that."; "Crown store - B ... keep the text inside its boxes ... rename the hub's 'crowns' to 'Upgrades'."; "For pilot - A."; "Perks/Ship select - we can combine this with the crown store's pages, with perks getting checkmarks and a fitting section in the right panel ... the ships/perks/upgrades screens are both 'buy them for crowns' and 'pick them for this run'."; "Sequential is fine probably. Start them at first screen, work through, drop them at the Hub - with a way to start the game if all options needed are picked." | *Open work* row 25; SPEC 15.10 | IN PROGRESS (the New Run agent's) |
| Pilots are unlocked by missions or by meeting them in runs; the framework now, the content later | "Unlocked by missions/meeting them in runs. We'll get there later, just need the framework now." | this table; SPEC 13.5.2 | framework IN PROGRESS with the New Run screens |
| KRAG: decided later | "decide later ... once we have factions/more pilots" | this table | as built |
| The store's ship tiles: about 2-4KB in all, by how fast they render | "2-4kb total? Depends on how fast they render I think." | this table | proposed: host-made 1bpp silhouettes, 384 bytes for the eight (a Hercules list lies outside R3D's view), `tools/rrnrart.py` |
| The New Run storyboards approved (hub B, the combined SHIPS / UPGRADES / PERKS pages, pilot A) | "Hub and screens look good." | `tools/rrnewrun.py` (the host model), the storyboards of 2026-12-08 | **BUILT** (`RR_ABI` 93; SPEC 15.10) |
| The walk's order: SHIPS, PILOT, UPGRADES, PERKS, then the hub | "Order is ok I think." | `rrnewrun.SEQ` | IN PROGRESS |
| The walk skips UPGRADES when nothing on it is affordable, and PERKS when no perk is owned (and none affordable); both stay reachable from the hub | "Upgrades/Perks - we can skip them if they don't have enough crowns to buy anything on the screen, and if they don't have any perk unlocked to pick for their slot (aka the first run, maybe two)." | `rrnewrun.walk_next` | IN PROGRESS |
| SHIPS: the cursor on an OWNED ship selects it (Tab away takes it); on an unowned ship nothing is selected yet, and the hub greys START RUN with the reason | "If they can tab off the screen, then the cursor on an owned ship can select it; or on an unowned ship, they haven't selected one yet." | `rrnewrun.ships_pick` | IN PROGRESS |
| Tab moves between the pages, Enter acts on the item | "Tab can switch, enter to act is good." | `rrnewrun` (the foot bars) | IN PROGRESS |
| The pages open faster: 0.3-0.8 s, the faster drawing tried first (edges as fills, blank cells not drawn, the multi-colour run) | "Speed optimization for opening would be good; 0.3-0.8 is better than 1-1.8. So faster drawing as the first try." | the storyboards' NOTES (predictions 1.0-1.8 s as drawn) | IN PROGRESS |
| Hercules keeps the 40-column grid with every character drawn twice as wide | "The shots look fine" | `rrnewrun.LAY` | IN PROGRESS |
| The hub: Left and Right as well as Up move the cursor off START RUN | "When on 'Start Run', can left/right as well as 'up' move the selection off 'Start Run'?" | `rrnewrun.HUB_MOVE`; SPEC 15.10 | **BUILT** (`RR_ABI` 93): Up and Left to PERKS, Right to UPGRADES |
| The selected hub panel's outline in a highlight colour on a colour card; the edges may be lines if they look the same | "When one of the four boxes is selected and we're on a color monitor, can we change the color of the selected box's outline? If that is not terribly expensive - and lines are fine, that is what these are, should be the same visually." | SPEC 15.10 | **BUILT**: VAL's (white) on CGA and mode 0Dh, Hercules unchanged; the horizontal edges drawn as lines, pixel-identical - a hub arrow 191 / 226 / 196 ms (CGA / Hercules / VGA), the lines no faster than the glyphs (SPEC 15.10) |
| A utility perk the run's ship has no free slot for: grey with a reason, refuse Enter | "Grey with a reason, and refuse enter" | `rrnewrun.nofit`; SPEC 15.10 | **BUILT**: `NO FREE UTILITY SLOT ON <CLASS>` (KITE, LANTERN today) |
| The hub and pages accepted for now, the real content later | "Hub and screens look good for now, we'll fill them in with the real content soon." | SPEC 15.10 | **BUILT** (`RR_ABI` 93) |
| Purchases are written to the disk when the run starts, not at each purchase | "When the run starts" | this table | IN PROGRESS: a purchase changes META in memory; NEW RUN's first save writes it (RRRQ_NEW); Esc back to the title with a purchase made writes the slot's META once there, so a purchase is neither lost nor counted twice (META holds the totals, not the changes) |
| The first-person mode: text mode kept, as little dropped as possible, and re-planned later | "Wire Arena's text mode is how it gets its performance. It - and two dozen rounds of optimization on it - would be brought over and benefited from. 130kb ram is better than I was thinking - so we'll need to drop less than I was thinking we would. And yes, drop as little as we can will be the way to go."; "Remember we still have missions (non-fps, in game ones)/trade/system and galaxy scanning/pilots/factions/etc to go. I would not be surprised if that took up most of the current slack in ram and disk. So we'll replan, and see if fps at all is still viable, when we get closer" | docs/reports/REGULUS-FPS-MEMORY-2026-12-08.md | not planned; revisit after missions, trade, scanning, pilots and factions |
| OUTFIT gets SELL and REMOVE; ammunition is attached to the weapon | "We need the ability to sell/remove them. This can be a top level item ... Sell/Remove can be above Upgrades. Remove is a small charge just like installing one is ... ammo can be 'attached' to a weapon. Buying/selling one sells its ammo as well. Removing one puts it in the cargo bay. Then there is no gaming the system." | SPEC 19.18 | SPEC 19.18.11 (`RR_ABI` 88, REGULUS.SAV v5) |
| The per-station run record holds 12 stations | "this is fine, no one will go back that far (and if they do, its ok for it to have restocked)" | SPEC 19.18 | built |
| A part may be ANY size: the generic part loader must not carry a 64KB limit (2026-12-08, after the shell half hit one read's 64,513 bytes and the data became a group of their own, SPEC 7.6.5) | "Parts should be able to be any size. Not that this seems to matter here; but the generic part loader shouldn't have that limitation." | SPEC 7.6.6 | `RR_ABI` 91: a group read in as many READ_ATs as it takes, its row `OP_BIG`; a WATCH (not a failure) counts its reads |
| The first ways to EARN CREDITS: pods on the radar and towed into the hold, salvage into a stack of scrap with a small animation, scrap sold at a station and for more at a recycling yard (2026-12-08) | "Next up as well, lets start on a few ways to earn credits. The basic ones first; I'm not sure how much we do or don't have. Cargo pods - tracked on the radar if one exists. Able to tow them into your cargo hold. Salvage - with a small animation. Get near debris, and salvage it to add it to a stack of scrap in your hold. Sell it to a station. Sell it for more to a recycling yard." | SPEC 12.10.9, 13.5.1, 19.10.4, 19.18.12 | `RR_ABI` 95, `RR_SIMVER` 39: salvage automatic like the pick-up, three loads at most a field, the field consumed; the pod the scanner's contact out of a fight; the YARDS station a recycling yard paying 150% for scrap; numbers first passes (`rrship.py earn`) |
