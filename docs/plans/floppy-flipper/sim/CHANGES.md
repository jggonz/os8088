# What changed under sim/, for whoever reads these files

Newest first. An entry is here when something another reader depends on moved:
a table field, a constant, a region, the meaning of a layout key.

## 2026-12-22 - sixteen launches, one ball save a ball, the ramp's two joins, and a ball that hung (THE MODEL CHANGED in three places; the art and `map1` are REBUILT; an engine must port three things)

After the owner played the four-notch plunger ("Surprisingly to me, this is
fine... could we pick, at each position depending how far you are into that
position, from a list of exact launch speeds that result in the same upper
lane being picked, but slightly different paths"), asked for the entrance's
last two joins to be smoothed, and ruled on the ball save. Pictures:
`ramp-joins-{vga,cga,herc}.png` and `ramp-joins-close.png` (before and
after), `check-n-plunger-{140,120,100}.png` (the sixteen flights a rate).

### 1. The model: the plunger has four PLACES a notch (`ffsim.py`, `ffsim.js`)

- **Constants.** GONE: `PL_V0` `PL_V1` `PL_V2` `PL_V3`. NEW: `PL_SUB` (the
  steps of pull in a place, `tim(10)`) and `PL_V` (sixteen speeds, in the
  order of the pull). CHANGED: `PL_STEP` is `4 * PL_SUB` and `PL_MAX` is
  `16 * PL_SUB` - the same at 140 steps a second, NOT at 120 and 100.

  | steps a second | `PL_SUB` | `PL_STEP` | `PL_MAX` | `PL_V[0..15]` |
  |---|---|---|---|---|
  | 140 (VGA) | 10 | 40 | 160 | 1188 1200 1233 1237, 1260 1265 1267 1276, 1278 1302 1305 1316, 1322 1336 1494 1567 |
  | 120 (CGA) | 9 | 36 (was 34) | 144 (was 136) | 1335 1340 1381 1382, 1384 1399 1411 1428, 1429 1430 1445 1464, 1482 1484 1733 1823 |
  | 100 (Hercules) | 7 | 28 (was 29) | 112 (was 116) | 1686 1702 1703 1719, 1737 1753 1769 1770, 1791 1826 1841 1855, 1869 1897 2149 2169 |
  | 70 (the page's trial) | 5 | 20 | 80 | 2484 2490 2524 2549, 2563 2593 2595 2607, 2627 2649 2745 2749, 2800 2890 2978 2991 |

  They are `ffsim.PL_FOUND`, by rate (105, `rate_study.py`'s, is there too);
  a rate that is not in it gets 140's scaled like a speed, unchecked.
- **Logic, in `ball_step`'s `PLUNGER` branch, where the key is let go with a
  charge.** Was:

      n = (charge - 1) // PL_STEP
      x = plunger.x;  y = plunger.rest_y - 512;  vx = 0
      vy = -(PL_V0, PL_V1, PL_V2 or PL_V3 by n)
      charge = 0;  emit(EV_PLUNGE)

  Is:

      i = (charge - 1) // PL_SUB                  # 0..15
      x = plunger.x;  y = plunger.rest_y - 512;  vx = 0
      vy = -PL_V[i]
      charge = 0;  emit(EV_PLUNGE)

  The NOTCH is `i >> 2` (where the ball goes: 0 the right top lane, 1 the
  middle, 2 the left, 3 round the arch and down the left orbit lane) and the
  PLACE is `i & 3` (which way it gets there). Charging, the test for the
  release, `PL_REST` and `EV_PLUNGE`'s argument are as they were.
- **What was looked for, and what was found.** Every speed from just enough
  to leave the lane up to `VMAX` was flown (469 at 140 a second), and a
  launch is FIT for a notch when it goes to that notch's place and: the ball
  goes DOWN through the lane it enters within 286 ms of entering it (not a
  near miss that hangs in the mouth or pops back out), and it is there
  within 1.36 s of the plunger's gate shutting (1.86 s to line 200 of the
  orbit lane: no rattling about first). 116 of the 469 are fit at 140. Of
  those, four a notch were chosen so that every two of a notch are DIFFERENT
  PATHS - one of them goes somewhere the other never comes within 8 units of
  (`checks.paths_apart`; a ball is 16 across) - and as far apart as can be
  had with the speeds still RISING ACROSS THE WHOLE PULL. That was possible
  at every rate: the sixteen speeds rise from the first place to the last,
  so a longer pull is never a softer launch, and the least distance between
  two paths of a notch is 11 units at 140, 13 at 120, 18 at 100, 19 at 70.
  Every notch at every rate has four places; none had to keep fewer.
- **The paths**, 140 steps a second (`checks.txt` (n) has all four rates;
  "in at" is where the ball enters the lane and which way it is moving,
  "apart" how far its path gets from the nearest other of its notch):

  | notch | place | pull, steps | speed | goes to | flight | comes in | touches | apart |
  |---|---|---|---|---|---|---|---|---|
  | 0 | 0 | 1-10 | 1188 | right lane | 2.97 s | x 192, moving left | 5 | 17.5 |
  | 0 | 1 | 11-20 | 1200 | right lane | 2.71 s | x 184, moving right | 3 | 17.5 |
  | 0 | 2 | 21-30 | 1233 | right lane | 2.73 s | x 188, moving right | 2 | 14.2 |
  | 0 | 3 | 31-40 | 1237 | right lane | 2.71 s | x 185, moving right | 2 | 14.2 |
  | 1 | 0 | 41-50 | 1260 | middle lane | 2.54 s | x 152, moving right | 1 | 14.4 |
  | 1 | 1 | 51-60 | 1265 | middle lane | 2.43 s | x 154, moving right | 3 | 21.4 |
  | 1 | 2 | 61-70 | 1267 | middle lane | 2.58 s | x 152, moving right | 3 | 14.4 |
  | 1 | 3 | 71-80 | 1276 | middle lane | 2.51 s | x 152, moving right | 6 | 21.4 |
  | 2 | 0 | 81-90 | 1278 | left lane | 2.21 s | x 106, moving right | 2 | 11.0 |
  | 2 | 1 | 91-100 | 1302 | left lane | 1.94 s | x 108, moving right | 3 | 14.2 |
  | 2 | 2 | 101-110 | 1305 | left lane | 2.45 s | x 109, moving right | 5 | 11.0 |
  | 2 | 3 | 111-120 | 1316 | left lane | 2.05 s | x 113, moving right | 3 | 11.1 |
  | 3 | 0 | 121-130 | 1322 | left orbit | 2.56 s | 3.1 units a step at line 200 | 2 | 17.5 |
  | 3 | 1 | 131-140 | 1336 | left orbit | 2.55 s | 2.6 | 7 | 17.5 |
  | 3 | 2 | 141-150 | 1494 | left orbit | 2.59 s | 1.8 | 8 | 17.7 |
  | 3 | 3 | 151-160, and held | 1567 | left orbit | 2.54 s | 1.8 | 11 | 17.6 |

  (About 1.4 s of every flight is the climb up the plunger lane.)
- **`checks.py` (n) is now, at 140, 120, 100 and 70 steps a second:** every
  charge from 1 to `PL_MAX + 8` launched from two beginnings (the key down
  from the serve; the key down with the ball at rest), and HARD: each goes
  to its notch's place; every charge of a place makes that place's one
  flight; the flight is the same from both beginnings; each of the sixteen
  is fit as above; two different speeds of a notch are different paths; a
  notch's speeds rise. One thing it found and reports: at 100 and 70 steps
  a second a key held from the serve and let go after exactly 7 (or 3)
  steps launches 2 (or 3) steps late - the served ball is still dropping
  onto the plunger, too fast for the release test - and flies the same
  flight.
- **Looking again** (after any change to the walls above line 150, or to a
  constant the flight meets): `python3 sim/checks.py --plunger [RATE ...]`
  (all five rates, 25 seconds) prints the candidates, the sixteen it chose
  and the lines for `ffsim.PL_FOUND`; paste them, and run `checks.py`.
  `plunger_find`'s comment is the rule it chooses by; `PL_LANE_T`,
  `PL_TOP_T`, `PL_ORBIT_T` and `PL_APART` at the head of that section are
  what "fit" and "different" mean.
- The page's aim, the plunger's poses and the brass marks are as they were:
  all are by the NOTCH, and `(2 * charge + PL_STEP - 1) / PL_STEP` still
  gives poses 1 to 8.

### 2. The model: ONE BALL SAVE A BALL (the owner's rule)

"Lets limit it to once per 'real ball' - aka, if a ball was spawned from a
ball save itself, then it doesn't get a ball save. Otherwise, it does."

- **New state word `saved`** (0 at `reset`): 1 while the ball in play was
  served by a ball save. It is not in the snapshot.
- **Logic, in `rules`.** At `EV_LAUNCH`, was `save_t = SAVE_T`; is

      save_t = 0 if saved else SAVE_T

  At `EV_DRAIN`, the saved branch was `emit(EV_SAVED)`; is

      save_t = 0;  saved = 1;  emit(EV_SAVED)

  and the other branch (the ball ends) begins `saved = 0`. At `EV_HOLE` with
  a lock lit, beside `hole_serve = 1`: `saved = 0` (the ball served after a
  lock is a new one, and has its save). `skill_t` is set at every launch as
  before.
- **What the old rule gave away**: every launch began a save, so a ball
  plunged for the skill shot and left alone - which drained in 4.4 to 9.4
  seconds from ten of the twelve launches there were - was served again
  without end: 46,630 points a minute at 140 steps a second with no flipper
  touched (57 skill shots in ten minutes), 60,290 at 120 from the first
  notch. `checks.py`'s autoplayer, flipping, scores about 19,400 a minute.
- **`checks.py` (o), new and HARD**: 48 hands-off games (each of the 16
  places, three rates) all end, the longest 81 s, each ball saved once at
  most; plunging for the wanted lane and draining ends the game in a minute
  with 4 to 6 skill shots; a launch that falls back to the plunger starts
  no save and spends none; a saved ball is launched with `save_t` 0; the
  ball after a lock with `SAVE_T`; `save_t` stands still through a hold.
- `RULES.md` has the rule in words. The page's words for a saved ball (BALL
  SAVED / PLUNGE AGAIN) are as they were; the SHOOT AGAIN lamp, which is
  `save_t != 0`, is now dark for the whole of a saved ball.

### 3. The model: a step with no way out is a head-on hit

- **Logic, at the very end of `move`** (the new place is solid, leaving
  along the new velocity is solid, and `PUSH_MAX` pushes along the normal
  found nothing free: the ball stays where the step began). It only stayed.
  Now, after the push loop:

      vx = -shr(vx, 1);  vy = -shr(vy, 1)
      if hd >= 0 and drops & (1 << hd):  drops &= ~(1 << hd);  emit(EV_DROP, hd)

  (`hd` is `hitdrop` as read after the step's first lookup, as elsewhere in
  `move`.)
- **Why**: the ramp's new cells sent `checks.py`'s 34th game another way,
  and at its step 39,092 the ball flew left at 4.2 units a step into the
  gap of a fallen HORIZON target. The cell it met belonged to the target
  below and faced UP: the ball was not moving into it, so nothing bounced;
  the way on was solid, the push went into the target above; and the step
  after was the same step. It hung there, with its speed, for good - a
  nudge does not free it. `map0` is as it was, so this was always there:
  12 other such steps in 2,400,000 cleared themselves inside a third of a
  second. STUCK is 0 again over the 40 games.

### 4. The ramp's two joins (art AND collision: `map1` changed again, `map0`, `regions` and `eh.table.json` did not)

- **Each rail is ONE CURVE through the mouth** (`ehart.ramp_rail_lines`,
  new): the layout's figures give a polygon a side - on each leg of the
  ramp a straight piece standing off the centre line by the ramp's half
  width plus the flare still open there - and the polygon is made a curve:
  two bends closer than 16 units that turn the same way become one; a bend
  that points into the channel between bends that turn the other way is
  taken out; what is left is rounded, a parabola over 0.45 of the shorter
  leg beside it. `ramp_mouth` is as it was, `(34, 20, 116, 66)`; the bend at
  each post stays a corner under its post.
- **What the two marks were.** A rail was a level line of `ramp_frame`'s
  `t`, and that frame is the NEAREST point of the centre line: inside each
  bend of the ramp it jumps. So the left rail (inside both bends) turned 10
  degrees AND stepped 1.4 units sideways at the first bend, again at the
  second, and turned 15 more where its guide closed. The right rail (outside
  the bends) leaned in over the first bend and jogged 14 degrees back out
  where its guide closed, 12 units on. Now the left rail turns one way all
  the way up, 34 degrees off the ramp's line to along it; the right rail is
  a straight line from its post to the top of the second bend - the line its
  first 53 units always were - and turns 5 degrees into the rail there.
- **Collision** (`ehcollide.py`): the funnel is the space between those two
  curves, the ball's centre 8.5 units clear of either (what the old rule
  left, measured square to a guide), growing to the channel's own 9 by the
  place the curves hand over to the ramp's plain rails (`s_hand`, 167 units
  up). 1,109 of `map1`'s 48,000 bytes differ: 21 cells that were solid are
  free, NONE that was free is solid, and 1,088 solid cells have another
  normal (the field behind the walls is a true distance now). `ramp.*`,
  `RAMP_IN` and every other blob are byte for byte what they were.
- **The shots** (`checks.txt`): the ramp's window from a cradle is 71 ms on
  all three cradles, as before; over every flip a player could make, the
  ramp is made by 15.5% (13.5%), median window 36 ms (29); the orbits and
  the hole as they were. Autoplay: ramp complete 212 of 668 entered.
- **Art**: the plates differ in 816 VGA pixels - 493 at the mouth, and 323
  stars and status lights elsewhere (they are scattered over the space that
  shows, and that set changed again). So strips with a star in them differ
  with no change to the prop: the bumpers and their flashes, the moon,
  stand-up 1, the jackpot lamp on Hercules. `props.json` is unchanged.
  `eh-vga-edge.png` (the other layout) is redrawn with the same rule.

### 5. The page, its checks and the help

- **`attract_help_check.js`: the robot's game did not end** after the two
  rounds before this were merged. Neither a ball save nor the plunger: the
  model is exact and that robot is a rule (flip at whatever comes down), so
  its game is one fixed game, and with the notches that game kept ball 1 for
  30 minutes and ball 3 for over seven hours without a drain. Each tree
  passed alone because its one game happened to be a short one. The game
  that has to END is now played by a robot that TIRES: 2,100 frames at the
  flippers, then plunging only, and (one save a ball) the game is over
  within seconds. The help's check, which needs a ball in flight, a hold and
  later play, starts another game when one ends early, with another pull at
  every serve. What the check proves is what it proved.
- **Help** (`ffhelp.py`, `help.json`, `HELP.md`'s figures): page 2 is
  rewritten for the plunger as it is - a second picture, the plunger and its
  brass marks; the four pulls and where each sends the ball; the display
  showing the wanted lane and the aim; and "a ball lost in its first 10
  seconds comes back, once for each ball". Page 3's box is the ramp's whole
  sill from post to post (it was 24 pixels round the centre line's foot,
  half inside the funnel). The chunk is 4,440 bytes (3,256 packed).
- `make_trace.py`'s seed is 15: its game has a ball saved and the ball it
  serves lost, and a head-on step (9,522).
- `DISPLAY-SKILL.md`: a notch is 300 and 280 ms at 120 and 100 steps a
  second (283 and 290); the place is not shown.

### Checked

`checks.py` ALL HARD CHECKS PASS, with (n) as above and the new (o);
`trace_check.js` identical over 60,000 steps (960,000 values, 922 events of
33 kinds); `props.py`'s assertions hold; `ffhelp.py --render` accepts every
page; `web_check.js` exits 0 with attract and help in it (47 staged pulls
each to the lane its aim showed: every place); the built page loads in
Chromium with no console message, a pull shows its aim, a ball is plunged.
Looked at: the entrance before and after on all three cards and at x8, the
other layout's entrance, the sixteen flights at 140 and at 120 steps a
second, help pages 2 and 3 on all three cards. Not checked: any of it on the
engine or on a real card; the sixteen flights at 100 and 70 by eye; how the
places feel to a hand.

## 2026-12-22 - the fifth play test: the plunger is four notches, the skill shot's page, the upper display 8 pixels left, the ramp's mouth (THE MODEL CHANGED; the art is REBUILT; an engine must port five things)

The owner's list after playing the engine on VGA. Pictures, before and after:
`fifth-plunger-pull.png`, `fifth-plunger-strips.png`, `fifth-skill-page.png`,
`fifth-skill-frame.png`, `fifth-display-{vga,cga,herc}.png`,
`fifth-ramp-{vga,cga,herc}.png`.

### 1. The model: the plunger (`ffsim.py`, `ffsim.js`; the step trace is NEW)

- **Constants.** GONE: `PL_K`. CHANGED MEANING: `PL_V0` (was the launch's
  base speed; now the first notch's speed). NEW: `PL_STEP`, `PL_V1`, `PL_V2`,
  `PL_V3`. `PL_MAX` is now `4 * PL_STEP`. `PL_REST` is as it was.

  | steps a second | `PL_STEP` | `PL_MAX` | `PL_V0` | `PL_V1` | `PL_V2` | `PL_V3` |
  |---|---|---|---|---|---|---|
  | 140 (VGA) | 40 | 160 | 1199 | 1206 | 1251 | 1340 |
  | 120 (CGA) | 34 | 136 | 1392 | 1399 | 1402 | 1480 |
  | 100 (Hercules) | 29 | 116 | 1722 | 1768 | 1827 | 1877 |
  | 70 (the page's trial) | 20 | 80 | 2516 | 2557 | 2667 | 2782 |

  (Before: `PL_MAX` 140, `PL_V0` 940, `PL_K` 4 at 140 a second.) `PL_STEP`
  is `tim(40)`; the four speeds are NOT scaled from one rate to the next:
  they are a table by rate, `ffsim.PL_FOUND`, and a rate that is not in it
  gets 140's scaled like a speed, unchecked.
- **Logic, in `ball_step`'s `PLUNGER` branch, where the key is let go with a
  charge** (the test for it, the charging and the event are as they were).
  Was:

      vy = -(PL_V0 + charge * PL_K);  vx = 0;  charge = 0;  emit(EV_PLUNGE)

  Is:

      n = (charge - 1) // PL_STEP                 # 0..3, the notch
      x = plunger.x
      y = plunger.rest_y - 512                    # where serve() puts the ball
      vx = 0
      vy = -(PL_V0, PL_V1, PL_V2 or PL_V3 by n)
      charge = 0;  emit(EV_PLUNGE)

  `EV_PLUNGE`'s argument is still 0. Nothing else in the model moved: no
  state word, event, region or material; the snapshot is the same 16 integers.
- **Why notches, and why the speeds are found.** What a launched ball does
  round the arch and among the lane guides turns on 1/256 of a unit a step:
  mapped a speed at a time, the first lane it enters changes with every
  second speed. No slope of speeds gives a lane a run of pulls, and no shape
  tried for the guides (thinner, lower, both) gave one of more than ten
  speeds. So a pull is four notches, each ONE launch from ONE place - which
  makes each flight the same every time, the model being exact - and each
  notch's speed is one that was looked for: notch 0 the right top lane, 1 the
  middle, 2 the left, 3 round the arch and down the left orbit lane.
  **They are found, not designed: a change to the walls above line 150 means
  looking again** (`python3 checks.py --plunger [RATE ...]` prints what every
  speed does), and `checks.py` (n) fails until they are right.
- **Windows** (`checks.txt` (n), every length of pull at each rate): a notch
  is 286 ms at 140 steps a second, 283 at 120, 290 at 100. No pull falls
  back: the first notch already reaches the lanes. A launch too weak for the
  lane (tried at two thirds of notch 0's speed) still comes back to the
  plunger and can be plunged again.
- `make_trace.py`'s seed is 11 (was 7, whose game now ends at step 32,877).
  `checks.py`'s autoplayer pulls for 8 to `PL_MAX + 8` steps (was 30 to 140).

### 2. The plunger's poses (`props.py`, `art/props/plunger-*.png`, `props.json`)

- **Nine poses** (were three): `rest`, `pull1` .. `pull8`, the cap drawn
  back 2 lines a pose, 16 lines at the full pull (was 8). A pose is the
  plate with the cap lower: floor where it stood, the cap, and under it the
  spring as the plate has it - the coils left stand still and the cap
  swallows them from the top. Nothing below the cap's lowest place is
  redrawn.
- **The record**: box 296, 554, 24 x 24 (was 296, 554, 24 x 30); Hercules
  592, 864, 48 x 38. What a pose changes is 16 pixels from x = 300 by 24
  lines. NEW FIELD `ball_dy`, a number a pose (0, 2, .. 16): lines the BALL
  is drawn below the model's place while that pose shows and the ball lies
  on the plunger. `state` is the new rule (item 5 below).
- **Bytes, with the box cut to what a pose changes** (as `tools/fftable.py
  sprites` cuts it), nine poses: VGA 3,456 (was 2,160), CGA 828 (was 522),
  Hercules 1,296 (was 648). Every second pose (rest, 2, 4, 6, 8 - one a
  notch, 4 lines a step): 1,920 / 460 / 720. Rest, 4 and 8: 1,152 / 276 /
  432.
- **The Hercules's poses were wrong and nobody had looked**: the cap stood
  still in all three, with dither sliding under it (that card draws walls
  from the canvas's wall map, which the old poses did not touch). The cap
  moves in each pose's own wall map now.
- **Art**: the cap is 14 pixels wide (was 18), so that cap, rod and spring
  lie in x 300 to 313; three brass marks each side of the lane (x 297-298
  and 316-317, lines 560, 564 and 568) stand where the cap's top edge is as
  the pull goes from one notch to the next.

### 3. The upper display is at x = 80 (was 88)

- `ehlayout.py displays["G1 scanner"]` is `(80, 158, 208, 206)`;
  `eh.table.json displays[0]` follows. Lines unchanged; the lower display
  unchanged (88, 448). 80 is on the 8-pixel grid; Hercules x 160.
- At 88 the frame stood 4.8 units into the ramp's left rail at its top right
  corner. At 80 it clears that rail by 1.9 and the wire rail on its left by
  2.6. At 72 - the owner's first figure, 16 pixels - it would stand 3.7 into
  the wire rail; the mock-up's 32 pixels are 8 of the table's (the capture is
  x4).
- The frames are painted BEFORE the ramp now (`ehart.build`, 5b): whatever
  the ramp or its shadow reaches, it passes over.
- The two side bays, their trusses and pipes follow the display (they are
  laid out from its box). **The starfield's twinkling stars and the lower
  table's status lights are drawn afresh all over the table**: they are
  chosen at random from the space that shows, and that set changed. So lamp
  and prop strips that have a star in them differ too (moons, bumpers, a
  slingshot), with no change to the prop.
- **Engine**: `tools/fftable.py DISPLAYS` is `[(88, 158), (88, 448)]`; it
  becomes `[(80, 158), (88, 448)]`. Nothing in `CLIPS-RULE.md` or
  `CAMERA.md` reads a display's x.

### 4. The ramp's mouth (art AND collision: `map1` changed, `map0` and `regions` did not)

- **`ramp_mouth` is `(34, 20, 116, 66)`** (was `(34, 20, 92)`): left, right,
  the left guide's length, the right guide's. And the funnel is laid out IN
  THE RAMP'S OWN COORDINATES (`ehart.ramp_frame`: s along the centre line
  from the mouth, t across it), not along the first leg's straight line: a
  guide follows the ramp round its bends and ends ON the rail it turns into.
  Before, both guides ran straight for 92 units while the ramp bent left
  under them, and ended 7 pixels to the right of the rails - the right-hand
  one over the orbit lane's guide. That was the disconnect.
- New helpers in `ehart.py`: `pline_stn`, `ramp_frame`, `mouth_open`,
  `ramp_rails` (one field for both rails, mouth to wire), `RAMP_BACK`;
  `ramp_mouth()` returns four numbers. `ehcollide.py` and `build_web.py
  ramp_over` use them: one geometry, three users. A layout may carry
  `ramp_flare` (two exponents, default 1, 1: a curved flare); it is not
  used - a trumpet loses the early flips.
- **Art**: no second pair of rods and no posts where they stopped - each of
  the ramp's rails runs on down and opens to its guide; a post ends each
  guide at the mouth only. The bed runs down to the mouth as a clear apron
  (a weave of the bed's colour, thinner toward the mouth: what lies under
  it shows). The sill is the ramp's violet, not brass or steel.
- **Collision**: 741 of `map1`'s 48,000 bytes differ. `ramp.mx my dx dy` and
  the `RAMP_IN` region are as they were, so a ball goes up from the same
  places.
- **The lengths were chosen by the ramp's window from a cradle**, which a
  guide's angle decides: 92 / 50 (the first try, same angles as before)
  gave 43 ms and failed the hard check; lengths of 116 to 140 on the left
  with 58 to 72 on the right all give 71 ms, as before the change. 116 is
  the shortest of those: longer, and the left guide lies over the upper
  stand-up's lamp.
- `checks.txt`: ramp 71 ms (71 before), HORIZON from the upper flipper 164
  (171: more of its shots now enter the ramp, 4.0% of flips against 1.7%);
  the orbits, the hole and everything on level 0 as they were. Autoplay:
  ramp complete 236 of 708 entered (191 of 757).

### 5. Rules of the page, for the engine to port

- **`DISPLAY-SKILL.md` (new)**: the skill shot's page - PLUNGE FOR and the
  three top lanes on the display while the ball lies on the plunger, the
  wanted lane filled and pulsing with its lamp, a ball in the lane the
  plunger's pull is aimed at. Its dots, its blink, when it is up, what it
  costs to draw and what the engine lacks.
- **`CLIPS-RULE.md` 4b (new)**: a plunger being drawn ends a clip.
- **Messages**: none shows or waits while the page is up.
- **The plunge's words while the ball climbs the lane**: SKILL SHOT /
  BLINKING LANE (were PLUNGE FOR THE / BLINKING LANE).
- **The plunger's pose** (`ffui.js propPose`, `plungerPull`; FLIPPER-SPEC's
  `FFJK_PLUNGE`, "the charge in thirds"): with the ball in the plunger lane
  and a charge, `(2 * charge + PL_STEP - 1) / PL_STEP`, 1 to 8. Let go, the
  cap is seen on its way back: for the 4 steps after `EV_PLUNGE` the pose
  the pull had reached, halved; for the next 4, quartered; then rest. (It
  cut to rest.)
- **The ball rides the cap** (`ffui.js ballDy`): drawn `ball_dy[pose]` lines
  lower while the plunger is drawn and the ball is at rest on it. The
  model's ball does not move; the camera reads the model's.

### 6. The camera: NOT changed

The engine met a gap in `CAMERA.md` (step 8 drops step 6's move for a ball
creeping up at the view's top inside `TURN` of a move down: 2 of 5,391
images, 3 to 4 lines). The owner's word on it: "least important... if the
ball is going at the max speed and we lose it a frame or two (and then catch
back up) that is probably ok." The rule and `CAMERA.md` are as they were.

- `web_check.js` no longer fails on one frame out of the view: it counts
  them over three kinds of play (135,000 frames, the model's own autoplayer
  from `trace.json` among them), reports the longest run, and fails over 3
  frames together. **It met none.**
- It also stages the gap, for the record: a ball 9 lines from the view's top
  rising at 3 lines a frame, the frame after the view moved down, is out for
  8 frames and 12 lines; at 4 lines a frame, 10 frames and 23 lines. So the
  gap is not bounded at a frame or two where it does occur.
- A fix that was NOT made: in step 8, keep a move that step 6 made when the
  ball is within 4 lines of that edge. It changes no frame of the 135,000.
- `web_check.js` fails on a reversal of the DEAD ZONE camera only; the other
  four are reported (GOAL + LOCK reverses twice in its 20,000 frames now
  that the play is other play).

### Checked

`checks.py` ALL HARD CHECKS PASS, with the new block (n); `trace_check.js`
identical over 60,000 steps (960,000 values, 992 events); `props.py`'s
assertions hold; `web_check.js` exits 0: the page read back on every frame
it is up, 47 staged pulls each to the lane its aim showed, the plunger's
nine poses and its way back as drawn against the record, every clip to its
last frame. Looked at: the three cards' plates round the display and the
mouth, the plunger's nine poses on each card, the page at the display's
size. Not checked: any of it on the engine or on a real card; the page's
keys by hand.

## 2026-12-22 - attract mode and the help screens (two things for the engine to build; the model did not change)

The owner's two asks. `ffsim.py`, `ffsim.js`, `ehart.py`, `ehlayout.py`, the
plates, the strips, `props.json`, `eh.table.json` and `eh.table.bin` are as
they were; `checks.txt` is unchanged.

**New files.**

- `ATTRACT.md` - the rule, for the engine: when attract runs, each image's
  order (camera, lamps, display), how a game begins from it, the lamp show's
  bytes, Event Horizon's eleven groups, what it costs on each card and which
  groups a short card drops first.
- `ffattract.py` -> `attract.json` - the table's lamp show and display
  pages as data, from `props.json`'s lamp ids (a group's sequence is sorted
  by where its lamps are now). `chunk.b64` is the 237 bytes the engine gets.
- `HELP.md` - the help format byte for byte, the grid and colours on each
  card, the keys, what the engine has to add.
- `ffhelp.py` -> `help.json` - Event Horizon's ten pages, from named
  features of the layout and the props (no pixel position is typed in).
  `chunk` is the 4,362 bytes the engine gets (3,173 packed). `--render`
  writes `../art/help/help-vga.png`, `help-cga.png`, `help-herc.png`: every
  page on each card, drawn from the decoded bytes.
- `ffattract.js`, `ffhelp.js` - the page's two halves, each a reader of its
  chunk; `attract_help_check.js` - their check, called by `web_check.js`.

**The page (`ffui.js`, at the places marked `AT/HP`).**

- It opens in attract and goes back to it five seconds after a game ends.
  Enter or Space starts a game; the view runs to the plunger first (the
  camera's own move for no ball in play) and the ball is served there.
- **H is help** (H was the 70-steps-a-second trial: that is **T** now).
  Left and right, or the flipper keys, turn the page; H or Esc shuts it.
- `Game.steps` takes no step in attract or under help; `frameTick` hands
  the image to attract; `lampStates`, `drawDisplays`, `objective`,
  `propPose`, `render` and `rollBall` each ask first. The palette's cycles
  run off the model's steps PLUS the images spent in attract and help
  (`idle`), so they keep turning. Under help Lights Out's dimming is lifted.
- A `Game` made without the page (`web_check.js`'s) is never in attract
  unless asked (`FFAttract.enter`, or `autoAttract`): the standing checks
  play as they did, and their output is line for line what it was.

**For the engine**, beside the two documents: attract and help both want a
second source for "what each lamp wants" beside the rules' (the show's
masks; a help page's fixed list). Help is the pause with another picture.
VGA has no 200 spare lines of VRAM for a help page today, and what is in
the lines after the table has to survive one (`HELP.md`, "What the engine
has to add, and what will be awkward", 1): not settled here.

**Checked.** `web_check.js` no exception, 0 lamp disagreements, 0
reversals, its first 45 lines identical to the run before; and its new
lines: attract over 3,370 images (every move 2 lines, every rest 18 images
at an end, each of 11 groups on its own beat, at most 4 lamps changed an
image, 15,048 drawn lamps as the show has them, no ball pixel); a game
begun from mid pan with no cut and attract come back to after it; the help
chunk's 2,851 letters none on a picture or off the grid; help opened three
times in a game and the game byte for byte what it was, and the same game
as a twin's thousands of frames on. `checks.py` ALL HARD CHECKS PASS with
`checks.txt` unchanged. A Chromium run of the built page: no console
message. flipper.html is 318,527 bytes, was 288,493. Not checked: anything
on an 8088; the Hercules and CGA help pages exist only as mock-ups.

## 2026-12-22 - the camera is DEAD ZONE, and a display is shown with its frame (an engine must port both)

The owner's two decisions after playing the five cameras.

- **The ordinary camera is DEAD ZONE** (`camMode` 1; the page starts on it;
  the other four stay, keys 1 to 5). `sim/CAMERA.md` is the rule, line for
  line. Two things were added to that mode so it can be the game's camera:
  - a ball faster than the camera's 16 lines a frame and within `EDGE` of
    the edge it is heading for is chased at `CHASE` (it left the picture on
    24 frames of 30,000 without);
  - with no ball in play the view goes at `CHASE` to put the place the
    ball is, or will next appear, inside the zone (it crept at 2 lines a
    frame, and was not at the plunger when a locked ball was served).
- **A display is shown with its frame and two lines more**: `CLIP_ART` = 6
  lines above and below the dots, in `clipTarget`'s "already in view" test
  and in its `lo` and `hi`. `CLIPS-RULE.md` carries it as `ART`, with the
  numbers that moved (the hole's view now stops at 152, not 158).
- Checked (`web_check.js`): ball out of the view on 0 frames, 0 reversals,
  0 cuts in 30,000; every staged clip to its last frame; at worst 6 game
  frames of the hole's clip, 7 of a wormhole's and 10 of a lock's with no
  display whole in view, all while the camera moves.

## 2026-12-22 - the page says which settings are in use

The owner asked, to choose between the cameras. Nothing in the model, the
table or the rules moved.

- A panel under the picture names the camera (its number of five, its name
  and one line on what it does), the physics rate, the draw rate, free look
  and the collision map, each with its key.
- `1` to `5` pick a camera by number (K still steps to the next); a
  camera's name in the panel can be clicked.
- A change is named over the picture for two seconds.
- Camera 4, GOAL + LOCK, is the one the engine ports and the page starts on.

## 2026-12-22 - the slingshots' starbursts, props at a serve, the clips in the page (art REBUILT; three rules for the engine to port; the model did not change)

`ffsim.py`, `ffsim.js`, `eh.table.json` and `eh.table.bin` are as they were.

**Art (an engine must rebuild from it).**

- **The slingshots' starbursts moved and shrank** (`ehart.py sling_star`,
  `star_mask`, `STAR_RAY`, `STAR_CLEAR`): from each triangle's centroid, 7.1
  from the long face with rays 9 long, to its incentre, 9.7 from every face,
  with rays 7.5 long. At rest no pixel of the bumper-gradient run is on the
  rubber or touches it (`props.py` asserts a pixel of floor between, both
  slingshots). All three plates changed, inside the two triangles only
  (VGA 205 + 215 pixels; CGA 66 + 77; Hercules 155 + 152).
- **`sling0`, `sling1`, pose `kick`**: one starburst, the plate's own pixels
  lit white; the band's bulge is the same shape, and what it drags outward
  is the plastic's floor (`props.py unstarred`). Before, the pose drew a
  larger starburst of its own AND the bulge dragged a copy of the plate's
  ray tips 3 pixels out. The boxes are as they were (40 x 29).
- **Every Hercules pose strip of a pixel prop changed** (`slingN`, `bumperN`,
  `spinnerN`, `plunger`, `kick`, `hole`, `scoopN`, `moonN`): `props.py
  master` wrote the palette's 0-255 into a master that is 0-1, so every
  pixel a pose changed came out WHITE on that card - a bulged band was a
  white lens beside the band at rest, a pulled plunger a white block, the
  moon a white disc, the spinner's five poses nearly one. Now the poses are
  dithered like the plate, and a band that bulges moves in the wall map too
  (`bulge_m`). Boxes and byte counts are as they were. `left_inlane-herc.png`
  differs by the plate under it. No CGA strip but the slingshots' changed.
- `ehcollide.render_plate`'s cache (`eh.plate.npz`) is now keyed on
  `ehart.py` as well as the layout: it served the old plate after the art
  changed.

**`props.json` (values; two additions to what a record can say).**

- **The jackpot lamp**: `light` is `["flash", 52, "EV_JACKPOT", "any",
  ["blink", "fast", ["want_jackpot", "nz", 0], null]]`. NEW SHAPE: a `flash`
  rule may carry a fifth element, the rule the lamp follows while it is not
  flashing, and its ARG may be `"any"`. 52 frames is a second and a half.
  The engine has this flash as its own (FLIPPER-SPEC 28); `tools/fftable.py
  prop_list` can now hold it to the record.
- **`spinnerN.state`**: "face while spin_v[N] is 0", then as before. **A
  rule for the engine's `FFJK_SPIN`**: the model keeps `spin_a` where the
  spinner stopped, through a drain and a serve, so a spinner stood edge-on
  or on its back from the start of a ball until next struck.

**The page (`ffui.js`).**

- **Clips**: the seven play on both displays, and the camera frames a
  display for one. `CLIPS-RULE.md` is the rule, for the engine to port; it
  lists what FLIPPER-SPEC 15 and 30 do differently.
- **`Game.forget()`**: everything kept as "the step it happened" is dropped
  in one place, by `restart()` and by `steps()` if the model's clock is ever
  behind the one last seen.
- **The Shift keys**: with both down, Windows sends no key-up for the first
  let go, and the page held that flipper up until the same Shift was pressed
  again. Keys are now held by code, and any key event that says no Shift is
  down drops both. Browser only.
- A message's three seconds do not run while a clip covers the display.
- `build_web.py pack()` keeps a chain of matches (the same format, read by
  the same `unlz`): flipper.html is 283,159 bytes with the clips in, was
  304,566 without them.

**Checked.** `checks.py` ALL HARD CHECKS PASS; `trace_check.js` identical
over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
reversals, and two new standing blocks: every prop, lamp and the moon AS
DRAWN against the records and the model's state over 90,000 frames with 3
games played out, 23 restarts and 127 serves (630,000 poses, 123,860 drawn
lamps; none wrong - and it goes red with the restart's fix taken out, or
the spinner's); and every clip, in that autoplay and staged from every
seventh camera line (199 captures). Not checked: the Hercules poses on a
Hercules, and the page's keys on a Windows keyboard (the lost key-up was
made with synthetic events in Chromium).

## 2026-12-22 - the holds are their clips' length, and the play clocks stop in a hold (the engine must port the second)

The owner's decision: a hold lasts as long as its clip.

- **`HOLE_HOLD` is `tim(420)`** (3.0 s: 420, 360, 300 steps at 140, 120, 100
  a second), was `tim(210)`. **`WORM_HOLD` is `tim(350)`** (2.5 s: 350, 300,
  250 steps), was `tim(100)`. Constants only: an engine that reads them from
  the table file follows.
- **`rules` no longer counts `mode_t`, `save_t` or `skill_t` down on a step
  whose state is `ST_HOLE` or `ST_WORM`** (the state as `rules` finds it,
  after the step's physics). `tilt_m` still counts. **This is a change of
  rule: an engine that ported `rules` before it will leave the trace** at
  the first hold inside a mode, a ball save or a skill shot.
- **The wormhole's clip is 30 frames (2.5 s), was 36**: `clips/ffclips.py`
  drops the first six frames of the tunnel; every frame kept is as it was.
  `blackhol` is 36 frames, 3.0 s, unchanged.
- **`ffui.js restart()` clears `evAt` and every prop's `at`.** A new game's
  step clock starts at 0, and an event time kept from the last game made
  "N steps since the event" negative, so a bumper's lamp stayed lit and a
  stand-up's dark until next struck. `web_check.js` reached a second game
  for the first time with the longer holds and reported it (16,383 lamp
  disagreements; 0 after). **An engine with a new-game key should look for
  the same.**
- Checked: `checks.py` ALL HARD CHECKS PASS (330 minutes of autoplay, stuck
  0, tunnel 0, escape 0; the shot windows are as they were, the autoplay's
  counts move because games run differently); `trace_check.js` identical
  over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
  reversals.

## 2026-12-22 - `FBOX_FIT` is ON (both sides carry it)

- **`FBOX_FIT` = 1** in `ffsim.py`'s constants, and so in the page and in the
  table file (`tools/fftable.py` writes the model's constants). The engine
  reads the constant and builds either box (FLIPPER-SPEC 25).
- **No result moved.** `checks.py` with it on writes a `checks.txt` that
  differs from the one before in the constants line and nowhere else;
  `trace_check.js` is identical over 60,000 steps; `web_check.js` has no
  exception and 0 lamp disagreements. On the engine the step trace matched
  over 60,000 steps a card on all three cards with the switch on both sides.
- `CAP_SCALE` stays 0 and `tools/fftable.py` still refuses a table with it on.

## 2026-12-22 - seventh pass, item 1: NEW EVENT `EV_JACKPOT` = 39 (the engine must port this)

- **`EV_JACKPOT` is event number 39**, added at the END: no existing number
  moved (`EV_BALL_END` is still 38; the event table is one entry longer).
- `rules`, in the `EV_HOLE` branch, emits it in two places and nowhere else:
  1. **`emit(EV_JACKPOT, 2)` immediately after `emit(EV_SINGULARITY)`** (the
     third lock: the 100,000).
  2. **`emit(EV_JACKPOT, 1)` right after `add += 10000`** in the
     `elif S.mode == 2` arm (Gravity Shift running, no lock lit, hole not
     open: the hole is that mode's jackpot).
- The argument is which: 1 the Gravity Shift hole, 2 the Singularity. Both
  are made with the ball held in the hole.
- Nothing else changed: no score, state word, position or velocity. The trace's
  16 snapshot integers are identical step for step; its event lists gain the
  new event where it fires.
- `apps/flipper/music/sfx.map` has the row `EV_JACKPOT 39 jackpot 0
  sting=sjackpot` (the effect's own priority, 6, is the top band).

## 2026-12-22 - eighth pass: props VALUES changed, the record's shape did not; the model did not change

- **`light` rules are now the page's lamp logic** (derived from `ffui.js`
  `lampStates()` and `objective()`, not from names) and the page draws its
  lamps from them; `web_check.js` runs both over 30,000 frames and fails on a
  disagreement. One blink rate (`"fast"`: 23 steps on, 23 off). The wanted
  lamps use derived names defined in `props.json` `derived_states` (`obj`,
  `want_lane`, `want_arrows`, `want_ramp`, `want_jackpot`, `want_bumpers`,
  `want_standups`, `want_lock`, `want_mode`, `hit_bumper_N`,
  `hit_standup_N`, `always`). The engine's overrides of FLIPPER-SPEC 16.3 are
  all in the records now.
- **The card plates show every lamp OFF** (`eh-cga-plate.png`,
  `eh-herc-plate.png`), and pose 0 of every record equals the plate on every
  card: `props.py` asserts it a record a card.
- **Two lamps moved (art only; no collision, region or trigger moved)**: the
  ramp arrow is 50 units down the ramp's axis and 14 pixels left (box 192..216 x 373..391), clear of the upper flipper's
  sweep; shoot-again is below the lower flippers, radius 5 (box 136..160 x 577..589). `props.py`
  asserts neither meets a flipper's swept box and lists what still does.
- `scoopN.state` names the model's own test (region FOOT_L/R and vy > 0); no
  event is proposed.
- Poses redrawn: `hole` open (a white ring inside a dark one), `moonN` hit
  (dark disc, white rim). `bumperN-vga.png` and `scoopN-vga.png` are no longer
  written (`vga` is "lamp" / "none").
- Page only: stand-up lamps are dark (not flickering) while just hit, and the
  inlane flash is 52 steps (13 frames), to match the records.

## 2026-12-22 - seventh pass, item 3: `art/props/` CHANGED SHAPE (an engine reading props.json must follow)

- **Lamp records: `events` and `blink` are gone; `light` replaces them**, a
  rule the engine can carry: `["steady", TEST]`, `["blink", "slow"|"fast",
  TEST, ELSE]` (slow 12 frames on / 12 off, fast 6 / 6; ELSE a TEST or null)
  or `["flash", FRAMES, EVENT, ARG]`. A TEST is `[state word of ffsim.Sim,
  "ge"|"eq"|"bit"|"nz"|"z", value]`. Three derived names are defined in
  `props.json`'s `derived_states`.
- **`bumperN`: `vga` is now `"lamp"`** with `lamp` naming its flash lamp
  record; there is no `bumperN-vga.png` any more. Its struck pose is a whole
  lit cap. **`scoopN`: `vga` is `"none"`** (CGA and Hercules only).
- `slingN`: box is 40 x 29 (was 32 x 29): the kick pose lights the starburst.
- `spinnerN`: five poses `face, threeq, edge, back, blur` (were four).
- `plunger`: three poses `rest, half, full` (were two).
- `moonN`: three poses `away, here, hit`.
- New records: `kick` (the kickback's chevron: `armed, fired`, on
  `EV_KICKBACK`) and `hole` (`shut, open`, with a `light` rule).
- Every `-cga.png` / `-herc.png` strip has empty display glass behind it now,
  like the plates.

## 2026-12-22 - seventh pass, items 2 and 4

- **Three new constants, all inert**: `FBOX_FIT` 0, `FBOX_PAD` 5632,
  `CAP_SCALE` 0. With the two switches at 0 the model is the one ported: the
  trace's snapshots are identical. They are the cheaper-strike proposals of
  FLIPPER-SPEC 12.5 built to be measured (`STEP-COST.md`, section 3); an
  engine need not carry them until one is turned on.
  - `FBOX_FIT` = 1: `flipper_hit`'s box test uses each flipper's own box
    (`bx0 bx1 by0 by1`, relative to the pivot, computed at load: the pivot
    and the tip at every fourth angle unit of the swing, plus `FBOX_PAD`).
  - `CAP_SCALE` = 1: in the stroke's cap, the first pass over the cap sets
    `v = tdiv(v * cap, m)` for both axes (toward zero) and stops.
- **Plates**: `art/eh-cga-plate.png` and `art/eh-herc-plate.png` now have
  EMPTY display glass (every dot off), like `eh-vga-plate.png` (whose glass
  is the single index 80). `ehart.cga()` / `ehart.hercules()` take
  `leds=False` for it. `eh-cga.png`, `eh-herc.png` are unchanged.

## 2026-12-22 - sixth pass (props for the engine) - THE MODEL DID NOT CHANGE

No constant, state word, event, material or region was added, removed or
renamed; the 60,000-step trace is byte-identical; the palette is unchanged
(144 of 160, no new index).

- New tool `sim/props.py` writes `art/props/`: `props.json` (62 records: every
  lamp, and the pixel props - 2 slingshots, 3 bumpers, 2 spinners, the
  plunger, 2 scoop ends, the moon at its 8 places), a strip a prop a card
  (`<id>-vga.png` for pixel props only, `<id>-cga.png`, `<id>-herc.png`),
  `CONTACT.png`, `CONTACT-cga.png`, `CONTACT-herc.png` and `PROPS.md`.
- A record: `id`, `kind`, `x y w h` (world pixels; x and w multiples of 8),
  `herc` (the same box at 640 x 936; x and w multiples of 16), `poses`
  (names, left to right in the strip), `class`, `vga` ("palette" with
  `indices` and `rgb`, "poses", or "sprite"), `events` and/or `state`,
  `bytes` a card. A pose is the plate with the prop in that pose over the box.
- The page draws slingshots, bumpers, spinners and the plunger from these
  records and strips (`DATA.props`, `Game.drawProps`). Lamps were already
  drawn from ehart's lamp table, which is what the records carry.

## 2026-12-22 - fifth pass (step-rate study, plates) - NOTHING AT 140 Hz CHANGED

`build_constants(140)` returns exactly the same dictionary as before and the
60,000-step trace is byte-identical. No constant, state word, event, material
or region was added, removed or renamed.

- `ffsim.build_constants(rate)`: four values that were plain numbers are now
  functions of the rate - `DRAG_SH` (11 at 140 and 105, 10 at 70), `FRIC_N`
  (2 / 3 / 4), `SPIN_DECAY` (6 / 6 / 5), `CAP_K1`, `CAP_K2` (58, 141 at 140;
  scaled like a speed). An engine built for 140 sees no difference.
- New art files: `art/eh-cga-plate.png` (320 x 600, 2 bits) and
  `art/eh-herc-plate.png` (640 x 936, 1 bit): each card's plate WITHOUT
  sprites and with blank displays, the reductions of `eh-vga-plate.png`.
  `eh-cga.png`, `eh-herc.png` and the views are byte-for-byte what they were.
- New: `sim/rate_study.py` (measures the table at any rate) and
  `sim/STEP-COST.md` (the study: 70 and 105 Hz, and a ranked list of what a
  step need not do).
- Page only: `DATA.K70`, `Game.setRate(140 | 70)`, key H and a button.

**The rule from here on**: every constant, state word, event, material or
region added, removed or renamed gets its line in this file in the same edit.

## 2026-12-22 - fourth pass (flipper range, lane assist, cameras, art)

**No format changed**: `eh.table.json` / `eh.table.bin` keep their layout and
every field its meaning; the snapshot is the same 16 integers; no region id,
event number or key bit moved. **But `ffsim.py` has new physics an engine port
must add**, all of it in the two flipper routines:

### 1. A stroke's speed cap (new state: `fcap[3]`, one word a flipper, 0 = none)

- `flipper_hit(i)`, right after `u` and `wv` are computed (past the box test,
  before the hit test): **if `fd[i] > 0` and `fcap[i] == 0` and `CAP0 != 0`**,
  set `uu = max(u, 0)` and
  `fcap[i] = CAP0 + (uu*CAP_K1 >> 8)` when `uu <= CAP_U1`, else
  `CAP0 + (CAP_U1*CAP_K1 >> 8) + ((uu - CAP_U1)*CAP_K2 >> 8)`.
- `flipper_hit(i)`, in the `vn < 0` branch after the grip lines: **if
  `fd[i] > 0` and `fcap[i] != 0`**, while `fcap[i] < VMAX` and the ball's speed
  measure `m` (the same max + 3/8 min that `clamp` uses) is above `fcap[i]`,
  take 1/8 off `vx` and `vy` (`v -= shr(v, 3)`).
- `flippers_move`: after `fd[i] = p - p0`, **if `p <= p0` then `fcap[i] = 0`**.
- `flippers_move`, key held, after the `W_UP` limit: **if `fcap[i] != 0` and
  `WCAP_K != 0`**: `wl = max(WCAP_MIN, fcap[i]*WCAP_K >> 10)`; `w = min(w, wl)`.
  A capped stroke is a slow stroke.
- New constants: `CAP0` 230, `CAP_U1` 2048, `CAP_K1` 58, `CAP_K2` 141,
  `WCAP_K` 17, `WCAP_MIN` 4. `CAP0 = 0` switches all of it off and gives the
  third pass's flipper exactly. `fcap` is not in the snapshot.

### 2. `G_LANE` 4 -> 1

The branch in `forces` is live again: a ball RISING in an orbit lane gets
`G_LANE`, anything else `G`.

### 3. Table content (rebuild anything derived)

- `standups` 3 and 4 are at (240, 124) and (254, 108) (were (56, 382), (70, 370)).
- Art only: the ramp's mouth (no brass line; posts, a shadow, a bed that fades
  to deck) and new palette-cycle pixels in the lower table - all on indices of
  cycles that already exist (see `art/PALETTE.md`); 144 of 160 as before. The
  raw art files and the plate changed; collision did not, apart from the two
  stand-ups.
- New art file `art/eh-cycle-base.gif` (the BASE framing with the cycles turning).

### 4. Page only (`ffui.js`, `build_web.py`)

- Five cameras, key K or the button; `Game.camMode` survives a restart.
  `FFUI.CAM_MODES` names them. The third pass's is mode 4 and the default.
- The soft-start trial (key T) is gone; `W_SOFT` / `ACC_UP2` stay inert.

## 2026-12-22 - third pass (camera, roll, tap, bent orbits)

**No format changed.** `eh.table.json` and `eh.table.bin` keep their layout
and every field its meaning; the snapshot is the same 16 integers; no region
id, event number or key bit moved. What a reader must know:

### The table's CONTENT moved (rebuild anything derived from it)

- `ehlayout.py`, both layouts:
  - `orbits` rectangles end at line 350 (were 410): the straight lane. Below
    it the lane is the bend.
  - `orbit_feet` keeps its keys (`top`, `r`, `sweep`) and is now the lane's
    whole OUTER WALL below `top`: top 350, r 130, sweep 38 (was a short scoop:
    412, 60, 33). Still a one-way wire (the "oneway" patches `orbit foot
    left/right`).
  - **`orbit_flare` is gone; `orbit_inner` (degrees) replaces it**: the inner
    guide follows the bend's centre for that many degrees and stops.
  - `spinners` are at line 344 (were 410).
  - `wormholes["B"]` is at (88, 402) (was (226, 420)): it crossed the table.
  - `standups` 3 and 4 are at (56, 382) and (70, 370) (were (70, 404), (90, 394)).
  - `ramp_mouth` is (34, 20, 92) (was (18, 10, 48)): a wider, longer funnel.
- `ehart.py`: `foot_arc()` and `orbit_guide()` return the bend (more points);
  new helper `orbit_mouth(L, side)`; the orbit arrows sit at the mouths.
- Regions `FOOT_L` / `FOOT_R` (ids 31, 32, unchanged) are the inside of each
  bend, not a rectangle. `SPIN_*` and `ORBIT_*` follow the `orbits` rectangles.

### Physics constants (`ffsim.build_constants`)

- `FRIC_N` 5 -> 2 (the grip was a brake).
- `G_LANE` 0 -> 4, equal to `G`: the crutch is retired. The name and the
  branch in `forces` stay so nothing breaks; both can be deleted.
- **New: `W_SOFT` (0) and `ACC_UP2` (= `ACC_UP`)**. A held flipper gains
  `ACC_UP` a step while its rate is below `W_SOFT`, `ACC_UP2` above. With the
  shipped values that is the old single ramp. An engine that ignores them is
  correct.

### Physics behaviour

- **A flipper let go loses its upward rate at once**: in `flippers_move`, on a
  step with the key up, `if w > 0: w = 0` before `w -= ACC_DN`. (It used to
  coast up while the rate ran down.) This is the one line an engine port
  must add.

### Page only (`ffui.js`, `build_web.py`; nothing an engine reads)

- The camera is a new state machine (`CAM` has new keys; `moveCamera`).
- One sprite render per flipper pose (a pose's box used to take in the tip of
  the flipper opposite: the stray red light). `build_web.py` asserts every
  pose is one connected shape.
- Keys P R C L I B T are taken from the browser; on-screen toggle buttons;
  the canvas takes focus; a tap shorter than a refresh still gets one step.
