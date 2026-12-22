# Floppy Flipper: the ball study

A host-side visual study for plan section 7 and probe P4
(`docs/plans/FLOPPY-FLIPPER-PLAN.md`). It compares the three candidate ways of
drawing a rolling ball by looking at them and by counting frames and bytes.

**It measures nothing on the 8088.** Every cost below is a count of frames or
bytes. What a draw costs in cycles is still probe P4's to find.

Every statement is marked **[looked]** (I read the image named) or
**[computed]** (arithmetic or `stats.txt`). One limit applies to all of the
looked-at verdicts: **I cannot watch a GIF play.** The verdicts come from the
strips and from single frames pulled out of the GIFs. The GIFs are there for
the owner to watch, and a verdict here that the moving picture contradicts is
wrong.

## Files

All in `docs/plans/floppy-flipper/ball/`. `python3 ffball.py` rewrites every
one in about ten seconds, with the same bytes each run **[computed]**.

| file | what it is |
|---|---|
| `ffball.py` | the generator |
| `sheet-probe.png`, `sheet-planet.png`, `sheet-globe.png` | every frame at VGA size, then the 16 blur frames and the palette |
| `cards-*.png` | twelve frames on VGA, CGA and Hercules, each on a dark and a light floor, then four blur frames on each card |
| `strip-*.png` | ten consecutive displayed frames at each speed. **The image to judge by** |
| `roll-probe-A.gif`, `roll-planet-A.gif`, `roll-globe-B.gif`, `roll-globe-C.gif` | the ball crossing a floor at each speed, two diagonals, a lob and a curve, with blur frames above the threshold |
| the same four with `-noblur` | the same passes with the blur regime off |
| `extra-size.png` | a 16x13 ball beside a 16x14 one |
| `extra-globe-map.png` | the globe's map, and the two lookups tried |
| `extra-shade.png` | the fixed shade map |
| `stats.txt` | the computed figures quoted here |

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
- **Blur frames** for each: 16 directions, in a 24 x 20 box. The ball keeps its
  round leading edge and gets a 4-pixel comb tail behind it.
- No fourth skin was made. A plain chrome ball (one frame, cannot alias) would
  be the useful baseline and is not here.

## Counts [computed]

Raw pixels in the box. No masks, no index tables, no pre-shifted copies.

| | frames | VGA | CGA | Hercules |
|---|---|---|---|---|
| one frame | 1 | 208 (16x13) | 52 | 84 (32x21) |
| one blur frame | 1 | 480 (24x20) | 120 | 192 (48x32) |
| **A, probe or planet** | 128 | 26,624 | 6,656 | 10,752 |
| **C, globe** | 256 | 53,248 | 13,312 | 21,504 |
| **B, globe** | none | 4,096 map + 208 shade map + 29 bytes of lookup | the same map | ruled out by the plan |
| blur frames, any skin | 16 | 7,680 | 1,920 | 3,072 |
| A with blur | 144 | 34,304 | 8,576 | 13,824 |
| C with blur | 272 | 60,928 | 15,232 | 24,576 |
| B with blur | 16 | 12,013 | 6,253 | - |

- If CGA and Hercules store four pre-shifted copies (5 bytes wide), A becomes
  33,280 on CGA and 53,760 on Hercules, and C becomes 66,560 and 107,520.
- The plan estimated C at about 51KB on VGA and A at about 32KB. These counts
  agree: 53KB and 27KB before blur.
- A also needs a table from the pole direction to a frame number. It was not
  built; the study picks the nearest frame by brute force.
- The brief gives the Hercules ball as 32 x 21 (pixels 1.55 times as tall as
  wide). Plan section 4 scales lines by 1.74, which would make it 32 x 23 and
  slightly tall. The study uses 32 x 21. The plan should settle which.

## How far the roll reads [looked, the strips]

One turn of the ball is 50.3 pixels of travel **[computed]**.

| px a frame | turn a frame | probe (A) | planet (A) | globe (B and C) |
|---|---|---|---|---|
| 1 | 7 deg | clear | clear | clear in B; C holds each picture 3 frames |
| 2 | 14 deg | clear | clear | clear; C steps unevenly |
| 4 | 29 deg | clear | clear | clear |
| 6 | 43 deg | clear | clear | reads: a continent can be followed across two frames |
| 8 | 57 deg | reads: the lens is seen on two frames running and moves the right way | reads, the same way with the hood | marginal: land comes and goes, the direction is a guess |
| 12 | 86 deg | marginal: the lens shows on two frames in four, nothing to follow between | marginal | does not read: a four-picture cycle |
| 16 | 115 deg | does not read: three pictures flicker | does not read | does not read |
| 24 | 172 deg | strobes: lens, vent, lens, vent | strobes | strobes: land side, sea side |

- The plan's rule, a quarter turn or about 12 pixels a frame, is the outer
  limit for a skin with **one strong mark a turn** (the lens, the hood). It is
  too generous for the globe, which is readable to about 6 and guessable at 8.
- What carries the roll at speed is one large mark that is plainly the same
  thing in the next frame. The globe's coastlines are not that: two frames 57
  degrees apart look like two different planets.
- **A pattern that looks the same upside down repeats every half turn** and so
  aliases at half the speed **[computed]**. Both pole skins were given two
  different poles for this reason. A symmetric band planet would read only to
  about 6 pixels a frame.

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
  rolled on **[looked]**. Whether the stepping is objectionable in motion I
  cannot say from a strip. Watch the first two passes of `roll-globe-C.gif`
  against `roll-globe-B.gif`.
- From 4 pixels a frame up, B and C show near enough the same pictures
  **[looked]**: the step a frame is larger than C's grid.
- The strip for each A skin also has the exact, unquantised ball beside the
  128-frame one. From 4 pixels a frame up the two differ by a pixel or two a
  frame and read the same **[looked]**.

## The blur frames [looked: the sheets, the strips, frames from the GIFs]

- A 16-colour palette cannot show an average, so a first try that picked the
  nearest colour to the smear gave a flat grey ball. It was thrown away.
- What works: each 2-pixel line along the travel takes one material, so the
  frame is a ball crossed by streaks that point the way it is going. A comb
  tail of 4 pixels trails behind, so travel right and travel left differ.
- It reads as a fast streaked ball on travel along an axis. The diagonal frames
  are rougher: the streaks stair-step and the comb turns into a checker.
- The frame carries no phase, so it cannot alias. It also does not turn: at 16
  and 24 pixels a frame the ball is a fixed picture sliding. That is the
  design, and the strip shows it plainly.
- **Where the threshold should sit:** on at 13 to 14 pixels a frame, off below
  10 to 11. The study uses 14 and 11. For the globe alone, on at 12 would be
  better, since it has already stopped reading there.
- The box is 24 x 20, not "a few pixels bigger": the tail can point any way, so
  the box must hold 12 pixels from the centre on every side. A box per
  direction would be smaller and was not tried.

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
- It is not geometrically a sphere away from the centre, and I could not see
  that it mattered.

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
- Blur frames were reduced too and looked at for four directions only
  (bottom row of each `cards-*.png`). The streaks survive on both cards.

## Recommendation

1. **Event Horizon's ball is the probe, by technique A, 128 frames.** It reads
   furthest (to 8, marginally 12), it is the best of the three on CGA and
   Hercules, and with blur frames it is 34KB on VGA, 8.6KB on CGA, 13.8KB on
   Hercules before any pre-shifting.
2. **Blur frames are needed from about 13 pixels a frame up, for every skin.**
   Without them 16 and 24 flicker or strobe.
3. **The globe is a good skin for a slower table, or as a choice, not as the
   ball that has to read at speed.** If it ships: B on VGA if P4 shows the
   lookup fits the frame, because it does not tick and costs 4KB instead of
   53KB; C where B cannot run. Give it one unmistakable mark (a larger desert,
   a single big continent) before judging it again.
4. **Keep the planet for VGA only**, or redraw it for CGA with two materials.
5. A rule for any later skin: one or two large marks a turn, different poles,
   nothing finer than 3 pixels.

## What is still weak

- Nothing was watched in motion. The owner's eye on the GIFs outranks every
  verdict above.
- No cost on the machine is known: not A's pole rotation and frame lookup, not
  B's per-pixel lookup, not the save-under for a 24 x 20 blur box.
- A pole skin stops changing when its pole lies along the roll axis, as a real
  banded ball would. It is geometry **[computed]**; I did not draw that case,
  and it may read as sliding on a long straight run.
- The diagonal blur frames are rough.
- The planet on CGA.
- The ball has no spin of its own: a collision changes only where it is going.
- The Hercules ball's height (21 or 23 lines) is not settled.
