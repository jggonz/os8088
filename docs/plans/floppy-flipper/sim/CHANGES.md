# What changed under sim/, for whoever reads these files

Newest first. An entry is here when something another reader depends on moved:
a table field, a constant, a region, the meaning of a layout key.

## 2026-12-23 - the Singularity is a finale (the MODEL changed from the third lock on; no plate, map, launch speed or table file field did; an engine ports the rule, one event and four constants)

The rule is `RULES.md`, "The Singularity"; FLIPPER-SPEC 94 is the port.

- **`ffsim.py`, `ffsim.js`**: fields `fin`, `fin_v`, `fin_s0`; `Sim.free_probe()`; a
  branch in `held()`; `rules()`. Event `EV_FINALE` (40) with its argument;
  `EV_JACKPOT` has arguments 3 and 4 too. Constants `FIN_T`, `FIN_TOT`, `FREE_VY`,
  `FREE_VX`. `snapshot()` is **18** values: `fin` and `fin_v` are the last two.
- **`locks` is 3 from the third lock until the first probe is let go**, where it went to 0
  at once. `ST_DRAINED` can be a beat between two probes: a serve follows it only when
  `fin` is 0 or 4.
- A game with no third lock is what it was: the 60,000-step trace's first 16 values and
  its events are the same, value for value.
- `checks.py` (p), or `checks.py --finale` alone; `make_trace.py` records four staged
  finales and `trace_check.js` replays them (a trace may have a `put`: a state written
  before one of its steps).
- **`props.json`**: a record `disk`, three poses, for the cards with no palette.
- `ffhelp.py`: an eleventh page. `ffattract.py`: a fifth pair of words.
- `ffui.js` draws the rule (objective, words, ring, camera) but not the disk's colours,
  nor the dark.

## 2026-12-23 - the ramp's arrow before the MIDDLE of the mouth; a lamp must be clear of what a flipper PAINTS (the plates of all three cards CHANGED round the arrow; one record of `props.json`; the model, the maps, the table file and the cover layer did NOT change; an engine rebuilds its table file and ports nothing)

The owner, of the arrow as the last entry left it: *"I think the purple ramp
arrow might should be centered to the ramp it is pointing at, instead of
offset; that center area is still clear of other things."* Pictures, a world
pixel 4 by 4.8: `centre-vga.png` (before and after, lit, the upper flipper at
rest and raised; the mouth's centre line drawn over one; the arrow dark),
`centre-cga.png` and `centre-herc.png` (the same on those cards).

### A. Where it is (`ehart.py`: `RAMP_ARROW`, `ramp_arrow()`)

THE MOUTH'S CENTRE LINE is the line along the ramp's first leg through the
point half way between the mouth's two posts. The funnel is wider on the left
(34 against 20), so that line is 7 units left of the ramp's AXIS, which is
what `RAMP_ARROW` used to be measured from. `RAMP_ARROW` is now (how far
before the mouth's line, how far left of the mouth's centre line), in true
units: (17.2, 2.1).

| | was | is |
|---|---|---|
| off the mouth's centre line | 12 units to the left | 2.1 units to the left (two pixels) |
| before the mouth's line | 17 units | 17.2 units (its point about 6 lines under the sill, as it was) |
| centre, world pixel and line | 210.4, 350.0 | 219.6, 352.9 |
| its pixels on VGA and CGA | x 201 to 214, lines 343 to 358 | x 210 to 223, lines 346 to 360 |
| its pixels on Hercules | x 402 to 429, rows 536 to 560 | x 420 to 447, rows 540 to 563 |
| `ramp_arrow` in `props.json` (x, y, w, h) | 200, 342, 16, 18 | 208, 346, 16, 15 |
| ... on Hercules | 400, 533, 32, 29 | 416, 539, 32, 25 |
| pose bytes, CGA / Hercules | 144 / 232 | 120 / 200 |

It is NOT dead on the line, and the two pixels are these, both on the cards
where a lamp is a rectangle put down whole:

- **the upper flipper, raised, paints from x 226** (lines 358 to 365). On
  the Hercules a lamp is whole bytes, eight of its pixels, four of the
  world's: an arrow that reached x 224 has its last byte under the flipper's
  tip, though no pixel of the two coincides. So the arrow ends at x 223.
- **the last mode lamp's box begins at line 362**, which on the Hercules is
  row 564, and row 564 is also the foot of line 361. An arrow that reached it
  is in that lamp's strip and is lit and put out with it. So the arrow ends at
  line 360.

On the line itself the first wants the arrow 23.1 units or more before the
mouth and the second 16.5 or less; 2.1 units to the left is the least that
meets both (2.0 does not: x 224). On the VGA alone, where a lamp is two
palette entries and has no box, it could be on the line (19 to 21 units
before the mouth no pixel of it is under the flipper at any angle); the one
place is kept for all three cards.

### B. The rule about flippers was a box with the ball's radius in it (`props.py`)

`props.py` forbade a lamp's box to meet a flipper's "swept box": pivot, every
tip, the table file's `rb` and `rt` round them, x out to eights. **`rb` and
`rt` are the art's radii plus the ball's (8 units)** - they are what the
ball's centre may not enter (`sim/fftable.py`) - so the upper flipper's box
began at x 216, line 348, where the first pixel it paints is x 226, line 354.
That box was the whole reason the arrow stood before the mouth's left half.
And only the two lamps that had been moved were held to it; `PROPS.md` said
"no lamp's box meets one (asserted)" while two lamps' boxes did.

The rule now, for every lamp, on every card (asserted):

- `flipper_sweeps()`: every world pixel `ehart.sprites()` gives any coverage
  of a flipper, at EVERY step of its swing (163, 163 and 206 angles), and one
  pixel round those. That is what a flipper CAN COVER.
- The flippers are also rendered as each card shows them, in every pose they
  are shown in (the engine's 6 and the page's 9, rest to up), by ehart's own
  reductions as `tools/fftable.py` does it; every pixel those pictures have
  different from the plate is inside "can cover" (asserted, three cards).
  `PROPS.md` has what each flipper paints, card by card.
- **No lamp's box holds a pixel a flipper can cover.** What it protects: on
  CGA and Hercules a lamp is its box rewritten from a strip that knows no
  flipper, and a flipper's pose is its own box rewritten from a picture that
  knows no lit lamp, so a shared pixel is wrong after one write or the other.
- A lamp's box is its pixels and one more all round, out to eights. Where
  that one pixel would put the box under a flipper, the box is the lamp's own
  pixels out to eights. One lamp today: `ramp_arrow` (to x 224, not 232).

Checked apart from `props.py`, with every one of the 206 angles rendered on
each card: no pixel of the arrow under the flipper and no pixel of the
flipper in the arrow's box, on VGA, CGA or Hercules.

### C. A lamp in another record's box (`props.py`: `LAMP_SHARED`)

Found on the way: the arrow first stood where 9 of its pixels were in the last
mode lamp's box and 13 of that lamp's in its own. A lamp's `on` strip is the
card with EVERY lamp lit and a pose's is the card with every lamp off, so in
such a box the neighbour is shown in the strip's state, not its own.
`props.py` now lists every (record, lamp) pair of that kind and holds the
list to exactly what there is - on Hercules rows too, where a box is whole
rows and a row can be part of two lines. The arrow is in none. **Nine pairs
were there already and are still there** (`PROPS.md` names them, and a tenth
that is on Hercules rows only, between two bumper flashes that card does not
use): bonus 3X
and 4X in each other's boxes (30 pixels each way), 5X and 6X the same, the
first mode lamp in `lock_1`'s, each spinner's lamp in its spinner's, the left
orbit arrow in `scoop0`'s, the right inlane's lamp in `sling1`'s. The last
entry called these "8-pixel alignment, not pixels drawn over each other";
for these nine that was wrong. Nothing was moved: whether the engine shows
them right is for its own check to say (its builder cuts a box to what its
poses change, and pairs boxes that meet).

### D. What the engine's builder makes of it (`tools/fftable.py`, read, not changed)

`sprites()` run on the export before and after:

| | before | after |
|---|---|---|
| the arrow's rectangle, CGA | x 200 to 216, lines 343 to 359: 128 bytes | x 208 to 224, lines 346 to 361: 120 bytes |
| the arrow's rectangle, Hercules | x 400 to 432, rows 536 to 561: 200 bytes | x 416 to 448, rows 540 to 564: 192 bytes |
| the upper flipper's box | VGA x 224 to 272, lines 354 to 390; CGA from x 228; Hercules x 448 to 544, rows 552 to 612 | the same |
| pose store, CGA / Hercules | 18,583 / 30,744 bytes | 18,575 / 30,736 |
| pairs of boxes that meet | 8 on CGA, 9 on Hercules, none with a flipper | the same pairs |

No other sprite's box or bytes changed. The upper flipper's pose PICTURES on
VGA and Hercules did (13 and 6 pixels of the arrow's bezel, which is plate
and does not light, are in the flipper's box; none is under a pixel the
flipper paints) and so did the last mode lamp's Hercules strip outside what
it changes: all of it comes with a rebuild. No lamp is cut back.

**For the arrow to be exactly on the line** an engine would need one of:
a Hercules lamp put down through a mask on its last byte (or the flipper's
poses kept with the lamp lit as well as dark), so that a lamp and a flipper
may share a byte; and the last mode lamp's strip cut to its own rows on
Hercules. Neither is asked for.

### E. Help's third page (`ffhelp.py`)

The outline round the mouth <1> holds the arrow too (it was the sill alone,
and its foot would have been a line through the lamp). Tag <2> is still the
arrow's, to its right. The chunk's size and every page's are what they were.

### F. Regenerated

`art/eh-*.png` and `eh-cover.json` (`ehart.py`; the three `eh-cover-*.png`
are unchanged), `art/PALETTE.md`, `art/props/*` (`props.py`: `props.json`,
`PROPS.md`, the two contact sheets, `ramp_arrow-*.png` and
`mode__spaghettification-herc.png`), `art/help/help-*.png` and `help.json`,
`attract.json` and `ATTRACT.md`'s two figures (3,624 bytes on CGA and 5,890
on Hercules to set all 44 lamps; were 3,636 and 5,906), `eh-collision.png`
and `eh.plate.npz` (`ehcollide.py`; `eh.table.bin` and `eh.table.json` are
byte for byte what they were), `flipper.html`, `check-*.png` (`checks.txt`
is unchanged: ALL HARD CHECKS PASS). The lamp is otherwise what it was:
indices 134 and 135, its rule (`want_ramp`), its group, its place in
attract's "shot arrows" sweep, help's tag <2> on page 3. `props.py` takes
about 35 seconds now (it was 13: the real poses).

## 2026-12-22 - a launch is a fair start, the ramp's arrow, HORIZON's fallen pose, the wormholes' guards (THE MODEL CHANGED: one line of the skill shot's rule and all of `PL_FOUND`; the plates of all three cards CHANGED; an engine ports the rule, the speeds and takes the new art)

Four things from the owner's play: *"A few too many of the plunger positions
end up getting massive bonus counts from the top lights; I think one gets 4x
or 5x ... it means the 'best shot' is that one, regardless of what is actually
'lit'"*; *"The arrow pointing to the purple ramp is overlapping one of the mode
texts"*; on CGA *"The HORIZON letters don't fall over/change when hit"* and
*"The guards above the wormholes read very well on vga, but almost completely
disappear on CGA"*. Pictures: `check-n-plunger-{140,120,100}.png` (the sixteen
flights a rate), `arrow-{vga,cga,herc}.png` (before and after) and
`arrow-page.png` (the built page: the arrow dark and lit, the upper flipper at
rest and raised), `horizon-{cga,herc}.png`, `guards-{a,b}.png`.

### A. The model (`ffsim.py`, `ffsim.js`): two things to port

**(a) THE FIRST TOP LANE AFTER A LAUNCH SETTLES THE SKILL SHOT.** In `rules`,
at `EV_TOPLANE`. Was:

    add += 500
    if skill_t and arg == skill_lane:
        skill_t = 0;  add += 5000;  emit(EV_SKILL)

Is:

    add += 500
    if skill_t:
        skill_t = 0
        if arg == skill_lane:
            add += 5000;  emit(EV_SKILL)

Nothing else reads `skill_t` differently: the wanted lane's lamp stops
blinking and the objective moves on because both are `skill_t != 0`, as
before. Why: the offer stood for the whole five seconds, so a ball that went
down one lane and rattled on into the blinking one had the 5,000 whatever the
pull was aimed at. Measured with the speeds as they were, each of the sixteen
places against each wanted lane: of the 36 pairs where the pull is NOT aimed
at the wanted lane, 9 made the skill shot at 140 steps a second, 11 at 120, 4
at 100 and 8 at 70 - and two places at 140, three at 120 and three at 70 made
it for ALL THREE lanes. That is "the best shot regardless of what is lit".

**(b) `PL_FOUND`, every rate.** Constants only; `PL_SUB`, `PL_STEP`, `PL_MAX`
and the launch's logic are as they were.

| steps a second | `PL_V[0..15]` WAS | IS |
|---|---|---|
| 140 (VGA) | 1188 1200 1233 1237, 1260 1265 1267 1276, 1278 1302 1305 1316, 1322 1336 1494 1567 | 1200 1203 1220 1234, 1264 1266 1268 1280, **1302 1302** 1305 1317, 1322 1336 1494 1567 |
| 120 (CGA) | 1335 1340 1381 1382, 1384 1399 1411 1428, 1429 1430 1445 1464, 1482 1484 1733 1823 | 1338 1347 **1358 1358**, 1364 1367 1368 1428, 1440 1445 1458 1461, 1482 1484 1733 1823 |
| 100 (Hercules) | 1686 1702 1703 1719, 1737 1753 1769 1770, 1791 1826 1841 1855, 1869 1897 2149 2169 | 1692 1703 1718 1719, 1730 1743 1749 1753, 1807 1809 1814 1828, 1845 1869 1903 2169 |
| 70 (the page's trial) | 2484 2490 2524 2549, 2563 2593 2595 2607, 2627 2649 2745 2749, 2800 2890 2978 2991 | 2491 2508 2525 2549, 2556 2563 2634 2656, 2658 2682 2749 2769, 2800 2890 2978 2991 |
| 105 (`rate_study.py`) | 1577 1586 1636 1638, 1640 1650 1656 1677, 1682 1699 1705 1730, 1739 1822 1964 2074 | 1586 1587 1635 1638, 1656 1658 1691 1701, 1705 1706 1735 1736, 1739 1822 1964 2074 |

A speed in two places (bold) is a notch with three paths, not four: see C.

### B. What the old launches collected (hands off, the lights dark)

Each of the sixteen followed from the key's release until the ball's centre is
under line 135 (the lowest bumper's foot is 119). At 140 steps a second:

| notch/place | speed | top-lane entries (lanes 1/2/3) | sets | points | s at the top |
|---|---|---|---|---|---|
| 0/0 | 1188 | 7 (0/4/3) | 0 | 5,000 | 7.9 |
| 0/3 | 1237 | 5 (0/1/4) | 0 | 3,100 | 4.6 |
| 1/1 | 1265 | 12 (7/5/0) | 0 | 8,900 | 9.4 |
| 1/2 | 1267 | 5 (1/3/1) | 1 | 5,800 + a skill shot it was not aimed at | 5.3 |
| 1/3 | 1276 | 13 (7/5/1) | 1 | 9,700 | over 10 |
| 2/0 | 1278 | 9 (5/2/2) | 1 | 7,300 + a skill shot | 7.0 |
| 2/3 | 1316 | 7 (7/0/0) | 0 | 4,000 | 5.2 |
| the other nine | | 0 to 5 | 0 | 0 to 2,900 | 1.1 to 6.2 |

All sixteen together: 69 entries and 3 sets at 140, 52 and 3 at 120, 35 and 0
at 100, 36 and 3 at 70; the most one launch scored, with a skill shot it fell
into, was 12,300, 14,400, 10,700 and 11,200 (an aimed skill shot is 5,500). How: a ball that drops through a lane
lands on the bumper under it (bumper 1 is under lane 1, bumper 2 under lane 3)
and is thrown straight back up the lane - an entry from below - over the
guides and down a lane again. No single launch stepped the multiplier more
than once. **The owner's "4x or 5x" is the same launch again and again**:
nothing ever sets `mult` or `lanes` back (see D), so whole hands-off games at
140 from the middle notch's last place ended their three balls at x4, x6, x6
(84 entries, 9 sets, 127,000 points with no flipper touched); from the left
notch's first and last places at x2, x4, x6 and x2, x6, x6. With the new
speeds the same sixteen games end every ball at x1 but one (x1, x2, x2), and
at x3 at most if a flipper is tapped every 300 ms to move the lights.

### C. A FAIR START: the search's new rule and check (n) (`checks.py`)

A launch is followed until the ball has left the top (`PL_OFF_LINE` 135) and
is fit only if, by itself:

| | limit |
|---|---|
| it has left within `PL_OFF_T` | 840 steps at 140 a second (6 s) from the gate shutting |
| top-lane entries, `PL_ENTRIES` | 2, all of them its notch's own lane (once down, at most once back up through it); the orbit's notch: none |
| what it scores, `PL_POINTS` | 2,500, a skill shot aside: half a skill shot |
| "a bit" (`PL_BIT_ENTRIES`, `PL_BIT_LANES`, `PL_BIT_MOST`) | 3 entries in at most 2 lanes - taken ONLY by a notch that cannot have four paths otherwise, as few as give it the most, and never more than 4 of a rate's sixteen |

From those limits: a launch lights one lane's lamp (two for the two at 120
below); none completes the three by itself; with the lights in any of their
seven states and a flipper tapped to move them under the ball none steps the
multiplier more than once (a second set needs three more entries after the
first); and with rule A(a) none makes a skill shot it was not aimed at.

**What it cost.** Of the launches that were fit, 25 of 116 at 140 are no fair
start even by the limits of "a bit" (26 of 138 at 120, 44 of 156 at 100, 59 of
286 at 70) - and the ones
that rattle were where a notch's DIFFERENT paths came from. The speeds still
rise across the whole pull at every rate, and every two paths of a notch are
still at least `PL_APART` apart (9 units at least at 140 and 120, 13 at 100,
17 at 70). But:

- **140: the left lane's notch has THREE paths.** Places 2/0 and 2/1 are both
  1302 (the plainest of the three has the two places).
- **120: the right lane's notch has THREE paths** (places 0/2 and 0/3 are both
  1358), and with fair starts alone it would be 2/2/4/4 paths. Three launches
  there do "a bit": 0/0 (1338) goes through its own lane three times (1,600
  points); 1/1 (1367) and 1/3 (1428) go down the middle lane and on through
  the left one (lanes 2 1 2 and 2 1 1; 2,400 points each, two lamps lit).
- 100, 70 and 105: four paths in every notch, every one a fair start.

After, all four rates: 14, 19, 12 and 13 entries for the sixteen together (69,
52, 35, 36 before), no set, the most one launch scores 1,700, 2,500, 1,700 and
1,300. `checks.txt` (n) has every place: where it goes, and "at the top: lanes
..., bumpers, points, gone in".

**Check (n), new and HARD, at 140, 120, 100 and 70:** each of the sixteen is a
fair start by the limits above (or "a bit", at most 4); none completes the
three; over the 7 x 16 launches with the lights in each state none steps the
multiplier twice (12 of the 112 step it once - the two other lanes lit - and
16 at 120); the
same with a flipper tapped every 290 and every 190 ms; the flight is the same
whatever is lit and whatever is tapped; the skill shot is made by 12 of the 12
places aimed at the wanted lane and by none of the 36 that are not; the least
an aimed launch scores (5,600) is over twice the most one that is not; the
speeds rise ACROSS THE WHOLE PULL (that was reported, now it fails). A place's
flight (`flight_key`) now includes what the ball did at the top, so "every
pull of a place makes one flight, from both beginnings" covers that too. The
old speeds fail it 36 ways. `--plunger` chooses by the same rule and says
where a notch is short and which launches do a bit.

### D. Seen in the rule, and NOT changed (the owner's to say)

- **`mult` and `lanes` are never set back**: the bonus multiplier and the
  three lights are kept from ball to ball for the whole game (only `bonus`,
  the count, is cleared at a ball's end). Most tables set both back with the
  ball. It is what let one rattling launch, repeated, reach x6 by ball 2.
  With fair launches a game played by the plunger alone cannot pass x3.
- **A lane counts every time the ball's centre comes into it, from below as
  well as from above**, 500 each time, lit or not; and the three lights go
  dark and can be lit again at once. Both are what a real rollover does, and
  a ball a player has sent up there has earned it. Not a fault now that no
  launch rattles; the limit on entries is what holds a launch to it.

### E. The trace (`make_trace.py`, `trace_check.js`)

- The game is seed 98 (was 15): with the new speeds seed 15's game has no
  save and no mode in it. Seed 98's is over inside 60,000 steps with 35 kinds
  of event - SAVED, LOCK, KICKBACK, MODE, MODE_END, SKILL, LANES, OVER - and
  the head-on hit of `move()` at step 17,366. Of seeds 1 to 1,000 it is the
  only one with all of that.
- `trace.json` has `also`: short traces with constants of their own, replayed
  the same way. One so far (`record_rattle`): 1,300 steps of a launch at 1188
  that goes into lanes 3 3 2 2 2 2 with lane 2 wanted - no skill shot. The
  60,000-step game cannot tell rule A(a) from the old one (no launch of
  `PL_V` enters a second lane first); this does: `ffsim.js` with the old rule
  differs at step 644.

### F. `web_check.js`: a clip still running when the autoplay's 90,000 frames run out

... was counted as a clip cut short (the new launches ended that run 23 frames
into a wormhole's clip). It is marked `cut`, as a restart under a clip is.

### G. The ramp's arrow (`ehart.py`: `RAMP_ARROW`, `ramp_arrow()`)

| | was | is |
|---|---|---|
| centre, world pixel and line | 203.2, 381.2 | 210.4, 350.0 |
| its pixels on VGA and CGA | x 194 to 207, lines 374 to 389 | x 201 to 214, lines 343 to 358 |
| `ramp_arrow` in `props.json` (x, y, w, h) | 192, 373, 24, 18 | 200, 342, 16, 18 |
| ... on Hercules | 384, 581, 48, 29 | 400, 533, 32, 29 |
| pose bytes, CGA / Hercules | 216 / 348 | 144 / 232 |

It was on the label under the last mode lamp (9 of its pixels were the
letters S and P, and its box met that lamp's). It is 31 lines up and 7 pixels
right: 17 units before the mouth's point along the ramp's first leg and 19 to
the left of it, pointing along the leg into the mouth, about 6 lines under
the sill. It is before the mouth's LEFT half and not its middle because the
floor before the middle is the upper flipper's: that flipper's swept box
begins at x = 216, line 348, a lamp may not lie in one (`props.py` asserts
it), and the arrow's last column is 214. Its box meets no other prop's now.
The lamp's record is otherwise what it was: indices 134 and 135, its rule
(`want_ramp`), its group, its place in attract's "shot arrows" sweep (still
between the two orbit arrows by x) and help's tag <2> on page 3.

A look at every other lamp (`cv.lab` against `cv.ink`, and lamp against lamp
within 2 pixels, all 44): none is on a label's letters and none touches
another; the arrow was the only one. Boxes that meet, as they did (8-pixel
alignment, not pixels drawn over each other; `PROPS.md` has the flippers'):
the three bumper flashes with each other and their bumpers, `lock_1` with the
first mode lamp, bonus 3X with 4X and 5X with 6X, each spinner with its lamp,
`scoop0` with the left orbit arrow, each sling with its inlane lamp - and the
last mode lamp's box (to x 224) with the upper flipper's swept box (from 216).

### H. HORIZON on CGA and Hercules: a fallen target is another picture (`ehart.cga`, `ehart.hercules`, `props.py`)

`horizon_*-cga.png` and `-herc.png` held two poses that were one picture:
`ehart` drew a target's card the same lit or not. Now:

| pose | means | CGA | Hercules |
|---|---|---|---|
| `on` | the target STANDS (its bit of `drops` is set: `["steady", ["drops", "bit", n]]`) | a white card, its letter solid black (as it was) | a white card, a black letter (as it was) |
| `off` | it has FALLEN | the empty slot: black, in a one-pixel line of red, no letter | black, in a dotted line (two dots on, two off), no letter |

**The plates show every lamp off, so `eh-cga-plate.png` and
`eh-herc-plate.png` now have the seven targets FALLEN** (394 and 920 pixels
of the plates): an engine draws `on` for every target that stands, at the
serve as for any lit lamp. `eh-cga.png` and `eh-herc.png` (the attract state)
show them standing, as before. VGA is palette and did not change.

**`props.py` asserts, on every card, that every two poses of a prop differ in
at least `POSE_APART` = 16 of that card's pixels** (a 4 x 4 patch). The least
there is: 28 on VGA and CGA (a spinner, three-quarter against back), 19 on
Hercules (`spinner1`, face against edge); a HORIZON target's two differ in 54
to 61 on CGA and 124 to 146 on Hercules. ONE pair is one picture still and is
listed as such (`POSE_SAME`, which also fails if the pair starts to differ):
**on Hercules a spinner's `threeq` and `back` are the same picture** - one bit
does not tell the vane's lit side from its dark one. The spin still changes
picture at every quarter turn (face, threeq, edge, back). Not restyled.

### I. The wormholes' guards on CGA (`Canvas.keyed`, `ehart.cga_keyed`)

The guard is the horseshoe of bright metal behind each mouth. In the CGA's
dither its metal came out the same cyan-and-white as the spiral round it.
The four-colour card now draws it as the Hercules draws every wall: SOLID
WHITE IN A BLACK LINE (92 pixels of stroke and their line; 72 and 71 pixels
of the plate change at A and B). A stroke is keyed by adding its coverage to
`cv.keyed` where it is painted; `cga()` writes the line and the stroke after
the dither and before lamps and ink. `cover_layers` leaves a keyed pixel and
its line out of the CGA's cover (none was in it: the layer's files are byte
for byte what they were). VGA and Hercules did not change - on Hercules the
guard was already a wall.

Close to invisible on a small card, seen while comparing, NOT changed:
- **CGA, a stand-up on the feed wall while it is DARK**: a cyan checker
  inside the ramp's cyan-and-red where the ramp crosses the feed lane. Lit
  (which is how it stands but for 32 steps after a hit) it is a white bar.
- **Hercules, the spinner's turn** (H, above): two of its four pictures are
  one, and face and edge differ in 19 and 37 pixels.
- **Hercules, a fallen HORIZON target** has a white line of the plate's over
  four of the seven slots (the wall line between two cards, which two white
  cards hid).

### J. Regenerated

`art/eh-*.png` and `eh-cover.json` (`ehart.py`; the three `eh-cover-*.png`
are unchanged), `art/PALETTE.md`, `art/props/*` (`props.py`),
`art/help/help-*.png` and `help.json` (`ffhelp.py --render`: the chunk's
pictures moved, its size and every page's did not), `attract.json` and
`ATTRACT.md`'s figures (the arrow's smaller box: 3,636 bytes on CGA and 5,906
on Hercules to set all 44 lamps, were 3,672 and 5,964), `eh-collision.png`
and `eh.plate.npz` (`ehcollide.py`; `eh.table.bin` and `eh.table.json` are
byte for byte what they were: no wall moved), `flipper.html`, `checks.txt`
and `check-*.png`, `RULES.md`.

## 2026-12-22 - the page counts game frames in time, not in the monitor's refreshes (the page only; nothing for an engine)

The owner: "attract mode is running the entire machine at double-ish speed."
`attach()`'s loop ran `frameTick` on every other `requestAnimationFrame`, so
the camera, attract's pan and lamps and help's clock went at 30 a second on a
60 Hz monitor and at 60 or 72 on a 120 or 144 Hz one. The model's steps were
always counted in time and were right. A game frame is now owed by elapsed
time (RATE / STEPS a second) like the steps are. Measured with
`requestAnimationFrame` on a timer at 60, 120 and 144 Hz: attract's clock 140
steps a second and its pan 70 lines a second at all three. `web_check.js`
does not run the loop (it calls `advance`), so it could not have seen this.

## 2026-12-22 - THE COVER LAYER: what a ball on the floor is drawn UNDER (new files for the engine's packer; the page draws by it; the model, the maps and the plates did NOT change)

The owner: *"Right now we have no vertical occlusion, so when the ball is
'below' the purple rail it has no way to show it"* - then *"Build occlusion"*.
`docs/reports/FLIPPER-OCCLUSION-2026-12-22.md` (the engine track's study) asks
this track for one thing: which pixels stand above the floor. This is it.
Pictures: `cover-vga-{first-leg,bends,top,wire,drop,mouth,on-the-ramp}.png`,
`cover-cga-{first-leg,wire}.png`, `cover-herc-{first-leg,wire}.png` (each: as
drawn today on the left, with the layer on the right, 4 by 4.8 a pixel) and
`cover-page-old-new.png` (the built page before and after).

### Change 1 - The rule, and the files (`art/`, written by `sim/ffcover.py`)

**While the ball is on the FLOOR (`level` 0) a pixel of its frame that falls
on a cover bit is not drawn: what is on the screen there stays. On the ramp
(`level` 1) the ball is drawn whole.** Nothing else reads the layer.

| file | what |
|---|---|
| `art/eh-cover-vga.png` | 320 x 600, PNG, 1 bit a pixel, 1 (white) = cover: a pixel of `eh-vga-plate.png` |
| `art/eh-cover-cga.png` | 320 x 600, the same for `eh-cga-plate.png` (today the same bits as the VGA's) |
| `art/eh-cover-herc.png` | 640 x 936, the same for `eh-herc-plate.png` |
| `art/eh-cover.json` | `cards.<card>`: `rect` [x0, y0, x1, y1) (x1, y1 one past the last), `pixels`, `lines`, `addresses` and `address_columns` [first, one past the last] in byte addresses of `pixels_a_byte_address` pixels (4, 4, 8), `most_addresses_a_line`, `spans`, `most_spans_a_line`, `bytes_one_bit`, `untrimmed`, `trimmed`, `plate_md5` (of the plate's pixels, a byte each, row by row), `bits_md5` (of the layer packed 8 pixels a byte, leftmost the top bit) and `check`, what the check found |

| | VGA and CGA | Hercules |
|---|---|---|
| cover pixels | 2,114 (2,125 before the trim) | 6,295 (none trimmed) |
| rectangle | x 26 to 270, lines 123 to 451 | x 51 to 533, lines 192 to 704 |
| lines that hold some | 329 | 513 |
| byte addresses that hold some | 1,285 of 4 pixels, columns 6 to 67, 34 a line at most | 1,891 of 8 pixels, columns 6 to 66, 34 a line at most |
| spans | 1,016, 5 a line at most | 1,434, 5 a line at most |
| lit / dark on the plate | CGA: 2,041 / 73 | 5,019 / 1,276 |

**Regenerated by the command that paints the plates**: `python3 ehart.py`
runs `ffcover.write()` at its end. `python3 sim/ffcover.py` does the same
from a fresh painting and refuses if the plates in `art/` are not that
painting's; `--pictures` writes `sim/cover-*.png` too. `build_web.py` refuses
a layer whose `plate_md5` is not the plate it embeds.

### Change 2 - What is in it, and what is not

IN: the ramp's two rails from 16 units past the mouth to the wire; the wire's
hoops; its two wires to 16 units short of their end. A pixel is cover when at
least half of it is one of those strokes at the end of the painting
(`ehart.COVER_T`) and nothing later in that card's reduction writes it (a
label, ink, a Hercules wall or its outline). On the CGA and the Hercules
that is the stroke's footprint, its dark dots as well as its lit ones.

NOT IN, and why:
- **walls, bumpers, slingshots**: the model keeps the ball's centre a radius
  off them. (A roll frame does reach 828 pixels of the art's wall flag: 792
  on a wall's edge, 36 one pixel in, none deeper - what anti-aliasing and a
  2-pixel map cell leave. Not cover: a ball cannot be under a wall.)
- **the ramp's bed and its bars**: translucent; the ball shows through.
- **the sill, the two posts, each rail's first 16 units, the wire's last
  16** (`ehart.RAMP_LIFT`, `RAMP_LAND`, `ramp_lift()`): where the ramp meets
  the deck it stands ON the deck. The figures are what the MODEL needs - see 4.
- **the displays' frames**: set into the floor; the ball rolls over the glass.
- **the plunger lane's gate, the wire at each orbit lane's foot, the
  spinners**: gates the ball pushes through at its own height, not things it
  passes under (the last two are props with poses).
- **the anti-aliased fringe**: 1,172 VGA pixels the strokes changed are under
  half stroke (420 on the CGA, 291 on the Hercules) and are not cover: on the
  VGA they are dim blends beside the bright line, and a ball over them hides
  them. The rail across a ball is its bright core, 1 or 2 pixels wide.

THE TRIM. A cover pixel no roll or blur frame of a floor ball can lie on is
left out, with one pixel kept round what they reach: the compiled level-0 map
says where a centre can be (exactly: the model looks a centre up by its pixel
and line), `ball/ffball.py` what each card's frames cover. It takes 11 pixels
on the VGA and the CGA (21 with no margin), all at x 239 to 241, lines 262 to
268 - the left rail where it passes over the upper stand-up on the feed wall -
and none on the Hercules, where a rail over a wall is already the wall's (the
card draws walls solid, over everything). Nearly all of the layer is over
open floor: the trim is a guard, not a saving.

THE CHECK (`ffcover.verify`, every run). The table is painted a second time
without those strokes (`ehart.build(L, no_over=True)`: every other map is
asserted unchanged) and reduced the same way; a plate pixel that differs is one
the strokes wrote. Asserted: every VGA cover pixel is one; no pixel that is at
least half stroke is missing; no cover pixel is a label, ink or an outline;
and at 60,000 centres and frames drawn at random a card the ball lies on the
same pixels of the trimmed layer as of the untrimmed. Of the VGA's 2,114,
1,952 are in the violet ramp; 162 are thin wire that the 64 colours render
blue-grey (wall 63, hull 53, space 45, magenta 1) - the wire as the plate has it.

A PROP'S POSE CAN DIFFER FROM THE PLATE UNDER A COVER BIT: `spinner0` (7
pixels; 18 on the Hercules) and `scoop0` (17 on the CGA, 28 on the Hercules),
where the wire passes over them. There the POSE's pixel is what stays - the
engine's two ways and the page all leave what is on the screen, not the bare
plate. No flipper pose and no place of the moon lies on a cover bit
(`build_web.py` asserts it).

### Change 3 - `ehart.py` (the plates are byte for byte what they were)

- `Canvas.over` (master resolution) and `paint(..., over=)`: a stroke painted
  with `over=True`, or with the share of it that is cover, puts its coverage
  there; every stroke painted after it takes its own away. `Canvas.no_over` /
  `build(L, no_over=True)` paints the table without those strokes.
- `RAMP_LIFT = 16`, `RAMP_LAND = 16`, `ramp_lift(L, s)`; `COVER_T = 0.5`;
  `cover_layers(cv)` -> the three footprints, untrimmed.
- `herc_rs`, `herc_big`, `herc_walls` are `hercules()`'s own three steps,
  lifted out so that `cover_layers` uses the same ones.
- `art/PALETTE.md` lists the four new files; nothing else in `art/` moved.

### Change 4 - Where the level changes, against the art (nothing in the model was changed)

| change | where the model makes it | where the eye expects it | seen? |
|---|---|---|---|
| floor to ramp (`EV_RAMP_IN`) | the centre 6.2 before to 4.8 past the mouth's point, the median 3.3 before - the sill is 3 before (75 changes, step by step) | at the sill | no |
| ramp to floor, rolling back (`EV_RAMP_BACK`) | the centre still 0 to 9 units UP the ramp from the mouth's point, the median 1.7 (56) - 3 to 12 units before it is back over the sill | at the sill | no |
| ramp to floor, off the wire (`EV_RAMP_DONE`) | the centre within 3 units of the wire's last point (19) | at the wire's end | no |

None is seen BECAUSE the layer stops 16 units short of each end: a ball that
is changing level cannot reach a cover pixel. `web_check.js` counts it: 166
changes of level between two frames in its autoplays, the ball on the layer
in the floor frame next to the change at none. With the layer run to both
ends (measured, step by step over twelve autoplayed games): every one of the
19 balls the wire set down was at once under the wire's last stretch, 20 of
its 168 pixels cut at the median and 24 at most; and 6 of 131 changes at the
mouth showed, up to 14 pixels.

What is left is not occlusion: a ball rolling back is on the floor - floor
gravity, the flippers and the moon live again - up to 12 units (10 lines)
before it has re-crossed the sill. To move it, `ball_step` would give the
ball back to the floor only below the sill (`RAMP_IN`'s lower 2 units, or a
test on the mouth's own axis). Not done: the model is not this entry's.

### Change 5 - The page (`build_web.py`, `ffui.js`, `web_check.js`)

- **Data**: `DATA.over` is GONE; `DATA.cover` is `art/eh-cover-vga.png` packed
  8 pixels a byte (600 rows of 40). `build_web.ramp_over()` is gone with it.
- The page HAD a layer of its own and drew a floor ball under it: 2,972 pixels
  made by thresholding the rail's and the wires' distance fields, not from
  what was painted. 936 of them are not in the new layer: 786 are fringe (of
  the 936, 594 are floor colours on the plate - a dark edge cut into the ball
  beside each rail), 95 are the rails' first 16 units and 55 the wire's last
  (so every wire drop showed), and one is a label. It had no hoops: 78 of the
  new layer's pixels were not in it. There is one layer now, the engine's.
- `G.drawBall(x, y, frame, floor)` (the fourth argument was `under`; the same
  meaning) returns what it drew, kept in `G.lastBall` for the check. The
  locked probes beside the hole are drawn as floor balls (no cover is near).
- **`web_check.js`, new, on every frame of its three autoplays** (the third,
  the model's own autoplayer, now draws its frames): with the ball on the
  floor no pixel of the layer anywhere in the view shows a ball's colour and
  every other pixel of its frame shows the ball; on the ramp every pixel of its
  frame does. 117,054 floor frames, 4,437 on the ramp; the floor ball lay on
  the layer on 6,308 (5.4%), 37 pixels at most. Both ways of breaking it were
  tried and both fail the check: a page that ignores the layer, and one that
  applies it on the ramp.

## 2026-12-22 - sixteen launches, one ball save a ball, the ramp's two joins, and a ball that hung (THE MODEL CHANGED in three places; the art and `map1` are REBUILT; an engine must port three things)

After the owner played the four-notch plunger ("Surprisingly to me, this is
fine... could we pick, at each position depending how far you are into that
position, from a list of exact launch speeds that result in the same upper
lane being picked, but slightly different paths"), asked for the entrance's
last two joins to be smoothed, and ruled on the ball save. Pictures:
`ramp-joins-{vga,cga,herc}.png` and `ramp-joins-close.png` (before and
after), `check-n-plunger-{140,120,100}.png` (the sixteen flights a rate).

### Change 1 - The model: the plunger has four PLACES a notch (`ffsim.py`, `ffsim.js`)

- **Constants.** GONE: `PL_V0` `PL_V1` `PL_V2` `PL_V3`. NEW: `PL_SUB` (the
  steps of pull in a place, `tim(10)`) and `PL_V` (sixteen speeds, in the
  order of the pull). CHANGED: `PL_STEP` is `4 * PL_SUB` and `PL_MAX` is
  `16 * PL_SUB` - the same at 140 steps a second, NOT at 120 and 100.

  | steps a second | `PL_SUB` | `PL_STEP` | `PL_MAX` | `PL_V[0..15]` |
  |---|---|---|---|---|
  | 140 (VGA) | 10 | 40 | 160 | 1188 1200 1233 1237, 1260 1265 1267 1276, 1278 1302 1305 1316, 1322 1336 1494 1567 |
  | 120 (CGA) | 9 | 36 (was 34) | 144 (was 136) | 1335 1340 1381 1382, 1384 1399 1411 1428, 1429 1430 1445 1464, 1482 1484 1733 1823 |
  | 100 (Hercules) | 7 | 28 (was 29) | 112 (was 116) | 1686 1702 1703 1719, 1737 1753 1769 1770, 1791 1826 1841 1855, 1869 1897 2149 2169 |
  | 70 (the page's trial) | 5 | 20 | 80 | 2484 2490 2524 2549, 2563 2593 2595 2607, 2627 2649 2745 2749, 2800 2890 2978 2991 |

  They are `ffsim.PL_FOUND`, by rate (105, `rate_study.py`'s, is there too);
  a rate that is not in it gets 140's scaled like a speed, unchecked.
- **Logic, in `ball_step`'s `PLUNGER` branch, where the key is let go with a
  charge.** Was:

      n = (charge - 1) // PL_STEP
      x = plunger.x;  y = plunger.rest_y - 512;  vx = 0
      vy = -(PL_V0, PL_V1, PL_V2 or PL_V3 by n)
      charge = 0;  emit(EV_PLUNGE)

  Is:

      i = (charge - 1) // PL_SUB                  # 0..15
      x = plunger.x;  y = plunger.rest_y - 512;  vx = 0
      vy = -PL_V[i]
      charge = 0;  emit(EV_PLUNGE)

  The NOTCH is `i >> 2` (where the ball goes: 0 the right top lane, 1 the
  middle, 2 the left, 3 round the arch and down the left orbit lane) and the
  PLACE is `i & 3` (which way it gets there). Charging, the test for the
  release, `PL_REST` and `EV_PLUNGE`'s argument are as they were.
- **What was looked for, and what was found.** Every speed from just enough
  to leave the lane up to `VMAX` was flown (469 at 140 a second), and a
  launch is FIT for a notch when it goes to that notch's place and: the ball
  goes DOWN through the lane it enters within 286 ms of entering it (not a
  near miss that hangs in the mouth or pops back out), and it is there
  within 1.36 s of the plunger's gate shutting (1.86 s to line 200 of the
  orbit lane: no rattling about first). 116 of the 469 are fit at 140. Of
  those, four a notch were chosen so that every two of a notch are DIFFERENT
  PATHS - one of them goes somewhere the other never comes within 8 units of
  (`checks.paths_apart`; a ball is 16 across) - and as far apart as can be
  had with the speeds still RISING ACROSS THE WHOLE PULL. That was possible
  at every rate: the sixteen speeds rise from the first place to the last,
  so a longer pull is never a softer launch, and the least distance between
  two paths of a notch is 11 units at 140, 13 at 120, 18 at 100, 19 at 70.
  Every notch at every rate has four places; none had to keep fewer.
- **The paths**, 140 steps a second (`checks.txt` (n) has all four rates;
  "in at" is where the ball enters the lane and which way it is moving,
  "apart" how far its path gets from the nearest other of its notch):

  | notch | place | pull, steps | speed | goes to | flight | comes in | touches | apart |
  |---|---|---|---|---|---|---|---|---|
  | 0 | 0 | 1-10 | 1188 | right lane | 2.97 s | x 192, moving left | 5 | 17.5 |
  | 0 | 1 | 11-20 | 1200 | right lane | 2.71 s | x 184, moving right | 3 | 17.5 |
  | 0 | 2 | 21-30 | 1233 | right lane | 2.73 s | x 188, moving right | 2 | 14.2 |
  | 0 | 3 | 31-40 | 1237 | right lane | 2.71 s | x 185, moving right | 2 | 14.2 |
  | 1 | 0 | 41-50 | 1260 | middle lane | 2.54 s | x 152, moving right | 1 | 14.4 |
  | 1 | 1 | 51-60 | 1265 | middle lane | 2.43 s | x 154, moving right | 3 | 21.4 |
  | 1 | 2 | 61-70 | 1267 | middle lane | 2.58 s | x 152, moving right | 3 | 14.4 |
  | 1 | 3 | 71-80 | 1276 | middle lane | 2.51 s | x 152, moving right | 6 | 21.4 |
  | 2 | 0 | 81-90 | 1278 | left lane | 2.21 s | x 106, moving right | 2 | 11.0 |
  | 2 | 1 | 91-100 | 1302 | left lane | 1.94 s | x 108, moving right | 3 | 14.2 |
  | 2 | 2 | 101-110 | 1305 | left lane | 2.45 s | x 109, moving right | 5 | 11.0 |
  | 2 | 3 | 111-120 | 1316 | left lane | 2.05 s | x 113, moving right | 3 | 11.1 |
  | 3 | 0 | 121-130 | 1322 | left orbit | 2.56 s | 3.1 units a step at line 200 | 2 | 17.5 |
  | 3 | 1 | 131-140 | 1336 | left orbit | 2.55 s | 2.6 | 7 | 17.5 |
  | 3 | 2 | 141-150 | 1494 | left orbit | 2.59 s | 1.8 | 8 | 17.7 |
  | 3 | 3 | 151-160, and held | 1567 | left orbit | 2.54 s | 1.8 | 11 | 17.6 |

  (About 1.4 s of every flight is the climb up the plunger lane.)
- **`checks.py` (n) is now, at 140, 120, 100 and 70 steps a second:** every
  charge from 1 to `PL_MAX + 8` launched from two beginnings (the key down
  from the serve; the key down with the ball at rest), and HARD: each goes
  to its notch's place; every charge of a place makes that place's one
  flight; the flight is the same from both beginnings; each of the sixteen
  is fit as above; two different speeds of a notch are different paths; a
  notch's speeds rise. One thing it found and reports: at 100 and 70 steps
  a second a key held from the serve and let go after exactly 7 (or 3)
  steps launches 2 (or 3) steps late - the served ball is still dropping
  onto the plunger, too fast for the release test - and flies the same
  flight.
- **Looking again** (after any change to the walls above line 150, or to a
  constant the flight meets): `python3 sim/checks.py --plunger [RATE ...]`
  (all five rates, 25 seconds) prints the candidates, the sixteen it chose
  and the lines for `ffsim.PL_FOUND`; paste them, and run `checks.py`.
  `plunger_find`'s comment is the rule it chooses by; `PL_LANE_T`,
  `PL_TOP_T`, `PL_ORBIT_T` and `PL_APART` at the head of that section are
  what "fit" and "different" mean.
- The page's aim, the plunger's poses and the brass marks are as they were:
  all are by the NOTCH, and `(2 * charge + PL_STEP - 1) / PL_STEP` still
  gives poses 1 to 8.

### Change 2 - The model: ONE BALL SAVE A BALL (the owner's rule)

"Lets limit it to once per 'real ball' - aka, if a ball was spawned from a
ball save itself, then it doesn't get a ball save. Otherwise, it does."

- **New state word `saved`** (0 at `reset`): 1 while the ball in play was
  served by a ball save. It is not in the snapshot.
- **Logic, in `rules`.** At `EV_LAUNCH`, was `save_t = SAVE_T`; is

      save_t = 0 if saved else SAVE_T

  At `EV_DRAIN`, the saved branch was `emit(EV_SAVED)`; is

      save_t = 0;  saved = 1;  emit(EV_SAVED)

  and the other branch (the ball ends) begins `saved = 0`. At `EV_HOLE` with
  a lock lit, beside `hole_serve = 1`: `saved = 0` (the ball served after a
  lock is a new one, and has its save). `skill_t` is set at every launch as
  before.
- **What the old rule gave away**: every launch began a save, so a ball
  plunged for the skill shot and left alone - which drained in 4.4 to 9.4
  seconds from ten of the twelve launches there were - was served again
  without end: 46,630 points a minute at 140 steps a second with no flipper
  touched (57 skill shots in ten minutes), 60,290 at 120 from the first
  notch. `checks.py`'s autoplayer, flipping, scores about 19,400 a minute.
- **`checks.py` (o), new and HARD**: 48 hands-off games (each of the 16
  places, three rates) all end, the longest 81 s, each ball saved once at
  most; plunging for the wanted lane and draining ends the game in a minute
  with 4 to 6 skill shots; a launch that falls back to the plunger starts
  no save and spends none; a saved ball is launched with `save_t` 0; the
  ball after a lock with `SAVE_T`; `save_t` stands still through a hold.
- `RULES.md` has the rule in words. The page's words for a saved ball (BALL
  SAVED / PLUNGE AGAIN) are as they were; the SHOOT AGAIN lamp, which is
  `save_t != 0`, is now dark for the whole of a saved ball.

### Change 3 - The model: a step with no way out is a head-on hit

- **Logic, at the very end of `move`** (the new place is solid, leaving
  along the new velocity is solid, and `PUSH_MAX` pushes along the normal
  found nothing free: the ball stays where the step began). It only stayed.
  Now, after the push loop:

      vx = -shr(vx, 1);  vy = -shr(vy, 1)
      if hd >= 0 and drops & (1 << hd):  drops &= ~(1 << hd);  emit(EV_DROP, hd)

  (`hd` is `hitdrop` as read after the step's first lookup, as elsewhere in
  `move`.)
- **Why**: the ramp's new cells sent `checks.py`'s 34th game another way,
  and at its step 39,092 the ball flew left at 4.2 units a step into the
  gap of a fallen HORIZON target. The cell it met belonged to the target
  below and faced UP: the ball was not moving into it, so nothing bounced;
  the way on was solid, the push went into the target above; and the step
  after was the same step. It hung there, with its speed, for good - a
  nudge does not free it. `map0` is as it was, so this was always there:
  12 other such steps in 2,400,000 cleared themselves inside a third of a
  second. STUCK is 0 again over the 40 games.

### Change 4 - The ramp's two joins (art AND collision: `map1` changed again, `map0`, `regions` and `eh.table.json` did not)

- **Each rail is ONE CURVE through the mouth** (`ehart.ramp_rail_lines`,
  new): the layout's figures give a polygon a side - on each leg of the
  ramp a straight piece standing off the centre line by the ramp's half
  width plus the flare still open there - and the polygon is made a curve:
  two bends closer than 16 units that turn the same way become one; a bend
  that points into the channel between bends that turn the other way is
  taken out; what is left is rounded, a parabola over 0.45 of the shorter
  leg beside it. `ramp_mouth` is as it was, `(34, 20, 116, 66)`; the bend at
  each post stays a corner under its post.
- **What the two marks were.** A rail was a level line of `ramp_frame`'s
  `t`, and that frame is the NEAREST point of the centre line: inside each
  bend of the ramp it jumps. So the left rail (inside both bends) turned 10
  degrees AND stepped 1.4 units sideways at the first bend, again at the
  second, and turned 15 more where its guide closed. The right rail (outside
  the bends) leaned in over the first bend and jogged 14 degrees back out
  where its guide closed, 12 units on. Now the left rail turns one way all
  the way up, 34 degrees off the ramp's line to along it; the right rail is
  a straight line from its post to the top of the second bend - the line its
  first 53 units always were - and turns 5 degrees into the rail there.
- **Collision** (`ehcollide.py`): the funnel is the space between those two
  curves, the ball's centre 8.5 units clear of either (what the old rule
  left, measured square to a guide), growing to the channel's own 9 by the
  place the curves hand over to the ramp's plain rails (`s_hand`, 167 units
  up). 1,109 of `map1`'s 48,000 bytes differ: 21 cells that were solid are
  free, NONE that was free is solid, and 1,088 solid cells have another
  normal (the field behind the walls is a true distance now). `ramp.*`,
  `RAMP_IN` and every other blob are byte for byte what they were.
- **The shots** (`checks.txt`): the ramp's window from a cradle is 71 ms on
  all three cradles, as before; over every flip a player could make, the
  ramp is made by 15.5% (13.5%), median window 36 ms (29); the orbits and
  the hole as they were. Autoplay: ramp complete 212 of 668 entered.
- **Art**: the plates differ in 816 VGA pixels - 493 at the mouth, and 323
  stars and status lights elsewhere (they are scattered over the space that
  shows, and that set changed again). So strips with a star in them differ
  with no change to the prop: the bumpers and their flashes, the moon,
  stand-up 1, the jackpot lamp on Hercules. `props.json` is unchanged.
  `eh-vga-edge.png` (the other layout) is redrawn with the same rule.

### Change 5 - The page, its checks and the help

- **`attract_help_check.js`: the robot's game did not end** after the two
  rounds before this were merged. Neither a ball save nor the plunger: the
  model is exact and that robot is a rule (flip at whatever comes down), so
  its game is one fixed game, and with the notches that game kept ball 1 for
  30 minutes and ball 3 for over seven hours without a drain. Each tree
  passed alone because its one game happened to be a short one. The game
  that has to END is now played by a robot that TIRES: 2,100 frames at the
  flippers, then plunging only, and (one save a ball) the game is over
  within seconds. The help's check, which needs a ball in flight, a hold and
  later play, starts another game when one ends early, with another pull at
  every serve. What the check proves is what it proved.
- **Help** (`ffhelp.py`, `help.json`, `HELP.md`'s figures): page 2 is
  rewritten for the plunger as it is - a second picture, the plunger and its
  brass marks; the four pulls and where each sends the ball; the display
  showing the wanted lane and the aim; and "a ball lost in its first 10
  seconds comes back, once for each ball". Page 3's box is the ramp's whole
  sill from post to post (it was 24 pixels round the centre line's foot,
  half inside the funnel). The chunk is 4,440 bytes (3,256 packed).
- `make_trace.py`'s seed is 15: its game has a ball saved and the ball it
  serves lost, and a head-on step (9,522).
- `DISPLAY-SKILL.md`: a notch is 300 and 280 ms at 120 and 100 steps a
  second (283 and 290); the place is not shown.

### Checked

`checks.py` ALL HARD CHECKS PASS, with (n) as above and the new (o);
`trace_check.js` identical over 60,000 steps (960,000 values, 922 events of
33 kinds); `props.py`'s assertions hold; `ffhelp.py --render` accepts every
page; `web_check.js` exits 0 with attract and help in it (47 staged pulls
each to the lane its aim showed: every place); the built page loads in
Chromium with no console message, a pull shows its aim, a ball is plunged.
Looked at: the entrance before and after on all three cards and at x8, the
other layout's entrance, the sixteen flights at 140 and at 120 steps a
second, help pages 2 and 3 on all three cards. Not checked: any of it on the
engine or on a real card; the sixteen flights at 100 and 70 by eye; how the
places feel to a hand.

## 2026-12-22 - the fifth play test: the plunger is four notches, the skill shot's page, the upper display 8 pixels left, the ramp's mouth (THE MODEL CHANGED; the art is REBUILT; an engine must port five things)

The owner's list after playing the engine on VGA. Pictures, before and after:
`fifth-plunger-pull.png`, `fifth-plunger-strips.png`, `fifth-skill-page.png`,
`fifth-skill-frame.png`, `fifth-display-{vga,cga,herc}.png`,
`fifth-ramp-{vga,cga,herc}.png`.

### Change 1 - The model: the plunger (`ffsim.py`, `ffsim.js`; the step trace is NEW)

- **Constants.** GONE: `PL_K`. CHANGED MEANING: `PL_V0` (was the launch's
  base speed; now the first notch's speed). NEW: `PL_STEP`, `PL_V1`, `PL_V2`,
  `PL_V3`. `PL_MAX` is now `4 * PL_STEP`. `PL_REST` is as it was.

  | steps a second | `PL_STEP` | `PL_MAX` | `PL_V0` | `PL_V1` | `PL_V2` | `PL_V3` |
  |---|---|---|---|---|---|---|
  | 140 (VGA) | 40 | 160 | 1199 | 1206 | 1251 | 1340 |
  | 120 (CGA) | 34 | 136 | 1392 | 1399 | 1402 | 1480 |
  | 100 (Hercules) | 29 | 116 | 1722 | 1768 | 1827 | 1877 |
  | 70 (the page's trial) | 20 | 80 | 2516 | 2557 | 2667 | 2782 |

  (Before: `PL_MAX` 140, `PL_V0` 940, `PL_K` 4 at 140 a second.) `PL_STEP`
  is `tim(40)`; the four speeds are NOT scaled from one rate to the next:
  they are a table by rate, `ffsim.PL_FOUND`, and a rate that is not in it
  gets 140's scaled like a speed, unchecked.
- **Logic, in `ball_step`'s `PLUNGER` branch, where the key is let go with a
  charge** (the test for it, the charging and the event are as they were).
  Was:

      vy = -(PL_V0 + charge * PL_K);  vx = 0;  charge = 0;  emit(EV_PLUNGE)

  Is:

      n = (charge - 1) // PL_STEP                 # 0..3, the notch
      x = plunger.x
      y = plunger.rest_y - 512                    # where serve() puts the ball
      vx = 0
      vy = -(PL_V0, PL_V1, PL_V2 or PL_V3 by n)
      charge = 0;  emit(EV_PLUNGE)

  `EV_PLUNGE`'s argument is still 0. Nothing else in the model moved: no
  state word, event, region or material; the snapshot is the same 16 integers.
- **Why notches, and why the speeds are found.** What a launched ball does
  round the arch and among the lane guides turns on 1/256 of a unit a step:
  mapped a speed at a time, the first lane it enters changes with every
  second speed. No slope of speeds gives a lane a run of pulls, and no shape
  tried for the guides (thinner, lower, both) gave one of more than ten
  speeds. So a pull is four notches, each ONE launch from ONE place - which
  makes each flight the same every time, the model being exact - and each
  notch's speed is one that was looked for: notch 0 the right top lane, 1 the
  middle, 2 the left, 3 round the arch and down the left orbit lane.
  **They are found, not designed: a change to the walls above line 150 means
  looking again** (`python3 checks.py --plunger [RATE ...]` prints what every
  speed does), and `checks.py` (n) fails until they are right.
- **Windows** (`checks.txt` (n), every length of pull at each rate): a notch
  is 286 ms at 140 steps a second, 283 at 120, 290 at 100. No pull falls
  back: the first notch already reaches the lanes. A launch too weak for the
  lane (tried at two thirds of notch 0's speed) still comes back to the
  plunger and can be plunged again.
- `make_trace.py`'s seed is 11 (was 7, whose game now ends at step 32,877).
  `checks.py`'s autoplayer pulls for 8 to `PL_MAX + 8` steps (was 30 to 140).

### Change 2 - The plunger's poses (`props.py`, `art/props/plunger-*.png`, `props.json`)

- **Nine poses** (were three): `rest`, `pull1` .. `pull8`, the cap drawn
  back 2 lines a pose, 16 lines at the full pull (was 8). A pose is the
  plate with the cap lower: floor where it stood, the cap, and under it the
  spring as the plate has it - the coils left stand still and the cap
  swallows them from the top. Nothing below the cap's lowest place is
  redrawn.
- **The record**: box 296, 554, 24 x 24 (was 296, 554, 24 x 30); Hercules
  592, 864, 48 x 38. What a pose changes is 16 pixels from x = 300 by 24
  lines. NEW FIELD `ball_dy`, a number a pose (0, 2, .. 16): lines the BALL
  is drawn below the model's place while that pose shows and the ball lies
  on the plunger. `state` is the new rule (item 5 below).
- **Bytes, with the box cut to what a pose changes** (as `tools/fftable.py
  sprites` cuts it), nine poses: VGA 3,456 (was 2,160), CGA 828 (was 522),
  Hercules 1,296 (was 648). Every second pose (rest, 2, 4, 6, 8 - one a
  notch, 4 lines a step): 1,920 / 460 / 720. Rest, 4 and 8: 1,152 / 276 /
  432.
- **The Hercules's poses were wrong and nobody had looked**: the cap stood
  still in all three, with dither sliding under it (that card draws walls
  from the canvas's wall map, which the old poses did not touch). The cap
  moves in each pose's own wall map now.
- **Art**: the cap is 14 pixels wide (was 18), so that cap, rod and spring
  lie in x 300 to 313; three brass marks each side of the lane (x 297-298
  and 316-317, lines 560, 564 and 568) stand where the cap's top edge is as
  the pull goes from one notch to the next.

### Change 3 - The upper display is at x = 80 (was 88)

- `ehlayout.py displays["G1 scanner"]` is `(80, 158, 208, 206)`;
  `eh.table.json displays[0]` follows. Lines unchanged; the lower display
  unchanged (88, 448). 80 is on the 8-pixel grid; Hercules x 160.
- At 88 the frame stood 4.8 units into the ramp's left rail at its top right
  corner. At 80 it clears that rail by 1.9 and the wire rail on its left by
  2.6. At 72 - the owner's first figure, 16 pixels - it would stand 3.7 into
  the wire rail; the mock-up's 32 pixels are 8 of the table's (the capture is
  x4).
- The frames are painted BEFORE the ramp now (`ehart.build`, 5b): whatever
  the ramp or its shadow reaches, it passes over.
- The two side bays, their trusses and pipes follow the display (they are
  laid out from its box). **The starfield's twinkling stars and the lower
  table's status lights are drawn afresh all over the table**: they are
  chosen at random from the space that shows, and that set changed. So lamp
  and prop strips that have a star in them differ too (moons, bumpers, a
  slingshot), with no change to the prop.
- **Engine**: `tools/fftable.py DISPLAYS` is `[(88, 158), (88, 448)]`; it
  becomes `[(80, 158), (88, 448)]`. Nothing in `CLIPS-RULE.md` or
  `CAMERA.md` reads a display's x.

### Change 4 - The ramp's mouth (art AND collision: `map1` changed, `map0` and `regions` did not)

- **`ramp_mouth` is `(34, 20, 116, 66)`** (was `(34, 20, 92)`): left, right,
  the left guide's length, the right guide's. And the funnel is laid out IN
  THE RAMP'S OWN COORDINATES (`ehart.ramp_frame`: s along the centre line
  from the mouth, t across it), not along the first leg's straight line: a
  guide follows the ramp round its bends and ends ON the rail it turns into.
  Before, both guides ran straight for 92 units while the ramp bent left
  under them, and ended 7 pixels to the right of the rails - the right-hand
  one over the orbit lane's guide. That was the disconnect.
- New helpers in `ehart.py`: `pline_stn`, `ramp_frame`, `mouth_open`,
  `ramp_rails` (one field for both rails, mouth to wire), `RAMP_BACK`;
  `ramp_mouth()` returns four numbers. `ehcollide.py` and `build_web.py
  ramp_over` use them: one geometry, three users. A layout may carry
  `ramp_flare` (two exponents, default 1, 1: a curved flare); it is not
  used - a trumpet loses the early flips.
- **Art**: no second pair of rods and no posts where they stopped - each of
  the ramp's rails runs on down and opens to its guide; a post ends each
  guide at the mouth only. The bed runs down to the mouth as a clear apron
  (a weave of the bed's colour, thinner toward the mouth: what lies under
  it shows). The sill is the ramp's violet, not brass or steel.
- **Collision**: 741 of `map1`'s 48,000 bytes differ. `ramp.mx my dx dy` and
  the `RAMP_IN` region are as they were, so a ball goes up from the same
  places.
- **The lengths were chosen by the ramp's window from a cradle**, which a
  guide's angle decides: 92 / 50 (the first try, same angles as before)
  gave 43 ms and failed the hard check; lengths of 116 to 140 on the left
  with 58 to 72 on the right all give 71 ms, as before the change. 116 is
  the shortest of those: longer, and the left guide lies over the upper
  stand-up's lamp.
- `checks.txt`: ramp 71 ms (71 before), HORIZON from the upper flipper 164
  (171: more of its shots now enter the ramp, 4.0% of flips against 1.7%);
  the orbits, the hole and everything on level 0 as they were. Autoplay:
  ramp complete 236 of 708 entered (191 of 757).

### Change 5 - Rules of the page, for the engine to port

- **`DISPLAY-SKILL.md` (new)**: the skill shot's page - PLUNGE FOR and the
  three top lanes on the display while the ball lies on the plunger, the
  wanted lane filled and pulsing with its lamp, a ball in the lane the
  plunger's pull is aimed at. Its dots, its blink, when it is up, what it
  costs to draw and what the engine lacks.
- **`CLIPS-RULE.md` 4b (new)**: a plunger being drawn ends a clip.
- **Messages**: none shows or waits while the page is up.
- **The plunge's words while the ball climbs the lane**: SKILL SHOT /
  BLINKING LANE (were PLUNGE FOR THE / BLINKING LANE).
- **The plunger's pose** (`ffui.js propPose`, `plungerPull`; FLIPPER-SPEC's
  `FFJK_PLUNGE`, "the charge in thirds"): with the ball in the plunger lane
  and a charge, `(2 * charge + PL_STEP - 1) / PL_STEP`, 1 to 8. Let go, the
  cap is seen on its way back: for the 4 steps after `EV_PLUNGE` the pose
  the pull had reached, halved; for the next 4, quartered; then rest. (It
  cut to rest.)
- **The ball rides the cap** (`ffui.js ballDy`): drawn `ball_dy[pose]` lines
  lower while the plunger is drawn and the ball is at rest on it. The
  model's ball does not move; the camera reads the model's.

### Change 6 - The camera: NOT changed

The engine met a gap in `CAMERA.md` (step 8 drops step 6's move for a ball
creeping up at the view's top inside `TURN` of a move down: 2 of 5,391
images, 3 to 4 lines). The owner's word on it: "least important... if the
ball is going at the max speed and we lose it a frame or two (and then catch
back up) that is probably ok." The rule and `CAMERA.md` are as they were.

- `web_check.js` no longer fails on one frame out of the view: it counts
  them over three kinds of play (135,000 frames, the model's own autoplayer
  from `trace.json` among them), reports the longest run, and fails over 3
  frames together. **It met none.**
- It also stages the gap, for the record: a ball 9 lines from the view's top
  rising at 3 lines a frame, the frame after the view moved down, is out for
  8 frames and 12 lines; at 4 lines a frame, 10 frames and 23 lines. So the
  gap is not bounded at a frame or two where it does occur.
- A fix that was NOT made: in step 8, keep a move that step 6 made when the
  ball is within 4 lines of that edge. It changes no frame of the 135,000.
- `web_check.js` fails on a reversal of the DEAD ZONE camera only; the other
  four are reported (GOAL + LOCK reverses twice in its 20,000 frames now
  that the play is other play).

### Checked

`checks.py` ALL HARD CHECKS PASS, with the new block (n); `trace_check.js`
identical over 60,000 steps (960,000 values, 992 events); `props.py`'s
assertions hold; `web_check.js` exits 0: the page read back on every frame
it is up, 47 staged pulls each to the lane its aim showed, the plunger's
nine poses and its way back as drawn against the record, every clip to its
last frame. Looked at: the three cards' plates round the display and the
mouth, the plunger's nine poses on each card, the page at the display's
size. Not checked: any of it on the engine or on a real card; the page's
keys by hand.

## 2026-12-22 - attract mode and the help screens (two things for the engine to build; the model did not change)

The owner's two asks. `ffsim.py`, `ffsim.js`, `ehart.py`, `ehlayout.py`, the
plates, the strips, `props.json`, `eh.table.json` and `eh.table.bin` are as
they were; `checks.txt` is unchanged.

**New files.**

- `ATTRACT.md` - the rule, for the engine: when attract runs, each image's
  order (camera, lamps, display), how a game begins from it, the lamp show's
  bytes, Event Horizon's eleven groups, what it costs on each card and which
  groups a short card drops first.
- `ffattract.py` -> `attract.json` - the table's lamp show and display
  pages as data, from `props.json`'s lamp ids (a group's sequence is sorted
  by where its lamps are now). `chunk.b64` is the 237 bytes the engine gets.
- `HELP.md` - the help format byte for byte, the grid and colours on each
  card, the keys, what the engine has to add.
- `ffhelp.py` -> `help.json` - Event Horizon's ten pages, from named
  features of the layout and the props (no pixel position is typed in).
  `chunk` is the 4,362 bytes the engine gets (3,173 packed). `--render`
  writes `../art/help/help-vga.png`, `help-cga.png`, `help-herc.png`: every
  page on each card, drawn from the decoded bytes.
- `ffattract.js`, `ffhelp.js` - the page's two halves, each a reader of its
  chunk; `attract_help_check.js` - their check, called by `web_check.js`.

**The page (`ffui.js`, at the places marked `AT/HP`).**

- It opens in attract and goes back to it five seconds after a game ends.
  Enter or Space starts a game; the view runs to the plunger first (the
  camera's own move for no ball in play) and the ball is served there.
- **H is help** (H was the 70-steps-a-second trial: that is **T** now).
  Left and right, or the flipper keys, turn the page; H or Esc shuts it.
- `Game.steps` takes no step in attract or under help; `frameTick` hands
  the image to attract; `lampStates`, `drawDisplays`, `objective`,
  `propPose`, `render` and `rollBall` each ask first. The palette's cycles
  run off the model's steps PLUS the images spent in attract and help
  (`idle`), so they keep turning. Under help Lights Out's dimming is lifted.
- A `Game` made without the page (`web_check.js`'s) is never in attract
  unless asked (`FFAttract.enter`, or `autoAttract`): the standing checks
  play as they did, and their output is line for line what it was.

**For the engine**, beside the two documents: attract and help both want a
second source for "what each lamp wants" beside the rules' (the show's
masks; a help page's fixed list). Help is the pause with another picture.
VGA has no 200 spare lines of VRAM for a help page today, and what is in
the lines after the table has to survive one (`HELP.md`, "What the engine
has to add, and what will be awkward", 1): not settled here.

**Checked.** `web_check.js` no exception, 0 lamp disagreements, 0
reversals, its first 45 lines identical to the run before; and its new
lines: attract over 3,370 images (every move 2 lines, every rest 18 images
at an end, each of 11 groups on its own beat, at most 4 lamps changed an
image, 15,048 drawn lamps as the show has them, no ball pixel); a game
begun from mid pan with no cut and attract come back to after it; the help
chunk's 2,851 letters none on a picture or off the grid; help opened three
times in a game and the game byte for byte what it was, and the same game
as a twin's thousands of frames on. `checks.py` ALL HARD CHECKS PASS with
`checks.txt` unchanged. A Chromium run of the built page: no console
message. flipper.html is 318,527 bytes, was 288,493. Not checked: anything
on an 8088; the Hercules and CGA help pages exist only as mock-ups.

## 2026-12-22 - the camera is DEAD ZONE, and a display is shown with its frame (an engine must port both)

The owner's two decisions after playing the five cameras.

- **The ordinary camera is DEAD ZONE** (`camMode` 1; the page starts on it;
  the other four stay, keys 1 to 5). `sim/CAMERA.md` is the rule, line for
  line. Two things were added to that mode so it can be the game's camera:
  - a ball faster than the camera's 16 lines a frame and within `EDGE` of
    the edge it is heading for is chased at `CHASE` (it left the picture on
    24 frames of 30,000 without);
  - with no ball in play the view goes at `CHASE` to put the place the
    ball is, or will next appear, inside the zone (it crept at 2 lines a
    frame, and was not at the plunger when a locked ball was served).
- **A display is shown with its frame and two lines more**: `CLIP_ART` = 6
  lines above and below the dots, in `clipTarget`'s "already in view" test
  and in its `lo` and `hi`. `CLIPS-RULE.md` carries it as `ART`, with the
  numbers that moved (the hole's view now stops at 152, not 158).
- Checked (`web_check.js`): ball out of the view on 0 frames, 0 reversals,
  0 cuts in 30,000; every staged clip to its last frame; at worst 6 game
  frames of the hole's clip, 7 of a wormhole's and 10 of a lock's with no
  display whole in view, all while the camera moves.

## 2026-12-22 - the page says which settings are in use

The owner asked, to choose between the cameras. Nothing in the model, the
table or the rules moved.

- A panel under the picture names the camera (its number of five, its name
  and one line on what it does), the physics rate, the draw rate, free look
  and the collision map, each with its key.
- `1` to `5` pick a camera by number (K still steps to the next); a
  camera's name in the panel can be clicked.
- A change is named over the picture for two seconds.
- Camera 4, GOAL + LOCK, is the one the engine ports and the page starts on.

## 2026-12-22 - the slingshots' starbursts, props at a serve, the clips in the page (art REBUILT; three rules for the engine to port; the model did not change)

`ffsim.py`, `ffsim.js`, `eh.table.json` and `eh.table.bin` are as they were.

**Art (an engine must rebuild from it).**

- **The slingshots' starbursts moved and shrank** (`ehart.py sling_star`,
  `star_mask`, `STAR_RAY`, `STAR_CLEAR`): from each triangle's centroid, 7.1
  from the long face with rays 9 long, to its incentre, 9.7 from every face,
  with rays 7.5 long. At rest no pixel of the bumper-gradient run is on the
  rubber or touches it (`props.py` asserts a pixel of floor between, both
  slingshots). All three plates changed, inside the two triangles only
  (VGA 205 + 215 pixels; CGA 66 + 77; Hercules 155 + 152).
- **`sling0`, `sling1`, pose `kick`**: one starburst, the plate's own pixels
  lit white; the band's bulge is the same shape, and what it drags outward
  is the plastic's floor (`props.py unstarred`). Before, the pose drew a
  larger starburst of its own AND the bulge dragged a copy of the plate's
  ray tips 3 pixels out. The boxes are as they were (40 x 29).
- **Every Hercules pose strip of a pixel prop changed** (`slingN`, `bumperN`,
  `spinnerN`, `plunger`, `kick`, `hole`, `scoopN`, `moonN`): `props.py
  master` wrote the palette's 0-255 into a master that is 0-1, so every
  pixel a pose changed came out WHITE on that card - a bulged band was a
  white lens beside the band at rest, a pulled plunger a white block, the
  moon a white disc, the spinner's five poses nearly one. Now the poses are
  dithered like the plate, and a band that bulges moves in the wall map too
  (`bulge_m`). Boxes and byte counts are as they were. `left_inlane-herc.png`
  differs by the plate under it. No CGA strip but the slingshots' changed.
- `ehcollide.render_plate`'s cache (`eh.plate.npz`) is now keyed on
  `ehart.py` as well as the layout: it served the old plate after the art
  changed.

**`props.json` (values; two additions to what a record can say).**

- **The jackpot lamp**: `light` is `["flash", 52, "EV_JACKPOT", "any",
  ["blink", "fast", ["want_jackpot", "nz", 0], null]]`. NEW SHAPE: a `flash`
  rule may carry a fifth element, the rule the lamp follows while it is not
  flashing, and its ARG may be `"any"`. 52 frames is a second and a half.
  The engine has this flash as its own (FLIPPER-SPEC 28); `tools/fftable.py
  prop_list` can now hold it to the record.
- **`spinnerN.state`**: "face while spin_v[N] is 0", then as before. **A
  rule for the engine's `FFJK_SPIN`**: the model keeps `spin_a` where the
  spinner stopped, through a drain and a serve, so a spinner stood edge-on
  or on its back from the start of a ball until next struck.

**The page (`ffui.js`).**

- **Clips**: the seven play on both displays, and the camera frames a
  display for one. `CLIPS-RULE.md` is the rule, for the engine to port; it
  lists what FLIPPER-SPEC 15 and 30 do differently.
- **`Game.forget()`**: everything kept as "the step it happened" is dropped
  in one place, by `restart()` and by `steps()` if the model's clock is ever
  behind the one last seen.
- **The Shift keys**: with both down, Windows sends no key-up for the first
  let go, and the page held that flipper up until the same Shift was pressed
  again. Keys are now held by code, and any key event that says no Shift is
  down drops both. Browser only.
- A message's three seconds do not run while a clip covers the display.
- `build_web.py pack()` keeps a chain of matches (the same format, read by
  the same `unlz`): flipper.html is 283,159 bytes with the clips in, was
  304,566 without them.

**Checked.** `checks.py` ALL HARD CHECKS PASS; `trace_check.js` identical
over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
reversals, and two new standing blocks: every prop, lamp and the moon AS
DRAWN against the records and the model's state over 90,000 frames with 3
games played out, 23 restarts and 127 serves (630,000 poses, 123,860 drawn
lamps; none wrong - and it goes red with the restart's fix taken out, or
the spinner's); and every clip, in that autoplay and staged from every
seventh camera line (199 captures). Not checked: the Hercules poses on a
Hercules, and the page's keys on a Windows keyboard (the lost key-up was
made with synthetic events in Chromium).

## 2026-12-22 - the holds are their clips' length, and the play clocks stop in a hold (the engine must port the second)

The owner's decision: a hold lasts as long as its clip.

- **`HOLE_HOLD` is `tim(420)`** (3.0 s: 420, 360, 300 steps at 140, 120, 100
  a second), was `tim(210)`. **`WORM_HOLD` is `tim(350)`** (2.5 s: 350, 300,
  250 steps), was `tim(100)`. Constants only: an engine that reads them from
  the table file follows.
- **`rules` no longer counts `mode_t`, `save_t` or `skill_t` down on a step
  whose state is `ST_HOLE` or `ST_WORM`** (the state as `rules` finds it,
  after the step's physics). `tilt_m` still counts. **This is a change of
  rule: an engine that ported `rules` before it will leave the trace** at
  the first hold inside a mode, a ball save or a skill shot.
- **The wormhole's clip is 30 frames (2.5 s), was 36**: `clips/ffclips.py`
  drops the first six frames of the tunnel; every frame kept is as it was.
  `blackhol` is 36 frames, 3.0 s, unchanged.
- **`ffui.js restart()` clears `evAt` and every prop's `at`.** A new game's
  step clock starts at 0, and an event time kept from the last game made
  "N steps since the event" negative, so a bumper's lamp stayed lit and a
  stand-up's dark until next struck. `web_check.js` reached a second game
  for the first time with the longer holds and reported it (16,383 lamp
  disagreements; 0 after). **An engine with a new-game key should look for
  the same.**
- Checked: `checks.py` ALL HARD CHECKS PASS (330 minutes of autoplay, stuck
  0, tunnel 0, escape 0; the shot windows are as they were, the autoplay's
  counts move because games run differently); `trace_check.js` identical
  over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
  reversals.

## 2026-12-22 - `FBOX_FIT` is ON (both sides carry it)

- **`FBOX_FIT` = 1** in `ffsim.py`'s constants, and so in the page and in the
  table file (`tools/fftable.py` writes the model's constants). The engine
  reads the constant and builds either box (FLIPPER-SPEC 25).
- **No result moved.** `checks.py` with it on writes a `checks.txt` that
  differs from the one before in the constants line and nowhere else;
  `trace_check.js` is identical over 60,000 steps; `web_check.js` has no
  exception and 0 lamp disagreements. On the engine the step trace matched
  over 60,000 steps a card on all three cards with the switch on both sides.
- `CAP_SCALE` stays 0 and `tools/fftable.py` still refuses a table with it on.

## 2026-12-22 - seventh pass, item 1: NEW EVENT `EV_JACKPOT` = 39 (the engine must port this)

- **`EV_JACKPOT` is event number 39**, added at the END: no existing number
  moved (`EV_BALL_END` is still 38; the event table is one entry longer).
- `rules`, in the `EV_HOLE` branch, emits it in two places and nowhere else:
  1. **`emit(EV_JACKPOT, 2)` immediately after `emit(EV_SINGULARITY)`** (the
     third lock: the 100,000).
  2. **`emit(EV_JACKPOT, 1)` right after `add += 10000`** in the
     `elif S.mode == 2` arm (Gravity Shift running, no lock lit, hole not
     open: the hole is that mode's jackpot).
- The argument is which: 1 the Gravity Shift hole, 2 the Singularity. Both
  are made with the ball held in the hole.
- Nothing else changed: no score, state word, position or velocity. The trace's
  16 snapshot integers are identical step for step; its event lists gain the
  new event where it fires.
- `apps/flipper/music/sfx.map` has the row `EV_JACKPOT 39 jackpot 0
  sting=sjackpot` (the effect's own priority, 6, is the top band).

## 2026-12-22 - eighth pass: props VALUES changed, the record's shape did not; the model did not change

- **`light` rules are now the page's lamp logic** (derived from `ffui.js`
  `lampStates()` and `objective()`, not from names) and the page draws its
  lamps from them; `web_check.js` runs both over 30,000 frames and fails on a
  disagreement. One blink rate (`"fast"`: 23 steps on, 23 off). The wanted
  lamps use derived names defined in `props.json` `derived_states` (`obj`,
  `want_lane`, `want_arrows`, `want_ramp`, `want_jackpot`, `want_bumpers`,
  `want_standups`, `want_lock`, `want_mode`, `hit_bumper_N`,
  `hit_standup_N`, `always`). The engine's overrides of FLIPPER-SPEC 16.3 are
  all in the records now.
- **The card plates show every lamp OFF** (`eh-cga-plate.png`,
  `eh-herc-plate.png`), and pose 0 of every record equals the plate on every
  card: `props.py` asserts it a record a card.
- **Two lamps moved (art only; no collision, region or trigger moved)**: the
  ramp arrow is 50 units down the ramp's axis and 14 pixels left (box 192..216 x 373..391), clear of the upper flipper's
  sweep; shoot-again is below the lower flippers, radius 5 (box 136..160 x 577..589). `props.py`
  asserts neither meets a flipper's swept box and lists what still does.
- `scoopN.state` names the model's own test (region FOOT_L/R and vy > 0); no
  event is proposed.
- Poses redrawn: `hole` open (a white ring inside a dark one), `moonN` hit
  (dark disc, white rim). `bumperN-vga.png` and `scoopN-vga.png` are no longer
  written (`vga` is "lamp" / "none").
- Page only: stand-up lamps are dark (not flickering) while just hit, and the
  inlane flash is 52 steps (13 frames), to match the records.

## 2026-12-22 - seventh pass, item 3: `art/props/` CHANGED SHAPE (an engine reading props.json must follow)

- **Lamp records: `events` and `blink` are gone; `light` replaces them**, a
  rule the engine can carry: `["steady", TEST]`, `["blink", "slow"|"fast",
  TEST, ELSE]` (slow 12 frames on / 12 off, fast 6 / 6; ELSE a TEST or null)
  or `["flash", FRAMES, EVENT, ARG]`. A TEST is `[state word of ffsim.Sim,
  "ge"|"eq"|"bit"|"nz"|"z", value]`. Three derived names are defined in
  `props.json`'s `derived_states`.
- **`bumperN`: `vga` is now `"lamp"`** with `lamp` naming its flash lamp
  record; there is no `bumperN-vga.png` any more. Its struck pose is a whole
  lit cap. **`scoopN`: `vga` is `"none"`** (CGA and Hercules only).
- `slingN`: box is 40 x 29 (was 32 x 29): the kick pose lights the starburst.
- `spinnerN`: five poses `face, threeq, edge, back, blur` (were four).
- `plunger`: three poses `rest, half, full` (were two).
- `moonN`: three poses `away, here, hit`.
- New records: `kick` (the kickback's chevron: `armed, fired`, on
  `EV_KICKBACK`) and `hole` (`shut, open`, with a `light` rule).
- Every `-cga.png` / `-herc.png` strip has empty display glass behind it now,
  like the plates.

## 2026-12-22 - seventh pass, items 2 and 4

- **Three new constants, all inert**: `FBOX_FIT` 0, `FBOX_PAD` 5632,
  `CAP_SCALE` 0. With the two switches at 0 the model is the one ported: the
  trace's snapshots are identical. They are the cheaper-strike proposals of
  FLIPPER-SPEC 12.5 built to be measured (`STEP-COST.md`, section 3); an
  engine need not carry them until one is turned on.
  - `FBOX_FIT` = 1: `flipper_hit`'s box test uses each flipper's own box
    (`bx0 bx1 by0 by1`, relative to the pivot, computed at load: the pivot
    and the tip at every fourth angle unit of the swing, plus `FBOX_PAD`).
  - `CAP_SCALE` = 1: in the stroke's cap, the first pass over the cap sets
    `v = tdiv(v * cap, m)` for both axes (toward zero) and stops.
- **Plates**: `art/eh-cga-plate.png` and `art/eh-herc-plate.png` now have
  EMPTY display glass (every dot off), like `eh-vga-plate.png` (whose glass
  is the single index 80). `ehart.cga()` / `ehart.hercules()` take
  `leds=False` for it. `eh-cga.png`, `eh-herc.png` are unchanged.

## 2026-12-22 - sixth pass (props for the engine) - THE MODEL DID NOT CHANGE

No constant, state word, event, material or region was added, removed or
renamed; the 60,000-step trace is byte-identical; the palette is unchanged
(144 of 160, no new index).

- New tool `sim/props.py` writes `art/props/`: `props.json` (62 records: every
  lamp, and the pixel props - 2 slingshots, 3 bumpers, 2 spinners, the
  plunger, 2 scoop ends, the moon at its 8 places), a strip a prop a card
  (`<id>-vga.png` for pixel props only, `<id>-cga.png`, `<id>-herc.png`),
  `CONTACT.png`, `CONTACT-cga.png`, `CONTACT-herc.png` and `PROPS.md`.
- A record: `id`, `kind`, `x y w h` (world pixels; x and w multiples of 8),
  `herc` (the same box at 640 x 936; x and w multiples of 16), `poses`
  (names, left to right in the strip), `class`, `vga` ("palette" with
  `indices` and `rgb`, "poses", or "sprite"), `events` and/or `state`,
  `bytes` a card. A pose is the plate with the prop in that pose over the box.
- The page draws slingshots, bumpers, spinners and the plunger from these
  records and strips (`DATA.props`, `Game.drawProps`). Lamps were already
  drawn from ehart's lamp table, which is what the records carry.

## 2026-12-22 - fifth pass (step-rate study, plates) - NOTHING AT 140 Hz CHANGED

`build_constants(140)` returns exactly the same dictionary as before and the
60,000-step trace is byte-identical. No constant, state word, event, material
or region was added, removed or renamed.

- `ffsim.build_constants(rate)`: four values that were plain numbers are now
  functions of the rate - `DRAG_SH` (11 at 140 and 105, 10 at 70), `FRIC_N`
  (2 / 3 / 4), `SPIN_DECAY` (6 / 6 / 5), `CAP_K1`, `CAP_K2` (58, 141 at 140;
  scaled like a speed). An engine built for 140 sees no difference.
- New art files: `art/eh-cga-plate.png` (320 x 600, 2 bits) and
  `art/eh-herc-plate.png` (640 x 936, 1 bit): each card's plate WITHOUT
  sprites and with blank displays, the reductions of `eh-vga-plate.png`.
  `eh-cga.png`, `eh-herc.png` and the views are byte-for-byte what they were.
- New: `sim/rate_study.py` (measures the table at any rate) and
  `sim/STEP-COST.md` (the study: 70 and 105 Hz, and a ranked list of what a
  step need not do).
- Page only: `DATA.K70`, `Game.setRate(140 | 70)`, key H and a button.

**The rule from here on**: every constant, state word, event, material or
region added, removed or renamed gets its line in this file in the same edit.

## 2026-12-22 - fourth pass (flipper range, lane assist, cameras, art)

**No format changed**: `eh.table.json` / `eh.table.bin` keep their layout and
every field its meaning; the snapshot is the same 16 integers; no region id,
event number or key bit moved. **But `ffsim.py` has new physics an engine port
must add**, all of it in the two flipper routines:

### Change 1 - A stroke's speed cap (new state: `fcap[3]`, one word a flipper, 0 = none)

- `flipper_hit(i)`, right after `u` and `wv` are computed (past the box test,
  before the hit test): **if `fd[i] > 0` and `fcap[i] == 0` and `CAP0 != 0`**,
  set `uu = max(u, 0)` and
  `fcap[i] = CAP0 + (uu*CAP_K1 >> 8)` when `uu <= CAP_U1`, else
  `CAP0 + (CAP_U1*CAP_K1 >> 8) + ((uu - CAP_U1)*CAP_K2 >> 8)`.
- `flipper_hit(i)`, in the `vn < 0` branch after the grip lines: **if
  `fd[i] > 0` and `fcap[i] != 0`**, while `fcap[i] < VMAX` and the ball's speed
  measure `m` (the same max + 3/8 min that `clamp` uses) is above `fcap[i]`,
  take 1/8 off `vx` and `vy` (`v -= shr(v, 3)`).
- `flippers_move`: after `fd[i] = p - p0`, **if `p <= p0` then `fcap[i] = 0`**.
- `flippers_move`, key held, after the `W_UP` limit: **if `fcap[i] != 0` and
  `WCAP_K != 0`**: `wl = max(WCAP_MIN, fcap[i]*WCAP_K >> 10)`; `w = min(w, wl)`.
  A capped stroke is a slow stroke.
- New constants: `CAP0` 230, `CAP_U1` 2048, `CAP_K1` 58, `CAP_K2` 141,
  `WCAP_K` 17, `WCAP_MIN` 4. `CAP0 = 0` switches all of it off and gives the
  third pass's flipper exactly. `fcap` is not in the snapshot.

### Change 2 - `G_LANE` 4 -> 1

The branch in `forces` is live again: a ball RISING in an orbit lane gets
`G_LANE`, anything else `G`.

### Change 3 - Table content (rebuild anything derived)

- `standups` 3 and 4 are at (240, 124) and (254, 108) (were (56, 382), (70, 370)).
- Art only: the ramp's mouth (no brass line; posts, a shadow, a bed that fades
  to deck) and new palette-cycle pixels in the lower table - all on indices of
  cycles that already exist (see `art/PALETTE.md`); 144 of 160 as before. The
  raw art files and the plate changed; collision did not, apart from the two
  stand-ups.
- New art file `art/eh-cycle-base.gif` (the BASE framing with the cycles turning).

### Change 4 - Page only (`ffui.js`, `build_web.py`)

- Five cameras, key K or the button; `Game.camMode` survives a restart.
  `FFUI.CAM_MODES` names them. The third pass's is mode 4 and the default.
- The soft-start trial (key T) is gone; `W_SOFT` / `ACC_UP2` stay inert.

## 2026-12-22 - third pass (camera, roll, tap, bent orbits)

**No format changed.** `eh.table.json` and `eh.table.bin` keep their layout
and every field its meaning; the snapshot is the same 16 integers; no region
id, event number or key bit moved. What a reader must know:

### The table's CONTENT moved (rebuild anything derived from it)

- `ehlayout.py`, both layouts:
  - `orbits` rectangles end at line 350 (were 410): the straight lane. Below
    it the lane is the bend.
  - `orbit_feet` keeps its keys (`top`, `r`, `sweep`) and is now the lane's
    whole OUTER WALL below `top`: top 350, r 130, sweep 38 (was a short scoop:
    412, 60, 33). Still a one-way wire (the "oneway" patches `orbit foot
    left/right`).
  - **`orbit_flare` is gone; `orbit_inner` (degrees) replaces it**: the inner
    guide follows the bend's centre for that many degrees and stops.
  - `spinners` are at line 344 (were 410).
  - `wormholes["B"]` is at (88, 402) (was (226, 420)): it crossed the table.
  - `standups` 3 and 4 are at (56, 382) and (70, 370) (were (70, 404), (90, 394)).
  - `ramp_mouth` is (34, 20, 92) (was (18, 10, 48)): a wider, longer funnel.
- `ehart.py`: `foot_arc()` and `orbit_guide()` return the bend (more points);
  new helper `orbit_mouth(L, side)`; the orbit arrows sit at the mouths.
- Regions `FOOT_L` / `FOOT_R` (ids 31, 32, unchanged) are the inside of each
  bend, not a rectangle. `SPIN_*` and `ORBIT_*` follow the `orbits` rectangles.

### Physics constants (`ffsim.build_constants`)

- `FRIC_N` 5 -> 2 (the grip was a brake).
- `G_LANE` 0 -> 4, equal to `G`: the crutch is retired. The name and the
  branch in `forces` stay so nothing breaks; both can be deleted.
- **New: `W_SOFT` (0) and `ACC_UP2` (= `ACC_UP`)**. A held flipper gains
  `ACC_UP` a step while its rate is below `W_SOFT`, `ACC_UP2` above. With the
  shipped values that is the old single ramp. An engine that ignores them is
  correct.

### Physics behaviour

- **A flipper let go loses its upward rate at once**: in `flippers_move`, on a
  step with the key up, `if w > 0: w = 0` before `w -= ACC_DN`. (It used to
  coast up while the rate ran down.) This is the one line an engine port
  must add.

### Page only (`ffui.js`, `build_web.py`; nothing an engine reads)

- The camera is a new state machine (`CAM` has new keys; `moveCamera`).
- One sprite render per flipper pose (a pose's box used to take in the tip of
  the flipper opposite: the stray red light). `build_web.py` asserts every
  pose is one connected shape.
- Keys P R C L I B T are taken from the browser; on-screen toggle buttons;
  the canvas takes focus; a tap shorter than a refresh still gets one step.
