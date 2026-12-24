# The retro computer table - four designs to choose from (first pass)

**Status: done (2026-12-24). 640K is the game's second table:
[FLIPPER-SPEC](../../FLIPPER-SPEC.md) 70 to 88, 104 and 106, its design
`docs/plans/floppy-flipper/k640/DESIGN.md`.** NO CARRIER came second and was not built; the owner said
"we might end up just doing both", so it stands in
[FLOPPY-FLIPPER-NEXT.md](../FLOPPY-FLIPPER-NEXT.md) with its playable layout, its picture and three
balls. VBLANK and SIDE B were not chosen. What follows is how it was argued.

**The owner's answer to this first pass (2026-12-23): 640K is closest to what
they meant, NO CARRIER is second and "we might end up just doing both", and
all but NO CARRIER sit too close to Event Horizon's shape. Section 9 is the
second pass on those two: new layouts, playable.**

**As it was written: blue sky, for argument.** The owner asked for a first design pass
that is not held to the engine as it stands, at Event Horizon's quality of
art, with a lot of palette animation, and free to leave the plan's pitch
(*Boot Sector*, [FLOPPY-FLIPPER-PLAN.md](FLOPPY-FLIPPER-PLAN.md) section
16.2). Nothing here is decided, no position has been played, and no engine
work has started. Where a design needs something the engine does not have,
section 7 says so.

Each design has a computed picture of the whole table with its palette
animation running, made under the VGA's real rules (256 colours, 64 of them
the art's, 160 for everything that moves). `../floppy-flipper/retro/viewer.html`
plays all four: scroll the camera, switch the table's states, fire the
one-shot effects.

| | in one line | what is new about it |
|---|---|---|
| **640K** | build a computer from a bare 1981 machine to a loaded 1990 one, and watch the table's own graphics and sound get better | the whole table is redrawn by each video card you earn; the music is too |
| **NO CARRIER** | 2:47 AM, 1987: get the ball out of your bedroom, down the phone line and onto the board before Mom picks up | two playfields joined by a wire; the best scoring is somewhere you have to connect to, and can be cut off from |
| **VBLANK** | the table is a demo, and playing it well is what makes the music and the pictures | the shots un-mute the song; one patch of table plays any effect at all |
| **SIDE B** | the playfield is a spinning floppy disk, something is living on it, and the table has another side | the target moves under the ball; the whole table turns over to a second picture hidden in the first |

## 1. Seven things a palette can do that Event Horizon does not

Event Horizon uses two kinds of palette animation: a lamp, and a run of
colours that goes round. These are the ideas the four designs draw on. They
are why "a lot of palette animation" can mean more than more chase lights.

1. **The two-axis canvas.** Give a patch of floor 64 colours, and number its
   pixels by *two* things at once: 8 steps of radius and 8 of angle, say. The
   same painted pixels then play a tunnel, a spiral, turning rays, a radar
   sweep, a pulsing ring, or a disk with individually lit sectors, chosen by
   what is written into the 64 colours. One picture, any effect.
2. **The one-shot.** A run that sits still until something is hit, and then
   plays once. Number the floor by distance from a bumper and a hit sends a
   ring of light out across the table.
3. **The remap.** Rewrite every colour as an older video card would show it.
   A whole table becomes green phosphor, or four colours, in 64 to 224 writes
   spread over a few frames.
4. **Two pictures in one.** Number pixels by "what shade in picture A" and
   "what shade in picture B". One palette shows A, the other B, and a fade
   between them is a dissolve. The second picture costs no drawing at all.
5. **The flip-book.** Paint a small thing in several places at once, one
   colour each, as a handheld LCD game does. Lighting them in turn walks it.
6. **The fill.** Number a bar, a pipe or a bolt of lightning along its length
   and move a threshold: it fills, drains or strikes.
7. **Data, not decoration.** A run whose colours are the game's own state: a
   disk's sectors, a memory map, a song's four channels. It moves because
   something happened.

What they cost is in section 7. The short form: a colour is 114 clocks
[measured: the plan, 9.3] wherever and however large it is, and about 98 fit a
35 Hz frame if nothing else wants the window.

## 2. 640K

*Every table lets you win points. This one lets you win parts.*

![640K: VGA, power-on, mono, four colours, sixteen, Turbo - the same pixels six times](../floppy-flipper/retro/out/k640-scenes.png)

**The idea.** You start with the machine as it left the shop in 1981: a bare
board, one memory bank, a speaker and a green screen. Every major shot is a
part. Fit it and the machine changes: what you see, what you hear, how fast
the ball runs, how much you score. A good player ends the game on a different
table from the one they started on.

**The hook: the table upgrades its own graphics.** The game opens in **mono**:
the entire table in green phosphor. Earn the first video card and it bursts
into **four colours**; the next, **sixteen**; the last, the full 256. Nothing
is redrawn. It is the remap of section 1, and it is this project's own history
told as a reward. Sound does the same: the song begins as bare speaker beeps,
gains arpeggios, and the sound card swaps in the FM version of *the same tune*
on the next bar.

**The layout** (640 lines tall, on purpose: a line is a kilobyte, and the
left wall is marked off 0K to 640K).

| y | zone | what is there |
|---|---|---|
| 0-75 | the expansion bus | the arch; **five top lanes between six card slots**: VIDEO, SOUND, MEMORY, DISK, TURBO. The lit lane is the card on offer, and the flippers move the light, so the plunge chooses your build. The power supply's **fan** turns in the top left corner |
| 75-155 | the capacitors | three pop bumpers as electrolytic cans. Each hit sends a ring of charge out through the traces |
| 160-208 | the monitor | display 1, set in a screen's bezel |
| 215-395 | the processor | **the big toy**: an open chip, its die lit like a city seen from the air. Clock ripples run out from it along every trace on the board. Its middle is the capture: FETCH |
| 215-395, left | memory | **nine drop targets, one chip each: M E M O R Y O K, and the ninth is parity** |
| 215-395, right | the drive bay | a floppy drive's slot is the lock scoop, its lamp lit while it "reads". Below it the hard disk, a spinning platter: a turntable |
| 395-470 | the open board | DIP-switch stand-ups that really toggle; the coprocessor's empty socket; the speaker cone, whose rings move with the music |
| 475-523 | the front panel | display 2, with the TURBO button and its light |
| 500-610 | the flippers | slingshots, inlanes, outlanes |
| 610-640 | the keyboard | the apron is a row of keys: F1 to F10 are the bonus ladder, and the lamp in the drain is **PRESS ANY KEY** (shoot again) |

The ramp is a **ribbon cable** with its red edge stripe. The orbits are the
address and data buses.

**The rules.**

- **Five upgrade tracks**, three steps each. *Video* (mono, 4, 16, 256
  colours) also raises what every lamp is worth. *Sound* (beeper, FM,
  digital) adds the callouts. *Memory* (64K to 640K) is the bonus multiplier,
  counted up on the display like a power-on test. *Disk* is locks. *Turbo* is
  a button you can press: the ball and the scoring both run faster until you
  press it again. **You choose the risk.**
- **Jobs** are the modes, started at FETCH: *Compile* (every target is an
  error to clear against a clock), *Recalculate* (a grid of cells; a lit cell
  changes its neighbours), *Parity Error* (one bad chip wanders the board and
  must be hit), *Screen Saver* (lights out, and anything you touch lights
  up), *Low Memory* (the lamps go out one by one until you free some).
- **Locks** are three disks fed to the drive: "insert disk 3 of 3".
- **The final mode: it boots.** With every track full, the last lock loads
  the operating system, and it is os8088. Its desktop draws itself on the
  display, and the score runs past the 640K mark up into the arch.

**What moves.** Data packets along every trace (three runs at different
speeds); the clock ripple; the die's city lights; the fan; the platter; the
speaker's rings; charge rings from the bumpers; the monitor's scan bar; the
drive lamp; heat over the processor in Turbo.

**What painting it changed.** The hard disk is above the drive and is
something to look at: there was no clear floor for a turntable outside the
shot lines. The wall is too thin for the whole 0K to 640K scale, so four marks
stand in the left orbit. Four and sixteen colours need a **mapping picked by
hand for each art colour**, not a nearest-colour rule, which made the CGA
almost all magenta.

**On the other cards.** The best of the four: the mono machine *is* the
Hercules and the four-colour one *is* the CGA. Their upgrades change the CGA's
palette register, the pattern density or the brightness, plus everything you
hear and score.

## 3. NO CARRIER

*The phone line is the ramp.*

![NO CARRIER: online, offline, dialing, and Mom on the line](../floppy-flipper/retro/out/nocarrier-scenes.png)

**The idea.** A bedroom at 2:47 AM. The ball starts on the desk, and the
place you want to be is a bulletin board on the other side of town. Dial,
get through the handshake, ride the wire up over the sleeping houses, and
you are on: a neon city drawn in text characters, with its own flippers and
three times the scoring. Until the line drops.

**The hook: two playfields and a connection.** The upper third is a small
complete table with two flippers of its own. Losing the ball up there does
not end it: it is **NO CARRIER**, and the ball falls down the wire to the
bedroom, where you dial again. So a drain has two depths, and the whole game
is about getting back online and staying there.

**The layout** (700 lines).

| y | zone | what is there |
|---|---|---|
| 0-250 | **the board** | the city, a skyline of block characters under a sky of moving colour. Three doors (scoops): FILES, DOORS, CHAT. Bumpers are the other callers, each with a handle. The sysop's tower stands in the middle. Two short flippers at y 235 |
| 250-480 | **the wire** | the town from above and in front: roofs, lit windows, poles, a water tower with a red beacon, rain. **Wire ramps are phone lines** with the bits running along them, up in one colour and down in another. Display 1 is the exchange's panel. In the middle, a **keypad** of twelve lit keys |
| 480-700 | **the bedroom** | a desk under a lamp. The modem, with its **eight lights** (HS AA CD OH RD SD TR MR); the screen (display 2); posters, a digital clock, a stack of disks. The slingshots are cassettes. Beside the left outlane is **the door, with a line of light under it** |

**The rules.**

- **Dial.** Three shots on the keypad ring a number. Different numbers are
  different boards, found by exploring: a friendly one, an elite one, one
  that is not in the book. Handshake is a hurry-up: hit CONNECT's seven
  letters in time, and the faster you do it the **better your speed**: 300,
  1200, 2400, 9600. Speed is the online multiplier, and it is visible,
  because it is how fast the bits run along the wires.
- **You have 45 minutes left.** Online time is a clock; shots buy more.
- **The download** is the long game. A file arrives in blocks, one for each
  shot, and it carries on **from ball to ball**. Finish one and it is a big
  award. Lose the line without the RESUME kickback lit and it starts again.
- **Mom.** Noise wakes the house: tilt warnings, too many slingshot hits. The
  light under the door grows. Fill it and she picks up the phone: the board
  dissolves into line noise and you have a few seconds to shoot **I'M ON THE
  MODEM!** or lose the connection. It is the tilt, made into a character.
- **Doors** are the modes, each a small game from a board's games menu, one
  of them played on the display as the video mode.
- **The final mode:** become the sysop. Three callers locked, the city goes
  to full colour, and every line in the town rings.

**What moves.** Bits on the wires, both ways; the sky; neon signs; windows
going on and off as people wake; rain; the beacon; all eight modem lights,
with the real meaning of each; the lamp's glow; the keypad; the light under
the door.

**What painting it changed.** Four bumpers, not three. The connection speeds
became a ladder of lamps over the monitor. The town is seen through the
bedroom window, which is what joins the two worlds. The keypad fills the
middle of the town, so the flat floor there is small: play has to say whether
there is enough of it.

**On the other cards.** Cyan, magenta and white is the palette a text-art
city would have chosen. On Hercules the town at night is white windows on
black. Wires become a few moving poses.

## 4. VBLANK

*The table is the demo.*

![VBLANK: tunnel, plasma, fire, rays, checker, crash](../floppy-flipper/retro/out/vblank-scenes.png)

**The idea.** A demo party, 1990. The table is a production, and it is not
finished: at the start there is a drum loop and an empty screen. Every shot
puts in a part. Play well and the table plays its own soundtrack and visuals
at full tilt.

**The hook: you un-mute the song.** The music has four channels: drums, bass,
chords, lead. Each belongs to a side of the table, and shooting it brings that
channel in. All four playing is the reward *and* the multiplier; drain and
they drop out. Lamps, bumpers and bars are driven from the song's own rows, so
the whole table pulses in time, and a shot made **on the beat** scores double.

**The second hook: the stage.** The middle of the table is a disc 170 pixels
across, on the two-axis canvas. Every mode is an effect and every effect is
the same pixels: tunnel, plasma, fire, rays, checkerboard. Changing mode
changes the entire centre of the table on a beat.

**The layout** (600 lines).

| y | zone | what is there |
|---|---|---|
| 0-65 | the arch | stars in three layers, drifting sideways at three speeds; four top lanes, one for each channel |
| 65-150 | the title | the table's name in chrome letters, with a gradient running through them, over the arch of the ramp. Bumpers are three shaded vector balls |
| 155-203 | the pattern | display 1: the song's rows going by. A bank of **level meters** stands on each side of it |
| 205-385 | the stage | the disc, in a lighting truss with spotlights. Its centre is the capture |
| 205-385, left | the bank | drop targets: **G R E E T Z** |
| both edges | the copper | the orbit lanes are floored with colour bars that roll the way the ball is meant to go |
| 385-470 | the floor | a **checkerboard running away toward the stage in perspective**, sliding under the ball |
| 445-493 | the scroller | display 2: score, and a scrolling message between balls |
| 470-600 | the flippers | speakers for slingshots, their cones pumping; the apron is a mixing desk with faders for the bonus ladder |

The ramp is a **twister**: a four-sided bar that seems to turn along its
length.

**The rules.**

- **Channels** are the multiplier (one to four) and drop out one at a time.
- **The compo** is the mode ladder: tunnel, plasma, fire, vectors, stars, each
  a different shot pattern with its own effect. Finish one and it goes in the
  demo.
- **Sync** is a skill nobody has asked of a pinball player: keep a run of
  on-beat shots going.
- **The final mode is the demo itself**, playing back in order every effect
  you finished, with the shots called by the music. Its length is what you
  earned.
- **Tilt is a crash**: a flashing red box, and silence.

**What moves.** Nearly everything. It is the table for the owner's "busy and
active", and the one most likely to be too much: an uncovered ball path and a
calm floor under the flippers are part of the design.

**What painting it changed.** The name went up into the arch, above the lanes.
Each effect also rewrites six of the art's own colours, so the light in the
whole room changes with it, for six writes. All 160 moving colours are spent,
and there are still no lamps for the compo ladder or the locks.

**On the other cards.** The weakest. CGA and Hercules have the music hook in
full, but the stage would be a few drawn poses. It needs its own art there.

## 5. SIDE B

*The game is called Floppy Flipper. So flip it.*

![SIDE B: side A, infected, being formatted, and side B](../floppy-flipper/retro/out/sideb-scenes.png)

**The idea.** The table is the inside of a disk drive, and the disk is the
playfield: a spinning 5.25-inch disk nearly as wide as the table, with the
head riding over it on its rail. Your score is on it. So is something else.

**The hook: a target made of data.** The disk is five tracks of eight sectors,
each sector a colour of its own, turning under the ball. Each has a state:
empty, written, bad, infected. The head sits still, so what a shot hits is
**whichever sector is passing**: read it, write it, or clean it. You can see
the one you want coming round. It is a timing shot that needs no new object:
the disk's picture *is* the game's memory.

**The second hook: the other side.** Fill side A and the table flips. Same
rails, same pixels, **a different picture**: the clean steel drive turns into
the infected one, acid green and violet, and growths that were in the metal
all along come up out of the floor. Section 1's two pictures in one. The music
flips to its minor key, the disk turns the other way, and every shot means
something else.

**The layout** (600 lines).

| y | zone | what is there |
|---|---|---|
| 0-60 | the mouth | the arch as the drive's front slot; three top lanes: A:, B:, C: |
| 60-125 | the motor | bumpers are the stepper motor's three coils; a **drive belt** runs round a flywheel and down the right side |
| 125-173 | the controller | display 1, among the drive's own chips |
| 180-420 | **the disk** | radius 112, over a floor of machined metal. A turntable: it carries the ball round. **The spindle is the capture.** The head's arm comes in from the right on its rail, and a ramp runs along the top of it |
| 180-420, left | the bank | eight drop targets: **F O R M A T C :** |
| 420-475 | open floor | the index hole's lamp; write-protect tab (the kickback); stand-ups |
| 448-496 | the label | display 2 is the disk's paper label, with a score written on it |
| 478-600 | the flippers | |

**The rules.**

- **Write** sectors by shooting the disk while the head is lit. A complete
  track lights a lock; five tracks fill the side.
- **The virus** starts in one sector and spreads to its neighbours as you
  play. It is a second player. Clean a sector by hitting it as it passes.
  Ignore it and it eats your bonus, in front of you.
- **Modes:** *Format* (a sweep wipes the disk; stay ahead of it), *Defrag*
  (carry sectors to where they belong), *Head Crash* (the head comes loose
  and swings: it is the bash toy), *Copy Protection* (hit the one sector that
  should not be there), *Undelete* (a word with its first letter missing).
- **Side B** is a whole second ladder with the scoring turned up. The final
  mode is there: the thing on the disk has a face, and it is forty sectors
  wide.

**What moves.** The disk (40 colours of real state); the hub and flywheel;
the belt; the coils firing in order; the head's sparks; traces on the
controller; and on side B, the growths breathe.

**What painting it changed.** The ramp is a way out rather than in: the
spindle throws the ball up the head's rail and down a wire to the right
inlane. The hidden picture costs 16 colours and is laid over 44% of the
table, and side A gives no hint of it.

**On the other cards.** Middling. The disk is a real prop: at this size a CGA
would redraw a sector or two a frame, not forty. The state survives, the
smooth turning does not. Side B is a second background, which on those cards
is a second picture on the disk.

## 6. Which one

| | 640K | NO CARRIER | VBLANK | SIDE B |
|---|---|---|---|---|
| says "retro computer" at a glance | strongest | strong | for those who know | strong |
| new idea in the *play* | choose your build; Turbo | two depths of drain; Mom | the beat | moving, living target |
| new idea on the *screen* | the table's graphics improve | a city you reach | the stage | the table turns over |
| how busy | high, and it grows | medium | highest | high at the centre |
| unlike Event Horizon's shape | a little: centre toy, two orbits | most: two storeys | a little: centre toy | some: the centre is a floor you play on |
| engine work asked for | least | most | sound first, then palette | palette and turntable |
| CGA and Hercules | best | good | weakest | middling |

**The recommendation is 640K.** It is the one only this project could make: a
game that runs from a mono 5150 to a VGA, about a machine that grows from one
to the other. Its progress is visible from across the room, every player's
table ends up different, and it asks least of the engine because its best
trick is a palette write. Its weak point is its shape, which is Event
Horizon's: a toy in the middle, an orbit each side, bumpers above.

**NO CARRIER runs it close, and closer now that it is painted.** It has the
best picture and the best story of the four. If the second table should feel
like a different *game* from Event Horizon rather than a better-dressed one,
it is the choice, and its price is in section 7.

**Two ideas can move.** SIDE B's flip works on any table: 640K's virus mode
could turn the motherboard over the same way. VBLANK's un-muted channels are
already half of 640K's sound upgrades.

VBLANK and SIDE B are each good enough to be a table in their own right later,
and "demo scene" and "virus" need not be used up here.

**Also thought of, and left:** a school computer lab after hours (a story, but
no toy); a mainframe hall with punched cards (a lovely look, but not anyone's
childhood); inside an arcade cabinet's tube (Event Horizon with scan lines).

## 7. What they would ask of the engine

Not a plan: a list for the owner and the engine track to argue with. Costs are
arithmetic from the plan's measured 114 clocks a colour, not measurements.

| ask | wanted by | rough cost, and the hard part |
|---|---|---|
| **run programs**: a run plays any list of colour frames, not only a rotation | all | data in the table file; the same writes as now |
| **one-shot runs**, fired by a rule | all | a counter per run |
| **the remap**: every colour written from another table, spread over frames | 640K, SIDE B | 224 colours is about 26k clocks, so 3 to 5 frames. The mood already does 64 this way; cycles and lamps must fetch from the remapped set too |
| **the two-axis canvas**, 64 colours | VBLANK, SIDE B; 640K small | 7.3k clocks a step. At 17 steps a second it is a third of the palette window. It needs the window to be shared by priority |
| runs driven by game state (sectors) | SIDE B, 640K | the rules script writes a run's colours |
| the song's rows as events; channels muted by rules | VBLANK, 640K | the sequencer already knows its row; muting is a mask |
| a second pair of flippers, and a drain that is not a drain | NO CARRIER | never both pairs in view, so no frame gets dearer; the physics has three flippers today |
| tables taller than 600 | 640K, NO CARRIER | a VGA plane holds 819 lines. 700 leaves 119 for the sprite sheet and save-under, against today's 219: **the tightest item here** |
| a turntable's sideways push | SIDE B, 640K | a force field with a direction from the angle; the plan's catalogue has it |

What the four pictures actually use, counted by the script that painted each:

| | 640K | NO CARRIER | VBLANK | SIDE B |
|---|---|---|---|---|
| moving colours, of 160 | 158 | 159 | 160 | 160 |
| separate animations | 21 | 20 | 16 | 17 |
| share of the table's pixels that belong to one | 14% | 21% | 22% | 58% |
| colour writes per 35 Hz frame, on average (about 98 fit) | 47 | 48 | 69 | 43 |
| the plate, zlib level 9 (Event Horizon's is 44,392) | 49,172 | 50,980 | 50,187 | 55,175 |

These are averages: no frame's worst case has been scheduled, and the ball,
the lamps' rules and the displays want time too. Nothing has run on the
engine or in an emulator.

## 8. If one is chosen

1. The owner picks one, or parts of several.
2. A layout to scale with the shots drawn, and a second art pass on it.
3. The layout goes into the host model and the browser build, and is played,
   before any more art.
4. The engine asks it needs go to the engine track as a list with prices.

## 9. The second pass: 640K and NO CARRIER, on tables of their own

`../floppy-flipper/retro/play.html` plays both, with the pictures and the palette
running. Its physics is a play model for trying layouts
(`retro/play/engine.js`), with Event Horizon's gravity, bounce and flippers
but not its integer code: it proves a layout, not the 8088.

### 9.1 What Event Horizon was missing

The owner asked what fun pinball idea it lacks. Measured before guessing: its
own model and scripted player, 42 minutes of play.

- **66% of play is stretches of more than 1.5 s in which the ball touches
  nothing but plain wall**, and 58% is stretches of more than 3 s between
  flipper touches. A shot goes up, and the player watches it come back. Three
  of its flippers are in the lowest 240 lines of 600.

So the first thing it lacks is **something to do while the ball is up the
table**. The rest of the list, with what these two take:

| missing from Event Horizon | 640K | NO CARRIER |
|---|---|---|
| **a flipper on every screen** | top, middle, bottom | city, town, bedroom |
| **something to break through**, and room behind it | the memory chips | |
| **a ball that hits a ball** | the processor's captive ball | |
| **a table that changes shape** as you play | the cards | Mom's door, the cat |
| **choosing where the ball goes** while it is carried | the bus | the dial |
| **a target that moves** | the bug | the `@` |
| a push you can feel but not see | the fan's wind | |
| falling through a field of things | | the town's roofs |
| losing the ball without *losing* the ball | | the line drops |
| a lopsided bottom, not a mirror | an outlane on the left only | on the right only, when the door is open |
| no plunger | any key sends it | the first digit |

Thought of and not used: a magnet the player fires; a cannon that sweeps and
is shot by hand; a gap between flippers that closes; a target that gives way
further the harder it is hit; a loop an upper flipper can repeat for ever.

### 9.2 640K

![640K, second pass: mono, four colours, sixteen, VGA, power-on, Turbo](../floppy-flipper/retro/out/k640b-scenes.png)

**The shape** is a computer with its lid off, square and the whole width of
the table: no arch, no orbits, no ramp, no plunger lane. 600 lines, not the
first pass's 640: the forty were empty floor.

- **The bus** runs along the top. A ball on it rides to and fro until the
  player flips, and drops into the slot it is over. PRESS ANY KEY serves the
  ball: it goes up a trace as a pulse of light and arrives on the bus, so the
  first thing a player does is choose. (It also ends the fault the owner
  found in Event Horizon, a plunge that scores by itself.)
- **Five slots, and each card changes the table.** VIDEO redraws everything
  in more colours. SOUND wakes the speaker lying in the floor, which then
  kicks. DISK opens the drive. TURBO gives you the button. MEMORY is worth
  more a chip. The lit slot counts double. A shot up through a slot goes back
  on the bus, so slot, bus, slot is a loop you can keep going.
- **Memory is a wall to break.** Three rows of eight chips at 16K; with the
  256K on the board they make 640K, which is how the real machine got there.
  Every eight chips fit the lit card, so breaking and building are one job.
  Get the ball through the wall and it rattles about behind it.
- **The processor holds a captive ball.** The harder you hit it the further
  it climbs: NOP, ADD, MUL, JMP, HLT.
- **The fan blows across the capacitors**, and pushes the ball toward the
  slots.
- **The drive loads the ball onto the bus**: the way from the bottom of the
  table to the top.
- **Turbo** is a button: faster and double, until the heat bar fills.
- **The bug** walks about the board.

### 9.3 NO CARRIER

![NO CARRIER, second pass: offline, online, and Mom on the line](../floppy-flipper/retro/out/nocarrierb-scenes.png)

**The shape** is three places, each with a different kind of play.

- **The bedroom is for aiming.** The toy is a **rotary dial** the ball drops
  into and is carried round by, the longer for a higher digit, as they really
  were. Three digits light the modem; after one good call, any digit redials.
- **The line.** The ball is a spark and a pulse of light on the wire while it
  travels, which is cheaper than drawing it.
- **The board is for speed**: a whole small table with a tower to loop, three
  doors, four callers and an `@` that walks the street. Triple score.
- **Mom is the clock.** Being online ties up the phone. Her light fills the
  bedroom floor; when it is full she picks up, the city's flippers go dead and
  the ball falls. It answers "how long may I stay" with something you can see.
- **The town is for falling.** Seen from the side: the ball goes down it roof
  to roof, lighting windows. One flipper on the way has one shot, at the
  telephone exchange, which puts you straight back on.
- **Her door is the outlane.** It is shut until she wakes, and there is no
  other.
- **The cat** gets up when you pet it and sits in the drain.

### 9.4 Measured by script

Scripted play, about three hours of table time each. The script flips when the
ball is over a flipper and knows nothing about shots.

| | Event Horizon | 640K | NO CARRIER |
|---|---|---|---|
| play with nothing touched for over 1.5 s | 66% | 45% | 29% |
| play in waits of over 3 s for a flipper | 58% | 48% | 28% |
| a ball lasts, median | 71 s (the plan, 8.1) | 62 s | 103 s |
| stuck, escaped | none | none | one ball, on the cat |

Event Horizon's column is its own model and player; the other two are the play
model's. Large against small is a fair reading; the exact percent is not.
Whether any of it is *fun* is the owner's to say, by playing it.

**Not yet good enough, by the script's account:** 640K's lower middle, round
the bug, is still the quietest place on it; the two outer city doors are hit
about once every two minutes each; and the full 256 colours take the script
several games to reach, which may be too far for the best thing on the table.

What the pictures use: 160 of the 160 moving colours each, 40 (640K) and 42
(NO CARRIER) colour writes a 35 Hz frame on average, and plates of 38,525 and
49,022 bytes packed. The game's own state drives 98 of 640K's and 72 of NO
CARRIER's: chips, cards, the bug, birds, windows and Mom's light are all
palette, and nothing is drawn for them.

### 9.5 What these two ask of the engine now

Section 7 still stands, less a second playfield for 640K and a tall table for
it. New:

| ask | for | the hard part |
|---|---|---|
| a ball **carried** along a line, let go by a key | the bus | little: a held ball already exists, this one moves |
| a ball that becomes a **palette pulse** | launch, load, the phone line | none: a spark of a few pixels and a run of colours, cheaper than a ball |
| a **captive ball** | 640K | a second ball that only moves up and down a line. It is drawn, so it costs a ball's box while it moves |
| 24 walls that go away one at a time | the chips | the drop targets' patches, three times as many |
| a **moving target** | the bug, the `@` | the moon already is one; these are palette poses, so no pixels |
| wind | the fan | the gravity well's force, in a box |
| flippers the rules can switch off | Mom | one test |
| 4 flippers on 640K, 5 on NO CARRIER, never more than 2 in view | both | three today |
| 700 lines | NO CARRIER | 119 lines of video memory left for sprites; still the tightest item |

### 9.6 If the owner likes how they play

Fix what play finds, then move a layout into the reference model
(`../sim`), prove its shots there, and paint it once more against that.
