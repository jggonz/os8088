# The Regulus Run playbot (`tools/rrplay.py`)

A TESTING TOOL, never shipped: it plays whole runs of Regulus Run on the
host - NEW RUN at home, the systems and lanes, the boards and the markets,
REGULUS and its END MISSION, death or stranding - with a pluggable POLICY in
the pilot's seat, and reports what the runs needed and where they ended.
Since 2026-12-13 it plays CAMPAIGNS: several runs in sequence on one pilot,
the CROWNS each run earns spent in the store before the next, so the
progression the balance pass tunes is what it measures.

The owner's brief: *"It needs to know and be able to exercise every system
in the game. It does not need to be 'perfect' - aka, completionist - we are
going to tune for a 'fun' playthrough not a 'min-maxed' playthrough. ... it
is fully intended that your first one or two Wren playthroughs don't finish
- that there are enough mistakes in fuel to kill the run, or you can legit
die to a combat."* So the shipped policies are PLAUSIBLE PLAYERS: they read
only what a screen shows, take some missions and trade on what they have
seen, and make mistakes at a rate.

It plays over the game's own host reference models (docs/REGULUS-SPEC.md;
each held equal to the guest by its `t_regulus_*` row), never a copy of
them. `tests/unit/t_regulus_play.py` is its row (soak).

## Running it

```
python3 tools/rrplay.py run --seed 0x2A17 --cls WREN --policy competent    # one run, its trace
python3 tools/rrplay.py campaign -n 20 --cls WREN --policy 'novice competent' --runs 3 -j 4
                                        # 20 pilots x 3 runs each, META carried: the balance view
python3 tools/rrplay.py batch -n 100 --cls ALL --policy 'beeline careful' -j 4 \
        --json runs.json --csv runs.csv                                 # one run a galaxy
python3 tools/rrplay.py batch -n 100 --cls WREN --sweep fuel_odds=0.6,0.8,1.0,1.2 -j 4
python3 tools/rrplay.py campaign ... --knob price_j=60 --knob jhome=3   # a question as a command line
python3 tools/rrplay.py batch ... --pilot average                        # other fight hands
python3 tools/rrplay.py batch ... --policy 'competent:mistakes=0.1,reach=1,max_msn=1'
python3 tools/rrplay.py batch ... --policy competent,careful             # specs split on spaces,
                                        # ';', '|' or commas (a comma token with '=' and no ':'
                                        # is the spec before it's keyword)
python3 tools/rrplay.py batch ... --omniscient                           # the upper bound
python3 tools/rrplay.py batch ... --exact-fights                         # every fight on the tick
python3 tools/rrplay.py batch ... --no-missions                          # the pool off (the old game)
python3 tools/rrplay.py reach -n 200 --cls ALL                           # the perfect-play fuel bound
python3 tools/rrplay.py knobs                                            # what a sweep can turn
python3 tools/rrplay.py --selfcheck
```

Galaxies are `--first .. --first+n-1`; in a campaign that is run 1's galaxy,
and each later run a new one (`campaign_seed`: NEW RUN rolls a galaxy).
Every run is deterministic from (galaxy, class, policy spec, pilot, knobs,
the META it starts with); `-j N` gives the same results as `-j 1` (the row
holds it). `--csv F` writes one row a run and `F-cols.csv` one row an
ARRIVAL (column, tier, credits, both tanks, hull, ammo, flares) - the
resource-over-depth curves for charts; `--json` every run's whole summary
(the mission story `mlog`, the trades, the perks flown, what the store sold
before it).

The first run on a tree builds REGULUS.ENC's pack (`rrenc.ship_pack`, ~3 s)
into `build/rrplay/enc-<fingerprint>.bin`; the encounter texts and the
builders are fingerprinted, so a content change rebuilds it.

## What is exact and what is modelled

The state of record is a real RUN block (`Run.blk`, rrship/rrgal's own
layout): the stations' records, the boards' taken rows, the trade records,
the market stamps, the sites' table and WHERE YOU HAVE BEEN live there, and
`sync()` writes the ship, hold, credits and counters in before any model
that reads a block is called.

| system | part | how | source |
|---|---|---|---|
| galaxy | the galaxy, every system, its stations, zones and encounter tables | EXACT | `rrgal.galaxy`, `generate`, `node_context`, `system_bytes`, `parse_record` |
| start | NEW RUN: credits, cargo, the ship record, the END MISSION given, the perks' start (utilities, credits, jump fuel, standing), the run's tank level | EXACT | `rrship.new_run`, `run_start_terms`, `end_given` |
| meta | the CROWNS award at a run's end (systems, lanes, kills, REGULUS, the EFFECTS bonus and KEEPSAKE, MEMORIAL FUND) | EXACT | `rrgal.meta_award`, `award_pcts`, `efx_bonus` on the run's block |
| meta | the store between runs (PERKS and UPGRADES, prerequisites, prices) | EXACT rules, the POLICY's choices | `rrship.cat_buy`, `cat_owned`, `meta_pslots`; `Policy.meta_shop`, `meta_picks` |
| meta | META after a run (pts, runs, deaths/wins, tutorial seen) | MODELLED (rrship.run_end's counting, written here; the slot file is not built) | `meta_after` |
| stations | services, prices, the standing-moved price level, fuel stock left | EXACT | `rrship.sys_station` (with the run's STANDING), `with_sold`, `station_jamt` |
| stations | REFUEL, REPAIR, REARM, SELL, BUY, INSTALL, OUTFIT's FIT and UPGRADE rows (weapon grades, DRIVE TURN/SPEED, shield; the minimum step), WILL NOT FIT | EXACT rules | `refuel_lim`, `fsold_add`, `repair`, `_buy`/`rearm_list`, `sell`, `market_entry`/`market_take`, `thing_install`, `outfit_rows`/`outfit_entry`/`outfit_take` |
| stations | the first hail | EXACT ways (`talk_ways`); WHICH of three hails APPROXIMATE (the seed mod 3) | `rrtalk.greyed`/`act` |
| stations | BARRED (standing at REP_BAR) refuses docking | EXACT | `rrmsn.dock_ok` |
| trade | a station's goods by ROLE (MADE HERE, MADE NEARBY, TRADED, WANTED, NEEDED), stock left, need, asks and bids, HAGGLER | EXACT | `rrship.here_market` via `with_trade` on the run's block, the stamps NAV writes at an arrival (`market_key`, `market_kinds`, `market_near`, `market_plan`, `back_pend`) |
| trade | a deal (the stock taken, the need spent, unit-by-unit bids) | EXACT | `here_sale` (in `sell`), `here_deal` |
| trade | a settled planet's SURFACE MARKET | EXACT | `here_surface`, `surface_sale`, `surface_deal` |
| trade | CONTRABAND: the docking scan (SMUGGLER halves it), the seizure and fine, standing; the BACK ROOM's deal / flush / sting, lying low | EXACT rules (`backroom_sale` called directly, not through the back room's talk) | `dock_scanned`, `scan_apply`, `back_room`, `ifback`, `br_capleft`, `backroom_sale`, `lie_low` |
| trade | what the player KNOWS of prices | MODELLED | the bids of markets it has docked at, within two lanes (`Run.seen_bids`); INTEL's MAKES/NEEDS/WANTS page is not read yet |
| missions | the run's POOL (the run-start roll over the shipped pack) | EXACT | `rrenc.ram_load`, `ship_pack`, `RUN_BUDGET`, the pilots known |
| missions | a station's BOARD (rolled once a run, a taken row gone), an offer's destination, pay (CONTRACTOR), lanes | EXACT | `rrmsn.Run.board`, `offer`, `pay`, `board_take` |
| missions | TAKING an offer: its own offer talk walked | EXACT ways (`canmsn`, `mission`, `givecargo` ... rrtalk's ops on rrmsn's model) | `talk_ways` over `enc_nodes` (the set's chunk as `rrenc.chunk_talks`/`chunk_ids` pack it) |
| missions | a STEP firing at its place (ARRIVE, SHORT, DOCK) and its talk | EXACT talk; WHERE: a step on HERE resolved by `rrmsn.here_poi`, a FIXED step its model; a SHORT fires on ARRIVAL at its place, not short of it (MODELLED); a MISSION SITE flown to at its ANCHOR (`rrsite.anchor_of`; the bot's record carries no site POI - MODELLED) | `rrmsn.Run.talk_end`, `ship_gone`, `advance` |
| missions | a step's ship (HUNT, a taunt's `fight`, the END MISSION's KILL steps re-placed until won) | fight EXACT on the tick; the ship's faction (RIVAL, GIVER) by `rival_of`, its hull the step's row or the ladder's pick (APPROXIMATE seed) | `rrmsn.rival_of`, `rrnav.pick_enemy` |
| missions | lanes: IN-SYSTEM fails on a departure, a counted mission LAPSES, ABANDON (CONTRACTOR's standing) | EXACT | `rrmsn.Run.depart`, `arrive`, `abandon` |
| missions | STANDING by faction (talk `rep` ops, scans) and its price level | EXACT | `rrmsn.rep`, `price_level` |
| endgame | REGULUS: the END MISSION's steps (the approach's fights, the star) - the WIN is slot 6 DONE (25.8) | EXACT rule, the flight to each place as above | `rrmsn` slot 6 |
| encounters | THE ARRIVAL EVENT at every POI flown to (once a place: WHERE YOU HAVE BEEN) | EXACT roll and pick; the talk EXACT; a SHORT record fires at the place (MODELLED) | `rrenc.poi_entry`, `fire_values`, `fire_spawn` (a bad standing turns a HOLD hostile) |
| sites | ENTRY (loud sites known, known ones appended), FOUND at an anchor, ARRIVE (visited; a FIGHT's ship), a talk site's talk (FUEL CACHE, STASH, DEPOT, CONTACT, DISTRESS, CIVILIAN) and TF_TAKEN spending it, a take site's content | EXACT | `rrgal.site_enter`, `rrsite.found`, `arrive`, `take_spent`, `rrship.work_take` |
| fuel | a subspace jump's cost, its spend along the ease | EXACT | `stop_point`, `sub_cost` |
| fuel | a jump past the sub tank STARTS and DROPS OUT (17.8.2): the roll (drift, gas, distress), the beacon (tanker at tanker_x the price, or the pirate and its fuel) | EXACT odds; the tanker's sale MODELLED (sub fuel as far as the bank goes); the dry point found on the jump's own ease | `rrnav.fuel_roll`, `tanker_odds`, `rrship.FUEL` |
| fuel | a lane's jump fuel (by depth), the gate's refusal | EXACT | `rrgal.cost_ab`, `cmin` |
| fuel | STRANDED: the tank under the least lane out, every POI been at, no station with units the bank pays for | EXACT | `rrship.strand_facts`, `rrnav.stranded` |
| fuel | skimming a gas giant | EXACT | `rrship.skim_take` on the run's block |
| fuel | FUEL ATLAS's truer scan odds; RESERVE CAN (II); JUMP TANK I-III | EXACT | `rrgal.scan_values(atlas=)`, `run_start_terms`, `jtank_of` |
| fuel | fuel events from encounters and sites (a beacon's or a comet's talk giving fuel, a FUEL CACHE) | EXACT (their talks) | as encounters / sites |
| interdiction | decision points, zone dangers, the row, the place | EXACT ODDS; the generator's SEED is the bot's own stream, not the guest's | `rrnav.Jump`/`jump_step`, `zone_of` |
| interdiction | who intercepts: faction, ladder hull, pilot, parley; a CIVIL ship flown past | EXACT given the seed | `row_faction`, `pick_enemy`, `pilot_for`, `parley`, `DEMAND` |
| combat | a fight (`--exact-fights`) | EXACT tick, scripted hands: EVASION, TIER_SKILL, the tier's minimum step, JINK's PSP_JINK - all inside `rrsim.tick` | `rrsim.tick`, the derived ship, the enemy's spawn record |
| combat | a fight (default) | a SAMPLE of a fitted table (16 exact fights a key) | `FightModel` |
| combat | FLEEING an interception | the tick EXACT; the hands MODELLED: the same stick turned away, throttle open, no fire, running for rrsim's break range (cargo slows the ship: a loaded hold is often caught) | `Pilot.hands(flee=True)`, `RES_P_ESCAPED` |
| combat | the hands | `bot` (rrsim's Bot, superhuman), `ace`/`good`/`average`/`novice` (Bot + errors), `human` (rrsim's HUMAN REFERENCE PILOT, 26.12, fitted to the owner's recordings), `rookie` (HUMAN + stick and fire lapses), `person` (rrsim's PERSON, REGULUS-SPEC 26.17: key presses with a person's reaction, the enemy ship as the deadband, only what the screen shows - a fast turn overshoots), `greenhorn` (PERSON + the rookie's lapses) | `PILOTS` |
| combat | racks refilled from reserves, breaches, a kill's pod | EXACT rules (the pod's seed the bot's) | `rrsim.reload`'s rule, `breach_apply`, `kill_cargo` |
| salvage | a wreck or belt, a site's wreck or rock | EXACT | `work_key`, `work_units`, `hold_put`; sites as above |
| time | jumps, lanes, fights | EXACT ticks | `JT_SPOOL + t + JT_DROP`, `CHARGE_T`, `lane_ticks` |
| time | menus and talks | ESTIMATE | `DOCK_S` 25 s, `WORK_S` 15 s, `TALK_S` 10 s |
| knowledge | what the player knows | the map's: every node and lane and its digit; a SCANNED node's tier and FUEL SOLD odds (FUEL ATLAS's when owned); a VISITED node's facts; markets seen; `--omniscient` the true tier and stock everywhere | `Know` |

**Not covered** (and why): debris-field loads, a wreck's pod and ejecting
(nothing in the policies needs them yet); INTEL bought at a hail (`learn`
works inside talks - the bot takes what a talk gives - but no policy buys a
chart on purpose, and the trade knowledge ignores INTEL's page); meeting a
pilot (`run_pmeet` is not carried into META's `bg_unlocked`, so a campaign
never unlocks a background); FLYING a ship unlocked in the store (the
store buys ships, but a campaign keeps its class); the tanker's cargo sale; the station-hail INTEL and repair
offers are walked only as far as `on_talk` picks.

**Speed**: a run with the fight table warm is a few seconds on the host;
a cold table pays 16 fights a new KEY (the fit, the cargo bucket, the
enemy's hull, profile and tier, the pilot) and the HUMAN and PERSON pilots
are 15-25% dearer than the bot a tick (measured 2026-12-14; their fights are
longer). A policy's look at a fight (`odds`: should it
flee, should it pay) is a lighter table of `FightModel.JUDGE` (6) samples.
The table is cached in `build/rrplay/fights.json`, keyed by a fingerprint
of `rrsim.py`, `rrship.py` and `rrnav.py`; workers share new rows through
`fights.json.jsonl` while a batch runs.

## The policies

A policy is a class with one method per DECISION POINT. Shipped:

- **`novice`** - a FIRST WREN RUN (`Human` with the NOVICE preset): careless
  (`mistakes` 0.15: a random lane, a refuel or repair forgotten, an offer
  taken without reading it, goods sold in a hurry), no fuel margin and a
  one-lane look ahead, takes up to three missions within three lanes, buys
  MADE HERE goods on the word alone, does not know to skim or to look round
  a dry system, panics into a flight now and then; hands `greenhorn`
  (`rookie` until 2026-12-14, REGULUS-SPEC 26.17). Its
  store: STARTER PURSE, NEST EGG, KITE, RESERVE CAN, JUMP TANK I, PILGRIM ...
  (every entry, ships among them: 15.10.7)
- **`competent`** - a PRACTISED PLAYER (`Human`, COMPETENT preset): a lane
  only when it can leave the system it lands in again or the map says fuel
  is sold there, a two-lane look ahead over the scan's odds, two tanks of
  jump fuel held back before gear; missions on its way (at most two, within
  two lanes, HUNTs with the appetite), abandons one it cannot finish; trades
  a good only when a market it has seen pays the margin; lands on a
  settlement that wants its cargo; skims; looks round a dry system's bodies
  (a hidden FUEL CACHE is found at its anchor); flees a fight the table
  reads as lost when the flight reads better; uses a back room for
  contraband it carries; buys guns, utilities and upgrades past its
  reserve; hands `person` (`human` until 2026-12-14, REGULUS-SPEC 26.17).
  Its store: JUMP TANK I, RESERVE CAN, PILGRIM,
  JUMP TANK II, PERK SLOT 2, CORSAIR ... (every entry)
- **`human`** - the class both presets are; every field a parameter
  (`mistakes`, `risk`, `max_msn`, `reach`, `hunt`, `trade`, `trade_frac`,
  `margin`, `smuggle`, `fuel_margin`, `flee`, `skim`, `land`, `docks`,
  `tanks`, `hands` - `person` by default - `meta`, `perks`, `forward`).
  **FORWARD FIRST** (2026-12-13, the owner: it "sidetracks or goes back
  when it doesn't actually have the extra fuel capacity to do so"; "if it
  CAN save up for dry spots ahead? That is the play intent"): a `human`
  always may take a lane toward REGULUS; a side or back lane - and a
  mission whose destination is off the forward way - is a DETOUR, taken
  only when the tank after it (a backward mission's way twice, less its
  24.4.1.4 refund; the tank as this dock will fill it) still covers THE
  RESERVE: the road ahead's jump fuel, the cheapest forward lane at each
  step summed until a system the map says sells (`Know.fuel` >= 0.75), three
  lanes at most, plus `fuel_margin` (`dry_reserve`, `detour_ok`). A road
  ahead already beyond the tank allows no detour at all. Short of any
  affordable forward lane it falls back to the scored lanes (the fuel term
  finds the likeliest seller). `forward=0` is the routing before it.
- **`careful`** and **`beeline`** - the first playbot's two (2026-12-08),
  kept for comparison: they fly the END MISSION and look round a dry system
  (every policy does: `Policy.endgame`, `scavenge`) but take no missions and
  do not trade; hands `bot`.

`--policy 'competent:mistakes=0.1,max_msn=1'` overrides a preset's field;
`--pilot` overrides the hands.

## Adding a decision point

1. **The model call stays in the model.** The run applies outcomes through
   the reference tools - never a copy of their rule here. If a model lacks
   an accessor, add a PURE helper to it that changes none of its outputs.
2. **The run offers the choice; the policy makes it.** Add a method to
   `Policy` with a DEFAULT that does what the run did before (so every
   older policy keeps working), call it from `Run` at the moment the guest
   would ask the player, and pass it what the player could see.
3. **A talk is free.** `talk_ways(start, topic, ctx, nodes=...)` lists every
   way through any talk - a topic's, or a set's chunk (`enc_nodes`) - with
   the context each leaves; `Run.talk_ctx` builds the context (the mission
   model rides in it, copied per way by `PMsn`), `Run.run_talk` asks
   `on_talk` and applies the way.
4. **Count it.** Add the mechanic's name to `MECHANICS` and bump
   `run.used[...]`; the report's NEVER USED line says when a player had no
   reason to touch it.
5. **Prove it.** Add a check to `selfcheck()` that ties the decision's
   effect to the model, and a red arm in `t_regulus_play.py`.

The `in_system` loop asks `next_action` for one of `('dock', poi)`,
`('work', poi)`, `('visit', poi)`, `('skim', poi)`, `('land', poi)`,
`('gate', node)`, `('abandon', slot, why)`, `('quit', why)`.

## Reading the report

- **WIN RATE AND HOW RUNS END** by policy and class, the mean lanes, the
  minutes a WIN took and the CROWNS a run paid.
- **TOP REASONS** - stranded, killed by whom, adrift, broke, gave up.
- **WHERE RUNS END** by galaxy column (0 home .. 7 REGULUS).
- **RESOURCES ON ARRIVAL BY COLUMN** - the curves.
- **MONEY** - spent by kind, earned by kind, the bank's low point; what was
  bought (gear and upgrades) and what the policy WANTED but could not afford.
- **FIGHTS** - per faction and hull: won, lost, paid off, fled/stalemate,
  hull lost; the loss rate by tier; flights and how they went; why fights
  happened (interception, event, mission, beacon); how long a fight lasts.
- **INCOME** - missions, trade profit, salvage, other sales, talks: the
  shares the balance pass compares.
- **MISSIONS** - taken, done, failed, lapsed, abandoned, steps a run; the
  missions most taken.
- **FUEL** - runs that met a short sub tank, a drop-out, the gas cloud, the
  tanker, the beacon's pirate, ADRIFT, a skim, a refused lane; the fuel
  death rates; and THE JUMP FUEL LEDGER (2026-12-13, the mission fuel
  pass) - units a run bought, granted by a mission's talk (an offer's or a
  step's: the trace says `MISSION FUEL +nJ`), granted by any other talk,
  and burnt on lanes, for the run and for each of columns 0-2 (a run's
  `jfl` and `jfcol`; one line of `run`'s summary). Lanes burnt against a
  column's forward lane (27.3.1: ~1.5 units early) says how much of a
  run's fuel went on detours.
- **MECHANICS USED** - NEVER USED is the candidate dead content for THIS
  policy.
- **CAMPAIGN: RUN BY RUN** (`campaign` only) - for run 1, 2, 3 ...: how
  runs end, how far they get, the CROWNS earned and banked before, the
  missions done, the trade profit; then what the store sold before each run
  and the perks flown.

## Known gaps

- The interdiction SEQUENCE is the bot's own stream; the ODDS are the game's.
- A fight's hands are scripted (the PERSON, 26.17, is the most human of
  them: it reacts late, overshoots a fast turn and knows only what the
  screen shows; the HUMAN reference pilot, 26.12, wins more); a FLIGHT's
  hands are a sketch.
- The table samples at FULL hull, racks and flares; a fight from a damaged
  ship is judged by the hull it would take.
- A SHORT (a stand-off fire) fires at its place on arrival; a mission site
  is flown to at its anchor.
- See "Not covered" above.

## First results (2026-12-13)

**A STARTING LINE, not a verdict** - the numbers move with every balance
change, which is the point: run the campaign again on the tree you have.
The tree: `RR_SIMVER` 72 (JINK), the tanks of 2026-12-13 (WREN 3), jump fuel
90 CR, the perks and upgrades as shipped. Fight table, 16 samples. The
presets' hands were `rookie` and `human` then; since 2026-12-14 they are
`greenhorn` and `person` (REGULUS-SPEC 26.17), which lose more fights - run
it again before quoting these.

`campaign -n 20 --cls WREN --policy novice --runs 3 -j 4` (hands `rookie`):

| run | win | killed | stranded | adrift | column reached (mean / best) | lanes | CROWNS earned | CROWNS before | store |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0% | 55% | 30% | 15% | 1.8 / 4 | 5.7 | 94 (45-211) | 0 | - |
| 2 | 0% | 55% | 40% | 5% | 1.8 / 4 | 4.5 | 80 | 84 | STARTER PURSE x1 |
| 3 | 0% | 55% | 40% | 5% | 1.85 / 5 | 5.2 | 89 | 114 | STARTER PURSE x5 (of 20) |

`campaign -n 20 --cls WREN --policy competent --runs 3 -j 4` (hands `human`):

| run | win | killed | stranded | adrift | column reached (mean / best) | lanes | CROWNS earned | CROWNS before | store |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0% | 35% | 65% | 0% | 1.25 / 3 | 9.9 | 156 (57-290) | 0 | - |
| 2 | 0% | 25% | 55% | 20% | 1.95 / 4 | 8.6 | 151 | 89 | JUMP TANK I x9 |
| 3 | 0% | 50% | 45% | 5% | 2.3 / 6 | 8.6 | 148 | 82 | JUMP TANK I x10, RESERVE CAN x11 (flown) |

Where the money came from (mean per run): the novice - missions 2,567 CR
(52%), trade profit 1,222 (25%), other sales 895 (18%), salvage 159 (3%);
the competent - missions 3,243 (36%), trade profit 3,149 (35%), other
sales 2,180 (24%), salvage 283 (3%). About 11 missions taken and 7-8 done
a run; THE ORG's in-system LOYALTY SURVEY and THE WELCOME PACK are the
most taken by far. The novice met a drop-out in 39 of 60 runs (the
tanker answered 32 times, the beacon's pirate 11, ADRIFT 5).

The same competent player with JUMP TANK III bought (`batch -n 20 --cls
WREN,ATLAS --policy competent --jlevel 3`): still no win - WREN killed 70%,
stranded 25%; ATLAS killed 70%, stranded 20%, and 10% reached REGULUS and
STALLED at the END MISSION (THE ORG's tier-8 warden: three stalemates at
`FIGHT_CAP`, neither ship damaged). Fights by tier, lost of met: t1-t3
1/546, t4 13/124, t5 4/113, t6 3/28, t7 5/51, t8 2/21; flights 28, all
got away.

What it says, for the balance pass (readings, not decisions):

- **Fuel is the first wall.** Perfect play (`reach`: every route, the
  guaranteed FUEL CACHE counted, unlimited credits) reaches REGULUS in 60 of
  60 galaxies for every class, but a player who reads the map strands in
  30-65% of runs: the caches are HIDDEN until their anchor is visited, and
  the scan's FUEL SOLD odds do not tell a fuel node from a dry one (only
  FUEL ATLAS moves them). The competent player strands MORE than the novice
  because it lives longer.
- **Combat is the second wall, from tier 4** (column 3 on): THE FEDS'
  pickets and prowlers and the lanterns (MERIDIAN, THE ORG, SCALLYWAGS) are
  the killers; tiers 1-3 are nearly free.
- **The END MISSION's tier-8 fights could not be won** in 3.7 minutes by an
  ATLAS that got there - a stock-ish fit against 26.14's tier scale.
- **CROWNS came in at ~80-160 a run**: a novice bought STARTER PURSE after
  two or three runs, a competent player JUMP TANK I after one; JUMP TANK III
  (800 in all) was five or six runs away. **The CROWNS balance pass 1**
  (2026-12-13, REGULUS-SPEC 15.10.7) answered it: a run 1 pays ~500
  (novice) and ~740 (competent), a ship and one or two items a run.
- NEVER USED by these players: BARRED (no standing fell to the bar), a
  chart bought on purpose, an arrival event that spawns a fight, a civil
  interceptor.

No game bug was found. One PLAYBOT bug was: `rrship.new_run`'s `picks` was
passed positionally into its `debug` slot, so no run of the first playbot
ever flew a perk (fixed: the perks are `run_start_terms`' now).

## The first baseline (2026-12-08, before missions, trade, sites and the fuel events)

Kept for comparison; the game has moved under every number. 640 runs, pilot
`bot`, exact fights: careful won 87.5% on a LANTERN and 42.5% on a WREN;
the WREN's perfect-play fuel bound was 92%; THE FEDS pickets and THE KLANG
talons were the top killers; almost nothing was bought.
