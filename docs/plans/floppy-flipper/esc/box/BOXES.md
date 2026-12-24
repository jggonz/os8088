# ESCAPEMENT's music box: THE CABINET

**The owner chose C** (2026-12-24): "Cabinet is best, because the ball can "go into" the music box". This is C
finished. **Open `choose.html`**: today's box, the C they saw and the finished one come first. Nothing outside this
folder has changed, and none of it is in the engine or has been played yet.

![today, C as it was, C finished](out/crops.png)
![the CGA and the Hercules](out/cabinet-cards.png)

## What was done

- **The arrows** turn. The last one points up and to the left, at the hole under the rail; the one before it leans that
  way. Same five, same colours and rhythm.
- **The wire** was `spinner()`'s, and the dark square was a mistake: it is painted with a cover, and the second
  `clear_under()` in `build()` then wipes the `train` colours off whatever is covered. It is now a small brass **paddle
  wheel** on the drum's own arbor, which leaves the cabinet at that very line: a boss on its side, a bearing by the rail.
- **It turns with the drum**, in `barrel`'s five colours, so it cost none.
- **The drive** at the right is a threaded steel rod into a copper gland. The gold runs in its thread.
- **The lamps** are the old size again, radius 7.2: 90, 89 and 95 lit pixels, where today's have 92, 89 and 104.
- **A mouth**, as wide as a ball, in the lid's edge under the trapdoor. Without it a ball let go at (84, 223) simply
  vanished over a closed lid. The sun has moved left to make room for it, whole, and the stars are both on the right.
- The silk shows less red than today's: 285 pixels against 368. The mouth took it.

## To merge it

Move from `cabinet.py` into `../../clockwork/tower/escapement.py`:

| there | becomes | note |
|---|---|---|
| `musicbox` | `musicbox`, with `drive_in` | `drive_in` is new, and called by it |
| `spinner` | `spinner` | |
| `run_arrows` | `run_arrows` | |
| `song_lamps` | `song_lamps` | which is `boxes.lamps` with the new places |
| `barrel` | `barrel`, with `paddles` and `drive_turns` | which is `boxes.works`, and the two new ones |
| `walls` | the same, less the box's four walls | the cabinet's edge is drawn by `musicbox`; the four in `layouts.json` stay for the ball |

They use these from `boxes.py`: `at Sheet cast _world silk drum comb works lamps BODY SHADE NIGHT`. The order in `build()` does not change.

Move from `cabcards.py` into `../ecards.py`: `musicbox barrel song spin lane_arrows shafts SONGAT`. Four of them lean on
`sun star works` in `boxcards.py`. In `layers()` the three `song` lines go **after** `barrel`, because the lamps are now on the box.

**`../eprops.py` needs no change.** Its own check, run over these painters: 56 sprites as before, no two boxes meet, 582 bytes
fewer on the CGA and 656 fewer on the Hercules. It must be run again, since the boxes of `barrel`, `spin` and the `song`s have moved.

**The lamps' new places**: VGA (65, 301.5), (88, 294.5), (111, 287.5); CGA and Hercules (65.5, 301.5), (88.5, 294.5), (111.5, 287.5).

**Two things for the engine**, both optional and both shown in `choose.html`:

1. On the VGA run `barrel` for about 0.75 s on `EV SPIN`, as well as while a song plays. Without it the wheel stands still
   when a ball goes by, and only the score answers, as today. The small cards already have their three poses on that event.
2. Let the ball be seen falling from the trapdoor into the mouth, (84, 223) to (82, 262), nothing of it drawn below the near lip.
   Today it is hidden the moment it is let go.

**Cost**: common 96, top 64, low 64, as today. The plate is +50 bytes packed, by the estimate below; the CGA's is -93 and the Hercules's -153.

**Beside the others' work**: this part changes x 0 to 149, lines 240 to 330. `../rail/` changes x 160 to 230. `../mice/` changes x 143 to 183, lines 150 to
245. No function is replaced by two of us. The three have not been built together: the owner had not chosen among the other two.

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
