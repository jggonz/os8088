# Event Horizon: attract mode

> The page this file speaks of was `sim/flipper.html`, with `ffattract.js`, `ffhelp.js` and
> `web_check.js`; since 2026-12-23 it is `../web/` (`web/tables/event-horizon/table.js`, checked by
> `web/webcheck.js`). The rule below is the same.

The owner asked for it (2026-12-22): "When a game is not playing, scroll up
at 1x speed, stop at the top for 1/2 second, scroll down, stop 1/2 second,
repeat. Quickly blink all of the option lights in sequences (within their own
groups, aka '2x/3x/4x etc is one group') ... That is what a real game usually
does."

This is what the browser build does (`ffattract.js`, and the places marked
`AT/HP` in `ffui.js`), written so an engine can port it line for line. The
lamp show and the display's words are DATA (`attract.json`, written by
`ffattract.py`): each table brings its own and the engine has one
interpreter. `web_check.js` holds the page to this file (its `attract` lines).

## Words

- An **image** is a game frame at half refresh: 1/35 s on VGA, 1/30 on CGA,
  1/25 on Hercules. Attract counts images, not steps: **no step of the model
  is taken while it runs.**
- **Line** is a line of the card's picture; `top` and `bottom` are the
  camera's own limits (VGA 0 and 400).
- `SPEED` is the camera's first speed (`FFPC_S`, the first of its four): 2
  lines an image on VGA and CGA, 4 on Hercules. One row on every card.
- `HOLD` is half a second in images, rounded up; `OVER` five seconds; `PAGE`
  three seconds.

| | VGA | CGA | Hercules |
|---|---|---|---|
| images a second | 35 | 30 | 25 |
| `SPEED`, lines an image | 2 | 2 | 4 |
| top to bottom | 400 lines, 200 images, 5.71 s | 408 lines, 204 images, 6.80 s | 624 lines, 156 images, 6.24 s |
| `HOLD` | 18 images, 514 ms | 15, 500 ms | 13, 520 ms |
| a round trip | 436 images, 12.46 s | 438, 14.60 s | 338, 13.52 s |
| `OVER` | 175 images | 150 | 125 |
| `PAGE` | 105 images | 90 | 75 |

(CGA's 408 is 600 lines less its view of 192; if the owner rules for 200
lines it is 400, 200 images, 6.67 s.)

## When attract runs

- **It begins** when the game is opened, in place of the game the engine
  starts today; and `OVER` images after a game ends - counted only on images
  where the state is game over and no clip shows, so GAME OVER and the score
  stand on the display for five seconds first (a tilt's clip, if the last
  ball tilted, plays out before the count starts). Enter (or R) in those
  five seconds starts a new game at once, as now; any other key (below) from
  a second and a half on, pressed after that: until then it is being pressed
  for a plunger or a flipper.
- **On entry** the camera is left where it is; `a` (attract's clock) is 0;
  the direction is up, or - if the view is already at `top` - a `HOLD` and
  then down; every lamp is set to its group's first step; any clip, any clip
  waiting and any message are dropped; the best score of the sitting takes
  in the game just ended (the engine keeps it already: `ffe_hi`).
- **While it runs**: no ball is drawn and no locked probe; every prop that
  is not a lamp is at its first pose (the plate's); the flippers are where
  the last step left them, which is at rest (a game that ended has had five
  seconds of steps since, and a new one has taken none); the moon stands
  where it is; the palette's cycles turn as they do under the pause; the
  table's 64 colours are at full. Sound is the attract song (`FFU_ATTR`,
  FLIPPER-SPEC 28, which game over already asks for).
- **Help** (H, `HELP.md`) stops it: under help `a` does not count and the
  camera does not move; shut, attract goes on from the same image.
- **It ends** with a game, below.

## Each image, in this order

1. Help is open: nothing more.
2. `a` goes up one.
3. **The camera.**
   - Leaving for a game (below): THE MOVE to the plunger, and if the view is
     there the game begins and attract is over.
   - Else, resting (`hold` > 0): `hold` goes down one. Nothing moves.
   - Else the view moves `SPEED` lines in its direction. If that reaches or
     passes `top` it stands on `top`, the direction becomes down and `hold`
     is `HOLD`; the same at `bottom`, with up.

   So the view is still for exactly `HOLD` images between arriving and
   leaving. There is no easing: every step is one row.
4. **The lamps.** Each group `g` has a `period`, a `phase` and a list of
   `steps`. On an image where `(a + phase)` is a multiple of `period` the
   group goes to its next step (after the last, the first), and each of its
   lamps is lit or dark as that step's mask says. On every other image the
   group's lamps are left as they are. (So a group's step on image `a` is
   `floor((a + phase) / period) mod steps`: a late lamp is late, never slow.)
5. **The display** (both panels show one canvas, FLIPPER-SPEC 29's layout):
   line 0 is the score as in a game - the last game's, 0 before the first.
   The two lines of words are page `floor(a / PAGE) mod pages` of the
   table's list. A page marked `high` is left out of the list until a game
   has been played (the best score is over 0).

## A game begins

- **Any key** asks for a game, but those that have work of their own (Esc, F,
  P, H, the sound's, the display's, the ball's rate). Alt+Enter is still the
  window's. (The page takes Enter, Space and R.)
- **The view does not cut.** From the image of the key the pan stops and the
  camera goes by THE MOVE of `CAMERA.md` rule 3 - no ball in play: the
  card's top speed that way (VGA 24 lines an image), the last step whatever
  is left - to the nearest line that has the plunger's rest line in the
  camera's zone (VGA: line 398). The move starts at once, whichever way the
  pan was going. The lamp show and the display go on while it travels: at
  most 17 images on VGA, half a second.
- **The image the view is there** the model is reset as for a new game
  (`ffe_newgame`), the lamps go back to the rules', the table's song starts,
  and stepping begins: the first step serves ball 1 into a view that already
  shows the plunger. If the view was there already, that is the image of the
  key.
- **The key that asked is nobody's until it has come up.** Space starts the
  game and is the plunger: a Space still held from the start does not begin
  to charge it. The page swallows that key's events until its release; an
  engine reading a key map masks the plunger's bit, and the flippers' and
  the nudges', until it has seen each clear once.

## The lamp show as data

**As it is written** (`ffattract.py GROUPS`): a name, the lamps' ids from
`art/props/props.json`, how to order them (`x`: left to right by each
lamp's box as the art has it now; `y`: top to bottom; or as listed), a kind
and a period in images. The kinds are the tool's, not the engine's:

| kind | what it does | steps for n lamps | lamps changed a step |
|---|---|---|---|
| `chase` | one lit (or `width` neighbours), going round | n | 2 |
| `bounce` | one lit, there and back | 2n - 2 | 2 |
| `fill` | lit one by one until all are, then put out one by one in the same order | 2n | 1 |
| `alt` | every other lamp, then the others | 2 | n |
| `blink` | all, then none | 2 | n |

**As the engine receives it** a group has no kind. It is a list of lamp
numbers and a list of masks, one a step; so one interpreter serves every
table, and a table can show anything sixteen lamps can do by writing the
masks out.

### The bytes

One chunk, the same for every card (`attract.json`, `chunk.b64`; 237 bytes
for Event Horizon). Proposed: the next free id (26, `FFC_ATTRACT`), card 255,
inline in the head. The engine track assigns it.

    +0   byte   1 (this format)
    +1   byte   G, the groups
    then G groups, one after another:
         byte   n, its lamps (1 to 16)
         byte   period, images between steps (1 to 255)
         byte   phase (0 to period - 1)
         byte   steps (2 to 255)
         byte   pay: the order groups are paid in when a card is short (1 first)
         n bytes     lamp numbers (the page's and the engine's: sim/ffui.js's, 0 to 43)
         steps words  masks, low byte first; bit i set = lamp i of the list lit

Every lamp of the table is in exactly one group (the tool refuses a table
where one is in none or in two: a lamp in none would keep whatever the last
game left it showing).

The periods are in images and are the same numbers on every card, so the
show is a little slower where a lamp costs more: a period of 4 is 114 ms on
VGA, 133 on CGA, 160 on Hercules.

### Event Horizon's groups

In the chunk's order. Lamp numbers in sequence order; a period of 4 is the
fast beat, 8 and 16 the slower ones.

| group | lamps, in sequence (numbers) | kind | period | phase | steps | pay |
|---|---|---|---|---|---|---|
| HORIZON | `horizon_1__h_` ... `horizon_7__n_`, top to bottom (6-12) | fill: the word spells itself, then goes out letter by letter | 4 | 3 | 14 | 5 |
| shot arrows | `left_spinner_lamp`, `left_orbit_arrow`, `ramp_arrow`, `right_orbit_arrow`, `right_spinner_lamp`, left to right (20, 17, 19, 18, 21) | bounce: one light sweeps the five shots and back | 4 | 0 | 8 | 8 |
| lower lanes | `kickback`, `left_outlane`, `left_inlane`, `shoot_again`, `right_inlane`, `right_outlane`, left to right (41, 39, 37, 42, 38, 40) | bounce | 4 | 1 | 10 | 9 |
| modes | the five mode lamps, left to right (27-31) | chase along their arc | 4 | 2 | 5 | 10 |
| bonus ladder | `bonus_2x` ... `bonus_6x` (32-36) | fill: 2X to 6X climb, then empty from 2X | 8 | 1 | 10 | 3 |
| top lanes | `top_lane_1`, `2`, `3` (0-2) | bounce: the lane light walks across and back | 8 | 3 | 4 | 7 |
| locks | `lock_1`, `2`, `3` (22-24) | fill | 8 | 2 | 6 | 1 |
| bumpers | `bumper_1_flash`, `2`, `3` (3-5) | chase round the cluster | 8 | 7 | 3 | 11 |
| stand-ups | `stand_up_4`, `3`, `1`, `2`, top to bottom (16, 15, 13, 14) | chase, two wide: a lit pair moving down the right side | 8 | 0 | 4 | 2 |
| jackpot | `jackpot` (43) | blink | 8 | 4 | 2 | 6 |
| wormholes | `wormhole_a_lamp`, `wormhole_b_lamp` (25, 26) | alt: A, then B | 16 | 5 | 2 | 4 |

The masks are in `attract.json` (`groups[].steps`). The whole show repeats
every 3,360 images (96 s on VGA).

**The phases are searched for, not typed**: the tool places the costliest
groups first, each where it adds least to the worst image. The four fast
groups have the four phases of their period of 4, so exactly one of them
steps on every image, and each slower group falls on an image of its own
among the fast ones.

### What it costs

| | figure |
|---|---|
| lamps that change on one image, at most | **4** (one fast group's 2 and one slower group's 2) |
| ... on average | 3.00 |
| VGA: DAC entries an image, at most | 8 (a lamp is two entries); 6 on average. The blanking window takes 49 (probe P3), and the cycles' own writes come out of the same window |
| CGA: bytes of pose rewritten an image, whole table | at most 660, 269 on average |
| CGA: lamps changed inside any one view | at most 3 (660 bytes) |
| Hercules: bytes an image, whole table | at most 1,054, 436 on average |
| Hercules: lamps changed inside any one view | at most 3 (1,050 bytes) |
| the image attract begins | all 44 lamps are set at once: 3,624 bytes on CGA, 5,890 on Hercules (88 DAC entries on VGA: two windows) |
| the chunk | 237 bytes |

Bytes are a lamp's one pose in `props.json` (`bytes` over two). On CGA and
Hercules a lamp out of the view changes in the picture only, so "inside any
one view" is what reaches the glass; the rows the pan brings in are streamed
from the picture as always, one row an image.

**A card that must shed load** pays groups in `pay` order and leaves the
rest of that image's steps unpaid: locks, stand-ups, the bonus ladder, the
wormholes, HORIZON, the jackpot lamp, the top lanes, the shot arrows, the
lower lanes, the modes, and last - the first to be dropped - the bumpers'
flashes, whose 48 x 28 boxes cost seven times HORIZON's cards (the order is
bytes of pose a second, cheapest first). An unpaid lamp keeps the state it
shows; its group's step still counts (rule 4 is a function of `a`), so when
it is next paid it shows the step the clock has reached. This is the wheel's
own "what is shown against what is wanted" for a SLOW lamp: attract only
supplies what is wanted. The entry's 44 lamps are spread the same way.

## The display's words

`attract.json`, `display`: pairs of lines in the form of `tools/fftable.py`'s
`OBJECTIVES` (sixteen columns, capitals, `{HIGH}` the best score in figures):

| line A | line B | when |
|---|---|---|
| `EVENT HORIZON` | `FLOPPY FLIPPER` | always |
| `PRESS ENTER` | `TO START A GAME` | always |
| `LOCK 3 PROBES` | `FOR SINGULARITY` | always |
| `BEST SCORE` | `{HIGH}` | once a game has been played |
| `PRESS H` | `FOR HELP` | always |

Each for `PAGE` images. Nothing new is asked of the display module: these
are five more objective-like pairs in chunk `SCENES` #0, the score line is
the game's own, and a line is sent only when it changes.

## What the engine has to add

1. A state beside the game's: attract, entered at launch and `OVER` images
   after game over, in which `FFE_FRAME` takes no step and draws no ball.
2. A second source for "what each lamp wants", beside the rules': the
   group interpreter above (two bytes of state a group: a countdown and a
   step). Help uses the same switch with a fixed list (`HELP.md`).
3. The attract camera (three branches) in front of `ffe_camera`, and the
   leave: `ffe_camera`'s rule 3 with the plunger's line, then `ffe_newgame`.
4. Any key as "start" in attract; what is held then masked until it has
   come up.
5. The display's four pairs, turned by a counter.

## Checked on the page

`node sim/web_check.js` (the lines that begin `attract`): 3,370 images with
no step of the model and no ball pixel in any drawn frame; every move 2
lines, every rest exactly 18 images and only at an end, every pan 400 lines;
each of the 11 groups steps on its own beat and only there, through its whole
sequence, and every one of the 44 lamps is both lit and dark at some time;
at most 4 lamps change on an image; the lamps' palette entries as drawn are
the show's (15,048 compared); both panels show the same dots; a game asked
for with the view at line 126 begins 12 images later with the view at the
plunger and no step of more than 24 lines; the starting key is swallowed
until it comes up; a robot's game ends, GAME OVER stands 5.0 s, attract
begins by itself, keeps the best score and shows its page; Enter starts the
next game.
