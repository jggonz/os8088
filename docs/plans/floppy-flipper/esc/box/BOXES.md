# ESCAPEMENT's music box: THE CABINET

**It is in the table** (2026-12-24), with the mice's clock-case pillar (`../mice/`) and the rail's long timbers (`../rail/`):
in `../../clockwork/tower/escapement.py`, `../ecards.py` and `../eprops.py`, and on the page. This folder is the record of
how it was chosen; its `boxes.py`, `boxcards.py`, `cabinet.py` and `cabcards.py` lay their options over the painters as they
were at commit `b9be671ec`, and want that commit to run again. `sheet.py` and `merged.py` read what is there now, and
`sheet.py` also needs `out/plates/`, which is not in git.

**Open `choose.html`**: the box as it was, finished as the owner first saw it, and now. The rest are behind "The others".

![as it was, as first finished, now; open above, shut below](out/crops.png)
![the whole table before and after, a screen at a time](out/table-vga.png)
![the CGA](out/table-cga.png)
![the Hercules](out/table-herc.png)

## What the owner asked for, and what was done

1. "Cabinet is best, because the ball can "go into" the music box": C, finished. The lamps are in its front, the drive goes in
   by a copper gland, and the lid has a mouth under the rail's trapdoor.
2. "Can we angle the outside spinner?" It is on the drum's arbor and at the drum's slope, drawn by hand (`paddle()`): at this
   size a formula's slope is a ragged stair.
3. "The entry way hole can mostly lose/alter its top lip when its open": it is a hole, dark to its far edge, with a thin lit
   lip on the near side only. **It opens and shuts with the trapdoor**, at no cost: `trapbox`'s three colours are a brass that
   goes black, a seam that becomes the dim inside, and a light edge, which is just what it wants. Shut, it is a brass flap.
4. "Those can move over and sit a bit under the railing": the point of each arrow is between the wires and one arm is out in
   the alley, each between two sleepers. Tried and left: whole between the wires (they look like the rail's own), and only
   just touching it (they do not look under it).

On the Hercules five arrows among the sleepers were clutter, all of it white: there are three, solid, half out from under the wire.

## For the engine

`../CARDS.md` has the boxes. No name, order or place of a run or a prop changed; common 96, top 64, low 64.

| what | now | before |
|---|---|---|
| `mouse0` to `mouse2`, VGA | 5 frames: away, look, sniff, leap, **stir** | 4, the same first four |
| `barrel`, VGA | **also for 0.75 s on `EV SPIN`** when no song plays: one whole turn. The spinner's blades are its colours | a song, or the box holds the ball |
| `trapbox`, all cards | the mouth too, the same poses. Cards: box 72, 217, 24 x 46 | 24 x 13 |
| `spin`, cards | box 32, 278, 12 x 17 | 24, 278, 16 x 14 |
| `barrel`, cards | box 52, 261, 60 x 31 | 48, 263, 72 x 40 |
| `song0` to `song2`, cards | 56, 294, 20 x 15; 76, 287, 24 x 15; 100, 280, 24 x 15 | 60, 309; 84, 302; 108, 295, each 24 x 17 |
| the songs' lamps, VGA | (65, 301.5), (88, 294.5), (111, 287.5) | (72, 317.5), (96, 310.5), (119.5, 303.5) |

A suggestion, not done: let the ball be seen falling from the trapdoor at (84, 223) into the mouth at (82, 262). `choose.html` shows it.

# The first round: five options

The owner: "can we "integrate" the music box a bit more for VGA?" **Open `choose.html`** (from the
file, it needs nothing else): the other four are behind "The others".
Nothing outside this folder has changed, and nothing here is in the engine yet.

| | the idea | song lamps |
|---|---|---|
| **A SEATED** | the modest one: the same box in dark old bronze, on an iron sole let into the slate and bolted; a copper gland where the shaft goes in | where they are, in the sole's own casting |
| **B SUNK** | under the floor: an iron kerb round a pit, the lid leaning on its far wall, the drum on two pedestals, the tower's wheels turning beneath | where they are, each in a lug of the kerb |
| **C CABINET** | an oak cabinet with a front you can see, strapped to the floor | **moved into the front**, as its stops |
| **D MOVEMENT** | the bold one: no cabinet; a much fatter drum in bearing blocks on a cast bed, straight on the drive; a ruby sun rises behind it | where they are |
| **E STATION** | the rail's own: a ladder from the trapdoor, a strut to the track, a belt off the line shaft | where they are |

**My pick is C, the runner-up D.** C is the only one that cures the lamps as well as the frame: they
stop being three things near a box and become its front, and the front gives it a side, a height and a
shadow. D is the most striking and the most like clockwork, but it has little more than half of today's red. A is the safe one.

## What to know before choosing

- **C's lamps move**: (72, 317.5), (96, 310.5), (119.5, 303.5) become (66.6, 302.0), (88.0, 295.3),
  (109.4, 288.8), and shrink from a radius of 7.2 to 6.2. The ball no longer rolls over them.
- **B's box is the smallest of the five**, because the pit takes the room. It has half of today's red and reads least at a glance.
- All five are darker than today's box, by a quarter (A) to a third (C), so the lit lamps and the ball win.
- **E is the busiest.** A ball on the floor passes under the ladder and strut (they are in the cover
  layer) and over the belt, which is flat paint but might be taken for something to hit. It also
  replaces the two bevel wheels at (156, 286) and (149, 279.6).
- D's copper coupling stands 3 pixels outside the wall, so a ball touching there covers it.

## What stays

The walls: all five are painted to `layouts.json`'s four, and `out/ball.png` has a ball lying against
each, for today, C and the finished one. The trapdoor, the sign, the levers and every other colour run. `sheet.py` stops if an option
differs outside x 0 to 167, y 224 to 331, or changes any run but `barrel`'s own five colours.

`barrel` now does three things with those five: the pins pass, the comb's teeth ring as they do, and
the end wheels turn. It moves only while a song plays, as before.

## What each costs

All compile at common 96 of 96, top 64 of 64, low 64 of 64, as today. The plate, packed with
`tools/os88lz.py` in four pieces of 160 lines (an estimate; the engine's own cut may differ):

| | today | A | B | C | D | E |
|---|---|---|---|---|---|---|
| bytes | 95,189 | +371 | +62 | -84 | -68 | +154 |

## CGA and Hercules

`out/cards.png`, crops only. **A and B need nothing**: the small cards' box is already an outline, a lid,
a drum and a comb on black, and belongs there. **C, D and E do**, because they move things:

![today, C, D and E](out/cards.png)

- **C must change**: the lamps are in another place. It works well on both.
- **D should change**, or the cards show another machine. The sun and big drum read on both; the lamps stay.
- **E could stay as it is**; the belt is only a pair of broken lines there, and adds little.
- The packed CGA plate moves by -119 (C), +1 (D) and +33 (E) bytes, the Hercules by -204, -32 and +63.

## Making it again

    python3 docs/plans/floppy-flipper/esc/box/boxes.py       # out/plates/KEY: o a b c d e
    python3 docs/plans/floppy-flipper/esc/box/boxcards.py    # out/cards.png
    python3 docs/plans/floppy-flipper/esc/box/cabinet.py     # out/plates/f: the finished one
    python3 docs/plans/floppy-flipper/esc/box/cabcards.py    # out/cabinet-cards.png, cabinet-props.png; checks the prop boxes
    python3 docs/plans/floppy-flipper/esc/box/sheet.py       # out/sheet.png, crops.png, ball.png, choose.html

`boxes.py` borrows `../../clockwork/tower/escapement.py` and swaps the box's painters while it builds.
Taking one means moving that option's functions into `escapement.py`; `out/plates/KEY/escapement.json`
is the file it should then make.
