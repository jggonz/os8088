# Event Horizon - the design brief (first draft)

**Status (2026-12-23): built, and played by the owner on VGA and CGA. Story A1 of
[FLOPPY-FLIPPER-PLAN.md](../FLOPPY-FLIPPER-PLAN.md).** What follows is the brief as it
was argued; positions and rules moved in play, and what the table does now is
`floppy-flipper/sim/RULES.md` and FLIPPER-SPEC. Of the brief:

- **Built last, on 2026-12-23:** the finale of section 6.3; the bonus counted out; high
  scores with initials.
- **Left out by the owner:** Spaghettification as a video game (its targets score
  2,500 each instead), for want of memory and disk.
- **Not built, and nobody has asked for them since:** the extra ball and the
  wormhole's mystery award, the moon as one mode's jackpot target.

The plan's sections are cited as "the plan, section N". Positions are in world
pixels (320 wide, 600 tall, a view of 200 lines).

Event Horizon is the first Floppy Flipper table: an original deep-space table
built around a black hole. It is the general idea of one, not any film, book
or game.

![The first-draft layout, glass displays](../floppy-flipper/eh-layout-glass.png)

`docs/plans/floppy-flipper/ehlayout.py` holds the draft positions and draws
this diagram from them; the concept art reads the same positions. There are
two layouts in it, because the display's placement is undecided (section 3):
this one, **glass**, and
[**edge**](../floppy-flipper/eh-layout-edge.png). The diagrams are planning
pictures, not assets. They are drawn to the table's true shape: a pixel on a
320x200 screen is 1.2 times as tall as it is wide.

## 1. The idea

A survey station hangs just outside a black hole. The player is its pilot,
flying a probe (the ball) on closer and closer passes: looping the hole on
orbits, slinging around behind it on the ramp, dropping through a wormhole
from one end of the table to the other, and in the end falling in.

What the theme gives the engine to show off:

- **The accretion disk** swirls by palette cycle for the whole game at almost
  no cost on VGA (the plan, section 9.3).
- **A gravity well** around the hole bends every ball that passes it, so the
  centre of the table is never a straight line.
- **Lights-out** is a palette change, so a whole mode can be played by lamp
  light.
- **Time dilation** is a zone where the ball's steps are scaled down: slow
  motion as a rule of the table.

## 2. The layout

Top to bottom, in the glass layout. "y" is lines from the top of the table.

| y | zone | what is there |
|---|---|---|
| 0-60 | the arch | the top arch; three top lanes at y 28-50 |
| 60-130 | the star cluster | three pop bumpers; wormhole A, a scoop, on the left |
| 150-214 | the scanner | display G1, a glass panel in the floor |
| 230-370 | the hole | the black hole at (150, 300): capture, accretion disk, gravity well; a moon on an arc above it; the HORIZON drop targets down the left; two stand-up targets on the right |
| 130-410, both edges | the orbits | a lane up each side and over the arch, a spinner at each entrance |
| 372-440 | open floor | the time-dilation zone when its mode runs; two stand-ups; the ramp entrance and wormhole B on the right |
| 448-512 | the helm | display G2, a glass panel between the slingshots |
| 478-570 | the flipper zone | slingshots, inlanes and outlanes, a kickback on the left, two flippers |
| 578-600 | the apron | the drain runs under it |
| 60-596, right edge | the plunger lane | |

**The ramp** enters on the lower right, climbs the right side, crosses above
the scanner on the second layer, and comes down the left as a wire rail into
the left inlane.

## 3. The displays

**Glass is the working design.** After seeing the first art the owner
preferred the in-table displays: they feel part of the table and leave more
room on the playfield. Both placements are still prototyped, and edge is the
fallback if a glass display measures too dear. Both are in `ehlayout.py`.

Two refinements from the owner, both being mocked up: the displays may be
**less tall** than 32 dots, to give floor back to mechanics and art; and a
display may be **offset** anywhere on the floor, as long as its left edge is
on a multiple of 8 pixels (the plan, section 11).

| | glass | edge |
|---|---|---|
| where | set into the floor: G1 above the hole, G2 between the slingshots | outside the playfield: the backboard and the apron |
| size | 128x64: a dot is 2 pixels wide | 256x64: a dot is 4 pixels wide |
| in view | in every framing | TOP and BASE only; nothing while the ball is around the hole |
| the ball | rolls over it, so the display is drawn around the ball | never crosses it |
| table given up | none: it is floor the ball uses | 128 of 600 lines are not playfield |
| the dot | small, no room for a dark gap between dots | larger, with a gap, so it looks like a dot matrix |

The owner's two concerns with edge are the middle two rows: a display at the
very top or bottom is off the screen for almost all of active play, and it
spends a large part of the screen on something that is not table. A glass
panel is also more in-world: it is part of the station's floor.

Why glass needs smaller dots: a 4-pixel dot makes a 256-pixel band, and the
playfield is about 284 between its walls with a 16-pixel lane down each side.
At 2 pixels a dot the display is 128 wide and fits the centre.

What the prototype has to price for glass (the plan, probe P6): the display
changing under the ball, in the flipper zone where frames are already the
busiest. On VGA that is a restore, a dot write, a save and a redraw of the
ball on the frames where they overlap.

Either way the two displays are never on screen together: G1 and G2 are 234
lines apart, the edge pair 472.

## 4. Camera framings

Glass layout:

| framing | shows lines | holds |
|---|---|---|
| TOP | 0-200 | the arch, the top lanes, the bumpers, most of G1 |
| HOLE | 150-350 | G1 whole, the hole, the moon, the drop targets |
| LOWER | 290-490 | the hole, the open floor, most of G2 |
| BASE | 400-600 | G2 whole, the flipper zone |

The edge layout has three (TOP 0, HOLE 200, BASE 400). When the ball is held,
the camera may frame a display for the scene (the plan, section 5.2); with
glass displays it rarely needs to.

## 5. Shots

| shot | from | what it does |
|---|---|---|
| left orbit | right flipper | around the arch and down the right; spins the left spinner |
| right orbit | left flipper | the mirror; alternating the two is a combo |
| the ramp | left flipper | slingshot behind the hole; lights the hole for a mode |
| the hole | either flipper, through the well | starts the lit mode, or locks a probe |
| HORIZON targets | the upper flipper | seven drop targets; completing them lights a lock |
| wormhole A | an orbit that falls short, or the bumpers | sends the ball to wormhole B |
| wormhole B | left flipper | sends the ball to wormhole A |
| top lanes | the plunger (skill shot), the orbits | three lanes, steered with the flippers |
| stand-ups | either flipper | relight the kickback; advance the moon |
| the moon | any ball passing the hole | a bumper on a fixed arc; a jackpot target in one mode |

**The upper flipper** (the owner's addition): a third flipper mid-table on the
right, so that HORIZON, on the left, can be aimed at rather than hoped for
from the bottom of the table. It works off the right flipper key. It needs a
feed - a short guide that brings a ball down the right side onto it - and a
miss has to fall on toward the main flippers. It is never on screen with the
two main flippers, so no frame has more than two flippers changing pose.

In the second art pass it sits at pivot (263, 362), tip (236, 377), about
three quarters of a main flipper's length, in view in the LOWER framing. Its
feed is a short lane between a new wall carrying the right stand-ups and the
right orbit's guide; a miss rolls off the tip onto open floor. Making room
moved the ramp's entrance up beside the hole's frame. One thing to settle in
play: the ramp crosses over the top of that feed lane, so a ball in it is
under the ramp until the last 25 lines or so.

## 6. Rules

### 6.1 The spine of a game

- **Skill shot:** plunge to the lit top lane.
- **Top lanes** complete: the bonus multiplier steps up.
- **The ramp** lights the hole. **The hole**, when lit, starts the next mode.
- **HORIZON** complete lights a lock. A locked probe stays in the hole's lock
  chain, drawn as a still ball, and a new ball is served from the plunger.
- **Three locks** start the final mode.

### 6.2 Modes

| mode | what changes | why it is cheap |
|---|---|---|
| Time Dilation | a slow zone across the open floor; shots made through it score double | a per-step scale inside a rectangle |
| Gravity Shift | gravity pulls toward the hole instead of down the table, for a set time | a different force table |
| Lights Out | the table goes dark; only lit lamps and the disk show; lit shots score big | a palette mood |
| Hawking Radiation | the bumpers run hot: each hit scores more than the last until the timer ends | lamps and a counter |
| Spaghettification | the video mode: steer the probe past debris on the display while the ball is held | no ball to draw |

### 6.3 Singularity, the final mode

**Decided by the owner:** the table's goal is to lock three probes and then
release them. There is no multiball (the plan, section 1), so when the third
probe locks the hole opens, the table goes to lights-out, and the three are
released **one at a time**: each is played until it drains or falls into the
open hole, with every jackpot lit and no ball lost from the game's count.
Falling into the hole on purpose is the big award.

### 6.4 The rest

Ball save at the start of each ball; one kickback in the left outlane, relit
by the lower stand-ups; an extra ball from the wormhole's mystery award; nudge
with a two-warning tilt; bonus counted on the display at the end of each ball.

## 7. Props and the palette budget

Every prop is from the plan's catalogue (section 10.2). Counts for the VGA
palette map (the plan, section 9.2), which has 160 colours to allocate:

| group | count | colours each | total |
|---|---|---|---|
| top lane lamps | 3 | 2 | 6 |
| bumper flashes | 3 | 2 | 6 |
| HORIZON drop targets (palette pose) | 7 | 2 | 14 |
| stand-up lamps | 4 | 2 | 8 |
| orbit, ramp and spinner arrows | 5 | 2 | 10 |
| lock lamps at the hole | 3 | 2 | 6 |
| wormhole lamps | 2 | 2 | 4 |
| mode lamps | 5 | 2 | 10 |
| bonus multiplier ladder | 5 | 2 | 10 |
| inlane, outlane, kickback, shoot-again, jackpot | 7 | 2 | 14 |
| **lamps** | **44** | | **88** |
| accretion disk cycle | 1 | 16 | 16 |
| wormhole pulse (both ends share it) | 1 | 8 | 8 |
| starfield twinkle | 1 | 8 | 8 |
| orbit lane chase | 1 | 8 | 8 |
| bumper gradient (all three share it) | 1 | 8 | 8 |
| ramp energy flow | 1 | 8 | 8 |
| **cycles** | **6** | | **56** |
| **total** | | | **144 of 160** |

That leaves 16 spare. Every figure is a first count, and two colours a lamp
(a core and a halo) is an assumption the concept art will confirm or change.

Pixel props, on every card: the two flippers, the plunger, the moon (a few
positions on its arc), the slingshots, the spinners, the kickback, the locked
probes.

On CGA, Hercules and EGA the 44 lamps are two-pose lanes, and the six cycles
are the ambient class: the disk in two to four poses, the rest still.

## 8. The display's scenes

- **Scripted** (text, numbers, small cels): attract titles, ball start, skill
  shot, the running score, each mode's banner and timer, lock one / two /
  three, combo, extra ball, tilt warning, bonus count, game over, high-score
  entry.
- **Clips**, three: the capture (a probe stretched into the hole), the
  jackpot, the start of Singularity.
- **Video mode:** Spaghettification.

## 9. Decided, and still open

Decided by the owner on 2026-12-22:

- **The word is HORIZON,** on seven drop targets.
- **Locks pay off as section 6.3 says.**
- **The displays are glass panels in the floor, 64x24 dots** (128 by 48
  pixels), at x 88-216. Edge bands remain the fallback if a glass display
  measures too dear.
- **The ball is the probe,** with varied blur frames.
- **A third flipper** on the right serves HORIZON.
- **The art is to be decently complex.** The table is scrolled, so what the
  pixels are does not change the cost of a frame.

Still open: nothing that blocks the concept art.

## 10. First art

**Computed, not painted.** This session had no image-generation tool, so the
first art is drawn by a script, `docs/plans/floppy-flipper/ehart.py`, from the
positions in `ehlayout.py`. It runs in about nine seconds and writes the same
bytes every time. It is concept art: a look to argue over, at the real
resolution and under the real palette rules.

The four camera framings on VGA, each a 320x200 screen shown at its true
shape:

![The four framings, VGA](../floppy-flipper/art/eh-views.png)

The palette cycles running in the HOLE framing (the accretion disk, the chase
lights, the star twinkle). Nothing in this animation redraws a pixel:

![Palette cycles](../floppy-flipper/art/eh-cycle.gif)

The same framings reduced for CGA and for Hercules:

![The four framings, CGA](../floppy-flipper/art/eh-cga-views.png)

![The four framings, Hercules](../floppy-flipper/art/eh-herc-views.png)

Other files in `floppy-flipper/art/`: the whole table (`eh-vga.png`, and
`eh-vga-true.png` at its true shape), the plate with no sprites
(`eh-vga-plate.png`), the edge layout (`eh-vga-edge.png`), and the palette
allocation the script actually used (`PALETTE.md`).

What it shows, as counted by the script:

- **60 of the 64 table colours used**, in 13 material ramps.
- **All 44 lamps placed** (88 colours) and **six cycles** (56 colours):
  144 of the 160, as section 7 counted.
- **Packed size of the plate** (zlib, level 9, as a rough guide to disk):
  39,770 bytes for VGA, 15,331 for CGA, 22,188 for Hercules. With flat
  bands in place of dither the VGA plate is 33,513.

What is weak in it, by the artist's own account:

- The deck plating away from the hole is plain, and the top corners and the
  area under the flippers have little designed art.
- The wormholes are small and muddy.
- Lamps are plain discs and arrows.
- On CGA the drop targets' letters are illegible, and CGA and Hercules lamps
  are dithered from the colour art rather than drawn as poses.
- A glass display's 2-pixel dots have no gap, so it reads as blocks, not dots.
- Nothing yet shows the ball against the bright disk.

Drawing it moved some positions, all now in `ehlayout.py`: the orbit lanes
are 20 wide (they were exactly the ball's width), the slingshots moved in and
up to make room for an inlane and an outlane, the ramp's return became a wire
rail over the left guide, and the glass displays are centred on the playfield
at x 84-212.

**The second pass** (after the owner's verdict on the first):

The display's height options, each with a ball for scale. From the left: the
64x32 the first art used; 64x24; 64x16; 64x32 with dots one line tall; and
64x32 with a dark line under each row of dots.

![Display height options](../floppy-flipper/art/eh-display-options.png)

The whole table with 64x24 displays, which the artist preferred: score,
status line and bar still read as three rows, and each display gives 16 lines
back to the floor.

![The four framings with 64x24 displays](../floppy-flipper/art/eh-views-64x24.png)

Also in that pass: the glass displays moved to x 88-216, the only 8-pixel
boundary that clears both slingshots; the upper flipper went in; the
wormholes became larger vortices; the deck gained pipes, grilles and caution
strips; lamps gained bezels; and on CGA and Hercules the HORIZON targets are
solid cards with solid letters, lamps are flat poses, and text meant to be
read is solid ink or dropped. The plate now packs to 42,343 bytes for VGA,
17,432 for CGA and 24,614 for Hercules.

**The ball** has its own study:
[floppy-flipper/ball/BALL-STUDY.md](../floppy-flipper/ball/BALL-STUDY.md).
Event Horizon's candidate is the survey probe, a steel sphere with a lit band
and a red lens:

![The probe, ten frames at each speed](../floppy-flipper/ball/strip-probe.png)

The probe on the table, crossing the accretion disk:

![The probe over the table art](../floppy-flipper/ball/over-table-1.png)

## 11. A sketch of the rules script

Not a grammar - the contract pins that (story A9). It shows the shape: a
table's rules are events and actions over named switches, lamps and states,
with no physics and no drawing.

```
table  EVENT_HORIZON

lamps  TOP1 TOP2 TOP3  LOCK1 LOCK2 LOCK3  HOLE_LIT  KICKBACK
state  locks 0   mult 1   mode NONE

on TOP1        toggle TOP1 ; score 500 ; check TOPS
on lanechange  rotate TOP1 TOP2 TOP3
rule TOPS      when all TOP1 TOP2 TOP3
               clear TOP1 TOP2 TOP3 ; add mult 1 ; scene MULT_UP

on RAMP        score 2500 ; light HOLE_LIT ; scene HOLE_OPEN

on HORIZON_done
               reset HORIZON ; light LOCK(locks+1)

on HOLE        when lit LOCK(locks+1)
                   hold ball ; add locks 1 ; scene LOCK(locks)
                   when locks = 3  start SINGULARITY
                   else            serve ball
               when lit HOLE_LIT
                   hold ball ; clear HOLE_LIT ; start next mode
               else
                   score 1000 ; eject

mode TIME_DILATION  for 20 s
               field SLOW_ZONE on ; scene DILATION
               on any shot in SLOW_ZONE   score x2
               end   field SLOW_ZONE off
```
