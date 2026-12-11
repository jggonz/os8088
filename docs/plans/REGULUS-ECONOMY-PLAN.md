# REGULUS: combat by tier, jump fuel in units, trade by role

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

The contract is docs/REGULUS-SPEC.md **26** (combat), **27** (jump fuel),
**28** (trade) and **29** (how they meet and the order). **Everything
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

## Wave A0 - the measure (host only)

- [ ] `rrsim.new_state` from a SHIP RECORD (`rrship.derive`): a run class
      and fit, not only the three host presets.
- [ ] `rrsim.py ttk`: bands EARLY (tiers 0-2), MID (3-4), LATE (5-7), END
      (25.8's fights); every ladder class of the band; `TTK_FITS`; the
      policies ENGAGE, PARK, JOUST, PASSIVE; median, 10th and 90th
      percentile, WON/LOST/ESCAPED, damage taken, AI states (26.5).
- [ ] The BASELINE table at `RR_SIMVER` 57, written into 26.1 in place of
      the scratch probe.
- [ ] `HUMAN_K` calibrated from the owner's recordings (F9; the owner
      makes them - open question 4) and the bot's on the same matchups
      and seeds.
- [ ] `ttk --check` against `TTK_TARGET`, with `AIT_RULE` off as its red
      arm - which must FAIL at MID and up (the exploit, today).
- Rows: `t_regulus_sim` (host). Moves no guest byte.

## Wave A1 - the AI tier table (FLT)

- [ ] `rrsim.AIT` (8 x 8 bytes) emitted as `fs_ait`; the sim block's
      `epress`, `ecommit`, `ppark` (387 -> 390 of 768).
- [ ] PRESSURE (damage in, decay out), the flee rule and EVADE behind
      `resolve` and `commit_t`; TURN AND FIGHT from BREAK and EVADE under
      `turnback` (one recorded draw) (26.3).
- [ ] THE PARKED PLAYER: `ppark`, `park_t`, BORESIGHT, STRAFE, STANDOFF
      (26.4); `aim_sh`, the lateral `lead`, `msl_add` (26.2).
- [ ] FLT's `fl_decide` / `fl_efire` equal `rrsim` tick for tick; every
      recording re-made at the new `RR_SIMVER`; red arms per rule
      (`AIT_RULE`, and each mode off) part some recording.
- [ ] `make regulus`: FLT's growth read off `rrbudget: W1` and quoted in
      bytes (estimate ~550-600; W1 24 -> 25KB).
- [ ] `ttk --check`: PARK no longer beats ENGAGE at MID, LATE, END.
- Rows to name: `t_regulus_sim`, `regulusflight`, `regulusframe`,
  `regulus-intercept-hail` (a parley's HOLD is untouched),
  `regulus-civil-exact` (a civil ship's AI untouched),
  `regulus-mission-flown` (the end fights), `t_regulus_budget`,
  `regulusmega`.

## Wave A2 - the tier scale and the first balance

- [ ] `TIER_SCALE` (8 x 4 bytes) replaces `enemy_tier`'s formula; the
      formula's numbers are its first rows (a no-change commit), then the
      proposed rows (26.6).
- [ ] `ttk --check` meets `TTK_TARGET` in every band (EARLY 45-75 s
      human, MID 105-210, LATE 180-300, END 240-360), or the numbers that
      cannot are reported to the owner with the table.
- [ ] 26.7's other levers tried on the host only where a band misses.
- Rows to name: `t_regulus_sim`, `regulusflight`.

## Wave B0 - the fuel model on the host

- [ ] `rrgal.lane_cost` (`LCOST_L1` 28, `LCOST_L2` 41) and its
      distribution re-measured (27.3: 29 / 49 / 22%).
- [ ] The node flags `NF_JFUEL`, `NF_JCACHE` in the node record's byte 2
      (bits 3 and 7); G-F3's draws; `fuel_repair` (27.6).
- [ ] `rrgal.py fuelcheck`: the structural walk 100% over galaxies
      1-5,000, its red arm (the repair off) failing; `economy_table`'s
      `minimal` policy and its rate per class (27.8).
- [ ] `rrgal.lane_label` and its check (every cell on the map, off nodes,
      off other digits; at least `LABEL_MIN` placed).
- [ ] The content pass: every `give`/`need`/`take`/`lose JFUEL n` (19
      lines) re-read in UNITS, held to `JF_GRANT_MAX` by `rrtalk --check`.
- Rows: host only (`t_regulus_gal`, `t_regulus_talk`, `t_regulus_ship`;
  `lane_label`'s check joins `regulus-gal-mapx`).

## Wave B1 - units, the start, the stock, STRANDING (NAV, SCR, STN, SHL)

- [ ] The tanks in UNITS (`jtank` 4-8, `jcrown` 1); `LANE_FUEL` retired;
      the pips `jfuel`/`jcap`; `RRFU_JLOW` under `jlow` (27.5).
- [ ] A run starts with the jump tank EMPTY; the perk RESERVE CAN
      (`OP_JFUEL`, `perk_jfuel` 1).
- [ ] `nv_t_lane0` charges `lane_cost(llen)`; `NO JUMP FUEL` short of it.
- [ ] Stations: a fuel node's first station 1-2 units, the others under
      `jstock2`, none elsewhere; home 2; 90 CR a unit; REFUEL's step a
      unit; the drop of a full station table prefers a record with
      nothing sold.
- [ ] The generator's flags and REPAIR in NAV's `rrgalg.inc`; the forced
      FUEL CACHE in `rrsite`; GEN's byte 15 from the flags.
- [ ] STRANDED = (F) AND NOT P AND NOT A - the tank short of every lane
      out, no unvisited POI (`RRRN_VMAP`'s BEEN-AT word against the POI
      count), and not enough buyable here now (27.7); tested at the
      arrival, after a DOCK or a TALK, and when `si_tick` sets the last
      clear BEEN-AT bit; the arrival NOTE `BUY FUEL HERE: TANK LOW`. No
      sale on credit. (A+), the sale value of the hold counted in (A),
      lands with C1's price engine if the owner keeps it.
- [ ] The gate page's `IT TAKES c JUMP FUEL OF YOUR n.`; the map's top
      line `JUMP FUEL n`; the WAY line's cheapest-fuel route.
- [ ] REGULUS.SAV v16; `RR_SIMVER`, `RR_ABI`, `GENVER`, `GALVER` +1;
      every `gen-`, `lane-`, `fuel-` recording re-made.
- [ ] `make regulus`: NAV, SCR, STN, SHL growth in bytes against their
      idle (estimates: NAV ~+485 of 622, SCR ~+120, STN ~+15, SHL ~+40).
- Rows to name: `t_regulus_nav`, `t_regulus_navmod`, `t_regulus_gal`,
  `t_regulus_ship`, `t_regulus_talk`, `regulus-site-exact`,
  `regulus-gen-exact`, `regulus-hold-exact` (STN's REFUEL), `regulus-gal-exact`,
  `regulus-lane`, `regulus-lane-exact`, `regulus-fuel`,
  `regulus-fuel-events`, `regulus-route`, `regulus-dock`,
  `regulus-run-new`, `regulus-run-save`, `regulus-save-exact`,
  `regulus-slots`, `regulus-result-scene`, `regulus-enc-exact`,
  `t_regulus_budget`, `regulusmega`.

## Wave B2 - the map's digits, the content

- [ ] The digits on the galaxy map: small font (CGA, mode 0Dh), 8x8
      (Hercules), opaque, the lane's ink, the warning ink past the tank,
      drawn between the lanes and the names; a step redraws its two.
      Looked at on all three adapters, the lone Hercules (1bpp) first.
- [ ] The content's JFUEL amounts as B0 re-read them, shipped.
- Rows to name: `regulus-gal-mapx` (`t_regulus_galmap.py`), `regulus-gal-map`,
  `regulus-enc-fifty`, `regulus-talk`.

## Wave C0 - trade on the host

- [ ] `node_econ`, `good_role`, `role_price` (`ROLE_PCT`, `vary_g` 3),
      `STOCK`, `CAP`, the NEED and its recovery, `run_trade`'s records
      and their drop (28.3-28.5).
- [ ] `rrship.py tradecheck`: rule 3 exact over galaxies 1-2,000 (red arm:
      no exclusion), the TRADER and STAY policies against
      `TRADE_TARGET`, the unrecovered drops under `TR_DROP_MAX` (28.8).
- [ ] `role_prices` for the INTEL page; the economy measured together
      with B's fuel (29.1).
- Rows: host only (`t_regulus_ship`).

## Wave C1 - the market on the guest (SCR's engine, STN's page, the save)

- [ ] The price engine in SCR behind an export row STN far-calls; rule 2
      confirmed (SCR resident whenever STN runs).
- [ ] STN's market: stock left, the cap's `NOT BUYING`, the role's words,
      the DEMANDS bid falling as it is sold to; every good in one of the
      four roles at every market (TRADES the default, 28.1.2); the
      records written.
- [ ] `run_trade` (64) and `run_mkind` (32) in the RUN block's saved part
      (734 -> 830); NAV stamps the kinds with the key; REGULUS.SAV v17;
      `RR_ABI` +1.
- [ ] `make regulus`: SCR (estimate ~+900: M3 28 -> 29KB), STN (~+340, its
      segment 57.1 -> ~57.5KB of 64), NAV (~+30) in bytes.
- Rows to name: `t_regulus_ship`, `regulus-dock`, `regulus-hold`,
  `regulus-hold-exact`, `regulus-intel`, `regulus-run-save`,
  `regulus-save-exact`, `regulus-slots`, `t_regulus_budget`,
  `regulusmega`.

## Wave C2 - INTEL and the balance pass

- [ ] The INTEL page's PAYS / SELLS by role for ten goods; the detail
      panel's `MADE HERE` / `FROM NEARBY` / `TRADED` / `WANTED`.
- [ ] The final rebalance across A, B and C: the knobs edited, the three
      host checks green, the numbers reported to the owner.
- Rows to name: `regulus-intel`, `regulus-intel-sites`, `regulus-dock`.

## Open questions for the owner

Questions 1, 2, 3 and 5 are answered (2026-12-11) and their answers are in
the contract: 27.1.7-27.1.8 and 27.7 (STRANDING, no debt for fuel), 27.1.6
and 27.9 (ADRIFT unchanged), 27.1.9 and 29.1 (the price scale is the
balance pass's), 28.1.2 and 28.4 (TRADES is the default role).

4. **`HUMAN_K`**: the owner will make recordings (F9) to turn the bot's
   seconds into theirs (26.5).
