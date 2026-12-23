# ESCAPEMENT: the ball

**THE OWNER CHOSE EARTHSHINE** (2026-12-23): "its a bit clearer in a fast roll". The engine's file is
`out/esc-ball-earthshine.json`. On the CGA and the Hercules it is the better one too: the faint moon
fills most of what is an empty ring in the crescent's dark side.

**Open `choose.html`** (from the file; it needs nothing else). This round's four come first.

# Second round: a crescent moon and the great wheel

The owner: "lets try a moon - slightly more crescent - plus the great wheel of engraved on the
other side, with a darker blue or other color for its background (silver and cream are too close
probably)."

![all of them](out/candidates.png)

| to look at | |
|---|---|
| `choose.html` | **start here**: every ball rolling over the table, on the three cards, in the five moods |
| `out/strip-crescent.png`, `strip-earthshine.png` | the pick and the runner-up, 14 images running at each speed, struck, in every mood, on the old cards |
| `out/candidates.png` | all twelve, rolling and in eight places |
| `out/esc-ball-crescent.json`, `-earthshine.json`, `-moon.json` | for the engine, the keys of `../../k640/ball/out3/`'s |

## The pick: CRESCENT AND GREAT WHEEL

A fat cream crescent on a blue sky with one star; on the far side one cog, blued silver on midnight.
The runner-up is **EARTHSHINE, BRASS ON VIOLET**.

| | the moon | what lies in its bite | the wheel | glance 1/4 1/2 3/4 | way 4 6 8 12 px |
|---|---|---|---|---|---|
| **CRESCENT AND GREAT WHEEL** | fat crescent | sky, one star | blued silver on midnight | .24 .25 .24 | .74 .78 .70 .40 |
| **EARTHSHINE** | fat crescent | the rest of the moon, faint | brass on deep violet | .24 .25 .24 | .76 .81 .72 .47 |
| OLD MOON | gibbous, a shallow bite | sky | brass on bottle green | .27 .29 .27 | .76 .78 .72 .45 |
| THIN CRESCENT | the deepest bite | sky, two stars | grey silver on oxblood | .20 .20 .20 | .77 .79 .67 .40 |
| MOON'S DIAL, for scale | full, with seas | - | (a star on blue) | .27 .34 .27 | .80 .78 .68 .31 |

- **The scores hardly part the first two; hue does.** Earthshine is even a little ahead at 12
  pixels an image. But its brass is cream's own family, and the floor's; blued silver is the
  cold side to the moon's warm one, and nothing on the floor is that colour.
- **The old moon scores best and is the least of a crescent.** The deeper the bite, the less light
  there is on that side to follow. The fat crescent is where both still hold.
- **Grey silver came too near cream again**, as the owner thought it would: the thin crescent shows it.
- Moon's Dial is still told more plainly a half turn on (.34). What the new ball gives for that
  is a second side worth seeing.

**How it is made**
- **The bite is low on the right**, so the crescent lies where the ball's light falls and its horns are bright.
- **The star is not decoration.** When the bite comes round there is an empty side; the star is what the eye follows there.
- **The wheel is a cog of eight teeth and a hole.** ENGRAVED had a ring, a hub and six teeth and
  read as a football.

## The small cards, on their real pictures

The CGA is `../CARDS.md`'s green, red and yellow, so every CGA frame is new.

- **CGA:** a yellow crescent on black in a green ring; a solid green cog on black in a red ring.
  Eight ways were tried over the plate. Solid grounds hide the crescent; a red wheel is lost
  among the table's red ones, and nothing else there is a solid green shape this size. In the
  other moods it is white and cyan, or brown and dark green, and holds in all five.
- **Hercules:** solid white on black, in a white line with a black one round it. The cog is cut
  a little smaller there so that its teeth stop short of the line.
- On both, a blurred ball is filled with dots. Black, it fell apart into stripes.

## Still weak in this round

- **The weakest is 12 pixels an image on the Hercules** (way .39): four pictures make a turn, and
  both sides are white on black, so they differ by shape and not by tone.
- Black is most of the floor on both small cards, so a black sky is a hole in a ring for one or
  two images a turn. Only .37 of the ball is unlike the CGA's ground then (Moon's Dial .74).
- Rolling straight down, the bite goes under first and the moon looks full for some images.
- The blur frames show streaks and neither side.
- Judged from still images; I have not seen it move. Nothing was run in the engine.

`python3 eball.py` writes `out/` and `choose.html` (from `choose.src.html`), the same bytes each
run, in under two minutes on four free cores. A ball is 28,650 / 10,570 / 17,098 bytes in memory by
`tools/fftable.py`'s `ball_chunk()`, whichever it is; about 10.4, 5.2 and 7.0KB by zlib.

# First round

The eight below are in the page as they were, but on the real cards' pictures and colours, for
which their CGA frames were not redrawn. Only MOON'S DIAL's files are still written; the JSON and
strips of SEVEN AND TWELVE and HER EYE are in the history, and `CHOSEN` in `eball.py` brings them back.

## The pick: THE MOON'S DIAL

The moon-phase disc of a long-case clock, wrapped round a ball: a cream moon with grey seas, a
gold line, and a blue night with one gold star. The runner-up is **SEVEN AND TWELVE**.

- **It rolls the most plainly on the VGA.** A quarter, a half and three quarters of a turn all
  look like another ball, and more so than 640K's phosphor (glance .27 .34 .27 against
  .20 .27 .20). The phosphor's better figure is at 12 pixels an image (way .54 against .31).
- **Neither side is the table's.** The floor is brown brass and blue-black iron. Cream and
  strong blue lie on both without sinking in, and the gold is only a line.
- **It is the tower's**: a clock carries a moon, and the game is one night after another.

## The eight

| | what it is | glance 1/4 1/2 3/4 | way 4 6 8 12 px | points | by eye |
|---|---|---|---|---|---|
| **THE MOON'S DIAL** | above | **.27 .34 .27** | .80 .78 .68 .31 | .63 | the clearest and the prettiest |
| **SEVEN AND TWELVE** | the hour the tower stopped, black on enamel; midnight, gold on oxblood | .22 .28 .22 | .76 .71 .60 .32 | .65 | tells the table's story; best on Hercules |
| **HER EYE** | the owl's, open; on the far side, shut | .22 .26 .22 | .76 .70 .56 .36 | .54 | the most character: she winks |
| THE JINGLE BELL | silver with its slit and holes; a red crown and loop | .18 .19 .18 | .76 .72 .55 .19 | .40 | lively, but as much Christmas as clock |
| THE JEWEL AND THE SCREW | a ruby in gold and steel; blued steel, one bright screw | .16 .19 .16 | .64 .55 .48 .28 | .57 | handsome; the steel and the blue are too near in brightness |
| THE LOCK AND ITS KEY | a keyhole; the key on green copper | .16 .16 .16 | .72 .71 .65 .29 | .05 | the key is charming, the hole's lower half looks like a bite |
| BLUE AND WHITE | a cobalt spring on porcelain, and its negative | .14 .16 .14 | .76 .71 .55 .29 | .41 | a spiral repeats itself: the grid's fault again |
| ENGRAVED: THE GREAT WHEEL | one wheel cut in silver; a pinion on green | .12 .12 .12 | .73 .69 .50 .23 | .13 | teeth are too fine for 16 pixels: it reads as a football |

The measures see brightness only, so colour counts for more than they say. "Stands" in
`scores.txt` is how much of the ball is plainly unlike the ground, at its worst place in its
worst mood: .44, .44 and .40 for the three. The eye's is lowest, its dark lid over the iron.

## The second pass on the three

- **Moon:** its seas went dark and run into one bold shape, and the way it rolls is told more
  often for that at 4 and 6 pixels (.73 .73 to .80 .78; at 12 it fell from .40 to .31). The gold
  shore hardly moves the figures; it is there for the eye. Three layouts were tried.
- **Seven and Twelve:** the 12 was read as 17; its figures were redrawn and set apart. XII was
  tried and is a comb while it turns.
- **Her eye:** the lid went dark (glance .16 to .22). A brow and lashes were tried and taken
  off: turning, the brow was a black blot and the lashes a bat.

## What is new in the method

- **Colours by material**, shared out by hand and not four by four: ink needs one entry, enamel four.
- **Half tones on the VGA** where an edge cuts a pixel, so a figure slides over the edge.
- **The blur leans.** The three variants of a direction show one side, the other, and both, so a
  fast ball flickers light and dark as the real one would.
- **On Hercules a dark side is black** in a white line, in a black line. Half tones sank into dotted floors.
- **Struck, it lights**, by palette alone, in six frames over a third of a second. It is the
  JSON's `glow`, 640K's form. Idle is one frame and costs nothing. Leave it out freely.

## Cost [computed, `tools/fftable.py`'s own `ball_chunk()`]

28,650 bytes in memory on VGA, 10,570 on CGA, 17,098 on Hercules, whichever it is: what every
ball costs. By zlib about 9.4, 4.7 and 6.9KB for the moon; the other two are within 0.6KB.

## Still weak

- Everything here was judged from still images; I cannot watch the page move.
- At 12 pixels an image four pictures make a turn. All eight are marginal there.
- (Then) **the small cards' table was a stand-in**, made here by brightness and warmth, and is likely
  busier than the real one. The CGA is taken as
  black, light cyan, light red and white, as Event Horizon's; with other colours the marks hold
  (they are roles, not hues) but the red sides want another look.
- Seven and Twelve's red side is weak on the CGA over red-dotted brass, and in the Mountain King.
- The moon rolling down shows a plain blue side for an image or two before the star arrives.
- The shut eye is also a smile.
- Diagonal blurs are rough still, and the blurs of the eye show it most.
