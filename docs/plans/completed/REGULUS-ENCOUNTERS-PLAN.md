# REGULUS RUN - ENCOUNTERS: the INTERCEPT, the EVENT and the text sets

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** E1-E3, E5 (the base, measured) and E6 (the fifty standalone encounters) are BUILT; E4's fold was evaluated and not made. Carried: the `ROUTE` hail intercept, the op `branch`, a formless place's missing backdrop while held, the encounters' amounts against play, and authoring past the shipped library. Its corpus and catalogue moved with it ([regulus-base-text/](regulus-base-text/), [regulus-encounters/](regulus-encounters/)). Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (2026-12-09): E1, E2 and E3 BUILT; E4 EVALUATED (the fold not
made - its figures in E4 below); the ROUTE hail intercept to come.**
- REGULUS-SPEC 23, the contract, with 23.13 what E1-E2 built, 23.14 what
  E3 built, and where building them amended it;
- `tools/rrenc.py`, its normative host model, checked by
  `t_regulus_enc` (`soak`);
- NAV's `apps/regulus/rrenc.inc` and SCR's half, held to the model by
  `t_regulus_encmod` (`regulus-enc-exact`) and played by
  `tests/regulusenc.py` (`regulus-event`, `regulus-intercept-hail`).

The counts behind the numbers below are in
[../reports/REGULUS-ENCOUNTER-COUNTS-2026-12-09.md](../../reports/REGULUS-ENCOUNTER-COUNTS-2026-12-09.md).
Where this plan and REGULUS-SPEC differ, the SPEC is the contract, cited
below as `SPEC n`. E1 and E2's stories are ticked below with what was
built instead where it differs; the diary is
[../HOW-REGULUS-WAS-BUILT.md](../../HOW-REGULUS-WAS-BUILT.md).

The owner's brief (2026-12-09) is quoted at the top of SPEC 23.

## The waves, in build order

Every wave has these parts:
- a host check first: `rrenc.py` grows to the wave's behaviour, and
  `t_regulus_enc` is extended to hold it;
- the guest code;
- the rows that wave names.

Every wave also has kern_mega work (CLAUDE.md: a SHIPPED kernel), and
`regulusmega` is named beside kern_big's rows each time.

Costs are labelled:
- **ESTIMATED**: a guess, with its reasoning in SPEC 23.12;
- **MEASURED**: when the wave lands it writes the measured figure here.

### E1 - one authored ARRIVE event with a talk, at a planet

**Story.** On the FIRST arrival at a planet with nothing to do, about 80%
of the time, a ship holding off the planet hails. C opens a talk. Its
outcome is one of three:
- a note;
- the ship leaves;
- (CIVIL-FIGHTS) the ship fights when provoked.

The planet stays a background prop while the ship is there. It becomes the
planet's local object again once the ship has gone. Coming back later, or
after a CONTINUE, there is no event.

**Built in E1** (SPEC 23.13 is the as-built account):
- [x] The record (SPEC 23.3): SEVEN CORE records in NAV's image
  (`ne_core`), the E1 and E2 ones together (23.13.3). There is no pack yet.
- [x] The roll (23.5.2) and the pick (23.5.3) - `ne_entry`, equal to
  `rrenc.poi_entry` (`regulus-enc-exact`).
- [ ] ~~The EVENT TABLE at entry (23.5.4), in THE RUN'S RAM~~ - not
  needed with no PLACED record: the entry is computed when asked
  (23.13.2 1). E3 builds the table.
- [x] The fire and the VMAP bit (23.5.5); the segment LOST.
- [x] NAV's live bytes (23.9) - 16, not 4, past the CRC (23.13.2 2).
- [ ] ~~The HELD place (23.4.3)~~ - not needed: a PLANET is a body on the
  sphere, never a local object, so a ship beside one is today's case; no
  E1-E2 record puts a ship at a prop place (23.13.2 7). E3's pack builder
  refuses such a record until HELD is built.
- [x] The talk in the topic STORE (`ER_CHUNK` 0FFh, `ER_NODE` an
  `RRTK_*`); a no-ship event speaks as nobody (`RRTS_NONE`), a ship's as
  its pilot (`RRTS_PILOT`). `RRTS_ENC` waits for E3's chunks (23.13.2 3).
- [x] Authored: ENCSUN (a sun), ENCNEB (a nebula), ENCCOM (a comet) - each
  opens at once - and ENCSURV (a planet: a MERIDIAN survey tender that
  holds and hails). `apps/regulus/art/encounters/core.txt`.

**Rows:**
- new `regulus-event`: an arrival at a planet with a roll forced by a
  seed known to hit, then the hail, the talk, the release, the prop back,
  and no event after a CONTINUE;
- `regulus-arrival`, `regulus-talk`, `regulusflight`, `regulus-run-save`,
  `regulusmega`;
- `t_regulus_enc`, `t_regulus_nav`, `t_regulus_talk`.

**Costs (ESTIMATED):**
- NAV about +700 bytes. Group 1 then takes a second read: 96 bytes short
  today, MEASURED. That costs about 400 ms at the door (7.6.6).
- SCR about +80 bytes. M3's slot grows 1 KB.
- TLK about +60 bytes.
- No disk change beyond the code.

**Costs (MEASURED, E1 and E2 together, SPEC 23.13.4):** NAV +873 (slot
28 -> 29 KB), SCR +107 (its slot already 29 KB), TLK 0, the topic store
+1,664, STATE 0. Group 1 was ALREADY at two reads in the tree E1 merged
onto (17.8.2's gas talk and fuel pod: 64,755 packed); it is 65,593 now,
still two. The claim 389 KB of 454 (headroom 65 KB); regulus360 +2
clusters.

**Effort:** about two agent-days.

### E2 - one non-combat HAIL intercept (`SHORT`)

**Story.** A jump to a place with a `SHORT` record waiting ends `stand`
short of it, with the place pinned in the distance (11.7.2). A CIVIL ship
hails. Talk it out, or J on: the jump resumes. Either way the place is
resolved.

An abort before the stand-off point resolves nothing.

**Built in E2:**
- [x] the stand-off drop-out: `ne_arm` at the departure, `ne_stand` at
  each jump decision point, `nv_dropout` with the destination pinned
  (`nv_dpin`, 11.7.2); an abort before the stand-off disarms;
- [x] the hail with the ship HOLDING: a CIVIL ship never fires first; a
  HOLD record's is the parley's (`FSPAWN_PARLEY`); C opens the ship's talk
  (`ne_tk` ahead of `nv_ktalk`);
- [ ] ~~the op `spawn` (33h), with `RRSL_ENC`~~ and ~~the op `note`
  (2Eh)~~ - not needed: the record's own spawn places the ship at the
  fire, and the talks end through the ops already built (23.13.2 6);
- [x] authored: ENCTRAD (a MERIDIAN free trader, CIVIL: jump fuel for
  credits), ENCPATR (a FEEDERATION patrol, HOLD: a fee or a fight),
  ENCPROS (a GORSE CO prospector, CIVIL-FIGHTS: food for credits, news for
  a tip) - three factions' voices;
- [ ] `ROUTE` hail intercepts are E4's (23.13.2 9).

**Rows:**
- new `regulus-intercept-hail`;
- `regulus-lane`, `regulusnav`, `regulusnavkeys`, `regulus-talk`,
  `regulusmega`.

**Costs (ESTIMATED):**
- NAV about +300 bytes;
- TLK about +120 bytes (the 79 idle bytes are gone, so M5 grows 1 KB);
- SCENE +2 bytes.

**Effort:** about two agent-days.

### E3 - THE TEXT SETS

**Story.** At NEW RUN and at CONTINUE a `LOADING` note shows, and the
run's sets are read. Events now draw from the loaded pool. Their talks
come from LZB chunks unpacked at the fire.

**Built in E3:**
- `REGULUS.ENC` built by a host tool: `tools/rrenc.py`'s `pack_build`,
  promoted to a `make` rule;
- the directory generated into NAV;
- the run-start roll and the placement (23.6.2, 23.6.3);
- `RRSV_ENCRD` 31 and `RRSV_ENCTOP` 32 (23.6.5, 23.6.6);
- `st_ttop`'s chunk switch;
- the op `branch` (34h, the place hash);
- a check that `RRSV_UNLZB` is correct with DS on THE RUN'S RAM.

E3 authors the first real sets, CORE first, then about 20 encounters.

**Rows:**
- new `regulus-encsets`: NEW RUN and CONTINUE load the same list, a
  chunk opens, and a damaged pack is refused with a note rather than a
  hang;
- `regulus-run-new`, `regulus-newrun`, `regulus-run-save`,
  `regulus-topic`, `regulusmega`;
- `t_regulus_budget` (the new file on the disk).

**Costs:**
- ESTIMATED: spine about +200 bytes, NAV about +300 bytes, TLK about
  +50 bytes.
- MEASURED: the directory is 8 bytes a set.
- PREDICTED read: 2.0-3.2 s at the run's start on kern_big, plus the
  door on kern_mega.
- DERIVED decode: up to about 277 ms a chunk.
- DERIVED disk: about 20 clusters for 20 encounters.

**Effort:** about three agent-days. Authoring the 20 encounters is the
owner's or a writer's.

**AS BUILT (2026-12-09, REGULUS-SPEC 23.14):**
- [x] `REGULUS.ENC` built by `make` (`tools/rrenc.py pack`) as the
  package's LAST PART, lazy (23.14.2 - not a file: it rides every medium
  the package does); the builder REFUSES a broken record, a missing talk,
  and a ship-bearing ARRIVE record at a prop place while HELD is not built.
- [x] The directory generated into NAV (`rrencdir.inc`, 12 bytes a set).
- [x] The run-start roll and the placement in NAV (`ne_pool`), equal to
  `rrenc.ram_load` byte for byte (`t_regulus_encmod`); a head of the same
  seed is not read again (CONTINUE, a door, a NAV swap).
- [x] THE RUN'S RAM sized from what is free: THE ADAPTER'S BLOCK +32 KB (31 before R3D's INIT tables freed 192 bytes a home)
  (the largest home one segment), 49,888 bytes the least machine's
  (VGA/EGA), the same sets on every card (23.14.1). 13.2.2's stale
  figure corrected.
- [x] `RRSV_ENCRD` 31 (sector reads through a staging room; kern_mega's
  real-mode bracket by the return door). `RRSV_ENCTOP` 32 NOT built: the
  chunk is `RRSV_TOPIC`'s topic `RRK_ENC` 0FEh (23.14.4).
- [x] `RRTS_ENC` in the speaker; TLK's topic switch at no byte's cost.
- [x] The seven talks moved into two sets (CORE: the four events; HAILS:
  the three intercepts); the topic store back to 14 KB.
- [ ] ~~A `LOADING` note~~ - not built: two `READ_AT` calls of the
  2.3 KB pack, once a run (23.14.3).
- [ ] The op `branch` (34h) - not built (no talk wants it yet).
- [ ] The 20 authored encounters - the owner's or a writer's.
- [x] The BASE module MEASURED and not built (23.14.6: it does not pay
  in RAM; on disk 16-38 KB net at 100-200 encounters).
- [ ] The new row `regulus-encsets` - not added: `regulus-enc-exact`
  holds the roll, the read list and the pool table to the model, and
  `regulus-event` / `regulus-intercept-hail` play the chunks' talks on
  the glass.

### E4 - FOLD IN the fuel events and the interception

**Story.** Nothing visible changes. DRIFT, GAS CLOUD, DISTRESS, THE
TANKER, THE PIRATE and the zone interception become CORE records on the
one code path (SPEC 23.4.1). The GAS CLOUD gains its talk from the
drop-out: `EF_ATONCE`, `RRTS_SHIP`, and the ops `givefuel`, `iffuel` and
`takefuel` re-pinned to subspace fuel.

**Proof.** Every recorded run in `tests/` replays to the same end, so
`RR_SIMVER` does not move for the fold. Only the GAS CLOUD's talk is new.

**Rows:**
- `regulus-fuel`, `regulus-fuel-events`, `regulusflight`,
  `regulus-gen-replay`, `regulus-save-exact`, `regulusmega`;
- `t_regulus_sim`, `t_regulus_play`.

**Costs (ESTIMATED):** about -200 to +200 bytes in NAV, depending on how
much of `sub_dry` / `fuel_area` folds. TLK gains about +50 bytes.

**Effort:** about two agent-days.

**EVALUATED (2026-12-09), the fold NOT made** - the brief's rule: where
folding costs more bytes than it saves, say so and leave it. The figures
(MEASURED spans off `build/rrnav.lst`):
- `nv_sdry` (the dry-tank roll: DRIFT, GAS CLOUD, DISTRESS) is 110 bytes
  and `nv_farea` (TANKER, PIRATE at the arrival) 376; their odds are the
  6-byte `nv_fdrift`. Both draw from the SIMULATION's stream (`nv_draw`),
  so the replays hold them; an encounter record rolls off its own stream
  (23.5.2), once a place. A record cannot take the draw over without
  moving `RR_SIMVER`, so a fold keeps every outcome's code and replaces
  only the 6-byte table: a `TRIG_DRY` trigger through `ne_entry`'s walk
  and five 16-byte records (80 bytes) for 6 - **about +130 to +170 bytes
  of NAV for no behaviour**.
- The zone interception (`nv_wrow`, 287 bytes, the spawn's place and
  pilot off `FS_seed`'s decision bits) is the same: its draws are the
  simulation's, its spawn code is the place a record's ship would use.
- **The ROUTE hail intercept is not built** in this round: it is new
  behaviour in a jump (a hail before the drop-out), which moves
  `RR_SIMVER` and the recordings with it. It stays E4's open story.

### Later (not in this plan)

- `STEP` and missions: `mission`, `mstep`, `ifplace`, `setplace`.
- A headroom row for more sets (open question 2).
- Authoring past the first 20 encounters.

## The final pass

After E4, run one `os88test.py soak -k ...` over the union of the rows
named above, then `test-full` once (CLAUDE.md, Testing). The MartyPC
measurements to report are:
- the run-start read on the 5150 machine;
- a chunk's decode;
- group 1's read count.

## Open questions, each with the default taken if unanswered

1. **The disk.** The owner's scale (about 200 encounters at 2.5 dialogs)
   is about 189 clusters of `REGULUS.ENC`. That does not fit regulus360's
   74 free clusters. 200 DIALOGS (77 clusters) is 3 over.
   **Default:** ship what fits on regulus360 (about 50 dialogs, then grow
   to the free space). Put the full pack on a second disk,
   `regulus2-360.img`, when the authored text passes the free space. The
   read already names a file, so a disk swap at NEW RUN is a prompt, not
   a code change.
2. **More RAM for the text.** THE RUN'S RAM holds 14-18 encounters. An
   explorer then repeats about 76-83% of its events in a run. A 24 KB row
   in the launch claim (69 KB headroom today) raises that to about 42
   encounters and about 57-63% repeats.
   **Default:** no row in E3. Decide once real sets exist and a field
   player says repeats grate.
3. **The names.** ENCOUNTER, INTERCEPT, EVENT. Alternatives: INCIDENT or
   HAIL for the umbrella, INTERDICTION for the en-route kind, LANDFALL or
   ARRIVAL for the arrival kind.
   **Default:** ENCOUNTER, INTERCEPT, EVENT.
4. **Odds at a gate arrived THROUGH.** These events fire on the lane's
   arrival, so a player can meet one with no choice of their own.
   **Default:** yes, at the gate odds (10%), as the brief says.
5. **Save mid-event forfeits.** The bit is set at the fire, so a save
   loses the live event.
   **Default:** yes, per the owner's "once resolved it can't be redone".
6. **`branch` without a stream draw.** It uses a hash of the place,
   which amends SPEC 20.5 and 20.9.
   **Default:** yes. A talk runs in a LOST segment, so a recorded draw
   buys nothing.
7. **The run's-RAM budget is the least adapter's (VGA/EGA 17,504)**, so
   every card loads the same sets. Lone Hercules could hold about twice
   as much.
   **Default:** the least, so a galaxy plays the same on every card.
8. **No ship at a station.** "Never ship + station" is read as the ITEM
   rule. A ship that comes OUT of a station, as today's interception
   does at a station's zone, stays allowed.
   **Default:** that reading.
9. **SPEC 13.2.2's "least" figure.** It says 18,608. The merged tree
   measures VGA/EGA at 17,504. SPEC 23.6.4 uses the measured figure.
   **Default:** correct 13.2.2 in E3, when its first user lands.

## The owner's decisions and notes, 2026-12-09 (after reading the contract)

- **Names**: ENCOUNTER / INTERCEPT / EVENT stand.
- **Memory for the text sets**: THE RUN'S RAM (the 18KB loan) AND the
  headroom, "whatever 'headroom' ends up being" - not the loan alone, which
  is what section 23's first figures budget. E3 sizes the sets' room from
  both.
- **How much fits is counted AFTER the systems are in**, not now. Still to
  come before that count: E1-E4, the mission system that ties encounters
  together (its core loop and a page for accepted missions), perks and
  benefits, Regulus (the endgame), and a small rework of the end-of-run
  screen. KESTREL and the other skirmish systems can go when Regulus
  arrives, so that part is expected to be size neutral.
- **Two ideas for fitting more text** (not decided, for E3 and after):
  another size pass (the owner's, in another session); and a **BASE text
  module of about 10KB, always loaded, that encounters link into** -
  shared lines and passages an encounter's own talk reuses rather than
  carrying its own copy.
- **Repeats** are accepted; no "seen" bits are stored for them.
- **The playbot** (tools/rrplay.py) has to learn the new systems before
  balancing: visiting places, mining, sites, events. Until then its
  numbers leave them out (it meets 2.5 events a run against an explorer's
  40).
- **Overlapping NAV/SCR segments** (the shared tables as NAV's tail and
  SCR's head, so both read one copy with no far call, each keeping its own
  64KB) is the alternative to merging the two modules; about 3KB by
  estimate. Held, with the merge and the RAM audit's C2, until the systems
  are finished.

## Base text: prototyped (2026-12-09)

The owner asked for a decision on the BASE text before authoring. The answer
is a prototype, measured in
[../reports/REGULUS-BASE-TEXT-2026-12-09.md](../../reports/REGULUS-BASE-TEXT-2026-12-09.md):
- a 33-encounter corpus in the owner's mix, plus six held out;
- a library of stock lines, choices and shared pages;
- `tools/rrproto_basetext.py`, which is not in `make`.

All names and numbers in it are PROPOSED.

**The recommendation:**
- Build the **preset dictionary**: a 4 KB base in THE RUN'S RAM, staged in
  front of a chunk in the topic window. It saves 21-29% of every encounter's
  packed bytes. It costs no resident RAM and no TLK code, about 75 bytes of
  spine and NAV, and about 16 ms a talk open.
- Ship the **library as a build-time expansion** riding on the base.
- Do **not** build phrase tokens or run-time shared nodes.

**An encounter at the owner's mix** is 271 bytes packed (229 lone, 353 in a
mission), or 200 with the base and library. So about 260 encounters fit
regulus360's free space today, and about 340 with the base.

**The wave that builds it** is E5 (below), ahead of authoring past the
first 20 encounters. The owner approved it (*"we can go for it"*).

### E5 - THE BASE (built 2026-12-09, REGULUS-SPEC 23.15)

**Story.** Nothing a player sees changes: the same talks open with the
same words and faces. Each encounter's text costs about 22% less disk, so
the regulus360 disk holds more encounters once they are written; the base
is paid for once, at about 32 encounters.

The report's checklist, as built:
- [x] SPEC first: 23.15 (the base set and `SF_BASE`, the generated base,
  its place in THE RUN'S RAM on every adapter, the window arithmetic and
  `CHUNK_MAX` 4,608, NEW RUN / CONTINUE / the door, kern_mega); 23.6.1,
  23.14.3, 23.14.4 and 23.14.6 AMENDED to point there.
- [x] The base GENERATED by `make` (`rrenc.base_build`: the library
  nearest, COVER over the store's talks; never the sets' words), 4,096
  bytes, 1,889 packed; the base set first in `REGULUS.ENC`.
- [x] Every chunk packed against it (`set_bytes(prefix=)`); a talk past
  4,608 bytes unpacked REFUSED; the selfcheck opens every shipped chunk
  through `guest_open` (the spine's open, `rr_unlzb` statement for
  statement) and red-arms an open without the base.
- [x] The library moved to `apps/regulus/art/encounters/library.txt` and
  expanded by the packer (`rrenc.expand`, c1): `{@KEY}`, `choice @KEY`,
  `use NODE KEY`; the rule's two limits WARNED. No phrase tokens (B), no
  run-time shared pages (C2).
- [x] **The decoder needed no change** - confirmed in `rrunpk.inc`: a
  match copies from `ES:DI - offset` and checks no lower bound.
- [x] Guest: the spine's read unpacks the base once a run (`rr_encrd`
  +30 bytes), the open stages it (`rr_sv_enctop` +36); NAV leaves its room
  (`ne_pool` +5, the directory's row +12). TLK, SCR, MODELS: 0. `RR_ABI`
  136 (135 went to the everything part, merged first); `RR_SIMVER` unchanged.
- [x] Rows: `regulus-enc-exact` (the base's place and bytes in THE RUN'S
  RAM; two new red arms), `regulus-event` (the window is the chunk byte
  for byte; SAVE and CONTINUE between the sun and the planet, the tender's
  talk after it; red arm ENCBASERED=1), `regulus-intercept-hail` (the
  window), new `t_regulus_basetext` (the prototype's corpus in the real
  packer: -22.3% natural, -23.9% held out).
- [x] MEASURED: SPEC 23.15.6 (bytes, RAM, disk, the 5150's times).
- [ ] Authoring past the first 20 encounters - the owner's or a writer's,
  to the library's rule (23.15.4).

## Wave E6: fifty standalone encounters, and what they stand on (2026-12-09)

The owner: *"start the non-mission encounters buildout... Encounters also
need to be able to scale themselves, and prep them for modifying rewards
slightly based on reputation with the faction (if it is a positive
interaction with the faction). Lets start by building out 50 different
standalone encounters."* Balance is NOT a goal: every amount is a
placeholder (docs/plans/completed/regulus-encounters/CATALOGUE.md).

**Part A - the machinery (SPEC 23.16, `RR_ABI` 137):**
- [x] SCALING: one rule, V x (4 + tier) / 4 (the missions' D5), at the fire
  in NAV (`ne_scale`), so `{0}` `{1}` and every `$0` `$1` see it; a good's
  and jump fuel's AMOUNT may be `$0` / `$1` (TLK's `st_tdx`).
- [x] REWARDS: `ER_SPAWN` bits 5-6 mark V0 / V1 a reward from the record's
  faction (else the holder); nudged by STANDING (+v x s / 64 when s > 0)
  through ONE read, `ne_rep` - **neutral (0) until the missions wave lands
  `RRRN_STAND`**.
- [x] SUBSPACE fuel ops: `iffuel`, `takefuel`, `givefuel` (23.8, 23.16.3).
- [x] THE HELD PLACE (23.4.3, exactly as designed; 23.16.5): +146 bytes of
  NAV; the coordinator's binding reading - no second guest slot, no prop
  ship and prop place together, R3D's object limit untouched.
- [ ] ~~`ROUTE`~~ - not built: it moves `RR_SIMVER` and every recording
  (23.16.4); `SHORT` covers the fifty.
- [ ] ~~`branch`~~ - the missions wave's; not landed.
- [ ] ~~hull damage / repair ops~~ - the hull is the simulation's (23.16.4).
- [x] Sets: `HAILS` `SF_CORE` (the pool's first seven E1-E2's in every
  galaxy); `RG.calm` zeroes EVERY record of the pool (23.16.6).

**Part B - the fifty (SPEC 23.17; the table: `regulus-encounters/CATALOGUE.md`,
generated by `rrenc.py catalogue`):**
- [x] Batch 1 - set 4 SKIES (10, factionless arrivals at suns, planets,
  nebulae, comets) and set 5 DEBRIS (7: two SHORT intercepts, wrecks,
  beacons, belts, gates).
- [x] Batch 2 - set 6 THE GUILD (MERIDIAN, 5), set 7 THE MINE (GORSE CO, 5:
  the TUSK swap), set 8 LOCAL 9 (SCALLYWAGS, 4: the PRIESTHOLE).
- [x] Batch 3 - set 9 TOLLS (THE FEDS, 4: the REPRIEVE), set 10 THE
  PROGRAMME (THE ORG, 4: an upgrade), set 11 THE HALL (THE KLANG, 4).
- [x] Fifty in the pool with E1-E2's seven; every faction and the
  factionless; every page of every talk on the card in both forms
  (`t_regulus_enc`, red arms: a set one short, a page too wide).
- [x] Seen on the glass: VGA, CGA and Hercules, ten records forced
  (`regulusenc.py --leg fifty`, the row `regulus-enc-fifty`; screenshots in
  `build/regulus-proto/enc50/`, not committed).
- [x] The set roll's FACTION read fixed in NAV (+2 bytes, 23.17.3): a
  node's byte 3 carries more than its holder; only THE HALL's faction set
  could load before.
- [x] `ne_rep` reading `RRRN_STAND` (the owner, 2026-12-10: *"Hook in
  standing."*): the run's byte for factions 1..6, 0 for none or a step's
  0FEh / 0FFh; +12 bytes of NAV, no ABI, SIMVER or GENVER move (23.16.2).
  `regulus-enc-exact` fires three galaxies with six different standings,
  red arms the old neutral body and the faction off by one.
- [ ] Balance - the owner's, against play.
- [ ] A formless place (a gate, most generated belts and wrecks) shows no
  backdrop while HELD: the map square is the only mark (23.16.5).
