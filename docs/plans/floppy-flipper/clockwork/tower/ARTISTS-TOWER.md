# Painting the tower: the rules the two pictures share

Read, in this order:
1. `docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md` section 11 (this round) and section 10.1;
2. `towerkit.py` here and `../clockkit.py` under it: the palette split, `gearbed`, crisp compile, `framings`;
3. `ttables.js` for YOUR table (what each part is and does) and `layouts.json` (`T.layout(name)`): the numbers
   the ball meets. **The layout is not yours to move.**
4. `../ARTISTS.md` and `../../retro/ARTISTS2.md` for finish and for painting from a play layout;
5. LOOK at `../out/minerva-scenes.png`, `../out/anticlockwise-scenes.png`, `../../art/eh-vga-true.png`, and read
   how `../minerva.py` made the owl and `../anticlockwise.py` the dial with its city. Take technique and code
   freely from those two files (copy into yours; import nothing from them).

## THE rule of this round
The owner on the last one: *"it looks good as a whole table, and we only see small parts of it at once."* So the
player's screen, 320 x 200, is the picture. **`t.framings()` is what you judge by**, not the whole table. In EVERY
framing (tops 0, 88, 176, 264, 352, 440, and look at others between) there must be: one thing to look at, drawn big
enough to have character; things turning; depth (dim behind, bright in front); and a readable way through for the
ball. Objects are smaller than a screen and whole within one: an owl, a clock, a music box, each a little portrait.
No framing may be mostly floor.

## The setting
A mad clockwork scientist's tower, in brass, iron, copper, oak, stone. The focus is the CLOCKWORK, not the mad:
workmanship, an obsessive's order, everything geared to everything else. A few human touches (chalk sums, a blueprint
corner, a lamp, tools) and no people. Shafts, bevel gears, chains and trains should visibly CONNECT things: the clock
is driven from below by gears you can follow; the music box and the owl take their drive off the same shafts.
The tower's foot, lines 424 to 639, is a floor of a hundred or more small dim gears under the ball. Between 330 and 430
let it begin and thicken, with still gears and a few on common colours, so that the split never shows as a line.

## Solid things
Every wall, disc and wheel in the layout must be drawn, there and that size (edges within a pixel or so); nothing else
may look solid. Walls are the brightest crisp edges. `spin` discs are solid turning wheels: draw them as bold gears
standing proud of the floor, turning the way `spin` says (> 0 is clockwise), teeth inside the radius. Rails are
OVERHEAD: two bright brass wires (gauge about 13 px) on sleepers, on stanchions, with a shadow on the floor; the floor
is seen between them. Set `t.overhead` to the mask of the rail's own pixels (not near a mouth or an end, for 18 lines).
Do not paint flippers (give `t.flippers` from the layout: keys "left", "right", "claw", with `len`, `rest`, `up` = rest +
swing; the claw is the owl's own foot, a brass toe and steel talon, about r0 6.6, r1 3.4) nor the ball.

## Runs the game drives: names, order and counts exactly these
`kind="state"` groups (from `animate`; poses in this order):
- **owl**: 0 shut, 1 half shut, 2 at you, 3 up (the clock), 4 across (the music box), 5 down (the third wish, below).
- **cuckoo** (zone top): 0 doors shut, 1 ajar, 2 half out, 3 right out with its beak open, reaching the `bird` disc.
- **points**: 0 set left, 1 set right (the blade of the switch where the rail divides; make it plain, with a lit lever).
- **trapbox**, **trapclaw**: 0 shut, 1 open (the rail's trapdoors; open must be visible at a glance).
- **hand** (zone top): 12 poses, the hour hand at 0 (twelve) to 11. The minute hand stands still at twelve.
  (ESCAPEMENT shows seven to twelve only: its other poses have no hand, and their colours went to the big wheels' teeth.)
`t.lamprun` groups (n lamps, one colour each, off colour vanishing into its insert): **wish** 3 (at the clock, the box,
the third target), **songs** 3 (by the music box), **back** 3 (turn-backs you hold), **keys** (one a key wall, in order).
Cycles the game starts, stops or speeds up: **barrel** (the music box's pinned barrel, turns while it plays), and every
wheel. All else is yours. Totals: 96 common, 64 top, 64 low. Keep each camera end under 85 writes a frame.

Scenes, ids and labels: "work" (The workshop, first), "king" (Mountain King: ember and shadow, faster), "green"
(Greensleeves: cool, moonlit, verdigris), "back" (Turning back: drained, strange, brass still warm), and your own table's
last one. The sky in the clock changes with them. Give `art=` and `art_low=` for each.

Displays at the layout's places, 128 x 48, bezel to suit; the page writes live text in them, so give one or two sample frames.

## How to work
As `../ARTISTS.md`: paint, render, `framings`, LOOK, name the weakest screen, fix, repeat, **at least ten looks**; crop at 3x.
Check motion with `t.strip`. Deterministic, under 40 s, one process. Scratch in your own folder. Write only your own file
and its `out/`. No commits, no make, no emulator. Report in under 25 lines: budget lines, what is weak, kit faults.
