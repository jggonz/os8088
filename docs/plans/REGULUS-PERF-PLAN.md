# Regulus Run: the combat frame-rate plan (CGA first)

**Status: sections 1 to 6 are the PLAN as first written; section 7 is what has been BUILT and measured since (3.1, 3.3, the template box, the first replay, both on VGA and EGA too; 7.9 is the 3D module's instruction-level pass of 2026-12-18).** Branch
`claude/regulus-perf-experiment-ghcnlx`, cut from
`claude/space-combat-sim-plan-ghcnlx` at `2511479c` (2026-12-13).
Every figure is marked MEASURED (MartyPC's cycle counter, the 5150 CGA
twin at 4.77 MHz, this tree) or PREDICTED (arithmetic on measured
figures). docs/REGULUS-SPEC.md 6.5 is the bench this plan is judged by.

The owner's ask: on CGA, active combat while turning with a background
prop in view runs at about 9.5 frames a second; the wish is 13 to 14. The
game need not stay pixel identical or tick identical, but must keep
substantially the same look and feel.

## 1. The target, in cycles

The frame loop runs the ticks that are owed (36.41 a second, at most 4 a
frame) and then draws, so the simulation takes a fixed share of the
processor and the frame rate is

    fps = (4,772,727 - 36.41 x t) / C

with `t` the cycles of one tick and `C` the cycles of everything in a
frame that is not a tick. The bench steps two ticks a frame; the game at
9 frames a second runs four. So the bench's frame totals flatter the
heavy case, and every figure below is turned into a real frame rate with
this formula.

| CGA, options on (interlace, 12 dust, fast backdrops) | bench frame | `C` | `t` | real fps |
|---|---|---|---|---|
| no backdrop, mean | 321k | 291k | 15.1k | 14.5 |
| nebula in view, mean | 385k | 355k | 15.1k | 11.9 |
| nebula in view, heaviest tenth | 494k | 459k | 17.8k | **9.0** |
| planet, heaviest tenth | 454k | 417k | 18.5k | 9.8 |
| template kinds (areas 9-13), heaviest tenth | 474-488k | 437-451k | 18-19k | 9.1-9.4 |
| a station mesh behind the fight, heaviest tenth | 452k | 416k | 18.1k | 9.9 |

(MEASURED: `rrbench.py all base -m c -a 0,5,6,7,8,9,10,11,12,13 -o
il=1,dust=1,neb=1`, 239 frames each, every run EXACT. The real-fps
column is PREDICTED from them.) The owner's 9.5 is the heaviest tenth of
any backdrop kind. **13.5 a second there needs `C` = 306k: 153k cycles,
a third of the frame, has to go.** At 9.1 a second and below the tick
cap binds and the game runs in slow motion as well.

## 2. Where a heavy frame goes

MEASURED: frame 48 of the nebula run (516k cycles), single-stepped
(`TRACE=48 TRACESEQ=1`), every instruction attributed to its stage by
the `r3_t_*` labels and the verbs' entries. Frames 37 and 43 agree to a
few percent.

| stage | cycles | share | what is in it |
|---|---|---|---|
| the ship (meshes) | 147.0k | 28.5% | 199 rows 66.2k; 34 edges 31.0k; per-face cull, shade and ink 18.5k; 9 polygons' vertex scans 8.6k; 25 segments 11.5k; products 4.3k |
| the nebula (backdrop) | 95.1k | 18.4% | **64 rows 23.7k**; 32 edges 29.1k; the N-gons' vertices 21.1k; 4 polygons 5.8k; 16 segments 6.8k |
| V.PRESENT (COMPOSE to the card) | 55.0k | 10.7% | some 700 words in 144 rows 35.5k; the interlaced backdrop 5.5k; per-rectangle set-up 6.2k; 22 dust bytes 4.9k |
| transform | 51.3k | 9.9% | the ship's vertices 14.9k; projections 7.4k; the eye-line turn 3.7k; the blobs' geometry 7.5k; the packet's copy 4.2k |
| two ticks | 33.4k | 6.5% | flat: the largest routine is 9.9k, the player's turn 6.2k |
| lines (two beams) | 29.6k | 5.7% | the unrolled walks 16.2k |
| W1.FRAME (the packet) | 27.4k | 5.3% | 8.1k of it the nebula's four directions |
| dust step | 23.1k | 4.5% | 12 particles, ~1,600 each, two IMULs apiece |
| erase | 14.2k | 2.7% | some 690 words in 127 rows |
| dirty list | 12.6k | 2.4% | |
| V.HUD | 11.9k | 2.3% | |
| spine, keys, SHL | 14.0k | 2.7% | |
| dust plot | 1.9k | 0.4% | |

Inside those stages, not added to them: the kernel's timer interrupt,
four a frame at 2.3k each (9.3k, 1.8%), and SND's service (~5k).

What the trace settles:

1. **A polygon's set-up costs as much as its rows.** Across the frame the
   rows are 85.5k and the edges, segments and vertex scans 85.5k. An edge
   is ~910 cycles (the slope's IMUL is 171 of them; the rest is moving
   words), a row ~335.
2. **The nebula pays 1,480 cycles a row drawn.** Its four discs are
   8-gons: 32 of the frame's 66 edges, for 64 rows. Three quarters of the
   backdrop's 95k is set-up that is the same every frame (see 3.1).
3. **The row is at its floor.** ~335 cycles for some 30 instructions,
   fetch-bound; the last three passes took what was there. Nothing in
   this plan tries to make a row cheaper.
4. **The card copy is at the card's price.** `rep movsw` to the CGA is 41
   cycles a word (wait states), against 18 for the erase's `rep stosw` in
   RAM. Only fewer words help.
5. **The tick is flat and is now 15-18k** (6.4's table had 7.5k). At four
   ticks a frame it is 60-70k of a real heavy frame, which the bench's
   two-tick frame hides.
6. **The ship's outline barely changes between frames.** In the bench's
   fight the worst vertex moves a median 1.2 px a frame relative to the
   ship's centre (2 px or less in 95% of frames, 3 or less in all), on a
   73 x 39 px ship, while its centre moves a median 5.6 px a frame and
   the view turns a mean 13 (the backdrop's centre): the ship mostly
   SLIDES. (MEASURED on the bench's 239 packets through
   `rrrender.mesh_transform`.)

## 3. The ideas

Savings are per frame in the heavy case (the nebula's heaviest tenth)
unless said otherwise. "Likelihood" is of getting roughly the stated
saving with no defect.

### 3.1 Discs from a kept span table - the largest single item

**BUILT, 2026-12-13: section 7.2 has what was measured.**

A disc's centre is a whole pixel (`r3_dgeom`) and its N-gon is built
round it (`r3_dverts`: `V_X16 = cxp * 16 - S + 8`), so for a given
(rx, ry, N) the disc is the SAME SHAPE wherever it is drawn. A backdrop's
radii never change in an area. Today every frame rebuilds the vertices,
scans them, sets up 8 to 16 edges and their segments, and then draws the
same rows as last frame, shifted.

Keep, per distinct (rx, ry, N), a table of half-widths by row (it is
left-right and top-bottom symmetric, at most 127 bytes), made once by
the existing edge walk. A frame's disc is then a row loop: x0 = cx - hw,
x1 = cx + hw, the same mask tables and writes, the clamp when the disc
meets a side, odd rows skipped under the interlace.

- **Saves** (PREDICTED): the nebula's 95k becomes 64 rows x ~300 + 4 x
  ~600 + ~3k, about 25k: **-62k in the heaviest tenth, -26k at the mean**.
  A sun the same way.
- **Look**: none. The pixels are today's, byte for byte; `rrexact` stays
  as it is and `rrrender` changes only if the table's walk is written
  apart from the polygon's.
- **A gift**: FULL discs (16-gons) then cost what FAST ones do, so FAST
  BACKDROPS can stop faceting the nebula.
- **Cost**: ~500 bytes of R3D code and ~800 of bss a build; three builds
  (1bpp, 2bpp, planar) and both ink families.
- **Likelihood: 90%.**

### 3.2 A planet and the template kinds: spans kept by ANGLE

A planet's lit half and a template's polygons are rigid too, for a given
light angle (256 steps a turn): the centre is a whole pixel and the
points are rotated offsets (`r3_pverts`, `r3_tpt`). Record the spans
when a polygon is drawn through the normal path and replay them while
the angle stands.

- MEASURED on the bench (yaw held, pitch alternating, rolls now and
  then): the angle is unchanged in 47% of consecutive frames, one step
  (1.4 degrees) off in 33%, two in 14%.
- **Exact rule** (replay only when unchanged): no look cost, about half
  the frames hit. **With a dead band of two steps** (the cached angle
  stands until it is 2.8 degrees out): ~90% hit; the terminator or the
  template turns in steps of up to 2.8 degrees.
- **Saves** (PREDICTED): 60-70% of the raster on a hit. A planet's
  heaviest tenth 58k -> ~25k, a template's 58-77k -> ~30k, with the band.
  A miss costs today's frame plus ~5% for the recording.
- A template's DISC ops go through 3.1 and always hit.
- **Likelihood: 75%** (exact rule), **65%** for the band's look to be
  accepted as well.

### 3.3 The ship's outline reused on alternate frames - the second largest

Finding 6: the ship slides far more than it changes. Record the ship's
spans (row, x0, x1, ink) relative to its projected centre while it is
drawn in full. On the next frame, when its turned basis and range moved
less than a threshold, skip the transform, the cull, every edge and
segment, and replay the spans at the new centre.

- **Saves** (PREDICTED): a full ship is ~165k (mesh 140k, its share of
  the transform 25k); a replay is 199 rows x ~300 plus the projection
  and the eye-line turn, about 65k; recording taxes a full frame ~10k.
  Alternating: **-45k a frame on average in the heaviest tenth, -41k at
  the mean**.
- **Look**: on a replayed frame the ship is at the right place in last
  frame's pose. In the bench that is a 1 to 2 px error at the worst
  vertex; 9% of the ship's pixels differ along its outline at the median
  (22% at the 90th percentile; MEASURED offline with `rrrender`). Its
  turning animates at half the frame rate while its position stays at
  the full rate. A hit flash, a model or level change, a close pass (the
  true-perspective path) and a fast change of pose force a full draw.
- **Decide by the picture first**: put the rule in `rrrender` and render
  the bench's fight both ways side by side before any guest code.
- **The frames alternate** between ~110k apart. The ticks owed follow
  the time, so motion stays true, but the cadence is uneven; if it
  shows, the per-hull variant (the body's spans refreshed one frame, the
  pods' the next) levels it at the same average.
- **Cost**: ~700 bytes of code, ~1.3KB of bss (400 spans).
- **Likelihood: 75%** that it works as costed; **60%** that the owner
  accepts the look.

### 3.4 The ship's erase and copy by row, not by box

With 3.3's span list R3D knows each row's leftmost and rightmost byte.
The ship covers a little over half its box (and the box is the union of
this frame's and last frame's place). Erase and copy each row's extent,
this frame's united with last frame's, instead of the rectangle.

- **Saves** (PREDICTED): about a third of the ship's 528 words copied
  and of its erase: -8k to -10k. Needs a new dirty-list form for one slot
  (VID's side is a row loop it nearly has).
- **Likelihood: 65%.** Depends on 3.3.

### 3.5 The dust in screen space

Each particle today costs ~1,600 cycles a frame: two IMULs and ~90
instructions of straight-line code for a turn in three axes and the
push. In screen space a yaw or pitch is one shift per layer added to
every particle, the push a radial step by layer, and only a roll needs
products.

- **Saves** (PREDICTED): 19.8k -> ~9k, **-10k**.
- **Look**: the same field and motion; not the same pixels (`rrrender`
  changes with it).
- **Likelihood: 70%.**

### 3.6 The HUD on alternate frames

`V.HUD` is 12-17k a frame of checks and redraws; little of it is read
at 12 a second. Run the instrument pass every second frame (the message
line and the lock tone's lamp every frame), or split the instruments
between the two.

- **Saves**: **-6k to -8k** averaged. **Look**: a gauge moves a frame
  later.
- **Likelihood: 85%.**

### 3.7 The packet: a nebula as one direction

FLT turns each of four blob directions through the view every frame
(8.1k) and R3D projects each (two divisions apiece). Turn and project
the cluster's centre once; place the blobs by offsets in the view plane,
turned by the roll.

- **Saves**: **-5k to -8k** (FLT and the transform). **Look**: the
  cluster no longer stretches toward the view's edge.
- **Likelihood: 60%.** `rrsim.area_packet` and the bench's check change
  with it.

### 3.8 Small items in the copy and the list

A fast path in `vid_rects` for a line piece of one or two rows (~175
cycles of set-up each now, some 35 a beam frame); the dust bytes'
loop (~210 a byte); `r3_lput`.

- **Saves**: **-4k to -6k** in a beam frame. **Likelihood: 70%.**

### 3.9 The polygon set-up, once more

An edge at ~910 cycles and a segment at ~460 still have slack in how the
chain is walked and what is stored. After 3.1 to 3.3 this runs only on a
full ship frame.

- **Saves**: **-5k** averaged (-10k on a full frame). **Likelihood:
  50%**: three passes have been here.

### 3.10 The tick: the player's turn on alternate ticks

The tick is flat, so only a rule buys much. The precedent is the bolts
(moved every other tick, two ticks' worth). Turning the slots and the
enemy's place by the player's turn every second tick at twice the angle
takes ~1.5k off the mean tick; at three ticks a frame that is 4.5k.

- **Cost**: `RR_SIMVER`, `rrsim`, and the 56 recordings re-recorded.
- **Likelihood: 50%**, and the smallest return for its blast radius.
  Last in the order.

### 3.11 Held in reserve: each has a visible cost

| lever | saving | cost | why it waits |
|---|---|---|---|
| the ship's rows doubled (one row reckoned, written to two) | ~-20k | stair steps two rows high on shallow edges | a look change; the owner declined interlaced meshes, and this is its nearest relative |
| 3.3 at two replays in three frames | ~-20k more | the pose up to ~3 px stale | only if one in two is accepted and not enough |
| detail by turn rate (rows doubled or the medium model while the player turns hard) | -20k to -50k while turning | detail drops in motion | the heavy case IS the turn, so it aims well; still a look change |
| the simulation at 18.2 ticks a second | ~-22k at 13 fps | every rate re-tuned, every recording, and a fast machine's motion at 18 a second | too much for 6% |
| the kernel's timer interrupt (2.3k each, 36 a second) | ~-5k | kernel work for 1% | not this branch's |

### 3.12 Ruled out by this profile

- **A cheaper row or a cheaper card word**: both at their floors (2,
  items 3 and 4).
- **Drawing the ship straight onto the CGA**: the card has one page; a
  ship takes 1.6 displayed frames to draw, so the glass would show it
  half built in a third of all frames.
- **A second page on the CGA**: the view alone is 8,192 bytes and the
  screen 16,000 of the card's 16,384.
- **Byte-aligned sprite replay of the ship**: a third of the span
  replay's cost, but the ship would sit up to 2 px off its true place on
  alternate frames, under the crosshair.

## 4. The order, and what each step should reach

PREDICTED, nebula in view, CGA, options on. `C` in thousands; fps from
section 1's formula.

| after | mean `C` | mean fps | heaviest tenth `C` | heaviest tenth fps |
|---|---|---|---|---|
| today (MEASURED) | 355 | 11.9 | 459 | 9.0 |
| **Phase 1**: 3.1, 3.2 (exact rule), 3.5, 3.6, 3.7, 3.8 | ~308 | ~13.7 | ~369 | ~11.2 |
| **Phase 2**: 3.3 | ~267 | ~15.8 | ~324 | ~12.8 |
| **Phase 3**: 3.4, 3.9, 3.10, 3.2's dead band | ~252 | ~17.0 | ~303 | ~13.8 |

- **Phase 1 changes no ship pixel** and is where the certainty is: the
  typical backdrop frame reaches the target and the heaviest tenth gains
  two frames a second. 3.1 alone is two thirds of it.
- **Phase 2 is the one look decision.** Without it the heaviest tenth
  stops near 11.5 to 12.
- **Phase 3 is small items**; it turns 12.8 into the asked-for 13 to 14.

**Overall odds** (my estimate): the heaviest tenth at 11 or better 90%,
at 12 or better 75%, at 13 or better 55%. The mean backdrop frame at 13
or better 85%.

The planet, the template kinds and a station behind the fight follow
the same shape (their heaviest tenths are 9.1 to 9.9 today); 3.2 does
for them what 3.1 does for the nebula, at its hit rate. Hercules and VGA
draw from the same source, so every R3D item lands there too; this plan
measures CGA and names their rows in the final pass.

## 5. How each step is checked

- **Step 0**: fold the stage attribution used here into `rrbench.py` as
  a `profile` verb (a traced frame by stage and routine), so every step
  is read the same way.
- Each item: reference first where pixels move (`tools/rrrender.py`),
  then R3D; `rrbench.py snap` before and after, `diff` stage by stage on
  areas 0, 6, 7 and one template area; a run is under a minute with the
  boot cache.
- Exactness: `rrexact` (3.1 and 3.2's exact rule must leave it green).
- Look items (3.2's band, 3.3, 3.5, 3.7): a side-by-side sheet from
  `rrrender` for the owner before the guest code, then the glass on
  MartyPC.
- The final pass, once: `soak -k 'regulus*' -k 't_regulus*'`, the bench
  on all three adapters, and the free-running game's own frame counter
  in a fight with a backdrop in view.

## 6. Decisions the owner holds

1. **3.3's look**: BUILT (7.3) as "the outline held while it has moved
   under 1.5 px", switched by FAST BACKDROPS. Decided on the machine.
2. **3.2's dead band**: a planet's terminator and a template turning in
   steps of up to 2.8 degrees.
3. **3.10**: whether a `RR_SIMVER` and 56 re-recordings are worth ~0.2
   frames a second.
4. Whether any of 3.11 comes out of reserve if Phase 3 lands short.

## 7. Progress (what is BUILT and MEASURED)

Written as the work lands. Everything here is measured on MartyPC's
5150 with a CGA (`os8088_5150_cga_gla`), options `il=1,dust=1,neb=1`,
239 frames, unless it says PREDICTED. `tools/rrlook.py` is the host
side of it: `cmp` reads two runs, `exact` checks pixels, `bench` and
`fight` draw the pictures.

### 7.1 How representative the benchmark is (2026-12-13)

The benchmark's enemy is a GUNSHIP on a scripted path: 500 to 800 hu
out, swaying round the crosshair, turning slowly. Against bot fights
out of `rrsim` sampled every 3 ticks (about 12 frames a second):

| sequence | ship's turn a frame, median / 90th | shape moves, median / 90th | ship's size, median |
|---|---|---|---|
| the benchmark | 2.4 deg / 4.4 deg | 1.4 px / 2.1 px | 73 x 39 px |
| a fight with a gunship | 2.8 / 5.2 | 1.3 / 3.1 | 52 x 55 |
| a fight with a fighter | 4.1 / 10.3 | 1.8 / 5.0 | 56 x 45 |
| a fight with a prowler | 6.1 / 11.2 | 3.0 / 5.1 | 38 x 34 |

("Shape moves": the furthest any drawn corner moved relative to the
ship's centre since the frame before.) So the benchmark is a gunship
fight. A prowler turns about twice as fast and is drawn about half the
size: the benchmark OVERSTATES a prowler fight's mesh cost and
UNDERSTATES how fast its outline changes. That bears on 3.3 alone:

- ALT (the outline reused every other frame) is visibly stale against
  a prowler: a tenth of its frames would show an outline 5 px out.
- ADAPT (reused only while the shape moved 2 px or less) reuses 46% of
  the benchmark's frames, 41% of a gunship fight's, 32% of a fighter's
  and 27% of a prowler's - so 3.3's saving is roughly HALF the
  prediction in a gunship fight and a quarter of it against a prowler.

`python3 tools/rrlook.py bench OUT.gif` and `fight OUT.gif fighter
prowler 1 300 3 60` draw the three side by side. The owner decides 3.3
from those.

### 7.2 Item 3.1, discs kept: BUILT (2026-12-13)

`r3_ddisc`, `r3_tdisc`, `r3_trec` and the core `r3c_tab` in
`apps/regulus/rr3d.asm` (REGULUS-SPEC 11.3). The table holds each row's
x1 and x0 less the centre, as words, not half-widths (the edges round
separately, so the two sides are not mirrors); 8 discs are kept, of
radius up to 47 rows; ~~the planar build keeps the polygon for now~~
(it keeps them too since 7.7).
+867 bytes of code in the 1bpp and 2bpp builds, 3.1KB of bss.

Same tree, kept discs off (`R3_TRY` 0) against on, cycles a frame:

| area | mean | heaviest tenth | real fps, mean | real fps, heaviest tenth |
|---|---|---|---|---|
| nebula (7) | 371k -> 351k (-19.8k) | 488k -> 422k (-66.2k) | 12.4 -> 13.1 | 9.3 -> 10.9 |
| sun (5) | 341k -> 337k (-4.4k) | 415k -> 402k (-12.5k) | 13.6 -> 13.8 | 11.1 -> 11.5 |
| templates (9) | 362k -> 357k (-4.7k) | 476k -> 459k (-17.5k) | 12.7 -> 12.9 | 9.6 -> 10.0 |

The prediction was -26k and -62k for the nebula. PIXELS: 99 frames
(33 each of areas 5, 7 and 9) equal `rrrender`'s picture of their own
packets byte for byte (`rrlook.py exact`); `rrexact` runs in the final
pass, with the Hercules builds, which share the code and are not yet
looked at.

### 7.3 Item 3.3, the ships kept: BUILT, behind FAST BACKDROPS (2026-12-13)

REGULUS-SPEC 11.3.6 is the contract. What changed from the idea above:

- **Not "every other frame".** The rule compares the mesh's six scaled
  axes with the RECORD's and replays while each is within 1.5 px at its
  tip, for as many frames as that holds. The first build allowed one
  replay per record and replayed 49% of the benchmark's frames; without
  the limit it is 65%, at the same error (a replay is never further from
  the true picture than the threshold, however many came before).
- **Not spans.** The record is what the polygon filler was given (each
  segment's rows, ends and slopes: 14 bytes), not each row's ends, so a
  ship filling the view is under 500 bytes and the replay runs the same
  row cores.
- **The flash is an ink**, so the 86 flashing frames of the benchmark
  replay like any other.

Same tree, the flag off against on, cycles a frame (PREDICTED above:
-41k at the mean, -45k in the heaviest tenth):

| area | mean | heaviest tenth | real fps, mean | real fps, heaviest tenth |
|---|---|---|---|---|
| nebula (7) | 351k -> 317k (-34.1k) | 424k -> 387k (-37.4k) | 13.2 -> 14.7 | 10.8 -> 12.0 |
| sun (5) | 336k -> 302k (-34.8k) | 403k -> 369k (-34.0k) | 13.8 -> 15.6 | 11.5 -> 12.6 |
| templates (9) | 357k -> 322k (-34.8k) | 460k -> 424k (-36.9k) | 12.9 -> 14.5 | 9.9 -> 10.9 |
| derelict (12) | 361k -> 326k (-34.7k) | 467k -> 424k (-42.4k) | 12.8 -> 14.3 | 9.8 -> 10.8 |
| planet (6) | 354k -> 319k (-35.0k) | 447k -> 412k (-35.6k) | 13.1 -> 14.6 | 10.3 -> 11.2 |

A replayed frame is 291k (mesh 86k, transform 28k); a full one is 365k,
13k MORE than before (the recording). So the frames are uneven: 61 ms
and 77 ms. Against a prowler (44% replayed, the ship half the size) the
gain is about two thirds of the table's.

Pixels: `rrexact ... ship` (78 scenes, new) exact on all four builds and
red when the threshold is changed; 99 benchmark frames equal the
reference.

**How to try it**: FAST BACKDROPS (F5) on is kept ships on; off is the
game as it was (and a nebula's full facets). `MODES=true,keep1,keep
python3 tools/rrlook.py fight OUT.gif fighter prowler 7 300` draws the
true picture beside the first build's rule and the shipped one.

**Open**, each a decision or a follow-up:

1. The look, on the real machine: 1.5 px at an axis's tip is
   `R3_KTHR`/`SHIP_THR` 384. 256 (1 px) replays 49% of the benchmark and
   37% of a prowler fight.
2. An option byte of its own and the `RR_ABI` bump, at the merge with
   the interface work.
3. ~~The recording's 13k on a full frame could be skipped when the mesh
   has just moved far.~~ Tried on the host (7.6): a net LOSS in every
   fight. Dropped.
4. ~~The planar build (VGA, EGA) draws in full: its polygon filler is
   another (`rr3dp.inc`).~~ Built: 7.7.

### 7.4 The present is bound by the card, and a template's box (2026-12-13)

Not in the plan above; found by tracing the heaviest template frame
after 7.3. `vid_rce`'s `REP MOVSW` runs at 36 cycles a word on the CGA:
the card's memory inserts wait states, so a byte of dirty box costs ~18
cycles to copy and ~6 more to erase. The lever on the present is BYTES.

- A TEMPLATE kind's box was its whole disc's, and what it draws fills a
  quarter to a half of that. BUILT: the box is the op list's own
  (REGULUS-SPEC 11.7; `rrrender.tpl_box`, `r3_tbox`), the turned points
  kept for the draw and from frame to frame. Areas 9 and 12: -3.9k and
  -4.9k at the mean, -14.5k and -12.0k in the heaviest tenth. `rrexact
  tpl` exact on the four builds; red with the angle left out of the key.
  The first build of it (no frame-to-frame key, a call per compare) was a
  wash: the box pass cost what the copy saved.
- The SHIP covers about half of its box (the heavy frame: 503 bytes of
  936 by row). Not built: a row core has no register for a per-row
  table, and scanning the box afterwards costs most of what it saves
  (PREDICTED -4k to -6k). 3.4 as written stays open.
- A nebula, a planet and a sun fill their boxes; nothing there.

### 7.5 Found on the way

- **A mode set from the title crashed** on the base branch's `rr_npool`
  (REGULUS-SPEC 23.19.13): `rr_links` names NAV's IMAGE in M2 whether or
  not it is loaded, and only a loaded module's context block is bound,
  so an unloaded NAV's `nv_enter` took DS from an unbound cell and the
  machine ended in the vector table. The benchmark's own mode set hit
  it every run. The base branch has since fixed it the same way (the
  slot table asked that NAV is LOADED there), and this branch carries
  the base's version.
- The benchmark's "cosmetic rules EXACT" is about FLT's packet, not
  R3D's pixels, and the glass (`SHOTS`) depends on where the raster
  was; the card's memory (`MEMSHOT=1`) against `rrrender` is the
  timing-free check, and the dust in a packet differs between two runs
  of different speed (the frames before the bench takes the clock).
- **`r3_draw` called `r3_ilframe` twice** a frame whenever any option
  flag was in the packet (the base branch's; about 300 cycles). One call
  now.
- `rrexact.py` leaves its MartyPC running when it ends (two processes a
  run, orphaned); they are stopped by hand here.

### 7.6 Runs of full frames, and a record's FIRST replay (2026-12-13)

The benchmark's gunship turns slowly, so it hides what a fast ship does
to 7.3: under the plain rule a fight has RUNS of frames drawn in full,
one after another, while the enemy turns - and that is the "active
combat while turning" the owner measured. From `rrsim`'s bot fights
through the reference's rule (host only, 3 ticks a frame):

| fight | replayed, plain rule | longest run of full frames | replayed, first replay at twice the move | longest run |
|---|---|---|---|---|
| the benchmark | 65% | 2 | 66% | 1 |
| gunship | 65% | 5 | 70% | 2 |
| fighter | 52% | 12 | 56% | 5 |
| raider | 54% | 9 | 57% | 7 |
| prowler | 44% | 20 | 52% | 4 |

**BUILT**: a record's first replay allows twice the move (3 px at an
axis's tip), its later ones the plain 1.5 (REGULUS-SPEC 11.3.6,
`SHIP_FIRST` in `rrrender`, `R3_KFIRST` in `rr3d.asm`: one constant in
each, 1 puts the plain rule back). A ship turning 1.5 to 3 px a frame is
then drawn in full every SECOND frame, the frame between showing its
outline one frame old. Three instructions an axis in `r3_sktest`.

- MEASURED on the benchmark (CGA, the usual options): the mean does not
  move (317k both); the heaviest tenth of the earlier run's frames is
  -16k (area 9) and -22k (area 7), one or two of them now replayed.
- PREDICTED in a fight: a run of full frames (365k each on the
  benchmark's ship, 430k in the heaviest tenth) becomes full and
  replayed alternately, about -35k a frame through the run: 10.6 a
  second becomes about 11.6 where the run was.
- Pixels: `rrexact ... ship` on CGA, 87 scenes (nine new: a first replay
  at 1.5 of the move kept, a second one drawn in full, 2.5 of it drawn
  in full), exact; red with `R3_KFIRST` 1 in the guest alone.
- The look: `MODES=true,keepf1,keep python3 tools/rrlook.py fight
  OUT.gif fighter prowler 7 300 3 60` draws the true picture, the plain
  rule and this one side by side. Three times the move (4.5 px) would
  take the prowler to 56% and the fighter's longest run to 4; not built.

**Tried on the host and dropped** (each through the reference's rule on
the benchmark and the four fights):

- *The threshold grown with how far the ship slid that frame* (a fast
  slide hides a stale outline). +8 to +12 points of replay for errors of
  up to 7 px and four times as many frames that end with a correction
  of over 2 px while the ship is nearly still. The plain threshold at
  2 px buys as much with less.
- *Not recording a frame whose mesh has just moved far.* The recording
  is 11.6k and a lost replay 75k; at any factor the lost replays cost
  more than the skipped recordings save.

**Looked at and left** (the heaviest template frame, by routine):

- The recording (`r3_skseg`, `r3_skface`): 17 instructions a segment,
  nothing to take out.
- The cull and shade (`r3_drawob0`, 18.7k): already table adds, no
  product a face.
- The lines (30k in a beam frame): the walk is three instructions a
  pixel and the pieces are reckoned; their six rectangles are 17k of the
  present. Nothing short of drawing beams on the card itself, which
  would flicker on a CGA.
- The dust (21k): already in screen space; 3.5's saving assumed a turn
  in three axes that is not there. A roll's two products a particle are
  what is left (~4k in a rolling frame).
- The tick (16.7k): `fl_sim` 5.0k, `fl_kset` 3.1k, the rest under 1.1k
  each. A cycle off a tick is worth 3.6 off a frame at ten a second, but
  nothing here is a hot spot.
- 3.6 (the HUD on alternate frames, -6k) is in `rrvidhud.inc`, which the
  interface work is changing; it waits for that merge.

**Where that leaves the target** (CGA, a template backdrop, the usual
options): the mean is 14.7 a second and a replayed frame 16; a frame
drawn in full with beams and a large ship is 10.6 to 11, and no item
left in section 3 is worth more than 5k of it. What moves the heavy
case from here is how OFTEN a frame is drawn in full - the threshold
(`R3_KTHR`), the first replay's factor (`R3_KFIRST`) - and those are
looks, for the owner's eye on the machine; or one of 3.11's reserves.

### 7.7 The same on VGA and EGA, and the free-running game (2026-12-13)

The owner asked what had been built for one adapter and could serve
more, and for some props and could serve all.

**Adapters: the planar build had neither the kept ships nor the kept
discs. BUILT** (REGULUS-SPEC 11.3, 11.3.6). The ship's test, record and
hooks were already one source; R3DP needed its own replay loop
(`r3_skdraw`: the card's core, its slope bytes, set/reset for an ink)
and its own table row (`r3_tdisc`, `R3PTAB`). The reference keeps on
`planar16` now as on the others, so the same 87 `ship` scenes pin it.

| VGA, bench | mean | heaviest tenth |
|---|---|---|
| none (0) | 16.5 -> 19.4 a second | 13.6 -> 14.1 |
| templates (9) | 14.7 -> 17.2 | 10.9 -> 12.1 |
| nebula (7), the discs alone | 16.0 -> 17.3 | 10.6 -> 12.7 |

Checked: `rrexact.py os8088_xt_vga planar16` `ship` 87, `tpl` 69, `keep`
40, `mesh` 25, `prims` 114, all exact; the EGA cores through
`RR_EGATEST` (`ship`, `tpl`, `prims`); red on purpose on a broken tree
(`ship` 1 BAD, `tpl` 32 BAD). MartyPC models no EGA card: the EGA path
has run on a VGA only.

**Props: nothing left that pays.** A template's points already stand
from frame to frame while it slides (`r3_tpk`); only a change of the
night's angle - a roll, mostly - turns them again (about 17k that
frame: `r3_tpt` 10.7k, `r3_tbox` 5.8k). Keeping its polygons' segments
as a ship's are kept would save the edges' set-up (about 14k) and pay a
replay's own overhead (about 9k): 5k a frame. A planet's halves the
same. Not built.

**The free-running game** (MartyPC, 5150 + CGA, a quick skirmish, a
CORSAIR against a GUNSHIP in open space, a pursuit flown by the keys
for 30 s, 492 frames; `rrprobe` reads, no host stepping):

| | frames | a second |
|---|---|---|
| all | 492 | 16.4 |
| no key held: replayed / in full | 261 / 80 | 18.2 / 13.9 |
| a turn key held: replayed / in full | 104 / 47 | 16.4 / 13.1 |

- The range was 296 to 2,373 hu, 485 the median: the benchmark's 650
  is representative, and one flown at 420 costs 3% more.
- 74% of the frames replayed. The host's rule, fed the game's own
  packets, makes the same decision on 492 frames of 492.
- **A turn costs 22k to 29k cycles a frame** (5 to 9%), and no one
  thing: the tick's rotation of the world (`fl_turn_ij`, shift and add
  already; 2.5k an axis a tick, 6k to 19k a frame), the dust's step
  (3k), the present (2k and more as the ship crosses the view). In the
  benchmark, the same fight with the stick let go (`RRBTURN=0`) is 16k
  a frame lighter.
- A wider threshold would not buy much: 2 px replays 78% of those
  frames and 3 px 85%, which is 3% of the mean for twice the error.
- Every ship's record fits (`tools`: 22 models, 60 poses each, at most
  444 of 640 bytes).
- The owner's readings on the machine (15 steady, 12.5 turning, 11
  turning with props) are each about 0.82 of these. Not explained:
  the pursuit here did not fire and was not fired on.

**Where the cycles of a frame are now** (CGA, a replayed frame, 263k):
the ship's rows 96k (176 rows of spans at 380 cycles a row in the core
and 160 in the replay's loop round it), the present 33k, the tick 34k
for two, FLT's frame 15k, the dust 17k, the erase 14k, the HUD 13k, the
spine 13k. A frame drawn in full adds 73k to 110k of set-up. Nothing
here is one routine's fault any more; what is left is in section 3.11
and in the looks.

### 7.8 The RAM, trimmed and ratcheted (2026-12-13, the owner)

The work cost THE ADAPTER'S BLOCK 7 KB (148 -> 155 KB on the machine
that sizes it, Hercules + colour). Trimmed where it pays no frame: a
kept disc's rows are signed bytes, not words (8 tables 3,104 -> 1,568
bytes; a disc over 126 of radius is the polygon), and a ship's record
is 512 bytes, not 640 (the largest met is 489). 1,783 bytes back a
build; the bench is 0.1% apart (a nebula frame 315.2k -> 315.5k). The
block is 153 KB and `t_regulus_budget`'s ratchet is 153, by the owner.
Pinned again on all four builds: `tpl`, `prims`, and `ship` on CGA and
VGA.

### 7.9 Outside the 3D module: the tick, VID and the spine (2026-12-18)

One of two frame-rate passes run side by side before the first release
(the other is R3D's and writes its own subsection). This one's lane is
everything in a combat frame that is NOT the 3D module: the tick and
FLT's FRAME, V.PRESENT and V.HUD, the spine's frame loop. MEASURED with
`tools/rrbench.py` (MartyPC, `il=1,dust=1,neb=1`, 237 frames a run,
every run's cosmetic rules EXACT), `diff` against a snapshot of the
branch at `e6d17dcb`; a frame traced instruction by instruction
(`TRACE=... TRACESEQ=1`, 76 frames of the nebula run) is where each item
was found. Real frame rates are PREDICTED by section 1's formula.

**What the lane holds** (CGA, nebula, a mean frame of 328k before the
pass): two ticks 29.6k, W1.FRAME 23.2k, V.PRESENT 35.2k, V.HUD 12.6k, the
spine and the keys 12.6k, SHL 2.6k, sound 2.3k - 118k, a third of the
frame. On a lone Hercules and on VGA the present is a flip (2k) and the
lane is 80k.

| built | cycles a frame (two ticks) | bytes |
|---|---|---|
| FLT `fl_link`: one look at the link's five request words on a quiet tick (seven routines each loaded SCENE and XCHGed a byte: 1,580 cycles a tick with nothing asked) | **-1,370 a TICK**: -2.7k to -2.9k of the bench's frame on all three adapters, -3.8k to -4.7k of a real frame at 2.8 to 3.4 ticks | +33 FLT |
| VID: the cockpit's row step (`VNEXT`) by constants - a panel exists on one interleave only - and VIDC's `vid_text` a pair of rows at a time: the glyph's rows pushed out of TABLES (no `rr_glyph8` copy), one shift by CL a nibble, ONE word written a row; `vid_stext` the same way | V.HUD -350 to -600 on CGA, -230 to -470 on Hercules (area 0: nothing); a CGA glyph about 700 cycles cheaper of 2,400 (PREDICTED from the stage's saving and the 256 glyphs the run drew), so a 17-cell message line's frame some 12k lighter | -12 VIDC, -24 VIDH |
| VIDC `vid_rce` / `vid_rci`: the row pairs step DI from a row's end, no line pointer | V.PRESENT -570 to -870 at the mean, -940 to -1,610 in the heaviest tenth (CGA) | +21 VIDC |
| the spine: `rr_run` asks for the debugger before it counts a tap; `rr_input`'s sixteen keys through XLAT; `rr_mcall`'s return offset from a register | -650 to -820 on all three adapters | -4 spine |

**Before and after**, the bench's frame and the predicted real rate
(`C` and `t` from each run's own stages):

| adapter | backdrop | mean frame | heaviest tenth | a tick | fps, mean | fps, heaviest tenth |
|---|---|---|---|---|---|---|
| CGA | nebula | 327.7k -> 323.3k | 420.7k -> 415.4k | 14.81k -> 13.42k | 14.20 -> 14.45 | 10.81 -> 10.99 |
| CGA | none | 287.6k -> 283.1k | 373.7k -> 370.4k | 14.84k -> 13.42k | 16.41 -> 16.72 | 12.28 -> 12.46 |
| CGA | template (9) | 337.7k -> 333.3k | 444.2k -> 438.3k | 14.85k -> 13.51k | 13.74 -> 13.98 | 10.17 -> 10.37 |
| CGA | planet | 335.9k -> 331.2k | 447.5k -> 436.9k | 14.94k -> 13.42k | 13.82 -> 14.08 | 10.08 -> 10.40 |
| Hercules | nebula | 376.4k -> 371.9k | 478.9k -> 472.2k | 14.84k -> 13.47k | 12.21 -> 12.41 | 9.38 -> 9.57 |
| Hercules | none | 332.5k -> 328.9k | 418.1k -> 408.0k | 14.85k -> 13.45k | 13.98 -> 14.18 | 10.89 -> 11.23 |
| Hercules | template (9) | 384.8k -> 380.9k | 508.5k -> 505.8k | 14.97k -> 13.54k | 11.91 -> 12.10 | 8.81 -> 8.92 |
| Hercules | planet | 386.8k -> 382.5k | 517.5k -> 512.7k | 14.89k -> 13.47k | 11.85 -> 12.04 | 8.64 -> 8.78 |
| VGA | nebula | 286.0k -> 283.1k | 368.3k -> 360.6k | 14.91k -> 13.44k | 16.51 -> 16.72 | 12.47 -> 12.82 |
| VGA | none | 250.8k -> 247.3k | 338.6k -> 328.7k | 14.81k -> 13.41k | 19.14 -> 19.43 | 13.71 -> 14.20 |
| VGA | template (9) | 293.7k -> 288.3k | 390.8k -> 380.6k | 14.82k -> 13.41k | 16.03 -> 16.38 | 11.68 -> 12.07 |
| VGA | planet | 292.1k -> 288.4k | 396.4k -> 380.9k | 14.90k -> 13.41k | 16.13 -> 16.38 | 11.51 -> 12.08 |

The mean is the trustworthy column: -4.4k to -4.7k on CGA, -3.6k to
-4.5k on Hercules, -2.9k to -5.4k on VGA (two runs of one build differ by
some 300 cycles a frame on the 5150s and up to 3k on VGA, whose flip
waits for the retrace; the heaviest tenth is 23 frames and noisier
still). So the pass is worth **about a quarter of a frame a second**,
most of it the tick's. The navigation bench (`rrbench.py nav c`) moves
with it: the overlay's turn 241.6k -> 237.8k, the station at dock scale
369.3k -> 364.8k, the jump's streaks 280.9k -> 278.1k.

**Exactness.** The tick: `fl_link` reads or writes no state differently
when a request is there (`t_regulus_sim` green, the bench's W and
backdrop equal `rrsim`'s on every frame of every run). Pixels: the
bench's glass cannot be compared between two builds of different speed
(the frames before the host takes the clock differ, and the HUD's round
robin and the dust with them: two runs of ONE build agree, base against
any faster build does not), so each drawing change was checked in a
throwaway build that draws with the new code and compares with the old:
every glyph `vid_text` and `vid_stext` drew over the bench against the
old loop's bytes read back off the card (149 + 107 glyphs on the CGA,
446 on Hercules for the row step), and every rectangle `vid_rects`
copied against COMPOSE (1,403 + 877 rectangles; red - the run hangs -
with the pair's step two bytes out). `rrexact`'s glass check and the
`regulus*` rows are the final pass's.

**A lesson for the next pass here.** The bytes-times-4.34 rule
over-predicts after a LONG instruction: `REP MOVSW`, a `MUL`, a shift by
CL run long enough for the 8088 to fill its queue, so the four bytes
behind them are nearly free already. `vid_rce`'s pairs lost six bytes of
code a pair and were predicted -2.2k a frame; they MEASURED -0.6k.

**Tried and left out.**

- *The generic row loops working out their own row pointer*
  (`vid_rects` stores `vid_p` and `vid_xb` for a loop no card we draw
  takes). -250 a frame in a fight, -300 to -970 in the heaviest tenth,
  -1.5k in the jump's streaks (27 pieces a frame), for +37 bytes of VIDC
  and +36 of VIDH. A poor trade in a fight; it is a commit of its own on
  the branch `...-optional-vidrgset`, verified (the generic loops forced
  and compared, 1,232 rectangles), for the owner to take or leave.
- *The dust bytes' loop* (4.9k a frame, 205 cycles a byte): it needs
  three segments (the list and the pixel in COMPOSE, the row tables in
  ours, the card) with two registers to hold them, and every other shape
  tried on paper costs what it saves.

**Looked at and left** (each with what it would take):

- **The HUD every other frame** (3.6). On the CGA a pass is 12k: 5.5k of
  it runs every frame whatever the rule (the block's compare and copy
  1.4k, the derive, the OWN well, the urgent instruments), so the round
  robin on alternate frames is about -1.7k a frame and the whole pass on
  alternate frames -5.5k, with the lamps a frame late. The owner asked
  on 2026-12-18 for the shields and hull to be looked at SOONER; this
  goes the other way. Not built.
- **The tick** is flat: after `fl_link` the largest piece is the
  player's turn (2,540 cycles an axis a turning tick: seven `FL_ROTM`s
  at 290, of which 92 are the three shifts by CL), then nothing over
  1.1k. A cycle here is still worth 2.8 to 3.4 of a frame's.
- **W1.FRAME** (15k, 23k with a nebula) is straight-line copies and the
  area's rule; no routine over 5k, nothing repeated.
- **The present is bound by the card**: 560 words a frame at 41 cycles
  on the CGA is 23k of its 34k, and what is left is 33 cycles a row and
  620 a rectangle.
- **The kernel's timer interrupt**: 3.0k cycles on a period that chains
  to the ROM's tick and 1.6k on the one between (sch_isr, the ROM's int
  8, the rate hook), 36.4 a second: 2.3% of the processor, 8k of a frame
  at 13 a second - the largest single item this pass met, and the
  kernel's (3.11).
- **The watchdog's breadcrumbs** (`RR_WATCH`, on while the hard freeze is
  open): some 650 cycles a frame in `rr_mcall`, `rr_svc` and `rr_sndpt`.
  They go with `RRWATCH ?= 0`.
- **VGA's latch wait** (3.9k a frame at the mean, 5.8k in the heaviest
  tenth): R3DP waits for the flip before it draws the other page. A
  third page would draw through the wait; it needs a third damage
  history in R3DP and VP.
- **Hercules beside a colour card** presents COMPOSE through `vid_rhe`,
  which could take `vid_rce`'s pairs (four rows a group); the bench's
  Hercules is the lone one, which flips, so it was not measurable here.

### 7.10 The 3D module, instruction by instruction (2026-12-18)

A pass over R3D alone before the first release (`rr3d.asm`, `rr3dp.inc`),
looking for what was left once nothing was one routine's fault. Every
figure is MEASURED by `rrbench.py` (239 frames, `il=1,dust=1,neb=1`, the
three machines; areas 0, 6, 7 and 9) unless it says PREDICTED; a stage's
figure is the stage's own cycles, the mean and the mean over the BASE's
heaviest tenth of frames. Two runs of one build differ by 100 to 250
cycles in a stage at the mean (the kernel's timer interrupt and SND's
service land in a stage by chance, and the dust of two runs differs), so
nothing under that is claimed. Every picture is the same: `rrexact` `all`,
`ship`, `tpl`, `keep`, `fx`, `nav`, `fd`, `lane` and `props` on CGA, VGA
and the lone Hercules, `all`, `ship`, `keep`, `tpl` on R3DH into
COMPOSE (`RRPRIMARY=herc`), and `ship`, `tpl`, `prims`, `keep` on the
EGA's cores (a VGA run as an EGA, `RR_EGATEST`, in a tree of its own).

| what | where it shows | cycles a frame, mean / heaviest tenth | bytes |
|---|---|---|---|
| a kept ship's replay loop (`r3_skdraw`): the cores' exits aimed at the loop for the replay, the move and the view's height its immediates, the record in the order it is read, the segment's end, offset and phase `r3p_seg`'s own code (`r3p_segk`) | meshes, a replayed frame | CGA -3.7k / -0.6k, Hercules -3.5k / 0, VGA -4.3k / 0 | R3DC +2, R3DH +2, R3DK +4, R3DP +13 |
| `r3_lace` as ten immediate stores (a table walk that saved and restored four bytes a core, twice a frame) | backdrop, an interlaced frame | CGA -1.5k / -1.1k, Hercules -1.6k / -1.8k | +51 (R3DC, R3DH, R3DK) |
| `r3_proj`'s two x 4096 by shifts, `r3_sar12` without a 12-place count | transform | nebula -1.1k / -1.1k on all three; one projection -0.2k | +16 |
| a full draw: `r3_lnext` / `r3_rnext` without the corner count, `r3_drawob0`'s face loop in registers, its multiples unrolled | meshes, a frame drawn in full | CGA -1.4k / -3.8k to -4.8k, Hercules -1.8k / -3.2k to -4.3k, VGA -1.1k / -3.5k to -4.3k | -52 |
| `r3_xform`'s box: no jump for a vertex that is no end | transform, a full frame | PREDICTED -0.4k; measured -0.07k / -0.23k, inside the noise | +10 |
| R3DK: a page erase decides a box's odd byte once | erase, a lone Hercules | -2.3k / -2.6k (area 7), -1.9k / -2.7k (area 0) | R3DK +16 |
| R3DP: `r3_pcore` (no dispatch an edge), a core's end an immediate, a kept disc's row off memory | meshes and backdrop, VGA | meshes -2.4k / -4.2k; backdrop (kept discs) -0.9k / -1.7k | R3DP -58 |
| an interlaced row passed by the row's own step (`.s1`), the four skip stubs gone | backdrop, a polygon under the interlace | planet: CGA -0.9k / -2.0k, Hercules -1.5k / -3.5k; a template: -0.7k / -1.1k and -1.0k / -1.4k | R3DC, R3DH -107, R3DK -157 |

**All of it, the base tree (`e6d17dcb`) against this pass** (a frame's
whole work, thousands of cycles; the frame rates PREDICTED by section 1's
formula from each run's own tick):

| adapter | backdrop | frame mean | heaviest tenth | fps mean (PREDICTED) | fps heaviest tenth (PREDICTED) |
|---|---|---|---|---|---|
| CGA | none | 287.6k -> 281.6k (-6.1k) | 375.6k -> 371.8k (-3.8k) | 16.41 -> 16.80 | 12.21 -> 12.36 |
| CGA | planet | 336.4k -> 327.1k (-9.3k) | 447.7k -> 436.1k (-11.6k) | 13.80 -> 14.23 | 10.08 -> 10.37 |
| CGA | nebula | 328.2k -> 320.3k (-7.10k) | 422.0k -> 416.1k (-5.9k) | 14.18 -> 14.56 | 10.76 -> 10.92 |
| CGA | template | 337.7k -> 328.8k (-8.8k) | 445.8k -> 436.4k (-9.4k) | 13.74 -> 14.15 | 10.12 -> 10.36 |
| Hercules | none | 332.4k -> 324.6k (-7.8k) | 422.3k -> 409.4k (-12.9k) | 13.98 -> 14.35 | 10.76 -> 11.13 |
| Hercules | planet | 387.0k -> 374.7k (-12.3k) | 516.0k -> 501.9k (-14.1k) | 11.84 -> 12.27 | 8.65 -> 8.92 |
| Hercules | nebula | 376.0k -> 365.4k (-10.6k) | 480.6k -> 471.5k (-9.1k) | 12.22 -> 12.61 | 9.36 -> 9.58 |
| Hercules | template | 385.1k -> 373.8k (-11.3k) | 504.5k -> 494.5k (-10.0k) | 11.91 -> 12.30 | 8.88 -> 9.08 |
| VGA | none | 252.0k -> 242.8k (-9.1k) | 332.7k -> 332.5k (-0.2k) | 19.04 -> 19.86 | 13.97 -> 13.97 |
| VGA | planet | 292.5k -> 283.8k (-8.7k) | 392.1k -> 383.0k (-9.1k) | 16.11 -> 16.66 | 11.65 -> 11.94 |
| VGA | nebula | 286.7k -> 276.6k (-10.0k) | 375.6k -> 361.9k (-13.7k) | 16.47 -> 17.14 | 12.21 -> 12.73 |
| VGA | template | 291.8k -> 284.6k (-7.2k) | 397.2k -> 380.4k (-16.8k) | 16.15 -> 16.60 | 11.47 -> 12.01 |

The modules after it: R3DC 31,112 -> 31,032 bytes, R3DH 31,672 -> 31,592,
R3DK 31,632 -> 31,520, R3DP 30,778 -> 30,710; bss 8 to 41 bytes less.
`tools/rrbench.base.json` is NOT moved (it is the options' off-cost
base, 5.4, and this pass changes no option's cost).

**Tried and not kept** (each built and measured):

- *The cores RET, `r3p_seg` CALLs them* (so a replayed segment skips
  `r3p_segend` with no patch): the replay gained 1.0k to 1.4k at the mean
  and a frame drawn in full LOST some 0.4k to 0.9k on Hercules (a CALL
  and a RET a segment where a JMP was). The patched exits gain more on a
  replay and cost a full frame nothing.
- *`r3_poly`'s scan and the chain walks laid out so the common case
  falls through*: a face has four corners and half of them are a new
  least or most, and a wrap or a chain's end pays the jump a level edge
  saved. No gain in ten runs; not kept (the box in `r3_xform`, twenty
  vertices, is the one place it pays).

**Looked at and left** (what a trace of a replayed and a full frame says
of each; the first figures are a CGA nebula frame's):

- The rows (63k to 76k, 40% of R3D): 74 bytes a row, fetch-bound. Each
  byte-saving idea costs a memory read or a register the row does not
  have (the left byte and mask as one word needs x doubled; one 8.8
  register an edge needs two index moves). At its floor, as section 2
  said.
- An ink's patch (`r3c_*_patch`): 14 sites, ~420 cycles a face, some 3k
  a frame on every frame. The sites are the row's price; fewer sites is
  a longer row.
- The cores' switch between a WHITE ink and another (`R3KP`: ten stores,
  388 cycles, four a frame with a gunship: 1.5k). A replay needs four of
  the ten; a second set of routines for it is ~160 bytes for ~0.6k on a
  replayed frame. Not built.
- `r3_skseg` (a recorded segment, 360 cycles, 6.8k of a full frame): 13
  instructions, the bound check 60 of them; it cannot be once a face
  without holding a face's worst case back from the record (which
  changes what replays).
- The planar interlace stub (`.k`, six memory operands a passed row):
  the row's own jump back is what the interlace patches, so the 1bpp
  answer (`.s1`) loops. Doubling the slopes instead overflows the
  signed-byte step on an edge of over 64 px a row and overshoots an odd
  segment's end. PREDICTED -1k to -2k on a VGA planet frame; not built.
- A kept disc's passed row on CGA and Hercules (`r3c_tab.k1`, ~60 cycles,
  32 a nebula frame): the skip written over the phase-1 entry itself
  would save ~0.8k a frame for ten more stores a frame. Not built.
- The dust step (13k, ~1,000 cycles a particle), the erase (16 to 24
  cycles a word), the lines (33 cycles a pixel): at the card's or the
  arithmetic's price.
