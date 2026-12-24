# 640K - the production design

**Status: built, and the game's second table (FLIPPER-SPEC 70 to 88, 104, 106).** The
table the owner chose to take forward from
[FLOPPY-FLIPPER-RETRO.md](../../completed/FLOPPY-FLIPPER-RETRO.md) (section 9.2 has why
it is shaped as it is). This file is what every part of it is made from: the
model, the art, the props, the ball, the clips, the music and the engine. A
number here that the model has since changed is the model's; a RULE here is
this file's.

What exists: a layout (`../retro/play/tables.js`, `k640`), a picture of it
(`../retro/k640b.py`) and a float play model (`../retro/play/engine.js`). The
owner has looked at and played that and said it has "cool and unique ideas".

## 1. The table in one paragraph

You build a computer. Any key sends the ball up a wire onto the **bus**; the
player flips to drop it into one of five **card slots**. Each card fitted
changes the table: its colours, its sound, what moves on it. Below are a
wall of **memory** to break through, a second ball in the **processor**, a
**bug** to catch, and a **drive** whose disks are the modes. With the machine
built and every program run, it boots, and what it boots is os8088.

320 x 600 world pixels, no plunger, no orbits, no ramp, no arch. Four
flippers, never more than two in view: left and right at the bottom, `middle`
on the right wall (right key), `upper` at the end of the memory board's roof
(left key).

## 2. The mechanisms (what the model and the engine must have)

| id | what | rule |
|---|---|---|
| launch | no plunger | any key that has no work of its own (the model's: a flipper key or Space): the ball leaves the keyboard as a signal and follows `launch` (a path of world points) for 1.3 s, then is on the bus. It cannot be hit on the way |
| bus | a carried ball | moves along y 24 between x 24 and 152 at 120 px/s, turning at the ends; a flipper key drops it into the nearest slot; after four turns it drops by itself. A ball that rises out of a slot into y < 38 is taken by the bus |
| slots 0-4 | VIDEO SOUND MEMORY DISK TURBO | a ball going UP through a slot's gate, or dropped into it from the bus, fits a card there, if there are parts for it (section 3) |
| wind | a force in a box | the fan pushes a ball in x 176-276, y 104-232 to the left; harder in Turbo |
| capacitors | 3 bumpers | kick |
| chips 0-23 | 24 walls that go away | touched, a chip is knocked out. Every 8th knocked out earns a part. All 24: `640K OK`, and they come back |
| pc | a captive ball | in the processor's shaft, one dimension: struck from below it rises under gravity and falls back. Its highest point is one of five steps: NOP ADD MUL JMP HLT |
| speaker | a floor kicker | under the memory's right half. Flat until a SOUND card is fitted; then a ball rolling over it is thrown, mostly back up at the chips |
| drive | a door, a scoop and a loading tray | the front is shut until a DISK card is fitted; the top is always open, and a tray under the left of the memory rolls what falls off the chips into it. It holds the ball for its clip, starts a program if it is lit, and sends the ball up `load` to the bus |
| bug | a moving target | walks 13 places, one every half second; struck, it is caught |
| switch | a kickback | the BIG RED SWITCH at the foot of the left outlane; once, relit by catching the bug |
| turbo | a button (Space) | needs a TURBO card. Steps come 5 for 4 and everything scores double; the heat bar fills in 12 s (more TURBO cards are more cooling: 12, 16, 20) and empties in 12. Full, it trips out: **every shot pays a quarter and it cools slowly, 30, 38 or 46 s**; turn it off in time |
| halt | a stop | HLT stops the machine: ball, bug, lights and music, for one clip, then all go on from where they were |
| slide, inlane, outlane, sling | as drawn | the right side has no outlane |

**Accepted by the owner (2026-12-23):** no one-way wires on this table. The
drive loads from the top off its tray, and the straight drop was turned aside by
the processor's own corner, drawn out: "Solid version is good, let's keep it."
The wires, and diodes drawn in their place, were the alternatives.

**Changed by the owner (2026-12-24), having played it:** balls sent up came back
off that corner and went between the flippers. The bottom flippers are 8 nearer
each other (Event Horizon's gap), the processor stands 9 to the right and the
corner is gone, the tray and the speaker are smaller. "With the 19px gap, I can
save *almost* any ball, which feels fair." [TUNING.md](TUNING.md).

## 3. Cards

Levels 0 to 3 each, kept for the whole game (as the owner decided for Event
Horizon's multiplier). A slot already at 3 scores and says OK.

| card | 1 | 2 | 3 |
|---|---|---|---|
| VIDEO | four colours | sixteen colours | 256 colours |
| SOUND | the speaker wakes; the song gains a bass and chords ("THREE VOICES") | drums ("FM SYNTHESIS") | the full FM version ("16-BIT STEREO") |
| MEMORY | bonus x2 | x3 | x4 |
| DISK | the drive opens | disks score double | the drive is always lit |
| TURBO | the button works | 16 s of heat | 20 s |

The table starts in **mono**. On a CGA or a Hercules, VIDEO's steps are what
that card can show: CGA starts black and white (mode control and colour select
only), then its palettes; Hercules goes from a dim field to a full one by
which lamps and cycles run at all.

**Parts: earned below, fitted above.** The first rule, that every use of a
slot fits a card, was over almost at once in the model: full colour after 24
seconds. The owner on what the table is: it starts simple and builds up,
"that is the whole design". So a card needs parts.

- **Earned** in the lower two thirds: a bank of eight chips 1, the bug 1, the
  processor at MUL or better 1 and at HLT 2, a disk read 1. A game starts with
  none, so the first drop asks for one: earn it below, bring it up (the owner,
  having played it).
- **Spent** in any slot, from the bus or from below: the first level costs 1,
  the second 2, the third 3. The player chooses. Too few: 500 points and how
  many are missing. Six parts fill a slot, thirty the machine.
- **The lit slot** is a hint: the cheapest card that can be bought now, VIDEO
  first among equals. Fitting it scores 5,000 rather than 1,000, double from
  below.
- **Paced for a middling player:** four colours inside the first
  minute, sixteen at about two, 256 at a little over three, everything only in
  a long good game.

## 4. Programs (the modes)

A disk read in the drive runs the next program for 25 s. The display names the
one thing to do.

| disk | program | the one thing | what changes |
|---|---|---|---|
| 1 | DEBUG | catch the bug: 10,000, more each time | it walks twice as fast |
| 2 | MEMTEST | knock out chips: 2,000 each | the bank is refilled at the start |
| 3 | BENCHMARK | strike the processor: 1K, 2K, 5K, 10K, 25K | the shaft's steps stay lit at the best so far |
| 4 | RECALC | through any three different slots: 30,000 | all five slots are lit |
| 5 | SCREEN SAVER | anything: 1,500 a touch | the table goes dark and what is touched lights |

**BOOT**, the final one: all five programs run and VIDEO at 3 lights the
drive for the SYSTEM DISK. It boots os8088 on the display; for 40 s the memory
bar runs past 640K, every shot scores ten times, and a ball lost is served
again. At the end the counts start over with the cards kept.

## 5. The rest

- **Bonus** at a ball's end: 100 a KB found this ball, times the MEMORY card.
- **Ball save** once per real ball, 10 s, as Event Horizon.
- **Extra ball:** the first `640K OK` lights HLT for one.
- **Tilt** is `PARITY CHECK 1`: the picture snaps to mono, the lamps go out
  and the flippers are dead. The machine's own message for its own fault.
- **Score** 7 digits and a comma or two; the first game's typical score is
  100,000 to 500,000.

## 6. Events

The names every part uses. A clip, a song, a lamp and an effect are all hung
on one of these.

`LAUNCH ONBUS OFFBUS SLOT(i) CARD(i) CARDFULL(i) CAP(i) FAN CHIP(i) BANK MEMFULL
PCHIT PC(k) HALT SPEAKER DRIVESHUT DISK(n) PROGRAM(n) PROGEND BOOT BUG PART(n) NEEDPARTS(i) SWITCH
SWITCHLIT SLING INLANE OUTLANE SLIDE TURBOON TURBOOFF HOT NUDGE TILTWARN TILT
SAVED EXTRA DRAIN BALLEND GAMEOVER SERVE FLIP`

## 7. The display's clips

64x24 dots, four shades, as Event Horizon's (`../clips/`). **A clip plays only
while the ball is held** (`../sim/CLIPS-RULE.md`), and the hold lasts as long
as the clip (12 frames a second, so lengths are whole frames).

| clip | when | seconds |
|---|---|---|
| post | LAUNCH, the first ball of a game: a cursor, the memory count, a beep's flash | 1.33 |
| signal | LAUNCH after that: the bit racing along a trace | 1.33 |
| video | VIDEO fitted, played while the ball rides on (the bus holds it): a chameleon taking on patterns (colour bars read only as brightness on one hue) | 1.5 |
| disk | DISK: the head steps in over a turning disk, a file name | 2.0 |
| halt | HALT: the picture tears, the pipeline stops, `HLT` | 1.67 |
| memfull | MEMFULL: 24 chips light in a wave, 640K | 1.83 |
| parity | TILT | 1.67 |
| boot | BOOT: os8088 starts, its desktop draws, a window opens | 3.5 |
| gameover | GAMEOVER: the tube is switched off, the line, the dot | 1.83 |

## 8. The music

One tune, "Turnkey", in four fittings that share every bar line, so that a
SOUND card changes the fitting on the next bar without the tune stopping:
0 a single beeping voice; 1 bass and arpeggio chords; 2 drums; 3 everything.
Five short program cut-ins, a BOOT theme, and stings for the events of
section 6. Speaker and AdLib both, as `apps/flipper/music/` does.

**Accepted by the owner (2026-12-23):** "Music is good; the idea of build-up
with a sound card is well executed." Weaker on the PC speaker, "but that is
the nature of the actual hardware". Fitting 0 is "simple, but it's not
annoying; just simple. **That is the whole design of the table (visually
also).**" So the plain start is meant: nothing is to be added to fitting 0 or
to the mono table to make them richer.

## 9. The ball

**Decided by the owner (2026-12-23): both the bit and the phosphor, and they
swap back and forth.** Neither is unlocked for good; the bit is the ball a
game starts with. "If we run into space issues we can reconsider."

- **What swaps them is Turbo** (proposed, in the playable page): Turbo on, the
  bit flares and is phosphor; off, or tripped by the heat, and it is the bit
  again. The player does it, and the ball says which state the machine is in.
- **The phosphor is the heat gauge.** Cool, it has the video card's hue; as
  the bar fills it reddens to ember, and it breathes faster.
- **SCREEN SAVER** runs on phosphor whatever Turbo is doing: the table is
  dark and the ball is its light.
- The pole is one and the same, so the roll goes on across the change; only
  the frames' segment and the sixteen colours are swapped, at an image's
  edge. The captive ball swaps with it.
- **Both frame sets are in memory on VGA** (28,536 bytes more; the level-1
  collision map this table has no use for is 48,000). CGA and Hercules keep
  the bit: they have no palette to glow by, and a Hercules has no room.
- Files: `ball/out2/k640-ball-bit.json`, `ball/out3/k640-ball-phosphor.json`.

NO CARRIER's ball is the **yellow** smiley (the owner, the same day; phosphor
"doesn't fit as well as I thought it might").

## 10. Where things live

| what | file |
|---|---|
| positions | `klayout.py`, the only place |
| the model | `ksim.py` (over `../sim/ffsim.py`), `ksim.js` (over `../sim/ffsim.js`) |
| the picture | `kart.py` |
| props | `kprops.py` |
| ball | `ball/` |
| clips | `clips/` |
| music | `music/` here; `tools/ffk640.py` packs it from here |
| the page | the public one (`../web/`); `k640.html` was its first |
