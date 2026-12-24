# ESCAPEMENT: the display's clips and pages

Ten clips for the table's 64 x 24 display and 53 pages of words and pictures, all
from `eclips.py` in this directory (run it with no arguments; it rewrites every file
here, this one included). The clips are section 6 of `../DESIGN.md`; the medium, the
format and the rules of cost are `../../clips/CLIPS.md`'s and are not repeated.

**To watch them: `reel.html`.** One file, no network: every clip at its speed on a
display of the table's shape, each between the pages it stands between, and all the pages.

- **The format** is the one `tools/ffdmd.py` reads: `<name>.json` beside `<name>.raw`.
  `<name>.gif`, `<name>-sheet.png` and `mono-<name>.png` are for looking.
- **Packed** is `tools/ffdmd.py`'s own stream, and **units** its worst frame after the
  first: span bytes and eight a row, which is what the guest pays to write one.
- **The bar.** Event Horizon: 200 frames, 26,372 bytes, worst units 575. 640K: 200
  frames, 21,433 bytes, worst units 538. These: 203 frames, 24,610 bytes, worst
  units 531. The aim was 21KB and they are over it: a wheel changes most of its teeth
  each time it turns, and this table is wheels. They turn on every second frame for that
  reason, which is also how a clock goes. The first thing to cut is the bells in `runs`,
  seven frames and about 1,900 bytes.
- **Round things** are drawn 1.2 dots wide for one high, which is round on a 320 x 200
  screen. The sheets and the GIFs have square dots and show them a little wide.
- **How they were judged:** from the sheets, frame against frame, in six passes, and from
  the one-bit sheets. Nobody has watched them at speed.

| clip | frames | seconds | packed | changed dots, mean | worst | changed rows, mean | worst units |
|---|---|---|---|---|---|---|---|
| `stopped` | 16 | 1.33 | 1,297 | 4.5% | 15.6% | 10.7 | 304 |
| `wound` | 16 | 1.33 | 2,009 | 8.8% | 12.8% | 19.1 | 272 |
| `run` | 14 | 1.17 | 2,397 | 19.1% | 28.5% | 14.2 | 378 |
| `lid` | 10 | 0.83 | 1,953 | 18.9% | 65.0% | 17.0 | 531 |
| `back` | 11 | 0.92 | 1,216 | 6.1% | 6.9% | 16.4 | 237 |
| `midnight` | 36 | 3.00 | 3,185 | 5.5% | 23.6% | 8.8 | 492 |
| `runs` | 42 | 3.50 | 4,995 | 8.7% | 48.2% | 11.3 | 524 |
| `missed` | 16 | 1.33 | 1,071 | 2.2% | 5.6% | 9.2 | 207 |
| `tilt` | 20 | 1.67 | 3,424 | 11.8% | 25.7% | 16.7 | 493 |
| `gameover` | 22 | 1.83 | 2,977 | 10.8% | 25.4% | 16.3 | 390 |

All ten: 203 frames, 16.9 seconds, **24,610 bytes packed** as one blob. The
lengths are section 6's.


## The tower stops (`stopped`)

**Played when:** LAUNCH, the first ball of a game.

**Shows:** Dusk, and the tower's lamp is lit. The minute hand ticks up to the hour, goes past it, comes back, trembles, and stands: seven. The lamp behind the dial fails, the birds that live on the roof go up and leave, and the sun goes under. What is left is a dark dial and two bright hands.

- 16 frames at 12 a second, 1.33 seconds; 1,297 bytes packed; 1,036 dots written after frame 0
- changed dots a frame: mean 69, worst 240 (frame 10); frame 0 lights 524, the last holds 353

**How it reads:** Reads at once, and the lamp going out is the moment of it: a bright face with dark hands becomes a dark face with bright ones. The tremble is a minute and a half either side of the hour, over four frames. The birds are what makes it a place. Weakest: the birds are five or six dots each and cross the gable for two frames, and the last star is hard to tell from the last bird. One bit: good; the lit face is solid and the hands are cut out of it.

## Wound (`wound`)

**Played when:** LAUNCH, every ball after a game's first.

**Shows:** The shaft in the right-hand wall is a screw. The ball sits on it, the spring under it goes down, and the thread takes it up; it pops out of the top, comes down on the rail over the great dial, and runs round it to the left. The dial's hand has stopped at twelve and jumps as the ball goes over it.

- 16 frames at 12 a second, 1.33 seconds; 2,009 bytes packed; 2,029 dots written after frame 0
- changed dots a frame: mean 135, worst 197 (frame 8); frame 0 lights 288, the last holds 319

**How it reads:** The screw, the ball and the rail are where they are on the table: up the right-hand wall, over the clock, down to the left. The ball goes down three dots before it goes up, which is the spring. The jump of the stopped hand and the numerals that light behind the ball are the joke, and are small. Weakest of the ten as a picture: it is a diagram of the launch, well made, and it plays more often than any other. One bit: good.

## The mouse run (`run`)

**Played when:** UNDER: the ball goes in at the hole and under the machine.

**Shows:** Dark. Three pairs of eyes. They turn to look; the ball is coming. The mice go up in the air, come down running, and it bowls them along the duct with its own light on them. They get out at the end, and so does the ball. Then the one that stayed at home puts its head up, looks after it, and looks at you.

- 14 frames at 12 a second, 1.17 seconds; 2,397 bytes packed; 3,809 dots written after frame 0
- changed dots a frame: mean 293, worst 437 (frame 4); frame 0 lights 24, the last holds 266

**How it reads:** The mice read by three things: a round ear bigger than the head wants, a tail that streams out, and legs that change on every frame. The ball is the biggest thing in any of the clips and that is why it is frightening. The head that comes up at the end is the only mouse seen from in front and is the best of them. Weakest: the eyes in the first two frames are only pairs of dots until the light comes; and the third mouse is mostly off the glass. One bit: the mice are middle-sized dots under a bold ear, and hold.

## The lid (`lid`)

**Played when:** GRAB: the ball is in the music box.

**Shows:** The box is shut. The ball drops into the mouth in its lid, and the lid jumps; a line of light runs along it. The lid goes up, and in it there is a sun, and the light of it; three notes come up out of the works. The sun goes in, and the lid's inside is clear, for the song's name, and below it the barrel turns and the three buttons stand: this is the page the song is chosen on.

- 10 frames at 12 a second, 0.83 seconds; 1,953 bytes packed; 2,607 dots written after frame 0
- changed dots a frame: mean 290, worst 998 (frame 3); frame 0 lights 1049, the last holds 602

**How it reads:** Made for its top half, which is all of it that the VGA shows: the ball comes down into the mouth, the lid jumps and rings, and then a sun comes up in it, with the notes going up past it. Whole, on the Hercules, it is a chest with a lock, and then the works and the three buttons under the open lid. Its last frame is the song's page to the dot, which the script checks: the lid's top edge goes, and the words and the lit button come. Weakest: the lid turns from a front into an inside between two frames. One bit: the chest is all fine dots under a bold edge, and the sun and the notes are solid.

## Time turns back (`back`)

**Played when:** TURNBACK, over and over while time runs back.

**Shows:** The watch from the left drop. Its hand goes round the wrong way, once a loop, and drags the light after it. The ball goes round it the same wrong way, and its track is not behind it but ahead of it: it is running back along where it has been, and leaves nothing.

- 11 frames at 12 a second, 0.92 seconds; 1,216 bytes packed; 939 dots written after frame 0
- changed dots a frame: mean 94, worst 106 (frame 6); frame 0 lights 215, the last holds 219

**How it reads:** Seamless: eleven frames, one turn, and frame 0 follows frame 10 as frame 1 follows frame 0. The hand has a trail and the trail is on the side it came from, so which way it turns is plain in a single frame. The ball is behind the watch in two frames of the eleven and partly behind it in two more. 4.5 seconds is 4.9 turns; five whole turns are 4.58, and would end the loop on its first picture. One bit: good.

## Midnight (`midnight`)

**Played when:** MIDNIGHT: the fifth job is done; the table stops, ball and all.

**Shows:** The wheels go, and the great hand comes up to meet the small one. They meet, and everything stops. Twelve comes up out of the dark, stands, and goes down again. Behind it something has woken: two lids, a crack of light, and the owl is looking at you, and her eyes are clocks, and both of them say twelve. Then the brows come down. She is waiting.

- 36 frames at 12 a second, 3.00 seconds; 3,185 bytes packed; 2,948 dots written after frame 0
- changed dots a frame: mean 84, worst 363 (frame 9); frame 0 lights 318, the last holds 299

**How it reads:** The best of them. It has three beats and each is bigger than the last: the hands meet, the number stands, the eyes open. That her eyes are clocks is seen when the lids are half up, and that they say twelve at once after. The brows are the acting: up with the lids, then down. In the last five frames only a hand ticks. Weakest: the start, where the great hand is a single line of dots beside a thick short one. One bit: as good as in amber; it is all outline.

## The tower runs (`runs`)

**Played when:** RUNS: the twelfth stroke; the table stops, ball and all.

**Shows:** In the dark a small wheel gives a tooth. It takes the next one with it, and that the next, each lit as it starts, and the train runs from one side of the glass to the other. The bells. Then the tower from outside, as it was the evening it stopped: the lamp behind the dial comes on, the hands go round, the sun comes up behind the roofs, the birds come home, and the owl settles on the gable and shuts her eyes.

- 42 frames at 12 a second, 3.50 seconds; 4,995 bytes packed; 5,484 dots written after frame 0
- changed dots a frame: mean 134, worst 740 (frame 21); frame 0 lights 506, the last holds 644

**How it reads:** The longest, and three films: a train of wheels that start one after another, two bells that swing to meet, and `stopped` run the other way. The rhyme is the point of the third, and needs `stopped` to have been seen. The owl on the gable is nine dots wide: she reads by her ears and by coming in on wings, and her eyes shut six frames before the end. Weakest: the dark wheels at the start are dim on dim, and four of the five are only shapes until they light. One bit: good; the hands on the lit face are plain.

## Missed (`missed`)

**Played when:** MISSED: midnight's seconds are gone.

**Shows:** Both hands stand at twelve and shake. They cannot hold. The small one drops, swings and hangs at seven; the great one goes all the way round the wrong way after it. The owl beside the dial watches them go, and then looks at you, and lowers her lids: again, then.

- 16 frames at 12 a second, 1.33 seconds; 1,071 bytes packed; 516 dots written after frame 0
- changed dots a frame: mean 34, worst 86 (frame 11); frame 0 lights 317, the last holds 271

**How it reads:** The second best, and the cheapest. The dial is the event and the owl is what it means. She watches the hands down and only then looks at you, and the lids come half way: disappointed and not cross. The great hand's whole turn backwards is six frames. Weakest: her pupils are big and the iris is a crescent when she looks aside. One bit: good.

## The mainspring (`tilt`)

**Played when:** TILT.

**Shows:** The mainspring in its barrel, wound far too tight. It shivers, draws itself in, and lets go: the coils open past the edges of the glass, and what is left of the wire lashes across it and goes slack. It does not come to rest level. The one wheel that was left finds that out, and rolls down it and away.

- 20 frames at 12 a second, 1.67 seconds; 3,424 bytes packed; 3,452 dots written after frame 0
- changed dots a frame: mean 182, worst 394 (frame 7); frame 0 lights 192, the last holds 70

**How it reads:** The spring is a spring because it is wound tighter before it goes. The gag is the end: the wire comes to rest on a slope and the wheel rolls off it, so the picture says tilt without the word, and the page after says the word. Weakest: frame 5, where the coils are too tight for the dots, is a tangle, which for one frame is what is meant. One bit: good, all of it is the bright level.

## Good night (`gameover`)

**Played when:** GAMEOVER.

**Shows:** The lantern is on the floor among the stopped wheels, and lights as many of them as it can. A mouse comes, on its hind legs, takes it by the ring, and carries it home. The light goes with it, a wheel at a time, and the tower is dark. But the owl has seen it go. She looks after it, looks at you, and shuts her eyes.

- 22 frames at 12 a second, 1.83 seconds; 2,977 bytes packed; 3,494 dots written after frame 0
- changed dots a frame: mean 166, worst 390 (frame 17); frame 0 lights 373, the last holds 22

**How it reads:** A mouse on its hind legs with a lantern is legible from the frame it comes in. The wheels go out one at a time behind it, whole wheels and not a moving edge, which is cheaper and reads better. The owl's eyes make it a goodnight and not an ending. Weakest: where the ear is over a wheel they run together. One bit: good, the wheels are the smallest dots.

# The pages

`escenes.json` has them as data, in the form of `../../k640/clips/kscenes.json`;
`escenes.png` is every page with example figures, `mono-escenes.png` the same on a
one-bit card, `page-*.gif` the ones that move. `eclips.py` packs them with
`tools/ffpages.py` as it stands (**4,895 bytes**; nothing is asked of `ffpages.inc`
that it has not) and holds that file's own decoder to these pictures, both halves of the
blink and three sets of figures.

**The two displays show one canvas** (FLIPPER-SPEC 55), so every page is on both. The
column says which one the player is likely to be looking at.

**What is said, and when**, is the played table's (`../../clockwork/tower/ttables.js`,
`play.src.html`), said shorter where a picture says the rest. Every line ESCAPEMENT says there has its page.

**Order.** A clip first, then its page; but a job done is seen within a second of it (../ROUND7.md, 6). `hoot` and `oclock` give way to the `job` page of
what she asks next, and that to `stand`. While nothing is said `stand` is up, and `job` and
`work` take a turn of 2 seconds in every 8, by turns; while a song plays, `playing` takes
turns with `stand`. From MIDNIGHT until RUNS or MISSED only `strike` is up: a lever, a
mouse or a ride says nothing of its own then, it lights a cell.

**Figures.** WORK, TIME and PULL are 0 to 60; `values` and `widest` in the JSON are the
names and the most characters each was packed for. LEFT is the mice still up on `mousep`,
and what the clock still needs on `ticks`.

| page | what it says | which display | what brings it | until |
|---|---|---|---|---|
| `open1` | TOWER / STOPPED / AT SEVEN | either | a game's first ball waits: by turns, 2.4 s each | LAUNCH (the clip) |
| `open2` | SHE HAS / FIVE / JOBS | either | the second of the turns | LAUNCH (the clip) |
| `open3` | THEN / STRIKE / MIDNIGHT | either | the third | LAUNCH (the clip) |
| `hold` | {SCORE} / HOLD + RELEASE / BALL {BALL} OF 3 | lower | SERVE: the ball lies on the shaft (on a first ball, the fourth of the turns) | LAUNCH (the clip) |
| `stand` | {SCORE} / {JOB} / BALL {BALL} / {DID}/{NEED} / {HOUR}:00 | lower | play, and nothing to say: the lower display's own | a message, or MIDNIGHT |
| `job1` | WIND / THE SPRING / {DID} OF {NEED} / PAYS DOUBLE | either | she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8 | 2.5 s |
| `job2` | SET / THE SIGNALS / {DID} OF {NEED} / PAYS DOUBLE | either | she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8 | 2.5 s |
| `job3` | WAKE / THE MUSIC / {DID} OF {NEED} / PAYS DOUBLE | either | she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8 | 2.5 s |
| `job4` | CATCH / THE MICE / {DID} OF {NEED} / PAYS DOUBLE | either | she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8 | 2.5 s |
| `job5` | START / THE CLOCK / {DID} OF {NEED} / PAYS DOUBLE | either | she asks for it: HOOT (after `hoot`), JOB, a night's start; then by turns with `stand`, 2 s in 8 | 2.5 s |
| `work` | THE NIGHT'S WORK / NIGHT {NIGHT} / BACK {BACK} | either | by turns with `stand`, 2 s in 8, the other time round | 2 s |
| `oclock` | {HOUR} O'CLOCK / {POINTS} / + TURN BACK / HIT CUCKOO | either | JOB(i), the night not over | 2.5 s, then `job` of the next |
| `oclock2` | {HOUR} O'CLOCK / {POINTS} / HIT CUCKOO | either | JOB(i) on a night when this one hands back nothing | 2.5 s |
| `catchset` | THE CATCH / IS SET / 10,000 | either | BIRD: the cuckoo hit | 2 s |
| `hoot` | SHE / THINKS / AGAIN | upper | HOOT: a knock on her head | 1 s, then `job` |
| `song1` | GRANDFATHER'S / CLOCK | either | GRAB, as the `lid` clip ends, and PICK(0) | SONG |
| `song2` | MOUNTAIN / KING | either | GRAB, as the `lid` clip ends, and PICK(1) | SONG |
| `song3` | GREENSLEEVES | either | GRAB, as the `lid` clip ends, and PICK(2) | SONG |
| `playing` | {SCORE} / {SONG} / ALL X2 / {SECS} | either | SONG(i), for its 30 s: it takes turns with `stand`, 3 s and 3 s | SONGEND |
| `rail1` | RAIL TO / THE MUSIC BOX | lower | LEVER(0): the rail is set | 2 s |
| `rail2` | RAIL TO / THE OWL | lower | LEVER(1): the rail is set | 2 s |
| `rail3` | RAIL TO / THE CLOCK | lower | LEVER(2): the rail is set | 2 s |
| `slip` | SIGNAL SLIPS TO / THE MUSIC BOX | either | SLIP: from night 3 the signals fall back to the box | 2 s |
| `climb` | ROUND / THE CLOCK / 2,000 | upper | UP: the ball goes round over the clock | 1.5 s |
| `toowl` | ROUND TO / THE OWL / 2,000 | upper | ROUND: the top flipper's shot over the clock | 1.5 s |
| `claw` | BACK TO / HER CLAW / 1,500 | either | TRAP(1): her trapdoor | 1.5 s |
| `siding` | THE / SIDING / AGAIN: X2 | either | HUNT(1) | 1.5 s |
| `hunt` | HUNT / X{N} / {POINTS} | either | HUNT(n), n 2 to 5 | 1.5 s |
| `ticks` | IT TICKS / {LEFT} MORE | upper | STRIKE: past the pendulum, the clock's job not done | 1.5 s |
| `mousep` | SHE HAS / A MOUSE / {LEFT} TO GO | either | MOUSE(i); after `run`, when it took one | 1.5 s |
| `under` | UNDER THE / MACHINE / 2,000 | upper | UNDER with no mouse left to take, as the `run` clip ends | 1.5 s |
| `latched` | THE DROP / IS SHUT / {SECS} SECONDS | either | LATCHED: the third mouse | 2 s |
| `unlatched` | THE DROP / IS OPEN | either | UNLATCHED | 1.5 s |
| `mice` | THE MICE / ARE BACK | either | MICE: they are up again | 1.5 s |
| `mstart` | MIDNIGHT! / HIT THE LIGHTS / 12 IN {SECS} SECS | either | as the `midnight` clip ends | 2 s |
| `strike` | {SCORE} / HIT ANY LIGHT / {SECS} | either | from then: the objective. Every STROKE(n) lights a cell | RUNS or MISSED |
| `up` | THE TOWER RUNS / 100,000 / NOW NIGHT {NIGHT} | either | RUNS, as the `runs` clip ends | 3 s |
| `again` | MISSED IT / SEVEN / AGAIN | either | MISSED, as the `missed` clip ends | 2.5 s |
| `caught` | CAUGHT! / UP YOU GO | lower | CAUGHT(save): the half second before SPRING | SPRING, and 1 s |
| `turnback` | TIME / TURNS / BACK | lower | CAUGHT(back): 0.9 s in the catch before TURNBACK | TURNBACK (the clip) |
| `forward` | ON AGAIN / {BACK} LEFT | either | FORWARD: time runs on again | 1.5 s |
| `saved` | {SCORE} / BALL SAVED / HOLD + RELEASE | lower | SAVED: lost down the middle with the save on | 2.5 s, then `hold` |
| `warn` | STEADY! / ONE MORE / TILTS IT | either | TILTWARN | 1.5 s |
| `tilted` | TILT / SPRING IS LOOSE / BALL {BALL} IS LOST | either | TILT, as the `tilt` clip ends | SERVE or GAMEOVER |
| `over` | {SCORE} / GAME OVER / NIGHT {NIGHT}, {HOUR}:00 | lower | GAMEOVER, as its clip ends | a key, 4 s, then `high` by turns |
| `high` | BEST NIGHT / {HIGH} | lower | GAMEOVER, by turns with `over` | a key |
| `newhigh` | HER BEST NIGHT / {SCORE} | lower | GAMEOVER with a score past the best | a key |
| `atitle` | ESCAPEMENT / FLOPPY FLIPPER | either | attract, by turns with `open1` to `open3` | 3 s |
| `atplay` | WIND IT UP / ANY FLIPPER KEY | either | attract, by turns | 3 s |
| `athelp` | PRESS H / FOR HELP | either | attract, by turns | 3 s |
| `awake` | THE MUSIC WAKES / {HOUR}:00 +{POINTS} / NOW CHOOSE / A SONG | either | JOB(2) with the ball in the box: the lid's clip ends, and the box holds it 1.2 s longer (HOLD_WAKE) | 1.2 s, then `song1` to `song3` |
| `begun` | THE MUSIC WAKES / {DID} OF {NEED} / AGAIN AFTER / THE SONG | either | GRAB with a ball that counts and does not end the job (from night 3): where `awake` stands; and for `job3` while she asks for the music and its box is shut | 1.2 s, then `song1` to `song3` |
| `away` | {DID} OF {NEED} / THEY COME / BACK | either | LATCHED, the third mouse, if the night wants more; and for `job4` while she asks for the mice and they are away | 2 s, then `latched` |

Notes on some of them:

- `open1`: The tower as `stopped` leaves it.
- `hold`: PULL is how far the shaft is wound, 0 to 60.
- `stand`: Score, ball, job, how much of it is done, the hour; the bar is the whole night's work, WORK of 60.
- `job1`: The job she asks for pays 20,000, any other 10,000.
- `work`: The five lamps of the floor, in their order. J0 to J4 are 1 when that job is done; BACK is the turn backs held.
- `oclock`: POINTS is what the job has just paid: 20,000 if it was the one she asked for (JOB's argument has 8 in it), else 10,000; twice that in a song.
- `oclock2`: From night 3, every other job. POINTS as on `oclock`.
- `song1`: `lid`'s last picture without the lid's top edge, the words in it and one button lit; the barrel goes on turning at the blink. On the VGA and the CGA the view stands so that the music box is seen and of the display only rows 0 to 11 (../ROUND7.md, 7): what must be read is there, on `awake` and `begun` too.
- `rail1`: The three lamps of the instrument beside the lower display.
- `mousep`: LEFT is how many are still up on the board.
- `mstart`: What gives a stroke is lit, and nothing else is (../ROUND7.md).
- `strike`: Twelve cells, a stroke each. TIME is what is left of the seconds, of 60: they are 45 on night 1 and fewer after.
- `over`: Where the tower was left.
- `awake`: In place of `oclock`, which the choice of a song would lie over until the ball is out again. POINTS as on `oclock`.
- `begun`: The box is shut while its song plays. DID and NEED are the music's, whatever she asks for by then.
- `away`: DID and NEED are the mice's, whatever she asks for by then.
