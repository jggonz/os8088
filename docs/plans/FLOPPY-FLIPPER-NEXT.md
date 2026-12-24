# Floppy Flipper - what is still open

**Status: a register, written at the first release (2026-12-24).** The game is
[FLIPPER-SPEC](../FLIPPER-SPEC.md); the plans it was built to are in
[completed/](completed/FLOPPY-FLIPPER-PLAN.md) and the diary is
[HOW-FLIPPER-WAS-BUILT.md](../HOW-FLIPPER-WAS-BUILT.md). Each line below was held to the code
or to the section it names. Nothing here is promised. "Section N" is FLIPPER-SPEC's.

## 1. Never run

- **kern_mega since 2026-12-23.** Event Horizon and 640K played there on a VGA under Bochs
  that day. The game's own packer (117), through which every chunk and part goes, and the
  claims that slide while a launch claims (85.6) came later. First thing to do: the rows
  `mega-flipper-*`, then ESCAPEMENT, which has no row there and has never run on it. The CGA's
  and the Hercules's modules cannot be run under Bochs. Section 9.
- **Real hardware**: a 5150 with a CGA or a Hercules, a real 6845 (that the start address
  and R5 written in mid-frame land together: 67.6), a real EGA, a real AdLib and a real PC
  speaker. A 4.77 MHz machine with a real VGA, whose wait states MartyPC does not charge.
  A drive with its door open or a change line under "Reload tables" (85.5).

## 2. Work

- **An EGA arm of its own** (the old plan's W9). An EGA plays the CGA's picture in cyan, red
  and white, with no fine scroll and none of 640K's looks (97.6).
- **The next table.** Six surf designs are painted and none is chosen:
  [FLOPPY-FLIPPER-SURF.md](FLOPPY-FLIPPER-SURF.md).
- **Tables in reserve.** NO CARRIER came second to 640K, has a playable layout and a ball
  the owner picked ([RETRO](completed/FLOPPY-FLIPPER-RETRO.md) 9.3); VBLANK and SIDE B there too.
  OVERWOUND, MINERVA, ANTICLOCKWISE, COMPLICATIONS and OPUS 8088 are in
  [CLOCKWORK](completed/FLOPPY-FLIPPER-CLOCKWORK.md); deep sea and carnival are pitches in
  [the plan](completed/FLOPPY-FLIPPER-PLAN.md), 16.2.
- **Room for one.** A table of its own needs no room on the disks there are (85.5). On them:
  the 720KB disk with all three has some 50 of its 713 clusters left, which is no fourth table;
  ESCAPEMENT's 360KB disk some 40 of 354, the other two about 100. A table's code and head
  have 34,816 bytes, of which 640K leaves about 1,000 on the VGA (85.4, 98.4). ESCAPEMENT's sound is
  24 bytes under what a chunk may be (115.2), its covers 13 to 45 under their rooms (60.9).

## 3. Known faults

None stops a game.

- **A Shift let go under the help pages, its release lost,** holds its flipper up until it is
  tapped (66.1). Why a release was lost on MartyPC's VGA was not found.
- **640K on a 4.77 MHz Hercules**: a flip with the ball lying on the middle flipper still runs
  slow (20 of 144 frames late, the clock 0.78 at the worst: 99.3). Turbo's flips owe steps for
  up to nine images (103).
- **`flipper-played-herc` can go red at every refresh**, 4 runs in 32 (105.6): a flipper or a
  lamp at the view's top written behind the beam in a late image. A 4.77 MHz machine does not
  play at that rate by itself.
- **On a CGA the ball's line left the view** on 20 of 6,144 images of one replay, 28 lines at the
  worst (63): the camera rule's own gap.
- **A box cut by the view's edge can show two poses for one refresh** on the CGA (64.6, 114.6).
- **A ball rolling back down Event Horizon's ramp** is given to the floor up to 12 units before
  it has crossed the sill (the model's; `floppy-flipper/sim/CHANGES.md`, the cover's entry).
- Now and then a call of the displays' late pass takes twice what it was given (92.9), and one
  pixel of one image was wrong once on 640K's Hercules (99.3). Neither is explained.
- **The window** lists eight tables, five at a time, with no scroll bar; scores are each
  disk's own (57.8).

## 4. Debts

- **ESCAPEMENT has no staged scripts and is not on the coverage list** (97): `ffgaps.py` and
  `ffstage.py` know Event Horizon and 640K. Its traces met 48, 44 and 46 of its 52 events (113.1).
- Two pins in `tests/pins.txt` marked N: the engine at the desktop, and the window's part. They
  move while a launch claims (85.6) and at no other time.
- The checks step by whole frames where a wait on the guest's state is wanted
  (`tests/hostwait.txt`).
- The test engine has some 1,500 bytes left of the 65,024 a part may be (95.6).

## 5. Offered, and not built

- Half-steps for the Hercules's chase on a 4.77 MHz machine (101.5): the time is there since
  the ring's rows are written ahead, at the price of a few late frames on 640K. **The owner's
  to say.**
- Three changes to the models that would make a strike cheaper (12.5, 91.5).
- Smaller files (102.6, 117.7).
- 640K's POST clip as attract begins (64.7).

## 6. Parked by the owner

After the first release or never: Spaghettification as a game on the display; recorded demos;
up to four players; a choice of camera; difficulty levels. Older ideas nobody has asked for
since: an inspect mode, ball skins, a score attack over the serial link, the joystick; Event
Horizon's extra ball, its mystery award and the moon as a jackpot.

## 7. Told to the owner, and not answered

Each is in the game as it says. None needs an answer to ship.

- The cover hides the ball under most of each flared guide at the ramp's mouth, which the
  brief had left out (60).
- With the ball at the top of a VGA's view the palette is written after it, with the beam in
  the picture. On a card whose palette sparkles when it is written then, the top lines would (54).
- The mode's, the ball save's and the skill shot's clocks stand while the hole or a wormhole
  holds the ball (42).
- The Hercules's field is 312 of the card's 348 lines, so that circles stay round (2).
