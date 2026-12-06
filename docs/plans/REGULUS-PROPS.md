# Regulus Run props: the model catalogue

Status: **models authored and proved; not yet built into the game.** This
is the content half of REGULUS-NAV-PLAN 9.5 (props: model ids 16 and up,
the `PROPS` lazy part, the MODELS segment, R3D's one guest slot). It
does not cover the pipeline that ships them. That is Wave N7. Since
REGULUS-NAV-PLAN 18.4 there is no authored second system: a system
GENERATOR picks models by kind from tables. The catalogue below is written
to be that table.

Everything here is host-side. The `.rrm` sources are in
`apps/regulus/models/props/`. They compile with `tools/rrmodel.py` and pass
its proofs (budgets, the cull proof, hull separation and now the draw-order
check, below). Nothing in `make` builds them yet: the Makefile's `RRMODELS`
list and the `RRMDL_*` set stay the four built-ins. The props must stay in
the `props/` subdirectory, because `tests/unit/t_regulus_model.py` holds the
top-level `models/*.rrm` equal to `RRMDL_*`.

## 1. The catalogue

The **class** says how a generator may use the model. It also says where
the model was judged and costed:

- **station**: station-like. You dock at it. It is drawn BIG at the dock
  (RRSOL_BIG, grow g 4 on CGA and Hercules, 8 on the planar card).
  Costed at 150 m, grown, over 48 poses.
- **gate**: you fly through it. Costed at 150 m.
- **rock**: planet-like up close: an asteroid, or a wreck's chunks. Costed
  at 150 m, the nearest it is ever drawn.
- **ship**: a contact you fight or pass. Costed at 1 km, where nearly every
  fight is.
- **small**: a pod or a beacon. It is small ON THE LATTICE, because every
  model is drawn at the same range scale (REF_LATTICE 30). Costed at
  150 m.

The **POI kind** is `rrnav.KIND_NAMES`. A `-` means the model is not a POI's
local object: it is traffic, cargo or an enemy.

The **id** is a suggestion. KESTREL already names 16 for the belt, 17 for
the gate and 18 for the beacon, and these ids keep those three.

The **radius** is rrmodel's bounding radius in lattice units. The
**suggested bump** is `300 × radius / 17` hu, rounded to 10. That is
`LOCAL_BUMP`'s station value scaled by how big this model is drawn against
the built-in station (radius 17), since all of them meet the size curve's
ceiling at 150 m.

The **bytes** are the compiled blob: all three levels, as `rrmodel` emits
them for INIT. Every prop fits R3D's 1KB guest slot.

The **cost** is predicted cycles in thousands, as mean/worst over 48 poses,
using `19k + faces × 5k + rows × 430` (the station's mean at ×1.0
reproduces REGULUS-SPEC's ~125k). A station is judged against the built-in
station at the dock. A ship is judged against the built-in ships at 1 km.

| id | model | class | POI kind | style | role | near h/f/v | mid h/f/v | far h/f/v | radius | bump hu | bytes | CGA k | Herc k | VGA k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16 | rock1 | rock | BELT | none | lumpy grey asteroid, rust-red faces | 1/20/12 | 1/12/8 | 1/6/5 | 13 | 230 | 553 | 132/162 | 176/219 | 132/162 |
| 17 | lanegate | gate | GATE | guard | square frame you fly through | 4/16/16 | 4/12/16 | 4/6/8 | 21 | see 4 | 717 | 136/163 | 189/227 | 136/163 |
| 18 | beacon | small | BEACON | civil | spindle, two vanes, a lamp | 4/18/17 | 2/12/10 | 1/6/5 | 12 | 210 | 604 | 94/113 | 118/144 | 94/113 |
| 19 | rock2 | rock | BELT | none | long dark shard, green ore | 1/20/12 | 1/12/8 | 1/6/5 | 15 | 260 | 553 | 120/154 | 158/211 | 120/154 |
| 20 | rock3 | rock | BELT | none | squat round rock, violet crystal | 1/19/12 | 1/12/8 | 1/6/5 | 13 | 230 | 543 | 124/166 | 166/225 | 124/166 |
| 21 | wreck | rock | WRECK | none | a broken ship in three chunks | 3/18/15 | 2/12/10 | 2/6/7 | 17 | 300 | 592 | 110/127 | 141/167 | 110/127 |
| 22 | hub | station | STATION | civil | trade hub: a faceted ball, a docking slot | 2/15/16 | 1/8/6 | 1/6/8 | 15 | 260 | 491 | 131/147 | 182/204 | 140/155 |
| 23 | spindle | station | STATION | civil | port: tall spindle, two raised arms | 3/16/18 | 3/12/14 | 1/6/5 | 18 | 320 | 599 | 130/152 | 180/215 | 138/164 |
| 24 | refinery | station | STATION | industrial | deck, round tank, flare stack | 3/17/18 | 2/12/14 | 2/6/8 | 16 | 280 | 619 | 115/132 | 153/177 | 121/139 |
| 25 | bastion | station | STATION | military | armour wedge, two turret blocks | 3/14/20 | 2/9/14 | 1/6/8 | 19 | 340 | 560 | 99/162 | 130/218 | 104/170 |
| 26 | freighter | ship | - | civil | trading ship: two container blocks and a cab | 3/14/20 | 2/10/14 | 1/6/8 | 16 | 280 | 572 | 81/101 | 101/128 | 81/101 |
| 27 | lancer | ship | - | guard | second fighter: flat delta, canted red fins | 3/11/12 | 3/9/11 | 1/6/5 | 22 | 390 | 476 | 76/99 | 97/128 | 76/99 |
| 28 | corvette | ship | - | guard | long hull, hammerhead prow, two nacelles | 4/18/20 | 2/10/12 | 1/5/6 | 18 | 320 | 604 | 95/134 | 119/173 | 95/134 |
| 29 | pod | small | - | civil | cargo pod: a small box with a hazard band | 3/14/16 | 2/10/12 | 1/6/8 | 8 | 140 | 559 | 73/82 | 89/102 | 73/82 |

All fourteen props come to **8,042 bytes**, half of MODELS's 16KB. The
four built-ins come to 2,357 bytes.

The built-ins, for comparison, costed on the same terms:

| model | class | near h/f/v | radius | bytes | judged at | CGA k | Herc k | VGA k |
|---|---|---|---|---|---|---|---|---|
| station | station | 3/12/20 | 17 | 576 | dock | 134/160 | 189/229 | 143/173 |
| fighter (Dart) | ship | 3/17/13 | 19 | 574 | 1 km | 103/126 | 133/169 | 103/126 |
| gunship (Brick) | ship | 3/16/20 | 20 | 636 | 1 km | 111/149 | 148/218 | 111/149 |
| raider (Pincer) | ship | 3/16/14 | 17 | 571 | 1 km | 91/116 | 114/144 | 91/116 |

### Against the budget

- **Stations.** Every station's mean comes in under the built-in station's
  on every adapter: hub 131 against 134 on CGA, spindle 130, refinery 115
  and bastion 99. The bastion's WORST pose is 162k against 160k on CGA, a
  little over (218 against 229 on Hercules and 170 against 173 on VGA are
  under). It is a looking-up-at-the-glacis pose. The freighter, costed at
  the dock as a station before it was reclassed, was 103/130.
- **Ships.** All three ships are at or under the built-in fighter at 1 km.
- **Gate and rocks.** These cost about the same as the station at 150 m.
  They are never drawn grown, but they are a scene's only local object
  (NAV-PLAN 9.5), exactly as a station is.

## 2. Readability, per adapter

Every model was judged off contact sheets at its own scale, 1 km, 2.5 km
(mid), 12 km (far) and far ×3, in five named poses plus the worst edge-on
pose. Each also has a turntable at the viewfinder's pitch.

| model | VGA/EGA | CGA | Hercules |
|---|---|---|---|
| hub | good: red squares, white/grey triangles, slot reads | good: magenta squares on white, the most legible station | good: two dithers alternate, but the slot is only a dark patch |
| spindle | good; the arms float free of the core at 3/4 views at 1 km (they touch it, but the join is thin) | good | fair: the core and arms are close in tone |
| refinery | good: green deck, tank, flare | fair: the deck is cyan/white dither, the tank white | fair: tones close; the silhouette (deck, ball, stick) carries it |
| bastion | good | good: red turrets on white | good silhouette, two tones |
| lanegate | very good from the front, reads edge-on as a bar | very good | very good; **invisible edge-on at FAR** (a flat frame has no depth there) |
| freighter | good: red and blue blocks | good: magenta/white alternate | fair: two blocks of similar dither |
| lancer | good: dark delta, red fins | good from the front (a wide U), weaker from the side (a thin wedge) | fair: hatched wing on black, fins thin |
| corvette | good: violet top, red prow | good | fair: tones similar; the hammerhead silhouette reads |
| pod | good at 6-12 px: a red band between two light ends | good | fair: a small grey box; band not always visible |
| beacon | good: a yellow lamp | fair: lamp white on a white body at 3/4 | fair: small and thin, the vanes carry it |
| rock1/2/3 | good: three distinct rocks (rust, green ore, violet) | good: rocks differ by shape more than colour | good: faceted lumps; rock2 the darkest |
| wreck | good: three chunks with black between | good | good: the gaps read as wreckage |

Popping (`rrprops.py pop`, a 96-step turntable) shows worst-step changes of
about twice the median on every model. That is a face turning edge-on or
off, as flat shading does. It is not a wrong order: rrmodel now proves the
order (section 5).

## 3. Style guide

- **Silhouette first.** Each model must be identifiable as a black-on-white
  shape at 1 km. Make each one a distinct primitive: a ball (hub), a
  trident (spindle), a deck with a ball and a stick (refinery), a wedge
  (bastion), a ring (gate), a delta (lancer), a hammerhead (corvette).
- **CGA goes white.** Nearly every material at shade 6-7 renders solid
  white on CGA, and most lit faces land there. Only `red` stays coloured
  (solid magenta), and `night` never goes white. Alternate red with light
  materials on ADJACENT faces, and put red where it borders the lit faces.
  Use `night`, not `dark`, for a slot or window that must stay dark.
- **Hercules is luminance.** Neighbours need materials of different
  brightness, not just different hue: `dust` against `dark`, `steel`
  against `hull`. `glow` is drawn as scanlines and reads as an engine.
- **Factions by material.**
  - civil: hull/steel with red trim.
  - industrial: green and glow.
  - military/guard: violet, dark and red.
  - pirate: the built-in Dart and Pincer.
  - rocks and wrecks: dust/dark plus one accent, no glow (dead).
- **Far is a token.** The far level is at most six faces and must still
  show something from every side. A flat far level needs both sides, or a
  closed solid.
- **Small means small on the lattice.** The pod is ±3/±6 and the beacon
  radius 12. A model's size on screen is its lattice size times the range
  scale, so a "big" model that is not a station must still fit ±15.

## 4. What the generator and the pipeline need

- **Ids and kinds.** Take the table above as it stands. A generator picks
  by POI kind: STATION from hub/spindle/refinery/bastion by faction style,
  GATE lanegate, BELT one to three of rock1-3, BEACON beacon, WRECK wreck.
  Traffic and encounters use freighter, lancer, corvette and pod by style.
- **Bump radii.** `LOCAL_BUMP` is per KIND today (STATION/GATE/BELT 300,
  BEACON 80, WRECK 160 hu). Per MODEL, the drawn size suggests the bump
  column above. Two mismatches to decide:
  - The **beacon** is drawn at radius 12 (about 210 hu) but bumps at 80,
    so you would fly through visible geometry. Either shrink the model or
    raise the bump.
  - The **lanegate** must not have a sphere bump at all. Its aperture is
    ±9 lattice (about 160 hu) and its outer edge ±14 (about 250 hu). A
    sphere of 300 makes the gate impossible to fly through. It needs a
    ring test (bump on the frame, none through the aperture), or a bump of
    0 and the gate's transit triggered on crossing its plane.
- **The freighter is ship-sized**, because every model shares one range
  scale. A freighter that should look bigger than a fighter needs the BIG
  flag outside the dock, which is a renderer change and not this work.
- **Size of MODELS.** 8KB of 16KB, so no per-system pack is needed yet
  (NAV-PLAN 9.5).

## 5. The draw-order check (tools/rrmodel.py)

Hull order is a BSP over the hulls: the integer plane bits select an ORDER
row. Before this work rrmodel proved that hulls are separable but not that
the row it emits draws far before near. The new `check_order` runs at the
end of `prove()`:

- For every orientation in the cull proof's sample set, it computes the
  plane bits exactly as the run time does and takes the ORDER row.
- For each pair drawn in that order (a, then b), it looks for a separating
  plane between them.
- It refuses the model ("draws hull X before hull Y, which is behind it")
  when b lies on the far side of that plane from the eye by more than the
  sliver margin AND the two hulls' screen projections overlap.

The selfcheck now has a red arm (a reversed tetrahedron order must be
refused) and proves `models/props/` beside `models/`. Every built-in passes
unchanged. Reversing any built-in multi-hull level's order is refused.

## 6. Regenerate

```
python3 tools/rrmodel.py --selfcheck                 # proves built-ins and props
python3 tools/rrmodel.py report apps/regulus/models/props/hub.rrm
python3 tools/rrprops.py report                      # the catalogue's cost table
python3 tools/rrprops.py report fighter station      # the built-ins on the same terms
python3 tools/rrprops.py all --out <dir>             # sheets, turntables, overviews (~2 min)
python3 tools/rrprops.py sheets hub --out <dir>      # one model's contact sheets
python3 tools/rrprops.py turn hub --out <dir>        # 12-frame strip + viewfinder GIF
python3 tools/rrprops.py pop                         # popping per model per adapter
```

A prop's catalogue line is a comment in its `.rrm`:
`# prop: CLASS KIND STYLE | role`. `rrprops.py` reads it, so adding a prop
is adding a file. The three rocks were generated once by a scratch script
(points on a jittered ellipsoid, convex hull, alternating materials) and
are kept as written: the `.rrm` is the source.
