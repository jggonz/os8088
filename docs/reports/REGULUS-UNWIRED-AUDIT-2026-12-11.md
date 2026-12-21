# Regulus Run: what ships that is not tied in (audit, 2026-12-11)

A dated MEASUREMENT of one tree (`df4cc46ea`, the space-combat-sim branch),
not a contract: SPEC and code stay the authority (docs/README.md). Host work
only: the tables in `tools/rrship.py`, `rrsim.py`, `rrnav.py`, `rrtalk.py`,
`rrfac.py`, `rrsite.py`, `rrgal.py`; the shipped talk sources under
`apps/regulus/art/` (talks, encounters, topics); the guest sources
`apps/regulus/*.asm|*.inc`; and the generated includes `build/rrgen/*.inc`
after `make regulus` at that commit.

The owner's question: *"Do a scan of our utility items, weapons, ships, etc.
Are we shipping more things that are not tied in?"* The trigger was
PRIESTHOLE. **Answer: yes, a few - and the worst are not utilities.** The
utility, weapon and upgrade catalogues are almost entirely wired; the gaps
are the four SHIP PARTS (two of which the content hands out and sells),
MASTHEAD (wired, but unobtainable while fifteen talk lines reward having
it), PRIESTHOLE, the planets' LAND offer, and the civilian-provocation byte.

Status words:

- **WIRED** - obtainable, and every effect field has a reader in the guest.
- **PARTIAL** - obtainable, and some of what its name/text promises has a
  reader, some has none.
- **UNWIRED** - obtainable, and what it is for has no guest reader at all
  (or no way to put it to use).
- **MODEL-ONLY** - read by a host model/selfcheck, not by the guest.
- **PARKED** - the player cannot obtain it today; fine for now.

## Summary table

| item | catalogue | how obtained | status | what is missing | where |
|---|---|---|---|---|---|
| **PLATING** | part (ARMOUR) | 5 talks: SCWRETIRE (chapel), EVSMITH (waypost, **sold**, 150 CR at tier 0), shaft x2, shipwright MG67LAUNCH (mission reward) | **UNWIRED** | No way to FIT a part: OUTFIT has no ARMOUR or DRIVE row at a station, and its form offers FIT rows only on mounts and utility slots. Sits in the hold, sells for ~330 CR | `rrship.py:556-563`, `slot_list` 3412, `fit_cands` 4497; `rrstn.asm:3144` (`cmp [st_fcode], SL_UT2 / ja .x`); `rrstnc.inc:1593` `st_fit1` writes RRSH_PARTS for mounts only |
| **QUICK DRV** | part (DRIVE) | rewards.txt MG34DESK (mission reward, "TAKE A NEW DRIVE") | **UNWIRED** | as PLATING | `encounters/rewards.txt:159` |
| PLANT MK2, SHIELD MK2 | part | nothing (no shop sells parts, no talk, no drop) | PARKED | derive reads them (`rrderive.inc:140-165`); nothing can install one | `rrship.py:557,561` |
| **PRIESTHOLE** | utility, UF_LOOT | local9.txt SCWPRIEST (**sold**, 140 CR at tier 0, set LOCAL9) | **PARTIAL** | Its one effect is a `+96 fitted PRIESTHOLE` mod on ONE roll (MG12CUST, the customs scan in Local 9's bootleg mission). `util_terms`' `priesthole` flag is read by nothing - not the guest, not rrsim, not rrnav. No scan system, no hidden cell | `rrship.py:314, 1285-1286`; `encounters/local9.txt:131, 258-261` |
| **MASTHEAD** | utility, UF_LATER | **nothing** (never sold, no talk `give`, no perk, no drop) | PARKED, but **content-referenced** | Its effect IS wired (`rrgmap.inc:1683-1706`, scan reach +1). But 15 shipped talk lines reward it: 14 `[+N fitted MASTHEAD]` roll mods and one choice gated on it (finds.txt "SEND THE MASTHEAD LOG", always greyed NOT FITTED) | `rrship.py:326`; encounters bazaar, debris x2, finds x2, lanes, ledger, mine x3, shaft x2, strata, wayside x2 |
| LAND (planet interaction) | POI interaction | about half of generated planets (`rrgal.py:548`: `IA_SCAN if r >= 80 or chance(128) else IA_LAND`) | **UNWIRED** | `ENTER:LAND <NAME>` is offered; Enter opens mode DOCK's placeholder, "LANDING NOT YET AVAILABLE" | `rrnav.py:2474`; `rrnavp3.inc:192-198`; SPEC 23.13.5 |
| civilian provocation (`RRRN_CIVF`) | faction consequence | shooting a CIVIL ship (22.15.4) | **UNWIRED** (state) | written by `rrsite.inc:777-788`, read by nothing; SPEC 22.15.4 says the natural reader `ifcivf F` is not built. Shooting civilians has no lasting consequence | `rrabi.inc:2524` |
| MANTLE | utility | shop t0; kill drop (ENEMY_UTIL); perk MANTLE; TALIA's kit | WIRED | - | FLT `FUK_MANTLE` (`rrflt.asm:1341,3990,4108,7155`) |
| PORTCULLIS | utility | shop t2+ | WIRED | - | `FUK_PORTCULLIS` FLT 1359/3994/4045/7166, NAV 1964 |
| GLEANER | utility | shop t0; MAGPIE stock | WIRED | - | `rrpod.inc:413` `nv_sbonus` (`RL_GLEANER`) |
| PANNIER | utility | shop t0; perk WIDE HOLD | WIRED | - | hold mask (STN, SCR, HUD) |
| WARHORN, HUSH | utility | shop t0 | WIRED | - | `rrnav.asm:303-321` `nv_tanks` odds byte |
| HAUBERK | utility | shop t0; perk IRON HULL; talks (crossings, shaft) | WIRED | - | `rrderive.inc` `RD_UHAUBERK` |
| GOVERNOR | utility, UF_LOOT | talks: checkpoint, guild (sold), programme (mission) | WIRED | - | `rrflt.asm:2307` power route table `fl_rqg` |
| COURSER | utility | shop t0; KITE, LANTERN stock; lounge (sold) | WIRED | - | `FUK_COURSER` FLT 3875/7190 |
| FETCH | utility | shop t0; LANTERN stock; rewards (goodwill) | WIRED | - | `FUK_FETCH` FLT 3253/3482 |
| QUIVER | utility | shop t0; perk FLARE RACK; BRAKA's kit; hall, union talks | WIRED | - | `rrderive.inc` `RD_UQUIVER` |
| THISTLE | utility, UF_LARGE | shop t0 (large hulls); PILGRIM, ATLAS stock | WIRED | - | `FUK_THISTLE`, `FUT_T*` FLT |
| TUSK | utility, UF_LOOT | talks: hall (mission reward), mine GORTUSK (sold/swap) | WIRED | - | `FUK_TUSK` FLT 2146, `FUT_RAM` |
| SQUIRE | utility | shop t0; perk STEADY BEAM | WIRED | - | `rrderive.inc` `RD_USQUIRE` |
| REPRIEVE | utility, UF_ONCE/UF_LOOT | talks: debris, tolls (sold) | WIRED | - | `FUK_REPRIEVE` FLT 2424/7208; `rd_reprieve` |
| FLINT, SAKER, LURCHER, FOWLER, SERPENTINE | weapon | shop t0; class stock; drops | WIRED | - | FLT by kind/fx |
| LONGSHANKS, THRESHER | weapon | shop t1+; THRESHER also drops | WIRED | - | |
| VIGIL, WARDEN, CRESSET, ARBALEST | weapon | shop t2+; VIGIL/WARDEN drop; WARDEN ATLAS stock | WIRED | (WARDEN's `area` 20 is unread by design: ARC aims itself; the row says so) | `rrship.py:144-148` |
| STARLING | weapon | shop t3+; drops | WIRED | - | `FWK_MFX_PAIR` |
| ROOK, PALL | weapon, WF_LOOT | kill drops (enemy fits at their tiers) | WIRED | - | `FWK_MFX_EMP` etc. |
| SCEPTRE | weapon, WF_LOOT | kill drop, tier >= 5, 1 in 32 | WIRED | - | `rrpod.inc:794-818` |
| CORONA | weapon, WF_RARE | nothing (no content `give CORONA`, no fit, never sold) | PARKED | NOVA is wired in FLT (`FWK_FX_NOVA`) | `rrship.py:166` |
| LODESTONE | weapon, WF_RARE | nothing | PARKED (+ partial) | TRUE is wired (`rrflt.asm:3282`); its "round back each jump" rule has no reader anywhere (SPEC 12.7.11: "NAV's and A6's (given with the chain)") | `rrship.py:173` |
| weapon upgrades (12 stats) | upgrade | OUTFIT, any station with the service | WIRED | - | `rrderive.inc:443` table; MAGAZINE `rrstn.asm:2609,4295` |
| SHIELD_CAPACITY/REGULATOR, PLANT_OUTPUT/STORE | ship upgrade | OUTFIT; talk `upgrade` (finds, lounge, hall, programme, shipwright, sagas) | WIRED | - | `rrderive.inc:169-224` |
| class unlocks, JUMP TANK I-IV, PERK SLOT 2/3, STARTER PURSE | CROWN store | NEW RUN pages | WIRED | - | `rrshl.asm:2475-2580`; `RR_JTANK` `rrnav.asm:283`, `rrabi.inc:2911` |
| perks IRON HULL, FLARE RACK, STEADY BEAM, MANTLE, WIDE HOLD, NEST EGG | perk | CROWN store, picked per run | WIRED | - | `sh_nperk` `rrshl.asm:2475` |
| pilot cards VANCE..ISKRA (kits) | pilot | met via `unlock` (2 talks each) | WIRED | ISKRA's kit is OP_NONE (deliberate) | `rrship.py:897-909` |
| 8 player classes' traits (sensor, salvage, slip, large, dmg_bonus) | ship | CROWN unlock | WIRED | - | `nv_gsens`, `rl_csalv`, `NV_OSLIP` (`rrnav.asm:325`), UF_LARGE |
| 16 enemy rows | ship | LADDER (every row appears) | WIRED | - | `rrnav.py:948-977` |
| 6 civil rows | ship | CIVIL_SHIPS (TRAFFIC/CONTACT sites) | WIRED | `CIVIL_TRAFFIC` table is selfcheck-only (comment still says "reserved, NOT built") | `rrnav.py:981-1003` |
| ITF_CONTRA | item flag | no item carries it | PARKED | no carrier, no reader (BOOTLEG is a plain good) | `rrship.py:575` |
| reserved talk ops `setplace`, `note`, `repair`, `spawn`, cond `ifplace` | talk | none in shipped content | PARKED (clean) | `rrtalk.py --check` passes; drafts use none | `rrtalk.py:180,207-214` |
| 11 generated site kinds + MISSION | site | generated / talks / missions | WIRED | - | `rrsite.py:35-55` |
| `rrfac.relation` | faction | - | PARTIAL / MODEL-ONLY | read only to pick each faction's RIVAL (`rrmsn.py:655`, emitted into `rrmsngen.inc`); `rep` does not propagate through it. Comment "nothing reads them yet" is stale | `rrfac.py:79-93` |

**Counts** (one row per catalogue entry; 17 utilities, 18 weapons, 4
parts, 16 upgrade stats, 13 store entries, 6 perks, 6 pilots, 8 classes,
22 enemy/civil rows, 12 site kinds, the flags and ops):

| status | entries |
|---|---|
| WIRED | 15 utilities, 16 weapons, 16 upgrade stats, 13 CROWN-store entries, 6 perks, 6 pilots, 8 classes, 22 enemy/civil rows, 12 site kinds |
| PARTIAL | 1 utility (PRIESTHOLE); `rrfac.relation` (internal) |
| UNWIRED, player can get it | 2 parts (PLATING, QUICK DRV); the LAND interaction; the provocation byte |
| PARKED (unobtainable) | 1 utility (MASTHEAD - but content leans on it), 2 weapons (CORONA, LODESTONE), 2 parts (PLANT MK2, SHIELD MK2), ITF_CONTRA, 5 reserved talk ops/conds |
| MODEL-ONLY | `CIVIL_TRAFFIC` (selfcheck); `relation` beyond the rival pick |

## The priority list: things the player can get today that do not work

### 1. PLATING and QUICK DRV - parts with no way to fit them (UNWIRED)

The PARTS table (`rrship.py:556`) has four parts and the derivation reads
all four on both sides (`rrship.fitted`; `rrderive.inc:140-165` adds plant,
armour, shield_max, sets drive). But nothing can put one into a part slot:

- OUTFIT's slot list at a station is GUN, ALT, the utility slots, SHIELD,
  PLANT (`slot_list(v, station=True)`, `rrship.py:3412`) - no DRIVE or
  ARMOUR row at all;
- its form offers FIT rows only on a mount or a utility slot
  (`fit_cands`, `rrship.py:4497`; the guest `st_frows`,
  `rrstn.asm:3144`: `cmp byte [st_fcode], SL_UT2 / ja .x`); SHIELD and
  PLANT take upgrades, not fits;
- `st_fit1` (`rrstnc.inc:1593`) writes `RRSH_PARTS` only for a mount;
- a talk's `give ... fit` (INSTALL) accepts weapons and utilities only
  (`rrtalk.FIT_THINGS`), and SPEC 20.13.1 says so: "A PART has no slot
  OUTFIT fits it into from the hold".

SPEC 19.3 parks part swapping for "Phase 4b". Yet the shipped encounters
hand out PLATING five times (SCWRETIRE, EVSMITH, shaft x2, shipwright's
MG67LAUNCH mission reward) and QUICK DRV once (rewards' MG34DESK, "THE
RECALLED DRIVES ... YOUR REPLACEMENT IS ON US"). EVSMITH **sells** it ("HULL
PLATE, HAMMERED TRUE, {0} CR", 150 CR at tier 0). All the player can do
with one is sell it; a station pays `sell_price` 75% of 450, about 330 CR,
so EVSMITH is in fact a 180 CR profit, not armour. The detail panel calls it
"SHIP PART" and nothing tells the player it cannot be fitted.

**Fix options.** (a) *Wire it*: OUTFIT rows for DRIVE and ARMOUR at a
station, FIT rows for a part whose `slot` matches on all four part slots
(SHIELD/PLANT keep their UPGRADE rows above them), and a part branch in
`st_fit1` that writes `RRSH_PARTS[slot]` and puts the old part in a cell
(an upgraded part as an armoury instance, `ARM_PART`, already exists).
Rough cost: 150-250 bytes in STN (`rrstn.asm`/`rrstnc.inc`, a loaded
module, not resident), plus the selfcheck rows; the derivation already
reads parts, so FLT and SHL cost nothing. (b) *Rework content*: make the
six grants HAUBERK (the "good plate" already is one in shaft.txt) or
credits - 0 guest bytes, a talk edit and an `rrenc` repack. (c) at the
least, EVSMITH should not sell an item that cannot be used.

### 2. PRIESTHOLE (PARTIAL; being designed into the contraband work)

Obtainable only from SCWPRIEST (Local 9's set, 140 CR at tier 0). Its
description is "A HIDDEN COMPARTMENT" (`UTIL_DESC`, `rrship.py:5102`); the
seller says "A HIDDEN CELL THE CUSTOMS SCANNERS SLIDE RIGHT PAST" and "WE
NEVER SAW YOUR HOLD". In fact:

- `util_terms` sets `t['priesthole'] = True` (`rrship.py:1285`); a grep of
  `tools/` finds no reader of that key, and no guest file and no generated
  include names PRIESTHOLE except `rrarms.inc`'s id equate;
- it adds no hold cell (only PANNIER touches `hold_mask`);
- there is no scan or contraband system (`ITF_CONTRA` is carried by no item);
- its ONE real effect is a talk mod: `roll 120 [+96 fitted PRIESTHOLE] ->
  CLEAR` in MG12CUST (`local9.txt:131`), the customs scan of Local 9's own
  bootleg-run mission. The generic `fitted` condition reads the slot id, so
  that one roll works.

**Fix.** It belongs to the contraband work in hand (a scan that reads
`ITF_CONTRA`/BOOTLEG and a priesthole that hides N cells from it). Until
then: either withdraw SCWPRIEST from the set, or reword its text and the
UTIL_DESC to what it does ("CUSTOMS SCANS GO EASIER", one encounter).
Wiring as designed is a contraband-scan feature, not a utility fix; the
utility's own share is small (a `fitted`-style test where the scan
decides, tens of bytes in NAV or the talk interpreter).

### 3. MASTHEAD - wired, unobtainable, and the content assumes it

MASTHEAD's sensor IS read (`rrgmap.inc:1683-1706`: the galaxy map's scan
reach, jam-aware). It is `UF_LATER`, so no station sells it
(`shop_utils`; the guest `rrstnc.inc:1148` tests `RRUF_LOOT |
RRUF_LATER`), no talk gives it, no perk or kit fits it, no enemy carries
it. So it is unreachable - yet 15 shipped talk lines in nine encounter sets
reward a fitted MASTHEAD (14 roll modifiers worth +16 to +60, and finds.txt's
"SEND THE MASTHEAD LOG" choice, which always greys "NOT FITTED" while the
text offers "{1} IF A MASTHEAD"). That content can never fire.

**Fix.** Drop `UF_LATER` from MASTHEAD (SPEC 12.7.12 already says "only its
sale is withheld" and the effect works). Guest code cost: 0 bytes - a
table byte; but every station's utility draw (`_pick2` over
`shop_utils(tier)`) moves, so the stations' stocks, the recordings and the
selfcheck digests move with it (a `RR_SIMVER` bump, as GLEANER's lift was).
Alternative at no simulation cost: a talk `give MASTHEAD 1` somewhere (a
mission reward), as GOVERNOR/TUSK/REPRIEVE already come.

### 4. LAND on planets (UNWIRED, player-visible)

`rrgal.py:548` gives about half the generated planets `IA_LAND`; the
cockpit offers `ENTER:LAND <NAME>`, and Enter opens mode DOCK's placeholder
screen with "LANDING NOT YET AVAILABLE" (`rrnavp3.inc:192-198`,
`nv_iatext` in `rrnav.inc`). SPEC 23.13.5 records the placeholder as left
standing. **Fix:** until landing exists, generate those planets `IA_SCAN`
(moves the galaxy bytes: a `GENVER` bump) or suppress the LAND offer in
the predicate (a few bytes in NAV) - an offered verb that always refuses
reads as a bug.

### 5. Provoking civilians has no consequence (UNWIRED state)

FLT raises `FSF_PROV` when the player hits a CIVIL ship; `si_tick`
(`rrsite.inc:777-788`) records the faction in `RRRN_CIVF`. Nothing reads
it: no standing change, no talk condition (SPEC 22.15.4: `ifcivf F` "is
not built"). The ship's immediate reaction (flee or FIGHT BACK) is wired;
the lasting fact is not. **Fix:** an `ifcivf` condition in the talk
interpreter (about 30 bytes, `rrtalk.inc` and `rrtalk.OPS`) and content
that uses it, or a `rep` hit applied where the byte is written.

## Parked (unobtainable; fine for now)

- **CORONA**, **LODESTONE** (WF_RARE, "a mission chain's reward"): no chain
  gives them. NOVA and TRUE are wired in FLT; LODESTONE's "round back each
  jump" rule is not built anywhere.
- **PLANT MK2**, **SHIELD MK2**: no source; and see item 1 - even with a
  source they could not be fitted.
- **MASTHEAD**: see item 3 - parked in sale only; its content is live.
- **ITF_CONTRA**: no item carries the flag; no reader.
- **Reserved talk ops** `setplace`, `note`, `repair`, `spawn` and the
  condition `ifplace`: no shipped talk, encounter or draft uses them
  (`python3 tools/rrtalk.py --check` exits 0).
- **`CIVIL_TRAFFIC`** (`rrnav.py:981`): a host table only the selfcheck
  reads; `CIVIL_SHIPS` superseded it. Its comment ("reserved, NOT built")
  is stale.

## Misleading text

- **PRIESTHOLE** - UTIL_DESC "A HIDDEN COMPARTMENT"; SCWPRIEST "A HIDDEN
  CELL THE CUSTOMS SCANNERS SLIDE RIGHT PAST", "WE NEVER SAW YOUR HOLD". No
  cell, no scanner; one roll in one mission.
- **PLATING / QUICK DRV** grants and EVSMITH's sale ("HULL PLATE, HAMMERED
  TRUE"; "A PLATE FROM HER OWN RACK"; "TAKE A NEW DRIVE ... YOUR
  REPLACEMENT") - none can ever be fitted.
- **finds.txt** "I PAY {0} FOR YOUR SENSOR LOGS, {1} IF A MASTHEAD" and the
  choice "SEND THE MASTHEAD LOG" - unreachable while MASTHEAD is unsold.
- **ships.txt CLASS 3 (MASTIFF)**: "HEAVY BOLTS, FOUR MISSILES" - its stock
  LURCHER rack is 3 (`rrship.py:402`), the same as CORSAIR's "THREE".
- **ships.txt CLASS 6 (LANTERN)**: "ITS SENSORS WILL READ A LANE'S DANGER
  BEFORE THE JUMP" - its `sensor` is one more lane of galaxy-map scan reach
  (the map's scanned line shows a node's DANGER); there is no lane danger
  readout before a jump. Loose rather than false; the CLASS entries are the
  only SHIPS-topic entries the guest shows.
- **ships.txt STORE 0 / PILOT 1 / PERKS 0** ("NOTHING FOR SALE YET", "NO
  PILOT YET", "NO PERK SLOTS"): stale, and as far as the guest shows,
  unread - `sh_nrprep` is called only with `SHN_SHIP + 1`
  (`rrshlnr.inc:1875`); `SHN_PILOT` is defined and unused. Dead bytes in
  the topic part rather than a lie on screen.
- **rrnav IA_TEXT** "DOCKING NOT YET AVAILABLE", "SALVAGE NOT YET
  AVAILABLE", "GATE TRANSIT NOT YET OPEN": docking, salvage and run gates
  are built and take their own paths before the placeholder; only LAND's
  string is known to reach the glass. Not traced further.
- **rrguidebook.py:674** "LATER: not sold, inert when fitted" - stale
  (MASTHEAD's sensor works when fitted; `rrship.py:5085` retired the INERT
  word for the same reason).
- **SPEC 19.3** "Six starter parts are in the table" - there are four.
- Comments: `rrship.utils_fitted` "their EFFECTS are a later wave",
  `rrfac.py:79` "nothing reads them yet" - stale.

An aside the audit tripped over (not "unwired", but worth a look in the
balance pass): two encounter sales are buy-low/sell-high at tier 0 -
EVSMITH's PLATING (150 CR, sells ~330) and SCWPRIEST's PRIESTHOLE (140 CR;
a station pays ~500 at the station sampled).

## Method and its limits

- For every catalogue entry: obtainability from `shop_weapons` /
  `shop_utils` over tiers 0-7 (and the guest's matching filter,
  `rrstnc.inc:1148`), `enemy_fit` / `enemy_util_id` / `kill_drop` (drops),
  class stock fits, the CROWN catalogue and pilot kits, and a grep of every
  shipped talk source (`art/talks`, `art/encounters`, `art/topics`) for
  `give`, `upgrade`, `unlock`, `fitted`, `room`; `rrenc.py catalogue`
  confirmed the encounter talks named above are packed.
- For effects: each effect field or tick kind traced to its generated
  equate (`build/rrgen/rrsim.inc` `FUK_*`/`FUT_*`, `rrnav.inc` `NV_U*`,
  `rrloadt.inc` `RL_*`, `rrdtab.inc` `RD_*`, `rrarms.inc`) and then to a
  guest reader by grep across `apps/regulus/*.asm` and `*.inc`. Each "no
  reader" claim above is a grep of both the guest sources and the generated
  includes, plus `tools/` for the host models.
- Not traced: whether each wired effect's NUMBERS match the host model in
  every case (the existing selfchecks and `t_regulus_*` rows own that);
  enemy AI profiles and tier tables beyond "every row is reachable";
  station kinds' market roles (`STN_GOODS2`, the yard) beyond the stock
  filter; the internal SCENE/STATE records SPEC marks "nothing reads it"
  (RRSA, `run_loot`, `run_hooks`) - not player-facing; and whether the
  other IA_TEXT placeholder strings can ever be reached. Nothing was run in
  an emulator.
