# Event Horizon - the design brief (first draft)

**Status: a draft for argument. No art, no code, and no position below has
been played.** It is story A1 of
[FLOPPY-FLIPPER-PLAN.md](FLOPPY-FLIPPER-PLAN.md); the plan's sections are
cited as "the plan, section N". Positions are in world pixels (320 wide, 600
tall, a view of 200 lines) and are there to be moved: the browser build is
where they get tuned.

Event Horizon is the first Floppy Flipper table: an original deep-space table
built around a black hole. It is the general idea of one, not any film, book
or game.

![The first-draft layout](floppy-flipper/eh-layout.png)

The diagram is drawn by `docs/plans/floppy-flipper/ehlayout.py` from the
positions in this file. It is a planning picture, not an asset.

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

Top to bottom. "y" is lines from the top of the table.

| y | zone | what is there |
|---|---|---|
| 0-64 | the backboard | display D1, the station's long-range scanner |
| 64-130 | the arch | the top arch; three top lanes at y 92-116 |
| 130-200 | the star cluster | three pop bumpers; wormhole A, a scoop, on the left |
| 200-390 | the hole | the black hole at (150, 290): capture, accretion disk, gravity well; a moon on an arc above it; the HORIZON drop targets down the left; two stand-up targets on the right |
| 150-400, both edges | the orbits | a lane up each side and over the arch, a spinner at each entrance |
| 350-430 | open floor | the time-dilation zone when its mode runs; two stand-ups; the ramp entrance and wormhole B on the right |
| 440-536 | the flipper zone | slingshots, inlanes and outlanes, a kickback on the left, two flippers |
| 536-600 | the apron | display D2, the helm console; the drain runs under it |
| 100-596, right edge | the plunger lane | |

**The ramp** enters on the lower right, climbs up the right side, crosses
behind the hole on the second layer, and comes down the left as a wire rail
into the left inlane.

## 3. The displays

**Proposed: D1 in the backboard, D2 in the apron.** This is the brief's main
question for the owner (section 9).

A display is 256 pixels wide. The playfield between the walls is about 284,
and the orbit lanes take 16 from each side, so a display on the floor cannot
fit between the lanes: the lanes would have to cross it. Above the arch and
below the flippers are the two places a band that wide belongs, and they are
where a real table carries its sign and its card.

What this placement buys:

- **Never both on screen:** they are 472 lines apart.
- **No ball ever crosses a display,** so the dot writer never has to work
  around the ball, in the framing where the flippers are busiest least of all.
- **D2 is whole in the BASE framing,** where the player spends most of a game
  and where a glance is safe.
- **Seamless in the art:** a scanner over the station's arch; a console under
  the pilot's hands.

What it costs: in the HOLE framing neither display is on screen.

The answer to that cost is a camera rule: **when the ball is held, the camera
may frame a display.** A capture, a lock, a mode start at a scoop and the
video mode all hold the ball, which is when a real machine plays its
animations. The camera glides to TOP, D1 plays the scene, and the camera is
back before the ball is released. Scores and short messages show on whichever
display next comes into view.

The alternative is a glass panel in the floor, which the ball rolls across and
the lanes cross. It would put a display in the HOLE framing, at the cost of
drawing the display around the ball and of the lane walls running over its
ends.

## 4. Camera framings

| framing | shows lines | holds |
|---|---|---|
| TOP | 0-200 | D1, the arch, the top lanes, the bumpers |
| HOLE | 200-400 | the hole, the moon, the drop targets, the orbits' entrances |
| BASE | 400-600 | the ramp entrance, the flipper zone, D2 |

Three framings that tile the table exactly leave no overlap, so a ball
hovering at a boundary needs hysteresis, or the framings need to overlap (four
of them, about 135 lines apart). That is a browser-build question.

## 5. Shots

| shot | from | what it does |
|---|---|---|
| left orbit | right flipper | around the arch and down the right; spins the left spinner |
| right orbit | left flipper | the mirror; alternating the two is a combo |
| the ramp | left flipper | slingshot behind the hole; lights the hole for a mode |
| the hole | either flipper, through the well | starts the lit mode, or locks a probe |
| HORIZON targets | right flipper | seven drop targets; completing them lights a lock |
| wormhole A | an orbit that falls short, or the bumpers | sends the ball to wormhole B |
| wormhole B | left flipper | sends the ball to wormhole A |
| top lanes | the plunger (skill shot), the orbits | three lanes, steered with the flippers |
| stand-ups | either flipper | relight the kickback; advance the moon |
| the moon | any ball passing the hole | a bumper on a fixed arc; a jackpot target in one mode |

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

There is no multiball (the plan, section 1). When the third probe locks, the
table goes to lights-out and the three locked probes are released **one at a
time**: each is played until it drains or falls into the hole, with every
jackpot lit and no ball lost from the game's count. Falling into the hole on
purpose is the big award.

This is the brief's second question (section 9): it is the one place the
table promises several balls, and it keeps the promise with one live ball.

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

## 9. Questions for the owner

1. **Display placement:** backboard and apron, with the camera framing a
   display while the ball is held (section 3)? Or a glass panel in the floor
   so the HOLE framing has one?
2. **Locks without multiball:** is Singularity's one-at-a-time release
   (section 6.3) the right way to pay off three locks?
3. **The table's word:** HORIZON on seven drop targets, or a shorter bank
   (EVENT, on five)?

## 10. A sketch of the rules script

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
