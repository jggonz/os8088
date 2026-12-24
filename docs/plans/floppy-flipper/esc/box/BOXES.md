# ESCAPEMENT: the music box, five options

The owner: "can we "integrate" the music box a bit more for VGA?" **Open `choose.html`** (from the
file, it needs nothing else): it flips between today's box and the five in place, on the moving screen.
Nothing outside this folder has changed, and nothing here is in the engine yet.

![all six, a song playing](out/crops.png)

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
each. The trapdoor, the sign, the levers and every other colour run. `sheet.py` stops if an option
differs outside x 32 to 167, y 224 to 331, or changes any run but `barrel`'s own five colours.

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
    python3 docs/plans/floppy-flipper/esc/box/sheet.py       # out/sheet.png, crops.png, ball.png, choose.html

`boxes.py` borrows `../../clockwork/tower/escapement.py` and swaps the box's painters while it builds.
Taking one means moving that option's functions into `escapement.py`; `out/plates/KEY/escapement.json`
is the file it should then make.
