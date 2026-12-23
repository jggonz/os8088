# ESCAPEMENT: the ball

**Open `choose.html`** (from the file; it needs nothing else). Every candidate rolls over the
same part of the table, the three finalists first, with speed, direction, place, mood and card
to choose.

![all eight](out/candidates.png)

| to look at | |
|---|---|
| `choose.html` | **start here** |
| `out/candidates.png` | all eight: at rest, 2, 5 and 10 pixels an image, and blurred, then in eight places from the pit to the lit display, on the three cards |
| `out/strip-moon.png`, `strip-hours.png`, `strip-eye.png` | the three over the table, 14 images running at each speed, struck, in every mood, on the old cards |
| `out/esc-ball-*.json` | the three for the engine: the keys of `../../k640/ball/out3/`'s, one for one |
| `out/scores.txt` | the measures |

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
- **The small cards' table is a stand-in**, made here by brightness and warmth, and is likely
  busier than the real one. Look again when `ecards.py` has drawn it. The CGA is taken as
  black, light cyan, light red and white, as Event Horizon's; with other colours the marks hold
  (they are roles, not hues) but the red sides want another look.
- Seven and Twelve's red side is weak on the CGA over red-dotted brass, and in the Mountain King.
- The moon rolling down shows a plain blue side for an image or two before the star arrives.
- The shut eye is also a smile.
- Diagonal blurs are rough still, and the blurs of the eye show it most.

`python3 eball.py` writes `out/` and `choose.html` (from `choose.src.html`), the same bytes each
run, in about 35 seconds on four cores.
