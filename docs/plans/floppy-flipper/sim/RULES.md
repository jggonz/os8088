# Event Horizon: what the table does (host model)

This is `rules()` in `ffsim.py` (and its port in `ffsim.js`) in plain words.
The rules read the physics' events and nothing else; they will become the
compiled rules script. Scores are the model's, there to be argued over.

## What to shoot, in order

The page shows one **objective** line and blinks that shot's lamp three
times a second. The first row that applies is the objective.

| state | objective | lamp that blinks |
|---|---|---|
| ball in the plunger lane | hold Space and let go; a soft plunge drops into the blinking top lane | that top lane |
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
  **third lock is the Singularity**: 100,000, and the locks start again.
- A lit lock is taken before an open hole. The hole with neither is 1,000.
- **Top lanes**: 500 each and its light stays on; the flippers move the
  lights (lane change). All three: 2,000, the lights clear, and the
  **end-of-ball bonus multiplier** goes up one (to x6 at most).
- **Skill shot**: each ball, one top lane blinks for 5 seconds after the
  plunge; through it is 5,000.
- **Orbits** (the lanes up each side, through the spinner, round the arch):
  1,000; 2,000 if the last orbit was the other side. Each spin of a spinner
  is 100.
- **Wormholes** carry the ball to each other: 1,500.
- **Stand-up targets**: 500. The upper two move the moon one place along its
  arc; the lower two **relight the kickback**.
- **Kickback** (left outlane, lit at the start of each ball): throws the
  ball back up the lane once.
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

## A ball, and the game

- Three balls. **Ball save**: a ball that drains within 10 seconds of the
  plunge is served again.
- **End of ball**: the bonus is counted (bumpers 1, HORIZON targets 2, orbits
  3, ramps 5; times 100; times the multiplier) and held on the display for
  2.5 seconds, or until a flipper or the plunger is pressed.
- **Nudge** moves the ball a little; three in quick succession is a **tilt**:
  the flippers die and the ball's bonus is lost.

## Three things in the physics that are rules of this table

- **The scoops** at the orbits' feet are sprung: a ball coming DOWN a lane
  is slowed to 1 unit a step there and handed toward the inlane, reaching the
  flippers at 2 units a step. A ball going up passes them.
- **Slingshots** fire only when hit at 1.2 units a step or more, and throw at
  2.7; a ball settling near the flippers is not batted about.
- **Orbits** (a crutch, named as one). A ball RISING in an orbit lane, from
  the spinner to the arch's shoulder, is not slowed by gravity. A flipper's
  tip shot enters a lane 35 degrees off its line and keeps about 3 units a
  step of climb, half what the 380 lines to the arch cost at the table's
  gravity; no reshaping of the mouth that fits this layout gave that back
  (`checks.txt`, section g). The honest fix is a layout change: each lane's
  lowest 90 lines bent inward on a radius of about 190, so that the lane
  meets the shot instead of standing across it. That moves the lower
  stand-ups, wormhole B and the upper flipper's wall, and is not done.
