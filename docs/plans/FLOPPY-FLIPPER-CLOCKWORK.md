# The clockwork table - four designs to choose from (first pass)

**Status: blue sky, for argument.** The owner asked for a first design pass on
the clockwork table that is not held to the engine as it stands, at the
quality of Event Horizon and 640K, with a lot of palette animation and a lot
of moving clockwork, and free to leave the plan's pitch (*Mainspring*,
[FLOPPY-FLIPPER-PLAN.md](FLOPPY-FLIPPER-PLAN.md) section 16.2). Nothing here
is decided, no position has been played, and no engine work has started.
Where a design needs something the engine does not have, section 7 says so.

Each design has a computed picture of the whole table, made under the VGA's
real rules (256 colours: 64 for the art, 160 for everything that moves), with
its palette animation running.

| | in one line | what is new about it |
|---|---|---|
| **ANTICLOCKWISE** | the loft behind a great station clock, where you can make time run backwards | a lost ball is not lost while there is spring left: the whole table, ball and all, runs in reverse |
| **COMPLICATIONS** | a gold pocket watch, open, big enough to play in | the watch's hands are the flippers, on one pivot in the middle of a round table |
| **MINERVA** | a clockwork owl is the table, and she is looking at your ball | the table has a face: her eyes tell you what to shoot, until dusk, when she hunts |
| **OPUS 8088** | a music box whose barrel you pin by playing | every shot is a note that comes round again; each game leaves a tune of its own |

## 1. What they were held to

- **Not the shapes we have.** Event Horizon is an arch, two orbits, a ramp
  and a hole in the middle. 640K is a square case with a bus, slots, a wall
  to break and a captive ball. NO CARRIER is three storeys and a dial. None
  of those parts is used again here, and neither is a word spelled on drop
  targets or a row of upgrades to buy.
- **Moving clockwork that is really moving.** Gears mesh, at the right speeds
  and the right way round. An escapement ticks and recoils. A balance swings.
- **Something to do while the ball is up the table**, which is what the second
  retro pass measured Event Horizon to be short of: every design has a
  flipper, or something else the player works, in its upper half.
- **One idea each that only a clock would give you.** Time running back;
  hands; a creature that is wound up; a tune on a barrel.

## 2. The trick underneath: a palette compiler

Event Horizon and 640K number their moving pixels by hand: this one is phase
3 of the swirl. That suits a swirl or a chase. It does not suit a train of
spoked wheels, a hairspring breathing, or an owl's eye.

`floppy-flipper/clockwork/clockkit.py` turns it round. A moving thing is
**drawn**, properly, once a frame, with its bevels and highlights. Every pixel
then has a history: its colour in frame 0, 1, 2 and on. Pixels with the same
history can share one palette entry, so the compiler finds the n histories
that fit the picture best and numbers the pixels by them. The game plays it by
writing n colours a frame and never redraws a pixel, exactly as now.

What it gave in its first hour: a train of four meshing wheels with six arms
each in 44 colours, an escape wheel that ticks and recoils in 20, a balance
wheel with its hairspring in 24. It works for anything that can be drawn as
frames, so it is not only for this table.

Three things a clock gets almost free from it:

1. **Every wheel in a train shares one set of colours**, however many wheels
   there are, because meshing teeth all pass at the same rate.
2. **Backwards costs nothing.** A run played from its last frame to its first
   is the same data. ANTICLOCKWISE is built on that.
3. **A tick looks like a tick.** A run's frames need not be evenly spaced:
   still, still, still, one tooth, a hair too far, and back.

## 3. ANTICLOCKWISE

*Seen from behind, every clock runs the wrong way.*

**The idea.** You are inside the tower of a great railway station, in the loft
behind the clock. The dial is a wall of frosted glass with the city and the
sky behind it, its numerals back to front, its hands two dark shapes crossing
the light. Around it is the movement: iron, brass, bells, a pendulum as long
as you are tall. The last train goes at midnight. You will need more time than
there is.

**The hook: turn back.** Shots wind the mainspring, and the spring holds
**seconds**. Press both flippers together, or do nothing for a moment after a
drain, and time runs backwards for as many seconds as you have wound. The ball
retraces its own path, up out of the drain, off the flipper, back through the
shot. Every wheel on the table turns the other way, the pendulum swings back,
the sun goes back across the glass, the music plays its bar in reverse. Then
the spring is empty, time goes on, and the ball is yours again, where it was.

- **What you did stays done.** Lamps you lit stay lit. So turning back after a
  good shot and making it *again* scores **TWICE**. Spend the spring to save a
  ball, or spend it to be greedy: that is the whole game in one button.
- **The echo.** When time goes on, what you undid still happened. A pale copy
  of your ball plays out the path you left. Whatever it touches scores a
  little; meet it with your own ball and it is a **PARADOX**.
- **A drain is a question.** The last thing before a ball is lost is the
  display asking TURN BACK? with the seconds you hold.

**The layout** (640 lines).

| y | zone | what is there |
|---|---|---|
| 0-125 | the belfry | a steep gable, higher on the right, open to the sky. Three bells, each a real note: great (196, 74) radius 24, middle (128, 100) 15, small (252, 104) 13. Louvres, oak beams, a hammer on its linkage |
| 128-190 | the board | display 1 at (48, 134): the station's departures board. To its right, the drive up to the hammer: a bevel gear on a tall shaft at about (240, 158) |
| 200-396 | **the dial** | centre (172, 298), radius 112: frosted glass, floor to roll on, the city behind it and the hands crossing. Twelve numerals, mirrored, round its rim: rolling over one strikes it |
| 392-420 | the gantry | a flipper on the **left** at (24, 398) to (62, 416): it shoots across the dial |
| 420-520 | **the movement** | the great wheel, centre (52, 470), radius 59, half in the wall: **it is the lift**. A ball that lands in a pocket at its foot is carried up its side to the gantry flipper. Then a train across the table to the escape wheel at about (246, 446). The **pendulum** hangs from (190, 404), its bob passing (190, 506) and 45 either way: it is solid, and it is in your way for half of every second |
| 524-572 | the lamp desk | display 2 at (96, 524) |
| 500-640 | the flippers | pivots (110, 592) and (210, 592), tips (147, 610) and (173, 610). One slingshot, on the right. An outlane on the left only |
| 90-620, right | the hoist | x 290 to 312: a chain that never stops. It takes the served ball up to the belfry, and its counterweight comes down as it goes: the weight's height is how much spring you hold |

**The rules.**

- **The clock is the game.** It starts at six. Each hour is a small job
  (strike the lit numeral, ring the bells in order, catch the lift three
  times), and finishing it strikes the hour: the bells ring it, the light on
  the glass changes, dawn to noon to dusk to midnight.
- **Winding:** the lift is worth 3 seconds, a bell 1, a numeral 1. The spring
  holds 12.
- **Modes** are kinds of time: *Rush Hour* (everything ticks twice as fast),
  *Stopped* (the pendulum and wheels freeze, and the lanes they blocked stand
  open), *Daylight Saving* (an hour is taken from you; win it back),
  *Yesterday* (the table plays in reverse colours and every shot is one you
  made last ball).
- **The final mode, midnight:** twelve strokes, twelve shots, and the spring
  is refilled at every one. Miss, and turn back.

**What moves.** The whole train; the escape wheel and its anchor; the
pendulum; the hoist's chain; the bells; the hands; clouds, trains and lit
windows behind the glass; dust in the shaft of light; the departures board.

**The look.** Oak, iron and old brass in front; the sky through frosted glass
behind. It is the table with weather. States: *dawn, noon, dusk, midnight,
turning back.*

## 4. COMPLICATIONS

*In a watch, everything beyond the time is called a complication.*

**The idea.** A gold pocket watch lies open on blue velvet, its two halves
hinged one above the other: the dial over the movement. It is the size of a
table, because it is one. The table is a figure of eight.

**The hook: the hands are the flippers.** In the middle of a round white dial
is one arbor, and on it are both hands, blued steel: the hour hand, short and
strong, on the left button; the minute hand, long and quick, on the right.
There is no bottom to a circle. The ball rolls round the rim, the hands sweep
it back up, and every numeral is something to hit. Miss them all and it drops
through the gate at VI, down the neck and into the works, where ordinary
flippers try to send it back up. So a drain has a second chance built into the
shape of the table.

**The second hook: gravity turns.** A tourbillon is a cage that turns a
watch's escapement over, once a minute, so that gravity pulls it every way in
turn. Start that mode and it is *gravity* that goes round, on a round table,
with a ball in it. Down is where the seconds hand points.

**The layout** (600 lines).

| y | zone | what is there |
|---|---|---|
| 0-30 | the crown | the bow and the winding crown at the top. It is the plunger: each press winds it a click, and it lets the ball in at XII |
| 32-272 | **the dial** | centre (160, 152), radius 140 inside a gold bezel of 12. White enamel, black numerals, gold minute track. Display 1 at (96, 70) is the date window. The hands' arbor is the centre: hour hand 74 long, minute hand 92, resting at eight o'clock and four, swinging up to ten and two. Three sunk dials below them: the moon (92, 200) radius 24, running seconds (228, 200) radius 24, and between them an open heart (160, 212) radius 26, where you see the escapement beat |
| 260-326 | the neck | the hinge, and the gate at VI. x 124 to 196: the one way down and the one way up |
| 323-569 | **the movement** | centre (160, 446), radius 148. The mainplate, dressed all over in small polished circles; the barrel (76, 404) radius 42; the balance (236, 396) radius 34 under its engraved cock; the train between them, under bridges with Geneva stripes, blued screws, rubies. The bridges are the walls. Display 2 at (96, 462), let into the plate |
| 500-600 | the flippers | pivots (110, 540) and (210, 540), tips (147, 558) and (173, 558), as steel levers. The case's edge brings the ball to them |

Outside the case, the four corners: velvet, and a watchmaker's things lying on
it, flat: a loupe, tweezers, a screwdriver, a dish of screws.

**The rules.**

- **Tell the time.** The table asks for one: "HALF PAST TEN". Strike the
  numeral with the ball. Twelve hours struck closes the lid on the set and
  raises everything.
- **Complications** are the modes, each let in from the movement by a shot to
  the barrel. *Moon Phase*: the moon grows with each orbit of the rim; full,
  it pays. *Chronograph*: a stopwatch; the same shot twice, and you are paid
  for how close the two times are. *Repeater*: the watch **chimes a time in
  the dark** and you hit the numerals it told you. *Perpetual Calendar*: 28,
  30 or 31 shots, and once in four, a 29th. *Tourbillon*: above.
- **Wound or not.** Everything runs off the barrel. Leave it and the balance
  slows, the seconds hand limps, and scoring falls with them; the crown and
  the barrel shot wind it. You can see the state of your score across the
  room by how the balance swings.
- **The final mode, Grande Sonnerie:** every complication at once, the dial
  dark and the hands glowing.

**What moves.** The balance and hairspring; the escapement in the open heart;
the train under the bridges; the barrel's ratchet; the seconds hand, in fifths
of a second; the moon across its window; light sliding round the gold.

**The look.** The only *light* table: white enamel, gold, blue steel, rubies.
States: *day, lume* (lights out: numerals and hands glow green), *run down,
chiming.*

## 5. MINERVA

*The owl of Minerva flies only at dusk.*

**The idea.** On a watchmaker's bench at night sits an owl made of brass and
copper, as tall as the table. She **is** the table. Two great eyes at the top,
wings down either side, a caged heart that is a mainspring, talons that are
your flippers. She is asleep. Wake her.

**The hook: the table has a face, and it watches you.** Her eyes follow the
ball, everywhere, all the time. They blink. They narrow. When she wants
something she looks at *it* instead, and then at you: no arrow on this table
says what to shoot, she does. And her mood is the state of the game, read off
two eyes at a glance.

**The second hook: dusk.** Once she is fully awake the light goes, and the
game turns over: now she is hunting, and the ball is the mouse. Her gaze is a
beam that sweeps the floor. Shots made in the dark behind it score five times.
Be caught in it for a moment and the talons close.

**The layout** (600 lines).

| y | zone | what is there |
|---|---|---|
| 0-160 | **the head** | ear tufts in the top corners; two eyes, centres (98, 88) and (222, 88), domes of radius 40 in feathered copper discs of 50. They are solid: a lane 24 wide runs **round each eye**, so the two loops make a figure of eight over the beak at (160, 126). The beak opens: it is where the ball is served from, and a lock when she is hungry |
| 150-168 | the neck | the head narrows to x 64 to 256 |
| 168-216 | the breastplate | display 1 at (96, 168) |
| 180-440 | **the wings** | left folded: seven brass feathers, each a hinged target, down to (46, 430). Right half raised, with **a lane behind it** (x 282 to 306) climbing to the head. At each shoulder the wheel that works the wing, (50, 214) and (270, 214), radius 34 |
| 240-340 | **the heart** | a round cage at (160, 292), radius 50: bars, and behind them the mainspring, coiling and beating. Its door faces down |
| 344-420 | the gizzard | a train of small wheels that turn only when she is fed; a flipper in the elbow of the left wing, (48, 352) to (86, 370) |
| 424-472 | the belly | display 2 at (96, 424) |
| 480-600 | the talons | pivots (108, 532) and (212, 532), tips (146, 552) and (174, 552): claws. Two feathered thighs for slingshots. The perch, with her winding key through it, is the apron |

**The rules.**

- **Wind her:** eight turns of the key. Each part you wind starts to move: an
  eye, a wing, the heart. Asleep, awake, curious, cross.
- **Feed her.** She swallows balls (three locks, in the gizzard, where you see
  the wheels grind) and gives them back one at a time.
- **Riddles.** She is Minerva's, so she asks: the display gives a clue, and the
  answer is a shot. Get it wrong and she looks at you like that.
- **Ruffle a wing** (all seven feathers) and it lifts: the wall on that side
  moves out, and the table is wider until it folds.
- **Dusk**, above; and the final mode, **she flies**: both wings go out, the
  bench falls away below the table, and the floor is a moonlit town going by.

**What moves.** The eyes; feathers rippling down each wing; the heart's
spring; shoulder wheels, turning as the wings do; the gizzard; the key; moonlight.

**The look.** Copper, brass and verdigris on a dark bench, two amber lamps for
eyes. States: *asleep, awake, dusk, flight.*

## 6. OPUS 8088

*Play it, and it plays.*

**The idea.** An old music box, the grand kind: rosewood and mother of pearl,
red velvet, a brass barrel as wide as the table turning against a steel comb.
A swan goes round on a mirror under the lid. The barrel is blank.

**The hook: you are pinning the barrel.** The barrel is twelve notes across,
and it never stops. Hit something and you set a **pin**, on the note you hit
and at the moment you hit it; and when the barrel comes round again the comb
plucks it. A ball that lives a minute leaves a tune. The notes are chosen so
that nothing you can do sounds wrong, and **at the end the box plays you the
piece your game wrote**.

**The barrel is also a floor.** It is most of a screen of playfield and it is
*moving*: it draws a ball that rolls onto it down toward the comb, and only a
good hard shot crosses it going up.

**The layout** (600 lines).

| y | zone | what is there |
|---|---|---|
| 0-150 | under the lid | upper left, **the mirror**: a turntable, centre (96, 88), radius 60, with the swan on it; it throws the ball off sideways. Upper right, display 1 at (176, 36), the tune sheet, a painted card; under it six bells in a row, struck by **enamelled bees**, at y 120 from x 184 to 296 |
| 150-226 | the sound board | a fretwork rose in the wood; a flipper on the left, (36, 196) to (74, 214), that plays up to the mirror and the bells |
| 232-336 | **the barrel** | x 20 to 300, its axis at y 284. Twelve columns; eight rows in sight |
| 338-378 | **the comb** | twelve steel teeth, long for low notes to short for high, tips up against the barrel. Each lights as it is plucked. They are the targets, from below |
| 384-446 | the bedplate | left, the spring barrel (58, 416) radius 38 with its ratchet and click; right, the **governor**, a little fan on a worm that whirls, (262, 414) |
| 452-500 | the label | display 2 at (96, 452) |
| 470-600 | the flippers | pivots (110, 548) and (210, 548), tips (147, 566) and (173, 566). Velvet, and a tasselled key |

**The rules.**

- **Tempo is the multiplier, and the spring is the clock.** Fresh wound, the
  box plays fast and pays double. As the spring runs down the tune slows,
  **and so does the table**, until it stops in the middle of a note. Wind it
  from the ratchet. The governor sets the pace: hit the fan and it races.
- **The missing notes.** The box half remembers some tunes. It plays one with
  holes in it, and the holes are the lit teeth.
- **Voices:** bells, bees, the bird whistle and the drum come in one at a time
  as you complete chords (three pins in a row across).
- **Airs** are the modes, one a barrel change: *Waltz* (every third beat
  scores), *Round* (your last bar comes back as a canon; hit with it),
  *Lullaby* (slower and slower; keep it awake), *Mechanical Bird*.
- **The final mode, Encore:** the box plays everything you wrote, once, and
  every pin that is plucked pays.

**What moves.** The barrel and your pins; comb teeth springing; the swan and
its reflection; bees nodding at the bells; the governor's fan; spring barrel
and gears; the pearl, whose colours slide as if you were moving your head.

**The look.** Crimson, rosewood, gold and pearl. States: *playing, wound,
running down, lullaby.*

## 7. What they would ask of the engine

Not a plan: a list for the owner and the engine track to argue with. Costs are
arithmetic from the plan's measured 114 clocks a colour, not measurements.

| ask | wanted by | rough cost, and the hard part |
|---|---|---|
| **run programs**: a run plays any list of colour frames, at uneven times | all four | the retro designs asked for it too. The same writes as now; the frames are data in the table file, 3 bytes a colour a frame |
| a run played **backwards**, or at a new rate, by a rule | ANTICLOCKWISE; OPUS 8088 and COMPLICATIONS for running down | one step's sign, one divider |
| a **path recorder**: the ball's place, frame by frame, in a ring | ANTICLOCKWISE | 5 bytes a frame: 12 s at 35 a second is 2.1KB. Playing it back is a carried ball, which the engine has. The hard parts are the flippers and gates on the way (cosmetic: nothing collides in reverse) and never letting it end inside something solid |
| a second ball that is only drawn (the echo) | ANTICLOCKWISE | a ball's box a frame, which the plan measured as dear. Fallback: a palette spark at each thing it touches, and no ball |
| a **solid that swings** (the pendulum) | ANTICLOCKWISE | the plan's must-draw blocker. On VGA the picture is palette and only the collision moves |
| flippers on a shared pivot, 74 and 92 long | COMPLICATIONS | longer sprites than today's 41: about twice the pixels, never with the lower pair in view |
| gravity with a direction | COMPLICATIONS | the well's force without a centre: two numbers a step |
| pose sets picked by a rule (the eyes) | MINERVA | a run whose frame is a game variable |
| a wall that moves out | MINERVA | drop-target patches, larger |
| a moving floor | OPUS 8088 | a force in a box, which 640K's fan already is |
| a **sequencer the rules write to** | OPUS 8088 | a bar of 16 rows by 12 notes is 24 bytes; the player already steps rows |

On CGA and Hercules a compiled run is not available, and each design needs
some hero parts drawn as poses; section 8 rates them.

## 8. Side by side

| | ANTICLOCKWISE | COMPLICATIONS | MINERVA | OPUS 8088 |
|---|---|---|---|---|
| says "clockwork" at a glance | strong | strongest | strong, as a creature | strong, as a music box |
| new idea in the *play* | time runs back; a drain is a choice | flippers on one pivot; gravity turns | the table tells you with its eyes, then hunts | you write the tune; the floor moves |
| new idea on the *screen* | the light of a whole day behind glass, and everything in reverse | a light table; it glows when the lights go | a face | your shots are the picture |
| shape | a tall tower, lopsided | a figure of eight | an owl: two loops at the top, wings for walls | a wide roller across the middle |
| in the upper half, the player works | the gantry flipper, and time | both hands | the elbow flipper | the left flipper, and the barrel's notes |
| engine work asked for | the path recorder and a swinging solid | long flippers, gravity with a direction | pose sets; moving walls last | a sequencer the rules write to |
| CGA and Hercules | good: silhouettes against a lit dial; the reverse is not a palette trick and works on every card | good: black on white is what they do best. The gears stand still but for two or three | middling: the eyes are drawn poses, the beam is lost | good: pins are small squares to draw, a row a step; the pearl is lost |

**The recommendation is ANTICLOCKWISE**, with COMPLICATIONS a close second.
Turning back time changes how every ball is played, not only one mode: each
drain is a decision, and there is always a reason to spend the spring when you
are not in trouble. It asks the engine for a short recording and a swinging
solid, and works on every card because it is not a palette trick. It is also
the best picture of the four. COMPLICATIONS is the most clockwork, and its
boldest part can move: ANTICLOCKWISE's dial already has hands, and they could
be its flippers. MINERVA has the most character. OPUS 8088 is the riskiest and
the most original: whether the tune a real ball writes is worth hearing is a
question a small test settles before anything is built.

## 9. Thought of, and left

- **The great clock itself** (the plan's *Mainspring*): everything it had is in
  ANTICLOCKWISE and COMPLICATIONS, with a reason to be there.
- **A cuckoo clock**: carved wood, pine-cone weights that sink as a timer, a
  bird that steals the ball, and an hour when every door opens at once. The
  most charming of the ones left out, and the first to come back to. It lost
  its place because it is mostly wood and very little gear.
- **A safe with a time lock**: rings with a gap in each, turning, and a ball
  that must get through all of them. A good toy for some other table.
- **The Antikythera mechanism**: green bronze off a wreck. The best look of
  the ones left out, but its subject is the sky, which is Event Horizon's.
- **A wind-up dragon, a tin-toy factory, a clockwork bomb**: each is a skin
  over something the four already do.

## 10. What painting them changed

The pictures are `floppy-flipper/clockwork/out/`; `viewer.html` beside them
plays all four, with each table's idea to try: turn back time, work the hands,
be watched, pin the barrel and hear it. The ball in it follows a drawn path.
**No layout has been played and no shot has been proved.**

![ANTICLOCKWISE: dusk, dawn, noon, midnight, turning back](floppy-flipper/clockwork/out/anticlockwise-scenes.png)
![COMPLICATIONS: day, lume, run down, chiming](floppy-flipper/clockwork/out/complications-scenes.png)
![MINERVA: awake, asleep, dusk, flight](floppy-flipper/clockwork/out/minerva-scenes.png)
![OPUS 8088: playing, wound, running down, lullaby](floppy-flipper/clockwork/out/opus-scenes.png)

- **The lower tables were redone.** The first drafts of MINERVA and OPUS 8088
  ended in mirrored slingshots and lanes, which is Event Horizon's lower table.
  OPUS has bellows on the left and one long rail on the right; MINERVA a wing
  that runs down to one talon, and a nest of brass eggs by the other.
- **COMPLICATIONS:** display 1 is 16 lines lower, so XI and I clear it; the
  balance is radius 28, not 34, because the ball needed a lane round it; a
  jewelled bumper and three push-pieces on the barrel were added.
- **ANTICLOCKWISE:** the great wheel is radius 52, not 59, so that a ball in a
  pocket clears the wall. The minute hand has only the last minutes before the
  hour: a full turn at that size would take about 180 colours.
- **MINERVA:** the right wing is shorter, so that the left talon can reach the
  lane behind it.
- **OPUS 8088:** the comb is narrower, leaving a lane past each end; the swan
  drifts and her stage turns round her, where a whole orbit was thought too
  much for 15 colours.

<!-- mktable -->
| | ANTICLOCKWISE | COMPLICATIONS | MINERVA | OPUS 8088 |
|---|---|---|---|---|
| moving colours, of 160 | 160 | 160 | 160 | 160 |
| separate animations | 17 | 19 | 12 | 9 |
| share of the table's pixels that belong to one | 17% | 17% | 30% | 17% |
| colour writes per 35 Hz frame, on average (about 98 fit) | 40 | 45 | 28 | 45 |
| the plate, zlib level 9 (Event Horizon's is 44,392) | 53,343 | 55,518 | 76,450 | 56,204 |
| animation data in memory: at rest, and with every state and event | 8.2KB, 51KB | 9.7KB, 46KB | 5.7KB, 29KB | 14.0KB, 79KB |
<!-- /mktable -->

Averages, by the scripts that painted them: no frame's worst case has been
scheduled, and nothing here has run on the engine or in an emulator.

### 10.1 What the compiler taught

For whoever takes `clockkit.py` further (each is worked round in one painter's
file and not yet in the kit):

- A moving part's edge ghosts if its colours are the AVERAGE of the histories
  they stand for. Taking a real pixel's history for each instead (k-medoids)
  is crisp.
- Wheels of different sizes share arms exactly if every arm takes the same
  share of its spacing: 16 colours, any number of wheels.
- For a thing that is there or not, like a pupil, group pixels by WHICH poses
  they are dark in, not by how alike their colours are.
- An area of still art can be given a run of its own colours, pixel for pixel.
  It is invisible until the run moves, and then light crosses the art with
  its texture kept. MINERVA's beam and wing ripple are this.
- The nearest-colour rule lets one material borrow another's colours, which
  shows only when a scene changes the light. Say which ramps an area may use.
