# ESCAPEMENT, the owner's notes from the game itself (2026-12-24)

Played off the disk of esc-disk 9bd9babca: "performance is pretty good! Played quite a bit." What they asked for, and
what it was settled as. This file is what game, page and help are all made to.

## 1. The job she asks for pays DOUBLE (a rule: new)

The owner took it that there is a bonus for doing the one she asks for. There was none: `ask` only pointed. It is the
better rule, and it gives the knock on her head a reason (she asks for another: you choose what is doubled).

- `job(i)` done while `ask` = i: **20,000** in place of 10,000 (twice that while a song plays, as all points are).
  Asked is judged as it stands BEFORE the next is asked for. Nothing else changes: the hour, the turn back, the cuckoo.
- Midnight, the counts and the order in which she asks stay.
- The display says it when it is paid: the hour's page (`oclock`, `oclock2`) shows the points of the job, 20,000 or
  10,000, where there is room for them; the job's own pages (`job1` to `job5`) say PAYS DOUBLE by turns with the count
  if they have the room, or the owl's page `hoot` does.

## 2. Midnight says what to hit

"STRIKE IT!": strike what? What counts is nearly everything but the wheels, the cups and the owl's head.

- **HIT THE LIGHTS.** `mstart`: MIDNIGHT! / HIT THE LIGHTS / 12 IN 45 SECS. `strike`: HIT ANY LIGHT and the seconds,
  the twelve cells as they are.
- It has to be TRUE: at midnight everything that gives a stroke has something lit or flashing at it, and nothing that
  does not. The three levers and the six keys flash already, and the arrows run. Look at each of the others: the mice (up
  again for midnight if they are down, or their sign lit), the ramp, the siding, the music box (its eye), the mouse
  run, the clock (its ring, or its eye). What gives none is dark: the cups, the wheels.
- The name of the thing stays "strokes" in the code; the help says "stroke" once, as what the clock does.

## 3. The help pages

- **The hour.** "The tower has stopped at seven" and then a job moves the clock: say so in one go. "The tower's clock
  stands at SEVEN. Five jobs take it to MIDNIGHT: each one done moves it on an hour."
- **Any order, and what she asks for.** "Do them in any order. The one the OWL asks for pays DOUBLE: the displays name
  it. Knock on her head and she asks for another."
- **The winding keys** are the least obvious thing on the table and are not shown. A picture of them, left wall and
  right, with a number, and "WIND THE SPRING: hit the brass WINDING KEYS in both side walls". Every one of the five
  jobs has its picture and its number; one page more if they need it.
- **Midnight**: "HIT THE LIGHTS": levers, winding keys, mice, the ramp and the siding, the music box, the clock.
- **The colours turn while a page stands**, as they do in the other two tables' help (FLIPPER-SPEC 66: "the palette's
  cycles turn while a page stands"): the wheels, the arrows, the lamps that flash.

## 4. The page has the game's attract and help

The owner: "looks like escapement needs an attract setup as well." The game has it (`ATTRACT.md`: the tower dreams of a
night's work, an hour a leg); the web page had none, nor help pages. Both come from the game's own data
(`tools/ffescshow.py`, `ehelp.py`), as the other two tables' do.

## 5. Settled in the model and the pages (built; the engine, the page and the help follow this)

**The model** (`esim.py`, `esim.js`; MODEL.md section 4). No new state word.

- JOB's argument is the job (bits 0 to 2) plus 8 if it was the one she asked for. Points paid: 20,000 with the 8, 10,000 without; the
  display doubles them while `song` is set.
- MIDNIGHT with any mouse down: `mice_t` = 1, so they are up at the first tenth of play after the freeze (MICE, as ever). The third
  mouse caught during midnight sets `mice_t` = 1 too, not 200.

**What gives a stroke**, and the light at it. "Flash" is on 0.25 s, off 0.25 s.

| gives a stroke | its light at midnight | new? |
|---|---|---|
| the three levers | `levers`, all three flash | as it was |
| the six winding keys | `keys`, a third of them at a time, running | as it was |
| the mice | each that is up flashes: pose `leap` (white) and pose `look` by turns | NEW |
| the clock from below | her eye beside it, `wish` 0, flashes | as it was |
| the music box, its lid or its trapdoor | her eye beside it, `wish` 1, flashes | NEW |
| the ramp, the siding, the mouse run, round the clock either way | the running arrows, `climb`, lead to all four | as it was |

`wish` 2, which points at the levers, flashes with the other two (NEW).
**Dark at midnight** (NEW): the cups, when they are struck too, and the five lamps of the night's work, which flashed. Steady, because they are
instruments and not things to hit: the rail's lamps by the display, the turn backs, the songs.

**The pages** (`clips/escenes.json`): names, order, sprites and the list of values are as they were. 4,707 bytes packed, from 4,660.

| page | now | values |
|---|---|---|
| `job1` to `job5` | a fourth line, PAYS DOUBLE | as before |
| `oclock` | {HOUR} O'CLOCK / {POINTS} / + TURN BACK / HIT CUCKOO | POINTS is new to it |
| `oclock2` | {HOUR} O'CLOCK / {POINTS} / HIT CUCKOO | POINTS is new to it |
| `mstart` | MIDNIGHT! / HIT THE LIGHTS / 12 IN {SECS} SECS | as before |
| `strike` | HIT ANY LIGHT for STRIKE IT! | as before |

`hoot` is as it was: the job's page comes after it and says PAYS DOUBLE.

## 6. A job done is SAID when it is done (the owner, 2026-12-24)

"Put a ball into the music box": "This one seems to only 'complete' after the box has played its full song. Can it
complete on entry, to be less confusing that 'its done'?" The rule already does it on entry (`grab`: the points, the hour,
the lamp); the display does not say so: the lid's clip and the choice of a song lie over the job's page.

- When the ball that goes in FINISHES the job, the box holds it **1.2 s longer** (3.6 s for 2.4): the lid's clip (0.83 s),
  then a page `awake` for 1.2 s: THE MUSIC WAKES / {HOUR} O'CLOCK / {POINTS}, then the choice of a song as ever. The flipper
  keys choose from the first step, as before. A ball that does not finish the job (the box before or after it is done, or
  1 OF 2 on a later night): 2.4 s, as before; 1 OF 2 is said on the way, if there is room.
- The sting of a job done, the hour hand and the lamp come at the entry, not after the song.
- The fifth job of a night: MIDNIGHT's freeze comes first, as before.
- **Every job**: its page is to be seen within a second of the moment it is done, whatever clip or page is up. Check
  the mice (taken by the mouse run, under its clip), the clock (struck, or by a ride) and the signals too.

**Built, in the model, the pages and the web page. The engine follows this:**

- `HOLD_WAKE` 168 / 144 / 120 steps, added to `timer` in `grab`, after `job`, if that job was finished there and `mid` is 0.
- `awake` is the LAST page, number 51 (50 from 0): THE MUSIC / WAKES / {HOUR} O'CLOCK / {POINTS}. No new value, no new sprite. 4,768 bytes packed, all 51.
- A flag of the display's, `wake`: GRAB clears it, JOB said while the state is `ST_BOX` sets it. While it is set the lid's clip is counted from
  `HOLD_BOX + HOLD_WAKE - timer`.
- JOB in the box says `awake` in place of `oclock`, for 1.2 s from the end of the clip; then `song1` to `song3` as ever; `job` waits until the ball is out.
- **A job's page (`oclock`, `oclock2`, `awake`) has rank 9**, not 8, so that it takes the place of `again` and `up` at once. A page of rank 9 less
  than a second old had swallowed it whole.
- **The mouse run**: when the mouse it takes ends the job, the clip `run` gives way to the page at its 8th frame (0.67 s), and the ball is out at 1.17 s.
  Before, the page came with the ball.
- One song of two, if it is the job she asks for: GRAB says `job3` (rank 4, 2 s), seen when the ball is out.
- The signals, the winding keys, the board, the clock struck and both rides said it at once already. The sting, the hour hand and the lamp came
  at the entry already.
- **ONE ball wakes the music, on EVERY night** (a rule: new). The owner meant the LAMP: it went on blinking after the box had
  taken a ball, until the song was over. Measured on the VGA's engine (night 1, music asked for): the lamp is lit and
  steady from the entry on, all through the song. But from night 3 the job wanted 2, the box is shut while its song
  plays, and she went on asking: half a minute of a lamp that says "do it" at a door that is locked. So N_MUSIC is 1
  in every row of NIGHTS; the other jobs go on growing with the nights. "1 OF 2" above falls away for the box.
- The same trap elsewhere? A job that is asked for and CANNOT be gone on with just now (the mice while they are away
  after the third) is worth a look: what does its lamp say then?
