# Event Horizon: what the table does (host model)

This is `rules()` in `ffsim.py` (and its port in `ffsim.js`) in plain words.
The rules read the physics' events and nothing else. In the game they are the table's own
code (`apps/flipper/ffrules.inc`), held to these step for step.

## What to shoot, in order

The page shows one **objective** line and blinks that shot's lamp three
times a second. The first row that applies is the objective.

| state | objective | lamp that blinks |
|---|---|---|
| the Singularity: a probe in play | the lit shots, then the open hole (which probe of three; what the hole pays now) | the ramp's arrow, both orbits' arrows, the jackpot lamp |
| ball in the plunger lane | hold Space to the notch that sends the ball to the blinking top lane, and let go (the lower display shows which lane, and where the pull is aimed) | that top lane |
| a mode is running | the mode's one thing to do, with seconds left | the mode's shots |
| a lock is lit | shoot the hole to lock probe N of 3 | the next lock lamp, the jackpot lamp |
| the hole is open | shoot the hole to start the next mode | the jackpot lamp, the next mode's lamp |
| first 5 s of a ball | skill shot: the blinking top lane | that top lane |
| otherwise | shoot the ramp to open the hole (or spell HORIZON to light a lock) | the ramp arrow |

## What lights what

- **The ramp** (the violet track; from the left flipper, about three
  quarters of the way along it) scores 2,500 and **opens the hole**. It
  returns the ball down the wire to the left inlane, where it can be cradled
  and shot again.
- **The hole, open,** starts the next **mode** (below) for 20 seconds, scores
  2,000, and throws the ball back at a flipper.
- **HORIZON**: seven drop targets, 500 each (from the upper right flipper,
  which works off the right flipper key). All seven down scores 5,000,
  **lights a lock**, and the bank resets.
- **The hole, with a lock lit,** locks the probe: 5,000, the ball stays in
  the hole and a new one is served to the plunger. No ball is lost. The
  **third lock is the Singularity**: 100,000, and the finale below.
- A lit lock is taken before an open hole. The hole with neither is 1,000.
- **Top lanes**: 500 each and its light stays on; the flippers move the
  lights (lane change). All three: 2,000, the lights clear, and the
  **end-of-ball bonus multiplier** goes up one (to x6 at most).
- **Skill shot**: each ball, one top lane blinks for 5 seconds after the
  plunge; through it is 5,000. **The first top lane the ball goes into
  settles it**: the blinking one makes the shot, any other ends the offer
  (the lamp stops blinking). Until 2026-12-22 the offer stood for the whole
  5 seconds, and a ball that went down one lane and rattled on into the
  blinking one had the 5,000 whatever the pull was aimed at: at 140 steps a
  second 9 of the 36 pulls that were NOT aimed at the wanted lane made the
  shot, and one place of the middle notch made it for all three lanes.
- **The plunger has four notches**, a little over a quarter of a second
  each, and the notch the pull has reached when the key is let go is where
  the ball goes: the first (a tap will do) into the right top lane, the
  second the middle, the third the left, and the fourth - a full pull, or
  one held against the stop - round the arch and down the left orbit lane.
  **Each notch has four places**, 70 ms of pull each, and the place is HOW
  the ball gets there: four launch speeds a notch, each of them looked for
  and proved to reach that notch's lane by a path of its own (one drops
  straight in, one comes in off a guide, one overshoots and comes back).
  So it is the same sixteen flights every time, on every card, and a harder
  pull is never a softer launch: the sixteen speeds rise from the first
  place to the last (`checks.txt` (n) is the table, `check-n-plunger-*.png`
  the flights).
  **And every launch is a fair start.** (The owner, 2026-12-22: "A few too
  many of the plunger positions end up getting massive bonus counts from
  the top lights ... it means the 'best shot' is that one, regardless of
  what is actually 'lit'.") Left alone, the ball goes down its notch's lane,
  at most once more back through it off the bumper below, into no other
  lane, and has left the top of the table (under the bumpers) within six
  seconds with at most 2,500 points - half a skill shot - to show for it.
  So a launch lights ONE lane's lamp; it cannot complete the three by
  itself; whatever was lit before and however the lights are moved under
  it, it steps the bonus multiplier once at most; and the skill shot is
  made by the pull aimed at the blinking lane and by no other. The price:
  launches like that are fewer and more alike, so at 140 steps a second
  the left lane's notch has three paths, not four (its first two places
  are the same launch); at 120 the right lane's has three (its last two
  places), and three of that rate's sixteen do "a bit" more, the least
  that gives the middle notch four paths: one goes through its own lane
  three times, two go on through the lane to the left (three entries in
  all, 2,400 points). At 100 and 70 every notch has four. While the ball
  waits on the plunger the lower display says PLUNGE FOR and draws the three
  top lanes, the wanted one filled and pulsing with its lamp; while the
  plunger is drawn a ball sits in the lane that pull would reach
  (`DISPLAY-SKILL.md`). The plunger's cap is drawn back two lines a step,
  eight steps, with the ball on it; three brass marks each side of the
  lane stand where one notch gives way to the next.
- **Orbits** (the lanes up each side, through the spinner, round the arch):
  1,000; 2,000 if the last orbit was the other side. Each spin of a spinner
  is 100.
- **Wormholes** carry the ball to each other: 1,500.
- **Stand-up targets**: 500. The upper two move the moon one place along its
  arc; the lower two **relight the kickback**.
- **Kickback** (left outlane, lit at the start of each ball): throws the
  ball back up the lane once.
- **The jackpot lamp** (under the upper display) blinks while the hole is
  the shot to make, and stands lit for a second and a half after a jackpot.
- **A spinner at rest hangs face on.** The model keeps the angle a spinner
  stopped at, from ball to ball; what is drawn while it is still is its face.
- Bumpers 100, the moon 250, slingshots 10, an inlane 100, an outlane 1,000.

## Modes (the hole starts them in this order; each lasts 20 seconds)

| mode | the one thing to do | what changes |
|---|---|---|
| Time Dilation | anything | every score is doubled; a ball on the open floor moves at half speed |
| Gravity Shift | shoot the hole: 10,000 | the hole pulls three times as hard |
| Lights Out | ramp and orbits x5 | the table goes dark (a palette mood); only lamps and the disk show |
| Hawking Radiation | hit the bumpers | each hit is 500 more than the last (500, 1,000 ... 5,000) |
| Spaghettification | hit targets | HORIZON targets and stand-ups are 2,500 each |

A mode ends at its time, or with the ball. The ramp can open the hole
again during a mode; the next mode then replaces it.

**While the table holds the ball** - 3.0 seconds in the hole, 2.5 in a
wormhole, the length of each one's clip on the display - **the play clocks
stop**: a mode's time, the ball save and the skill shot lose nothing to a
hold.

## The Singularity (what the third lock begins)

The three locked probes are let go **one at a time**, each from the place it is
drawn beside the hole, the right-hand one first, and the hole is open.

1. The third lock pays its 5,000 and its 100,000 as it always has. A mode that is
   running ends, with no award and nothing said. The ball save and the skill shot
   end too: there is neither in the finale.
2. The hole holds the ball for its 3.0 seconds (the clip). A **beat** of 1.5 seconds
   follows, and the first probe is let go. The kickback is lit for it, as for a ball.
3. **While a probe is in play:**

| shot | pays |
|---|---|
| the ramp, either orbit, all seven of HORIZON (the bank stands up again) | a jackpot: 10,000 |
| a HORIZON target | 2,500 |
| **the hole** | 20,000, and 10,000 more for each jackpot this probe has made, to 60,000 |

   Everything else pays what it always does. The ramp opens no mode, HORIZON
   lights no lock, an orbit is 10,000 whichever side the last one was.
4. **A probe ends** when it drains or falls into the hole. Falling in on purpose is
   the big award: it pays, and the probe is spent (3.0 seconds of the clip). A drain
   pays nothing. Then the beat, and the next probe. The display says which.
5. A **tilt** ends the probe in play. It pays nothing, not even for the hole, and the
   next probe has its flippers and a clean meter.
6. After the third: **the total**, everything the score has gained since the third
   lock, for 4 seconds; a flipper or the plunger ends it after 2. The locks are at 0
   and **the same ball number** is served at the plunger, with its save. The ball's
   bonus, the multiplier, the lit top lanes, an open hole and the modes' order are as
   they were or as the finale left them. A finale never ends a ball.

**What it is worth.** Played by the autoplayer, which aims at nothing, the total was
146,000 to 392,000 over 12 games, median 214,000; a ball of its own is 26,000 (median)
or 66,000 (the best quarter). So 3 to 4 times a good ball, half of it the 100,000. A
player who makes four jackpots with every probe and puts each in the hole takes
405,000.

**Why these.** Four shots are lit and not the moon: the autoplayer hits the moon 5
times a ball. The hole's pay GROWS because a flat one would be best taken at once: the
choice is one more shot, or the hole now. It starts at two jackpots because a probe
falls in by itself more often than it drains (112 of 132).

**How a probe is let go** was looked for and is proved like the plunger's launches
(`checks.txt` (p), at 140, 120, 100 and 70 steps a second). It has a push down of half a
unit a step and the middle one a little to the left; the hole does not pull or take it
for 0.8 s. The first falls on the right flipper, the other two on the left, mid-way
along it, 1.1 s later, and meets nothing on the way. Held up, that flipper catches it. A
flip sends it back up the table in a window of 170 ms or more. Of 1,800 falls with the
flippers worked at random none reached the drain or the hole first. A nudge on the way
down is the player's own: one can put the ball between the flippers.

## The display's clips

The two glass displays play a clip when the table holds the ball and when a
ball is served: a wormhole's transit, the black hole, a lock, the
Singularity, the Gravity Shift jackpot, the launch, and the tilt once the
tilted ball has drained. A clip plays only while no ball moves and stops the
step one does; the hole and a wormhole hold the ball exactly as long as
their clips. If neither display is whole on the screen the view moves just
far enough to show one - for a wormhole, the one by the exit.
`CLIPS-RULE.md` is the rule in full.

## A ball, and the game

- Three balls. **Ball save, once a ball**: a ball that drains within 10
  seconds of its launch is served again - and the ball so served has no
  save, however and however often it is launched. (The owner's rule,
  2026-12-22: "if a ball was spawned from a ball save itself, then it
  doesn't get a ball save." Until then every launch began a save, and a
  ball plunged for the skill shot and left to drain came back for ever:
  46,600 points a minute at 140 steps a second without touching a flipper,
  against about 19,400 for the autoplayer that flips.)
  The details:
  - the ten seconds run from the plunger's gate shutting behind the ball,
    and stand still while the hole or a wormhole holds it;
  - the save is spent by the DRAIN, not by a launch: a weak launch that
    falls back down the plunger lane starts no clock and spends nothing;
  - a ball served for any other reason has its save: balls 1, 2 and 3, and
    the ball served after a lock (even if the locked ball was a saved one);
  - a tilted ball is not saved (as before);
  - the SHOOT AGAIN lamp is lit while a save is running, so it is dark
    for the whole of a saved ball;
  - the skill shot is offered to a saved ball as to any other: two a ball
    at most, six a game.
- **End of ball**: the bonus is counted (bumpers 1, HORIZON targets 2, orbits
  3, ramps 5; times 100; times the multiplier) and held on the display for
  2.5 seconds, or until a flipper or the plunger is pressed.
- **Nudge** moves the ball a little; three in quick succession is a **tilt**:
  the flippers die and the ball's bonus is lost. The next ball has no tilt on it,
  after a drain or after a lock.

## Things in the physics that are rules of this table

- **A ball that can go nowhere is thrown back.** When a step meets a wall,
  cannot leave along its new velocity and cannot be pushed clear, the ball
  stays where the step began AND is sent back the way it came at half its
  speed; a HORIZON target it was against falls and scores. (It only stayed.
  In the notch between two standing targets either side of a fallen one the
  wall it met faced along its path, so nothing turned it, and it hung there
  for good: the autoplayer met it once in 2,400,000 steps. Nudging did not
  free it.)

- **The orbits' feet are bent** toward the flippers (third pass). Each lane's
  outer wall, from line 350 down, is a sprung one-way wire on a 130-unit
  circle: a shot from the far flipper comes in ALONG the lane and rides the
  wire up; a ball coming DOWN the lane rides it out toward that flipper,
  slowed to 1 unit a step on the way; a ball rising under the wire (the
  kickback, or a shot a little low) lifts it and joins the lane. The lane's
  gravity on a ball going UP it is a quarter of the table's - an assist,
  named as one: at full gravity only a tip shot timed inside 40 ms climbs
  the 380 lines to the arch, and anything else stops and rolls back out. Wormhole B crossed to the left to clear the right orbit's
  line; stand-ups 3 and 4 are up by the bumpers, on the right.
- **Slingshots** fire only when hit at 1.2 units a step or more, and throw at
  2.7; a ball settling near the flippers is not batted about.
- **Flippers: where the ball is, is how hard it is hit.** A stroke lasts 60
  ms, less than a person's tap, so the length of a tap cannot choose the
  strength on a fast stroke. Where the ball is when the key goes down does:
  with the ball within 14 units of the pivot the stroke is capped and SLOW -
  0.9 units a step over the pivot, 1.8 at 4 units out, 2.7 at 8, 4.9 at 12 -
  and from 14 units out it is the full stroke (5.9 at the tip). On a slow
  stroke the length of the tap does count: 60-150 ms with the ball 4 units
  out lifts it 7 to 81 lines and drops it over the other flipper.
- **The tap pass.** Cradle, let the flipper down, and press again while the
  ball is still high on the flipper: it hops across. Hold instead and the
  flipper carries it back up into the cradle. `checks.txt` (l) is the grid.
