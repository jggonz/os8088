# Regulus Run: THE REGULUS SYSTEM - the endgame's star system

Status: **DESIGN (2026-12-09), then BUILT in the same branch** - the
contract is REGULUS-SPEC 18.26; the build's state is at the end of this
file (*As built*). Every invention not found in the game's own text is
marked **PROPOSED** for the owner to accept or change.

The owner, 2026-12-09: *"Set an agent on designing the regulus system too.
The end goal for this will be a mission that spawns on entry (one per
pilot) and carries you through the endgame, but that doesn't need to be
part of this work. It uses the dyson sphere. You can have it replace
kestral, and take out the other skirmish systems other than the generated
one (which does need a rename, not System 1234)."* Earlier: *"kestral and
the other skirmish systems can go away, though, so that is likely size
neutral"*; no comedy ships or props (comedy lives in the factions'
writing); the game fits one 360KB disk.

## 1. What the game already says Regulus is

Everything the fiction has today, quoted (nothing else is known):

| source | words |
|---|---|
| `talks/story.txt`, STORY0 (the backstory talk) | VANCE: *"A MAN IN THE BAR SAYS REGULUS PAYS ANY PILOT WHO GETS THERE."* ORRIN: *"YOU'RE THE ONE ASKING ABOUT REGULUS. NOBODY ASKS ABOUT REGULUS UNLESS THEY'VE GOT NOTHING LEFT."* *"IT PAYS, IF YOU ARRIVE. IT'S A LONG WAY EAST, GATE AFTER GATE, AND THE LANES ARE FULL OF PEOPLE WHO WANT YOUR HOLD."* |
| `topics/ships.txt` (VANCE's card, the seed page) | *"... AND A RUMOUR ABOUT REGULUS."* *"HOME IS AT THE MAP'S LEFT EDGE, REGULUS AT ITS RIGHT."* |
| `topics/tutor.txt` page 7 | *"CROSS THE GALAXY FROM HOME TO REGULUS, ONE GATE AT A TIME."* |
| REGULUS-FACTIONS-PLAN 5.5, `rrgal` node roll | **THE ORG spreads**: its odds of being a node's second faction rise with the tier - *"it is buying the road to Regulus"* |
| the factions plan, ISKRA's card | *"SHE ESCAPED THE ORG WITH ITS MAP TO REGULUS"*; *"I HAVE THEIR MAP. ALL OF IT. REGULUS TOO."* |
| `comms.txt` | a pilot's DEATH line: *"REGULUS... WAS..."* |
| REGULUS-BACKDROPS, the owner's pick | *"dyson (will be in regulus itself; the system we'll design out)"* - the straight swarm, not the budget joke |
| REGULUS-SPEC 11.7, 17.1.1 | `RRBD_DYSON` (14), the DYSON SWARM template - *"a star inside a tilted ring of collector plates"* - BUILT on all three adapters, FULL and FAST, and **never generated**: `FORM_DYSON` is the hook for Regulus' own record |
| REGULUS-SPEC 18.17, `rrgal.galaxy` | the galaxy's last column holds REGULUS; its node is always named REGULUS, always tier 7; it has 1-4 lanes (400 galaxies: 105 one, 165 two, 99 three, 31 four), all from column 6, so every lane arrives from the WEST |
| REGULUS-SPEC 18.22 | arriving there is a WIN: RESULT's `REGULUS`, +100 CROWNS |

So Regulus is: **far east, at the end of every road; it pays whoever
arrives; THE ORG is buying the way there; there is a swarm of collector
plates round its star.** Who pays, and why, is the endgame mission's to
tell (not this work's).

## 2. The design

### 2.1 What the system IS

One great object and the people round it. The STAR is REGULUS, wrapped in
its swarm (`FORM_DYSON` on the star's record - the existing template, at
the star's existing sizes: no new art, no new model). Everything else in the
system is there because of the swarm:

- **No living planets.** Its one planet is **QUARRY**, a SHATTERED planet
  (the existing form) - the world the plates were cut from. *PROPOSED.*
- **TAILINGS**, a ROCK FIELD belt (the existing form and `rock2` up close):
  the swarm's construction debris in a ring. Salvage. *PROPOSED.*
- **SPALL**, a DERELICT of variant 2 (`dsection`, a station section),
  close in under the swarm: a piece of it that came down. *PROPOSED.*
- **LASTPORT**, THE ORG's station on the western approach - the road it
  bought ends here; the last dock before the sphere. *PROPOSED (name;
  THE ORG is the fiction's).*
- **WAYMARK**, a beacon on the approach: a nav fix half way in. *PROPOSED.*
- **KEYSTONE**, a station ON the swarm, **of no faction** (the panel's `?`
  speaker, 21.8.1's existing rule for a station of nobody): *where Regulus
  pays.* The FINAL PLACE. *PROPOSED (name; the paymaster's identity is the
  endgame mission's).*
- **The gates**: one a lane, `'>'` and the far node's name, at the lane's
  bearing (18.25's rule, unchanged) - so always on the west rim.

What makes it the END and unlike every generated system:

- it is the only system with the swarm, the only one with no living
  planet and no nebula, and the only one whose stations are not drawn from
  a tier's roll;
- its approach is a LINE, west to east, from the gates through LASTPORT
  and WAYMARK to KEYSTONE under the swarm: the system is read as a road in;
- the swarm GROWS as you go in (2.2), from a small bright ring at the
  gates to a third of the view at the sphere;
- its tables are the heaviest hulls the factions fly (tier 7's band 2,
  every row a faction's ladder), and the factions in them are the ones the
  fiction puts on the road: THE ORG (holds it), THE FEDS (the law that
  follows the money), SCALLYWAGS and THE KLANG (the scavengers in the
  tailings).

### 2.2 The swarm from far, mid and near

The swarm is the star's form: `rrnav.bd_fields` draws a star's form at
`2 t`, t its display tangent (17.1.1), FULL as the subject (a jump to it,
at it out of contact) and the FAST BACKDROPS option's form otherwise.
Its radius is 250 su (KESTREL's star 150, a generated star 120-170): the
sizes follow from the geometry the game already has:

| where | distance | true t | drawn t (the clamp) | drawn as |
|---|---|---|---|---|
| FAR: a gate (arrival out of the lane) | ~15,000 su | 68 | 2 x 68 = 136 | a small ringed star on the east horizon |
| MID: LASTPORT, WAYMARK | ~9,700 / ~5,300 su | 105 / 193 | 2 x min(t, 170) = 210 / 340 | the ring and its plates plain |
| NEAR: KEYSTONE, SPALL (a local object) | ~2,100 su | 487 | 2 x 170 = 340 | the ring over the station |
| AT THE SWARM (a jump to the star: no local object) | its stand, 3,414 su | 300 | 2 x 300 = 600, FULL | the plates fill a third of the view |

The jump to the star stops at its stand as every star's does; nothing in
NAV changes for it. On VGA/EGA the template's Regulus-16 inks; on CGA its
four; on Hercules its patterns - the template is drawn exact on all three
(11.7, `t_regulus_bdtpl`).

### 2.3 The layout (CHOSEN: alternative A, "the road in")

The record is an **AUTHORED BODY plus the node's GATES** (REGULUS-SPEC
18.26): the generator, given a Regulus context, takes the body's POIs,
zones and tables in place of steps 1-8 and still places the gates (step 9)
from the lanes - so a gate is where its lane goes in every galaxy, as
18.25 requires, and the record passes every proof a generated one does.

**POIs** (x, y in su; west is -x, where every lane arrives):

| # | name | kind | form | x, y, z | r | faction | action | for the endgame mission |
|---|---|---|---|---|---|---|---|---|
| 0 | REGULUS | SUN | DYSON | 0, 0, 0 | 250 | - | - | the sphere: the last place to be SENT |
| 1 | LASTPORT | STATION | - | -9800, 2400, 4 | - | THE ORG | DOCK | the first dock after arrival: refit, the ORG's hail; a SETUP flight starts here |
| 2 | WAYMARK | BEACON | - | -5600, 1300, 2 | - | - | SCAN | the mid stage on the road in |
| 3 | KEYSTONE | STATION (parent 0) | - | -1900, 900, 6 | - | NOBODY | DOCK | **the FINAL PLACE**: the interim ending fires on arrival here |
| 4 | QUARRY | PLANET | SHATTERED | 5200, -4300, -8 | 60 | - | SCAN | a place to be sent (east, past the sphere) |
| 5 | TAILINGS | BELT | ROCK FIELD | -3600, -6800, 0 | (160) | - | SALVAGE | a place to be sent (the scavengers' ring) |
| 6 | SPALL | WRECK (parent 0) | DERELICT v2 | 2300, 1700, 10 | (40) | - | SALVAGE | a place to be sent (close under the swarm) |

(As built the order is the ROAD IN - first drafted with KEYSTONE at 1, it
moved to 3 so that LASTPORT is the first CL_LOCAL POI and a SETUP flight
starts at the ORG's dock rather than at the final place.)
| 7.. | `>name` | GATE | - | the lane's bearing, 14,600-15,400 su out | - | (zone's) | ENTER GATE | the ARRIVAL POINT (the gate came through) |

Seven authored POIs and one to four gates: at most 11, so the two SITE
POIs (22.3) always fit. KEYSTONE and SPALL are children of the star, which
exempts them from the star's stand in the generator's check (as a station
is exempt from its planet's) - they are inside the swarm's stand.

**Zones** (first match), danger of 256 a roll, encounter table:

| zone | shape | danger | table |
|---|---|---|---|
| LASTPORT | disc at LASTPORT, 1,800 | 16 | 0 |
| THE SWARM | disc at the star, 3,000 | 40 | 2 |
| THE ROAD | lane LASTPORT - KEYSTONE, half width 1,200 | 56 | 0 |
| TAILINGS | ring round the star, 6,000 - 8,400 | 120 | 1 |
| open space | - | 72 (tier 7's 60, plus a fifth) | 0 |

**Tables** (weight, faction, ladder slot, AI profile; tier 7 = band 2, the
heaviest of each faction's ladder, 19.9.4):

| table | rows |
|---|---|
| 0 THE ORG'S ROAD | 112 ORG light, 64 ORG heavy, 48 FEDS fast, 32 FEDS light |
| 1 THE TAILINGS | 96 SCALLYWAGS light, 64 SCALLYWAGS fast, 64 KLANG heavy, 32 KLANG light |
| 2 THE SWARM'S WATCH | 128 ORG heavy, 64 ORG fast, 64 KLANG fast |

The head: tier = the node's (7); faction = the node's primary (a run) or
THE ORG (SETUP); light 0; the jump fuel odds the node's. All *PROPOSED*:
the numbers are first-pass, the factions the fiction's.

### 2.4 The alternatives (for the owner to redirect)

- **B, "the siege".** No dock before the end: KEYSTONE is the only station
  and every zone is dangerous (the ORG and the KLANG at war over the swarm,
  the relations table's -2). The run's last system is a fight through to
  the sphere. Harsher, simpler (5 POIs), and it costs the player the refit
  a run has earned; the endgame mission would then have nowhere to stage
  from but KEYSTONE.
- **C, "inside the swarm".** Everything close: three DERELICT plates and
  KEYSTONE inside 3,000 su, the gates far out and nothing between. The
  sphere is always huge, but the approach is one long jump with nothing on
  it, and three derelicts in view are the dearest frames in the game (the
  derelict models and the FULL swarm together, 6.5.1).
- **A (chosen)** puts a stage at each distance - arrival, a dock, a mid
  point, the scavengers, the final place - which is what a mission that
  "carries you through the endgame" needs, and every frame in it is one the
  game already draws.

## 3. Arriving at Regulus: today and after

**Today** (REGULUS-SPEC 18.22, `rrshl.asm` `sh_runtk`): the node is
generated like any other (named REGULUS, tier 7), and the FIRST flying frame
after the lane's arrival finds `run_node` = the Regulus node and goes to
RESULT `REGULUS` (WON, +100 CROWNS). The system is never flown.

**After this work** (*PROPOSED interim, built*): a run arriving at Regulus
flies the Regulus system (2.3), and the ending fires at the FINAL PLACE:
the first frame of a run in `SYSTEM` mode at the Regulus node with NAV in
`AREA` and HERE = KEYSTONE (POI 3). Everything else about RESULT, the save
and the CROWNS is unchanged. **The cheap fallback** - the ending at entry,
as today - is SHL's one comparison removed; the system is then still what
the node makes (a frame of it is drawn before RESULT).

## 4. The skirmish side (SETUP)

The owner's words are read as: the SETUP row that today offers
`EMPTY PLANET STATION SUN+NEB SYSTEM KESTREL SYS 1234` keeps only two
values, **REGULUS** and **the generated system, named by its seed**. The
five FIGHT AREAS (`rrsim.AREAS`' first five) leave SETUP. *PROPOSED -
the one reading of the brief this work had to make*: the areas are not
systems in the code's own words (they carry no system record and no NAV),
but they are the other values of the row the owner calls the skirmish
systems, and they are the only "others" there are. **What stays**: the
FLT AREAS table (the attract demo is a fight in one, the frame benchmark's
areas 5-13 are the bad scene, and recordings name them); a fight in an
area is still how a test starts a deterministic Skirmish (it pokes the
scenario, as `regulusframe` and `regulusckart` already do). **What the
owner may flip**: if "skirmish systems" meant systems only, the five fight
areas come back as values 0-4 of the row (SHL's `cl` and two compares).
**Ruled 2026-12-11** (the owner: *"we should have taken those out of the
game. Those were prototype areas used to test the engine ... The current,
final state should be a fight in a random position inside either REGULUS,
or a generated system"*): the fight areas stay OUT (40779d21e, which put
them back as values 0-4, is reverted), the row keeps its two systems, and
Enter on either is a SKIRMISH - the player at a random open-space place of
that system, the ENEMY row's ship spawned hostile there, no run, the
fight's end to RESULT (REGULUS-SPEC 18.26.5, `RRSNF_SKIRM`).

The page (`SKIRMISH SETUP`):

```
 YOU    < CORSAIR >
 ENEMY  < FIGHTER >        (inert in a system flight - see 8)
 SYSTEM < REGULUS >   /   SYSTEM < KATAKOS >
```

- **The name of the generated system** is the generator's own: the
  system's STAR NAME, made as the galaxy names a node - `make_name` on
  `Stream(seed ^ 4E4Dh)`, longest 7 - and handed to the standalone context
  (`GENVER` 9), so SETUP and the flight agree by construction (seed 1234h
  reads `KATAKOS`). First drafted as `make_name` on the record's own stream
  after the gate draw, which disagreed with the flight on the ~6% of seeds
  whose first attempt is refused (a retry draws the name again). SHL
  carries the name maker as SHARED SOURCE (`apps/regulus/rrname.inc`, the
  generator's `rg_name`, and `build/rrgen/rrnamet.inc`), never a copy of
  the result.
- 0-9, A-F and R still edit the seed while the row is on the generated
  system (18.10), and the name follows at once. The seed itself is shown
  in the hint line on that value: `SEED 1234  |0-F R| SEED  |ENTER| FLY`
  *PROPOSED*.
- The row's label is `SYSTEM` (was `AREA`); SETUP starts on REGULUS.
- REGULUS in SETUP is the standalone Regulus: the authored body with the
  standalone gates (LANEGATE, sometimes FARGATE), seed 5247h, tier 7, THE
  ORG as the system's own faction.

## 5. Bytes and clusters

Measured on the tree before (2026-12-09, `make`): `REGULUS.O88` 283,390
bytes, 280 of `regulus360.img`'s 354 clusters; the TEXT part 4,388 of its
5,632.

| what | removed | added |
|---|---|---|
| NAV: the pack (`nv_pack`) | KESTREL, 544 (32 head and directory, 368 record... as packed) | the Regulus BODY (measured: 18.26.6) |
| NAV: code | `.pk`'s copy | the Regulus branch in `rg_attempt`, `rg_node`'s flag, INIT's standalone Regulus, the panel's authored-POI gate (measured) |
| TEXT part (MODELS, from disk) | KESTREL's 11 scans and 2 hails, 2,262 bytes with their index rows | seven Regulus scans (measured) |
| SHL | `KESTREL` (7), the fight path of `.fly` | `REGULUS`, the name maker and its tables (measured) |
| SETUP rows | five fight areas | - |

The owner expects about size neutral; 18.26.6 has the figures as built.

## 6. The test ripple (every row, tool and document that names KESTREL or a removed choice)

`grep -i kestrel` over tests/, tools/ and docs/ (this tree): 31 files.

| what | how it moves |
|---|---|
| `rrnav.KESTREL` in the host tools (`rrnav.py` selfcheck groups, `pics`, `rrnavbench`, `rrtext.ident`, `rrtalk`, `rrexact`) | KESTREL stays a **HOST FIXTURE** (in `rrnav.py`, never emitted): it is a fixed record every NAV proof was written against, it costs the shipped game nothing, and a proof of NAV's geometry does not need to be about the shipped system. What is ABOUT the shipped system moves to `rrnav.REGULUS` (the standalone record) |
| `rrtext` selfcheck ("a POI of KESTREL has no scan") | REGULUS' seven authored POIs each have a scan |
| `t_regulus_nav` (pack round trip), `t_regulus_genmod` (INIT with RRSNF_GEN clear copies KESTREL; KESTREL's panel off the index) | the pack holds the Regulus body; INIT with RRSNF_GEN clear makes the standalone Regulus byte for byte; Regulus' authored POIs' panels off the index and its gates' by template; **Regulus in a galaxy context against `rrgal` under unicorn** |
| `t_regulus_navmod`, `t_regulus_galmap`, `t_regulus_sim`, `t_regulus_gal`, `t_regulus_bdtpl` | host-only: KESTREL as the fixture; `t_regulus_gal` adds the Regulus record's proofs over galaxies; `t_regulus_bdtpl`'s "FORM_DYSON never generated" stays true of every non-Regulus context |
| `pjump-fight-s7.rrc`, `pjump-parley-s13.rrc` (KESTREL's record inside) | replay from the record they carry (GENVER 0 plays as it always did); unchanged |
| `gen-1234-s11.rrc` and the other generated recordings | re-recorded under the new GENVER where a row regenerates them |
| `regulusnav`, `regulusnavkeys`, `regulusprops`, `reguluscockpit`, `regulussong`, `regulusmega` (MartyPC; KESTREL by pokes or by SETUP's row) | to REGULUS: the standalone record from `rrnav.REGULUS`, its POIs by name (LASTPORT for HIGHDOCK, KEYSTONE for REFINERY, TAILINGS for SHOALS, LANEGATE kept, WAYMARK for BEACON 7) |
| `regulusflight`, `regulusroute`, `regulustopic`, `regulusmega` step 4, `regulusnavkeys` (a Skirmish FIGHT started by SETUP's Enter) | the fight is started by poking the scenario (an area, `RRSNF_SET | RRSNF_NEW`) and `RRMB_MODE` FLIGHT - the `regulusframe` way; SETUP's own Enter is checked to start the SKIRMISH (2026-12-11, `regulus-skirmish-after-run`), and a row that wants the station start pokes it (`regulusnavkeys.station_flight`) |
| `regulusgen` (SETUP's row to SYS: Right x2 from the default; the run's REGULUS step) | the row: Right x1 from REGULUS; the run's end: after the lane to REGULUS, a jump to KEYSTONE, then RESULT |
| `regulushold`, `regulusmods` (SETUP's Enter into a SYSTEM flight) | unchanged in shape: the default is REGULUS |
| docs: plans (GALAXY, NAV, PLAN, SHIPS, PROPS, ENCOUNTERS) | history; left as written (they are plans and logs) except where they state the current behaviour |
| new **`regulus-system`** (MartyPC) | 7 |

## 7. The new row, and what turns it red

`regulus-system` (`tests/regulussys.py`, soak): on the 5150 with VGA, CGA
and Hercules - SETUP offers exactly `REGULUS` and the seed's name; Enter on
REGULUS flies the standalone record, which equals `rrnav.REGULUS` byte for
byte (POIs, zones, tables, names); the star's backdrop is the DYSON form
from the arrival gate (FAR), at LASTPORT (MID) and at the star (NEAR,
FULL); the panel's scan of REGULUS is the authored text. Red: the body's
form byte zeroed (no swarm); the pack's KESTREL back; SETUP's row with a
third value.

## 8. Hooks the endgame mission will need (NOT built)

- **The entry spawn**: 23's `ARRIVE` at a GATE, or an `EF_PLACED` record
  (23.6.3) placed on the Regulus node's gate at the run's start - the
  mission "spawns on entry". One a pilot: the record's chunk chosen by
  `RRSN_PLAYER`'s pilot (the run's card, 21.8) - a per-pilot table of
  (pilot -> chunk, node) beside the placed records.
- **Places to be sent**: the POI indices are FIXED (0-6) in every galaxy, so
  a mission names them by number: LASTPORT 1, WAYMARK 2, QUARRY 4, TAILINGS
  5, SPALL 6, the star 0; KEYSTONE 3 is the end (`RG_FINAL`). 23's reserved `STEP` trigger and the
  talk ops reserved for missions (`mission`, `mstep`, `ifplace`,
  `setplace`) are where the stages hang.
- **Flags**: the talk flags (`run_tflags`, 20.5) for the mission's stage;
  `RUNF_REGULUS` already marks the win.
- **The ending**: the interim's comparison in `sh_runtk` (POI 3, AREA) is
  the one place the mission replaces with its own last stage.
- **Per-pilot variation points**: the KEYSTONE hail (a station of nobody:
  its talk could be the pilot's), the TAILINGS table's factions (the
  pilot's rivals), the final talk's outcomes.
- **The ENEMY row** of SETUP is inert once SETUP offers only systems; the
  outstanding D19 (*"choosing the enemy's faction and hull"*) is where it
  gets a job again, or it goes.

## 9. As built

See REGULUS-SPEC 18.26 *As built* and the diary
(docs/HOW-REGULUS-WAS-BUILT.md, *The Regulus system*).
