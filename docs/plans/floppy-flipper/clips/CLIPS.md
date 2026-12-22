# Event Horizon: the display's clips

Seven clips for the table's 64 x 24 dot display, every frame computed by
`ffclips.py` in this directory (run it with no arguments; it rewrites every
file here, this one included, so edit the script and not this page).

- **The format** the encoder reads: `<name>.json` and `<name>.raw`, one byte
  a dot, value 0-3, row-major, frame 0 first, 1,536 bytes a frame.
- **To look at one:** `<name>.gif` plays it as the display would show it
  (the GIF clock is in hundredths, so 12 frames a second plays at 12.5),
  `<name>-sheet.png` is every frame, numbered, and `mono-<name>.png` is the
  same sheet as a 1-bit card shows it, a level being a dot size.
- **Names are eight characters at most**, so the black hole is `blackhol`
  and Singularity is `singular`.
- **Changed dots** is the count of dots that differ from the frame before,
  as a share of the 1,536; **changed rows** is how many of the 24 rows hold
  at least one of them. Both are over every frame but the first. The first
  frame is given apart, as dots lit, because what it replaces is whatever
  was on the display. *2-bit* is the clip packed four dots a byte with no
  other coding, and *dots written* is the sum of changed dots over the
  clip: what a delta coder has to carry.
- **The budget** asked for was a mean of about 30% of dots a frame and a
  worst frame under about 50%. Every clip is inside it. The two
  whole-screen subjects, the wormhole and the tilt, are the dearest; the
  wormhole also touches nearly every row on every frame, which no design
  that fills the panel with moving rings can avoid.
- **How they were judged:** from the contact sheets, frame against frame,
  and from the two threshold sheets `--check` writes (level 1 and up, level
  2 and up). Nobody has watched them play. Motion that looks right on a
  sheet can still strobe at 12 frames a second, and the fast parts (the
  probe's orbit in `blackhol`, the near rings in `wormhole`) are where to
  look first.

| clip | frames | fps | seconds | raw bytes | changed dots, mean | worst | changed rows, mean | worst |
|---|---|---|---|---|---|---|---|---|
| `wormhole` | 36 | 12 | 3.00 | 55,296 | 13.7% | 20.9% | 21.9 | 24 |
| `blackhol` | 36 | 12 | 3.00 | 55,296 | 7.0% | 12.6% | 15.5 | 23 |
| `lock` | 26 | 12 | 2.17 | 39,936 | 4.3% | 10.4% | 9.3 | 19 |
| `singular` | 30 | 12 | 2.50 | 46,080 | 8.6% | 30.3% | 14.8 | 24 |
| `jackpot` | 30 | 12 | 2.50 | 46,080 | 5.7% | 20.9% | 13.5 | 24 |
| `launch` | 24 | 12 | 2.00 | 36,864 | 2.0% | 4.7% | 3.3 | 10 |
| `tilt` | 24 | 12 | 2.00 | 36,864 | 21.3% | 35.7% | 12.6 | 18 |

All seven: 316,416 bytes raw, 79,104 packed at 2 bits a dot, 17.2 seconds.

## Wormhole (`wormhole`)

**Played when:** the ball enters one wormhole and comes out of the other.

**Shows:** First person down the throat. Rings are born small at the vanishing point every third frame and grow by a fixed ratio, so each is a thin outline that moves faster the nearer it is; the vanishing point wanders, which bends the tube. The larger rings have five gaps that turn as the ring comes, for the twist. The last ring is the mouth: bright, thick, and stars show inside it. Then the probe runs on ahead and dwindles.

- 36 frames at 12 a second: 3.00 seconds
- 55,296 bytes raw (13,824 at 2 bits a dot); 7,365 dots written after frame 0
- changed dots a frame: mean 13.7% (210 dots), worst 20.9% (321 dots, frame 30)
- changed rows a frame: mean 21.9, worst 24 of 24
- frame 0 lights 67 dots; the last frame holds 23

**How it reads:** Reads well as a tunnel: the rings are levels 2 and 3 and survive either threshold, and the wandering vanishing point bends the tube. The gaps in the rings are meant to read as a twist; on the sheet they read as broken rings that turn, which may or may not hold in motion (`TWIST = False` gives whole rings, at 17% of dots a frame instead of 14%). The emergence is the weak half: the mouth is clear, but what is beyond it is a field of single-dot stars and the probe shrinking to a dot. Monochrome: the same picture; only the farthest ring and the faint stars thin out.

## Black hole (`blackhol`)

**Played when:** a capture: the ball falls into the hole.

**Shows:** The disk seen at a tilt: a bright rim round the dark, a still field of dim dust, and two spiral arms that turn over it. The probe comes in from the left, is carried once round the hole, and on the near side is drawn out into a thread and goes in; the rim flares, the disk is pulled in after it, and it is dark.

- 36 frames at 12 a second: 3.00 seconds
- 55,296 bytes raw (13,824 at 2 bits a dot); 3,760 dots written after frame 0
- changed dots a frame: mean 7.0% (107 dots), worst 12.6% (193 dots, frame 3)
- changed rows a frame: mean 15.5, worst 23 of 24
- frame 0 lights 50 dots; the last frame holds 0

**How it reads:** Reads well. The rim, the two arms and the still dust make a disk at a glance, and the drawing-out is five frames (oval, teardrop, thread, shorter thread, stub) that are plain on the sheet. The orbit is fast: the probe moves four to eleven dots a frame (fastest coming in and on the near side), often more than its own width, so it may strobe. Monochrome: good; the dust becomes a fine speckle and the arms and rim keep their weight. At level 2 and up the dust is gone and it is a rim and two arms.

## Probe locked (`lock`)

**Played when:** a lock (one, two or three): the probe stays in the hole.

**Shows:** A clamp stands open on the left. The probe comes in from the right, slowing; the jaws close round it; the clamp flashes; PROBE LOCKED is written beside it.

- 26 frames at 12 a second: 2.17 seconds
- 39,936 bytes raw (9,984 at 2 bits a dot); 1,642 dots written after frame 0
- changed dots a frame: mean 4.3% (66 dots), worst 10.4% (160 dots, frame 4)
- changed rows a frame: mean 9.3, worst 19 of 24
- frame 0 lights 87 dots; the last frame holds 335

**How it reads:** The clearest of the set: a nine-dot probe, a clamp that visibly shuts, and the words. It carries its own text, so the text layer has only the lock's number to add. Monochrome: good; the open clamp (level 2) is medium dots and goes to full when it shuts.

## Singularity (`singular`)

**Played when:** the third lock: the hole opens and the final mode starts.

**Shows:** The hole, small, with its arms turning. Its rim swells until it has passed the edges of the panel - the hole has opened and we are inside it. The three locked probes are there in the dark as ghosts, and light one after another.

- 30 frames at 12 a second: 2.50 seconds
- 46,080 bytes raw (11,520 at 2 bits a dot); 3,850 dots written after frame 0
- changed dots a frame: mean 8.6% (133 dots), worst 30.3% (465 dots, frame 13)
- changed rows a frame: mean 14.8, worst 24 of 24
- frame 0 lights 70 dots; the last frame holds 207

**How it reads:** Reads as a ring that swells past the frame and three probes that light in turn, which is the event. Whether the swelling ring says "the hole opens" without the banner that follows it is less sure. The ghosts are level 1, so on a hard threshold at 2 the probes simply appear when they light. Its worst frame (30%) is the thick rim crossing the panel as the outer two ghosts come up. Monochrome: good.

## Jackpot (`jackpot`)

**Played when:** a jackpot is collected.

**Shows:** A point of light bursts. The shock ring uncovers the word as it passes over it, rays run out to the edges, the word blinks twice and stands with a few sparks round it.

- 30 frames at 12 a second: 2.50 seconds
- 46,080 bytes raw (11,520 at 2 bits a dot); 2,560 dots written after frame 0
- changed dots a frame: mean 5.7% (88 dots), worst 20.9% (321 dots, frame 18)
- changed rows a frame: mean 13.5, worst 24 of 24
- frame 0 lights 1 dots; the last frame holds 196

**How it reads:** The word carries it, and it is the clip's own (tall 5x7 letters, bright). The burst is short: a ring and rays for eight frames, then a fainter ring behind the word and a few sparks. Frames 3 to 5, with part of the word inside a small ring, are busy. Monochrome: good; the two blinks (the word at level 1) become the word in small dots.

## Launch (`launch`)

**Played when:** a ball is served: the probe leaves the station.

**Shows:** The station fills the left of the panel: a hull, a mast, a solar panel, and a bay of two rails with the probe between them. Three pairs of lamps count along the rails, the bay flashes, and the probe is thrown out to the right on a bright wake that breaks up and fades among the stars.

- 24 frames at 12 a second: 2.00 seconds
- 36,864 bytes raw (9,216 at 2 bits a dot); 698 dots written after frame 0
- changed dots a frame: mean 2.0% (30 dots), worst 4.7% (72 dots, frame 15)
- changed rows a frame: mean 3.3, worst 10 of 24
- frame 0 lights 313 dots; the last frame holds 292

**How it reads:** The weakest picture and the cheapest clip. The firing reads (the count on the rails, the bay lighting, the probe on its wake); the station is a dim slab with windows, a mast and a panel, and says "structure" more than "station". The probe is five dots here against nine in `lock`. Monochrome: the hull is small dots and stays behind the rails; fine.

## Tilt (`tilt`)

**Played when:** the table is tilted and the ball is lost.

**Shows:** The word, big. It is knocked from side to side, tears into bands that slide apart, loses rows, dims, and goes out.

- 24 frames at 12 a second: 2.00 seconds
- 36,864 bytes raw (9,216 at 2 bits a dot); 7,510 dots written after frame 0
- changed dots a frame: mean 21.3% (327 dots), worst 35.7% (548 dots, frame 3)
- changed rows a frame: mean 12.6, worst 18 of 24
- frame 0 lights 346 dots; the last frame holds 0

**How it reads:** Reads strongly: block letters, a shake, bands tearing apart, rows dropping out, dimming, dark. It is a word and not a picture. It is the dearest per frame after the wormhole (letters three dots thick cost their edges every time they move). Monochrome: good; the dimming becomes shrinking dots.
