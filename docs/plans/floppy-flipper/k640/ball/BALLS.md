# 640K: the ball

**Play them:** `../../retro/play.html` has a ball chooser under each table. The
latest round comes first; the first round's five are at the end, as they were.

# Third round: the phosphor's pattern

The owner, having played it: "phosphor needs to be a bit less symmetric; it
looks awesome when it hits and animates, but its a little hard to read its
rolling."

![the designs](out3/candidates.png)

**The pick is K, ripples off their middle.** One side of the ball is lit: a white
spot, one thin ring and a bold shore, none of them round the same middle, so they
crowd on one side and open on the other. The other side is dark, with one small
island. It is in the page for both tables. The light, the flare, the frame form
and the cost are the second round's.

| to look at | |
|---|---|
| `../../retro/play.html` | **start here.** Phosphor, on either table |
| `out3/k640-ball-phosphor.gif` | the journey, struck at every turn |
| `out3/candidates.png` | ten new designs and the old grid, six images at each of five speeds and ways, VGA over mono |
| `out3/strip-phosphor.png`, `table-phosphor.png` | the pick at every speed and in every state, and on 640K |
| `out3/on-no-carrier.png` | the pick on NO CARRIER in its three scenes |

## What was wrong, measured

Pixel by pixel the grid scored **well**: any quarter turn changed it as much as
most designs change. That was the trap. It moved a lot of pixels and always came
back as another ball with a cross on it. So three measures were added that
are nearer to what an eye does (`out3/scores.txt`; 24 ways of holding the ball, 8
ways of rolling it, the frames the game would show):

- **glance:** the ball blurred by two pixels, compared with itself a quarter, a half
  and three quarters of a turn on;
- **points:** how truly the middle of the light says where the spot is; 1 is always;
- **way:** how often the best match of one image in the next lies the way the ball
  rolls. Here at 12 pixels an image, the hardest.

| VGA | glance, 1/4 1/2 3/4 | points | way at 12 px | by eye |
|---|---|---|---|---|
| the old grid | .13 .13 .13 | .34 | .19 | always a cross |
| A one curved seam | .19 .19 .19 | .40 | .30 | clear marks, but no side is any side |
| B a large spot, a small one | .19 .23 .19 | .64 | .15 | superb for a third of a turn, then nothing |
| C rings crowd one pole | .18 .25 .18 | .83 | .51 | reads well; busy, like a fingerprint |
| D a branching bolt | .16 .21 .16 | .49 | .11 | as B |
| E a land of light | .18 .22 .18 | .66 | .26 | good; its coast gets ragged at speed |
| F one side lit, one ring | .14 .16 .14 | .59 | .27 | clean and good |
| G a comet | .19 .22 .19 | .55 | .17 | as B; the tail is too short to point |
| H a lit side, an island | .17 .21 .17 | .74 | .29 | the easiest to read when slow |
| L three ripples, dark between | .17 .21 .17 | .72 | .58 | strong when fast, busy when slow |
| **K ripples off their middle** | **.20 .27 .20** | **.79** | **.54** | **H's two sides with L's edges** |

In mono K scores .21 .29 .21, .78 and .57, so it holds there too. The measures
compare designs; they do not say what a person sees.

**What the old grid taught:** a bare dark side (B, D, G) is as bad as a grid, because for half a
turn there is nothing to follow. The dark needs its one island.

## How it looks now

- **At rest and slow,** the spot and rings go over the edge, the shore follows as one bright bar, and
  the dark comes up with its island. No two quarters of the turn are alike.
- **The breath starts at the spot** and runs over the shore to the island. It is slow
  beside any roll, so it only shows direction when the ball is nearly still.
- **The flare no longer hides the roll.** The lit side goes pale and not white, so the wires still
  show in it. In the second round the ball was a white disc for three images.
- **CGA state and a real CGA:** white wires on cyan, and the dark side magenta. Three colours,
  three parts. In the CGA state a cyan gap runs along the wires.
- **EGA state:** white and cyan on dark cyan, and a black side.
- **Hercules:** white wires on a half tone, and a black side in a white ring. No longer hollow all round.
- **NO CARRIER:** the terminal's green offline, cyan online, and red when Mom picks up.

## The cost

| | idle, average a 35 Hz frame | idle, worst step | a hit, worst step | a whole hit |
|---|---|---|---|---|
| VGA, and NO CARRIER's three | 2.7 colours | 10 | 15 (1,710 clocks) | 125 to 127 |
| Turbo | 4.4 | 10 | 15 | 127 |
| mono / CGA / EGA states | 1.1 / 0.3 / 0.4 | 5 / 1 / 3 | 13 / 6 / 9 | 48 / 13 / 33 |

**As an unlock beside the bit:** in memory a ball is 28,536 bytes on VGA, 10,570 on CGA and
17,098 on Hercules in the file's form, whichever it is. If the game loads only the ball chosen, a second one
costs **no memory, only disk**: about 10KB for VGA, 5.3KB for CGA and 8.3KB for Hercules by
zlib-9, a little more by the engine's LZ4, and 960 bytes of colours a state before packing. On NO CARRIER instead it
would replace the face and cost about 2.6KB more than it on VGA.

## Still weak in this round

- Face on, the spot and its ring look a little like an eye. They are off their middle, which helps, and it lasts one
  or two images.
- At 12 pixels an image four pictures still make a turn. K is the best of these there, and not good.
- The blur frames are the study's streaks and do not show the two sides. In two short runs of the page 7% and 10% of the images were blurred.
- In mono over the bus ribbon the dark side is the quiet one.
- NO CARRIER's red over the lit hall and the cyan over the plasma's own cyan are its closest matches; the rim parts them.
- Nobody has seen it at 35 images a second on a real VGA.

`python3 kball3.py` writes `out3/` in about 50 seconds.

# Second round

The owner on the five: the bit "probably" for 640K; the faces are "more of an
internet thing", so they go to NO CARRIER (`../../nocarrier/ball/BALLS.md`);
and phosphor in motion, with its lines made to glow by palette on VGA.

| to look at | |
|---|---|
| `../../retro/play.html` | **start here.** The balls rolling in play, glowing and struck |
| `out2/k640-ball-phosphor.gif`, `-bit.gif` | the journey of the first round's GIFs, struck at every turn |
| `out2/strip-phosphor.png`, `strip-bit.png` | sixteen images at each speed, then a hit in every state |
| `out2/table-phosphor.png`, `table-bit.png` | on the table in seven looks |
| `out2/zeros.png` | the zeros tried |

## The bit: what to use on 640K

![the zeros](out2/zeros.png)

- **The zero is now tall, square and slashed**, like the zero in the PC's own
  character ROM and in this table's `640K`. The slash is in the magenta of the
  other half. With its corners and slash, half turned away it is still a
  character and no longer an eye.
- Tried and left: a thin outline (weak at this size), a dot (an eye again), and
  no slash (clean, but a box or a D when half turned).
- **The 1 is heavier**, three pixels and a wide foot.
- **Struck, the digits light:** the 0 orange, the 1 gold, cooling over a third of a
  second. In mono the 0 brightens and the 1 darkens. The shells do not change, so the ball keeps its shape.
- On Hercules the slash is black ink. The two old cards have no flash.

## Phosphor, alight

![the glow](out2/strip-phosphor.png)

**The answer is yes, and it changes the ball.** In the first round it was a dark
ball on a dark board. Now it is the brightest thing there, because the glass
itself carries a dim light at its rim and beside the wires.

**How it is laid out.** The 16 entries are lamps and not shades: the rim, two of
glass, the glint, **eight bands of wire counted from the spot to the far side**, the
halo, two of the spot, and the bloom beside the wires. The bands follow the ball's
own axis, so a light can run along the wires however the ball lies.

- **Idle: a slow breath that starts at the spot** and spreads to the far side,
  1.2 seconds round. A light running the whole length was tried first: lovely at rest,
  but on a rolling ball it dimmed wires at random and the ball came and went. A
  plain breath was steady but dead at rest. This is between the two.
- **Flare:** struck, every wire goes white and the light spills into the glass; the
  glass is dark again in a tenth of a second and the wires take about 0.4.
- **Turbo:** ember red and orange, and the breath runs 1.7 times as fast.

| | how it looks |
|---|---|
| VGA, mono | bright green wires and rim. **Found at once now**, dimmest moment included |
| VGA, CGA state | magenta glass, cyan wires, and white sparks running along them (a breath in four colours would be one jump) |
| VGA, EGA state | cyan on dark blue and black |
| VGA, 256 colours | blue-white, the real colour of a P4 tube |
| a real CGA | the same magenta and cyan, still. A solid, easy ball; no glow |
| a real Hercules | a white ring with white wires on black. It reads, but it is a **hollow** ball, the weakest of the six there |

**The captive ball glows with it**, because it is drawn in the same entries. Struck
together, both flare together, and that is right. But a bumper at the top of the table
also flashes the ball in the processor. When both are in view it looks like a link
between them, which suits this table. If it is not wanted it costs 16 more colours, and the table has none.

### What it costs [computed, `out2/cost.txt`]

Only colours that change, at 114 clocks each. The table's own programs take about
40 a frame on average, at most 49 (`tools/fftable.py`), and about 98 fit.

| | idle, average a 35 Hz frame | idle, worst step | a hit, worst step | a whole hit |
|---|---|---|---|---|
| phosphor, VGA | 2.8 colours (320 clocks) | 10 (1,140) | 15 (1,710) | 127 colours over 0.46 s |
| phosphor, Turbo | 4.5 | 10 | 15 | 130 |
| phosphor, mono / CGA / EGA states | 0.9 / 0.4 / 0.5 | 6 / 2 / 5 | 14 / 12 / 11 | 44 / 27 / 32 |
| bit, any state | none | none | 6 (684) | 36 (12 outside VGA) |

- 49 and 15 are 64, so the worst frame fits.
- Ten idle steps a second, 16.7 in Turbo; a flare steps every other image.
- The frames cost what every ball's do: 28,536 / 10,570 / 17,098 bytes.
- The programs are 12 idle and 8 flare frames of 48 bytes: 960 bytes a state, 4,800
  for the five; the bit's are 7 frames, 336 bytes a state.
- The engine needs one new thing: a cycle that plays **once, from now**, over another.

## In the page

- The pole is turned by the distance / 8 and the nearest of the 128 frames is
  drawn, as FLIPPER-SPEC 6.8. **The browser draws 60 images a second, not 35,** so
  the roll reads better there than it will on the machine; judge the top speeds by the GIFs.
- Blur comes on at 560 pixels a second and goes at 455, the same speeds as 16 and 13 a
  frame. In two short runs **7% of the images were blurred**. That is this model, not the final one.
- Checked in a headless browser: no errors, both tables, all states, at 390 and 1,200 wide.

## Still weak in this round

- The bit's 0 arriving over the lower edge shows its dark top first, a bar for an image or two.
- The bit's flash is small: its orange cools through brown. It is a detail and not an event.
- A flare is a white ball for about three images, and its roll cannot be seen then.
- On the bus ribbon in mono the phosphor is found, but its pattern is lost in the lines.
- Phosphor's blur frames are bright streaks on blue, and read less as a globe than the rest.
- Nobody has seen the glow at 35 images a second on a real VGA.

`python3 kball2.py` writes `out2/` in about 16 seconds, `kball.py` is the first
round's and writes the same bytes as before.

# First round

![all five](out/contact.png)

Left: eight images running at 2, 6 and 12 pixels an image, rolling down. Right:
the ball over traces and over the memory chips, in the table's four states and
on the two old cards.

**My pick is 5, CHARACTERS 1 AND 2.** The choice is the owner's. The second is 4.

Every verdict here comes from still pictures: strips, table pictures and
single frames of the GIFs. **I cannot watch a GIF play**, and in Event
Horizon's study the owner's eye was kinder than mine at 12 pixels an image.
Nothing here was run in the engine or on the 8088.

| to look at | |
|---|---|
| `out/k640-ball-1.gif` to `-5.gif` | **start here.** Rolling on the spot at 2, 6, 12 and 18 pixels an image, and one journey over the table in its four states, 35 images a second |
| `out/strip-N-*.png` | twelve images running at each speed, then in every state and on both old cards |
| `out/table-N-*.png` | on the traces, the chips, the bus ribbon, the monitor, the wind and a steel rail, in all six looks |
| `out/captive-and-signal.png` | the ball in the processor, and the signal on its wire |
| `out/frames-N-*.png` | all 152 frames and the four palettes |

## The five

### 1. The ball out of the mouse
Matt grey rubber, a tan line of lint a little off the middle, a worn shiny
patch on one side and the moulding ring on the other.
- **Good:** the best story, since the table has no mouse until this falls out
  of one. The lint line is a clear stripe at every speed.
- **Bad:** the dullest of the five, and **the weakest where the ball rides the
  bus**: grey on grey ribbon in EGA and VGA, cyan on cyan in the CGA state. It
  is also the nearest to Event Horizon's probe: grey, a band, a spot.

### 2. Steel, etched with a die
A violet die with a lit core in a gold frame, four traces to a gold ring, and a
round gold pad on the far side.
- **Good:** the most handsome up close, and the most of this table.
- **Bad:** the busiest. At 6 pixels an image the gold lines change shape from
  image to image, and at 12 the die is all one can follow. Steel and gold are
  also the capacitors' colours. On Hercules it breaks into pieces.

### 3. A globe of phosphor
Dark glass, a cage of glowing wire and one white spot. The glow is green in
mono, cyan in the CGA state, bright green in EGA, blue-white in VGA.
- **Good:** nothing else on the table looks like it, and the spot is easy to
  follow. Its glow could pulse by palette alone.
- **Bad:** **a dark ball on a dark board.** In mono, where every game begins,
  it nearly vanishes among the traces. When the spot is behind, only thin
  wires are left. The full wire grid was tried and read as scribble; this has
  an equator and four spokes a side.

### 4. A bit
A white half with a black **0**, a magenta half with a white **1**.
- **Good:** the clearest roll of all, white then magenta then white, and the
  digits read. Magenta is the one strong colour the board hardly uses.
- **Bad:** a half-turned 0 looks like an eyeball. (With a red half and a dark
  seam it was a well known toy, which is why it has neither.) It has no
  character beyond the idea.

### 5. Characters 1 and 2 (my own idea)
The first two characters of the PC's own set, the two faces every owner of one
met by accident: a yellow ball with a dark smile, and on its far side a blue
one with a white smile.
- **Good:** it reads as itself from two dots and a line, so the faces survive
  16 pixels, one bit a pixel, and speed. Two halves of strongly different
  colour carry the roll as the bit's do, and the faces add what no other
  candidate has: one looks forward to seeing it come round. It is of this
  machine and not of pinball in general.
- **Bad:** it is **comic**, on a table drawn with a straight face. The blue half
  is weaker than the yellow: on EGA's blue memory board and on the Hercules it
  is the dimmer side of the ball. In mono and on the CGA the colours that make
  it charming are gone and only the smile is left, which is enough. An eye is
  two pixels, so a face near the edge can lose one.

## Why 5

The owner asked for a pattern that is recognised and that visibly rolls. A
face is the most quickly recognised thing there is, and it is never mistaken for a repeat
of itself. It has the bit's two-tone roll and stands out in every state,
**including mono**, where the light half is the brightest large shape on the
board. If a smile is wrong for the table, 4 does the same work with a straight face.

They are also cheap to keep: any of them could be a choice in the shell later,
at one ball's chunk of file each.

## How each speed reads

| pixels an image | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| 2 | clear | clear | clear | clear | clear |
| 6 | clear | busy | clear while the spot shows | clear | clear |
| 12 (a quarter turn) | marginal | poor | poor | marginal, each half still known | marginal, each face still known |
| 16 and up | blur frames | | | | |

At 12 any ball shows only four pictures a turn; that is the geometry and no
drawing cures it. The blur starts at 16 and ends below 13, as Event Horizon's.

## What is new in the method

- **A mark that is not round.** A frame knows only where the pole is, so Event
  Horizon's skins are rings. But a mark needs only an *up*, and an up can be
  chosen: each frame turns the mark by the shortest turn from the front of the
  ball to the pole. A face or a digit therefore comes over the edge the right
  way up and leaves the right way up, whichever way the ball rolls. The mark's own
  spin is given up. **The engine needs nothing for it.**
- **Marks settle on the pixel grid** (moved less than half a pixel). Without
  it an eye was one, two or three pixels wide from image to image and the face twitched.
- **A dark rim.** Shade 0 is the edge ring and nothing else, dark in nearly
  every palette. Event Horizon's study tried this and left it out. Here I
  compared both, and on the ribbon, the chips and in CGA colours it is what parts the
  ball from the lines behind it. The ball looks a pixel smaller all round on plain dark board.
- **Four palettes each.** Mono uses only the table's twelve greens, CGA the
  card's four colours, EGA its sixteen. A card fitted changes these 16 entries
  with the rest.
- **It starts 25 degrees off facing the player** (`start` in the JSON), so a
  face crosses near the middle on the first roll down or along the bus, and
  the pole is far from both axes. Event Horizon's rule for a bounce still
  applies: tip the pole out to 30 degrees from the new roll axis.

## The captive ball

**It should be the same candidate as the ball in play, from the same frames,
resting with its second side to the player.** With 5 the processor holds a blue
character 2, which turns to yellow as it is struck and is always blue again
when it lands, because it falls exactly as far as it rose. With 4 it is a 1.
It costs no frames and no palette. A different candidate would cost a second
set and 16 more colours, and the table's colour runs leave none free.

## The signal

8 x 7 pixels, three phases (a drop, a cross, a spark); 16 x 11 on Hercules. It
is made of the ball's own entries, so it changes colour with the video card.
It is the same shape for every candidate and has no direction, so one set
serves every bend of the wire. The drop is the weakest on a pale wire in mono:
show the cross more often there. In motion it is untested.

## Sizes [computed]

`tools/fftable.py`'s own `ball_chunk()`, given each candidate in the probe's
place, so these are the bytes the engine would load. Every size is equal to
the probe's, and the tool's own checks (one outline for all 128 frames, runs a plane)
pass. 128 pole and 24 blur frames each.

| | VGA | CGA | Hercules |
|---|---|---|---|
| in memory, any candidate | 28,536 | 10,570 | 17,098 |
| packed (zlib-9), 1 | 8,144 | 3,894 | 6,768 |
| 2 | 9,379 | 4,699 | 8,287 |
| 3 | 8,676 | 4,603 | 8,063 |
| 4 | 7,484 | 3,790 | 6,544 |
| 5 | 7,358 | 3,679 | 6,406 |

- CGA and Hercules are the file's form; the load module still makes its four
  shifted copies, 58,702 and 94,990 bytes, as for the probe.
- The engine's file is packed with LZ4, so it will be somewhat larger than the zlib figures.
- The signal is 168 bytes on VGA before any run list.
- A new picture comes every 2.00 pixels rolling right and 2.34 down.

## For whoever wires it in

- `out/k640-ball-N.json`: the first keys are `sim/build_web.py`'s `ball_data()`
  exactly, and all nine blobs were opened with `ffui.js`'s own `blob()`. New: `pals`
  (mono, cga, ega, vga), `start`, `spark`, `cga`, `herc`. Values are 0-15, 255 clear;
  CGA values are 0-3, Hercules 0-1.
- `kball.Ball(kball.Char())` has the attributes the engine's tool reads. Two
  places need a change: `fftable._ball()` names the probe, and its Hercules
  frames come through `ffball.herc_of()`, which knows only rings; use `ball.hframes`.
- The pole directions are Event Horizon's, so the pole map is the same table.
- New work: writing entries 64-79 with a video card's palette, the start pole
  per table, a second ball drawn from the same frames, and the signal.

## Still weak

- The Hercules plate of this table is not drawn yet. The pictures use a
  stand-in made here, and its ribbon is a middle grey that hides a half-tone ball. Look again
  when the real one exists.
- CGA is shown in cyan, magenta and white, as the table has it. If the real
  card starts in black and white, the magenta half needs a second set of
  colours there: not made.
- The blur frames are the study's streaks: a striped ball, not a smeared face.
  The diagonals are still rough.
- The ball was drawn over the table, never under anything.

`python3 kball.py` rewrites `out/` in about 22 seconds on four cores, the same
bytes each run. `out/` is 9.4MB, of which 8.4 is the five GIFs; Event Horizon's
GIFs are not tracked, and these could be left out the same way.
