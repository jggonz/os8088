# 640K: the model

What `ksim.py` does, in words and numbers, for whoever writes 640K's section of
[FLIPPER-SPEC](../../../FLIPPER-SPEC.md) and ports it to the 8088. `ksim.py`
is the reference; where this file and it differ, it is right. The rules it
carries out are [DESIGN.md](DESIGN.md)'s, and section 6 here lists every
place where that file left a choice and the model made one.

| file | what |
|---|---|
| `klayout.py` | every position, once: walls, props, paths. `layout()` is the numbers, `build()` the shapes the art draws |
| `ktable.py` | those shapes as signed distance fields -> `k640.table.json` + `.bin`, and `k640-collision.png` |
| `ksim.py` | `KSim(ffsim.Sim)`, `krules()`, `build_constants(rate, table)` |
| `ksim.js` | its port, over `../sim/ffsim.js` |
| `ktrace.py`, `ktrace.js` | make and check: 160,000 steps (two of 60,000 at 140 a second, 20,000 each at 120 and 100), 28 integers and the events after every step, identical. Between them every event of DESIGN 6 occurs; the recorder refuses if not |
| `kchecks.py` | the proof: writes `kchecks.txt` and `kcheck-*.png`. About three minutes on 4 cores |

[TUNING.md](TUNING.md) has the round that moved the hubs, the processor, the speaker and the tray (2026-12-24);
`ktune.py` and `ktune.js` are its bench, and play any layout about a hundred times faster than `kchecks.py`.

After moving anything in `klayout.py`: `ktable.py`, `kchecks.py`, then
`ktrace.py --find` (a trace's games are other games whenever a wall moves) and
`ktrace.py && node ktrace.js`.

## 1. Formats

Event Horizon's, unchanged (`../sim/ffsim.py`'s docstring, FLIPPER-SPEC 12.1):
true units, positions 16.8 (32 bits), velocities signed 8.8 a step, angles
1,024ths, normals 1.14, a byte a 2 x 2 cell, a region byte a 4 x 4 cell.

- **One level.** No `map1`. The table is 60,580 bytes: map 48,000, regions
  12,000, the door 420, a chip 160.
- **The 24 chips are one patch.** Their pitch is 9 cells by 8, so one chip's
  bytes serve all, at 24 places. `bank` in the JSON has the box they lie in
  and two small tables, `col` and `row`: for a cell of the box, the LAST
  column and row of chips that begin at or before it. A cell can lie in that
  column's chip and the one before it, and the same for rows. The lookup is
  only made inside the box (2% of a loose ball's steps).
- **State** is words, but for the positions, the score and `drops` (24 bits).
  Every word stays inside 16 bits and every product inside 32, asserted over
  a million steps (`kchecks.py integers`).

**Region ids are in the order the model tests them**, so one compare tells
which kind a region is:

| ids | kind | asked |
|---|---|---|
| 0 to 9 | nothing; sling, door, fan; inlane, outlane, slide, roof | only on the step the ball comes onto it |
| 10 to 13 | switch, drive, drain, bus: they take the ball | every step |
| 14 to 16 | processor, speaker, bug: a round body to test | every step |
| 20 to 24, 25 | a slot's gate; the rest of a slot | the forces, from 20 up |
| 26, 27 to 29 | the wind; a capacitor (the wind blows there too) | the forces |

## 2. A step

As `ffsim.Sim.step`, with these in its places. In brackets, the test in front.

1. **Flippers** (`flippers_move`; none off its rest and no key: return). Four,
   the base's stroke; one at rest with its key up is passed over.
2. **What goes on by itself** (the state is not `ST_FREEZE`): the captive ball
   (its height or speed not 0), the bug's clock, the bank's refill clock.
3. A loose ball: nudges, then `ball_step`. Any other state: `held`.
4. `krules`.

`ball_step`: forces (region id >= 20); drag, clamp; the inherited `move`, once
or in two halves; `chip_soft`; **the flippers of one band only**; the region;
a round body (id 14 to 16); clamp; the pinch test; what the region means.

- **Bands.** The boxes of the upper, the middle and the lower flippers do not
  share a line, so the ball's `y` picks one of three bands or none (`BAND_U`,
  `BAND_M`, `BAND_L`), and at most two flippers are tested. Leaving a band
  forgets every `fside`; the result is the same as testing all four.
- **What it costs a loose ball's step** (`kchecks.py integers`): 44% of steps
  are in a flipper's band, 18% have a flipper off its rest, 17% are in the
  slots' or the wind's forces, 12% in a round body's region, 2% in the
  bank's box, 2% carry an event. The rest pay the compares alone. No step has
  more map lookups than Event Horizon's, and FLIPPER-SPEC 12.5's skips all
  still hold.

**What is overridden, and why.** The inherited code is used as it is for `line`,
`region`, `dir64`, `emit`, `flipper_hit`, `bounce`, `move` and `clamp`.
`cell`, `flippers_move`, `serve`, `held`, `ball_step`, `step`, `snapshot` and
the constructor are 640K's own: the base's constructor needs a moon, a hole
and a plunger gate, its `flippers_move` counts to three and its `cell` walks
seven targets. `move` was kept by giving regions the names it reads:
`STANDUP1` is the drive's door, `STANDUP2` the fan, `BUMPER1..3` the
capacitors, `gate` 0 the door shut, `drops` the chips.

## 3. The states

| state | | leaves it |
|---|---|---|
| `ST_PLAY` 0 | a loose ball | |
| `ST_WAIT` 1 | at the keyboard | any flipper key or Space |
| `ST_CARRY` 2 | along a path | its last leg |
| `ST_DRAINED` 3 | lost: `SERVE_T` after a save; `BONUS_T` at a ball's end, a flipper key or Space cutting it after `BONUS_MIN` | `serve` |
| `ST_OVER` 4 | | |
| `ST_BUS` 5 | to and fro | a flipper key, or `BUS_TURNS` turns |
| `ST_DRIVE` 6 | in the drive | its hold: then `ST_CARRY` along `load` |
| `ST_FREEZE` 7 | stopped where it is, speed kept; bug, captive ball and refill stopped too | its hold |

**The play clocks** (program, save, heat) run only in `ST_PLAY`.

**`clip`** says which clip the hold is for, so the display need not work it out:
0 none, 1 post, 2 signal, 3 video, 4 disk, 5 halt, 6 memfull, 7 parity, 8 boot,
9 gameover. A hold is its clip's length, rounded up to a whole step. Two holds
asked for on one step (the 24th chip also fits a card): the longer stands.

## 4. The mechanisms, exactly

Constants at 140 / 120 / 100 steps a second. What is not listed is
`ffsim.build_constants(rate)`'s own; the constants 640K has no use for (the
hole, wormholes, ramp, plunger, spinners, moon) are taken out of `K`.

**Launch and load** are LEGS: `[steps, dx, dy]`, constant 8.8 deltas, the end of
each leg snapped to its point of the path (`launch`, `load` in the table).
Nothing is interpolated at run time. Launch is 1.33 s in 8 legs and ends ON
the bus at x 152 going left; load is 0.9 s in 3 and ends at x 24 going right.

**The bus.** x moves by `BUS_V` 219 / 256 / 307 a step (120 pixels a second)
between 24 and 152; at an end it turns and counts. A flipper key pressed, or
the 4th turn: the ball goes to the nearest slot (halfway points at +16
pixels) at line 44 with `DROP_V` 110 / 128 / 154 down, `OFFBUS` and `SLOT(i)`.
A loose ball whose region is the bus (anything above line 38) is taken: left
if it is right of x 88, else right. `ONBUS`'s argument is 1 for such a ball
and pays; a launch or a load is 0.

**The slots.** A ball coming onto a gate (lines 76 to 84) going up:
`SLOT(8 + i)`. In a slot a rising ball has a quarter of gravity (`G_LANE`
1 / 1 / 2): one that reaches the card reaches the bus.

**The wind**: `vx -= WIND` 2 / 3 / 4 a step in the region, `WIND_T` 3 / 4 / 6 in
Turbo.

**Kickers**: capacitor `BUMP_V` 700 / 817 / 980; sling, the base's; speaker
`SPK_V` 840 / 980 / 1176, a disc of 17 + 8 tested in its region once a SOUND
card is in (flat, it is nothing); bug `BUG_V` 450 / 525 / 630, a disc of 10 + 8.

**The chips** are drop targets of the inherited `move`, and one more test after
each move: `hitdrop` names a chip still up, so it was touched without a
bounce, so it goes too. A target of the base's lets a resting ball lie on it;
these would have held a ball for ever.

**The captive ball** is a height `pch` over its rest and a speed `pcv` up.
A step: `pcv -= G`, add, stop dead at the top (79.2 units). At its highest,
once a strike, `PC(k)`: k counts how many fifths of the shaft it passed. It
lands with a quarter of its speed or none. The strike (`pc_hit`): inside 16
units of it, a bounce about the line between the two on the speed they meet
at, `E_PC` 64/256; the ball takes `PC_BALL` 208/256 of the blow; the part of
the blow along the shaft, times `PC_S` 128 / 110 / 91 and down 14 bits, is a
place in **`PC_LIFT`**, 13 speeds, and the captive ball gets that speed if it
has less. A table and not a gain, because the blows bunch at the soft end: a
gain gave 41% NOP and 23% HLT with little between. HLT is the last place alone.

**The bug**: 13 places, one every `BUG_T` (0.5 s; half that in DEBUG). Struck, it
is off for `BUG_BACK` (3 s; half that in DEBUG) and begins again at place 0.

**Parts** (`earn`, `fit`, `relight`). `parts` is 0 to 9 and starts at 0; past 9 a
part is lost. Earned, with `PART(count now)`: every 8th chip 1, every
`BUG_PART`th bug (1) 1, the processor at MUL or JMP 1 and at HLT 2, every disk
read 1. A slot used at level c < 3 with parts > c pays c + 1 and fits
(`CARD(i)`); with fewer it is `NEEDPARTS`, whose argument is the slot in bits 0
to 3 and how many are missing in bits 4 to 7, and 500 points; at 3 it is
`CARDFULL`, 1,000, doubled from below. **The lit slot**, `lit`, is worked out only
when the parts or the cards change: the cheapest card the parts can buy, and
of two at one price the first of VIDEO, SOUND, DISK, TURBO, MEMORY; 7 when
nothing can be bought, which is how a game begins. So the first drop can only be
`NEEDPARTS` with 1 missing: 500 points and the lesson, "a part is earned below".

**The way down the middle.** The bus's drops and what falls between the memory board and the
processor come out at the bottom flippers. Two things keep that fair: the gap there is 19 for a
ball of 16, as Event Horizon's, and the processor stands far enough to the right (x 240) that most of
those balls land on a flipper. For three days the package's lower left corner was drawn out into the
channel instead, a lip; the owner kept losing balls that came back off it (TUNING.md).

**The loading tray** is a solid shelf under the left of the bank, (56,338) down to (34,348).
What falls off the chips rolls left down it into the drive.

**The switch**: region under the outlane, `kickback` lit, ball going down: put at
(23, 517) with `KB_VY` 1280 / 1493 / 1792 up and `KB_VX` 20 / 23 / 28. The
drive's foot is a wedge that turns it out onto the table: in 59 games every
kicked ball reached a flipper or the bug.

**The drive**: the door is a patch (rubber; a hit is `DRIVESHUT`) until the first
DISK card, then gone. **The drive has no roof**: over the door's head is only a post,
and a ball that comes off the tray falls in whether the door is shut or not. In the
region behind the door the ball is held 2.0 s, 3.5 s for BOOT. A read before the
first DISK card gives its part and 3,000, and runs a program if eight chips have lit
the drive; so the drive's lamp shows `dlit`, whatever `gate` is.

**Turbo**: Space, on a loose ball or on the bus. `turbo` changes the wind and
doubles the score; **it does not change the step.** Whoever calls `step` gives
a frame `steps_a_frame()`: 4, or 5. `heat` is unsigned: `HEAT_UP[level]` a
step up to `HEAT_MAX`, `HEAT_DN` a step down, scaled for 12, 16, 20 and 12 s
within 2%. Full, it trips and cannot be turned on until the bar is empty;
turned off early, it can be turned on at once.
**While it is tripped every shot pays a quarter** (rounded down, after the program's and
BOOT's factors; the ball's bonus is whole) and it cools by `HOT_DN[level]`, 30, 38 or
46 s: the owner's, so that Turbo pays and overheating costs a little. By the scripted
player over 110 games, its shots' points against the same shots with no Turbo: turned
off at 88% x1.66, left to trip every time x0.93 (x1.51 and x0.95 with the bonus).

**Tilt**: the base's. A tilted machine's bus and drive only lose the ball, so a
tilt ends the ball soon. The bank fills again when the last chip goes in a tilt,
as it does without one; nothing is earned.

**The upper flipper lies on the memory board**, so there is no
under for a ball to be in. If a ball is there when it comes down and the pinch
test puts the ball back, `fside[2]` is forgotten: next step the ball counts as
over it and is lifted out.

**The flippers' range, `CAP_K1`,** is 85 / 99 / 119 for 640K (58 in Event Horizon):
a stroke near the hub may throw harder, or the upper flipper cannot reach
VIDEO from where the roof feeds it.

**Swings** (1,024ths): lower 162 (57 degrees), upper 268 (94), middle 190 (67).

## 5. Positions that moved from the play layout

World pixels and lines. "Up to about 20": the ones past that are in bold.

| what | was | is | why |
|---|---|---|---|
| upper flipper | (110,226)-(147,244) | **(85,227)**-(127,249) | with its swing at 57 degrees it threw right of every slot but TURBO. 7 longer and with a swing of 94 it has all five. It was nearly level for a time, and a ball took 1.4 s to roll off it |
| the roof | from (8,194), to the hub | from **(8,208.3)** by (54,217.9), over the hub | steep, then easy, so that a dropped ball does not bounce over the flipper; ending over the hub, because a slow ball stuck against the hub's near side |
| the memory board | (100,234) (156,262) (156,338) | (78,232) (130,253.5) (156,266) **(156,298) (152,306)** | follows the flipper. 30 shorter, so the middle flipper reaches the chips, and its foot turns in, so a rising ball goes up the channel instead of dying on it; 2 lower on 2026-12-24, which turns a falling ball a little more |
| card dividers | r 3, feet at 128 | r 2, feet at 128 106 108 130 | more balls go in; where each foot is decides which slot has how wide a window |
| TURBO's right wall | (168,128) | (168,120) (188,152) | the foot turns out: a duct. It gives TURBO a window and sends balls that rise in the channel back to the upper flipper |
| chips | pitch 17 | 18 | one patch for all 24 |
| the processor | x 241, lines 250-346 | x 240, lines 230-328 | the left flipper's shot; clear of the middle flipper. It was at 231, with its lower left corner drawn out to (184.5,331.5) because a ball that left the upper flipper fell dead centre; at 240 those balls land on a flipper and the lip is gone. At 237 and 243 one of the bus's drops falls too straight |
| its mouth | 18 wide | a bell, 66 to 40 | 7 ms was the window; and glancing blows are what fill NOP to JMP |
| captive ball | 345 up to 272 | 316 up to 250 | in the bell's roof, half showing |
| the wind | from x 176, to line 232 | from x 160, to 250 | it covers the channel |
| middle flipper | (300,400)-(263,418) | **(300,378)**-(270,405) | three flippers were in one 200-line view; steeper, it throws flat enough for the chips |
| its guide | from (312,388) | **from (312,346)** | a ball down the lane bounced clean over the flipper (14 ms to act); now it rolls on (200 ms), and can be caught |
| the left lane's post | from line 474 | from line **466** | the ball let go over VIDEO or TURBO and left alone was in that lane every time (a drop is always the same drop): the owner's report. 95 of 100 balls the scripted player lost went there on the VGA, 36 now; the drive is read as often within a fifth, balls are as long. At 462 a ball can lie still between the post and the drive's foot |
| the drive | mouth 386-426, a roof | 366-434, open above, a post at (40,364) | from 43 ms to 71, and the tray feeds it |
| the loading tray | none | (56,338)-(34,348) | reads were 1.2 a minute, a third of them off the bug. 10 shorter than it was: from the right flipper's side it stood before the chips |
| its foot | a shelf | a wedge to (8,460) | the switch kicked the ball up into the shelf |
| speaker | (48,350), radius 17 | **(103,356)**, 12 | the tray has its place; here it throws what falls down the middle back at the chips. At (108,350), 15, it left the ball two ways in of 25 for its 16 |
| the bug's walk | 11 places, lines 372-402 | 13, round the lower display's right side | the quiet place |
| bottom flippers | hubs 110, 210 at 548 | 110, 210 at 553 | the three-in-a-view rule. They were 8 wider apart, for a ball of about a minute, and that was the hole the owner died in: 27 between the tips. 19 now, Event Horizon's |
| lane, sling, slide, switch | | about 5 down; the lane's top 18 down | they go with the flippers; the lane's top for room under the drive |
| the launch's end | (300,24) | (152,24) | the player chooses 1.3 s after the key, not 2.5 |

The displays did not move: (176,54) and (96,412).

## 6. Choices DESIGN.md left open

- **The drive is lit** by a DISK card and by every 8 chips; at DISK 3 always. A
  disk read while it is dark, or while a program runs, scores and loads only.
- **A program has "run" when its 25 s are up.** One lost with the ball does not
  count for BOOT, and the next disk is the next program all the same.
- **A VIDEO card holds the ball for its clip however it is fitted**: dropped in,
  at the slot's top; shot from below, on the bus, whose keys are dead for the
  1.5 s.
- **DISK comes third of the lit cards at one price**, so that the first program is
  not late. MEMORY, which only shows at a ball's end, is last.
- **In RECALC every slot pays 5,000** (double from below), parts or no parts, and
  counts for the three; a card is still only fitted if it is paid for.
- **Points** DESIGN does not give: capacitor 100, chip 500, sling 10, fan 50, shut
  door 100, a slot shot reaching the bus 1,000, processor 100 / 500 / 2,000 /
  8,000 / 20,000, speaker 300 / 600 / 900 by SOUND card, disk 3,000, bug 2,500
  (DEBUG: 10,000, then 2,000 more each), inlane and slide 100, outlane 500,
  640K OK 64,000, VIDEO multiplies nothing. The score stops at 9,999,999, a bonus with it.
- **The switch is relit by a new ball** as well as by the bug, as Event Horizon's.
- **Events added** to DESIGN 6: `ONBUS`'s and `NEEDPARTS`'s arguments as above, `ROOF` (onto the memory's roof), `RECALC` (its
  30,000), and `PANEL`, the inherited code's own, which the rules turn into
  `DRIVESHUT` or `FAN`. `BANK` is every 8th chip.
- **640K OK's memory count** is 256 + 16 x `found`; `kb` is the ball's, for the bonus.

## 7. Measured (`kchecks.txt`)

**Hard checks**: STUCK, TUNNEL and ESCAPE 0 in 98.0 hours of scripted play at 140
steps a second, 63.1 at 120 and 38.7 at 100. A ball lies still on each of the
four flippers held up, at each rate. Every hold is as long as its clip, at
each rate (BOOT's, and most of 640K OK's, staged: few games reach them). Every
gap passes a ball 20 across.

**The windows**, in ms, from a cradle, as `../sim/checks.py` (g) measures them. A step is
7 ms at 140, 8 at 120, 10 at 100.

| shot | from | 140 | 120 | 100 |
|---|---|---|---|---|
| VIDEO / SOUND / MEMORY / DISK / TURBO, singly | upper | 71 / 64 / 57 / 57 / 79 | 58 / 58 / 67 / 58 / 75 | 40 / 40 / 50 / 60 / 80 |
| any slot | upper | 79 | 75 | 80 |
| the chips | right | 129 | 75 | 120 |
| | middle | 64 | 75 | 70 |
| | left | 36 | 75 | 10 |
| the processor | middle | 164 | 167 | 320 |
| | left | 29 | 67 | 70 |
| the drive | right | 64 | 67 | 50 |
| the way back up | left | 43 | 75 | 60 |
| | right | 36 | 83 | 10 |
| the capacitors | left | 71 | 50 | 70 |

**A ball on the move gives less time**: off the inlane or the slide at 0 to 3
units a step the lower flippers' windows are mostly 14 to 50 ms, and the upper
flipper's single slots 29 to 86 off the roof. `kchecks.txt` has each feed.

**The roll-off**, by Event Horizon's own measure (0.58 s there): the upper flipper
0.65 / 0.68 / 0.71 s at 140 / 120 / 100 (it was 1.42 / 1.45 / 1.39), the middle one
0.53 / 0.55 / 0.57, the bottom pair 0.58 / 0.61 / 0.67. From the far end of the
roof to off the flipper is 1.9 s, and was 2.0.

**The drive and the chips**: 1.6 reads and 3.9 chips a minute of play by the script, 1.9 and 4.4 by a
player who loses nothing that can be saved (`ktune.js`). Of every flip there is, 31% of the right flipper's
reach the chips and 21% of the middle's; before the round of 2026-12-24 it was 28 and 13.

**The drop.** The five balls the bus can let go always fall the same way. Left alone,
three of the five used to come down between the bottom flippers with 0 to 43 ms in
which a key could save them. Now the shortest is 514 / 750 / 480 ms at 140 / 120 / 100
(MEMORY's). In scripted play, balls down the channel:

| | at first | with the lip | now | Event Horizon, past line 400 (its worst column) |
|---|---|---|---|---|
| no key saves it for 60 ms, 140 / 120 / 100 | 9.1 / 8.1 / 14.1% | 0.9 / 0.5 / 2.0% | 1.1 / 1.1 / 1.9% | 0% (0%) |
| meets no bottom flipper, hands off | 18 / 32 / 25% | 7 / 4 / 9% | 6 / 8 / 9% | 6% (17%) |
| speed at the flippers, units a second | 485 / 488 / 479 | 396 / 393 / 408 | 445 / 430 / 456 | 328 (327) |
| of the balls lost, straight from there | 17 of 94, 33 of 108, 28 of 108 | 1 of 75, 0 of 56, 0 of 88 | 0 of 35, 1 of 46, 2 of 62 | |

The first line's last two are of 4,500 and 6,500 balls a rate, which is what the check asks; of 500 it moves by a point.

**Sent up and straight back** (`kchecks.py up`), the owner's report: of a bottom flipper's shots that go up, 3.1% of the
left's and 4.3% of the right's come straight down between the flippers. It was 5.1 and 8.9; Event Horizon's are 3.1 and 3.7.
A player who loses nothing that can be saved loses 0.04 / 0.07 / 0.18 balls a minute down the middle, and lost
0.13 / 0.18 / 0.25; on Event Horizon 0.04 / 0.04 / 0.09.

**The play**, by one script on both tables, at 140 steps a second:

| | Event Horizon | 640K |
|---|---|---|
| nothing touched for over 1.5 s | 58% | 51% |
| waits of over 3 s for a flipper | 49% | 37% |
| between flipper touches, median | 2.55 s | 2.08 s |
| events a minute, flips apart | 37 | 53 |
| a ball, median | 125 s | 183 s |
| time by 100 lines, % | 6 10 14 25 33 13 | 16 15 13 19 24 12 |

At 120 and 100 steps a second the script's ball is 179 and 114 s. It was 88, 104 and 60 before the hubs moved in.

The captive ball: NOP 43, ADD 9, MUL 18, JMP 22, HLT 9% of strikes, 2.0 a minute.

**How soon**, in minutes: the middle of the games that got there, and how many
did. A game of the script's is 13 minutes. The middling player goes for a slot
it can afford 60 times in 100, the lit one; the other 20 times in 100.

| | middling | drops anywhere |
|---|---|---|
| VIDEO 1 | 0.9, 100% | 1.3, 100% |
| VIDEO 2 | 1.9, 98% | 2.3, 96% |
| VIDEO 3 | 3.4, 92% | 4.0, 94% |
| the drive open / the first program | 1.5, 98% / 2.0, 98% | 1.7, 96% / 1.9, 100% |
| every card at 1 | 2.0, 98% | 2.3, 96% |
| all fifteen | 5.0, 89% | 5.3, 88% |
| 640K OK | 8.9, 39% | 8.6, 46% |
| BOOT | 7.5, 68% | 8.1, 67% |
| cards fitted at the end, median | 15 | |
| score, median | 1,381,000 | 1,605,000 |

The minutes are what a game begun with no parts gives, and the hubs did not change them: the pace is as it was, a game
only goes on longer. The owner, 2026-12-24: "It makes it easier for humans (and the bot), but that is ok; we are here
for fun, not to earn quarters at an arcade."

## 8. What is weak

- **The processor is struck half as often as with the wire** (2.0 a minute, not 4.0): that
  wire fed the middle flipper. HALT comes in 82% of games. If HLT should come
  sooner, `PC_LIFT`'s last places are the lever.
- **The way down the channel is a fine balance.** A pixel of the processor or the board's foot moves where the
  bus's drops come down. After any change there run `kchecks.py drop up`, and look at the ball's
  length at all three rates, not only at the hard counts.
- **The score is over DESIGN's 100,000 to 500,000** for this script, by the same cause.
- **All fifteen cards come in 89% of the script's games.** `BUG_PART` 2 makes them rarer
  and VIDEO 3 later.
- **The upper flipper's shots are harder than they were**: about 60 ms a slot from a
  cradle, not 100 to 160, which is what the quicker roll costs. At 100 steps a
  second VIDEO and SOUND have four steps, 40 ms. The script makes 3.6 slots a minute from
  below, and made 4.2.
- **The left flipper has little of the memory** (36 ms at 140) or the processor (29): the right one and the middle one
  have the first, the middle one the second. At 100 the left's chips and the right's way up are one step wide.
- **The tray keeps shots off the left chips from below**: those go to a ball from the roof of the bank,
  off the speaker, or up past the tray's lip.
- **A slot's window moves with half a line of the roof.** The numbers in `klayout.py`
  were searched for, not drawn: after any change up there, run `kchecks.py shots`.
- The middle flipper hardly has the drive (14 ms).
- **The capacitors and the fan** are the least visited place.
- **The slide feeds the right flipper fast**; of slow balls down it, held, 4 of 7
  stay.
- The script's player flips at whatever comes. It says nothing about fun.
