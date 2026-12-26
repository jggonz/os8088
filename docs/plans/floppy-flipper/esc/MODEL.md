# ESCAPEMENT: the model

What `esim.py` does, in words and numbers, for whoever ports it to the 8088 and writes
its section of [FLIPPER-SPEC](../../../FLIPPER-SPEC.md). `esim.py` is the reference;
where this file and it differ, it is right. The rules are [DESIGN.md](DESIGN.md)'s
section 3; section 6 here lists every place where the model chose.

| file | what |
|---|---|
| `elayout.py` | every position, once. `layout()` is the numbers, `build()` the shapes |
| `etable.py` | those shapes -> `escapement.table.json` + `.bin`, and `escapement-collision.png` |
| `esim.py` | `ESim(ffsim.Sim)`, `erules()`, `build_constants(rate, table)` |
| `esim.js` | its port, over `../sim/ffsim.js` |
| `etrace.py`, `etrace.js` | make and check the traces: 60,000 steps at 140 a second, 20,000 each at 120 and 100, 1,000 with a lodged ball. 75 integers and the events after every step, identical; between them every one of the 52 kinds of event. The recorder refuses if not. The trace is 19MB, in the machine's temporary directory |
| `echecks.py` | the proof: writes `echecks.txt`. Two minutes on 4 cores |

After moving anything in `elayout.py`: `etable.py`, `echecks.py`, then
`etrace.py --find` (its games are other games whenever a wall moves) and
`etrace.py && node etrace.js`.

## 1. Formats

Event Horizon's, unchanged (`../sim/ffsim.py`'s docstring, FLIPPER-SPEC 12.1): true
units, positions 16.8 (32 bits), velocities signed 8.8 a step, angles 1,024ths,
normals 1.14, a byte a cell of 2 pixels by 2 LINES, a region byte a 4 x 4 cell.

- **One level. The map is 160 x 320 cells, 51,200 bytes; the regions 80 x 160, 12,800.**
  The row is `(y >> 2) * 54,613 >> 23`, as in the other two. The latch is 169 bytes, a mouse 68.
- **State**: 200 bytes, words but for `x`, `y`, `score`, `t`, `px`, `py`; and the ring, 656
  more (section 4, "Time turned back"). Every word stays inside 16 bits and every product
  inside 32, asserted over 1,600,000 steps. `phase` is unsigned; the ring's words too.
- **On the rail** a speed is 5.11 a step, not 8.8: gravity's share of an easy slope is
  2 to 4 there and would be nothing in 8.8. A place on a segment is 8.8 in a signed
  word, so no segment is over 110 units.

**Region ids, in the order the step tests them:**

| ids | what | asked |
|---|---|---|
| 0 | nothing | |
| 1; 2 to 4; 5 to 10; 11 to 13; 14; 15; 16 | her head; the cups; the keys; the levers; the box's lid and end; the clock's under side; the board | only inside `move`, at the place that was hit: which thing it was. Never on the floor's side |
| 17 spinner, 18 vane, 19 the left drop, 20 ramp, 21 siding, 22 round the clock, 23 run, 24 the catch, 25 drain | | on the step the ball comes onto it |
| 26, 27 wheels; 28 the cuckoo; 29 the pendulum's sweep | a round body to test | every step |

So one compare, "is it the region it was, and under 26", ends most steps.

**Materials**: 1 wall; 2 a thing that is HIT; 3 a kicker. The base calls 2 rubber. Here
`E_RUBBER` = `E_WALL`, so it bounces as wall does and says what was hit.

## 2. A step

As `ffsim.Sim.step`, with these in its places. In brackets, the test in front.

1. `flippers_move`, 640K's (none off its rest and no key: return).
2. `ST_OVER`: return. `nudge_cool`.
3. **The pendulum**: `phase += W`, a word that wraps (`ST_FREEZE`: not; `ST_BACK`: `-= W`).
4. `ST_PLAY` or `ST_RAIL`: every 4th step (`t & 3` = 0) `keep()` the place; then `ride`, or
   the nudges and `ball_step`. Any other state: `held`.
5. `erules`: `tenth` counts down in `ST_PLAY` and `ST_RAIL`; at 0, all the clocks. Then `tilt_m`.
   Then the step's events, if any.

`ball_step`: gravity, drag, clamp (**no region has a force**: no test at all); the inherited `move`,
once or in two halves, with `soft_touch` after each; the flippers of ONE band; the region; a round
body (id 26 up); clamp; the pinch test; what the region means, if it is new.

**What it enters** (`echecks.py integers`), of a loose ball's steps, 73% of all: a flipper's band 33%
(the pair at the foot, two tests, 12%), a flipper off its rest 13%, the sweep 1.5%, a wheel's
region 1.2%, the cuckoo's 0.3%, a new region 1.6%, the mice's box 0.2%, an event 1.5%, the end
of a tenth 8.3%. 640K has 44, 18, 17 in the forces, 12 in a round body, 2 in the bank and 2% events.

**The arithmetic, a step** ("rounded": one `r14`/`r16`/`r8`, one product or the sum of two; mean, worst):

| step | rounded | cells looked at |
|---|---|---|
| nothing near | 0.0, 13 | 2, 2 |
| a flipper near | 2.7, 23 | 2, 23 |
| **a flipper strikes** | **16.5, 34** | 2, 3 |
| a wheel | 13, 13 | 2, 3 |
| the bob | 10, 15 | 2, 3 |
| a wall or a thing hit | 3.4, 19 | 3.2, **23** |
| the rail | 2, 4 | 0 |
| held, or going back | 0, 4 | 0, 1 |

The dearest step is a strike, as in the other two tables; next the inherited `move` when it must push
the ball out (20 tries). **Nothing was timed**: no 8088 has run this. By FLIPPER-SPEC 73.4's
free flight (640K's 4.3k clocks) this one should be a little under it: no forces to choose, and one clock
where that has four.

**Inherited as they are**: `line`, `dir64`, `emit`, `flipper_hit`, `bounce`, `move`, `clamp`. **640K's, line for
line**: `flippers_move`, `disc_hit`, `chip_soft` (here `soft_touch`), the bands, `legs`. `region` has its own bound
(12,800). `cell` is this table's: the map, then the latch, then the mice. `move` was kept by giving regions the
names it reads: `BUMPER1..3` the cups, `SLING_L` her head, `STANDUP1..STANDUP4` the first and the last of the
twelve things that are hit (it compares the two ends only), `drops` the mice, `gate` 0 the latch shut.

## 3. The states

| state | | leaves it |
|---|---|---|
| `ST_PLAY` 0 | a loose ball | |
| `ST_WAIT` 1 | in the shaft; `charge` counts the steps a key is down | the key let go |
| `ST_CARRY` 2 | along `launch` or `under` | its last leg |
| `ST_DRAINED` 3 | lost, or given back by the save: `SERVE_T`; a tilted ball, the tilt's clip | `serve` |
| `ST_OVER` 4 | | |
| `ST_RAIL` 5 | riding | an end, a trapdoor |
| `ST_BOX` 6 | in the music box, 2.4 s; 3.6 s for the ball that wakes the music | its hold: thrown at the claw |
| `ST_FREEZE` 7 | everything stopped, the pendulum too | its hold: then what it stopped goes on |
| `ST_CATCH` 8 | in the sprung cup: `well` 1 a save, 0.55 s; 2 a turn back, 0.9 s | its hold |
| `ST_BACK` 9 | time runs back | the places are used up |

0 to 4 and 7 are 640K's numbers.

**A freeze keeps what it stopped** (`fz_st`, `fz_t`, `fz_clip`: state, timer, clip). It must: the fifth job can be
done by the lid, by the run or on the rail, and MIDNIGHT then stops a ball that is held, carried or riding.

**`clip`**: 0 none, 1 stopped, 2 wound, 3 run, 4 lid, 5 back, 6 midnight, 7 runs, 8 missed, 9 tilt, 10 gameover. A hold is its
clip's length rounded up to a whole step. `lid` is the word for the whole of the box's hold: its last picture is the page of the songs.
`back` loops.

**The clocks** are tenths of a second (14, 12 or 10 steps, exactly) and run in `ST_PLAY` and `ST_RAIL` only, so every one of them
waits while the ball is held, carried, going back or in the shaft. A tilted ball's do not run. Only the step that ends
a tenth looks at them: `save_t hunt_t stroke_t hoot_t board_t bird_t song_t latch_t mice_t slip_t mid_t`, in that order.

## 4. The mechanisms, exactly

Constants at 140 / 120 / 100 steps a second. What is not listed is `ffsim.build_constants(rate)`'s own; what this
table has no use for is taken out of `K`.

**The flippers.** `W_UP` = `ACC_UP` = 18 / 21 / 25: the stroke is at its full rate on its first step (162 in 9 steps, 64 ms).
`CAP0` 0: nothing caps what a stroke throws. `FRIC_N` 1 at every rate. All three are constants the
inherited code reads already; Event Horizon's are 26 by 5s, 230 and 2. Section 5 says why.
`FRIC_N` 1 goes the engine's long way (`.grip`, a `mul`); it wants the short one too, which
is no multiply at all: `t >> 7` toward zero.

**The launch.** `charge` counts to `PULL_MAX` 126 / 108 / 90 (0.9 s). Let go: `launch`, 1.33 s in 8 legs, to (232,30), and there
`vx = -(LAUNCH_V + (charge * PULL_K >> 8))`, `LAUNCH_V` 48 / 55 / 67, `PULL_K` 201 / 273 / 393, `vy = LAUNCH_VY` 329 / 384 / 461:
26 to 80 units a second left, 180 down. It drops on the clock's head and rolls off: to the right for a pull under
about a quarter, else to the left.

**Paths** are 640K's legs, `[steps, dx, dy]`, the end of each snapped to its point. `under` is 1.17 s in 5, out at (20,178) with
`POPUP_V` 37 / 43 / 51 to the right.

**The rail** is 30 segments in one list: siding 0 to 2, up 3 to 5, left 6 to 16, right 17 to 29. Each has its foot
(`x`, `y`), its direction up the piece (`ux`, `uy`, 1.14), `len` (8.8) and what is past each end (`fwd`, `bck`).
`SEG_G` is its share of gravity (0.72 of it, times the slope), one word a segment a rate, never under 2: no segment is
level. A step:

    v += SEG_G[seg];  v -= shr(v, 11);  s += (v + 4) >> 3
    past len, or under 0: the join.  Else  x = X + r14(ux * s),  y = Y + r14(uy * s)

- `fwd`, `bck`: 0 the next segment, or the one before (`s` less, or plus, a length). 1 the points: the first of `right` if `points`,
  else of `left`. 2 HOME: off with half its speed. 3 UP: off with five eighths, and put at `up_out` (177,41), because the
  piece ends inside the dome's wall. 4 the foot: off as it is, ROLLBACK. 5 back over the points: always down `up`, whichever way it came.
  8, 9 a trapdoor.
- **A trapdoor is always at a join** (the compiler cuts the segment there), so it costs a riding step nothing. Trapdoor i is
  open when `dest` = i, and the box's not while a song plays. Open, going either way: `leave` with an eighth
  (`v >> 6` in 8.8), at least `TRAP_VY` 55 / 64 / 77 down.
- No segment is shorter than the fastest step, so a step crosses one join at most.
- **Boarding** is at `s` = 512: the ramp with `-vy` if it is over `RAMP_MIN` 219 / 256 / 307; the siding, if `vx` and `vy` are both
  past `SIDING_MIN` 110 / 128 / 154 up and left, with the speed as `clamp` measures one. No root.
- **The points**: a lever sets them. Under a riding ball the flipper keys throw them. When the ride ends they go back
  to the lever's. `POINTS(i)` is said whenever the blade moves, by whatever.

**The pendulum.** `phase >> 8` is one of 256 places. `bob.path` has 128, `[dx, dy, qx, qy]`: the bob from its pivot, and how
far it goes in 256 of the phase. The other half is the mirror: `dx` and `qx` turned round. `W` is `NIGHTS[row][11]`:
234 / 273 / 328 on night 1 (2.0 s), to 360 / 420 / 504 from night 6 (1.3 s). Its speed is `r8(qx * W)`, worked out only when it is
hit. The bounce is `disc_hit`'s with that speed taken off first, half again (`E_BOB` 128), no kick.

**The wheels.** On the rim: the bounce (`E_WHEEL` 115; none under `REST_V`), a kick `k` = 110 / 128 / 154 along the normal if it met harder than
`WHEEL_MIN` 73 / 85 / 102, and the pull round, `g = r8((WHEEL_V - vt) * 90)` where `vt` is the speed along `(-ny, nx)`:

    vx += r14(k * nx - g * ny);   vy += r14(k * ny + g * nx)

`WHEEL_V` +-347 / 405 / 486 (190 units a second). `bounce` has the first speed into the surface already; the port need not make it twice.

**The mice** are drop targets of the inherited `move`, three places of one patch, 11 rows apart, two of which can share a cell: the first that is up answers.
Touched at all, one falls (`soft_touch`). A blow on the board (region 16, either side of it) takes the nearest that is up, not within 0.3 s of the last.
All three down: `gate` = 0 for the night's time, and the mice back in 20 s, or once the ball is 2 cells clear of them.
**At midnight they are out**: MIDNIGHT with a mouse down sets `mice_t` to 1, and so does the third mouse caught while `mid` is set. So they
are up a tenth after the freeze, and straight back each time, once the ball is clear. No new word.
The last mouse caught in a tilt is no rule's; the drain then sets `mice_t` to 1, and they are out with the next ball.

**Kickers**: cup `BUMP_V` 512 / 597 / 717; her head `SLING_V` 256 / 299 / 358 from `SLING_MIN` 37 / 43 / 52 up; the cuckoo, a disc
of 9 + 8, `BIRD_V` 400 / 467 / 560 and `BIRD_E` 166, while `bird_t` runs. `KICK_MIN` = `REST_V`: whatever bounces, counts.

**The catch** takes a falling ball as it comes onto region 24 if `save_t` or `back` is not 0, and puts it at (22,606). A save springs it
up at `SPRING_V` 951 / 1109 / 1331.

**Time turned back.** `keep()` puts two words in the ring of 164 every 4th step, which is once a frame:

| | first word | second word |
|---|---|---|
| loose | `x >> 1` (128ths) | `y >> 2` (64ths; never as much as C000h) |
| riding | `s` | C000h + the segment |

- It goes back through `REWIND` 161 / 138 / 115 places, or as many as there are since the ball was served: 55 frames of the clip, rounded up to
  a frame, 4.60 s. A place takes 4 steps: `dx = (there - here) >> 2`, the 4th step snapped. A riding place is worked out
  from its segment. The places gone through are used up.
- **Let go**: `v = shr(newer - this, 3)`, half the mean speed between the last two places. Over `JUMP` (4 x `VMAX`) either way it was being
  held between them, and it is let go at rest. **If it was riding, it rides on at its whole speed**, the
  difference along the segment, as in the played table.
- If a mouse or the latch stands at that place now, one place more, until it is free.
- k = 4 because a place a frame is what the eye saw the first time; the corner of a bounce is cut by a few pixels.
  A place every 2nd step would be 1,300 bytes and was not needed.

**A lodged ball** (`ball_search`, at the end of a tenth): loose, every flipper down, both speeds under 32 / 37 / 45: `still` counts, and
at 15 it is pushed 200 units a second up and 60 to a side. Without it a ball stayed for ever at (142,172), between the third cup and
the board, twice in 860 hours. It says no event.

**The rules** read the step's events in order and may add to them. `TARGET(n)`, `HEAD` and `DRAIN` are the
code's own; the rules turn them into `KEY LEVER STRIKE GRAB MOUSE`, `HOOT`, and `SAVED TURNBACK LOST` on the same step.

**A night's numbers**, `NIGHTS[row]`, 12 words: what each of the five jobs needs, save, latch, slip, every how many jobs a turn back,
how many held, midnight, W. From the sixth on they are the sixth's.

**What she asks for** (`next_job`): the next open job, round the five, that can be gone on with now. Not the music while the box is shut (`song`, or a
ball in it), nor the mice while `drops` is 0. If none can be, the last open one met: the one she asks for already, if it is open. When a job becomes so
while she asks for it (a ball in the box that does not end the job; the third mouse of a night that wants more) she asks for another in the same
step (`pass_over`). She does not turn back by herself.

**A job done** (`job`) pays 20,000 if `ask` is that job at that moment, else 10,000, and only then is the next asked for. **JOB's argument says
which**: the job in bits 0 to 2, and `ASKED` (8) if it was the one she asked for. The display takes the points from that, doubled while `song` is
set; it need not watch the score or remember `ask`.

**The box's hold** is `HOLD_BOX` 336 / 288 / 240. If the ball that goes in counts towards the music job, ended by it or not, `HOLD_WAKE` 168 / 144 / 120 more, added to `timer`
in the same step, after `job`. Not when the job was done already, nor for the night's fifth job (then `mid` is set, and
the freeze comes first). The keys choose from the first step either way. The display needs a flag of its own for it (set by GRAB with the job open, or by JOB while the state is `ST_BOX`): from `timer` alone the two holds cannot be told apart once it is under `HOLD_BOX`.

## 5. What had to be tuned, and why

At first the model had Event Horizon's flippers and the played table's numbers. It played differently in three ways:

| what | was | is | why |
|---|---|---|---|
| the stroke | gains 5 a step up to 26, and capped by where the ball is | 18 at once, no cap | the played stroke is one speed. With the cap a flip a little early lobbed the ball back to the drain; the run was visited a third as often, the spinner half |
| the grip | 2/128 a step | 1/128 | a ball came off the claw at 70 units a second, not 110, fell short of the right wheel and went down the middle: 28% of the claw's flips and misses were lost, against 3%. Now 7% |
| the launch | 90 to 420 units a second along the dome | 26 to 80, and 180 down | the played ball is let go INSIDE the dome's wall, and its first step takes most of its speed: whatever the pull, it drops on the clock and trickles off. Let go free at the speeds DESIGN gives, 32 of 126 pulls went straight to the drain with no key pressed (played: 3). Now 13 |

Positions that moved: the launch's end from (232,24) to (232,30), and where the ball leaves the right piece, (177,41) for the
rail's own end (172,36). Both were inside a wall. The solid parts have insides, and everything outside the case is
solid. Nothing the pictures draw has moved.

## 6. Choices DESIGN.md left open

- **MISSED stops the table** for its clip, as MIDNIGHT and RUNS do.
- **A tilted table** takes nothing (ramp, siding, run, box, catch), scores nothing, and its ball gets no save and no turn back.
- **Lengths in tenths** are rounded down by up to one: a cool-down of 0.4 s is 0.3 to 0.4.
- **The save** is counted in play, so a launch does not eat it. The cuckoo gives the night's save and 5 s.
- **A slip** counts from the lever, or from the night's beginning if the lever was struck before.
- **Points** are the played table's. The score stops at 9,999,999.
- **Flippers go on moving while time runs back**, touching nothing; the played table's stand still.
- **Events added**: `TARGET`, `HEAD`, `DRAIN`, as above.

## 7. Measured (`echecks.txt`)

**Hard checks**: STUCK, TUNNEL, ESCAPE 0 in 60 hours of scripted play at three rates; and 0 in 665 hours more in `esim.js`, on every
night (a scratch script, not kept; before the rules of ROUND7.md, and not run again). Every case of `tstory.js` holds at each rate.

**The player who fumbles**, `tclumsy.js`'s. The played table over 160 games, the model over 40 to 80 (100, 120: 40); midnights in 40 games:

| misses | | a ball, median (mean) s | a game, min | jobs a game | midnights, won | lost left, middle | score |
|---|---|---|---|---|---|---|---|
| 10% | played | 144 (226) | 12.3 | 19 | 127, 65 | 40, 53 | 1,237,950 |
| | 140 | 131 (228) | 15.0 | 19 | 122, 74 | 30, 55 | 1,399,050 |
| 25% | played | 51 (88) | 3.6 | 5 | 36, 16 | 25, 95 | 232,850 |
| | 140 / 120 / 100 | 53 / 71 / 52 (99 / 107 / 76) | 4.2 / 4.8 / 3.7 | 6 / 6 / 4 | 40, 20 / 39, 19 / 16, 7 | 20, 100 at 140 | 387,850 |
| 40% | played | 33 (46) | 2.2 | 4 | 9, 2 | 20, 100 | 115,800 |
| | 140 / 120 / 100 | 35 / 45 / 34 (47 / 53 / 40) | 2.3 / 2.4 / 1.9 | 3 / 4 / 2 | 8, 1 / 9, 1 / 1, 1 | 14, 106 | 124,150 |
| 55% | played | 23 (32) | 1.5 | 2 | 2, 0 | 24, 96 | 61,800 |
| | 140 / 120 / 100 | 30 / 33 / 27 (35 / 38 / 34) | 1.7 / 1.7 / 1.5 | 2 / 2 / 1 | 2, 0 / 1, 0 / 1, 0 | 10, 110 | 54,700 |

Of the jobs done, the one she asked for: 41, 37, 27 and 20% at those four, by a player who aims at nothing. (The played table's scores have no such bonus.)
At 10% a ball's median moves between 60 and 150 s from one 40 games to the next; the mean is the better figure.

**What each flipper hits first**, `taim.js`, %, at 140:

| | played | model |
|---|---|---|
| top | cup 51, box 20, clock 18, mouse 3, round 1, nothing 7 | cup 50, box 20, round 17, mouse 6, nothing 7 |
| claw | wheel1 19, clock 17, siding 17, bob 13, mouse 7, vane 3, lost 3, nothing 16 | siding 19, wheel1 17, clock 14, bob 13, lost 7, mouse 5, vane 4, nothing 16 |
| left | lost 31, wheel1 21, ramp 17, key 9, wheel0 6, nothing 12 | lost 30, wheel1 20, ramp 15, key 10, wheel0 7, nothing 14 |
| right | lost 35, wheel0 24, lever 17, key 4, nothing 11 | lost 32, wheel0 25, lever 13, key 5, mouse 3, nothing 18 |

(The played "clock" is any touch of it. The top flipper's are touches of its side, on the way round.)

**Catches**, of 40, played and then the model at 140 / 120 / 100: claw 38, 38 / 38 / 38; top 38, 35 / 36 / 36; left 36, 33 / 35 / 34; right 35, 32 / 34 / 32.

**The box's throw** lands on the claw 6 of 6 and can be held there 6 of 6, from 216 to 236 units a second (its own is 230), at each rate.

**Going back**: let go with 0.51 of the speed it had there (10th 0.49, 90th 0.52), never inside anything.

## 8. What is weak

- **At 100 steps a second the table is harder**: at 25% misses a ball is a quarter shorter than at 120, and midnights come and are won least there.
- **The claw loses twice as many as it did when nobody flips it in time** (7% for 3), and 13% at 120.
- **The two bottom flippers and the top one hold three balls in 40 fewer** at 140.
- **Touch is generous where the played table was not**: a mouse goes at any touch, however soft.
- The players are scripts. They say nothing about fun.
