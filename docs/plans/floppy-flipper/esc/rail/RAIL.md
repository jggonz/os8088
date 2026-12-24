# ESCAPEMENT: the rail entry

**The owner chose LONG TIMBERS** (2026-12-24): *"long timers, but lets also try an option of long timers with
quadrant's gear under them."* That option is here: **LONG TIMBERS OVER THE WHEEL**.

**Open `choose.html`** (it needs nothing else, and works on a phone): the original, the two, and the other four
behind a button, on the moving screen. Tap the picture to flip to the original and back.

![the original, the timbers, the timbers over the wheel](out/options.png)
![the wheel: its places in every look, the sizes tried, the two small cards](out/wheel.png)

## The two

| | LONG TIMBERS | OVER THE WHEEL |
|---|---|---|
| what | seven sleepers across both roads, one fan; a brass nose where the inner wires meet; a rounded copper mouth | the same above the floor. Below, the iron is cut away and a wheel of 20 teeth stands in mesh with the owl's great wheel |
| turns | - | yes, a tooth a tick with the great wheel, and backwards while time turns back |
| cover, `ov` | 13,275 pixels (13,414 now) | **the same 13,275**: a ball on the floor rolls over the wheel and under the rail, and is never lost |
| VGA plate, LZ4 | -203 bytes | -46 |
| CGA, Hercules | -55, -74 | the same: no wheel there |
| new colours | none | none: `train`'s own four |

**Which I would ship: the wheel, narrowly, on the VGA; the timbers alone on the CGA and the Hercules.** The junction
stands on something and belongs to the drive, and against the dark of the hole the fan of timbers is if anything
clearer. Against it: the right-hand side is busier, with two toothed rims side by side, and most of the wheel is hidden, so what
is seen to turn is a sliver of arm on either side. If that reads as fuss, the timbers alone are complete.

**How the wheel keeps its place**
- **In the floor, not on it.** It is a third lobe of the hole the great wheel stands in, in the same brass at the same light,
  with the same iron lip. Its middle is (186.2, 284): the junction's, by luck, because 20 teeth is what reaches it.
- **Between the wires it is 40% darker and its arms do not turn.** Arms jumping behind the sleepers broke up the fan. The
  sleepers' and wires' shadows are cut out of the arms too, since a colour that moves cannot carry a shadow.
- **16 teeth** hides under the track and leaves only crumbs of teeth. **24** is a better wheel but runs under the levers'
  rod, the upright shaft and its bearing, and makes a second muddle there. Half of one, or a sector, needs an edge of its own to end at, and
  nothing here gives it one.
- **On the small cards** it is a chequer beside a chequer: it closes up the one clear gap beside the siding's wire. Left out.

## How each goes into the table

`erail.py` was measured on the table as commit `b9be671ec` has it, before the cabinet and the mice's pillar were merged. Those are left of
x 167; nothing here is. After the merge:

1. **The timbers (VGA).** In `escapement.py`, `rail()`: for `up` and `siding`, and for `left` and `right` below the points (`lo & near`
   in `paint()`), draw `geometry("timbers")` in place of the sleepers and wires. `siding_mouth()` becomes `mouth()` with `MOUTH`, called from `rail()`
   before the sleepers. Keep `mine` at the end: it stops a shaft from turning on top of the mouth. The `ov` rule does not change.
2. **The timbers (CGA, Hercules).** In `ecards.py`, `rail()` and `siding_mouth()` take `strokes("timbers")`. Then run `eprops.py` again,
   because the points' rest pose is part of the plate.
3. **The wheel (VGA only), after 1.** In `gearfloor()`'s part 4: `o3 = dress(ow.drive(20, 180, ramp="brass"))`, start `s4` at x 140
   and not 200, add `o3`'s circle to `d4` (`o3.tip + 3`) and `(o3, 0.48)` to the front of `ticker()`'s list. `lip()` follows `d4`. Then in `rail()`
   the block under `if name == "wheel"`: the shadows on its arms and the dimmer bed. That is all; `train` needs no change.

`python3 erail.py --write timbers DIR`, or `wheel`, writes the whole `escapement.json` and `.png`, on whatever `escapement.py` there is.

Merged straight into the painter, without `Frozen`, the fitted wheels elsewhere will each shift some pixels by a shade, as they do for any
change to the plate. That is harmless, but do not expect a file that differs in this box only.

---

# The first round: five ways

The owner had asked: *"The rail entry, where the two rails combine from the bottom and right side, is a little
'half plank, whole plank' - can we get some options for it too?"*

![the other four](out/options-others.png)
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
- **The other wheels do not change either.** Their colours are fitted to the pixels that show, so a new sleeper would have shifted
  every wheel by a hair. The original's fits are kept (`Frozen`): an option differs from the original inside x 160 to 230
  (150 with the wheel), lines 236 to 336, and nowhere else. The script asserts it.
- **The ball under it.** The rule is the original's: hidden by whatever is above the floor, but not at the mouth nor the ramp's
  foot, where a ball comes up on to the rail. LONG TIMBERS and THE SIDING GIVES WAY hide a little less than now. The plate and the
  quadrant are solid ground: a ball is gone for as long as it is under them, up to about two of its own widths.
- **The ball on it** is drawn over everything, as now. It is plainest on LONG TIMBERS and THE QUADRANT, whose ground is dark.

**What became of it:** LONG TIMBERS OVER THE WHEEL is in the table, on the page and in the game (2026-12-24). The others
were never played.
