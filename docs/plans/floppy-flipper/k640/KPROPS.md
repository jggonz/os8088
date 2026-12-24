# 640K: what moves, and the two small cards

`python3 kprops.py` writes everything here in about 17 seconds, the same bytes each
time; `python3 kprops.py --gifs DIR [bug drive ...]` plays each prop over the real
plates. `kcards.py` has the pens and the CGA and Hercules plates, `kprops.py` the
props, their records and the checks. Positions come from `klayout.py`, by way of
`kart.py`: if either changes, run this again.

| file in `out/` | what |
|---|---|
| `k640-props.json` | a record a prop: driver, box, pictures, times by VIDEO level, bytes, what may be dropped |
| `props/<id>-<card>.png` | its pictures side by side; the record's `strip` says where each is. In a loose thing's, the last colour is a hole |
| `props/CONTACT-<card>.png` | all of them, to look at |
| `k640-cga-plate.png`, `k640-herc-plate.png` | 320 x 600 in four colours, 640 x 936 in one bit: every prop at rest, every lamp out, no flipper, bug or door |
| `k640-cga.png`, `k640-herc.png` | the table in play, the CGA in its seven sets |

![the CGA's seven sets](out/k640-cga.png)

Left to right: VIDEO 0, 1, 2, 3, then BOOT, SCREEN SAVER, tilt.

## The CGA's colours are two registers

The picture is colours 0 to 3 and never changes. What they are is the mode
control (3D8h) and the colour select (3D9h):

| when | 3D8h | 3D9h | what a real CGA shows |
|---|---|---|---|
| VIDEO 0 | 1Eh | 0Fh | **640 x 200, black and white** |
| VIDEO 1 | 2Ah | 30h | black, light cyan, light magenta, white |
| VIDEO 2 | 2Ah | 10h | black, light green, light red, yellow |
| VIDEO 3 | 2Eh | 30h | black, light cyan, light red, white |
| BOOT | 2Eh | 31h | the same on blue |
| SCREEN SAVER | as it is | less 10h | the set's dark half |
| tilt | 1Eh | 07h | black and grey |

- **Black and white is real and not a trick of a composite monitor.** 320 x 200
  has no black and white on an RGB one. 640 x 200 has, and reads the same bytes in
  the same places with the same 6845 numbers: colour 1 becomes the right dot of a
  pair, 2 the left, 3 both. So 1 and 2 are one grey there, and **nothing in the
  plate or the props is told by 1 against 2 alone.** For a green tube, 3D9h = 0Ah.
- 3D9h's low four bits are the ground in 320 x 200 and the ink in 640 x 200. In
  320 x 200 the border takes the ground's colour, so BOOT turns the whole tube blue.
- Checked in MartyPC's CGA (`cga/mod.rs`: its six palettes, the ink, the border) and
  against this tree's own programs that write these ports; IBM's manual itself could
  not be fetched from here. **Not run on any card or emulator yet.**
- An EGA has neither port. There a set is four palette registers through the BIOS,
  and VIDEO 0 must be black, dark grey, dark grey, white.

**The clips' words** (`clips/kclips.py`, `VIDEO_ON["cga"]`; not changed here): level 1 is
CYAN AND MAGENTA (16 letters, 63 dots, it fits), level 2 GREEN AND RED is right, and
level 3 is CYAN RED WHITE: EVERY PALETTE is not true, one set shows at a time.

## The plates

Nothing is dithered from the colour picture. A material has one answer a card, a wall
is white in a black line, words are solid, and whatever has a pose is drawn by the
strokes that draw its poses.

- **Wires** are dots, one in four to six, with a short solid piece every forty or so:
  few enough that the ball, the bug and the flippers stand out, enough that the
  lower board reads as wired (the owner's note on four colours). The main bus is
  dashes; the start-up line is its two edges, broken.
- **The displays** are left black for the engine's dots, in one line of case.
- **Lamps that are pairs** are the ones a player needs: slot levels, the wanted
  slot, parts, opcodes, programs, drive, boot disk, heat, extra ball, 640K, ball
  save. The rest of the VGA's (cable, start-up line, slot light, cone) stand still.

## The props

**Three kinds.** A `box` is one place, each picture the plate with the prop in it: one
copy takes the last away and puts the next down. A `stamp` is a box that is the same
picture at several places, kept once; its x is a multiple of 4, a whole byte on both small
cards, where a box's is of 8. A `loose` thing has holes, is kept once and is
drawn anywhere, as the ball is.

The table is in the order to keep them: the last line goes first. Bytes are of each
card's own pixels; for a loose thing on the small cards, picture and mask. "VRAM so far"
counts addresses (four pixels), the running total of what a VGA would keep.

<!-- table: kprops.py writes it -->
| prop | what moves it | pictures | box | VGA | CGA | Hercules | VRAM so far | first to go |
|---|---|---|---|---|---|---|---|---|
| `flip_left` | fp[0] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 96, 530: 64 x 48 | 7532 | 1689 | 2660 | 1883 | p2, p4: with p0 p1 p3 p5 a stroke still reads |
| `flip_right` | fp[1] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 160, 530: 64 x 48 | 7532 | 1718 | 2723 | 3766 | p2, p4: with p0 p1 p3 p5 a stroke still reads |
| `flip_upper` | fp[2] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 72, 184: 72 x 72 | 10360 | 2456 | 3799 | 6356 | p2, p4: with p0 p1 p3 p5 a stroke still reads |
| `flip_middle` | fp[3] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 248, 359: 64 x 53 | 7780 | 1805 | 2799 | 8301 | p2, p4: with p0 p1 p3 p5 a stroke still reads |
| `chip` | drops, bit i | in gone | 12, 274: 16 x 8, at 21 places | palette | 108 | 162 |  |  |
| `chip7` | drops, bit 7 | in gone | 136, 274: 24 x 8 | palette | 60 | 90 |  |  |
| `chip15` | drops, bit 15 | in gone | 136, 290: 24 x 8 | palette | 60 | 90 |  |  |
| `chip23` | drops, bit 23 | in gone | 136, 306: 24 x 8 | palette | 60 | 90 |  |  |
| `bug` | bug_i, bug_on, bug_t; EV BUG | e0 e1 ne0 ne1 se0 se1 s0 s1 squash puff fixed hole | loose, up to 32 x 21 | 5488 | 2744 | 4480 | RAM | ne0 ne1 (one place uses them: se does); hole; puff |
| `door` | gate; it opens on the first CARD(3) | open shut up1 up2 up3 | 32, 366: 16 x 68 | 1088 | 272 | 424 | 8573 | up1 up3 |
| `switch` | kickback; EV SWITCH throws it, EV SWITCHLIT or a new ball puts it back | on mid slam off | 8, 519: 32 x 18 | 1728 | 432 | 672 | 9005 | mid |
| `sling` | EV SLING | rest kick back | 56, 477: 40 x 42 | 3744 | 912 | 1647 | 9941 | back |
| `cap0` | EV CAP(0) | rest up down | 208, 131: 32 x 20 | 1200 | 285 | 435 | 10241 | down |
| `cap1` | EV CAP(1) | rest up down | 240, 173: 32 x 20 | 1200 | 285 | 435 | 10541 | down |
| `cap2` | EV CAP(2) | rest up down | 192, 185: 24 x 20 | 1440 | 342 | 522 | 10901 | down |
| `level` | cards[i] > level | off on | 12, 84: 24 x 10, at 15 places | palette | 64 | 72 |  |  |
| `want` | lit = i, blinking; all five in RECALC | off on | 12, 98: 24 x 28, at 5 places | palette | 264 | 336 |  |  |
| `parts` | parts > i | off on | 16, 137: 16 x 9, at 9 places | palette | 56 | 88 |  |  |
| `op0` | pch over its fifth, or the last PC(k) >= 0 for 2 s; HALT blinks 4 | off on | 256, 295: 16 x 11 | palette | 72 | 112 |  |  |
| `op1` | pch over its fifth, or the last PC(k) >= 1 for 2 s; HALT blinks 4 | off on | 256, 284: 16 x 10 | palette | 72 | 112 |  |  |
| `op2` | pch over its fifth, or the last PC(k) >= 2 for 2 s; HALT blinks 4 | off on | 256, 273: 16 x 10 | palette | 72 | 112 |  |  |
| `op3` | pch over its fifth, or the last PC(k) >= 3 for 2 s; HALT blinks 4 | off on | 256, 261: 16 x 10 | palette | 72 | 104 |  |  |
| `op4` | pch over its fifth, or the last PC(k) >= 4 for 2 s; HALT blinks 4 | off on | 256, 250: 16 x 10 | palette | 72 | 112 |  |  |
| `disk` | state DRIVE, timer | none in1 in2 seat | 8, 391: 40 x 25 | 2688 | 616 | 980 | 11573 | in1 |
| `head` | state DRIVE, timer | t0 t1 t2 t3 | 8, 416: 32 x 15 | 1440 | 280 | 420 | 11933 | t2 |
| `speaker` | EV SPEAKER (never before a SOUND card) | rest out inn | 88, 346: 32 x 20 | 1152 | 288 | 450 | 12221 | inn |
| `anykey` | state WAIT; EV LAUNCH | up lit down | 104, 578: 112 x 21 | 2080 | 1040 | 1612 | 12741 |  |
| `turbo` | turbo | out in | 224, 549: 56 x 16 | 1440 | 360 | 552 | 13101 |  |
| `card` | EV CARD(i), over slot i | video sound memory disk turbo | loose, up to 24 x 16 | 1920 | 960 | 1560 | RAM |  |
| `chip_out` | EV CHIP(i); and back when `drops` fills | up tilt bits | loose, up to 24 x 15 | 912 | 912 | 1488 | RAM | bits |
| `prog` | progs, bit i; blinking while mode = i + 1 | off on | 44, 383: 8 x 7, at 5 places | palette | 20 | 16 |  |  |
| `drive` | dlit, or cards[3] = 3 (its top is open, so not gate); blinking while the head steps | off on | 40, 365: 24 x 16 | palette | 96 | 96 |  |  |
| `boot` | progs = 31 and cards[0] = 3 | off on | 40, 429: 48 x 9 | palette | 154 | 242 |  |  |
| `part` | EV PART(n), over the tape's place n - 1 | part spark | loose, up to 16 x 12 | 384 | 192 | 320 | RAM | spark |
| `drive_in` | as `drive` | off on | 8, 351: 24 x 13 | palette | 64 | 48 |  |  |
| `fan` | always; it blows from the start | f0 f1 f2 | 272, 110: 40 x 60 | palette | 882 | 1365 |  | all: it stands still |
| `extra` | xlit | off on | 224, 235: 24 x 9 | palette | 48 | 20 |  |  |
| `heat` | heat x 7 / HEAT_MAX > i; the top one blinks | off on | 284, 317: 12 x 9, at 7 places | palette | 32 | 48 |  | on a Hercules short of room: the display has the bar too |
| `save` | save_t | off on | 112, 576: 96 x 1 | palette | 48 | 48 |  |  |
| `key_h` | state WAIT, 6 s of nobody | up down | 80, 589: 16 x 10 | 108 | 27 | 42 | 13128 |  |
| `key_a` | state WAIT, 6 s of nobody | up down | 16, 589: 16 x 10 | 108 | 27 | 42 | 13155 |  |
| `sign` | cards[2] = 3, or found = 24 | off on | 16, 236: 56 x 16 | palette | 336 | 480 |  | first of all |
| **all** | | | | **61324** | **20354** | **31905** | **13155** | |
<!-- end of the table -->

**Where they fit.** VGA: 147 lines of store and the 64 addresses beside the compose
buffer are 16,368 addresses; this is under it only because a flipper is kept as one
clean copy of its box and, for each pose, its own bytes in at most three bands
(`bands` in the record). Six whole boxes a flipper, Event Horizon's way, is 16,400
addresses for the flippers alone. CGA: a third of a claim. Hercules: the store
behind the ball's blur frames holds about 34,500 bytes if this ball's are Event
Horizon's size, so it fits with about
1,500 to spare once the bug's mirrored copies are made, again only with the flippers in bands.

**Same picture, kept once:**

- the right flipper is the left one mirrored, pixel for pixel on every card (asserted)
  - as a sprite: as a box its ground differs, so it helps the file, not VRAM;
- the bug going west and south-west is east and south-east mirrored; the loose chip
  flies the other way mirrored;
- the door's three raised poses are the shut one moved up, and the key and the bar
  pressed are themselves two lines down (`shift`).

### How each moves

- **Times** are in the record's `play`, by VIDEO level: a level not named uses the one
  below. Mono has the fewest pictures (a cap jumps and is back; the switch is simply over), VIDEO 1
  the way there, VIDEO 2 the settle after. VIDEO 3 adds none.
- **The bug** stands where the model has it and scuttles in the last quarter of its half
  second: for its last 0.06 s it is seen two thirds of the way on, up to 20 pixels from where it is hit. It turns by
  where it goes next. Caught: flat, a puff, FIXED, and nothing for the rest of the
  three seconds. After its thirteenth place it goes down a hole and comes up at the first.
- **The drive.** It has two arrows, `drive` and `drive_in`, on one lamp: lit by `dlit`, or DISK at 3, whether the door is
  open or not, because its top always is. The door goes up once, for good. A disk slides over the ball (do not
  draw the ball while it is there), the head knocks from track to track, and the disk
  comes out in the last 0.18 s of the hold.
- **A card** falls down its slot, 2 lines past its lamp, back, and is the lamp. **A part**
  drops on to the tape. **A chip** cracks and rides up, tilts, is bits; on the refill
  each comes back 0.02 s after the last, in a wave.
- **Nobody is there:** six seconds without a key and H, A, H, A go down by themselves.
- **HALT:** every picture stays as it is; the clocks behind them are the model's and stand still.

### What the engine must have

1. **Loose drawing** for one bug and at most a card, a part and two chips at once, under
   the ball: the ball's own blit. The VGA has no RAM picture, so it saves what is under
   each (32 x 21 at most); the others put it back from the picture.
2. On the small cards a loose thing stands on a whole byte: the bug's middle to a multiple
   of 4 across; the chips' pitch is 18, so `chip_out` has a second copy half a byte on (`up+2`).
   The bug's four mirrored pictures are made at load: a third more than its line says.
3. Order: boxes, loose things, ball. The bug never shares a pixel with a flipper
   (asserted). No two boxes meet: a disk is read with the door shut too, so its picture ends where
   the door's begins.
4. The bank's last column stands against the memory board's edge, so chips 7, 15 and 23 are pairs
   of their own; the other 21 share one, kept twice (an odd column begins half a byte on).
5. The VGA's `switch` and `speaker` pictures carry those lamps' colours: the switch's lamp
   stays lit until the pose is `off`.
6. The CGA's two registers above, written together in the retrace.

## Checked

Outside its box a pose changes nothing and its rest picture is the card's plate, exactly;
nothing a stroke draws is cut off by its box; a stamp is the plate's picture at every one
of its places; any two pictures of a prop differ by 8 pixels or more; and the box, mirror and
bug rules above. All are asserted in every run. Everything was looked at enlarged, as strips.

## What is weak

- Not seen moving on any screen: the films were judged frame by frame.
- **VIDEO 3 gives a Hercules nothing** of its own: its lamps and frames are all awake at
  2. The 640K sign and the star could be held back for it.
- On the CGA VIDEO 1 and 3 differ only in magenta for red; 0 to 1 and 1 to 2 are the steps one sees.
- The disk is dark on a dark bay on the VGA, and half of it hides under the case.
- In black and white the bug's legs are single dots.
- `extra`, `heat` and `save` are small on every card; the display has to say them too.
