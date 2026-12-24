# 640K: the tuning round of 2026-12-24

**Taken, by the owner, having played them: A2 + B + C.** They are the table now:
`klayout.py`, and [MODEL.md](MODEL.md) 5 has each number and its reason.

> I think A2/B/C, yes. It makes it easier for humans (and the bot), but that is
> ok; we are here for fun, not to earn quarters at an arcade. B ends up just
> looking better; and it doesn't reintroduce the "falls straight to their death"
> issue we had before. With the 19px gap, I can save *almost* any ball, which
> feels fair.

**Not taken:** A (the gap only half closed; A2 is the whole of it), D (a pointing
stick under the gap) and E (RETRY, a rule). This file is the record of the round:
"now" and "as it is" in it mean the table before.

They were played on one page with a switch for each. It and what built it are in
the repository's history: commit 66a1e13c1, `k640-tuning.html`.

What the owner reported: a ball sent up hits the lip, comes straight back down
and goes between the flippers; the hole looks wider than Event Horizon's; the
memory is hard to get into past the speaker.

## 1. What was measured

`ktune.js` plays a table by script and follows every ball a bottom flipper
sends up. From the last thing it struck, it asks for how long in one run a key
would save it. Two players:

- **the script** is `kchecks.py`'s: it flips when a ball is over a flipper and
  knows nothing of shots;
- **the careful player** works out every moment that saves the ball, takes one,
  and is out by about 15 ms. **What it loses, the table lost.**

And a sweep that plays no game: 64 ways to bring the ball to each bottom
flipper, a flip at every step, about 5,000 shots a flipper.

| | 640K as it is | Event Horizon |
|---|---|---|
| the opening between the resting bottom flippers, for a ball of 16 | 27.2 | 19.2 |
| the sweep: comes straight down between them, of the left flipper's shots and the right's | 5.1%, 8.9% | 3.1%, 3.7% |
| the sweep: a key saves it for under 150 ms, or never | 2.8%, 0.9% | 0.7%, 0.3% |
| the careful player's balls lost in the middle, a minute, at 140 / 120 / 100 steps a second | 0.13 / 0.18 / 0.25 | 0.04 / 0.04 / 0.09 |

**So the owner is right.** The hole is 8 wider, and a player who misses nothing
loses three to five times as many balls down the middle as on Event Horizon,
where it loses them in the outlanes.

**What sends the ball back.** Of 1,000 balls the script sends up, the lip (the
processor's drawn out corner) brings back 76. Only the bug brings back as many.
But only 6 of those 76 go straight through the gap. The bug sends 14 through,
a ball that struck nothing 9, the tray 9, the memory chips 8. So the lip is
what one sees, and **the width of the gap is what loses the ball**. The board's
foot sends 4 and TURBO's duct under 1.

A third of the balls the script loses in the middle are such balls: sent up,
and lost on the way back with no flipper between.

`python3 kchecks.py up` prints these figures for the table, beside Event
Horizon's, and fails if the sweep gets worse than A2+B+C's.

## 2. The changes

| | what | |
|---|---|---|
| **A** | bottom flippers 2 nearer each side: 23.2 between them | half way |
| **A2** | 4 nearer each side: 19.2 | Event Horizon's own; not with A |
| **B** | the processor 9 to the right, and the lip gone; the memory board's foot 2 lines lower | |
| **C** | the loading tray 10 shorter; the speaker 12 in radius, not 15, and 5 left and 6 lines down | |
| **D** | a red rubber pointing stick on the keyboard, under the middle of the gap | an extra |
| **E** | RETRY: a ball that falls between the flippers and touches neither is served again, once a ball | an extra, and **a rule, not a layout** |

![A and A2](tuning/a.png)
![B](tuning/b.png)
![C](tuning/c.png)
![D](tuning/d.png)

### The figures

One figure is all three rates together; three are 140 / 120 / 100.

| | straight down, the sweep: left / right % | the script: a ball, median s | it loses a minute | the careful player loses a minute | falls down the channel no key saves, % (limit 2.5) | shortest bus drop, ms |
|---|---|---|---|---|---|---|
| now | 5.1 / 8.9 | 90 / 108 / 61 | 0.48 | 0.20 (0.14 / 0.18 / 0.27) | 0.9 / 0.5 / 2.0 | 457 / 450 / 260 |
| A | 4.2 / 5.7 | 151 / 170 / 137 | 0.25 | 0.09 (0.05 / 0.06 / 0.15) | 0.9 / 0.5 / 0.7 | 471 / 483 / 400 |
| A2 | 2.5 / 3.1 | 308 / 265 / 164 | 0.17 | 0.05 (0.01 / 0.04 / 0.10) | 0.5 / 0.4 / 0.6 | 671 / 583 / 440 |
| B | 5.3 / 9.3 | 67 / 63 / 41 | 0.75 | 0.35 (0.26 / 0.19 / 0.60) | 3.2 / 4.0 / 4.6 | 371 / 600 / 240 |
| C | 5.3 / 10.8 | 66 / 83 / 66 | 0.52 | 0.16 (0.13 / 0.16 / 0.19) | 2.8 / 2.7 / 1.8 | 457 / 450 / 260 |
| D | 3.1 / 6.8 | 92 / 136 / 71 | 0.43 | 0.12 (0.09 / 0.09 / 0.18) | 0.7 / 0.2 / 1.0 | 457 / 450 / 260 |
| E | 5.1 / 8.9 | 85 / 110 / 63 | 0.47 | 0.20 (0.14 / 0.20 / 0.26) | 0.9 / 0.5 / 2.0 | 457 / 450 / 260 |
| A+B | 4.2 / 5.9 | 104 / 119 / 88 | 0.43 | 0.14 (0.09 / 0.11 / 0.22) | 2.5 / 2.8 / 2.6 | 500 / 633 / 460 |
| A+C | 4.2 / 7.6 | 119 / 120 / 92 | 0.34 | 0.11 (0.08 / 0.12 / 0.12) | 3.1 / 2.1 / 1.2 | 471 / 483 / 400 |
| A2+B | 3.0 / 3.1 | 218 / 223 / 103 | 0.24 | 0.08 (0.03 / 0.07 / 0.14) | 1.1 / 1.0 / 2.2 | 514 / 750 / 480 |
| A2+C | 2.6 / 4.4 | 207 / 250 / 175 | 0.18 | 0.05 (0.02 / 0.03 / 0.10) | 1.5 / 2.2 / 0.8 | 671 / 583 / 440 |
| A+B+C | 4.2 / 7.7 | 94 / 91 / 81 | 0.47 | 0.14 (0.11 / 0.11 / 0.20) | 3.3 / 3.2 / 2.6 | 500 / 633 / 460 |
| **A2+B+C** | 3.1 / 4.3 | 174 / 212 / 108 | 0.28 | 0.10 (0.04 / 0.07 / 0.18) | 1.1 / 1.1 / 1.9 | 514 / 750 / 480 |
| A2+B+D | 1.8 / 2.4 | 214 / 215 / 103 | 0.25 | 0.06 (0.02 / 0.05 / 0.11) | 0.7 / 0.5 / 0.8 | 886 / 933 / 580 |
| A2+B+C+D | 1.8 / 3.4 | 176 / 217 / 103 | 0.28 | 0.06 (0.02 / 0.03 / 0.12) | - | 886 / 933 / 580 |
| A2+B+C+E | 3.1 / 4.3 | 174 / 198 / 108 | 0.28 | 0.09 (0.04 / 0.07 / 0.18) | 1.1 / 1.1 / 1.9 | 514 / 750 / 480 |
| Event Horizon | 3.1 / 3.7 | 125 / 55 / 121 | 0.51 | 0.24 (0.22 / 0.22 / 0.30) | - | - |

What a minute of play has, the script and the careful player, and what the shots reach:

| | disks read | chips | processor struck | slots from below | speaker | capacitors | of the right flipper's flips, reach the chips | the middle's |
|---|---|---|---|---|---|---|---|---|
| now | 1.3 / 1.9 | 3.9 / 3.7 | 2.2 / 2.6 | 3.4 / 3.3 | 4.3 / 4.9 | 2.6 / 2.9 | 28% | 13% |
| A | 1.7 / 2.1 | 4.5 / 3.8 | 2.2 / 2.4 | 3.2 / 3.4 | 4.8 / 4.9 | 2.6 / 2.9 | 27% | 13% |
| A2 | 1.5 / 2.0 | 4.2 / 3.5 | 2.2 / 2.4 | 3.2 / 3.4 | 4.8 / 4.8 | 2.5 / 2.8 | 27% | 13% |
| B | 1.3 / 1.8 | 4.4 / 4.2 | 2.1 / 2.1 | 3.9 / 4.0 | 2.6 / 3.0 | 3.3 / 3.5 | 26% | 19% |
| C | 1.3 / 1.9 | 4.2 / 4.1 | 2.2 / 2.3 | 3.1 / 3.5 | 3.5 / 4.3 | 2.6 / 2.9 | 35% | 15% |
| D | 1.3 / 2.0 | 3.8 / 3.6 | 2.3 / 2.6 | 3.3 / 3.3 | 4.3 / 5.0 | 2.6 / 2.8 | 28% | 13% |
| A+B | 1.5 / 2.0 | 4.5 / 4.0 | 2.1 / 2.2 | 3.7 / 3.8 | 2.8 / 3.3 | 3.2 / 3.6 | 25% | 19% |
| A+C | 1.4 / 2.1 | 4.5 / 4.2 | 2.2 / 2.3 | 3.0 / 3.3 | 3.9 / 4.4 | 2.7 / 2.8 | 32% | 15% |
| A2+B | 1.6 / 1.9 | 4.4 / 3.6 | 2.1 / 2.2 | 3.6 / 4.0 | 3.4 / 3.4 | 3.0 / 3.6 | 25% | 19% |
| A2+C | 1.5 / 2.1 | 4.4 / 4.0 | 2.2 / 2.2 | 3.1 / 3.3 | 4.2 / 4.4 | 2.4 / 2.7 | 33% | 15% |
| A+B+C | 1.4 / 2.0 | 4.8 / 4.4 | 2.1 / 2.2 | 3.7 / 3.9 | 2.3 / 2.8 | 3.0 / 3.3 | 31% | 21% |
| **A2+B+C** | 1.5 / 1.9 | 4.6 / 4.4 | 2.1 / 2.2 | 3.6 / 3.8 | 2.8 / 2.9 | 2.9 / 3.6 | 31% | 21% |
| A2+B+D | 1.6 / 1.9 | 4.4 / 3.7 | 2.1 / 2.3 | 3.6 / 3.9 | 3.4 / 3.5 | 2.9 / 3.5 | 25% | 19% |
| A2+B+C+D | 1.5 / 1.9 | 4.7 / 4.5 | 2.1 / 2.1 | 3.5 / 3.8 | 2.8 / 3.0 | 2.9 / 3.4 | 31% | 21% |

**How far to trust them.** Each line is 60 to 120 games a rate. The careful
player's losses are good to about 15%, the script's to about 10%. The script
flips at whatever comes: it says nothing about fun, and its long balls are not
a person's. The careful player is better than any person. Compare the lines
with each other, and do not read one as a forecast. At 120 Event Horizon's
script is caught in one repeating shot, so its 55 s is not that table's.

In 930 hours of this no ball stood still or went through a wall, and no
ball let go from the bus and left alone ends in the left lane.

The limit on falls was 2.0% of some 460 balls. Counted over 4,400 the table as it
is has 2.05% at 100, so `kchecks.py` now counts that many and the limit is 2.5.

## 3. One by one

**A and A2 do what was asked.** They are the only change that does it alone.
The careful player's losses go from 0.20 a minute to 0.09 (A) and 0.05 (A2);
A2's sweep is Event Horizon's.

- **Hubs moved in, not longer flippers.** Both were tried at the same opening,
  and save as many balls. But longer ones let more of the left flipper's shots
  through (4.1% against 2.5%), and on a CGA their pictures run into the ball
  save's light. Moved hubs are the same sprites: no byte, no clock.
- The left flipper reaches the chips a little less (12% of flips, not 14); the
  other shots are as they were. The inlane and the slide's end follow.
- Risk: the table gets easier. With A2 alone the script's ball is 308 s at 140,
  and the lip still throws balls back, only now a flipper reaches them.

**B alone is a bad idea; with A2 it is a good one.** The lip was there because
balls from the top died in the middle. Take it off and leave the processor
where it is, and the script's ball is 31 s. With the processor 9 to the right
the bus's drops can be saved again. But alone it loses half as many balls again
(0.75 a minute, not 0.48), and 3 to 5% of the balls down the channel
cannot be saved, where the limit is 2.5%. A (half way) does not mend that: 2.5 to
2.8%. A2 does: 1.1, 1.1 and 1.9% at 140, 120 and 100, against 0.9, 0.5 and 2.0
today. What it buys then:

- nothing comes back off the lip, because there is none;
- the middle flipper gets under where it stood: 19% of its flips reach the
  chips, not 13%, and 14% of the left flipper's the capacitors, not 5%;
- the captive ball is struck about as often, so no flipper had to move and the
  processor did not have to go up;
- the ball is not as long as with A2 alone.

What it costs: the left flipper's own shots at the chips and the processor are
harder (section 4). Nine is not a round guess: at 6 and 12 one of the bus's
drops falls too straight, at 8 the balls down the channel are over the limit.
Moving the processor with its lip on did nothing for the complaint.

**C works, and has a price.** 35% of the right flipper's flips reach the chips,
not 28%, and 15% of the middle's, not 13. The drive is read as often. The
tray's length is most of it.

- The bigger speaker turned some falling balls away from the gap. With C alone
  2.8% of the balls down the channel cannot be saved, over the limit, so C wants
  A2 beside it.
- The speaker is struck less, 3.5 a minute and not 4.3; with B 2.8.

**D is worth a try, no more.** A ball straight down the middle strikes the stick
and may bounce back over the flippers. Alone it cuts the left flipper's hopeless
returns from 2.8% to 0.8%; with A2+B+C the careful player's losses from 0.10 to
0.06. The script hardly notices. It parts the words on the bar.

**E is not needed beside A2.** On the table as it is it saves one lost ball in
five, and a ball lasts a tenth to two fifths longer. With A2+B+C it saved two
balls in 600. It is the only one that needs code, and the model and the
assembly have not got it: it is laid over the model for the page alone.

## 4. Recommended: A2+B+C

![now, and A2+B+C](tuning/all.png)

| | now | A2+B+C |
|---|---|---|
| straight through, left and right | 5.1%, 8.9% | 3.1%, 4.3% |
| the careful player's losses in the middle, a minute | 0.13 / 0.18 / 0.25 | 0.04 / 0.07 / 0.18 |
| back off the lip, of 1,000 | 76 | 0 |
| flips that reach the chips: right, middle | 28%, 13% | 31%, 21% |
| the shortest bus drop, ms | 457 / 450 / 260 | 514 / 750 / 480 |
| the script's ball, median, s | 90 / 108 / 61 | 174 / 212 / 108 |

**The ball is nearly twice as long, and that is the price.** The middle is
nearly the only way to lose a ball here: there is one lane, and the bug relights
its switch. Close the middle to Event Horizon's width and the script outlasts
that table's 125 s at 140. Its score is three to four
times as high (1.4 million, not 385,000, in the middle game), and it fits all fifteen cards in 89 games of 100, not 58.

**The other candidate is A2+C, with the lip kept.** By the figures it is the
safest: the careful player loses 0.05 a minute, not 0.10. But the ball is longer
still (207 / 250 / 175 s), the lip goes on throwing balls back at the flippers,
and the middle flipper does not get its shot at the memory.

**If it plays too easy, A+C**, the gap half way: 119 / 120 / 92 s, near today's.
A little over the limit for falls at 140 (3.1%). **If only one is wanted, A2 or A.**

**The shots' windows**, ms from a cradle, at 140 / 120 / 100. The upper flipper's
are as they were.

| shot | from | now | A2+B+C |
|---|---|---|---|
| the chips | right | 107 / 75 / 100 | 129 / 75 / 120 |
| | middle | 50 / 50 / 50 | 64 / 75 / 70 |
| | left | 79 / 125 / 20 | **36 / 75 / 10** |
| the processor | middle | 207 / 142 / 170 | 164 / 167 / 320 |
| | left | 64 / 75 / 80 | **29 / 67 / 70** |
| the drive | right | 71 / 58 / 40 | 64 / 67 / 50 |
| the way back up | left | 64 / 25 / 50 | 43 / 75 / 60 |
| | right | 57 / 92 / 20 | 36 / 83 / 10 |
| the capacitors | left | 50 / 33 / 40 | 71 / 50 / 70 |

So the left flipper gives up some of the memory and the processor and gains the
capacitors, and the middle one is the flipper for both. At 100 steps a second
(a Hercules) the left's chips and the right's way up are one step wide.

All of `kchecks.py`'s hard checks pass on A2+B+C: nothing stuck, through a wall
or out in 200 hours, every gap 20 or more, no drop in the left lane.

### On the 8088

Built and run for A2+B+C:

| | now | A2+B+C |
|---|---|---|
| the 360KB disk, clusters of 354 | 317 | 317 |
| 640K's code, and the room in the engine's segment | 15,980 bytes | the same: not a line of it changed |
| flips on a VGA (86Box): late frames of 144, the clock in the mean | 0, 1.00 | 1, 1.00 |
| on a CGA (MartyPC) | 13, 0.98 | 11, 0.98 |
| on a Hercules (MartyPC) | 19, 0.97 | 12, 0.98 |

- The assembly and the model agree at every step: 60,000 on the VGA, 20,000 each
  on the CGA and the Hercules.
- Looked at on all three, top to bottom. Before and after, off the engine: VGA, CGA, Hercules.

![the engine on the three cards, before and after](tuning/engine.png)

- D is a wall, a picture and the bar's poses, so it would need no code either.

## 5. When they were taken

- The numbers went into `klayout.py`, and the picture and the map were compared,
  byte for byte, with those of the page the owner had played.
- Two things were moved after that, each by a pixel, because of where bytes begin
  on the CGA and the Hercules: the thermometer (its lamps stood off a whole byte)
  and the five words beside the shaft (their boxes met the captive ball's, which
  left rows of itself behind as it rose). `kprops.py` now refuses both.
- `ktune.py` and `ktune.js` stay, since `kchecks.py` measures with them. A layout
  tried by hand: `python3 ktune.py DIR '{"tray_r": 1.5}'`, then
  `node ktune.js DIR sweep`.

## 6. Tried and dropped

- **The processor moved with its lip**, by 4, 6 and 8: no fewer balls straight down.
- **The lip made lower:** more balls back off it (72 of 1,000 of the left's
  shots, not 49), as many lost. **Shorter or steeper:** no better.
- **Longer flippers**, section 3.
- **The speaker lowered at its full size:** half of what C does, and it stands on
  the DMA chip and the drive's panel.
