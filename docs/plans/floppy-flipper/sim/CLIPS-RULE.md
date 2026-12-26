# Event Horizon: when a clip plays, and where the camera goes

> The page this file speaks of was `sim/flipper.html`, with `ffattract.js`, `ffhelp.js` and
> `web_check.js`; since 2026-12-23 it is `../web/` (`web/tables/event-horizon/table.js`, checked by
> `web/webcheck.js`). The rule below is the same.

This is what `ffui.js` does with the display's seven clips (`../clips/`), written
so that an engine can port it line for line. The functions are `steps` (the
part headed THE CLIP), `ballHeld`, `clipFrame`, `clipTarget`, `moveCameraTo` and
`drawDisplays`. `web_check.js` holds the page to it (the last two blocks of its
output). The owner's rule is the plan's section 5.2 (2026-12-22).

## Words

- A **step** is one step of the model (`ffsim.py`); `RATE` is steps a second
  (140, 120 or 100 by card). A **frame** is a game frame, `STEPS` steps (4).
- **Line** means a line of the picture; the numbers below are VGA's (a view
  of 200 lines on a table of 600). On another card every length is that
  card's: its view, its displays' boxes, its camera constants.
- A display's box is `x0 y0 x1 y1` (`eh.table.json`, `displays`): lines
  `y0` to `y1 - 1`. Event Horizon's are 158 to 206 (upper) and 448 to 496
  (lower).
- `VIEW` is the view's height (200). `top` and `bottom` are the first and
  the last framing (0 and 400). `cam` is the view's top line.
- The camera's own constants, as they are: `KEEP` 28, `SHOW` 8, `CHASE` 24
  lines a frame, `TURN` 12 frames.
- `ART` is 6 lines: a display is shown with its frame (4 lines above and
  below the dots) and two lines of the table beyond it, on the owner's word
  (2026-12-22: at the dots' own edge the panel "looks cut off even though
  it isn't").
- **A display is whole in view** when `cam <= y0 - ART` and
  `cam + VIEW >= y1 + ART`, which is `y1 + ART - VIEW <= cam <= y0 - ART`:
  12 to 152 for the upper, 302 to 400 for the lower (442, past the last
  framing).

## No ball moves

`held` is true when the state is not `ST_PLAY` (the hole, a wormhole, a ball
lost and not yet served, the game over), or when the ball lies at rest in the
plunger lane, by the model's own test for a plunger that may charge:

    gate != 0  and  y > plunger.rest_y - PL_REST  and  -64 < vy < 64

It is read once a step, after the step. A ball served is at rest at once
(checked: 600 idle steps after a serve, never false); the step the plunger
lets go it is false.

**A timed hold** is state `ST_HOLE` or `ST_WORM`: the model lets the ball go
after `HOLE_HOLD` (3.0 s) or `WORM_HOLD` (2.5 s).

## Which event asks for which clip

Read from each step's events. If one step holds more than one, the first in
this table wins:

| order | event | clip | frames | seconds |
|---|---|---|---|---|
| 0 | `EV_SINGULARITY` (the third lock) | `singular` | 30 | 2.50 |
| 1 | `EV_JACKPOT` with argument 1 (the hole in Gravity Shift) | `jackpot` | 30 | 2.50 |
| 2 | `EV_LOCK` | `lock` | 26 | 2.17 |
| 3 | `EV_HOLE` (any capture by the hole) | `blackhol` | 36 | 3.00 |
| 4 | `EV_WORM` (a wormhole's capture) | `wormhole` | 30 | 2.50 |
| 5 | `EV_SERVE` (a ball served to the plunger) | `launch` | 24 | 2.00 |
| 6 | `EV_TILT` | `tilt` | 24 | 2.00 |

`EV_JACKPOT` with argument 2 comes with `EV_SINGULARITY` and asks for
nothing. A capture that starts a mode (`EV_HOLE` with `EV_MODE`) is
`blackhol`.

## Start, wait, stop, end

Each step, after the model's step, with `req` the clip the step's events ask
for (or none):

1. If there is a `req`: anything waiting is forgotten. If `held`, the clip
   showing becomes `req` and its first step is this one (`clipT0 = t`); a
   clip already showing is replaced. If not `held`, the request is dropped -
   unless it is `tilt`, which **waits**.
2. Else, if `held` and a clip waits, it starts now (the tilted ball has
   drained).
3. If not `held`, no clip shows. **This is the stop: the step a ball moves.**
4. Else, if a clip shows and the state is NOT a timed hold, it ends when
   `(t - clipT0) * 12 >= frames * RATE`: its last frame has had its twelfth
   of a second, and the display goes back to its words. In the plunger lane
   that is what uncovers the skill shot's page (`DISPLAY-SKILL.md`).
   **4b (new, 2026-12-22). A plunger being drawn ends the clip:** if a clip
   shows, the state is `ST_PLAY` and `charge > 0`, it stops this step. The
   launch's clip is two seconds at every serve and a pull is over in one, and
   the display owes the player the skill shot's page while the plunger is
   drawn.
5. In a timed hold a clip that has ended **keeps its last frame** until the
   ball is let go. So `lock` (2.17 s) and `singular` and `jackpot` (2.5 s)
   stand on their last frame for the rest of the hole's 3.0 s; `blackhol`
   and `wormhole` are exactly their holds' length.

A new game forgets the clip and anything waiting.

**The frame shown** is `floor((t - clipT0) * 12 / RATE)`, and never more than
`frames - 1`. In game frames that is frame `k` from game frame
`ceil(k * 35 / 12)` on at 140 steps a second. The last frame of `blackhol`
(35) begins 409 steps into the 420 of the hold, the last of `wormhole` (29)
339 into 350: each reaches its last frame on every card (at 120 and 100
steps a second the holds and the clip are the same seconds).

## What shows

- Both panels show the same picture. A dot's level 0 to 3 is display shade
  0, 5, 10, 15: DAC entries 80, 85, 90 and 95 (`../art/PALETTE.md`, 80-95).
  Level 0 is the panel's own glass.
- While a clip shows, the message on the display is not spent: its three
  seconds do not run (`messageEnd` moves on a step a step). "TIME DILATION /
  ALL SHOTS X2" is read after the black hole's clip, not under it.
- **With no clip and the ball at rest on the plunger the display shows the
  skill shot's page**, and a message neither shows nor waits while it does
  (`DISPLAY-SKILL.md`: the page's dots, its blink and its start and end).

## The camera

The owner's rule: if no display is whole in view when the ball is held and a
clip plays, the view scrolls to the nearest display that makes sense, and
only far enough that the whole panel is in view; a display already whole in
view means no scroll; for a wormhole the display that makes sense is the one
by the exit, and the camera is there when the ball comes out.

`clipTarget` answers the line the view's top goes to, or "the ordinary
camera". It is asked once a frame, before the camera's own rules, and it
holds nothing from frame to frame:

1. No clip showing: the ordinary camera.
2. **Places** - the lines where the ball is or will next appear:
   - `ST_WORM`: the exit, `line(worms[worm_to].y)`;
   - `ST_HOLE`, the ball to be thrown back (`hole_serve` = 0): the hole,
     `line(hole.y)`;
   - `ST_HOLE`, a lock (`hole_serve` = 1): the hole and the plunger,
     `line(plunger.rest_y)` - but with **one second of the hold left**
     (`timer <= RATE`) the ordinary camera, which for a held ball that will
     be served goes to the plunger's framing at the chase speed;
   - any other state (at rest in the plunger lane, lost, over): the ordinary
     camera. It holds, or is going to, the bottom framing, the one line that
     shows the plunger whole, the waiting ball and the lower display whole.
3. **A display already whole in view means no move**: if some display is
   whole in view and some place `p` has `cam + SHOW <= p < cam + VIEW - SHOW`,
   the target is `cam`.
4. Else, for every display `d` and every place `p`:

       lo = max(top, d.y1 + ART - VIEW, p - VIEW + KEEP + 1)
       hi = min(bottom, d.y0 - ART, p - KEEP)

   If `lo > hi` this display and this place cannot share a view. Otherwise
   its line is `cam` brought into `lo..hi` (`lo` if below it, `hi` if above).
   The target is the line nearest `cam`; of two as near, the first found
   (displays in the table's order, then places in the order above).
   `KEEP` is the margin the camera's own rule 1 keeps a goal by, so the view
   it comes to rest on is one it will keep when the ball is let go.
5. No pair shares a view: the ordinary camera (it frames where the ball will
   appear, and the clip plays wherever the displays are). No table has this
   yet.

**The move** (`moveCameraTo`): `CHASE` lines a frame toward the target, the
last step whatever is left; no move against the camera's last move inside
`TURN` frames (it waits); the camera's goal is set to the target, so when
the ball is let go the view rests there until the ball nears its edge, and
the ordinary rules then choose a framing. No ball is moving on the picture
while this runs, and every frame of the way is a frame of the clip with its
display cut, so it does not ease.

### Event Horizon's numbers

The hole is at line 300, wormhole A at 120, B at 402, the plunger's rest at
546.

| held in | place | display | `lo..hi` | from above it goes to | from below |
|---|---|---|---|---|---|
| the hole | the hole, 300 | upper | 129..152 | 129 (only from 101 to 108: from 109 rule 3 holds and nothing moves) | 152 |
| the hole | the hole, 300 | lower | none | | |
| a lock | the plunger, 546 | lower | 375..400 | 375 | |
| wormhole B (out of A) | 120 | upper | 12..92 | 12 | 92 |
| wormhole A (out of B) | 402 | lower | 302..374 | 302 | 374 |

- **A hole capture** with the view at the HOLE framing (150), which is where
  the ordinary camera has it: the upper display is whole in view, and
  nothing moves. From lower down (290) the view goes up to 152.
- **A lock** from 150: nothing moves for two seconds - the clip plays by
  the hole, where the player is looking - and with a second left the view
  goes to the plunger (400), where the lower display shows the rest and
  then `launch`. It is at 400 before the ball is served. The other choice
  was to go to the plunger at once, as the page did before clips: the same
  count of frames in transit, but taken from the clip's start and away from
  a display that was whole in view.
- **A wormhole**: the view leaves at once for the display by the exit, and
  rests with the exit `KEEP` lines inside it.

### Measured (`web_check.js`, 2026-12-22)

With `ART` in the test and the ordinary camera the owner's choice, DEAD
ZONE (`CAMERA.md`):

Game frames (35 a second) on which a clip showed and no display was whole in
view - all of them frames the camera was on its way:

| | worst | of the clip's frames |
|---|---|---|
| the hole (`blackhol`, `jackpot`), staged from every seventh line that shows the ball | 6 | 2.1 |
| a lock, the Singularity (`lock`, `singular`), staged | 10 | 3.4 |
| a wormhole, either way, staged | 7 | 2.4 |
| 90,000 frames of autoplay: `blackhol` 102 times | 5 | 1.7 |
| `wormhole` 15 times | 7 | 2.4 |
| `launch` 127 times, `tilt` twice | 0 | 0 |

(Measured before the plunger's notches, 4b and the upper display's move 8
pixels to the left; the display's lines did not move, so the staged rows
stand as they are, and `web_check.js` prints today's.)

Every clip begun in a timed hold reached its last frame (the two the
autoplay's own restarts cut apart). On every frame the camera was still
(the first twelve of a clip apart, where it may be waiting out a turn) a
display was whole in view. The ball's place was in view, `SHOW` lines
inside, when it was let go. No camera reversal with a clip on or just off.

## What an engine that follows FLIPPER-SPEC 15 and 30 does differently

As read from the specification and `ffeng.asm` at 72c0825ba; nothing here was
run on the engine.

1. It makes a clip WAIT until the camera rests on a framing, and starts it
   then. A hold is now exactly its clip's length, so a clip that waits loses
   its end: start it the step it is asked for.
2. It frames the MIDDLE of the display nearer the ball and lets the camera's
   rules pick a framing. The rule above goes to a line, not a framing, and
   only as far as shows the panel whole.
3. For a wormhole it leaves the clip on whichever display the view has. The
   rule above takes the view to the display by the exit.
4. Its "no ball moves" in the plunger lane is the region and the gate, which
   stays true while a plunged ball climbs the lane. The test above is false
   the step the plunger lets go.
5. It drops a clip asked for while a ball moves; `tilt` is therefore shown
   only for a tilt with the ball in the lane. Here `tilt` waits for the
   drain.
6. Whether its display goes back to words when a clip ends outside a timed
   hold, and keeps the last frame inside one, was not read.
7. Whether a message's three seconds run under a clip was not read.
