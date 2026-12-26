# 640K: the display's clips and pages

Nine clips for the table's 64 x 24 display and 58 pages of words, all from
`kclips.py` in this directory (run it with no arguments; it rewrites every file
here, this one included). The clips are section 7 of `../DESIGN.md`; the medium,
the format and the rules of cost are `../../clips/CLIPS.md`'s and are not
repeated.

- **The format** is the one `tools/ffdmd.py` reads: `<name>.json` beside
  `<name>.raw`. `<name>.gif`, `<name>-sheet.png` and `mono-<name>.png` are for
  looking.
- **Packed** is `tools/ffdmd.py`'s own stream for the clip, and **units** its
  worst frame after the first: span bytes and eight a row, which is what the
  guest pays to write one. Every stream is decoded by that file's reference
  decoder and compared before its size is quoted.
- **Event Horizon's seven, for the bar:** 200 frames, 26,372 bytes packed, means
  of 2.0% to 21.3% of dots a frame, a worst frame of 35.7%, worst units 575 (its
  jackpot).
- **What is over the bar.** Three clips have a frame that changes more dots than
  Event Horizon's worst: `boot`, `halt` and `signal`. In units, which is
  what the frame is budgeted by, all nine are under its 575.
- **How they were judged:** from the sheets, frame against frame, and from the
  one-bit sheets. Nobody has watched them at speed: the GIFs' timing was checked
  by their frame clocks and not by eye.

| clip | frames | seconds | packed | changed dots, mean | worst | changed rows, mean | worst units |
|---|---|---|---|---|---|---|---|
| `post` | 16 | 1.33 | 1,212 | 6.5% | 28.5% | 9.2 | 486 |
| `signal` | 16 | 1.33 | 3,192 | 16.8% | 41.2% | 17.9 | 538 |
| `video` | 18 | 1.50 | 1,572 | 6.1% | 27.2% | 9.6 | 369 |
| `disk` | 24 | 2.00 | 3,000 | 9.9% | 21.1% | 19.3 | 326 |
| `halt` | 20 | 1.67 | 3,035 | 17.1% | 48.3% | 8.7 | 475 |
| `memfull` | 22 | 1.83 | 2,337 | 10.3% | 22.9% | 14.0 | 306 |
| `parity` | 20 | 1.67 | 1,844 | 9.2% | 28.6% | 6.9 | 289 |
| `boot` | 42 | 3.50 | 4,071 | 11.0% | 44.5% | 10.4 | 461 |
| `gameover` | 22 | 1.83 | 1,092 | 4.5% | 32.7% | 3.2 | 393 |

All nine: 200 frames, 16.7 seconds, **21,433 bytes packed** as one blob.

**The holds are the clips' own lengths** (adopted 2026-12-23): the frame counts
are section 7's seconds times twelve, rounded up, and a hold lasts frames / 12.
post and signal 1.33 s, video 1.50, halt and parity 1.67, memfull and gameover
1.83, disk 2.00, boot 3.50.


## Power on (`post`)

**Played when:** LAUNCH, the first ball of a game.

**Shows:** A cursor alone in the dark. Then the machine counts its memory: 16K a chip, and the chips are the table's own, eight across. It counts the two rows that are on the board, gets to 256K, and beeps - the glass rings, the sound goes out - and prints OK. The three rows it did not find are left standing dark beside the number. They are the wall the player is about to break.

- 16 frames at 12 a second, 1.33 seconds; 1,212 bytes packed; 1,498 dots written after frame 0
- changed dots a frame: mean 100, worst 438 (frame 3); frame 0 lights 12, the last holds 500

**How it reads:** Reads at once: a number climbing, a beep, OK. It stops at 256K and not 640K on purpose. The table's bank is 24 chips of 16K, so a machine at the start of a game HAS 256K, and the three dark rows say what the game is. Frame 0 is almost black, which is the anticipation; the count is six steps and goes by in half a second, so it is a flutter and not something to read. Monochrome: good, the missing chips are small dots.

## The signal (`signal`)

**Played when:** LAUNCH, every ball after a game's first.

**Shows:** The ANY key goes down. A pulse leaves it and runs up a trace of the board, and the view climbs after it: vias, a chip, other traces falling away below. It turns on to the bus, slows, and is a ball again, over the five slots, exactly where the page that follows has it.

- 16 frames at 12 a second, 1.33 seconds; 3,192 bytes packed; 3,877 dots written after frame 0
- changed dots a frame: mean 258, worst 633 (frame 10); frame 0 lights 280, the last holds 421
- the pulse's path is 124 dots; the last frame is the ON THE BUS page without its words

**How it reads:** The key and the arrival read; the climb between them is six frames and is speed rather than a place. The pulse stays near the middle of the glass while the board falls past it, and turns on to the bus along the right edge, as the ball does on the table. The last four frames are the ON THE BUS page's dots, so the change to the page is only its words appearing. It is the dearest clip a second. Weakest: frames 8 to 10, where the slots come in from above in three jumps.

## Video (`video`)

**Played when:** VIDEO fitted; the bus holds the ball while it plays.

**Shows:** How do four shades of one amber say that colour has come? A chameleon. It is a line drawing on a one-bit card, sitting on a branch. It blinks. Then ink runs up it from the coil of its tail to its snout, a band at a time, and no two bands are alike: three shades, and three hatchings, which is how an engraver has always printed a colour in black. The bands go on moving up the body, which is the palette cycling, and the whole table is about to do it. A fly has been about all this time. The eye turns to it; the tongue is out and back in two frames; and the eye turns to you.

- 18 frames at 12 a second, 1.50 seconds; 1,572 bytes packed; 1,596 dots written after frame 0
- changed dots a frame: mean 94, worst 418 (frame 9); frame 0 lights 327, the last holds 650

**How it reads:** Not the test card DESIGN.md asked for: a test card in one hue is a grey scale, and drawn that way it said brightness and not colour. An animal that is known for changing says it with no hue at all. The outline, the crest and the turret eye stay bright throughout, so it is the same chameleon whatever it is wearing, in the line drawing and on a one-bit card alike. The coil is two dots thick, too thin for a hatching, and wears shades only. The inks move on three times. The last three frames are one picture, its eye on the player. Weakest: the fly is four dots, and may be missed until the tongue takes it.

## The drive (`disk`)

**Played when:** DISK: the drive has the ball and reads the next program.

**Shows:** A 5.25-inch disk slides in from the left and the lever drops. It spins up. The head comes in from the right on its arm, over the disk, one track at a time: a knock and a wait, a knock and a wait. At the last track the ring under it lights, the data runs back along the arm, and out of the end of it comes the name of what was found.

- 24 frames at 12 a second, 2.00 seconds; 3,000 bytes packed; 3,497 dots written after frame 0
- changed dots a frame: mean 152, worst 324 (frame 2); frame 0 lights 66, the last holds 550

**How it reads:** Reads as a disk, and as reading. The two-lobed sheen makes the spin plain; the knock is the head's square filling. AUTOEXEC is right for all five programs, since the page that follows names the one that was found, and it is the text layer's small font, so it is the smallest writing in the clips. Monochrome: good. Weakest: the lever (frames 4 and 5) is a bright bar and has to be taken on trust.

## HLT (`halt`)

**Played when:** HALT: the captive ball reaches the top and the whole table stops.

**Shows:** Instructions go by on a belt, one after another, as they do all game. One of them is HLT. It gets to the middle and everything stops at once: the picture tears, is caught half drawn with HLT cut across, and nothing on the glass moves by a single dot for more than half a second. That is the joke: the display has stopped too. Then the tear closes, and on it goes.

- 20 frames at 12 a second, 1.67 seconds; 3,035 bytes packed; 5,001 dots written after frame 0
- changed dots a frame: mean 263, worst 742 (frame 8); frame 0 lights 370, the last holds 448

**How it reads:** The belt is quick and is read by its boxes, not its letters; HLT is the only bright one and is legible from frame 4. Frames 10 to 17 are the same frame eight times: nothing is written for two thirds of a second, which is the clip's idea and also what it costs. Frames 8 and 9 are meant to be unreadable. Monochrome: good.

## 640K (`memfull`)

**Played when:** MEMFULL: the last of the 24 chips.

**Shows:** The table's wall, three rows of eight, dark. Light runs through it from corner to corner, each chip flaring as it is found. It runs through once more, and this time what it leaves behind is not chips but the number they make: 640K. Then the one thing that was ever said about it.

- 22 frames at 12 a second, 1.83 seconds; 2,337 bytes packed; 3,321 dots written after frame 0
- changed dots a frame: mean 158, worst 351 (frame 5); frame 0 lights 624, the last holds 403

**How it reads:** The two passes of light rhyme, and the second one leaves the number. IS ENOUGH is the joke; the message after it is 640K OK. The last four frames hold. Monochrome: good.

## PARITY CHECK 1 (`parity`)

**Played when:** TILT.

**Shows:** A byte and its parity bit, standing in a row. The table is shaken, and the bit at the end, which has nobody beside it, rocks, goes past the point and falls over. Then black, and the machine's own message for its own fault, in its own flat way: PARITY CHECK, and there is the 1, still lying where it fell. It has tilted.

- 20 frames at 12 a second, 1.67 seconds; 1,844 bytes packed; 2,681 dots written after frame 0
- changed dots a frame: mean 141, worst 440 (frame 2); frame 0 lights 329, the last holds 188

**How it reads:** The bit's rocking and its fall are the most like something alive in the set. The 1 lying down is legible because it was seen to fall; the last frame alone, cold, could be taken for a bar. The page after it says PARITY CHECK 1 in full for that reason. Monochrome: good.

## It boots (`boot`)

**Played when:** BOOT: the system disk, the machine finished and every program run.

**Shows:** os8088 starts, on its own terms. First its loading screen: 8088 in strokes, turning like a coin over a bar that fills. Then the desktop is painted from the top down - the menu bar with its chip, the grey, the drive, the Dock - and the Dock fills, a tile for each of the five programs that were run. The pointer goes to the drive; twice; the frame flies out; and there is a window, and in it the word a computer should say first.

- 42 frames at 12 a second, 3.50 seconds; 4,071 bytes packed; 6,933 dots written after frame 0
- changed dots a frame: mean 169, worst 684 (frame 13); frame 0 lights 138, the last holds 815

**How it reads:** os8088 as it is: the 8088 that turns like a coin and the bar are its loading screen (kernel/splash.inc), and the desktop has the menu bar with its chip, the grey, a drive, the Dock and its tiles, and a window with a striped title and a close box. The Dock has a tile for each program run. Five frames of the 8088 are the mirror image, 8808, which is what the back of a coin is. The window's word is the largest thing that fits and holds for the last seven frames with its caret blinking. Weakest: the drive under the pointer is a cluttered fifteen dots, and the grey is a fine checker that a hard threshold turns into a pattern.

## The tube goes off (`gameover`)

**Played when:** GAMEOVER.

**Shows:** The words, and somebody turns the set off. The picture is squashed flat from above and below, is a white line across the glass, draws in from both ends to a dot, and the dot stays - as it did, after bedtime - and fades.

- 22 frames at 12 a second, 1.83 seconds; 1,092 bytes packed; 1,462 dots written after frame 0
- changed dots a frame: mean 70, worst 502 (frame 5); frame 0 lights 598, the last holds 0

**How it reads:** Nobody who has owned a tube needs it explained. The words hold for five frames, the collapse is three, and the dot is half of the clip. The last two frames are black. The cheapest a second. Monochrome: good, the dot shrinks as it fades.

# The pages

`kscenes.json` has them as data; `kscenes.png` is every page with example
figures, `mono-kscenes.png` the same on a one-bit card, and `page-*.gif` the ones
that move. The previews are drawn from the JSON, so what it says is what is
there.

**The two glasses show one canvas** (FLIPPER-SPEC 55), so every page is on both.
The table's column says which one the player is looking at when it comes up:
*upper* is the monitor (world y 54), *lower* the panel (y 412), *either* means
the ball may be at any height.

**Fonts** are the two the engine has: 5 x 7 for figures and titles (ten
characters) and 3 x 5 for words (sixteen). Every character used has a glyph;
the script stops if one has not. 3 x 5 has no `%`, `&` or `$`. Most lines begin
on a multiple of four dots, a canvas byte, as `fd_small` wants. Those that do not
are LAST STOP, every right-aligned figure and a centred line of an odd number.

**What the engine must learn to draw** beyond its lines of words: a filled box
and an outline; a small sprite (`sprites` in the JSON); a bar, plain or cut into
cells; the bank of forty; the five slots. `blink` is the lamps' half period.

**Order.** A clip comes first, then its page. `onbus` holds while the ball rides
and puts off a card's page until the ball is off, except that `video` plays over
it, bus and ball held, and `video1` to `3` then follow for a second before the
bus page is back. A program's page (`run`) is the objective while it runs.

**Elements.** `text`: font, x, y, words with {FIGURES}, level; `align` "center"
(in the middle by its dots: `ffdmd.py middle()`) or "right" (ending at column 62). `box`, `frame`:
x, y, w, h, level; a box with `upto` and `step` is drawn only if that value has
reached the step. `sprite`: name, x, y; `.` is see-through. `bar`: `value` of
`max`, `ground` the level of what is empty, `seg` [on, off] whole cells. `bank`,
`ball` and `slots` as in `kclips.py`. `blink`: "on" shows in the lit half only,
"off" in the other.

| page | what it says | which display | what brings it | until |
|---|---|---|---|---|
| `anykey` | {SCORE} / PRESS / ANY / KEY / BALL {BALL} OF {BALLS} | lower | SERVE: the ball lies on the keyboard | LAUNCH (the clip) |
| `onbus` | FLIP TO GET OFF | upper | ONBUS: the ball rides the bus, from the launch, a slot or the drive | OFFBUS |
| `laststop` | LAST STOP | upper | ONBUS, the fourth turn: it is about to drop by itself | OFFBUS |
| `video1` | VIDEO / FOUR COLORS / 2 MORE CARDS | upper | CARD(0), the slot now at 1 | 3 s |
| `video2` | VIDEO / SIXTEEN COLORS / 1 MORE CARD | upper | CARD(0), the slot now at 2 | 3 s |
| `video3` | VIDEO / 256 COLORS / VIDEO IS FULL | upper | CARD(0), the slot now at 3 | 3 s |
| `sound1` | SOUND / THREE VOICES / SPEAKER KICKS | upper | CARD(1), the slot now at 1 | 3 s |
| `sound2` | SOUND / FM SYNTHESIS / 1 MORE CARD | upper | CARD(1), the slot now at 2 | 3 s |
| `sound3` | SOUND / 16-BIT STEREO / SOUND IS FULL | upper | CARD(1), the slot now at 3 | 3 s |
| `memory1` | MEMORY / BONUS X2 / AT BALL'S END | upper | CARD(2), the slot now at 1 | 3 s |
| `memory2` | MEMORY / BONUS X3 / AT BALL'S END | upper | CARD(2), the slot now at 2 | 3 s |
| `memory3` | MEMORY / BONUS X4 / MEMORY IS FULL | upper | CARD(2), the slot now at 3 | 3 s |
| `disk1` | DISK / DRIVE A IS OPEN / SHOOT IT | upper | CARD(3), the slot now at 1 | 3 s |
| `disk2` | DISK / DISKS SCORE X2 / SHOOT DRIVE A | upper | CARD(3), the slot now at 2 | 3 s |
| `disk3` | DISK / DRIVE ALWAYS LIT / DISK IS FULL | upper | CARD(3), the slot now at 3 | 3 s |
| `turbo1` | TURBO / SPACE FOR TURBO / RUNS 12 SECONDS | upper | CARD(4), the slot now at 1 | 3 s |
| `turbo2` | TURBO / MORE COOLING / RUNS 16 SECONDS | upper | CARD(4), the slot now at 2 | 3 s |
| `turbo3` | TURBO / MORE COOLING / RUNS 20 SECONDS | upper | CARD(4), the slot now at 3 | 3 s |
| `cardfull` | {CARD} / {CARD} OK / {POINTS} | upper | CARDFULL(i) | 2 s |
| `needparts` | {SCORE} / {CARD} CARD / NEEDS {N} PART{S} | upper | NEEDPARTS: slot in bits 0 to 3, how many are missing in bits 4 to 7 | 2 s |
| `load1` | DEBUG / CATCH / THE BUG | lower | PROGRAM(1), as the `disk` clip ends | 2.5 s, or ONBUS |
| `run1` | {SCORE} / A>DEBUG / {SECS} / CATCH THE BUG | either | from PROGRAM(1)'s page until PROGEND | PROGEND |
| `load2` | MEMTEST / HIT / THE CHIPS | lower | PROGRAM(2), as the `disk` clip ends | 2.5 s, or ONBUS |
| `run2` | {SCORE} / A>MEMTEST / {SECS} / HIT THE CHIPS | either | from PROGRAM(2)'s page until PROGEND | PROGEND |
| `load3` | BENCHMARK / HIT THE / CPU HARD | lower | PROGRAM(3), as the `disk` clip ends | 2.5 s, or ONBUS |
| `run3` | {SCORE} / A>BENCHMARK / {SECS} / HIT THE CPU HARD | either | from PROGRAM(3)'s page until PROGEND | PROGEND |
| `load4` | RECALC / THROUGH / ANY 3 SLOTS | lower | PROGRAM(4), as the `disk` clip ends | 2.5 s, or ONBUS |
| `run4` | {SCORE} / A>RECALC / {SECS} / ANY 3 SLOTS | either | from PROGRAM(4)'s page until PROGEND | PROGEND |
| `load5` | SCR SAVER / TOUCH / ANYTHING | lower | PROGRAM(5), as the `disk` clip ends | 2.5 s, or ONBUS |
| `run5` | {SCORE} / A>SAVER / {SECS} / TOUCH ANYTHING | either | from PROGRAM(5)'s page until PROGEND | PROGEND |
| `total` | {SCORE} / RECALC TOTAL / {POINTS} | either | RECALC: the third slot, its 30,000 | 2 s |
| `progend` | {SCORE} / A>{PROGRAM} / {POINTS} | either | PROGEND | 2 s |
| `sysdisk` | {SCORE} / SYSTEM DISK / SHOOT DRIVE | either | PROGEND with all five run and VIDEO at 3, and then as the objective | DISK |
| `bootrun` | {SCORE} / OS8088 IS UP / {SECS} / ALL X10 / {KB}K | either | from the `boot` clip's end, 40 s | PROGEND |
| `memory` | {KB}K / OK / {LEFT} TO GO / PART IN {NEXT} | either | CHIP(i) | 2 s after the last chip |
| `turbo` | {SCORE} / TURBO  ALL X2 / HEAT | either | TURBOON; it takes turns with the objective while Turbo is on, and stays from 75 | TURBOOFF |
| `hot` | {SCORE} / OVERHEATED / QUARTER SCORES | either | HOT: it has tripped out; after 3 s it takes turns with the objective | the bar is empty |
| `pc` | {OP} / {POINTS} / CPU | either | PCHIT, PC(k) | 1.5 s |
| `bug` | BUG CAUGHT / {POINTS} / SWITCH LIT | either | BUG | 2 s |
| `switch` | {SCORE} / BIG RED SWITCH / BACK ON | lower | SWITCH | 2 s |
| `shut` | {SCORE} / DRIVE NOT READY / FIT A DISK CARD | lower | DRIVESHUT | 1.5 s |
| `next` | {SCORE} / FILL THE SLOT / {CARD} | either | play with no program on: the objective | a message or a program |
| `drivelit` | {SCORE} / SHOOT DRIVE A / RUN {PROGRAM} | either | no program on, the drive open and lit: the objective, by turns with `next` (alone when no card can be bought) | DISK |
| `findparts` | {SCORE} / EARN PARTS / BUG CHIPS CPU | either | no program on, no card can be bought and the drive is not lit: the objective | a part |
| `status` | {SCORE} / BALL {BALL} / {KB}K / HIGH {HIGH} | either | takes turns with the objective, 4 s and 2 s |  |
| `hltlit` | {SCORE} / HLT IS LIT / FOR EXTRA BALL | either | MEMFULL, the first of a game, after its clip | 3 s |
| `extra` | EXTRA BALL / +1 | either | EXTRA, after the `halt` clip | 3 s |
| `saved` | {SCORE} / BALL SAVED / PRESS ANY KEY | lower | SAVED | 2.5 s |
| `warn` | {SCORE} / DANGER / ONE MORE TILTS | either | TILTWARN | 1.5 s |
| `parityp` | PARITY CHECK 1 / BALL {BALL} IS LOST | lower | TILT, once its clip has played | BALLEND |
| `bonus` | {TOTAL} / {KB}K AT 100 / MEMORY CARD X{MULT} | lower | BALLEND | 2.5 s, or a key |
| `over` | {SCORE} / GAME OVER / PRESS ANY KEY | lower | GAMEOVER, after its clip | a key, 6 s, then `high` by turns |
| `high` | BEST SCORE / {HIGH} / 640K IS ENOUGH | lower | GAMEOVER, by turns with `over` | a key |
| `newhigh` | NEW HIGH SCORE / {SCORE} | lower | GAMEOVER with a score past the best | a key |
| `atitle` | 640K / FLOPPY FLIPPER | either | attract, by turns | 3 s |
| `atkey` | PRESS ANY KEY / (WHERE IS IT?) | either | attract, by turns | 3 s |
| `atplay` | ABORT, RETRY, / PLAY? | either | attract, by turns | 3 s |
| `athelp` | PRESS H / FOR HELP | either | attract, by turns | 3 s |

Notes on some of them:

- `anykey`: The ANY key goes down and up at the lamps' blink. No rule: the key's frame stands where it was.
- `onbus`: The ball's column is 5 + 13 * (x - 24) / 32 for the ball's world x, 24 to 152: the slots are at 32 apart on the table and 13 here. The lit slot is the only one ever filled, in both halves of the blink. On the last of the four turns the words are LAST STOP, at column 14.
- `bootrun`: The bar is the memory's, not the clock's: 640K is the post at column 45 and it is past it. KB climbs with every shot from 640 toward 1024, and PAST is KB less 640.
- `memory`: The bank is the one in `post`: its first two rows are the board's. A chip knocked out lights the next cell, not its own. CHIPS is 16 and the chips out; KB is 16 times that. The score is off for as long as this is up.
- `turbo`: Eleven cells. From 80 the word is HOT! and blinks.
- `hot`: Every shot pays a quarter until the bar is empty.
- `pc`: The five steps as the shaft has them, NOP at the foot. Those up to the one reached are bright.
- `bug`: The last line only if SWITCHLIT came with it.
- `parityp`: No score and no rule: a machine that has stopped shows its message and a cursor.
- `bonus`: TOTAL counts up a KB at a time as the bar empties into it, a second and a half in all, then goes to the score.
- `high`: The last line is there when the best is 640,000 or more.

On a card with fewer colours the VIDEO card's first line is not the VGA's: CGA
CYAN AND MAGENTA, GREEN AND RED, CYAN RED WHITE; Hercules MORE LIGHT, MORE
STILL, ALL THE LIGHT (`video_card_words`). The CGA's are its plate's colour sets
(`../KPROPS.md`).
