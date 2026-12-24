# Painting a clockwork table: the rules the four pictures share

Read, in this order:
1. your design's section, and sections 1 and 2, of `docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md`;
2. `clockkit.py` here, all of it, and look at `python3 clockkit.py SCRATCH`'s `clockkit-look.png`;
3. `../retro/ARTISTS.md` ("What makes it as good", "Pinball", "Movement": they all hold, except that
   the lower table's proportions come from YOUR layout) and `../retro/rckit.py`;
4. how the best of the others got their finish: `../ehart.py` `build()`, `../retro/nocarrierb.py`.
   LOOK at `../art/eh-vga-true.png`, `../retro/out/nocarrierb-scenes.png`, `../retro/out/k640b.png`.
   **That is the bar, and the owner has said it is high.** A flat diagram with labels is a failure.

You write ONE file here, `<name>.py`: it builds a `C.Clock`, paints it, compiles it, and saves
`out/<name>.json` and `out/<name>.png`. Deterministic, under a minute, one process
(`OPENBLAS_NUM_THREADS=1` at the top; three other painters share the machine).

## What this round is judged on, in order
1. **At a glance it is that place, and beautiful.** Someone who sees the whole table small says
   "a tower clock", "a watch", "an owl", "a music box". One strong composition with a focal point,
   and a palette of its own that nobody would confuse with Event Horizon's or 640K's.
2. **Clockwork everywhere, really moving.** Wheels that mesh (use `Gear.drive`), an escapement that
   ticks, springs, chains. Movement in EVERY 200-line view. Several different rates.
3. **Finish.** Light from the upper left, bevels, shadows, materials that differ (oak is not brass),
   detail that rewards a look, and quiet areas so that the detail reads. Text you can read.
4. **It reads as a pinball table.** You can see where the ball goes and what is solid: walls are the
   brightest and crispest solid edges, floors are flatter and lower in contrast. Gaps of 24 or more.
   The layout's numbers may move by some pixels to compose; say what moved. They have not been played.

## The kit, and what was learned making it
- Order: floor, flat things, `train`/`animate` calls, raised things with `cover=True` (bridges, bezels,
  wall art), `t.metal(...)` walls, displays, `t.flush_walls()`, `t.compile()`, hand labels and lamps
  (after the walls: `cover_w() < 0.5` and `t.lab == 0`), `t.save(out)`.
- Every wheel in one `train` shares its colours: put many wheels in few trains, with the SAME teeth per
  arm (48/6, 40/5, 32/4, 24/3), and arms' `n` equal to that number or twice it. Modules of 2.6 to 3.2.
- 160 moving colours in all. A plan that works: one train 16 + 8 + 8, one ticking part 16 to 20, one
  hero animation 24 to 40, a few small ones of 6 to 8, and 30 to 40 lamps.
- Keep the average under 80 colour writes per 35 Hz frame (`save` prints it).
- `animate(..., kind="state")` for poses a rule picks. `t.lamprun` for lamps and for data.
- Big soft areas must not shimmer: more colours and closer ones, or leave them still.
- A scene may replace art colours (`art=`: a list of the 64) as well as runs. This is how light changes:
  write a function that maps every art colour for each mood, and look at it on the whole table.
- Fault in the kit? Work round it in your file and report it. Do not edit the kit or any file but yours.

## Also owed
- `t.view(name, top)` for three or four framings; at least four scenes (your design names them; each with
  a one-sentence note a player would understand) and two or three events.
- `t.ball([...])`: a believable 12 to 20 s path on your table that shows its hook, following gravity and
  the lanes, never through anything solid. Points close enough together that curves look like curves.
- `t.flippers = [dict(key="left" or "right", piv=(x, y), len=true units, r0=, r1=, rest=deg, up=deg,
  ramp="...", rubber="ramp or None")]`, angles as on a clock face turned to maths: 0 is right, 90 is
  DOWN. DO NOT paint flippers into the picture: the viewer draws and swings them. Leave their sweep clear.
  `t.flips = [(seconds, "left"), ...]`: when the demonstration ball is hit.
- Two displays (`t.display`), 64 x 24 dots, each set in a bezel that belongs to the theme, with 3 to 8
  frames of convincing dot art.

## How to work
Paint, render, LOOK (Read the image), name the weakest thing, fix it, repeat: **at least eight looks**,
the whole table at least three times, then crops at 3x or 4x of every zone. Check movement with
`t.strip(idx, times=(0, .15, .3, .45), crop=...)`. Then compare with the bar pictures once more, honestly,
and do another round on whatever loses. Scratch goes in your own folder under the scratchpad.
No commits, no make, no emulator, no maker's names, no people. OS8088 is ours.

Finish with: the budget lines `save` printed, what you moved from the layout, what you think is weak, and
kit faults. Under 25 lines.
