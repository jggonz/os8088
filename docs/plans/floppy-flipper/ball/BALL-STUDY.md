# Floppy Flipper: the ball study

A host-side visual study for plan section 7 and probe P4
(`docs/plans/completed/FLOPPY-FLIPPER-PLAN.md`). It compares the three candidate ways of
drawing a rolling ball by looking at them and by counting frames and bytes.

**It measures nothing on the 8088.** Every cost below is a count of frames or
bytes. What a draw costs in cycles is still probe P4's to find.

Every statement is marked **[looked]** (I read the image named), **[computed]**
(arithmetic or `stats.txt`) or **[owner]** (the owner's verdict after watching
the animations). One limit applies to all of the looked-at verdicts: **I cannot
watch a GIF play.** They come from the strips and from single frames pulled
out of the GIFs. Where the owner's verdict and mine differ, the owner's
stands: they watched it move.

## The owner's verdicts [owner]

- **The probe is Event Horizon's ball.** "The probe probably fits the theme
  better."
- **12 pixels a frame reads**, for the probe. ("12px read okay to me.") I had
  called it marginal from the strip.
- Both balls work well.
- **The blur must vary.** "With every frame the same, it doesn't look like an
  animation."
- The blur is a speed the game will rarely reach.

The second pass below follows from these: varied blur frames in a smaller box,
a higher threshold, the probe over the real table, and the one case a pole
skin cannot show.

## Files

All in `docs/plans/floppy-flipper/ball/`. `python3 ffball.py` rewrites every
one in about ten seconds, with the same bytes each run **[computed]**.

| file | what it is |
|---|---|
| `ffball.py` | the generator |
| `sheet-probe.png`, `sheet-planet.png`, `sheet-globe.png` | every frame at VGA size, then the 24 blur frames and the palette |
| `cards-*.png` | twelve frames on VGA, CGA and Hercules, each on a dark and a light floor, then four blur frames on each card |
| `strip-*.png` | ten consecutive displayed frames at each speed, then the blur regime as shown. **The image to judge by** |
| `roll-probe-A.gif`, `roll-planet-A.gif`, `roll-globe-B.gif`, `roll-globe-C.gif` | the ball crossing a floor at each speed, two diagonals, a lob and a curve, with blur frames above the threshold |
| the same four with `-noblur` | the same passes with the blur regime off |
| `over-table.gif`, `over-table-1.png` to `-5.png` | the probe over the real Event Horizon art |
| `extra-pole-axis.png` | the probe with its pole on the roll axis, and tilted off it |
| `extra-rim.png` | the probe on the table's hardest floors, with and without a darker edge |
| `extra-size.png` | a 16x13 ball beside a 16x14 one |
| `extra-globe-map.png` | the globe's map, and the two lookups tried |
| `extra-shade.png` | the fixed shade map |
| `stats.txt` | the computed figures quoted here |

The `roll-*.gif` files are ignored by `ball/.gitignore`. `over-table.gif`
(1.5MB) is not covered by it.

## What was built

- **The box is 16 x 13.** A true circle is 16 x 13.33. At 14 lines the ball
  looks slightly egg-shaped; at 13 it looks round **[looked, `extra-size.png`]**.
- **A skin is 4 materials x 4 shades = 16 palette entries**, index =
  material x 4 + shade. The shade of a pixel never changes: it is a fixed,
  hand-drawn map of the disc with one highlight. Only the material moves. This
  is what makes the ball read as a sphere **[looked]**, and it makes technique
  B one table lookup and one OR a pixel **[computed]**.
- **Probe** (A): a titanium shell, a glowing cyan band round the equator, a red
  lens on one pole, a dark vent on the other.
- **Planet** (A): a gas giant with six bands, a blue hood on one pole and a
  rust cap on the other. No ring: a ring reaches outside the disc, and the
  outline must be the same in every frame.
- **Globe** (B and C): an Earth-like planet from a 64 x 64 map. The top half is
  the real coastlines drawn as polygons and smoothed; the bottom half is its
  mirror image, so the ball can roll over a pole.
- **Blur frames** for each: 8 directions x 3 variants, in a 20 x 16 box.
- No fourth skin was made. A plain chrome ball (one frame, cannot alias) would
  be the useful baseline and is not here.

## Counts [computed]

Raw pixels in the box. No masks, no index tables, no pre-shifted copies.

| | frames | VGA | CGA | Hercules |
|---|---|---|---|---|
| one frame | 1 | 208 (16x13) | 52 | 84 (32x21) |
| one blur frame | 1 | 320 (20x16) | 80 | 130 (40x26) |
| **A, probe or planet** | 128 | 26,624 | 6,656 | 10,752 |
| **C, globe** | 256 | 53,248 | 13,312 | 21,504 |
| **B, globe** | none | 4,096 map + 208 shade map + 29 bytes of lookup | the same map | ruled out by the plan |
| blur frames, any skin | 24 | 7,680 | 1,920 | 3,120 |
| **A with blur (the probe)** | 152 | **34,304** | **8,576** | **13,872** |
| C with blur | 280 | 60,928 | 15,232 | 24,624 |
| B with blur | 24 | 12,013 | 6,253 | - |

- If CGA and Hercules store four pre-shifted copies (5 bytes wide), A becomes
  33,280 on CGA and 53,760 on Hercules, and C becomes 66,560 and 107,520.
- The plan estimated C at about 51KB on VGA and A at about 32KB. These counts
  agree: 53KB and 27KB before blur.
- A also needs a table from the pole direction to a frame number. It was not
  built; the study picks the nearest frame by brute force.
- The brief gives the Hercules ball as 32 x 21 (pixels 1.55 times as tall as
  wide). Plan section 4 scales lines by 1.74, which would make it 32 x 23 and
  slightly tall. The study uses 32 x 21. The plan should settle which.

## How far the roll reads

One turn of the ball is 50.3 pixels of travel **[computed]**. The table is my
reading of the strips **[looked]**.

| px a frame | turn a frame | probe (A) | planet (A) | globe (B and C) |
|---|---|---|---|---|
| 1 | 7 deg | clear | clear | clear in B; C holds each picture 3 frames |
| 2 | 14 deg | clear | clear | clear; C steps unevenly |
| 4 | 29 deg | clear | clear | clear |
| 6 | 43 deg | clear | clear | reads: a continent can be followed across two frames |
| 8 | 57 deg | reads: the lens is seen on two frames running and moves the right way | reads, the same way with the hood | marginal: land comes and goes, the direction is a guess |
| 12 | 86 deg | marginal on the strip; **reads in motion [owner]** | marginal | does not read: a four-picture cycle |
| 16 | 115 deg | does not read: three pictures flicker | does not read | does not read |
| 24 | 172 deg | strobes: lens, vent, lens, vent | strobes | strobes: land side, sea side |

- For the probe I also drew 13, 14 and 15 pixels a frame **[looked, a scratch
  strip, not kept]**. At 13 and 14 the lens still shows on two frames running
  and moves the right way, as at 12. At 15 that is failing. At 16 it shows on
  one frame in three.
- What carries the roll at speed is one large mark that is plainly the same
  thing in the next frame. The globe's coastlines are not that: two frames 57
  degrees apart look like two different planets.
- **A pattern that looks the same upside down repeats every half turn** and so
  aliases at half the speed **[computed]**. Both pole skins were given two
  different poles for this reason.

## Does the quantisation tick? [computed, and looked on the 1 and 2 px rows]

| | a new picture every |
|---|---|
| A, rolling right | 2.25 px on average, between 1 and 4 |
| A, rolling down | 2.63 px, between 1 and 4 |
| A, on a diagonal | 3.01 px, between 1 and 5 |
| C, right or down | 3.14 px, always 3 or 4 |
| C, on a diagonal | 2.49 px, between 1 and 4 |
| B | every pixel |

- Yes, both tick. On the strips at 1 pixel a frame A holds a picture for one
  to four frames and C for three, and then the pattern jumps by that many
  pixels.
- A's steps are uneven (the 128 directions are a spiral, not a grid). C's are
  even along an axis.
- Each step is small enough that the next picture is plainly the last one
  rolled on **[looked]**. The owner watched the probe's GIF and did not raise
  the stepping **[owner, by omission]**.
- From 4 pixels a frame up, B and C show near enough the same pictures
  **[looked]**: the step a frame is larger than C's grid.
- The strip for each A skin also has the exact, unquantised ball beside the
  128-frame one. From 4 pixels a frame up the two differ by a pixel or two a
  frame and read the same **[looked]**.

## The blur regime

### What a blur frame is [looked: the sheets and strips]

- A 16-colour palette cannot show an average, so a first try that picked the
  nearest colour to the smear gave a flat grey ball. It was thrown away.
- What works: each 2-pixel line along the travel takes one material, so the
  frame is a ball crossed by streaks that point the way it is going. A comb
  tail trails behind, so travel right and travel left differ.
- Travel along an axis reads as a fast streaked ball. The diagonal frames are
  rougher: the streaks stair-step.

### Varied, with no phase

- **8 directions x 3 variants = 24 frames.** A variant is the same frame with
  three things redrawn from a fixed pseudo-random number, taken separately for
  every line: where each streak ends (up to 5 pixels either way), how long
  each tooth of the tail is (0 to 4 pixels), and whether the glint is full
  size or one pixel.
- **Nothing in the sequence can read as rolling either way [computed, by
  construction].** No two lines move together, so there is no shift of the
  whole pattern along the travel. The order is also shuffled: each frame steps
  on by one or by two variants, picked by a shift register, so the same
  variant never shows twice running and the order has no direction.
- Two variants of one direction differ in 23 to 54 of the roughly 200 pixels
  **[computed]**. On the strip the seven blur frames now differ visibly: the
  glint blinks, red and cyan streaks lengthen and shorten, the tail's teeth
  change **[looked, `strip-probe.png`]**. Whether that reads as alive rather
  than as noise is for the eye on `roll-probe-A.gif`.
- An untried cheaper idea for VGA: one frame a direction, and flicker the
  band's palette entries instead. It would do nothing for CGA or Hercules.

### The box

- **20 x 16, down from 24 x 20**: 320 bytes a frame on VGA instead of 480
  **[computed]**. 24 frames cost 7,680 bytes on VGA, exactly what the 16 larger
  frames did; 1,920 on CGA; 3,120 on Hercules (40 x 26).
- **The game draws the box offset toward the tail, and the offset differs by
  direction.** The ball's centre sits 8 pixels from the leading side: at x = 12
  in the box for travel with a rightward part, else x = 8; at line 9 for
  travel with a downward part, line 6 for upward, line 7 for level. Against
  the ball's ordinary box that is 0 or 4 pixels left and 0, 1 or 3 lines up.
  The sideways offset is always a whole byte on CGA and Hercules, and the disc
  lands on the same pixels as in an ordinary frame.
- The tail is 4 pixels, except straight up and straight down, where the box
  clips it by half a line (about 3.4 pixels).
- A box sized per direction (20 x 13 level, 16 x 16 upright, 20 x 16 diagonal)
  would total 6,936 bytes on VGA **[computed, not built]**. It saves a tenth
  and adds two more box shapes to the draw.

### The threshold

- **On at 16 pixels a frame, off below 13.** The owner found 12 reads, and on
  the strip 13 and 14 read as 12 does; 16 is where the lens is down to one
  frame in three **[looked]**.
- At 35 frames a second that is 560 pixels a second, the top of the range the
  brief calls a fast pinball. The regime should be rare, as the owner expects.
- The globe stops reading well below this (about 8). If it ships as a skin it
  wants its own lower threshold.

## The probe over the real table [looked: `over-table-*.png`, `extra-rim.png`, frames from `over-table.gif`]

`over-table.gif` rolls the probe over `../art/eh-vga-plate.png` as it was when
the script last ran: the HOLE framing (lines 150-350) and the BASE framing
(400-600), five paths at 4, 8 and 12 pixels a frame. The plate's two displays
are dark, so the script lights them with a stand-in picture in the display
shades (80-95), the lower one half as a solid lit block, the hardest case. It
finds the displays in the plate itself, so it follows the art when a display
moves.

- **The probe stays readable everywhere I put it.**
- **Over the accretion disk:** good. The disk is orange and the probe is
  blue-grey with a cyan band; the cool ball stands off the warm floor even on
  the brightest arm.
- **Over a lit display:** good, for the same reason: amber against blue-grey.
  It reads on the solid lit block and on dark glass with lit letters.
- **In the orbit lanes and on the dark hull:** good. It is the brightest thing
  on the floor.
- **The one weak place is steel.** The rails and wall edges are the same
  blue-grey as the shell. Where the ball crosses a rail, its lit upper-left
  edge runs into the rail for a few pixels. The band, the lens and the shadow
  crescent still say where the ball is.
- A cyan lamp beside the ball borrows the band's colour for a frame or two.
  Minor.
- **The rim tweak tried:** hold the disc's edge ring to shade 1, so the ball
  has a darker edge all round and no palette entry changes. It makes the edge
  a little cleaner on the rails and the lit block, and the ball a little
  smaller on the dark floor. The difference is small (`extra-rim.png`).
  **I did not adopt it**: the ball already reads. It is there if the owner
  sees the rail case bother them in motion.
- Not shown: the flippers and the moon are sprites and are not on the plate;
  lamps and colour cycles are in the plate's one state.

## The case a pole skin cannot show [looked, `extra-pole-axis.png`; the percentages computed]

A pole skin is a function of latitude about its pole. When the pole lies along
the roll axis (in the table's plane, across the travel) the ball turns about
its own pole and **the picture does not change at all**.

- **On the axis it is as bad as it sounds:** twelve identical frames. The
  probe is a ball with a level band and a sliver of lens, sliding.
- **15 degrees off:** the band rocks a little and the lens sliver slides side
  to side. It is alive but reads as a wobble, not a roll. 3.4% of all pole
  directions are this close or closer.
- **30 degrees off:** the band swings and the lens comes round into view. It
  reads as rolling. 13.4% of directions are inside this.
- **45 degrees and beyond:** fine.

So on about one straight run in thirty the ball would look as if it slides,
and on about one in eight it would look lazy. What the game should do:

1. **Start each ball with the pole tilted off every axis.** Free. The study's
   own start is 57 degrees from one table axis and 63 from the other. The
   plunger lane is the longest straight run on the table, so this matters most.
2. **On a bounce, if the pole is within about 30 degrees of the new roll axis,
   tip it out to 30.** One test a collision, not one a frame, and the jump is
   hidden by the bounce. A real ball picks up spin there anyway.
3. **Do not add a steady precession.** A constant extra turn is still a turn
   about one fixed axis for a straight run, so it only moves the dead direction
   somewhere else **[computed, geometry]**.

None of this was simulated over real table trajectories.

## How the globe reads [looked]

- At rest and at slow speeds it reads as a small Earth: blue sea, green land, a
  sand-coloured desert, white at the poles (`cards-globe.png`, `sheet-globe.png`).
- The first map was the raw coastlines plus cloud wisps. Islands and wisps a
  texel or two across twinkled from frame to frame and the clouds looked like
  stray highlights. Smoothing the map and dropping the clouds fixed that.
  Nothing under about 3 pixels survives on a 16-pixel ball.
- Rolling over a pole shows a white band crossing the disc and then the
  mirrored continents. It reads as a planet tumbling, not as a fault.
- The simple lookup (arc length along x and along y separately) and the true
  globe-from-the-equator lookup look almost the same at this size
  (`extra-globe-map.png`). The simple one is used: it is two short tables and
  treats a roll along x and along y alike.

## CGA and Hercules [looked, the cards]

| | CGA (black, cyan, magenta, white) | Hercules (five fixed tones) |
|---|---|---|
| probe | **good.** Cyan shell, white band, magenta lens, a dark checker for the vent | **good.** White ball, black band, the lens a grey disc in a black rim |
| planet | **poor.** Three of its four materials are warm and CGA has one warm colour: bands become white, pink checker and magenta, and the south-facing frames are a magenta disc | fair. Bands survive as white, checker and black |
| globe | fair. Cyan sea, magenta land, white ice. Reads as a planet, not as Earth | fair. White land on a dotted sea. Dim on a black floor |

- Every reduction has a black ring round the disc. On a light floor it
  separates the ball; on a black floor it is invisible and costs one pixel of
  radius.
- The first CGA probe used black for shadow and for the vent. On a black floor
  the ball lost its shape. Nothing inside the ring is solid black now.
- The Hercules frames are rendered at 32 x 21 from the model, not scaled up
  from VGA. Their shade map is computed, not hand-drawn.
- Blur frames were reduced too and looked at for four directions, one variant
  (bottom row of each `cards-*.png`). The streaks survive on both cards.
- The art's CGA palette is black, cyan, light red, white (`../art/PALETTE.md`).
  These cards use magenta. The probe's lens would become light red; nothing
  else about the reduction changes. Not redrawn.

## Recommendation

1. **Event Horizon's ball is the probe, by technique A, 128 frames [owner
   chose the probe].** With blur frames it is 34KB on VGA, 8.6KB on CGA and
   13.9KB on Hercules before any pre-shifting.
2. **Blur: 24 frames (8 x 3) in a 20 x 16 box drawn offset toward the tail, on
   at 16 pixels a frame and off below 13.**
3. **Start the pole off every axis, and tip it away from the roll axis on a
   bounce.**
4. **Leave the probe's palette alone.** It reads over the disk and the lit
   displays as it is.
5. The globe is a good skin for a slower table or as a choice: B on VGA if P4
   shows the lookup fits, C where it cannot. Give it one unmistakable mark.
6. Keep the planet for VGA only, or redraw it for CGA with two materials.
7. A rule for any later skin: one or two large marks a turn, different poles,
   nothing finer than 3 pixels.

## What is still weak

- No cost on the machine is known: not A's pole rotation and frame lookup, not
  B's per-pixel lookup, not the save-under for an offset 20 x 16 blur box.
- I have not seen the varied blur move. It may read as alive or as static.
- The probe over steel rails.
- The diagonal blur frames are rough.
- The pole-axis remedies are reasoned, not simulated.
- `over-table.gif` shows the plate without flippers, moon or lamp changes, and
  its lit displays are a stand-in. It must be re-run when the art moves.
- The planet on CGA; the CGA cards use magenta where the art uses light red.
- The ball has no spin of its own.
- The Hercules ball's height (21 or 23 lines) is not settled.
