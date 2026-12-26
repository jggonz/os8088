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
- **If space runs short, drop `tilt` first** (the owner's order). The
  other six were approved as pictures; `tilt` is a word, and the text
  layer can say it.
- **The budget** asked for was a mean of about 30% of dots a frame and a
  worst frame under about 50%. Every clip is inside it. The two
  whole-screen subjects, the wormhole and the tilt, are the dearest; the
  wormhole also touches nearly every row on every frame, which no design
  that fills the panel with moving rings can avoid.
- **How they were judged:** by the owner, playing the first pass: `lock`,
  `singular`, `jackpot`, `launch` and `tilt` were approved as they were and
  are unchanged, and `wormhole` and `blackhol` went back for the second
  pass described in their sections. That second pass was judged only from
  the contact sheets, frame against frame, and from the two threshold
  sheets `--check` writes (level 1 and up, level 2 and up); nobody has
  watched it play.

| clip | frames | fps | seconds | raw bytes | changed dots, mean | worst | changed rows, mean | worst |
|---|---|---|---|---|---|---|---|---|
| `wormhole` | 30 | 12 | 2.50 | 46,080 | 15.8% | 25.8% | 23.1 | 24 |
| `blackhol` | 36 | 12 | 3.00 | 55,296 | 7.2% | 11.3% | 15.9 | 22 |
| `lock` | 26 | 12 | 2.17 | 39,936 | 4.3% | 10.4% | 9.3 | 19 |
| `singular` | 30 | 12 | 2.50 | 46,080 | 8.6% | 30.3% | 14.8 | 24 |
| `jackpot` | 30 | 12 | 2.50 | 46,080 | 5.7% | 20.9% | 13.5 | 24 |
| `launch` | 24 | 12 | 2.00 | 36,864 | 2.0% | 4.7% | 3.3 | 10 |
| `tilt` | 24 | 12 | 2.00 | 36,864 | 21.3% | 35.7% | 12.6 | 18 |

All seven: 307,200 bytes raw, 76,800 packed at 2 bits a dot, 16.7 seconds.

## Wormhole (`wormhole`)

**Played when:** the ball enters one wormhole and comes out of the other.

**Shows:** First person down the throat. Rings are born small at the vanishing point every third frame and grow by a fixed ratio, so each is a thin outline that moves faster the nearer it is; the vanishing point wanders, which bends the tube. The larger rings have five gaps that turn as the ring comes, for the twist. The last ring is the mouth: it opens with a flare, bright and thick, and a field of stars glitters inside it. As the mouth sweeps out past the edges the probe comes by from the lower left, large, and swings up and away to the right on a curve, shrinking as it goes, to rest as the nine-dot probe among the stars.

- 30 frames at 12 a second: 2.50 seconds
- 46,080 bytes raw (11,520 at 2 bits a dot); 7,053 dots written after frame 0
- changed dots a frame: mean 15.8% (243 dots), worst 25.8% (397 dots, frame 24)
- changed rows a frame: mean 23.1, worst 24 of 24
- frame 0 lights 128 dots; the last frame holds 103

**How it reads:** Cut to 2.5 seconds on the owner's word (2026-12-22), the length the wormhole now holds the ball: the first six frames of the tunnel are gone and every frame kept is as it was, so the tunnel is 15 frames and the way out is untouched. The tunnel reads well, and the owner approved it. The rings are levels 2 and 3 and survive either threshold, and the wandering vanishing point bends the tube. The emergence is the second pass: a flare along the tube as the mouth opens, thirty stars that each twinkle on their own clock (six of them open into crosses), and the probe coming by from the lower left at fifteen dots across and swinging up and away to the right, shrinking to the nine-dot probe, where it rests for the last four frames. On the sheet the curve and the shrinking read as depth. What the sheet cannot show: whether the probe's size steps (15, 13, 11, 9, two frames each) pop, and whether the twinkle is a glitter or a flicker. Monochrome: the same picture; the dimmest stars are single small dots.

## Black hole (`blackhol`)

**Played when:** a capture: the ball falls into the hole.

**Shows:** The disk seen at a tilt: a bright rim round the dark, a still field of dim dust, and two spiral arms that turn over it. The probe comes in from the left and never stops: it is carried round the hole on one spiral, the way the arms turn, each pass closer than the last, with a short dim tail behind it. On the last half turn it is drawn out along that spiral into a curved thread whose head reaches the rim first and whose tail is wound in after it; the rim flares, the disk is pulled in, and it is dark.

- 36 frames at 12 a second: 3.00 seconds
- 55,296 bytes raw (13,824 at 2 bits a dot); 3,880 dots written after frame 0
- changed dots a frame: mean 7.2% (111 dots), worst 11.3% (173 dots, frame 26)
- changed rows a frame: mean 15.9, worst 22 of 24
- frame 0 lights 50 dots; the last frame holds 0
- the probe's step on the panel while it is a sphere (frames 2 to 17): 4.0 to 4.4 dots a frame, mean 4.2; it was 4 to 11
- the thread's tail then moves 4.6, rising to 8.4, dots a frame along the spiral (frames 18 to 23); the probe is never still

**How it reads:** Reads well. The rim, the two arms and the still dust make a disk at a glance. Second pass: the probe is placed by distance along one spiral, so it moves an even step, leaves a short dim tail, and never parks. It is carried over the top and down the right side; as it rounds the bottom it is drawn out ahead of itself, and the thread lies round the left side and into the rim like a third arm, its tail speeding up until it is wound in. On the sheet the curve is plain in frames 19 to 22. What the sheet cannot show: whether a thread that appears over two frames reads as the sphere being drawn out or as something new, and whether frame 19 (a three-dot-thick lump where the sphere was) holds the eye. Monochrome: good; the dust is a fine speckle and the tail is small dots. At level 2 and up the dust and the far end of the tail are gone.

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
