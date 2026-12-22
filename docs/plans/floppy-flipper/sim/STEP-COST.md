# What a physics step costs, and what it need not

A study for the engine (2026-12-22). Nothing here changes the default model:
the 140 Hz constants are identical and the 60,000-step trace is byte-identical
to the one before this study. Measured figures are from `rate_study.py`; clock
figures are ESTIMATES against the engine's own breakdown of a free-flight step
on the 4.77 MHz machine (13.5k: 2.5k before the ball, 3.5k forces and move,
2.8k three flipper tests, 3.8k moon + pinch test + region chain, 0.9k rules).

## 1. Half the step rate

`ffsim.build_constants(rate)` now scales everything: speeds by 140/rate,
accelerations by its square, timers by rate/140, and - new - the per-step
FRACTIONS (drag `DRAG_SH`, flipper grip `FRIC_N`, spinner decay `SPIN_DECAY`)
and the cap slopes `CAP_K1`/`CAP_K2`. Geometry (`SUB_V`, `SKIN`, push-out)
does not scale and must not.

`python3 rate_study.py 140 105 70`, 12 autoplay games each, one cradle:

| | 140 | 105 | 70 |
|---|---|---|---|
| stuck / tunnel / escape | 0 / 0 / 0 (92 min) | 0 / 0 / 0 (112 min) | 0 / 0 / 0 (54 min) |
| top speed, units a step | 6.1 | 8.2 | 12.2 |
| hardest flip, units a second | 819 | 812 | 803 |
| 450 lines up, s | 0.90 | 0.83 | 0.79 |
| roll down a resting / held flipper, s | 0.58 / 0.72 | 0.68 / 0.83 | 0.69 / 0.84 |
| catch and hold | 23 of 24 | 24 of 24 | 24 of 24 |
| ramp window, ms (longest run) | 50 | 48 | 29 |
| right / left orbit window, ms | 43 / 14 | 10 / 10 | 29 / 29 |
| hole (left / right flipper), ms | 7 / 14 | 10 / 10 | 14 / 14 |
| HORIZON, ms | 93 | 95 | 71 |
| tap 60 / 100 / 150 ms, ball 4 units out: lines risen | 7 / 33 / 81 | 13 / 45 / 85 | 19 / 76 / 104 |
| the same, 8 units out | 77 / 259 / 259 | 160 / 320 / 320 | 293 / 293 / 293 |

(These windows are one cradle and "first thing met", stricter than
`checks.txt` (g); read them across the row, not against that file.)

**No new swept test was needed.** The model already moves in two halves when
the ball is faster than 7.5 units a step (`SUB_V`, never reached at 140). At
70 Hz that happens on 10.7% of steps: one more move and map lookup on those
steps, about +0.3k clocks a step on average. With it nothing crossed a wall,
a wire, a flipper, the ramp's channel or a target in 54 minutes of autoplay.
That is a short run; the 140 Hz model has 334 minutes behind it.

**It is not the same table.** At 70 Hz a stroke is 4 steps instead of 9 and a
step is 14 ms, so every window is a whole number of 14 ms steps (the orbits'
are two steps), the hub's soft zone is coarser (8 units out is already a
293-line shot whatever the tap), the roll is a fifth slower, and autoplay balls
are about 40% shorter. It plays; it would need its own tuning pass to play
like the 140 Hz table. 105 Hz is the worse trade: three steps a frame do not
divide a 70 Hz refresh, and with straight scaling the orbits' windows fall to
one step.

The page has the trial: key H or the button "physics 140 / 70 steps a second".

## 2. A cheaper step at 140, ranked

Result-preserving = same numbers every step, no new trace, engine-side only.

| # | what | saving a free-flight step | results |
|---|---|---|---|
| 1 | ONE row test before the three flipper tests: outside the lower pair's band and the upper flipper's band, skip all three (and zero the three `fside` bytes once on leaving). `flipper_hit` already returns there; this skips getting that far | 2.3k of 2.8k on about 70% of steps: ~1.6k | preserved |
| 2 | Keep `cx`,`row` from `move`'s last lookup and reuse them for the region lookup and the bank test: the line conversion (`* 54613 >> 16`) is paid once a step, not three or four times | ~0.5k | preserved |
| 3 | The pinch test (`cell` at the end of `ball_step`) only when a flipper or the moon displaced the ball this step, or `move` ended on its push-out limit; otherwise `move`'s own last lookup already answered it | ~1.0k | preserved |
| 4 | The region chain: leave at once when the region is 0 or unchanged and not one of the per-step ones (WELL, FOOT, ORBIT, ramp); dispatch the rest through a jump table | ~0.7k | preserved |
| 5 | `flippers_move`: a flipper at rest with its key up does nothing: one test each instead of the whole body | ~0.6k of the 2.5k | preserved |
| 6 | `rules`: return at once when the step raised no event and no rule timer is running | ~0.6k of 0.9k | preserved |
| 7 | The moon: one row test (the ball's line against the moon's arc) before its box test | ~0.4k | preserved |
| 8 | The second `clamp` only on a step with a flipper, moon or kicker contact | ~0.15k | preserved |
| 9 | Cooldowns as deadlines (`t` compared with a stored step) instead of a decrement each | ~0.2k | preserved |
| | **sum, result-preserving** | **about 5.8k of 13.5k** | |
| 10 | 70 steps a second | half of everything, +0.3k for the half-moves | CHANGES: section 1 |
| 11 | Positions in 16.6 (720 units x 64 fits 16 bits) instead of 16.8 in 32 | ~0.6k | changes: new trace, re-port, map and tables re-derived |
| 12 | The line as a table of `y >> 8` instead of a multiply | ~0.4k | changes: walls move by under a unit at row boundaries |
| 13 | Spinners and their decay once a displayed frame | ~0.3k while one spins | changes event timing inside a frame |
| 14 | Drag every fourth step at four times the fraction | ~0.15k | changes |

Not worth touching: the multiplies inside a flipper's box (they run only
there, and the fan of shots is made of them), `dir64` (a table already), the
well's pull (region-gated already).

Nothing was restructured in `ffsim.py` / `ffsim.js`: rows 1-9 are orderings of
tests the engine can make without the reference changing, and a reference
that is being ported line for line is worth more still than tidy.
