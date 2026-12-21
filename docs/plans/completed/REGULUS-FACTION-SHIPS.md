# Regulus Run faction ships: prototype hulls for the owner to pick from

*Moved to completed/ 2026-12-18; what it leaves open - civil traffic (the civil rows' hook) and the WASP's pickets - is carried in [REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md)'s* Known NOT built.

Status: **WIRED (2026-12-08, `RR_ABI` 99, `RR_SIMVER` 42)** - eleven of
the hulls are props 38-48 in the PROPS part (SPEC 11.6.2), every hull is
a row of the enemy table, each faction picks its hulls from a ladder by
tier, and a shared hull spawns in its faction's livery (SPEC 11.6.3,
19.9.3, 19.9.4). The sections below are the PROPOSAL as it was written
before the wiring and are kept as the record; where a number differs the
SPEC is the authority. Every ladder is reachable since `GENVER` 4 (the
gate lane is the sector holder's, SPEC 19.9.4) - except in the 12% of
galaxies that leave a sector empty. Liveries 5 and 6 are settled against
rrfac's colours (SPEC 11.6.3). The scan text for the eleven hulls ships
in the SHIPS topic, with a ship's FACTION live (`RR_ABI` 102, SPEC
19.11.3; section 6). Still open: the civil rows have no traffic hook; a
scan's PILOT line is text; the five classes' hulls flying as enemies have
no scan. Original status: PROTOTYPES -
authored, proved, costed and pictured on 2026-12-08. The owner: *"And finally, new
enemy/encounter ships. Each faction needs at least 1 ship unique to it, and
then some other ships that they favor from our existing ship pool. Some
factions should have civilian ships, which we don't have many (purpose
built) hulls for."* Twelve hulls follow: at least one per faction slot, two
for the undecided sixth slot (one for each option), and six civilian hulls.
Nothing the game builds changes: no model id, no PROPS row, no enemy row,
no `RR_ABI` or `RR_SIMVER` step. Section 4 says what wiring them would
touch.

The universe is comic - "full of two-bit knockoffs" - so each hull parodies
a sci-fi archetype by its silhouette. None copies a real design or uses a
real name. The faction names are placeholders: a parallel piece of work
names the factions and writes their text. The hull names are working names
in the game's style (one word, like CUTTER, PICKET and FRIGATE).

## 0. Where they are and how they are checked

- **Sources:** `apps/regulus/models/proto/*.rrm`, one file a hull, in the
  same format as `models/ships/` (REGULUS-SHIPS-ART). `proto/` was chosen
  because each of the other model directories is read whole or by a fixed
  list:
  - `models/` is held equal to `RRMDL_*` by `t_regulus_model`;
  - `models/props/` is packed whole by `rrmodel.py props`;
  - `models/ships/` is named file by file by `rrmodel.PROP_IDS`, and
    `t_regulus_model` holds props/ plus ships/ equal to that list.
  Nothing in `make regulus`, `rrmodel.py --selfcheck` or the unit rows lists
  `proto/`.
- **Tool:** `tools/rrfactionart.py` (new) teaches `rrshipart` and `rrprops`
  where `proto/` is, then uses their own drawing, costing and sheets.
  - `--selfcheck` compiles every hull, which runs rrmodel's proofs: the
    budgets, the cull proof, hull separation and draw order. It holds each
    blob within R3D's 1,024-byte guest slot. It holds each hull's mean and
    worst cost at 1 km at or under the built-in gunship's on all three
    adapters.
  - `report` prints the cost table. `lineup`, `sheets`, `turn` and
    `turnaround` write the pictures. `packed` prints the PROPS part's growth
    if all twelve were appended.
- **Promotion** (when the owner picks): move the `.rrm` to `models/ships/`,
  then do the wiring in section 4.

```
python3 tools/rrfactionart.py --selfcheck
python3 tools/rrfactionart.py report
python3 tools/rrfactionart.py lineup --out build/regulus-proto/ships
python3 tools/rrfactionart.py sheets --out build/regulus-proto/ships     # rrprops' contact sheets
python3 tools/rrfactionart.py turn --out build/regulus-proto/ships       # rrprops' turntables + GIFs
python3 tools/rrfactionart.py turnaround --out build/regulus-proto/ships # rrshipart's turnarounds
python3 tools/rrfactionart.py packed
```

The pictures go under `build/regulus-proto/ships/` (gitignored, so none are
committed):

- `lineup_{cga,herc,vga}.png`: the twelve hulls, then the existing fighter,
  gunship, raider, cutter, picket and frigate, all at 1 km.
- `turnaround_<hull>.png`: the four poses by three levels, on all three
  adapters.
- `sheet_<hull>_<adapter>.png`: the props' contact sheet, with its own
  edge-on pose.
- `turn_<hull>_<adapter>.png` and `.gif`: the viewfinder turntable.

## 1. The hulls

Counts are hulls/faces/vertices/edges for each level. **Cost** is the props'
rule (REGULUS-PROPS 1): `19k + faces drawn x 5k + rows x 430`, at 1 km,
over the 48 poses, in thousands of cycles, mean/worst.

**The bar.** Each hull must cost no more than the gunship (Brick), the
dearest built-in ship. The gunship is 111/149 on CGA, 148/218 on Hercules
and 111/149 on VGA. The fighter (Dart) is 103/126, 133/169 and 103/126.
Every hull here is under the gunship on mean and worst on every adapter.

Six hulls go over the FIGHTER's worst pose. On CGA:

| hull | worst (CGA) | fighter's worst |
|---|---|---|
| warden | 141 | 126 |
| liner | 130 | 126 |
| jalopy | 127 | 126 |

On Hercules the warden is 183 against the fighter's 169. All six are still
under the gunship.

**Bytes** is the compiled blob: all three levels, as the PROPS part would
carry it.

**Readability** is judged from the line-ups and turnarounds:

- **good**: the silhouette names the hull with the colour off.
- **fair**: it reads, but one pose or one adapter is weak.

**Near faces.** Six hulls spend more near faces than the flyable classes'
18/30 budget (REGULUS-SHIPS-ART 1): prowler, warden, jalopy, liner, talon
and wasp, at 18-20 faces and 29-32 edges. All are inside rrmodel's own
limits (24 faces, 20 vertices, 32 edges). They are enemies and traffic,
never a player class, and their cost is what the bar holds.

| hull | slot | role | the knockoff, in one line | near h/f/v/e | mid | far | radius | bytes | CGA k | Herc k | VGA k | readability (CGA / Herc / VGA) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **bigbox** | 1 THE ORG | heavy | the assimilating cube is a flying big-box outlet: a dark cube under a red billboard, a glowing "OPEN 25 HRS" door | 3/16/20/30 | 2/8/12/16 | 1/6/8/12 | 17 | 567 | 91/109 | 115/139 | 91/109 | good / good / good (the only cube; the sign reads from behind) | **take** |
| **dropvan** | 1 THE ORG | civil: delivery van | the collective's last-mile courier, with the outlet's billboard on its roof | 3/16/20/30 | 2/11/14/21 | 1/6/8/12 | 14 | 607 | 80/97 | 97/119 | 80/97 | good / fair (box and cab close in tone) / good | **take** |
| **prowler** | 2 LANE GUARD | interceptor | the highway patrol car in space: a violet wedge under a red-and-blue light bar | 3/19/19/32 | 3/10/14/19 | 1/6/5/9 | 16 | 626 | 94/120 | 115/151 | 94/120 | good (magenta/cyan bar) / fair (the two bar halves are close in tone) / good | **take** (Hercules: a second pass could make the bar's halves `dark` and `glow`) |
| **warden** | 2 LANE GUARD | heavy cruiser | the federation explorer, rebadged as the toll authority's flagship ("to boldly ticket"): a hex saucer, a keel, two raised nacelles | 4/20/20/32 | 4/11/14/17 | 1/6/5/9 | 19 | 675 | 100/141 | 125/183 | 100/141 | good from the front and the top; side on a disc over a wedge / same / same | **take**; the mid saucer is a diamond, fair at 2.5 km |
| **jalopy** | 3 PIRATES | smuggler | the fastest hunk of junk: a patched flat disc (every top panel a different material), two forward prongs, a cockpit tube on one side | 4/19/19/30 | 3/11/13/18 | 1/6/6/10 | 16 | 643 | 88/127 | 106/161 | 88/127 | good from above / good from above, thin edge-on / good | **needs another pass**: side on it is a thin wedge, and the cab is small at 1 km |
| **mattock** | 4 GORSE CO | civil: mining tug | the B-movie mole machine: a hazard-striped drill bit on a green cab, a fat engine block behind | 3/17/17/28 | 2/11/9/16 | 1/5/5/8 | 17 | 568 | 95/110 | 120/143 | 95/110 | good / good (the glow scanlines make the stripes) / good | **take** |
| **skip** | 4 GORSE CO | civil: ore hauler | a builder's skip that flies: an open green bucket heaped with grey ore, pushed by a little tug | 3/17/19/30 | 2/10/12/18 | 1/6/5/9 | 18 | 577 | 94/122 | 119/161 | 94/122 | good (wider at the rim than the floor) / fair (ore and bucket close) / good | **take** |
| **jerrycan** | 4 GORSE CO | civil: fuel tanker | the road tanker: one long hexagonal tank, red FLAMMABLE flanks, a stubby glass cab, a glowing hex stern | 2/13/18/27 | 1/8/12/18 | 1/6/8/12 | 16 | 513 | 81/102 | 101/129 | 81/102 | good (red stripes along the tube) / good / good | **take**; the cheapest hull, and the TANKER that WEAPONS-PLAN 12.2 needs |
| **liner** | 5 MERIDIAN | civil: cruise liner | the cruise ship somebody launched into orbit, funnel and all: a boat hull, a glass deckhouse, one raked red funnel | 3/18/19/31 | 2/11/13/20 | 1/6/5/9 | 16 | 602 | 98/130 | 125/169 | 98/130 | good (a boat from the side) / good / good | **take** |
| **bulker** | 5 MERIDIAN | civil: bulk trader | the space trucker's rig where the cargo IS the ship: one huge red container, a tiny glass cab, an engine bar | 3/16/20/30 | 2/11/14/21 | 1/6/8/12 | 17 | 607 | 87/103 | 108/128 | 87/103 | good / fair (one big box: it is the silhouette) / good | **take** (replaces the `freighter` prop as MERIDIAN's trader) |
| **talon** | 6a warriors | warship | the honour-bound raptor: a beaked head on a long neck, wings swept down to talon tips, bone and blood | 4/19/18/29 | 4/12/14/18 | 1/6/5/9 | 18 | 665 | 92/113 | 115/148 | 92/113 | good head-on (an M) and from above (a cross); thin at 3/4 / fair / good | **option** (slot 6a) |
| **wasp** | 6b drones | drone mother | the machine uprising's hive, drawn as what spawns the swarm: a yellow-and-black striped abdomen, a sting, the PICKET's red eye, cyan wings | 4/20/18/30 | 3/12/12/18 | 1/6/5/9 | 18 | 648 | 102/121 | 129/156 | 102/121 | good / good (striped) / good | **option** (slot 6b) |

**Distinct from every existing hull.** In the line-ups, each new hull's
silhouette is one that no shipped hull has:

| hull | silhouette | the nearest shipped hull, and the difference |
|---|---|---|
| bigbox | a cube | - |
| dropvan | a brick with a wedge nose and a roof sign | - |
| prowler | a wedge with a crossbar | the lancer's delta: the lancer has no bar |
| warden | a disc on a stalk | - |
| jalopy | a disc with a fork | the warden's saucer: the jalopy is wider and flatter, has no nacelles, and has a cab |
| mattock | a drill | - |
| skip | a bucket | - |
| jerrycan | a tube | - |
| liner | a boat | - |
| bulker | a long box | the freighter prop's two blocks: the bulker is one block, half again the length |
| talon | a forward-drooping bird | the frigate's swept-back stern wings |
| wasp | an insect with a V of wings | the picket's Y |

**Colours.** The civil hulls have no fins. The style guide's colours hold:

| faction | colours |
|---|---|
| THE ORG | dark and steel, red and glow ("sale" yellow) |
| LANE GUARD | violet, dark and red |
| GORSE CO | green and glow |
| MERIDIAN | hull and steel, red trim |
| PIRATES | mismatched patches, dark prongs, red |
| warriors | dust and red ("bone and blood") |
| drones | glow and night |

**CGA white-out and Hercules tone.** These were handled as REGULUS-PROPS 3
says:

- Big faces use `dark`, `steel` or `night` rather than `hull`. bigbox's
  first pass painted its flanks `hull`, and the cube went solid white on
  all three adapters. The fix was dark flanks and a steel roof.
- Red sits beside the lit faces: jerrycan's flanks, bulker's sides,
  dropvan's cab, and liner's hull side.
- Neighbouring faces differ in brightness for Hercules: glow against night
  stripes on the mattock and wasp; dark against steel on bigbox.

**First-pass faults the pictures found** (all fixed):

- jalopy was a near-invisible sliver head-on: its apex was raised from 3 to
  5, and its underside changed from `night` (black on black) to `dark`.
- warden's saucer was edge-on from the front: its dome was raised, and its
  nacelles thickened.
- talon's wings floated clear of its body: the body was widened.

## 2. The faction ship table (a proposal)

The tiers are the node's danger tier, 0..7 (rrgal `TIERS`).

**The existing pool:**

- R3D's three built-ins: fighter (Dart), gunship (Brick) and raider
  (Pincer).
- The enemy-only hulls of REGULUS-SHIPS-ART: cutter, picket and frigate.
- The props: lancer, corvette and freighter.
- The eight flyable classes: WREN, KITE, CORSAIR, MASTIFF, PILGRIM, ATLAS,
  LANTERN and MAGPIE. KITE, CORSAIR and MASTIFF are the raider, fighter and
  gunship hulls.

**New** marks a hull from this plan.

| slot | tier 0-2 | tier 3-4 | tier 5-7 | unique (new) | civilian |
|---|---|---|---|---|---|
| 1 THE ORG | dropvan in pairs (civil, "delivery"), fighter on a lapsed-loyalty escort | lancer escorts, a **bigbox** at a station or a lane mouth | **bigbox** with two lancers; corvette | bigbox, dropvan | dropvan |
| 2 LANE GUARD | **prowler** alone (a toll stop), picket | prowler + picket, frigate (today's promotion) | **warden** with a frigate or two prowlers; corvette | prowler, warden | - (the law has no civilians; a toll stop is its own encounter) |
| 3 PIRATES | raider (KITE), fighter (CORSAIR) | cutter (today's promotion), **jalopy** | jalopy + cutter, gunship (MASTIFF), MAGPIE hulls (salvage crews) | jalopy | - |
| 4 GORSE CO | **skip**, **mattock** (civil), WREN hulls | skip with a mattock, PILGRIM | ATLAS, **jerrycan**, the gunship as a company guard | mattock, skip, jerrycan | all three, and the jerrycan is the tanker of WEAPONS-PLAN 12.2 |
| 5 MERIDIAN | **liner**, PILGRIM, the freighter prop | **bulker**, ATLAS, a corvette escort hired from the guard | bulker with two lancers; LANTERN scouts | liner, bulker | liner, bulker (and the freighter prop as small traffic) |
| 6a warriors | talon alone (a duel) | talon pairs | talon + gunship | talon | - |
| 6b drones | picket swarms | picket + **wasp** | wasp + picket swarm, frigate hulls (captured) | wasp | - |

**What a civilian does when it is met or interdicted** (a hook for the
encounters phase; a proposal only):

| hull | behaviour |
|---|---|
| dropvan | HAILS with a coupon (a discount at the next ORG station) and flees if it is fired on. Killing one angers THE ORG. |
| mattock | Hails "claim in progress" and does not flee. It rams a ship that comes within 1 km. |
| skip | Flees. Killed, it drops ORE in quantity (the field's loot, 12.10). |
| jerrycan | The STRANDED rescue of WEAPONS-PLAN 12.2. It TRADES fuel at a premium price, flees otherwise, and when killed BURNS (an area hazard: a joke that hurts). |
| liner | HAILS with "a complaint" and flees. Its pursuit calls the LANE GUARD (a prowler arrives after a delay). Killing one is the worst crime on the board. |
| bulker | TRADES its cargo in bulk at a discount. It flees slowly, the slowest hull, and drops pods. |

## 3. Proposed enemy-table rows (EVERY NUMBER INVENTED)

These are in 19.9.1's terms, at tier 0, before the tier rule. The model id
assumes the hulls are appended to PROPS from 38. A civil row uses the
civil rows' profile (the raider's AI, which flees below half hull,
`rrsim._civil`).

| row | hull (id) | speed | accel | turn (duty) | shield | hull | armour | mounts | flares | hit r | AI | fit by tier (19.9.2's style) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11 bigbox | 38 | 1500 | 16 | `92` 64 | 380 | 420 | 48 | bolt 20 / missile x3 | 4 | 30 | 1 | t4 alt ROOK, t5 MANTLE |
| 12 dropvan | 39 | 2600 | 32 | `B6` 107 | 120 | 140 | 8 | beam 3 / - | 1 | 22 | civil | - |
| 13 prowler | 40 | 3700 | 64 | `FF` 171 | 200 | 140 | 16 | beam 6 / bolt 14 | 2 | 18 | 0 | t3 gun VIGIL, t5 alt STARLING |
| 14 warden | 41 | 1900 | 22 | `92` 64 | 400 | 360 | 40 | bolt 22 / missile x3 | 4 | 30 | 1 | t5 alt ROOK, t6 gun THRESHER, MANTLE from t4 |
| 15 jalopy | 42 | 3500 | 60 | `EE` 128 | 170 | 200 | 16 | bolt 16 / missile x2 | 4 | 22 | 2 | t4 gun VIGIL, t6 alt PALL |
| 16 mattock | 43 | 2200 | 28 | `B6` 107 | 160 | 300 | 48 | beam 8 (the drill) / - | 1 | 22 | civil | - |
| 17 skip | 44 | 1800 | 18 | `92` 64 | 140 | 280 | 32 | - / - | 0 | 26 | civil | - |
| 18 jerrycan | 45 | 2000 | 20 | `92` 64 | 160 | 220 | 16 | - / - | 2 | 24 | civil | - |
| 19 liner | 46 | 2400 | 24 | `92` 64 | 300 | 260 | 8 | - / - | 3 | 26 | civil | - |
| 20 bulker | 47 | 1400 | 14 | `92` 64 | 220 | 400 | 24 | beam 3 / - | 2 | 30 | civil | - |
| 21 talon | 48 | 3300 | 52 | `EE` 128 | 220 | 200 | 24 | bolt 18 / missile x2 | 2 | 24 | 0 | t3 gun SERPENTINE, t6 alt STARLING |
| 22 wasp | 49 | 2300 | 30 | `B6` 107 | 300 | 300 | 32 | beam 5 / missile x4 (the "drones") | 3 | 28 | 1 | t4 alt rack 6; later its kill spawns two pickets |

**Promotion rows** (`ENEMY_UP`): these extend today's three, still taken
with no draw.

| faction | row | from tier | becomes |
|---|---|---|---|
| LANE GUARD | fighter | 1 | PROWLER (the picket moves to tier 3) |
| LANE GUARD | gunship | 5 | WARDEN (the frigate keeps tiers 3-4) |
| PIRATES | raider | 3 | JALOPY |

A new faction id (5 THE ORG, 6 the sixth) would each need its own rows.

## 4. What wiring would touch

1. **Model ids and PROPS.** Add `38: bigbox ... 49: wasp` to
   `rrmodel.PROP_IDS`, move the chosen `.rrm` files to `models/ships/`, and
   update `t_regulus_model`'s directory check and `RRP_NSHIP`. The
   `rrprops`/`rrshipart` catalogue lists would follow.

2. **Room in MODELS: all twelve do not fit today.** The PROPS part is 13,062
   bytes in `RRP_KB` 15 (15,360). That leaves **2,298 bytes, about three
   hulls**. All twelve add **7,298 bytes of blobs plus 96 bytes of
   directory, 7,394 bytes raw**. Wiring all of them means:
   - `RRP_KB` 15 -> 21;
   - `RR_MODELS_KB` 37 -> 43 (the art buffer sits after the PROPS room);
   - a launch claim 6KB larger (REGULUS-SPEC 2; rrbudget).

   The alternative is a per-faction swap: only the current sector's
   factions' hulls are read at the door. That is a loader change, and it
   is the better answer if more factions follow.

   Picking three or four of the twelve fits without growing MODELS. The
   jerrycan (513), bigbox (567) and mattock (568) are the cheapest.

3. **Disk.** The PROPS part packed (`os88lz` lz4) grows from 8,374 to
   12,468 bytes: **+4,094 bytes, about 4 KB clusters** on the 360KB Regulus
   disk.

4. **The guest slot.** Every blob fits the 1,024-byte slot; the largest is
   675 (warden). The one-slot rule (19.9) still binds. A civilian ship met
   beside a prop station, which is traffic, needs the second guest slot
   that 19.9 recommends (about 1KB of R3D bss and 150 bytes of code in each
   build).

5. **The enemy table.** These touch `rrsim.SHIP_NAMES`, `ENEMY_N` and
   `_civil`, and the matching FLT and SHL tables:
   - `rrship.ENEMIES`, `ENEMY_FITS`, `ENEMY_TIERS` and `ENEMY_UTIL`;
   - `rrsim.ENEMY_UP` and FLT's `fs_eup` (`FUP_NFAC` grows with new
     factions);
   - FLT's `fs_eship*` (rows 11-22) and SHL's copy for its bars;
   - SETUP's ENEMY row (`FS_NENEMY`);
   - `rrnav.FACTIONS` and `pilot_for` for new factions;
   - the generator's traffic and encounter tables, once traffic is built.

6. **Version steps.**
   - **`RR_ABI`** steps for `RRP_KB`, `RR_MODELS_KB`, `RRP_NSHIP` and the
     FLT/SHL table sizes.
   - **`RR_SIMVER`** steps for the new rows and promotion thresholds. As at
     `RR_SIMVER` 26, every `tests/regulus/*.rrc` header is rewritten. A
     body moves only if a promotion it crosses changed: moving the LANE
     GUARD fighter's promotion to tier 1 changes SETUP's SYS (tier 1)
     recordings.

7. **The tanker.** WEAPONS-PLAN 12.2's TANKER uses the `freighter` prop as
   its model 9 local object. The jerrycan would replace it with one id in
   the tanker's row and no other change.

8. **Measuring.** On wiring, each hull gets an `rrbench` row on MartyPC, as
   19.9.1's table does. The prediction here is the props' rule, which tracked
   the measured `r3.mesh` within about 15% for the shipped hulls.

## 5. What is not settled

- **Faction names and slot 6** belong to the owner and the parallel naming
  work. The talon and wasp are one hull for each option of slot 6; the
  other can be dropped or kept as a rare encounter.
- **Hull names** are working names. `jerrycan` was chosen over `bowser`,
  which is also a well-known game character's name.
- **Size.** Every model shares one range scale, so the liner and bulker are
  the same lattice size as a fighter (radius 16-17). The same holds for the
  freighter prop and ATLAS (REGULUS-PROPS 4). A liner that should look
  bigger than a fighter needs the BIG flag outside the dock, which is a
  renderer change.
- **The flyable classes' near budget** (18 faces / 30 edges) is exceeded by
  six hulls by one or two faces. These are not player classes. If the
  owner wants the stricter budget, the second guest slot or the warden's
  mid saucer are where to trim.

## 6. The scan text for the eleven hulls (SHIPPED, `RR_ABI` 102)

**Shipped by the topic route** (REGULUS-SPEC 19.11.3): these blocks are in
`scantext.txt` and every ship's scan is now SHIPS' `SCAN` entry, read out
of the topic store by `RRSV_TENTRY`; the FACTION line is live (the faction
flying the hull). What follows is the record of why the TEXT part could not
take them.

Plain text in `scantext.txt`'s format, the stats off the enemy table
(SPEC 19.9.3; a speed is `speed_max` x 0.0875, to 5 m/s, as the fighter's
270). **It does not fit**: the TEXT part has 307 bytes free and these pack
to 1,737 (the five military hulls to 935) - SPEC 19.9.4 names the two
ways to make room. Shipping it is: these blocks into
`apps/regulus/art/scantext.txt`, and `rrtext.SHIPS` gains
`BIGBOX` 38 ... `BULKER` 48 (the PROPS ids).

```
ship BIGBOX
class     BIGBOX, HEAVY
faction   THE ORG
hull      420
shield    380
weapons   HEAVY BOLT GUN, 3 MISSILES, 4 FLARES
speed     130 M/S
threat    SEVERE
desc      A FREIGHTER'S BOX HULL WITH GUNS BOLTED ON. SLOW, HEAVILY
desc      ARMOURED AND HARD TO WEAR DOWN. STAY OUT OF ITS ARC.

ship PROWLER
class     PROWLER, LIGHT
faction   THE FEDS
hull      140
shield    200
weapons   BEAM, BOLT GUN, 2 FLARES
speed     320 M/S
threat    MODERATE
desc      A FAST PATROL INTERCEPTOR WITH A LIGHT BAR ON ITS SPINE. QUICK
desc      TO CLOSE, THIN IN THE HULL.

ship WARDEN
class     WARDEN, HEAVY
faction   THE FEDS
hull      360
shield    400
weapons   HEAVY BOLT GUN, 3 MISSILES, 4 FLARES
speed     165 M/S
threat    SEVERE
desc      A SAUCER ON TWIN NACELLES: THE FEEDERATION'S HEAVY ESCORT.
desc      THICK SHIELDS AND ARMOUR. AVOID A LONG EXCHANGE.

ship JALOPY
class     JALOPY, HEAVY
faction   SCALLYWAGS
hull      200
shield    170
weapons   BOLT GUN, 2 MISSILES, 4 FLARES
speed     305 M/S
threat    HIGH
desc      A DISC HULL ASSEMBLED FROM SALVAGE. FASTER THAN IT LOOKS AND
desc      CARRIES MORE FLARES THAN MOST.

ship TALON
class     TALON, MEDIUM
faction   THE KLANG
hull      200
shield    220
weapons   BOLT GUN, 2 MISSILES, 2 FLARES
speed     285 M/S
threat    HIGH
desc      A FORWARD-SWEPT WARSHIP THAT PRESSES ITS ATTACKS. EXPECT IT TO
desc      COME STRAIGHT IN.

ship DROPVAN
class     DROPVAN, CIVIL
faction   THE ORG
hull      140
shield    120
weapons   BEAM, BOLT GUN, 1 FLARE
speed     225 M/S
threat    LOW
desc      A DELIVERY VAN ON A FIXED ROUTE. LIGHTLY ARMED FOR ITS OWN
desc      DEFENCE.

ship MATTOCK
class     MATTOCK, CIVIL
faction   GORSE CO
hull      300
shield    160
weapons   BEAM, BOLT GUN, 1 FLARE
speed     190 M/S
threat    LOW
desc      A MINING TUG. ITS HULL IS BUILT FOR ROCK, NOT FOR A FIGHT.

ship SKIP
class     SKIP, CIVIL
faction   GORSE CO
hull      280
shield    140
weapons   BEAM, BOLT GUN
speed     155 M/S
threat    LOW
desc      AN ORE HAULER. SLOW AND HEAVY WHEN LADEN.

ship JERRYCAN
class     JERRYCAN, CIVIL
faction   GORSE CO
hull      220
shield    160
weapons   BEAM, BOLT GUN, 2 FLARES
speed     175 M/S
threat    LOW
desc      A FUEL TANKER. DO NOT FIGHT NEAR ITS TANKS.

ship LINER
class     LINER, CIVIL
faction   MERIDIAN
hull      260
shield    300
weapons   BEAM, BOLT GUN, 3 FLARES
speed     210 M/S
threat    LOW
desc      A PASSENGER LINER ON THE GUILD'S ROUTES. WELL SHIELDED,
desc      LIGHTLY ARMED.

ship BULKER
class     BULKER, CIVIL
faction   MERIDIAN
hull      400
shield    220
weapons   BEAM, BOLT GUN, 2 FLARES
speed     120 M/S
threat    LOW
desc      A BULK FREIGHTER. THE SLOWEST HULL IN THE LANES.
```

A shared hull's entry (the fighter's, the gunship's) named ONE faction in
its `faction` field - text, not LIVE - so a liveried fighter of THE ORG
scanned as THE FEDS'. **Since `RR_ABI` 102 the field is LIVE** (SCR's
`nv_live`: the livery's faction, else the pilot's). Still text: the PILOT
line (KRAG on the gunship); the five classes' hulls flying as enemies
have no scan.

