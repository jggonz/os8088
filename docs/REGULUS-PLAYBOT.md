# The Regulus Run playbot (`tools/rrplay.py`)

A TESTING TOOL, never shipped: it plays whole runs of Regulus Run on the
host - NEW RUN at home, the systems and lanes, REGULUS, death or stranding -
with a pluggable POLICY in the pilot's seat, and reports what the runs needed
and where they ended. The owner's brief: *"a 'play it fully' sim ... it will
try to 'win' - and expose what actually needs done ... not the end all be all
for balance, just a starting line."* Until missions, encounters, sites and
trading land it is less than that: a first reading of the fuel, credits and
fight economy as they stand.

It plays over the game's own host reference models (docs/REGULUS-SPEC.md;
each held equal to the guest by its `t_regulus_*` row), never a copy of them.
`tests/unit/t_regulus_play.py` is its row (soak).

## Running it

```
python3 tools/rrplay.py run --seed 0x2A17 --cls WREN --policy careful   # one run, its trace
python3 tools/rrplay.py batch -n 100 --cls ALL --policy 'beeline careful' -j 4 \
        --json runs.json --csv runs.csv                                 # the report
python3 tools/rrplay.py batch -n 100 --cls WREN --sweep fuel_odds=0.6,0.8,1.0,1.2 -j 4
python3 tools/rrplay.py batch ... --knob price_j=8 --knob demand=1.5     # a question as a command line
python3 tools/rrplay.py batch ... --pilot average                        # human fight hands
python3 tools/rrplay.py batch ... --policy 'careful:mistakes=0.1,risk=0.8'
python3 tools/rrplay.py batch ... --omniscient                           # the upper bound
python3 tools/rrplay.py batch ... --exact-fights                         # every fight on the tick
python3 tools/rrplay.py reach -n 200 --cls ALL                           # the perfect-play fuel bound
python3 tools/rrplay.py knobs                                            # what a sweep can turn
python3 tools/rrplay.py --selfcheck
```

Galaxies are `--first .. --first+n-1`. Every run is deterministic from
(galaxy, class, policy spec, pilot, knobs); `-j N` gives the same results as
`-j 1` (the row holds it). `--csv F` writes one row a run and `F-cols.csv`
one row an ARRIVAL (column, tier, credits, both tanks, hull, ammo, flares) -
the resource-over-depth curves for charts; `--json` every run's whole summary.

## What is exact and what is modelled

| part | how | source |
|---|---|---|
| the galaxy, every system, its stations, zones and encounter tables | exact | `rrgal.galaxy`, `generate`, `node_context`, `system_bytes` |
| NEW RUN: credits, cargo, the ship record, perks, the CROWNS tank | exact | `rrship.new_run`, `run_view` |
| a station's services, prices, market stock and jump-fuel stock | exact | `rrship.sys_station`, `with_sold`, `station_jamt` |
| REFUEL (stock left, sold-out kept per run), REPAIR, REARM, SELL, BUY, INSTALL | exact rules | `refuel_lim`'s limits, `fsold_add`, `repair`, `_buy`/`rearm_list`, `sell`, `market_entry`/`market_take`, `thing_install`, `fit_why`, `slot_fit`, `fit_fee` |
| a swap of a mount's weapon | the old weapon is DROPPED (the guest puts it in the hold) | approximate |
| STRANDED at an arrival | exact | `record_sold`, `sys_stocks` (18.20.1) |
| a subspace jump: its fuel, the station guard, its time | exact | `stop_point`, `sub_cost`, 17.8.1's share spent on a drop-out |
| the interdiction: decision points, zone dangers, the row, the place | exact ODDS | `rrnav.Jump`/`jump_step`, `zone_of`; the generator's SEED is the bot's own stream, not the guest's (which runs through FLT's ticks too) - the odds are the game's, the sequence is not |
| who intercepts: faction, ladder hull, pilot, parley | exact given the seed | `row_faction`, `pick_enemy`, `pilot_for`, `parley`, `DEMAND` |
| a parley, a station's first hail | exact | every way through the talk walked by `rrtalk`'s own `greyed`/`act` (`talk_ways`, equal to `rrtalk.play`); WHICH of a station's three hails is APPROXIMATE (the station seed mod 3; the guest hashes) |
| a fight (`--exact-fights`) | exact tick, scripted hands | `rrsim.tick` from the derived ship (`derive_fields` of `ship_clean`, cargo's load factor), the record's hull, racks and flares, full shields; the enemy's spawn record as NAV writes it; `rrsim.Bot` + `bot_utils` + `bot_burn` as the pilot, `Pilot`'s knobs on top |
| a fight (default) | a SAMPLE of a fitted table | `FightModel`: 16 exact fights a key (class, cleaned fit, cargo/32, enemy ship byte, profile, tier, pilot, engaged) at FULL hull, racks and flares; one drawn and played against the run: a loss, or hull taken >= the run's hull, is a death |
| a fight past `FIGHT_CAP` (8,000 ticks, 3.7 min) | STALEMATE: the player drives off with what it took | modelled (escape is the guest's ESCAPE_SPOOL) |
| the racks after a fight | refilled from the reserves | `rrsim.reload`'s rule |
| breaches | exact | `rrship.breach_apply` (the run's gseed and lanes) |
| a kill's pod | the rule exact, its `tseed` the bot's stream | `kill_cargo` (weapon drops by tier) |
| salvage at a wreck or belt | exact | `work_key`, `work_units`, `hold_put`, the place WORKED in `run_stns` |
| a debris field's loads, a wreck's pod, ejecting | not modelled | |
| the time: jumps, lanes, fights | exact ticks | `JT_SPOOL + t + JT_DROP`, `CHARGE_T`, `lane_ticks`, the fight's ticks |
| the time a person spends in menus and talks | ESTIMATE | `DOCK_S` 25 s, `WORK_S` 15 s, `TALK_S` 10 s |
| CROWNS | exact formula | `rrgal.META_*` (`meta_award`) |
| what the player knows | the map's | `Know`: every node and lane; a node SCANNED (within `scan_reach`, or visited) its tier and the forecast's `FUEL SOLD` (`scan_values`); a VISITED node its facts (`node_facts`, `facts_get`); else the column for a tier and 58% for fuel. `--omniscient`: the true tier and stock everywhere |

**Speed** (measured 2026-12-08 on the 4-core container, load 6-8 from other
work): a fight on the tick costs 0.05-0.5 s (15-40k ticks/s); an exact-fight
run is about 2 s, so **640 runs took 333 s on 4 workers (about 115 a
minute)**. With the fight table warm a run is well under a second, but a
cold table pays 16 fights per new KEY and a batch over every class meets
well over a thousand keys (the fit changes as a run buys and loads cargo,
and every enemy hull, profile and tier is its own key) - so **for a one-off
batch on a new tree `--exact-fights` is the faster AND the exact choice**;
the table pays off on reuse (a `--sweep` over knobs that do not touch the
fight, the same batch run again). The table is cached
in `build/rrplay/fights.json`, keyed by a fingerprint of `rrsim.py`,
`rrship.py` and `rrnav.py` - change the game and it refits itself; workers
share new rows through `fights.json.jsonl` while a batch runs.

## The policies

A policy is a class with one method per DECISION POINT. Shipped:

- **`beeline`** - the greedy baseline: the fewest lanes to REGULUS always;
  docks where jump fuel is sold when its tank is short of full, else only
  when the sub tank cannot reach the gate; sells, fills both tanks, repairs
  only under half; fights everything, takes every pod.
- **`careful`** - routes on what the map legitimately shows: a lane's score
  is its hops to REGULUS plus its danger tier (weighed by `1 - risk`) plus
  the risk of arriving short of jump fuel (`FUEL SOLD` odds of the node and
  its best neighbour, facts where visited); docks to fill the tanks, repair
  whole and rearm (holding a fuel reserve back), salvages a wreck or belt
  when the leg is cheap and calm, sells goods, buys a utility for a free slot
  and a better gun when the bank allows past the reserve, pays a parley off
  when the fight table's loss chance is over its appetite.

Parameters (`--policy 'careful:mistakes=0.1,risk=0.8,w_fuel=40'`):
`mistakes` the chance a decision is careless (a random lane, a refuel or
repair forgotten), `risk` 0 timid .. 1 reckless, and the careful policy's
weights `w_tier`, `w_fuel`, `salvage`, `outfit`. The fight's HANDS are
separate (`--pilot`): `bot` (rrsim's Bot, react 4 ticks - superhuman),
`ace`, `good`, `average`, `novice` - `Pilot(react, aim, lapse)`: ticks between
decisions, the chance a decision's stick is wrong, the chance it fires
nothing.

## Adding a decision point (missions, encounters, sites, intel, trading)

1. **The model call stays in the model.** The run applies outcomes through
   the reference tools (`rrship`, `rrtalk`, `rrsite` when it lands) - never
   a copy of their rule here. If a model lacks an accessor, add a PURE helper
   to it that changes none of its outputs (`make` must still give identical
   images, its `t_regulus_*` row still pass).
2. **The run offers the choice; the policy makes it.** Add a method to
   `Policy` with a DEFAULT that does what the run did before (so `beeline`
   and every older policy keep working), call it from `Run` at the moment
   the guest would ask the player, and pass it what the player could see
   (through `Know`, never the generator's hidden state unless `omni`).
3. **A talk is free.** `talk_ways(start, topic, ctx)` lists every way
   through any talk with the context each leaves - a mission's offer or an
   encounter's hail is one more call with its start node; the policy's
   `on_talk` picks one.
4. **Count it.** Add the mechanic's name to `MECHANICS` and bump
   `run.used[...]` where it happens; the report's NEVER USED line then says
   when a player had no reason to touch it.
5. **Prove it.** Add a check to `selfcheck()` that ties the new decision's
   effect to the model (and a red arm in `t_regulus_play.py` if the rule
   could silently be re-implemented here).

The `in_system` loop asks `next_action` for one of `('dock', poi)`,
`('work', poi)`, `('gate', node)`, `('quit', why)`; a SITE visit is a new
action kind there, a MISSION a new `Dock` menu entry and a field in the run.

## Reading the report

- **WIN RATE AND HOW RUNS END** by policy and class, with the mean lanes,
  the minutes a WIN took (ticks plus the menu estimates) and the CROWNS a
  run paid.
- **TOP REASONS** - stranded (no jump fuel, none for sale), killed by whom,
  broke (no credits for sub fuel), substuck, gave up.
- **WHERE RUNS END** by galaxy column (0 home .. 7 REGULUS).
- **RESOURCES ON ARRIVAL BY COLUMN** - the curves: credits, jump and sub
  fuel, hull %, rounds (racks + reserves), flares. `-cols.csv` has every
  point.
- **MONEY** - spent by kind (fuel, repair, rearm, market, fit, parley),
  earned (sales, talks), the bank's low point; what was bought and what the
  policy WANTED but could not afford.
- **FIGHTS** - interceptions and fights a run, per faction and hull: won,
  lost, paid off, fled/stalemate, hull lost; the loss rate by tier.
- **MECHANICS USED** - how many runs touched each mechanic; NEVER USED is
  the candidate dead content for THIS policy (a tool finding, not a verdict:
  a better policy may need it).

## Known gaps

- The interdiction SEQUENCE is the bot's own stream; the ODDS are the game's.
- A fight is the scripted bot's, which turns and aims like nobody: `--pilot`
  degrades it but is not calibrated against a person yet (the owner's own
  play is the calibration).
- The table samples at FULL hull, racks and flares; a fight from a damaged
  or empty-racked ship is only judged by the hull it would take.
- Fleeing an interception (the escape spool) is not a decision yet - a
  fight is fought or paid off.
- No debris-field salvage, wreck pods, ejects, CROWNS-store campaigns
  (`--jlevel` sets the tank level by hand), missions, sites, intel, trading.
- Which of a station's three hails is opened is approximate.

## The first baseline (2026-12-08)

**A STARTING LINE, not a verdict**: no missions, encounters, sites or
trading depth exist yet, and the pilot is a script. The numbers move with
every balance change, which is the point - run the batch again on the tree
you have.

`batch -n 40 --cls ALL --policy 'beeline careful' -j 4 --exact-fights`
(seeds 1-40, 640 runs, 333 s), pilot `bot`:

| ship | beeline win | careful win | careful: killed / stranded / broke |
|---|---|---|---|
| LANTERN | 87.5% | 87.5% | 12.5 / 0 / 0 |
| PILGRIM | 85.0% | 80.0% | 20.0 / 0 / 0 |
| MAGPIE | 50.0% | 82.5% | 17.5 / 0 / 0 |
| CORSAIR | 70.0% | 77.5% | 15.0 / 7.5 / 0 |
| KITE | 57.5% | 62.5% | 2.5 / 22.5 / 12.5 |
| WREN | 22.5% | 42.5% | 32.5 / 20.0 / 5.0 |
| ATLAS | 25.0% | 22.5% | 77.5 / 0 / 0 |
| MASTIFF | 17.5% | 10.0% | 70.0 / 5.0 / 15.0 |

Top losses over all 640: killed by THE FEDS picket 11.9%, THE KLANG talon
8.1%, stranded (no jump fuel, none for sale) 7.0%, THE ORG bigbox 3.1%,
broke 3.0%. About 7.9 interceptions a run. Deaths pile up in columns 4-6.
Mean rearm spend 186 CR and repair 76 against 839 earned from sales; almost
nothing gets bought (17 of 640 runs) - every upgrade the careful policy
wanted was out of reach past its fuel reserve.

**The WREN fuel picture** (seeds 1-100, careful):

| who | win | stranded |
|---|---|---|
| perfect play (`reach`: any route, any stops, unlimited credits) | - | 8% of galaxies unwinnable (92 of 100) |
| careful, `--omniscient` (true stock everywhere) | 46% | 6% |
| careful, the map's knowledge (scan + forecast) | 41% | 23% |
| careful, `--pilot average` | 7% | 20% |

So the owner's "about 1 in 12 unwinnable on fuel" holds for perfect play
(8%), and a player who reads only the map strands about three times as
often - the gap is INFORMATION (which neighbour sells fuel), not skill.
With human-ish hands the WREN is a 1-in-14 ship: KLANG talons and FEDS
pickets kill an average pilot before fuel matters.
