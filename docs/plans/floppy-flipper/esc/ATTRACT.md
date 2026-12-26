# ESCAPEMENT: attract mode

Built: FLIPPER-SPEC 115.4. The rule is Event Horizon's, unchanged: `../sim/ATTRACT.md` (the pan at the
camera's first speed, half a second at each end, the lamps in groups, three seconds a page, how a game
begins) and FLIPPER-SPEC 64. The engine's player is shared; this file is only what ESCAPEMENT brings: 640
lines, its lamps' groups, its words, its song, and one thing of its own, a night's work seen in a dream.

## The idea: the tower dreams of a night's work

Nobody is there, and the tower stands at seven. As the view goes up and down it, the clock gets on: **each
leg of the pan is an hour** (a leg is one way, from an end to the other). The hour changes while the view
RESTS at an end, never while it moves.

| leg | the clock | jobs done | she asks for | turn backs |
|---|---|---|---|---|
| 1 | 7 | none | the spring | 0 |
| 2 | 8 | the spring | the signals | 1 |
| 3 | 9 | and the signals | the music | 2 |
| 4 | 10 | and the music | the mice | 3 |
| 5 | 11 | and the mice | the clock | 3 |
| 6 | 12 | all five | nothing | 3 |

then again from seven. Midnight itself is not played: no clip, no strokes, no look of midnight's rules but
what twelve o'clock has by itself.

- **It is the model's own state that is dressed up**, so what the hands, the owl's eyes and the job lamps
  make of an hour is what a game has them make. The pendulum swings all the while, at the first night's
  pace.
- Entering from a finished game starts at seven, and so does a launch.
- Any key that has no work of its own begins a game; on GAME OVER from a second and a half on.
- A game begins at seven always: the state goes back as the view LEAVES for the ball, and the game waits at
  least 12 images from the key for it. Nothing of the dream may be seen in a game, or change a rule, a score
  or a random draw.
- The ball is not drawn; the cuckoo, the latch, the catch and the mice are at rest.

## The pan, and the split palette

440 lines at two an image (the Hercules four of its own): six seconds a leg on the VGA, seven and a half on the CGA.
The view crosses the gap between the two ends (lines 200 to 224: FLIPPER-SPEC 111) in some twelve images,
where the bank wants two, so no colour is ever late and the view is never held.

## The lamps

26 of them, each in exactly one group (`eshow.py`). Fast is a step every 4 images, slow 8, very slow 16.

| group | what it does | beat |
|---|---|---|
| THE NIGHT'S WORK, the five jobs, left to right | done one by one, then to do again | fast |
| KEYS, the six in the side walls | one light goes round the case: down the left, up the right | fast |
| LEVERS, box to clock | one light there and back: the signal is tried | slow |
| RAIL, the instrument by the display | the same, a beat behind | slow |
| SONGS | one after another | slow |
| TURN BACKS | one light, right to left: the wrong way round | slow |
| WISHES, what she wants | one, and then another | very slow |

The phases are searched for by the tool, as the other tables' are: at most three lamps change on one image.

## The words

Three seconds each, on both displays, pages the table has already (`clips/ECLIPS.md`):

1. ESCAPEMENT / FLOPPY FLIPPER
2. WIND IT UP / ANY FLIPPER KEY
3. TOWER STOPPED AT SEVEN
4. SHE HAS FIVE JOBS
5. THEN STRIKE MIDNIGHT
6. BEST NIGHT and the figures; until there is one, the first page again
7. PRESS H / FOR HELP

and behind them the engine's own page of the three best scores.

## The music

`eattract`: Grandfather's Clock at half its pace, the lid down, a bell far away; 16.4 s, round and round.
The game's end already asks for it after its sting, and at a launch the sound opens with it (FLIPPER-SPEC 68).
