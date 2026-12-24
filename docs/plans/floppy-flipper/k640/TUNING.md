# 640K: a tuning round, on the side

**Nothing here is on the table.** `klayout.py`'s `TAKEN` is `"now"`. The owner
may take some of it, all of it or none.

**To play them:** [k640-tuning.html](k640-tuning.html). Every change is a
switch, and a switch starts a new game at once.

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

| the table as it is, at 140 / 120 / 100 steps a second | 640K | Event Horizon |
|---|---|---|
| the opening between the resting bottom flippers, for a ball of 16 | 27.2 | 19.2 |
| the sweep, all rates: comes straight down between them, left flipper's shots, right's | 5.1%, 8.9% | 3.1%, 3.7% |
| the sweep: no key saves it, or one does for under 150 ms | 2.8%, 0.9% | 0.7%, 0.3% |
| the careful player's balls lost in the middle, a minute | 0.13 / 0.18 / 0.27 | 0.06 / 0.05 / 0.05 |

**So the owner is right.** The hole is 8 wider, and a player who misses nothing
loses three to five times as many balls down the middle as on Event Horizon.
On that table such a player loses balls in the outlanes, not in the middle.

**What sends the ball back.** Of 1,000 balls the script sends up, the lip (the
processor's drawn out corner) brings back 76. Only the bug brings back as many.
But only 5 of those 76 go straight through the gap. The bug sends 14 through,
a ball that struck nothing 9, the memory chips 9, the tray 8. So the lip is
what one sees, and **the width of the gap is what loses the ball**. The board's
foot and TURBO's duct are small: 4 and under 1.

Of the balls the script loses, about 3 in 10 are such balls: sent up, and lost
on the way back with no flipper between.

`python3 kchecks.py up` prints these figures for the table as it stands, beside
Event Horizon's, and fails if the sweep gets worse than it is now.

## 2. The changes

| | what | |
|---|---|---|
| **A** | bottom flippers 2 nearer each side: 23.2 between them | half way |
| **A2** | 4 nearer each side: 19.2 | Event Horizon's own; not with A |
| **B** | the processor 8 to the right, and the lip gone | |
| **C** | the loading tray 10 shorter; the speaker 12 across the radius, not 15, and 5 left and 6 down | |
| **D** | a red rubber pointing stick on the keyboard, under the middle of the gap | an extra |
| **E** | RETRY: a ball that falls between the flippers and touches neither is served again, once a ball | an extra, and **a rule, not a layout** |

![A](tuning/a.png)
![B](tuning/b.png)
![C](tuning/c.png)
![D](tuning/d.png)

### The figures

All three rates together, unless three are given (140 / 120 / 100).

@@TABLE@@

**How far to trust them.** Each line is 60 to 160 games a rate; the careful
player's losses are good to about 15%, the script's to about 10%. The script
flips at whatever comes. It says nothing about fun, and its long balls are not
a person's. The careful player is better than any person. Compare the lines
with each other, and do not read one as a forecast. At 120 Event Horizon's script
is caught in one repeating shot, so that line's 55 s is not that table's.

No ball stood still, went through a wall or got out in 900 hours of this, and
no ball let go from the bus and left alone ends in the left lane.

## 3. One by one

**A and A2 do what was asked.** They are the only change that does it alone:
the sweep's straight falls halve or better, and the careful player's losses go
from 0.20 a minute to 0.09 (A) and 0.05 (A2), which is Event Horizon's.

- **Hubs moved in, not longer flippers.** Both were tried at the same opening.
  They save as many balls. Longer ones let more of the left flipper's shots
  through (4.1% against 2.5%), and on a CGA their pictures run into the ball
  save's light. Moved hubs are the same sprites: no byte, no clock.
- What it costs in shots: the left flipper reaches the chips a little less (12%
  of flips, not 14). The rest are as they were. The inlane and the slide's end
  follow by themselves.
- Risk: the table gets easier. With A2 alone the script's ball is 308 s at 140.

**B alone is a bad idea.** The lip was there because a third of the balls down
the channel died in the middle. Taken off with the processor where it is, the
script's ball falls to 31 s. With the processor 8 to the right it is no longer
needed: the five bus drops leave at least 400 ms to save them, more than now.
But by itself B loses a third more balls (0.65 a minute, not 0.48), because the
lip also turned good balls away from the gap. With A2 it costs almost nothing, and what it buys is real:

- nothing comes back off the lip, because there is none;
- the middle flipper gets under where it stood: its flips that reach the chips
  go from 13% to 22%, and the left flipper's to the capacitors from 5% to 11%;
- the captive ball is struck as before (the middle flipper's window is a little
  wider), so no flipper had to move, and the processor did not have to go up.

8 is not a round guess. At 6 and at 12 one of the bus's drops is lost straight
down. Moving the processor with its lip on does nothing for the complaint.

**C works, a little.** Of the right flipper's flips 35% reach the chips, not
28%; of the middle's 15%, not 13. The drive is read as often. The tray's length
is most of it. It has no bearing on the middle.

- The speaker is struck less, 3.5 a minute and not 4.3; with B 2.7.

**D is worth a try, no more.** A ball straight down the middle strikes the stick
and may bounce back over the flippers. It cuts the left flipper's hopeless
returns from 2.8% to 0.8%, and with A2 and B the careful player's losses from
0.08 to 0.04. The script hardly notices. It moves the words on the bar apart.

**E changes little beside A2.** On the table as it is it saves a ball in five or
six and the script's ball is a tenth to a third longer. With A2 so few balls
fall untouched that it does nothing. It is the only one with code: about 40
bytes in 640K's rules, not written.

## 4. Recommended: A2+B+C

![now, and A2+B+C](tuning/all.png)

| | now | A2+B+C |
|---|---|---|
| straight through, left and right | 5.1%, 8.9% | 2.9%, 4.4% |
| the careful player's losses a minute | 0.14 / 0.18 / 0.27 | 0.05 / 0.04 / 0.13 |
| back off the lip, of 1,000 | 76 | 0 |
| flips that reach the chips: right, middle | 28%, 13% | 32%, 24% |
| the shortest bus drop, ms | 457 / 450 / 260 | 514 / 583 / 480 |
| the script's ball, median, s | 90 / 108 / 61 | 196 / 174 / 135 |

**The ball is twice as long, and that is the price.** The complaint is most of
why 640K's ball was short: it has one lane, whose switch the bug relights, so
nearly every ball is lost in the middle. Close the middle to Event Horizon's
width and the script outlasts Event Horizon's 125 s. Its score is about four
times as high, and it fits all fifteen cards in most games.

**If it plays too easy, A+B+C** (the gap half way): the script's ball is 114 /
118 / 75 s, near today's; the lip is gone and the memory is as open. But it
cures a third of the complaint, not two thirds.
**If only one is wanted, A.**

@@WINDOWS@@

### On the 8088

Built and run for A2+B+C (`make build/640k-360.img` with it taken):

| | now | A2+B+C |
|---|---|---|
| the 360KB disk, clusters of 354 | 317 | 317 |
| 640K's code, and the room in the engine's segment | 15,516 bytes | the same: no line of it changed |
| a flip on a VGA (86Box): late frames of 144, the clock | 1, 1.00 | 2, 1.00 |
| a flip on a CGA (MartyPC) | 16, 0.99 | 12, 0.98 |
| a flip on a Hercules (MartyPC) | 22, 0.96 | 13, 0.98 |

- The model and the assembly agree at every step on all three cards: 60,000
  steps on the VGA, 20,000 each on the CGA and the Hercules.
- Seen on all three, top to bottom: the picture is whole.
- D is a wall, a picture and the bar's poses: no code either. Its disk was not built.

## 5. To take one

1. In `klayout.py`: `TAKEN = "A2+B+C"` (or `"A"`, `"A+C"` and so on).
2. The rebuild chain: `ktable.py`, `kchecks.py`, `ktrace.py --find` (new `SEEDS`
   in `ktrace.py` and `tests/flipper/ffk2.py`; for A2+B+C, 97 and 116),
   `ktrace.py && node ktrace.js`, `kart.py`, `kcards.py`, `kprops.py`,
   `python3 page/mkpage.py && node page/kwebcheck.js`.
3. `MODEL.md` section 5 and `KART.md` name the lip; with B those lines go.
4. E as well: `ffk640r.inc`'s `.drain` and `ffk640.inc`'s lower band need the
   rule, or `ffk2.py` will say so.

The page: `python3 ktunebuild.py WORK && python3 page/mktune.py WORK && node page/ktunecheck.js`.
A layout tried by hand: `python3 ktune.py DIR now '{"tray_r": 1.5}'`, then `node ktune.js DIR sweep`.

## 6. Tried and dropped

- **The processor moved with its lip**, by 4, 6 and 8: no fewer balls straight down.
- **The lip made longer, lower or steeper:** more balls back off it (72 of 1,000
  of the left's shots, not 49), as many lost.
- **The lip gone and the processor left alone:** the bus's TURBO drop is lost
  untouched, and the script's ball is 31 s.
- **Longer flippers**, section 3.
- **The speaker lowered at its full size:** it stands on the DMA chip and the
  drive's panel, and gives half of what C does.
