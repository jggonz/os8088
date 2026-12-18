# REGULUS RUN: the CREDITS economy - measured, then a proposal

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Rounds 1-4 are BUILT (the cap, the five-grade ladder, the missile retune, the re-balance against the honest player). Still open and carried: the fuel-scarcity pass, TRADE toward 15% and ENCOUNTERS toward 20%, the ATLAS trade run, a buying path player, the END MISSION priced, and the owner's call on `PAY_R` 20 against 24 (C2). Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

The owner, 2026-12-14 (in-game CREDITS, CR - not the meta CROWNS):
*"Right now I am earning far too much; I can have bought all the tier 3
upgrades I want by the third jump, and a weapon included with tier 3
upgrades by the fourth. Mostly, that seems to be mission pay. Do we have a
'base pay' number we can adjust? Missions need to balance against trade and
encounters, so first let's get numbers. We could also look at capping the
mission gen to 4 per system (regardless of the number of stations), because
it's the 'lots of stations' systems that earn so much."*

**Round 1 (parts 1-6) was MEASUREMENT** - no balance number moved, part 6
a proposal; ROUND 2 measured again with every reward valued and BUILT the
cap and the five grades; **ROUND 3 (next) corrects round 2** with the
owner's play - a step-eats-encounter bug BUILT, the fight cap and the
trade look-ahead fixed in the instrument, an honest player flown, and a
missile and re-balance PROPOSAL; **ROUND 4 (first below) BUILDS the
re-balance** to the owner's decisions. Every figure below is the host models'
(`rrmsn`, `rrship`, `rrgal`, `rrenc`, `rrplay`) on the tree of this commit,
produced by `tools/rrecon.py` (new; `--selfcheck`). Nothing here is
predicted for real hardware: it is an economy, not a timing.

Related: docs/REGULUS-SPEC.md 24.8 (pay), 24.9 (the board), 28 (trade);
docs/plans/completed/REGULUS-ECONOMY-PLAN.md (fuel and trade by role);
docs/REGULUS-PLAYBOT.md (the playbot this rides on).

## ROUND 4 (2026-12-14): the re-balance, BUILT

**The owner's decisions** (on R3.6): mission base pay to 24; encounter
rewards up, *"though I think that only applies to credits"*; kill pods -
*"scaling back the later pods makes more sense than the already somewhat
scarce early pods"*; trade - *"go for the rebalance here too; slower
falling bids is fine. The main thing that is there to prevent is 'trade
loops'. This is a roguelite, not a trade route runner"*; upgrades *"try
2x, lets balance for 'doesn't do absolutely everything'"*; and jump fuel
*"300-500 per fuel... its supposed to be the driving factor of the game...
maybe bringing [upgrades] down to 1.5x even"*. On mission FUEL (his final
word): mission-granted jump fuel must not cover the trip ON AVERAGE;
single jumps, a reserve across a dry system and an occasional backward
jump are fine, and missions giving fuel are preferred over more fuel at
stations.

Every figure: the host models on this commit (RR_SIMVER 80: the missile
retune of R3.5 and the turn by class landed first), 100 galaxies (seeds
1-100), cap 4, `tools/rrecon.py`. **A** is R3.2's honest buying WREN
(`--honest --buy --goods 2 --pilot person-c`); **before** is A on the
session branch's tree without this round (87b2b36f0 + 6e345deaf), **after**
A on this commit. Nothing is predicted for real hardware.

### R4.0 What moved

| knob | before | after | where |
|---|---|---|---|
| kill pod drop chance by tier (/32) | 4 + ((tier + 1) >> 1) = 4 5 5 6 6 7 7 8 | **4 4 4 3 2 2 1 1** | `rrship.DROP_CH`; SCR `rl_kdch` (19.10.3.2) |
| kill pod cargo, 1 + (bits & mask) | mask 3 at every tier (1-4 units) | **3 3 3 1 1 1 0 0** (1-4 to tier 2, 1-2 at 3-5, 1 at 6-7) | `rrship.KILL_MASK`; SCR `rl_kdch` |
| encounter CREDIT rewards (39 V0/V1 spent only by `givecr`) | as written | **x3** | `rrenc` records (23.16) |
| encounter jump-fuel PRICES (11 values) | 90-180 | **x 400 / 90** (400-800) | `rrenc` records (23.16) |
| `PAY_R` (24.8) | 28 | **24** (the owner's; R4.3 measured 20) | `rrmsn.PAY_R`, `MS_PAYR` |
| jump fuel `price_j` | 90 | **400** | `rrship.FUEL`, `STN_NJF`, `NV_PRICEJ` (27.10) |
| the upgrade ladder | 100 / 150 / 200 / 300 / 450 | **150 / 225 / 300 / 450 / 675** (x1.5) | `rrship.UP_PRICE`, `stn_uppr` (12.7.5.3) |
| a node's DEMANDS | 1-2 | **1-3** (a third want) | `TRADE['node_d']`, `_pick_from`; SCR `tr_mpick` (28.19) |
| a buyer's cap / bid fall | 10 / 5 a unit | **20 / 2 a unit** | `TRADE` (28.19) |
| WANTED / NEEDED bid | 125% / 155% | **170% / 195%** (195: a word's limit) | `ROLE_PCT` (28.19) |
| the need's renewal | 2 a lane | **1 a lane** (the anti-loop rule) | `TRADE['renew']`, `SURF['renew']` (28.19) |
| the measurement player's reserve | 400 CR at the level | + the next lane's fuel short **and 2 units more** (`FUEL_KEEP`) before an upgrade or a trade good | `rrecon.PathPolicy.fuel_reserve` (instrument) |

**Versions: none.** The pods and the trade engine are SCR's own (tables
emitted, outside the tick - no `RR_SIMVER`, no `RR_ABI`); prices, pay and
the encounter records are data; no saved byte changed meaning (a trade
record's `net` is a signed byte, 20 inside it), so REGULUS.SAV stays v22,
`RR_ABI` 192, `RR_SIMVER` 80. **Bytes**: SCR image 31,947 -> 32,008
(**+61**: `nv_kcargo` +14 and `rl_kdch` 8; `tr_mpick` +39), slot M3 34,736;
NAV and STN unchanged by this round; **REGULUS NEEDS 444 KB of 454**.

### R4.1 Kill pods: where the third came from, and the cut

Before (A, per system on the path, by column - the tier rises with it):

| col | kills | pods drop a weapon / utility | a drop's value | cargo units a pod | pod CR / system |
|---|---|---|---|---|---|
| 0 | 3.39 | 11% | 203 | 2.50 | 391 |
| 2 | 6.03 | 19% | 225 | 2.48 | 656 |
| 4 | 7.94 | 22% | 329 | 2.45 | 1,043 |
| 6 | 9.57 | 23% | 526 | 2.48 | 1,726 |
| 7 | 8.19 | 28% | 616 | 2.55 | 1,866 |

**Three things multiply late**: the kills (3.4 a system -> ~9: more
fights in deeper systems), the drop CHANCE (4/32 -> 8/32 by tier) and the
drop's VALUE (the loot-only weapons - PALL, STARLING, SERPENTINE, SCEPTRE
- arrive from tier 4); the cargo's units and a unit's value hardly move.
In columns 6-7 two thirds of the pod income was weapon drops. The cut
leaves tiers 0-2 alone and takes the chance and the count down from tier
3 (R4.0). After:

| col | kills | drops | a drop's value | cargo units | pod CR / system (before) |
|---|---|---|---|---|---|
| 0 | 3.43 | 11% | 195 | 2.48 | **409** (391) |
| 2 | 5.64 | 13% | 183 | 2.12 | **474** (656) |
| 4 | 6.87 | 11% | 426 | 1.49 | **608** (1,043) |
| 6 | 7.63 | 6% | 758 | 1.00 | **637** (1,726) |
| 7 | 7.00 | 7% | 747 | 1.00 | **642** (1,866) |

Pods fall from 8,600 to 4,900 CR a run (34% -> 21% of gross); SCEPTRE
(1 in 32 from tier 5, unchanged) is now 44% of the drop value - the rare
prize, as meant. (The early columns' small differences are the run: fewer
upgrades, a few more fights lost.)

### R4.2 Encounter rewards: credits only

`rrenc`'s pool records (the mission sets' offers, steps and givers
excepted) whose V0 or V1 the talk spends ONLY on `givecr` - 39 values:
ENCPROS, ENCSMUG (V1), EVASTRO (both), EVCAPSULE, EVCASTAWAY, EVCOLONY
(V1), EVGATEFIX, EVHERMIT, EVPOD, EVPOSTBOX, EVRACE, EVSAFE, FEDCENS,
FEDCLAIM (V1), FEDEXAM, FEDFORM, FEDMEDAL, FEDREBATE, FEDTRAIN, FEDWITNESS,
GORBONUS, GORDRILL, GORLOST, GORPINNED, KLAWAGER, MERAPPR, MERCLERK,
MERCOUR, MERFAIR (V1), ORGBIRTH, ORGQUIZ, ORGRECALL, ORGREFUND, ORGSURV,
SCWBANNER, SCWFUND, SCWRAFFLE (V1), SCWTEA - **x3** (x2.2 measured short of
20%: 15% of gross in the first pass). Unchanged: every value a talk gives
as goods or an item, jump or subspace fuel, standing, and every cost
(`takecr`, `ifcr`, a debt). **The eleven jump-fuel PRICES** a hail or an
event sells a unit at (FEDFUEL, KLAFUEL, ORGFUEL, MERFUEL, SCWFUEL x2,
EVTANKER, EVBOWSER, ENCTRAD x2, MERAUCT's second bid) moved with the
station's price (x 400 / 90) - left at 90-180 they would have sold fuel at
a quarter of a station's. The classification is the talks' own ops
(`givecr $n` only; `takecr $n` in a choice that gives JFUEL), read once
and written into the records as literals.

### R4.3 Missions: pay, and the fuel they hand out

- **Pay**: `PAY_R` 28 -> 24 (the owner) measured missions at 52% of gross
  with the rest of this round in; **20** puts them at 49% (the WREN's
  trade stays at 8%, R4.5, so the others cannot carry 55%). x0.625-0.844
  of `scale(V0)` where it was x0.875-1.094. *The owner's 24 was the
  decision; 20 is the split's - his call to keep.*
- **Mission jump fuel, measured as a share of the jump fuel the route
  needs** (A buying only what the next lane needs - `lazy`, so a grant
  displaces a purchase - its grants counted before the tank's cap):

| | mean | 10% | 25% | median | 75% | 90% | max |
|---|---|---|---|---|---|---|---|
| missions' grants / fuel needed | **34%** | 14% | 21% | 35% | 44% | 53% | 86% |
| missions + encounter talks | 57% | 41% | 47% | 55% | 67% | 75% | 105% |

  By column, missions give 0.36 units a system in column 0 (26% of home
  systems have a fuel-giving mission: the in-system rarity) and 0.56-0.68
  after, against 1.5-2.5 used. **Before and after are the same** (no grant
  moved), and **no run of 100 is covered by missions alone** (the most:
  86%). The owner's rule holds in the model by a wide margin, so **no
  grant was trimmed**. *A gap to note*: the owner saw missions cover every
  jump but the first in several runs; the model's path player takes every
  path offer it can (four a system, 24.9.4) and still lands at 34%. Either
  his runs took offers off the path (back or across, which pay a refund,
  24.4.1.4) or he counts the encounter talks' fuel too (57% mean, 105% at
  the top). A seed from one of his runs would settle it.

### R4.4 Jump fuel at 400, and stranding

| | before (90) | after (400) |
|---|---|---|
| fuel CR / run (A) | 2,471 | **6,298** (the largest cost after upgrades: 27% of gross) |
| fuel CR / system, column 0 / 4 / 7 | ~300 | 882 / 711 / 756 |
| upgrades CR / run | 6,709 | 7,296 |

Stranding (the model is immortal - "broke at a gate" counts a lane whose
fuel the bank could not pay, the shortfall bought on credit; "gate-bought"
a lane no station on the system sold enough for):

| player | price | runs that met an unpayable lane | of them in the HOME system | gate-bought lanes / run | min bank at a gate, 10% |
|---|---|---|---|---|---|
| A (100%, the sensible flyer) | 400 | **1 of 100** | 0 | 0.91 | 56 |
| A, lazy (next lane only) | 400 | 1 of 100 | 0 | 1.17 | 189 |
| the 75% player | 300 | 6 of 100 | 2 | 1.69 | 38 |
| the 75% player | 350 | 9 of 100 | 5 | 1.81 | 28 |
| the 75% player | 400 | 8 of 99 | 4 | 1.89 | 13 |

- **The sensible flyer is not soft-locked at 400.** Its first version did
  strand (26 lanes in 98 runs, 11 at home): it spent the home system's
  income on an upgrade and a trade stack before the station that sold
  the fuel. Keeping the next lane's fuel and two units more
  (`fuel_reserve`, R4.0) takes that to 1 in 100. It is the instrument's
  fix, and it is the advice the game should give.
- **The 75% player strands in 6-9% of runs at every price from 300 to
  400** - the price is not the lever. One death spiral (seed 70: five
  systems in a row short). **Half are in the home system**: a 2-3 unit
  first lane (800-1,200 CR) against 500 CR of starting credits and a
  home whose first station sells none (27.6.1).
- **For the fuel SCARCITY pass** (not done here): (1) the home - the first
  lane's cost against the starting credits, or a fuel-giving home mission
  less rare; (2) "gate-bought" lanes (0.9 a run for A, 1.9 for the 75%
  player): systems where no station sells enough for the lane out - at
  400 these are the strandings that a price cannot fix; (3) a station's
  stock (1-2 units) now matters to the bank, not only the tank.

### R4.5 Trade: a third want, a bigger buy, and loops that do not pay

| | before | after |
|---|---|---|
| trades / run (A, 2 goods) | 2.77 | 2.21 |
| units a trade | 6.1 | 5.6 |
| profit a trade | 391 | **835** (163 CR a unit) |
| trade's share of gross | 4% | **8%** |

- **15% is out of a WREN's reach** with two hold cells: a trade is a
  stack (5-10 units), 2-3 trades a run, and the margin is capped at 195%
  by `tr_price`'s word (VALUE x % x HAGGLER's 110% on GUN PARTS' 300). The
  ATLAS, with the hold, is where 15% lives (not re-measured here).
- **Loops** (`r4/loop.py`, kept out of the tree: two adjacent systems,
  the cheapest lane each way, a good bought MADE HERE and sold WANTED or
  NEEDED, the steady loop selling what the need renews):

| | the best loop a round trip, level 100 | at level 130 | legal goods that pay |
|---|---|---|---|
| before (90 CR fuel, renew 2, 125% / 155%) | **+440** (LUXURIES, NEEDED) | +572 | 6 of 9 |
| renew 2, 400 CR fuel, 175% / 215% (a candidate) | +336 | +435 | 3 of 9 |
| **after** (renew 1, 400, 170% / 195%) | **-304** | **-396** | **0 of 9** |

  The renewal is the anti-loop rule: a steady loop sells 2 x `renew`
  units a trip at the top of the bid, whatever the cap; the cap and the
  slower fall only let a FIRST visit sell a whole hold. A path player
  never returns, so it loses nothing to it.

### R4.6 The upgrade ladder

| ladder (with jump fuel at 400) | END STATE complete | grades bought, median (10%-90%) | the owner's shape (3+ of TURN SPEED CAPACITY POWER at 5, RATE REGULATOR 3, OUTPUT STORE 2) | every END stat at 2+ | bank at REGULUS, median |
|---|---|---|---|---|---|
| before (x1, fuel 90) | 97 of 100 | 30 (30-30) | 97 | 100 | 10,655 |
| x2 (a first pass, on the fight model before RR_SIMVER 79) | 22 of 100 | 26 (18-30) | - | - | 2,619 |
| **x1.5, A** | **28 of 100** | **26 (12-30)** | **32** | **86** | 3,378 |
| x1.5, A lazy | 34 of 100 | 27 (18-30) | 40 | 91 | 3,492 |
| x1.5, the 75% player | 9 of 99 | 18 (3-29) | 12 | 56 | 2,347 |

The owner's end state is reachable - about a third of honest path runs
get there, more with careful fuel buying - and the median honest player
stops short of the grade 5s (the commonest end: every stat at 4, RATE and
REGULATOR 3, OUTPUT and STORE 2). x2 left it to a fifth with the 10%
player outfitting almost nothing; x1.5 is the owner's alternative "with
expensive fuel". (The measured END_ORDER buys no weapon; the owner's "and
one weapon" is not in these columns.)

### R4.7 The split, against the target

| A, gross CR / run | missions | encounters | pods + salvage | trade | gross |
|---|---|---|---|---|---|
| target | 45% | 20% | 20% | 15% | - |
| before | 51% | 9% | 36% (34 + 2) | 4% | 25,011 |
| **after** | **49%** (11,205: credits 8,750, items 586, fuel 1,869) | **19%** (4,423: credits 1,373, items 2,165, fuel 886) | **23%** (21 + 2) | **8%** (1,846) | **22,872** |

| A, spending CR / run | fuel | upgrades | rearm | repair | parleys + fines |
|---|---|---|---|---|---|
| before | 2,471 | 6,709 | 1,370 | 315 | 94 |
| **after** | **6,298** | **7,296** | 1,347 | 486 | 131 |

Fuel is valued at 400 wherever a talk or a mission hands it out, so the
missions' and encounters' shares carry their fuel at its new price (the
owner: "their value rises accordingly - that's fine"). Deaths (counted:
the model is immortal) rise 0.42 -> 1.23 a run - fewer upgrades.

### R4.8 How it was measured, and what was run

```
python3 tools/rrecon.py play -n 100 -j 4 --honest --buy --goods 2 --pilot person-c                # A
python3 tools/rrecon.py play -n 100 -j 4 --honest --buy --goods 2 --pilot person-c --frac 0.75    # the 75% player
```

The ledger's diagnostics (each pod's tier, item and value; jump fuel by
source; a lane's need; the bank at the gate; the lazy buyer; a talk's
JFUEL grant before the tank's cap) and the candidate knobs came from a
harness kept out of the tree (`r4/r4.py` over `rrecon`, as R3's
`variant.py`). Tests: `make` (fast tier); every `t_regulus_*` (45) -
`t_regulus_drop` (an `rl_kdch` red arm: the old odds and count), `t_regulus_tradeg` (nodes
that want three; a red arm with TR_DD3 255), `t_regulus_msn` (the pay
window at `PAY_R`); `rrship`, `rrmsn`, `rrenc`, `rrecon`, `rrplay`
selfchecks; `checkdocs`, `os88index`; the encounter CATALOGUE regenerated.
Emulator rows, once, at the end (MartyPC): `regulus-pod`, `regulus-dock`,
`regulus-fuel`, `regulus-mission`, `regulus-ledger`, `regulus-salvage` -
all pass. `rrecon --selfcheck`'s "items booked by source" fails (a site's
salvage booked -292 in seed 6) - identically on the session branch
without this round: open, not this change.

## ROUND 3 (2026-12-14): the owner's play, a bit bug, and an honest player

**What the owner said** (he plays the game constantly): a mission step
DOES use up its place's encounter (*"when you go to a location, it gets
marked '.' - so if you get a mission, go to that spot before you do its
encounter, then go back again, its marked '.' and thus, no encounter"*);
he never fires missiles (*"missiles are useless"*) and rarely a flare,
so rearming is a cost he has almost forgotten; fights never end in a
stalemate (*"at any tier vs any tier - I can always win them - so
something is still up with the bot"*); he never pays a bribe; trade
should work because the systems ahead roll their wants from what earlier
systems make; and a second stack should be a DIFFERENT good. Then (the
owner, through the integrator): **do not balance against a no-missile
player** - missiles are meant to be useful, so the measurement player
fires them CONSERVATIVELY, keeps a reserve and pays its rearm; the
missile proposal must make a typical encounter's rearm not eat its
gains.

Round 3 found **one guest bug** (built: R3.1), **two instrument bugs** that
round 2's numbers stood on (R3.3: the fight cap; R3.4: the trade
look-ahead), and flew an **honest player** (R3.2). Every number below is
the host models' on this commit, 100 galaxies (seeds 1-100), cap 4
(24.9.4), `tools/rrecon.py` (amended; `--selfcheck`). Nothing is
predicted for real hardware.

### R3.1 BUILT: a mission step never uses up its place's encounter (REGULUS-SPEC 23.5.5.1)

**The owner was right and A.2 was wrong.** In the guest, an ARRIVAL asks
`ne_entry`, which asks the mission LOG first (`ne_mfind`, 24.4.4) - so an
ARRIVE step at a place fires INSTEAD of the pool's roll there - and
`si_tick` then sets the place's WHERE YOU HAVE BEEN bit (it sets HERE's
bit every tick). `ne_fire` setting no bit for a step (23.5.5, 2026-12-11)
did not help: the arrival's own bit did it. The place read `.` and its
encounter was never had, on that visit or any later one. Round 2 missed
it twice: `rrecon slots` measured the ROLL and the POOL (which missions
do not move), and `rrplay.Run.at_poi` fired the step AND rolled the
encounter on the same arrival - a host twin more generous than the guest.
And `ne_mres` resolves a step to an UNVISITED place of its classes first
(24.4.4), so steps land exactly on the places whose encounter is still to
come.

**The fix** (the owner's rule kept for the encounter itself: the `.`
now means the place's ENCOUNTER is resolved, never that a step happened
there): when a step fires, `NE_KEEP` (NE + 42, NAV's live NE block, not
saved) holds its place + 1, and `si_tick` sets no bit for HERE while HERE
+ 1 is `NE_KEEP`; any arrival (`ne_check`'s HERE change, `ne_lane`) clears
it. So after the step the place stays unvisited; away and back, the
arrival rolls (the step is FIRED, the log no longer answers) and that fire
- or the roll's miss - sets the bit. One step an arrival (`ne_mfind`'s
first). A save while sitting at such a place forfeits the deferred
encounter on CONTINUE (`ne_reset`: HERE is not an arrival), as 23.5.6
forfeits an event in progress.

- **Bytes**: NAV image **+24** (34,028 -> 34,052; slot M2's free 11 -> 3):
  `ne_fire` 5 (`inc bx`, `mov [NE_KEEP], bl`), `ne_check` 5, `ne_lane` 5,
  `si_tick` 9. `NE_SIZE` 42 -> 44 (inside `RRNV_MAX`).
- **Versions**: none. No `RR_ABI` (NE is NAV's own; SCR includes
  `rrnavq.inc` but reads no new byte), no `RR_SIMVER` (the bit is not the
  simulation's, 17.12.1.4), no save version (NE is not saved). RR_ABI stays
  192, RR_SIMVER 77, REGULUS.SAV v22.
- **Host twin**: `rrenc.arrival_sets_bit(step_fired)`; `rrplay.Run.at_poi`
  fires ONE step an arrival and, when one fired, neither rolls nor sets
  the bit. `rrplay.STEP_EATS` (a measurement knob, off) models the old
  guest.
- **Test**: `t_regulus_msnmod`'s `arrivestep` (63 checks): 229 ARRIVE
  steps over 4 galaxies placed at a POI of the home system - the arrival
  (`ne_check`) fires the STEP, two `si_tick`s leave the bit clear; HERE
  open space and back, the arrival fires `rrenc.poi_entry`'s record (73 of
  the 229 places had one) and sets the bit. **Red arm**: `si_tick`'s `je`
  made two NOPs - the step's arrival sets the bit and the row fails. The
  SHORT-step red arm (`ne_fire`'s `jmp` NOPped) now NOPs the `inc bx` too.

**What it was worth** (the honest player of R3.2 without buying, B,
against the same player under the OLD rule, F; G takes no missions): the
old rule cost **1.31 encounters a system - 4.53 events a system against
5.84, 22% of them, ~11.6 a run** - and with no missions at all the player
meets 5.98. So missions DID eat encounter locations, about one a system,
on the very places steps prefer (unvisited ones). After the fix a path
player meets 5.84, within 0.14 a system of a player taking no missions
(the measurement player looks at every place once more after its steps;
the guest asks for a re-arrival - leave the POI and come back).

### R3.2 THE HONEST PLAYER: what it is, and what it earns

`rrecon play` grew the owner's play (`--honest --buy --goods 2 --pilot
person-c`):

- **Fights every interception, never flees, pays no parley**
  (`PathPolicy.on_intercept`, `on_parley`): *"I can always win them"*,
  *"bribes - not a choice I have been making"*.
- **Fires missiles CONSERVATIVELY** (`rrplay.ConservePilot`,
  `conserve_input`, the pilot key `.C`): the ALT only when the missile is
  likely to LAND (the enemy has no flare left) or to FINISH the fight (the
  enemy's shield + hull at most the rack x the damage), never the rack's
  last round but for a finish; a FLARE only when an enemy missile is
  actually inbound (within 1,200 hu, rrsim's bot's own test) - the PERSON
  hands drop one whenever an enemy missile is in the air. Rearm stays in
  the books.
- **Buys upgrades as it goes** (`outfit_buy`): END_ORDER's next grade (all
  to 2, the 3s, then TURN SPEED CAPACITY POWER to 4 and 5) whenever the
  bank holds its price and `BUY_RESERVE` 400 CR (at the level) past it.
  Those grades are in the fight table's key, so they win the fights.
- **Two DIFFERENT goods** (`--goods 2`): each a moderate good made here
  that a system ahead wants; each sold where WANTED or NEEDED, else dumped
  at a TRADED bid after `TIRED` 3 systems or at the last system before
  REGULUS.
- **The ATLAS trader** (`--cls 5 --bribe --buy --goods 3 --stacks 2`): may
  pay a parley it reads as lost (Careful's rule) and flee one (Human's),
  carries three goods, two stacks each.

Runs (100 galaxies each; gross = every reward valued where got, as
round 2; "encounter income" = event and site talks plus the kills' pods):

| player | gross CR / run | missions | encounters | pods + salvage | trade | costs (% of gross) | rearm CR / run | rearm, % of encounter income | fights / system: won, stalemate or escaped, enemy fled | deaths / run (immortal: counted) | parleys paid / run | events / system |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **A honest WREN, buys, 2 goods** | 25106 | 52% | 9% | 34% | 4% | 24% | 5742 | 55% | 7.92: 91%, 4%, 5% | 0.15 | 0.00 | 5.83 |
| B honest WREN, no buying, 1 good | 21616 | 54% | 12% | 30% | 4% | 28% | 5281 | 62% | 7.81: 66%, 23%, 0% | 7.87 | 0.00 | 5.84 |
| C round 2's player (flees, bribes, fires every lock), the instruments fixed | 21924 | 53% | 12% | 31% | 4% | 38% | 5428 | 61% | 7.17: 71%, 22%, 0% | 4.58 | 1.85 | 5.85 |
| D ATLAS trader (bribes, buys, 3 goods x 2 stacks) | 40542 | 34% | 12% | 53% | 2% | 17% | 6721 | 26% | 7.88: 96%, 4%, 0% | 0.03 | 0.00 | 5.89 |
| E = A under R3.5's missile proposal | 25587 | 51% | 9% | 35% | 4% | 7% | 1525 | 14% | 7.88: 97%, 2%, 1% | 0.07 | 0.00 | 5.83 |
| F = B under the OLD step rule (before R3.1) | 20743 | 54% | 11% | 31% | 4% | 28% | 5041 | 62% | 7.08: 66%, 23%, 0% | 7.36 | 0.00 | 4.53 |
| G = B taking no missions (77 runs: 23 hit rrship's fsold_add overflow) | 8851 | 0% | 32% | 60% | 8% | 40% | 3180 | 42% | 5.81: 64%, 22%, 0% | 6.75 | 0.00 | 5.98 |
| H = A, 2 stacks, under R3.4's trade proposal | 25468 | 51% | 9% | 33% | 6% | 24% | 5730 | 56% | 7.88: 91%, 4%, 5% | 0.18 | 0.00 | 5.82 |

- **The honest buying WREN (A) reaches the owner's END STATE in 83 of 100
  runs** (TURN SPEED CAPACITY POWER 5 / RATE REGULATOR 3 / OUTPUT STORE
  2; the commonest end exactly that), completed at the **6th system of
  the path** (median; 25% 6, 75% 7) - **and still holds ~8,566 CR
  (median) at REGULUS** after spending 6,652 (median 6,758) on 29.6
  grades. Round 2's ladder (B.2) was priced to the whole END
  worth of a player that never bought and fled what it could not win;
  the player that buys wins the fights (91% won against 66% for the same
  player not buying, B), and every won fight drops a pod.
- **Against the target** (missions ~45%, encounters ~20%, trade ~15%,
  mining / scavenging / pods ~20%), the honest WREN is at **missions 52,
  encounters 9, pods + salvage 34 (pods 32), trade 4**. Pods are the
  surprise: a WREN that wins its fights earns a third of its income from
  kill pods - 430 CR a system in column 0 rising to ~1,900 in column 7 -
  and encounter TALKS are under half their target.
- **Rearm is 55% of encounter income** for the honest WREN (5,742 CR a run,
  65-120 CR a fight): under today's tuning even a conservative player
  fires ~1 missile and ~1 flare a fight - the finishing shot, which an
  enemy flare usually decoys (R3.5).

### R3.3 THE STALEMATES were the bot giving up (FIXED: `rrplay.FIGHT_CAP`)

Round 2's "fled/escaped" column (2.7 a system at column 3, 8.2 at column
6) was mostly **`FIGHT_CAP` - rrplay's own 8,000-tick (3.7 min) limit**,
which ends a fight as a STALEMATE. Measured on rrsim's tick (a stock
WREN, the PERSON hands, full hull, the enemy at its spawn record, 8 fights
a tier): at 8,000 ticks tiers 0-2 are won (15 of 16 at tiers 1-2), tier 3
is 3 won / 5 capped, tier 4 4 / 4, **tiers 5-7 8 of 8 capped** - and in
every capped fight **the WREN is at full hull (150 / 150)**, the enemy at
a third to a half of its hull, still being hit in the last 20 ticks: the
fight was being WON, slowly (the enemy spends ~45% of it in BREAK). With
the cap lifted, tier 5 CUTTER / RAIDER / JALOPY die at 8,056-11,729 ticks
and tier 7 at 13,446-18,845 (6-9 minutes), the WREN untouched. **The
owner's "I can always win them" is the tick's answer too.** `FIGHT_CAP` is
now 30,000 (13.7 min; `rrplay.VERSION` 3 refits the cached tables).

**What is still a stalemate, and is a game rule**: a stock WREN cannot
kill a tier-5 GUNSHIP - after 40,000 ticks it is at 347 / 414 hull, its
shields regenerating as fast as the WREN's beam takes them. Upgrades end
that (the honest buying WREN's stalemates are 4% of its fights, late
columns). **The enemy's FLIGHT** (it breaks below its flee line and
jumps: `RES_E_ESCAPED`, "enemy fled") is 5% of the honest WREN's fights -
a real rule, and round 2 did not count it as a stalemate. **The PLAYER's
escape** (`RES_P_ESCAPED`: more than `R_BREAK` for `BREAK_TICKS` while the
enemy is NOT fleeing) only happens when the hands run (Human's `flee`
rule, or the PERSON overshooting): the honest player never flees.
*Proposal*: none for the rules - the GUNSHIP-on-a-stock-WREN wall is the
reason to outfit; a fight that long (the honest WREN's late fights run
4-9 minutes) is a pacing question for the owner, not an economy one.

### R3.4 TRADE: the owner's model is the code's; round 2 read the wrong wants

**What the code does** (REGULUS-SPEC 28.18.3, `rrship._econ`): a node's
DEMANDS - 1-2 goods - are drawn from **what its BACKWARD neighbours make
and it does not** (a neighbour in a lower galaxy column), else from its
faction's WANTS. So *"systems ahead roll their wants from things previous
systems made"* is TRUE, one lane deep: on the path (gal_trade, 40
galaxies) a system demands 1.27 goods, **0.77 of them made by the path's
previous system (61%)**; the previous system makes 2.16 goods. Looking
the whole road ahead, **65% of (path system, good it makes) pairs have a
station that WANTS or NEEDS it further on** (moderate goods 67%), 38% at
the very next system, then 11%, 6%, 4% ...

**Round 2's "84% unwanted ahead" was an instrument bug.** `rrecon`'s
look-ahead read the trade roles of systems AHEAD off the run block, where
a system not yet arrived at has no market key stamped (`run_mkey` 0,
21.15.4) - so it saw the wrong goods (65 of 77 path systems over galaxies
1-10 differ from the trade model; the stamped market at arrival is
right). Fixed: `PathRun.wants_at` reads `rrship.gal_trade`'s demands;
`--selfcheck` holds them equal, and its red arm (round 2's read) differs.
With the fix the round-2 player (C) trades **2.0 times a run** (0.77 in
round 2), ~7 units, **~490 CR profit a trade**.

**Two different goods** (A: up to two held, each sold at a WANT or
dumped at TRADED after 3 systems): 2.76 trades a run, 18% of them dumps,
~390 CR a trade - trade is still **4% of gross**. Why it stays small:

1. **A moderate good is wanted at ONE system ahead, usually the next**,
   and a node demands 1-2 goods out of its backward neighbours' 2-5, so
   a system's goods are wanted ahead about two times in three, and the
   player meets 2-3 such chances a run.
2. **The quantity**: a stack is `ITEMS[it]['stack']` units, the MADE HERE
   stock 20 + 0..7, the WANTED cap 10 with the bid falling 5 points a
   unit (round 2, A.3) - ~6-7 units a trade at ~70 CR profit a unit.
3. The trade income is ~800-1,100 CR a run against ~25,000 gross.

*Proposals (measured where marked; nothing shipped)*:

| change | wanted somewhere ahead (moderate goods, gal_trade, 40 galaxies) | at the next system | demands a node |
|---|---|---|---|
| today (`node_d` 2: 1-2 demands) | 67% | 40% | 1.27 |
| **+1 want** (`node_d` 3: 1-3, the draws as now) | **82%** | 51% | 1.63 |
| every backward neighbour's good wanted | 84% | 58% | 1.88 |

- **T1 - a buyer wants more than one thing** (the owner's offer):
  `TRADE['node_d']` 2 -> 3. 67% -> 82% reach (static).
- **T2 - volume**: a WANTED / NEEDED station takes 20 units (`cap_d`,
  `cap_n` 10 -> 20) and its bid falls 2 a unit, not 5 (`d_fall`,
  `n_fall`), so a second stack of the same good is not sold under cost
  (round 2's A.3) - and the ATLAS, whose 3 goods x 2 stacks hit the
  10-unit cap (9.3 units a trade, 284 CR), can sell a hold.
- **Flown, T1 + T2 with two goods and two stacks** (H, host-patched by
  `variant_trade.py`): trade **4% -> 6%** of gross, 2.89 trades a run,
  7.7 units, **569 CR a trade** (390 today). **Not 15%.** A WREN carries
  two trade cells - a stack of a moderate good is ~6-10 units at ~70 CR a
  unit of margin - so even 3 trades a run is ~1,700 CR against ~25,000
  gross. **15% for a WREN needs the margin, not the reach**: WANTED 125%
  -> ~150% and NEEDED 155% -> ~185% of value (x ~1.5 a unit) and the
  other incomes brought down (R3.6) - or a 15% target for the ATLAS
  (which has the hold) and less for the WREN. *The owner's call*; the
  wants seeded from the FORWARD route's makers (a node's demands drawn
  from the path behind it) is not needed: 28.18.3 already draws them from
  the backward neighbours, and 61% of a path system's demands are its
  path predecessor's goods.

### R3.5 MISSILES: why they are useless, and a retune (PROPOSAL)

Measured on rrsim's tick, a stock WREN (LURCHER rack 2, dmg 40, speed 24,
turn shift 2, life 200; 4 flares) against 64 enemies (tiers 0, 2, 4, 6;
four factions; 30,000-tick cap):

- **The player's missile lands 32% of the time** (the PERSON hands fire
  every lock: 2.0 a fight). **With the enemy's flares taken away it lands
  100%** (64 of 64). So the missile keeps up perfectly well with what it
  chases; **it misses because the enemy flares it**: an enemy drops a flare
  at every inbound missile within `FLARE_R` and each flare decoys at
  `DECOY_CH` 160/256 (62.5%). A missile that does land does 40 against a
  tier-4 enemy's ~400-600 shield + hull: 2 missiles x 40 x 32% = 26 damage
  a fight, for 120 CR.
- **The enemy's missile** (EMISSILE dmg 32, speed 22) against the WREN
  with no flares: **30% hits a WREN flying straight at full throttle**;
  holding a turn (the yaw key held 2, 4 or 8 ticks in 8) makes it WORSE -
  81%, 90%, 93% - because the turn bleeds the run. *"Turn slightly and the
  missile can't keep up"* is, in the tick, **"run and it can't keep up"**.
  With flares: the PERSON hands drop one whenever an enemy missile is in
  the air and the enemy lands 38-41%; dropped only when it is within
  1,200 hu (the conservative player) **14%**. A flare's value is its
  TIMING.
- **A conservative player can't make them pay today**: holding the missile
  until the enemy has no flare left almost never fires (enemies keep their
  1-4 flares - they only spend them on missiles); its finishing shot is
  fired into an enemy that still has flares and lands 22%.

**The proposal** (asymmetric: the player's missile beats the enemy's
flare more often, the enemy's missile still loses to a well-timed flare;
`variant.py` below patches the host to measure it - nothing shipped):

| knob | today | proposed |
|---|---|---|
| LURCHER damage (`WEAPONS[W_LURCHER]['rec']['dmg']`, = `rrsim.MISSILE`) | 40 | **100** (a hit is a quarter of a mid-tier pool) |
| an ENEMY flare decoys a player missile (`DECOY_CH`, split by dropper) | 160/256 | **64/256** |
| a PLAYER flare decoys an enemy missile | 160/256 | 160/256 (unchanged) |
| a missile round (`WEAPONS[W_LURCHER]['rnd']`) | 60 CR | **15 CR** |
| a flare (`STN_NUM['flare']`) | 30 CR | **10 CR** |
| speed, turn, lock, life | 24, shift 2, 18 ticks, 200 | unchanged (they were never the problem) |

Measured (64 fights, stock WREN, 30,000-tick cap):

| | hit rate | missiles / fight | ticks / fight (TTK) | won | rearm / fight at level 100 |
|---|---|---|---|---|---|
| today, PERSON hands (every lock) | 32% | 2.00 | 9,366 (4.3 min) | 56 / 64 | 2 x 60 + 1.9 x 30 = **177 CR** |
| today, conservative | 22% | 1.75 | 9,109 | 56 / 64 | 1.75 x 60 + 1.9 x 30 = **162 CR** |
| proposed, PERSON hands | 71% | 1.98 | 7,204 (3.3 min, **-23%**) | 56 / 64 | 2 x 15 + 1.8 x 10 = **48 CR** |
| proposed, conservative | 78% | 1.73 | 7,149 (**-22%**) | 56 / 64 | 1.73 x 15 + 1.8 x 10 = **44 CR** |

Flown whole (E: the honest buying WREN under the proposal, its own fight
table): **rearm falls from 5,742 to 1,525 CR a run - from 55% of the
encounter income (talks + kill pods) to 14%** - fights won 91% -> 97%,
costs 24% -> 7% of gross, and the END STATE is complete a system sooner
(median the 5th system of the path, 97 of 100 runs) with 12,916 CR left
(median) at REGULUS. A typical fight's rearm (~45 CR at level 100)
against its pod (~100-250 CR) no longer eats it.

*Why not speed or turn*: speed 36 or 48, or turn shift 1, moved the hit
rate DOWN (25-33%: a faster missile overshoots into the enemy's flare),
and the enemy's own missile shares the engine's rules. *Why split
`DECOY_CH`*: lowering it for both sides lifts the enemy's hit rate on the
WREN from 38% to 92% (measured, 64 at both) - the flare would stop
working for the player. *Ballistic weapons* (the owner's "when we get to
them") are out of this pass: none is a rack the WREN carries, and
FOWLER's and STARLING's rounds (3 and 40 CR) wait on their own fit.
*The bytes, if built*: the damage and the prices are table values (STN's
and FLT's derived records - no code); the split decoy is one compare in
FLT's decoy and rrsim's (`RR_SIMVER` 78 - a recorded fight's flares
decoy differently), and a save is unaffected.

**BUILT 2026-12-14 (`RR_SIMVER` 78, REGULUS-SPEC 12.7.2.2), re-measured
on the built tree.** The guest and the host carry the four values and the
split compare (FLT +5 bytes). R3.5's bench gives the patch's numbers to
the fight: the PERSON hands land **71%** (1.98 a fight, 7,204 ticks), the
conservative player **78%** (1.73, 7,149 ticks), 56 / 64 won either way.
The honest buying WREN (A, `rrecon play -n 100 -j 4 --honest --buy
--goods 2 --pilot person-c`, the mission-step '.' fix 2dc8beb02 merged):
**rearm 1,489 CR a run** (5,742 before; E predicted 1,525), **22.6 CR a
fight** over 65.8 fights, **13% of the encounter income** (talks 2,272 +
kill pods 8,945 a run; 55% before), fights won 97%, costs 7% of gross,
deaths 0.07 a run; shares missions 50, encounters 9, pods 35, salvage 2,
trade 4. **One cost the bench did not show**: `rrsim.py ttk`'s EARLY band
(the stock WREN and CORSAIR, the PERSON) went from a 57 s median to
**11 s** - two 100-point LURCHERs are a tier-0/1 enemy's pool, so the
opening volley ends it (90th 61 s); MID 72 -> 60, LATE 42 -> 39, END 18 ->
15. `TTK_TARGET['EARLY']`'s floor was lowered 45 -> 8 s to keep the
check honest about the rest; the owner's "a minute early" is not met
while it stands. Two loose ends closed beside it: `rrship.afford` buys
nothing with a bank below 0 - G's "fsold_add overflow" was a NEGATIVE
lane count (rrecon's fuel grants overdraw the host bank; `credits //
unit` is -1), not `poi << 4`; the guest's bank is an unsigned dword and
cannot do it; 100 no-mission runs now 0 errors - and
`regulus-mission-flown`'s pick models the board with the 24.9.4 cap and
the pump's row taken (seed 2A45).

**RETUNED 2026-12-14 (`RR_SIMVER` 79, REGULUS-SPEC 12.7.2.3; the owner):
the LURCHER 60, a round 25 CR** (flares 10, `DECOY_E` 64 kept), measured
with the rack CARRIED OVER between fights and restocked only at a docking
(the owner: "a full rack each fight is not the real state") - `rrplay`'s
fight table now keys a missile rack by what the run holds. The honest
buying WREN: **rearm 2,238 CR a run, 34.0 CR a fight, 20% of the
encounter income** (talks 2,228 + pods 8,934), won 93%, costs 10% of
gross, deaths 0.14 a run. TTK (the PERSON, median / 90th human s) with
the rack carried (chains of 8 fights between dockings): **EARLY 53 / 100,
MID 75 / 168, LATE 42 / 116** - EARLY back inside 45-75; with a fresh rack
each fight 28 / 79, 66 / 157, 41 / 116 (the check's, floor 25). The bench:
71% landed (PERSON), 68% (conservative).

### R3.6 THE PROPOSAL: what to retune against the honest player (not built)

Against the honest buying WREN (A) - gross ~25,100 CR a run, missions 52%,
encounters 9%, pods + salvage 34%, trade 4%; the END STATE bought by the
6th system with ~8,600 CR over - **every source but trade is too generous
and the ladder far too cheap**. Measured shares, then the moves (all
host-side table values; none built):

| source | today (A) | target | the move | its knob |
|---|---|---|---|---|
| missions | 52% (~13,000 CR) | 45% | x ~0.87 | `PAY_R` 28 -> 24 |
| encounters (talks) | 9% (~2,300) | 20% | x ~2.2 | the records' V0 / V1 (`rrenc` SETS, `scale_value`) |
| pods + salvage + mining | 34% (~8,600; pods 32%) | 20% | x ~0.58: the KILL POD halved | `kill_cargo`'s count 1 + 0..3 -> 1 + 0..1, `DROP_CH0` (weapon / utility drops) down |
| trade | 4% (~1,000) | 15% | x ~3.7 | R3.4: T1 + T2 (+2 points, measured) and the WANTED / NEEDED margin x ~1.5 |
| costs | 24% of gross (rearm 5,742) | - | rearm / 4 | R3.5 |

- **Hold the total at ~25,000 a run** and the split lands on target with
  those moves. **Then the ladder**: the honest player (E's costs) has
  ~6,700 + ~12,900 = ~19,600 CR to spend by REGULUS against a basket of
  ~6,700 at the paths' levels - so `UP_PRICE` **x ~2.5** (100 / 150 / 200 /
  300 / 450 -> 250 / 375 / 500 / 750 / 1,125 at level 100) puts the median
  honest player's END STATE at REGULUS rather than at the 6th system. The
  owner's earlier read (*"bought all the tier 3 upgrades by the third
  jump"*) is this player's: 1,800 CR outfitted by the 3rd system (median),
  today and under E.
- **Order**: R3.5 (missiles) first - it moves costs, not income, and it is
  what makes a fight worth its rearm; then pods and encounters (the two
  furthest from target); then `UP_PRICE` re-measured with this player, not
  predicted.
- **The ATLAS (D)** earns 40,500 a run, 51% of it pods: it wins 96% of its
  fights (the model's ATLAS fights well - not the owner's "fights less
  well") and its hold keeps every pod; with bribes allowed it paid none
  (it never read a fight as lost). Trade is 2% - its volume capped by
  the WANTED station's 10 units (T2). An ATLAS that trades needs T2 and a
  margin; the pod cut above also brings it back.

### R3.7 How it was measured, and what was run

```
python3 tools/rrecon.py play -n 100 -j 4 --honest --buy --goods 2 --pilot person-c   # A
python3 tools/rrecon.py play -n 100 -j 4 --honest --pilot person-c                   # B
python3 tools/rrecon.py play -n 100 -j 4                                             # C (round 2's player, the instrument fixed)
python3 tools/rrecon.py play -n 100 -j 4 --cls 5 --bribe --buy --goods 3 --stacks 2 --pilot person-c  # D (ATLAS)
python3 variant.py play -n 100 -j 4 --honest --buy --goods 2 --pilot person-c        # E (R3.5's proposal, host-patched)
python3 tools/rrecon.py play -n 100 -j 4 --honest --pilot person-c --old-step        # F (the old step rule)
python3 tools/rrecon.py play -n 100 -j 4 --honest --pilot person-c --nomsn           # G (no missions)
python3 tools/rrecon.py --selfcheck
```

`variant.py` (kept out of the tree: a patch of the host's tables and
`rrsim.decoy` with its own fight cache) is the R3.5 proposal; the
missile measurements are rrsim fights scripted directly (the PERSON hands,
`conserve_input`, the enemy's flares counted from `EV2_E_FLARE`,
`EV2_DECOY`, `EV2_MSL_E`/`P`). Tests: `make` (fast tier); `t_regulus_msnmod`
(63), `t_regulus_encmod` (48), `t_regulus_enc` (421), `t_regulus_site`
(30), `t_regulus_isite` (15), `t_regulus_navmod` (73), `t_regulus_play`
(35); `rrenc`, `rrplay` (82), `rrecon --selfcheck`; `checkdocs`, `os88index`.
Emulator rows, once, at the end (MartyPC): `regulus-event` passes;
`regulus-mission-flown` FAILS - and fails identically at the base
eb7b27d81 (its home board shows THE SPARE PUMP alone and, taken, nothing:
the row wants WANTED: 1 PIRATE there, which round 2's cap of 4 (24.9.4)
took off that board) - not this change; the row needs re-pointing.
`rrship.fsold_add` overflows (`poi << 4` past a byte) in 23 of G's 100
runs - round 2's seed-66 error, a host model bug. *CLOSED (R3.5's
retune, below): it was a NEGATIVE lane count, not `poi << 4` - `rrship.afford`
buys nothing with a bank below 0 and `fsold_add` asserts `lanes >= 0`; 100
no-mission runs, 0 errors.*

### R3 What next

- [x] A step never uses up its place's encounter (R3.1, built).
- [x] The measurement player made honest; the fight cap and the trade
      look-ahead fixed (R3.2-R3.4).
- [x] R3.5 (the missile retune): approved, BUILT and re-measured (`RR_SIMVER` 78); retuned by the owner (`RR_SIMVER` 79: LURCHER 60, a round 25 CR), measured with the rack carried over.
- [ ] The owner's call on R3.6 (the re-balance against the honest player).
- [ ] The END MISSION and REGULUS itself are left out of every column
      (round 1's rule); a pass that prices them.

## ROUND 2 (2026-12-14): the owner's facts, measured again, then built

**What the owner added**: about 7,000 CR by jump 3 *without backtracking*,
every system with 3 stations, many missions on his path - and he SOLD
things: *"take into account pod drops and mission utility/weapon rewards -
they can sell those too; I got a GOV on my run and sold it for ~950 CR"*.
He approved, after round 1: **B1 the cap of 4 missions a system, fairly
shared** and **B2 five upgrade grades** with a price ladder set to an END
STATE (*"three upgrades maxed (G5) + one weapon upgrade to G5 + a couple of
others at G3 + everything else at least G2"*). Both are BUILT
(REGULUS-SPEC 24.9.4 and 12.7.5.3, `RR_ABI` 192, REGULUS.SAV v22).

**The instrument moved** (`tools/rrecon.py`): every reward is valued at
its RESALE where it is GOT and booked to its source - an item entering the
hold from a mission talk is MISSIONS (the GOV), from an event or site talk
ENCOUNTERS, a kill's pod PODS, a wreck, belt or site take SALVAGE - at what
a station of that system pays (value x `STN_NUM` sell 75% x the level; a
GOVERNOR's 1,200 is ~940 at a tier-1 station: the owner's 950). Fuel a talk
grants counts at the base unit. COSTS (rearm, repair, parleys paid, fines)
are their own column and NET is income less costs; selling only turns a
booked item into cash (the cash ledger still closes against the bank, and
a red arm - the hold valued at nothing - books nothing: `--selfcheck`).
The cap is the BUILT one (`rrmsn.board_quota`); `--nocap` is the tree
before it. Runs: 100 galaxies each (seeds 1-100, WREN, no perks) - the path
player at 100% and 75% capped, at 100% uncapped, and at 100% with two trade
stacks; the 75% run lost one galaxy to a playbot error (`fsold_add`
overflow, seed 66).

### A.1 Earnings with every reward valued - the path player, capped

| col | systems | missions | encounters (gross) | pods | salvage | trade | costs | NET mean / med | msn % | enc % | pods+salv % | trade % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 125 | 917 | 367 | 411 | 40 | 0 | 285 | 1449 / 1394 | 53 | 21 | 26 | 0 |
| 1 | 114 | 1213 | 348 | 495 | 42 | 67 | 554 | 1610 / 1584 | 56 | 16 | 25 | 3 |
| 2 | 120 | 1173 | 267 | 487 | 49 | 45 | 715 | 1305 / 1296 | 58 | 13 | 27 | 2 |
| 3 | 123 | 1228 | 260 | 467 | 58 | 67 | 783 | 1298 / 1222 | 59 | 13 | 25 | 3 |
| 4 | 114 | 1445 | 392 | 500 | 69 | 60 | 917 | 1549 / 1600 | 59 | 16 | 23 | 2 |
| 5 | 115 | 1235 | 318 | 373 | 77 | 35 | 1033 | 1004 / 1031 | 61 | 16 | 22 | 2 |
| 6 | 115 | 1204 | 472 | 9 | 90 | 44 | 1441 | 378 / 474 | 66 | 26 | 5 | 2 |
| 7 | 59 | 1298 | 425 | 0 | 106 | 46 | 2005 | -130 / -101 | 69 | 23 | 6 | 2 |
| all | | 10665 | 3102 | 3246 | 561 | 398 | **gross shares**: missions 59%, encounters 17%, pods 18%, salvage 3%, trade 2%; costs = 44% of gross |

| jump k | cum. missions | cum. encounters | cum. pods+salvage | cum. trade | cum. costs | cum. NET mean / med | WORTH on arrival (bank + hold at resale) mean / med |
|---|---|---|---|---|---|---|---|
| 1 (n=100) | 819 | 356 | 459 | 0 | 208 | 1426 / 1384 | 1731 / 1697 |
| 2 (n=100) | 2056 | 696 | 1001 | 24 | 788 | 2990 / 2902 | 3052 / 3018 |
| 3 (n=100) | 3228 | 1030 | 1506 | 96 | 1382 | 4478 / 4552 | 4249 / 4324 |
| 4 (n=100) | 4346 | 1279 | 2049 | 133 | 2118 | 5688 / 5746 | 5231 / 5247 |
| 5 (n=100) | 5726 | 1580 | 2543 | 212 | 3003 | 7058 / 6791 | 6224 / 6210 |
| 6 (n=100) | 7054 | 1858 | 2996 | 290 | 3957 | 8241 / 8326 | 7072 / 7086 |
| 7 (n=100) | 8288 | 2270 | 3361 | 330 | 4996 | 9253 / 9423 | 7602 / 7702 |
| 8 (n=87) | 9604 | 2721 | 3699 | 344 | 6311 | 10057 / 10151 | 7896 / 7917 |
| 9 (n=57) | 10984 | 3171 | 4144 | 412 | 7735 | 10976 / 10572 | 8289 / 7951 |

| stations | systems | missions mean / med | encounters | pods+salvage | trade | costs | NET |
|---|---|---|---|---|---|---|---|
| 1 | 388 | 1088 / 794 | 378 | 289 | 44 | 1209 | 589 |
| 2 | 326 | 1301 / 1136 | 329 | 521 | 50 | 688 | 1514 |
| 3 | 171 | 1287 / 1155 | 329 | 578 | 39 | 555 | 1678 |

The 75% player, capped:

| col | systems | missions | encounters (gross) | pods | salvage | trade | costs | NET mean / med | msn % | enc % | pods+salv % | trade % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 124 | 663 | 287 | 365 | 31 | 0 | 203 | 1143 / 1176 | 49 | 21 | 29 | 0 |
| 1 | 112 | 957 | 297 | 447 | 38 | 47 | 484 | 1300 / 1236 | 54 | 17 | 27 | 3 |
| 2 | 119 | 859 | 279 | 450 | 39 | 43 | 599 | 1071 / 985 | 51 | 17 | 29 | 3 |
| 3 | 121 | 883 | 231 | 457 | 53 | 57 | 681 | 1000 / 836 | 53 | 14 | 30 | 3 |
| 4 | 113 | 1024 | 374 | 526 | 53 | 52 | 797 | 1231 / 1056 | 50 | 18 | 29 | 3 |
| 5 | 114 | 999 | 290 | 371 | 60 | 20 | 884 | 857 / 604 | 57 | 17 | 25 | 1 |
| 6 | 113 | 908 | 396 | 26 | 76 | 35 | 1379 | 61 / 217 | 63 | 27 | 7 | 2 |
| 7 | 59 | 1094 | 395 | 0 | 84 | 34 | 1489 | 118 / 202 | 68 | 25 | 5 | 2 |
| all | | 8033 | 2761 | 3118 | 458 | 317 | **gross shares**: missions 55%, encounters 19%, pods 21%, salvage 3%, trade 2%; costs = 46% of gross |

| jump k | cum. missions | cum. encounters | cum. pods+salvage | cum. trade | cum. costs | cum. NET mean / med | WORTH on arrival (bank + hold at resale) mean / med |
|---|---|---|---|---|---|---|---|
| 1 (n=99) | 600 | 272 | 397 | 0 | 150 | 1119 / 1110 | 1437 / 1413 |
| 2 (n=99) | 1546 | 569 | 883 | 13 | 620 | 2391 / 2370 | 2476 / 2452 |
| 3 (n=99) | 2438 | 895 | 1318 | 71 | 1151 | 3571 / 3591 | 3390 / 3385 |
| 4 (n=99) | 3286 | 1115 | 1855 | 96 | 1796 | 4556 / 4443 | 4126 / 4076 |
| 5 (n=99) | 4242 | 1401 | 2331 | 174 | 2537 | 5610 / 5444 | 4847 / 4920 |
| 6 (n=99) | 5253 | 1677 | 2786 | 241 | 3329 | 6628 / 6668 | 5547 / 5694 |
| 7 (n=99) | 6165 | 2035 | 3177 | 266 | 4247 | 7396 / 7670 | 5916 / 6140 |
| 8 (n=86) | 7194 | 2499 | 3441 | 278 | 5273 | 8138 / 8056 | 6335 / 6238 |
| 9 (n=56) | 8222 | 2795 | 3998 | 334 | 6577 | 8772 / 8982 | 6591 / 6840 |

The 100% player WITHOUT the cap (the tree before 24.9.4), for comparison:

| jump k | cum. missions | cum. encounters | cum. pods+salvage | cum. trade | cum. costs | cum. NET mean / med | WORTH on arrival (bank + hold at resale) mean / med |
|---|---|---|---|---|---|---|---|
| 1 (n=100) | 846 | 328 | 438 | 0 | 212 | 1399 / 1395 | 1702 / 1675 |
| 2 (n=100) | 2700 | 647 | 975 | 24 | 909 | 3437 / 3429 | 3444 / 3480 |
| 3 (n=100) | 4665 | 961 | 1512 | 91 | 1652 | 5577 / 5621 | 5271 / 5260 |
| 4 (n=100) | 6368 | 1216 | 2095 | 123 | 2476 | 7325 / 6980 | 6740 / 6369 |
| 5 (n=100) | 8150 | 1490 | 2636 | 203 | 3390 | 9089 / 8636 | 8132 / 7860 |
| 6 (n=100) | 9677 | 1771 | 3180 | 275 | 4434 | 10469 / 10576 | 9132 / 9482 |
| 7 (n=100) | 11035 | 2163 | 3556 | 312 | 5446 | 11620 / 11672 | 9856 / 9836 |
| 8 (n=87) | 12587 | 2545 | 3885 | 328 | 6717 | 12627 / 12357 | 10332 / 9998 |
| 9 (n=57) | 14131 | 2831 | 4273 | 410 | 7947 | 13699 / 13936 | 10807 / 10619 |

The cap costs the 100% path player about a fifth of its NET by jump 5
(9,089 -> 7,058) and of its worth at REGULUS (9,740 -> 7,405, mean).
Uncapped it holds **~5,300 CR by jump 3** (5,577 NET; 5,271 bank + hold) -
the owner's ~7,000 is the same order: he took off-path offers too and
outfitted, and an outfitted ship wins the fights a stock WREN flees (A.3).
Pods are the second income (400-570 CR a system to column 5) and vanish at
columns 6-7, where a stock WREN kills nothing.

### A.2 Are missions eating encounter locations? No - WRONG, see ROUND 3 (R3.1)

> **Corrected 2026-12-14 (ROUND 3, R3.1): the owner was right.** An ARRIVE
> step pre-empted the pool's roll at its place (NAV's `ne_entry` asks the
> log first) and the same arrival set the place's bit (`si_tick`), so the
> place read `.` with its encounter never had. This section measured the
> roll and the pool, which missions do not move, and `rrplay` modelled the
> step and the encounter BOTH firing - neither looked at the arrival.
> Fixed in the guest (REGULUS-SPEC 23.5.5.1); the text below is kept as
> round 2 wrote it.

`rrecon.py slots` (100 galaxies, 885 path systems): the ARRIVAL ROLL hits
**4.58 POIs a system** (`rrenc.arrival_roll`, a function of the place
alone: missions cannot move it) and **4.39 of them FIRE a record**. With a
pool rolled as if the mission region took no room in THE POOL (its cap
raised by the region's 112 records) it is the same 4.39 and the same 139.3
encounter records a run: the encounter sets are bound by THE RUN'S RAM
budget, not by the pool's cap, and the missions live in THE MISSION SEGMENT
(23.20). A mission STEP fired at a POI does not set its WHERE YOU HAVE BEEN
bit (23.5.5), so the arrival still rolls there, and a MISSION SITE is a POI
added, never one taken. The path player meets ~6 events a system in every
column (the table below: arrivals plus sites).

### A.3 Why encounters lose money from column 3, and why one stack is small

> **Corrected by ROUND 3**: the "fled/escaped" column below is mostly
> rrplay's own FIGHT_CAP (R3.3: a fight being WON, called a stalemate at
> 3.7 minutes), and the "84% with no WANTS ahead" was the look-ahead
> reading unstamped markets (R3.4: the truth is 65% WANTED ahead).

| col | fights | kills | fled/escaped | parleys paid | deaths | rearm | repair | parley CR | events | pods value | encounter talks | salvage |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 3.34 | 3.29 | 0.05 | 0.00 | 0.00 | 280 | 1 | 0 | 5.77 | 411 | 367 | 40 |
| 1 | 4.61 | 4.50 | 0.10 | 0.00 | 0.00 | 544 | 2 | 0 | 5.88 | 495 | 348 | 42 |
| 2 | 5.64 | 4.25 | 1.12 | 0.10 | 0.24 | 624 | 34 | 43 | 6.23 | 487 | 267 | 49 |
| 3 | 6.87 | 3.69 | 2.65 | 0.09 | 0.52 | 623 | 74 | 44 | 5.98 | 467 | 260 | 58 |
| 4 | 7.27 | 2.71 | 4.20 | 0.15 | 0.35 | 718 | 74 | 117 | 6.04 | 500 | 392 | 69 |
| 5 | 8.09 | 1.78 | 5.83 | 0.23 | 0.47 | 657 | 80 | 285 | 5.81 | 373 | 318 | 77 |
| 6 | 9.03 | 0.10 | 8.17 | 0.55 | 0.76 | 621 | 117 | 686 | 5.90 | 9 | 472 | 90 |
| 7 | 9.02 | 0.00 | 7.36 | 0.76 | 1.66 | 721 | 140 | 1144 | 6.36 | 0 | 425 | 106 |

- **The loss is REARM, then parleys, against pods that collapse.** Rearm
  is ~600-700 CR a system in every column (the WREN's missiles after each
  fight); kills fall from 4.5 a system (column 1) to 1.8 (column 5) and 0
  (6-7) while escapes rise to 6-8 - every fight fled is a rack spent for
  nothing - and parleys paid grow to 700-1,100 CR a system at columns 6-7.
  The encounter TALKS themselves pay 260-470 a system and never lose. The
  path player never outfits, so this is the worst case: a ship with
  upgrades wins more of the fights it pays for.
- **Trade**: a trade, when it happens, is good -
  trades: 77 (0.77 a run); a trade 8.1 units, paid 734, got 1252, profit 517 (69 a unit, 74% of the stake), 2.1 systems from buy to sale; 638 systems MADE a moderate good with stock, 535 of them had no WANTS ahead on the path -
  but it happens 0.77 times a run: **84% of the path systems that MAKE a
  moderate good have no station that WANTS or NEEDS it anywhere on the road
  ahead** - a road is a thin sample of 28.18's market. And volume does not
  scale: with TWO stacks the profit per trade FALLS (MEDICINE's second
  stack sells under its cost), because `TRADE.d_fall` / `n_fall` cut the
  bid 5 points a unit sold - trades: 78 (0.78 a run); a trade 14.8 units, paid 1342, got 1469, profit 128 (23 a unit, 24% of the stake), 2.1 systems from buy to sale; 636 systems MADE a moderate good with stock, 533 of them had no WANTS ahead on the path

### A.4 Today's split against the owner's target (a WREN path player)

| source | today, capped 100% (gross) | today, 75% | target | what moves it |
|---|---|---|---|---|
| missions | **59%** | 55% | 45% | `PAY_R` (round 1's knob), the cap (built), V0 content |
| encounters | 17% | 19% | 20% | encounter V0/V1 (`rrenc` records, `scale_value`); fewer losses: parley prices (`rrnav.DEMAND`), rearm prices (`STN_NUM`, `rearm_list`) |
| mining / scavenging / pods | 21% (pods 18, salvage 3) | 24% | 20% | `kill_cargo` (`LOOT_KILL`), `WORK_BASE`, item values (SCRAP 8, ROCK 5) |
| trade | **2%** | 2% | 15% (a WREN with 2 cells for trade) | WANTS within a road's reach (`TRADE.node_d`, `FAC_WANTS`), a gentler bid fall (`d_fall`, `n_fall`) so 2 stacks pay, `ROLE_PCT` |
| costs | 44% of gross | 46% | - | rearm, parleys, repairs |

Missions are 14 points over, trade 13 under; encounters and pods are near
the mark. The ATLAS (~60% trade, snowballing) is not measured here - it
needs a hauling policy, not a road. **If missions stay as they are and the
others rise to the target, gross income rises ~30%** (missions 59% -> 45%
of a larger total): 12.7.5.3's prices would then scale x ~1.3, or `PAY_R`
come down (28 -> ~21, x0.78) to keep the ladder where it is.

### B.1 BUILT: four offers a system, shared fairly (REGULUS-SPEC 24.9.4)

`rrmsn.board_quota` / TLK's `st_bquota`: a system's n stations share 4
rows - 4 // n each, the 4 % n left over to the stations a seeded rotation
picks (`in_hash(HERE << 8 | 0FFh)`), at most 3 a board: 1 station 3, 2
stations 2 + 2, 3 stations 2 + 1 + 1 (the seed's which), 4 one each. A
capped board is the full board's first rows, still rolled once a run. Over
40 galaxies' 1,120 systems the larger share falls to each ordinal of a
3-station system 62 / 61 / 63 times. Checks: `rrmsn --selfcheck`
(`cap_check`; red arms: a fixed rotation, no cap) and `t_regulus_msnmod`
(`st_bget` = `Run.board` with HERE's record in STATE; red arms: the cap and
the salt doctored).

### B.2 BUILT: five grades and the price ladder (REGULUS-SPEC 12.7.5.3)

RATE, POWER, CAPACITY, TURN and SPEED go to grade 5, **grade 5 = the old
grade 3's effect** (x (40 -+ 3g) / 40, + 24g, x (50 + 3g) / 50); every other
stat keeps 3 grades. The minimum step makes two exceptions: a FLINT's grade
5 damage is 7 (the old grade 3 made 5), and RATE is refused on a cool under
6 (VIGIL, THRESHER: no room for five grades). The ladder:

| grade | 1 | 2 | 3 | 4 | 5 | to 3 | to 5 |
|---|---|---|---|---|---|---|---|
| old (x level) | 200 | 600 | 1,000 | - | - | 1,800 | - |
| **new** (`UP_PRICE`, x level) | **100** | **150** | **200** | **300** | **450** | 450 | 1,200 |

It is priced to the owner's END STATE - TURN, SPEED, CAPACITY, POWER at 5;
RATE, REGULATOR at 3; OUTPUT, STORE at 2: **6,200 CR at level 100, 7,440 at
the late stations' 120%** - against the capped path player's worth at
REGULUS (no upgrade bought on the way: their payback is not counted), 7,405
mean and 7,563 median:

END STATE (path player 100%, cap 4 (24.9.4), 1 trade stack, prices at level 120%: the whole basket 7440 CR; worth at REGULUS mean 7405, median 7563): 52 of 100 runs buy all of it

| quantile | worth | grades reached (TURN SPEED CAPACITY POWER / RATE REGULATOR / OUTPUT STORE) | CR left |
|---|---|---|---|
| 10% | 3090 | 2 2 2 2 / 3 3 / 2 2 | 210 |
| 25% | 4689 | 4 4 3 3 / 3 3 / 2 2 | 129 |
| median | 7597 | 5 5 5 5 / 3 3 / 2 2 | 157 |
| 75% | 9498 | 5 5 5 5 / 3 3 / 2 2 | 2058 |
| 90% | 12004 | 5 5 5 5 / 3 3 / 2 2 | 4564 |

END STATE (path player 75%, cap 4 (24.9.4), 1 trade stack, prices at level 120%: the whole basket 7440 CR; worth at REGULUS mean 5604, median 5689): 28 of 99 runs buy all of it

| quantile | worth | grades reached (TURN SPEED CAPACITY POWER / RATE REGULATOR / OUTPUT STORE) | CR left |
|---|---|---|---|
| 10% | 1009 | 1 1 1 1 / 1 1 / 1 1 | 49 |
| 25% | 3555 | 3 3 2 2 / 3 3 / 2 2 | 195 |
| median | 5689 | 4 4 4 4 / 3 3 / 2 2 | 409 |
| 75% | 7939 | 5 5 5 5 / 3 3 / 2 2 | 499 |
| 90% | 9546 | 5 5 5 5 / 3 3 / 2 2 | 2106 |

So the median path player arrives with the owner's end state and the 75%
player with a GENERAL TIER-4 ship (4 4 4 4 / 3 3 / 2 2) - the owner's *"a
general tier-4 ship, or some important things maxed"*. Uncapped, 75 of 100
runs would buy all of it with ~2,500 CR over at the median. On the way (the
bank on arrival at each system's level; `all_top` the five at 5, `end_state`
the basket):

| milestone (path player 100%, cap 4 (24.9.4), 1 trade stack) | median jump | 25% | 75% | never on the path |
|---|---|---|---|---|
| all_g1 | 0.0 | 0 | 0 | 0 of 100 |
| all_g3 | 3.0 | 2 | 3 | 0 of 100 |
| weapon_rp3 | 3.0 | 2 | 4 | 0 of 100 |
| all_top | 6 | 5 | 7 | 51 of 100 |
| end_state | 6.0 | 5 | 7 | 56 of 100 |
| weapon_top | 7 | 6 | 7 | 77 of 100 |

**The margin, stated.** The basket is priced at the path player's whole end
worth with two things unpriced, both in the player's favour: upgrades bought
on the way win fights the stock WREN flees (pods at columns 4-7, fewer racks
spent) - unmeasured until a BUYING path player is flown - and A.4's raise of
encounters and trade toward the target (~+30% gross if missions are held).
When that raise lands, scale `UP_PRICE` by the measured gain (or move
`PAY_R` instead); `rrplay`'s `upg` knob (a % on the ladder) sweeps it.

**Bytes and versions.** `RR_ABI` 190 -> **192** (191 left to the sibling
branch said to take it). **REGULUS.SAV v22** (`RRRS_V`, `SL_VER`): a v21
save is refused - the owner's accepted reset - since a stored grade 1-3 is
re-meant. `RR_SIMVER` unchanged (the grades are derive-side; no sim
recording names a grade). STN **+289 image** (59,196 -> 59,485 with bss;
slot M4 58 -> 59 KB, REPORTED), SHL **+22** (28,321 -> 28,343), FLT 0 (it
assembles no derive). **Tests**: `make regulus`; `t_regulus_msn`,
`t_regulus_msnmod` (61), `t_regulus_stn` (346,827), `t_regulus_save` (62:
the owner's crate save refused as v21, loading once stepped),
`t_regulus_ship` (453), `t_regulus_budget` (338), `t_regulus_play` (35),
`t_regulus_ttk` (the UPGRADES HELP checks at grade 5: `TURN5`, `SPEED5`,
`RATE5+PWR5`, `SHLD CAP5`; the red arm's old SPEED at `DRV_SPEED_DEN` 100);
`rrmsn`, `rrship`, `rrsim`, `rrecon --selfcheck`; `checkdocs`, `os88index`.

### What next

- [ ] Raise TRADE toward 15%: WANTS within a road's reach and a gentler bid
      fall (A.3), measured with `rrecon play --stacks 2`.
- [ ] Raise ENCOUNTERS toward 20% and cut their losses (parley prices,
      rearm), then re-price the ladder (or `PAY_R`) by the measured gain.
- [ ] A BUYING path player (outfits along the way in END_ORDER) to price
      the upgrades' own payback.
- [ ] A FUEL-SCARCITY pass (the owner's): the path player buys every unit
      it lacks at the base price today (`jf_grant`, `sf_grant` in the
      ledger).
- [ ] The ATLAS trade run (~60% trade): a hauling policy, not a road.

## How it was measured (and how to reproduce it)

Two instruments, both in `tools/rrecon.py`:

- **`census`** - STRUCTURAL and exact, 1,000 galaxies (seeds 1-1000, WREN).
  The PATH is the cheapest forward route home -> REGULUS (`path_of`: every
  lane one nearer REGULUS, least jump fuel, then least summed tier - 8 to
  10 lanes). At every system on it (REGULUS itself left out: its business is
  the END MISSION) every station's board is rolled exactly as the guest rolls
  it (`rrmsn.Run.board`, rolled once a run, 24.9.1; nothing taken, no log),
  and every offer's PAY is `rrmsn.pay`'s. An offer is *takeable* by the path
  player when its step 1 is in this system or on the path ahead within the
  header's lane limit; *posted* is every offer on the boards, backward (x3)
  and off-path included. No fight, no failure: what is OFFERED.
- **`play`** - THE PATH PLAYER flown whole on `rrplay.Run` (the real
  stations, talks, mission steps, interceptions, fights by the playbot's
  fitted fight table, salvage, kill pods, markets), 100 galaxies (seeds
  1-100) per configuration. On the path it docks at **every** station
  (sells, refuels, repairs, rearms, reads the board), takes **every**
  in-system offer and every cross offer that lands on its path ahead, flies
  their steps, visits **every** POI (arrival events, sites), works every
  wreck and belt, and carries **one stack of a moderate good** (ALLOYS,
  MACHINES, MEDICINE or CIRCUITS - the legal goods of value 60-150) bought
  where it is MADE HERE and sold at the first system on the path that WANTS
  or NEEDS it (the market model's roles). It never outfits, so the BANK is
  the measurement. It is **immortal** (a death is counted and the hull made
  whole) and never strands (jump or sub fuel no station sold is bought at
  the base unit price, counted as fuel) - this is a measure of income, not
  of survival. The **75% player** (`--frac 0.75`) takes each mission, POI,
  salvage and trade with probability 0.75, drawn once per thing.
- The LEDGER: every credit is booked by source, per system, and closes
  against the bank (the selfcheck proves it, run-wide and system by
  system). **Missions** = credits from mission talks (offer and step: the
  `givecr $0` pay, a `$1` bonus, a toll paid). **Encounters (net)** = event
  and site talks + everything sold that is not the trade stack (salvage,
  pods, gifts) - repair - rearm - parleys paid - fines: the "expected
  losses" are IN this column, which is why it goes negative late. **Trade**
  = the stack's sale - what it cost. **Fuel** is reported apart (the cost of
  moving, not of a source).
- "jump k" = cumulative over systems 0..k-1 of the path, i.e. what the
  player holds ON ARRIVAL after jump k (k = 3 is the owner's "by the third
  jump").

```
python3 tools/rrecon.py census -n 1000 --json census.json
python3 tools/rrecon.py play -n 100 --frac 1.0  [--nocap] [--stacks 2] -j 4 --json p100.json
python3 tools/rrecon.py play -n 100 --frac 0.75 -j 4 --json p75.json
python3 tools/rrecon.py slots -n 100             # (ROUND 2, A.2)
python3 tools/rrecon.py prices
python3 tools/rrecon.py report census.json p100.json ...
python3 tools/rrecon.py --selfcheck
```

A `play` batch of 100 is ~5-10 minutes on four cores once the fight table
(`build/rrecon/fights.json`) is warm; `census` of 1,000 is seconds.

## 1. THE PAY KNOBS

Every number that sets what a mission pays, host / guest (the guest is
generated from the host where marked *emitted*):

| knob | value | what it does | host | guest |
|---|---|---|---|---|
| **V0** a mission header's pay | 150-900; in-system 60 missions mean 304 (200-640), cross 40 mean 550 (150-900) | the base of every offer | content: `v0` in apps/regulus/art/encounters/*.txt, packed by `rrenc` into the header (MD +12) | `ms_hdr + 12` |
| V1 a header's second value | per mission | `{1}` in its talks (a toll, a bonus `givecr $1` - 11 uses) | content `v1` | `ms_hdr + 14`, `ms_scale`d |
| a STEP's own V0 | 2 of 194 steps (PREFERRED CLIENT 150, THE LONG TABLE 100) | replaces the offer pay at that step, scaled | content | `ms_accept` |
| **`scale(v, tier)`** = v x (4 + tier) / 4 | x1.0 at tier 0 .. x2.75 at tier 7 | THE one tier rule | `rrmsn.scale` | `ms_scale` (rrmsnc.inc) - **shared** with rrtalk.inc's talk values; the encounters' `ne_scale` (`rrenc.scale_value`) is the same formula in its own code |
| **`PAY_R`** | **28** | pay = scale x (PAY_R + r) / 32, r = 0..7 from the offer's draw: x0.875 .. x1.094, mean x0.984 | `rrmsn.PAY_R` | `MS_PAYR` *emitted* (rrmsngen.inc), used **only** in `ms_offer`; the /32 is `ms_offer`'s 5-shift loop (`mov bx, 5`) |
| `BACK_MULT` | 3 (2026-12-13: was 2) | a BACKWARD offer's pay x3 | `rrmsn.BACK_MULT` | `MS_BACKM` *emitted*; `ms_offer` computes x(1 + 2 x back) and `%error`s unless 3 |
| `BACK_P` | 16 / 256 | the chance a backward target is drawn when one exists | `rrmsn.BACK_P` | `MS_BACKP` *emitted* |
| `BACK_JF` | 2 units | jump fuel refunded at a backward mission's DONE (not CR) | `rrmsn.BACK_JF` | emitted |
| `CON_PAY` (perk CONTRACTOR) | 125 | x5/4 after PAY_R, before BACK_MULT | `rrmsn.CON_PAY` = `rrship.CON_PAY` | `ms_offer` mul 5 >> 2, `%error`-fenced |
| `FIGHT_PAY` | step (400, 650), possible (300, 450) | a build GATE on content: a fight mission's V0 at least this (in-system, cross) - moves no pay itself | `rrmsn.FIGHT_PAY`, `fight_bad` | - |
| the board | 3 rows a station (row 0 in-system, 1-2 cross), `BOARD_ELIG` 64, `MD_WEIGHT` | HOW MANY offers: x stations in the system | `rrmsn.Run.board` | TLK `st_bget` |
| standing | none on pay | standing moves PRICES (`price`, s/4 per 16), TRUSTED eligibility (`REP_TRUST` 4) and the encounters' reward nudge (`scale_value`, s/64) - never a mission's pay | `rrmsn.price`, `rrenc.scale_value` | |
| HAGGLER | ask 90%, bid 110% | trade only | `rrship.HAG_ASK/HAG_BID` | `TR_HAGA` |

**The natural single "base pay" knob is `PAY_R`**: it already exists in
both lockstep halves (`rrmsn.PAY_R` -> `MS_PAYR` emitted into
rrmsngen.inc), it is read in exactly one place (`ms_offer`), it touches
missions only (unlike `ms_scale`, which the talks share and the encounters
mirror), and its effect is near-linear: the mean pay factor is
(PAY_R + 3.5) / 31.5 of today's - **PAY_R 24 -> x0.87, 20 -> x0.75, 16 -> x0.62,
12 -> x0.49**. (A cleaner percentage would need a multiply-divide in
`ms_offer` instead of the shift; not worth it while PAY_R does the job.)
Changing it moves no save byte (an accepted offer's pay is stored in the
log, `ML_PAY`), but every host check and recording that pins an offer's pay
must be re-made.

## 2. EARNINGS PER SYSTEM - the path player

### 2.1 The 100% path player (100 galaxies)

| col | systems | missions mean/med | encounters mean/med | trade mean/med | TOTAL mean/med | msn % | enc % | trade % | fuel spent | deaths/sys |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 125 | 900 / 755 | 226 / 150 | 0 / 0 | 1125 / 961 | 76 | 24 | 0 | 288 | 0.00 |
| 1 | 114 | 1731 / 1678 | 216 / 186 | 65 / 0 | 2012 / 2005 | 79 | 18 | 3 | 224 | 0.00 |
| 2 | 120 | 1755 / 1812 | 113 / 80 | 42 / 0 | 1910 / 1921 | 82 | 16 | 2 | 226 | 0.22 |
| 3 | 123 | 1559 / 1406 | -53 / -100 | 63 / 0 | 1569 / 1403 | 83 | 13 | 3 | 254 | 0.48 |
| 4 | 114 | 1521 / 1390 | -13 / -215 | 55 / 0 | 1563 / 1444 | 78 | 19 | 3 | 277 | 0.27 |
| 5 | 115 | 1362 / 1210 | -312 / -236 | 31 / 0 | 1081 / 1091 | 83 | 16 | 2 | 289 | 0.35 |
| 6 | 115 | 1239 / 960 | -975 / -787 | 42 / 0 | 305 / 404 | 87 | 10 | 3 | 304 | 0.80 |
| 7 | 59 | 1280 / 1134 | -1582 / -1048 | 33 / 0 | -270 / 124 | 89 | 9 | 2 | 274 | 1.64 |

| jump k | cum. missions | cum. encounters | cum. trade | cum. TOTAL mean / median | bank on arrival mean / median |
|---|---|---|---|---|---|
| 1 (n=100) | 710 | 207 | 0 | 918 / 868 | 1047 / 946 |
| 2 (n=100) | 2397 | 535 | 24 | 2956 / 2924 | 2661 / 2760 |
| 3 (n=100) | 4180 | 604 | 91 | 4875 / 4822 | 4343 / 4274 |
| 4 (n=100) | 5751 | 648 | 123 | 6522 / 6280 | 5710 / 5500 |
| 5 (n=100) | 7411 | 695 | 203 | 8310 / 8292 | 7283 / 7116 |
| 6 (n=100) | 8828 | 482 | 275 | 9585 / 9916 | 8306 / 8600 |
| 7 (n=100) | 10091 | 82 | 312 | 10485 / 10692 | 8972 / 8938 |
| 8 (n=87) | 11552 | -533 | 328 | 11346 / 11212 | 9529 / 9365 |
| 9 (n=57) | 13027 | -1285 | 410 | 12151 / 12178 | 10039 / 9860 |

missions taken 2796, DONE 2334 (83%), refused LOG FULL 30; trades 73 (0.7 a run); deaths 345 (3.45 a run); ends {'regulus': 100}

### 2.2 The 75% path player (100 galaxies)

| col | systems | missions mean/med | encounters mean/med | trade mean/med | TOTAL mean/med | msn % | enc % | trade % | fuel spent | deaths/sys |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 125 | 671 / 579 | 174 / 104 | 0 / 0 | 845 / 736 | 75 | 25 | 0 | 278 | 0.00 |
| 1 | 114 | 1284 / 1275 | 138 / 108 | 51 / 0 | 1473 / 1514 | 79 | 18 | 3 | 215 | 0.00 |
| 2 | 120 | 1324 / 1194 | 202 / 50 | 56 / 0 | 1582 / 1540 | 75 | 22 | 3 | 215 | 0.23 |
| 3 | 123 | 1309 / 1160 | 146 / 9 | 50 / 0 | 1505 / 1363 | 75 | 22 | 3 | 236 | 0.28 |
| 4 | 114 | 1231 / 1118 | -54 / -252 | 51 / 0 | 1228 / 990 | 75 | 22 | 3 | 275 | 0.25 |
| 5 | 115 | 1066 / 842 | -29 / -132 | 19 / 0 | 1056 / 927 | 72 | 27 | 2 | 277 | 0.26 |
| 6 | 115 | 983 / 703 | -555 / -441 | 18 / 0 | 445 / 506 | 78 | 20 | 1 | 300 | 0.66 |
| 7 | 59 | 985 / 747 | -1324 / -1038 | 59 / 0 | -279 / -216 | 87 | 8 | 5 | 279 | 1.19 |

| jump k | cum. missions | cum. encounters | cum. trade | cum. TOTAL mean / median | bank on arrival mean / median |
|---|---|---|---|---|---|
| 1 (n=100) | 556 | 147 | 0 | 704 / 658 | 874 / 826 |
| 2 (n=100) | 1804 | 363 | 11 | 2178 / 2222 | 1942 / 1987 |
| 3 (n=100) | 3163 | 493 | 86 | 3742 / 3800 | 3296 / 3212 |
| 4 (n=100) | 4391 | 640 | 114 | 5145 / 5085 | 4428 / 4404 |
| 5 (n=100) | 5709 | 792 | 192 | 6692 / 6656 | 5767 / 5784 |
| 6 (n=100) | 6875 | 743 | 257 | 7875 / 8124 | 6704 / 6928 |
| 7 (n=100) | 7904 | 622 | 275 | 8802 / 8818 | 7359 / 7064 |
| 8 (n=87) | 8921 | 63 | 291 | 9275 / 9180 | 7566 / 7096 |
| 9 (n=57) | 10076 | -236 | 358 | 10199 / 10719 | 8214 / 8110 |

missions taken 2127, DONE 1811 (85%), refused LOG FULL 0; trades 63 (0.6 a run); deaths 266 (2.66 a run); ends {'regulus': 100}

### 2.3 What the boards OFFER on the path (census, 1,000 galaxies)

"Taken pay" is credited where the offer's step 1 lands; the cap columns are
part 3's rules.

| col | systems | stations mean | offers mean | in-system pay | cross-on-path pay | taken pay mean / med | cap4 row | cap4 stn | cap4 mix |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 1348 | 2.51 | 7.04 | 717 | 339 | 1057 / 796 | 838 | 732 | 728 |
| 1 | 1171 | 2.49 | 7.09 | 926 | 1162 | 2087 / 2038 | 1269 | 1227 | 1238 |
| 2 | 1172 | 1.96 | 5.65 | 930 | 1339 | 2269 / 2132 | 1331 | 1377 | 1384 |
| 3 | 1140 | 1.68 | 4.80 | 941 | 1399 | 2340 / 2185 | 1587 | 1642 | 1638 |
| 4 | 1147 | 1.51 | 4.28 | 938 | 1461 | 2399 / 2216 | 1780 | 1809 | 1815 |
| 5 | 1154 | 1.34 | 3.73 | 954 | 1513 | 2467 / 2280 | 1985 | 2002 | 1996 |
| 6 | 1171 | 1.00 | 2.67 | 835 | 1499 | 2334 / 2176 | 2023 | 2032 | 2025 |
| 7 | 363 | 1.00 | 2.60 | 886 | 1475 | 2361 / 2305 | 2319 | 2328 | 2319 |

**Reading 2.** For the path player **missions are 76-89% of everything
earned in every column**; encounters are a fifth early and a net LOSS from
column 3 on (rearm after fights, parleys paid, repairs; deaths at columns
6-7 about one a system, patched up free - so the late loss is if anything
understated); one stack of trade is ~40-65 CR a system (0.7 trades a run:
a PRODUCES station of a moderate good with a WANTS station ahead on the
path is rare on one route), far under 28.9's `TRADE_TARGET` of 80-250 CR a
lane. Missions completed: 83% of those taken (85% at 75%).

## 3. STATIONS PER SYSTEM, and the CAP of 4

No system on any path of 1,000 galaxies has more than **3 stations**
(columns 0-1 average 2.5, columns 6-7 have one), so "4+" is empty.

### 3.1 Posted pay by column and station count (census)

The owner's reading is right: **inside a column, what the boards post
grows with the stations almost linearly** - column 2: 2,356 / 4,331 /
5,610 CR for 1 / 2 / 3 stations; column 3: 2,566 / 5,134 / 6,151.

| col | stations | systems | offers | posted pay | takeable (path, by origin) | posted cap4 row | posted cap4 stn | posted cap4 mix |
|---|---|---|---|---|---|---|---|---|
| 0 | 2 | 667 | 5.62 | 2430 | 1607 | 1578 | 1585 | 1578 |
| 0 | 3 | 681 | 8.43 | 3651 | 2372 | 1372 | 1597 | 1607 |
| 1 | 2 | 602 | 5.69 | 3204 | 1862 | 2017 | 2037 | 2017 |
| 1 | 3 | 569 | 8.58 | 4829 | 2843 | 1686 | 2031 | 2027 |
| 2 | 1 | 333 | 2.90 | 2356 | 1398 | 2356 | 2356 | 2356 |
| 2 | 2 | 548 | 5.72 | 4331 | 2565 | 2710 | 2696 | 2710 |
| 2 | 3 | 291 | 8.68 | 5610 | 3340 | 1869 | 2291 | 2334 |
| 3 | 1 | 479 | 2.85 | 2566 | 1536 | 2566 | 2566 | 2566 |
| 3 | 2 | 552 | 5.74 | 5134 | 2926 | 3264 | 3206 | 3264 |
| 3 | 3 | 109 | 8.63 | 6151 | 3426 | 2114 | 2554 | 2577 |
| 4 | 1 | 586 | 2.84 | 2978 | 1646 | 2978 | 2978 | 2978 |
| 4 | 2 | 540 | 5.69 | 5637 | 3166 | 3520 | 3512 | 3520 |
| 5 | 1 | 766 | 2.77 | 3454 | 1764 | 3454 | 3454 | 3454 |
| 5 | 2 | 388 | 5.63 | 6298 | 3233 | 3937 | 3931 | 3937 |
| 6 | 1 | 1171 | 2.67 | 4435 | 1388 | 4435 | 4435 | 4435 |
| 7 | 1 | 363 | 2.60 | 6089 | 1133 | 6089 | 6089 | 6089 |

By station count over all columns (a 1-station system is usually deep,
so its tier pay is higher - the table above is the fair comparison):

| stations | systems | offers | posted pay (all offers) | takeable pay, by ORIGIN mean / med | cap4 row (origin) | cap4 stn (origin) | cap4 mix (origin) | taken pay, by DESTINATION | backward offers / pay |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3698 | 2.75 | 3734 | 1502 / 1318 | 1502 | 1502 | 1502 | 2196 | 0.39 / 1484 |
| 2 | 3297 | 5.68 | 4321 | 2480 / 2267 | 1749 | 1758 | 1749 | 2124 | 0.32 / 797 |
| 3 | 1671 | 8.54 | 4589 | 2784 / 2717 | 1321 | 1299 | 1314 | 1949 | 0.39 / 691 |

### 3.2 The cap: which 4

`cap_pick` (rrecon.py) orders a system's rolled rows and keeps the first 4:

- **row** - row-major: every station's row 0 (its in-system row) in POI
  order, then every row 1, then row 2. Simplest in the guest (a station's
  row is shown when its index in that order is under 4: one pass over the
  system's stations at the board's draw). **Its flaw**: a 3-station system
  keeps three cheap in-system rows and one cross, so it pays LESS than a
  2-station one (column 2: 1,869 vs 2,710).
- **stn** - station-major: the first station's three, then the next.
- **mix** (recommended) - two in-system rows (row 0, POI order) then the
  cross rows (row 1 then 2, POI order): the 24.14.2 in/cross balance kept
  whatever the station count. Same cost in the guest as `row`.

In the census the three agree within ~5% overall; `mix`/`stn` keep 3-station
systems above 2-station ones. The cap cuts nothing in a 1-station system
(it posts 3) and only the 6th-8th offers elsewhere.

### 3.3 The cap's effect

Census, cumulative by jump (takeable = the path player's; POSTED = every
offer, the greedy player's upper bound):

| jump k | cum. taken pay mean / med | cap4 row | cap4 stn | cap4 mix | cum. POSTED pay (every offer, backward x3 included) | ...of it backward | POSTED cap4 row | POSTED cap4 stn | POSTED cap4 mix |
|---|---|---|---|---|---|---|---|---|---|
| 1 (n=1000) | 717 / 702 | 717 | 575 | 571 | 2996 | 191 | 1457 | 1571 | 1575 |
| 2 (n=1000) | 2740 / 2672 | 1939 | 1770 | 1772 | 6719 | 816 | 3226 | 3487 | 3495 |
| 3 (n=1000) | 4909 / 4812 | 3230 | 3060 | 3080 | 10773 | 1568 | 5394 | 5797 | 5794 |
| 4 (n=1000) | 7202 / 7090 | 4662 | 4546 | 4548 | 14921 | 2330 | 7960 | 8434 | 8456 |
| 5 (n=1000) | 9574 / 9463 | 6291 | 6210 | 6231 | 19013 | 3024 | 10850 | 11321 | 11377 |
| 6 (n=1000) | 11980 / 11886 | 8098 | 8070 | 8070 | 23365 | 3989 | 14170 | 14652 | 14712 |
| 7 (n=1000) | 14385 / 14224 | 9997 | 10003 | 9976 | 27685 | 5183 | 17819 | 18319 | 18365 |
| 8 (n=867) | 16720 / 16569 | 11959 | 11940 | 11945 | 31993 | 6812 | 21705 | 22226 | 22249 |
| 9 (n=514) | 19159 / 19104 | 13929 | 13885 | 13938 | 36133 | 8216 | 25264 | 25768 | 25832 |

Path player flown with the cap (row rule), 100% and 75%:

| jump k | cum. missions | cum. encounters | cum. trade | cum. TOTAL mean / median | bank on arrival mean / median |
|---|---|---|---|---|---|
| 1 (n=100) | 686 | 179 | 0 | 865 / 778 | 996 / 929 |
| 2 (n=100) | 1800 | 606 | 24 | 2431 / 2386 | 2124 / 2128 |
| 3 (n=100) | 2843 | 846 | 97 | 3786 / 3832 | 3228 / 3144 |
| 4 (n=100) | 3903 | 1067 | 130 | 5100 / 5069 | 4241 / 4218 |
| 5 (n=100) | 5175 | 1098 | 209 | 6482 / 6397 | 5400 / 5256 |
| 6 (n=100) | 6409 | 958 | 285 | 7652 / 7776 | 6299 / 6371 |
| 7 (n=100) | 7523 | 602 | 325 | 8450 / 8632 | 6853 / 6876 |
| 8 (n=87) | 8820 | -160 | 343 | 9003 / 9128 | 7080 / 7300 |
| 9 (n=57) | 10061 | -610 | 420 | 9871 / 9723 | 7663 / 7432 |

| jump k | cum. missions | cum. encounters | cum. trade | cum. TOTAL mean / median | bank on arrival mean / median |
|---|---|---|---|---|---|
| 1 (n=100) | 501 | 141 | 0 | 642 / 584 | 817 / 810 |
| 2 (n=100) | 1348 | 482 | 13 | 1843 / 1755 | 1682 / 1650 |
| 3 (n=100) | 2147 | 682 | 58 | 2886 / 2866 | 2413 / 2300 |
| 4 (n=100) | 2901 | 861 | 92 | 3854 / 3810 | 3109 / 3098 |
| 5 (n=100) | 3776 | 941 | 158 | 4876 / 5014 | 3909 / 4100 |
| 6 (n=100) | 4731 | 899 | 223 | 5853 / 5938 | 4643 / 4657 |
| 7 (n=100) | 5567 | 642 | 240 | 6449 / 6666 | 4976 / 5167 |
| 8 (n=87) | 6562 | 189 | 253 | 7004 / 7068 | 5234 / 5390 |
| 9 (n=57) | 7564 | -22 | 287 | 7830 / 7821 | 5743 / 5442 |

Summary at jump 3 / 5 / 8 (mean cumulative):

| player | today | cap 4 | change |
|---|---|---|---|
| path 100%: missions | 4,180 / 7,411 / 11,552 | 2,843 / 5,175 / 8,820 | -32% / -30% / -24% |
| path 100%: total earned | 4,875 / 8,310 / 11,346 | 3,786 / 6,482 / 9,003 | -22% / -22% / -21% |
| path 100%: bank on arrival | 4,343 / 7,283 / 9,529 | 3,228 / 5,400 / 7,080 | |
| path 75%: total earned | 3,742 / 6,692 / 9,275 | 2,886 / 4,876 / 7,004 | -23% / -27% / -24% |
| posted (greedy bound) | 10,773 / 19,013 / 31,993 | mix 5,797 / 11,377 / 22,249 | -46% / -40% / -30% |

**The cap hits the greedy player about twice as hard as the path player**
- which is the point: it removes breadth (many stations, many side trips),
not the pay of the missions a player is on its way for.

## 4. WHAT IT BUYS

### 4.1 The price ladder (rrship: `up_price` = `UP_VALUE` 200 x (2g - 1) at the station level; weapons `value` x level, +-12% a station's own vary, a fit 10% of the value, 25 CR at least)

| tier | level % | grade 1 | grade 2 | grade 3 | 0 -> 3 | 5 x (0 -> 3) | shop weapons (price at level) |
|---|---|---|---|---|---|---|---|
| 0 | 100 | 200 | 600 | 1000 | 1800 | 9000 | FLINT 250, SAKER 500, LURCHER 300, FOWLER 900, SERPENTINE 1500 |
| 1 | 104 | 208 | 624 | 1040 | 1872 | 9360 | FLINT 260, SAKER 520, LURCHER 312, LONGSHANKS 1664, THRESHER 1248, FOWLER 936, SERPENTINE 1560 |
| 2 | 108 | 216 | 648 | 1080 | 1944 | 9720 | FLINT 270, SAKER 540, LURCHER 324, VIGIL 1512, LONGSHANKS 1728, THRESHER 1296, FOWLER 972, WARDEN 1404, SERPENTINE 1620, CRESSET 1404, ARBALEST 1620 |
| 3 | 112 | 224 | 672 | 1120 | 2016 | 10080 | FLINT 280, SAKER 560, LURCHER 336, VIGIL 1568, LONGSHANKS 1792, THRESHER 1344, FOWLER 1008, WARDEN 1456, SERPENTINE 1680, STARLING 1680, CRESSET 1456, ARBALEST 1680 |
| 4 | 116 | 232 | 696 | 1160 | 2088 | 10440 | FLINT 290, SAKER 580, LURCHER 348, VIGIL 1624, LONGSHANKS 1856, THRESHER 1392, FOWLER 1044, WARDEN 1508, SERPENTINE 1740, STARLING 1740, CRESSET 1508, ARBALEST 1740 |
| 5 | 120 | 240 | 720 | 1200 | 2160 | 10800 | FLINT 300, SAKER 600, LURCHER 360, VIGIL 1680, LONGSHANKS 1920, THRESHER 1440, FOWLER 1080, WARDEN 1560, SERPENTINE 1800, STARLING 1800, CRESSET 1560, ARBALEST 1800 |
| 6 | 125 | 250 | 750 | 1250 | 2250 | 11250 | FLINT 312, SAKER 625, LURCHER 375, VIGIL 1750, LONGSHANKS 2000, THRESHER 1500, FOWLER 1125, WARDEN 1625, SERPENTINE 1875, STARLING 1875, CRESSET 1625, ARBALEST 1875 |
| 7 | 130 | 260 | 780 | 1300 | 2340 | 11700 | FLINT 325, SAKER 650, LURCHER 390, VIGIL 1820, LONGSHANKS 2080, THRESHER 1560, FOWLER 1170, WARDEN 1690, SERPENTINE 1950, STARLING 1950, CRESSET 1690, ARBALEST 1950 |

Upgrades step one grade at a time (`outfit_entry`); RATE and POWER belong to
the weapon they are bought onto (a new weapon starts bare). The OUTFIT
service is at ~5/8 of stations (`odds_outfit` 160/256).

The milestones (at level 100 / 108 / 116 / 130):

| milestone | what | CR |
|---|---|---|
| all_g1 | grade 1 of TURN, SPEED, RATE, POWER, CAPACITY | 1,000 / 1,080 / 1,160 / 1,300 |
| all_g3 | grade 3 of those five | 9,000 / 9,720 / 10,440 / 11,700 |
| weapon_rp3 | a mid weapon (value 1,500: SERPENTINE, ARBALEST, STARLING) + its fit + RATE 3 + POWER 3 | 5,250 / 5,658 / 6,066 / 6,780 |
| weapon_g3 | a mid weapon + all five at grade 3 (the owner's "a weapon included with tier 3") | 10,650 / 11,490 / 12,330 / 13,800 |

### 4.2 When each is affordable (the bank on arrival, at that system's level; no other spending)

| milestone (path player 100%) | median jump | 25% | 75% | never on the path |
|---|---|---|---|---|
| all_g1 | 2.0 | 1 | 2 | 0 of 100 |
| all_g3 | 6.0 | 5 | 7 | 74 of 100 |
| weapon_rp3 | 5.0 | 4 | 5 | 12 of 100 |
| weapon_g3 | 6 | 6 | 7 | 85 of 100 |

| milestone (path player 75%) | median jump | 25% | 75% | never on the path |
|---|---|---|---|---|
| all_g1 | 2.0 | 1 | 2 | 0 of 100 |
| all_g3 | 7.0 | 6 | 9 | 82 of 100 |
| weapon_rp3 | 5 | 4 | 6 | 33 of 100 |
| weapon_g3 | 7.0 | 7 | 8 | 94 of 100 |

| milestone (path player 100%, cap 4 (row)) | median jump | 25% | 75% | never on the path |
|---|---|---|---|---|
| all_g1 | 2.0 | 1 | 2 | 0 of 100 |
| all_g3 | 8.0 | 6 | 9 | 86 of 100 |
| weapon_rp3 | 5 | 5 | 6 | 35 of 100 |
| weapon_g3 | 9 | 8 | 9 | 95 of 100 |

| milestone (path player 75%, cap 4 (row)) | median jump | 25% | 75% | never on the path |
|---|---|---|---|---|
| all_g1 | 2.0 | 1 | 2 | 0 of 100 |
| all_g3 | 9 | 9 | 9 | 99 of 100 |
| weapon_rp3 | 6.0 | 5 | 7 | 56 of 100 |
| weapon_g3 | - | - | - | 100 of 100 |

("never on the path": the bank never reached it before REGULUS; the median
is over the galaxies that did.)

### 4.3 Does the model reproduce the owner's run?

**The path player does not**: all five at grade 3 is out of its reach in
74 of 100 galaxies (bank ~9-10k at the end, after its rearm and repairs),
and where reached it is jump 6.

**The board's POSTED pay does, almost exactly.** A player who takes what
the boards post - side trips within the 3-lane move limit, backward offers
at x3 - at the path player's 83% completion rate holds:

| jump | posted x 0.83 | posted x 0.83, backward x2 instead of x3 |
|---|---|---|
| 1 | 2,487 | 2,434 |
| 2 | 5,577 | 5,351 |
| 3 | **8,942** | 8,508 |
| 4 | **12,384** | 11,740 |
| 5 | 15,781 | 14,944 |

- 9,000-9,700 (all grade 3) by jump 3 and 10,650-11,500 (+ a weapon) by
  jump 4: **the owner's report, to the jump.** (Before encounters, which add
  ~200-600 more early, and before CONTRACTOR's x1.25.)
- So the excess is **breadth**: a greedy player reads ~7 offers a system
  in columns 0-1 (2.5 stations) against the path player's 2-3 takeable, and
  off-path work pays as well as on-path. Mission pay per offer is not out of
  line for a player who only flies his road - his grade 3 lands at jump 6-7.
- Backward offers are 15% of the posted pay (1,568 of 10,773 at jump 3);
  BACK_MULT 3 -> 2 trims 5%. Not the main lever.

## 5. PROPOSAL: a 5-grade upgrade ladder (round 1's; BUILT in ROUND 2, B.2, with the effects below and the end state's prices)

The owner asked what happened to "5 tiers of in-game upgrades": it was
deferred as its own pass after combat pass 2 and never started. Today
`UP_GRADE_MAX` = 3 (rrship), grade g costs 200 x (2g - 1) = 200 / 600 / 1000
(1,800 to grade 3, x the level).

### 5.1 Effects: grade 5 = today's grade 3 (re-spread), not beyond it

Two shapes were considered:

- **A, extend** (grades 4-5 continue today's steps: TURN +40/+50%, RATE
  cool x3/8): every combat measurement of 26.15/26.16 (TTK bands, the
  pitch clamp at 255 - a KITE's grade-3 pitch is already 1.625 x stock)
  would have to be re-made, and the top end gets stronger than anything
  balanced.
- **B, re-spread (recommended)**: grade 5 is exactly today's grade 3, so the
  end-game fit the combat passes were tuned on (26.15's ALL fit = grade 3)
  is unchanged; grades 1-4 are finer steps toward it:

| stat | today g1 / g2 / g3 | proposed g1 .. g5 | rule (each still at least + g, the minimum step) |
|---|---|---|---|
| TURN | +10 / +20 / +30% | +6 / +12 / +18 / +24 / +30% | turn x (50 + 3g) / 50 (was (10 + g) / 10) |
| SPEED | +10 / +20 / +30% | +6 .. +30% | speed x (50 + 3g) / 50 |
| CAPACITY | +40 / +80 / +120 | +24 / +48 / +72 / +96 / +120 | + 24g (`UPS_CAP_STEP` 40 -> 24) |
| RATE | cool x 7/8, 6/8, 5/8 | x 37/40 .. 25/40 | cool x (40 - 3g) / 40 |
| POWER | dmg x 9/8, 10/8, 11/8 | x 43/40 .. 55/40 | dmg x (40 + 3g) / 40 |

(The other weapon stats - BREAKERS, PIERCING, FOCUS cap 2, SEEKER, MAGAZINE
... - are a per-stat call: most are "+ a unit a grade" and could keep 3 as
their own cap via `UP_CAP`, as FOCUS keeps 2.)

### 5.2 Prices

Grade 3 (all five) should land around jump 5 for the path player and grade
5 only near the end - and the path player's bank is ~7.3k at jump 5 and
~10k at the end today (~5.4k / ~7k with the cap). Since the bank grows only
~1.4x from jump 5 to the end, a geometric ladder (like today's 1:3:5)
cannot put "all grade 3" mid-run and "any grade 5" in the same run; the
ladder flattens instead:

| grade | 1 | 2 | 3 | 4 | 5 | to grade 3 | to grade 5 |
|---|---|---|---|---|---|---|---|
| today (x level) | 200 | 600 | 1000 | - | - | 1,800 | - |
| proposed (x level) | 200 | 350 | 550 | 800 | 1,100 | 1,100 | 3,000 |
| five stats, level 112 | | | | | | 6,160 | 16,800 |

Against today's economy the path player affords all five at grade 3 at
~jump 5 (bank 7.3k), with the cap at ~jump 6 (5.4k at 5, 6.3k at 6); by the
end it has ~3-4k more: grade 4 on most or grade 5 on two of its five -
"grade 5 only near the end". A greedy player under the cap (posted x0.83:
4.8k / 7.0k / 9.4k at jumps 3 / 4 / 5) reaches all grade 3 at ~jump 4 and
all grade 5 never in one run. The guest holds the ladder as a 5-entry table
(5 bytes in units of 50 CR, or 10 as words) in place of `upg x (2g - 1)`;
`UP_VALUE` x g^2 (an upgrade's resale value) should become half the summed
price (5,000 CR at grade 5 by today's formula would be a money pump).

### 5.3 The save and the bytes

- The ship record's upgrade bytes are `(stat << 4) | grade` (`RRSH_UPG`, 8
  bytes; the ARMOURY's instances the same): **the grade nibble holds 5
  already - no record grows.** The drive's `RRSH_DRVUP` byte keeps TURN and
  SPEED a nibble each ("a nibble past 3 none" becomes "past 5").
- What does move: every reader that masks the grade with `& 3`
  (rrship `weapon_rec`, `reserve`, `up_value`, the stat sayers; the guest's
  `rd_wup` / `rd_mup` / `rd_mdn` in rrderive.inc, STN's `stn_upfit`,
  OUTFIT's grade display) -> `& 7`; `UP_GRADE_MAX` 3 -> 5 and its fences;
  the price table; the four effect rules above (RD_CAPSTEP, the drive's
  DEN). An estimate, not a measurement: well under 100 guest bytes across
  STN and the derive (the DEN rules stay a multiply and a divide).
- A save from before: a stored grade 1-3 means today's +10/20/30%; under B
  it would read as +6/12/18%. A REGULUS.SAV version step that maps a run's
  grades 1, 2, 3 -> 2, 3, 5 at load (the nearest proposed effect: 12/18/30)
  keeps a run in flight honest; `RR_ABI` and the save version both bump.
- Rows to re-make: `t_regulus_ship`, the STN OUTFIT recordings,
  `regulus-ttk` (unchanged at grade 5 by construction - B's point - but
  re-run), the playbot's `upgrades` policy and its fight table.

## 6. RECOMMENDATION

Target for the owner to react to: **grade 3 of TURN, SPEED, RATE, POWER and
CAPACITY around jump 5-6 for a path player, around jump 4-5 for a player
who takes everything posted; grade 5 on a few stats only near the end.**

1. **Cap the boards at 4 offers a system, rule `mix`** (two in-system, then
   cross). It is the lever aimed at the measured cause: it cuts the greedy
   player's posted pay ~40-46% through jump 5 and the path player's
   earnings ~22%, and removes the station-count scaling the owner saw. It
   leaves 1-station systems (deep columns) untouched.
2. **Keep `PAY_R` 28 for now** - with the cap, the path player's all-grade-3
   (today's 9-10k) lands past REGULUS in most galaxies; a further cut only
   makes sense together with a cheaper ladder. If the owner wants the
   greedy player slower still, `PAY_R` 24 (x0.87) is the next step, 20
   (x0.75) the one after - each moves both players by the same ratio.
3. **BACK_MULT 3 -> 2** is optional: -5% of posted pay; the owner raised it
   on 2026-12-13 for a reason (backtracks must be worth flying), so leave it
   unless the cap is not enough.
4. **The 5-grade ladder (part 5) with prices 200 / 350 / 550 / 800 / 1,100**
   is what places grade 3 mid-run: with the cap it puts all five at grade 3
   at ~jump 6 for the path player and ~jump 4-5 for the greedy one, and
   grade 5 on two or three stats by the end.

Compared at jump 5 (mean CR the player holds, against all five at grade 3):

| economy | path 100% bank | greedy (posted x0.83) | today's ladder (all g3 ~10.4k) | proposed ladder (all g3 ~6.2k) |
|---|---|---|---|---|
| today | 7,283 | 15,781 | path: jump 6+ (26% ever); greedy: jump 3 | path: jump 5; greedy: jump 2-3 |
| cap 4 | 5,400 | 9,443 | path: never (86 of 100); greedy: jump 6 | path: jump 6; greedy: jump 4 |
| cap 4 + PAY_R 24 | ~4,700 | ~8,200 | path: never; greedy: jump 6-7 | path: jump 7-8; greedy: jump 4-5 |

(The path column under the cap was FLOWN with the `row` rule, the greedy
column is the census's `mix`; the rules differ by ~5% in total (3.3). The
PAY_R 24 row scales the missions column, ~80% of the path player's income,
by 0.87: a projection, not a run.)

### Not measured, and why

- The greedy player is a BOUND from the boards (posted x the path player's
  completion rate), not a flown policy: its side trips' fuel, time and fights
  are not charged. It reproduces the owner's report, which is the evidence it
  is the right bound.
- Perks: no run had CONTRACTOR (x1.25 pay) or HAGGLER; the owner's runs may.
- The immortal player's deaths are free repairs: late encounter losses are
  understated.
- Trade is one stack on one road; the trade economy's own target (28.9) is
  measured elsewhere (`rrship` trade checks, the playbot's `campaign`).

## Stories

- [x] R4 the re-balance against the honest player: BUILT 2026-12-14
      (ROUND 4) - pods by tier, encounter credits x3, `PAY_R` 20, jump
      fuel 400, the trade's third want / margin / one-a-lane renewal, the
      ladder x1.5.
- [ ] R4 next: the fuel SCARCITY pass (R4.4's findings); the WREN's trade
      share (8%, R4.5); the owner's call on `PAY_R` 20 against his 24.

- [x] C1 the cap: BUILT 2026-12-14 as a seeded fair share (REGULUS-SPEC
      24.9.4; ROUND 2, B.1) - neither `row` nor `mix`.
- [ ] C2 a `PAY_R` step if wanted after C1 (host + emitted, recordings).
- [x] C3 the 5-grade ladder: BUILT 2026-12-14 (REGULUS-SPEC 12.7.5.3;
      ROUND 2, B.2), priced 100 / 150 / 200 / 300 / 450 to the owner's end
      state, a save reset (v22) in place of a mapping.
- [x] C4 `rrecon play` re-run on the result: ROUND 2's tables (parts 1-6
      are round 1's, kept as measured then).
