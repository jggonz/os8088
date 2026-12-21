# REGULUS RUN: weapon prices against what a person gets out of them - a PLAN

The owner, 2026-12-15: *"First three systems in my new run are feeling
decent, balance wise. Lets do a pass on weapon balance vs credit cost.
This isn't strictly dps - a human doesn't hit with non hitscan weapons
always - so first make a plan for me. What should weapon credit costs be,
and why?"*

**Status (2026-12-16): BUILT at `RR_SIMVER` 81 - REGULUS-SPEC 12.7.5.4
(the weapons, the rounds, the prices), 26.5.1 (the time targets) and
26.16.3 (the MASTIFF's turn).** The owner's decisions on it: B1 resolved
the other way round - FLINT and the grade rule kept, every other weapon
brought UP to the upgraded FLINT's curve (a per-weapon POWER STEP);
B2 (the bolts made two weapons, a wider fuse, the pip of 13.7), B3 (a rack
of about three kills, rounds that break even against a kill's loot), B4
and B5 built; prices "slightly higher than the proposals, though still
lower than today's", FLINT 400 - section 9. R1 (resale) is not this
plan's: it went to its own pass. Everything below this line is the plan
as written on 28b853a78, kept for its measurements.

**The plan's status as written: a PLAN. Nothing is built; no shipped byte and no game constant
moved.** Every figure is the host models' on commit 28b853a78
(`RR_SIMVER` 80: the missile retune of REGULUS-SPEC 12.7.2.3, the turn by
class of 26.16.2, round 4 of docs/plans/completed/REGULUS-CREDITS-PLAN.md), flown
by the PERSON (REGULUS-SPEC 26.17, `PERSON_K` 1.10) - the pilot made of key
presses that overshoots and never leads a target, because the owner's
point is what a person lands. The BOT (wave A0's perfect-aim pursuit) is
flown beside it only to show how much of a weapon's value is skill.
Nothing here is predicted for real hardware: it is combat and money, not
timing.

Related: REGULUS-SPEC 12.7.3 (the weapon table), 12.7.5 (upgrades and
resale), 12.7.5.1 (the minimum step), 12.7.5.3 (the five grades and the
ladder), 12.7.2.3 (the LURCHER at 60, a round 25 CR), 19.10.3.2 (kill
drops by tier), 26.17 (the PERSON); docs/plans/completed/REGULUS-CREDITS-PLAN.md
round 4 (the income this prices against).

## Summary

**Three findings decide the prices:**

1. **An upgraded FLINT is as good as any bought beam except SCEPTRE.**
   RATE + POWER at grade 3 (1,350 CR) makes the free FLINT kill **4.2x**
   faster; the same 1,350 CR on an ARBALEST makes it 1.3x faster. The
   cause is the minimum step (12.7.5.1): POWER adds at least +1 damage a
   grade, so on a 2-damage weapon (FLINT, VIGIL, THRESHER, WARDEN) it is
   **+50% a grade** and POWER 5 is **3.5x** the damage - on LONGSHANKS'
   18 it is the honest +7.5%. A bought beam is therefore worth only its
   head start before the player has bought grades, and the prices today
   (1,300-1,600) charge for an advantage that is gone by about the fourth
   jump. (Measured: with POWER as an honest percentage the same bench
   puts LONGSHANKS and ARBALEST at 2,000-2,500 CR of value - today's
   prices would be about right in that game. Section 4.)
2. **Six weapons do not work for a person at any price** - a balance fix
   each, not a price (section 5): the two BOLTS (SAKER, SERPENTINE) land
   ~20% of their shots for the PERSON and win **0-1%** of fights (the BOT
   wins ~60% with the same weapons: the PERSON aims at the ship, and
   nothing on the glass shows a bolt's lead); the three AMMUNITION GUNS
   (THRESHER, FOWLER, WARDEN - the ATLAS's stock gun) **run dry inside
   one fight** and win no tier-4+ fight against a heavy, and their rounds
   cost 100-225 CR a fight; CORONA (a mission chain's reward) is starved
   of energy and wins 25%.
3. **Missile rounds other than the LURCHER's cost 6-8x as much per point
   of damage** (STARLING 339 CR per 100 damage landed, PALL 376, ROOK 492,
   against the LURCHER's 59): a STARLING, PALL or ROOK fight costs 230-390
   CR of rounds, about what a fight earns.

**The proposed table** (CR at the level 100; a station multiplies by its
level, 100-130 by tier, +-12% its own draw). Section 3 is the rule that
produces it, section 4 each row's reason.

| weapon | kind, mount | where | now | **proposed** | round now -> **proposed** | the reason, short |
|---|---|---|---|---|---|---|
| FLINT | beam (hitscan), L | stock on six hulls; tier 0 | 250 | **250** | - | the anchor: the free gun every other is measured against |
| LURCHER | missile, L | stock alt; tier 0 | 300 | **300** | 25 -> **25** | the owner's numbers (12.7.2.3); the missile anchor |
| ARBALEST | beam (draw), M | tier 2 | 1,500 | **650** | - | the best weapon a person can buy bare (2.6x FLINT, 92% won) - but its grades barely move it (B5) |
| VIGIL | beam (heat), M | tier 2; enemy loot t2-4 | 1,400 | **550** | - | worse than FLINT bare, as good at grade 3 for HALF the ladder (RATE is refused on it) |
| CRESSET | beam (heat), M | tier 2 | 1,300 | **400** | - | 1.8x FLINT bare, the best against heavies of the cheap beams; equal to FLINT by grade 3 |
| LONGSHANKS | beam, M | tier 1 | 1,600 | **400** | - | 1.4x FLINT bare (1.8x against the fast rows), long range, two-thirds FLINT's energy; equal to FLINT by grade 3 |
| STARLING | missile (pair), M | tier 3; enemy loot t5+ | 1,500 | **400** | 40 -> **8** | lands two-thirds of a LURCHER rack's damage a fight; its rounds priced at the LURCHER's CR per damage |
| PALL | missile (EMP), M | loot only (t3+) | 1,800 | **500** | 150 -> **25** | a LURCHER's worth of damage plus the EMP; rounds at twice the LURCHER's CR per damage for the EMP |
| ROOK | missile, H (ATLAS only) | loot only (t4+) | 2,400 | **600** | 200 -> **60** | 80 damage a fight; the ATLAS's only alt; rounds at the LURCHER's CR per damage plus a little |
| SCEPTRE | beam (self-aimed), M | loot only (1 in 32 kills, t5+) | 2,800 | **2,400** | - | the one weapon better than an upgraded FLINT (3.6x bare, 2.2x at grade 3); priced at its ladder value; a person aims it better than the BOT |
| SAKER | bolt, M | MASTIFF stock; tier 0 | 500 | **300** (floor) | - | **B2**: a person lands 21%, wins 0% - fix first, then re-price |
| SERPENTINE | bolt, M | tier 0; enemy loot t3-4 | 1,500 | **300** (floor) | - | **B2**: a person lands 19%, wins 1% |
| THRESHER | gun, M | tier 1; enemy loot t5+ | 1,200 | **300** (floor) | 1 (B3) | **B3**: dry in one fight (240 rounds), 224 CR a fight in rounds |
| FOWLER | gun (burst), M | tier 0 | 900 | **300** (floor) | 3 (B3) | **B3**: dry in one fight (40 rounds), 101 CR a fight |
| WARDEN | gun (self-aimed), M | ATLAS stock; tier 2 | 1,300 | **300** (floor) | 1 (B3) | **B3**: dry in one fight, 187 CR a fight - the ATLAS's own gun |
| CORONA | beam (nova), M | rare (a chain's reward) | 0 | **0** | - | **B4**: starved of energy, wins 25% |
| LODESTONE | missile (true), M | rare (a chain's reward) | 0 | **0** | free (a round back a jump) | the best missile (125 damage a fight, unflared, free rounds) - right for a chain's prize |

Separately, **balance fixes** (section 5), most important first: **B1**
POWER and RATE on small numbers (the cause of finding 1); **B2** the bolts
(a lead cue, or faster bolts / a wider fuse); **B3** the ammunition guns
(a rack that lasts a fight, rounds that cost what a free beam's shot
does); **B4** CORONA; **B5** the ARBALEST's grades act on the wrong half of
its cycle. And one MARGIN in resale (R1, section 6): a weapon bought at a
cheap friendly station and sold at a dear one late can sell for more than
it cost.

**What the price change does to the run** (`rrecon play`, the honest
buying WREN, 30 galaxies, before and after - section 6): the player buys
no weapon in either (the measurement END_ORDER buys none), so the change
reaches it through the kill drops - **pods 5,184 -> 4,448 CR a run (21% ->
19% of gross, the target is 20%)**, gross down ~3%. Nothing else moved.

**My recommendation**: decide **B1** before the prices, because it
decides which world the prices are for. If POWER stays as it is, adopt
the table: weapons become cheap side-grades and the ladder is the
progression. If B1 lands (honest percentages), weapons become the
progression and today's 1,300-1,600 are close to right for the working
beams - re-measure and re-price then. B2-B5 are needed in either world.

## 1. The inventory

A weapon is a row of `rrship.WEAPONS` (REGULUS-SPEC 12.7.3); its damage is
per hit before the class's bonus and the enemy's armour, its cool in
ticks (36.41 a second), its range in units of 128 hu. A hit's SPLIT
(12.7.2) scales it against shields and hull: +2/-2 is x1.25 / x0.75.

| weapon | kind | mount | dmg / cool / energy / range | rack x (1 + reserve racks), round CR | special | value CR | sold | resale (75% of the ask) |
|---|---|---|---|---|---|---|---|---|
| FLINT | beam: HITSCAN, aim area 14 | L | 2 / 14 / 9 / 20 | - | - | 250 | stock (WREN, KITE, CORSAIR, PILGRIM, LANTERN, MAGPIE); tier 0+ | ~190 |
| SAKER | bolt: PROJECTILE, speed 32, fuse 16 | M | 18 / 24 / 20 / 40 | - | - | 500 | MASTIFF stock; tier 0+ | ~375 |
| LURCHER | missile: LOCK 18 ticks, turn 2 | L | 60 / 36 / 0 / 32 | 3 x 4, 25 | flared 64/256 | 300 | stock alt; tier 0+ | ~225 (rounds unpaid) |
| VIGIL | beam: hitscan, area 10 | M | 2 / 4 / 3 / 16 | - | HEAT 8 a shot; split +2/-2 | 1,400 | tier 2+; enemy fits from t2-4 | ~1,050 |
| LONGSHANKS | beam: hitscan, area 6 | M | 18 / 72 / 30 / 40 | - | pierce 32 | 1,600 | tier 1+ | ~1,200 |
| THRESHER | gun: hitscan rounds, area 20 | M | 2 / 4 / 0 / 20 | 240 x 4, 1 | pierce 32; split -2/+2 | 1,200 | tier 1+; enemy fits t5-6 | ~900 |
| FOWLER | gun: a BURST cone | M | 10 / 24 / 0 / 8 | 40 x 4, 3 | pierce 16; split -2/+2 | 900 | tier 0+ | ~675 |
| WARDEN | gun: SELF-AIMED, the front hemisphere | M | 2 / 6 / 0 / 18 | 240 x 5, 1 | - | 1,300 | ATLAS stock; tier 2+; enemy (PICKET) t5 | ~975 |
| SERPENTINE | bolt: projectile, speed 28, fuse 16 | M | 22 / 30 / 30 / 32 | - | split +4/-3 | 1,500 | tier 0+; enemy fits t3-4 | ~1,125 |
| STARLING | missile: TWO a press, lock 9 | M | 14 / 54 / 0 / 24 | 8 x 3, 40 | PAIR: each its own decoy draw | 1,500 | tier 3+; enemy fits t5+ | ~1,125 |
| ROOK | missile: lock 36, slow (14) | H | 120 / 144 / 0 / 40 | 2 x 3, 200 | pierce 128; split -4/+4 | 2,400 | loot only (t4-5 heavies) | ~1,800 |
| PALL | missile: lock 18 | M | 30 / 72 / 0 / 32 | 2 x 4, 150 | EMP: shields, a stalled recharge, energy taken; no hull damage | 1,800 | loot only (t3+ raider, lantern, jalopy) | ~1,350 |
| CRESSET | beam: hitscan, area 40 | M | 3 / 6 / 4 / 8 | - | HEAT 12 a shot; short range | 1,300 | tier 2+ | ~975 |
| ARBALEST | beam: DRAWN (64 ticks), loosed on release | M | 6 (+ draw / 3) / 18 / 1 a drawing tick / 32 | - | pierce to 128 at full draw | 1,500 | tier 2+ | ~1,125 |
| CORONA | beam: NOVA, everything in range | M | energy / 8 / 180 / 200 at least / 16 | - | all the energy | 0 | rare (chain 2) | ~0 |
| SCEPTRE | beam: SELF-AIMED, all round | M | 3 / 8 / 10 / 20 | - | - | 2,800 | loot only: 1 in 32 kills from tier 5 | ~2,100 |
| LODESTONE | missile: lock 18, unflared | M | 50 / 48 / 0 / 40 | 3, no reserve: a round back a jump | TRUE: no flare decoys it | 0 | rare (a chain's) | ~0 |

THISTLE (an AUTO, 800 CR) is a utility's numbers and is left out: it is
priced with the utilities.

**Where they are sold.** A station's weapon pool is every row not LOOT or
RARE whose shop tier is at most the station's (`shop_weapons`); a station
under tier 2 draws ONE weapon from it, tier 2+ two (`station_rec`), and
only a station with a market shows them. The tier follows the column, a
step either way (`rrgal`), so: **column 0-1** FLINT, SAKER, LURCHER,
FOWLER, SERPENTINE (and LONGSHANKS, THRESHER from tier 1); **column 2+**
adds VIGIL, WARDEN, CRESSET, ARBALEST; **column 3+** STARLING. The loot
weapons enter a run as a kill's drop (19.10.3.2): the dead ship's own
mounts at its tier, and SCEPTRE 1 kill in 32 from tier 5.

**Resale and fees** (12.7.5; `rrship.sell_price`, `item`, `fit_fee`): a
station pays **75% of its own asking price** (its level 100-130 by tier,
+-12% its own draw, the faction's standing x81%-112%); an UPGRADED
instance is worth its bare value plus **half** its grades' summed ladder
price, so grades come back at 0.5 x 75% = **37.5%** of what was paid; a
weapon's rounds go with it unpaid. Fitting or swapping costs 10% of the
value (upgrades whole), 25 CR at least.

## 2. What each weapon is worth to a person (measured)

### 2.1 The bench

Every weapon fitted ALONE on a CORSAIR's gun mount (M; the alt EMPTY), or
a missile on the CORSAIR's alt beside its stock gun (FLINT + RATE 1 +
RANGE 1), ROOK on the ATLAS (the only H alt) beside its stock WARDEN;
flown by the PERSON and by the BOT, ENGAGE, against two FAST rows
(RAIDER, PROWLER) and two HEAVY rows (GUNSHIP, WARDEN) at tiers 1, 4 and
7, six seeds each: **72 fights a weapon a pilot** (`rrsim.fight_stats`'
fight, with the attribution below), the 450 s cap (`TTK_CAP`). The
weapon's grades are 0 unless a column says G3 (RATE 3 + POWER 3) or G5;
where a weapon refuses RATE (VIGIL, THRESHER: cool 4) its G3 is POWER 3
alone and costs half.

- **Kill speed** = enemy shield + hull destroyed per second of fighting,
  every fight pooled: a fight won adds the enemy's pool, a fight lost,
  fled or timed out adds its time and no kill. It is in the simulation's
  seconds; x `PERSON_K` 1.10 for the owner's. It is the one number that
  asks the question the shop asks - does this end fights?
- **Hit %**: a beam's or gun's shots that hit; a bolt's hits are the
  ticks the enemy lost points with no beam or missile hit; a missile's
  launches that hit (a STARLING press is two missiles, so over 100%).
- Rounds a fight and CR a fight at the level 100.

Noise: 72 fights a cell, the late tiers' timeouts weigh most; a kill
speed is good to about +-15%, and two weapons inside that of each other
are equal here.

### 2.2 The guns (the GUN mount, grade 0 unless noted)

| weapon | hit % (PERSON / BOT) | won % | **kill speed** | x FLINT | fast / heavy rows | BOT kill speed | PERSON / BOT | **G3** | **G5** | energy a s (starved %) | rounds, **CR a fight** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FLINT | 80 / 93 | 76 | **2.31** | 1.00 | 2.67 / 2.00 | 3.22 | 0.72 | **9.73** | **17.95** | 20.7 | - |
| LONGSHANKS | 74 / 89 | 83 | **3.30** | 1.43 | 4.83 / 2.36 | 6.03 | 0.55 | 8.30 | 11.21 | 14.5 | - |
| CRESSET | 83 / 95 | 72 | **4.05** | 1.76 | 2.95 / 4.81 | 5.06 | 0.80 | 8.51 | 15.86 | 10.7 | - |
| VIGIL | 79 / 96 | 58 | **1.63** | 0.71 | 1.42 / 1.81 | 1.93 | 0.84 | 9.51 (POWER 3 only) | 13.63 (POWER 5 only) | 12.8 | - |
| ARBALEST | 76 / 91 | **92** | **6.07** | 2.63 | 6.89 / 5.64 | 8.98 | 0.68 | 7.95 | 8.52 | 25.3 | - |
| SCEPTRE | 100 (self-aimed) | 82 | **8.39** | 3.64 | 6.74 / 9.44 | 7.13 | **1.18** | **21.50** | **29.50** | 37.5 (9%; 54% at G5) | - |
| SAKER | **21 / 51** | **0** | **0.00** | 0 | 0 / 0 | 5.16 | **0.00** | 0.01 | - | 5.7 | - |
| SERPENTINE | **19 / 40** | **1** | **0.01** | 0 | 0.01 / 0 | 3.27 | **0.00** | 0.03 | - | 7.2 | - |
| THRESHER | 85 / 95 | 22 | 0.14 | 0.06 | 0.21 / 0.09 | 0.17 | 0.85 | 1.99 (POWER 3 only) | 8.15 (POWER 5 only) | - | 224, **224** |
| FOWLER | 95 / 100 | 32 | 0.36 | 0.15 | 0.24 / 0.45 | 0.30 | 1.17 | 0.46 | - | - | 34, **101** |
| WARDEN | 100 (self-aimed) | 40 | 0.51 | 0.22 | 0.59 / 0.45 | 0.67 | 0.76 | 8.58 | 9.72 | - | 187, **187** |
| CORONA | 100 (all round) | 25 | 0.27 | 0.12 | 0.12 / 0.41 | 0.34 | 0.80 | 0.27 | - | 36.1 (**10%** of held ticks; 31% at G3) | - |

By tier (the PERSON's won %, tier 1 / 4 / 7): FLINT 100 / 79 / 50,
ARBALEST 100 / 100 / 75, THRESHER, FOWLER and WARDEN all **0 at tiers 4
and 7 against the heavies** - 240 rounds (40 for FOWLER) at 2 damage, a
point at range, cannot empty a tier-4 GUNSHIP's 650 or a tier-7 WARDEN's
2,124, and a rack refills from the reserve only BETWEEN fights (12.7.11).
At G5 THRESHER and WARDEN tear the FAST rows apart (30 and 108 kill
speed) and still cannot finish a heavy (4.3 and 4.5).

What a person loses to skill (PERSON / BOT): the hitscan beams keep
0.55-0.84 of the BOT's kill speed, the missiles 0.6-0.8, the self-aimed
SCEPTRE MORE than the BOT (1.18 - not dug into: a self-aimed weapon
needs the enemy in its arc, not on the reticle), and **the bolts
nothing**. The PERSON steers
at the ship it sees and never leads; nothing on the glass shows where a
bolt meets a moving target, so that is a person who has not learned to
lead by eye. A practised hand lands somewhere between the PERSON's 20%
and the BOT's 40-50% - and even at the BOT's, the bolts are worth a
FLINT against the fast rows and only beat it against slow heavies (BOT:
SAKER 11.8 against the heavies, 3.1 against the fast).

### 2.3 The missiles (the ALT mount, a full rack, grade 0)

| missile | rounds a fight | hit % | damage a fight | damage a round | **CR a fight** | **CR per 100 damage** | won % (t1 / t4 / t7) | kill speed at tier 1 |
|---|---|---|---|---|---|---|---|---|
| none (the CORSAIR, alt empty) | - | - | - | - | - | - | 100 / 88 / 50 | 4.32 |
| LURCHER (rack 3) | 2.4 | 72 | **103** | 42 | **61** | **59** | 100 / 75 / 38 | **7.23** |
| STARLING (rack 8) | 5.8 | 80 a missile | 68 | 12 | **231** | **339** | 100 / 83 / 25 | 6.19 |
| PALL (rack 2) | 2.0 | 75 | 79 (+ the EMP) | 40 | **298** | **376** | 100 / 83 / 42 | 5.42 |
| LODESTONE (rack 3) | 2.6 | 100 (unflared) | **125** | 49 | **0** | 0 | 100 / 67 / 33 | **8.01** |
| ROOK (rack 2, on the ATLAS) | 2.0 | 65 | 80 | 41 | **392** | **492** | 96 / 38 / 0 (ATLAS without: 100 / 12 / 0) | 12.68 (ATLAS without: 9.66) |

A missile is the EARLY fight's decider - a tier-1 rack is most of the
enemy's pool, so the LURCHER takes the CORSAIR's tier-1 kill speed from
4.3 to 7.2 - and a late fight's footnote: ~100 damage against a tier-7
pool of 800-2,100 (the late columns' won % with a missile are inside the
noise of without). That is the owner's rule (12.7.2.3: missiles scale by
UPGRADES, MAGAZINE and POWER, not by tier) working as meant, and it is
why a missile's price is about its rounds more than its sticker.

### 2.4 What DPS misses (the qualities in the price)

- **Range**: LONGSHANKS and SAKER reach 40 (5 km), FLINT 20, CRESSET 8
  (a knife fight). LONGSHANKS' advantage is largest against the fast
  rows (1.8x FLINT) that a short beam cannot hold.
- **Lock and decoys**: missiles need the 18-tick lock (STARLING 9, ROOK
  36) and are flared at 64/256 (LODESTONE never; STARLING's pair draws
  twice).
- **EMP** (PALL): stalls the enemy's shield recharge and takes energy -
  worth more in a long fight than its 30 damage says.
- **Burst / one big hit**: ARBALEST lands a 27-point hit every 2.3 s;
  its kill speed hardly depends on tracking, which is why the PERSON
  wins 92% with it and takes the least damage of any bought beam (70%
  of its pool, FLINT 92%).
- **Self-aiming** (WARDEN, SCEPTRE): no aim at all - the weapon a person
  is best with relative to the BOT.
- **Energy**: CRESSET and VIGIL spend half a FLINT's a second, leaving
  the plant for shields and utilities; SCEPTRE and CORONA starve (9-54%
  of the held fire key with no energy).
- **Running cost**: section 2.2's and 2.3's CR a fight, against what a
  fight EARNS - **~140-200 CR of encounter rewards and pods a fight**,
  ~390 gross with missions (`rrecon`, column 4: 1,161 CR of encounters
  and pods over 8.3 fights; 3,236 gross).

## 3. The pricing rule

### 3.1 In plain terms

**The game already has a price for kill speed: the upgrade ladder.** A
weapon is worth what it saves the player on that ladder. If a weapon kills
as fast as a FLINT with 750 CR of grades, it is worth 750 CR more than a
FLINT - but only for as long as it stays ahead, because the player's
grades keep coming.

Measured with the PERSON on the same bench, RATE + POWER on a FLINT buys:

| FLINT grades (RATE + POWER) | ladder CR spent | kill speed | CR per point of kill speed on that step |
|---|---|---|---|
| none | 0 | 2.31 | - |
| 1 + 1 | 300 | 4.38 | 145 |
| 2 + 2 | 750 | 6.41 | 222 |
| 3 + 3 | 1,350 | 9.73 | 181 |
| 5 + 5 | 3,600 | 17.95 | 274 |

So: **about 200 CR a point of kill speed**, and that is cheap - because of
the minimum step (B1), the FLINT's own grades are the best buy in the
shop.

### 3.2 The rule

For a weapon W, with LADDER(k) = the ladder CR that brings a FLINT to kill
speed k (the table above, linear between rows, 274 a point past grade 5,
145 a point below a bare FLINT):

- **P0**, its bare premium = LADDER(W's bare kill speed);
- **P3**, its premium at grade 3 = LADDER(W's kill speed at G3) - what W's
  own grade 3 cost (1,350, or 675 when RATE is refused);
- **price = 250 + (max(0, P0) + max(0, P3)) / 2**, rounded to 50 -
  FLINT's price plus the average of what it saves you bare (when it is
  bought: the shop sells it bare) and what it still saves you once both
  ships are upgraded (the run's middle and end);
- **adjusted** by at most +-100 CR for the qualities of 2.4 that the kill
  speed does not carry (range, energy, survival);
- **floor 300 for a weapon that works**; a weapon whose P0 and P3 are both
  below zero for a PERSON is a **balance problem** - priced at the floor
  until it is fixed, then re-priced by the rule;
- **missiles** are priced against the LURCHER (300, 103 damage a fight):
  their damage a fight over the LURCHER's, x 300, plus their special;
  their ROUNDS at the LURCHER's CR per point of damage (25 CR for 60:
  0.42 CR a point of a missile's nominal damage), times 1-2 for a special
  (the EMP) - so no missile costs more to fire than the damage it does;
- **where it appears** decides nothing more: a weapon priced at its value
  is affordable in its column by construction - the tier-2 beams at
  400-650 are a fifth to a quarter of the 2,200-2,600 CR a column-2/3
  system grosses, the SCEPTRE (never bought; its price is its resale)
  sells for about two-thirds of a column-6 system's gross.

### 3.3 What the rule gives

| weapon | P0 (bare) | P3 (grade 3) | P5 (grade 5, for reference) | rule | proposed | adjusted for |
|---|---|---|---|---|---|---|
| FLINT | 0 | 0 | 0 | 250 | 250 | (the anchor) |
| ARBALEST | +674 | -321 | -2,468 | 587 | **650** | the best won % (92) and least damage taken bare |
| VIGIL | -99 | +635 | +618 | 568 | **550** | - |
| CRESSET | +252 | -221 | -571 | 376 | **400** | the best against heavies of the cheap beams; half FLINT's energy |
| LONGSHANKS | +143 | -258 | -1,846 | 321 | **400** | range 40 and 1.8x FLINT against the fast rows; two-thirds FLINT's energy |
| SCEPTRE | +1,108 | +3,223 | +3,161 | 2,415 | **2,400** | - |
| SAKER, SERPENTINE, THRESHER, FOWLER, WARDEN, CORONA | below 0 | below 0 | below 0 (THRESHER, WARDEN at G5 too) | - | **300** (CORONA 0: rare) | balance first (section 5) |

The minus signs are the finding: **at grade 3, only VIGIL (whose grade 3
costs half) and SCEPTRE are still ahead of a FLINT.** ARBALEST's whole
value is its head start; at grade 5 a FLINT kills twice as fast as an
ARBALEST.

## 4. The proposed prices, row by row

- **FLINT 250 (unchanged)**: the stock gun, the anchor. Sold, ~190.
- **LURCHER 300, round 25 (unchanged)**: the owner's numbers of 12.7.2.3.
  61 CR of rounds a fight is ~a third of what a fight's encounter and pod
  income is - the running cost the owner chose.
- **ARBALEST 1,500 -> 650**: a person's best buy bare - 2.6x a FLINT, 92%
  won, from the column-2 shops when the player holds grade 1-2 on the
  FLINT. 650 is a quarter of a column-2 system's gross; at 1,500 it costs
  more than it is worth from the fourth jump on. Its grades are B5.
- **VIGIL 1,400 -> 550**: worse than a FLINT bare (heat-locked at 8 a
  shot), as good as a graded FLINT at POWER 3 - and RATE is refused on it
  (cool 4), so its ladder is half the price: that saved 675 CR is its
  value. Also an enemy drop at tiers 2-4: sold, ~410.
- **CRESSET 1,300 -> 400**: 1.8x a FLINT bare, the best of the cheap beams
  against the heavies (4.8), half the energy; a FLINT at grade 3 equals
  it.
- **LONGSHANKS 1,600 -> 400**: 1.4x a FLINT bare overall and 1.8x against
  the fast rows (its range holds them); two-thirds the energy; equal to a
  graded FLINT. The tier-1 beam that is a real choice at 400 and was not
  at 1,600.
- **STARLING 1,500 -> 400, round 40 -> 8**: 68 damage a fight to a
  LURCHER's 103 (0.66 of it) - the PAIR's decoy resistance is worth the
  rest of the 400. At 40 a round it cost 231 CR a fight (four LURCHER
  fights); at 8 it is 46 CR, under a LURCHER's 61. M only (CORSAIR,
  MASTIFF, MAGPIE). *If it should out-hit the tier-0 missile at tier 3,
  that is its damage (14 -> ~20), a balance call, and the price follows
  to ~600.*
- **PALL 1,800 -> 500, round 150 -> 25**: a LURCHER's damage a fight (79,
  2 rounds) plus the EMP; kill speed 2.63 to the LURCHER's 2.49. Loot
  only, so its price is what it SELLS for (~375-490) and what its rounds
  cost: at 150 a round a PALL fight cost 298 CR - more than the fight
  pays; 25 a round (twice the LURCHER's CR per damage, for the EMP) is
  50 CR a fight.
- **ROOK 2,400 -> 600, round 200 -> 60**: 80 damage a fight (65% of two
  rounds hit; its -4 on shields halves what lands on a shielded target);
  the ATLAS's only alt, and on it the tier-1 kill speed goes 9.7 -> 12.7.
  At 200 a round it cost 392 CR a fight - every fight a loss; at 60, 120.
  Loot only: sold, ~450-585.
- **SCEPTRE 2,800 -> 2,400**: the one weapon past an upgraded FLINT (3.6x
  bare, 2.2x at grade 3, 1.6x at grade 5), and the weapon a person handles
  best (self-aimed all round). Never sold in a shop - its price is its
  resale, ~1,800-2,340, and using it is worth ~3,200 of ladder, so keeping
  it is always right: the rare prize the drop table means it to be. (It
  starves of energy at high grades: 54% of the held key at G5 - its own
  natural cap, not a problem.)
- **SAKER 500, SERPENTINE 1,500, THRESHER 1,200, FOWLER 900, WARDEN 1,300
  -> 300 each until B2 / B3 land**: at any price a person should not buy
  them; 300 keeps them above a FLINT so an enemy drop is still a small
  pod. SAKER and WARDEN are STOCK guns (MASTIFF, ATLAS): their price is
  only their resale for those hulls. Re-price each by the rule once fixed
  - THRESHER and WARDEN, which shred the fast rows at G5, will price high
  if their rack lasts a fight.
- **CORONA 0, LODESTONE 0 (unchanged)**: the two chain rewards stay
  unsellable. LODESTONE is right as a prize (the best missile, free
  rounds); CORONA is a dud (B4) - a reward the player cannot use and
  cannot sell. If the owner wants rare items to have a cash value, LODESTONE
  by the missile rule is ~400.

## 5. Balance fixes - wrong at ANY price

These are flagged, not proposed in detail: each is a combat change with
its own pass, `RR_SIMVER`, recordings and measurement.

- **B1. POWER and RATE on small numbers (the minimum step, 12.7.5.1).**
  POWER grade g is dmg x (40 + 3g) / 40 but at least dmg + g, so a
  2-damage weapon goes 2 / 3 / 4 / 5 / 6 / 7 (POWER 5 = **3.5x**), a
  3-damage one to 8 (2.7x), 6 (ARBALEST) to 11, and 18 (LONGSHANKS) to 24
  (the honest 1.33x). RATE does the same to small cools (CRESSET's 6 is 3
  at RATE 3: 2x, where the formula says 1.3x). With both, a FLINT at
  grade 5 kills **7.8x** faster than bare; an ARBALEST 1.4x, a LONGSHANKS
  3.4x. That is why the upgraded FLINT equals every bought beam. The
  owner's rule ("no grade rounds to nothing") is the right rule in the
  wrong UNIT: a player weapon's damage kept in sixty-fourths with a carry
  - as the enemy's hit already is (`rrsim.tier_hit`, `FRAC_RULE`, 26.16) -
  lets POWER be an honest +7.5% a grade on every weapon and never round
  to nothing. **Probe** (POWER at grade 3 emulated as a shorter cool,
  host only, rough for heat and energy weapons): a FLINT at grade 3 would
  kill at 4.27, not 9.73; LONGSHANKS 8.54 and ARBALEST 6.93 keep their
  lead, and by the rule they price at **~2,000 and ~2,450**. Today's
  prices are about right for that game. The cost: every fight with
  graded FLINT-family guns gets longer (the ttk bands are tuned on graded
  VIGIL and SCEPTRE fits, `ttk_fits`), so B1 is a combat pass with a
  bigger POWER step for everyone to keep "upgrades need to help".
- **B2. The bolts (SAKER, SERPENTINE).** The PERSON lands 19-21% and wins
  0-1% of fights, bare or at grade 3; the BOT, which leads, lands 40-51%
  and wins ~60%. Nothing on the glass shows the lead. Options, cheapest
  first: a wider fuse (`BOLT_FUSE`, 16 hu added to the target's hit
  radius - 18 for a RAIDER, 30 for a GUNSHIP), faster bolts (speed 32 -> 48-64: less lead to
  find), a LEAD PIP on the reticle (FLT and the cockpit: bytes and draw
  time). **The MASTIFF's stock gun is the SAKER**: the PERSON flying a
  stock MASTIFF won 16% of tier-1 and tier-4 fights (the BOT 81%), and
  9% with a FLINT in its place (BOT 50%) - so the slow hull is part of
  it. A flag for the owner's own feel of the MASTIFF before any number
  moves.
  **2026-12-16, in part:** the owner lands 30-50% by eye, so the PERSON
  now leads by eye (half the lead: 29.5% with either bolt) and the LEAD
  PIP is built (REGULUS-SPEC 13.7, ~2.1-2.6% of a bad-scene frame) - the
  PERSON at the pip lands 32.6% (SAKER) and 33.2% (SERPENTINE) and wins
  29-30 of 72 fights where it won 7 (26.17.3). Prices not yet re-read.
- **B3. The ammunition guns (THRESHER, FOWLER, WARDEN).** A rack is
  240 rounds (FOWLER 40) at 2 damage (FOWLER 10 in a burst), refilled
  only between fights - so every tier-4+ fight against a heavy is lost
  or abandoned, dry, at grade 0 and still at grade 5. And at 1 CR a
  round (3 for FOWLER) the gun costs 100-225 CR a fight to feed, more
  than the fight's encounter and pod income, where a FLINT costs nothing.
  **The ATLAS's stock gun is the WARDEN**: the stock ATLAS (PERSON) won
  12% at tier 4 and 0% at tier 7 here (the THISTLE included). Options: a
  rack that lasts a fight (x2-3, or the reserve feeding the rack in a
  fight), damage a round up with the rack down, and rounds priced by the
  BELT (a REARM unit of 10 rounds - a round cannot cost under 1 CR:
  `rrship.price` floors at 1).
- **B4. CORONA.** It fires only on 200 energy and takes all of it; a
  CORSAIR's plant cannot keep up (10% of the held key starved, 31% with
  RATE 3), so it wins 25%. A mission chain's reward that is worse than
  the stock gun. Options: fire on less (100), damage energy / 6, or fire
  on a full bar and refund part of it.
- **B5. ARBALEST's grades.** RATE cuts the 18-tick cool after the loose,
  not the 64-tick draw; POWER grows the base 6 while a full draw adds 21.
  So grade 5 on both (3,600 CR) moves it 6.07 -> 8.52 (+40%), the least of
  any weapon. RATE should shorten the DRAW (`lead`), and POWER scale the
  whole loosed hit.

## 6. Upgrades, resale and loot

- **Upgrades on top of a weapon.** Grades are bought ONTO a weapon and
  stay with it (12.7.5); a weapon sold takes its grades at 37.5% of their
  price. So switching weapons late throws away most of the grade spend,
  and with B1 as it is, "grade the FLINT and never switch" is the
  dominant line. The proposed prices make a bought weapon a real choice
  EARLY - a 400-650 tier-2 beam bought before the grades go on - and a
  poor one late, which is what their kill speeds say. Only B1 makes a
  late weapon purchase worth it. VIGIL and THRESHER refuse RATE (cool 4),
  so their ladder costs half - VIGIL's price carries that saving.
- **No buy-and-sell profit at the proposed prices - except R1.** A
  station pays 75% of ITS OWN ask, and the ask moves with the level (100
  at tier 0, 130 at tier 7), a station's +-12% draw and the standing
  (x81% friendly, x112% at the docking bar). Bought at the cheapest
  (tier 0, -12%, friendly: 0.69 of value) and sold at the dearest (tier
  7, +12%, the bar: 1.58 x 0.75 = 1.19 of value), a weapon carried
  through the run sells for **+72%**; bought at 100 and sold neutral at
  tier 7 it is break-even (0.975). The margin scales with the price, so
  cheaper weapons shrink it in CR. **R1 (a rule, the owner's call): a
  station pays 65% of the item's listed VALUE, flat** - no level, draw or
  standing - so the cheapest possible buy (0.69) is always above the sell.
  It reaches every non-trade item (weapons, utilities, parts; SCRAP keeps
  the yard's 150%), so it is the economy's to decide with the utilities.
  **R1 DONE 2026-12-16, not as proposed** (REGULUS-SPEC 19.18.16.2): the
  owner refused the flat 65% ("I do want there to be a benefit for
  improved relations"). Equipment now sells for 76% + 3% a standing band
  of its value (70..85%, no level, no draw) and is never asked for under
  90% of it - the dearest sale anywhere 94% of the cheapest buy.
- **Loot: selling a drop versus using it.** A drop's value is its
  resale. At the proposed prices a kill's weapon drop is worth less from
  tier 3 (VIGIL ~410, PALL ~375, SERPENTINE ~225 sold), and SCEPTRE stays
  the prize. Measured (`rrecon play -n 30 --honest --buy --goods 2
  --pilot person-c`, the values patched in a harness, before and after):

  | column | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | run |
  |---|---|---|---|---|---|---|---|---|---|
  | pods CR / system before | 347 | 507 | 424 | 636 | 659 | 706 | 900 | 533 | **5,184** (21% of gross) |
  | after | 343 | 483 | 411 | 481 | 529 | 625 | 789 | 285 | **4,448** (19%) |

  Missions, encounters and trade did not move; the median end state is
  the same grades (3 3 2 2 / 3 3 / 2 2). Pods land a point under the
  round-4 target of 20%; if that matters, `DROP_CH` at tiers 3-5 (3 2 2)
  can take one step back up - or leave it, since B2/B3 re-pricing will
  raise some drops again.
- **Using a loot weapon instead**: PALL and ROOK at the new round prices
  are worth fitting (50 and 120 CR a fight); at the old ones every fight
  with them lost money, so a drop was only ever worth selling.

## 7. What to verify after

When the prices land (a data change: `rrship.WEAPONS` values and `rnd`,
the generated `rrarms.inc`; `RR_SIMVER` does not move - nothing in the
tick reads a price - and a round's price is STN's, 12.7.11):

1. **The bench again** - the same 72 fights a weapon a pilot, grade 0 and
   G3 - only after any B-fix, since prices do not change combat. The
   harness is kept out of the tree (section 8); it is small enough to
   land as an `rrsim.py` subcommand with the first B-fix, which needs it
   to re-price.
2. **The economy**: `rrecon play -n 100 -j 4 --honest --buy --goods 2
   --pilot person-c` - pods' share (target 20%), the end-state grades,
   the bank at REGULUS - and a variant of the honest player that BUYS a
   weapon (END_ORDER buys none today, so the price of a weapon the player
   buys is not in any measured column yet).
3. **The owner's play**: whether a 400-650 tier-2 beam is bought, and
   whether it feels like an upgrade or a side-grade.
4. Rows that read prices: `t_regulus_stn`, `t_regulus_ship`,
   `t_regulus_drop`, `t_regulus_guidebook` (the fast tier); `rrship
   --selfcheck`; the guidebook and catalogue text where a price is
   printed; emulator rows `regulus-dock`, `regulus-pod`, `regulus-ledger`
   once, at the end.

## 8. How it was measured

Host only, on 28b853a78. Four scripts kept OUT of the tree (a session
scratch directory), all over `rrsim`'s own fight:

- `wbench.py`: for each weapon, the ship record (`rrsim._ttk_rec`: the
  CORSAIR with the weapon on the gun and the alt EMPTY, a missile on the
  CORSAIR's alt beside its stock gun, ROOK on the ATLAS), the fight
  `rrsim.fight_stats` flies (`_new_player`, the Skirmish spawn, `ttk_input`
  ENGAGE, `bot_utils`, `bot_burn`) against RAIDER, PROWLER, GUNSHIP and
  WARDEN at tiers 1, 4, 7, seeds 1-6, the PERSON and `Bot(1)`; per tick
  it attributes the enemy's lost points to the ALT on `EV2_MSL_E`, else to
  the GUN (not on a bump), counts `EV_P_BEAM` / `EV_P_BEAM_HIT` /
  `EV_P_BOLT` / `EV2_P_MSL` shots and hits, the rounds by `pammo`, the
  energy by shots x the record's energy (ARBALEST's by its draw ticks,
  CORONA's by what it took), and the held fire key with too little
  energy. Grade runs fit RATE g + POWER g where `up_fits` allows. 2,592
  fights at grade 0, 1,728 at G3, 1,152 at G5, 288 for the FLINT ladder's
  G1 and G2; minutes on four cores.
- `honest.py`: B1's probe - `rrship.weapon_rec` wrapped so POWER g is a
  cool x 40 / (40 + 3g) with the damage unchanged (rough: the cool is an
  integer, and a heat or energy weapon pays per shot, so CRESSET, VIGIL
  and SCEPTRE are UNDER-stated by it and not quoted).
- `mastiff.py`: B2's MASTIFF check (stock, gun only, a FLINT; tiers 1
  and 4; four seeds).
- `econ_patch.py`: `rrecon play` with the proposed values set in
  `rrship.WEAPONS` and `ITEMS` before the run, and without.

Not measured: a class other than the CORSAIR (the WREN's slower turn
would lower every aimed weapon's kill speed alike; SCEPTRE and WARDEN
would lose least); weapons at grades 1-2 except the FLINT; the upgrade
stats other than RATE and POWER (MAGAZINE and SEEKER on the missiles,
BREAKERs, FOCUS); a weapon BOUGHT by the economy's player.

## 9. As built (`RR_SIMVER` 81, 2026-12-16)

REGULUS-SPEC 12.7.5.4 is the record: the POWER STEP (`rrship.WEAPONS`'
`pstep`, the guest's `rd_pstep`), SAKER the fast bolt and SERPENTINE the
heavy shell, the round guns' damage a round up, ARBALEST's RATE on its
draw, CORONA's NOVA at energy / 4 + POWER on 120, the MASTIFF's turn
(26.16.3), the time targets (26.5.1), the price table. The bench of
section 8 was re-flown on the built tree (the same 72 fights a cell, the
PERSON at the pip): every bought weapon now 1.0-2.0x a FLINT of the same
grades at grade 0, 3 and 5 (the round guns 2.0-2.6x at their tiers), where
section 2.2 had them falling to 0.5-0.9x by grade 3.

