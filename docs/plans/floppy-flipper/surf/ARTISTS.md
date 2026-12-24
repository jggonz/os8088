# Painting a surf table: the rules the six pictures share

Read, in this order:
1. your design's section, and sections 1 and 2, of `docs/plans/FLOPPY-FLIPPER-SURF.md`;
2. `surfkit.py` here, all of it (run it into your scratch folder and look at `surfkit-look.png`), then
   `../clockwork/tower/towerkit.py` (the split palette) and `../clockwork/clockkit.py` (`animate`, the palette
   compiler: draw a moving thing frame by frame, it finds the colours) and `../retro/rckit.py` (`run`, `label`,
   `lamprun`, `scene`, `event`, `display`, `dot_text`);
3. **the bar, and only this**: `../art/eh-views.png` and `../art/eh-vga-true.png` (Event Horizon),
   `../clockwork/tower/out/escapement-views.png` and `../esc/box/out/table-vga.png` (ESCAPEMENT),
   `../k640/out/k640-scenes.png` (640K). LOOK at all of them. They are finished tables that ship. The other
   pictures in these folders are early sketches and are NOT good enough to copy from. For technique read how
   `../clockwork/tower/escapement.py` paints the owl, the mice, the clock's city and its framings.

You write ONE file here, `<name>.py`: it builds an `S.Surf`, paints it, compiles it, and writes `out/<name>.json`,
`out/<name>.png`, `out/<name>-story.png` (`t.storyboard`) and `out/<name>-whole.png` (`t.whole`, every scene).
Deterministic, under 60 s, one process: set `OPENBLAS_NUM_THREADS=1` before importing numpy (five other painters
share four cores). Import `surfkit as S`; `K, E, C, T = S.K, S.E, S.C, S.T`.

## What you are judged on, in order
1. **The storyboard.** Six to eight panels, each the 320 x 200 the player would really see. A person who has read
   nothing must understand from them what this table IS, what its hook is, and want to play it. Each is a composed
   picture: one thing to look at with character, big enough to read; the ball doing something; the finned
   character present or felt; depth; moving water. A panel that is mostly empty floor is a failure.
2. **The character.** This is a comedy about somebody's feet. Give them a face, a posture and at least three
   expressions or poses (sprites, or `kind="state"` groups), drawn like the best of a 1992 VGA adventure game: clean dark outline,
   three or four tones a material, a silhouette that reads. Big, unmistakable SWIM FINS. Spend time here.
3. **Water that moves**, everywhere there is water, in more than one manner (swell, swash, streaming face, net of
   light, foam). Several rates. Movement in EVERY 200-line view. Crests should travel, not shimmer.
4. **Finish.** Hard sun from the upper left, crisp cast shadows, materials that differ (wet sand is not dry
   sand, wood, enamel, cloth, skin, foam), a few quiet places so that the detail reads. Not flat vector shapes: texture,
   edge light, wear. Text you can read. This is a SUNNY beach; the finished tables are all dark, and this must be the bright one.
   Bright does not mean washed out: rich darks beside the lights.
5. **It reads as a pinball table.** One can see what is solid (crisp, bright or thick-edged: rock, driftwood, rope, rail),
   where the ball goes, and where it is lost. Gaps of 24 or more; the ball is 16 wide and 13 lines tall. The layout's
   numbers may move by some pixels to compose; say what moved. Nothing overlaps by accident; no lamp sits on lettering.

## Colours
Per view: 48 common art colours, 16 more for lines 0-199 ("top") and 16 more for 424-639 ("low"); moving, 96 common
(96-191), 64 top and 64 low (192-255). `t.zone = "top"` / `"low"` / `None` before run / water / animate / lamprun. Lines
200-423 have only what is common. A good budget: one common water of 12 x 4 or 16 x 4; one of its own in each zone; 24 to
40 for the hero's animations; 12 to 24 lamps. Aim to use most of it. Average colour writes a frame at each end under 95.
The ball has its own 16 (`t.ball_hues`), the displays their own.
- Scenes (`t.scene(id, label, note, runs=, art=, art_low=)`) are the states your design names in *italics*, at least three:
  change art colours AND the water, so that the whole light changes. Write one function that maps a colour for each mood.
- Events (`t.event`) for one-shots: a splash, a flash of the camera, a bumper. At least three.
- Lamps are things of the beach where you can (a shell that glows, a buoy, a painted stone), not sci-fi inserts.

## Storyboard script
Your brief lists panels. Each: `t.panel(title, text, top, scene=, event=, sec=, ball=[(x, y, seconds)...], cast=, hold=, up=, led=)`.
Title of two to five words; text one or two plain sentences a player would understand, under 150 characters. The page plays
them alive: the palette runs, the ball goes along its path over and over, sprites come and go. Check them as stills with
`t.storyboard`, which is what you look at after every pass.
Also `t.view(name, top)` for four framings, and `t.ball([...])`, a 12 to 20 s path over the whole table showing the hook.
Displays: `t.display(x, y, dots)` with 3 to 6 frames of good 64 x 24 dot art, in a bezel that belongs to the beach. A panel picks one with `led=`.
Flippers: `t.flippers = [dict(key="left"|"right", piv=, len=44, rest=deg, up=deg, r0=6, r1=6, draw=S.fin_draw(...))]`; angles 0 right,
90 DOWN. They are drawn for you, never painted into the plate; leave their sweep clear. Give more than two when your design has more
(any key name works: "left2", "right2"). Write a better `draw` of your own if the character wants one: a fin must look
like a FIN (foot pocket, ribs, a blade that spreads), with a leg or arm painted on the plate that it plainly belongs to.

## How to work
Paint, render, `t.storyboard` and `t.framings(idx, path)`, LOOK (Read the image), name the weakest panel, fix it, repeat:
**at least ten looks**. Crop at 3x or 4x for faces and hands (`t.picture(idx, top=, sx=)` or `crop=`). Check motion with `t.strip(idx,
times=(0, .15, .3, .45), crop=...)`. Compare with the bar honestly at least three times and do another round on what loses.
Begin with the whole composition rough, then the character, then the rest, zone by zone: do not polish one corner for an hour.
Cache nothing outside your scratch folder. Kit fault? Work round it in your file and report it.
Do not edit any file but yours. No commits, no make, no emulator. No makers' names, logos, or real people. OS8088 is ours.

Finish with, in under 25 lines: the budget lines `save` printed; what you moved; what you think is weak; what painting it taught you
about the design (does the hook read? is there room for it?); kit faults.
