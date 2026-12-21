# How Regulus Run was built

Regulus Run - a 3D space combat roguelite for the IBM PC: an 8088 at
4.77 MHz, on Hercules, CGA, and VGA or EGA in sixteen colours.

This is the development diary REGULUS-PLAN.md section 14 names, written for
later reuse on the website (CLAUDE.md, *Building an app or game in waves*,
item 6). It records what the owner asked for and decided, what was built,
what was found on the way, and what was measured, with the source of every
figure. It is not the contract - [REGULUS-SPEC.md](REGULUS-SPEC.md) is - and
not the plan; those are [REGULUS-PLAN.md](plans/REGULUS-PLAN.md),
[REGULUS-COMBAT-PLAN.md](plans/completed/REGULUS-COMBAT-PLAN.md) and
[REGULUS-NAV-PLAN.md](plans/completed/REGULUS-NAV-PLAN.md).

**How to read the numbers.** Every figure is marked **measured** (on
MartyPC's cycle counter, an emulated 4.77 MHz 8088, unless it says
otherwise), **predicted** (arithmetic or a host model, not run on a guest)
or **a budget** (a limit chosen and gated), with the section it comes from.
"REGULUS-SPEC 6.5" means that section of the contract; "plan 10.1" means
REGULUS-PLAN.md, "combat plan" and "nav plan" the other two. Commits are
named by their short hash on branch `claude/space-combat-sim-plan-ghcnlx`.
Nothing here was measured on a real 5150: every cycle count is MartyPC's,
and a run on the owner's machine is still to be asked for (combat plan 12).

**This diary was started after the fact.** The plan meant it to be kept as
the work happened, with the budget table written in at each wave (plan
4.6); it was not, and the first version is reconstructed from the plans,
the spec's measured sections and the commit history. Where the record is
silent, this says so rather than filling the gap.

---

## At a glance

All of it so far happened in about seventeen hours of commits, from
2026-12-05 12:15 UTC (the first plan, 40e018eba) to 2026-12-06 05:02 UTC
(the owner's newest decision, 165df63fe), with many agents working in
parallel worktrees and merging into one branch.

| when (UTC) | what | key commits |
|---|---|---|
| 12-05 12:15 - 12:45 | the overall plan and the combat plan; the owner's answers folded in; the working pattern | 40e018eba, aabc50a97, 523cf57e6 |
| 12-05 13:20 - 14:52 | the walking skeleton; the reference tools and four models; the simulator; the renderer byte-exact; FLT bit-exact; "the merged build flies" | c6ba47cdc, 22dc0d1f5, cec48bef0, d99589ff6, 4c1bbf68b, 391c417d2 |
| 12-05 afternoon | the cockpit (VID), sound (SND), the shell (SHL) and the black box, the debugger (DBG), the tick at half cost | cd862ada6, 9ed673db7, deb7b8b84, 9f8b695e6, 1adadea20 |
| 12-05 evening | the first test rows; sixteen colours on VGA and EGA; the renderer split per format; kern_mega; the size curve's third tuning; backdrops and the bad-scene benchmark | 2fb4c70b0, c497989d1, 04eaae3b9, 13c5dbe06, 4b377f7af, adf81731f |
| 12-05 late | smooth turns; unrolled beams; the owner declines the gunship economy; the options; Wave 7 asked for; page flips without a wait; the Phase 2 plan | a85032b99, 754ddbc03, 7b7fbfb85, 2ab6f1c37, 2ba2f8870, 294784941, d3a65390c |
| 12-06 00:00 - 02:00 | Wave 7 (missiles, flares, flash, marks, portraits, comms); Phase 2 Waves N0 and N1; the merge at `RR_ABI` 11; the system music; N2 | a22b38f81, bb51618c5, c46994239, e25e5a21f, 0959e8b10, 818d14627 |
| 12-06 02:00 - 04:35 | N3 (the renderer's navigation primitives); the worst tick; N4 with N5 (NAV, the real module); the speed stops at zero; N6 (panels, map, dock); explosions and debris; ten new test rows; the three-way merge | 17ebfd826, 267343cfc, a270030d5, 1c85edd7f, da1557e2a, 2bd3bfc0a, 8236f9104, 01507a45d |
| 12-06 05:02 | the owner: no authored second system; system generation comes before the galaxy | 165df63fe |

---

## 2026-12-05 - The brief, and what the owner decided first

The game is a roguelite for the IBM 5150: fly one ship from a starting
system toward Regulus through a galaxy of systems joined by lanes; fight,
trade, take missions, outfit the ship; die; carry what the run earned into
the next one (plan 1). It is built in layers, outermost first - meta,
galaxy, system, area, encounter, station - and the innermost one, combat
with one ship in front of one backdrop, was planned to be built first.

Five pillars were set down before any code (plan 1.1): about 15 frames a
second on a 4.77 MHz 8088 on Hercules and CGA; never out of room; a
deterministic simulation; debuggable by an agent; and no single large
coordinate system. The first pillar was set against the closest game
already in the tree, Clear Skies, which measures 3.5 to 8.0 frames a
second on Hercules in flight (SPEC.md 88, measured); the plan's answer was
to draw far less, not to draw faster - at most two major objects, no
ground or sky, no near-plane clipping, a partial-screen view.

The two plans went up as proposals at 12:15 (40e018eba). Eighteen minutes
later the owner's answers were folded in (aabc50a97). Plan 16 records
them:

| question | the owner's answer (2026-12-05) |
|---|---|
| Roll | wanted, if it does not tank performance |
| Colour in Tier A | 16 colours if performance allows, and **planned at 16 from the start** either way |
| Memory | assume 640KB with about 480KB for the game; arenas or claims as suits |
| Disk | its own disk, permanently |
| Recordings for the player | early, so a broken fight can be recorded and sent |
| Backdrops | several per area, at most four, never two on screen |
| Sound | AdLib as well as the speaker; music if the budget allows |
| Kernel | ours to change when the game needs it |

The colour answer carried a rule worth keeping: colour added later ends up
as four colours and a few add-ons (plan 3). So every model face carries a
*material*, never a colour; art is authored against one 16-role palette,
Regulus-16; and CGA and Hercules are *reductions* of the sixteen-colour
game, derived by `tools/rrtables.py`, not the game with colour added.

Twelve minutes after that came the owner's working pattern for the time
before the merge (523cf57e6, plan 10.1):

- **Nothing is shipped until the game merges**, so no old format, test or
  content is maintained: a superseded recording format, model format or
  module ABI is deleted, not versioned.
- Working agents verify on the host, with the reference tools and by one
  boot to look; they do not write a long-running row for every fix.
- **Tests are written by a separate agent that trails the work by a step
  or two**, so it tests what has settled rather than a prototype.
- The fast budget gate is the exception and runs from the first build.
- The full pass (the soak union, `test-full`, the measurements) happens
  once, before the merge.
- Fable agents take the short, critical pieces (contracts, the spine,
  kernel changes); Opus agents take the rest, in parallel where files do not
  overlap.

The same commit added the **definition floor**: a locked target is never
drawn smaller than the size at which its silhouette, facing and shading
still read - set by readability, tuned first on a playable build, because
Wire Arena's figures lose definition halfway across a small arena (combat
plan 5.2).

## 2026-12-05 - The architecture, and why

### A spine, modules in slots, and budgets the build enforces

Clear Skies reached 61,100 of its 61,440 bytes with 340 free and its
diagnostic builds stopped fitting (plan 2, quoting SPEC.md 88). Regulus Run
was therefore designed as many segments from the first commit (plan 4):

- **The SPINE** is segment 0 of `REGULUS.O88`: the identity, the one
  fullscreen bracket the whole game runs inside, the frame loop, the module
  manager, the services and the debug block. It is the only code that
  calls the kernel. Budget: **12KB**, an `%error` in the source and a gate
  in the build. "If a routine knows what a ship is, it is in the wrong
  segment."
- **A MODULE** is a separately assembled part with a standard header and a
  verb table, loaded into a fixed **slot**: V (video), W1 (simulation), W2
  (renderer), M1 and later M2 (mode modules), S (sound), X1 (debugger), X2.
  Modules never call the kernel and never call each other; they meet only
  in shared data segments (STATE, SCENE, COMPOSE, TABLES, MODELS). Any
  module can therefore be absent or replaced.
- **Memory is granted once, at launch**, as the parts standard's eager
  carve, so a refusal is instant and before any disk read, never in the
  middle of a fight, and the game's whole memory need is one number a test
  can assert. This needed one SDK addition, `apps/os88pinto.inc`'s
  `op_into` (a lazy part read into a segment the caller names), built in
  the walking skeleton (c6ba47cdc).
- **Budget gates**: `tools/rrbudget.py` runs on every `make regulus` and
  fails the build when a module passes 90% of its slot (it warns from 75%),
  the spine passes 12KB, an ABI byte disagrees, or a module's listing shows
  a direct far call (REGULUS-SPEC 2). A module past 75% is split by a
  playbook fixed in advance (plan 4.7): data out, cold code out, split by
  frequency, then by subject.
- **No writes through CS, from the first commit** - free then, and what
  kern_mega needs (plan 4.4).

The rule for crossing a boundary is priced, not hoped: a far call is
about 280 cycles (derived in Wire Arena's parts plan), so the budget is 16
crossings a frame and none inside a loop (plan 4.5). The debug block counts
them; Wave N1 measured 10 a frame at three ticks a frame in `SYSTEM`
(REGULUS-SPEC 17.17, measured).

### A deterministic simulation with host reference tools

The simulation is a pure function of the start state and one input word a
tick (plan 6.1). It never reads the frame counter, the wall clock or
anything the renderer produced, and works in normalised view units, so a
recording made on Hercules plays identically on CGA. The tick runs at
36.41 Hz, exactly twice the system tick (plan 5).

Two host programs are the specification, and the assembly is held to them:
`tools/rrsim.py` is the reference tick (FLT must match it checksum for
checksum) and `tools/rrrender.py` the reference rasteriser (R3D's output is
compared byte for byte). Phase 2 added `tools/rrnav.py` for navigation. The
precedents named were WEAVE's `weavesim.py` and isoTron's simulator (plan
6.4). In practice this is what let agents work in parallel: a rule is
developed on the host in milliseconds and a guest row only proves the two
agree.

### Recordings, and a black box that is always on

A `.RRC` recording is a head, the simulation's start state, and a stream of
(hold ticks, input word) records with a CRC-16 checkpoint every 256 ticks,
so a divergence is reported at the first window where it happens (plan
6.2). Because the owner asked for recordings *early, so a broken fight can
be recorded and sent*, every flight is recorded from its start and one key
(F9) saves it beside the game. When something breaks on the owner's
machine, the file is the bug report. The plan's separate `REC` module in
slot X2 was never built: the ring is FLT's and the file SHL's (nav plan 14
item 10, REGULUS-SPEC 15.4).

### One renderer source, a build per format

The renderer exploits what a general 3D engine cannot assume: at most two
objects, never partly behind the eye, small against their range, and
models that are ours to shape (combat plan 4). Everything arrives in view
space (the universe moves round the player, so there is no camera
transform); one scale per object (weak perspective, no divide per vertex);
vertices on a small integer lattice, so a vertex is table reads and adds;
convex hulls with draw orders chosen by plane tests, so no sort and no
depth buffer; and a bump range that means no polygon is ever clipped
against a near plane.

It was planned as one module with three raster cores (1bpp, 2bpp, planar).
It was split at 88.5% of its 32KB slot (28,992 bytes; REGULUS-SPEC 11.5)
into one source assembled once per format, and later once more for a
target: **R3D** (1bpp into COMPOSE, a Hercules beside a colour card),
**R3DC** (2bpp, CGA), **R3DP** (planar, mode 0Dh on a VGA or an EGA) and
**R3DH** (1bpp straight into a lone Hercules' hidden page). A machine only
ever loads one (04eaae3b9). VID was split the same way into VIDH and VIDC
for Wave 7's cockpit (8c559a03b); VID had reached 75.9% of its slot with
the interlaced backdrops (REGULUS-SPEC 11.3.1), past the 75% line.

## 2026-12-05 - Phases 0 and 1: from a skeleton to a game that flies

The combat plan's waves were not all named in the commits; the record
below follows the commits.

- **The walking skeleton** (c6ba47cdc, 13:20): `rrabi.inc` and the first
  REGULUS-SPEC, the spine with its slot loader, far-call thunk, services,
  bracket and debug block, a minimal video module, `op_into`, `make
  regulus` with its per-module budget table and `make regulusdisk`. The
  commit says it was looked at on CGA, Hercules and VGA under MartyPC and
  not yet run on kern_mega.
- **The reference tools and the first four models** (22dc0d1f5):
  `fighter.rrm`, `gunship.rrm`, `raider.rrm`, `station.rrm`.
- **The reference simulator and three sample recordings** (cec48bef0).
- **R3D, byte-exact against the reference** (d99589ff6), then **FLT,
  bit-exact against `rrsim`** (4c1bbf68b).
- **The size curve with a ceiling** (531923f08), and **"the merged build
  flies"** (391c417d2, 14:52): booted on CGA and Hercules, a keyed flight's
  recorder ring replayed in the reference simulator to the guest's own
  state.
- **The cockpit and its instruments** (cd862ada6), **SND** with effects
  and music on the FM chip and the speaker (9ed673db7), **the shell**
  (9f8b695e6: five modes, the black box's save, the attract demo) and
  **DBG** in slot X1 with its F10 overlay (1adadea20).

**The size curve was tuned three times by looking** (combat plan 5.2). The
first values were a sixth of the view's height at the end of the fight
band and an eighth at the floor. After the first contact sheets the ship
became about a half of the view's height at 150 m, a third at 2.5 km and a
quarter at 12 km. After the owner's first flights - which sat at 200-800 m,
inside 1 km for 96-97% of ticks, where that curve was nearly flat - four
anchors: a half at 150 m, a third at 1 km, a quarter at 2.5 km and an
eighth at 12 km (4b377f7af). The renderer and the simulation read one
curve, so what you see is what you can hit.

**The tick was halved** (deb7b8b84, `RR_SIMVER` 3; REGULUS-SPEC 12.5,
measured, fighter v gunship seed 5, median per tick): no input 9,954 ->
6,521 cycles; all three axes held 18,922 -> 9,767; a bot's fight 13,805 ->
7,533. The rules were changed to buy it - turns as three shears, bolts
moved every other tick, the enemy's work spread over a three-phase cycle -
and each change was checked against `rrsim.py sweep` so that fights kept
their character and a passive player still lost.

## 2026-12-05 - The frame-rate fight, and the bad scene

**The first integrated frame** (REGULUS-SPEC 6.4, measured once, fighter v
gunship seed 7, 1,199 ticks, the host stepping two ticks a frame): 357,315
cycles on CGA and 450,775 on Hercules - **13.1 and 10.3 frames a second**,
against targets of 15 and 12. Raster and present stood between; the dust
alone was 45,000 cycles of either. The prediction had been 203,000 to
249,000 cycles a frame by instruction count, and 10 to 15 frames a second
after Clear Skies' "everything costs about twice" rule (combat plan 2,
predicted). The measurement landed inside the doubled range.

A frame-cost pass (82cc66615, c077b8a9f) and a raster pass after the W2
split took the same fight to 313,662 cycles on CGA (15.1 fps), 389,071 on
Hercules (12.0) and 308,515 on VGA (15.3 mean, 16.4 median) (REGULUS-SPEC
6.4, measured). A gunship face still costs about 6,400 cycles to set up and
a row about 430, most of it the 8088 fetching the row's 80-odd bytes of
code.

**An average was not good enough, so a bad scene was defined** (adf81731f,
REGULUS-SPEC 6.5): a backdrop in the view, the player turning, the gunship
(the costliest model) at its normal fighting range, both mounts firing,
240 host-stepped frames, deterministic, with the guest's orientation and
backdrop checked against `rrsim` every frame. `tools/rrbench.py` is the
harness and `tools/rrexact.py` the byte-for-byte exactness check beside it.
It is a measurement, not a suite row: a run is two to four minutes.

**Levers, each measured in that scene** (REGULUS-SPEC 6.5's table):

| lever | result | status |
|---|---|---|
| discs drawn as polygons through the mesh cores | planet raster -49% on Hercules (64k -> 33k mean), -42% CGA, -46% VGA | adopted |
| four nebula blobs, not six | W1.FRAME -7k, transform -5k on a nebula frame | adopted |
| re-orthonormalise `W` every fourth frame | -1.7k every frame | adopted |
| interlaced backdrops (even rows only) | Hercules planet frame -9.1k mean, -28k worst tenth - about half the prediction | adopted as option F1, default on Hercules only |
| 12 dust particles, not 16 | -8.0k Hercules, -7.8k CGA, -4.6k VGA (no backdrop) | adopted as option F2, 16 by default |
| beam lines walked unrolled | a two-beam frame's lines -40% on Hercules (67k -> 41k) | adopted (754ddbc03) |
| scroll-friendly spans; no backdrop under the ship; a cheaper repeated row; skipping a face a nearer hull covers | each costs more than it saves, by the arithmetic | rejected |
| **the gunship without its two side faces** | meshes -24k on Hercules, -18k CGA, -17k VGA at the mean | **declined by the owner** |

**The rejected model economy is the one to remember.** A throwaway
`gunship.rrm` with the body's two side faces removed was built and
measured: about 24,000 cycles a frame on Hercules, 31 rows and one face. In
half the frames no pixel differed; at worst 209 pixels did - a black slot
where a steel-blue strip had been. **The owner declined it from the
pictures on 2026-12-05: the ship looks odd without them** (7b7fbfb85). It
is kept on record as a last resort if no other lever reaches the target.

**The options cost nothing when off.** The first build of the options read
them in place, about 1.9k cycles a frame on Hercules and CGA and 3.3k on
VGA with every option off (REGULUS-SPEC 6.5, measured instruction by
instruction). REGULUS-SPEC 5.4 then made it a rule: an option is applied
when it changes, by patching code, and a frame with every option off runs
the base's instructions (234a95992). Measured afterwards, options off
differed from the base by the bench's own noise and, instruction by
instruction, by -32 cycles (SHL's key test).

**Smooth turns** (a85032b99, `RR_SIMVER` 6; REGULUS-SPEC 12.5.1). The
owner's report was that holding a turn, the dust "jumps, jumps, pauses,
jumps". Each axis had turned only on its own phase of three, so a held yaw
published 2,2,2,2,0 half steps frame after frame. The new rule pays owed
half steps round-robin among the held axes: measured on CGA, frames with
zero half steps went from 24 of 120 to 0, the spread per tick from 55% to
28%, at about +1.6k cycles a tick while an axis is held.

## 2026-12-05 - Sixteen colours, page flips, and kern_mega

**D6, the planar core, decided Tier A's colour** (c497989d1; REGULUS-SPEC
8.3, measured over 72 pinned poses). A VGA's row costs 476 cycles, a middle
byte 41, a polygon 5,000; the EGA path's row 621 and its middle byte 57;
the CGA core's row in RAM 472 and its middle byte 28. So the planar raster
is within 4% of the CGA one with no copy after it, and **Tier A's colour
is sixteen**: the four-colour fallback was not needed. MartyPC models no
EGA, so the "EGA path" is the bit-mask path run on a VGA. The kernel item
it needed, K3a (`OSAPI_FSX_PAGE` flipping mode 0Dh, and the mode offered on
an EGA), landed as fea3325f8.

**Page flips without a wait** (294784941; REGULUS-SPEC 8.3, 8.4). The
flip's retrace wait had been the whole of the planar present, 37-38k
cycles of a frame. A CRTC latches the start address at the next retrace
whatever the caller does, so the flip now returns at once and the first
write into the page just left asks `RRSV_LATCH`, which waits only when the
latch has not happened yet. A lone Hercules got the same shape: R3DH draws
straight into the hidden page and the present is a flip - no COMPOSE copy,
no dirty list. Measured (6.5, options off): a lone Hercules 395k -> 362k a
frame with no backdrop, VGA 322k -> 291k. On the glass, sampled once per
displayed frame across 30 pinned frame changes: on the lone Hercules before,
28 of 30 changes were seen half-copied; after, 16 were torn by one line
between two complete pictures and 14 changed whole; no sample on either
machine held a pixel of neither picture. A lone Hercules that exited on page
1 had come back to a desktop showing the game's last frame; EXIT now puts
page 0 back.

**kern_mega** (13c5dbe06; REGULUS-SPEC 6.3). A part read inside a
real-mode bracket is refused by the kernel, so the design changed: **no
load inside the bracket reads the disk, on any kernel**. The door fills a
**module cache** of expanded images, and a load is a copy out of it. A
load the cache cannot answer leaves the bracket, reads the part at the
door and comes back - the "return door" - and that is the one path on
every kernel, so the path kern_mega depends on is the path every test of a
miss runs. Two faults only kern_mega showed: segment arithmetic (`RRG_VSEG`
plus a step) closed the package with a `#GP` in a protected-mode bracket,
fixed by asking the spine for the second page's segment (`RRSV_SEGAT`); and
VID's present wrote through CS fourteen times, which kern_mega completes
with a fault per write. Removing those writes costs 582 cycles a frame on
Hercules and 639 on CGA (measured, 0.2% of a frame) - "the price of the
rule on the kernel that never needed it."

What ran there (REGULUS-SPEC 6.3): Bochs (a 386, its VGA) from C: and from
a 1.44MB B:, real-mode and protected-mode brackets, the door, flight, F9's
save replayed by `rrsim.py play`, F10; 86Box's mr286 with CGA, Hercules and
VGA in real-mode brackets, with a Sound Blaster's FM chip written inside
the bracket; `tests/regulusflight.py herc` under 86Box, the block equal to
`rrsim` for 300 ticks. Phase 2's spine was later run on Bochs in a
real-mode bracket only, and the first run of the return door there closed
the package with a `#GP` in NAV's INIT: the door bound the modules with the
real-mode paragraphs a real-mode bracket had left behind. The door now
takes its own segments afresh before every bracket.

**The module cache grew a second row.** At `RR_ABI` 9 one machine's
modules were 54,592 bytes of a single 57,344-byte row (95.2%) with NAV, the
video split and the portraits still to come, so the cache became two rows
with a directory over them, PIN and KEEP classes, and least-recently-loaded
eviction (REGULUS-SPEC 7.4). The gate does what the door does, for every
machine's pair of alternates. Wave N6 grew row 1 again (below).

**Door times, measured on the 5150 twins** (REGULUS-SPEC 7.4): the first
door, Enter to the first frame, 7.98 s on Hercules and 7.02 s on CGA (5.6 to
5.9 s when the cache was introduced: the modules had grown by a third);
every later door 2.32 s and 1.37 s with no disk read; a return door 1.85 s
and 1.57 s, two reads.

## 2026-12-05 to 12-06 - Wave 7: closing the first round of combat

After the first flights, before leaving combat for the traversal layer, the
owner asked for a list (combat plan Wave 7, 2ba2f8870) - "NOT the balance
pass" (the gunship being mostly unusable by the player was already known):

1. A beam that misses is SEEN to miss.
2. A hit FLASHES the enemy, at next to no cost: an ink swap, never a
   second draw.
3. A primary and an ALT weapon on every ship; the first alt is a tracking
   missile.
4. FLARES, which distract a missile.
5. Ammunition on the cockpit in little room: a small font, because
   full-size text is huge on CGA.
6. PORTRAITS of the player and the enemy, animated: a glance, a grimace on
   a hit, a mouth when they speak.
7. TAUNTS and communications on the message line.

All seven are ticked in the plan. The simulation side came first
(a22b38f81, `RR_SIMVER` 7), then the drawing: the flash patches R3D's two
ink sites, a missile and a flare are MARKS (a few pixels) rather than
polygons, the small font and the `M2 F5` / `LOCK` / `MSL!` readout, the
portraits VANCE and KRAG out of a new ART part, and `comms.txt`'s pools of
lines of at most 20 characters (bb51618c5, f5b11c665, 2f91c24cf).

**The portraits were prototyped first, on the host** (3e121e9f5; combat
plan Wave 7 prototypes). The first guess of a 40-48 pixel portrait did not
survive measurement: the 320x200 side posts are 31 pixels wide, so the
portrait is 24x28 there and 48x44 on Hercules. PackBits RLE bought 0-4% on
art this dense, so the assets are stored raw and the disk's own packing is
left to win bytes. A ten-rule style guide for future pilots is in the plan.

**What it cost** (REGULUS-SPEC 6.5, measured, the bad scene with the
portraits on): the mean frame moved by -1k to +1k, inside the bench's
noise. A missile's frame got *cheaper* on the 5150 twins, because the mark
replaced the missile's line; a flashing object is cheaper than a lit one.
The cockpit's `V.HUD` rose 0.9k to 2.1k at the mean in that scene.

**The merged tree** (e25e5a21f, `RR_ABI` 11), stored as the bench's base,
mean / worst tenth, thousands of cycles (REGULUS-SPEC 6.5, measured):

| adapter | no backdrop | planet | target |
|---|---|---|---|
| Hercules (lone) | 364 / 429 | 412 / 537 | 398 |
| CGA | 320 / 382 | 363 / 467 | 318 |
| VGA | 292 / 345 | 329 / 416 | 318 |

So with no backdrop the mean meets the target on Hercules and VGA and is at
it on CGA; a planet in the view is over on all three, and the worst tenth
is over everywhere. The next levers REGULUS-SPEC 6.5 names are the declined
side faces (~20k, the owner's call), the face set-up (~50k of a Hercules
frame) and the beams' pieces as VID copies them.

**Sound** (REGULUS-SPEC 14.6, measured). The plan predicted music "well
under 1%" of the machine. The speaker meets 1% at rest; the FM chip does
not - the combat song alone is 1.63%, a heavy exchange 9.2% - and about
half of that is `SOUND.DRV`'s write delays. The songs were arranged to the
price; a delay sized to the CPU is the change named to fix it. The system
round's music (SYSTEM, JUMP, STATION and five stings) followed in
0959e8b10.

## 2026-12-05 to 12-06 - Phase 2 planned: a place to fly in

The owner's brief for Phase 2 (nav plan 15): a system is a map with points
of interest; out of combat, a Subspace Navigation mode with squares round
points of interest, aiming to select and a key to engage; a jump in which
the dust streaks and bodies grow as you approach; at a planet or a station
you can get closer than combat allows; interception - dragged out of
subspace with an enemy about 10 km away, its likelihood tunable per area.

The plan (d3a65390c) was produced with `tools/rrnav.py`, a host prototype
that does the 8086's integer arithmetic, counts its own multiplies, draws
through `rrrender.py` and prices what it drew with the spec's measured unit
costs. Its predictions are marked as such. Ten questions went to the owner
(nav plan 16) and were answered on 2026-12-06 (nav plan 18.1):

| question | decided |
|---|---|
| how long is a jump | 4 to 10 s by distance |
| can you steer in a jump | no - "point to point, not live fly"; J aborts |
| is the map a separate screen | a bonus, wanted if it comes out like the prototype; after the overlay, the jump and interception |
| how many squares | six at a time is fine as long as moving the view reaches all of them; the POI under the crosshair shows its info; a SCAN key |
| names on screen | on the message line; a tag on the selected square once a small font draws in the view |
| does a selection stay | latched, and J turns the ship onto it |
| how do you escape | beyond 2.5 km, a 3 s spool a hit restarts; keep the numbers tunable |
| how large is "close" | do what works for a first pass; the owner judges by seeing it |
| planet phases | yes, wanted |
| a background-ship backdrop | not now: plan the format, add none |

Said in the same round (nav plan 18.2): the "insert the Regulus disk"
retry belongs in this round; open space is an area anywhere and no POI is
hard-coded; there are two CLASSES of prop, station-like and planet-like,
"rather than two special cases"; scans and communications come in BOTH
forms - a console form in the lower console and a viewfinder form that
takes the main view and pauses the simulation - chosen per situation from
a table, with one text source; and on memory, "use memory smartly, but
claim it as needed".

**The memory ceiling was measured rather than assumed** (REGULUS-SPEC 2,
measured on QEMU because MartyPC has no network card, with the four
drivers the owner named): 503.5KB free with the kernel's purgeable caches
shed, 472.5KB with its read-ahead kept; the ceiling is **440KB** (the
earlier 448KB was a budget), and the launch claim at Wave N6 is 306KB plus
the spine. Not run: the game launched on that QEMU machine itself.

**The panel prototype** (0c5100736; nav plan 17) compared three places to
put scan and comm text, with pictures drawn over the cockpit captures and
costs *estimated* from measured unit costs. It recommended a hybrid; the
owner chose both forms by situation.

## 2026-12-06 - Waves N0 to N5: navigation, the jump and interception

- **N0 and N1** (c46994239): the contracts (REGULUS-SPEC 17) and the
  spine - slot M2, the cache directory and its second row, the mode rows,
  the keys, the return door, a stub NAV. Measured (17.17): a forced miss
  back in `SYSTEM` in 1.57 s (CGA), 1.85 s (Hercules), 1.90 s (VGA); the
  disk-out retry (K5) by a wrong file name in memory, then Enter, straight
  into `SYSTEM` in 1.4 to 1.8 s. **Found on the way**: at `RR_SIMVER` 7 the
  block was 287 bytes, an odd number, and SHL copied it as words, so every
  F9 save failed to replay and the attract demo's start state lost a byte.
  Both copy bytes now.
- **N2, flight without a fight** (818d14627, `RR_SIMVER` 8): the world's
  orientation `W` in the simulation block, the enemy optional, a station as
  a local object you can bump, one spawn path for every enemy, `.RRC`
  format 2. Measured (17.18): a Skirmish pays +1,089 cycles the two ticks
  of a frame for the new tests; no-enemy flight saves 45% of the tick.
  **Found**: the cockpit said TARGET SHIELDS DOWN with no enemy present;
  and a test that poked a position without its range made the arbiter's
  IDIV overflow - a divide fault on an 8086. The cosine is clamped since.
- **N3, what is drawn** (17ebfd826): markers, streak dust, a large object
  growing at the dock, planet phases and a sub-window, in `rrrender.py`
  then R3D's four builds. Measured (17.9.1): **markers cost twice the
  prediction** (about 9,000 cycles of R3D each, six for 46-54k) and
  **streaks two to three times** (72-100k more than dots, against 34-39k
  predicted); the large object came in as predicted. `rrexact.py` found a
  fault older than the wave: a line wholly in one byte drew nothing, and a
  streak is often one.
- **The worst tick** (267343cfc; REGULUS-SPEC 12.5.3). N2 left it at 15,608
  cycles in the model against a 13,000 budget and offered the owner (a) a
  restructure that changes nothing the player sees, estimated at ~14,200,
  or (b) a visible cut. **The owner chose (a): "Optimizing for 14.2k seems
  fine for now."** Doing it found the model had looked at the fighter only:
  the true worst was 16,556 (gunship v gunship), and on the guest 22,857 -
  the model underbills by about a third. The changes that moved no bit took
  the model to 15,984 and the guest's worst to 20,108-20,448. Three of the
  offered levers turned out to cost more than they save and were rejected.
  The honest position is recorded: the accepted ~14.2k was an estimate
  from a model that saw one ship.
- **N4 with N5's interception** (a270030d5): NAV, the real module - the
  overlay, the selection, the jump, arrival, abort, interception and
  escape, SETUP's SYSTEM choice. Equal to the reference three ways
  (17.19): NAV under an emulated 8086 on the host (unicorn) for 48,000
  fuzzed ticks over twelve seeds; the game on MartyPC's CGA and Hercules
  for 374 host-stepped steps through every scenario; and the session's
  recording replayed by `rrnav.py play`. By keys on CGA, Hercules and VGA,
  the game's own odds intercepted the jump on VGA and Hercules.
  **Found by the measurement**: an arrival set the video mode afresh - a
  1.7-million-cycle frame, a third of a second, at every arrival - now
  skipped with `RRMF_CKPT`; and a square round a large disc cost its whole
  box, so a doubled square round a planet copied the planet's area twice a
  frame (`MARK_DISC_MAX` capped it; 6ea2c939f later drew large markers as
  their edges).
- **The speed stops at zero** (1c85edd7f, `RR_SIMVER` 9). The owner: *"the
  speed should always hit '0' on the way by to negative (right now I go
  straight from moving forward to moving backward with a single
  keypress)."* A hold now stops at exactly 0 and a new press goes on
  (REGULUS-SPEC 12.9).

## 2026-12-06 - Wave N6: the panels, the map, the dock

Wave N6 (da1557e2a; REGULUS-SPEC 17.12, 17.12.1, 13.5.1, 17.20) built the
panel in both forms with its text, hails and choices, the full-screen map,
the dock screen, the scanner's dot on the selection, the jump's countdown,
F9's system record, a dark TGT well when there is no target, the speed
bar's REVERSE, and the owner's first-look items.

**The mid-jump sky hop.** Measuring the destination's place on the glass
every tick of a jump (17.20) found that before this wave, at the departure
the destination moved by the nudge (up to 890 pixels, off-screen to the
centre), the disc vanished for the 18 ticks of the drop-out, and **mid-jump
the whole sky hopped 100 to 220 pixels** (MERIDIAN from HIGHDOCK: 128 -> 22
pixels on CGA) - the re-squaring of a left-handed `W`. The fix is a
right-handed re-base, the destination pinned at the drop-out, and no
departure re-base (656b383a3, 78a769d2f). Measured after: 0.0 pixels at
the departure, 0.4-0.8 at the drop-out, and the largest step between two
ticks of a jump 0.9 pixels. For the swap at the jump's ends the owner had
said: "fake it is fine here ... keeping the box, and the background art,
in place - and just actually ending up at the new place" (REGULUS-SPEC
17.4).

**The viewfinder's open cost three to six times the prototype's
estimate.** The prototype estimated 150-480 thousand cycles to open a panel
and 80-230 to close it. Measured (17.20): the viewfinder's open 1.22-1.47
million on CGA, 2.29-2.55 million on Hercules and 2.07-2.35 million on VGA -
the text is built glyph by glyph into a mask and put a row at a time, and
mode 0Dh a plane at a time. That is a pause of 0.25 to 0.5 s at a moment
the simulation stands still anyway. A station turning in it runs at 19.6
frames a second on CGA and VGA and 14.5 on Hercules (the prototype said
21/15/22).

**The POI console dwell.** `rrbench.py nav` found the console form's open -
a million cycles and more - landing in the worst tenth of "overlay on,
turning" (732 to 1,363 thousand) as the nose swept past points of interest.
The console form now waits 27 ticks with the crosshair on a POI
(`NVP_DWELL`) before it opens; with the dwell that phase's worst is 243 /
233 / 220 thousand against the base's 250 / 239 / 261.

**The cache row grew.** NAV with its screens is 18,841 bytes of image and
1,950 of bss, **84.6% of slot M2** - past the 75% line - and no longer fitted
the 32KB second cache row beside a lone Hercules' or a VGA's R3D. Row 1
became 40KB; the launch claim 306KB of the 440KB ceiling; the tightest
machine keeps 17.5KB of cache spare (17.20, from `rrbudget.py`). The
screens are 8.9KB of NAV and are owed a module of their own before Wave N7
adds to it.

**A Skirmish still pays no navigation** (17.19, 17.20, `rrbench.py
offcost` instruction by instruction): NAV runs no instruction in a
Skirmish; the cockpit's new items cost about 150 to 200 cycles of a
300,000-cycle frame.

**Budget table at the end of N6** (REGULUS-SPEC 17.20, 12.10.6, 11.5;
image + bss as a share of the slot):

| module | slot | share | note |
|---|---|---|---|
| spine | 12KB | 71.4% | |
| NAV | M2 24KB | 84.6% | over 75%: the screens are owed a module |
| VIDH | V 16KB | 88.9% | the owner's line for Wave 7 was 89% |
| VP | V 16KB | 79.9% | |
| VIDC | V 16KB | 70.1% | |
| R3DH / R3D / R3DP / R3DC | W2 32KB | 84.5% / 82.1% / 82.0% / 76.8% | after the markers' edges (11.5) |
| FLT | W1 28KB | 56.4% | after the explosions (12.10.6) |
| SND | S 12KB | 61.6% | |
| SHL | M1 24KB | 59.8% | |

## 2026-12-06 - Explosions and the debris field

The owner (REGULUS-SPEC 12.10): *"when a ship is killed, can it have an
explosion animation, and leave a debris field? Eventually the goal will be
to be able to 'salvage' from the field, and for sometimes cargo to be
dropped that can be towed into your ship (if it has room). We can implement
those later along, but I want to mention it so we plan for it in the way we
write the code."*

The decision (2bd3bfc0a, `RR_SIMVER` 10): the FIELD is simulation - a
thing in the world, turned, moved, aged and removed by rules, in every
checkpoint - and the EXPLOSION is cosmetic, every piece a function of the
field's own bytes and the tick, so a recording replays it with nothing
recorded for it. A kill takes exactly two draws (has salvage, has cargo);
what the salvage *is* belongs to Phase 3's run block, so loot tables can
change without the simulation version moving. Salvage and towable cargo
are specified as hooks and not built (12.10.4).

Measured (12.10.6): the explosion costs less than the ship it replaces -
the frame is 25-60k cycles cheaper while it plays - and the field
afterwards about 37k a frame near on CGA, which a proposed renderer pass
(12.10.7, not built) would cut. Projecting every piece separately was built
first and cost W1.FRAME +30k cycles on CGA; bursts and fields became
billboards, one projection each. FLT equalled `rrsim` packet for packet on
all three machines through the explosion and about 380 ticks of field.

## 2026-12-06 - The trailing test agent's rows

The first four rows (2fb4c70b0) were `t_regulus_budget`, `t_regulus_sim`,
`t_regulus_model` and `regulusflight`. The plan had named the three host
rows `fast`; they were registered `soak`, as WRITING-TESTS 2.1 requires for
one package. **So the budget gate's guarantee lives in `make regulus`'s own
`rrbudget.py` run, not in the fast tier** - a difference from plan 4.6.

Ten more (8236f9104): `t_regulus_nav`, `t_regulus_navmod` (NAV under
unicorn), `regulusnav`, `regulusnavkeys`, `regulusframe`,
`reguluscockpit`, `regulussong`, `regulusexact`, `regulusmods` and
`regulusmega` (kern_mega under Bochs), with `regulusflight` extended. The
commit says each was broken on purpose and seen red. That makes fourteen
Regulus rows in `tests/suite.py`, all `soak`.

## 2026-12-06 - Two pages in step, and a planet's phase in the drop-out

Two owner reports from the glass. *"The hud often flickers ... it flickers
back and forth for a while before they get in sync"*: measured by keys in a
Skirmish on a lone Hercules and in mode 0Dh, both VRAM pages read out of
card memory every completed frame. Each page had its own round robin and
drew whatever it found changed, so with the speed, the range or the
scanner moving the pages held different readings for up to 50 frames and
the glass alternated between them every frame (140 of 160 frames on
Hercules, 130 on VGA). The pages now run in step (REGULUS-SPEC 13.3): a
leader pass does the work and redraws at most one instrument; the other
page's next pass replays exactly that instrument from the same copy. After:
no alternation on either adapter, a page difference only in the one frame
between leader and follower, and the HUD a frame **cheaper** (bad scene,
10,545 -> 7,853 cycles on Hercules, 14,737 -> 11,715 on VGA), because the
compare and the round robin run once a pair instead of once a page.

*"After the jump, they briefly flash half phase"*: the packet's phase never
moved (114 through the jump, the drop-out and the area, HIGHDOCK to GORSE),
but the drop-out's packets went without `RRSF_NAVX`, and R3D reads a phase
only under it - seven frames of half disc. A planet's backdrop now always
carries the flag (REGULUS-SPEC 17.9). The planets *are* mostly full: the
arrival is on the sun's side for most routes (rrnav, 39 routes in KESTREL:
28 over phase 90). Not changed, and found on the way: the area's phase uses
the sun's DISPLAYED direction, which the nudge pushes off a near planet's
disc, so five routes (GORSE, REFINERY, LANEGATE and BEACON 7 to ASH, THE
VEIL to CINDER) show a phase near half where the geometry is a crescent
(-44 to -118), and the jump's phase (the true sun) changes to it at the
arrival.

## 2026-12-06 - The debris field, drawn by the renderer

The owner: *"Debris optimization: the field drawn by the renderer from one
small record inside one box, where today it uses general lines. The
target is a near field at 15k cycles or less on CGA, down from 37k, with
more pieces so it reads as a field."* (REGULUS-SPEC 12.10.7.)

What was built (`RR_ABI` 16; `RR_SIMVER` unchanged, the recordings replay
as before): FLT publishes a field as ONE 12-byte `RRSC_FIELD` record - its
centre and radii in pixels, a seed, a count, the tick, two inks - and R3D
makes up to ten pieces from a fixed table of 32 points of the unit disc,
each piece one byte of the dust's kind, so the dust's erase, list and
Hercules page history carry them with no code of their own.

**The box was the wrong shape.** The proposal drew the pieces inside the
field's box and erased and listed the box as one piece. Near, the box is
the whole field - 35 bytes by 116 rows on CGA at 350 m - so erasing it and
copying it to the card each cost tens of thousands of cycles, against a
byte a piece. The pieces became byte records instead.

**The 8088 decided the rest, three times.** The first R3D loop drew each
piece off the dust's own generator and an 8-bit MUL a coordinate: about
1,560 cycles a piece, so 24 pieces cost MORE than the lines they replaced
(53k against 39k). A trace (`rrbench`'s TRACE=frame, cycles per source
line) showed no single culprit - every memory operand is 25-35 cycles on
the 8088 - so the second loop took the generator and the MULs out (a fixed
point table; two 16-entry scale tables built by sums): ~980. The third
PATCHED the field's constants into the loop (centre, view, last point,
inks, masks; the mirror as the sign jumps' opcodes) so a piece reads no
variable, and made the shard's pixels one more XLAT: ~640, plus ~140 for
its erase and list next frame. With ~3.8k of fixed cost in R3D and FLT's
+3.8k, sixteen pieces were 20k and ten are **15.4k on CGA (14.8k
Hercules, 15.0k VGA), from 40.4k** - the target missed by 0.4k, with the
levers listed in 12.10.7 (nine pieces would be 14.6k). The far field (2 km)
is 12k, dearer than the single glint it replaces (9.5k). The Skirmish bad
scene, with no field, is unchanged to the noise on all three.

**What was checked**: `rrexact`'s 23 new `fd` scenes ALL OK on all four
paths (CGA, Hercules beside a colour card, the lone Hercules' two pages,
the planar card); the guest's record equal to `rrsim.fd_field` every frame
of every bench run on all three machines; `rrrender` and `rrsim`
selfchecks.

**The burst stays lines**: drawn as a field whose radius grows, the
explosion read as a ring of dust rather than six streaks flying apart, and
the burst already costs less than the ship it replaces. `RRMK_FRAG` was
not needed. The cockpit's scope can show the field with no new FLT output
(RRSA already carries it) and a VID change that pays for its own bytes
(12.10.8, proposed, not built).

## 2026-12-06 - Wave G0: the system generator's contract

The owner answered the galaxy plan's questions the same day
(REGULUS-GALAXY-PLAN 13).

**What the answers settled:**

- the transit is the bending tunnel, bent less;
- the map is visible, but only systems one lane from you are scanned;
- M and G are the toggles;
- there is no abort in a lane;
- the game saves on exit and on demand;
- names are generated, provided they come out half decent.

**What Wave G0 did.** It was documents and a host tool only. It wrote
REGULUS-SPEC 18: the head bytes and the draw order, step by step; the
proofs; panel templates; SETUP's `SYS` row; and stage 2's frame.
`tools/rrgal.py` gained `emit`, `panel`, `names` and `tunables`, and
`tests/unit/t_regulus_gal.py` was written.

**What was measured on the host.** All of these numbers are predictions
for the guest, and nothing ran on it.

- **Names.** The first syllable table spelled TAAR and QUEULNO. Split
  into heads, middles and tails, with doubled letters and doubled pairs
  refused, it gives SEVOMOR, ZADOR and TAMAVOS.
- **The tunnel.** The first W1 broke its own nesting on 33 of 64 frames.
  At 192/256 of the computed limit no square leaves the one before it,
  and a seventh square fits the 8-marker packet. Its predicted cost is
  68-79% of a frame.
- **The two reference-check departures.** Both were measured over 2,449
  generated systems, and both turned out to be the reference's figures
  rather than defects:
  - the area build reached 140k cycles against KESTREL's 120k assert, a
    total no tick pays;
  - "no body ahead recedes" failed by under two su, only for bodies more
    than 71 degrees off the path, which is the error of flooring three
    axes.

  Both moved to bounds that SPEC 18.8.2 derives.

**Still open for the owner:**

- whether death deletes the save;
- F9 as the save-now key.

## 2026-12-06 - The merged tree made green, and what N6 still owed

## 2026-12-06 - The debris field as wreckage (`RR_ABI` 18)

The owner: *"16 pieces is fine, though keep in mind we will add a dropped
cargo polygon canister so we still need draw room for that. See if we can
arrange the debris to look a bit more like debris somehow."*

**Why ten points read as dust.** The `RR_ABI` 16 field spread its points
evenly over a disc, as one-pixel dots and short shards in steel and white -
the dust's own colours and the dust's own size. At 1 and 2 km nothing said
"something broke here". The look was settled on HOST RENDERS first
(`rrrender` frames of the same scene, the old field beside each candidate,
near, mid and far on the three adapters, cropped and zoomed) before a line
of assembly moved. What stayed:

- a **clustered** table: most of the 32 points inside half the radius,
  denser toward the centre, two outliers - one broken thing, not a scatter;
- **plates**: three in any run of 16 points, chunks of hull two rows deep
  on CGA and VGA, three on Hercules, four tumble shapes, a lit top row over
  a rust body - the part that reads as wreckage at every range;
- **rust** (red 0) for the dots and the plates' bodies, the hull's white
  for the shards and the lit edges: magenta and white on CGA against the
  dust's white, dark red and grey on VGA; on Hercules the shapes alone;
- **embers**: four dots near the centre glow yellow, orange, red and go out
  over the first seven seconds (`RRSFD_HOT`, the record's two new bytes);
- **drift**: the radius grows `tage >> 2` hu, so the pieces spread a
  little after the burst and then hang there.

**The price**, the same bench as the last entry: sixteen points near cost
24.5k on CGA (15.5k as ten), 23.0k Hercules, 22.6k VGA; 1 km 15.0k; 2 km
11.6k (12.1k before). The targets were 20k near and 10k far, and **neither
was met**. The first build cost 26.1k near; the trace that followed showed
the cost is RECORDS, not points - every plate row is a byte record of its
own at ~700 cycles to make and ~190 to erase and list - so the plates went
from three rows to two (CGA, VGA) and four to three (Hercules), the points
from `3 + rx/4` to `1 + rx/4` (16 near, 8 at 1 km, 4 at 2 km), and the
fixed costs lost what they could: a MUL in FLT, the copy of an empty second
record, the patches redone only when the record changes. What is left is
the loop's floor: sixteen records near are ~20k with this loop before
anything else is counted.

**The canister fits.** With the props doc's pod predicted beside the field
(object 0 freed when the enemy dies), the whole frame is 194k of 318k near
on CGA in empty space and 266k (mean) / 318k (worst) over a planet - the
one place it lands on the target, at the pod's near level; at its mid level
there is ~18k to spare. Hercules and VGA have more room (12.10.7's table).

**What was checked**: `rrexact fd`, now 24 scenes with the plates cut at
the view's bottom and the embers varied, ALL OK on CGA, Hercules beside a
colour card, the lone Hercules' pages and the planar card; the guest's
record equal to `rrsim.fd_field` every bench frame; `rrrender` and `rrsim`
selfchecks; `RR_SIMVER` unmoved. And a REAL KILL BY KEYS on each adapter
(a Skirmish, arrows aimed off the enemy's place in STATE, Space to fire,
the enemy's hull pinned low so the first hits kill), the burst and the
field shot as it played and then flown into and away from by Z and A, old
build and new.

**Then it turned with the ship (`RR_ABI` 20).** The owner tested it:
*"Spacing and style looks good. It does not rotate with the ship,
though."* The pieces had been laid out in screen space about the projected
centre, so a roll turned everything but the wreck. FLT now publishes the
view's roll in the record's spare byte - the angle of the world's up on the
view, out of the `WY` row the simulation already keeps, by one `DIV` and an
arctangent table, made only when `WY` moved - and R3D keeps the 32 points
polar and turns them by a 256-step cosine table: 1.4 degrees a step, so
nothing snaps. Two caches keyed by what they depend on mean a field at rest
turns nothing (and its loop got cheaper: 22.8k near on CGA, from 23.5k),
while a rolling one turns sixteen points a frame (+9.6k near on CGA at the
highest roll rate). The chips themselves stay upright - byte rows of a card
- and so does the half-second burst. Checked: eleven rolled `rrexact`
scenes ALL OK on the four paths, the guest's record against `rrsim` every
bench frame, and a real kill by keys on each adapter, then E held through a
full turn beside the field, shot every 22.5 degrees.

**And the dust learned to back up.** The owner, the same day: *"when
backing up, the dust clusters in the center far away, instead of
disappearing and spawning new dust from the sides."* Forward flight keeps
the dust even because a particle is born anywhere and pushed out; backing
up pulled it in and reborn it anywhere, so it piled up in the middle - a
third of the particles inside a tenth of the view. The fix is forward's
mirror, and it only runs backward: each particle steps the dust's own
generator and is retired at twice its layer's pull (the rate that keeps an
inward flow even) or in the centre's box, and comes back at one of the
view's edges. A tenth of the view now holds 0.2-1% of them; going through
0 pops nothing at once. Forward and stopped cost exactly what they did;
backing up costs 22.0k a frame for the dust step instead of 17.5k (forward
is 17.9k). The generator is R3D's cosmetic one, so no recording moved.
Checked: nineteen backward `rrexact` scenes on the four paths, the bench
at full forward, stopped and full reverse on each adapter, and strips of a
real Skirmish backed out of by Z, before and after.

**And the planets' shadows stopped jumping.** The owner: *"When rotating
with a planet that is not 'full', it rotates in jerks instead of smoothly.
Nebula, stations both rotate smoothly already."* NAV publishes the night
direction finely. The renderer was the coarse part: it snapped the light to
the nearest corner of the planet's 8-, 12- or 16-sided outline, so the
terminator stayed still for several frames and then jumped 45, 30 or 22.5
degrees. Now the outline itself turns to the light in sixteenths of a
corner. Rolling at 2.5 degrees a frame, the terminator moves at most
2.8-3.8 degrees a frame. Rounding the angle's one `DIV` instead of
flooring it removed the last double steps. At rest a planet is ~2k cycles
a frame cheaper than before, because the corner search is gone. Rolling,
the turned outline's multiplies cost 3-7k a frame, with one draw as
before. Checked: sixteen new `rrexact` phase scenes at light angles between
the old corners, all four paths; the planet bench at rest and rolling on
each adapter; and KESTREL by keys, GORSE then ASH (a near-half phase),
with E held through a full turn before and after on CGA, Hercules and VGA.

## 2026-12-07 - A planet's lit side belongs to the world

**What the owner saw.** Parked at a planet of a generated system ("ENTER:
LAND ANLON" offered, speed 0), he yawed from side to side without rolling.
With the planet at the right of the view it was a thin crescent lit on its
right limb; at the left edge it was lit along its bottom. A planet's lit
side cannot depend on where it sits in the view.

**Why.** The night vector R3D turns the planet's N-gon to was
`((-L.x) >> 7, L.y >> 7)`: the light in the ship's frame with its depth
thrown away. That is the light's direction across the line of sight only
for a disc at the centre. Off the centre a yaw mixes the light's depth into
its x, and the terminator swung by as much as 77 degrees across the view.
FLT's area planets (a Skirmish) had the same rule and the same fault.

**The fix.** The light is now read in the disc's own frame: the view
turned the shortest way that brings the disc to the centre
(`rrsim.night_vec`; REGULUS-SPEC 17.9, *The lit side is the world's*).
It is four multiplies, and at the centre it is the old vector exactly.
NAV takes the eye line it already uses for the phase, so the night still
holds across an arrival. A yaw alone or a pitch alone now leaves the lit
side where it is; a roll turns it one for one. Yawing and then pitching
is itself a small roll of the sky, and that holonomy (up to 8 degrees in
the view's corner) is the only movement left.

**Proved.** `rrnav --selfcheck` group 15 views each KESTREL planet from
four places at four rolls, then yaws and pitches it through the whole view:
7,020 views, one phase, the lit side held, a roll one for one. The old rule
is its red arm and fails it at 77 degrees. `t_regulus_navmod` holds NAV's
guest to the reference; a guest with g mis-scaled went red at tick 1.
`regulusframe` now flies its two fights in the PLANET and 4 PLNTS areas
and compares FLT's planet, night included, every frame.

**Cost.** Measured with `rrbench scenes` against the commit before, on all
three machines: scene C (arrived at MERIDIAN, a phase, swinging) NAV's
frame stage +0.3k cycles on Hercules, +0.2k on CGA and 0.0k on VGA at the
mean. The whole frame is unchanged within the run's noise (423k, 358k and
301k). Scene D, with no planet, did not move. Bytes, by symbol span: NAV's
`nv_bdw` went from 387 to 488 bytes (+101), and FLT's `fl_area` from 336 to
435 (+99).

**Pictures** (host-rendered by `rrrender`, which R3D equals byte for
byte; session scratch, not in the repository): `phase-cga.png`,
`phase-herc.png` and `phase-planar16.png`. Each shows a crescent at the
right, the centre, the left, the top and the bottom of the view, and
rolled 40 degrees at the centre, with the old rule on the left and the new
one on the right.

## 2026-12-07 - The wreck belongs to the world too

**What the owner saw.** Sitting still 60 m from a debris field on CGA, he
yawed it across the view with no roll. At the left of the view the
cluster was tilted one way, at the centre it stood upright, at the right
it was tilted the other way; the same pieces could be followed turning by
tens of degrees. *"Looks like debris is spinning basically the same way
planets were before; might check if this is debris only, or a more
generic bug."*

**Why.** It was the planet's fault in another place. The field's roll
(`RRSFD_ROLL`, 12.10.7) was the angle of `(-WY.x, WY.y)`: where the world's
up lies on the view at the view's CENTRE. With the nose pitched against
the world, a yaw alone mixes `WY.z` into `WY.x`, so that angle moves while
the field is nowhere near the centre. The host sweep found up to 140
degrees across the view at the worst attitudes; the owner's strip, at
about 58 degrees of pitch, is a 53-degree swing.

**The fix.** The roll is now read at the field, in its own frame (the
view turned the shortest way that brings the field to the centre, as the
planet's night is). Worked with the field's centre `c` and its range
rather than a unit vector, it is eight `IMUL`s and one `DIV` in FLT's
`fl_fdfield`, with no square root (REGULUS-SPEC 12.10.7, *At the field*).
R3D, the packet and the tick are untouched. The first version scaled `c` into
a fixed range and took its `rlen`. That cost 2.2 to 2.5k cycles a frame
while the field swings. Using the thing's `trange` (a turn does not change
it) and the words as they come brought the cost down to the figures below.

**Proved.** `rrsim --selfcheck` runs `field_holds`: 16,640 views, four
noses pitched and rolled against the world, the field 60 m and 1 km
ahead, yawed and pitched through the whole CGA and Hercules views at four
rolls. The record's roll and the pieces' fitted pattern hold within 2.6
degrees past the turn's own holonomy, and a roll turns them one for one.
The old rule fails it (its red arm). 20,000 random far fields at the
views' corners show the words never overflow. `regulusframe` compares
FLT's field record, roll included, with `rrsim` every frame.

**Is it generic?** A host sweep tested everything else drawn from a
view-relative angle. It turned the view the same way and fitted each
pattern's in-plane turn against the centred view, or against true
perspective where the thing is a 3D shape:

| thing | verdict |
|---|---|
| the planet's night | fixed the same day (17.9) |
| the debris field | **this fault**, fixed |
| nebula blobs | no fault: each blob is a world direction projected on its own |
| sun flare, glare plusses, NAV markers | no fault: screen-aligned symbols at projected points |
| dust, its streaks, the jump's streaks | no fault: screen-space points shifted evenly by a turn; the roll turns them about the centre |
| the jump's disc | round |
| the lane tunnel | no view input: the lane cannot be turned in |
| bolts, missiles | no fault: both ends projected |
| the explosion | no fault under yaw or pitch (0.3 degrees): its directions are the view's. It does not turn with the roll either, as 12.10.7 already says |
| the scanner | no fault: the target's direction in the ship's frame |
| models: stations, props, ships | **the same class**: weak perspective projects a model's basis along the view's axis, not along its eye line. Against true perspective, a station 3 km ahead is turned in the plane by up to 20.7 degrees across the view, and in depth by the off-axis angle (up to ~38 degrees in a corner). Turning the basis the shortest way first takes the in-plane error to 0.0. That is a change to R3D's transform or to every producer of a basis, so it is left for a decision |

**Cost.** `rrbench scenes` scene F (the field near, swinging), FLT's
FRAME stage frame by frame against the base: +1.46k cycles mean on CGA,
+1.51k on Hercules and +1.57k on VGA (+2.1k median: a frame that turns with the field in
view), on a stage of about 19.7k. That is more than the "few hundred"
asked for. The eight multiplies are the price of an exact answer; dropping
the stretch term (`w`) would save ~0.6k and fail the sweep at the edges.
`fl_fdfield` is +230 bytes, and
FLT's scratch grew 10 bytes (the key is now `WY`, `c` and `D`).

**Pictures** (host-rendered by `rrrender`, which R3D equals byte for
byte; session scratch, not in the repository): `strip-cga.png`,
`strip-hercules.png` and `strip-vga.png`. Each strip shows the field at
the left, centre, right, top and bottom of the view, with the old roll on
the top row and the fix on the bottom row.

## 2026-12-07 - Models are seen along their eye line

**What the owner saw.** *"I have noticed stations rotating oddly. Ships I
have noticed less due to them moving around a lot, but they do sometimes
'shift' weirdly."* The debris sweep had already found the cause. R3D draws a
mesh in weak perspective. It projects the centre, then lays the model's
axes on the view as they are, which is the model seen along the view's
AXIS. A station fixed in the world therefore turned as the view swung past
it: in depth by its angle off the axis, and in the plane by up to 21
degrees. On the CGA guest at dock range the station's cross of panels
appeared and vanished as the view swung, although nothing about the
station had moved.

**Where.** The fix could go in the producers (FLT, NAV and the scope, each
turning the axes it publishes) or once in R3D. It went in R3D, for one
reason: the light. A turn keeps every dot product, so if R3D turns the
axes for the projection but shades with the packet's untouched axes, the
shading stays the world's. Turning the published axes instead would have
lit every off-centre model as if the sun had moved with it. R3D is also the
one place every producer passes through, the packet stays as it is (no
ABI), and the gate's true-perspective path is never reached by it.

**The rule.** The turn is the shortest one that brings the model to the
centre (the planet's and the field's frame), done as two reflections: `u`
is the bisector of the eye line and the axis, from a 64-entry table by
`|p|`, and each axis becomes `B - 2 u (u . B)` with its z negated. That is
done in bytes, at six byte multiplies an axis. A model whose turn would
move no vertex by half a pixel is left alone, so every centred model,
every centred `rrexact` pin and the viewfinder draw byte for byte as before.

**Proved.** `rrrender --selfcheck` runs `models_hold`: 18,144 views of a
station and a gunship at three ranges each, swung through the whole CGA
and Hercules views from pitched and rolled attitudes. The drawing stays
the centred drawing within 2.4 degrees past the turn's own holonomy, and
1.9 px rms on a 161-pixel station. An exact float turn gets 2.2 degrees and
0.9 px, so the rest is pixels. The old rule fails the sweep by 17 degrees
and 28 px. At the lanegate's hand-over to true perspective (2 km) the weak
drawing is now 1 to 8 px from the true one off the axis, where it was 3 to
22 px. `regulusexact` holds R3D to the reference on all four paths. Its
off-centre mesh pins (left, right, top and bottom at two ranges, mid, far,
two, two2) now draw turned, and its centred ones draw as they always did.

**Cost, honestly.** Traced instruction by instruction, `r3_turn` costs
3.75k cycles an object on every adapter. The first version cost 4.27k;
unrolling it and keeping `u` in registers took that to 3.75k. This is over the 1.5k ceiling. Eighteen
products is the least a general turn of three axes takes (1.8k of byte
`IMUL`s alone). The next lever is a 1 KB quarter-square table, about 2.8k
an object, and it waits on the owner because R3D is now resident.

**Taken as low as it goes.** The owner approved a kilobyte for a quarter-square
multiply table. It was built and traced, in two layouts, and both came out
about 0.5k slower. On the 8088 a table product is two reads with an
expensive address, roughly 80 cycles against the byte `IMUL`'s 92, and
preparing the doubled and negated index takes back the rest. Byte products
for `u` were also refused, because they pushed the sweep's residual past
its 2-pixel tolerance. What stayed: a byte move in place of a 7-bit shift
(about -60 cycles), and a dead zone of one pixel rather than half. In bot
fights that zone skips a quarter of a ship's frames, with a snap at its
edge of about a pixel, most of which is the byte turn's own rounding. A
fight's ship now averages about 2.9k a frame and costs 3.7k at worst. The
1.5k the owner had in mind sits under the floor of 18 byte products.

**Pictures** (session scratch, not in the repository): host strips
`strip-{cga,hercules,vga}-{station300,station2000,gunship750}.png`, with the
model at the left, centre, right and a corner, the view's axis on top and
the eye line below; and the guest capture `guest-cga-dock-pairs.png`, the
dock approach's swing at 160 m on CGA in eleven frames, before on the left
and after on the right.

## 2026-12-07 - Flying through the lanegate

**What the owner saw.** The lanegate is a ring, and the sim lets a ship
through its aperture without a bump (12.11). On the glass it could not be
flown through cleanly. As the ship closed, the ring stopped growing and
slid off to the side, as if it were being pushed back. Then, with half of
it still ahead, it vanished all at once.

**Why.** Every model is drawn in weak perspective: the centre is
projected, and the vertices are placed around it at the size curve's scale
for the range. Three rules met at the gate:
- The size curve's ceiling at 150 m froze the ring's drawn size. That was
  the "can't get closer than x" rule.
- The test on the centre dropped the whole model as soon as the centre
  passed the eye. That was the pop.
- Inside `DOCK_HU`, NAV made the ring LARGE, as it does a station at the
  dock. With an enemy present, FLT also clamped its range to the fight
  band's.

**The fix.** The ring is drawn in true perspective
(`RRSOL_PERSP`, `RR_ABI` 35; REGULUS-SPEC 11.3.3).
- Every vertex is placed and projected on its own, in 1/64 lattice units.
- Faces are clipped by a near plane and by the four sides of the view.
- Edges are cut short enough for the rasteriser's slope words.
- When anything is clipped, the box is the whole view.
- Inside about 1 km the ring has its true size (the scale at which every
  prop's bump meets the ceiling). Beyond that it has the size curve's, and
  the two agree where they meet, so nothing jumps.

FLT sets the flag for a ring nearer than 4 km, at its true range whatever
the fight. NAV never grows a ring. The sim needed no change: `RR_SIMVER`
stays.

R3D reaches the new path through three patched sites. A frame without a
ring runs none of it beyond two compares and two calls.

**A trap on the way.** The first reference culled the centre only when it
would not fit a word (|cl| < 32768). Working out the guest's words showed
that a vertex placed round such a centre could leave 16 bits, and so could
the face test's sums. Nothing had failed yet: this was found by reasoning,
not by a run. The centre is now culled at 4 kk, so that |cl| < 16384. The sim stops drawing
the ring in true perspective past 4 km, where the weak path is within a
pixel anyway. The selfcheck proves no ring inside that range is ever
culled for distance.

A second trap: a clipped point's 14-bit cut can lie a unit outside its
plane. Near the near plane one unit is many pixels, and the first
selfcheck found a row three pixels above the view. The projection is now
clamped to the plane's tangent, and that clamp never moves a vertex that
was inside.

**Proved.**
- `rrrender --selfcheck` 4c covers 884 passages: three adapters, four
  attitudes, six paths and thirteen depths. It checks every word, every
  slope operand, every row inside the view's margin and every span inside
  its box. It also checks the hand-over and the split planes through the
  model's origin. Splitting edges too coarsely, or projecting without the
  clamp, makes it go red.
- `rrexact`'s 25 `PR persp` scenes are exact on all four raster cores,
  glass included where there is one page. A near plane moved from 16 to
  24 makes them go red.
- `regulusprops` flies the gate and the turned gate in lockstep. In 151
  frames the packet carries the flag at the true range, and in 9 arrival
  frames it does not. It replays six passage frames of each gate exactly.
  A FLT that never sets the flag, or a NAV that grows the ring, makes it
  go red.

**Seen.** The flight was flown by its input words on CGA, Hercules and
VGA. In every frame the guest's blocks equal the reference's. The ring
grows past the edges of the view, its frame sweeps round, and it goes
behind with no push-back and no pop. The frame strips and GIFs were made
for the owner and are not in the tree.

**Cost.**
- Each R3D image is 1,769 bytes larger, plus 558 bytes of bss. FLT is
  17 bytes larger and NAV 7.
- After the memory rework (`RR_ABI` 34) landed, the derived layout took
  this with no edit. The cache's rows re-derived from 40 + 20 KB to
  26 + 36 KB, 2 KB more of the launch claim.
- Frame cost: rrbench scenes C and D, which have no ring, stayed within
  3k cycles a frame on all three machines.
- A gate frame is another matter. On CGA, 300 to 1000 hu ahead, it costs
  0.72 to 0.98 million cycles, where the frozen ring cost 0.31 million.
  That is about 5 frames a second on a real XT for the second or two of
  the passage.
- A CS:IP profile puts most of that in drawing, erasing and copying a
  ring that now fills the view. About a quarter is the arithmetic.
- Two rule changes, made in the reference and the guest together, took
  10 to 25% off: a face is clipped only by the planes one of its corners
  fails, and the projection is one IMUL and one IDIV an axis.

**A regression it exposed.** Before the merge, `regulus-gal-map` failed
on every adapter, and with FLT's flag off it passed. The row holds Enter
down across the switch to the gate's choosing form. The likely reason,
not proven, is that a dearer gate frame moves where that switch lands. On
the merged tree it passes on all three adapters. If that is the reason,
the race in the row is still there.
## 2026-12-07 - The memory rework (RR_ABI 34)

The launch claim had reached 410KB, 20.5KB under the ceiling, and most of
it was reserve: every slot kept 30-40% idle against its 75% line, and the
module cache held a second, pristine copy of every module the machine
loads, two thirds of it the five modules already sitting in their slots.
The owner's direction: *take what it needs, only, and when we need more,
grow it* - keep segments split up as the game develops, and warn early
enough to plan a split, rather than hold space nobody uses. Five items,
one commit each (REGULUS-SPEC 2, 7.4, 13.4).

**The slots size themselves.** `rrbudget.py --emit` reads the modules'
headers and writes the slot table the spine assembles with: each slot is
its largest occupant rounded up to a KB. Only the spine sees it, so a module
that grows changes no ABI. The gate now fails only at a real limit (a 64KB
segment, the ceiling) and prints a WATCH line past 40KB. Slots went from
220KB to 138KB.

**No second copy.** Making the PIN modules resident in their slots across
doors needed one rule: INIT on the image its last EXIT left must equal INIT
on a pristine one. A breakpoint at `rr_main` showed which modules broke it.
FLT and SHL passed as they stood. SND kept its control block in its image,
so its INIT now rewrites it. VID left three self-patched sites behind, so
its EXIT now puts them back. R3D converts its models in place and saves its
ink sites into bss, so it stays cached (class FRESH). That is R3D's work to
do another day. The cache now holds R3D and the KEEP modules in 40 + 20KB,
down from 128KB, and its size is derived too. Doors got no slower: a CGA
later door went from 1.68 s to 1.43 s, because no module is copied any more.

**COMPOSE per machine** was weighed and not built. The carve is granted
before the window exists, and the adapter is known only at a door. A
door-time claim would free 15KB on VGA and a lone Hercules and nothing under
the ceiling.

**The glyphs, once.** The kernel's 8x8 glyphs now live in TABLES' last
512 bytes, filled at the door, instead of in four modules' bss. That saved
2KB of claim. rrnav's tables stay in both NAV and SCR, because a shared
copy would put a segment override into NAV's tick.

**The read-ahead.** The owner asked whether the game's reads even use the
kernel's read-ahead. They do: the door's fill took 33 `int 13h` calls with
no read-ahead and 19 with three or more chunks, 16.1 s against 11.1 s on
the CGA 5150. The knee is 4 chunks, so the door now commands 4 and gives
the kernel AUTO back on the way out. The ceiling keeps 18KB for it instead
of 32: 440 -> 454KB.

**Where it landed:** a 260KB claim plus a 10KB spine against a 454KB
ceiling, which is 184KB of headroom. At the door on MartyPC's 640KB
machines, 274.5KB of heap is free where there was 125.

Tested: `t_regulus_budget`, with its new red arms (a module past 64KB, a
stale slot table, a KEEP module in a PIN slot, outgrown cache rows, a WATCH
that warns without failing); `regulusmods` on CGA and a lone Hercules, with
the PIN image check and no PIN module in the cache, each broken on purpose
and seen red; door times and the int 13h table, once, on MartyPC's 5150; a
look at the HUD on CGA and VGA. Not run: the game on the QEMU machine the
ceiling's free heap was measured on.

## 2026-12-07 - The note that hung: SND's clock at 8000h

The owner, on the CGA 5150 with its AdLib, sitting still beside a debris
field after an interception's kill: *"After sitting still for a couple
minutes, the music 'hung up' on a note, and stopped. Do we have proper
music loops?"*

**The loops were fine.** Every song either loops (to its top, or `jump`
and `lane` to a later bar) or is a sting that ends by starting the song
the mode wants. Ten minutes of every piece through `rrsong.py`'s `Player`
on both backends kept playing, and no key stayed down past its written
length. The host model could not see the defect, because its clock was a
Python integer that never wraps.

**The clock did.** SND keeps time in rate periods on a 16-bit word
(`sn_now`, 36.4 a second, zeroed at every door). Every due was tested with
`sub ax, bp` and then `jg` or `jle`. Those jumps read the overflow flag,
so they compare the two values as signed numbers rather than asking
whether the difference is positive. That gives the same answer everywhere
except where the due and NOW straddle 8000h. There, a due just past 8000h
read as already over while NOW was just short of it. Each service then
started the next pattern, read every event in it as past, and keyed
nothing off and nothing on, until NOW crossed too. MartyPC showed it once
the clock was set to 700 periods before 8000h and `system` was asked for:
at 7FDFh the order list jumped from bar 6 to bar 9, no register was written
for 494 periods (13.6 s), and channels 0, 2, 3 and 4 stayed keyed the whole
time. So it happens 15 minutes into a bracket, and every 30 minutes after.
Sitting still did not cause it. Sitting still is just when nothing else
covers the sound.

**The fix** is `SN_DIFF`: the subtraction, then `or reg, reg`, so the
jump reads the sign of the difference alone. It is used at eight sites and
costs 16 bytes of the slot. `Player` now keeps a 16-bit clock too (`d16`,
`Player.later`), so the model wraps where the module does. A Player built
with the old compare matched the old guest service for service across
8000h.

**The checks.** `rrsong.py idle` leaves every piece, each sting followed by
the song after it, for ten minutes on both backends from three clock
values: 0, and 27 s short of 8000h and of 0. Each run must keep playing,
hold no key too long, and sound the same from every start. With the old
compare it finds keys held up to 42 s. `rrsongguest.py clock` plays
`system` across 8000h in the guest, compared with `Player` pair for pair.
In the same pass a Player with the old compare must differ from the guest,
which proves the leg reached the defect. The leg then takes a door: out
of the game and back in, where the title song starts from its top on a
clock from 0. Both now run in `regulussong`. `rrsong.py` also refuses a
loop point with no pattern after it, `|` together with `end`, and a pattern
after `end`. SND refuses, at assembly, a mode's song that is a sting.

Tested: the guest leg on the AdLib (Hercules 5150) and the speaker (CGA
5150), equal after the fix; with `SN_DIFF`'s `or` taken out, the AdLib leg
went red (21 services differed, and the old-compare Player matched the
guest exactly); the host idle run and its red arm. WAV renders of `system`
across 8000h, before and after, were made for the owner. The final pass
(`regulussong`, `regulus-lane`, `regulusmods`, `t_regulus_*`) passed except
one leg of `regulussong`, the AdLib key walk, which once found `hail`
playing at the jump's departure. The clock was nowhere near 8000h there, and
`SN_DIFF` decides exactly as the old code did away from that turn. A re-run
of that leg passed, so it is intermittent and not this fix: NAV raised a
hail during the spool. `rrsongguest.py modes` FAILS as it did before this
work (REGULUS-SPEC 14.6). Not tested: the
owner's machine itself, and a whole 15-minute bracket played through
without setting the clock.

## 2026-12-07 - The hail over the jump

The intermittent failure behind the clock fix's "not this fix" note was
seen four times across three agents. In `regulussong`'s AdLib key walk the
song at the jump's departure was `hail`, not `jump`. It always passed when
re-run alone.

**It was the game, not the row.** NAV raises a station's hail 2 s after
the flight starts, by writing a byte SND reads (`RRSP_STING`). SND read
that byte only at a POLL: at a mode change, or every 31 services. With the
music asleep up to 8 periods a service, that is seconds. So the hail often
waited, unread, until the first poll after it, and that poll was often
the one at the JUMP row change. The poll started the `jump` song and then
took the waiting hail, which replaced it for 1.8 s. Whether a poll fell
between the hail and the J decided pass or fail. On MartyPC, a hail poked
in 0, 4, 18 or 40 periods before the mailbox's JUMP played `hail` every
time.

**The rule now** (REGULUS-SPEC 14.3, *the departure*): SND looks at the
byte every service and plays a sting at once. On entering a JUMP or LANE
row, a sting still sounding ends and the jump's song starts. A NAV sting
asked for in those rows is dropped, as NAV already drops a pending hail
at the spool. The other stings, such as `arrive`, `intercept` and the
fight's results, still play to their end. It cost 40 bytes of SND, with
no ABI or SIMVER change.

Tested: the host sweep, a hail then the jump at every offset from 0 to 90
periods, now gives `jump` everywhere, and the red arm gives `hail` at 57
offsets. `rrsongguest.py departure` gives `jump` at all five offsets on the
AdLib, and nothing on the CGA speaker; before the fix the AdLib leg was
`hail` at four of them. `rrsongguest.py modes`' eight failures are not this
cause: none is a sting at a departure.

## 2026-12-07 - Ships to fly and ships to fight (the ship art, H-art)

**The ask.** Six player classes now have the owner's names - WREN, KITE,
CORSAIR, MASTIFF, PILGRIM, ATLAS - and only three had a model of their
own. The owner also wanted "more enemy ships to exist than player ships",
and named two classes for later, LANTERN and MAGPIE. This wave made the
art only: models as `.rrm` source, their proofs, the plan-view outlines
the inventory draws inside the cockpit's viewscreen, and pictures. No
table, part or build list names any of it (another wave wires it).

**Decisions.**

- The new hulls live in `models/ships/`, not `models/props/`: the props
  directory is packed whole into the PROPS part, and the top level is
  held equal to R3D's own models.
- The corvette and freighter props were judged as FLYABLE ships from the
  rear three-quarter, the view a player and a pursuer see most. The
  corvette reads as a warship and the freighter is smaller on the lattice
  than the Mastiff, so PILGRIM and ATLAS got hulls of their own.
- WREN is a stub with an odd-painted wing - the only ship whose two sides
  differ - so the starter looks second-hand without a face more.
- The three enemies were made by silhouette first: a shark fin (pirate
  cutter), a three-vaned Y (drone picket), a long spine widest at the
  stern (frigate). Each is a shape no player ship has.

**Discoveries.**

- A long flat hull disappears head-on: the first cutter's nose faces were
  so near edge-on that a pirate coming straight at you drew as two thin
  blades and nothing between. It was made taller.
- A flat vane on the model's centre plane draws NOTHING edge-on (zero
  pixels wide), where one at an angle still draws a line. The picket's top
  vane became a thin solid so the Y survives head-on.
- A black (`night`) face on a large stern punches a hole in the
  silhouette: ATLAS's first stern vanished against space.
- The plan's 64 x 32 outline lattice is 2:1, but the cockpit's grid areas
  are not 2:1 on the glass, so one lattice stretches a hull by 35% on CGA
  and 55% on Hercules. The converter emits per-adapter pixel polygons too.
- CGA's viewscreen holds only seven legible columns (24-pixel cells in 185
  pixels), so ATLAS's proposed 32 cells are 28 there; Hercules holds 8 x 4
  with room.

**Measured, by the props' rule (not on the machine):** every new hull's
worst pose at 1 km is 58-83% of the station's ceiling on CGA (the gunship
is 93%). **Tested:** `rrmodel.py --selfcheck` (now also proves `ships/`),
`rrshipart.py --selfcheck` (budgets, ceiling, every mask cell inside its
outline on three adapters, a red arm); `make`'s fast tier. Not tested: any
of it in the game, since nothing draws it yet.

## 2026-12-07 - The two later ships brought in: LANTERN and MAGPIE

**The ask.** The owner put the two future classes into this phase: "You
can also add the other two ships to this pass, please; no reason not to
have all we plan to in." LANTERN, the sensor scout ("sounds like an
avoidance Kite, but could work"), should read as fragile and all eyes and
must not be taken for the KITE at fight range. MAGPIE, the salvager
("Magpie salvages more": pods pulled into the hold, debris into scrap),
should read as a working ship. The art only again: models, hold masks,
pictures; another agent sets their stats in `rrship.py`.

**Decisions.**

- LANTERN is a glass needle under a big hexagonal dish on a mast. The
  dish is the identity, so it got the faces: a shallow pyramid rather
  than a flat disc, facing forward and tipped up, glass in front - head-on
  it is the biggest thing in the picture.
- MAGPIE is the only hull widest at the nose (a flared scoop with a black
  mouth) and the only lopsided one (one crane jib on the starboard back).
  Lopsided was chosen over grapples because a single arm reads from
  behind, where a pair of grapples would hide behind the box.
- Shape before colour: the owner will colour ships per faction, so
  neither ship relies on its paint to be told apart.
- Their hold masks are LANTERN 4 (2 x 2) and MAGPIE 12 (4 x 3, the belly
  hold); `rrshipart.LATER` keeps them out of the list `rrship.py`'s
  selfcheck compares with its six classes until it has their stats.

**Discoveries.**

- A flat mast on the centre plane draws nothing head-on, and left the
  dish floating above the hull: the picket's lesson again, and again the
  cure was a thin solid.
- Three convex hulls that overlap in plan (a jib reaching over a scoop)
  need a plane between each pair: the scoop's mouth had to drop below the
  body's top so the jib's whole hull sits above it.
- A tetrahedron with a long tip is a needle: the first jib drew as a
  stray line. Widening its base made it an arm for no extra face.
- PILGRIM's far pod hid behind the box from the rear three-quarter;
  raising both pods onto the box's shoulders lets the far one show its
  own glowing stern, at the same counts and cost.
- MASTIFF's mid plate is edge-on at exactly level flight. Tilting it 24
  degrees costs nothing and shows the H's bar; it is a proposal only,
  because the gunship is R3D's own and carries exact-frame pins.

**Measured, by the props' rule (not on the machine):** LANTERN's worst
pose at 1 km is 140k on CGA (87% of the station's ceiling; 176k of 229k
on Hercules), MAGPIE's 124k (77%; 168k). **Tested:** `rrmodel.py
--selfcheck`, `rrshipart.py --selfcheck` (now eight classes' masks inside
their outlines on three adapters), `rrship.py --selfcheck`, `make`'s fast
tier. Not tested: anything in the game - nothing draws these yet.

## 2026-12-07 - The front screens' text, drawn by what changed

**The owner:** *"we need to rework some of the text drawing - it seems to
update VERY slowly. And it redraws far more than it needs to."* That was
the options page, where the arrows move a line, and the front screens in
general. The next phase adds many more pages on the same drawing: a
nine-slot front screen, a new run of several pages, tutorial and story
pages, an inventory grid, a station menu. So this was the moment to make
the page path right before it was copied.

**Measured first.** A new instrument, `tools/rrshlbench.py`, puts
breakpoints round SHL's FRAME verb on MartyPC and types each key into a
stopped guest. It counts the frame's cycles and the glyph cells drawn,
then samples the glass outside the view frame by frame. On the CGA 5150
one arrow on OPTIONS redrew all six option lines, 174 cells, in 4.19
million cycles: **878 ms**. Opening a page took 0.5 to 1.2 s, and up to
1.35 s on the Hercules. A traced cell cost 23,000 cycles on CGA and 18,000
on Hercules and VGA: about 5 ms, five times the project's ~900 us for a
kernel glyph cell. Two faults multiplied:

- **Every key redrew the whole page.** The setup's rows, the options'
  lines and the stat bars were all drawn again, whatever changed.
- **Each cell was rebuilt from bits.** Every glyph row of every line was
  assembled a pixel at a time, with the scale as a loop inside the pixel
  loop. Each row was then put with a MUL for its address and a sound poll.
  On CGA it went through a second loop a pixel. The glyph's own bytes,
  already the right shape, were never used as bytes.

**What was built.** A page is now a TABLE OF ROWS (REGULUS-SPEC 15.8). A
row names its y in the layout, its scale, its colours and its text: a
string, or a routine of a few lines. Opening a page draws it once. Every
pixel round the view is written once, and the black goes round the rows'
rectangles rather than under them. After that, `sh_pdraw` writes every row
into a buffer again and compares it with a cache of what the card shows.
Only the changed cells are drawn, as runs of one colour. A selection that
moves draws two lines, a value draws its changed characters, the blink
draws its ten lit cells, and an idle page draws nothing. A cell is drawn
in one pass:

- the glyph offsets are worked out once a run;
- each glyph row is built once into card bytes: on 1bpp an AND and an
  XOR, on CGA straight through a 16-entry nibble table, and for the scale
  a nibble-doubling table;
- the scanlines are walked by addition through the banks;
- on the two-page modes the same bytes are written to both pages.

Mode 0Dh needed no planar path. The shell is white on black there, and
the controller at rest writes a byte to all four planes in one write,
which is what the VGA HUD text's latch trick buys with port writes.

**What it bought** (MartyPC cycles; ms at 4.77 MHz; CGA / Hercules / VGA):

| | before | after |
|---|---|---|
| an arrow on OPTIONS | 878 / 699 / 693 ms, 174 cells | 44 / 36 / 34 ms, 58 cells |
| a value on OPTIONS | 879 / 698 / 693 ms, 174 cells | 16 / 16 / 16 ms, 1 cell |
| an arrow on SETUP | 618 / 524 / 474 ms | 70 / 66 / 54 ms |
| OPTIONS opens | 1,204 / 1,352 / 1,047 ms | 249 / 389 / 226 ms |
| a glyph cell, the putter | 23,124 / 18,323 / 18,194 cycles | 2,498 / 1,783 / 1,686 |

Every page and every state is the old picture pixel for pixel on all
three adapters. The check compared the screenshots outside the view: the
blink's phase and the Hercules raster's edge pixels were left out.

**Not done.** SCR's screens already draw through a path of the same shape
(Wave N8's `nv_put`), and its map redraws two rows on an arrow (63 ms on
CGA, the info panel and the marker with them). Its
viewfinder's hail choice still redraws the paragraph box: the options are
the last lines of a word-wrapped flow, and nothing records where each one
landed. That is the next place for this rule. The glyph routine was not
moved into the spine for all modules to share: that would be a service, an
`RR_ABI` change and spine bytes in every mode, for ~550 bytes in SHL.

**Tested.** `regulusnavkeys` now reads SHL's own counter of cells drawn
round each key. OPTIONS' Down and Up draw 58 cells, a value 1, and an
idle page none. SETUP's Down and Up draw 45. The row went red when a page
was redrawn whole for each key (197 cells for every key), and red again
when a changed row was redrawn whole (29 for a value). The scoped soak of
the Regulus rows then caught one thing: the counter had first been a word
in SHL's image, and `regulusmods` holds a resident module's image to the
one its INIT found. The counter moved to the bss, a pointer to it in the
image, and the soak's 27 rows passed.

## Where it stands now (2026-12-06) - NOT yet verified

A restart of a lost job on the merged tree (`a2ba4fbf3` merges the
integration branch at `06bc2f7ea`). Each failure was traced to its cause
before anything was changed:

- **The fast tier's image gate** failed on a stale on-demand
  `megasetup*.img`. About a hundred soak rows want `build/mega.img` and
  rebuild kern_mega, which leaves an on-demand image older than the kernel
  it was made from. The gate now skips one that is older than the mega
  kernel, as stale (fba2daeeb).
- **`t_regulus_navmod`** ran NAV under unicorn without the direction table
  the drop-outs need, and with no seed that reaches an interception. It now
  passes the table and forces an interception seed (768a23f5b).
- **`regulusmega`**: its Esc reached the POI console rather than the
  flight. It now puts the console away first (768a23f5b). Its panel check
  now prints the panel's serial rather than asserting that the panel is
  open (47468b7a9).
- **`regulussong`'s guest helper** cloned SND at the wrong place; it now
  clones it between services, at `sn_ret` (a0cce7113).
- **The Hercules two-page intermittent** (`regulusexact`'s `hercpage`,
  scene 'NV streak scatter': no lit pixel expected, right after a scene
  that lit 3,079) was **not explained**. It went BAD once, in this
  session's baseline. It then passed 22 times: 7 runs alone and 15 at
  three emulators at once. No cause was found and nothing was changed for
  it. The next sighting should keep the BAD scene's dump.

**`RR_SIMVER` is 11** (e84401817). The spec said 10, but the code had
never been moved from 9. The four `tests/regulus/*.rrc` were regenerated.
`RR_ABI` was not touched.

**F9 in a SYSTEM flight works and replays** (70cd4c983, ba5b41dcf). It had
never saved a system record, for two reasons:

- SHL tested for an enemy byte of 0FFh, which FLT never stores. It now
  tests `FSF_SYS`.
- The head's last two words were at 24 and 26 instead of 26 and 28.

`regulusnavkeys`' CGA leg now flies by keys: M, Down, J, F9. It copies the
file off B:, replays it with `rrnav.play_system`, and finds the map's
choice in it.

**The map's choice is an EVENT** (REGULUS-SPEC 17.14): `EVT_SELECT`, one
byte, the POI. NAV writes it into FLT's ring as a hold-0 entry. FLT's
merge leaves that entry alone, and SHL writes it out as `0, 2, 1, poi`.
`rrsim.py` applies it, and `rrnav.py --selfcheck` has a thirteenth group
for it.

**Combat music when interdicted** (the owner's report, 74d34a0f2). SND
picked its song by the mode row alone, and an interception does not change
the row. SND now keys on the mode row OR `SN_FIGHT`. `SN_FIGHT` is set
while that row's song is the system's and STATE says an enemy is present.
So the sting plays, then combat while the enemy lives, then the system
song, or the jump song in a resumed jump (REGULUS-SPEC 14.3). The extra
work is one compare in SND's poll, nothing in a Skirmish frame, and
`RR_SIMVER` does not move.

- `regulusnavkeys` asserts it on every leg.
- It was verified with FM on `os8088_5150_herc_sb_gla`.
- It goes red with the `or al, SN_FIGHT` taken out.

**The cockpit's start-up flash** (b7a16b2a6). VID's SETUP drew the cockpit
for whatever mode the door entered in, and that mode was the title. The
spine now passes the mode's `RRMF_VSET` in CX, and VID (and VP) draw the
panel only when it is set. This was verified by reading `vid_ph`: it is 0
at the title and set in flight, on CGA, Hercules and VGA. VIDH became 4
bytes smaller (88.95%).

**Red-tested, each assertion group broken on purpose:**

- `regulusnavkeys`:
  - the overlay key;
  - Tab;
  - the spool;
  - the fight music;
  - the map event's write, which makes the replay part ways.
- `reguluscockpit`:
  - the readout's fill;
  - the portraits;
  - the dust;
  - the options save;
  - the HIT lamp.
- `regulusmega`:
  - the recording's version;
  - the flight continuing through the door.

The first portrait break did not go red. A cockpit that drew no face still
differed from the dark panel in 84 pixels of bezel art, which was over the
old floor of 20. The floor is now a tenth of the wells (dbf77ef27).

Two groups were **not** red-tested: `regulusnavkeys`' desktop restore and
`regulusmega`'s F10.

**Off-cost** (`rrbench.py offcost`, area 6, the options off):

- Against the integration head, the one routine that moved is `fl_rec`, by
  +12 cycles a frame. That is the hold-0 guard.
- Against the pre-N6 base `0bb3a97f5`, the frame is cheaper overall:
  - 2,166 cycles cheaper on Hercules;
  - 728 cycles cheaper on CGA;
  - 1,812 cycles cheaper on VGA.

  Eight routines are flagged in that comparison. They are N6's work moved
  between VID routines, for example `vid_hud` into `vid_follow`; none is a
  new cost.

**Door times** (MartyPC, guest seconds):

| machine | first door | later door | return door |
|---|---|---|---|
| 5150 CGA | 10.63 | 1.17 | 3.23 |
| 5150 Hercules | 11.52 | 1.97 | 3.90 |

What each door measures:

- The first door runs from Enter at the window to the title's first frame.
- The later door is the same, after Esc and Enter again.
- The return door has NAV evicted, then runs from the request for SYSTEM to
  SYSTEM's next frame.

The earlier figures (7-8 s, 1.4-2.3 s, 1.6-1.9 s) were taken by a method
the record does not give, so these are not compared with them.

**Not done: NAV's screens in a module of their own**, and with them
S scan in a Skirmish. REGULUS-SPEC 17.20.1 gives the reasons:

- the console and the hails run inside SYSTEM's own tick and frame;
- NAV calls twelve screen entry points;
- the screens name about 160 NAV symbols;
- X2 is 8KB, against a need of about 12KB, and the cache spare is already
  15,264 bytes.

It is a design of its own, best taken with the system generator.

**What the system generator will meet** (nav plan 18.4). Four places assume
KESTREL is the only system:

- `rrnav.play_system` replays against `(KESTREL,)` alone;
- NAV's INIT copies the pack's first record;
- the TEXT part's index is keyed by KESTREL's POI ids;
- `regulusnavkeys`' map and fight legs name KESTREL's places.

**Budget** after this round:

| module | share of its slot |
|---|---|
| spine | 71.5% |
| VIDH | 89.0% |
| VP | 80.1% |
| VIDC | 70.1% |
| NAV | 85.9% |
| SHL | 64.4% |
| SND | 62.0% |
| FLT | 56.4% |

The launch claim is 306KB, and the cache spare is 15,264 bytes (warned).

**The fourteen Regulus rows, three times, three emulators at once**
(`os88test.py soak -k '*regulus*' --marty-jobs 3`):

- Runs 1 and 3: 14 of 14 passed.
- Run 2: 13 of 14. `regulusexact`'s CGA leg had one BAD scene, 'NV phase
  -100', on the glass as well.

That leg then passed twelve times in a row: four rounds of three at once,
against the same build. Like the Hercules scene above, it is a renderer
intermittent, seen once, with no cause found. Both belong to the renderer
work, where the next sighting's dump should go.

**Boot to look** on the CGA 5150 and the VGA XT, by keys: the window, the
title (no cockpit under it), SETUP, a Skirmish, a SYSTEM flight, the map,
and Esc back to a whole desktop.

## 2026-12-06 - Sized for growth: slot M3 and NAV's screens moved (`RR_ABI` 17)

The entry above refused to move NAV's screens. The owner answered the same
day: *"For space: take a look at the plan, I specifically asked for a
design so we were not constantly skipping features and scrimping for
space. Are the renderers really all at 64k? Are they sharing data they
shouldn't?"* So the budgets were reworked rather than squeezed again.

**The sizes** (REGULUS-SPEC 2):

- slot W2 32 -> 44KB and slot V 16 -> 20KB, so no renderer and no video
  module is over the 75% warning line any more;
- a new slot **M3** (20KB), the ninth, added at the end so no other slot's
  number moved;
- the cache rows 64 + 48KB, sized so that every machine keeps at least
  24KB spare (the gate's warning moved from 16 to 24KB).

The launch claim went from 306KB to **358KB**, against the 440KB ceiling.

**The move** (REGULUS-SPEC 17.21). The screens - the keys, the panel, the
hails, the map and the dock screen - are now module **SCR** in slot M3.
What the earlier entry found still held: the screens are not a leaf, and
they run inside SYSTEM's own frame. The design answers each point:

- *Twelve ways in*: SCR's FRAME is a stage of its own in every row with
  NAV, run just before NAV's, so none of those entries is a call any more.
- *About 160 shared symbols*: NAV's equates went into `rrnavq.inc` and the
  arithmetic both draw with into `rrnavm.inc`, shared as source. What
  really crosses the line at run time is ten bytes, the LINK in SCENE: the
  hail held, the map's J and choice, a viewfinder just closed, and the
  viewfinder's planet.
- *The key queue's second reader* moved to slot M3 (`RRMF_KEYM3`).
- *The room*: M3 is a slot of its own, not X2.

The debug block grew a slot word and a slot byte, so every field after
`RRDB_SLOTID` moved. That, and the new slot, is why `RR_ABI` went from 16
to 17. `RR_SIMVER` did not move.

| module | before | after |
|---|---|---|
| NAV (M2, 24KB) | 85.9% | **43.7%** (56.2% with 3KB kept for the system generator) |
| SCR (M3, 20KB) | - | 66.7% |
| VIDH (V, now 20KB) | 89.0% | 71.2% |
| VP | 80.1% | 64.0% |
| R3DK (W2, now 44KB) | 87.0% | 63.3% |
| R3DH | 84.5% | 61.5% |
| R3DP | 84.2% | 61.3% |
| R3DC | 79.2% | 57.6% |

Every module is now under 75%. The tightest machine (a Hercules beside a
colour card) holds 86,864 bytes in the cache and keeps 27,824 spare.

**The owner's two questions, answered from the build:**

- *Are the renderers at 64KB?* No. The largest module, image and bss, is
  R3DK at 28,498 bytes. A segment is 65,536. The largest thing near 64KB
  is cache row 0, at 64,400 of 65,536, and a row is filled first-fit, so
  that is by design.
- *Is anything held twice?*
  - The renderer's tables and models live in each R3D build's own image,
    and a machine loads one R3D build, so they are held once. TABLES holds
    the cockpit ART (6,303 bytes), not R3D's tables.
  - MODELS (16KB) holds the panel TEXT (2,997 bytes at 0) and, from 5,120
    up, the console form's save-under, up to 11KB. It is in use, not
    3KB of 16.
  - The kernel's 8x8 glyphs (512 bytes) are copied into the bss of each
    module that draws text: the video module, SHL, SCR and DBG. With all
    four loaded that is four copies, 2KB, where one would do: 1.5KB more
    than needed.
  - The split itself made one copy: `rrnav.py`'s tables (2,085 bytes), the
    shared arithmetic (845) and R3D's geometry table (54) are in both NAV
    and SCR, about 2.9KB twice in the cache.
  - Slot X1 is 16KB for a DBG of 4,135 bytes, and slot X2 (8KB) has no
    occupant because REC is not built. These are the 20KB to look at
    first if the claim must come down; they were not taken back silently.

**Tested**: the fast tier; `rrbudget`; the fourteen Regulus rows (one,
`regulusmods`, needed SCR in its module list). Red-tested:
`regulusnavkeys` goes red with the map's J taken out of the link. **Not
covered**: no row checks a hail on NAV's message line, before or after the
move - breaking the link's hail word left every row green.

**Not done**: S scan in a Skirmish. A Skirmish could now load SCR into M3
on demand, but what the panel says about a Skirmish's target, and how its
object view is drawn, are not specified.

## 2026-12-06 - The owner's eleven: a round of fixes, and S in a Skirmish (`RR_ABI` 19)

The owner sent a list of eleven things seen while flying. Each one was
reproduced, or measured, before it was changed. Each one that was fixed
got a test, and the test was made to fail on purpose to show it checks
the fix.

**What turned out to be real, and why:**

- **The map's old path stayed on screen (VGA).** The map erases its
  dotted path by drawing it again with XOR. On mode 0Dh, the graphics
  controller's register 3 held a rotate of one with the replace function,
  so the second pass never undid the first.
- **Enter now engages a jump from the map, as J does.**
- **A planet's phase changed at the moment of arrival.** The light was
  worked out from where the ship was being shown, not from where the
  planet is. The fix: the reference (`rrnav.eye_at`) and the guest
  (`nv_bdw`) both use the planet's own place for the light. They use the
  ship's display position only for the jump's destination, and only while
  the jump is on. `rrnav.py --selfcheck` gained a group that flies 40
  routes and checks the phase stays the same.
- **The speed indicator was drawn over a scan after M and M back.** The
  cause was VID's first pass on the second page of a mode that flips.
  That pass replays the leader's old copy of the block, and that copy was
  taken before the form was put back up. So on every other frame it drew
  the speed, energy, frame rate and target fields over the form. It showed
  on VGA and Hercules. CGA has one page, so it never showed there. VID now
  reads the form's flag directly from SCENE in that pass.
- **The first door was slow.** It took 10.9 s on CGA and 12.3 s on
  Hercules. Packing the parts with LZ4 instead of LZB brought it to 8.6 s
  and 9.7 s. The cost is 15.7KB more on a disk that has 228KB free.
  About 2.5 to 2.8 s of the first door is the disk (14 to 17 reads);
  REGULUS-SPEC 7 has the rest of the breakdown.
- **S in a Skirmish now scans the enemy.** It opens the enemy's class in
  the console form, the same form a fight in a system shows.
  - SCR is loaded into M3 only when S is first pressed.
  - Until then, it costs 69 cycles a frame.
  - The first try closed the form on the frame it opened. A Skirmish
    nearly always has a lock or a warning standing, and the old rule
    closed the form on any threat. Now only a NEW threat closes it. This
    change applies in a system too.

**What did not reproduce:** the "nose snap" of a jump started from the
map. On the emulated 5150, the autopilot turns at the ship's own rate:
3.6 degrees a tick at worst, the same as a jump started in the cockpit.
What looked like a snap is that, with the overlay off, the destination's
marker first appears at departure. A marker shown during the spool is
proposed; it is not built.

**A test fixed rather than a bug:** `regulusframe` now compares the
debris field records frame by frame. Two of its own mistakes came to
light while doing that:

- it read a stale event word after a fight that had ended;
- it went on comparing frames after the result screen.

**The renderer intermittent** (`regulusexact`): its harness wrote each new
packet at whatever instruction a pause happened to land on. R3D reads the
packet in two places within a frame: its interlace state before the SEQ
test, and the rest after it. So, by a wall-clock chance, a packet could be
drawn with the previous packet's interlace state. The harness now writes
at the spine's frame end. Varying the number of frames between scenes (2
to 5, both parities) did not make it fail, so a per-page history bug in
R3D is less likely. The intermittent was not reproduced on demand, so
this fix removes a likely cause; it does not prove it was the cause.

## 2026-12-06 - Three more from the owner: the songs, the overlay, RNG (`RR_SIMVER` 12)

**"Accepting a station's hail then selecting LEAVE leaves the station
music playing."** This was not reproduced. SND's song was traced service
by service through the hail, LEAVE, REQUEST DOCKING and the dock screen's
Esc on four machines (5150 CGA speaker, Hercules with and without an
AdLib, XT VGA with a Sound Blaster). Each time it played `system`,
`station`, `system` as it should. The trace found a relative of the bug
instead: a SYSTEM flight started with `combat` for about 10 seconds. The
song depends on two things, the mode and whether an enemy is present, but
SND only looked at the enemy every 31 services, and when the music sleeps
that is about 10 s. Now both inputs are compared on every service. No exit
has anything to undo, because the song is worked out again from the state
it lands in. REGULUS-SPEC 14.3 now has one table of the song for every
state.

**"When coming out of subspace, turn subspace nav mode off."** Every
drop-out (an arrival, an interception and an abort) now turns the overlay
off and keeps the selection. It is a flag in the simulation's NAV block,
so `rrnav.py` changed first, `RR_SIMVER` went to 12 and the four
recordings were made again (only their version byte moved). One knock-on
was found by the test: Tab needs the overlay, so after an arrival N comes
first.

**"When approaching a station have RNG be to the station."** The
instruments now pick one contact in order: the enemy, else the area's
station, else NAV's selection (direction only). FLT publishes the station
with a new flag, `RRSIF_LOCAL` (`RR_ABI` 19); VID only had to draw RNG
under that flag. The range is the same word the DOCK prompt tests, so the
two agree. The target portrait stays dark, because a station is not a
target. Tested by keys on CGA and VGA: at HIGHDOCK RNG read 5102 hu (2.6
km) and counted down under thrust; in an interception the contact was the
enemy's; after the kill (in open space) RNG went dark.

Each of the three was broken on purpose and the row went red.

## 2026-12-06 - Stage 1 of the galaxy: a system from a seed (G1, G2, G3)

**The user story:** SETUP's area row has a third value, `SYS 1234`. Type
four hex digits (or press R), press Enter, and you fly a system nobody
wrote: its star, planets, stations, belts, beacons and gates, with names,
a map, hails, scans and fights, all from sixteen bits.

**G1, the generator in NAV.** `tools/rrgal.py` was written first (G0) and
is normative, so the work was to make 8086 code produce its bytes exactly.
`apps/regulus/rrgen.inc` is 3,004 bytes, and its rule tables (919 bytes)
are emitted by `rrgal.py --emit`, so the two cannot drift apart. NAV's
`SELFTEST` verb became the generator's host door, which let
`t_regulus_genmod` call the assembled code under unicorn and compare
**2,051 records** across all eight tiers. Along the way:

- NAV's zone helpers were reshaped so the generator could share them:
  `nv_zone` now returns the zone's index, and `nv_zring` compares squares
  (`r0^2 <= n < (r1+1)^2`) instead of taking a root. The host did not
  move.
- The spec said the FARGATE's bearing was drawn only sometimes; `rrgal`
  always draws it. The spec was corrected to match (rrgal is the truth).

An exhaustive search of 8 x 65,536 contexts found that no seed ever
reaches the fallback layout and that five attempts is the most any seed
takes, so the fallback is tested by forcing the attempt limit to 1.

**Measured, not predicted.** `rrgal` priced the worst generation at 303k
cycles (64 ms). MartyPC's cycle counter at `rg_gen` and at its return
says **341k for 1234h and 980k (205 ms) for F2F4h**, tier 1's deepest
refusal seed. The model is about 2.2x low because it prices the
arithmetic, not the addressing. The pause is paid once, at the door, and
was accepted. The `JT_DROP` risk was measured as well: 17 of 21,298
arrivals need a catch-up tick, and that tick is cheaper than ordinary
drop-out ticks. Nothing was changed for it.

**G2, SETUP's row.** SHL keeps the seed in its bss. One bug: the key
handler was given the row number in AL instead of the key, because
another path had overwritten it. `regulus-gen-setup` drives the row by
keys on CGA, Hercules and VGA and checks the record byte for byte.

**G3, text and recordings.** A generated POI has no authored text. The
TEXT part now carries `rrgal`'s templates (`TK_TPL`, 1,458 bytes; the part
is 4,455 of its 4,608). SCR's `nv_texp` (711 bytes) expands one into the
last 192 bytes of MODELS' loader room, which is free once the door has
read the part. Then the first look found that **a generated station's hail
was empty**: KESTREL's hails are authored per station. So the hail became
a template too, `{NAME} CONTROL`, with the same two options every station
offers. Two expander bugs were found only by comparing against `rrgal`: a
`movsb` read from DS where the text is in ES, and a skip loop that
clobbered the word index.

A recording made in a generated system carries its record, so
`rrnav.play_system` replays it without the generator and *then*
regenerates the record to check it. A doctored record is refused.
`tests/regulus/gen-1234-s11.rrc` is the shipped example.
`regulus-gen-replay` flies TERUS by keys: hail, dock, scans compared with
`rrgal.py panel`, the map's J, F9, the host's replay, and a fight with its
music.

**The final pass caught a test, not the game.** The Regulus soak union
(18 rows) failed one row: `regulus-gen-replay`. TERUS's map jump had been
INTERCEPTED. Whether that happens depends on the tick the keys land on,
and a generated system is allowed to intercept. The look boots showed the
same thing in ALDOR on CGA and in NETEL and ULMITEL on Hercules. The
fight leg assumed it started calm. Now it accepts an interception that
has already happened as its fight. That branch was run once by forcing
the interception, then the row and `regulusnavkeys` (which shares the
helper) passed again.

**Pictures:** the look boots (`regulusgen.py use` on three seeds and
three adapters) are the source of this entry's screenshots: TERUS's hail
on VGA, NETEL's sparse map and ALDOR's fourteen-POI one.

**What it cost:** NAV 60.6%, SCR 71.9%, SHL 65.3%. Skirmish frames ran
no new code (`rrbench.py offcost`). `GENVER` is still 1, and stage 1
bumped neither `RR_ABI` (20 when it began, 21 after the entry below)
nor `RR_SIMVER` (12). One sim fix rode along as its own commit: the grace that skips
two decision points was set at EVERY drop-out, so every jump after the
first lost its first two chances of an interception (4 in 44 measured,
about 13 designed). Now only an interception or an abort earns it
(`RR_SIMVER` 14, the recordings regenerated); KESTREL then intercepts 12
jumps in 60 and generated systems 60 in 400. kern_mega was checked by reading the code, not by
running it (REGULUS-SPEC 18.14).

## 2026-12-06 - NAV's tones, and a piece for the wormspace lane (`RR_ABI` 21)

N6 owed "SND's four effects": NAV refused with a note on the message line
and one flat 220 Hz tone it played itself, whatever the reason. The
owner's brief: a tone of its own for each of NO DESTINATION, DRIVE
JAMMED, DRIVE CHARGING and ALREADY THERE, speaker and FM; fewer sounds
rather than more; nothing that repeats every tick.

**Where the event comes from was the design question.** A refusal is
not in the simulation - it is a key NAV turned down - so SND cannot read
it off STATE, and putting it there would move `RR_SIMVER` and every
recording for a sound. So NAV's one tone call became a CUE: at the same
place, `nv_nput`, NAV hands the refusal code to a new spine service,
`RRSV_SNDCUE`, which writes it into SND's control block (its pad byte,
now `RRSNC_CUE`) and wakes SND. That is two lines of NAV changed and two
dead equates removed, and the ABI went to 21. Everything else NAV does
that deserved a sound, SND works out for itself from the NAV block it
could already read: the mode byte going AREA to SPOOL is the drive
spooling, SPOOL to AREA is the spool given up, SPOOL to JUMP the
departure. The selection moving (Tab) gets a short tick, at most one
every quarter-second, so a sweep through a cluster is one tick, not one
per point.

**What was left silent**, on purpose: the overlay on and off, the docking
offer (it flickers at its threshold, so a tone would chatter), the map,
panel and dock screens opening (the screen changing is the answer), and
the arrival, interception and hail, which have their stings. The
departure has a sound only on the speaker. On the chip the `jump` song
starting IS the departure, and the speaker's JUMP mode plays no music, so
there it borrows the existing whoosh effect.

**The tones themselves** are data in `sfx.rrs`, in E minor like the
system songs: a falling fourth for "no destination" and the rising
answer for "already there", two quick pips for "charging", the alarm's
klaxon patch warbled low for "jammed", an arpeggio up and down for the
spool. The first spool used the jump's whoosh patch on an exponential
slide; listened to as a WAV, it rang for nearly two seconds and walked
through tritones, so it became the drive patch on plain arpeggio steps.
Rendering the speaker's selection tick showed silence. That turned out
to be the renderer starting an effect before the first service rather
than inside it, which `rrsong.py` now does as the module does.

**The lane piece.** Phase 3's wormspace lane will want music for its 3
to 8 seconds, ending in the arrival sting. `lane` is written now and
played by nothing yet: `jump`'s five voices and tempo, four bars of
climb (bass E G A B, lead G4 to G5) and then a B7 bar that loops, so
wherever the lane ends, `arrive`'s E minor resolves it. `jump` itself,
which the owner likes, is untouched.

**Measured** (MartyPC, the Hercules 5150 twins). The idle service point
costs what it did: 0.195% of the machine with the AdLib, 0.188% on the
speaker, against 0.18% and 0.17% before, inside the run-to-run spread.
Outside the NAV modes the new code is one compare a service. In a NAV
mode, SND's look at the block is 212 cycles at each new simulation tick.
`lane` costs 1.88% on the chip and 0.73% on the speaker, `jump`'s class,
and over the 1% budget as every song but `system` is. SND is at 68.9% of
its slot (was 62.3%). The game's own
`rrsongguest.py modes` check fails six or seven of its checks, the
same ones, at this branch's base too: a poked `SYSTEM` reads `title`.
It is not a row and nothing runs it. It is recorded here rather
than fixed.

**Tested by keys** on a 5150 CGA (speaker) and a Hercules with an
AdLib. From SETUP to a system, every refusal raises its own effect; the
selection, the spool, the spool given up and the departure sound too.
The jam is forced by poking NAV's jam counter. Broken on purpose: with
the cue's index off by one in SND, the guest test failed on all four
refusals (NO DESTINATION heard as JAMMED, and so on).

## 2026-12-06 - The debris field on the scanner, the station's name, and the scenes measured (`RR_ABI` 22)

**The field as a contact.** After a kill in open space RNG used to go
dark, even though the wreckage was right ahead. Now the contact rule has
a third source: the enemy, else the station, else the DEBRIS FIELD
(thing 0). FLT publishes it with `RRSIF_FIELD` through the copy it
already used for the station. The two records keep their range at the
same offset from their position, so one copy serves both, and the
assembler checks that. FLT gained 16 bytes. VID's change is one flag
added to an immediate (0 bytes), and NAV stops putting its selection dot
over a field (+7). A Skirmish with the enemy alive never reaches the new
branch.

**The well names the contact.** The owner said yes to the TGT well
showing the station's name. The name comes from the block VID already
copies: NAV writes it, space-padded, from the system record (`RRSI_LNAME`,
the enemy's shield and hull words, which are zero with no enemy). That
means generated systems' names work too. Under a field the well says
DEBRIS. The text field grew from 7 to 8 cells, because a name can be 8
characters (SPEC 18.6).

**The bug that took the afternoon.** The first build froze on the first
frame of any jump. The game sat in JUMP mode with its clock stopped, and
the CPU ran through zeroed memory two bytes at a time. Bisecting by
module (NAV reverted: still frozen; VID reverted: fine) put it in VID's
text formatter. The shared tail `.c7` had been changed from `mov cx, 7` to
`dec cx` so the new 8-cell name could share it. But RNG's "------" also
jumps to `.c7`, with CX never set, so `rep movsb` copied about 64KB across
VID's segment. It happens only on a frame with no contact at all: none in
a Skirmish, none at a station, but every jump. Two bytes put it right.

**Checked by keys.** `reguluscockpit`'s new contact leg runs on CGA, a
lone Hercules and mode 0Dh. At HIGHDOCK it spawns a gunship, pins its hull
at 1 and kills it with the player's own fire, then checks that the station
still wins. It jumps to MERIDIAN and kills a second one: the field is the
contact, the well reads DEBRIS on every page, a turn moves the dot to the
same place on each page, and backing off makes RNG count up. Two breakages
were made on purpose: without VID's flag RNG went dark, and without NAV's
name the well read eight NULs. Both turned the row red.

**The interception rate** (the owner asked whether it feels too low).
On the guest, by keys, from a fresh KESTREL start: HIGHDOCK to every POI
and back, twice, 44 jumps. There were 4 interceptions. The reference,
stepped beside the guest from the same frame, agreed on every jump,
including the exact rolls. So the rule is wrong in both, not in one. The
jump's GRACE (two decision points skipped "after a drop-out, so a fight
is never followed at once by another") is set on every drop-out,
including an ARRIVAL. Nothing clears it at departure, so every jump after
the first loses its first two decisions. 43 of the 44 jumps flew with
grace 2. Short routes then have no decision left, and the map's RISK
figure (which ignores grace) overstates every route. Expected over those
jumps: 5.1 with grace as flown, 13.4 as designed. That is 2.3 against 6.1
in twenty jumps. The fix belongs to the generator's agent and was handed
over as a description.

**The scenes, measured.** The nav plan's bad scenes are now one
host-stepped script with seven stages (`rrbench.py scenes`). The guest's
blocks equal the reference's on every frame on all three machines. The
viewfinder runs free, because PANEL has no tick. The result is plain:
every scene except the turning viewfinder is over its budget at the worst
tenth on every adapter. The worst is a fight in front of a planet at the
destination ceiling: 776k cycles on Hercules, 6.6 frames a second. Three
things look like waste before any lever is pulled:

- the viewfinder's first frame on Hercules costs 2.8 million cycles;
- NAV's FRAME costs 27-79k where 8-17k was predicted;
- VGA's HUD costs three to five times Hercules'.

The levers are listed in SPEC 17.9.3. None was pulled.

**Not tested here**: kern_mega, the two-card Hercules (not in the
bench), real hardware. Videos of the kill, the field and two rolls were
made at the guest's own frame cadence for the owner's look and are not
committed.

## 2026-12-06 - The props built in: KESTREL's belt, gate, beacon and refinery (`RR_ABI` 23, `RR_SIMVER` 13)

Until today a POI whose model was a prop drew as R3D's station: the
fourteen props of docs/plans/completed/REGULUS-PROPS.md were authored and proved but
not shipped. Wave N7's half that remained was the pipeline, and it is three
pieces (REGULUS-SPEC 11.6, 12.11).

**One part, read at the door.** `rrmodel.py props` packs every prop into a
PROPS part: a header, a directory (id, offset, length, class, radius, bump)
and the blobs, 8,162 bytes (5,535 packed). The spine reads it into MODELS
beside the panel TEXT, through a segment `OSAPI_SEG` derives rather than a
segment value with a number added (a selector on kern_mega). MODELS went
from 16KB to 28KB and the launch claim from 358KB to 370KB; the 360KB disk
from 204 free clusters to 197. `rrbudget.py` checks the part.

**One guest slot in R3D.** A kilobyte of bss in all four builds. The first
frame that draws a prop copies its blob there and converts it the way INIT
converts R3D's own models; after that it draws by the same paths as every
model. rrexact draws 29 prop scenes exactly on all four raster cores.

**Measured, and a defect the measurement found.** The first run of the
navigation bench over KESTREL's props showed R3D loading the prop on EVERY
frame: xform was 85k cycles where it should have been 25k. The flight's
packet has an empty object 0 (model 0FFh) before the prop, and the loader
cleared the slot's id before it checked the directory, so the empty object
undid each load. The id is now cleared only once the copy starts. Two new
rrexact scenes (the empty object first, and a held prop after a refused
id) were red before the fix and green after it. Fixed, a load costs ONE
frame 60 to 75k cycles. It lands on the frame after the arrival, which
goes over the 318k budget on CGA and VGA. That is a dropped frame at an
arrival, not a frame rate.

**What you bump is what you see** (`RR_SIMVER` 13). Every prop's bump is
now its own, from its drawn radius. The beacon was drawn at 210 hu and
bumped at 80; it is now enlarged by a quarter and bumps at 260. The
lanegate bumps as a ring: none through the aperture, a bump on the frame,
and `EV2_GATE` raised while you are inside it. The gate was turned so its
way through lies along the world's x. On the guest, in lockstep with
rrsim, the fighter flew through it at full throttle: six frames of
`EV2_GATE` and no bump. KESTREL's second station, REFINERY, now draws as
the refinery.

**A look pass**, with before and after sheets:

- the spindle's arms now root at its core;
- the beacon has a red lamp, which stays coloured on CGA;
- the lancer gained a hump, so it has a body seen from the side;
- the bastion's near turrets dropped a row, so its worst CGA pose is the
  station's 160k.

Making the props part showed one more fault. rrmodel accepted a
"separating" plane that contained BOTH of two coplanar flat hulls, which
was the lanegate's far level. It is refused now, and only the lanegate's
bytes changed.

**Tested.** A new soak row, `regulusprops` (CGA, 40 s), flies to the four
prop POIs by Tab and J in lockstep with the reference, flies through the
gate, and replays twelve of the flight's own packets through rrexact. Five
breaks each turned it red:

- the slot-clearing bug: "loaded 9 / 178 / 125 / 121 times";
- NAV's per-model bump table: the blocks differ at the belt's arrival;
- REFINERY's model put back to the station: "no frame names refinery";
- the ring forced to bump: the blocks differ in the passage;
- R3D converting level 0 three times: 12 replayed packets BAD.

The bench's per-scene table is in REGULUS-SPEC 11.6. Every mean is under
budget. The worst tenths of the near scenes and the gate's are over on CGA
and VGA, as the built-in station's dock scale already was.

## 2026-12-06 - Stage 2 begins: a galaxy from a seed, and NEW RUN (G4, `RR_ABI` 25)

**The user story.** On the title, N opens a page that says `NEW RUN` and
`GALAXY < 2A17 >`. Type four hex digits or press R, press Enter, and you
are at a station in the home system of a galaxy of up to 32 nodes, which
`rrgal.py` can also make from the same seed. The galaxy is not on screen
yet; G5's map shows it.

**Spec first.** REGULUS-SPEC 18.17 was written before the code. It covers
the RUN block field by field, how the guest does the reference's wide
arithmetic exactly, the NEW RUN flow and the debugger's new key.
`rrgal.py` gained `new_run(gseed)`, which returns the block's bytes as NAV
leaves them and the home record, plus a `newrun` command. It also gained
two layout changes: `run_resv` became `run_gal` (count, home, REGULUS,
attempts), and a 512-byte `run_work` field holds the generator's scratch.
The block went from 1,178 to 1,690 of its 1,728 bytes.

**The galaxy in NAV.** `rrgalg.inc` (about 2.9 KB) sits beside `rrgen.inc`
and follows `rrgal.galaxy` one draw at a time: cells, nodes, Prim's tree,
the extra lanes, sectors, refusals that keep the stream going, then names.
Three places needed care to stay exact without 64-bit products:

- the "no node within 6 of a lane" test is done as `Ex^2 + Ey^2 < 36 ll^2`,
  with an early exit that keeps the squares inside 32 bits;
- the extra lanes' candidates are sorted in bands of squared length small
  enough for `run_stage`, and a band that overflows is halved. The test
  lowers the capacity to 5 and gets the same galaxies;
- a node's system is `rrgen` with a context: the tier is the node's
  column, the faction is its sector's, the star takes the node's name, and
  there is one gate per lane at the lane's bearing on the map, sorted and
  fanned as 18.4 says. SETUP's standalone `SYS` path is byte for byte what
  it was, so GENVER stays 1.

One bug on the way. A rewrite of the distance routine for speed left
AH holding the sign of the first difference before the second, so `dy`
was wrong whenever `dx` was negative. The comparison against rrgal caught
it at once ("bad 4"). That is also the red test this row would give if
it broke again.

**The key.** The owner made F10 the run's SAVE NOW (plan 13.5). The
debugger moved to **Shift+F10**: a chord every PC keyboard sends, the
83-key XT's included, and Shift is not a flight key. The spine drops plain
F10 until G7 builds the save. `regulusmega.py` (Bochs) presses the chord now.

**Measured.** On MartyPC, NEW RUN C0DEh (two attempts) costs 6,448,334
cycles, **1.35 s** on a 4.77 MHz 8088. It is the same on CGA, Hercules and
VGA, paid once, between the page's Enter and the first flight frame. The
plan predicted 0.19 s for the galaxy, so the real cost is about seven
times that. rrgal's cost model priced the decisions, not the 32-bit
arithmetic around them. The profile is flat: no routine takes more than a
quarter. A faster galaxy needs a different algorithm, so it is left as a
known cost of starting a run (SPEC 18.18). NAV is 72.5% of its slot and
SHL 66.4%.

**Tested** (observations, not intentions):

- `regulus-gal-exact` (unicorn, 12 s): 28 galaxies (16 spread, 12 that
  are refused by degree, refused by hops or need three attempts). The
  block and the home record equal `new_run`, and all 441 node systems equal
  `node_context`'s. It also runs the band arm, INIT plus one TICK making
  the run once, and a red arm with a doctored faction table.
- `regulus-run-new` (MartyPC, 39 s): N, Enter, the block and home record
  equal rrgal for 2A17h; plain F10 loads nothing; Shift+F10 loads DBG and
  unloads it; C0DEh typed, measured and equal; the slots empty after. All
  on CGA, Hercules and VGA.
- The merge with the props wave (RR_ABI 23, RR_SIMVER 15) left all five
  recordings byte-identical when regenerated.

**Not done** (G5 to G7): the map, `G`, choosing a gate, the lane,
arrival, the save, CONTINUE, death, REGULUS. A run's gates still say
`GATE NOT YET AVAILABLE`, and Esc from a run goes to SETUP as any flight's
does.

## 2026-12-06 - Wave N8, first part: three waste items and a bench that lost a verb

17.9.3's seven scenes left three numbers that looked wrong before any
design lever: a viewfinder that took 2.8 million cycles to open on
Hercules, NAV's frame at 27 to 79k against 8 to 17k predicted, and VGA's
HUD at three to five times Hercules'. This pass looked at each one
(REGULUS-SPEC 17.9.4). It pulled no lever and changed no rule: the
guest's blocks equal the reference's every frame.

**The bench first.** The sound verb runs inside other verbs: the sound is
polled from inside R3D's draw and from inside SCR's whole-screen draw.
The bench kept one open stage, so that inner verb closed the outer one.
R3D vanished from the columns in half of E's frames. The same thing hid
the viewfinder's cost: its breakpoints were armed late, and SCR's stage
was closed by the first sound poll. The clock is now a stack. Each verb
is matched to its own return by the stack pointer, and a stage counts
only its own cycles.

**The viewfinder.** With the clock fixed, the opening frame is SCR's,
on every card: 1.5 to 2.5 million cycles to put the whole view down. It
is about 1,500 rectangle puts. Each one did three things on every row:

- decided again what kind of row it was;
- worked out the row's address with a multiply;
- kept a dozen words of state in memory.

Then it did the whole thing again for the second page. Now a put chooses
its row routine once and walks the card's banks by addition, in
registers. The second page is a copy of the first: in words on
Hercules, and in VGA's write mode 1, where one byte read and written
moves all four planes. One thing measured against the plan: the first
version copied only on VGA. On Hercules, drawing the page twice was
assumed cheaper than copying card to card, and the run said otherwise.
The opening frame went from 2.78M to 1.60M on Hercules, 1.69M to 1.38M
on CGA and 2.62M to 1.51M on VGA. The cards were dumped after the
opening and compared byte for byte, before and after, outside the
turning model: they are equal except the range readout's last digit,
which is the distance at a moment that moves with the frame's cost.

**NAV's frame.** Two square roots a frame, on inputs that only change
in a jump. NAV now remembers the last two vectors it made unit length,
and their answers. The square root itself was a 16-round bit loop of
about 4,600 cycles; it is now Newton's method from above, at most six
divides. It was checked against Python's `isqrt` over every square's
neighbours, the 32-bit edges and 300,000 random numbers. NAV's frame
with the overlay off went from 27-31k to 14-18k. Its tick in a jump went
from 23k to 17k. What is left is the marks and the frame's own
transforms, which is work, not waste.

**VGA's HUD.** Text went on the card one plane at a time: four passes of
eight rows for every glyph. It now goes on with one write a row. The
ink is in set/reset and the paper in the latches, loaded from a byte
past the last page, and the glyph's row is the bit mask. The portrait
blit and the bars lost their per-row multiplies too. VGA's HUD in a
fight went from 56k to 16k at the worst tenth, level with Hercules'.

**Bytes.** About 460 bytes of code and 46 of bss across three modules.
The tightest machine keeps 18,832 bytes of cache spare.

**Not taken, and why.** The frame S is pressed in costs 591k on
Hercules. The cause is R3D's first frame of the REFINERY prop: its
guest-slot conversion is ~325k there, far more than the 60-75k measured
at an arrival. Moving it earlier needs the model's id before any packet
names it, which is an ABI step and the props work's to take. The
viewfinder's opening is still over a million cycles: drawing less than
the whole view at once would be a design change, not a fix.

**Tested.** The seven-scene bench on all three machines, before
(`adda96210`) and after; the card dumps above; the Regulus soak rows
that reach SCR, NAV and VP.

## 2026-12-06 - The galaxy map, and the gate's choice (G5, `RR_ABI` 27)

G4 made a galaxy and put you in it. G5 lets you see it. G opens the
galaxy map anywhere in a run's flight, out of a fight: every node and
every lane from the start, the fog's scans (the system you are in, the
ones a lane away, the ones you have visited), REGULUS always named, and
the run's seed on the top line, so a run can be shared by its seed
(REGULUS-SPEC 18.19). At a LANEGATE the same map opens in its CHOOSING
form. The arrows pick a neighbour, Enter makes the choice, Esc stays.

**Decisions for the owner, made in the wave.** No new mode: the looking
form is the MAP mode with a flag, and the choosing form is the DOCK mode
at a gate, where 17.10's placeholder used to say "not yet". Both ways into
a gate open it: the offer's Enter inside 300 m, and flying through the
ring. Tab steps through the candidates, beside the arrows. The plan's
right-hand list of known systems on Hercules was not built; the
selection's three info lines sit under the map on every card. VGA keeps
the system map's colours rather than the plan's tier colours.

**Where the choice goes.** G5 stops at the choice: G6 flies the lane, in
parallel. Enter in the choosing form puts the node in the screens' link,
and NAV's next tick takes it. The tick writes the node into a new byte
of NAV's block (`lane`) and an `EVT_LANE` record into the input ring, so
a recording replays the choice, and it says LANE NOT YET OPEN. G6's tick
reads that byte instead of saying the note. The gate's scan in a run now
names its lane, as DEST and SECS.

**The arithmetic is checked off the glass.** The map's text and keys are
`rrgal.py`'s: `node_info`, and the new `gmap_top`, `gmap_step` and
`gmap_start`. The host row (`regulus-gal-mapx`) runs SCR's own routines
under unicorn. It stubs out the drawing and reads each line as it is
handed to the text routine. Over 12 galaxies and five run states each,
12,196 cases (every key from every node, both forms) equal the
reference. Its two red arms, a doctored arrow score and a doctored
lane-to-seconds divisor, go red.

**What the keys row found.** `regulus-gal-map` drives it all by keys on
CGA, Hercules and VGA. It found three things the host row could not:

- **The note vanished.** SHL empties the message line on a flying mode's
  first frame, after NAV has spoken. A note said on that frame was never
  seen. GO now waits one frame before it puts the choice in the link.
- **The Makefile did not know the new file.** SCR's rule listed its
  includes, and `rrgmap.inc` was not among them. A change to the map
  alone rebuilt nothing. The first "break it on purpose" stayed green for
  exactly that reason.
- **Getting to a gate by keys is a dice roll.** An interception's draw
  lands on whatever tick the keys do. The row stands the home system's
  dangers down with a poke, because it is about the map, not a fight.

**The Hercules title glitch** reported before this wave ("STEM ALDOR" on
the system map) is not the game's. Hercules VRAM holds the whole title
and the CRTC is IBM's standard set. MartyPC's capture of a Hercules
screen starts 16 pixels in, so the first two characters are cropped. The
G5 pictures of Hercules are rendered from VRAM for that reason.

**GENERATING...** goes over NEW RUN's hint line before the run is made.
A breakpoint inside the generator found the flight's cockpit already on
the glass, empty: the cockpit is drawn before NAV makes the galaxy. So
the line covers the mode change, and the 0.9 to 1.35 s of generation
shows an empty cockpit. Moving the generation ahead of the cockpit is a
change in the spine's order, left for the owner.

**Measured.** The map's opening is drawn once on page 0 and copied to
page 1, as N8 does for the viewfinder. It costs 452 ms on CGA, 885 ms on
Hercules and 468 ms on VGA. An arrow costs about 10 to 12 ms before its
three info lines. Both pages read back from VRAM equal after every step.
SCR grew by about 4.4 KB to 18,237 bytes. That is 89% of its old 20 KB
slot, at the edge of `rrbudget`'s failure line, so slot M3 is 28 KB now
(63.6%) and the launch claim 378 KB.

**Tested.** `regulus-gal-mapx` and `regulus-gal-map` (both red on
purpose), the regenerated recordings, `t_regulus_sim`,
`t_regulus_budget`, the rrgal and rrnav selfchecks. **Not tested:** the
transit itself (G6's), and a real 5150. Every number above is MartyPC's.

## 2026-12-06 - The lane, and the system made while you fly it (G6, `RR_ABI` 28)

G5 let you choose a neighbour at a gate. G6 takes you there. GO starts a
LANE: a transit of 3 to 8 seconds by the lane's length, through a tunnel
of squares that bends a little and straightens before the end, with the
`lane` song. There is no abort. You come out at the destination's gate,
with that gate behind you and the sun ahead, the overlay off. That
system did not exist when you left: NAV made it during the lane
(REGULUS-SPEC 18.20).

**The system is made in slices.** A system costs the generator 13,000
to 55,000 instructions on the 8088, too much for one tick. So the
generator became a coroutine without being rewritten. Three of its loops
call `rg_yield`. When the tick's budget runs out, `rg_yield` copies the
generator's stack (return addresses and registers) into the run block
and returns to the tick. The next lane tick copies the stack back and
returns into the generator. This works because the generator keeps no
stack address anywhere, and it takes DS and ES from the tick, so a
block that moved between ticks is harmless. Over 223 systems of eight
galaxies the slowest is made in 74 ticks of the shortest lane's 109. In
the real lanes it was done by tick 55 to 64. No lane has ever reached
its end with the system unmade.

**The tunnel is a marker packet.** NAV writes squares and a glare into
the packet the renderer already draws (17.9's markers), so R3D draws the
tunnel without a line of new code. `rrgal.lane_packet` is the reference.
The tunnel's frames cost 156 to 246 thousand cycles on average and at
most 306 thousand, inside the frame budget on every adapter while the
system is being made: 19 to 31 frames a second.

**The recording carries the new system.** An arrival replaces the whole
system record, and a replay must not need the generator. So the arrival
puts the record in the recording as `EVT_SYSREC` parts, and F9 writes
them. A saved segment can hold only one arrival. A second lane in the
same segment marks it LOST until the next fresh segment begins.

**What the keys row found.** `regulus-lane` flies three lanes on CGA,
Hercules and VGA and saves after each one. The second save would not
replay. FLT starts a fresh segment of the recording in its tick, after
NAV's, so the segment's start state held NAV's block one tick late, and
the replay ran a tick ahead. This was older than the lane. Segments
without a lane only got away with it because nothing in NAV's block had
changed in that tick. NAV now keeps its block as the tick began and
writes it into the start state after FLT has begun the segment.

**The join with G5.** G6 was built in parallel with G5, behind a
placeholder way in: the host poked the link, and a TEMPORARY rule let
you enter a lane by flying through a gate's ring. G5's choosing form
landed first. At the merge the temporary rule went. NAV's tick now
takes G5's choice from the link, and the NAV block's `lane` byte holds
the destination through the lane. G5's pad byte became `llen`. G5's
LANE NOT YET OPEN is gone. After an arrival, G opens the map on the new
node, with JUMPS counting it and the old node drawn as visited. The keys
row checks that.

**Space.** NAV grew by 1,608 bytes, and slot M2 grew from 24 to 32 KB
(the owner: "do not scrimp"). NAV is 60% of the new slot, and the launch
claim is 386 KB. NAV lives in the module cache, so the cache's spare
room on the tightest machine fell from 12.5 KB to 10.7 KB. That room is
for the modules still to come. When it runs out, a module that does not
fit is read off the floppy mid-game, through the return door.

**Not done, and why.** The GENERATING... line on NEW RUN still covers
only the mode change, not the galaxy's generation, which runs in NAV's
first tick after the cockpit is drawn. Fixing that means deferring the
generation a tick, which changes the reference simulation. That is not
small, so it is left for the owner, as G5 left it.

**Tested.** `regulus-lane-exact` (host, unicorn, red on purpose twice),
`regulus-lane` (MartyPC on three adapters, red on purpose),
`regulus-gal-map` through a real GO, `t_regulus_sim` with a three-lane
recording, and `rrexact`'s 27 tunnel packets on all four renderers.
**Not tested:** a real 5150, and kern_mega's disks (the lane adds no
segment arithmetic, but no row has run it there). Every number above is
MartyPC's or unicorn's.

## 2026-12-06 - Death, the save and CONTINUE (G7, `RR_ABI` 29)

Until G7 a run lived only as long as the window did. Now it is a file:
`SYSTEM\APPDATA\REGULUS.RUN` on the game's own disk, 172 bytes, one
sector (REGULUS-SPEC 18.22). The title gains its RUN row, `C CONTINUE   N
NEW RUN`, and under it one line of fact: the saved run's galaxy, where it
is and its lanes, or why there is nothing to continue. Esc in a run saves
it and goes to the title. F10 saves it in flight. Death and REGULUS end
the run in the file instead of deleting it, and pay a currency, MERIT.

**The owner's decisions it follows** (galaxy plan 13.4, 13.5): death
does not delete the save; save-now is F10, and F9 stays the recording's.
The brief added: one format version and no legacy reader, a fence on
every byte read, and CONTINUE greyed with the reason - "grey a fact, never
a guess".

**What the file holds.** A header (magic, version, state, size), the
name of the node the run is at, so the title can say where without making
the galaxy, the META store, the RUN block up to the galaxy cache, and a
checksum. The galaxy itself is never saved: it is regenerated from its
seed, as NEW RUN makes it, so a save is a seed and the run's own few
bytes.

**Decisions taken for the owner in the wave.**

- **The award** is `10 x systems visited + 5 x lanes + 3 x kills + 100
  for REGULUS`, saturating at 65,535. Each weight is one constant in
  `rrgal.py` and one in `rrabi.inc`. What MERIT buys is Phase 6's.
- **No META screen.** The plan's stub "THE PILOTS' MEMORIAL" was not
  built: RESULT's second line ends `MERIT +41`, and the store keeps runs,
  deaths, wins and the two bests for whatever Phase 6 shows.
- **The spine keeps bytes, SHL keeps meaning.** The spine owns the record
  and the file. SHL decides what a run's end is worth and hands the spine
  the new META. The first text had the award in the spine; it moved
  before any code depended on it.
- **CONTINUE gives a fresh ship.** It restores the galaxy, the node, the
  visited systems (so they keep their scan), kills, lanes and the clock,
  and starts you at that system's station. The hull and the ship's class
  are not saved yet: `run_ship` is G6's copy, and nothing applies it.
- **The run's clock and kills are SHL's,** counted in its own frame,
  because NAV's tick belongs to G6 this week. A kill is the packet's
  `FEV_E_DEAD`, ORed over every tick since the last frame, so none is
  missed. Neither is in the start state or a CRC: replay is untouched and
  `RR_SIMVER` stays 17.
- **F10 is not taken on the maps or in the dock**: SCR owns the keys
  there. Fly out first.

**The fence, on both sides.** `rrgal.load_save` is the reference and the
spine's `rr_rfence` is held to it under unicorn: 36 good records, every
single-bit flip of three of them (4,128) and twelve fields made wrong with
the checksum made good again, so the FIELD is what refuses. A refused
file is "no run": `SAVED RUN REFUSED` on the title, CONTINUE greyed, and
the next save replaces it. On the guest, the keys row flips one byte of
the real file on a scratch copy of B: and boots it.

**What the keys row found.** The host row passed first time. The guest
row did not: RESULT said `GALAXY 0000  JUMPS 21845`. `sh_rlines` read the
run through whatever ES the drawing before it had left. It loads STATE
itself now, and the host row calls it with ES zero so it would see the
same defect. The row also caught its own older rows out: NEW RUN's block
check compared the clock, which now runs from the first frame.

**Hercules hides the note sometimes.** Its cockpit has one message box,
and a COMMS line wins it: `RUN SAVED` said while `COMBAT MODE ENGAGED` is
up is never seen. The save is made either way. Giving the note priority
is a change to VID, left for the owner.

**Measured** (MartyPC). The session's first save is a full file write:
about 1.2 s and six `int 13h` calls. Every later save writes one sector in
place: 0.31 to 0.42 s and two calls. The load is one call, 0.40 s, paid
when the window opens. The spine grew 694 bytes (78.5% of its 12 KB:
`rrbudget`'s warning, 2.6 KB still free), SHL 1,688 and NAV 131. No slot
grew, so the launch claim is unchanged.

**kern_mega.** The read is in the entry proc, outside every bracket, so it
is the same on every kernel. In a real-mode bracket the kernel cannot
write a file, so the save is kept and written when the bracket returns:
the note says `RUN SAVED AT EXIT` and a toast says whether it was. The
host row runs the service in exactly that state. `regulusmega` was not
run for this wave.

**Merged with G6 before the last pass.** G6 (the lane) was built beside
this wave and took 18.20 and 18.21, so the save's section is 18.22. Its
lane changes the run's saved bytes only at the arrival, and keeps the
lane and the generator's coroutine stack past the saved part. So a save
inside a lane is the run as it left the node, and that is what Esc there
writes: CONTINUE puts you back at that station, the lane not crossed. F10
inside a lane is refused with `SAVE AFTER THE LANE`: a disk stall of up
to 1.3 s in the tunnel, while you keep flying, buys nothing Esc does not
already give. The keys row now flies a real lane before the F10 save, so
"quit, CONTINUE, same place" is checked at the lane's far end with the
visited bit it set, and an Esc inside a second lane is checked too.

**Tested.** `regulus-save-exact` (host; red on purpose three ways) and
`regulus-run-save` (CGA, Hercules and VGA by keys; red on the defect it
found), with the older run, map and lane rows. **Not tested:** a real
5150, and kern_mega's deferred write on the guest.

## 2026-12-06 - What G6 owed: props, facing gates, the song, kern_mega's lane

Five items were left open after G6. They were built as one round, on top
of G6 and then G7 (REGULUS-SPEC 18.7, 18.23).

**Generated systems draw the props (GENVER 2).** A generated system used
to draw only the station and the gate. Now its belts are rock2, and a
station's model comes from its name's word. A HUB is a DEPOT, HAVEN,
MARKET or COURT. A SPINDLE is an ANCHOR, LOCKSIDE or TERMINUS. A
REFINERY is a REFINERY, FOUNDRY or YARDS. A BASTION is an OUTPOST, WATCH
or HOLDFAST, and so is any station the LANE GUARD builds. The rule was
"no prop may cost more to draw than the built-in station at docking
distance". It was applied to the predicted mean and worst-pose cost on
CGA, Hercules and VGA. It took rock1 and rock3 out of the belts: their
worst poses are 162 and 166 thousand cycles on CGA, against the
station's 161. The gate is exempt, because it was already there. The
change went into `rrgal` first, and the guest was then made equal to it.
It cost NAV 42 bytes. Looked at on CGA, Hercules and VGA, through the
viewfinder after answering the hail.

**A gate faces its lane (RR_SIMVER 19).** The gates were already placed
at their lanes' bearings. `rrgal` now checks that over 64 galaxies. But
every ring opened along the world's x, so at a gate 74 degrees round the
sun you flew through it nearly edge on. NAV now gives a generated gate a
facing, its bearing from the sun. FLT turns the axes it tests the ring
against. NAV gained 85 bytes and FLT 103.

**A row hears the song.** `regulus-lane` now reads SND's playing song:
`lane` in the tunnel, the `arrive` sting at its end, then `system`. After
the third lane it starts a fight and reads `combat`. No guest byte
changed for this.

**NAV refuses a lane to nowhere.** A poke for the node you are in, or
for a node no lane joins, used to fly. Now only a neighbour flies. It
cost 12 bytes. The test before the first lane is held by
`regulus-lane-exact`.

**kern_mega flies a lane.** `regulusmega`'s second door now does NEW
RUN, a poked lane, the arrival with the destination's record byte for
byte, and Esc to save. The row's C: was given a SYSTEM\APPDATA, so the
deferred save has somewhere to go, and the saved file is checked after
the session.

The intermittent "VP flips" failure was the row's own sampling. Bochs's
clock counts instructions, so a frame costs nearly the same ticks every
time, and a fixed three-tick cadence could land on an even number of
frames every sample. The row now reads the frame count and the page in
one stop, and keeps reading until the frame count has stepped by an odd
number. The game was not at fault.

**Found at the merge with G7.** The spine's save fence compared the
version word with a literal written under GENVER 1, so after the GENVER
bump every new save would have been refused. `regulus-save-exact` caught
it on the merged tree. The literal is now GENVER 2, and the row also
checks that a GENVER 1 save is refused.

## 2026-12-06 - G7's follow-ups (RR_ABI 31)

Six items were left open after G7. They were built one commit each, then
merged with the owed items above (REGULUS-SPEC 2, 13.3, 18.17-18.23).

**Room.** The spine was at 78.5% of its budget and SHL at 77.2% of slot
M1, both past `rrbudget`'s 75% warning. The tightest machine, Hercules
beside a colour card, kept 8,880 bytes of module cache against the 24KB
line. The spine's budget went from 12KB to 16KB, M1 from 24KB to 32KB,
and the cache's first row from 48KB to 64KB. The launch claim is now
410KB, 20.5KB under the ceiling. The other ways to win cache margin are
written down in REGULUS-SPEC 2, but none of them was taken.

**CONTINUE restores the ship.** `run_ship` in the RUN block is now a
ship record holding the set, class, hull, shield, energy, the mounts'
rounds and the flares. The file's version is 2. SHL writes the record
before every save. FLT applies it to a CONTINUE's fresh ship, taking the
lesser of the saved and fresh values, with the hull at least 1, because
the file is hostile. A lane leaves the ship as it is. FLT +127 bytes,
SHL +78.

**NEW RUN and CONTINUE generate with the page still up.** If a NAV was
left in its slot by an earlier flight, the galaxy was made in NAV's
first TICK, after the cockpit was drawn. That showed 0.8 to 2.2 seconds
of empty cockpit. SHL now unloads M2 before asking for SYSTEM, so NAV's
INIT always makes the run while GENERATING... is still on the glass.
SHL +12.

**F10 on the map and in the dock.** On the maps and the dock F10 did
nothing. Now SCR asks for SYSTEM and sets a new link byte, `RRSL_SAVE`.
SHL takes that byte as an F10, so the save is the same one flight makes.
SCR +51, SHL +50.

The "RUN SAVED" note was seen being overwritten at once. The cause was
not what it seemed. On every adapter it was NAV's hail line that won the
note, because NAV rewrites the note whenever its line changes, and SHL's
frame runs last. A fix in SHL alone would still have flashed NAV's line
for a frame. So SHL raises a second link byte, `RRSL_NHOLD`, with a
save's notes, and NAV leaves the note alone while it is set. The byte
clears when SHL's note times out. NAV +15. `RRSL_SIZE` is 14.

**REGULUS is reached by real lanes.** `regulus-run-save` used to poke
the run's node to REGULUS. Now it finds the shortest lane path,
3-6-8-13-12-17-21-25-28 in galaxy 2A17, flies each lane by the link's
lane request, and enters the last one. It checks the won node, the node
the run came from and the jump count of 8. The row now takes about 45 s
for each machine.

**A lane's start shows no stale target.** Measured first: at a lane's
start VID kept the old TARGET name and RANGE until the round robin came
round to them. The caches showed 4 frames of it on VGA and about 6 on
CGA, and about 12 frames were seen on glass captures. "Range 0.00" was
not reproduced. The lane's block has no LOCAL object, so RANGE shows
dashes. VID now keeps a contact key made of the target and its
NOTGT/LOCAL/FIELD flags. When the key changes, the round robin is aimed
at the NAME instrument, and RANGE follows it in every layout.
`rrpanel` now asserts that layout rule. NAV is unchanged. This is +73
bytes in each of VIDH, VIDC and VP, plus 1 byte of bss. The row
measures 1 frame on all three adapters. With the call made a nop it
measured 4 on VGA.

**Found at the merge.** The spine's save fence carried GALVER and GENVER
as a literal, the thing that went wrong at the G7 merge. Now `rrgal`
emits `rrgalv.inc` and the fence is built from it, so a GENVER bump
cannot leave the fence behind. The "old GENVER refused" check stays.

A save to a volume with no SYSTEM\APPDATA used to fail with a generic
message. SPEC.md 19.9 says APPDATA is built, never created on demand, so
the game does not create it. Instead SHL's note says NO SYSTEM\APPDATA,
and the spine's deferred save toasts "No SYSTEM\APPDATA folder". SHL
+26, spine +33.

Tested: `regulus-run-save` on CGA, Hercules and VGA covers the ship,
CONTINUE's order, F10 on the map and the dock, the held note and the
real lanes. `regulus-lane` covers the lane's start. `t_regulus_save`
checks the ship record, the fence and the APPDATA message, each with a
red arm. The rows were broken on purpose for the hold (NAV's test made
a nop, then SHL's take made a nop) and for the lane start. G-S12, the
memorial, is still open.

## 2026-12-07 - The owner's three: a gate goes where it goes, a longer lane, no taunt

After G7 the owner asked for three things (REGULUS-SPEC
18.25). Each was built as one commit.

**A gate leads to its own system (18.25.1).** The owner's words: *"Since
we have multiple lanegates per system, lets have flying through one go
only to the system it goes to. The galaxy map, then, becomes for
planning."* Every gate already belonged to one lane, so the choosing form
had become a second way to say what the gate already said. Now SCR writes
the gate's own node into the link the moment the ship is inside the ring.
NAV takes it as before, and `EVT_LANE` is still recorded. Enter at the
gate shows a page: *THIS GATE LEADS TO VATIS, A 6 S LANE. FLY THROUGH ITS
RING TO ENTER IT.* The galaxy map now only looks. Deleting the choosing
form returned 192 bytes, and the new ring and page code spent 158, so SCR
is 34 bytes smaller. A host check now proves over 64 galaxies what the
design took for granted: each system's gates lead to different
neighbours, and the far system has exactly one gate leading back. The
MartyPC row flies through a ring, checks that the ship arrives with that
system's gate behind it, flies straight on without re-entering it, then
turns round and goes home. On the first adapter it also flies all three
gates of VATIS out and back.

**A longer lane that ends at its mouth (18.25.2).** The first request
was "double the length". The owner then said *"16 is probably too long.
Lets say 6-9 seconds"*, so 6 to 9 s was built and measured. 6 to 16 s
never was. The second half of the request was the interesting one: *"stop
spawning new squares (so they 'fly out' at the end)"*. A tunnel square
already had a stable identity, `s + (jt >> 4)`, so the rule is one
comparison: none whose identity reaches `jn >> 4` is drawn. In the video
of a whole transit, the last violet and white squares pass the ship and
the screen opens onto the stars before the arrival. The measurement showed
a side effect nobody had asked for. The first frame after the tunnel used
to erase a full tunnel, and on CGA it cost 338k cycles, over the 318k
budget. With the mouth it is 277k, and the arrival frame went from 286k
to 131k. The generation coroutine was not changed. It now finishes its
slowest system in 114 ticks of a lane that is at least 218.

**No taunt at a system's door (18.25.3).** *"Upon entering a system, a
Taunt is shown before anything else."* Reading VID's comms cells tick by
tick on MartyPC found the cause in a minute. FLT counts every flight it
sets up as "a fight begun", the empty SYSTEM flight of a NEW RUN
included, and VID speaks a fight's START whenever that count moves. VID
now speaks START only when an enemy is there, which costs 12 bytes per
VID. The rows that cross a system's door (NEW RUN, CONTINUE, an
in-system jump, a lane's arrival) now watch the comms line for 48 ticks.
With the old VID they went red at NEW RUN and at CONTINUE. Lane and jump
arrivals were already quiet, because there the count moved before VID's
mode set read it.

**Tested.** `regulus-gal-mapx`, `t_regulus_gal`, `regulus-lane-exact`,
`t_regulus_sim` and the `lanecheck` proof on the host. On MartyPC, by
keys on CGA, Hercules and VGA: `regulus-gal-map`, `regulus-run-save` and
`regulus-lane` (with the frames kept for the videos), `rrexact`'s tunnel
on CGA, and `rrbench lane` on all three. The numbers are `RR_SIMVER` 21,
with no ABI, generator or save version move.

## 2026-12-07 - The gate frame measured, and R3D made resident (`RR_ABI` 36)

**A row that failed, and why.** `regulus-gal-map` failed on CGA once the
perspective ring merged: the dock page showed mode SYSTEM, and then "the
lane through the ring did not happen". The ROW was at fault. It held Enter
until the page appeared; a gate frame now costs 0.72-0.98M cycles on CGA,
so the hold outlived the keyboard's typematic delay, and a repeated Enter
closed the page it had opened. The row's next key, Esc, then left the run
for the title, which is the second failure. It now lets go of Enter once
the frame loop's input word carries it. Holding it 1.2 guest seconds longer
reproduces the failure inside the wait. The game also SLOWS near a gate,
by design: a frame catches up at most `RR_TICKCAP` (4) ticks of the 36.4 Hz
clock, so a 0.98M frame runs the game at 0.53x. The owner: *"Its still fine
as it is, probably."*

**The owner's idea, measured first.** *"Can we optimize for not redrawing
the large face data that has not changed?"* A gate frame was single-stepped
and summed by routine. On CGA, at 1,065k cycles: the span cores 31%, the
erase 6.5%, the copy to the card 15.5%, the perspective arithmetic 34%. The
cores cost ~600 cycles a face-row whose span is 3-9 bytes. On the host,
0-9% of a face's rows are unchanged between frames. Span coherence would
save only the middles' bytes and pay as much in bookkeeping, so it was
reported before any code and dropped. What was built is waste taken out,
not a single pixel changed (REGULUS-SPEC 11.3.3.1):

- the arithmetic: `cn . v0` once a model, shifts for `<< 12` and `>> 14`,
  and a face whose corners keep 4 px inside the view drawn by the
  clamp-free core. About 4%.
- the box: a clipped ring's box is its drawn faces', not the whole view.
  The means fall 3-6% where the ring does not fill the view; the worst
  frames are those where it does. Erasing only old-minus-new was weighed
  and not built.

The gate passage, mean / worst tenth (`RRNAVPLAN=props rrbench nav`):

| | before | after |
|---|---|---|
| CGA | 533 / 1,007k | 487 / 966k |
| Hercules | 600 / 1,231k | 559 / 1,190k |
| VGA | 437 / 825k | 424 / 815k |

A player flying the same passage on the game's own clock takes 5.96 ->
5.37 s on CGA, 6.28 -> 5.86 on Hercules and 5.07 -> 4.93 on VGA, because
fewer frames go past the tick cap. The videos were made by a scratch
script in the session's directory, not in the tree.

**R3D resident.** The owner: *"If we can do it without losing performance,
or more than trivial performance, then yes."* R3D was kept twice: in its
slot and, pristine, in the cache, because its INIT converts the models in
place and it patches its own code. Now:

- INIT converts the models once an image;
- EXIT writes back every site R3D patches, from a table a host tool reads
  out of R3D's own first assembly pass;
- the Makefile assembles R3D twice, the table at a fixed capacity so the
  second pass lays the image out like the first.

The cache fell from 62 to 39KB and the launch claim with the spine from
275 to 253KB. The frame is the same code: the gate and the seven scenes
did not move. `regulusmods` holds the image byte for byte across doors on
all three adapters, and goes red with the EXIT skipped. Every byte that
`rrexact`'s full set of scenes left changed is a site in the table.

**Tested.** `rrrender --selfcheck` (with the clamp-free face's assertion),
and on MartyPC:

- `rrexact` props on all four cores, with a new 33-frame passage sequence
  and the ring leaving and re-entering the view; red with the box cut;
- `rrexact`'s every group, with the slot dumped after;
- `regulusmods` on three adapters, and red on purpose;
- `regulus-gal-map` on all three adapters;
- `rrbench` props and scenes, and the door times, before and after.

## 2026-12-07 - The plans brought back in step with the game

The owner: *"Let's look at the plan. First update it if it is out of sync
with where we actually are."* The five plans had been written before the
code and annotated wave by wave; their headers still said "PROPOSED.
Nothing here is built" (the overall plan, the combat plan) and "PLANNED"
(the galaxy plan) over a game that runs from the title to REGULUS. This
was a documentation pass only: no code, no test, no new design for the
phases still to come.

What changed: the overall plan gained *Where we are (2026-12-07)* - what is
playable, each phase's real state, and the numbers that moved its
assumptions - and one *Owed* list, gathered from every "owed", "not built"
and "not run" note across the plans, the SPEC and this diary, grouped as
performance, presentation, housekeeping and never-run. Its sections were
corrected in place, each pointing at the SPEC section that now decides,
and its table of the owner's decisions was extended from eight rows to
everything decided since 2026-12-05. The combat, nav and galaxy plans got
true status lines and per-story states; superseded text (the gate's
choosing form, 3-8 s lanes, the RUN block's first layout, death deleting
the save) is marked, not deleted. The props catalogue now says which props
the generator actually picks: eight of fourteen, with five drawn by
nothing yet.

The biggest drifts:

- **Memory.** The plan still described fixed slot budgets, a 448KB ceiling,
  a 12KB spine gate and 75%/90% warning lines. The build has derived every
  slot from its occupant since `RR_ABI` 34, keeps the PIN modules resident,
  and claims 243KB plus a 10KB spine of a measured 454KB ceiling.
- **Pillar 1.** The plan's "about 15 fps" was a prediction of 19-24 fps
  halved. Measured, it holds in open space (the overlay, the jump, the
  lane, the viewfinder) and is missed wherever a large body and a ship or
  station fill the view - the Skirmish bad scene with a backdrop and the
  navigation scenes C to F. The levers are priced and none is pulled.
- **The galaxy is not chosen on the map.** A gate leads to its own system
  and the map is for planning (18.25.1), which the overall plan's layer
  table and section 8 still contradicted.
- **Death does not delete the save**, and RUN and META are one file of
  172 bytes, not two files.
- **Several planned pieces were never built** and the plans did not say
  so: the `REC` module (the recorder is FLT's), locked playback, the
  debugger's script file and field report, the frame dump beside a saved
  flight, the joystick, and the Hercules galaxy map's KNOWN SYSTEMS column.

The SPEC itself was touched only where a sentence was false against the
code: its status line (it said `RR_ABI` 23; the tree is at 36), 15.1's
"SYSTEM is entered by the mailbox only", the retired `RRSV_GLYPHS` still
described as live in five places, 17.16's K5 listed as not done (it was
built in N1), 15.6's SHL size given in the present tense, and a pointer
from 2.2's `RR_ABI` 34 table to the build's current one. The combat plan
stays in `docs/plans/`: its Wave 6, the final pass, is open. The nav plan
stays while N8's design levers are undecided, the galaxy plan while G-S5,
G-S12 and G8 are open.

**Tested.** `checkdocs` and `os88index --check`, and `make`; `make
regulus` and `make regulusdisk` to read the memory table and the disk's
clusters off the build. Nothing was run on an emulator.

## 2026-12-07 - A face-row made cheaper, and the gate's clipping

**Measured first.** The previous entry ended with "the cores cost ~600
cycles a face-row". This time the row was traced line by line, on the
gate's worst traced frame and on the dock approach, on CGA, a lone
Hercules and VGA. A face-row cost 657, 669 and 685 cycles. The bytes
written were the small part: about 55 cycles of REP STOSB a row. The rest
was the machinery round them, and that machinery was already close to
the 8088's floor. A free row is some 86 bytes of code, and the prefetch
queue is empty after every jump, so an `add dh, imm8` costs 12.5 cycles
where the book says 4. The best hand re-encoding saved about 15 cycles a
row. So the first report said: under 20% of a gate frame can come out of
the row. The owner: *"Any optimization is good. 1 doesn't break anything?
Then do it. And look into the clipping."*

**The row.** Two things, both pixel-exact (REGULUS-SPEC 11.3.3.2):

- **The tables clamp.** The by-x tables gained four entries past each side
  of the view. A ring's corners are clamped a pixel past the sides, and
  an edge walks under 1.5 px past a corner, so every gate face now takes
  the core with no clamp, on all four builds. A row wholly in the margin
  writes one byte of the view back unchanged. On VGA that is a bit mask of
  0, so the latches go back as they were.
- **VGA's cores step by immediates.** The planar cores read the edges'
  slopes from memory, 111 cycles a row for the steps against 57 on the
  other cores. They are patched now, as the CGA and Hercules cores were:
  16 more self-patched sites, put back at EXIT like the rest.

Not built, measured or estimated against the trace: REP STOSW middles (5
bytes a row on average, so the odd-count handling costs more than it
saves), four phases a core, and the re-encoded core.

**The clipping.** Eight faces were clipped in that frame, about 68 rows
each: large faces, not slivers. Each cost 34k cycles. No single routine
dominated. The cuts were 2.25k each, the plane tests 480 a call, and the
polygon's own copies about 22 cycles a word. What came out:

- each vertex's plane values made once, not once a face;
- a model corner's projection copied, not computed again;
- the normalisation of a cut in one step, not a bit at a time;
- no edge splitting when no edge is wide enough to need it;
- an edge shared by two faces cut once.

The last one changed the REFERENCE. Each face had cut the shared edge in
its own direction, and the two cuts could differ by rounding; near the
near plane a unit of rounding is pixels. Now the edge is cut from its
lower vertex. On 884 host passage frames, 36 to 59 differ from before,
the worst by 956 pixels on CGA. Frame to frame the new rule is the
smoother: through the worst frame 760 pixels change from the frame before
where 1,716 did. The old frame was the odd one out.

The clipping came down 13%, from 274k to 237k cycles in that frame. That
is under a quarter, and what is left is the cuts' products and the
projections' divides.

**What it bought** (the gate passage, mean / worst tenth, thousands of
cycles):

| | before | after |
|---|---|---|
| CGA | 476 / 946 | 462 / 891 |
| Hercules | 544 / 1,151 | 531 / 1,086 |
| VGA | 414 / 789 | 387 / 702 |

The passage takes 8.67 -> 8.42 s of guest time on CGA, 9.91 -> 9.67 on
Hercules and 7.54 -> 7.05 on VGA. The refinery at 450 hu is a ring too,
and as costly as the gate (800 / 939k on CGA). It gained 6% on CGA and
Hercules and 10% on VGA. It now has a row of its own in the scene table
(REGULUS-SPEC 17.9.5). The seven scenes did not move, except VGA's,
which gained a little from its cores' immediates. Bytes: about 540 of
image a build and 1KB of bss, so slot W2 grew from 35 to 37KB and the
launch claim from 243 to 245KB of its 454.

**Tested.** `rrrender --selfcheck`, with the margin asserted on every raw
span. It is green down to a margin of 1 and red at 0. On MartyPC:

- `rrexact props` exact on all four cores after every step, the gate
  sequence among them;
- red with one margin entry broken (20 scenes BAD on CGA);
- `regulusmods` red on VGA with one slope site written where `rrsites`
  cannot see it;
- the scoped soak of every Regulus row.

Videos of the passage before and after on each card were made from the
bench's shots. They are in the session's scratch, not the tree.

## 2026-12-07 - Wave H2: the ships in the simulation (`RR_SIMVER` 23, `RR_ABI` 38)

**The story.** The owner's six classes - and, mid-wave, eight ("You can
also add the other two ships to this pass, please; no reason not to have
all we plan to in") - fly on the guest now: armour, the power plant with
its three-way routing on P, the jump drive by class, the enemy scaled by
the galaxy's danger tier, and a cargo mass that slows top speed and turn.
H0 had written every rule into the host references behind a layout switch;
H2 flipped it in one commit with FLT, NAV, VID, three small SHL edits and
the recordings.

**Decisions made on the way (observed, not intended):**

- **The player is a class.** `RRSN_PLAYER` 0..7 indexes FLT's presets,
  which `rrsim.py emit` now takes from `rrship.derive_fields`; the host's
  three old presets stay by NAME for the layout selfcheck and the
  recordings named after them. SETUP's default is CORSAIR, today's fighter
  with 10% armour.
- **A choice is applied at the END of a tick.** P's press and a new stat
  block reach FLT through the link; FLT takes them after the tick's
  checkpoint copy, so NAV's next tick (which reads the drive) already sees
  them - exactly where `rrsim.record` puts an event. The 46-byte EVT_PSTAT
  rides the ring as 23 hold-0 records, which `fl_rec` can never extend.
- **The tier rides in the spawn record's faction byte** (bits 5-7), so the
  record stayed 10 bytes and EVT_SPAWN did not move.
- **PIERCE is reserved, not designed.** The owner asked for weapons that
  pierce armour (ballistics with their own rounds); the weapon record grew a
  byte (the stat block 44 -> 46), 0 everywhere, with the rule and its guest
  code built and compared so the first such weapon is a table entry.
- **Placeholders, not 0FFh.** WREN, PILGRIM, ATLAS, LANTERN and MAGPIE show
  R3D's own fighter, gunship or raider on the title and SETUP until their
  hulls are wired: a missing model id would draw nothing there.

**Measured.** The guest equals the reference every step for all eight
classes against tiered enemies, with the routing changed twice and a 160 t
cargo poked mid-fight, on CGA and Hercules (`regulusflight` 3c); the
guest's own ring, turned into a recording, replays with its events. The
tick (the 6.5 bench, CGA): 22,727 -> 23,219 cycles mean for two ticks,
worst tenth 25,162 -> 26,456. The HUD's routing field redraws 1-10 frames
after a press on CGA but up to 81 card frames on Hercules - it is one
instrument in VID's round robin, and the NOTE is the instant answer.
Image bytes: FLT +721, SHL +472 (two-thirds of it the eight presets SHL
carries for its bars), NAV +22, VIDH +89, VIDC +56, VP +56.

**Not tested here:** kern_mega (H9's pass), a real 5150; the ship status
panel, the save and CONTINUE's routing (H1, H4, H5).

## 2026-12-07 - Nine save slots and a new front screen (Wave H1, `RR_ABI` 40)

**The story.** The owner: *"The front splash says which Save Slot you have
selected. Change slots with 1-9. If no save exists, one gets created. A
slot can be deleted with D and a confirmation."* And: *"Unlocks are per
slot - a slot is a save, and a save has its own progression."* Wave H1 of
REGULUS-SHIPS-PLAN builds that half of Phase 4a: `REGULUS.SAV` with nine
slots, the title rebuilt round them, and the RUN block moved to its v3
layout so the waves after it (the hold, credits, the new-run pages) have
room to write.

**What the screen is.** Under REGULUS RUN, four rows: the selected slot's
box on the left (`SLOT 3`, `RUN AT NOMAR`, `JUMPS 0  WREN`, `CROWNS 0`)
and two choices on the right, picked with the arrows and Enter "as on the
options screen today": NEW RUN or, on a live slot, CONTINUE with ABANDON
RUN a Left/Right away; and QUICK SKIRMISH, which is the old SETUP. The
last row is the hint, and also the place a question is asked (`DELETE SLOT
3?  Y DELETES  ANY KEY KEEPS`, `ABANDON THE RUN AT NOMAR?  Y/N`) and an
answer given (`RUN ABANDONED  CROWNS +10`). It is a row table like SHL's
other pages (15.8), so a key redraws only the cells it changed: Down and
Up are 36 glyph cells, a slot key the one digit.

**Decisions made on the way** (each in SPEC 19.7.1):

- A slot cannot be written at the seed page's Enter, because the RUN
  block does not exist until NAV makes it at the run's door. So NEW RUN's
  save is the save F10 makes, two frames into the run's first SYSTEM
  flight - `SAVING RUN`, then `RUN SAVED` - with the new pilot's META.
- Until H5's ship select, a NEW RUN flies class 0, the one class a new
  pilot owns, whatever SETUP's YOU row last chose. CONTINUE flies the
  record's class.
- ABANDON borrows CONTINUE's way in: the slot's run into STATE, ALIVE
  cleared, the award paid as a death and counted as an abandon. One thing
  had to be kept by hand: CONT zeroes the galaxy head in STATE (NAV
  regenerates it), so the spine puts the record's own head back when it
  packs an abandon - otherwise the record would differ from
  `rrship.run_end`'s in four bytes nobody reads.
- The confirmation text was shortened to fit the CGA's forty cells.
- The owner's late change (eight classes, not six) moved META's unlocked
  classes from a byte to a WORD before any code read it, and the guest's
  fence takes the class count from a file generated out of `rrship.py`
  (`rrshipf.inc`), so LANTERN and MAGPIE arriving in H2 move the fence
  and the box's class names with them.

**The write.** `OSAPI_FILE_WRITE_AT` wants the offset on a cluster, so the
spine writes the cluster that holds the slot, out of its in-memory image of
the whole file, through a new `od_write_at` in `apps/os88data.inc` (behind
a define, so the other packages' bytes do not move). The first write of a
session is the whole file, exactly as `od_write`'s always was.

**Measured on MartyPC, 360KB floppies** (SPEC 19.7.2): the session's first
write, the whole file, 1.40-1.53 s and six `int 13h` calls; every later
save, the slot's cluster in place, 0.53-0.69 s and three; a delete
0.59-0.72 s and two; the load 0.44 s and one. Picking a slot with 1-9
makes no disk call at all - the row counts the floppy controller from
outside to prove it.

**What the tests found.** The unicorn row ran the fence on each slot
alone, so it passed; the first MartyPC run of the new keys row hung on
the second launch. The slot loop in the load kept its counter in CX, and
the fence used CX for the hold's walk. The host row now runs the whole
load too, with the kernel's read answered by the test, and its red arm is
exactly that bug. The ABANDON galaxy-head difference above was the keys
row's catch as well.

**Tested:** `regulus-save-exact` (host), `regulus-slots` on CGA, Hercules
and VGA, red by hand (the slot key not sent); the rest of the regulus rows
in the wave's one scoped soak.

## 2026-12-07 - Wave H4's first half: the hold and the station in the viewscreen (`RR_ABI` 39)

**The story.** The owner chose the concept's layout A *inside* the
cockpit's viewscreen ("it lets us redraw less to get in/out of the
screen"), and this half of H4 built it as a module of its own: STN, in a
new slot M4, loaded from the cache when the HOLD or STATION mode asks for
it and nowhere else. I in a run's flight opens the inventory - the ship
status panel in the left quarter, the class's hull outline from above with
its hold cells over it in the right three quarters, a detail line under it,
the keys in the cockpit's foot strip - and the station form puts a menu in
the same quarter: BUY, SELL, REPAIR, REARM, OUTFIT, MISSIONS, LEAVE, with
SELL and REPAIR live and the rest greyed with a plain fact. It is not yet
joined to the game: the RUN block is still v2 until Wave H1, so STN reads
the v3 ship record, credits and hold from a staging area a test pokes, and
the modes are entered through the debug mailbox.

**Decisions.**

- *A slot, not a corner of SCR.* SCR is at 17.8KB of its slot and is the
  system flight's; STN is named only by its own two rows, so a Skirmish and
  a run that never presses I load nothing more. The cost is the slot (14KB)
  and the cache's copy (10.5KB): the launch claim 249 -> 280KB of 454.
- *The words are the host's.* Every line the screens show - the panel,
  the title, the detail line, the questions, the station's menu and its
  NEW balance - is a function in `rrship.py` (`inv_panel`, `stn_panel`,
  ...), and the guest is held to them under unicorn for all eight classes,
  both screen forms, five holds each, every arrow from every cell, every
  eject, every sale.
- *The drawing is STN's own.* SHL's new row-table putter reads SHL's
  layout and bss, SCR's `nv_put` NAV's: neither assembles outside its
  module. STN took the idea - a text row is a cache of what the card shows
  and a redraw puts only the cells that changed - and wrote a put that
  takes a 1-bit source at any pixel x, so a cell's label sits where the
  art's lattice puts it.
- *The menu is the concept's.* The SPEC's draft menu (HOLD, PARTS,
  MARKET, PILOT, LAUNCH) gave way to the menu the owner approved in the
  concept shots; SPEC 19.14 records it as built.
- *Leaving is a mode set, for now.* With the cockpit-keeping flag the
  flight's renderer would never learn that its view was drawn over; the
  dock screen leaves the same way. The cheap exit is the join's.

**Discoveries.**

- The first open on the 5150's CGA cost **2.0 s**, not the plan's 0.2:
  a CGA colour table rebuilt for every put, the hull's polygons
  intersected with a multiply and a divide for every edge of every row,
  and a 128-byte pattern refilled whenever the colour changed. Fixed one
  at a time against a sampled profile (MartyPC stepped 10,000 cycles at a
  time, the instruction pointer binned by label): the colours as an
  AND/XOR of a nibble's mask, the grid area one masked put a ROW, the
  polygons walked as edges by addition, the lattice's intervals made once
  a band of rows, mode 0Dh's pixels through SET/RESET in two disjoint bit
  masks, and page 1 given only the dirty rectangle. CGA came to 0.76 s
  (WREN) and 1.15 s (ATLAS), VGA to 0.86 and 1.17, Hercules 1.3 and 1.7.
  **Still over the budgets**; a cursor move is 33-89 ms with no transient
  pixel.
- Two bugs that only the pictures showed: a polygon count stored with a
  stale high byte (ATLAS's hull ran off into the bss) and a REPAIR that
  redrew cells outside the class's mask on Hercules (the redraw's loop kept
  its bitmap in two scratch words the cell routine also used). The host
  row now checks that every cell drawn is the mask's.

**Tested.** `regulus-hold-exact` (unicorn, every class the tables hold,
6,070 checks, three red arms) and `regulus-hold` (MartyPC, CGA, a lone
Hercules and VGA: the texts the card shows equal the reference, a cursor
move's zero transient pixels, the eject's request, REPAIR and SELL, red
with a cursor move that forgets its detail line). **Not tested**: a real
run's hold (none exists until H1), EGA, kern_mega.

## 2026-12-07 - STN's follow-up: the cheap close, one pod an area, the open's speed

**The owner's answers** to the first half's questions, built the same day.
*"Yes, go ahead with the optimizations"*: the CLOSE no longer sets the video
mode - STN marks the link (`RRSLH_VIEW`) and R3D, at its next NAV packet,
makes its view afresh as a viewfinder's end makes it; on a one-page card STN
blacks the view first, and it puts back the cockpit's foot strip it borrowed.
The close fell from 472 to 213 ms on CGA, 1,030 to 316 on Hercules and 846 to
215 on VGA. The OPEN came down less: 764 -> 671 ms on CGA for the WREN,
1,148 -> 944 for the ATLAS, little on Hercules and VGA - still two to four
times the budget. A first attempt (the frames inside the hull's rows, built
by bits a row) made it *slower*: the per-row bit work cost more than the
puts it saved, until a band's template was made once and copied. Two of the
three steps named last time were weighed and dropped with the arithmetic:
an aligned cell pitch does not fit ATLAS in the 320-pixel view, and a
lattice row's cells carry more inks than a two-colour put can.
*"If they eject multiple things in one area, just put them in the existing
pod"*: a pod is now a group of loot records, four stacks at most, and a
fifth eject is refused with a plain note (SPEC 19.10, for H6).
*"we can drop the total displays here"*: CGO and CREDITS stay until the
cockpit's top strip exists, behind `ST_TOTALS`; with it off the rows show
HULL, FIX and DRV.

**Then the aligned-cells question, measured rather than argued.** The owner
was willing to shrink the big holds if a byte-aligned pitch paid, so the
open was taken apart first: an ablation build skipping each part's drawing
in turn said the hull's rows are about half of a WREN open, the text about
a third and the cells the rest (ATLAS's 28 cells 280 - 350 ms). The finding
that settled it: WREN's hold already IS the aligned layout - a 32-pixel
pitch with its frames on a byte on all three adapters - and its cells cost
MORE each than ATLAS's unaligned smaller ones. A cell costs its pixels;
alignment buys nothing measurable, and fewer ATLAS cells would save under a
tenth of its open while cutting its lead over the 16-cell holds from 1.75x
to 1.25x. The holds stayed. Of the other two ideas, the hull's rows as RUNS
straight from their intervals was built (no bit buffers, no template copy):
WREN 671 -> 628 ms on CGA, 1,268 -> 1,087 on Hercules, 871 -> 723 on VGA,
ATLAS level on CGA and 5 - 8% off on the others, the picture identical to
the pixel. The text without a canvas was bounded first - a canvas that
cost nothing saved 35 - 83 ms - and not built.

**Once the cockpit's strip showed the credits and the cargo**, the
`ST_TOTALS` switch went and HULL, FIX and DRV took those rows for good. The
tab concept capture then caught the panel's ARM at 10% on an ATLAS whose
SHIP tab said 35%: the panel read FLT's live block, which the capture had
left as the WREN's (a fit makes the same lag until FLT's next tick), while
the tab read the fitted ship. Both now read the fitted ship, and the row
reads both off the guest and holds them equal - it had compared each to
rrship alone, and rrship had the same split. The foot's E:EJECT went from
the SHIP and PARTS tabs, which have nothing to eject.

**The tabs, built to the owner's "recommended set".** One frame - a
gutter rule, a rule over the detail line, tabs as blocks on the strip's
rule, a name plate - and one panel that a Tab never redraws. The rules
are drawn once and never written over: the text rows that carry one put
seven pixel rows instead of eight, and the hold's runs start three
columns clear of the gutter. SHIP is the schematic (the class's outline
at half size as lines only, bars for shield and energy), PARTS the list
with a cursor and a pane, both showing only what the sim has today. Three
owner reports came in during the work and were folded in: the foot strip
sat a pixel row below the cockpit's message slot (its place now comes
from rrpanel's layout, the one source); an open drew on whichever page
page 0 happened to be (now the page on the glass, read from the flight's
own hidden-page word); and repair, rearm and refuel are a station's
services only, with a per-station mask as the contract. The owner's
question about the fill got a measured answer: switching the fill off
saves nothing - the price is the per-row edge walk and run bookkeeping,
about 12,000 cycles a row where R3D spends about 500 (REGULUS-SPEC
19.14.1).

## 2026-12-07 - The new hulls fly (`RR_ABI` 58, `RR_SIMVER` 26)

**The story.** The art pass had left eight finished hulls in
`models/ships/` that nothing could draw. Now they are PROPS 30-37: the
five classes that had been borrowing R3D's fighter, gunship and raider
carry their own hulls (seen on SETUP; a player's hull is never drawn in
its own cockpit), and three enemy-only hulls - the pirates' CUTTER, the
lane guard's automated PICKET and its patrol FRIGATE - fly as enemies. The
owner's "more enemy ships ... increasing as they go through the galaxy"
is answered with no new random draw: an encounter row still says
fighter or gunship, and the spawn PROMOTES it by its faction and the
node's danger tier (pirate fighter -> CUTTER from tier 2, lane guard
fighter -> PICKET from 2, lane guard gunship -> FRIGATE from 3). The tier
rule then scales the promoted ship like any other.

**Decisions made on the way (observed, not intended):**

- **All eight resident.** 4,836 bytes of blobs; the part grew to 13,062
  and its room from 12 to 15KB. A per-system load of only the hulls a
  system can spawn would have saved about 3KB at the price of a part read
  in a door that has none - not worth it at 147KB of headroom.
- **The scan text was the surprise.** Three enemy entries took the text
  past its 4,608 bytes; the topic window it borders is not built yet, so
  the text's window became 7KB and the PROPS moved up 1KB. MODELS 33 ->
  37KB in all.
- **One guest slot still suffices** because only an interception spawns
  a promoted ship, in open space with no local object.
- **The kill's debris and loot read the profile byte, not the model**:
  for the three old ships the two are equal, so nothing flown before
  moved, and a prop hull needs no row of its own in those tables.
- **The civil rows exist but nothing spawns them**: the plan has no
  trader yet, so WREN to MAGPIE are enemy-table rows 6-10 with a trader's
  beam and the fleeing profile, there for the first table that wants
  traffic.

**Measured** (MartyPC, `rrbench run`, the model swaying round the
crosshair at 325 m, 1.5 km and 5 km, 99 runs): every new hull's mesh
stage is at or under the gunship's at the same level on CGA, Hercules and
VGA, but the ATLAS's mid level, 1-2k over in the mean and under in the
worst tenth; the whole frame is at or under the gunship's everywhere. The
dearest new hull is the FRIGATE near (126k CGA, 172k Hercules). No hull
was cut. The tables are REGULUS-SPEC 19.9.1. Image bytes: FLT +442, SHL
+419 (both carry the eleven presets), VID +66 each build, R3D +0; the
launch claim +4KB (285KB on the merged layout).

**The merge onto the weapons work.** The branch had moved on under this:
A0's one weapon table (`rrship.WEAPONS`, enemies fitted by
`ENEMY_FITS`), the gauge, station services, the renderer deltas and the
fuel instruments. Only `rrship`, `rrsim`, `rrabi.inc`, this diary and the
recordings conflicted; the hulls' weapons became `ENEMY_FITS` rows (the
picket's and frigate's bolts now carry SAKER's fuse, which the old table
lacked), the versions became `RR_ABI` 58 (built as 47) and `RR_SIMVER` 26,
and the recordings were regenerated - three bodies again.

**Tested:** the host references and their unit rows; every recording
regenerated (three bodies changed: the classes' model byte);
`regulusflight` flies each new enemy and a new leg has FLT itself take a
pending spawn of each promotion, with red arms. The scoped soak
(`regulus*`, `t_regulus*`, 33 rows): 31 passed at once; `regulusflight`
failed where the leg chose LANTERN against the PICKET (the script never
reached the picket's hull - the guest still equal tick for tick), fixed by
giving the PICKET to MAGPIE, and `regulusckart` failed once on CGA's FPS
restore and passed on the re-run, with `regulusflight`. **Not tested here:**
kern_mega's flight with a prop enemy, a real 5150.

## The speed pass (2026-12-07)

**The ask.** The owner: *"Do a speed optimization pass on regulus run. Use
agents. Dig deep... The look is not set in stone, you can propose (with
screenshots) look changes. Agents should not run soaks."*

**How it was run.** Five agents, each in its own worktree with one
subject: PIXELS (what gets written at all), PLANAR (R3DP and the VGA/EGA
present), RASTER (the 1bpp/2bpp mesh cores), GEOMETRY (transform, dust,
the models' vertices, the nebula's simulation) and LOOK (changes to the
picture, proposed with screenshots and not merged without the owner).
Each measured with `rrbench.py` against a frozen base (`base0`) and
proved exactness with pinned-dust builds and `rrexact`'s comparison of
card memory; none ran a suite row. The coordinator merged them in turn,
and pulled in the owner's own optimisations mid-pass (`fbef85dcd`), which
two agents rebased onto.

**What worked.** The biggest single win was not a faster core but a
skipped one: LOOK noticed the planet's night half is ink zero on every
format, PIXELS and PLANAR made `r3_phalf` skip it when the box was erased
whole - scene C fell 421 -> 317k on Hercules. Byte tables indexed by the
edge registers, a shorter row step and white-ink cores took the mesh from
202 to 185k on Hercules. GEOMETRY found ~6k a frame in small unrolls and
in mirror vertex pairs.

**A regression and its cure.** RASTER's first white cores slowed the
open-gate scene (589 -> 625k) by building tables per column. The owner
asked whether a general win had hurt a special case - it had - and then
for the per-edge cost to come down and the clipping to be fixed; the
clamp core without stack traffic and a cheap ink dispatch brought the
gate flythrough to 527 / 1065k (from 545 / 1113k). The 40KB W2 WATCH
line was crossed (41,523); the owner: the warning is a gauge, not a cap.

**The look.** Four proposals: interlace by default (declined, it is
already F1), fewer disc sides (taken, but only as an opt-in for the
nebula: F4 FAST NEBULA - it facets planets badly), ships at 7/8 (declined:
the ships are the game), interlaced meshes (declined: see-through).

**Measured** (bad scene, every frame exact, mean / worst 10%): Hercules
none 370 / 434 -> 346 / 404k, planet 420 / 549 -> 381 / 476k; CGA 329 / 390
-> 310 / 365k, 375 / 481 -> 344 / 427k; VGA 297 / 342 -> 274 / 326k,
337 / 426 -> 301 / 368k. VGA with no backdrop and Hercules with none are
now under target; the rest are closer. REGULUS-SPEC 6.5 has every table.

**Tested.** The scoped soak (`regulus*`, `t_regulus*`) 27/27 on the final
tree. **Not tested**: `test-full`, the whole soak, real hardware, and
kern_mega beyond `regulusmega`.

## Where it stands now (2026-12-06)

The merged tree is green, now at `RR_ABI` 17 with slot M3. The fast tier
passes, and `rrbudget` passes with no warning: every module is under 75%
and every machine keeps over 24KB of cache spare. `checkdocs` passes. The fourteen Regulus rows passed
in two of three runs; the one failure was a renderer intermittent (see
the entry above). That entry also gives the causes of the earlier
failures.

Still owed from the spec's lists (17.16, 17.20):

- NAV's own tones beyond the refusal's - done since (the entry above,
  `RR_ABI` 21);
- the dock's launch;
- a choice's outcome that changes the run;
- S scan in a Skirmish - built since (the entry above, `RR_ABI` 19).

## The owner's newest decision: no authored second system (nav plan 18.4)

"Navigation will not make a second system directly, but rather, we'll
implement the random system generation work before we move to galaxy. This
will cover all future systems, without needing to store them one by one. We
can use what is currently available for the initial system generation work,
and then add more rules about system generation once we get to
story/mission/game progression."

So Wave N7's hand-made second system is dropped (165df63fe). A SYSTEM
GENERATOR will produce the same 512-byte record NAV reads, from a seed,
using only what exists today, held to the proofs the authored sample
system KESTREL passes. It comes before the galaxy's lane map and run loop.
KESTREL stays as the reference. The plan for it is named as
`REGULUS-GALAXY-PLAN.md`, "being written"; it is not in the tree at
165df63fe.

## Tested and not tested

What was run, by whom and where, as the record states it. "Host" means the
reference tools and harnesses on the development machine; "MartyPC" the
emulated 5150 twins (`os8088_5150_cga_gla`, `os8088_5150_herc_gla`) and
the XT with a VGA (`os8088_xt_vga`).

| claim | evidence | where |
|---|---|---|
| the simulation equals `rrsim` | guest blocks equal after every step; checkpoints and final CRCs | MartyPC CGA and Hercules (6.4, 17.18); VGA in the bad scene and N6 nav bench |
| NAV equals `rrnav` | 48,000 fuzzed ticks under unicorn; 374 MartyPC steps; a recording replayed | host and MartyPC CGA/Hercules (17.19); 12,000 more fuzzed ticks after N6 (17.20) |
| the renderer equals `rrrender` | `rrexact.py`, 163 scenes on all four paths and the glass (17.9.2) | MartyPC |
| frame costs | the bad scene and the navigation bad scenes, 240 / 763 host-stepped frames | MartyPC, three machines |
| the explosion and field | FLT equal to `rrsim` packet by packet | MartyPC, three machines (12.10.6) |
| kern_mega | Bochs (real-mode and protected-mode brackets), 86Box mr286 (real mode) | 6.3 - **Phase 2's spine on Bochs real mode only** |
| sound | batch and service costs; the chatter rule | MartyPC, Hercules with AdLib (14.6) |
| memory ceiling | `tools/heapmap.py` on a booted desktop | QEMU, with the four drivers (2) |

**Not run, as the spec lists it** (6.3, 17.17-17.20, and 2): a real 5150
or any physical machine; an EGA (MartyPC models none - its path was run on
a VGA); kern_mega for Waves N4 and N6 (no session ran there) and a
protected-mode bracket for Phase 2's spine; 86Box for any Phase 2 wave; a
286 with 640KB alone; a miss on a machine whose disk really is out; the
game launched on the QEMU machine the ceiling was measured on; a mounted
hard-disk volume; the pirate's hail answered in the
viewfinder after the drop-out pin; panel paging; the dock's launch (not
built). The decision measurements D1 to D5 of combat plan 2.1 are not
reported under those names; related figures are in REGULUS-SPEC 6.4 and
8.3, and D3 (the Hercules view size) is still described as start values.
The final pass - the soak union, `test-full`, per-adapter frame rates,
flicker and pacing - has not been run.

## What the record does not say

- When each of the combat plan's Waves 1 to 6 began and ended: the commits
  name features, not waves.
- The kernel bytes K3a cost on the four budgeted kernels, which Wave 0 was
  to report (combat plan Wave 0).
- Pictures: the spec and plans point at mock-ups and screenshots in
  session scratch directories (for example nav plan 17.5's and
  REGULUS-SPEC 17.20's `n6/look/run1/`); none is in the repository.
- Whether `REGULUS.O88` has joined `$(SHIPIMGS)`: plan 13 leaves that to
  the owner once Phase 1 is playable, and the record does not say it has.

## What comes next

As the plans and the newest decision put it, in order:

1. Watch whether the renderer intermittent comes back now that packets are
   written at the frame's end (the entry on the owner's eleven).
2. The system generator, per REGULUS-GALAXY-PLAN.md once it is written
   (nav plan 18.4). The props are built (Wave N7, above); the generator's
   STATION variants among them are its step.
3. Wave N8: the waste items are taken (above); the levers decided,
   kern_mega's session, then the final pass once.
4. Phase 3: the galaxy's lane map and the run from start to death.

## The cockpits, part 1: a cockpit for each ship (2026-12-07)

**What the owner asked for.** From the mock-ups' last round: *"start the
cockpit build with the recommended scheme"* - every ship its own cockpit,
one layout for all eight (*"if we can make it distinct in mono/cga, then we
can go with same positions"*), the art stored small on disk and composed
for the picked ship at run entry - and the layout changes he had approved
picture by picture: the strip's white line gone and its text centred,
Hercules' bevelled bow wells, the message line clear of the panels, the
panels moved in, the HIT lamp under a gap, the target's gauges mirrored,
ARMOUR a third gauge (*"I do like the three gauge look"*), the routing
three fixed states shown at once, FPS on a key.

**What was built.** The art stopped being a bitmap in VID. `rrpanel.py`
draws each layout and each ship as before, but its canvas now RECORDS the
drawing: every call becomes a few bytes of ops (rectangles, spans, paths,
trapezoids, repeats, a mirror for the Hercules' two side panes). A part of
`REGULUS.O88` holds all eight ships' ops and a material table; the door
reads it into the slot STN uses only at a station, and at the flight's mode
set a small composer (about 1.9KB of 8086 code) draws the picked ship and
encodes it into the same stream VID always expanded - now kept in a 5KB
buffer at the end of MODELS, so it survives every door.

**Decisions on the way.**
- *Where the composer lives.* COMPOSE's frame was the first home; on the
  CGA the title screen's turning ship draws into that frame before the
  flight starts, so the composer was gone by the time it was wanted.
  Slot M4 is empty in every mode that shows the cockpit - and costs nothing.
- *Where the stream lives.* VID's bss is zeroed at every load, and the
  bracket unloads everything at its end, so a cockpit there would be
  recomposed at every door. MODELS grew 5KB instead; slot V shrank 3KB.
- *The 8x8 rule* is enforced, not trusted: the build draws every ship's ops
  the way the guest will and compares the picture pixel for pixel.
- *Twelve rows up, not 32*, for the encoder's search: 1-5% more resident
  bytes for a shorter run entry.
- *F7 as well as F12*: the owner's 5150 keyboard has no F12.

**Discoveries.** The guest composer first produced a cockpit with whole
panels missing on MartyPC while passing under Unicorn: its bss was not
zeroed, and slot M4 held what STN had left - Unicorn's memory starts at
zero. Unicorn (`tools/rrckemu.py`) still earns its place: all 24 streams
are checked on the host in seconds.

**Measured, and not as predicted.** The disk cost is 13.3KB packed (the
code included), not the predicted 8.3KB; the resident art is 2.1 / 4.2 /
4.6KB worst (CGA / VGA / Hercules), as predicted. The run entry is 1.9-2.8 s
on the CGA, 5.7 s on the VGA and 4.6-5.9 s on Hercules - four to five times
the prediction. That is the next thing to fix (the raster's per-row setup,
and the overdraw of the console under the panels).

**Pictures** (session scratch, not in the repository): `cockpit-built/
built-<adapter>-<ship>.png`, the eight ships on each adapter as MartyPC
showed them, beside the mock-ups' `*-r2-ship-<ship>.png`.

## Run entry: LOADING..., and the music kept going (2026-12-07)

**The report.** The owner, on real-speed emulation: run entry froze the
music on a note and showed nothing for 1.3-5 s while the cockpit art was
composed. *"We can afford to load here, but we need to tell the user what
we are doing, and not freeze the music. 'Loading ...' is fine."*

**What it was.** Nothing serviced the sound while the composer ran: its
far call is the spine's, and none of its loops polled. Measured on MartyPC
(PILGRIM, the title to 40 ticks of flight): the longest gap between sound
services was the composer's whole run, 2.0 s on the CGA, 5.1 s on the VGA
and 4.3 s on Hercules. A NEW RUN had a second one, NAV generating the
galaxy at its INIT: 1.0 s.

**What was built.** The spine writes a poll vector into the composer's
header (`RRCK_POLL`) and the composer calls it before every op and every
encoded row; NAV's generators poll once an attempt, a node, a candidate.
Gaps now: 70-78 ms inside the composer, under 200 ms anywhere in run entry,
133 ms in a NEW RUN's generation. `LOADING...` sits in the middle of the
view while the composer works. A module read off the disk now keys the
voices off first, as a file transfer always did.

**A discovery.** The first Hercules version put the message on page 0 and
the composer never returned: the Hercules encoder reads the card it drew,
the view included, and a SKIP in the view assumes zeros - at the message's
first byte it emitted a zero-length skip for ever, writing past its buffer.
On Hercules the message goes on page 1 instead. And the first write to
page 1 landed on page 0: the kernel turns page 1's decode on only in its
page call, so the spine selects page 0 once before it writes page 1.

**F7 is the FPS key.** F12 does not exist on the IBM 83-key keyboard, and
the owner confirmed F7 works on theirs; the F12 binding is gone.

## A flight is what it is: the face that should not have been there (2026-12-07)

**The report.** *"Started a new run, and an enemy pilot picture popped up
then disappeared. We started out with 'skirmish only' so I think we built
around 'skirmish' - but really, we should clean this up. There are going to
be multiple enemy pilot arts, and modes are not 'skirmish but then
overwrite with this other thing'."*

**What was actually happening** (MartyPC, frame by frame, stops before and
after each frame's ticks, on CGA, Hercules and VGA). The owner's guess was
right in spirit and wrong in the one detail that mattered: FLT never set a
run's flight up as a fight - `fl_setup` with `RRSNF_SYS` spawns nothing.
What was a Skirmish was everything AROUND the setup:

1. **The door set up a fight nobody asked for.** FLT's INIT with no
   scenario flew "fighter v fighter, seed 1" - so at the title STATE held an
   enemy (`SF_ENEMY`) and `RRST_FIGHTS` was already 1.
2. **"No enemy" was the flagged exception.** The instrument block's
   `RRSIF_NOTGT` says NO target, so a block nobody had written - all zeros -
   reads "an enemy is there".
3. **The cockpit is drawn before the flight exists.** A flight is set up by
   FLT's next TICK after the request; the mode set (VID's `vid_pinit`) runs
   first, and it chose the TGT well's portrait from that unwritten block.
   KRAG went into the well at the mode set and the first frame's HUD took
   him out: on the 5150's CGA the face was on the glass through the 0.3 s
   mode set and one frame (four ticks). Since NEW RUN existed (G4, the day
   before) and for SETUP's SYS flights since N6.
4. The same root showed up in three more places nobody had reported: the
   **music** keyed `SYSTEM | FIGHT` (combat) for the first service of a run
   (the stale STATE's enemy); a run begun after a Quick Skirmish **spoke a
   START line** (`COMBAT MODE ENGAGED`) at an empty system - FLT's setup
   resets the COMM serial and VID read 0 as a START, past the guard 18.25.3
   had put in; and every setup counted as a "fight begun", which is why that
   guard existed at all, while an INTERCEPTION - a real fight - counted as
   none and never spoke its START.

**What changed.** A flight is set up as what it is (SPEC 12.8.1): EMPTY
with no scenario, SKIRMISH, SYSTEM - only a SPAWN begins a fight, and
`RRST_FIGHTS` counts spawns (`RRST_SETUPS` counts setups, NAV's segment
epoch). The instrument block now says WHO is in the TGT well
(`RRSX_TPILOT`, 0 nobody - positive, so zeros show nobody), and the mode set
shows nobody while a flight is asked for and not set up. VID's 18.25.3
guard is gone (dead: the counter cannot move without an enemy); SHL's and
`ring_to_rrc`'s patch of the recording head's enemy byte are gone (FLT
writes 0FFh for anything that is no Skirmish).

**Pilots as data.** The enemy's PILOT is now a property of the spawned
enemy: byte 10 of the spawn record, `epilot` in the block (RR_SIMVER 24),
picked by the run's generator from faction and tier (`rrnav.pilot_for`:
one row today, KRAG) and looked up by id for the portrait and the lines.
The art itself stays on the cockpit route; this wave built only the id and
the lookup, with today's portraits as the first entries.

**Measured** (the first frames of NEW RUN 2A17, `/tmp`-scratch strips, not
in the tree): before - TGT well 438 (CGA) / 781 (Hercules) pixels off the
blank at the mode set, the music key 85h (combat) at the mode set on all
three; after - 0 pixels and key 05h from the first stop. An injected
interceptor: pilot, class and START on one cockpit frame (frame 0 or 1
after the packet's, a Hercules follower frame), the well dark and the
fields gone on one frame at its death.

**Tested**: `regulus-run-new` on all three adapters, red with each half of
the old order put back; the lockstep rows and the soak scope at the end
(see the hand-back). **Not tested**: CONTINUE's and the arrivals' first
frames on a real 5150 - MartyPC only.

## The front screen, Layout A (2026-12-07)

**What the owner asked for.** Out of the mock-ups' second round: R2
"LICENCE" with his changes - the title centred between the view and the
block under it, a crown each side, the planet's limb behind the turning
ship, the ship's stats in the view's upper corner - and colour on VGA
(*"keep it a bit more visually interesting"*). He agreed the two small
renderer rules that make the planet free: *"Layout A looks good, with the
renderer change."* The demo stays the cockpit's; playing it in the view
is recorded as an option (SPEC 15.9.4).

**What was built.** The slot box became a pilot's licence card with
VANCE's portrait, the coloured foot bar, the cyan frame, the ramped title
with its crowns, the class's name plate and six bars in the view, the
planet's limb at its foot (SPEC 15.9). Under it, SHL's page mechanism grew
the general parts the next pages will use: a colour map per card, mode 0Dh
written in colour through plane groups, a glyph-row ramp, SHL's own glyphs
and native-format tiles, tall rows, bar rows. R3D grew the KEEP rule and
the dust's exclusion box, reference first (SPEC 11.3.5).

**Decisions on the way.**
- *The plate's labels in the 8x8 font*, not the mock-up's 4x6: three
  letters and four bar cells fit the 72 pixels left of the ship's box, and
  no small font had to come to SHL.
- *Bars of four cells of two segments*, a cell coloured by its place on the
  ramp - one ink a cell, so the bars are glyphs and need no second putter.
- *TURN* is `rrship.bars`' degrees a second (from `turn_k` and
  `turn_rate`), as the brief corrected the mock-up.
- *The EGA gets its own map*: violet1 and steel1 are dark grey there, so
  the bar is violet2 (light magenta) with black words and white keys.
- *Hercules' card rows are eleven scanlines tall* so the 48 x 44 portrait
  is whole; the text sits in their top eight.
- *The licence's text has its own reference* (`rrtitle.licence_lines`):
  `rrship.py` was the inventory agent's file.

**Discoveries.** The keep rule's first cost measure showed R3D DEARER with
the planet kept than without a planet at all - the planet's projection ran
every frame to find a box that never moves; the record's disc and box are
now copied back when the record is the one seen before. A page mode's R3D
blacks both views at its first draw after a mode set, which wiped the
plate the title had just drawn: rows inside the view now wait a frame. And
the plate outlived the title on OPTIONS and SETUP (R3D never erases it), so
a page's in-view rows go when the next page opens. rrexact found an old
disagreement too: one respawned dust particle after a hard yaw on the
Hercules' view, with neither new flag (filed under Owed).

**Measured** (SPEC 15.9.5, 11.3.5). Exact: the page pixel for pixel on four
card set-ups, R3D's keep scenes and every older group. Not as hoped: the
title's open is 2.2-3.2 times what it was (519 / 726 / 691 ms), because
most of its 270-310 cells are runs of one; and on a lone Hercules the idle
title costs 6.8k cycles a frame more than the ship alone (CGA and VGA are
cheaper than before). Both levers are written down.

**Pictures** (session scratch, not in the repository): `title-built/
built-<adapter>-<state>.png` beside the mock-ups' `r2-<adapter>-A-*.png`,
and `ega-*.png` (the VGA's bytes through an EGA's palette).

## The outline that the pilots ate, and the shared gauge (2026-12-07)

**The bleed.** The owner saw "something bleeding into the viewscreen's
white outline bar" on VGA. MartyPC's XT VGA showed it at once, zoomed: the
white line at x 31 and 288 was missing for exactly the portraits' 28 rows.
A portrait is 24 pixels half a byte in, so its blit's four whole bytes a
row cover four pixels either side; when the panels moved 8 px in, the
view's outline fell inside them. The blit now merges its edge bytes. CGA
and Hercules portraits start on byte boundaries and never bled; all eight
ships checked on all three.

**The shared gauge** (the weapons plan 12.5, `RR_ABI` 45): a label and a
0..255 bar, on the readout row on the CGA and VGA and in the empty well
under the readout on Hercules. NAV puts the jump spool (`JMP`) and the
drive's recharge (`CHG`) on it; the spool's length is not stored, so NAV
works it out from the drive as the spool did. Driven on MartyPC on all
three adapters: `JMP` filled over the spool, `CHG` over the recharge.
`DRW` and `HOT` are a contract for the weapons wave.

## The cockpits, part 2: the scans (2026-12-07)

**The report.** The owner, on Hercules: the power routing (SHIELD BALANCE
WEAPON) drew over the scan after coming back from the full scan, the
return redrew the whole screen, and the compact scan was still not in the
right panel alone, as he had decided in the design rounds.

**What MartyPC showed.** Driving it on the emulated 5150 with a lone
Hercules, frame by frame after the S that closes the full scan: the
screen went BLACK six frames in, the cockpit came back a band at a time and
the instruments last - a mode set. The cause was one line in each of two
places: the S key closed the viewfinder, and the same frame's viewfinder
routine, finding nothing open, closed it again. Two SYSTEM requests; the
second, SYSTEM after SYSTEM, is what a mode set is for. It happened on every
adapter on every return, and it had hidden a second fault: without it, the
CGA's view kept the viewfinder's text (one page: the renderer copies only
what it draws), so the close now blacks the view there, as the station
screens already did. The routing over the scan was VID's follower page -
on a mode with two pages each instrument is drawn on the second page one
frame after the first, from the same reading - replaying the routing onto
the page NAV had just put the form up on.

**What was built.** The compact scan takes the right block alone, its box
read off the art's own bevel (so it moved with part 1's panels, which NAV's
boxes had not), and SPD, NRG and PWR stay live. A ship's compact scan shows
hull, shield, weapons, speed and threat. The S rule is the owner's: a
compact scan that came up by itself takes S to the full scan; in a fight
the first S brings up the compact scan and the second the full one. The
compact scan stands under the full scan and is there, untouched, when it
closes - so the return redraws the view and nothing else.

**Measured** (MartyPC, the 40 frames after the closing S): on CGA from 27
frames changing and a whole-screen flash to 11 frames inside the view and
the message slot; on VGA from 30 frames and 364,000 changed pixels to 7
frames and 25,000; on Hercules from 24 frames of whole-screen transients to
9 frames in the view. The checks were broken on purpose (the double request
put back) and went red on CGA and Hercules.

**Not done.** The mock-ups' combat Form B (a four-line form that leaves the
readout row live) - a fight's form still closes at the next threat, as
before. A pre-existing glitch seen while testing: with a station local and
an enemy in contact at once, the strip's SYSTEM - PLACE field reads
`KESKESKESK` on every adapter (`RRSI_LNAME` shares its bytes with the
enemy's shield).

## The front screen's speed follow-ups, and the plate cut by a page (2026-12-07)

**What was asked.** The two levers Layout A's entry left written down: a
run of glyphs of SEVERAL colours, to bring the title's open (519 / 726 /
691 ms) back towards 300 ms; and a per-band union for the dust, for the
6.8k a lone Hercules' idle title costs over the ship alone. Then, in the
middle, the owner's bug report: *"After letting a demo run, there was a
flashing line beside 'Wren' in the upper stats box."*

**The plate (SPEC 15.9.1).** Reproduced on MartyPC by reading both VGA
pages at SHL's frame entry, title -> demo -> title: one page had lines cut
out of the plate - SPD's P, HUL's U, HLD's dashes. The first frame after
the mode set back from the demo is drawn with the DEMO's packet into the
title's view, and whatever a page last held is erased at its next draw:
one frame after the plate was drawn on it. OPTIONS' dust did the same,
four pixels on both pages. The plate now waits on every opening of the
title until R3D has drawn every page with the title's own packet; the row
checks the title back from OPTIONS and from the demo, and was red (17
failures on VGA) before. Nothing was being cleared every frame: the fix is
an ordering, not a clear.

**The run of several colours (SPEC 15.9.7).** Built twice. The first
version gathered each cell's glyph rows into a buffer and converted them
row by row - CGA's open went to 425 ms, OPTIONS got 17% SLOWER, because a
stretch of one colour paid a cell's gathering for nothing. The second
converts a cell's rows straight into card bytes through its colours, and
runs of ONE attribute stay on the old putter: CGA 417, Hercules 584, VGA
623 ms, every key and every other page as before. The prediction of ~300
ms was wrong about what the open costs: traced instruction by instruction,
the run's fixed cost was a small part; the scanline writes, the black
round the view and the walk are as large, and spread.

**The dust's band union (SPEC 11.3.5).** Built - reference first in
rrrender, then a patched CALL and JMP in R3D so flight never ran it - and
it worked as designed (10 of 16 particles a frame turned away on the
Hercules' title), and bought nothing: `r3_inliva` already tests rows first,
so what it saved per particle the band test and the table spent. Taken out,
with the numbers in the SPEC; R3D's bytes are as they were.

**Measured, and not.** MartyPC throughout: rrshlbench before and after on
CGA, a lone Hercules and VGA (the title's keys and, new, every other page
from the front screen), rrtitlebench for the dust. The VGA open's transient
pixels went from 0-128 to ~222 (a 16-cell scanline between its planes);
not removed. The EGA, a real 5150 and a real VGA were not used.

## One renderer on the disk, the rest as what differs (`RR_ABI` 49, 2026-12-07)

**The question** was the owner's: *"Could the different renderers share
most of their code once, and only need to load the differences? They could
still end up in one 'slot' in ram for performance."* The disk and RAM study
had measured that four R3D builds were 40% of `REGULUS.O88`, and that a
byte diff of two builds found little in common - not because the code
differs, but because nearly every shared routine names an address that
moved. The assembler already knew the answer: its listing says which
source line emitted which bytes. Lining the two listings up line by line
(same source text, same length) finds 26,000 of R3DC's 27,765 bytes in
R3D. Store those as "the same as R3D's, plus this small step" and the
step is mostly zero, which LZ4 packs to almost nothing.

**What was built.** `tools/rrdelta.py` writes a build as a delta (the
image in its own order, the aligned bytes as differences, a list of runs,
the base's id) and refuses to write one that does not rebuild the module
byte for byte. The spine reads the delta into the module's slot as it
reads any module, reads the base into slot M1 (empty at the first door),
and adds the base's bytes in one pass - 113 bytes of code. The slot ends up
holding exactly what nasm assembled, so nothing at draw time knows. The
base is R3D's Hercules-beside-a-colour-card build: the cheapest base by
the measurement (39,985 packed bytes for the four, against 40,986-45,765
for the others), and the owner's 5150 is the machine that pays nothing.
VID's two other builds went the same way, and then SCR against NAV - NAV
is already sitting in its own slot when SCR is read, so that one costs no
extra read at all.

**The cache that held everything twice.** The same study found the module
cache never saved memory: sized to hold every mode module on every
machine, it was a 38KB second copy of NAV, SCR and the debugger. NAV and
SCR now live in their own slots like the renderer does. The rule that
allows it - INIT must give on a used image what it gives on a fresh one -
was checked the direct way: after a flight, every EXIT and a door, their
images are compared with the built files byte for byte.

**The debugger left the release.** The owner decided mid-work that DBG
is a developer's tool: *"it doesn't have to fit on the release disk (you
can test debug builds off a 720k disk), or in ram."* `make regulusdebug`
builds a package with it into its own tree; the shipped one has no DBG at
all, and Shift+F10 there does nothing.

**Measured** (host, one tree each side, origin's work merged):
`REGULUS.O88` 223,788 -> 163,228 bytes - **222 -> 163 of the 360KB disk's
354 clusters**, 59 back toward the owner's goal of the whole game,
first-person missions included, on one 360KB disk. The launch claim and
the spine 314 -> 275KB of the 454KB ceiling. Door times on MartyPC are in
REGULUS-SPEC 7.5.

## The inventory's speed pass: the hull like the renderer, the text in one pass (2026-12-07)

The inventory was still opening in 0.6 - 1.4 s. The previous pass had left
the per-row work in a general run writer; this one gave each kind of
drawing a writer shaped for it, and checked every step against the old
build's pixels before measuring anything. That check was new: a unicorn
harness runs STN's real drawing - not the stubs the unit row uses - for
every class on CGA, a lone Hercules and a mode 0Dh modelled down to the
latches, and compares the card. It caught two bugs of its own making on
the way, and one old one: a cell's count took the high byte of its
number from the last glyph row drawn, which a real font's blank eighth row
had always hidden.

**The hull** now walks its edges as the renderer does - a list kept in x
order, one sweep a row that opens a span at the first polygon entered and
closes it at the last left - and fills the row with a writer that knows
only black, the hull and the one column a row it must read. The hull's
rows fell 214 -> 124 ms on CGA for the WREN. They are still not the 37 ms
the renderer's price promised: four to eight edges a row, each a 32-bit
step and a sift, cost more than the fill does.

**The text** was the open's largest part. A cell is a whole card column,
so it needs no mask and no read: each glyph row goes through the table
once into a canvas of rows, and each row goes to the card in one block
move. On 1bpp and CGA a run can now change colour mid-line, so a panel
line is one put, not two. Then the smaller puts followed the same idea - a
fill is a value a row, a frame's line a pixel a row, a cell its text rows
and two fills - and SHIP's outline came from spans instead of bit rows.

**The page copy** went altogether: STN draws on the page on the glass,
nothing flips while it is up, and the flight redraws both pages when it
closes, so copying every open, Tab and key to the hidden page bought
nothing (on Hercules about a sixth of an open).

**The Hercules "76 pixels"** that the page check allowed turned out to be
the check's own: MartyPC's Hercules picture starts 16 pixels into the card
line, so the region read at the card's x ran past the panel's gutter into
the grid area, where an ATLAS's hull - unlike a WREN's - reaches the left
edge and is drawn after the moment sampled. Read where the picture has
the panel, the check is exact.

Measured on MartyPC (WREN / ATLAS, ms): opens CGA 620/943 -> 375/652,
Hercules 1,051/1,413 -> 514/796, VGA 711/1,066 -> 368/650; Tab to SHIP
422 -> 284, 887 -> 366, 561 -> 231 and to PARTS 322 -> 180, 817 -> 324,
462 -> 155 - both now under the figures from before the tabs. The WREN
opens are within a quarter of the 0.3 / 0.5 / 0.3 s budgets, not inside
them; REGULUS-SPEC 19.14.3 has the table, where the rest goes, and the
bytes (STN +1.6 KB, its slot and the cache row +2 KB each).

## Arms, wave A0: one table before any new gun (2026-12-07)

**The user story.** The owner picked eighteen weapons and seventeen
utilities over three rounds (REGULUS-WEAPONS-PLAN 9-12) and asked for the
foundation first: a place in the simulation for what they need, one table
every weapon is a row of, a ship record that says what is fitted - and no
new gun firing yet.

**Decisions and what they rest on.**

- **STATE grows itself.** The plan proposed a fixed 12KB STATE with FLT's
  scratch at 11,264. The owner's memory rule ("take what it needs, only,
  and when we need more, grow it") pointed the other way, so STATE's size
  joined the slots as a DERIVED number: `rrbudget --emit` reads FLT's
  scratch lines and writes `RR_STATE_KB`, and `RRST_PRIV` follows the RUN
  block's end. Today that is 10KB with 9,745 bytes used - the re-layout's
  +1,024 bytes of start state fitted inside the 2KB the last growth left.
  Writing it down found a hole in the plan's arithmetic: FLT's checkpoint
  buffer is `RRST_SIMMAX` long (it also parks a recording's start state),
  so the bigger start state costs FLT's scratch 512 bytes too.
- **The free fields became the table's.** A bolt's fuse, a missile's lock
  and its turn were constants in FLT (`BOLT_FUSE`, `LOCK_T`, `MSL_TURN`);
  the plan's 1.2 had already named record fields nothing read. A0 made the
  fire paths read them, and gave every bolt and missile slot the MOUNT that
  fired it (a flag bit that was free), so a slot's pierce and fuse are its
  own weapon's rather than "the first mount of its kind".
- **Today's three are rows, byte for byte.** FLINT is the WREN's beam,
  SAKER the MASTIFF's bolt, LURCHER the missile; the enemies' weapons are
  the same rows with their tuning over them. The proof is the recordings:
  every recording whose ships kept their weapons was regenerated and its
  stream of inputs is the SAME, tick for tick - the bot, which reacts to
  everything, flew identically - while MASTIFF (rack 3 for 4), LANTERN and
  MAGPIE (FLINT for their own beams) changed, on purpose.
- **Zero means stock.** The ship record v4 names weapons and utilities by
  id, but a fresh run's record is zeros on the guest until its first save,
  so 0 in a mount means "the class's stock fit, with its stock upgrades",
  and `0FFh` means empty. The PARTS wave writes explicit ids when a player
  changes anything. The only new guest writer is SHL's first save, which
  fills the reserves.
- **The guest's table is generated.** `rrarms.inc` comes out of the same
  Python table as the host's numbers, and a unit row assembles it with nasm
  and compares the bytes - with a red arm that changes one row.

**Measured.** Bytes (the build's own lines): FLT's image 17,362 -> 17,475
(+113), its scratch in STATE 897 -> 1,409 (+512); SHL 14,006 -> 14,101 and
its bss +520 (the F9 buffer holds the bigger start state); STN 11,934 ->
12,563 (+629: 32 more item rows); the spine 10,288 -> 10,470 (+182: the
fence's fit masks and rule); the launch claim 287 -> 289KB. The block 371 ->
375 bytes, the stat block 46 -> 48, the save's run part 228 -> 260 (the file
still 4,608), every recording +512.

**Tested**: the host references' selfchecks and the regulus unit rows
(the save fence's new red arms run on the spine's own code under
emulation); ONE scoped pass at the end, `soak -k 'regulus*' -k
't_regulus*'` on MartyPC, 33 rows: 32 green at once, `regulusflight` red on
its own read of STATE (it took 1,024 bytes and the checkpoint words now sit
at 1,032), green with that read widened - the guest's FLT lockstep against
`rrsim` on every class, the frame's lock lamp, the save and hold rows all
pass on the new layout. **Not tested**: a weapon id, an upgrade or a
utility in a record on the guest - nothing writes one before the PARTS
wave.
## Text by topic: words read when a screen needs them (Wave H3, 2026-12-07)

**The story.** The owner wanted "a good amount more text" - ship
descriptions, tutorial pages behind H, a backstory conversation at the
first station - and wanted it cheap: loaded when needed, never resident.
The plan's answer (REGULUS-SHIPS-PLAN 4.2) was a TOPIC part per subject,
read at a door into a window of MODELS the console form's save-under
already owns, since the two are never on screen together.

**What was built.** `tools/rrtext.py` learned topics: four text files under
`apps/regulus/art/topics/`, packed into four parts (5,427 bytes, 4,255
packed). The new thing is that the host WRAPS them: each paragraph is
stored once with a list of line lengths for a 40-cell box and another for
Hercules' wider one, so a guest page walks lines and never measures a word.
Key names are not typed into the words: `{THRUST}` becomes `A AND Z` by
reading the spine's own `rr_keys`, so the keyboard rework the owner has
promised will move the tutorial with it. The spine gained a topic byte per
mode row and about 250 bytes that read a topic at a door (`rr_tpld`).

**A discovery, and a decision deferred.** The plan priced a topic change at
"one part read, about 0.4 s". Inside the bracket nothing is read on any
kernel (kern_mega's real-mode bracket refuses), so a topic needed mid-game
is a RETURN DOOR - measured elsewhere at 2.8-4.1 s. And since every scan
writes the shared window, almost any run clears it. So the rows got two
flags: SOFT (read at a door, go without inside) and CLOB (this row's frames
may write the window). The title reads SHIPS softly at every door; the
flight rows clear it; nothing yet makes a miss common. Whether to spend
about 5.4KB of RAM holding the topics in the module cache - turning every
miss into a copy - is put to the owner as Q14, to decide when STN's screens
start reading words.

**Tested.** `t_regulus_text` (the reference: packing, both wraps, the key
table against the spine, three red arms) and `regulus-topic` on the CGA
5150: the window equal to the pack byte for byte at the first door, empty
after a flight, untouched on the title inside the bracket, read again at a
later door. Its red arm (the CLOB line removed) failed three checks. The
disk: 164 -> 168 of 354 clusters.

## Words in RAM, and NEW RUN's five pages (Wave H5, 2026-12-07)

**A decision taken on a measurement.** H3's topics were read at a door into
a window the console's save-under shares, so any scan cleared them and the
next screen that wanted words had to leave the game and come back - 2.8 to
4.1 seconds. The manager decided (provisionally, the owner's question kept
open) to hold the four topics in RAM: a 5KB store rrbudget derives and
WARNS about past 12KB, filled at the first door, copied into the window at
any mode change. Then HOLD and STATION could name their topic at no cost.

**The story.** NEW RUN had one page, a seed. The owner's flow is five: the
Crown Exchange (a stub, for now), the ship ("lets them try it out first",
with the locked ones shown and priced), the pilot ("that will become the
portrait"), the perks (a stub) and the seed - "seed entry is debug only".
Esc steps back one page.

**What was built.** One row-table page with five steps rather than five
pages: a step changes only the cells that differ, so moving between them
costs 115-243 ms on the 8088 against the 405-605 ms of opening the page.
The ship turns in the title's view with its stat plate; the words are the
SHIPS topic's, wrapped on the host to 34 cells for the 320-wide cards and
57 for Hercules. The first save of the run now writes what rrship.new_run
says a run starts with - the pilot, 500 credits, the arrival step and the
pilot's cargo - where it used to start with nothing.

**Discoveries.** The Hercules width was first 58, which made a card row 65
glyphs: SHL's line buffer is 64, and the 65th character wrote over the
first cell's attribute, leaving a few pixels wrong in the portrait's column
on every Hercules step. The pixel-exact row found it at once; a first
guess (incremental redraws of tiles) was wrong and was taken out again.
And a heading that got shorter between steps left its old ends on
Hercules, so every heading is padded to the same twelve cells.

**Tested.** `regulus-newrun`: every step on CGA, Hercules and VGA against
the host's model pixel for pixel, the two refusals, debug mode's typed
seed, the run as WREN and its first save against rrship.new_run.
`tools/rrshlbench.py`'s new `newrun` steps measured the opens and the
transient pixels (none on CGA or Hercules). The rows that start a run by
keys were re-pathed through the pages with debug mode on.

## Arms, wave A1: the split, and the weapons that were only numbers (2026-12-07)

**The user story.** With the table in place (A0), the first weapons the
owner picked that need nothing new from the engine should fly, and every
hit should honour the weapon's SPLIT - more against shields, or more
against hull - so that a shield-stripping bolt and an armour-breaking
torpedo already feel different before any new mechanic lands.

**Decisions and what they rest on.**

- **The split's arithmetic is the raw damage, carried through.** The plan
  said "one MUL a part, and one DIV to carry the remainder into the hull's
  scale". Done literally on the SCALED remainder it rounds twice and a
  2-point THRESHER on a bare hull would do 1, so the rule works in raw
  units: the shields take (dmg x s) >> 3; if they cannot, the hull takes
  ((dmg x s - 8 x shield) x h) DIV (8 x s) - with no shield that is exactly
  (dmg x h) >> 3. Every product stays under 64K, so FLT does it in 16 bits.
- **A shield of 0 never "holds" a hit.** A tiny hit scaled down can round
  to 0; without the guard a shieldless ship would be immune to it.
- **Split 0 is the old code path, untouched.** Every stock ship and every
  enemy has split 0 today, so every recording replayed tick for tick: the
  regenerated files differ from the old ones in one byte, the version.
- **Which weapons are "data"?** LONGSHANKS, SERPENTINE - and ROOK, whose
  lock and turn A0 already read from its record, so only its split was
  owed. Everything else in the roster waits on a mechanic of its own.
- **A fitted player has a name.** No class carries these weapons as
  stock, and the guest's own derivation of a fitted mount is the PARTS
  wave's, so the recordings needed a way to say "a CORSAIR with a
  LONGSHANKS": `corsair.lsh`, `atlas.x.rok`. The bot flies any of them
  unchanged - it already reads its aim and fire rules off the record.

**Measured** (MartyPC, CGA, the planet scene, a MASTIFF with SERPENTINE
against the same fit on the tree before): the split costs +71 cycles a
frame on the mean of the ticks, nothing at the worst tenth. FLT +84 bytes.

**Tested**: `rrsim --selfcheck` (eight worked hits), the regulus unit rows
(the fitted recordings with a red arm: the reference without the split
parts from them), and once at the end `regulusflight` (its new 3d leg: the
three fitted ships lock-stepped against `rrsim`, with the split and the
stock mount as red arms) and `regulusexact`. Looked at on CGA, VGA and
Hercules: LONGSHANKS's two lines, SERPENTINE's bolt, ROOK's mark.
**Not tested**: a fitted weapon chosen on the guest (A4).

## Stations in general: shops and services (`RR_ABI` 62)

**What was asked.** The owner's words: stations offer varying sets of
services, and only at a station; a normal station is a menu in the
viewscreen; upgrades are bought and belong, utilities and weapons take a
slot and are swapped from the hold for a smallish fee; armour does not
wear, hull costs credits; ammunition is a rack and a reserve for about
four fights; two fuels bought at stations, jump fuel stocked by tier; a
simple market; every open number in ONE table for the owner to tune.

**Decisions.** *A station is computed, not stored*: its record (services,
jump fuel, the price level, a market's stock) is a pure function of the
system record's seed and tier and the station's POI, made again by STN at
every open - so no generator module, no GENVER, no new saved bytes, and
the sim lane writes one byte (`RRSL_STN`) when the dock exists. *One
table*: `rrship.STN_NUM` holds every price, odds and percentage, and the
guest's are generated from it. *Greying is always a fact*: the station's,
nothing to do, or the bank's. *A swap is one in, one out*: the old weapon
goes into the cell the new one left, so a swap never meets a full hold,
and an upgraded weapon taken off becomes an ARMOURY instance (the A0
contract), which the spine's fence now admits. *The ship record is ahead
of the flight while docked*: FLT's live block is what a save copies back,
so STN sets `RRSL_REFIT` and the launch (H7) owns applying the record
before the next save. *Upgrading a stock mount makes it its weapon* - the
stock fit's upgrades kept, its own rack from then on (an owner question).

**Discoveries.** Two old assumptions broke on the fitted record: STN's
`st_fit` still treated the mounts' bytes as PART ids (a SAKER fitted read
as a QUICK DRV), and nothing applied the SHIELD's and PLANT's upgrades to
the screens' numbers - both found by the first fitted cases in
`t_regulus_stn`. The 8086's 16-bit `MUL` clobbering DX lost an instance's
second upgrade in its value until the unit test priced a swapped-off
SAKER.

**Bytes.** STN's image 16,021 -> 23,899 (bss 6,175 -> 6,473): the station
record and services ~1.7KB, OUTFIT and the slots ~3.2KB, the market ~0.9KB,
the arms' rows (`rrarms.inc` without its engine records) 0.9KB, strings
and tables the rest. Slot M4 22 -> 30KB and the cache row 16 -> 24KB
(rrbudget), headroom 146KB; about 6KB more on the disk (lz4).

**Tested.** `t_regulus_stn` (host, unicorn): the station record over
generated systems; every entry's panel, line and purchase; OUTFIT's every
page, cursor and some 800 takes; the market's buys at every tier; red arms
on a section's price, the jump fuel's odds, the fit's fee and the price
variation. `regulus-hold` on MartyPC (CGA, Hercules, VGA; WREN and ATLAS):
the screens against rrship and the keys' costs.

## Arms, wave A2: the guns, and dots instead of lines (2026-12-07)

**The user story.** The owner's gatling should be "cheap dots", not long
bolts; the shotgun "can just burst and be done"; and the ATLAS - a hauler
that "doesn't want to dogfight" - should have a gun that aims itself.

**Decisions and what they rest on.**

- **A gun is a beam on rounds, so the tick barely changed.** THRESHER
  already worked as a beam with 240 rounds; what was new was two FX on a
  beam - the ARC and the BURST - and how a gun is DRAWN.
- **The ARC fires only when it can hit.** The plan says WARDEN "fires on
  its key whenever the target is inside its ARC". Read literally that is a
  turret that holds its fire: no round is spent, no cool starts, while the
  target is behind you - so a 240-round rack is not emptied into nothing.
  SCEPTRE is the same rule on energy, all round. (This is a reading, not a
  plan figure: it is listed for the owner.)
- **The BURST is a cone tested once.** FOWLER fires on its key like any
  gun and hits whatever is inside +-26 degrees and 1 km at that instant -
  WARDEN's arc code with a narrower setting, as the plan proposed.
- **Dots are lines two pixels long.** The plan priced the dots as R3D
  marks and worried about raising the four mark slots to eight. A 2-pixel
  LINE costs R3D exactly what a mark does - one piece, two pixels - and the
  line list already exists, so the dots needed no renderer change, no
  packet field and no new bss in four R3D builds. Four of them, as the
  owner's "four unless a look pass says otherwise".
- **Dots age by ticks, not frames.** The first version aged them per
  FRAME; looking at the glass showed nothing, because a host-stepped game
  runs several frames between two steps and the dots were gone before the
  screenshot. On a fast machine the same would have happened in play. The
  age is now the block's tick less the last packet's, so a frame with no
  tick moves nothing.
- **Which mount fired?** The events say only "a beam fired". Rather than
  spend the last free event bit, FRAME asks each gun mount whether its
  cool is within the ticks since the last packet - a cosmetic rule the host
  reference computes the same way.

**Measured** (MartyPC, CGA, the planet scene, 178 frames): a THRESHER as
dots against the same THRESHER drawn as A1's beam lines: FRAME +5.4k cycles
a frame, R3D's lines -6.7k, the whole frame about 30k LOWER on the mean - the
two long lines a shot were the expensive part. FOWLER's spray: +2.3k in
FRAME, the frame unchanged within noise. FLT +675 bytes (the dots are most
of it - the plan guessed 80).

**Host**: the ATLAS with its self-aimed WARDEN wins the tier-0 fighter in
38 s and runs out of rounds against anything bigger, as the plan's hook
predicted (36 s): THISTLE (A3u) is the rest of its answer.

**Tested**: the host references' selfchecks, the regulus unit rows with
five new fitted recordings and red arms that take the ARC and BURST rules
out; `regulusflight`'s 3d leg grown by five ships (THRESHER, FOWLER, the
ATLAS's WARDEN, SCEPTRE, STARLING), `regulusframe` with two new fights
(the ATLAS's dots, FOWLER's burst - the row fails unless both are seen),
and `regulusexact`, once each at the end. Looked at on CGA, VGA and
Hercules. **Not tested**: an enemy with a gun (none has one before A5);
STARLING's pair (A3).

## Run entry, faster: the composer profiled (2026-12-07)

**The ask.** The cockpit composer at run entry took 2.1 s on the CGA,
5.3 s on the VGA and 4.4 s on Hercules (PILGRIM, MartyPC) against a target
of under 1 s and 1.5 s - without shipping the 24 encoded streams (39-55KB)
and without more resident RAM.

**Measured first.** One profile a composition under Unicorn
(`tools/rrckemu.py`'s harness, each instruction priced as an 8088's bytes x
4 or its clocks; the estimate read 0.74-0.81 of MartyPC's time). The
encoder was half the time and more (56 / 43 / 51%): every literal position
checked twelve candidate rows, and every row twelve whole-row compares. The
raster's rectangle rows were the next (17 / 26 / 14%) - and on the VGA the
whole op list was walked four times, once a plane. Overdraw was measured
too (2.3-2.8x the pixels), but only 23% of the CGA's rectangle rows are
hidden whole, so culling it on the host was left alone.

**What was built** (REGULUS-SPEC 13.2.1, *THE FAST COMPOSER*): the host
ships a 12-bit mask a band of eight rows - the rows any ship's ROW or UP
chose there - so the guest looks at 3-6 candidates instead of twelve and
the streams cannot move (asserted at every build); rows are hashed once;
FILL is counted first so a candidate must beat it; the VGA draws two
planes a pass; one-byte-wide rectangle rows have their own loop; paths
step out of a table. Every stream is byte for byte what it was.

**Rejected on measurement.** Keeping only the one to four most-used rows a
band: +4 to +21% resident bytes, the Hercules' worst ship to 5.2KB - over
its buffer. A host-computed "plan" of decisions: it is the stream less its
literal bytes, hundreds of bytes a ship, 24 of them - the disk the owner
had asked not to spend. Replaying the ops at every redraw: a redraw would
cost what the raster costs, a second or more, at every mode set.

**Measured after** (MartyPC, the composer's far call, WREN / PILGRIM): CGA
1.28 / 1.46 s (was 1.76 / 2.10), VGA 2.76 / 3.25 s (4.28 / 5.34), Hercules
2.91 / 3.27 s (4.13 / 4.45). A third to two fifths off - and NOT the
target: the rest is spread thin (the encoder's ~30 instructions a position
before any candidate, the span store's memory operands, the Hercules card's
wait states). The two parts cost 1,150 bytes more packed (the masks 338
bytes raw, the code 510), one more cluster on the 360KB disk.

## Arms, wave A3: heat, the draw, and six behaviours in two bytes (2026-12-07)

**What the owner asked for**: VIGIL's held beam that has to rest, the
brawler's CRESSET, ARBALEST - "draw, aim, loose" with its pierce growing to
a cap - STARLING's pair, PALL's EMP, LODESTONE that no flare fools, CORONA's
all-round discharge, the four-fight racks and the flares to match, and the
shared gauge showing the draw and the heat.

**Decisions.** One byte a player mount does both HEAT and DRAW (a ship fits
one gauge weapon). The LOCK needed a state the heat value alone could not
give - cooling from the lock passes through the same numbers as heating to
it - so the lock is the byte's top quarter: 192 or more is locked, the byte
jumps to 255 and falls ONE a phase-2 tick, and the moment it would pass
under 192 it is cold. That is exactly the plan's 5.3 s of rest, needs no
flag, and gives the gauge a value that falls as it cools - and VID blinks
the `HOT` label off that value's bit 3, so the blink needs no clock either.
The DRAW's release is just "the key is up and the byte is not 0", which put
one new rule in FLT's gate: the fire path runs while a heat byte is set even
with no key down. The racks' refill is the guest's choice made at the end
of a tick, outside the simulation, and recorded as `EVT_RELOAD` like a
routing press - so a recording never depends on the ship record it came
from.

**Discovered.** CRESSET's split (+2 vs shields) does nothing at its three
damage: `3 x 10 >> 3` is still 3. It is a balance item for the owner. And
the bot's VIGIL found the lock in 192 ticks and rested exactly 192, as the
arithmetic said.

**Measured** (MartyPC, CGA, a CORSAIR with VIGIL on the planet scene): the
ticks +1.4k cycles a frame (the plan priced only the cooling: ~25 a tick),
the frame 11.8k LOWER on the mean because a locked VIGIL draws no lines
for 5.3 s in ten. FLT +751 bytes.

**Tested**: the references' selfchecks; the regulus unit rows with six new
fitted recordings and a red arm per behaviour (each rule taken out of the
reference, the recording must part); `regulusflight` 3d with six more legs
(two against a LIVE enemy for CORONA's missile kill and LODESTONE's flares)
and `regulusframe` with VIGIL's and ARBALEST's fights (the gauge compared
every frame; it fails unless DRW, HOT and HOT locked are all seen) - once
each. Looked at on CGA, VGA and Hercules. **Seen and not mine**: on
Hercules the gauge's label and bar did not follow ARBALEST's draw in a
host-stepped fight (RRSX held the right value; CGA and VGA drew it) - VID's
round robin on that adapter, for the cockpit lane.

## The gauge on two pages, and KESKESKESK (2026-12-07)

**The report**: on Hercules VID did not draw the shared gauge through
ARBALEST's draw, though RRSX held the right value. **What it was**: no
Hercules fault - the ROUND ROBIN. Twenty-five instruments, three looks a
pass, and a pass ends at its first redraw; in a fight something is always
redrawing, so the round robin moves ONE place a pass and the bar at the
end of the list came round once in 25 passes - 25 frames on the CGA, 50
on the two pages (a leader pass every other frame). A draw is 32 frames.
Measured host-stepped (the draw held 24 of every 28 frames): on a lone
Hercules each page's bar showed one value per draw; on the CGA it lagged
up to 9 frames, the 16-pixel bar hiding most of it.

**The fix**: the gauge is looked at in the pass its word moves - in TURNS
with the round robin, so a pass still redraws one instrument and the speed
bar or the scanner wait one pass, never a whole draw. Behind 0 frames on
the CGA and with the Hercules primary beside a colour card; on two pages
a step every two leader passes, at most 6-7 frames behind (was 20-22, and
during a draw effectively never). **What it cost**: the bar's own redraws -
on Hercules ~6k cycles each, both pages - so `V.HUD` rose 10.3k -> 13.2k
a frame there and 10.6k -> 11.1k on the CGA. A first version that drew the
gauge AS WELL AS the round robin's redraw cost 16.5k on Hercules; the
label looked at every pass (its key's blink bit moves every frame of a
draw) another ~1.9k, now only when the source changes.

**KESKESKESK** (bug 2): the contact leg's strip check was added with the
`RRSX_LNAME` fix and could never fail - it read the strip at once, and the
strip still held "KESTREL - HIGHDOCK" from before the gunship came. Made
to wait for the redraw, it was red on the OLD read and on the NEW one
alike: the cause was not the enemy's words at all but `vid_fstrip`'s
centring, which built the text three cells in and copied it FORWARDS to
its centred place - right, for a short text, of where it was built, so it
copied its own first bytes again: "KESTREL" alone (an enemy beside a
station, or no local object at all) came out KESKESKESK. Copied backwards
when the place lies after the source now; the leg reads the strip at
HIGHDOCK, with the gunship there, and at MERIDIAN.

**Tested**: `reguluscockpit` (its contact leg changed) once at the end;
the gauge by a scratch host-stepped script on four adapters, before and
after, 300 frames each.

## The module cache goes: STN lives in its slot (`RR_ABI` 70, 2026-12-07)

**The ask.** RAM kept for what is still to come (a first-person mode among
it), and the module cache "more judicious". `make regulus` printed a
launch claim of 291KB, 24KB of it the cache's one row - and that row held
exactly one thing: a second copy of STN, the inventory and station module.
STN was cached only because the cockpit COMPOSER, used once at a run's
entry, is read into STN's slot M4 and overwrites it.

**Weighed.** Three ways, by what they cost:

- the composer a home of its own (or above STN's image in a bigger M4,
  over STN's bss): 13KB saved, no time - but 11KB of the 24 given back;
- STN simply read again by its first load: 24KB saved, and the first I
  after a composition becomes a return door - measured 3.3 to 4.0 s where
  it was 0.6, with the desktop shown between the two brackets;
- the same 24KB, and at a run's entry STN read back into M4 the moment the
  composer is done, while `LOADING...` is still up and just before the
  run's first save, which already holds the player there.

The third was built. It is the one disk read inside the fullscreen
bracket, which the design otherwise forbids for one good reason: kern_mega's
real-mode bracket cannot read at all, and a second path that only kern_big
runs is a path the tests run least. So it is a PREFETCH and not a load:
nothing depends on it. On kern_mega, or if the read fails, STN is just not
resident and its first load takes the return door - the path every load
already has and the tests already drive. Only a RUN pays it (a Skirmish has
no hold).

**Found on the way.** STN writes nothing into its own image - no store to
a direct or label-indexed address inside it in its listing (VID has 23,
SND 19) - so it could be resident by the same rule as NAV and SCR, and
`regulusmods` now holds its image in the slot, after an inventory session,
a station session and a return door, to the built file byte for byte. With
the cache gone went its directory, its first-fit fill, its eviction and its
copy: 516 bytes of the spine's code and 126 of its bss, and the build
gate's whole cache model, which became one rule - a module's slot is its
own.

**Measured** (MartyPC, one boot each, NEW RUN by keys; the tree before has
the faster composer in it): the launch claim **291 -> 267KB**, claim and
spine **308 -> 284KB** of 454. The first door 0.45 to 1.2 s shorter (it no
longer reads STN only to overwrite it); a run's entry 1.5 to 1.9 s longer
(3 reads, 38 sectors, under LOADING); the first I unchanged (0.58 / 0.82 /
0.65 s on CGA / Hercules / VGA).

**Not done.** Retiring slot X2 (REC, never built: 1KB) renumbers slots M2,
M3 and M4 in every tool and the debug block for one kilobyte, and X1 is
already the carve's least; the station's longer words moved into the
STATION topic would move bytes from STN's image into the topic store,
which is RAM too, and add the lookups - a loss, not a saving.

## Arms, wave A3u: what the utility slot does (2026-12-07)

**What the owner asked for**: the utilities they picked made real - the
shield boost, the jammer that a runner can choose to outrange ("an atlas
shouldn't be able to force a raider to turn and fight if it doesn't want
to"), the afterburner, the flare projector, the flak that fires itself on
the big hulls, the ram that costs nothing while the shields hold, the
routing governor, the one-time reprieve - and the passives as the numbers
later waves will read.

**Decisions.** Three block bytes: the two slots' TICK KINDS in one byte and
a timer each, a toggle's ON in the timer's top bit. Every number stays in
`rrship`'s one table; the simulation reads it once (`uterms`) and FLT gets
it as generated equates. A key the player TYPES (U, V) travels as the
routing's P does - the link, then an event at the end of a tick - so a
replay sees the press; the one HELD utility (COURSER) takes the input
word's last bit, B. The runner's choice is a pure function of two speeds,
so it needs no byte; a turned runner simply never enters its flee while you
hold it. The jammer jams your own drive by NAV asking the block whether it
is on.

**Discovered.** The CORSAIR, at 3,100 against the raider's 3,600, holds it
for 143 s with the jammer against 60 s without - the slow escape the plan
predicted; the KITE, faster than the raider, makes it turn and kills it.
The first host bot never burned COURSER (it waited for 4 km): the bot's
rules are a harness, tuned until each recording exercises its utility, and
the unit row now fails if no recording does.

**Tested**: the references' selfchecks and the regulus unit rows (ten new
recordings, a red arm per tick kind); `regulusflight` 3d grown by six legs
(MANTLE pressed through the link, the jammer, THISTLE, COURSER with FETCH,
TUSK, GOVERNOR) and `regulusframe` - once each. Looked at on CGA, VGA and
Hercules (THISTLE's burst, COURSER's burn, a jammed raider turning), the
blocks equal to the reference on all three. **Not tested on the guest**:
REPRIEVE (it ends the fight, which the row's result screen would take - the
host's recording is its test) and the racks' refill in a real run.

## The dock, the launch and the derived ship (`RR_ABI` 72 (built as 66), 2026-12-07)

**The story.** "The station is a place you actually reach." Until this
round a station was a screen the debug mailbox opened: flying into a dock
showed Phase 2's placeholder, and nothing a station sold reached the
flight - FLT flew each class's STOCK block whatever the ship record said.
Worse, a repair bought at a station was quietly undone: the next save copied
FLT's block - the hull as it docked - back over the record STN had mended.

**Red first.** The row `regulus-dock` was written before the fix and run
against a build with the fix doctored out (STN's LEAVE not applying the
refit): on CGA it said *"THE REFIT LOSS: after REPAIR, LEAVE and F10 the
saved hull 60 and the flight's 60 (want 150 both)"* - the bug, measured. The
same row is green on CGA, Hercules and VGA with the fix.

**Decisions.**

- *One derivation.* `rrship.derive_ship` is `derive()` of the record's
  class, its cleaned fit and its upgrades - the same function the fitted
  recordings already used (`rrsim.player_fit`). The guest's is one include,
  `rrderive.inc`, assembled into FLT (a CONTINUE's setup) and STN (every
  hold change and the LEAVE), held to the reference under unicorn on random
  records, good and hostile, with red arms. Only cargo weighs now: a part's
  mass left the hull in the reference and in STN's panel in one commit.
- *Where the refit happens.* The record is ahead of the flight only while
  docked, and nothing ticks while docked - so STN applies it at LEAVE, in the
  frame, onto FLT's block, and records it in FLT's ring before the next tick
  (`EVT_PSTAT` and a new `EVT_REFIT`, `RR_SIMVER` 32). Doing it in FLT's
  tick would have put one tick between NAV's launch (which sets the speed
  from the new top speed) and the refit, and the replay would have had to
  know which came first.
- *Docking syncs the record.* The record is the last SAVE's ship; a ship
  that took damage after it would have docked with a hull it no longer had
  - and REPAIR would have priced the wrong hull. STN's open copies FLT's
  values into the record, as a save does, without a disk write.
- *A run saves where it is docked.* The high byte of `run_flags` is the
  station's POI + 1. NEW RUN starts there (its first save is still made
  under `LOADING...`), and CONTINUE opens the station screen when the save
  says so. LEAVE saves on the way out.
- *A fitted weapon's rack.* The armoury records a weapon and its upgrades,
  not its rounds, so a fitted weapon arrives empty and REARM is offered.

**Measured.** FLT +1,323 bytes (slot W1 21 -> 22KB), STN +1,601 (M4 30 ->
32KB), NAV +280, SCR +63, SHL +169. The derivation is the bulk: `rrw_rec`
(228 bytes) is now in both modules, and the twelve upgrade rules are code.

**Not done here.** Fuel is not spent (F1), utilities have no effects (A3u),
the tutorial and the backstory pages (H-S24, H-S25) are a later wave.

## Pods in the world (`RR_ABI` 73, `RR_SIMVER` 33, 2026-12-07)

**The story.** "Towing - 'tow it into the cargo hold'. (We need a scan pod
too)." Since H4 an eject wrote a loot record and asked for a pod nobody
made. Now the pod is a thing in the area: you see it, you scan it with S,
and you fly into it slowly to take it into the hold. A kill whose debris
rolled cargo drops one too.

**Decisions.**

- *R3D's own model, not the guest slot's.* The props' `pod.rrm` already
  existed, but R3D converts one prop at a time, and a pod is ejected next
  to stations that are props - two props in view would reload the slot
  every frame. So the pod is compiled into R3D (model 4, 559 bytes in each
  of four builds) and the prop of the same name stays in the catalogue.
- *Object 0.* The scene has two object places: the enemy's and the local
  object's. With no enemy the first is free, so the pod takes it. A pod is
  not drawn while an enemy is alive (the fight wins the place); SND's lock
  tone now ignores object 0 with no enemy, or a pod would have locked.
- *One pod an area, taken whole stack by whole stack.* The SPEC said both
  "when all of it fits" and "a partial take leaves the rest". The pick-up
  takes each stack only whole and leaves the rest - `HOLD FULL`, and the
  pod stays until you make room.
- *A kill's pod needs no loot record.* Its contents are a pure function of
  the field's seed (`kill_cargo`), and it goes only into an EMPTY thing so
  it never displaces an eject's pod. No new draw: the recordings that kill
  a cargo-carrying enemy changed only because a pod now appears.
- *The re-derive is the dock's.* The pick-up changes the hold in flight, so
  SCR asks FLT for `RRSL_PSTAT` 2 and FLT runs the docking wave's
  `rd_derive` before applying the block. (A shared load-only include was
  written first and dropped the hour the dock landed.)

**Found by the row.** `regulus-pod` failed on its first run with the pod
untaken and the note `HOLD FULL`: `CWD` for an absolute speed clobbered the
register that named the pod, so SCR latched pod 0 ("none") and tried
again a frame later, finding the stack already taken. The hold was right
and the note wrong - only the emulator row showed it.

**Measured.** With a pod 150 m ahead beside a station at dock scale, CGA's
frame is 134k cycles heavier (28 ms), nearly all of it the pod's faces at
near range (SPEC 19.10.2). FLT +316 bytes, SCR +1,339, R3D +561 a build.

**Not done.** No pod comes back when you return to an area (Phase 5's dead
drops keep the records); salvage (GLEANER, MAGPIE) will reuse the pick-up.

## The breach applied (`RR_ABI` 75, 2026-12-07)

"I like the idea of a 'hull breach section loss' - you should protect your
hull." H4 drew a breached cell and REPAIR mended it, but nothing ever
breached one. Now SCR watches the flight's hull: past two thirds and past
one third of its maximum it loses a section - chosen from the run's own
seed and lanes crossed, so the same run loses the same cell - with whatever
was in it, and the ship gets lighter. The rule was already written
(`rrship.breach_apply`); the wave was the guest's 230 bytes, a recording of
a laden WREN losing its ORE in a fight, and the row poking the hull under
each threshold on three adapters. The note says only `HULL BREACH`: the
message line has twenty cells and `- 4 ORE LOST` does not fit; the HOLD tab
shows the `DMG` cell.

## The arrival's pages: a tutorial and a conversation (`RR_ABI` 76, 2026-12-07)

**What the owner asked for.** *"Tutorial screens and 'H'"*, *"We need more
text"*, and *"a backstory conversation at a station"* at a run's start -
the run now starting docked at the home station (the previous entry).

**Where they live, decided by bytes.** Three homes were weighed: SHL (its
slot M1 had 34 bytes idle beside R3D's base), STN (the station module,
resident in M4) or a module of their own. STN already had everything a page
of words needs - the text-run path that writes each cell once (19.14.3),
the cockpit's foot strip saved and put back, and the cheap close that hands
the view back to R3D - so the pages became a third screen of STN's two mode
rows rather than the mode row `PAGES` the contract had reserved. Cost: STN
+2,125 bytes (M4 32 -> 34KB, derived), SCR +84, SHL +14, one cluster of the
disk. No spine byte.

**How a page draws.** The words were already wrapped on the host (the text
topics, H3), so a page is rows: the title, the lines, a blank between
paragraphs, the option. Opening a page puts every row of the view whole,
blanks as paper - each pixel once. A page step puts each row over the
cells it held or holds now (a byte a row), so going from a long page to a
short one blacks exactly what the long one left. The conversation adds a
box on the speaker's side: VANCE's own portrait out of the ART part, put
in the card's own format, and for the dockmaster - who has no art - a
1-pixel frame with a `?`, ready for a portrait entry later.

**The arrival.** The RUN block already had a byte for it (`run_intro`: 1
the tutorial due, 2 the talk). The station screen reads it when it opens;
the tutorial's end writes 2 and opens the talk, the talk's end writes 0 and
opens the station. The tutorial is once a slot (NEW RUN only writes 1 while
META has not seen it), the talk once a run. Nothing new for the docked
start to call: its STATION opening is the hook.

**Three things found on the way.** (1) A Skirmish's first H loaded STN
through a door, and the link the request was written into (SCENE) does not
survive one: the request moved to a spare STATE byte (`RRST_PGREQ`), and
then the help still lost the cockpit under it (the composer shares M4), so
H outside a run says `HELP IN A RUN ONLY`. (2) On a lone Hercules the talk
landed on the page not shown: STN chose "the page on the glass" afresh at
every geometry call, and the pages call it more than once an opening - now
once an opening. (3) A fresh STN after a door had no text-row height yet,
and a page drew 65,536 scanlines; the pages set their own.

**The heading bug.** The NEW RUN pages had padded every heading to 12
cells because a shorter heading "left its old ends on screen on Hercules".
With the padding removed, every step's heading was checked on both of a
lone Hercules' pages: the row-table's `.ends` blacks the old ends. The
padding is gone; the defect did not reproduce at this tree.

**Measured** (MartyPC, a NEW RUN's first station, `regulus-arrival`): CGA a
page step 141.7 ms (Hercules 114.4, VGA 110.5), H in flight to the
tutorial drawn 203.5 ms (Hercules 362.6, VGA 181.3) - about half the
inventory's open, because a page is text and nothing else.

**Not done.** H on the title (SHL has no room for a second copy of the
pages), the title's DEBUG corner, the owner's own words for the talk, the
dockmaster's portrait.

## The screen that stayed in the view (2026-12-07)

**The report.** On VGA, closing the inventory or the tutorial in flight left
the screen's text in the view; a later open and close could bring an
earlier screen BACK, with stars drawn over it. CGA looked fine. The pods
agent saw it on a lone Hercules too, with the link's `RRSL_HOLD` stuck at
80h.

**The cause** was the cheap close's handshake, not the pages. STN sets
`RRSLH_VIEW` and leaves; R3D was to black both pages' views and draw the
view whole. But the bit was read in ONE place, `r3_nvdoor` - the door of a
packet carrying NAV's extension (markers, a sub-window, a large station, a
planet). A Skirmish always has an enemy, so its packets always did and
`regulus-hold` never saw the hole; a RUN after the dock merge starts docked
with nobody about, its packets carry nothing, the bit stayed set forever
and R3D erased only its own last boxes. Whatever STN drew stayed on its
page - every page it had drawn on, opening after opening. CGA hid it
because STN blacks a one-page card's view itself. Introduced with the
cheap close (81fed5e17); the dock merge made it common.

**The fix** moves the door: `r3_draw` takes the bit from the next packet of
ANY kind, before its kind is read - `r3_setgeom1`, both views black
(`r3_pclear`), the packet drawn even if drawn before - and `r3_nvdoor`
loses its copy. Measured on MartyPC from `st_close` to the second SYSTEM
frame's end, a run's flight: VGA 73.8 ms before (which redrew nothing) ->
138.0 ms; Hercules 74.2 -> 208.2. A Skirmish's close, which always took
the NAVX door, is unchanged work.

**The rows now look.** `ViewWatch` reads the view's card units on every
page before an open, while it is up, and 6 and 30 ticks after the close.
On the unfixed build: VGA's page out of sight still held 1,203 of 1,220
units the inventory drew and the pages differed in 1,821 of 4,096; fixed,
the pages differ in 11-27 (a frame's motion). `regulus-hold` gained a run's
flight of its own (`run_view`) and `regulus-arrival` checks its flight's
closes; on the old door's build both fail every close on VGA. A trap on
the way: a row's `need()` runs `make`, so an old image copied into `build/`
is rebuilt from the tree before the row boots - the first "red" runs were
of the fixed build, and the old door has to be built from its source.
(`regulus-hold` also needed the arrival merge's split of `st_open` into
`st_oprep` and `st_odraw`: its open was timed to a call that is gone.)

## Fuel, wave F1: two tanks and a way to lose (`RR_ABI` 77, 2026-12-07)

**The story.** The owner: *"No hold space for fuel (subspace fuel by distance
or jump fuel by lane jumps). Though we can have tank caps"* - and *"jump
fuel game over when none available"*: an expected way to lose an early run
or two, until CROWNS buy a bigger tank. F1 is the half before shops: the
two tanks, what each trip costs, the refusals, STRANDED, and the gauges
that had sat full since the cockpit wave.

**Decisions.**
- The tanks are NAV's simulation state (seven bytes at the end of the NAV
  block), not the record's: NAV's tick spends them, so the recordings and
  the CRC must see them. The record stays the truth at rest - the save
  and the dock copy the block into it, the launch copies it back and
  records that as two more bytes of `EVT_REFIT` (a second event for two
  bytes would have cost SHL's F9 a translation case; `EVT_FUEL` is kept
  for F2's tanker, a purchase in space).
- Only a RUN's flight counts (`NVF_FUEL`): KESTREL, SETUP's systems and the
  Skirmish start states did not move a byte, so their recordings replay as
  before apart from the version.
- The stocking rule was already STN's (the station record's fifth draw),
  so STRANDED uses that draw too, as source shared by NAV and SCR
  (`rrfuel.inc`) - no GENVER move, and the station that sells you jump fuel
  is the one the map and the scan say does. The home's first station, which
  always stocks, needed the home node in NAV's block (`hnode`): a replay
  must decide STRANDED without the RUN block.
- The interim guard (plan 12.8, Q-F5) is literal: a J past the tank is
  refused unless the destination is a station; a station jump spends to 0
  and arrives. The place the tank runs dry is one routine, `nv_sdry`, which
  F1 uses for a note and F2 will make the roll.
- LOW states without blinking: a `!` after the pips (one cell, its own bit
  in the instrument's key) and the SUB bar drawn as a reverse speed is (the
  sign in the bar's key) - each redraws once on a change and costs nothing
  while nothing changes. The selection's cost is remembered against the
  POI and the place, so a parked ship's frame pays a compare.

**Discoveries.** `fu_stock`'s first draft multiplied with DX live - the
home flag in DL - so every station after the first read as stocked; the
unicorn lane test parted on its first stranding galaxy, and the fix was a
`push dx`. The private build tree had not rebuilt NAV for it either: the
new include was not in the Makefile's prerequisites (now it is, for NAV and
SCR). The selfcheck's red arm for the lane rule patched `__main__`'s globals
while `rrgal.Run` ticked the imported module - a red arm that could not go
red until it patched the module the run uses.

**Measured (host, BOT, NOT A PERSON).** `rrgal.py economy -n 300`: a ship
with the starter 500 CR, no income, buying both tanks full wherever it
can, flying the shortest way to REGULUS (or wandering), over galaxies
1-300:

| class | to REGULUS: lanes mean (p10-p90) | reached / STRANDED / out of credits | wandering: lanes mean (median) |
|---|---|---|---|
| WREN | 6.9 (3-9) | 111 / 143 / 46 | 7.3 (8) |
| KITE | 6.7 (3-8) | 81 / 132 / 87 | 7.0 (8) |
| CORSAIR | 7.5 (5-9) | 152 / 81 / 67 | 7.9 (8) |
| PILGRIM | 8.4 (7-10) | 254 / 13 / 33 | 9.7 (10) |
| ATLAS | 8.7 (7-10) | 284 / 1 / 15 | 11.3 (11) |
| LANTERN | 8.3 (7-10) | 234 / 34 / 32 | 9.2 (10) |
| MAGPIE | 8.2 (7-9) | 220 / 34 / 46 | 8.8 (9) |

A WREN is stranded in 48% of galaxies on the way to REGULUS, 31 of 300
within its first three lanes (a WREN's whole tank); with 0 CR it flies 2.8
lanes on average. About 350-450 CR of the 500 go on fuel. Fights, loot and
trade - the income a person has and this bot does not - are the balance
pass's.

**Bytes** (image, against `dcd0031b5`): NAV +701 (+20 bss), SCR +750, SHL
+158, STN +63, VID +42 on each of the three, the spine +7; the launch claim
289 -> 292 KB of 454; the 360KB disk 187 -> 188 clusters of 354.

**Tested**: the units (`t_regulus_navmod`, `lanemod`, `galmap`, `sim`, `stn`,
`nav`, `ship`, `save`, `gal`, `genmod`), the selfchecks, the regenerated
recordings and `fuel-0003-s1`; the MartyPC row `regulus-fuel` on CGA,
Hercules and VGA, with `regulus-gal-map` and `regulus-lane` (their flights
changed: the map's row refills the WREN's tank before each passage).

## NEW RUN through a return door (`RR_ABI` 78, 2026-12-07)

**What was seen**: on kern_mega, NEW RUN after any visit to the hold or a
station sat on `LOADING...` for ever. Making `regulusmega`'s lane leg wait
for the docked start rather than for SYSTEM turned it from a flake into a
red row, and a Bochs trace showed SHL's `rnq` 1 / `dkq` 8 becoming 0 / 0.

**The cause**: STN shares slot M4 with the cockpit composer. A NEW RUN in a
ship the art buffer does not hold wants the composer; with STN in M4 the
bracket leaves by the return door to read it, and the door INITs every
module again - SHL's bss zeroed. NEW RUN's owed first save, the docked
start's countdown and the pilot lived there, while the spine's
`RRDF_VHOLD` (the view held under `LOADING...`) lived on. **kern_big has it
too**: a run's entry reads STN back into M4 (`rr_ckstn`), so the next NEW
RUN in another class takes the same door - reproduced on MartyPC (CGA, a
KITE after a WREN: `RRDF_VHOLD` stuck, never docked).

**The fix**, by where the state lives rather than by a guard: the save owed
IS `RRDF_VHOLD`, so SHL's INIT rebuilds `sh_rnq` from it under
`RRDF_RESUME`; the docked start is STATE's `RRRN_DOCK`, so the countdown is
armed at every INIT and `sh_dockgo` already refuses a 0; the pilot went to
a free STATE byte, `RRST_NPIL`, beside `RRST_PGREQ` (the arrival pages'
precedent for exactly this); `sh_nlk` was dropped - the save works it out
from META. **The same class, found by reading every INIT under the flag**:
SCR's INIT cleared the link on every load, so on kern_mega a dock at any
station but a system's first opened the first (the dock misses STN, the
door re-INITs SCR, `RRSL_STN` 0). It keeps the link under `RRDF_RESUME` now.
SHL +26 bytes of image and -1 of bss (875 idle in M1), SCR +6.

**Tested**: `regulusmega` red twice and green - the NEW RUN check red on
the base (doors 3 -> 4, `RRDF_VHOLD` set), the link check red with SHL fixed
and SCR not (`RRSL_STN` 0), all 45 ok with both; `regulus-run-new` (its
second run now a KITE) red on CGA with SHL's fix reverted, green on CGA,
Hercules and VGA; the `t_regulus_*` units; `checkdocs`.

## Arms, wave A4's flight half: lamps, notes and two looks (`RR_ABI` 79, 2026-12-07)

**What the hand-over asked for**: the utilities the player fits to show in
the cockpit - a lamp a slot, a NOTE when a utility does something (the
shield boost up, the jammer on, the runner's choice) - VIGIL held drawn as
one line rather than two, and THISTLE's burst given something to see.

**Decisions.** Everything here is the FRAME's, not the tick's: FLT's FRAME
works the lamps and the note out of the block (`rrsim.frame_util`), so no
recording moved and `RR_SIMVER` stayed 35. One byte holds both lamps (a
label in three bits, LIT in the fourth), one byte the note. The cockpit had
no free row in any ship's art, but every ship leaves the two corners of the
scanner's bay alone - between the lower console's blocks, above the scope's
shoulders - so a little well goes in each, in the layout rather than in a
ship's art, which keeps the fuel wells, the gauge and the compact scan's
box exactly where they were. The lamps are URGENT (drawn the pass after they
move), keyed by the spare byte of the urgent instruments' key. The notes
could not be NAV's refusal ids, as the hand-over suggested: NAV does not
run in a Skirmish, and a utility is pressed there too - so the note is
FLT's, held 24 frames, and VID shows it over every other line.

**Discovered.** The note and the runner's choice arrive in the same frame
(the choice is a pure function of the block, so the moment the jammer is ON
the choice is already made): the first version said only THEY TURN TO
FIGHT and JAMMER ON was never seen; the choice now waits for the hold. The
message line was a round-robin instrument, so on a lone Hercules a 24-frame
note could expire before its turn: a new note now aims the round robin at
the message line, as a new contact aims it at TARGET. And on the two-page
adapters two lamps that change at once take three frames to reach the card
(one redraw a pass, a follower a frame behind) - the row's first bound of
two was the CGA's.

**Tested**: `regulusframe` (three utility fights in lockstep on CGA,
Hercules and VGA, with four red arms taken on the same block) and
`regulusckart`'s new step 8 (VID's lamp cells against the block, its red arm
a wrong letter in VID's label table) - once each, the step-8 bound fixed and
those two adapters re-run. Looked at on all three: the lamps in their wells,
`JAM` inverse while the jammer holds, `BRN` lit in a burn, the notes.
**Measured**: THISTLE's lamp and spray +222 cycles a frame in FLT's FRAME
and +99 in VID's HUD; VIGIL's one line -194 in FRAME.

## Arms, wave A5: the enemies learn the new arms (`RR_SIMVER` 36, `RR_ABI` 81, 2026-12-07)

**What the plan asked for**: deeper systems meeting better-armed ships - the
enemy rows carrying the new weapons by tier, their fire reading the
weapons' behaviours, one active utility each now that the block has room,
and the loot-only weapons entering a run as drops off kills.

**Decisions.** A TABLE, class x tier -> fit, and no new draw: the owner
said spawns will be reworked from what a system generates, so the tier
rows replace a mount from a tier on and the tier rule scales the result as
it always did. The enemy's fire learned only what the table uses (HEAT,
the ARC, PAIR; EMP and the lock and turn were already symmetric), and
`rrship` refuses a row that needs more. The drop needed the dead ship's
tier, which nothing kept: one block byte (`etier`) and the kill pod's
`tloot` carrying it in its low bits (an eject's groups are 1..15, so bit 7
still means "a kill"); what a pod holds stays a pure function of the pod, so
SCR works it out at the pick-up as it did the cargo. The one active is
MANTLE, the simplest to give an AI - pressed under a quarter shields - on the
two heavy hulls.

**Discovered.** An enemy VIGIL never got hot: its mounts fire on phase 0 and
cool on phase 2, so at the player's VIGIL's numbers it heated 2 a shot and
never locked. Making it fire every phase 0 (cool 3) did heat it - and
starved its missile mount, since a mount that is always ready fires first:
it is back at VIGIL's own cool, so an enemy's heat locks only in a long
stream, an item for the owner's play test. And the heat that
never locks moves no checkpoint, so the unit's red arm for it watches the
heat byte; the guest row, which compares every step, parts by itself.
SCR's drop is held to the reference with no emulator at all: the
assembled module's routine run under unicorn, every hull and tier.

**Tested**: the unit rows (every recording regenerated, five new at a
tier, a red arm per rule), the new `t_regulus_drop`, and `regulusflight`
3d's five enemy-by-tier legs live with their red arms - once.
**Measured**: a tier-5 fighter's VIGIL and STARLING cost nothing on the
frame (its locked VIGIL rests); FLT +616 bytes, SCR +328.

## The cockpit while docked (`RR_ABI` 82, 2026-12-07)

**The report.** The owner, play-testing: buying sub fuel did not move the
SUB bar until he left the station. The station screen sits in the view
with the cockpit round it, so the bar was on the glass the whole time -
and nothing wrote it: the cockpit's cells come from FLT's and NAV's
FRAMEs, which read the flight's blocks, while docked the purchases go
into the ship record, and the STATION row ran STN alone. Every instrument
a station touches had the same fault: the hull gauge, the flares, the
pips, the bar, the credits and the cargo count.

**Decided.** Not "apply the record to the blocks at each purchase": the
blocks are the simulation's, and a change outside a tick would have
needed recorded events and a new reference order. Instead STN writes the
CELLS - display data, read by nothing that ticks - exactly as the FRAMEs
will write them after LEAVE, and V gained one verb, `RRV_V_HELD`, that
the held rows run after STN: the HUD pass, but drawing both pages at
once (nothing flips under a screen), never the message line (STN's foot
strip lives there) and with the round robin kept turning so a bank or a
hold that moved outside the block is still seen.

**Tested.** `regulus-dock`, written red first on the origin build (five
failures on CGA, five on Hercules: hull, flares, pips and bar, credits,
cargo), green on all three adapters; `t_regulus_stn` holds every cell to
`refit_data` / `frame_publish` / `fuel_inst` across 60 leaves with two red
arms. **Cost**: STN +319 bytes (slot M4 to 35KB), VIDH +128, VP +115,
VIDC +40.

## REFUEL's page and a station that sells out (`RR_ABI` 83, `RR_SIMVER` 37, 2026-12-08)

**The asks.** Two from the owner's play test: choose how much of each
fuel ("a sub screen of Refuel"), and stations that sell out of jump fuel,
"limited stock amounts (per station, not per system)", stored "as cheaply
as possible".
A fourth from a parallel agent: the conversation wants to greet the
player on the FIRST docking only, so "first" must be remembered per
station too.

**Decided.** The amount is not a new draw: the stocking draw's own LCG
state has bits to spare, so a station's stock is its record's as it was
(no `GENVER`). What the run has bought is the only state - and the
greeting rides the same place: twelve two-byte STATION RECORDS in the RUN
block's reserved hooks (node and three flag bits, the POI and the lanes
sold), the oldest dropped when full - no save layout moved. The hard part
was STRANDED: it is a tick rule, and the recordings never see the RUN
block. So NAV stamps the lanes sold into each station's spare POI byte at
the arrival, and the STRANDED test reads the record - which F9's
`EVT_SYSREC` already carries, so a replay strands where the guest did
(`RR_SIMVER` 37; every recording regenerated, byte for byte but the
version). The page reuses the market's: rows through their caches, the
detail line's facts.

**Discovered.** The economy bot barely notices the stock: its 500 CR buys
less than one ordinary station holds, and it never comes back to a
station. The stock is a pressure on a run that earns and lingers, which
the bot is not; the owner's play test will say whether the amounts are
right (the open questions, Q84).

**Tested.** `t_regulus_stn` (the page key by key against `rrship`, the
station records; red arms for a stock's amounts and a part lane's
stock), `t_regulus_sim` (recordings
regenerated), `regulus-dock` (the page on all three adapters: a part
purchase, the gauges following, SOLD OUT), `regulus-fuel` (STRANDED at a
home whose stations the records say are sold out), `regulus-hold`.
**Measured**: the page's open 205 / 398 / 185 ms (CGA / Hercules / VGA),
a step 58 / 110 / 58, a purchase 101 / 172 / 99.

## A weapon's rounds are its own: SELL, REMOVE and the first rack (`RR_ABI` 88, REGULUS.SAV v5, 2026-12-08)

**The asks.** "Buying a weapon should include its first set of ammo (no
extra charge)" - and then, settling how: "ammo can be 'attached' to a
weapon. Buying/selling one sells its ammo as well. Removing one puts it in
the cargo bay. Then there is no gaming the system." With it, SELL and
REMOVE as top-level rows of OUTFIT's form, above UPGRADES.

**Decided.** The rounds ride the ARMOURY entry: one word (rack and reserve
together) per instance, 8 entries of 5 bytes instead of 3 - the save's
layout moves (v5) and everything after the armoury in the RUN block moves
16 bytes. A weapon is an instance whenever it has upgrades or rounds; a
bought one carries its first rack; a looted one stays bare and empty.
Selling pays nothing for the rounds - with the first rack free, paying for
it would turn a LURCHER bought for 300 into 360 at the same counter. A
first design (one "rack owed" bit a weapon kind, granted at the fit) was
dropped unbuilt when the owner chose attachment: a bit says nothing about
WHICH weapon carries the rounds.

**Tested.** `t_regulus_stn`: every OUTFIT row, now SELL and REMOVE among
them (137 sales, 63 removals, fits that bring rounds), the market's
instances, against `rrship`, with red arms that mint rounds and that drop
the first rack; `rrship`'s own check walks a LURCHER off the ALT, back on,
sold and bought again. `regulus-dock` and `regulus-hold` once on MartyPC.
**Cost**: STN +792 bytes (slot M4 37KB).

## Two parts: everything the game always loads, a read each (`RR_ABI` 87, 2026-12-08)

**The story.** The owner, counting the bars the menu bar draws while the
game loads (one per file read), answered the open question about the run's
entry - time or memory - with neither: *"We always load everything except
the individual renderer type and the cockpit art, so we can store the rest
as one 'part' on disk. Or two parts (if FPS only needs half our ram) ...
Inventory isn't some special consideration is it? It can load along with
everything else."*

**What was built** (SPEC 7.6). The modules every machine loads and the
data are two GROUP parts: the flight half (FLT, NAV, SCR, the panel text,
the portraits) and the shell half (SHL, SND, STN, the props, the four
topics). Each is one plain part holding a stream a member, read by ONE
`OSAPI_FILE_READ_AT` into the top of the run of slots its own modules live
in - the carve's slot rows were reordered so each half's slots lie
together - and expanded member by member DOWN that run, each stream
ending at or past where its module ends: the in-place rule the kernel's
own decompressor is built on (SPEC.md 20.13.7), applied to a run of slots.
`tools/rrbudget.py` proves it every build at the worst sector slack, so no
staging buffer and no claim was needed. The cockpit composer got a home of
its own, as the alternative measured at `RR_ABI` 70 had it: STN is never
displaced, and `rr_ckstn` (the run's entry reading STN back) is gone.

**Decisions.** Two halves, not one part: one READ_AT moves at most 64KB, the
two together are 114KB, and the line between them is the one a mode on
foot would free (the flight's simulation, system and screens) - `rr_gread`
is the seam it would call. The data members live in the shared segments,
outside both runs of slots, so they go where they balance the two reads.
The renderer and video alternates stay a part each (the owner's "the
individual renderer type"), and so do the composers. NAV and SCR in one
LZ4 stream was measured (628 bytes smaller than NAV plus SCR's delta) and
not taken: a stream expands into one place, and NAV and SCR are two slots.

**Measured** (MartyPC, the 360KB disks, one run each, the old package
against the new on one system disk). The first door makes 26-27 reads where
it made 30-31 - while reading STN too, 39-45 sectors more - and takes the
same ~16 s; a run's entry is 2.7-2.8 s shorter on every adapter (a WREN 6.85
-> 4.02 s on CGA, 8.87 -> 6.08 on Hercules, 8.68 -> 5.95 on VGA; a PILGRIM
6.83 -> 4.35, 9.35 -> 6.55, 9.20 -> 6.47); the first I and a later door read
nothing, as before. The bars: 7 at a CGA or VGA first door where there were
17. The cost: the launch claim 283 -> 297KB (the composer's 18KB home, 4KB
of loader room the grouped modules no longer need), the spine +434 bytes,
the disk unchanged at 194 clusters.

**A discovery.** "A handful of reads" is not what a 360KB disk can give: a
BIOS call reads at most one cylinder (18 sectors) and stops at a 64KB DMA
page, so the 335 sectors the first door now moves are 19 calls at the very
least. What grouping removed is the call each PART boundary cost - the
cylinder a part ends in read again for the next - and the remaining excess
is the alternates and the composer, read apart because a machine loads one
of each.

## Tracers that streak, and a scan that stays up (2026-12-08)

**The user stories.** The owner, play-testing: the guns' dots look like
stars on CGA and Hercules (Q6), and a missile lock closes the scan he is
reading in a fight (Q3). He asked for videos and mock-ups rather than
words, and chose from them: *"Cyan plus streak on CGA, streak on Hercules
looks best, if that is performant enough"*, and for the scan design B3 -
*"B3 will help make a missile more noticeable everywhere ... For their own
lock - they can take the scan down to see that."*

**Decisions.** The tracer ink is a NEW ink, not a new colour for the beams:
beam shade 1 is cyan on every adapter, and only its CGA dot colour is
pinned (the cyan role dithers, and a dithered role's line is drawn in its
lighter colour, white). The beams keep shade 0, white on CGA, so the
owner's "only the dots" needed no question back. The streak is written
straight into `fl_fdots` (the vector `(target - mount) SAR 3` computed
beside the walk's own product) rather than through the experiment's
helper: +52 bytes. VGA keeps its dots: a single code path was 8 bytes
smaller and 5.8k cycles a frame slower there, and the rule given was
"smaller AND no slower". For the scan, the close rule shrank to the one
threat left (a hit), and the warning became the message line's TOP
priority, keyed into the same change detector the utility note already
had, so the line it covers comes back by its cache key without a redraw.

**A discovery.** VID's message priority chain has patched short jumps
("doors") into `vid_dcm`; eight more bytes inside the chain put them out
of reach and the build said so. The warning's test went into the note's
helper with a carry out instead - which made the chain SHORTER than it was.

**Measured, not guessed** (MartyPC, rrbench, THRESHER): the eighth-of-the-
path streak costs +12.4k cycles a frame on CGA and +11.2k on Hercules -
over the 10k the owner's "if performant enough" was given as - and a
sixteenth +8.0k / +7.4k. Both are in front of him (Q6); the eighth is
built. Clips of the final look and of a missile warning with the scan up
are in the session's `options/final/` folder.

## Three parts: the data move out of the halves (2026-12-08)

**The story.** The same day, the shell half hit the wall it was sized
against: a NEW RUN screens agent's SHL grew from 21.5KB of image to 32.1KB,
STN was growing for the armoury and the conversations, the STORY topic
with it, and the shell half packed to 66,841 bytes - 1,305 over what one
`OSAPI_FILE_READ_AT` moves. Other agents were blocked on it.

**What was done** (REGULUS-SPEC 7.6.5). The data members - the panel TEXT,
the ART, the PROPS and the four topics, about 19KB packed - had only ever
been in the halves to balance the two reads; they became a THIRD group,
and each half is its modules alone: the data 19,357 bytes, the flight half
49,614, the shell half 46,868 on the tree it was built on, each with 14KB
or more of headroom. The number of groups became a property of the tables
(rrbudget's `GROUPS`, the spine's `rr_gdir` and `RR_NGRP`, the part table's
`%rep`, the Makefile's `RRGROUPS`), so a fourth is a row of each.

**Decisions.** The data's read needed somewhere to land, and no new claim:
it is read FIRST, into the shell half's block, which nothing holds at that
moment and which the shell half's own read overwrites right after. The
gate proves that order (a group with no module lands in a LATER group's
block) and holds the spine's table to it. The flight half's reload seam is
untouched: its members never included anything a flight-free mode would
take, so a reload of the flight half is still one read.

**A discovery.** The first measurement came back THREE reads worse, not
one: the data's read, at the top of its block, straddled the 64KB DMA page
at 80000h, and the kernel splits such a transfer and bounces a sector. A
group that expands nothing in its block can sit anywhere in it, so the
spine now slides it down to end at the page (`rr_gpage`, real mode only).
That made it 27 -> 29 reads and 16.0-16.1 -> 16.3-16.45 s at the CGA's first
door, instead of 30 reads and 16.5-16.8 s.

**What was tested.** `make`, `make mega`, `make regulusdebug`, the budget
and delta units (with red checks for a group WATCH and a data group read
after its host), and the rows `regulusmods`, `regulusmega` and
`regulus-topic` once each.

## NEW RUN's pages, built (2026-12-08, `RR_ABI` 93)

**The story.** The owner approved a storyboard - SHIPS, PILOT, UPGRADES,
PERKS, then a HUB with START RUN - drawn by a host model,
`tools/rrnewrun.py`, before any guest code existed. The guest was written
to that model function by function, and the row `regulus-newrun` holds the
glass to it pixel for pixel on CGA, Hercules and VGA.

**What the debugging found.** The first build froze on Enter: the machine
HALTed with interrupts off inside the attract demo's recording. A
memory-write breakpoint on that address caught `nr_sp` writing a grid row
there: the right panel's entry was read with the wrong page in BL
(`nr_cur` assumed a caller's register), so SHIPS took an UPGRADES name of
eleven letters, its eight-cell pad went negative and the blank-filler ran
65,535 cells round the segment, over the code. The second: the walk sent
PILOT straight to the hub (a fall-through in `nr_walk`). After those, the
row's remaining reds were the row's own: a KILLED slot is paid 10 CROWNS
by `run_end`, so the expected state has to come from the record, not the
META the test began with.

**The measurements and the decision.** The owner asked for 0.3-0.8 s. CGA
opens in 0.70-0.74 s; VGA 0.85-1.05 s; Hercules 1.11-1.30 s. Breakpoint
cycle counts on Hercules showed the black of both pages at 227 ms and
5,500-6,500 cycles for every 16 x 13 cell, most of it converting glyph
rows on the 8088. Built: blanks never drawn, and several-colour runs at 2
across. Left, with their prices, in SPEC 15.10: the panel edges as fills,
and a doubling table that SHL's slot (503 bytes idle) cannot hold.

**The jump tank made real** in flight with one line in each of NAV and STN
(`RR_JTANK`, `RR_JROW` macros in `rrabi.inc`); STN's class row is copied
per station open so a table is never written twice.

**Tested**: `regulus-newrun` on three adapters; `regulus-title`,
`regulus-run-new`, `regulus-slots`, `regulus-save-exact` once each.
Pictures of every page and state on each adapter, with the built hub and
SHIPS beside the storyboard, were made for the owner.

## NEW RUN's pages, faster (2026-12-08)

**The story.** The owner, on the pages' open times: *"If we can get faster
without costing a ton of space/ram/etc, then yes, run it; else, it can live
like it is."* So it was a bounded attempt: SHIPS at least a quarter faster
on Hercules and VGA, for about 600 bytes of SHL's image and 256 of its bss,
pixel for pixel - or nothing committed.

**Measure first.** A breakpoint on every routine of the page mechanism,
MartyPC's cycle counter between them, SHIPS opening from the title. The
earlier profile held on Hercules (the black of both pages a quarter of
the time, the rest runs), but VGA's 0.98 s was not its black (82 ms: one
write a byte reaches every plane) - it was mode 0Dh writing FOUR planes a
byte for every several-colour run, and up to four plane groups a scanline
for every single-colour one.

**What did not work first.** Drawing the grid rows whole - blanks too, one
run a row, no black under them - was the plan, and alone it made SHIPS
SLOWER on Hercules (1,171 ms) and VGA (1,199): a blank cost as much to
convert as a letter, and on VGA every blank cost four plane bytes. It paid
only once three other things were true: a blank is no glyph at all, a cell
the same as the one before it is a copy (418 of SHIPS' 928 Hercules cells -
the panel edges, the spaces), and VGA writes a byte ONCE through the
graphics controller's Set/Reset - the planes the ink and the paper both
light set to FFh, those both leave dark to 0, the glyph's own byte to the
rest, a second write only under a paper the ink lacks. Then VGA went from
1,218 ms to 734 in one step.

**Bytes against milliseconds.** Hercules' grid is 640 pixels of a
720-pixel screen; its 5-byte margins beside 24 rows cost ~150 ms as the
band's 52 small fills, because on an 8088 a scanline's overhead is most
of a short fill. Folded into each row's own write (`sh_mo` padded black,
the walk started 5 bytes left) they cost ~20. A second writer for that
cost 83 bytes and was replaced by the padding; a poll subroutine shared by
every writer saved 42 bytes and slowed every key by 1.5%, so the hot one
kept its own. The last 30 ms came from not searching the rows again for
every grid row in the band, and from drawing the ship window's cells as
black blanks inside the row's run instead of a fill that split it in three.

**Measured** (`tools/rrshlbench.py`, before -> after): SHIPS opens 748 ->
567 ms on CGA, 1,140 -> 794 on Hercules, 984 -> 678 on VGA - inside the
owner's 0.8 s on all three for the first time; every other NEW RUN page
16-31% faster, the title 5-17%, OPTIONS, SETUP and RESULT 2-3%; the keys
within the bench's scatter. SHL +632 bytes of image and +220 of bss; its
slot is still 47 KB. Tested: the host's `rrnewrun.py --check`, `make`, a
pixel compare of SHIPS, PILOT and the hub on all three cards at every
step of the work, then `regulus-newrun` and `regulus-title` once.

## Any size: a group read in as many reads as it takes (`RR_ABI` 91, 2026-12-08)

**The story.** The owner, on the three-group fix: *"Parts should be able
to be any size. Not that this seems to matter here; but the generic part
loader shouldn't have that limitation."* The kernel's part loader already
allowed it; the 64KB was Regulus's own, a single `OSAPI_FILE_READ_AT` whose
capacity is a word, and two tools that refused anything bigger.

**What was done** (REGULUS-SPEC 7.6.6). The group part became version 2 - a
dword length, a 24-bit stream offset in a byte that was always 0 - and its
row `OP_BIG`. `rr_gread` reads in chunks of at most 0FE00h whole sectors,
each at a segment `SEG_SUB` derives at its own paragraph, and in real mode
ends a chunk at a 64KB DMA page wherever the page falls on a sector, so
the kernel never has to split one; a stream past the read's first 64KB is
reached through a selector of its own. The gate lost its "one read" FAIL:
the block is the limit, and past one read the table WATCHes how many it
takes, since each costs about 400 ms at the door.

**Decisions.** The in-place proof did not need to change, and saying why
was the point: the whole group is read before anything expands, so the
chunks decide how bytes arrive and never where they lie. On kern_mega the
real bound is descriptors (a `SEG_SUB` per extra chunk and far stream), not
bytes, and a group that fits one read spends exactly what it did. The
alternates and composers stay one read each because their destination is
a 64KB slot, which is memory, not the loader.

**How it was tested.** A test knob, `RRGPAD=N`, pads the data and shell
groups with zeros to N bytes in a private tree. The host test runs the
ASSEMBLED `rr_gread` under unicorn, with the kernel's three cells answered
in Python and checked on every call, over the real groups and the padded
ones at three heap positions - and goes red when the stream offset's high
bits are ignored. On MartyPC the padded package reached the title in 38
reads (21.3 s against 16.35 s; the extra is the 144 sectors of padding),
and `regulusmods` and `regulusmega` were run over it as well as over the
shipped package.

## Conversations: a station's hail, a pirate's parley (`RR_ABI` 90, `RR_SIMVER` 38, 2026-12-08)

The owner asked for stations to HAIL on the first docking, for the
new-game screen "with the text typing out over time" to become THE
screen for every hail and discussion, with choices that CHAIN and
outcomes tied in "as generic as possible so that building any individual
discussion is as cheap as possible" - and for pirates who hail first,
take payment and jump away, so that "the start line is 'combat engaged'
not 'area spawned'".

**What was decided.** A conversation is DATA: a text file under
`apps/regulus/art/talks/`, compiled by `tools/rrtalk.py` into NODE
entries of the STORY topic, which the RAM topic store already holds - no
new part, no new module. A node is one page (a speaker, typed paragraphs,
one to four choices); a choice is a label, a list of one-to-three-byte
OPS and the next node. Conditions grey a choice with a reason (grey a
fact); actions change the run block (credits, the hold, flags, a greet)
or END the talk with an outcome (dock, fight, leave). The engine went
into STN, because the page, the speaker's box, the station record and the
run block were all STN's already; a module of its own would have copied
the page path. About 24 bytes of structure a node beyond its words.

**The station.** "First" is one bit, `RRFS_GREET`, in the per-station run
record the fuel wave had just made for the stock - no second table.
Docking by any route greets, so the home station never hails the run
that starts there.

**The pirate** needed the first NPC state that is not an attack:
`AI_HOLD` - it steers to you, stops, fires nothing, and engages when its
patience runs out or it is hit. The talk's outcome reaches the
simulation as an EVENT (`EVT_TALK`), so a recording replays a paid-off
pirate jumping away; credits and the hold are run-block edits, as a
purchase is. The fight is counted - and START spoken - at the engage.

**A merge on the way, and the owner's answers.** The rounds wave made a
weapon in the hold an instance with its ROUNDS while the parley was in
flight, and HAND OVER CARGO first freed each instance with it. The owner
then answered: *"Only cargo"* - the talk now takes trade goods (items
1-8) and leaves every weapon, utility and part where it is; *"only
sometimes the hail"* - a parley is a chance, about half, read off the
recorded seed's low byte rather than a new draw, so no recording moved;
*"each interdiction is its own event"* - no memory of a paid pirate; and
the demands wait for the economy pass.

**Measured**: C to the station hail's first frame 185 ms CGA, 355
Hercules, 164 VGA; a talk's step 71-109 ms and a typing frame 2.9-4.7 ms
(the backstory, 20.11). Tested: `regulus-talk` on all three adapters (the
hail, its offer page from the record, dock and greet, the redock's plain
viewfinder, JUST PASSING, the pirate's PAY and NO DEAL), the host's
`rrtalk.py --check` walking every graph, `t_regulus_talk`, the parley
recordings (`parley-*-wait`, `-leave`) in `t_regulus_sim`.

## Four waves merged, six rows red: who was wrong (2026-12-08)

Several waves - the load structure, OUTFIT's SELL, the conversations, NEW
RUN's pages - were each verified alone and then merged one after another,
and the next pass over the `regulus*` rows came back 30 passed, 6 failed.
Each failure was asked the same question: is the GAME wrong or the TEST?

- **The game** (`regulusmods`, `-debug`): STN's resident image was being
  WRITTEN. NEW RUN's jump tank (`RR_JROW`) copied the class row into a
  48-byte room inside STN's own code - one row, rewritten at every
  station's open, which breaks 7.4's PIN rule and on kern_mega writes
  through a code selector. The row moved to STN's bss (`st_jrow`); the
  image comparison that caught it stays the guard.
- **The reference** (`regulus-run-new`, `-debug`): the guest greets the
  home station at the docked start, which is the owner's rule (a station
  hails on the first docking only, and a new run has docked at home).
  `rrship.docked_start` now models it; `rrship.new_run` stays the block
  NEW RUN's save writes, before the station opens.
- **The test** (`regulus-run-save`): a greeted station raises no hail, so
  the save note's hold had no hail to hold against at home. The rule still
  has a case - an UNGREETED station's hail - so the leg clears the run's
  station records for its length rather than being deleted.
- **The test** (`regulusmega` 10b): NEW RUN's walk got shorter (three
  pages to the hub, not five steps), so the old four Enters STARTED the
  run before the composer was evicted, and no return door was taken. The
  leg now walks the pages as `nr_pages` does (Enter, Tab, Tab) and evicts
  before START RUN.

Tested: the six rows once each after the fixes, all passed.

## The first ways to earn credits (`RR_ABI` 95, `RR_SIMVER` 39, 2026-12-08)

The owner: *"Next up as well, lets start on a few ways to earn credits. The
basic ones first; I'm not sure how much we do or don't have."* What was
there: pods (H6) - drawn, scanned with S, ejected, a kill's pod, picked up
by flying into one under docking speed with CARGO TAKEN or HOLD FULL; the
debris field a kill leaves, with its TF_SALV roll since `RR_SIMVER` 10 and
no reader; SCRAP in the item table; MAGPIE's and GLEANER's salvage numbers
in `util_terms` and nothing consuming them; a market that bought anything
at 75%; `IA_SALVAGE` on wrecks and belts opening a placeholder. What was
not: a pod on the scanner, salvage, a better buyer.

**What was decided, and why.** *Salvage is automatic*, as the pick-up is:
"get near debris" and "fly into it" are the same gesture, there is no free
key worth spending a week before a key rework, and slowing to docking speed
inside 64-96 m of a wreck is deliberate enough. *A field holds loads* (1 to
3, its size and a seed bit - no new draw, so no recording's stream moved
for it), each one a small animation, and the last one *consumes* the field
as its pieces go into the hatch. *The animation is lines, in view pixels*:
the first idea was pieces converging from the field's projected centre,
but salvage happens INSIDE the field, where its centre is often behind the
ship and projects nowhere - so four streaks fly from the view's edges into
the hatch under the nose, a function of the field's seed and the tick,
replayable with nothing recorded. *The pod wins the scanner over the
station*, because it is the one contact you lose by leaving; a pod in a
fight stays off it (the second dot is a composition problem in two
renderers, priced, not built). *The recycling yard is a name*: the
generator already makes stations called YARDS, so a yard costs no draw, no
generator version and no byte - every module that knows the name knows the
yard.

**Built.** The reference first (`rrsim.salvage`, `fx_salv`; `rrship.
salvage_take`, `is_yard`, `earn_table`) with a recording
(`salvage-wren-s3.rrc`) and red arms (`SALV_RULE`, `SALV_ANIM`), then FLT
(`fl_slink`, the tick's step, `fl_fsalv`, the pod contact), SCR (`nv_salv`,
checked under unicorn against the reference for every class and fit,
`t_regulus_salv`), VID's pod blip and name, STN's yard (record, price,
title) and the hail's seventh services line. One bug worth the diary: the
link's salvage was first called from inside the pod link's "something to
do" branch, so a salvage with no pick-up beside it was never taken - the
host checks passed and the emulator row's first run showed the hold full of
scrap and the field untouched.

**Measured and tested**: SPEC 12.10.9, 19.18.12; `regulus-salvage` (new)
and `regulus-pod` (the radar leg) on CGA, a lone Hercules and mode 0Dh.

## Scanning what is here, and a pod beside a fight (2026-12-08)

The owner, after the first ways to earn credits: *"For cargo pods - can we
scan them to see their content?"*, *"For scanning in general - if you are
out of nav mode, can we scan the station/local thing anyway?"*, and on the
second scanner dot priced at about 150 bytes a cockpit build: *"We could
use this in a rescue mission. Pick up an escape pod while in a fight. Might
be worth 450b? Try it, see if it doesn't kill performance."* On the pod
beating the station on the scanner (Q90): *"pod first is fine"*.

**What was found first.** A pod's scan had existed since H6 (`CARGO POD`,
a line a stack) and nobody could reach it: S scanned the SELECTION's full
scan whenever there was one, and the pod only with none - but the overlay
latches a selection at the first arrival and never clears it, so after the
first minute of a run S always opened the viewfinder on some POI far away.
Out of nav mode it was the same, and the station beside you was never
scannable at all: `HERE` is never selectable. The rows did not see it
because the pod row poked the selection to "none" before pressing S. The
old S rule is now a table in SPEC 17.12.3, written down before it changed.

**Decided.** *S scans what the scanner shows*: out of contact, the pod the
scanner's contact rule picks (thing 0, else 1) comes first, at any range
(the 2 km gate went: a ship's scan has none), in nav mode too; then in nav
mode the selection's full scan as before, and out of nav mode the LOCAL
thing - the POI that is HERE - as a COMPACT scan with a second S for the
full one, the S rule's grammar for a fight. A POI form whose POI is HERE
closes on the 8 s clock, not on the overlay; that one compare is the whole
of the close rule's change. *Scans stay instant*: there has never been a
progress phase. *The value on the line is the listed value* (`4 FOD  4T
100CR`), because the station's price depends on the station.

*Two dots, one instrument.* 12.10.8 had priced a second scanner instrument
(an `RPI` row, its cache, a share of the round robin) or two masks in
`vid_dbox`. The second won: the scanner keeps one record and one 32-byte
cache, the pod's display key sits after the enemy's, and every box either
dot writes is the saved background with BOTH dots laid over it - so the
two can overlap (dead ahead and dead astern share the scope's centre; the
first run of the row put them there by accident) and neither erases the
other, and no pixel is written with anything but its final value. The pod
comes straight off RRSA, which FLT has written every frame since `RR_SIMVER`
10 and nothing read: no FLT byte, no `RR_ABI` step.

**Built.** The reference first (`rrship.pod_value`, `pod_lines` with the
value, `POD_SCAN_HU` retired), then SCR (`nv_kscan`'s out-of-contact arm,
`nv_podnear` as the scanner's pick, `nv_pline`'s value off a new `rl_ival`
table, `nv_cupd`'s HERE clock, `nv_lvb` 64 -> 96 for four value lines),
then VID (`vid_dkey`, `vid_dset`, `vid_dmove`, `vid_dlay`; `vid_dbox` laying
both descriptors in VIDH, VIDC and - a plane at a time - VP).

**Measured.** Bytes (`rrbudget`, image / bss): SCR 19,996 -> 20,164 (+168)
/ 1,691 -> 1,723 (+32) - 94 of it the value table; VIDH 9,373 -> 9,491
(+118) / +25; VIDC 8,852 -> 8,970 (+118) / +25; VP 9,302 -> 9,428 (+126) /
+25; FLT, NAV, STN 0. The 360KB disk: 208 of 354 clusters before and
after. The frame, the second dot alone (CGA, `rrbench scenes` stage P with a pod
and without, the same 81 fight frames): the HUD +0.9k cycles a frame on a
522k frame, +7.6k in the worst tenth; the whole frame +3.1k, most of it the
simulation keeping a pod at all. Far under the "few percent" the owner
asked about, so the two dots stay in - on a commit of their own all the
same.

**Tested.** Host: `make`, `checkdocs`, `t_regulus_drop` (now also SCR's
`nv_pline` against `rrship.pod_lines` for every item and count, with
`rl_ival` zeroed as its red arm), `t_regulus_salv`, `_ship`, `_budget`,
`_delta`, `_text`, `_stn`. The row `regulus-pod`, changed, on CGA, a lone
Hercules and mode 0Dh: the pod scanned with a selection standing (red on
the old rule, which opened the selection's full scan), its value line; S
out of nav mode beside LOCKSIDE - the compact, the full, the compact again,
Esc; and a gunship pinned beside the pod - both dots in VID's cache on
every page, the pod's in its own style, and only the enemy's once the pod
is poked away. Its first run failed three times on the row's own check
(the panel record keeps its form byte after a close; `RRSI_CONS` is the
truth) and passed after that fix. The pictures are the row's shots.

## What am I looking at: the station's detail panel (`RR_ABI` 96, 2026-12-08)

**The ask.** The owner: *"For a station's buy/sell - can the bottom half of
that screen show what the item/items stats are, with its already existing
icon? I never know what weapon/utility/etc I'm looking at."* The market
and OUTFIT listed names and prices; a FOWLER or a GLEANER was a word.

**What was there, honestly.** No item icon had ever been drawn: the item
table's `glyph` byte named an 8x8 icon nobody made (19.4, "no icon font
yet"), and weapons and utilities all shared one number. The only pictures
that fit items were NEW RUN's five perk icons (MANTLE, HAUBERK's shield,
QUIVER's flare, SQUIRE's aim, PANNIER's hold), drawn by SHL as its own
glyphs. The stat words existed only as the PARTS tab's pane (name, form,
rack) - in STN, which the SHL code cannot be called from anyway.

**Decided.** *A list over a panel*: the right part's last seven text rows
are the panel on every adapter (the bottom half on the 320-pixel screens;
Hercules keeps a longer list). *The market scrolls* (6 items visible, 16 on
Hercules), and *OUTFIT stops previewing the form under the slots* - inside
the form only the cursor's slot's row stays above it - because six slots
and a panel leave one row for a form. *Numbers from the engine record*,
upgrades applied by the derive's own `rd_wup`, in plain units (rate a
second, range in km, speed in m/s), so a table row added shows with
nothing added. *The comparison* is the panel's last line on a FIT row:
what the slot holds now, `NOW FLINT DMG 2 2.6/S`. *The icons are shared
as data*: one art source (`rricons.py` imports the five perk pictures from
`rrnrart.py` and adds sixteen), one table in the ART in TABLES (`RRA_ICONS`)
that any module can read - rather than a copy in STN's image. That moved
704 bytes out of slot M4 and the shell half into a shared segment that was
already 8KB whatever it held.

**Built.** `rrship.item_panel` and friends (normative), `rricons.py`, the
ART's header word, STN's `rrstnpan.inc` (the subject, the lines, the icon
put once when it changes, the icon's cells kept out of the text cache),
the market's window and OUTFIT's new list in `rrstn.asm`.

**A discovery.** The first look on MartyPC showed the hull's checker in a
cell beside each icon: the icon was 16 pixels and its place three cells,
and the third cell was neither text (kept out of the cache) nor icon, so
it kept whatever the screen had there before. The put is now 24 pixels
wide, its last column paper. The unicorn rows could not have seen it -
they read the text cache, and the cell was a blank in it.

**Measured** (MartyPC, CGA, ms; REGULUS-SPEC 19.18.13 has all three
adapters): the market's open 218.6 -> 290.0, its cursor 83-86 -> 135-166;
OUTFIT's open 289.6 -> 282.1, into its form 78.1 -> 143.0, the form's
cursor 81-134 -> 107-178. A cursor move pays for the panel's changed cells
(~0.9 ms each). **Bytes**: STN +3,295 image, +101 bss (slot M4 39 -> 42KB),
the shell half's group 57,300 -> 59,816 packed, the ART +706.

**Tested.** `t_regulus_stn` (unicorn): every row of the market and OUTFIT
pages - the panel's seven lines included - and the icon STN put, against
rrship, over 40 cases on both screen forms, with three new red arms (a
wrong rate of fire, a wrong comparison, the market's window lost). One
look on MartyPC per adapter (CGA, Hercules, VGA): the pages equal rrship
on the glass's caches, screenshots of the market, OUTFIT's slots, SELL,
REMOVE and FIT rows. Not run: `regulus-hold` (the owner's rule: only the
rows a change adds or changes), which holds these pages on MartyPC too.

## The owner's answers on scans: nav mode's S, a debris scan, the real range (2026-12-08)

The owner answered the five questions the scans left (Q92-Q96): a debris
field's scan *"if nothing else is there, yes"*; on the pod coming first in
nav mode too, *"nav is a chosen mode, so it has precedent"*; the listed
value is fine; for the local scan's `0K KM`, *"Show the actual distance"*;
and no other second dots.

**Decided.** *Nav mode keeps its S*: the overlay is a choice the player
made, so with it on S is the selection's full scan again (the pod only with
no selection, the rule before the scans' first round); out of nav mode the
order is the pod, the local thing, then a debris field, then the
selection. *The debris scan is a reading*: another agent is turning salvage
into a key as this is written, so SCR's new `nv_flive` reads the field's
own bytes and the ship record and changes nothing - and it carries its own
copy of the salvage bonus and the load's arithmetic rather than reaching
into `nv_salv`, so the two pieces of work cannot collide in one routine.
The copy is held to the reference (`rrship.field_scan`, built on
`salv_loads` and `salvage_units`) by a unicorn sweep, so when salvage's
rules move the test says where the scan went stale. *The real range* is
the local object's own range word, in metres under a kilometre and in
kilometres with one decimal above; a planet or a sun that is HERE has no
such word, so it shows the NAV grid's distance in its own 100 km steps.

**Built.** References first (`rrship.field_scan`, `field_lines`;
`rrnav.metres_text`, `here_range`; the TEXT part's `DEBRIS` entry
and its `LOADS` and `SCRAP` keys in `rrtext.py`), then SCR: the S rule's two
arms, the thing finder made kind-blind (`nv_thnear` behind `nv_podnear`
and `nv_fldnear`), `nv_flive`, `nv_fbon`, `nv_hrng`, and the pod's close
rule following the kind a scan was opened on.

**Measured.** SCR +381 bytes of image and +7 of bss (its slot 253 bytes
idle, was 641), the TEXT part +85, the 360KB disk 211 -> 212 clusters; no
other module and no `RR_ABI` step. SPEC 17.12.5 has the breakdown.

**Tested.** Host: `make`, `checkdocs`, `rrtext --selfcheck`, and
`t_regulus_drop` - now also `nv_flive` against `field_lines` (every class,
four fits, three radii, seven seeds, every loads count, red with the
class bonus zeroed) and `nv_hrng` against `here_range`. The row
`regulus-pod`, changed, once on CGA, a lone Hercules and mode 0Dh: nav
mode's S with the pod there opens the selection's full scan; the local
scan's RANGE is the station's real distance; and after the leg's gunship
is killed, with its pod poked away and HERE poked to none (a field with
nothing else there is what an interception leaves), S is the debris
field's scan with the reference's numbers. It passed on all three at
the first run; the shots showed the CGA's 15-cell title bar cutting `SCAN
DEBRIS FIELD` to `SCAN DEBRIS FI`, so the entry is `DEBRIS` (the TGT
well's word for a field) and the CGA leg ran once more, green.


**Merged with salvage by key** (the same day). The salvage rework landed
first, with R's own `nv_sbonus`, so the scan's private copy of the bonus
went and the load's arithmetic was split out of `nv_salv` as `nv_sload`,
which R and the scan now share - the debris scan says what R gives by
construction, not by a test alone. Against the merged tip (`fd27cf376`)
SCR is +303 bytes of image and +7 of bss, leaving its slot 68 bytes idle;
the disk stays at 212 clusters. R and S read the same HERE but rank it
differently (R: a field you are inside first; S: here's POI first) - SPEC
17.12.5 writes that down, Q107 asks about the planet case.

## Salvage by key, wrecks salvaged and belts mined (`RR_ABI` 96, `RR_SIMVER` 40, 2026-12-08)

The owner answered Q89 and widened the job: *"Salvage should be a key"*,
and *"Salvage: Can apply to wrecks, with a chance of a pod spawn after
salvaging a wreck. Asteroids can mine instead of salvage - just means you
get some sort of rock cargo to sell, instead of scrap."* What was there: a
debris field's loads taken AUTOMATICALLY the frame the ship slowed inside
it; wrecks and belts carrying `IA_SALVAGE` and an Enter that opened the
placeholder `SALVAGE NOT YET AVAILABLE` screen.

**What was decided, and why.** *The key is R* ("recover"): free on the
83-key keyboard, no flight key and no typed key of `SYSTEM`, one row of the
typed keys' table for the coming rework to move; SHL's R (a seed's roll)
lives on a SETUP page where nothing flies. One press takes one load - a
gunship's field is three presses, and the line offers the next as soon as
the animation ends. *The line says what R would do*: `R:SALVAGE DEBRIS`,
`R:SALVAGE <WRECK>`, `R:MINE <BELT>`; Enter takes nothing at a wreck any
more. *A wreck or a belt is worked ONCE A RUN* - the persistence question
had three answers: a bit in the system record (lost at every arrival, so
farmable by a lane and back), new bytes in the RUN block (a save version),
or the stations' run records (19.18.10), which are keyed by node and POI
and had a spare bit nobody used. The third costs no byte of the save and
was taken; its limit (12 records shared with the stations) is Q104. *Every
number is the place's KEY*, `rrgal.mix(system seed, POI)` - the stations'
own first step - so no draw and nothing stored. *The animation needed a
thing*: 12.10.9's pieces belong to a field thing, and a wreck is a NAV
place, not a thing, so the event's new form (`SALV_LOCAL`) makes a
`TK_WORK` thing that is ONLY the animation and is dropped at its end; the
pod, when the key leaves one, is an eject's pod with a kill pod's contents
(`LOOT_KILL`, the block's seed), so SCR's pick-up needed nothing new.
*ROCK* is a new trade good under SCRAP's value: ORE already existed at 30,
and a belt paying ORE would have made stopping at a belt worth four
wrecks. Inserting it at item 9 moved every part's, weapon's and utility's
item id up one - nothing is shipped, the tables are generated, and the two
hand-written bases (`STN_IW0`, `STN_IU0`) were the only casualties, caught
by `emit_load`'s own assertion.

**Built.** The reference first: `rrsim.work`, `thing_new`, `pod_born`'s
seed, `frame_things`' work thing; `rrship.work_take`, `work_key`,
`work_units`, `work_pod`, `work_flight` (the new recording
`work-wren-s3.rrc`) and `earn_places`; `rrnav.offer_text`; every recording
regenerated for `RR_SIMVER` 40. Then FLT (`fl_thnew`, now shared by the
field, the pod and the work - which paid for most of FLT's own growth:
FLT had 75 bytes left in its slot), NAV's line (`nv_fsalvq`, `nv_pworked`,
shared source in `rrnavm.inc` with SCR), SCR's R (`nv_ksalv`, `nv_kwork`,
`nv_salv` without its latch).

**Found on the way, not ours, fixed because the row went red**: the
station's inventory panel on HERCULES wrote a THRESHER with a full rack
(`THRESHER 240`) over its own `GUN` label - the name and rounds are 12
cells in a 10-cell field. The lo form already fell back to the label; the
Hercules form now falls back to the name (STN's `st_mword`, 16 bytes). And
the reference's panel title and speed line counted an UPGRADED INSTANCE in
the hold as weighing nothing (`hold_mass` without the armoury), where the
guest counted it right. Neither had a case in `t_regulus_stn` until the new
item shifted its random fixture.

**Measured**: bytes in SPEC 12.10.10 (FLT +8, NAV +211, SCR +258 and +3 of
bss, STN +45, SHL +1, the spine +1); the disk 208/354 clusters at 360KB,
unchanged. **Tested**: `make` (the fast tier), `checkdocs`,
`t_regulus_sim` (the new recording and its red arm), `t_regulus_salv`
(rewritten for R: 2,016 field cases and 720 wreck and belt cases against
the reference, three red arms), `t_regulus_ship`, `_stn`, `_save`, `_nav`,
`_navmod`, `_text`, `_budget`, `_talk`; the row `regulus-salvage`, extended
for the key, a wreck, a belt and ROCK sold, on CGA, a lone Hercules and
VGA - five runs to green, each re-run after a harness fix (below), the last
for the pictures; its screenshots are the look (76 s for all three).

**What the row taught.** The first emulator pass went red for the
harness's reasons, not the game's: the RUN block's saved part carries the
run's clock, so "nothing changed without the key" has to compare the HOLD;
a station's raised hail outranks the offer for its 15 s; and the message
line is redrawn by VID's round robin, about a second behind the text NAV
writes, so the animation is checked from the press and the note captured as
it is said. Worth knowing for the owner's test: **the line lags**, so after
a take `R:SALVAGE <NAME>` can still show for a moment while the pieces fly.
The belt in the row is a POI of the record poked into a belt (and the local
object poked 250 m ahead), so its picture shows the home system's wreck
model, not an asteroid.

## The factions: six voices, eighteen pilots (`RR_ABI` 98, `RR_SIMVER` 41, 2026-12-08)

The owner approved the factions plan in one line - *"The factions sound
great; good style! Klang is fine."* - and answered the rest: *"KRAG is
enemy only"*, a shared base face *"as long as the end result looks good and
distinct"*, *"For the org: Business suits cyborgs."*, all the pilots in RAM
because a per-arrival read means *"we have to read a disk during normal
play"*, and, about the topic store's 12KB warning, *"We're going to have a
lot of text. The 14kb is made up."*

**One table.** Factions and pilots had been spread across five tools as
placeholders (LANE GUARD, PIRATES, the ASH REAVERS, one pilot). They are
now one file, `tools/rrfac.py`, that every other tool reads. The faction
ids kept the two that existed (SCALLYWAGS at 3, THE FEDS at 4) so no
recorded encounter row changed its faction byte; THE ORG and THE KLANG
took 5 and 6. The galaxy grew to six sectors, one a faction, so every
faction is somewhere in every run.

**The words did not fit in one topic.** The plan had the station talks and
the parleys in one FACTION topic at 8,116 bytes, "tight" against the
window's 8,704. With the re-hails moved in (below) it was 8,909, so it
became two topics, HAILS and PARLEY - and the guest needed no new byte to
know which: *a talk's topic is its speaker's*. A station speaks HAILS, a
pilot PARLEY, nobody STORY. STN reads the topic off the talk block's
speaker byte with a three-byte table.

**The re-hail moved out of the TEXT part.** The plan had a hail template
a faction in the TEXT part. Six templates took the TEXT to 6,041 bytes,
past its 5,632, and the TEXT part has no room to grow (MODELS' first 7KB).
So the re-hail - C at a station already greeted - became the fourth node
of each station talk (HAIL1, HAIL2, HAIL3, REHAIL), opened the same way the
first hail is. It costs the TEXT nothing, it is the faction's voice, and
it scales: a faction's words are all in one talk.

**Which of three hails is the station's own hash**: the same
`mix(seed, poi + 1)` the scan templates use, so a station greets the same
way every time and the guest already had the routine (`nv_texp.mix`).
The unit row checks over two galaxies that all three hails and all six
factions are actually met, and that SCR's tables are the reference's (a
swapped table entry goes red).

**The pick is by the row.** An interceptor's pilot is its faction's, the
encounter row's ship's low bit choosing which of two. No draw, so the
recorded stream of draws is untouched and only the spawn record's pilot
byte moves - KRAG still flies SCALLYWAGS' fighters and raiders, which is
why most recordings changed only through the galaxy. NAV's first version
read the pilot table through DS - which in NAV is STATE, not the module -
and the build said nothing; the fix reads it through the module's segment
(`NP_OWN`), the same way the hail line's name table is read.

**Sixteen faces, drawn as code.** 864 hand grids (16 pilots, three grids,
nine overlays) is not a day's work, and hand grids drift between adapters.
`tools/rrfacegen.py` draws each pilot as a short function of shapes in the
24 x 28 portrait space and rasterises it twice - at 24 x 28 and at
Hercules' 48 x 44 - so the two agree; the eyes and mouth states are the
same drawing again, cut into rrface's boxes. Its output is rrface's own
`.face` format, committed; nothing draws art in `make`. Looking at the
sheets changed three things: the Hercules faces came out grey and muddy
(skin mapped to a 75% pattern, faces dissolving into the patterned
grounds), fixed by mapping skin to white and outlining twice on Hercules;
TEMP's hard hat vanished into Gorse's yellow ground, so the intern got a
white visitor's hat; and CGA's checker ground was loud, so the Guild's is
sparse dots.

**Not built**: the pilot store that puts each pilot's own face and lines
in the cockpit well. Every enemy still wears KRAG's face in flight; the
names, the talks and the pilot ids are already right. The store is sized
from the real assets (14,088 bytes VGA, 6,391 CGA, 9,338 Hercules - under
the plan's estimate) and written into SPEC 21.8.

**The topic store's ceiling, re-derived.** The 12KB warning was a number
somebody chose. What binds the store is one segment (word offsets: 64KB)
and a byte of flags (8 topics). rrbudget now prints that, fails past it,
and watches at 48KB; today it is 13,584 bytes. The next step, before it is
needed: keep the store packed (LZ4, as the door already has it) and unpack
a topic as it opens - no disk read, about 1.4x the words a byte.

## Every faction's hulls fly (`RR_ABI` 99, `RR_SIMVER` 42, 2026-12-08)

**The story.** The faction-ship prototypes (plans/completed/REGULUS-FACTION-SHIPS)
were twelve hulls the owner could pick from, built so that nothing in the
game moved. This round wired them: eleven became props 38-48, every hull
became a row of the enemy table, and an interception now picks its hull
from the faction it belongs to rather than promoting a fighter by tier.

**Decisions.**

- **A livery, not a second copy of a hull.** A shared hull (the fighter,
  the gunship, the raider) flies for several factions. Rather than author
  a recoloured model per faction, a livery is an 8-byte colour map, six
  of them in the PROPS part's trailer (49 bytes), applied once when R3D
  copies the model into its guest slot. The level byte the frame already
  hands R3D had four spare bits; the livery rides there, so no call grew
  an argument. The guest slot is keyed by (id, livery), so a liveried
  built-in hull is copied into the slot like a prop.
- **The ladder is a table, not code.** 108 bytes in NAV: faction x band
  (tier under 3, under 5, the rest) x slot x two picks, the pick taken off
  one bit of the seed. The old promotion (19.9.1) is retired whole.
- **The livery travels in the spawn record without widening it.** Bit 7 of
  the ship byte says "liveried", and the livery is the faction's low
  nibble - every faction id is its own livery.

**What was found.** On CGA's four colours SCALLYWAGS LOCAL 9 and THE KLANG both come
out solid magenta; on Hercules three liveries read close to the authored
hull. The livery tells a faction on VGA; on the 1983 adapters the name
does (SPEC 11.6.3 records it). Two pieces of code assumed the ship byte
WAS the encounter slot - the parley jump and the navmod row's parley
check - and both were wrong once a ladder chose the hull.

**Measured and tested.** Every guest/host exactness check holds: `rrexact
livery` on all four R3D cores, `t_regulus_navmod`'s new LADDERS leg (red
when the pick bit is flipped in the guest), `t_regulus_ship`'s table
check, and all 48 recordings regenerated. Costs: R3D +191 to +197 bytes,
NAV +177, FLT +745, SHL +647; the claim and spine 345 KB with 109 KB
headroom; regulus360 213 of 354 clusters. The four ladders whose
factions no encounter table names yet are built and unreachable.

## "I looted this, what is it?": the inventory's popup, DPS, the icons redrawn (2026-12-08)

**The answers.** To the panel's five questions the owner said: a key in
the inventory for a POPUP of the same stats ("That benefits looting too");
the icons are fine if decent, an art pass welcome at no growth ("I thought
everything that went into a cargo bay already had an icon"); DPS if there
is room; and, on where the words live, "stations probably isn't the place
for them". He did not follow the OUTFIT layout question; it stays as built
and goes back to him with two pictures.

**What existed, said plainly.** The hold's cells have only ever drawn an
item's 3-letter label over its count (`ORE`, `SKR`, `MNT`). No picture of an
item existed anywhere before the detail panel - the item table's glyph
byte named an icon nobody drew.

**Decided.** *D* opens the popup (DETAILS; free on every inventory page and
on the 83-key keyboard), on the HOLD tab, the PARTS tab and the station's
SELL grid; D or Esc closes it, any other key closes it and acts - an arrow
with the popup up closes it and moves, which is cheaper and draws nothing
twice, where redrawing it over a moved cursor would have meant cells drawn
under it first. *What the popup covers is saved and put back*, not
redrawn: the foot strip's save (`st_fxfer`) was made general (`st_rxfer`)
and, on the two-page cards, saves to the OTHER page - whose view R3D
redraws whole at the close anyway - so only CGA pays RAM for it (2,736
bytes of STN's bss). *The words stay in STN*: STN is the in-flight
inventory as well as the station, so one copy serves both, and TABLES -
where the icons went - has 671 bytes free against the words' 889. *DPS* is
`dmg x 364 / cool` tenths, at the right of the weapon's sixth line; its FX
words were shortened so both fit (`CHARGED SHOT`, `IGNORES FLARES`). ROCK,
salvage's new good, got its line ("RAW ROCK FROM A BELT").

**The art pass.** Seventeen icons redrawn at the same 16 x 16 and 704
bytes: SCRAP a heap of bent metal, ORE a flecked rock (ROCK shares it),
FOOD an apple, MEDICINE a medical case, MACHINES a gear, LUXURIES a cut
gem, EFFECTS a suitcase, CRATE a braced crate, a spanner for a part, a ray
gun, twin barrels, a plasma bolt, a missile, a flak burst, a chip.

**Measured** (MartyPC, CGA / Hercules / VGA): the popup opens in 130-149 /
140-154 / 133-149 ms and closes in 26-29 / 28-30 / 50-53 ms; the screen
after a close is pixel-identical to the one before the open on all three.
**Bytes**: STN +775 image, +3,321 bss (slot M4 43 -> 47KB); the shell
half 60,422 packed, 4,091 short of a second read.

**Tested.** `t_regulus_stn`: every cell's and slot's popup in forty cases
on both forms (1,440 popups) against `rrship.inv_popup`, every close
restoring the card byte for byte, a red arm that skips the put back. One
look on MartyPC per adapter (HOLD, PARTS, SELL popups; OUTFIT's slots),
and one on the tree before the panel for OUTFIT's old page.

## Eleven new things in the sky (`RR_ABI` 100, `GENVER` 5, 2026-12-08)

The owner picked from the prototype list (docs/plans/completed/REGULUS-BACKDROPS.md):
*"Ringed giant, moon system, binary star, pulsar, black hole, comet (with
model when you jump there), spiral galaxy (prop only; not an in system
destination), rockfield (with model when you jump to it), shattered
planet, derelict (with model when you go there; maybe 3 of these total,
types), dyson (will be in regulus itself; the system we'll design
out)"*, and: *"we're not really going for comedy ships and props."*

**One interpreter, not eleven routines.** The prototype drew each kind
from four primitives R3D already had - a convex polygon, a disc, a
planet's two halves, a line. So a kind became DATA: an op list of signed
bytes in 1/64 of the disc's radius, turned by the record's night vector
and scaled by blob 0's disc, one interpreter in R3D (`r3_tpl`, 617 bytes)
and one in `rrrender` (`draw_template`). `tools/rrbdtpl.py` authors the
lists in the prototype's own screen frame and compiles them, so a kind
looks at its reference night exactly as its prototype did, and both
renderers read the same bytes - there is no second copy to drift.
FULL and FAST are two masks on the same list: an op the FAST picture
keeps is written once. F4 became FAST BACKDROPS.

**Sky bodies are a FORM, not a kind.** The tempting design was eleven new
POI kinds. Every rule NAV has - the tangent, the separation rule, the
glare, the jump, the arrival - is keyed on SUN and PLANET, and a ringed
giant is a planet. So a body keeps its kind and gains a FORM in its
record's spare byte 15: the picture and the scan's KIND word change and
nothing else. The generator draws the forms LAST, after the gates, so
every seed's places, names and models are what GENVER 2 made of it: one
byte of a few bodies differs. A star's form is drawn at its flare's size,
the angle its rule already keeps clear. A star has no light to turn it by
(it IS the light), so a form with no light at it turns off the system's
pole: steady while the view turns.

**What broke, and how it was found.** Two things, both by a row going
red before anything was claimed. The forms never appeared in the guest:
the generator's gate loop left by `jae .zones`, straight past the new
step - `regulus-forms` saw the record differ at byte 31, the panels say
PLANET, the backdrop kind 2. And the lone Hercules HUNG in `rrexact`: a
paged build's line routine reckons its pieces into whatever
`r3_lfdst`/`r3_lfcnt` last pointed at, which for a template line was the
LAST MESH LINE's slots from a previous frame - so line pieces were written
into R3D's own code. A memory diff of the slot before and after one
scene found the bytes; the fix points them at `r3_dvb` for the template's
lines.

**What it costs** (SPEC 6.5.1, MartyPC on three adapters): most kinds are
dearer than the nebula, the dearest scene the game had. The ringed giant,
galaxy, black hole and dyson are about twice the nebula's worst tenth at
FULL; FAST brings the binary star, pulsar, moon system, comet, rock field
and two derelicts under it, and leaves six still 3-35% over. 2,282 bytes
in every R3D build; W2 42 -> 44KB.

**The second round: a backdrop from afar, a model up close.** The comet,
the rock field and the derelicts were asked for WITH A LOCAL MODEL for
when you jump there. A local thing in NAV was a square from afar and a
model up close; nothing was a backdrop from afar. The cheapest honest
mechanism turned out to need no new state at all (SPEC 17.1.2): byte 15,
the FORM, already said "draw this POI as that template"; a LOCAL POI that
carries one is simply treated as a planet by the sky - a candidate for
the area, held apart by the same rule, a disc at the planet's glare
threshold - and stays the ordinary local object when you arrive. Byte
15's high nibble became the variant, so the three derelicts are one
form. The four models are new props (49-52, after the ships' hulls):
a pale lumpy nucleus, a gutted warship with its prow drifting beside
it, a hauler come apart, and a torn habitat drum on a truss stub - each
under the built-in station's cost at 150 m on all three adapters.

The galaxy needed even less: decoration is the sun's unused aux byte (an
azimuth and a hemisphere, 75 degrees off the plane), drawn only when the
area has nothing else in view and the area's own rule keeps it clear of
every item, so it can never be swapped for a body by a turn (17.1.3).

**What it cost that was not bytes.** Each formed local is one more area
candidate, and the area build's total grew past its 160k reference
bound: the worst of 2,000 systems is 219k, so the bound is 240k now
(18.8.2 (c)); no single tick sees it. The TEXT part had 3 bytes to spare
after the merge with the factions' and the ships' text: the COMET's
paragraph lost its opening name, and two never-asked KIND words are
empty. The guest generator draws exactly what rrgal draws - 2,051
generations byte for byte - after the refusal path's hardest seeds were
found afresh for the new stream.

The dyson is never generated: `FORM_DYSON` waits for REGULUS' own
record; bench area 13 shows it. Six kinds' FAST are still over the
nebula's worst tenth; the cheapest cut for each is proposed (SPEC 6.5.1)
and left for the owner.

Pictures: `build/regulus-proto/backdrops-ingame/` (every kind and
variant, FULL and FAST, captured off MartyPC by `RREXACT_SHOTS` on CGA, a
lone Hercules and VGA).

## After the merges: five red rows, one game bug (2026-12-08)

The regression pass at 1829e8a17 - salvage, scans, the station panel, the
inventory popup and another session's factions all merged within a day -
ran 37 rows and failed five. One was the game; four were tests the merges
had left behind.

- **`regulus-fuel` - a GAME bug, from the salvage wave.** The J refused
  for NO SUB FUEL showed `?:? --- 1488K` on the message line instead. NAV's
  `nv_note` works out what the line should show with AX the key, and AX was
  zeroed once at the top; salvage put `nv_fsalvq` (which leaves AX the
  ship's speed) and `nv_pworked` (AL here) in front of the selection's
  branch, whose "nothing in an area" exit kept whatever AX held. A garbage
  key is a selection line for a garbage POI, and it displaced the timed
  refusal. Fixed by clearing AX at that branch: **NAV +2 bytes** (22,037 ->
  22,039; slot M2 idle 374 -> 372). No sim, save or ABI change.
- **`regulus-dock`, and `regulus-run-save`'s `regulusgen` dock step -
  stale tests.** Both pressed C at the GREETED home station in a run and
  waited for the viewfinder (mode PANEL). Since the factions (`RR_ABI` 98,
  REGULUS-SPEC 21.3) C there is the faction's RE-HAIL - mode HOLD, STN's
  talk, REQUEST DOCKING its first choice; the viewfinder's hail is a
  Skirmish's alone. One helper, `regulusgen.rehail_dock`, now checks the
  talk block (a station speaking, its own faction's REHAIL node) and docks
  through it; 20.7's sentence that still said "the viewfinder's hail as
  before" is amended.
- **`regulus-talk` - a stale test, written by the factions wave itself.**
  After the new RE-HAIL check it pressed Esc twice, "the text out" then
  LEAVE. A talk's Esc has always been its END or its LAST choice at once
  (`st_ktalk`), so the first Esc LEFT and the second landed in the flight
  and left the run: TITLE, then DEMO, and the JUST PASSING hail after it
  waited for a STN that never came. One Esc now, with the outcome (none)
  and the greeting (kept) checked.
- **`regulus-topic` - a stale test.** It hard-coded four topics, four
  reads and `RRI_TOK` 0Fh; the factions' HAILS and PARLEY made six (3Fh).
  The counts are rrtext's now (`TOPIC_ORDER`), so the next topic does not
  turn it red for the wrong reason; 19.11.2's "four reads" amended.

The GENVER/GALVER move did NOT break a row by moving a named place: every
seed-and-name check (`>SEVONE`, `>ANTOR`, NOMAR, TAVELON) is derived from
rrgal at run time. All five rows green on CGA, Hercules and VGA after.

## Every pilot its own face and voice (`RR_ABI` 101, `RR_SIMVER` 43, 2026-12-08)

The factions wave left one thing standing: every enemy wore KRAG's face
and spoke KRAG's lines. This round built THE PILOT STORE (SPEC 21.8), let
the pick reach every pilot, and let every faction parley.

**The store did not go where the plan put it.** The plan had VID copy the
own and the target pilot's asset into the ART's two sides at each arrival.
Measured, VID's slot had 250 bytes free and the ART 671; a copy routine in
three VIDs and two portraits' worth of ART would have spent both. So the
store stays where it lands - TABLES past the ART and the glyphs, at 8KB -
and every reader POINTS into it by pilot id: a directory of 19 words, id 0
the blank portrait, so "nobody" needs no code. VID's whole change is a
nine-instruction `vid_psel`; 89 bytes in each VID, 155 left in the slot.

**One adapter's store, three on the disk.** The three stores are members
of the data group, which the door already reads in one go. A member's id
is the VID that adapter loads, and the spine's decoder skips a member
whose id is not `rr_vid` - eight bytes - so a CGA machine expands 6,560
bytes and a VGA 14,862, into a TABLES row sized for the largest. The
launch claim pays the 15KB on every machine; the disk pays 19KB packed.

**The lines followed the faces.** The comm table used to name a POOL; now
a candidate names a trigger CELL and each pilot has a VOICE, a row of
twelve pool pointers. The table is one for everybody and the voices are
data: eighteen of them out of the factions plan, VANCE's the old player
set, and the ship's COMPUTER its own.

**What the build's gate did not ask.** `rrface`'s check already decodes
every frame out of TABLES; the new row, `t_regulus_pilots`, asks the
questions it does not: whether the store a VID KEEPS is its own adapter's,
whether any pilot is SILENT on a trigger its side is asked for (a candidate
in an empty pool says nothing, and no gate would notice), whether the pick
meets both of every faction's pilots, and whether every faction parleys.
Each has a red arm; dropping one player pilot's KILL lines from comms.txt
turned it red with the gate still green.

**The pick.** By the row's ship parity, a faction with no gunship row
never met its second pilot. Now a bit of the seed as the interception's
third decision left it picks, so no draw moves and a replay holds it.
It was bit 6 - bit 7 is the parley's odds - until the merge with the
faction ships, whose LADDER picks the HULL by that same bit 6: pilot and
hull would have come in fixed pairs (each faction's first pilot always in
its first hull). So the pilot took bit 5 (`rrfac.PICK_BIT`), and all four
pairs come up. Every recording's pilot byte moved, so `RR_SIMVER` 43 (42
was the ships') and all remade.

**Looked at** (MartyPC, CGA, Hercules and the XT's VGA; screens in
`build/regulus-proto/factions-ingame/`): two stations' hails (MERIDIAN,
THE FEDS), and two interceptions - 2-FOR-1 of THE ORG and OLD MAW of THE
KLANG - each pilot's face in the parley box and in the TGT well, and each
speaking its own START line ("YOU QUALIFY! ACT NOW", "EAT FIRST. THEN
DIE."). The OWN well showed VANCE throughout: the look's run took card 0,
and a card poked mid-run does not show, because VID reads the own pilot at
its INIT - written down in SPEC 21.8 as the one known limit.

## kern_mega, checked again: both brackets, two spine fixes (2026-12-08)

The owner asked for kern_mega to be checked properly: *"Old sessions used to
run it here; but this one is worth putting an agent on. Mega has its own set
of guidelines and things to check for."* REGULUS-OPEN-QUESTIONS Q80 said
Phases 2 to 4a had never run in a protected-mode bracket and STN's screens
never on kern_mega.

**The audit, by reading.** Every place the game holds or derives a segment,
against kern_mega's rules (a claim is an LDT selector; no sums; nothing
through CS that the CPU refuses; a real-mode bracket's words are exchanged
by `os88real.inc`): the slots' and shared segments' words and code selectors
(`op_seg`, `op_cseg`: `SEG_SUB`/`SEG_SUBC`, which find an existing
descriptor before they make one, so a door repeated forever holds no more
LDT entries), the group reader's destinations (each chunk and each member
past a block's start asked of `SEG_SUB`), the composer's home (a
`SEG_SUBC` pair: written through its data half, far-called through its code
half, through the stack), the topic store, `RRSV_SEGAT`'s one window for a
second display page, `rr_rlist` (every word a real-mode bracket swaps, the
composer's two and the store's included), the rate hook (counts, no
segment), `int 16h` (the bracket's documented input), SND's FM chip
(`OSAPI_DRV_CALL_AT`, SOUND.DRV carried low by the `FSXL_` list), R3D's
patched sites and SND's verb table (written through DS, the module's own
data selector, never through CS). Two things did not hold. The spine's
LOADING... on a Hercules's page 1 (`rr_ckon`, `rr_ckmsg`) was `FSI_SEG` +
800h - a sum, a wrong descriptor under a protected-mode bracket. And FLT (13
places) and `rrfuel.inc` (2) READ through CS, which rule 3 forbids in so
many words; they are legal on kern_mega, a module's code selector being a
readable one over its image, so that is a question (Q131), not a fix.

**The run.** `regulusmega` (Bochs, 16MB, its VGA) as it stands, in a
real-mode bracket: green. Then the same session against a test package whose
door asks `FSXF_RATE` without `FSXF_REAL` (`RRMEGA_PM=1`, the row's own
switch): a PROTECTED-mode bracket, `fsx_rmode` 0, VP's two pages two
selectors (`1084`, `125C`) - and green too: flight, F9, SYSTEM by keys, the
jump, the miss and the return door into the HOLD with STN in M4, NEW RUN
through the composer's return door docked at its STATION, a lane, the
arrival's record, `REGULUS.SAV` written after the bracket. No fault in
either. Screenshots of both looked right but one.

**The one: no cockpit after the HOLD.** Shot `09-returned` - after the
return door into the HOLD and `I` back to SYSTEM - was the view and black
under it, in both brackets, and still black six seconds on. The door's
first mode set gives VID CX = the mode's `RRMF_VSET`, and the HOLD has
none, so no cockpit was drawn; the HOLD is `RRMF_CKPT` (its frame keeps a
cockpit), so SYSTEM after it sets no video mode. Nobody had drawn the
cockpit it was keeping. That is on every kernel; kern_mega's row is just
where a return door into the HOLD is flown. The door now gives VID
`RRMF_VSET | RRMF_CKPT`, the same three bytes, and `regulusmega` 9 counts
the lit pixels under the view: 0 before (the evidence, two runs), about
41,000 after.

**Bytes, by section.** The spine alone: `.text` 0 (`rr_ckon` +2, `rr_ckoff`
+1, `rr_ckmsg` -3; `rr_segat` is a label inside `rr_sv_segat`; the CKPT
immediate is the same `and cx, imm8`), bss +1 (`rr_ckp1` a word: page 1's
segment, 0 page 0). `regulus.bin` 12,366 bytes before and after. No module
moved a byte. No `PKG_MEGA` arm: the shipped package is correct in both
brackets.

**Not run.** The Hercules message itself under a protected-mode bracket:
Bochs has no Hercules, and 86Box's mr286 brackets are real-mode, where the
answer is the old sum. Phases 2 to 4a on 86Box at all (CGA, Hercules,
EGA), a 286 with 640KB alone, the 286's reset path (Bochs's CPU is a 386).

## The window gets a picture: the windowed title (2026-12-08)

**The story.** The owner: *"The game needs a better windowed title screen.
Just a piece of art, and a key to enter the game. See the bounce-bonanza
branch for bounce's windowed title, something similar."* Until now the
window `REGULUS.O88` opens was four lines of key help in black on the
desktop's white - the first thing a player saw of a space game. REGULUS-SPEC
15.11 is the contract.

**What Bounce does, read off its branch** (`bounce-bonanza`, read with `git
show`, not merged): its window is two pictures and a Play Game button, the
pictures generated at build time by `tools/bzwinart.py` from the game's own
lettering and ball code, 1bpp in two aspects (SHORT for the CGA's 640 x 200,
TALL for the rest), each put down in one `OSAPI_GFX_BLIT1`, every other
pixel one fill, `WF_OWNBG`, a fixed size through `OSAPI_WM_PREFER`. The
pictures live in a far-called SHELL PART with the code that draws them, so a
play does not carry them. Taken from it: the generated-not-drawn art, the two
aspects, one blit a picture, the fixed size, the art out of play's memory.
Not taken: the button (the brief is a key and a click) and the part shape -
Regulus Run's spine has no far-called shell, and its VGA picture is in
COLOUR, which Bounce's is not.

**The decisions.** One picture fills the content and carries the name and
`PRESS ENTER` itself, so the package draws no text over it. Three pictures:
a four-plane colour one for VGA and EGA (`OSAPI_GFX_BLITP` - its cost is the
bytes, flat in how busy the picture is, where `OSAPI_GFX_BLIT4` would pay a
run per dither dot), and two 1bpp ones (TALL 320 x 192, SHORT 320 x 88). They
are three lazy parts, ONE read into a claim of the window's at its first
paint, given back as the door's first act and read again at the first paint
after a bracket: none of it is in memory during play, and the launch claim is
the 368 KB it was.

**The art, without an image service.** There is none in this environment, so
the picture is drawn by a program from the game's own pieces:
`tools/rrwintitle.py` projects the near level of `apps/regulus/models/*.rrm`
(through `rrmodel.compile_file`) and flat-shades every face with
`rrtables`' material ramps in the Regulus-16 roles' colours - the inks R3D
draws with - beside a lit planet, a sun, a nebula and an LCG's stars; the
name is the cockpit's own panel font (`apps/excitebike/art/font.txt`), each
font pixel a 4 x 4 block, slanted a quarter, yellow to red with a dark red
drop shadow on VGA. Colour is a Bayer 4x4 dither to the desktop's sixteen;
mono is its own art - the luminance dithered at 0.8, every visible ship edge
drawn as a white line over it, `PRESS ENTER` on a black box - because a
rounded grey is black on a 1bpp card.

**The three candidates** (the owner picks; `COMPOSITION` at the top of the
program is the switch, and `make` follows it):

| | the scene, as generated | lz4 bytes (C + T + S) |
|---|---|---|
| **A "the limb"** (wired in) | `stars(seed 0x5245, 170)`; `sun(0.91, 0.30, r 0.011, glow 0.09)`; `planet(0.30, 1.06, r 0.62, light (0.75, -0.55, -0.25), day steel2, night steel1, rim cyan)`; `raider` at (0.17, 0.27) size 0.0026 yaw 70 pitch -15 roll 10 and (0.25, 0.22) 0.0020 75/-12/20; `fighter` (the CORSAIR) at (0.66, 0.36) size 0.0105 yaw 200 pitch -40 roll -35; name (0.5, 0.085) 4 x 4, prompt (0.5, 0.555) | 5,898 + 1,974 + 1,222 = 9,094 |
| B "the station" | nebula blobs violet1 (0.24, 0.30, r 0.20, 0.75), violet2 (0.40, 0.42, 0.14, 0.35), red1 (0.10, 0.46, 0.13, 0.6), steel1 (0.55, 0.20, 0.16, 0.7); `stars(0x4252, 150)`; `sun(0.93, 0.36, 0.012, 0.11)`; `station` (0.27, 0.35) 0.0115 35/-30/-20; `gunship` (0.50, 0.27) 0.0030 140/-35/15; `fighter` (0.75, 0.37) 0.0080 160/-18/22; name and prompt as A | 5,668 + 2,419 + 1,443 = 9,530 |
| C "the giant" | `stars(0x4343, 160)` off the planet; ring (0.80, 0.33, radii 0.36-0.48, tilt 0.28, grey3) behind; `planet(0.80, 0.33, r 0.30, light (-0.85, -0.25, 0.30), day orange, night red1, rim yellow, bands 7.0 x 0.55)`; ring in front; `fighter` (0.17, 0.44) 0.0055 120/-25/-30; name (0.34, 0.14) 3 x 4, prompt (0.34, 0.26) | 7,400 + 2,077 + 1,174 = 10,651 |

Coordinates are in scene units: the picture's width is 1.0 and its height
0.6; a model's size is scene units a lattice unit, its eye 60 lattice units
in front, the light `(0.55, -0.55, -0.62)` toward it in view space (y down,
z into the screen); supersampled 4 x 4. The previews are
`python3 tools/rrwintitle.py --png DIR --all`, which wrote
`/tmp/claude-0/s/316077058126/scratchpad/wintitle/{A,B,C}-{vga,ega,herc,cga}.png`
for this entry (scratch, not committed: the program regenerates them byte
for byte). A was chosen because its ship is the player's own, large enough
to read on the CGA's 88 rows, its name over clean black on every adapter and
its planet giving the mono pictures a bright shape low down; B's station is
a slab at any angle these models allow, and C's crescent turns into a wall
of dither in mono and costs 1.5KB more.

**What went wrong first.** On the glass the window came up at its TEMPLATE
size with the picture spilling out of it on all three cards: `OSAPI_WM_GEOM`
answers CF = 1 for a window not shown yet, and `rr_wsize` had taken that as
"no answer" - but the size is computed before the visibility test and is
right. And a window nothing covers has no clip region armed, so a blit wider
than its content draws past its frame: the blit is now cut to the content
box. The About text looked half-drawn for the same reason (the window was
240 x 53 behind a 320-wide picture), not the menu, as first suspected.

**Measured** (MartyPC, 4.77 MHz; the whole table is SPEC 15.11.5): the
picture's blit is 16.9 ms on the CGA, 37.5 ms on Hercules and 106 ms on the
XT's VGA; the paint after a bracket, with its one read and the expand, 1.23
s, 1.19 s and 1.73 s. On the disk: 9,074 bytes of parts, the 360KB disk 250
-> 259 of 354 clusters. Resident during play: +802 bytes of spine image and
+13 of bss, the code that reads and draws the picture.

**Looked at**: one boot each on the 5150's CGA, the 5150's Hercules and the
XT's VGA - the window opening, the About text, a repaint, Enter into the
game, Esc out of it and the picture read back once. **Not looked at**: an
EGA (the colour picture on 350 lines), kern_mega, a VESA or MCGA desktop, a
window across two displays (the bare face is the designed answer there).

## The launch saves, CONTINUE stays put, pods wait for you (`RR_ABI` 104, built as 103, `RR_SIMVER` 45, 2026-12-08)

Four of the owner's answers from his play test, built together because
they all live in the save's RUN block.

**"Keep the save ... we can take out the 'run started' save"** (Q31).
NEW RUN used to write its slot in the run's first frames, under a held
`LOADING...` view (`RRDF_VHOLD`, `RR_ABI` 50), and the run then docked; the
launch saved again a minute later. Now the first frame does the run's
SET-UP only - the ship record, the dock byte, the pilot's bank and cargo,
exactly what that save did before it wrote - and the launch's save is the
run's first, the one that writes the slot. Two flags in the RUN block carry
it (`RUNF_FRESH`: the set-up owed, `RUNF_SAVE`: the first save owed), so a
return door between the seed page and the set-up loses nothing; the spine's
view hold and SHL's `sh_rnq` are gone. Every path a new run takes docks
first: the generator always gives the home a station. What is not saved is
a run quit from the station before its first launch - Q115 asks whether
that is right.

**"I kept getting shunted to 'Anchor'"** (Q34). The cause was one line of
`nv_reinit`: every SYSTEM flight, CONTINUE included, began at the record's
first local POI - always a station in a generated system - and the owner's
system's first station happened to be an ANCHOR (one of sixteen words a
station's name is made of; nothing else uses it). Every save now keeps
NAV's HERE and P (`run_place`), and CONTINUE resumes there: at that POI,
or in open space at that P; a save in a lane keeps the gate it was
entered from. FLT's setup always put a station dead ahead, so NAV's first
tick now makes the local object HERE's (a gate is a gate, a planet has
none) - a sim rule, `RR_SIMVER` 45, which also gives a new run's first
station its own model from the first tick instead of after the launch.

**"Lets double to 24, or if its only a few bytes, 36"** (Q85, Q104). The
stations' run records are 36 (72 bytes). The save's slot record is 512
bytes with a reserve, so 36 cost the file nothing: REGULUS.SAV is still
nine 512-byte slots, and v7's RUN part (362 bytes) leaves 52 spare.

**"One list of pods, limited total count"** (Q66). Six entries of five
bytes in the saved part: a pod's own `tloot`, `tseed` and `tsrc` (so what
it holds is what it held) and the POI it lies at, IN while it stands. SCR
keeps the list each frame - out when the area is left, dropped when the pod
is taken or lost, a new entry for a new pod, and on the return the entry
PUT BACK through the link (`RRSL_PODB`) as FLT's `EVT_PODBACK`, so a
recording replays it. A pod in open space is not listed (no jump goes back
there; Q114); a lane empties the list.

**What it cost.** SCR +382 bytes (its slot's idle 405 -> 23 - the tightest
module now), FLT +69 (idle 84 -> 15), SHL +25, NAV +30 (after folding the
local-object code it had three copies of into one), the spine -70; the RUN
block +86 bytes; the 360KB disk one cluster (248 -> 249 of 354). No slot
grew.

**Checked.** The host first (`rrship.pods_sync`, `rrnav.nav_resume`,
`first_local`), then the guest against it under unicorn: SCR's list on
3,000 random cases (`t_regulus_podlist`, a new row), NAV's CONTINUE at a
station, a gate, a body, open space and a hostile HERE with its first tick
(`t_regulus_save`), and the 49 recordings re-recorded at `RR_SIMVER` 45 (only
their heads moved - no tick changed). On MartyPC, CGA, Hercules and
the XT's VGA: `regulus-run-save` (a docked NEW RUN has written nothing;
LEAVE's save is the first, 1.78-1.79 s for the whole file; CONTINUE puts
the ship at the gate where it was saved - the screenshot shows VATIS's
`>NOMAR` ring dead ahead, not a station), `regulus-pod` (the pod left at
the home station, gone at the next POI, back on the return with POD in the
TGT well, and F9's recording of that return replayed on the host), and
`regulus-dock` and `regulus-run-new` - all green.

## Four small asks: Enter shows it, the breach says what, X2 retired, the disks ship (2026-12-08)

**Enter on a hold item shows it.** The owner: *"enter on an item in the
hold should show it. You don't need a keyhint for that."* D had opened the
inventory's popup (19.18.14) since it was built; Enter did nothing on the
HOLD and PARTS tabs, which is where a hand reaches first. Now Enter opens
it there, in flight and docked, and closes it as D does. On the station's
SELL grid Enter already sold, and still does. The reference got the rule
first (`rrship.pop_opens`); STN answers it in one 11-byte routine
(`st_popk`) that both the open and the popup's close ask, so there is one
place that says what the popup's key is. `t_regulus_stn` now opens a
third of its 1,440 popups with Enter and closes a third with it; with the
reference changed and STN not, it went red on 2,112 checks, as it should.

**The breach says what it took.** Q65 had stood since the breach was
built: the message line is 20 cells, so it said `HULL BREACH` and the
player had to open the hold to find the `DMG` cell. The owner: *"Flash
breach, then flash what was lost longer?"* The line now says `HULL BREACH`
for 40 ticks, then `4 ORE LOST` - or `EMPTY SECTION LOST`, or `2 SECTIONS
LOST` when one hit took both thresholds - for 220. The split fell out of
who knows what: SCR applies the breach and holds the items' labels (the
pod scan's `rl_ilab`); NAV owns the line and does not. So SCR writes the
words into the link (`RRSL_LOSS`, 20 bytes of SCENE's idle 486) and NAV
says them as a refusal of its own once nothing timed stands - which also
means a newer refusal that takes the line during HULL BREACH delays the
loss rather than losing it. The line's priority order (13.3.5) did not
move: both notes are the mode module's. NAV's NOTE scratch in STATE was
full to its last byte (`NP_MK + 48` is exactly `RRNP_MAX`), which is why
the words went to SCENE and not beside `NP_TXT`. +49 bytes of NAV, +146 of
SCR; neither slot moved. The 40 and 220 are guesses written down as Q120.

**Slot X2 retired.** X2 had been reserved since the first slot table for
`REC`, a black-box recorder module that never needed to exist: the black
box became FLT's ring and SHL's F9. It cost `OP_ZERO`'s least, a
kilobyte of the launch claim, and the owner: *"unused 1kb is 1kb back - so
worth doing."* The earlier note had warned that retiring it "renumbers
slots M2-M4 in every tool", and that turned out to be the cheap way, not
the expensive one: every module names its slot as `RRS_*`, every tool
names slots by `SLOT_NAMES`, and every spine table is sized by
`RR_NSLOT`, so moving M2, M3 and M4 down a number touched four lists of
names and one row map (`rr_srow`). Keeping the numbers would have left a
hole that every slot loop steps over forever. The debug block kept its
later fields where they were (`RRDB_SLOTID` 48 -> 46, three bytes spare),
so a host tool reading an old offset table is wrong only about the slot
ids. One list was positional and nothing checked it: each mode row
names its occupants as one byte a slot, by number, so with X2 gone every
row's NAV, SCR and STN landed one slot late - the host tests all passed,
and the first boot hung entering a run (STN never loaded into M4). The
look caught it; a reverted build confirmed it; `RR_OCC` now fails the
assembly on a row of the wrong length. The claim 367 -> 366KB; the spine
56 bytes smaller (the X2 tap's call, and a byte a mode row). With the two jobs before it, `REGULUS.O88` is 249 of a 360KB
disk's 354 clusters (248 before them: 250,823 -> 250,983 bytes).

**The disks ship.** Q70 asked whether the game should join the shipped
image set or stay an on-demand disk until the merge; the owner: *"We
won't merge until we're done (to integration), so it can be 'shipped'
now."* The Makefile change is four variables and a line of `$(SHIPIMGS)`.
What it pulled in was the instructive part, because each gate that walks
"every shipped image" holds its own list and two of them hold a rule:
`t_retired` refused the build while `regulus` was still `local` in
`apps/RETIRED.txt` ("putting it back on a disk means deleting its line,
not adding a disk"), and `t_livefull` then refused it because a shipped
package must be on the live media, whose premise is completeness. So
REGULUS.O88 rides the live volume in `REGULUS/`, as Byteopoly does. The
Setup catalog, the release zip and the everything floppies were left for
the integration merge (Q121): they are lists a person approves, and the
gate did not ask for them. A cold `make` is about 40 s longer (the whole
Regulus build, serial); a warm one is unchanged.

**After the merge, the owner's answers.** The four asks were merged onto
the save's-place and faction-areas tip (`RR_ABI` 105): the breach became
106 and X2's retirement 107, and the link's loss text moved to 30 behind
the tip's `RRSL_PODB`. The X2 renumbering needed nothing more there - the
tip's new mode rows are `RR_OCC`'s to check, and it passed. Then four
answers: the breach notes are **1 s and 4 s** (*"That is plenty of time to
read it"*), set in the simulation's ticks (36 and 146) in the reference;
the About is the **system's card** with *"Contributed by Elendilon"* - and
that cost the spine 142 bytes rather than returning any, the card being
shared code it had not carried; picture A, colour kept (with the colour
picture written down as the thing to drop if space runs short) and no
holding it across the game; and the game is in the **release zip's
inventory and every Setup disk's catalog**, but not on the everything
floppies (*"this is going to be 350ishk on its own"*), the manual left for
nearer the release.

## WASD, and the keymap looked at whole (2026-12-08)

The owner: *"Lets start updating controls; they were added 'as we went
along' instead of being thought out all at once ... WASD - W increase
throttle, S decrease throttle. A 0 throttle. D max throttle for a start.
Then look over all the keymappings, and list them."* Then, mid-way: *"X is
likely for scan."*

**What the code says about keys.** Two paths, and the difference decides
everything: HELD keys are the kernel's 128-bit make/break map
(`OSAPI_KEY_MAP`), copied once a frame - any number at once, key-up seen,
and they are the simulation's input word, so they are in every recording;
TYPED keys are the BIOS ring (int 16h), one code at a time with typematic
repeats and the BIOS's folding of Ctrl, Shift and Num Lock, drained into
the spine's queue for whichever module owns the mode's screen. "Hold W"
was always possible; Ctrl+letter on the typed path never was.

**The sixteen bits were full.** W and S simply took A's and Z's bits. A
(zero) and D (full) had no bit to go to, and adding one would have moved
the input word, the sim, every recording and FLT, which has 15 bytes free.
So the settings became the SPINE's: `rr_input` sees A or D on the same map,
keeps a target, and presses W's or S's bit for the player, a frame at a
time, at the ship's own acceleration, until the speed is there - read from
last frame's instrument block. The sim never learns that a key called A
exists; a recording replays it as the held bits it was; `RR_SIMVER` and
`RR_ABI` stand still. One detail came out of `thrust_rule`'s latch: from
reverse, the up bit stops the ship AT 0 and the stop holds while the bit is
down, so D lets go for one frame at 0 and then climbs on.

**The bug the one boot found.** The first boot climbed when A was pressed
from speed: `dec ax` on a byte whose high half was the key owner's offset
never reached zero, so "to 0" ran as "to the top". `dec al`. Found in one
breakpoint at the setting's branch, with AX on the screen - which is the
case for the boot even when every host check is green.

**X.** S's three meanings (SYSTEM's scan, the viewfinder's close, a
Skirmish's scan) moved to X, with the feet that print it (`X:FULL SCAN`,
`X:CLOSE`); X's old job, the second alt-mount key, went - Ctrl, left of A
on the 83-key keyboard, is under the same hand.

**Measured.** The spine +110 bytes of image (the setting block, less
`rr_keys`' X row) and +2 of bss; FLT, NAV, SCR, SHL, STN 0. One boot on the
XT's VGA (MartyPC): W held 20 ticks 1550 -> 2654; D tapped, climbed to 3100
and stayed; S held 15 ticks down to 2044; A tapped, fell to 0 and stayed
(no reverse); S from 0 into reverse -800; D from reverse through 0 and on
up; D then W, the setting ended and the speed held at 2112; X in SYSTEM put
HIGHDOCK's scan up with `X:FULL SCAN  ESC:CLOSE` on its foot; a typed S no
longer scans; a Skirmish's X opened and closed the enemy's scan.

**The rest is a proposal**, `docs/plans/completed/REGULUS-KEYMAP.md`: every key the
code reads, by screen, with where it is handled and whether the player is
told; a key-by-mode cross-table; a whole map grouped by hand and function
(F1 help, the options F2-F5, 1/2/3 for the utilities and the routing, one
answer rule); and the migration - held keys are one table already, typed
keys are compares in four modules, and an include of equates would make
each one line at 0 bytes. Its hard choices are Q160-Q169.

## After the next merges: four red rows, two game bugs, three stale tests (2026-12-08)

A regression pass at e946a6ee2 left `regulus-lane`, `regulus-newrun`,
`regulus-forms` and `regulusnavkeys` red. Each was taken apart on its own.

- **`regulus-newrun` found a real bug the old test could not see.** With
  the run-start save gone (18.22.1) the row read slot 1 while it still held
  the previous leg's record. Rewritten to read the live RUN block while
  docked and then LEAVE's first save, it showed the MASTIFF and its perks
  recorded but the flight's hull 240 and tank 40, not 280 and 70: FLT and
  NAV set the flight up before SHL's first frame made the record, and the
  dock wrote the bare class back over the perks. That was true before the
  save moved too; the old row read the record in the one moment it was
  right. `sh_nset` now gives NAV the record's tank (in the block and in the
  segment's start state) and raises `RRSL_REFIT`, `st_dock` keeps a record
  that is ahead, and LEAVE applies it as it applies a station's fit.
- **`regulus-forms` was three things deep.** SYS 10A0h's star is a PULSAR,
  and since 21.10 a pulsar jams every scan, so the seed moved to 10C2h (a
  BLACK HOLE) with an unjammed system asserted. The new walk then crossed
  HERE on the map, which the old count skipped and `nv_kmap` does not. And
  the FAST BACKDROPS check, added with the 8088 default but never reached
  until now, found the second bug: the JUMP's and the LANE's packets are
  NAV's, written whole, and carried the interlace but not `RRSF_FACET`, so
  a jump's destination disc drew FULL on an 8088. One helper, `nv_pkflg`,
  writes both heads (NAV -2 bytes).
- **`regulus-lane` was the tank doing its job.** WREN's tank holds three
  lanes, and since GENVER 7's fuel odds 2A17's BELON stocks none, so the
  third arrival STRANDED the run and the game went to RESULT. The row is
  about lanes: the lane that empties the tank now goes where fuel is sold.
- **`regulusnavkeys` was the colour pages.** SETUP's whose-line became a
  colour with 15.8.5, and its two trailing blanks, now in a colour of their
  own, were redrawn whenever YOURS became THE ENEMY's - 47 cells for 45. The
  strings are nine characters and the blanks are attribute 0.

Bytes: SHL +28 image, STN +17, NAV -2. The scan key moved from S to X in
the keymap merge while this was going on; the rows were run again on that
tree.

## The keymap answered: one table, F keys everywhere, a pause (`RR_ABI` 111, 2026-12-08)

The owner read the keymap proposal the same day and answered its ten
questions in a line each - *"Ok"*, *"P can also pause, it seems free"*,
*"Z might work for this, leaving 1-2 as the utility"*, *"have a second press
of esc also be 'y'"*, *"Same thing everywhere is good"*, *"Consistent, and
compatible is good"*, *"no real reason for 'S' here"*, *"you don't need to
save 'they were in this menu at this spot'"*, *"if its not expensive to
check"*, *"Enter only is fine, as long as you can get to the info
screen"*. REGULUS-SPEC 19.12.2 is the map as built; this is how.

**One table of typed keys, and it is SCANCODES.** The proposal's include of
equates (`rrkeys.inc`) was going to hold letters. Q169 - a scan lost while
Ctrl, the alt mount, is held - turned it into scancodes: Ctrl+X arrives as
AL 18h but AH is still X's 2Dh, so comparing AH answers Q169 for every
typed key at once, instead of a second table of control codes. It also
came out smaller: a scancode compare is a byte longer than a letter's, but
the `and al, 0DFh` before a run of letters goes, and STN's
`push ax / and / cmp / pop ax` round each letter collapses to one `cmp
ah`. SCR ended the wave 7 bytes lighter for it. The tutorial's
`{NAME}` and the rows' presses read the same file (`rrtext.typed()`,
`rrprobe.keyname()`), so a rebinding is one line.

**F keys in every mode of a run, in one place.** The screens (the maps, the
viewfinder, the hold, a station) belong to SCR or STN, and SHL - which owns
the options, the recording and the run's save - had no stage in them. The
queue already gave every mode slot its own place in it (6.2), so SHL only
needed to RUN there: the screens' rows gained one stage, `M1.TICK`, and
SHL's TICK verb (the demo's input until now) became, in any mode but
DEMO, a ten-instruction loop over the queue that takes F2-F6, F9 and F10.
SHL's own idea of the mode is not touched, so coming back to the flight
re-enters nothing. **F10 became a save IN PLACE** - from the map, the
hold, a station - where before the map and the dock screen went back to
SYSTEM to save; at a station the record is ahead of the flight (19.18.6),
so `sh_ship` keeps it while the run is docked and the save is a docked one
that CONTINUE reopens. F1 is the one F key the screen's owner takes,
because it opens a screen: STN reads it as H; SCR leaves to SYSTEM with the
help owed and opens the pages from there.

**PAUSE is the host-stepping flag's twin.** The frame loop already had a
way to run frames with no tick - `RRDF_HOST`, the debugger's single step.
`RRDF_PAUSE` is tested in the same instruction, so a paused game draws its
frames, takes its rate periods and spends them on nothing: no tick, no
recording, no clock, and no catch-up burst when it resumes, because the
periods went with the frames that took them. The sound needed one more
test: after SND's HUSH the service point drops the periods owed, so no
song steps on. SCR reads no key while paused, so the key that resumes
(any key) never scans or opens a map on the way. LEAVE? reuses it: a run's
Esc pauses the flight under `LEAVE? Y/N`, so an Enter meaning "yes" cannot
also take a docking offer in the tick after.

**The popup and the sale (Q164).** With D gone, the SELL grid needed a way
to the item's info. It already had the behaviour by accident: D opened the
popup, and with the popup up Enter closed it and FELL THROUGH to the sale.
So Enter now opens the popup on SELL's grid too, and the popup's Enter
sells - the grid answers as the hold's does, and selling takes a look
first. A cell with nothing to show sells at once. `t_regulus_stn` drives
both through unicorn: 1,440 popups opened by Enter, every close putting the
card back byte for byte, every sale `rrship.sell`'s.

**Measured.** Bytes in REGULUS-SPEC 19.12.2: the spine +38, SHL +139 (M1
idle 362 -> 222), SCR -7, STN +11, FLT and NAV 0; the tutorial's two new
lines (1/2, PAUSE) tipped the topic store over a KB, so the launch claim
reads 390 KB. One boot on each adapter (MartyPC; `os8088_xt_vga`,
`os8088_5150_cga_gla`, `os8088_5150_herc_gla`) pressed the keys on the
glass: keypad 8 with Num Lock on left the title's slot alone; F10 at the
home station wrote the slot LIVE and DOCKED with the screen still up; F1
at the station and in the hold opened the tutorial, and on the map went
back to the flight and opened it there; P held the tick counter still over
20 frames with `PAUSED` on the message line and K resumed it, 19 ticks in
the next 6 frames (no burst); F8 paused and resumed; Z said POWER TO
SHIELDS; Ctrl+X opened the local scan; keypad 6 with Num Lock on moved the
hold's cursor; F10 in the hold said RUN SAVED and stayed in the hold; Esc
asked `LEAVE? Y/N` paused, N flew on, Esc Esc saved and reached the title
with the slot LIVE. Not shown on the glass: what a utility key does (the
starter ship has none fitted), and the NOTE of a save made at a station -
the slot is written, but the note line was empty when read (Q170).

**The row that caught one.** `regulus-run-save` saves from the map and
then expects `RUN SAVED` held on the message line back in the flight. The
first run of it found the line empty: the way back from the map sets the
video mode afresh, which SHL sees as a new geometry and re-enters the
flight - and the re-entry cleared the note. A held note (`RRSL_NHOLD`) now
outlives the re-entry (12 bytes), and the row is green.

**A save has to answer where you are.** The coordinator, after the first
report: a save with no acknowledgement on the screen you are looking at
reads as a key that did nothing. The note was being written - the hold's
and the station's message line is STN's foot strip, so nothing showed it.
Each screen's owner now watches the link's held-note flag RISE while it is
up and says the note in its own place: STN on the foot strip (until a key
redraws the key line), SCR on the system map's foot. The flag is the
flight's too, so the owners only read it and remember last frame's value;
entering a screen clears it, so a note held from the flight is not taken
for a save made there. The map's first try left the bottom row of its old
foot under the new words: the list had changed the line's row count since
the foot was drawn, so `nv_msaid` sets the foot's own 8 back first. Seen
on all three adapters: `RUN SAVED` on the station's and the hold's foot
strip and on the map's foot.

**The merge.** The four-row fix landed under this work: NEW RUN's set-up
gives NAV the record's tank and raises `RRSL_REFIT`, the dock keeps a
record that is ahead, LEAVE applies it. The keymap's rule - `sh_ship`
writes FLT's stats into the record only while the run is not docked -
agrees with it and closes the gap the fixer noted: NEW RUN's set-up sets
the DOCK byte in its first frame, so an F10 in the docked start's flying
frames keeps the perks' record too.

## "Did something break salvage?" - an empty field, a reach and a hail (`RR_SIMVER` 46, 2026-12-08)

The owner, playing a recent disk: *"R says nothing to salvage, even though
I'm in front of a debris field - and no note for a key to press."* His
picture: stopped, `DEBRIS RNG 0.08KM` in the target well, the pieces all
round the crosshair, `NOTHING TO SALVAGE` on the line.

**Played first, not read.** A scratch script drove the 5150-class XT's VGA
in MartyPC the way a player does: a new run, undock, an interceptor spawned
ahead (NAV's own way in; its shield poked to one hit so the kill is quick),
Space held until it died, then W to fly at the field and A to stop, the
line read and R pressed. Four kills told the story:

- a fighter's field WITH salvage, stopped at `trange` 92 (46 m), inside
  `trad << 4` = 128: R took a load. The code worked; nothing had
  regressed.
- a field with salvage stopped at `trange` 285 (142 m), and an empty one at 160
  (80 m, the owner's 0.08 KM):
  `NOTHING TO SALVAGE`. The rule's "inside" was `TF_IN`, 64 m for a
  fighter - but the field is DRAWN out to 95 m once its pieces drift
  (12.10.7), so the player sat among the pieces, outside the rule.
- a field that rolled NO salvage (a fighter's roll fails 3 times in 8):
  identical on the glass, identical in the well, `NOTHING TO SALVAGE` at
  any range.
- and in every run the dead pilot's hail, `KRAG C:ANSWER`, stood on the
  line for up to 15 s after the kill - and the offer came only after a
  hail, so even a field that could be taken offered nothing.

So it was the RULE, three ways, and the row `regulus-salvage` could not see
any of them: it put a gunship's field (the widest) with salvage 50 m off -
the one case that always works.

**The owner's rule decided the fix:** *"If it visually shows it, there
should be an action you can take on it."* Of the two ways offered - no field
for an empty roll, or a load in every field - the first was taken: it is
the owner's own words, it leaves the economy where Q87 put it, and it cost
FLT five bytes in a slot with fifteen left (the tick drops a thing that is
no pod, with no salvage and no animation, once its explosion is over; the
`trad << 4` that follows became one shift instead of four to pay for it).
The explosion still plays - it is the field thing's first 48 ticks - and a
kill's pod is a thing of its own. Then the reach became the drawn radius
(`trad << 4 + tage >> 2`, which fits a byte), R learned to say why
(`TOO FAR TO SALVAGE`, `TOO FAST TO SALVAGE`, `ENEMY NEAR`), and the offer
moved ahead of a hail.

**Confirmed by playing it again**: the empty field gone at `tage` 48 (the
burst, then an empty sky - `x-k0-1-after.png`), `TOO FAR TO SALVAGE` at 165
m, `R:SALVAGE DEBRIS` over the dead pilot's hail at 94 m, a load taken and
the one-load field gone after its animation, `TOO FAST TO SALVAGE` thrusting
through, `ENEMY NEAR` with a second interceptor in. `regulus-salvage` grew
a step 0 that is the owner's situation, and run against the old tree it
failed five ways.

Bytes: FLT +5, NAV +83, SCR +95. Every recording regenerated
(`RR_SIMVER` 46). Questions Q180-Q183.

## Four red rows after the keymap: three stale tests and an interception (2026-12-08)

A pass on the tip after the keymap and the salvage fix had four red rows.
None of them was a game bug. Each failure was checked against the game
before any test was changed.

- **`regulus-salvage`, `regulus-hold`: one Enter sold nothing.** Since
  19.12.2, Enter on SELL's grid opens the item's popup and a second Enter
  sells it. STN does that (`st_kstn` .c1, `st_key`'s popup branch), and so
  does `rrship.pop_opens`. Both rows still sold with one Enter. That left
  the popup up, the next keys only closed it, and the station menu was
  never reached again: credits 500 -> 500, `SYSTEM after LEAVE` never
  came, and OUTFIT's rows read as `FF` bytes. Both rows now press Enter,
  check that the popup is up (`st_popu`) and that nothing has been sold
  yet, then press Enter again. The hold's row asks `rrship.inv_popup`
  whether the cell has anything to show, because a stack with nothing to
  show sells on the first Enter. `regulushold.Lst` could not resolve
  `st_popu` until it also read `rrtalk.inc`, because `ST_TLN` sizes
  `st_tlin` and every bss name after it.
- **`regulus-dock`: Esc in flight now asks first.** Esc in a run's flight
  pauses and shows `LEAVE? Y/N`. The row pressed Esc and waited for the
  title. It now checks for the paused question and answers Y.
- **`regulus-forms`: an INTERCEPTION, not a key race.** The row now prints
  NAV's state when it fails. I ran the VGA leg until it failed: 1 run in 5.
  The failed run had NAV in AREA in open space (`here` FFh), `jt` 128/219,
  the note `INTERCEPTED` and a combat mode. Every decision point on the
  jump from DEPOT to ROGAR draws from `FS_seed` against 10C2h's zone
  dangers (48, 12). The seed has stepped once for every tick before the J,
  so the result depends on when the host's keys land. That is why the
  failure moved between adapters. The engage itself is clean: NAV's `keys`
  show the map's one synthetic J rise (`2000h` ORed in, Enter masked), then
  nothing. A key still held does not rise a second time, so it cannot
  abort the jump. The row now uses `calm()` to set every danger to 0
  before the jump, as the gate rows do. Interceptions belong to
  `regulusnavkeys`' row.

Bytes: none. No module, version or recording moved.

## "They never get nothing": every kill a load, and a dead pilot stops hailing (`RR_SIMVER` 47, 2026-12-08)

The owner answered the four questions the salvage fix left. Q181, the
choice made last round (an empty roll leaves no field at all): *"Empty
kills: let's always give at least one (that way they never get nothing
for the effort)."* Q182: *"Yes killing them clears a hail lol. They are
not there to hail."* Q180 (the reach) stays as built, and Q183 (a standing
`SLOW DOWN TO SALVAGE` hint) is a no.

**Every kill a load, without a new byte of state.** The field's `TF_LOADS`
counts the loads TAKEN, and the take, the scan's LOADS and SCRAP and FLT's
last-load test all read that count. So a "one-load" field is simply born
with all but one of its loads already counted: `TF_LOADS = salv_loads - 1`.
Nothing that reads the field had to learn anything. The kill's salvage draw
is still the first of its two draws, so the generator's stream did not
move; it now decides the WHOLE field against ONE load.

FLT had ten bytes free. The preset needs `salv_loads`, which `fl_slink`
already worked out inline for its last-load test, so that became a
subroutine (`fl_sloads`, returning the count already shifted into
`TF_LOADS`' place) and `fl_slink` got 17 bytes shorter. The draw's answer
rides to the end of `fl_field` in DH as a mask (`cmc; sbb dh, dh`), and one
`and` applies it once `trad` and `tseed` are in. FLT +9; one byte idle in
W1, and no slot grew.

**The money.** With every kill paying at least one load, the old chances
would have paid 40% more scrap for a fighter. The chances were re-set so a
kill pays what it did when a miss paid nothing: a gunship and a raider
exactly (203 and 149 of 256). A fighter cannot get back to its old mean
because one load alone is more than it used to average, so its chance went
to 32 (1 in 8 a whole field), +14% scrap (`rrship.py earn`: 32.6 CR a kill
with the pod, from 30.7).

**The hail.** SCR already sees every tick's events in the packet
(`RRSX_FEV`, ORed between frames, as SHL's kill count reads it). In a
SYSTEM frame with `EV_E_DEAD` in it, a pirate's hail (raised or pending) is
dropped, and a console form showing it is shut. A station's hail is left
alone. A kill cannot land while a parley talk is open: that mode and the
viewfinder stop the tick, and C's mode change happens before the next one.

**Tested**: every recording regenerated, and a new red arm (`ONE_RULE`
off) parts recordings from the reference. `regulus-salvage` gained a real
kill: a fighter flown by KRAG, hailing, shot down; the hail gone, the
field's flags exactly what `field_born` gives for the seed the guest's own
draws left (the LCG stepped back one draw), and R taking its loads until
the field is consumed. `reguluscockpit` and `reguluspod` stopped poking
`TF_SALV` into their kills' fields.

## Two red rows after the padded rows: both models stale (2026-12-08)

A regression pass at 94cbb85ab ran 39 rows; `regulus-title` and
`regulus-newrun` failed, each by a CONSTANT count on every state - one
static element. Both came from the padded rows (15.8.6, d13dbafbc), and in
both the game draws what the SPEC says; the models had not followed.

- **`regulus-title`, Hercules: 208 pixels on row 320.** The foot bar is
  padded there, 320..328. The game paints the bar's band (`SHK_BAR`) over
  all nine scanlines, the screen's width, as the SPEC's table says ("the
  bar the screen's width, padded"); `rrtitle.render_page` painted the band
  only from the glyphs' first scanline and the pad's paper only under the
  cells - 720 - 64 x 8 = 208 pixels short. CGA never showed it: its band
  is black there. The band now covers the row's whole height.
- **`regulus-newrun`, CGA ~1,000 pixels from (0, 191); Hercules ~1,150
  from row 320.** NEW RUN's foot has its own fields since d13dbafbc
  (`L_NFY`, `L_NFS`: 192..199 unpadded on CGA, padded on Hercules), but
  `rrnewrun.render_px` still drew the TITLE's foot (`fy`, which moved to
  191 on CGA) unpadded. It draws `nfy`/`nfd` now, the pad included.

**Tested**: the two rows, 2 of 2 passed; the failing pictures (guest over
model, cropped and zoomed) were taken off the old models before the fix.
No game byte moved.

## Pods spread, pods forgotten, and F10 said where you are (`RR_SIMVER` 48, 2026-12-08)

Three small answers from the owner, and four questions closed with no
change.

**"6 is fine. Do slightly spread them out or they will look weird."**
(Q112, Q113.) The list stays six. Two pods put back in one area used to
land at the same point, 60 m behind the ship, so the pick-up took one and
the latch - one answer a pod a visit - kept the second until the ship had
left both and come back. The rule is now by the THING's index, which costs
no draw and cannot coincide: a pod put back into thing 1 lies 192 hu (96 m)
to the ship's right of thing 0's place. That puts the two 32 m pick-up
spheres 32 m apart, so flying out of the first re-arms the latch before the
second. The reference (`rrsim.pod_back`) moved first, then FLT - which had
ONE byte free in its slot. The fifteen bytes came from FLT itself: four of
its links ended in the same twelve bytes (room for one record, then the
record), and one shared tail (`fl_ev1`) took 21 off, so FLT came out 6
bytes SMALLER than before with the spread in it. `RR_SIMVER` 48, every
recording regenerated; none of the shipped ones puts two pods back, so the
rule's own check is the emulator row's new step.

**"If you can't see the pod it doesn't need records?"** (Q111.) An eject's
stacks are loot records, and they were kept LIVE for "dead drops" nobody
had designed yet - through a seventh pod pushing the oldest off the list,
a lane emptying it, a pod lost in open space. Sixteen records and fifteen
groups go quickly that way, and `NO LOOT RECORD FREE` would have come from
pods that no longer existed anywhere. The fix is in the sweep SCR already
ran each frame (`here_sweep`, `nv_psweep`): a record whose pod neither
stands nor is LISTED is freed. Doing it there rather than where an entry is
dropped matters: the list can drop an entry whose pod is still standing
(the seventh pod, in the same area), and the sweep looks at both. The
SPEC's table walks every way a pod stops existing and which of them freed
records before (a pick-up; a new run) and now (all of them).

**"If the text bar is visible then it should show if it is not too
expensive in code size."** (Q170.) The galaxy map has a foot line; the dock
screen and the viewfinder have the message slot under the view, where their
hint sits. All three now say a save's note there, as the system map did -
the note copied once into a buffer every screen's writer can read. 58
bytes of SCR for the three. Looking at it on the CGA turned up one more
thing: F10 on the galaxy and then M to the system map used to show the note
on the system map's foot (the galaxy had never taken it), and with the
galaxy taking it the system map's whole redraw would have lost it; a map
drawn whole now says a still-held note again (5 bytes).

**Kept as built** (the owner): Q114 (a pod in open space is not listed),
Q115 (a new run quit before its first launch is not saved), Q116 (a lane
save resumes at the gate it was entered by), and the MCGA study's 512KB
Model 25 - "no", it need not run the game.

**Tested**: the host gates (`make` and its fast tier, `checkdocs`,
`t_regulus_podlist` - now also SCR's assembled `nv_psweep` against the
reference on 3,000 random cases, the ways out walked, a red arm - `_sim`,
`_save`, `_drop`, `_budget`); `regulus-pod` with a new step 1c (two pods
put back apart, both taken on one visit); and one boot to look at F10 on
the three screens. All passed: `regulus-pod` on the CGA, the Hercules and
the VGA in one pass (79 s), its 1c finding the two pods 192 hu apart and
taking both on one visit; the look, on the 5150's CGA only, showed `RUN
SAVED` in magenta on the galaxy's foot, on the system map's after M, and
centred in the message slot of the viewfinder (a planet's scan) and of a
gate's dock screen. Not done: a red arm for the spread on the emulator (the
row's distance check and the ship-not-inside check would each fail with
the pods together, by reading the code, not by a run), and the look on
Hercules and VGA (the paths are the ones the hints and the galaxy's lines
already use there).

## Three host gates after joining the shipped set (2026-12-08)

With the four `regulus*.img` in `$(SHIPIMGS)` (Q70), `make test-full` ran
84 rows and failed three, all host gates and all Regulus's. **hostwait**:
`tests/regulusroute.py`'s `frames()` steps the guest one completed frame at
a time to photograph each; it waits for nothing, so it is marked `# host:`
as `tests/regulusgen.py`'s lane capture already was. **megagrid**: its
three `round` sites in `regulus.asm` are LENGTHS, never segments -
`rr_wtget`'s claim size for `OSAPI_MEM_P` (MEMP_CLAIM, then MEMP_REGROW)
with ES the claim's own DX, and `rr_gread`'s member length as `SEG_SUB`'s
CX with ES the selector `OSAPI_SEG` answers. The audit's word stands: the
DMA-page roundings (`rr_gpage`, `rr_gread`'s chunk) run only while
`rr_dpm` is 0, and hand SEG_SUB an offset or the read a byte count. No
bug, so no game byte moved; the file is in `tests/megagrid.txt` in the
artful entry's section (a byte count rounded for a claim). **guidelock**:
REGULUS.O88 had no guide line and no page. It has a one-line entry and a
deliberately short page (`tools/guide/manuals/REGULUS_O88.md`: what it is,
how it starts, the front screen's keys, the run's F1 W S arrows Space F8 P
F10 Esc, its three files), stamped against `apps/regulus`; the full manual
is owed before release (REGULUS-OPEN-QUESTIONS Q184). The stamp covers the
whole source, so a changed string anywhere in the game flags the page in
`test-full` until it is read and stamped again.

## The documents re-synced with the tree (2026-12-08)

Two days of agents and a second session had each appended to the same
documents, and they had stopped agreeing with each other and with the
code. A documentation-only pass brought them back to `7bd0f1d6f`, with the
code and `rrabi.inc`'s `RR_ABI` history as the authority. What it found:
the salvage wave's questions had been renumbered Q102-Q107 in the open
questions but were still cited as Q92-Q95 in SPEC 12.10.10 and here;
`RR_ABI` numbers quoted for the save's place (104, now 106), the breach's
loss (106, now 107) and X2's retirement (107, now 108) were the first
merge's, before a later merge renumbered them; and SPEC 21.15 and 22 mark
as BUILT a contract whose code is not in this tree yet. REGULUS-OPEN-
QUESTIONS gained an *Open now* list at its top (84 open of 146 entries, 57
answered, four deferred or parked), one form for an answer, sections in
order and a counts table; REGULUS-PLAN's *Where we are* was rewritten
from a build (264 of 354 clusters, a 393KB claim and spine of the 454KB
ceiling); the keymap document says which of its sections are the map as
built and which are the audit it came from. No byte of the game moved.

## F7 that took a window, and a name a row off the frame (2026-12-08)

**The red row nobody broke.** A scoped soak of the 39 Regulus rows on
d0a36fac7 had `regulusckart` red on the VGA: F7 off, and eighty ticks
later the FPS digits still stood on page 0. The tip after it was green four
times running, which said FLAKE rather than FIX. The old tree, run twelve
more times with the strip dumped, failed twice, and polling every ten ticks
showed why: the digits went 30 to 40 ticks after the press, and in a
failing run 120 and more. R3D drew a new packet every frame, so it was not
the flip. It was VID's HUD: its idle pass compares the SCENE block and the
frame-rate value, and F7's flag (`RRDF_FPS`, in the spine's debug block)
was in neither, so the readout's instrument was looked at only when the
73-tick frame-rate window next produced a NEW value - two windows when the
rate held. A player saw a stale FPS box on the cockpit for up to eight
seconds. A game bug, and a timing one: whether the row met it depended on
where the press fell in the window. `vid_hud` now keeps the flag as its
last pass saw it and a change sends the round robin round: 2 to 8 ticks on
all three cards (+20 bytes in VID, VIDC and VP). The row now presses F7 25
ticks into a window, after the window's own round, and wants 20: the old
game fails it on every run, the new one passes at 2 to 8.

**The other two red rows** (`regulus-newrun` on CGA, `regulus-title` on
Hercules) had already been put right by the models (the entry above): the
game draws what 15.8.6 says - NEW RUN's foot unpadded at 192 on CGA, where
its 24 rows leave no room, padded everywhere else - and both rows go red
again with the old models put back.

**The talk's name.** Option A gave the station's title a blank row under
the view's frame; the talk's name still sat on row 0, against it ("'Dockmaster
Orrin' is still directly against the top line"). The name is now put at
view y 1 (Hercules 2) - `st_pwide`, already the form byte - and the blank
row 1 under it is painted at the opening as two paper strips round the
name, so no pixel is written twice and nothing else moves: the text still
starts at row 2, so no talk's pagination changed and `rrtalk --check` is
as it was. STN +67 bytes; its slot, derived, went from 48 to 49 KB.
Pictures before and after on CGA, VGA and Hercules (a backstory talk, a
station's hail) were taken from `regulus-arrival` and `regulus-talk`.
**Tested**: `regulusckart`, `regulus-newrun`, `regulus-title`,
`regulus-talk`, `regulus-feast`, `regulus-arrival` green; the three talk
rows now read the y of the name's put and fail with the old STN.

## Catching the diary up (written 2026-12-09, from the commits)

The entries below were written after the fact, on 2026-12-09, from the
commit messages and REGULUS-SPEC, because the diary had stopped at
2026-12-08 17:53 while the work went on (the audit
`docs/reports/REGULUS-BUILT-AUDIT-2026-12-09.md`, section 7, noticed).
Every number in them is a commit's or the SPEC's; none was measured again
for this catch-up.

## Faction areas, the galaxy scan, and what a visited system is (`GALVER` 3, `GENVER` 6, 2026-12-08)

*Missed at the time; dated by its commits, `2234aa321` at 10:50 to
`4f5d425bd` at 16:01.*

**The sectors went.** The owner: *"a system is primarily one faction, but
may have other factions in it."* Six sectors, a faction each, became a
roll per galaxy node from its own stream: a PRIMARY (1 in 6 each), none,
one or two SECONDARIES (1/8, 1/2, 3/8), a tier round its column (home and
its neighbours never roll up, Regulus' approach never down) and a
jump-fuel roll - `rrgal.node_roll` and NAV's `g_fin` byte for byte
(`t_regulus_galmod`). A side effect closed an open item: at `GALVER` 2,
71 of 586 galaxy seeds left a sector with no node, so a faction could hold
no system at all; with no sectors there is nothing to leave empty.

**Areas** (REGULUS-SPEC 21.5): a system's encounter tables are its
factions' - the belt the first secondary's, the gate lane THE FEDS' where
they are present, a station's patrol its station's, the rest the
primary's - and a secondary's table carries a fourth row of the primary's
fighters, so where areas meet either faction interdicts. POI byte 10 became
the faction of the POI's area, which is what lets the short scan say
`HELD BY` in words (`98a4da099`, after the owner found the list's faction
letters *"too busy to read"*).

**Features got effects** (21.10): until then no system form did anything
but draw. A NEBULA raises every danger x1.5, a ROCK FIELD halves its belt's,
a PULSAR jams scans (`nv_jammed`, one test, `SCANS JAMMED: PULSAR`). The
other six forms are still pictures and text; the SPEC lists them as
proposed.

**The galaxy scan** (21.11): reach 1 lane, the LANTERN 2, a MASTHEAD +1;
five lines - danger, primary and secondaries, the odds of stations, fuel
and salvage, the services and the hazards as percentages worked out from
the generator's odds, never read off the system. Then the owner's three
decisions on it (21.14, `87c2840b2`): a VISITED node shows facts rather
than forecasts, stamped by NAV into `RRRN_FACTS` (48 bytes of the saved
run) at every arrival and launch, because regenerating would have cost
71-205 ms a selection step in a module SCR cannot call; NAV +387 bytes,
SCR +186. The map's layout was the owner's pick of three prototypes
(*"Inverse head ... Plus columns"*): a table of fixed cells, and a 63-cell
cache a line so a selection step repaints only changed bytes; SCR +414
image, +333 bss.

## INTEL and SITES, and the slot record grows (`RR_ABI` 112-115, 2026-12-08 evening)

Two contracts were written first (`ccdeb04f4` SITES, section 22;
`91a98dda5` INTEL, 21.15), built by two agents in parallel, and joined by a
third.

- **The room first** (`f5b7c8236`, `RR_ABI` 113): the slot record grew to
  1,024 bytes so that the RUN block's saved part (586 bytes) could carry
  the sites (80), the intel (32) and the market keys (64); `REGULUS.SAV` is
  nine 1,024-byte records.
- **INTEL** (`412861912`): what the run has LEARNED of systems it has not
  seen. Talk ops `learn` / `canlearn` (stats, prices, a site; by route,
  nearness, faction, the goal or here), every faction's re-hail gaining
  `ANY NEWS?` and `BUY CHART`, a heard node's `X` and its `HEARD` way line
  on the galaxy map, and an INTEL page (`I`). The shared source
  `rrintel.inc` is the relation, the draw and the grant.
- **SITES** (`6e70f9e7f`, `GENVER` 8, `RR_ABI` 112): encounter locations and
  high-value points of interest, generated from the node alone
  (`tools/rrsite.py` the reference, NAV's `rrsite.inc` equal byte for
  byte), placed at anchors, found when flown to, and drawn as a diamond on
  the system map with their own short scan; a FIGHT site spawns through
  the ladder and a talking site opens its talk (six placeholder talks).
  The generator stops at 14 POIs so that two sites always fit.
- **The join** (`95d572046`, `RR_ABI` 115): NAV writes a 64-byte unsaved
  digest of every node's site kinds, so that a talk and the map can name
  any node's sites without the generator - `learn site`, `cansite`, the
  INTEL page's sites line, a BEACON's grant and `BUY CHART`'s site. Its row
  (`regulus-intel-sites`) found two real defects (`NAME :WORD`, a stale
  digest past the galaxy). It also left the shell's load group 70 bytes
  past one read at its door: two reads.

## The playbot (2026-12-08 17:50)

`tools/rrplay.py` (`9f7addcdc`, docs/REGULUS-PLAYBOT.md) plays whole runs,
NEW RUN to Regulus, death or stranding, over the reference models: rrsim's
tick (or a table fitted from it) for the fights, rrtalk's own rules for
the talks, and a pluggable policy in the seat (`beeline`, `careful`). No
game byte changed. The first baseline (`ffb1eb926`: 640 runs over 40 seeds
and every class, 333 s) is in its document, and the tool says itself what
it leaves out: it flies to no sites and buys no charts, so its stranding
and credit numbers ignore the ways the game now has to find fuel and goods.

## Civil ships, and sites spent at the take (`RR_SIMVER` 49, `RR_ABI` 116, 2026-12-09 00:31)

`c52bc4beb`, REGULUS-SPEC 22.15 and 22.16. A TRAFFIC or CONTACT site's
arrival spawns a real hull of the holder's faction as a CIVIL ship: it
cruises, scans `THREAT NONE - CIVIL`, never fires, and is no combat for
the music, the refill or the seeker. Fired on it is PROVOKED and, by hull,
flees or fights back, and NAV records the faction's bit in `RRRN_CIVF` -
which nothing reads yet (missions will). One ship at a site is what was
built; the owner's *"1-2"* (a second guest slot), a civil hail on the
message line and traffic away from sites were not. The take now SPENDS a
site - R's take for the wreckage, derelict and veins, the take talk's flag
for the fuel dump, stash and stores - and a spent site leaves the map, Tab
and INTEL. Every recording was remade; three civil ones are new.

## The station split, and the station core made one copy (`RR_ABI` 116-124, 2026-12-09 00:45-03:46)

STN had grown to 50,898 bytes in slot M4 with 302 idle, and the shell's
load group (SHL, SND, STN) was 64,583 bytes packed: two disk reads at the
door. Three steps followed.

1. **The split** (`6efd2fd3b`, 19.13.2): the pages and the talks, a screen
   of their own entered at a few places, became a new module TLK in a new
   slot M5. The code both needed stayed SOURCE, assembled into both. The
   shell half came back to one read (52,061 bytes packed); the launch
   claim rose 408 -> 423 KB, because the shared core was now in memory
   twice.
2. **The outlines STN's alone** (`dfb887b01`): only STN's ship screen draws
   a class's outline, so TLK stopped carrying them - TLK 18,629 -> 18,043
   bytes, slot M5 21 -> 20 KB. The commit measured the shared core inside
   TLK at 10,688 bytes and found nothing more to fence.
3. **STC** (`7b4b0786a`, 19.13.3): the core - row putter, items, fits,
   hold, armoury, station record, derived ship - became ONE module in slot
   M6, far-called by both through 41 five-byte thunks and run on the
   caller's DS, with a shared FRONT of tables at one offset that
   `tools/rrstcchk.py` holds together on every build. M4 44 -> 38 KB, M5
   20 -> 14 KB, M6 +7 KB; the launch claim 382 -> 377 KB; REGULUS.O88
   286,030 -> 281,518 bytes. The price, measured on MartyPC CGA: a
   station's open +8.3 ms of 415 (+2%), a buy +11 ms of 140.

## The RAM passes (`RR_ABI` 117-125, 2026-12-09 01:01-04:52)

RAM, not disk, had become the tight resource. Each pass was a commit with
its own ratchet in `t_regulus_budget` and a red arm:

- **B1** (`555ab6e14`): the black box's F9 buffer (7,024 bytes, live from
  F9 to its write) and NEW RUN's pages' block (2,352, live only while NEW
  RUN is up) share bss - slot M1 49 -> 46 KB. Smaller than the audit's
  6 KB on purpose: RESULT both takes F9 and redraws through its row cache,
  so the caches cannot share.
- **B3, the packed topic store** (`f20fef6c8`, 19.11.5): every topic but
  SHIPS kept LZB-packed and unpacked into the window at its open by the
  spine's 114-byte `rr_unlzb`. The codec was chosen on MartyPC 5150
  cycles: LZB at 127-152 cycles a byte (HAILS, the largest, 216 ms against
  the copy's 22), and 19% fewer bytes than LZ4; a dictionary and chunking
  were measured and refused. The store 21,728 -> 13,952 bytes; the launch
  claim 421 -> 414 KB.
- **B4** (`940ec4cdb`): MODELS sized to what it holds, 45 -> 41 KB.
- **B5** (`2a5b86dd1`): slot X1 (DBG) carved only in a debug package - the
  1 KB a release had carved for nothing.
- **B7** (`761bb77ab`): the attract demo kept packed (2,775 -> 768 bytes)
  and unpacked by a new service, `RRSV_UNLZB`, into the black box's idle
  buffer, about 75-90 ms on the 5150 inside the demo's own mode set; SHL
  34,028 -> 32,061 bytes.
- **C3a** (`f99f405ea`, 13.2.2): the composer's home (18,416 bytes) lent
  to a run through `RRSV_RUNRAM`, after checking in the code that a run
  composes its cockpit exactly once, at its entry. No module asks for it
  yet.
- **B2** (`30288e284`): slots V and W2, COMPOSE, TABLES and the composer's
  home made one 108 KB carve row, cut per machine at the door from a table
  `tools/rrbudget.py` derives; the launch claim 377 -> 369 KB. It fixed an
  older bug on the way - a display move left the old adapter's pilot store
  in TABLES - and `4e08ea788` fixed one of its own that `t_regulus_save`
  caught (the lend's answer overwritten by the capacity's low byte).

## A station that never hailed, and a beacon's wrong key (2026-12-09 04:01-04:14)

The owner: *"I am not getting hailed approaching a station ... I have to
hail them."* An in-system jump's arrival is the NAV tick that writes HERE,
and that tick leaves NAV in `NM_DROP`; SCR's `nv_hupd` raised the hail on
the HERE change and dropped it in the same frame because the mode was at
least `NM_SPOOL` - and `NM_DROP` is 3. So from wave N6 (`3b4e0a077`) no
station had hailed a jump's arrival. The drop now takes SPOOL, JUMP and
LANE, never DROP (`3f26bea69`, SCR +4 bytes). A new row,
`regulus-hail-arrival`, was red before the fix on VGA, CGA and Hercules.
Its next leg caught the second report (`40eff06e4`): a beacon's offer said
`ENTER:SCAN`, but Enter does nothing there and X scans; it reads
`X:SCAN <NAME>` now (NAV +10 bytes, leaving load group 1 299 bytes short
of a second read).

## The dockmaster gets a face (2026-12-09 04:45)

The owner: *"A Guild station is not showing any pilot art in the docking
request dialog ... This is supposed to be 'pick a random pilot from that
faction's art for this station'."* Every station speaker drew the framed
`?`. Now (`12f3302b9`, 21.8.1) the box shows one of the faction's existing
portraits from the pilot store, picked by the station's own seed, so that
a station keeps its face all run and after CONTINUE while stations of one
faction differ; the player's own card's face is passed over, and an
unowned authored station keeps the `?`. No new art: TLK +100 bytes (a
28-byte table and 72 of code). The new row `regulus-dockface` failed 12
checks with the change reverted.

## One file a slot, read when it is wanted (`RR_ABI` 129, 2026-12-09)

The owner: *"One file per slot seems the way to go ... This also lets them
do file management on their slots as they wish"*, and then, of the title
screen: *"we only need to load the slots on demand right? So if they say
'I want slot 5', then we go load slot 5. Defaulting to the first slot in
the dir listing?"* So `REGULUS.SAV`'s nine records became `REGULUS1.SAV`
to `REGULUS9.SAV` (REGULUS-SPEC 19.7.4), an empty slot has no file, and
the spine keeps ONE record where it kept nine: the launch lists the
folder once and reads the selected slot's file; the title reads another
slot's file only when the player stops on it for a third of a second, or
presses Enter or D on it. Decisions on the way: the slot byte inside a
record is no longer fenced, so a file copied to another slot's name loads
as that slot; a slot not yet read says `SAVED` and its first Enter only
reads it (the second acts on what the box now shows); on kern_mega, where
a real-mode bracket has no file cells, the read goes out through the
return door like the deferred write, and choosing another slot while a
write is still owed takes the door first so that the one record is never
overwritten before it is on the disk.

Measured (19.7.5): the spine's bss 10,043 -> 1,855 bytes for +448 of code;
the launch's load 1.1 s and two reads -> 0.55 s and one, whatever the
number of saves; a save's first write of a session 10 calls -> 8; a slot
file is one cluster on a 360KB disk where the old file took nine. The
host row `regulus-save-exact` found one defect of the rewrite before any
emulator did: the fence kept a slot's record but named CL - which the
fence's own check had clobbered - as the slot held.

## Where you have been, kept a run (`RR_ABI` 130, 2026-12-09)

The map list's centred dot (17.12.1.4) first shipped as a VISIT's marks:
one word and the node it was for, cleared by the next system's first tick,
because the saved part had no 64 bytes to spare and the owner had said
*"unless doing so is quite cheap"*. The owner then chose it: the marks
persist per system. So the word became a word a node, `RRRN_VMAP`, 64
bytes at the end of the RUN block's saved part (586 -> 650, the slot
record v13, everything after it 64 up), and the visit's three bytes went
back to the reserved hooks. It came out cheaper in code than the visit's
form, as the first cut had predicted: with nothing to clear, NAV's tick is
9 bytes SHORTER (the node indexes the word); SCR's row reads the node's
word for 9 more. The 64 bytes cost no RAM the launch claims: STATE's slack
took them (70 idle bytes -> 6). The host row `t_regulus_site` now plays a
place been at, a lane out, a place there, a lane back, then a SAVE and a
CONTINUE through `rrship`'s record, and its red arms are the saved part
cut back to 586 and NAV writing node 0's word for every node.

## Out of subspace fuel: the four events (`RR_SIMVER` 51, `RR_ABI` 128, 2026-12-09 05:40)

The owner: *"The 'you can make it to a station and other places are
refused' was a stopgap until we got the 4 fuel events in (places should
still show the color and notice saying you can't make it there, but the
jump can be allowed to start, and then you drop out when you run out of
fuel and get one of the events. We planned percentages for these when we
designed this)."* The percentages were in the weapons plan 12.2 (the
owner's decision of 2026-12-07) and nowhere in code: no branch carried an
unmerged attempt, only `rrship.py`'s reserved `SS_ADRIFT`. SPEC 17.8.2 was
written first, then the host model, then the assembly.

**What it does.** A J past the tank starts, with the note SUB FUEL TOO LOW;
the map row keeps its warning ink, a station's too. Where the tank runs dry
the ONE roll is made, on NAV's own draw, so a recording replays it: DRIFT
(48 / 20 / 8 of 256 by how many stations and gates the system has, 4 more a
danger tier) ends the run ADRIFT, slot state 7; the GAS CLOUD (8) fills the
tank and the jump goes on; DISTRESS (the rest) drops out in open space with
the offer ENTER:LIGHT BEACON. Lit, a TANKER comes in ten seconds (192 of
256, 12 fewer a tier) as the freighter prop, and docking opens the station
screen on it - REFUEL at three times the price, SELL at half value, LEAVE
launching nothing - or a PIRATE raider spawns, worth 10-20 units of fuel
when killed.

**Decisions.** The tanker is a local object and a station record on
`RRSL_STN` 0FFh, not a new POI kind, so STN's own REFUEL and SELL pages
serve it and `EVT_REFIT` carries what was bought: `EVT_FUEL` was never
needed. The pirate's fuel goes into the tank at the kill, in NAV's tick,
instead of into its pod (a pod is a loot draw picked up outside the tick).
The guest's odds are six bytes of data, `nv_fdrift`, so a row can force an
event.

**Discoveries.** `nv_draw` clobbers DX: the first build held the roll's
threshold in DL across the draw and rolled DRIFT on draws of 93 and 79
against odds of 8. `t_regulus_navmod`'s fuel session, the module against
the reference, caught it at tick 4600; the host model could not. SCR had
assembled every one of NAV's note tables as well, unread: guarding them
took 400 bytes off SCR and brought load group 1 back under one read.

**Measured.** NAV 27,457 -> 28,066 bytes (its slot 27 -> 28 KB), SCR
27,015 -> 26,615, STN +37, STC +63, SHL +66, on the tree before the branch
was merged in. Group 1 64,214 -> 64,487 bytes packed, 26 short of a second
read. Four merges of the branch came in on top of that. The first is the
station core's tables read through CS (RR_ABI 126). The tanker's name went
the same way, and TLK's byte ratchet takes +1 for `st_tnk`. The second is
the map's marks. Its NAV +29 and SCR +55 put group 1 at 64,517 bytes: two
reads, by 4 bytes. SCR still assembled five tables only NAV names
(`nv_ftank`, `nv_galt`, `nv_atan`, `nv_lbump`, `nv_mbump`: 302 bytes), and
guarding them out brought it back to one read. The third took `RR_ABI` 127
for PANNIER's hold cells, so the fuel wave's is 128. The fourth took
`RR_SIMVER` 50 and NAV block byte 128 for WARHORN and HUSH's `odds`. The
fuel wave's step is 51, `fstate` and `ftime` move to 129 and 130 (a
132-byte block), and the recordings were remade again. The final tree:

- NAV 28,170 + 155, SCR 26,538 + 2,124 (its slot 29 -> 28 KB again);
- STN 30,454, TLK 14,257 of image + bss, STC 7,070, SHL 32,121;
- group 1 64,406 bytes packed, one read, 107 short of a second (the last
  merge's pod drops are 46 of the bytes since the one before);
- the launch claim 393 KB of 454.

Every
recording was remade (52) and four `fevt-*` added. The new row
`regulus-fuel-events` plays the GAS CLOUD, the tanker docked and refuelled,
the pirate killed and DRIFT to RESULT on CGA, Hercules and VGA; with
`nv_sdry` made `clc; ret` it goes red at once, watched on CGA: GAS and every
tanker check FAIL and the guest then stops answering, so the pirate and
DRIFT legs are never reached. The whole row is about two minutes for the
three adapters. On Hercules the wreck held `SF_ENEMY` past fifteen guest
seconds while the test's pin (`SF_FROZEN`) was still set, so the row now
releases the pin after the kill. One thing the row does not
assert: the GAS CLOUD's note was in the message cell on one run of three,
so it is reported, not checked.

## RESULT's view: a scene by the ending (`RR_ABI` 133, 2026-12-09)

The RESULT screen had a view box with nothing in it: its mode row was
`M1.FRAME` alone, so the last flight frame sat there frozen. The owner
approved a scene per ending, drawn by the pipeline that turns the title's
ship (REGULUS-SPEC 18.22.2). SHL's new `sh_rscene` writes the SCENE packet
from `sh_rend`/`sh_rres` and nothing else, and RESULT's row gained
`W2.DRAW` and `V.PRESENT`. A win, an escape, a fight that ended and CONTACT
LOST show the ship turning, as on the title. KILLED and DESTROYED show the
debris fields with no ship. REGULUS shows the ship in front of the Dyson
template. ADRIFT shows the ship rolled and drifting. STRANDED needed a
picture that did not exist yet, a jump gate seen flat-on. It became a
twelfth backdrop template (`RRBD_GATE` 15), not a prop, so it costs one
op list in R3D (+162 bytes per build) and no new code. That was measured
against the tightest block first: Hercules plus a colour card kept 256
bytes of its 416, so the packet-lines fallback was never needed. The
launch claim moved 370KB -> 371KB, all of it SHL's +389.

Two things only looking caught. The Dyson sphere was cut off by
Hercules's taller view, so it moved and shrank. The wreck read as a speck
at 200 units, so it came in to 150. One bug only the row caught: the field
copy's `rep movsw` ate the flags in CL, so the wreck never drifted. The new
row `regulus-result-scene` runs SHL's own bytes under Unicorn for every
ending, class and layout against `tools/rrtitle.py`'s model. Its red arms
are a wrong scene key and the roll's sine swapped for its cosine.

## Encounters, the first two waves: an event on arrival and a ship that hails short (2026-12-09)

**The story.** The owner's brief for ENCOUNTERS (REGULUS-SPEC 23) was a
contract and a host model, `tools/rrenc.py`, with no guest code. Waves E1
and E2 had to make two things real: the FIRST time you arrive at a place
with nothing to do, something is usually there (about 80% of the time);
and a jump to some places is pulled out short by a ship that wants a word,
not a fight.

**What plays now.** At seed 2A17 the map's J to the home system's sun
opens a talk the moment the jump ends: an old sunwatch buoy still logging
flares for an observatory that closed decades ago. At the planet beside
it a Meridian Guild survey tender is waiting; a second later the message
line reads `RUSH C:ANSWER`, and C opens the pilot's talk - charts for 90
credits, "a guild price: fair, fixed and framed". J away and back and the
planet is quiet: the place's WHERE YOU HAVE BEEN bit, which the arrival
sets anyway, is the whole of the memory. The jump to the beacon stops
1,536 su short of it, beside a Meridian free trader who forbids haggling
("the guild is also six lanes away"); J again and the jump arrives. Seven
talks in all, three of them places (a sun, a nebula, a comet) and four
ships in three factions' voices.

**Decisions.**

- **No table.** The contract built a 16-byte event table at every system
  entry. With no placed records the table is a pure function of the place,
  so E1-E2 compute an entry when it is asked - at the arrival and at the
  departure - and keep nothing. `rrenc.poi_entry` was written for the
  guest to be held to, and the model's own selfcheck holds it equal to the
  table.
- **The live state moved past the CRC.** The contract had four bytes
  inside the NAV block's checked 132. The build needed sixteen (the talk's
  node and values are copied out, so SCR never reads a record), and
  putting them past `NVB_SIZE` meant the recording's checksum, the save and
  `RR_SIMVER` did not move at all.
- **The site's ship, reused.** An encounter's ship is placed by the same
  routines a site's civil ship and a site's fighter are (`si_civil`,
  `si_fight`); the patrol's is the parley's. No new spawn op was needed.
- **A hail for a ship that is not hostile.** The first MartyPC run showed
  the tender sitting beside the planet with the line reading `ENTER:LAND
  DUNOS`: a civil ship raises no CONTACT, so no hail, so nothing told the
  player to press C. SCR now raises the pirate kind of hail for an
  encounter's ship once - 50 bytes.
- **No HELD prop.** A planet is a body on the sphere, never a local
  object, so a ship beside one is today's case. Nothing in E1-E2 puts a
  ship at a belt or a wreck on arrival, so the HELD place waits.

**Discoveries.**

- `rrenc.place_class` called a planet with a world byte a SITE. A body's
  byte 9 is its own; the model now asks for a kind past NEBULA first.
- Two old red arms found the new code: `t_regulus_site` looked for
  `mov bl, [RUN+RRRN_NODE]` anywhere in NAV and found it twice; it now
  looks inside `si_tick`. `t_regulus_talk` said any credit change at a
  LEAVE must be a payment; the prospector BUYS food.
- The talks went into the topic store for now, which renumbered the STORY
  and PARLEY topics' nodes. Nothing typed a number, so nothing broke.

**Measured.** NAV +873 bytes, SCR +157, the topic store +1,664, TLK and
STATE nothing; the launch claim 389 KB of 454. The flight group was
already at two reads before E1 (the gas cloud's talk crossed it); the
first door on a 5150 with CGA went from 22.17 s to 22.62 s of the guest's
clock. Tested: `regulus-enc-exact` (the assembled code against the model,
unicorn), `regulus-event` and `regulus-intercept-hail` on VGA, CGA and a
lone Hercules, each watched go red with every weight 0.

- **[PICTURE: build/regulus-proto/enc/e1/vga-e1-sun-talk.png - the
  sunwatch buoy's talk opened by the arrival]**
- **[PICTURE: build/regulus-proto/enc/e1/vga-e1-planet-contact.png - the
  survey tender beside DUNOS, `RUSH C:ANSWER`]**
- **[PICTURE: build/regulus-proto/enc/e2/vga-e2-short-contact.png - the
  jump pulled out short, the free trader hailing]**

## Encounters, wave E3: the words leave the store (`RR_ABI` 134, 2026-12-09)

**The story.** E1 and E2 put seven encounter records in NAV's image and
their talks in the topic store - a place every talk in the game shares,
and one that would not hold a hundred encounters. E3's brief: the records
and their talks go into a pack, `REGULUS.ENC`, of LZB chunks; at NEW RUN
and CONTINUE a ROLL picks which sets this run uses; they are read into THE
RUN'S RAM - the composer's home, lent once the cockpit is drawn - and a
talk's chunk is unpacked only when its encounter fires.

**What plays now.** Nothing a player could tell from E2, which was the
point: at seed 2A17 the sunwatch buoy still talks at the sun, the survey
tender still holds and hails at the planet, the free trader still pulls a
jump short of the beacon - on VGA, CGA and a lone Hercules (MartyPC, the
rows `regulus-event` and `regulus-intercept-hail`, all six legs). But the
words on the glass now come out of THE RUN'S RAM: NAV rolled two sets out
of a directory compiled into it, the spine read them out of the
package's own last part, and TLK asked for topic 0FEh instead of STORY.

**Decisions.**
- *A part, not a file.* The contract said a file beside the package. A
  lazy part of `REGULUS.O88` costs the same read (`READ_AT` on the
  package's own name, as the module groups are read) and cannot be left
  behind by a copy. The spec was amended rather than the code bent.
- *How much RAM, and why that much.* The brief said "the 18 KB loan plus
  whatever headroom the launch claim leaves - don't invent a store size".
  The size that is not invented is the segment: THE ADAPTER'S BLOCK grew
  by exactly the KB that keep the largest home (the lone Hercules') one
  segment - 31 KB, 32 after the merge with R3D's INIT tables (192 bytes less a home). Every machine's run's RAM grew by the same 32,768
  bytes; the least (VGA/EGA) is 49,888, and the roll is held to it so a
  run loads the same sets on every card. The other 33 KB of headroom stay
  headroom: using them means a second segment in every reader.
- *A staging room, because sectors.* `READ_AT` on kern_big takes whole
  sectors. A set starts anywhere in the file, so the spine reads its
  sectors into a 2 KB room at the end of the least machine's RAM and
  moves the set's own bytes down. The room is charged to the roll's
  budget, so it can never be overwritten by a set.
- *One service, not two.* The plan had `RRSV_ENCTOP` 32 for the chunk.
  `RRSV_TOPIC` already loads a topic into the window, and TLK already
  maps a speaker to a topic; a speaker past PILOT used to clamp to STORY,
  so making it ask topic 0FEh instead cost TLK nothing, and the spine
  serves 0FEh out of THE RUN'S RAM. A service number spared.
- *TLK paid its debt.* TLK was 9 bytes over its RAM ratchet (F2's FILLSUB
  op). Twelve came back - three zeroes stored from AX, three conditional
  jumps aimed straight at their targets - so TLK is 3 under the ratchet
  with E3's switch in it.
- *The BASE module, measured.* The owner asked whether an always-loaded
  10 KB of text, a dictionary every chunk could reach back into, would
  pay. It saves 22-39% of a chunk's packed bytes - but a dictionary must
  sit unpacked in front of the output window, and MODELS is full, so it
  costs 10 KB of claim to save at most about 10.8 KB of a full run's RAM.
  On a disk it pays (16-38 KB at 100-200 encounters) without making 200
  fit one 360 KB disk. Not built; the builder keeps the lever.

**What it cost** (MEASURED): NAV +1,034 bytes (slot M2 29 -> 30 KB); the
spine +331 and 18 of bss; TLK -12; the topic store 16 -> 14 KB; the block
108 -> 140 KB; the launch claim 389 -> 421 KB of 454; `regulus360.img`
283 -> 285 of 354 clusters. The pack is 2,351 bytes in two sets.

**What was tested.** `t_regulus_encmod` (`regulus-enc-exact`) now plays
the spine's two services in unicorn and holds THE RUN'S RAM - head, read
list, sets, pool table - to `rrenc.ram_load` byte for byte over five
galaxies at the least machine's budget and at a CORE-only budget, and
every fire's chunk descriptor to `rrenc.chunk_at`; three red arms go red
(the roll's salt, the visited bit, the CORE pass blinded).
`t_regulus_budget` holds the block to its new derivation. On MartyPC the
event and hail legs pass on VGA, CGA and Hercules.

**E4, evaluated and not folded.** The out-of-sub-fuel events and the zone
interception draw from the simulation's own stream, which the recordings
replay; an encounter record rolls once a place off its own. A fold that
keeps the replays keeps every outcome's code and replaces a 6-byte odds
table with 80 bytes of records and a new trigger - about +150 bytes for
nothing a player sees - so it was left as it is. The ROUTE hail intercept
moves `RR_SIMVER`; it is the next round's.

## Everything as one part (`RR_ABI` 135, 2026-12-09)

**The story.** The owner's sentence of the day before - *"we always load
everything except the individual renderer type and the cockpit art, so we
can store the rest as one 'part' on disk"* - had been answered with four
groups, beside seven alternate parts and two composer parts. This takes it
literally (REGULUS-SPEC 7.6): THE EVERYTHING PART (a section A of the two
bases and the data, then THE IMAGE, ONE stream of the whole module block as
the carve lays it) and THE KITS (each machine's R3D delta, VID delta, pilot
store and composer, lying together). A first door is three runs - the kit,
section A, THE IMAGE - in 4 READ_ATs and one per 64KB page crossed, where
the groups' door made 11 or more.

**Decisions.** One stream of the block, zeros and all, packs better than
stream-a-member (NAV and SCR together find what the old SCR delta found, so
SCR stopped being a delta). The price is the catch: nothing can recover one
member of THE IMAGE without decoding it all. So nothing tries: a delta's
base no longer uses slot M1 as scratch (it uses the block's bottom at a
door that re-lays the block anyway), an EVICT re-reads THE IMAGE, a re-cut
is a first door, and the composer's lone re-read is an `op_into` row over
its kit member. The reload seam (7.6.3 as it was) went: there are no halves
to reload. The kernel undoes a near-call filter only under 64KB of output,
so the host filters each module of THE IMAGE where that helps and the spine
undoes it per module with the kernel's own `LZ_UNE8`. The coordinator asked
for the pilot store F2 to be a member of its own between the VGA kit and
the CGA kit, so the follow-up that derives CGA's portraits from F2 drops F1
and moves CGA's run without a format change.

**Discoveries.** The unicorn harness that ran the groups' reader was
rewritten to run the new door at every machine, through an EVICT, every
re-cut, the composer alone and a padded section A. Breaking `rr_dapply` or
the filter flag on purpose turned it red; it found nothing wrong with the
door as written. The layout needed one new rule: the module block's last
slot is sized to THE IMAGE's end plus a sector's slack, or the in-place
expansion would have had 458 bytes of margin by luck.

**Measured.** `REGULUS.O88` 276,895 -> 236,143 bytes with LZB streams
(266,911 with `RRZ=lz4`), 274 -> 234 clusters of the 360KB disk (after the
encounter pack's merge, which took `RR_ABI` 134 first); the spine
+617 bytes; the launch claim unchanged; no adapter's block moved. **Not
measured**: the door's time. LZB decodes at about four times LZ4's cycles a
byte, and a first door expands about 300KB, so 7.6.3 PREDICTS several
seconds MORE at a 5150's first door with `RRZ=lzb` than with `RRZ=lz4` -
the number the final pass's MartyPC rows have to settle.

## Encounters, wave E5: THE BASE, a dictionary the talks share (`RR_ABI` 136, 2026-12-09)

**The story.** The owner asked whether a BASE of shared text would let the
disk hold more encounters, and a prototype answered (docs/reports/
REGULUS-BASE-TEXT-2026-12-09.md): a 4 KB PRESET DICTIONARY - bytes that
stand in front of every chunk as it is unpacked, so the chunk's LZB copies
out of them - saves about a fifth of every encounter's bytes, and costs no
resident RAM if it lives in THE RUN'S RAM. The owner: *"we can go for it"*,
as long as it works with the sets rolled and read at a run's start. It
does, because the base does not depend on which sets were rolled: it is
stored once in `REGULUS.ENC`, unpacked once a run, and every chunk is
packed against it.

**What plays now.** Nothing a player could tell: the sunwatch buoy, the
survey tender and the free trader say the same words with the same faces
on VGA, CGA and a lone Hercules. Underneath, each talk's chunk is about 22%
smaller on the disk, and at the talk's open the spine copies the base into
the topic window, unpacks the chunk behind it and slides the chunk down to
where TLK has always read a topic.

**The one question to answer first.** Did the decoder need a change? The
prototype said no, from the Python model; E5 checked the assembly.
`rr_unlzb` copies a match from `ES:DI - offset`, byte by byte, and
compares nothing with where its output started - so a match reaching back
past the chunk's first byte lands in whatever stands there. The base just
has to be there. `rrenc.guest_unlzb` is now that routine written out
statement for statement in Python, and the selfcheck opens every shipped
chunk through it - and, as a red arm, opens it again with no base copied,
which garbles every chunk.

**Decisions.**
- **The base is made from the library and the store's talks, never the
  sets' words.** The prototype's best base also held the corpus it was
  measured on. The built one leaves every encounter out, so writing or
  rolling an encounter never moves it, and every chunk meets a base made
  before it was written. The saving held: 22% on the shipped chunks, 22.3%
  on the prototype's 33 encounters in the real packer, 23.9% on the six
  held out.
- **Where the unpack happens.** The prototype sketched NAV unpacking the
  base through `RRSV_UNLZB`. In NAV that call cannot be made with the
  source in THE RUN'S RAM: `RR_SVC` reads its far pointer out of DS, and
  the module rules forbid a `cs:` read. The spine's read already holds
  everything, so NAV only leaves the room (+5 bytes) and writes its place
  into the head's spare word, and the spine unpacks the base at the end of
  the read (+30). On kern_mega's real-mode bracket the read is the return
  door's, so the base is unpacked at the door with the sets - no new path.
- **A fixed place on every card.** The roll is the least machine's, so the
  base sits at the same offset of THE RUN'S RAM on VGA, CGA and Hercules;
  the spine's build refuses a base set that would not fit the least
  machine, so no run is ever without it.
- **The library is an authoring aid, nothing more.** `{@KEY}`, `choice
  @KEY` and `use NODE KEY` are expanded by the packer into copies. No
  run-time token, no run-time shared page - the report's B and C2 stay
  unbuilt. The shipped sets use none of it yet.
- **The window got a ceiling.** The base plus a chunk must fit the 8,704-
  byte topic window, so a talk past 4,608 bytes unpacked is now refused at
  build time - about ten pages; the longest written so far is 894.

**Measured.** The spine +66 bytes (the read +30, the open +36), NAV +17
(+5 code, +12 the directory's new row); TLK, SCR and MODELS 0; the launch
claim unchanged at 422 KB. THE RUN'S RAM gives the base set 6,006 of its
49,888 bytes. `REGULUS.ENC` grew from 2,351 to 3,780 bytes - the base set
is 1,909 bytes of disk, paid back at about 32 encounters - and regulus360
went from 274 to 275 clusters. On the emulated XT (MartyPC guest cycles):
the base's unpack is 519,753 cycles, **109 ms, once a run**, beside the
read's 1.16 s; a talk's open grows by 74,057 cycles, **15.5 ms** (the base
copied 11.2 ms, a 1,531-byte chunk moved down 4.2 ms), to 65 ms.

**What was tested.** `rrenc.py --selfcheck` (the base, the guest's open
modelled, the refusal of an oversize talk, the library expansion equal to
the same talk written out by hand); `t_regulus_basetext`, new: the
prototype's corpus through the real packer; `regulus-enc-exact`: THE RUN'S
RAM byte for byte including the base, with two new red arms (no room left
for the base; the base not unpacked); on MartyPC, `regulus-event` and
`regulus-intercept-hail` on VGA, CGA and Hercules now compare the topic
window with the talk's chunk byte for byte, and the event leg SAVES and
CONTINUES between the sun and the planet, so the tender's talk opens after
CONTINUE. Their red arm `ENCBASERED=1` zeroes the base and both legs go
red at the window.


## Encounters, wave E6 part A: values that scale, rewards that will listen, and the held place (`RR_ABI` 137, 2026-12-09)

**The ask.** Fifty standalone encounters - and before them, the owner's
two rules for every one of them: an encounter SCALES itself, and a
positive outcome with a faction is ready to be nudged by your standing
with it, once standing exists.

**One rule, one place.** The missions plan had already chosen its pay
scale: V x (4 + tier) / 4, three shifts and an add. Encounters take the
same rule rather than a second one, and take it at the one moment every
reader is downstream of - NAV's fire. The talk's `{0}`, a `takecr $0` and
now a `give ORE $0` all read the scaled value; the last needed TLK to
resolve `$0` / `$1` as an AMOUNT of a good, which it had only done for
credits. That cost TLK 90 bytes and would have crossed its 14 KB slot by
eight; 13 came back by letting jump fuel read the amount TLK had just
resolved instead of resolving it twice, and by sharing a tail.

**A hook that answers zero, on purpose.** Standing belongs to the missions
wave, which is not merged. So the reward nudge (+v x s / 64, +23% at +15)
is built and tested, and its one input - `ne_rep` - answers 0, marked in
the source as neutral until standing lands. The test doctors it to +15
and watches the guest follow the model, then watches it part from a model
with no standing.

**The held place.** The owner's check, relayed: build 23.4.3 exactly - a
ship at a belt, a wreck or a comet means the place loses its local object
and is drawn only as its backdrop FORM while the ship is there; the one
guest slot holds the ship; the place comes back when the ship goes. It
came to 146 bytes of NAV: at the fire, the local object cleared and the
nose remembered; in the frame, the form drawn along that direction; when
the ship is gone, the object put back 3 km dead ahead. Two honest gaps: a
place with no form (most hand-made belts, half the generated wrecks) shows
nothing while held, because HERE is on no sky sphere and 23.4.3's "map
square" would need a marker path of its own; and a beacon, which never
has a form, takes no ship on arrival at all.

**A station beside a ship** was already the rule and the code: FLT flags a
CIVIL ship as present like any other, so the station is held in the fight
band (never its near level) and its backdrop stays FAST. One MartyPC
figure for the worst case, rrbench's area 8 bad scene (a gunship at near
detail 250-400 m swept round the crosshair, both mounts firing, the
station in the area) on the XT's VGA: **361,812 cycles a frame mean,
421,313 the worst tenth**, against the 318,182 target - 14% over, where
the planet bad scene measured 321,242 at its base. An encounter's ship
holds at ENEMY_HU, not 250 m, so it costs less than that; but the figure
is over the budget and is reported as it is.

## Missions, wave M1: the contract, the state and the reference (`RR_ABI` 138, REGULUS.SAV v14, 2026-12-09)

**The story.** The owner read the missions plan and said *"I think all of
this works, lets build the mission system out"* - with seven decisions that
override it where they differ: a station's board rerolls every visit and
sends you FORWARD (rarely backward, for much more pay); an in-system
mission fails when you leave the system; pay scales by tier with a seeded
wobble inside it; standing is its own cheap wave, after the core; DOCK step
talks open before the menu; only ACTIVE missions fill the log; and a step
talk that can end without an `mstep` is an authoring error the packer
catches. The decisions went into the plan's section 21 verbatim, then into
REGULUS-SPEC 24 - the contract the plan had drafted, moved into the SPEC as
wave M1 says.

**What plays now.** Nothing a player can see - M1 is the floor the other
waves stand on. A pirate's `takecargo` no longer takes the background's
keepsake or a sealed crate (trade goods are a FLAG test now, not the
range 1..9), and a save from before reads as an empty slot (v14).

**Decisions.**
- **A log entry names its header by POOL INDEX** (`ML_HDR`), with the set id
  as the check. The roll is a pure function of the seed and the pack, so a
  CONTINUE finds the same index; step k is the header's index + k. One
  multiply instead of a set walk in every module that reads the log.
- **The names live at the END of a set, reversed.** Every reader of a set's
  front - the pool walk, the chunk table, the spine's read - stays exactly
  where it was.
- **Mission crates are items 232..238**, one a log slot, each CRATE's row.
  The plan's 240..246 were the armoury's instances.
- **The tier rule is one routine**: `x (4 + tier) / 4`, which the
  encounters' tier scaling will share; the pay's randomness is a separate
  `x (28 + r) / 32` on top, fixed at acceptance.
- **"Backward" is depth**: a node's lanes to REGULUS. A step's target is
  backward when it is deeper than where the step starts. 16/256 of draws
  take a backward target when one exists, at twice the pay (both
  PROPOSED to the owner).

**What the reference found.** `tools/rrmsn.py` placed every shipped
mission from every station of four galaxies: 80 of 2,574 placements went
backward - about 3%, under the 6.25% draw because a backward candidate does
not always exist. Two of the five worked missions' names were past the
16-cell name field (THE AUDITOR'S BAGS, PREFERRED CUSTOMER) and are
AUDITOR'S BAGS and PREFERRED CLIENT for the owner to reword; three DOCK
step talks ended with a NOT YET that left you outside the station, and now
dock.

**What was tested.** `rrmsn.py --selfcheck`, `rrtalk.py --selfcheck`,
`rrenc.py --selfcheck`, and the new host row `t_regulus_msn` (3,442
checks), whose red arms were watched go red: with the KILL-successor rule
disabled in the packer, the row fails on both the selfcheck and the set.

## Encounters, wave E6 part B: the fifty (`RR_ABI` 139, 2026-12-09)

**The ask.** *"Lets start by building out 50 different standalone
encounters."* E1-E2 had shipped seven. Wave E6 adds forty-three, in eight
sets, and changes no code: records in `tools/rrenc.py`, talks in
`apps/regulus/art/encounters/`. Balance was explicitly not the goal, so
every amount is a placeholder and the catalogue says so in its first line.

**A set per voice.** Two sets roll in any space: SKIES (things that happen
to you at a sun, a planet, a nebula or a comet) and DEBRIS (what the last
ship left at a wreck, a beacon, a belt or a gate). Six belong to one
faction each and roll only where it holds a node: THE GUILD (MERIDIAN -
the cargo must flow, every kindness is invoiced), THE MINE (GORSE CO -
safety first, an incident every shift), LOCAL 9 (the SCALLYWAGS as a
union with tea breaks and dues), TOLLS (THE FEDS - forms, buoys,
censuses), THE PROGRAMME (THE ORG - surveys, samples, recalls, upgrades)
and THE HALL (THE KLANG - poets, duels, feasts). The set's own faction
bit does the work, so a KLANG encounter cannot happen in GORSE space and
no record has to say so.

**Small rules found by breaking them.** A `topic PARLEY` line applies to
every talk after it, so a file puts its no-ship events first and its
ships after. `need FOOD 1` is a condition, not a transaction - the goods
also need a `take`. A label is measured with its `(NEED n RES)` suffix
and a `$`-amount counts as five digits, so several choices were cut
shorter than they read on the page. `room` cannot name jump fuel. All of
these are refused by `rrtalk.check` at build time, which is where they
were met.

**Numbering above the missions.** The missions wave had claimed set id 3
for its MISSIONS set while this wave was being written, so the eight sets
are ids 4-11. Merging it also put TLK - the talk engine - at 14,417
bytes: the missions' 86 and part A's 77 together are 81 bytes past its
14 KB slot. The slot was raised to 15 KB in the budget test, named as the
owner's to accept or send back.

**A bug the content found.** The first look on the glass forced ten
encounters and none fired. The guest's pool held twenty-eight records, not
fifty: of the six faction sets only THE HALL had loaded. Every set before
this wave rolled in any galaxy, so NAV's reading of which factions a galaxy
holds had never decided anything - and it read a node's faction byte whole,
when the galaxy packs two other fields above the faction's three bits. Two
bytes of NAV (`and cl, 7`, twice) put the guest back on the model, and the
existing pool row, which compares the guest's memory with the model's byte
for byte, was red without them on every seed.

**Measured.** REGULUS.ENC 13,340 bytes (7,167 before the fifty);
`regulus360.img` 245 of 354 clusters (236 before; 17,693 bytes and 252
clusters once the missions' own set joined it; 17,752 and 253 once five
talks traded in the five new goods); the run-start roll's
largest load 12,292 of THE RUN'S RAM's 17,488 bytes. A host render of
every page of every talk in both card forms at the narrowest and widest
amounts found nothing off the card (`t_regulus_enc`, with a red arm that
widens a page by one cell). On the glass, a new leg of the encounter row
(`regulusenc.py --leg fifty`) forces ten of them in turn at the home
system - every faction's voice and the factionless - on VGA, CGA and
Hercules.

**The tutorial on C (the owner's report, 2026-12-09).** On CGA, C on the
Meridian survey tender's hail opened the TUTORIAL, and the flight after it
was left wrong. The cause was not in the encounters. Missions M2 had made
`st_tstate` - documented "keeps AX" - fall into its new `st_tmopen`, whose
read-and-clear of the link's mission slot ends in `dec ax`: AL came back
0FFh and AH one less, and those are exactly the page kind and the way back
`rrtlk.asm` hands `st_pgo` next. A kind that is not a talk draws the pages
as the tutorial; ENCSUN's arrival talk opened it too. Reproduced on
MartyPC at seed 2A17 (DUNOS) before the fix: TLK's `st_pgk` 255, `st_pfrom`
255. The second fault was the way back: 0FFh made `st_pend`'s hand-back
`0 | RRPG_ARM`, which STN read as "open screen 0FEh" - a station screen
left over the flight, the view never made afresh, the talk's pixels kept,
the mode HOLD. Two pushes and a pop fix the first; `st_pend` now sends any
way back that is not one of the three to the flight. The owner's dust
trails themselves did not reproduce on MartyPC; what did - the talk's
pixels kept, a stuck HOLD - is the same wrong close, and `regulus-event`
now checks TLK's own page kind at each open, the view after the close
and a held turn that must move the view without its lit units piling up.
The pre-fix build turns the first red; the way back poked to 0FFh
(`ENCPGRED=1`) turns the view checks red on the old `st_pend`. The trails
check itself has not been seen red. t_regulus_enc also reads every
shipped record's node back out of REGULUS.ENC and holds it to its own
talk's first node.

## Missions, wave M2: the step engine (`RR_ABI` 138, 2026-12-09)

**The story.** M1 wrote the rules down; M2 makes the guest obey them.
A mission is a chain of steps, and every step has to be noticed by
whichever module is running when it happens: TLK when a talk takes a
mission or moves one on, NAV when the player arrives where a step waits or
leaves a ship behind, STN when a crate is thrown out of the hold.

**What plays now.** The MISSIONS set is in REGULUS.ENC and loads every
run. Its one encounter - a MERIDIAN or ORG client who holds near a sun, a
planet or a nebula - offers PREFERRED CLIENT through `canmsn 5` and
`mission 5`: taking it fills a log slot and places step 1. Arriving where
a step waits fires it as an encounter (its ship, its talk, its faction -
the giver's or the rival's); a GONE or KILL step moves on when its ship
does; a step talk that ends without an `mstep` fails the mission; crossing
a lane fails an in-system mission and counts a cross-system one down to
LAPSED; ejecting a mission crate (and answering Y twice) cancels it.
"MISSION FAILED" and "MISSION LAPSED" are said on NAV's line the way a
breach's loss is. What does NOT play yet: PREFERRED CLIENT's first step is
a DOCK, and DOCK steps are M4's, so the one mission a player can take in
M2 waits at the station until then.

**Decisions.**
- **One include, three appetites.** `rrmsnc.inc` is the missions' shared
  source. TLK takes all of it (`MS_PLACE`: the board's placement, the
  offer, acceptance); NAV takes the log's advance and the endings
  (`MS_ADV`) - because the pack already promises that a step after a KILL
  or GONE step is `here` or `giver`, NAV never draws a node and carries no
  placement code; STN takes the endings alone. NAV runs with DS = STATE,
  so it calls the shared code through `MSCALL`, which swaps the two
  segment registers and back.
- **The talk's set is the encounter's.** `canmsn N` counts headers in the
  set that NE_REC (the fired record) came from - no new link byte.
- **A step's talk is only a step's talk while it is FIRED.** A C pressed
  again after the talk moved the step on would otherwise re-open it as the
  NEW step's talk and fail it at the end.
- **NAV resolves a step's place the first time it is asked**, from the
  visited bits at that moment, instead of on every tick.
- **SITE steps wait at ANY place of their classes** until kind-12 mission
  sites are built - a departure, recorded in SPEC 24.4.5.

**What was found.** The NAV half of the first `ms_adv` read its records
through a segment nobody had fetched (`ms_rs` is TLK's habit, not NAV's)
and left every advanced DOCK step unresolved with in-system lanes; the new
exact row caught it on its first run and `ms_adv` now asks for THE RUN'S
RAM itself. The model had its own bug: taking a mission in a talk counted
as that talk ending its step without an `mstep`, which would have failed
the mission at once - `mission` now counts as the talk moving its mission.

**What it cost.** NAV +1,333 bytes (31,578), TLK +2,053 (16,165), STN
+304 (30,760), SCR +17; STATE unchanged; the launch claim 427 KB of 454
(27 KB headroom, from 31); REGULUS.O88 241 of 354 clusters on the 360KB
disk.

**What was tested.** `make`, `make mega`, the selfchecks, `t_regulus_msn`,
and the new host row `regulus-msn-exact`: TLK's and NAV's assembled code
under unicorn against `rrmsn.py` - 580 offers over four galaxies (81
backward), 264 steps accepted and advanced, every ending's sweep and line,
80 lane crossings, ne_mgone on every KILL and GONE step killed and not, and
the canmsn greys and `mission` on the talk's draw. Its red arms (BACK_P
doctored, the lanes' slack subtracted) were watched go red. Nothing was
flown in an emulator in this wave: the one mission a player can take
waits on M4's DOCK.

## Missions, wave M3: the log page and the marks (`RR_ABI` 140, 2026-12-09)

**The story.** A player who has taken a mission has to be able to find
it again: what it is, where it goes next, how long is left, and a way out
of it. `L` - from flight, the system map or the galaxy map - opens the
MISSIONS page; Up and Down choose; Enter opens the galaxy map at the
chosen mission's target; Del asks ABANDON? Y/N; Esc goes back to where
`L` came from. The maps mark targets: `!` beside a target POI on the
system map, a diamond round a target node on the galaxy map.

**Decisions.**
- **The page is SCR's, as the galaxy map is** (`rrscrm.inc`, mode MAP's
  third face, `nv_gal` 2). SCR takes the missions' shared source with
  `MS_RAM` (the names out of THE RUN'S RAM) and `MS_NOSAY` (no FAILED or
  LAPSED line to say - SCR has no message line; STN took `MS_NOSAY` too
  and gave back 56 bytes).
- **Every row is one opaque put** - the text line's mask, ground and
  glyph in one pass - so a selection move redraws the two entries' six
  rows and nothing else.
- **A row is 40 cells.** The first build drew rows the screen's whole
  width; the line mask is 64 bytes a row, so a 640-pixel row (80 bytes)
  wrote past it - silently on VGA and CGA, whose victims happened to be
  rewritten before use, and visibly on Hercules (90 bytes), where the page
  came out as three white stripes. 40 cells fits every screen, CGA's 320
  pixels included, and the rest of the page is black from its opening
  clear.

**What was found.** That overrun, by the new row on its first Hercules
run. And a harness trap: MartyPC's Hercules raster crops the left 16
pixels, so a page that starts at column 0 reads as missing its first two
letters (the galaxy map's GALAXY reads ALAXY there too). The row reads a
Hercules off the card's page 0 at B0000 instead.

**What it cost.** SCR +1,453 bytes of image (26,732 -> 28,185) and 16 of
bss; STN -56 (`MS_NOSAY`); NAV and TLK unchanged. The launch claim 431 KB
of 454 after the goods merge (23 KB headroom); REGULUS.O88 247 of 354
clusters on the 360KB disk (104 free).

**What was tested.** `make`, `make mega`, and the new soak row
`regulus-mission-log` on CGA, a lone Hercules and VGA (83 s): the page
read back cell by cell against TABLES' glyphs and compared with
`rrmsn.log_rows`, Down's inverse, Enter at the target with the diamond's
eight points lit, Del/Y freeing the slot and sweeping its crate, Esc back
to the galaxy map, `!` on the target POI and no other. Its red arm (one
entry left free: MISSIONS 1/6) was watched go red. Screenshots in
`build/regulus-proto/missions/`.

## Missions, wave M4: the board and the DOCK step (`RR_ABI` 142, 2026-12-09)

**The story.** A pilot docks, picks MISSIONS, and reads what this
station has posted this visit: up to three jobs, each a name and a pay.
Picking one opens the job's own conversation - the dispatcher's pitch -
and TAKE THE JOB writes it into the log. Later, docking where a job ends
(a bounty's claim, a delivery's sign-off) opens that conversation BEFORE
the station menu, as the owner asked (decision 5).

**The decision that changed the plan.** The plan put the board in STN, as
a page of its own with its draw (700-1,000 bytes). But the draw needs the
placement (`ms_offer`, the eligibility, the tiers), and TLK already carries
all of it since M2 - a talk's `mission` takes an offer. So SPEC 24.9 was
rewritten first: the board IS a talk, `BOARD` in the HAILS topic, its
choices `{B1}`-`{B3}` (three new tokens) guarded by `ifboard N` (greyed
NOTHING POSTED) and acting `board N`, which makes the offer pending and
jumps into the offer's own talk in REGULUS.ENC's chunk. STN's share is
the menu item and two small routines: `st_mboard` (40 bytes) writes the
talk block and hands the pages to TLK, and `st_mdock` (129) finds a DOCK
step on this node and station and opens its talk ahead of the menu.

**A borrowed descriptor.** An offer's talk lives in a REGULUS.ENC chunk,
which TLK reaches through NAV's encounter chunk descriptor. The board
lends that descriptor (`ms_chunk`) and the talk's end puts it back
(`ms_eback`), so an encounter ship that is live at the station keeps its
own talk.

**What was found.** Two things, both by the new rows on their first run.
`st_tmopen` (M2) clobbered AX, and TLK's page request kept the kind and
the where-back in AX across it: a talk asked from the station opened the
TUTORIAL instead (the screen read `1 FLYING`). The owner had met the same
fault from the other side the same day (C on an encounter opened the
tutorial), and the fix that reached the branch first - `st_tmopen` keeping
AX itself - is the one kept; this wave's own two bytes round its caller
were dropped at the merge. And the shipped missions give each faction
exactly ONE mission, so a board is never more than a row on the real
content and the board's two groups (row 1 in-system, rows 2-3
cross-system) could not fail; `regulus-msn-exact` now also runs every
galaxy with the headers' factions opened and one cross-system mission made
in-system, and its red arm (rows 2-3 drawn from the in-system group) goes
red there.

**What it cost.** TLK +1,202 (16,459 -> 17,661: `st_bget` 532, its data
138, `ms_chunk` + `ms_eback` 132, `st_tmpend` 70, `ms_name` 69, `st_tbrd`
67, ~194 in the tokens, the two ops and the DOCK step's open) - slot M5
17 -> 18 KB. STN +358 (39,134 -> 39,492, slot M4 still 39). SCR +9
(`ms_name` shared with the log page). The launch claim 432 KB of 454 (22
KB headroom); `regulus360.img` 252 of 354 clusters.

**What was tested.** `make`, `make mega`; `regulus-msn-exact` (the board
held to `rrmsn.Run.board` over 320 boards with 391 offers, 212 of them
taken, NAV's descriptor lent and returned); `t_regulus_msn`,
`t_regulus_talk`, `t_regulus_stn`, `t_regulus_budget`; and the new soak
row `regulus-mission` on CGA, a lone Hercules and VGA (133 s): the board's
page read off the card equal to `rrtalk.page` with Run.board's rows, the
offer's talk, the log entry and the crate as `rrmsn` writes them, and a
WANTED: 1 PIRATE entry at its DOCK step opening MG3CLAIM before the menu,
paying, freeing the slot. Its red arm (the entry at its SHORT step) was
watched go red. NEW RUN's seed is the title's (2A17), and its home
station is MERIDIAN's, whose tier-0 stations post nothing; the row writes
the station's faction byte GORSE's to see THE SPARE PUMP posted.

**Not yet.** m3 played end to end (its hunt) and the ARRIVE completion of
m1 in play; both are held exact on the host (`regulus-msn-exact`) and wait
on a row that flies.


## Missions, wave M4R: standing that bites (`RR_ABI` 143, 2026-12-09)

**The story.** The six standing bytes had been moving since M2 - a bounty
claimed raises THE FEDS and lowers the pirates - but nothing read them
except `ifrep` and the board's TRUSTED rows. The owner's decision 4 gave
them teeth, cheaply and last, with a stop line at ~600 bytes of code: a
faction that likes you sells cheaper, one that hates you will not let you
dock until you pay a fine.

**The design.** Prices act on ONE number. The station record's price
LEVEL (`st_lvl`, 19.18) already scales every unit, the market and the
fits, so standing multiplies that level by (16 - s/4) / 16 in the
station core's `st_srec` - +25% at the floor, -18.75% at the top - and
everything downstream moves together with no second place to forget.
The refusal reuses the board's machinery: STN's `st_mbar`, ahead of a DOCK
step's talk, opens a HAILS talk `BARRED` in place of the menu with {0}
the fine (100 x (tier + 1)), through the same `st_mboard.op` that now
takes {0} and the way back. Its way back is the FLIGHT, so LEAVE (or Esc)
launches. PAY is `ifcr $0; takecr $0; unbar`, and the one new op does two
things: the faction's standing to one above the bar, and the talk's way
back turned to the STATION - so PAID's REQUEST DOCKING is a plain END onto
the menu. The SPEC first said `dock` there; reading `st_pgback` showed a
`dock` from STATION asks for the mode it is already in, so 24.10 was
amended to the way-back flip before the guest line was written.

**What was found.** The host model's station-record row (`t_regulus_stn`)
now docks most stations IN A RUN with random standing; its first run went
red on REFUEL's page - not a guest fault but the harness: the run flag
and six stale standing bytes leaked from the records into the next test.
`dock()` now writes the six to 0 when none are given and leaves the run
flag as found.

**What it cost.** 150 bytes of code and 112 of talk: the station core +46
(7,167 -> 7,213: slot M6 7 -> 8 KB), STN +73 (31,322 -> 31,395 image),
TLK +31 (17,661 -> 17,692, slot M5 still 18 KB), the topic store +112
(14,320 -> 14,432: 14 -> 15 KB). Those two rungs cost the launch claim 2
KB: 434 KB of 454, **20 KB headroom** - at the plan's stop line, not under
it. `REGULUS.O88` +282 bytes; `regulus360.img` 255 of 354 clusters,
unchanged.

**What was tested.** `make`, `make mega`; `t_regulus_stn` (214,207 checks:
the record equal to `rrship.sys_station(stands=)` over generated systems,
70% in a run with random standing; a new red arm - the core's `add ax, 16`
made 17 - watched go red); `t_regulus_talk`, `t_regulus_msn`,
`regulus-msn-exact`, `t_regulus_budget`, `rrtalk --selfcheck`; and
`regulus-mission` grew step 4 on CGA, a lone Hercules and VGA (155 s for
all three): GORSE's standing written -8, the re-dock opens BARRED over
the cockpit with the fine, LEAVE launches, the next re-dock opens it
again, PAY takes the 100 and leaves the standing at -7, REQUEST DOCKING
reaches the menu at `rrmsn.price_level`'s level. Its red arm (MSNRED=2:
the standing written -7) was watched go red.


## THE REGULUS SYSTEM, and the skirmish systems go (`GENVER` 9, 2026-12-09)

The owner: *"Set an agent on designing the regulus system too. The end
goal for this will be a mission that spawns on entry (one per pilot) and
carries you through the endgame, but that doesn't need to be part of
this work. It uses the dyson sphere. You can have it replace kestral, and
take out the other skirmish systems other than the generated one (which
does need a rename, not System 1234)."*

**The design first** (docs/plans/completed/REGULUS-SYSTEM-PLAN.md, then REGULUS-SPEC
18.26 written before any guest line). The question that shaped it was
where an AUTHORED system lives in a game whose every other system is a
seed. KESTREL had been a packed record riding in NAV's image; the galaxy's
Regulus node was generated like any other. The answer was neither: THE
GENERATOR makes Regulus too, from a context with one more bit, and its
attempt REPLACES steps 1 to 8 with an authored body (`rrnav.REGULUS_BODY`,
NAV's `nv_rbody`) while keeping step 0 and step 9 - so the galaxy's lanes
still come in as gates drawn exactly as every system's are, and SETUP's
standalone Regulus gets the standalone LANEGATE. One record shape, one
code path, and no second copy of the gate placement to keep in step.

**The body is the road in.** Seven POIs, in an order that is itself a
decision: LASTPORT (THE ORG's last dock) first among the local ones, so a
SETUP flight starts there by 17.7's unchanged rule; WAYMARK; KEYSTONE,
NOBODY's station under the sphere, record 3 - the FINAL PLACE; QUARRY, a
shattered planet; TAILINGS, its rock; SPALL, a derelict. The first draft
had KEYSTONE at record 1, which would have started every SETUP flight at
the end of the game; the reorder came from reading 17.7 again, not from a
test. Every name, scan and hail is PROPOSED words.

**The panels are authored, the gates are not.** A record whose star
carries `FORM_DYSON` is Regulus' (nothing else may draw that form), so
NAV's `nv_tfind` takes the TEXT part's row for its first seven POIs and
expands everything past them - no head byte spent on a flag. The host's
copy of that choice, `rrgal.entry_for`, arrived only when
`t_regulus_galmap` compared a LASTPORT panel against the template
expander and the guest, rightly, disagreed.

**The ending moved inside the system.** Arriving at the Regulus node no
longer wins the run; reaching KEYSTONE does (SHL's `sh_runtk`, three
compares). That is the hook the endgame mission will replace.

**SETUP lost five values and gained a name.** The SYSTEM row is REGULUS
(the default) and the generated system, which now shows its star's NAME:
the galaxy's node namer on the seed, made by SHL with the generator's own
source (`rrname.inc`, shared, not copied) and handed to the generator as
the standalone context's name - so SETUP and the flight agree by
construction. That moved every standalone system (`GENVER` 9): 1234h was
TERUS and is KATAKOS, and seven recordings were remade.

**What it cost, measured**: NAV 5 bytes smaller (the body replaces the
pack), SHL 773 bytes larger (the namer and its tables), the TEXT part
548 smaller (KESTREL's entries out, Regulus' in), REGULUS.O88 283,390 ->
284,286 bytes (one cluster more on its 360KB disk: 281 of 354). The rows
that drove KESTREL by SETUP's keys were moved to REGULUS, with the record's dangers poked to 0 where an arrival had to be
certain - KESTREL had a planet no zone covered, and Regulus, by design,
has no safe jump. KESTREL stays a host fixture for NAV's geometry proofs;
`rrnavbench` and `regulusprops`, whose scenes are KESTREL's geometry, are
the two rows not yet moved.

**The row found a crash the host could not.** Every unit row passed, the
name maker matched `rrgal` under unicorn, and the first MartyPC run of
`regulus-system` froze the machine the moment SETUP's row reached the
generated system: the hint line's new seed digits were written with DI,
and DI was the foot bar's cursor. Three pushes and three pops.

Moving `regulusnav` found two places where the host had only ever been
checked against KESTREL. `rrnav.new_flight` puts HERE's own model on the
setup's local object, while FLT's setup puts a plain station there and NAV
gives it HERE's model on the first tick. KESTREL's HIGHDOCK *was* a plain
station, so the two had never disagreed; LASTPORT is model 22. The host
was the wrong half: `new_flight` now writes the plain station, as FLT
does. The seven recordings `rrgal`/`rrnav` make were remade. Only their
start blocks changed; every tick after the first is the same. `rrnav.record_system` wrote a
generated system's record without its head (seed, `GENVER`), so its own
replay refused the file. It now writes the full record, as `rrgal` does
(`rrnav.record_bytes`).

**The merge cost a KB of slot.** The encounter waves and the everything
part came in while this was built. Merged, SHL needed 153 bytes more than
slot M1's 45 KB. Two cuts took back 160:
- `fa_names` went: SETUP's area row was its only reader.
- SHL's copy of the namer dropped the 16-try fallback and the
  taken/kept bookkeeping (`RG_SETUP`), after a host check of all 65,536
  SETUP seeds found none that falls back.

SHL's namer was then run under unicorn on 9,366 seeds and matched
`rrgal.setup_name` on every one.


## Missions only move forward (REGULUS-SPEC 24.4.1.1, 2026-12-10)

The owner flew some missions and reported: *"the one out of system
mission I got so far sent me out of system, then back. Multi-system
missions should only move forward (and usually span 2 systems, or rarely
3)."*

**What was wrong was two things, not one.** Seven of the fifteen routes
were written to go back: a DOCK at `giver dock` to be paid (AUDITOR'S BAGS
twice, WANTED, THE DRY FEAST, THE PICKET LINE, THE THIN MEAD, THE LONG
TABLE, FORM 1). Two more could go back by the DRAW: CUTTER 9's `faction
FEDS` from a FEDS giver's neighbour found the giver's own node nearest,
and THE TREMOR's `near 1` then `near 1` could step straight back. The
placement excluded the ORIGIN but never the GIVER.

**The fix is both halves.** The pack refuses a `giver` after a move, a
fourth system, `goal`, and a mission's pay (`givecr $0`) without
`mstep done` (`rrmsn.check_mission`). The draw never picks the giver's
node (`rrmsn.place`, the guest's `ms_cand`: 6 bytes of STN). With two
moves at most, the origin and the giver's node are the only systems a
draw could return to, so no extra log byte was needed.

**The stories moved with the pay.** Each mission now ends at a station of
the system the work was in. The giver's office is written into the far
system instead: the Guild's desk "by charter", the Feds' treaty desk ("it
is a cupboard"), the Local's drop box, the Org's desk "1 of many", the
Klang towing the ovens to the fuel, and the wedding party docking where
the ice was cut. FORM 1 lost its second DOCK: the notice is served and
paid on the stub in one talk. Ten missions span two systems, two span
three (CUTTER 9, THE LONG TABLE) and three stay in one.

**Tested on the host**: `t_regulus_msn` walks every shipped mission from
every node of 4 galaxies through every step (5,085 routes) and finds no
route that goes back. With the old placement, the same walk finds THE LONG
TABLE and CUTTER 9 going back. `t_regulus_msnmod` holds the guest's
placement to the model. The emulator rows were left for the final pass.


## Combat by tier, wave A0: a ruler before the rebalance (2026-12-11)

**The story.** The owner, after flying a run: *the way to win is to stop
dead and pelt the enemy with small damage - it keeps running and never
turns to face you.* Fights ran 1:45 to 3:30 whatever the stage of the run;
they should be about a minute early, about today's mid-game, and harder
for the last systems and the end fights. REGULUS-SPEC 26 is the contract
(waves A0-A3 of docs/plans/completed/REGULUS-ECONOMY-PLAN.md); A0 builds nothing on
the guest. It builds the ruler.

**Decisions.** `rrsim.py ttk` flies the RUN's ships, not the three host
presets the sweep had always used: `new_state` learned to take a SHIP
RECORD (rrship's dict), so the measure flies exactly what a docked ship's
PARTS tab derives. The bands are the ladders' own cut (tiers 0-2, 3-4,
5-7) plus END, the six pilots' end-mission fights at tier 7, each band
with its own player fit - stock early, a tier-3 shop's VIGIL and grade 1
mid, the tier-5 SCEPTRE and grade 2 late. Four policies: ENGAGE (the bot),
PARK (the bot with the throttle held at 0 - the owner's exploit), JOUST and
PASSIVE (never firing: how long the enemy takes to kill you).

**A discovery about the rule itself.** 26.5 judged the exploit on a band's
pooled numbers. At MID the pooled numbers say parking LOSES (46% lost) -
because the gunship's leading bolts kill a parked ship in seconds - while
against nine other classes parking is as quick as fighting. Pooling let
one class pay for the rest, so the rule is judged per class as well.

**Measured** (24 seeds a cell, 13,632 fights, 7.6 minutes on four cores;
REGULUS-SPEC 26.1.1 has the table): EARLY 158 human seconds against a
45-75 target, MID 222 against 105-210, LATE 92 (SCEPTRE aims itself all
round) against 180-300, END 249 against 240-360. Parking is never punished
from MID on. The human seconds stand on `HUMAN_K` 1.6, a PROVISIONAL
placeholder; the hook that fits it from the owner's F9 recordings
(`ttk --human DIR`) is built and waits for them.

**Tested**: `regulus-ttk` (host, 34 s): the record flies rrship's stat
block, a fight is a function of its seed, the policies do what they say,
and today's AI fails the exploit rule at MID, LATE and END - the red arm
that proves the check can see what it is for.


## Combat by tier, wave A1: a higher tier turns to fight (`RR_SIMVER` 61, `RR_ABI` 165, 2026-12-12)

**The story.** *A higher tier turns to shoot you even while being shot.*
A1 gives every danger tier a record beside the AI profile - its RESOLVE
and its craft: how much punishment before it gives way, how long it holds
a choice, how often it turns back into a fight, how long it lets you sit
still and what it does about it.

**The one decision the numbers made.** 26.3 proposed pressure as damage
>> 2, leaking a point a decision. Worked through, that is twelve points a
second of leak against a FLINT's two-point hits: pressure would never move,
a tier-0 raider would never reach its flee line, and the owner's 17.8.4
runner would be gone by accident. Pressure became plain points leaking
about three a second, so a resolve reads as "damage taken lately" - which
is what the owner's sentence means.

**A property worth keeping.** Today's AI is one row of the table
(`AIT_TODAY`). With the rule off, the reference flies RR_SIMVER 60's fights
input for input, result for result; that is how the change was checked
before a single number was tuned, and it is the check's red arm.

**Measured** (12 seeds a cell): a parked player now LOSES 49% of early
fights (9% before), all of them at MID (46%), 60% late (11%), 43% at END
(4%) - against a SCEPTRE the late fights end too quickly for the answer to
matter, which is A2's to fix with the tier scale. FLT grew 667 bytes and
its slot one KB.

**Tested**: `regulus-ait-exact` - FLT's tick equal to rrsim's on every
tick of fourteen fights across all eight tiers, every rule seen happening
and each of five table fields zeroed in the image parting a flight;
`regulus-ttk`'s green arm; the recordings re-made (four re-seeded, because
their old fights no longer landed the hit their red arms need).


## Combat by tier, wave A2: the tier scale and a first balance (`RR_SIMVER` 62, 2026-12-12)

**The story.** About a minute early, about today's mid-game, harder at the
end. The tier rule - a formula since RR_SIMVER 23 - became a table, first
holding the formula's own numbers (nothing replayed differently) and then
the measured rows: enemies at 40-62% of their hull in the first three
tiers, 110-130% mid, 300-340% in the last columns before REGULUS and 240%
at tier 7, where the end fights' giant hulls already live.

**Measured, against the targets** (human seconds at the provisional
`HUMAN_K`): early fights 158 -> **60** (target 45-75); mid 222 -> **174**
(105-210); late 92 -> **151** (180-300, a miss); the end 249 -> **325**
(240-360). Parking now loses: 37% early, all of them mid, 81% late, and at
the end the parked ship wins 14% where the fighting one wins 92%.

**What the table cannot do, and why it was reported rather than forced.**
One row a tier scales every class alike, and a band's long tail is its
heavy hulls - a frigate is a five-minute fight where a lantern is one -
so MID's and LATE's 90th percentiles stay over. Halving the gap would take
the heavy hulls' own rows (measured: at 75% the tails come inside), which
is a change to the ship table and the owner's to make. LATE's median is
held down by the self-aiming SCEPTRE in the measuring fit and by runners
that escape on a clock the hull does not set. And one runner (a MAGPIE)
is never killed and never gets away. All four are in REGULUS-SPEC 26.10.

**Tested**: `regulus-ttk` (the medians and tails that meet, a red arm with
the old formula), `regulus-ait-exact` (FLT's `fs_tscale` and a red arm),
the recordings re-made and three re-seeded.


## The home's fuel is a flight away (REGULUS-SPEC 27.6.1, 2026-12-12)

The owner, playing: *"every starting station has sold jump fuel, which
means it's just a credit drain on starting credits."* The guarantee
(G-F1) put the home's two units at the very station a NEW RUN docks at,
so the first thing every run did was spend 180 CR without moving.

Three ways to keep the guarantee and move the fuel were on the table: a
second home station, a guaranteed FUEL CACHE, a home mission. The cache
looked natural (it already exists, `NF_JCACHE`) but is QUIET - hidden
until its anchor planet is visited - and can fail to find a place; a
mission is content a galaxy's roll may not load. A station is always
placed and always on the map. The deciding measurement: **every home
system of all 65,535 galaxy seeds has two or three stations**, never one.
So the start station now sells none and every other home station always
stocks `jhome`. The guaranteed amount at the home did not change, so the
repair, the node flags, the lane costs and the system record are byte for
byte what they were - no `GALVER`, no `GENVER`, no recording moved
(`t_regulus_sim` passes unchanged). The guest's cost: STN +13 bytes, NAV a
reordered `fu_stock`.

Measured over galaxies 1-5,000: the nearest selling station is 5.5
subspace units from the start on average (10,234 su; worst 10, a KITE's
tank 30). RESERVE CAN went from 1 unit to 3, because at 1 it skipped the
flight only where the home's cheapest lane costs 1 (84.6%).

## Two segments, and the pool that was already full (REGULUS-SPEC 23.20, 2026-12-14)

The owner wanted missions to repeat less, and had a design: split THE
RUN'S RAM into a mission segment (~55 KB) and an encounter segment
(~25 KB) out of the launch claim's 38 KB of headroom, with mission sets
balanced across the factions on their own region of the disk.

Wave 0 measured before building, and the measurement changed the
question. A run today loads 49.4 missions and 109 encounters on the mean
galaxy - and **252.9 records of THE POOL's 255**. A pool index is a byte
everywhere it is kept, so more RAM could only move records from
encounters to missions: three mission sets would have cost a run 37% of
its encounters. Two smaller surprises: a mission is ~543 bytes packed,
not ~900, so all 78 fit in 43 KB; and the pool spends 139 of its rows on
mission STEPS, which are never placed and lie 16 bytes apart behind their
header anyway. Taking the steps out of the pool (way B) lets a run load
all 78 missions and 119 encounters with ~30 indices to spare, in two disk
reads instead of six. The choice between the ways, the sizes and three
sets versus four is the owner's; nothing was built past the contract
(docs/plans/completed/REGULUS-MSN-SPLIT-PLAN.md).

The owner chose the next morning, and simplified it further than the plan
had: *"If we can fit every mission, then that can become one read - one
set. No rolls on which ones fit - because they all fit."* So there is no
balanced split and no mission roll at all. The build cuts each faction's
group in two - its missions go to a MISSION REGION at the end of the pack,
its encounters stay a group the roll draws - and every run reads the whole
region in one call straight into a 54 KB segment behind the 36 KB home.
Two small tricks carry it: a set's place is always even, so bit 0 of a
pool row's words is free to name the segment, and before the missions are
read the mission segment is empty, so it serves as the encounter read's
staging room (54 KB instead of 13-17 KB), which is why the encounter half
also collapses to one read. Measured over 200 galaxies: every one of the
78 missions in every run (49 before), 140 encounters (109), two reads
(six), for 27 KB of the launch claim and about 30 more sectors on the
disk. NAV grew 270 bytes, STN 71, SCR 45, the spine 91; old saves lose
their open missions once, through the content fence that already existed.

## Pictures (placeholders)

Nothing below exists yet in the repository; each is a slot for a picture
from a later round, to be captured with a deterministic tool and committed
with how it was made.

- **[PICTURE: the cockpit in flight on Hercules, CGA and VGA - three
  captures of the same bad-scene frame]**
- **[PICTURE: the size curve's three tunings - the gunship at 150 m, 1 km
  and 2.5 km]**
- **[PICTURE: the gunship with and without its side faces - the economy
  the owner declined]**
- **[PICTURE: VANCE and KRAG, every frame, at 1x and at the screen's
  aspect]**
- **[PICTURE: the overlay's squares from HIGHDOCK; the jump's streaks; the
  arrival at GORSE]**
- **[PICTURE: the mid-jump sky hop, before and after the right-handed
  re-base]**
- **[PICTURE: the viewfinder with a station turning; the console form; the
  map; the dock screen]**
- **[PICTURE: an explosion and the debris field it leaves]**
