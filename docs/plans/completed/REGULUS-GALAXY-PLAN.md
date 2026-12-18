# REGULUS RUN - system generation, the galaxy and the run (Phase 3)

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Stage 1 and stage 2 are BUILT. Carried: G-S5's guest half (the title's demo from a generated system), G-S12's memorial screen, and G8's kern_mega session beyond VGA; the soak union and `test-full` are the release's final pass. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (re-synced 2026-12-07): BUILT, except two stories and the pass.**
Stage 1 (G0-G3, REGULUS-SPEC 18.1-18.16) and stage 2 (G4-G7, 18.17-18.22),
the owed items after G6 and G7 (18.23), and the owner's changes of
2026-12-07 (18.25: a gate leads to its own system, a 6-9 s lane with a
clean entrance and exit, no taunt at the door) are built and checked on
CGA, Hercules and VGA. **Open:** G-S5's GUEST half (the attract demo still
plays a recorded Skirmish fight, not a generated system), G-S12's memorial
(META's award is a line on RESULT; there is no memorial screen), and G8
(the soak union, `test-full`, kern_mega's session - a protected-mode
bracket never run, `regulus-lane` never run on kern_mega's disks - and the
owner's look). Text the owner has since overruled is marked SUPERSEDED in
place with the SPEC section that replaced it, not deleted; REGULUS-SPEC 18
is the authority wherever this plan and it differ. The remainders are in
REGULUS-PLAN's *Owed* list.

The host reference is: `tools/rrgal.py` generates systems and galaxies, proves
them against `tools/rrnav.py`'s proofs, prices them, and draws every
picture this plan cites. The whole-game plan is
[REGULUS-PLAN.md](../REGULUS-PLAN.md) (sections 8 and 9 are the galaxy and
the roguelite). Phase 2 is [REGULUS-NAV-PLAN.md](REGULUS-NAV-PLAN.md),
and its section 18.4 is the owner's decision that this plan starts from.
What exists today is [../REGULUS-SPEC.md](../../REGULUS-SPEC.md), cited
below as `SPEC n`. This document builds on all three and does not repeat
them.

**The owner's direction (2026-12-06), which orders everything below:**

> Navigation will not make a second system directly, but rather, we'll
> implement the random system generation work before we move to galaxy.
> This will cover all future systems, without needing to store them one by
> one. We can use what is currently available for the initial system
> generation work, and then add more rules about system generation once we
> get to story/mission/game progression.

So **system generation is stage 1 and stands alone.** It is built first
and is playable from SETUP ("SYSTEM <seed>") before any galaxy, lane or run
exists. The galaxy, wormspace and the run are stage 2 and use it: a galaxy
seed and a node id give a system seed.

Every figure is labelled **measured** (quoted from SPEC's MartyPC
measurements), **predicted** (arithmetic from `rrgal.py`'s operation
counter and SPEC's measured unit costs, never run on a guest) or **a
budget**. *(checked)* marks a claim `python3 tools/rrgal.py --selfcheck`
proves again. That run takes 104 s on the host:

```
rrgal selfcheck: 7 groups passed (200 generated systems proved by rrnav,
25 of them deep: odds and nav_tick replay; worst area 134132 cycles, at most
11 POIs in view, 582 twins; generator worst 217748 cycles, record worst 424
bytes, 4.2% attempts refused; 64 galaxies: 26..30 nodes, 7..17 loops,
0..6 dead ends, 7..11 hops to Regulus; RUN block 1178 of 1728 bytes)
```

**The owner answered the open questions on 2026-12-06** (section 13).
Stage 1's contract is REGULUS-SPEC 18, written in Wave G0; where this
plan and that section differ, the SPEC is the authority.

**Some numbers depend on the NAV split now in flight** (another agent is
moving NAV's screens into a module of their own). Each such number is
marked **[split]**. They are quoted as of `make regulus` at 165df63. Here
NAV is 19,121 bytes of image plus 1,930 of bss in its 24KB slot (85.7%),
and its screens are about 8.9KB of that. *The split landed first (module
SCR, slot M3, `RR_ABI` 17: REGULUS-SPEC 17.21); the **[split]** figures are
history.*

---

## 1. What Phase 3 delivers: the stories

Two stages, in this order. Every story says what the player sees and how
it is verified. *(Written before the code; each story's italic notes say
what was built. All are ticked but G-S5 and G-S12.)*

### 1.1 Stage 1: a system from a seed (waves G0 to G3)

- [x] **G-S1 One authored system is still there.** SETUP's area row still
  offers KESTREL, and KESTREL flies exactly as it does today, byte for
  byte: its record has GENVER 0. *Verify:* `rrgal --selfcheck` group 1
  *(checked)*; the existing `regulus-nav-*` rows unchanged. *(Done, G1-G3:
  `t_regulus_genmod`'s KESTREL arm copies the pack's record with
  `RRSNF_GEN` clear, KESTREL's authored panels still come off the index,
  and the regulus rows passed in G3's final pass.)*
- [x] **G-S2 "SYSTEM <seed>".** SETUP's area row gains a third value,
  SYSTEM, that shows a four-digit hex seed. Left and right step through
  the area values. Typing 0-9 or A-F on the row edits the seed, and R
  rolls a new one off the tick counter. Enter flies that system: you start
  at its home station, the same as at HIGHDOCK. *Verify:* one boot per
  adapter (`regulus-gen-setup`). (The row's keys are SPEC 18.10.) *(Done,
  G2: the row's third value is `SYS 1234`; CGA, Hercules and VGA by keys.)*
- [x] **G-S3 The same seed is the same system.** Seed 1234 gives TERUS on
  every machine, every time, and so does its system map (ELPAX before the
  owner's name tuning, section 13). *Verify:* the guest's `RRST_SYS`
  equals `rrgal.py emit 0x1234`'s bytes (`regulus-gen-exact`). *(Done, G1:
  2,051 records under unicorn, 1234h and F2F4h on three adapters.)*
- [x] **G-S4 A generated system flies like KESTREL.** It has an overlay,
  Tab, jumps, arrivals, interceptions, a map, scans and docking stubs. Its
  panels describe its own POIs by name. *Verify:* rrnav's proofs on 200
  seeds *(checked)*; one boot per adapter, flying from the home station to
  the gate. *(Done, G3, `regulus-gen-replay` on CGA and VGA: hail, dock,
  Tab round every POI, scans equal to `rrgal.py panel`, the map's J and
  the arrival, a fight and its music; Hercules flew SETUP's legs only.
  The look boots flew to a POI on all three adapters for three seeds.)*
- [ ] **G-S5 A recording of a generated system replays anywhere.** F9's
  `.RRC` carries the record. `rrsim play` and the guest's DEMO replay it
  without a generator, and the host also checks it against GENVER's
  generator. *Verify:* group 3's deep proofs *(checked)*;
  `regulus-gen-replay`. *(Done on the HOST, G3: F9's `.RRC` from the guest
  replays through `rrnav.play_system` with its record regenerated and
  checked; `tests/regulus/gen-1234-s11.rrc` in `t_regulus_sim`. NOT done:
  the guest's DEMO replaying a generated recording - SHL's attract demo is
  still KESTREL's; no row plays a generated one in the guest.)*
  *Re-synced (2026-12-07): still open. The attract demo is
  `fighter-gunship-s7.rrc`, a SKIRMISH fight (SPEC 15.3; the Makefile's
  `RRDEMO`), not KESTREL's system as the note above says; SHL's DEMO mode
  plays a fight's recording only.*

### 1.2 Stage 2: the galaxy and the run (waves G4 to G8)

- [x] **G-S6 New run.** The title gains RUN (`NEW RUN` / `CONTINUE`). NEW
  RUN shows the galaxy seed, which you can edit or roll as in G-S2. You
  start at the home system's station, at the galaxy's left edge.
  *G4 (SPEC 18.17): the title's N opens the NEW RUN page (`GALAXY < 2A17
  >`, 0-F and R as SETUP's SYS row), Enter flies from the home node's
  station - checked by keys on CGA, Hercules and VGA (`regulus-run-new`).
  CONTINUE is G7's, with the save; until then the title's line is `N NEW
  RUN  O OPTIONS  ESC QUITS`.* *G7 (SPEC 18.22): the title's RUN row is
  `C CONTINUE   N NEW RUN`, CONTINUE greyed with the reason under it when
  there is no live run.*
- [x] **G-S7 Fly to a LANEGATE.** In a run, a system has one gate per
  lane. Each gate is named for where it leads (`>TACY`) and placed at that
  lane's bearing on the galaxy map, so the map and the system agree about
  direction.
  *G5: a gate in a run scans as its lane - DEST the far node, SECS
  `lane_secs` (`regulus-gal-mapx`) - and flying to one and through its ring
  is checked by keys (`regulus-gal-map`); its placement at the lane's
  bearing is `node_context`'s and was not checked in G5, so the box stays
  open.*
  *Owed after G6 (SPEC 18.23.1): the placement checked - `rrgal
  check_placement` over 64 galaxies (selfcheck 1c; `t_regulus_gal`, red
  on mirrored bearings), within 8/1024 of a turn of the lane's bearing -
  and the ring now FACES along it (`RR_SIMVER` 19: the block's `lfc`,
  `lfs`, NAV's `nv_lface`, FLT's `fl_lrows`); `regulusprops` flies a
  turned gate off its axis, `regulus-gal-map` flies the run's first gate
  through its turned ring. Looked at on VGA at NOMAR.*
- [x] **G-S8 The galaxy map.** G opens it anywhere outside contact, to
  look, and G closes it; M switches to the system map (and G back). It
  shows every node and every lane from the start. Only the system you are
  in and the systems one lane from it can be SCANNED (and the ones you have
  visited keep their scan): their names, tiers, owners, lane lengths and
  transit times. Every other node is UNSCANNED: a dim dot, its lanes and
  how many lanes away it is (section 13, Q2; SPEC 18.12).
  *G5 (SPEC 18.19): G in a run, M and G switching, the fog's info lines and
  the run's seed on the top line - equal to `rrgal` over 12 galaxies
  (`regulus-gal-mapx`) and by keys on CGA, Hercules and VGA
  (`regulus-gal-map`). G outside a run says NO GALAXY CHART.*
- [x] **G-S9 Pick a neighbour at a gate.** At a gate, Enter (`IA_GATE`)
  opens the map in its choosing form. The arrows pick a neighbour, Enter
  goes, Esc stays.
  *G5: the offer's Enter and the ring's aperture both open it; Enter
  PUBLISHES the choice (the NAV block's `lane`, an `EVT_LANE` in the ring,
  replayed by `rrsim`) and says LANE NOT YET OPEN - the lane itself, the
  "goes", is G6's (G-S10).*
  *SUPERSEDED (2026-12-07, the owner; SPEC 18.25.1): there is no choosing
  form - a gate leads only to its own neighbour (G-S16), and the map is for
  planning.*
- [x] **G-S10 Wormspace.** A transit of 3 to 8 s by lane length, in a
  bending tunnel of squares that stay inside one another (section 6, W1
  bent less: `W1c`). The lane's music plays. There are no controls and no
  abort (the owner: "No, not needed"). The ship keeps its hull, shield,
  missiles and flares.
  *G6 (SPEC 18.20): GO in G5's choosing form flies it; 109 to 291 ticks by
  `lane_ticks`; the tunnel is NAV's marker packet, equal to
  `rrgal.lane_packet` every frame (`regulus-lane-exact`) and drawn by R3D
  exactly as `rrrender` (`rrexact ... lane`); a choice in a lane is
  ignored. The `lane` song is in SND's table and the arrival's sting ends
  it.*
  *Amended (2026-12-07, the owner; SPEC 18.25.2): 6 to 9 s (G-S17).*
  *Owed after G6 (SPEC 18.23.2): `regulus-lane` reads SND's playing
  song at every lane - `lane` in it, the `arrive` sting then `system` at
  its end - and fights in the system the last lane made, `combat` while
  the enemy is present.*
- [x] **G-S11 Arrive in a system made on the spot.** You come out at the
  far gate with that gate behind you, facing the sun. The lane's
  vanishing point becomes the sun (no hop). The system is generated from
  the node's seed, and its gates lead on.
  *G6 (SPEC 18.20): the record made in slices over the lane, byte for byte
  the node's (`regulus-lane`, three lanes on CGA, Hercules and VGA, the
  third back the way it came); the gate named for the system left, behind;
  the sun pinned; the overlay off; the RUN block's node, from, JUMPS and
  visited moved, and G's map shows them; F9's recording carries the
  record (`EVT_SYSREC`) and replays.*
- [ ] **G-S12 Die.** The RESULT screen says KILLED and shows the run's
  summary (systems, kills, time). It leads to a stub META screen ("THE
  PILOTS' MEMORIAL - PHASE 6") and then the title. The save is deleted
  (proposed; still open for the owner, section 13).
  *G7 (SPEC 18.22): RESULT says KILLED, `GALAXY 2A17  SYSTEMS 2  JUMPS 3`
  and `KILLS 2  TIME 0:03  MERIT +41`, then the title - checked by keys on
  CGA, Hercules and VGA (`regulus-run-save`). Per the owner's 13.4 the
  save is NOT deleted: the run is ENDED in it and META is paid; CONTINUE
  greys with `LAST RUN: KILLED`. There is no separate META screen: META's
  award is RESULT's `MERIT +n` line (a decision taken for the owner, see
  the diary) - so this box stays open for the memorial stub.*
  *Re-synced (2026-12-07): still open, and the open part is the owner's
  call - build the memorial stub, or accept RESULT's MERIT line as the
  memorial until Phase 6.*
- [x] **G-S13 Reach Regulus.** The far node is named REGULUS. Arriving
  there shows a stub screen ("REGULUS - PHASE 5") and then the title. The
  run is closed.
  *G7 (SPEC 18.22): the stub is built - a run's SYSTEM frame at
  `run_gal`'s REGULUS node shows RESULT's `REGULUS` and the run ends as a
  WIN in the save and META - but checked only with `run_node` POKED: you
  cannot fly there until G6's lanes move `run_node`, so the box stays
  open.* *G7's follow-ups: flown there - `regulus-run-save` takes a NEW
  RUN of 2A17 home to REGULUS by eight REAL lanes (each a gate's choice in
  the link, each lane and arrival NAV's), and the arrival ends the run:
  RESULT's `REGULUS`, the block's node REGULUS and JUMPS 8, the win saved
  and paid, on CGA, Hercules and VGA.*
- [x] **G-S14 Continue, and save now.** Quitting mid-run saves it, and F9
  on the galaxy map saves it on demand (a return door). CONTINUE puts you
  at the station of the system you were in, with the same ship and the
  same galaxy. Reloading a save never deletes it (the owner: "if they
  really want to savescum the system they can").
  *G7 (SPEC 18.22): Esc in a run saves it and goes to the title; F10 saves
  it on demand in flight (`SAVING RUN`, `RUN SAVED`; F9 stays the
  recording's, 13.5); C CONTINUEs at the station of the saved node's
  system, the same galaxy, the visited systems keeping their scan - by
  keys on all three adapters, the window closed and opened again between,
  after a lane flown (`regulus-run-save`). Inside a lane F10 is refused
  and Esc saves the node you left. Open: the SAME SHIP (CONTINUE gives a fresh hull
  of SETUP's class: `run_ship` is G6's copy and nothing applies it yet),
  and F10 on the galaxy map (SCR owns the keys there; fly out first).*
  *G7's follow-ups (SPEC 18.22): both closed. The save carries the SHIP
  (`run_ship`, REGULUS.RUN version 2) and CONTINUE gives it back - the
  saved class, hull, shield, energy, rounds and flares, never above a
  fresh ship's; F10 on the system map, the galaxy map and in the dock
  goes back to flight and saves there; and the save note holds the
  message line against NAV's hail (`RRSL_NHOLD`). By keys on all three
  adapters (`regulus-run-save`).*
- [x] **G-S15 A seed you can see.** The galaxy seed shows on the map's top
  line and on the RESULT screen, so a run can be shared by its seed.
  *G4: only half - the seed is on the NEW RUN page and in the RUN block
  (`run_gseed`); the map's top line is G5's and the RESULT screen's G7's.*
  *G5: the map's top line carries it (`GALAXY 2A17  NOMAR  JUMPS 0`); the
  RESULT screen is still G7's, so the box stays open.* *G7: RESULT's first
  line is `GALAXY 2A17  SYSTEMS 2  JUMPS 3`, and the title's fact under
  CONTINUE `GALAXY 2A17  AT NOMAR  JUMPS 3` (`regulus-run-save`).*

- [x] **G-S16 A gate goes where it goes** (the owner, 2026-12-07:
  "flying through one go only to the system it goes to. The galaxy map,
  then, becomes for planning"). Flying through a gate's ring enters the
  lane to that gate's neighbour at once; Enter at the gate says where it
  leads and that you fly through it; the map starts no jump. You arrive at
  the far system's gate for the lane you came by, behind you: straight on
  leaves it, turning round and flying back through it takes you home.
  *SPEC 18.25.1: SCR's `nv_gring` writes the gate's node into the link
  (NAV's lane as before, `EVT_LANE` recorded); the dock page is
  `gate_dock_text`; the choosing form deleted (SCR -34 bytes). Every
  gate's ring and page under unicorn over 8 galaxies (`regulus-gal-mapx`),
  `check_gate_lanes` over 64 galaxies (`t_regulus_gal`), and by keys on
  CGA, Hercules and VGA (`regulus-gal-map`): through a ring, straight on,
  turned round home - and on the first adapter every gate of VATIS (three
  lanes) out and back.*
- [x] **G-S17 A longer lane that ends at its mouth** (the owner,
  2026-12-07: "double the length they are inside it - and then, when they
  are going to exit, stop spawning new squares", then "Lets say 6-9
  seconds"). A transit of 6 to 9 s by lane length, the last squares
  passing the ship so it flies out of the tunnel's mouth.
  *SPEC 18.25.2: `lane_ticks` 218..328 (`RR_SIMVER` 21), the mouth in
  `nv_flane` (+22 bytes) equal to `rrgal.lane_packet`
  (`regulus-lane-exact`, red both ways), rrexact's tunnel re-pinned, the
  recordings regenerated; the tunnel frames measured on all three
  adapters, the first frame after the tunnel 338k -> 277k on CGA; the
  `lane` song to each lane's end (`regulus-lane`).*
- [x] **G-S19 The tunnel's entrance** (the owner, 2026-12-07: "make the
  squares start appearing far away at first, then fly through. Aka, a
  clean 'entrance' and 'exit'"). The lane begins with one square at the
  far end; the tunnel comes toward and past the ship and ends at its mouth.
  *SPEC 18.25.5: `nv_flane` +8 bytes equal to `lane_packet`
  (`regulus-lane-exact`, red), rrexact re-pinned; the first tunnel frames
  cheaper on all three adapters; an end-to-end video per adapter.*
- [x] **G-S18 No taunt at a system's door** (the owner, 2026-12-07: "Upon
  entering a system, a Taunt is shown before anything else"). Entering a
  system with no enemy - NEW RUN, CONTINUE, a lane's arrival, an
  in-system jump - shows the station's hail or nothing on the comms line.
  *SPEC 18.25.3: FLT counts a SYSTEM flight's setup as a fight begun and
  VID spoke START on the count; VID now speaks START only with an enemy
  there (+12 bytes a VID). Checked at all four entries on CGA, Hercules
  and VGA (`regulus-gal-map`, `regulus-run-save`); red at NEW RUN and
  CONTINUE with VID as it was.*

---

## 2. What changes underneath, in one page

1. **NAV gains a generator** (`rrgen.inc`, shared source assembled into
   NAV). It writes the same system record (`SPEC 17.2`) that KESTREL's
   pack does. Nothing downstream of `RRST_SYS` changes: the sky, the
   nudge, the overlay, jumps, interception, the map, scans, panels and
   recordings all read the record as they do today.
2. **The record's head says what made it**: byte 9 is GENVER (0 =
   authored), and bytes 13-15 are tier, faction and rule set. Today all
   four are zero bytes, so KESTREL's record does not change. *(checked)*
3. **`RRST_SCEN` byte 518-519 becomes `dw sysseed`** (free today), with a
   new flag `RRSNF_GEN` (10h). NAV's INIT generates when it sees the flag
   and copies the authored pack when it does not.
4. **Panel text for a generated POI is built when the panel opens**: a
   template by (kind, hash) expanded with the record's names into
   `RRSP_TEXT`. Nothing is stored per system.
5. **SYSTEMS.RRD is not needed for Phase 3** (section 3.10).
6. Stage 2 adds the **RUN block** (`RRST_RUN`, 1,178 of its 1,728 bytes),
   a fifth NAV mode `NM_LANE`, the galaxy generator, the galaxy map in
   NAV's screens module, a save file, and the title's RUN row.

---

## 3. System generation (stage 1)

### 3.1 What it must produce

A record NAV already flies (`SPEC 17.2`; `rrnav.system_bytes`):

| | KESTREL | generated (5,120 seeds over five tiers) *(checked by `stats`)* |
|---|---|---|
| POIs | 11 | 4 to 14 (cap 16 = `MAX_POI`) |
| zones | 5 | 3 to 6 |
| encounter tables | 3 | 3 |
| bytes | 368 | mean 327, worst 448 (cap 512) |

It must pass everything KESTREL passes (section 3.8). It must also keep the
three conventions NAV depends on without checking them:

- the **sun is POI 0** and is the light;
- the **first local POI is the home station** (`nav_init` starts there);
- **a station comes straight after its planet** (Tab steps through the
  record in order, and `reach_report`'s twins rely on it).

### 3.2 The input: a generation CONTEXT

```
ctx = (GENVER, seed16, tier 0..7, faction, name, gates[], ruleset)
```

| field | from SETUP's "SYSTEM <seed>" | from the galaxy (stage 2) |
|---|---|---|
| seed | the typed seed | `mix(gseed, node)`: three LCG steps of `gseed ^ node * 40503` |
| tier | 1 | the node's column (0 at home, 7 at Regulus) |
| faction | 0 (each station draws its owner) | the node's sector's faction |
| name | drawn from the seed | the node's name (so the map can name a node without generating it) |
| gates | none: draws one LANEGATE, and a FARGATE one time in four | one per lane, `(bearing, '>' + destination)` |
| ruleset | 0 | 0 (the extension point, 3.9) |

### 3.3 The algorithm (NAV's `rrgen`, step for step = `rrgal.attempt`)

One random stream, the LCG every part of the game already uses
(`rrsim.draw`: `seed = seed * 25173 + 13849`, a draw is the high byte).
Each random decision uses **one draw**. A range is `(draw * n) >> 8`: one
MUL and no DIV. Positions come from rrnav's quarter-cosine table (`polar`:
two table reads, two MULs). There is no floating point and no 32-bit
divide.

0. **The star.** Its name (2 or 3 syllables from 32, at most 7 letters,
   with a blocklist). Radius 120-170 su and shade 5-7.
1. **The counts.** Planets `tier.pl`, stations `tier.st` (never more than
   planets), and one draw each against the tier's odds for a belt, a
   nebula, a beacon and a wreck. Then the cap: if the POIs would pass 16
   (with the gates counted), drop the wreck first, then the beacon, the
   nebula, extra stations and planets.
2. **Orbital bands.** There are five bands round the sun: 3000-3800,
   4600-6400, 7400-9200, 10200-12000 and 12800-13800 su. The belt takes
   one (never the first), and each planet takes a different one. Two
   bodies can never collide radially, so most of the separation proof is
   free.
3. **Planets.** A golden-angle walk (+391 of 1024, jittered by up to 64)
   gives well-spread bearings. Radius within the band in 16-su steps, z
   within +-20 (+-640 su). The band limits the **size class**: rock
   (10-24 su) in the inner three, world (30-60) in bands 1-4, giant
   (80-120) in bands 2-4. Each class has its own materials and shades. A
   giant is a SCAN target, and a smaller world is LAND or SCAN on a draw.
4. **Stations.** The first station is beside the planet nearest band 1
   (home). Each is about 2.5 radii plus 40-120 su off its planet at a
   drawn bearing, as HIGHDOCK and REFINERY are. A station's name is
   picked from 16 words (HIGHDOCK, REFINERY, OUTPOST, ...) and its owner
   comes from the context or from a draw.
5. **Record order.** Sun; the home planet and its station; then each
   other planet followed by its station.
6. **Belt** (`BELT`, model 16, SALVAGE): a ring zone round the sun over
   its band +-300 su, with the POI in the ring.
7. **Beacon and wreck**: in the gap between two bands, at any bearing.
8. **Nebula**: 17,500-20,000 su out, clamped into +-16000, r 6000.
9. **Gates**: radius 14,600-15,400, at their bearings, model 17,
   `IA_GATE`. Two lanes whose bearings are closer than 40 (of 1024) are
   fanned apart. A gate sits 1 to 2 degrees off its lane's map bearing;
   that is the fake.
10. **Zones**, first match wins, as KESTREL's are: the home patrol (a disc
    of 1500 su, danger `d_patrol`); the belt ring (`d_ring`, table 1); the
    GATE LANE from the home station to the first gate (half-width 900,
    `d_lane`, table 2); the other stations' patrols; then the inner disc.
    Open space gets `d_open`.
11. **Encounter tables**: KESTREL's three as the base rows (open, belt,
    lane). A tier moves `8 * shift` weight from the fighter row to the
    gunship row, and the weights still sum to 256 *(checked)*.

**The cheap checks** (`rrgal.check`, which NAV runs too): unique names,
size within 512, and pairwise separation (n <= 16, so at most 120 pairs; a
box test first, then a root). Two bodies' stands must be 500 su apart. Two
local objects (except a station and its own planet) must be 1,500 su
apart. A local object must be 400 su from a body's stand.

**A refusal continues the stream.** The next attempt starts from the LCG
state where the last one stopped, so a seed's system is still a pure
function of the seed. After `MAX_TRIES` (8), a **fallback layout** is
drawn (2 planets, 1 station, nothing optional), which is safe by
construction.

| over 5,120 seeds (tiers 0, 1, 3, 5, 7) *(predicted; `rrgal.py stats --seeds 1024`)* | |
|---|---|
| attempts refused | **3.6%**: station-beacon 90, station-wreck 51, belt-beacon 20, belt-wreck 18, beacon-wreck 7, planet-beacon or planet-wreck 4, station-gate 2 |
| most attempts any seed needed | **3 of 8**: the fallback never ran |
| cycles, one generation with its retries | mean **79k**, 99th percentile **177k**, worst **278k = 58 ms** on the 5150 |
| draws | about 90 to 200 |

Three things the pictures and the first runs found, now fixed in the
tables:

- Band 0 began at 2,800 su, which put a planet's stand inside the sun's.
  It was 21% of refusals, and is now 3,000.
- Two drawn gates could land side by side. They now keep a quarter turn
  apart in SETUP's systems, and a fanned bearing in the galaxy's.
- The syllable generator spelled MORON and ARSE (found by looking at
  `systems_herc_b.png`). The blocklist is a data table, and a name
  repeating its first syllable is refused. **Superseded by the owner's
  name tuning** (section 13, Q9): three tables (head, middle, tail) so no
  junction runs two vowels or three consonants, and refusals for a
  doubled letter or a doubled pair.

### 3.4 Where the code lives, and its bytes

**NAV (slot M2), as `apps/regulus/rrgen.inc`.** The generator is pure
computation on the record NAV already owns (`RRST_SYS`). It needs NAV's
`isqrt32`, `cos10` table and `zone_of`, and no other module calls it.

| part | bytes *(predicted, from the step count and NAV's present density)* |
|---|---|
| `rg_gen`: steps 0-11 and the retry loop | 1,500 - 1,800 |
| `rg_check`: names and pairs | 250 |
| `rg_name`: syllables and blocklist | 150 |
| rule tables: TIERS 8 x 14, BANDS, PLANET_CLASSES, ENC_BASE, SYL, STATION/BELT/NEB/WRECK words, KIND_MODEL | 700 |
| **stage 1 total** | **about 2.6 - 2.9KB** |
| stage 2: the galaxy generator (Prim, the extra lanes, sectors, names), `node_context` | 1,100 - 1,300 |
| stage 2: `NM_LANE` (the tick, the packet) | 600 - 800 |
| stage 2: the RUN block's verbs, the save's staging | 400 |

**NAV after the split is about 10.2KB of image [split].** With stage 1 it
is about 13KB, and with all of stage 2 about 15.7KB plus about 2KB of bss:
**about 72% of 24KB [split].** Without the split, stage 1 alone would take
NAV to 21.9KB + 1.9KB = 97% and over the 90% red line (`rrbudget`). So
**G1 waits on the split**, or it moves the screens itself.

Why not a module of its own (`GEN`)? It would need a slot. It runs at INIT
and in the lane, both while NAV is resident, and a third mode slot costs
24KB of the 440KB claim for 3KB of code. If NAV ever fills again, the
split playbook's first move (`REGULUS-PLAN 6`) is to move the generator
and the galaxy generator into a companion, `NAVG`, loaded at the door
before a run or a SYSTEM flight.

### 3.5 Where and when it runs

| when | what runs | where | cost |
|---|---|---|---|
| SETUP "SYSTEM <seed>", Enter | NAV INIT sees `RRSNF_GEN` and generates into `RRST_SYS`; then `nav_init` | inside the bracket, at INIT (before the first frame) | 58 ms worst, behind the mode change's own screen clear |
| a lane's first tick (stage 2) | generates the destination into `run_stage` (512 bytes) | inside the bracket, NM_LANE's first tick | 58 ms worst: **one frame dropped at the tunnel's first frame**. Slicing it across ticks is a lever not needed (section 10) |
| arrival (stage 2) | `run_stage` -> `RRST_SYS`; `nav_init` at the arrival gate | inside the bracket | a 448-byte copy |
| CONTINUE | the galaxy, then the current node's system | INIT | about 0.4 s + 58 ms *(predicted)* |

**It reads no disk, so it is legal inside the fullscreen bracket on every
kernel**, kern_mega's protected-mode bracket included (no file I/O there:
SPEC 6.3). Its only memory is STATE (`RRST_SYS`, `run_stage`) and NAV's
own bss. It names no segment, so it carries no selector question.

### 3.6 Panel text for generated POIs

KESTREL's text is authored: the TEXT part's index is keyed by (kind, POI
id), and the ids are KESTREL's (`SPEC 17.12`). A generated POI has no
entry. Instead NAV builds the same entry shape when the panel opens:

- **A template** by `(kind, mix(seed, i+1))`. The 12 templates (one to
  three per kind) are `rrgal.TEMPLATES`. Each is a title, two fields
  (key + value, at most 40 characters) and a paragraph of at most 240,
  with `{NAME}`, `{STAR}`, `{PARENT}`, `{FACTION}`, `{BAND}`, `{SIZE}`,
  `{DEST}`, `{SECS}`, `{HUE}`, `{CLS}`, `{NPL}`, `{AGE}` filled from the
  record and the hash.
- **Where the templates live**: the TEXT part, under a new key kind
  `TK_TPL`. That is 1,396 bytes packed *(predicted)*. The part is 2,997
  bytes of its 4,608 ceiling today, so they **fit with 215 to spare**.
  When they do not, the templates move into NAV's image (+1.4KB, still
  under 80% after the split [split]).
- **The expander**: about 350 bytes. It goes in NAV's screens module
  [split], beside the panel's code, which already copies an entry into
  `RRSP_TEXT` (496 bytes at SCENE 1024+16).
- **When**: on the panel's opening, a frame's work. GENVER 0 still uses
  the index, so KESTREL's authored text is untouched.

Sample (seed 1, `rrgal.py samples`):

```
ISGAR    STAR    | CLASS F, GATES 1   | A RED STAR. THE LANE CHARTS NAME IT ISGAR; THE
                                        CREWS WHO WORK HERE DO NOT CALL IT ANYTHING.
BRACY    PLANET  | ORBIT BAND NEAR, SIZE SMALL | BRACY IS A SMALL WORLD IN THE NEAR BAND
                                        OF ISGAR. NOTHING ON THE SURVEY SAYS ANYONE LIVES THERE.
TERMINUS STATION | OWNER MERIDIAN, ORBITS BRACY | A MERIDIAN STATION OVER BRACY. THE
                                        DOCKMASTER WANTS YOUR NAME, YOUR CARGO AND YOUR PATIENCE.
```

The hails (`HAIL_STN`, `HAIL_TAKEN`) and the scans of ship classes are
keyed by class, not by POI, and are unchanged.

### 3.7 How a recording names a generated system

A format-2 `.RRC` already carries the **whole system record** after the
start state, with its length and CRC in the head (`SPEC 17.14`). So:

- **The generator is not in the replay's trusted base.** A recording
  replays from the record it carries, through any later GENVER, and even
  if the generator is deleted. *(checked: group 3's deep systems are
  recorded and replayed through `rrgal.play_generated`)*
- **It is identified by the record's own head**: GENVER (byte 9), seed
  (10-11), tier, faction and rule set (13-15). The host's replay
  regenerates from those whenever GENVER matches the one it knows, and
  refuses a record that disagrees. This is a check of the generator, not
  a dependency of the replay.
- **Across a lane** (stage 2), the new system enters the recording as an
  EVENT, `EVT_SYSREC` (2). An event's length is one byte (at most 255), so
  the 448-byte record is two events of up to 255 (`RRC` format 2
  unchanged). Each lane costs a recording about 450 bytes. The other way,
  an `EVT_ARRIVE` of 6 bytes (sseed, tier, faction, node), is open
  question Q3.

### 3.8 Validation: KESTREL's proofs on every seed

`rrgal.prove_system` runs rrnav's selfcheck groups on a generated record,
unchanged except where noted:

| rrnav group | what | on 200 seeds *(checked)* |
|---|---|---|
| 1 | the size formula; caps 16/8/4 | all |
| 3 | the nudge on every arrival and 600 drop-outs; the pinned body unmoved; 0 proof failures | all, **worst area 134k cycles** (KESTREL 84k: a generated system can have 5 planets where KESTREL meets 4; the bound quoted is `AREA_CYC_MAX` 200k, once a drop-out: 28 ms) |
| 4 | one area item in the view, turning, pitched and rolled, at every POI | all |
| 6 | the jump, every pair: monotone, ends on its stop point, a planet arrives at `T_PLANET_NEAR` +-10%, no body ahead recedes | all (see below) |
| 7 | interception deterministic; the odds equal the zones' within 7% over 600 seeds | every 8th |
| 10 | six squares reach every POI, directly or by a twin and Tab | all: up to **11 POIs in view** (KESTREL 7), the cap of 6 squares still reaches every one |
| 12 | a 2,500-tick nav_tick session: every word idempotent, recorded with the generated record, replayed | every 8th: depart, abort and area seen |
| new | determinism: same bytes twice, through `parse_record`, and 200 seeds give 200 systems | all |
| new | the galaxy's systems: each node's gates match its lanes; every 8th node's system proved | 8 galaxies, about 240 systems |

**One finding about rrnav's group 6.** Its receding rule allows
`2 sqrt(d0)` of error: one su. `jump_pos` floors each axis, so a body
almost exactly ABEAM can gain up to `2 sqrt(3) sqrt(d0)`. KESTREL has no
body abeam of any jump, but 3 of about 240 galaxy systems did. rrgal uses
the floor's bound. This is a test tolerance, not a NAV defect. rrnav.py is
left alone (no edits to existing code this round); its owner may widen the
tolerance.

### 3.9 The rules as data, and the extension point

Every number in 3.3 is a table row in `rrgal.py` (and later in
`rrgen.inc`'s data): `BANDS`, `PLANET_CLASSES`, `SUN_R`, `TIERS` (8 rows
of 14 bytes), `ENC_BASE`, `OWN_FACTIONS`, `KIND_MODEL`, `SYL`, `BLOCK`, and
the word lists. Today they are **neutral placeholders** in KESTREL's
range.

**The extension point is the rule set byte** (record byte 15, `RULESET`).
A rule set is a block of these tables. Rule set 0 is "what exists today".
The story/mission/progression work fills in:

- **faction rules**: who owns stations in a sector, which encounter rows
  a faction swaps in (a row's faction 0 already means "the system's own");
- **POI rules by tier and sector**: shipyards near the core, wrecks along
  war lanes, more stations in safe sectors;
- **story systems**: a node can carry an AUTHORED record instead of a
  generated one (3.10). This is the override hook;
- **mission hooks**: a POI flag (record byte 15 of a POI, zero today) that
  marks a mission's target, written by `MIS` after generation;
- **salvage**: the wreck's `aux` byte as a loot class seed (SPEC 12.10.4).

When rule sets need more than about 700 bytes of tables, they move into a
`RULES` asset part read at the door into NAV's bss, so `rrgen`'s table
base becomes a pointer. That is one register's change.

### 3.10 SYSTEMS.RRD: dropped for Phase 3

`SYSTEMS.RRD` (REGULUS-NAV-PLAN 9.6) was the second authored system's
file. With generation, Phase 3 stores no system, so **the file is not
built.** `rrnav.pack_systems` and its format stay as they are. They are
where **Phase 5's authored story systems** go: a node whose context names
an authored record gets it read at the door, as KESTREL's pack already is.
**Host packs** (generating on the host and shipping the result) were
considered as a de-risking step and are **not needed**. rrgal is the
reference, and the guest is diffed against it record for record
(`regulus-gen-exact`), as NAV's tick is diffed against `nav_tick`. A
shipped pack would test the reader, not the generator.

### 3.11 Props

Local kinds take their model from `KIND_MODEL[kind][variant]`, a 5 x 4
table that today maps every variant to today's model: a station 3, a belt
16, a gate 17, a beacon 18, a wreck 19. `MDL_MAX` 3 draws 16 and up as
the station. When docs/plans/completed/REGULUS-PROPS.md's models arrive, the table's
numbers change, the code does not, and the variant draw already exists
(one draw per beacon or wreck). Section 9 is the pipeline.

### 3.12 Maybe later: moons as places (the owner, 2026-12-08; no code)

Today a moon is no place: the MOON SYSTEM is a planet's backdrop
(REGULUS-SPEC 17.9, `RRBD_MOONS`), drawn and never listed, so nothing can
jump to one. The owner had believed moons were POIs, and asked to keep the
idea for later: **a moon as a jumpable POI of its own, listed on the
system map under its planet with `-`**, exactly as a station is today
(REGULUS-SPEC 17.12.1: the generator writes each planet followed by what
belongs to it, so the order comes from the record and the map adds only
the mark). What it would take, unpriced: a local kind (or a planet
variant) with a parent, its place in `rrgal.attempt`'s step after its
planet, a GENVER bump, panel text (3.6), and the map's row cap. Nothing is
built and nothing is reserved for it.

---

## 4. The galaxy (stage 2)

### 4.1 The graph

`rrgal.galaxy(gseed)`, 16-bit seed:

1. **Cells.** An 8 x 4 grid of 32 x 32 map units (the map is 256 x 128).
   Home is a drawn row of column 0 and Regulus a drawn row of column 7.
   2 to 6 other cells are dropped, leaving **26 to 30 nodes**. Each node
   is jittered 5-26 units inside its cell.
2. **Lanes: Prim's tree over every pair.** A Euclidean minimum spanning
   tree is **connected and planar by construction**: n^2 squared lengths,
   no root.
3. **Extra lanes (loops).** Candidates shorter than 60 units, shortest
   first, each tried with odds 96/256. One is kept if it crosses no lane
   (integer cross products after a box test), passes no node within 6
   units, and both ends have fewer than 4 lanes.
4. **Sectors.** Four drawn centres, nearest wins. Each sector has a
   placeholder faction (MERIDIAN, GORSE CO, LANE GUARD, PIRATES).
5. **Tier = column**: the danger gradient, home at 0 and Regulus at 7
   (`TIERS`).
6. **Names**: each node's own stream (`mix(gseed, node) ^ 'NM'`), unique in
   the galaxy. The far node is REGULUS.
7. **Refusals** continue the stream: fewer than 7 hops home to Regulus
   (2% of seeds), or a tree node with 5 lanes (0.1%).

| over 4,096 seeds *(predicted)* and 64 *(checked)* | |
|---|---|
| nodes | 26 to 30 |
| lanes beyond the tree (loops) | 7 to 17 |
| dead ends | 0 to 6 |
| hops home to Regulus | 7 to 11 |
| attempts | 1 for 98%, 3 at most |
| cycles | mean **0.92M (0.19 s)**, worst **2.6M (0.54 s)** on the 5150, at NEW RUN and CONTINUE only |

**Lane length gives the transit**: `3 + (len - 16) * 5 / 48` seconds,
clamped to **3 to 8 s**. Lanes run from 16 to 60 units.
*SUPERSEDED (2026-12-07, the owner: "Lets say 6-9 seconds"): 6 to 9 s,
`lane_ticks` 218..328 (REGULUS-SPEC 18.25.2, `RR_SIMVER` 21).*

**Authored overrides** (the hook): a node may carry (a) a fixed name,
(b) a rule set, or (c) an authored record id (3.10), as a short table of
`(column, row) -> override` per galaxy version. Phase 5 fills it. Today
only REGULUS's name uses it.

### 4.2 Bytes in the RUN block

The cache is rebuilt from the seed at NEW RUN and CONTINUE, never saved.
Each node takes 8 bytes (x, y, tier | sector << 4, faction, 4 neighbours),
plus its name in 8: **480 bytes for 30 nodes**, 512 reserved for 32. The
visited and known sets are 32-bit masks.

### 4.3 Owner questions it raises

The seed size (Q1) and the fog (Q2) are in section 12.

---

## 5. The galaxy map screen

### 5.1 What it shows (pictures: `galaxy_*.png`)

| adapter | layout |
|---|---|
| CGA 320x200 | the map 1:1 (256 x 128 at 4,11); four info lines below; names only for visited, selected and adjacent nodes |
| Hercules 720x348 | the map x2 (512 x 256 at 8,22); a column on the right: where, where to, the lane, then KNOWN SYSTEMS with tiers; all known names on the map |
| VGA / EGA (planar16) | as CGA, nodes coloured by tier (green, yellow, brown, red) |

Symbols: a visited node is filled, a known one a hollow square, an unknown
one a 1-pixel dot. Home is ringed and Regulus is a star. You are a cross
and the selection a square. A lane from a visited system is solid, a lane
between two known nodes dotted. The selected lane is highlighted.

**Fog, decided** (Q2, section 13): every node AND every lane is shown
from the start. A node's SCAN (name, tier, owner, the lane's length and
transit) is shown for the system you are in, the systems one lane from it
and the systems you visited. Every other node is unscanned: a dim dot (a
small plus on CGA, which has no dim ink), no name, no tier colour; its info
lines say how many lanes away it is. REGULUS is always named.
Pictures: `galaxy_<seed>_<adapter>.png` (choosing at a gate) and
`galaxy_<seed>_<adapter>_look.png` (G, an unscanned node selected).
*As built (REGULUS-SPEC 18.19): the layout above, but the Hercules column
(where, where to, the lane, KNOWN SYSTEMS with tiers) is NOT built - the
Hercules map is the CGA layout doubled with the 8x8 font - and VGA's tier
colours are NOT built (the map keeps the system map's roles). The choosing
form is gone (5.3).*
The node symbols and lane styles above are as redrawn: the current
system's lanes solid, the lanes you flew dotted bright, every other lane
dotted dim.

### 5.2 Where the code lives

It goes in **NAV's screens module [split]**, beside the system map
(17.12.1), whose drawing it shares (lines, the small font, the
erase-to-black frame). This is about 1.4KB. It reads the galaxy cache in
the RUN block and does not need the galaxy generator, so it never needs
NAV's slot code.

### 5.3 Keys

- **G** (typed; free today, 17.5) opens it from SYSTEM outside contact, to
  look. G or Esc goes back.
- At a gate, **Enter** (`IA_GATE`, "ENTER GATE", whose stub
  `GATE NOT YET AVAILABLE` it replaces) opens it in CHOOSING form. Left,
  right, up and down step to the neighbour nearest that direction. Enter
  commits, and that is an EVENT (`EVT_LANE` 3: the destination node) in a
  recording, as a dock's outcome is. Esc stays.
  *SUPERSEDED (2026-12-07, the owner; REGULUS-SPEC 18.25.1): there is no
  choosing form. A gate leads only to its own neighbour: flying through
  its ring enters that lane at once (`EVT_LANE` still recorded), Enter at
  the gate shows a page saying where it leads, and the galaxy map is for
  planning. G5's interim rule - the ring's aperture opening the choosing
  form - went with it.*
- **M** stays the system map. **Decided (Q4)**: M and G are each their
  own toggle - M opens and closes the system map, G the galaxy map - and
  pressing the other key while one is open switches to it.

### 5.4 Draw cost *(predicted)*

The map is drawn once, then only the selection and info lines change
(rule 1: nothing repaints more than it changed).

| | CGA | Hercules | VGA |
|---|---|---|---|
| whole screen, a run 3 jumps in (8-9 lanes, 28-30 dots, 167-287 glyphs) | 0.39-0.41M (0.08 s) | 0.57-0.61M (0.13 s) | 0.77-0.79M (0.17 s) |
| whole screen, everything known (40-44 lanes, 285-392 glyphs) | 0.64-0.67M (0.14 s) | 0.85-0.90M (0.19 s) | 1.16-1.20M (0.25 s) |
| a selection step (two squares, a lane, two info lines) | about 0.12M | about 0.15M | about 0.2M |

(`rrgal.galaxy_map` counts the primitives for both galaxies of the
pictures. `map_cost` prices them.)

Units: a line pixel 66 and a piece 550 (`SPEC 6.5`); a glyph 1.1k-2.6k
(the font's cost per format, `MAP_GLYPH`); a dot 900. A pause screen pays
no frame budget, so the whole-screen draw is a one-off 0.1-0.2 s.

---

## 6. Wormspace: the lane transit

### 6.1 What NAV publishes per frame: zero new renderer code

All three options are **NAVX markers and dust** (`SPEC 17.9`). They use
the same packet a jump writes: up to 8 markers (`[x, y, half, style, ink,
tag]`) and RRSNXF_STREAK. There is no backdrop, no object, no sub-window,
and nothing R3D does not already draw and rrexact does not already pin.

- **W1 the tunnel**: 6 SQUARE markers at depths 1..6, half `18*256/u`
  (perspective). Each frame they travel an eighth of a slot towards you.
  A square is dropped when its half passes the view's half-height ("fake
  it"). The tunnel **bends**: its axis is off the nose by the bend times
  depth squared, the bend's direction turns 3/256 a frame, and it
  straightens over the last quarter of the lane. A GLARE marks the far
  end. Dust is dots, pushed forward (`move` 120). Two inks alternate:
  violet and beam (cyan, white on CGA; lit on Hercules).
- **W2 streaks**: the jump's 12 streaks at speed 40, plus 3 small far
  squares. It is the jump with a tint.
- **W3 both**: 4 squares, 8 streaks and the glare.

Pictures: `lane_W{1,2,3}_{cga,herc,planar16}.png` (8 frames) and `.gif`
(16 frames, 18 fps).

### 6.2 Cost *(predicted: `rrgal.py lane`)*

The squares are priced with SPEC 17.9.2's MEASURED marker units, not
rrnav's box model: a small marker 8.7k (CGA), 8.0k (Hercules) or 8.3k
(VGA); a large one (half 24 and up, drawn as edges) that plus 2-2.5k a
row of half over 16. The rest is `rrnav.frame_cost`.

| option | CGA worst / mean | Hercules worst / mean | VGA worst / mean |
|---|---|---|---|
| W1 tunnel | 210k (66%) / 153k | 238k (59%) / 159k | 226k (71%) / 175k |
| W2 streaks | 216k (67%) / 144k | 210k (52%) / 149k | 218k (68%) / 156k |
| W3 both | 207k (64%) / 143k | **296k (74%)** / 163k | 213k (66%) / 158k |

For comparison, the jump's streak frames are 216-245k MEASURED. Every
option is inside every budget at the worst frame. W1's worst is its
nearest square (half 60: 118k of the 210k). Its lever is
`R3_MKTICK` (corner ticks), which would make it four Ls, or dropping
squares at half 40.

### 6.3 The pick: **W1 the tunnel** - decided, bent less (`W1c`)

**The owner (Q6)**: W1, "maybe bend slightly less so they stay more
visually 'inside' the tunnel". `rrgal.lane_bend_max` works out the
NESTING LIMIT - the bend at which a square just touches the one before
it - and `LANE_BEND` (192 of 256: 75% of it) is the bend; `lane_nested`
proves every square inside the one before it, and the glare inside the
farthest, on every frame of all three adapters *(checked)*. As first drawn,
W1 broke that on 33 of 64 frames, by up to 3 pixels. The reviewer's note
that W1 read as "a handful of squares sitting off-centre" is answered with
`LANE_SQ` 7 (the packet's 8 markers: 7 squares and the glare). Predicted
(`rrgal.py lane`):

| | CGA | Hercules | VGA |
|---|---|---|---|
| `W1b` (6 squares, bent less) | 210k (66%) | 238k (59%) | 226k (71%) |
| `W1c` (7 squares, bent less) - the pick | 240k (75%) | 271k (68%) | 253k (79%) |

Pictures: `lane_W1b_*` and `lane_W1c_*` (`.png`: 8 frames; `.gif`: 64
frames at 18 fps). Seen: the squares nest; the far end still bunches into
two or three small squares (perspective, at `LANE_FAR_HALF` 3) - a larger
far half spreads them at the price of the near square's rows.

What follows is the first round's reasoning, kept.

It is the one that reads as a different place from the jump (the owner
likes the jump's streaks, and wormspace should not be "another jump").
It costs the same as the jump, uses no new renderer code, and its glare
ends on the nose, where the arrival's sun appears. **W3 is the fallback**
if the owner wants streaks in it too. Its Hercules worst (296k) is the
dearest of the nine and still in budget.

### 6.4 Duration, sound, what else shows

- **3 to 8 s by lane length** (`lane_ticks`: 109 to 291 ticks).
  *SUPERSEDED: 6 to 9 s, 218 to 328 ticks, the tunnel with a clean
  entrance and a mouth it flies out of (REGULUS-SPEC 18.25.2, 18.25.5).*
  The message line shows `LANE TO TACY  4 S`. The cockpit stays: the
  instruments show hull and shield, which do not change.
- **Music**: the `jump` piece first (exists). A `lane` piece
  (`tools/rrsong.py`) is parallel work for whoever writes music, and is
  not on the path.
- **The tick**: `NM_LANE` counts down, writes the packet, and on its
  first tick runs the generator into `run_stage` (3.5). It runs no
  physics: FLT ticks with `IN_KEEP` (NAV's bits only), so the ship's
  state is carried through unchanged.

### 6.5 Lane events: a hook

`lane_event(seed, tier)` is one draw at the lane's midpoint against a
danger of **0** today. Later it is an ambush (an interception on arrival)
or a derelict (a wreck added to the arriving system). It is an EVENT in a
recording when it fires.

### 6.6 Abort: no - decided

**The owner (Q7): "No, not needed."** Recommendation as was: **no abort.** A lane is 3 to 8 s (*6 to 9 s since 18.25.2*). Esc shows the pause
menu as in flight; quitting there saves the run as at the destination,
since the generation already ran. An abort means a "drop back" state the
run has to save and the recording has to carry, for 8 s of saved time.

### 6.7 Arrival: no hop

You arrive at the destination's gate named for where you came from, at
`ARRIVE_HU` (3 km) from it along its outward direction. You face the sun
with the gate behind you, so the local object is the gate. The area is
built there. The tunnel's last quarter straightened the bend, so its
glare is on the nose, and the sun is drawn there at `T_SUN_MIN` (a small
disc 15,000 su out). The glare becomes a small sun in the same place.
Picture: `arrive_{cga,herc,planar16}.png` (CGA 152k, 47%). The rule of
the drop-out pin applies as it does at a jump's arrival.

---

## 7. The run

### 7.1 The RUN block (`RRST_RUN`, 5440..7167)

*SUPERSEDED in its layout by REGULUS-SPEC 18.17 (as built: 1,690 of 1,728
bytes - the known mask became `run_gal`, the galaxy's head; `run_ship` is
the 16-byte SHIP RECORD a save carries and CONTINUE applies, `RR_ABI` 31;
`run_work` was added for the galaxy generator; `run_loot` and `run_hooks`
are reserved and unused). The table below is the plan's.*

`rrgal.RUN_LAYOUT` *(checked: 1,178 of 1,728 bytes)*:

| at | bytes | field |
|---|---|---|
| 5440 | 2 | 'RN' |
| 5442 | 1, 1 | GALVER, GENVER the run began with |
| 5444 | 2 | gseed |
| 5446 | 1, 1 | node, came-from node |
| 5448 | 2 | flags: alive, at Regulus, save owed |
| 5450 | 4 | the run clock, ticks (32 bits: rule 3, an hour is 131k ticks) |
| 5454 | 2, 2 | kills, lanes crossed |
| 5458 | 4, 4 | visited and known masks |
| 5466 | 16 | the ship carried: hull, shield, missiles, flares, cargo |
| 5482 | 64 | loot: SPEC 12.10.4's ring of 8 records of 8 |
| 5546 | 32 | hooks: factions, missions, meta (Phases 4-6) |
| 5578 | 256 | the galaxy cache (regenerated) |
| 5834 | 256 | the nodes' names (regenerated) |
| 6090 | 16 | the lane in flight |
| 6106 | 512 | `run_stage`: the next system's record |

**The ship between systems.** In one system, hull, shield, missiles and
flares already persist across fights (`spawn_enemy` touches the enemy
only). The lane is a NAV mode with FLT ticking `IN_KEEP`, so they carry
across a lane by themselves. `run_ship` is a copy at each arrival, for
the save and for the RESULT summary, and is not a second source of truth.

### 7.2 Save and resume (`SYSTEM/APPDATA/REGULUS.RUN`)

*SUPERSEDED by the owner's 13.4 and 13.5 and REGULUS-SPEC 18.22, as built:
the file is 172 bytes, ONE sector, version 2 - a head, the node's name,
the META store, the RUN block up to `run_nodes` and a checksum; the system
record is NOT saved (CONTINUE regenerates it from the seed and the node,
fenced by GALVER and GENVER). Saved on Esc out of a run and on demand with
**F10** in flight, on the maps and in the dock (F9 stays the recording's).
Death does NOT delete it: the run is ENDED in it and META paid; reaching
REGULUS ends it as a win. The bullets below are the plan's.*

- **Contents**: the block up to `run_nodes` (138 bytes), the 512-byte
  start state, and the current system record (at most 448). That is at
  most **1,098 bytes = 3 sectors**.
- **When** (decided, Q5): on leaving the game mid-run (the return door),
  through the same deferred write path the F9 recording uses, AND ON
  DEMAND: **F9 on the galaxy map** (proposed) ends the bracket by a
  return door, writes the file at the door and comes back to the map.
  Never inside the bracket, so kern_mega is covered. Reloading does not
  delete the save. **Death deletes it** (proposed, still open), and so
  does reaching Regulus.
- **Arrival autosave**: not wanted (Q5: "on exit and on demand").
- CONTINUE reads it at the door: the galaxy is regenerated, the record is
  checked against its own GENVER (a newer game keeps the file's record),
  and you start at the station of that system.

### 7.3 Death, the end, the title

*As built (REGULUS-SPEC 18.22): death goes to RESULT with KILLED and the
run's lines (`GALAXY 2A17  SYSTEMS 2  JUMPS 3`, `KILLS 2  TIME 0:03  MERIT
+41`) and then the title - there is NO META screen (G-S12 open); REGULUS
shows RESULT's `REGULUS` stub as a win; the title's RUN row is `C
CONTINUE   N NEW RUN`, CONTINUE greyed with the reason.*

- **Death** goes to RESULT with KILLED, the run's systems, kills and clock,
  and the galaxy seed. Then META, a Phase 6 stub screen in SHL (one panel
  of text), then TITLE.
- **Regulus**: arriving there sets `at Regulus` and shows a Phase 5 stub
  screen ("THE REGULUS GATE IS SEALED"), then TITLE.
- **The title** gains RUN: `NEW RUN` (the seed, editable as in G-S2) and
  `CONTINUE` (greyed when there is no save: the fact, not a guess). The
  rows are RUN, SKIRMISH and SETUP's SYSTEM (stage 1).

### 7.4 Recordings across systems

F9's box holds the ring's last window from `RSTART`. If the window
crosses a lane, the start state's record is the old system and
`EVT_SYSREC` events carry the new one (3.7), so the file replays across
it. A whole-run recording is not a Phase 3 deliverable. Each system's
flight is replayable on its own, which is what the tests need.

---

## 8. Modules, memory, disk, kern_mega

*As built (2026-12-07): no module of Phase 3's own - the system and galaxy
generators and the lane ride in NAV (21,441 bytes of need, slot M2 21KB),
the galaxy map in SCR (17,716, slot M3 18KB); slots are derived by the
build since `RR_ABI` 34, and the launch claim is 243KB plus a 10KB spine of
a 454KB ceiling (REGULUS-SPEC 2, 7.4). `REGULUS.O88` is 184,501 bytes, 184
of the 360KB disk's 354 clusters (MEASURED, `make regulusdisk`).
`REGULUS.RUN` is one sector. kern_mega: no `PKG_MEGA` arm, as predicted;
`regulusmega` flies one lane and checks the deferred save in a real-mode
bracket (REGULUS-SPEC 18.23.5). The table below is the plan's.*

| | today | Phase 3 *(predicted)* |
|---|---|---|
| NAV (M2) | 21.0KB of 24KB (85.7%) | about 17.7KB (72%) **[split]** |
| NAV screens module | being made **[split]** | + galaxy map 1.4KB + text expander 0.35KB |
| SHL | 60.1% | + the RUN row, META and Regulus stubs: about 1KB |
| STATE | RUN reserved | RUN 1,178 bytes, inside its reservation |
| TEXT part | 2,997 of 4,608 | + templates 1,396 = 4,393 |
| launch claim | 306KB of 440KB | unchanged unless the split adds a slot **[split]** (as built: 410KB at `RR_ABI` 31; 260KB of a 454KB ceiling at `RR_ABI` 34, the slots and cache derived - REGULUS-SPEC 2) |
| REGULUS.O88 | 124,310 bytes, 125 of 354 clusters on 360KB | + about 5KB of code and data: about 130 clusters |
| new files | - | `REGULUS.RUN` in `SYSTEM/APPDATA` (3 sectors) |

**The cache.** The tightest machine has 15,392 bytes spare, which already
WARNs (under 16KB). (Since `RR_ABI` 34 there is no spare line: the cache
holds the KEEP modules and R3D only, sized by the build - REGULUS-SPEC 7.4.) Phase 3 adds no cached module of its own **[split]**:
the generator rides in NAV, and the map in NAV's screens module.

**kern_mega.** Generation, the galaxy and the lane are pure computation
on STATE and NAV's bss, with no disk and no segment arithmetic. The save
is written at the return door through the existing deferred path, and the
TEXT part's templates come in through the existing door read. Nothing in
Phase 3 needs a `PKG_MEGA` arm. The rows run on kern_mega beside kern_big
(11.1).

---

## 9. The props pipeline

Stage 1 needs no new prop: generated systems use KESTREL's kinds, and the
station model draws every local kind. Once REGULUS-PROPS.md exists, the
plan stands as REGULUS-NAV-PLAN 9.5 put it:

- a `PROPS` asset part read at the door into a new 8KB shared segment
  (MODELS is full: the console's save-under is at 6,144);
- an R3D guest-model slot (about 1KB bss + 150 bytes code). R3DK is at
  84.5%, so it needs R3D's split step first;
- about 0.4KB packed per prop, so the disk stays near 140 clusters;
- `KIND_MODEL`'s 20 entries become the props' ids. The generator's
  variant draw picks among them, and `MDL_MAX` grows.

That is N7's work, unchanged by this plan, and it can be parallel with
G0-G3.

*As built (REGULUS-SPEC 11.6, 18.7; REGULUS-PROPS 7, 8): the PROPS part is
read into MODELS' last 12KB (MODELS grew to 28KB) rather than a new
segment; R3D's guest slot is 1KB of bss in all four builds; generated
systems pick props since GENVER 2 under a cost CEILING - stations among
station, hub, spindle, refinery and bastion, belts rock2 only, the
lanegate (exempt), beacon and wreck.*

---

## 10. Performance

| | worst *(predicted)* | when | lever if it bites |
|---|---|---|---|
| one system generation | 278k = 58 ms | INIT, a lane's first tick | slice it over 4 ticks (a `rg_step` state byte): not needed, since a lane frame dropped at 18 fps is invisible in a tunnel |
| an area on a generated system | 134k = 28 ms (KESTREL 84k) | a drop-out, an arrival | `AREA_ITEMS` 4 -> 3 on 8086 machines; the cap on planets per tier |
| the galaxy | 2.6M = 0.54 s | NEW RUN, CONTINUE | a narrower Prim (candidates within 2 cells: about a quarter of the pairs) |
| the galaxy map, whole | 0.39-1.2M | opening it | none needed: a pause screen |
| W1 frame | 210k CGA, 238k Hercules, 226k VGA | the lane | corner ticks (`R3_MKTICK`), or a smaller `hmax` |
| the arrival frame | 152k CGA (47%) | the first frame in | - |
| 11 POIs in view (KESTREL 7) | `MAX_MARK` 6 caps the squares | turning in a generated system | already capped: the proof holds at 6 |

*Measured since (REGULUS-SPEC 18.16, 18.18, 18.21, 18.25.2): one system's
generation 341k-980k cycles at the door (about 2.2x the model); the galaxy
**1.35 s** for a two-attempt galaxy (about seven times the model's 0.19 s
mean: it priced the decisions, not the 32-bit arithmetic), ~2.2 s
predicted for a rare three-attempt one; the tunnel 156-246k a frame on
average, 306k at worst, every frame in budget with the generation running
in slices; the first frame after the tunnel 277k on CGA since the lane's
mouth (338k before).*

Frame rate is judged on the bad scene. Generated systems add no new frame
shape: the bad scenes are NAV's A to D, and a generated system's worst
area is a one-off. The lane is under the jump's measured worst.

---

## 11. Waves

Following the owner's pattern: a wave verifies on the host and with ONE
boot to look, NAMES its rows, and writes none. The soak union and
`test-full` run once, after G8. One branch and one draft PR, pushed a
wave at a time.

| wave | delivers | stories | verification | can start | agent |
|---|---|---|---|---|---|
| **G0 contracts** - DONE (SPEC 18) | SPEC 18 (one new section; its "amends" lines carry the changes to 12.3, 15, 17.2, 17.12, 17.14 for the implementing waves): the head's GENVER, tier, faction and ruleset bytes; `RRSNF_GEN` and `sysseed`; `TK_TPL`; `EVT_SYSREC`; `rrgal.py` normative for `rrgen`, with `emit` and `panel`; `t_regulus_gal` | - | `rrgal --selfcheck`; `checkdocs` | **now** (documents and host only) | Fable: contracts |
| **G1 the generator in NAV** - DONE (SPEC 18.3, 18.16) | `rrgen.inc` = `rrgal.attempt`/`check`; NAV INIT generates on `RRSNF_GEN` | G-S3, G-S4 | guest `RRST_SYS` = `rrgal system` over 64 seeds by mailbox (`RRMB_MODE` 5); one boot | after the NAV split **[split]** | Opus |
| **G2 SETUP's SYSTEM <seed>** - DONE (SPEC 18.10) | SHL's area row third value, the hex seed editor, R to roll | G-S2 | one boot per adapter, by keys | with G1 (SHL is a separate file) | Opus |
| **G3 generated panels and recordings** - DONE (SPEC 18.9, 18.11) | the text expander, `TK_TPL` in the TEXT part, the host replay's GENVER check | G-S4, G-S5 | `rrtext --selfcheck`; F9 in a generated system replayed by `rrsim play` | after G1; the text part **now** | Opus |
| *(stage 1 playable: owner look)* | | G-S1 to G-S5 | | | |
| **G4 the run block and galaxy** - DONE (SPEC 18.17, 18.18) | RUN block, the galaxy generator in NAV, NEW RUN, the home system from the node; the debugger to Shift+F10, F10 reserved | G-S6, G-S15 (half: the page; the map and RESULT are G5's, G7's) | guest galaxy cache = `galaxy_bytes` over 16 seeds and 12 hard ones, every node's system too (`regulus-gal-exact`); one boot per adapter by keys (`regulus-run-new`); NEW RUN measured at 1.35 s on MartyPC | after G1 | Opus |
| **G5 the galaxy map** - DONE (SPEC 18.19; its choosing form SUPERSEDED by 18.25.1) | the screens module's map, G, the gate's choosing form (the offer and the ring), `EVT_LANE` and the block's `lane` for G6; the gate's scan as its lane; GENERATING... on NEW RUN; slot M3 28 KB | G-S8, G-S9 (the choice published; the lane is G6's), G-S15's map half; G-S7 half (the gate's scan) | the map and the steps equal `rrgal` over 12 galaxies under unicorn (`regulus-gal-mapx`); one boot per adapter by keys, both ways into the choosing form (`regulus-gal-map`); `EVT_LANE` replayed on the host; the opening measured at 452 / 885 / 468 ms (CGA / Hercules / VGA) | after G4 and the split | Opus |
| **G6 the lane** - DONE (SPEC 18.20, 18.21) | `NM_LANE`, W1c, the generation in the lane (a coroutine), the arrival at the far gate, `EVT_SYSREC`, F9 across a lane (`RRSRF_LOST`), the fresh segment's start state fixed; joined to G5's choice at the merge; slot M2 32 KB | G-S10, G-S11 | `regulus-lane-exact` (unicorn: three lanes on three adapters tick for tick, 223 systems in slices); `regulus-lane` (MartyPC by keys, three lanes, each F9 replayed); `regulus-gal-map` through a real GO; rrexact's 27 tunnel packets on four renderers; the tunnel 156-246k cycles a frame on average, 306k at worst | after G4 | Opus |
| **G7 death, Regulus, save** - BUILT (SPEC 18.22) | `REGULUS.RUN` (172 bytes, fenced), META and its award, RESULT's run summary, the REGULUS stub (a win), F10 and Esc's saves, CONTINUE, the title's RUN row | G-S15; G-S12, G-S13, G-S14 in part (the boxes say what is open) | the spine's fence and SHL's award and lines and NAV's CONTINUE equal `rrgal` under unicorn (`regulus-save-exact`); one boot per adapter by keys: no save greyed, F10 and Esc equal `save_bytes` and the file, close and reopen, CONTINUE same place, die greyed, REGULUS won, a doctored file refused (`regulus-run-save`); a save 0.3 s in place and 1.2 s the first, the load 0.4 s | built beside G6 | Opus |
| **G8 the pass** - OPEN | the soak union, `test-full`, kern_mega's session, the owner's look | every story's last box | the rows below, once | last | Opus harness, Fable decisions |

**Can start now, in parallel**: G0. G3's text-part half (`rrtext.py`'s
`TK_TPL`). The `lane` music piece. N7's props. **Waiting**: G1 on the
NAV split, and everything after it on G1.

*As built (2026-12-06):* G1-G3 landed together on one branch, the split
having landed first. Each wave verified on the host; the rows
(`regulus-gen-exact`, `-setup`, `-replay`) were run once as the regulus
soak union after G3, as was the look on three adapters. The generation
measured 341k-980k cycles (71-205 ms) at the door, about 2.2x
`rrgal`'s model and paid once; `JT_DROP` needed no lever; the hail of a
generated station is a template too (SPEC 18.9's as-built notes). SPEC
18.16 has the figures. Stage 1 is ready for the owner's look.

**Agent class**: Opus for the assembly waves, as NAV's were. Fable for G0
and the decisions in G8.

### 11.1 Rows named for the trailing test agent

| row | tier | asserts |
|---|---|---|
| `t_regulus_gal` | fast | `rrgal.py --selfcheck` (104 s, so `--seeds 48` in fast, and the full 200 in soak) |
| `regulus-gen-exact` | soak | the guest's generated `RRST_SYS` equals rrgal's, 64 seeds, every tier |
| `regulus-gen-setup` | soak | SETUP -> SYSTEM 1234 -> Enter: ELPAX's home station ahead, per adapter |
| `regulus-gen-replay` | soak | F9 in a generated system replays to the live checksum in guest and host |
| `regulus-gal-exact` | soak | the guest's galaxy cache equals `galaxy_bytes`, 16 seeds |
| `regulus-gal-map` | soak | the map opens, picks, commits; frames against golden checksums per adapter |
| `regulus-gal-lane` | soak | three lanes: W1's frames pinned, arrival with no hop (the glare's pixel = the sun's centre) |
| `regulus-gal-run` | soak | death deletes the save; quit + CONTINUE = same node, same ship |
| `regulus-gal-mega` | soak | the run session on kern_mega, real-mode and protected-mode brackets |
| `regulus-nav-*` (exist) | soak | unchanged: KESTREL's GENVER 0 path |

*As built: `t_regulus_gal`, `regulus-gen-exact`, `regulus-gen-setup`,
`regulus-gen-replay`, `regulus-gal-exact` and `regulus-gal-map` under these
names; `regulus-gal-lane` became `regulus-lane` and `regulus-lane-exact`,
`regulus-gal-run` became `regulus-run-new`, `regulus-run-save` and
`regulus-save-exact` (asserting that death ENDS the run and pays META, not
that it deletes the save), plus `regulus-gal-mapx`; `regulus-gal-mega` is
not a row - `regulusmega` carries one lane in a real-mode bracket. All are
in the SOAK tier, `t_regulus_gal` included.*

---

## 12. Open questions for the owner, each with a recommendation

**Answered on 2026-12-06: section 13.** Kept as they were asked.

- **Q1 Galaxy seed: 16 or 32 bits?** 16 bits is 65,536 galaxies, four hex
  digits to share, and the game's own LCG. **Recommend 16.**
- **Q2 Fog.** Show every node's dot from the start, with lanes and names
  coming by visiting (as drawn), or show nothing beyond what is known?
  **Recommend the dots**: the run's shape is legible and Regulus is a
  visible goal.
- **Q3 A lane in a recording: the record or the seed?** `EVT_SYSREC`
  (about 450 bytes per lane; replays without the generator) or
  `EVT_ARRIVE` (6 bytes; needs the same GENVER to replay). **Recommend
  EVT_SYSREC**: a recording should outlive the generator's next version.
- **Q4 Keys.** G for the galaxy and M for the system, each from flight,
  with no toggle between them? **Recommend yes.**
- **Q5 Autosave at arrival?** It costs a door and a floppy write each
  lane. **Recommend no**: save on exit, delete on death.
- **Q6 Wormspace look.** W1, W2 or W3 (pictures and GIFs). **Recommend
  W1**, with W3 as the fallback.
- **Q7 Abort in a lane?** **Recommend no** (6.6).
- **Q8 Tier = column only?** Or tier from column and sector, so a
  dangerous sector can reach back toward home? **Recommend column only
  for Phase 3**, with sectors weighting tiers once factions have rules.
- **Q9 Name blocklist.** The generator spelled MORON and ARSE in its
  first hundred systems. A blocklist covers it. Alternatively a curated
  syllable list, or authored name lists per sector. **Recommend the
  blocklist now and authored names in the story work.**

---

## 13. Decided by the owner (2026-12-06)

Section 12's questions, answered, in the form of REGULUS-NAV-PLAN 18.
Every answer that is a number is a named constant of `tools/rrgal.py`
(`python3 tools/rrgal.py tunables`), so a later change of mind is a
constant. The contract for stage 1 is REGULUS-SPEC 18 (Wave G0).

### 13.1 The questions

| | question | decided | constant |
|---|---|---|---|
| Q6 | wormspace look | **W1** - "The bending tunnel of squares looks good. W1. Maybe bend slightly less so they stay more visually 'inside' the tunnel." The bend is now 75% of the nesting limit and every square is proved inside the one before it (6.3); the tunnel has 7 squares, the packet's limit | `LANE_PICK` (`W1c`), `LANE_BEND`, `LANE_SQ`, `LANE_TURN`, `LANE_FAR_HALF` |
| Q2 | fog | "They can see the map, but only scan systems on a lane they are connected to." **Every node and lane is visible from the start; a node's scan (name, tier, owner, lane length and transit) only for the current system and those one lane from it**; a visited system keeps its scan (a reading, for the owner to overturn); REGULUS is always named (5.1, SPEC 18.12) | `FOG_SCAN_LANES` 1 |
| Q4 | keys | "m/g themselves can be the toggle." **M opens and closes the system map, G the galaxy map; the other key while one is open switches to it** (5.3, SPEC 18.12) | `KEY_SYSMAP`, `KEY_GALMAP` |
| Q7 | abort in a lane | **"No, not needed."** No control in a lane | `LANE_ABORT` 0 |
| Q5 | saves | "On exit and on demand, if they really want to savescum the system they can." **Save at the return door on leaving, and a save-now action**: proposed as **F9 on the galaxy map**, a return door (legal on kern_mega: the write is at the door, never inside the bracket). Reloading does not delete the save. **Death still deletes it - proposed, STILL OPEN** (7.2) | `SAVE_ON_EXIT`, `SAVE_NOW`, `DEATH_DELETES` |
| Q9 | names | "Generated is fine, if they come out half decent." **Kept the syllable generator and the blocklist; tuned**: head (32), middle (16, one name in four), tail (32), so no junction runs two vowels or three consonants; a doubled letter or a doubled pair is refused (3.3, SPEC 18.6) | `SYL_HEAD`, `SYL_MID`, `SYL_TAIL`, `NAME_MID_ODDS`, `BLOCK` |
| Q1 | galaxy seed size | **as recommended, not explicitly confirmed**: 16 bits | `G_SEED_BITS` |
| Q3 | a lane in a recording | **as recommended, not explicitly confirmed**: `EVT_SYSREC`, the full record | `LANE_EVENT` |
| Q8 | tier from the column only | **as recommended, not explicitly confirmed**: the column | `TIER_FROM` |

### 13.2 What the tuning printed

Forty of the 200 star names `rrgal.py` printed for seeds `s * 331 + 7`
(the selfcheck's), after the tuning:

```
SEVOMOR ELTIS ZADOR TAMAVOS ARLIS TRITEL DUSORUS SARIC ALMAR VELANA
RILON ANVAN MANA SEGAR ORNE VALYR TARUS ARMIGOR TRITHA RONOS
LOKERA ALRIS VERIC RIRAVEL ULZEN KIDUS HENERAN MITIS VAPAX NEVEMOR
TRILIS DRARUS RORAN LOCAR ESTAN KAVOS NOVEL NOLA KIXIS CYZEN
```

Before it the same seeds spelled TEAR, TAAR, QUEULNO, LYRDRA, ISSESE and
GARAR. `rrgal.py names SEED -n 200` prints a list from any seed.

### 13.3 Where this plan now differs from the SPEC

REGULUS-SPEC 18 is stage 1's contract. It settles, beyond this plan: the
record head's faction byte now carries the context's faction (rrgal had
left it zero); the panel templates are entries of SPEC 17.12's shape with
substitution codes, under five new field keys (3.6's labels were free
text); the two places rrgal's proofs departed from rrnav's (3.8) are
decided (SPEC 18.8.2: rrnav's checks move, rrgal's are the same ones).

### 13.4 Decided by the owner (2026-12-06, later): death, the save key, scans

These replace what sections 6, 11.1, 13.1 (Q5) and REGULUS-SPEC 18.12 say
where they differ; the wave that builds the run (G4, G7) applies them.

- **Death does not delete the save: it UPDATES it.** "Death ends the
  current galaxy run. It shouldn't delete a save, just update it. They earn
  currency to spend in a meta store that can let them get further easier
  next run, when we get to that phase." So the save file holds a META part
  (currency earned, later unlocks) that death writes, and a RUN part that
  death ends (marked over, not removed). The meta store itself is Phase 6;
  Phase 3 reserves the META bytes and writes the currency. The row
  `regulus-gal-run` asserts "death ends the run and the save still loads
  with the currency credited", not "death deletes the save".
- **F9 stays the recording save while the game is being developed** ("F9 is
  save replay. Though that is for debugging so maybe the final state can be
  that?"). The save-now action therefore gets another key until release
  (to be chosen in G4 from the keys REGULUS-SPEC 17.5 leaves free, and
  shown on the galaxy map's key line); at release F9 may become save-now
  and the recording save move to a debug key. Not decided further.
- **Visited systems keep their scan** (confirmed).

### 13.5 Decided by the owner (2026-12-06, third round)

- **The galaxy seed is 16 bits** (Q1). "This doesn't need to be world class
  random." A 16-bit seed is four hex digits the player can read and type
  (the setup row's `SYS 1A2B`), and 65,536 galaxies; 32 bits would be eight
  digits and buy nothing the game needs.
- **A recording across a lane** (Q3): left to us - "mostly for debugging".
  As recommended: the recording carries the full system record at each
  lane, so a replay never depends on the generator's version.
- **The danger tier comes from the map column** (Q8): yes, "and we'll add
  more info to the scan as well when we get to actual gameplay".
- **Save-now is F10** for now ("We will rework the keyboard layout later
  anyway"). F10 is the debugger's key in every mode today (REGULUS-SPEC
  6.2), so G4 moves the debugger to another key (or a chord) when it builds
  save-now; F9 stays the recording save. *G4 did: the debugger is
  Shift+F10, plain F10 is dropped by the spine until G7 builds the save
  (SPEC 18.17).* *G7 did: plain F10 is queued and SHL saves the run with
  it (SPEC 18.22).*
- The debris field's near cost (24.5k cycles on CGA) is accepted for now.
- The overlay goes off at EVERY subspace exit (confirmed).
