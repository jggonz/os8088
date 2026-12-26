# Event Horizon: the camera the owner chose (DEAD ZONE)

> The page this file speaks of was `sim/flipper.html`, with `ffattract.js`, `ffhelp.js` and
> `web_check.js`; since 2026-12-23 it is `../web/` (`web/tables/event-horizon/table.js`, checked by
> `web/webcheck.js`). The rule below is the same.

The owner played the browser build's five cameras (2026-12-22) and chose
number 2, DEAD ZONE: "what feels natural", not the least movement. This is
what `ffui.js moveCamera` does in that mode (`camMode` 1), written so an
engine can port it line for line. `web_check.js` runs it for 30,000 frames
of autoplay and 20,000 more beside the other four: the ball is never out of
the view, the camera never reverses inside 12 frames, and it never cuts.
The other four cameras stay in the page for comparison; an engine carries
this one.

## Words

- **Line** is a line of the picture. The numbers are VGA's: a view of
  `VIEW` = 200 lines on a table of 600. `top` and `bottom` are the first
  and last framing (0 and 400): the view's top line `cam` is kept inside
  them. On another card every length here is scaled to that card's lines.
- A **frame** is a game frame (4 steps of the model).
- `line` is the ball's line; `on = line - cam` is where it is on the
  screen. `vl` is the ball's speed in lines a frame, down positive
  (`vy * 4 / 256 / 1.2` on VGA); `av` is its size. `playing` is state
  `ST_PLAY`.
- An engine has these at each of its rates, in its card's lines, and rounds a place to
  what its card can stand on: a scroll row, or with the fine scroll at every refresh a
  part of one (FLIPPER-SPEC 49, 101.4). The rule is the same.
- Constants: the zone is lines `50` to `150` of the view (its middle
  half); `EDGE` 24; `CHASE` 24 lines a frame; `TURN` 12 frames.

## Each frame, in this order

1. **A clip's camera comes first** (`CLIPS-RULE.md`): if it answers a
   line, the view moves to it by the move below and nothing else here runs.
2. **Where the ball will next appear stands in for a ball that is held:**
   in `ST_WORM`, `line` is the exit's line; in `ST_DRAINED`, and in
   `ST_HOLE` with a lock (`hole_serve`), it is the plunger's rest line.
3. **No ball in play** (`playing` false): the target is the nearest line
   that puts `line` inside the zone -

       t = line - 50   if on < 50
       t = line - 150  if on > 150
       t = cam         otherwise

   kept inside `top..bottom`, and the view goes to it by **the move**:
   `CHASE` lines a frame, the last step whatever is left; no move against
   the camera's last move inside `TURN` frames. Nothing on the picture is
   being judged against a fast move, and the view must be there before the
   ball is let go.
4. **A ball in play, inside the zone** (`50 <= on <= 150`): the view does
   not move.
5. **A ball in play, outside the zone:** `d = on - 50` above it, or
   `on - 150` below it. If `|d| < 2` nothing moves. Otherwise the speed
   follows the ball, in whole steps:

       sp = the largest of 2, 4, 8, 16 that is <= max(2, min(16, ceil(av)))
       if sp < 16 and sp < av: sp = 2 * sp      (a step faster than the ball, so the zone catches it)
       while sp > |d|: sp = sp / 2               (never past the zone's edge)

   and the view moves `sp` lines toward the ball.
6. **At the screen's edge** (`on < 10` or `on >= VIEW - 10`): the step is
   16 lines toward the ball, whatever 5 said.
7. **A ball faster than the camera, about to leave:** if `vl < -16` and
   `on < EDGE` the step is `CHASE` up; if `vl > 16` and
   `on >= VIEW - EDGE` it is `CHASE` down. Without this a ball at 24 lines
   a frame left the picture (24 frames in 30,000).
8. **No turning back at once:** a step against the camera's last move
   inside `TURN` frames is dropped - unless 6 or 7 made it and the ball is
   moving that way faster than 4 lines a frame.
9. The view is kept inside `top..bottom`. A ball in play more than 40
   lines outside the view (a ball that was MOVED, not one that rolled) is
   a cut: the view is centred on it.

## What it does not have

No framings to rest on, no goal, no look-ahead: the view is wherever the
zone last left it. The flipper zone is not sticky by rule; it is sticky in
effect, because the bottom framing is the limit and a ball on the flippers
is inside the zone there.
