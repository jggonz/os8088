# Painting a retro table: the rules the four pictures share

Read, in this order: your design's section and section 1 of
`docs/plans/completed/FLOPPY-FLIPPER-RETRO.md`; `rckit.py` beside this file (its
docstring and every method); then `../ehart.py` `build()` for how Event
Horizon gets its finish, and look at `../art/eh-vga-true.png` and
`../art/eh-views.png`. **That is the bar.** A flat diagram with labels on it is
a failure, however correct.

You write ONE file, `<name>.py`, which builds a `K.Table`, paints it, and saves
`out/<name>.json` and `out/<name>.png`. It must be deterministic and run in
under a minute. Work in small passes: paint, `strip()` the framings, LOOK at
them (Read the image), fix what is weakest, repeat. Plan on at least six looks.
Crop and enlarge: a fault is a few pixels.

## What makes it as good as Event Horizon
- **Light.** One light, upper left. Everything raised has a lit edge, a shaded
  edge and a shadow on the floor. Bright things spill colour onto what is near.
- **Material ramps.** 64 art colours as 10 to 14 ramps of 3 to 8 steps, dark to
  light, hue shifting along the ramp. The quantiser dithers between steps.
  `metal()` wants a ramp called "wall", `deck()` wants "hull","brass","cyan","red".
- **Density with a hierarchy.** Floor detail is rich and LOW contrast; toys are
  bright; walls are the brightest solid thing. Squint: you must see the ball's
  way through. No large flat areas, no noise for its own sake.
- **Real objects, drawn as themselves**, from above, with their inner parts.
- **Values:** the floor averages dark, so the lights read as light.

## Pinball, so that it reads as a table
- Side walls, a rounded top arch, a plunger lane on the right (about 20 wide),
  orbit lanes at least 20 wide, inlanes and outlanes, two slingshots, two main
  flippers aimed at a central drain, an apron. Take the lower table's proportions
  from `../ehlayout.py` (they have been played); shift y for your height.
- A ball is 16 wide and 13 lines tall. Every gap it must pass is 20 or more.
- **No overlaps by accident** (Event Horizon had these and they were fixed):
  a rail never stands over a lane it does not cross on purpose, a display never
  lies under a ramp, arrows do not sit on words, a slingshot's decoration stays
  clear of its rubber, lettering never runs under a wall. Check every one.
- Two displays, 64x24 dots (128 x 48 pixels), left edge on a multiple of 8, at
  least 200 lines apart, each inside a designed bezel that belongs to the theme.
  Give each 2 to 8 animated frames of convincing dot art.
- Lamps are inserts: a lens, a rim, a bezel, a shape (arrow, disc, lozenge).

## Movement
- Everything that moves is a run (indices 96-255, 160 in all). Aim to use 130 to
  160, in 8 or more runs, moving at DIFFERENT rates, and no strobing: big areas
  move smoothly (8 or more shades, neighbours close), small things may blink.
- Label pixels at world resolution, after the walls (use `t.cover_w() < 0.5` so a
  run never paints over a wall), and give moving things a dark surround.
- Put movement in EVERY 200-line view, the flipper view included.
- Provide the scenes and events your design names. An event plays once.
- Provide `t.ball([...])`: a believable 12-20 s path, following gravity and the
  lanes, never through a wall.
- Check movement by looking at `strip(idx, times=(0,.15,.3,.45), crop=...)`.

## Do not
- No maker's name, logo or product. "OS8088" is ours. No people.
- Do not edit `rckit.py` or any file but your own (report a kit fault instead;
  work round it by subclassing). Do not commit, push, run make, or start an
  emulator. Scratch goes in your own folder under the scratchpad.
