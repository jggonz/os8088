# Regulus Run: new backdrop kinds - the pick list

**Status: BUILT (2026-12-08, `RR_ABI` 100, `GENVER` 5); every kind's FAST form cut to the fast nebula's cost (REGULUS-SPEC 11.7.1, measured in 6.5.1), and FAST the 8088-class default (5.3).** The
owner picked eleven: *"Ringed giant, moon system, binary star, pulsar,
black hole, comet (with model when you jump there), spiral galaxy (prop
only; not an in system destination), rockfield (with model when you jump
to it), shattered planet, derelict (with model when you go there; maybe 3
of these total, types), dyson (will be in regulus itself; the system
we'll design out)"* - and *"we're not really going for comedy ships and
props"*: the billboard and the grin planet are out, the dyson is the
straight swarm, not the budget joke. Where each stands:

| kind | drawn (R3D + rrrender, FULL and FAST, exact on 3 adapters) | placed |
|---|---|---|
| ringed giant, moon system, shattered planet | yes (REGULUS-SPEC 11.7) | yes: a PLANET's FORM, generated (17.1.1, 18.4.1 step 10b), jumpable as the planet |
| binary star, pulsar, black hole | yes | yes: the STAR's FORM, generated, jumpable as the star |
| spiral galaxy | yes | yes, as DECORATION: the sun's aux byte (17.1.3), drawn in an area with nothing else in view and apart from every item by the area's rule; never a POI |
| comet, rock field | yes (the backdrop from afar) | yes (17.1.2): a COMET is a new local kind (9) with the nucleus prop `comet` (49); a BELT may be a ROCK FIELD (the belt's rock up close). A formed local is an area candidate as a planet is |
| derelict (warship, freighter, station) | yes, three variants | yes (17.1.2): a WRECK may be a DERELICT, its variant's hulk up close - props `dwarship` 50, `dfreight` 51, `dsection` 52 |
| dyson swarm | yes | never generated: `FORM_DYSON` is the hook for REGULUS' own record (17.1.1); bench area 13 is the way to see it |

F4 is **FAST BACKDROPS** (5.3). The measured costs are REGULUS-SPEC
6.5.1, and the sections below are the PROTOTYPE pass the pick was made
from (its costs predictions). The original status line:

*PROTOTYPES ONLY.* Nothing here was built into the game: no `RRBD_*`
kind, no R3D code, no `RR_ABI` or `GENVER` step. The
owner asked for *"another ~10 background props that can provide flavor to
systems, visual interest while in combat, and potential encounter/mission
locations ... Prototype them and give me a list with options to pick from
before we put them in game."* This is that list: fifteen candidates, each
drawn by `tools/rrbackdrops.py` from the primitives R3D already has, with a
FULL and a FAST variant, a predicted cost on each adapter and a
recommendation. Section 5 is the recommended ten and section 6 what putting
them in would touch.

The pictures are generated, not committed (`build/` is gitignored):

```
python3 tools/rrbackdrops.py sheets      # -> build/regulus-proto/backdrops/
python3 tools/rrbackdrops.py costs       # the cost table below
python3 tools/rrbackdrops.py calib       # the cost model's fit
python3 tools/rrbackdrops.py --selfcheck
```

- `overview_{planar16,cga,herc}.png` - every candidate at its typical size,
  FULL and FAST side by side, after today's sun (170 and 300), planet (520)
  and the bench nebula, at the same crop and zoom.
- `cand_<key>.png` - one a candidate: rows VGA/EGA, CGA, Hercules; columns
  today's planet for scale, FULL and FAST at the typical size, FULL rolled 40
  degrees, FULL and FAST at the large size. Each cell's label carries its
  predicted cost.
- `view_{planar16,cga,herc}.png` - four candidates in the WHOLE view (448 x
  208 Hercules, 256 x 128 CGA and VGA), so the size can be judged against
  the frame a fight is flown in.

## 1. What a candidate is made of

Every candidate is drawn ONLY with what R3D draws today, through
`tools/rrrender.py`'s own code: `polygon()` (convex, counter-clockwise, the
mesh cores), `disc_verts` (the N-gon by `DISC_N`), the planet's two halves
turned to the light (`planet_turn`/`planet_quarter`/`planet_verts`),
`line()` in the ink's DOT colour, single dots, and the twelve materials x
eight shades of `rrtables` (no new material, no new dither). No bitmap, no
per-pixel maths.

**One template interpreter, one op list a kind.** The record is today's
`RRSC_BD`, unchanged - REGULUS-SPEC 17.9 reserves kinds 4..15
(`RRBD_SPHERE_MAX`) for kinds "drawn from the same blob list". Blob 0's
direction and radius place and scale the candidate (R, the template's unit,
is its tangent radius); `RRSB_NIGHTX`/`NIGHTY` is its ORIENTATION - for a
planet-like kind the night side, away from the light, exactly as today;
for any other kind its "up" on the screen, made by NAV/FLT the way they
make the night vector now, so every kind turns and rolls with the view
(COMBAT-PLAN 4.11: "every kind is built to turn and roll"). The inks are
the op list's own; blob 1..5's ink bytes can override them per instance
(an ice field rather than a rock field, a red giant's companion).

A template point (a, b) is a signed byte in 1/64 of R; the screen point is
`x16 = cx*16 + (a*A + b*B) >> k`, `row = cy + (a*C + b*D) >> k`, with A..D
the orientation times rx and ry made once a frame. The ops
(`rrbackdrops.py`'s docstring has the exact list): `POLY` (a convex
polygon), `ELL` (a rotated ellipse's N-gon), `HELL` (its half and chord),
`BAND` (an annulus arc as quads - a ring's near side), `DISC`, `PLAN` (the
planet halves at a point), `CLIP` (a disc slab between two chords, cut at
the terminator - a gas giant's band), `LINE`, `DOT`. Each op byte carries a
FULL/FAST mask, which is how one list holds both variants. Ops draw in
order, later over earlier: COMPOSE is off-screen, so overdraw costs cycles
and is never a visible flash.

**FAST is the existing option, widened.** `RRO_FACET` (F4, "FAST NEBULA",
REGULUS-SPEC 5.3) today patches `DISC_NRY_FACET`'s limits in round a kind
that opts in by its byte in `r3_fckind`. The proposal: rename it **FAST
BACKDROPS**; for a template kind it (a) selects the ops masked FAST and (b)
draws the kind's discs and ellipses with the facet limits. The nebula keeps
exactly today's meaning. Options byte, file and `RRSF_FACET` stay; only
the label and what `r3_fckind`'s byte means for kinds 4 and up change.

## 2. How the costs are predicted

**These are PREDICTIONS from a model, not measurements.** Nothing here ran
on MartyPC.

```
cycles = 1000 edges + 960 polygons + 450 template vertices + 150 disc vertices
       + 35 span bytes + 65 line pixels + 550 line pieces
       + Crow[adapter] rows + Cbody[adapter] separately placed bodies
```

The fixed unit costs are REGULUS-SPEC 6.5's own (an edge ~950-1,000, the
polygon ~960, a byte 28-41, a beam pixel 55-70, a piece's box ~550; a
template vertex is four 8-bit IMULs and the adds). The two unknowns per
adapter, a ROW and a separately PLACED body (its direction projected, its
box, its set-up: the planet has one, the bench nebula four blobs), are
solved so that **today's planet (tangent 520, night (57, 95)) and the bench
nebula (`rrsim.area_packet` area 7) reproduce 6.5's measured backdrop
raster in the WORST TENTH exactly** - the frames with the whole body in
view, which is what every number below is:

| adapter | Crow (a row) | Cbody (a placed body) | planet 520 | nebula (bench) | sun 170 (not measured: a check) |
|---|---|---|---|---|---|
| Hercules | 301 | 10,851 | 91.8k = measured | 153.0k = measured | 44.8k |
| CGA | 409 | 6,666 | 65.4k = measured | 108.0k = measured | 28.7k |
| VGA/EGA | 623 | 4,198 | 69.5k = measured | 108.0k = measured | 28.2k |

The row costs land in the range 6.5 quotes (~430-800 a row) and the sun,
which no measurement pinned, comes out at a third to a half of the planet -
6.5 says a sun cost about what its 20 rows did. A candidate is ONE placed
body; its sub-discs are placed in its own frame (no projection), so they
pay their vertices and polygons but not Cbody.

Three caveats:

- **The bench MEAN is about 0.36 of these** (6.5's mean over worst, the
  planet and the nebula alike): most backdrop frames see part of the body.
- **6.5's numbers predate the later cuts.** REGULUS-SPEC 6.5's later `fin1`
  pass (the LOOK wave's table further down the same section) took the planet's backdrop stage to 20.3k / 15.2k / 14.7k at the mean
  (from 32.6k / 25.3k / 24.7k); if those cuts apply to the template's
  polygons as they did to the planet's, every figure here falls by roughly
  the same 40%. The RANKING is the useful part.
- The candidates are priced at THEIR typical size (column "t" below), not
  all at 520; cost grows with the rows covered, so the generator's size rule
  is a cost lever as much as a look.

**Flag:** `!` marks a candidate whose FULL at its typical size costs MORE
than today's nebula (already the dearest kind, 18-21% over the frame target
at the mean and 51-63% in the worst tenth, 6.5) on that adapter.

## 3. The candidates

Costs: thousands of cycles, backdrop raster, whole body in view,
**FULL / FAST at the typical size t**, then **FULL / FAST at the large size**
(1024, the destination ceiling `T_PLANET_NEAR`; the binary star 760).
For scale: planet 520 = 69.5 / 65.4 / 91.8 (VGA / CGA / Hercules), nebula
= 108 / 108 / 153.

| # | candidate | the look | t | VGA/EGA | CGA | Hercules |
|---|---|---|---|---|---|---|
| 1 | RINGED GIANT | an orange giant behind and through a tilted grey ring | 700 | 150 / 100 ! (195 / 131) | 142 / 94 ! (187 / 124) | 174 / 116 ! (236 / 170) |
| 2 | STORM GIANT | a yellow giant with dark bands and a red storm eye, half lit | 520 | 129 / 96 (209 / 169) | 123 / 91 (209 / 170) | 153 / 120 (277 / 226) |
| 3 | MOON SYSTEM | a red world and two moons, all lit from one side | 620 | 107 / 77 (157 / 119) | 99 / 72 (146 / 113) | 126 / 95 (186 / 146) |
| 4 | BINARY STAR | a yellow star and a red dwarf feeding it a gas stream, one flare | 420 | 64 / 51 (96 / 73) | 61 / 50 (91 / 70) | 82 / 64 (130 / 101) |
| 5 | PULSAR | a white point in a cyan halo, two lighthouse beams | 520 | 73 / 29 (111 / 39) | 66 / 31 (96 / 40) | 78 / 39 (124 / 53) |
| 6 | BLACK HOLE | a black shadow ringed white, an orange accretion disc across it | 620 | 133 / 88 ! (190 / 120) | 126 / 83 ! (184 / 116) | 161 / 100 ! (227 / 160) |
| 7 | COMET | a bright head, a straight cyan ion tail, a broad grey dust tail | 620 | 73 / 38 (97 / 50) | 70 / 39 (91 / 50) | 82 / 51 (116 / 70) |
| 8 | SPIRAL GALAXY | a tilted violet spiral, two arms, a white core | 620 | 128 / 71 ! (164 / 96) | 120 / 70 ! (154 / 98) | 136 / 90 (194 / 142) |
| 9 | ROCK FIELD | a patch of tumbling grey rocks on the sky (ice: glass inks) | 620 | 93 / 48 (113 / 62) | 88 / 45 (103 / 56) | 99 / 55 (118 / 67) |
| 10 | SHATTERED PLANET | planet wedges drifting apart round a glowing core | 600 | 121 / 108 ! (180 / 157) | 110 / 99 ! (167 / 148) | 138 / 120 (213 / 191) |
| 11 | SUPERNOVA SHELL | a lopsided red shell round a dark hole, filaments, a point | 520 | 99 / 81 (187 / 164) | 97 / 78 (199 / 175) | 136 / 114 (280 / 261) |
| 12 | DERELICT HULK | a broken-backed capital ship silhouette, windows still lit | 620 | 66 / 42 (83 / 52) | 63 / 41 (79 / 52) | 73 / 49 (95 / 65) |
| 13 | ORBITAL BILLBOARD | a magenta neon sign hung in orbit that says EAT | 560 | 141 / 51 ! (195 / 74) | 131 / 54 ! (175 / 76) | 160 / 82 ! (221 / 122) |
| 14 | GRIN PLANET | a yellow world with a corporate smiley strip-mined into it | 520 | 128 / 105 ! (217 / 185) | 119 / 98 ! (213 / 183) | 154 / 128 ! (295 / 248) |
| 15 | BUDGET DYSON | a sun two-fifths wrapped in mismatched plates, scaffold to nowhere | 600 | 102 / 62 (141 / 91) | 95 / 59 (132 / 87) | 116 / 75 (174 / 122) |

Every FAST is at or under today's nebula; seven FASTs (binary, pulsar,
comet, rock field, hulk, billboard, budget Dyson) are at or under today's
planet. The large size is the destination case (nothing else in the
picture, REGULUS-NAV-PLAN's ceiling); at 1024 today's own planet is
predicted at 134 / 136 / 188, which is why `T_PLANET_NEAR` sits where it
does.

### 3.1 The rows in full

Readability is judged off the contact sheets (good / fair / poor, with the
reason). Bytes: the R3D op-list data of the kind (both variants); the
interpreter itself is shared and counted once in section 6. Primitives are
FULL's, FAST's difference after the arrow.

**1. RINGED GIANT** - *flavor:* the gas-giant outer system, a classic.
*Encounter/mission:* a pirate hideout or a mining rig in the rings; "run
the ring plane". *Primitives:* ring ellipse (16-gon), the hole (black
ellipse), planet halves (2 polygons), the ring's near arc as 3 quads over
the planet -> FAST: no hole, one quad, facet ellipse. *Readability:* VGA
good (orange and grey), CGA good (magenta-white planet, solid white ring),
Hercules good (scanline planet, 75% ring). *Bytes:* ~45. *Renderer work:*
the `BAND` op (quads round an ellipse arc). The ring's tilt is a fixed
offset from the orientation (one vector a record): right while rolling,
approximate while orbiting the planet. *Recommendation:* **TAKE** - the
most recognisable prop of all; budget it with FAST or a smaller t (FULL is
over the nebula).

**2. STORM GIANT** - *flavor:* a hot, rich system; a gas-giant variant
that is not the ringed one. *Encounter:* a gas-harvesting platform; hide
in the storm. *Primitives:* planet halves, 3 band slabs clipped to the lit
half (`CLIP`, a Sutherland-Hodgman pass against the terminator), the storm
eye (2 ellipses) -> FAST: 1 band, the eye's rim only. *Readability:* VGA
good, CGA good (dark magenta bands on the light disc), Hercules fair (the
bands are a 25% dither on the glow scanlines, the same tone as the night
half). *Bytes:* ~45. *Renderer work:* `CLIP`'s terminator cut.
*Recommendation:* MAYBE - good on colour, weakest of the planets on
Hercules, and it overlaps RINGED GIANT's role.

**3. MOON SYSTEM** - *flavor:* the inhabited inner system; the default
"there is a place here". *Encounter:* a moon base, an escort between moons,
a blockade. *Primitives:* three planet halves (6 polygons) -> FAST: one
moon, a plain disc. *Readability:* good on all three at 620 (the small
moon is 4-6 pixels on CGA: fair alone, fine beside the planet).
*Bytes:* ~25. *Renderer work:* none beyond calling `r3_planet` at an offset.
*Recommendation:* **TAKE** - cheap, readable, and the obvious home for a
location.

**4. BINARY STAR** - *flavor:* a young or unstable system; a sun variant.
*Encounter:* flare hazard events, a research station; cheap to put in a
fight. *Primitives:* 2 discs, a stream quad, 2 flare lines -> FAST: no
stream. *Readability:* VGA good, CGA good (white star, magenta dwarf),
Hercules fair (the dwarf and its stream are close in tone). *Bytes:* ~35.
*Renderer work:* none. *Recommendation:* **TAKE** - the cheapest star
flavour; red giant / white dwarf are re-inks of it (blob inks).

**5. PULSAR** - *flavor:* a dead, dangerous system. *Encounter:* radiation
hazard (the beams could sweep with `RRSC_SEQ`, a timing puzzle - but an
animated backdrop gives up 11.3.5's KEEP). *Primitives:* halo disc, 2 beam
triangles, core disc -> FAST: core and 4 lines in the tracer ink
(`INK_TRACER`, the pinned cyan). *Readability:* good on all three.
*Bytes:* ~55. *Renderer work:* none. *Recommendation:* **TAKE** - FAST is
the cheapest prop on the list (29-39k).

**6. BLACK HOLE** - *flavor:* the edge of the map, a lore anchor.
*Encounter:* a research station, a lost ship at the horizon, a
gravity-slingshot escape. *Primitives:* accretion ellipse and its inner
glow, photon ring disc, black shadow disc, the near arc as 3 quads -> FAST:
no inner glow, one quad. *Readability:* good on all three; Hercules
(scanline disc, solid ring) is the best of any candidate. *Bytes:* ~45.
*Renderer work:* `BAND`. *Recommendation:* **TAKE** - over the nebula at
FULL: give it the destination's role (rare, one a map) or a smaller t.

**7. COMET** - *flavor:* a visitor; makes a system feel alive.
*Encounter:* intercept-and-mine (ice), a chase; the tail points away from
the sun, so it is also a navigation cue. *Primitives:* coma disc, 2
dust-tail quads, ion-tail quad, nucleus disc -> FAST: one tail quad, the
ion tail a tracer line, no coma. *Readability:* VGA good, CGA fair (the ion
tail is a thin cyan-white dither), Hercules good. *Bytes:* ~60.
*Renderer work:* none. *Recommendation:* **TAKE** - cheap and it moves the
eye.

**8. SPIRAL GALAXY** - *flavor:* deep space, an empty or edge system: "the
galaxy next door". *Encounter:* none directly (lore, a long-range jump
target). *Primitives:* halo ellipse, 6 arm quads, core ellipse -> FAST: the
arms as 6 lines. *Readability:* VGA good, CGA good (a magenta dither
halo), Hercules fair (the halo's dither carries it, the arms are faint).
*Bytes:* ~120. *Renderer work:* none. *Recommendation:* MAYBE - lovely on
colour, pure flavour; FAST is a good deal.

**9. ROCK FIELD** - *flavor:* a mining or frontier system; an ICE FIELD by
its inks. *Encounter:* mining claims, an ambush, a pirate field (the local
`RRSC_FIELD` debris field is the near version of the same idea).
*Primitives:* 7 pentagons, 8 dots -> FAST: 4 quads. *Readability:* good
silhouettes on all three; CGA rocks are all white (no shading),
Hercules keeps two tones. *Bytes:* ~170 as a fixed table, ~40 if the rocks
are made from a seed (blob 1's ink byte) - recommended, so no two fields
match. *Renderer work:* none (a seeded generator for the seed form).
*Recommendation:* **TAKE**.

**10. SHATTERED PLANET** - *flavor:* a war-torn or doomed system.
*Encounter:* aftermath salvage, scavengers, "what did this?".
*Primitives:* core disc, 4 wedge polygons shaded by the light, 6 debris
dots -> FAST: 3 wedges, no debris. *Readability:* good on all three (the
gaps read). *Bytes:* ~160 (~70 if the wedges are made from a disc's
vertices at run time). *Renderer work:* none. *Recommendation:* MAYBE -
striking, but FAST saves little (the wedges ARE the planet's rows).

**11. SUPERNOVA SHELL** - *flavor:* a science/hazard system.
*Encounter:* a survey mission. *Primitives:* shell disc, offset black hole
disc, 4 filament lines, 2 dots -> FAST: facet discs, no filaments.
*Readability:* VGA good, CGA fair (a magenta dither ring), Hercules fair.
*Bytes:* ~45. *Renderer work:* none. *Recommendation:* SKIP - it plays the
nebula's role and at the large size two big discs make it the dearest
thing on the list (187-280k).

**12. DERELICT HULK** - *flavor:* a graveyard, an old battlefield.
*Encounter:* salvage, boarding, a ghost-ship hail, a pirate lair.
*Primitives:* hull, bow section, tower, top strip, engine block (5
polygons), 5 window dots -> FAST: 3 polygons. *Readability:* VGA fair
(navy on black, small at 620), CGA good (cyan dither), Hercules fair
(small). *Bytes:* ~80. *Renderer work:* none. Alternative: REGULUS-SPEC
17.9's `RRBD_MODEL` (a mesh as a backdrop) would turn it properly in 3D
at a mesh's cost; this flat silhouette is the cheapest thing on the list
and never shows its edge. *Recommendation:* **TAKE** - the cheapest
location-shaped prop; a bigger t (900) reads better.

**13. ORBITAL BILLBOARD** (comic) - *flavor:* the universe of two-bit
knockoffs: a faction's advert on the sky. *Encounter:* deface or defend
it, a rival's job; the sponsor's station nearby. *Primitives:* neon frame
(4 lines), 2 struts, 10 letter rectangles (a 3 x 5 block font: E A T),
2 lamp dots -> FAST: the letters as 10 lines (stroke font). *Readability:*
good everywhere, best on CGA (magenta frame, white letters) - and it
rolls. *Bytes:* ~210 (a 3-letter word; the font's rectangles shared by
other words: ~4 bytes a stroke). *Renderer work:* none. *Recommendation:*
**TAKE** - the funniest and the clearest; FULL is the ten rectangles, so
ship FAST as the default if the budget pinches. Other words: SALE, BUY,
KRAG, a faction name.

**14. GRIN PLANET** (comic) - *flavor:* a megacorp's home world.
*Encounter:* corporate mission givers; "SMILECORP" hails. *Primitives:*
planet halves, 2 eye ellipses, the mouth (a half ellipse and a lit half
ellipse inside it: a crescent) -> FAST: square eyes, a plain half mouth.
*Readability:* good on all three (black features on the glow scanlines on
Hercules). The features sit across the terminator and vanish into the
night half honestly. *Bytes:* ~60. *Renderer work:* `HELL`.
*Recommendation:* **TAKE** - funny, readable; cost is a planet's plus
~30%: give it t 420 rather than 520.

**15. BUDGET DYSON** (comic) - *flavor:* a half-built megastructure,
contractor gone. *Encounter:* deliver plates, a contract dispute, squatters.
*Primitives:* sun disc, 4 plates, 4 strut/crane lines, a loose plate ->
FAST: 2 plates, 2 struts. *Readability:* fair on all three - the plates
read as a cap on the sun rather than as a shell until you are told.
*Bytes:* ~90. *Renderer work:* none. *Recommendation:* MAYBE - the joke
needs more plates (more polygons) to land; a stronger version is a sun
with a half-built RING (the ringed giant's `BAND` op) and a gap.

## 4. Cost per adapter, at a glance

Over the nebula at FULL (the `!`s): ringed giant, black hole, billboard,
grin planet on all three; spiral galaxy and shattered planet on VGA and
CGA. Every candidate's FAST is under the nebula. For combat (the bad scene
of 6.5) the safest are binary star, pulsar, comet, rock field and derelict
hulk - FULL at or under a planet's cost on every adapter.

## 5. The recommended ten

1. RINGED GIANT
2. MOON SYSTEM
3. BINARY STAR
4. PULSAR
5. BLACK HOLE
6. COMET
7. ROCK FIELD (seeded; doubles as an ice field)
8. DERELICT HULK
9. ORBITAL BILLBOARD
10. GRIN PLANET

Variety of silhouette: a ringed ellipse, a cluster of round bodies, two
stars and a cross, an hourglass, a ringed hole, a long streak, a scatter,
a long hull, a rectangle with letters, a face. Two to swap in if the owner
prefers flavour over comedy: SPIRAL GALAXY for GRIN PLANET, STORM GIANT for
MOON SYSTEM. Skip SUPERNOVA SHELL.

## 6. What integrating them would touch (a plan, not built)

- **`rrabi.inc` / `rrrender.BD_KINDS`**: `RRBD_*` 4..13 for the ten (under
  `RRBD_SPHERE_MAX` 15); `rrrender.draw_backdrop` gains the template
  interpreter (this tool's `Ctx`, made integer-exact: 1/64 template bytes,
  the four products a frame) and `backdrop_box` the template's analytic box
  (centre +- the template's extent x (rx, ry) + `DISC_MARGIN`; a template
  keeps to |a|, |b| <= 1 or carries an extent byte). `FACET_KINDS` becomes
  the FAST set. **`RR_ABI` step**: the kinds are new equates every module
  reading the packet shares, and `r3_fckind` grows to 16 entries.
- **R3D (each of the four builds, slot W2)**: one interpreter, predicted
  ~900 bytes (the op dispatch, the template transform, `ELL`/`HELL`/`BAND`
  vertex makers, `CLIP`'s pass, and calls into `r3_poly`, `r3_dverts`,
  `r3_planet`, `R3_LINE`) plus the ten op lists, ~0.9KB of data - **about
  1.8KB in every R3D build, resident while flying**. W2 had 262 idle bytes
  at the largest build in 2.2's slot table, so the slot grows and with it the
  launch claim (REGULUS-SPEC 2.2's 454KB ceiling has room; the budget gate in
  `rrbudget.py` is where it is decided). The op lists could live in the
  MODELS segment (the PROPS part's neighbour) and be copied in by kind if
  W2 is tight.
- **rrexact**: new pinned scenes per kind, FULL and FAST, interlaced and
  not (11.3.1 applies unchanged: template polygons go through `r3_lace`
  like discs, lines whole like the flare). KEEP (11.3.5) works unchanged
  for static kinds; a pulsar animated off `RRSC_SEQ` would opt out.
- **Long edges**: at the large size an edge can exceed `DX16_MAX` (256
  pixels) on Hercules; the interpreter splits it (this tool does) or the
  kind's size is capped as `DISC_RMAX` caps a disc.
- **rrsim / FLT `fl_area`**: area items of the new kinds (`FA_*`) for the
  bench and SHL's scenario list; FLT writes the orientation into
  `RRSB_NIGHTX/Y` for non-planet kinds from a world axis, as it does the
  night vector.
- **rrnav / NAV**: the kinds join `BODIES`; `disp_tan` and `rule_angle` get
  each kind's display tangents and its EXTENT for 12.6's separation rule
  (a ringed giant's ring is twice its planet); scan text entries
  (`rrtext`'s POI kinds, `rrgal`'s text templates).
- **rrgal (the generator)**: placement rules and odds per star tier - one
  showpiece (ringed giant, black hole, galaxy) at most a system, moon
  systems replacing some plain planets, rocks in a band, a comet on a long
  orbit, a hulk or billboard beside a station. **`GENVER` step** (the
  record's byte 9): every generated system changes.
- **SHL**: options page and F4's label `FAST BACKDROPS`.
- **Measurement**: one `rrbench.py` area per new kind ("4 RINGS" ...) and
  the bad scene with each, FULL and FAST - the numbers above are
  predictions until that run.
