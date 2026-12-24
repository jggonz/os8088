# ESCAPEMENT on a CGA and a Hercules

`python3 ecards.py` paints the two plates (about 15 s), `python3 eprops.py` every part that
changes (about 18 s), the same bytes each time. Positions are `../clockwork/tower/layouts.json`'s and
`escapement.py`'s own numbers, read from there: if either changes, run both again.

![the CGA](out/esc-cga-views.png)
![the Hercules](out/esc-herc-views.png)

| file in `out/` | what |
|---|---|
| `esc-cga-plate.png`, `esc-herc-plate.png` | 320 x 640 in four colours, 640 x 1000 in one bit: every prop at rest, every lamp out, displays blank, no flipper |
| `esc-cga-over.png`, `esc-herc-over.png` | the cover layer of each plate: the rail, the owl's head and the cuckoo's roof, what a ball on the FLOOR passes under. Taken out where the ball may come up on to the rail, as `escapement.py` does |
| `esc-props.json`, `props/<id>-<card>.png` | a record a prop and its strip of poses, `../k640/kprops.py`'s form; `props/CONTACT-<card>.png` is all of them on the plate |
| `esc-*-views.png`, `esc-*-play.png`, `esc-cga-sets.png` | to look at: at rest, in play, and the CGA's five moods |

## The mapping

Nothing is reduced from the colour picture. Every part is drawn again at each card's own
resolution, with one answer for its material:

| material | CGA | Hercules |
|---|---|---|
| walls, guides, rail wires, posts | 3, solid, in a black line | solid, in a black line |
| sleepers, wood, gears in the cut-aways | 2: lines, or a chequer with hard teeth | half tone, teeth outlined |
| the gear floor | 2: teeth one dot in four, rims and arms dotted | outlines, every other dot |
| iron | black; seams dotted 1 in 4, some plates with a sparse tread | the same |
| what leads the ball, steel rods, the comb, the lip of a cut-away | 1, a clean line | a clean line |
| a lamp | dark: its picture in a ring, 1 or 2. Lit: the picture black on solid 3 | dark: outline. Lit: solid |
| words | solid 3, or black on a solid 3 plate | solid |

**The CGA's palette is green, red, yellow on black** (3D8h = 2Ah, 3D9h = 10h). Cyan, red and white is
crisper but it is Event Horizon's; this one is copper, brass and verdigris without a pixel spent on
it. The colour set is two registers, so a mood is two OUTs (`cga_sets` in the record; not on
any card yet, as `../k640/KPROPS.md` says of its own):

| mood | 3D8h | 3D9h |
|---|---|---|
| the workshop | 2Ah | 10h |
| Mountain King: the same, dark | 2Ah | 00h |
| Greensleeves: cyan, magenta, white | 2Ah | 30h |
| time runs back: those, dark | 2Ah | 20h |
| midnight: cyan, red, white | 2Eh | 30h |

![the moods](out/esc-cga-sets.png)

**The gear floor is one tile** of eleven meshing wheels, 128 pixels wide (32 bytes on both
cards), laid from byte 0. All of the floor costs about 1.5KB of the CGA's plate and 3.3KB of the Hercules's.

**Lines.** Hercules line = floor(world line x 1.56), as the other tables; the plate is 1000 lines so that it is whole
scroll rows (640 x 1.56 is 998.4). Its two claims can part at line 660, 664, 668 or 684: no box and no display is there.

| plate | raw | zlib-9 | LZ4, `tools/os88lz.py` | Event Horizon's zlib-9 / LZ4 |
|---|---|---|---|---|
| CGA | 51,200 | **18,437** | 23,890 | 16,986 / 20,881 |
| Hercules, in two halves | 80,000 | **32,588** | 41,333 | 24,942 / 31,592 |

The Hercules's is dearer because its edges are drawn at its own resolution everywhere; no one part is to blame
(taking the clock out whole saves 1.3KB, the works 1.2KB, all the iron's dots 0.6KB).

## The parts that change

Fifty props, 56 sprites of the 104. The first pose is the plate, exactly; it is the state a game begins in
(levers on the music box, its trap open, seven o'clock, three mice up), every lamp dark.

![the CGA's poses](out/props/CONTACT-cga.png)
![the Hercules's poses](out/props/CONTACT-herc.png)

**Where they fit.** CGA: 38,920 bytes, a claim of its own. Hercules: 33,616 behind the ball's blur frames (room
34,512, if this ball's frames are Event Horizon's size) and 29,376, the four flippers, `great` AND `plunger`, behind the regions
grid (room 51,681). So `great` and `plunger` must follow the flippers and go where a flipper goes, or `great` is the first to stand still.
Bytes are as `tools/ffk640.py` cuts a box: whole bytes, whole scroll rows, the same picture once.

<!-- table: eprops.py writes it -->
| part | what moves it | poses | box | CGA | Hercules | how often it changes |
|---|---|---|---|---|---|---|
| `flip_left` | fp[left] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 100, 571: 64 x 48 | 3528 | 5376 | every stroke |
| `flip_right` | fp[right] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 156, 571: 64 x 48 | 3780 | 5376 | every stroke |
| `flip_claw` | fp[claw] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 244, 349: 64 x 50 | 3960 | 6480 | every stroke |
| `flip_top` | fp[top] / swing, the nearest of 6 (p0 is at rest) | none p0 p1 p2 p3 p4 p5 | 12, 180: 64 x 49 | 3780 | 6120 | every stroke |
| `pendulum` | the bob's angle, the nearest of 7 (-0.86 -0.6 -0.31 0 0.31 0.6 0.86 of the swing) | p3 p0 p1 p2 p4 p5 p6 | 180, 191: 92 x 36 | 4410 | 7056 | 12 a period of 2 s, less each night; never still |
| `cup0` | EV CUP(0) | rest lit | 32, 145: 28 x 22 | 160 | 280 | when hit |
| `cup1` | EV CUP(1) | rest lit | 68, 93: 28 x 22 | 160 | 280 | when hit |
| `cup2` | EV CUP(2) | rest lit | 108, 167: 28 x 22 | 160 | 280 | when hit |
| `fling0` | always; EV WHEEL(0) hurries it | f0 f1 f2 f3 | 72, 508: 40 x 32 | 1120 | 1920 | 10 a second in view; 0.05 s a pose for 0.5 s after a hit |
| `fling1` | always; EV WHEEL(1) hurries it | f0 f1 f2 f3 | 228, 486: 36 x 28 | 1008 | 1440 | 10 a second in view; 0.05 s a pose for 0.5 s after a hit |
| `points` | rail points | left right | 168, 247: 56 x 17 | 416 | 728 | when thrown |
| `trapbox` | the music box's trap | open shut | 72, 217: 24 x 46 | 440 | 680 | a lever, a song |
| `trapclaw` | the owl's trap, and its arrow in the floor | shut open | 264, 204: 36 x 38 | 544 | 728 | a lever |
| `mouse` | mouse n; EV MOUSE(n) | look in sniff leap | 152, 164: 24 x 21, at 3 places | 432 | 2400 | look and sniff every second or so; leap when caught |
| `latch` | LATCHED UNLATCHED | open shut | 0, 465: 40 x 43 | 560 | 896 | when the mice are all caught, and 6 to 15 s later |
| `bowl` | the catch: armed; EV SPRING | set gone up | 8, 588: 28 x 46 | 798 | 1260 | when it is armed, and when it throws |
| `watch` | the catch's watch | up left down right dead | 44, 586: 32 x 22 | 660 | 1440 | a pose 0.08 s while a ball is held and time runs back |
| `plunger` | the charge: k0 none, k1 to k6 its sixths, begun | k0 k1 k2 k3 k4 k5 k6 up | 296, 603: 20 x 37 | 1024 | 1536 | a line or two at a time while a key is held |
| `vane` | EV VANE | a b blur | 176, 175: 20 x 17 | 240 | 420 | 0.8 s when a ball goes by |
| `spin` | EV SPIN | flat edge half | 32, 278: 12 x 17 | 144 | 216 | 0.6 s when a ball goes by |
| `owl` | what is asked for: 0 up, 1 across, 2 down; EV HOOT | you shut half up across down | 272, 243: 48 x 33 | 840 | 1440 | when she asks for another; a blink every 4 s |
| `cuckoo` | EV CUCKOO; the bird is there | shut ajar half out | 24, 100: 44 x 21 | 800 | 1280 | a job done, and 20 s later |
| `hour` | g.hour, 7 to 12 | h7 h8 h9 h10 h11 h12 | 216, 64: 36 x 54 | 2484 | 3888 | a job done |
| `barrel` | a song plays | b0 b1 b2 | 52, 261: 60 x 31 | 540 | 960 | 8 a second while a song plays |
| `great` | always: it ticks | t0 t1 t2 | 52, 365: 68 x 54 | 2856 | 4488 | one tick in 0.56 s |
| `arm0` | the lever last struck is 0 | over up | 56, 326: 20 x 15 | 140 | 240 | when a lever is hit |
| `arm1` | the lever last struck is 1 | up over | 80, 322: 20 x 15 | 140 | 200 | when a lever is hit |
| `arm2` | the lever last struck is 2 | up over | 104, 319: 20 x 15 | 160 | 240 | when a lever is hit |
| `lever0` | the rail is set for it | off on | 48, 344: 24 x 21 | 240 | 336 | now and then |
| `dest0` | the same, down by the display | off on | 244, 447: 20 x 16 | 140 | 280 | now and then |
| `wish0` | she wants the clock | off on | 140, 110: 28 x 16 | 224 | 288 | now and then |
| `song0` | the song that is picked, or plays | off on | 56, 294: 20 x 15 | 140 | 160 | now and then |
| `back0` | turn backs held > 0 | off on | 124, 546: 20 x 18 | 140 | 200 | now and then |
| `lever1` | the rail is set for it | off on | 72, 341: 24 x 20 | 216 | 336 | now and then |
| `dest1` | the same, down by the display | off on | 264, 447: 20 x 16 | 140 | 280 | now and then |
| `wish1` | she wants the box, the mice | off on | 120, 258: 32 x 16 | 192 | 240 | now and then |
| `song1` | the song that is picked, or plays | off on | 76, 287: 24 x 15 | 96 | 160 | now and then |
| `back1` | turn backs held > 1 | off on | 148, 553: 24 x 18 | 192 | 192 | now and then |
| `lever2` | the rail is set for it | off on | 96, 337: 24 x 20 | 216 | 336 | now and then |
| `dest2` | the same, down by the display | off on | 284, 447: 24 x 16 | 140 | 280 | now and then |
| `wish2` | she wants the levers, the keys | off on | 120, 336: 32 x 16 | 192 | 240 | now and then |
| `song2` | the song that is picked, or plays | off on | 100, 280: 24 x 15 | 112 | 160 | now and then |
| `back2` | turn backs held > 2 | off on | 176, 546: 20 x 18 | 140 | 200 | now and then |
| `job0` | job 0 is done; half, it is begun; blinking, it is the one asked for | off on half | 108, 525: 24 x 17 | 168 | 288 | now and then |
| `job1` | job 1 is done; half, it is begun; blinking, it is the one asked for | off on half | 128, 518: 24 x 17 | 168 | 240 | now and then |
| `job2` | job 2 is done; half, it is begun; blinking, it is the one asked for | off on half | 148, 516: 24 x 16 | 192 | 240 | now and then |
| `job3` | job 3 is done; half, it is begun; blinking, it is the one asked for | off on half | 168, 518: 24 x 17 | 168 | 240 | now and then |
| `job4` | job 4 is done; half, it is begun; blinking, it is the one asked for | off on half | 188, 525: 24 x 17 | 168 | 288 | now and then |
| `keyl` | keys 0 to 2: want winding; EV KEY | off on | 28, 352: 12 x 12, at 3 places | 72 | 216 | now and then |
| `keyr` | keys 3 to 5 | off on | 292, 397: 12 x 9, at 3 places | 180 | 144 | now and then |
| **all 56 sprites** | | | | **38920** | **62992** | |
<!-- end of the table -->

- **`trapbox` is two things in one box**: the trapdoor in the rail and, 30 lines under it, the mouth in the music box's lid. They open and shut
  together. What lies between them is the same in both poses.
- **The arrows under the rail are not the same on the two.** The CGA has the VGA's five, in green. On the Hercules rail, sleepers and
  arrows are the one white, so there are three, solid, their points out in the alley and one corner under the wire.
- **The wheel under the junction is the VGA's alone**: on the small cards it closes up the one clear gap beside the siding's wire.
- **`spin` is a paddle wheel on the music box's own drum**, at the drum's slope: `escapement.py`'s `paddle()`, pixel for pixel.
- **A mouse's `in` is an empty hole.** The VGA has a fifth picture, `stir` (only a dim shape in the hole), which the cards do not.
- **A job's lamp has a third pose, `half`**: begun and not done, the bulb full to its middle. It is the LAST, so `off` is still 0 and `on` still 1.
  On the Hercules the sign in the dry half is a half tone, or it would be as white as the light.
- **The songs' lamps are in the box's front**, drawn after its works.
- **The hour has six places, not twelve**: a night goes from seven to twelve and MISSED from twelve to seven.
- **The pendulum has seven places** and only what is below its case moves: the case, a fan of brass ribs, hides the top of
  the rod. That halves the box. Its outermost places are at 0.86 of the swing (5 pixels short of the model's bob), which keeps its box off the owl's trapdoor. `p3` is the middle and comes first.
- **The catch is two props**, `bowl` and `watch`; the VGA's seven states are pairs of them.
- **Each lever is one prop** and so is its sign, so that no two boxes meet.
- **Every key's lamp is a pointer beside it**; the key in the wall is painted. The first on the right is two lines low, clear of the claw's box.
- **The vane** stands 6 lines higher than on the VGA, clear of the pendulum; `elayout.py` has its gate at lines 184 to 192, round it.

### What stands still here

The gear floor; the wheels under the bells, behind the clock and behind the owl; the clock's rim and the rings round it;
the shafts, the lead screw, the screw that drives the music box, the arrows under the rail, the rodding to the points; the chevrons on the ramp, the lane and the claw's way; the minute hand; the works in
the owl's breast and the cuckoo's window; the lamps in the catch's lining; the lantern. If the Hercules is short of room, in this order: `great`; the
pendulum's `p1` and `p5` (2,016); the owl's `half` (240).

## Checked in every run

A prop's first pose is the plate, at every one of its places; a pose changes nothing outside its box and loses nothing at its edge; a pose drawn
over any other leaves nothing of it; what lies over a part on the table lies over it in every pose; any two poses differ by 8 pixels or
more; **no two boxes meet**, flippers included, on either card; the bytes fit the stores. The strips were also read back through
`tools/ffk640.py`'s own `posed` and `boxed`: the same totals.

## What is weak

- **CGA, lines 200 to 390, is the busiest screen**: rail, junction, shaft, rods and box stand within 60 pixels of one another, and rail and wall are the
  one yellow. The points themselves are small; the arrow in the lamp beside them is what says how they are set.
- **Hercules, lines 280 to 500**: without colour the great wheel is as bright as the levers over it, and a dark lamp and a lit one are told by outline and solid alone.
- The city in the clock's glass is a sun, black roofs and a river, not a place.
- `sniff` and `leap` are close to `look`; at speed one sees the mouse GO, not how.
- `XII` is behind the minute hand, as on the VGA.
- The gear floor repeats every 128 pixels. Behind the display and the lamps it does not show; on a bare plate it does.
- Seen only as stills at a tube's shape: on no screen, with no ball of its own yet, and never moving.
