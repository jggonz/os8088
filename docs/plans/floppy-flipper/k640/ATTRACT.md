# 640K: attract mode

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
- A game begins in MONO always: the look goes back on the image the model is reset, with the
  lamps. Nothing of the show may be seen in a game, or change a rule, a score or a random draw.
- The ball is not drawn, the bug, the drive's head and the parts on the bus are at rest.

## The lamps

Every lamp of a card is in exactly one group, except the level lamps of the cards, which the
leg sets (above) and no group touches. Fast is a step every 4 images, slow 8, very slow 16.

| group | what it does | beat |
|---|---|---|
| WANT, the five slots' arrows, left to right | one light sweeps there and back | fast |
| OP, the processor's five instructions, NOP up to HLT | climbs one at a time, then empties: a program running | fast |
| CHIPS, a group for each row of the memory board | each row counts up as a memory test does, then empties; the rows one after the other | fast |
| PROG, the five programs, top to bottom | one lit, going down the list | slow |
| PARTS | fill, then empty | slow |
| HEAT, bottom to top | climbs, then falls | slow |
| DRIVE (with its arrow in the top) | blinks as a drive that reads | slow |
| the rest (launch, load, bay, extra, the 640K sign, boot, any key, the switch, the speaker) | in small groups that take turns; ANY KEY blinks, always, and is the brightest thing at the foot | slow, very slow |

The phases are searched for by the tool as Event Horizon's are, so that no image changes many
lamps. A card with less room drops the most expensive group first.

## The words

Each three seconds, both displays, in the look of the pages the table has already:

1. `640K` / `FLOPPY FLIPPER`
2. `PRESS ANY KEY` / `(THAT IS ENTER)`
3. `BEST SCORE` / the figures. While it is still the table's own 640,000, the page
   `640K IS ENOUGH` instead
4. `ABORT, RETRY,` / `PLAY?`
5. `PRESS H` / `FOR HELP`

If the clips are in memory and it costs next to no code, the POST clip runs once as leg 1
begins, before page 1. It is not needed.

## The music

`kattract`, as `k640/music` has it, unchanged; the game over already asks for it. At a launch the
sound opens with it (FLIPPER-SPEC 68), not with the table's song.
