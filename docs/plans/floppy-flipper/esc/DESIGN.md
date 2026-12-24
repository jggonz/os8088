# ESCAPEMENT - the production design

**Status: built, and the game's third table (FLIPPER-SPEC 110 to 116); what the owner
changed after playing it there is `ROUND7.md`.** The clockwork table the owner chose and played through
five rounds ([FLOPPY-FLIPPER-CLOCKWORK.md](../../completed/FLOPPY-FLIPPER-CLOCKWORK.md),
sections 11 to 16), taken into the engine as the third table. This file is what
every part of it is made from.

**What is approved is what was played**: `../clockwork/tower/ttables.js`
(`escapement`: the layout and every rule), `tengine.js` (the mechanisms, in
floating point), `escapement.py` (the picture, its palette runs) and
`play.src.html` (what each run shows when, the displays' words, the sounds). A
number here that the integer model has since changed is the model's. A RULE here is
this file's. Where they disagree with the played table, the played table is right
and this file is mended.

## 1. The table in one paragraph

The tower has stopped at seven. The owl wants five jobs done: wind the spring,
set the signals, wake the music, catch the mice, start the clock. Each moves the
clock on an hour and hands back a turn back; at twelve, midnight has to be
struck, twelve strokes in 45 seconds, and then the tower runs and the next night
begins, a little harder. 320 x **640** world pixels. Four flippers: left, right,
`claw` (the owl's, right key), `top` (under the cuckoo's house, left key).

## 2. The mechanisms (what the model and the engine must have)

| id | what | rule |
|---|---|---|
| launch | a sprung shaft | any flipper key or Space held winds it (0.9 s to full), let go it throws: along `trace` over the clock, on to the floor at (232, 24) going left at 26 to 80 units a second and down at 180 (MODEL.md: the played ball starts inside the dome's wall and loses the rest of its speed on its first step). The ball cannot be hit on the way |
| rail | a ball that RIDES | four pieces: `up`, `siding`, `left`, `right`. One place `s` and one speed `v`; gravity 0.72 along the slope, a little drag; it can roll back, through the points, down either way it could have come up, and off the foot of `up` or `siding` on to the floor |
| points | the way on, at the top of `up` and `siding` | held by the lever last struck; under a riding ball a flipper key pressed throws them, left to `left`, right to `right` |
| trapdoors | `box` on `left`, `claw` on `right` | open: a riding ball drops there with an eighth of its speed. Levers: 0 the music box (points left, its trap open), 1 the owl (points right, her trap open), 2 the clock (points right, trap shut). The box's trap is shut while a song plays |
| pendulum | a solid bob | on a circle of 76 true units, +-0.5 rad, period 2 s and less each night. The bounce takes the bob's own speed into account |
| wheels | two round walls that turn | they drag what touches them round, and kick |
| owl's head, cups, cuckoo | kickers | the cuckoo is there only while it is out |
| mice | three drop targets on a board: a clock-case pillar, a hole for each | a blow anywhere on the board takes the nearest that is up |
| run | a hole at the head of the left alley | carried under the machine 1.17 s (its clip), out at (20, 178); takes a mouse |
| music box | an oak cabinet: a mouth in its lid under the trapdoor, which opens and shuts with it; its drawer | holds the ball 2.4 s, the lid's clip among them, and 1.2 s more for a ball that wakes the music towards the job (ROUND7.md, 6: a page says so before the song is chosen). The view goes once to where the box and its lamps are seen, and of the lower display the top half, where the lid's clip and those pages have what matters; it stands there until the ball falls into it from the drawer (ROUND7.md, 7 and 7.1); the flipper keys choose one of three songs from the first moment, the clip too, and it is thrown on to the claw |
| latch | a wall over the left drop | shut for a time when the three mice are caught |
| catch | the foot of the left drop | armed (ball save, or a turn back held) it holds the ball where it is seen; a save springs it up the lane; a turn back holds 0.9 s and then time runs back |
| turn back | time in reverse | the ball goes back along its own way for 4.58 s (five turns of its clip, so that it ends on the first picture; 4.60 s in whole frames): a ring of places kept as it plays. Nothing collides, nothing scores; the runs that turn, turn the other way; then it is let go with half the speed it had there. From the middle drain it begins at once |
| vane, spinner, `round` | gates that only notice | the spinner is a paddle wheel on the music box's own drum: SPIN turns both for 0.75 s (the VGA's `barrel` run, a whole turn), unless a song is turning them already |

**The base's own**, kept from Event Horizon's model: gravity, bounce, flippers'
swing, speed limit, nudge and tilt, the integer formats, 140 / 120 / 100 steps a
second.

## 3. The rules

`ttables.js` from `common` and `escapement` as they stand: `t.jobs`, `t.level`
(what each night changes), `t.job`, `t.stroke`, `t.catch`, `t.rule`. In short:

- **Jobs** in any order; the owl looks at the one asked for (up, across, down);
  a knock on her head asks for the next still open. She never asks for one that
  must wait (the box shut for its song, the mice away) while another is open.
- **A job done:** 20,000 if it was the one she asked for, else 10,000 ([ROUND7.md](ROUND7.md)); the hour, a turn back (nights 1 and 2: every job; later
  every second), the cuckoo out for 20 s. **The cuckoo hit:** 10,000 and the
  ball save set again for 15 s.
- **A song:** scores double for its 30 s.
- **Midnight** ("HIT THE LIGHTS": what gives a stroke is lit, nothing else is; the mice are out, and come
  straight back): 45 s on night 1, five fewer each night, not under 25; its clock
  stops while the ball waits or is held. Strokes: a lever, a key, a mouse, the
  ramp, the siding, the box, the run, the strike, the rides round the clock; one
  each 0.4 s at most. Twelve: 100,000, the turn backs filled, the next night.
- **Three balls**, no bonus count at a ball's end: what is kept is the night's
  work.
- **New in the engine:** at MIDNIGHT and when the tower RUNS the table stops, ball
  and all, for the length of its clip (`ST_FREEZE`, as 640K's HALT).

## 4. The palette is split

`../clockwork/tower/towerkit.py`: moving colours 96 to 191 are common; **192 to 255
and art 48 to 63 belong to the clock end (lines 0 to 199) or to the gear floor
(lines 424 to 639)**, which no view of 200 lines shows together. The module
rewrites the 80 as the camera crosses lines 200 to 224, and turns only the runs
whose end is in view. This is the one thing asked of the VGA module that no table
has asked before. The runs, their names, sizes, frames and times are
`../clockwork/tower/out/escapement.json`.

## 5. Events

The names every part uses. A clip, a song, a sound, a word and a lamp are hung on
one of these.

`LAUNCH RAIL ROLLBACK TRAP(i) HOME UP ROUND POINTS(i) LEVER(i) HUNT(n) KEY(i) CUP(i)
BOB STRIKE WHEEL(i) VANE SPIN HOOT MOUSE(i) LATCHED UNLATCHED MICE UNDER POPUP GRAB PICK(i)
SONG(i) SONGEND JOB(i) CUCKOO BIRD MIDNIGHT STROKE(n) RUNS MISSED SLIP CAUGHT(k) SPRING TURNBACK
FORWARD SAVED OUTLANE NUDGE TILTWARN TILT LOST GAMEOVER SERVE FLIP`

## 6. The display's clips

64 x 24 dots, four shades, 12 frames a second (`../clips/CLIPS.md`). **A clip plays
only while the ball is held** (`../sim/CLIPS-RULE.md`); the hold is the clip's
length, rounded up to a step. Time running back counts as held.

| clip | when | seconds |
|---|---|---|
| stopped | LAUNCH, the first ball of a game: the tower at dusk, its clock's hand trembles and stops at seven | 1.33 |
| wound | LAUNCH after that: the screw turns, the ball goes up it and out over the clock | 1.33 |
| run | UNDER: the ball bowls through the mouse run in the dark, mice ahead of it, eyes and tails | 1.17 |
| lid | GRAB: the ball drops into the box, its lid goes up with a sun in it, the barrel begins to turn; all that matters is in the top 12 rows; its last picture is the ground of the page where the song is chosen | 0.83 |
| back | TURNBACK: the watch's hand spins the wrong way. It LOOPS while time runs back: 0.92 s a turn, seamless | 0.92 |
| midnight | MIDNIGHT: everything stops; twelve comes up; the owl opens her eyes | 3.0 |
| runs | RUNS: the whole tower starts, wheel after wheel, bells, dawn | 3.5 |
| missed | MISSED: the hands fall back from twelve to seven | 1.33 |
| tilt | TILT: the mainspring lets go | 1.67 |
| gameover | GAMEOVER: the lantern is carried away; the tower dark | 1.83 |

The clips are made (`clips/ECLIPS.md`): 203 frames, 24,258 bytes packed, and 50
pages of words, 4,660 more. Both displays show ONE canvas (FLIPPER-SPEC 55), so
the lower display's standing page takes turns with the job's; during midnight only
the strokes show.

## 7. The ball

EARTHSHINE, the owner's choice (`ball/EBALLS.md`): a crescent moon with the rest of it faint in its bite, and on the far side the great wheel in brass on violet. It must read as ROLLING over a
floor of dim brass gears and over blue-black iron, on all three cards.

## 8. The music

The music box is the music: three songs, out of copyright, each its own mood of
the table. "Grandfather's Clock" (Work, 1876), "In the Hall of the Mountain King"
(Grieg, 1875), "Greensleeves". The one last chosen goes on, quieter and slower,
when its 30 seconds are over. Midnight has a cut-in; the ends have stings. As
`../k640/music/`, for the speaker and the AdLib.

## 9. Size

The plate is about 76KB packed on the VGA against Event Horizon's 44, and the two
small cards have to be drawn. A table's disk need not hold the game (FLIPPER-SPEC
85.5, "Reload tables"), so the bar is a 360KB floppy with this table ALONE: 354
clusters.

## 10. Where things live

| what | file |
|---|---|
| positions | `elayout.py`, the only place; read from `ttables.js` once and then its own |
| the model | `esim.py` (over `../sim/ffsim.py`), `esim.js` (over `../sim/ffsim.js`); `etable.py`, `echecks.py`, `etrace.py`; `MODEL.md` |
| the picture, VGA | `../clockwork/tower/escapement.py` |
| the picture and its poses, CGA and Hercules | `ecards.py`, `eprops.py`, `out/`; `CARDS.md` |
| clips and pages | `clips/` |
| ball | `ball/` |
| music | `music/` |
| what is said and heard, and attract | `eshow.py`, `ATTRACT.md` |
| help | `ehelp.py` |
| the table's file | `tools/ffesc.py`; the code `apps/flipper/ffesc*.inc`, `ffesc.asm`; ESCAPE.FFT |

## 11. The order

1. The model in integers, held to the played table. Clips. The ball's options.
   The small cards' picture. (Side by side: none needs another.)
2. The table in the engine with nothing on it but the ball: plate, split
   palette, camera, flippers, on three cards; the step traced against the model.
3. The props, the runs by state, the displays, the sounds.
4. Attract, help, the page in the browser build. The last checks.
