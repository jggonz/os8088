# Floppy Flipper - the plan

**Status: done (2026-12-24, the first release). Closed; nothing in it is a commitment.**
What the game does is [FLIPPER-SPEC](../../FLIPPER-SPEC.md), how it went is
[HOW-FLIPPER-WAS-BUILT.md](../../HOW-FLIPPER-WAS-BUILT.md), what is still open is
[FLOPPY-FLIPPER-NEXT.md](../FLOPPY-FLIPPER-NEXT.md).

| landed | FLIPPER-SPEC |
|---|---|
| three tables, each a file of its own with its own code: Event Horizon, 640K, ESCAPEMENT | 12 to 62 and 94; 70 to 88; 110 to 116 |
| VGA, CGA and Hercules from one package, half refresh on a 4.77 MHz machine and every refresh where the machine can | 2, 8, 99, 101 |
| the wheel and the props, the palette's animation, the displays and their clips, music and sound | 16, 19, 28, 32, 54, 55, 82, 86, 111 |
| the window, attract, help, three best scores a table with initials, options, tables from another disk | 57, 64, 66, 85.5, 95 |
| the browser page | 96 |

| did not land | why |
|---|---|
| W9, an EGA arm of its own | not begun. An EGA plays the CGA's picture (97.6) |
| the other tables of 16.2 (deep sea, carnival) and the designs not chosen | the first release is three tables; a surf table is proposed ([FLOPPY-FLIPPER-SURF.md](../FLOPPY-FLIPPER-SURF.md)) |
| the compiled rules script (1, 14) | decided against: a table's rules are code in its file (85) |
| demos, several players, a game on the display | the owner's no for this release (17) |
| a real 5150, a real 6845, a real EGA | never run |

The sections below are the plan as it
was argued, with what was measured on the way; a decision changed later says so
in its place.
Written 2026-12-21 on branch `floppy-flipper`, cut from `elendilon` at
`f6502fa28`; the owner's answers of 2026-12-22 are folded in.

Floppy Flipper is a pinball game for the 4.77 MHz 8088: tables that scroll
vertically, a wheel of animated props, an LED display built into the table, and
a ball that reads as rolling at any speed. The first table is **Event
Horizon**, an original black-hole and deep-space table (the general idea, not
any film or book).

**How to read the numbers.** Every figure here is one of two kinds, and each is
marked:

- **[measured]** - taken on MartyPC at 4.77 MHz by an earlier game, with its
  source named. None was taken for this game.
- **VGA figures are floors.** MartyPC's VGA charges no ISA wait states and
  its machine list calls the XT with a VGA "a correctness instrument, never a
  timing one"; the field machines have no VGA. A VGA cost measured there is
  the least it can be, and the VGA arm's speed on a real 4.77 MHz machine
  stays a prediction until someone runs it on one. CGA and Hercules costs are
  real.
- **[estimate]** - arithmetic from those figures. The owner's standing
  observation applies: first estimates run generous, and a pinball table has
  more moving parts, packed closer, than anything Bonanza drew. Section 18
  lists the probes that turn each estimate into a measurement before a design
  depends on it.

**Bounce Bonanza is not on this branch.** Its source (`apps/bonanza/`), its
contract (section 148 of SPEC.md there) and its plans
(`docs/plans/BOUNCE-BONANZA-*.md`) live on the `bounce-bonanza` branch. Reuse
means copying from that branch, and every Bonanza reference below is to it.

## 1. What the owner has decided

| subject | decision |
|---|---|
| name, branch | Floppy Flipper, on `floppy-flipper` |
| frame rate | smooth and locked. Budget everything against half the refresh rate; a ball drawn at the full refresh rate is adopted only if it measurably leaves room for the display and props |
| VGA | 320x200 in 256 colours, with palette animation as the main way props move, including "extra" ambient animation the other cards may not afford |
| CGA | 320x200, four colours, as a REDUCTION of the VGA art - four colours are never the master |
| Hercules | supported, as a reduction, on a centred 640-pixel field (the cheaper art and sprites) |
| EGA | gets an arm of its own, checked on 86Box |
| camera | targets an area from where the ball is and where it is going; follows the ball only when it is moving fast enough. It never tracks the ball one-to-one |
| ball | a recognisable pattern (a globe of Earth is the example), not repeating dots. Prototype the candidates and price them before choosing |
| LED display | 64x32 dots, two per table, part of the table so it scrolls with it; a very small number of video clips per table. The two are never on screen together - the game cannot afford to draw both - and each is set into the table's art. WHERE: the owner prefers a glass panel in the floor that the ball rolls over - it feels part of the table and leaves more playfield - over a band at the table's edge. Glass is the working design; both are still prototyped, and the edge band is the fallback if a glass display measures too dear. A display may sit anywhere on the floor with its left edge on a multiple of 8 pixels. **Event Horizon's are 64x24 dots** (decided 2026-12-22). Lighting only every other line of a dot row also looks fine to the owner, as an art choice, and is the first thing to reach for if drawing rows costs too much |
| reuse | port proven routines from past code, with their optimisations, rather than rewriting: what is rewritten has to be optimised again. A routine that performs much worse than expected was probably written differently from its ancestor |
| the ball | Event Horizon's is the probe (section 7.4). Blur frames vary from frame to frame, so the blur looks alive |
| locks | a table's goal may be to lock three balls and then release them one at a time; there is still one live ball |
| art | decently complex: a table is scrolled, so what its pixels are does not change a frame's cost |
| browser build | a browser-playable build, kept working through development, and a candidate for the website later |
| table rules | a compiled script, run by the guest, the host model and the browser build |
| the tables | Event Horizon, then retro computing (certain), deep sea, carnival, and clockwork if its gears can be animated well (16.2 says they can) |
| multiball | not expected. Locked balls and balls in reserve are shown, and are not live balls |
| tables | about five, more or fewer by size, each a sidecar file; loads and disk swaps happen between games, so one disk is not a requirement |
| shell | an attract screen, and a WINDOWED settings and table-select menu, planned from the start |
| parts | multiple parts and segments from the first commit |
| order of work | concept art and table planning BEFORE a prototype: what a prototype settles by accident costs more to change later |

## 2. What we take, and what we leave

### 2.1 From Bounce Bonanza

Take (all on `bounce-bonanza`):

- **Scrolling by CRTC start address, with no copy** (`bzvideo.inc`: `bz_row`,
  `bz_flip`, `bz_boxc`, `bz_boxw`; `bzvga.asm` for the latch order). Bonanza
  scrolls both axes and races the beam for entering columns. A vertical-only
  table drops the column race entirely.
- **The wheel** (`bzwheel.inc`): a deadline scheduler for small animated
  rectangles ("lanes"), paid for out of idle time measured before retrace.
  Its best idea: **the background model always holds the pose currently
  drawn**, so entering rows, ball erase and occlusion need no special case.
- **Collision uses the true pose, never the drawn one**, and a pose change that
  decides a collision is must-draw.
- The retrace-paced loop, `bz_clk_sample`, and one HELD frame divisor.
- The sound sequencer (`bzsound.inc`, `tools/bbmusic.py`).
- The instruments: `tools/bzprof.py` (sampling profiler), `tests/vgaprobe`, and
  the pattern of a host model tested step for step against the guest.
- Load-time code as a part that is dropped after loading (`BZLOAD`).

Leave:

- **Its art pipeline.** CGA's four colours were the master and the VGA arm
  converted CGA art at load. That is the outcome the owner has ruled out.
- **Its physics.** A heightfield of axis-aligned cell edges, no sub-steps, and
  no tunnelling only because speed is capped at 1.5 units a step. Pinball
  needs arbitrary angles and real speed.
- **Its ball texture.** Section 7 is why.
- **A second box.** Bonanza measured a second composed box at +15-17k clk on
  CGA [measured: Bonanza plan, T12] and could not fit a second ball or a ghost.

### 2.2 Other worked examples on this branch

| need | example |
|---|---|
| vertical start-address scroll, VGA and CGA | `apps/1942` (SPEC.md 101.1) |
| start-address scroll on all three cards, sprites composed in RAM boxes | `apps/excitebike` (SPEC.md 102.1) |
| windowed title, settings page, then a fullscreen bracket | Clear Skies, `apps/skies/skies.asm` (SPEC.md 88.13) |
| windowed setup with standard controls, fetch a part, then play | Wire Arena, `apps/wirearena/wasetup.inc` |
| a spine, separately assembled modules, derived segment sizes | Regulus Run, `docs/REGULUS-SPEC.md` |
| a decoder that takes a surface segment and an origin | the Video Player's `vd_native`, `apps/video/vdec.inc` (SPEC.md 98.1.3) |
| settings and scores in `SYSTEM\APPDATA` | `apps/os88data.inc` (SPEC.md 19.9.1); `apps/tank/tkhs.inc`, `apps/skies/csset.inc` |

### 2.3 Port, do not rewrite

The owner's rule for the code: bring over as many optimisations and lessons
from past code as make sense, because a routine that is rewritten has to be
optimised again, and something that performs much worse than expected usually
does so because it was written differently.

- **Every hot routine names its ancestor**: the routine it was ported from,
  the file, and the cost that ancestor measured. The inventory is
  [FLOPPY-FLIPPER-REUSE.md](FLOPPY-FLIPPER-REUSE.md).
- **A port keeps the ancestor's shape** - its loop structure, its register
  use, its order against the beam - and changes only what this game's data
  forces. The change is written down beside it.
- **The ancestor's figure is the bar.** A ported routine that measures much
  worse is a defect, and the first step is a diff against the ancestor, not a
  redesign.
- **Where nothing exists to port** (the palette wheel, the dot writer, the
  point-against-map physics), the routine is written against the measured
  primitives in PERFORMANCE.md and priced by a probe before a design leans on
  it.

### 2.4 No kernel change

SPEC.md 53.7: *"Inside a foreign mode the video hardware is otherwise the
app's: the 6845/CRTC, sequencer, graphics controller, attribute controller and
DAC ports may all be programmed directly, and the exit mode set reprograms
everything they touch."* Start-address scrolling, the unchained 256-colour mode
and palette animation are therefore the package's own, as they are in the four
games that already scroll. Still forbidden: PIT channel 0, the sound ports, and
`int 10h` mode sets outside `OSAPI_FSX_MODE`.

## 3. Machines and modes

| | VGA | CGA | Hercules |
|---|---|---|---|
| mode | 320x200, 256 colours, unchained (`FSXM_MODEX`, then the 400-line timing written back, as the Video Player does) | `FSXM_CGA320`, 4 colours | `FSXM_HERC`, a centred 640-pixel field (section 4) |
| refresh | 70 Hz | 60 Hz | 50 Hz |
| paced frame (section 6) | 35 fps | 30 fps | 25 fps |
| where the table lives | VRAM, whole | RAM; rows streamed into an 8KB-per-bank ring | RAM; rows streamed into the ring |
| scroll step by start address | 1 line | 2 lines | 4 lines |
| fine scroll | not needed | R5, if the probe passes (5.3) | R5, if the probe passes |
| prop animation | mostly palette | pixels, through the wheel | pixels, through the wheel |

- **Unchained 320x200x256** is chosen over 320x240 (Mode X) for three reasons:
  the table and the CGA share one pixel grid, so the CGA art is a colour
  reduction with no resampling; a three-screen table leaves more spare VRAM;
  and it needs only the start address - no address wrap, no pixel pan, no
  split screen, which are the features Bonanza found unreliable on some cards.
  Chained mode 13h itself has 200 lines of VRAM and nowhere to scroll.
- **Refused, with a sentence saying why:** `kern_small` (no VGA modes, no
  `OSAPI_KEY_MAP`), and MCGA (no start address, SPEC.md 39.35.4).
- **EGA gets an arm of its own** (the owner's decision), built as a late wave
  after the three cards above work. It is `FSXM_VGA0D`, 320x200 in the EGA's
  sixteen fixed colours, on the same pixel grid as VGA and CGA.
  - An EGA has no DAC and its registers are write-only (SPEC.md 53.4), so
    there is no palette animation of the VGA kind: props are pixels, copied
    from an off-screen sheet with the latches, which is fast on this card.
  - What os8088 calls an EGA has 128KB or more, so 32KB a plane and 800 lines
    of 320: a 600-line table lives whole in VRAM with 200 lines to spare.
  - It costs a fourth art kit per table on disk and a fourth renderer.
  - MartyPC models no EGA. The arm is checked on 86Box (`vm/xt-ega`) and its
    timing is therefore unmeasured.
  - Until that wave, an EGA machine runs the CGA arm if probe P10 shows the
    CGA ring behaves there, and is refused with the reason otherwise.
- **kern_mega is a shipped kernel** and its work is part of each wave: no
  write through CS, no segment arithmetic (derive with `OSAPI_SEG`), segments
  re-asked after anything that can move a claim (SPEC.md 66), and mega-only
  code under `PKG_MEGA` (SPEC.md 20.18).

## 4. The world

- **World units are VGA and CGA pixels.** A table is 320 wide and up to about
  700 lines tall; three screens (600 lines) is the standard size.
- **VRAM arithmetic (VGA).** Unchained, a 320-pixel line is 80 addresses and a
  plane holds 65,536, so 819 lines. A 600-line table leaves **219 lines** for
  the prop sheet and the ball's save-under. There is no room for a second copy
  of the table.
- **A pixel is not square.** A 320x200 screen fills a 4:3 tube, so a pixel is
  1.2 times as tall as it is wide. A round ball 16 pixels wide is about 13
  lines tall, and every circle in the art is an ellipse in pixels. Physics
  therefore runs in square units, and a position is scaled to lines when it
  is drawn and when the map is read; the build tool grows walls by the ball's
  true (elliptical) footprint. A 600-line table is 320 by 720 in square units,
  1 : 2.25, close to a real playfield's 1 : 2.07.
- **Hercules scales.** One world line is 1.74 Hercules lines (348/200) if the
  field uses all 348 lines, but a 640-pixel field is only eight ninths of the
  screen's width, so that would draw every circle 12% too tall. Keeping
  shapes true means using eight ninths of the height too: about 312 lines (78
  rows of 4), 1.56 lines per world line, with 18 blank lines above and below.
  Question 1 in section 20.
  Horizontally one world pixel is exactly two Hercules pixels: a centred
  640-pixel field with 40 black pixels each side (the owner's choice). Four
  world pixels are one byte on all three cards, so the ball is 4 bytes wide
  and a 4-pixel display dot is one byte everywhere.
- Whether the Hercules CRTC is reprogrammed to a 640-pixel window (80-byte
  ring rows) or the borders are streamed with each row (90-byte rows) is probe
  P5's to settle. The ring reuses memory across rows, so a border that is
  simply never written does not stay black.
- **The master art is larger than any card's** (section 9.4), so Hercules is a
  reduction too rather than an enlargement.
- Position is fixed point with at least 8 fraction bits; the contract pins the
  format before any code.

## 5. Scrolling and the camera

### 5.1 Mechanism

- **VGA:** the whole table is in VRAM. Scrolling is two CRTC writes. Maximum
  start is 400 lines x 80 = 32,000, so nothing wraps.
- **CGA and Hercules:** VRAM is a ring of 8,192 bytes per bank, of which the
  window uses 8,000 (CGA) or 7,830 (Hercules). The table image is in RAM;
  each scroll step writes the entering rows into the slack and then moves the
  start address. Order, from Bonanza: entering rows first, then retrace and the
  start address, then boxes in raster order.
- **The CGA's slack holds two entering rows; two more go in after vertical
  sync begins,** over rows the finished frame no longer needs. Measured: 8
  lines a frame with every one of 120 consecutive frames correct against the
  picture (`docs/reports/FLIPPER-PROBE-CGA-SLACK-2026-12-22.md`). (**Later the
  CGA went to 192 lines** with the DEAD ZONE camera, 6.2.11, and the owner
  played it: "192 lines is fine".) So the CGA keeps all 200 lines, and the camera can cross the table in under a second.
  The owner asked for this in place of cutting the view to 192 lines.
- A CGA row pair measured 6.3k clk in Bonanza's block-map engine
  [measured: Bonanza plan]. From a flat RAM image it should be less
  (`rep movsw` to CGA VRAM is 18 clk a byte [measured: video player bench]),
  about 2.9k for 160 bytes [estimate].
- **The ball and every prop are drawn at world addresses**, so a camera move
  costs no sprite work.

### 5.2 The camera

Bonanza's finding, which the owner restated: a camera that tracks the ball
moves in stuttery steps on the cards with coarse scroll steps. Its accepted
rule was *"rest, or move fast; never trickle"*, and its lesson was that
smoothness is *"consistent timing and amount of pixels"*, not few pixels.

- Each table authors a small set of **framings** (rest positions): the flipper
  zone, the middle, the top, and any the table needs.
- Each frame the camera looks at the ball's position and velocity, predicts
  where it will be a short time ahead, and picks the framing that contains it.
- A move between framings runs in whole scroll steps at one of a few fixed
  speeds, eased only by switching between those speeds.
- **Follow mode** engages only above a speed threshold, and matches the
  nearest fixed speed rather than the ball's exact speed.
- The flipper zone is sticky: while the ball is in the bottom third and
  slow, the camera rests there.
- **When the ball is held** (a capture, a lock, a scoop, the video mode), the
  camera may leave it and frame a display for the scene, and be back before
  the ball is released.
  - **The owner's rule (2026-12-22):** if no display is in view when the ball
    is held and a clip plays, the screen scrolls to the nearest display that
    makes sense. It does not have to go to a framing's top or bottom: far
    enough that the display is in view is enough. A display already in view
    means no scroll.
  - **A wormhole** holds the ball at one end and lets it out of the other,
    so the display that makes sense is the one by the EXIT: the camera goes
    there while the clip runs (the display's picture is the same on both
    panels) and is there when the ball comes out.
  - **Shown means with its frame (the owner, 2026-12-22):** the view goes
    far enough to have the display's art in view plus a line or two, not
    only its dots. At the dots' edge the panel "looks cut off even though it
    isn't". The rule counts 6 lines above and below the dots: the frame's 4
    and two more.
  - **The rule in full** is `../floppy-flipper/sim/CLIPS-RULE.md`: which event
    asks for which clip, which wins, when a clip starts and stops, and the
    camera's target line as a formula. The browser build does it and its
    check holds it to it; the engine ports it line for line. Measured on
    the page: at worst 5 game frames of a hole's clip, 6 of a wormhole's and
    9 of a lock's are shown with no display whole in view, all while the
    camera is moving; a clip begun in a timed hold always reaches its last
    frame.
  - **Three choices made there, for the owner to judge**: the `tilt` clip
    waits for the drain (a ball that tilts is still moving); a lock's clip
    plays by the hole and the camera leaves for the plunger with a second
    of the hold left, so `launch` plays on the lower display; a message's
    three seconds do not run while a clip covers it.
- Because a move is a constant amount per frame, the ball's on-screen motion
  stays even while the camera moves.

**The owner chose the DEAD ZONE camera (2026-12-22)** after playing five in
the browser build: the view stays still while the ball is in the middle half
of the screen and moves, at a speed that follows the ball's, only when the
ball leaves it. In the owner's words the target is not the least camera
movement but what feels natural, and of the five this was best "so far". It
replaces the goal-and-framing camera the engine first ported; the points
above about whole-step speeds, no reversal and held balls still bind it.
`../floppy-flipper/sim/CAMERA.md` is the rule line for line. Two things were
added so it never loses the ball: a ball faster than the camera and about to
leave the view is chased at 24 lines a frame, and with no ball in play the
view goes at that speed to where the ball will next appear. The other four
cameras stay in the browser build for comparison.

It is in the engine from the eleventh milestone (6.2.11), with speeds set
per card, and CGA shows 192 of its 200 lines so that its view can keep up
(the owner played it: "192 lines is fine").

### 5.3 Fine scroll by R5 (vertical total adjust)

The owner found this. 6845 register R5 adds scan lines at the end of the
frame, which delays the next frame's picture relative to vertical sync, so the
picture moves down by that many lines. Stepping R5 through one row's height
and then moving the start address by a row gives 1-line scrolling for one
register write and no pixel work.

- It applies to **both** 6845 cards. Hercules rows are 4 lines (R5 nominally
  2 of a 370-line frame); CGA rows are 2 lines (R5 nominally 6 of 262).
- MartyPC's 6845 model has the adjust counter, both its CGA and its Hercules
  device use it, and both place the picture relative to sync (read from the
  source at the pinned commit; not run).
- **Costs:** the whole picture, edges included, moves by up to 3 lines on
  Hercules and 1 on CGA, so the top and bottom edges wobble while scrolling,
  and the refresh period changes by under 1%.
- **Risks:** Hercules clones with integrated chipsets may ignore R5.
- **Field, 2026-12-22, the owner's 286 with a PVGA1A:** the probe's CGA mode
  scrolled correctly with fine scroll on and off, so a VGA card asked to be a
  CGA honours R5. A real CGA and a real Hercules on the 5150 are still to
  run; the owner's two Hercules cards are both Hercules's own, so no clone
  will be tried.
- **Standing:** an enhancement behind a setting. Section 5.2 must be good
  without it. Probe P2 found it exact on MartyPC for both cards (one scan
  line a frame); a field run on a real monitor decides whether it ships on by
  default.

## 6. The frame

### 6.1 Pacing

- The loop is paced by retrace and holds **one divisor**: half the refresh
  rate, so 35, 30 and 25 fps. It never alternates between divisors.
- **Physics steps are locked to the refresh**, a fixed number per displayed
  frame, never caught up from a clock. Bonanza stepped from PIT sub-ticks, so
  frames carried one step or two, and the planned interpolation was never
  built.
- Each card's step constants (gravity, flipper speed, limits) are scaled to its
  step length by the build tool. **Consequence:** trajectories differ slightly
  between cards. Replays, demos and the host model are per card.
- A frame that runs long slows the game for that frame. It does not skip.

### 6.2 Budget

One refresh is 68.1k clk on VGA, 79.6k on CGA and 94.0k on Hercules, so a
paced frame is about 136k, 159k and 188k.

What Bonanza's play frame cost on CGA, running at the refresh rate
[measured: Bonanza plan, MILL and PEAK]:

| part | clk a frame |
|---|---|
| physics step with its callees | about 10k |
| sound | 3.5k (speaker 3.3k average, 13.4k worst; AdLib 6.4k average, 29.9k worst) |
| prop walk | 1.8-2.6k |
| camera | 1.8k |
| compose and box writes | 15-18k, then 8-9k |
| entering rows | about 6.3k a row pair |
| idle left in one refresh | about 32k |

So Bonanza had about 32k of one refresh left over with one ball and its props.
That is the honest starting point for the owner's doubt about a refresh-rate
ball.

Floppy Flipper's frame, at half refresh [estimate, every row]:

| part | VGA | CGA | notes |
|---|---|---|---|
| physics, 2-4 steps | 4-8k | 4-8k | a point against a map (section 8) must come in far under Bonanza's 10k a step |
| ball erase and draw | 10-17k | 12-20k | low end pre-rendered frames, high end live texture (section 7.3) |
| camera and entering rows | 1k | 4-12k | |
| flippers, both changing pose | 11k | 18k | must-draw |
| palette writes | 2-5k | none | |
| sound | 3.5-6.5k | 3.5-6.5k | |
| keys, loop, clock | 3k | 3k | |
| **subtotal** | **35-52k** | **45-68k** | |
| left for props and the display | 85-100k | 90-115k | of 136k / 159k |

### 6.2.1 Measured: the engine's first milestone

`apps/flipper/` exists as a package with its parts, its table file and its
contract (`docs/FLIPPER-SPEC.md`), and was measured on MartyPC by
`tests/flipper/ffe1.py`: the table scrolled under the camera, the ball drawn
along a scripted path, 378 frames a run. Clocks a frame, mean / worst. **VGA
figures are floors.** There is no physics, wheel, display or sound in these
frames; "path and pole" stands where the physics will.

| | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| keys | 1.8k / 4.5k | same | 1.8k / 1.8k | 1.8k / 4.5k | 1.8k / 4.5k | same |
| path and pole | 5.7k / 8.3k | 11.1k / 15.1k | same | same | same | same |
| camera | 1.6k / 4.6k | 3.0k / 6.2k | 1.6k / 4.4k | 2.9k / 5.9k | 1.5k / 3.7k | 2.9k / 5.8k |
| entering rows | none | none | 5.1k / 22.1k | 6.7k / 38.6k | 9.4k / 76.3k | 11.2k / 87.6k |
| ball: compose | 21.4k / 28.0k | 39.5k / 45.6k | 9.2k / 16.1k | 21.4k / 26.2k | 15.8k / 21.5k | 29.2k / 36.4k |
| ball: write | 3.3k / 8.1k | 5.2k / 8.3k | 3.5k / 11.3k | 7.8k / 14.2k | 6.5k / 12.4k | 11.2k / 18.8k |
| palette | 3.1k / 5.9k | 3.1k / 4.8k | none | none | none | none |
| **idle, mean / least** | **90.9k / 80.5k** | **68.7k / 56.0k** | **130.6k / 108.9k** | **104.5k / 68.1k** | **145.1k / 66.7k** | **117.1k / 31.3k** |
| the frame | 136.2k | | 159.3k | | 187.7k | |

"Half" draws the ball once a frame; "every" draws it at each refresh. No run
missed a retrace, and 1,912 finished frames were checked against the picture
with no wrong pixel.

What it says:

- **With the ball every refresh there is room left on every card - on the
  worst frame 56k clocks on VGA (a floor), 68k on CGA and 31k on Hercules** -
  but that room has to hold everything not built yet: the real physics, both
  flippers changing pose (11-18k), the display (up to about 27k a frame in a
  clip) and sound (3.5-6.5k). On Hercules' worst frame it will not all fit.
  The owner's caution stands, and the setting stays.
- **The ports held their ancestors' figures or beat them:** a CGA entering
  row 4.2k clk (Bonanza 6.9k), the row that crosses the ring's end about 7k
  (the probe's lazy way 27k), a Hercules row 8.0k (11.2k), the CGA box write
  3.5k (4.1k), the CGA compose 9.2k (11.5k), a palette colour 114.
- **The two pieces with no ancestor are the dear ones:** the VGA's compose in
  spare VRAM, 21k at the floor against the 10-17k estimated, and the ball's
  pole arithmetic, twelve multiplies and 5.7k. Both are candidates for a
  pass of their own.
- **Loading:** 11.8 s on VGA from Enter to the first frame (7.9 s of it
  reading, 2.4 s unpacking), 6.3 s on CGA, 9.1 s on Hercules. The floppy
  delivered about 12.5KB a second.
- **On CGA at half refresh the camera tops out at 8 lines an image,** so a
  ball climbing 20 pixels a frame outruns the view. The start address has to
  change at every refresh for the fastest shots.

What the engine found wrong in the plan, the reuse inventory or the probes:

1. On VGA the retrace bit is high for only 303 clocks; Bonanza's sampled spin
   missed one rise in seven. VGA waits on "not displaying" instead.
2. The start address is written BEFORE the wait, outside any retrace - as the
   reuse inventory says, and not as the engine's brief said.
3. CGA rows written after the sync must go before the ball's box, or they
   overwrite its lines.
4. Nine Hercules rows cost 72k, so one image's work can pass a retrace; a
   half-refresh frame is presented at the second rise, judged by the clock.
5. A plain bracket with one clock sample a rise is enough; the fast tick is
   not needed.
6. A package may hold 8 claims; a Hercules launch needed 9 until the table's
   head moved into the engine's segment.

### 6.2.2 Measured: the physics in the OS

The engine's second milestone ported `ffsim.py` to 8086 assembly
(`apps/flipper/ffphys.inc`, one routine per method of the model) and proved
it: 30,000 steps on each card's step rate, every one of 17 values identical
to the model's after every step. The game can be played with the real ball.
The flippers are not sprites yet, so they strike without visibly moving.

**The step is far dearer than hoped.** On CGA, clocks a step, mean / 95th
percentile / worst:

| kind of step | cost |
|---|---|
| free flight | 13.5k / 17.1k / 23.0k |
| a wall, kicker or target | 17.7k / 20.6k / 25.4k |
| a flipper struck | 27.1k / 34.0k / 34.0k |
| ball held | 3.6k |

The plan had hoped for "far under Bonanza's 10k". A free-flight step is 2.5k
before the ball is touched (flipper strokes, timers, spinners), 3.5k of
forces and the move, 2.8k for three flipper tests, 3.8k for the moon, the
pinch test and the region chain, and 0.9k of rules: many small steps on
memory operands, not one multiply loop.

A frame with physics in it, over 768 replayed frames (VGA is a floor):

| | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| physics a frame, mean / worst | 53.5k / 110k | | 52.1k / 113k | | 58.0k / 107k | |
| idle, mean | 46.9k | 48.8k | 78.5k | 58.8k | 84.7k | 66.5k |
| idle, least | 5.4k | 2.6k | 13.9k | 5.1k | 1.2k | 6.0k |
| missed retraces | 7 | 212 | 1 | 13 | 6 | 50 |

- **With the step as ported, the ball cannot be drawn every refresh,** and
  even at half refresh the worst frames miss - before the wheel, the display
  or sound exist. The physics, four steps a frame, is now the largest thing
  in the frame.
- **Two ways out, both being pursued:** make the step cheaper without
  changing a single result (skip the flipper tests when the ball is above
  their boxes, reuse the move's cell for the pinch test, share the row
  product between cell and region, dispatch regions through a table,
  fast-path a resting flipper); and ask the model whether two steps a frame
  can play the same table.
- **One source of truth holds.** Constants, maps, flipper geometry and prop
  positions reach the engine through the table file from the model's own
  files, and the build fails if the two disagree. That guard fired three
  times while the table was being retuned.

### 6.2.3 Measured: the step made cheap, and flippers as sprites

The engine's third milestone cut the step without changing one result - the
trace still matches the model value for value on all three rates - and drew
the flippers as sprites. CGA, clocks a step, mean / 95th percentile / worst:

| kind of step | as first ported | now | target |
|---|---|---|---|
| free flight | 13.5k / 17.1k / 23.0k | **4.7k / 7.8k / 14.7k** | 6k |
| a wall, kicker or target | 17.7k / 20.6k / 25.4k | 9.7k / 14.1k / 19.4k | 9k |
| a flipper struck | 27.1k / 34.0k | 23.2k / 27.1k / 29.1k | 14k |
| ball held | 3.6k | 1.0k | |

What bought the free-flight step: one band test before the flipper tests
(1.9k), the move and gravity kept in registers and written once (1.9k), a
resting flipper skipped (1.6k), cooldowns behind one flag and rules skipped
on steps with no event (1.4k), the pinch test and second clamp only when
needed (1.0k), regions read from the move's own cell (0.9k), a region class
byte (0.7k), a band test for the moon (0.4k), and the row found from an exact
table instead of a multiply.

A flipper strike did not reach its target: it is the model's own 25
multiplies plus three strokes. Four strike steps in one frame are 91-102k
clocks, and that is now the worst frame.

A frame with physics and flippers drawn, 768 replayed frames (VGA a floor):

| | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| physics a frame, mean / worst | 23.5k / 91k | | 23.7k / 102k | | 22.4k / 95k | |
| idle, mean | 70.5k | 50.7k | 105.7k | 81.2k | 113.8k | 99.6k |
| idle, least | 1.7k | 7.7k | 12.6k | 16.2k | 10.1k | 3.3k |
| missed retraces of 768 | 6 | 17 | 3 | 9 | 1 | 57 |

- **Half refresh holds:** under 1% of frames miss.
- **The ball at every refresh nearly holds on VGA (a floor) and CGA, and
  does not on Hercules.** The misses are frames with a strike, a stroke and
  two pose changes together.
- **Room for the rest:** the mean idle covers the display's idle cost and a
  clip frame's decode easily. A whole-display write (48k-174k) fits no single
  frame's least idle and has to be spread. The worst frames have room for
  nothing.
- **Flippers are sprites on all three cards**, six poses each. A pose is the
  plate with the flipper over the flipper's box, so one copy both erases and
  draws. Two flippers changing in one image cost 12.8k clocks mean on VGA,
  34.2k on CGA and 51.6k on Hercules - half of the 6845 figure is the copy
  into the RAM picture, which can be deferred.
- **Frames checked against the picture with the game played:** 359 images a
  card at half refresh, none wrong; at every refresh 1 to 4 wrong, all on
  frames that ran late.
- **Proposals that need the model to change** (not made): a flipper test box
  fitted to the sweep rather than a 68-unit square, which would drop about
  half the in-box tests; and the power cap as one scale instead of a loop.

Not done: the moon as a sprite, a status display, the CGA start address at
every refresh, the display module joined, the VGA compose and pole
optimisations.

**The half-rate study** (`../floppy-flipper/sim/rate_study.py`, `STEP-COST.md`):
the model takes its step rate as a parameter and was run at 140, 105 and 70
steps a second.

- **70 steps a second runs clean** - nothing stuck, tunnelled or escaped in
  54 minutes of scripted play - and needed no new swept test, because the
  model already moves in two halves above 7.5 units a step.
- **It is not the same table without a tuning pass of its own.** Windows
  come in 14 ms units; the orbits' are two steps wide; the soft zone near the
  flipper's hub is coarser (8 units out is a 293-line shot whatever the tap);
  the roll down a flipper is a fifth slower; scripted games were about 40%
  shorter.
- **105 is the worse trade:** three steps do not divide a frame of two
  refreshes, and the orbits' windows fall to one step.
- **Result-preserving savings on the step,** ranked, come to an estimated
  5.8k of the 13.5k: a row test before the flipper tests, the pinch test
  only when something displaced the ball, an early exit from the region
  chain, idle flippers skipped, rules skipped when nothing happened.
- The page has a key (H) to compare 140 and 70; the default stays 140.

**The owner's direction after playing the model (2026-12-22):** tune the table
a little slower, and try the ball at every refresh - but keep half rate as an
option the engine can always fall back to, because none of the wheel's
animation exists yet and a real machine may not have the room. So the frame
loop is written with the ball's rate as a setting from the first line, not
added later.

**Decided by the owner (2026-12-22): half refresh is the working rate.** The
ball at every refresh becomes something the game tests for at start-up - an
8 MHz 8086, for example - and a setting can force either.

### 6.2.4 Measured: sound, the display and the first props joined

The fourth engine milestone (2026-12-22) joined the sound module, the
display module and the first props into the game. FLIPPER-SPEC sections 14
to 18 are the contract and the figures. Half refresh, everything on, 768
replayed frames a card, clocks (VGA figures are floors):

| | VGA | CGA | Hercules |
|---|---|---|---|
| physics, mean / worst | 23.5k / 90k | 23.7k / 105k | 22.4k / 93k |
| display, mean / 95th | 6.8k / 19.8k | 5.7k / 20.8k | 6.8k / 21.5k |
| sound, mean / worst | 4.7k / 15.6k | 4.6k / 17.8k | 6.1k / 18.7k |
| idle, mean / least | 59.1k / 6.3k | 86.4k / 7.5k | 89.9k / 2.2k |
| missed of 768 | 10-11 | 5 | 8-10 |

- **VGA and Hercules are slightly over the 1% line** (1.3-1.4% and
  1.0-1.3%). Every late VGA frame is a flipper strike: physics 61-91k, the
  off-glass compose 27-37k, the ball's write 13-17k, with the display at
  2-3k. Raising the display's reserve changed nothing, and nothing was cut
  to hide it. The cure is the strike and the VGA compose.
- **The display's budget is read off the clock**: two refreshes, less the
  time since the frame was shown, less a reserve per card. Clips play only
  while no ball moves.
- **Props so far**: the slingshots, the bumpers and the seven HORIZON
  targets, as more sprites of the flipper machinery, each change made at
  once. **Bonanza's wheel is not ported yet** - no lanes, no deadline test,
  no quiet walk - which is section 2.3's rule not yet met for this part.
- **The speed test's threshold is predicted, not measured**: no machine
  faster than the 4.77 MHz one was run.
- A correction: the third milestone's "scripted path, 0 wrong" had checked
  an idle game, because the check never started the path. It starts it now:
  1,912 images, 0 wrong, on all three cards at both rates.

### 6.2.5 Measured: the wheel ported, and every prop running

The fifth engine milestone (2026-12-22). FLIPPER-SPEC sections 16 and 19
are the contract.

- **Bonanza's wheel is ported**, routine by ancestor: the quiet walk with
  the pose taken off the step clock (2.5k clocks a frame mean; a full walk
  is 15k), the queue (FAST the next image, SLOW within two), the deadline
  test with its margin and guard as Bonanza had them, and the start-up
  calibration of the real commit path. Not ported: the lead and the clock
  group. Off-screen props update state only; on CGA and Hercules a change
  goes to the glass and the RAM picture catches up only where the ball's
  box or new rows read it, flippers included.
- **62 sprites a card now run**: slingshots, the kickback chevron, spinners
  turning with the ball's speed through them, the plunger following the
  pull, the hole's ring, the moon at its eight places with a hit flash, and
  44 lamps with the wanted shot blinking three times a second. Not shown then:
  the scoops and the mode moods (they are since: FLIPPER-SPEC 32).
- **Missed frames of 768, half refresh, everything on**: VGA 11 (1.4%, a
  floor), CGA 6 (0.8%), Hercules 1 (0.1%). **VGA is still over the line**;
  its late frames are strike steps (36-49k, worst 87k), the compose (23-31k)
  and the ball's write with pose copies (16-30k).
- **Memory**: CGA's poses take an eighth claim of 17.5KB. Hercules' second
  picture band is 64,254 of 64,256 bytes - full, so the next Hercules byte
  needs a new home.
- **Not verified**: the VGA commit path got no commits in the script; at
  every refresh (not the shipped rate) one VGA run showed three whole-view
  mismatches that were not reproduced.
- **Load time is up, not down**: VGA 19.9 s, CGA 12.8, Hercules 16.0.

### 6.2.6 Measured: loading, pause and keys

The sixth engine milestone (2026-12-22). FLIPPER-SPEC sections 20 to 23
are the contract and the full tables.

- **Loading is shown and accounted for, not cut.** VGA 20.3 s, CGA 13.1,
  Hercules 16.6. On VGA the table's reads are 13.6 s of it (32 disk calls
  for 363 sectors; the controller's transfer alone is 5.9 s), unpacking 3.9
  and the rest 2.3. The disk is the floor; merging reads to the 21-call
  minimum would save about 2 s and is not done. The player sees a bar in
  the window, and on VGA the picture arriving band by band.
- **Pause** stops the model's clock and the sound and resumes without a
  lurch; Esc leaves from a pause and from a clip. Checked on all three
  cards by `tests/flipper/ffe6.py`.
- **A tap shorter than a frame was never seen**, because the engine read
  the key map once a frame. Every key typed since the last frame now counts
  in that frame: 60 taps of 4 ms each give 59 or 60 flips on every card.
  **Shift is the exception** - it types nothing, so a Shift tap under one
  frame can still be lost (8 of 60 at 4 ms, 46 to 60 of 60 at 30 ms).
- **Memory, at the first frame on a 640KB machine**: VGA 288KB in 7 claims,
  CGA 335KB in 8, Hercules 406KB in 8, with 185KB, 156KB and 93KB free. A
  pre-check refuses before touching the disk and names the amount needed.
- **Still open**: VGA misses 1.3% of frames; a whole-view mismatch on VGA
  about once in 150 images is suspected to be the check pairing the wrong
  frames, and that is not proven.

### 6.2.7 Measured: the worst frame, and what a late frame shows

The seventh engine milestone (2026-12-22). FLIPPER-SPEC sections 24 to 27
are the contract and the full tables. Every figure is MartyPC's; the VGA's
are floors.

- **A flipper strike's frame carried 27k to 37k clocks that were not the
  model.** Every event walked sixty props and the lamp flashes, and a strike
  raises an event a step. An event's code now says what it can reach. With
  five smaller cuts, a struck step fell from 22.9k to 21.1k on VGA and from
  23.2k to 21.5k on CGA. No result changed: the step trace matched over
  30,000 steps a card on all three cards after the last change.
- **Frames missed, half refresh, everything on, of 768**: VGA 5 or 6 (0.65%
  to 0.78%, was 1.3%), CGA 5, Hercules 5 to 7. **VGA is under 1% by a third
  of a point at most**, and one or two late frames a run can be the test
  build's own. What is still late on VGA is four struck steps in one frame
  (71k to 81k) with a 28k compose and a 13k to 18k write, in a 136k frame.
- **The tighter flipper test box is on** (the model's `FBOX_FIT`). Engine
  and model matched over 60,000 steps a card with it on, and a full run of
  the model's checks moved no figure. It saves about 0.4k clocks every step
  (CGA 4,683 to 4,466, VGA 5,037 to 4,610) and 0.4k to 0.9k on a struck
  step. It does not reduce the late frames, because in those the ball is in
  the struck flipper's box either way.
- **A real bug found while looking for the wrong images**: a sprite that
  came due while out of view had its pose set with a clobbered index, which
  wrote past both modules' arrays on every card. Fixed.
- **The 68-pixel wrong column at every refresh is not explained.** It did
  not recur in 1,918 VGA images on the new build, nor in 1,199 on the old
  one, so nothing ties it to the bug above. The palette is written only
  right after the retrace begins, with interrupts off.
- **A late frame at every refresh** showed the ball's box a refresh stale.
  The ball's copies now go first when they are above every due sprite.
  Played check: 0 wrong on all three cards at half refresh; the last
  every-refresh run was also 0, an earlier one had 1 on Hercules.
- **Shift taps**: the spine samples the key map in the engine's waits. Of
  60 taps, 41 to 44 are seen at 4 ms (was 8), 59 or 60 at 12 ms (was 20 to
  29), 60 at 30 ms and longer. A strike's whole frame is still blind (28 ms
  on VGA), and there is no wait sampling at every refresh.
- **One feel constant changed for speed**: the Hercules camera's fastest
  chase is 32 lines an image, not 36. The hardest flip climbs 30. This is
  the owner's to judge on the glass.
- **Not measured**: flicker by `m.flicker()`, which cannot tell the game's
  own animation from a fault here. Nothing has run on kern_mega, and the new
  far call from the engine into the spine is untried on selectors.
- **For more margin, none built**: the ball's planes stored as a stream (a
  table-format change, about 10k of every compose), flipper poses stored by
  their own columns (8k to 10k of a strike's write), a face-normal table
  (0.7k a struck step for 4KB), or the model's "one strike a frame", which
  changes the feel and would need the shots tuned again.

### 6.2.8 Measured: sound by state, the display's words, the camera and a clip

The eighth engine milestone (2026-12-22). FLIPPER-SPEC sections 28 to 35
are the contract and the full tables.

- **The music follows the game's state, not its events.** A check drove the
  game through a serve, a lock, all five modes, a lock and a drain inside a
  mode, the Singularity, game over and a new game, and found three faults:
  a lock during a mode ended the mode's music, a drain left a mode's theme
  playing, and the Singularity's theme was never heard. The engine now says
  once a frame which song the state wants. Checked: 57 of 57 on CGA, 55 of
  55 on VGA, on Hercules, and on Hercules with an AdLib.
- **The first jackpot was seen**, through a hook in the test build only:
  10,000 points, its effect, its sting, its lamp flash and its clip.
- **Flippers make a sound now**, as do a lane change, the wormhole's exit
  and a tilt warning. They made none before.
- **A game that is over can be started again** with R or Enter. Before,
  game over was a dead end short of leaving and loading again.
- **The display uses a 3x5 font for 16-column lines** under a 5x7 score:
  the objective and messages of the browser build word for word, a status
  page, the bonus, a tilt warning, game over. The display's cost per frame
  is 7.2k clocks mean on VGA (was 6.8k), 6.4k on CGA, 7.5k on Hercules.
- **The camera frames the nearer display before a clip starts** and returns
  when it ends. **Open, for the owner**: the clips are 2 to 3 s and the
  holds are 1.5 s (hole) and 0.7 s (wormhole), so only a lock's clips play
  to their end.
- **Hercules has room again**: the pose store moved into the ball's second
  claim, which has 4.7KB free where the picture's claim had 46 bytes.
- **The memory refusal was exercised** on a 256KB machine: it refuses
  before any disk read, names the amount, and leaves nothing claimed. Doing
  so found that no launch's answer sentence had been drawn since the load
  bar went in; fixed.
- **Scoops** spring on CGA and Hercules. **Lights Out** dims the table on
  VGA through the palette (display, lamps and cycles stay bright) and on
  CGA through the colour-select intensity bit; Hercules shows nothing.
- **Loading**: reads now run forward through the file. VGA 19.0 s (was
  19.8), CGA 12.9, Hercules 16.1. Merging reads is not done; it is the
  spine's load order and wants a pass of its own, worth about 1 s on VGA.
- **Frames missed, of 768, half refresh**: VGA 6, CGA 4, Hercules 7. The
  step trace matches on all three cards. Played check: 0 wrong.
- **The engine part is 43KB** of the 64KB a part can be; its split is to
  be planned.
- **The table's ABI number is 2**: a table or module built before this is
  refused at load with a sentence.
- **Not run**: kern_mega (the far calls are argued by reading only), EGA,
  the every-refresh leg on VGA in this round.

### 6.2.9 Measured: a cheaper compose, and where the late frames still are

The ninth engine milestone (2026-12-22). FLIPPER-SPEC sections 36 to 41
are the contract and the full tables. MartyPC; the VGA's figures are floors.

- **The ball's planes are a stream on VGA** (a run count, then length and
  skip pairs, read by an unrolled copy). The compose fell from 17.8k clocks
  mean to 15.7k, and its worst from 33.5k to 29.0k.
- **A flipper's pose is paid by the rectangles that differ between two
  poses**, at most three, found by the table tool. Rest to up in one image
  is 10.6k clocks, was 13.4k. A flipper worked out of view and back to the
  same pose now copies nothing; that was an 11.9k copy and four of the five
  dearest writes in the replay. Not carried to CGA and Hercules: by the
  instruction count it would save about as much as it costs there.
- **The face's normal comes from a table** (4,352 bytes in the engine,
  exact by construction, filled a place an image after launch). A struck
  step is 19.2k on VGA, was 20.1k; 20.3k on CGA, was 21.1k.
- **Frames missed at half refresh did not move**: VGA 6 of 768, CGA 5,
  Hercules 7. The late frames are four struck steps in one frame, now 141k
  to 146k of work in a 136k frame (was 144k to 150k).
- **Every refresh, the option for faster machines, improved**: VGA 124 late
  of 768, was 262. CGA 71, Hercules 174.
- **Merging disk reads was built, measured and taken out.** Four fewer
  reads were one fewer disk call and no time saved; the seams between reads
  are not where the load time is. The VGA band buffer is now freed once the
  table is in video memory, which gives 48KB back while playing.
- **The table file now comes before the package on the game disks**, so a
  package that grows does not move the table's tracks. Not yet re-timed.
- **Cost**: the engine part is 47.8KB (was 43.2KB) of 64KB, the VGA module
  15.6KB (was 14.0KB); Hercules has about 88KB free at the first frame (was
  93KB). The split of the engine part is planned in FLIPPER-SPEC 41 and
  nothing has moved.
- **Open**: on CGA the played check intermittently finds the right spinner
  in a pose it does not allow (3 runs of 11, and 2 of 9 on the build
  before), not investigated. The test harness's lost "2" key did not recur
  in 49 presses and is unexplained. The next cut for the strike frame is to
  compose the ball's new box alone and restore the old box's strips, an
  estimated 3k to 5k.

### 6.2.10 Measured: holds, clips to their end, and two faults from a screenshot

The tenth engine milestone (2026-12-22). FLIPPER-SPEC sections 42 to 48 are
the contract. MartyPC; the VGA's figures are floors.

- **The play clocks stop in a hold** in the engine as in the model, without
  cost to the usual step. The step trace matches over 60,000 steps a card
  on all three cards.
- **Clips play to their last frame** in the hole and both wormholes on all
  three cards, the camera goes to a display with its frame in view, a lock's
  clip stands by the hole until a second is left, and the mode clock stands
  still through a hold. 29 checks a card, none failed.
- **Clip images shown while the camera is still on its way**, worst case:
  VGA 5 (hole), 6 (wormhole), 6 (lock); Hercules 8, 7, 7. **CGA 17, 21 and
  18**, of 90, 75 and 90: its view moves 8 lines an image. That is too many
  and is open.
- **Green where black belongs** (the owner's 86Box screenshot): the VGA
  module treated every zero-width sprite record as a palette lamp, and the
  Lights Out mood record is one, so colour 0 and colour 64 were written
  from unrelated bytes at the first frame and stayed wrong until the first
  Lights Out put them back. Fixed. The picture checks never looked at
  palette values; a check now reads entries 0 to 95 back at ten game states.
- **The garbled display line** (same screenshot) was two messages' rows in
  one line: the display was written a row or two a frame, and a ball
  cradled on a raised flipper starved the rest. A line's rows are now
  written together or not at all, and a waiting line is forced after half a
  second. Words can change later in busy play. The test of the starved case
  is weak (it starved on 0 to 3 images of 350) and says so.
- **A new game** clears every timer that was counted against the old
  clock, and a spinner at rest shows its face.
- **The CGA spinner mismatch was the check's fault**, not the engine's: the
  wheel commits props by class, so some can be a step ahead of others.
- **The strike compose is cheaper again on VGA** (mean 12.0k to 14.2k, was
  15.7k) and the late count still did not move.
- **Late frames, half refresh, of 768: VGA 9 and 6, CGA 7, Hercules 8.**
  CGA was 5 and Hercules 7, so this round is over the line it was given.
  The replayed game is not the same one as before (the holds and clocks
  changed it), and which change moved CGA was not found.
- **Not done**: the owner's DEAD ZONE camera (5.2) is not in the engine;
  it still carries the earlier camera. At every refresh the played check
  found 1 wrong image on VGA and 3 on Hercules; not investigated.
- **The table's ABI number is 4.** Engine part 48.5KB of 64KB.

### 6.2.11 Measured: the DEAD ZONE camera in the engine

The eleventh engine milestone (2026-12-22). FLIPPER-SPEC sections 49 to 53
are the contract. MartyPC; the VGA's figures are floors.

- **The engine's camera is the owner's DEAD ZONE** (5.2), ported from
  `../floppy-flipper/sim/CAMERA.md` step for step; the goal-and-framing camera
  is gone. `tests/flipper/ffcam.py` is the rule as a host model, and
  `ffe2.py --camera` gives it what the guest's camera was given and requires
  the same top line: 0 different in 6,144 images on each card.
- **Speeds per card, in lines an image** (half refresh): VGA 2, 4, 8, 16 and
  a chase of 24; CGA the same with 16 going up and 24 down; Hercules 4, 8,
  16, 28. A ring card's speed is what its rows cost, so CGA and Hercules
  begin the chase early (a ball rising fast in the upper half of the view)
  where VGA begins it at the edge. The cut for a ball that jumped is VGA's
  alone; a ring card follows at its fourth speed.
- **CGA shows 192 lines, not 200** (the owner agreed after playing it).
  96 rows centred in the mode's 100 (4 black lines above and below), as the
  Hercules field already is in its 348. With 100 rows the ring has 2 rows of
  slack and the view can gain 4 rows an image going up; the model put the
  ball out of view on 1,585 of 32,515 images. With 96 it has 6 and gains 8.
  It is four constants in `ffcga.asm` and one in `card_desc` to undo.
- **The ball's line was in view** on every in-play image on CGA (4,014) and
  Hercules (3,929), and out by 3 or 4 lines on 2 of 5,391 on VGA. Those two
  are the rule as written, not the port: a ball creeping up at the top edge
  inside the no-reversal time after a downward move has its edge step
  dropped. The page has the same gap. Open.
- **CGA's clip camera** is fixed by the same slack: clip images with no
  display whole in view, worst case, CGA 6, 9, 6 (was 17, 21, 18),
  Hercules 5, 8, 8, VGA 4, 6, 6.
- **Three faults behind late frames, found and fixed.** A refresh found late
  made the next wait sit out a whole refresh with nothing to do (waits of
  130k and 187k clocks with the ball at rest). A clip frame's decode was in
  nobody's budget. And the display's starve count never reset, so from half
  a second into every game each line that did not fit was forced.
- **Late frames, half refresh, of 768: VGA 4, CGA 5, Hercules 8** (6 to 9,
  7 and 8 before). VGA's and CGA's are struck steps of 61k to 88k. Hercules
  is not better: every one is the view's 7 rows (56k to 92k) on top of the
  frame before's sprite lines. Counts move by a few between runs.
- **The garbled-line test now bites.** It cradles the ball, changes the
  objective five times and gives the display less than a line on 240 of 240
  images (CGA, Hercules). With the whole-line rule taken out on purpose it
  goes red at the second image.
- **Every refresh**: the Hercules ball was written after all owed sprite
  lines and so behind the beam; it now goes first when it can. 1 image
  wrong by 1 pixel on Hercules; VGA 0 in the last run and 1 and 2 in two
  earlier ones, in frames already late.
- **Not done**: the fine-scroll key shows nothing now, every speed being
  whole rows. Nothing on kern_mega, EGA or a real machine.
- **The table's ABI number is 5.** Engine part 48,512 bytes of 64KB.

### 6.2.12 Measured: the palette that stopped, and what occlusion would cost

The twelfth engine milestone (2026-12-22). FLIPPER-SPEC section 54 is the
contract; `docs/reports/FLIPPER-OCCLUSION-2026-12-22.md` is the study.
MartyPC; the VGA's figures are floors. Nothing was run in 86Box, where the
owner saw the fault.

- **The owner's stall was real and worse than reported**: on VGA a cycle
  waited 17 to 26 images (483 to 742 ms) where it is due every 3, in one
  stretch - the ball rounding the top arch after the launch, with the view
  at line 0. `tests/flipper/ffe8.py` measures it and was red on the build
  before (28 of 52 lines).
- **Cause**: with a box at the view's top the engine wrote the ball first
  and put the whole palette off to the next blank, which a played image
  always misses; a long image put the cycles off too; and cycles were
  counted in images, so every step put off was lost for good.
- **Now** cycles run on a clock in refreshes and catch up in one write, a
  cycle that is overdue goes first whatever the budget, and owed lamps are
  a list instead of a walk over every sprite. Longest wait 4 images (114
  to 145 ms), no step lost, no lamp owed. The blink's longest turn went
  from 32-36 steps to 28 on VGA and 28 to 24 on CGA.
- **Given up for it**: in an image with a box at the view's top (36 of
  768) the palette is written after the ball's box with the beam already
  in the picture, at view lines 4 to 16 mostly and line 58 at worst. A DAC
  that sparkles when written in the picture would show it there. Not seen
  on a real card.
- **Sound** is serviced once a presented frame on every card (765 of 765);
  its longest gap is a late frame's three refreshes. Nothing to fix.
- **Late frames, of 768**: VGA 4, CGA 4, Hercules 8. No change shown.
- **Occlusion is affordable on all three cards** by the study: the model
  already carries the ball's level, and what is missing is a one-bit cover
  layer per card. A VGA prototype (behind `FF_OCC`, off in the shipped
  build) puts the plate's pixels back over the ball: about 1.0k clocks a
  frame over a played game, 8k at a rail and 13k to 16k at worst, 332
  bytes of code, about 22KB of memory, and no change in late frames that
  could be shown. CGA and Hercules are estimates (about 0.8k and 0.9k a
  frame, 36KB of the Hercules's 88KB). The risk is the upper flipper
  beside the ramp's rails, so the smallest version skips cover in a long
  image. **The owner (2026-12-22): "Build occlusion, then do an
  optimization pass on it as well."** It needs the real cover layer from
  the table track first (the prototype's is a stand-in), then the build on
  all three cards, then the pass.
- **The table's ABI number is 6.** Engine part 48,646 bytes; the package
  crossed a cluster (the 360KB disk is 318 of 354).

### 6.2.13 Measured: the displays say what the game wants, and a smaller table file

The thirteenth engine milestone (2026-12-23). FLIPPER-SPEC sections 55 and
56 are the contract. MartyPC; the VGA's figures are floors. Nothing was run
in 86Box, where the owner saw the faults.

- **The owner's three display faults had one cause, and it was the budget,
  not the book-keeping.** A frame of play gave the display less than a line
  of words, a line goes whole or not at all, and the frame then sat idle
  for 57k to 77k clocks. The half-second bound did not count a frame with
  no budget at all, so on a slower VGA a clip's last frame and a mode's
  first words stood for the whole mode. The hidden display was never
  written until the view reached it.
- **`tests/flipper/ffe9.py`** holds the glass to a host model of the canvas
  through a scripted game. Images with a display band not the model's of
  the last second, before and now: VGA 765 of 1,928 and 0; CGA 134 of 1,735
  and 0; Hercules 528 of 1,466 and 4 (one arrival during a wormhole's clip,
  right three images after the view stops).
- **Now** the displays are written in the frame's idle time before its sync
  (`FFV_DLATE`), the hidden display has its own dirty rows and is kept
  current in that time, a clip's end repaints every row and re-sends every
  line, and the status page turns on time, not on images.
- **The price is late frames on the Hercules**: of 768 at half refresh, 8
  and 7 before, 12 and 16 now. VGA 4 and 5, CGA 5 and 4, as before. At
  every refresh all three are up (VGA about 60 of 768, the others about
  20).
- **The table file is 237,393 bytes, was 284,497** (232 clusters, was 278).
  The VGA art is stored in pixel order and dealt out to the planes at the
  upload (26.6 clocks a byte against 13.3); the Hercules reads the shared
  clips, so the file holds them once and the Hercules has its tilt clip
  back.
- **A VGA launch is 17.7 s, was 19.2**: reads 10.7 s (12.8), unpack 3.5
  (3.9), upload 1.4 (0.7). CGA 12.9 (12.7) and Hercules 16.2 (16.0): the
  same bytes at other cylinders, and one more read on the Hercules.
- **The table's ABI number is 7.** Engine part 49,156 bytes of 64KB.
- **Merged the same day**: the table track's four rounds and the desktop
  window prototype. With the window in, the 360KB disk is 294 of 354
  clusters, and launches measured on the merged tree were VGA 18.3 s, CGA
  14.1, Hercules 17.0. The engine has NOT ported the table track's plunger
  and rules. (Ported since: FLIPPER-SPEC 58, 61.)

### 6.2.14 Measured: the model, occlusion and attract in the game

The fourteenth milestone (2026-12-23), three engine rounds side by side.
FLIPPER-SPEC 58 and 61 to 63 (the port), 60 (the cover), 64 and 65
(attract, fine scroll). MartyPC; the VGA's figures are floors.

- **The engine matches the model again**: about 61,000 steps a card, every
  value the same. Sixteen launches, nine plunger poses, ball save once per
  real ball, the skill shot settled by the first lane, the skill-shot page,
  locked balls by the hole.
- **Occlusion on all three cards** for 470 to 770 clocks a frame over a
  game, 137 when the ball is nowhere near the ramp; its map in two zones
  leaves the Hercules 41KB free.
- **Attract** as the owner asked, held to its rule on every image by
  `tests/flipper/ffe10.py`; its frame idles 60 to 73%.
- **Fine scroll is on by default and does nothing in play**, every camera
  speed being whole rows; it halves the attract pan's step on CGA and
  Hercules and doubles its time. The owner has approved building the play
  camera's steps as two half-steps a refresh if it can be afforded; not
  built.
- **Late frames of 768 at half refresh: VGA 12, CGA 2, Hercules 10.** VGA
  was 4 or 5; the skill page and a display fix account for about six.
- **Open**: the Hercules display check misses on 10 images of 1,659; help
  pages are not in the game. (They are since 6.2.15.)
- Engine part 52,252 bytes of 64KB; the 360KB disk 307 of 354 clusters.

### 6.2.15 Measured: help pages, and the scroll in half-steps

The fifteenth milestone (2026-12-23). FLIPPER-SPEC 66 to 68. MartyPC; the
VGA's figures are floors.

- **Help**: 1.2 to 1.4 s from H to the first page (about 1 s of it the disk), a
  page drawn in 0.16 to 0.41 s, about 2KB resident in play, seven clusters.
- **The scroll in half-steps** on CGA and Hercules. The order first proposed,
  a half-view between two images, was priced and dropped: the ball would have
  ridden the table and come back by 4 lines (CGA) and 9 (Hercules) at the
  mean. Built instead: the view and the ball halfway at the image's own
  present, both home a refresh later.
- **Late frames of 768**, three runs a card: CGA 2 to 4 (mean), Hercules 13 to
  19. The Hercules's chase is left whole; halving it cost 26, 19 and 25.
- 640K's test engine has 878 bytes left of its segment.

### 6.2.16 Measured: the finale, scores, and what the tests reach

The sixteenth milestone (2026-12-23). FLIPPER-SPEC 94, 95 and 97; after the speed
round (92.1), whose late frames it keeps.

- **The finale** plays from the third lock to the serve in step with its model on all
  three cards (124,000 staged steps). An autoplayer's is worth 146,000 to 392,000 points.
- **Late frames of 768**, half refresh, with finale and scores in: Event Horizon 3, 0 and
  0 on the VGA, the CGA and the Hercules; 640K 6, 1 and 0.
- **Staged tests** start both tables from 288 and 294 chosen states and find every value
  and event the model's; 890 and 972 things a table can do are listed, all but 24 and 20 met,
  each of those with its reason.
- **Machines**, on 86Box: XT, 5150, 286 and 386, with CGA, EGA, Hercules and VGA. The EGA was
  black, and shows the CGA's picture now.
- **Room**: the 360KB disks were at 350 and 351 of 354 clusters; they are at 319 and 317
  since FLIPPER-SPEC 102.

### 6.3 The ball-at-refresh gate

Drawing the ball every refresh (70, 60, 50 Hz) with everything else at half
rate would halve the distance the ball jumps between images. It is adopted
**only if** probe P7 shows the worst frame fits: both flippers changing pose,
a bumper firing, a display clip running and a camera move, all in one frame,
measured on MartyPC with the instruments off. Otherwise the game ships at half
refresh on every card, which is the plan of record.

## 7. The ball

### 7.1 What went wrong in Bonanza

Temporal aliasing, found four separate times. The ball's texture repeats every
8 pixels in both axes, and the frame is a pure function of position. From its
contract: *"a period of 8 cannot show a forward roll of 4 or more a frame."*
A step of 6 reads as 2 backwards. Every fix either slowed the ball (capped at
2 pixels a frame, a quarter period) or capped the displayed spin so the ball
slid. The one structural cure it named, a period of 16, was priced and not
built. Uneven steps per frame and a camera stepping 0,1,0,1 supplied the
stutter.

### 7.2 Rules for this ball

1. **The pattern's period is the ball's circumference**, about 50 pixels for a
   16-pixel ball, not 8. Roll then reads correctly up to a quarter period, about
   12 pixels a frame: roughly 360-440 pixels a second at half refresh
   [estimate], against Bonanza's 60.
2. **Above that, blur frames.** Pre-smeared frames chosen by direction only.
   They carry no phase, so they cannot alias. Hysteresis separates the two
   regimes.
3. **Judge pixels, not frame numbers.** Bonanza twice shipped a fix whose
   frame index was right and whose pixels were wrong. The check is a strip of
   consecutive frames, looked at.
4. **Even steps, one divisor, a camera that moves in constant amounts**
   (sections 5 and 6).
5. **No second box.** A speed streak lives inside the ball's own box, as
   elongated blur frames in a slightly larger box, not as a ghost.

### 7.3 The candidates, to be prototyped and priced (probe P4)

| | what it is | orientation state | cost a draw [estimate] | memory [estimate] |
|---|---|---|---|---|
| A. pole frames | pre-rendered sphere whose pattern is symmetric about one axis: ringed planet, bands, polar cap, two-tone | a pole direction | about 5k VGA | 100-130 frames, about 32KB on VGA |
| B. live texture | a map scrolled through a sphere-shaped lookup, computed per pixel each frame | a two-axis offset | about 12k VGA, more on CGA | one map and a lookup, a few KB |
| C. texture phases | B, pre-rendered at about 256 offsets | a two-axis offset | about 5k VGA | about 51KB on VGA |

- **A globe of Earth needs B or C.** Continents are not symmetric about an
  axis, so A cannot show them.
- B and C wrap the map like a torus. It reads as a rolling globe, but the poles
  are not geometrically right; a true sphere needs per-pixel rotation maths
  that is far outside the budget.
- C advances the pattern in steps of about 3 pixels of travel, which may tick
  at slow speeds. Only looking will tell.
- On Hercules at native size a ball is 32 by about 21, over 500 pixels,
  which rules out B
  there. Hercules takes A or C, or B at half horizontal resolution.
- Frames can no longer be locked to their x-shift the way Bonanza's were
  (frame and shift both came from position). CGA and Hercules need a shift at
  draw time or frames stored per shift; P4 prices both.
- Each table may name its ball skin; a chrome ball with a fixed highlight is
  the cheapest skin and cannot alias at all.

### 7.4 What the host study found

A study on the host
([../floppy-flipper/ball/BALL-STUDY.md](../floppy-flipper/ball/BALL-STUDY.md),
`ffball.py`) rendered three skins and compared the techniques on strips of
consecutive frames. **It measures nothing on the 8088,** and its verdicts are
from still frames: nobody has yet watched the animations it writes. Speeds
are world pixels per displayed frame.

| | reads as rolling | then |
|---|---|---|
| probe, a steel sphere with a lit band and a red lens (A, 128 frames) | clearly to 6, still at 8, marginal at 12 | flicker at 16, strobe at 24 |
| banded planet (A, 128 frames) | the same | the same |
| Earth-like globe (B live, or C at 256 phases) | clearly to 4, still at 6, a guess at 8 | does not read from 12 |

- **Blur frames should take over at about 13-14 pixels a frame** and hand
  back at 10-11. That is 455-490 pixels a second at 35 fps.
- **16 by 13 looks round; 16 by 14 looks like an egg.**
- **Bytes** (one frame is 208 on VGA, 52 on CGA, 84 on Hercules at 32 by 21):
  A with 16 blur frames is 34,304 / 8,576 / 13,824. C is 60,928 / 15,232 /
  24,576. B is about 4KB of map and lookups on any card.
- **C ticks at slow speed:** it holds each picture for three frames at 1
  pixel a frame. From 4 pixels a frame up, B and C look alike.
- **The globe reads as a planet, less surely as Earth,** and its coastlines
  cannot be followed at speed. It wants one unmistakable mark.
- **The probe survives the CGA and Hercules reductions well; the banded
  planet does not** on CGA, where its warm bands collapse together.
- **Rules for any later skin:** one or two big marks per turn, two different
  poles, nothing finer than 3 pixels. A pattern that looks the same upside
  down aliases at half the speed.
- **The blur box came out 24 by 20,** because the streak's tail can point any
  way. That is larger than the ball's own box and P4 has to price it.
- **A pole skin stops changing** when its pole lies along the roll axis. That
  is geometry, and it has not been looked at.

**The owner watched the animations (2026-12-22):** both balls work; the probe
fits Event Horizon better and is its ball; 12 pixels a frame still reads for
the probe; the blur regime is a speed the game will rarely reach; and
identical blur frames do not look like an animation, so they must vary.

So the blur set becomes a few variants per direction, cycled or picked so
that none repeats twice running, with nothing in them that could read as a
direction of roll. Because blur is rare, eight directions are enough, and the
threshold moves up to about 15-16.

The study's second pass built that:

- **24 blur frames:** 8 directions by 3 variants, shuffled so none repeats
  twice running. Streak ends and the glint change line by line and no two
  lines move together, so there is no phase to alias.
- **The box is 20 by 16** (it was 24 by 20), drawn offset toward the tail by
  a few pixels that depend on direction. 320 bytes a frame on VGA; the 24 are
  7,680 / 1,920 / 3,120 bytes on VGA, CGA and Hercules.
- **Blur on at 16 pixels a frame, off below 13.**
- **The probe reads over the real table art,** the bright disk and a lit
  display included (looked at on stills). Its weak ground is steel rails,
  which share its shell's colour.
- **A pole skin slides when its pole lies on the roll axis:** twelve frames
  the same. 15 degrees off is a wobble, 30 degrees off reads as rolling. So
  the game starts each ball with the pole off every axis and tips it on a
  bounce. That remedy is reasoned, not yet simulated.

### 7.5 Drawing

- **VGA:** compose off the glass, then copy once. The union of the ball's old
  and new boxes is rebuilt in spare VRAM - table pixels by latch copy, then
  the ball - and the finished rectangle is latch-copied onto the glass.
  Nothing is drawn onto the glass outside that one copy, which is the rule
  Lemmings arrived at (PERFORMANCE.md Set 161). The plan first had a
  save-under; with a single visible copy of the table that is an erase
  followed by a draw, and the gap between them shows. The disc's outline is
  the same in every frame, so the ball's draw is fixed runs per plane with no
  mask test.
- **CGA and Hercules:** Bonanza's way. Refill the box in RAM from the table
  image, compose the ball, and write the box once. No read-back from VRAM.
- **A prop changing under the ball** restores, commits the prop, saves and
  redraws. On VGA most lamp changes are palette writes and never reach this
  path.
- **Over and under:** ramps and tunnels cover the ball with flat masks keyed by
  the ball's layer. Top-down pinball needs few of them; Bonanza's isometric
  courses spent about 31% of a packed course on occluders.

## 8. Physics

- **The ball is a point.** The build tool grows every wall outward by the
  ball's radius, so the guest tests one point against a map: one byte per
  cell, zero for free, otherwise a normal index and a material. A step that
  hits nothing is one lookup.
- **Sub-steps** keep a step's travel under the wall thickness, which is what
  removes tunnelling without a speed cap.
- **Layers:** a ramp is a second, sparse map plus a layer flag on the ball,
  switched at authored entry and exit gates.
- **Flippers are analytic:** a rotating capsule, tested only when the ball is
  in the flipper's box, with a swept test across the pose change and the
  surface's velocity given to the ball. This is the part that decides whether
  it feels like pinball, so it is modelled on the host before any assembly.
- **Kickers** (bumpers, slingshots, kickbacks) are impulses along a stored
  normal. **Fields** (gravity well, magnets, slow zone) are per-step forces
  inside a rectangle.
- **Deterministic:** one input byte a step. That gives a host model in Python
  tested step for step against the guest, self-playing demos, and a check that
  every shot on a table can be reached.
- Cell size (2 or 4 pixels) is a host-model question, settled before the
  prototype. At 2 pixels a 320x600 table is 48KB of map.

### 8.1 The model as built on the host

`docs/plans/floppy-flipper/sim/`: `ffsim.py` is the reference, in integers
only; `ffsim.js` is its port, which reproduces it over 60,000 steps (780,000
values and 611 events identical); `flipper.html` was the first browser build (`web/`
is the one now). It has
been played by a script and by nobody else yet, so its feel is unjudged.

- **Formats:** position 16.8 in square units, velocity signed 8.8 a step,
  angles in 1024ths of a turn, normals 64 directions in 1.14. A map cell is a
  byte: material in the top two bits, normal in the low six.
- **The map is 2 by 2 cells, 48,000 bytes a level.** 4 by 4 was tried and is
  not good enough: lanes are 18-22 pixels for a 16-pixel ball, so the centre's
  channel is narrower than one 4-pixel cell, and balls stuck and escaped.
- **Rounding matters:** a plain shift's floor acted as a force a sixth the
  size of gravity. Scaled products are rounded.
- **Constants at 140 steps a second:** gravity 6/256 a step squared; drag
  v/2048; restitution 0.45 off a wall, 0.65 off rubber, 0.35 off a flipper;
  speed clamped at 7.5 units a step; main flippers swing 57 degrees in about
  47 ms.
- **Checks, 289 minutes of scripted play:** no ball stuck, tunnelled or
  escaped; a ball cradles on each flipper; every shot in the brief was
  reached; the upper flipper hits six of the seven HORIZON targets from a
  cradle.
- **A first report that shots were hard was wrong.** A script that flipped a
  fixed delay after a release put the ramp's and orbits' windows at 7-14 ms.
  The owner, playing the same way - cradle, let the flipper down, flip as the
  ball reaches its end - made the ramp five times running, so the window is
  wider than the script said. The retune measures windows the way a person
  plays.
- **The rule for shots (the owner's):** no shot may need frame-perfect
  timing. The game should feel fun, not punishing. The working target is a
  window of at least about 60 ms - several frames - for the ramp, both orbits
  and HORIZON from the upper flipper, measured from the cradle. The hole may
  stay partly luck, which the owner found true to a real table. A shot that
  falls short is widened by geometry, not by slowing the ball. A ball that
  returns from the ramp to a cradle, so the shot can be repeated, is to be
  kept.
- **A hard flip leaves at 6.4-7.2 units a step: 26-29 pixels a displayed
  frame at half refresh.** That is above the ball's own diameter and well
  into the blur regime (section 7.4), on every hard shot rather than rarely.
  It is the strongest argument yet for drawing the ball every refresh (13-14
  pixels an image), and it is question 3 in section 20.
- **The retune after the owner's play test** (second pass, same day):
  gravity 6 to 4, the speed clamp 7.5 to 6.1 units a step, the flippers' swing
  47 ms to 64, bumper and moon kicks down by a fifth, the slingshots' kick 4.5
  to 2.7 and their trigger raised. The hardest flip from a cradle is now 5.85
  units a step - 23 pixels a frame at half refresh, down from 26-29 - and the
  ball climbs 450 lines in 0.78 s. A ball now rolls along a still flipper
  rather than hopping. The orbit feet are one-way sprung scoops that slow a
  falling ball, which reaches the flippers at 2.0 units a step. 305 minutes of
  scripted play: nothing stuck, tunnelled or escaped; the JavaScript still
  matches over 60,000 steps.
- **Timing windows from a cradle, before and after:** ramp 14 ms to 62;
  right orbit 12 to 38; left orbit 7 to 45; the hole 45 to 64 (left flipper)
  and 43 to 52 (right); HORIZON from the upper flipper 121 to 179. The ramp,
  the hole and HORIZON meet the 60 ms target; **both orbits fall short.**
- **The model could not explain the owner's five ramps in a row** against its
  own 14 ms band. One thing it does not model: the page reads the keys once a
  29 ms frame, so a press anywhere in a frame acts at the same instant.
- **The orbits still lean on a crutch:** a ball rising in an orbit lane feels
  no gravity. Geometry within this layout did not replace it. The fix the
  model proposes is to bend each lane's lowest 90 lines inward toward the
  flippers, which moves the lower stand-ups, wormhole B and the upper
  flipper's wall - a layout change for the owner to accept.
- **The rules are written down** in `../floppy-flipper/sim/RULES.md`, and the
  page now states one objective at a time, blinks that shot's lamp, holds
  messages long enough to read and keeps a short log.
- **The art and the collision agree again:** the layout is folded back into
  `ehlayout.py`, the art draws the scoops, the ramp's funnel, the gate and the
  flared guides, and the collision overlay finds no unexplained pixel.
- **The owner on the retune (2026-12-22):** the ball's speed after a hit is
  much more natural. The roll down a flipper is worse than before - rolling
  rather than hopping is right, but it does not come down the flipper well.
  The camera judders while scrolling down, snapping back several times: a bug.
  A red light shows past the flippers' ends as they flip, which may be one.
- **Control the owner asked for:** how hard a flip is should follow where the
  ball is on the flipper and how long the key is held, so that a cradle, a
  release and a slight tap while the ball is still high on the flipper passes
  it to the other flipper, as on a real table. This falls out of the
  flipper's mechanics - surface speed is angular speed times the distance
  from the pivot - provided the swing ramps up while the key is held and ends
  when it is released. It is now a scripted check.
- **The orbit lanes' feet are to bend toward the flippers** (approved), which
  should retire the no-gravity crutch.
- **The third pass (2026-12-22):**
  - **The camera judder** was the goal being chosen afresh every frame from
    three hard thresholds, so a ball near one flipped it. It is now one kept
    goal with a direction lock. A check counts direction reversals inside 12
    frames over 30,000 frames of scripted play: 591 before, 0 after.
  - **The roll down a flipper:** the grip term was a brake. A resting flipper
    now takes 0.58 s end to end (1.01 before; 0.50 with no grip at all), a
    held one 0.72 s.
  - **The red dot** past the flippers' ends was the opposite flipper's tip:
    each pose picture had been cropped from a render of all three flippers.
    Each is rendered alone now, and the build asserts every pose is one
    connected shape.
  - **The tap pass works, narrowly:** a tap of 21-43 ms, begun 0.46-0.73 s
    after the release, lands on the other flipper and is caught. The delay
    has 60-110 ms of latitude; the tap's LENGTH has only one or two steps.
    A slower first 40 ms of the stroke widens that to 36-64 ms taps with 171
    ms of latitude but cuts the orbits' windows to about 10 ms, so it is off
    by default and on a trial key (T) for the owner to feel.
  - **The orbit lanes' feet are bent** and the no-gravity crutch is gone -
    it turned out to be worth 0-2 ms. Wormhole B moved to the left side.
  - **Windows from a cradle now:** ramp 71 ms, right orbit 43, left orbit 36,
    the hole 66 and 84, HORIZON 107. **Both orbits are still under the 60 ms
    target.** They did not widen in milliseconds because the ball now rolls
    down the flipper twice as fast, so the same stretch of flipper passes in
    half the time.
  - Not understood: scripted ball time rose from 42 s to 71 s, and scripted
    orbit completions fell.
- **The owner on the third pass (2026-12-22):** it "is playing pretty well".
  The ball's speed and the roll down a flipper are right. The ramp is made
  about two tries in three, which is kept as it is. The right orbit about one
  in two. **The left orbit cannot be made: the ball enters, stops and rolls
  back out.** A tap still cannot send the ball less than about two thirds of
  the way up the table, so the flippers need a wider range of power. The
  camera no longer judders but feels "swingy"; the owner asked for several
  camera behaviours to choose between in the page.
- **The fourth pass (2026-12-22):**
  - **The left orbit was not fixed by geometry.** The model could not
    reproduce "never completes": from a cradle it completes 15 of 18
    in-window flips on the left and 18 of 18 on the right. It does show the
    owner's failure for flips that are a little early: the ball goes in
    slowly, stops near line 216 and rolls back. Three geometry trials only
    moved which delays fail. What changed is that the lane assist came back
    at a quarter of gravity, because at full gravity a shot needs 4 of the
    flipper's 5.9 units a step just to reach the arch. Of balls that enter,
    82% now complete on the left (62% before) and 73% on the right (64%).
    The crutch is therefore back, smaller.
  - **Flipper power follows where the ball is.** A 60 ms stroke is shorter
    than any human tap, so tap length alone cannot set strength; slowing
    every stroke cut the orbits' windows to nothing. Instead, the ball's
    distance from the pivot when the key goes down caps the stroke's speed,
    and a capped stroke is slow enough that tap length counts. A ball in the
    hub-side third gets a pass or a soft lob (7-163 lines for 60-80 ms taps);
    from 12 units out the shot is full. The hardest flip is 5.78.
  - **Cost of that:** the hole's windows fell to 26 and 21 ms (66 and 84
    before), because its shots came from the hub side, which is now soft.
  - **Five cameras** can be switched in the page (K): lattice, dead zone,
    look-ahead, the third pass's goal-and-lock, and a lead camera. None
    reverses inside 12 frames over 20,000 frames of scripted play.
  - **The "purple thing pinned on top"** was the ramp's mouth funnel, which
    the third pass had enlarged. It lost its brass line and gained a sill,
    posts and a cast shadow. The lead's view of the result is that it still
    reads as laid over the hole's frame; the owner is asked.
  - **The lower table** has chase lights in the inlane guides, along the
    apron and up the plunger lane, slingshot starbursts on the bumper cycle
    and 34 status lights on the twinkle - all on existing colours, so they
    cost nothing more at run time. Still 144 of 160.
- **(Superseded) The play layout has drifted from the art's.** To make the table play, the
  model moved the upper flipper's tip, wormhole B, the slingshots' lower
  corners and the moon's arc, added one-way flaps at the orbits' feet and a
  funnel at the ramp's mouth, and added a weaker gravity inside the orbit
  lanes without which no orbit completes. `ehlayout.py` does not have these
  yet; folding them back, and flaring the orbit mouths so the lane gravity
  can go, is owed before the art is redrawn.

## 9. Colour and art

### 9.1 The rule

The 256-colour VGA table is the game. CGA and Hercules are reductions made on
the host at build time. Regulus Run's version of the rule: colour added later
ends up as four colours and a few add-ons.

**Detail is free at run time, and not free elsewhere.** The table is scrolled
by the hardware, and a streamed row costs the same whatever is in it, so rich
art costs no cycles. It does cost: disk, since busy art packs worse;
legibility, since the ball and the walls must stand out from the floor on
every card; and flat ground wherever a palette-posed prop sits (9.3).

### 9.2 The palette map

| indices | use |
|---|---|
| 0-63 | table art. Rewritten as a set for moods: dim, flash, lights-out, fades, alarm tint |
| 64-79 | the ball, so skins and glow are palette changes |
| 80-95 | LED display shades |
| 96-255 | allocated per table by the build tool: lamps, colour cycles, palette-posed props |

The exact split is settled in the concept phase from Event Horizon's lamp and
cycle counts, and pinned in the contract.

### 9.3 Palette animation

**A palette change costs per colour changed. It does not depend on how many
pixels use that colour, where on the table they are, or whether they are on
screen.** A gradient flowing through one bumper and a chase of stars across the
whole table cost the same if they cycle the same number of colours.

- **114 clk a colour by an unrolled writer, 165 by a loop** [measured: probe
  P3, `docs/reports/FLIPPER-PROBE-P1-P3-2026-12-22.md`; a floor for the card].
  Writes go in vertical blanking, because some cards sparkle when the DAC is
  written during display. From the start of sync to the first displayed line
  is about 5,600 clk, room for **about 49 colours** unrolled. A frame is two
  refreshes, so about 98 a frame across both windows. The first estimate here
  was 70 a refresh.
- A **palette wheel** schedules them: each cycle has a step period, the build
  tool staggers the cycles, and it rejects a table whose worst frame exceeds
  the budget.

| kind | example | cost |
|---|---|---|
| lamp | an insert that is off, dim or lit | 1-2 colours per change |
| cycle | a chase string, a marquee, the accretion disk's swirl, a gradient flowing through a bumper or along an arrow | its length in colours, per step |
| mood | lights-out, a flash, a fade between attract and play | up to 64 colours, spread over frames if need be |
| palette pose | a drop target or gate flap drawn as overlapping poses in separate colours | a few colours per change; flat-coloured parts over flat ground only |

**The ambient tier** (the owner's addition): cycles that make the table feel
alive but carry no rule - flowing gradients, table-wide star chasers,
breathing glows. On VGA they are nearly free. On CGA and Hercules each would
be a pixel redraw, so they are the wheel's lowest class there: drawn from
leftover idle time, at a lower rate, in fewer poses, or authored static. A
cycle's step must stay under a quarter of its length per displayed step, the
same aliasing rule as the ball, and the build tool checks it.

**Not possible by palette:** flippers, the ball and the display's dots. Those
are pixels on every card.

### 9.4 Master art and reductions

- **The master** is a painting at twice the VGA size (640x1200 for a standard
  table), in two renders: all lamps off, and all lamps lit. The build tool
  diffs them to find each lamp's pixels.
- **VGA:** reduce to 320x600 and quantise to the 64 table colours; assign lamp
  and cycle pixels their own indices.
- **CGA's palette is chosen per table.** Event Horizon's first art uses black,
  cyan, red and white (the card's third set), because a red and white disk
  reads as hot. Whether `FSXM_CGA320` can be put into that set, and what an
  EGA or VGA shows for it, is unchecked; cyan, magenta and white is the
  fallback and the same pixels.
- **CGA:** each of the 64 table colours belongs to a material group. The
  group's hue pair and dither pattern are pinned by hand; the level within the
  group follows luminance. Regulus found that a fully automatic search maps
  every dark colour to the same black and white dither. The palette and
  background colour are chosen per table.
- **Hercules:** reduce from the master at Hercules resolution; pattern from
  luminance, with hand-chosen textures for materials whose identity is hue.
- **Lamps on CGA and Hercules** are two or three small poses cut from the lit
  and unlit renders.
- **Artwork is source** (the wave workflow's rule): the selected image and its
  exact prompt are kept in the tree, and a deterministic host converter makes
  every runtime asset. No generation service is in `make` or on the guest.

## 10. The wheel and the props

### 10.1 The model

Bonanza's lane, generalised: a rectangle of the background model with N
poses. A commit writes the pose into the model and onto the glass.

| class | meaning | examples |
|---|---|---|
| MUST | changes a collision; drawn the frame it happens | flippers, drop targets, gates, posts |
| FAST | a reaction the player is watching | bumper flash, slingshot kick, spinner |
| SLOW | scheduled from idle time | lamp chases on CGA and Hercules, the display |
| AMBIENT | best effort | section 9.3's extras on CGA and Hercules |

- A free-running pose is a function of the step clock, so a late lane is late,
  never slow.
- An off-screen lane updates its state only. On CGA and Hercules its pose is
  written into the RAM image before its rows enter the view.
- Commit cost is calibrated at launch and a commit starts only if it will
  finish before retrace, as in Bonanza. Its measured figures: a 24x24 commit
  8.9k clk on CGA, the walk 1.8-2.6k a frame [measured: Bonanza].

### 10.2 The catalogue

Every prop below is plausible within the model. "Palette" means VGA draws it
with no pixel work.

| prop | collides | VGA | CGA / Hercules | class |
|---|---|---|---|---|
| flipper (and a third, upper flipper) | swept capsule | 5-6 poses from the sheet | poses | MUST |
| plunger, with skill shot | launch | poses | poses | MUST |
| pop bumper | circle kick | palette flash, cap in 2 poses | 2 poses | FAST |
| slingshot | segment kick | 2 poses | 2 poses | FAST |
| kickback, ball saver | kick | palette lamp | 2 poses | FAST |
| stand-up target | wall, scores | palette lamp | 2 poses | FAST |
| drop-target bank (letter cards) | wall until down | palette pose, or 2-3 poses | 2-3 poses | MUST |
| bash toy with damage stages | wall | 3-4 poses | 3-4 poses | MUST |
| rollover lane, with lane change | none | palette lamp | 2 poses | SLOW |
| inlane and outlane switches, star rollovers | none | palette lamp | 2 poses | SLOW |
| spinner | none | palette pose or 4 poses, blur pose at speed | 4 poses | FAST |
| one-way gate, diverter, up-down post | map patch | 2 poses | 2 poses | MUST |
| saucer, scoop, kick-out hole | capture, hold, eject | lamp | lamp | MUST |
| subway (hidden passage) | ball vanishes, travels on a timer, reappears | lamps along the route | lamps | MUST |
| ball lock | capture | static ball sprites | static | MUST |
| ramp and wire rail | second layer | art, over-masks | art, over-masks | none |
| magnet, gravity well, slow zone | force field | palette cycle | 2 poses or static | AMBIENT |
| turntable | adds sideways speed | palette cycle or 4 poses | 2-4 poses | SLOW |
| orbiting moon on a fixed path | circle kick at authored positions | a few positions from the sheet | fewer positions | FAST |
| insert lamps, arrows, bonus ladder | none | palette | 2 poses | SLOW |
| chase strings, marquee, star chasers | none | palette cycle | few poses or static | AMBIENT |
| flashers, lights-out, general lighting | none | palette mood | border flash or nothing | AMBIENT |

Multiball is not planned. Locked and reserve balls are static sprites.

## 11. The LED display

- **64x32 dots**, two per table, in one of two sizes, chosen with the
  placement:
  - **4 pixels a dot, 256 wide.** One dot is exactly one byte on VGA (one
    address across four planes) and on CGA (four 2-bit pixels). There is room
    for a dark gap, so it looks like a dot matrix.
  - **2 pixels a dot, 128 wide.** On VGA a row is still 64 writes, in two
    passes under two plane masks; on CGA and Hercules two dots share a byte,
    so a row is 32. No gap fits, so it looks like a small panel rather than a
    dot matrix.
  - Dot height (1 or 2 lines, and whether a dark line separates rows) is
    chosen from mock-ups in the concept phase.
- **A display may be shorter than 32 dots.** The owner's point: a glass
  display takes floor, and less height leaves more for mechanics and art.
  Five heights were mocked up, and **Event Horizon uses 64x24** (48 lines):
  score, status line and bar still read as three rows.
- **Every other line is a sanctioned saving.** Lighting one line of each
  two-line dot row and leaving the other dark looks like an LED panel and
  halves the rows written. The owner accepts it as an art choice, so it is
  the first lever if the display's rows cost too much.
- **A display may sit anywhere on the floor, on an 8-pixel boundary.** Eight,
  not four, because of the EGA arm: a planar byte there is 8 pixels, while
  VGA's address, CGA's byte and Hercules's byte are each 4 world pixels. On
  that boundary a row of dots is whole bytes on every card, so an offset
  costs nothing. It need not be centred, which frees a table's centre lane or
  lets a display sit beside a toy rather than under it.
- **Never both on screen** (the owner's rule: the game cannot afford to draw
  two). The two displays sit at least one view height (200 lines) apart, so no
  camera position shows both, and the dot budget is one display's.
- **Set into the art.** Each display is something the table would have: a
  monitor, a viewport, a marquee, a gauge panel. Its position is the table
  designer's, under two aims: each rest framing of the camera shows one whole
  display where the art allows, and the gap between them is as close to one
  view height as the art allows, so that part of one is usually in view.
- **Two placements are prototyped, and the choice is made on measured cost**
  (the owner's decision):
  - **Glass:** a 128-wide panel set into the floor, which the ball rolls
    over. It is in view during play and gives up no playfield, and it is part
    of the table's world. Its cost is the display changing under the ball:
    on those frames the ball is restored, the dots written, and the ball saved
    and redrawn.
  - **Edge:** a 256-wide band above the top arch and below the flippers. No
    ball or lane crosses it, so it is the cheapest to draw. Its costs are the
    owner's two concerns: it is off the screen for most of active play, and
    it spends screen on something that is not table. The held-ball camera
    rule (section 5.2) is what it leans on.
  - A 256-wide band cannot sit on the floor: the playfield is about 284
    between its walls, with a lane down each side.
- **It is part of the table**, so scrolling it is free. A ball crossing it
  uses the same path as a ball crossing a lamp.
- **One logical stream for every card:** frames are 2 bits a dot, decoded into
  a 512-byte RAM canvas, then expanded by each card's dot writer. On VGA the
  shades are palette entries, so a 16-level or coloured display costs nothing
  more. On the 1-bit card, brightness becomes dot size.
- **Only the display in view is drawn.** The other one is repainted in full
  from the canvas as its rows approach the view, spread over a few frames.
- **Scenes are scripts**, as on a real machine: text, score, small cels moved
  by the script, wipes and scrollers cost code rather than data. Video clips
  are the exception, a handful per table at about 4-5KB each [estimate],
  10-15 frames a second.
- **The encoder enforces the budget:** it rejects a clip or scene whose worst
  frame changes more dots than the per-frame allowance. A full repaint is
  4,096 byte writes, about 60-80k clk [estimate], so the allowance matters.
- The Video Player's `vd_native` takes a surface segment and an origin and has
  no fullscreen dependency; it is the candidate decoder, with a new small
  layout in `tools/os88vid.py`. At this size raw or simply packed frames may
  beat its fixed 1,214 clk per frame [measured: video plan]; P6 decides.
- **Measured (probe P6, `docs/reports/FLIPPER-PROBE-P6-2026-12-22.md`):** the
  module is `apps/flipper/ffdmd.inc`, 2,882 bytes for all three cards, and
  2,880 finished frames matched a host rendering of the canvas with no wrong
  pixel. Its costs are higher than this plan allowed for:
  - **Decoding a clip frame** is 3.2k clocks for the lightest clip and 13.7k
    mean, 18.0k worst, for the wormhole. The Video Player's lists were only
    4% faster than raw spans: the per-row bookkeeping dominates.
  - **Writing the whole display** is 48k clocks on CGA lighting every other
    line and 84k lighting every line; 73k to 174k on Hercules; 80k to 97k on
    VGA (floors). Through the table image and the ring, as the game must on
    the 6845 cards, it is dearer still.
  - **A score update** is 7.7k to draw and 8.6k-28.6k to write.
  - **Inside a 15k-clock frame, only the lightest clip keeps up.** At that
    budget on CGA the launch clip is whole on time for 95% of its frames, the
    lock 72%, the wormhole none.
  - **So clips belong where the ball is held** - a capture, a lock, a
    wormhole's transit - when there is no ball to draw and a held ball's
    physics is 3.6k a step, and the frame is nearly all the display's. During
    play the display shows the score and short messages, written a few rows a
    frame.
  - All seven clips are 27,689 bytes together, held in RAM.
  - **A hold lasts as long as its clip (the owner, 2026-12-22).** The clips
    were 2 to 3 s and the holds 1.5 s (the hole) and 0.7 s (a wormhole), so
    only a lock's clips played to their end. The wormhole's clip is cut to
    2.5 s and the wormhole holds the ball 2.5 s; the hole holds it for the
    whole of the black hole's clip, 3.0 s. Both are the model's constants
    (`WORM_HOLD`, `HOLE_HOLD`), so every card and the browser build agree.
  - **The play clocks stop while the table holds the ball** (mode time, ball
    save, skill shot). A hold three seconds long would otherwise take a
    seventh of a 20-second mode each time the hole is shot. This follows
    from the holds; it was not asked for by name.
- **Video mode:** a mini-game played on the display while the ball is held.
  With no ball to draw it is nearly free.

## 12. Sound

- **Built and chosen (2026-12-22):** the sound module is
  `apps/flipper/ffsnd.inc`, Bonanza's sequencer ported; four candidate songs
  were written for both devices and **the owner chose the third, Gravity
  Well** (A minor, 164 bpm, a chase), whose speaker version they also liked.
  Each of the five modes and the Singularity gets a short cut-in theme in the
  same idiom, switched on a bar line. Effects use the one effects channel by
  priority. The sequencer measured 3.8-4.6k clocks a frame on the speaker and
  6.2-8.0k on AdLib, with worst calls of 17.6k and 32.1k.
- PC speaker effects through `OSAPI_SND_TONE` (SPEC.md 34.3), with priorities.
- AdLib music and effects through `SOUND.DRV` when present. Regulus plays
  music in combat for 1.6-9.2% of the machine [measured: REGULUS-SPEC 14.6].
- Sound Blaster one-shot clips through `apps/os88sbmix.inc` (SPEC.md 143.4)
  are a later option, priced before adoption.
- Bonanza's sequencer is the starting point; it already has a `pinball.bmu`.

## 13. Parts, segments and memory

### 13.1 The shape

| part | holds | lifetime |
|---|---|---|
| spine (primary segment) | identity, the window and its callbacks, the bracket, the loop driver, every `OSAPI_*` call | always |
| shell | the windowed menus: table select, settings, scores | window only |
| engine | physics, camera, wheel, ball, display, sound sequencer | play |
| video, one of three | the card's row stream, box, prop commit, dot writer, palette | play |
| load | table unpack, VRAM upload, ball generation | dropped after loading |
| rules, from the table file | the table's modes and scoring, as a compiled script the engine interprets (section 14) | play |
| data segments | table image (CGA, Hercules), collision map, ball frames, prop sheet, display canvas and scenes, music | play |

### 13.2 Rules from day one

These are Regulus Run's lessons, each of which it learned by retrofit
(`docs/REGULUS-SPEC.md` sections 2, 3 and 7):

1. **Derive segment sizes; never budget them by hand.** Regulus re-tuned
   hand-kept slots upward four times.
2. **Watch at 40KB, fail at the real 64KB,** so a split is planned rather than
   forced.
3. **Split by subject, never through shared code.** Regulus split one module
   in three because it was full, raised its memory doing it, and merged it
   back.
4. **A module may call any module resident whenever it runs,** through links
   the spine writes. "Modules never call each other" cost Regulus about 15KB
   of duplicated source.
5. **Ratchet duplicated code from the first commit,** with a tool and a
   per-file allowance.
6. **Pool per-card needs:** size shared blocks to the worst machine, not the
   sum of the worst pieces.
7. **Price crossings:** a far call is about 280 clk; budget them per frame and
   allow none inside a loop.
8. **One ABI number** for the module header, the table file and the rules
   hooks, checked at load.
9. **A fetch inside the bracket is silent** (`OP_HUSH`, SPEC.md 20.12.9.7), or
   a refusal toast draws into the game's framebuffer.
10. **Identity stays in the primary segment** (SPEC.md 20.12): the entry proc,
    window, callbacks and worker.
11. **Declare the region movable** where the window exists, or register the
    reason (SPEC.md 66).
12. **No self-modifying or compiled-sprite code.** It cannot run on kern_mega.

### 13.3 Memory [estimate]

| | VGA | CGA | Hercules |
|---|---|---|---|
| table image in RAM | none after upload | 48KB | about 75KB at 80 bytes a row and 1.56 lines a line (over one segment; rows never straddle 64KB) |
| collision map | 12-48KB | 12-48KB | 12-48KB |
| ball frames | up to 51KB | up to 16KB | up to 30KB |
| engine, video, rules, canvas, music | about 80KB | about 80KB | about 80KB |

The design target is the 640KB machine. The floor is measured once the first
table loads, and stated in the contract.

## 14. The table file

- **One sidecar file per table**, with an ABI number and a directory of
  chunks: header, collision map and layers, prop list, camera framings,
  rules module, one art kit per card, display scenes and clips, music.
- A machine reads only its own card's kit. Chunks are laid out so a load is
  few, contiguous reads (an `int 13h` call is about 400 ms on the XT whatever
  it moves).
- **Decided 2026-12-23: rules are 8086 code in each table's own file**
  (FLIPPER-SPEC 85), held step for step to a host model that the browser page
  runs too. The owner left the choice to the build: what exists works and is
  fast, and the model does the job the script was wanted for, which was one
  source of truth for the page and the game. What follows is the plan it
  replaces.
- **Rules are a compiled script, not 8086 code** (the owner's decision,
  2026-12-22; the browser build is the reason). A table's rules are events and
  actions: a switch closes, a timer ends, a mode starts; score, light a lamp,
  start a scene, drop a target, change a state. One rules source is compiled
  once and interpreted by three runtimes: the guest, the host model and the
  browser build. Rules run on events, not per frame, so the interpreter's cost
  is small.
  - If rules were 8086 modules, as Bonanza's families are, every table's rules
    would have to be written a second time for the browser and kept in step by
    hand.
  - A table may still carry a small native hook module for a toy the script
    cannot express. Such a toy needs a second implementation in the browser
    build, so it is the exception and is counted.
  - The engine owns physics, drawing and scheduling; a table owns only its
    rules.
- **Size [estimate]:** about 100-140KB a table for all three cards. A 360KB
  disk is 354 clusters, so the 360KB set is several disks (engine plus one
  table, then two tables a disk) and a 1.44MB disk can hold everything.
  Tables load between games, so a swap never interrupts play.
- Settings and per-table high scores go in `SYSTEM\APPDATA` through
  `apps/os88data.inc`, tolerating a missing folder.
- How the disks are named, built and listed (`$(SHIPIMGS)`, the installer, all
  four geometries) is decided when the first table plays, not now.

**Is the format optimal? (the owner asked, 2026-12-22.)** No:
`docs/reports/FLIPPER-TABLE-FILE-2026-12-22.md`. The VGA art packs 32KB
smaller in pixel order than in the plane order it is stored in, with the
same decoder, and the clips are on the disk twice (15.8KB) because the
Hercules carries its own copy. Both are queued for an engine round. A
stronger packer would save 45KB more and add about ten seconds to a VGA
load, and is not wanted while a table fits.

## 15. The shell

- **The window** (Clear Skies and Wire Arena are the patterns): an attract
  picture, a table list with each table's picture and best score, and an
  operator page - balls per game, difficulty, tilt sensitivity, flipper keys,
  sound device, camera and fine-scroll options, ball skin. Standard controls,
  redrawn only where changed, with a face for the 1-bit cards. An About
  handler from the start.
- **Fullscreen attract:** the camera flies over the table with a lamp show and
  the display cycling scores and titles, then a self-playing demo from the
  deterministic physics. Hardware scrolling makes the flyover nearly free.
- **The window, asked for by the owner (2026-12-22):** "Table selection (for
  disks over 360k), table art per adapter (or one color art that can
  adapt), options configuration, a play button... I want something that
  looks good on the desktop. Also a standard about dialog. Contributed by
  Elendilon." A prototype is being built in the package, on its own
  worktree, with screenshots on VGA, CGA and Hercules as the preview.
  **The owner on the preview: "Right direction."** A marquee in the
  display's dot font, the table's picture as a cut-out (the upper display
  and the black hole), the list, a score read-out, Options and Play, on
  two pages because CGA's 200 lines hold no more. Still owed before it
  ships: its costs (the 360KB disk at 337 of 354 clusters before the
  storage changes, 9.0 s to open against 7.0, a launch 1.3 to 1.8 s
  slower, 2.3 to 3.4 s to come back from a game), EGA looked at, a real
  game over, and best scores across disks.
- **The tables' page, smartened for the first release (2026-12-24).** The
  owner asked for something that looks made on purpose and was given three
  looks, in the package and on the three cards: the old page squared up and
  framed, a black backbox with speakers, and white cards on a dotted apron.
  **"Lets go for 3/apron": "the background shading on 3 ties it together
  well"**; of the backbox, that "the white button box and more compact
  letters don't work as well". With it, asked for in the same breath: the
  ground laid once, and the window's pixels kept by the kernel for a raise.
  FLIPPER-SPEC 57.3 and 57.9 are what it is. No new artwork. The other two
  are in the history (6da5ce253).
- **Attract, as the owner asked for it (2026-12-22):** whenever no game is
  being played the view scrolls up at the camera's slowest speed, stops for
  half a second at the top, scrolls down, stops half a second, and repeats.
  Every lamp group blinks through a quick sequence within itself (the
  multipliers are one group), as a real machine does. Lamps are palette
  entries on VGA and nearly free; on CGA and Hercules they are small
  rectangles, and the patterns are bounded so those cards can pay.
  `../floppy-flipper/sim/ATTRACT.md` is to be the rule, with the patterns as
  data in the table file. The self-playing demo above is not part of this.
- **Help (the owner, 2026-12-22):** H opens a set of pages to turn through:
  one of basic controls, then a walk through every feature and mode of the
  table. A page is data in the table file - "draw this rectangle of the
  table at this place", text beside it, and a mark drawn over the art to
  point at the thing - so the help reuses the plate already in memory and
  costs a few kilobytes, not a picture per page.
  `../floppy-flipper/sim/HELP.md` is to be the format.
- **Controls:** both Shift keys as flippers through `OSAPI_KEY_MAP`
  (SPEC.md 9.7.3), with alternatives for keyboards that send fake shifts;
  plunger; nudge left, right and up, with tilt warnings on the display.
  The joystick (SPEC.md 137) is optional: one read is 1.5-2.9 ms with
  interrupts off, so it is polled rarely or left out.
- Up to four players in turn, which costs rules and nothing else.

## 16. The tables

### 16.1 Event Horizon

An original deep-space table built around a black hole.

- **Centre:** the hole itself, a capture with a gravity well around it. Its
  accretion disk swirls by palette cycle.
- **Shots:** an orbit loop around the disk, a ramp slingshotting behind the
  hole, a wormhole subway joining the top and bottom of the table, a
  drop-target bank spelling a word, a bank of bumpers as a star cluster, a
  moon on a fixed orbit.
- **Modes (candidates):** a time-dilation zone where the ball slows; gravity
  drawn toward the hole instead of down the table; lights-out, where only
  lit lamps show (a palette mood); a final mode for completing the rest.
- **Display:** a handful of clips (capture, jackpot, the final mode), scripted
  scenes for everything else, and a dodge-the-debris video mode.

### 16.2 The other four

Working titles; none is final. Each pitch names what the table is built
around and what it leans on in the engine, because a theme is worth having
only if its signature toy is cheap on the machine.

**Boot Sector - retro computing.** The playfield is the inside of a 1980s
personal computer, seen from above: a motherboard for a floor, ribbon cables
for ramps, expansion slots for the top lanes. The centre toy is a floppy
drive: shots feed disks into its slot (the ball lock), and its spindle is the
table's spinner. A bank of keyboard keys are the drop targets, spelling a
word. The bonus ladder is a memory count, climbing the way a power-on memory
test does. The upper display is the machine's own monitor, set into the
playfield, and most of its scenes are text at a prompt - the cheapest kind of
scene there is. Modes are the things that used to go wrong: a virus to bash
out, a disk to format against a timer, a parity error for a tilt. The sound is
the PC speaker being a PC speaker, power-on beep included. Generic hardware
only: no maker's name, logo or product.
**Four larger designs for this table, painted and with their palette
animation running, are in [FLOPPY-FLIPPER-RETRO.md](FLOPPY-FLIPPER-RETRO.md);
the owner chose 640K, and it is built.**
*Leans on:* text scenes, palette lamps for the board's lights, a palette cycle
for the spinning disk and drive lamp. Nothing here is expensive on any card,
and four colours and green-screen mono suit the subject.

**Fathom - deep sea.** A research station on the sea floor, lit by its own
lamps and by the animals around it. The ball is a diving bell. The top of the
table is the station (airlock lanes, a moon-pool scoop, a docking ramp); the
bottom is open water above a trench. Currents are force fields that push the
ball sideways through marked channels, so a shot can be bent. A sonar scope is
one display and sweeps by palette cycle; a depth gauge is the bonus ladder. An
anglerfish's lure is a lamp over a capture hole, and jellyfish are the
bumpers, pulsing. The signature mode is a blackout: the station's power fails
and only the living lights show, until the generators are restarted shot by
shot. A giant squid holds the ball for the video mode.
*Leans on:* force fields, palette lamps and cycles (pulses, the sonar sweep,
drifting light), a mood change for the blackout. On CGA and Hercules the
pulses become two-pose lamps and the sweep a few poses.

**Midway - carnival.** A fairground at night. Marquee bulbs chase around
every edge of the table and around each stall. The stalls are the shots: a
shooting gallery whose targets ride a fixed track, a high striker - a straight
lane where the ball's measured speed lights a ladder of lamps up to the bell -
a carousel turntable that throws the ball out sideways, a wheel of fortune
whose spin picks a prize on the display, and a clown's mouth for a scoop.
Tickets are the bonus. The displays are the ticket booth's sign and the prize
counter's. The final mode is the fireworks show.
*Leans on:* the ambient tier harder than any other table - the chasing bulbs
are table-wide palette cycles on VGA, nearly free there, and a few slow lanes
or still lights on CGA and Hercules. The high striker needs only a speed
reading and lamps.

**Mainspring - clockwork.** The inside of a great clock: brass, steel and
jewel bearings. Trains of meshing gears cover the floor. A pendulum swings
across a lane and blocks it for half of each swing, so the shot behind it is a
timing shot. The escapement is the bumper cluster, and it ticks. Winding the
mainspring (the spinner) stores turns that a later shot releases as a
kickback or as speed on the great wheel, a turntable. A clock face is one
display's surround, and its hand is the mode timer; the jackpot is struck on
the hour. A door opens on the hour for the bash toy.
*Do the gears fit?* Yes, and on VGA they are the best case for palette
animation. A gear repeats every tooth, so one tooth's travel is the whole
animation: paint each rim pixel in the colour that says at which phase it is a
tooth, and cycling 8 colours turns the gear. **Every gear on the table that
meshes shares those same 8 colours**, turning opposite ways because its
colours are painted in the opposite order, so a floor full of gears costs 8
colour writes a step, 16-24 with shaded teeth [estimate]. Spokes repeat less
often than teeth and need a longer cycle of their own, or the hubs are drawn
as plain discs. On CGA and Hercules a gear is pixels: four poses cover any
gear, a commit is about 9k clk for a 24x24 gear [measured: Bonanza's rotor],
so two or three hero gears turn at a few steps a second and the rest stand
still. The pendulum is five or so poses and must-draw, like a gate.
*Leans on:* palette cycles (gears), a must-draw timed blocker (pendulum),
palette poses (the clock hand, one colour per position), a turntable.
**Four larger designs for this table, painted and with their palette
animation running, are in [FLOPPY-FLIPPER-CLOCKWORK.md](FLOPPY-FLIPPER-CLOCKWORK.md);
the owner chose a fifth, ESCAPEMENT, made from the best of them (its sections 11 and 12).**

### 16.3 The pipeline

| tool | does |
|---|---|
| table compiler | master art, lit render, collision and layer masks and a prop list in; a table file out; rejects a table over any budget |
| physics model | the reference simulation; plays a table, proves every shot reachable, records demos |
| art converter | the three reductions, deterministic |
| display encoder | scenes and clips, with the per-frame change budget |
| ball generator | the frame sets for section 7.3's chosen candidate |
| browser build | plays a compiled table in a page (16.4) |

### 16.4 The browser build

The owner wants a browser-playable build, kept working through development and
possibly put on the website later.

- **It plays the same compiled table** the guest loads: the VGA art, the
  collision map, the prop list, the camera framings, the rules script and the
  display scenes, exported by the table compiler. A table changed in one
  place changes in both.
- **It runs the same physics rules** in integers, at the VGA's step rate, and
  the same palette animation.
- **It is checked, not trusted:** the host model records a trace for a fixed
  input script, and the browser's physics must reproduce it step for step.
  That check is on demand; nothing in `make` needs a browser or node.
- **It is not the game's measure.** It says nothing about speed on the 8088
  and it does not replace a look at the real cards. Its use is layout, feel
  and rules, argued over early and cheaply.
- Its first form, in Phase A, needs no guest code at all: concept art, a
  collision mask and the flipper model.
- Publishing it anywhere is the owner's call, separately.

## 17. Other ideas, parked

Decided by the owner on 2026-12-23, for after the first release or never:

- **Spaghettification as a game on the display**: too big for the memory and the
  disk as they are; perhaps on a small table, or one that wants XMS.
- **Demos**, recorded and played back: attract's scroll does the job for now.
- **Up to four players.**
- **A choice of camera, and difficulty levels**: out of the window's options.

Earlier:

- An inspect mode: scroll freely over a table with its props labelled. Also a
  development tool.
- Ball skins chosen per table or unlocked by score.
- Score attack over the serial link, long after everything else.

## 18. Risks, and the probes that retire them

| | question | how |
|---|---|---|
| P1 | does unchained 320x200x256 with start-address scrolling work, on MartyPC's VGA and on 86Box? | **Yes on MartyPC** (2026-12-22: Event Horizon's art scrolled over its full travel, refresh 68,100 clk), **and on a real PVGA1A** in the owner's 286 (the same day: scrolling worked). 86Box not yet run |
| P2 | does R5 move the picture on CGA and Hercules, and how does it look? | **Yes on MartyPC, exactly one scan line a frame on both cards** (2026-12-22). A real monitor has not seen it; the probe floppy is for that |
| P3 | what does a colour write cost, how many fit in blanking, and is there sparkle? | **114 clk unrolled, 165 looped; about 49 fit a blanking window** (2026-12-22, a floor). **No flicker or shimmer on a real PVGA1A** with either writer - but in a 286, which is several times faster than the target, so its writes end sooner |
| P4 | what do ball candidates A, B and C cost on each card, and how do they LOOK at speed? | cost by cycle count, look by frame strips |
| P5 | what does a row stream and a ball box cost from a flat RAM image on CGA and Hercules? | **Rows: 4.2k clk a CGA row pair, 8.3k a Hercules row** (2026-12-22; Bonanza's were 6.9k and 11.2k). The ball's box is not yet measured |
| P6 | what does the display cost: full repaint, typical scene, which decoder - and, for a glass display, a scene changing under the ball in the flipper zone? | **Measured 2026-12-22** (section 11): a clip frame's decode 3.2k-18k clk, a whole display 48k-174k. A scene changing under the ball is not measured yet; that needs the engine |
| P7 | does the worst frame fit at the refresh rate? (section 6.3) | the gate for a refresh-rate ball |
| P8 | does a Hercules table image over 64KB stream cleanly? | **Yes, from one claim in real mode** (2026-12-22). kern_mega needs another way to find a line |
| P9 | do both Shift keys read cleanly through `OSAPI_KEY_MAP`, on an enhanced keyboard too? | a key probe |
| P10 | on an EGA: does mode 0Dh scroll by start address, and does the CGA arm's ring behave there? | 86Box only |

Standing risks no probe retires:

- **The flipper model** decides the game. It is settled on the host model
  before the prototype.
- **Art volume.** Five tables, each with a master, a lit render and three
  reductions with hand-pinned groups, is more work than the code.
- **Estimates run generous.** Every design choice above that depends on one is
  held until its probe reports.
- **Real hardware.** Bonanza's VGA arm never ran on a real card. Field runs
  follow `docs/FIELD-MACHINES.md`.

## 19. Phases and stories

A story is ticked only when it works and its check has been run.

### Phase A - on paper: concept art and table planning

- [x] A1. Event Horizon's design brief
  ([FLOPPY-FLIPPER-EVENT-HORIZON.md](FLOPPY-FLIPPER-EVENT-HORIZON.md)): built,
  its finale included (FLIPPER-SPEC 94), but for what the owner has since left out
  (section 17 here).
- [x] A2. Concept art: `../floppy-flipper/ehart.py`, computed, for all three cards.
- [x] A3. The palette map (FLIPPER-SPEC 4).
- [x] A4. Sizes: 600 lines, the ball per card, the displays' places.
- [x] A5. The physics model on the host (`../floppy-flipper/sim/ffsim.py`), played by
  the owner.
- [x] A6. The contract: `docs/FLIPPER-SPEC.md`.
- [x] A7. Pitches for the other tables (16.2); retro computing became 640K, and
  clockwork has [a design of its own](FLOPPY-FLIPPER-CLOCKWORK.md).
- [x] A8. The browser build (16.4).
- [x] A9. The rules script: decided against (section 14).

### Phase B - probes

- [x] P1 to P3, P5, P6 and P8 ran as probes (`tests/ffprobe/`, `docs/reports/FLIPPER-PROBE-*`).
  P4 and P9 were measured in the engine itself (FLIPPER-SPEC 10, 22, 27).
- [x] P7, a ball every refresh: no. Half refresh is the rate on this machine
  (FLIPPER-SPEC 17, 92.1).
- [x] P10, the ring on an EGA: it holds, on 86Box (FLIPPER-SPEC 97.6). The EGA's own arm
  was not begun.

### Phase C - the prototype

- [x] Overtaken: the engine's milestones (6.2.1 on) were built on Event Horizon
  itself.

### Four tracks (later the same day)

The owner widened the parallel work after the first engine build ran on
their machines (86Box as a 5150 with a VGA, and a real 286: "it runs, and the
ball does roll"):

- **Table:** the left orbit, flipper power with a usable range, camera
  prototypes to choose between, the ramp made to look part of the table
  rather than pinned on top of it, and palette animation in the flipper zone
  from existing cycles and the spare colours.
- **Engine, milestone E2:** the physics ported from the host model line for
  line and proved against it step for step, the flippers as sprites, real
  keys - with everything the physics needs coming through the table file
  from the same files the browser build uses, so both sides stay editable.
  An optimisation pass on the VGA compose and the ball's pole arithmetic
  follows it, and is not to hold anything up.
- **Display:** the LED display as a module of its own
  (`apps/flipper/ffdmd.inc`) with the minimal part of the Video Player's
  decoder, a clip encoder that enforces a per-frame budget, and a standalone
  probe (P6). Clips are all held in RAM; nothing streams from disk.
- **Clips:** a wormhole flight, a fall into the black hole and a few more,
  computed at 64x24 in four levels (`docs/plans/floppy-flipper/clips/`).

### Two tracks (from 2026-12-22)

The owner's direction: work on the table and its physics in the host model
while the engine is built in the OS, in parallel.

- **Table track:** the host model and browser build under
  `docs/plans/floppy-flipper/sim/` - feel, layout, rules, art.
- **Engine track:** the package itself, `apps/flipper/`, with its contract
  `docs/FLIPPER-SPEC.md`, its parts and table file, and its measurements.
  Milestone E1 is the table scrolling under the plan's camera on all three
  cards with the ball drawn along a scripted path, and every part of the
  frame measured. **E1 is built and measured (section 6.2.1).** The owner ran it in
  86Box (a 5150 with a VGA) and on a real 286, where it ran and the ball
  rolled; it has not run on kern_mega, an EGA, or the 5150's own CGA and
  Hercules. The physics is ported from the host model once the table
  track's constants settle; what is ported is its integer arithmetic, line
  for line.

### Waves

- [x] W1. Foundation, kern_mega included (FLIPPER-SPEC 9: both tables have run
  there, on a VGA under Bochs).
- [x] W2. Ball, physics and flippers.
- [x] W3. The wheel and the prop catalogue; the palette wheel.
- [x] W4. The display: scenes and clips. The video mode is parked (section 17).
- [x] W5. Rules and scoring; Event Horizon complete, its finale with it
  (FLIPPER-SPEC 94).
- [x] W6. Sound and music.
- [x] W7. The shell: attract, table select, options, and three best scores a table
  with initials (FLIPPER-SPEC 57, 64, 85.5, 95).
- [x] W8. The remaining tables, as far as the first release goes: 640K (FLIPPER-SPEC 70 to
  88) and ESCAPEMENT, the clockwork table (110 to 116). Deep sea and carnival were not begun.
- [ ] W9. The EGA arm: not built. (An EGA plays the CGA's picture since FLIPPER-SPEC 97.6.)
- [ ] Final pass: a pass of every `flipper-*` row and of `test-full` was made on 2026-12-24
  on 8e30985ef, before ESCAPEMENT's displays, sound and attract and before the packer
  (FLIPPER-SPEC 115, 117) were merged. The one for the release is the release's own. A real 5150 has not run it.

Each wave verifies on the host and by looking, names the `tests/suite.py` rows
that cover it, and leaves the emulator rows for the final pass, as CLAUDE.md's
Testing section requires. New rows follow `docs/WRITING-TESTS.md`.

## 20. Open questions

1. **Working titles:** Boot Sector, Fathom, Midway, Mainspring.
2. **Ball every refresh, or half rate? Answered: half rate** (FLIPPER-SPEC 17,
   92.1); every refresh stays a setting for faster machines. It was to be tried at the full rate, with
   half rate kept as an option throughout: the owner is wary of a real
   machine's speed once the wheel and its animations exist (section 6.3).

3. **CGA at 192 lines: decided.** Section 5.1 had kept all 200 at the
   owner's request; the DEAD ZONE camera wants 16 lines an image going up
   and that mechanism gives 8, so milestone 6.2.11 went to 192. The owner
   played it on a CGA machine in 86Box (2026-12-22): "192 lines is fine".

**Everything reported in the play tests below has since been built or fixed**
(FLIPPER-SPEC 54, 55, 58, 60 to 62; `sim/CHANGES.md`), but for the CGA desktop on
a VGA, which has not come back since the window landed.

**The owner's fifth play test (2026-12-22, VGA in 86Box)**, with the DEAD
ZONE camera - "We are getting decently close to a playable game!":

- "Plunge for the blinking lane" cannot be followed, the lanes being off
  screen at the plunger: the lower display is to show "PLUNGE FOR" and three
  lanes, one of them lit.
- The plunger is too strong: about half a pull already sends the ball round
  to the left orbit. And it should animate in about five steps, further
  back and smoother, the cap moving through the spring's poses.
- The palette animation stops for a third to half a second at times,
  usually at the top of the table among the bumpers. With the sound it is
  the most noticeable thing to stop, because the whole table freezes.
- The upper display overlaps the purple ramp. Move it 16 pixels left to sit
  between the two purple lanes, with the art changed to suit (the owner
  sent a mock-up); if it cannot move, its border goes under the ramp.
- The ramp's entrance again: its rails stand over the right orbit lane,
  not joined to the purple ramp's rails.
- To be researched, not built: the simplest possible occlusion, so that a
  ball under the purple rail is drawn under it. Can it be afforded at all?

**The owner on the table track's answers (2026-12-22):**

- The upper display's new place: "Perfect." (8 pixels left, not 16: the
  mock-up measured 8, and 16 ran into the left rail.)
- The ramp's entrance: "Much, much better", with two joins still to smooth
  where each flared guide meets its rail.
- **The plunger is four notches and stays so**: "Surprisingly to me, this
  is fine. It means I can, somewhat easily, pick where I want the ball to
  go; and that itself is fun." Wanted if possible: within a notch, how far
  into it the pull is picks one of several exact speeds that reach the same
  lane by different paths, so it is not the same four launches every time.
  If it cannot be done the four stay.
- **Ball save is once per real ball**: a ball served because of a ball save
  gets no save of its own. Draining on purpose after a few points and being
  served again "almost seems like a way to cheat".

**Display faults the owner reported (2026-12-22), for the next engine
round:**

- After a clip the display keeps the clip's last frame. The owner offered
  a clear built into the engine or a clear at the end of every clip; it is
  to be the engine's, so that a clip cut short is covered too.
- The display does not return to its right state unless something on it
  changes: a rule line alone, or a mode's name and "THE HOLE IS OPEN"
  standing for the whole mode.
- The upper and lower displays are often out of step. By FLIPPER-SPEC 15
  only the display in view is written and the other is repainted over
  several frames when the view reaches it. Both are to be kept current,
  the hidden one in spare time: in video memory on VGA, in the RAM picture
  on CGA and Hercules.

**Three more from the owner (2026-12-22):**

- A locked ball is drawn beside the black hole in the browser build and
  not in the game. For the engine round that ports the table track.
- The arrow for the ramp sits on a mode's name; it can move up and across
  to stand in front of the ramp. Table track.
- Too many plunger positions collect a large bonus from the top lanes by
  themselves ("one gets 4x or 5x"), which makes that pull the best shot
  whichever lane is lit. "A bit is ok." The search is to limit what a
  launch can collect unaided. Table track.

**The owner's first play on CGA (2026-12-22, 86Box):**

- On a VGA machine with the desktop set to CGA, opening the package and
  pressing Enter does nothing (a VGA game had been played earlier in that
  session). On a real CGA machine it loads. For an engine round: find it,
  and whatever the cause, a refusal must say why.
- The HORIZON letters do not change when hit. The CGA and Hercules strips
  of all seven hold two identical poses; the other 57 strips a card
  differ. Table track.
- The guards above the wormholes all but vanish on CGA. Table track.
- "The rest of the table reads quite well."

**Decided by the owner (2026-12-23):**

- **The bonus multiplier and the lit top lanes carry through the whole
  game**, not reset at each ball: "A real machine would reset per ball;
  but I kind of like the carryover; it lets you work towards something."
- The wormholes' guards on CGA: "look good."
- The ramp's arrow is to be centred on the ramp it points at, not offset
  to the mouth's left half.

**Hercules height** is taken as about 312 of the 348 lines, so circles stay
round (section 4). The owner was told and may still overturn it; the art
already assumes it.

Decided on 2026-12-22 and folded in above: EGA gets an arm; Hercules is a
centred 640-pixel field; the two displays are never on screen together and
their placement is chosen after both are prototyped; a browser build is kept
through development; table rules are a compiled script; clockwork is in;
locks release one at a time; Event Horizon's word is HORIZON.

## 21. Sources

- Bounce Bonanza, on `bounce-bonanza`: `apps/bonanza/`, section 148 of its
  SPEC.md, `docs/plans/BOUNCE-BONANZA-PLAN.md`, `-DIARY.md`, `-VGA.md`,
  `-PROPS.md`, `-OCCLUSION.md`.
- Regulus Run: `docs/REGULUS-SPEC.md`, `docs/HOW-REGULUS-WAS-BUILT.md`,
  `docs/plans/REGULUS-PLAN.md`, `tools/rrtables.py`.
- SPEC.md 53 (fullscreen), 9.7.3 (keys), 20.12 (parts), 19.9.1 (application
  data), 34 (sound), 98 (video), 101.1 and 102.1 (scrolling games).
- MartyPC at the commit pinned in `tools/martypc/UPSTREAM`:
  `crates/marty_core/src/devices/mc6845.rs` and the CGA and MDA devices.
