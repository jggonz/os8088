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
gain gave 41% NOP and 23% HLT with little between.

**The bug**: 13 places, one every `BUG_T` (0.5 s; half that in DEBUG). Struck, it
is off for `BUG_BACK` (3 s; half that in DEBUG) and begins again at place 0.

**Parts** (`earn`, `fit`, `relight`). `parts` is 0 to 9 and starts at 1; past 9 a
part is lost. Earned, with `PART(count now)`: every 8th chip 1, every
`BUG_PART`th bug (1) 1, the processor at MUL or JMP 1 and at HLT 2, every disk
read 1. A slot used at level c < 3 with parts > c pays c + 1 and fits
(`CARD(i)`); with fewer it is `NEEDPARTS`, whose argument is the slot in bits 0
to 3 and how many are missing in bits 4 to 7, and 500 points; at 3 it is
`CARDFULL`, 1,000, doubled from below. **The lit slot**, `lit`, is worked out only
when the parts or the cards change: the cheapest card the parts can buy, and
of two at one price the first of VIDEO, SOUND, DISK, TURBO, MEMORY; 7 when
nothing can be bought.

**The switch**: region under the outlane, `kickback` lit, ball going down: put at
(23, 517) with `KB_VY` 1280 / 1493 / 1792 up and `KB_VX` 20 / 23 / 28. The
drive's foot is a wedge that turns it out onto the table: in 59 games every
kicked ball reached a flipper or the bug.

**The drive**: the door is a patch (rubber; a hit is `DRIVESHUT`) until the first
DISK card, then gone. In the region behind it the ball is held 2.0 s, 3.5 s
for BOOT.

**Turbo**: Space, on a loose ball or on the bus. `turbo` changes the wind and
doubles the score; **it does not change the step.** Whoever calls `step` gives
a frame `steps_a_frame()`: 4, or 5. `heat` is unsigned: `HEAT_UP[level]` a
step up to `HEAT_MAX`, `HEAT_DN` a step down, scaled for 25, 32, 40 and 12 s
within 2%. Full, it trips and cannot be turned on until the bar is empty;
turned off early, it can be turned on at once.

**Tilt**: the base's. A tilted machine's bus and drive only lose the ball, so a
tilt ends the ball soon.

**The upper flipper lies on the memory board**, almost level, so there is no
under for a ball to be in. If a ball is there when it comes down and the pinch
test puts the ball back, `fside[2]` is forgotten: next step the ball counts as
over it and is lifted out.

**The flippers' range, `CAP_K1`,** is 85 / 99 / 119 for 640K (58 in Event Horizon):
a stroke near the hub may throw harder, or the upper flipper cannot reach
VIDEO from where the roof feeds it.

**Swings** (1,024ths): lower 162 (57 degrees), upper 220 (77), middle 190 (67).

## 5. Positions that moved from the play layout

World pixels and lines. "Up to about 20": the ones past that are in bold.

| what | was | is | why |
|---|---|---|---|
| upper flipper | (110,226)-(147,244) | (92,222)-(142,224.5) | from there and sloping 30 degrees it threw right of every slot but TURBO. Nearly level, 7 longer and with a wider swing it has all five |
| the roof | from (8,194), to the hub | from (8,206), over the hub | a slower roll is a wider window; ending over the hub, because a slow ball stuck against the hub's near side |
| the memory board | (100,234) (156,262) (156,338) | (85,227) (145,229) (156,244) **(156,296) (150,308)** | follows the flipper. 30 shorter, so the middle flipper reaches the chips, and its foot turns in, so a rising ball goes up the channel instead of dying on it |
| card dividers | r 3 | r 2 | more balls go in |
| TURBO's right wall | (168,128) | (168,120) (188,152) | the foot turns out: a duct. It gives TURBO a window and sends balls that rise in the channel back to the upper flipper |
| chips | pitch 17 | 18 | one patch for all 24 |
| the processor | x 241, lines 250-346 | x 229, lines 230-332 | the left flipper's shot; clear of the middle flipper |
| its mouth | 18 wide | a bell, 66 to 40 | 7 ms was the window; and glancing blows are what fill NOP to JMP |
| captive ball | 345 up to 272 | 316 up to 250 | in the bell's roof, half showing |
| the wind | from x 176, to line 232 | from x 160, to 250 | it covers the channel |
| middle flipper | (300,400)-(263,418) | **(300,378)**-(270,405) | three flippers were in one 200-line view; steeper, it throws flat enough for the chips |
| its guide | from (312,388) | **from (312,346)** | a ball down the lane bounced clean over the flipper (14 ms to act); now it rolls on (200 ms), and can be caught |
| the drive | mouth 386-426 | 364-436 | from 43 ms to 64 |
| its foot | a shelf | a wedge to (8,460) | the switch kicked the ball up into the shelf |
| speaker | (48,350) | (52,338) | the drive's top moved up |
| the bug's walk | 11 places, lines 372-402 | 13, round the lower display's right side | the quiet place |
| bottom flippers | hubs 110, 210 at 548 | 106, 214 at 553 | the three-in-a-view rule; 8 wider apart for a ball of about a minute |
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
  640K OK 64,000, VIDEO multiplies nothing. The score stops at 9,999,999.
- **The switch is relit by a new ball** as well as by the bug, as Event Horizon's.
- **Events added** to DESIGN 6: `ONBUS`'s and `NEEDPARTS`'s arguments as above, `ROOF` (onto the memory's roof), `RECALC` (its
  30,000), and `PANEL`, the inherited code's own, which the rules turn into
  `DRIVESHUT` or `FAN`. `BANK` is every 8th chip.
- **640K OK's memory count** is 256 + 16 x `found`; `kb` is the ball's, for the bonus.

## 7. Measured (`kchecks.txt`)

**Hard checks**: STUCK, TUNNEL and ESCAPE 0 in 35 hours of scripted play at 140
steps a second, 13.7 at 120 and 12.1 at 100. A ball lies still on each of the
four flippers held up, at each rate. Every hold is as long as its clip, at
each rate (BOOT's, and most of 640K OK's, staged: few games reach them). Every
gap passes a ball 20 across.

**The windows**, in ms, from a cradle, as `../sim/checks.py` (g) measures them. A step is
7 ms at 140, 8 at 120, 10 at 100.

| shot | from | 140 | 120 | 100 |
|---|---|---|---|---|
| VIDEO / SOUND / MEMORY / DISK / TURBO, singly | upper | 150 / 107 / 93 / 136 / 164 | 158 / 42 / 67 / 75 / 108 | 130 / 80 / 170 / 170 / 110 |
| any slot | upper | 164 | 158 | 170 |
| the chips | right | 129 | 125 | 160 |
| | middle | 57 | 58 | 60 |
| | left | 71 | 58 | 20 |
| the processor | middle | 179 | 133 | 170 |
| | left | 64 | 75 | 80 |
| the drive | right | 64 | 58 | 40 |
| the way back up | left | 86 | 58 | 100 |
| | right | 57 | 50 | 20 |
| the capacitors | left | 50 | 33 | 40 |

**A ball on the move gives less time**: off the inlane or the slide at 0 to 3
units a step the lower flippers' windows are mostly 14 to 50 ms, and the upper
flipper's single slots 50 to 164 off the roof. `kchecks.txt` has each feed.

**The play**, by one script on both tables, at 140 steps a second:

| | Event Horizon | 640K |
|---|---|---|
| nothing touched for over 1.5 s | 58% | 47% |
| waits of over 3 s for a flipper | 49% | 30% |
| between flipper touches, median | 2.54 s | 1.90 s |
| events a minute, flips apart | 36 | 58 |
| a ball, median | 113 s | 64 s |
| time by 100 lines, % | 6 10 14 25 33 13 | 18 21 11 17 22 11 |

The captive ball: NOP 30, ADD 18, MUL 23, JMP 15, HLT 14% of strikes.

**How soon**, in minutes: the middle of the games that got there, and how many
did. A game of the script's is 4.4 minutes. The middling player goes for a slot
it can afford 60 times in 100, the lit one; the other 20 times in 100.

| | middling | drops anywhere |
|---|---|---|
| VIDEO 1 | 0.1, 99% | 0.5, 92% |
| VIDEO 2 | 1.5, 93% | 1.8, 75% |
| VIDEO 3 | 2.9, 68% | 2.7, 58% |
| the drive open / the first program | 1.1, 95% / 1.5, 84% | 0.9, 92% / 1.4, 79% |
| every card at 1 | 1.7, 92% | 2.1, 73% |
| all fifteen | 5.0, 32% | 4.8, 31% |
| 640K OK | 4.8, 15% | 4.0, 17% |
| BOOT | 7.9, 8% | 7.4, 8% |
| cards fitted at the end, median | 13 | 12 |
| score, median | 414,000 | 342,000 |

Parts are earned by 3.8 bugs a minute, 1.1 disks, 0.7 strikes at MUL or better and
0.6 banks; about one a minute is lost with nine already in hand. A slot is used
10 times a minute, and 4.4 of those are short of parts. What was tried for the middling player, 160 games each:

| the bug: a part each | away | VIDEO 2 | VIDEO 3 | all fifteen | BOOT |
|---|---|---|---|---|---|
| 1 bug | 1 s | 1.5 | 2.4, 81% | 48% | 8% |
| **1 bug** | **3 s** | 1.6 | 3.0, 68% | 40% | 13% |
| 1 bug | 7 s | 1.7 | 3.0, 58% | 34% | 11% |
| 2 bugs | 1 s | 1.8 | 3.2, 57% | 26% | 6% |

(The shares move by about 8 in 100 from one set of games to another.)

## 8. What is weak

- **A third of the middling games never see 256 colours**. To let more see it, `BUG_BACK`
  1 s; to make all fifteen cards rarer, `BUG_PART` 2. One pulls against the other.
- **The bug earns most of the parts.** A part's worth of chips is eight of them.
- **At 120 and 100 steps a second the table is harder**: a median ball is 39 and
  36 s, SOUND's slot is 42 ms at 120, and the drive 40 and the left flipper's
  chips 20 at 100. All was tuned at 140 and scaled.
- **The middle flipper is little used**: 1.7 strokes a minute of 20. Its lane is fed
  from the capacitors, where 2% of play is spent. It hardly has the drive (14 ms).
- **The capacitors and the fan** are the least visited place for the same reason.
- **The upper left is now the busiest**: the upper flipper, a slot, the bus and
  back is a loop worth keeping, and 39% of play is above line 200.
- **The slide feeds the right flipper fast**; of slow balls down it, held, 4 of 7
  stay.
- The script's player flips at whatever comes. It says nothing about fun.
