# REGULUS RUN - ENCOUNTERS: the INTERCEPT, the EVENT and the text sets

**Status (2026-12-09): CONTRACT ONLY.** Two pieces are written:
- REGULUS-SPEC 23, the contract;
- `tools/rrenc.py`, its normative host model, checked by
  `t_regulus_enc` (`soak`).

No guest code exists yet. The counts behind the numbers below are in
[../reports/REGULUS-ENCOUNTER-COUNTS-2026-12-09.md](../reports/REGULUS-ENCOUNTER-COUNTS-2026-12-09.md).
Where this plan and REGULUS-SPEC differ, the SPEC is the contract, cited
below as `SPEC n`. None of the stories below is ticked.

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

**Built in E1:**
- The record (SPEC 23.3), with ONE record hard-wired in NAV's image as a
  CORE record. There is no pack yet.
- The roll (23.5.2) and the pick (23.5.3).
- The EVENT TABLE at entry (23.5.4), in THE RUN'S RAM.
- The fire and the VMAP bit (23.5.5).
- NAV's 4 live bytes (23.9).
- The HELD place (23.4.3): `nv_lmdl` answers none, the form or the
  square is drawn, and the guest slot holds the ship.
- `RRTS_ENC` in the talk block (23.7). E1 keeps its one talk in the
  topic STORE, as a talk with a speaker of its own. The chunk path
  arrives in E3.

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

**Effort:** about two agent-days.

### E2 - one non-combat HAIL intercept (`SHORT`)

**Story.** A jump to a place with a `SHORT` record waiting ends `stand`
short of it, with the place pinned in the distance (11.7.2). A CIVIL ship
hails. Talk it out, or J on: the jump resumes. Either way the place is
resolved.

An abort before the stand-off point resolves nothing.

**Built in E2:**
- the stand-off drop-out (`JT_DROP` at the stand point, `nv_dpin`);
- `C:HAIL` with `AI_HOLD`;
- the op `spawn` (33h), with `RRSL_ENC` (SCENE's link 60 -> 62);
- the op `note` (2Eh).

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
