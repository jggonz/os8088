# REGULUS RUN - weapons and utilities: two menus, mounts and slots, upgrades and the balance frame

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** The menus, the owner's picks, A0-A5, fuel F1 and F2, the parts swapped, the passives' readers, and the rares' looks (CORONA's burst, LODESTONE's round back a jump, `RR_SIMVER` 85) are BUILT. Carried: A4's KITS (no kit item exists), the 8 km scan's tiers, a known destination's jump-fuel stock on the galaxy map. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status re-synced 2026-12-08 (`7bd0f1d6f`, `RR_ABI` 111, `RR_SIMVER`
48):** unchanged in what is built and not, with three moves since: the
keymap put the utilities on **1 and 2** (U and V before) and the routing on
**Z** (P before; REGULUS-SPEC 19.12.2); the guns' tracers became a
sixteenth-of-the-path STREAK and the enemy's guns tracers too (Q6, Q26;
SPEC 12.7.10.3-12.7.10.4); and salvage exists (`RR_ABI` 95-97), so
GLEANER's bonus has its reader (SPEC 12.10.9) - the other passives'
readers are still not built. Q36 (GLEANER in the shops) is open.

**Status (late 2026-12-07, `9fba4e30b`, `RR_SIMVER` 36, `RR_ABI` 81): the
owner has PICKED (sections 9-12) and the waves before shops are BUILT -
A0, A1, A2, A3, A3u, A4's STN half and flight half, A5 and fuel F1
(section 13; the contract is SPEC 12.7.1-12.7.14, 13.3.1-13.3.4, 18.20.1,
19.9.2, 19.10.3, 19.18).** Not built: A4's kits, parts swapped, the
passives' readers and the 8 km scan's tiers; F2 (after shops); A6 (the
rares' own looks, with Phase 5). The owner is play-testing; every question
still open for the owner is in
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md), and the order of
what is left is REGULUS-PLAN's *Open work, in order*. Sections 1-7 are the WEAPONS (a menu of
28); **section 8 is the UTILITY SLOT and its menu of 24**, added at the
owner's request the same day; **section 9 is the owner's PICK of sixteen
weapons** and what it changes (the classes re-fitted, the gatling's dots,
STATE re-laid, two more non-missiles); **section 10 is the owner's answers
to the open questions** (eighteen weapons, the jammer's choice rule,
ammunition for four fights, FUEL); **section 11 is the owner's pick of the
UTILITIES** (seventeen, the shield and plant upgrade path, the base 8 km
scan); **section 12 is the third round** (two fuels and running out, the
upgrade and swap model, the shared gauge, CROWNS, the jammer at 4 km,
weight); **section 13 is what the waves BUILT** (A0 to A5 and F1, 2026-12-07). Where a later section and an earlier one
differ, the later is right. The file keeps its name so links to it hold. Written against `RR_SIMVER` 23 and
`RR_ABI` 38 at `e94fb4bef` (Wave H2 of
[REGULUS-SHIPS-PLAN](REGULUS-SHIPS-PLAN.md)). The contract this plan would
amend is [../REGULUS-SPEC.md](../../REGULUS-SPEC.md), cited `SPEC n`: 12.7 (the
weapons as they are), 19.2 (the stat block, power, armour, PIERCE), 19.3
(parts) and 19.4 (items). Where this plan and the SPEC differ, the SPEC is
right; the first wave of section 6 writes this plan's choices into it before
any guest code. The whole-game plan is [REGULUS-PLAN.md](../REGULUS-PLAN.md).

**The owner's request (2026-12-07), verbatim:**

> For balance - we only have three weapons right now, and we need a dozen
> more or so - some that will be on ships, some to buy or loot only, and one
> or two 'rare' ones that you have to complete a mission chain for. For
> starters, lets plan them out. Set an agent on finding names/types/basic
> descriptions. Solid fire beam, a gatling, [the message was cut off here]
> We can, still, 'upgrade' a weapon for its initial hull - and allow
> upgrades (fire rate, power, power just vs shield/hull, energy consumption,
> ammo capacity, armor piercing capability, other things?) through
> loot/shops. Good time to get this in is before shops.

Earlier, on armour: *"We can have weapons that negate/pierce some amount of
armor to balance it out, also; ballistics that have their own ammo count,
for example."*

**The list of examples was cut short** after "a gatling": the solid-fire
beam and the gatling are the owner's two named examples and are both on the
menu; anything else the owner had in mind is not known and should be added
to section 2 when they say it. **The owner's clarification:** the two were
*"a couple examples I wanted - but please have the agent make up more.
Enough I can pick some, and not others."* So section 2 is a **MENU of 28
candidates**, not a final list; the recommended dozen is marked and can be
taken as the default. And, for context only: LANTERN's `sensor` stat and
galaxy scanning *"We'll implement more useful galaxy scanning in the
next/another phase (right now its just a name)"* - so no weapon here is
designed around map scanning.

**Every host figure in this plan is the BOT, NOT A PERSON** (the owner,
12.0: "the bot aims not at all like a human, we can't do end balance
against it"): it compares weapons and finds structural problems; the
balance itself is the owner's play test (12.1).

**Labels.** Every number is **proposed** for balance unless marked
**measured** (quoted from the SPEC: MartyPC's 4.77 MHz 8088) or **host**
(run on the host with `tools/rrsim.py` and `tools/rrship.py` for this plan,
section 5; the host bot, not a person flying). Cycle, byte and frame costs
of mechanics that do not exist are **predicted** from the measured costs of
the ones that do. Units are `rrsim`'s: a tick is 1/36.41 s, a range is x128
hu (2 hu a metre), a speed hu a tick, `area` view units (the view's
half-height 512), armour and pierce /256.

---

## The menu (tick what you want)

**`[x]` is now the OWNER'S PICK** (sixteen, section 9.1). The marks first
offered here - the recommended dozen - are recorded in 9.1; nothing below
depends on an entry left unticked. Kind: BEAM is hitscan on energy; GUN is hitscan on
ROUNDS (a ballistic with its own ammunition count); BOLT is a projectile in
the four slots; MISSILE sits on the alt mount and locks; UTILITY is the
rest. Engine cost: **data** = numbers in the existing record; **ammo** =
data, using rounds the record already has; **mech** = a new mechanic
(section 1.3 names and prices each). Source: **fit** = fitted on a class at
the start (which), **buy** = stations, **loot** = only from wrecks,
**RARE** = a mission chain.

| take | # | name | type line | kind | role | cost | source |
|---|---|---|---|---|---|---|---|
| [x] | 1 | **FLINT** | pulse laser (today's beam) | BEAM | sustained, light | data | fit: WREN, KITE, CORSAIR, PILGRIM, LANTERN, MAGPIE; buy |
| [x] | 2 | **SAKER** | bolt cannon (today's bolt) | BOLT | burst, medium | data | fit: MASTIFF; buy |
| [x] | 3 | **LURCHER** | seeker missile (today's missile) | MISSILE | burst | data | fit: WREN, CORSAIR, MASTIFF, MAGPIE; buy |
| [x] | 4 | **VIGIL** | solid-fire beam (owner's example) | BEAM | shield strip, sustained | mech: heat | buy |
| [ ] | 5 | **SHEAF** | wide-spread beam | BEAM | easy hits, shields | data | buy |
| [x] | 6 | **LONGSHANKS** | long-range lance | BEAM | range, the runner | data | buy |
| [ ] | 7 | **TITHE** | draining beam | BEAM | energy war | mech: drain | loot |
| [x] | 8 | **THRESHER** | rotary cannon / gatling (owner's example) | GUN | hull, burst | ammo | buy |
| [ ] | 9 | **MINION** | light autocannon | GUN | armour, cheap | ammo | buy |
| [x] | 10 | **FOWLER** | scattergun | GUN | close, wide | ammo | buy |
| [x] | 11 | **WARDEN** | arc gun (self-aiming) | GUN | ATLAS answer A | ammo + mech: arc | fit: ATLAS; buy |
| [ ] | 12 | **CULVERIN** | heavy slug thrower | BOLT | armour, heavy | ammo + split | loot |
| [x] | 13 | **SERPENTINE** | plasma bolt | BOLT | shield strip | data (+ split) | buy |
| [ ] | 14 | **BOMBARD** | proximity shell | BOLT | ATLAS answer B | ammo + fuse | buy |
| [ ] | 15 | **WISP** | marker dart | BOLT | sets up a kill | mech: mark | fit: LANTERN; buy |
| [x] | 16 | **STARLING** | swarm rack (two at once) | MISSILE | swarm | mech: pair | buy |
| [x] | 17 | **ROOK** | heavy torpedo | MISSILE | armour, big targets | data (+ lock/turn) | loot |
| [x] | 18 | **PALL** | EMP missile | MISSILE | shield strip | mech: EMP | loot |
| [ ] | 19 | **BODKIN** | armour-piercing missile | MISSILE | armour | data (+ split) | buy |
| [ ] | 20 | **QUARREL** | dumb-fire rocket pod | MISSILE | quick, no lock | data (+ lock/turn) | buy |
| [ ] | 21 | **CALTROP** | dropped mine | UTILITY | run and punish | mech: drop | fit: KITE; buy |
| [x] | 22 | **THISTLE** | flak / point defence | UTILITY | anti-missile | mech: point defence | fit: PILGRIM, ATLAS; buy |
| [ ] | 23 | **TALON** | tow beam | UTILITY | ATLAS answer C | mech: tow | loot |
| [ ] | 24 | **TUSK** | ram prow | UTILITY | heavy hulls | mech: ram | loot |
| [ ] | 25 | **BASILISK** | the petrifying lance | BEAM | rare | mech: stun | RARE (chain 1) |
| [x] | 26 | **CORONA** | the crown discharge | BEAM | rare, all round | mech: nova | RARE (chain 2) |
| [x] | 27 | **SCEPTRE** | the all-round turret beam | BEAM | rare, ATLAS's best | mech: arc | RARE (alternative) |
| [x] | 28 | **LODESTONE** | the true-seeking missile | MISSILE | rare | mech: true | RARE (alternative) |

**Utilities (section 8).** If the owner accepts the utility slot, THISTLE,
TALON and TUSK move to the UTILITY menu (8.4: they deal little or no
damage), CALTROP stays a weapon, and the recommended dozen takes BOMBARD
in THISTLE's place (the ATLAS's heavy alt). This table is left as it was
offered until the owner picks.

**Picking a set that stays balanced, whichever dozen.** Each candidate has a
ROLE. A set is balanced when it has at least one of each of these rows,
whatever else it has; the recommended dozen has all of them:

| role | candidates | why the set needs one |
|---|---|---|
| something that STRIPS SHIELDS | VIGIL, SHEAF, SERPENTINE, PALL, TITHE | shields recharge free (SPEC 19.5); without a shield answer every fight is a recharge race |
| something that BEATS ARMOUR | CULVERIN, ROOK, MINION, BODKIN, THRESHER | armour rises 8/256 a tier (SPEC 19.9); late fights need PIERCE |
| something on AMMUNITION | THRESHER, MINION, FOWLER, WARDEN, CULVERIN, BOMBARD | frees the plant for shields (routing SHD) and gives the station something to sell |
| an answer to MISSILES besides flares | THISTLE (or CORONA, rare) | a cargo hull cannot dodge |
| an answer for the ATLAS (it cannot bring its nose to bear) | WARDEN, BOMBARD, TALON (rare: SCEPTRE, CORONA) | section 5.3: it wins no fight today |
| something for RUNNING ships | CALTROP, WISP, QUARREL | KITE and LANTERN are meant to avoid, not to duel |
| something that CATCHES THE RAIDER | LONGSHANKS (or a high-rate GUN) | the raider escapes nearly every class today (section 5.2) |
| two RARES | two of BASILISK, CORONA, SCEPTRE, LODESTONE | the mission chains |

---

## 1. What exists

### 1.1 The three weapons

All three are records of `rrsim.W(kind, dmg, cool, energy, range, speed,
life, lead, ammo, area, pierce)` (`WEAPON22`, 11 bytes since `RR_SIMVER`
23), two to a ship: `w[0]` the PRIMARY (Space), `w[1]` the ALT (Ctrl or X).
A mount with `ammo` 0 draws on ENERGY; with `ammo` not 0 it carries ROUNDS
(`pammo[n]`, `eammo[n]`), kept in a run by the ship record (SPEC 19.6).

| weapon | how it works (SPEC 12.7) | numbers today (rrship, the class presets) | what it costs (SPEC 12.5) |
|---|---|---|---|
| **beam** (to be FLINT) | instant; a LOCK is a hit when the target's centre is inside its apparent radius plus the weapon's `area` of the aim axis; `dmg - (r >> 10)`, never under `dmg >> 1`; a miss is drawn along the true aim | 2 dmg, cool 10-16, energy 8-10, range 18-22 (2.3-2.8 km), area 12-16, by class: **about 5 DPS** under 1 km, 2.6 past it | one `rlen` and a compare a shot; two LINES in the frame it fired |
| **bolt** (to be SAKER) | a projectile in one of four SLOTS, moved every other tick two ticks' worth, a hit tested at four samples (`hit_radius + BOLT_FUSE` 16 hu); the player's along the nose, the enemy's turrets aimed at a lead point (one DIV) | MASTIFF 18 dmg, cool 24, energy 20, range 40, speed 32, life 150: **27 DPS** if every bolt hits; the KITE, PILGRIM, ATLAS, LANTERN alt bolts 8-12 dmg, cool 32-44 | a live slot about 375 model cycles a tick flying straight, about 950 while the player turns (12.5.3: the slots turned by every turn) - **the dearest thing in the tick**; one LINE each in the frame |
| **missile** (to be LURCHER) | alt only; the seeker counts `plock` to `LOCK_T` (18 ticks) inside a cone (`lead` 3: about 7 degrees); flies pure pursuit, one missile steered a cycle, terminal re-aim; FLARES decoy it (`DECOY_CH` 160/256) | 40 dmg, cool 36, speed 24, life 200, 2-4 rounds | a slot as a bolt, plus a steer (a DIV and three MULs a cycle); the model's WORST tick is four missiles (16,108 cycles, **about 20,400 measured**, SPEC 12.5.3); a MARK in the frame |

Damage takes shields, then hull; on the hull `ARMOUR` (/256) is cut, less
the hit's `PIERCE` (19.2.1: reserved, 0 on every weapon). MASTIFF multiplies
every mount's damage by `dmg_bonus` 64/256 (+25%) in the derivation (19.3).

### 1.2 What the simulation already supports for free

A new weapon that is "a beam, a bolt or a missile with other numbers" is
**data**: one record in a table, nothing in the tick. The fields already do
more than today's three use:

- **A BEAM with ROUNDS is a GUN.** `player_fire` and the enemy's fire both
  spend a round on any kind with `ammo` (12.7). So a gatling is a beam with
  `energy` 0 and 240 rounds - hitscan, which is the machine's friend: one
  `rlen` a shot and no slot (section 1.4).
- **A BOLT with ROUNDS** is a ballistic projectile (the same rule).
- **A beam's `area`** sets how forgiving it is (wide = easy hits, weak);
  `range` and `dmg` make a lance.
- **PIERCE** (19.2.1) is in every record and read on every hull hit.
- **`speed` up to about 64** keeps a bolt's four samples (a sample every
  `2 x speed / 4` hu) inside the 36 hu a fuse reaches; faster bolts can pass
  through a target between samples. Proposed ceiling 64.

**Three free fields the plan uses** (no byte added): a beam's `lead` and
`speed`/`life`, a bolt's `area` and a missile's `area` and `energy` are
READ BY NOTHING today. So:

| field | for a ... | proposed meaning | 0 means |
|---|---|---|---|
| `area` | bolt | the FUSE, hu added to the target's radius | `BOLT_FUSE` 16, today's |
| `area` | missile | its LOCK time, ticks | `LOCK_T` 18, today's |
| `lead` high nibble | missile | its TURN shift (the steer's limit) | `MSL_TURN` 2, today's |
| `lead` low nibble | missile | its seeker cone, as today | - |
| `lead` | beam | the FX's parameter (heat a shot, stun ticks, arc) | - |

and a slot learns which MOUNT fired it from **bit 6 of its `flags`** (free
today), so its pierce and its split come from that mount's record rather
than from "the first bolt mount" (19.2.1's stop-gap, which is wrong the day
a ship carries two bolt weapons).

### 1.3 What needs new mechanics, and what each costs

*(A constraint the owner lifted: "We can rework our memory. I don't think a
state block is ungrowable?" - section 9.4 re-lays STATE, so the next
paragraph's 14 bytes no longer decide anything; the enum and the one byte
stay because they are the right shape anyway.)* **The block has 14 bytes
left.** The simulation block is 370 bytes and may
grow to 384, where the NAV block starts (SPEC 12.3, `rrsim.py emit` refuses
more). Every byte added to the WEAPON record costs FOUR there (two mounts,
two ships). So the plan adds **one byte to the record** and puts every new
behaviour in an enum:

- **`kind`** keeps its values 0-3 in bits 0-1; **bits 2-4 become `fx`**, a
  per-kind enum of the ONE special behaviour a weapon has (0 = none = today's
  rule, so every existing byte keeps its meaning); bits 5-7 reserved 0.
- **`split`** (db, new, the record's offset 11): two signed nibbles, high vs
  SHIELDS, low vs HULL; a nibble `v` (-8..7) scales that part of the damage by
  `(8 + v) / 8` (0 = x1, today's; +4 = x1.5; -8 = x0). One MUL a part, and
  on a hit that breaks through the shield one DIV to carry the remainder
  into the hull's scale. Hits are events (a few a second), not per tick.

| mechanic | `fx` on | weapons | tick (model, predicted) | slots | frame | HUD | bytes (predicted) |
|---|---|---|---|---|---|---|---|
| **SPLIT** (vs shields / vs hull) | all | most new | +~400 on a tick with a hit; 0 otherwise | - | - | - | record +1 (block +4); FLT ~60 |
| **HEAT** | beam 1 | VIGIL | +~25 a tick a side | - | a beam every frame while held: +2 lines, ~5-10k cycles (predicted, 2-3% of 318k) | heat in the rounds cell (RRSX_PAMMO, flagged) | block +2 (`pheat`, `eheat`); FLT ~50 |
| **ARC** (self-aiming hitscan) | beam 5 / gun | WARDEN, SCEPTRE | +~60 a shot (two compares, no DIV: a hitscan needs no lead) | - | as a beam | - | FLT ~50 |
| **POINT DEFENCE** | beam 6 | THISTLE | +~250 a shot (a 4-slot scan and one draw) | frees one | a mark at the kill | - | FLT ~80 |
| **DROP** (a mine) | bolt 2 | CALTROP | the slot's life (~375-950 a tick, as a bolt) | holds one for 4 s | a mark (the flare's shape, its own ink) | rounds | FLT ~40 |
| **MARK** | bolt 1 | WISP | +~20 a tick | - | - | the lock lamp lit at once | block +2 (`emark`, `pmark`); FLT ~50 |
| **PAIR** | missile 1 | STARLING | +~300 on a launch | two at once | two marks | rounds | FLT ~30 |
| **EMP** | missile 2 | PALL | +~40 a hit | - | - | the target's shield gauge | FLT ~30 |
| **TRUE** (no decoy) | missile 3 | LODESTONE | -: skips a draw | - | - | - | FLT ~10 |
| **DRAIN** | beam 2 | TITHE | +~40 a hit | - | - | - | FLT ~30 |
| **STUN** | beam 3 | BASILISK | +~20 a tick | - | - | NOTE | block +1 (`estun`); FLT ~30 |
| **NOVA** | beam 4 | CORONA | +~80 a shot (`range` already worked out every tick) | frees enemy missiles in reach | the death burst's lines, 4 frames (~20-40k each) | - | FLT ~60 |
| **TOW** | beam 7 | TALON | +~40 a tick while held | - | a beam | - | block +1 (`etow`); FLT ~50 |
| **RAM** | kind 0, fx 1 | TUSK | 0 (the bump exists) | - | - | - | FLT ~25 |
| per-weapon lock, turn, fuse | missile, bolt | ROOK, QUARREL, STARLING, BOMBARD, CALTROP | +~10 (a load for a constant) | - | - | - | FLT ~30 |
| the slot's MOUNT (flags bit 6) | bolt, missile | every new slot weapon | +~10 a spawn | - | - | - | FLT ~20 |

**The block with every mechanic: 370 + 4 (split) + 2 (heat) + 2 (marks) +
1 (stun) + 1 (tow) = 380 of 384** (predicted). The recommended dozen needs
379 (no tow). That is the last room before the NAV block moves - a format
change (every recording regenerated, as at every `RR_SIMVER`) that this
plan does not need but the NEXT mechanic would; it is recorded as a risk.
The STAT block grows 46 -> 48 (`EVT_PSTAT`, `RRST_DSTAT` with it). FLT
grows about 0.6KB with every mechanic, about 0.45KB with the dozen's; the
AI's half (section 6.4) about 0.15KB more. FLT's slot is derived (SPEC 2.1),
so no budget is edited.

**The worst tick does not move** for any of them except SPLIT (a hit on the
worst tick) and POINT DEFENCE (a shot on it), each predicted under +600: the
worst tick is four live missiles (16,108 model, ~20,400 measured), and a
weapon that adds a SLOT's life rather than a code path lands in that same
case, not a new one. The MEAN rises with slot occupancy: a CALTROP down is a
bolt in flight for four seconds.

### 1.4 What the machine prefers

- **Hitscan over projectiles.** A beam or a gun shot is one `rlen` (~400
  model cycles) on the tick it fires and nothing after; a bolt is ~375-950
  cycles EVERY tick it lives, out of four slots shared with missiles and
  flares. So a gatling is hitscan (THRESHER), never a stream of bolts: four
  slots and a 100-tick bolt life allow one bolt every 25 ticks.
- **Few new drawn objects.** Every hitscan shot is two LINES in the frame it
  fires; a weapon that fires every frame keeps two lines on screen, which
  the bad scene E (a fight before a planet, already 228-380k over the frame
  budget at its worst tenth, SPEC 17.9.5) pays for. VIGIL and THRESHER should
  draw ONE line (proposed: a gun's shot alternates between the two gun
  mounts' lines; a held VIGIL draws one), a FRAME rule, no R3D code.
- **Marks over lines** for anything new in a slot (a mine is the flare's
  mark in another ink: no R3D change in its four builds).
- **No second barrel.** Two bolts a shot is two slots; on hitscan it is
  simply more damage (the POWER upgrade).

---

## 2. The candidates

One entry each, in the menu's order. The description is two lines of at
most 38 characters, the form a shop or scan panel shows (the ARMS topic,
section 6.3). Numbers: `dmg / cool / energy / range` then the rest; DPS is
at under 1 km, every shot landing - a beam's and a gun's figure is near what
lands, a bolt's and a missile's a ceiling. **Routing**: an energy weapon
rewards WPN; an ammunition one lets the plant run SHD. Energy income a
second (power split, SPEC 19.2) for a plant of 5: BAL 36, SHD 24, WPN 49; of
7: 49, 24, 73. Sizes L/M/H are section 3's.

### 2.1 Beams (hitscan, energy)

**1. FLINT** - *pulse laser* - [x] fitted
`SPARKS ON A STICK. EVERY HULL HAS ONE.` / `LIGHT, CHEAP, NEVER RUNS DRY.`
Good: never empty, any hull. Bad: about 5 DPS, halved past 1 km; nothing
against armour. Routing: 23 energy/s - BAL carries it. Numbers: 2 / 14 / 9 /
20, area 14 (WREN's beam, the base). L, 2 t, 250 CR. Source: fitted on six
classes (section 3.4 says how each class's tuned beam becomes FLINT with
stock upgrades); sold everywhere. Data.

**4. VIGIL** - *solid-fire beam* (the owner's example) - [x]
`HOLD IT ON THEM. IT DOES NOT BLINK.` / `MIND THE HEAT. IT WILL REST, IN TIME.`
A beam held on the target, a shot every 4 ticks, each heating the barrel:
HEAT +8 a shot, -1 a tick, at `HEAT_MAX` 192 it locks until cold - about
5.3 s of fire, 5.3 s of rest. Good: shields (split +2/-2: x1.25 vs shields,
x0.75 vs hull), a skill reward (hold the aim, area 10 is tight). Bad: short
(range 16, 2 km), hull and armour, the heat. Routing: 28 energy/s while
firing - WPN pays it, BAL nearly. Numbers: 2 / 4 / 3 / 16, area 10, lead 8
(heat a shot), fx HEAT; 22.8 DPS vs shields firing, 11.4 sustained. M, 4 t,
1,400 CR. Source: bought, tier 2 and up. Mech: heat.

**5. SHEAF** - *wide-spread beam*
`A FAN OF LIGHT. HARD TO MISS WITH,` / `HARD TO HURT WITH.`
Good: hits what a slow turner cannot keep in a tight cone (area 48: three
times FLINT's), shields (+2). Bad: weak, short (14). Routing: 36/s, WPN.
Numbers: 2 / 8 / 8 / 14, area 48, split +2/0. 11.4 DPS vs shields. L, 3 t,
700 CR. Bought. Data. *Host: an ATLAS with SHEAF still won 0 of 48 (5.3) -
area alone does not answer the ATLAS.*

**6. LONGSHANKS** - *long-range lance* - [x]
`A LONG REACH AND A SLOW HAND.` / `THE RUNNER DOES NOT GET AWAY.`
Good: range 40 (5 km, twice FLINT's), precise (area 6), the RAIDER (section
5.2: the only energy weapon that caught it every time); pierce 32. Bad:
cool 72 (2 s), useless up close where it is hard to hold, energy in lumps.
Routing: 15/s, but 30 a shot - BAL. Numbers: 18 / 72 / 30 / 40, area 6,
pierce 32. 9 DPS. M, 5 t, 1,600 CR. Bought, tier 1 and up. Data.

**7. TITHE** - *draining beam*
`TAKES A TENTH FOR THE CROWN.` / `THEIR POWER BECOMES YOUR SHIELD.`
A hit takes 12 of the target's energy and gives 4 to your shield. Good:
energy-hungry enemies, long fights, a SHD-routed ship. Bad: little damage.
Numbers: 2 / 12 / 8 / 16, area 14, fx DRAIN. M, 3 t, loot only (pirates).
Mech: drain.

### 2.2 Guns (hitscan, rounds)

**8. THRESHER** - *rotary cannon* (the owner's gatling) - [x]
`A BELT OF SLUGS AND A LOUD MOTOR.` / `WHEN IT IS EMPTY, IT IS EMPTY.`
Good: hull (split -2/+2: x0.75 vs shields, x1.25 vs hull), pierce 32,
easy hits (area 20), 0 energy - route SHD. Bad: 240 rounds (about 26 s of
trigger, 480 damage: not a tier-4 gunship's 780 - *host: it ran dry and
lost the fight*), shields. Numbers: 2 / 4 / 0 / 20, area 20, ammo 240,
pierce 32. 22.8 DPS vs hull. M, 6 t, 1,200 CR, a round 1 CR. Bought, tier 1
and up. Ammo.

**9. MINION** - *light autocannon*
`A SMALL GUN THAT KNOWS WHERE THE` / `PLATES JOIN.`
Good: armour (pierce 64), cheap, light. Bad: shields (-2), rounds.
Numbers: 4 / 12 / 0 / 24, area 14, ammo 120, pierce 64, split -2/+3. 16.7
DPS vs hull. L, 4 t, 800 CR. Bought. Ammo.

**10. FOWLER** - *scattergun*
`ONE LOUD SHOT AND A CLOUD OF IRON.` / `GET CLOSE. CLOSER.`
Good: close (area 64), hull. Bad: range 8 (1 km), 40 rounds. Numbers: 10 /
24 / 0 / 8, area 64, ammo 40, pierce 16, split -2/+2. 19 DPS vs hull. M,
5 t, 900 CR. Bought. Ammo.

**11. WARDEN** - *arc gun* - [x] fitted on ATLAS - **ATLAS answer A**
`IT LOOKS FOR THEM SO YOU DO NOT` / `HAVE TO. HAULERS SLEEP BETTER.`
A gun that aims ITSELF: it fires on its key whenever the target is inside
its ARC - proposed the front HEMISPHERE (z > 0), not a cone (5.3: a 45-degree
cone did not help the host's ATLAS) - with no lead (hitscan). Good: slow
hulls, anything in front of you. Bad: weak, rounds, nothing behind.
Numbers: 2 / 6 / 0 / 18, ammo 200, lead 0 (the arc: 0 hemisphere, 1 +-45
deg, 255 all round), fx ARC. 12 DPS. M, 7 t, 1,300 CR. Fitted on ATLAS;
bought tier 2 and up. Ammo + mech: arc.

### 2.3 Bolts (projectiles in the four slots)

**2. SAKER** - *bolt cannon* - [x] fitted
`A HEAVY BOLT, A SLOW HAND,` / `AND A LOT OF NOISE ON A HIT.`
Good: damage a hit, any target if you lead it. Bad: travel time (2 km in
1.7 s), a slot a shot, 30 energy/s. Routing: WPN on a small plant. Numbers:
18 / 24 / 20 / 40, speed 32, life 150 (MASTIFF's). 27 DPS ceiling. M, 4 t,
500 CR. Fitted on MASTIFF; bought. Data.

**12. CULVERIN** - *heavy slug thrower* - [x]
`IT WAS MADE TO OPEN ARMOURED THINGS.` / `IT DOES. TWENTY TIMES.`
Good: armour (pierce 96: a tier-7 gunship's 22% ignored), hull (+3:
x1.375), a fast slug (60). Bad: shields (-2), cool 90 (2.5 s), 20 rounds,
heavy. Numbers: 60 / 90 / 6 / 40, speed 60, life 100, ammo 20, pierce 96,
split -2/+3. 33 DPS vs hull. H, 10 t, loot only (gunships, tier 4 and
up), resale 2,400 CR. Ammo + split.

**13. SERPENTINE** - *plasma bolt*
`A COIL OF HOT GAS THAT HATES SHIELDS.` / `IT FORGETS HULLS QUICKLY.`
Good: shields (+4: x1.5). Bad: hull (-3), 36 energy/s - WPN, a slot.
Numbers: 22 / 30 / 30 / 32, speed 28, life 140, split +4/-3. 40 DPS vs
shields ceiling. M, 5 t, 1,500 CR. Bought. Data + split.

**14. BOMBARD** - *proximity shell* - **ATLAS answer B**
`IT DOES NOT HAVE TO HIT. IT HAS TO` / `PASS CLOSE. THEN IT IS LOUD.`
A slow shell whose FUSE is 64 hu (four times a bolt's): a near pass is a
hit. Good: slow turners, big targets. Bad: slow (20), rounds, a slot for 160
ticks. Numbers: 30 / 60 / 0 / 32, speed 20, life 160, ammo 24, area 64 (the
fuse), split -2/+2. 23 DPS vs hull ceiling. H, 9 t, 1,800 CR. Bought, tier
3 and up. Ammo + fuse.

**15. WISP** - *marker dart* - [x] fitted on LANTERN
`IT DOES NOT HURT. IT TELLS EVERY` / `GUN YOU OWN WHERE TO LOOK.`
A hit MARKS the target for 5 s (`MARK_T` 180): your missiles lock at once,
your beams' `area` +16. Good: sets up a kill for a ship that wants it over
quickly - an avoidance ship's weapon (it is NOT a scanner: no map). Bad: 2
damage. Numbers: 2 / 48 / 12 / 32, speed 48, life 100, fx MARK. L, 2 t,
900 CR. Fitted on LANTERN; bought. Mech: mark.

### 2.4 Missiles (the alt mount)

**3. LURCHER** - *seeker missile* - [x] fitted
`HOLD THEM IN THE CONE. LET IT GO.` / `IT RUNS THEM DOWN.`
Good: burst, every target, a lock you can see. Bad: 3 rounds, flares
decoy it, half a second's lock. Numbers: 40 / 36 / 0 / 32, speed 24, life
200, lead 3, ammo 3. L, 3 t, 300 CR, a round 60 CR. Fitted on four
classes; bought. Data.

**16. STARLING** - *swarm rack*
`TWO SMALL BIRDS AT A TIME.` / `A FLARE TAKES ONE, NOT BOTH.`
Launches TWO missiles a press (two slots), each drawing its own decoy
chance. Good: through flares, a quick lock (9 ticks). Bad: little damage
each, fills the slots (your own bolts wait). Numbers: 14 x 2 / 54 / 0 /
24, speed 30, life 120, lead 12h (turn 1, cone 2: wider), area 9 (lock),
ammo 8 (4 salvos), fx PAIR. M, 4 t, 1,500 CR. Bought, tier 3 and up.
Mech: pair.

**17. ROOK** - *heavy torpedo* - [x]
`SLOW, PATIENT AND VERY LARGE.` / `SHOOT IT DOWN OR GET OUT OF ITS WAY.`
Good: big armoured targets (120 damage, pierce 128, hull +4: x1.5). Bad:
shields (-4: x0.5), slow (14) and slow to turn (turn shift 3), a long lock
(36 ticks), 2 rounds, THISTLE kills it. Numbers: 120 / 144 / 0 / 40, speed
14, life 255, lead 33h, area 36, ammo 2, pierce 128, split -4/+4. H, 8 t,
loot only (tier 5 and up). Data + lock/turn + split. *Host: an ATLAS with
ROOK never launched one - it never held the 7-degree cone.*

**18. PALL** - *EMP missile* - [x]
`A CLOTH OVER THE SHIELD.` / `IT WILL NOT SCRATCH THE PAINT.`
A hit strips shields (+7: x1.875) and does NOTHING to the hull (-8: x0),
and stops the shield recharging for 7 s (`shield_delay` 255) and takes 100
energy. Good: opens a shielded target for everything else. Bad: kills
nothing by itself. Numbers: 30 / 72 / 0 / 32, speed 26, life 200, lead 3,
ammo 3, split +7/-8, fx EMP. M, 4 t, loot only (raiders, tier 3 and up).
Mech: EMP.

**19. BODKIN** - *armour-piercing missile*
`A NARROW POINT FOR A THICK COAT.` / `MAKE THE FIRST HOLE COUNT.`
Good: armour (pierce 160), hull (+2). Bad: shields (-3). Numbers: 36 / 48
/ 0 / 32, speed 26, life 200, lead 3, ammo 3, pierce 160, split -3/+2. M,
4 t, 1,300 CR. Bought. Data + split.

**20. QUARREL** - *dumb-fire rocket pod*
`NO LOCK, NO WAITING, NO SECOND` / `THOUGHTS. TWELVE OF THEM.`
Rockets that do not turn (turn shift 15) and lock in a tick. Good: quick,
12 rounds, a runner's parting shot. Bad: they go where you point. Numbers:
20 / 18 / 0 / 24, speed 40, life 80, lead F3h, area 1, ammo 12. L, 3 t,
600 CR. Bought. Data + lock/turn.

### 2.5 Utility

**21. CALTROP** - *dropped mine* - [x] fitted on KITE
`LEAVE IT BEHIND YOU. WHOEVER IS` / `FOLLOWING WILL FIND IT.`
A charge dropped 64 hu behind (velocity 0, as a flare), armed after 18
ticks, live 144 ticks, a hit within the target's radius + 48 hu. Good:
being chased - the KITE's "dodge and run". Bad: useless head on, a slot
for 4 s. Numbers: 45 / 72 / 0, speed 0, life 144, area 48, ammo 6, fx
DROP. L, 3 t, 700 CR. Fitted on KITE; bought. Mech: drop.

**22. THISTLE** - *flak / point defence* - [x] fitted on PILGRIM and ATLAS
`TOUCH ME NOT. A BURST OF SHOT AT` / `ANYTHING THAT COMES TOO CLOSE.`
A burst kills the nearest enemy missile inside its range (8: 1 km) on one
draw under 208/256; with none, a weak wide hit on the ship. Good: missiles,
torpedoes, a hull that cannot dodge. Bad: little damage, short. Numbers: 3
/ 18 / 6 / 8, area 64, fx PD. L, 3 t, 800 CR. Fitted on PILGRIM and ATLAS;
bought. Mech: point defence.

**23. TALON** - *tow beam* - **ATLAS answer C**
`HOLD THEM AT YOUR PACE.` / `LATER: HOLD A POD AT YOUR SIDE.`
A hit holds the target's speed to yours for 3 s (`espeed` moves to
`pspeed`), so a slow hull keeps it in front. Good: slow ships, (later) pods.
Bad: no damage, energy. Numbers: 0 / 36 / 20 / 12, area 12, lead 108 (tow
ticks), fx TOW. M, 5 t, loot only. Mech: tow. (A MAGPIE fit when salvage
arrives.)

**24. TUSK** - *ram prow*
`A HORN OF PLATE ON THE NOSE.` / `HEAVY SHIPS SHOULD USE THEIR WEIGHT.`
Passive: a bump (SPEC 12.8) deals 30 to the target, once per `BUMP_COOL`,
and halves your own bump loss. Good: ATLAS and MASTIFF mass. Bad: you have
to touch them; it takes a mount. Numbers: dmg 30, kind 0, fx RAM. M, 8 t,
loot only. Mech: ram.

### 2.6 The rare weapons (mission chains; missions are Phase 5)

Two to be chosen of four. Each is the reward of a CHAIN of three or four
missions (sketched; Phase 5 writes them), held in one slot only, and never
sold. **Recommended: BASILISK and CORONA.**

**25. BASILISK** - *the petrifying lance* - [x] RARE
`PLINY CALLED IT REGULUS. ITS LOOK` / `TURNS A PILOT TO STONE.`
The game's own name: the basilisk was *regulus*, "little king", in Latin.
A heavy, precise beam (30, pierce 192) whose hit STUNS the target for 1 s
(`estun` 36: no turn, no decision). Bad: cool 60, 60 energy a shot (WPN).
Numbers: 30 / 60 / 60 / 32, area 8, pierce 192, lead 36, fx STUN. H, 6 t.
*Chain:* an old observatory's keeper asks for three LENS fragments from
wrecks in tier 5+ systems (mission cargo: eject cancels it), then an escort
of the grinder to a far station, then a duel with the pirate who stole the
first lens.

**26. CORONA** - *the crown discharge* - [x] RARE
`THE CROWN'S OWN FIRE. IT BURNS` / `ALL ROUND, AND IT BURNS IT ALL.`
No aim: on its key, everything within 2 km in ANY direction takes `energy
/ 8` (600 energy: 75), enemy missiles in reach are destroyed, and the
ship's energy is spent (at least 200 to fire). Good: all round (an ATLAS's
dream), missiles. Bad: empties the plant's work, cool 180 (5 s). Numbers:
range 16, cool 180, fx NOVA. M, 5 t.
*Chain:* a crown-guard asks the pilot to carry the TRIBUTE (mission cargo)
through three systems of rising tier, then to defeat the pretender's
flagship at a tier 6+ node; the reward is from the royal armoury.

**27. SCEPTRE** - *the all-round turret beam* - RARE (alternative)
`THE KING'S ROD. IT POINTS AND IT` / `IS OBEYED, WHEREVER THEY ARE.`
WARDEN's arc set to ALL ROUND on an energy beam: hits whenever the target is
in range, any bearing. Numbers: 3 / 8 / 10 / 20, lead 255 (all round), fx
ARC. M, 4 t. The strongest ATLAS answer; it makes aiming moot, so rare.
*Chain:* the regalia, part two: recover the rod from a derelict in a tier
4+ system guarded by two waves, deliver it to a station of the crown's
faction.

**28. LODESTONE** - *the true-seeking missile* - RARE (alternative)
`IT KNOWS NORTH, AND IT KNOWS YOU.` / `NO FLARE HAS FOOLED IT YET.`
A missile no flare decoys, that regains one round each jump (no station
needed). Numbers: 50 / 48 / 0 / 40, speed 26, life 255, lead 3, ammo 4, fx
TRUE. M, 4 t.
*Chain:* a prospector's three cargo runs of ORE to a refinery and the
recovery of the stone from the wreck of the miner who found it.

---

## 3. Mounts and fitting

### 3.1 Mount sizes

Two mounts a class, as today. Each MOUNT has a SIZE - L, M or H - and a
weapon fits a mount of its size or larger. The missile-on-ALT rule stays
(`rrsim.py emit` asserts it); every other kind fits either mount. The
sizes are class data (a byte a class, two bits a mount), never in STAT: the
derivation and the PARTS screen enforce them.

| class | primary | alt | why (the owner's intent, SHIPS-PLAN 3.1) | stock fit, recommended |
|---|---|---|---|---|
| WREN | M | L | "not great ... it should be a challenge to actually win in this ship" | FLINT, LURCHER x2 (unchanged) |
| KITE | L | L | "Medium light weapons ... You dodge and run more than fight" | FLINT (+RATE 1), **CALTROP** (was a bolt) |
| CORSAIR | M | M | "good all around fighting stats" | FLINT (+RATE 1, +RANGE 1), LURCHER x3 |
| MASTIFF | **H** | M | "Heavy hard hitting weapons" - the only H primary | SAKER, LURCHER x3 (was 4) |
| PILGRIM | M | L | "Can still dogfight, but not as well as any of the fighter ships" | FLINT, **THISTLE** (was a bolt) |
| ATLAS | M | **H** | "Large cargo. Heavy armor. Slow. Doesn't want to dogfight." | **WARDEN**, **THISTLE** (was a beam and a bolt); its H alt takes a looted ROOK or CULVERIN |
| LANTERN | L | L | "an avoidance Kite" | FLINT, **WISP** (was a bolt) |
| MAGPIE | M | M | "a middling fighter" | FLINT, LURCHER x2 (unchanged; TALON when salvage arrives) |

If the owner's pick leaves out a recommended stock weapon, the fallback is
the class's weapon today (the KITE, PILGRIM and LANTERN keep their bolts;
the ATLAS takes BOMBARD, TALON or a SHEAF for WARDEN, in that order).

### 3.2 A weapon is a part, and a part is an item

*(Amended by 12.3: a swap costs a small fee, and a weapon's upgrades stay
with it in the hold.)*

SPEC 19.3 already has it: the GUN and ALT part slots hold a PART id, 0 the
class's stock, and a part is an ITEM (`ITF_PART`) that sits in the hold.
Every weapon becomes a PART row (its record, size, mass, value) and an ITEM
row (name, label, glyph). Fitting is the station's PARTS screen (19.14:
read-only in 4a, live with this plan's wave A4):

- **Fit**: a weapon item in the hold onto a mount of its size; the
  displaced weapon goes to the hold as an item (refused, `HOLD FULL`, if it
  does not fit); the derivation runs, `RRSL_PSTAT` carries the new block.
- **Its mods come off with it** (section 4): a weapon in the HOLD is always
  bare, because a hold cell is (item, count) and has no room for a weapon's
  own state. The mods go into the hold as items too (refused if they do not
  fit).
- **Rounds**: a weapon fitted starts EMPTY of rounds; the station's ARMS
  line sells rounds (THRESHER 1 CR a round, LURCHER 60, ROOK 200 ...,
  proposed) and REPAIR's screen shows them. Rounds are not hold items (a
  ballistic's count lives in the ship record, SPEC 19.6).
- **Cost**: fitting is free at a station (proposed); the price of a swap is
  the hold space and the rounds. Not in flight: parts change only docked.
- **Mass**: the weapon's mass is added by the derivation as any part's
  (19.3), so a CULVERIN (10 t) slows a KITE that could fit it (it cannot: H).

### 3.3 Enemies

Enemies use the same table. An ENEMY row (`rrship.ENEMIES`, 19.9) names a
weapon id a mount and the TIER at which it upgrades: the enemy fighter
FLINT -> VIGIL at tier 2; the gunship SAKER -> CULVERIN at tier 4, LURCHER ->
ROOK at 5; the raider gains PALL at 3; a tier 6+ row may carry THRESHER.
The tier rule (19.9: damage +d x tier / 16, armour +8 a tier) applies on top
as today. A kill may DROP one of its weapons as a pod item (proposed 1 in 8
at tier 0, 1 in 4 at tier 7): **the loot-only weapons enter the run this
way**.

### 3.4 The class beams become FLINT

Today each class carries its own beam record (cool 10-16, range 18-22,
area 12-16). Proposed: ONE FLINT record (WREN's), and the better ones are
FLINT with STOCK MODS (section 4) - CORSAIR's RATE 1 and RANGE 1 give cool
12, range 22, today's numbers; the KITE's RATE 2 gives 10. The ATLAS's and
LANTERN's poorer beams go (they are replaced). The derived records then
differ from today's by a point here and there; every recording regenerates
at the next `RR_SIMVER` anyway (nothing is shipped). The stock mods are
the class's and come off with nothing - they are how "the starting weapon is
upgradable rather than replaced": the player adds to them.

---

## 4. Upgrades

### 4.1 The model

*(Amended by 12.3: an upgrade is BOUGHT onto a weapon or part and belongs
to it, up to its maximum; a looted one is a kit until installed.)*

**Each fitted weapon has TWO MOD SLOTS. A MOD is one byte: a STAT (high four
bits, 12 of them) and a GRADE 1-3 (low two bits); 0 is empty.** A mod is an
ITEM (looted or bought), applied to a fitted weapon at the station's PARTS
screen, which consumes the item. **The derivation folds** the weapon's
record, then mod slot 1, then slot 2, then the class's `dmg_bonus`, then the
caps (`dmg` 255, `speed` 64 for a bolt, `ammo` 255, `pierce` 255) into the
stat block's weapon record - combat reads only the stat block (the project's
rule, SHIPS-PLAN *standing decisions*). The stock weapon of each class is
upgradable like any other ("we can, still, upgrade a weapon for its initial
hull").

| stat | the owner's word | grade g does | fits |
|---|---|---|---|
| RATE | fire rate | `cool x (8 - g) / 8` (-12.5% a grade) | all |
| POWER | power | `dmg x (8 + g) / 8` | all |
| SHIELD-BREAKER | power just vs shields | split's shield nibble `+ 2g` | all but PALL |
| HULL-BREAKER | power just vs hull | split's hull nibble `+ 2g` | all but PALL |
| EFFICIENCY | energy consumption | `energy x (8 - 2g) / 8` | energy weapons |
| MAGAZINE | ammo capacity | `ammo + (ammo x g) / 4`; a missile `+ g` rounds | ammunition weapons |
| PIERCING | armour piercing | `pierce + 32g` | all |
| RANGE | (added) | `range x (8 + g) / 8` | all |
| VELOCITY | (added) projectile speed | `speed x (8 + g) / 8` | bolts, missiles |
| SEEKER | (added) lock time | lock `x (4 - g) / 4`; the cone one shift wider at grade 3 | missiles |
| FOCUS | (added) spread / targeting area | beam `area + 4g`; bolt fuse `+ 8g`; arc one step wider at grade 3 | beams, guns, bolts |
| COOLANT | (added) cooldown heat | heat a shot `- g` | HEAT weapons |

**Considered and not offered:** a SECOND BARREL (on a bolt it is a second
slot a shot, which the four slots cannot carry; on hitscan it is POWER), and
TRADE-OFF mods (power for energy, ...): two slots are the trade-off already;
an open question (Q5).

### 4.2 Bytes

- **The ship record v3 (32 bytes, SPEC 19.6)** has eight reserved bytes at
  its end: four of them become `mods` (2 mounts x 2 slots). It stays 32
  bytes; the fence checks each mod's stat fits its weapon. Proposed as
  ship record **v4** (a meaning added to reserved bytes; nothing shipped).
- The weapon's id is the GUN/ALT PART id already in the record: **an
  upgraded weapon costs 2 bytes of the save beyond what it costs today.**
- **Items**: each weapon a PART row and an ITEM row (20 bytes, 19.4); each
  mod (stat, grade) an ITEM row, stack 3: 12 x 3 = 36 items, 720 bytes, in
  STN's image (not resident). Item ids are bytes: 14 today + 28 weapons +
  36 mods = 78 of 255.
- The STAT block is unchanged by mods (they fold into the record it has).

### 4.3 On the screens

- **PARTS** (a station tab, SPEC 19.14): the two mounts as rows - `FLINT
  RATE2 PWR1` - and the cursor on a mod slot offers the hold's mods that
  fit; the detail line shows the derived numbers before and after (`DPS 5.2
  -> 6.5`).
- **The inventory** (19.4): a weapon or a mod is a cell with its glyph and
  3-letter label (`VGL`, `R2` for RATE grade 2 on a mod glyph); the detail
  line its name and grade.
- **The ship status panel** (19.14): the mounts' names and rounds, as today
  (`THRESHER 182`).

### 4.4 Against the enemy tiers

The tier rule raises an enemy's shields and hull by up to 87.5% (tier 7),
its damage by 44%, its armour by 56/256 (SPEC 19.9). The player's answer is
the mods and the weapons, gated by the node's tier so the curve holds:

- **Grades by tier**: grade 1 mods in shops and loot at tiers 0-2, grade 2
  at 3-5, grade 3 at 6-7. Two grade-3 mods on one weapon (RATE 3 and POWER
  3) give `x 8/5 x 11/8` = about **x2.2** its damage a second - against a
  tier-7 enemy's x1.875 effective health, which keeps the late fights the
  length of the early ones *only if* the player has found them. That is the
  roguelite curve.
- **Weapons by tier**: shops stock by tier (VIGIL and THRESHER from 1-2,
  BOMBARD and STARLING from 3, CULVERIN and ROOK dropped from 4-5).
- **Armour makes pierce worth more late**: a tier-0 gunship has 0 armour
  and PIERCING buys nothing; at tier 7 it has 56 (22%), which a PIERCING 2
  (64) erases. So PIERCING is a late mod by its own arithmetic, with no
  rule to say so.
- The prices (proposed): a mod's value 200 x grade squared CR (200, 800,
  1,800); a weapon's in the entries above.

---

## 5. The balance frame

### 5.1 How to compare

Three numbers a weapon, computed with the host simulation's own rules
(`dmg`, `cool`, the beam's fall-off, `armour_cut`, the power split), at
36.41 ticks a second, every shot landing (a hitscan's figures are what
lands when the aim is held; a slot weapon's are a ceiling):

- **DPS vs shields**, **vs hull** at armour 0 and at 35% (90/256: MASTIFF
  and ATLAS), each through the SPLIT;
- **energy a second** against the plant's income (BAL 36, SHD 24, WPN 49 for
  a plant of 5);
- **what a full load does** for ammunition weapons.

Then **time to kill** an enemy row at a tier: `shield / DPS_s + hull /
(DPS_h x (1 - (armour - pierce) / 256))`, and **fights flown by the host
bot** (`rrsim.Bot`, skill 1) over seeds, which include aiming, misses and
the enemy's AI. Both are host figures, not a balance verdict: the owner's
flying is the verdict.

| weapon | per hit | DPS vs shields | vs hull, armour 0 | armour 35% | energy /s | a full load |
|---|---|---|---|---|---|---|
| FLINT | 2 | 5.2 | 5.2 | 3.4 | 23 | energy |
| VIGIL (50% duty) | 2 | 11.4 | 6.8 | 4.4 | 14 | energy |
| LONGSHANKS | 18 | 9.1 | 9.1 | 7.0 | 15 | energy |
| SHEAF | 2 | 11.4 | 9.1 | 5.9 | 36 | energy |
| TITHE | 2 | 6.1 | 6.1 | 3.9 | 24 | energy |
| SCEPTRE | 3 | 13.7 | 13.7 | 8.9 | 46 | energy |
| BASILISK | 30 | 18.2 | 18.2 | 18.2 | 36 | energy |
| THRESHER | 2 | 13.7 | 22.8 | 17.6 | - | 240 rounds = 480 dmg |
| FOWLER | 10 | 11.4 | 19.0 | 13.5 | - | 40 rounds = 400 dmg |
| MINION | 4 | 9.1 | 16.7 | 15.0 | - | 120 rounds = 480 dmg |
| WARDEN | 2 | 12.1 | 12.1 | 7.9 | - | 200 rounds = 400 dmg |
| SAKER | 18 | 27.3 | 27.3 | 17.7 | 30 | energy |
| CULVERIN | 60 | 18.2 | 33.4 | 33.4 | 2 | 20 rounds = 1,200 dmg |
| SERPENTINE | 22 | 40.1 | 16.7 | 10.8 | 36 | energy |
| BOMBARD | 30 | 13.7 | 22.8 | 14.8 | - | 24 rounds = 720 dmg |
| LURCHER | 40 | 40.5 | 40.5 | 26.2 | - | 3 rounds = 120 dmg |
| STARLING (a pair) | 28 | 18.9 | 18.9 | 12.2 | - | 4 salvos = 112 dmg |
| ROOK | 120 | 15.2 | 45.5 | 45.5 | - | 2 rounds = 240 dmg |
| PALL | 30 | 28.4 | 0 | 0 | - | 3 rounds = 90 dmg (shields) |
| BODKIN | 36 | 17.1 | 34.1 | 34.1 | - | 3 rounds = 108 dmg |
| QUARREL | 20 | 40.5 | 40.5 | 26.2 | - | 12 rounds = 240 dmg |
| CALTROP | 45 | 22.8 | 22.8 | 14.8 | - | 6 rounds = 270 dmg |

Time to kill (host, the formula above, every shot landing), today's enemy
rows by tier - shields + hull, armour:

| weapon | fighter t0 (200+160, 0%) | t4 (300+240, 12%) | t7 (375+300, 21%) | gunship t0 (260+260, 0%) | t4 (390+390, 12%) | t7 (487+487, 21%) |
|---|---|---|---|---|---|---|
| FLINT | 69 s | 110 s | 146 s | 100 s | 161 s | 213 s |
| VIGIL | 41 s | 67 s | 89 s | 61 s | 100 s | 134 s |
| LONGSHANKS | 40 s | 59 s | 78 s | 57 s | 86 s | 113 s |
| WARDEN | 30 s | 47 s | 63 s | 43 s | 69 s | 91 s |
| THRESHER | 22 s | 33 s | 42 s | 30 s | 46 s | 59 s |
| SAKER | 13 s | 21 s | 28 s | 19 s | 31 s | 41 s |
| CULVERIN | 16 s | 24 s | 30 s | 22 s | 33 s | 41 s |
| SERPENTINE | 15 s | 24 s | 32 s | 22 s | 36 s | 50 s |

(THRESHER's and WARDEN's loads, 480 and 400, do not reach a tier-4 gunship's
780: the rounds are the limit, by design. The slot weapons' figures need
every bolt to land; the bot's fights below say how far short they fall.)

### 5.2 Fights today (host)

`rrsim` with the eight classes (stock, `rrship.derive`, no cargo) against
the three enemy rows at tiers 0, 3 and 6, twelve seeds each, the host bot
flying, at most 6,000 ticks (165 s); wins of 12 and the mean length. "Esc"
is the enemy escaping (the raider's flee), "-" the fight still going at 165
s.

| class | fighter t0 | gunship t0 | raider t0 | fighter t3 | gunship t3 | raider t3 | fighter t6 | gunship t6 | raider t6 |
|---|---|---|---|---|---|---|---|---|---|
| WREN | 12, 92 s | 12, 98 s | esc 12 | 12, 126 s | 12, 135 s | esc 12 | 7 (5 -) | 1 (11 -) | esc 12 |
| KITE | 12, **31 s** | 12, **37 s** | 4 (esc 8) | 12, 46 s | 11 | esc 12 | 12, 63 s | 9 (3 lost) | esc 12 |
| CORSAIR | 12, 65 s | 12, 77 s | esc 12 | 12, 92 s | 12, 109 s | esc 12 | 12, 119 s | 12, 141 s | esc 12 |
| MASTIFF | 12, 73 s | 12, 52 s | esc 11 | 12, 107 s | 12, 77 s | esc 8 | 7 (5 -) | 12, 106 s | esc 4 |
| PILGRIM | 12, 65 s | 12, **41 s** | esc 12 | 12, 86 s | 12, 56 s | esc 12 | 12, 107 s | 12, 72 s | esc 12 |
| ATLAS | **0** (12 -) | **0** (12 -) | 0 (2 lost) | 0 | 0 | 0 (7 lost) | 0 | 0 | 0 (10 lost) |
| LANTERN | 12, 47 s | 12, 50 s | esc 12 | 12, 65 s | 12, 68 s | esc 12 | 12, 83 s | 12, 89 s | esc 12 |
| MAGPIE | 12, 72 s | 12, 82 s | esc 12 | 12, 101 s | 12, 114 s | esc 12 | 12, 129 s | 12, 146 s | esc 12 |

It agrees with what flying each class found (the first five) and adds two
things (the last):

- **ATLAS never wins** (0 of 72 against the fighter and gunship): it cannot
  bring its guns to bear.
- **PILGRIM fights too well** for a cargo runner: it kills a gunship faster
  than the CORSAIR (41 s against 77).
- **LANTERN wins too comfortably** for an avoidance ship (47-50 s, faster
  than the CORSAIR).
- **WREN is slow to kill**, by design (92-98 s).
- **MASTIFF's +25%** shows against the gunship (52 s); its 4 missiles carry
  it.
- *(new)* **the KITE kills FASTEST of all** (31-37 s), against the owner's
  "dodge and run more than fight": its quick turn keeps a beam and a bolt on
  target. And **the raider escapes nearly every class** at every tier: only
  the KITE caught it (4 of 12, tier 0).

### 5.3 Experiments with the candidates (host, data-only approximations)

Eight seeds, tiers 0 and 4, the class's alt or primary swapped for a
candidate built from today's kinds (no new mechanic: VIGIL without its heat
is an UPPER bound; no SPLIT; THISTLE and WISP approximated by an empty alt,
which they nearly are as damage dealers):

| ship and weapons | fighter t0 | gunship t0 | raider t0 | fighter t4 | gunship t4 | raider t4 |
|---|---|---|---|---|---|---|
| CORSAIR FLINT + LURCHER (stock) | 8, 77 s | 8, 90 s | 0 | 8, 118 s | 8, 140 s | 0 |
| CORSAIR, a VIGIL at 3 dmg / 3 ticks, no heat | 8, 15 s | 8, 18 s | 8, 11 s | 8, 21 s | 8, 25 s | 8, 16 s |
| CORSAIR VIGIL as proposed (2 / 4), no heat | 8, 28 s | 8, 31 s | 1 | 8, 40 s | 8, 45 s | 0 |
| CORSAIR THRESHER as proposed (240 rounds) | 8, 25 s | 4 (dry) | 4 | **0 (dry)** | **0 (dry)** | 0 |
| CORSAIR LONGSHANKS | 8, 45 s | 8, 51 s | **8, 39 s** | 8, 73 s | 8, 80 s | 0 |
| CORSAIR SHEAF | 8, 45 s | 8, 55 s | 0 | 8, 68 s | 8, 84 s | 0 |
| CORSAIR FLINT + ROOK | 8, 55 s | 8, 99 s | 1 | 8, 97 s | 8, 148 s | 0 |
| ATLAS FLINT + SAKER | 0 | 5, 126 s | 0 | 0 | 3 | 0 |
| ATLAS SHEAF, FOWLER or THRESHER alone | 0-1 | 0 | 0 | 0 | 0 | 0 |
| ATLAS SAKER + ROOK; + a 26- or 45-degree seeker | 0 | 0 | 0 | 0 | 0 | 0 |
| MASTIFF SAKER + LURCHER, bonus 64 (today's) | 8, 82 s | 8, 59 s | 0 | 7, 133 s | 8, 86 s | 0 |
| MASTIFF, bonus 32 | 8, 95 s | 8, 64 s | 0 | **3** | 8, 98 s | 0 |
| KITE FLINT alone (CALTROP's stand-in) | 8, 73 s | 7, 85 s | 0 | 8, 109 s | 6 | 0 |
| PILGRIM FLINT alone (THISTLE's) | 8, 104 s | 8, 104 s | 0 | 5 | 8, 153 s | 0 |
| LANTERN FLINT alone (WISP's) | 8, 72 s | 8, 101 s | 0 | 8, 106 s | 5 | 0 |

What they say:

1. **Hitscan at a high rate must be bounded by heat or rounds.** Unbounded,
   a 3-damage beam every 3 ticks kills in 11-25 s - five times FLINT. Heat
   (VIGIL) and rounds (THRESHER) are not decoration; they ARE its balance.
2. **Rounds bite**: THRESHER's 240 win the tier-0 fighter and run dry against
   anything bigger at tier 4. That is the shape the owner asked for; the
   MAGAZINE mod and the station's rounds are the counter.
3. **The ATLAS needs an ARC, not more numbers.** No cone, area, seeker or
   damage made the host ATLAS win: it never points at the enemy, even within
   45 degrees long enough to lock. A self-aiming weapon over the front
   HEMISPHERE (WARDEN) or all round (SCEPTRE, CORONA) is the answer; it has
   to be checked on the host once the mechanic is in `rrsim` (wave A2).
4. **LONGSHANKS catches the raider** (8 of 8 at tier 0): a reason to have a
   long-range weapon on the menu.
5. **Halving MASTIFF's bonus is a big move** (tier-4 fighter 7 -> 3 of 8):
   the bonus is worth tuning with care (Q3).
6. **Swapping the KITE's, PILGRIM's and LANTERN's bolt for a non-damaging
   alt** moves each from faster than the CORSAIR to a little slower: what the
   owner's intents ask.

### 5.4 Fixing the findings with weapons rather than stats

| finding | fix by weapon (recommended) | why not a stat |
|---|---|---|
| ATLAS never wins | WARDEN (hemisphere arc) stock; THISTLE alt; an H alt for a looted ROOK; rare SCEPTRE / CORONA | more damage does not help a gun that never points (5.3); a turn rate would make it a fighter |
| MASTIFF's +25% very strong | 4 -> 3 LURCHER rounds; keep the bonus (the owner's "boost to all dmg output") but consider 64 -> 48 (Q3); its identity moves to the only H primary (CULVERIN, a heavy loot) | the bonus is the owner's word for the class |
| PILGRIM fights too well | its bolt becomes THISTLE (defence, not killing) | lowering its hull or armour hurts what it is FOR (carrying cargo through danger) |
| LANTERN wins too comfortably | its bolt becomes WISP (sets up, does not kill) | its speed and turn are what "avoidance" is |
| KITE kills fastest (new) | its bolt becomes CALTROP (punishes the chaser) | its turn is the owner's "turns super quickly" |
| the raider escapes everyone (new) | LONGSHANKS, QUARREL; the MASTIFF and CORSAIR can buy them | the raider's flee is its profile; a weapon is the player's choice |
| WREN slow to kill | nothing: by design; its two mod slots are the way up | - |

---

## 6. Costs and order

### 6.1 The waves (`A` for arms), cheapest first

| wave | delivers | engine | rows to name | attaches to |
|---|---|---|---|---|
| **A0 contract** | SPEC 12.7 and 19 amended: the record's `split` byte and `fx` bits, the free fields' meanings (1.2), the slot's mount bit, mount sizes, mods; `rrsim.py` (record 12 bytes, the fx enum with every fx 0, split 0) and `rrship.py` (the WEAPONS table, PARTS and ITEMS rows, mods, the fit and derive rules, `--selfcheck`); `RR_SIMVER` 24, every recording regenerated and equal to 23's in behaviour (split 0, fx 0) | host only | `t_regulus_sim`, `t_regulus_ship` | after H2 (built); beside H1/H3 |
| **A1 data weapons** | FLINT, SAKER, LURCHER, LONGSHANKS, SHEAF, SERPENTINE, BODKIN in the tables; SPLIT in FLT's `damage`; the slot's mount bit; the class beams as FLINT + stock mods | FLT ~110 B | `regulusflight` (new arms), `regulusexact` | after A0 |
| **A2 ammunition and the arc** | THRESHER, MINION, FOWLER (guns: data); WARDEN's ARC; per-weapon lock, turn and fuse (ROOK, QUARREL, BOMBARD); THRESHER's one-line tracer in FRAME; **the ATLAS re-swept on the host** before its stock changes | FLT ~140 B; FRAME | `regulusflight`, `regulusframe` | after A1 |
| **A3 new behaviours** | HEAT (VIGIL), POINT DEFENCE (THISTLE), DROP (CALTROP), MARK (WISP), EMP (PALL), PAIR (STARLING) - whichever the owner picked; the class stock fits of 3.1; the HUD's heat in the rounds cell | FLT ~300 B; block +4 | `regulusflight`, `regulusframe`, `regulus-route` | after A2 |
| **A4 fitting and mods** | STN's PARTS screen live (fit, unfit, mods in and out, rounds bought), ship record v4, the item rows; `rrderive.inc` with mods | STN, SHL (`rrderive.inc`) | `regulus-hold`, `regulus-hold-exact`, `regulus-save-exact` | after SHIPS-PLAN H4 and H5 (STN, the derivation on the guest) |
| **A5 enemies and drops** | ENEMIES rows with weapons by tier; the AI's use of each (6.4); a kill's weapon drop as a pod (needs SHIPS-PLAN H6) | FLT, NAV's spawn | `regulusflight`, `regulus-pod` | after A3 and H6 |
| **A6 the rares** | BASILISK and CORONA (or the two chosen): STUN, NOVA; given by a debug key until Phase 5's missions | FLT ~90 B; block +1 | `regulusflight` | any time after A3; missions later |
| **the pass** | the soak union of the rows named, `test-full`, the worst tick and the 6.5 bench on CGA (the hitscan lines in the bad scene E), three adapters' HUD | - | - | once, last |

**Before shops** (the owner): A0-A4 land before Phase 4b's MARKET, which
then has weapons, rounds and mods to sell; prices and stock by tier are
4b's to wire to the economy, with this plan's values as the first numbers.
A5 waits for pods (H6) only for the drop; its AI half does not.

### 6.2 Memory

- **The block**: 370 -> 379 (the dozen) or 380 (every mechanic) of 384
  (1.3). The NAV block's move is the next mechanic's price, not this
  plan's.
- **STAT** 46 -> 48 bytes; `EVT_PSTAT` and `RRST_DSTAT` with it.
- **FLT** about +0.45KB for the dozen, +0.6KB for every mechanic, plus the
  AI's ~0.15KB (predicted); FLT's slot is derived (SPEC 2.1).
- **STN** about +1.6KB of tables (28 weapons' PART and ITEM rows ~0.9KB, 36
  mod items 0.72KB) and ~0.5KB of PARTS-screen code (predicted); STN is not
  resident (`RRMC_KEEP`, read only by its rows).
- **The ship record** unchanged in size (4 of its 8 reserved bytes).

### 6.3 Text

Names and descriptions are text:

- **Names** (at most 10 characters: LONGSHANKS and SERPENTINE are 10) live
  in the ITEM rows (STN's) for the station and inventory screens.
- **The two-line descriptions** (about 80 bytes each: 28 x 80 = 2.2KB) go
  in a new TOPIC, **`ARMS`** (SPEC 19.11), read at the PARTS and MARKET door
  into the topic window; the mods' one-line descriptions (12 x 40 = 0.5KB)
  with them. Well under a topic's 8,704 bytes.
- **In flight**, a SCAN of an enemy that names its weapons needs the names
  in the resident TEXT part, which has 153 bytes left (4,455 of 4,608). The
  dozen's names fit (about 100 bytes); all 28 do not. Recommended: a scan
  says the weapon's KIND (`BEAM`, `GUN`, `BOLT`, `MSL`: five words, 20
  bytes) and the name only for the dozen; or the scan's text moves to a
  topic (a SYSTEM-mode door, Q7).

### 6.4 What the AI needs

The enemy's fire (`enemy_try_fire`) already fires a beam, a bolt or a
missile by its profile's cone; GUNs are beams with rounds. The rest:

| weapon | the enemy's rule (proposed) | cost |
|---|---|---|
| VIGIL | fires while in the cone; HEAT refuses it at the ceiling (the same rule) | none |
| WARDEN, SCEPTRE | the enemy's mounts are already turrets; the ARC replaces the cone | none |
| THISTLE | fires when a player missile chasing it is within its range (the flare's trigger, on phase 2) | ~20 B |
| CALTROP | drops when the player is BEHIND it (z < 0) within 1.5 km, in FLEE or BREAK | ~30 B |
| WISP | as a bolt; its mark on the player makes the enemy's seeker lock at once (`pmark`) | none |
| PALL, ROOK, STARLING, BODKIN, QUARREL | as a missile (its own lock time and turn) | none |
| TITHE, TALON | as a beam | none |
| BASILISK, CORONA, SCEPTRE, LODESTONE | player only (rares); a boss at REGULUS may carry one (Phase 5) | - |

And the host bot (`rrsim.bot_input`) learns the same, so `sweep` and the
recordings keep flying every weapon.

---

## 7. Open questions for the owner, each with a recommendation

*After the owner's pick, section 9.9 says which of these are answered; what
is still open is 12.8's list, and every open question is now in
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md).*

- **Q1 Which weapons?** Tick the menu. Recommend the twelve marked `[x]`
  (with the three that exist: fifteen), which cover every role of the
  balance rows.
- **Q2 Which two rares?** Recommend BASILISK (the game's own name: Pliny's
  basilisk is *regulus*) and CORONA (the crown; all round, which is also the
  ATLAS's best friend). SCEPTRE and LODESTONE are the alternatives.
- **Q3 MASTIFF's bonus.** Recommend keeping it on every mount (the owner's
  words) but 64 -> 48 (+19%) and 4 -> 3 missiles; folded AFTER the mods so
  it also scales them (stronger late) - or BEFORE them, so a mod is worth
  the same on every hull. Recommend after, and watch it.
- **Q4 Rounds between fights.** Today a Skirmish starts full; in a run the
  ship record keeps them. Recommend: rounds bought at stations only, no
  ammunition items in the hold (one less thing in a small hold).
- **Q5 Mods: permanent or swappable?** Recommend swappable at a station,
  free (the mod returns to the hold), and no trade-off mods yet.
- **Q6 The ATLAS's arc.** Recommend WARDEN over the front hemisphere, to be
  confirmed by the host sweep in A2 before the class's stock changes; if
  the hemisphere is still not enough, all round (then SCEPTRE is not rare
  enough to be special, and CORONA is the ATLAS's rare).
- **Q7 Weapon names on a scan.** Recommend the kind word for every weapon
  and the name for the dozen (resident TEXT has room for those only).
- **Q8 The rest of the cut-off list.** The message stopped after "a
  gatling": tell us what else was on it, and it joins the menu.

---

## 8. Utilities: a slot for what is not a weapon

**The owner's request (2026-12-07), verbatim:**

> Let's add a 'utility' slot to ships (or two, depending on the hull).
> Something to hold something not a weapon, but that could have a combat
> (or out of combat) effect. A shield booster, a jump jammer (holds raiders
> and ships that run), a salvage arm (boosts salvage), and maybe even a
> cargo bay extender (for ships not completely full in the inv view
> already). Then have the agent design some more useful items.

As with the weapons this is a MENU: 24 candidates. **The `[x]` marks are
now the OWNER'S PICK (section 11)**; the eight first recommended were MANTLE,
PORTCULLIS, GLEANER, PANNIER, THISTLE, TINKER, COURSER and FETCH. A role table follows the menu so that any pick stays
balanced. Every number is **proposed**; the **host** figures in 8.6 were run
for this section with `rrsim`/`rrship` from a scratch script (the host bot,
or a passive player where survival is the question), changing no file.

### 8.0 The utility menu (tick what you want)

PASSIVE = always on; AUTO = acts by itself in the tick; ACTIVE = a key
(typed, recorded as an event); HELD = a key held (an input bit). Engine
cost: **derive** = a term in the derivation only, no tick time; **out** =
read by NAV, SCR or STN outside FLT's tick; **tick** = a small rule in the
tick; **key** = a key, a link field, an event, a HUD lamp and a timer
(8.2). Source as the weapons'.

| take | # | name | type line | mode | one line | engine | source |
|---|---|---|---|---|---|---|---|
| [x] | U1 | **MANTLE** | shield booster (owner) | ACTIVE | +40 shield at once for 160 energy, 15 s cooldown | key | buy |
| (moved: a shield part upgrade, 11.2) | U2 | **BUCKLER** | shield regulator | PASSIVE | shields start recharging sooner (delay x5/8) | derive | buy |
| (moved: a plant part upgrade, 11.2) | U3 | **CISTERN** | capacitor | PASSIVE | energy store +50% | derive | buy |
| [x] | U4 | **PORTCULLIS** | jump jammer (owner) | ACTIVE toggle | while on, no ship inside its reach can jump - nor can you; a runner turns to fight or runs out of reach (10.2) | key + tick | buy, tier 2+ |
| [ ] | U5 | **SNARE** | drive fouler | AUTO | an enemy's escape takes twice as long to spool | tick | loot |
| [x] | U6 | **GLEANER** | salvage arm (owner) | PASSIVE | salvage +25% (stacks with MAGPIE's +50%), pods taken in from twice as far | out | fit: MAGPIE; buy |
| [x] | U7 | **PANNIER** | cargo bay extender (owner) | PASSIVE | +2 hold cells (+4 MAGPIE) where the hull has room | derive | buy |
| [x] | U8 | **PRIESTHOLE** | hidden hold cell | PASSIVE | one cell a breach cannot lose and a scan cannot see | out | loot |
| [x] | U9 | **WARHORN** | lure beacon | PASSIVE | more interceptions, one more loot draw a kill | out | buy |
| [x] | U10 | **HUSH** | signature damper | PASSIVE | fewer interceptions (x3/4) | out | buy |
| [ ] | U11 | **TINKER** | repair drone | AUTO | out of combat, mends 1 hull every 2 s, up to 75% | tick | buy |
| [x] | U12 | **HAUBERK** | ablative plating | PASSIVE | +40 hull that a station mends free | derive + out | buy |
| [x] | U13 | **GOVERNOR** | plant tuner | PASSIVE | routing goes all the way: SHD all to shields, WPN all to guns | tick | loot |
| [x] | U14 | **COURSER** | afterburner | HELD | x1.5 top speed while held, 3 energy a tick, no firing | key (input bit) + tick | fit: KITE; buy |
| [ ] | U15 | **SPUR** | drive kicker | ACTIVE | the next escape spool in half the time, for 10% of the hull | key, NAV | buy |
| [x] | U16 | **FETCH** | decoy projector | AUTO | your flares take every missile chasing you and last twice as long | tick | fit: LANTERN; buy |
| [ ] | U17 | **CENSER** | lock smoke | AUTO | an enemy seeker takes three times as long to lock on you | tick | buy |
| [x] | U18 | **QUIVER** | flare rack | PASSIVE | +4 flares | derive | buy |
| [x] | U19 | **THISTLE** | flak / point defence (from the weapons menu; the owner's pick) | AUTO | shoots down a missile inside 1 km, and 1 damage to a ship inside 800 hu; LARGE hulls only (9.2) | tick | fit: PILGRIM, ATLAS; buy |
| [ ] | U20 | **TALON** | tow beam (from the weapons menu) | ACTIVE | holds a ship near you to your speed for 3 s | key + tick | loot |
| [x] | U21 | **TUSK** | ram prow (from the weapons menu) | PASSIVE | a bump deals 30, and costs you half | tick | loot |
| [x] | U22 | **SQUIRE** | aim assist | PASSIVE | every hitscan weapon's targeting area +12 | derive | buy |
| (replaced by MASTHEAD, 11.4) | U23 | **SPYGLASS** | long scanner | PASSIVE | an enemy's scan shows its weapons, hull and shields, at 8 km | out | buy |
| [x] | U24 | **REPRIEVE** | last-chance jump | AUTO, one use | the first time the hull reaches 0, it is 1 and you are out | tick | loot (rare) |

**Picking a set that stays balanced, whichever eight.** One of each row:

| role | candidates | why |
|---|---|---|
| SURVIVE a fight | MANTLE, BUCKLER, CISTERN, HAUBERK | the WREN and the slow hulls need a way to last that is not hull, which costs credits |
| HOLD a runner | PORTCULLIS, SNARE, TALON | the raider escapes nearly every class (5.2) |
| answer MISSILES | THISTLE, FETCH, CENSER, QUIVER | the hulls that cannot dodge |
| MOVE or leave | COURSER, SPUR, HUSH | the KITE's and LANTERN's avoidance; any hull's way out |
| EARN | GLEANER, PANNIER, PRIESTHOLE, WARHORN | the run's economy (salvage, cargo, loot) |
| MEND between fights | HAUBERK (TINKER not taken, 11.1: hull is mended at a station, for credits) | hull costs credits (SPEC 19.5) |
| (optional) HIT HARDER | SQUIRE, GOVERNOR, TUSK | fighters that want more from their guns |

**Not offered** (the machine or the design refuses): a cloak (the enemy's
AI would need a second view of the player, a second phase-1 cost); a
second simultaneous weapon fire (that is a third mount); an autopilot that
steers (the input word is the player's: a utility that writes it breaks
what a recording means); a shield facing (the hit tests carry no bearing
to the shield); anything that MAPS (the owner: galaxy scanning is a later
phase).

### 8.1 The slot

**Slots per class.** The rule: a ship built to FIGHT gets its strength in
its weapons and one utility; a ship built for something else gets TWO,
because its gear is its game.

| class | slots | the owner's intent (SHIPS-PLAN 3.1) and why | stock, recommended |
|---|---|---|---|
| WREN | 1 | "not great ... a challenge to actually win in this ship" | empty: the starter earns its gear |
| KITE | 1 | "You dodge and run more than fight" - one slot, and it should run | COURSER |
| CORSAIR | 1 | "good all around fighting stats" - a fighter | empty |
| MASTIFF | 1 | "Heavy hard hitting weapons" - a fighter | empty (PORTCULLIS suits it: a gunship that keeps runners in) |
| PILGRIM | 2 | "Medium cargo. Can still dogfight, but not as well" | THISTLE, empty |
| ATLAS | 2 | "Doesn't want to dogfight" - its utilities are its defence | THISTLE, empty |
| LANTERN | 2 | "an avoidance Kite" | FETCH, empty |
| MAGPIE | 2 | "Magpie salvages more" | GLEANER, empty |

A third slot, or a second for a fighter, is a natural Phase 6 META unlock
(Q-U5). A slot count is class data (two bits a class, beside the mount
sizes of 3.1).

**A utility is a PART and an ITEM**, as a weapon is (3.2): two new PART
SLOTS, **UTIL1 6 and UTIL2 7** (`rrship.PS_*`; SPEC 19.3 has six today),
each holding a part id, 0 empty. Unfitted it sits in the hold (stack 1, its
mass); it is fitted on the PARTS screen at a station, bought or looted.
**No mods on utilities**: a utility comes in GRADES as separate items
(MANTLE, MANTLE II, MANTLE III), gated by tier as mods are (4.4) - no state
per instance, so no bytes in the ship record beyond its id. Fitting is
free; a PANNIER cannot be unfitted while its extra cells hold anything
(refused: `EMPTY THE BAY FIRST`).

### 8.2 How a utility reaches the simulation

The project's rule holds: outfitting DERIVES the stat block, combat reads
only that. So there are four kinds, by cost:

| kind | how | tick cycles (model, predicted) | examples |
|---|---|---|---|
| **derive** | a term in `rrship.derive` on a STAT field that exists - `shield_max`, `shield_delay`, `energy_max`, `hull_max`, `flares`, a hitscan mount's `area` - or on the hold MASK | **0** | BUCKLER, CISTERN, PANNIER, QUIVER, SQUIRE, HAUBERK |
| **out** | read by NAV (interception odds, the spool), SCR (salvage, pick-up, scans) or STN (repair, breach) - never by FLT's tick | 0 in the tick; a compare where the other module already decides | GLEANER, HUSH, WARHORN, SPYGLASS, PRIESTHOLE |
| **tick** (AUTO) | a rule in FLT keyed by the utility's KIND (`putil`, below) | 5-40 on the path it touches; THISTLE +~250 on a shot | TINKER (no-enemy ticks only), FETCH, CENSER, GOVERNOR, TUSK, SNARE, REPRIEVE, THISTLE |
| **key** (ACTIVE, HELD) | a typed key -> the link -> an EVENT at the end of a tick (as P's routing is, SPEC 19.8), or a held key's input bit; a timer; a HUD lamp | ~50 on the tick it fires; PORTCULLIS ~50 a phase-2 tick while on; COURSER ~40 a tick while held | MANTLE, PORTCULLIS, TALON, SPUR, COURSER |

None of them touches the worst tick (16,108 model, about 20,400 measured,
SPEC 12.5.3) by more than THISTLE's shot, which the weapons' section
already priced (1.3).

**Keys** (for the keyboard rework, 19.12's list): **U** the first utility
slot, **V** the second (typed; free in every flight row today). **COURSER
is HELD and takes bit 15 of the input word** - the ONE bit left (12.1) - on
**B**. So only one HELD utility can exist without a wider input word;
every other active one is TYPED and recorded as an event, which is also how
a replay sees it. **The event**: `EVT_UTIL` (10; 1 byte: the slot, and for a
toggle its new state), FLT's tick taking `RRSL_UTIL` (a new link byte: the
presses by slot) at the END of a tick, as `EVT_ROUTE`. `EVT_PSTAT` carries
the STAT block and `putil` (49 bytes), so a refit replays. **The HUD**:
`RRSX_UTIL` (1 byte: two bits a slot - none, ready, on, cooling),
`RRSX_SIZE` 20 -> 21; two 3-letter lamps beside the routing field (`MNT`,
`JAM`), in the left block the console form covers - a few cells on a
change, round-robin (13.3).

**The simulation block needs 3 bytes, the player's only**: `putil` (db: the
two slots' TICK kinds, a nibble each - the 13 tick kinds of the menu fit in
15) and `utim` (db x 2: a slot's timer - the cooldown, a drone's count, or
bit 7 = ON for a toggle). **With the weapons' dozen (379, 1.3) that is 382
of 384; with every weapon mechanic (380), 383 *(superseded by 9.4: STATE is
re-laid in A0, and the totals for the owner's pick are 9.4's)*. The NAV block does NOT have
to move.** It would for ENEMY active utilities (+3 more: an enemy kind and
two timers); this plan gives enemies PASSIVE utilities only, which are
terms in their row's stat (8.7) and cost no block byte. A derive-only
utility costs no block byte at all.

**The ship record** (32 bytes, SPEC 19.6) has 8 reserved bytes: the
weapons take 4 (mods, 4.2), the two UTIL part ids take **2**, and **2 stay
reserved**. Still 32 bytes; it becomes v4 with the weapons' change.
REPRIEVE's use is its slot's id going to 0 (SCR writes the record after
the fight).

### 8.3 The four the owner named

**MANTLE - shield booster** (U1). `+40` shield at once (to `shield_max`)
and `shield_delay` 0 (recharge resumes), for 160 energy; 15 s cooldown (546
ticks in `utim`). M, 3 t, 900 CR. *Host (8.6): a passive WREN lasts 38 s
against a tier-3 fighter; with MANTLE 75 s. At 60 shield / 120 energy / 10
s it outlasted the fighter outright - too strong; at 30 / 150 / 20 s, 55
s.* Alternatives: BUCKLER (38 -> 48 s), CISTERN, HAUBERK (38 -> 46 s).
Shop: `A CLOAK OF FORCE THROWN ON IN A HURRY.` / `IT WILL NOT DO IT TWICE
QUICKLY.`

*(The cornered rule below is REPLACED by the owner's choice rule, 10.2: a
jammed runner turns to fight OR outranges the jammer.)* **PORTCULLIS - jump jammer** (U4). How a ship runs today (`rrsim.decide`
and `envelope`): an enemy whose hull falls under `hull_max >> flee_shift`
(the raider: half) goes to **FLEE**, runs at top speed and counts `jump_t`
decisions (96, about 8 s), then JUMPS OUT (`RES_E_ESCAPED`); separately, a
contact that stays beyond `R_BREAK` (12 km) for `BREAK_TICKS` (5 s) or
reaches `FENCE` ends (escaped, if it was fleeing). The jammer, ON (toggled
by its key):

- **(a)** an enemy within 12 km does not count its FLEE spool: it cannot
  jump;
- **(b)** an enemy in FLEE while jammed is CORNERED: it turns and fights
  (back to APPROACH; its `flee_shift` ignored while jammed);
- **(c)** the player's own drive is jammed too (`DRIVE JAMMED`, NAV's rule
  reading `utim`'s ON bit): you cannot run either.

It costs **2 energy a phase-2 tick (24 a second)** - two thirds of a plant
of 5's BAL income - so a ship holding one routes WPN or fires less. In the
tick: one compare at FLEE's countdown, one at `decide`'s flee entry, the
drain on phase 2 (~50 cycles). M, 6 t, 1,600 CR, tier 2 and up. *Host
(8.6): (a) alone turns every raider escape into an endless chase (no win
at 165 s): the raider still out-runs the bot. With (b), every class tried
wins every raider fight (8 of 8 at tiers 0 and 4).* So (b) is part of the
design. Alternatives: SNARE (AUTO: the spool x2), TALON. Shop: `DROP THE
GATE. NOBODY LEAVES -` / `YOU INCLUDED.`

**GLEANER - salvage arm** (U6). Salvage is a later wave (SHIPS-PLAN 9:
debris salvaged into SCRAP; pods pulled INTO the hold, H6). The class field
`salvage` (/256 added to a salvage's yield) is MAGPIE 128 (+50%). GLEANER
ADDS 64 (+25%) to it - additive, capped at 255 (+99%): a MAGPIE with a
GLEANER is +75%, any other hull +25% - and doubles the pod pick-up reach
(taken within 128 hu instead of `TF_IN`'s 64, SCR's test). Out of the tick
(SCR). **Inert until salvage lands** (Q-U6) - *it landed 2026-12-08 (SPEC
12.10.9, `RR_ABI` 95): the +64 is read by SCR's load and GLEANER is sold;
MAGPIE's stock GLEANER makes it 128 + 64 = 192 (+75%) and a second one 255.
The doubled pick-up reach is NOT built (the pod's `TF_IN` stays 64 hu).* M, 5 t, 700 CR; MAGPIE's
stock. Shop: `A LONG ARM AND A PATIENT CLAW.` / `WRECKS GIVE MORE TO THOSE
WHO ASK.`

**PANNIER - cargo bay extender** (U7). Adds hold cells to the class's mask,
**only where the lattice has free cells inside the hull's outline at the
grid's present size** - the same cell pitch and outline zoom as today on
all three adapter forms (CGA/EGA/VGA's 185 x 104 grid area, Hercules' 320
x 160), each new cell at least 80% inside the outline (`rrshipart`'s
`COVER_PICK`). Computed for this plan with `rrshipart`'s own functions
(`grid`, `coverage`, `raster`, `pixel_outline`):

| class | cells today | the most that fit | where (col, row) | recommended PANNIER | the new mask |
|---|---|---|---|---|---|
| WREN | 6 (3 x 2) | 6 | none: at its pitch no further cell is inside the hull | **cannot take one** | - |
| KITE | 3 (an L) | 7 (lattice 4 x 3) | (1,1), (2,1), (0,2), (1,2) | +2: (1,1), (2,1) -> 5 | `00000703h` |
| CORSAIR | 4 (2 x 2) | 8 (4 x 3) | (2,1), (3,1), (0,2), (1,2) | +2: (2,1), (3,1) -> 6 | `00000F03h` |
| MASTIFF | 6 (3 x 2) | 8 (4 x 2) | (3,0), (3,1) | +2 -> 8 | `00000F0Fh` |
| PILGRIM | 16 | 16 | its own lattice's (5,0) and (5,2) fall outside the hull | **cannot take one** | - |
| ATLAS | 28 (7 x 4) | 28 | none: 7 x 4 is the most CGA/VGA can show | **cannot take one** | - |
| LANTERN | 4 (2 x 2) | 7 (5 x 2) | (2,0), (3,0), (2,1) | +2: (2,0), (3,0) -> 6 | `0000030Fh` |
| MAGPIE | 12 (4 x 3) | 20 (6 x 4) | (4,1), (5,1), (4,2), (5,2), and row 3 | +4: (4,1), (5,1), (4,2), (5,2) -> 16 | `003F3F0Fh` |

A larger lattice moves where the grid sits, so each class that takes an
extender needs a SECOND grid record (gx, gy, pw, ph: 4 bytes a class a
form, 40 bytes for five classes, in STN) and its mask added to
`rrshipart.py --selfcheck`'s proofs - that tool, not this table, is the
authority, and the wave that builds PANNIER runs it. Cost: 3 t, 600 CR;
derive only (the mask). *(12.7: only cargo weighs; the PANNIER's own mass and the findings below
about part mass no longer apply.)* **The speed**: the extra cells' CARGO slows the
ship through the load (19.3) - *host: a MASTIFF with 6 cells of ORE (120 t)
LOSES every fight against the raider; with 8 it wins none against the
gunship* - which is the trade-off. Two findings (Q-U4): a part's mass is
ADDED TO THE HULL'S (19.3), which makes the hull LESS slowed by cargo (the
load divides by it), so the PANNIER's own 3 t costs nothing; and the load's
floor `F_MIN` (half speed) means a MAGPIE full of ORE is already at the
floor, so four more cells of ORE cost it no more speed. Shop: `TWO MORE
BASKETS, SLUNG WHERE THE` / `HULL HAS ROOM. NOT EVERY HULL HAS.`

### 8.4 The weapons that move here

| weapon-menu entry | where it belongs | why |
|---|---|---|
| CALTROP (mine) | **stays a WEAPON**, alt mount | it deals damage, carries rounds and lives in a slot like a bolt |
| THISTLE (flak) | **a UTILITY, AUTO** (U19) | defence, little damage. As AUTO it needs no key: it fires when an enemy missile chasing you is inside 1 km (the `EV2_NEAR` test the tick already makes), 6 energy, cool 18, one kill draw under 208/256 |
| TALON (tow) | **a UTILITY, ACTIVE** (U20) | no damage; a hit holds the target's speed to yours for 3 s; 40 energy, 6 s cooldown; later it pulls pods |
| TUSK (ram prow) | **a UTILITY, PASSIVE** (U21) | it is not fired: a bump deals 30 (once per `BUMP_COOL`) and halves your own bump loss |

*(Superseded by the owner's pick, section 9: THISTLE is a UTILITY for the
LARGE hulls; BOMBARD, CALTROP, WISP, TALON and TUSK were not taken; the
stock fits are 9.3's.)* **The weapons' dozen re-checked**: THISTLE leaves it and **BOMBARD**
(ATLAS answer B, an H weapon) comes in - VIGIL, THRESHER, LONGSHANKS,
WARDEN, CULVERIN, BOMBARD, WISP, ROOK, PALL, CALTROP, and the rares
BASILISK and CORONA. The weapon role table's "answer to MISSILES" row is
now met from the UTILITY menu (THISTLE, FETCH, CENSER) or by CORONA.
**The stock fits change** (3.1): PILGRIM: FLINT and LURCHER x2 (its THISTLE
is a utility now; two missiles are finite - the WREN's pair kills in 85-91
s, slower than the CORSAIR - so it can fight, if not as well); ATLAS:
WARDEN and BOMBARD, utilities THISTLE and one empty; KITE: FLINT and
CALTROP, utility COURSER; LANTERN: FLINT and WISP, utility FETCH; MAGPIE:
FLINT and LURCHER x2, utility GLEANER; WREN, CORSAIR and MASTIFF as 3.1,
their slot empty.

### 8.5 The other candidates

Shop lines are two of at most 38 characters; masses in tonnes, values in
CR; every number proposed.

- **U2 BUCKLER** - shield regulator. PASSIVE: `shield_delay x 5/8`.
  `IT TELLS THE SHIELD THE BLOW IS` / `OVER SOONER THAN IT THINKS.` M, 3 t,
  700. Derive. Host: 38 -> 48 s (a passive WREN against a tier-3 fighter).
- **U3 CISTERN** - capacitor. PASSIVE: `energy_max x 3/2`: an energy weapon
  fires through a lull, a MANTLE twice. `A DEEP TANK OF POWER FOR THE` /
  `MOMENT THE PLANT CANNOT KEEP UP.` M, 4 t, 600. Derive.
- **U5 SNARE** - drive fouler. AUTO: an enemy's FLEE spool counts at half
  speed (`jump_t` x2). Weaker than PORTCULLIS: it still escapes, later.
  `A BURR IN THEIR DRIVE. THEY CAN` / `STILL LEAVE - SLOWLY.` L, 2 t, loot.
  Tick (~10 at the FLEE entry).
- **U8 PRIESTHOLE** - hidden hold cell. PASSIVE: the class's first cell is
  never breached (19.5 skips it) and hides `ITF_CONTRA` items from scans
  (Phase 4b's contraband). `A CELL BEHIND A CELL. WHAT IS IN` / `IT IS
  NOBODY'S BUSINESS.` L, 1 t, loot. Out (STN, SCR).
- **U9 WARHORN** - lure beacon. PASSIVE: NAV's interception odds x5/4, and
  a kill's debris field takes one more loot draw (+~150 cycles on a kill).
  For hunting. `TELL THEM WHERE YOU ARE. THE` / `BRAVE ONES COME, AND PAY.`
  L, 2 t, 500. Out (NAV), and a flag in `field_born`.
- **U10 HUSH** - signature damper. PASSIVE: interception odds x3/4 (NAV's
  `intercept_spawn`). For the runners; it is not map scanning. `QUIET
  ENGINES, DARK HULL. FEWER` / `EYES FIND YOU IN THE LANES.` L, 2 t, 800.
  Out (NAV).
- **U11 TINKER** - repair drone. AUTO: with NO enemy present (`SF_ENEMY`
  off), +1 hull every 72 ticks (2 s, `utim` counting), up to 75% of
  `hull_max`; never a breached cell. A free, slow alternative to REPAIR's 2
  CR a point (19.5): it costs a slot and time. `A SMALL MACHINE WITH A
  WELDER AND` / `NO SENSE OF HURRY.` M, 4 t, 1,200. Tick (~15 on a
  no-enemy tick, the cheap ones: 2,757 cycles on the mean, 12.5).
- **U12 HAUBERK** - ablative plating. PASSIVE: `hull_max +40`; STN's
  REPAIR mends those 40 free (the layer is replaced, not repaired). Host: 38
  -> 46 s. `A SKIN TO LOSE INSTEAD OF YOUR` / `OWN. STATIONS REPLACE IT
  FREE.` M, 8 t, 900. Derive + out (STN).
- **U13 GOVERNOR** - plant tuner. PASSIVE: the routing split `q` (2, 3, 1)
  becomes (2, 4, 0): SHD sends everything to the shields, WPN everything to
  the guns; BAL unchanged. `IT TAKES THE BRAKE OFF THE` / `ROUTING. CHOOSE
  WELL.` M, 3 t, loot. Tick (the split's table, worked out at a routing
  change).
- **U14 COURSER** - afterburner. HELD (B, input bit 15): `speed_max x 3/2`
  while held, 3 energy a tick (109 a second: a 400 store lasts about 4 s),
  and neither mount fires while it burns. The KITE's way out. `MORE FIRE
  OUT OF THE BACK THAN` / `THE BUILDERS INTENDED.` L, 3 t, 900. Tick (~40
  while held).
- **U15 SPUR** - drive kicker. ACTIVE: the next escape spool (NAV's
  `ESCAPE_SPOOL`) takes half its ticks; it costs 10% of `hull_max`; once a
  system. `KICK THE DRIVE AND HOPE THE` / `HULL HOLDS. IT USUALLY DOES.` L,
  2 t, 800. Key, NAV.
- **U16 FETCH** - decoy projector. AUTO: a flare you drop decoys EVERY
  missile chasing you (`DECOY_CH` 255 instead of 160, in `decoy()` reading
  `putil`) and lives `FLARE_LIFE x 2`. `A FLARE THAT LOOKS MORE LIKE YOU` /
  `THAN YOU DO.` L, 2 t, 1,000. Tick (~10 a flare).
- **U17 CENSER** - lock smoke. AUTO: the enemy's seeker on you counts by 1,
  not 3 (`elock`: a lock in 1.5 s, not 0.5). `A HAZE THAT SEEKERS CANNOT` /
  `MAKE UP THEIR MINDS ABOUT.` L, 2 t, 900. Tick (~5).
- **U18 QUIVER** - flare rack. PASSIVE: `flares +4`. `MORE FLARES. THAT IS
  ALL IT IS,` / `AND IT IS ENOUGH.` L, 2 t, 400. Derive.
- **U22 SQUIRE** - aim assist. PASSIVE: every hitscan mount's `area +12`
  (a beam's or a gun's). The crew aid; it does not steer. `A SECOND PAIR OF
  HANDS ON THE` / `TRIGGER. IT KNOWS WHEN.` M, 2 t, 1,100. Derive.
- **U23 SPYGLASS** - long scanner. PASSIVE: S on an enemy in contact shows
  its weapons (by kind, 6.3), hull and shields as percentages, out to 8 km.
  In-system only; galaxy scanning is the later phase's. `LOOK BEFORE YOU
  QUARREL.` / `IT SEES WHAT THEY CARRY.` L, 1 t, 600. Out (SCR's panel).
- **U24 REPRIEVE** - last-chance jump. AUTO, ONE USE: the first time the
  hull reaches 0 in a fight, it is 1, the contact ends as "player escaped",
  and the REPRIEVE is spent (`putil`'s nibble cleared; SCR clears the
  part). Loot only, rare (1 drop in 64 at tier 5+). `THE CROWN'S MERCY,
  ONCE. DO NOT` / `ASK FOR IT TWICE.` M, 3 t. Tick (~15 at the hull-0
  test).

### 8.6 What the utilities change in the balance frame (host)

Eight seeds each, the host bot, the tier named. The mechanics are not in
`rrsim`; each was approximated from outside the tick - a hook between ticks
for MANTLE, a profile or a stat changed for PORTCULLIS, BUCKLER, HAUBERK and
the cargo - which is as far as a host figure goes before A0 puts them in.

**The jammer against the raider** (wins / escaped / still going at 165 s,
and the mean length):

| class | today, t0 | today, t4 | drive jammed (a), t0 / t4 | jammed and CORNERED (a + b), t0 / t4 |
|---|---|---|---|---|
| WREN | 0 / 8 / 0, 65 s | 0 / 8 / 0, 95 s | 0 / 0 / 8 both | **8 wins**, 75 s / **8**, 112 s |
| CORSAIR | 0 / 8 / 0, 48 s | 0 / 8 / 0, 69 s | 0 / 0 / 8 both | **8**, 54 s / **8**, 83 s |
| PILGRIM | 0 / 8 / 0, 59 s | 0 / 8 / 0, 80 s | 0 / 0 / 8 both | **8**, 63 s / **8**, 98 s |
| LANTERN | 0 / 8 / 0, 44 s | 0 / 8 / 0, 61 s | 0 / 0 / 8 both | **8**, 47 s / **8**, 68 s |
| MASTIFF | 0 / 7 / 1, 100 s | 0 / 4 / 4, 135 s | 0 / 2 / 6; 0 / 0 / 8 | (not run) |
| KITE | 3 / 5 / 0, 32 s | 0 / 8 / 0, 44 s | 4 / 0 / 4, 100 s; 0 / 0 / 8 | (not run) |

Suspending the range break as well as the drive changed nothing from (a):
once it cannot jump, the raider is never 12 km away for 5 s. **So holding
the drive is not enough; the runner must turn.** (b) is one AI rule, and
the reason PORTCULLIS costs energy: a fight the player forces is a fight
they pay for.

**Survival utilities.** The bot player never LOSES a fight today (5.2), so
a survival item shows only in a PASSIVE player's time to die (seconds,
against a tier-0 / tier-3 fighter):

| | WREN | CORSAIR | ATLAS |
|---|---|---|---|
| nothing | 38 / 35 | 43 / 41 | 89 / 86 |
| MANTLE at 60 / 120 energy / 10 s | **never dies** (165) | never | never |
| MANTLE at 40 / 160 / 15 s (proposed) | 75 / 76 | 73 / 69 | - |
| MANTLE at 30 / 150 / 20 s | 55 / 54 | 56 / 53 | - |
| BUCKLER (delay x5/8) | 51 / 48 | 53 / 50 | 131 / 129 |
| HAUBERK (+40 hull) | 49 / 46 | 49 / 48 | 99 / 96 |

A shield booster on the WREN doubles how long it lasts but wins it nothing
by itself (with MANTLE against a tier-6 gunship: still no win at 165 s):
its guns are the limit, by design.

**Cargo, the PANNIER's cost** (cells full of ORE, tier 0; wins of 8 and the
mean length against the fighter / gunship / raider):

| class | empty | its own cells full | with the PANNIER's full too |
|---|---|---|---|
| CORSAIR | 8, 66 s / 8, 78 s / escaped | 4 cells: 8, 97 s / 8, 84 s / escaped | 6 cells: 6 (2 going) / 8, 99 s / 7 escaped |
| KITE | 8, 31 s / 8, 37 s / 3 wins | 3: 8, 38 s / 8, 39 s / escaped | 5: 8, 47 s / 8, 42 s / escaped |
| MASTIFF | 8, 72 s / 8, 53 s / 7 escaped | 6: 4 / 1 / **lost 8** | 8: 2 / 0 / **lost 8** |

Load factors (19.3, /256 of top speed, cells full of ORE): KITE 160 -> 128
with the PANNIER's cells, CORSAIR 177 -> 153, MASTIFF 192 -> 177, LANTERN
153 -> 128; MAGPIE, PILGRIM and ATLAS full are already at `F_MIN` 128.

### 8.7 Order, memory and text

**The waves** (6.1's, amended):

- **A0** writes the utility contract with the weapons': PART SLOTS 6 and 7,
  the slot counts, `putil`/`utim`, `EVT_UTIL`, `RRSL_UTIL`, `RRSX_UTIL`, the
  ship record v4's two ids; `rrship.py` gains the UTILITY table, the derive
  terms and PANNIER's masks (proved by `rrshipart`); `rrsim.py` the tick
  kinds behind `putil` 0 = none (today's rule).
- **A3u, beside A3**: the TICK and KEY utilities in FLT - MANTLE,
  PORTCULLIS with the cornered rule (FLT's `decide`) and NAV's jam, THISTLE
  as AUTO, FETCH, COURSER and its input bit (TINKER not taken), whichever the owner
  picked; VID's two lamps. Rows: `regulusflight`, `regulusframe`,
  `regulus-route` (the lamps on three adapters), `regulusnavkeys` (U, V, B).
- **A4 carries the rest with the weapons' mods**: the PARTS screen fits a
  utility into UTIL1 and UTIL2; `rrderive.inc` folds the derive terms and the
  mask; STN's REPAIR (HAUBERK) and breach (PRIESTHOLE) rules; SCR's
  SPYGLASS panel; NAV's HUSH and WARHORN odds. Rows: `regulus-hold`,
  `regulus-hold-exact`, `regulus-save-exact`.
- **Before shops**: A0, A3u and A4, with the weapons'. GLEANER lands with
  salvage (later); until then it is not sold.
- **Enemies** (A5): an ENEMY row may name PASSIVE utilities by tier (a
  tier-4 gunship with a BUCKLER, a tier-6 raider with a QUIVER) - terms in
  its row's stat, no block byte. Enemy ACTIVES are not in this plan (the NAV
  block would move, 8.2).

**Memory** (predicted). The block +3 (8.2). STAT unchanged (the derive
terms land in existing fields). FLT about +0.35KB for the recommended
eight's tick and key rules, NAV ~+60 B (the jam reads `utim`; SPUR; HUSH),
SCR ~+80 B (GLEANER, SPYGLASS), STN ~+0.6KB (24 PART and ITEM rows 0.5KB,
PANNIER's grid records 40 B, the fit rules), VID ~+40 B a build for the
lamps, the spine one link byte.

**Text.** Names in the ITEM rows (at most 10 characters: PRIESTHOLE and
PORTCULLIS are 10); descriptions in the same topic as the weapons', renamed
**`OUTFIT`** (weapons, mods and utilities: 2.2 + 0.5 + 1.9KB = 4.6KB of
8,704). The NOTE lines (`MANTLE UP`, `JAMMER ON`, `THEY CANNOT JUMP`,
`REPRIEVE SPENT`) are flight text: about 60 of the resident TEXT part's 153
spare bytes, which the weapons' names also want (6.3) - together about 160:
one of the two moves to a topic (Q7).

### 8.8 Open questions for the owner (utilities)

*Q-U2, Q-U3 and Q-U7 were answered in section 10 (10.2, 10.5); Q-U1 (which
utilities) in section 11; what is still open is 12.8's list and
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md).*

- **Q-U1 Which utilities?** Recommend the eight marked: the owner's four
  (MANTLE, PORTCULLIS, GLEANER, PANNIER), THISTLE, TINKER, COURSER and
  FETCH - one of each role.
- **Q-U2 Slots.** Recommend one for the WREN, KITE, CORSAIR and MASTIFF,
  two for the PILGRIM, ATLAS, LANTERN and MAGPIE.
- **Q-U3 The cornered rule.** The jammer alone made every raider fight an
  endless chase (8.6). Recommend: a jammed runner TURNS AND FIGHTS, and the
  jammer jams your own drive too.
- **Q-U4 Mass.** Recommend a utility's (and every part's) mass count as
  CARGO rather than hull, so a PANNIER costs speed even empty; and a look
  at `F_MIN`, under which more cargo costs nothing.
- **Q-U5 A third slot** as a META unlock (Phase 6). Recommend per class,
  the fighters' second slot first.
- **Q-U6 GLEANER before salvage.** Recommend not selling it until salvage
  lands (it would do nothing); the MAGPIE still starts with it.
- **Q-U7 Keys.** Recommend U and V for the two slots and B held for
  COURSER (the input word's last bit), all on the keyboard rework's list.
- **Q-U8 THISTLE, TALON and TUSK** move from the weapons menu to this one,
  and BOMBARD takes THISTLE's place in the weapons' dozen. Recommend yes.

---

## 9. Decided by the owner (2026-12-07), and what it changes

### 9.0 The owner's words

The PICK, by the menu's row numbers:

> 1/2/3/4/6/8/10/11/13/16/17/18/22/26/27/28 I think. That is 16, but close
> enough.

> I like some of the other ideas, but don't want to overload on complexity
> (stuns) and too specialized of weapons.

> For the gatling types; it doesn't have to be long bolts, it can be cheap
> 'dots'.

> And the shotgun doesn't need to travel; it can just burst and be done, if
> that makes it much more viable.

> For flak; that should autofire. And should do some small damage to nearby
> ships as well, but only be mountable on larger hulls. Aka, its the defense
> against raiders for the large hulls, and should be on them by default.

> There are a lot of missiles in this list - we may want to pick, or design,
> 2ish more non-missiles to balance. If we can keep each weapon type cheap,
> then having more gives the game much more depth.

On the gatling's dots and the four slots:

> This one makes sense with long beams, but with dots, maybe we can allow 8
> - if the draw cost is most of the cost.

On memory:

> We can rework our memory. I don't think a state block is ungrowable?

| decided | where it lands |
|---|---|
| the sixteen weapons below | 9.1; the menu's `[x]` |
| no stuns, nothing narrowly specialised | BASILISK not taken; no stun in the roster; the rares are CORONA, SCEPTRE, LODESTONE (9.1) |
| the gatling as cheap DOTS | THRESHER (and every gun) is hitscan with TRACER dots, no slot (9.5) |
| the shotgun bursts and is done | FOWLER: an instant cone test at fire, a two-frame burst of dots (9.2) |
| flak AUTOFIRES, does small damage to nearby ships, LARGE hulls only, fitted by default | THISTLE is a UTILITY for the PILGRIM and the ATLAS (9.2, 9.3) |
| two or so more non-missiles, cheap | five candidates, two recommended (9.6) |
| the state block can grow | STATE is re-laid as A0's first step (9.4); no design below is sized to 14 bytes |

### 9.1 The pick, checked against the menu

Every number maps to the weapon the coordinator named; none differs:

| # | weapon | kind | | # | weapon | kind |
|---|---|---|---|---|---|---|
| 1 | FLINT | beam | | 13 | SERPENTINE | bolt |
| 2 | SAKER | bolt | | 16 | STARLING | missile |
| 3 | LURCHER | missile | | 17 | ROOK | missile |
| 4 | VIGIL | beam | | 18 | PALL | missile |
| 6 | LONGSHANKS | beam | | 22 | THISTLE | utility (9.2) |
| 8 | THRESHER | gun | | 26 | CORONA | beam, rare |
| 10 | FOWLER | gun | | 27 | SCEPTRE | beam, rare |
| 11 | WARDEN | gun | | 28 | LODESTONE | missile, rare |

**Not taken** (kept in sections 2 and 8 as offered; nothing depends on
them): SHEAF (5), TITHE (7), MINION (9), CULVERIN (12), BOMBARD (14), WISP
(15), BODKIN (19), QUARREL (20), CALTROP (21), TALON (23), TUSK (24),
BASILISK (25). The recommended dozen first offered was 1-4, 6, 8, 11, 12,
15, 17, 18, 21, 22, 25, 26: the owner kept ten of those, added FOWLER,
SERPENTINE, STARLING, SCEPTRE and LODESTONE, and left CULVERIN, WISP,
CALTROP and BASILISK.

**The rares.** Three were picked: CORONA, SCEPTRE, LODESTONE. The request
asked for "one or two" from mission chains. **Recommended: CORONA and
LODESTONE stay RARE (their chains, 2.6), and SCEPTRE becomes LOOT** - a
rare drop (1 in 32) from tier 5 and up. SCEPTRE is WARDEN's arc turned all
the way round on energy; finding one deep in a run is the ATLAS's reward
for surviving that far, and a third chain for one more arc is a lot of
mission for it (Q-W2).

### 9.2 The owner's cheaper forms

**THRESHER - hitscan with tracer DOTS.** Each shot is a hit test at the
moment of firing (the beam's: one `rlen` and a compare, ~400 model cycles),
with no object in the slots. FRAME draws the stream as **dots**: up to four
2-pixel marks on the line from the gun mount to the crosshair (or to the
target, on a hit), spaced by the shots' ages - worked out in SCREEN space
from the two ends FRAME already projects for a beam, so no further divide.
**Every GUN draws this way**: THRESHER, WARDEN and FOWLER's burst. 9.5
prices it against bolts and against a pool of eight simulated dots.

**FOWLER - an instant burst.** No projectile: on the key, the gun spends a
round and tests the target against a CONE at once - WARDEN's ARC with a
narrower setting (`lead` 2: `|x|, |y| < z >> 1`, about +-26 degrees),
inside range 8 (1 km): a hit is 10 (split -2/+2). FRAME draws five dots in
a spray at the muzzle for two frames (its own marks, gone on the third).
Costs: the ARC test (~60 cycles, the same code as WARDEN's), nothing after;
no new mechanic - FOWLER is a GUN with an arc (`fx` ARC). Numbers: 10 / 24
/ 0 / 8, ammo 40.

**THISTLE - flak, a UTILITY on the LARGE hulls.** It is not fired: it is
AUTO, so it belongs in the utility slot (section 8), not a weapon mount -
which also leaves the large hulls both weapon mounts. On phase 0 (whose
worst tick, 14,220 model, is below phase 1's 16,108), with its cooldown 0
and 6 energy: **(a)** an enemy missile chasing you within 1,000 hu on every
axis takes one draw under 208/256 and dies; **(b)** an enemy ship within
800 hu takes **1** damage (shields, then hull); one burst does both, then
cool 18 ticks: about 2 damage a second to a ship that closes in. **Large
hulls only**: a class bit; proposed **PILGRIM and ATLAS** (the two with a
hold of 16 or more and a mass of 70 t or more), fitted on both by default.
Not the MASTIFF - it is a gunship already (+25%), and flak made it kill in
44 s instead of 73 (9.3) - and not the MAGPIE (a middling fighter). Cost:
~120-350 cycles on a burst tick (the range is already worked out each tick;
four slots scanned; a draw; `damage`), ~100 bytes of FLT. Drawing: nothing
new - the enemy's hit flash exists, and a missile killed is a mark that
goes out.

**No stun, nothing narrowly specialised**: of the mechanics section 1.3
offered, STUN, MARK, DROP, DRAIN, TOW, RAM and the bolt FUSE are no longer
needed by any picked weapon.

### 9.3 The classes re-fitted, and the findings re-checked (host)

WISP (LANTERN's) and CALTROP (KITE's) were not taken. From the picked set
and the utilities:

| class | primary | alt | utilities (8.1) |
|---|---|---|---|
| WREN | FLINT | LURCHER x2 | (1) empty |
| KITE | FLINT + RATE 1 | LURCHER x2 | (1) COURSER |
| CORSAIR | FLINT + RATE 1 + RANGE 1 | LURCHER x3 | (1) empty |
| MASTIFF | SAKER | LURCHER x3 | (1) empty |
| PILGRIM | FLINT | LURCHER x2 | (2) **THISTLE**, empty |
| ATLAS | **WARDEN** | (H) empty: a looted ROOK's mount | (2) **THISTLE**, empty |
| LANTERN | FLINT | LURCHER x2 | (2) FETCH, COURSER |
| MAGPIE | FLINT | LURCHER x2 | (2) GLEANER, empty |

Host, eight seeds, the host bot, wins of 8 and mean length (WARDEN and
THISTLE are hooks between ticks with the rules of 9.2; the rest are stock
derivations):

| ship | v fighter t0 / t4 | v gunship t0 / t4 | v raider t0 / t4 |
|---|---|---|---|
| CORSAIR stock (the yardstick, 5.3) | 8, 77 s / 8, 118 s | 8, 90 s / 8, 140 s | escapes |
| ATLAS today | 0 / 0 | 0 / 0 | 0 (1 and 6 lost) |
| ATLAS WARDEN alone | 8, 36 s / **0** (rounds out) | **0** / 0 | escapes |
| **ATLAS WARDEN + THISTLE (1 dmg, 800 hu)** | **8, 34 s / 8, 144 s** | **7, 89 s** / 0 (rounds out) | 3 wins, 5 escape / escapes |
| ATLAS WARDEN + THISTLE at 2 dmg | 8, 32 s / 8, 66 s | 8, 43 s / 7, 135 s | 4 / 0 |
| ATLAS today + THISTLE at 4 dmg, 1,000 hu | 8, 49 s / 8, 73 s | 8, 53 s / 8, 78 s | escapes |
| PILGRIM today (beam + bolt) | 8, 70 s / 8, 98 s | 8, 42 s / 8, 60 s | escapes |
| PILGRIM FLINT + LURCHER x2 | 8, 97 s / 7, 156 s | 8, 99 s / 8, 148 s | escapes |
| **PILGRIM FLINT + LURCHER x2 + THISTLE (1)** | **8, 67 s / 8, 103 s** | **8, 77 s / 8, 113 s** | escapes |
| PILGRIM ... + THISTLE at 2 | 8, 54 s / 8, 83 s | 8, 62 s / 8, 91 s | escapes |
| MASTIFF stock | 8, 82 s / 7, 133 s | 8, 59 s / 8, 86 s | escapes |
| MASTIFF + THISTLE (1) | 8, 44 s / 8, 70 s | 8, 43 s / 8, 66 s | escapes |
| KITE stock (beam + bolt) | 12, 31 s (5.2) | 12, 37 s | 4 of 12 |
| **KITE FLINT+1 + LURCHER x2** | **8, 63 s / 8, 95 s** | **8, 78 s / 8, 119 s** | escapes |
| LANTERN stock (beam + bolt) | 12, 47 s (5.2) | 12, 50 s | escapes |
| **LANTERN FLINT + LURCHER x2** | **8, 67 s / 8, 102 s** | **8, 94 s / 8, 144 s** | escapes |

What it says:

- **ATLAS needs WARDEN AND THISTLE.** WARDEN alone wins the fighter at tier
  0 and runs out of rounds against anything bigger; with the flak it wins
  the fighter at both tiers and the tier-0 gunship 7 of 8. The tier-4
  gunship still outlasts 200 rounds: the MAGAZINE mod and a station's
  rounds are its answer, as designed.
- **Flak's damage must be SMALL.** At 4 a burst (1,000 hu) it won the ATLAS
  every fight with no gun of its own; at 2 the PILGRIM kills faster than the
  CORSAIR. **1 a burst in 800 hu** keeps the PILGRIM level with the CORSAIR
  (67 / 77 s against 77 / 90) - a cargo runner that can defend itself but
  not hunt. If that is still too much, cool 24 instead of 18 (predicted:
  about 85 s).
- **PILGRIM and LANTERN no longer out-kill the CORSAIR** (97-99 s, 67-94
  s), and **the KITE no longer kills fastest** (63-78 s, level with the
  CORSAIR): their bolts were the cause, and LURCHER x2 is finite.
- **The raider still escapes** every stock fit: the answers are bought -
  LONGSHANKS (8 of 8 at tier 0, 5.3) and PORTCULLIS with the cornered rule
  (8 of 8 at tiers 0 and 4, 8.6).

### 9.4 STATE re-laid (A0's first step) and what the block needs

**The 14 bytes were a gap, not a wall**: the simulation block (370 bytes)
ends where the NAV block happens to start (`RRST_NAV` 384), both inside the
512-byte start state (`RRST_SIMMAX`), in STATE, a 10,240-byte shared
segment. Nothing is shipped, so the layout moves with an `RR_SIMVER` and
`RR_ABI` bump and regenerated recordings.

**What the owner's pick and the utilities need in the simulation block**,
each at the size that is RIGHT:

| what | bytes |
|---|---|
| the block today (`RR_SIMVER` 23) | 370 |
| SPLIT in the four weapon records (two mounts, two ships) | +4 |
| HEAT, both ships (VIGIL is an enemy weapon by tier too) | +2 |
| the player's utilities: `putil`, `utim` x 2 (8.2) | +3 |
| the enemy's ONE active utility (kind and a timer) - affordable now | +2 |
| ARC, PAIR, EMP, TRUE, NOVA, lock and turn, tracer dots | 0 (in the record's free fields and `fx`; tracers live in FLT's scratch) |
| **total for the pick** | **381** |
| (if chosen) a pool of 8 SIMULATED dots at the bolt's own 20-byte record (9.5) | +160 -> 541 |

**The re-layout (proposed):**

| region | today | after |
|---|---|---|
| the simulation block's reservation | 0 .. 383 (384) | 0 .. 767 (**768**: the pick's 381, or 541 with a dot pool, and the rest headroom) |
| the NAV block | 384 .. 511 (`RRNV_MAX` 128) | 768 .. 1,023 (**256**: room to grow) |
| the start state (`RRST_SIMMAX`) | 512 | **1,024** |
| `RRST_SCEN` .. `RRST_RESTART`, the ring (`RRST_REC`) | 512 .. 3,647 | +512 |
| the ring's start state `RRST_RSTART` | 3,648, 512 bytes | +512, 1,024 bytes |
| `RRST_RCK`, `RRST_SYS`, `RRST_NPRIV`, `RRST_RUN`, `RRST_DSTAT` | from 4,160 | **+1,024** |
| the RUN block v3's end | 7,264 | 8,288 |
| `RRST_PRIV` (FLT's scratch) | 9,216 | **11,264** |
| STATE | 10,240 | **12,288** |

STATE could stay 10KB (the RUN block would end 928 bytes under FLT's
scratch), but missions and factions are coming to the RUN block (SHIPS-PLAN
9): **recommended 12KB**, +2KB of the launch claim (274.5KB free at the door,
SPEC 2.2). The **40KB watch** on any one segment (SPEC 2) is nowhere near:
STATE is the largest shared segment and would be 12KB.

**What scales with the block's size:**

- **The checkpoint**, every 256 ticks (12.3): FLT copies the two blocks and
  works the CRC out 16 bytes a tick. **Copy the USED bytes** (`FSIM_SIZE`
  and NAV's used size), not the reservation: 381 + 128 = 509 bytes, as
  today; 669 with a dot pool - about 255 or 335 words of `rep movsw`, ~6k
  or ~8k cycles once in 256 ticks (predicted at ~25 cycles a word; it is
  already the tick that holds the natural fight's worst, 23.5k, 12.5.3).
  The CRC's cost a tick does not change; it runs 32 or 42 ticks instead of
  31, inside the 256.
- **A recording**: the start state's length (the head's +12) becomes 1,024,
  so every `.RRC` grows 512 bytes; all are regenerated. A ring segment's
  start copies 1KB once.
- **SHL's `sh_sbuf`** (F9's start-state buffer, `RRST_SIMMAX`): +512 bytes
  of bss.
- **The save** does not move: a slot holds the RUN block's saved part
  (19.7), not the simulation block.
- **Every module and tool** reads `RRST_*` from `rrabi.inc` and
  `tools/rrsim.py`'s emit; the guard at `rrabi.inc`'s
  `RRST_NAV + RRNV_MAX > RRST_SIMMAX` stays, with the new values.

### 9.5 The gatling's dots: four slots, a pool of eight, or tracers

**What one bolt in flight costs today** (model cycles, `rrsim.py ops`,
SPEC 12.5; the guest about 1.3 times the model, 12.5.3):

| | model | guest (predicted) |
|---|---|---|
| (a) the tick, flying straight: four live bolts add 1,504 to a no-input tick (6,202 -> 7,706) | ~375 a bolt a tick: the move (every other tick, two ticks' worth: three 24-bit adds, the life) ~150, the hit test's first reject (one axis past 128 hu) ~100, the loop and its flags ~125; the four-sample test near the target ~600 when it runs | ~480 |
| (a) the tick, the player turning | +~575 a bolt a turning tick: position and velocity turned (12.5.3: putting the slots in the world frame would have saved 2,300 a turning tick for four) | ~1,220 in all |
| (b) the frame: a bolt's LINE | two points projected by FRAME (two divides each, ~600) and one line piece in R3D (a piece's box ~550, ~55-70 cycles a pixel, SPEC 6.5 (f); a bolt's line is ~10-40 pixels) | ~1.7-3.5k |
| (b) the frame: a 2-pixel DOT | one point projected (~300) and a mark piece (~550 + 2 pixels ~130) | ~1k |
| (c) state | `BOLT` is 20 bytes (position 3 x 24-bit, velocity 3 x 16, life, flags, damage, the missile's steer word) | four slots: 80 |
| (d) replay | a slot is in the block: in the checkpoint CRC and the start state; no event | - |

**So the draw is NOT most of the cost.** A simulated dot's tick is about
half its cost flying straight and about three quarters of it while the
player turns, which a gatling's user is doing.

**The three options, memory no longer deciding** (THRESHER firing every 4
ticks, at 2.4 ticks a displayed frame):

| | four slots (today) | a pool of 8 simulated dots | hitscan with tracer dots |
|---|---|---|---|
| what it is | THRESHER as bolts in the four slots | eight more objects, each a bolt drawn as a dot (the bolt's own 20-byte record, so ONE path moves, turns and tests both; a cut-down record saves bytes, not cycles) | each shot a hit test at fire; 4 dots drawn along the aim, cosmetic |
| the tick a frame (guest, predicted) | - | 8 live: ~9k flying straight, ~23k turning | ~250 (one `rlen` a shot) |
| the worst tick | - | **+~10k** (model 16.1k -> ~26k, guest ~30k+) | unchanged (a beam's test is already in it) |
| the draw a frame | - | ~8k (8 dots), and R3D's 4 mark slots raised to 12 (~0.5-0.8KB of bss in each of four builds) | ~4k (4 dots, screen-space, inside today's 4 marks: a missile or flare takes precedence) or ~7k for 8 with the mark slots raised |
| total a frame | - | **~17-31k: 5-10% of the 318k budget**, in fight scenes already 228-380k over at their worst tenth (17.9.5) | **~4-7k: 1-2%** |
| block bytes | 0 | +160 | 0 (16 bytes of FLT's scratch: the shots' ages a mount) |
| replay | - | in the CRC and the start state | nothing recorded: the dots come from the fire events FRAME already reads |
| the feel | a gatling cannot be bolts: four slots and a bolt's ~100-tick life allow one shot every 25 ticks, and it starves missiles and flares | true travel time, lead to judge, a stream that bends behind you as you turn | instant hits; a stream fixed to your nose that converges on the aim, dots ageing outward; no lead |

**Recommended: hitscan with tracer dots** - the gatling's look (a stream of
dots, ageing) at a sixth of the pool's cost or less, the four slots kept for
SAKER, SERPENTINE, the missiles and the flares. If instant hits feel wrong
in flight, a cheap middle: **delayed hits** - the hit test at fire, its
damage applied `range / speed` ticks later from a 4-entry queue (12 bytes
of block, ~40 cycles a tick), so the target is hit when the dots arrive;
still no lead and no objects (Q-W4).

### 9.6 Two more non-missiles (the owner: "2ish")

Five of the sixteen are missiles (LURCHER, STARLING, ROOK, PALL,
LODESTONE). Five cheap non-missile candidates, none a stun or a narrow
specialist; each uses only what the pick already pays for (rounds, the
burst, the arc, heat) or the data the record has:

| take | candidate | kind | feel | numbers (proposed) | engine |
|---|---|---|---|---|---|
| [ ] | **CULVERIN** (12, not taken: promoted) | bolt, rounds | one big, slow-cycling, armour-opening slug | 60 / 90 / 6 / 40, speed 60, 20 rounds, pierce 96, split -2/+3; H | data + split (paid) |
| [ ] | **MINION** (9, not taken: promoted) | gun, rounds | a light, cheap, plate-chewing gun for small hulls | 4 / 12 / 0 / 24, area 14, 120 rounds, pierce 64, split -2/+3; L | data; tracer dots |
| [x] | **CRESSET** (new) - *brazier beam* | beam, heat | a close-range hose that has to break off to cool: a brawler's beam | 3 / 6 / 4 / 8 (1 km), area 40, heat +12 a shot, split +2/0; M: 18 DPS firing, ~9 held | data + heat (VIGIL's) |
| [ ] | **CARRONADE** (new) - *flank gun* | gun, burst | FOWLER's burst fired to either SIDE: a broadside as you pass, for hulls that cannot turn to aim | 14 / 36 / 0 / 10, 30 rounds, the arc FLANKS (`|x| > z`), split -2/+2; H | data + an arc value (WARDEN's ARC, FOWLER's burst) |
| [x] | **ARBALEST** (new) - *draw-and-loose lance* | beam | hold to draw (up to 2 s), release to loose: a timed, aimed hit with no lock | 6 + draw / 3 (at most 30), 1 energy a drawing tick, range 32; M | heat's byte as the draw, and a release edge (~40 B) |

Shop lines: CRESSET `AN IRON BASKET OF FIRE ON A POLE.` / `HOLD IT CLOSE.
LET IT REST.`; CARRONADE `A SHORT GUN ON EACH FLANK.` / `PASS THEM CLOSE
AND LET IT SPEAK.`; ARBALEST `DRAW, AIM, LOOSE. THE LONGER THE` / `DRAW,
THE HARDER THE BLOW.`

*(The owner took ARBALEST and CRESSET instead - section 10.1; the marks
above are theirs. The recommendation is kept as it was made.)*
**Recommended: CULVERIN and CARRONADE.** CULVERIN fills the one role the
pick left thin - BEATING ARMOUR without a missile (only ROOK and THRESHER's
pierce 32 do it) - and CARRONADE gives the large hulls a second gun that
does not need the nose, at no engine cost beyond an arc value.

**The roster by kind** (the pick, then with the two recommended):

| kind | the pick | + CULVERIN, CARRONADE |
|---|---|---|
| beams | FLINT, VIGIL, LONGSHANKS; rare CORONA, SCEPTRE (loot, 9.1) | the same |
| guns (hitscan, rounds, dots) | THRESHER, FOWLER, WARDEN | + CARRONADE |
| bolts (slots) | SAKER, SERPENTINE | + CULVERIN |
| missiles | LURCHER, STARLING, ROOK, PALL; rare LODESTONE | the same |
| utility | THISTLE (large hulls) | the same |
| **non-missile weapons : missiles** | **10 : 5** | **12 : 5** |

**By role** (the balance rows of the menu's top):

| role | the pick | gap |
|---|---|---|
| strips shields | VIGIL, SERPENTINE, PALL | - |
| beats armour | ROOK, THRESHER (pierce 32) | thin without a missile: **CULVERIN** |
| ammunition | THRESHER, FOWLER, WARDEN | - |
| answers missiles | THISTLE (large hulls), FETCH and flares (utilities), CORONA | - |
| the ATLAS | WARDEN + THISTLE (9.3), SCEPTRE, CORONA | **CARRONADE** adds a second gun |
| running ships | COURSER, FETCH (utilities) | - |
| catches the raider | LONGSHANKS; PORTCULLIS (utility) | - |
| rares | CORONA, LODESTONE (chains); SCEPTRE (loot) | - |

### 9.7 What the pick costs in the engine

| weapon | form | mechanic | tick (model, predicted) | drawn as |
|---|---|---|---|---|
| FLINT, LONGSHANKS | beam | data | ~400 a shot | two lines (today's) |
| VIGIL | beam | HEAT | +~25 a tick a side | ONE line while held (1.4) |
| SAKER | bolt | data | a slot (~375 a tick, +~575 turning) | a line |
| SERPENTINE | bolt | data + SPLIT | a slot | a line |
| THRESHER | gun | data (+ SPLIT), tracer | ~400 a shot | 4 dots |
| WARDEN | gun | ARC (hemisphere) | ~60 a shot | 4 dots |
| FOWLER | gun | ARC (cone), burst | ~60 a shot | 5 dots, 2 frames |
| LURCHER | missile | data | a slot and the steer (today's) | a mark |
| STARLING | missile | PAIR, lock/turn | two slots | two marks |
| ROOK | missile | lock/turn, SPLIT | a slot | a mark |
| PALL | missile | EMP, SPLIT | +~40 a hit | a mark |
| LODESTONE | missile | TRUE (no decoy draw); a round regained each jump (SCR) | -~120 (a draw skipped) | a mark |
| CORONA | beam | NOVA | +~80 a shot | the death burst's lines, 4 frames |
| SCEPTRE | beam | ARC (all round) | ~60 a shot | two lines |
| THISTLE | utility, AUTO | flak (9.2) | ~120-350 a burst, phase 0 | nothing new (the hit flash) |

**FLT**: SPLIT ~60 bytes, HEAT ~50, ARC with its three settings ~60, PAIR
~30, EMP ~30, TRUE ~10, NOVA ~60, lock and turn ~30, the slot's mount bit
~20, THISTLE ~100: **about 0.45KB**; FRAME's tracer and burst dots ~80;
the AI's half (6.4) ~0.1KB. **The worst tick**: unchanged but for a SPLIT
hit landing on it (+~400) and a THISTLE burst on phase 0 (+~350, under
phase 1's worst). **The worst frame**: VIGIL held draws one line where a
FLINT drew two every few frames; the guns' dots ~4k a frame while firing.

### 9.8 The waves, revised

| wave | delivers |
|---|---|
| **A0** | **first, the STATE re-layout (9.4)**: `RRST_SIMMAX` 1,024, the NAV block moved, STATE 12KB, `RRST_PRIV` 11,264, recordings regenerated, `RR_SIMVER` 24 and `RR_ABI` bumped; then the contract for the pick and the utilities (SPEC 12.7, 19), `rrsim.py`, `rrship.py` |
| **A1** | data weapons, SPLIT, the slot's mount bit: FLINT (the class beams as FLINT + stock mods), SAKER, LURCHER, LONGSHANKS, SERPENTINE (+ CULVERIN if taken) |
| **A2** | the guns and the arc: THRESHER, WARDEN, FOWLER's burst (+ CARRONADE), SCEPTRE's all-round arc; FRAME's tracer and burst dots; per-missile lock and turn (ROOK, STARLING); the ATLAS re-swept with WARDEN in `rrsim` |
| **A3** | HEAT (VIGIL), PAIR (STARLING), EMP (PALL), TRUE (LODESTONE), NOVA (CORONA); the class fits of 9.3 |
| **A3u** | the utilities' tick and key rules (8.7), THISTLE's flak with the large-hull bit |
| **A4** | the PARTS screen live: weapons, mods, utilities; `rrderive.inc`; ship record v4 |
| **A5** | enemies by tier (one active utility each, now affordable), drops; SCEPTRE as a tier-5 drop |
| **A6** | the two chains' rewards, CORONA and LODESTONE, given by a debug key until Phase 5's missions |

**Before shops**: A0 to A4.

### 9.9 Open questions, after the pick

*Answered by the owner on 2026-12-07: section 10. What remains open is
12.8's list (in [REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md) with
every other).*

Answered and closed: section 7's Q1 (which weapons), Q2 (the rares), Q6
(the ATLAS's arc: the front hemisphere, with THISTLE - 9.3). Still open
from section 7: Q3 (MASTIFF's bonus), Q4 (rounds at stations only), Q5
(mods swappable), Q7 (names on a scan - now sixteen names, about 130 bytes,
plus the utilities' NOTE lines: recommend the scan's text move to a topic),
Q8 (the rest of the cut-off list). Section 8.8's utility questions stand.
New:

- **Q-W1 Two more non-missiles.** Recommend CULVERIN and CARRONADE (9.6).
- **Q-W2 Three rares.** Recommend CORONA and LODESTONE from chains,
  SCEPTRE a rare tier-5 drop.
- **Q-W3 Which hulls are LARGE** (THISTLE's mount)? Recommend PILGRIM and
  ATLAS, not the MASTIFF (flak made it far stronger, 9.3) nor the MAGPIE.
- **Q-W4 The gatling's dots.** Recommend hitscan with 4 tracer dots; 8 if
  R3D's mark slots are raised (~0.5-0.8KB of bss a build); delayed hits if
  instant ones feel wrong. Not a pool of simulated dots: 5-10% of a frame
  in the scenes already over budget.
- **Q-W5 Flak's numbers.** Recommend 1 damage a burst inside 800 hu, cool
  18, 6 energy; cool 24 if the PILGRIM still fights too well in the owner's
  hands.
- **Q-W6 STATE at 12KB.** Recommend 12KB (room for missions and factions in
  the RUN block); 10KB would do for this phase alone.

---

## 10. Decided by the owner (2026-12-07, the second round)

The owner's answers to 9.9 and 8.8, in their words, numbered as they were
put, each beside what it changed. Host figures in this section were run for
it with `rrsim`/`rrship` from scratch scripts (the host bot; hooks between
ticks for the mechanics `rrsim` has not got), changing no file.

| # | the owner | what it moved |
|---|---|---|
| 1 | "Arbalest, cresset sound good, we'll need to balance them like everything else." | ARBALEST and CRESSET join: **eighteen weapons** (10.1); CULVERIN and CARRONADE stay not taken |
| 2 | "Sounds good for a start, we can balance as needed" | CORONA and LODESTONE by mission chain; SCEPTRE a rare late-galaxy drop (tier 5+, 1 in 32) |
| 3 | "Ok, for a start" | THISTLE mounts on the PILGRIM and the ATLAS only, fitted by default |
| 4 | "Instant hit is fine, and makes aiming much less of a pain" | every gun is hitscan with tracer dots; four dots unless a look pass says otherwise (9.5) |
| 5 | (not picked yet: the owner asked for the document to read the utility menu) | section 8's eight `[x]` stay RECOMMENDATIONS |
| 6 | "Have them pick - turn and fight, or 'outrange the jammer'. An atlas shouldn't be able to force a raider to turn and fight if it doesn't want to. But an atlas with a long range beam or missile might kill it anyway, in the extra time it takes to outrange." | PORTCULLIS has a REACH; a jammed runner CHOOSES (10.2); the cornered rule of 8.3 is replaced |
| 7 | "Missiles need ammo counts reworked, right now we are balancing against skirmishes - and we're going to need to balance player ships against 'playing a system'. Not making them jump back to a station every single fight, but once every ~4ish fights." | every ammunition count sized for about FOUR fights: a per-fight RACK and a RESERVE (10.3); MASTIFF's missiles and bonus inside it |
| 8 | "No hold space for fuel (subspace fuel by distance or jump fuel by lane jumps). Though we can have tank caps. We'll need to balance these once we get to gameplay balance, this is just for getting them implemented at all." | consumables take no hold cells; **FUEL** is a planned resource in a TANK (10.4) |
| 9 | "For now, ok; we're going to need to rework the key bindings soon, alltogether." | U and V for the utility slots, B held for COURSER, for now; the whole key map is due a rework |

### 10.1 The roster: eighteen weapons

| kind | weapons |
|---|---|
| beams (hitscan, energy) | FLINT, VIGIL (holds, heats), LONGSHANKS (long reach), **CRESSET** (short, wide, heats), **ARBALEST** (draw and loose); rare: CORONA (chain), SCEPTRE (late drop) |
| guns (hitscan, rounds, tracer dots) | THRESHER, FOWLER (burst), WARDEN (arc) |
| bolts (the four slots) | SAKER, SERPENTINE |
| missiles | LURCHER, STARLING, ROOK, PALL; rare: LODESTONE (chain) |
| utility (large hulls) | THISTLE |

**Non-missile weapons : missiles = 12 : 5.** CRESSET and ARBALEST reuse
VIGIL's HEAT byte (CRESSET's heat; ARBALEST's DRAW counts in the same
byte), so their engine cost is a heat byte a MOUNT rather than a ship (+2
more block bytes, 10.6's table) and, for ARBALEST, a RELEASE edge (~40
bytes of FLT: the shot is fired on the tick the key's bit goes from 1 to 0
with a draw in the byte).

**BEATING ARMOUR without CULVERIN.** The role is held by:

- **ROOK** (pierce 128, hull x1.5) - a missile;
- **THRESHER** (pierce 32) - weak, but on rounds;
- **ARBALEST's full draw - proposed**: the shot's PIERCE grows with the
  draw, `pierce = draw x 2` up to 128 at a full 64-tick draw (1.8 s), and
  its damage `6 + draw / 3` (at most 27): a fully drawn bolt from the
  string ignores half of a tier-7 gunship's 22% armour and more. A quick
  tap is a weak, plain shot. That gives the role a non-missile, energy
  weapon that rewards holding your aim, at no engine cost beyond the draw;
- **the PIERCING mod** (4.1: +32 a grade) on any weapon - so a late-run
  THRESHER or SAKER with PIERCING 3 (96) is CULVERIN's equal on armour.

**The role table, re-checked:**

| role | weapons (and utilities) |
|---|---|
| strips shields | VIGIL, CRESSET (+2 vs shields), SERPENTINE, PALL |
| beats armour | ROOK, ARBALEST at full draw, THRESHER; the PIERCING mod |
| ammunition | THRESHER, FOWLER, WARDEN |
| answers missiles | THISTLE (large hulls), FETCH and flares (utilities), CORONA |
| the ATLAS | WARDEN + THISTLE (9.3); SCEPTRE (late drop), CORONA (chain) |
| running ships | COURSER, FETCH (utilities) |
| catches the raider | LONGSHANKS; PORTCULLIS for the KITE and LANTERN, or as time for a long gun (10.2) |
| close brawling | CRESSET, FOWLER |

### 10.2 The jammer: the runner chooses

**PORTCULLIS has a REACH**: `JAM_R` 6,000 hu (3 km, proposed). While it is
ON, an enemy INSIDE the reach cannot spool its escape: its FLEE countdown
(`jump_t` decisions, ~8 s) PAUSES while it is inside and resumes outside -
it does not restart (paused, not reset: one byte of state is not needed,
the countdown is the AI's own timer left unchanged).

**The runner's choice**, made when it enters FLEE while jammed and again at
each decision (a pure function, so no byte): it **OUTRANGES** - runs for the
edge of the reach - when its top speed is more than 9/8 of yours (it can
open the range); otherwise it **TURNS AND FIGHTS** (back to APPROACH, its
flee ignored while you hold it). Its hull and profile shape it: a profile
that never flees (the fighter and gunship rows) never chooses; one that does
(the raider) chooses by speed. A later profile byte (`nerve`) can bias it;
not proposed now. Against the raider (3,600), that is:

| class | top speed | the raider |
|---|---|---|
| KITE | 4,200 | cannot outrun you: TURNS |
| LANTERN | 3,800 | TURNS |
| CORSAIR | 3,100 | outranges |
| MAGPIE | 2,900 | outranges |
| WREN | 2,700 | outranges |
| PILGRIM | 2,600 | outranges |
| MASTIFF | 2,000 | outranges |
| ATLAS | 1,800 | outranges |

So **an ATLAS cannot force a raider to fight** (the owner): it buys the
time the raider needs to open 3 km at its speed advantage - in which a long
weapon may finish it.

**The player's own drive is jammed** while it is on (8.3's (c), kept: no
conflict). **What the player sees**: a NOTE when the runner chooses -
`THEY TURN TO FIGHT` or `THEY RUN FOR THE EDGE`; the JAM lamp (8.2's
`RRSX_UTIL`) lit while the target is inside the reach and FLASHING once it
is outside (its spool running again); the range readout the cockpit
already shows, read against the reach the shop line states (`REACH 3 KM`).
Cost: the reach test is one compare against the range the tick already
works out, on phase 2; the choice one compare of two speeds.

**Host** (8 seeds, the raider at tiers 0, 2 and 4: wins / escapes, mean
length; the jammer a hook pausing the countdown inside 6,000 hu, the
turning classes by the raider's flee switched off; the stock fits of 9.3,
WARDEN and THISTLE as 9.3's hooks):

| ship | no jammer | PORTCULLIS |
|---|---|---|
| KITE (FLINT+1, LURCHER x2) | 0 / 8 at every tier, 52-73 s | **8 wins** at every tier (57, 71, 86 s): it TURNS |
| LANTERN (FLINT, LURCHER x2) | 0 / 8, 56-79 s | **8 wins** at every tier (62-92 s): it TURNS |
| CORSAIR (FLINT, LURCHER x3) | 0 / 8, 48-69 s | 0 / 8, but at 102-123 s: **+50 s** before it gets away |
| WREN | 0 / 8, 65-95 s | 0 / 8, 98-128 s: +33 s |
| PILGRIM (+ THISTLE) | 0 / 8, 56-78 s | 0 / 8, 86-107 s: +30 s |
| MAGPIE | 0 / 8, 59-84 s | 0 / 8, 100-125 s: +41 s |
| MASTIFF | 0-1 / 4-7, 100-135 s | 0-1 / 4-7, 120-147 s: +20 s |
| ATLAS (WARDEN + THISTLE) | 3 wins at t0, 0 at t2/t4; 30-41 s | the same wins, 42-60 s: +12-19 s |
| **CORSAIR with LONGSHANKS** | t0 8 wins, t4 0 (5.3) | **8 wins at every tier** (39, 54, 64 s) |
| **PILGRIM with LONGSHANKS** (+ THISTLE) | - | **8 wins at every tier** (43-63 s) |
| ATLAS with LONGSHANKS | - | 1 win at t0, none later: it cannot hold the lance on a runner |
| MASTIFF with LONGSHANKS | - | none: the same |

What it says: **only the two fast hulls can HOLD a raider**; every other
class gains 12-50 s, and a long gun that can be aimed - LONGSHANKS on a
CORSAIR or a PILGRIM - turns that time into a kill at every tier. The ATLAS
and the MASTIFF turn too slowly to keep a lance on a fleeing ship: their
answer to a runner is a missile (a ROOK or LURCHER at its 4 km seeker
range, launched while it is still inside the reach) or letting it go - the
owner's "might kill it anyway".

### 10.3 Ammunition for four fights

**The measurement.** Fights were balanced against one Skirmish (12.7's
counts: 2-4 missiles a fight). With unlimited rounds the host bot spends
**9-12 missiles a won fight** (tiers 0-2, 54 wins a class, p90 12-14) -
it fires whenever it locks - and a magazine of 8-12 with no per-fight limit
ran dry after **1.0-1.8 fights** (twelve runs of six fights a class). So a
bare bigger magazine does not give "a station every ~4 fights"; it gives
missile fights. Flares: 0.3-1.0 a won fight (p90 1-2; the ATLAS 2.6, p90
3). THRESHER: 128 rounds a won fight (p90 226). WARDEN: 241 (p90 315).

**The proposal: a RACK and a RESERVE.** Each ammunition weapon has a RACK -
the rounds ready in a fight, **today's per-fight counts, unchanged**, so
every fight is balanced as it is now and a Skirmish is exactly today's -
and a RESERVE carried in the ship that **refills the rack when the
encounter ends** (no enemy present and out of contact: SCR moves rounds
from the reserve to the rack; recorded as `EVT_RELOAD`, 3 bytes: the two
mounts' racks and the flares, applied at the end of a tick as `EVT_ROUTE`).
The reserve is **three racks**, so the ship fights **four times** between
stations. Flares have no reserve: their count is sized for four fights by
itself (they are rarely spent).

| weapon | rack (a fight) | reserve | a full load: fights | host basis |
|---|---|---|---|---|
| LURCHER | the class's: WREN 2, KITE 2, CORSAIR 3, **MASTIFF 3** (was 4), PILGRIM 2, LANTERN 2, MAGPIE 2 | 3 racks (6, 9, 9 ...) | 4 | today's per-fight balance |
| STARLING | 4 salvos | 8 | 3 | (as LURCHER, heavier) |
| ROOK | 2 | 4 | 3 | heavy: 2 t a torpedo |
| PALL | 2 | 6 | 4 | |
| LODESTONE | 3 | none: a round regained each jump | - | its rare rule |
| THRESHER | 240 (a belt) | 720 (3 belts) | 4 at the mean, about 3 at p90 | 128 a won fight, p90 226 |
| WARDEN | 240 | 960 | 5 at the mean, 4 at p90 | 241, p90 315 |
| FOWLER | 40 | 120 | 4 (predicted: ~30 shells a fight) | not run |

| class | flares (no reserve) | was | basis |
|---|---|---|---|
| WREN | 4 | 2 | 0.4 a won fight, p90 2 |
| KITE | 6 | 6 | 0.6, p90 2 |
| CORSAIR | 4 | 3 | 0.3, p90 1 |
| MASTIFF | 5 | 4 | 1.0, p90 2 |
| PILGRIM | 5 | 4 | 0.4, p90 2 |
| ATLAS | 12 | 8 | 2.6, p90 3 |
| LANTERN | 8 | 8 | 0.4, p90 1 |
| MAGPIE | 4 | 3 | 0.4, p90 1 |

**What else holds four fights.** Over twelve runs of six fights a class
(tiers 0-2, the hull carried from fight to fight, shields full at each),
the hull fell under a quarter after **5.8-7.0 fights** - so hull, repaired
at a station (19.5), is a five-to-seven-fight limit, and the rounds are the
four-fight one, as the owner asked. The WREN is the exception: it was
destroyed in 6 of 12 six-fight runs - it should visit a station more often,
which is its design.

*(Superseded by 12.7: only CARGO in the hold weighs anything; a reserve
weighs nothing.)* **Mass.** A reserve has mass (proposed, counted as CARGO - Q-U4): a missile
0.5 t, a torpedo 2 t, a belt of 240 rounds 1 t, a FOWLER box of 40 0.5 t. A
CORSAIR's 9 LURCHERs are 4.5 t: `4.5 >> 2` against a 45 t hull, ~2% of its
speed; an ATLAS's 4 WARDEN belts, 4 t of its 120. Small by design: the
owner's "no hold space" for consumables (10.4) holds for rounds too - the
reserve is the weapon's own count, not hold cells.

**The MAGAZINE mod** (4.1) now raises the RESERVE: +1 rack a grade (four,
five or six racks), never the rack - so a fight's balance never moves with
it; it only lengthens the trip.

**MASTIFF, inside the rework**: its rack 4 -> 3 LURCHERs (the reserve 9),
and its bonus 64 -> 48 (+19%) stays a PROPOSAL for the balance pass, now
measured against a four-fight trip rather than one Skirmish (Q-W7).

**Bytes.** The rack is today's `pammo` (the block) - unchanged. The reserve
is run state: the ship record gains `rsv` (dw x 2: the two mounts'
reserves; a belt reserve passes 255) - 4 bytes, so the record grows 32 ->
36 (the slot has 186 reserved bytes; the RUN block's saved part +4). The
event: `EVT_RELOAD` (11). SCR: ~60 bytes.

### 10.4 FUEL: a contract to be (implement now, balance later)

*(Superseded by 12.2: the owner's design - TWO fuels in two tanks, a run
that can end STRANDED, and a rolled outcome when subspace fuel runs out.
This subsection is kept as it was proposed.)*

The owner: consumables take no hold cells, and there will be **fuel** -
*"subspace fuel by distance or jump fuel by lane jumps ... tank caps"*. This
gives the galaxy map its ROUTING CONSTRAINT, which the overall plan left as
an open design question (REGULUS-PLAN 9: the run's map as a plan). Proposed,
for implementing; every number is for the balance pass:

| field | where | proposed |
|---|---|---|
| **`tank`**, the class's capacity (units) | the CLASS table and the STAT block (db, appended: derived, so a part or utility can raise it) | WREN 60, KITE 40, CORSAIR 50, MASTIFF 60, PILGRIM 80, ATLAS 120, LANTERN 70, MAGPIE 70 |
| **`fuel`**, what is in it | the NAV block (dw: NAV's tick spends it, so it is simulation state, in the CRC and the recordings) and the ship record (dw: carried between saves, as hull is) | full at NEW RUN |
| a SUBSPACE jump's cost (in-system, by distance) | NAV's `jump_step`, charged when the spool completes | `(distance_su >> 11) + 1` units: a jump across a system (~32,000 su) about 16, a short hop 1-3 |
| a LANE's cost | NAV, charged at the lane's entry (18.20) | `LANE_FUEL` 8 units a lane |
| EMPTY | NAV's spool and the lane's entry | **a plain refusal**: `NO FUEL` (as `DRIVE JAMMED` refuses), the spool does not start |
| buying | the station's **REARM / REFUEL** entry (STN, beside REPAIR) | credits a unit (3 CR, proposed); rounds into the reserves there too |
| a larger tank | a PART or UTILITY: **HOGSHEAD** (a great cask), PASSIVE, `tank x 3/2`, M, 4 t, 500 CR - a candidate for section 8's menu | derive |

So a ship of 60 units crosses about three systems (a lane and two or three
hops each) between stations; the ATLAS's 120 lets it run long hauls; the
KITE's 40 keeps the fastest hull close to the stations.

**The one risk**: a ship stranded EMPTY in a system with no station soft-
locks the run. Recommended: a jump TO A STATION in the same system is always
allowed when empty (a refusal everywhere else) - the owner's plain refusal
with one exit (Q-F1). **Where the map shows range**: later, with the map's
wave: the lanes within the tank's reach marked on the galaxy map, the
subspace overlay's targets greyed past it (17.6's selection, a refusal with
the reason, SPEC.md 47's rule: grey a fact).

**Which wave**: **F1**, after A0 (it needs the NAV block's new room: +2
bytes `fuel`) and beside A4 (STN's REARM/REFUEL entry, the ship record v4's
`fuel`, the derivation's `tank`); it touches NAV's jump and lane, `rrnav.py`
(the costs, the refusal, the selfcheck's stranded case), SCR's NOTE, and
the RUN block. Before shops, with A0-A4. The map's range display waits for
the galaxy map's later wave.

### 10.5 Keys

U and V for the two utility slots and B held for COURSER (the input word's
last bit, 12.1) stand **for now**; the owner: the key bindings are to be
reworked "altogether" soon, and every key this plan adds - U, V, B, and
ARBALEST's release edge on the weapon key it already has - goes on that
rework's list (19.12's).

### 10.6 Costs and the waves, updated

**The simulation block** (9.4's table, revised): 370 + SPLIT 4 + HEAT a
mount, both ships, 4 (VIGIL, CRESSET, ARBALEST on either mount) + the
player's utilities 3 + an enemy's one active utility 2 = **383**, in the
re-laid 768-byte reservation; the NAV block +2 (`fuel`); the STAT block +1
(`tank`); the ship record 32 -> 36 (`rsv`) plus `fuel` 2 = **38**. FLT, on
9.7's ~0.45KB: + ARBALEST's release and pierce-by-draw ~60 bytes, + the
jammer's reach and choice ~40, + `EVT_RELOAD` ~30. NAV + fuel ~150 bytes.
SCR + the reload ~60, + fuel's NOTE ~20. STN + REARM/REFUEL ~300.

| wave | delivers (changes from 9.8 in bold) |
|---|---|
| A0 | the STATE re-layout first; the contract for **eighteen** weapons, the utilities, **the rack and reserve, `EVT_RELOAD`, fuel's fields**; `rrsim.py`, `rrship.py`, **`rrnav.py`'s costs** |
| A1 | data weapons, SPLIT, the mount bit: FLINT, SAKER, LURCHER, LONGSHANKS, SERPENTINE |
| A2 | the guns (hitscan, **four** tracer dots), WARDEN's and SCEPTRE's arcs, FOWLER's burst; lock and turn (ROOK, STARLING) |
| A3 | HEAT on both mounts (VIGIL, **CRESSET**), **ARBALEST's draw and release**, PAIR, EMP, TRUE, NOVA; the class fits; **the racks and flares of 10.3** |
| A3u | the utilities' tick and key rules; THISTLE on the PILGRIM and ATLAS; **PORTCULLIS's reach and the runner's choice** |
| A4 | the PARTS screen live; mods; utilities; **REARM (rounds into the reserves)**; ship record v4 (**38 bytes**) |
| **F1** | **FUEL: the tank, NAV's costs and refusal, REFUEL, the stranded exit** |
| A5 | enemies by tier; drops (SCEPTRE at tier 5+) |
| A6 | the chains' rewards, CORONA and LODESTONE |

**Before shops**: A0 to A4 and F1.

**Still open** after this round:

- **Q-U1 Which utilities** (section 8's menu; the owner is reading it).
- **Q-W7 MASTIFF's bonus** 64 -> 48 (+19%), for the balance pass against a
  four-fight trip.
- **Q-U4 Mass**: a part's, a utility's and a reserve's mass counted as
  CARGO rather than hull; and the load's floor `F_MIN`.
- **Q-U5 A third utility slot** as a META unlock.
- **Q-U6 GLEANER** not sold until salvage exists.
- **Q5 Mods** swappable, free, at a station.
- **Q7 Weapon names on a scan**: eighteen names; recommend the scan's text
  move to a topic.
- **Q8 The rest of the first, cut-off list** of weapon ideas.
- **Q-F1 Fuel when empty**: a plain refusal everywhere but a jump to a
  station in the same system.
- **Q-F2 Fuel's two forms**: recommend ONE tank that both spend (subspace
  jumps by distance, lanes by a fixed amount), not two tanks.
- **Q-W8 ARBALEST's pierce by draw** (`draw x 2`, to 128) as the role's
  non-missile armour answer.
- **Q-W9 The jammer's reach** (3 km) and the runner's 9/8 speed rule.

---

## 11. Decided by the owner (2026-12-07): the utilities

The owner's pick, by section 8's row numbers, in their words:

> Utilities: 1 (2/3 will be shield upgrade options, so a utility would be a
> boost on top of that; possible, but not for now),
> 4/6/7/8/9/10/12/13/14/16/18/19 (or this can be a weapon slot, it is dmg),
> 21 (Also could be a weapon instead, and no damage to you if you have
> shields up still), 22 (will also be something you can upgrade a limited
> amount at a station on any weapon that needs it, but this can stack), no
> 23 - we should be able to scan at 8km anyway, because that is the time you
> have to choose how to engage before they get close - but we can have a
> 'galaxy scan +1' instead that stacks with the ship's special ability, 24

### 11.1 The pick, checked against the menu

Every number maps to the row the coordinator named; none differs:

| row | utility | | row | utility |
|---|---|---|---|---|
| U1 | MANTLE | | U14 | COURSER |
| U4 | PORTCULLIS | | U16 | FETCH |
| U6 | GLEANER | | U18 | QUIVER |
| U7 | PANNIER | | U19 | THISTLE |
| U8 | PRIESTHOLE | | U21 | TUSK |
| U9 | WARHORN | | U22 | SQUIRE |
| U10 | HUSH | | U24 | REPRIEVE |
| U12 | HAUBERK | | | |
| U13 | GOVERNOR | | | |

**Not taken** (kept in section 8 as offered; nothing depends on them):
SNARE (U5), TINKER (U11), SPUR (U15), CENSER (U17), TALON (U20). TINKER was
one of the eight first recommended: it is in no class's fit, and the
hull-repair reasoning is the station's - **hull is mended at a station, for
credits** (SPEC 19.5); HAUBERK's free-mended layer is the only exception.
**Moved out of the menu**: BUCKLER (U2) and CISTERN (U3) become entries on
the shield's and the plant's UPGRADE path (11.2). **Replaced**: SPYGLASS
(U23) - its scan becomes every ship's (11.3) and MASTHEAD takes its row
(11.4).

**The final utility roster: seventeen.**

| utility | mode | one line | source |
|---|---|---|---|
| MANTLE | ACTIVE (key) | +40 shield at once for 160 energy, 15 s cooldown - a boost on top of the shield's own upgrades | buy |
| PORTCULLIS | ACTIVE toggle (key) | inside 3 km no runner can jump - nor can you; it turns or outranges (10.2) | buy, tier 2+ |
| GLEANER | PASSIVE | salvage +25%, added to MAGPIE's +50%; pods from twice as far (with salvage) | fit MAGPIE; buy |
| PANNIER | PASSIVE | +2 hold cells (+4 MAGPIE) where the hull has room (8.3) | buy |
| PRIESTHOLE | PASSIVE | one cell a breach cannot lose and a scan cannot see | loot |
| WARHORN | PASSIVE | more interceptions, one more loot draw a kill | buy |
| HUSH | PASSIVE | interceptions x3/4 | buy |
| HAUBERK | PASSIVE | +40 hull that a station mends free | buy |
| GOVERNOR | PASSIVE | routing all the way: SHD all to shields, WPN all to guns | loot |
| COURSER | HELD (key) | x1.5 top speed while held, 3 energy a tick, no firing | fit KITE, LANTERN; buy |
| FETCH | AUTO | your flares take every missile chasing you, last twice as long | fit LANTERN; buy |
| QUIVER | PASSIVE | +4 flares | buy |
| THISTLE | AUTO | flak: a missile inside 1 km, 1 damage to a ship inside 800 hu; PILGRIM and ATLAS only (9.2) | fit PILGRIM, ATLAS; buy |
| TUSK | PASSIVE | a ram prow: a bump deals 30; you take nothing while your shields hold (11.5) | loot |
| SQUIRE | PASSIVE | every hitscan mount's aim area +12, stacking with the weapon's own FOCUS (11.6) | buy |
| REPRIEVE | AUTO, one use | the first time the hull reaches 0, it is 1 and you are out | loot (rare) |
| **MASTHEAD** (new, U23's row) | PASSIVE | +1 lane of galaxy scan reach, stacking with the class's `sensor` - arrives with the map-scan phase (11.4) | buy (once that phase lands) |

**Slots and fits from the taken set** (8.1's counts stand; every default
is in the pick):

| class | slots | utilities fitted at the start |
|---|---|---|
| WREN | 1 | empty |
| KITE | 1 | COURSER |
| CORSAIR | 1 | empty |
| MASTIFF | 1 | empty |
| PILGRIM | 2 | THISTLE, empty |
| ATLAS | 2 | THISTLE, empty (TUSK suits its 120 t: a loot find) |
| LANTERN | 2 | FETCH, COURSER |
| MAGPIE | 2 | GLEANER, empty (inert until salvage, Q-U6) |

### 11.2 The shield and the plant: an upgrade path of their own

The owner: BUCKLER and CISTERN "will be shield upgrade options, so a
utility would be a boost on top of that". SPEC 19.3 already gives every ship
a **SHIELD** part slot (5) and a **PLANT** part slot (2), each 0 (the
class's stock) or a part id; `rrship.PARTS` has `SHIELD MK2` (+40
`shield_max`) and `PLANT MK2` (+1 `plant`). The path makes those two parts
UPGRADABLE as weapons are (section 4), so a ship's shield and power grow
through the run without a utility slot:

- **A part carries two MOD SLOTS**, as a fitted weapon does (4.1), one
  byte each (stat, grade 1-3); the mods are items bought at stations and
  found as loot, gated by tier as weapon mods are (4.4). The ship record
  gains 4 bytes (two parts x two slots): 38 -> **42**.
- **The SHIELD part's stats**: CAPACITY (`shield_max + 25 x g`), REGULATOR
  (BUCKLER: `shield_delay x (8 - g) / 8`: recharge begins sooner). Each
  stat touches one STAT field; armour stays the ARMOUR part's.
- **The PLANT part's stats**: OUTPUT (`plant + 1` at grades 2 and 3; a
  grade 1 is `+0`, so the routing's split moves only by whole units),
  STORE (CISTERN: `energy_max x (8 + 2g) / 8`).
- **The derivation** (19.3) folds, in order: the class preset, the part,
  the part's two mods, then the load. MANTLE then adds its 40 ON TOP, at
  once, up to that derived `shield_max` - "a boost on top of that".
- **No tick time**: every term is a STAT field that exists (`shield_max`,
  `shield_delay`, `plant`, `energy_max`); the PARTS screen (A4) fits them,
  as it fits a weapon's mods. A "boost on top" in a utility slot (a second
  MANTLE grade, a stacked regulator) is possible later and not now (the
  owner).

### 11.3 The scan at 8 km is every ship's

The owner: *"we should be able to scan at 8km anyway, because that is the
time you have to choose how to engage before they get close"*.

**Today** (SPEC 17.12, 17.21, `rrnav.py`): an interceptor appears **10 km**
out (`ENEMY_HU` 20,000 hu); S in contact opens `SCAN_FIGHT` in the CONSOLE
form at ANY range, showing the enemy's CLASS entry (its text) with its HULL
and SHIELD live - **no weapons**; the deep scan (`SCAN_DEEP`, the
viewfinder) is for points of interest only. The scanner instrument shows
the contact's bearing at any range. A missile LOCKS inside its weapon's
`range` (LURCHER 4,096 hu, 2 km); FLINT reaches 2.5-2.8 km, LONGSHANKS 5 km.

**Proposed: the base scan of an enemy, by range** (every ship; no item):

| range | S shows (the CONSOLE form, `SCAN_FIGHT`) |
|---|---|
| beyond 8 km (16,000 hu: from the interception's 10 km to the 14.5 km fence) | `CONTACT`, its class name and its danger tier - enough to decide whether to stay |
| **inside 8 km** | the full scan: class and pilot, tier, **both weapons by name** and rounds where they have them, its fitted utility (an enemy's passives), **hull and shields as percentages, live**, its cargo when it carries a pod |

The 2 km between the interceptor's arrival and the 8 km line is the
"choose how to engage" window the owner names (about 4 s at a raider's
closing speed, longer for a slow one), and the full scan holds from there
in. The weapon names need a small name table in SCR's image (eighteen
names and seventeen utilities, about 300 bytes; not the resident TEXT part,
whose 153 spare bytes cannot hold them) - which closes section 7's Q7. Cost:
one compare of `range` with 16,000 at S; SCR's console form gains two lines.

### 11.4 MASTHEAD: galaxy scan +1

The owner: *"a 'galaxy scan +1' instead that stacks with the ship's special
ability"*. **MASTHEAD** - *crow's nest* - PASSIVE: **+1 lane of galaxy scan
reach**, ADDED to the class's `sensor` (LANTERN 2 -> 3; every other class 0
-> 1). `sensor` is consumed by the galaxy map's later wave (SHIPS-PLAN 3.6:
nothing reads it today, and the owner said useful galaxy scanning comes in
a later phase), so MASTHEAD's effect ARRIVES WITH THAT PHASE; until then it
is not sold. Shop: `A LOOKOUT HIGHER THAN THE REST.` / `ONE MORE LANE SEEN
BEFORE YOU GO.` L, 1 t, 700 CR. Derive (a term on `sensor`, a class field,
not in STAT). Not map scanning designed here: one more lane of whatever the
map's phase defines a scan to show.

### 11.5 THISTLE and TUSK: weapon or utility?

The owner offered both homes for each.

**THISTLE** ("or this can be a weapon slot, it is dmg"):

| home | the PILGRIM | the ATLAS | host (8 seeds, t0 / t4) |
|---|---|---|---|
| a UTILITY (fitted by default) | FLINT, LURCHER x2, THISTLE: both mounts free | WARDEN, the H alt free for a looted ROOK, THISTLE | PILGRIM v fighter 67 / 103 s, gunship 77 / 113 s; ATLAS 9.3's |
| a WEAPON (the alt mount) | FLINT, THISTLE: no missiles | WARDEN, THISTLE: no heavy mount left | PILGRIM v fighter 74 / 111 s, gunship 77 / 114 s; the ATLAS the same as a utility now, and no ROOK later |

**Recommended: a UTILITY.** It fires itself, so it needs no key and no
mount; as a utility it leaves the ATLAS its heavy mount (the only place a
looted ROOK goes) and the PILGRIM its missiles, and the large-hull rule is
one class bit on the utility slot rather than a third mount size. As a
weapon the PILGRIM loses little (74 s against 67) but the ATLAS loses its
growth.

**TUSK** ("Also could be a weapon instead, and no damage to you if you have
shields up still"). The rule, restated: a bump (SPEC 12.8: inside the two
bump radii, once a `BUMP_COOL` episode) with a TUSK fitted deals **30** to
the TARGET (shields, then hull, its armour cut as any hull hit); the
RAMMER takes today's `BUMP_DMG` 4 **from its shields only** - **nothing to
its hull while its shields hold**; with its shields down it takes **half**
of the ram (15) to its hull. Without a TUSK, a bump is today's (4 from each
side's shields). Numbers proposed; ~25 bytes of FLT, in the bump's own
branch. **Recommended: a UTILITY** - it is never fired, needs no key, and
as a weapon it would cost a mount that a heavy hull needs for its gun; a
utility slot is where a passive belongs. (Not swept: the host bot does not
steer to ram, so the ram is a player's choice, to be judged in play.)

### 11.6 SQUIRE and the aim upgrade: limited, and stacking

The owner: SQUIRE "will also be something you can upgrade a limited amount
at a station on any weapon that needs it, but this can stack". So aim help
exists twice:

- **The FOCUS mod** (4.1: a hitscan weapon's `area + 4g`) is the
  per-weapon upgrade, bought at stations - **capped at grade 2** on any one
  weapon (+8), whatever the slots hold.
- **SQUIRE**, the utility: `area + 12` on every hitscan mount.
- They **stack**: at most **+20** on a weapon's own area - FLINT 14 -> 34,
  THRESHER 20 -> 40, VIGIL 10 -> 30, LONGSHANKS 6 -> 26 (in view units, the
  view's half-height 512: +20 is about 2.5 CGA pixels on each side of the
  crosshair). Bolts and missiles take none (they are aimed by their flight
  and seekers).

**Host** (8 seeds): the host bot aims almost exactly, so the area barely
moves its fights - CORSAIR FLINT v fighter 66 / 102 s at area 14, 66 / 101
at +8, 65 / 100 at +20; v the raider 48 / 69 s at all three; THRESHER +20
the same as +0; an enemy fighter with SQUIRE (+12) against the KITE the same
as without it. **So the host cannot measure what SQUIRE gives a person** -
that is a play test. The arithmetic: a raider (hit radius 18) at 2 km is a
disc of a few view units, so +20 makes the lock zone several times wider
there - the bonus is largest exactly where the KITE and raider are hard to
hit, far off. Recommended: the cap as above (+20 stacked) for the first
look; if it makes small ships too easy, SQUIRE +8 (stacked +16).

### 11.7 Keys, HUD and the block for the taken actives

| utility | key | HUD | in the block |
|---|---|---|---|
| MANTLE | U or V (its slot; typed, `EVT_UTIL`) | its lamp: ready, cooling (`RRSX_UTIL`); NOTE `MANTLE UP` | its slot's `utim` (the cooldown) |
| PORTCULLIS | U or V (a toggle) | `JAM` lamp: on, lit while the target is inside the reach, flashing outside it; NOTEs of 10.2 | `utim` bit 7 (on) |
| COURSER | **B held** (input bit 15, the last) | its lamp lit while it burns | none: the input bit |
| TUSK, the passives | - | - | none (TUSK's kind in `putil`) |

Tick KINDS among the taken (`putil`'s nibble): MANTLE, PORTCULLIS, COURSER,
FETCH, THISTLE, TUSK, GOVERNOR, REPRIEVE - eight of fifteen. **The block
is unchanged: 383** (10.6: `putil` and `utim` x 2 for the player, two
bytes for an enemy's active). The ship record: 38 + 4 (the shield and
plant parts' mods, 11.2) = **42 bytes**. The keys stand "for now" (10.5):
U, V and B are on the key rework's list.

### 11.8 The waves, and what is still open

| wave | delivers (from 10.6, changes in bold) |
|---|---|
| A0 | ... and **the shield and plant parts' mod slots, the 8 km scan's rule** in the contract |
| A3u | the taken AUTO and KEY utilities: MANTLE, PORTCULLIS, COURSER, FETCH, THISTLE, **TUSK's ram rule**, GOVERNOR, REPRIEVE |
| A4 | the PARTS screen: weapons, **the shield's and plant's mods (11.2)**, the utilities; the passives' derive terms (PANNIER, HAUBERK, QUIVER, **SQUIRE with FOCUS capped at grade 2**); NAV's HUSH and WARHORN; STN's PRIESTHOLE and HAUBERK rules; **SCR's 8 km scan (11.3)** |
| later | GLEANER with salvage; **MASTHEAD with the galaxy map's scan phase** |

**Before shops**: A0 to A4 and F1, unchanged.

**Still open:**

- **Q-W7 MASTIFF's bonus** 64 -> 48, for the four-fight balance pass.
- **Q-U4 Mass** of parts, utilities and reserves as cargo; the load's floor.
- **Q-U5 A third utility slot** as a META unlock.
- **Q-U6 GLEANER** not sold until salvage lands.
- **Q5 Mods** swappable, free, at a station (now weapons' and parts').
- **Q8 The rest of the first, cut-off weapon list.**
- **Q-F1 Fuel when empty** (a jump to a station still allowed), **Q-F2**
  one tank for both forms.
- **Q-W8 ARBALEST's pierce by draw**, **Q-W9 the jammer's reach** and the
  9/8 rule.
- **Q-U9 THISTLE and TUSK as utilities** (11.5). Recommend utilities.
- **Q-U10 The aim cap**: FOCUS to grade 2, SQUIRE +12, +20 stacked
  (11.6); to be judged in play.
- **Q-U11 The 8 km scan's two tiers** (11.3): `CONTACT` and the tier
  beyond 8 km, the full scan inside.

*12.8 is the later list; every one still open is in
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md).*

Closed by this round: Q-U1 (which utilities), Q7 (names on a scan: a table
in SCR, 11.3).

---

## 12. Decided by the owner (2026-12-07): the third round

### 12.0 The owner's words

| # | the owner | what it moved |
|---|---|---|
| 1 | "I'll need to test it to balance; the bot aims not at all like a human, we can't do end balance against it unfortunately." | every number stays first-pass; every host figure is labelled BOT, NOT A PERSON (the plan's head); the play-test list (12.1); MASTIFF's bonus unchanged |
| 2 | "I think we'll need a few different ways to handle out of fuel, was going to get to this later but we're here now. When you run out of jump fuel, and there is none available in system, its game over. That is actually one expected way to lose an early game or two, until your crowns upgrade your jump fuel capacity. Not all systems will stock jump fuel at all. When you run out of subspace (or don't have enough to make the chosen subspace jump) we'll roll one of a few options. 1: Your jump dies in the middle, and you drift to death. Happens in sparse systems more, when your distress beacon reaches no one. Game over. 2: Most of the time: You come out of jump, are given the option to activate a distress beacon. A tanker shows up to sell you fuel at a premium price. OR, a pirate jumps you - and drops cargo with a bit of fuel on death. 3: The great cosmic gas cloud takes pity on you, and your tank magically fills completely. Rare." | TWO fuels in two tanks; STRANDED and ADRIFT end a run; the subspace roll (12.2) |
| 3 | "Utilities? Upgrades are just things you buy and have for their respective system (to their max), but utilities take a slot - like weapons. You can, for a smallish fee, install/swap any utility/weapon you have in your cargo." | upgrades belong to their weapon or part; slots are swapped for a fee (12.3) |
| 4 | "Yes, we'll need to work through what all crowns can do, but 'an extra utility slot' can be one of them." | a third utility slot is a CROWNS candidate; the candidate list (12.4) |
| 5 | "Yes, up to a limit. We're going to need a space to show things like this - and jump's cooldown/charge, and the overheat of that one weapon, etc. It can be the same spot since they don't overlap (we can force that with the weapons)." | ARBALEST's pierce grows with the draw to a cap; ONE shared gauge and its contract; one gauge weapon fitted at a time (12.5) |
| 6 | "Give it 4km, so that long range weapon actually has a better use; twice the distance instead of 1.5x." | PORTCULLIS reaches 4 km (12.6) |
| 7 | "No, lets keep weight simple - just cargo." | only CARGO in the hold weighs (12.7) |

### 12.1 What the owner will play-test

The bot finds structural faults (the ATLAS that never points, the raider
that always escapes, a magazine emptied in one fight); it cannot set the
numbers. The balance pass, by the owner's hands:

| item | first-pass numbers | where |
|---|---|---|
| MASTIFF's damage bonus | +25% (64/256), unchanged | 3.1, 9.3 |
| aim assistance on small, far ships | FOCUS to grade 2 (+8), SQUIRE +12, +20 stacked | 11.6 |
| flak | 1 damage a burst inside 800 hu, cool 18, 6 energy; a missile inside 1 km at 208/256 | 9.2 |
| the ammunition cycle | today's per-fight racks, a reserve of three racks: a station every ~4 fights | 10.3 |
| the jammer | 4 km reach, 24 energy a second, the 9/8 speed rule | 12.6 |
| the heat and draw weapons | VIGIL +8 a shot to 192; CRESSET +12; ARBALEST 1.8 s to a full draw | 2.1, 9.6, 12.5 |
| THRESHER, WARDEN, FOWLER rounds | 240, 240, 40 a rack | 10.3 |
| MANTLE | +40 shield, 160 energy, 15 s | 8.3 |
| fuel | the tanks, costs and odds of 12.2 | 12.2 |

### 12.2 Fuel: two fuels, two tanks, and running out

**Contract-to-be: implement now, balance later.** Every number proposed.
It answers 10.4's Q-F1 and Q-F2: TWO tanks, and the outcomes below rather
than a refusal.

**JUMP FUEL** - spent on LANES (18.20):

| | proposed |
|---|---|
| the cost | `LANE_FUEL` 10 units a lane, charged at the lane's entry |
| the tank (`jtank`, a class field; derived into STAT) | WREN 30 (three lanes), KITE 30, CORSAIR 40, MASTIFF 40, PILGRIM 60, ATLAS 80, LANTERN 50, MAGPIE 50 |
| the CROWNS upgrade | +10 a level (one lane), four levels (12.4): the owner's way out of the early stranding |
| price | 5 CR a unit at a station that STOCKS it (50 a lane) |
| in the state | `jfuel` (db) in the NAV block (NAV's tick spends it: in the CRC and the recordings) and the ship record |

**Which stations stock jump fuel** - a generated property (`rrgal`, one
draw a station at generation, so a seed always stocks the same):

| danger tier | a station stocks jump fuel if its draw is under | about |
|---|---|---|
| 0-1 | 224 | 88% |
| 2-3 | 176 | 69% |
| 4-5 | 128 | 50% |
| 6-7 | 80 | 31% |

Adjustments: the START system's first station always stocks; a REFINERY
(the ring prop) always stocks; a pirate-held station never (when factions
act, Phase 4b). A system STOCKS when any of its stations does. Every station
sells SUBSPACE fuel.

**What the player sees**: the station's POI panel (17.12) gains `FUEL JUMP
+ SUB` or `FUEL SUB ONLY`; the lane gate's choosing form (18.19) shows the
jump fuel after the lane and, for a destination whose stock is KNOWN, `NO
JUMP FUEL THERE` in warning ink. A system's stock is known once visited, or
when it is within the ship's galaxy scan reach (`sensor` + MASTHEAD, 11.4 -
the first concrete thing `sensor` shows). The galaxy map marks known
stocking systems when the map's scan phase lands.

**STRANDED - the run ends.** Checked by NAV on ARRIVAL through a lane (a
pure test, so a replay agrees): **jump fuel under `LANE_FUEL` AND no station
in this system stocks jump fuel**. Credits do not enter it (a stocking
station sells at any price the player can raise by selling cargo there; a
player there cannot be stranded). The NOTE warns before it can happen: a
lane that would leave the tank under one lane says `LAST LANE` at the gate.
**RESULT**: a new end state **STRANDED** (slot state 6, beside KILLED 2,
WON 3, ABANDONED 5), the line `STRANDED AT <NODE> - NO JUMP FUEL`; META pays
it as a death (18.22's award).

**SUBSPACE FUEL** - spent on in-system jumps (17.8):

| | proposed |
|---|---|
| the cost | `(distance_su >> 11) + 1` units a jump, spent AS THE JUMP GOES (a share each jump step) |
| the tank (`stank`, class; derived) | WREN 40, KITE 30, CORSAIR 40, MASTIFF 40, PILGRIM 60, ATLAS 80, LANTERN 60, MAGPIE 50 |
| price | 2 CR a unit, every station |
| in the state | `sfuel` (db) in the NAV block and the ship record |

**A jump may START without enough to finish.** When the tank reaches 0 in
the middle of a jump - or J is pressed on an empty tank - NAV ROLLS ONE
OUTCOME with its own draw (NAV's generator in the NAV block: deterministic,
in the recording, so a replay rolls the same):

| system density (the system record: its stations, `CL_LOCAL` kinds STATION and GATE) | DRIFT | DISTRESS | GAS CLOUD |
|---|---|---|---|
| DENSE (3 or more) | 8 / 256 (3%) | 240 (94%) | 8 (3%) |
| MIDDLING (2) | 20 (8%) | 228 (89%) | 8 (3%) |
| SPARSE (0 or 1) | 48 (19%) | 200 (78%) | 8 (3%) |
| + danger tier | DRIFT + 4 a tier (taken from DISTRESS) | | |

- **DRIFT** - the jump dies where it is and the run ends: RESULT **ADRIFT**
  (slot state 7), `LOST IN SUBSPACE - THE BEACON REACHED NO ONE`; paid as a
  death. Decided by NAV's tick at the drop-out.
- **DISTRESS** - most of the time. The jump ends where it is (NAV's
  drop-out: `NM_AREA` in open space). A NOTE offers the BEACON (`OUT OF
  FUEL - BEACON? ENTER`: the ACT key, already an input bit, so recorded).
  Lit, NAV draws again: **a TANKER** (192/256 at tier 0, falling 12 a tier
  to 108 at tier 7) or **a PIRATE**.
  - **The TANKER** arrives after `TANKER_T` (10 s) as the area's ONE BIG
    ITEM (16.1's rule): a station-like LOCAL OBJECT of a new POI kind
    `TANKER` (9, `CL_LOCAL`, the `freighter` prop's model), `ARRIVE_HU`
    ahead, `IA_DOCK`. Docking opens STN's STATION row with a one-line menu,
    **REFUEL**, subspace fuel only at a **premium: 3x** (6 CR a unit). Short
    of credits, it takes hold cargo at half value. It leaves when the
    player does.
  - **The PIRATE** is an interception at the beacon (18's spawn, the
    node's tier, a raider row by default). Its debris field carries a POD
    (H6) with cargo, and picking it up also puts **10-20 units** of subspace
    fuel (a draw) straight into the TANK - fuel takes no hold cell (the
    owner).
  - Declining the beacon leaves the ship where it is, the offer standing.
- **GAS CLOUD** - rare (3%): the tank fills completely and the jump goes on
  to its destination. NOTE `THE CLOUD TAKES PITY - TANK FULL`.

**What each needs from the engine**: NAV - the two tanks' spending, the
roll, the drop-out, the beacon offer, the tanker's local object and the
pirate's spawn, the STRANDED check (~0.5KB of NAV, predicted); `rrnav.py`
first, normative, with a selfcheck of every outcome and its red arm; the
system record's station stock bits (`rrgal`, one draw a station; GENVER
bump); events: `EVT_FUEL` (2 bytes: the two tanks' new values, from a
purchase at a station or the tanker, applied at a tick's end as
`EVT_PSTAT`); the RESULT screen's two new states (SHL; the slot file's
state values, 19.7); text: the NOTEs, the beacon prompt, the tanker's hail,
the two RESULT lines (~250 bytes: flight NOTEs in the resident TEXT where
they fit, the rest in the STATION topic); the POI kind `TANKER` (`rrnav`'s
kind table and SPEC 17.1's).

### 12.3 Upgrades belong; slots are swapped for a fee

- **An UPGRADE** (a weapon's mod, 4.1; the shield's or the plant's, 11.2)
  is BOUGHT at a station ONTO a fitted weapon or part and belongs to it
  from then on, up to that thing's MAXIMUM: two stats, grade 3 each
  (FOCUS 2). Buying a higher grade of a stat it has raises it; a third
  stat cannot be added. It is not an item, is never carried in the hold
  and is never moved to another weapon. Installing a bought upgrade is part
  of its price.
- **A LOOTED upgrade** is an ITEM - a KIT, in the hold - until it is
  installed at a station (the install fee below), then permanent like a
  bought one.
- **A weapon (or part) UNFITTED keeps its upgrades**: in the hold it is an
  UPGRADED INSTANCE - a hold cell whose item id names an entry of a small
  ARMOURY table in the RUN block (eight entries of three bytes: the weapon
  or part id and its two upgrade bytes - 24 bytes; item ids 240-247 are
  those entries). Refitted, it brings them back. **Sold**, its price adds
  half of what its upgrades cost.
- **WEAPONS and UTILITIES occupy SLOTS** and are installed or swapped at a
  station from what is in the hold, for **a smallish fee: 10% of the item's
  value, at least 25 CR** (proposed; an upgraded instance's value counts
  its upgrades). Installing a looted kit costs 10% of the kit's value.
- Section 7's Q5 (mods swappable) is answered by this: they are not.

### 12.4 What CROWNS could buy (candidates for the meta-store phase)

Gathered from everything decided so far; every line a CANDIDATE:

| candidate | from |
|---|---|
| unlock a class (seven of eight; their costs exist) | SPEC 19.1 |
| a perk slot, and the perks to fill them | SHIPS-PLAN (the owner's direction) |
| jump-fuel capacity +10 (one lane), four levels | 12.2 (the owner) |
| a third utility slot (per class, or for all) | 12.0 (the owner) |
| starter credits | SHIPS-PLAN Q1 (by background) |
| a background (`bg_unlocked`) | SPEC 19.7 |
| the starting weapon with an upgrade already on it | 3.4, 12.3 |
| a starting utility in an empty slot (e.g. a MANTLE) | 8.1 |
| subspace-fuel capacity | 12.2 |
| a REPRIEVE at every run's start | 8.5 |
| galaxy scan +1 at the start (as MASTHEAD) | 11.4 |
| the WREN's own improvements (it stays the worst; less so) | SHIPS-PLAN 3.1 |

### 12.5 One gauge: the draw, the heat, the drive

**ARBALEST's pierce** grows with the draw **up to a limit**: `pierce = draw
x 2`, at most **128** (a full 64-tick draw); its damage `6 + draw / 3`, at
most 27 (10.1). Answers Q-W8.

**The shared GAUGE** - one bar in the cockpit, the place of today's
readout-row jump-charge field (13.3), showing ONE source at a time:

| priority | source | value (0-255, the bar's length) | label | owned while |
|---|---|---|---|---|
| 1 | the drive SPOOLING (J pressed, 17.8) | the spool's progress | `JMP` | a spool runs |
| 2 | the GAUGE WEAPON - ARBALEST's DRAW | draw x 4 | `DRW` | the key is held with a draw |
| 2 | the GAUGE WEAPON - VIGIL's or CRESSET's HEAT | heat (to 192, 255 at the lock) | `HOT`, flashing while locked | heat above 0 |
| 3 | the drive RECHARGING (`CHARGE_T` after a jump) | the charge's progress | `CHG` | it recharges |
| - | nothing | empty | - | - |

MANTLE's cooldown is NOT on the gauge: it has its lamp (8.2), and a
shield boost waiting is not something to watch while aiming.

**"We can force that with the weapons"**: **at most ONE GAUGE WEAPON is
fitted** - VIGIL, CRESSET or ARBALEST; the PARTS screen refuses a second
(`ONE HEAT WEAPON AT A TIME`). So priority 2 has one owner, and the gauge
only ever arbitrates between that weapon and the drive.

**The contract for the cockpit wave**: FRAME publishes **`RRSX_GAUGE`**
(db the source: 0 none, 1 `JMP`, 2 `DRW`, 3 `HOT`, 4 `HOT` locked, 5
`CHG`) and **`RRSX_GVAL`** (db 0-255), `RRSX_SIZE` 21 -> 23. *Built
(`RR_ABI` 45, REGULUS-SPEC 13.3.1): at RRSX bytes 22 and 23, `RRSX_SIZE`
24 (byte 21 became `RRSX_TPILOT`); `JMP` and `CHG` are NAV's and work; `DRW`
and `HOT` are FLT's to write in the weapons wave.* VID draws the
bar where the jump-charge field is and redraws on a change of source or of
the value's pixel (its round-robin, 13.3). The heat value is the block's
`pheat` for the gauge weapon's mount; the spool and charge are NAV's.
Cost: a few compares in FRAME; the bar a gauge's redraw (5,000-7,000
cycles, 13.3) when it moves.

### 12.6 The jammer at 4 km

PORTCULLIS reaches **8,000 hu (4 km)** - twice the ~2 km at which a
LURCHER locks and a FLINT bites (3 km was 1.5 times it), so a long weapon
has time to work.
The runner's rule (10.2) stands: **it turns when it is not more than 9/8 of
your speed, else it runs for the edge**.

**BOT, NOT A PERSON** - eight seeds, the raider at tiers 0, 2 and 4 (wins /
escapes, mean length; the stock fits of 9.3):

| ship | no jammer | 3 km (10.2) | **4 km** |
|---|---|---|---|
| KITE | escapes, 52-73 s | 8 wins, 57-86 s (turns) | 8 wins, 57-86 s (turns) |
| LANTERN | escapes, 56-79 s | 8 wins, 62-92 s (turns) | 8 wins, 62-92 s (turns) |
| CORSAIR | escapes, 48-69 s | escapes, 102-123 s | escapes (one fight still going at t4), **130-152 s: +82 s** |
| MAGPIE | escapes, 59-84 s | 100-125 s | **120-146 s: +61 s** |
| WREN | escapes, 65-95 s | 98-128 s | **115-144 s: +49 s** |
| PILGRIM | escapes, 56-78 s | 86-107 s | **100-122 s: +44 s** |
| MASTIFF | 4-7 escape, 100-135 s | 120-147 s | 127-151 s: +16-27 s |
| ATLAS | 3 wins at t0, else escapes, 30-41 s | 42-60 s | 47-69 s: +17-28 s |
| CORSAIR with LONGSHANKS | t0 8, t4 0 | 8 wins at every tier | 8 wins at every tier (39-64 s) |
| PILGRIM with LONGSHANKS | - | 8 wins at every tier | 8 wins at every tier (43-63 s) |

The time a ship buys is set by how close its speed is to the runner's: the
CORSAIR, at 3,100 against 3,600, opens the gap slowest and gains most; the
ATLAS and MASTIFF, slowest, gain least. The bot's LONGSHANKS kills before
the reach matters at either reach (its kills come in 39-64 s), so the bot
cannot show what the extra kilometre gives a person whose lance misses -
that is the play test. **9/8 still fits**: the classes just under it (the
CORSAIR, the MAGPIE) are exactly the ones a 4 km reach holds longest, so
the rule and the reach work together. Missiles in the extra time were not
run (the bot launches only on a lock in a 7-degree cone, which the slow
hulls never hold); the arithmetic: a LURCHER reaches 2 km and flies 24 hu a
tick against a raider's 14, so one launched inside the reach catches it
within ~6 s.

### 12.7 Weight: only cargo

The owner: *"No, lets keep weight simple - just cargo."* So **only items IN
THE HOLD weigh anything** (`rrship.hold_mass`, 19.4): ore, crates, and a
weapon, part or utility carried there as an item. A FITTED weapon, part or
utility weighs nothing; ammunition reserves weigh nothing; fuel weighs
nothing. The derivation's load (19.3) is `f = (mass << 8) / (mass + (cargo
>> LOAD_SH))` with `mass` the CLASS's alone - step 2's "each part's mass
added to the hull's" is DROPPED. This closes Q-U4: the PANNIER's own mass
and the reserves' mass are gone, and with them the finding that a heavier
part made a ship less slowed by cargo. The load's floor `F_MIN` (half
speed) stays as it is.

### 12.8 The waves, and what is still open

| wave | delivers (changes in bold) |
|---|---|
| A0 | the STATE re-layout; the contract: eighteen weapons, utilities, racks and reserves, **the upgrade-belongs model and the ARMOURY table, the swap fee, the gauge (`RRSX_GAUGE`), both tanks' fields, the two end states** |
| A1-A3, A3u | as 10.6 and 11.8; **ARBALEST's pierce cap; the one-gauge-weapon rule** |
| A4 | the PARTS screen: upgrades bought onto weapons and parts, **kits installed, swaps for the fee, the ARMOURY**; REARM |
| **F1** (before shops) | **the two TANKS, their costs, buying both at stations, the stocking rule in `rrgal` (GENVER), the POI panel's and the gate's fuel lines, STRANDED** - and, until F2, an empty subspace tank refuses a jump except to a station in the same system (the soft-lock guard) |
| **F1b** (BUILT, `RR_ABI` 83, SPEC 19.18.10) | **REFUEL's page** (how much of each fuel), **jump fuel's STOCK** (a station's lanes, it sells out; the stations' run records, which also keep the first docking's greeting), STRANDED reading the stock (`RR_SIMVER` 37) |
| **F2** (after shops) | **the subspace ROLL: DRIFT and ADRIFT, DISTRESS with the beacon, the TANKER (a `TANKER` local object, STN's REFUEL row in space), the PIRATE and its fuel drop (needs pods, H6), the GAS CLOUD** |
| the cockpit wave | **the shared gauge in the jump-charge field's place** |
| A5, A6 | as 10.6 |
| the meta-store phase | **12.4's candidates**, with jump-fuel capacity first (the stranding's way out) |

**Before shops**: A0-A4 and F1. F2 can follow. *As built (section 13):
A0-A3u, A4's two halves, A5 and F1 BUILT; A4's kits, swaps, the passives'
readers and the 8 km tiers, F2 and A6 not.*

**Answered and closed by this round**: Q-W7 (MASTIFF's bonus is the
owner's play test, unchanged), Q-U4 (weight), Q-U5 (a third slot: a CROWNS
candidate), Q5 (upgrades belong; slots swap for a fee), Q-F1 and Q-F2
(two tanks; running out as 12.2), Q-W8 (pierce to a limit), Q-W9 (4 km;
9/8 stands).

**Still open** - each now numbered in
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md) (given in
brackets), with the waves' own questions on the arms beside them (Q6, Q9-Q19,
Q22-Q26 there). Q-F3, Q-F5, Q-G1 and Q-S1 are BUILT as recommended, for the
play test:

- **Q8** the rest of the first, cut-off weapon list (Q21).
- **Q-U6** GLEANER not sold until salvage lands (Q36).
- **Q-U9** THISTLE and TUSK as utilities (recommended, 11.5; built so: Q16).
- **Q-U10** the aim cap (the owner's play test, 12.1; Q17).
- **Q-U11** the scan's two tiers either side of 8 km (11.3; Q19).
- **Q-F3** the stocking odds by tier and the always-stocks rules (12.2; Q4).
- **Q-F4** the subspace roll's odds, the tanker's 3x premium and its
  cargo-for-fuel trade, the pirate's 10-20 units (12.2; Q44).
- **Q-F5** the interim rule until F2: an empty subspace tank may still jump
  to a station in the same system (built so; whether it should reach a gate
  too is Q39).
- **Q-G1** the gauge's priority (the drive's spool over the weapon) and
  MANTLE kept off it (12.5; Q18).
- **Q-S1** the swap fee: 10% of the value, at least 25 CR (12.3; in Q29's table).

---

## 13. Built: wave A0 (2026-12-07, `RR_SIMVER` 25, `RR_ABI` 53) and the waves after it, to A5 and F1 (`RR_SIMVER` 36, `RR_ABI` 81)

The contract is SPEC 12.7.1-12.7.8 (with 12.3, 19.6 and 19.7 amended);
where it and this plan differ, the SPEC is right. **Ticked = built and
tested; unticked = in the contract only, for the wave named.**

- [x] **STATE re-laid** (9.4): the block's room 768 (375 used), the NAV
  block at 768 with `RRNV_MAX` 256, the start state 1,024 (every `.RRC` +512
  and regenerated), everything from `RRST_SCEN` moved. **Not 9.4's fixed
  12KB**: by the owner's memory rule STATE's KB and `RRST_PRIV` are DERIVED
  (`rrbudget --emit` writes `RR_STATE_KB`, `RRST_PRIV` follows the RUN
  block): 10KB today, 9,745 bytes used, and it grows itself when the RUN
  block does. 9.4's table missed that FLT's checkpoint buffer is
  `RRST_SIMMAX` (it parks a start state): +512 of FLT's scratch.
- [x] **The weapon record** (12.7.2): `split` (12 bytes; 0 everywhere, A1
  applies it), the kind's fx bits and GUN bit (read by nothing yet), the
  free fields' meanings of 1.2 live (a bolt's fuse, a missile's lock and
  turn read from the record), a slot's MOUNT bit (pierce and fuse its
  mount's).
- [x] **One table** (12.7.3): `rrship.WEAPONS` (18), `UTILITIES` (17), the
  upgrades with 4.1's rules (MAGAZINE on the reserve, FOCUS to 2), the
  shield and plant upgrades of 11.2, `ENEMY_FITS` (the enemies' mounts as
  tuned rows), the class fits of 9.3 / 10.3 / 11.1. FLINT, SAKER and LURCHER
  are today's three byte for byte: the recordings whose ships kept them
  replay the SAME inputs tick for tick (fighter, gunship, raider presets,
  WREN, a generated system, a lane); MASTIFF (rack 3), LANTERN and MAGPIE
  (FLINT) changed on purpose.
- [x] **The fitted ship v4** (12.7.4), the ARMOURY and the swap fee's
  numbers (12.7.5), REGULUS.SAV v4, the fence's fit rules on the host and
  the spine; SHL writes the stock reserves at a run's first save.
- [x] **The guest's table** (12.7.7): `rrarms.inc` generated, held to the
  host's bytes by `t_regulus_ship`; FLT's presets generated from the rows.
- [x] **A1 (`RR_SIMVER` 27, `RR_ABI` 60; SPEC 12.7.9): the SPLIT**
  applied in `rrsim.damage` and FLT's `fl_dsplit` (a slot's its mount's);
  **LONGSHANKS, SERPENTINE and ROOK** real - the three rows that are only
  numbers on an engine kind that existed (ROOK's lock and turn were read from
  its record since A0); the FITTED player names (`corsair.lsh`,
  `atlas.x.rok`) and three fitted recordings the host bot flies;
  `regulusflight` 3d. No stock class or enemy row carries them (bought,
  looted; enemies by tier are A5). Measured: +84 bytes of FLT, +71 cycles a
  frame on CGA with split hits.
- [x] **A2 (`RR_SIMVER` 28, `RR_ABI` 61; SPEC 12.7.10): the guns** -
  THRESHER (a beam on rounds), WARDEN and SCEPTRE (the ARC: self-aimed, they
  fire only on a target inside the arc and range, and hit), FOWLER (the
  BURST: its cone at once); FRAME's four TRACER DOTS (2-pixel lines walking
  mount to target by ticks) and the burst's five-dot SPRAY; STARLING's own
  lock and turn flown (one missile a press: PAIR is A3's); the ATLAS
  re-swept (12.7.10.2). Measured on CGA: the dots cost less than the lines
  they replace; FLT +675 bytes. The enemy's fire reads no FX yet (A5).
- [x] **A3 (`RR_SIMVER` 30, `RR_ABI` 67; SPEC 12.7.11): HEAT** (VIGIL,
  CRESSET: `lead` a shot, 192 locks for 5.3 s; the block's `pheat`),
  **DRAW** (ARBALEST: held to a 64-tick draw, loosed on the release, dmg +
  draw / 3, pierce draw x 2 to 128), **NOVA** (CORONA: all the energy,
  energy / 8 all round in 2 km, the enemy's missiles there killed), **PAIR**
  (STARLING's two a press), **EMP** (PALL: the shield delay 7 s, 100
  energy), **TRUE** (LODESTONE: no flare decoys it), **the racks' refill**
  (`EVT_RELOAD` 11, from the ship record's reserves when a run's encounter
  ends), plan 10.3's flares; the gauge's `DRW` and `HOT` (and `HOT`
  blinking while locked). Measured: FLT +751 bytes; HEAT +1.4k cycles a
  frame in the ticks on CGA, the frame 11.8k lower on the mean (a locked
  beam draws nothing). Not built: LODESTONE's round back a jump (NAV, A6);
  CORONA's burst of lines (drawn as a beam until A6); the enemy's heat bytes
  (A5).
- [x] **A3u (`RR_SIMVER` 31, `RR_ABI` 69; SPEC 12.7.12): the utilities'
  effects in the simulation and FLT** - MANTLE and PORTCULLIS on U / V
  (`EVT_UTIL` 10), PORTCULLIS's 4 km reach with the runner's choice (turns
  at 9/8 or under, else outranges with its countdown paused) and your own
  drive jammed (NAV), COURSER on B (input bit 15), FETCH, THISTLE (stock on
  the PILGRIM and ATLAS), TUSK's ram, GOVERNOR, REPRIEVE; the block's
  `putil` and `utim`; HAUBERK, QUIVER and SQUIRE as derive terms (SQUIRE
  stacking with FOCUS to +20), PANNIER's cells, GLEANER's salvage, WARHORN's
  and HUSH's odds, PRIESTHOLE and MASTHEAD as `rrship.util_terms` numbers.
  Not built then: the HUD's utility lamps and NOTEs, the record's utilities
  flown and REPRIEVE emptying the record's slot - all BUILT since (A4's
  flight half below; SPEC 12.7.13, `RR_ABI` 72), and the enemy's active
  utility (A5, BUILT below); still not built: the passives' readers (STN's
  PRIESTHOLE, NAV's WARHORN and HUSH, PANNIER's cells, GLEANER with
  salvage) and MASTHEAD (later).
- [x] **F1 (`RR_SIMVER` 35, `RR_ABI` 77; SPEC 13.3.2, 17.8.1, 18.20.1,
  19.18.4): FUEL** - the two tanks in the NAV block (taken from the ship
  record at a run's set-up, CONTINUE and launch; given back at every save
  and dock), every number in `rrship.FUEL`; a lane's `LANE_FUEL` at its
  entry and `NO JUMP FUEL` short of it; a subspace jump's `(run >> 11) + 1`
  spent along the ease and `NO SUB FUEL` past the tank, except to a station
  (the interim guard, Q-F5) - running dry there is `nv_sdry`, F2's one hook;
  STRANDED at a lane's arrival where no station stocks (slot state 6, paid
  as a death); the cockpit's pips and bar live with `RRFU_JLOW` (a `!`) and
  `RRFU_SLOW` (the bar's reverse pattern); the system map's costs per place,
  the galaxy map's route fuel, the gate page's fuel sentence, a station
  scan's `FUEL JUMP + SUB` / `SUB ONLY`. The stocking rule is the station
  record's draw (STN's), shared as `rrfuel.inc` by NAV and SCR - no GENVER
  move. `EVT_REFIT` carries the tanks (12 bytes); `EVT_FUEL` is left to
  F2's tanker. Measured on the host: the economy table (the diary, F1).
- [x] **A4's two halves** (below: STN's, `RR_ABI` 62; the derived ship
  flown, `RR_ABI` 72; the flight's lamps and notes, `RR_ABI` 79) and **A5**
  (below, `RR_SIMVER` 36, `RR_ABI` 81).
- [ ] Still to build: A4's KITS (no kit item exists yet), PARTS SWAPPED
  (PLANT, DRIVE, ARMOUR, SHIELD), the passives' readers and the 8 km scan's
  tiers (SCR); a known destination's jump-fuel stock on the galaxy map
  (with the map's scan phase); ADRIFT and the rest of the subspace roll
  (F2); A6's rares' own looks (CORONA's lines, LODESTONE's round back a
  jump). (Weight as cargo only and the upgrades, fits and ARMOURY at a
  station are BUILT.)

**A4's FLIGHT half BUILT** (`RR_ABI` 79, `RR_SIMVER` unchanged at 35: no
tick rule moved; SPEC 13.3.4): the UTILITY LAMPS - `RRSX_UTIL`, a nibble a
slot (`MNT` ready, `JAM` lit ON / flashing with the runner outside the
reach, `BRN` lit burning, `THS` ready, `RPV` armed), two urgent three-cell
fields in wells either side of the scanner's top on every ship and adapter
(`rrpanel.ULAMP_AT`); the utility NOTES - `RRSX_UNOTE`, held 24 frames,
over every other message line (`MANTLE UP`, `JAMMER ON`, `JAMMER OFF`,
`THEY TURN TO FIGHT`, `THEY OUTRANGE YOU`), VID aiming its round robin at
the message line when one comes; a HEAT beam (VIGIL, CRESSET) drawn as ONE
line alternating corners (plan 1.4); THISTLE's burst drawn as FOWLER's
spray. All FRAME's: `rrsim.frame_util`, `frame_dots`, `frame_publish` the
rule, FLT's `fl_futil`, `fl_jchoice`. **Not NAV's refusal ids**: a utility
is pressed in a Skirmish too, where NAV does not run (SPEC 13.3.4). Rows:
`regulusframe` (three utility fights - PILGRIM, LANTERN with PORTCULLIS and
COURSER, WREN with MANTLE - the bot's U / V through the link, four red
arms), `regulusckart` step 8 (VID's lamp cells against `RRSX_UTIL`).
Measured (MartyPC CGA, `rrbench run c` area 6, the A3u/F1 tree `f9a0e81b5`
against A4's): `RRBFIT=pilgrim.x` (THISTLE bursting every 18 ticks: its
lamp winking and its spray) W1.FRAME 22,467 -> 22,689 a frame (+222),
V.HUD 14,984 -> 15,083 (+99; worst tenth 21.1k -> 18.8k), the frame
373.8k -> 373.5k (noise); `RRBFIT=corsair.vgl` (VIGIL's one line)
W1.FRAME 23,508 -> 23,314 (-194), R3D's lines 13,407 -> 13,351. Bytes:
FLT 22,127 -> 22,568 (+441), each VID build +256 (VIDH 9,105, VIDC 8,672,
VP 9,047; slot V 13 -> 14KB, derived), the cockpit composers +12 (LO) and
+80 (Hercules) of art, the game's disk 192 -> 193 of 354 clusters.

**A5 BUILT** (`RR_SIMVER` 36, `RR_ABI` 81; SPEC 12.7.14, 19.9.2, 19.10.3):
the block's `eheat` x 2, `eutil`, `eutim`, `etier` (385 bytes); the
enemies' FIT BY TIER - a table, class x tier, no draw (`rrship.ENEMY_TIERS`:
3.3's VIGIL at 2, SERPENTINE (for CULVERIN) at 4 and ROOK at 5, PALL at 3,
THRESHER from 6, the promoted rows' kin, WARDEN on the picket at 4), then the
tier rule; the enemy's fire reading HEAT (its lock), ARC (a turret's arc for
the cone) and PAIR (6.4; EMP and lock/turn were already its); ONE ACTIVE
UTILITY - MANTLE on the gunship from 4 and the frigate from 3, pressed by
the AI under a quarter shields; THE DROP - a kill's pod `LOOT_KILL | tier`,
holding one of the dead ship's weapons at 1 in 8 (tier 0) to 1 in 4 (tier
7), SCEPTRE at tier 5 up 1 in 32, worked out by SCR from the pod (no new
draw). INVENTED for the play test: every tuning and rack in ENEMY_TIERS,
which rows carry MANTLE, ROOK's enemy
damage 64. Not built: an enemy THISTLE or CALTROP (no fit carries them),
enemy PASSIVE utilities (8.7's BUCKLER, QUIVER), the enemy's guns drawn as
tracer dots (they draw the enemy's beam line). Measured (MartyPC CGA, `rrbench
run c` area 6, `RRBENEMY=0 RRBETIER=5`: a tier-5 fighter's VIGIL and
STARLING, A4's FLT against A5's): the two ticks 25,387 -> 25,102 a frame
(its VIGIL locks and rests), W1.FRAME 20,610 -> 20,582, the frame 328.4k ->
329.3k (noise). Bytes: FLT 22,568 -> 23,184 (+616; slot W1 25KB), SCR
18,963 -> 19,291 (+328: the drop and its 214 bytes of tables).

**A4's STN half and F1's station half BUILT** (SPEC 19.18, `RR_ABI` 62):
the PARTS rows by weapon and utility name with the upgrades, OUTFIT at a
station (12.3: upgrades bought and belonging, a weapon or utility fitted
from the hold for 10% / 25 CR, the old one into that cell, an upgraded one
an ARMOURY instance), REARM (racks and reserves at each weapon's round
price, flares), REFUEL (both tanks, jump fuel by the stocking rule) and
the market. Not built then: kits, parts swapped, the passives, the flight
flying the fitted record and fuel spent - the last two BUILT since
(`rrderive.inc`, `RR_ABI` 72, SPEC 12.7.13; F1 above).
