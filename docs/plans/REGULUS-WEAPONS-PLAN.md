# REGULUS RUN - weapons: a menu, mounts, upgrades and the balance frame

**Status (2026-12-07): PROPOSED, for the owner to pick from. Nothing here is
built and no contract is written.** Written against `RR_SIMVER` 23 and
`RR_ABI` 38 at `e94fb4bef` (Wave H2 of
[REGULUS-SHIPS-PLAN](REGULUS-SHIPS-PLAN.md)). The contract this plan would
amend is [../REGULUS-SPEC.md](../REGULUS-SPEC.md), cited `SPEC n`: 12.7 (the
weapons as they are), 19.2 (the stat block, power, armour, PIERCE), 19.3
(parts) and 19.4 (items). Where this plan and the SPEC differ, the SPEC is
right; the first wave of section 6 writes this plan's choices into it before
any guest code. The whole-game plan is [REGULUS-PLAN.md](REGULUS-PLAN.md).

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

`[x]` is the **recommended dozen** (twelve new weapons beside the three that
exist: fifteen in all). Kind: BEAM is hitscan on energy; GUN is hitscan on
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
| [ ] | 10 | **FOWLER** | scattergun | GUN | close, wide | ammo | buy |
| [x] | 11 | **WARDEN** | arc gun (self-aiming) | GUN | ATLAS answer A | ammo + mech: arc | fit: ATLAS; buy |
| [x] | 12 | **CULVERIN** | heavy slug thrower | BOLT | armour, heavy | ammo + split | loot |
| [ ] | 13 | **SERPENTINE** | plasma bolt | BOLT | shield strip | data (+ split) | buy |
| [ ] | 14 | **BOMBARD** | proximity shell | BOLT | ATLAS answer B | ammo + fuse | buy |
| [x] | 15 | **WISP** | marker dart | BOLT | sets up a kill | mech: mark | fit: LANTERN; buy |
| [ ] | 16 | **STARLING** | swarm rack (two at once) | MISSILE | swarm | mech: pair | buy |
| [x] | 17 | **ROOK** | heavy torpedo | MISSILE | armour, big targets | data (+ lock/turn) | loot |
| [x] | 18 | **PALL** | EMP missile | MISSILE | shield strip | mech: EMP | loot |
| [ ] | 19 | **BODKIN** | armour-piercing missile | MISSILE | armour | data (+ split) | buy |
| [ ] | 20 | **QUARREL** | dumb-fire rocket pod | MISSILE | quick, no lock | data (+ lock/turn) | buy |
| [x] | 21 | **CALTROP** | dropped mine | UTILITY | run and punish | mech: drop | fit: KITE; buy |
| [x] | 22 | **THISTLE** | flak / point defence | UTILITY | anti-missile | mech: point defence | fit: PILGRIM, ATLAS; buy |
| [ ] | 23 | **TALON** | tow beam | UTILITY | ATLAS answer C | mech: tow | loot |
| [ ] | 24 | **TUSK** | ram prow | UTILITY | heavy hulls | mech: ram | loot |
| [x] | 25 | **BASILISK** | the petrifying lance | BEAM | rare | mech: stun | RARE (chain 1) |
| [x] | 26 | **CORONA** | the crown discharge | BEAM | rare, all round | mech: nova | RARE (chain 2) |
| [ ] | 27 | **SCEPTRE** | the all-round turret beam | BEAM | rare, ATLAS's best | mech: arc | RARE (alternative) |
| [ ] | 28 | **LODESTONE** | the true-seeking missile | MISSILE | rare | mech: true | RARE (alternative) |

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

**The block has 14 bytes left.** The simulation block is 370 bytes and may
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
