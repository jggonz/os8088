# REGULUS RUN - space combat and the 3D engine (Phases 0 and 1)

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Phases 0 and 1 are BUILT and shipped. Wave 6 (the final pass) is the release's, in [../REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md); locked playback, `REGULUS.DBS` / `RRBENCH.TXT` and the frame dump are DROPPED (out of "finished" by the owner's words), the REC module RETIRED (Q69), the manual's full page and the 5150 field run carried to the next round. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (re-synced 2026-12-07): Phases 0 and 1 are BUILT - Waves 0 to 5
and Wave 7 - and Wave 6 is OPEN.** Skirmish is playable on Hercules, CGA
and VGA or EGA in sixteen colours, with the speaker or AdLib, the black box
and the debugger; [../REGULUS-SPEC.md](../../REGULUS-SPEC.md) is the contract
for all of it, and where this plan and the SPEC differ the SPEC is right.
What remains is Wave 6 - the final pass, which plan 10.1 defers to once
before the merge and the other phases share - the section 12 acceptance
(the frame rate is MEASURED and not met with a backdrop: REGULUS-PLAN
*Where we are*), and a few planned pieces never built (locked playback,
the field benchmark's script and `RRBENCH.TXT`, the `REC` module, the
manual). So this plan stays in `docs/plans/` while Wave 6 is open; the
remainders are in REGULUS-PLAN's *Owed* list. Notes marked *As built*
below are the re-sync's; the text around them is the plan as written.

The whole-game plan is
[REGULUS-PLAN.md](../REGULUS-PLAN.md); read its sections 4 (segments), 5 (the
frame loop) and 6 (determinism) first, because this document builds on them
and does not repeat them.

Figures are **measured** (quoted from this tree's own measurements on
MartyPC's 4.77 MHz 8088), **predicted** (arithmetic, not yet run) or
**a budget** (a limit we choose and gate). Clear Skies' rule applies to
every prediction: *everything costs about twice what the instruction count
says* (SPEC.md 88). The predictions below already use its measured unit
costs: ~180 cycles for an `imul`, 25-30 for a memory-operand instruction.

---

## 1. What Phase 1 delivers: Skirmish

A complete small game.

- Title screen with an attract demo, then **Skirmish setup**: pick one of
  three player ships, one of three enemies and a backdrop.
- The fight: one enemy ship, up to four backdrops around the area with one
  in view at a time (a sun, a planet, a nebula, a station), space dust,
  beams and bolts, shields and hull, an explosion, a result screen.
- Pitch, yaw and roll; forward and reverse thrust.
- A cockpit: the 3D view in part of the screen, static art and instruments
  in the rest.
- Hercules, CGA, and VGA or EGA in 16 colours at 320x200.
- Sound effects on the PC speaker and on AdLib; title and combat music if
  the budget allows.
- The black box: every flight is recorded, and one key saves it to send.
- Locked playback, a field benchmark, and the debug module.

Not in Phase 1: areas and travel, the subspace overlay, docking, trade,
outfitting, the galaxy. Phase 1 reserves what they need (section 13).

*As built (SPEC 12, 13, 14, 15, 16): all of the list above, with these
differences - the attract demo is one shipped recording, a Skirmish fight
(SPEC 15.3); the options are the GRAPHICS options F1-F3 and sound/music
toggles (SPEC 15.7), not a keys page; "one key saves" is F9, with no frame
dump beside the file; locked playback and the field benchmark were not
built (the benches host-step the game instead, SPEC 6.5). Wave 7 added the
missile, flares, the hit flash, portraits and comms.*

---

## 2. The frame budget

15 fps is **318,182 cycles** a frame. For scale: Clear Skies spends
88 to 179 ms in its scene stage alone, on up to 47 objects and a filled
horizon (*measured*, SPEC.md 88). We draw two objects and no horizon.

A fight while turning, a mid-sized ship and a planet both in view,
**predicted**:

| stage | cycles | share | how it is bounded |
|---|---|---|---|
| simulation, 2.43 ticks | 24,000 | 7.5% | 10,000 a tick (a budget) |
| transform, ship | 20,000 | 6.3% | 20 vertices, 24 faces at most |
| transform, backdrop | 2,000 to 18,000 | 0.6-5.7% | a disc, or a station mesh |
| raster, ship | 45,000 | 14.1% | the apparent-size ceiling (section 5) |
| raster, backdrop | 20,000 to 50,000 | 6.3-15.7% | redrawn only when it moves |
| erase in the compose buffer | 15,000 | 4.7% | two bounding boxes |
| present | 45,000 | 14.1% | Hercules, CGA: two dirty rects copied, not the view. 16-colour: no copy, but the page flip waits for retrace, about 34,000 on average at 70 Hz |
| dust, 24 particles | 10,000 | 3.1% | fixed count |
| bolts, beams, effects | 6,000 | 1.9% | at most 6 bolts |
| instruments | 8,000 | 2.5% | one instrument a frame |
| loop, input, sound and music, boundaries | 8,000 | 2.5% | 16 far calls at most |
| **total** | **203,000 to 249,000** | **64-78%** | |

So the arithmetic says 19 to 24 fps, and the doubling rule says 10 to 15.
**That is the honest position: 15 is reachable and not assured**, and the
plan is built so that the gap is closed by data rather than by redesign:

| lever | what it is | cost to pull |
|---|---|---|
| apparent-size ceiling | the largest a ship is ever drawn | one table |
| view geometry | the 3D view's size per adapter | one table row |
| level-of-detail thresholds | when a model drops to fewer faces | one table |
| face budgets | faces per model per level | the model files |
| the governor | drops detail when a frame runs long (4.9) | built in |
| compiled models | a model's vertex code emitted by the host tool | a reserved story |
| direct-to-page on a lone Hercules | page flip instead of compose and blit | a reserved story |

*As built: the prediction was optimistic. MEASURED on the bad scene (SPEC
6.5, re-taken on `74d9dd556`), a frame is 325k on CGA, 365k on Hercules and
294k on VGA with no backdrop, 367k / 414k / 332k with a planet: 15 fps is
reached on VGA in empty space, 12 on Hercules in empty space, and not with
a backdrop. Of the levers: direct-to-page on a lone Hercules was BUILT
(R3DK, SPEC 8.4) and the VGA flip no longer waits (SPEC 8.3); the
backdrop interlace was built as an OPTION (F1, on by default on Hercules
only); the gunship model economy was declined by the owner; compiled
models were never taken; the rest are open (REGULUS-PLAN *Owed*).*

### 2.1 Decision measurements

CLAUDE.md allows a measurement mid-work when the number decides a design.
These are taken **once**, in the wave named, by the agent choosing, and
written into its report:

| id | question | wave |
|---|---|---|
| D1 | the rasteriser's fixed cost per polygon and per row, 1bpp and 2bpp | 1 |
| D2 | compose-and-blit against the present budget, per adapter | 1 |
| D3 | the Hercules view size that holds the budget | 2 |
| D4 | does a 36.4 Hz tick look smooth at 12-15 fps, or is 72.8 Hz wanted; and what three-axis turning costs a tick, which decides whether roll is always on | 3 |
| D5 | table-driven vertices against compiled models | only if D1-D3 leave a gap |
| D6 | the 16-colour planar core on an 8088: fixed cost per polygon and per row on a VGA and on an EGA, and the page flip's wait. Decides whether Tier A colour is 16 or the 4-colour fallback | 1 |

*As built: D6 was taken and decided Tier A's colour - sixteen (SPEC 8.3;
the "EGA" figures are the bit-mask path run on a VGA, MartyPC having no
EGA). D1 to D5 were not reported under those names: related figures are
SPEC 6.4 and 6.5 (the frame's stages), 8.3, and 12.5 (the tick), D3's
Hercules view size stayed at its start values, and D5 (compiled models)
was never taken (diary, *Tested and not tested*).*

---

## 3. Video

### 3.1 Modes and geometry

| adapter | fsx mode (SPEC.md 53.4) | pixel format | 3D view (start values) | present |
|---|---|---|---|---|
| Hercules | `FSXM_HERC` 720x348 | 1bpp, 4 banks | 448x208, 56 bytes a row | compose and copy |
| CGA | `FSXM_CGA320` 320x200 | 2bpp, 2 banks | 256x128, 64 bytes a row | compose and copy |
| VGA, EGA | `FSXM_VGA0D` 320x200 | 4 planes, 8 pixels a byte | 256x128, 32 bytes a row | page flip (kernel item K3a) |
| VGA, EGA, fallback | `FSXM_CGA320` | 2bpp, own palette | as CGA | compose and copy |

Everything in that table but the mode is **data**: a geometry record per
adapter (view origin, size, focal lengths in x and y for the pixel aspect,
panel layout). D3 tunes the Hercules row.

There are **three raster cores: 1bpp, 2bpp and planar**. They share the
transform, the culling, the edge walk and the span list; they differ in how
a span becomes bytes.

### 3.2 Colour: sixteen from the start

- **Regulus-16** is one palette of 16 roles: black; four hull greys up to
  white; two steel blues; two reds; orange and yellow for suns, fire and
  alarms; two greens for the instruments; cyan for shields and beams; two
  violets for nebulae. Wave 0 fixes the values and the table lives in
  `tools/rrtables.py`.
- A face has a **material** and the frame gives it a **shade**. An ink
  table per adapter maps (material, shade) to what the core writes:

| adapter | an ink is |
|---|---|
| VGA 16-colour | a colour index; the DAC holds Regulus-16 |
| EGA 16-colour | the nearest of the card's fixed 16 colours |
| CGA 2bpp | four pattern bytes: a colour, or two colours dithered |
| Hercules 1bpp | four pattern bytes: an ordered dither level |

- The cockpit art is authored in 16 colours and converted for CGA and
  Hercules by the deterministic converter, with a hand-made monochrome
  asset where the conversion reads badly.

### 3.3 Present: two ways, by adapter

**Compose and copy (Hercules, CGA).** Neither of the owner's 5150's
adapters has a second page (overall plan, section 3), so:

- The renderer draws into **COMPOSE**, a linear RAM buffer the size of the
  view, with a plain row stride and no banks.
- It emits a short **dirty list**: up to 8 byte-aligned rectangles and a
  list of single bytes for dust.
- `VID` copies each dirty rectangle to the card, a row at a time, through a
  table of card row offsets built at the mode set. The bank interleave
  lives in that table and nowhere else.

A pixel on the glass is written once per frame and is never blank between
an erase and a draw, which is PERFORMANCE.md's rule 2. Tearing is possible
on a single page; flicker is not. Measured guidance: Clear Skies' Hercules
blit costs about 490 cycles a row plus 40-49 a word (SPEC.md 88), with
per-row span unions. A plain rectangle copy should have a much smaller
fixed part; D2 measures it.

**Page flip (16-colour).** Four planes cannot be composed in RAM and copied
at any sane cost, and the mode has pages to spare. So the planar core draws
straight into the hidden page and `OSAPI_FSX_PAGE` shows it.

- A solid span is written with the card's set/reset colour: **one byte
  covers 8 pixels in any of 16 colours**, so the middle of a span is a
  `rep stosb` over a quarter of the bytes CGA needs. No dithering is
  needed, because shades are colours.
- Span ends need a masked write. A VGA does it in one instruction with
  write mode 3; an EGA has no write mode 3 and goes through the bit-mask
  register. D6 measures both and decides whether that is one path or two.
- **Each page keeps its own history**: its own erase boxes, dust pixels and
  instrument keys, because a page shows the frame before last (CLAUDE.md,
  *Damage history belongs to each VRAM page*). The static cockpit art is
  put on both pages once.
- The flip waits for the retrace that latches it, so the frame rate lands
  on a divisor of the refresh.

This is where kernel item K3a is needed: `OSAPI_FSX_PAGE` flips Mode X and
Hercules today, not mode 0Dh, and the mode is not yet offered on an EGA.
Private CRTC flips are not an alternative (CLAUDE.md, *Fast fullscreen VRAM
games*).

**If D6 fails**, a VGA or EGA in Tier A takes the last row of 3.1: the CGA
core, with the four colours reprogrammed (the DAC on a VGA, the attribute
controller's palette registers on an EGA). The planar core is then finished
for Tier B instead. Nothing in the content changes.

### 3.4 The panel and the text

The cockpit art is an asset per adapter, compressed, expanded straight to
the card once at the mode set. Instruments are small opaque redraws, each
with a cached key, **at most one instrument a frame**, in priority order.
Clear Skies' moving attitude indicator cost 41 ms a frame until it was
keyed (SPEC.md 88); nothing here redraws without a changed key.

Text uses the kernel's 8x8 glyph data, copied through `OSAPI_FONT_GLYPHS`
before the mode set, because the desktop's drawing slots are illegal in a
foreign mode (SPEC.md 53.7).

---

## 4. The renderer (`R3D`)

The design exploits four facts no general 3D engine can assume: at most
two objects; objects are never partly behind the eye; a ship is small
compared with its distance; and models are ours to shape.

### 4.1 Everything arrives in view space

The simulation keeps every object relative to the player, in the player's
frame (section 6). The SCENE packet therefore already holds view-space
centres and orientation bases. **There is no camera matrix and no
world-to-view transform.** Clear Skies pays 9 multiplies a vertex for that
(SPEC.md 88).

### 4.2 Weak perspective

An object's depth is small against its range, because ships cannot come
closer than the bump range (section 5). So one scale is computed per
object, from its range, and applied to the whole model:

```
    screen = centre + scale * (a*X + b*Y + c*Z)      x and y components only
```

where X, Y, Z are the object's basis vectors and (a, b, c) a vertex. There
is **no divide per vertex**. The centre is projected once per object.

### 4.3 Lattice models

A model's vertices lie on a small integer lattice, each coordinate in
-15..15. Per object, per frame:

1. Scale the basis: six multiplies give the screen x and y of one lattice
   step along each axis, in 1/16 pixel.
2. Build multiples by repeated addition: `k*X`, `k*Y`, `k*Z` for k up to
   the model's own extent on that axis (its header says).
3. Each vertex is then **three table reads and two adds per component**.

Predicted: about 400 cycles a vertex against Clear Skies' measured 1,678.
Clear Skies found lookup tables losing to `imul` because of index
arithmetic; here the index is the model's own byte, used directly, and the
operation replaced is three multiplies rather than one. D1 confirms it or
D5 replaces it.

### 4.4 Culling and shading without a multiply per face

Under weak perspective the view direction is one vector in the object's own
space: the z components of its basis. A face's normal is a small integer
vector, so `N . view` is three reads from a multiples table and two adds. A
face is drawn when the sign says it faces the eye.

Shading is the same sum against the light's direction in object space. The
result picks one of eight **inks** for the face's material.

`tools/rrmodel.py` quantises each normal and **proves** the quantised
cull agrees with the exact one over a sampled set of orientations, except
within a sliver threshold where the face is edge-on and invisible either
way. A model that fails is refused at build time.

### 4.5 Hidden surfaces without sorting

A model is one to four **convex hulls** (a body, wings, pods). Inside a
convex hull, culling back faces is exact and no order matters. Between
hulls, the model compiler finds separating planes and emits the draw order
for each combination of their signs; at run time up to three plane tests
choose an order from a table. No per-frame sort, no depth buffer.

Between the two objects, the farther centre is drawn first.

### 4.6 No clipping against the eye

Ships and stations cannot come within the bump range, and an object whose
centre is not well in front of the eye is not drawn at all. So **no
polygon is ever clipped against a near plane**, and Clear Skies'
per-face Sutherland-Hodgman pass and its 8-10 ms of frustum clipping
(SPEC.md 88) have no counterpart here. Spans are clamped to the view's
edges in the span loop, which is two compares.

### 4.7 The rasteriser

Convex polygons of 3 to 6 vertices, drawn into COMPOSE.

- Find the top vertex; walk the left and right chains. Winding says which
  chain an edge is on, so there is no min/max per row (Clear Skies' form).
- An edge's slope is 8.8 fixed point from a reciprocal table of its height:
  one multiply an edge.
- Each row: two adds step the edges, then the span is written inline: a
  masked first byte, `rep stosw`, a masked last byte. The fill byte is the
  ink's pattern for `row & 3`.
- An ink is four pattern bytes (1bpp: an ordered dither level; 2bpp: a
  colour or a two-colour dither). `tools/rrtables.py` builds them.

Budgets, to be confirmed by D1: **2,500 cycles fixed per polygon and 200 a
row** for a ship-sized span. Clear Skies' polygons average 16,500 cycles
with clipping and row marking (SPEC.md 88).

### 4.8 Levels of detail

Each model has three levels: **near** (at most 24 faces, 20 vertices),
**mid** (12 faces), **far** (6 faces). The level follows the apparent size.
A locked target is never drawn smaller than the far level's floor of about
10 pixels (section 5).

### 4.9 The governor

When frames take 3 or more ticks for several frames running, the governor
raises a detail bias: the ship drops a level sooner, the backdrop loses its
dither or a level. When frames take 2 or fewer, it lowers the bias. It
changes pictures only, never the simulation, and locked playback pins it.

### 4.10 Erase and redraw

Per frame, in COMPOSE:

1. Black out last frame's dust pixels.
2. Black out the bounding box of every object that **changed**. An object
   whose placement and orientation key did not change, and whose box no
   changed object's box touches, is left alone and costs nothing.
3. Plot this frame's dust, skipping pixels inside a live object's box.
4. Draw the changed backdrop, then the changed ship (or in depth order).
5. Draw bolts, beams and sparks; each records a small rectangle.

A sun that is not moving on screen is not redrawn. Turning redraws
everything, and the budget in section 2 is the turning case.

Under the page flip the same five steps run against the hidden page with
that page's own lists, so an object is "unchanged" only when it has not
changed for two frames.

### 4.11 Backdrops

An area holds **up to four backdrops**, each a direction on the sphere (a
station also has a true position). They are placed so that no two can be on
screen together, and `tools/rrmodel.py`'s area check refuses a set that
breaks the rule: every pair must be further apart than the view's
circumscribed cone plus both angular sizes, which holds under any roll.

Each tick the four directions rotate with everything else. Each frame, "is
it in view" is a few compares per backdrop; only the one in view is
transformed and drawn. If a station's drift ever brings two into view, the
arbiter draws one and shows the other as a few-pixel glare.

**Every kind is built to turn and roll**, so none is a bitmap with a fixed
up:

| kind | drawn as |
|---|---|
| sun | a filled disc from a half-width table, a solid ink, a small flare |
| planet | a disc, and its night side as a second disc offset along the direction to the sun: the lit shape is where the two differ, at any angle |
| nebula | a cluster of up to six dithered discs, each with its own direction |
| station | a lattice mesh, weak perspective, slow spin, its own bump range |
| background ship | a lattice mesh at the mid level |

A backdrop on the sphere only pans and never changes size in Phase 1, so a
disc's spans come from a table for its radius.

### 4.12 Dust

The classic: each particle has a screen position and a depth. Forward speed
moves it outward from the centre in proportion to its nearness; pitch and
yaw shift every particle by the turn; roll turns every particle about the
centre by a small angle; a particle that leaves the view or
reaches the eye respawns. 24 particles, shift-and-add only. Dust is
cosmetic: it uses the cosmetic generator and never touches STATE.

At speed zero the dust is still. In reverse it converges. That is the
player's whole sense of speed and heading, so it is tuned by eye in Wave 2.

### 4.13 Markers and lines

`R3D` has a line primitive with fast horizontal and vertical paths. Phase 1
uses it for the target bracket, the lead indicator and beams. Phase 2's
subspace overlay is the same primitive drawing squares at projected
directions, which is why it is specified now.

---

## 5. Fuzzy distance: the engagement envelope

The brief: action is only interesting nearby, so in a fight you can only
get so far from the other ship, and it must stay readily visible and
believable.

### 5.1 The design in one paragraph

**Bearing is always true; apparent size is clamped.** The simulation keeps
the enemy's true relative position. The renderer draws it in its true
direction, at a size given by a range curve that is honest in the middle
and flattens at both ends. Ships cannot overlap, and a fight that truly
separates ends by an event rather than by a dot shrinking forever.

### 5.2 The bands

True range r, in half-metre units. All values are tunables in one table.

| band | true range | what happens |
|---|---|---|
| **bump** | below 150 m | shields repel: the ships are pushed apart along the line between them and both take a little shield damage. Nothing is ever nearer than this |
| **fight** | 150 m to 2.5 km | size follows 1/r toward 2.5 km and bends smoothly onto a **ceiling** toward 150 m (the second tuning, below). All the gunnery happens here |
| **stretch** | 2.5 km to 12 km | size falls slowly toward the **definition floor**; the ship never loses its shape (below) |
| **break** | beyond 12 km for 5 seconds | contact is lost: the enemy jumps out, or the player has escaped |

**The definition floor (the owner's concern, and the first thing tuned on a
playable build).** A ship at 2.5 km must not be a small dot, and Wire Arena
is the warning: its figures lose definition halfway across a small arena.
So the floor is set by *readability*, not by a pixel count picked in
advance: a locked target is never drawn smaller than the size at which its
silhouette, its facing and its hull shading still read, and it never drops
to the far level of detail. The starting value was about a sixth of the
view's height at the end of the fight band and about an eighth at the
floor. **The second tuning (2026-12-05), after the first contact sheets:**
the ship's length is about **a half** of the view's height at 150 m (a
ceiling: honest 1/r would make it nearly three), **a third** at 2.5 km and
**a quarter** at the 12 km floor - `CEIL_FRAC`, `FIGHT_FRAC`, `FLOOR_FRAC` in
`tools/rrtables.py`, which `tools/rrsim.py` imports, so the apparent radius
the simulation hits and the size the renderer draws are one curve. The ceiling is
also the ceiling on raster cost (5.4). **The third tuning (2026-12-05),
after the owner's first flights:** fights sat at 200-800 m (inside 1 km for
96-97% of ticks), where that curve was nearly flat. Four anchors now: **a
half** at 150 m, **a third** at 1 km, **a quarter** at 2.5 km and **an
eighth** at 12 km, which is an approach and not a fight (`SIZE_ANCHORS`: a
monotone cubic through them in log range and log size).

### 5.3 Why it reads as real

- **Size always moves the right way.** The curve is monotone, so closing
  always grows the target and opening always shrinks it.
- **Perspective already hides range at distance.** Size goes as 1/r, so far
  away a large change in range is a small change in size. The stretch band
  exaggerates what the eye already expects.
- **There is nothing to compare against.** Space has no ground. Own speed
  is read from the dust and range from the target's size, and those are the
  only two cues.
- **The fiction covers both clamps.** Shields repel, so ships do not
  overlap. The cockpit's tracking optics hold a *locked* contact at a
  readable size, so only the locked target is magnified and the range
  readout still shows the true figure.
- **The enemy behaves as if the envelope were natural.** In a fight it
  turns back and makes another pass instead of flying straight away. When
  it does run, it visibly charges a drive and jumps, which ends the
  encounter with an event.
- **A close pass is a moment, not a glitch.** At the bump range the enemy
  crosses the view fast and large, then is behind you; the scanner shows
  where.

### 5.4 What it buys the engine

The ceiling on apparent size is the ceiling on raster cost, and the floor
on range is why nothing is clipped against the eye. The same table that
makes the fight believable is the first performance lever in section 2.

### 5.5 Implementation

- `tools/rrtables.py` builds a two-zone table from range to scale: fine
  steps through the fight band, coarse through the stretch band. The
  perspective divide and the compression are one lookup.
- The simulation uses the same table for the target's apparent radius in
  normalised view units, so **what you see is what you can hit**, on every
  adapter.
- Range is an integer approximation of the vector's length, defined in
  `rrsim.py` and identical in the assembly.

---

## 6. The simulation (`FLT`)

### 6.1 Flight

Simple by instruction: forward thrust, reverse thrust, turn. Roll is in,
as the owner asked, provided D4 shows it does not cost the tick budget.

- The ship has a heading and a **scalar speed along its nose**. There is no
  drift and no thruster model: turn, and the velocity follows.
- Controls: pitch, yaw, roll, thrust up, thrust down, fire primary, fire
  secondary, next target. One input word a tick.
- The tick is **36.41 Hz** (overall plan, section 5). Turning is a
  small-angle rotation by a power of two (1/64 or 1/32 radian a tick, about
  33 or 65 degrees a second), so a rotation is shifts and adds:

```
      x' = x - (z >> k)
      z' = z + (x' >> k)        (the second line uses the NEW x)
```

  That form has determinant exactly 1, so vectors do not spiral; a
  deterministic re-orthonormalisation of each basis runs every 64 ticks.
- **The player never moves or turns in the data.** A turn rotates every
  other vector the opposite way; thrust subtracts the speed from every z.

Vectors rotated each turning tick: the enemy's position and three basis
vectors, each bolt's position and velocity, four backdrop directions, a
station's position and basis. About 24 vectors, *predicted* 4,000 cycles a
tick for each axis that is turning. Roll is a third axis and costs nothing
on a tick that does not roll; all three held at once is about 12,000, over
the 10,000 budget, so low-priority vectors (bolt velocities, backdrops out
of view) rotate on alternate ticks by a doubled angle, which stays
deterministic. D4 measures it. If roll still costs too much on an 8088 it
becomes an option that is off there.

### 6.2 The ship stat block

Combat reads a ship only through this record. Outfitting (Phase 4) will
derive it from a hull and its modules; Phase 1 ships three presets for the
player and three for enemies.

| field | meaning |
|---|---|
| speed max, reverse max, acceleration | per tick |
| turn class | which power-of-two rate, and a duty cycle for in-between rates |
| shield max, recharge, recharge delay | |
| hull max | |
| energy max, recharge | weapons and boost draw on it |
| weapon mounts x 2 | kind (beam or bolt), damage, cooldown, energy, range falloff |
| model, hit radius, bump radius | |
| AI profile | enemies only |

### 6.3 Weapons

- **Beam**: instant. It hits when the target's centre is within its
  apparent radius of the crosshair, in normalised view units. Damage falls
  off with true range. Drawn as a line for a few frames.
- **Bolt**: an object with a position and a world velocity, at most 6
  alive. It is fired at a lead point; if the target then changes speed or
  heading it misses, so **turning dodges**. A hit is a pass within the hit
  radius.
- Damage goes to shields, then hull. A shield hit flashes the instrument; a
  hull hit shakes the view for a few frames (a cosmetic offset in `VID`).
- Hull at zero: an explosion (sparks and a flash, cosmetic) and the result.

### 6.4 The enemy

A state machine, deciding at 9.1 Hz (every fourth tick):

| state | does |
|---|---|
| APPROACH | turn toward the player, close to the fight band |
| ATTACK | hold the player near its nose, fire when aligned |
| BREAK | after a pass or under fire, turn away for a set time |
| CIRCLE | hold range and angle, for ships that fight at distance |
| EVADE | jink when the player's nose is on it |
| FLEE | hull low: run, charge the drive, jump out at the break band |

Steering is "turn toward a wanted bearing at the ship's turn class". An AI
profile is a small table of thresholds and timers, so the three Phase 1
enemies are data: a **fighter** (fast, fragile, passes), a **gunship**
(slow, circles, bolts), a **raider** (flees early).

Every random choice draws from the simulation generator, one draw per
decision, as isoTron's rule has it.

### 6.5 What the simulation publishes

Each frame `FLT` writes the SCENE packet: for each of the two object
slots (the primary, and whichever backdrop is in view) its kind, model,
level, view-space centre, basis, scale index and flags; glare points for
backdrops out of the draw; the dust's speed, turn and roll; the bolt list;
the marker list; event flags for sound and effects; and the instrument
values. `R3D`, `VID` and `SND` read it. Nothing flows back.

---

## 7. Sound and music (`SND`)

The overall plan's section 5.1 is the design; this is Phase 1's share.

- **Effects on both backends**: beam, bolt, shield hit, hull hit,
  explosion, lock, alarm, low-energy warning. Each is a row with a speaker
  tone table and an FM patch with its notes. `SND` picks the backend at
  launch from `OSAPI_SND_CAPS` and falls back to the speaker when no sound
  driver is loaded.
- **Speaker**: `OSAPI_SND_TONE` with a priority per effect (SPEC.md 34.3),
  called only when the note changes. About 2,000 cycles a call (*measured*
  by Clear Skies).
- **AdLib**: the chip claimed through `SOUND.DRV` and written as batched
  register pairs (SPEC.md 34.12). Channels are split: effects keep three,
  music takes the rest.
- **Music**: a pattern sequencer and two tracks, title and combat, as
  assets. It lands in Wave 5 and only if the final-pass budget has room; on
  the speaker it plays on the title and result screens only.
- An engine note that follows speed is optional on both backends.
- Sound is cosmetic: it reads SCENE's event flags and never writes STATE,
  so a recording replays identically with sound on, off or on another card.

---

## 8. Modules in Phases 0 and 1

| module | slot | holds | budget |
|---|---|---|---|
| spine | - | bracket, loop, module manager, services, input, taps, debug block | 12KB |
| `VID` | V | mode set, palette, present (copy and flip), panel art, instruments, text | 16KB |
| `R3D` | W2 | transform, cull, hull order, three raster cores, discs, dust, lines, effects | 32KB |
| `FLT` | W1 | flight, envelope, weapons, AI, SCENE writer | 28KB |
| `SHL` | M1 | title, attract, Skirmish setup, result, options | 24KB |
| `SND` | S | effects, music sequencer, speaker and AdLib backends | 12KB |
| `REC` | X2 | the black box: recording buffer, file format, playback feed | 8KB |
| `DBG` | X1 | mailbox, stepping, dumps, invariants, overlay, benchmark report | 16KB |

`REC` is always loaded, so the black box is always running. `DBG` has a
slot of its own, so debugging a recording never evicts the recorder.

`R3D` carries three raster cores. If it passes 75% of its slot, the cores
are the first split: a machine only ever needs one, so each becomes a
module of its own for the W2 slot's raster half, loaded for the adapter in
use.

Shared data: STATE (8KB), SCENE (2KB), COMPOSE (16KB), TABLES (8KB), MODELS
(16KB). Predicted launch total with a 64KB module cache: 262KB of the 448KB
ceiling.

*As built (SPEC 2, 7.4, 11.5): the budgets above are gone - since `RR_ABI`
34 each slot is its largest occupant rounded to a KB (V 14, W1 18, W2 35,
M1 19, S 10, X1 4KB today) and the gate fails only at a 64KB segment. `REC`
was never built: the black box is FLT's, recording into STATE (SPEC 15.4),
and slot X2 is an empty 1KB. `DBG` is the overlay and two mailbox commands;
the mailbox itself is the spine's (SPEC 9, 16). R3D was split by FORMAT
rather than by core - four builds of one source, R3DK, R3DH, R3DC, R3DP
(SPEC 11.5) - and VID into VIDH, VIDC and VP. STATE is 10KB and MODELS
28KB; the launch claim is 243KB plus a 10KB spine against a measured 454KB
ceiling (REGULUS-PLAN *Where we are*).*

---

## 9. Host tools

| tool | does |
|---|---|
| `tools/rrmodel.py` | compiles a text model to a lattice mesh: checks convexity, quantises normals and proves the cull, finds hull orders, builds three levels, reports face and vertex counts against budget |
| `tools/rrtables.py` | sine, reciprocal, range-to-scale, disc half-widths, inks; each table also importable by the reference tools |
| `tools/rrsim.py` | the reference simulation tick; plays an `.RRC` and prints checkpoints |
| `tools/rrrender.py` | the reference renderer: SCENE packet to compose buffer, and a PNG |
| `tools/rrprobe.py` | finds the debug block in a running guest, reads state, sends mailbox commands |
| `tools/rrpack.py` | data packs and the cockpit art converter |

*As built: no `rrpack.py` - the cockpit art is `tools/rrpanel.py`, the
portraits and comms `tools/rrface.py`, and no data pack exists. Added:
`rrexact.py` (R3D against `rrrender` on the guest), `rrbench.py` (the bad
scene), `rrbudget.py` (the layout and its gate), `rrsong.py` (the songs).
REGULUS-PLAN 14 has the whole list as it stands.*

Artwork is source: the cockpit art and any generated images keep their
prompt and their selected source, and runtime assets are built by a
deterministic converter, with explicit monochrome assets for Hercules.

---

## 10. Waves

One draft PR, one branch, a wave a push. Each wave's stories are sized so
that independent agents own **separate files**; module boundaries are also
ownership boundaries. Per CLAUDE.md, a wave verifies on the host and by one
boot to look, and **names** the rows; the soak union and `test-full` run
once, after Wave 6.

*Where the waves stand (2026-12-07): Waves 0 to 5 and 7 are BUILT; Wave 6
is OPEN. The commits name features, not waves, so their exact boundaries
are not recorded (diary, *What the record does not say*).*

### Wave 0 - contracts and skeleton

*BUILT (`c6ba47cdc`, the walking skeleton; SPEC 1-10; K3a `fea3325f8`).
Not done: K1 as a shared helper; K3a's kernel bytes never reported; the
EGA run on a real EGA (MartyPC has none).*

- `docs/REGULUS-SPEC.md`: the module ABI, slots and budgets, `rrabi.inc`'s
  layouts (STATE, SCENE, dirty list, debug block), the recording format,
  the determinism rule, the stat block. A SPEC.md pointer section.
- Read SPEC.md 53.2.3 in full and settle kern_mega's module loads (K4).
- K1, K2 and K3a from the overall plan. K3a's kernel bytes are measured
  and reported on all four budgeted kernels.
- Regulus-16: the palette's values and the ink tables' format.
- The spine, the arena, the module loader, `rr_mcall`, the mode table.
- `VID` bring-up: the mode set and a cleared view on Hercules, CGA, VGA
  and EGA, with the page flip working on the last two.
- The debug block, the taps, `rrprobe.py`, a `DBG` that pauses and steps.
- The Makefile target, `make regulusdisk`, the budget gate.
- **Done when**: the package launches on Hercules, CGA, VGA and EGA,
  shows an empty view and panel, exits cleanly, and the budget table
  prints.

### Wave 1 - the rasteriser

*BUILT (SPEC 8.3, 11; R3D byte-exact against `rrrender` through
`rrexact.py` on all four raster cores). D6 taken; D1 and D2 not reported
under their names.*

- `rrtables.py`, `rrmodel.py` and the first model.
- `rrrender.py`, then `R3D`'s transform, cull and the three raster cores,
  matched to it byte for byte on pinned poses.
- Compose and copy with the dirty list; the page-flip path with per-page
  history.
- **D1, D2 and D6 are taken here.** D6's answer fixes Tier A's colour arm
  before any art is converted.
- **Done when**: a ship turns in the view under `DBG` on every adapter, and
  the guest's compose buffer equals the reference's on a pose set.

### Wave 2 - the scene

*BUILT (SPEC 11, 13), except locked playback with golden frame checksums:
the scenes are pinned through SCENE by `rrexact.py` instead. D3 not
reported; the Hercules view kept its start size.*

- Level of detail, hull order, the second object slot, backdrops, dust,
  lines and markers, the erase rules, the governor.
- The cockpit art and the instrument framework.
- **D3 is taken here.**
- **Done when**: a scripted scene (ship plus planet, turning) plays under
  locked playback with golden frame checksums on every adapter.

### Wave 3 - flight and the envelope

*BUILT (SPEC 12, 15.4; FLT bit-exact against `rrsim`; the black box saves
with F9 and replays tick for tick). No frame dump is saved beside a flight.
D4's answer is in the design: 36.4 Hz ticks, roll always on (SPEC 12.5,
12.5.1).*

- `rrsim.py`'s tick, then `FLT`: flight, the player frame, rotations, the
  envelope, the range table, the bump.
- Input, including roll. The black box: always-on recording, the save
  key, the frame dump, playback, checkpoints. From here on, anything that
  breaks on the owner's machine can be sent as a file.
- **D4 is taken here.**
- **Done when**: a recording of free flight around a passive enemy plays
  back with every checkpoint equal in guest and reference.

### Wave 4 - combat

*BUILT (SPEC 12.7, 13, 14).*

- The stat block and the presets, weapons, damage, the AI and its three
  profiles, the explosion.
- `SND`: effects on the speaker and on AdLib.
- The instruments: speed, energy, shields, hull, target, scanner.
- **Done when**: a full fight can be won and lost, and three recorded
  fights replay to their checksums.

### Wave 5 - the shell

*BUILT (SPEC 14, 15): the title, the attract demo, Skirmish setup, the
result, the options page (graphics options and sound toggles; no keys
page), music on both backends (eleven pieces by now). NOT built: the field
benchmark and `RRBENCH.TXT` (the benches run on MartyPC through the
mailbox instead). The station model is R3D's fourth built-in; the other
ship and station models arrived as Phase 2's PROPS (REGULUS-PROPS.md).*

- `SHL`: title, attract demo from a shipped recording, Skirmish setup,
  result, options (keys, sound, detail).
- The field benchmark and `RRBENCH.TXT`.
- The remaining ship and station models, and the backdrop sets.
- Music: the sequencer, a title track and a combat track, if the budget
  has room.

### Wave 6 - performance and finish

*OPEN. The frame-rate measurements per adapter have been taken (SPEC 6.5,
17.9.4) but not as a final pass, and none of the data levers is pulled;
flicker and pacing were measured for single items, not the game; the soak
union and `test-full` have not run; the diary is kept; no manual page. By
plan 10.1 this pass is the whole game's, once, before the merge
(REGULUS-PLAN *Owed*).*

- The final pass: the deduplicated soak union, `test-full` once, the
  MartyPC frame-rate measurements per adapter, flicker and pacing
  (`m.flicker`, `m.pace`), kern_mega's rows, the memory total, cleanup of
  every resource on exit.
- Tuning with the levers of section 2, in data.
- The diary brought up to date; the manual page.

---

### Wave 7 - closing the first round of combat (the owner, 2026-12-05)

Asked for after the first flights, before combat is left for the traversal
layer. NOT the balance pass - that comes after more features (the gunship is
mostly unusable by the player today, and that is known).

- [x] **A beam that misses is SEEN to miss.** Today a beam is drawn to the
  centre of the enemy whether it hit or not. A beam has a TARGETING AREA
  (a per-weapon number: a later beam upgrade widens it); inside it the beam
  locks to the ship and hits, outside it the beam is drawn where it was
  actually aimed and passes the ship by. *Done (`RR_SIMVER` 7, REGULUS-SPEC
  12.4, 12.7): the player's and the enemy's; drawn by today's lines.*
- [x] **A hit FLASHES the enemy**, at next to no cost: an ink swap for a
  frame or two, never a second draw of the ship. *Done: R3D patches its two
  ink sites for a flashing object (every face hull 7, REGULUS-SPEC 11.3.2),
  exact on all four paths; one test a frame when nothing flashes; the
  player's hit is the cockpit's HIT lamp (13.3).*
- [x] **Primary and ALT weapon on every ship.** Either may draw on the
  ship's energy (one pool) or on ammunition. The first alt weapon is a
  TRACKING MISSILE: very limited ammunition, locks on and follows the
  ship, drawn simply (not necessarily polygons). *Done in the simulation
  (12.7); R3D draws it as a MARK (11.3.2: a few pixels, yours and the
  enemy's apart by shape), `FL_MKLINES` 0.*
- [x] **FLARES**: an ammunition type; a flare distracts a missile. Both
  sides can carry missiles and flares. *Done in the simulation (12.7, F);
  a flare is a twinkling mark (11.3.2).*
- [x] **Ammunition on the cockpit** in little room: a SMALL FONT and/or a
  terse corner readout ("M 2  F 5"), because full-size text is huge on CGA.
  *Done: the small font (REGULUS-SPEC 13.4) and the readout where the
  target block's stripes were - `M2 F5`, the lock (`L...` to `LOCK`), the
  missile warning (`MSL!`, `LKD!`) - and the HIT lamp (13.3).*
- [x] **PORTRAITS**: the OWN and TGT bars get shorter and a portrait sits
  above each - the player's and the enemy's. They animate a couple of times
  a second: a glance, a grimace on a hit, a mouth opening when they speak.
  *Done (13.5): VANCE and KRAG out of `REGULUS.ART` in TABLES, overlays a
  box, idle glances and blinks on a cosmetic clock, a grimace on a hard
  hit, the pleased face on a kill, the mouth while speaking; option F3.*
- [x] **TAUNTS and communications** on the cockpit's message line. *Done
  (13.5): `comms.txt`'s pools by speaker, a hash of the fight's seed and the
  COMM serial, cooldowns, chances; the statuses that matter keep the line.*

Order: the simulation side first (aim and miss, hit events, missiles,
flares, ammunition - `tools/rrsim.py` then `rrflt.asm`), then what is drawn
(the flash, the missile, the small font and readouts, the portraits), each
measured on the bad scene (REGULUS-SPEC 6.5) with its options-off cost.

#### Wave 7 prototypes: two portraits and a first set of comms (2026-12-05)

Host-side ART and DATA only: no module reads them yet, and the cockpit is
unchanged (the mock-ups below paste the portraits over screenshots). Two
pilots - VANCE (the player) and KRAG (a raider) - stand for "a handful of
pilots per faction, each with their own art" later.

**The box, measured off `tools/rrpanel.py`'s layouts.** The 320x200 side
posts are only **31 pixels wide** (the view starts at x 32), so the portrait
is **24 x 28** (24 x 33.6 in square units at 320x200's 1.2:1 pixels), not
the 40-48 first guessed: at (4,22) left and (292,22) right, a 1-pixel frame
round it, the OWN/TGT label left where it is. The gauges then run from row
54 instead of 22: **97 rows become 65** (a third shorter). Hercules' side
consoles are 116 wide and its pixels 1.55:1, so its portrait is **48 x 44**
(the same 0.70 aspect as the LO one), byte-aligned at (48,120) and
(624,120) under the label well; its gauges run from row 170 instead of 122:
**101 rows become 53**.

**The frames.** A BASE face plus OVERLAY rectangles - an eyes box (brows and
eyes) and a mouth box - and a frame is the base with at most one overlay per
box: `neutral left right blink grimace talka talkb taunt`. Each pilot has
five eye overlays and four mouth overlays (nine). A frame change copies at
most two small rectangles of whole card bytes.

**Bytes per pilot** (`tools/rrface.py --sizes`; base + 9 overlays + a
100-byte header of frame table and overlay records):

| adapter | base | overlays | asset | with PackBits RLE |
|---|---|---|---|---|
| Hercules 48x44 1bpp | 264 | 180-200 | 544-564 | 525-567 |
| CGA 24x28 2bpp | 168 | 92 | 360 | 352-356 |
| mode 0Dh 24x28 planar | 448 | 248 | 796 | 766-793 |

RLE buys nothing on art this dense (0-4%), so the assets are stored raw;
the disk's own packing (`PKGZ`) is the place to win bytes. Mode 0Dh's rows
are pre-shifted to the screen's byte phase (x mod 8 = 4 on both posts), so a
24-pixel row is 4 bytes a plane; stored unshifted the base would be 336
and the blit would shift. All three renditions of one pilot are **~1.7 KB**; a
fight needs two pilots on one adapter, **at most ~1.6 KB** of a 16-24 KB
module slot; twenty pilots in all three renditions are ~34 KB of a 360 KB
disk.

**Style guide** (for the next pilots of each faction):

1. Palette roles: skin is `orange` lit, `yellow` highlight, `red1` shadow
   (Regulus-16 has no skin tone; bronze is the house look); `black` lines.
2. Head about 16 of 24 pixels wide (Hercules 28-34 of 48), crown in the
   top rows, shoulders in the bottom eight (twelve); eyes on row 9 (18-20).
3. Light from the upper LEFT, as the cockpit art (rrpanel's hilite edges).
4. Lines are 1 pixel and black; outline the silhouette against the ground.
5. The CHANNEL GROUND names the faction: player steel1 (CGA black,
   Hercules black), raider violet1 (CGA cyan, Hercules sparse dot).
6. One strong silhouette break per pilot (helmet and boom, crest, ...) and
   one face mark (scar, implant, patch) that reads at 1x.
7. CGA (palette 1): skin magenta, highlights and teeth white, the faction's
   gear in cyan or white, black for lines - by the pilot's `cga` map, with
   a `grid cga` patch for any pixel the map gets wrong.
8. Hercules is drawn, not converted: white skin, black lines, `h` (75%)
   for shade, `m`/`l` for cloth and texture, `=` for glass.
9. Eyes and mouth stay inside their boxes; an overlay draws only what moves
   (`_` = the base) so a pilot's overlays are small.
10. Every frame is looked at 1x and at the screen's aspect before it ships.

**Files.** `apps/regulus/art/pilots/<name>.face` is a pilot's whole art:
`pilot`, `faction`, `side` (0 own, 1 target), `box lo|herc eyes|mouth x y w
h`, `grid lo PART` (Regulus-16 role letters, 24 x 28 or the box), `grid cga
PART` (optional CGA patches, digits 0-3 and `_`), `cga LETTER COLOUR ...`
(the CGA map), `hpat LETTER b0 b1 b2 b3` (an 8x4 Hercules pattern), `grid
herc PART` (tone letters, 48 x 44 or the box) and `frame NAME eyes=PART
mouth=PART`. The asset `rrface.py --emit` writes is described in its
docstring (`RF`, version 1: header, frame table, overlay records, the base,
the overlays; planar data plane by plane). `apps/regulus/art/comms.txt` is
the comms: `voice NAME` pools of `TRIGGER  TEXT` lines - RAIDER, MILITARY,
PILOT and COMPUTER, 48 lines over twelve triggers - each line at most **20
characters** (the message line's 20 cells on every adapter) in VID's 32..95
glyphs, both checked by `--selfcheck`. Its header carries the rules proposal:
pools by pilot then faction, status messages own the line (KILL and DEATH
speak first), one speaker at a time with TALKA/TALKB while a line is up,
cooldowns and a shuffle bag so lines do not repeat, a chance per trigger,
and the flight's own seed so a recording replays the same lines.

**Regenerating everything** (`make regulus` builds the ART, the package's last part, with `--art`, REGULUS-SPEC 13.5; the converter is
standard library only, the mock-ups need PIL):

```
python3 tools/rrface.py --selfcheck            # every frame decodes to its art; comms fit
python3 tools/rrface.py --sizes                # the table above
python3 tools/rrface.py --emit build/rrgen/faces   # <PILOT>.herc / .cga / .p16
python3 tools/rrface.py --png DIR              # sheet-<pilot>.png: 1x, 4x, screen aspect
python3 tools/rrface.py --mock DIR --shot vga=VGA.png --shot cga=CGA.png \
        --shot herc=HERC.png [--taunt TEXT]    # mock-<adp>.png + anim-<pilot>.gif (2 fps)
```

The `--shot` images are MartyPC flight captures (`vga` 640x400, `cga`
640x200, `herc` 720x350, whose capture starts 16 pixels into the card's row).

## 11. Suite rows (named now, written with their waves)

*As built: the rows were written under other names, every one in the SOAK
tier - `t_regulus_budget`, `t_regulus_model`, `t_regulus_sim` (host);
`regulusflight` and `regulusframe` (the replay and the guest against
`rrsim`), `regulusexact` (the render), `regulusmods` (the slots, the PIN
residency, the cache), `reguluscockpit`, `regulussong` (sound),
`regulusmega` (kern_mega) and the Phase 2 and 3 rows (REGULUS-PLAN 14).
NOT written: locked playback's frame checksums (`regulus-frames`), a
performance row against the budget (`regulus-perf`: `rrbench.py` is a
measurement, not a row), `regulus-flicker`, `regulus-sky`.*

**These rows belong to the trailing test agent** (overall plan, 10.1): they
are written a step or two behind the work, not by the agents building it,
and any of them may be reshaped or dropped as the design moves.

Every row is written to docs/WRITING-TESTS.md: registered in the right tier
with a measured `secs`, driven through `tools/os88ui.py` and `rrprobe.py`,
waiting on the guest's tick counter, and **broken on purpose once to see it
go red**.

| row | tier | asserts |
|---|---|---|
| `t_regulus_budget` | fast | every module inside its slot, the spine under 12KB, ABI bytes agree |
| `t_regulus_model` | fast | every model compiles, is convex per hull, and its cull proof holds; every backdrop set keeps its separation rule |
| `t_regulus_sim` | fast | the reference simulator replays every shipped recording to its checksum (host only) |
| `regulus-boot` | soak | launches and exits on Hercules, CGA, VGA and EGA; the desktop is restored |
| `regulus-render` | soak | guest compose buffer equals the reference on the pose set, per raster core |
| `regulus-replay` | soak | guest replays each recording with every checkpoint equal to the reference |
| `regulus-frames` | soak | locked playback's frame checksums are the golden ones |
| `regulus-perf` | soak | frames per second and stage cycles per adapter, against the budget |
| `regulus-flicker` | soak | `m.flicker` on a turning fight: no transient pixels in the view |
| `regulus-mods` | soak | every module loads into its slot, swaps, and unloads; memory total unchanged |
| `regulus-box` | soak | the save key writes a flight that replays to the live game's own checksum |
| `regulus-sky` | soak | turning and rolling through a four-backdrop area never draws two |
| `regulus-sound` | soak | each event reaches the speaker and, with `SOUND.DRV`, the FM chip; a replay's checksum is the same with sound on and off |
| `regulus-mega` | soak | the same boot and one replay on kern_mega |

---

## 12. Acceptance for Phase 1

- A fight on the emulated 5150 at **12 fps or better on Hercules and 15 on
  CGA and in 16 colours**, measured in the final pass on a recorded turning fight, with the
  frame rate and the stage breakdown reported per adapter. If Hercules
  misses, the report says by how much and which levers remain.
- Every recording replays to its checksum on every adapter and on
  kern_mega.
- No module above 90% of its slot; the launch total within budget.
- The debug module can pause, step, pose and dump on a running game from
  the host, and a script run writes a benchmark report.
- A flight saved with the black box's key on one adapter replays to the
  same checksum on another.
- Effects play on the speaker and on AdLib.
- Exit restores the desktop, the clock, the FM chip and every claim.
- A run on the owner's real 5150 is **asked for**, not assumed
  (docs/FIELD-MACHINES.md).

*Where each stands (2026-12-07):* the frame rate is MEASURED (host-stepped,
not a recorded fight; SPEC 6.5) and **not met with a backdrop** - CGA 325k
(14.7 fps) empty and 367k with a planet, Hercules 365k (13.1) and 414k,
VGA 294k (16.2) and 332k; every shipped recording replays to its checksum
in `rrsim` and on MartyPC's three machines, and F9's flights replayed on
kern_mega (Bochs); the "90% of a slot" line is gone (slots are derived) and
the launch total is in budget; DBG pauses and steps through the spine's
mailbox, but the script run and its benchmark report were not built; a
flight saved on one adapter replays on another; effects play on both
backends; exit restores the desktop pixel for pixel and frees every claim
(`regulusflight`; the clock's and the FM chip's restoration were not
traced to a row by this re-sync); **the 5150 run has not been asked for yet.**

---

## 13. What Phase 1 reserves for later phases

| later need | reserved now |
|---|---|
| subspace overlay squares | the marker list in SCENE and the line primitive |
| the jump's zoom | discs take an angular size per frame, not a fixed one |
| stations you approach | the station backdrop kind and its own bump range |
| outfitting | the stat block is the only thing combat reads |
| more than one enemy in an area | the object slots are a list of two with an arbiter, not two hard-coded names |
| Tier B on a 286 | the planar core is geometry-driven; a wider mode is a table row and kernel item K3b |
| station and travel music | `SND`'s sequencer and its song assets |
| a second 3D engine | the W slots and the SCENE and dirty-list contracts |
| run and meta saves | STATE is already split into blocks with separate checksums |
| missions that watch a fight | event flags in SCENE, queued for a module that is not loaded yet |

*Used since: the marker list and the line primitive carry the overlay and
the lane's tunnel (SPEC 17.9, 18.20); discs take an angular size per frame
(the jump's growing disc); the station became a LOCAL object with its own
bump (SPEC 17.1, 12.11); `SND`'s sequencer took the station, system, jump
and lane songs; the W slots and SCENE contracts took the PROPS (SPEC 11.6);
the run and META save is one file, REGULUS.RUN (SPEC 18.22). Still only
reserved: outfitting through the stat block, more than one enemy, Tier B, a
second 3D engine, missions.*

---

## 14. Risks specific to combat

| risk | answer |
|---|---|
| the lattice restricts ship shapes | 31 steps an axis and four hulls a model; the compiler reports what it cannot express, early |
| weak perspective looks flat close up | the bump range keeps depth small against range; a true-perspective path is a reserved story. *As built: the true-perspective path exists for the lanegate's ring (`RRSOL_PERSP`, SPEC 11.3.3), and every mesh is now turned to its eye line (SPEC 11.3.4) - weak perspective had turned stations as the view swung past them* |
| the compose-and-blit present costs more than predicted | D2 measures it in Wave 1; direct-to-page on a lone Hercules is the reserved alternative. *As built: direct-to-page on a lone Hercules (R3DK, SPEC 8.4) and a VGA flip without a wait (SPEC 8.3)* |
| 36.4 Hz ticks judder at 12-15 fps | D4; 72.8 Hz is a constant change, and recordings carry the divisor |
| the apparent-size clamp is noticed | tuned by eye in Wave 3 with the range readout visible; the curve is one table |
| the reference tools drift from the assembly | they are the specification; rows compare them on every recording and pose |
| the planar core is slow on a real 8088 card | D6 in Wave 1, before art is converted; the 4-colour fallback is already a row of 3.1 |
| music jitters when frames run long | serviced between stages, 25 ms at worst; kernel item K6 if it is heard |
