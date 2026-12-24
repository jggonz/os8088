# 640K: attract mode

Built: FLIPPER-SPEC 64.7. Where it came out otherwise than it was designed the text below is what
was built.

The rule is Event Horizon's, unchanged: `../sim/ATTRACT.md` (the pan at the camera's first
speed, half a second at each end, the lamps in groups, three pages' seconds, how a game
begins) and FLIPPER-SPEC 64. The engine's player is shared; this file is only what 640K brings:
its lamps' groups, its words, and one thing of its own, the machine that upgrades itself.

## The idea: a PC left alone

Nobody is at the keyboard, so the machine shows what it can become and then falls asleep.

**Each leg of the pan is one look** (a leg is one way, from an end to the other). The look
changes while the view RESTS at an end, never while it moves:

| leg | look | cards shown fitted |
|---|---|---|
| 1 | MONO, as a game starts | none |
| 2 | CGA | the first of each |
| 3 | EGA | the second of each |
| 4 | VGA | all three of each |
| 5 | the SCREEN SAVER | as VGA; the lamps at the saver's own strength |

then again from MONO. Turbo and PARITY are not shown: they are events of a game. On a card that
has no such look the leg keeps the one before it.

- Entering from a finished game starts at leg 1. So does the first launch.
- Any key that has no work of its own begins a game (`../sim/ATTRACT.md`), here and, from a second
  and a half on, on GAME OVER; the page says so.
- A game begins in MONO always: the look, the lamps and the chips go back as the view LEAVES for
  the ball, and the game waits at least 16 images from the key for them to be there (a look is some
  seven images, the chips twelve). Nothing of the show may be seen in a game, or change a rule, a score or a random draw.
- The ball is not drawn, the bug, the drive's head and the parts on the bus are at rest. The keys H
  and A go down by themselves after six seconds, as they do in a game when nobody is there.

## The lamps

Every lamp of a card is in exactly one group (`kshow.py`), except the level lamps of the cards, which
the leg sets (above) and no group touches. Fast is a step every 4 images, slow 8, very slow 16.
The chips are lamps here, on every card: out of their sockets when dark.

| group | what it does | beat |
|---|---|---|
| WANT, the five slots' arrows, left to right | one light sweeps there and back (the slot's own light with it) | fast |
| OP, the processor's five instructions, NOP up to HLT | light one at a time, then go out one at a time: a program running | fast |
| CHIPS, a group for each row of the memory board | each row counts up as a memory test does, then empties; the rows a third of a turn apart | fast |
| PROG, the five programs, top to bottom | one lit, going down the list | slow |
| PARTS | fill, then empty | slow |
| HEAT, bottom to top | climbs, then falls | slow |
| DRIVE, its two arrows | blinks as a drive that reads | slow |
| the 640K sign, extra, the ball save, boot | take turns | very slow |

What is no group is as a game has it at the keyboard: ANY KEY blinks, always; the big red switch is
lit; the drive's cable, the bays and the speaker as the leg's cards have them; and on the VGA a
signal runs up the start-up line every 1.8 s.

The phases are searched for by the tool as Event Horizon's are: at most four lamps change on one
image. No card had to drop a group.

## The words

Each three seconds, both displays, in the look of the pages the table has already:

1. `640K` / `FLOPPY FLIPPER`
2. `PRESS ANY KEY` / `(WHERE IS IT?)`
3. `BEST SCORE` / the figures, with `640K IS ENOUGH` under them from 640,000 up; the title again while there is no score
   (the page the game's end has)
4. `ABORT, RETRY,` / `PLAY?`
5. `PRESS H` / `FOR HELP`

(The POST clip as leg 1 begins is not built.)

## The music

`kattract`, as `k640/music` has it, unchanged, in the fitting the leg's SOUND card gives it; the game over already asks for it. At a launch the
sound opens with it (FLIPPER-SPEC 68), not with the table's song.
