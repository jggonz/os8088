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

- `HOLD_WAKE` 168 / 144 / 120 steps, added to `timer` in `grab`, after `job`, if `did[MUSIC]` went up there and `mid` is 0 (6.1: finished or not).
- `awake` is the LAST page, number 51 (50 from 0): THE MUSIC / WAKES / {HOUR} O'CLOCK / {POINTS}. No new value, no new sprite. 4,768 bytes packed, all 51.
- A flag of the display's, `wake`: GRAB clears it, or sets it for a ball that does not end the job (6.1); JOB said while the state is `ST_BOX` sets it. While it is set the lid's clip is counted from
  `HOLD_BOX + HOLD_WAKE - timer`.
- JOB in the box says `awake` in place of `oclock`, for 1.2 s from the end of the clip; then `song1` to `song3` as ever; `job` waits until the ball is out.
- **A job's page (`oclock`, `oclock2`, `awake`) has rank 9**, not 8, so that it takes the place of `again` and `up` at once. A page of rank 9 less
  than a second old had swallowed it whole.
- **The mouse run**: when the mouse it takes ends the job, the clip `run` gives way to the page at its 8th frame (0.67 s), and the ball is out at 1.17 s.
  Before, the page came with the ball.
- The signals, the winding keys, the board, the clock struck and both rides said it at once already. The sting, the hour hand and the lamp came
  at the entry already.
- **ONE ball wakes the music, on EVERY night** (a rule: new). The owner meant the LAMP: it went on blinking after the box had
  taken a ball, until the song was over. Measured on the VGA's engine (night 1, music asked for): the lamp is lit and
  steady from the entry on, all through the song. But from night 3 the job wanted 2, the box is shut while its song
  plays, and she went on asking: half a minute of a lamp that says "do it" at a door that is locked. So N_MUSIC is 1
  in every row of NIGHTS; the other jobs go on growing with the nights. "1 OF 2" above falls away for the box.
- The same trap elsewhere? A job that is asked for and CANNOT be gone on with just now (the mice while they are away
  after the third) is worth a look: what does its lamp say then?
  - Looked at: the mice had it, and as bad (nights 3 to 6: a quarter of the time they were asked for, the board was empty). 6.1 answers it.

### 6.1 Changed the same day: several stay, and are SHOWN (this is what holds; the "ONE ball on EVERY night" above does not)

The owner: "Multiple would be fine if we had a way to display it, and we hinted it in the help/display. Light half the bulb
maybe? If not, then back to 1 (or 1 set of mice) for completion is fine." There is a way, so N_MUSIC stays 1, 1, 2, 2, 2, 2
and the mice as they were.

- **A job's lamp has three states**: dark (not begun), HALF (begun, not done), lit (done). For all five jobs. The one
  asked for blinks: between dark and lit when not begun, between half and lit when begun, slowly enough to be told apart.
  VGA and page: the lamp's own entry in a middle colour (no entry is free to cut a bulb in two), plainly between the two, in
  every look. CGA and Hercules: a third pose, the bulb filled to the half.
- **She never asks for what cannot be gone on with.** Music begun and the box shut for its song; the mice away after the
  third: she then asks for the next job that is open and can be done (`next_job` passes over them; if nothing else is
  open she asks for it all the same, and the page says why). When the box opens or the mice are back she does not turn back
  by herself; a knock does that as ever. The job she asks for pays double as it stands when it is DONE.
- **The display says it**: when a ball wakes the music and it is not done, the page after the lid: THE MUSIC WAKES / 1 OF 2 /
  AGAIN AFTER THE SONG (or shorter); the third mouse of a night that wants more: {N} OF {M} / THEY COME BACK. The job's
  own page keeps its count.
- **The help says it** where the jobs are: "Later nights want more of each: a lamp half lit is a job begun", and at the
  music and the mice in a few words.
- The hold of 1.2 s longer is for a ball that wakes the music, whether it finishes the job or not.

**Built, in the model, the pages and the web page. The engine follows this:**

- **The model.** N_MUSIC 1, 1, 2, 2, 2, 2 and every other night's number as before. No new state word.
  - `next_job(i)`: round the five from i + 1; the first that is open AND can be done. The music cannot while `song` is not 0 or the state is `ST_BOX`
    (so not a song left over from the night before either); the mice cannot while `drops` is 0. If none can, the LAST open one the round
    met, which is i itself if i is open; 5 if none is open.
  - `pass_over(i)`: if `mid` is 0 and `ask` is i, `ask` = `next_job(i)`. Called twice: in `grab`, after `HOLD_WAKE` is added, if `did[MUSIC]` is still
    under the night's number; and in `mouse`, first thing under `drops` = 0, if `did[MICE]` is.
  - `etrace.py` refuses traces that do not do both.
- **The lamps** `jobs`: 6.2 says how. A lamp's lower half is lit if `did` is over 0, its upper if the job is done, and what is dark of the one asked
  for blinks, 0.25 s and 0.25 s (`bl`). All dark at midnight. In attract a lamp is both halves. The small cards' third pose is `half`, 2, of job0 to
  job4 in `out/esc-props.json`.
- **The pages**, two more at the end, 53 in all, 4,878 bytes packed; no new value or sprite. DID and NEED on both are that JOB's own, from the message,
  since `ask` has moved on.
  - 52, `begun`: THE MUSIC WAKES / {DID} OF {NEED} / AGAIN AFTER / THE SONG. GRAB says it, rank 9, 1.2 s, where `awake` stands, if `mid` is 0 and
    `did[MUSIC]` is under the night's number; then `job`, seen when the ball is out.
  - 53, `away`: {DID} OF {NEED} / THEY COME / BACK. LATCHED says it, rank 7, 2 s, if `mid` is 0 and `did[MICE]` is under the night's number, and
    after it `latched`, then `job`. Otherwise `latched` as before.
  - Where the `job` page would be up for a job that must wait (she asks because nothing else is left): `begun` for `job3` while `song` is not 0, `away` for
    `job4` while `drops` is 0.
- **"How to play" on the page**: "Later nights want more of each. A lamp half lit is a job begun. The music box takes the next ball when its
  song is over, and three mice caught come back." The help pages (`ehelp.py`) are the engine's to say it in.

### 6.2 HALF is a bulb SPLIT IN TWO, on every card (the owner, 2026-12-24; it replaces the middle colour of 6.1)

"Half lit - I was meaning split in half. Otherwise there is no good way for the viewer to tell the difference between 'dim'
and 'fully lit' since there is no comparison onscreen. That also allows the blink to highlight 'half is not done yet'."

| the job | lower half | upper half |
|---|---|---|
| not begun | dark | dark |
| not begun, and she asks for it | blinks | blinks |
| begun | LIT, steady | dark |
| begun, and she asks for it | LIT, steady | blinks |
| done | lit | lit |

All dark at midnight, as before. The blink is the one the jobs had (`bl`).
- VGA and page: the run `jobs` has TEN entries for five: 0 to 4 the lower halves in the lamps' order, 5 to 9 the upper halves,
  each half with its lamp's own `on` and `off`; `half` goes. The five entries come out of the low end's own 64 (`floor`,
  `well`, `fling`), where it is seen least.
- CGA and Hercules: the poses there are are right as they stand: off, on, half (half to on is the upper half blinking).

## 7. The song is chosen with the box in view (the owner, 2026-12-24)

"The music box's decision lights, and the music box, are not on screen when choosing music." And of the answer: "Partial
display visibility in the music box would be fine; as long as we can do that without breaking other video's being shown."
Nothing on the table moves; the VIEW does (esc/songs/, `rule.js`, `choose.html`).

- **The rule, one test an image:** the state is ST_BOX itself (not a freeze over it), no clip is up, and the page is `song1` to
  `song3`, `awake` or `begun`. Then the view's top is the lower display's first line + 24 less the view's lines: VGA 264,
  CGA 272. The Hercules needs none: at 271, as now, it has the lamps and the whole display. In every other image the
  camera is as it was, and every clip has its display whole: the lid's and, for the fifth job, MIDNIGHT's.
- **The pages:** `song1` to `song3` without their top bar, the words two dots higher, barrel and signs where they are, for the
  Hercules; `awake`: THE MUSIC WAKES / {HOUR}:00 +{POINTS}, and NOW CHOOSE / A SONG below the cut; `begun` as it is.
- **A fault that was there, mended with it:** in the last half second of MIDNIGHT's clip in the box the view left for the ball
  and came back for the lid: the freeze's own timer let it go. The box's hold counts too.

### 7.1 ONE move, and it stands (the owner, the same day; it replaces "no clip is up" in 7)

"Higher is good, but can it stop at the first point? Instead of all the way down, then back up. I know it cuts off some video; but
the down, up, then back up is jerky."

- From the image the box takes the ball the view goes ONCE to its line (VGA 264, CGA 272; the Hercules as it is) and stands
  there: under the lid's clip, `awake` or `begun`, and the choice, until it leaves for the ball.
- **The clip `lid` is made for it**: what happens in it happens in the display's first 12 rows on a VGA (16 on a CGA), and it is
  still a good picture whole, as a Hercules has it: the lid rising and the notes above, the barrel below the cut. Same length,
  same last picture as the ground of the song's page.
- The one clip that keeps its display whole here is MIDNIGHT's, when the music is the fifth job: 294 for it, then 264, once.
- Every other clip and place: as it was.

**Built on the page. The engine follows this:**

- State ST_BOX: the view goes to its line, whatever is on the display. No page is asked, no clip, and the test of the hold's last steps goes.
- **It does not go up to meet the ball.** It used to leave 31 steps before the end, up to 219, and then follow the ball down to 298: the same jerk on the way
  out. The ball comes out of the drawer at line 270, 6 lines inside the VGA's view, and falls into it. So in ST_PLAY, while `song_t` is over 292 (its first
  0.8 s) and the ball is less than 50 lines under the view's top, the view stands; then it follows the ball as ever. On the CGA, at 272, the
  ball is first seen a few images later.
- A freeze over the box is as section 7 has it: `left` is the freeze's `timer` and `fz_t`.
- The clip `lid`: 10 frames as before, 1,953 bytes packed (1,601), worst units 531 (431); all ten clips 24,610 bytes.

### 7.2 In the engine (esc-show 30e7d26f8)

- **The Hercules has a line of its own after all:** card line 412. 7 and 7.1 have it at 271 "as it is", with the box in view: that
  was the planning picture's view of 348 lines. The engine's is 312, and it stood at card line 456, the barrel above it and the
  song's lamps cut. By the same rule it now shows the barrel, the lamps and the display's first 12 rows.
- The CGA stays at 272: the ball's middle comes into the view 5 images (0.17 s) after it is thrown out.
- **Midnight's countdown stands while a song is chosen** (the owner asked): every clock of the table runs only with the ball loose
  or on the rail. The model run: 45.0 s going in, 45.0 s coming out, with 5.4 s held between; 20.0 and 20.0 for a second visit.

## 8. The teeth, and a wheel ends only at a thing (the owner, 2026-12-24)

"Glide can be the final choice for the teeth." The switch, the still teeth and their picture are gone; esc/teeth/ is the record.

"Some of the clock wheels are partially covered, which is just fine - but the art covering them needs a bit of work, since it
mostly just looks like 'shadow, but it completely disappears because of the shadow' or 'cut off wheel' right now."

- **The rule:** a wheel ends only at a THING one can see: a cap, a rail, a plate, the floor's edge, another wheel. A shadow
  darkens it and never hides it: `relight()` in escapement.py holds every shadow on a wheel to 45% of the wheel's own light
  (`DIM`), and every tooth that nothing lies over is on the run. On the floor's iron a shadow may be as black as it was.
- The small wheels of twelve teeth turn too now: their teeth were painted and stood. No new colours: they are on `train`.
- **By the clock a thing was wanting:** the wheel left of the pendulum stopped at the bare dark the bob swings in. The
  pendulum's case has two legs now, from its cock down to the rail, and the wheel goes behind one. On the CGA and the Hercules too, where
  the same wheel was cut away; it was the only one on those cards.
- **The check**, `whole()`, is in the picture's own build and stops it: tooth by tooth, every pixel of the 16 wheels of `train`
  and `works` is on its run or under something, and no rim is darker than a shadow may make it. On the picture before, it names
  65 teeth of 14 wheels, the owner's two places among them.
- Pictures: esc/teeth/out/whole-vga.png, whole-cards.png. No wall, prop, box, run or start changed; of the colours only
  `trapclaw`'s and `clockrim`'s, which have wheels under them.

## 9. The plunger moves (the owner, 2026-12-24)

"The plunger has no movement at all. The display board does show the strength, but that isn't 'physical'." Drawing only: the
model, the charge, the launch and the traces are as they were. Pictures: esc/plunger/strip.png, pull.gif.

- **Eight poses, one list on the three cards:** 0 at rest, which is the plate; 1 to 6 the sixths of a pull; 7 let go, three lines past its
  rest. The cup goes down, the coil closes under it, the lead screw comes down with it, and the ball lies on the cup.
- **Which:** ST_WAIT with a charge: `ceil(charge * 6 / PULL_MAX)`, so the shortest tap is seen. ST_CARRY from the lane (not the mouse
  run): since LAUNCH, pose 7 for 0.07 s, pose 1 to 0.10 s, then 0; after a pull of a third or less pose 7 for 0.035 s, then 0. All else: 0.
- **`ball_dy`**, how much lower the ball is drawn, a pose, in the card's own lines; in ST_WAIT only:
  VGA 0 2 4 6 8 10 12 0; CGA 0 2 3 4 5 6 7 0; Hercules 0 3 6 9 12 16 19 0. The CGA's view of a waiting ball ends at line 618, so its cup goes down seven.
- **The view stands for the jump**, 0.10 s, or 0.05 after a short pull, and then goes up as it did: it left at once, and the cup was off the
  screen in one image. The ball stays in it, and the lower display, with the launch's clip on it, is whole in it.
- **The screw** is on `chain`, as it was, and its thread runs down all the time. The page runs it at 0.85 of its pace while the cup goes down, which is the
  cup's own, and stops it at a whole pull. A nicety: no colour, no run.
- **Where it is:** VGA: escapement.json's `props`, one record, `key` "plunger", in the flippers' form, opaque: eight boxes of 24 x 32 at (292, 602), 6,144
  bytes, in the plate's colours (four of them `chain`'s, so it lives at the low end, where it is). CGA and Hercules: the prop `plunger`,
  `k0` to `k6` and `up`: 1,024 bytes (384) and 1,536 (576). The Hercules's room behind the blur frames had 320 left, so there the plunger
  goes behind the regions grid with the flippers and `great` (29,376 of 51,681).

## 10. The wheels march to Mountain King (the owner's experiment, 2026-12-24; VGA)

"Would it be possible to increase the speed of the gear animation in time with the tempo of mountain king; just for the 30s it is doing its main
playthrough?" On the page: table.js, `MARCH`; `index.html?gears=still#escapement` is the page as it was. In the engine: FLIPPER-SPEC 114.9 (`FFZ_MARCH`).

- **One tooth a beat, for every wheel**: 2.2 teeth a second at first, 4.1 at the end. A tooth an eighth would be 8.2 a second at the end, a fifth of a
  tooth each 1.7 refreshes: more than one step an image, and a machine of 17 images a second would see half teeth, which stand or run back.
- **On the beat the arms jump.** The teeth of `train` glide and have no accent; its arms, and those of `works`, go to their next place once a tooth.
  The frame they do it in is put on the beat, so the whole tower ticks with the drum.
- **The runs**, steps a beat, and the frame (of a tooth) on the beat: `train` 5, 3; `works` 4, 2; `clockrim` 8, 4; `floor` 4, 0; and `barrel` 5, 0, the drum
  that plays the song. `works` drives the rim, and with one tooth a beat for both they mesh; at their own times (340 and 560 ms a tooth) they slip.
  All else as it was: pendulum, chain, climb, vane, rings, the two wheels that fling, lamps.
- **By pattern** (the average; refreshes of 14.27 ms, and in brackets sixteenths of one). Before and after: 7.85, 5.96, 4.91, 7.71, 10.5; in the king's look now: 5.6, 4.2, 3.5, 5.5, 7.5.

| pattern | beats a minute | a beat, ms | `train`, `barrel` | `works`, `floor` | `clockrim` |
| --- | --- | --- | --- | --- | --- |
| K1 | 131 | 458 | 6.41 (103) | 8.02 (128) | 4.01 (64) |
| K2 | 137 | 439 | 6.16 (99) | 7.70 (123) | 3.85 (62) |
| K3 | 164 | 366 | 5.13 (82) | 6.41 (103) | 3.21 (51) |
| K4 | 191 | 314 | 4.40 (70) | 5.50 (88) | 2.75 (44) |
| K5 | 218 | 275 | 3.85 (62) | 4.81 (77) | 2.41 (38) |
| K6, K7 | 246 | 244 | 3.42 (55) | 4.28 (68) | 2.14 (34) |

- **For the engine: the frame from the song's place, not a pace.** No whole number of refreshes fits, and inside a pattern the song speeds up too: one speed
  a pattern is as much as 110 ms (0.3 beat, K3) off the beat. So: a table of 48 bytes, each bar's rows `L` (a bar is two beats; a row is one sub-tick,
  18.3 ms):
  K1 51 50 50 49 / K2 50 49 48 47 46 / K3 43 42 41 39 38 37 / K4 36 36 35 34 34 33 32 / K5 32 31 31 30 30 29 29 28 / K6 28 27 27 27 27 26 27 25 26 /
  K7 27 26 27 27 26 27 27 26 27. K1 has 40 rows before its first bar, and they march too, at the first bar's pace: for
  those `L` = 51, `r` = row + 11 and `B` = 94 (two beats before a whole round).
  `[fs_ord]` is the pattern, `[fs_row]` less one the row; `r` = rows since the bar began. Once an image, if the row is new: `q = r * 512 / L` (one `div`;
  256 is a beat), `B` = beats before this bar (two a bar). A run's frame = `(B * s + (q * s >> 8) + a) mod frames`, `s` and `a` as above. Steps come out unequal by a
  row, and every tooth is on its beat. After K7 the song begins again with 96 beats gone, a whole round of every run.
- **What it costs in colours:** 28 in an image at most by the gears and 29 by the clock, of a window's 48; on average 15 and 18, against 10 and 12 in the king's look now.
- **When:** the song is `king`, in its full dress (`[fs_fitn]` = 1, this bar's, not the one asked for), and no sting lies over it. So it begins with the song's first row
  and ends **at the bar line where the quiet dress begins, at once**: the tune stops there at full speed, with no last slow bar to go along with. The look leaves up to
  0.8 s before that, at SONGEND: the wheels stay with what is heard. A tilt, a lost ball, midnight, another song: at once, by the same test. A job's sting too: the wheels go
  at the look's pace under it, and are on the beat again at the pattern the song comes back in.
- **A held ball does not stop it; time running back does** (they run back at the look's pace), and so does the table stopped for its clip.
- **With no music:** the song's own seconds, `(300 - song_t) / 10`, a row 18.3 ms, a pattern 240 rows; there it ends with `song_t`.
- **One thing to know:** the king's look has the wheels at 80 ms a step now, faster than the song's first beat. With this the look's times are for the quiet dress only, and
  the song begins near the pace the tower had before it (`train` 92 ms after 112) and doubles.
- Checked on the page with its sound on: the picture is within 20 ms of the song's place, and never a step back (webcheck: stage; same, for the bars). `index.html?gears=still` is for trying only.

## 11. No wheel stands (the owner, 2026-12-24; VGA)

"Found two more still gears (behind the hanging 'rail' sign). Are those turnable?" They are. Pictures: esc/wheels/before-after.png, sign.gif.

- **What stood:** 27 wheels of the gear floor's three layers that lay across line 424, where its run `floor` begins, painted over each other. All are gone:
  the floor is its 193 that lie wholly below the line, and turn.
- **What is there now:** four more wheels on `train`, driven one by the next from the small wheel right of the great one: two of 20 teeth whose tops
  go by over the table's name, 16 left of the sign and 12 right of it, with arms. They mesh, at the one speed, are whole on both sides of line 424, and march with the
  rest to Mountain King, being on its run. No run, entry, start or count changed; of the colours only `floor`'s, fitted again.
- **Two that half stood:** the wheel under the junction had its arms still and dark between the rail's wires; they go round behind the timbers now. And the owl's
  great wheel had 39 pixels taken from it beside her head, by the window of her eyes.
- **The checks:** `whole()` asks for the arms too. `standing()`, beside it, stops the build when a wheel is drawn that neither turns nor is in `STANDS` with
  a reason, when more than half of what one sees of a lit floor wheel's teeth stands, and when `STANDS` names a wheel that is not there.
- **`STANDS`, four:** the two spares that lie on the apron by the dividers; and the wheel and pinion under the watch, geared to the bowl's rack: they turn when the machine
  brings a ball back (`well`). Not asked of the floor's lowest layer, at a tenth of a wheel's light: it is on `floor` like the others, but its colours barely
  differ, and it is a shape in the deep.
- **Weight:** none. The plate through ffpack.py, whole: 63,097 bytes, was 63,274; plane by plane 92,167, was 92,161.
- The CGA and the Hercules are as they were: outlines in the dark there.
