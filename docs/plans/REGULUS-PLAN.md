# REGULUS RUN - the overall plan

**Status: PROPOSED. Nothing here is built.** This is the plan for the whole
game; [REGULUS-COMBAT-PLAN.md](REGULUS-COMBAT-PLAN.md) is the in-depth plan
for the first thing built, space combat and its 3D engine. Both are plans,
not contracts: Wave 0 turns the binding parts into `docs/REGULUS-SPEC.md`
before any code is written.

Every figure in this document is one of three kinds and says which:
**measured** (quoted from a section of SPEC.md or a plan that measured it on
MartyPC's 4.77 MHz 8088), **predicted** (arithmetic from those figures, not
yet run), or **a budget** (a limit we choose and gate).

---

## 1. What the game is

**Regulus Run** is a roguelite space game for the IBM 5150. You fly one ship
from a starting system toward Regulus through a galaxy of systems joined by
lanes. You fight, trade, take missions and outfit the ship, making real
trade-offs between weapons, shields, drive, cargo and range. Then you die.
A run's death earns starting perks, hulls and upgrades that let the next run
get further. A short storyline runs through an otherwise open galaxy.

The layers, outermost first:

| layer | what the player does | first built in |
|---|---|---|
| **Meta** | spends what past runs earned on starting perks, hulls and unlocks | Phase 6 |
| **Galaxy** | picks the next system on a lane map; not every system connects | Phase 3 |
| **System** | a 3D space with limited verticality; aims the Subspace drive at a point of interest and jumps | Phase 2 |
| **Area** | flies near one point of interest: a station, a planet's orbit, a deep-space encounter | Phase 2 |
| **Encounter** | combat with one ship, in front of one backdrop | **Phase 1** |
| **Station** | docks: trade, outfitting and ship design, missions, story | Phase 4 |
| **Surface** (undecided) | a second 3D engine for vehicles or station interiors | Phase 8, if at all |

### 1.1 The five pillars

1. **About 15 frames a second on a 4.77 MHz 8088**, on Hercules and CGA.
   Clear Skies, the closest existing game, measures 3.5 to 8.0 fps on
   Hercules in flight (SPEC.md 88, *measured*). We get the rest by drawing
   far less, not by drawing faster: at most two major objects, no ground or
   sky, no near-plane clipping, and a partial-screen view.
2. **Never out of room.** The program is many segments from the first
   commit, each with a byte budget the build enforces. Growth is a new
   module, never a rescue.
3. **Deterministic simulation.** The same inputs give the same fight on
   every machine and adapter. Recordings, attract demos, regression tests
   and benchmarks all stand on that.
4. **Debuggable by an agent.** A debug module that is not in the first
   segment, a fixed block a host tool can find without symbols, and a
   command mailbox.
5. **No small coordinate box.** Each layer has its own coordinates and
   explicit transitions between layers. Nothing ever needs one large fine
   coordinate.

---

## 2. What the predecessors teach (all measured, all in this tree)

| lesson | source |
|---|---|
| Everything costs about twice what the instruction count says. An `imul` is ~180 cycles, a memory-operand instruction 25-30, and a polygon has a ~5,000-cycle floor before a pixel is written | SPEC.md 88, the closing frame account |
| Frame cost follows the area that changes. Clear Skies' first Hercules build blitted its whole view: 37 ms of blit and 26 ms of fill out of an 83 ms budget | SPEC.md 88 |
| A banked horizon costs 1.7x a level one because sky and ground refill every row. **We have no horizon** | SPEC.md 88 |
| A cull is worth more than a fill; the remaining levers are content (fewer objects, simpler models, shorter ranges) | SPEC.md 88 |
| Lookup tables lost to `imul` three times, because index arithmetic costs as much as the multiply | SPEC.md 88 |
| Clear Skies reached 61,100 of its 61,440 bytes with 340 free; diagnostic builds no longer fitted. *"The next time Clear Skies runs out, the answer is another part - not another address"* | SPEC.md 88 |
| Wire Arena split its renderer into a part at one segment of 52,609 bytes. The split cost +0.96% of a frame; a far call is ~280 cycles; glue for a frame is ~2,100 cycles. Its renderer part later reached 64,066 bytes anyway | docs/plans/completed/WIREARENA-PARTS-PLAN.md |
| Hot arrays stay in the DS of the code that loops over them. Data crosses a segment boundary by being copied once, not by segment overrides in a loop | the same plan |
| Kernel calls, the bracket and callbacks stay in the primary segment | SPEC.md 20.12.5 (binding) |
| A pixel A/B between two runs of Clear Skies is not reproducible (~900 px of noise), because the scene depends on wall-clock tick phase | docs/plans/SKIES-FRAME-PLAN.md |
| isoTron's seeded rules are mirrored by a host simulator and compared after every round | docs/plans/ISOTRON-PLAN.md |
| RealDMG records a save state plus RLE'd buttons per frame, with an end hash that reports "out of step" | apps/realdmg/rwreplay.inc |

Three of these decide the architecture: budgets per segment from day one
(section 4), a simulation that never reads the wall clock (section 6), and a
frame built from very few primitives (the combat plan).

---

## 3. Target machines and tiers

| tier | machine | video | status |
|---|---|---|---|
| **A** | 8088 4.77 MHz, 640KB, kern_big | **Hercules** 720x348 mono | Phase 1, the hardest and the reference |
| **A** | the same | **CGA** 320x200, 4 colours | Phase 1 |
| **A** | the same, VGA or EGA card | **320x200 in 16 colours**, planar (mode 0Dh), page-flipped | Phase 1, if its measurement holds (below); needs kernel item K3a |
| **B** | 286 or better | VGA at VGA resolution, 16 colours | Phase 7; the Phase 1 planar renderer at a wider geometry, and kernel item K3b |
| - | 128KB machine, kern_small | - | **refused at launch, in words.** kern_small has no `FSXF_RATE` (SPEC.md 53.2.2) and a 70.5KB heap |
| **A/B** | kern_mega | as above | shipped and correct from Phase 1 (section 12) |

The owner's 5150 has a Hercules **and** a CGA card. On a two-card machine the
Hercules second page is refused (SPEC.md 53.10: it lives at B8000, the colour
card's address), so **both of that machine's adapters are single-page**.
The design therefore does not depend on page flipping anywhere in Tier A.

**Colour is planned at 16 from the start** (the owner's rule: colour added
later ends up as four colours and a few add-ons). So:

- Every model face carries a **material**, never a colour. Art is authored
  against one master palette of 16 roles, **Regulus-16**.
- `tools/rrtables.py` derives each adapter's inks from that one definition:
  a DAC colour on a VGA, the nearest of the fixed 16 on an EGA, a
  two-colour dither on CGA, a dither level on Hercules. CGA and Hercules
  are *reductions* of the 16-colour game, not the game with colour added.
- Planar 16-colour fill is 8 pixels a byte, the cheapest fill of any
  adapter here, and page flipping replaces the blit. *Predicted*, so it is
  measured in Wave 1 (combat plan, D6). **If it does not hold on an 8088**,
  a VGA or EGA in Tier A runs the CGA renderer with a reprogrammed 4-colour
  palette instead, and 16 colours arrive with Tier B. The content is
  16-colour either way.

Input: keyboard first; the joystick through `apps/os88joy.inc`
(SPEC.md 137) adds a control and never replaces the keys. Sound: the PC
speaker **and AdLib** from Phase 1, with music where the budget allows
(section 5.1).

---

## 4. The segment architecture

This is the part of the plan that exists so that we never write *"it does
not fit"* again.

### 4.1 What the OS gives us

- A package may carry **parts**: separately assembled segments in the same
  `.O88`, loaded eagerly into one claim or lazily on demand
  (SPEC.md 20.12, `apps/os88parts.inc`).
- **Segment 0 owns the identity** (SPEC.md 20.12.5, binding): the entry
  proc, the fullscreen bracket, every kernel call that asks "who is
  calling". Parts are code and data reached by far call.
- A package owns at most `MEM_OWNER_MAX` = 8 heap claims (12 on kern_mega).
  Every lazy part fetched with `op_fetch` is one of them.
- File slots are legal inside the fullscreen bracket (SPEC.md 53.7), so a
  module can be read from disk in the middle of the game.
- One part is at most 65,024 bytes; the eager carve may total 960KB
  (SPEC.md 20.12.11).

### 4.2 The shape: a spine, modules and shared data

```
                       +------------------------------+
   kernel  <---------> |  SPINE  (segment 0, primary) |
   (every OSAPI call)  |  identity, bracket, loop,    |
                       |  module manager, services,   |
                       |  input tap, debug block      |
                       +--+-----+-----+-----+-----+---+
                far call  |     |     |     |     |      (star: modules
                          v     v     v     v     v       never call
                        VID    R3D   FLT   mode   aux     each other)
                                           slot   slot
   shared DATA segments, no code:
     STATE (the run and the meta)   SCENE (sim -> renderer packet)
     COMPOSE (the frame buffer)     TABLES (sine, reciprocals, inks)
     MODELS (ship and station meshes)
```

**The spine** is small and permanent. It holds the package header and
identity, the one fullscreen bracket the whole game runs inside, the frame
loop skeleton, the module manager, the service table, the input sampler with
the recorder's tap, the mode scheduler, and the debug block. **Budget: 12KB
of image plus bss. The build fails at 12KB.** Nothing game-specific goes in
it; if a routine knows what a ship is, it is in the wrong segment.

**A module** is one separately assembled part: code plus the private data
its loops run over. It has a standard header, a table of verbs, and its own
byte budget. Modules are loaded into **slots**.

**A shared data segment** has no code. Its layout is one include
(`apps/regulus/rrabi.inc`) assembled into every module that reads it.

### 4.3 Slots, not claims: memory is granted once

At launch the spine sizes and claims everything through the parts standard's
eager carve: the resident modules, the shared data segments, and one
zero-filled **module arena**. Lazy modules are then read from the `.O88`
into fixed **slots inside the arena** by the spine's own reader. After
launch the game asks the kernel for no memory at all.

What that buys:

- **A refusal is instant and at launch**, before a sector of the parts is
  read (SPEC.md 20.12.3), and never in the middle of a fight.
- `MEM_OWNER_MAX` stops being a design constraint: the game holds one or
  two claims however many modules exist.
- The heap cannot fragment under the game, and the game's memory need is one
  number a test can assert.

**The memory assumption (the owner's): a 640KB machine, about 480KB for
us.** The game's own ceiling is **448KB** (a budget), which leaves room for
the sound and joystick drivers.

Slot classes (sizes are budgets, tuned in one table in the spine - **as
planned; since `RR_ABI` 34 no slot is a budget: each is DERIVED from its
largest occupant at every build, the cache holds only the KEEP modules and
R3D, and REGULUS-SPEC 2 is the current map. The KB below are the plan's**):

| slot | occupants (one at a time) | budget |
|---|---|---|
| **V** | `VID`: mode set, palette, present, panel art, text | 16KB |
| **W1** world sim | `FLT` space flight and combat; later a surface sim | 28KB |
| **W2** world render | `R3D` space renderer; later a surface renderer | 32KB |
| **M1**, later **M2** | `SHL` title and menus, `NAV` subspace, `GAL` galaxy map, `STN` station screens, `OUT` outfitting, `MIS` mission and story engine | 24KB each |
| **S** | `SND`: effects and music sequencer, speaker and AdLib | 12KB |
| **X1** | `DBG` debugger | 16KB |
| **X2** | `REC` recorder, always loaded | 8KB |

Loading a module into an occupied slot calls the occupant's `EXIT` verb
first. A module that outgrows its slot is **split**, and the playbook is
fixed in advance (4.7).

**The module cache.** With this much memory, a lazy module's packed bytes
are kept in RAM after its first read. Swapping a module back in is then a
decompress and no disk access, which matters on a floppy where one
`int 13h` is ~400 ms. The cache is a budgeted region filled on first use.

Phase 1 memory, predicted: spine 12 + slots 136 + STATE 8 + SCENE 2 +
COMPOSE 16 + TABLES 8 + MODELS 16 + module cache 64 = **262KB**. Later
phases add a second mode slot, a data-pack cache for the current system,
and song data, inside the 448KB ceiling.

**This needs one SDK addition** (section 11, K2): the parts standard's
self-read (`apps/os88pself.inc`) expands a lazy row into a claim of its own;
the arena needs the same read expanded into a segment the caller names.

### 4.4 The module ABI

Every module begins:

```
+0   db 'RRM1'            magic
+4   db id                RRM_VID, RRM_R3D, RRM_FLT, ...
+5   db abi               RR_ABI: the spine refuses a mismatch by name
+6   db slot              the slot class it must be loaded into
+7   db nverbs
+8   dw image, bss        bytes; the loader zeroes bss; image+bss <= slot
+12  dw ds_cell           written by the spine: the module's own data segment
+14  dw ctx               offset of the context block the spine fills
+16  dw verb offsets ...  verbs 0-3 are INIT, EXIT, INFO, SELFTEST
```

- **Spine to module**: one routine, `rr_mcall` (module id, verb). It builds
  the far transfer on the stack and loads the module's DS, the way Wire
  Arena's `wa_rcall` does, so nothing is read or written through CS.
- **Module to spine**: a far call through a vector in the module's own
  context block. Services: file read and write, module load requests, tone,
  cosmetic random, trace, panic.
- **Module to kernel: never.** Every `OSAPI_*` call is made by the spine.
  That is SPEC.md 20.12.5's identity rule made total, and it gives the
  recorder, the debugger and kern_mega one choke point.
- **Module to module: never.** The spine sequences them and they meet only
  in shared data. So any module can be absent or replaced, which is what
  lets a second 3D engine take the W slots later.
- **The context block** carries the segments of STATE, SCENE, COMPOSE,
  TABLES and MODELS and the service vector. The spine rewrites every bound
  module's block whenever a segment could have changed.
- **No writes through CS, anywhere, from the first commit.** It costs
  nothing now and is what kern_mega needs (section 12).

### 4.5 The performance rule for boundaries

A far call across a module boundary is ~280 cycles (derived in Wire Arena's
parts plan; its *measured* glue is ~2,100 cycles a frame).
The frame budget at 15 fps is 318,182 cycles. So:

- **At most 16 boundary crossings a frame** (a budget, counted by the debug
  module): about 4,500 cycles, 1.4% of a frame.
- **No boundary inside a loop.** Anything called per vertex, per face, per
  span or per tick-object lives in the module that loops.
- **Shared code is shared as SOURCE**, the way WEAVE and LOOM share
  (WEAVE-SPEC 1.2): a small include assembled into each module that needs
  it. Fixed-point macros, the sine lookup, the small-angle rotation. Tables
  are read from the TABLES segment or included where they are tiny.
- **Hot data lives in the looping module's own DS.** The renderer's vertex
  and edge arrays are private bss of `R3D`. The frame buffer is reached
  through ES by string instructions, which is free.

### 4.6 Budget gates (the mechanism that replaces hope)

`tests/unit/t_regulus_budget.py`, in the fast tier, reads every module's
header out of the build and fails when:

- a module's image plus bss exceeds **90%** of its slot (red);
- the spine exceeds 12KB;
- the arena, the carve or the launch total exceeds its budget;
- a module's `abi` differs from the spine's.

It prints a table with every module's size and percentage on every build,
and warns from **75%**. The table is also written into the How It Was Built
diary at each wave, so growth is visible weeks before a wall.

A debug or probe build of a module is built into the **same slot**. If the
instrumented build does not fit, the gate is red, which is precisely the
failure Clear Skies met with 340 bytes free.

### 4.7 The split playbook

When a module passes 75%, a split is scheduled, in this order:

1. **Data out**: tables and static records move to an asset part.
2. **Cold out**: init, table builders, one-time transitions move to the
   mode-slot module or a `*C` companion loaded only when needed.
3. **By frequency** (SPEC.md 73.14's rule): what runs every frame stays,
   what runs on an event goes.
4. **By subject**: the module becomes two that occupy the slot in turn, or
   a new slot class is added to the table.

No step touches another module, because modules never call each other.

### 4.8 What ships in the file

`REGULUS.O88` holds the spine as the image and every module and core asset
as a part, compressed (`OP_COMP`). **Content that will grow without bound
is not in the `.O88`**: galaxy data, mission and story text, extra ship
models and station art are data packs (`*.RRD`) read through the file API,
so the game can span more than one floppy. Section 13 has the disks.

---

## 5. The frame loop and the modes

One fullscreen bracket (`OSAPI_FSX_RUN`, SPEC.md 53) runs from launch to
quit, title screen included. It asks for `FSXF_RATE` with divisor 32,768, so
the rate hook fires at **36.41 Hz**, exactly twice the system tick, and the
hook does one thing: count periods.

```
frame:
    n = periods since the last frame            (capped at 4: slow, never spiral)
    repeat n times:                             (one SIM TICK each)
        input = sample keys   -- or the recording's next input
        recorder tap, debug tap
        world.TICK(input)                       -> W1
    world.FRAME                                 -> W1 writes the SCENE packet
    render.DRAW (a verb per object)             -> W2 fills COMPOSE, lists dirty rects
    video.PRESENT, video.HUD                    -> V
    debug tap; run queued mode and module requests

    between stages: if a sound tick is owed, sound.SERVICE   -> S
```

A **mode** is a row in the spine's mode table: which module occupies each
slot, and which verbs the loop calls. Space flight, the galaxy map, a station
screen and (later) the surface are rows. A mode change is a queued request
carried out between frames, never from inside a module's own call.

### 5.1 Sound and music

- **Two backends from Phase 1: the PC speaker and AdLib.** The simulation
  raises *sound events* (beam, bolt, shield hit, hull hit, explosion, lock,
  alarm, jump) as flags in the SCENE packet. `SND` turns each into a speaker
  tone table or an FM patch and notes. Sound never feeds the simulation.
- **AdLib** goes through `SOUND.DRV` (SPEC.md 34.12): claim the chip's
  melodic channels, then write register pairs in one batched driver call a
  tick. Gorillas' FM sequencer (`apps/gorillas/grbgm.inc`) and MIDIRack are
  the worked examples. No port is touched directly (SPEC.md 34.1).
- **Music** is a small pattern sequencer in `SND` with song data as assets:
  title and combat tracks in Phase 1 if the budget allows, station and
  travel tracks later. On AdLib, music takes some channels and effects the
  rest. On the speaker there is one voice, so effects win and music plays
  only where there are none (title, menus, stations).
- **Timing.** The rate hook may not call the kernel (SPEC.md 53.2.2), so
  the sequencer is serviced from the frame loop: the spine checks between
  stages whether a sound tick is owed and calls `SND` only then. The
  renderer's work is split into a verb per object so that no gap is longer
  than about 25 ms (a budget). If that jitter is audible, K6 (section 11)
  moves the sequencing into the driver.
- **Cost, predicted**: a driver call is about 2,000 cycles (Clear Skies'
  measured tone call), and music is a handful of calls a second: well under
  1% of the machine.

---

## 6. Determinism, recordings and the reference simulator

### 6.1 The rule

The simulation is a pure function of **(start state, the input word of each
tick)**. It may read STATE, its own tick input and the simulation's own
random generator (a private LCG in STATE, as isoTron's is). It may never
read the frame counter, the wall clock, `OSAPI_RAND`, anything the renderer
produced, or anything measured in pixels. **The simulation works in
normalised view units; only the renderer knows the adapter.** A recording
made on Hercules therefore plays identically on CGA.

Cosmetics (dust positions, explosion sparks, the level-of-detail governor)
use a second generator and never write STATE.

### 6.2 Recordings (`.RRC`)

- A 32-byte head: magic, format, the simulation version `RR_SIMVER`, the
  scenario or seed, the start-state length and sum, the tick count, and the
  final state checksum.
- The start state: the simulation block of STATE.
- A stream of `(hold ticks, input word)` records, and a **checkpoint**
  every 256 ticks carrying a CRC-16 of the simulation block.

Playback verifies each checkpoint, so a divergence is reported at the first
256-tick window where it happens, not at the end. The stream is tiny
(*predicted*: about 12 bytes a second of play), so it is buffered in RAM and
written only at a safe point; a disk write is ~400 ms a call on a floppy.

**The black box is always on, from Phase 1.** Every flight is recorded
from its start, in `REC`'s buffer, at no cost the player can feel. One key
saves the flight so far as `FLIGHTnn.RRC` in the folder the game was
started from, with a dump of the frame on screen beside it. When something
breaks on the owner's machine, the file is the bug report: it replays the
same fight, tick for tick, under the debugger. When the buffer fills, the
recorder takes a fresh start state at a checkpoint and carries on, keeping
the previous segment.

Other uses: attract-mode demos on the title screen (shipped as assets),
regression tests (*replay X must end with checksum Y*) and field
benchmarks.

### 6.3 Locked playback: reproducible frames

Normal playback renders whatever frames the machine has time for. **Locked
playback** renders one frame every N ticks regardless of real time and pins
the level-of-detail governor. Both the simulation and every frame's pixels
are then reproducible, on any host load, so a compose-buffer checksum at
frame K is a golden value and cycles per frame on MartyPC are exact. That
removes the noise Clear Skies' A/B measurements fight.

### 6.4 The reference simulator and renderer (host side)

- `tools/rrsim.py` is the **reference implementation of the simulation
  tick**, in integer Python. The assembly must match it checksum for
  checksum on every recording. Rules are developed and tested on the host in
  milliseconds, and the guest row only proves the two agree.
- `tools/rrrender.py` is the reference for the integer rasteriser: scene
  packet in, compose buffer out, compared byte for byte.

Two independent implementations is the WEAVE precedent
(`tools/weavesim.py`) and isoTron's (`tools/isotronsim.py`).

---

## 7. The debug module (`DBG`, slot X1)

Nothing below is in the spine except the **debug block** and the **taps**.

- **The debug block**: a fixed record at a known offset in the spine,
  magic `RRDB`. It names the segments of STATE, SCENE, COMPOSE and every
  loaded module, the tick and frame counters, the last error, the mode, and
  a command mailbox. A host tool finds it through the package's window and
  needs no symbol map. Budget: 64 bytes.
- **Taps**: at six points in the frame loop, `test byte [rr_dbg], 1` and a
  far call when the module is loaded. Absent, a tap is a not-taken branch.
- **The mailbox**: the host writes a command record; `DBG` executes it at
  the next tap and writes a result. Commands: pause, step N ticks, run to
  tick T, set a STATE field, load a scenario, spawn or replace the enemy,
  pin the camera and both objects' poses, start and stop recording, play a
  recording (normal or locked), pin the level-of-detail bias, dump the
  compose buffer or STATE to a file, report stage timings, quit.
- **A script file** (`REGULUS.DBS`) carries the same commands for a machine
  with no host attached. A run on the real 5150 writes `RRBENCH.TXT`: stage
  times from `apps/os88pit.inc`'s `pit_now`, frames, ticks and checksums.
  That is a field set in docs/FIELD-MACHINES.md's sense.
- **Invariants** checked every tick while loaded: basis vectors near unit
  length, range inside the envelope, no slot over budget, boundary
  crossings within 12.
- **An overlay** in the panel: frames per second, ticks per frame, stage
  milliseconds, the enemy's state.

`DBG` is loaded by a launch parameter (`OSAPI_ARG_TEXT`, a link's
parameter), by the script file's presence, or by a key chord on the title
screen. A player who never asks never loads it.

`tools/rrprobe.py` is the host side: find the block, read state, send
commands, wait on the guest's own tick counter. Suite rows are written on
it, over `tools/os88ui.py` for the launch.

---

## 8. Space without a coordinate box

Each layer has its own coordinates. Nothing converts a fine local position
into a galaxy-wide one, because nothing ever needs to.

| layer | coordinates | you move by |
|---|---|---|
| Galaxy | systems are nodes with a map position; lanes are edges | choosing a lane on the galaxy map |
| System | signed 16-bit x and y, a signed 8-bit scaled z (limited verticality) | the Subspace drive, between any two points |
| Area | an anchor at any system position, plus a local frame around it | sublight flight inside a bubble |
| Encounter | positions **relative to the player, in the player's own frame** | flying |

- **The universe moves around the player.** In an area, every object is
  stored relative to the player's ship in the player's frame. Turning
  rotates those vectors; thrust shifts them along z. The renderer needs no
  camera transform at all, and no coordinate can overflow because nothing
  is far from the origin.
- **An area is an instance, not a place in a list.** A point of interest is
  a *named* anchor. A pirate interdiction halfway through a jump creates an
  area at the interpolated system position. Open space between points is
  simply the area with no local object.
- **The sphere.** Suns, planets and nebulae are direction vectors with an
  angular size, computed from the system's geometry and the player's
  system position. They rotate with the view and never translate.
- **Subspace** (Phase 2, outside combat only): an overlay of squares marks
  each point of interest by projecting its direction. Aim at one and
  engage. The jump moves the system position along the line; the sphere's
  directions and angular sizes are recomputed a few times a second, so
  bodies swing and grow as they are approached and keep their size on
  arrival. The dust becomes streaks.
- **Two major objects on screen at most, and up to four backdrops in an
  area.** One *primary* (the ship you are fighting or approaching) and one
  *backdrop* in view at a time. An area may hold up to four backdrops (a
  sun, a planet, a nebula, a station, a background ship), placed so that no
  two can be on screen together: the sun this way, the nebula off to the
  side, the station at a third angle. The rule is checked on the host for
  authored and generated areas alike: every pair is separated by more than
  the view's circumscribed cone plus both angular sizes, which also makes
  it hold under any roll. At run time "is it on screen" is a few compares
  per body on a vector that is being rotated anyway. A station is a local
  object whose direction can drift as you fly, so an arbiter with
  hysteresis remains as the safety net: it draws one backdrop and shows any
  suppressed body as a few-pixel glare, so nothing pops out of existence.
- **Everything on the sphere is built to turn and roll.** Backdrops are
  discs, offset discs and clusters of discs positioned by direction
  vectors, never bitmaps with a fixed up.
- **Distance is fuzzy on purpose**, and the combat plan (section 5 there)
  is the design: positions keep their true bearing, a locked target's
  apparent size is clamped between a floor and a ceiling, and ships cannot
  overlap. That bounds both the believable range of a fight and the cost of
  drawing it.

---

## 9. The roguelite structure

Planned in detail in Phases 3 to 6; the parts the first phase must not
block:

- **Two kinds of state.** RUN is one run: the ship, its loadout, cargo,
  credits, the galaxy seed and what has happened in it, missions. META
  survives death: unlocked hulls, starting perks, story progress,
  statistics. They are separate blocks of STATE with separate files in
  `SYSTEM/APPDATA` (SPEC.md 19.9).
- **A seeded galaxy.** A run's galaxy is generated from a seed: systems,
  lanes, factions, points of interest, prices. Story beats are placed onto
  the generated graph by a director, with Regulus at the far end.
- **Ship design and outfitting.** A hull has a slot layout, a mass limit
  and a power budget. Modules (weapons, shields, drive, subspace range,
  cargo, sensors, armour) trade against each other. **The loadout never
  reaches the simulation directly**: outfitting derives a fixed
  **ship stat block**, and combat reads only that. The stat block is
  defined in Phase 1 (combat plan, section 6.2), so Phase 4 fills in what
  Phase 1 already consumes.
- **Salvage and towed cargo** (the owner, 2026-12-06; the hooks are
  REGULUS-SPEC 12.10.4). A kill already leaves a debris FIELD in the area
  (`RR_SIMVER` 10) with two rolled bits, has-salvage and has-cargo, and a
  contents handle. Phase 3 adds the RUN block's LOOT RECORDS (what the
  field holds, rolled from the run's generator at the first salvage) and
  the SALVAGE interaction (stop inside the field, Enter, a panel); Phase 4
  adds the CARGO POD (its own area thing, towed behind the ship, its mass
  slowing the ship through the derived stat block, delivered into the hold
  at a dock if there is room; a towed pod crosses a jump, a field does not)
  with the cargo hold and outfitting. The renderer pass of 12.10.7 (a FRAG
  mark, a FIELD record, a pod prop) makes the field cheap to draw.
- **Death** ends the run, shows what it earned, and banks it in META.
- **Factions, trade and missions** live in the `STN`, `MIS` and `GAL`
  modules and in data packs. Missions and story are **data run by a small
  interpreter**, not code, so content does not eat code segments.

---

## 10. Phases

Each phase ends with something playable and is delivered in waves on one
draft PR, by CLAUDE.md's *Building an app or game in waves*.

| phase | delivers | new modules |
|---|---|---|
| **0 Foundations** | the spine, the module ABI, the arena, the build and budget gates, video bring-up on Hercules, CGA, VGA and EGA, the debug block and `rrprobe`, the recording skeleton, kernel items K1, K2 and K3a. Ends with a ship model turning in the view | spine, `VID`, `DBG`, `REC` |
| **1 Combat** | **Skirmish**: pick a ship and an enemy, fight among backdrops, with speaker and AdLib sound and the black box. The combat plan | `R3D`, `FLT`, `SHL`, `SND` |
| **2 Areas and subspace** | a system of points of interest, the subspace overlay and jump, stations as backdrops and a docking stub. Planned in [REGULUS-NAV-PLAN.md](REGULUS-NAV-PLAN.md) | `NAV` |
| **3 Galaxy and the run** ([REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md): system generation first, then the galaxy) | the lane map, the seeded galaxy, the run loop from start to death | `GAL` |
| **4 Stations** | trade, outfitting and ship design, the economy, factions | `STN`, `OUT` |
| **5 Missions and story** | the mission interpreter, events and encounters, the storyline | `MIS` |
| **6 Meta** | perks, unlocks, balance, attract demos, the manual | - |
| **7 Tier B** | VGA resolution on a 286: the planar renderer at a wider geometry | a geometry row, K3b |
| **8 Surface** (undecided) | a second 3D engine in the W slots | `SRF`, `S3D` |

Phase 0 and Phase 1 are planned in the combat plan's waves. Later phases
each get a plan of their own before work starts.

### 10.1 How we work until the merge (the owner's pattern, 2026-12-05)

**Nothing is shipped until the game merges.** Until then:

- No old format, old test or old content is maintained. A recording
  format, a model format or a module ABI that is superseded is deleted, not
  versioned, and whatever depended on it is regenerated or dropped.
- Agents doing the work do **not** write a long-running row for every bug
  they fix. They verify on the host, with the reference tools, and by one
  boot to look. Soaks and emulator rows are not part of an iteration.
- Test work is done by **a separate agent that trails the work by a step or
  two**, so it tests what has settled rather than baking in a prototype.
  The rows named in the combat plan's section 11 are that agent's list, and
  it may drop or reshape any of them as the design moves.
- The fast budget gate (4.6) is the exception: it is the wall this
  architecture exists to avoid, and it runs from the first build.
- The full pass (soak union, `test-full`, the measurements) still happens
  once, before the merge.
- Fable agents take the short, critical pieces (contracts, the spine,
  kernel changes); Opus 5.5 agents take the rest, in parallel where the
  files do not overlap.

---

## 11. Kernel and SDK work (we own it, and resident bytes are still forever)

Nothing here is assumed. Each item is taken only when its need is shown, and
each is weighed by CLAUDE.md's memory rules: bytes, not rungs, and a module
before a resident byte.

| id | item | when | resident cost |
|---|---|---|---|
| **K1** | a host helper that resolves symbols in a package **and its parts** (`tools/os88map.py` covers one assembly; Wire Arena's tests each carry their own copy) | Phase 0 | none (host tool) |
| **K2** | the parts standard's self-read into a caller's segment, for the arena (4.3) | Phase 0 | none (package code) |
| **K3a** | 16 colours in Tier A: `OSAPI_FSX_PAGE` accepts `FSXM_VGA0D` (today it flips Mode X and Hercules only, SPEC.md 53.10), and the EGA is offered that mode (SPEC.md 53.4 calls it a safe later addition) | Phase 0 | to be measured; VGA and EGA code goes in `.vga` behind its run-time door (SPEC.md 2.10.9); nothing on kern_small, which has no ids 5-8 |
| **K3b** | Tier B: a two-page 640-wide 16-colour mode | Phase 7 | to be measured, as K3a |
| **K4** | kern_mega: reading our own `.O88` and writing a recording from inside a real-mode bracket (SPEC.md 53.2.3's list is read-only streams) | Phase 0 decides, section 12 | to be measured |
| **K5** | a floppy-only machine with the program disk out when a module is wanted: the spine's own "insert the Regulus disk" and retry | Phase 2 | none expected |
| **K6** | music sequenced inside `SOUND.DRV` from a queued score, if frame-loop servicing jitters audibly (5.1) | only if heard | none resident: driver code |

---

## 12. kern_mega

kern_mega is a shipped kernel and the design includes it.

- The bracket asks for `FSXF_REAL` (SPEC.md 53.2.3), so on kern_mega it
  normally runs in real mode, through `apps/os88real.inc`.
- Where real mode cannot be had the same bracket runs in protected mode, so
  the game must be correct there too: every segment word is a selector, a
  module's code is far-called through its code selector (`op_cseg`,
  SPEC.md 20.12.13), sub-segments inside the arena come from
  `OSAPI_MEM_SUBSEG` or `OSAPI_SEG`, and nothing is written through CS.
- Module loads and recording writes inside a real-mode bracket are the open
  question (K4). Phase 0 reads SPEC.md 53.2.3 in full and settles it before
  the module manager is written. The fallback that always works is the
  protected-mode bracket.
- kern_mega's rows are named beside kern_big's in every wave.

---

## 13. Disks and shipping

- **Regulus Run lives on a disk of its own, permanently.** It will be too
  big for a games disk. `make regulusdisk` builds `REGULUS.O88` and its
  data packs in all four geometries. At 360KB it is expected to become a
  set: a program disk, then data disks as content grows. Data packs exist
  so that the set can grow without the program file growing.
- It stays an on-demand target until Phase 1 is playable; then the owner
  decides whether it joins `$(SHIPIMGS)` the way WIN16's and ARCADE's own
  disks did. Until then, a commit that changes the game sends its disk
  images with the usual set (fork rule 3's "the disk the work ships on").
- It is left off kern_small's disks.
- **A hard disk is the comfortable way to play.** On floppy the program
  disk stays in the drive. The module cache (4.3) means a module is read
  from disk once; loads are still placed where a pause is natural: the
  jump, docking, opening the map.
- Saves and META go in `SYSTEM/APPDATA` through `apps/os88data.inc`. A
  flight the player saves goes beside the game, where it is easy to find
  and send.

---

## 14. Documents and tools this plan creates

| | |
|---|---|
| `docs/REGULUS-SPEC.md` | the binding contract, outside SPEC.md on the C64 and WEAVE precedent; SPEC.md gets a short section pointing at it |
| [`docs/HOW-REGULUS-WAS-BUILT.md`](../HOW-REGULUS-WAS-BUILT.md) | the diary, kept as the work happens |
| `apps/regulus/` | `regulus.asm` (spine), one directory entry per module, `rrabi.inc` |
| `tools/rrsim.py`, `tools/rrrender.py` | the reference simulation and rasteriser |
| `tools/rrmodel.py` | the model compiler and validator |
| `tools/rrtables.py` | sine, reciprocal, range and ink tables |
| `tools/rrprobe.py` | the host side of the debug block |
| `tests/regulus/` | recordings, golden checksums, scenario files |

---

## 15. Risks

| risk | answer |
|---|---|
| 15 fps is not reached on Hercules | the levers are data, not code: the apparent-size ceiling, the view size, level-of-detail thresholds, face budgets. The combat plan names them and measures early |
| the spine grows | a 12KB hard gate, and the rule that it knows nothing about the game |
| a module load on a floppy feels slow | loads happen at natural pauses; slots keep the common set resident |
| the arena wastes memory | the owner's assumption is 480KB for us; the Phase 1 total is 262KB, and what the arena buys is no mid-game refusal |
| 16 colours cost too much on an 8088 | D6 measures the planar renderer in Wave 1; the fallback is the CGA renderer with a better palette, and the content stays 16-colour |
| roll costs the tick budget | a third rotation only on ticks that roll; low-priority vectors rotate on alternate ticks; D4 measures it |
| weak perspective looks flat on a large station close up | a true-perspective path is a reserved story; stations keep a larger minimum range |
| kern_mega's real-mode bracket cannot load modules | the protected-mode bracket is the fallback; settled in Phase 0 |
| the plan is too big | every phase is playable alone, and Phase 1 is a complete small game |

---

## 16. Decided by the owner (2026-12-05)

| question | answer | where it landed |
|---|---|---|
| Roll | wanted, if it does not tank performance | in the design; measured by D4 (combat plan 6.1) |
| Colour in Tier A | 16 colours if performance allows, and **planned at 16 from the start** either way | section 3; combat plan 3 and D6; kernel item K3a |
| Memory | assume 640KB with about 480KB for us; arenas or claims as suits | the arena stays, ceiling 448KB, plus a module cache (4.3) |
| Disk | its own disk, permanently | section 13 |
| Recordings for the player | early, so a broken fight can be recorded and sent | the always-on black box, Phase 1 (6.2) |
| Backdrops | several per area, at most four, never two on screen | section 8; combat plan 4.11 |
| Sound | AdLib as well as the speaker; music if the budget allows | section 5.1; combat plan 7 |
| Kernel | ours to change when the game needs it | section 11 |
