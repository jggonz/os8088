# REGULUS RUN: the CREDITS economy - measured, then a proposal

The owner, 2026-12-14 (in-game CREDITS, CR - not the meta CROWNS):
*"Right now I am earning far too much; I can have bought all the tier 3
upgrades I want by the third jump, and a weapon included with tier 3
upgrades by the fourth. Mostly, that seems to be mission pay. Do we have a
'base pay' number we can adjust? Missions need to balance against trade and
encounters, so first let's get numbers. We could also look at capping the
mission gen to 4 per system (regardless of the number of stations), because
it's the 'lots of stations' systems that earn so much."*

**This pass is MEASUREMENT. No balance number moved**; part 6 is a
proposal for the owner to react to. Every figure below is the host models'
(`rrmsn`, `rrship`, `rrgal`, `rrenc`, `rrplay`) on the tree of this commit,
produced by `tools/rrecon.py` (new; `--selfcheck`). Nothing here is
predicted for real hardware: it is an economy, not a timing.

Related: docs/REGULUS-SPEC.md 24.8 (pay), 24.9 (the board), 28 (trade);
docs/plans/REGULUS-ECONOMY-PLAN.md (fuel and trade by role);
docs/REGULUS-PLAYBOT.md (the playbot this rides on).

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
python3 tools/rrecon.py play -n 100 --frac 1.0  [--cap 4 --rule row] -j 4 --json p100.json
python3 tools/rrecon.py play -n 100 --frac 0.75 [--cap 4] -j 4 --json p75.json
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

## 5. PROPOSAL: a 5-grade upgrade ladder (NOT implemented)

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

## Stories (none started: the owner chooses)

- [ ] C1 the cap: `cap_pick`'s chosen rule in `rrmsn.Run.board` and TLK's
      `st_bget`, the census re-run, 24.9 amended.
- [ ] C2 a `PAY_R` step if wanted after C1 (host + emitted, recordings).
- [ ] C3 the 5-grade ladder (part 5): SPEC 12.7.5 / 26.15 amended first,
      then rrship, rrderive.inc, STN, the save step.
- [ ] C4 `rrecon play` re-run on the result; this file's tables replaced.
