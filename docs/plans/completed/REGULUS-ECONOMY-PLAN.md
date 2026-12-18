# REGULUS: combat by tier, jump fuel in units, trade by role

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Waves A (combat by tier), B (jump fuel in units, skimming included - SPEC 27.12-27.13, 17.6.1) and C (trade by role, contraband, the back rooms, the SIDE topic's drafts, the settlements) are BUILT; their boxes ticked at the wrap-up where the code shows them built. Carried: the final rebalance and its knobs, and `ttk --check` where a band still misses (re-measure under the PERSON pilot, SPEC 26.17). Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

The owner, 2026-12-11 (the coordinator's paraphrase): the enemy must stop
being beaten by a parked ship and fights must run about a minute early,
today's length mid-game and longer at the end; jump fuel becomes scarce
units, a lane costing 1-3, ships starting empty, stations selling 1-2 that
never restock, the first system always a source, and STRANDING (with
DEATH) jump fuel's only failure; trade goods get a ROLE at each station with
quantities and a need that recovers, and no in-system loop beats
PRODUCES -> TRADES.

The owner answered four of the five open questions the same day
(binding, in 27.1.7-27.1.9 and 28.1.2): STRANDING is *"jump fuel for sale
in the system and an unvisited POI, or not yet stranded"* and fuel is
never sold on credit; ADRIFT (17.8.2) stays as built - running out of
SUBSPACE fuel is not stranding; the price scale is the balance pass's;
and a station that neither produces, resells nor demands a good TRADES
it (no "no role"). Question 4 stays open.

The owner then chose option A for CONTRABAND (2026-12-11): *"Plan out
contraband fully for the trade work. Make sure in inv they can see where
the priesthole is, in the hold view."* - per-faction bans, a law level a
system, docking scans and patrol scans, the PRIESTHOLE as a hidden cell
that scans, pirates and breaches miss, shown in the hold view. It rides
the trade waves C0-C2. The owner answered its four open questions the
same day (binding, 28.11.1): several contraband goods as designed; **the
BACK ROOM is ROLLED and every sale there a gamble** - a high payout or a
STING - written as a TALK (28.11.3, 28.11.7, 28.11.12); the PRIESTHOLE
sold at SCALLYWAGS stations; STN growing 58 -> 59 KB accepted. From the
audit: killing CIVIL ships lowers standing (built separately), which the
law takes as an input (28.11.16).

The owner then decided LAND (2026-12-11): **settled planets become
SURFACE MARKETS** selling their node's PRODUCES goods in a settlement's
own voice (28.12, waves C0-C2); **gas giants are SKIMMED for SUB fuel**,
limited and saved in the place record (27.12, wave B2); and planets with
nothing else to do keep their encounters (28.12.7).

The contract is docs/REGULUS-SPEC.md **26** (combat), **27** (jump fuel,
**27.12** skimming), **28** (trade, **28.11** contraband, **28.12**
surface markets) and **29** (how they meet and the
order). **Everything
below is PLANNED: no box is ticked, nothing is built.** The owner reviews
the contract before any wave starts. This file moves to `completed/` when
every box is ticked.

Every balance number of all three is a HOST TABLE (`rrsim.AIT`,
`TIER_SCALE`, `TTK_TARGET`; `rrship.FUEL`, `rrgal`'s `LCOST_*`; `rrship`'s
`ROLE_PCT`, `STN_NUM`, `FAC_MAKES`, `FAC_WANTS`) emitted to the guest, so
the final rebalance is editing numbers. Today's value and the proposed
starting value of each knob are in 26.6, 27.10 and 28.9.

## Order

A (combat) runs beside B (jump fuel): they share no module but the
launch claim. C (trade) follows B: both touch the station's market and the
save. Per CLAUDE.md's Testing section, no wave runs a soak row: each
verifies on the host (`make`, `make regulus`, the `rrbudget:` lines, the
host checks named) and NAMES its rows; the deduplicated union runs once
after the last wave, then `test-full` once.

## Wave A0 - the measure (host only) - BUILT 2026-12-11

- [x] `rrsim.new_state` from a SHIP RECORD (`rrship.derive`): a run class
      and fit, not only the three host presets. (`player_stat` takes
      rrship's record dict: `ship_clean`, then `derive_fields`.)
- [x] `rrsim.py ttk`: bands EARLY (tiers 0-2), MID (3-4), LATE (5-7), END
      (25.8's fights); every ladder class of the band; `TTK_FITS`; the
      policies ENGAGE, PARK, JOUST, PASSIVE; median, 10th and 90th
      percentile, WON/LOST/ESCAPED, damage taken, AI states (26.5).
- [x] The BASELINE table at `RR_SIMVER` 60 (the tree's, three versions on
      from the plan's 57), written into 26.1.1 beside the scratch probe.
- [x] `HUMAN_K` calibrated *(ticked at the wrap-up, 2026-12-18: the owner's figure 1.44, PERSON fitted through it - SPEC 26.17)* from the owner's recordings (F9; the owner
      makes them - open question 4) and the bot's on the same matchups
      and seeds. **The hook is built** (`rrsim.py ttk --human DIR`) and
      `HUMAN_K` is a PROVISIONAL 1.6 until the recordings arrive.
- [x] `ttk --check` against `TTK_TARGET`, with today's AI as its red arm -
      which FAILS at MID and up (the exploit, today): the row
      `regulus-ttk` holds it (and, from A1, `AIT_RULE` off).
- Rows: `regulus-ttk` (new, host), `t_regulus_sim` (host). Moves no guest
  byte. Diary: docs/HOW-REGULUS-WAS-BUILT.md, *Combat by tier*.

## Wave A1 - the AI tier table (FLT) - BUILT 2026-12-12 (`RR_SIMVER` 61, `RR_ABI` 165)

- [x] `rrsim.AIT` (8 x 8 bytes) emitted as `fs_ait`; the sim block's
      `epress`, `ecommit`, `ppark` (387 -> 390 of 768).
- [x] PRESSURE (damage in, decay out), the flee rule and EVADE behind
      `resolve` and `commit_t`; TURN AND FIGHT from BREAK and EVADE under
      `turnback` (one recorded draw) (26.3). (As built, 26.9: pressure is
      points unshifted, leaking ~3 a second.)
- [x] THE PARKED PLAYER: `ppark`, `park_t`, BORESIGHT, STRAFE, STANDOFF
      (26.4); `aim_sh`, the lateral `lead`, `msl_add` (26.2).
- [x] FLT's `fl_decide` / `fl_efire` equal `rrsim` tick for tick
      (`regulus-ait-exact`); every recording re-made at the new
      `RR_SIMVER`; red arms per rule (`fs_ait`'s resolve, commit_t,
      turnback, park_t, lead zeroed) each part a flight.
- [x] `make regulus`: FLT 23,928 -> 24,595 bytes (**+667**, estimate
      ~550-600); W1 24 -> 25KB.
- [x] `ttk --check`'s exploit rule: PARK no longer beats ENGAGE at MID and
      END; LATE still does (the SCEPTRE fit ends its fights first) - A2.
- Rows to name: `t_regulus_sim`, `regulus-ait-exact` (new), `regulus-ttk`,
  `regulus-flee-exact`, `regulusflight`, `regulusframe`,
  `regulus-intercept-hail` (a parley's HOLD is untouched),
  `regulus-civil-exact` (a civil ship's AI untouched),
  `regulus-mission-flown` (the end fights), `t_regulus_budget`,
  `regulusmega`.

## Wave A2 - the tier scale and the first balance - BUILT 2026-12-12 (`RR_SIMVER` 62)

- [x] `TIER_SCALE` (8 x 4 bytes) replaces `enemy_tier`'s formula; the
      formula's numbers are its first rows (a no-change commit), then the
      measured rows (26.10: hull and shield 40/50/62/110/130/300/340/240%).
- [ ] `ttk --check` meets `TTK_TARGET` in every band - **EARLY and END
      meet it; MID's median does; MID's 90th and LATE do not**, and those
      numbers are reported to the owner with the table (26.10).
- [x] 26.7's other levers tried on the host only where a band misses: the
      heavy hulls at 75% (MID's 90th 303, LATE's 323); more hull at LATE
      (the 90th outruns the median) - 26.10.
- Rows to name: `t_regulus_sim`, `regulus-ttk`, `regulus-ait-exact`,
  `regulus-flee-exact`, `regulusflight`, `regulusframe`,
  `regulus-mission-flown`, `t_regulus_budget`, `regulusmega`.

## Wave B0 - the fuel model on the host (BUILT 2026-12-12, REGULUS-SPEC 27.13)

- [x] `rrgal.lane_cost` (`LCOST_L1` 28, `LCOST_L2` 41) and its
      distribution re-measured (27.3: 29 / 49 / 22% - the same over 5,000).
- [x] The node flags `NF_JFUEL`, `NF_JCACHE` in the node record's byte 2
      (bits 3 and 7); G-F3's draws (the node roll's seventh); `fuel_repair` (27.6).
- [x] `rrgal.py fuelcheck`: the structural walk 100% over galaxies
      1-5,000, its red arm (the repair off) failing on all; `minimal`
      (`economy_minimal`) and its rate per class (27.8) - 0% with no
      income, 100% at +300 CR a system: the balance pass's to set.
- [x] `rrgal.lane_label` and its check (`labelcheck`: every cell on the
      map, off nodes, off other digits; 95.6% / 98.0% placed - `LABEL_MIN`
      95, proposed 98).
- [x] The content pass: every `give`/`need`/`take`/`lose JFUEL n` re-read
      in UNITS (1 or 2: none moved), held to `JF_GRANT_MAX` 3 by `rrtalk`'s
      reader.
- Rows: host only (`t_regulus_gal`, `t_regulus_talk`, `t_regulus_ship`;
  `lane_label`'s check joins `regulus-gal-mapx`).

## Wave B1 - units, the start, the stock, STRANDING (NAV, SCR, STN, SHL) (BUILT 2026-12-12, REGULUS-SPEC 27.13)

- [x] The tanks in UNITS (`jtank` 4-8, `jcrown` 1); `LANE_FUEL` retired;
      the pips `jfuel`/`jcap`; `RRFU_JLOW` under `jlow` (27.5).
- [x] A run starts with the jump tank EMPTY; the perk RESERVE CAN
      (`OP_JFUEL`, `perk_jfuel` 1).
- [x] `nv_t_lane0` charges `lane_cost(llen)`; `NO JUMP FUEL` short of it.
- [x] Stations: a fuel node's first station 1-2 units, the others under
      `jstock2`, none elsewhere; home 2; 90 CR a unit; REFUEL's step a
      unit; the drop of a full station table prefers a record with
      nothing sold.
- [x] The generator's flags and REPAIR in NAV's `rrgalg.inc`; the forced
      FUEL CACHE in `rrsite`; GEN's byte 15 from the flags.
- [x] STRANDED = (F) AND NOT P AND NOT A - the tank short of every lane
      out, no unvisited POI (`RRRN_VMAP`'s BEEN-AT word against the POI
      count), and not enough buyable here now (27.7); tested at the
      arrival and by `nv_watch` (the credits, the tank or the BEEN-AT word
      moved: a DOCK, a TALK, a POI reached the first time). No sale on
      credit. NOT BUILT: the arrival NOTE `BUY FUEL HERE: TANK LOW` (23
      cells, past `RF_TEXT_MAX` 19 - the owner's words to shorten); (A+)
      lands with C1's price engine if the owner keeps it. **DROPPED
      2026-12-12** (REGULUS-SPEC 17.6.1: the owner did not take its
      meaning).
- [x] The gate page's `IT TAKES c JUMP FUEL OF YOUR n.`; the map's top
      line `JUMP FUEL n`; the WAY line's cheapest-fuel route (SHORT OF FUEL
      on its first lane: built here, not in B2).
- [x] REGULUS.SAV v16; `RR_SIMVER` 61, `RR_ABI` 165, `GENVER` 10,
      `GALVER` 4; every recording re-made.
- [x] `make regulus`: NAV +971 image +11 bss (M2 33 -> 34 KB), SCR +335
      +193 (M3 29 KB, idle 205), STN -22, SHL +129 (27.13's table).
- Rows to name: `t_regulus_nav`, `t_regulus_navmod`, `t_regulus_gal`,
  `t_regulus_ship`, `t_regulus_talk`, `regulus-site-exact`,
  `regulus-gen-exact`, `regulus-hold-exact` (STN's REFUEL), `regulus-gal-exact`,
  `regulus-lane`, `regulus-lane-exact`, `regulus-fuel`,
  `regulus-fuel-events`, `regulus-route`, `regulus-dock`,
  `regulus-run-new`, `regulus-run-save`, `regulus-save-exact`,
  `regulus-slots`, `regulus-result-scene`, `regulus-enc-exact`,
  `t_regulus_budget`, `regulusmega`.

## Wave B2 - the map's digits, the content (BUILT 2026-12-12, REGULUS-SPEC 27.13; skimming's guest NOT built)

- [x] The digits on the galaxy map: small font (CGA, mode 0Dh), 8x8
      (Hercules), opaque, the lane's ink, the warning ink past the tank,
      drawn between the lanes and the names (`nv_gdigs`; the guest's cells
      equal `rrgal.lane_labels` in `t_regulus_galmap`). No step recolours a
      lane today, so none redraws a digit. Looking at all three adapters
      (the lone Hercules first) is the final pass's `regulus-gal-map`.
      SCR +518 +257 bss: M3 29 -> 30 KB.
- [x] The content's JFUEL amounts as B0 re-read them (1-2 units, none
      moved), shipped; 41 lines' words LANE -> UNIT where a lane of jump fuel
      was priced or counted.
- [x] The way line's cheapest-fuel route (built in B1).
- **Skimming a gas giant (27.12):**
- [x] `rrship.is_giant`, `skim_take` (`SKIM_U`, `SKIM_PASSES`, the place
      record's nibble and `RRFS_WORKED`), `rrsim.work()`'s `WORK_SKIM`
      arm (the sub tank only - never `jfuel`), `rrnav.offer_text`'s
      `R:SKIM <NAME>` - the HOST MODEL, held by `rrship --selfcheck` (a giant
      runs dry, red arm the WORKED write off; WORK_SKIM never moves jfuel).
- [x] A recording `skim-wren-*.rrc` *(ticked at the wrap-up, 2026-12-18: `tests/regulus/skim-wren-s3.rrc`)* (needs the guest).
- [x] The guest: NAV's offer, SCR's pass *(ticked at the wrap-up, 2026-12-18: built, `nv_kskim`, `RF_SKIM`, `RRCUE_SKIM` - SPEC 17.6.1)* (`nv_ksalv` -> a skim beside
      `nv_kwork`; the units in EVT_SALVAGE's byte, no `RRSL_SKIM`) and the
      scan panel's `SKIM n PASSES` / `SKIMMED DRY`, FLT's tick arm, the
      note `FUEL SKIMMED` (RF_TEXT is full at 32: a note of its own or a
      retired code); `RR_SIMVER` +1, `RR_ABI` +1. (The note: `FUEL SKIMMED` since `RR_ABI` 173,
      `RF_SKIM` 6, a retired code's slot, with a tone - REGULUS-SPEC
      17.6.1.)
- [x] The checks on the guest: `skim_take` *(ticked at the wrap-up, 2026-12-18: `t_regulus_salv`)* equals the tick; a giant runs
      dry; `jfuel` never moves.
- Rows to name: `regulus-gal-mapx` (`t_regulus_galmap.py`), `regulus-gal-map`,
  `regulus-enc-fifty`, `regulus-talk`; for the skim (when its guest lands)
  `t_regulus_nav` (the replay), `regulus-salvage` (R's other targets
  unchanged), `regulus-fuel`.

## Wave C0 - trade on the host

**BUILT 2026-12-11 (host only; REGULUS-SPEC 28.13 is the as-built
account, its numbers and what the contract needed).** The items left
open below move guest bytes or are held against `rrabi.inc`, so they go
with C1.

- [x] `node_econ`, `good_role`, `role_price` (`ROLE_PCT`, `vary_g` 3),
      `STOCK`, `CAP`, the NEED and its recovery, `run_trade`'s records
      and their drop (28.3-28.5).
- [x] `rrship.py tradecheck`: rule 3 exact over galaxies 1-2,000 (red arm:
      no exclusion), the TRADER and STAY policies against
      `TRADE_TARGET`, the unrecovered drops under `TR_DROP_MAX` (28.8).
- [x] `role_prices` for the INTEL page; the economy measured together
      with B's fuel (29.1) - against C0's STAND-IN for B0's `lane_cost`
      (28.13 item 11): re-take once B lands. **TRADE_TARGET is not met
      at the starting values** (28.13 item 9).
- **Contraband (28.11), on the host:**
- [x] (C1: the host rows are `rrship.CONTRA`, ITEMS is the guest's table)
      BOOTLEG made contraband and GIGGLEGAS, GUN PARTS, HOT GOODS
      appended (53-55): `ITF_CONTRA`, the BAN MASK in the `part` byte
      (`rrship` asserts no reader of a good's `part`), `FAC_MAKES` /
      `FAC_WANTS`, `MKT_GOODS` thirteen, `STOCK_N` 17 (28.11.2).
- [x] The roles' contraband rules (PRODUCES/RESELLS where legal, no
      open bid or stock at a banning station, no PRODUCES/RESELLS in a
      node whose back room buys the good) (28.11.3).
- [x] THE BACK ROOM (the `back` KIND and `IN_BACK` with C1's talk ops): `back_room` (`BR_ODDS` by law, `BR_FAC`), its sale
      `backroom_sale` (`BR_PAY`, `BR_WANT`, the need's fall; the draw
      keyed on the trade record's `net`; `BR_STING` + `BR_LOT`, the
      floor and ceiling, `BR_FLUSH`), the STING through the scan's
      seizure, `RRFS_LOW`; the `back` KIND and `IN_BACK` (28.11.3).
- [x] `law_level` (`FAC_LAW`, the FEDS-secondary and the tier terms),
      `contra_find`, the fine, `DOCK_ODDS` and the dock draw (28.11.4-6).
- [x] `hidden_cell(cls)`; `hold_surrender`, `hold_goods`, `breach_run`,
      `pinch`, `lose` skip it (28.11.9).
- [x] (C1: `rrtalk`'s op table is held against `rrabi.inc`) `rrtalk`: `ifcontra` 16h, `iflaw` 17h, `ifback` 18h, `iflot` 19h,
      `scan` 45h, `backroom` 46h and the KIND `back` in the reference,
      speaker kind 3 (a back room) and the SIDE topic, `--check`'s rules,
      `--selfcheck` against `scan_apply` and `backroom_sale`, and the
      standing floor `REP_BAR` + 2 (28.11.7-8).
- [x] `tradecheck`'s contraband arms (SMUGGLE_TARGET measured, not met: 28.13): the roles (two red arms), rule 3
      over thirteen goods, the back rooms' share by law and the stings'
      share by law and lot, **the EV band `BR_EV`** (one unit into LAX
      above 125, a stack into STRICT below; monotone; the sting rate
      inside 16-96/256 - two red arms), lying low (a red arm), the
      SMUGGLER policy against `SMUGGLE_TARGET` (unhidden into STRICT
      loses, hidden pays), the dock draw's share with the standing term,
      the hidden cell's skips (a red arm each) (28.11.13, 28.11.16).
- **Surface markets (28.12), on the host:**
- [x] `settled` (`SETTLE_ODDS`), `surface_rec`, the market (the node's
      PRODUCES goods at `ASK_P`, `SURF_STOCK`, sells only), its trade
      records; `rrnav.offer_text` offers LAND at settled planets alone;
      `rrenc.place_class` - settled planets and gas giants SOMETHING TO
      DO.
- [x] `tradecheck`'s surface arms: the settled share, the offer (red arm:
      the predicate off), rule 3 with every surface seller (red arm), the
      classes' shares (28.12.8).
- Rows: host only (`t_regulus_trade`, new; `t_regulus_ship`, `t_regulus_talk`).

## Wave C1 - the market on the guest (SCR's engine, STN's page, the save)

**PART BUILT 2026-12-12 (REGULUS-SPEC 28.14 is the as-built account):**
the engine, the market, the save, the goods' tables and the `back` KIND
are in; contraband's guest half beyond those and the surface markets are
not (28.14's *Not built*: their bytes - 3 KB of launch headroom - are the
binding question).

- [x] The price engine in SCR behind an export row STN far-calls
      (`rrtrade.inc`, `RRC_LSCR`); rule 2 confirmed (SCR resident whenever
      STN runs). `t_regulus_tradeg`.
- [x] STN's market: stock left, the cap's `NOT BUYING`, the role's words,
      the DEMANDS bid falling as it is sold to; every good in one of the
      four roles at every market (TRADES the default, 28.1.2); the
      records written. `t_regulus_stn`.
- [x] `run_trade` (64) and `run_mkind` (32) in the RUN block's saved part
      (734 -> 830); NAV stamps the kinds with the key; REGULUS.SAV v17;
      `RR_ABI` 167.
- [x] `make regulus`: SCR +2,126 image +164 bss (M3 30 -> 32 KB), STN
      +626 (M4 58 -> 59 KB), NAV +52 - measured (28.14).
- [x] C0's stand-ins joined to wave B (`lane_cost`, `FUEL['price_j']`,
      `is_giant`); RESELLS off the galaxy cache (`nb_produces`).
- **Contraband (28.11), on the guest - the hold view lands WITH the
  hidden cell:** *(ticked 2026-12-18 against the tree: every box below is
  BUILT - REGULUS-SPEC 28.15 (SCR's `tr_cfind`/`tr_hcell`/`tr_xcon`, the
  docking scan `nv_dscan` with 28.11.16's standing term, `nv_breach`;
  STN's `ifcontra`, `iflaw`, `ifback`, `iflot`, `scan`, `backroom`; the
  surface market's `tr_surf`, NAV's LAND offer, SCR's `nv_dland`, STN's
  `surface_rec`) and 28.16 (the hold view's dashed frame `st_kdash`,
  `HID`, `*`, `HIDDEN` / `H:HIDE`); `RR_ABI` 169 then 174, REGULUS.SAV
  v17 unchanged; the bytes measured in 28.15.)*
- [x] SCR: `law_level` and `contra_find` behind the engine's export row
      (one copy, STN far-calls); the DOCK GATE in `nv_dstn` before the
      greet test - the draw, `CUSTOMS` through `nv_tkopen` with V0 the
      fine and V1 the units, else `RRSL_SCAN` for STN's `HOLD SCANNED:
      CLEAN`; the breach's skip of the hidden cell (`nv_breach`); the
      roles' contraband rules in the engine.
- [x] STN: `ifcontra`, `iflaw`, `scan` (the seizure, the fine, the
      standing floored at `REP_BAR` + 2, the said line, `RRSL_PSTAT` in
      flight); the hidden cell skipped by `takecargo`, `ifcargo`,
      `pinch`, `lose`.
- [x] THE HOLD VIEW (28.11.10): the hidden cell's frame DASHED (the hull
      rows' gap one pixel wider on CGA and Hercules, dashed puts on mode
      0Dh - every pixel once), `HID` when empty, `*` on contraband a
      faction of this system bans, the detail line's `HIDDEN` / `H:HIDE`,
      the `H` swap. **Looked at on the lone Hercules first, then CGA, EGA
      and VGA**, every class's hidden cell, the cursor on it, a breach
      beside it.
- [x] THE BACK ROOM on the guest: `back_room` behind SCR's export row;
      STN's `ifback`, `iflot`, `backroom` (the lot, the draw, the deal,
      the flush, the sting through `scan`'s seizure, `RRFS_LOW`), speaker
      kind 3 and the SIDE topic, the `back` KIND; the station MENU's row -
      `ASK AROUND`, `BACK ROOM`, `BACK ROOM` greyed `LYING LOW`, none; the
      SELL panel's `BANNED HERE` and its four phrases (28.11.11).
- [x] `UF_FENCE`: PRIESTHOLE in SCALLYWAGS stations' OUTFIT at
      `PRH_VALUE` 900 (the owner confirmed; credits the balance pass's).
- [x] The goods' tables: BOOTLEG contraband, items 53-55, the ban byte,
      `MKT_GOODS` 13, `STOCK_N` 17; the `back` KIND (`RRIN_BACK`).
- [x] The docking scan's standing term (`SCAN_STAND`, 28.11.16), once
      the CIVIL-kill standing change has landed.
- **Surface markets (28.12), on the guest:**
- [x] NAV: `rrsurf.inc`'s `settled`, the LAND offer only at a settled
      planet and not while an encounter's ship holds (`NE_STATE` 3), the
      place classes.
- [x] SCR: `nv_dland`, `RRSL_LAND`, no docking scan; the greeting on the
      first landing (speaker kind 4, the SIDE topic).
- [x] STN: `surface_rec` (MARKET alone), the market selling the node's
      PRODUCES goods, the SELL tab's one line, `LIFT OFF`, `SURF_WORDS`
      by kind. **Looked at on the lone Hercules first, then CGA, EGA and
      VGA.**
- [x] The shared-icon fallback (28.11.15): MEDICINE's, MUNITIONS',
      LUXURIES' - 0 bytes of THE TABLES.
- [x] `RR_ABI` +1 (with C1's if together); no `RR_SIMVER` - the census
      that no recording flies a PRIESTHOLE; REGULUS.SAV unchanged.
- [x] `make regulus`: SCR (~+360 more, ~+100 for the surface), STN
      (~+875 more: 58 -> 59 KB, which the owner accepted; the surface's
      ~+215 more may cross 59 -> 60 KB - reported to the owner in bytes,
      with the cuts of 28.12.10, before it is taken), NAV (~+90).
- Rows to name: `t_regulus_ship`, `regulus-dock`, `regulus-hold`,
  `regulus-hold-exact`, `regulus-intel`, `regulus-run-save`,
  `regulus-save-exact`, `regulus-slots`, `t_regulus_budget`,
  `regulusmega`; for contraband also `t_regulus_stn` (the ops, the swap,
  the skips, the cells' marks), `t_regulus_talk`, `t_regulus_drop`
  (the breach's skip), `regulus-pod` (a breach beside the hidden cell),
  `regulus-talk` (CUSTOMS at the approach), `regulus-intercept-hail`
  (a patrol's scan), `regulus-enc-exact`; for the surface markets also
  `regulus-event` (no LAND offer while a ship holds), `t_regulus_enc`
  (the classes).

## Wave C2 - INTEL and the balance pass

- [x] The INTEL page's PAYS / SELLS by role (thirteen goods, DEMANDS /
      PRODUCES first; REGULUS-SPEC 28.16); the detail panel's `MADE HERE`
      / `FROM NEARBY` / `TRADED` / `WANTED` (C1, 28.14). Not yet: `WANTED`
      / `BACK ROOM` words on PAYS, `BETTER AT <node> <bid>`.
- [x] THE ROLES BY DISTANCE (the owner's redesign, 2026-12-12; REGULUS-SPEC
      28.17): MADE HERE / MADE NEARBY (a station beside a settlement) /
      TRADED (a lane away included) / WANTED / NEEDED (no backward
      neighbour makes it: bid 150 falling to 105); `run_mnear`; RR_ABI
      179, REGULUS.SAV v18; `tradecheck`'s haul table and holding trader.
- [ ] The final rebalance across A, B and C: the knobs edited, the three
      host checks green, the numbers reported to the owner.
- **Contraband (28.11), the words and the content:**
- [x] The panel's `CONTRABAND` - `LEGAL HERE` / `BANNED HERE`, SELL's
      back-room phrases, the galaxy scan's `LAW <word>` (28.11.11; 28.16).
      Not yet: the popup's banning factions (no room in 23 cells), `BACK
      ROOM` on INTEL's PAYS.
- [x] `CUSTOMS` (SIDE, C1); `ENCPATR` re-authored to SUBMIT / OFFER / RUN
      FOR IT; `ENCPATM`, `ENCPATO`; `PARFED` gains SUBMIT TO SCAN;
      `ENCSMUG` (with its `learn back` tip); the STASH's contraband
      choice (28.16, first drafts). `rrtalk --check` green. Not yet: the
      smuggling missions; the RE-HAIL's `WHO BUYS QUIET?` (HAILS is full).
- [x] THE SIDE TOPIC *(ticked at the wrap-up, 2026-12-18: first drafts in `apps/regulus/art/talks/side.txt`; the owner's edit is the next round's)*: the five banning factions' back-room talks - ASK,
      three GREETs, OFFER, DEAL, FLUSH, STING - each in its voice, the
      OFFER's words hinting at the lot's and the place's risk (28.11.12).
- [x] The settlements' six greetings *(ticked at the wrap-up, 2026-12-18: COLONY and CAMP in `side.txt`, `rrship.SURF_WORDS`)* (COLONY, CAMP) and `SURF_WORDS`; the
      scan's `SETTLED` fact word (28.12.6).
- [ ] The balance pass includes `DOCK_ODDS`, `FINE_PCT`, `SCAN_REP`,
      `SCAN_STAND`, the `BR_*` table, `PRH_VALUE` against
      `SMUGGLE_TARGET` and `BR_EV`; `SURF_STOCK`; `SKIM_U` and
      `SKIM_PASSES` with B's fuel.
- Rows to name: `regulus-intel`, `regulus-intel-sites`, `regulus-dock`;
  for contraband `regulus-enc-fifty`, `regulus-talk`, `t_regulus_talk`,
  `regulus-gal-map` (the scan line).

## Notes for the balance pass (the owner, 2026-12-12)

These are inputs to the rebalance that follows the code size pass, recorded
here so they are not lost. None of them is built.

- **The measure is a playthrough, not a 1v1.** Balance against a ship that
  UPGRADES over a run, not a static one; only the initial tiers are tuned
  now (26.11). The owner needs a way to test an upgraded ship (in
  QUICK SKIRMISH or a debug path) before the mid and late tiers mean much.
- **Fast, agile enemies are the hard fights; heavy hulls the easy ones**
  (they cannot leave your turn radius, and the gunship's shots can be
  dodged). Endgame fleets made of heavy hulls will not be hard for that
  reason alone.
- **Ammo, speed and size together**: a chase the player cannot win (equal
  speed, out of range, out of ammo) should end the way a human ends it -
  by letting the enemy go (the MAGPIE that never dies nor escapes).
- **Missiles** (and every limited-ammo weapon): today they rarely hit -
  fights happen at ~0.2-0.8 km and a missile cannot turn and follow - and
  they do too little damage for their price, which is far too high to fire
  outside a skirmish. Their role: "I need the enemy dead and will pay to
  make it happen."
- **Trade**: the tools are built (C0, C1); the margins, stocks, caps and
  fuel price are set here, against a playthrough.
- **How many stations have NEWS** (REGULUS-SPEC 21.15.7.1, the owner,
  2026-12-13; BUILT, `RR_ABI` 184): `rrtalk.NEWS_RATE` (`RRTK_NEWSRATE`)
  85 of 256 - about one station in three offers ANY NEWS? at its first
  hail's CLEARED, once a run; a free neighbour's facts each. The knob is
  that one number (`t_regulus_talk` pins it: change both); faction
  flavour would be a per-faction table, not built.
- **Backward missions must pay for the trip back** (REGULUS-SPEC 24.4.1.3):
  a backward step goes at most ONE lane deeper (built), but that lane is
  flown twice - back and forward again - in jump fuel, often to a system
  the player has already mined out. `BACK_MULT` (3 since 24.4.1.4) is set here so
  that a backward mission's extra pay exceeds the extra jump fuel at the
  run's fuel price by a CLEAR margin, at every tier; "enticing", not
  break-even.
- **Tier damage rounds to nothing on 2-damage weapons** (measured off the
  owner's tier-7 PROWLER v CORSAIR recording, 2026-12-13): `TIER_SCALE`'s
  damage row leaves a 2-damage beam at 2 at every tier (2 x 92 >> 6 = 2),
  so a tier-7 PROWLER's beam hits like a tier-0 one while its pool is 817
  (336 hull, 481 shield, armour 72): a stock CORSAIR took 194 shield and 0
  hull in the fight's last 2 minutes and needed ~5.5 minutes of fire to
  kill it. The same "rounds to nothing" the minimum-step rule fixed for
  upgrades (12.7.5.1) - the balance pass decides (a minimum step per tier,
  or larger numbers everywhere). **DONE 2026-12-13 (the owner's decision:
  the minimum step; REGULUS-SPEC 26.14, `RR_SIMVER` 70)**: a tier over
  100% scales hull, shield and a mount's dmg at least one unit past the
  tier whose scale is next below it (`rrsim.tier_scaled`, FLT's `fl_tsv`),
  a cut keeps the formula at least 1; a 2-damage beam is now 1 1 1 3 4 5 6
  7 by tier. Measured (HUMAN pilot, 26.14's table): stock EARLY fits now
  LOSE the tier-5-7 PROWLER and PICKET they used to outlast (a WREN v a
  tier-7 PROWLER 100% -> 0% won) - the balance pass's to tune; no
  retuning was done beyond the rule.
- **The recorder keeps the LAST segment of a long fight**: the ring holds
  1,024 records or 128 checkpoints; human play fills it in ~4.8 minutes,
  after which a new segment starts and F9 saves only the latest (the
  owner's ~7-minute fight saved its last 117.5 s).
- **The measuring instrument is THE PLAYBOT** (docs/REGULUS-PLAYBOT.md,
  `tools/rrplay.py`; brought up to the whole game 2026-12-13): it plays
  CAMPAIGNS - several runs on one pilot, the CROWNS spent in the store
  between them - with a `novice` (a first WREN run: careless, no fuel
  margin) and a `competent` policy (a practised player) over the game's own
  models: missions off the boards, trade by role, sites and the FUEL CACHE,
  the drop-out roll, skimming, the docking scan and the back room, flights
  from fights, the END MISSION at REGULUS, perks and upgrades.
  `rrplay.py campaign -n 20 --cls WREN --policy 'novice competent' --runs 3
  -j 4` reports how run 1, 2 and 3 end, the CROWNS a run earns, the income
  shares (missions, trade, salvage), the fuel and combat death rates and
  what the store sold; `--knob`/`--sweep` turn the numbers this pass sets.
  Its first reading is in that document's "First results".
- **The mission fuel pass, and what it found** (the owner, 2026-12-13:
  *"an excess of fuel early on, mostly because of missions ... Is the
  playbot rolling mission sets and taking out of system missions?"*). It
  is: it rolls every board, takes cross-system missions, and receives
  their grants (its jump fuel LEDGER, `rrplay`'s `jfl`/`jfcol`, traces
  `MISSION FUEL +nJ`). A first pass cut mission fuel to a one-unit,
  cross-system-only refund; **it was RETIRED the same day and the content
  restored** - the owner: *"was not asking to remove the in system fuel
  givers, or reduce payouts ... I was just noting that I was having more
  fuel than the bot seemed to, and it looks like that WAS the issue (it
  sidetracks or goes back when it doesn't actually have the extra fuel
  capacity to do so)"*. The census it took stands as the record of what
  the content gives: a board posts ~2.5 offers, 0.64-0.71 of them with
  jump fuel (~1 unit a board); every such offer going your way at every
  station of a system is 2.48 / 2.27 / 1.75 units in columns 0 / 1 / 2,
  against a forward lane's 1.41 / 1.55 / 1.63 (27.3.1).
  **The playbot's fault, fixed - FORWARD FIRST with a RESERVE**
  (docs/REGULUS-PLAYBOT.md; the owner: *"it shouldn't do it if it values
  the path ahead as risky. If it CAN save up for dry spots ahead? That is
  the play intent"*): the old `competent` burnt 3.4-4.1 units a column
  against a ~1.5 forward lane - `lane_score`'s fuel term sent it sideways
  and back toward sellers, `wants_offer` took missions one lane deeper.
  Now a side or back lane, and an off-road mission, is a detour taken only
  when the tank after it still covers the road ahead's reserve (the
  cheapest forward lanes to the next likely seller, three lanes at most)
  plus `fuel_margin`; a road ahead beyond the tank allows none. Measured
  (`batch`, competent hands `human`, novice `rookie`; 20-30 galaxies a row,
  so a strand rate moves ~10 points with the seeds - read the trend):

  | policy, ship, jump tank | runs | stranded | killed | column the run ends (mean) | reached REGULUS | jump fuel bought / missions / lanes a run | lanes burnt a column, col 0 / 1 / 2 |
  |---|---|---|---|---|---|---|---|
  | competent WREN 3, OLD routing | 30 | 70% | 27% | 1.20 | 0 | 7.6 / 2.0 / 10.0 | 3.40 / 3.88 / 4.05 |
  | competent WREN 3 | 20 | 30% | 70% | 3.55 | 2 | 8.8 / 2.6 / 11.8 | 2.60 / 2.33 / 3.29 |
  | competent WREN 4 (JUMP TANK I) | 20 | 20% | 65% | 3.75 | 2 | 8.0 / 2.6 / 9.8 | 2.05 / 2.29 / 2.89 |
  | competent WREN 5 (JUMP TANK II) | 20 | 15% | 80% | 4.05 | 2 | 8.6 / 3.0 / 10.8 | 2.05 / 2.65 / 3.06 |
  | competent WREN 6 (JUMP TANK III) | 20 | 15% | 85% | 4.65 | 4 | 9.9 / 3.1 / 11.4 | 1.95 / 2.24 / 2.94 |
  | competent WREN 6, OLD routing | 20 | 20% (+10% adrift) | 70% | 3.80 | 0 | 9.7 / 3.6 / 12.3 | 2.20 / 3.41 / 3.76 |
  | competent ATLAS 6 | 20 | 20% | 65% (+15% stalled at the END MISSION) | 4.60 | 6 | 9.2 / 3.1 / 11.9 | 1.80 / 2.38 / 3.06 |
  | competent ATLAS 6, OLD routing | 20 | 10% | 85% | 4.55 | 2 | 11.2 / 4.4 / 14.1 | 2.35 / 3.18 / 3.29 |
  | novice WREN 3, OLD routing | 30 | 40% (+7% adrift) | 53% | 2.07 | 0 | 6.4 / 2.5 / 8.3 | 2.83 / 2.85 / 2.90 |
  | novice WREN 3 | 30 | 33% (+3% adrift) | 63% | 2.53 | 0 | 6.1 / 1.8 / 7.5 | 2.00 / 2.46 / 2.23 |

  (The census is `rrmsn.board` rolled at every station of columns 0-2 of
  60 galaxies; the playbot's ledger is `rrplay`'s `jfl`/`jfcol`. Death
  rates at these sizes move by 10 points between seeds' luck - read the
  fuel columns, not them.) Before, a player taking every fuel offer going
  his way got 1.1-1.8x the forward lane's fuel from missions alone (1.8x
  in column 0), on top of the stations' and past a WREN's 3-unit tank;
  after, 64-92% of a forward lane a system, so the station's units or a
  cache are still needed, and a careless route still strands.
  **Why the playbot strands anyway**: it does receive the grants (traced
  `MISSION FUEL +nJ`), but it burns **2.3-4.3 units a column** on lanes
  against a forward lane's ~1.5: `Human.lane_score`'s fuel term
  (`w_fuel` 30 x 4 x the miss chance) sends it sideways and back toward
  systems the map says sell fuel, and its missions pull it toward targets
  one lane DEEPER than here (`wants_offer` allows depth + 1), so it pays
  for detours with the fuel it went to buy. A human flying forward has the
  owner's surplus; the playbot never had it. Its route choice is the
  next thing to fix before its strand rate means anything for balance.

- **The CROWNS balance pass 1** (the owner, 2026-12-13: *"Crown wise,
  its way off. They need to earn enough to unlock roughly 1 ship and 1
  upgrade/perk per run; possibly 3, if they pick cheaper ones... No numbers
  are sacred"*). **DONE 2026-12-13** (`RR_ABI` 186, REGULUS-SPEC 15.10.7 is
  the contract and the full price table): the award `10 x systems + 5 x
  lanes + 3 x kills + 100 at REGULUS` became `50 + 30 + 8 + 500` (the
  EFFECTS, KEEPSAKE and MEMORIAL FUND factors unchanged on top); the store
  re-laddered - cheap perks 100-150, the rest 200-300, upgrades 150-500,
  ships 250-800, PERK SLOT 3 and MEMORIAL II 1,200 - 10,400 -> 10,100
  CROWNS in all; the playbot's store plans hold every entry, ships among
  them. Measured, `rrplay.py campaign -n 12 --runs 4 --cls WREN --policy
  'novice competent' -j 4`, the same 12 galaxies a campaign before and after
  (no run of either policy won before; one novice run won after):

  | policy | run | CROWNS before | CROWNS after | the store before that run, after (a campaign) |
  |---|---|---|---|---|
  | novice | 1 | 104 | **509** (200-1,006) | - |
  | novice | 2 | 77 | 338 | 0.42 ships + 2.33 perks/upgrades (STARTER PURSE 12, NEST EGG 10, KITE 5) |
  | novice | 3 | 99 | 471 | 0.83 + 1.08 (KITE 7, RESERVE CAN 7, PILGRIM 3) |
  | novice | 4 | 105 | 596 | 0.67 + 1.00 (PILGRIM 8, JUMP TANK I 6, PERK SLOT 2 3) |
  | competent | 1 | 157 | **738** (266-1,286) | - |
  | competent | 2 | 133 | 674 | 0.67 + 2.50 (JUMP TANK I 12, RESERVE CAN 12, PILGRIM 8, JUMP TANK II 5) |
  | competent | 3 | 141 | 672 | 0.58 + 1.08 (JUMP TANK II 5, PILGRIM 4, PERK SLOT 2 4, CORSAIR 3) |
  | competent | 4 | 143 | 572 | 0.58 + 1.50 (PERK SLOT 2 6, CORSAIR 6, FUEL ATLAS 4) |

  Before, the store sold JUMP TANK I or STARTER PURSE and little else in
  four runs. By depth (every run): 0-4 lanes 62 -> 296, 5-9 lanes 120 ->
  575, 10-14 lanes 173 -> 917, 15 or more 227 -> 1,165; the one WIN (10
  systems, 11 lanes, 17 kills, the EFFECTS held) 1,759. The whole store:
  about 70 competent runs or 105 novice ones before, 15 and 21 now.
  Not a CROWNS effect but seen in the same tables: with JUMP TANK I-II and
  RESERVE CAN arriving by run 2-3, the competent player's run 4 strands less
  (33% -> 8%) and is killed more (67% -> 92%) - the fuel wall
  becomes the combat wall at tier 4 (the combat balance's business).
- **THE TURN RETUNED** (the owner, a KITE at tier 3, 2026-12-14: *"it is
  turning ... much too quickly with the new tuning"*). **DONE 2026-12-14
  (REGULUS-SPEC 26.16.1, `RR_SIMVER` 75; `RR_ABI` unchanged; FLT 0 bytes,
  STN -12)**: the player's pitch x1.5 -> **x1.25** (`PITCH_MASK` 3: a whole
  step one cycle in four, 5/8 of a step exactly) and the DRIVE's TURN
  +20/40/60% -> **+10/20/30%** (`DRV_TURN_DEN` 10), so a grade-3 KITE
  pitches x1.625 its stock yaw (26.15's x1.59, 74's x2.39). At 74 the
  graded KITE kept the enemy on screen LESS the more TURN it bought (93 ->
  78%: the pilot overshot); now 90-98% at every grade and the grade-3
  KITE wins 98-100% at tiers 3-7 (was 81-95). Grades 2-3 of every class
  win 81-100% at tiers 3-6; stock fits move up to 5 points (a stock WREN
  89 -> 84% at tier 3). TURN3 still helps a MID fight at the old
  UPGRADES HELP thresholds, by thin margins (on screen +10.8 for 10,
  damage -5.8 for 5). The KITE's strength (stock 95-100% to tier 6)
  stays open for the grades' price.
- **COMBAT BALANCE PASS 2** (the owner, 2026-12-14: *"the mid-late game
  combat still just murders everything ... the enemy ships scale up too
  much for current player ships to handle"*). **DONE 2026-12-14
  (REGULUS-SPEC 26.16, `RR_SIMVER` 74; `RR_ABI` unchanged; FLT +79 bytes)**.
  FRACTIONAL DAMAGE - the tier scales each enemy HIT, its 1/64ths carried
  (a 2-damage beam 1 1 1 1 3 4 5 6 by tier became 0.81 ... 3.25 on the
  average) - and a smooth curve: `TS_DMG` 26 32 40 50 60 72 86 104, hull
  and shield 40 50 62 100 125 160 210 280% (the tier-5 cliff 130 -> 300%
  gone); from tier 4 the enemy's extension twice as long, and HELD (no
  turn-back in it - which leaves TURN AND FIGHT reached by no tier's row:
  the owner's call whether to give it a window back); the shield delay's
  step by routing 3 / 6 / 2 (SHD halves it, WPN x1.5); the player's pitch
  x1.5 (the enemy's measured both ways and left as it is); enemy energy
  measured and NOT built (no enemy's pool ever fell under a shot). A stock
  WREN's wins at tiers 3-7: 73 / 45 / 2 / 0 / 25 -> **89 / 62 / 75 / 61 /
  25**; grade 2: 98 / 97 / 81 / 62 / 67 -> 95 / 89 / 95 / 89 / 50; grade 3
  98 / 95 / 91 / 98 / 92 -> 97 / 98 / 94 / 91 / 81; the enemy on screen
  70-85 -> 85-93% of a stock WREN's fight. The competent playbot's runs
  killed 53% -> 28%, but the runs that now reach the END stall there more
  (the END fight unwon ends 13 of 20, was 5 of 11: tier 7 is the top of
  the hull row now) - **open**: tier 7's hull for the END fights, and the
  KITE (stock: 98-100% won to tier 6) for the upgrade-grades pass. Eight
  tiers are enough for the curve; more would be for the content's pacing.
- **COMBAT BALANCE PASS 1** (the owner, 2026-12-13: *"turn rate is king;
  speed and dps after that, with the later beam weapons not missing ...
  the enemy is quite simply offscreen most of the game. Upgrades need to
  help these fights"*). **DONE 2026-12-13 (REGULUS-SPEC 26.15, `RR_SIMVER`
  73)**, measured with the new `rrsim.py balance` bench (the HUMAN pilot;
  on-screen share, won, time, damage taken, enemy beam hits by fit, row and
  tier). What it found: the on-screen share is the PLAYER's turn rate (a
  WREN 70-85%, a KITE 90-99%; TURN3 70 -> 87%), not the enemy's; every
  stock fit fell off a cliff at tier 3 (`TS_DMG` 40 -> 76, the miss 48 ->
  24); the PICKET's tier-4 WARDEN was a hemisphere ARC turret that won
  every fight against every WREN fit; late beams did not miss (`miss` 0
  from tier 5); SPEED, SHIELD CAPACITY and JINK moved no fight. Changed:
  the duty trim every tier, monotone (PICKET 87 -> 43/54/65/76 deg/s by
  band; the heavies untouched); a base miss at every tier (tiers 3-7 24 20
  16 12 8, was 24 12 0 0 0) and the evasion at shift 4 everywhere (was
  5-6), its cap 176..144 (was 160..96); `TS_DMG` tiers 3-7 60 70 78 86 92
  (was 76 80 84 88 92); the PICKET's WARDEN from tier 5, aimed (`lead` 3),
  `cool` 8; TURN +20/40/60% (was +10/20/30), SPEED +10/20/30% (was
  +5/10/15), CAPACITY +40 a grade (was 25), JINK x4 (was x2). Before ->
  after (WREN with a FLINT, MID tiers 3 / 4, won %): stock 39 / 22 -> 72 /
  28; TURN3 67 / 58 -> **97 / 97** (on screen 87-90 -> 93-94%); SPEED3 36 /
  19 -> **81 / 53**; RATE+PWR3 97 / 83 -> 100 / 97; CAPACITY3 39 / 22 ->
  83 / 28 (and 19% less of the pool lost a minute under fire); JINK 39 /
  22 -> 78 / 28 (the enemy's beam hits 64-69% -> 43%); ALL 100 / 92 ->
  100 / 100, damage taken 41 / 56 -> 18 / 29% of the pool. The stock WREN
  still loses late (tiers 5-7: 2 / 0 / 25% won) - a first run CAN die to
  combat. `ttk`'s MID, LATE and END targets were re-targeted (the bands
  fly UPGRADED fits; a fight is decided, not outlasted - the END fights
  that stalemated at the playbot's cap resolve in 81 s): `regulus-ttk`
  meets every band, its known failure cleared. The playbot
  (`rrplay.py campaign -n 12 --runs 3 --cls WREN --policy competent`, the
  fight table, 36 runs, before -> after): runs killed 58% -> 33%, stranded
  39% -> 61% (they get further: 8.6 -> 10.0 lanes - the fuel wall binds
  again); fights lost by tier t3 2/107 -> 0/117, t4 7/81 -> 5/149, t5
  8/70 -> 5/119, t6 2/11 -> 0/46, t7 1/3 -> 1/21, t8 - -> 1/16; the FEDS
  PICKET lost 31% -> 9% of its fights, the PROWLER 13% -> 4%; the median
  fight 76 -> 91 s, hull lost a fight 8.1 -> 4.3. Seen there too: the
  slower-turning runners (jalopy, magpie, the raiders and lanterns) more
  often end a fight neither won nor lost (fled or driven off: 46-81% of
  their fights) - the next pass's question, with the stalemates.
  Readings: the competent WREN's stranding falls from 70% to 30% and its
  runs end two columns further on (1.2 -> 3.6), now mostly to combat from
  tier 4; **capacity is what carries a run** - each JUMP TANK level lowers
  stranding and moves the end a column fraction on (3.55 -> 3.75 -> 4.05
  -> 4.65), and with JUMP TANK III or an ATLAS's 6 units the bot reaches
  REGULUS (4 and 6 runs of 20, where the old routing at 6 units reached it
  in 2 and 0); the novice (careless: `fuel_margin` 0, slips) still strands
  a third of its WREN runs - the owner's "a first WREN run or two can die
  of a fuel mistake". The OLD rows' baseline for the WREN was taken
  before 24.4.1.4 (the backward pay and refund); the rest after.
- **Backward missions pay x3 and refund part of the way back** (BUILT
  2026-12-13, REGULUS-SPEC 24.4.1.4, `RR_ABI` 187): `BACK_MULT` 2 -> 3;
  a DONE that ends deeper than its giver's node refunds `BACK_JF` 2 units.
  The note below ("must pay for the trip back") is answered by it.
- **MISSION CRATES WEIGH; THE LOAD MEASURED** (2026-12-13, REGULUS-SPEC
  19.3; the owner: *"Crates can have a weight, yes; I don't know if 2 is
  appropriate, we have not tuned the weight-to-turn-loss ratio yet"*).
  BUILT: the LOAD (`rrship.run_cargo`, STN's `rd_derive`) weighs a mission
  crate (`I_MSN0` + slot) at CRATE's mass 2, as STN's panel (`hold_mass`)
  always did - it weighed 0 in flight. The ratio is NOT retuned here; this
  is the measurement for the pass that does. The rule (19.3 step 4): `f =
  (mass << 8) / (mass + (cargo >> 2))`, at least 128 (half), on
  `speed_max`, `rev_max` and `turn_rate` (at least 32); ACCELERATION is not
  loaded. Stock classes, turn rate / top speed and % lost (empty; 1 and 2
  crates; every cell a full stack of FOOD, 10 t, and of ORE, 20 t):

  | class | hull mass | cells | empty | 1 crate | 2 crates | full FOOD | full ORE |
  |---|---|---|---|---|---|---|---|
  | WREN | 40 | 6 | 140 / 2700 | 0% | -3% / -3% | -28% / -27% (60 t) | -44% / -43% (120 t) |
  | KITE | 25 | 3 | 160 / 4200 | 0% | -4% / -4% | -22% / -22% (30 t) | -38% / -38% (60 t) |
  | PILGRIM | 70 | 16 | 128 / 2600 | 0% | -2% / -2% | -37% / -37% (160 t) | -50% / -50% (320 t, floor) |
  | CORSAIR | 45 | 4 | 171 / 3100 | 0% | -3% / -2% | -19% / -18% (40 t) | -31% / -31% (80 t) |
  | MAGPIE | 60 | 12 | 150 / 2900 | 0% | -2% / -2% | -34% / -34% (120 t) | -50% / -50% (240 t, floor) |
  | LANTERN | 30 | 4 | 144 / 3800 | 0% | -4% / -4% | -25% / -25% (40 t) | -40% / -40% (80 t) |
  | ATLAS | 120 | 28 | 128 / 1800 | 0% | -2% / -1% | -38% / -37% (280 t) | -50% / -50% (560 t, floor) |
  | MASTIFF | 90 | 6 | 171 / 2000 | 0% | -2% / -1% | -15% / -14% (60 t) | -25% / -25% (120 t) |

  `cargo >> 2` truncates, so the first 3 t are free on every class: ONE
  crate (2 t) costs nothing, the second is the first loss; on top of other
  cargo a crate costs its half-tonne. The floor (half) is reached at 100 t
  (KITE) to 476 t (ATLAS). Combat (`rrsim.py balance`'s `fight_stats`, a
  stock WREN, the eight `BAL_ROWS`, 24 seeds, 192 fights a cell; won % /
  lost % / on-screen %): tier 3 empty 71 / 26 / 70, 1 crate the same, 2
  crates **54** / 34 / 69, 7 crates 43 / 38 / 67, a full hold of FOOD 25 /
  50 / 58; tier 4 empty 46 / 38 / 75, 2 crates 39 / 38 / 73, 7 crates 37 /
  38 / 72, FOOD 25 / 38 / 63. By row at tier 3, empty -> 2 crates: PROWLER
  67 -> 21, RAIDER 92 -> 54, LANTERN 79 -> 50, TALON 29 -> 4 won; the
  RAIDER's and LANTERN's lost stay 0 (the fights run to the cap: a chase
  the WREN no longer closes); PICKET, CUTTER, GUNSHIP and WARDEN do not
  move. (Reproduce: `bal_fit` with the record's cargo fed to
  `derive_fields` - `player_stat` flies a record unloaded today.)
  **Recommendation.** CRATE's 2 is sensible: a unit of ORE weighs 2, and
  a crate is a one-unit cell, so a crate cell is among the lightest cells
  of cargo (only EFFECTS, 1, is lighter); with the free 3 t a lone delivery is not felt, which
  suits a courier job. The per-tonne slope is mild (3% at 4 t on a WREN)
  and a full trade hold costing a quarter to a half of the ship is the
  trader's trade-off as designed. What is too strong is not the slope but
  the bench's KNIFE EDGE: a 3% turn-and-speed loss takes 17 points of
  tier-3 wins, because the WREN is at near parity with the fast rows
  (PROWLER, RAIDER, LANTERN, TALON) and any loss turns a chase into a
  timeout. The balance pass should widen that margin (the WREN's parity
  with those rows) before touching `LOAD_SH`, and may consider loading
  `turn_rate` less than `speed_max` (turn is king, 26.15) or a stated free
  allowance rather than the truncation's accidental 3 t. Courier missions
  that hand out several crates will cost fights at tier 3 as it stands.
- **The F9 recorder's disk filled** during the owner's play (a tier-4
  PICKET fight did not save): the recordings disk needs room, or the
  recorder a clearer "disk full" message.

## Open questions for the owner

Questions 1, 2, 3 and 5 are answered (2026-12-11) and their answers are in
the contract: 27.1.7-27.1.8 and 27.7 (STRANDING, no debt for fuel), 27.1.6
and 27.9 (ADRIFT unchanged), 27.1.9 and 29.1 (the price scale is the
balance pass's), 28.1.2 and 28.4 (TRADES is the default role).

4. **`HUMAN_K`**: the owner will make recordings (F9) to turn the bot's
   seconds into theirs (26.5).

Questions 6-9 (contraband) are answered (2026-12-11) and their answers
are in the contract: 28.11.1 and 28.11.3 (the goods as designed; the back
room rolled and every sale a gamble, as a talk), 28.11.9 (the PRIESTHOLE
at SCALLYWAGS stations), 28.11.15 (STN 58 -> 59 KB accepted).

**New, from those answers and the LAND decision** - the recommendations
stand unless the owner says otherwise:

10. **STN may cross 59 -> 60 KB** - **DECIDED (2026-12-11): accepted**;
    the cuts go to the coming memory pass.
11. **A surface market** - **DECIDED (2026-12-11): it sells its node's
    PRODUCES goods and WANTS ONE good** (not produced, demanded or banned
    in the node), bought at the TRADES bid up to 6 units - rule 3 holds
    because that bid is no higher than `BID_T` (28.12.3).
12. **Settled planets and gas giants roll events at a station's 10%** -
    **DECIDED (2026-12-11): yes**.
