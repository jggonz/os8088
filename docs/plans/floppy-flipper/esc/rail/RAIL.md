# ESCAPEMENT: the rail entry, five other ways

The owner: *"The rail entry, where the two rails combine from the bottom and right side, is a little
'half plank, whole plank' - can we get some options for it too?"*

**Open `choose.html`** (it needs nothing else, and works on a phone): the original and five options in
place on the moving screen, on the VGA, the CGA and the Hercules. Tap the picture to flip.

![whole screens](out/options.png)
![close up](out/crops-vga.png)
![the CGA and the Hercules](out/crops-cards.png)

**Nothing that exists was changed.** `erail.py` imports `../../clockwork/tower/escapement.py` and
`../ecards.py`, runs them with this one part replaced, and writes here only. The ball's roads are
`layouts.json`'s, untouched.

## What was wrong

- Four roads were laying sleepers there, not two: `left` and `right` are drawn from the last bend
  below the points, so their sleepers lay on top of `up`'s and the `siding`'s, each at its own pitch.
- The two inner wires never met in anything. One simply stopped in the air.
- The copper mouth was turned to face the owl's claw and not its own road, then cut by `up`'s wire.

## The options

| | the idea | reads as | against it |
|---|---|---|---|
| **LONG TIMBERS**, the modest one and my pick | seven sleepers across both roads, one fan turning from the ramp's angle to the points'. A solid brass nose where the inner wires meet | two tracks becoming one, as real track does it | the least new; nobody will remark on it |
| **COPPER PLATE** | the junction is one riveted sheet, the wires laid on it, a worn way for each road; its lower lip is the mouth | one solid thing with two ways in | a large flat shape in a busy place; it hides most of a ball that goes under |
| **THE SIDING GIVES WAY** | the ramp's road runs through unbroken. The siding is in thinner copper wire, and each of its sleepers starts where one of the ramp's ends | a main line and a branch | its upper end is thin at a glance |
| **THE QUADRANT**, the bold one | the roads meet on a toothed wheel of blued iron, and the levers' rod takes its rim | clockwork | it looks as if it should turn when the points do, and it does not; a gear close beside the great wheel |
| **THE HORN**, the runner-up | one railway, and the siding is a copper horn let into its side | a funnel into the track: the plainest "in here" of all | not two tracks becoming one, and a ball seems to roll on the horn, not in it |

**Pick: LONG TIMBERS.** It is what the owner's words ask for: whole planks. It says "two become one"
at 1:1 on all three cards, and it is the smallest file on two of them. **Runner-up: THE HORN**, if the entry should be a thing of its own.

The mouth is new in all five: a rounded bell of copper, squared to the siding.

## What each costs

VGA, CGA and Hercules are bytes against the original, LZ4 (`tools/os88lz.py`): the VGA's plate as 320 x 640
bytes in one piece, which is not how the engine cuts it, so take the sign and the size, not the digit; the small cards' as
`ecards.py` packs them. "Hides" is pixels of the cover a ball on the floor passes under, near the junction, where the original has 1,769.

| | pixels changed | VGA | CGA | Hercules | hides |
|---|---|---|---|---|---|
| LONG TIMBERS | 1382 | -203 | -55 | -74 | -139 |
| COPPER PLATE | 2138 | -239 | +4 | +41 | +531 |
| THE SIDING GIVES WAY | 1544 | -68 | -25 | -20 | -78 |
| THE QUADRANT | 1927 | -98 | +28 | +30 | +551 |
| THE HORN | 1715 | -124 | -3 | +18 | +39 |

- **Colours: none.** The junction is at lines 236 to 336, which both ends of the camera can see, so only the common
  ones may be used: 48 of art and 96 that move, and all 96 are taken. Every option is still art. `points`, `climb` and
  every other run keep their numbers and their colours; all five looks work without a new entry.
- **The wheels do not change either.** Their colours are fitted to the pixels that show, so a new sleeper would have shifted
  every wheel by a hair. The original's fits are kept (`Frozen`): an option differs from the original inside x 160 to 230,
  lines 236 to 336, and nowhere else. The script asserts it.
- **The ball under it.** The rule is the original's: hidden by whatever is above the floor, but not at the mouth nor the ramp's
  foot, where a ball comes up on to the rail. LONG TIMBERS and THE SIDING GIVES WAY hide a little less than now. The plate and the
  wheel are solid ground: a ball is gone for as long as it is under them, up to about two of its own widths.
- **The ball on it** is drawn over everything, as now. It is plainest on LONG TIMBERS and THE QUADRANT, whose ground is dark.

## To take one

`python3 erail.py --write timbers DIR` writes that option's whole `escapement.json` and `.png` as the table's painter does. The
better way is to move the chosen branch of `paint()` into `escapement.py`'s `rail()` and `siding_mouth()`, and of `strokes()` into
`ecards.py`'s; `eprops.py` must then run again, because the points' rest pose is part of the plate.

**Not done:** none has been played, and none has been seen on the engine or in an emulator.
