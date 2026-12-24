# How Floppy Flipper was built

Floppy Flipper is pinball for the 4.77 MHz 8088: three scrolling tables on VGA, CGA and
Hercules. This is the diary that was kept while it was made, from the first question on
2026-12-21 to the first release on 2026-12-24, behind
[FLOPPY-FLIPPER-PLAN.md](plans/completed/FLOPPY-FLIPPER-PLAN.md):
what was asked for, what was decided and why, what was found, and what was
actually measured. Observations and intentions are kept apart, and an entry says what was
true on its day. What the game does now is [FLIPPER-SPEC.md](FLIPPER-SPEC.md), what is still
open [FLOPPY-FLIPPER-NEXT.md](plans/FLOPPY-FLIPPER-NEXT.md). Nothing here
authorises publishing it anywhere.

## 2026-12-21 - the brief, the research and the first decisions

**Tested this day: nothing.** No code exists. Every number quoted came from
another game's documents or from arithmetic.

### What was asked for

A pinball game for the 4.77 MHz 8088 with vertically scrolling tables, a wheel
of animated props, a smooth 30 fps, an LED display built into the table that
shows scores and short low-resolution videos, about five tables starting with
Event Horizon, an attract screen, and a windowed settings and table-select
menu. Designed for VGA colour with CGA and Hercules as conversions, and for
multiple parts and segments from the start.

### What the research found

- **Bounce Bonanza already scrolls by CRTC start address** on CGA, Hercules
  and VGA, with no copy. A vertical-only table is a simpler case of it.
- **Its fast-ball fault was temporal aliasing.** The ball texture repeats
  every 8 pixels, so 4 or more pixels a frame has no readable direction. It
  was found four times and never cured, only hidden by slowing the ball or
  capping the displayed spin.
- **Its "wheel" is a deadline scheduler** for small animated rectangles, paid
  from measured idle time, with the background model always holding the pose
  that is drawn.
- **Its VGA arm is the trap the owner named:** CGA's four colours as the
  master, converted at load.
- **A ghost or second ball did not fit there:** a second composed box
  measured +15-17k clk on CGA.
- **The fullscreen contract hands the video hardware to the package**
  (SPEC.md 53.7), and four shipped games already scroll by start address, so
  no kernel change is needed.
- **Regulus Run's parts lessons were all learned by retrofit:** hand-kept
  segment sizes re-tuned four times, a module split through shared code and
  merged back, about 15KB of duplicated source from a rule that modules never
  call each other.
- **The Video Player's decoder is separable** from its fullscreen presentation.

### What the owner decided, and why

- **The camera targets an area and does not track the ball.** Bonanza showed
  that tracking moves in stuttery steps on the cards with coarse scroll steps.
- **VGA is 320x200 in 256 colours.** It shares CGA's pixel grid and leaves
  more spare video memory, and palette changes can animate props cheaply - the
  owner's comparison was the cycling backgrounds of console platform games.
- **Palette animation also carries "extra" ambient animation on VGA** -
  gradients flowing through a bumper, an animated arrow, table-wide star
  chasers - that the other cards may not afford. A palette change costs per
  colour changed, whatever the pixel count.
- **CGA is 320x200 in four colours, as a reduction.**
- **Refresh-rate ball only if it reliably leaves room.** The owner expects
  first estimates to be generous and noted that a pinball table has more
  moving parts, packed closer, than Bonanza's levels.
- **Both ball approaches get prototyped and priced.** A recognisable pattern
  such as a globe of Earth is wanted; arbitrary decals are not required.
- **The display is 64x32 dots, with very few clips per table.**
- **No multiball is expected;** locked and reserve balls are.
- **Tables are sidecar files.** Regulus needed one disk because its loads fell
  inside play; a pinball table loads between games.
- **Concept art and table planning come before a prototype,** because what a
  prototype settles is expensive to change afterwards.

### A find from the owner

Register R5 of the 6845 (vertical total adjust) can move the picture by single
scan lines, giving fine scrolling between the coarse start-address steps. It
applies to CGA as well as Hercules. MartyPC's source models the register on
both cards; it has not been run. It is planned as an option behind a probe.

## 2026-12-22 - five answers, four more tables, and a browser build

**Tested this day: nothing.** Still no code.

### What the owner decided

- **EGA gets an arm.** 86Box is the instrument for it, since MartyPC models
  no EGA.
- **Hercules is a centred 640-pixel field,** chosen as the cheaper and easier
  art. It also makes four world pixels one byte on every card.
- **The two displays are never on screen together.** The owner's reason: the
  game probably cannot afford to draw both. They are placed at least one view
  height apart and set into each table's art.
- **A browser-playable build, kept through development,** possibly for the
  website later.
- **The tables:** retro computing for certain; deep sea and carnival; and
  clockwork, if gear animation can be made to look good.

### What followed from those answers

- **The gears fit, and on VGA they are the best case for palette animation.**
  A gear repeats every tooth, so cycling 8 colours turns it, and every meshing
  gear on the table shares the same 8 colours. On CGA and Hercules a few hero
  gears turn in four poses and the rest stand still. This is arithmetic, not a
  measurement.
- **The browser build changes the design of table rules.** If rules were 8086
  code, each table's rules would be written twice. The plan now recommends a
  compiled rules script run by three interpreters: the guest, the host model
  and the browser. That is put to the owner as a question.
- **Display placement became a rule, not a pair of positions:** at least one
  view height apart, each framing of the camera showing one whole display
  where the art allows.
- **The EGA arm is a real cost:** a fourth art kit per table and a fourth
  renderer, with no palette animation, on a card whose timing nothing here
  can measure.

### Written

Pitches for Boot Sector, Fathom, Midway and Mainspring (working titles), in
the plan's section 16.2.

### Later the same day: the rules script, and Event Horizon's first brief

- **The owner chose the rules script.** Table rules are a compiled script run
  by the guest, the host model and the browser build.
- **Event Horizon has a first design brief**
  ([FLOPPY-FLIPPER-EVENT-HORIZON.md](plans/completed/FLOPPY-FLIPPER-EVENT-HORIZON.md)) and a
  layout diagram drawn by a script from the brief's positions. It is a draft
  for argument: nothing in it has been played.
- **Laying the table out found a fact the plan had missed.** A 64-dot display
  at 4 pixels a dot is 256 pixels wide, and the playfield is about 284 between
  its walls. A display on the floor cannot fit between the orbit lanes. The
  brief therefore proposes the backboard and the apron, where no lane or ball
  crosses a display, and adds a camera rule to pay for it: when the ball is
  held, the camera may frame a display for the scene.
- **A first palette count came out at 144 of the 160 colours** (44 lamps at
  two colours each, six cycles). It is a count on paper, before any art.
- **No multiball forces a design answer for locks.** The brief proposes that
  three locked balls are released one at a time in the final mode.

### Later again: the display question reopened, and first art begun

- **The owner did not accept displays at the table's edges.** Two concerns:
  they would be off the screen for almost all of active play, and they spend a
  large part of the screen on something that is not table. A glass panel the
  ball rolls over is more in-world. The suggestion was to make the dots
  smaller so a display fits the centre.
- **At 2 pixels a dot the display is 128 wide and does fit:** one above the
  hole and one between the slingshots, in view in every framing.
- **Both placements are to be prototyped,** and the choice made when code
  says what an in-table display costs. The layout file and the concept art
  carry both.
- **Locks and the word were settled:** three locked balls released one at a
  time, and HORIZON.
- **The owner asked for decently complex art,** on the grounds that a scrolled
  table's pixels do not change a frame's cost. That is right for cycles; the
  plan records what detail does cost (disk, legibility, flat ground under
  palette-posed props).
- **A fact found while preparing the art brief: pixels are not square.** At
  320x200 a pixel is 1.2 times as tall as wide, so a round 16-pixel ball is
  about 13 lines tall and physics has to run in square units. On Hercules a
  640-pixel field keeps circles round only if it also uses about 312 of the
  348 lines.
- **Two agents were set on first concept art,** procedurally: one on the
  table, one on the ball. This session has no image-generation tool, so the
  art is computed by scripts kept in the tree.

### First art, and what the ball study says

**Looked at this day:** the table art on all three cards, and strips of the
ball's frames. **Not watched:** any animation. **Measured on the 8088:**
nothing.

- **Event Horizon has a first picture.** `ehart.py` computes a 320x600 table
  in 256 colours under the palette map, with CGA and Hercules reductions. It
  placed all 44 lamps and six cycles in 144 of the 160 colours, and used 60
  of the 64 table colours. Packed, the plate is about 40KB for VGA, 15KB for
  CGA and 22KB for Hercules.
- **Drawing the table found what the diagram had hidden:** orbit lanes
  exactly as wide as the ball, 32 pixels asked to hold both an outlane and an
  inlane, and a ramp running over the drop targets. The positions moved.
- **The ball study compared three skins and three techniques.** A steel probe
  with a lit band and a red lens, drawn from 128 pole frames, reads as rolling
  to about 8 pixels a frame and is marginal at 12. An Earth-like globe reads
  to about 6. Blur frames should take over at about 13-14.
- **A lesson for any skin:** one or two big marks per turn, two different
  poles, nothing finer than 3 pixels. A pattern that looks the same upside
  down aliases at half the speed.
- **The round ball is 16 by 13.** At 14 lines it looks like an egg.
- **The agents could not watch their own animations.** Every verdict on
  motion is from still frames, and is the owner's to confirm or overturn.

### The owner's verdict on the first art

- **The art style and the palette animation are what was hoped for.**
- **In-table displays work better:** more integrated, and more playfield. They
  could be less tall, and could be offset rather than centred. An offset is
  free on an 8-pixel boundary - eight because of the EGA arm's 8-pixel byte.
- **CGA's drop-target letters need the dither around them removed.**
- **Both balls work, and the probe is Event Horizon's.** 12 pixels a frame
  still read as rolling to the owner, who watched the animation - further
  than the study's still frames had suggested ("marginal at 12").
- **The blur regime is a speed the game will rarely reach,** and identical
  blur frames do not look like an animation, so they are to vary.
- A second pass on both was started with those points.
- **A third flipper, mid-table on the right,** was added by the owner so that
  HORIZON can be hit accurately. It is never in view with the two main
  flippers, so the worst frame still has two flippers changing pose.

### The second pass

**Looked at:** stills of the new art on all three cards, the display options
side by side, and a still of the probe over the table. **Not watched:** the
new animations. **Measured on the 8088:** nothing.

- **Five display heights were drawn side by side.** The artist's pick is
  64x24: three rows still read, and each display gives back 16 lines.
- **Only one 8-pixel position cleared both slingshots** for a centred glass
  display: x 88-216.
- **The third flipper went in** on the right at about line 362, with a feed
  lane. It cost the ramp its old entrance, and the ramp now crosses over the
  feed, hiding a ball there for part of the way.
- **Blur frames now vary:** 8 directions by 3 variants in a 20 by 16 box.
- **The probe stays readable over the real art,** the bright disk included.
- **A pole-patterned ball slides when its pole lies on the roll axis.** The
  game should start the pole tilted and tip it on a bounce.
- **CGA's HORIZON letters are legible** as solid letters on solid cards.

### Before the first line of code: what to port

The owner signed off the paper stage - 64x24 displays, lighting every other
line as the first lever if rows cost too much, the varied blur - and said to
start coding, with one instruction: bring over the optimisations and lessons
of past code, because what is rewritten has to be optimised again.

So the first act was an inventory, not a source file:
[FLOPPY-FLIPPER-REUSE.md](plans/completed/FLOPPY-FLIPPER-REUSE.md). Reading Bonanza and the
other fast games routine by routine found four things the plan had wrong or
did not know:

- **The unchained 320x200 mode already exists,** in the Video Player. The
  plan was going to unchain mode 13h, which nothing in the tree does.
- **MartyPC cannot time a VGA.** It charges no ISA wait states and its own
  documentation says so. VGA costs measured there are floors.
- **Nobody has written palette animation here before.** Every package loads
  a palette once.
- **A save-under on the glass would flash.** Lemmings had already learned to
  compose off the glass and copy once; the plan now does the same.

### The first code: the table on the machine

**Measured this day, on MartyPC's XT with a VGA** (a floor for a real card;
see the report): `tests/ffprobe/ffp1.asm`,
`docs/reports/FLIPPER-PROBE-P1-P3-2026-12-22.md`.

![Event Horizon on the emulated XT, scrolled to line 264](plans/floppy-flipper/probe/ffp1-line264.png)

- **The first package put Event Horizon's art on the emulated machine and
  scrolled it,** with the palette cycles running. It worked on its first run,
  and the likeliest reason is that almost none of it was new: the mode is the
  Video Player's, the upload is 1942's, the retrace wait is the VGA probe's.
- **The one new routine was also the one that surprised:** rewriting a colour
  costs 114 clocks unrolled, not the 65-100 estimated. About 49 colours fit a
  blanking window, not 70. The palette wheel has to spread its cycles over
  both of a frame's windows.
- **The mode is exactly as predicted:** a refresh is 68,100 clocks.
- **Loading the plain way is slow:** 17.7 seconds of guest time for 192KB off
  a 360KB floppy.

### The second probe: the ring, and the owner's R5 trick

**Measured this day, on MartyPC's CGA and Hercules machines** - the two cards
it times faithfully: `tests/ffprobe/ffp2.asm`,
`docs/reports/FLIPPER-PROBE-P2-P5-P8-2026-12-22.md`.

![Event Horizon on the emulated CGA](plans/floppy-flipper/probe/ffp2-cga.png)

![Event Horizon on the emulated Hercules](plans/floppy-flipper/probe/ffp2-herc.png)

- **The owner's R5 find works.** With it on, the picture climbs exactly one
  scan line a frame on both cards; with it off, a whole row - 2 lines on CGA,
  4 on Hercules. It was checked by comparing finished frames line against
  line, not by reading a register back.
- **Streaming from a flat image beat the ancestor:** 4.2k clocks a CGA row
  pair against Bonanza's 6.9k, 8.3k against 11.2k on Hercules. The ring
  arithmetic and the order are Bonanza's; what went is its block-map lookup.
- **The probe found a limit nobody had written down:** the CGA ring has room
  for two entering rows, so the camera cannot exceed 240 lines a second.
  Showing 192 lines instead of 200 would treble that.
- **And a trap:** the one row in a hundred that crosses the ring's end cost
  27k clocks done the lazy way. Bonanza's split is the fix, and it is the
  kind of thing the reuse rule exists for.
- A floppy with both probes was built for the owner's machines, because a
  real monitor's verdict on R5 is the half no emulator gives.

### The table can be played - in a browser

**Tested this day:** the physics model by 289 minutes of scripted play, the
JavaScript port against the Python reference step for step, and the page in a
headless browser (no errors; a ball launched, scored and rode the ramp).
**Not tested:** a person playing it.

- **Event Horizon is playable in a page** (`plans/floppy-flipper/sim/`): the real
  art with its palette cycles, three flippers, plunger, bumpers, slingshots,
  the ramp on its own level, wormholes, the hole, HORIZON, locks, and the
  camera from the plan. The physics is integers only and is the model the
  assembly will be written to.
- **A 4-pixel collision cell is too coarse.** Lanes are barely wider than the
  ball, so the ball's centre has less than one such cell to move in.
- **Rounding is a force.** Truncating a scaled product pushed the ball with a
  sixth of gravity's strength until products were rounded.
- **The art did not play as drawn.** Every orbit exit dropped into an
  outlane, the ramp's mouth admitted almost nothing, and the upper flipper
  threw the ball over the hole instead of at HORIZON. The model fixed these in
  its own copy of the layout, which now differs from the art's.
- **The ball is faster than the paper stage assumed.** A hard flip moves it
  26-29 pixels a displayed frame at half refresh - more than its own width.
  The owner had judged, from the ball study, that blur would rarely be
  reached; in play it is reached on every hard shot.

### The owner plays it, and runs the probes on real hardware

**The owner's verdict on the browser build:** "a good first run", and very
hyperactive. Slightly slower tuning would help both play and scrolling.

- **What a person found that the script had not:** the exits from the two
  orbit lanes reach the flippers much too fast, and the slingshots bat the
  ball about too much.
- **What the script had wrong:** it reported the ramp's timing window as 7-14
  ms and predicted a hard shot. The owner hit it five times running. The
  figure came from one scripted situation and said nothing about a person
  playing; it should not have been reported as difficulty.
- **The goals could not be read.** The owner started a mode twice without
  knowing what to do next, and completed HORIZON without learning what it had
  done. The table has to say what it wants.
- **The ball's rate:** try every refresh, and keep half rate as an option
  throughout.

**On the owner's 286 with a PVGA1A** (a field result, 2026-12-22): the VGA
probe scrolled and its palette animation showed no flicker or shimmer; the
CGA probe, on that same card, scrolled with the R5 fine scroll on and off.
The 5150 with a real CGA and Hercules is still to come.

**The 192-line question was answered a better way.** The owner did not want
to cut the CGA's view if anything else would do. Something else does: entering
rows beyond the ring's slack are written after vertical sync begins, over rows
the finished frame no longer needs. Measured at 8 lines a frame, with 120
consecutive frames each checked against the picture and none wrong.

- **The owner's rule on difficulty:** no shot may need frame-perfect timing;
  the game should feel fun, not punishing. They valued the watch on
  difficulty, which they called one of the hardest things to tune, and
  described how they made the ramp repeatedly: cradle, let the flipper down,
  flip as the ball reaches its end, catch the return and do it again. The
  model's windows are now measured that way.

### The retune

**Tested:** 305 minutes of scripted play, the JavaScript against the Python
step for step, the page in a headless browser. **Not tested:** a person
playing this version.

- **Slower by about a fifth.** A hard flip from a cradle now moves the ball
  23 pixels a frame at half refresh, down from 26-29.
- **Windows were measured the owner's way,** and most widened: the ramp from
  14 ms to 62. Both orbits are still short of the 60 ms target, at 38 and 45.
- **The disagreement stands unexplained.** The model still says the version
  the owner played had a 14 ms band for the ramp, and the owner made it five
  times running. The page reads its keys once a frame, which the model does
  not; nobody has shown that this is the whole answer.
- **The orbits need the layout to change,** not the physics: the lanes' feet
  want bending toward the flippers.
- **The table now says what it wants:** one objective, its lamp blinking, on
  the page and on both in-table displays.
- **Art and collision were made to agree,** with the play layout folded back
  into the art's and the added pieces drawn.

### The owner on the retune, and two tracks

- **Better:** the ball's speed after a hit feels natural now.
- **Worse:** the roll down a flipper. Rolling instead of hopping was the
  right idea and the wrong execution - the term added to stop the hop acted
  as a brake.
- **Bugs found by playing:** the camera judders while scrolling down, and a
  red light shows past the flippers' ends as they flip. A key the page used
  (B) was being taken by the browser's find-as-you-type, because the page
  never claimed its own letter keys.
- **An idea from the owner for control:** let the strength of a flip follow
  where the ball is on the flipper and how long the key is held, so a slight
  tap high on the flipper passes the ball across. That is real flipper
  mechanics, and it became a scripted check.
- **Two tracks from here,** at the owner's suggestion: the table and physics
  go on in the host model while an engine agent builds the package in the OS
  - contract, parts, table file, frame loop, and measurements.

### The third pass on the table

**Tested:** 285 minutes of scripted play; the JavaScript against the Python;
the page in a headless browser. **Not tested:** a person playing it.

- **The juddering camera was a decision remade every frame.** Three rules
  with hard thresholds chose the camera's goal afresh each frame, and a ball
  near a threshold flipped it. The fix was to keep a goal. A check that
  counts reversals now exists; it found 591 in the version the owner played.
- **The red dot was the other flipper.** The owner's five screenshots showed
  a red fragment past the flipper's tip on the in-between poses only. Every
  pose picture had been cropped from a render of all three flippers at once,
  so the lower pair's in-between poses each carried the opposite tip. The
  lead's first guess, from one capture, had been wrong; the owner's crops
  were what found it.
- **A brake dressed as grip.** The term added to stop the ball hopping on a
  flipper nearly doubled the time it took to roll down one.
- **Windows measured in milliseconds can shrink while the shot gets no
  harder to see:** the ball now rolls down the flipper twice as fast, so the
  stretch of flipper that makes an orbit passes in half the time. Both orbits
  are still under the target.
- **The owner's tap pass is real in the model, and narrow in one direction:**
  when to tap has plenty of latitude, how long to tap has almost none.

### The engine's first milestone

**Measured this day on MartyPC** (CGA and Hercules faithfully, VGA as a
floor): `tests/flipper/ffe1.py`, 378 frames a run, and 1,912 finished frames
checked against the picture with no wrong pixel. **Not run:** kern_mega, EGA,
86Box, real hardware.

![The game package on the emulated XT's VGA](plans/floppy-flipper/probe/ffe1-vga.png)

- **Floppy Flipper is a package now:** a spine, an engine part, one video
  part per card behind one verb table, load-time code that is dropped, and
  Event Horizon as a table file beside it. `docs/FLIPPER-SPEC.md` is its
  contract. It scrolls the table under the camera and draws the ball along a
  scripted path on all three cards.
- **The ports kept their ancestors' figures or beat them.** That was the
  point of the reuse rule, and this is the first evidence that it pays.
- **The dear parts are the ones written new:** the VGA's off-glass compose
  and the ball's pole arithmetic.
- **Whether the ball can be drawn every refresh has its first real numbers:**
  on the worst frame it leaves 56k clocks on VGA (a floor), 68k on CGA and
  31k on Hercules, before physics, the wheel, the display or sound exist.
- **Several things the paper stage had wrong came out in the building:** the
  VGA's retrace bit is too brief for Bonanza's sampled wait; the fast tick is
  not needed; a package may hold only eight claims.

### The owner plays the third pass and runs the engine

- **"Playing pretty well."** Ball speed and the roll down a flipper are
  right; the ramp goes two tries in three and is to stay that hard.
- **The left orbit cannot be made** - the ball goes in, stops, rolls back.
  The script's own orbit count had fallen in that pass and was reported as
  "not understood" rather than chased; a person found in minutes what that
  number was saying.
- **A tap is still a full shot.** The model's tap pass needed 21-43 ms taps,
  which no hand makes. Power has to be designed around the 60-150 ms a real
  tap lasts.
- **The camera stopped juddering and started swinging.** The owner asked for
  prototypes to pick between rather than another single attempt.
- **The engine build ran on the owner's machines:** 86Box as a 5150 with a
  VGA, and a real 286.
- **Two art notes:** the ramp looks pinned on top of the table, and the
  flipper zone has little palette animation where the upper table has a lot.
- **Work fanned out to four tracks:** table, engine (physics and flippers in
  the OS), the display module with the Video Player's decoder, and clips.

### The fourth pass on the table

**Tested:** 334 minutes of scripted play; the JavaScript against the Python;
the page in a headless browser. **Not tested:** a person playing it.

- **The model and the owner disagree about the left orbit again,** and this
  time the model contains the owner's experience: flips a little early go in
  slowly, stop and roll back. The agent could not make that go away by moving
  walls, and brought back a quarter of the lane crutch it had retired a pass
  earlier.
- **A flipper's stroke is faster than a finger.** Sixty milliseconds is over
  before the shortest human tap ends, so "tap for a soft shot" cannot come
  from tap length. The owner's own suggestion was the answer: let where the
  ball sits on the flipper set the strength.
- **Every fix moved something else.** Softening the hub side cut the hole's
  windows by more than half.
- **Five cameras to choose from,** because the owner could not say what was
  wrong with one and should not have to.

### The physics runs in the OS, and it is too slow

**Measured on MartyPC** (`tests/flipper/ffe2.py`): 30,000 steps on each
card's step rate matched the host model value for value. **Not done:**
flippers as sprites, a status display, the optimisation pass.

- **The port is exact.** The integer model was translated one routine per
  method, and the guest's numbers equal the model's after every step. The
  game can be played in the OS with the real ball.
- **It costs 13.5k clocks a step in free flight,** against a hope of well
  under 10k, and there are four steps a frame. Physics alone averages 52-58k
  of a frame and peaks over 100k.
- **So the ball cannot be drawn every refresh as things stand,** and half
  refresh misses on its worst frames. The owner had been wary of exactly
  this; the plan's estimates for a "point against a map" step were far too
  kind, because the model grew flippers, a moon, regions and rules around
  that one lookup.
- **The cost is spread thin:** no single loop to fix, but many small things
  done every step whether or not the ball is near them.
- **The guard between model and engine earned its keep:** it stopped the
  build three times when the table's constants changed underneath the port.

### The display module, measured

**Measured on MartyPC** (`tests/ffprobe/ffp3.py`,
`docs/reports/FLIPPER-PROBE-P6-2026-12-22.md`): 2,880 finished frames, every
clip on every card and mode, matched a host rendering with no wrong pixel.

- **The LED display exists as a module** with the Video Player's lists, a
  dot font, a clip player and per-card dot writers, in under 3KB.
- **The Video Player's decoder bought almost nothing here.** At 384 bytes of
  canvas the lists were 4% faster than raw spans; what costs is the
  bookkeeping per row. The owner asked for its minimal part and that is what
  went in - a 510-byte version of a 1,416-byte routine at the same speed.
- **A full display is dear:** 48k clocks on CGA at its cheapest, with every
  other line lit. A clip cannot play in the corner of a busy frame.
- **Which settles when clips play:** while the ball is held. That is when a
  real machine plays its animations too, and here it is also when the frame
  is nearly empty.

### The step, cut to a third

**Measured on MartyPC** (`tests/flipper/ffe2.py`): the trace still matches
the model value for value; 359 played images a card at half refresh checked
against the picture with none wrong.

![The game in the OS with flippers as sprites, CGA](plans/floppy-flipper/probe/ffe3-cga-rest.png)

- **A free-flight step fell from 13.5k clocks to 4.7k without one result
  changing.** None of it was cleverness about arithmetic. It was not doing
  work for things the ball was nowhere near: flippers, the moon, regions,
  timers, rules.
- **The exact-match test made that safe.** Every cut was checked against the
  host model, so the table agent's tuning and the engine's speed work never
  had to trust each other.
- **A flipper strike is the stubborn case** - the model's own 25 multiplies
  - and four of them in a frame is now the worst frame there is.
- **Half refresh holds; the ball at every refresh nearly does** on VGA and
  CGA, and not on Hercules.
- **Flippers move.** One copy erases the old pose and draws the new, because
  a pose is stored as plate-with-flipper rather than as a cut-out.

### Music chosen, and the next stretch set

- **The owner chose Gravity Well** from four candidates, on AdLib and on the
  speaker, and asked for cut-in music for the modes.
- **Half refresh is the working rate.** Drawing the ball at every refresh
  becomes a test the game runs at start-up on machines with the speed for it.
- **Next, in the owner's order:** join sound and the display into the
  engine; animate the things the ball touches - the slingshots' wires
  bouncing, the bumpers lighting when struck; then go on optimising.
- Three agents took that on at once: mode themes and sound effects; every
  animated prop and lamp exported as data and pose art from the table's own
  drawing code; and the engine's joining of all of it.

### Sound, the display and the first props, in the game

- **Mode themes and effects.** Six cut-in themes, six stings, an attract
  loop and 41 effects, all in Gravity Well's key and on its instruments so
  a cut reloads nothing. Every one of the model's 38 events maps to an
  effect with a priority. Nobody but the owner will have heard them.
- **Props as data.** The table's drawing code now exports 62 records - 44
  lamps, slingshots, bumpers, spinners, plunger, the moon - with pose art
  for each card. A first cut: some poses are schematic.
- **Joined.** The engine plays Gravity Well, fires effects from the frame's
  highest-priority event, cuts to a mode's theme on a bar and back, shows
  the score and the objective on the glass display, plays clips while no
  ball moves, bulges the slingshots' wires and lights the bumpers.
- **Measured with everything on:** CGA holds under 1% missed frames; VGA
  and Hercules sit just over. The late frames are flipper strikes, not the
  new parts.
- **Found on the way:** an earlier check had been judging an idle game; a
  Hercules drop target straddled two memory claims and overwrote the clips.
- **Not yet:** Bonanza's wheel is not ported, so props change at once
  rather than from idle time; the moon, spinners, plunger and the lamps
  that point at the wanted shot are not drawn by the engine.

### The wheel comes over, and the table lights up

- **A rule caught late.** The first props went in changing at once, with
  nothing of Bonanza's wheel behind them - a rewrite where the plan says
  port. The next round ported it routine by routine before any more props
  were added.
- **Result:** 62 sprites a card run through it, and Hercules went from
  about 1% of frames missed to 0.1%, because prop work now waits for idle
  time instead of landing in a strike frame.
- **The lamp that says what to shoot** now blinks three times a second -
  the owner's first play test had asked what to do next.
- **Lamp rules as data needed checking.** The table's records carried a
  rule for each lamp, written from the lamps' names; the engine agent
  compared each with the browser build's logic and overrode seven.
- **Still over:** VGA misses 1.4% of frames on an emulator that flatters
  it. The strike, the compose and the ball's write are what is left.

### What a player meets first

- **The lost key had a plain cause.** The engine looked at the keyboard
  once a frame, so a tap shorter than a frame never happened as far as the
  game knew. Counting every key typed since the last frame fixed it for the
  flipper keys. Shift types nothing, so it still needs another answer.
- **Loading cannot be made short by cleverness.** Two thirds of VGA's 20
  seconds is the floppy itself. What could be done was to show it: a bar,
  and on VGA the table appearing band by band.
- **Lamp rules, second time right.** The table's records were re-derived
  from the browser build's logic, a check compared the two over 30,000
  frames, and the engine dropped every override. The build now stops if a
  record and the engine's rule differ.
- **Pause** works on all three cards and silences the sound without a click.

### The frame a flipper makes

- **The expensive frame was mostly bookkeeping.** A flipper strike raises an
  event on every step it lasts, and each event walked all sixty props and
  the lamp flashes looking for something to do. That was a quarter of the
  frame, and none of it was physics. A small table built at load says which
  events can reach anything.
- **Result:** VGA misses 5 or 6 frames in 768 where it missed 10 or 11. It
  is under the 1% line, but only just, on an emulator that flatters VGA.
- **A cheaper test that changes nothing.** The model had a tighter box for
  "is the ball near this flipper" waiting behind a switch. The engine ported
  it, the two matched over 60,000 steps on each card, the model's whole
  check file came out the same, and the switch went on.
- **Looking for one bug found another.** The search for a wrong column on
  the screen turned up a pose being set for sprite number 11,123. The
  column itself never came back, on the new build or the old one, so it is
  still unexplained.
- **Shift without the kernel.** The game may not change the kernel, and
  Shift types nothing, so the spine now looks at the key map while the
  engine waits for the retrace. A 12 ms tap is seen 59 times in 60. A tap
  that falls wholly inside a strike's frame is still lost.
- **Flicker could not be measured here.** The instrument counts pixels that
  change and change back, and on this table the display and the lamps do
  that all the time by design.

### The game says what is going on

- **Music chosen by events went wrong three ways.** Starting a tune when a
  mode starts and stopping it when the mode ends sounds right until a lock
  or a drain happens in the middle. The fix was to stop asking "what just
  happened" and ask "what state is the game in" once a frame.
- **Nobody had ever seen a jackpot.** No recorded game had reached one, so
  its sound, lamp and clip were untested. A hook in the test build puts the
  rules one shot away from it.
- **A check found things no one was looking for.** The flippers were
  silent. Game over could not be left except by quitting. The window's
  answer sentence had not been drawn since the loading bar was added.
- **Sixteen columns in 64 dots.** A 3x5 font on a 4-dot pitch makes one
  character exactly one byte of the display's canvas, which is both the
  cheapest thing to draw and the width the browser build's messages were
  written for.
- **The clips are longer than the moments they belong to.** The camera now
  moves to a display before a clip plays, and that showed the hole lets the
  ball go after a second and a half of a three-second clip.

### A hold as long as its clip

- **The owner's call:** the wormhole's clip is cut to 2.5 seconds and the
  wormhole holds the ball that long; the black hole holds for its whole
  clip. If no display is in view, the screen scrolls just far enough to
  show the nearest one that makes sense.
- **Cutting a clip without redrawing it.** The wormhole's ending was the
  part the owner had sent back and then approved, so the six frames came
  off the front of the tunnel and nothing kept was touched.
- **A longer hold has a price nobody asked about.** Three seconds in the
  hole is a seventh of a mode. The mode, ball-save and skill-shot clocks
  now stop while the table holds the ball.
- **A longer game found an old bug.** With the new holds the browser
  build's check reached a second game for the first time, and every bumper
  lamp stayed lit: event times from the last game were still being
  compared with a clock that had started again.

### Faster in the parts that were not the problem

- **Three real cuts, and the count did not move.** The ball's compose, a
  flipper's pose copy and a struck step all got cheaper, and VGA still
  misses 6 frames in 768. The frames that are late hold four flipper
  strikes each, and they were 8k to 14k over; they are now 5k to 10k over.
- **Where it did pay:** drawing every refresh, which a faster machine would
  choose, halved its late frames on VGA.
- **A plan measured and thrown away.** Merging disk reads looked worth a
  second. Built, it turned four reads into one fewer disk call and saved
  nothing, so it came out again. The disk's time is in the sectors, not in
  the gaps between reads.
- **A cluster that cost 0.4 seconds.** The package grew by one cluster and
  pushed the table file along the floppy, so one of its reads now crossed a
  track. The table file goes first on the disk now.

### A play-test note that was three bugs

- **The owner's note:** the slingshot's animated starburst plays over the
  white rubber, and the rubber's bulge seems to double the starburst.
- **Both were true.** The starburst sat on the triangle's centroid with rays
  long enough to reach the band; it is now on the incentre with shorter
  rays. The kick pose drew a second, larger starburst, and the bulge dragged
  the first one's ray tips outward with the rubber. The kick now lights the
  table's own starburst pixels and bulges plain floor.
- **Looking for those found a third on Hercules**, where nobody had looked
  closely: a scale error painted every changed pixel of every prop solid
  white. A struck bumper was a white disc; the plunger pulled was a white
  block.
- **"Props flipped at the start of some balls"** was three things too: a
  spinner drawn at the quarter turn where it happened to stop, event times
  that outlived a restart, and in the browser only, a Shift key whose
  release Windows never reports when both are held.
- **The browser build plays the clips now**, and that forced the rule to be
  written down: which event, which clip wins, when it stops, where the
  camera goes. The page is smaller than before the clips went in, because
  the packer got better on the way.

### The camera, chosen by playing

- **Five cameras had been waiting behind a key since the third play test.**
  The page did say which one was on, in small grey type under the score. It
  now has a panel under the picture, number keys, and a label over the
  table when one changes.
- **The owner picked the dead zone**, and said why the measure had been
  wrong: "my target isn't least camera movement - but what feels natural".
  The checks had been counting starts, stops and reversals.
- **Making it the game's camera took two additions.** It could not keep up
  with the fastest ball, and it crept toward a held ball's next place at two
  lines a frame. Both now move at the chase speed, and the ball is in view
  on every frame of the check.
- **"Cut off even though it isn't."** The clip camera stopped when the
  display's dots were in view, with its frame sliced by the screen's edge.
  It now stops with the frame and two more lines showing.

### What one screenshot held

- **The owner's 86Box screenshot showed green where black belongs.** The
  guess was the hole's light. The cause was elsewhere: the record that
  carries the Lights Out mood has no width, the VGA code took every record
  with no width for a lamp, and it wrote the lamp's "colour" - six bytes of
  something else - into colour 0. It had been wrong from the first frame of
  every game until the first Lights Out happened to repair it.
- **No check could have seen it.** The picture checks compare which colour
  number is where, not what the colour numbers look like.
- **The same picture had a line of nonsense on the display.** Read dot by
  dot it was two rows of one message and three of another. The display is
  written a little each frame, and a ball held on a raised flipper strikes
  every step and leaves no time for the rest.
- **The price of this round:** CGA misses 7 frames in 768 where it missed
  5, and the cause was not found.

### The camera that had to fit three cards

- **The dead zone went into the engine as written**, with a host copy of
  the rule that is fed what the game's camera was fed. They agree on every
  one of 6,144 images a card.
- **CGA could not follow the ball.** Its screen memory left two spare rows,
  so the view could climb four rows an image and the ball outran it on one
  image in twenty. Showing 96 rows instead of 100 leaves six spare. That is
  four black lines top and bottom, and it is the owner's to accept or not.
- **Hercules cannot outrun the ball at any price it can pay**, so it starts
  the chase early, while the ball is still in the half of the view it is
  leaving.
- **Looking for late frames found three bugs that were not about speed.**
  The game sometimes waited a whole refresh for nothing. A clip frame's
  decode was counted in no budget. And one instruction that cleared a
  register also cleared the flag the next line tested, so the display had
  been forcing lines out since half a second into every game.
- **That last one explains the weak test of the round before.** The
  starved case could not be reproduced because the starving was being
  overridden. With it fixed the test starves on every image, and with the
  whole-line rule removed it fails at the second.
- **Still short:** Hercules misses 8 frames in 768, and on VGA the ball's
  line left the view by three or four lines twice in 5,391 images, which is
  a gap in the rule itself.

### The table that froze

- **The owner saw the palette animation stop for a third to half a second**
  near the bumpers. Measured, it was worse: up to three quarters of a
  second, always while the ball rounded the top arch after a launch.
- **Three polite rules, each putting the palette off to "the next
  chance".** A ball at the top of the view went first and the palette
  waited for the next blank, which never came in time. A busy frame put it
  off again. And the animation was counted in frames, so a step put off was
  a step lost.
- **The fix is a clock.** The cycles now ask how much time has passed and
  catch up in one write, and one that is overdue goes ahead of everything.
- **Two tries failed first.** One starved the display's words, and a test
  written the round before caught it. The next cost late frames on CGA and
  Hercules. The third bounds how long anything can be put off.
- **A study, not a build: can the ball go under the rail?** Yes, on every
  card, for about one part in a hundred of a frame. The physics already
  knows which level the ball is on. A VGA prototype shows it.

### Three faults, one cause, and not the one expected

- **The owner listed three things wrong with the displays**: a clip's last
  frame left behind, lines that never came back, the two displays out of
  step. The guess was book-keeping: the engine losing track of what it had
  drawn.
- **A model of the display, compared with the glass on every image, said
  otherwise.** Nearly every miss was a row the engine knew it owed. It had
  no time to write it: a frame of play offered less than one line, a line
  is written whole or not at all, and then the frame waited, idle, for the
  screen.
- **So the displays are now written in that idle time.** VGA and CGA hold
  every line. Hercules pays for it in late frames, 12 to 16 in 768 where it
  had 7 or 8.
- **The table file lost a sixth of its size** by storing the VGA picture
  the way a packer likes it instead of the way the card does, and by
  keeping one copy of the clips. A VGA launch is a second and a half
  quicker.

### Everything onto the branch

- **Four rounds of table work and the window prototype had lived only in
  one container.** With the week's capacity nearly spent, they were merged
  and pushed, though the engine had not caught up with the model.
- **A stopgap keeps the game whole**: the packer hands the engine the old
  plunger's numbers until the new plunger is ported. The handoff document
  says what is owed.

### Half a step at a time

- **The scroll was to be made twice as smooth by showing the view halfway
  between two pictures.** Priced first, on the real game: the ball is painted
  on the glass, so in that half-view it would ride with the table and then
  jump back. The fix for a jerky table would have been a shaking ball.
- **What works is showing both late.** The picture that is ready is shown with
  the table and the ball halfway, and a refresh later both arrive. It costs
  one refresh of delay while the view moves.
- **The Hercules could not afford it everywhere.** At its fastest chase there
  is no time to draw the ball twice, and trying cost more late frames than it
  gave smooth ones. Left whole there, 93 in 100 of the slower steps are
  smooth. The owner's reading: the slow scrolling is what stuttered.
- **Help has no pictures in it.** A page is words and the places on the table
  to copy from, 4KB for ten pages. The game cannot move under a page because
  the engine is simply not called.
- **A lamp that lit its neighbour.** Each lit lamp was cut out of a picture
  with every lamp lit, so 3X also painted 4X. Nobody had seen it; a check that
  tried every pair in every state did.
- **Two of the checks could not fail.** They printed "wrong" and reported
  success. The earlier runs were read again: none had been wrong.
- **One key release that goes missing** on the VGA was chased for an hour and
  not caught. Help was made not to need it.

### The third lock means something

- **The third lock used to say SINGULARITY and put the locks back to nothing.** Now the
  lights go out, the disk turns the other way and goes dim, comes up blue, and the three
  probes you locked are let go, one by one.
- **The hole is a dare.** Falling in ends a probe and pays 20,000, and 10,000 more for each
  jackpot it has made. Taken at once it is the worst use of a probe.
- **Two cards had no turning disk.** The CGA's and the Hercules's black hole had stood still
  since the first day and nobody had said so. Making it turn cost six clusters of disk.
- **A test that starts anywhere.** Playing whole games reached two modes of five. Writing
  the same chosen state into the game and its model reached the rest: 582 starts, and not
  one fault in either table's rules.
- **An EGA was black.** Three registers of the CGA's chip mean something else on an EGA. It
  had been written down for a week as "not looked at".
- **The tests had to be broken to be believed.** 873 changes were made to one model, one at a
  time, to see which the tests noticed. The first run missed a lane change with its
  lamps lit; that has a test now.

### The owner plays, and says what it looks like

- **"It keeps showing the table that is no longer in the drive."** The first press wanted the old disk
  in. Nobody changes a disk after pressing the button that reads it.
- **"The score I got isn't what is saved."** It was saved. The window showed the best score alone,
  so a name that was not the best was nowhere to be seen; and 640K's own 640,000, a joke about
  memory, came up from nowhere after the first game. The joke is something you earn now.
- **A kilobyte that did nothing.** Making the files smaller took a spare kilobyte off one claim, which
  then fitted a hole that another claim needed: "Needs 358K: has 403K". A launch tries twice now.
- **"Basically anything faster can."** Nearly. Thirty-odd machines were measured, and the line is a
  7 MHz one with a CGA and a 10 MHz one with a slow VGA.

### The window's front page, made on purpose (2026-12-24)

- **What was wrong could be counted.** The list, the read-out, Reload and Play stopped at four
  different right edges, and nothing had a frame.
- **Three looks, in the package and on three cards, not drawn in a paint program.** A mock-up
  would not have shown a black heading running into a black selection, or a speaker's grille
  rubbing out half a frame on the Hercules. The owner took the cards on a dotted apron.
- **The ground was laid twice, and then once.** First tried, the apron was painted whole and the
  cards on top: 28,980 pixels drawn twice on a VGA when the options close. Laid round the cards
  instead, it is a few hundred, and fewer than the page it replaced.
- **A pattern has a phase.** The kernel's pattern is counted from the screen's top, and a dragged
  window takes its pixels with it: one row up, and 3,371 pixels disagree with the next paint.
- **An EGA's window, seen at last** - under a kernel told it has an EGA, not on a card.

### "If we can load in the first place" (2026-12-24)

- **The owner's argument was right, and the button was wrong.** "Reload tables" went grey
  wherever a launch and what the button keeps did not fit together. What it keeps is only a
  convenience, so now a launch takes it back and the window asks for the game's disk after.
- **78KB free, and 57 refused.** The engine and the video module stood where the desktop had
  left them, with holes round them. For the moments a launch claims its memory they may slide,
  and 640K plays with two or three kilobytes to spare.
- **A module cannot be played twice.** Keeping the unpacked one would have been free. After a
  game 7 to 14KB of it is not what it was, some of that code it had written over itself.
- **A test that passed for the wrong reason, the other way round.** Two rows "failed" because
  the game played where they expected a refusal, and it was right to.

### The display, dot by dot

- **"Some of the text is not centered."** Every line was placed by whole letters. A line now stands in the middle by its
  own dots, whatever figure is in it, on every table; the rule that did it is one instruction for two of the three.
- **A delay that was a rule.** The Hercules never wrote a display while the view moved fast. That had been right
  when a row cost four times as much, and nobody had asked again since.
- **A mend that wrote over the game.** Help was unpacked to where a part of the game had been before the loader moved it. A
  refused key was all that showed of it.

### The third table, and the first release (2026-12-24)

- **ESCAPEMENT went from a design to a table in the game in about seven hours**: the design at
  21:27 on the 23rd, its model and its step held to each other on three cards at 22:20, and the
  whole table with its words, songs, attract and help merged at 04:41. The two tables before it had
  left it an engine that knows no table, so what was written was a clock tower.
- **The owner's first word on it from the game was a rule nobody had written.** They took it that
  the job the owl asks for pays more. It did not. It pays double now, and knocking on her head to
  be asked for another is worth doing.
- **"STRIKE IT!" Strike what?** At midnight nearly everything counts. Every lamp that does not
  count goes dark now, and the display says HIT THE LIGHTS.
- **ESCAPEMENT and the game were 405 clusters of a floppy's 354.** The answer was a packer of the
  game's own. A painted picture repeats at some sixty distances, a line up, a line and two dots
  aside, and a distance met often gets a short code. 317 clusters, and all three tables with the
  game on one 720KB disk.
- **Its test found four holes in its first version.** Damaged streams are run through the
  unpacker, 1,200 of them, with a watch on every address it may not touch.
- **A quicker disk that was slower.** Unpacking now took longer than a BIOS keeps the
  drive's motor turning, and an XT of 1986 waits a second for the motor at each read. Only a run on
  that BIOS showed it. The game holds the motor on while it loads.
- **The King's midnight is a giant's.** The owner chose it of five: his theme at half its pace in
  low brass, under a comb that races.
- **For the release** every disk has a name that fits eight letters, the browser page is checked in
  and rebuilt on demand, the project's guide has a manual, and a key left over from the first
  week, T, which put a scripted ball on the table in place of the player's, is gone.
- **A score nobody was told was lost.** Holding the spec to the code turned up a write whose answer
  was not looked at: on a protected or a full floppy, or a CD, a high score went without a word.
  The window says so now.
- **What the release has not had** is a real 5150, a real 6845, a real EGA, or anybody listening
  to a real AdLib. On kern_mega all three tables have played, on a VGA under Bochs.
