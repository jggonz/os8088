# Regulus Run ship art: the flyable hulls, the enemy hulls and the hold outlines

*Moved to completed/ 2026-12-18; what it leaves open - the player livery (Q62) - is carried in [REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md)'s* Known NOT built.

Status: **models authored and proved, and WIRED** (authored 2026-12-07,
wave H-art of [REGULUS-SHIPS-PLAN](../REGULUS-SHIPS-PLAN.md), story H-S27;
wired the same day, `RR_ABI` 58 / `RR_SIMVER` 26: PROPS ids 30-37 in
`rrmodel.PROP_IDS`, REGULUS-SPEC 11.6.1 and 19.9.1). The `.rrm` sources are
in `apps/regulus/models/ships/`; the five new classes fly their own hulls,
CUTTER, PICKET and FRIGATE fly as enemies, and the hold's outlines and masks
are drawn by STN (REGULUS-SPEC 19.14). `rrmodel.py --selfcheck` compiles
and proves them with the shipped models and props; `rrshipart.py
--selfcheck` holds them to the flyable ships' budgets and the station's
ceiling, and proves the hold masks inside the outlines. *Before the wiring*
no model id, PROPS row, part or table named them, and the build and its
gates did not see them - the sections below were written then and describe
the art, which has not changed.

The class names are the owner's (2026-12-07): WREN, KITE, CORSAIR,
MASTIFF, PILGRIM and ATLAS (REGULUS-SHIPS-PLAN 3.1 called three of them
HALBERD, DROVER and CARAVEL before the owner's answer; SHIPS-PLAN 8 records
it). **LANTERN and MAGPIE are in this phase too** (the owner, 2026-12-07:
"no reason not to have all we plan to in"): their sketches were finished
into flyable hulls in a second pass (section 1.1), with masks proved; all
eight are `rrshipart.CLASSES` since H2 gave ids 6 and 7 their stats (the
separate `LATER` list is gone). Still open for this art: a player livery
(KITE and CORSAIR wear the pirates' colours;
[REGULUS-OPEN-QUESTIONS.md](../REGULUS-OPEN-QUESTIONS.md) Q62).

## 1. The hulls

Counts are hulls/faces/vertices/edges per level. **Cost** is the props'
rule (REGULUS-PROPS 1: `19k + faces drawn x 5k + rows x 430`), at 1 km
over the 48 poses, in thousands of cycles, mean/worst. The ceiling is the
built-in station's worst pose at the dock: about 160k on CGA (229k on
Hercules, 173k on VGA; REGULUS-SPEC 17.9.4-17.9.5). The budget is the
existing flyable ships': at most 18 near faces (the corvette's) and 30
edges (rrmodel's hard limits are 24/12/6 faces, 20 vertices, 32 edges).

| model | role | near | mid | far | radius | bytes | CGA | Herc | VGA | worst / ceiling (CGA) |
|---|---|---|---|---|---|---|---|---|---|---|
| **wren** | WREN, the starter (new) | 4/18/20/30 | 3/10/14/18 | 1/6/8/12 | 15 | 643 | 92/107 | 114/139 | 92/107 | 67% |
| **pilgrim** | PILGRIM, cargo runner (new; pods raised, 1.1) | 4/18/20/30 | 2/10/12/18 | 1/6/8/12 | 20 | 624 | 97/133 | 122/175 | 97/133 | 83% |
| **atlas** | ATLAS, freighter (new) | 3/16/20/30 | 2/12/16/24 | 1/6/8/12 | 20 | 627 | 88/109 | 110/138 | 88/109 | 68% |
| **cutter** | enemy: pirate cutter | 4/16/16/24 | 2/8/8/12 | 1/6/5/9 | 20 | 529 | 90/115 | 112/148 | 90/115 | 72% |
| **picket** | enemy: drone interceptor | 4/14/18/24 | 4/12/17/21 | 1/4/4/6 | 16 | 605 | 79/93 | 100/121 | 79/93 | 58% |
| **frigate** | enemy: lane-guard patrol frigate | 4/18/20/30 | 3/10/14/18 | 1/4/4/6 | 21 | 603 | 103/127 | 131/172 | 103/127 | 79% |
| **lantern** | LANTERN, sensor scout (new) | 3/18/17/30 | 3/11/16/21 | 1/6/5/9 | 17 | 618 | 90/140 | 110/176 | 90/140 | 87% |
| **magpie** | MAGPIE, salvager (new) | 3/16/20/30 | 2/10/12/18 | 1/6/8/12 | 18 | 587 | 95/124 | 123/168 | 95/124 | 77% |
| raider | KITE (R3D's own, unchanged) | 3/16/14/24 | 3/12/12/18 | 1/6/5/9 | 17 | 571 | 91/116 | 114/144 | 91/116 | 73% |
| fighter | CORSAIR (R3D's own, unchanged) | 3/17/13/26 | 3/12/12/18 | 1/5/5/8 | 19 | 574 | 103/126 | 133/169 | 103/126 | 79% |
| gunship | MASTIFF (R3D's own, unchanged) | 3/16/20/30 | 3/12/16/22 | 1/6/8/12 | 20 | 636 | 111/149 | 148/218 | 111/149 | 93% |
| corvette | prop 28 (judged below) | 4/18/20/30 | 2/10/12/18 | 1/5/6/9 | 18 | 604 | 95/134 | 119/173 | 95/134 | 83% |
| freighter | prop 26 (judged below) | 3/14/20/30 | 2/10/14/21 | 1/6/8/12 | 16 | 572 | 81/101 | 101/128 | 81/101 | 63% |

Every new hull is under the gunship's worst on every adapter and under the
station's ceiling; every blob fits R3D's 1KB guest slot.

What each is meant to read as (the source's own comment says more):

- **WREN**: a STUB. The smallest flyable hull: a blunt box with a glass
  front and a glass canopy, one fat engine filling the stern, two short
  straight wings with bent-down tips. Scrappy: the starboard wing is a red
  replacement panel, the port one bare grey - the only odd-painted ship.
- **PILGRIM**: a PICKUP. A fighter's glass nose on a square cargo box with
  red flanks, two engine pods slung out wide past the stern.
- **ATLAS**: a BARGE. The widest hull: a full-width slab with red flanks, a
  bridge tower standing on its stern whose back is the engine, a small
  glass nose. From above a near-rectangle, which is what a 28-32 cell hold
  wants.
- **CUTTER** (pirate): a SHARK FIN. A low dark diamond-section dart under
  one tall red blade, two short swept steel blades at the stern. The only
  hull taller than wide from behind.
- **PICKET** (automated interceptor): a Y. A small steel core with a red
  sensor eye for a nose, no glass, and three violet vanes radiating up,
  down-left and down-right: a three-pointed star head-on and from behind.
- **FRIGATE** (lane guard): a long violet spine the full length of the
  lattice, a dark bridge tower, broad wings swept out and down at the
  STERN - widest behind, where the corvette is widest in front.
- **LANTERN** (sensor scout): ALL EYES. A slim three-sided needle whose
  whole nose is glass, a thin solid mast on its back, and on the mast a
  big hexagonal dish (16 wide, the widest thing on the ship) tipped
  forward and up 27 degrees, glass in front. Head-on a dish over a glass
  dart; from behind a dish on a stick over one small engine. Fragile:
  nothing but the needle has depth. Not a KITE: the KITE is a flat wide
  diamond with two claws and a hump, and has no mast and no disc.
- **MAGPIE** (salvager): a WORKING SHIP. The only hull widest at the very
  nose: a flared scoop whose open mouth is black (it swallows pods and
  debris), on a box whose belly hangs below everything (the hold), and
  ONE red crane jib rising off the starboard back and reaching forward
  over the scoop. The only lopsided hull, so the jib reads from every
  side; from behind a box with an arm, which no other ship is.

### 1.1 The second pass (2026-12-07): LANTERN, MAGPIE, and PILGRIM's pods

- **LANTERN** spends the whole budget at the near level (18 faces, 30
  edges): the dish is a shallow pyramid (7 faces) so it never draws as a
  line, and the mast is a thin solid (4 faces) because a flat mast on the
  centre plane draws nothing head-on and left the dish floating. The mid
  level keeps the needle and a flat dish and mast (11 faces); the far
  level is one wedge whose tall back stands for the dish. Its worst pose
  (87% of the ceiling on CGA, 176k of Hercules's 229k) is the big dish
  seen face-on.
- **MAGPIE**: body, scoop and jib, 16 faces / 20 vertices / 30 edges.
  The jib had to stand on the body's top plane (y = 3) with the scoop's
  mouth no higher than that plane, or no plane separates the three hulls
  (the jib reaches over the scoop). The first jib was a needle and read
  as a stray line; a wide base (5 x 10) made it an arm. Mid: the scoop
  and box as one flared hull plus the jib (10 faces); far: the flared box.
- **PILGRIM's far pod** (the weak spot noted below): the pods hung level
  with the box, so from the rear three-quarter the far one sat entirely
  behind it - one glowing engine where there are two. Both pods were
  raised onto the box's shoulders (top y 3 -> 6) and moved one unit
  aft; the far pod now stands clear of the box's top edge with its own
  glowing stern. Same counts, same mask (`001F3F1Fh`), radius 18 -> 20
  (the ATLAS's and MASTIFF's), worst cost 134k -> 133k
  (`pilgrim_pods.png`).
- **MASTIFF's mid plate: proposed, not changed** (`mastiff_mid_proposal.png`).
  The mid level's horizontal plate is exactly edge-on at level flight,
  so level head-on and level from behind the gunship at 2.5 km draws as
  two disconnected pods. The proposal tilts the plate 24 degrees (front
  edge y 0 -> -3, rear 0 -> 4): same 12 faces / 16 vertices, mid worst
  112k -> 111k (CGA), 168k -> 165k (Hercules), and level head-on and
  from behind it draws the H's bar. It is confined to the mid level, but
  the gunship is R3D's own model with exact-frame pins, and
  `rrexact.py` needs MartyPC, so this pass left `gunship.rrm` alone.

## 2. Corvette and freighter as flyable classes: replaced

A flyable class is seen from behind and all round at fight ranges (and
as an enemy, once the classes fly as enemies). Judged off their sheets
(`turnaround_corvette.png`, `turnaround_freighter.png`):

- **corvette -> not PILGRIM.** It reads as a WARSHIP: violet/guard
  colours, a red hammerhead prow and two nacelles. From the rear
  three-quarter it is a grey tube with a yellow end, the hammerhead
  nearly gone. Nothing in it says cargo. It is a good guard enemy as it
  is; PILGRIM gets its own hull (`pilgrim.rrm`).
- **freighter -> not ATLAS.** It does read as a trader, but it is radius
  16 - smaller on the lattice than the Mastiff (20), since every ship
  shares one range scale (REGULUS-PROPS 4) - and from behind it is one
  grey box with an orange end. The largest-cargo class should be the
  bulkiest ship flying, and its plan view should hold the biggest hold.
  ATLAS gets its own hull (`atlas.rrm`, radius 20, full lattice width).
  The prop stays what it was: civil traffic.

## 2.1 The faction hulls beside these (2026-12-08)

Eleven more hulls joined `models/ships/` from the faction prototypes
([REGULUS-FACTION-SHIPS](REGULUS-FACTION-SHIPS.md)), as props 38-48
(REGULUS-SPEC 11.6.2):

| hull | faction | role | flown |
|---|---|---|---|
| bigbox | THE ORG | heavy carrier | enemy |
| prowler | THE FEEDERATION | patrol interceptor | enemy |
| warden | THE FEEDERATION | heavy | enemy |
| jalopy | SCALLYWAGS LOCAL 9 | heavy | enemy |
| talon | THE KLANG | fighter | enemy |
| dropvan | THE ORG | courier | civil (reserved) |
| mattock, skip, jerrycan | GORSE CO | miner, hauler, tanker | civil (reserved) |
| liner, bulker | THE MERIDIAN GUILD | passenger, freight | civil (reserved) |

None is a flyable class, so they carry no hold outline. `rrshipart`'s
proofs and pictures still cover this document's eight;
`tools/rrfactionart.py` covers the eleven (and draws every hull in every
livery, REGULUS-SPEC 11.6.3).

## 3. The hold outlines and masks

`tools/rrshipart.py outline` turns each class's near level into its plan
view (each convex hull's plan is a convex polygon; the outline is their
union, nose right) and lays the hold over it:

- **The plan's contract** (REGULUS-SHIPS-PLAN 4.3): integer polygons in a
  64 x 32 lattice, at most 48 segments (the six use 10-13). But a 2:1
  lattice scaled to the cockpit's grid area stretches a hull by 35% on CGA
  and 55% on Hercules, because the areas are not 2:1 physically. So the
  tool also emits, **per adapter, polygons in the grid area's own pixels**
  with the pixel aspect corrected and clipped to the area, and the 1-bit
  mask they fill. Recommendation for H0: store per-adapter polygons, or a
  lattice in physical units, rather than one 64 x 32 lattice.
- **The grid area** is the concept art's cockpit layout A: 185 x 104 on
  CGA and VGA, 320 x 160 on Hercules.
- **A legible cell** is 24 x 18 inside a one-pixel frame (three 8x8 glyphs
  across; an 8x8 icon over a small-font label: the concept's 7 x 4 cell).
- **The mask** is the class's cells on the 8 x 4 lattice (bit row x 8 +
  col) as a sub-lattice from (0, 0). The tool picks the largest pitch and
  least zoom (the hull scaled up behind its hold and clipped by the area,
  as the concept's freighter is) where every cell is at least 80% inside
  the outline on CGA, then proves a layout exists on Hercules and VGA too.

| class | lattice | cells | mask dd | 8 x 4 rows | CGA/VGA layout | Hercules layout |
|---|---|---|---|---|---|---|
| WREN | 3 x 2 | 6 | `00000707h` | `###.....` x2 | zoom 1.60, cells 32x29 | zoom 1.60, 64x45 |
| KITE | 2 x 2 | 3 | `00000103h` | `##......`, `#.......` | 1.60, 32x29 | 1.60, 64x45 |
| CORSAIR | 2 x 2 | 4 | `00000303h` | `##......` x2 | 1.60, 28x25 | 1.60, 56x39 |
| MASTIFF | 3 x 2 | 6 | `00000707h` | `###.....` x2 | 1.55, 32x29 | 1.55, 64x45 |
| PILGRIM | 6 x 3 | 16 | `001F3F1Fh` | `#####...`, `######..`, `#####...` | 1.50, 27x30 | 1.60, 47x47 |
| ATLAS | 7 x 4 | 28 | `7F7F7F7Fh` | `#######.` x4 | 1.90, 25x20 | 1.50, 36x31 |
| LANTERN | 2 x 2 | 4 | `00000303h` | `##......` x2 | 1.60, 36x33 | 1.40, 56x39 |
| MAGPIE | 4 x 3 | 12 | `000F0F0Fh` | `####....` x3 | 1.50, 28x23 | 1.50, 47x31 |

(PILGRIM's CGA layout is now 1.50, 25x27 with its raised pods; the mask
is unchanged.) LANTERN's proposed 4 fit at the largest cells of any class
(the needle with the dish across it zoomed 1.6, clipped at the stern).
MAGPIE's proposed 10-12 all fit; the full 12 is a 4 x 3 rectangle, the
belly hold under the box, at 28 x 23 on CGA. If its stats settle lower:
11 is the same lattice less one corner (32 x 27), 10 a 5 x 2 strip
(36 x 37, `00001F1Fh`) or 4 x 3 less two (36 x 30).
**The largest legible lattice per adapter:**

- **CGA and VGA: 7 x 5** (35 cells at 25 x 19, the hull zoomed 2.05). Inside the plan's 8 x
  4 format that is **7 x 4 = 28**: eight columns of 24-pixel cells need
  201 pixels and the area is 185. So **ATLAS's 32 does not fit CGA's
  viewscreen legibly**; its mask is 28 here. Either the status column
  gives up 16 pixels (two glyph columns), or ATLAS's 29th-32nd cells go to
  the full-screen inventory only.
- **Hercules: 12 x 8**; inside the format, **8 x 4 = 32**, cells 31 x 31 (hull zoom
  1.50). `holds_herc.png` shows ATLAS at 8 x 4.

## 4. The existing three, now they are named classes

- **KITE (raider)**: fits. A crab-like pincer from above is a fine fast
  ship; its two claws make the hold awkward (three cells in an L). If the
  KITE should look FAST, the claws could sweep back instead of forward.
- **CORSAIR (fighter)**: fits; the bow-tie delta reads as the fighter.
  Its plan view is the narrowest at the hold, so its 4 cells are the
  smallest (28 x 25 on CGA).
- **MASTIFF (gunship)**: fits as the heavy. Its worst pose is 93% of the
  ceiling on CGA and 218k on Hercules, the dearest flyable hull; the mid
  level's flat plate vanishes edge-on (a fix is proposed in 1.1). If
  anything is trimmed, trim here.
- **A colour clash**: the KITE and CORSAIR wear pirate colours (red/dark,
  REGULUS-PROPS 3). Fine while they are also the enemies; once the player
  flies them among pirates, a player livery (steel and glass, as WREN,
  PILGRIM and ATLAS wear) would tell friend from foe.

## 5. Regenerate

```
python3 tools/rrshipart.py --selfcheck          # proofs, budgets, ceiling, masks (8 classes)
python3 tools/rrshipart.py report               # section 1's table
python3 tools/rrshipart.py outline              # masks and polygons, per adapter
python3 tools/rrshipart.py sheets --out DIR     # a turnaround sheet a model
python3 tools/rrshipart.py lineup --out DIR     # every hull at one scale
python3 tools/rrshipart.py holds --out DIR [--font F]   # the outlines with masks
```

`--font` takes any 2KB 8x8 font to label the cells; without one the cells
are framed only. The pictures of 2026-12-07 (both passes) were kept in
the session's scratch, not the tree: the second pass's are
`turnaround_lantern.png`, `turnaround_magpie.png`,
`turnaround_pilgrim.png`, `lineup.png` (all eleven hulls),
`holds_{cga,herc,vga}.png` (the eight classes), `pilgrim_pods.png` and
`mastiff_mid_proposal.png`.
