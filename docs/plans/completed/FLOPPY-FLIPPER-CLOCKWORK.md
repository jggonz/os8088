# The clockwork table - four designs to choose from (first pass)

**Status: done (2026-12-24). ESCAPEMENT (sections 11 to 16) is the game's third table:
[FLIPPER-SPEC](../../FLIPPER-SPEC.md) 110 to 116, its design
`docs/plans/floppy-flipper/esc/DESIGN.md`, its rules as they are now `esc/MODEL.md` and
`esc/ROUND7.md` beside it.** All that section 11.4 asks of the engine was built: the split palette
(111), the rail, the points, the wheels, the pendulum, time turned back (113). ANTICLOCKWISE,
COMPLICATIONS, MINERVA, OPUS 8088 and OVERWOUND were not chosen; their pictures and layouts are in
`docs/plans/floppy-flipper/clockwork/`. What follows is how it was argued.

**The owner's answer to this first pass (2026-12-23):** the owl "looks very
good - but there is an issue in that it looks good as a whole table, and we
only see small parts of it at once." So: another round that combines ideas, in
a mad clockwork scientist's tower. Section 11 is that round, two playable
tables. **The owner chose ESCAPEMENT** (section 12). OVERWOUND, MINERVA and
ANTICLOCKWISE are kept in reserve.

**As it was written: blue sky, for argument.** The owner asked for a first design pass on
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

`../floppy-flipper/clockwork/clockkit.py` turns it round. A moving thing is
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

The pictures are `../floppy-flipper/clockwork/out/`; `viewer.html` beside them
plays all four, with each table's idea to try: turn back time, work the hands,
be watched, pin the barrel and hear it. The ball in it follows a drawn path.
**No layout has been played and no shot has been proved.**

![ANTICLOCKWISE: dusk, dawn, noon, midnight, turning back](../floppy-flipper/clockwork/out/anticlockwise-scenes.png)
![COMPLICATIONS: day, lume, run down, chiming](../floppy-flipper/clockwork/out/complications-scenes.png)
![MINERVA: awake, asleep, dusk, flight](../floppy-flipper/clockwork/out/minerva-scenes.png)
![OPUS 8088: playing, wound, running down, lullaby](../floppy-flipper/clockwork/out/opus-scenes.png)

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

## 11. The second pass: the tower, two playable tables

What the owner asked for, and where it went:

| asked for | what it became |
|---|---|
| a mad clockwork scientist's tower, "the focus is on the clockwork, not the mad" | both tables: 640 lines from the clock's roof to the gear floor, everything driven off the same shafts |
| the lower background "completely filled with dozens or hundreds of small gears", dim, to roll on | a floor of over a hundred meshing wheels, three deep, all turning, in 44 moving colours |
| a small owl to one side, looking at one of three things to shoot; her claw a side flipper | her **three wishes**: the clock, the music box, and the rail. Up, across, down: easy to tell apart. Three granted brings out the cuckoo |
| a tilted, smaller music box that grabs you and plays one of a few songs; that is the table's music | its lid and drawer take the ball, the flippers choose the song, and the song is the mode for 30 seconds |
| a smaller clock with the city view, at the top, run by gears | on ESCAPEMENT the ball goes round it; on OVERWOUND it is glass in the floor |
| split the palette so that the gear floor and the clock are never in view together | done: 64 entries belong to the clock above line 200 and to the gears below line 424. A table has 224 moving colours, not 160, and 80 for its art |
| a cuckoo from one side | comes out when three wishes are granted. Hit it before it goes in and you keep a **turn back** |
| a railing with switchable paths and a switchable dropout | the rail, below |

Added: **time turning back**, carried over from ANTICLOCKWISE as something you
earn and hold (up to three): a drain is undone, the ball and every wheel
running in reverse. Solid **wheels that turn** and drag the ball round with
them, in place of slingshots. And one large idea each.

### 11.1 ESCAPEMENT

*Your flippers work the points.*

- **The rail** starts at a ramp in the middle of the table and divides over the
  music box. **Each flip throws the points**, left flipper to the left, right
  to the right, so the shot is not over when the ball leaves the flipper: you
  choose the way while it climbs. Left goes over the music box, where a
  trapdoor opens when the owl wants a song, and home to the left flipper.
  Right climbs right round the clock, or falls through its own trapdoor to
  the owl's claw on every other trip.
- **The pendulum** hangs under the clock and guards it. Past the bob is the
  strike: each one is an hour, and an hour is worth its number.
- The clock is solid, and there is a lane right round it. Three bell cups
  under the cuckoo's house. A long alley behind the music box with a spinner.
- **Bottom:** one outlane, on the left; a long slope on the right; two small
  wheels that fling.

### 11.2 OVERWOUND

*Wind it too far.*

- **The mill.** Two great wheels in the middle turn against each other, inward
  and up. A ball between them is thrown up the tower, and one that falls back
  into them is thrown again. **How hard depends on how far you have wound
  it**: keys, the spinner and every throw add a turn. A weak throw reaches the
  owl, a good one the rail, a full one the clock.
- **At twelve turns it is overwound:** for 20 seconds everything runs at double
  speed and a pawl stands up between the flippers. Then the spring runs down
  to nothing.
- **The rail runs down**, not up. A throw that reaches the catch at the top of
  the shaft rides it down one side of the tower or the other, as the points
  are set: left to a trapdoor over the owl's claw, right to one over the music
  box, and home.
- **The clock is glass in the floor**, top left, and each numeral the ball
  crosses lights. Three wheels under the roof throw the ball about beside it.
- **Bottom:** one outlane, on the right; two small wheels; the slope on the left.

### 11.3 Measured by script

Scripted play in the float model (`tower/tengine.js`: the retro play model with
rails, a pendulum, turning walls and time reversal added). The script flips
when the ball is over a flipper and aims at nothing.

| | Event Horizon | ESCAPEMENT | OVERWOUND |
|---|---|---|---|
| play with nothing touched for over 1.5 s | 66% | 34% | 24% |
| play in waits of over 3 s for a flipper | 58% | 32% | 27% |
| a ball lasts, median | 71 s | 40 s | 38 s |
| the music box takes the ball | | once a minute | 1.1 a minute |
| rides on the rail | | 1.5 a minute | 2.5 a minute |
| stuck, escaped | none | none | none |

Event Horizon's column is its own model and player (the retro table's section
9.4); large against small is a fair reading and the exact percent is not. Two
to three hours of table time each, with a ball save for the first ten seconds.
`tower/taim.js` sweeps each
flipper through its roll and counts the first thing hit: the left flipper finds
ESCAPEMENT's rail over 13% of its range, and either finds OVERWOUND's mill
over 5%, which is narrow and the first thing to widen if it plays hard. ESCAPEMENT's
rail is ridden all the way round the clock only once in five minutes by the
script, and its second trapdoor hardly ever opens under a ball.

It proves the layout holds together, not that it is fun, and not the 8088.

### 11.4 What it asks of the engine

| ask | the hard part |
|---|---|
| **the split palette**: entries 192 to 255 and art 48 to 63 rewritten as the camera crosses lines 200 to 224 | up to 80 writes, about 9.1k clocks, inside the one or two frames the crossing takes. A flick faster than 24 lines a frame has to write them all before the page is shown. The part of the table that is not in view needs no writes at all, which gives back more than it costs |
| the rail: a ball with one number for a place, a slope a segment, points and traps | the engine's ramp is a level of the same physics; this is less work a step, not more |
| points thrown by the flipper keys, trapdoors opened by rules | a pose pair each, from the rules |
| a round wall with a surface speed | one term in a bounce |
| the pendulum | as section 7: the picture is palette, only the collision moves |
| turning back | as section 7: a ring of ball places |
| one music-box song at a time, chosen by the player | the sequencer has song change on a bar; a new instrument |

### 11.5 The pictures, and what painting them settled

`../floppy-flipper/clockwork/tower/tower.html` plays both: keys, touch, the songs,
the split palette following the camera. Judged this time **by the screen**: six
320 x 200 views of each, side by side, are what was looked at after every pass.

![ESCAPEMENT, view by view](../floppy-flipper/clockwork/tower/out/escapement-views.png)
![OVERWOUND, view by view](../floppy-flipper/clockwork/tower/out/overwound-views.png)

| | ESCAPEMENT | OVERWOUND |
|---|---|---|
| moving colours: common, top, low | 96, 62, 64 | 96, 64, 64 |
| wheels in the gear floor | 236 | over 200 |
| colour writes per 35 Hz frame, on average, camera at the top and at the foot (about 98 fit) | 24, 36 | 27, 34 |
| the plate, zlib level 9 (Event Horizon's is 44,392) | about 74KB | about 78KB |

- **The split hides itself.** In both, the machinery's iron floor ends in a
  broken edge between lines 404 and 444 with the gears going on below it, so
  the lines where one set of colours stops are a thing in the picture.
- **The owl wants room.** OVERWOUND's first niche gave her 36 pixels; she needs
  about 60, and to lean over her own wall: a ball on the floor passes under
  the edge of her, as it does under the rail.
- **A plate this busy packs badly.** Both are about 1.7 times Event Horizon's.
  On a 360KB disk a table is its own disk or close to it, and that has to be
  settled before one of these is chosen. The gear floor is most of it, and a
  floor of repeated tiles would be far smaller.
- **On CGA and Hercules** the gear floor is a still picture with a few turning
  poses. The rail, points, traps, owl's looks and mill are all small poses.

### 11.6 In reserve

MINERVA whole (section 5) and ANTICLOCKWISE (section 3), as they are, if
neither tower works out. Both suffer the fault that started this round to some
degree: MINERVA's head fills one screen and is not seen from the others.

## 12. ESCAPEMENT, chosen

**The owner (2026-12-23): "I think escapement; lets work on that. The owl's
flipper needs to have something to do, things for it to hit/interact with -
and the left side drop might be a bit big."**

Both were true and both could be measured (`tower/tfan.js`):

| | as first painted | now |
|---|---|---|
| lost balls that went down the left drop | 322 of 327 | 96 of 102, but a third as many balls are lost |
| a ball lasts, median, by the script | 40 s | 81 s |
| what the claw's flips reach first: clock, pendulum | 21%, 14% | 15%, 7% |
| ... something made for her | the music box, 4% | mice 15%, the siding 11%, the music box 3% |

The script never misses with its lower flippers, so the drop between them,
which is where a person will lose most, hardly shows in it.

**Why she had nothing to do:** the ramp's side stood in the way of every flat
shot, and the only things in her line were the clock and its pendulum. The
owl and her claw are 22 lines higher, the claw hangs steeper, and the ramp is
shorter, so she now has a fan of shots with a different moment for each.
From steep to flat:

1. **the strike**, past the pendulum;
2. **the mice.** She is an owl, so she hunts. Three clockwork mice peek out of
   a skirting board across from her. Catch all three and a **latch shuts the
   left drop** for 30 seconds. They are back after 12;
3. **the siding**, a second way onto the rail that faces her claw. With the
   points thrown to the right it brings the ball to the trapdoor over her and
   drops it on her claw again, for 1,000 more each time round, to 5,000. That
   trapdoor is shut while she is asking for the clock, and then the same shot
   goes on up and round it;
4. **the music box's** open end.

**The left drop:** its mouth is ten pixels narrower, the wedge above it no
longer throws balls across to it, and the latch can shut it.

The picture has all of it (section 11.5's sheet is the new one): common 96, top
62 and low 64 moving colours, 24 and 36 writes a frame. Paid for by the big
wheels, which now tick a tooth at a time on 8 colours.

Open: the claw gets the ball about three times a minute against the lower
flippers' twenty-nine, and a third of its flips still reach nothing of note.
Both are for play to judge.

## 13. After the owner played it

**Good (the owner, 2026-12-23):** "the gears look great"; the centre entrance
to the ramp "is good, and feels good"; the owl's flipper entering the ramp
from another side; the music box's exit "and general feel". None of those is
touched.

**Weak:** the owl's flipper, "better, but not great"; "hitting the top of the
owl should do something"; "stuff to do" from the bottom, "maybe something
below the music box to switch the ramp?"; control at the very top. "So we need
a few more targets, and a bit more story and controllability."

| the note | what was done |
|---|---|
| control at the top | **a fourth flipper** under the cuckoo's house, on the left key. Its best shot goes up the side of the clock, round over it and down onto the owl. Also the bell cups and the cuckoo |
| the top of the owl | **her head is a target.** Knock and she hoots, thinks again, and asks for another job: the player's way of choosing the order. It also drops the ball onto her claw |
| something below the music box to switch the ramp | **the signal frame**: three levers on its underside, for the lower flippers. Each sends the rail to one place: the music box, the owl's claw, the clock. They hold until another is hit |
| more to do from the bottom | the levers; three more winding keys on the right wall; the ramp now has a destination you chose |
| her claw | it hung so steeply that the ball slid off before a player could act: a third of all flips came too late. It hangs at 34 degrees, not 45, and **held up it catches the ball** (38 of 40 tries, as every flipper does). A vane that whirls as a ball passes fills the gap between the mice and the pendulum |
| story | below |

**The points:** a flip used to throw them at any time, so the flip that made the
shot also set the points, and always the same way for each flipper. Now the
levers hold them, and a flip throws them only while a ball is on the rail.

### 13.1 The story

*The tower has stopped at seven.*

Five jobs, in any order. Each one done moves the clock on an hour, strikes it,
and brings out the cuckoo; hit the cuckoo and a turn back is yours.

| job | how |
|---|---|
| wind the spring | four of the six keys |
| set the signals | all three levers |
| wake the music | the music box |
| catch the mice | all three (which also latches the left drop) |
| start the clock | twice, by any of: the strike past the pendulum, the rail round it, the top flipper's shot over it |

The owl looks at the job she wants, and the upper display says it: up, across
or down. With all five done it is **midnight**: 45 seconds to land twelve
strokes on anything that counts. Make it and the tower runs, for 100,000 and
three turn-backs, and the next night begins. Miss it and it is seven again.

A script that aims at nothing gets a job done every fifty seconds or so and
sees midnight about once in ten minutes, and usually makes it.
`tower/tstory.js` drives every path.

### 13.2 Measured

| | section 12's table | now |
|---|---|---|
| nothing touched for over 1.5 s | 39% | 31% |
| the claw is flipped, a minute | 3.1 | 3.1, and the top flipper 2.1 |
| the right flipper's flips that find a lever | | 18%, all three by timing |
| the claw's flips that reach nothing of note | 34% | 16% |
| a ball lasts, median | 81 s | 72 s |
| stuck, escaped | none | none |

## 14. The third round

**The owner (2026-12-23): "This plays much better now."** Asked for: "a visual
reason/mechanic for the ball to pop back up out of the left sink"; an arrow
that sat on top of the rail put below it; and "it is mostly clear what to do
next, though I don't reach the top screen enough to read its state every time
it is changing". Not yet reached: midnight.

- **The catch.** At the foot of the left drop is a sprung cup with a small
  dial, lit while it is armed. It takes the ball where it can be seen. In a
  ball's first ten seconds that is the ball save, and the spring sends it back
  up the lane into play (40 of 40 tried). After that it spends a turn back:
  the dial's hand spins the wrong way, and then time goes with it. Dark, it
  lets the ball through. Before this a save moved the ball to the plunger and
  a turn back began from nothing.
- **The lower display carries the story:** the job she wants, how much of it is
  done, and the hour, and every message; a new job blinks there for two and a
  half seconds. The engine keeps both displays current already, and only one is
  ever in view.
- **The open trapdoor** is a hole in the track, and its arrow lies on the floor
  under it, pointing at the owl.
- **Midnight's clock stops while the ball does** (waiting to be launched, or
  held). The first is 45 seconds, and each night after it five fewer, to 25.
  A script that aims at nothing wins the first one 43 times in 60.
- The page has a button that skips to midnight, for trying it.

| scripted, four and a half hours | |
|---|---|
| a ball lasts, median | 96 s, the catch now being quick to give it back |
| nothing touched for over 1.5 s | 32% |
| stuck, escaped | none |

## 15. The fourth round

The owner's notes (2026-12-23) and what was done:

| the note | what was done |
|---|---|
| the music box's exit should reach the owl's flipper | the ball is thrown from the drawer over the ramp onto her claw: 6 of 6 land on it, and 6 of 6 can be caught there, over a range of speeds |
| an "under the machine" hole, under the rail under the upper left flipper, so that spot "goes somewhere useful" | **the mouse run**, at the head of the left alley. The ball goes under the machine, a mouse bolts and the owl has it, and the ball comes up by the top flipper. The way to the top a player can aim for, and a second way to do the hardest job |
| the mice do not read as mice, and are the hardest to hit | redrawn, larger, grey, with round ears and tails. The whole board counts: a hit anywhere on it catches the nearest mouse. Caught mice went from 0.6 a minute to 2.3, by the script |
| the levers' lights are often off the screen, and the hits "don't seem to animate much" | a signal post beside the lower display shows where the rail is set; the arm throws over, the struck lever flashes white, a pulse runs along the rods |

**Difficulty, measured with a player who fumbles.** The script never misses
with the lower flippers, so it said balls lasted for minutes when a person's
do not. `tower/tclumsy.js` makes it fail to react to a share of the balls that
arrive:

| fails to react to | a game, before | a game, now | jobs a game | midnights in 40 games, won |
|---|---|---|---|---|
| 55% | 1.0 min | 1.4 min | 2 | 1, 0 |
| 40% | 1.4 min | 1.9 min | 3 | 10, 2 |
| 25% | 1.5 min | 3.3 min | 4 | 37, 21 |
| 10% | 3.9 min | over 15 min | 25 | 166, 81 |

What changed it: **each job done now hands back a turn back** ("an hour done is
an hour handed back"), which had needed the cuckoo hit as well. The cuckoo sets
the ball save again instead, for fifteen seconds. The latch holds for 15
seconds, not 30, and the mice are back after 20, now that they are easier to
catch. Three balls in four are lost down the middle, where the catch cannot
help. A good player's game is now very long; the later nights may want to bite
harder.

## 16. The fifth round

"Playing better still! The mice look great now." This round is artwork, and
difficulty over time. The owner is content for it to be a beginner's table,
and plans one more round at most before it goes into the engine.

**Artwork:** the rail indicator beside the lower display becomes an instrument
built onto the display's housing; the catch in the left drop becomes a real
mechanism, its dial geared to its cup; the plunger's shaft passes under the
right-hand wall; the mouse run's hole and the flap where the ball comes out are
joined by one duct.

**Each night is a little harder** (`t.level` in `tower/ttables.js`). The first
is as it was. From the second the jobs are longer and the pendulum quicker;
from the third help is rarer and the signals do not hold.

| | night 1 | 2 | 3 | 5 | at most |
|---|---|---|---|---|---|
| keys to wind | 4 | 5 | 6 | 6 | 6 |
| songs, mice, clock | 1, 3, 2 | 1, 3, 3 | 2, 4, 4 | 2, 5, 4 | 2, 5, 4 |
| ball save, seconds | 10 | 8 | 6 | 4 | 4 |
| the latch holds, seconds | 15 | 13 | 11 | 7 | 6 |
| the pendulum's swing, seconds | 2.0 | 1.85 | 1.7 | 1.4 | 1.3 |
| the signals slip back to the music box after | never | never | 18 s | 12 s | 12 s |
| a turn back for | every job | every job | every second job | every second job | |
| turn backs held | 3 | 3 | 3 | 2 | 2 |
| midnight, seconds | 45 | 40 | 35 | 25 | 25 |

By the fumbling player of section 15: one who misses a quarter still sees 27
midnights in 40 games and wins 18; one who misses a tenth plays 13.6 minutes a
game where it was over 15. It is still a kind table.

