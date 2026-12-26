# Floppy Flipper

Floppy Flipper is pinball for a PC. It has three tables, each taller than the
screen, and the view follows the ball up and down. Every table has a dot
display set into its floor that says what to shoot next, music and sounds of
its own, and one long goal to work towards.

![The window: the tables on the disk, with a picture and the best score of the one selected.](shot:flipper-window)

- **Event Horizon**: a table round a black hole. Open the hole, lock three
  balls in it, and start the Singularity.
- **640K**: a table inside a PC. Build the computer card by card. It starts in
  green on black, and each card you fit gives it more colours, more sound and
  more that moves.
- **ESCAPEMENT**: a clock tower at night. Five jobs take its clock from seven
  to midnight, and then you make it strike twelve.

## Starting Floppy Flipper

The game has floppies of its own. Each 360KB disk carries the game and one
table, and the 720KB disk carries the game and all three. On the live USB
stick and CD it is in the `FLIPPER` folder. Double-click `FLIPPER.O88`.

It needs a VGA, CGA or Hercules display and 640KB of memory. An EGA shows the
CGA's picture. An MCGA cannot run it, and neither can the small system for
128KB machines. When there is too little memory, **Play** says how much the
table needs and how much there is.

Pick a table with the up and down arrows or a click, and press Enter or click
**Play**. From a floppy a table takes 10 to 25 seconds to load. The table opens
on a show of itself. Enter, or any key that has no other job, starts a game.
**H** shows the table's help pages at any time, as long as the game's disk is in
the drive.

![The first of a table's help pages.](shot:flipper-escapement-help)

## Playing

A game is three balls. A ball lost in its first seconds comes back once.

| Key | What it does |
|---|---|
| Left Shift, or Z | The left flippers |
| Right Shift, / or M | The right flippers |
| Space, or the down arrow | The plunger: hold it and let go. In 640K, Turbo |
| Left, right and up arrows | Nudge the table |
| P | Pause, and go on |
| H | The help pages. The left and right arrows or the flippers turn them |
| Enter, or R | A new game |
| Esc, or F | Back to the window |
| N | The next kind of sound: AdLib, the PC speaker, none |
| U | Music on or off |
| L | How many of the dot display's lines are lit |
| 1, 2 | Draw the ball at half the screen's rate, or at all of it |
| S | Fine scroll on or off (CGA and Hercules) |

Nudging saves balls, but too many quick nudges tilt the table: the flippers go
dead and the ball is lost.

To aim, hold a flipper up so that the ball stops on it. Let go, then flip as
the ball rolls. A late flip, near the tip, shoots hard across the table. An
early one, near the pivot, is soft.

## Event Horizon

![Event Horizon: a ball above the black hole, and the display saying what to shoot.](shot:flipper-event-horizon-play)

1. Pull the plunger. How far you pull it picks a top lane, and the lane that
   blinks pays 5,000.
2. Shoot the **ramp**, the violet track, from the left flipper. It opens the
   black hole.
3. Shoot the **hole** while it is open. It starts one of five modes, for 20
   seconds, and the display says what pays.
4. Knock down the seven **HORIZON** targets with the small upper flipper. That
   lights a lock. Shoot the hole to lock the ball. A new one comes to the
   plunger, and no ball is lost.
5. The third lock starts the **Singularity**: 100,000. The table goes dark, and
   the three balls are let go one at a time. The ramp, both orbits and all of
   HORIZON are jackpots of 10,000. The hole ends the ball and pays 20,000, and
   10,000 more for each jackpot that ball has made.

Two targets to the right of the hole light the kickback again, which throws a
ball back from the left side once.

## 640K

![640K at the start of a game, in green, with the ball riding the bus.](shot:flipper-640k-play)

There is no plunger. Any key sends the ball from the keyboard up to the
**bus** at the top, and a flipper key drops it into the card slot under it.

- A slot takes a **card** if you have the **parts**: 1 for its first card, 2
  for its second, 3 for its third. The slots are VIDEO (colours), SOUND,
  MEMORY (a bigger bonus), DISK (opens the drive) and TURBO.
- **Parts** come from memory chips (every eighth knocked out), from the
  processor (hit the ball inside it hard, to MUL or higher), from the bug that
  walks the table, and from the drive.
- The **drive** opens once a DISK card is in. When it is lit it runs the next
  of five programs for 25 seconds, and the display names the one thing to hit.
- **Turbo** makes everything faster and worth double while Space has it on.
  Switch it off before it overheats, or every shot pays a quarter until it has
  cooled.
- Run all five programs, bring VIDEO to 3, and shoot the drive once more to
  **boot** the machine. For 40 seconds every shot scores ten times and a lost
  ball comes back.

The cards you have fitted stay for the whole game.

## ESCAPEMENT

![ESCAPEMENT: the ball coming over the clock, and the job the owl asks for.](shot:flipper-escapement-play)

Hold a flipper key or Space and let go to send the ball up the shaft. The
clock stands at seven, and each of five jobs moves it on an hour. Do them in
any order:

- **Wind the spring**: hit the brass winding keys in both side walls.
- **Set the signals**: hit the three levers.
- **Wake the music**: get the ball into the music box.
- **Catch the mice**: hit their board, by the pendulum.
- **Start the clock**: send the ball round over it, or hit it from below.

The owl asks for one of them, and that one pays double. Knock on her head and
she asks for another. A job done brings out the cuckoo, worth 10,000 and a
ball save, and gives you a **turn back**: lose a ball while you have one, and
time runs backwards until the ball is yours again.

Shoot the ramp to put the ball on the **rail**. The lever you hit last says
where the rail goes. In the music box the flippers choose one of three songs,
and while it plays every score is doubled.

With all five jobs done it is **midnight**. Hit anything that is lit, twelve
times in 45 seconds, for 100,000 and a new night, which asks for a little
more.

## High scores

Each table keeps its three best scores. After a game that earns a place,
choose three letters: a Shift, the left and right arrows or / change the
letter, and Space, Enter or the down arrow takes it. You can also type them.
Backspace goes back a letter. The window shows the best score, and the display
shows all three between games.

## Options

![The options.](shot:flipper-options)

Press **O** in the window, or click **Options**. Enter or **Done** goes back.

| Option | Key | What it does |
|---|---|---|
| Sound | S | A sound card (an AdLib or a Sound Blaster) if one is fitted, the PC speaker, or none |
| Music | M | The music, apart from the effects |
| The dot display | D | How many of its lines are lit. Fewer are quicker to draw. "The table's choice" is right for most PCs |
| Ball every refresh | B | Moves the ball at the screen's full rate. The game times your PC and sets this for itself. Click it to decide yourself |
| Fine scroll | F | Smoother scrolling on CGA and Hercules. Grey on a VGA, which always has it |
| Tilt | T | How many nudges the table takes: Strict, Normal or Loose |
| Five balls a game | G | Five balls in place of three |
| The arrows flip | K | The left and right arrows work the flippers, and Z, / and the up arrow nudge. The Shift keys flip either way |

## Tables on other disks

A table is a file whose name ends in `.FFT`, and the window lists the ones
beside the game. With one floppy drive, click **Reload tables** (or press
**R**), change the disk when the window asks, and click it again. The new
disk's tables are listed and can be played. The window asks for the game's own
disk when it needs it back.

On a hard disk, keep the game and all its `.FFT` files in one folder.

## Files

The options and all high scores are in `SYSTEM\APPDATA\FLIPPER.CFG` on the disk
the game is on, so leave that floppy writable. Scores earned on another disk's
table are written when the game's disk is back in the drive.

If the disk cannot take them, because it is write protected, full or a CD, the
window says **Scores not saved**, and they are lost when it closes.

- [[EVENTHZN.FFT]]: Event Horizon
- [[640K.FFT]]: 640K
- [[ESCAPE.FFT]]: ESCAPEMENT

## Good to know

- An AdLib or a Sound Blaster plays the full music. The PC speaker plays a
  version of its own.
- On a 4.77 MHz PC the ball moves at half the screen's rate, which is 25 to 35
  pictures a second depending on the display.
- Close other programs first if the game says there is too little memory.
- A copied or damaged table file is refused with a message, and the window stays
  open.
