# Floppy Flipper: the simplest possible occlusion - can we afford it?

**A study, taken 2026-12-22** on branch `floppy-flipper` at `0cffe7f66` plus
that round's engine changes (FLIPPER-SPEC 54), on MartyPC (the commit pinned
in `tools/martypc/UPSTREAM`). **Nothing here ships.** One prototype was
built, on the VGA, behind a build define no Makefile rule sets (`FF_OCC`);
`python3 tests/flipper/ffocc.py --count --look --price` reproduces every
measured figure below. MartyPC's VGA charges no ISA wait states: the VGA's
clocks are FLOORS. The CGA's and the Hercules's figures are ESTIMATES from
their code, and each is marked so.

The owner: *"Right now we have no vertical occlusion, so when the ball is
'below' the purple rail it has no way to show it. We move so fast this is
normally not a huge issue, but research the most basic, simple, vertical
occlusion possible - is that something we are even close to being able to
afford?"*

## The answer

**Yes, on all three cards, and the model already knows everything the
engine would need.** The physics keeps the ball's level every step
(`ffs_level`: 0 the floor, 1 the ramp), so the whole of it is one question an
image - *is the ball on the floor, and does its box lie on something that
stands above the floor?* - and, when the answer is yes, putting the plate's
own pixels back over the ball where a one-bit COVER layer says so.

Built and measured on the VGA: **250 clocks an image when the ball is off
the floor or outside the ramp's rectangle, 1.1k inside it with no rail near
(over half the images: the ramp goes round the whole table), 8.0k at the
median and 13k to 16k at the worst with the ball on a rail (9 images in 100)
- 1.0k clocks a frame over a played game, 0.7% of a frame.** The CGA and the
Hercules compose the ball through a mask in RAM, so there the cover is ANDed
into that mask, which is cheaper than the VGA's way: about 3.5k and 4.5k an
image at a rail (estimated). What it costs in late frames is under what a
run can show (4 of 768 with the cover and 4 without in one session, 5 and
5, 6 and 6 in two others); by the engine's own rule of thumb it is one more
late frame in a thousand.

It is not free in the one place the game has no room: **the upper flipper
stands beside the ramp's right-hand rails**, so a strike there is both the
dearest frame the game has and a frame with the ball on cover. The smallest
version worth building therefore leaves the cover out of a long image (the
ball shows over the rail for that one image, as it does today).

![the ball drawn over the rails, as it is today](flipper-occlusion-2026-12-22/ball-over-the-rails.png)
![the same ball, the prototype's cover written](flipper-occlusion-2026-12-22/ball-under-the-rails.png)

*The prototype on MartyPC's VGA, four times life size: a ball put on the
floor under the ramp's left-hand rails (x 30, line 369), with the cover map
empty and with it written. The engine, the plate and the ball are the same.*

## What the model knows

- **The level.** `ffs_level` (`apps/flipper/ffphys.inc`; `self.level` in
  `sim/ffsim.py`) is 1 from `EV_RAMP_IN` until the ball leaves the ramp
  (`EV_RAMP_DONE`, `EV_RAMP_BACK`), 0 otherwise, and the engine has it after
  every step. Nothing is asked of the physics. The prototype's whole engine
  half is three instructions: the level becomes a bit of `FFV_BALLC`'s flags
  (`FFG_FLOOR`).
- **Where the floor runs under the ramp.** The ramp goes round the whole
  table - up the right side from its mouth at (225, line 362), across the top
  at line 134, down the left side to (42, line 472) - and 5,020 of its
  channel's 7,608 pixels (the model's level-1 map) have free floor beneath
  them (the level-0 map). The ball can be under two thirds of it.
- **What the engine does NOT know** is which pixels stand above the floor.
  That is art, not physics: the table file has no such layer today.

## How much cover there is on this table

Counted from a STAND-IN for the layer the plate generator would supply: the
VGA plate's pixels in the ramp's violet within 14 pixels of the ramp's
channel, where a floor ball's own frame can reach them (`ffocc.py --count`).

| | VGA plate |
|---|---|
| cover pixels | 2,128, x 25 to 277, lines 123 to 465 |
| as spans | 995 on 343 lines, 5 a line at most |
| VGA addresses (4 pixels) that hold some | 1,242 |
| tiles of 16 pixels by 8 lines that hold some | 161 of 1,500 |
| floor places where the ball's frame lies on some | 13,378 of 120,168 (11.1%) |
| the most under one ball | 43 of its 168 pixels, in 27 addresses |
| the autoplayed game, 6,144 images, a ball in play on 5,391 | on the ramp 155 (2.9%); on the floor and on cover **385 (7.1%)** |

The CGA's plate is the same 320 by 600 grid, so about the same count. The
Hercules's is 640 by 936: about 6,500 pixels (scaled, not counted).

## The candidates

| | what it is | where it fits |
|---|---|---|
| **(a) the cover in the ball's mask** | while the ball is composed, the cover's bits are added to the mask that keeps the table and taken out of the frame's pixels | **the CGA and the Hercules**: `ff6845.inc ffv_blit` is three words a row of `mask AND, frame OR` into a box buffer in RAM. The VGA has no mask to put it in: its ball is runs of pixel bytes a plane (`ffvga.asm ffv_planes`), and clipping a run is work a pixel |
| **(b) the plate put back over the ball** | after the ball is composed, the plate's pixels are copied back where the cover says | **the VGA**: every path of `ffv_v_ballc` already holds the plate under the new box in a save area in VRAM (`[ffv_snew]`) beside the composed box (`[ffv_cpos]`), so one covered address is one latched byte through a map mask of its covered pixels. BUILT |
| (c) the cover as spans a line | (x, length) lists in place of a bitmap | nowhere. It saves memory nobody is short of (3KB against 22KB on the VGA) and each box line's spans must be found and turned back into masks every image. The bitmap is the cheaper in clocks |
| (d) cover by the address, not the pixel (VGA) | put back whole 4-pixel addresses, no map mask | not worth it: it saves one `OUT` of a put's five instructions and takes a notch of up to 3 pixels out of the ball beside every rail |
| (e) the rail as a sprite drawn after the ball | the covering art kept as its own run streams | nowhere: the art is the table's, not a sprite - the runs would be made for every box |

So the cheapest form differs by card, and each card's is the one its ball
path already is.

## The prototype (VGA, candidate b)

`apps/flipper/ffvga.asm ffv_cover`, 332 bytes, called after the ball is
composed at each of `ffv_v_ballc`'s three sites; 10 bytes in the engine. In
order, cheapest test first:

1. the ball is not on the floor: out (62 clocks, measured);
2. its new box does not meet the cover's rectangle: out (250);
3. **a coarse map** - a byte a tile of 4 addresses by 8 lines, 1,500 bytes
   for the whole table - says no tile the box lies in holds cover: out (1.1k
   at the median, 1.4k at the worst: it is a multiply and two small loops,
   and a table of the tile rows' places would halve it - not built);
4. else the box's addresses are looked at two at a time in a map of a byte
   an address (its low four bits, a bit a pixel) and each one that is not 0
   gets its put.

The first build had no step 3 and looked at every address of every box
inside the rectangle - which, because the ramp goes round the whole table,
is most of the playfield: **6.2k clocks an image at the median and 2.8k a
frame over the game.** The coarse map is what makes the usual image cheap,
and its own 1.1k is now the larger half of what the game pays.

**Measured** (`ffocc.py --price`: the replayed game of `ffe8.py`, 768 images
at half refresh, the same boot, the map written and then empty):

| clocks | the map written | the map empty |
|---|---|---|
| `ffv_cover`, every call (515 composes with a ball) | median 1,105 | median 252 |
| ...out at the level or the rectangle (159 calls) | median 248, worst 258 | 252, 268 |
| ...out at the coarse map (287 calls) | median 1,124, worst 1,377 | - |
| ...the box scanned, tests and all (69: **9% of the images**) | **median 7,992, 95th 10,659, worst 12,891** (15,627 in one of four runs: a timer tick falls in some) | none |
| `ffv_cover` over the run, a frame | **1,140** (1,136 to 1,145 in four runs) | 162 |
| the compose (`FFV_BALLC`): mean / 95th / worst | 15,462 / 28,179 / 35,884 | 14,603 / 23,255 / 31,001 |
| retraces missed in 768 frames | 4 (5 and 6 in two other sessions) | 4 (5, 6) |

The scan alone is 6.8k at the median, dearer than its instruction count
said it would be (4k): a line of the box is about 200 clocks of loop round
its three looks, whether or not anything is covered, and a put is about
110. A scan written for the box's own widths (five and six addresses,
unrolled) should be about 4k; that was not built.

## The price, by card

Clocks an image. "At a rail" is the box on a tile that holds cover.

| | nowhere near (9 in 10) | at a rail: usual / worst | a frame, over a played game | measured? |
|---|---|---|---|---|
| **VGA** (b) | 250 outside the rectangle, 1.1k inside | 8.0k / 13k to 16k | +1.0k of 136k | measured (floors) |
| **CGA** (a) | the same tests: about 0.3k and 1.1k | about 3.5k / 4k | about +0.8k of 159k | estimated |
| **Hercules** (a) | about 0.3k and 1.1k | about 4.5k / 5.5k | about +0.9k of 188k | estimated |

Where the estimates come from: `ffv_blit`'s row is `lodsw / and ax, [es:di] /
or ax, [bx + si] / stosw` three times, about 70 clocks a word. With the
cover it reads one more word, ORs it into the mask and ANDs its complement
into the frame: about 50 clocks a word more, 150 a row. A roll frame is 13
rows on the CGA and 21 on the Hercules, a blur frame 16 and 26: 2.0k to 2.4k
and 3.2k to 3.9k, with the same three tests in front (the 1.1k of the
prototype's, which is what the "a frame" column is mostly made of on every
card). The Hercules's is the dearer because its ball is bigger, and its
frames are the ones with the least to spare (7 or 8 late of 768 today,
against 4 or 5 on the VGA).

| | VGA | CGA | Hercules |
|---|---|---|---|
| RAM: the fine map over the cover's rectangle | 21,952 bytes (a byte an address, 64 by 343) | about 22KB (the picture's own bytes, 64 by 343) | about 34KB (64 bytes by 535 lines) |
| RAM: the coarse map | 1,500 | 1,500 | about 2,400 |
| the table file, stored (lz4) | 1,693 + 141 bytes (measured on the stand-in) | about the same | about 3KB |
| code | 332 bytes in the module, 10 in the engine (measured) | about 200 bytes of `ff6845.inc`, which both modules carry | the same |

A bit a pixel on the VGA would halve its map (10,976 bytes, 1,593 stored)
and cost a shift an address; with 136KB free there, a byte an address is
the right spend.

## Memory

The Hercules build has about 88KB free and the VGA about 48KB more: the
maps fit on every card, as claims of their own or in the modules. In a
module the VGA's would stand at 40.1KB (16.5KB today; `tools/ffsize.py`
watches at 40KB and fails at 64KB) and the Hercules's at 52KB, so there a
claim is the better home. The engine part (48.6KB of 64KB) needs 10 bytes.
The 360KB game disk has 36 clusters free of 354; three cards' cover is
about 7KB stored, 7 clusters.

## What the art track would have to supply

`docs/plans/floppy-flipper/ehart.py` already keeps a `cover` canvas
("opaque things above the floor": every `paint(..., cover=True)`), which is
the walls, the bumpers' caps and the wormholes' rims as well as the ramp. The
layer wanted is narrower:

- **the ramp's rails past its mouth, its hoops and its wires** - what a ball
  on the floor passes UNDER. Not the walls or the caps (the model keeps the
  ball a radius off them: its frame never lies on them), not the ramp's bed
  (it is painted translucent: the ball shows through it), and not the
  mouth's guides and sill, which stand on the deck;
- **one bit a pixel of each card's own plate, after that card's reduction**:
  the VGA's and the CGA's on the 320 by 600 grid, the Hercules's on its 640
  by 936. It must be exact to the pixel - a cover bit that is not the rail's
  punches a hole of floor into the ball, and a rail pixel with no bit leaves
  the ball over it. On the Hercules the bit is the rail's footprint, its lit
  dots and its unlit ones;
- about 2,100 pixels a card here (6,500 on the Hercules), and the model's
  level-0 map says which of the generator's cover a floor ball can reach,
  as `ffocc.py`'s stand-in does.

`tools/fftable.py` would store it as one more chunk a card (the rectangle,
the fine map, the coarse map) and refuse a cover wider than the module's
map.

## The erase, the blur and roll frames, and props under the ball

- **The erase is untouched.** On the VGA the old box goes back from its
  save area, which holds the plate whole - rails and all - whatever was
  composed over it. On the CGA and the Hercules the box is refilled from the
  RAM picture. Neither knows the cover exists.
- **A blur or a roll frame is a box like any other.** The prototype reads
  the box's own lines and addresses, so the bigger blur box (16 lines by up
  to 6 addresses on the VGA) is 3 lines more of scan; the mask way is 3 or 5
  rows more.
- **A prop under the ball**: on the VGA `ffv_ppatch` has already written the
  pose-to-be into the save area before the cover copies from it, on all
  three paths, so a prop under a rail under the ball comes out right. The
  wheel never commits a sprite on the ball's lines (`ffe_queue`). A VGA lamp
  is two palette entries and no pixel moves. On the ring cards the mask way
  reads only the cover and the ball's frame.
- **The level's flip shows.** At the mouth and at the ramp's two ends the
  ball goes from under to over in one step. That is the model's, and right.
- **A ball that has not moved is not composed again** (`ffv_v_ballc`'s idle
  test), so a level that changed under a still ball would not show until it
  moved. The model cannot change level without moving.

## What it would do to late frames

Not shown by measurement: the prototype's runs missed 4 retraces of 768
with the cover and 4 without in one session, 5 and 5, 6 and 6 in two
others, and the unchanged build misses 3 to 5 between sessions. By FLIPPER-SPEC 24's rule (every 1k clocks added to
every frame is about 0.1% more of them late) it is about one frame in a
thousand on the VGA and less on the other two.

The mean is not where the risk is. The frames that go late are flipper
strikes, and **the upper flipper (263, line 362) is inside the cover's
rectangle, a ball's width from the ramp's mouth and its right-hand rails**:
a strike there with the ball's box on a rail adds 8k to 13k clocks to the
dearest frame the VGA has. The two lower flippers (line 548) are clear of
it. So: **no cover in a long image.** `ffe_long` is already the engine's
word for "this image has no room", and the ball then shows over the rail for
one image - what every image shows today.

## Recommendation

| | affordable? | at what cost |
|---|---|---|
| VGA | **yes** (measured) | +1.0k clocks a frame at the floor; a 23.5KB claim; 1.8KB of table file |
| CGA | **yes** (estimated; its way is the cheapest of the three) | about +0.8k a frame; 23.5KB; about 1.8KB of file |
| Hercules | **yes, with the least margin** (estimated) | about +0.9k a frame on the card with the most late frames; 36KB of its 88KB; about 3KB of file |

**The smallest version worth building:**

1. the art track's cover layer for the ramp's rails, hoops and wires, a bit
   a pixel a card; a chunk a card in the table file;
2. the engine's one bit (`FFG_FLOOR`), withheld in a long image;
3. **the VGA first**, as the prototype stands - its tests, its coarse map,
   its puts - with the coarse test's multiply taken out and the scan
   written for the box's two widths (about 0.5k and 4k for today's 1.1k and
   6.8k, both estimated);
4. the CGA and the Hercules by the mask in `ffv_blit`, one change in
   `ff6845.inc` for both, measured on each before it is kept: the
   Hercules's figure here is the least certain and its frames the tightest.

If only one card gets it, it should be the VGA: it is where the rails are
purple and read as rails, and it is the one that is measured.

## What is measured and what is not

- **Measured** (MartyPC, VGA, floors): every figure in the prototype's table
  and the counts of the cover from the stand-in.
- **Estimated**: every CGA and Hercules figure; the Hercules's pixel count;
  the tuned VGA scan's 4k; the table file's bytes for the two ring cards.
- **Not done**: no cover layer was made by the plate generator (the
  stand-in is the plate's violet pixels near the ramp's channel, and will
  have a few pixels the real layer would not and miss a few it would);
  nothing was built on the CGA or the Hercules;
  nothing was run in 86Box or on a real VGA, where the VGA's latched copies
  are dearer than here.
