# REGULUS RUN - systems, subspace navigation and interception (Phase 2)

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** BUILT through N7 and N8's waste items; the dock's launch (S9, `LAUNCH_HU`) since. Carried: the N8 design levers not pulled (with the frame-rate plan), and kern_mega's session beyond VGA. "A choice's outcome that changes the run" is met by the encounters and missions (SPEC 23, 24). Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (re-synced 2026-12-07): BUILT through Wave N7; N8 is MEASURED,
its waste items fixed, and its DESIGN LEVERS UNDECIDED - so this plan stays
in `docs/plans/` until they are.** Built: **N0** (the contracts,
REGULUS-SPEC 17), **N1** (the spine: slot M2, the cache directory, the
mode rows, the keys, the return door, K5's disk prompt), **N2** (flight
without a fight), **N3** (R3D's markers, streaks, the large object,
phases), **N4 with N5** (NAV: the overlay, the selection, the jump,
arrival, abort, interception and escape, SETUP's SYSTEM choice), **N6**
(the panels in both forms, the system map, the dock screen, NAV's
instruments, tones and stings; the screens moved to module SCR in slot M3)
and **N7's props** (REGULUS-SPEC 11.6, 12.11; N7's second system was
replaced by system GENERATION, 18.4, built as the galaxy plan's stage 1).
**N8**: the seven scenes measured (REGULUS-SPEC 17.9.3), the three waste
items fixed and measured again (17.9.4). **Owed** (all in REGULUS-PLAN's
*Owed* list): the levers of 10.3 / SPEC 17.9.3 decided; the dock's launch
(S9); a choice's outcome that changes the run; kern_mega's session
(a protected-mode bracket never run for this phase, 86Box never); the
final pass. The stories below carry their state; none is ticked, because
each one's acceptance includes kern_mega, which has run only part of this
phase (17.15).
Where this plan and REGULUS-SPEC differ, the SPEC is the contract: the
differences are listed in 18.3. The whole-game plan is [REGULUS-PLAN.md](../REGULUS-PLAN.md)
(read its sections 4, 5, 6 and 8 first); Phase 1 is
[REGULUS-COMBAT-PLAN.md](REGULUS-COMBAT-PLAN.md); what exists today is
[../REGULUS-SPEC.md](../../REGULUS-SPEC.md), cited below as `SPEC n`. This
document builds on all three and does not repeat them. Wave N0 turns its
binding parts into REGULUS-SPEC sections before any assembly is written.

Figures are **measured** (quoted from SPEC's measurements on MartyPC's 4.77
MHz 8088), **predicted** (arithmetic, not run on a guest) or **a budget**.
Every prediction here was produced by `tools/rrnav.py`, which does the
8086's integer arithmetic, counts its own multiplies and divides, draws its
bodies and stations through `tools/rrrender.py` unchanged, and prices what
was drawn with SPEC 6.4/6.5/8.3's measured unit costs. `python3
tools/rrnav.py --selfcheck` re-proves the claims marked *(checked)*.

The owner's brief for this round is section 15; what the earlier plans had
already assigned to this phase and the brief does not mention is section 14.

---

## 1. What Phase 2 delivers

Today the game is Skirmish: pick two ships and an area, fight, see a
result. Phase 2 adds **a place**: one star system you fly around in, by
jumping between its points of interest, with fights that find you on the
way.

- The title offers **SKIRMISH** (as now) and **SYSTEM**.
- You start beside a station. Space dust, the station ahead, its planet
  behind it, the sun somewhere else.
- **N** switches Subspace Navigation on: a square on every point of
  interest in view. Aiming at one selects it; the message line names it and
  gives its range and how dangerous the way there is.
- **J** engages: the nose swings onto the line, the dust stretches into
  streaks, the destination grows from a point to the largest thing on the
  screen. Four to ten seconds.
- You arrive: at a planet, close - closer than a fight ever allows; at a
  station, three kilometres out, and you can fly right up to it and dock
  (a placeholder screen for now).
- Or you do not arrive: something pulls you out of subspace and there is a
  ship ten kilometres ahead. Fight it, or run and jump again. The jump
  resumes from where you were dropped.
- **M** is the system map: the whole system from above, on a screen of its
  own.
- Every flight is still recorded from its first tick, across every one of
  those modes, and F9 still saves it.

Not in Phase 2: the galaxy and its lanes, what is inside a station, landing,
trade, missions, factions that do anything, a run that ends. Section 13
reserves what they need.

### 1.1 The stories (the checked list)

A story is done when its acceptance holds on Hercules, CGA and VGA, on
kern_big and kern_mega. Nothing below is done.

*As built (2026-12-07), by story, on kern_big on MartyPC's three machines
unless said; kern_mega has run SYSTEM by keys, a jump and its arrival, a
return door and one lane in a REAL-MODE bracket (`regulusmega`), never a
protected-mode one:*

| | state |
|---|---|
| S1 | BUILT: SETUP's area row offers KESTREL and `SYS <seed>`; NEW RUN is the other way in (SPEC 18.10, 18.17) |
| S2 | BUILT (SPEC 12.8, 17.18) |
| S3 | BUILT; the overlay goes off at every subspace exit (the owner, galaxy plan 13.5) |
| S4 | BUILT (SPEC 17.6) |
| S5 | BUILT (SPEC 17.6) |
| S6 | BUILT (SPEC 17.8) |
| S7 | BUILT, with the lit phase held across the view (SPEC 17.9) |
| S8 | BUILT (SPEC 17.9, 17.10) |
| S9 | HALF: Enter docks to a placeholder screen; **launching does not move the ship** (`LAUNCH_HU`, NOT built: SPEC 17.10) |
| S10 | BUILT (SPEC 17.8, 17.19) |
| S11 | BUILT (SPEC 17.8) |
| S12 | BUILT (in a system's jump; a LANE has no abort, by the owner's decision) |
| S13 | BUILT (SPEC 17.12.1) |
| S14 | BUILT, with tones (SPEC 14.3, 17.5) |
| S15 | BUILT: F9 in any of those modes replays in `rrsim`; on kern_mega in a real-mode bracket only |
| S16 | MEASURED, and over: the Skirmish bad scene moved +1.3 to +5.1k a frame between the Phase 1 base and `74d9dd556` (SPEC 6.5's re-take: Phase 2 with the debris field and the songs) - up to 1.6% on CGA, mostly the simulation's ~3k of new ticks, against the 1% this story asks; not re-taken since |

| | story | acceptance |
|---|---|---|
| [ ] S1 | From the title I can start in a system instead of a skirmish | SETUP's third row offers SYSTEM; Enter puts me 3 km from HIGHDOCK with no enemy; Esc returns to SETUP (N4: built - the AREA row's last choice, KESTREL; by keys on CGA, Hercules and VGA) |
| [ ] S2 | I can fly and look around with nothing to fight | flight as in a fight; the station is a real object I can approach and bump; no target instruments are lit; one backdrop at a time, never two |
| [ ] S3 | N shows me where things are | squares on the points of interest in view, at most 6; off with N; refused in words while an enemy is in contact |
| [ ] S4 | Aiming at a square selects it | the selected square is doubled; the message line shows its name, kind, range and danger; the scanner's dot points at it; sweeping the nose across two neighbours changes the selection once each way, never back and forth |
| [ ] S5 | Tab steps the selection | Tab selects the next point of interest in the list, in or out of view; an edge marker shows where a selection outside the view lies |
| [ ] S6 | J takes me there | a one-second spool in which the ship turns itself onto the line; then streaking dust and a growing destination; 4 to 10 s by distance |
| [ ] S7 | I arrive close to a planet | the planet is the one large object, about two thirds of the view's height; a prompt offers its interaction |
| [ ] S8 | I arrive at a station and can go right up to it | 3 km out on arrival; flying in, it grows past the size any ship reaches in a fight; inside 300 m and slow, a prompt offers DOCK |
| [ ] S9 | Enter docks; Enter again launches | a placeholder screen names the station and its faction; launching puts me 1 km off, facing away |
| [ ] S10 | A jump can be intercepted | the drop-out, a ship about 10 km ahead and closing, a fight by Phase 1's rules; the odds follow the region I was crossing |
| [ ] S11 | I can run | beyond the fight band, J spools the drive; a hit restarts the spool; the jump then resumes toward the same destination |
| [ ] S12 | I can abort a jump | J during a jump drops me into open space where I am |
| [ ] S13 | M shows the system | every point of interest, the regions and their danger, where I am, the selection, the jump's time and risk; arrows select, J engages from there, M returns |
| [ ] S14 | A refusal says why | NO DESTINATION, DRIVE JAMMED, DRIVE CHARGING, ALREADY THERE, each with a tone |
| [ ] S15 | The black box spans it all | a flight that flies, jumps, is intercepted, fights and jumps again saves with F9 in any of those modes and replays tick for tick in `rrsim.py`, on another adapter, and on kern_mega |
| [ ] S16 | None of it costs a skirmish anything | the Skirmish bad scene (SPEC 6.5) is within 1% of today's on every adapter with this phase merged |

---

## 2. What changes underneath, in one page

| today (SPEC) | Phase 2 |
|---|---|
| an AREA is one of nine authored tables: up to four items on WORLD AXES, placed by shifts (12.6) | an **area instance** is built at run time from the system's geometry at the player's position: up to four bodies with general directions, **nudged** only as far as the no-two-in-view rule needs (section 4) |
| the orientation `W` is cosmetic, outside the block, re-squared by the FRAME | `W` joins the simulation block and is re-squared by the tick: where the nose points now decides where a jump goes |
| a station is a backdrop: a direction and a fixed small size | a station (or a gate, a beacon, a wreck) is a **local object** with a position, a range and a bump radius: the simulation's second object |
| the enemy always exists | the enemy may be absent, and may be spawned by an interception |
| one world module ticks (FLT) | FLT ticks while flying; **NAV** ticks beside it (the selection) and alone during a jump |
| M1 holds SHL | M1 still holds SHL; a new slot **M2** holds NAV (section 9) |
| the module cache is one 56KB row at 87% | the cache is a directory over two rows, with a rule for what is kept (9.4) |
| `RR_SIMVER` 6, a 252-byte block, `.RRC` format 1 | `RR_SIMVER` 7, the block plus a NAV block and the system's record in a recording's start state, `.RRC` format 2 (nothing old is kept: overall plan 10.1) |

**The decisions that carry the rest:**

1. **Selection is simulation.** Aiming decides the destination, so the
   orientation, the selection's hysteresis and the nudged directions are all
   deterministic integer state, computed in ticks. The squares on the glass
   are drawn from that state and never the other way round.
2. **One sky per area, rebuilt at every transition.** An area's sky is the
   true one adjusted as little as the one-backdrop budget needs. A jump
   shows the true sky (the view is locked, so nothing can pop). The swap
   between them happens while the bodies that differ are out of the view
   (4.5).
3. **The sun and the planets keep their true directions; the nebula is
   what moves.** Measured over 611 areas of the sample system (4.4).
4. **A body is a disc only when it is big enough to matter.** Everything
   else is a point of interest: invisible with the overlay off, a square
   with it on, a glare point in a jump. So the two-major-objects budget
   never has to hold a whole system.
5. **Out of combat the budget is one large thing**, and it may be larger
   than a ship ever is: a planet 14 degrees in radius, or a station at 1.25
   times the size curve's ceiling. Not both (section 6.5).

---

## 3. The system

### 3.1 Units and scale

| unit | what | range |
|---|---|---|
| **su**, the system unit | nominally **100 km** | x and y are s16 and use **+-16,000 only**, so the difference of any two positions is an s16 and no subtraction can overflow; z is an s8 scaled by 32 (`ZSH` 5): +-4,064 su, a quarter of the half-width. That is the overall plan's "limited verticality" as a format |
| **hu**, the encounter unit | half a metre (Phase 1's) | an area's local objects and the enemy, relative to the player, as today |
| a direction | a unit vector, s2.14, in the WORLD frame | |
| an angular radius | a tangent, 4.12, exactly `rrrender`'s disc radius | |

A system is 3.2 million km across: far smaller than a real one, with
bodies too large for it. That is deliberate and is the same bargain as
the ship size curve (combat plan 5): bearing is true, size is clamped
between a floor and a ceiling, and nothing on the screen can be compared
with anything that would give the scale away. Open question Q8.

**The two layers never mix.** A system position changes only in a jump.
Sublight flight is 270 m/s at most, which is 0.003 su a second: inside an
area the system position is constant, and nothing converts hu to su.

### 3.2 Points of interest

A point of interest (POI) is one 16-byte record. Two classes:

- **bodies** (sun, planet, nebula) are on the sphere: a direction and an
  angular size, derived each time they are needed;
- **local kinds** (station, gate, belt, beacon, wreck, and later anything
  else) become an object in hu when you are there, and are only a square
  from anywhere else.

```
+0   dw x, y        su, +-16000
+4   db z           s8, x 32 su
+5   db kind        1 SUN 2 PLANET 3 NEBULA 4 STATION 5 GATE 6 BELT 7 BEACON 8 WRECK ..
+6   dw radius      su: a body's radius; 0 for a local kind
+8   db ink         a body: material * 8 + shade; a local kind: its model id (9.5)
+9   db aux         a planet's night ink, a nebula's template, a model's variant
+10  db faction     0 none
+11  db zone        the region it lies in (derived; saves a lookup)
+12  db action      the interaction id (6.6): 0 none, 1 DOCK, 2 LAND, 3 GATE, 4 SCAN, 5 SALVAGE
+13  db parent      the POI it orbits, FFh none (the map and the generator use it)
+14  db name        index of its 8-character name
+15  db flags       reserved: hidden until scanned, mission-marked
```

### 3.3 The system record

```
head   16   'RS', version, counts (POIs <= 16, zones <= 8, tables <= 4), the light's POI,
            the system's own danger and encounter table, dw seed, its name
POIs   16 each
zones   8 each      (section 7.1)
tables 16 each      encounter tables: four rows of (weight, faction, ship, profile)
names   8 each
```

The sample system, KESTREL (`tools/rrnav.py`: a sun, four planets, two
stations, a belt, a nebula, a gate and a beacon, five zones, three tables),
is **368 bytes** *(checked: `rrnav.py bytes`)*. A full record (16 POIs, 8
zones, 4 tables) is 528; **the budget is 512 bytes a system** and the
compiler refuses a larger one.

**Authored and generated systems are the same record.** Phase 2's are
authored (a Python table compiled by `rrnav.py`). Phase 3's galaxy generator
writes the same bytes from a seed, so a generated system costs no disk at
all and an authored one (a story system) 512 bytes. Nothing in the tick can
tell them apart. Only the current system's record is in memory: it is
copied into STATE at the door (9.6).

### 3.4 The sky from any position, in 8086 arithmetic

For a body at B and the player at P (`rrnav.body_sky`):

```
v      = B - P                          three subtractions, s16 each
L      = isqrt32(v.x^2 + v.y^2 + v.z^2) three MULs, a 32-bit sum (cannot
                                        overflow: 3 x 32767^2 < 2^32), a 16-round root
d      = (v << 14) / L                  three 32/16 divides -> a unit vector
t_true = (radius << 12) / L             one divide; saturated when L is small
```

That is **2,700 cycles a body** (predicted: 3 multiplies, 4 divides, the
root at ~1,100). The directions are exact to **0.005 degrees** against
floating point over every POI seen from every POI and 600 mid-jump points
*(checked)*; the length is exact, not Phase 1's `rlen` approximation,
because a selection cone is a cosine and a 4% error in a unit vector is the
whole cone.

How often it runs:

| when | bodies | cost |
|---|---|---|
| flying in an area | none: the position does not change | 0 |
| building an area (4.3) | every POI once | in the drop-out's 18 ticks |
| a jump | one body a tick, round robin, the destination on alternate ticks | 2,700 a tick: every body is fresh 3 to 6 times a second, the destination 18 times |

**The size a body is drawn at** (`disp_tan`) is its true tangent clamped:

| kind | floor | ceiling with a local object or an enemy near | ceiling as the destination |
|---|---|---|---|
| sun | 64 (a disc 5 rows high on CGA: always visible) | 170 (SPEC 12.6's) | 300 |
| planet | below 56 it is a glare point, not a disc | 520, 7.2 degrees (SPEC 12.6's) | **1,024, 14 degrees** |
| nebula | fixed: its template, 520 as the rule sees it | the same | a near template |

The two ceilings are the owner's "you can get closer than you would in
combat": the same planet, 1.97 times the radius. 1,024 is a start value and
a lever: 1,230 (17 degrees) was tried first and is 8 to 20% over the frame
budget on CGA and Hercules (section 10).

**In the player's frame** a world direction is `sum d[a] * W[a]`: nine
multiplies for all three components (2,050 cycles), three for z alone (750),
which is all a "how far off the nose" test needs.

---

## 4. Areas, reconciled with combat: the nudge

### 4.1 The rule that stays

SPEC 12.6's rule is kept exactly: **no two of an area's backdrops can be in
the view together, under any roll** - every pair is further apart than twice
the widest view's circumscribed half-angle (37.9 degrees, CGA's) plus both
angular radii. It is what lets FRAME publish one backdrop with a few
compares and R3D draw one. What changes is where the directions come from.

### 4.2 Which bodies an area keeps

An **area instance** is built whenever the player comes to rest somewhere:
on arrival, at an interception, at an abort. Candidates are the bodies that
are discs from here (3.4): the sun always, a nebula always, a planet only
when it is near enough. In priority order:

1. the **pinned** body: the destination, when the destination is a body. It
   keeps its true direction, always;
2. the **sun**: the light comes from it, so a planet's lit side must face
   the sun that is drawn;
3. planets, the largest first;
4. nebulae.

At most four are kept. Everything else in the system is a point of interest
only.

### 4.3 The nudge (`rrnav.make_area`)

Each candidate is placed in turn. If it is far enough from every body
already placed, it keeps its true direction. Otherwise it is **pushed away
from the placed body it violates most**, along the great circle through the
two, until it is exactly the required angle plus a degree from it; then it
is checked again, up to six times. A candidate that cannot be placed (the
required angles do not fit, or six pushes did not settle) is not kept: it
is a glare point with a square, like any other POI.

```
need(i, j) = 2 * CONE + a_i + a_j            angles in 1/1024 turn
             a = atan(tangent)  (a sun: atan(2 t), its flare), from a 64-entry table, rounded up
violated   when  d_i . d_j  >  cos(need)     one dot product and a table read
push(k, j) u    = unit(d_k - (d_k . d_j) d_j)     the part of d_k at right angles to d_j
           d_k' = cos(need + margin) d_j + sin(need + margin) u
```

All integer, deterministic, no trigonometry beyond a 257-entry quarter
cosine and the arctangent table (580 bytes). A push is ~5,400 cycles.
Building an area for KESTREL costs **45,000 cycles on average and 84,000 at
worst** (predicted), once, spread over the 18 ticks of the drop-out: under
5,000 a tick.

### 4.4 Feasibility, on the sample system

`python3 tools/rrnav.py nudge` builds the area at all 11 arrivals and at
600 drop-out points (random moments of random jumps) and proves each with
SPEC 12.6's own check in exact arithmetic:

| | |
|---|---|
| areas built | 611 |
| proof failures | **0** *(checked)* |
| items kept | 1 in 4 areas, 2 in 442, 3 in 165 |
| the sun | kept 610 times, **moved 0 times** |
| planets | kept 239 times, moved 19 times (mean 28 degrees, max 66) |
| nebulae | kept 534 times, moved 362 times (mean 40 degrees, max 100); dropped to a glare 74 times |
| the pinned body | never moved *(checked)* |
| two items in the view at once, turning all the way round at every arrival with pitch and roll | never *(checked)* |

So "up to four" is in practice two or three: from most of a system only the
sun and the nebula are discs, and a planet joins them when you are at it. A
nebula has no surface and no neighbours to be compared with, so moving it
40 degrees is not something a player can see; a planet moves only in the
rare case that two are discs at once.

### 4.5 Keeping the swap out of sight

- **Arrival.** The jump shows true directions; the area shows nudged ones.
  The destination is pinned, so the body the player is looking at does not
  move. The rule itself guarantees every other kept body is more than a
  view away from it, in both skies. What changes inside the view is glare
  points going out as the dust streaks collapse.
- **Departure.** The selected POI may be a nudged body. At the end of the
  spool the tick **re-bases** `W` so that the nose points along the true
  line (a rotation by the nudge's residual, at most a few degrees after the
  autopilot has done its work: 6.1). Again everything else is out of view.
- **Hysteresis.** FRAME's pick stays SPEC 12.6's: the item furthest ahead,
  published inside 51 degrees of the nose. With the rule holding there is
  nothing for an arbiter to do among sphere bodies.

### 4.6 The local object, and the arbiter that remains

A station is not on the sphere. It has a position in hu, turned by every
player turn and moved by thrust exactly as the enemy's is, so its bearing
drifts as you fly round it and no placement rule can hold it.

- **No enemy**: the station is the primary object and one sphere backdrop
  may share the view. That is the two-major-objects budget, and a station
  against its own planet is the best picture the phase has.
- **An enemy and a station**: the station is drawn at no more than the
  fight band's size (a quarter of the view's height), and the arbiter of
  overall plan 8 applies between it and the sphere backdrop: the one nearer
  the nose is drawn, the other is a glare point, with hysteresis (it is
  promoted again only when the drawn one has left the view).
- On arrival the station is dead ahead, 3 km out (`ARRIVE_HU`).

### 4.7 What it costs a fight

Area items become general directions, so FRAME's pick is three multiplies an
item for z and six more for the one published: 18 multiplies where there
were shifts, **about +2,500 cycles a frame with a backdrop in an area of
four** (predicted; 0.8% of a CGA frame). A nebula's two side axes are
another 18 when it is the pick (+3,600). S16 holds this to 1%: if the
measurement says more, Skirmish's authored areas keep today's axis form and
only system areas take the general one (two paths, ~200 bytes of FLT).

---

## 5. Subspace Navigation: the overlay

### 5.1 What is drawn

With the overlay on, `M2.FRAME` writes a **marker list** into SCENE: at
most 6 entries of `(x, y, half-size, style)` in view pixels (the list has
room for 8). R3D draws them after the lines.

| style | drawn as | for |
|---|---|---|
| square | two horizontal runs and two vertical | a point of interest in view; sized round a kept body's disc, else 9 pixels high |
| selected | a doubled square, 13 pixels high, in the alarm ink | the selection |
| edge | a 9-pixel mark pinned to the view's border | the selection when it is out of view |
| glare | a 5-pixel plus | a POI during a jump |

The order is the selection first, then nearest the nose. A POI behind the
player is not marked. Pictures:
`/tmp/claude-0/s/957589517167/scratchpad/nav/overlay_{cga,herc,planar16}_{a,b,c}.png`
(`python3 tools/rrnav.py pics --out DIR`).

**With the overlay off nothing is projected and nothing is drawn**: NAV's
FRAME returns at once. The overlay is how you see the system; without it
the sky is the area's backdrops and the dust.

### 5.2 What a marker costs

- **Projection** (NAV, a frame): z for every POI (3 multiplies), and for
  each one marked the other two components and the perspective (8
  multiplies, 2 divides). 11 POIs with 6 marked: **26,000 cycles**; with 8:
  32,000 (predicted).
- **Drawing** (R3D): a 9-pixel square is two byte-run horizontals (~230
  cycles each) and two vertical walks at ~55 cycles a pixel, about 1,850;
  its box goes into the dirty list as ONE small rectangle, erased and
  copied like a line's piece: ~600 to erase and ~1,100 twice to present
  (this frame's and last frame's). **About 4,700 a marker** on CGA and
  Hercules, 2,500 on the planar card; the selection's doubled 13-pixel
  square about twice that. Six markers: some 30,000 cycles of a turning
  frame in all (predicted). At 13 pixels every square is 7,600, which is
  why only the selection is.

It is a new primitive rather than four of SCENE's eight lines: a square as
lines would be 4 of 8, would pay a piece and a walk an edge, and would be
copied as four boxes.

### 5.3 Selection (in the tick)

`rrnav.select`, every decision the same on every machine:

- Each tick NAV works out how far ahead three POIs are (their cosine off
  the nose, 3 multiplies each: 2,400 cycles a tick), round robin, so every
  POI is fresh within four ticks.
- With no selection, the POI nearest the nose **inside 10 degrees** is
  selected.
- The selection is kept while it is inside **14 degrees**, unless another
  POI is inside **5 degrees** and nearer the nose. Two cones are the
  hysteresis: sweeping the nose across two POIs 12 degrees apart changes
  the selection once, and once on the way back *(checked)*.
- **It is latched.** Looking away keeps the last selection; only aiming at
  another, Tab, or arriving clears it. (Open question Q6.)
- Tab steps to the next POI in the record's order and latches it.
- Kept bodies are tested at their **nudged** directions: what you aim at is
  what is drawn.

### 5.4 What is shown for the selection

On the cockpit's 20-cell message line, below every combat message in
priority: `GORSE    PLANET 1665K KM !` - name, kind, range in thousands of
km, and one or two marks when the way there crosses a dangerous region. It
changes when the selection does, so it costs a redraw (~25,000 cycles,
SPEC 13.3) per selection and nothing a frame. The **scanner's dot** shows
the selection's direction when there is no enemy (the instrument already
takes a direction: SPEC 13.3), and the range field its range.

No text is drawn inside the 3D view in this phase. When combat Wave 7's
small font exists, the selected square alone gets a three-letter tag; R3D
has no text path today and eight labels would cost more than the squares.

### 5.5 Keys

The current map is SPEC 12.1 and 15.1. Nothing existing moves.

| key | does | how it travels |
|---|---|---|
| arrows, Q, E, A, Z | pitch, yaw, roll, thrust | input word bits 0-7, as now |
| Space; Ctrl or X | fire the two mounts | bits 8, 9, as now |
| Tab | next target - **with the overlay on and no enemy: next POI** | bit 10, as now |
| (Wave 7's flare) | | **bit 11 is left for it** |
| **N** | Subspace Navigation on and off | bit 12 `RRIN_NAV`; the tick acts on the press |
| **J** | engage; in a jump, abort | bit 13 `RRIN_JUMP` |
| **Enter** | the interaction on offer: dock, land | bit 14 `RRIN_ACT` |
| **M** | the system map | the mode module's key queue: not simulation |
| F1, F2 | graphics options | as now; F3 becomes STREAKS 12 / 8 if 10.3 needs it |
| F9, F10, Esc | save the flight, the debugger, leave | as now, in every new mode |

N, J and Enter are in the input word because they change the simulation
and must be in a recording. The word is sampled once a frame, so the tick
keeps last tick's three bits and acts on a rising edge.

### 5.6 Refusals

The drive is refused, with a tone and a 20-cell note, when:

| | note |
|---|---|
| nothing is selected | `NO DESTINATION` |
| an enemy is inside the fight band, or hit you in the last 3 s | `DRIVE JAMMED` |
| the drive is recharging (3 s after any drop-out) | `DRIVE CHARGING` |
| the selection is where you are | `ALREADY THERE` |

The overlay itself is refused (`NAV OFFLINE`) while an enemy is in contact:
a fight draws no squares, so a fight's frame pays nothing for them.

---

## 6. The jump

### 6.1 Spool: one second, and the ship turns itself

J starts the spool (36 ticks). NAV ticks before FLT and **substitutes the
input word** (`RRSV_SETINP`, the demo's service) with the pitch and yaw
bits that turn the nose toward the selection. So the turn is the ship's
own, by FLT's own rule and at its own rate, with no steering code in NAV
and none added to FLT. The dust starts to stretch. When the selection is
inside the turn's last step the tick re-bases `W` onto the true line (4.5)
and the jump begins; a target far behind takes longer than a second and
the spool simply waits. Any direction is reached *(checked: four
directions including dead astern)*.

### 6.2 Flight along the line

A jump is a straight line from P0 to a **stop point** and a tick count:

- **stop point**: at a local kind, the POI itself; at a body, short of it
  on the line, at the distance where its disc is exactly the destination
  ceiling (`radius << 12 / 1024`), so a jump ends with the body at its
  largest and never inside it;
- **duration**: `146 + (distance >> 7)` ticks, at most 364: **4 s for a
  hop, 10 s across the system** (a budget; open question Q1);
- **progress** is a table: `f = EASE[(t << 8) / n]`, a 257-entry
  smootherstep, and `P = P0 + (Ps - P0) * f`. One divide, three multiplies
  a tick, and the speed rises from nothing and falls to nothing, so the
  destination's growth lands softly instead of stopping dead.

| route | distance | time |
|---|---|---|
| HIGHDOCK to MERIDIAN (its own planet) | 66 su | 4.0 s |
| ASH to BEACON 7 | 4,500 su | 5.0 s |
| HIGHDOCK to GORSE | 16,700 su | 7.6 s |
| REFINERY to the SHOALS | 19,000 su | 8.1 s |
| HIGHDOCK to the LANE GATE | 26,400 su | 9.7 s |

**You cannot steer.** The view is locked on the line. **You can abort**:
J again ends the jump where you are, in open space (an area with no local
object), and the drive recharges. Open question Q2.

A jump tick is **6,000 cycles** (predicted: the position 870, one body's
sky 2,700, its place in the player's frame 2,050, the decision point's
share), against a flight tick's 6,500 to 10,800 (SPEC 12.5).

### 6.3 What is drawn

- **The destination** is the backdrop: a disc from the moment it passes
  the glare threshold, recomputed 18 times a second. On HIGHDOCK to GORSE
  (`rrnav.py jump`): a point for the first half of the way, then a disc of
  radius 3 rows at 64%, 5 at 83%, 14 at 95% and 40 at the end (CGA rows).
- **Every other POI in the forward view** is a glare point (the marker
  list), true directions. They swing outward and leave the view as you
  pass them.
- **The owner's observation is right, and is a property we can lean on**:
  a body is receding exactly when it is more than 90 degrees from the
  direction of travel, and the view's half-angle is 38. So everything in
  view during a jump is approaching and can only grow *(checked over every
  pair of POIs)*. No shrinking path is needed.
- **The dust is streaks.** A flag in the packet; R3D draws each particle
  as a line from where it was to where its step took it, outward from the
  centre, the step growing with the speed and the particle's layer. Twelve
  particles.

Pictures, eight frames of HIGHDOCK to GORSE on each adapter:
`/tmp/claude-0/s/957589517167/scratchpad/nav/jump_{cga,herc,planar16}_{0..7}.png`.

**What streaks cost.** A line is ~66 cycles a pixel and ~550 a piece
(measured, SPEC 6.5's lever f), and VID copies each piece's box twice.
Twelve streaks at cruise are 150 to 250 pixels: **about 9,000 cycles of
line and 25,000 to 30,000 of erase and present** on CGA and Hercules
(predicted), in a frame that has no ship and, at cruise, no disc. At cruise
a jump frame is 180,000 to 200,000 cycles (57% of CGA's budget); the worst
frame of a jump is the last half-second, when the streaks have shortened
and the disc is nearly full size (section 10).

### 6.4 Arrival

The last tick lands on the stop point exactly *(checked)*. Then the
**drop-out**, 18 ticks: the streaks collapse to dust, the area is built
(4.3), the nose stays where it is. There is no flash: a full-view fill and
copy is over 240,000 cycles on Hercules, most of a frame for a quarter of
a second's effect.

- **At a body**: the area pins it. It is the one large object:
  `arrive_planet_{cga,herc,herc_il,planar16}.png`. Flying does not bring it
  nearer (3.1); looking around does what it always does.
- **At a local kind**: the object is 3 km ahead and you fly to it:
  `arrive_station_{cga,herc,planar16}_{3km,dock}.png`.

### 6.5 The primary object, large

| | in a fight | out of combat |
|---|---|---|
| a planet's radius | 7.2 degrees: 40 x 48 pixels on CGA | **14 degrees: 96 x 80 pixels on CGA, 200 x 130 on Hercules** |
| a station | a backdrop at the floor size, an eighth of the view's height | a real object: an eighth at 12 km, a half at 150 m by the size curve, and **1.25 times that inside 300 m** (`BIG_SCALE`) |

The rule that keeps the budget: **one large thing**. While a local object
is near, the sphere backdrop keeps the fight's ceiling; the destination
ceiling is for a body with nothing in front of it.

What stands in the way of larger:

- **Cost.** Section 10: a planet at 17 degrees and a station at 1.5 are
  both over budget on CGA and Hercules.
- **R3D's transform is 16 bits.** A vertex's offset from the object's
  centre is held in 1/256 pixel, so it cannot pass 127 pixels. On CGA 1.5
  fits; on Hercules (wider pixels) nothing over **1.13** does, so
  `BIG_SCALE` needs a flag in the object record that keeps a large object's
  vertices in 1/128 pixel (one shift in the transform, predicted +150
  bytes). The prototype's Hercules pictures at 1.25 are drawn by widening
  rrrender's range table for one render, which is the same picture.
- **Weak perspective looks flat on a large near object** (overall plan 15).
  It does: the station at the dock is a silhouette with shading, not a
  thing you are beside. Accepted for this phase; the true-perspective path
  stays reserved.
- **A planet is half lit, whatever the sun's direction** (SPEC 11.3's two
  polygons through the centre). Close up, with the sun behind you, it
  should be full. A phase parameter (the terminator as a chord, not a
  diameter) is one byte in the backdrop record and a second cut in
  `draw_planet`: a small story in Wave N3 if the owner minds the picture.

### 6.6 Interactions: the stub, and the table it stands on

An **interaction** is a row of a table, indexed by a POI's `action` byte:

```
db cond       when it is on offer: AT_BODY (arrived at it), NEAR_OBJ (the local object inside
              `range` and the ship below `speed`), ALWAYS
db range, speed
db prompt     index of its word: DOCK, LAND, ENTER GATE, SCAN, SALVAGE
db screen     the mode module screen it opens (0: none, it acts at once)
db handler    what the tick does when it is taken
```

- While a row's condition holds and there is no enemy in contact, the
  message line shows `ENTER: DOCK HIGHDOCK`.
- Enter (bit 14) takes it. In Phase 2 every handler is the same stub: the
  mode becomes DOCK, NAV draws a placeholder screen round the view the way
  SHL draws its screens (the POI's name, its kind, its faction, `SERVICES
  COME LATER`, `ENTER LAUNCHES`), and Enter leaves: the simulation puts the
  ship 1 km from the object, facing away, at half speed.
- Stations, planets, gates, wrecks and anything a later phase invents plug
  in as rows and screens. Phase 3's gate row opens the galaxy map; Phase
  4's dock row loads `STN` into M1.

No tick runs on an interaction screen, so a recording does not see it. An
interaction that changes the run (buying, a mission taken) will need an
**event record** in the recording; the record type is reserved now (8.3)
and Phase 2's one handler needs no payload.

---

## 7. Interception

### 7.1 Regions

A system has up to 8 **zones**, tested in order, first match wins, on x and
y only (a system is nearly flat, so a region is a shape on the map):

| shape | record | test |
|---|---|---|
| disc | centre, radius | two compares, then two multiplies |
| ring round a POI | inner and outer radius | two multiplies and a root: a belt |
| lane between two POIs | half-width | four multiplies and a divide: a trade route |

Each has a **danger** (the odds of 256 at one decision) and an **encounter
table**. A position in no zone takes the system's own pair. Eight bytes a
zone. KESTREL: the patrol round MERIDIAN is 0, the system 18, the inner
system 6, GORSE's surroundings 28, the lane to the gate 48, the belt 90.

### 7.2 The rule

- A jump has a **decision point every 64 ticks** (1.76 s), except in its
  last 32 ticks: you are never pulled out on arrival.
- At a decision point: the zone at the current position; **one draw** of
  the simulation's generator (`rrsim.draw`: the LCG, one draw per
  decision, as Phase 1's rule has it); an interception if the draw is
  below the zone's danger.
- Then **one draw** picks the table's row by weight (faction, ship type,
  AI profile; one ship), and **one draw** places it.
- After an interception or an abort, the next two decision points are
  skipped (`SEG_GRACE`), so a fight is never followed at once by another.
  An arrival skips none (`RR_SIMVER` 14; it skipped them too until then,
  which cut the interception rate to about a third).

It is deterministic and replays *(checked: the same seed gives the same
decisions, draws and result)*, and the odds it produces are the zones' own
*(checked over 1,500 seeds a route, within sampling)*:

| route | time | intercepted | by |
|---|---|---|---|
| HIGHDOCK to MERIDIAN (inside the patrol) | 4.0 s | 0% | - |
| ASH to BEACON 7 | 5.0 s | 24% | mixed |
| HIGHDOCK to GORSE (across the belt) | 7.6 s | 40% | raiders, 58% |
| HIGHDOCK to the LANE GATE | 9.7 s | 56% | gunships, 51% |
| REFINERY to the SHOALS | 8.1 s | 64% | raiders, 58% |

Those are a sample's numbers, there to show that a safe run and a
dangerous one differ by the map and nothing else. The map screen shows a
route's risk before you take it.

### 7.3 The drop-out

The same 18 ticks as an arrival, with the alarm and `INTERCEPTED` on the
message line (and, with Wave 7's portraits, a face and a taunt). The area
is built at the interpolated position: open space, usually the sun and the
nebula. NAV writes a spawn request into STATE; FLT's next tick sets the
enemy up from it.

**The enemy appears 10 km out** (20,000 hu), inside 20 degrees of the
nose, flying toward the player in APPROACH. On the size curve that is just
inside the stretch band: about a seventh of the view's height, readable
and plainly not yet a fight (`intercept_{cga,herc,planar16}.png`). It is
inside the 12 km break range, so contact holds, and inside `FENCE`
(29,000). At the ships' speeds (270 m/s at most) the fight band is a
quarter of a minute away or more: time to turn and run, or to choose.

### 7.4 Getting away, and what happens to the jump

- **Win**: the enemy is destroyed or jumps out. The area stays; the
  selection is still latched; the overlay comes back on.
- **Run**: with the enemy **beyond the fight band (2.5 km)**, J spools the
  drive: **3 seconds** instead of one, and a hit on shields or hull
  restarts it. So a faster ship can leave and a slower one must fight.
  (Phase 1's contact-lost rule, 12 km for 5 s, still ends the encounter on
  its own.) Open question Q7.
- **Lose**: the result screen, as in a skirmish.
- **Afterwards** the jump is a new jump from where you are to the same
  destination: its time is the remaining distance's, its first two
  decision points are skipped.

---

## 8. State, determinism and recordings

### 8.1 What joins the simulation

| | where | bytes |
|---|---|---|
| `W`, the orientation | the simulation block (it was FLT's scratch) | 18 |
| the enemy-present flag, the local object (kind, model, position, bump radius) | the simulation block | 14 |
| **the NAV block**: mode (AREA, SPOOL, JUMP, DROP), flags (overlay), last tick's key bits, the selection, where we are, the destination, the sweep, the drive's timers, the position P, the jump (P0, the stop point, t, n), the area instance (4 items of poi, kind, tangent, direction), a pending spawn | right after the simulation block, inside STATE's 512 bytes for it | ~128 |
| the system's record | STATE, constant while in the system | 512 |

The checkpoint CRC covers the simulation block and the NAV block as one
run of bytes (about 420; FLT's spread CRC takes about 28 ticks instead of 18).
`W`'s re-squaring moves from "every fourth FRAME" to a tick count, which
it must: a frame count differs between machines.

Derived, outside the CRC, rebuilt from the above after any load: each
POI's displayed direction (96 bytes of STATE's scratch).

**RUN and META** (overall plan 9) are not built in this phase. Everything
above is RUN state by nature: it is the "where am I" of a run. Phase 3
makes it a block with a file. **Quitting in Phase 2 loses your place**:
SYSTEM starts at HIGHDOCK every time.

### 8.2 Who ticks

| mode | TICK stages | what the tick is |
|---|---|---|
| SYSTEM (flying in an area, with or without an enemy) | `M2.TICK`, `W1.TICK` | NAV: keys, selection sweep, spool and its autopilot, interaction offers. FLT: flight, the enemy, the local object |
| JUMP | `M2.TICK` | NAV alone: the position, one body, the decision points |
| MAP, DOCK | none | the simulation stands still |
| FLIGHT (Skirmish) | `W1.TICK` | as today: M2 is not in the row |

The mode is a function of the NAV block's mode byte: NAV queues the mode
request at the tick that changes it, so a replay changes mode at the same
tick. `tools/rrsim.py`'s `tick()` calls `rrnav`'s tick the same way, and
the two host files together are the reference.

### 8.3 Recordings

- **One stream across every mode.** A record is still (hold, input word).
  FLT appends it in SYSTEM; NAV appends it in JUMP, from the same include
  (`rrring.inc`, shared SOURCE, overall plan 4.5), so exactly one module
  records each tick.
- **The start state** is the simulation and NAV blocks (the 512 bytes
  `RRST_RSTART` already holds) **and the system's record**, so a file
  replays with nothing else. A segment's start grows from 252 bytes to
  about 950; `.RRC` format 2.
- **`RR_SIMVER` 7.** Nothing older is kept (overall plan 10.1): the
  shipped demo recording and the test recordings are regenerated.
- **A reserved record type** for events made by a screen that does not
  tick (6.6): `hold = 0` is impossible today and becomes "event: id,
  length, bytes".
- **F9 works in SYSTEM and JUMP** because SHL stays in M1 in both
  (section 9). In MAP and DOCK no tick runs and the key is not taken; the
  flight saved on leaving them is the same flight.
- kern_mega: the save from a real-mode bracket is still the spine's
  deferred write (SPEC 5.2); the larger start state rides in SHL's file
  buffer (5.0KB of its bss, from 4.3KB).

---

## 9. Modules and memory

### 9.1 NAV goes in a new slot, M2

The overall plan's slot table has "M1, later M2". This is where the later
arrives. Three places were weighed:

| NAV in | what it means | verdict |
|---|---|---|
| M1, in SHL's place | SHL's flight duties (F9, the F keys, notes, Esc) vanish during a jump unless NAV copies them; SHL must be reloaded on arrival and its INIT reads the disk | no |
| W1, in FLT's place during a jump | the overlay and selection would have to be FLT's (they run while flying); FLT must learn to be reloaded mid-flight | no |
| **M2, beside SHL and FLT** | NAV is one module with one subject: everything about the system. FLT flies, SHL keeps the keys and the save, and a Skirmish's mode row never names M2 | **yes** |

Slot M2 is 24KB, a row of the launch claim like the others, with M1's verb
class (`RRV_M_TICK`, `RRV_M_FRAME`). Later, `MIS` (missions that watch a
flight) is the same shape: a mode module that runs beside the world.

### 9.2 Who owns what

| module | Phase 2 adds | predicted bytes |
|---|---|---|
| **NAV** (M2, new, `rrnav.asm`) | the NAV tick (keys, selection, spool, jump, drop-out, zones, decision points, the spawn request); the sky and the nudge; its FRAME (the marker list; in a jump, the whole packet); the map screen; the interaction screen; the system records | image ~10.7KB (tick 2.6, sky and nudge 1.4, frame 1.2, map 1.8, interaction 0.6, text cells 1.2, tables and two systems 1.9), bss 1.5: **12.2KB, 50% of M2** |
| **FLT** (W1) | `W` in the block and re-squared by the tick; flight with no enemy; the local object; the area's items read from the NAV block as general directions; the spawn request; the ring's code as an include | +1.6KB: 12.1KB, 42% of W1 (before Wave 7) |
| **R3D** (W2, three builds) | the marker list; streak dust; the large-object flag; a guest model slot (9.5) | +1.0KB image, +1.0KB bss a build: the 1bpp build reaches **75%**, the line where SPEC 2 schedules a split (9.5 is that split's first step) |
| **SHL** (M1) | SETUP's SYSTEM row; M in flight; the result after a system flight; a larger save buffer | +1.3KB: 56% of M1 |
| **VID, VP** (V) | the message line's NAV text, the scanner and range for a POI | +0.3KB. VID is already at 75.5% (SPEC 11.3.1): its split (VIDH, VIDC) is due before this lands |
| **SND** (S) | four effects (spool, jump, drop-out, refusal) | +0.2KB of data |
| the spine | slot M2, the cache directory, four mode rows, three input bits, a larger debug block | +0.5KB: 7.7KB of 12KB |

**No flight code is duplicated.** The spool's turn is FLT's own, driven
through the input word (6.1). What NAV and FLT both need - the ring append
and the NAV block's layout - is shared as source. NAV's text cells are
SHL's, factored into an include both assemble.

**Crossings.** SYSTEM adds `M2.TICK` a tick and `M2.FRAME` a frame: about
3.4 a frame, ~1,000 cycles. A SYSTEM frame is then 14 to 17 crossings
against the budget of 16 (overall plan 4.5). The budget becomes 20 for the
SYSTEM and JUMP rows (0.4% of a frame more); Skirmish's stays 16.

### 9.3 The mode graph

```
TITLE -- Enter --> SETUP -- Enter (two ships, an area) --> FLIGHT --> RESULT --> SETUP
                     |
                     +-- Enter (a ship, SYSTEM) --> SYSTEM <-------------------------+
                                                     | ^  |  ^                       |
                                              J      | |  |M |M           Enter      |
                                     (spool, in      v |  v  |        (an offer)     |
                                      SYSTEM)       JUMP  MAP -- J --> (spool)       |
                                                     |                               |
                        arrival, abort, interception +-------------------------------+
                        SYSTEM -- Enter --> DOCK -- Enter --> SYSTEM
                        SYSTEM -- the ship is destroyed --> RESULT --> SETUP
```

| row | TICK | FRAME | flags |
|---|---|---|---|
| 5 `SYSTEM` | `M2.TICK`, `W1.TICK` | `W1.FRAME`, `M2.FRAME`, `W2.DRAW`, `V.PRESENT`, `M1.FRAME`, `V.HUD` | `KEYS`, `VSET` |
| 6 `JUMP` | `M2.TICK` | `M2.FRAME`, `W2.DRAW`, `V.PRESENT`, `M1.FRAME`, `V.HUD` | `KEYS` |
| 7 `MAP` | - | `M2.FRAME` | `KEYS`, `SPKMUS` |
| 8 `DOCK` | - | `M2.FRAME` | `KEYS`, `SPKMUS` |

The map is a screen of its own, drawn by NAV straight onto the card over
the whole screen (`map_{cga,herc}.png` are in the adapters' own pixels and
colours); returning to SYSTEM sets the mode afresh (`VSET`), as leaving a
shell screen does today: about half a second. It sits beside the overlay,
not instead of it: the overlay is for "that one, there"; the map is for
"where is everything, and what is the risk". Open question Q3.

### 9.4 The module cache, and what is kept

Today one machine's modules are 49,904 bytes of a 57,344-byte cache (87%,
SPEC 7.4), and the cache is one segment. NAV's ~10.7KB of image does not
fit, and combat Wave 7 is still growing the others. A single segment ends
at 64KB whatever we do. So the cache changes shape now, and the rule the
owner asked for is written before it is needed.

**Shape.** The cache is a **directory over rows**: `rr_cdir` gains a row
index beside each image's paragraph. Phase 2 has two rows: the existing
56KB and a second of 24KB. The launch claim goes from 242KB to **290KB**
(M2's 24KB and the row's 24KB), of the 448KB ceiling.

**Classes**, a byte in the module directory:

| class | modules | rule |
|---|---|---|
| **PIN** | what every bracket of this machine runs: its V and W2 builds, FLT, SND, SHL | cached at the door, first, never evicted |
| **KEEP** | mode and tool modules: NAV, DBG; later GAL, STN, OUT, MIS | cached at the door after the PIN set, in a fixed priority order, while they fit |

**A miss** (a KEEP module that did not fit is wanted):

1. evict KEEP images, least recently loaded first, until it fits; a PIN
   image is never touched;
2. read it. On kern_big and in a protected-mode bracket that is a read
   into its slot from inside the bracket, at a pause the design already
   has (docking, the map), then a copy of the pristine image to the cache
   before INIT;
3. **in a real-mode bracket on kern_mega no read is possible** (SPEC 6.3),
   so the spine does what it already can: it queues the mode, **leaves the
   bracket, fills the cache at the door, and comes back** into the queued
   mode. A second door is 1.3 to 1.7 s measured (SPEC 7.4). STATE is in the
   launch claim and survives, so the flight continues where it was. This
   path works on every kernel and is the one fallback.

**The gate.** `tools/rrbudget.py` fails the build when the PIN set plus
the largest KEEP module pass the cache, and **prints a forecast** when the
PIN set plus every KEEP module do: that is the day eviction starts being
exercised. In Phase 2 everything fits: row 0 holds the PIN set (~47.8KB
today), row 1 NAV and DBG (~12.8KB of 24KB), no miss can happen, and steps
1 to 3 are built in the phase that first needs them. The whole game's
modules (about 115KB predicted: this set, GAL, STN, OUT, MIS) want a third
row before they want eviction; the claim then is still under 360KB.

### 9.5 Props: more models than R3D should carry

R3D's models ride in its image (2.4KB for four, SPEC 11.5) and R3D is at
69%. Stations of several kinds, a gate, asteroids, a beacon and wrecks are
six to ten more models at ~400 to 600 bytes compiled: they do not go in.

- **Model ids 0-15 are R3D's own** (the ships, the first station), as now.
- **Ids 16 and up are PROPS**, in the **MODELS** shared segment (16KB, a
  row of the launch claim that nothing uses yet). It is filled at the door
  from one lazy part of the `.O88`, `PROPS` (`tools/rrmodel.py`'s output
  for every `.rrm` under `apps/regulus/models/props/`, with a directory in
  front).
- R3D has **one guest slot** in its bss (1KB). When a packet names a prop
  that is not in it, R3D copies the blob from MODELS and converts it in
  place, as its INIT does for its own: ~15,000 cycles, once an area. Its
  loops then read their own DS, as the boundary rule demands (overall plan
  4.5). One guest is enough: a scene has one local object.
- The format is the existing lattice model unchanged: three levels, convex
  hulls, the cull proof.
- **A system needs no prop set of its own until the props pass 16KB**
  (about 30 models). Then a system's record names a pack and the door
  loads that pack; the directory in front of MODELS already allows it.

A belt is not a model: it is an area whose local objects are two or three
asteroid props (the object list is a list of two with an arbiter, combat
plan 13) and a dust option. Phase 2 ships the belt as a POI with one
asteroid; the field is Phase 5's.

### 9.6 Data on the disk

- Phase 2's two authored systems (736 bytes) ride in NAV's image.
- **`SYSTEMS.RRD`** is the pack format, written now so that the generator
  and story systems have somewhere to go: a 16-byte head, a directory, and
  512-byte records. The door reads the current system's record into STATE,
  because a real-mode bracket on kern_mega cannot read a file. Changing
  system (Phase 3) is at a gate, where leaving the bracket for a door is
  natural if the next record is not already in memory. Built in Wave N7.
- The game disk: `REGULUS.O88` is 67,759 bytes today (67 of a 360KB disk's
  354 clusters). NAV packed (~7KB), the props part (~3KB), the growth of
  the three R3D builds and FLT (~5KB) and the pack (4KB) bring the disk to
  about **88 clusters, 25%** (predicted).

### 9.7 kern_mega, item by item

| item | on kern_mega |
|---|---|
| slot M2, the second cache row | rows of the one launch carve: no new claim (the limit is 12); their words join `rr_segd` and `rr_rlist` for a real-mode bracket, as every row's do |
| NAV | lives by the five rules (SPEC 3): no kernel call, nothing through CS, segments from the context block at the moment of use. Its map draws through `RRG_VSEG` and `RRG_VSEG1`, never a sum |
| loading NAV | a copy out of the cache in every bracket; it is in every SYSTEM row, so the door loads it |
| a cache miss | the leave-and-return door (9.4): the only path there |
| the system's record, the props | read at the door, never inside the bracket |
| the save | the deferred write, as now |
| the jump's sounds | FM works in a real-mode bracket; a speaker-only machine is silent there, as now (SPEC 14.7) |
| R3D's guest slot | a copy between two segments with DS and ES from the context block: legal in both kinds of bracket |
| verification | Bochs and 86Box's mr286, the session of SPEC 6.3 extended through a jump, an interception and the map, in a real-mode and a protected-mode bracket |

---

## 10. Performance

### 10.1 The NAV bad scenes

SPEC 6.5 judges a fight by its bad scene. Phase 2 adds four, each the
worst frame of its kind, each while turning (a frame that does not turn
redraws nothing large and is not a bad scene):

| | scene |
|---|---|
| **A** | the overlay on, six squares in view, the station at 350 m (the size curve's ceiling), turning |
| **B** | a jump's worst frame: the last half-second, the destination nearly full size, streaks still drawn |
| **C** | arrived at a planet at the destination ceiling, turning |
| **D** | the station at the dock, at `BIG_SCALE`, its planet in view behind it, turning |

### 10.2 Predicted cycles a frame

`python3 tools/rrnav.py costs`. **Every figure is a prediction**: measured
unit costs (a row 430 on Hercules, 472 on CGA, 476 on VGA; a middle byte
28, 28, 41; a mesh face's set-up 6,400; an object 18,800; a disc's edge
1,000; a line pixel 66 and a piece 550; VID's copy 45 a row and 40 a
word; the planar flip's wait 36,000; the dust 22,500 for sixteen) times
what `rrrender` drew for the scene; two ticks with no enemy taken as
9,000; W1.FRAME, the HUD and the spine as SPEC 6.5 measured them.
Thousands of cycles:

| adapter | scene | ticks | FRAME + NAV | transform | dust | erase | raster | lines, marks | present | total | budget | |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hercules | A | 13.8 | 33.5 | 22.8 | 25.0 | 19.9 | 191.9 | 14.3 | 49.7 | **402** | 398 | 101% |
| Hercules | B | 12.1 | 17.3 | 4.0 | 19.4 | 34.4 | 186.0 | 9.0 | 75.3 | **389** | 398 | 98% |
| Hercules | B, interlaced | 12.1 | 17.3 | 4.0 | 19.4 | 17.8 | 111.9 | 9.0 | 39.7 | **263** | 398 | 66% |
| Hercules | C | 9.0 | 8.0 | 4.0 | 25.0 | 33.8 | 189.4 | - | 72.3 | **373** | 398 | 94% |
| Hercules | C, interlaced | 9.0 | 8.0 | 4.0 | 25.0 | 16.9 | 112.8 | - | 36.2 | **243** | 398 | 61% |
| Hercules | D, x1.00 | 9.0 | 8.0 | 18.8 | 25.0 | 19.2 | 210.6 | - | 40.5 | **363** | 398 | 91% |
| Hercules | D, x1.25 | 9.0 | 8.0 | 18.8 | 25.0 | 28.7 | 260.7 | - | 61.1 | **443** | 398 | 111% |
| Hercules | D, x1.50 | 9.0 | 8.0 | 18.8 | 25.0 | 41.2 | 320.2 | - | 91.4 | **545** | 398 | 137% |
| CGA | A | 13.8 | 33.5 | 22.8 | 25.0 | 13.8 | 143.2 | 13.7 | 37.2 | **334** | 318 | 105% |
| CGA | B | 12.1 | 17.3 | 4.0 | 19.4 | 21.5 | 128.3 | 8.5 | 47.3 | **290** | 318 | 91% |
| CGA | C | 9.0 | 8.0 | 4.0 | 25.0 | 20.6 | 128.3 | - | 44.1 | **270** | 318 | 85% |
| CGA | D, x1.00 | 9.0 | 8.0 | 18.8 | 25.0 | 11.9 | 154.5 | - | 25.1 | **284** | 318 | 89% |
| CGA | D, x1.25 | 9.0 | 8.0 | 18.8 | 25.0 | 17.6 | 186.7 | - | 37.3 | **334** | 318 | 105% |
| CGA | D, x1.50 | 9.0 | 8.0 | 18.8 | 25.0 | 24.6 | 223.6 | - | 52.5 | **393** | 318 | 124% |
| VGA | A | 13.8 | 33.5 | 22.8 | 25.0 | 9.2 | 140.2 | 13.7 | 36.0 | **317** | 318 | 100% |
| VGA | B | 12.1 | 17.3 | 4.0 | 19.4 | 13.1 | 114.7 | 8.5 | 36.0 | **248** | 318 | 78% |
| VGA | C | 9.0 | 8.0 | 4.0 | 25.0 | 12.2 | 114.7 | - | 36.0 | **232** | 318 | 73% |
| VGA | D, x1.00 | 9.0 | 8.0 | 18.8 | 25.0 | 6.9 | 149.9 | - | 36.0 | **277** | 318 | 87% |
| VGA | D, x1.25 | 9.0 | 8.0 | 18.8 | 25.0 | 9.9 | 177.2 | - | 36.0 | **307** | 318 | 97% |
| VGA | D, x1.50 | 9.0 | 8.0 | 18.8 | 25.0 | 13.7 | 212.2 | - | 36.0 | **346** | 318 | 109% |

(HUD 7.2 and spine, sound and list 24.3, or 16.2 on VGA, are in every
total.) Other prices, predicted: a jump tick 6,000; the selection sweep
2,400 a tick while the overlay is on; building an area 45,000 mean and
84,000 worst, once; the overlay's projection 26,000 for six marks.

**Where that leaves us.** The jump (B) and the planet close up (C) fit on
all three adapters at the 14-degree ceiling, without the interlace. The
station at the size curve's own ceiling (D, x1.00) fits. **The overlay
with a large station in view (A) is at the budget on VGA and Hercules and
5% over on CGA, and the station at 1.25 (D) is 5 to 11% over on CGA and
Hercules.** These are predictions of a
kind that Phase 1 found honest to within ten percent once measured, so
the plan carries levers rather than a promise.

### 10.3 The levers, cheapest first

| lever | saves in | cost |
|---|---|---|
| (taken) six marks at most, and an unselected square 9 pixels instead of 13 | A: 13,000 on CGA against eight 13-pixel squares | fewer and smaller squares: it is the start value above |
| unselected POIs as four corner ticks, not a square | A: ~6,000 more | the owner asked for squares: Q4 |
| the projection of unselected marks on alternate frames | A: ~10,000 | a square lags a turn by a frame |
| with the overlay on, a local object is held at the fight band's ceiling (a third of the view) | A: ~55,000 of raster | navigation mode "zooms out" |
| `BIG_SCALE` 1.12 instead of 1.25 | D: ~35,000 on Hercules | a smaller station at the dock; needs no change to R3D's transform |
| the planet ceiling 900 instead of 1,024 | B, C: ~25,000 on Hercules | a smaller planet |
| streaks 8 instead of 12 (an option, F3) | B: ~10,000 | thinner streaks |
| the backdrop interlace, already Hercules' default (SPEC 5.3) | B, C: 125,000 on Hercules | scan lines on the planet |
| the planar flip without its wait (SPEC 6.4's lever) | everything on VGA: up to 36,000 | none |

The recommendation: start from the values in this plan, measure A and D
in Wave N8 on the real harness, and decide `BIG_SCALE`, the ceilings and
the marks from that. They are five numbers in `rrtables.py`.

### 10.4 What a skirmish pays

Nothing by design: its mode row does not name M2, the overlay is refused
in a fight, and a jump is another mode. The two things that do reach it
are FLT's general directions (4.7: +2,500 predicted, held to 1% by S16)
and `W`'s re-squaring moving from the frame to the tick (the same work,
counted in the ticks instead of W1.FRAME).

---

## 11. Waves

One branch and one draft PR after the combat round, a wave a push; an
agent owns separate FILES. Per the owner's pattern (overall plan 10.1): a
wave verifies on the host, with the reference tools and by ONE boot to
look; it NAMES its rows for the trailing test agent and writes none; the
soak union and `test-full` run once, after N8.

| wave | delivers | stories | verification | can start | agent |
|---|---|---|---|---|---|
| **N0 contracts** (DONE: SPEC 17; `rrsim.py`'s hook is N2's) | REGULUS-SPEC sections: the system record, the NAV block, the input bits (with Wave 7's bit 11 agreed), SCENE's marker list and flags, slot M2 and the cache directory, the four mode rows, `.RRC` format 2. `rrnav.py` made normative for the NAV tick, and `rrsim.py`'s `tick()` calling it | - | `rrnav.py --selfcheck`; `rrsim.py --selfcheck`; `checkdocs` | **now** for the documents and `rrnav.py`; the three hook lines in `rrsim.py` after Wave 7's simulation side merges | Fable: short, and every later wave reads it |
| **N1 the spine** (DONE: SPEC 2, 6, 7, 9, 15.1, 17.17) | slot M2, the cache directory and its second row, the mode rows, three keys in `rr_keys`, the debug block's eighth slot, `rrbudget.py` and `rrprobe.py` to match; a NAV module that is only a header and four verbs | - | `make regulus`; the budget table; one boot: the title, a skirmish, F10 in and out | **now**: the spine is not in Wave 7's path beyond one key | Fable: the spine and the ABI |
| **N2 flight without a fight** (DONE: SPEC 12.8, 17.18 - `RR_SIMVER` 8; `rrring.inc` and area items as directions moved to N4 with their first user, 17.16) | FLT: `W` in the block, the enemy optional, the local object, area items as directions, the spawn request, the ring as an include; `RR_SIMVER` 7; the demo recording regenerated | S2, S16 | guest block equal to `rrsim` on a stepped flight; the Skirmish bad scene before and after (the one measurement this wave is allowed: it decides 4.7's two-path question) | after Wave 7's simulation side (same files: `rrflt.asm`, `rrsim.py`) | Opus |
| **N3 what is drawn** (DONE: SPEC 17.9, 17.9.1; the guest model slot left to N7) | `rrrender.py` then R3D's three builds: the marker list, streak dust, the large-object flag, the guest model slot; optionally the planet's phase | (S3, S6, S8) | `rrexact.py` pins for markers, streaks and a large station on all three formats | after the renderer work now in flight merges; `rrrender.py`'s additions are additive and can be written **now** | Opus |
| **N4 the overlay and the jump** | NAV: keys, the sweep and selection, the spool and its autopilot, the jump, arrival and abort, the sky and the nudge, its FRAME; SHL's SYSTEM row | S1, S3-S7, S12, S14 | host: `rrnav` equals the guest's NAV block over a stepped session; one boot on each adapter: N, aim, J, arrive | `rrnav.asm` is a new file and can be written against N0 **now**, driven by pinned state under DBG; it runs for real after N1, N2, N3 | Opus, with the Fable agent of N0 reviewing the nudge and the selection against `rrnav.py` |
| **N5 interception** | zones, decision points, the spawn, the long spool and its reset, the resumed jump | S10, S11 | host: the odds table of 7.2 from the guest's own draws over a stepped run; one boot: a jump across the belt until it is intercepted | after N4 | Opus |
| **N6 the map, the dock, the cockpit** (DONE: SPEC 17.12, 17.12.1, 13.5.1, 17.20 - with the panel of section 17 and the owner's first-look items; owed: the dock's launch; DONE 2026-12-06: NAV's tones - a tone each for NO DESTINATION, DRIVE JAMMED, DRIVE CHARGING and ALREADY THERE, the spool, its giving up, the speaker's departure and a rate-limited selection tick, SPEC 14.3, `RR_ABI` 21, with the wormspace lane's piece `lane` written for Phase 3 stage 2; DONE 2026-12-06: a run-changing choice's event - the map's jump selection is `EVT_SELECT` in the ring, SPEC 17.14, `RR_SIMVER` 11 - and combat music when interdicted, SPEC 14.3; DONE 2026-12-06 (`RR_ABI` 17): NAV's screens out of its slot - first refused under the old slot sizes (SPEC 17.20.1), then made on the owner's direction to size for growth: module SCR in a new slot M3 (20KB), speaking to NAV through the link in SCENE (SPEC 17.21), NAV at 43.7% of M2; owed: S scan in a Skirmish, which can now load SCR on demand but whose panel text and object view are not specified) | NAV's map and interaction screens; the interaction table; VID's NAV line, scanner and range; SND's four effects | S8, S9, S13, S15 | one boot on each adapter; F9 in SYSTEM and in a jump, replayed by `rrsim.py play` | NAV's screens after N4; the VID and SND parts after Wave 7's cockpit work and VID's split | Opus |
| **N7 content** (props BUILT 2026-12-06: SPEC 11.6, 12.11 - the PROPS part, R3D's guest slot in all four builds, per-prop bumps and the lanegate's ring, `RR_ABI` 23, `RR_SIMVER` 13, KESTREL's belt, gate, beacon and REFINERY drawn as props, the `regulusprops` row; owed: a generated STATION's variants (GENVER), K5's disk prompt, a wreck POI) | the props pipeline (`PROPS`, MODELS, the guest slot's consumers): a gate, an asteroid, a beacon, a wreck, two more stations; ~~a second system~~ (replaced by SYSTEM GENERATION, 18.4); `SYSTEMS.RRD` and the door's read; K5's "insert the Regulus disk" | - | `rrmodel` builds and proves every prop; one boot to each POI kind | models and the second system **now** (data, host tools); the door's read after N1 | Opus; artwork as source |
| **N8 performance and the pass** (MEASURED 2026-12-06, merged tree, SPEC 6.5 and 17.9.3: seven scenes A to G, `rrbench.py scenes` / `scenereport`, guest and reference equal every frame; every scene but the turning viewfinder over at its worst tenth on all three adapters - worst E, a fight before a planet at the destination ceiling: 776k Hercules, 661k CGA, 606k VGA; three items look wasteful before any lever - the viewfinder's 2.8M-cycle opening on Hercules, NAV's FRAME at 27-79k against 8-17k predicted, VGA's HUD at 45-69k; the levers listed, none pulled; bases `tools/rrbench.base-74d9dd556.json` and `tools/rrbench.scenebase-9ddc787aa.json`. THE WASTE ITEMS TAKEN (SPEC 17.9.4, `9058d488d`, before = `adda96210` through the same script): the viewfinder's opening frame 2.78M -> 1.60M Hercules, 1.69M -> 1.38M CGA, 2.62M -> 1.51M VGA (one put kind a put, a register walk through the banks, page 1 copied); NAV.F with the overlay off 27-31k -> 14-18k and in a jump at its worst tenth 58-75k -> 43-55k (`nv_unit` remembered, `nv_isqrt` by Newton); VGA's HUD in E 56k -> 16k at the worst tenth (text through set/reset and the latches, a write a row); the bench's stages nest. 25 cells over, against 27; base `tools/rrbench.scenebase-9058d488d.json`. Owed: the levers decided, kern_mega's session, the final pass) | scenes A to D in `rrbench.py`, measured on the three machines; the levers of 10.3 decided; kern_mega's session (9.7); the final pass | S16, and every story's last box | the measurements; the soak union and `test-full`, once | last | Opus for the harness, Fable for the lever decisions |

*Re-synced (2026-12-07):* N4 and N5 are DONE (SPEC 17.19); N6 is DONE but
for the dock's launch and a run-changing choice's outcome; S scan in a
Skirmish was built since (`RR_ABI` 19). N7's owed items: a generated
STATION's variants are DONE (GENVER 2, SPEC 18.7); K5's disk prompt was
BUILT in N1 at the door (SPEC 6.1, 17.13 - the N7 note is stale; what is
owed is a run with the disk really out); a wreck POI exists only in
generated systems (KESTREL authors none). N8: the levers of 10.3 remain
undecided (SPEC 17.9.3's table; scene E fits no three of them), and since
17.9.4 the later re-takes (the lane, 18.21; the eye-line turn, 11.3.4; R3D
resident, 7.4) moved the scenes by a few thousand cycles at most.
kern_mega's session and the final pass are the galaxy plan's G8 as well.

**In parallel with combat Wave 7 and the renderer work, starting now**: N0
(documents and `rrnav.py`), N1, `rrrender.py`'s side of N3, `rrnav.asm`
under DBG (N4), and N7's models and second system. **Waiting**: N2 on Wave
7's simulation merge; R3D's side of N3 on the renderer merge; N6's VID
part on Wave 7's cockpit work.

### 11.1 Rows named for the trailing test agent

| row | tier | asserts |
|---|---|---|
| `t_regulus_nav` | fast | `rrnav.py --selfcheck`: the record's size, directions, the nudge's proof, one backdrop in view, selection hysteresis, jump monotonicity, interception determinism and odds |
| `t_regulus_budget` (exists) | fast | grows to cover M2 and the cache directory's PIN and KEEP sets |
| `regulus-nav-replay` | soak | a recording that flies, jumps, is intercepted, fights and jumps again replays with every checkpoint equal in guest and `rrsim`, per adapter |
| `regulus-nav-sky` | soak | turning and rolling through every arrival area of both systems never draws two backdrops (extends `regulus-sky`) |
| `regulus-nav-overlay` | soak | for pinned orientations the guest's marker list and selection equal `rrnav`'s |
| `regulus-nav-frames` | soak | locked playback of a jump: golden frame checksums, per raster core |
| `regulus-nav-perf` | soak | scenes A to D per adapter against the budget |
| `regulus-nav-mods` | soak | M2 loads, swaps and unloads; the cache directory holds what the gate says; a second door reads no part |
| `regulus-nav-box` | soak | F9 during a jump writes a flight that replays to the live block's checksum |
| `regulus-nav-dock` | soak | dock and launch: the screen, the placement on leaving, the desktop of the cockpit restored |
| `regulus-nav-mega` | soak | the same session on kern_mega, in a real-mode and a protected-mode bracket |

*As built: written under other names - `t_regulus_nav`, `t_regulus_navmod`
(NAV against `rrnav` under unicorn), `regulusnav`, `regulusnavkeys`,
`regulusframe`, `reguluscockpit`, `regulusprops`, `regulusmods`, and
`regulusmega` (real-mode bracket only); every one in the SOAK tier. No row
of `regulus-nav-frames`' or `-perf`'s kind exists (`rrbench.py scenes` is a
measurement), and no dock-and-launch row (the launch is not built).*

---

## 12. Risks

| risk | answer |
|---|---|
| the overlay with a large station is at or over budget (10.2, scene A) | four independent levers beyond the one already taken; measured in N8, not hoped |
| nudging is noticed: a nebula in a different place from two stations | it has nothing to be compared with, and it is the only body that routinely moves (4.4). If it is noticed, a nebula that cannot keep its direction is dropped to a glare instead of moved: one line of `make_area` |
| a re-based `W` at departure is a visible jerk | it follows the autopilot, so it is the residual of one turn step; if seen, the spool's last four ticks blend it in |
| the selection is hard to make among crowded POIs (five squares within ten degrees, as from HIGHDOCK looking sunward) | Tab steps through them; the map selects; the steal cone is a number |
| two modules ticking in one mode diverge from the reference | one reference (`rrsim` calling `rrnav`), one block layout emitted to both, and the replay row compares the whole run |
| FLT and R3D are being edited by the combat round | N2 and R3D's N3 wait for those merges; everything before them is in new files |
| R3D reaches 75% with this phase | props never enter its image (9.5); the split playbook's first step (tables and models out to TABLES and MODELS) is scheduled with N7 |
| VID is over 75% already | its split is made before N6 touches it |
| the 16-bit transform cannot draw a large station on Hercules | the large-object flag (6.5); without it the Hercules ceiling is 1.13 and the phase still ships |
| a ten-second jump is dull | Q1; the time is two constants, and an interception is what a long jump is for |
| the system's compressed scale reads as small | sizes and times are data; Q8 |
| the leave-and-return door is slow on a floppy | it is only ever a miss's path, and Phase 2 has no misses |

---

## 13. What Phase 2 reserves for later phases

| later need | reserved now |
|---|---|
| the galaxy and its lanes (Phase 3) | a GATE is a POI kind with an interaction row; `SYSTEMS.RRD` and the 512-byte record are what the generator writes; the door's read is where a new system arrives |
| a seeded galaxy | the record is generation-ready: parent links, zones as shapes round POIs, tables by weight; the seed is in the head |
| RUN saves | the NAV block is the run's "where"; it sits in STATE in one run of bytes with the simulation block |
| station interiors, trade, outfitting (Phase 4) | the interaction table's `screen` and `handler`; DOCK is a mode row whose M1 occupant becomes `STN` |
| landing (Phase 5 or 8) | the same table; a planet's arrival point is where a surface module would take over the W slots |
| missions (Phase 5) | a POI's flags byte; zones with encounter tables are what a mission edits; the recording's event record |
| factions | a POI's and an encounter row's faction byte; nothing reads them yet but the dock screen |
| more than one interceptor | a table row is one ship; the object slots are still a list with an arbiter |
| safe and dangerous systems | danger is per zone and per system; the map already draws it |
| travel and station music | SND's sequencer; a JUMP and a DOCK song are data |
| scanning, salvage | interaction rows 4 and 5, with handlers that are stubs |
| labels in the view | the marker record has a spare byte for a tag once the small font exists |

---

## 14. Previously planned for this phase

What the overall plan and the combat plan had already assigned to Phase 2,
or reserved for it, that the owner's brief (section 15) does not mention.
Each is in this plan unless it says otherwise.

1. **Kernel item K5** (overall plan 11): a floppy-only machine with the
   program disk out when a module is wanted - the spine's own "insert the
   Regulus disk" and retry. In Wave N7. With the cache it can only happen
   at a door.
2. **A second mode slot and a data-pack cache for the current system**
   (overall plan 4.3). The slot is M2 (9.1). The data cache is the
   system's record in STATE and the props in MODELS (9.5, 9.6); a cache
   row of its own waits for the galaxy.
3. **Open space as an area** (overall plan 8: "open space between points
   is simply the area with no local object"). It is what an abort and an
   interception leave you in.
4. **The arbiter with hysteresis, and suppressed bodies as glare** (overall
   plan 8). Kept for the local object (4.6); among sphere bodies the nudge
   makes it unnecessary.
5. **Stations as backdrops** (the phase table's wording). This plan makes
   them local objects instead, because the brief wants them approached;
   in a fight they are still drawn small.
6. **A background ship as a backdrop kind** (combat plan 4.11's table: a
   lattice mesh at the mid level). Not built in Phase 1 and **not in this
   plan**: it is a prop with a model id once 9.5 exists, and needs a
   reason to be somewhere. Say if it is wanted now.
7. **Module loads placed at natural pauses: the jump, docking, opening
   the map** (overall plan 13). With everything cached there are no loads
   to place; the rule is kept in 9.4 for when there are.
8. **A true-perspective path for a large station close up** (overall plan
   15, combat plan 14). Still reserved; 6.5 says what weak perspective
   looks like at the dock.
9. **`RRM_NAV` in slot M1** (`rrabi.inc`'s comment). This plan moves it to
   M2 and says why (9.1).
10. **The REC module in slot X2, always loaded** (overall plan 4.3; combat
    plan 8). It was never built: the ring is FLT's and the file is SHL's
    (SPEC 15.4). Phase 2 does not need it, because SHL stays loaded in
    every mode that ticks. If a later mode ticks without SHL, REC is the
    answer. Not in this plan's waves.
11. **VID's split** (SPEC 11.3.1, due since the interlace). Not this
    phase's work, but N6 cannot touch VID before it.
12. **Combat plan 13's reservations that this phase consumes**: SCENE's
    marker list and the line primitive (5.1 makes the marker its own
    primitive), discs taking an angular size a frame (the jump), the
    station kind's own bump range (the local object), the object slots as
    a list with an arbiter.
13. **Station and travel music** (combat plan 13). Reserved again (13): no
    track is written in this phase.

---

## 15. The owner's brief for this round, and where each line landed

| the brief | here |
|---|---|
| a system is a map, with points of interest | 3 |
| out of combat, a Subspace Navigation mode; squares round points of interest; aiming selects; a key engages | 5 |
| the subspace flight mode: dust longer and zooming by; stars, planets, nebulae getting larger as you approach | 6.2, 6.3 |
| "if they are getting further away they would always be out of view?" | yes, and proved: 6.3 |
| plan it with respect to combat; arenas can nudge stations and possibly planets so they do not overlap | 4 |
| at a planet or a station you can get closer than in combat: it is the primary item on screen | 3.4, 6.4, 6.5 |
| interacting can come later, but plan for interactions and more props | 6.6, 9.5 |
| interception: dragged out of subspace with an enemy ~10 km away; likelihood tunable per area; later safe and dangerous areas, factions and ship types | 7 |
| anything else previously planned for this phase | 14 |

---

## 16. Open questions for the owner

Real decisions only, each with a recommendation. Every one is a number or
a rule in one table, so a "try it" is cheap after Wave N4.

1. **How long is a jump?** Recommended: 4 s for a hop to 10 s across the
   system, with a decision point every 1.76 s. Shorter (3 to 6 s) makes
   interception rarer per jump at the same danger.
2. **Can you steer in a jump?** Recommended: no; the view is locked and the
   jump is a straight line. You can abort with J, into open space.
3. **Is the map a separate screen?** Recommended: yes, full screen on M,
   the simulation paused, and you can select and engage from it. The
   alternative is a small map in the cockpit's console, which there is no
   room for beside the instruments.
4. **How many points of interest, and how many squares?** Recommended: up
   to 16 a system, 8 to 12 typical; at most 6 squares on screen (the
   selection and the five nearest the nose), all real squares, 9 pixels
   high with the selection's doubled at 13. Eight squares cost 13,000
   cycles a frame more; corner ticks instead of squares save 6,000 (10.3).
5. **Names on screen?** Recommended: the selection's name, kind, range and
   danger on the message line only; nothing written in the 3D view until
   Wave 7's small font exists, then a three-letter tag on the selected
   square alone.
6. **Does a selection stay when you look away?** Recommended: yes
   (latched), and J turns the ship onto it for you. The stricter reading of
   "aiming selects" - you must be pointing at it when you press J - is the
   same code with one cone and no autopilot.
7. **How do you escape a fight?** Recommended: J works once the enemy is
   beyond 2.5 km, with a 3-second spool that any hit restarts. The
   alternative is Phase 1's rule alone: break contact (12 km for 5 s)
   first, which only a much faster ship can do.
8. **How large is "close"?** Recommended start values: a planet 14 degrees
   in radius (two thirds of the view's height) and a station 1.25 times
   the largest a ship is drawn. Larger is over budget today (10.2); the
   pictures are `arrive_planet_*` and `arrive_station_*_dock`. Also: is a
   system 3.2 million km across with oversized bodies acceptable, as fuzzy
   distance is for ships?
9. **Is the planet's phase worth a story?** A planet is always half lit
   today, even with the sun behind you. Recommended: yes, in Wave N3 (one
   byte and a second cut), because Phase 2 is the first time a planet
   fills the view.
10. **Should the background-ship backdrop (section 14, item 6) come
    now?** Recommended: no; it becomes a prop when something needs it.

---

## 17. Scan and communication panels: prototype

*A host-side prototype (2026-12-06): pictures and estimated numbers for a
decision, no module code. `tools/rrscanproto.py` draws the mock-ups over the
cockpit captures, `apps/regulus/art/scantext.txt` is the text. Every cost
below is an ESTIMATE built from REGULUS-SPEC 6.4, 6.5, 8.3 and 13.3's measured
unit costs and from rrrender's span and polygon counts; nothing was run on
MartyPC.*

The 20-cell message line (5.4) names a selection. A scan (name, kind,
faction, range, danger, services, a description), a long hail and, later,
mission text need more room. The prototype compares three places to put it.

| | the panel takes | while it is open |
|---|---|---|
| **A, console** | the LOWER CONSOLE: speed, energy, scanner, target block | the 3D view keeps running; the message line, the side posts and the portraits stay live |
| **B, viewfinder** | the 3D VIEW | no scene is drawn. A sub-window holds a **rotating model** (R3D with a geometry record of its own, 8.1) or a **large portrait**, beside the text; the console below stays |
| **C, hybrid** | B out of combat; in combat a **compact console form** that takes the console's left and right blocks and keeps the **scanner** | as A and B |

The four screens on each candidate are a scan of HIGHDOCK, a scan of the
gunship, KRAG's hail (a long comm) and a scan of ASH (in B a phase-lit disc).
Each screen is drawn on the three adapters in the cockpit's 8x8 glyphs and in
a prototype SMALL font. That font belongs to this tool only; Wave 7's
real small font is another agent's work. On 320x200 the prototype uses
4x5 capitals in a 5x7 cell; on Hercules, 5x7 capitals in a 6x9 cell.

**A Hercules 8x8 glyph is already small.** A Hercules pixel is 1.55 times
as tall as it is wide, so the 8x8 glyph covers 8/720 x 8/464 of the
screen. That is smaller than the 320x200 small font (5/320 x 7/267). On
Hercules the 8x8 glyph does the small font's job, and the 5x7 font is only
for dense tables.

### 17.1 Capacity: characters a line x lines, per box

| candidate | Hercules 8x8 | Hercules 5x7 | CGA / VGA 8x8 | CGA / VGA small |
|---|---|---|---|---|
| A console | 34x6 + 52x6 = **516** | 44x7 + 72x7 = 812 | 39x3 = **117** | 62x4 = **248** |
| B scan (fields + description) | 31x12 + 54x6 = **696** | 42x13 + 72x7 = 1,050 | 18x8 + 31x4 = **268** | 29x10 + 49x5 = **535** |
| B comm (name plate + text) | 13x2 + 41x19 = **805** | 17x2 + 55x21 = 1,189 | 7x2 + 24x12 = 302 | 11x2 + 38x16 = **630** |
| C compact (in combat) | 34x7 + 34x7 = **476** | - | 13x4 + 13x4 = 104 | 20x5 + 21x5 = **205** |

Each A and B panel also has a title bar: the name, and `S:CLOSE` or a page
number. A scan entry is 140-230 characters and a long comm is 135-200, with
spaces. On CGA and VGA, **A in 8x8 needs two pages for every scan**: it
overflows by 60-139 characters. A in the small font fits the gunship, comm
and planet, and overflows HIGHDOCK by 23. B in 8x8 overflows both
3D-object scans by 88-97 characters. B in the small font, and everything on
Hercules, fits every screen on one page. The compact in-combat form shows
only the facts that matter in a fight: class, pilot, hull, shield, threat
and weapons. The description waits for B.

### 17.2 Cost (estimates, thousands of cycles)

| | Hercules | CGA | VGA |
|---|---|---|---|
| **A open** (drawn once, every page) | 320-390 (8x8) | 100-120 | 380-400 (8x8), 180-215 (small) |
| A per frame | 0; a mouth or eye overlay copy 1.5 a page at 2-4 Hz | same | same |
| **A close** (console art put back, every instrument redrawn) | 222 | 98 | 214 |
| **B open** | 340-480 | 150-205 | 290-325 (small), 515-655 (8x8) |
| **B frame**, rotating object (spine, sound, idle HUD and R3D in the sub-window) | station 238, gunship 242 (worst 255) | 203 / 211 (worst 219) | 173 / 181 (worst 188) |
| the same as frames a second, the simulation paused | 20 | 23 | 27 |
| B frame, comm (portrait overlays) or planet (static) | 16-18 | 16-18 | 16-18 |
| **B close** (the view cleared on every page; R3D's histories reset) | 226 | 79 | 84 |
| C compact open / close | 260-280 / 190 | 70-90 / 87 | 130-165 / 169 |

How the estimates are built:

- **Text.** An 8x8 cell costs about 1,030 cycles on CGA (13.3: the message
  field). Mode 0Dh is drawn a plane at a time, at about 2,000 a cell; a
  Hercules cell is about 650. Blank cells are fills. The small font ORs each
  glyph into a RAM line buffer (about 300 cycles), and each line is then
  copied to the card at 13 cycles a byte, or about 30 a byte on mode 0Dh.
- **Pages.** Mode 0Dh and a lone Hercules flip pages (8.3, 8.4). Anything
  static is drawn on BOTH pages, so their open and close costs are double
  CGA's.
- **The rotating object.** It costs 18,800 to set up, about 20,000 for the
  transform, 5,000 a polygon, 450-476 a drawn row and 20-41 a middle byte
  (8.3 D6). The erase and CGA's copy of the box come on top. The rows and
  polygons were counted by rrrender over 16 poses of a turn. The object is
  drawn at the size ceiling with a focal zoom that fills about 90% of the
  sub-window: 96x72 on CGA and VGA, 176x120 on Hercules. An object frame
  costs **less than a normal flight frame** (6.5's bad scene is 316-468k),
  so the size limit is the layout, not the budget. A pose change every frame
  turns the model once in 16 frames, under a second. A turn in 4-8 seconds
  looks better and costs the same.
- **The phase-lit planet.** It is two spans a row: lit, then night, with the
  terminator offset w cos(phase) a row. That costs about 87k on CGA and VGA
  and 122k on Hercules, once at the open. Sweeping the terminator (the GIF)
  redraws the disc each frame, and that is affordable too. This is the
  second cut of question 9, done per row.
- **Close.** A's close is VID's mode-set path for the console rows. DBG
  already works this way (SPEC 16): while it is up, VID's HUD draws nothing
  and leaves the console to its owner. B's close clears the whole view on
  every page and resets R3D's per-page histories, because the panel's pixels
  are in no dirty list. The next frame then draws the scene whole.
- **Text storage.** A key byte per field, zero-terminated values and a
  zero-terminated paragraph: 140-230 bytes an entry. 16 POI descriptions, 8
  ship classes and 30 long comms make **about 9.1 KB raw on the disk**
  before PKGZ. A system's POI text (about 3 KB) rides with its system record,
  in the slot of the module that owns the panel, never in VID. Only the open
  entry is needed, and it is drawn from where it lies.
- **A teletype** costs nothing to speak of: 3 characters a frame is about 3k
  cycles on CGA and 6k a page on VGA. At 15 fps that is 45 characters a
  second, so a 200-character hail plays out in 4-5 s while the mouth
  alternates TALKA and TALKB. It suits COMMS: it reads as a voice and paces
  the portrait. A SCAN should appear at once (it is a readout), or at most a
  line at a time as a "sweep". On flipping adapters each character goes on
  both pages, on consecutive frames.

### 17.3 Recommendation: C

- **Out of combat, B.** The view is the only place with room for one-page
  scans on CGA and VGA, for a large portrait, and for the model turning
  beside its data. No scene is drawn, and the object frame costs less than a
  flight frame (17.2). **While B is open the simulation is PAUSED**, as for
  the map (question 3) and the dock screen (6.6), where no tick runs. Nothing
  can intercept you while you read, a recording has no ticks to record, and
  the side posts and console show their last values frozen. The model and
  the portrait animate on the frame clock.
- **In combat, never B.** A scan or a comm cannot blind the player. "In
  combat" is the test that refuses the NAV overlay (5.6): an enemy in
  contact. In combat, S scans the target into the **compact form**. That
  form takes the console's left and right blocks and keeps the scanner, the
  message line, the side posts' shield and hull bars and the portraits. It
  closes on its own at the next threat event: a hit, a lock, a missile
  warning, or after 8 s. The plain A form, which hides the scanner, has no
  use left once C exists.
- **An unsolicited hail never takes the screen.** It arrives as the 20-cell
  line `HAIL: KRAG  C:ANSWER`, with the TGT portrait talking. **C** opens it
  in B out of combat, or in the compact form in combat. The pirate's
  pre-fight demand (7.3: dropped out about 10 km off) is out of contact, so
  it opens in B; the fight starts when you close it.
- **Keys.** These are mode-module keys like M, not input-word bits, because
  the panel changes no simulation state:
  - **S** scans the selection (5.3), or the target when there is one.
  - **C** answers the last hail.
  - S, C or Esc closes the panel. Esc closes the panel first and only then
    leaves flight, as with a dialog.
  - Down, Up, PgDn and PgUp page the text in B. The simulation is paused, so
    the arrows are free.
- **The message line stays the selection's one-liner.** Wave N's
  `HIGHDOCK  STATION 12K !` line from 5.4 is unchanged; the panel is its long
  form. In B the line shows `S:CLOSE  PGDN:MORE`.
- **One text source.** Each entry is stored once, unwrapped: fields by key
  plus one paragraph (`scantext.txt`). The drawer wraps it to the box it is
  given: B's field column and description, or the compact form's two blocks,
  in either font. The compact form chooses only which fields to show and
  uses three-letter labels on 320x200.
- **Fonts.** On CGA and VGA, use the small font in every panel; 8x8 only
  for titles. On Hercules, use 8x8 everywhere: it is physically the smaller
  font.

### 17.4 What B and C need beyond the prototype

- **R3D:** draw into a second geometry record (the sub-window) with its own
  focal lengths and its own page history. The sub-window uses the same cores
  and needs no new primitive. The planet needs the two-span phase disc
  (question 9).
- **A panel owner** to draw the panel and own the console while it is up:
  NAV in M2, or a small mode-module screen like DBG. VID needs a "console
  owned" flag (DBG's `RRDF_DBG` rule) and a verb that redraws the console
  rows and their instrument caches at the close. That verb costs VID bytes,
  and VID is near full (9.2).
- **Art: large portraits.** Real large portraits need purpose-drawn art at
  **48x56 (CGA and VGA) and 96x88 (Hercules)**, with eyes and mouth overlays
  at that size. The mock-ups double the 24x28 and 48x44 faces, which looks
  blocky. Per pilot that is about 0.7 KB (CGA), 1.6 KB (mode 0Dh) and 1.1 KB
  (Hercules) for the base, plus about 50% for overlays. Draw them only for
  characters who talk at length: station officers, mission givers and named
  pirates.
- **Text:** the real small font (Wave 7), `scantext.txt` grown to the whole
  system, and the hail and comm text for missions later.

### 17.5 Regenerate

```
python3 tools/rrscanproto.py --selfcheck
python3 tools/rrscanproto.py --report
python3 tools/rrscanproto.py --out DIR [--shot vga=PNG --shot cga=PNG --shot herc=PNG]
```

`--out` needs PIL and the cockpit captures (by default the Wave 7 portrait
mock-ups, `mock-*-1x.png`). It writes:

- per adapter, each variant at 1x and zoomed;
- `sheet-<adapter>.png`: rows are the four screens, columns A 8x8, A small,
  B 8x8, B small and C;
- `anim-<adapter>-B-{station,ship,planet}.gif` and
  `anim-<adapter>-{A,B}-comm.gif` (the teletype with the talking portrait);
- `strip-<adapter>-*.png`: four poses a quarter-turn apart.

The pictures from this round are in
`/tmp/claude-0/s/957589517167/scratchpad/scanproto/`.

---

## 18. Decided by the owner (2026-12-06)

Section 16's ten questions, answered, and what else the owner said in the
same round. Every answer is a named constant of `tools/rrnav.py` (`python3
tools/rrnav.py tunables`) or a table, so a later change of mind is a
constant; REGULUS-SPEC 17.16 maps each decision to its constant.

### 18.1 The ten questions

| | question | decided |
|---|---|---|
| 1 | how long is a jump | **4 to 10 s by distance: yes** |
| 2 | can you steer | **no - "point to point, not live fly"; J aborts** |
| 3 | is the map a separate screen | a BONUS, wanted if the real one comes out like the prototype: **keep it, after the overlay, the jump and interception** |
| 4 | how many squares | **six at a time is fine as long as moving the view reaches all of them**: the six are the selection and the POIs nearest the crosshair, and `rrnav.py reach` proves every POI gets a square and can be selected at every arrival (SPEC 17.6). **The POI the crosshair is over shows its info in the text area.** New: **a key that overlays SCAN INFO** about the selected thing (S), and the panels of section 17 |
| 5 | names on screen | as recommended: the message line; a tag on the selected square once a small font draws in the view |
| 6 | does a selection stay | as recommended: latched, and J turns the ship onto it |
| 7 | how do you escape | as recommended: beyond 2.5 km, a 3 s spool a hit restarts. **Keep the numbers tunable**: ships and AI will be tuned so that escape is possible in some situations |
| 8 | how large is "close", and the compressed scale | **do what works for a first pass**; the owner judges by seeing it |
| 9 | planet phases | **yes, wanted** (`RRSB_PHASE`, SPEC 17.9) |
| 10 | the background-ship backdrop | not now: **more backdrop kinds will come - plan the format, add none** (SPEC 17.9) |

### 18.2 Said in the same round

- **The disk.** Loading system data can fail, so the "insert the Regulus
  disk" retry (K5, section 14 item 1) is in THIS round, not Wave N7's. Built
  in N1 at the door (SPEC 6.1): a toast, the window, and Enter tries again
  - into the same flight when the door was a return door.
- **Open space** is an area anywhere, the bodies placed as they are from
  the intercept point. No POI is hard-coded: open space and POI space
  differ only in coordinates (SPEC 17.1).
- **Stations** are nearby objects when the player has travelled to one, and
  not while a fight has drifted outside its near draw range. Larger trading
  ships (functionally stations) and small asteroids (functionally planets)
  come later, so there are two CLASSES of prop, station-like and
  planet-like, not two special cases (`rrnav.KIND_CLASS`, SPEC 17.1).
- **Memory**: "use memory smartly, but claim it as needed". The machine to
  assume is 640KB, kern_big, with SOUND.DRV (no Sound Blaster buffers), the
  hard-disk driver, ETHER.DRV (no active buffers) and the joystick loaded,
  and some read-ahead that must not be entirely dropped. MEASURED: 504KB
  free with the kernel's caches shed, 472.5KB with its 31.5KB read-ahead
  kept; the game's ceiling is 440KB and its launch claim 298KB plus the
  spine (SPEC 2). The 448KB of 9.4 and of the earlier plans is replaced by
  that figure. *Since (2026-12-07): the ceiling is 454KB and the claim
  243KB plus a 10KB spine, every slot derived by the build (SPEC 2, 7.4;
  REGULUS-PLAN *Where we are*).*
- **Scans and communications: BOTH forms, chosen per situation, one text
  source** (section 17's prototype; the contract is SPEC 17.12):
  - the CONSOLE form (compact, in the lower console; the scanner, the
    message line, the bars and the portraits stay live) when the overlay is
    on and the crosshair is over a POI, and for a scan DURING COMBAT;
  - the VIEWFINDER form (takes the main view, the scene not drawn; a
    turning model, a phase-lit planet, a large portrait; the simulation
    paused) for a DEEP scan out of combat, hailing a station, and a hail
    the player ACCEPTS - which can lead to a choice (a pirate offering to
    be paid to go away), so the panel has a small choice mechanism, planned
    as data: options with outcomes, not built now;
  - which form a situation uses is a TABLE (situation -> form);
  - large portraits are DOUBLED from the small faces for now, with the
    asset format and draw path such that a purpose-drawn one replaces a
    doubled one per pilot with no engine change;
  - Hercules uses its 8x8 glyphs everywhere; CGA and VGA the small font in
    panels.

### 18.3 Where the SPEC now differs from this plan

| this plan | REGULUS-SPEC |
|---|---|
| 2, 8.3: `RR_SIMVER` 7 for Phase 2 | 8: combat's Wave 7 took 7 (SPEC 17.7) |
| 5.5: bit 11 "left for Wave 7's flare" | it is the flare; N, J, Enter are 12, 13, 14; **S** scans and **C** answers a hail, typed keys (SPEC 17.5) |
| 8.3: "`hold = 0` is impossible today and becomes an event" | hold 0 is format 1's CHECKPOINT; an event is a hold-0 record that is not the checkpoint at its place (SPEC 17.14) |
| 9.3: the row tables | `V.HUD` before `V.PRESENT`, as a fight's; a tenth row, `PANEL` (SPEC 15.1) |
| 9.4: a second cache row of 24KB, a claim of 290KB of 448KB | 32KB, 298KB of a measured 440KB: 24KB left 13KB to spare after NAV, under what the video split and the portraits need (SPEC 2, 7.4). *Superseded since: `RR_ABI` 34 derives the rows and holds only the KEEP modules in them (38 + 1KB at `RR_ABI` 36), the claim 243KB of 454KB* |
| 9.4 step 2: on kern_big a miss reads inside the bracket | ONE path on every kernel, the return door (SPEC 7.4: why) |
| 9.4: "steps 1 to 3 are built in the phase that first needs them" | built in N1 and run, on kern_big and kern_mega, with a test build that forces them |
| 5.1: the marker list "in SCENE" | at `RRSNX`, behind `RRSF_NAVX`; a marker is 8 bytes with an ink and a tag (SPEC 17.9) |
| 11: K5 in Wave N7 | in N1 |

### 18.4 Decided by the owner (2026-12-06, later): no authored second system

"Navigation will not make a second system directly, but rather, we'll
implement the random system generation work before we move to galaxy. This
will cover all future systems, without needing to store them one by one. We
can use what is currently available for the initial system generation work,
and then add more rules about system generation once we get to
story/mission/game progression."

So: Wave N7's second system is dropped. In its place a SYSTEM GENERATOR
produces the same record NAV reads (section 3.3, SPEC 17.2), from a seed,
using only what exists today (the POI kinds, zones, encounter tables, models
and panel text forms already built), held to the proofs KESTREL passes. It
is built BEFORE the galaxy (Phase 3's lane map and run loop), and its rules
grow later with story, missions and progression. KESTREL stays as the
authored sample and the reference for the proofs. The plan for it is
[REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md), whose first waves are
the generator. *Built since: stage 1, G0-G3, REGULUS-SPEC 18.1-18.16.*
