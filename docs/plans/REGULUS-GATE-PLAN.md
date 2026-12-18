# Regulus Run: the lanegate's passage, options to make it fast (2026-12-16)

**Kept LIVE at the first-release wrap-up (2026-12-18)**: nothing here was picked or built for the first release; its options are the next round's to choose from, listed in [REGULUS-NEXT-ROUND.md](REGULUS-NEXT-ROUND.md) section 3.

**Status: PROPOSED. Nothing here is built and nothing in REGULUS-SPEC changes
until the owner picks.** Every figure is marked MEASURED (MartyPC's cycle
counter, the 5150 twins and `os8088_xt_vga` at 4.77 MHz, this tree at
`a931e34f`) or PREDICTED (arithmetic on measured figures). The pictures are
mock-ups drawn through the reference renderer's own inks and pasted into real
cockpit screenshots; `regulus-gate/gatemock.py` makes them again.

The owner's ask: the gate flythrough looks great and runs at about 5 frames a
second close in. Make a plan and options: optimisation, or another approach
entirely. The gate need not stay the same; flying through a simple gate
should. Three ideas came with it: culling faces that are not visible, guide
lines that put the ship on an autopilot line with a known facing, and a flat
gate with concept art.

## 1. The short answer

- The slow part is the whole last 0.45 km, and the dearest stretch is
  0.28 to 0.10 km. The frame there is 850 to 1,090k cycles; a frame with no
  gate is 200k.
- Culling cannot fix it. Only the 8 faces in view are drawn already. The
  cost is in four things that all grow with how much of the view the gate
  covers, and the mesh path is close to its floor on each.
- **On its axis, wings level, the gate IS rectangles.** True perspective
  gives three nested rectangles there, and rectangles cost a fraction of what
  faces cost. That makes the owner's second and third ideas one design:
  approach lights and a lock put the ship on the line, and on the line a flat
  gate is exact.
- Recommended: **option 2** (lights, LANE LOCK, the gate flat on the line).
  PREDICTED 11 to 19 frames a second through the passage on CGA and Hercules
  and 18 to 23 on VGA, where today is 4 to 7.

## 2. What is measured today

**Method.** `regulus-gate/gatebench.py`: `tools/rrbench.py nav`'s run
(the flight stepped through the mailbox two ticks a frame, the guest's blocks
equal to the reference's after every frame, every stage timed) pointed at THE
REGULUS SYSTEM's LANEGATE. Straight in from 0.44 km at full throttle, 24 hu a
frame, the gate's facing as generated (so the view is some degrees off its
axis, as a player's is). MEASURED on all three adapters, 393 frames each, the
blocks EQUAL every frame.

| range | CGA | Hercules | VGA |
|---|---|---|---|
| 3 km, arrived and turning (24 frames, mean / worst) | 316 / 426k | 345 / 448k | 291 / 413k |
| 0.44 km | 555k | 613k | 457k |
| 0.35 km | 637k | 784k | 489k |
| 0.31 km | 729k | 977k | 540k |
| 0.27 km | 855k | 983k | 670k |
| 0.21 km | 869k | 1,020k | 652k |
| 0.19 km | **949k** | **1,091k** | **722k** |
| 0.14 km | 852k | 878k | 689k |
| 0.09 km | 697k | 624k | 543k |
| 0.04 km | 464k | 364k | 416k |
| 0.02 km and through | 267k | 278k | 263k |
| past it, out of view | 200k | 200k | 190k |
| **0.44 km to the ring, 39 frames: mean / worst** | **697 / 949k** | **784 / 1,091k** | **541 / 722k** |
| ...as frames a second in the game (section 2.1) | 6.4 / 4.7 | 5.7 / 4.0 | 8.4 / 6.2 |

![the gate today at six ranges](regulus-gate/now.png)

### 2.1 Frames a second, and slow motion

The game runs the ticks that are owed (36.41 a second, at most 4 a frame),
then draws, so a rate is `(4,772,727 - 36.41 t) / C` with `t` a tick (12.5k
here, MEASURED) and `C` the frame less its ticks
(docs/plans/REGULUS-PERF-PLAN.md 1). Under 9.1 frames a second the 4-tick cap
binds as well: the passage plays slower than the simulation's clock, about
2.6 s for the last 0.44 km where full speed is 1.9 s (PREDICTED from the
table: 68 ticks, 17 frames of four).

### 2.2 Where a close frame goes

MEASURED: frame 262 (0.26 km) on CGA, single-stepped, 840k cycles, by routine.
The stage table agrees on the other two adapters.

| | CGA | share | what it is |
|---|---|---|---|
| raster rows | 274k | 33% | `r3p_segend` 220k and the edges: about 500 face-rows at ~440 cycles and their set-up, whatever a span's width |
| the perspective arithmetic | 183k | 22% | `r3_ppoly`, `r3_pxf`, the cuts and projections: every face is clipped once the gate passes the view's sides |
| COMPOSE copied to the card | 150k | 18% | `vid_rce`: the box is the whole view (Hercules and VGA draw on the page: no copy) |
| the erase | 62k | 7% | `r3_fillbox`, the whole view (Hercules 159k: the card's writes; VGA 36k) |
| everything else | 171k | 20% | two ticks, the packet, dust, HUD, sound: the frame with no gate |

### 2.3 What follows from it

1. **Culling is already done.** 16 faces, 8 drawn; the other 8 fail the face
   test, which costs 13k (1.5%). Every drawn face is on the screen. No cheaper
   cull finds anything.
2. **Three of the four costs are fixed by coverage.** Rows are a fixed price
   each (REGULUS-SPEC 11.3.3.2 took what was there and says so), and the
   erase and the copy are the whole view once the gate is clipped. A different
   mesh does not change this: each pylon is the view's height on screen.
3. **On the axis the mesh is three rectangles**: the rim's front, the
   aperture's front and its back, each a square at its own depth. Checked
   against the reference renderer; only the mitred corners differ.

   ![mesh against rectangles](regulus-gate/onaxis-check.png)
4. **In a run the gate is never seen from behind.** The ship is in the lane
   one tick after it is in the aperture (18.25.1), and the lane is squares in
   screen space already (18.20), at 139 to 187k a frame (MEASURED 2026-12-07,
   18.25.5).

## 3. The options

| option | what the player sees | a close frame, k cycles (CGA / Herc / VGA) | fps (2.1) | build |
|---|---|---|---|---|
| today | the mesh, every angle | 856 / 1,002 / 643 at 0.26 km, MEASURED | 5.2 / 4.4 / 7.0 | - |
| 1 trim the mesh | the same, and (1b) every other row close in | about 580 / 715 / 520 at 0.26 km, PREDICTED | 7.7 / 6.3 / 8.7 | small, R3D only |
| **2 lights, lock, flat on the line** | lights lead in; the ship is put on the line; the gate as rectangles | 273-390 / 255-407 / 216-258 over 0.31 to 0.15 km, PREDICTED | 12-17 / 11-19 / 18-23 | NAV, FLT, R3D, the reference; `RR_ABI` and `RR_SIMVER` |
| 3 flat at every angle | no mesh at all; the gate never keystones or rolls | as 2, at any angle | as 2 | as 2 less the lock |
| 4 the lane reaches out | lock as 2; the lane takes the ship 0.5 km out, the gate never fills the view | 139-187, the lane's own mean (MEASURED 2026-12-07) | 20+ | smallest: NAV and FLT only |

The ranges for 2 and 3 run from the delta drawing to the simple one
(section 4.1).

### Option 1: trim the mesh path

Keeps the gate and free flight exactly as they are.

- **1a, a hollow box.** Erase and copy the ring's four bars, never the hole.
  At 0.26 km the gate covers 53% of the view (MEASURED on the host) and the
  box is 100%. PREDICTED -95k on CGA, -72k on Hercules, -16k on VGA.
- **1b, every other row close in.** The interlace that backdrops already
  have (11.3.1), for a PERSP object that fills most of the view. Halves the
  rows and the copy. PREDICTED -180k CGA, -215k Hercules, -105k VGA, and a
  comb in the picture.

Together about 5 to 8 frames a second. It is the only option that also helps
the REFINERY at dock range, which is the same frame (17.9.5: 752 / 876k on
CGA). On its own it does not reach a playable rate.

### Option 2: approach lights, LANE LOCK, the gate flat on the line (recommended)

![the approach on VGA](regulus-gate/approach-vga.png)
![the approach on CGA](regulus-gate/approach-cga.png)

1. **Lights.** Each gate has a string of lights along its way through, out
   to about 1.5 km on both sides. They are billboard squares, the lane's own
   kind of marker, so they cost what markers cost and face the eye from any
   angle. A lane's arrival already puts the ship on this line, 3 km out.
2. **LANE LOCK.** Fly into the string (or take the gate's offer, a decision
   below) and NAV has the stick, as in a jump's spool (17.8: *"a jump is point
   to point, not live flying"*). The ship is turned onto the line, the wings
   levelled, and it is carried in at a set speed. Throttle down lets go
   until a commit range.
3. **Flat on the line.** Once the nose is along the gate's axis and the wings
   are level, R3D draws the gate as rectangles instead of faces. That is
   exact there (2.3 item 3), so nothing jumps at the hand-over. The ship need
   not be centred: off the line but parallel to it the squares are still
   squares, only not concentric.
4. **The ring and the lane** are today's. The lane's squares arrive the way
   the gate's just left.

Why it is fast: no clipping and no face-rows (a rectangle is `rep stos` rows
with two end masks); the erase and the dirty list are the bars, not the box;
and the view is still, so a backdrop is KEPT (11.3.5) through the approach.

What it needs, the reference first as every Regulus change:

| where | what | bytes, a guess |
|---|---|---|
| `rrsim.py`, `rrnav.py` | the lock: a funnel test on `ring_bump`'s own `d[]`, the slew of `W` onto the gate's frame and of `L` onto the line, the commit and the release. `RR_SIMVER` + 1, the recordings regenerated | - |
| `rrrender.py` | the flat gate (four rectangles), its box and dirty pieces; a selfcheck that it equals the mesh within a pixel on every locked frame | - |
| `lanegate.rrm` | the front's corners butt-jointed, not mitred, so mesh and rectangles agree at the hand-over (or keep the mitres and accept the corners changing by a few pixels once) | 0 |
| NAV | the lights (markers; a GLARE far off), the lock's tick, the input word (`RRSV_SETINP`, as the spool) | +350-550 |
| FLT | the slew in `fl_ring`'s neighbourhood; `fl_alocal` names the flat level (bits 0-1 of `RRSO_LEVEL` are 0 since `RR_ABI` 188) | +200-300 |
| R3D, all four builds | the rectangles: fill with end masks into COMPOSE, the Hercules page, the planar latches; the bars as the box | +400-600 an image |
| SCR / VID | `LANE LOCK` on the HUD (a toast is 24 characters at most) | +50-100 |

The byte figures are guesses. The mission screen's concept guessed 250 and
cost 629.

Risks, named so they are checked:

- The marker list holds 8 and the overlay's POIs share it. A light is 8 to
  8.7k as a small square and 1.5k as a GLARE (`rrgal`'s cost model, itself
  PREDICTED).
- The slew has to END exactly on the gate's frame in integers, or the flat
  test never passes. Snap inside the last step, under a pixel.
- Hercules flips two pages: each page erases its own last rectangles.
- **An approach that refuses the lock still gets the mesh, at today's
  speed.** Either the funnel is wide enough that no frontal approach misses
  it, or option 1 is built too. A decision below.
- STATE has 13 bytes idle (`rrbudget`). The lock's state has to fit the NAV
  block or the layout moves, and R3D's growth is `rrbudget`'s to pass.

### Option 3: the gate flat at every angle

No lock. The gate is four level rectangles at all times, each at its own
depth along the gate's axis, squeezed by the angle of view. It is option 2's
renderer used where it is not exact.

![mesh against flat slabs off the axis](regulus-gate/anyangle.png)

Face on it is the same picture. At 20 degrees it reads. At 40 it is boxy, at
60 it is wrong, and **it cannot roll**: the stars roll and the gate stays
upright. Every other object in the game is a mesh, so it would be the one
thing that does not turn. The cheapest frames of any option, and the weakest
look. Not recommended alone; choosing 2 leaves it open as a later switch
(flat inside some angle, mesh outside), because the drawing code is shared.

### Option 4: the lane reaches out

The lock of option 2, and then the lane begins where the lock completes,
half a kilometre out, instead of at the ring. No new drawing: the gate is
never large, and the passage is the lane's own frames. The smallest build
(NAV and FLT). Its cost is the concept: the ship is pulled in before it
reaches the gate, so nobody flies through one. A fallback if R3D's bytes
cannot be found.

### Considered and set aside

- **A thinner or simpler mesh** (a flat plate, two pylons and beams). Rows
  are priced per face per screen row, so a plate still pays two full-height
  pylons and the whole view's erase and copy: about 650k PREDICTED. A new
  look for a quarter of the cost.
- **Span coherence, erasing old-minus-new**: weighed and refused in
  11.3.3.1; that stands.
- **The gate on alternate frames** (11.3.6's replay): close in the ring grows
  5 to 10% a frame, and a moved copy cannot follow that.
- **Span tables by range**: on the line the table is the rectangles; off it,
  one table an angle.

## 4. The flat gate: three looks, and what each costs

All three are drawn from the same three squares (rim, aperture front,
aperture back), so the choice is art, not engineering. Each sheet is an
approach on VGA/EGA, then CGA and Hercules.

**A, SQUARED.** Today's gate with its corners squared: red pylons, white
bars, the cyan field. Continuous with the mesh the player saw on the way in.

![A squared](regulus-gate/flat-a-squared.png)

**B, OPEN FRAME.** Four corner blocks joined by thin rails, the field inside.
Lighter on the screen, so more of the stars stay in view.

![B open frame](regulus-gate/flat-b-open.png)

**C, EMITTERS AND BEAMS.** Four lamps and two squares of light. The nearest
thing to the lane's own squares; the least like the mesh at the hand-over, so
it wants a redrawn mesh to match.

![C emitters](regulus-gate/flat-c-emitters.png)

### 4.1 The cost model

PREDICTED (`gatemock.py cost`), from unit costs MEASURED on this tree: 7.6
cycles a byte filled in COMPOSE and 18.3 a byte copied to the CGA (frame
262's trace), 13.7 a byte on the Hercules page and 8.8 on the planar page
(the stage table's whole-view erase). The script takes a rectangle row's
set-up out of each as a guess of 60 cycles. SIMPLE erases the last frame's rectangles,
draws this frame's and copies both; DELTA writes only the bytes that changed.
The whole frame, k cycles, and frames a second by 2.1:

| look | drawing | CGA 0.50 / 0.31 / 0.21 / 0.15 km | Hercules | VGA |
|---|---|---|---|---|
| A | simple | 268 / 351 / 390 / 331 (17.8 to 11.8) | 292 / 407 / 399 / 313 | 220 / 245 / 258 / 243 |
| A | delta | 241 / 273 / 315 / 290 (20.0 to 14.9) | 244 / 275 / 255 / 259 | 213 / 226 / 230 / 216 |
| B | simple | 267 / 326 / 364 / 300 | 288 / 361 / 310 / 308 | 231 / 257 / 269 / 235 |
| C | simple | 228 / 256 / 308 / 324 | 236 / 265 / 329 / 291 | 206 / 221 / 231 / 262 |

Good to about a third either way until a core exists to time. Build SIMPLE
first and measure; DELTA is there if a rate is still short.

## 5. Recommendation and order

Option 2 with look A, and option 1a beside it for whatever still draws the
mesh close in.

1. **The bench first.** `rrbench nav` with `RRNAVPLAN=props` still flies
   KESTREL and `rrbench lane` no longer holds either: on this tree both report
   the guest's blocks DIFFER from the reference's (the lane's in all 184
   frames, cause not looked for). `gatebench.py` is a stopgap for the first.
2. **The reference and the look**: the lock in `rrsim` / `rrnav`, the flat
   gate in `rrrender`, the selfchecks, and host frames of the whole approach
   on all three adapters for the owner to look at before any assembly.
3. **NAV and FLT**: the lights and the lock, the mesh still drawing. Flown
   and looked at.
4. **R3D**: the rectangles on the four builds, `rrexact` scenes for them,
   red on purpose once.
5. **Option 1a**, if step 3's frames off the line are still wanted faster.
6. **The final pass, once**: the passage timed again by section 2's method on
   all three adapters, then the rows that fly or draw a gate today
   (`regulusprops`, `regulus-gal-map`, `regulus-gal-mapx`,
   `regulus-lane-exact`, `regulusexact`) and `regulusmega` for kern_mega,
   confirmed against `tests/suite.py` when the waves are written.

## 6. Decisions the owner holds

1. **Which option**, and for 2 or 3 **which look** (A, B, C, or A with the
   mitres kept).
2. **How the lock is taken**: flying into a light, a key at the gate's offer
   (`ENTER GATE` is there already, 17.10), or both.
3. **Whether the lock can be refused.** If free flight through the ring
   stays, it stays at the mesh's speed unless 1a and 1b are built too. If the
   funnel always takes a frontal approach, the mesh is never large and option
   1 is not needed.
4. **Whether it can be broken**, and until what range.
5. **The speed on the line**: the player's throttle, or one set speed.
6. **The comb of 1b**: acceptable for a second or two, or not at all.
7. **The REFINERY**, which has the same frame at dock range and is not flown
   through: in scope here or its own item.

## 7. Making the numbers and pictures again

    make build/regulus360.img build/os8088-360.img && make marty
    python3 docs/plans/regulus-gate/gatebench.py plan
    RRNAVPLAN=props BENCHOUT=/tmp/g SHOTDIR=/tmp/g SHOTS=250,258,263,269,272,275 \
        python3 docs/plans/regulus-gate/gatebench.py c now-c     # and h, v
    python3 docs/plans/regulus-gate/gatemock.py                  # the sheets
    python3 docs/plans/regulus-gate/gatemock.py cost             # section 4.1
