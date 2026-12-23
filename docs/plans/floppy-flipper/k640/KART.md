# 640K: the picture

`python3 kart.py` paints it in about four seconds, the same bytes each time. It
imports every position from `klayout.py`: if a wall moves, run `ktable.py`,
then this, and read the two overlay lines it prints.

![the nine scenes](out/k640-scenes.png)

Left to right: mono, cga, ega, vga, post, turbo, saver, parity, boot.

| file in `out/` | what |
|---|---|
| `k640-plate.png` | 320 x 600, indexed; displays blank, no flippers, bug, captive ball or drive door |
| `k640.json` | rckit's format: the plate, runs, nine scenes, the events hit, parity, upgrade, halt |
| `k640-build.json` | the build-up: each run's card and level, its colours before and after in each video state; each lamp's on and off in each; what HALT freezes; the 64 art colours of each state |
| `k640-props-ground.json` | the boxes left for sprites, and what is in each |
| `k640-scenes.png` | the nine scenes, with sample text on the displays |

**Budget:** the plate is 36,450 bytes at zlib level 9 (limit about 45,000); 64 art
colours, all 160 run colours. 64 to 79 (the ball) and 80 to 95 (the displays)
are free: only the two blank displays use 80.

## The palette

0 to 63 art, in ramps from dark to light: black, mask (the board), chip, wall
(steel), beige, gold, plum, red, cyan, amber, blue, silk, navy, violet.

### Runs that move by themselves (62 colours)

| run | colours | ms a step | woken by | until then | what |
|---|---|---|---|---|---|
| packet | 96-101 | 70 | always | | the main bus: slots, channel, processor |
| core | 134-139 | 95 | always | | the die's streets |
| fan | 143-148 | 60 | always | | the blades |
| ribbon | 149-154 | 75 | always | | the bus the ball rides |
| rippleA | 102-107 | 110 | VIDEO 1 | plain traces | the upper board |
| rippleB | 108-113 | 130 (210 in four colours) | VIDEO 1, sparse; in full from VIDEO 2 | plain traces | the lower board |
| city | 140-142 | 140 | VIDEO 3 | dull windows | the die's windows |
| sound | 114-117 | 125 | SOUND 1 | plain traces | wires round the speaker, red |
| charge | 155-157 | 95 | SOUND 2 | dull copper | the capacitors, their light on the floor, the slingshot's bolt |
| chase | 131-133 | 150 | SOUND 3 | almost the floor | lights down the slide, roof and inlane |
| mem | 122-125 | 90 | MEMORY 1 | plain lines | between the banks |
| disk | 118-121 | 95 | DISK 1 | plain traces | wires round the drive, amber; the light on its disk |
| wind | 126-130 | 65 | TURBO 1 | faint streaks | the fan's air |

The levels with no run of their own change something that is there: MEMORY 2, a
refresh passes along the chips; MEMORY 3, the 640K sign; DISK 2, the cable up
the left side idles; DISK 3, the drive's arrow stays lit; TURBO 2, the main bus
and the die quicken; TURBO 3, the fan does.

A held run is **one plain colour**, not a stopped frame: a packet standing still
looks like a fault. The fan is not held, because the wind blows from the start
and a still fan that pushes the ball would be a lie.

### Lamps, written by the game (98 colours)

| run | colours | | run | colours | |
|---|---|---|---|---|---|
| chips | 158-181 | bank by bank, left to right | heat | 235-241 | from the bottom |
| mem640 | 182 | the 640K sign | drive | 242 | its arrow, the one down into its mouth, and the light on the case's own drive |
| launch | 183-190 | keyboard to bus | prog | 243-247 | DEBUG .. SAVER |
| load | 191-194 | drive to bus | boot | 248 | BOOT DISK |
| want | 195-199 | the lit slot's arrow | switch | 249 | the big red switch |
| cards | 200-214 | slot x 3 + level - 1 | turbo | 250 | the button |
| bay | 215-219 | the light in each slot | anykey | 251 | the keyboard's bar |
| parts | 220-228 | the tape under the slots | save | 252 | the line round that bar |
| op | 229-233 | NOP .. HLT, and marks on the shaft | speaker | 253-255 | the cone, from the middle |
| extra | 234 | the star in the processor's gable | | | |

**Core and halo.** The slots' halo is `bay`: the whole slot takes its card's
colour, a third for each level, and swells with the arrow. The drive's arrow has
a chequer of its own colour round it. The rest are one colour with a bezel, a
black rim or a glint; there are no colours left to give them more.

### What it costs

Colours written a frame at 35 Hz, against about 98 the window takes, counting
the lamps the scene blinks:

| mono | cga | ega | vga | post | turbo | saver | parity | boot |
|---|---|---|---|---|---|---|---|---|
| 14 | 17 | 24 | 35 | 24 | 52 | 3 | 2 | 49 |

These are averages. If every run stepped on one frame it would be 160, so the
steps want spreading.

## The overlay

Checked against `klayout.py`'s shapes and against `map0` in `k640.table.bin`:

- of 35,820 solid pixels **none is undrawn**; 105 are drawn past the edge, by at
  most 0.02 of a pixel;
- a ball stopped by the drawn walls stops where the map says, in all but 82 of
  the map's 17,366 solid cells, and there by at most **0.50 of a pixel**.

The door is a sprite and the chips are lamps, so neither is in that count; both
are drawn from `klayout.py`'s numbers. The regions blob was not compared cell by
cell: the slots, speaker, drive and switch are placed by `klayout.py`.

Case walls are 2 pixels thicker than their line, so its face is at x 10 and 310.
The bottom right front is solid in the model, and is drawn behind its rail. The
last chip's corner is under the memory board's foot, as in the model.

## The drive's tray and the processor's leg

- **Solid, and drawn as solid:** the tray's shelf (beige, a disk's edge standing in its groove, a shadow
  on the board), the post at the door's head, and the package's lower left corner (gold right
  through, a score where it leaves the body, soldered to a pad).
- **Flat, and only drawn:** the moulding under the shelf with its three ribs, the black mouth
  beside it, the arrow in the mouth, the leg's pad. A ball goes over them all.
- The gap between the shelf's low end and the post is 12 across, so the moulding that closes it is true.

## For the props

- The speaker is at (108, 350), radius 15; its three rings are at 4 to 5.9, 7 to 8.9 and 10 to 11.9.
- The switch, slingshot, bumper caps, keys and bar are painted **at rest**; a pose
  goes over them. Bug, flippers, captive ball and door are not painted at all.
- Within 9 pixels of a flipper's sweep nothing moves, but the start-up line under
  the middle one. That line also crosses the bug's places 7, 8 and 12.
- A bumper's ring is `charge` + 1 and its score `charge` + 0. A pose may use them.
- The shaft is flat to line 311, then open floor. Its lower edge is a thin gold
  lip: the model is solid there whether the captive ball is up or not.

## What is weak

- **CGA's lower board is thin** until VIDEO 2: one cyan piece in six moving along the traces (the owner asked for a bit more there; it was black).
  It plays clearly, but it is the barest of the four, and unlit program lamps and
  BOOT DISK do not show there at all, only the programs' names.
- **EGA is loud at the lower left**, where the drive's brown and yellow traces run
  beside the lane.
- **The program lamps are small** (5 pixels), as are the extra ball's star and the
  heat bar's cells; the display has to say it too.
- The case is 10 pixels at the sides, so "a PC with its lid off" still reads mostly
  from the top and the bottom right.
- The `bay` light is hardly seen in mono and CGA. The level lamps say it there.
- Seen only as stills and strips, never on a real screen or in the game.
