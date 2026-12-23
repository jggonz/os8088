# Pass two: the picture is made from the play layout, and the game drives it

Read `ARTISTS.md` first; all of it still holds except the paragraph on taking
the lower table from Event Horizon. **The owner's note on pass one: "I like the
art animations on all of them", but the tables' shape was too close to Event
Horizon's.** So the look carries over and the table does not. Your pass-one
script is your starting point for technique, ramps and objects; the layout is
new and is **not yours to move**.

`layouts.json` (`K.layout(name)`) is what the ball meets, in world pixels and
lines. `play/tables.js` has the same thing with comments saying what each part
is and the rules. The owner will PLAY your picture in a browser: a ball
bouncing off something that is not drawn, or passing through something that
looks solid, is the worst fault you can make.

- Every wall in the layout must be drawn, there and that thick, as whatever it
  is in the theme. Edges line up to a pixel or so. `r` is half the thickness.
- Nothing else may look like a wall, post or raised object the ball should
  hit. Other objects are flat: silkscreen, traces, flush chips, floor art, or
  clearly behind (the town), and lower in contrast than the walls.
- `K.overlay(t, idx, L, path)` draws the collision over your picture. Use it
  often, crop it, and fix every disagreement.
- Do NOT paint flippers (the page draws them), the ball, a captive ball, or a
  moving target anywhere but as the poses asked for. Give the page its colours:
  `t.flipcols = dict(body=[five art indices, dark to light], rubber=an art index)`.
- Displays go at `L["displays"]` (top left), 128 x 48, set in a flush bezel: glass
  in the floor that the ball rolls over. The page writes live text there; give one
  frame of sample dots.

## Runs the game drives
Make these with `t.lamprun(name, n, on, off, pattern)`: n indices, one colour
each, `on` and `off` per index. While playing, the page sets each index between
off and on from the game's state; when nobody plays, `pattern` runs as a demo.
**Names and counts must be exactly these.** An index's `off` colour is what is
seen when the thing is gone, so choose it to vanish into the ground around it.
All other runs are free-running and yours. 160 colours in all, so plan first.

## Do
Name the table and files as told, output to `out/`. Give 2 or 3 `strip` checks to
yourself for movement. Finish by listing: the budget line, every place the
overlay still disagrees, what you think is weak. No commits, no other files.
